# Type Erasure, Bridge Methods, and Synthetic Methods When Identifying Executable Signatures

## 1. Lesson objective

When using Java Reflection to scan methods, you may see more methods than you wrote in source code. A method `accept(String)` may be accompanied by `accept(Object)`; a method `Integer value()` may be accompanied by `Number value()`, even though you only declared one method in the subclass. These extra methods usually appear to preserve overriding contracts when the Java compiler translates generic types into JVM bytecode.

This lesson belongs to the **Reflection Contracts** chapter of the `JAVA_VERSION_JAVA18` module. The module explores Java 18 knowledge that remains useful on modern JDKs, including verifying Reflection and MethodHandle contracts. The concepts of `type erasure`, `bridge method`, and `synthetic method` are language, JVM, and Reflection contracts that still apply today; they are not temporary features or legacy mechanisms to remove.

After this lesson, you will be able to:

- Distinguish a method signature in Java source, erased types, and a JVM method descriptor.
- Predict runtime parameter types and return types after type erasure.
- Explain why the compiler generates bridge methods to preserve overriding and dynamic dispatch.
- Properly read `Method.isBridge()`, `Method.isSynthetic()`, `getParameterTypes()`, and `getGenericParameterTypes()`.
- Identify source methods, bridge methods, and other synthetic methods in Reflection results.
- Design an API scanner that avoids counting bridges twice, without breaking contracts when bytecode analysis is needed.
- Verify predictions with `javac`, `java`, and `javap` on your current JDK.

## 2. Three layers of information that are easy to confuse

When speaking of a "method signature," identify which layer is under examination:

| Layer | Observed artifact | Characteristics |
| --- | --- | --- |
| Java source | Method name and parameter types of declaration | Java signatures **do not** use return type to distinguish overloads. |
| Types after erasure | Types with type arguments removed and type variables replaced by bound erasure | Determines many parameter/return types seen in bytecode and Reflection. |
| JVM method descriptor | List of parameter types **and return type** in bytecode | Lets the JVM distinguish methods with the same name and parameters but different return types. |

Source example:

~~~java
interface Converter<T> {
    T convert(T input);
}
~~~

With an unbounded type variable `T`, the erasure of `T` is `Object`. Hence the compiled method descriptor corresponds to:

~~~text
convert(Ljava/lang/Object;)Ljava/lang/Object;
~~~

Descriptor notation uses:

- `L...;` for reference types, e.g. `Ljava/lang/Object;`.
- `(...)` for the ordered list of parameters.
- The part after `)` for the return type.
- `V` for `void`, `I` for `int`, and corresponding JVM symbols.

Key point: two methods may be **impossible to declare together in a Java source class** if they differ only in return type, yet **can coexist in a class file** when the compiler generates a bridge method.

## 3. What does type erasure change?

Type erasure maps generic types to types representable at runtime. Key rules per JLS §4.6:

| Declaration in Java | Erasure | Interpretation |
| --- | --- | --- |
| `List<String>` | `List` | Type argument `String` is not in the runtime parameter Class. |
| `Map<String, Integer>` | `Map` | Type arguments do not distinguish runtime classes. |
| `T` (unbounded) | `Object` | Implicit bound is `Object`. |
| `T extends Number` | `Number` | Erasure uses the first bound. |
| `T extends Number & Comparable<T>` | `Number` | Uses the erasure of the **leftmost bound**. |
| `T[]` with `T extends Number` | `Number[]` | Erasure applies to the array element type. |

Example:

~~~java
class NumberBox<T extends Number & Comparable<T>> {
    public T normalize(T value) {
        return value;
    }
}
~~~

Method `normalize` has an erased parameter type of `Number` and an erased return type of `Number`. In Reflection:

~~~java
Method method = NumberBox.class.getDeclaredMethod("normalize", Number.class);

System.out.println(method.getParameterTypes()[0]);        // class java.lang.Number
System.out.println(method.getReturnType());               // class java.lang.Number
System.out.println(method.getGenericParameterTypes()[0]); // T
~~~

If you try `getDeclaredMethod("normalize", Integer.class)`, the result is `NoSuchMethodException`: `Integer` is a value usable with an appropriate generic instantiation, but **not** the runtime parameter type of the erased declaration.

### Cannot overload differing only in type arguments

The following snippet is invalid:

~~~java
class InvalidOverloads {
    void save(java.util.List<String> values) {
    }

    void save(java.util.List<Integer> values) {
    }
}
~~~

Both methods have parameter erasure `List`, causing a **name clash** at compile time. `List<String>` and `List<Integer>` cannot distinguish these two overloads in the JVM.

Consequently, when Reflection looks up a method via `Class.getDeclaredMethod(name, parameterTypes)`, pass the actual erased `Class<?>` objects. There is no `List<String>.class` to pass as a lookup argument.

## 4. Why does the Java compiler generate bridge methods?

Consider a generic interface:

~~~java
interface Receiver<T> {
    T echo(T input);
}
~~~

And an implementing class:

~~~java
final class StringReceiver implements Receiver<String> {
    @Override
    public String echo(String input) {
        return input.trim();
    }
}
~~~

At the Java source level, `StringReceiver.echo(String)` validly implements `Receiver<String>.echo(String)`. But looking at erased descriptors:

~~~text
Receiver.echo(Object) : Object
StringReceiver.echo(String) : String
~~~

These two descriptors differ. If bytecode contained only `StringReceiver.echo(String)`, a call through a variable of type `Receiver<String>` would not find an implementation matching descriptor `echo(Object):Object` under JVM contracts.

The compiler generates an intermediate (*bridge*) method conceptually equivalent to:

~~~java
// Illustrating bytecode-level behavior; do not write manually in the same source class.
public Object echo(Object input) {
    return echo((String) input);
}
~~~

The bridge accepts `Object` matching the erased interface descriptor, casts, and calls the `echo(String)` implementation. As a result, dynamic dispatch still works:

~~~java
Receiver<String> receiver = new StringReceiver();
System.out.println(receiver.echo("  hello  ")); // hello
~~~

A bridge method is how the compiler bridges the contract between the **Java language with generics** and **JVM method descriptors**. You do not need to call it directly in normal application code, though Reflection and bytecode tools can observe it.

### Bridges can also come from covariant returns

Bridges do not only occur because of generics. Example:

~~~java
class BaseValue {
    public Number value() {
        return 1;
    }
}

class IntegerValue extends BaseValue {
    @Override
    public Integer value() {
        return 2;
    }
}
~~~

Java allows the return type `Integer` to be narrower than `Number` when overriding. A JVM method descriptor includes the return type; the compiler can generate a bridge `Number value()` to preserve calls expecting the original return type, alongside `Integer value()`.

Therefore, **`isBridge()` does not mean the method necessarily came from a generic declaration**. It describes a bridging role between two signatures that the compiler must maintain.

## 5. Reflection program to verify bridges

Create file `BridgeInspector.java`:

~~~java
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Comparator;

public class BridgeInspector {
    interface Receiver<T> {
        T echo(T input);
    }

    static final class StringReceiver implements Receiver<String> {
        @Override
        public String echo(String input) {
            return input.trim();
        }
    }

    public static void main(String[] args) throws Exception {
        Method[] methods = StringReceiver.class.getDeclaredMethods();

        // Do not assume any order returned by getDeclaredMethods().
        Arrays.sort(methods, Comparator
                .comparing(Method::getName)
                .thenComparing(m -> Arrays.toString(m.getParameterTypes()))
                .thenComparing(m -> m.getReturnType().getName()));

        for (Method method : methods) {
            if (!method.getName().equals("echo")) {
                continue;
            }

            System.out.printf(
                    "%s %s(%s) bridge=%s synthetic=%s%n",
                    method.getReturnType().getSimpleName(),
                    method.getName(),
                    Arrays.toString(method.getParameterTypes()),
                    method.isBridge(),
                    method.isSynthetic());
        }

        Method interfaceMethod =
                Receiver.class.getDeclaredMethod("echo", Object.class);
        System.out.println(
                "Interface raw parameter: "
                        + interfaceMethod.getParameterTypes()[0].getTypeName());
        System.out.println(
                "Interface generic parameter: "
                        + interfaceMethod.getGenericParameterTypes()[0].getTypeName());

        Method bridge =
                StringReceiver.class.getDeclaredMethod("echo", Object.class);
        Method implementation =
                StringReceiver.class.getDeclaredMethod("echo", String.class);

        System.out.println("Bridge found: " + bridge.isBridge());
        System.out.println("Source method found: " + !implementation.isBridge());

        Receiver<String> receiver = new StringReceiver();
        System.out.println(receiver.echo("  hello  "));
    }
}
~~~

Compile and run on your JDK:

~~~sh
javac BridgeInspector.java
java BridgeInspector
~~~

Typical output with `javac`:

~~~text
Object echo([class java.lang.Object]) bridge=true synthetic=true
String echo([class java.lang.String]) bridge=false synthetic=false
Interface raw parameter: java.lang.Object
Interface generic parameter: T
Bridge found: true
Source method found: true
hello
~~~

Note here:

1. In source, `StringReceiver` only has one declaration `echo(String)`.
2. `getDeclaredMethods()` still sees `echo(Object)` because the class file has the compiler-generated bridge.
3. `Receiver.echo(T)` has raw parameter `Object`, while generic metadata describes it via type variable `T`.
4. `getDeclaredMethod("echo", Object.class)` returns the bridge; `getDeclaredMethod("echo", String.class)` returns the implementation.
5. Method order returned by Reflection **is not guaranteed**; the program sorts for readability.

This is illustrative output from `javac`; when building tools that analyze multiple compilers or non-Java bytecode sources, inspect actual flags rather than assuming the generated method count is always identical.

## 6. Reading `Method` APIs accurately

The relevant APIs remain fundamental to Reflection on modern JDKs:

| API | Information provided | Proper interpretation |
| --- | --- | --- |
| `getName()` | Method name | Insufficient alone to uniquely identify a method. |
| `getParameterTypes()` | `Class<?>[]` of runtime parameters | Based on descriptor types; generic type arguments are erased. |
| `getReturnType()` | `Class<?>` of runtime return type | Needed when distinguishing methods with identical name/parameters in the JVM. |
| `getGenericParameterTypes()` | `Type[]` describing generic declaration | May return `TypeVariable`, `ParameterizedType`, or `Class`. |
| `getGenericReturnType()` | `Type` describing generic return type | Does not imply type variables are substituted for a specific receiver type. |
| `isBridge()` | Whether it is a bridge method | Identifies intermediate compiler methods preserving overriding. |
| `isSynthetic()` | Whether it is a synthetic method | Identifies compiler/tool-generated elements not directly corresponding to source declarations per metadata definition. |
| `getDeclaringClass()` | Declaring class/interface | Important when distinguishing declared vs. inherited methods. |
| `toGenericString()` | Method description including type parameters if any | Suitable for diagnostics, not as a stable binary key. |

Example distinguishing `Class` and `Type` when a parameter is generic:

~~~java
import java.lang.reflect.Method;
import java.lang.reflect.Type;
import java.util.List;

class ListApi {
    public void handle(List<String> values) {
    }

    public static void inspect() throws ReflectiveOperationException {
        Method method = ListApi.class.getDeclaredMethod("handle", List.class);

        Class<?> raw = method.getParameterTypes()[0];
        Type generic = method.getGenericParameterTypes()[0];

        System.out.println(raw.getTypeName());     // java.util.List
        System.out.println(generic.getTypeName()); // java.util.List<java.lang.String>
    }
}
~~~

Generic metadata can be stored in the `Signature` attribute of a class file and read back by generic Reflection APIs. That **does not mean the JVM creates a distinct runtime class for `List<String>`**. If generic metadata is missing or unreadable, tools must handle what the class file actually provides rather than guessing type arguments.

### Another trap: superclass generics do not automatically specialize methods

If Reflection reads the method declared directly in `Receiver`:

~~~java
Method method = Receiver.class.getDeclaredMethod("echo", Object.class);
System.out.println(method.getGenericReturnType().getTypeName()); // T
~~~

You still get `T`, not automatically `String` just because you use `StringReceiver`. To infer the type argument of a specific inheritance relationship, you must analyze generic superclasses/interfaces via `getGenericSuperclass()`, `getGenericInterfaces()`, and the corresponding `Type` objects. This is a separate **type-variable resolution** step, not part of `Method.getReturnType()`.

## 7. How do bridge and synthetic differ?

These two flags answer two different questions:

- `isBridge()`: is the method marked as a **bridge** in the JVM?
- `isSynthetic()`: is the method marked as **synthetic**?

For a `javac`-generated bridge in the example above, both are typically `true`. However, a synthetic method is not necessarily a bridge; the compiler can generate synthetic methods for other implementation purposes.

| `isBridge()` | `isSynthetic()` | Practical interpretation |
| --- | --- | --- |
| `false` | `false` | Usually a declared method or a tool-generated method without the synthetic flag. Cannot prove with certainty it was hand-written in source. |
| `true` | `true` | Common case for a bridge generated by the Java compiler. |
| `false` | `true` | Synthetic method that is not a bridge, e.g., compiler-generated implementation helper. |
| `true` | `false` | Not the usual pattern for a `javac`-generated bridge; bytecode analysis tools should read actual flags instead of guessing. |

Details to avoid misunderstanding:

- `isSynthetic() == false` **does not prove** a method had a hand-written source declaration. The language and compiler can have other implicit declarations.
- `isBridge() == true` **does not prove** the class uses generics; covariant returns can also produce bridges.
- `isSynthetic() == true` does not itself state whether a method is safe to skip when invoking at runtime.
- A synthetic method may carry a compiler-chosen name; do not rely solely on name prefixes such as `lambda$` as a filter.

If the goal is presenting APIs intentionally declared by developers, you can filter bridge and synthetic methods. If the goal is accurately reflecting the class file, tracing dispatch paths, or diagnosing runtime failures, keep them and display their flags clearly.

## 8. Covariant return and `getDeclaredMethod` without a return type parameter

In the `IntegerValue` example earlier:

~~~java
Method[] all = IntegerValue.class.getDeclaredMethods();

for (Method method : all) {
    if (method.getName().equals("value")) {
        System.out.printf(
                "%s value() bridge=%s synthetic=%s%n",
                method.getReturnType().getSimpleName(),
                method.isBridge(),
                method.isSynthetic());
    }
}
~~~

A `javac` build typically contains:

~~~text
Integer value() bridge=false synthetic=false
Number value() bridge=true synthetic=true
~~~

Both methods are named `value` and take no parameters; they differ in return type. The `getDeclaredMethod("value")` API **does not let you pass a return type**. Under the `Class.getDeclaredMethod` contract, if multiple methods share the same name and parameter types, it chooses the one with a more specific return type than the others; if no unique choice can be made by that rule, an arbitrary one may be selected.

Therefore, to accurately inventory every method in a class file or locate a specific descriptor:

1. Call `getDeclaredMethods()`.
2. Filter by name and parameter list.
3. Also examine `getReturnType()`, `isBridge()`, and `isSynthetic()`.
4. Do not use array order or `toString()` strings as unique identifiers.

Note that `getDeclaredMethods()` only lists methods **declared by that class/interface**, without adding inherited methods. `getMethods()` is the broader public method listing including inherited members per Reflection rules; the two APIs are not interchangeable when building a contract inventory.

## 9. Java signature vs. method identification key in runtime tools

An API scanner for documentation may want to group methods according to their Java source declarations. Yet bytecode, proxy, or instrumentation tools may need to distinguish JVM entries with identical names and parameters but different return types.

Two ways to build keys:

| Problem | Information to consider |
| --- | --- |
| Grouping overloads by Java source | Name and parameter types; handle bridges/overrides separately. |
| Uniquely identifying a declared entry in a class file | Declaring class, name, runtime parameter list, and return type. |
| Presenting an API to users | Keep non-bridge/non-synthetic methods per explicit policy, handling inheritance and access permissions. |
| Investigating dispatch bugs or binary compatibility | Keep bridges, synthetics, and descriptor info. |

Because the JVM includes the return type in method descriptors, **do not merge two methods solely because they share a name and parameter array** when analyzing class files. On the other hand, do not display a bridge as an independent overload intentionally published by the API author.

### Example filter for a declared method list

~~~java
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public final class ApiMethodScanner {
    private ApiMethodScanner() {
    }

    public static List<Method> visibleDeclaredMethods(Class<?> type) {
        return Arrays.stream(type.getDeclaredMethods())
                .filter(method -> !method.isBridge())
                .filter(method -> !method.isSynthetic())
                .sorted(Comparator
                        .comparing(Method::getName)
                        .thenComparing(method ->
                                Arrays.toString(method.getParameterTypes()))
                        .thenComparing(method ->
                                method.getReturnType().getName()))
                .toList();
    }
}
~~~

This filter is a **presentation policy** aimed at omitting typical compiler-generated methods. It does not strictly reconstruct source code, does not resolve overrides or type-variable bindings, and should not be applied to every tool. For frameworks that need to invoke bridges by erased descriptors or bytecode analysis tools, keep bridges in the dataset.

## 10. Finding the exact method once generics are erased

Suppose we have:

~~~java
class UserListApi {
    public void process(java.util.List<String> users) {
    }
}
~~~

Correct lookup:

~~~java
Method method = UserListApi.class.getDeclaredMethod(
        "process", java.util.List.class);
~~~

You cannot write `List<String>.class`. Reflection method lookup requires `Class<?>...` of the runtime parameter types.

Similarly:

~~~java
class BoundedApi<T extends Number> {
    public T scale(T value) {
        return value;
    }
}
~~~

Correct lookup is:

~~~java
Method method = BoundedApi.class.getDeclaredMethod("scale", Number.class);
~~~

This is a direct consequence of erasure: `T extends Number` becomes `Number` in the runtime parameter and return type.

### Mind generic methods and overloads

When scanning multiple methods with the same name, compare the entire `getParameterTypes()` list in order. Parameter count, primitive/boxed types, arrays, and varargs all affect method identification. Varargs is also an array form in the descriptor; `Method.isVarArgs()` indicates the method was declared with variable-arity syntax.

Do not try to find an overload by name and take the "first method" from `getDeclaredMethods()`. The API makes no guarantee on array ordering, and a bridge can cause a name to appear multiple times.

## 11. Inspecting descriptors and JVM flags directly with `javap`

Reflection provides the runtime view; `javap` lets you cross-check the compiled class file.

After compiling `BridgeInspector.java`:

~~~sh
javac BridgeInspector.java
javap -p -v 'BridgeInspector$StringReceiver'
~~~

The binary name of a nested class contains `$`; single quotes in the command keep the shell from treating it as variable expansion. On Windows PowerShell, single-quoted strings work as well.

In `javap -v` output, look for the two `echo` versions:

~~~text
public java.lang.String echo(java.lang.String);
  descriptor: (Ljava/lang/String;)Ljava/lang/String;

public java.lang.Object echo(java.lang.Object);
  descriptor: (Ljava/lang/Object;)Ljava/lang/Object;
  flags: ... ACC_BRIDGE, ACC_SYNTHETIC ...
~~~

Besides descriptor, `javap` can display the `Signature` attribute for generic declaration info. Remember that `Signature` describes generic metadata; descriptor describes the JVM's input/output types.

Do not hard-code the full flag list or line numbers in `javap` output: formatting details can differ across compilers/JDKs. Cross-check the core facts: descriptor, `ACC_BRIDGE`, `ACC_SYNTHETIC`, and the actual target method invoked by the bridge.

## 12. Example of `ClassCastException` through a bridge

A bridge can perform a cast from the erased type to the implementation's specific type. If a caller uses a raw type and passes the wrong value, the error can blow up **inside the bridge**:

~~~java
@SuppressWarnings({"rawtypes", "unchecked"})
static void demonstrateUnsafeRawCall() {
    BridgeInspector.Receiver raw =
            new BridgeInspector.StringReceiver();

    raw.echo(42); // Can throw ClassCastException in the bridge.
}
~~~

This example intentionally uses an unsafe raw type to explain behavior, **not as a pattern to adopt**. With normal `Receiver<String>`, the Java compiler checks argument types and rejects passing `Integer`.

The stack trace may mention a method of the same name that you do not see in source. When that happens, check `isBridge()` or `javap` to identify the actual intermediate method. A bridge throwing `ClassCastException` in a raw-type scenario is not a compiler bug: it is the consequence of a call violating the type contract.

## 13. Testing Reflection contracts instead of checking method names

A Reflection test for the `BridgeInspector` example can verify:

~~~java
Method raw = BridgeInspector.StringReceiver.class
        .getDeclaredMethod("echo", Object.class);
Method specific = BridgeInspector.StringReceiver.class
        .getDeclaredMethod("echo", String.class);

if (!raw.isBridge() || !raw.isSynthetic()) {
    throw new AssertionError("Missing expected javac bridge flags");
}
if (specific.isBridge()) {
    throw new AssertionError("Implementation must not be a bridge");
}
if (raw.getReturnType() != Object.class) {
    throw new AssertionError("Wrong erased return type");
}
if (specific.getReturnType() != String.class) {
    throw new AssertionError("Wrong implementation return type");
}

Method declaration = BridgeInspector.Receiver.class
        .getDeclaredMethod("echo", Object.class);
if (!declaration.getGenericReturnType().getTypeName().equals("T")) {
    throw new AssertionError("Expected generic type variable T");
}
~~~

This is a test tailored to the example compiled with `javac` as described above. For frameworks processing class files from multiple languages/compilers, test criteria must be adjusted to the goal: analyzing JVM descriptors/flags or presenting Java source-level APIs.

Distinguish three test categories:

| What to verify | Method |
| --- | --- |
| Generic source contract | Compile Java source and verify the compiler rejects invalid name clashes. |
| Reflection contract | Call `getDeclaredMethods()`, check raw/generic types and bridge/synthetic flags. |
| Runtime dispatch | Invoke through interface/parent type; confirm the right implementation executes. |

To inspect the class file, use `javap -v -p` manually or within an appropriate test environment.

## 14. Common errors and how to handle them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `getDeclaredMethods()` returns more same-named methods than source. | Compiler generated bridge/synthetic methods. | Read `isBridge()`, `isSynthetic()`, parameter and return types. |
| Cannot find `process(List<String>)`. | Reflection looks up by raw/erased `Class`. | Use `List.class`. |
| Cannot find `echo(String)` on interface `Receiver<T>`. | Interface declaration erased to `echo(Object)`. | Look up `Object.class` on interface; `String.class` on implementation. |
| API doc generator displays two misleading overloads. | Bridge listed as a user-written method. | Filter bridges in presentation layer; keep raw data for diagnostics. |
| Comparing methods only by name and parameters misses an entry. | Can have identical name/parameters but different return in JVM. | Include `getReturnType()` when bytecode identity is needed. |
| `isSynthetic()` is true while `isBridge()` is false. | Synthetic serves a purpose other than a bridge. | Use the exact flag; do not assume all synthetics are bridges. |
| `getGenericReturnType()` returns `T`, not `String`. | Method was read from original generic declaration. | Analyze generic supertypes of concrete class if binding is needed. |
| Picking first method from array to select overload. | Order of `getDeclaredMethods()` is unspecified. | Filter full signature and sort if stable display is needed. |
| Raw-type call throws `ClassCastException`. | Bridge casts to implementation type. | Use safe generic types; inspect casts and stack traces. |

## 15. Workflow for identifying executable signatures in projects

1. **Define scan scope:** declared methods of one class or all public/inherited methods.
2. **Read all properties:** name, runtime parameter types, return type, declaring class, bridge and synthetic flags.
3. **Do not assume Reflection order:** sort when generating documentation or snapshot tests.
4. **Separate raw and generic views:** use `getParameterTypes()` for runtime lookup; use `getGenericParameterTypes()` to interpret generic metadata.
5. **Account for type erasure:** type variables become their first bound; type arguments are removed from raw classes.
6. **Recognize bridges:** understand their relation to generic overriding or covariant returns; keep bridges when verifying dispatch.
7. **Apply filters per goal:** hide bridge/synthetic for API docs if appropriate; keep them in class file analysis.
8. **Cross-check bytecode when ambiguous:** use `javap` to inspect descriptors and JVM access flags.
9. **Test behavior:** invoke through an interface or superclass to confirm dynamic dispatch works properly.
10. **Document contracts clearly:** only publish Reflection facts the tool truly guarantees; do not guess source code from method names or counts.

## 16. Practice exercises

### Exercise 1: Predict erasure

For the three declarations below, determine `getParameterTypes()`, `getReturnType()`, and explain why:

~~~java
<T> T identity(T value) { return value; }

<T extends Number> T twice(T value) { return value; }

<T extends Number & Comparable<T>> T bound(T value) { return value; }
~~~

**Hint:** unbounded `T` becomes `Object`; `T` with leftmost bound `Number` becomes `Number`.

### Exercise 2: Inventory bridges

Compile `BridgeInspector.java`, run the program, and record for each `echo` method:

- Runtime parameter types.
- Runtime return type.
- `isBridge()` and `isSynthetic()`.
- Generic return type on the interface declaration.

Explain why `StringReceiver` has two `echo` methods in bytecode even though only one was written in source.

### Exercise 3: Covariant return

Compile `BaseValue` and `IntegerValue`. Use `getDeclaredMethods()` to find `value`; compare return type, bridge flag, and synthetic flag. Explain why this case can generate a bridge even without generics.

### Exercise 4: Test a name clash

Try declaring `save(List<String>)` and `save(List<Integer>)` in the same class. Predict the compiler error and explain via erasure. Then rename one method or change runtime parameter types so the program is valid.

### Exercise 5: Write an API scanner

Write a program listing a class's declared methods, stably sorted, with an `includeGenerated` option. When `includeGenerated=false`, filter bridge and synthetic methods; when true, print raw descriptors and flags. Compare results with `javap`.

### Exercise 6: Diagnose raw types

Call `Receiver` through a raw type with a wrong-type argument and observe the stack trace. Determine whether the bridge performs a cast. Explain why calling through `Receiver<String>` lets the compiler catch this error before runtime.

**Self-check:** distinguish source signature/JVM descriptor; predict erasure accurately; identify bridge/synthetic properly; do not count bridges as explicit overloads; do not treat generic metadata as distinct runtime classes; preserve generated methods when analyzing bytecode.

## 17. Remember

- **Type erasure is a Java generics rule:** `List<String>` has raw runtime class `List`, unbounded `T` becomes `Object`, bounded `T` becomes its leftmost bound.
- **Bridge methods preserve overriding/dynamic dispatch** when erased types or covariant returns cause an implementation's descriptor to differ from the descriptor being satisfied.
- **`isBridge()` and `isSynthetic()` are two distinct properties.** `javac`-generated bridges usually have both flags; synthetic does not necessarily mean bridge.
- **`getDeclaredMethods()` can return methods not in source** and guarantees no ordering.
- **`getParameterTypes()`/`getReturnType()` describe runtime types; `getGenericParameterTypes()`/`getGenericReturnType()` read generic declaration info.**
- **Java signatures do not use return type to distinguish overloads, whereas JVM descriptors include return types.** Class file analysis tools must inspect return types too.
- **Do not filter bridges unconditionally.** Hide them when presenting APIs if appropriate, but keep them when analyzing bytecode, runtime calls, and binary compatibility.
- **Verifying with source, Reflection, and `javap`** accurately distinguishes language, compiler, and JVM contracts on your JDK.

## Official references

- [Oracle Java SE 27 — Method API: isBridge, isSynthetic, generic parameter/return types](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html).
- [Oracle Java SE 27 — Class API: getDeclaredMethods and getDeclaredMethod](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html).
- [Java Language Specification 27 — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.6).
- [Dev.java — Type Erasure and Bridge Methods](https://dev.java/learn/generics/type-erasure/).
- [Java Virtual Machine Specification 27 — Method Descriptors (§4.3.3)](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.3.3).
