# Varargs and Overload Resolution

**Varargs** (variable-length arguments) was added in Java 5 to allow passing a flexible number of arguments to a method. Java 5 also introduced autoboxing/unboxing, so when writing **overloading**, a call can sometimes match multiple versions accepting primitive values, wrappers, arrays, or varargs simultaneously. The result is decided by compiler rules, not by guessing "the version that looks most like the argument".

For example, a logging API might accept one message, a set of messages, or additional options. If overloads are poorly designed, calls with `null`, arrays, or zero arguments may select an unexpected method or fail to compile.

**Lesson goals:** understand that varargs is represented as an array, know that Java prioritizes overloads in stages, predict behavior with primitives/wrappers, arrays, and `null`, and design overloaded APIs that are easy to use in modern Java. The lesson uses only mechanisms still useful today; examples mainly use Java 5+ syntax.

## 1. Varargs is essentially an array parameter

Declaration:

```java
static int sum(int... values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

It can be called in the following ways:

```java
sum();                          // 0
sum(10);                        // 10
sum(10, 20, 30);                // 60
sum(new int[] {10, 20, 30});    // 60
```

In the method body, `values` has type `int[]`. The `...` syntax only lets the compiler **pack extra arguments into an array** at a varargs call. Callers can also pass a compatible existing array.

The following two declarations have the same parameter form after compilation:

```java
static void printAll(String... messages) { }
// Tương đương về kiểu tham số:
// static void printAll(String[] messages) { }
```

Therefore, you **cannot** declare both `printAll(String...)` and `printAll(String[])` in the same class: the compiler reports a duplicate method signature. The difference is that the method declared with `...` allows variable-arity calling syntax.

Syntax constraints:

- A method has at most **one varargs parameter**.
- The varargs parameter must be at the **end of the parameter list**: `void log(String tag, Object... args)` is valid.
- You cannot declare `void log(Object... args, String tag)` or `void log(String... a, Integer... b)`.
- The array created for a varargs call can be empty; it is not necessary to pass at least one element.

A method with varargs can still be invoked in **fixed-arity form** when the last argument is a compatible array. Recognizing this distinction is key to understanding overloading.

## 2. How Java selects an overload: three phases

For an overloaded method call, the compiler determines applicable methods based on **the method name, static types of the arguments, and invocation context**. Summary of the selection process applied to typical examples:

| Phase | What the compiler checks | What conversions are allowed? |
| --- | --- | --- |
| **1. Fixed arity, strict invocation** | Methods applicable when argument count matches parameter count; varargs is viewed as an array parameter | Allows strict conversions such as widening primitive (`int` -> `long`), widening reference (`String` -> `Object`), without boxing/unboxing |
| **2. Fixed arity, loose invocation** | Only checked if phase 1 yields no matching method | Additionally allows boxing, unboxing, and certain related conversions |
| **3. Variable arity** | Only checked if neither phase 1 nor phase 2 yields a matching method | Allows expanding trailing arguments into the varargs parameter, possibly with appropriate type conversions |

At the **first phase that has valid candidates**, Java selects the **most specific** method among the candidates of that phase. If a single most specific candidate cannot be found, the call may be **ambiguous and cause a compile error**. The compiler does not move to a later phase to "break a tie".

This is a priority order by **applicability phase**, not a global ranking table of individual conversions. In particular, a method declared with varargs can still be chosen in phase 1 or 2 if the call passes a matching array.

### Example 1: Widening is considered before boxing

```java
class ChooseExample {
    static void choose(long value) {
        System.out.println("long");
    }

    static void choose(Integer value) {
        System.out.println("Integer");
    }

    static void choose(int... values) {
        System.out.println("int...");
    }

    public static void main(String[] args) {
        choose(7);                   // long
        choose(Integer.valueOf(7));  // Integer
        choose();                    // int...
        choose(7, 8);                // int...
    }
}
```

Explanation of each call:

1. `choose(7)`: the argument is `int`. `choose(long)` accepts widening `int` -> `long` in phase 1. `choose(Integer)` requires boxing, while `choose(int...)` requires varargs packing. Result: **`long`**.
2. `choose(Integer.valueOf(7))`: the static argument type is `Integer`. The `choose(Integer)` overload matches directly in phase 1. Result: **`Integer`**.
3. `choose()`: fixed-arity overloads both require one argument; only `choose(int...)` accepts zero arguments in phase 3.
4. `choose(7, 8)`: only the varargs overload accepts two arguments.

Note: `Integer` is not "favored" over `long` just because the value `7` is written as an integer literal.

### Example 2: A single-parameter method normally wins a one-argument call

```java
class CountExample {
    static void count(int value) {
        System.out.println("one: " + value);
    }

    static void count(int... values) {
        System.out.println("many: " + values.length);
    }

    public static void main(String[] args) {
        count(5);                // one: 5
        count();                 // many: 0
        count(5, 6);             // many: 2
        count(new int[] {5});    // many: 1
    }
}
```

With `count(5)`, the `count(int)` overload applies in phase 1; the `count(int...)` overload does not match in fixed-arity form because `int` is not `int[]`. Thus, phase 3 is not considered. With `count(new int[] {5})`, only the varargs overload accepts an `int[]` array, and this call applies **in fixed-arity form**, without needing to create another array to wrap one element.

Do not misunderstand the rule as "a method with `...` always has lower priority than every other method". What matters is **how that method applies to the specific call under consideration**.

## 3. Varargs can be selected immediately as an array-accepting overload

Consider two overloads:

```java
class MessageExample {
    static void send(Object message) {
        System.out.println("single object");
    }

    static void send(Object... messages) {
        System.out.println("array: " + messages.length);
    }

    public static void main(String[] args) {
        send("hello");                           // single object
        send("hello", "world");                  // array: 2
        send(new Object[] {"hello", "world"});   // array: 2
        send((Object) new String[] {"a", "b"});   // single object
    }
}
```

Reasons:

- `send("hello")`: `String` can widen to `Object` right in phase 1; varargs is not needed yet. The single-`Object` overload is chosen.
- `send("hello", "world")`: two arguments only match the variable-arity form of `Object...`.
- `send(new Object[] {...})`: the argument has type `Object[]`, matching the array parameter of `Object...`; this overload applies in phase 1 and is more specific than `send(Object)` because `Object[]` is a subtype of `Object`.
- `send((Object) new String[] {...})`: casting to `Object` causes the single-`Object` overload to be selected. The `String[]` array itself becomes **one single object** in this call.

Thus, when forwarding an array to a varargs API, determine whether you want to **pass each element of the array** or **pass the whole array as one argument**.

### Array forwarding and cast syntax

```java
static void accept(Object... values) {
    System.out.println(values.length);
}

static void forward(Object[] values) {
    accept(values);          // Chuyển tiếp toàn bộ phần tử, không lồng mảng
    accept((Object) values); // Một phần tử: chính đối tượng mảng
    accept(new Object[] {values}); // Cũng là một phần tử
}
```

For example, `forward(new Object[] {"A", "B"})` prints `2`, `1`, `1` in order. `accept(values)` uses the existing array in fixed-arity form; `accept((Object) values)` creates a varargs array with exactly one element holding a reference to `values`.

In code reviews, an `(Object)` cast at a varargs call site usually carries the clear meaning **do not unpack the array into elements**.

## 4. `null` calls: a null array or a single null element?

`null` is a special case because it can convert to **any reference type**. With varargs, the same `null` literal can represent a null array or a single null element depending on context and casting.

Continuing with the `send(Object)` and `send(Object...)` overloads:

```java
class NullExample {
    static void send(Object value) {
        System.out.println("object");
    }

    static void send(Object... values) {
        System.out.println(values == null ? "null array" : values.length);
    }

    public static void main(String[] args) {
        send(null);             // null array
        send((Object) null);    // object
        send((Object[]) null);  // null array
        send(new Object[] {null}); // 1
    }
}
```

In `send(null)`, both `Object` and `Object[]` are reference parameters applicable in phase 1. `Object[]` is more specific than `Object`, so Java selects `send(Object...)` **in array-accepting form**, and the `values` parameter is `null`. The Java compiler usually emits a warning about a *non-varargs call for last parameter* and suggests a cast to clarify intent.

The differences:

| Expression | Selected overload | Value observed inside the method |
| --- | --- | --- |
| `send(null)` | `send(Object...)` | `values == null` |
| `send((Object) null)` | `send(Object)` | `value == null` |
| `send((Object[]) null)` | `send(Object...)` | `values == null` |
| `send(new Object[] {null})` | `send(Object...)` | Array of length 1, first element is `null` |
| `send()` | `send(Object...)` | Array of length 0 |

If the varargs method executes `values.length` when `values == null`, the program will throw `NullPointerException`. **Varargs does not guarantee that the parameter array is always non-`null`.** For APIs you design, you can reject `null` input with `Objects.requireNonNull(values)`, or define other behavior per contract. When calling APIs, use casts or explicit arrays to avoid misunderstandings.

## 5. Two varargs overloads can be ambiguous

Consider two overloads without a subtype relationship:

```java
class AmbiguousExample {
    static void process(String... values) {
        System.out.println("String...: " + values.length);
    }

    static void process(Integer... values) {
        System.out.println("Integer...: " + values.length);
    }

    public static void main(String[] args) {
        process("x");                     // String...: 1
        process(42);                      // Integer...: 1
        process(new String[0]);           // String...: 0
        process((Integer[]) null);        // chọn Integer..., mảng null
        process((String) null);           // chọn String..., mảng dài 1

        // process();    // LỖI BIÊN DỊCH: mơ hồ giữa hai overload
        // process(null); // LỖI BIÊN DỊCH: cả String[] và Integer[] nhận null
    }
}
```

With `process()`, both `String...` and `Integer...` apply under variable arity; there is no unique most specific overload. With `process(null)`, both `String[]` and `Integer[]` accept `null` in fixed-arity form; neither array type is a subtype of the other. The result is a **compile-time error**, not a runtime error.

Intent can be clarified:

```java
process(new String[0]);        // Nhóm String, không phần tử
process(new Integer[0]);       // Nhóm Integer, không phần tử
process((String[]) null);      // Nhóm String, mảng null
process((Integer[]) null);     // Nhóm Integer, mảng null
```

In public APIs, having multiple varargs overloads for unrelated types makes empty or `null` calls hard to use. It is usually better to choose **different method names** or provide a clearer argument model.

### An ambiguity example unrelated to varargs

```java
static void display(String text) { }
static void display(Integer number) { }

// display(null); // LỖI BIÊN DỊCH: String và Integer không kiểu nào cụ thể hơn

display((String) null); // Chọn overload nhận String
```

This shows that `null` and overloading already require caution; varargs adds array and element scenarios that make outcomes harder to predict.

## 6. Combining boxing, unboxing, widening, and varargs

Java 5 brought both varargs and autoboxing, so overloads can produce multiple candidates across different phases.

### 6.1. Primitive widening is considered before boxing

```java
static void select(long n) {
    System.out.println("long");
}

static void select(Integer n) {
    System.out.println("Integer");
}

select(5);                  // long
select(Integer.valueOf(5)); // Integer
```

With `select(5)`, the compiler picks widening `int` -> `long` in phase 1 instead of boxing `int` -> `Integer` in phase 2.

### 6.2. Fixed-arity boxing/unboxing is considered before variable arity

```java
static void record(Integer value) {
    System.out.println("boxed single");
}

static void record(long... values) {
    System.out.println("varargs: " + values.length);
}

record(10);         // boxed single
record(10L, 20L);   // varargs: 2
```

`record(10)` has no matching method in phase 1: `record(Integer)` requires boxing and `record(long...)` does not accept `int` as a `long[]` array. Phase 2 allows `record(Integer)`; therefore **it does not proceed to phase 3** even though `int` could widen to `long` to fit into varargs.

### 6.3. Static type at the call site determines overload selection

```java
static void inspect(Object value) {
    System.out.println("Object");
}

static void inspect(String value) {
    System.out.println("String");
}

Object text = "hello";
inspect(text);            // Object
inspect((String) text);   // String
```

Although the actual object is `String`, the `text` variable is declared as `Object`. Overload selection occurs at **compile time** based on static types; the JVM only performs dynamic dispatch for **overriding** the selected signature (if applicable). Do not confuse overload resolution with runtime polymorphism.

## 7. Designing overloaded APIs with varargs

Overloads like the following, though short, can make an API unpredictable:

```java
static void publish(Object item) { }
static void publish(Object... items) { }
```

A call passing one string goes to `publish(Object)`; passing an `Object[]` array goes to `publish(Object...)`; passing `null` also goes to `publish(Object...)`. API users must know detailed rules to understand the program accurately.

A clearer design separates the meanings:

```java
static void publishOne(Object item) {
    // Xử lý một đối tượng.
}

static void publishAll(Object... items) {
    // Xử lý không hoặc nhiều đối tượng.
}
```

Or you can provide an overload accepting `Collection` when data is already in collection form:

```java
static void publishAll(java.util.Collection<?> items) {
    // Xử lý collection theo hợp đồng của ứng dụng.
}
```

`Collection<?>` is an appropriate type if the API receives dynamic data and does not need varargs syntax. However, `Collection` is not synonymous with varargs: it has its own characteristics regarding ordering, mutability, null, and storage structure, so the contract must be clearly documented.

### Design principles worth applying

1. **Separate "one" and "many" meanings** when the two behaviors differ; clear names eliminate hard-to-predict overload selection scenarios.
2. If both fixed and varargs versions are needed, test calls with **0 arguments, 1 argument, multiple arguments, arrays, `null`, primitives, and wrappers**.
3. Avoid creating multiple varargs overloads with unrelated element types if empty or `null` calls can occur.
4. Do not assume `null` will be packed into one element; when needed, pass `new Object[] {null}` or cast explicitly.
5. Treat overload resolution as a **compile-time rule**; changing a variable's declared type can change which method gets called.
6. For public APIs, consider source compatibility impact: adding a new overload can make previously valid calls **ambiguous** upon recompilation.

### When is varargs a good choice?

Varargs suits helpers accepting a small list of values with the same meaning, such as building search criteria, passing fields to display, or passing formatting arguments. It is less suitable when each argument carries a different meaning or when you need to clearly distinguish a null element from a null array.

Example:

```java
static boolean hasAnyPrefix(String text, String... prefixes) {
    java.util.Objects.requireNonNull(text, "text");
    java.util.Objects.requireNonNull(prefixes, "prefixes");

    for (String prefix : prefixes) {
        java.util.Objects.requireNonNull(prefix, "prefix");
        if (text.startsWith(prefix)) {
            return true;
        }
    }
    return false;
}

hasAnyPrefix("service-error", "api-", "service-"); // true
hasAnyPrefix("service-error");                     // false
```

This API needs no overloading: a single varargs method clearly expresses "zero or more prefixes", including how an empty set is handled. If you do not want to accept an empty set, check `prefixes.length` inside the method and throw an exception with a clear message.

## 8. Notes on generic varargs in modern Java

A parameter of type `List<String>...` is essentially an **array of a generic type**, risking *heap pollution* if the method writes an element of a different type into the array through an unsafe reference. The compiler may emit a warning about generic varargs.

**Unsafe** example, solely to recognize the bug:

```java
// Không áp dụng cách làm này trong mã sản phẩm:
static void unsafe(java.util.List<String>... groups) {
    Object[] array = groups;
    array[0] = java.util.List.of(123); // List<Integer> vào vị trí List<String>

    String value = groups[0].get(0);
    // Có thể ném ClassCastException khi lấy giá trị.
}
```

If generic varargs is truly needed, the method should only read the parameters without modifying or exposing the parameter array. For example:

```java
@SafeVarargs
static <T> java.util.List<T> flatten(
        java.util.List<? extends T>... groups) {
    java.util.List<T> result = new java.util.ArrayList<>();
    for (java.util.List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}
```

`@SafeVarargs` is the author's promise that the generic varargs usage is safe; **it does not fix bugs in the method itself**. Only use it after verifying there are no operations causing heap pollution; it is supported for eligible methods/constructors (such as `static` or `final` methods; since Java 9 `private` instance methods are also allowed). `List.of` in the first example is a Java 9 API; `@SafeVarargs` is from Java 7. These are modern supplementary topics for the Java 5 varargs feature.

When flexible argument count at the call site is not needed, accepting `List<T>` directly usually reduces the need for generic arrays and makes the API easier to control.

## 9. Overload prediction exercises

### Exercise 1: One argument, multiple arguments, array

```java
static void log(String message) {
    System.out.println("single");
}

static void log(String... messages) {
    System.out.println("many:" + messages.length);
}

log("A");
log("A", "B");
log(new String[] {"A"});
log();
```

**Answers in order:** `single`, `many:2`, `many:1`, `many:0`. In the call passing an array, the `String...` overload is applied in fixed-arity form.

### Exercise 2: Boxing and varargs

```java
static void pick(long value) {
    System.out.println("long");
}

static void pick(Integer value) {
    System.out.println("Integer");
}

static void pick(int... values) {
    System.out.println("int...");
}

pick(3);
pick(Integer.valueOf(3));
pick(3, 4);
```

**Answer:** `long`, `Integer`, `int...`. The primitive widening phase is considered before boxing; varargs variable arity is only considered after no fixed-arity candidate is found.

### Exercise 3: Which calls do not compile?

```java
static void execute(String... jobs) { }
static void execute(Integer... ids) { }

// execute();         // (A)
// execute(null);     // (B)
execute("daily");     // (C)
execute((String[]) null); // (D)
```

**Answer:** (A) and (B) are ambiguous. (C) selects `String...` with one element. (D) selects `String...` in `null` array-passing form; the method body must handle it if a null array is to be allowed.

### Exercise 4: Distinguish one element from an array

```java
static void info(Object... args) {
    System.out.println(args == null ? "null-array" : args.length);
}

Object[] values = {"A", "B"};
info(values);
info((Object) values);
info((Object[]) null);
info((Object) null);
```

**Answer:** `2`, `1`, `null-array`, `1`. With `info((Object) null)`, this is a one-element varargs call with value null (not a null array) because there is no overload accepting `Object`.

## 10. Key takeaways

- `T...` is a way to declare a `T[]` parameter with varargs calling syntax; you cannot separately overload `f(T[])` and `f(T...)`.
- Java tries **fixed arity without boxing**, then **fixed arity with boxing/unboxing**, and finally **variable arity**. Once valid candidates are found in a phase, later phases are not considered.
- Within the selected phase, the most specific method determines the outcome; two incomparable candidates can make the call **ambiguous**.
- A method declared with `...` can be chosen as an **array-accepting method** right in the fixed-arity phase.
- `null` can be a **null array**, a **null object**, or a **null element**; use casts or explicit arrays when needed.
- For APIs with many overloads, prefer clear names and contracts; avoid relying on overly subtle method selection scenarios.
