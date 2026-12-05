# Chuyển kết quả sang String

## 1. Vì sao cần chuyển StringBuilder sang String?

`StringBuilder` phù hợp khi chương trình cần xây dựng văn bản qua nhiều thao tác `append()`, `insert()`, `delete()` hoặc `replace()`. Đối tượng này có thể thay đổi nội dung tại chỗ, nên tránh tạo một chuỗi mới cho mỗi lần nối.

`StringBuilder` được bổ sung trong Java 5 và vẫn là API chuẩn được dùng trong Java hiện đại. Bài này tập trung vào cách xuất nội dung builder thành String và chọn đúng thời điểm thực hiện chuyển đổi.

Sau khi hoàn tất việc xây dựng, nhiều API hoặc thành phần nghiệp vụ cần nhận một `String` ổn định: trả kết quả từ method, lưu vào model bất biến, làm key, truyền cho API chỉ nhận String hoặc ghi vào định dạng yêu cầu String.

Phương thức chuẩn để chuyển nội dung hiện tại của StringBuilder thành String là:

```java
String result = builder.toString();
```

Đây là bước chuyển từ vùng dữ liệu còn thay đổi sang một giá trị chuỗi bất biến. Nên thực hiện tại ranh giới mà ứng dụng cần một String, thay vì chuyển đổi sau mỗi lần append.

## 2. toString() tạo biểu diễn String của nội dung hiện tại

`StringBuilder.toString()` trả về một String biểu diễn chuỗi ký tự hiện có trong builder tại thời điểm gọi.

```java
StringBuilder builder = new StringBuilder();
builder.append("Java");
builder.append(" ");
builder.append("modern");

String result = builder.toString();

System.out.println(result); // Java modern
```

Kết quả có kiểu `String`, vì vậy có thể gán cho biến String, trả về từ method hoặc truyền tới API nhận String.

Điểm quan trọng về semantics:

- String kết quả không phải một view có thể thay đổi theo builder.
- Các thay đổi builder sau đó không làm thay đổi String đã nhận.
- Builder vẫn có thể tiếp tục được sửa độc lập.
- Nội dung được giữ nguyên theo chuỗi ký tự tại thời điểm chuyển đổi.

Không cần gọi một constructor String khác sau `toString()`. Kết quả đã là String.

## 3. String kết quả là snapshot bất biến

Ví dụ sau cho thấy builder và String kết quả có vòng đời nội dung độc lập:

```java
StringBuilder builder = new StringBuilder("draft");

String snapshot = builder.toString();

builder.append("-updated");

System.out.println(builder);  // draft-updated
System.out.println(snapshot); // draft
```

`snapshot` giữ nguyên nội dung đã chuyển đổi. `builder` tiếp tục nhận thay đổi.

Đây là lý do chuyển sang String hữu ích khi cần:

- Lưu kết quả tại một thời điểm.
- Trả dữ liệu ra khỏi component đang xây dựng chuỗi.
- Chia sẻ nội dung sau khi hoàn tất xây dựng.
- Dùng văn bản làm key hoặc giá trị trong cấu trúc dữ liệu.
- Đảm bảo dữ liệu đã xuất bản không bị thay đổi bởi các lần append tiếp theo.

Snapshot chỉ ổn định sau khi được tạo. Nếu nhiều thread cùng sửa builder trong lúc `toString()` chạy, kết quả không có bảo đảm đồng bộ; cần phối hợp truy cập trước khi chuyển đổi.

## 4. Chuyển đổi ở thời điểm trả kết quả từ method

Một method có thể dùng StringBuilder nội bộ để ghép nhiều phần, sau đó trả về String:

```java
public static String createSummary(String name, int score) {
    StringBuilder builder = new StringBuilder();

    builder.append("Name: ")
           .append(name)
           .append(", score: ")
           .append(score);

    return builder.toString();
}
```

Caller nhận một String mà không cần biết method đã xây dựng nó như thế nào.

Cách này giúp đóng gói chi tiết xây dựng văn bản:

- Bên trong method, dùng builder để cập nhật nội dung hiệu quả.
- Ở API boundary, trả về kiểu String bất biến.
- Caller có thể lưu, so sánh, truyền hoặc chia sẻ kết quả.

Nếu method chỉ nối một vài chuỗi đơn giản, không nhất thiết phải tạo StringBuilder thủ công. Dùng builder khi có nhiều bước xây dựng, vòng lặp hoặc logic định dạng cần tích lũy nội dung.

## 5. Chuyển đổi trước khi truyền vào API chỉ nhận String

Không phải API nào cũng nhận `CharSequence`. Một số API khai báo tham số cụ thể là String.

```java
import java.nio.file.Path;
import java.nio.file.Paths;

StringBuilder builder = new StringBuilder();
builder.append("report-");
builder.append(2026);

String fileName = builder.toString();

Path path = Paths.get(fileName);
```

Trong ví dụ, kết quả được chuyển thành String trước khi truyền cho API cần kiểu chuỗi cụ thể.

Một ví dụ khác:

```java
import java.net.URI;

StringBuilder endpoint = new StringBuilder("https://example.com");

URI uri = URI.create(endpoint.toString());
```

Nếu API chỉ nhận String, `toString()` là chuyển đổi rõ ràng và dễ đọc. Tránh tạo String trung gian ở những vị trí mà API đã nhận CharSequence trực tiếp.

## 6. Không phải lúc nào cũng cần chuyển sang String: StringBuilder là CharSequence

`StringBuilder` triển khai interface `CharSequence`. Nhiều API nhận CharSequence có thể sử dụng builder trực tiếp mà không cần tạo String trung gian.

Ví dụ với regex:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

StringBuilder input = new StringBuilder("user-2048");

Pattern pattern = Pattern.compile("user-[0-9]+");
Matcher matcher = pattern.matcher(input);

if (matcher.matches()) {
    System.out.println("valid");
}
```

`Pattern.matcher(CharSequence)` nhận CharSequence nên StringBuilder được truyền trực tiếp.

Một ví dụ với Writer:

```java
import java.io.StringWriter;

StringBuilder builder = new StringBuilder("line one");
builder.append(System.lineSeparator()).append("line two");

try (StringWriter writer = new StringWriter()) {
    writer.append(builder);
    String output = writer.toString();
}
```

`Appendable.append(CharSequence)` và các API kế thừa phù hợp cho phép ghi trực tiếp nội dung builder.

Quy tắc lựa chọn:

- Tham số yêu cầu String: gọi `toString()`.
- Tham số nhận CharSequence: có thể truyền builder trực tiếp nếu API không cần snapshot riêng.
- API giữ tham chiếu CharSequence để sử dụng về sau: không sửa builder trong thời gian API còn sử dụng tham chiếu đó, hoặc truyền snapshot String để ổn định nội dung.

## 7. Phân biệt String và CharSequence ở ranh giới API

`String` là kiểu chuỗi bất biến. `CharSequence` là abstraction cho một chuỗi ký tự mà nội dung có thể đến từ nhiều kiểu khác nhau.

| Kiểu | Có thể thay đổi nội dung? | Có thể truyền vào tham số CharSequence? |
|---|---:|---:|
| `String` | Không | Có |
| `StringBuilder` | Có | Có |
| `StringBuffer` | Có | Có |
| `CharBuffer` | Tùy trạng thái buffer | Có |

Nếu API chỉ đọc ngay nội dung trong lời gọi và chấp nhận CharSequence, truyền builder có thể tránh bước chuyển đổi.

Nếu API cần giữ nội dung ổn định, lưu lâu dài hoặc đưa qua nhiều tầng xử lý, String thường là lựa chọn rõ ràng hơn. Hãy đọc hợp đồng API để biết nó có giữ tham chiếu hay chỉ tiêu thụ nội dung ngay.

## 8. String.valueOf() và Objects.toString()

Có thể chuyển một đối tượng thành chuỗi qua các API tiện ích:

```java
import java.util.Objects;

StringBuilder builder = new StringBuilder("ready");

String first = builder.toString();
String second = String.valueOf(builder);
String third = Objects.toString(builder);

System.out.println(first);
System.out.println(second);
System.out.println(third);
```

Với một StringBuilder khác null, cả ba cách trên đều cho biểu diễn văn bản tương ứng.

Khác biệt quan trọng xuất hiện khi tham chiếu builder là null:

```java
import java.util.Objects;

StringBuilder builder = null;

// builder.toString();          // NullPointerException
String a = String.valueOf(builder); // "null"
String b = Objects.toString(builder); // "null"
String c = Objects.toString(builder, ""); // ""
```

`toString()` là lời gọi instance nên không thể gọi trên null. `String.valueOf(Object)` và `Objects.toString(Object)` xử lý null bằng cách trả về chuỗi `"null"`. Overload có giá trị mặc định cho phép chọn cách biểu diễn null theo nhu cầu.

Không dùng các hàm tiện ích này để che giấu một builder null ngoài dự kiến. Nếu builder bắt buộc phải tồn tại, hãy kiểm tra và báo lỗi tại nơi nhận dữ liệu.

## 9. StringBuilder rỗng chuyển thành String rỗng

Nếu builder không chứa ký tự nào, `toString()` trả về chuỗi rỗng:

```java
StringBuilder builder = new StringBuilder();

String result = builder.toString();

System.out.println(result.isEmpty()); // true
System.out.println(result.length());  // 0
```

Không nhầm chuỗi rỗng với null:

- Chuỗi rỗng là một String hợp lệ có length bằng 0.
- null nghĩa là không có tham chiếu tới String.
- Builder rỗng vẫn là một đối tượng StringBuilder hợp lệ.

Khi API nghiệp vụ phân biệt “không có nội dung” với “không có giá trị”, hãy áp dụng quy ước rõ ràng: trả chuỗi rỗng, null hoặc một kiểu kết quả biểu đạt trạng thái riêng.

## 10. Chỉ chuyển đổi một lần sau khi hoàn tất xây dựng

Không nên gọi `toString()` lặp lại trong vòng lặp nếu mục đích chỉ là lấy kết quả cuối cùng.

Cách kém hiệu quả:

```java
StringBuilder builder = new StringBuilder();

for (int i = 0; i < 1000; i++) {
    builder.append(i).append(',');
    System.out.println(builder.toString());
}
```

Mỗi vòng lặp tạo một biểu diễn String của toàn bộ nội dung hiện tại. Khi builder ngày càng dài, tổng lượng dữ liệu phải chuyển đổi tăng nhanh.

Nếu chỉ cần kết quả cuối:

```java
StringBuilder builder = new StringBuilder();

for (int i = 0; i < 1000; i++) {
    builder.append(i).append(',');
}

String result = builder.toString();
System.out.println(result);
```

Nếu cần log từng bước, cân nhắc log phần tử vừa thêm, hoặc chỉ tạo snapshot ở những điểm thực sự cần quan sát. Đừng chuyển toàn bộ builder thành String ở mọi vòng lặp khi không cần.

Chi phí cụ thể phụ thuộc độ dài, JDK và cách dùng. Về nguyên tắc, việc tạo biểu diễn String cho toàn bộ nội dung thường tốn thời gian và bộ nhớ tỷ lệ theo lượng ký tự cần biểu diễn.

## 11. Chuyển đổi không làm mất builder và không thay đổi builder

`toString()` không phải thao tác chuyển quyền sở hữu hay biến đổi builder thành String. Nó trả về một giá trị String; builder vẫn tồn tại.

```java
StringBuilder builder = new StringBuilder("header");

String header = builder.toString();

builder.setLength(0);
builder.append("body");

String body = builder.toString();

System.out.println(header); // header
System.out.println(body);   // body
```

Có thể tái sử dụng builder sau khi đã lấy snapshot, nhưng hãy cân nhắc lifetime và mục đích sử dụng của snapshot cũ.

Nếu một builder chỉ được dùng để tạo một kết quả, thường nên để builder kết thúc vòng đời sau khi chuyển đổi. Nếu tái sử dụng builder trong vòng lặp, đảm bảo không còn consumer nào giữ tham chiếu tới builder cần nội dung cũ.

## 12. StringBuilder.toString() và StringBuilder.substring()

Nếu cần toàn bộ nội dung, dùng `toString()`. Nếu chỉ cần một đoạn, dùng `substring(start, end)`:

```java
StringBuilder builder = new StringBuilder("prefix:payload");

String all = builder.toString();
String payload = builder.substring(7);

System.out.println(all);     // prefix:payload
System.out.println(payload); // payload
```

`substring()` trả về String cho đoạn được chọn. Không cần chuyển toàn bộ builder sang String rồi mới cắt nếu chỉ cần một vùng.

Chỉ số start/end tuân theo quy tắc chỉ số ký tự của StringBuilder: start được tính, end không được tính. Chỉ số nằm ngoài phạm vi hợp lệ sẽ gây `StringIndexOutOfBoundsException`.

## 13. getChars() khi đích cần char[]

Một số API hoặc thuật toán làm việc trực tiếp với mảng ký tự. Khi đó có thể dùng `getChars()` thay vì chuyển qua String rồi lấy char array:

```java
StringBuilder builder = new StringBuilder("hello");

char[] destination = new char[5];
builder.getChars(0, builder.length(), destination, 0);

System.out.println(new String(destination));
```

`getChars(srcBegin, srcEnd, dst, dstBegin)` sao chép đoạn ký tự từ builder sang mảng đích. Nó không trả về String.

So sánh:

| Mục tiêu | Cách phù hợp |
|---|---|
| Cần giá trị chuỗi bất biến | `toString()` |
| Cần một đoạn dưới dạng String | `substring()` |
| Cần dữ liệu trong char array | `getChars()` |
| API nhận CharSequence và đọc ngay | Truyền builder trực tiếp |

Không tạo String chỉ để ngay sau đó chuyển nó thành char array nếu API có thể nhận dữ liệu ký tự theo cách khác phù hợp hơn.

## 14. Chuyển StringBuilder thành byte[] cần charset

`toString()` chuyển builder thành String, không chuyển trực tiếp thành byte array. Khi cần byte để ghi file, gửi mạng hoặc tính checksum, phải mã hóa ký tự theo charset.

```java
import java.nio.charset.StandardCharsets;

StringBuilder builder = new StringBuilder("Xin chao");

String text = builder.toString();
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
```

Charset quyết định cách ánh xạ ký tự thành byte. Nên chỉ định rõ UTF-8 hoặc charset được giao thức/file yêu cầu thay vì phụ thuộc charset mặc định.

Không nhầm:

- `toString()`: chuỗi ký tự → String.
- `getBytes(charset)`: String → byte array theo charset.
- Hai bước trên có mục đích và kiểu kết quả khác nhau.

Nếu dữ liệu có yêu cầu mã hóa nghiêm ngặt, hãy xử lý lỗi malformed/unmappable input theo hợp đồng CharsetEncoder thay vì dựa vào hành vi thay thế mặc định của `String.getBytes()`.

## 15. Ghi ra Writer mà không cần String trung gian

`Writer` triển khai `Appendable` và có thể nhận CharSequence. Vì StringBuilder cũng là CharSequence, có thể ghi trực tiếp:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class WriteBuilder {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("report.txt");

        StringBuilder builder = new StringBuilder();
        builder.append("Report").append(System.lineSeparator());
        builder.append("Status: ready");

        try (BufferedWriter writer =
                     Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
            writer.append(builder);
        }
    }
}
```

Ở đây không cần tạo String trung gian chỉ để truyền vào Writer. Writer ghi chuỗi ký tự qua giao diện CharSequence.

Nếu API chỉ nhận String, hãy chuyển đổi tại đúng ranh giới đó. Nếu API nhận Appendable/CharSequence, cân nhắc truyền builder trực tiếp.

## 16. Ghi file bằng API nhận CharSequence

`Files.writeString()` được bổ sung từ Java 11 và nhận `CharSequence`, vì vậy có thể truyền StringBuilder trực tiếp mà không cần gọi `toString()`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class WriteStringResult {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("report.txt");

        StringBuilder builder = new StringBuilder();
        builder.append("Report").append(System.lineSeparator());
        builder.append("Status: ready");

        Files.writeString(path, builder, StandardCharsets.UTF_8);
    }
}
```

Đây là ví dụ cho thấy không nên chuyển đổi máy móc. Hãy kiểm tra kiểu tham số của API cụ thể: nếu nhận CharSequence, có thể truyền builder trực tiếp; nếu nhận String hoặc cần snapshot bất biến, hãy gọi `toString()`.

## 17. Dùng String làm giá trị trong collection và map

String thường phù hợp làm key hoặc giá trị bất biến trong collection. Không nên dùng một builder làm key nếu mục tiêu là so sánh key theo nội dung văn bản.

```java
import java.util.HashMap;
import java.util.Map;

StringBuilder builder = new StringBuilder("user-1");
String key = builder.toString();

Map<String, String> users = new HashMap<>();
users.put(key, "Lan");

builder.append("-changed");

System.out.println(users.get("user-1")); // Lan
```

Key String giữ nguyên nội dung và hash code sau khi được đưa vào map. `StringBuilder` không triển khai equality/hash code theo nội dung; nó dùng identity semantics kế thừa từ Object. Vì vậy, một builder khác có cùng ký tự không được xem là key bằng nhau trong HashMap. Chuyển nội dung thành String trước khi lưu sẽ cho semantics key theo giá trị văn bản.

Nếu dùng builder làm key trực tiếp, tra cứu bằng một builder khác có cùng nội dung sẽ không khớp vì hai object khác identity. Dù nội dung builder thay đổi, hash code kế thừa từ Object không biến thành hash theo nội dung. Dùng String snapshot khi cần key so sánh theo văn bản.

Ví dụ minh họa identity semantics:

```java
Map<StringBuilder, String> builderKeys = new HashMap<>();
builderKeys.put(new StringBuilder("user-1"), "Lan");

String value = builderKeys.get(new StringBuilder("user-1"));
System.out.println(value); // null: hai builder khác identity
```

## 18. StringBuilder không thread-safe: chuyển đổi cũng cần phối hợp

`StringBuilder` không đồng bộ hóa các thao tác của nó. Nếu nhiều thread cùng đọc và sửa một builder mà không có synchronization, ứng dụng có data race.

Không nên giả định `toString()` tự tạo snapshot nhất quán khi thread khác đang append, delete hoặc setLength.

Ví dụ thiết kế an toàn hơn là để một thread sở hữu builder và chỉ công bố String sau khi hoàn tất:

```java
public static String buildMessage() {
    StringBuilder builder = new StringBuilder();

    builder.append("task=");
    builder.append("completed");

    return builder.toString();
}
```

Nếu bắt buộc chia sẻ builder, đồng bộ cả thao tác cập nhật và chuyển đổi trên cùng lock:

```java
public final class SharedBuilder {
    private final Object lock = new Object();
    private final StringBuilder shared = new StringBuilder();

    public void appendPart(String part) {
        synchronized (lock) {
            shared.append(part);
        }
    }

    public String snapshot() {
        synchronized (lock) {
            return shared.toString();
        }
    }
}
```

Cách tốt hơn trong nhiều thiết kế là không chia sẻ builder mutable; mỗi thread tạo builder riêng rồi công bố String bất biến.

## 19. StringBuffer có thay thế cho StringBuilder khi cần chia sẻ?

`StringBuffer` là chuỗi mutable có đồng bộ hóa ở các thao tác của nó. `StringBuilder` không đồng bộ hóa và thường phù hợp khi builder chỉ thuộc một thread.

Tuy nhiên, không nên suy luận rằng dùng StringBuffer sẽ làm mọi chuỗi thao tác nghiệp vụ tự động nguyên tử. Một chuỗi nhiều lời gọi như kiểm tra length rồi append vẫn có thể cần đồng bộ ngoài để bảo đảm logic tổng thể.

| Nhu cầu | Lựa chọn |
|---|---|
| Xây chuỗi cục bộ trong một method/thread | StringBuilder |
| Cần một giá trị kết quả ổn định để chia sẻ | Chuyển sang String sau khi hoàn tất |
| Có một mutable buffer được chia sẻ và cần đồng bộ ở từng thao tác | Có thể dùng StringBuffer hoặc lock ngoài |
| Cần cập nhật nhiều bước như một transaction | Đồng bộ toàn bộ chuỗi thao tác bằng lock phù hợp |

StringBuffer vẫn là API Java hợp lệ. Khi thiết kế mới, ưu tiên ownership rõ ràng và String bất biến ở ranh giới chia sẻ thay vì dùng một mutable buffer chung nếu không cần.

## 20. Chi phí và bộ nhớ khi chuyển đổi

Chuyển builder sang String thường cần tạo biểu diễn String cho nội dung hiện tại. Với chuỗi dài, đây có thể là thao tác đáng kể về thời gian và bộ nhớ.

Một số nguyên tắc:

- Chỉ chuyển đổi khi cần giá trị String.
- Tránh gọi toString trong mỗi vòng lặp nếu chỉ cần kết quả cuối.
- Không tạo String rồi lại tạo thêm String khác bằng `new String(result)` nếu không có lý do.
- Nếu API nhận CharSequence, cân nhắc truyền builder trực tiếp khi vòng đời tham chiếu an toàn.
- Nếu cần giữ snapshot lâu dài, String là kiểu phù hợp.
- Đừng giữ nhiều snapshot lớn không cần thiết nếu ứng dụng xử lý nội dung rất dài.

Độ phức tạp và cách lưu trữ cụ thể là chi tiết implementation của JDK; không dựa vào giả định zero-copy hoặc một layout bộ nhớ cụ thể. Hãy đo bằng workload thực tế nếu chuyển đổi nằm trên đường xử lý nóng.

## 21. Dùng StringBuilder.toString() trong logging và formatting

Nhiều API logging hoặc formatting có thể nhận Object và gọi biểu diễn chuỗi của đối tượng. Có thể truyền builder trực tiếp nếu API chỉ cần nội dung tại thời điểm lời gọi.

```java
// logger là instance của logging framework đã được cấu hình.
StringBuilder message = new StringBuilder("user=");
message.append("lan");

logger.info("{}", message);
```

Tuy nhiên, nếu logger xử lý bất đồng bộ và giữ tham chiếu Object để định dạng sau, việc sửa builder sau lời gọi có thể khiến nội dung quan sát không còn là snapshot tại thời điểm log.

Để bảo đảm thông điệp ổn định, chuyển đổi trước:

```java
String messageSnapshot = message.toString();
logger.info("{}", messageSnapshot);
```

Hành vi cụ thể phụ thuộc logging framework và cấu hình synchronous/asynchronous. Khi cần snapshot chính xác, truyền String bất biến.

Tương tự, với `String.format()` hoặc Formatter, có thể truyền builder như Object cho conversion phù hợp, nhưng chuyển thành String trước nếu cần cố định nội dung hoặc tái sử dụng kết quả ở nhiều nơi.

## 22. Không tạo String trung gian không cần thiết

Một số cách viết làm ý định chuyển đổi kém rõ ràng:

```java
StringBuilder builder = new StringBuilder("result=");
builder.append(42);

String a = builder.toString();
String b = new String(builder.toString());
String c = builder + "";
```

`a` là kết quả cần thiết. `b` tạo một String khác từ String đã có mà thường không mang lại lợi ích. `c` dựa vào phép nối chuỗi để ép biểu diễn và làm code khó diễn đạt mục đích.

Hãy dùng `builder.toString()` khi thật sự cần String. Nếu API nhận CharSequence, truyền builder trực tiếp; nếu API yêu cầu String, chuyển đổi một lần và đặt tên biến theo ý nghĩa nghiệp vụ.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ String kết quả thay đổi theo builder | Dữ liệu snapshot bị hiểu sai | String độc lập và bất biến sau khi tạo |
| Gọi toString() trong mỗi vòng lặp | Tạo nhiều snapshot và tăng chi phí | Chuyển một lần sau khi xây xong |
| Gọi toString() trên builder null | NullPointerException | Kiểm tra null hoặc dùng String.valueOf/Objects.toString khi semantics null phù hợp |
| Dùng new String(builder.toString()) | Tạo đối tượng dư thừa | Dùng trực tiếp toString() |
| Chuyển sang String dù API nhận CharSequence | Tạo bản sao không cần thiết | Truyền builder trực tiếp nếu lifecycle an toàn |
| Truyền builder mutable cho API giữ tham chiếu | Consumer có thể quan sát nội dung bị đổi | Truyền snapshot String |
| Chia sẻ builder giữa nhiều thread | Data race và kết quả không nhất quán | Thread confinement hoặc đồng bộ cả đọc/ghi |
| Dùng builder làm map key theo kỳ vọng value equality | StringBuilder dùng identity equality, không phải equality theo nội dung | Dùng String snapshot làm key |
| Nghĩ toString() mã hóa thành byte | Nhầm ký tự với byte | Dùng getBytes(charset) hoặc CharsetEncoder |
| Nghĩ mọi API file yêu cầu String | Chuyển đổi không cần thiết | Kiểm tra API có nhận CharSequence không |
| Không quy định charset khi tạo byte | Kết quả phụ thuộc môi trường | Dùng charset rõ ràng như UTF-8 |
| Log builder mutable qua logger bất đồng bộ | Nội dung log có thể bị thay đổi trước khi format | Tạo String snapshot trước khi log |

## 24. Bài thực hành

**Bối cảnh:** Một dịch vụ tạo báo cáo từ nhiều phần dữ liệu. Builder được dùng để ghép nội dung; kết quả phải trả về cho caller, ghi file và lưu làm giá trị trong map.

### Bài A — Chuyển đổi cơ bản

1. Tạo StringBuilder và append nhiều trường.
2. Gọi toString để nhận String.
3. Sửa builder sau khi chuyển đổi.
4. Xác minh String cũ không thay đổi.
5. Thử với builder rỗng.

### Bài B — Chuyển đổi ở API boundary

1. Viết method trả về String nhưng xây dựng bằng StringBuilder.
2. Truyền kết quả vào method chỉ nhận String.
3. Truyền builder trực tiếp vào API nhận CharSequence.
4. So sánh số lần chuyển đổi và độ rõ của code.
5. Xác định nơi cần snapshot bất biến.

### Bài C — Chuyển đổi và mã hóa

1. Xây chuỗi có ký tự tiếng Việt.
2. Chuyển thành String.
3. Mã hóa bằng UTF-8 thành byte[].
4. Giải mã lại bằng cùng charset.
5. Kiểm tra dữ liệu không bị phụ thuộc charset mặc định.

### Bài D — Snapshot và đa luồng

1. Tạo builder thuộc một thread.
2. Tạo snapshot String rồi công bố cho thread khác.
3. Thử sửa builder sau khi công bố.
4. Xác minh String không đổi.
5. Thiết kế biến thể chia sẻ builder với lock và giải thích vì sao phải đồng bộ cả đọc lẫn ghi.

### Bài E — Hiệu năng và collection

1. Tạo builder dài bằng vòng lặp.
2. So sánh chuyển đổi một lần với chuyển đổi mỗi vòng.
3. Dùng String snapshot làm key của HashMap.
4. Thử thay đổi builder sau khi tạo key.
5. Đo thời gian/bộ nhớ trên workload đại diện nếu conversion là điểm nóng.

**Tiêu chí hoàn thành:** giải thích được semantics snapshot của toString, chọn đúng thời điểm chuyển đổi, phân biệt String với CharSequence, xử lý null/charset/thread safety và tránh tạo String trung gian không cần thiết.

## 25. Ghi nhớ trọng tâm

- `StringBuilder.toString()` trả về String biểu diễn nội dung hiện tại của builder.
- String kết quả là giá trị bất biến độc lập với các thay đổi builder về sau.
- Dùng toString khi trả kết quả hoặc truyền vào API yêu cầu String.
- StringBuilder triển khai CharSequence; API nhận CharSequence có thể dùng builder trực tiếp nếu không cần snapshot.
- Chuyển đổi một lần sau khi hoàn tất xây dựng; tránh toString lặp trong vòng lặp.
- String.valueOf(Object) và Objects.toString xử lý null khác với lời gọi instance toString.
- `substring()` trả về String cho một đoạn; `getChars()` sao chép sang char array.
- toString không mã hóa thành byte; dùng charset rõ ràng khi cần byte[].
- Writer/Appendable có thể nhận CharSequence nên không nhất thiết cần String trung gian.
- StringBuilder không thread-safe; đồng bộ cả mutation và snapshot nếu buộc phải chia sẻ.
- Dùng String bất biến làm key hoặc dữ liệu được chia sẻ lâu dài.
- Không dựa vào chi tiết copy/zero-copy nội bộ của JDK; tối ưu theo hợp đồng API và đo workload thật.

### Tài liệu tham khảo chuẩn

- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html)
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [Java SE API — CharSequence](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html)
- [Java SE API — Appendable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Appendable.html)
- [Java SE API — Writer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Writer.html)
- [Java SE API — StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE API — Objects.toString](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#toString(java.lang.Object))
