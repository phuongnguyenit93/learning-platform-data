# Designing a Verification Matrix for Method, Constructor, and Field with Valid Inputs and Edge Cases

> **Chapter:** Reflection Contracts  
> **Scope:** Java 18 and later; the public APIs `java.lang.Class`, `java.lang.reflect.Method`, `java.lang.reflect.Constructor`, and `java.lang.reflect.Field` remain supported on modern JDKs.

## 1. Why verify reflection contracts?

Reflection lets a program look up and manipulate class members at runtime. It appears regularly in data-mapping frameworks, dependency injection, testing, serialization libraries, and developer tools. However, an invocation can fail at many **different stages**:

1. **Member lookup:** name or parameter types do not match, or directly declared members are confused with inherited members.
2. **Access check:** the member is found, yet the calling code is not permitted to use it; module boundaries can also block opening access.
3. **Receiver and argument check:** target object is `null`, wrong type, wrong parameter count, or wrong primitive family.
4. **Execution:** constructor or method runs and throws an exception; the reflection API wraps execution exceptions in `InvocationTargetException`.
5. **Result observation:** return value, field state, and runtime types must match the expected contract.

The goal of this lesson is to design a **verification matrix with explicit inputs and expected outcomes**, then implement a pure Java program that runs repeatably on JDK 18 or newer. Use only supported reflection APIs; do not use `Class.newInstance()` (deprecated API), internal JDK APIs, or assume every member can be opened with `setAccessible(true)`.

## 2. Reading the contracts of the three member groups accurately

| Reflection type | Find public members, including inherited when applicable | Find only members declared directly on the class | Core operations |
| --- | --- | --- | --- |
| `Method` | `Class.getMethod(name, parameterTypes...)` | `Class.getDeclaredMethod(name, parameterTypes...)` | `Method.invoke(receiver, args...)` |
| `Constructor` | `Class.getConstructor(parameterTypes...)` | `Class.getDeclaredConstructor(parameterTypes...)` | `Constructor.newInstance(args...)` |
| `Field` | `Class.getField(name)` | `Class.getDeclaredField(name)` | `Field.get(receiver)`, `Field.set(receiver, value)`, and primitive variants |

**Key distinction:** `getMethod` and `getField` can find inherited public members; `getDeclaredMethod` and `getDeclaredField` find only directly declared members (including private ones). Constructors **are not inherited**. Having a `Method`, `Constructor`, or `Field` object does not imply permission to operate on that member.

Method and constructor lookup uses the **exact parameter type list**: `int.class` differs from `Integer.class`, `String.class` differs from `CharSequence.class`, and a varargs parameter `String...` has declared type `String[].class`. Boxing/unboxing and primitive widening during reflective **invocation** do not alter the rules for **finding** members.

## 3. Essential verification case matrix

Assign a unique ID to each case so logs cross-reference easily with the table. `PASS` means actual behavior matched the expected outcome, **even when** the test case intentionally expects an exception.

### 3.1. `Method`: lookup, invocation, and exception wrapping

| ID | Input / action | Expected outcome | Contract being verified |
| --- | --- | --- | --- |
| M01 | `getMethod("echo", String.class)` then `invoke` with string | Returns `str:ok`; overload using `Object.class` returns `obj:ok` | Choosing exact signature at lookup |
| M02 | Find inherited public method with `getMethod`, then `getDeclaredMethod` on subclass | First succeeds; second throws `NoSuchMethodException` | Distinguishing inherited lookup from class-declared members |
| M03 | Find private method with `getDeclaredMethod`, invoke without opening access | Found; `getMethod` misses it; `invoke` throws `IllegalAccessException` | Separating discovery from access permission |
| M04 | Lookup with wrong parameter type; invoke with wrong type; invoke instance with `null` receiver | Respectively `NoSuchMethodException`, `IllegalArgumentException`, `NullPointerException` | Parameter types, arguments, and receiver |
| M05 | Invoke instance method taking `int` with `Integer`, and static method with `null` receiver | Returns `Integer(42)` and `static:x` | Valid unboxing and static invocation |
| M06 | Invoke `join(String...)` with one `String[]`; then pass two separate arguments | Returns `a,b`; second throws `IllegalArgumentException` | Reflection does not unpack/pack target varargs arguments |
| M07 | Target method throws `IllegalStateException("boom")` | `InvocationTargetException` with `getCause()` as `IllegalStateException` | Separating method-body exceptions from reflection errors |

### 3.2. `Constructor`: public, private, arguments, and initialization failures

| ID | Input / action | Expected outcome | Contract being verified |
| --- | --- | --- | --- |
| C01 | `getConstructor(int.class).newInstance(7)` | Object with `value == 7` | Valid instantiation and primitive argument |
| C02 | Lookup no-arg constructor with `getConstructor()`, then fetch private constructor via `getDeclaredConstructor()` | `NoSuchMethodException`, then `IllegalAccessException` on `newInstance()` | Difference between public and declared; access checks |
| C03 | Invoke constructor taking `int` with string `"7"` | `IllegalArgumentException` | No automatic string-to-number parsing |
| C04 | Constructor executes and throws `IllegalStateException("ctor-fail")` | `InvocationTargetException`, cause holds target exception | Exceptions from constructor code |
| C05 | Invoke public constructor of an abstract class via reflection | `InstantiationException` | Cannot instantiate an abstract class |

### 3.3. `Field`: access permissions, data types, and receiver

| ID | Input / action | Expected outcome | Contract being verified |
| --- | --- | --- | --- |
| F01 | Read/write public `int count` via `getInt`/`setInt` | Reads `2`, writes `7` | Accessing and mutating typed instance field |
| F02 | Find inherited public field with `getField`, then `getDeclaredField` on subclass | Finds superclass field; second throws `NoSuchFieldException` | Field inheritance behavior |
| F03 | Find private field with `getDeclaredField` then read without opening access | `getField` misses it; `get` throws `IllegalAccessException` | Discovery differs from read permission |
| F04 | Write string to `int` field; use wrong-class receiver; use `null` receiver | `IllegalArgumentException`, `IllegalArgumentException`, `NullPointerException` | Value type and instance receiver checks |
| F05 | Read public static final field with `get(null)` | Returns constant string `fixture` | Static field needs no receiver |
| F06 | Use `Field.set` to store `Short` into `int` field | Reads back `10` | Valid unboxing and primitive widening |
| F07 | Use `trySetAccessible()` for private field in same unnamed module | Returns `true`; reads `hidden` | Module access boundaries; controlled classpath case |

**Do not include in mandatory tests:** writing `final`/`static final` via reflection, relying on element order returned by `getDeclaredMethods()`, or accessing internal private fields of `java.base`. Those cases easily introduce false assumptions or implementation dependencies. Initializing immutable state should use constructors or official APIs.

## 4. Standalone compilable Java fixture

Create file `ReflectionContractMatrix.java` with all code below. The three fixture classes at the end of the file are **separate top-level classes**, so private reflective calls genuinely undergo Java access checks; if they were placed as nested classes in the same nest as the test runner, *nestmate access* rules could alter the `IllegalAccessException` cases.

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Objects;

public final class ReflectionContractMatrix {
    private static int passed;
    private static int failed;

    @FunctionalInterface
    private interface CheckedAction {
        void execute() throws Exception;
    }

    private static void check(String id, CheckedAction action) {
        try {
            action.execute();
            passed++;
            System.out.println("PASS " + id);
        } catch (Throwable error) {
            failed++;
            System.out.println("FAIL " + id + " -> "
                    + error.getClass().getName() + ": "
                    + error.getMessage());
        }
    }

    private static void equal(Object actual, Object expected) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                    "expected=" + expected + ", actual=" + actual);
        }
    }

    private static <T extends Throwable> T expectThrows(
            Class<T> expected, CheckedAction action) throws Exception {
        try {
            action.execute();
        } catch (Throwable actual) {
            if (expected.isInstance(actual)) {
                return expected.cast(actual);
            }
            throw new AssertionError(
                    "expected " + expected.getName()
                    + ", got " + actual.getClass().getName(), actual);
        }
        throw new AssertionError("expected " + expected.getName());
    }

    public static void main(String[] args) {
        DemoObject target = new DemoObject();

        check("M01", () -> {
            Method byString = DemoObject.class.getMethod(
                    "echo", String.class);
            equal(byString.getReturnType(), String.class);
            equal(byString.invoke(target, "ok"), "str:ok");
            Method byObject = DemoObject.class.getMethod(
                    "echo", Object.class);
            equal(byObject.invoke(target, "ok"), "obj:ok");
        });

        check("M02", () -> {
            Method inherited = DemoObject.class.getMethod("inherited");
            equal(inherited.getDeclaringClass(), ParentDemo.class);
            equal(inherited.invoke(target), "parent");
            expectThrows(NoSuchMethodException.class,
                    () -> DemoObject.class.getDeclaredMethod("inherited"));
        });

        check("M03", () -> {
            expectThrows(NoSuchMethodException.class,
                    () -> DemoObject.class.getMethod("secret"));
            Method hidden = DemoObject.class.getDeclaredMethod("secret");
            expectThrows(IllegalAccessException.class,
                    () -> hidden.invoke(target));
        });

        check("M04", () -> {
            expectThrows(NoSuchMethodException.class,
                    () -> DemoObject.class.getMethod(
                            "echo", CharSequence.class));
            Method method = DemoObject.class.getMethod(
                    "echo", String.class);
            expectThrows(IllegalArgumentException.class,
                    () -> method.invoke(target, 123));
            expectThrows(NullPointerException.class,
                    () -> method.invoke(null, "ok"));
        });

        check("M05", () -> {
            Method sum = DemoObject.class.getMethod("plusOne", int.class);
            equal(sum.invoke(target, Integer.valueOf(41)), 42);
            Method staticMethod = DemoObject.class.getMethod(
                    "staticEcho", String.class);
            equal(staticMethod.invoke(null, "x"), "static:x");
        });

        check("M06", () -> {
            Method join = DemoObject.class.getMethod(
                    "join", String[].class);
            equal(join.invoke(target, (Object) new String[] {"a", "b"}),
                    "a,b");
            expectThrows(IllegalArgumentException.class,
                    () -> join.invoke(target, "a", "b"));
        });

        check("M07", () -> {
            Method method = DemoObject.class.getMethod("explode");
            InvocationTargetException wrapped = expectThrows(
                    InvocationTargetException.class,
                    () -> method.invoke(target));
            equal(wrapped.getCause().getClass(),
                    IllegalStateException.class);
            equal(wrapped.getCause().getMessage(), "boom");
        });

        check("C01", () -> {
            Constructor<ConstructorDemo> ctor =
                    ConstructorDemo.class.getConstructor(int.class);
            ConstructorDemo created = ctor.newInstance(7);
            equal(created.value, 7);
        });

        check("C02", () -> {
            expectThrows(NoSuchMethodException.class,
                    () -> ConstructorDemo.class.getConstructor());
            Constructor<ConstructorDemo> hidden =
                    ConstructorDemo.class.getDeclaredConstructor();
            expectThrows(IllegalAccessException.class,
                    () -> hidden.newInstance());
        });

        check("C03", () -> {
            Constructor<ConstructorDemo> ctor =
                    ConstructorDemo.class.getConstructor(int.class);
            expectThrows(IllegalArgumentException.class,
                    () -> ctor.newInstance("7"));
        });

        check("C04", () -> {
            Constructor<ConstructorDemo> ctor =
                    ConstructorDemo.class.getConstructor(String.class);
            InvocationTargetException wrapped = expectThrows(
                    InvocationTargetException.class,
                    () -> ctor.newInstance("test"));
            equal(wrapped.getCause().getClass(),
                    IllegalStateException.class);
            equal(wrapped.getCause().getMessage(), "ctor-fail");
        });

        check("C05", () -> {
            Constructor<AbstractDemo> ctor =
                    AbstractDemo.class.getConstructor();
            expectThrows(InstantiationException.class,
                    () -> ctor.newInstance());
        });

        check("F01", () -> {
            Field count = DemoObject.class.getField("count");
            equal(count.getInt(target), 2);
            count.setInt(target, 7);
            equal(count.getInt(target), 7);
        });

        check("F02", () -> {
            Field field = DemoObject.class.getField("parentCount");
            equal(field.getDeclaringClass(), ParentDemo.class);
            equal(field.getInt(target), 9);
            expectThrows(NoSuchFieldException.class,
                    () -> DemoObject.class.getDeclaredField("parentCount"));
        });

        check("F03", () -> {
            expectThrows(NoSuchFieldException.class,
                    () -> DemoObject.class.getField("secretValue"));
            Field field = DemoObject.class.getDeclaredField("secretValue");
            expectThrows(IllegalAccessException.class,
                    () -> field.get(target));
        });

        check("F04", () -> {
            Field field = DemoObject.class.getField("count");
            expectThrows(IllegalArgumentException.class,
                    () -> field.set(target, "7"));
            expectThrows(IllegalArgumentException.class,
                    () -> field.getInt(new Object()));
            expectThrows(NullPointerException.class,
                    () -> field.getInt(null));
        });

        check("F05", () -> {
            Field field = DemoObject.class.getField("LABEL");
            equal(field.get(null), "fixture");
        });

        check("F06", () -> {
            Field field = DemoObject.class.getField("count");
            field.set(target, Short.valueOf((short) 10));
            equal(field.getInt(target), 10);
        });

        check("F07", () -> {
            Field field = DemoObject.class.getDeclaredField("secretValue");
            equal(field.trySetAccessible(), true);
            equal(field.get(target), "hidden");
        });

        System.out.printf("TOTAL=%d PASS=%d FAIL=%d%n",
                passed + failed, passed, failed);
        if (failed > 0) {
            System.exit(1);
        }
    }
}

class ParentDemo {
    public int parentCount = 9;

    public String inherited() {
        return "parent";
    }
}

class DemoObject extends ParentDemo {
    public int count = 2;
    public static final String LABEL = "fixture";
    private String secretValue = "hidden";

    public String echo(String value) {
        return "str:" + value;
    }

    public String echo(Object value) {
        return "obj:" + value;
    }

    public int plusOne(int value) {
        return value + 1;
    }

    public static String staticEcho(String value) {
        return "static:" + value;
    }

    public String join(String... parts) {
        return String.join(",", parts);
    }

    public void explode() {
        throw new IllegalStateException("boom");
    }

    private String secret() {
        return secretValue;
    }
}

class ConstructorDemo {
    public final int value;

    public ConstructorDemo(int value) {
        this.value = value;
    }

    public ConstructorDemo(String reason) {
        throw new IllegalStateException("ctor-fail");
    }

    private ConstructorDemo() {
        this.value = -1;
    }
}

abstract class AbstractDemo {
    public AbstractDemo() {
    }
}
```

### Why are the fixtures top-level classes?

In Java, nested classes belonging to the same *nest* can access each other's private members under nestmate rules. If `DemoObject` and `ConstructorDemo` were nested inside `ReflectionContractMatrix`, cases M03, C02, and F03 might **not** throw `IllegalAccessException` as expected in the matrix. Using separate top-level classes in the same `.java` file keeps the tests faithful to their goal without requiring extra source files.

The program deliberately does not call `setAccessible(true)` before running M03, C02, and F03. Case F07 follows afterward, verifying opening access **within the same unnamed module** in a classpath run configuration. `AccessibleObject.trySetAccessible()` is not guaranteed to succeed across all modules or packages; for packages not `opens`-ed to the caller, it can return `false`.

## 5. Running and reading the report

Select JDK 18 or later, open a terminal in the directory containing the source file, and run:

```bash
javac ReflectionContractMatrix.java
java ReflectionContractMatrix
```

Because the code has no `package` declaration and runs on the default classpath, all top-level classes reside in the unnamed module. No build tool, external libraries, or `--add-opens` flags are needed.

Example **expected** output when contracts are satisfied:

```text
PASS M01
PASS M02
PASS M03
PASS M04
PASS M05
PASS M06
PASS M07
PASS C01
PASS C02
PASS C03
PASS C04
PASS C05
PASS F01
PASS F02
PASS F03
PASS F04
PASS F05
PASS F06
PASS F07
TOTAL=19 PASS=19 FAIL=0
```

This is a sample output for learner comparison; it is **not** a log from a live run executed in this article. If there is a `FAIL`, the program prints the ID and received exception type/details, then exits with code `1`. When all cases pass, the program exits normally with code `0`.

To store verification evidence on each JDK, also save the tool versions and run logs, for instance:

```bash
java -version
javac -version
java ReflectionContractMatrix
```

In CI or during JDK upgrades, record `TOTAL`, `PASS`, and `FAIL` alongside the JDK version. Never rely solely on exception message text because wording can change; compare **exception types**, `cause`, and actual values.

## 6. Interpreting easily confused edge cases

### 6.1. Do not confuse `NoSuchMethodException` with `IllegalAccessException`

`NoSuchMethodException` occurs in the example when the method is outside the search scope or the signature does not match. `IllegalAccessException` occurs when a valid `Method` or `Constructor` object exists, yet the caller lacks access permission at invocation time.

By the same rule, `NoSuchFieldException` is a **field lookup** failure; `IllegalAccessException` is a **field read/write** failure after lookup succeeded. Separating these two distinguishes metadata mistakes from access-design mistakes.

### 6.2. Bad arguments fail at the reflection layer; target code exceptions are wrapped

`Method.invoke` and `Constructor.newInstance` can perform valid unboxing and primitive widening. For example, `Integer(41)` is passed to an `int` parameter and `Short(10)` can be assigned to an `int` field. Yet the string `"7"` does not convert automatically to an integer; wrong parameter counts also throw `IllegalArgumentException`.

**Separating error origins:** passing bad arguments throws `IllegalArgumentException` immediately from reflection; if the method/constructor actually executes and throws `IllegalStateException`, `InvocationTargetException.getCause()` holds the target error. When writing tests, verify both the wrapper type and the root cause.

### 6.3. Varargs has two layers

The source signature `join(String... parts)` has one parameter of type `String[]`. `Method.invoke(target, ...)` itself declares varargs of type `Object...`. Therefore cast the `String[]` array to `(Object)` so the entire array becomes **one** argument of the target method:

```java
Method join = DemoObject.class.getMethod("join", String[].class);
Object ok = join.invoke(new DemoObject(),
        (Object) new String[] {"a", "b"}); // "a,b"
```

Passing two separate `String` values directly to the reflective call causes the actual argument count not to match the target signature and leads to `IllegalArgumentException`. Do not assume from regular varargs calls that reflection packs elements into `String[]` for you.

### 6.4. Access permissions and module boundaries

`getDeclared*` enables **discovering** private members, yet does not grant permission to invoke or read them. `trySetAccessible()` can succeed when module rules allow (as in case F07 running on the classpath in the unnamed module), or return `false` when access cannot be enabled. For members in a named module whose package is not opened, calling `setAccessible(true)` can throw `InaccessibleObjectException`.

Resilient library design prefers public APIs, constructors/factories, or explicit `opens` in modules you control. Avoid relying on private JDK fields or adding `--add-opens` to patch a contractless reflective design.

### 6.5. Static, final, inheritance, and member order

- For static methods or fields, the receiver can be `null`; for instance members, a valid receiver is required.
- `final` fields reflect immutable state by design; attempting to write via reflection has strict limits and should not be used as an update strategy.
- `getMethod` and `getField` consider inherited public members, whereas constructors are not inherited; `getDeclared*` reflects only what the class itself declares.
- Do not write tests depending on **element order** in `getDeclaredMethods()`, `getDeclaredFields()`, or `getDeclaredConstructors()`: the API promises no stable ordering.

## 7. Template for recording verification results during JDK upgrades

The table below is a report template to fill from your **actual run**:

| JDK / environment | Total cases | PASS | FAIL | Failing IDs | Assessment |
| --- | ---: | ---: | ---: | --- | --- |
| Current JDK / current OS | 19 | _(fill)_ | _(fill)_ | _(IDs if any)_ | _(cross-check with matrix)_ |
| Target upgrade JDK / target OS | 19 | _(fill)_ | _(fill)_ | _(IDs if any)_ | _(compare differences)_ |

If a FAIL appears, check in order: are you running the right JDK and classpath; does `getMethod` use the right signature; do receiver/arguments have the right types; does the test case expect the right exception per contract; is it running in a named module or with a different `opens` configuration? Update tests only after consulting the API documentation of the **actual JDK version**, never by guesswork.

## 8. Extension exercises

1. Add a `Method.invoke` case invoking a method returning `void`, verifying the reflective return value is `null`.
2. Add a method taking `long` and verify widening from `Integer` to `long` on invocation; simultaneously verify looking up with `Integer.class` does not find the `long.class` signature.
3. Create a class with a public constructor taking `String...`, testing how to pass **one array** via `Constructor.newInstance` and a wrong-argument-count case.
4. Move the fixtures into your own named module; test `trySetAccessible()` when the package is and is not `opens`-ed to the calling module. Record the module path and access rules.
5. Add a subclass with a field sharing the same name as a superclass field; inspect `getDeclaringClass()` rather than guessing which member is chosen by listing order.

**Self-assessment questions:** When `getDeclaredMethod("secret")` succeeds yet `invoke` fails, at which stage should the error be logged? Why can `InvocationTargetException` and `IllegalArgumentException` not be treated as the same error kind? Why do the fixtures use top-level classes instead of nested classes?

**Reference documentation:** Javadoc of `java.lang.Class`, `java.lang.reflect.Method`, `java.lang.reflect.Constructor`, `java.lang.reflect.Field`, and `java.lang.reflect.AccessibleObject` in the JDK version you are running. These contracts remain useful from Java 18 through modern JDKs and can be verified with the standalone test above.
