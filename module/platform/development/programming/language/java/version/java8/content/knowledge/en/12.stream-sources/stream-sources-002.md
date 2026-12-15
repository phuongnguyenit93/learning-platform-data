# Stream.of, Stream.empty, and Stream.builder in Java

## Learning Objectives

A Java program does not necessarily need an existing **List** or **Set** to create a Stream. Java 8 provides ways to create **Streams directly from values**, most commonly:

- **Stream.of(...)**: creates a Stream from a single value or an existing set of values.
- **Stream.empty()**: creates a Stream with no elements.
- **Stream.builder()**: accumulates values sequentially and then creates a Stream from a builder.

All three work normally in modern Java, including JDK 17+ and newer versions. They all return a Stream but fit different needs: fixed values, the no-data case, or a set of elements decided incrementally by business conditions.

After this lesson, you will understand:

1. How to choose **of**, **empty**, or **builder** based on real scenarios.
2. The generic type **Stream<T>**, type inference, and cases where explicit type arguments are needed.
3. The difference between **Stream.of(an array)**, **Arrays.stream(array)**, and a Stream containing the array object itself.
4. Why **Stream.of(null)** is an easy trap; how to distinguish a Stream containing null from an empty Stream.
5. How to use **Stream.Builder<T>.accept(...)**, **add(...)**, **build()**, along with builder lifecycle limits.
6. **Laziness**, **intermediate operations**, **terminal operations**, and the **single-use** Stream rule.
7. Practices for writing safe, concise, well-typed, and testable code.

Standalone programs include file names, **javac**/**java** commands, and exact stdout. They only use Java 8-compatible APIs; APIs added after Java 8 are clearly marked so you do not accidentally use them when compiling with JDK 8.

---

## 1. Core Mindset: Non-Collection Stream Sources

**Stream<T>** represents a processing pipeline of elements of type T. A Stream can be created from a Collection, array, generator, I/O, or directly supplied values.

Example created from a List:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
Stream<String> stream = names.stream();
~~~

And created from values:

~~~java
Stream<String> stream = Stream.of("An", "Binh", "Chi");
~~~

These are **illustrative snippets** that require importing the corresponding types and placing them inside a method. Both look similar for a single consumption pass, but the source models are not completely identical:

- In the first snippet, the List object can be retained and used to create a new Stream via **names.stream()**.
- In the second snippet, calling **Stream.of(...)** immediately creates a Stream for the passed values. To process again, call a new **Stream.of(...)** or keep a reusable source.
- Both Streams can only be operated on once under the Stream API contract.
- Intermediate operations such as **filter** and **map** typically build a lazy pipeline; terminal operations such as **count**, **collect**, and **findFirst** consume the pipeline.

Do not treat a Stream like a Collection where you can freely call **iterator()** or a terminal operation again after it has been consumed.

### Processing Flow Illustration

~~~text
"An", "Binh", "Chi"
       |
       | Stream.of(...)
       v
   Stream<String>
       |
       | filter(s -> s.length() >= 3)
       v
     pipeline
       |
       | map(String::toUpperCase)
       v
     pipeline
       |
       | collect(Collectors.toList())
       v
   [BINH, CHI]
~~~

**Stream.of(...)** supplies a finite source for the pipeline. After collect completes, you have the **resulting List**, but you cannot run a new terminal operation on the already consumed Stream.

## 2. Stream.of(T): Single Element

An important overload:

~~~java
public static <T> Stream<T> of(T t)
~~~

This is the API signature for reference, not a method you need to write yourself. **of(T t)** creates a sequential Stream containing **exactly one element** t.

Example:

~~~java
Stream<String> one = Stream.of("Java");

long count = Stream.of("Java").count(); // 1
~~~

If you pass an object with multiple fields or a Collection into the single-element overload, that Stream still has **one element which is the passed object**, without automatically splitting the object apart:

~~~java
List<String> values = Arrays.asList("A", "B");

Stream<List<String>> oneList = Stream.of(values);

System.out.println(oneList.count()); // 1
~~~

This is an illustrative snippet. **Stream.of(values)** is not equivalent to **values.stream()**:

- **Stream.of(values)** has element type **List<String>**, element count 1.
- **values.stream()** has element type **String**, element count 2.

When learning Streams, always ask: **what is T in Stream<T>?** If T is List<String>, each Stream element is a List; if T is String, each element is a string.

## 3. Stream.of(T... values): Multiple Elements

The other overload:

~~~java
public static <T> Stream<T> of(T... values)
~~~

**Varargs** lets you pass elements listed directly:

~~~java
Stream<String> words = Stream.of("Java", "Stream", "API");

Stream<Integer> numbers = Stream.of(2, 4, 6, 8);
~~~

These calls create sequential Streams with encounter order matching the order of the input values.

Example counting strings:

~~~java
long count = Stream.of("A", "B", "C").count(); // 3
~~~

Example filtering and transforming:

~~~java
List<String> result = Stream.of("java", "api", "stream")
    .filter(word -> word.length() >= 4)
    .map(String::toUpperCase)
    .collect(Collectors.toList());
~~~

Result **[JAVA, STREAM]**. This is an illustrative snippet; requires importing List, Stream, and Collectors.

**Why Integer instead of int?** Java generic type arguments must be reference types. With **Stream.of(2,4,6)**, the int values are boxed into Integer for use in Stream<Integer>. When processing many primitive numbers, consider **IntStream.of(2,4,6)** to avoid unnecessary boxing overhead.

### Stream.of() with No Arguments

Because the varargs overload can accept **zero arguments**, this call is valid:

~~~java
Stream<String> none = Stream.of();
~~~

In a Stream<String> declaration context, the compiler infers T to match String. It is an empty Stream in content, equivalent in usage goal to **Stream.empty()**. However, when the intent is "no elements," **Stream.empty()** is usually clearer in meaning.

## 4. Stream.empty(): Representing Zero Elements

Signature:

~~~java
public static <T> Stream<T> empty()
~~~

It returns a sequential Stream containing no elements. This is still a **valid Stream object**, not null.

~~~java
Stream<String> missing = Stream.empty();

long count = Stream.<String>empty().count(); // 0
~~~

You can use Stream.empty() in a return branch:

~~~java
static Stream<String> tokens(boolean enabled) {
    if (!enabled) {
        return Stream.empty();
    }
    return Stream.of("A", "B");
}
~~~

This is an illustrative method that needs to be placed in a class. Both branches return a valid **Stream<String>**, allowing callers to use a uniform pipeline:

~~~java
long count = tokens(false).count(); // 0
~~~

There is no need to return null for "no elements." If null is returned, the caller must check before calling filter, count, or collect; forgetting risks a NullPointerException.

### empty Does Not Mean Optional.empty()

**Stream.empty()** is a Stream with **0 elements**. **Optional.empty()** represents an Optional containing no value. The two APIs belong to different abstractions:

- Stream is for **multi-element pipelines**, including 0 elements.
- Optional is for **a value that may or may not be present**, not a general replacement for Collection.

Java 8 has Optional and Stream, but **Optional.stream()** was only added in Java 9. If writing a program targeting JDK 8, do not call Optional.stream().

## 5. Generic Type Inference with of and empty

With Stream.of(...), Java infers T from the arguments and target type context:

~~~java
Stream<String> letters = Stream.of("A", "B");
Stream<Number> values = Stream.of(1, 2.5);
Stream<String> nothing = Stream.empty();
~~~

The expressions above are examples of Java finding the right type argument from context. When you already know the desired type, an explicit variable declaration helps both the reader and the compiler.

If needed, you can use a **type witness**:

~~~java
Stream.<String>empty();

Stream.<Number>of(1, 2.5);
~~~

These are illustrative expressions. **Stream.<String>empty()** makes clear that the Stream elements are String, even though there are no values to infer from arguments.

### Example Nested in a Generic Method

~~~java
static <T> Stream<T> zeroOrOne(T item, boolean included) {
    return included ? Stream.of(item) : Stream.empty();
}
~~~

This illustrative method returns Stream<T>. The generic type T appears in both the of and empty branches, so callers can receive a Stream with the appropriate element type.

When using results in larger pipelines, prefer keeping type information rather than forcing to raw Stream or Stream<Object> prematurely. Raw types weaken type safety, cause unchecked warnings, and delay error detection.

## 6. Complete Program: of and empty

Create file **StreamOfAndEmptyDemo.java**:

~~~java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamOfAndEmptyDemo {

    static Stream<String> tokens(boolean enabled) {
        return enabled
            ? Stream.of("Java", "API", "Stream")
            : Stream.empty();
    }

    public static void main(String[] args) {
        List<String> longNames = Stream.of(
                "An", "Binh", "Chi")
            .filter(name -> name.length() >= 3)
            .map(String::toUpperCase)
            .collect(Collectors.toList());

        System.out.println("Filtered: " + longNames);
        System.out.println("Single: " + Stream.of("one").count());
        System.out.println("Empty: " + Stream.<String>empty().count());
        System.out.println("Disabled: " + tokens(false).count());
        System.out.println("Enabled: " + tokens(true).count());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamOfAndEmptyDemo.java
java StreamOfAndEmptyDemo
~~~

Stdout:

~~~text
Filtered: [BINH, CHI]
Single: 1
Empty: 0
Disabled: 0
Enabled: 3
~~~

**Analysis:**

1. Stream.of with three strings creates a fixed-source pipeline without needing a List first.
2. filter keeps Binh and Chi because their length is 3 or more; map converts to uppercase.
3. Stream.of("one") has one element, so count() is 1.
4. Stream.<String>empty() has zero elements, so count() is 0.
5. tokens(false) returns Stream.empty(); tokens(true) returns Stream.of(...) with three elements.
6. Each count call in main is performed on a **fresh Stream**, without reusing a consumed Stream.

Important design point: a method returning an empty Stream when there is no data allows the caller to use the pipeline directly without writing null-handling branches.

---

## 7. Stream.builder(): Incrementally Decided Element Source

If all elements are not known immediately in a single Stream.of(...) expression, you can use **Stream.builder()**.

General signature:

~~~java
public static <T> Stream.Builder<T> builder()
~~~

This builder is an object that accumulates elements of type T before producing the Stream.

The process typically has three steps:

1. Create a **Stream.Builder<T>**.
2. Call **accept(T)** or **add(T)** to add elements in order.
3. Call **build()** **once** to obtain Stream<T>, then use the pipeline as normal.

Example:

~~~java
Stream.Builder<String> builder = Stream.builder();

builder.accept("Java");
builder.accept("API");

Stream<String> stream = builder.build();
~~~

This is an illustrative snippet. The builder has two elements in insertion order, and the final Stream can be filtered, mapped, or collected.

### How Do accept(T) and add(T) Differ?

**Stream.Builder<T>** extends **Consumer<T>**, so it has:

~~~java
void accept(T t);
~~~

In addition, Builder provides:

~~~java
Stream.Builder<T> add(T t);
~~~

**accept(t)** adds an element and returns void. **add(t)** adds an element and returns the builder, allowing chaining:

~~~java
Stream.Builder<String> builder = Stream.builder();

builder.add("A").add("B").add("C");

Stream<String> result = builder.build();
~~~

If the logic uses a loop or a Consumer<T> callback, accept is often more natural. If you want a short declarative chain, add can be easier to read.

### When to Choose builder Instead of of?

Stream.of fits best when a fixed set of values is already available:

~~~java
Stream.of("red", "green", "blue");
~~~

Builder is useful when the set of elements depends on multiple conditions:

~~~java
Stream.Builder<String> builder = Stream.builder();

builder.accept("base");

if (includeDebug) {
    builder.accept("debug");
}

if (includeAudit) {
    builder.accept("audit");
}

Stream<String> options = builder.build();
~~~

This is an illustrative snippet, assuming includeDebug/includeAudit are declared booleans. For large numbers of elements or data gathered across multiple methods, a Collection may be a better abstraction; a builder is not automatically the best choice for everything.

## 8. Lifecycle of Stream.Builder

Builder has an important boundary: **build()**.

Before build:

~~~java
Stream.Builder<String> builder = Stream.builder();
builder.accept("first");
builder.add("second");
~~~

After build:

~~~java
Stream<String> stream = builder.build();
~~~

The builder has transitioned to the **built** state. You must not treat it as a mutable container where you can keep adding values or build a new Stream from that same builder.

A common mistake:

~~~java
builder.build();
builder.accept("late");   // Invalid per the Builder contract.
~~~

These snippets are for illustration only. A builder after build is not a reusable Stream factory. Subsequent calls on the builder such as accept/add/build are not ways to start a new pass; standard implementations throw **IllegalStateException**.

**Note the difference between Builder and Stream:**

- **Builder** is used to assemble the source before build.
- **Stream** is obtained from build, used to execute the pipeline **once**.
- Once the Stream has run a terminal operation, that Stream cannot be reused.
- To get a new Stream with the same values, create a **new builder** and add the data again, or use a Collection that can be traversed repeatedly.

Do not keep a builder as a shared field across multiple requests and repeatedly call build. Proper design creates a dedicated builder each time a Stream is needed.

## 9. Complete Program: builder and Lifecycle

Create file **StreamBuilderDemo.java**:

~~~java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamBuilderDemo {

    static Stream<String> create(boolean audit, boolean debug) {
        Stream.Builder<String> builder = Stream.builder();

        builder.accept("base");

        if (audit) {
            builder.add("audit");
        }

        if (debug) {
            builder.accept("debug");
        }

        return builder.build();
    }

    public static void main(String[] args) {
        List<String> all = create(true, true)
            .map(String::toUpperCase)
            .collect(Collectors.toList());

        List<String> minimal = create(false, false)
            .collect(Collectors.toList());

        System.out.println("All: " + all);
        System.out.println("Minimal: " + minimal);

        Stream.Builder<String> builder = Stream.builder();
        builder.add("one").add("two");

        Stream<String> stream = builder.build();
        System.out.println("Built count: " + stream.count());

        try {
            builder.accept("late");
        } catch (IllegalStateException ex) {
            System.out.println("Builder reuse: IllegalStateException");
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamBuilderDemo.java
java StreamBuilderDemo
~~~

Stdout on a standard JDK Java Stream implementation:

~~~text
All: [BASE, AUDIT, DEBUG]
Minimal: [base]
Built count: 2
Builder reuse: IllegalStateException
~~~

**Explanation:**

- **create** creates a new Builder for each call.
- If audit and debug are both true, the builder adds base, audit, debug in exact order.
- If both are false, the Stream contains only base.
- **build()** emits the Stream; count() is a terminal operation consuming the Stream.
- **builder.accept("late")** after build violates builder state, so the program catches IllegalStateException and prints our defined message without depending on JDK exception text.
- Both **create(true,true)** and **create(false,false)** produce separate Streams without sharing a built builder.

Do not use Builder to accumulate millions of objects without considering memory cost. Stream.Builder inherently must retain added elements before you build and consume; it is not a continuous streaming I/O mechanism for an unbounded source.

## 10. Builder and Collection: Which Should You Use?

Both approaches often produce the same result:

**Approach A — Stream.Builder:**

~~~java
Stream.Builder<String> builder = Stream.builder();
builder.add("A").add("B");
Stream<String> result = builder.build();
~~~

**Approach B — List:**

~~~java
List<String> data = new ArrayList<>();
data.add("A");
data.add("B");
Stream<String> result = data.stream();
~~~

These are two **alternative** examples; do not declare result twice in the same block. Choose based on need:

| Need | Builder | Collection |
| --- | --- | --- |
| Add elements one by one then consume in a single pipeline | Suitable | Suitable |
| Have if branches before processing | Suitable | Suitable |
| Need to process the same dataset multiple times | Not directly | List/Collection is more suitable |
| Need index access, update/remove elements | Does not provide this API | List provides this |
| Need long-lived storage passed across multiple methods | Usually inconvenient | Collection is clearer |
| Already have 1–3 fixed values | Usable but verbose | Usually prefer Stream.of |
| No elements | Empty builder then build | Stream.empty is simpler |

**Builder is not a List**. It is designed for appending elements until build, and does not provide Collection operations like get(index), remove, contains, or iterator().

### Do Not Mix Up Ownership

If an API accepts a caller's **Stream.Builder<T>** and calls build() itself, the caller can no longer treat that builder as open. Document builder ownership clearly, or better yet, create the builder inside the method and return the resulting Stream.

---

## 11. Of and Reference Arrays: An Easy Inference Trap

Java has a varargs overload for Stream.of. Therefore, when the argument is an **array**, pay close attention to the desired generic type and array kind.

With a reference array:

~~~java
String[] words = {"A", "B"};

Stream<String> elements = Stream.of(words);
~~~

Here Java can use the varargs overload to create a Stream<String> with two elements **"A"**, **"B"**.

But if you want **a single element that is the array object itself**, you must state your intent explicitly:

~~~java
Stream<String[]> oneArray = Stream.<String[]>of(words);
~~~

Here the type witness **String[]** specifies T as String[], and the single-value overload allows the Stream to contain one String[] array as an element.

For potentially confusing snippets, look directly at the generic type:

- **Stream<String>**: each element is a String.
- **Stream<String[]>**: each element is a String[] array.

Also:

~~~java
Stream<String> elements = Arrays.stream(words);
~~~

**Arrays.stream(String[])** is an API that expresses the intent "traverse each element of the array" very clearly, and has overloads for primitive arrays.

### Of with Primitive Arrays Differs from Reference Arrays

With:

~~~java
int[] numbers = {1, 2, 3};
~~~

the call:

~~~java
Stream<int[]> one = Stream.of(numbers);
~~~

creates a **Stream<int[]>** with one element that is the entire int[] array. A primitive array **is not** an **Object[]** that varargs can expand into Stream<Integer>.

To process **each primitive int**, use:

~~~java
IntStream each = Arrays.stream(numbers);
~~~

or:

~~~java
IntStream each = IntStream.of(1, 2, 3);
~~~

These are alternative illustrative snippets (do not declare `each` twice in the same block). IntStream lets you process int values directly.

**Do not write Stream<int>**, because Java generics do not accept primitive type arguments. Depending on the goal, choose Stream<Integer> or IntStream.

## 12. Complete Program: Reference Arrays and Primitive Arrays

Create file **StreamArraySourcesDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamArraySourcesDemo {

    public static void main(String[] args) {
        String[] letters = {"A", "B", "C"};

        List<String> elements = Stream.of(letters)
            .collect(Collectors.toList());

        long oneArray = Stream.<String[]>of(letters).count();

        int[] numbers = {2, 4, 6};

        long primitiveArrayCount = Stream.of(numbers).count();
        int primitiveSum = Arrays.stream(numbers).sum();

        List<String> direct = Arrays.stream(letters)
            .collect(Collectors.toList());

        System.out.println("Object array elements: " + elements);
        System.out.println("Object array as one: " + oneArray);
        System.out.println("Primitive array as one: " +
            primitiveArrayCount);
        System.out.println("Primitive elements sum: " +
            primitiveSum);
        System.out.println("Arrays.stream: " + direct);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamArraySourcesDemo.java
java StreamArraySourcesDemo
~~~

Stdout:

~~~text
Object array elements: [A, B, C]
Object array as one: 1
Primitive array as one: 1
Primitive elements sum: 12
Arrays.stream: [A, B, C]
~~~

**Analysis:**

1. **Stream.of(letters)** uses the String elements in the reference array via varargs.
2. **Stream.<String[]>of(letters)** explicitly specifies one element of type String[], so count is 1.
3. **Stream.of(numbers)** has one element of type int[], rather than three Integers.
4. **Arrays.stream(numbers)** returns an IntStream traversing primitive elements 2,4,6; sum() returns 12.
5. **Arrays.stream(letters)** returns Stream<String> for the reference array, easy to read when you want to traverse the array.
6. Each terminal operation is called on a fresh Stream.

When Stream.of's generic inference meets complex arrays, choose **Arrays.stream(...)** or an explicit type witness to avoid code whose semantics differ from your intent.

---

## 13. Null: A Single Null Element Is Not an Empty Stream

**Stream.empty()** has 0 elements. **Stream.of((String) null)** has one element, and that element is null.

~~~java
long emptyCount = Stream.<String>empty().count();     // 0
long nullCount = Stream.of((String) null).count();   // 1
~~~

This can surprise you if you treat null as "no data." A Java Stream can contain null; however, many intermediate or terminal operations will not handle null safely if your lambdas assume non-null elements.

Example:

~~~java
Stream.of((String) null)
    .map(String::length)
    .count();
~~~

This is an illustrative snippet that **should not be used as a null check**. Besides the risk of NullPointerException on calling String::length if mapping actually executes, some terminal operations can optimize and skip calling the mapper as the author expects. Do not rely on side effects or exceptions from map when a terminal operation can skip processing.

If you want to exclude null, filter explicitly:

~~~java
Stream.of("A", null, "B")
    .filter(java.util.Objects::nonNull)
    .forEach(System.out::println);
~~~

The illustrative snippet above prints **A** then **B** in a sequential pipeline with encounter order. It removes null using an explicit predicate.

### Null in Varargs Position: Another Note

Calling **Stream.of(null)** may produce warnings or choose an interpretation involving the varargs overload when an explicit type is missing. Do not write it that way when intent matters. Instead:

- Want a Stream with **one null element**: **Stream.of((String) null)** or **Stream.<String>of((String) null)**.
- Want a Stream **with no elements**: **Stream.empty()**.
- Want to put an array as a single element: **Stream.<String[]>of(myArray)**.
- Want to traverse the elements of an array: **Arrays.stream(myArray)** when the array exists and is appropriate.

This is a matter of **overload selection and generic typing**, not merely code formatting.

### Stream.ofNullable on Newer JDKs

Since **Java 9**, **Stream.ofNullable(T)** provides a single-element Stream if the value is **non-null**, or an empty Stream if the value is **null**. This is a modern API still in use, but **does not exist in Java 8**.

In a program that must compile with Java 8, you can write an explicit factory:

~~~java
static <T> Stream<T> zeroOrOne(T value) {
    return value == null ? Stream.empty() : Stream.of(value);
}
~~~

This is an illustrative method. This style clearly expresses "null means no elements." It differs from **Stream.of((T) null)**, which creates a single null element.

Do not claim Stream.ofNullable is obsolete: it is a useful addition to modern Java; the only thing to keep in mind is the **version milestone**.

## 14. Complete Program: null and Stream.empty

Create file **StreamNullSemanticsDemo.java**:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamNullSemanticsDemo {

    static <T> Stream<T> zeroOrOne(T value) {
        return value == null
            ? Stream.empty()
            : Stream.of(value);
    }

    public static void main(String[] args) {
        long empty = Stream.<String>empty().count();
        long nullElement = Stream.of((String) null).count();

        List<String> withoutNull = Stream.of(
                "Java", null, "API")
            .filter(Objects::nonNull)
            .collect(Collectors.toList());

        System.out.println("Empty count: " + empty);
        System.out.println("Null element count: " + nullElement);
        System.out.println("Filtered: " + withoutNull);
        System.out.println("Factory null: " +
            zeroOrOne((String) null).count());
        System.out.println("Factory value: " +
            zeroOrOne("ready").count());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamNullSemanticsDemo.java
java StreamNullSemanticsDemo
~~~

Stdout:

~~~text
Empty count: 0
Null element count: 1
Filtered: [Java, API]
Factory null: 0
Factory value: 1
~~~

Explanation:

- Stream.empty() has no elements.
- Stream.of((String) null) has one null element and count is 1.
- filter(Objects::nonNull) retains the two non-null strings.
- zeroOrOne(null) takes the empty branch; zeroOrOne("ready") takes the of branch.
- **No implicit null check occurs inside Stream.of**. Treating null as "no value" must be expressed explicitly via a check branch or using ofNullable on supported JDKs.

## 15. Builder Can Also Add null

Because **Stream.Builder<T>.accept(T)** and **add(T)** accept an element of type T, a standard builder allows adding null when T is a reference type. This does not turn the builder into an automatic null filter.

Example:

~~~java
Stream.Builder<String> builder = Stream.builder();
builder.add("A").add(null).add("B");

long count = builder.build().count(); // 3
~~~

This is an illustrative snippet. The count result is 3 because there are three elements, one of which is null. If the application does not want null, do one of the following:

- Check before adding to the builder.
- Or after build, use **filter(Objects::nonNull)** before the terminal operation.
- Or choose a zeroOrOne helper for potentially absent elements.

Do not pass null into a pipeline and merely hope every method reference can handle it; for example, String::length does not apply to null.

## 16. A Fixed-Source Stream Is Not a Reusable Stream

Look at:

~~~java
Stream<String> stream = Stream.of("A", "B");

long first = stream.count();
long second = stream.count();  // Wrong.
~~~

After the first terminal operation, the Stream has been consumed. On standard implementations, the second call typically throws IllegalStateException.

Correct way:

~~~java
long first = Stream.of("A", "B").count();
long second = Stream.of("A", "B").count();
~~~

Here each line creates a fresh Stream.

**Note on Builder:** calling **builder.build()** and trying to reuse the builder is also not a factory for creating new Streams. If you need multiple Streams with the same values:

~~~java
Supplier<Stream<String>> factory =
    () -> Stream.of("A", "B");
~~~

This is an illustrative snippet requiring importing java.util.function.Supplier. Each **factory.get()** creates a fresh Stream because **Stream.of(...) is inside the lambda body**.

Do not write:

~~~java
Stream<String> old = Stream.of("A", "B");

Supplier<Stream<String>> broken = () -> old;
~~~

broken.get() always returns the same old Stream object. Wrapping a Stream in a Supplier does not make it reusable.

## 17. Complete Program: Creating a Fresh Stream for Each Use

Create file **StreamSourceFactoryDemo.java**:

~~~java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamSourceFactoryDemo {

    static Stream<String> buildFresh() {
        Stream.Builder<String> builder = Stream.builder();
        builder.add("one").add("two");
        return builder.build();
    }

    public static void main(String[] args) {
        Supplier<Stream<String>> fixed =
            () -> Stream.of("A", "B", "C");

        long first = fixed.get().count();
        long second = fixed.get().count();

        List<String> names = buildFresh()
            .map(String::toUpperCase)
            .collect(Collectors.toList());

        long again = buildFresh().count();

        System.out.println("First: " + first);
        System.out.println("Second: " + second);
        System.out.println("Built names: " + names);
        System.out.println("Fresh builder count: " + again);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamSourceFactoryDemo.java
java StreamSourceFactoryDemo
~~~

Stdout:

~~~text
First: 3
Second: 3
Built names: [ONE, TWO]
Fresh builder count: 2
~~~

**Analysis:**

1. fixed.get() calls **Stream.of(...)** again and creates a fresh Stream on each invocation.
2. buildFresh() creates a **new Builder**, adds data, calls build, and returns a fresh Stream.
3. Calling buildFresh() twice in main is valid because each call gets its own Builder and Stream.
4. If buildFresh() stored the builder in a static variable and called build multiple times, the design would be broken.
5. This is a simple way to build APIs that need to produce Streams following a fixed procedure multiple times without reusing a consumed Stream source.

---

## 18. When Should You Use IntStream, LongStream, and DoubleStream?

**Stream.of(...)** creates **Stream<T>** with wrapper reference types when passing primitive values like int, long, double.

When performing numeric operations, Java provides primitive streams:

~~~java
IntStream.of(1, 2, 3).sum();

LongStream.of(10L, 20L).sum();

DoubleStream.of(1.5, 2.5).average();
~~~

These snippets are illustrative and require importing the corresponding primitive stream types.

| Need | Choice |
| --- | --- |
| A few Strings/objects | Stream.of(...) |
| Zero object elements | Stream.empty() |
| Add Object elements incrementally then build | Stream.builder() |
| int values, compute sum/min/max | IntStream.of(...) |
| long values | LongStream.of(...) |
| double values | DoubleStream.of(...) |
| Traverse primitive array | Arrays.stream(int[]/long[]/double[]) |
| Traverse object array | Arrays.stream(T[]) or Stream.of(T[] varargs) |

**Primitive streams are also single-use.** They do not become reusable after a terminal operation.

There is no valid **Stream<int>** because Java generics do not accept primitive type arguments. Avoid boxing primitives into Integer only to unbox them unnecessarily when the task only needs primitive numeric processing.

## 19. Comparing the Three Factories by Use Case

| Criterion | Stream.of(...) | Stream.empty() | Stream.builder() |
| --- | --- | --- | --- |
| Element count | 1, many, or 0 via varargs | Always 0 | Depends on accept/add calls |
| Input source | Values passed directly at call site | No values | Values accumulated before build |
| Return type | Stream<T> | Stream<T> | Stream<T> after build |
| Use with if conditions | Possible but can get verbose | Good for no-data branch | Good when deciding many elements |
| Can reuse a consumed Stream? | No | No | No |
| Can reuse Builder after build? | No Builder | No Builder | No |
| Is null treated as 0 elements? | No; typed null can be 1 element | Always 0 | Does not automatically drop null |
| Most readable when | Values are already known | Zero elements | Adding elements conditionally |

### Quick Selection Guide

- Already know the elements: **Stream.of("A","B")**.
- Zero elements: **Stream.empty()**.
- Conditions decide adding multiple values: **Stream.builder()**, creating a dedicated builder.
- Already have a List/Set: **collection.stream()** is usually more natural.
- Already have an array: **Arrays.stream(array)** clearly states the intent to traverse each element.
- Have primitive numbers: consider **IntStream.of(...)** and other primitive streams.
- Want to process the same data in multiple passes: **create a fresh Stream** each time, do not keep an old Stream.

---

## 20. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Thinking Stream.of(list) traverses List elements | It can create a single-element Stream<List<T>> | Use list.stream() |
| Thinking Stream.of(int[]) produces multiple Integers | int[] is a single array object | Use Arrays.stream(int[]) |
| Thinking Stream.of((String)null) is empty | It is a Stream containing one null | Use Stream.empty() or zeroOrOne |
| Using Stream.of(null) without clarifying overload | May trigger warnings/varargs confusion | Cast to typed null or use empty |
| Calling a terminal operation twice | Stream is single-use | Create a fresh Stream |
| Forking two branches from the same base Stream | Cannot arbitrarily fork a Stream | Call the source factory twice |
| Calling builder.accept after build | Builder does not accept more elements after build | Create a new builder |
| Calling builder.build twice | Builder is not a Stream factory | Create a new Builder for each Stream |
| Keeping a shared builder across requests | Builder state has no reusable contract | Dedicated, locally scoped Builder |
| Using builder for long-term data storage | Builder does not support Collection operations | Use a Collection |
| Using Stream.empty() and expecting data later | Stream was created with 0 elements | Create a fresh Stream when data arrives |
| Omitting needed type parameter | Generic inference may not match intent | Declare Stream<T> or type witness |
| Using raw Stream to avoid generic errors | Loses type safety, unchecked warnings | Use a concrete generic T |
| Using String::length on null elements | Can throw NPE when mapping executes | Filter null or define a null policy |
| Overusing builder for a single literal | Verbose, harder to read | Stream.of(literal) |
| Thinking Stream.ofNullable exists in Java 8 | API was added in Java 9 | Use empty/of branch on JDK 8 |
| Thinking Stream.toList() exists in Java 8 | API was added in Java 16 | Use collect(Collectors.toList()) |
| Using peek side effects to verify element count | Optimization may skip processing | Use a contractual terminal operation |
| Assuming every Stream runs in parallel | These factories create sequential streams | Switch to parallel only when genuinely needed and measured |

## 21. Type Erasure, Nullability, and Type Safety

A generic Stream checks types at compile time, but Java generics are still subject to **type erasure** at runtime. Writing **Stream<String>** does not mean the JVM automatically forbids null or generates a special runtime class for each type argument.

Example:

~~~java
Stream<String> names = Stream.of("A", "B");
~~~

The compiler verifies elements match String. If code uses raw types/unchecked casts, it can break type safety and hit a ClassCastException on a later execution path.

**Null policy is a separate decision from generic type.** A Stream<String> can contain null. If the data contract disallows null, handle it at the source, filter, or validation; do not infer that the String type in Stream<String> blocks null on its own.

**Stream.empty() is still Stream<T>.** It is not equivalent to a null variable and can be passed to APIs expecting Stream<T> without a null check branch.

## 22. Laziness and Wrong Expectations About Side Effects

The factories **of**, **empty**, and **builder.build()** create Stream sources. Most intermediate operations do not execute all processing immediately when the pipeline is constructed.

~~~java
Stream<String> pipeline = Stream.of("A", "B", "C")
    .filter(s -> {
        System.out.println("Filtering: " + s);
        return true;
    });
~~~

This is an illustrative snippet with a side effect. When just constructing the pipeline, the filter does not necessarily run yet. When a terminal operation is invoked, the pipeline can be evaluated; however, you should not depend on how many times a side effect runs if the Stream implementation can optimize based on source size information or short-circuiting.

For instance, **count()** calls on certain pipelines with a known element count may be optimized without running all intermediate operations, depending on Stream characteristics and JDK version.

**Principle:** prefer side-effect-free lambdas in filter/map; if you need a count use count(), if you need to gather results use collect, and if you need to process each element use forEach/forEachOrdered per ordering contract.

Pipeline laziness does not change the rule that **a Stream is operated on only once**. Even if a terminal operation only inspects the beginning of the data, the Stream has still been consumed.

## 23. Practice Exercises with Answers

### Exercise 1 — Single Value or Collection Inside a Stream?

~~~java
List<String> xs = Arrays.asList("X", "Y");
long count = Stream.of(xs).count();
~~~

**Answer:** count = **1** because the Stream has one element of type List<String>. If you want the two Strings, use xs.stream().

### Exercise 2 — Stream.empty or Stream.of(null)?

~~~java
long a = Stream.<String>empty().count();
long b = Stream.of((String) null).count();
~~~

**Answer:** a = **0**, b = **1**. Null is an element value and does not automatically become an empty Stream.

### Exercise 3 — Builder with Two Conditions

You want to always add "base", add "audit" if audit is enabled, and "debug" if debug is enabled. Use builder.

**Answer:**

~~~java
Stream.Builder<String> builder = Stream.builder();
builder.add("base");

if (audit) {
    builder.add("audit");
}
if (debug) {
    builder.add("debug");
}

Stream<String> result = builder.build();
~~~

This is an illustrative snippet requiring audit/debug declarations. The builder is built once.

### Exercise 4 — Why Can't You Add More After build?

**Answer:** Builder transitions to the built state. It is not a Collection for adding elements indefinitely. To get a new pipeline, create a new builder or use a Collection as a re-traversable source.

### Exercise 5 — Array Varargs

Given **String[] words = {"A","B"}**. How do **Stream.of(words)** and **Stream.<String[]>of(words)** differ?

**Answer:** in the appropriate context, the first call can supply a Stream<String> containing A and B; the call with type witness String[] expresses a Stream<String[]> containing one array. Use Arrays.stream(words) if the intent is the Strings.

### Exercise 6 — int Array

Given **int[] data = {1,2,3}**. What does **Stream.of(data).count()** return?

**Answer:** **1**; the Stream contains one int[]. To sum the elements, use Arrays.stream(data).sum(), which returns **6**.

### Exercise 7 — Creating a Fresh Stream Twice

~~~java
Stream<String> s = Stream.of("A","B");
long first = s.count();
long second = s.count();
~~~

**Answer:** invalid Stream usage. Create a separate Stream.of(...) for each pass; do not reuse s.

### Exercise 8 — Does a Supplier Automatically Recreate a Stream?

~~~java
Stream<String> old = Stream.of("A");
Supplier<Stream<String>> supplier = () -> old;
~~~

**Answer:** no. Each get() returns the same old Stream. Writing **() -> Stream.of("A")** actually creates a fresh Stream.

### Exercise 9 — Choosing a Primitive Stream

You want the sum of int values 1,2,3 without creating a Stream<Integer>. What should you use?

**Answer:** **IntStream.of(1,2,3).sum()**, result 6.

### Exercise 10 — Project Still Uses JDK 8

Can you use Stream.ofNullable(value) and Stream.toList() in code targeting JDK 8?

**Answer:** no. Stream.ofNullable was added in Java 9; Stream.toList in Java 16. On JDK 8, use **value == null ? Stream.empty() : Stream.of(value)** and **collect(Collectors.toList())** if a List is needed.

### Exercise 11 — Empty Branch

A method returns Stream<String>. When there is no data, should it return null or Stream.empty()?

**Answer:** Stream.empty() is usually better if the contract is to return a valid pipeline. Callers do not need to check for null before filter, map, or count.

### Exercise 12 — When Should You Create a Collection?

Data is added incrementally and you want to process it three times, while also accessing elements by index. Use Stream.builder() or List?

**Answer:** **List** is more suitable. Once built, call list.stream() fresh for each pass.

## 24. Project Adoption Checklist

**Before choosing a factory:**

- Are the values already known upfront?
- Should the no-data case be represented by Stream.empty()?
- Are there multiple conditions determining elements that justify Stream.builder()?
- Is the source an existing List or array, so stream() or Arrays.stream() can be used directly?
- Are elements primitive or reference types?
- Is null allowed in the Stream or must it be excluded?

**When handling generics and arrays:**

- Does Stream<T> have T as the actual element, or is T an array/Collection?
- Is a type witness needed to avoid misinterpreting the varargs overload?
- For primitive arrays, did you choose Arrays.stream or a primitive stream?
- Are you using raw types or unnecessary unchecked casts?

**When using builder:**

- Is a fresh Builder created for each use?
- Have all add/accept calls completed before build?
- Is build() called only once on the builder?
- Is there any code trying to reuse the builder after build?

**When running the pipeline:**

- Does each Stream have an appropriate terminal operation?
- Is a Stream accidentally reused after count/collect/findFirst/close?
- Are there side effects in filter/map that depend on optimizer behavior?
- If multiple passes are needed, is there a factory creating fresh Streams or a Collection source?

**When maintaining Java versions:**

- Do the APIs used exist in the project's minimum JDK version?
- Are Stream.ofNullable and Stream.toList clearly distinguished from Java 8 APIs?
- Do tests verify element count, element types, and null policy?

## Summary

**Stream.of(...)** creates a Stream from specific values; **Stream.empty()** creates a Stream with no elements; **Stream.builder()** collects values step by step before returning a Stream via **build()**. All three are valid Stream sources since Java 8 and remain relevant in modern Java.

Remember the three easiest points to confuse: **Stream.of(collection)** usually contains **one Collection** rather than traversing its inner elements; **Stream.of((String)null)** contains **one null**, whereas **Stream.empty()** contains zero elements; and **Stream.Builder** is not a reusable object after build.

For arrays, carefully check the array kind and varargs overload; prefer **Arrays.stream(...)** when traversing each element. For primitive numbers, choose **IntStream/LongStream/DoubleStream** when appropriate. For multiple processing passes, **create a fresh Stream** each time or keep a Collection as the source instead of trying to reuse an old Stream or builder.

Finally, these factories **do not automatically perform validation**, do not guarantee null-freedom, and do not alter lazy/single-use pipeline rules. Understanding element types, element counts, builder lifecycle, and how to create fresh sources will help you write accurate, readable, and maintainable Java Streams.
