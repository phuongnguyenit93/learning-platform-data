# JSON, văn bản, dữ liệu nhị phân và bảng mã ký tự

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client tin cậy phải chuyển dữ liệu ứng dụng thành **chuỗi byte chính xác** trước khi gửi request. Chọn đúng HTTP method, URI, header, timeout và connection pool vẫn chưa đủ nếu client mã hóa sai tiếng Việt, biến một đối tượng thành chuỗi JSON không hợp lệ, hoặc đọc file nhị phân như văn bản.

Bài học thuộc chương **Yêu cầu HTTP**, tập trung vào bốn khái niệm liên quan chặt chẽ: **JSON**, **văn bản thuần**, **dữ liệu nhị phân** và **bảng mã ký tự (character encoding)**. Từ đó, ta thực hành gửi payload bằng **JDK HttpClient, Spring RestClient và Spring WebClient**, kiểm tra response và xử lý tình huống mạng bất thường.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt *kiểu nội dung* (`media type`), *bảng mã ký tự* (`charset`), *nén nội dung* (`Content-Encoding`) và *đóng khung truyền tải*.
2. Chọn đúng `Content-Type`, `Accept` và body cho JSON, văn bản, file nhị phân và multipart.
3. Giải thích mối quan hệ giữa `String` Java, Unicode, UTF-8, số ký tự, số byte và `Content-Length`.
4. Tạo JSON từ đối tượng bằng serializer để tránh tự nối chuỗi, escaping sai hoặc lộ dữ liệu.
5. Gửi văn bản với charset rõ ràng; gửi file nhị phân bằng byte hoặc stream mà không làm hỏng nội dung.
6. Hiểu cách message converter/codec của Spring ảnh hưởng đến payload thực tế.
7. Kiểm thử cả **body bytes** lẫn HTTP headers và xây chính sách hợp lý cho kích thước, timeout, streaming và retry.

## 2. HTTP mang byte, còn ứng dụng làm việc với kiểu dữ liệu

Xét API tạo đơn hàng:

~~~http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Accept: application/json

{"sku":"CA-PHE","note":"Cà phê sữa","quantity":2}
~~~

Phần cuối được hiển thị thành chữ để người đọc hiểu, nhưng ở cấp truyền tải nó là **byte sequence**. Ứng dụng phải quyết định:

- Đối tượng `OrderDraft` được chuyển thành JSON ra sao.
- Các ký tự tiếng Việt được mã hóa thành byte theo bảng mã nào.
- Header `Content-Type` có mô tả đúng body thực tế hay không.
- Server phải hiểu body theo định dạng nào và giới hạn kích thước bao nhiêu.
- Khi server trả lỗi, body phản hồi là JSON, văn bản hay bytes không có cấu trúc.

Một luồng dữ liệu đơn giản:

~~~mermaid
flowchart LR
  A["Đối tượng / String / File"] --> B["Serializer / Text encoder / Byte reader"]
  B --> C["Byte sequence của request body"]
  D["Content-Type và Content-Encoding"] --> E["HTTP client / transport"]
  C --> E
  E --> F["Dịch vụ bên ngoài"]
  F --> G["Response status + headers + bytes"]
  G --> H["Decoder phù hợp và xử lý lỗi"]
~~~

Điểm quan trọng: **`Content-Type` không tự chuyển đổi dữ liệu**. Nếu gắn header `application/json` lên một body chưa được chuyển thành JSON hợp lệ, server vẫn nhận dữ liệu sai. Header mô tả nội dung; serializer hoặc byte encoder thực sự tạo nội dung.

### 2.1. Bốn lớp dễ bị nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ | Điều không có nghĩa |
| --- | --- | --- | --- |
| **Media type** | Body là loại dữ liệu gì? | `application/json`, `text/plain`, `application/pdf` | Không quy định HTTP method, không phải bảng mã |
| **Charset** | Text được chuyển từ ký tự thành byte thế nào? | `UTF-8`, `ISO-8859-1`, `UTF-16` | Không chuyển plain text thành JSON hoặc PDF |
| **Content-Encoding** | Body representation có được nén/mã hóa nội dung không? | `gzip`, `br` nếu hai phía hỗ trợ | Không phải bảng mã ký tự; không giống HTTPS/TLS |
| **HTTP framing/transport** | Dữ liệu được phân đoạn và truyền thế nào? | HTTP/1.1 chunked; HTTP/2 DATA frames | Không làm thay đổi định dạng JSON/text gốc |

Header **`Content-Type`** mô tả body **được gửi đi**; header **`Accept`** cho biết định dạng response mà client muốn nhận. Ví dụ:

~~~http
Content-Type: application/json
Accept: application/problem+json, application/json
~~~

Hai header có vai trò khác nhau. Một client gửi JSON vẫn có thể mong nhận PDF hoặc text; còn API thông dụng trả JSON sẽ thường có `Accept: application/json`. Nếu server từ chối kiểu request body, thường là **415 Unsupported Media Type**; nếu không thể cung cấp representation mà client chấp nhận, có thể là **406 Not Acceptable**. Chúng khác lỗi JSON không parse được (thường 400) hoặc lỗi xác thực dữ liệu (có thể 400/422 tùy hợp đồng).

### 2.2. Chọn media type theo nội dung thực tế

| Dữ liệu cần gửi | `Content-Type` thường dùng | Nội dung body | Lưu ý |
| --- | --- | --- | --- |
| Đối tượng/collection JSON | `application/json` | JSON đã serialize, thường UTF-8 | JSON string phải escape dấu `"`, `\` và control characters |
| Chuỗi văn bản | `text/plain; charset=UTF-8` | Text được UTF-8 encode | Chỉ định charset tường minh để tránh giải mã sai |
| HTML/XML | `text/html; charset=UTF-8`, `application/xml` | Tài liệu đúng cú pháp | Có thể có quy tắc charset riêng cho định dạng |
| PDF | `application/pdf` | Byte gốc của file PDF | Không chuyển qua `String` |
| Ảnh PNG/JPEG | `image/png`, `image/jpeg` | Byte gốc của ảnh | Xác nhận loại file theo hợp đồng |
| Binary không có media type chuyên biệt | `application/octet-stream` | Dãy byte tùy ý | Kèm metadata/checksum nếu API yêu cầu |
| Form URL encoded | `application/x-www-form-urlencoded` | Form fields theo quy tắc riêng | Không giống encode nguyên văn path/query URI |
| Form kèm file | `multipart/form-data; boundary=...` | Nhiều part, mỗi part có header/body | Để multipart encoder tạo boundary và framing |

Media type có dạng `type/subtype`, đôi khi thêm suffix như `application/problem+json` hoặc `application/vnd.partner.order+json`. Suffix `+json` cho biết payload dựa trên cú pháp JSON, nhưng nội dung và cấu trúc vẫn phải tuân thủ hợp đồng của API tương ứng. Không mặc định thay `application/vnd.partner.order+json` bằng `application/json` nếu API yêu cầu media type chuyên biệt.

## 3. Unicode, ký tự và byte: tại sao tiếng Việt dễ lộ lỗi?

Trong Java, `String` chứa dữ liệu ký tự theo biểu diễn UTF-16 code units. Khi truyền qua HTTP, nội dung text phải được biến thành **bytes** theo một charset. Trong tích hợp dịch vụ hiện đại, **UTF-8** là lựa chọn mặc định hợp lý nếu hợp đồng không quy định khác; đặc biệt JSON trao đổi giữa các hệ thống ngoài hệ sinh thái đóng phải được mã hóa UTF-8 theo chuẩn JSON hiện hành.

Một chuỗi có số ký tự khác số byte. Ví dụ:

~~~java
String text = "cà phê";
System.out.println(text.length());                      // 6 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 6 code points
System.out.println(text.getBytes(StandardCharsets.UTF_8).length); // 8 bytes
~~~

Ở đây `à` và `ê` chiếm 2 byte mỗi ký tự trong UTF-8. Với emoji, khác biệt còn rõ hơn:

~~~java
String value = "A😊";
System.out.println(value.length()); // 3 UTF-16 code units
System.out.println(value.codePointCount(0, value.length())); // 2 Unicode code points
System.out.println(value.getBytes(StandardCharsets.UTF_8).length); // 5 bytes
~~~

Vì thế:

- Không tính `Content-Length` từ `String.length()`.
- Không cắt dữ liệu UTF-8 theo số byte tùy ý rồi giải mã từng đoạn độc lập; có thể cắt giữa một chuỗi byte của ký tự đa byte.
- Không dùng `new String(bytes)` hoặc `string.getBytes()` không có charset tường minh khi hợp đồng yêu cầu encoding xác định.
- Nếu giới hạn độ dài nghiệp vụ là “100 ký tự”, phải xác định đó là **code points**, grapheme clusters, UTF-16 code units hay bytes. Các định nghĩa này không tương đương.

### 3.1. Kiểm tra nội dung UTF-8 ở ranh giới byte

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String original = "Tiếng Việt – Cà phê 😊";
byte[] bytes = original.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);

if (!original.equals(decoded)) {
    throw new IllegalStateException("Text không round-trip");
}
System.out.println("Số bytes: " + bytes.length);
~~~

Đây là ví dụ chuỗi Unicode hợp lệ. Java `String` vẫn có thể chứa surrogate đứng riêng, tức dữ liệu UTF-16 **không hợp lệ**. Một số thao tác mã hóa có thể thay ký tự lỗi bằng ký tự khác theo policy mặc định; nếu bắt buộc tránh mất dữ liệu, hãy dùng `CharsetEncoder` với hành vi báo lỗi:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

String input = "Nội dung UTF-8";

var encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

ByteBuffer encoded = encoder.encode(CharBuffer.wrap(input));
byte[] payload = new byte[encoded.remaining()];
encoded.get(payload);
~~~

`encode(...)` có thể ném `CharacterCodingException` nếu input không mã hóa được theo policy đã chọn. Đây là ví dụ cần đặt trong method xử lý/khai báo exception phù hợp.

### 3.2. Đọc response phải dùng charset đúng

Nếu server trả text với:

~~~http
Content-Type: text/plain; charset=UTF-8
~~~

thì cần giải mã response bytes tương ứng UTF-8. Nếu server thực tế gửi Windows-1258/ISO-8859-1 nhưng khai là UTF-8, ký tự có thể hỏng. Client cần kiểm chứng hợp đồng và phản hồi lỗi rõ ràng; không tự “đoán” charset bằng một thuật toán thiếu chắc chắn rồi âm thầm sửa payload nhạy cảm.

Với JDK HttpClient:

~~~java
HttpResponse<byte[]> raw = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

// Chỉ decode sau khi đã xác nhận media type/charset theo hợp đồng.
String text = new String(raw.body(), StandardCharsets.UTF_8);
~~~

`BodyHandlers.ofString()` của JDK sử dụng charset từ response `Content-Type` khi có thông tin hợp lệ, và fallback UTF-8 trong những trường hợp không xác định/không hỗ trợ. `BodyHandlers.ofString(StandardCharsets.UTF_8)` ép charset cụ thể. Khi nhận dữ liệu nhị phân, không được gọi `ofString()` chỉ để tiện log.

### 3.3. BOM và Unicode normalization

**Byte Order Mark (BOM)** có thể xuất hiện trong một số file text, đặc biệt UTF-16. UTF-8 không cần BOM; với JSON trao đổi qua mạng, **không nên phát BOM**. Bên nhận JSON có thể hỗ trợ bỏ BOM nhưng không nên dựa vào điều đó.

Ngoài ra, Unicode có thể biểu diễn ký tự nhìn giống nhau theo nhiều chuỗi code point, ví dụ một ký tự có dấu ở dạng dựng sẵn hoặc kết hợp dấu. Nếu API dùng nội dung để ký số, tạo hash, đối chiếu định danh hoặc giới hạn ký tự, quy tắc **normalization (NFC/NFD)** phải được quy định trong hợp đồng. Không tự chuẩn hóa chuỗi trước khi ký, vì thay đổi bytes sẽ làm thay đổi chữ ký.

## 4. JSON: biểu diễn dữ liệu có cấu trúc

JSON là định dạng văn bản có cú pháp và kiểu dữ liệu rõ ràng: object, array, string, number, boolean và null. JSON **không phải** cách Java `toString()` hiển thị một object.

Ví dụ cần gửi:

~~~json
{
  "sku": "CA-PHE",
  "quantity": 2,
  "note": "Khách yêu cầu \"ít đá\"",
  "gift": false
}
~~~

Các ký tự dấu ngoặc kép bên trong một giá trị string phải được escape đúng. **Không tự nối chuỗi để tạo JSON từ dữ liệu người dùng**, vì dễ hỏng cú pháp hoặc thay đổi kiểu dữ liệu:

~~~java
// Sai khi note chứa dấu ngoặc kép, dấu \ hoặc control character:
String json = "{\"note\":\"" + noteFromUser + "\"}";
~~~

Thay vào đó, dùng serializer như Jackson (phụ thuộc được quản lý theo dự án) hoặc codec JSON đã được cấu hình:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateOrder(String sku, int quantity, String note, boolean gift) {}

ObjectMapper mapper = new ObjectMapper();
CreateOrder order = new CreateOrder(
        "CA-PHE", 2, "Khách yêu cầu \"ít đá\"", false);

// Serializer escape ký tự và bảo toàn kiểu JSON.
byte[] jsonBytes = mapper.writeValueAsBytes(order);
~~~

Với payload nhỏ, `writeValueAsBytes` tạo mảng byte để gửi thuận tiện. Với JSON rất lớn hoặc streaming, có thể dùng Jackson streaming API, nhưng cần quản lý output stream và backpressure; không tạo chuỗi JSON khổng lồ chỉ để chuyển sang mảng byte khác.

**Mặc định JSON trong tương tác mạng:** dùng UTF-8 và `Content-Type: application/json`. Tham số `charset` **không được định nghĩa cho media type `application/json` trong đăng ký chuẩn của nó**; nhiều thư viện vẫn chấp nhận `application/json; charset=UTF-8`, nhưng không nên dựa vào tham số đó để biến JSON thành encoding khác. Hãy tạo byte UTF-8 đúng ngay từ serializer.

Các điều cần kiểm tra khi serialize:

| Tình huống | Rủi ro | Biện pháp |
| --- | --- | --- |
| Field `null` | Server phân biệt null và field vắng mặt | Cấu hình include/exclude null theo hợp đồng |
| Số thập phân và tiền tệ | Mất độ chính xác khi qua floating point | Dùng `BigDecimal` hoặc định dạng số/chuỗi theo contract |
| Ngày giờ | Lẫn timezone, định dạng khác nhau | Chọn ISO-8601 và timezone/offset rõ ràng |
| Enum | Đổi cách viết hoặc đổi tên source code làm hỏng API | Serialize theo giá trị wire ổn định |
| Unicode và escaping | JSON đúng cú pháp nhưng bytes/Unicode sai | Dùng serializer, test tiếng Việt, emoji, control chars |
| JSON có field lạ | Lộ dữ liệu nội bộ ngoài hợp đồng | Dùng DTO dành riêng cho API, tránh serialize entity nội bộ |
| Body quá lớn | Tăng RAM, latency và rủi ro quá tải | Giới hạn số trường, độ sâu, kích thước và chọn streaming phù hợp |

### 4.1. JDK HttpClient: gửi JSON bằng byte đã serialize

Ví dụ Java 17+ có Jackson trên classpath:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateOrder(String sku, int quantity, String note) {}

public class JsonPostExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        byte[] json = mapper.writeValueAsBytes(
                new CreateOrder("CA-PHE", 2, "Cà phê sữa"));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://api.partner.example/v1/orders"))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(8))
                .POST(HttpRequest.BodyPublishers.ofByteArray(json))
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        if (status < 200 || status >= 300) {
            // Chọn decoder theo Content-Type của response lỗi nếu cần.
            throw new IllegalStateException("HTTP " + status);
        }

        System.out.println("Status: " + status);
    }
}
~~~

URL là địa chỉ minh họa. `BodyPublishers.ofByteArray(json)` gửi đúng mảng byte JSON đã tạo. HTTP client tự xử lý việc đóng khung body; **không tự thiết lập `Content-Length` bằng độ dài chuỗi ký tự**, và cũng không cần ép `Transfer-Encoding: chunked` thủ công.

Nếu chỉ có chuỗi JSON **đã xác nhận là JSON hợp lệ**, JDK còn hỗ trợ `BodyPublishers.ofString(json, StandardCharsets.UTF_8)`. Nhưng serializer từ DTO an toàn hơn nối chuỗi thủ công.

HTTP status lỗi như 400/415/500 vẫn là **HTTP response bình thường** đối với `send()`; JDK không mặc nhiên ném exception chỉ vì status. Lỗi kết nối, TLS, timeout và response status lỗi cần được phân loại riêng.

## 5. Văn bản thuần: đúng `text/plain` và charset

Với API nhận ghi chú hoặc nội dung văn bản không có cấu trúc JSON:

~~~http
POST /v1/notes HTTP/1.1
Host: api.partner.example
Content-Type: text/plain; charset=UTF-8
Accept: application/json

Cà phê sữa, không đường
~~~

Ở đây dấu ngoặc và xuống dòng là **nội dung text**, không được tự biến thành JSON string có dấu ngoặc kép nếu phía server yêu cầu plain text.

### 5.1. Gửi UTF-8 rõ ràng bằng JDK HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String note = "Cà phê sữa\nKhông đường";

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/notes"))
        .header("Content-Type", "text/plain; charset=UTF-8")
        .POST(HttpRequest.BodyPublishers.ofString(
                note, StandardCharsets.UTF_8))
        .build();
~~~

Đoạn mã dùng `BodyPublishers.ofString(text, charset)` nên byte body và charset đã khai báo khớp nhau. Không gắn `Content-Type: application/json` chỉ vì ứng dụng Java dùng `String`: Java `String` có thể chứa plain text, JSON, XML hoặc nội dung khác; định dạng được xác định bởi **hợp đồng và cách serialize**, không phải kiểu Java.

**Có nên dựa vào default charset của `text/plain` không?** Không nên. Quy tắc mặc định của các đặc tả HTTP/MIME và cách xử lý của thư viện/hệ thống cũ có thể khác nhau. Với API do hai phía kiểm soát, chọn UTF-8 và ghi rõ trong `Content-Type` là cách dễ kiểm chứng.

### 5.2. `text/plain`, `application/json` và form URL encoded khác nhau

| Body hiển thị | Kiểu biểu diễn | Diễn giải đúng |
| --- | --- | --- |
| `Cà phê` | Plain text | Một chuỗi ký tự sau khi decode |
| `"Cà phê"` | JSON string | Giá trị JSON có dấu ngoặc kép trong cú pháp wire |
| `{"note":"Cà phê"}` | JSON object | Object có field `note` |
| `note=C%C3%A0+ph%C3%AA` | Form URL encoded | Field `note` được form decoder giải mã |

Bốn cách biểu diễn có thể mang ý nghĩa gần nhau nhưng **không thể thay thế cho nhau** nếu server yêu cầu một media type cụ thể.

### 5.3. Dữ liệu nhiều dòng và control characters

Khi gửi text nhiều dòng, cần thống nhất việc giữ nguyên `\n` hay dùng `\r\n` nếu giao thức tầng ứng dụng quy định. Với nội dung có chữ ký/hash, **thay đổi line ending làm thay đổi bytes**. Khi log payload, tránh để ký tự xuống dòng do người dùng điều khiển làm giả cấu trúc log; sử dụng log có cấu trúc hoặc escape nội dung.

## 6. Nhị phân: gửi đúng byte, không đi qua text

Dữ liệu nhị phân như ảnh, PDF, ZIP, audio, protobuf hoặc dữ liệu đã nén **không phải chuỗi ký tự**. Gọi `new String(fileBytes, UTF_8)` rồi `getBytes(UTF_8)` có thể làm mất hoặc biến đổi những byte không phải UTF-8 hợp lệ.

Một ví dụ sai:

~~~java
byte[] originalFile = Files.readAllBytes(path);

// Không được làm với binary tùy ý: một số bytes không phải UTF-8 hợp lệ.
String damaged = new String(originalFile, StandardCharsets.UTF_8);
byte[] changed = damaged.getBytes(StandardCharsets.UTF_8);
~~~

Thay vào đó, gửi bytes trực tiếp hoặc dùng file publisher.

### 6.1. Gửi file PDF bằng JDK HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Path;

Path pdf = Path.of("reports", "report.pdf");

HttpRequest upload = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/reports"))
        .header("Content-Type", "application/pdf")
        .POST(HttpRequest.BodyPublishers.ofFile(pdf))
        .build();
~~~

`BodyPublishers.ofFile` cung cấp nguồn dữ liệu từ file cho HTTP client, phù hợp hơn đọc toàn bộ file lớn vào một mảng byte chỉ để upload. Đường dẫn ở ví dụ chỉ mang tính minh họa; trước khi chạy cần bảo đảm file tồn tại và quyền đọc đúng.

Nếu API yêu cầu `application/octet-stream` thay vì `application/pdf`, phải tuân thủ contract. Không đoán content type chỉ dựa vào tên file do người dùng cung cấp; với upload không đáng tin, giới hạn loại file, kích thước, nội dung và chính sách lưu trữ ở phía server.

### 6.2. Multipart cho metadata và file

Đôi khi API nhận một request gồm cả metadata và tệp:

~~~http
POST /v1/imports HTTP/1.1
Host: api.partner.example
Content-Type: multipart/form-data; boundary=BOUNDARY123

--BOUNDARY123
Content-Disposition: form-data; name="description"

Báo cáo tháng
--BOUNDARY123
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

<binary bytes>
--BOUNDARY123--
~~~

Đây là minh họa cấu trúc multipart; trên wire có CRLF và phần file là byte nhị phân, không phải văn bản `<binary bytes>`. `boundary` phải khớp chính xác giữa header và body, và mỗi part có thể mang `Content-Type` riêng.

**Để thư viện multipart tạo boundary và encoding**, không tự gắn header `multipart/form-data` thiếu `boundary` hoặc nối từng part bằng chuỗi Java. JDK HttpClient không có API multipart cấp cao tương đương Spring; nếu cần multipart với JDK, có thể dùng thư viện multipart phù hợp hoặc publisher được xây dựng và kiểm thử kỹ.

Ví dụ Spring RestClient với các message converters phù hợp:

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Báo cáo tháng");
parts.add("file", new FileSystemResource(
        Path.of("reports", "report.pdf")));

restClient.post()
        .uri("/v1/imports")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .toBodilessEntity();
~~~

Ở ví dụ này, Spring converter phù hợp sẽ tạo body multipart và boundary; backend HTTP thực tế vẫn thực hiện truyền tải. Nếu phía đối tác yêu cầu `Content-Type` cụ thể cho từng part (như `application/pdf`), cần gói part trong `HttpEntity<Resource>` với `HttpHeaders` tương ứng. Với tên file có dấu hoặc ký tự đặc biệt, phải kiểm tra request thực và tương thích của receiver.

### 6.3. Raw binary hay Base64 trong JSON?

Có hai giao thức khác nhau:

- **Binary body:** `Content-Type: application/pdf`, body chính là bytes gốc; thường tiết kiệm băng thông và không cần thêm bước Base64.
- **JSON chứa Base64:** `Content-Type: application/json`, body là object JSON có chuỗi Base64 của file; server phải decode. Base64 làm độ dài biểu diễn tăng khoảng một phần ba trước khi tính overhead JSON.

Chọn theo hợp đồng API. Không tự “bọc Base64” khi server đang chờ bytes gốc; cũng không gửi raw binary khi server chỉ nhận JSON object có trường `contentBase64`.

## 7. Kích thước, streaming và HTTP framing

### 7.1. `Content-Length` tính bằng byte

Body HTTP có độ dài theo **byte**, không phải `String.length()`. Với `"cà phê"`, 6 UTF-16 code units nhưng UTF-8 là 8 bytes; nếu tự gắn `Content-Length: 6`, request có thể bị cắt, bị từ chối hoặc làm sai framing.

Thư viện HTTP thường tự quyết định có gửi `Content-Length` hay dùng framing phù hợp. Với body nguồn stream không biết trước kích thước, HTTP/1.1 có thể dùng chunked transfer encoding; HTTP/2 dùng frame theo cách riêng. **`Transfer-Encoding: chunked` là cơ chế HTTP/1.1 và không được gửi như một header thông thường trong HTTP/2**.

Hãy phân biệt:

- **Body bytes**: dữ liệu cuối cùng được truyền (đã áp dụng content encoding nếu có).
- **Content-Length**: độ dài biểu diễn body tính bằng byte theo framing cụ thể khi header hiện diện.
- **Transfer-Encoding**: cách truyền trong HTTP/1.1, không phải thuật toán nén dữ liệu.
- **Content-Encoding**: biến đổi representation (ví dụ gzip) mà phía nhận cần giải nén trước khi xử lý media type gốc.

### 7.2. Nén JSON và text

Ví dụ nếu đối tác **chấp nhận request body gzip** theo hợp đồng:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Content-Encoding: gzip

<gzip-compressed bytes of UTF-8 JSON>
~~~

Body được nén không còn là chuỗi UTF-8 có thể đọc trực tiếp trên wire. Server phải giải nén theo `Content-Encoding`, sau đó giải mã JSON. Header `Accept-Encoding: gzip` nói về **response** mà client có thể nhận, không tự động yêu cầu client nén request.

Không tùy tiện thêm `Content-Encoding: gzip` nếu chưa thực sự nén bytes; không giả định mọi server hỗ trợ gzip cho request. Khi ký payload hoặc tính checksum, phải xác định chữ ký áp dụng cho bytes trước hay sau nén, theo hợp đồng.

### 7.3. Streaming và retry có quan hệ trực tiếp

Streaming giúp tránh giữ toàn bộ file/body trong RAM, nhưng làm tăng yêu cầu quản lý tài nguyên:

- Phải đóng input stream, output stream hoặc resource theo lifecycle của API.
- Nếu request bị timeout sau khi đã gửi một phần body, server có thể đã nhận dữ liệu và xử lý một phần.
- Một `InputStream` chỉ đọc một lần không mặc nhiên phát lại được; muốn retry cần cách **tạo lại** nguồn bytes hoặc cơ chế resumable upload được thỏa thuận.
- Với POST có side effect, retry không chỉ là vấn đề body có thể đọc lại: cần **idempotency key**, hợp đồng chống trùng hoặc xác minh trạng thái trước khi thử lại.
- Phải đặt giới hạn bytes, timeout và concurrency cho upload lớn để bảo vệ bộ nhớ, disk, connection pool và downstream.

Không đưa một request upload file lớn vào cơ chế retry vô hạn khi mất kết nối giữa chừng. Chính sách retry cần dựa trên loại lỗi, ngữ nghĩa thao tác, khả năng replay body và ngân sách thời gian tổng.

## 8. Spring RestClient và WebClient: codec tạo bytes

Trong Spring, **API cấp cao** biểu đạt payload; **message converters/codecs** chuyển payload sang bytes; **request factory/connector và HTTP transport** thực hiện kết nối.

### 8.1. RestClient gửi DTO dưới dạng JSON

Ví dụ Spring Framework 6.1+ với Jackson và JSON converter tương ứng trên classpath:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(String sku, int quantity, String note) {}
record CreateOrderResponse(String id, String status) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

CreateOrderResponse created = restClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .body(new CreateOrderRequest("CA-PHE", 2, "Cà phê sữa"))
        .retrieve()
        .body(CreateOrderResponse.class);
~~~

`.body(dto)` không đồng nghĩa Java `toString()`: converter JSON được chọn dựa trên kiểu dữ liệu, media type và cấu hình. Nếu không có converter phù hợp, request có thể không serialize được. Cần kiểm tra chính sách về null fields, naming, Java time, unknown fields và kiểu số theo contract.

### 8.2. WebClient gửi DTO reactive

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

Mono<CreateOrderResponse> created = webClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(new CreateOrderRequest("CA-PHE", 2, "Cà phê sữa"))
        .retrieve()
        .bodyToMono(CreateOrderResponse.class);
~~~

`bodyValue(...)` tạo pipeline để encode đối tượng khi thực hiện request; `Mono` thường chỉ bắt đầu công việc khi được subscribe. Trong ứng dụng reactive, không gọi `block()` trên event-loop để chờ kết quả. Cần kiểm tra giới hạn buffer của codec, cơ chế streaming và timeout với dữ liệu lớn.

### 8.3. Đặc biệt cẩn thận khi gửi một `String` với `application/json`

Trong Spring, khi đối tượng đưa vào body là `String`, **String converter/codec** có thể được chọn theo cấu hình và media type. Đừng cho rằng `bodyValue("abc")` với `Content-Type: application/json` luôn tạo ra JSON string hợp lệ `"abc"`, hay luôn gửi chuỗi raw `abc` như bạn dự đoán. Đây là điểm cần kiểm tra với version/converter thực tế.

Nếu endpoint nhận JSON object, hãy gửi **DTO**. Nếu endpoint nhận JSON string scalar, có thể **serialize scalar bằng JSON serializer** thành bytes hợp lệ và cấu hình body publisher/codecs rõ ràng. Nếu endpoint nhận plain text, dùng media type `text/plain`. Kiểm thử bytes trên wire để tránh kết luận dựa trên tên API.

## 9. Giải mã phản hồi theo Content-Type

Dù bài tập trung **request**, client tin cậy cần đọc response theo định dạng mà server thực sự gửi. Một server có thể trả JSON thành công, nhưng trả body lỗi dạng `application/problem+json`, `text/plain` hoặc không có body.

| Response | Cách đọc hợp lý | Điều cần lưu ý |
| --- | --- | --- |
| `application/json` | JSON deserializer hoặc giữ bytes để chẩn đoán | Response có thể thiếu field hoặc sai schema |
| `application/problem+json` | Parse model lỗi theo hợp đồng | HTTP status vẫn là nguồn phân loại lỗi chính |
| `text/plain; charset=UTF-8` | Text decoder UTF-8 | Không dùng JSON parser |
| `application/pdf` hoặc `application/octet-stream` | Byte array hoặc streaming tới file | Không chuyển qua `String` |
| 204 No Content | Không yêu cầu JSON body | Body rỗng không phải JSON `null` |
| 415 Unsupported Media Type | Kiểm tra request `Content-Type` và bytes | Retry nguyên request không giúp nếu sai media type |

Với response lớn, `BodyHandlers.ofByteArray()` và `bodyToMono(byte[].class)` có thể giữ toàn bộ dữ liệu trong RAM. Cần lựa chọn streaming phù hợp, đặt giới hạn kích thước và đóng tài nguyên khi kết thúc/hủy. Với response nhị phân nhạy cảm, không log raw bytes, Base64 toàn bộ dữ liệu hay payload đã giải mã chỉ để debug.

## 10. Các lỗi thường gặp khi tích hợp

### 10.1. Sai charset

**Triệu chứng:** Server thấy `CÃ  phÃª` thay cho `Cà phê` hoặc hiển thị ký tự thay thế `�`.

**Nguyên nhân khả dĩ:** bytes UTF-8 bị decode như charset khác; hoặc dữ liệu đã hỏng trước khi đến HTTP client. Chỉ sửa header sau khi bytes đã bị mã hóa sai không khôi phục được dữ liệu.

**Cách kiểm tra:** ghi nhận charset theo contract, lấy body bytes ở phía server thử nghiệm, so sánh hex với UTF-8 mong muốn và decode theo charset được khai báo. Tránh dump dữ liệu người dùng nhạy cảm vào log production.

### 10.2. JSON sai cấu trúc dù Content-Type đúng

**Triệu chứng:** HTTP 400, parser báo unexpected token.

**Nguyên nhân khả dĩ:** tự ghép chuỗi JSON, lồng thêm dấu ngoặc kép, gửi `toString()` của POJO, hoặc serializer cấu hình khác hợp đồng.

**Cách kiểm tra:** parse chính body bytes đã gửi bằng JSON parser ở test server; so sánh cấu trúc JSON (object, field names, number/boolean/null) thay vì chỉ nhìn một chuỗi đẹp.

### 10.3. Binary bị thay đổi bytes

**Triệu chứng:** PDF/ảnh không mở được; checksum bên nhận khác checksum file gốc.

**Nguyên nhân khả dĩ:** file bị xử lý như text, decode rồi encode lại, chuyển newline, thêm BOM hoặc nén/giải nén không đúng hợp đồng.

**Cách kiểm tra:** so sánh SHA-256 của **bytes tương ứng** ở hai phía (trước/sau chuyển đổi đã thống nhất). Nếu có `Content-Encoding`, xác định checksum tính trên bytes nén hay bytes gốc.

### 10.4. Multipart thiếu boundary hoặc part header

**Triệu chứng:** HTTP 400/415 hoặc server không tìm thấy file part.

**Nguyên nhân khả dĩ:** tự gắn `Content-Type: multipart/form-data` nhưng không có boundary, ghép boundary bằng tay sai, hoặc gắn sai `name="file"`.

**Cách kiểm tra:** kiểm tra request multipart raw trên test server: header ngoài, boundary, `Content-Disposition` và `Content-Type` từng part, byte file.

### 10.5. Timeout khi upload lớn

**Triệu chứng:** Upload đang truyền được một phần thì timeout; client retry tạo dữ liệu trùng.

**Nguyên nhân khả dĩ:** body dài hơn timeout kỳ vọng; server xử lý xong nhưng response thất lạc; nguồn stream không phát lại được.

**Cách kiểm tra:** đo thời gian chờ kết nối, thời gian gửi body, chờ response, deadline tổng và dấu vết idempotency. Không dùng một timeout chung thiếu ngữ nghĩa để kết luận.

## 11. Bảo mật và vận hành khi xử lý body

- **Giới hạn kích thước:** đặt max payload bytes phù hợp contract ở ứng dụng và server. Với stream, giới hạn phải có hiệu lực **trong khi đọc**, không chỉ tin vào `Content-Length` vì header có thể thiếu hoặc không đúng.
- **Giới hạn nội dung JSON:** kiểm soát số trường, chiều sâu lồng nhau và dung lượng body khi parse dữ liệu không đáng tin; DTO cần phân biệt rõ field bắt buộc, tùy chọn và null.
- **Xác thực và phân quyền:** nội dung JSON hoặc metadata hợp cú pháp không đồng nghĩa người gọi được phép thực hiện thao tác; server vẫn xác thực độc lập.
- **Tên file:** không dùng trực tiếp filename do người dùng cung cấp để tạo đường dẫn ghi file; phòng path traversal, kiểm tra loại và kích thước thực tế.
- **Thông tin nhạy cảm:** loại bỏ token, dữ liệu cá nhân, tài liệu và body nhạy cảm khỏi logs, traces, exception messages. Metrics nên ghi media type, kích thước ở nhóm phù hợp, status và duration, tránh dùng nguyên payload làm label.
- **Retry và idempotency:** phân loại HTTP 4xx do định dạng sai với 429/503 tạm thời; đảm bảo việc phát lại stream là có thể và thao tác không gây lặp ngoài ý muốn.
- **Quan sát kết nối:** lượng bytes gửi/nhận, thời gian upload, số request chờ pool, timeout và status giúp chẩn đoán hiệu quả; không suy ra payload đúng chỉ vì transport đã gửi đủ bytes.

## 12. Kiểm thử byte-level thay vì chỉ nhìn log chuỗi

Một test có giá trị phải chứng minh **request thực sự được gửi đúng trên wire**. Có thể dùng HTTP test server như WireMock/MockWebServer hoặc server kiểm soát được, ghi nhận raw body bytes và headers. Mock serializer hay mock `RestClient` ở unit test **không đủ** để kết luận request body thực tế đúng.

| Trường hợp | Dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| JSON có ký tự đặc biệt | `"Cà phê \"ít đá\" 😊"` | Body là JSON hợp lệ UTF-8; field có giá trị đúng sau parse |
| Số và boolean | `quantity=2, gift=false` | JSON number và boolean, không phải chuỗi `"2"`/`"false"` |
| Null/vắng field | `note=null` và không có `note` | JSON đúng quy tắc serializer/hợp đồng |
| Plain text tiếng Việt | `"cà phê"` | `Content-Type: text/plain; charset=UTF-8`, body dài 8 bytes |
| Nhị phân | File PNG/PDF mẫu có byte phi UTF-8 | Bytes nhận **giống từng byte** với file gốc |
| Multipart | Metadata và PDF | Boundary đúng; server nhận đúng các part và file bytes |
| Unsupported media type | Đưa `text/plain` vào endpoint chỉ nhận JSON | Server trả 415 hoặc lỗi contract tương ứng |
| JSON sai cấu trúc | Body giả lập có cú pháp lỗi | Server từ chối; client phân loại 400, không retry mù |
| Response dạng lỗi khác JSON | 500 với `text/plain` | Client không cố JSON-parse body lỗi |
| Body lớn | File vượt giới hạn | Bị chặn có kiểm soát; không OOM hoặc retry vô hạn |
| Mạng cắt giữa upload | Server đóng kết nối giữa body | Quan sát timeout/I/O, không tự tạo dữ liệu trùng |

### 12.1. Ví dụ JUnit kiểm tra bytes UTF-8

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class EncodingTest {
    @Test
    void vietnameseTextHasExpectedUtf8Bytes() {
        byte[] bytes = "cà phê".getBytes(StandardCharsets.UTF_8);

        assertEquals(8, bytes.length);
        assertEquals("cà phê",
                new String(bytes, StandardCharsets.UTF_8));
    }

    @Test
    void emojiIsNotOneUtf16CodeUnit() {
        String s = "A😊";
        assertEquals(3, s.length());
        assertEquals(2, s.codePointCount(0, s.length()));
        assertEquals(5, s.getBytes(StandardCharsets.UTF_8).length);
    }
}
~~~

Đây là unit tests về encoding. Tiếp theo cần một integration test bắt raw HTTP request, ví dụ với POST JSON: xác nhận `Content-Type`, parse body bằng JSON parser, kiểm tra field `note` đúng tiếng Việt và so sánh bytes ở những payload cần bảo toàn chính xác.

### 12.2. Một phép đo byte nên làm trong bài tập

Với file `report.pdf`, tính SHA-256 trước khi gửi và tại test server khi nhận được **request body raw**. Hai digest phải bằng nhau nếu hợp đồng gửi PDF bytes trực tiếp. Nếu request được nén (`Content-Encoding: gzip`) hoặc bọc multipart, hãy giải mã/lấy đúng part trước khi tính digest so sánh với file gốc.

Không lấy hash của biểu diễn chữ `Arrays.toString(bytes)` hay chuỗi Base64 rồi so sánh với hash file; đó là dữ liệu khác.

## 13. Bài thực hành tổng hợp

Xây một HTTP client tích hợp với ba endpoint giả lập:

1. `POST /orders` nhận `application/json`, payload gồm `sku`, `quantity` và ghi chú tiếng Việt. Dùng Jackson tạo bytes và gửi bằng JDK HttpClient; sau đó thực hiện cùng contract bằng Spring RestClient và WebClient.
2. `POST /notes` nhận `text/plain; charset=UTF-8`. Gửi chuỗi có tiếng Việt, emoji, ký tự xuống dòng; server phải giải mã chính xác.
3. `POST /reports` nhận `application/pdf` hoặc `multipart/form-data` theo hai biến thể API. Gửi PDF mẫu, xác nhận hash và metadata trên test server.
4. Tạo phản hồi `400` do JSON sai, `415` do media type sai, `503` do server lỗi, và ngắt kết nối giữa lúc upload. Quan sát cách từng client phân biệt status với lỗi I/O.
5. Thêm giới hạn file, timeout và retry policy: request JSON tạo đơn phải được bảo vệ chống tạo trùng nếu cần thử lại; upload lớn nên có cơ chế resumable/idempotent nếu contract hỗ trợ.

**Câu hỏi tự kiểm tra**

**1.** `Content-Type: application/json` có đảm bảo server nhận được JSON hợp lệ không?  
**Đáp án:** Không. Header chỉ mô tả representation. Client vẫn phải serialize đúng cú pháp và encoding.

**2.** Vì sao không dùng `String.length()` làm `Content-Length`?  
**Đáp án:** `String.length()` đếm UTF-16 code units; body HTTP đo bằng bytes và UTF-8 có thể sử dụng nhiều bytes cho một ký tự.

**3.** Khi gửi PDF, có thể đọc file thành `String` rồi gửi bằng `BodyPublishers.ofString()` không?  
**Đáp án:** Không. Binary bytes bất kỳ có thể bị thay đổi/mất dữ liệu qua giải mã và mã hóa text.

**4.** `Accept-Encoding: gzip` có nghĩa request body đã được nén gzip không?  
**Đáp án:** Không. Nó nói về response encoding mà client có thể chấp nhận. Request body nén cần bytes thực sự được nén và `Content-Encoding: gzip` theo contract.

**5.** Vì sao test response 200 chưa đủ xác nhận payload đúng?  
**Đáp án:** Server giả lập có thể bỏ qua body hoặc chỉ kiểm tra status; cần ghi nhận headers, raw bytes và cách server parse/đọc payload.

> **Ghi nhớ:** HTTP gửi **bytes**. `Content-Type` nói bytes mang định dạng nào; `charset` nói text được mã hóa thế nào; serializer và body publisher là nơi tạo bytes; transport là nơi chuyển chúng qua mạng. Muốn HTTP client tin cậy, hãy kiểm thử chính bytes được gửi, giới hạn tài nguyên và xử lý lỗi theo từng tầng.
