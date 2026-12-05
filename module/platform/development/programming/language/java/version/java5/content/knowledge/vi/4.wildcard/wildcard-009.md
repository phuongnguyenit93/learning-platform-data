# Capture conversion và tham số kiểu được trình biên dịch ghi nhận

> **Chương:** Wildcard · **Module:** `JAVA_VERSION_JAVA5`  
> **Phạm vi:** Giải thích cách trình biên dịch Java xử lý các đối số kiểu wildcard như `?`, `? extends T` và `? super T` bằng **capture conversion**, cũng như vì sao các phương thức generic có tham số kiểu được đặt tên có thể giải quyết những thao tác mà mã dùng wildcard trực tiếp không biểu diễn được. Cơ chế này là nền tảng từ Java 5 và vẫn áp dụng trong Java hiện đại.

## 1. Kết quả cần đạt

Sau bài này, bạn sẽ:

1. Hiểu wildcard biểu diễn **một kiểu cụ thể nhưng chưa biết tên**, không có nghĩa là một kiểu tùy ý có thể thay đổi trong cùng một collection.
2. Giải thích được **capture conversion**: trình biên dịch gán ký hiệu nội bộ tạm thời cho kiểu chưa biết, chẳng hạn `CAP#1`.
3. Đọc thông báo lỗi dạng `CAP#1`, `CAP#2` mà không nhầm đó là class hay type parameter phải khai báo trong source.
4. Tự viết **generic helper method** để thao tác an toàn trên một `List<?>`.
5. Hiểu khác biệt giữa `? extends T`, `? super T`, `?` và tác động của chúng lên thao tác đọc/ghi.
6. Nhận biết vì sao hai wildcard ở hai vị trí độc lập không thể mặc nhiên được coi là cùng một kiểu.
7. Dùng capture conversion đúng chỗ, tránh ép kiểu unchecked và raw type khi thiết kế API.

**Ý tưởng cốt lõi:** `List<?>` là một kiểu tham số hóa mà **đối số kiểu bị ẩn khỏi người dùng tham chiếu đó**. Trình biên dịch có thể tạm đặt tên cho kiểu chưa biết này trong quá trình kiểm tra một thao tác. Đó là *capture*. Điều này không có nghĩa các phần tử phải thuộc cùng một lớp runtime: chẳng hạn, một `List<Object>` có thể chứa cả chuỗi và số.

## 2. Bài toán: biết có phần tử nhưng không biết kiểu chính xác

Xét hai danh sách:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
List<Integer> scores = new ArrayList<>(List.of(8, 9));

List<?> unknownNames = names;
List<?> unknownScores = scores;
```

Với biến `unknownNames`, compiler không giữ thông tin “phải là `String`” ngay trong **kiểu khai báo của biến**. Kiểu `List<?>` cho phép tham chiếu đến `List<String>`, `List<Integer>` và nhiều `List<X>` khác.

Các thao tác sau hợp lệ:

```java
Object name = unknownNames.get(0);
int count = unknownNames.size();

for (Object element : unknownNames) {
    System.out.println(element);
}
```

Thao tác ghi phần tử cụ thể thường bị từ chối:

```java
// unknownNames.add("Mai");  // LỖI BIÊN DỊCH
// unknownNames.add(42);     // LỖI BIÊN DỊCH
unknownNames.add(null);      // Hợp lệ về kiểu; runtime còn phụ thuộc list có hỗ trợ thêm
```

Tại sao `add("Mai")` bị chặn dù đối tượng thực tế là `List<String>`? Vì mã chỉ nhìn thấy `List<?>`. Danh sách có thể là `List<Integer>` khi nhận từ một lời gọi khác; compiler không thể cho phép thêm `String` vào mọi `List<?>`.

Lưu ý: `List.of(...)` (Java 9+) tạo danh sách không thể thay đổi qua API; ví dụ dùng `new ArrayList<>(...)` để có một danh sách hỗ trợ sửa. Thao tác `add(null)` ở trên có thể thực hiện về mặt **kiểu**, nhưng sẽ làm tăng kích thước danh sách; không nên dùng nó để “thử” capture trong hệ thống thực tế.

## 3. Capture conversion là gì?

**Capture conversion** là bước chuyển đổi kiểu được đặc tả trong *Java Language Specification* (JLS `5.1.10). Khi xử lý một kiểu tham số hóa chứa wildcard, trình biên dịch có thể thay wildcard bằng **một biến kiểu mới, duy nhất cho lần capture đó**, với các ràng buộc trên/dưới phù hợp.

Hình dung:

```text
Kiểu được viết trong source       Kiểu compiler có thể suy xét nội bộ
----------------------------      ------------------------------------
List<?>                             List<CAP#1>
List<? extends Number>              List<CAP#2 extends Number>
List<? super Integer>               List<CAP#3 super Integer, extends Object>
```

Đây là **mô hình diễn giải**, không phải cú pháp Java để khai báo `CAP#1`. Một số trình biên dịch (đặc biệt `javac`) in các ký hiệu kiểu `CAP#1` trong chẩn đoán lỗi để giúp người đọc thấy rằng có những kiểu chưa biết khác nhau. Con số và cách trình bày có thể đổi theo lời gọi, vị trí capture hoặc phiên bản công cụ.

### 3.1. Những điều capture *làm*

- Giữ thông tin rằng **một wildcard tại một bước kiểm tra** đại diện cho một kiểu chưa biết nhưng có ràng buộc.
- Cho phép thuật toán generic xử lý giá trị đầu vào và đầu ra dưới **cùng một tham số kiểu được suy luận** khi phù hợp.
- Bảo toàn kiểm tra an toàn kiểu mà không cần biết `String`, `Integer` hay một kiểu cụ thể khác.

### 3.2. Những điều capture *không làm*

- Không tạo thêm class Java, object, thread hay một kiểu runtime riêng.
- Không biến `List<?>` thành `List<Object>` hoặc thành một `List<T>` mà source có thể tự gọi tên bằng `CAP#1`.
- Không biến hai wildcard ở hai biến độc lập thành một kiểu giống nhau.
- Không bỏ qua nguyên tắc bất biến (*invariance*) của `List<T>`.
- Không thể dùng để bỏ qua việc kiểm tra null, tính bất biến dữ liệu, hoặc an toàn luồng.

**Phân biệt thuật ngữ:** `T` trong `<T> void helper(List<T> list)` là **type parameter do lập trình viên khai báo**. `CAP#1` là tên hiển thị **do compiler gán cho kiểu wildcard được capture** trong quá trình phân tích. Khi gọi helper, phép suy luận kiểu có thể dùng capture để gắn `T` với kiểu chưa biết đó; đây là hai khái niệm liên quan nhưng không đồng nhất.

## 4. Tại sao `get` và `set` trên cùng `List<?>` có thể báo lỗi?

Giả sử muốn thay phần tử đầu tiên bằng chính giá trị hiện có của nó. Về ý tưởng, đây là thao tác an toàn:

```java
static void replaceWithItself(List<?> values) {
    // values.set(0, values.get(0)); // LỖI BIÊN DỊCH
}
```

Tại sao compiler từ chối, khi cả hai lời gọi dường như dùng chung `values`?

- `values.get(0)` được xem xét qua một phép capture tại vị trí đọc.
- `values.set(0, ...)` cần một giá trị đúng kiểu capture tại vị trí nhận.
- Trình biên dịch **không nhất thiết chứng minh được** rằng hai kiểu capture tạm ở hai vị trí biểu thức là cùng một kiểu, kể cả khi bắt nguồn từ cùng biến `values`.
- Tại vùng mã chỉ có kiểu `List<?>`, không có tên tham số kiểu `T` có thể dùng xuyên suốt để ràng buộc hai thao tác lại.

Thông báo lỗi của `javac` có thể có dạng minh họa sau (thứ tự và số `CAP` có thể khác):

```text
incompatible types: Object cannot be converted to CAP#1
  where CAP#1 is a fresh type-variable
    CAP#1 extends Object from capture of ?
```

Thông báo nói rằng phương thức cần một giá trị có đúng kiểu **đã được capture**, còn kiểu mà compiler chứng minh được từ biểu thức bên kia là chưa đủ hẹp.

Điểm tinh tế: việc một thao tác *có vẻ an toàn đối với con người* không đồng nghĩa compiler có thể biểu đạt và chứng minh được quan hệ đó từ chữ ký wildcard đang thấy. Cách giải quyết sạch nhất là **đặt tên cho mối liên hệ kiểu trong generic helper method**.

## 5. Generic helper method: capture wildcard thành một `T` được dùng nhất quán

Đổi thiết kế thành hai phương thức:

```java
import java.util.List;

public final class CaptureHelpers {
    private CaptureHelpers() {}

    public static void replaceWithItself(List<?> values) {
        replaceWithItselfCaptured(values);
    }

    private static <T> void replaceWithItselfCaptured(List<T> values) {
        values.set(0, values.get(0)); // Biên dịch được
    }
}
```

### 5.1. Điều gì xảy ra khi gọi?

```text
Bên ngoài:
    List<?> values
          |
          | gọi generic method
          v
Compiler capture ? thành một kiểu tạm CAP#1
          |
          | suy luận T = CAP#1 cho lời gọi helper
          v
Trong helper:
    List<T> values
    T original = values.get(0);
    values.set(0, original);    // Giá trị đọc và kiểu được chấp nhận cùng là T
```

Trong thân `replaceWithItselfCaptured`, mọi lần sử dụng `values` có cùng type parameter **`T` của phương thức**, nên `get(0)` trả về `T` và `set(0, ...)` nhận `T`. Compiler kiểm tra toàn bộ thân phương thức theo quan hệ đó.

Một chương trình sử dụng:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
List<?> exposed = names;

CaptureHelpers.replaceWithItself(exposed);
System.out.println(names); // [An, Bình]
```

Mã dùng `ArrayList` nhằm cho phép `set`. Nếu danh sách rỗng thì `get(0)` gây `IndexOutOfBoundsException`; nếu danh sách không hỗ trợ sửa thì `set` có thể ném `UnsupportedOperationException`. Capture giải quyết **an toàn kiểu**, không bảo đảm tập hợp đáp ứng các tiền điều kiện runtime.

### 5.2. Một ví dụ có ích hơn: hoán đổi hai phần tử

```java
static void swapFirstTwo(List<?> values) {
    if (values.size() < 2) {
        return;
    }
    swapFirstTwoCaptured(values);
}

private static <T> void swapFirstTwoCaptured(List<T> values) {
    T first = values.get(0);
    values.set(0, values.get(1));
    values.set(1, first);
}
```

Điểm quan trọng ở `<T>`: kiểu `T` có thể được suy luận từ **bất kỳ** `List<?>` cụ thể nào tại lời gọi, nhưng trong một lần gọi helper, tất cả vị trí dùng `T` có cùng ý nghĩa kiểu.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
List<Integer> scores = new ArrayList<>(List.of(8, 9));

swapFirstTwo(names);  // [Bình, An]
swapFirstTwo(scores); // [9, 8]
```

Bạn không cần tạo helper nếu tác vụ không có chỗ nào cần ràng buộc kiểu chưa biết. Ví dụ, chỉ đọc `List<?>` và in `Object` là đủ. Helper phù hợp khi có **thao tác giữa nhiều vị trí phụ thuộc cùng một kiểu ẩn**.

## 6. Capture của `? extends Bound`: biết giới hạn trên

Xét:

```java
List<? extends Number> numbers = List.of(10, 20, 30);
```

Compiler biết loại phần tử là **một subtype chưa biết của `Number`**. Có thể hình dung capture:

```text
List<? extends Number>
      |
      v
List<CAP#1>  với CAP#1 là subtype của Number
```

Do đó:

```java
Number first = numbers.get(0);       // Hợp lệ
double value = numbers.get(0).doubleValue(); // Hợp lệ

// numbers.add(42);                 // LỖI BIÊN DỊCH
// numbers.set(0, 42);              // LỖI BIÊN DỊCH
```

Vì `CAP#1` có thể là `Integer`, `Double` hoặc một subtype khác của `Number`, compiler không cho phép chèn `Integer` chỉ từ thông tin “subtype của `Number`”.

**Mô hình quyền đọc và ghi:**

| Với `List<? extends Number>` | Khả năng | Vì sao |
| --- | --- | --- |
| Đọc phần tử vào `Number` | Có | Mọi phần tử đều là subtype của `Number` |
| Gọi `doubleValue()` trên phần tử đọc | Có | Phương thức được khai báo bởi `Number` |
| Thêm một `Integer` cụ thể | Không | Kiểu ẩn có thể là `Double` |
| Thêm một `Number` cụ thể | Không | Kiểu ẩn có thể hẹp hơn `Number` |
| Thêm `null` (nếu collection hỗ trợ) | Hợp lệ ở thời điểm biên dịch | `null` có thể chuyển thành mọi kiểu tham chiếu |

### 6.1. Capture khi gọi generic method có bound

Phương thức:

```java
static <T extends Number> T firstOf(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return values.get(0);
}
```

Có thể gọi bằng một `List<? extends Number>`:

```java
List<? extends Number> unknown = List.of(1, 2, 3);
Number first = firstOf(unknown);
```

Ở lời gọi, compiler có thể capture wildcard để suy luận một `T` hợp lệ trong phạm vi phương thức. Kết quả vẫn chỉ được bên gọi sử dụng với bảo đảm `Number` theo kiểu nhìn thấy từ biến `unknown`.

Không cần tạo danh sách hoặc sao chép các phần tử để “tạo ra” capture. Đây là cơ chế **kiểm tra kiểu tĩnh**.

## 7. Capture của `? super Bound`: biết giới hạn dưới

Xét danh sách nhận `Integer`:

```java
List<? super Integer> sink = new ArrayList<Number>();
sink.add(10);
sink.add(Integer.valueOf(20));
```

Compiler biết loại phần tử là **`Integer` hoặc một supertype của `Integer`**. Có thể hình dung:

```text
List<? super Integer>
      |
      v
List<CAP#2> với:
  giới hạn dưới: Integer
  giới hạn trên: Object (với List<E> không có bound khác)
```

Kết quả:

```java
sink.add(30);           // Đúng: Integer
Object result = sink.get(0); // Đúng: đọc ít nhất được Object

// Integer wrong = sink.get(0); // LỖI BIÊN DỊCH
// sink.add(3.5);               // LỖI: Double không được bảo đảm hợp lệ
```

Không thể mặc nhiên đọc một `Integer` vì `sink` thực tế có thể là `List<Object>` hoặc `List<Number>`, chứa những giá trị khác `Integer`.

| Wildcard | Biết về phần tử | Đọc an toàn | Ghi an toàn (không tính `null`) |
| --- | --- | --- | --- |
| `?` | Không biết kiểu cụ thể | `Object` | Không |
| `? extends Number` | Một subtype của `Number` | `Number` | Không |
| `? super Integer` | `Integer` hoặc supertype của nó | `Object` | `Integer` và subtype của `Integer` (nếu có) |
| `? extends CharSequence` | Một subtype của `CharSequence` | `CharSequence` | Không |

Với `Integer` là lớp `final`, ví dụ thực tế chỉ dùng chính `Integer`. Với bound khác có lớp con, giá trị subtype của bound dưới cũng có thể được ghi nếu gán được vào bound đó.

## 8. Capture còn tuân bound khai báo bởi kiểu generic

Giới hạn của capture không chỉ phụ thuộc vào `? extends`/`? super`; nó còn phải tuân các **bound của tham số kiểu trong định nghĩa lớp/interface generic**.

Ví dụ:

```java
final class NumberHolder<N extends Number> {
    private final N value;

    NumberHolder(N value) {
        this.value = value;
    }

    N get() {
        return value;
    }
}
```

Khi sử dụng:

```java
NumberHolder<?> anyNumber = new NumberHolder<>(Integer.valueOf(7));
Number n = anyNumber.get();  // Đúng: upper bound mặc định của N là Number
```

Khác với `List<?>` (tham số `E` của `List` có bound ngầm định `Object`), `NumberHolder<?>` vẫn biết phần tử bên trong ít nhất là `Number` vì lớp gốc đã khai báo `N extends Number`.

Tương tự:

```java
NumberHolder<? extends Integer> exactOrSub =
        new NumberHolder<>(Integer.valueOf(8));

Number a = exactOrSub.get();
Integer b = exactOrSub.get(); // Đúng: bound trên là Integer

NumberHolder<? super Integer> intOrSuper =
        new NumberHolder<Number>(42);

Number c = intOrSuper.get();  // Đúng: giới hạn trên vẫn là Number
```

Trong ví dụ cuối, capture có giới hạn dưới `Integer` và giới hạn trên do khai báo type parameter là `Number`. Đây là lý do không nên học máy móc rằng mọi `? super X` đều đọc ra `Object`: điều đó đúng với những container thông dụng không có bound chặt hơn, chẳng hạn `List<E>`.

> **Bản chất:** Capture là một biến kiểu mới có **các ràng buộc**; ràng buộc được suy từ wildcard **và** từ nơi tham số kiểu ban đầu được khai báo.

## 9. Hai wildcard khác nhau không mặc nhiên cùng một kiểu

Đây là trường hợp phổ biến nhất gây lỗi khi bắt đầu học capture.

```java
static void copyFirstWrong(List<?> source, List<?> destination) {
    // destination.set(0, source.get(0)); // LỖI BIÊN DỊCH
}
```

Cả `source` và `destination` đều viết `List<?>`, nhưng hoàn toàn có thể là:

```java
List<String> source = List.of("An");
List<Integer> destination = new ArrayList<>(List.of(0));
```

Nếu compiler cho phép sao chép tùy ý, một `String` sẽ bị đưa vào `List<Integer>`. Do đó, hai capture phải được coi là **độc lập** trừ khi chữ ký phương thức thể hiện được quan hệ phù hợp.

### 9.1. Cách sửa: liên kết các kiểu bằng generic method có tên

Khi muốn sao chép giữa hai danh sách có **cùng kiểu phần tử `T`**:

```java
static <T> void copyFirstSameType(List<T> source, List<T> destination) {
    if (source.isEmpty() || destination.isEmpty()) {
        return;
    }
    destination.set(0, source.get(0));
}
```

Lời gọi:

```java
List<String> from = List.of("Mai");
List<String> to = new ArrayList<>(List.of("An"));

copyFirstSameType(from, to); // to = [Mai]
```

**Cẩn thận:** Generic method này thể hiện quan hệ qua **một tham số kiểu `T` có thể được suy luận**. Trong một số lời gọi với các kiểu khác nhau, compiler có thể suy luận một supertype chung (ví dụ `Object`) nếu chữ ký cho phép; `<T>` không phải lời khẳng định rằng hai đối số phải có khai báo kiểu chữ giống hệt nhau. Điều quan trọng là trong thân phương thức, mọi thao tác đều đúng với `T` mà compiler tìm được. Nếu API cần **đảm bảo cùng một kiểu chính xác về mặt nghiệp vụ**, phải thiết kế thêm hợp đồng phù hợp.

### 9.2. API linh hoạt hơn: dùng producer/consumer

Nếu muốn sao chép từ nguồn chứa kiểu con sang đích nhận kiểu cha, có thể diễn đạt bằng:

```java
static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> destination) {

    if (source.isEmpty() || destination.isEmpty()) {
        return;
    }

    T value = source.get(0);  // Source sản xuất T
    destination.set(0, value); // Destination tiêu thụ T
}
```

Sử dụng:

```java
List<Integer> counts = List.of(12);
List<Number> metrics = new ArrayList<>(List.of(0.0));

copyFirst(counts, metrics);
System.out.println(metrics); // [12]
```

Mô hình này là **PECS: Producer Extends, Consumer Super**. Compiler dùng ràng buộc của cả hai tham số để suy luận một `T` hợp lệ; nó không “đoán” hai capture bất kỳ là cùng kiểu.

Nếu hai tham số đều là `List<?>` độc lập mà không có thêm thông tin quan hệ, lời gọi này không thể được coi là an toàn cho mọi trường hợp. **Không ép kiểu để che đi lỗ hổng thiết kế.**

## 10. Khi nào helper method thực sự cần thiết?

Một số thao tác với wildcard đã đủ dễ viết mà không cần helper:

```java
static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

Còn nếu thao tác phải **giữ cùng kiểu của phần tử ở nhiều vị trí**, helper là lựa chọn phù hợp:

```java
public static void rotateFirstToEnd(List<?> items) {
    if (items.size() < 2) {
        return;
    }
    rotateCaptured(items);
}

private static <T> void rotateCaptured(List<T> items) {
    T first = items.remove(0);
    items.add(first);
}
```

Phần thân cần cùng `T` cho giá trị `remove(0)` và `add(T)`; compiler đảm bảo điều đó khi helper khai báo `List<T>`.

Lưu ý **chi phí thuật toán:** `ArrayList.remove(0)` phải dịch các phần tử còn lại, tốn thời gian tuyến tính theo kích thước danh sách. Capture chỉ giúp **kiểm tra kiểu**; không tự quyết định hiệu năng hay cấu trúc dữ liệu.

Nếu bạn kiểm soát API ngay từ đầu và cần thao tác này, có thể khai báo trực tiếp:

```java
public static <T> void rotateFirstToEndGeneric(List<T> items) {
    if (items.size() < 2) {
        return;
    }
    T first = items.remove(0);
    items.add(first);
}
```

Cả hai thiết kế đều hợp lệ. Phương thức công khai dùng `List<?>` thuận tiện nếu người dùng chỉ cần quan sát rằng **kiểu phần tử không quan trọng**; phương thức công khai `<T>` tiện khi muốn bộc lộ hoặc dùng lại quan hệ kiểu trong API.

## 11. Hiểu sâu chữ ký và phạm vi của type variable được capture

### 11.1. Capture không phải type parameter bạn có thể tự viết

Không tồn tại cú pháp nguồn sau:

```java
// SAI: CAP#1 không phải tên kiểu có thể khai báo hoặc tham chiếu.
// List<CAP#1> values;
```

Compiler đặt tên chỉ để phân tích kiểu và đôi khi hiển thị trong lỗi. Trong mã của bạn, hãy khai báo một tham số kiểu bình thường:

```java
static <E> E head(List<E> items) {
    return items.get(0);
}
```

Một lời gọi:

```java
List<?> values = List.of("a", "b");
Object first = head(values);
```

Được phép vì tại điểm gọi, compiler capture `?` thành một kiểu chưa biết và suy luận tham số `E` theo kiểu đó. Bạn **không** phải sửa `List<?>` thành raw `List` và **không** cần cast.

### 11.2. Capture có tính cục bộ đối với biểu thức/lời gọi

Không nên hình dung có một biến `CAP#1` được giữ mãi trong toàn bộ chương trình hoặc chắc chắn gắn ổn định với mọi lần đọc của biến `List<?>`. Một thao tác kiểm tra kiểu hoặc một lời gọi phương thức có thể tạo capture mới theo quy tắc của trình biên dịch.

Khi cần nói rõ rằng một chuỗi thao tác cùng dùng **một** kiểu phần tử, hãy đưa chuỗi thao tác đó vào thân generic method với `<T>`:

```java
static <T> void ensureFirstTwoSame(List<T> values) {
    // Trong phương thức này, cả hai giá trị đều có kiểu T.
    T first = values.get(0);
    T second = values.get(1);
    values.set(0, second);
    values.set(1, first);
}
```

Tên phương thức chỉ mang tính minh họa: generic method không kiểm tra hai **giá trị** có bằng nhau hay không; nó chỉ dùng cùng **kiểu T** cho hai vị trí.

### 11.3. Capture variable và inference variable khác nhau

Trong suy luận kiểu, compiler còn có thể dùng các **biến suy luận** tạm (ví dụ một biến đại diện cho `T` chưa được xác định). Biến suy luận có nhiệm vụ tìm type argument phù hợp từ các ràng buộc của lời gọi. **Capture variable** đại diện cho wildcard chưa biết, có upper/lower bound. Chúng có thể tương tác khi gọi generic method với `List<?>`, nhưng không phải cùng một đối tượng khái niệm.

Ví dụ:

```java
static <T> T first(List<T> list) {
    return list.get(0);
}

List<? extends Number> values = List.of(1, 2, 3);
Number result = first(values);
```

Compiler phải xử lý wildcard ở `values` rồi suy luận `T` cho lời gọi `first`. Kết quả có thể gán vào `Number` vì đã biết upper bound của kiểu phần tử.

Không có “generic runtime reification” xuất hiện ở đây: cơ chế hoạt động ở giai đoạn compile-time.

## 12. Capture và type erasure: hai giai đoạn khác nhau

**Capture conversion** giúp compiler kiểm tra đúng các quan hệ kiểu **trước khi chạy**. **Type erasure** là cơ chế triển khai generics Java, khiến phần lớn đối số kiểu generic không tồn tại như những lớp runtime độc lập.

```java
static <T> void swap(List<T> items, int i, int j) {
    T old = items.get(i);
    items.set(i, items.get(j));
    items.set(j, old);
}
```

Một lời gọi có thể truyền `List<?>`:

```java
List<?> items = new ArrayList<>(List.of("A", "B"));
swap(items, 0, 1);
```

Tại thời điểm biên dịch, `T` của lời gọi có thể được suy luận từ capture của `?`; trong bytecode không tồn tại một lớp đặc biệt `CAP#1` để lưu trữ toàn bộ phần tử.

Điều này **không** có nghĩa an toàn kiểu biến mất. Những ràng buộc đã được kiểm tra trước khi compile. Khi code **phá vỡ hợp đồng bằng raw type, unchecked cast hoặc reflection**, lỗi có thể xuất hiện muộn ở runtime; capture conversion không phải công cụ sửa những sai phạm đó.

Đối với reflection, một khai báo trường hoặc phương thức có generic type có thể giữ metadata về wildcard trong chữ ký kiểu, nhưng điều đó **không** làm xuất hiện type argument riêng cho mỗi instance `List<?>`.

## 13. Những lỗi thiết kế thường gặp

| Lỗi hoặc nhầm lẫn | Hậu quả | Cách giải quyết |
| --- | --- | --- |
| Cho rằng `?` đồng nghĩa `Object` | Tưởng `List<?>` cho phép `add(Object)` | Nhớ `?` là **kiểu ẩn**, còn `Object` là **kiểu cụ thể** |
| Dùng `List<Object>` thay `List<?>` | Không nhận trực tiếp `List<String>`, `List<Integer>` do invariance | Dùng `List<?>` khi không cần ghi phần tử cụ thể |
| Dùng trực tiếp `list.set(0, list.get(0))` trên `List<?>` | Lỗi capture conversion | Đưa đọc và ghi vào generic helper `<T>` |
| Nghĩ mọi `CAP#1` đều là cùng một kiểu | Cho phép ý tưởng sao chép không an toàn giữa hai danh sách | Ràng buộc các vị trí bằng chữ ký generic rõ ràng |
| Viết `List<? extends Number>` rồi thêm `Integer` | Không biết subtype thực tế của phần tử | Chỉ đọc, hoặc dùng kiểu chính xác/consumer phù hợp |
| Đọc `List<? super Integer>` như `Integer` | Giá trị có thể thuộc kiểu cha | Đọc như upper bound tương ứng, thường `Object` |
| Ép kiểu thành `List<Object>` để gọi `set` | Che lỗi type safety, có thể gây lỗi ở nơi khác | Dùng helper hoặc thiết kế API với `<? super T>` |
| Dùng raw type `List` để vượt compiler | Mất kiểm tra compile-time, tăng rủi ro heap pollution | Dùng generics đúng nghĩa |
| Tưởng capture làm list mutable | Có thể gặp `UnsupportedOperationException` | Dùng collection cho phép thay đổi khi thuật toán cần ghi |
| Dùng helper trong khi chỉ cần đọc dữ liệu | Tăng độ phức tạp không cần thiết | Chấp nhận `List<?>` hoặc `List<? extends Base>` và đọc an toàn |

### Heap pollution là gì?

*Heap pollution* xảy ra khi một biến thuộc kiểu tham số hóa trỏ đến dữ liệu không đáp ứng đúng tham số kiểu đã khai báo. Ví dụ sau cố tình dùng raw type nên có thể gây cảnh báo và lỗi khi đọc:

```java
List<String> names = new ArrayList<>();
List raw = names;        // Raw type: tránh trong code hiện đại
raw.add(42);            // Cảnh báo unchecked
// String name = names.get(0); // Có thể ném ClassCastException
```

Ví dụ này chỉ nhằm giải thích hậu quả, **không phải kỹ thuật xử lý wildcard**. Capture conversion và helper method giúp thực hiện thao tác hợp lệ mà không phải đi vòng qua raw type.

## 14. Ví dụ tổng hợp chạy được trên Java hiện đại

Tạo tệp `WildcardCaptureDemo.java` dưới đây. Các đặc điểm generics/capture là nền tảng từ Java 5; ví dụ dùng `List.of` (Java 9+) và toán tử diamond `<>` (Java 7) cho ngắn gọn. Cần JDK 9+ để chạy nguyên văn.

```java
import java.util.ArrayList;
import java.util.List;

public final class WildcardCaptureDemo {
    private WildcardCaptureDemo() {}

    // API công khai: chấp nhận danh sách với kiểu phần tử chưa biết.
    public static void swapFirstTwo(List<?> items) {
        if (items.size() < 2) {
            return;
        }
        swapCaptured(items);
    }

    // Compiler suy luận T từ capture của wildcard ở lời gọi.
    private static <T> void swapCaptured(List<T> items) {
        T first = items.get(0);
        items.set(0, items.get(1));
        items.set(1, first);
    }

    // Đọc an toàn thông qua upper bound.
    public static double sum(List<? extends Number> numbers) {
        double total = 0.0;
        for (Number number : numbers) {
            total += number.doubleValue();
        }
        return total;
    }

    // Sao chép 1 phần tử, giữ quan hệ subtype với T.
    public static <T> void copyFirst(
            List<? extends T> source,
            List<? super T> destination) {
        if (source.isEmpty() || destination.isEmpty()) {
            return;
        }

        T value = source.get(0);
        destination.set(0, value);
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        List<?> unknownNames = names;
        swapFirstTwo(unknownNames);
        System.out.println(names); // [Bình, An]

        List<Integer> counts = new ArrayList<>(List.of(2, 5));
        swapFirstTwo(counts);
        System.out.println(counts); // [5, 2]

        List<? extends Number> numericView = counts;
        System.out.println(sum(numericView)); // 7.0

        List<Number> destination = new ArrayList<>(List.of(0.0));
        copyFirst(counts, destination);
        System.out.println(destination); // [5]

        List<? super Integer> intSink = destination;
        intSink.add(9);
        Object last = intSink.get(intSink.size() - 1);
        System.out.println(last); // 9
    }
}
```

Biên dịch/chạy:

```bash
javac WildcardCaptureDemo.java
java WildcardCaptureDemo
```

Kết quả dự kiến:

```text
[Bình, An]
[5, 2]
7.0
[5]
9
```

**Theo dõi một điểm quan trọng:** Khi gọi `swapFirstTwo(unknownNames)`, phương thức công khai chỉ thấy `List<?>`. Lời gọi `swapCaptured(items)` cho phép compiler capture wildcard để suy luận `T`. Trong thân `swapCaptured`, compiler kiểm tra việc lấy, đổi và lưu phần tử theo cùng `T`. Không có cast; danh sách gốc vẫn là `List<String>`.

## 15. Đọc thông báo lỗi `CAP#n` trong thực tế

Khi thấy lỗi compiler chứa `CAP#1`, `CAP#2`, hãy làm theo quy trình:

1. **Tìm biểu thức có wildcard:** `List<?>`, `List<? extends X>`, `Map<?, ?>`, ...
2. **Xác định thao tác nào cần kiểu chính xác:** thường là `add`, `set`, `put`, hoặc truyền phần tử đọc được cho phương thức yêu cầu cùng một `T`.
3. **Xem các vị trí có thuộc cùng một kiểu logic không:** một container và các thao tác liên quan; hay hai container thực sự không có quan hệ kiểu?
4. **Nếu cùng một kiểu logic:** dùng một generic helper `<T>` để compiler ràng buộc các thao tác bằng cùng type parameter.
5. **Nếu hai kiểu có quan hệ subtype:** dùng chữ ký producer/consumer `<? extends T>` / `<? super T>`.
6. **Nếu không thể chứng minh quan hệ:** nên thay đổi API hoặc yêu cầu thêm thông tin kiểu, không dùng cast bừa.

**Ví dụ chẩn đoán:**

```java
static void broken(List<?> items) {
    // items.set(0, items.get(0));
}
```

Câu hỏi đầu tiên không phải “làm sao ép `Object` thành `CAP#1`?”, mà là “điểm đọc và điểm ghi có cần giữ cùng một kiểu phần tử không?”. Nếu có, generic helper là cơ chế diễn đạt quan hệ đó cho compiler.

## 16. Bài tập tự kiểm tra

### Bài 1 — Hai nguồn có cùng chữ `?` có được tự động liên kết không?

```java
static void replace(List<?> left, List<?> right) {
    // left.set(0, right.get(0));
}
```

**Câu hỏi:** Tại sao compiler không thể cho phép dòng lệnh? Nếu muốn sao chép `Integer` vào danh sách nhận `Number`, nên viết chữ ký như thế nào?

**Đáp án:** Hai wildcard có thể đại diện cho hai kiểu phần tử khác nhau. Có thể dùng:

```java
static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> destination) {
    destination.set(0, source.get(0));
}
```

Ví dụ giả định cả hai danh sách đều có phần tử tại chỉ số `0` và đích cho phép `set`.

### Bài 2 — Giới hạn trên khác nhau ở đâu?

Xét hai kiểu:

```java
List<?> a = List.of("text");
NumberHolder<?> b = new NumberHolder<>(Integer.valueOf(1));
```

**Câu hỏi:** Vì sao `a.get(0)` chỉ có thể dùng an toàn như `Object`, trong khi `b.get()` dùng được như `Number`?

**Đáp án:** `List<E>` có upper bound ngầm định `Object`; `NumberHolder<N extends Number>` khai báo upper bound `Number` nên capture của `NumberHolder<?>` vẫn bảo đảm `Number`.

### Bài 3 — Giải thích vì sao generic helper hợp lệ

```java
static void moveFirst(List<?> items) {
    moveFirstHelper(items);
}

static <T> void moveFirstHelper(List<T> items) {
    T first = items.remove(0);
    items.add(first);
}
```

**Câu hỏi:** `T` của `moveFirstHelper` có bắt buộc là `Object` khi gọi bằng `List<?>` không?

**Đáp án:** Không. Compiler có thể suy luận `T` từ capture của wildcard. Trong **một lời gọi helper**, `T` đại diện nhất quán cho kiểu phần tử chưa biết, không nhất thiết là `Object`. Thao tác giả định danh sách không rỗng và hỗ trợ thay đổi.

### Bài 4 — Phân biệt quy tắc đọc/ghi

Cho:

```java
List<? extends Number> a = List.of(1, 2);
List<? super Integer> b = new ArrayList<Number>();
```

**Câu hỏi:** Có thể gọi `a.add(3)` không? Có thể gọi `b.add(3)` không? `b.get(0)` trả về kiểu an toàn nào?

**Đáp án:** `a.add(3)` không an toàn về kiểu. `b.add(3)` hợp lệ. `b.get(0)` chỉ được bảo đảm là `Object` theo chữ ký `List<? super Integer>` (ở đây đã thêm phần tử trước khi đọc).

### Bài 5 — Nhận diện lúc nào **không** cần capture helper

Hàm sau có cần generic helper không?

```java
static int countElements(List<?> values) {
    return values.size();
}
```

**Đáp án:** Không. Hàm chỉ dùng `size()` và không cần liên hệ kiểu của phần tử ở nhiều vị trí.

## 17. Ghi nhớ qua ba quy tắc

1. **Wildcard che đi danh tính đối số kiểu, không loại bỏ tính đúng đắn:** `List<?>` đại diện cho một đối số kiểu chưa biết tại điểm sử dụng. Thông tin đối số kiểu không được lưu thành một kiểu riêng cho từng instance ở runtime vì Java dùng type erasure.
2. **Capture conversion tạo biến kiểu nội bộ có bound:** ký hiệu `CAP#1` chỉ giúp compiler diễn đạt một kiểu chưa biết. Người viết Java dùng `<T>` trong generic helper để khai báo quan hệ kiểu cần giữ.
3. **Không đồng nhất hai capture độc lập:** nếu cần trao đổi dữ liệu giữa hai cấu trúc, hãy mô tả mối quan hệ bằng `<T>` và các wildcard `? extends T`/`? super T`, hoặc thay đổi API cho rõ hợp đồng.

## Tài liệu tham khảo chuẩn

- [Java Language Specification — `5.1.10 Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10): đặc tả cơ chế capture và ràng buộc trên/dưới của biến kiểu mới.
- [Java Language Specification — `4.5.1 Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1): ý nghĩa của wildcard và giới hạn của đối số kiểu.
- [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html): ví dụ lỗi `CAP#1`, helper method và hai capture không liên quan.
- [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html): chọn `? extends`, `? super` và unbounded wildcard.
- [Java SE API — `List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): phương thức `get`, `set`, `add`, `remove` và các điều kiện runtime.

**Kết luận học thuật:** Capture conversion là cơ chế giúp trình biên dịch **ghi nhận một kiểu chưa biết theo một bộ ràng buộc nhất định** khi phân tích wildcard. Generic helper method cung cấp một **tham số kiểu có tên** để sử dụng nhất quán kiểu được capture trong thân phương thức. Nhờ đó, các thao tác trên collection vẫn được kiểm tra tĩnh và dùng an toàn trong Java hiện đại mà không dựa vào raw type hay cast không kiểm tra.
