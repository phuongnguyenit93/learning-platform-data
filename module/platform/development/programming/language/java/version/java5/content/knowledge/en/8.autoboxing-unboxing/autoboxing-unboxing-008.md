# Boxing in Overload Resolution

## 1. Why does boxing affect overloading?

When a class has multiple methods **with the same name but different parameter lists** (*method overloading*), the Java compiler must choose a suitable declaration for each call. Since Java 5, automatic conversion between primitive types and wrapper classes (*autoboxing/unboxing*) creates additional possibilities for parameter matching:

- **Boxing:** `int` → `Integer`, `long` → `Long`, `boolean` → `Boolean`, ...
- **Unboxing:** `Integer` → `int`, `Long` → `long`, `Boolean` → `boolean`, ...
- **Widening primitive:** `int` → `long`, `float`, or `double`.
- **Widening reference:** `Integer` → `Number` or `Object`.

For example, if both `calculate(long)` and `calculate(Integer)` exist, the call `calculate(10)` will select `calculate(long)`. This easily surprises developers if they only notice that `10` can be boxed to `Integer`.

**Core principle:** Java selects overloads **at compile time**, based on the static types of the argument expressions and the phases of checking method applicability. Java does not try all conversions and then pick the method that looks "closest in type"; the order of phases determines which methods are considered first. This mechanism is still used in modern Java.

## 2. Three method-selection phases

According to the *Java Language Specification* (JLS, Section 15.12.2), when finding callable methods, the compiler processes sequentially:

| Phase | Permitted to match parameters | Not yet permitted |
| --- | --- | --- |
| **1. Strict invocation** | Direct type match; primitive widening (`int` → `long`); reference widening (`Integer` → `Number`/`Object`) and other strict conversions per JLS | Boxing, unboxing, and passing arguments by expanding `varargs` |
| **2. Loose invocation** | Phase 1 conversions, plus boxing, unboxing; boxing then reference widening; unboxing then primitive widening | Expanding `varargs` |
| **3. Variable arity** | Calling a `T...` method with a variable number of arguments, with valid conversions for each element | Only considered if neither phase 1 nor phase 2 has applicable candidates |

As soon as a phase finds at least one applicable method, Java stops searching later phases and picks **the most specific method** among the candidates of that phase. If a unique most specific method cannot be determined, the call may fail to compile as *ambiguous*.

Therefore, with an `int` input, **primitive widening usually beats boxing**, whereas with an `Integer` input, **reference widening can beat unboxing**. This is the outcome of the overload-checking phases, not a rigid ranking table for all conversions.

> Note: a method declared `int...` still has parameter type `int[]` when examined under *fixed arity*. If an entire `int[]` array is passed, this method can be selected right in phase 1; only expanding individual arguments into array elements belongs to phase 3.

## 3. Complete example: predict output before running

Create `BoxingOverloadDemo.java`:

```java
public class BoxingOverloadDemo {
    static String choose(long value) {
        return "long";
    }

    static String choose(Integer value) {
        return "Integer";
    }

    static String accept(Object value) {
        return "Object";
    }

    static String accept(int value) {
        return "int";
    }

    static String log(Integer value) {
        return "Integer";
    }

    static String log(int... values) {
        return "int...";
    }

    public static void main(String[] args) {
        int primitive = 7;
        Integer wrapper = Integer.valueOf(7);

        System.out.println(choose(primitive));    // long
        System.out.println(choose(wrapper));      // Integer

        System.out.println(accept(primitive));    // int
        System.out.println(accept(wrapper));      // Object

        System.out.println(log(primitive));       // Integer
        System.out.println(log(1, 2));            // int...
        System.out.println(log(new int[] {1}));   // int...
    }
}
```

Run with `javac BoxingOverloadDemo.java`, then `java BoxingOverloadDemo`. Output:

```text
long
Integer
int
Object
Integer
int...
int...
```

Explanation of each case:

| Call | Selected method | Why? |
| --- | --- | --- |
| `choose(primitive)` with `int` | `choose(long)` | `int` → `long` is valid right in phase 1; `int` → `Integer` requires phase 2 |
| `choose(wrapper)` with `Integer` | `choose(Integer)` | Direct match in phase 1; `Integer` → `long` requires unboxing and widening in phase 2 |
| `accept(primitive)` | `accept(int)` | Direct match in phase 1; calling `accept(Object)` requires boxing then reference widening |
| `accept(wrapper)` | `accept(Object)` | `Integer` → `Object` is reference widening in phase 1; `accept(int)` requires unboxing in phase 2 |
| `log(primitive)` | `log(Integer)` | Boxing to call the single-parameter method in phase 2; `log(int...)` in argument-expanding form must wait for phase 3 |
| `log(1, 2)` | `log(int...)` | No two-parameter overload applies in phase 1 or 2; uses `varargs` in phase 3 |
| `log(new int[] {1})` | `log(int...)` | Argument is already `int[]`, matches array type in phase 1, no `varargs` expansion needed |

**Memorable point:** in `accept(wrapper)`, Java chooses `Object` even though `int` seems to represent the same numeric value. Phase 1 rules permit reference widening before considering unboxing.

## 4. "Most specific" is only compared within the chosen phase

Suppose we have two overloads both applicable via reference conversions:

```java
static String describe(Number value) {
    return "Number";
}

static String describe(Integer value) {
    return "Integer";
}

// ...
Integer count = Integer.valueOf(5);
System.out.println(describe(count));  // Integer
```

Both methods are valid in phase 1. Within that group, `Integer` is more specific than `Number`, so `describe(Integer)` is chosen.

Similarly, if `read(int)` and `read(long)` exist, the call `read(5)` selects `read(int)`: both are valid in phase 1, yet `int` is more specific than `long` under method comparison rules.

One cannot conclude from this that overloads with wrapper parameters always win, or that a method using fewer conversions in any phase always wins. **You must find the first phase with candidates before evaluating specificity.**

## 5. Declared type matters more than runtime object type

Consider two overloads:

```java
static String route(Object value) {
    return "Object";
}

static String route(Integer value) {
    return "Integer";
}

// ...
Object a = Integer.valueOf(10);
Integer b = Integer.valueOf(10);

System.out.println(route(a));          // Object
System.out.println(route(b));          // Integer
System.out.println(route((Integer) a)); // Integer
```

Even though `a` currently refers to an `Integer` object, the **static** type of `a` is `Object`. The compiler therefore selects `route(Object)`. Casting to `Integer` changes the static type of the expression at the call site, thus selecting a different overload; a cast can still cause `ClassCastException` if the actual object is incompatible.

Do not confuse **overloading** with **overriding**: choosing an overload signature is compile-time work; once an instance method has been chosen and has an appropriate override, dynamic dispatch can choose the implementation according to the receiver object at runtime.

## 6. Pitfalls to recognize

### 6.1. `null` can cause ambiguity or lead to failed unboxing

`null` can be passed to reference parameters, but cannot automatically unbox to `int`:

```java
static String identify(Integer value) {
    return "Integer";
}

static String identify(Long value) {
    return "Long";
}

// identify(null);           // Lỗi biên dịch: ambiguous
identify((Integer) null);    // Chọn identify(Integer)
identify((Long) null);       // Chọn identify(Long)
```

If an overload is chosen that requires unboxing a wrapper variable equal to `null`, the error occurs **at runtime**, before entering the method body:

```java
static void calculate(int value) {
    System.out.println("int");
}

static void calculate(long value) {
    System.out.println("long");
}

// ...
Integer missing = null;
calculate(missing); // Chọn calculate(int), nhưng ném NullPointerException
```

Because there is no overload taking a reference, both candidates need phase 2; `calculate(int)` is more specific. Unboxing `missing` from `null` causes `NullPointerException`. If an `calculate(Object)` overload is added, that method could be selected in phase 1 and avoid the unboxing step in this call.

### 6.2. Not all conversions are automatically combined

There is no automatic `int` → `long` → `Long` rule to match a `Long` parameter in a method call. Likewise, `Integer` is not automatically unboxed to `int`, widened to `long`, and boxed back to `Long`:

```java
static void onlyLong(Long value) {
    System.out.println(value);
}

// onlyLong(1);                   // Lỗi biên dịch: int không tự thành Long
// onlyLong(Integer.valueOf(1));  // Lỗi biên dịch: Integer không tự thành Long

onlyLong(1L);                     // Hợp lệ: long -> Long
onlyLong(Long.valueOf(1L));       // Hợp lệ: Long -> Long
```

Common valid chains are **boxing followed by reference widening** (`int` → `Integer` → `Number`) or **unboxing followed by primitive widening** (`Integer` → `int` → `long`).

Nor should you mistakenly apply rules from *assignment context* to method calls. For example, `Byte b = 1;` can be valid thanks to constant rules in assignments, whereas calling `onlyByte(1)` on a method taking only `Byte` does not automatically perform `int` → `byte` → `Byte`.

### 6.3. `varargs` and `null` create hard-to-read cases

With the two overloads `log(Integer)` and `log(int...)` from the first example:

```java
log(1);                // Chọn log(Integer) (pha 2)
log();                 // Chọn log(int...) (pha 3)
// log(null);          // Lỗi biên dịch: Integer và int[] đều nhận null
log((Integer) null);   // Chọn log(Integer)
log((int[]) null);     // Chọn log(int...) theo dạng mảng (pha 1)
```

In `log(null)`, the method `log(int...)` is treated as `log(int[])` during fixed-arity checking. `Integer` and `int[]` are two reference types with no specificity relationship between them, so the call is ambiguous. Casting helps the compiler choose the signature, yet passing a `null` array into the body of `log(int...)` still requires null handling if the code intends to access the array.

### 6.4. Adding an overload can change the behavior of existing calls

Suppose initially an API only provides `format(Object)` and calling `format(Integer.valueOf(9))` yields general formatting. If the library adds `format(Integer)`, that exact same call when **recompiled** may pick the new method because `Integer` is more specific than `Object` in phase 1. Therefore, adding an overload is an API change that must be reviewed at call sites, even without modifying the names or parameters of old methods.

## 7. Applying this when designing modern Java APIs

1. **Prefer clear signatures.** Avoid creating overloads differing only in `int`/`Integer` or `Object`/`int` if callers will find it hard to predict which method runs. Separate names can be used to express the meaning of each operation.
2. **Specify `null` values clearly.** Wrappers allow null, primitives do not. Check for null before unboxing if null is possible input.
3. **Do not rely on casts to patch confusing designs.** Casting at the call site is useful when you need to deliberately pick an overload, but an API is easier to use when ambiguous signatures are avoided.
4. **Be careful when adding overloads to shared libraries.** Re-verify calls with arguments that are wrappers, primitives, `null`, arrays, and `varargs`; resolution outcomes can change after recompilation.
5. **Read declared types, do not infer from runtime values.** When analyzing bugs, determine the static type of each argument and write down the first phase that has applicable methods.

A quick review process when encountering an unpredictable call: write down the overload signatures → write down the static type of each argument → check phase 1 candidates → if empty, check phase 2 → if still empty, check phase 3 → within the selected phase, find the most specific method or identify ambiguity.

## 8. Self-check

Given the program:

```java
public class Quiz {
    static String m(long value) { return "long"; }
    static String m(Integer value) { return "Integer"; }
    static String m(Object value) { return "Object"; }

    public static void main(String[] args) {
        Integer a = Integer.valueOf(3);
        Object b = a;

        System.out.println(m(3));
        System.out.println(m(a));
        System.out.println(m(b));
        System.out.println(m(null));
    }
}
```

**Predict the four output lines before checking the answer.**

**Answers and explanations:**

```text
long
Integer
Object
Integer
```

- `m(3)`: `int` → `long` in phase 1; boxing to `Integer` lies in phase 2.
- `m(a)`: `Integer` matches directly and is more specific than `Object` in phase 1.
- `m(b)`: the static type of `b` is `Object`, so `m(Object)` is chosen.
- `m(null)`: `null` does not match `long`; among reference overloads, `Integer` is more specific than `Object`.

## 9. Standard reference documentation

- [JLS 15.12.2 — Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.12.2): three applicability phases and most-specific method selection rules.
- [JLS 5.3 — Invocation Contexts](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html#jls-5.3): conversions that can occur when passing arguments.
- [JLS 5.1.7 — Boxing Conversion](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html#jls-5.1.7) and [JLS 5.1.8 — Unboxing Conversion](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html#jls-5.1.8): boxing/unboxing mechanics.

The rules presented here originated in Java 5 and continue to be relevant when reading, maintaining, and designing Java code today.
