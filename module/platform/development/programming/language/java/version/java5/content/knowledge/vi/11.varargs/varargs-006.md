# Phân biệt mảng `null` và phần tử `null` trong Java varargs

## 1. Vấn đề thường gặp

`varargs` (variable-length arguments) được giới thiệu từ Java 5 và vẫn được sử dụng rộng rãi trong Java hiện đại để viết phương thức nhận số lượng đối số linh hoạt. Cú pháp `String... values` nhìn như một danh sách các `String`, nhưng bên trong phương thức, biến `values` thực chất có kiểu **`String[]`**.

Chính vì vậy, hai tình huống sau hoàn toàn khác nhau:

- **Mảng `null`:** tham chiếu `values` bằng `null`; không có đối tượng mảng để đọc độ dài hay duyệt.
- **Phần tử `null`:** có một đối tượng mảng hợp lệ, nhưng một hoặc nhiều vị trí bên trong chứa tham chiếu `null`.

Phân biệt được hai trường hợp là điều kiện cần để tránh `NullPointerException`, thiết kế hợp đồng API rõ ràng và xử lý đầu vào từ ứng dụng khác một cách nhất quán.

## 2. Hiểu cơ chế varargs: lời gọi có thể truyền cả mảng

Khai báo:

```java
static void printNames(String... names) {
    // Ở đây, names có kiểu String[]
}
```

Trong phần thân phương thức, `String... names` được xử lý giống tham số `String[] names`. Cú pháp dấu ba chấm chủ yếu làm thay đổi **cách có thể gọi phương thức**: người gọi được phép truyền từng phần tử hoặc truyền trực tiếp một mảng có kiểu phù hợp.

```java
printNames("An", "Bình");          // Tạo mảng chứa hai phần tử
printNames();                      // Mảng rỗng, độ dài bằng 0
printNames(new String[] {"An"});   // Truyền trực tiếp mảng
```

Từ đó rút ra hai điều quan trọng:

1. **Không truyền đối số varargs** thường tạo mảng rỗng (`length == 0`), chứ không truyền `null`.
2. **Truyền trực tiếp một tham chiếu mảng `null`** vẫn hợp lệ ở mức ngôn ngữ. Java không tự thay mảng `null` bằng mảng rỗng.

## 3. So sánh trực tiếp các cách gọi

Chương trình dưới đây có thể chạy độc lập:

```java
public class VarargsNullDemo {
    static void inspect(String... values) {
        if (values == null) {
            System.out.println("array = null");
            return;
        }

        System.out.println("length = " + values.length);
        for (int i = 0; i < values.length; i++) {
            System.out.println("values[" + i + "] = " + values[i]);
        }
    }

    public static void main(String[] args) {
        inspect();
        inspect(new String[0]);
        inspect((String[]) null);
        inspect((String) null);
        inspect(new String[] {null});
        inspect("A", null, "C");
    }
}
```

| Lời gọi | `values == null` | `values.length` | Ý nghĩa |
| --- | --- | --- | --- |
| `inspect()` | `false` | `0` | Không có phần tử; mảng rỗng hợp lệ. |
| `inspect(new String[0])` | `false` | `0` | Truyền tường minh mảng rỗng. |
| `inspect((String[]) null)` | `true` | Không thể đọc | **Mảng** được truyền là `null`. |
| `inspect((String) null)` | `false` | `1` | Mảng có **một phần tử `null`**. |
| `inspect(new String[] {null})` | `false` | `1` | Truyền mảng thật chứa một phần tử `null`. |
| `inspect("A", null, "C")` | `false` | `3` | Mảng ba phần tử; phần tử ở chỉ số `1` là `null`. |

Ở lời gọi `inspect((String) null)`, ép kiểu sang `String` buộc Java hiểu đối số là **một phần tử** của danh sách varargs. Ở lời gọi `inspect((String[]) null)`, ép kiểu sang `String[]` buộc Java hiểu đối số là **toàn bộ mảng**.

Điểm dễ nhầm là `null` không có kiểu riêng để thể hiện nó đại diện cho một chuỗi hay một mảng chuỗi. Kiểu biểu thức tại vị trí gọi quyết định cách Java áp dụng phương thức.

### Vậy `inspect(null)` thì sao?

Khi chỉ có phương thức `inspect(String... values)`, lời gọi:

```java
inspect(null);
```

được xử lý như **truyền mảng `String[]` bằng `null`**, không phải mảng một phần tử `null`. Trong bước phân giải lời gọi, Java có thể áp dụng phương thức ở dạng tham số mảng cố định (`String[]`), nên không cần đóng gói `null` thành phần tử varargs. Trình biên dịch `javac` có thể cảnh báo về lời gọi varargs thiếu rõ ràng và gợi ý ép kiểu.

Vì vậy, nên viết rõ ý định:

```java
inspect((String[]) null); // Chủ đích: toàn bộ mảng là null
inspect((String) null);   // Chủ đích: một phần tử null
```

Với dữ liệu thông thường, nên truyền mảng hoặc phần tử có kiểu tường minh thay vì dựa vào `inspect(null)`.

## 4. Vì sao mảng `null` gây lỗi khác phần tử `null`?

Giả sử phương thức xử lý viết như sau:

```java
static int countNames(String... names) {
    return names.length;
}
```

- `countNames()` trả `0`.
- `countNames((String) null)` trả `1`: mảng tồn tại nên đọc `length` được.
- `countNames((String[]) null)` ném `NullPointerException`: truy cập `.length` trên một tham chiếu mảng `null`.

Ngay cả khi mảng tồn tại, **sử dụng từng phần tử** vẫn có thể gây lỗi:

```java
static int totalCharacters(String... names) {
    int total = 0;
    for (String name : names) {
        total += name.length();
    }
    return total;
}
```

`totalCharacters((String[]) null)` gây lỗi khi bắt đầu duyệt mảng; `totalCharacters((String) null)` gây lỗi khi gọi `name.length()` trên phần tử `null`. Cả hai có thể ném cùng loại ngoại lệ, nhưng **nguyên nhân và chỗ cần kiểm tra đầu vào là khác nhau**.

```text
Biểu thức đối số khi gọi
  |
  +-- Không có đối số: f() -------------> mảng []
  |
  +-- Một mảng: f((String[]) null) -----> mảng null
  |
  +-- Một phần tử: f((String) null) ----> mảng [null]
  |
  +-- Nhiều phần tử: f("A", null) ------> mảng ["A", null]
```

Lưu ý thêm: với `int... numbers`, mảng truyền vào vẫn có thể là `null`, nhưng **một phần tử `int` không thể là `null`**. Những ví dụ về phần tử `null` chủ yếu áp dụng với varargs có kiểu phần tử tham chiếu như `String...`, `Integer...` hoặc `Object...`.

## 5. Trường hợp `Object...`: ép kiểu thay đổi ý nghĩa lời gọi

Khi kiểu phần tử là `Object`, một đối tượng mảng cũng có thể trở thành **một phần tử** nếu được ép kiểu thành `Object`:

```java
static void inspectObjects(Object... items) {
    if (items == null) {
        System.out.println("null array");
    } else {
        System.out.println("length = " + items.length);
    }
}

inspectObjects((Object[]) null);           // null array
inspectObjects((Object) null);             // length = 1
inspectObjects(new Object[] {null});       // length = 1

String[] names = {"An", "Bình"};
inspectObjects(names);                     // length = 2
inspectObjects((Object) names);            // length = 1
```

Ở `inspectObjects(names)`, mảng `String[]` tương thích với tham số `Object[]` nhờ tính hiệp biến của mảng Java, nên được truyền nguyên mảng với hai phần tử. Ở `inspectObjects((Object) names)`, tham chiếu mảng được nhìn như **một đối tượng đơn**, nên lời gọi varargs tạo `Object[]` mới chỉ chứa một phần tử, và phần tử ấy là mảng `names`.

Đây cũng là lý do khi thiết kế API nhận `Object...`, không nên dùng cách ép kiểu thiếu chủ đích: nó có thể biến đổi số lượng và cấu trúc phần tử mà phương thức nhận được.

## 6. Quy tắc thiết kế API: kiểm tra mảng và kiểm tra từng phần tử riêng

Java cho phép mảng varargs nhận `null` ở thời điểm gọi; **API của ứng dụng** cần quyết định có chấp nhận hay không. Hai chính sách thường dùng đều hợp lệ khi được mô tả rõ.

### Chính sách A: cấm mảng `null` và cấm phần tử `null`

Đây là lựa chọn phù hợp khi mỗi giá trị đầu vào bắt buộc phải có nội dung:

```java
import java.util.Objects;

public final class TagService {
    public static int countTags(String... tags) {
        Objects.requireNonNull(tags, "tags must not be null");

        for (int i = 0; i < tags.length; i++) {
            Objects.requireNonNull(tags[i], "tag at index " + i + " is null");
        }

        return tags.length;
    }
}
```

Điểm đáng chú ý:

1. `Objects.requireNonNull(tags, ...)` kiểm tra **mảng** trước khi lấy `length`.
2. Vòng lặp kiểm tra **từng phần tử**; một mảng không `null` vẫn có thể chứa nhiều phần tử `null`.
3. Gọi `countTags()` vẫn hợp lệ và trả `0` vì mảng rỗng không chứa phần tử nào vi phạm điều kiện.

Nếu muốn yêu cầu ít nhất một phần tử, đó là **một quy tắc khác** cần kiểm tra riêng, chẳng hạn `if (tags.length == 0) throw new IllegalArgumentException(...)`.

### Chính sách B: coi mảng `null` như tập đối số rỗng

Chỉ nên dùng khi hợp đồng API xác nhận rõ `null` có nghĩa là **không truyền dữ liệu**:

```java
static int countNonNull(String... values) {
    if (values == null) {
        return 0;
    }

    int count = 0;
    for (String value : values) {
        if (value != null) {
            count++;
        }
    }
    return count;
}
```

Ví dụ này còn chấp nhận phần tử `null` và bỏ qua chúng. Tuy nhiên, việc âm thầm bỏ qua `null` có thể che giấu lỗi gửi dữ liệu ở những API yêu cầu tính toàn vẹn. Hãy lựa chọn chính sách từ yêu cầu nghiệp vụ, không tự động thay mọi `null` bằng mảng rỗng.

### Tại vị trí gọi: ưu tiên truyền ý nghĩa rõ ràng

Nếu muốn không có phần tử, hãy gọi `method()` hoặc `method(new String[0])`. Nếu cần kiểm tra một phần tử chưa có giá trị, hãy truyền `method((String) null)` với mục đích rõ ràng. Nếu mã của bạn đang có biến kiểu `String[]` có thể `null`, nên xác thực hoặc chuẩn hóa biến đó **trước khi gọi**, theo đúng hợp đồng của phương thức nhận.

Ví dụ:

```java
String[] input = getTagsFromRequest(); // Có thể trả về null
String[] safeInput = input == null ? new String[0] : input;

processTags(safeInput); // Truyền mảng rỗng nếu hợp đồng cho phép
```

`getTagsFromRequest()` và `processTags(...)` ở đây là tên phương thức minh họa của ứng dụng; đoạn này thể hiện cách chuẩn hóa dữ liệu, không phải API có sẵn trong JDK.

## 7. Một số bẫy khi kết hợp varargs với overload

### Các overload có kiểu mảng khác nhau có thể gây mơ hồ

```java
static void log(String... values) { /* ... */ }
static void log(Integer... values) { /* ... */ }

// log(null);             // Lỗi biên dịch: lời gọi mơ hồ
log((String[]) null);     // Chọn overload String...
log((Integer[]) null);    // Chọn overload Integer...
log((String) null);       // Một phần tử null cho String...
```

Lời gọi `log(null)` không có đủ thông tin để chọn giữa `String[]` và `Integer[]`; ép kiểu giúp xác định chính xác overload và ý nghĩa của đối số. Ngoài ra, overload có cả `String` và `String...` cũng có thể khiến `method(null)` trở nên mơ hồ vì hai kiểu `String` và `String[]` không có quan hệ kiểu con với nhau.

Đừng dùng `null` không có kiểu khi tên phương thức có nhiều overload nhận kiểu tham chiếu. Trong API công khai, cân nhắc các tên phương thức rõ ràng hơn nếu overload làm khó người gọi.

### Nhầm lẫn với một số API hỗ trợ varargs

Nhiều API trong JDK nhận tham số varargs. Khi gọi các API đó, chính sách `null` của **API nhận** vẫn quyết định kết quả cuối cùng; varargs chỉ quyết định cách đóng gói đối số.

Ví dụ, `List.of(E... elements)` có hai trường hợp khác nhau về mặt đối số:

```java
import java.util.List;

List<String> empty = List.of();
// List.of((String) null);   // NullPointerException: không nhận phần tử null
// List.of((String[]) null); // NullPointerException: mảng đối số null
```

Ở đây `List.of` (có từ Java 9) không chấp nhận phần tử `null` theo hợp đồng API. Hai lời gọi lỗi đều ném `NullPointerException`, nhưng không nên suy ra chúng truyền cùng một dữ liệu vào phương thức.

## 8. Tình huống kiểm tra và đáp án

**Tình huống 1.** Một phương thức `void send(String... recipients)` có câu lệnh đầu tiên là `System.out.println(recipients.length)`. Gọi `send()` in gì? Gọi `send((String[]) null)` ra sao?

**Đáp án:** `send()` in `0`. `send((String[]) null)` ném `NullPointerException` khi đọc `.length`.

**Tình huống 2.** Vì sao `send((String) null)` có thể đọc `recipients.length == 1`, nhưng `recipients[0].length()` vẫn lỗi?

**Đáp án:** Mảng có thật và chứa đúng một phần tử; phần tử đó là `null`, nên không thể gọi phương thức của `String` trên nó.

**Tình huống 3.** Trong phương thức `void audit(Object... values)`, `audit((Object) new String[] {"x", "y"})` nhận bao nhiêu phần tử?

**Đáp án:** Một phần tử, và phần tử đó là đối tượng `String[]`. Ép kiểu `Object` khiến cả mảng trở thành một đối số varargs.

**Tình huống 4.** `inspect(null)` có thể bị nhầm là truyền một phần tử `null`. Sửa thế nào để ý định không mơ hồ?

**Đáp án:** Dùng `inspect((String[]) null)` nếu muốn mảng `null`, hoặc `inspect((String) null)` nếu muốn một phần tử `null`. Với ý nghĩa không có đối số, dùng `inspect()`.

**Tình huống 5.** Có nên coi mảng `null` và mảng rỗng là tương đương ở mọi API varargs không?

**Đáp án:** Không. Mảng rỗng là một đối tượng mảng hợp lệ với độ dài `0`, còn mảng `null` không tồn tại. Chỉ chuẩn hóa chúng thành cùng ý nghĩa khi hợp đồng nghiệp vụ quy định như vậy.

## Ghi nhớ

- `T... args` được xử lý như tham số mảng `T[]`; **không đối số** thông thường là **mảng rỗng**, còn **truyền `null` dạng mảng** vẫn tạo tham số mảng `null`.
- `method((String[]) null)` là **mảng `null`**; `method((String) null)` là **mảng chứa một phần tử `null`**.
- Với một phương thức `String...` đơn lẻ, `method(null)` được hiểu là lời gọi với **mảng `null`**; hãy ép kiểu khi cần làm rõ ý định.
- Khi xử lý dữ liệu, kiểm tra **mảng** trước khi đọc `length` hoặc duyệt; kiểm tra **phần tử** trước khi gọi phương thức trên phần tử đó.
- Các quy tắc từ Java 5 này vẫn còn nguyên giá trị trong Java hiện đại; dùng hợp đồng API tường minh, kiểm tra `null` có chủ đích và tránh overload gây nhập nhằng.

### Tài liệu tham khảo

- [Java Language Specification — Variable Arity Method Invocation, §15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): cách chọn phương thức và áp dụng lời gọi varargs.
- [Java Language Specification — Variable Arity Parameters, §8.4.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): ý nghĩa tham số khai báo với `...`.
- [Java SE API — `Objects.requireNonNull`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)): xác thực tham chiếu không `null`.
- [Java SE API — `List.of`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#of(E...)): ví dụ API varargs có quy tắc loại trừ `null` trong phần tử.
