# compose, andThen và thứ tự hợp thành

Trong lập trình hàm, **hợp thành hàm (function composition)** là cách tạo một phép biến đổi lớn từ nhiều phép biến đổi nhỏ. Thay vì để một hàm vừa chuẩn hóa chuỗi, vừa phân tích số, vừa tính điểm và định dạng kết quả, ta có thể tách thành các hàm có trách nhiệm rõ ràng rồi nối chúng theo thứ tự đúng.

Trong Java, giao diện **java.util.function.Function<T, R>** cung cấp hai phương thức rất dễ nhầm: **compose** và **andThen**. Chúng đều tạo một Function mới nhưng **khác phía được áp dụng trước**. Hiểu chính xác thứ tự này giúp tránh lỗi nghiệp vụ, làm rõ chữ ký kiểu khi nối các hàm, kiểm soát tác dụng phụ và suy luận về các phép biến đổi bằng những quy luật đại số.

Bài thuộc chương **Giao diện hàm Java** của module **FUNCTIONAL_PROGRAMMING**. Ta học cơ chế hợp thành ở mức mô hình ngôn ngữ: hàm bậc cao, pure function, dữ liệu bất biến, cách hợp thành các bước và giới hạn khi callback có ngoại lệ hoặc tác dụng phụ. Các ví dụ dùng Java 8+ trừ khi có ghi chú khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu đúng hai công thức **f.compose(g) = f(g(x))** và **f.andThen(g) = g(f(x))**.
2. Theo dõi **kiểu đầu vào/đầu ra** của từng bước và nhận diện tổ hợp không biên dịch.
3. Tạo pipeline từ các Function nhỏ, dùng method reference và Function.identity khi hợp lý.
4. Giải thích **phần tử đơn vị** và **tính kết hợp** của hợp thành hàm thuần túy.
5. Phân biệt **Function.andThen** với **BiFunction.andThen**, **Consumer.andThen**, **Predicate.and/or** và **Comparator.thenComparing**.
6. Hiểu lúc nào hàm hợp thành **được tạo**, lúc nào hàm bên trong **được chạy**, và ngoại lệ/tác dụng phụ ảnh hưởng ra sao.
7. Chọn thứ tự biến đổi trong bài toán thực tế, kiểm thử thứ tự và nhận biết khi composition không phù hợp.

## 1. Vì sao thứ tự hợp thành quan trọng?

Giả sử hệ thống nhận mã sản phẩm từ biểu mẫu. Mã cần được **bỏ khoảng trắng đầu/cuối**, sau đó **viết hoa**:

~~~java
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> upper = String::toUpperCase;

String raw = "  ab-17  ";

System.out.println(trim.apply(raw));             // "ab-17"
System.out.println(upper.apply(trim.apply(raw))); // "AB-17"
~~~

Ta muốn biểu diễn việc **upper sau trim** bằng một Function có thể tái sử dụng:

~~~java
Function<String, String> normalize =
    trim.andThen(upper);

System.out.println(normalize.apply("  ab-17  ")); // "AB-17"
~~~

Đổi thứ tự có thể làm chương trình khác đi, dù có những đầu vào mà kết quả trùng nhau. Ví dụ, xét hai hàm:

~~~java
Function<String, String> prefix = s -> "ID:" + s;
Function<String, String> upperCase = String::toUpperCase;

String a = prefix.andThen(upperCase).apply("abc"); // "ID:ABC"
String b = upperCase.andThen(prefix).apply("abc"); // "ID:ABC"
~~~

Ở ví dụ này, kết quả tình cờ giống nhau vì **prefix** đã viết hoa sẵn. Nhưng đổi tiền tố thành chữ thường:

~~~java
Function<String, String> lowerPrefix = s -> "id:" + s;

System.out.println(
    lowerPrefix.andThen(upperCase).apply("abc")
); // "ID:ABC"

System.out.println(
    upperCase.andThen(lowerPrefix).apply("abc")
); // "id:ABC"
~~~

Hai phép hợp thành không tương đương nói chung. Điều đó có nghĩa **hợp thành có tính kết hợp nhưng không có tính giao hoán**: được thay cách nhóm trong một số điều kiện, nhưng không được tùy tiện đổi vị trí các bước.

## 2. Chữ ký và ký hiệu của Function

Function<T,R> có phương thức trừu tượng:

~~~java
R apply(T value);
~~~

Nó mô tả một phép biến đổi từ **T** thành **R**. Các phương thức compose và andThen là **default methods** của giao diện này; chúng **trả về Function mới**, không phải tự chạy trên một giá trị.

### 2.1. andThen: đi từ trái sang phải

~~~text
f : A -> B
g : B -> C

f.andThen(g) : A -> C

f.andThen(g).apply(x) = g(f(x))

Đọc: "chạy f trước, sau đó chạy g".
~~~

~~~java
import java.util.function.Function;

Function<Integer, Integer> addThree = n -> n + 3;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<Integer, Integer> pipeline =
    addThree.andThen(doubleValue);

System.out.println(pipeline.apply(5)); // (5 + 3) * 2 = 16
~~~

**addThree** được chạy trước vì nó nằm bên trái andThen; kết quả 8 mới được đưa vào doubleValue.

### 2.2. compose: thực hiện đối số trước

~~~text
f : B -> C
g : A -> B

f.compose(g) : A -> C

f.compose(g).apply(x) = f(g(x))

Đọc: "chạy g trước, sau đó chạy f".
~~~

~~~java
Function<Integer, Integer> addThree = n -> n + 3;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<Integer, Integer> pipeline =
    addThree.compose(doubleValue);

System.out.println(pipeline.apply(5)); // (5 * 2) + 3 = 13
~~~

**doubleValue** là đối số của compose nên chạy trước addThree. Nhầm ý nghĩa này rất dễ gây lỗi số học hoặc thay đổi quy tắc xử lý dữ liệu.

### 2.3. Hai cách diễn đạt cùng một thứ tự

~~~text
f.compose(g) = g.andThen(f)

f.andThen(g) = g.compose(f)
~~~

Ví dụ:

~~~java
Function<Integer, Integer> addThree = n -> n + 3;
Function<Integer, Integer> doubleValue = n -> n * 2;

Function<Integer, Integer> first =
    addThree.compose(doubleValue);

Function<Integer, Integer> second =
    doubleValue.andThen(addThree);

System.out.println(first.apply(5));  // 13
System.out.println(second.apply(5)); // 13
~~~

Ở đây ta xét **hành vi khi gọi apply**; không khẳng định first và second là cùng một đối tượng Java.

### 2.4. Bảng tránh nhầm

| Cú pháp | Bước đầu tiên | Bước thứ hai | Công thức trên x |
| --- | --- | --- | --- |
| f.andThen(g) | f | g | g(f(x)) |
| f.compose(g) | g | f | f(g(x)) |
| g.andThen(f) | g | f | f(g(x)) |
| g.compose(f) | f | g | g(f(x)) |

**Mẹo nhớ:** andThen đọc xuôi như một quy trình; compose đọc ngược từ hàm ở bên trong dấu ngoặc toán học. Dù vậy, khi có nghi ngờ, luôn thay bằng công thức **f(g(x))** hoặc **g(f(x))**.

## 3. Đọc đúng kiểu khi hợp thành

Thứ tự biến đổi không chỉ là câu chuyện kết quả. Với Java generics, **đầu ra của bước trước phải tương thích đầu vào của bước sau**.

### 3.1. Ví dụ pipeline đổi kiểu

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;
Function<Integer, Double> half =
    number -> number / 2.0;
Function<Double, String> describe =
    value -> "Nửa độ dài: " + value;

Function<String, String> report =
    length.andThen(half).andThen(describe);

System.out.println(report.apply("abcdef"));
// "Nửa độ dài: 3.0"
~~~

Theo dõi kiểu:

~~~text
String
  | length
  v
Integer
  | half
  v
Double
  | describe
  v
String
~~~

Hàm report nhận String và trả String. Mỗi Function giữ trách nhiệm một bước. Không cần tạo một lớp Pipeline riêng chỉ để có phép hợp thành này.

### 3.2. Cùng pipeline bằng compose

~~~java
Function<String, String> report =
    describe.compose(half).compose(length);
~~~

Nếu chỉ nhìn từ trái sang phải, ta dễ tưởng describe được chạy trước. Nhưng công thức là:

~~~text
describe.compose(half).compose(length)
  = x -> describe(half(length(x)))

Thứ tự thực thi: length -> half -> describe
~~~

Khi các bước là một quy trình nghiệp vụ có thứ tự tự nhiên, **andThen thường dễ đọc hơn** vì tên hàm xuất hiện theo thứ tự chạy. Compose hữu ích khi muốn nói “đầu tiên tiền xử lý đầu vào cho hàm f” hoặc khi tư duy theo ký hiệu hợp thành toán học.

### 3.3. Một tổ hợp không hợp lệ về kiểu

~~~java
Function<String, Integer> length = String::length;
Function<Double, String> describe =
    d -> "Giá trị: " + d;

// KHÔNG BIÊN DỊCH: describe cần Double,
// nhưng length trả Integer.
// Function<String, String> bad = length.andThen(describe);
~~~

Kiểu Integer không tự chuyển thành Double chỉ vì cả hai là lớp bọc số; generic của Function không tương đương phép toán số học primitive. Có thể thêm bước chuyển đổi rõ ràng:

~~~java
Function<Integer, Double> toDouble =
    Integer::doubleValue;

Function<String, String> good =
    length.andThen(toDouble).andThen(describe);

System.out.println(good.apply("Java")); // "Giá trị: 4.0"
~~~

### 3.4. Chữ ký tổng quát của hai phương thức

Với Function<T,R>:

~~~java
<V> Function<V, R> compose(
    Function<? super V, ? extends T> before);

<V> Function<T, V> andThen(
    Function<? super R, ? extends V> after);
~~~

Đây là hai chữ ký khái niệm tương ứng với các default method trong java.util.function.Function. **compose** cần một hàm tạo dữ liệu tương thích với T để **đưa vào Function hiện tại**. **andThen** cần một hàm chấp nhận kết quả R để **xử lý tiếp**.

Các wildcard **? super** và **? extends** giúp phối hợp các kiểu có quan hệ kế thừa theo hướng an toàn. Tuy nhiên, để đọc và debug, trước hết nên viết bảng các bước **A -> B -> C**; đừng cố suy luận từ wildcard một cách máy móc.

### 3.5. Một ví dụ với kiểu cha/con

~~~java
import java.util.function.Function;

Function<Number, String> numberLabel =
    n -> "Số " + n;

Function<Integer, Integer> square =
    n -> n * n;

Function<Integer, String> labelSquare =
    square.andThen(numberLabel);

System.out.println(labelSquare.apply(5)); // "Số 25"
~~~

Function<Number,String> chấp nhận Number, nên có thể dùng nó để xử lý kết quả Integer của square. **Bản thân Function<Number,String> không phải Function<Integer,String>** theo quan hệ gán generic thông thường; chính chữ ký linh hoạt của andThen cho phép phối hợp phù hợp.

## 4. Điều gì xảy ra khi gọi hàm hợp thành?

### 4.1. Xây dựng Function chưa thực thi các bước

~~~java
import java.util.function.Function;

Function<Integer, Integer> stepA = n -> {
    System.out.println("A");
    return n + 1;
};

Function<Integer, Integer> stepB = n -> {
    System.out.println("B");
    return n * 2;
};

Function<Integer, Integer> process =
    stepA.andThen(stepB);

// Đến đây chưa có dòng A hoặc B nào được in.

int result = process.apply(3);
// In:
// A
// B
// Kết quả result = 8
~~~

Đối với Function thông thường, andThen và compose **tạo một Function mới**. Các bước xử lý dữ liệu chỉ chạy khi gọi **apply** trên Function hợp thành. Đây là sự trì hoãn **lời gọi callback** do tạo hàm, không đồng nghĩa với async, tạo thread hoặc tự ghi nhớ kết quả (*memoization*).

### 4.2. andThen gọi từng bước theo kết quả trước

~~~text
process = stepA.andThen(stepB)

process.apply(3)
     |
     v
stepA.apply(3) -> 4
     |
     v
stepB.apply(4) -> 8
     |
     v
Trả 8
~~~

Không có cơ chế tự chạy song song: **stepB nhận kết quả của stepA**, nên phải chờ stepA trả về. Nếu apply được gọi lần thứ hai, các bước thông thường sẽ lại chạy lần thứ hai.

### 4.3. compose đổi thứ tự callback

~~~java
Function<Integer, Integer> reverse =
    stepA.compose(stepB);

int result = reverse.apply(3);
// In:
// B
// A
// Kết quả result = 7
~~~

Ở lần này stepB chạy trước: 3 * 2 = 6, sau đó stepA cộng 1 thành 7. Bài kiểm tra với callback có log giúp **quan sát thứ tự**, nhưng production thường nên tránh dùng tác dụng phụ làm một phần không cần thiết của pipeline biến đổi dữ liệu.

## 5. Identity và luật hợp thành

### 5.1. Hàm đồng nhất

**Function.identity()** trả về Function<T,T> giữ nguyên giá trị:

~~~java
import java.util.function.Function;

Function<String, String> identity =
    Function.identity();

System.out.println(identity.apply("FP")); // "FP"
~~~

Với hàm f: A -> B, hợp thành với identity ở phía có kiểu phù hợp giữ nguyên hành vi về giá trị:

~~~text
id : A -> A
f  : A -> B

id.andThen(f) = f
f.compose(id) = f
~~~

Cũng có thể đặt identity ở phía đầu ra:

~~~text
f.andThen(idB) = f
idB.compose(f) = f
~~~

Trong ký hiệu trên **idB** là hàm đồng nhất B -> B. Các đẳng thức được hiểu về **kết quả khi áp dụng**, không đòi cùng tham chiếu đối tượng Function.

~~~java
Function<Integer, Integer> addOne = n -> n + 1;

Function<Integer, Integer> left =
    Function.<Integer>identity().andThen(addOne);

Function<Integer, Integer> right =
    addOne.andThen(Function.identity());

System.out.println(left.apply(5));  // 6
System.out.println(right.apply(5)); // 6
~~~

### 5.2. Tính kết hợp (associativity)

Với f: A -> B, g: B -> C và h: C -> D:

~~~text
(f.andThen(g)).andThen(h)
    =
f.andThen(g.andThen(h))

Đều thực hiện: f -> g -> h
Đều có dạng: A -> D
~~~

Ví dụ:

~~~java
Function<Integer, Integer> plusTwo = n -> n + 2;
Function<Integer, Integer> timesThree = n -> n * 3;
Function<Integer, String> label = n -> "Kết quả: " + n;

Function<Integer, String> firstGrouping =
    plusTwo.andThen(timesThree).andThen(label);

Function<Integer, String> secondGrouping =
    plusTwo.andThen(timesThree.andThen(label));

System.out.println(firstGrouping.apply(4));  // "Kết quả: 18"
System.out.println(secondGrouping.apply(4)); // "Kết quả: 18"
~~~

Luật này cho phép **đổi cách đặt dấu ngoặc nhóm** khi các hàm được hợp thành nhất quán, không phải đảo thứ tự các bước:

~~~text
f -> g -> h  (đúng theo luật kết hợp)
f -> h -> g  (không suy ra từ luật kết hợp)
~~~

Trong mô hình toán học của **các hàm toàn phần và thuần túy**, identity là phần tử đơn vị, phép hợp thành có tính kết hợp. Các đặc tính này giúp suy luận và refactor những pipeline không phụ thuộc trạng thái bên ngoài.

### 5.3. Hợp thành thường không giao hoán

~~~java
Function<Integer, Integer> plusOne = n -> n + 1;
Function<Integer, Integer> doubleIt = n -> n * 2;

System.out.println(
    plusOne.andThen(doubleIt).apply(3)
); // 8

System.out.println(
    doubleIt.andThen(plusOne).apply(3)
); // 7
~~~

**Tính kết hợp** là đổi cách nhóm *mà vẫn giữ thứ tự*. **Tính giao hoán** là đổi thứ tự; phần lớn phép hợp thành không có tính chất này. Trong kiểm thử, nên chọn các hàm có tính **nhạy với thứ tự**, như cộng 1 và nhân 2, thay vì hai phép tình cờ cho cùng kết quả.

## 6. Xây dựng pipeline nghiệp vụ bằng Function

### 6.1. Quy trình chuẩn hóa và tạo nhãn

Giả sử ta muốn chuyển tên sản phẩm thô thành nhãn được hiển thị:

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim =
    String::trim;

Function<String, String> upper =
    text -> text.toUpperCase(Locale.ROOT);

Function<String, Integer> countChars =
    String::length;

Function<Integer, String> describe =
    length -> "Độ dài mã: " + length;

Function<String, String> summary =
    trim.andThen(upper)
        .andThen(countChars)
        .andThen(describe);

System.out.println(summary.apply("  ab-123  "));
// "Độ dài mã: 6"
~~~

Các hàm đều dựa trên đầu vào và không sửa biến bên ngoài. Khi **đặt ngữ nghĩa chuẩn hóa vào những phép biến đổi nhỏ**, ta có thể kiểm thử từng bước hoặc thay một chính sách cụ thể.

Vì đây là mã định danh, việc dùng **Locale.ROOT** giúp tránh một số khác biệt về biến đổi chữ hoa theo locale mặc định của máy. Tuy nhiên, quy tắc chuẩn hóa chính xác còn tùy yêu cầu nghiệp vụ: không phải hệ thống nào cũng nên viết hoa, bỏ mọi khoảng trắng hoặc dùng độ dài chuỗi Java như độ dài ký tự hiển thị.

### 6.2. Chuẩn hóa trước khi kiểm tra điều kiện

Ví dụ một hàm kiểm tra độ dài sau khi bỏ khoảng trắng:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, String> trim = String::trim;
Predicate<String> atLeastThree =
    text -> text.length() >= 3;

Function<String, Boolean> isValidNormalized =
    trim.andThen(atLeastThree::test);

System.out.println(isValidNormalized.apply("  AB  ")); // false
System.out.println(isValidNormalized.apply("  ABC ")); // true
~~~

Hàm tạo thành có dạng **String -> Boolean**. Predicate là kiểu chuyên biệt cho boolean, còn Function.andThen yêu cầu đối số là Function phù hợp. Method reference **atLeastThree::test** có thể thích nghi thành Function<String,Boolean> (kết quả boolean được boxing).

Một lựa chọn khác là giữ kiểu Predicate ở cấp API:

~~~java
Predicate<String> validCode =
    text -> atLeastThree.test(trim.apply(text));
~~~

Phép hợp thành không bắt buộc phải dùng đúng phương thức compose/andThen để được coi là function composition: biểu thức **g(f(x))** cũng biểu diễn điều đó.

### 6.3. Chọn đúng ranh giới lỗi

Giả sử chuyển chuỗi số thành số nguyên:

~~~java
Function<String, String> trim = String::trim;
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> addTax =
    amount -> amount + 10;

Function<String, Integer> calculate =
    trim.andThen(parse).andThen(addTax);

System.out.println(calculate.apply(" 20 ")); // 30
~~~

Đây là một pipeline **có thể ném NumberFormatException** khi chuỗi không phải số nguyên hợp lệ và có thể gặp vấn đề overflow khi cộng số lớn. Function.andThen không tự biến ngoại lệ thành giá trị Result hoặc Optional.

Nếu bài toán cần báo lỗi được kiểm soát, hãy thiết kế bước parse trả **kiểu kết quả có ngữ cảnh** và dùng phép kết hợp thích hợp như flatMap để tránh kiểu lồng. Khi đó, chỉ nối bằng Function.andThen thông thường chưa đủ để mô hình hóa toàn bộ chính sách lỗi.

## 7. Quan hệ giữa compose/andThen và Stream.map

Stream.map nhận một Function để biến đổi từng phần tử. Hai cách sau có thể cho **cùng giá trị** với các hàm thuần túy:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

List<String> input = Arrays.asList(" A ", "Java", " FP  ");

List<Integer> twoMaps = input.stream()
    .map(trim)
    .map(length)
    .collect(Collectors.toList());

List<Integer> oneMap = input.stream()
    .map(trim.andThen(length))
    .collect(Collectors.toList());

System.out.println(twoMaps); // [1, 4, 2]
System.out.println(oneMap);  // [1, 4, 2]
~~~

Một cách viết phân tách các giai đoạn **ở cấp Stream**, cách kia hợp thành hàm rồi đưa vào một phép map. Với những phép biến đổi thuần túy, cả hai diễn đạt **length(trim(x))** cho mỗi phần tử.

Tuy nhiên, không nên khẳng định hai chương trình luôn có **cùng thứ tự tác dụng phụ, cùng lịch gọi hoặc cùng đặc tính hiệu năng**. Stream có thể tối ưu pipeline, chạy song song theo yêu cầu và có các quy tắc xử lý riêng. Khi callback có side effects, suy luận chỉ dựa trên giá trị trả về là chưa đủ.

### 7.1. Lambda có thể được dùng lại ngoài Stream

~~~java
Function<String, Integer> normalizedLength =
    trim.andThen(length);

int a = normalizedLength.apply("  XYZ  "); // 3
List<Integer> b = input.stream()
    .map(normalizedLength)
    .collect(Collectors.toList());
~~~

Hàm hợp thành độc lập với container đang dùng; có thể áp dụng cho một giá trị, đưa vào Stream.map hoặc truyền tới một API nhận Function tương ứng.

### 7.2. Stream trung gian có tính lười; Function không tự quản lý lịch chạy

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

Function<String, String> debugTrim = text -> {
    System.out.println("Trim: " + text);
    return text.trim();
};

Function<String, Integer> pipeline =
    debugTrim.andThen(String::length);

// Chưa in log: chỉ vừa tạo Function.
Stream<Integer> stream = Arrays.asList(" A ", " B ").stream()
    .map(pipeline);

// Với thao tác kết thúc như collect, callback mới cần được thực thi
// để tạo các phần tử đầu ra.
List<Integer> lengths = stream.collect(Collectors.toList());
~~~

Trong Java Stream, thao tác trung gian như map thường lazy; việc chỉ xây dựng pipeline không tự duyệt dữ liệu. Nhưng điều đó thuộc **ngữ nghĩa Stream**, không phải một tính chất chung được Function.compose hoặc Function.andThen đảm bảo cho mọi API.

## 8. Không phải functional interface nào cũng có compose

Cú pháp giống nhau không có nghĩa mọi interface kết hợp theo cùng một quy luật. Hãy xét chữ ký và ý nghĩa thực tế của từng loại.

### 8.1. BiFunction có andThen, không có compose

BiFunction<T,U,R> nhận **hai đối số** rồi trả R. Phương thức **andThen** của nó dùng Function<? super R,? extends V> để biến đổi kết quả:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> sum =
    (a, b) -> a + b;

Function<Integer, String> label =
    total -> "Tổng: " + total;

BiFunction<Integer, Integer, String> labeledSum =
    sum.andThen(label);

System.out.println(labeledSum.apply(3, 4)); // "Tổng: 7"
~~~

Không có **BiFunction.compose** trong API chuẩn. Muốn tiền xử lý riêng từng đầu vào của BiFunction, có thể dùng lambda hoặc một helper có kiểu rõ ràng:

~~~java
Function<String, Integer> parse = Integer::parseInt;
BiFunction<Integer, Integer, Integer> sum =
    (a, b) -> a + b;

BiFunction<String, String, Integer> parseAndSum =
    (left, right) -> sum.apply(
        parse.apply(left),
        parse.apply(right)
    );

System.out.println(parseAndSum.apply("4", "5")); // 9
~~~

**Lưu ý thứ tự đánh giá Java:** trong biểu thức gọi sum.apply ở đây, đối số **parse.apply(left)** được đánh giá trước **parse.apply(right)** theo quy tắc trái sang phải. Nếu parse(left) ném ngoại lệ, parse(right) không được gọi. Với các hàm thuần túy điều đó ít quan trọng, nhưng khi có side effect cần phân tích kỹ.

### 8.2. Consumer.andThen: hợp thành hai hành động void

Consumer<T> nhận T và không trả giá trị. Nó có andThen, nhưng ý nghĩa là **thực hiện hai hành động theo thứ tự trên cùng một đầu vào**, không lấy kết quả của Consumer thứ nhất truyền vào Consumer thứ hai.

~~~java
import java.util.function.Consumer;

Consumer<String> first =
    text -> System.out.println("A: " + text);
Consumer<String> second =
    text -> System.out.println("B: " + text);

Consumer<String> both = first.andThen(second);
both.accept("hi");

// A: hi
// B: hi
~~~

Đây là kiểu **T -> void** kết hợp tuần tự tác dụng phụ. Nó khác Function.andThen, nơi hàm thứ hai nhận **kết quả đã biến đổi** của hàm thứ nhất.

Nếu first ném ngoại lệ, Consumer thứ hai **không được thực thi**. AndThen không tự bắt lỗi hoặc tạo giao dịch nguyên tử.

### 8.3. Predicate.and/or/negate: kết hợp điều kiện và short-circuit

Predicate<T> là T -> boolean. Nó có **and**, **or**, **negate**, không phải Function.compose theo nghĩa chung.

~~~java
import java.util.function.Predicate;

Predicate<String> nonBlank = s -> !s.trim().isEmpty();
Predicate<String> shortCode = s -> s.length() <= 8;

Predicate<String> valid =
    nonBlank.and(shortCode);

System.out.println(valid.test("SKU-01")); // true
System.out.println(valid.test("   "));    // false
~~~

Predicate.and kiểm tra predicate thứ nhất trước, chỉ kiểm tra predicate thứ hai khi bước đầu là true. Predicate.or bỏ qua bước hai khi bước đầu true. Đây là **short-circuit**, có ý nghĩa khi bước hai tốn chi phí hoặc chỉ an toàn sau bước đầu.

~~~java
Predicate<String> notNull = s -> s != null;
Predicate<String> nonEmpty = s -> !s.isEmpty();

Predicate<String> safe = notNull.and(nonEmpty);
System.out.println(safe.test(null)); // false, không gọi nonEmpty
~~~

Predicate là một chức năng chuyên biệt cho logic boolean; dùng and/or phù hợp ý định hơn việc ép mọi điều kiện thành Function<T,Boolean> rồi tự ghép bằng andThen.

### 8.4. Comparator.thenComparing: chỉ xét bước sau khi hòa

Comparator<T> có phương thức **thenComparing**, nhưng đây là hợp thành thứ tự so sánh, không phải hợp thành biến đổi A -> B -> C.

~~~java
import java.util.Comparator;

record Product(String category, int price) {}

Comparator<Product> byCategory =
    Comparator.comparing(Product::category);

Comparator<Product> byCategoryThenPrice =
    byCategory.thenComparingInt(Product::price);
~~~

Ví dụ dùng **record**, một cú pháp đã trở thành tính năng chính thức từ **Java 16**. Nếu dự án dùng Java 8 đến Java 15, có thể thay record bằng class bất biến với hai trường và các getter tương ứng; cách kết hợp Comparator vẫn giống nhau.

Khi hai sản phẩm có category khác nhau, comparator chỉ xét category. Khi category bằng nhau, nó so tiếp price. Ngữ nghĩa này khác với Function.andThen và Consumer.andThen; cùng hậu tố **then** không có nghĩa API giống nhau.

**Ghi nhớ:** luôn đọc **chữ ký SAM**, **kiểu trả về** và **điều kiện gọi bước sau** của functional interface đang sử dụng.

## 9. Ngoại lệ, null và hành vi dừng giữa pipeline

### 9.1. Ngoại lệ bước trước ngăn bước sau chạy

~~~java
import java.util.function.Function;

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, String> label =
    n -> "Giá trị: " + n;

Function<String, String> pipeline =
    parse.andThen(label);

System.out.println(pipeline.apply("12")); // "Giá trị: 12"

// Khi gọi với "not-a-number", parse ném
// NumberFormatException; label không được gọi.
// pipeline.apply("not-a-number");
~~~

Function.andThen không tự **catch** ngoại lệ. Nếu bước thứ nhất ném ngoại lệ, bước thứ hai không thể nhận kết quả và sẽ không chạy. Cũng vậy, với f.compose(g), nếu g ném ngoại lệ thì f bị bỏ qua.

### 9.2. Kiểu trả về không tự kiểm tra null

~~~java
Function<String, String> maybeNull =
    text -> text.isBlank() ? null : text;

Function<String, Integer> countChars =
    String::length;

Function<String, Integer> unsafe =
    maybeNull.andThen(countChars);

// unsafe.apply(" ") ném NullPointerException
// vì countChars nhận null.
~~~

**Lưu ý phiên bản:** String.isBlank() có từ Java 11; với Java 8 có thể dùng text.trim().isEmpty() cho ví dụ đơn giản tương ứng, dù quy tắc xét khoảng trắng Unicode không hoàn toàn giống nhau.

Hợp thành Function không tự thêm bảo đảm **non-null**. Nếu một bước có thể trả null, hãy nêu rõ điều ấy trong hợp đồng hoặc dùng **Optional**, **Result** hay kiểu domain phù hợp để xử lý trạng thái vắng mặt/lỗi theo cách có chủ đích.

### 9.3. Hàm đối số null thường bị từ chối khi tạo composition

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;

// KHÔNG HỢP LỆ TẠI RUNTIME:
// Function<String, Integer> invalid =
//     length.andThen(null);

// Tương tự:
// length.compose(null);
~~~

Theo hợp đồng Function chuẩn, nếu **before** hoặc **after** là null thì **NullPointerException** được ném khi gọi phương thức compose/andThen để tạo Function, thay vì chờ đến khi apply. Việc truyền một Function hợp lệ **không có nghĩa** Function ấy luôn trả giá trị khác null.

### 9.4. Xử lý lỗi như dữ liệu khi nghiệp vụ cần

Ví dụ, thay vì để phép parse ném ngoại lệ ra ngoài, ta có thể chuyển thành một Optional rồi nối tiếp theo quy tắc Optional:

~~~java
import java.util.Optional;
import java.util.function.Function;

static Optional<Integer> parseIntOptional(String raw) {
    try {
        return Optional.of(Integer.parseInt(raw));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}

Function<String, String> trim = String::trim;
Function<Integer, String> label =
    n -> "Số " + n;

Function<String, Optional<String>> safeLabel =
    trim.andThen(CompositionExample::parseIntOptional)
        .andThen(option -> option.map(label));
~~~

Đoạn này giả định **parseIntOptional** là phương thức static nằm trong class **CompositionExample**. Nó minh họa việc dùng một bước Function để tạo Optional và một bước tiếp theo để map trong Optional. Nếu bài toán cần **giữ lý do thất bại**, Optional.empty không đủ thông tin; nên dùng một kiểu kết quả có nhánh lỗi, chẳng hạn Result do ứng dụng định nghĩa.

Không nên bắt mọi RuntimeException rồi biến thành Optional.empty vì điều đó có thể che lỗi lập trình. Việc bắt riêng NumberFormatException ở đây là một **chính sách chuyển đổi lỗi phân tích dữ liệu**, không phải đặc tính sẵn có của compose/andThen.

## 10. Hợp thành và tác dụng phụ: điều gì được bảo toàn?

Các luật hợp thành đẹp nhất khi f, g, h là **pure functions**: cùng đầu vào cho cùng đầu ra, không sửa trạng thái bên ngoài và không phụ thuộc thời điểm hay I/O. Khi callback ghi log, gửi HTTP hoặc sửa dữ liệu, thứ tự thực thi có thể trở thành một phần hợp đồng.

### 10.1. Quan sát tác dụng phụ theo thứ tự

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

List<String> trace = new ArrayList<>();

Function<Integer, Integer> addOne = n -> {
    trace.add("addOne(" + n + ")");
    return n + 1;
};

Function<Integer, Integer> doubleIt = n -> {
    trace.add("doubleIt(" + n + ")");
    return n * 2;
};

int result = addOne.andThen(doubleIt).apply(3);
// result = 8
// trace = ["addOne(3)", "doubleIt(4)"]

trace.clear();

int reverse = addOne.compose(doubleIt).apply(3);
// reverse = 7
// trace = ["doubleIt(3)", "addOne(6)"]
~~~

Việc đổi giữa **andThen** và **compose** mà không đồng thời đổi vị trí các hàm sẽ đảo **thứ tự gọi** và có thể đảo cả hành vi quan sát được. Thứ tự này đặc biệt quan trọng khi bước sau phụ thuộc một thay đổi của bước trước.

### 10.2. Nhóm lại khác với đảo thứ tự

~~~text
Hợp lệ theo tính kết hợp:
(f.andThen(g)).andThen(h)
    ~
f.andThen(g.andThen(h))

Không có quy luật tổng quát:
f.andThen(g)
    ~
g.andThen(f)
~~~

Với Function thông thường, hai cách nhóm đầu tiên vẫn thực hiện **f, g, h** theo cùng thứ tự khi apply. Tuy nhiên, khi suy luận rộng hơn về tối ưu pipeline, ta cần xét **ngoại lệ, việc chuẩn bị Function, callback stateful, đồng thời, dữ liệu mutable và quan hệ tương đương**. Đẳng thức về giá trị không đủ để kết luận hai chương trình với hiệu ứng là tương đương trong mọi môi trường.

### 10.3. Biến được capture có thể làm hàm phụ thuộc trạng thái

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger counter = new AtomicInteger(0);

Function<Integer, Integer> withCounter =
    n -> n + counter.incrementAndGet();

System.out.println(withCounter.apply(10)); // 11
System.out.println(withCounter.apply(10)); // 12
~~~

Hai lời gọi có cùng đối số 10 nhưng kết quả khác nhau. Dù Function là một đối tượng có kiểu chính xác và lambda được viết ngắn gọn, hàm này **không thuần túy**. AtomicInteger giúp thao tác đếm có tính nguyên tử riêng, nhưng không biến việc đọc/ghi trạng thái thành một phép tính thuần.

### 10.4. Hợp thành không biến hành động thành giao dịch

~~~java
Function<Order, Order> save = order -> {
    repository.save(order); // Có tác dụng phụ.
    return order;
};

Function<Order, Order> notify = order -> {
    mailer.send(order); // Có tác dụng phụ.
    return order;
};

Function<Order, Order> process =
    save.andThen(notify);
~~~

Đoạn này chỉ là **phác thảo** với Order, repository và mailer do ứng dụng định nghĩa. Nếu save thành công nhưng notify thất bại, những gì đã lưu có thể vẫn còn. Function.andThen **không tự đảm bảo rollback, retry, idempotency hoặc transaction**. Nên tách phần quyết định thuần túy và phần điều phối tác dụng phụ khi quy trình có nhiều I/O quan trọng.

## 11. Kiểm thử thứ tự và các quy luật

### 11.1. Chọn dữ liệu phân biệt được thứ tự

~~~java
import java.util.function.Function;

Function<Integer, Integer> addTwo = n -> n + 2;
Function<Integer, Integer> triple = n -> n * 3;

int a = addTwo.andThen(triple).apply(4); // 18
int b = addTwo.compose(triple).apply(4); // 14

if (a != 18 || b != 14) {
    throw new AssertionError("Sai thứ tự hợp thành");
}
~~~

Khi hai Function đều chỉ viết hoa, hoặc một Function trả hằng số khiến kết quả giống nhau trong nhiều tình huống, bài kiểm thử dễ bỏ sót lỗi đảo thứ tự. **Cộng rồi nhân** là ví dụ tốt vì không giao hoán và dễ tính bằng tay.

### 11.2. Kiểm tra hai cách viết cùng một thứ tự

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n + 2;
Function<Integer, String> g = n -> "Số " + n;

for (int input : new int[] {-2, 0, 5, 10}) {
    String first = f.andThen(g).apply(input);
    String second = g.compose(f).apply(input);

    if (!first.equals(second)) {
        throw new AssertionError("Không tương đương tại " + input);
    }
}
~~~

Đây là ví dụ về kiểm tra một **đẳng thức hợp thành** trên nhiều giá trị mẫu. Nó không phải chứng minh mọi luật cho tất cả Function có thể có; việc suy luận từ định nghĩa hai phương thức vẫn quan trọng.

### 11.3. Kiểm tra identity

~~~java
Function<Integer, Integer> square = n -> n * n;
Function<Integer, Integer> identity =
    Function.identity();

for (int x : new int[] {-3, -1, 0, 2, 5}) {
    int expected = square.apply(x);
    int beforeIdentity = identity.andThen(square).apply(x);
    int afterIdentity = square.andThen(identity).apply(x);

    if (expected != beforeIdentity ||
        expected != afterIdentity) {
        throw new AssertionError("Luật identity bị vi phạm");
    }
}
~~~

### 11.4. Kiểm tra tính kết hợp

~~~java
Function<Integer, Integer> addOne = n -> n + 1;
Function<Integer, Integer> timesTwo = n -> n * 2;
Function<Integer, String> label = n -> "Giá trị " + n;

Function<Integer, String> left =
    addOne.andThen(timesTwo).andThen(label);

Function<Integer, String> right =
    addOne.andThen(timesTwo.andThen(label));

for (int x : new int[] {-5, 0, 1, 9}) {
    if (!left.apply(x).equals(right.apply(x))) {
        throw new AssertionError("Sai tính kết hợp");
    }
}
~~~

Để kiểm thử trong dự án, có thể dùng JUnit và property-based testing với nhiều tập dữ liệu thay vì chỉ những vòng lặp nhỏ. Đừng dùng **==** để so sánh hai Function được tạo bằng phép hợp thành: đó là **so sánh tham chiếu**, không phải quan hệ tương đương về hành vi.

### 11.5. Kiểm thử nhánh ngoại lệ

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger secondCalls = new AtomicInteger(0);

Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> second = n -> {
    secondCalls.incrementAndGet();
    return n + 1;
};

try {
    parse.andThen(second).apply("abc");
    throw new AssertionError("Kỳ vọng lỗi parse");
} catch (NumberFormatException expected) {
    // parse thất bại, second không được gọi.
}

if (secondCalls.get() != 0) {
    throw new AssertionError("Bước sau chạy ngoài dự kiến");
}
~~~

Bài kiểm thử này tập trung vào **thứ tự và điều kiện thực thi**. Nếu thực sự cần coi dữ liệu sai là kết quả hợp lệ của việc xác thực, hãy chuyển lỗi sang một nhánh dữ liệu rõ ràng thay vì lấy ngoại lệ làm điều khiển luồng ở mọi nơi.

## 12. Các lỗi thiết kế thường gặp

| Sai lầm | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| Nhớ ngược nghĩa compose | Chạy trước/sau sai | Viết f(g(x)), g(f(x)) trên giấy |
| Nghĩ compose và andThen giống nhau | Đảo hành vi khi refactor | Dùng đẳng thức f.compose(g) = g.andThen(f) |
| Nối các Function không khớp kiểu | Lỗi generic khi biên dịch | Lập sơ đồ A -> B -> C |
| Nghĩ andThen chạy ngay | Chờ side effect lúc tạo pipeline | Chỉ gọi callback khi apply, theo hợp đồng API |
| Nghĩ andThen chạy song song | Bước sau phụ thuộc kết quả bước trước | Dùng công cụ async/parallel riêng nếu cần |
| Đổi thứ tự các bước tùy tiện | Kết quả khác dù hàm đều thuần | Tính kết hợp không phải giao hoán |
| Dùng Function để giấu mọi I/O | Khó quản lý lỗi và giao dịch | Tách core thuần và shell có hiệu ứng |
| Nghĩ Function tự xử lý null/exception | NullPointerException hoặc lỗi parse | Xác định hợp đồng, Optional/Result hoặc try-catch |
| Nghĩ Consumer.andThen truyền kết quả | Consumer trả void | Hai Consumer dùng cùng đầu vào T |
| Nghĩ Predicate.and giống Function.andThen | Predicate có short-circuit | Dùng API boolean đúng mục đích |
| Nghĩ Comparator.thenComparing luôn chạy | Comparator chỉ xét bước sau khi bằng nhau | Hiểu quy tắc so sánh |
| So sánh hai Function bằng == | So sánh tham chiếu | Kiểm tra kết quả trên dữ liệu đại diện |
| Dùng compose cho chuỗi thay đổi trạng thái khó quan sát | Khó debug và bảo trì | Hàm nhỏ có tên rõ, side effects tại biên |

### Quy trình tự kiểm tra trước khi hợp thành

1. **Viết kiểu đầu vào/đầu ra của từng hàm**: String -> Integer, Integer -> Double, v.v.
2. **Vẽ thứ tự mong muốn theo nghiệp vụ**: chuẩn hóa -> parse -> xác thực -> định dạng.
3. **Chọn cách viết**: dùng f.andThen(g) khi muốn f rồi g; dùng g.compose(f) khi muốn biểu diễn tương đương theo hướng từ ngoài vào trong.
4. **Kiểm tra kết quả trung gian**: bước sau có thực sự nhận kiểu bước trước trả không?
5. **Xác định nhánh lỗi**: null, ngoại lệ, dữ liệu vắng mặt hoặc trạng thái lỗi typed sẽ đi đâu?
6. **Tách tác dụng phụ**: logger, repository, mạng, đồng hồ và trạng thái mutable cần được tổ chức riêng khi phù hợp.
7. **Thử đầu vào nhạy với thứ tự**: ví dụ cộng 2 rồi nhân 3.
8. **Cân nhắc tính đọc được và hiệu năng**: nhiều Function nhỏ thường rõ nghĩa, nhưng đừng tạo trừu tượng quá mức cho phép tính đơn giản.

## 13. Bài tập thực hành

### Bài 1 — Dự đoán kết quả

Cho:

~~~java
Function<Integer, Integer> f = n -> n + 4;
Function<Integer, Integer> g = n -> n * 3;
~~~

Hãy tính **f.andThen(g).apply(2)** và **f.compose(g).apply(2)**. Viết ra các phép tính trung gian để chứng minh thứ tự.

### Bài 2 — Chuyển giữa compose và andThen

Viết lại biểu thức **encode.compose(normalize)** thành một biểu thức chỉ dùng **andThen** mà vẫn giữ đúng hành vi. Tương tự, đổi **parse.andThen(validate)** thành biểu thức dùng compose. Nêu điều kiện về kiểu để các tổ hợp biên dịch.

### Bài 3 — Sơ đồ kiểu

Cho các Function:

~~~java
Function<String, Integer> length = String::length;
Function<Integer, Double> average = n -> n / 2.0;
Function<Double, String> show = n -> "Trung bình: " + n;
~~~

Hãy tạo Function<String,String> bằng **andThen** rồi bằng **compose**. Vì sao viết **show.andThen(average)** không có kiểu tương thích?

### Bài 4 — Identity và associativity

Với f(n) = n + 1, g(n) = n * 5, h(n) = "Kết quả " + n, hãy kiểm tra:

~~~text
f.andThen(Function.identity()) = f

(f.andThen(g)).andThen(h)
  =
f.andThen(g.andThen(h))
~~~

So sánh theo kết quả apply trên nhiều giá trị, không so sánh bằng == trên object Function.

### Bài 5 — Consumer.andThen

Tạo Consumer<String> thứ nhất thêm dấu thời gian giả lập vào một danh sách log; Consumer thứ hai in thông báo ra terminal. Nối bằng andThen. Giải thích hai Consumer có nhận **cùng một String** hay Consumer thứ hai nhận kết quả Consumer thứ nhất.

### Bài 6 — Predicate và short-circuit

Định nghĩa Predicate<String> notNull và nonEmpty. Ghép thành một predicate an toàn khi đầu vào null. Dự đoán vì sao đổi thứ tự thành **nonEmpty.and(notNull)** có thể gây ngoại lệ.

### Bài 7 — BiFunction.andThen

Tạo BiFunction<Integer,Integer,Integer> tính tổng và Function<Integer,String> định dạng. Ghép bằng andThen và xác định kiểu Function sau hợp thành (thực tế là **BiFunction<Integer,Integer,String>**). Vì sao API chuẩn không có BiFunction.compose?

### Bài 8 — Hợp thành có side effect

Hai Function cùng ghi tên bước vào một danh sách ngoài. So sánh log khi chạy **f.andThen(g)** và **f.compose(g)**. Vì sao không thể tùy tiện đảo thứ tự thao tác nếu f lưu dữ liệu còn g gửi thông báo?

### Bài 9 — Thời điểm thực thi

Cho:

~~~java
Function<String, Integer> length = s -> {
    System.out.println("Length");
    return s.length();
};

Function<String, String> trim = String::trim;
Function<String, Integer> combined =
    trim.andThen(length);
~~~

Dòng log "Length" xuất hiện khi định nghĩa combined, khi gọi combined.apply(" A "), hay khi chương trình kết thúc? Mỗi lần apply có gọi lại callback không?

### Bài 10 — Ranh giới lỗi

Thiết kế pipeline trim -> parse số nguyên -> nhân đôi. Nếu chuỗi là "xyz", hãy mô tả lỗi thực tế của **Function.andThen**. Đề xuất API có thể biểu diễn thất bại thành dữ liệu rõ ràng khi không muốn ném ngoại lệ ra người gọi.

### Bài 11 — Tính chất của phép hợp thành

Tìm hai Function<Integer,Integer> sao cho **f.andThen(g)** và **g.andThen(f)** cho kết quả khác nhau tại một đầu vào. Sau đó tìm một cặp hàm mà kết quả bằng nhau trên vài giá trị, rồi giải thích vì sao điều đó **không chứng minh giao hoán tổng quát**.

### Bài 12 — Nhận diện API

Phân loại các mục sau theo câu hỏi chúng giải quyết: **Function.compose**, **Function.andThen**, **Consumer.andThen**, **Predicate.or**, **Comparator.thenComparing**.

- Tiền xử lý đầu vào trước khi gọi Function có sẵn.
- Định dạng kết quả sau một Function.
- Gọi hai thao tác trên cùng đầu vào.
- Thử hai điều kiện với short-circuit.
- Chỉ dùng tiêu chí so sánh thứ hai khi tiêu chí thứ nhất hòa.

### Gợi ý đáp án

- **Bài 1:** f.andThen(g).apply(2) = (2 + 4) * 3 = 18; f.compose(g).apply(2) = (2 * 3) + 4 = 10.
- **Bài 2:** normalize.andThen(encode); validate.compose(parse). Kiểu đầu ra của hàm chạy trước phải phù hợp kiểu đầu vào của hàm chạy sau.
- **Bài 3:** length.andThen(average).andThen(show) hoặc show.compose(average).compose(length). Show nhận Double và trả String; average nhận Integer nên không thể đặt trực tiếp sau show.
- **Bài 4:** Đều tương đương về kết quả apply theo những luật identity và associativity, nhưng không cần cùng tham chiếu Function.
- **Bài 5:** Consumer thứ hai nhận **cùng String đầu vào**, không nhận giá trị từ Consumer thứ nhất vì accept trả void.
- **Bài 6:** notNull.and(nonEmpty) trả false nếu null, không gọi nonEmpty. Đảo lại sẽ gọi nonEmpty trước và có thể ném NullPointerException.
- **Bài 7:** Nhận BiFunction<Integer,Integer,String>; andThen chỉ biến đổi **kết quả** của phép tính hai đối số. Tiền xử lý từng đầu vào cần helper/lambda riêng, không có compose trên BiFunction chuẩn.
- **Bài 8:** andThen gọi f rồi g; compose gọi g rồi f. Gửi thông báo trước khi lưu có thể báo kết quả chưa thực sự tồn tại.
- **Bài 9:** Lúc tạo combined không in. Mỗi lần combined.apply chạy trim rồi length, nên callback in "Length" mỗi lần được gọi.
- **Bài 10:** Integer.parseInt("xyz") ném NumberFormatException; bước nhân đôi không chạy. Có thể dùng Result hoặc Optional (nếu không cần lý do lỗi), với chính sách parse rõ ràng.
- **Bài 11:** Ví dụ f(n) = n + 1 và g(n) = 2n; tại n = 3 cho 8 so với 7. Một vài trường hợp bằng nhau không chứng minh quy luật với mọi đầu vào.
- **Bài 12:** Tiền xử lý: compose; hậu xử lý: andThen; hai hành động: Consumer.andThen; điều kiện lựa chọn: Predicate.or; so sánh khi hòa: Comparator.thenComparing.

## Ghi nhớ

- Với **Function<T,R>**, **f.andThen(g)** chạy **f trước rồi g**; **f.compose(g)** chạy **g trước rồi f**.
- Hai biểu thức **f.compose(g)** và **g.andThen(f)** tương đương về hành vi nếu các kiểu phù hợp. Cách đặt dấu ngoặc nhóm trong hợp thành có thể thay đổi mà không đổi thứ tự; **đảo thứ tự không được bảo đảm**.
- Cần luôn kiểm tra **kiểu đầu ra** của bước trước và **kiểu đầu vào** của bước sau; compiler Java giúp phát hiện nhiều tổ hợp không hợp lệ.
- **Function.identity()** cung cấp phép biến đổi đồng nhất. Hai tính chất quan trọng của hợp thành hàm thuần túy là **identity** và **associativity**.
- **Function, BiFunction, Consumer, Predicate và Comparator** có các cách kết hợp khác nhau; không suy diễn từ tên phương thức có chữ and/then.
- **Compose/andThen tạo Function mới; các bước thường chạy khi apply**. Chúng không tự thực thi song song, xử lý null, bắt ngoại lệ hay đảm bảo transaction.
- Khi callback có **tác dụng phụ, trạng thái mutable hoặc lỗi**, phải xét cả thứ tự và hợp đồng thực thi. Phong cách hàm khuyến khích tách biến đổi thuần túy khỏi I/O để dễ suy luận và kiểm thử.

Hiểu **compose, andThen và thứ tự hợp thành** giúp bạn thiết kế pipeline Java có ý nghĩa rõ ràng: từng hàm nhỏ đảm nhiệm một phép biến đổi, kiểu dữ liệu hướng dẫn cách nối chúng, còn các ranh giới lỗi và tác dụng phụ được xác định chủ động thay vì bị che khuất trong chuỗi lời gọi.
