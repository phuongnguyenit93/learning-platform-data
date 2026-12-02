# Gửi JSON, biểu mẫu và multipart rồi quan sát Content-Type

Ba request `POST` cùng gửi tên `Lan` và thành phố `Hồ Chí Minh` có thể mang **ba định dạng body hoàn toàn khác nhau**: JSON, biểu mẫu URL-encoded hoặc multipart. Cùng một URI và method không bảo đảm máy chủ diễn giải body giống nhau. Điểm quyết định quan trọng là **`Content-Type` của request**, nội dung thực tế được mã hóa theo định dạng đó, và hợp đồng mà endpoint chấp nhận.

Ví dụ:

- **JSON:** `Content-Type: application/json`; body như `{"name":"Lan","city":"Hồ Chí Minh"}`.
- **Form URL-encoded:** `Content-Type: application/x-www-form-urlencoded`; body như `name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh`.
- **Multipart:** `Content-Type: multipart/form-data; boundary=...`; body gồm **nhiều phần**, mỗi phần có `Content-Disposition` và có thể có `Content-Type` riêng, rất tiện khi gửi file cùng trường biểu mẫu.

Bài thuộc chương **Thực hành tổng hợp** của học phần HTTP request–response fundamentals. Ta sẽ chạy một HTTP server nhỏ trên loopback, gửi ba kiểu body bằng `curl`, Java 11+ `HttpClient` và (tùy chọn) biểu mẫu trình duyệt, rồi **so sánh raw request, status, headers, body bytes và framing**. Kỹ năng này liên hệ trực tiếp đến URL, method, content negotiation, cache, redirect, HTTP/1.1–HTTP/3 và lỗi truyền tải.

**Điểm cần nhớ ngay:** `Content-Type` **mô tả representation data trong request hoặc response**, còn `Accept` **cho biết loại representation của response mà client chấp nhận/ưu tiên**. Không đặt `Accept: application/json` rồi tưởng body gửi lên tự biến thành JSON.

## 1. Mục tiêu, môi trường và sản phẩm cần nộp

Sau bài học, bạn có thể:

1. Gửi **cùng một dữ liệu logic** qua ba định dạng body khác nhau và so sánh bytes.
2. Nhận diện `Content-Type` tổng thể và, với multipart, phân biệt `Content-Type` **của từng part**.
3. Đọc đúng `Content-Length`, header/body terminator `CRLFCRLF`, percent-encoding, `boundary` và `Content-Disposition`.
4. Dùng `curl` hoặc Java `HttpClient` gửi JSON, form URL-encoded, multipart, quan sát response.
5. Hiểu cách trình duyệt tự tạo `multipart/form-data; boundary=...` khi dùng `FormData` hoặc HTML form có `enctype`.
6. Phân biệt lỗi **`400`, `405`, `413`, `415`** với lỗi xác thực, CORS và lỗi transport.
7. Giải thích được cách chọn media type theo hợp đồng API, không đoán theo tên file hay trường biểu mẫu.

**Cần có:** JDK 11 trở lên, terminal có `curl`, cổng local `8095` đang trống; trình duyệt có DevTools nếu muốn thử HTML form. Không cần Maven, Gradle, database hay dịch vụ ngoài Internet.

**Sản phẩm:** Bảng trace cho ba POST có method/URL/`Content-Type`/header `Content-Length`/body bytes/status; một sơ đồ Mermaid; một bản so sánh multipart boundary và part headers; câu trả lời bài tập và tự chấm theo rubric.

**An toàn:** Chỉ gửi **dữ liệu giả** tới `http://127.0.0.1:8095/inspect`. Mã lab cố ý cho xem lại body để học, vì vậy **không gửi mật khẩu, token, cookie hoặc file thật có thông tin cá nhân**. Đây không phải máy chủ upload production.

## 2. Chọn định dạng body theo mục đích

| Đặc tính | JSON | Form URL-encoded | Multipart form-data |
| --- | --- | --- | --- |
| Top-level `Content-Type` | `application/json` | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=...` |
| Body | Văn bản JSON | Chuỗi cặp tên/giá trị đã encode | Nhiều part phân tách bằng boundary |
| Dữ liệu có cấu trúc lồng nhau | Tự nhiên: object, array, number, boolean | Chủ yếu các cặp tên/giá trị dạng text; biểu diễn lồng nhau do API quy ước | Nhiều trường và file; cấu trúc từng part do API quy ước |
| File nhị phân | Phải tự thiết kế cách mã hóa/đính kèm, ví dụ Base64, gây overhead | Không thích hợp cho upload file nhị phân thông thường | Phù hợp cho file, kể cả bytes nhị phân |
| Trình duyệt form HTML | Không phải enctype form HTML truyền thống | **Mặc định** với `method="post"` | Khi dùng `enctype="multipart/form-data"` |
| Cần boundary? | Không | Không | **Có** với multipart |
| Tên trường | JSON property | Form name | `Content-Disposition: form-data; name="..."` trong từng part |
| MIME type của file part | Không có khái niệm part mặc định | Không có part | Có thể dùng `Content-Type` riêng cho part file |

**Không có một định dạng luôn tốt nhất.** JSON phù hợp API trao đổi cấu trúc; form URL-encoded phù hợp biểu mẫu text đơn giản; multipart phù hợp trộn file và trường form. **Server phải hỗ trợ media type tương ứng**. Đổi mỗi `Content-Type` mà giữ nguyên bytes của một định dạng khác là request sai hợp đồng.

### 2.1. Ba request cùng URL nhưng body khác nhau

Tất cả sẽ gửi đến:

```text
POST http://127.0.0.1:8095/inspect
```

| Request | Method | Request target (HTTP/1.1 origin-form) | Body logic |
| --- | --- | --- | --- |
| 1 — JSON | `POST` | `/inspect` | Tên và thành phố |
| 2 — Form | `POST` | `/inspect` | Tên và thành phố |
| 3 — Multipart | `POST` | `/inspect` | Trường tên và một file text nhỏ |

Trong bài, ba POST là **ba thí nghiệm độc lập**; server chỉ phản chiếu thông tin nhận được và **không tạo tài nguyên mới**. Vì vậy response thành công của lab là **`200 OK`**, không phải `201 Created`. Một API tạo tài nguyên thật có thể chọn `201` và `Location` khi thành công.

## 3. Nhìn hình dạng HTTP/1.1 trước khi gửi body

Một request HTTP/1.1 thường có dạng:

```text
request-line\r\n
Header-Name: value\r\n
Header-Name: value\r\n
\r\n
[body bytes]
```

Ký hiệu `\r\n` trong ví dụ là **CRLF**, hai bytes `0D 0A` trên wire. Dòng trống sau headers kết thúc header section; **`Content-Length` nếu xuất hiện đếm bytes body, không tính request-line, header fields hoặc CRLFCRLF**.

Với method `POST`, path `/inspect` và máy chủ loopback:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/json
Content-Length: 38

{"name":"Lan","city":"Hồ Chí Minh"}
```

JSON body trong ví dụ có **35 UTF-16 code units của Java String** nhưng **38 byte UTF-8**. Chênh lệch xuất phát từ `ồ` và `í`. Trong một HTTP/1.1 message hoàn chỉnh có body, độ dài phải được xác định đúng theo quy tắc framing; `curl`/`HttpClient` sẽ tự gửi framing thích hợp khi bạn dùng các API thông thường.

### 3.1. Bốn điều không nên nhầm

| Bạn đang xem | Dữ liệu cụ thể | Không phải |
| --- | --- | --- |
| Request line | `POST /inspect HTTP/1.1` | Chuỗi URL đầy đủ có fragment |
| `Host` | `127.0.0.1:8095` | Trường form hoặc JSON property |
| `Content-Type` | `application/json` | Tên parser tự động của mọi API |
| Body | `{"name":"Lan","city":"Hồ Chí Minh"}` | Một HTTP header |

Query trong URL, nếu có, vẫn là một phần request target, **khác** form body. Fragment sau `#` thuộc phía client, **không** được gửi trong HTTP request target. Cùng một endpoint có thể đọc cả query và body nhưng hai nguồn dữ liệu này không tự nhập thành một.

## 4. Máy chủ lab Java 11+: phản chiếu Content-Type và số byte đã nhận

Tạo file `ContentTypeLabServer.java` trong **thư mục học tập local của bạn**. Server chỉ cho phép `POST /inspect`, nhận tối đa **8 KiB** body, kiểm tra sơ bộ top-level media type, rồi trả **text/plain** chứa thông tin quan sát được. Nó **không parse JSON, form fields hoặc multipart parts thành đối tượng nghiệp vụ**; đây là công cụ soi request, không phải backend ứng dụng thực.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class ContentTypeLabServer {
    private static final int LIMIT = 8192;

    static void reply(HttpExchange x, int status, String text)
            throws IOException {
        byte[] data = text.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, data.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(data);
        }
    }

    static boolean hasBoundaryParameter(String contentType) {
        // Chỉ kiểm tra sự hiện diện sơ bộ, KHÔNG phải MIME parser đầy đủ.
        for (String parameter : contentType.split(";")) {
            String item = parameter.trim();
            if (item.toLowerCase(Locale.ROOT).startsWith("boundary=")) {
                String value = item.substring("boundary=".length()).trim();
                if (value.startsWith("\"") && value.endsWith("\"")
                        && value.length() >= 2) {
                    value = value.substring(1, value.length() - 1);
                }
                return !value.isEmpty();
            }
        }
        return false;
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            if (!"/inspect".equals(x.getRequestURI().getPath())) {
                reply(x, 404, "Unknown path");
                return;
            }
            if (!"POST".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "POST");
                reply(x, 405, "Use POST");
                return;
            }

            String contentType = x.getRequestHeaders()
                    .getFirst("Content-Type");
            if (contentType == null) {
                reply(x, 415, "Content-Type required for this lab");
                return;
            }

            String mediaType = contentType.split(";", 2)[0]
                    .trim().toLowerCase(Locale.ROOT);
            boolean supported = mediaType.equals("application/json")
                    || mediaType.equals(
                            "application/x-www-form-urlencoded")
                    || mediaType.equals("multipart/form-data");
            if (!supported) {
                reply(x, 415, "Unsupported Content-Type: " + mediaType);
                return;
            }
            if (mediaType.equals("multipart/form-data")
                    && !hasBoundaryParameter(contentType)) {
                reply(x, 400, "Missing multipart boundary parameter");
                return;
            }

            byte[] bytes = x.getRequestBody().readNBytes(LIMIT + 1);
            if (bytes.length > LIMIT) {
                reply(x, 413, "Body exceeds 8 KiB lab limit");
                return;
            }

            // Chỉ minh họa text/ASCII; bytes file binary có thể không
            // hiển thị đúng khi ép giải mã thành UTF-8.
            String preview = new String(bytes, StandardCharsets.UTF_8)
                    .replace("\r", "\\r")
                    .replace("\n", "\\n\n");
            if (preview.length() > 800) {
                preview = preview.substring(0, 800) + "...[truncated]";
            }

            String report = "method=" + x.getRequestMethod()
                    + "\npath=" + x.getRequestURI().getRawPath()
                    + "\nContent-Type=" + contentType
                    + "\nContent-Length header=" + x.getRequestHeaders()
                            .getFirst("Content-Length")
                    + "\nTransfer-Encoding header=" + x.getRequestHeaders()
                            .getFirst("Transfer-Encoding")
                    + "\nactual body bytes=" + bytes.length
                    + "\nUTF-8 preview (not a full parser):\n" + preview;
            System.out.println("POST /inspect, body bytes=" + bytes.length);
            reply(x, 200, report);
        } finally {
            x.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8095), 0);
        server.createContext("/", ContentTypeLabServer::handle);
        server.start();
        System.out.println("Lab: http://127.0.0.1:8095/inspect");
    }
}
```

### 4.1. Những giới hạn cần nói rõ

- Server chỉ **xác định sơ bộ top-level media type**. Với JSON không hợp lệ nhưng header `application/json`, nó vẫn có thể trả `200` vì **không thực sự parse JSON**.
- Với multipart, code mới kiểm tra có tham số tên `boundary`; nó **không xác minh boundary đó có khớp delimiter trong body**, cũng không parse file hay tên trường.
- Server giới hạn tổng body **8192 byte**, nhưng không bảo đảm giới hạn riêng từng field/file, chống virus, file path traversal, encoding bất hợp lệ hoặc xác thực người gửi.
- Response echo có thể chứa dữ liệu request đã gửi. **Chỉ dùng dữ liệu giả**, không gửi bí mật/file thật.
- Một HTTP client có thể dùng `Transfer-Encoding: chunked` thay cho `Content-Length`. Khi đó server vẫn có thể đo số byte **content đã được HTTP stack giải khung**.

Không sử dụng chương trình này như một endpoint upload production.

## 5. Khởi chạy và xác minh đường kết nối

Trong terminal thứ nhất, tại thư mục chứa file:

```bash
javac --add-modules jdk.httpserver ContentTypeLabServer.java
java --add-modules jdk.httpserver ContentTypeLabServer
```

Máy chủ lắng nghe tại `127.0.0.1:8095`, giao thức HTTP plaintext trên TCP; **không có TLS** và URL dùng IP loopback nên không cần truy vấn DNS hostname qua mạng.

Trong terminal thứ hai, bạn sẽ chạy các lệnh `curl`. Nếu port đang bị chiếm, đổi `8095` **đồng nhất** trong server, lệnh curl và Java client. Dừng server bằng cách ngắt chương trình trong terminal.

Thử `GET` vào endpoint chỉ hỗ trợ POST:

```bash
curl --http1.1 -i http://127.0.0.1:8095/inspect
```

Kỳ vọng nhận **`405 Method Not Allowed`** cùng `Allow: POST`, vì endpoint chỉ định xử lý `POST`. Đây là kiểm tra server đang chạy, **chưa phải** một trong ba thí nghiệm gửi body.

Nếu gặp **connection refused**, nghĩa là chưa thiết lập được kết nối tới listener thích hợp; **không được ghi vào báo cáo rằng server trả `503` hoặc `415`** khi chưa có response HTTP thực sự.

## 6. Thí nghiệm A: POST JSON và quan sát application/json

Đầu tiên gửi hai thuộc tính qua JSON:

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/plain' \
  --data-binary '{"name":"Lan","city":"Hồ Chí Minh"}' \
  http://127.0.0.1:8095/inspect
```

`--data-binary` giữ nguyên bytes của đối số (không tự bỏ newline như một số chế độ khác). Với chuỗi UTF-8 ví dụ, body dài **38 byte**. `curl` tự chọn method POST khi dùng `--data-binary`; không cần thêm `-X POST`.

**Request HTTP/1.1 minh họa (các headers khác có thể được curl tự thêm):**

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/json
Accept: text/plain
Content-Length: 38

{"name":"Lan","city":"Hồ Chí Minh"}
```

**Response lab có thể là `200 OK`, Content-Type `text/plain; charset=utf-8`**, với báo cáo tương tự:

```text
method=POST
path=/inspect
Content-Type=application/json
Content-Length header=38
Transfer-Encoding header=null
actual body bytes=38
UTF-8 preview (not a full parser):
{"name":"Lan","city":"Hồ Chí Minh"}
```

Đây là **ví dụ đầu ra dự kiến**, không phải kết quả đã chạy trên máy bạn. Nếu terminal hoặc hệ điều hành gửi encoding khác UTF-8, số byte có thể khác; hãy đo bằng trace/server thay vì sửa số liệu cho giống ví dụ.

### 6.1. JSON có ý nghĩa gì với ứng dụng?

```json
{"name":"Lan","city":"Hồ Chí Minh"}
```

JSON là một object có hai property string. Khi **server thực sự parse JSON**, nó có thể đọc các property theo hợp đồng API, kiểm tra schema, xác thực dữ liệu và trả status phù hợp. Nhưng HTTP chỉ biết đây là **representation data được mô tả bằng `Content-Type`**. HTTP không tự biết property `city` có ý nghĩa địa lý gì.

**Lưu ý chuẩn:** JSON trao đổi giữa các hệ thống nên được mã hóa **UTF-8** theo RFC 8259. `application/json` không định nghĩa tham số `charset` có hiệu lực theo cách nhiều `text/*` types dùng. Trong lab, ta đặt header `application/json` và gửi UTF-8; không cần thêm tham số charset để JSON hợp lệ.

### 6.2. Đổi Content-Type nhưng không đổi body

Nếu gửi **cùng bytes JSON** mà gắn:

```http
Content-Type: application/x-www-form-urlencoded
```

thì một form parser bình thường sẽ không hiểu JSON đó như hai cặp tên/giá trị mong đợi. **Đổi nhãn media type không chuyển đổi dữ liệu**. Server echo của bài có thể vẫn trả 200 vì không parse — đây là **giới hạn demo**, không phải bằng chứng request có ý nghĩa nghiệp vụ.

## 7. Thí nghiệm B: POST form URL-encoded

Biểu mẫu URL-encoded đặt **các cặp tên/giá trị** trong request body, ví dụ:

```text
name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

Raw body ở đây **chỉ gồm ký tự ASCII**, dài **38 byte**; khi decode theo quy ước form-urlencoded và UTF-8, giá trị `city` là `Hồ Chí Minh`.

Gửi một chuỗi có thể kiểm chứng chính xác:

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-raw 'name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh' \
  http://127.0.0.1:8095/inspect
```

Raw HTTP/1.1 request minh họa:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/x-www-form-urlencoded
Content-Length: 38

name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

Server có thể phản hồi:

```text
method=POST
path=/inspect
Content-Type=application/x-www-form-urlencoded
Content-Length header=38
actual body bytes=38
UTF-8 preview (not a full parser):
name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

Server **chỉ echo raw body**, không tự decode thành `Hồ Chí Minh`. Khi một framework có form parser, nó thường đưa dữ liệu vào cấu trúc các tham số với giá trị đã được giải mã.

### 7.1. `+`, `%20` và `%2B`

Trong quy ước `application/x-www-form-urlencoded`:

| Raw form value | Sau form-decode | Ý nghĩa |
| --- | --- | --- |
| `Ho+Chi+Minh` | `Ho Chi Minh` | `+` biểu diễn khoảng trắng |
| `Ho%20Chi%20Minh` | `Ho Chi Minh` | `%20` biểu diễn byte space |
| `A%2BB` | `A+B` | `%2B` là dấu cộng literal |
| `H%E1%BB%93+Ch%C3%AD+Minh` | `Hồ Chí Minh` | Percent-encoded bytes UTF-8 cùng `+` |

**Đừng áp dụng quy tắc `+` thành khoảng trắng cho mọi thành phần URI.** Nó thuộc cách parse form-urlencoded; trong cú pháp URI nói chung, dấu cộng có thể là ký tự dữ liệu. Cũng không tự decode `%2F` trong path trước khi router xác định path segments.

### 7.2. curl tự encode dữ liệu chưa encode

Có thể cho curl encode một giá trị:

```bash
curl --http1.1 -i \
  --data-urlencode 'name=Lan' \
  --data-urlencode 'city=Hồ Chí Minh' \
  http://127.0.0.1:8095/inspect
```

`--data-urlencode` tạo body form URL-encoded. **Cách hiển thị space có thể khác** mẫu dùng `+` (chẳng hạn `%20`), nhưng khi được giải mã đúng quy ước thì giá trị vẫn tương ứng. Hãy đọc raw bytes thực tế thay vì đòi client phải chọn cùng một cách escape.

### 7.3. Form POST khác query GET

```http
GET /inspect?name=Lan&city=Ho+Chi+Minh HTTP/1.1
Host: 127.0.0.1:8095

```

Đây là **query trong request target**, không phải form **POST body**. Nó có thể trông giống chuỗi form-urlencoded, nhưng **vị trí và method khác nhau**. Trong lab, `GET /inspect` bị từ chối bằng `405`, cho dù query có các tham số giống POST.

## 8. Thí nghiệm C: multipart/form-data gồm text và file

Multipart chia body thành **nhiều part**. Mỗi part có metadata riêng; các part được phân tách bằng **delimiter tạo từ boundary** đã khai báo ở top-level `Content-Type`.

Đầu tiên, trong **thư mục lab của bạn**, tạo file chỉ chứa nội dung demo:

```bash
printf 'HELLO' > hello.txt
```

File mẫu có **5 byte ASCII**, không có newline cuối. Trên PowerShell, các lệnh tạo file có thể thêm newline hoặc chọn encoding khác; hãy tự kiểm tra kích thước nếu dùng công cụ khác.

Gửi một trường text và một file:

```bash
curl --http1.1 -i -v \
  -F 'name=Lan' \
  -F 'file=@hello.txt;type=text/plain' \
  http://127.0.0.1:8095/inspect
```

**Không tự thêm header `Content-Type: multipart/form-data` vào lệnh curl này.** Với `-F`, curl tự sinh `boundary` và header phù hợp với body. Nếu tự đặt một header thiếu/sai boundary, server không biết ranh giới part nào là thật.

Response lab có thể hiển thị:

```text
method=POST
path=/inspect
Content-Type=multipart/form-data; boundary=------------------------...
Content-Length header=...
actual body bytes=...
UTF-8 preview (not a full parser):
--------------------------...
Content-Disposition: form-data; name="name"
...
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain
...
HELLO
...
```

**Các dấu `...` chỉ là chỗ lược bớt, không phải bytes thực.** Boundary do curl sinh có thể khác ở mỗi lần gọi; các giá trị `Content-Length` cũng phụ thuộc boundary, filename, bytes file và CRLF thật.

### 8.1. Một multipart body cố định để đếm được chính xác

Để hiểu định dạng, xét **một request được dựng thủ công**, không phải byte-for-byte output của curl ở trên:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: multipart/form-data; boundary=LabBoundary123
Content-Length: 210

--LabBoundary123
Content-Disposition: form-data; name="name"

Lan
--LabBoundary123
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

HELLO
--LabBoundary123--
```

**Để có đúng 210 byte body**, mỗi dòng trong phần multipart trên phải kết thúc bằng **CRLF**, bao gồm cả dòng delimiter kết thúc `--LabBoundary123--`; nội dung file part là **đúng 5 byte `HELLO`** không có newline nội bộ. Trình hiển thị Markdown chỉ vẽ xuống dòng, không phải một công cụ wire dump bảo đảm CRLF.

### 8.2. Đọc cấu trúc từng part

| Phần | Mẫu | Ý nghĩa |
| --- | --- | --- |
| Top-level Content-Type | `multipart/form-data; boundary=LabBoundary123` | Thông báo boundary để recipient tách parts |
| Delimiter mở đầu | `--LabBoundary123` | **Hai dấu gạch ngang** ghép với giá trị boundary |
| Header của part text | `Content-Disposition: form-data; name="name"` | Tên trường là `name` |
| Dòng trống trong part | CRLFCRLF | Kết thúc part headers, bắt đầu part body |
| Body part text | `Lan` | Giá trị trường |
| Header của part file | `Content-Disposition: form-data; name="file"; filename="hello.txt"` | Trường `file`, filename do client cung cấp |
| Content-Type của part file | `text/plain` | Media type **chỉ của part file** |
| Body part file | `HELLO` | 5 byte của file demo |
| Delimiter đóng | `--LabBoundary123--` | Hai dấu `--` **sau** boundary đánh dấu kết thúc multipart |

**Content-Type ở hai tầng không phải một:** `multipart/form-data` mô tả **toàn bộ request body**, còn `text/plain` mô tả **một part**. Để gửi part file JSON, nó có thể có `Content-Type: application/json` riêng, nhưng toàn bộ request vẫn là multipart nếu body được đóng gói như vậy.

### 8.3. File 5 byte không có nghĩa Content-Length chỉ bằng 5

Trong ví dụ cố định:

- Body part file `HELLO`: **5 byte**.
- Body part text `Lan`: **3 byte**.
- Tổng message content multipart gồm **delimiter, per-part headers, CRLF và cả hai part bodies**: **210 byte**.

Vì vậy `Content-Length: 210` là độ dài của **toàn bộ multipart body**, **không phải** tổng kích thước file upload hoặc số ký tự ở form fields.

### 8.4. Vì sao boundary phải khớp?

Nếu top-level header khai `boundary=ABC` nhưng body dùng `--XYZ`, một multipart parser đúng sẽ không tìm được ranh giới theo định dạng đã khai báo. Có thể xảy ra lỗi parse như **`400 Bad Request`** tùy API.

**Máy chủ echo của bài chỉ kiểm tra sự hiện diện của tham số boundary, không xác minh delimiter thực sự**. Do đó nó có thể trả 200 cho request multipart sai cấu trúc; đó **không phải** chứng minh một multipart parser production sẽ chấp nhận.

## 9. So sánh raw bytes của ba thí nghiệm

| Mục | JSON | Form URL-encoded | Multipart cố định |
| --- | --- | --- | --- |
| Request line | `POST /inspect HTTP/1.1` | Giống | Giống |
| Host | `127.0.0.1:8095` | Giống | Giống |
| Top-level Content-Type | `application/json` | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=LabBoundary123` |
| Body dễ đọc | JSON object | Cặp key-value đã encode | Các part có delimiter và part headers |
| Body byte count trong ví dụ | **38** | **38** | **210** |
| Có per-part Content-Disposition? | Không | Không | **Có** |
| Có filename? | Không mặc định | Không mặc định | Có thể có ở part file |
| Có thể gửi nhị phân trực tiếp? | Không theo cấu trúc JSON thuần | Không thích hợp | **Có** với part file |
| Request Content-Length có tính headers ngoài cùng? | **Không** | **Không** | **Không**, chỉ tính bytes toàn multipart body |

**Trùng 38 byte của JSON và form là ngẫu nhiên trong dữ liệu mẫu.** Không suy rằng hai kiểu encoding luôn có kích thước bằng nhau.

### 9.1. Một request không chứa ba định dạng cùng lúc

Nếu body ngoài cùng là `multipart/form-data` thì bạn có thể đặt **một JSON part** trong đó, nhưng đó **vẫn là multipart request** với boundary và per-part headers. Không đặt đồng thời hai top-level `Content-Type` không tương thích rồi mong server tự chọn parser. Dùng **một media type phù hợp với toàn bộ request body**.

## 10. Unicode, Content-Length và transfer framing

Ba con số không phải một:

1. **Số ký tự** hiển thị khi đọc văn bản.
2. **Số byte** sau khi mã hóa UTF-8.
3. **Số byte trên đường truyền**, có thể gồm framing như chunk sizes, CRLF, TLS record overhead hoặc HTTP/2/3 frames.

Với JSON:

```json
{"name":"Lan","city":"Hồ Chí Minh"}
```

Chuỗi đó có **35 UTF-16 code units** nhưng **38 byte UTF-8**. Với form URL-encoded:

```text
name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh
```

cả body là ASCII với **38 byte**. Với multipart cố định, **210 byte** body bao gồm cả delimiter và part headers.

### 10.1. Kiểm chứng byte bằng Java

```java
import java.nio.charset.StandardCharsets;

String json = "{\"name\":\"Lan\",\"city\":\"Hồ Chí Minh\"}";
String form = "name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh";

System.out.println(json.length()); // 35 UTF-16 code units
System.out.println(json.getBytes(StandardCharsets.UTF_8).length); // 38
System.out.println(form.getBytes(StandardCharsets.UTF_8).length); // 38
```

**Không dùng `String.length()` làm `Content-Length` cho Unicode text**.

### 10.2. Chunked khác multipart boundary

Trong HTTP/1.1:

- `Content-Length`, nếu có và hợp lệ, mô tả **số byte content**.
- `Transfer-Encoding: chunked` là một cách **đóng khung message trên kết nối**, với hex chunk sizes và chunk kết thúc cỡ 0.
- `multipart/form-data; boundary=...` là **cấu trúc của representation content**, không phải cơ chế HTTP chunk framing.

Multipart **vẫn có thể được vận chuyển bằng chunked transfer coding**; khi ấy server giải mã chunked để nhận **multipart content**, rồi một multipart parser mới dùng **boundary** để chia thành các parts. Sender **không được** gửi `Content-Length` trong cùng message có `Transfer-Encoding` theo quy tắc HTTP/1.1.

HTTP/2 và HTTP/3 **không dùng Transfer-Encoding: chunked** để framing DATA frames, nhưng multipart **vẫn có boundary nằm trong representation data**.

## 11. Java 11+ HttpClient gửi ba Content-Type tới cùng endpoint

Tạo file `ContentTypeLabClient.java` ở thư mục lab. Code dùng `java.net.http.HttpClient`, `URLEncoder` để tạo form body, và `BodyPublishers.ofByteArrays` để dựng multipart với **boundary cố định cho mục đích học tập**.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;

public class ContentTypeLabClient {
    static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    static void post(HttpClient client, URI uri, String type,
            HttpRequest.BodyPublisher body) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .version(HttpClient.Version.HTTP_1_1)
                .header("Content-Type", type)
                .header("Accept", "text/plain")
                .POST(body)
                .build();
        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        System.out.println("\n--- " + type + " ---");
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Response Content-Type: "
                + response.headers().firstValue("Content-Type")
                        .orElse("(absent)"));
        System.out.println(response.body());
    }

    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://127.0.0.1:8095/inspect");
        HttpClient client = HttpClient.newHttpClient();

        // A. JSON: dữ liệu Unicode, body UTF-8.
        String json = "{\"name\":\"Lan\",\"city\":\"Hồ Chí Minh\"}";
        System.out.println("JSON body bytes: " + utf8(json).length);
        post(client, uri, "application/json",
                HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8));

        // B. Form URL-encoded, URLEncoder dùng '+' cho space.
        String form = "name=" + URLEncoder.encode(
                "Lan", StandardCharsets.UTF_8)
                + "&city=" + URLEncoder.encode(
                        "Hồ Chí Minh", StandardCharsets.UTF_8);
        System.out.println("Form body: " + form);
        System.out.println("Form body bytes: " + utf8(form).length);
        post(client, uri, "application/x-www-form-urlencoded",
                HttpRequest.BodyPublishers.ofString(
                        form, StandardCharsets.UTF_8));

        // C. Multipart form-data với một trường text và file giả.
        String boundary = "LabBoundary123";
        List<byte[]> parts = List.of(
                utf8("--" + boundary + "\r\n"
                        + "Content-Disposition: form-data; name=\"name\"\r\n"
                        + "\r\nLan\r\n"),
                utf8("--" + boundary + "\r\n"
                        + "Content-Disposition: form-data; name=\"file\";"
                        + " filename=\"hello.txt\"\r\n"
                        + "Content-Type: text/plain\r\n\r\n"),
                utf8("HELLO"),
                utf8("\r\n--" + boundary + "--\r\n")
        );
        int total = parts.stream().mapToInt(p -> p.length).sum();
        System.out.println("Multipart body bytes: " + total);
        post(client, uri, "multipart/form-data; boundary=" + boundary,
                HttpRequest.BodyPublishers.ofByteArrays(parts));
    }
}
```

Biên dịch/chạy trong terminal mới khi server đang hoạt động:

```bash
javac ContentTypeLabClient.java
java ContentTypeLabClient
```

**Dự kiến:** Chương trình in **38**, **38** và **210** body bytes tương ứng. Server trả `200` và echo Content-Type/byte count từng request. Số Content-Length header khi dùng HTTP stack có thể được thư viện tự quyết định theo publisher; **lấy số byte thực đo được** làm căn cứ, không tự thêm một `Content-Length` mâu thuẫn.

### 11.1. Vì sao code multipart có thể dùng boundary cố định?

Trong một bài local với nội dung đã biết không chứa chuỗi delimiter, boundary cố định giúp **đối chiếu byte-for-byte**. Trong hệ thống production, bộ tạo multipart phải chọn boundary đáp ứng ràng buộc MIME và tránh va chạm với data parts, đặc biệt khi nội dung file không biết trước.

`BodyPublishers.ofByteArrays(parts)` **nối các mảng byte theo thứ tự**; nó **không tự thêm part delimiters, CRLF hoặc Content-Disposition**. Vì vậy code phải tạo đúng cấu trúc trước khi xuất bản body.

### 11.2. Java HttpClient không phải multipart parser

`HttpClient` gửi bytes được cung cấp. Nó **không tự hiểu** nội dung multipart tự dựng hoặc xác minh server có thể parse. Nếu muốn tích hợp production, có thể dùng thư viện multipart phù hợp và server multipart parser đủ kiểm tra giới hạn/cú pháp.

## 12. Trình duyệt: HTML forms và FormData

### 12.1. Biểu mẫu HTML mặc định gửi URL-encoded

Ví dụ HTML minh họa:

```html
<form action="http://127.0.0.1:8095/inspect" method="post">
  <input name="name" value="Lan">
  <input name="city" value="Hồ Chí Minh">
  <button type="submit">Gửi form</button>
</form>
```

Với `method="post"` và không đặt `enctype` khác, trình duyệt thường dùng **`application/x-www-form-urlencoded`** và mã hóa các trường form theo quy tắc browser. Dùng DevTools → Network để xem request method, Content-Type và payload thực tế.

### 12.2. HTML form có file sử dụng multipart

```html
<form action="http://127.0.0.1:8095/inspect"
      method="post" enctype="multipart/form-data">
  <input name="name" value="Lan">
  <input name="file" type="file">
  <button type="submit">Gửi file</button>
</form>
```

Trình duyệt tạo **multipart/form-data có boundary**, gửi các form controls hợp lệ và bytes của file được chọn. Nếu không chọn file, body thực tế và thông tin filename có thể khác ví dụ; hãy đọc Network trace thay vì tự tưởng tượng.

### 12.3. JavaScript FormData: không tự đặt multipart Content-Type

Ví dụ **minh họa trong môi trường same-origin** có endpoint `/inspect`:

```javascript
const data = new FormData();
data.append("name", "Lan");
data.append(
  "file",
  new Blob(["HELLO"], { type: "text/plain" }),
  "hello.txt"
);

const response = await fetch("/inspect", {
  method: "POST",
  body: data
  // KHÔNG tự viết Content-Type: multipart/form-data.
});
console.log(response.status);
```

Browser tự tạo boundary và header phù hợp. Nếu bạn đặt:

```javascript
headers: { "Content-Type": "multipart/form-data" }
```

mà không kèm **đúng boundary tương ứng body**, parser phía server có thể từ chối request. Không tự đặt `Content-Length` từ JavaScript; trình duyệt xử lý framing.

**Giới hạn chạy:** Máy chủ Java local chỉ phục vụ `/inspect`, không cung cấp trang JavaScript ở cùng origin. Muốn chạy đoạn `fetch("/inspect")` đúng như minh họa, bạn cần **một trang được phục vụ cùng origin** hoặc cấu hình CORS thích hợp. Với một file HTML mở từ `file://` hoặc một trang từ origin khác, browser có thể chặn kết quả theo chính sách CORS; xem phần CORS bên dưới. Biểu mẫu điều hướng HTML và `fetch` không có cùng ràng buộc hiển thị response cross-origin.

## 13. Vì sao response vẫn là text/plain dù request là JSON?

Điều này không có gì mâu thuẫn. Trong lab:

```http
POST /inspect HTTP/1.1
Host: 127.0.0.1:8095
Content-Type: application/json
Accept: text/plain
Content-Length: 38

{"name":"Lan","city":"Hồ Chí Minh"}
```

Server **không trả lại một JSON representation**, mà trả **báo cáo chẩn đoán bằng văn bản**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store

method=POST
path=/inspect
Content-Type=application/json
...
```

Đây là **đoạn trích response**, lược bỏ những header như `Content-Length` và nội dung report đầy đủ; **không** dùng làm bản raw wire message hoàn chỉnh.

| Field | Chiều | Mô tả |
| --- | --- | --- |
| **Request `Content-Type: application/json`** | Client → server | Media type của body đang gửi lên |
| **Request `Accept: text/plain`** | Client → server | Response media type client sẵn sàng nhận |
| **Response `Content-Type: text/plain`** | Server → client | Media type của báo cáo mà server thật sự gửi |

Server có thể trả `application/json` trong response nếu nó thiết kế JSON API, nhưng **không bắt buộc response Content-Type giống request Content-Type**. Nếu endpoint không thể cung cấp representation theo `Accept`, nó có thể từ chối bằng `406 Not Acceptable` hoặc xử lý lựa chọn representation theo HTTP semantics và chính sách của nó.

**Còn một ranh giới khác:** HTTP header `Content-Type` chỉ **tuyên bố loại content**. Nó không chứng minh body tuân thủ cú pháp của media type. Server phải **parse và validate** dữ liệu nếu cần xử lý nghiệp vụ.

## 14. Multipart: tên trường, filename, nested content và dữ liệu nhị phân

### 14.1. Content-Disposition bắt buộc phân biệt part

Trong `multipart/form-data`, mỗi part cần `Content-Disposition: form-data` với tham số `name` chỉ tên trường:

```text
--LabBoundary123
Content-Disposition: form-data; name="name"

Lan
```

Với file, part có thể bổ sung `filename`:

```text
--LabBoundary123
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

HELLO
```

**Các đoạn trên là phần trích riêng**, không phải multipart body hoàn chỉnh; khi đưa lên wire, các dòng MIME part và delimiter được phân tách bằng CRLF. Parser cần toàn bộ body, boundary và delimiter kết thúc hợp lệ để tách các part.

`name` cho biết **trường nào**; `filename` cho biết **tên file mà client đề xuất**. Nó **không phải đường dẫn server được phép tin tưởng**. Nếu client đưa `filename="../../secret.txt"`, backend phải loại bỏ/kiểm soát các phần đường dẫn nguy hiểm, đặt tên lưu trữ an toàn và không ghi đè file tùy ý.

### 14.2. Có thể có một JSON part trong multipart

Ví dụ một API muốn gửi file kèm metadata JSON:

```text
--MixedBoundary
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"title":"Demo"}
--MixedBoundary
Content-Disposition: form-data; name="file"; filename="hello.txt"
Content-Type: text/plain

HELLO
--MixedBoundary--
```

Nếu một client đóng gói hợp lệ theo RFC 7578 với CRLF, top-level field sẽ là:

```http
Content-Type: multipart/form-data; boundary=MixedBoundary
```

**Không** đổi top-level `Content-Type` thành `application/json` chỉ vì part `metadata` là JSON. Multipart vẫn có hai parts và một boundary.

### 14.3. Binary file không phải UTF-8 text

File PNG, PDF, ZIP hay các bytes nhị phân khác **có thể chứa những byte không biểu diễn được thành UTF-8 text hợp lệ**. Với multipart upload, server phải đọc bytes của file part mà không vô tình biến dữ liệu qua `new String(bytes, UTF_8)` rồi encode lại.

Máy chủ lab **chỉ dùng file text `HELLO`** vì chức năng preview của nó giải mã toàn bộ body theo UTF-8. Upload file binary vào lab có thể làm preview xuất hiện ký tự thay thế và **không phản ánh trung thực bytes**. Điều đó không có nghĩa chuẩn multipart yêu cầu file phải là text.

### 14.4. Không tin MIME type hay filename do client tự khai

Một attacker có thể gửi:

```http
Content-Disposition: form-data; name="file"; filename="picture.png"
Content-Type: image/png
```

nhưng body file thực tế **không phải PNG**. Backend production cần kiểm soát kích thước, chữ ký file khi phù hợp, quyền truy cập, tên và vị trí lưu, hạn chế thực thi, quét nội dung độc hại tùy rủi ro, và tránh phản hồi các bytes upload không được escape phù hợp.

**Ghi chú chuẩn:** RFC 7578 có quy định về xử lý filename và tương thích tên file không ASCII. Tham số `filename*` theo RFC 5987 **không được dùng trong multipart/form-data theo RFC 7578 §4.2**, dù bạn có thể gặp nó trong các ngữ cảnh HTTP khác. Không áp dụng máy móc cú pháp `Content-Disposition` của response download cho multipart part upload.

## 15. CORS: vì sao JSON fetch dễ gặp preflight còn form HTML thì khác?

Với **same-origin**, browser có thể gửi các request bình thường mà không cần CORS. Với **cross-origin fetch** (ví dụ trang tại `https://app.example.test` gọi `http://127.0.0.1:8095`), browser thực thi chính sách CORS, còn Java HttpClient/curl thông thường **không tự chặn** theo chính sách CORS của trình duyệt.

Một request JavaScript:

```javascript
fetch("https://api.example.test/inspect", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ name: "Lan" })
});
```

thường **cần CORS preflight** nếu cross-origin vì `application/json` không nằm trong ba MIME types Content-Type thuộc nhóm CORS-safelisted. Browser có thể gửi:

```http
OPTIONS /inspect HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type

```

Để browser chấp nhận cross-origin request theo CORS, response phải đáp ứng các điều kiện về `Access-Control-Allow-Origin` và, với preflight, method/headers được cho phép. Không phải cứ trả `OPTIONS 200` hay `OPTIONS 204` là hợp lệ.

### 15.1. Nhóm Content-Type thường có thể không kích hoạt preflight

Theo quy tắc CORS-safelisted request header về Content-Type, các MIME types liên quan gồm:

- `application/x-www-form-urlencoded`;
- `multipart/form-data`;
- `text/plain`.

Nhưng **Content-Type safelisted không bảo đảm cả request là simple request**: method, các headers khác, giá trị/header restrictions và bối cảnh bảo mật vẫn quan trọng. Một header tùy chỉnh như `X-API-Key` có thể dẫn đến preflight dù request body là form.

### 15.2. HTML form navigation khác fetch đọc response

Form HTML có thể gửi cross-origin request theo quy tắc điều hướng biểu mẫu, nhưng JavaScript từ origin khác **không mặc nhiên đọc được response** vì chính sách same-origin/CORS. Các endpoint thay đổi trạng thái cần bảo vệ **CSRF** phù hợp; việc chỉ chấp nhận `application/x-www-form-urlencoded` hoặc `multipart/form-data` **không thay thế** chống CSRF.

Server local của bài **không thiết lập CORS**. Nếu trình duyệt báo CORS trong khi curl nhận `200`, hãy đọc preflight/response và origin thay vì kết luận Content-Type của multipart sai.

## 16. Thử lỗi: 400, 405, 413 và 415

Máy chủ học tập được thiết kế để minh họa **một vài lỗi có thể tái hiện**. Những kết quả khác còn phụ thuộc cách HTTP stack xử lý framing và chính sách endpoint.

### 16.1. 405 Method Not Allowed: nhầm method

```bash
curl --http1.1 -i http://127.0.0.1:8095/inspect
```

Server chỉ nhận POST, nên thường trả:

```http
HTTP/1.1 405 Method Not Allowed
Allow: POST
Content-Type: text/plain; charset=utf-8

Use POST
```

Đây là **mẫu trích minh họa**; các header framing thực tế do HttpServer tạo. `Allow` là field phải có ở response `405` theo HTTP semantics để nêu methods được hỗ trợ.

### 16.2. 415 Unsupported Media Type: request body được gắn loại không hỗ trợ

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/xml' \
  --data-binary '<note/>' \
  http://127.0.0.1:8095/inspect
```

Trong lab, top-level media type `application/xml` không thuộc ba loại chấp nhận, nên handler trả **`415`**. Một API khác có thể hỗ trợ XML; `415` không có nghĩa XML là loại media type không hợp lệ trên toàn Internet.

### 16.3. 400 Bad Request: multipart thiếu boundary parameter

```bash
curl --http1.1 -i \
  -H 'Content-Type: multipart/form-data' \
  --data-binary 'not-a-valid-multipart-body' \
  http://127.0.0.1:8095/inspect
```

Trong lab, nhánh kiểm tra sơ bộ thấy **thiếu tham số `boundary`** và trả **`400`**. Nếu tự thêm một boundary bất kỳ nhưng body không khớp, lab hiện **chưa kiểm tra nội dung ấy**, còn một multipart parser thật phải kiểm tra định dạng và có thể từ chối.

### 16.4. 413 Content Too Large

Server giới hạn body **8 KiB**. Nếu request vượt 8192 byte, handler dự kiến trả **`413 Content Too Large`**. Một HTTP server production có thể giới hạn ngay ở proxy/transport hoặc dựa vào `Content-Length` trước khi đọc body, nhưng lab cố ý đọc tối đa **8193 byte** để phát hiện vượt ngưỡng.

Không thử bằng file lớn có dữ liệu cá nhân. Sử dụng dữ liệu giả và ghi chính xác kích thước bạn đã gửi.

### 16.5. Parse error nghiệp vụ không đồng nghĩa với 415

| Tình huống | Một status có thể phù hợp | Lý do |
| --- | --- | --- |
| Method không được phép với endpoint | **`405`** + Allow | Sai method |
| Media type request không được endpoint hỗ trợ | **`415`** | Sai Content-Type theo hợp đồng |
| Multipart thiếu boundary bắt buộc | **`400`** | Message không đủ thông tin để parse |
| Body quá giới hạn server | **`413`** | Request content vượt giới hạn |
| JSON sai cú pháp nhưng Content-Type đúng | Có thể **`400`** | Cần parser JSON thật phát hiện cú pháp sai |
| JSON hợp lệ nhưng dữ liệu không qua validation | Có thể **`422 Unprocessable Content`** | Media type/cú pháp hiểu được nhưng chỉ dẫn/nội dung không xử lý được |
| Không có quyền gửi request | **`401`/`403`** tùy tình huống | Content-Type không thay xác thực/ủy quyền |
| Server không lắng nghe cổng | **Không có HTTP status** | Connection refused/timeout |

**Giới hạn quan trọng:** Lab **không parse JSON thật**, nên gửi body sai cú pháp cùng `Content-Type: application/json` có thể nhận `200`. Một status 200 từ **echo server** chỉ chứng minh handler đã nhận và báo cáo bytes, **không chứng minh request hợp lệ với một JSON API production**.

## 17. Bảo mật khi upload và xử lý biểu mẫu

Khi chuyển từ lab sang server thật, cần kiểm tra:

1. **Giới hạn kích thước tổng request**, từng part, số part và giới hạn file, cả khi client không gửi `Content-Length`.
2. **Không tin `filename`**: loại bỏ path segments và tên nguy hiểm; dùng đường dẫn lưu trữ do server kiểm soát.
3. **Không tin `Content-Type` client khai**: kiểm tra loại file bằng dữ liệu thực nếu nghiệp vụ yêu cầu; có whitelist phù hợp.
4. **Không tự ý giải mã binary bytes thành String**; giữ nguyên dữ liệu file và xử lý theo encoding/media type thực.
5. **Bảo vệ CSRF** với browser state-changing endpoints nếu dùng session/cookie; cấu hình CORS không thay thế authorization hoặc CSRF defense.
6. **Không log nguyên request body chứa secrets**; áp dụng redaction, retention và quyền đọc log.
7. **Kiểm soát dữ liệu đầu vào**: JSON schema, form field length, repeated keys, Unicode, Content-Disposition và số lượng parts.
8. **Tránh request smuggling/framing ambiguity**: tuân thủ HTTP/1.1 rules về `Content-Length`/`Transfer-Encoding` và cấu hình proxy đồng nhất.

**Đừng đặt token vào URL query** rồi nghĩ chuyển sang multipart sẽ bảo mật hơn. Authentication và HTTPS là những lớp riêng; media type của body **không tự tạo mã hóa hoặc quyền truy cập**.

## 18. Cache, redirect và content negotiation trong bài upload

### 18.1. Cache-Control của response thử nghiệm

Lab trả:

```http
Cache-Control: no-store
```

để yêu cầu cache **không lưu response** theo quy tắc. Nhưng `no-store` **không chứng minh dữ liệu chưa từng vào bộ nhớ server, log, mạng hoặc lịch sử máy người dùng**; nó là chỉ dẫn HTTP caching.

POST **không mặc nhiên không bao giờ cacheable** theo toàn bộ HTTP semantics, nhưng việc cache response POST và tái sử dụng bị ràng buộc bởi các điều kiện cụ thể. Không coi POST response của lab là một stored representation có thể dùng thay cho GET.

### 18.2. POST nhận 201 hay redirect?

Endpoint thật có thể:

```http
HTTP/1.1 201 Created
Location: /uploads/17
```

để báo **đã tạo tài nguyên**. `Location` trong `201` **không phải redirect 3xx**.

Hoặc nó có thể trả:

```http
HTTP/1.1 303 See Other
Location: /uploads/17
```

để hướng user agent tới một tài nguyên khác thường được lấy bằng `GET`/`HEAD`. Với `307` hoặc `308`, nếu client tự động theo redirect, method/body không được đổi theo yêu cầu của hai mã ấy. **Không tự lặp lại POST có file lớn sang origin khác** mà không xem chính sách redirect và quyền riêng tư.

### 18.3. Content negotiation ảnh hưởng response, không đổi body request

Client gửi request có:

```http
Content-Type: multipart/form-data; boundary=LabBoundary123
Accept: application/json
```

đang nói **request là multipart**, còn client **muốn response JSON**. Origin có thể trả JSON response nếu hỗ trợ. Khi có nhiều selected representations, `Vary` cùng các request fields liên quan giúp cache chọn đúng stored response.

**Đừng coi query `?format=json`, `Accept: application/json` và `Content-Type: application/json` là ba thứ tương đương**. Chúng nằm ở các vị trí khác nhau và có ý nghĩa theo HTTP/API contract.

## 19. HTTP/1.1, HTTP/2 và HTTP/3: media type không thay nghĩa

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/target | Request-line + `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers tương tự |
| Content-Type | HTTP field line | HTTP field trong HEADERS block | HTTP field trong HEADERS block |
| Body JSON/form/multipart | HTTP message content | DATA frames trên HTTP/2 stream | DATA frames trên QUIC stream |
| Header encoding | Dòng CRLF | HPACK | QPACK |
| Transport | TCP | TCP | QUIC |
| Multipart boundary | Trong top-level Content-Type và body | **Vẫn trong representation data** | **Vẫn trong representation data** |
| Transfer-Encoding chunked | Có thể dùng framing HTTP/1.1 | **Không dùng chunked** | **Không dùng chunked** |

Với HTTP/2 hoặc HTTP/3, một request có thể được mô tả **logic** như:

```text
:method: POST
:scheme: https
:authority: api.example.test
:path: /inspect
content-type: multipart/form-data; boundary=LabBoundary123

DATA: [multipart representation bytes]
```

Đây **không phải wire dump HTTP/2/3**, chỉ là cách diễn giải để đọc. Không viết `POST /inspect HTTP/1.1` như một dòng raw thực sự trên HTTP/2 hoặc HTTP/3. Ngữ nghĩa `Content-Type` của request và các per-part headers **không đổi**, nhưng framing/transport thay đổi.

### 19.1. Vì sao lỗi network không phải lỗi Content-Type?

| Quan sát | Có response HTTP? | Điều cần xử lý |
| --- | --- | --- |
| `HTTP/1.1 415 Unsupported Media Type` | **Có** | Media type không được chấp nhận |
| `HTTP/1.1 400 Bad Request` | **Có** | Request thiếu thông tin/cú pháp không hợp lệ |
| Connection refused | **Không** | Server chưa chạy/sai port |
| TLS handshake failure | **Không nhất thiết** | Kết nối bảo mật không hoàn thành |
| HTTP/2 stream reset | Có thể chưa nhận final response | Lỗi stream/transport, không suy 415 |
| Timeout sau POST | Có thể server đã xử lý request | Đối soát trạng thái trước khi retry, nhất là POST không idempotent |

## 20. Sơ đồ ba POST độc lập cùng endpoint

```mermaid
sequenceDiagram
    autonumber
    participant C as curl / Java HttpClient
    participant S as Lab server /inspect
    C->>S: POST application/json (38 byte)
    Note over S: Chỉ ghi nhận Content-Type và bytes
    S-->>C: 200 text/plain, báo cáo JSON request
    C->>S: POST application/x-www-form-urlencoded (38 byte)
    Note over S: Thấy raw chuỗi name=...&city=...
    S-->>C: 200 text/plain, báo cáo form request
    C->>S: POST multipart/form-data, boundary=LabBoundary123 (210 byte)
    Note over S: Thấy delimiter và per-part headers
    S-->>C: 200 text/plain, báo cáo multipart request
```

**Sơ đồ biểu diễn ba request độc lập, không phải một request gồm ba bodies.** Body multipart 210 byte chỉ áp dụng cho mẫu boundary cố định; nếu dùng `curl -F` thì boundary và byte count thực tế có thể khác.

### 20.1. Luồng suy luận để chọn parser

```mermaid
flowchart TD
    A["Server nhận POST /inspect"] --> B{"Content-Type top-level?"}
    B -->|"application/json"| C["Parser JSON cho object/array/value"]
    B -->|"application/x-www-form-urlencoded"| D["Form decoder: key/value, percent, +"]
    B -->|"multipart/form-data"| E{"Có boundary hợp lệ và trùng body?"}
    E -->|"Có"| F["Multipart parser: parts, Content-Disposition, bytes"]
    E -->|"Không"| G["400 hoặc lỗi parse phù hợp"]
    B -->|"Loại không hỗ trợ"| H["415 Unsupported Media Type"]
    C --> I["Validation nghiệp vụ, authorization, xử lý"]
    D --> I
    F --> I
```

**Sơ đồ thứ hai mô tả một backend thực sự có parser**. Server Java demo của phần 4 **chỉ echo bytes**, chưa triển khai các node parser/validation này. Đừng hiểu sơ đồ là mã Java demo đã làm hết những bước đó.

## 21. Worksheet: thu thập trace và so sánh

Chạy từng lệnh và điền bảng **bằng dữ liệu bạn quan sát**, không chỉ sao chép giá trị kỳ vọng:

| Trường | JSON | URL-encoded form | Multipart |
| --- | --- | --- | --- |
| Method | … | … | … |
| Request URL/target | … | … | … |
| Request Content-Type | … | … | … |
| Content-Length header | … / không có | … / không có | … / không có |
| Transfer-Encoding | … / không có | … / không có | … / không có |
| Actual body bytes từ server | … | … | … |
| Request body preview | … | … | … |
| Có boundary? | … | … | … |
| Có Content-Disposition per part? | … | … | … |
| Có filename? | … | … | … |
| Response status | … | … | … |
| Response Content-Type | … | … | … |
| Giới hạn quan sát | … | … | … |

Nguồn bằng chứng có thể là `curl -v`, `curl --trace-ascii -`, Java `HttpClient` và text response của lab. Dấu `>` hoặc `<` trong verbose output của curl là **ký hiệu hướng giao tiếp do công cụ hiển thị**, không phải literal bytes của HTTP start-line.

### 21.1. Một bảng mẫu (giá trị dự kiến, không phải số đo của bạn)

| Mục | JSON (curl data-binary) | Form (curl data-raw) | Multipart cố định (Java client) |
| --- | --- | --- | --- |
| Method | POST | POST | POST |
| Target | `/inspect` | `/inspect` | `/inspect` |
| Top-level Content-Type | `application/json` | `application/x-www-form-urlencoded` | `multipart/form-data; boundary=LabBoundary123` |
| Byte body | **38** | **38** | **210** |
| Part Content-Type | Không có | Không có | `text/plain` cho file |
| Field name | JSON property `name` | Form key `name` | Part `name="name"` |
| File part | Không có | Không có | `hello.txt`, `HELLO` |
| Response trong lab | `200 text/plain` | `200 text/plain` | `200 text/plain` |

**Lưu ý:** Với Java publisher `ofByteArrays`, cách framing HTTP/1.1 có thể là chunked, nên Content-Length request header **có thể không có** dù lab đếm **210 byte multipart content**. Đây là một khác biệt hợp lệ giữa **độ dài content** và **cách truyền content qua HTTP/1.1**.

## 22. Những lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| JSON body được xử lý như một field tên cả chuỗi JSON | Đặt form Content-Type cho JSON bytes | Dùng `application/json` và JSON parser phù hợp |
| Form value `Ho+Chi+Minh` hiện dấu cộng literal | Không dùng form-urlencoded decoder đúng cách | Decode theo quy ước form, không thay mọi `+` trong URI tùy tiện |
| Ký tự Việt bị lỗi | Encoding không phải UTF-8 hoặc decode hai lần | Kiểm tra raw bytes và quy tắc charset |
| Multipart không tách được part | Header boundary thiếu hoặc không khớp delimiter | Để công cụ tạo boundary và kiểm tra raw body |
| `Content-Type: multipart/form-data` nhưng không có `boundary` | Tự gán header trong browser/fetch | Bỏ header thủ công; để browser tự tạo |
| Upload file `HELLO` nhưng request body >5 byte | Multipart còn per-part headers và delimiters | Phân biệt file bytes và whole-body bytes |
| `Content-Length` khác số ký tự | UTF-8, percent encoding hoặc multipart framing | Đếm bytes thực, không đếm ký tự |
| Multipart request có `Transfer-Encoding: chunked` | HTTP/1.1 framing do publisher quyết định | Không nhầm chunk sizes với multipart boundary |
| Server echo trả 200 cho JSON sai cú pháp | Echo server chưa parse JSON | Dùng JSON parser thực và validation |
| 415 khi gửi XML | Lab không hỗ trợ media type XML | Đọc API contract; sửa Content-Type/body |
| 400 khi thiếu boundary | Multipart thiếu parameter bắt buộc | Để curl/browser tạo header |
| 405 khi dùng GET /inspect | Lab chỉ chấp nhận POST | Gửi đúng method, xem Allow |
| 413 khi gửi file lớn | Vượt limit 8 KiB của lab | Giảm dữ liệu demo; production phải giới hạn theo chính sách |
| Curl thành công nhưng fetch bị chặn | Browser CORS policy | Kiểm tra Origin/preflight/Access-Control-Allow-* |
| Form submit làm thay đổi tài nguyên không mong muốn | Cross-site form hoặc thiếu CSRF defense | Dùng CSRF protection và authorization |
| Filename có `../` trong upload | Input client không đáng tin | Sanitize/tự sinh tên và khóa đường dẫn lưu |
| POST timeout rồi retry tạo trùng | POST không mặc định idempotent | Đối soát hoặc dùng idempotency key theo hợp đồng |
| H2/h3 trace không có raw request-line HTTP/1.1 | HTTP/2/3 dùng pseudo-headers | Đọc version và HEADERS/DATA thay vì suy CRLF |

## 23. Bài tập tự làm

### Bài 1 — Nhận diện Content-Type

Ba requests cùng POST tới `/inspect` có headers lần lượt `application/json`, `application/x-www-form-urlencoded` và `multipart/form-data; boundary=B123`. Mỗi header mô tả điều gì?

### Bài 2 — JSON bytes

Body là `{"name":"Lan","city":"Hồ Chí Minh"}` mã hóa UTF-8, không thêm newline. `Content-Length` trong HTTP/1.1 request có framing length là bao nhiêu?

### Bài 3 — Form URL-encoded

Raw body `name=Lan&city=H%E1%BB%93+Ch%C3%AD+Minh` dài bao nhiêu byte và giá trị `city` sau form decoding là gì?

### Bài 4 — Dấu cộng

Giải mã ba form values: `A+B`, `A%20B`, `A%2BB`. Những giá trị nào giống nhau sau form decoding?

### Bài 5 — Query hay body?

So sánh `GET /inspect?name=Lan` với `POST /inspect` có body `name=Lan` và Content-Type form-urlencoded. Hai chuỗi `name=Lan` nằm ở đâu?

### Bài 6 — Boundary

Vì sao `Content-Type: multipart/form-data` mà không có boundary thường không đủ để parse multipart? Delimiter của boundary `B123` trông thế nào?

### Bài 7 — Kích thước file khác request

Một multipart body cố định có trường text `Lan` và file `HELLO` 5 byte, đồng thời có part headers và delimiters. Có được đặt `Content-Length: 8` vì 3+5=8 không?

### Bài 8 — Hai tầng Content-Type

Request có top-level `multipart/form-data; boundary=B123` nhưng file part có `Content-Type: application/pdf`. Toàn request là PDF hay multipart?

### Bài 9 — JavaScript FormData

Khi gửi `fetch(url, { method: "POST", body: formData })`, có nên tự đặt `Content-Type: multipart/form-data` không? Vì sao?

### Bài 10 — JSON part

Một metadata part chứa JSON còn part thứ hai chứa ảnh. Top-level Content-Type nên là gì và JSON part có thể khai báo gì?

### Bài 11 — Filename bảo mật

Client gửi `filename="../../admin.txt"`. Server có được dùng nguyên filename làm path lưu trên ổ đĩa không?

### Bài 12 — 415 hay 400?

Lab nhận `Content-Type: application/xml`, body XML hợp lệ. Lab trả status nào? Nếu nhận `multipart/form-data` mà thiếu boundary, nó trả status nào?

### Bài 13 — Echo server có phải parser?

Gửi body `{broken-json` cùng `Content-Type: application/json`, lab có thể trả 200. Điều đó chứng minh JSON hợp lệ không?

### Bài 14 — CORS

Một trang web khác origin gửi fetch JSON tới lab. Curl nhận 200 nhưng browser chặn. Có phải chắc chắn lỗi multipart/JSON encoding không?

### Bài 15 — Framing

Một HTTP/1.1 POST dùng `Transfer-Encoding: chunked` và body sau khi giải khung là multipart. Vì sao server vẫn cần boundary trong Content-Type?

### Bài 16 — Response Content-Type

Client gửi `Content-Type: application/json`, `Accept: text/plain` và nhận `Content-Type: text/plain`. Request có tự chuyển thành text/plain không?

### Bài 17 — Timeout sau POST

Một request upload POST bị timeout trước khi client nhận response. Có chắc origin chưa nhận file? Retry y hệt có chắc không tạo trùng?

### Bài 18 — Trace thực tế

Chạy cả ba request từ curl hoặc Java, điền worksheet, rồi tìm một điểm khác giữa **mẫu raw HTTP** trong bài và **traces thực tế**. Nêu nguyên nhân có thể kiểm chứng được.

## 24. Đáp án và giải thích

**Bài 1.** JSON object/array/value → `application/json`; tên-giá trị percent-encoded theo quy ước form → `application/x-www-form-urlencoded`; một body có nhiều parts/delimiters → `multipart/form-data`. Cả ba mô tả **request content**, không phải response parser mặc định.

**Bài 2.** **38 byte UTF-8**. Java `String.length()` của ví dụ là 35 code units; số bytes lớn hơn vì ký tự Việt có multibyte UTF-8.

**Bài 3.** **38 byte ASCII** trong raw form body; `city` sau form decoding là **`Hồ Chí Minh`**.

**Bài 4.** `A+B` và `A%20B` cùng giải mã thành **`A B`**; `A%2BB` giải mã thành **`A+B`** với dấu cộng literal.

**Bài 5.** Với GET, `name=Lan` nằm **trong query của request target**. Với POST, nó nằm **trong request body**, được diễn giải bằng `application/x-www-form-urlencoded` khi parser phù hợp.

**Bài 6.** Boundary cho biết parser phải tìm delimiter nào giữa các parts. Với `B123`, một delimiter thông thường là **`--B123`**, còn delimiter kết thúc là **`--B123--`**, với CRLF hợp lệ.

**Bài 7.** **Không.** Content-Length tính **toàn bộ body multipart**, gồm boundary delimiters, part headers, CRLF và part content. Ví dụ cố định ở phần 8 có **210 byte**, dù part bodies chỉ là 3 và 5 byte.

**Bài 8.** Toàn bộ request vẫn là **multipart/form-data**; `application/pdf` chỉ mô tả **file part**.

**Bài 9.** **Không.** Browser tự đặt Content-Type kèm đúng boundary cho FormData. Header thủ công thiếu/mismatch boundary có thể làm server không parse được.

**Bài 10.** Top-level **`multipart/form-data; boundary=...`**. JSON part có thể khai báo **`Content-Type: application/json`** riêng, bên cạnh file part.

**Bài 11.** **Không.** Filename là input không đáng tin; phải kiểm soát/sanitize tên và đường dẫn lưu, có thể tự sinh tên server-side.

**Bài 12.** Trong lab: **`415 Unsupported Media Type`** với XML, **`400 Bad Request`** với multipart thiếu boundary. Đây là chính sách/kiểm tra của server lab, không phải mọi API phải dùng chính xác cùng đường xử lý.

**Bài 13.** **Không.** Lab chỉ echo bytes và top-level media type, **không parse JSON**, nên response 200 không chứng minh body hợp lệ.

**Bài 14.** **Không.** Browser có CORS policy; `application/json` cross-origin thường dẫn tới preflight, trong khi curl không áp dụng CORS. Cần xem Origin, OPTIONS và response `Access-Control-Allow-*`.

**Bài 15.** Chunked chỉ xác định **framing HTTP/1.1**. Sau khi giải chunked, body vẫn là **multipart content**; parser multipart cần boundary riêng để tách các parts.

**Bài 16.** **Không.** Request body vẫn JSON vì request Content-Type khai báo JSON và bytes được gửi là JSON; response body là text/plain theo lựa chọn của server.

**Bài 17.** Không chắc origin chưa nhận/xử lý. POST không mặc định idempotent; cần **đối soát trạng thái** hoặc cơ chế idempotency phù hợp thay vì tự retry mù quáng.

**Bài 18.** Đáp án tùy trace. Ví dụ `curl -F` tự sinh boundary dài khác `LabBoundary123`, nên `Content-Length` có thể khác 210. Java `ofByteArrays` có thể dùng chunked framing, khiến request không có Content-Length header dù body 210 byte.

## 25. Rubric tự chấm (100 điểm)

| Tiêu chí | Điểm | Minh chứng |
| --- | ---: | --- |
| Gửi đúng đủ 3 media types | 20 | Traces JSON, form URL-encoded, multipart |
| Hiểu Content-Type vs Accept | 10 | Phân biệt request và response fields |
| Đọc đúng bytes và framing | 20 | 38/38/210 byte theo mẫu, hoặc số đo thực kèm giải thích |
| Phân tích multipart part headers và boundary | 20 | Content-Disposition, name, filename, part Content-Type |
| Thực hành curl/Java/Browser | 10 | Một nguồn trace thực tế và ví dụ Java/DevTools nếu chọn |
| Phân biệt lỗi và CORS | 10 | 400/405/413/415, browser preflight vs curl |
| Bảo mật và trình bày | 10 | Không upload dữ liệu thật; giới hạn filename/file/CSRF |
| **Tổng** | **100** | Giải thích dựa trên dữ liệu quan sát, không tự suy metadata |

## 26. Checklist trước khi nộp

- [ ] Đã khởi chạy `ContentTypeLabServer` và xác nhận endpoint `/inspect` đang nghe trên loopback.
- [ ] Đã gửi JSON với `application/json`, quan sát body và byte count.
- [ ] Đã gửi form URL-encoded với `application/x-www-form-urlencoded`.
- [ ] Đã gửi multipart với `multipart/form-data; boundary=...` được tạo đúng.
- [ ] Đã phân biệt top-level Content-Type với Content-Type của file part.
- [ ] Đã nhận diện `Content-Disposition: form-data; name="..."` và `filename` nếu có.
- [ ] Đã đếm bytes content theo UTF-8, không chỉ đếm ký tự.
- [ ] Đã giải thích vì sao form có `+`/percent-encoding và multipart có delimiter.
- [ ] Không tự đặt multipart Content-Type thiếu boundary với browser FormData.
- [ ] Đã đối chiếu `Content-Length`, `Transfer-Encoding` và actual body bytes khi quan sát được.
- [ ] Đã giải thích vì sao echo server 200 chưa bảo đảm JSON/multipart body hợp lệ.
- [ ] Đã phân biệt lỗi 400/405/413/415 với network failure và browser CORS.
- [ ] Đã đọc response Content-Type khác với request Content-Type khi thích hợp.
- [ ] Không dùng filename do client cung cấp để xây path lưu một cách thiếu kiểm soát.
- [ ] Không upload file cá nhân, mật khẩu, cookie, token hoặc mã độc.
- [ ] Đã làm 18 bài tập hoặc ghi rõ phần chưa thử, điền worksheet và tự chấm rubric.

## Ghi nhớ

- **JSON:** body là JSON bytes, request header thường **`Content-Type: application/json`**.
- **Form URL-encoded:** body là các cặp tên/giá trị được encode; **`+` và percent escapes** cần được decode đúng theo quy ước biểu mẫu.
- **Multipart:** body có **nhiều parts**, yêu cầu top-level **`boundary`**; mỗi part có **`Content-Disposition`** và có thể có **`Content-Type`** riêng.
- **File bytes không bằng whole multipart body bytes.** `Content-Length` tính toàn body multipart, bao gồm delimiters và part headers.
- **Browser FormData tự tạo Content-Type kèm boundary**. Đừng gắn header `multipart/form-data` thủ công thiếu boundary.
- **Request Content-Type khác response Content-Type và khác Accept.** Server có thể nhận JSON nhưng trả text/plain.
- **HTTP/1.1 chunked khác multipart boundary**; HTTP/2/3 thay framing nhưng không thay ý nghĩa media types.
- **Status 415** liên quan media type không được hỗ trợ; **400** liên quan request sai cú pháp/thông tin; **413** quá lớn; **405** sai method trên target.
- **Echo server không thay JSON parser/multipart parser.** Hãy validate dữ liệu, giới hạn file, kiểm soát authorization, CSRF và filename trong ứng dụng thật.
- **Đối chiếu trace thực tế** thay vì giả định mọi client có cùng boundary, charset hay Content-Length header.

### Tài liệu chuẩn và công cụ

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Content-Type, Accept, methods, status codes, representations và content negotiation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/message framing, Content-Length và Transfer-Encoding.
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578): boundary, part Content-Disposition, file fields, encoding và filename.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON syntax và UTF-8 cho trao đổi giữa hệ thống.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): application/x-www-form-urlencoded parser/serializer và percent-encoding.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser requests, FormData, CORS và CORS-safelisted request headers.
- [WHATWG HTML Standard](https://html.spec.whatwg.org/): HTML form submission và enctype.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): no-store, validation và Vary.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, streams và HTTP semantics.
- [Java SE 11 — HttpServer](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): HTTP server loopback cho bài lab.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): gửi body qua BodyPublisher và đọc response.
