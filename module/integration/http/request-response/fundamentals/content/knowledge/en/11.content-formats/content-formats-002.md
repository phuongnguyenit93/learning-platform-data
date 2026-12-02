# Content-Type và bộ mã ký tự của dữ liệu văn bản

Trong một trao đổi HTTP, client và server gửi cho nhau **byte**. Để biến các byte thành đoạn văn bản có nghĩa, bên nhận cần biết nội dung thuộc định dạng nào và — với những định dạng có sử dụng mã hóa ký tự — phải giải mã byte bằng bộ mã phù hợp. Header `Content-Type` là điểm khởi đầu để hiểu cả hai việc đó.

Bài học nằm trong chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Bên cạnh URL, method, status code, header, body, phiên bản giao thức và kết nối, việc hiểu `Content-Type` và charset giúp phân tích chính xác nội dung request–response, nhận biết lỗi ký tự tiếng Việt, phân biệt lỗi định dạng với lỗi truyền tải và xây dựng giao tiếp client–server đúng ngữ nghĩa.

## 1. Phân biệt định dạng nội dung và bộ mã ký tự

Xét hai response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Xin chào
```

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<p>Xin chào</p>
```

Cả hai đều chứa ký tự tiếng Việt và đều dùng UTF-8. Nhưng media type khác nhau nên bên nhận xử lý khác nhau:

- `text/plain` là văn bản thuần: chuỗi ký tự `<p>Xin chào</p>`, nếu có, được hiểu là các ký tự để hiển thị, không phải markup HTML.
- `text/html` là tài liệu HTML: các dấu `<p>` và `</p>` được trình phân tích HTML hiểu là thẻ đánh dấu.
- `charset=utf-8` cho biết cách chuyển byte thành ký tự khi định dạng đó áp dụng tham số charset; nó **không** quyết định HTML hay plain text.

Hãy ghi nhớ ba lớp khác nhau:

| Lớp | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| **Media type** | `text/html`, `text/plain`, `application/json` | Sau khi nhận nội dung, phải hiểu nó theo cú pháp và ngữ nghĩa gì? |
| **Character encoding (charset)** | `UTF-8`, `ISO-8859-1`, `windows-1252` | Byte được ánh xạ thành ký tự Unicode như thế nào? |
| **Nội dung văn bản** | `Xin chào`, `{"message":"Xin chào"}` | Những ký tự và dữ liệu thực tế là gì? |

Media type không đảm bảo nội dung hợp lệ: một response tuy khai báo `application/json` nhưng body bị cắt dở vẫn có thể không parse được. Charset cũng không làm cho JSON hay HTML tự động hợp lệ; nó chỉ tham gia quá trình giải mã.

## 2. Từ ký tự đến byte và từ byte về ký tự

Một chuỗi Unicode là tập hợp các **điểm mã Unicode (code point)**. UTF-8 là cách biểu diễn các điểm mã đó thành dãy byte theo quy tắc biến độ dài.

Ví dụ ký tự `é` có điểm mã `U+00E9`:

```text
Ký tự nhìn thấy:     é
Unicode code point: U+00E9
Mã hóa bằng UTF-8:  C3 A9       (hai byte, dạng hex)
Giải mã UTF-8:       C3 A9  →  é
```

Nếu cùng hai byte `C3 A9` được giải mã theo `windows-1252`, kết quả lại là `Ã©` — một ví dụ của lỗi **mojibake** (ký tự bị biến dạng do dùng sai bảng mã).

### Tại sao độ dài ký tự khác độ dài byte?

Xét chuỗi `Cà phê`:

| Thành phần | Số lượng |
|---|---:|
| Ký tự Unicode (code point) | 6 |
| Byte khi mã hóa UTF-8 | 8 |

Các ký tự `C`, dấu cách, `p` và `h` mỗi ký tự chiếm một byte UTF-8; `à` và `ê` mỗi ký tự chiếm hai byte. Đây là lý do `Content-Length`, khi có, tính theo **byte**, không theo số ký tự. Với nội dung có `Content-Encoding`, số byte trong dữ liệu đã mã hóa/nén còn có thể khác nữa.

Đừng suy ra một byte tương ứng một ký tự. UTF-8 dùng từ một đến bốn byte để biểu diễn một Unicode code point; đồng thời một ký tự mà người dùng nhìn thấy có thể gồm nhiều code point (ví dụ ký tự gốc kết hợp dấu hoặc một số emoji).

### Mã hóa và giải mã là hai phép khác nhau

```text
Ứng dụng gửi:
Chuỗi Unicode → encoder UTF-8 → các byte của body HTTP

Ứng dụng nhận:
Các byte của body HTTP → decoder UTF-8 → chuỗi Unicode
                                                  ↓
                                      parser HTML/JSON/XML/...
```

Nếu bên gửi encode bằng UTF-8 nhưng bên nhận decode bằng bộ mã khác, văn bản bị sai dù kết nối TCP/TLS và thông điệp HTTP vẫn truyền thành công. Mã lỗi HTTP, nếu có, không nhất thiết phản ánh lỗi mã hóa ký tự này.

## 3. Cách đọc `Content-Type` và tham số `charset`

Ví dụ:

```http
Content-Type: text/plain; charset=UTF-8
```

Đọc từng phần:

- `Content-Type` là tên trường header xác định media type của representation trong thông điệp.
- `text/plain` là `type/subtype`: nội dung văn bản thuần.
- `charset=UTF-8` là **tham số** của media type: khai báo tên bộ mã ký tự.

Cũng có thể gặp:

```http
Content-Type: TEXT/PLAIN; Charset="utf-8"
```

Tên type/subtype, tên tham số và tên charset `UTF-8` trong ví dụ trên không phân biệt chữ hoa/thường. Dấu nháy kép có thể bao giá trị tham số; parser hợp lệ phải xử lý cú pháp quoted-string thay vì coi dấu nháy là một phần của tên charset.

Có thể có nhiều tham số tùy định nghĩa của media type, nhưng **không phải mọi media type đều cho phép hoặc có ý nghĩa đối với `charset`**. Ví dụ `multipart/form-data` cần tham số `boundary` để tách các phần; `application/json` không định nghĩa tham số `charset` trong đăng ký media type của JSON.

Cần đọc media type trước khi diễn giải tham số. `Content-Type: application/octet-stream; charset=utf-8` không tự biến một tệp nhị phân bất kỳ thành văn bản có thể đọc đúng.

## 4. Khi nào UTF-8 là lựa chọn phù hợp?

UTF-8 có các đặc điểm quan trọng cho HTTP và hệ thống tích hợp:

1. Biểu diễn được toàn bộ các Unicode scalar value, gồm tiếng Việt, phần lớn chữ viết trên thế giới và emoji.
2. Tương thích ASCII trong khoảng byte `00`–`7F`: các ký tự ASCII cơ bản có cùng giá trị byte.
3. Được dùng rộng rãi trên Web và là định dạng bắt buộc cho JSON trao đổi giữa các hệ thống không thuộc một hệ sinh thái đóng.
4. Không có vấn đề lựa chọn thứ tự byte lớn/nhỏ như cách biểu diễn UTF-16/UTF-32 bằng byte; khi dùng UTF-8 thông thường, không cần gửi byte order mark.

Nên lựa chọn UTF-8 cho API mới và khai báo tường minh với các media type có hỗ trợ tham số charset, đặc biệt khi làm việc với `text/plain` hoặc `text/html`. Đồng thời **phải encode các byte thực sự bằng UTF-8**. Chỉ thay dòng header mà vẫn gửi byte theo bộ mã cũ sẽ gây lỗi.

### UTF-8 BOM

Byte order mark (BOM) của UTF-8 là ba byte `EF BB BF` ở đầu dữ liệu. UTF-8 không cần BOM để xác định thứ tự byte. Với văn bản thuần hoặc HTML, một số trình giải mã nhận diện BOM; với JSON trao đổi qua mạng, RFC 8259 yêu cầu bộ sinh JSON **không thêm BOM**, dù parser có thể bỏ qua BOM khi cần tương thích.

Thói quen tốt cho API JSON: gửi **UTF-8 không BOM**, `Content-Type: application/json` và JSON hợp lệ.

## 5. Không tồn tại một quy tắc mặc định charset cho mọi media type

Đây là bẫy dễ dẫn tới lỗi khi nhận dữ liệu từ hệ thống cũ:

```http
Content-Type: text/plain

Cà phê
```

Header trên nói body là text/plain nhưng không chỉ rõ bộ mã ký tự. **HTTP hiện đại không quy định một charset mặc định chung cho mọi nội dung `text/*` khi thiếu tham số này.** Cách bên nhận xác định bộ mã phụ thuộc media type, môi trường sử dụng, các quy tắc đặc tả khác hoặc chính sách ứng dụng.

Vì vậy không nên khẳng định rằng mọi `text/plain` thiếu `charset` đều là UTF-8, hay đều là `ISO-8859-1`. Một hệ thống cụ thể có thể có quy ước riêng nhưng phải coi đó là **hợp đồng của hệ thống ấy**, không phải luật chung của HTTP.

Cách xử lý thực tế:

- Nếu bạn **phát ra văn bản thuần**, chọn UTF-8, encode đúng và gửi `Content-Type: text/plain; charset=utf-8`.
- Nếu bạn **nhận văn bản** có charset hợp lệ, áp dụng decoder tương ứng theo đặc tả media type.
- Nếu charset vắng mặt hoặc không hỗ trợ, áp dụng quy tắc của định dạng/hợp đồng API; nếu chưa xác định được, báo lỗi rõ ràng hoặc thực hiện chính sách fallback đã được thống nhất. Không âm thầm đoán trên dữ liệu nghiệp vụ quan trọng.
- Nếu byte không hợp lệ theo charset đã chọn, quyết định có từ chối thông điệp hay thay bằng ký tự thay thế phải được nêu trong hợp đồng xử lý; đừng che giấu hỏng dữ liệu.

## 6. Trường hợp đặc biệt: JSON, HTML và XML

### JSON: UTF-8, không phụ thuộc tham số `charset`

Request API điển hình:

```http
POST /api/messages HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"message":"Chào bạn"}
```

Response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":42,"message":"Chào bạn"}
```

Với JSON được truyền giữa những hệ thống không phải hệ sinh thái đóng, RFC 8259 quy định encoding phải là **UTF-8**. Media type `application/json` **không định nghĩa tham số `charset`**, vì vậy không cần coi `charset=utf-8` là thành phần bắt buộc của JSON. Một số hệ thống có thể gửi tham số này vì tương thích lịch sử, nhưng nó không thay thế quy tắc UTF-8 của JSON chuẩn.

Sau khi giải mã byte bằng UTF-8, ứng dụng mới parse JSON và kiểm tra schema. Một chuỗi UTF-8 hợp lệ vẫn có thể là JSON sai cú pháp hoặc JSON có dữ liệu không đúng nghiệp vụ.

Ngoài `application/json`, các media type có hậu tố `+json` như `application/problem+json` sử dụng cú pháp JSON nhưng có ngữ nghĩa riêng. Không thể chỉ nhìn chữ `json` rồi giả định cấu trúc response giống nhau.

### HTML: có thể có thêm khai báo encoding trong tài liệu

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trang tiếng Việt</title>
</head>
<body>Xin chào</body>
</html>
```

Ở đây `Content-Type` của HTTP và phần tử `<meta charset="utf-8">` cùng thông báo UTF-8. Trong môi trường trình duyệt, HTML có thuật toán xác định encoding từ nhiều nguồn, bao gồm thông tin truyền tải, BOM và khai báo trong tài liệu. Để tránh lệ thuộc vào thứ tự ưu tiên/phát hiện của trình duyệt, **hai khai báo phải thống nhất** và byte thực tế cũng phải dùng UTF-8.

`<meta charset>` nằm trong **body HTML**, không phải HTTP header. Nó không sửa được mọi trường hợp server gửi header sai; client không phải trình duyệt cũng có thể không dùng khai báo HTML này.

### XML: khai báo riêng ở đầu tài liệu

```http
Content-Type: application/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<message>Chào bạn</message>
```

XML có thể chứa khai báo `encoding` riêng. Khi làm việc với XML, cần tuân thủ quy tắc xác định encoding của XML cùng với metadata truyền tải. Tránh để `charset` ở HTTP mâu thuẫn với `encoding` trong tài liệu; một bộ xử lý có thể báo lỗi hoặc diễn giải byte không như mong muốn.

**Điểm chung:** muốn đọc nội dung đúng, phải xét cả media type và quy tắc của định dạng cụ thể. Không được áp một bảng ưu tiên charset duy nhất cho JSON, HTML, XML và văn bản thuần.

## 7. `Content-Type` ở request và response độc lập nhau

Giả sử client gửi văn bản thuần tiếng Việt và muốn nhận phản hồi JSON:

```http
POST /api/echo HTTP/1.1
Host: api.example.test
Content-Type: text/plain; charset=utf-8
Accept: application/json

Xin chào
```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"received":"Xin chào","length":8}
```

Nếu ứng dụng server định nghĩa trường `length` là **số Unicode code point**, giá trị cho `Xin chào` là 8; nhưng đó là quyết định của API, không phải ý nghĩa của `Content-Length`. Độ dài byte UTF-8 của chuỗi này lớn hơn 8.

Phân biệt:

| Header/thuộc tính | Ở đâu? | Ý nghĩa |
|---|---|---|
| `Content-Type` request | Client gửi | Định dạng và encoding liên quan của body request |
| `Accept` request | Client gửi | Các media type mong muốn ở response |
| `Accept-Charset` request (ít dùng) | Client gửi | Các charset mong muốn đối với response, nếu giao thức/ứng dụng có xét |
| `Content-Type` response | Server gửi | Định dạng và encoding liên quan của body response |
| `Content-Length` | Bên gửi | Độ dài body theo byte trong phạm vi ngữ nghĩa/framing của thông điệp, không phải số ký tự |

`Accept: application/json` không cho biết body request được mã hóa bằng gì. Ngược lại, `Content-Type: text/plain; charset=utf-8` ở request không ép server trả response dạng text/plain.

Nếu server không hỗ trợ loại body request được gửi, có thể trả `415 Unsupported Media Type`. Nếu không tạo được biến thể response phù hợp yêu cầu `Accept`, server có thể trả `406 Not Acceptable`. Hai lỗi này thuộc hai phía lựa chọn định dạng khác nhau.

## 8. Charset trong form và multipart

### `application/x-www-form-urlencoded`

Một biểu mẫu có hai trường:

```text
name = Nguyễn An
city = Hà Nội
```

Khi dùng UTF-8 rồi form-url-encode, giá trị văn bản được chuyển thành byte, sau đó các byte không an toàn được biểu diễn theo dạng `%HH`:

```http
Content-Type: application/x-www-form-urlencoded

name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i
```

Dấu `+` trong dạng form này được dùng để biểu diễn khoảng trắng. Trình giải mã cần hiểu encoding mà client dùng; `Content-Type` không phải lúc nào cũng khai báo được toàn bộ quy ước biểu mẫu. Trong môi trường HTML form, các quy tắc của HTML và cấu hình biểu mẫu quyết định encoding; với API, nên thống nhất UTF-8 trong hợp đồng.

### `multipart/form-data`

Một request multipart có **Content-Type ở cấp toàn body** và có thể có **Content-Type riêng từng part**:

```http
POST /upload HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=sample123

--sample123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=utf-8

Báo cáo
--sample123
Content-Disposition: form-data; name="file"; filename="notes.txt"
Content-Type: text/plain; charset=utf-8

Xin chào
--sample123--
```

Đoạn trên minh họa cấu trúc logic; khi gửi HTTP thực, các dòng MIME dùng CRLF.

- `multipart/form-data; boundary=sample123` cho biết cách tách các part, **không cho biết charset chung cho tất cả part**.
- `Content-Type: text/plain; charset=utf-8` bên trong từng part chỉ áp dụng cho part đó.
- Trong `multipart/form-data`, part văn bản có thể thiếu `Content-Type`/`charset`; khi đó việc xác định encoding dựa vào quy tắc mặc định của biểu mẫu, `_charset_` (nếu được sử dụng phù hợp RFC 7578) hoặc thỏa thuận giữa hai bên.
- Với thư viện gửi `FormData` hoặc multipart, thường để thư viện tạo `boundary` và cấu trúc body; tự đặt header `Content-Type` sai hoặc thiếu `boundary` sẽ làm server tách body sai.

## 9. Đừng nhầm charset với nén, ngôn ngữ hay framing

Response sau là ví dụ hoàn toàn hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Content-Language: vi

...các byte được nén gzip...
```

Ý nghĩa:

1. `Content-Encoding: gzip`: body đã dùng content coding gzip; cần giải nén để khôi phục các byte của representation.
2. `Content-Type: text/plain; charset=utf-8`: representation sau giải nén là văn bản thuần mã hóa UTF-8.
3. `Content-Language: vi`: thông tin về ngôn ngữ tự nhiên của representation là tiếng Việt.
4. `HTTP/1.1` và các trường framing như `Content-Length`, `Transfer-Encoding` xác định cách thông điệp được truyền/đóng khung, không xác định bộ mã ký tự.

Sơ đồ xử lý ở bên nhận:

```text
Byte truyền tải
   ↓ HTTP message framing
Byte phần nội dung đã nhận
   ↓ Giải Content-Encoding nếu có (ví dụ gzip)
Byte văn bản của representation
   ↓ Decoder theo charset/quy tắc media type
Unicode text
   ↓ Parser theo type/subtype
Dữ liệu ứng dụng
```

Trong HTTP/2 và HTTP/3, cách vận chuyển qua frame khác HTTP/1.1, nhưng nguyên tắc phân biệt **charset của nội dung** và **cơ chế truyền tải** không đổi. Nếu nhận được ký tự lạ, kiểm tra bước decode; nếu lỗi giải nén hoặc thiếu byte, xem content coding và quá trình truyền trước.

## 10. Thực hành encoding và decoding bằng Java

Ví dụ Java dùng UTF-8 một cách tường minh:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class CharsetExample {
    public static void main(String[] args) {
        String original = "Cà phê";

        byte[] encoded = original.getBytes(StandardCharsets.UTF_8);
        String decoded = new String(encoded, StandardCharsets.UTF_8);

        System.out.println(original.length()); // 6 UTF-16 code units trong ví dụ này
        System.out.println(encoded.length);     // 8 byte UTF-8
        System.out.println(decoded);            // Cà phê

        System.out.println(Arrays.toString(encoded));
    }
}
```

`String.length()` của Java trả về số **UTF-16 code unit**, không phải số byte và cũng không luôn bằng số Unicode code point. Trong ví dụ `Cà phê`, hai con số code unit và code point đều là 6, nhưng với một số emoji sẽ khác.

Khi dùng Java HTTP Client, có thể chỉ định charset khi xuất dữ liệu văn bản:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class HttpTextExample {
    public static void main(String[] args) throws Exception {
        String body = "Xin chào";

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/echo"))
            .header("Content-Type", "text/plain; charset=utf-8")
            .header("Accept", "text/plain")
            .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println(response.statusCode());
        System.out.println(response.headers().firstValue("Content-Type")
            .orElse("(không có Content-Type)"));
        System.out.println(response.body());
    }
}
```

Địa chỉ `api.example.test` chỉ là ví dụ, không phải endpoint để chạy thực tế. `BodyPublishers.ofString(..., UTF_8)` điều khiển **byte của request**; `BodyHandlers.ofString(UTF_8)` điều khiển **cách Java decode body response**. Hai lựa chọn này độc lập với dòng `Content-Type`: khi ứng dụng tự đặt charset, cần đảm bảo nó khớp byte gửi hoặc charset mà server thực sự dùng.

Với tích hợp cần hỗ trợ nhiều charset, thay vì cố định `UTF_8` cho response, hãy đọc `Content-Type` trước, kiểm tra media type và tên charset hợp lệ rồi chọn decoder theo hợp đồng. Đừng tự tách chuỗi header bằng cách lấy mọi thứ sau dấu `=`, vì header có thể có nhiều tham số và quoted-string.

### Kiểm chứng byte bằng công cụ dòng lệnh

Gửi file văn bản UTF-8 với media type phù hợp:

```bash
curl -i 'https://api.example.test/echo' \
  -H 'Content-Type: text/plain; charset=utf-8' \
  -H 'Accept: text/plain' \
  --data-binary @message-utf8.txt
```

`--data-binary` giúp gửi nội dung file dạng byte thay vì coi dữ liệu là một chuỗi form cần xử lý. Phải đảm bảo chính file `message-utf8.txt` đã được lưu bằng UTF-8. `-i` hiển thị response headers để đối chiếu định dạng server công bố.

## 11. Các lỗi thường gặp khi ký tự tiếng Việt bị sai

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `Cà phê` hiển thị thành chuỗi dạng `CÃ  phÃª` | Byte UTF-8 bị decode theo encoding khác, chẳng hạn windows-1252 | Kiểm tra byte gốc và charset mà decoder sử dụng |
| Xuất hiện ký tự `�` (`U+FFFD`) | Decoder gặp byte sequence không hợp lệ rồi thay thế ký tự lỗi | Kiểm tra byte thực tế và cách báo lỗi của decoder |
| JSON parser báo ký tự không hợp lệ | Body không phải UTF-8 hợp lệ, có BOM không được parser chấp nhận, hoặc JSON sai cú pháp | Xem `Content-Type`, byte đầu file, validate UTF-8 rồi validate JSON |
| HTML hiển thị đúng ở một trình duyệt nhưng sai ở chương trình khác | Hai bên xác định encoding từ nguồn khác nhau | Đối chiếu HTTP header, BOM, `<meta charset>`, byte thực tế và hành vi từng client |
| Chỉ dữ liệu đọc từ hệ thống cũ bị lỗi | Hệ thống cũ dùng bộ mã khác hoặc encode/decode hai lần | Xác minh bảng mã gốc và đường chuyển đổi từ đầu đến cuối |
| Chuỗi so sánh không khớp dù nhìn giống nhau | Unicode có thể biểu diễn dấu tổ hợp theo nhiều chuỗi code point tương đương | Kiểm tra Unicode normalization (ví dụ NFC/NFD), không nhầm với charset |
| `Content-Length` nhỏ hơn số ký tự dự tính hoặc bị cắt body | Tính byte sai, truyền thiếu hoặc dùng nhầm độ dài chuỗi | Đo byte *sau khi encode*, kiểm tra framing/body thực tế |

### Quy trình chẩn đoán theo thứ tự

1. **Thu thập byte gốc** của request/response hoặc tệp nguồn, trước các thao tác decode hoặc chỉnh sửa văn bản có thể làm mất dấu vết.
2. Xem **`Content-Type` thực tế** được gửi qua mạng: type/subtype và từng tham số.
3. Xác định **quy tắc encoding của định dạng**: text/plain khác JSON/HTML/XML; đừng mặc định `charset` có cùng ý nghĩa cho mọi loại.
4. Xem **`Content-Encoding`** và cách công cụ phát triển hiển thị nội dung. Một số công cụ đã tự giải nén hoặc giải mã, nên phần chữ đang nhìn có thể không trùng byte truyền tải.
5. **Decode theo đúng bộ mã**, quan sát lỗi byte không hợp lệ; sau đó mới parse JSON/HTML/XML hoặc xử lý nghiệp vụ.
6. Nếu dữ liệu sai, truy ngược **bước đã encode lần đầu**. Chỉnh mỗi response header là chưa đủ nếu body đã sai từ trước.

Hãy hạn chế dùng cách “thay `Ã©` thành `é`” để sửa lỗi. Sửa chuỗi hiển thị có thể làm mất dữ liệu và không giải quyết được nguyên nhân: encode một kiểu, decode kiểu khác.

### Lưu ý về an toàn

Khai báo `Content-Type` đúng giúp hệ thống chọn trình phân tích nội dung phù hợp; không tự làm cho body an toàn. Với dữ liệu không tin cậy, vẫn cần kiểm tra cú pháp, giới hạn kích thước và escape khi hiển thị HTML. Với phản hồi phục vụ trình duyệt, `X-Content-Type-Options: nosniff` có thể giảm một số trường hợp trình duyệt suy đoán media type khác với khai báo của server.

## 12. Tình huống tự kiểm tra

**Tình huống 1.** Request gửi `Content-Type: text/plain; charset=utf-8` và `Accept: application/json`. Phần nào áp dụng cho byte client gửi?

**Đáp án:** `Content-Type` xác định cách hiểu body request là text/plain dùng UTF-8; `Accept` chỉ mô tả media type client muốn nhận ở response.

**Tình huống 2.** API JSON gửi `Content-Type: application/json; charset=ISO-8859-1`. Bạn có nên encode body JSON bằng ISO-8859-1 cho tương ứng?

**Đáp án:** Không. Theo RFC 8259, JSON trao đổi giữa các hệ thống không thuộc một hệ sinh thái đóng phải dùng UTF-8; đăng ký `application/json` không định nghĩa tham số `charset`. Header này có thể gây hiểu nhầm và cần được sửa ở phía gửi. Dữ liệu thực tế vẫn phải được kiểm tra.

**Tình huống 3.** Server trả `Content-Type: text/plain; charset=utf-8` nhưng chương trình đọc byte dưới dạng windows-1252. Ký tự `é` (UTF-8 là `C3 A9`) có thể hiển thị thế nào?

**Đáp án:** Có thể thành `Ã©`. Lỗi ở bước decoder, không phải nhất thiết ở kết nối HTTP.

**Tình huống 4.** Một response dùng `Content-Type: text/plain; charset=utf-8` và `Content-Encoding: gzip`. Nên giải mã UTF-8 trước hay giải nén trước?

**Đáp án:** Giải nén gzip để lấy byte văn bản trước, rồi giải mã UTF-8.

**Tình huống 5.** Trong Java, `"Cà phê".length()` trả `6`. Có thể dùng số này làm `Content-Length` khi gửi UTF-8 không?

**Đáp án:** Không. `length()` đếm UTF-16 code unit; byte UTF-8 trong ví dụ là `8`. Cơ chế HTTP client thường tự xử lý `Content-Length`/framing; không nên tự gán theo độ dài chuỗi.

## Ghi nhớ

**`Content-Type` cho biết định dạng của representation; `charset` (khi được định dạng hỗ trợ) mô tả cách giải mã byte thành ký tự.** Mã hóa UTF-8 phải xảy ra thật ở phía gửi, còn phía nhận cần giải mã đúng trước khi parse cú pháp và kiểm tra dữ liệu. Với JSON, hãy dùng UTF-8 theo RFC 8259; với văn bản thuần, nên khai báo rõ `charset=utf-8`; với HTML và XML, tránh mâu thuẫn giữa header và khai báo trong tài liệu. Không coi `Content-Length`, `Content-Encoding` hay `Content-Language` là bộ mã ký tự.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Encoding, Accept và Accept-Charset](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 6657 — Update to MIME regarding "charset" Parameter Handling in Textual Media Types](https://www.rfc-editor.org/rfc/rfc6657.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/)
- [WHATWG HTML Standard — Character encodings](https://html.spec.whatwg.org/multipage/parsing.html#determining-the-character-encoding)
