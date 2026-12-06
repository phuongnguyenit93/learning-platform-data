# append cho chuỗi, kiểu nguyên thủy và đối tượng

`StringBuilder` là chuỗi ký tự có thể thay đổi (mutable), được bổ sung từ Java 5. Phương thức `append()` nối dữ liệu vào cuối nội dung hiện tại và trả về chính builder, nhờ đó có thể ghép nhiều thao tác trong một biểu thức. Đây là cách phù hợp để xây dựng văn bản qua nhiều bước, đặc biệt khi tích lũy nội dung trong vòng lặp.

`append()` có nhiều overload cho `String`, `CharSequence`, mảng `char[]`, kiểu nguyên thủy và `Object`. Chọn đúng overload giúp kiểm soát cách dữ liệu được chuyển thành ký tự, cách xử lý `null` và việc biểu diễn Unicode. `StringBuilder` không đồng bộ hóa; mỗi builder nên thuộc quyền sở hữu của một thread trong lúc chỉnh sửa.

## 1. Vì sao dùng StringBuilder.append()?

`String` là immutable: mỗi lần nối tạo ra một giá trị chuỗi mới. `StringBuilder` giữ một vùng đệm ký tự có thể mở rộng và sửa đổi:

```java
StringBuilder message = new StringBuilder();
message.append("Order ");
message.append(1024);
message.append(" is ");
message.append("ready");

String result = message.toString();
// Order 1024 is ready
```

`append()` thay đổi builder hiện tại và trả về cùng đối tượng:

```java
StringBuilder message = new StringBuilder();
message.append("Order ")
       .append(1024)
       .append(" is ")
       .append("ready");
```

Chuỗi chỉ được tạo thành `String` bất biến khi gọi `toString()`. Các lần append tiếp theo vẫn có thể sửa builder mà không làm thay đổi những String đã được tạo trước đó.

## 2. Các nhóm overload của append()

Những overload quan trọng trong `StringBuilder`:

| Nhóm dữ liệu | Overload tiêu biểu | Cách thêm vào |
| --- | --- | --- |
| Chuỗi | `append(String)` | Thêm các ký tự của chuỗi |
| Buffer chuỗi | `append(StringBuffer)` | Thêm các ký tự hiện có của StringBuffer |
| Chuỗi tổng quát | `append(CharSequence)` | Thêm các ký tự của sequence |
| Một đoạn sequence | `append(CharSequence, int, int)` | Thêm đoạn từ start đến end, không gồm end |
| Mảng ký tự | `append(char[])` | Thêm toàn bộ phần tử mảng |
| Một đoạn mảng | `append(char[], int, int)` | Thêm len ký tự từ offset |
| Ký tự | `append(char)` | Thêm một UTF-16 code unit |
| Unicode code point | `appendCodePoint(int)` | Thêm code point, kể cả code point cần cặp surrogate |
| Boolean | `append(boolean)` | Thêm `true` hoặc `false` |
| Số nguyên | `append(int)`, `append(long)` | Thêm biểu diễn thập phân |
| Số thực | `append(float)`, `append(double)` | Thêm biểu diễn số thực |
| Đối tượng | `append(Object)` | Thêm kết quả chuyển đổi qua `String.valueOf(Object)` |

Các overload trả về `StringBuilder` để tiếp tục nối. Chúng không tự thêm dấu cách, dấu phẩy, dấu ngoặc hoặc xuống dòng; ứng dụng phải thêm các ký tự phân cách cần thiết.

## 3. append(String) và append(CharSequence)

`String` triển khai `CharSequence`, nên cả hai overload đều có thể nhận một String:

```java
String name = "Minh";

StringBuilder builder = new StringBuilder();
builder.append("Hello, ");
builder.append(name);

builder.append(" / ");
CharSequence status = "ACTIVE";
builder.append(status);

System.out.println(builder);
// Hello, Minh / ACTIVE
```

`CharSequence` là abstraction cho một dãy ký tự; ngoài String, nó còn có thể là `StringBuilder`, `StringBuffer` hoặc một implementation khác. Khi truyền một sequence có thể thay đổi, hãy tránh để thread khác đồng thời sửa sequence đó trong lúc append; `StringBuilder` không cung cấp snapshot đồng bộ cho nguồn mutable được chia sẻ.

### 3.1. append(CharSequence, start, end)

Overload này thêm một đoạn ký tự theo khoảng nửa mở: lấy ký tự ở `start` và dừng trước `end`:

```java
StringBuilder builder = new StringBuilder();
builder.append("infrastructure", 0, 5);
System.out.println(builder); // infra
```

Chỉ số phải nằm trong phạm vi hợp lệ của sequence. `start` lớn hơn `end`, `start` âm hoặc `end` vượt quá độ dài sequence sẽ gây `IndexOutOfBoundsException`.

Với overload này, nếu sequence là `null`, `StringBuilder` xem nó như chuỗi `"null"` rồi lấy đoạn được chỉ định. Ví dụ:

```java
StringBuilder builder = new StringBuilder();
builder.append((CharSequence) null, 1, 3);
System.out.println(builder); // ul
```

Trường hợp này ít dùng trong ứng dụng thông thường; chỉ dựa vào nó khi muốn biểu diễn null theo đúng hợp đồng của overload.

## 4. append(char[]) và append một đoạn mảng

Khi dữ liệu đã có trong mảng ký tự, append trực tiếp tránh phải tự tạo String trung gian:

```java
char[] header = {'J', 'a', 'v', 'a'};
StringBuilder builder = new StringBuilder();
builder.append(header);

System.out.println(builder); // Java
```

Muốn chỉ thêm một phần mảng:

```java
char[] buffer = {'A', 'B', 'C', 'D', 'E'};
StringBuilder builder = new StringBuilder();

builder.append(buffer, 1, 3);
System.out.println(builder); // BCD
```

Tham số thứ hai là `offset`, tham số thứ ba là `len` (số phần tử), không phải chỉ số kết thúc. Điều kiện hợp lệ là `offset` và `len` không âm, đồng thời đoạn được chọn nằm trong mảng. Nếu mảng null, overload này ném `NullPointerException`; nếu phạm vi không hợp lệ, nó ném `IndexOutOfBoundsException`.

Đừng nhầm overload mảng với overload `CharSequence`: `append(char[], offset, len)` dùng offset và độ dài; `append(CharSequence, start, end)` dùng hai mốc đầu/cuối.

## 5. append(char) và appendCodePoint(int)

Java biểu diễn String bằng UTF-16. Một `char` là một code unit 16 bit, không phải lúc nào cũng là một Unicode code point hoàn chỉnh:

- Ký tự trong Basic Multilingual Plane thường được biểu diễn bằng một `char`.
- Code point ngoài BMP cần hai `char` (một cặp high surrogate và low surrogate).

`append(char)` chỉ thêm một code unit:

```java
StringBuilder builder = new StringBuilder();
builder.append('A');
```

`appendCodePoint(int)` thêm một Unicode code point hợp lệ. Nếu code point ngoài BMP, builder thêm cả cặp surrogate cần thiết:

```java
StringBuilder builder = new StringBuilder();
builder.appendCodePoint(0x1F600);

String emoji = builder.toString();
System.out.println(emoji);
```

Nếu giá trị không phải Unicode code point hợp lệ (nhỏ hơn 0 hoặc lớn hơn `Character.MAX_CODE_POINT`), `appendCodePoint()` ném `IllegalArgumentException`.

Khi xử lý văn bản đa ngôn ngữ hoặc ký tự bổ sung, đừng giả định `length()` đếm số code point mà người dùng nhìn thấy. `StringBuilder.length()` đếm UTF-16 code unit. Có thể dùng `codePointCount()` trên nội dung dạng CharSequence/String khi cần đếm code point; grapheme cluster mà người dùng cảm nhận có thể gồm nhiều code point.

## 6. append các kiểu nguyên thủy

`StringBuilder` có overload cho boolean, char và các kiểu số:

```java
StringBuilder builder = new StringBuilder();

builder.append(true)
       .append(' ')
       .append(42)
       .append(' ')
       .append(9000000000L)
       .append(' ')
       .append(3.14f)
       .append(' ')
       .append(2.71828d);

System.out.println(builder);
```

Các giá trị được chuyển sang dạng văn bản tương ứng:

| Kiểu | Ví dụ | Dạng được nối |
| --- | --- | --- |
| `boolean` | `true` | `true` |
| `char` | `'A'` | `A` |
| `int` | `42` | `42` |
| `long` | `9000000000L` | `9000000000` |
| `float` | `3.14f` | Biểu diễn thập phân của Float |
| `double` | `2.71828d` | Biểu diễn thập phân của Double |

`append(int)` và `append(long)` tạo biểu diễn số nguyên thập phân. Các overload số thực dùng cách chuyển đổi của kiểu số tương ứng, không dùng locale của máy và không cho phép đặt precision như Formatter.

Nếu cần dấu phân nhóm, số chữ số thập phân cố định hoặc định dạng theo locale, hãy dùng `Formatter`/`String.format()` hoặc API định dạng phù hợp rồi append chuỗi kết quả. `append(double)` không thay thế `printf("%.2f", value)`.

### 6.1. Không nhầm append số với append chuỗi

`append(42)` chọn overload số nguyên; `append("42")` chọn overload String. Hai cách cho cùng ký tự trong trường hợp này nhưng có ý nghĩa kiểu dữ liệu khác nhau. Khi format thay đổi theo locale hoặc quy tắc nghiệp vụ, hãy định dạng giá trị trước rồi nối kết quả:

```java
String formatted = String.format(Locale.US, "%,.2f", 12345.6);
StringBuilder builder = new StringBuilder("Total: ");
builder.append(formatted);
```

## 7. append(Object) và phương thức toString()

`append(Object)` chuyển đối tượng thành chuỗi thông qua `String.valueOf(Object)`:

```java
final class User {
    private final int id;

    User(int id) {
        this.id = id;
    }

    @Override
    public String toString() {
        return "User#" + id;
    }
}

User user = new User(27);
StringBuilder builder = new StringBuilder("owner=");
builder.append(user);

System.out.println(builder); // owner=User#27
```

Với object không null, `toString()` của object được gọi. Vì vậy:

- `toString()` có thể tạo chuỗi dài hoặc tốn chi phí.
- `toString()` có thể ném exception.
- `toString()` có thể đọc state mutable và tạo ra kết quả khác nhau theo thời điểm.
- Không nên dựa vào `toString()` mặc định của object cho format giao tiếp ổn định; format đó thường chứa tên lớp và hash-like identity.

Nếu object là null, `append(Object)` thêm chữ `"null"`:

```java
StringBuilder builder = new StringBuilder();
builder.append((Object) null);
System.out.println(builder); // null
```

Nếu cần format object theo quy tắc nghiệp vụ, chuyển đổi rõ ràng trước khi append thay vì để `toString()` mặc định quyết định output.

## 8. null và trường hợp append(null) mơ hồ

Nhiều overload nhận kiểu tham chiếu như `String`, `StringBuffer`, `CharSequence`, `char[]` và `Object`. Vì vậy lời gọi:

```java
StringBuilder builder = new StringBuilder();
builder.append(null); // Compile-time error: ambiguous
```

có thể không biên dịch do `null` có thể phù hợp với nhiều overload không có quan hệ kiểu con trực tiếp với nhau. Hãy chỉ rõ kiểu mà bạn muốn truyền:

```java
builder.append((String) null);       // nối "null"
builder.append((CharSequence) null); // nối "null"
builder.append((Object) null);       // nối "null"
```

Lưu ý rằng `char[]` có hành vi riêng: `append((char[]) null)` ném `NullPointerException`, vì overload mảng truy cập độ dài và phần tử mảng. Do đó, nếu dữ liệu có thể null, kiểm tra hoặc chuẩn hóa trước khi append:

```java
String value = findOptionalValue();
builder.append(value == null ? "" : value);
```

Chọn quy tắc rõ ràng: thêm `"null"`, thêm chuỗi rỗng, thêm placeholder hoặc từ chối dữ liệu. Không để hành vi null tình cờ của overload quyết định định dạng nghiệp vụ.

## 9. Nối nhiều thành phần trong vòng lặp

`append()` đặc biệt hữu ích khi xây dựng nội dung từng phần:

```java
String[] names = {"An", "Binh", "Chi"};
StringBuilder csv = new StringBuilder();

for (int i = 0; i < names.length; i++) {
    if (i > 0) {
        csv.append(',');
    }
    csv.append(names[i]);
}

String result = csv.toString();
// An,Binh,Chi
```

Builder được tái sử dụng trong vòng lặp, không phải tạo String trung gian mới cho toàn bộ kết quả sau mỗi phần tử. Với logic nối lặp lại, cách này thường giảm cấp phát và tránh chi phí sao chép tăng dần.

Nếu bài toán chỉ nối một vài giá trị trong một biểu thức, toán tử `+` thường dễ đọc và compiler/runtime hiện đại có thể tối ưu. Không cần thay mọi phép nối String đơn giản bằng builder. Hãy dùng builder khi cần nhiều bước append, vòng lặp hoặc tích lũy output có cấu trúc.

## 10. Capacity và mở rộng vùng đệm

`StringBuilder` lưu nội dung trong vùng đệm có capacity. Capacity là sức chứa hiện tại; length là số ký tự đang có:

```java
StringBuilder builder = new StringBuilder(128);
builder.append("header");

System.out.println(builder.length());   // 6
System.out.println(builder.capacity()); // ít nhất 128
```

Các phương thức liên quan:

| Phương thức | Ý nghĩa |
| --- | --- |
| `capacity()` | Sức chứa hiện tại của vùng đệm |
| `length()` | Số UTF-16 code unit hiện có |
| `ensureCapacity(minimum)` | Yêu cầu capacity tối thiểu |
| `setLength(newLength)` | Thay đổi độ dài; có thể cắt hoặc mở rộng nội dung |
| `trimToSize()` | Yêu cầu giảm capacity về gần length hiện tại |

Khi append vượt capacity, builder tự mở rộng. Nếu biết trước kích thước gần đúng, truyền initial capacity hoặc gọi `ensureCapacity()` để giảm số lần mở rộng và sao chép vùng đệm.

Không dựa vào công thức tăng capacity nội bộ cụ thể; đó là chi tiết implementation có thể thay đổi theo JDK. Chỉ dựa vào hợp đồng rằng capacity đủ để chứa nội dung và có thể tăng khi cần.

### 10.1. Tái sử dụng builder

Có thể xóa nội dung mà vẫn giữ capacity bằng `setLength(0)`:

```java
StringBuilder builder = new StringBuilder(256);

builder.append("first result");
String first = builder.toString();

builder.setLength(0);
builder.append("second result");
String second = builder.toString();
```

Cách này hữu ích khi một tác vụ tuần tự tạo nhiều kết quả có kích thước tương tự. Nếu builder từng chứa nội dung rất lớn, capacity lớn có thể được giữ lại lâu; cân nhắc tạo builder mới hoặc gọi `trimToSize()` khi có lý do đo đạc cụ thể.

## 11. append trả về builder: xây dựng biểu thức dễ đọc

Do mỗi overload trả về `StringBuilder`, có thể tạo chuỗi theo từng trường:

```java
StringBuilder line = new StringBuilder(80);
line.append("id=").append(1024)
    .append(", state=").append("READY")
    .append(", active=").append(true);

String output = line.toString();
```

Không nên tạo một biểu thức chain quá dài khi có điều kiện hoặc quy tắc nghiệp vụ phức tạp. Có thể chia thành các bước để dễ debug:

```java
StringBuilder line = new StringBuilder();
line.append("id=").append(id);

if (active) {
    line.append(", state=ACTIVE");
} else {
    line.append(", state=INACTIVE");
}
```

## 12. Thread safety và quyền sở hữu builder

`StringBuilder` không thread-safe. Nếu hai thread cùng append vào một instance, chúng có thể tranh chấp khi sửa vùng đệm và kết quả không có thứ tự được bảo đảm. Không dùng một builder mutable dùng chung như một cơ chế phối hợp thread.

Thiết kế thông thường:

- Mỗi method hoặc task sở hữu builder cục bộ.
- Mỗi worker tạo kết quả riêng rồi gửi `String` bất biến qua queue hoặc Future.
- Thread tổng hợp nối các kết quả sau khi nhận được.
- Nếu thật sự phải chia sẻ builder, bảo vệ toàn bộ chuỗi thao tác bằng cùng một lock; không chỉ khóa từng lời gọi riêng lẻ khi một bản ghi gồm nhiều append.

`StringBuffer` là lớp mutable có đồng bộ hóa ở các phương thức. Nó vẫn là API Java chuẩn, nhưng không cần chọn nó mặc định chỉ vì chương trình có nhiều thread. Trong nhiều trường hợp, builder riêng cho từng thread rồi hợp nhất kết quả sẽ rõ ràng và ít contention hơn. Đồng bộ từng method của `StringBuffer` cũng không tự làm một chuỗi nhiều lời gọi append trở thành giao dịch nguyên tử.

## 13. StringBuilder và StringBuffer

| Tiêu chí | `StringBuilder` | `StringBuffer` |
| --- | --- | --- |
| Mutable | Có | Có |
| Đồng bộ hóa nội tại | Không | Có |
| Thread-safe cho lời gọi đơn | Không | Các method được đồng bộ hóa |
| Hiệu năng trong một thread | Thường ít overhead hơn | Có overhead đồng bộ |
| Dùng trong code mới | Lựa chọn mặc định cho builder cục bộ | Khi cần semantics đồng bộ ở cấp method của buffer |

Không chia sẻ một `StringBuilder` giữa thread chỉ để tránh overhead của `StringBuffer`. Hãy chọn mô hình ownership phù hợp và đo hiệu năng trên workload thực tế.

## 14. Những lưu ý về hiệu năng và tính đúng đắn

- Đừng gọi `toString()` sau từng append trong vòng lặp nếu chỉ cần kết quả cuối; mỗi lần chuyển có thể tạo một String mới.
- Đừng nối object tùy ý nếu `toString()` có side effect, tốn chi phí hoặc chứa dữ liệu không nên log.
- Đừng dùng append số khi cần quy tắc hiển thị theo locale hoặc precision cố định.
- Đừng chia sẻ builder mutable giữa các thread mà không đồng bộ.
- Đừng giả định capacity tăng theo một công thức cố định giữa các phiên bản JDK.
- Nếu dữ liệu đến từ người dùng, vẫn phải xử lý escaping khi đưa chuỗi vào HTML, SQL, shell hoặc định dạng khác; `append()` không tự làm sạch đầu vào.
- Nếu nối nhiều dòng, thêm line separator phù hợp (`System.lineSeparator()` khi cần theo nền tảng) thay vì giả định append tự xuống dòng.

## 15. Ví dụ tổng hợp: tạo dòng log có cấu trúc

Ví dụ xây dựng một dòng log từ chuỗi, số nguyên, boolean và đối tượng:

```java
final class RequestInfo {
    private final String path;

    RequestInfo(String path) {
        this.path = path;
    }

    @Override
    public String toString() {
        return path;
    }
}

int requestId = 2048;
boolean successful = true;
RequestInfo request = new RequestInfo("/api/orders");

StringBuilder log = new StringBuilder(96);
log.append("requestId=").append(requestId)
   .append(", path=").append(request)
   .append(", success=").append(successful)
   .append(", status=").append(successful ? 200 : 500);

String logLine = log.toString();
```

Trong ví dụ:

- `append(int)` thêm request ID dưới dạng số thập phân.
- `append(Object)` gọi `RequestInfo.toString()` để lấy path.
- `append(boolean)` thêm `true` hoặc `false`.
- `append(int)` thêm status code.
- `toString()` tạo chuỗi kết quả bất biến để chuyển cho logger.

Trong hệ thống thật, ưu tiên logger có cấu trúc nếu cần truy vấn theo field; `StringBuilder` chỉ chịu trách nhiệm ghép văn bản, không thay thế chính sách logging hoặc che dữ liệu nhạy cảm.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `append(null)` trực tiếp | Compile-time ambiguity giữa nhiều overload | Ép kiểu rõ hoặc chuẩn hóa null |
| Nghĩ mọi overload đều xử lý null giống nhau | `char[]` null có thể ném NPE, String/Object null nối `"null"` | Kiểm tra hợp đồng overload |
| Nhầm offset/length với start/end | Nối sai đoạn mảng hoặc sequence | `char[]`: offset + len; `CharSequence`: start + end |
| Dùng `append(char)` cho code point ngoài BMP | Có thể chỉ thêm một nửa cặp surrogate | Dùng `appendCodePoint(int)` |
| Nghĩ `length()` là số ký tự người dùng nhìn thấy | UTF-16 code unit khác code point/grapheme | Chọn phép đếm phù hợp |
| Gọi `toString()` liên tục trong vòng lặp | Tạo nhiều String trung gian | Chuyển đổi một lần sau khi append xong |
| Dùng `append(double)` để định dạng tiền | Không kiểm soát locale/precision nghiệp vụ | Dùng Formatter hoặc API số phù hợp |
| Cho rằng append Object chỉ đọc field | `toString()` có thể tốn chi phí hoặc ném exception | Định nghĩa toString an toàn hoặc chuyển đổi tường minh |
| Dùng chung StringBuilder giữa các thread | Race condition và nội dung không xác định | Builder cục bộ hoặc đồng bộ toàn thao tác |
| Nghĩ capacity là length | Ước lượng bộ nhớ và điều kiện logic sai | Dùng `length()` cho nội dung, `capacity()` cho sức chứa |
| Cho rằng append tự thêm delimiter/newline | Output dính các trường | Nối delimiter rõ ràng |
| Dùng StringBuilder để làm sạch input | Không ngăn XSS, SQL injection hay shell injection | Escape/parameterize theo đích output |

## 17. Bài tập thực hành

### Bài 1 — Nối kiểu nguyên thủy

Tạo chuỗi `count=12, ready=true` bằng một `StringBuilder`, không dùng toán tử `+`.

**Đáp án:**

```java
StringBuilder builder = new StringBuilder();
builder.append("count=").append(12)
       .append(", ready=").append(true);
```

### Bài 2 — Chọn đoạn mảng

Cho `char[] data = {'J','a','v','a','5'}`. Nối ba ký tự bắt đầu ở offset 1.

**Đáp án:**

```java
builder.append(data, 1, 3); // ava
```

Tham số cuối là số ký tự cần nối, không phải chỉ số kết thúc.

### Bài 3 — Null overload

Vì sao `builder.append(null)` có thể không biên dịch? Làm sao nối chữ `"null"` có chủ đích?

**Đáp án:** nhiều overload nhận kiểu tham chiếu cùng phù hợp với null literal. Chọn rõ kiểu, ví dụ `builder.append((String) null)`, hoặc nối chuỗi placeholder tường minh.

### Bài 4 — Unicode supplementary character

Muốn thêm code point `0x1F600`, nên dùng `append(char)` hay `appendCodePoint(int)`?

**Đáp án:** dùng `appendCodePoint(0x1F600)` vì code point này cần hai UTF-16 code unit.

### Bài 5 — Object

`append(user)` gọi phương thức nào khi `user` không null?

**Đáp án:** chuyển đổi qua `String.valueOf(Object)`, phương thức này gọi `user.toString()`. Nếu object null, kết quả là chữ `"null"`.

### Bài 6 — Capacity

Builder có capacity 100 và length 20. Điều gì xảy ra khi append thêm 90 ký tự?

**Đáp án:** builder tự mở rộng capacity đủ để chứa nội dung mới. Không được phụ thuộc vào công thức tăng capacity nội bộ cụ thể.

### Bài 7 — Chia sẻ giữa thread

Hai worker cùng append vào một `StringBuilder`. Cách tổ chức nào rõ ràng hơn?

**Đáp án:** mỗi worker dùng builder riêng, chuyển kết quả String qua Future/queue rồi thread tổng hợp nối lại. Nếu phải chia sẻ một builder, bảo vệ toàn bộ thao tác bằng cùng một lock.

## Ghi nhớ

- `StringBuilder` là chuỗi mutable; `append()` nối vào cuối và trả về chính builder để chain.
- Chọn overload theo dữ liệu: String, CharSequence, char array, char, code point, primitive hoặc Object.
- `append(char[])` dùng offset và length; `append(CharSequence, start, end)` dùng khoảng nửa mở.
- `appendCodePoint()` xử lý code point ngoài BMP; `append(char)` chỉ thêm một UTF-16 code unit.
- `append(Object)` chuyển qua `String.valueOf(Object)` và gọi `toString()` khi object khác null.
- `append(null)` có thể mơ hồ khi biên dịch; chỉ rõ kiểu hoặc chuẩn hóa null. `char[]` null có hành vi khác String/Object null.
- Dùng builder cho nhiều bước nối hoặc vòng lặp; không cần thay mọi phép nối String đơn giản.
- Capacity là sức chứa, length là số UTF-16 code unit hiện có; builder tự mở rộng khi cần.
- `StringBuilder` không thread-safe; ưu tiên builder cục bộ và hợp nhất String bất biến giữa các thread.
- Dùng Formatter khi cần precision, grouping hoặc locale; append chỉ ghép ký tự, không tự định dạng theo locale.
