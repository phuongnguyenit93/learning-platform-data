# Tham chiếu phương thức tĩnh, phương thức đối tượng và hàm khởi tạo

## Mục tiêu học tập

Trong Java, **lambda expression** và **method reference** đều giúp truyền hành vi như một giá trị đến các hàm bậc cao, ví dụ `Stream.map`, `Stream.filter`, `Optional.map` hoặc `List.forEach`. Nếu một lambda chỉ gọi lại một phương thức đã tồn tại với đúng đối số, cú pháp `::` có thể biểu đạt ý định ngắn gọn và rõ hơn.

Bài học tập trung vào bốn dạng thường gặp:

- **Tham chiếu phương thức tĩnh:** `ClassName::staticMethod`.
- **Tham chiếu phương thức đối tượng đã có:** `receiver::instanceMethod` (*bound instance method reference*).
- **Tham chiếu phương thức đối tượng qua kiểu:** `ClassName::instanceMethod` (*unbound instance method reference*), nơi đối tượng nhận lời gọi được cung cấp như một đối số.
- **Tham chiếu hàm khởi tạo:** `ClassName::new` và `ElementType[]::new`.

Sau bài học, người học có thể đọc và viết đúng cả bốn dạng, chọn **functional interface** phù hợp (`Function`, `Predicate`, `Consumer`, `Supplier`, `BiFunction`...), giải thích cách Java ánh xạ đối số và suy luận kiểu, phân biệt method reference với lời gọi phương thức thực sự, nhận biết những trường hợp **không thể thay lambda bằng `::`** và dự đoán tác động của overload, `null`, checked exception cùng tác dụng phụ.

> Các ví dụ sử dụng Java 8 trở lên trừ khi có ghi chú riêng. Tư duy lập trình hàm ở đây dựa trên hàm bậc cao, hợp thành và việc kiểm soát tác dụng phụ; **dùng method reference không tự biến phương thức được tham chiếu thành hàm thuần**.

## 1. Vì sao Java cần method reference?

Giả sử đã có một phương thức để chuẩn hóa chuỗi:

```java
static String normalize(String text) {
    return text.trim().toLowerCase(java.util.Locale.ROOT);
}
```

Một pipeline có thể dùng lambda:

```java
List<String> cleaned = names.stream()
    .map(name -> normalize(name))
    .collect(Collectors.toList());
```

Nhưng thân lambda chỉ **nhận đối số rồi chuyển nguyên sang một phương thức đã tồn tại**. Ta có thể viết:

```java
List<String> cleaned = names.stream()
    .map(MyClass::normalize)
    .collect(Collectors.toList());
```

Ở đây, `MyClass::normalize` là một **tham chiếu phương thức**, không phải lời gọi `normalize(...)` ngay tại dòng tạo pipeline. Nó được dùng ở vị trí Java **mong đợi một kiểu giao diện hàm** (*functional interface*), chẳng hạn `Function<String, String>`.

Sự khác nhau quan trọng:

```text
normalize(" An ")     : gọi phương thức ngay, nhận một String

MyClass::normalize    : mô tả hành vi để dùng như một Function
```

### 1.1. Lambda và method reference cùng hướng đến SAM

Một **functional interface** có đúng một phương thức trừu tượng (*Single Abstract Method – SAM*), chẳng hạn:

```java
@FunctionalInterface
interface Formatter {
    String format(String value);
}
```

Hai cách viết sau có thể diễn đạt cùng việc biến đổi:

```java
Formatter viaLambda = value -> normalize(value);
Formatter viaReference = MyClass::normalize;

System.out.println(viaLambda.format("  An  "));
System.out.println(viaReference.format("  An  "));
```

`Formatter.format` có chữ ký `String → String`, tương thích với phương thức tĩnh `normalize(String)`. Java chuyển method reference thành đối tượng hiện thực giao diện hàm theo **kiểu đích** (*target type*) trong ngữ cảnh đó.

**Không phải mọi interface đều là functional interface.** Một interface có nhiều phương thức trừu tượng độc lập không thể tự dùng làm đích cho lambda/method reference. Các phương thức `default` và phương thức của `Object` không được tính giống các phương thức trừu tượng độc lập khi xác định SAM.

### 1.2. Bốn dạng cú pháp trong một bảng

| Dạng | Ví dụ | Hành vi được tham chiếu | Ví dụ kiểu đích |
| --- | --- | --- | --- |
| `ClassName::staticMethod` | `Integer::parseInt` | Gọi phương thức tĩnh với các đối số từ SAM | `Function<String, Integer>` |
| `receiver::instanceMethod` | `prefix::concat` | Gọi trên **đối tượng đã cố định** | `Function<String, String>` |
| `ClassName::instanceMethod` | `String::trim` | Lấy **đối số đầu** làm receiver, rồi gọi phương thức | `Function<String, String>` |
| `ClassName::new` | `ArrayList::new` | Tạo đối tượng bằng constructor | `Supplier<List<String>>` |
| `ElementType[]::new` | `String[]::new` | Tạo mảng với kích thước nhận từ SAM | `IntFunction<String[]>` |

Dạng thứ ba dễ gây nhầm nhất vì nhìn giống dạng phương thức tĩnh. Phải nhìn **phương thức được khai báo là static hay instance** và **kiểu đích** để biết cách khớp các đối số.

## 2. Kiểu đích quyết định method reference có hợp lệ không

Method reference là biểu thức **phụ thuộc ngữ cảnh kiểu** (*poly expression*) trong các ngữ cảnh phù hợp: bản thân `String::trim` không đứng độc lập như một giá trị có kiểu được suy ra tùy ý; compiler cần biết đang muốn một `Function`, `UnaryOperator` hay functional interface tương thích.

Ví dụ:

```java
Function<String, String> trim = String::trim;
UnaryOperator<String> trimAlso = String::trim;

System.out.println(trim.apply("  An  ")); // "An"
```

Hai interface đều có phương thức một đối số nhận `String` và trả `String`, vì vậy cả hai đều tương thích với `String::trim`.

Nhưng dạng sau không hợp lệ:

```java
// var trim = String::trim;
// LỖI biên dịch: không có target type để suy ra method reference.
```

Khi đã gắn target type, method reference sẽ được Java kiểm tra **số lượng, thứ tự, khả năng tương thích tham số, kiểu trả về và checked exception** theo phương thức SAM. Sự tương thích có thể bao gồm chuyển đổi boxing/unboxing hoặc kiểu tham chiếu phù hợp, không chỉ so khớp chuỗi chữ ký giống hệt.

### 2.1. Các functional interface thường dùng

Gói `java.util.function` cung cấp những interface phổ biến:

| Interface | Phương thức SAM | Khi nào dùng |
| --- | --- | --- |
| `Function<T, R>` | `R apply(T t)` | Một đầu vào, một giá trị trả về |
| `UnaryOperator<T>` | `T apply(T t)` | Biến đổi trong cùng một kiểu |
| `Predicate<T>` | `boolean test(T t)` | Kiểm tra điều kiện |
| `Consumer<T>` | `void accept(T t)` | Thực hiện hành động, không trả giá trị |
| `Supplier<T>` | `T get()` | Cung cấp giá trị, không nhận đối số |
| `BiFunction<T, U, R>` | `R apply(T t, U u)` | Hai đầu vào, một kết quả |
| `BiPredicate<T, U>` | `boolean test(T t, U u)` | Hai đầu vào và kết quả boolean |
| `IntUnaryOperator` | `int applyAsInt(int operand)` | Dùng kiểu nguyên thủy `int` để tránh boxing |
| `IntFunction<R>` | `R apply(int value)` | Một đối số `int`, thường dùng tạo mảng |

Ví dụ:

```java
Predicate<String> nonNull = Objects::nonNull;
Consumer<String> printer = System.out::println;
Supplier<List<String>> makeList = ArrayList::new;
IntUnaryOperator absolute = Math::abs;
```

Những ví dụ trên cần các import phù hợp như `java.util.*` và `java.util.function.*`. Mỗi dòng dùng một **phương thức SAM làm đích**, chứ không phải lời gọi phương thức ngay lúc khai báo.

## 3. Tham chiếu phương thức tĩnh: `ClassName::staticMethod`

Phương thức tĩnh thuộc **lớp**, không cần một receiver instance cụ thể. Method reference dùng tên lớp rồi `::` và tên phương thức.

### 3.1. Ví dụ: phân tích số nguyên

```java
Function<String, Integer> parse = Integer::parseInt;

// Lambda tương ứng về phép tính giá trị:
Function<String, Integer> parseLambda =
    text -> Integer.parseInt(text);

System.out.println(parse.apply("42")); // 42
```

`Integer.parseInt(String)` có kiểu gần với `String → int`. Khi đặt vào `Function<String, Integer>`, Java có thể **boxing** kết quả `int` thành `Integer`.

Ở đây không có đối tượng `Integer` nào được làm receiver. Ngữ nghĩa chính là:

```text
parse.apply(text) → Integer.parseInt(text)
```

### 3.2. Ví dụ: phương thức tiện ích nghiệp vụ

```java
final class TextRules {
    private TextRules() {}

    static String normalize(String text) {
        return text.trim().toLowerCase(Locale.ROOT);
    }

    static boolean isLong(String text) {
        return text.length() >= 8;
    }
}

Function<String, String> normalize = TextRules::normalize;
Predicate<String> isLong = TextRules::isLong;
```

Trong pipeline:

```java
List<String> normalized = names.stream()
    .map(TextRules::normalize)
    .filter(TextRules::isLong)
    .collect(Collectors.toList());
```

Hai method reference diễn tả “dùng quy tắc đã có” thay vì lặp lại thân lambda. Một lợi ích bảo trì là khi đổi implementation của `TextRules.normalize`, các nơi tham chiếu vẫn dùng chung định nghĩa.

### 3.3. Static method có nhiều đối số

```java
IntBinaryOperator maximum = Math::max;

int result = maximum.applyAsInt(12, 9); // 12
```

`Math.max` có các overload cho `int`, `long`, `float` và `double`. Vì `IntBinaryOperator` mong đợi `(int, int) → int`, compiler chọn overload phù hợp.

**Không có quy tắc “method reference phải chỉ vào phương thức một tham số”.** Số đối số phụ thuộc kiểu SAM; phương thức tĩnh có thể nhận không, một hoặc nhiều đối số.

### 3.4. Phương thức tĩnh có thể ném lỗi

```java
Function<String, Integer> parse = Integer::parseInt;

// parse.apply("abc") ném NumberFormatException.
```

Method reference **không tự biến ngoại lệ thành `Optional.empty()` hoặc `Result.Err`**. Nó chỉ chuyển việc gọi phương thức theo giao diện hàm. Khi dữ liệu ngoài có thể sai, cần xác định ở đâu bắt hoặc mô hình hóa lỗi một cách tường minh.

## 4. Tham chiếu phương thức đối tượng đã có: `receiver::instanceMethod`

Dạng **bound instance method reference** đã có đối tượng cụ thể ở phía trái của `::`. Đối tượng này là **receiver cố định** của những lần gọi sau.

Ví dụ:

```java
String prefix = "ID-";

Function<String, String> addPrefix = prefix::concat;

System.out.println(addPrefix.apply("100")); // "ID-100"
System.out.println(addPrefix.apply("101")); // "ID-101"
```

Có thể đọc tương ứng:

```text
prefix::concat

≈ argument -> prefix.concat(argument)
```

Ở đây:

- `prefix` là đối tượng `String` đã có.
- `concat(String)` nhận một đối số.
- `Function<String, String>` nhận một `String` rồi trả `String`.
- Receiver `prefix` **không** được truyền như một tham số của `Function.apply`; nó đã được liên kết vào method reference.

### 4.1. Phương thức instance không nhận đối số

Một method reference gắn với đối tượng có thể phù hợp với `Supplier`:

```java
String label = "ready";

Supplier<Integer> labelLength = label::length;
Supplier<String> labelUpper = label::toUpperCase;

System.out.println(labelLength.get()); // 5
System.out.println(labelUpper.get());  // "READY"
```

Vì `String.length()` và `String.toUpperCase()` không nhận đối số (ở overload được chọn), target type là functional interface **không có tham số đầu vào**.

### 4.2. Bound receiver được đánh giá lúc tạo tham chiếu

Đây là một điểm **không nên bỏ qua khi refactor lambda thành method reference**.

```java
String maybeNull = null;

// Supplier<String> bound = maybeNull::toUpperCase;
// Ném NullPointerException ngay khi đánh giá biểu thức method reference.

Supplier<String> deferred = () -> maybeNull.toUpperCase();
// Tạo lambda thành công.
// deferred.get(); // Ném NullPointerException khi gọi get().
```

Java đánh giá biểu thức receiver ở bên trái `::` **tại thời điểm tạo bound method reference** và yêu cầu receiver khác `null`. Còn lambda trong ví dụ chỉ truy cập `maybeNull` khi `get()` được gọi.

**Kết luận:** `receiver::method` và `() -> receiver.method()` thường tương đương về **giá trị nếu cả hai thực thi thành công**, nhưng có thể khác về **thời điểm đánh giá receiver, thời điểm phát sinh lỗi hoặc tác dụng phụ**.

### 4.3. Không phải method reference nào cũng chụp bản sao dữ liệu

```java
StringBuilder builder = new StringBuilder("A");
Supplier<String> readBuilder = builder::toString;

builder.append("B");

System.out.println(readBuilder.get()); // "AB"
```

Method reference giữ **receiver object** đã có, không tự snapshot trạng thái bên trong object. Nếu receiver mutable, kết quả vẫn có thể thay đổi theo mutation.

Đây là ví dụ cho thấy **cú pháp `::` không bảo đảm tính thuần hoặc tính bất biến**.

### 4.4. Một receiver, nhiều lần gọi

```java
List<String> audit = new ArrayList<>();
Consumer<String> appendAudit = audit::add;

appendAudit.accept("A");
appendAudit.accept("B");

System.out.println(audit); // [A, B]
```

`List.add(E)` trả `boolean`, còn `Consumer.accept` trả `void`; trường hợp này tương thích vì kết quả trả về có thể được bỏ qua khi dùng phương thức đích void-compatible.

Tuy nhiên, `audit::add` **gây tác dụng phụ** khi thêm phần tử. Nó là một method reference hợp lệ nhưng không phải pure function. Nên đặt loại callback này ở ranh giới hiệu ứng, tránh dùng như phép biến đổi thuần trong pipeline đòi luật đại số.

## 5. Tham chiếu phương thức đối tượng qua kiểu: `ClassName::instanceMethod`

Dạng này còn gọi là **unbound instance method reference**. Khác với `prefix::concat`, **chưa có receiver cụ thể**. Thay vào đó, **đối số đầu tiên của phương thức SAM** sẽ trở thành receiver khi gọi.

### 5.1. Một receiver và không đối số tường minh

```java
Function<String, String> trim = String::trim;
ToIntFunction<String> length = String::length;

System.out.println(trim.apply("  An  ")); // "An"
System.out.println(length.applyAsInt("An")); // 2
```

Đọc:

```text
String::trim với Function<String, String>

≈ text -> text.trim()
```

Trong biểu thức `trim.apply("  An  ")`:

1. `"  An  "` được truyền vào phương thức SAM `apply`.
2. Giá trị đó trở thành **receiver**.
3. Java gọi `receiver.trim()` và trả kết quả.

Vì receiver chưa bị cố định nên có thể gọi cùng reference trên nhiều chuỗi khác nhau.

### 5.2. Receiver cộng thêm tham số phương thức

```java
BiFunction<String, Integer, String> suffixFrom =
    String::substring;

System.out.println(suffixFrom.apply("Functional", 4));
// "tional"
```

`String.substring(int beginIndex)` cần một receiver `String` và một đối số `int`. Target `BiFunction<String, Integer, String>` cấp cả hai:

```text
suffixFrom.apply(text, index)
→ text.substring(index)
```

Sơ đồ tương ứng:

```mermaid
flowchart LR
    A["SAM argument 1: String"] --> R["Receiver"]
    B["SAM argument 2: Integer"] --> P["substring(int)"]
    R --> M["receiver.substring(index)"]
    P --> M
    M --> C["String result"]
```

Dùng predicate hai tham số cũng tương tự:

```java
BiPredicate<String, String> sameIgnoringCase =
    String::equalsIgnoreCase;

System.out.println(
    sameIgnoringCase.test("Java", "JAVA")
); // true
```

### 5.3. Dạng unbound không phải phương thức tĩnh

So sánh:

```java
// Static:
Function<String, Integer> parse = Integer::parseInt;

// Unbound instance:
Function<String, String> lowercase = String::toLowerCase;

// Bound instance:
String fixed = "Hello";
Supplier<String> lowercaseFixed = fixed::toLowerCase;
```

Dù cùng có `TypeName::method` ở hai dòng đầu, `Integer.parseInt` là **static**, còn `String.toLowerCase` là **instance**. Cách compiler ánh xạ tham số hoàn toàn khác nhau.

### 5.4. Nếu receiver do SAM cung cấp là null thì sao?

```java
Function<String, String> trim = String::trim;

// trim.apply(null);
// Ném NullPointerException khi gọi apply.
```

Khác với `maybeNull::trim` (bound), `String::trim` không có receiver để kiểm tra tại lúc tạo reference. Lỗi xuất hiện lúc **gọi** với receiver `null`.

Đó là một khác biệt quan trọng khi đọc và thay thế code dùng method reference.

## 6. Tham chiếu hàm khởi tạo: `ClassName::new`

Dạng `ClassName::new` tham chiếu **constructor**, không gọi constructor ngay. Số lượng và kiểu tham số của functional interface quyết định constructor nào phù hợp.

### 6.1. Constructor không đối số

```java
Supplier<List<String>> makeNames = ArrayList::new;

List<String> first = makeNames.get();
List<String> second = makeNames.get();

first.add("An");

System.out.println(first);  // [An]
System.out.println(second); // []
System.out.println(first == second); // false
```

`ArrayList::new` ở đây có nghĩa gần với:

```java
Supplier<List<String>> makeNamesLambda =
    () -> new ArrayList<>();
```

**Mỗi lần gọi `get()` mới thực thi constructor** và tạo một đối tượng mới. Không nhầm `ArrayList::new` với `new ArrayList<>()` — biểu thức sau tạo object ngay.

### 6.2. Constructor một đối số

Một lớp dữ liệu mẫu:

```java
final class Person {
    private final String name;
    private final int age;

    Person() {
        this("Unknown", 0);
    }

    Person(String name) {
        this(name, 0);
    }

    Person(String name, int age) {
        this.name = name;
        this.age = age;
    }

    String getName() {
        return name;
    }

    int getAge() {
        return age;
    }
}
```

Ta có thể chọn constructor `Person(String)`:

```java
Function<String, Person> makePerson = Person::new;

Person an = makePerson.apply("An");
System.out.println(an.getName()); // "An"
System.out.println(an.getAge());  // 0
```

Vì `Function<String, Person>` có một tham số `String`, compiler khớp với constructor `Person(String)`.

### 6.3. Constructor hai đối số

```java
BiFunction<String, Integer, Person> makePersonWithAge =
    Person::new;

Person binh = makePersonWithAge.apply("Bình", 25);

System.out.println(binh.getName()); // "Bình"
System.out.println(binh.getAge());  // 25
```

Target `BiFunction<String, Integer, Person>` tương ứng với `Person(String, int)` nhờ unboxing `Integer` thành `int`.

Một method reference `Person::new` vì vậy có thể được dùng cho **nhiều constructor khác nhau**, tùy kiểu đích tại chỗ khai báo. Nó không tự có một chữ ký độc lập, duy nhất.

### 6.4. Constructor reference không tự bảo đảm thuần

Tạo một object bằng `new` có thể là hoạt động dễ kiểm soát, nhưng constructor vẫn có thể đọc thời gian, tăng bộ đếm tĩnh, ghi log, tạo tệp hoặc ném ngoại lệ. Cú pháp `Person::new` **không loại bỏ tác dụng phụ** đó.

Trong thiết kế FP, ưu tiên đối tượng giá trị bất biến và constructor xác định nếu mục tiêu là suy luận về dữ liệu; còn thao tác thực thi có hiệu ứng cần được tổ chức rõ ở ranh giới thích hợp.

## 7. Tham chiếu constructor của mảng: `ElementType[]::new`

Java cho phép tạo mảng bằng method reference:

```java
IntFunction<String[]> stringArrayFactory = String[]::new;

String[] labels = stringArrayFactory.apply(3);

System.out.println(labels.length); // 3
```

Kiểu đích `IntFunction<String[]>` nhận một kích thước `int` và trả mảng `String[]`. Lambda tương ứng:

```java
IntFunction<String[]> stringArrayLambda =
    size -> new String[size];
```

Ứng dụng phổ biến với `Stream.toArray`:

```java
String[] values = Stream.of("An", "Bình", "Chi")
    .map(String::toUpperCase)
    .toArray(String[]::new);
```

`toArray(String[]::new)` cung cấp nhà máy tạo mảng đúng kiểu `String[]` dựa trên kích thước do Stream yêu cầu.

**Không nhầm với `ArrayList::new`:** một loại tạo object danh sách; loại còn lại tạo mảng có kích thước. `String[]::new` đòi functional interface có đối số độ dài kiểu `int` hoặc tương thích; `Supplier<String[]>` không có đối số nên không khớp trực tiếp với việc tạo mảng một chiều cần kích thước.

## 8. Overload, target typing và generic: compiler chọn phương thức nào?

Java cho phép **overload** phương thức và constructor. Khi viết `Math::max`, `System.out::println` hoặc `Person::new`, chưa chắc chỉ có một phương thức cùng tên. Compiler căn cứ vào **target type** và các quy tắc overload để tìm phương thức tương thích.

### 8.1. Cùng tên overload, khác target type

```java
IntBinaryOperator maxInt = Math::max;
DoubleBinaryOperator maxDouble = Math::max;

System.out.println(maxInt.applyAsInt(3, 7));       // 7
System.out.println(maxDouble.applyAsDouble(3.1, 7.2)); // 7.2
```

`IntBinaryOperator` chọn cách gọi với `int`, còn `DoubleBinaryOperator` chọn overload với `double`.

Tương tự:

```java
Consumer<String> printString = System.out::println;
IntConsumer printInt = System.out::println;

printString.accept("xin chào");
printInt.accept(42);
```

Cả hai dùng một method reference ở dạng bound (`System.out` là đối tượng `PrintStream`), nhưng loại đối số của SAM giúp xác định overload.

### 8.2. Không có target type hoặc target type mơ hồ

```java
// var p = System.out::println; // Không biên dịch.
// Object x = String::trim;     // Không phải target type SAM.
```

Một method reference cần được đặt trong ngữ cảnh compiler có thể suy ra **functional interface cụ thể**. Khi overload ở **phương thức nhận callback**, có thể có trường hợp compiler không phân giải được kiểu đích; khi đó nên dùng **biến có kiểu tường minh**, ép về functional interface thích hợp hoặc viết lambda có tham số khai báo kiểu.

Ví dụ:

```java
Function<String, Integer> parseInt = Integer::parseInt;

// Biến parseInt đã có target type cụ thể.
Integer value = parseInt.apply("100");
```

Viết tường minh kiểu ở những chỗ giao thoa nhiều overload thường giúp code dễ đọc và thông báo lỗi compiler rõ hơn.

### 8.3. Generic và method reference

```java
Function<String, String> id = Function.identity();

Function<String, String> clean = String::trim;

Function<String, String> pipeline = id.andThen(clean);

System.out.println(pipeline.apply("  Java  ")); // "Java"
```

`Function.identity()` là helper generic trả hàm đồng nhất cho kiểu đích tương ứng. Nó không dùng cú pháp `::` nhưng là công cụ hữu ích để kết hợp với method reference. Trong trường hợp khác, nếu một phương thức generic được tham chiếu, compiler có thể suy luận tham số kiểu từ SAM phù hợp.

### 8.4. Kiểu trả về và kết quả bị bỏ qua

Một method reference đến phương thức trả giá trị có thể được đặt vào functional interface kiểu `void` trong trường hợp tương thích, khi kết quả lời gọi được phép bỏ qua:

```java
List<String> list = new ArrayList<>();
Consumer<String> addItem = list::add; // add trả boolean

addItem.accept("A"); // Bỏ qua boolean, nhưng list đã đổi.
```

Điều này **không** có nghĩa mọi kiểu trả về đều chuyển đổi tùy ý. Sự tương thích của biểu thức method reference phụ thuộc vào cả chữ ký SAM, cách khớp overload và các quy tắc Java. Khi compiler báo không hợp lệ, hãy đọc kỹ hướng ánh xạ đối số và kiểu trả về thay vì chỉ xem hai phương thức có cùng tên.

## 9. Method reference không luôn thay được mọi lambda

Cú pháp `::` ngắn, nhưng nên dùng khi nó **diễn đạt đúng hành vi**. Các trường hợp sau thường cần lambda.

### 9.1. Cần gắn thêm đối số cố định không phải receiver

Giả sử muốn kiểm tra tiền tố `"ERR"`:

```java
Predicate<String> startsWithError =
    value -> value.startsWith("ERR");
```

`String::startsWith` ở dạng unbound cần **hai đối số**: receiver và tiền tố. Nó phù hợp với:

```java
BiPredicate<String, String> startsWith = String::startsWith;

System.out.println(startsWith.test("ERROR", "ERR")); // true
```

Nhưng để khóa tiền tố thành `"ERR"` trong một `Predicate<String>`, lambda `value -> value.startsWith("ERR")` là cách đơn giản, rõ nghĩa. Method reference không cung cấp cơ chế **partial application tùy ý cho mọi tham số**; dạng bound chỉ cố định receiver.

### 9.2. Cần thêm logic trước hoặc sau lời gọi

```java
Function<String, Integer> safeLength =
    text -> text == null ? 0 : text.trim().length();
```

Không có một method reference duy nhất ở đây biểu diễn cả kiểm tra `null`, `trim` và `length`. Có thể trích các hàm riêng rồi hợp thành, nhưng không nên ép một chuỗi nhiều bước thành `::` nếu làm mất tính dễ đọc.

### 9.3. Cần phân nhánh hoặc quản lý ngoại lệ

```java
Function<String, Integer> parseOrZero = text -> {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return 0;
    }
};
```

`Integer::parseInt` tự nó vẫn ném lỗi. Lambda ở trên chứa **chính sách fallback**; thay bằng `Integer::parseInt` sẽ làm thay đổi hành vi.

Trong ứng dụng cần phân biệt lỗi đầu vào, trả một cấu trúc `Result` hoặc `Optional` theo hợp đồng thường phù hợp hơn việc âm thầm chọn `0`. Đây là quyết định nghiệp vụ, không do method reference quyết định.

### 9.4. Cần kết hợp hai hàm

```java
Function<String, String> trim = String::trim;
Function<String, String> upper = String::toUpperCase;

Function<String, String> normalized =
    trim.andThen(upper);

System.out.println(normalized.apply("  java  ")); // "JAVA"
```

Ở đây mỗi bước có method reference riêng; việc hợp thành được biểu diễn bằng `andThen`. Nếu thứ tự đảo lại:

```java
Function<String, String> upperThenTrim =
    upper.andThen(trim);
```

Với ví dụ chuỗi đơn giản, kết quả có thể tình cờ giống nhau; nhưng nói chung **hợp thành không giao hoán**. `f.andThen(g)` thực hiện `f` rồi `g`, còn `f.compose(g)` thực hiện `g` rồi `f`.

## 10. Method reference trong Stream: biến đổi và hợp thành

Một ứng dụng phổ biến là dùng method reference như callback trong Stream API. Ví dụ một danh sách tên:

```java
List<String> rawNames = Arrays.asList(
    "  An  ",
    "   ",
    " Bình ",
    "Chi"
);

List<String> displayNames = rawNames.stream()
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .map(String::toUpperCase)
    .collect(Collectors.toList());

System.out.println(displayNames); // [AN, BÌNH, CHI]
```

Ở đây:

- `String::trim` là unbound instance reference: mỗi phần tử là receiver.
- Predicate `name -> !name.isEmpty()` cần phủ định logic; `String::isEmpty` tự nó chỉ có nghĩa “rỗng”, nên không thể thay nguyên dạng mà không đổi điều kiện lọc.
- `String::toUpperCase` là unbound instance reference dùng trên từng chuỗi còn lại.
- `Collectors.toList()` thu thập kết quả theo thứ tự stream khi các điều kiện của stream và collector được thỏa.

### 10.1. Khi dùng tham chiếu tĩnh làm bộ lọc

```java
List<String> nonNullNames = rawNames.stream()
    .filter(Objects::nonNull)
    .collect(Collectors.toList());
```

`Objects::nonNull` là static reference, tương ứng với `value -> Objects.nonNull(value)`. Nó không có receiver instance.

Khi tiếp tục với `String::trim`, việc loại `null` trước giúp tránh `NullPointerException` do receiver null. Nếu dữ liệu có thể null, thứ tự các bước phải được thiết kế có chủ đích.

### 10.2. Khi dùng constructor reference trong collect

```java
List<String> copied = rawNames.stream()
    .collect(Collectors.toCollection(ArrayList::new));
```

`ArrayList::new` được dùng như **Supplier** để tạo container kết quả cho collector. Đây không phải biến đổi từng phần tử, mà là cung cấp cách khởi tạo cấu trúc tích lũy.

Các factory do collector dùng có thể được gọi theo chính sách của collector (ví dụ với các phần tích lũy trong xử lý song song). Không nên phụ thuộc vào số lần gọi constructor reference nếu API không cam kết điều đó.

### 10.3. Kiểu nguyên thủy trong Stream

```java
int sumLengths = rawNames.stream()
    .filter(Objects::nonNull)
    .mapToInt(String::length)
    .sum();

System.out.println(sumLengths);
```

`mapToInt` cần `ToIntFunction<String>`, nên `String::length` phù hợp. Dùng `IntStream` có thể tránh boxing từng `int` thành `Integer` trong một số pipeline.

## 11. Method reference trong Optional và Comparator

### 11.1. Optional.map và khả năng thiếu dữ liệu

```java
Optional<String> nickname = Optional.of("  An  ");

Optional<String> trimmed =
    nickname.map(String::trim);

System.out.println(trimmed.orElse("ẩn danh")); // "An"
```

`Optional.map` chỉ áp dụng callback khi có giá trị; nếu `Optional.empty()`, callback không được chạy. Đây là một biểu hiện của tư duy **Functor**: dùng hàm `A → B` để biến đổi giá trị trong ngữ cảnh `Optional<A>`, giữ ngữ nghĩa có/không có giá trị.

```java
Optional<String> missing = Optional.empty();

Optional<Integer> length = missing.map(String::length);
System.out.println(length.isPresent()); // false
```

Nếu mapper trả về `null`, `Optional.map` tạo `Optional.empty()` theo hợp đồng Java, thay vì giữ `null` bên trong. Nếu mapper trả về `Optional<B>` và muốn loại lớp lồng nhau, dùng `Optional.flatMap` với hàm thích hợp, không phải `map`.

### 11.2. Comparator.comparing dùng method reference

Giả sử có `Person` với `getName()` từ mục 6:

```java
Comparator<Person> byName =
    Comparator.comparing(Person::getName);

List<Person> people = new ArrayList<>();
people.add(new Person("Bình", 25));
people.add(new Person("An", 20));

people.sort(byName);

System.out.println(people.get(0).getName()); // "An"
```

`Person::getName` là unbound instance reference: comparator nhận một `Person`, rồi lấy khóa so sánh từ receiver đó.

Nếu tên có thể null, cần đưa ra chính sách với `Comparator.nullsFirst`/`nullsLast` hoặc một bước chuẩn hóa trước khi so sánh. Method reference không tự quyết định cách xử lý null.

### 11.3. Khi nào nên dùng lambda để nói rõ hơn?

Đặt cạnh nhau:

```java
Comparator<Person> byName =
    Comparator.comparing(Person::getName);

Comparator<Person> byNormalizedName =
    Comparator.comparing(
        p -> p.getName().trim().toLowerCase(Locale.ROOT)
    );
```

Phương án thứ hai có nhiều bước biến đổi khóa; lambda nói rõ quy tắc. Không cần cố dùng method reference ở mọi vị trí. **Khả năng đọc** và **hợp đồng xử lý dữ liệu** quan trọng hơn độ ngắn của cú pháp.

## 12. Method reference và tác dụng phụ: liên hệ với Functional Programming

Method reference là cú pháp truyền hành vi; nó **không thay đổi bản chất** của phương thức đích.

| Tham chiếu | Bản chất hành vi | Điều cần lưu ý |
| --- | --- | --- |
| `String::trim` | Biến đổi không sửa receiver `String` | Nếu receiver null thì ném lỗi |
| `Math::abs` | Tính toán dựa trên đối số | Có trường hợp biên của số nguyên như `Integer.MIN_VALUE` |
| `Integer::parseInt` | Tính từ chuỗi nhưng có thể ném `NumberFormatException` | Không phải hàm tổng quát cho mọi chuỗi |
| `System.out::println` | Ghi ra output | Tác dụng phụ I/O |
| `list::add` | Sửa danh sách mutable | Tác dụng phụ trên receiver |
| `ArrayList::new` | Cấp phát object mới | Có hành vi tạo instance, không đồng nhất với một giá trị cố định |
| `random::nextInt` | Đọc/đổi trạng thái bộ sinh ngẫu nhiên | Không xác định chỉ từ đối số SAM |

### 12.1. Không lẫn “viết theo kiểu hàm” với “hàm thuần”

```java
Consumer<String> logger = System.out::println;
```

`Consumer` là functional interface; `System.out::println` là method reference. Nhưng gọi `logger.accept("x")` vẫn ghi ra môi trường ngoài. Không thể coi nó tương đương một hàm thuần chỉ vì cú pháp trông giống FP.

Ví dụ thuần hơn:

```java
Function<String, String> normalize =
    String::trim;

String result = normalize.apply("  An  ");
```

`String.trim` không sửa đầu vào, có kết quả xác định theo chuỗi cung cấp, phù hợp để hợp thành trong lõi xử lý dữ liệu. Nếu yêu cầu là các chuỗi không null, có thể diễn tả rõ tiền điều kiện tại ranh giới.

### 12.2. Biến đổi đối tượng mutable có thể phá suy luận

```java
List<String> history = new ArrayList<>();
Consumer<String> writeHistory = history::add;

writeHistory.accept("opened");
writeHistory.accept("closed");

// history đã bị thay đổi.
```

Cách dùng này có thể hợp lý trong lớp thực thi I/O hoặc một khối mutation cục bộ được kiểm soát. Nhưng nếu callback được đưa vào một pipeline giả định tính thuần, thứ tự gọi, số lần lặp hoặc thực thi song song có thể ảnh hưởng kết quả.

Một nguyên tắc thực dụng là giữ **functional core** với các phương thức biến đổi rõ đầu vào/đầu ra và đưa các callback `Consumer` có hiệu ứng sang **imperative shell** khi thích hợp.

### 12.3. Method reference và lambda có thể khác thời điểm gây hiệu ứng

```java
Supplier<Logger> loggerFactory = () -> createLogger();

// Consumer<String> bound = createLogger()::log;
// createLogger() chạy khi tạo bound reference.

Consumer<String> deferred =
    msg -> createLogger().log(msg);
// createLogger() chạy mỗi khi gọi deferred.accept(msg).
```

Ví dụ là minh họa về **thời điểm đánh giá**, với `Logger` và `createLogger` là các thành phần giả định của ứng dụng. Nó không nói mọi method reference phải luôn có hiệu ứng; chỉ nhắc rằng chuyển qua `::` có thể đổi thời điểm tạo receiver và số lần chạy biểu thức ở phía trái.

Nếu muốn tránh sự khác biệt này, hãy giữ receiver là đối tượng đã có và xác định rõ lifecycle của nó.

## 13. Checked exception và giới hạn của functional interface chuẩn

Các functional interface như `Function<T,R>` không khai báo `throws IOException` trong phương thức `apply`. Vì vậy, không thể tùy tiện chuyển mọi phương thức có checked exception thành `Function`.

Ví dụ từ Java 11 trở lên:

```java
// Function<Path, String> reader = Files::readString;
// Không biên dịch: Files.readString(Path) khai báo IOException,
// trong khi Function.apply không khai báo checked exception đó.
```

Một cách xử lý tại ranh giới là dùng lambda bắt và chuyển ngoại lệ theo chính sách ứng dụng:

```java
Function<Path, String> reader = path -> {
    try {
        return Files.readString(path); // Java 11+
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
};
```

Cách này chuyển checked exception thành unchecked exception; không mặc nhiên là lựa chọn tốt nhất. Trong hệ thống cần biểu diễn lỗi như dữ liệu, có thể dùng kiểu `Result<PathContent, ReadError>` hoặc functional interface chuyên biệt có `throws` để phản ánh hợp đồng.

**Kết luận:** method reference chỉ hợp lệ nếu phương thức đích tương thích với phần `throws` của SAM và ngữ cảnh kiểu. Việc “đổi lambda thành `::`” không thể xóa bỏ yêu cầu quản lý ngoại lệ.

## 14. Ví dụ tổng hợp: bốn dạng method reference trong một chương trình

Đoạn sau là ví dụ độc lập có thể đặt trong tệp `MethodReferencesDemo.java` và chạy với Java 8+. Nó cho thấy bốn dạng chính cùng một số functional interface thường dùng.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.IntFunction;
import java.util.function.Supplier;
import java.util.stream.Collectors;

public class MethodReferencesDemo {
    static String normalize(String text) {
        return text.trim().toLowerCase(Locale.ROOT);
    }

    static final class Person {
        private final String name;

        Person(String name) {
            this.name = name;
        }

        String getName() {
            return name;
        }
    }

    public static void main(String[] args) {
        // (1) Phương thức tĩnh: ClassName::staticMethod
        Function<String, String> normalize =
            MethodReferencesDemo::normalize;

        // (2) Phương thức của object đã có: receiver::method
        String prefix = "user:";
        Function<String, String> withPrefix = prefix::concat;

        // (3) Phương thức instance qua kiểu: ClassName::method
        Function<String, String> trim = String::trim;

        // (4) Constructor: ClassName::new
        Function<String, Person> makePerson = Person::new;
        Supplier<List<String>> makeList = ArrayList::new;

        // (5) Constructor mảng: ElementType[]::new
        IntFunction<String[]> makeArray = String[]::new;

        String[] input = makeArray.apply(2);
        input[0] = "  AN  ";
        input[1] = "  BÌNH ";

        List<String> cleaned = Arrays.stream(input)
            .map(trim)
            .map(normalize)
            .map(withPrefix)
            .collect(Collectors.toCollection(ArrayList::new));

        List<String> copy = makeList.get();
        copy.addAll(cleaned);

        List<Person> people = copy.stream()
            .map(makePerson)
            .collect(Collectors.toList());

        for (Person person : people) {
            System.out.println(person.getName());
        }
        // user:an
        // user:bình

        // Unbound instance với receiver + tham số riêng:
        BiFunction<String, Integer, String> fromIndex =
            String::substring;
        System.out.println(fromIndex.apply("Lambda", 2));
        // mbda
    }
}
```

### 14.1. Đọc từng lớp trong pipeline

```text
String[]
  → Arrays.stream(input)
  → map(trim)                  // String::trim
  → map(normalize)             // MethodReferencesDemo::normalize
  → map(withPrefix)            // prefix::concat
  → collect(ArrayList::new)    // Supplier<List<String>>
  → map(makePerson)            // Person::new
  → List<Person>
```

Các tham chiếu trên mô tả **chức năng chuyển đổi**; dữ liệu chỉ được xử lý khi stream được tiêu thụ bởi terminal operation như `collect`. Trong Java Stream, các bước trung gian như `map` mang tính lazy về đánh giá phần tử, nhưng không nên suy rằng tất cả tác vụ hoặc nguồn dữ liệu cũng lazy trong mọi API.

### 14.2. Kiểm chứng tính đúng đắn

Với ví dụ trên, có thể thử thay từng method reference bằng lambda tương ứng:

- `MethodReferencesDemo::normalize` → `s -> MethodReferencesDemo.normalize(s)`.
- `prefix::concat` → `s -> prefix.concat(s)`.
- `String::trim` → `s -> s.trim()`.
- `Person::new` → `s -> new Person(s)`.
- `String[]::new` → `size -> new String[size]`.

Khi các điều kiện về receiver, overload, checked exception và tác dụng phụ được giữ, các phiên bản thường tương đương theo kết quả. Tuy nhiên, so sánh một số ví dụ thành công không phải bằng chứng rằng **mọi** phép chuyển đổi đều giữ đúng thời điểm đánh giá hoặc quan sát runtime.

## 15. Chọn lambda hay method reference: quy trình quyết định

Khi nhìn vào một callback, dùng các bước sau:

1. **Xác định SAM:** callback đang cần bao nhiêu đối số và trả kiểu gì? Ví dụ `Function<String, Integer>`, `Predicate<Person>` hay `Supplier<List<String>>`.
2. **Xem thân callback:** nếu chỉ gọi đúng một phương thức/constructor đã có với đối số khớp, xem xét `::`.
3. **Chọn đúng dạng:** phương thức tĩnh, bound instance, unbound instance, hay constructor.
4. **Kiểm tra thứ tự đối số:** với `ClassName::instanceMethod`, receiver được lấy từ **đối số đầu tiên** của SAM.
5. **Kiểm tra overload và generic:** compiler có target type đủ rõ để chọn phương thức không?
6. **Kiểm tra ngoại lệ và side effect:** thay thế có làm thay đổi thời điểm đọc receiver, tạo object, ghi log, ném lỗi hoặc trạng thái dùng chung?
7. **Ưu tiên khả năng đọc:** nếu lambda ngắn gọn hơn trong việc diễn tả nghiệp vụ, giữ lambda; `::` không phải mục tiêu tự thân.

Bảng so sánh:

| Lambda | Method reference có thể phù hợp | Nhận xét |
| --- | --- | --- |
| `s -> Integer.parseInt(s)` | `Integer::parseInt` | Tĩnh |
| `s -> s.trim()` | `String::trim` | Unbound instance |
| `s -> prefix.concat(s)` | `prefix::concat` | Bound instance; chú ý receiver |
| `() -> new ArrayList<String>()` | `ArrayList::new` | Constructor không đối số |
| `s -> new Person(s)` | `Person::new` | Constructor một đối số |
| `size -> new String[size]` | `String[]::new` | Constructor mảng |
| `s -> !s.isEmpty()` | Không có dạng `::` trực tiếp tương đương | Có phép phủ định |
| `s -> s.startsWith("ERR")` | Không có reference một đối số trực tiếp | Cần cố định tham số khác receiver |
| `s -> safeParseOrDefault(s)` | `MyClass::safeParseOrDefault` nếu đã trích thành phương thức | Chỉ khi hợp đồng tương đương |

## 16. Những hiểu nhầm phổ biến

1. **“`ClassName::method` luôn là phương thức tĩnh.”** Sai. `String::trim` tham chiếu phương thức instance; receiver đến từ đối số SAM.
2. **“`receiver::method` và `ClassName::method` chỉ khác cách viết.”** Sai. Bound reference cố định receiver; unbound reference nhận receiver từ lời gọi.
3. **“Method reference gọi phương thức ngay lúc khai báo.”** Không đúng cho chính phương thức đích; nó cung cấp hành vi cho lần gọi sau. Nhưng **biểu thức receiver bound** được đánh giá ngay.
4. **“Method reference tự suy ra kiểu mà không cần ngữ cảnh.”** Sai. Nó thường cần target functional interface cụ thể; `var x = String::trim` không hợp lệ.
5. **“`Person::new` luôn gọi một constructor cố định duy nhất.”** Sai. Constructor phù hợp phụ thuộc chữ ký SAM và overload.
6. **“`String[]::new` giống `new String[0]`.”** Sai. Reference nhận kích thước từ SAM và chỉ tạo mảng khi được gọi.
7. **“`map(String::trim)` sửa các chuỗi gốc.”** Sai. `String` bất biến và `trim` trả chuỗi; `map` tạo giá trị đầu ra theo pipeline.
8. **“Mọi lambda đều có thể thay bằng `::`.”** Sai. Lambda có logic bổ sung, rẽ nhánh, bỏ/đổi đối số hoặc quản lý lỗi không có reference trực tiếp tương ứng.
9. **“Method reference là pure function.”** Sai. `System.out::println`, `list::add` và phương thức đọc thời gian/ngẫu nhiên có tác dụng phụ hoặc phụ thuộc trạng thái.
10. **“`Integer::parseInt` biến dữ liệu sai thành `Optional.empty()`.”** Sai. Nó có thể ném `NumberFormatException`.
11. **“Có thể bỏ qua mọi checked exception khi dùng `::`.”** Sai. Các giới hạn `throws` của SAM vẫn áp dụng.
12. **“Bound reference luôn snapshot trạng thái receiver.”** Sai. Nó giữ receiver, không tạo bản sao bất biến của object.
13. **“`String::substring` chỉ cần một tham số SAM.”** Sai. Với unbound instance reference và overload `substring(int)`, SAM nhận receiver `String` và chỉ số `int`.
14. **“Bộ xử lý Stream chạy ngay khi gọi `map`.”** Không nhất thiết. Trong Java Stream, các bước trung gian thông thường được đánh giá khi cần bởi terminal operation.
15. **“Viết `::` nhiều hơn luôn cải thiện hiệu năng.”** Không có bảo đảm tổng quát. Cần đo hiệu năng và ưu tiên ngữ nghĩa, khả năng đọc.

## 17. Bài tập thực hành

**Bài 1 — Nhận diện cú pháp.** Phân loại các biểu thức sau thành tham chiếu static, bound instance, unbound instance, constructor object hoặc constructor mảng:

```java
Integer::parseInt
String::trim
System.out::println
ArrayList::new
String[]::new
Math::max
```

Với mỗi biểu thức, nêu một functional interface phù hợp.

**Bài 2 — Đổi lambda sang method reference.** Viết lại các callback sau, nếu có thể giữ đúng ý nghĩa:

```java
Function<String, Integer> a = s -> Integer.parseInt(s);
Function<String, String> b = s -> s.toUpperCase();
String suffix = ".txt";
Function<String, String> c = s -> s.concat(suffix);
Supplier<List<String>> d = () -> new ArrayList<>();
Predicate<String> e = s -> !s.isEmpty();
```

Với câu `c`, giải thích vì sao `suffix::concat` **không** tương đương `s -> s.concat(suffix)`.

**Bài 3 — Bound hay unbound?** Cho:

```java
String prefix = "ID-";
Function<String, String> f = prefix::concat;
BiFunction<String, String, String> g = String::concat;
```

Tính `f.apply("7")` và `g.apply("X", "Y")`. Hai SAM nhận bao nhiêu đối số? Receiver nằm ở đâu?

**Bài 4 — Null và thời điểm ném lỗi.** Cho `String text = null;`. Dự đoán điều gì xảy ra khi tạo `text::toUpperCase` cho `Supplier<String>`, và khi tạo `() -> text.toUpperCase()` rồi chưa gọi `get()`.

**Bài 5 — Constructor.** Cho lớp `Person` có constructor không đối số, `Person(String)` và `Person(String,int)`. Viết một `Supplier<Person>`, một `Function<String,Person>` và một `BiFunction<String,Integer,Person>` đều dùng `Person::new`. Giải thích vì sao compiler chọn ba constructor khác nhau.

**Bài 6 — Mảng.** Viết một `IntFunction<Integer[]>` bằng constructor reference, rồi gọi để tạo mảng độ dài `5`. Phân biệt `Integer[]::new` với `ArrayList::new`.

**Bài 7 — Stream.** Với danh sách `["  an ", null, " BÌNH ", " "]`, viết pipeline loại `null`, trim, loại chuỗi rỗng, rồi uppercase bằng các method reference phù hợp. Bước nào bắt buộc dùng lambda đơn giản hoặc thao tác bổ sung để **phủ định** `isEmpty`?

**Bài 8 — Checked exception.** Tại sao `Function<Path, String> read = Files::readString` không hợp lệ khi `readString` khai báo `throws IOException`? Nêu hai hướng thiết kế để xử lý.

**Bài 9 — Tính thuần.** Phân loại `String::trim`, `Math::abs`, `System.out::println`, `list::add`, `random::nextInt` theo khả năng gây hiệu ứng hoặc phụ thuộc trạng thái. Giải thích tại sao cú pháp `::` không quyết định tính thuần.

**Bài 10 — Thiết kế API.** Một thư viện nhận `Function<Order, OrderView>` để tạo dữ liệu hiển thị. Khi nào nên dùng `OrderMapper::toView` (static), `mapper::toView` (bound) hay `Order::toView` (unbound)? Hãy mô tả yêu cầu chữ ký của từng phương án.

### Gợi ý đáp án

- **Bài 1:** `Integer::parseInt` static (`Function<String,Integer>`); `String::trim` unbound (`Function<String,String>`); `System.out::println` bound (`Consumer<String>`); `ArrayList::new` constructor (`Supplier<List<String>>`); `String[]::new` constructor mảng (`IntFunction<String[]>`); `Math::max` static (`IntBinaryOperator`).
- **Bài 2:** a) `Integer::parseInt`; b) `String::toUpperCase`; c) giữ lambda, vì `suffix::concat` cho `suffix.concat(s)` thay vì `s.concat(suffix)`; d) `ArrayList::new`; e) giữ lambda hoặc dùng `Predicate.not(String::isEmpty)` nếu ở Java 11+.
- **Bài 3:** `f.apply("7") = "ID-7"`; `g.apply("X","Y") = "XY"`. Bound nhận một đối số vì receiver đã cố định; unbound nhận hai, đối số đầu là receiver.
- **Bài 4:** `text::toUpperCase` ném `NullPointerException` khi tạo reference; lambda tạo được và chỉ ném khi gọi `get()`.
- **Bài 5:** `Supplier<Person> s = Person::new`; `Function<String,Person> f = Person::new`; `BiFunction<String,Integer,Person> b = Person::new`. Target SAM có lần lượt 0, 1, 2 đối số.
- **Bài 6:** `IntFunction<Integer[]> make = Integer[]::new; Integer[] a = make.apply(5);`. Một dạng tạo mảng có kích thước, dạng còn lại tạo list.
- **Bài 7:** `stream().filter(Objects::nonNull).map(String::trim).filter(s -> !s.isEmpty()).map(String::toUpperCase)`. Phủ định có thể diễn đạt bằng lambda hoặc combinator thích hợp.
- **Bài 8:** `Function.apply` không khai báo `IOException`. Có thể dùng lambda bắt lỗi, hoặc định nghĩa functional interface/kiểu kết quả mô tả lỗi được cho phép.
- **Bài 9:** `String::trim` và `Math::abs` thường là phép tính xác định trên đầu vào hợp lệ; `println` gây I/O, `add` sửa list, `nextInt` dùng trạng thái RNG. Method reference không thay đổi hiệu ứng của phương thức đích.
- **Bài 10:** Static nhận `Order` như tham số; bound dùng receiver `mapper` và phương thức `toView(Order)`; unbound dùng receiver `Order` lấy từ đối số SAM và phương thức không đối số `toView()`. Phải khớp target `Function<Order,OrderView>`.

## Kết luận

**Method reference là cách biểu đạt ngắn gọn việc truyền một phương thức hoặc constructor đã có vào vị trí cần functional interface.** Ba dạng tham chiếu phương thức cần phân biệt là **static** (`ClassName::staticMethod`), **bound instance** (`receiver::instanceMethod`) và **unbound instance** (`ClassName::instanceMethod`); ngoài ra, `ClassName::new` và `ElementType[]::new` mô tả hành vi tạo đối tượng/mảng. Sự khác biệt then chốt nằm ở **receiver đến từ đâu**, **đối số SAM được ánh xạ thế nào** và **kiểu đích giúp compiler chọn overload nào**.

Khi dùng trong lập trình hàm Java, `::` giúp đọc pipeline rõ hơn và tái sử dụng những phép biến đổi có tên. Tuy nhiên, method reference không tự đảm bảo hàm thuần, không xử lý ngoại lệ thay người gọi và có thể khác lambda về thời điểm đánh giá receiver. Hãy chọn giữa lambda và `::` dựa trên **ngữ nghĩa chính xác, kiểu dữ liệu, tác dụng phụ và khả năng đọc**, không chỉ vì cú pháp ngắn hơn.
