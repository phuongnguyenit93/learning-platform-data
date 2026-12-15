# ToIntFunction, ToLongFunction, and ToDoubleFunction in Java

## Learning objectives

In Java 8, the **java.util.function** package provides several standard functional interfaces for representing data transformations. The three interfaces **ToIntFunction<T>**, **ToLongFunction<T>**, and **ToDoubleFunction<T>** share the same idea: accept **one value of type T** and return **a primitive value** of type **int**, **long**, or **double**, respectively.

This lesson helps you understand the exact signatures and target types of all three interfaces, write compatible lambdas and method references, distinguish them from Function<T,R> and interfaces starting with Int/Long/Double, apply them with **Stream.mapToInt/mapToLong/mapToDouble**, **Comparator.comparingInt/comparingLong/comparingDouble**, and **Collectors.summingInt/summingLong/summingDouble**, while avoiding casting errors, overflow, precision loss, and side effects.

These concepts remain used in modern Java. The complete examples below use syntax and APIs from Java 8, so they run on JDK 8, 17, 21, and newer compatible releases.

## 1. Three interfaces returning primitive results

All three are **functional interfaces**: each has exactly one abstract method to be implemented by a lambda. Core signatures:

| Interface | Functional method (SAM) | Input | Result |
| --- | --- | --- | --- |
| **ToIntFunction<T>** | **int applyAsInt(T value)** | T | int |
| **ToLongFunction<T>** | **long applyAsLong(T value)** | T | long |
| **ToDoubleFunction<T>** | **double applyAsDouble(T value)** | T | double |

The **To** prefix indicates the conversion direction **from an object/value of type T to a primitive type**. T can be any valid generic reference type: String, Product, Order, Integer, or an application-defined type. Because the result is primitive, you do not write **Integer**, **Long**, or **Double** as the return type.

Short examples:

~~~java
ToIntFunction<String> length = text -> text.length();
ToLongFunction<String> doubledLength =
    text -> 2L * text.length();
ToDoubleFunction<String> halfLength =
    text -> text.length() / 2.0;
~~~

These three lines are **illustrative snippets**, requiring **import java.util.function.ToIntFunction**, **ToLongFunction**, **ToDoubleFunction** and placement inside a suitable method/class; this is not a standalone program yet.

Corresponding invocations:

~~~java
int count = length.applyAsInt("Java");         // 4
long twice = doubledLength.applyAsLong("Java"); // 8L
double half = halfLength.applyAsDouble("Java"); // 2.0
~~~

Do not call **apply(...)** as on Function<T,R>. Each interface's SAM name is **applyAsInt**, **applyAsLong**, or **applyAsDouble**, and each accepts exactly **one** argument.

**Key takeaway:** the lambda body specifies the computation; the **target interface** determines the input type and which primitive must be returned. The arrow **->** alone does not indicate whether the result must be int, long, or double.

## 2. Lambda syntax and type inference

A lambda with exactly one parameter can be written with or without parentheses when letting Java infer the type:

~~~java
ToIntFunction<String> a = s -> s.length();
ToIntFunction<String> b = (s) -> s.length();
ToIntFunction<String> c = (String s) -> s.length();
~~~

All three expressions are valid and yield the same result on non-null input. The type of **s** is **String** as determined by the target type **ToIntFunction<String>**.

If you explicitly specify the parameter type, you must write **(String s) -> ...**; writing **String s -> ...** is invalid. For an interface taking one parameter, you cannot write a zero-parameter lambda **() -> ...** or a two-parameter lambda **(a,b) -> ...**.

Expression form vs. block form:

~~~java
ToLongFunction<String> sizeA = s -> s.length();

ToLongFunction<String> sizeB = s -> {
    long result = s.length();
    return result;
};
~~~

In expression form, Java uses the expression's value as the return result. In block form, when the target method requires a value, every normal completion path must have a **return** statement. In the example above, the int from **String.length()** is **automatically widened to long**; no manual cast is needed.

Method references can be used when a suitable method already exists:

~~~java
ToIntFunction<String> length = String::length;
~~~

**String::length** matches the SAM **int applyAsInt(String)**: the String parameter becomes the receiver of length(), and its int result is returned. Method references also require a **target type**, not just lambdas.

## 3. Why use a primitive return type?

Compare the two contracts:

~~~java
Function<String, Integer> boxed = String::length;
ToIntFunction<String> primitive = String::length;
~~~

This is an illustrative snippet requiring both interfaces imported when used separately.

Both retrieve string length. However, **Function<String,Integer>.apply(...)** has return type **Integer** (wrapper), whereas **ToIntFunction<String>.applyAsInt(...)** has primitive return type **int**.

When a computation produces millions of int results to be summed, working with primitives can reduce **boxing/unboxing** and pair naturally with **IntStream**. That difference is helpful in computational pipelines, though you should not claim primitive code always runs faster: real performance depends on the JIT compiler, data size, data source, and operations. To make performance-driven decisions, measure with a proper benchmarking tool (such as JMH).

**Important limitation:** the input is still **T**. If you declare **ToIntFunction<Integer>**, the input value is still an Integer wrapper; only the **return type** of applyAsInt is primitive int. These three interfaces **do not avoid input boxing** when T is a wrapper.

Suitable use cases:

- Extracting **count**, **length**, **age**, or an **integer sequence ID** from an object: ToIntFunction<T>.
- Extracting **byte count**, **epoch millis timestamp**, or a **large counter** from an object: ToLongFunction<T>.
- Extracting **weight**, **average score**, **ratio**, **coordinates, or floating-point measurements** from an object: ToDoubleFunction<T>.

Data types must match both semantics and value range. A large number should not be squeezed into int just because the lambda body looks shorter. For financial data requiring decimal accuracy, **double** is usually not the right storage choice; see the precision notes below.

## 4. Complete Java example: extracting three kinds of information

Create the file **PrimitiveExtractorsDemo.java**. The Shipment class stores unit count as int, byte size as long, and weight as double. The three interfaces all take Shipment as input yet return different types.

~~~java
import java.util.function.ToDoubleFunction;
import java.util.function.ToIntFunction;
import java.util.function.ToLongFunction;

public class PrimitiveExtractorsDemo {
    static final class Shipment {
        private final String code;
        private final int units;
        private final long bytes;
        private final double weightKg;

        Shipment(String code, int units, long bytes, double weightKg) {
            this.code = code;
            this.units = units;
            this.bytes = bytes;
            this.weightKg = weightKg;
        }

        int getUnits() {
            return units;
        }

        long getBytes() {
            return bytes;
        }

        double getWeightKg() {
            return weightKg;
        }
    }

    public static void main(String[] args) {
        Shipment shipment =
            new Shipment("BX-1", 4, 3_100_000_000L, 2.5);

        ToIntFunction<Shipment> unitCount = Shipment::getUnits;

        ToLongFunction<Shipment> byteCount =
            s -> s.getBytes();

        ToDoubleFunction<Shipment> weight = Shipment::getWeightKg;

        ToDoubleFunction<Shipment> weightPerUnit =
            s -> s.getWeightKg() / s.getUnits();

        System.out.println("Số kiện: " +
            unitCount.applyAsInt(shipment));
        System.out.println("Số byte: " +
            byteCount.applyAsLong(shipment));
        System.out.println("Khối lượng (kg): " +
            weight.applyAsDouble(shipment));
        System.out.println("Kg mỗi kiện: " +
            weightPerUnit.applyAsDouble(shipment));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 PrimitiveExtractorsDemo.java
java PrimitiveExtractorsDemo
~~~

Output:

~~~text
Số kiện: 4
Số byte: 3100000000
Khối lượng (kg): 2.5
Kg mỗi kiện: 0.625
~~~

Explanation:

1. **ToIntFunction<Shipment>** extracts unit count, uses **applyAsInt**, and returns int.
2. **ToLongFunction<Shipment>** extracts byte count; the value **3_100_000_000L** exceeds the positive limit of int, so using **long** and the **L** literal suffix is meaningful.
3. **ToDoubleFunction<Shipment>** extracts weight as a floating-point number and computes 2.5 / 4 = 0.625.
4. Having the same Shipment input type does not mean the interfaces share the same return type. Pick the type based on the data the API needs.
5. **code** is an extra property of the illustrative object; it does not affect the printed outputs.

Initializing the functions **does not call** getUnits, getBytes, or getWeightKg. Only when **applyAsX(shipment)** is called does the corresponding function body run. The functions **do not automatically cache results**, run asynchronously, or make Shipment immutable.

## 5. Numeric conversions: widening, narrowing, and pitfalls

The return type must be compatible with the primitive required by the SAM. Java allows valid **widening primitive conversions**, such as **int -> long**, **int -> double**, and **long -> double**. A widening conversion may be syntactically valid yet not always preserve full precision.

Valid examples:

~~~java
ToLongFunction<String> charsAsLong = s -> s.length();
ToDoubleFunction<String> charsAsDouble = s -> s.length();
~~~

**String.length()** returns int; Java automatically widens int to long or double for the result. Across the entire int range, converting int to double preserves the exact integer value because double has enough precision bits for all int values. Conversely, converting a very large **long** to double can round the value, because double cannot represent every 64-bit integer exactly.

Invalid example without explicit conversion:

~~~java
// ToIntFunction<String> invalid = s -> s.length() / 2.0;
~~~

This line is intentionally commented out. Dividing by 2.0 produces double, whereas **applyAsInt** requires int. Java does not automatically narrow double to int. Do not cast merely to silence the compiler: casting double to int truncates fractional parts, saturates at bounds on overflow, and has special rules for NaN. Determine business rounding rules before deciding.

If an integer result is genuinely needed, use a formula matching that intent:

~~~java
ToIntFunction<String> halfTruncated = s -> s.length() / 2;
ToDoubleFunction<String> halfExact = s -> s.length() / 2.0;
~~~

For length 5, the first expression evaluates to **2** (integer division), while the second evaluates to **2.5**. This difference comes not from ToIntFunction doing rounding, but from **operand types and division rules**.

**Type-selection notes:**

- **int** is 32-bit signed. Large quantity totals can overflow int.
- **long** is 64-bit signed, suited for larger counters/sizes, though it can still overflow under addition or multiplication.
- **double** is 64-bit binary floating point; suitable for many measurements, not exact for all decimal numbers. Special values include **NaN**, **Infinity**, and **-Infinity**.
- **ToDoubleFunction<T>** does not automatically normalize NaN, round according to business rules, or guarantee exact sums.
- If input can be null, a lambda accessing methods like **s.length()** will throw NullPointerException unless null is handled.

## 6. These three functions in Stream.mapToInt, mapToLong, and mapToDouble

This is the most prominent group of APIs using these three interfaces. A **Stream<T>** holds elements of reference type T and can be converted into a primitive stream via:

| API | Interface parameter | Resulting Stream type |
| --- | --- | --- |
| **Stream<T>.mapToInt(...)** | ToIntFunction<? super T> | IntStream |
| **Stream<T>.mapToLong(...)** | ToLongFunction<? super T> | LongStream |
| **Stream<T>.mapToDouble(...)** | ToDoubleFunction<? super T> | DoubleStream |

The three primitive streams come with operations like **sum()**, **average()**, **summaryStatistics()**, **min()**, **max()**, and **count()**. They reduce boxing of intermediate result values compared to using Stream<Integer>, Stream<Long>, or Stream<Double> in many numeric pipelines.

Conceptual example:

~~~java
int total = orders.stream()
    .mapToInt(order -> order.getQuantity())
    .sum();

long bytes = orders.stream()
    .mapToLong(order -> order.getBytes())
    .sum();

double weight = orders.stream()
    .mapToDouble(order -> order.getWeightKg())
    .sum();
~~~

These are **illustrative API snippets**, assuming **orders** is a list of objects having those three methods. They do not run standalone without defining Order and orders.

The conversion here is: **Stream<Order> -> IntStream/LongStream/DoubleStream**. **Order** itself remains an object; the mapped outputs are primitives.

### Streams are lazy until a terminal operation

Declaring:

~~~java
IntStream quantities = orders.stream()
    .mapToInt(order -> order.getQuantity());
~~~

only constructs the pipeline; with a normal List source, extracting quantities happens when a terminal operation like **sum()**, **toArray()**, or **forEach()** runs. A Stream can be used for **a single consumption**; once a terminal operation has run, computing more statistics requires building a new pipeline or storing the needed results.

Avoid placing critical side effects inside ToIntFunction/ToLongFunction/ToDoubleFunction used in Streams. Depending on optimizations and short-circuiting, some elements might not be processed; on parallel streams, execution order and threads may also differ. Keep data extractors **independent and free of shared-state mutation** whenever possible.

## 7. Complete Java example: aggregating quantities, bytes, and measured values

Create the file **PrimitiveStreamsDemo.java**:

~~~java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.Locale;
import java.util.function.ToDoubleFunction;
import java.util.function.ToIntFunction;
import java.util.function.ToLongFunction;

public class PrimitiveStreamsDemo {
    static final class Item {
        final String name;
        final int quantity;
        final long bytes;
        final double unitPrice;

        Item(String name, int quantity, long bytes, double unitPrice) {
            this.name = name;
            this.quantity = quantity;
            this.bytes = bytes;
            this.unitPrice = unitPrice;
        }
    }

    public static void main(String[] args) {
        List<Item> items = Arrays.asList(
            new Item("A", 3, 1_500_000_000L, 12.5),
            new Item("B", 2, 2_000_000_000L, 40.0),
            new Item("C", 1,   700_000_000L, 100.0)
        );

        ToIntFunction<Item> quantity = item -> item.quantity;
        ToLongFunction<Item> byteCount = item -> item.bytes;
        ToDoubleFunction<Item> lineValue =
            item -> item.quantity * item.unitPrice;

        int totalItems = items.stream()
            .mapToInt(quantity)
            .sum();

        long totalBytes = items.stream()
            .mapToLong(byteCount)
            .sum();

        double totalValue = items.stream()
            .mapToDouble(lineValue)
            .sum();

        IntSummaryStatistics stats = items.stream()
            .mapToInt(quantity)
            .summaryStatistics();

        double meanUnitPrice = items.stream()
            .mapToDouble(item -> item.unitPrice)
            .average()
            .orElse(0.0);

        System.out.println("Tổng số lượng: " + totalItems);
        System.out.println("Tổng số byte: " + totalBytes);
        System.out.println("Tổng giá trị: " + totalValue);
        System.out.println("Min/Max số lượng: " +
            stats.getMin() + "/" + stats.getMax());
        System.out.printf(Locale.ROOT,
            "Giá đơn vị trung bình: %.2f%n", meanUnitPrice);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 PrimitiveStreamsDemo.java
java PrimitiveStreamsDemo
~~~

Output:

~~~text
Tổng số lượng: 6
Tổng số byte: 4200000000
Tổng giá trị: 217.5
Min/Max số lượng: 1/3
Giá đơn vị trung bình: 50.83
~~~

Analysis:

- **ToIntFunction<Item>** extracts quantities 3, 2, 1; **IntStream.sum()** returns 6. **summaryStatistics()** aggregates min = 1 and max = 3.
- **ToLongFunction<Item>** extracts byte counts and uses long to hold the sum 4_200_000_000, which exceeds int's range.
- **ToDoubleFunction<Item>** computes 3×12.5 = 37.5, 2×40.0 = 80.0, 1×100.0 = 100.0, summing to 217.5.
- **average()** on DoubleStream returns **OptionalDouble**, because a Stream may be empty. **orElse(0.0)** is this example's fallback policy, not a universal rule for empty datasets.
- **Locale.ROOT** and two-decimal-place formatting keep the example output stable; real business logic must decide the rounding policy.

**Currency warning:** the program uses **double unitPrice** solely to illustrate primitive extraction/arithmetic. For real money needing decimal precision, use **BigDecimal** or integer minor units (where range and rules allow); never default to double for summing monetary amounts.

## 8. Comparator.comparingInt/Long/Double comparators

Not only Stream, the **Comparator** API also accepts these three extractor types. Static Comparator methods in Java 8:

~~~java
Comparator<T> c1 = Comparator.comparingInt(extractor);
Comparator<T> c2 = Comparator.comparingLong(extractor);
Comparator<T> c3 = Comparator.comparingDouble(extractor);
~~~

This is a **type schema**, not standalone code: **extractor** must be a ToIntFunction/ToLongFunction/ToDoubleFunction matching type T. Java infers T from context and the extractor.

These methods help build ordering rules using primitive keys, avoiding subtraction-based comparisons. For example, writing **(a,b) -> a.age - b.age** can overflow int and invert order; **Comparator.comparingInt(Person::getAge)** is clearer and uses a contract-compliant comparison.

Criteria can be chained with **thenComparing(...)**, reversed with **reversed()**, to build multi-field comparators. Note that reversing the entire composed comparator differs from reversing only one component of the order.

When using **comparingDouble**, NaN, infinity, and negative zero -0.0 follow Double's comparison rules. If an application must treat NaN as invalid or group special values, define and validate business rules before sorting.

## 9. Collectors.summingInt/Long/Double and key extractors

Java 8 also provides collectors:

- **Collectors.summingInt(ToIntFunction<? super T>)**: extracts an int from each element and sums into Integer.
- **Collectors.summingLong(ToLongFunction<? super T>)**: extracts a long from each element and sums into Long.
- **Collectors.summingDouble(ToDoubleFunction<? super T>)**: extracts a double from each element and sums into Double.
- Collectors such as **averagingInt**, **averagingLong**, **averagingDouble**, **summarizingInt**, **summarizingLong**, and **summarizingDouble** also take matching primitive extractors, while the final result type is Double or a statistics object per each collector's contract.

Although extractors return primitives, **collect(...) returns an object type** defined by the collector. Thus do not assume zero boxing occurs across the entire pipeline; the advantage of primitive extractors lies mainly in extracting values and intermediate accumulation.

You can combine **Collectors.groupingBy(...)** with **Collectors.summingInt(...)** to compute group totals, or **groupingBy** with **summarizingDouble** to summarize statistics per attribute. When you simply need a total across the whole Stream, **mapToInt(...).sum()** is usually easier to read.

**Watch out for overflow:** summing on int can overflow. Summing on long also has limits. When an unbounded range is required, use more appropriate types/operations, such as BigInteger for large integers or BigDecimal when decimal precision is required.

## 10. Complete Java example: Comparator and Collector using extractors

Create the file **PrimitiveApiIntegrationDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public class PrimitiveApiIntegrationDemo {
    static final class Member {
        private final String name;
        private final int age;
        private final long bytes;
        private final double score;

        Member(String name, int age, long bytes, double score) {
            this.name = name;
            this.age = age;
            this.bytes = bytes;
            this.score = score;
        }

        String getName() {
            return name;
        }

        int getAge() {
            return age;
        }

        long getBytes() {
            return bytes;
        }

        double getScore() {
            return score;
        }
    }

    private static String names(List<Member> members) {
        return members.stream()
            .map(Member::getName)
            .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        List<Member> members = new ArrayList<>(Arrays.asList(
            new Member("An", 30, 6_000_000_000L, 4.2),
            new Member("Binh", 24, 2_000_000_000L, 4.8),
            new Member("Chi", 24, 4_000_000_000L, 4.6)
        ));

        Comparator<Member> ageThenScore =
            Comparator.comparingInt(Member::getAge)
                .thenComparing(
                    Comparator.comparingDouble(Member::getScore)
                        .reversed())
                .thenComparing(Member::getName);

        members.sort(ageThenScore);
        System.out.println("Theo tuổi/điểm: " + names(members));

        members.sort(
            Comparator.comparingLong(Member::getBytes).reversed());
        System.out.println("Byte giảm dần: " + names(members));

        int sumAges = members.stream()
            .collect(Collectors.summingInt(Member::getAge));

        long sumBytes = members.stream()
            .collect(Collectors.summingLong(Member::getBytes));

        double averageScore = members.stream()
            .collect(Collectors.averagingDouble(Member::getScore));

        System.out.println("Tổng tuổi: " + sumAges);
        System.out.println("Tổng byte: " + sumBytes);
        System.out.printf(Locale.ROOT,
            "Điểm trung bình: %.2f%n", averageScore);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 PrimitiveApiIntegrationDemo.java
java PrimitiveApiIntegrationDemo
~~~

Output:

~~~text
Theo tuổi/điểm: Binh, Chi, An
Byte giảm dần: An, Chi, Binh
Tổng tuổi: 78
Tổng byte: 12000000000
Điểm trung bình: 4.53
~~~

Key points to understand:

1. **Comparator.comparingInt(Member::getAge)** requires a ToIntFunction<Member> to extract age. Two people of the same age are then compared by descending score via **comparingDouble(...).reversed()**, and only then by name.
2. **Comparator.comparingLong(Member::getBytes)** uses long bytes as the key; reversed() yields descending order.
3. **Collectors.summingInt**, **summingLong**, and **averagingDouble** accept method references extracting the matching primitive types. The final outputs are sums/averages across the whole group.
4. The method references **Member::getAge**, **Member::getBytes**, and **Member::getScore** take one parameter at the functional interface level: a Member instance on which the corresponding instance method is invoked.
5. **List.sort** modifies the order of the list holding the elements; the sums do not depend on order in this example because the data is fixed and numbers are small, though you should not generalize that to mean floating-point double addition is always error-invariant under reordering.

### Chaining comparators in the right direction

Do not confuse:

~~~java
Comparator<Member> allReversed =
    Comparator.comparingInt(Member::getAge)
        .thenComparingDouble(Member::getScore)
        .reversed();
~~~

with:

~~~java
Comparator<Member> ageAscScoreDesc =
    Comparator.comparingInt(Member::getAge)
        .thenComparing(
            Comparator.comparingDouble(Member::getScore).reversed());
~~~

These are illustrative snippets requiring Member declared and Comparator imported. The first expression **reverses both age and score** in the combined rule; the second keeps age ascending while sorting score descending within the same age group. In the complete example, we used the second form.

## 11. Distinguishing from IntFunction, LongFunction, DoubleFunction, and operators

Similar names are the most common source of bugs. Read the **position** of the primitive in the signature carefully:

| Interface | SAM | Meaning |
| --- | --- | --- |
| **ToIntFunction<T>** | int applyAsInt(T value) | T -> int |
| **ToLongFunction<T>** | long applyAsLong(T value) | T -> long |
| **ToDoubleFunction<T>** | double applyAsDouble(T value) | T -> double |
| **IntFunction<R>** | R apply(int value) | int -> R |
| **LongFunction<R>** | R apply(long value) | long -> R |
| **DoubleFunction<R>** | R apply(double value) | double -> R |
| **IntUnaryOperator** | int applyAsInt(int operand) | int -> int |
| **LongUnaryOperator** | long applyAsLong(long operand) | long -> long |
| **DoubleUnaryOperator** | double applyAsDouble(double operand) | double -> double |
| **IntToLongFunction** | long applyAsLong(int value) | int -> long |
| **IntToDoubleFunction** | double applyAsDouble(int value) | int -> double |
| **LongToDoubleFunction** | double applyAsDouble(long value) | long -> double |

Example:

~~~java
ToIntFunction<String> length = String::length;
IntFunction<String> label = n -> "ID-" + n;
IntUnaryOperator doubleIt = n -> 2 * n;
~~~

These three lines are illustrative snippets; import the interfaces. In the first case, the **input** is String and the **output** is int. The second takes int and produces String. The last takes int and returns int.

**ToIntFunction<Integer> differs from IntUnaryOperator:** the former takes a **reference** Integer and returns int; the latter takes a **primitive** int and returns int. If a pipeline is already an IntStream and you want to transform each int, **IntUnaryOperator** fits **IntStream.map(...)** better than ToIntFunction<Integer>.

When operating on **LongStream.mapToDouble(...)**, the API takes LongToDoubleFunction, **not ToDoubleFunction<Long>**, because that stream's input element type is primitive long. Look at the **source element type** before selecting a functional interface.

## 12. Distinguishing result boxing from input boxing

Example:

~~~java
ToIntFunction<Integer> plusOne = number -> number + 1;
IntUnaryOperator plusOnePrimitive = number -> number + 1;
~~~

Both conceptually compute plus 1, yet:

- **ToIntFunction<Integer>** accepts **Integer**; adding one performs unboxing when needed. A null argument will cause NullPointerException upon unboxing.
- **IntUnaryOperator** accepts int so there is no null primitive value; it fits IntStream.
- Both return int.

The boxing-avoidance benefit of ToIntFunction lies in producing a **primitive result**. You should not claim it eliminates boxing in all cases. Many applications use **Stream<Product>** and extract an int key from each Product; there Product is already an object and has nothing to do with boxing an int input.

## 13. Common mistakes and fixes

| Incorrect code or assumption | Why it is wrong | Correct approach |
| --- | --- | --- |
| Calling **apply()** on ToIntFunction | SAM is applyAsInt(T) | Call **applyAsInt(value)** |
| Calling **applyAsInt** on ToLongFunction | SAM is applyAsLong(T) | Call **applyAsLong(value)** |
| Writing **() -> 5** for ToIntFunction<String> | SAM takes exactly one parameter | Write **s -> 5** or choose IntSupplier if no input is needed |
| Writing **(a,b) -> a+b** for ToDoubleFunction<Order> | SAM takes exactly one parameter | Compute from one input object or use a suitable BiFunction |
| Writing **ToIntFunction<String> f = s -> s.length()/2.0** | Expression returns double, does not auto-narrow to int | Use integer division for int, or switch to ToDoubleFunction |
| Using ToIntFunction to return byte counts that may exceed 2,147,483,647 | int lacks sufficient range | Use ToLongFunction and long |
| Assuming ToIntFunction<Integer> has a primitive input | Generic T is reference Integer | Choose IntUnaryOperator if int -> int is needed |
| Thinking ToLongFunction<T> is long -> T | Direction is reversed | That interface is T -> long; long -> R is LongFunction<R> |
| Using **(a,b) -> a.age-b.age** to compare | int subtraction can overflow | Use Comparator.comparingInt or Integer.compare |
| Using double to store/sum currency needing precision | Decimal numbers often lack exact binary floating-point representation | Consider BigDecimal or integer minor units |
| Running sum() on int when total can be large | Can overflow int silently | Choose long/BigInteger or checked addition |
| Assuming mapToInt computes all results eagerly | Streams are typically lazy | Recognize the terminal operation |
| Reusing a Stream after sum() | Streams can be consumed only once | Create a new pipeline |
| Inserting side effects into an extractor used in parallel | Can cause races and order dependencies | Prefer pure extractors and stable data |
| Expecting a lambda to propagate checked IOException | SAM does not declare throws checked exception | Handle locally or design an appropriate API |

### Exceptions, captured variables, and safety

The methods **applyAsInt**, **applyAsLong**, and **applyAsDouble** do not declare **throws IOException**. A lambda assigned to these interfaces cannot directly throw an unhandled checked exception; avoid arbitrary exception wrapping that obscures the contract.

Lambdas can access outer local variables if they are **final or effectively final**; this rule applies to the variable binding and does not automatically make the referenced object immutable. If multiple threads invoke a function holding shared mutable state, evaluate concurrency safety. Simple extractors reading only immutable fields or stable state are easier to understand and test.

## 14. Practice questions

**Exercise 1 — Choose interfaces.** Given an Invoice type with **getLineCount(): int**, **getFileSize(): long**, and **getRatio(): double**, declare the three corresponding extractors.

Suggested solution (illustrative snippet requiring a matching Invoice class):

~~~java
ToIntFunction<Invoice> lines = Invoice::getLineCount;
ToLongFunction<Invoice> bytes = Invoice::getFileSize;
ToDoubleFunction<Invoice> ratio = Invoice::getRatio;
~~~

**Exercise 2 — Trace outputs.** Given:

~~~java
ToIntFunction<String> length = String::length;
ToLongFunction<String> scaled = s -> 1_000_000_000L * s.length();
ToDoubleFunction<String> average = s -> s.length() / 2.0;
~~~

Predict outputs when passing `"Java"`. Answers: **4**, **4000000000L**, **2.0**. Note that the constant **1_000_000_000L** causes multiplication to use long; if an int literal and int operand were used in multiplication, the result could overflow before being assigned to long.

**Exercise 3 — From Stream<T> to a primitive stream.** Given a list with qty = 2, 3, 5, compute the sum. Write:

~~~java
int total = items.stream()
    .mapToInt(item -> item.getQuantity())
    .sum();
~~~

The answer is **10**, if items contains exactly those three elements and getQuantity returns those numbers. The illustrative snippet assumes items and the method exist.

**Exercise 4 — Check arrow direction.** To convert an int into the string `"N-7"`, do you choose ToIntFunction<String> or IntFunction<String>? Answer: **IntFunction<String>** because the input is primitive int and output is String. If converting `"N-7"` into an integer, you must define how to parse the input and can choose ToIntFunction<String> if the desired result is int.

**Exercise 5 — Sorting.** You have a List<Person> and want ascending age, then descending score for equal ages. Use:

~~~java
Comparator<Person> comparator =
    Comparator.comparingInt(Person::getAge)
        .thenComparing(
            Comparator.comparingDouble(Person::getScore).reversed());
~~~

This is an illustrative snippet requiring Person and Comparator imported. Explain why calling **reversed()** on the entire comparator would also reverse age order.

**Exercise 6 — Monetary data.** Why might ToDoubleFunction<Order> for calculating money be insufficient for accounting ledgers? Because **double has floating-point rounding inaccuracies**, and does not automatically guarantee decimal places, rounding rules, or exact currency units. In systems needing decimal accuracy, model monetary values using BigDecimal/integer minor units per business contract rather than defaulting to double.

**Exercise 7 — Where is boxing avoided?** With ToIntFunction<Integer>, which part is guaranteed to be primitive? Answer: **the return value from applyAsInt** is int. The generic Integer input is still a reference object and may be unboxed when used in arithmetic.

## Summary

**ToIntFunction<T>**, **ToLongFunction<T>**, and **ToDoubleFunction<T>** each accept one parameter of type T and return primitive **int**, **long**, and **double** via **applyAsInt**, **applyAsLong**, and **applyAsDouble**. They are the natural choice when extracting a numeric quantity from an object and feeding it into **IntStream**, **LongStream**, **DoubleStream**, comparators, or collectors.

To choose accurately, check the **input element type**, **result value range**, **desired precision**, and **signature of the receiving API**. Primitive types express data clearly and can reduce output boxing, yet do not automatically solve overflow, double rounding errors, null inputs, exceptions, or multithreaded safety.
