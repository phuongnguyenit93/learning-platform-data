# Phân biệt mã hóa ký tự, mã hóa URL, nén dữ liệu và mã hóa bảo mật

Trong giao tiếp HTTP, những từ như **encode**, **decode**, **compress**, **encrypt** đều liên quan đến cách biến đổi dữ liệu, nhưng chúng giải quyết **bốn bài toán khác nhau**. Một request có thể mang JSON được mã hóa ký tự bằng UTF-8, có tham số URL dùng percent-encoding, body được nén gzip và toàn bộ giao tiếp diễn ra qua HTTPS được bảo vệ bằng TLS. Không phép biến đổi nào thay thế hoàn toàn cho phép biến đổi còn lại.

Bài học thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Từ URL, method, status code, header, body cho tới phiên bản HTTP và kết nối, chúng ta sẽ đọc đúng vai trò của **character encoding**, **URL encoding**, **content coding/nén** và **mã hóa bảo mật**, biết khi nào dùng mỗi kỹ thuật, và cách chẩn đoán lỗi khi client–server trao đổi dữ liệu sai ngữ nghĩa.

## 1. Bốn câu hỏi, bốn cơ chế

Hãy phân biệt bằng câu hỏi cơ bản:

| Cơ chế | Câu hỏi cần giải quyết | Ví dụ | Có giúp giữ bí mật? |
|---|---|---|---|
| **Mã hóa ký tự** (*character encoding*) | Chuỗi Unicode được biểu diễn bằng byte nào? | UTF-8, UTF-16 | Không |
| **Mã hóa URL** (*percent/form encoding*) | Ký tự dữ liệu được đặt an toàn và không mơ hồ vào một **thành phần URL** như thế nào? | `%20`, `%C3%A0`, `%26`, dấu `+` trong form | Không |
| **Nén dữ liệu** (*compression*) | Làm cách nào giảm byte cần truyền/lưu? | gzip, br, zstd khi được hỗ trợ | Không |
| **Mã hóa bảo mật** (*encryption*) | Làm cách nào người không có khóa không đọc được nội dung? | TLS cho HTTPS; mã hóa ứng dụng khi có yêu cầu riêng | Có, trong phạm vi và mô hình đe dọa phù hợp |

Ví dụ cùng một từ tiếng Việt `Cà phê`:

- **UTF-8** quy định byte biểu diễn `à` và `ê`.
- **Percent-encoding** giúp đưa những byte đó vào query hoặc path dưới dạng `%C3%A0`, `%C3%AA`, không lẫn với dấu phân cách URL.
- **gzip** có thể nén một JSON body chứa từ ấy; kết quả là **byte nén**, không phải văn bản đọc được trực tiếp.
- **TLS** bảo vệ byte của thông điệp khi truyền giữa các điểm kết nối HTTPS được xác thực; nó không tự thay đổi giá trị nghiệp vụ `"Cà phê"`.

Không nên gọi cả bốn chung là “mã hóa” mà bỏ qua mục đích. Ví dụ “đã URL-encode password” **không có nghĩa** password đã được bảo vệ trước người quan sát hoặc người có quyền đọc log.

### Nhìn theo lớp xử lý

```mermaid
flowchart TD
    A["Giá trị ứng dụng: Cà phê"] --> B["Serializer: tạo JSON nếu body cần JSON"]
    B --> C["Character encoding: ký tự → UTF-8 bytes"]
    C --> D["Content coding tùy chọn: gzip/br"]
    D --> E["HTTP framing: body, header, stream"]
    E --> F["TLS khi dùng HTTPS"]
    F --> G["Kết nối mạng"]
    G --> H["Phía nhận: xác thực và giải TLS"]
    H --> I["HTTP framing và content decoding"]
    I --> J["UTF-8 decoding, JSON parser"]
    J --> K["Dữ liệu ứng dụng"]
```

**URL encoding là một nhánh riêng:** nó được áp dụng trên **thành phần URL** khi xây dựng đường dẫn/query, không phải là bước bắt buộc cho mọi JSON body. Đường đi trên sơ đồ là ví dụ khi body là JSON và có nén; có những request không có body hoặc không bật content coding.

## 2. Mã hóa ký tự: từ Unicode thành byte

Trong chương trình, chuỗi là các ký tự/giá trị Unicode. Trên mạng, HTTP truyền **byte**. Bên gửi và bên nhận cần cùng quy tắc chuyển đổi.

Xét chuỗi:

```text
Cà phê & trà
```

Khi mã hóa thành UTF-8, có thể biểu diễn byte dưới dạng hex:

```text
Ký tự: C   à     ␠  p  h  ê     ␠  &  ␠  t  r  à
Hex:    43  C3 A0 20 70 68 C3 AA 20 26 20 74 72 C3 A0
```

Ký hiệu `␠` chỉ dấu cách; `C3 A0` là **hai byte** UTF-8 của `à`, còn `C3 AA` là hai byte của `ê`. Toàn chuỗi có **12 Unicode code point** và **15 byte UTF-8**, vì một số ký tự không phải ASCII dùng nhiều byte.

Không phải cứ một ký tự bằng một byte. Cũng không được mặc định:

- `String.length()` trong Java luôn bằng số Unicode code point (Java đếm UTF-16 code unit).
- Số code point luôn bằng số “ký tự người dùng nhìn thấy” (grapheme cluster có thể gồm nhiều code point).
- `Content-Length` bằng số ký tự trong body (nó tính byte theo ngữ nghĩa HTTP).

### UTF-8, UTF-16 và byte gốc

Hai cách encoding khác nhau có thể tạo dãy byte khác nhau từ cùng chuỗi. Khi một bên gửi UTF-8 nhưng bên kia đọc như một encoding khác, chữ có thể thành `CÃ  phÃª` hoặc ký tự thay thế `�`. Đây là **lỗi giải mã ký tự**, không phải do TLS “giải mã sai”.

Ví dụ Java:

```java
import java.nio.charset.StandardCharsets;

public class Utf8Example {
    public static void main(String[] args) {
        String original = "Cà phê & trà";
        byte[] bytes = original.getBytes(StandardCharsets.UTF_8);

        System.out.println(bytes.length); // 15

        String restored = new String(bytes, StandardCharsets.UTF_8);
        System.out.println(restored); // Cà phê & trà

        // Byte hex để đối chiếu, không phải byte ASCII của chuỗi hex:
        for (byte b : bytes) {
            System.out.printf("%02X ", b & 0xFF);
        }
    }
}
```

**Không dùng `new String(binaryFileBytes, UTF_8)` với file ảnh/PDF/ZIP tùy ý.** Chuyển byte nhị phân thành chuỗi rồi encode lại có thể làm thay đổi dữ liệu. Media type của nội dung, không phải việc “HTTP dùng byte”, quyết định có cần decoder ký tự.

## 3. `charset`, `Content-Type` và quy tắc của từng định dạng

HTTP dùng header `Content-Type` để mô tả media type của representation. Với một số media type văn bản, tham số `charset` chỉ cách giải mã byte thành ký tự:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Cà phê & trà
```

Client cần giải body text theo UTF-8. Một trang HTML có thể dùng:

```http
Content-Type: text/html; charset=utf-8
```

và bên trong tài liệu cũng có:

```html
<meta charset="utf-8">
```

Cần tránh metadata mâu thuẫn với byte thực tế. Với HTML, cách phát hiện encoding còn chịu các quy tắc chuyên biệt của định dạng và trình duyệt.

Với JSON trao đổi giữa các hệ thống:

```http
Content-Type: application/json
```

RFC 8259 yêu cầu dùng **UTF-8** cho JSON trao đổi giữa các hệ thống không thuộc cùng một hệ sinh thái đóng; đăng ký `application/json` **không định nghĩa tham số `charset`**. Vì vậy không nên bắt buộc JSON chỉ hợp lệ khi thêm `; charset=utf-8`. Quan trọng nhất là body thực sự được encode đúng.

Với XML, encoding còn phụ thuộc quy tắc XML và khai báo như:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Cà phê</message>
```

**Không tồn tại quy tắc “mọi HTTP text mặc định UTF-8” áp dụng vô điều kiện cho tất cả media type.** Phải dựa vào định dạng và hợp đồng tích hợp.

### `Content-Language` không phải charset

```http
Content-Language: vi
Content-Type: text/plain; charset=utf-8
```

`vi` mô tả **ngôn ngữ tự nhiên của nội dung**, còn `utf-8` mô tả encoding byte của văn bản. Nội dung tiếng Việt có thể được gửi theo nhiều kiểu mã ký tự khác nhau; chọn UTF-8 giúp tương thích, nhưng `Content-Language: vi` không tự ép byte thành UTF-8.

## 4. Mã hóa URL: percent-encoding trên từng thành phần

URL có **cấu trúc cú pháp**: scheme, authority/host, path, query và fragment. Những ký tự như `?`, `#`, `&` hoặc `=` có thể mang vai trò dấu phân cách **ở những ngữ cảnh nhất định**. Nếu chúng nằm trong **giá trị dữ liệu**, cần encode để không bị hiểu sai.

Percent-encoding dùng dạng **`%HH`**, trong đó `HH` là hai chữ số hex biểu diễn **một byte**. Khi ký tự Unicode cần nhiều byte UTF-8, nó tạo nhiều đoạn `%HH`.

Ví dụ tên file làm **một path segment**:

```text
Tên gốc:          Cà phê & trà
Path segment:     C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
URL minh họa:     https://files.example.test/items/C%C3%A0%20ph%C3%AA%20%26%20tr%C3%A0
```

Giải thích:

- `à` → byte UTF-8 `C3 A0` → `%C3%A0`.
- `ê` → byte `C3 AA` → `%C3%AA`.
- Dấu cách có thể được percent-encode là `%20`.
- Dấu `&` là `%26` khi muốn đưa vào một giá trị mà không gây nhập nhằng.

### Không được encode toàn bộ URL như một chuỗi giá trị

Ví dụ:

```text
https://api.example.test/products/42?lang=vi
```

Các ký tự `:`, `/` và `?` ở đây có chức năng cấu trúc. Nếu percent-encode **cả URL** như một tên/giá trị form, cấu trúc sẽ bị biến đổi và URL không còn thể hiện route/query dự kiến.

**Nguyên tắc:** xác định đang encode **path segment, query parameter name/value hay form field**, rồi dùng API đúng cho thành phần đó. Không tự tìm–thay toàn bộ `/` hoặc `?` theo một quy tắc chung.

### Path và query có quy tắc khác nhau

| Vị trí | Dấu `+` | Dấu cách | Ghi chú |
|---|---|---|---|
| Path segment `/files/a+b.txt` | Thường là dấu cộng thật | Thường percent-encode thành `%20` | Dùng API tạo path segment phù hợp |
| Giá trị query theo `application/x-www-form-urlencoded` | `+` được parse thành dấu cách | Serializer form dùng `+` | Dấu cộng thật cần `%2B` |
| Query dùng parser cú pháp riêng | Phụ thuộc hợp đồng/parser | Có thể dùng percent-encoding | Không tự áp dụng quy tắc form cho mọi URL |
| JSON body `{"x":"a+b"}` | Ký tự `+` bình thường | Ký tự string theo JSON | Không cần URL-encode string JSON |

**Không dùng form URL decoder để giải mã toàn bộ path.** Trong ngữ cảnh form, `+` thành dấu cách; trong path nó có thể phải giữ nguyên dấu cộng.

## 5. Form URL encoding: dấu cách thành `+`, dấu cộng thật thành `%2B`

`application/x-www-form-urlencoded` là định dạng các cặp tên–giá trị, thường dùng khi gửi HTML form hoặc xây dựng query bằng `URLSearchParams`.

Ví dụ dữ liệu:

| Field | Value |
|---|---|
| `q` | `Cà phê & trà` |
| `note` | `a+b=c` |

Kết quả khi form-encode UTF-8:

```text
q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&note=a%2Bb%3Dc
```

Dấu phân cách `&` giữa các cặp và `=` giữa tên–giá trị thuộc **cú pháp form**; dấu `&`, `+`, `=` xuất hiện như **dữ liệu** phải được encode đúng để không bị nhầm.

| Giá trị gốc | Form-encoded value | Sau giải mã đúng |
|---|---|---|
| `a b` | `a+b` | `a b` |
| `a+b` | `a%2Bb` | `a+b` |
| `a&b` | `a%26b` | `a&b` |
| `a=b` | `a%3Db` | `a=b` |
| `Cà phê` | `C%C3%A0+ph%C3%AA` | `Cà phê` |

Trong Java 11+:

```java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormEncodingExample {
    public static void main(String[] args) {
        String value = "Cà phê & trà";

        String encoded = URLEncoder.encode(
            value, StandardCharsets.UTF_8
        );
        System.out.println(encoded);
        // C%C3%A0+ph%C3%AA+%26+tr%C3%A0

        System.out.println(URLDecoder.decode(
            encoded, StandardCharsets.UTF_8
        )); // Cà phê & trà
    }
}
```

**`java.net.URLEncoder`/`URLDecoder` xử lý form encoding**, không phải công cụ encode/decode mọi URL. Chúng phải được dùng đúng cho tên/giá trị form, không tự động áp dụng lên path hoặc nguyên một URL có scheme và host.

Trong JavaScript:

```javascript
const params = new URLSearchParams();
params.append("q", "Cà phê & trà");
params.append("note", "a+b=c");

console.log(params.toString());
// q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&note=a%2Bb%3Dc

console.log(params.get("note")); // a+b=c
```

`URLSearchParams` là API phù hợp để tránh ghép chuỗi query bằng tay. Với path segment, chọn API/encoder chuyên cho path segment thay vì dùng `URLSearchParams` để tạo path.

## 6. Encoding, decoding và vấn đề xử lý sai thứ tự

Giả sử form body:

```text
note=a%26b%3Dc&tag=http
```

Đúng thứ tự là:

1. Tách các cặp tại dấu `&` **chưa được encode**.
2. Tách tên và giá trị tại dấu `=` phù hợp theo quy tắc form.
3. Trên từng thành phần, giải dấu `+` thành khoảng trắng và percent-decoding thành byte.
4. Decode byte thành ký tự theo encoding đã thỏa thuận (thường UTF-8).
5. Áp dụng validation tên/giá trị.

Nếu **decode toàn bộ trước khi tách** thì `%26` sẽ thành `&` và tạo một field giả. Lỗi thứ tự có thể gây sai dữ liệu hoặc tạo chênh lệch cách đọc giữa gateway và backend.

### Double encoding là gì?

```text
Giá trị gốc:      a b
Form-encode:      a+b
Encode tiếp:      a%2Bb
```

Sau một lần decode, `a%2Bb` cho kết quả `a+b`, **khác** `a b` ban đầu. Với percent-encoding:

```text
Giá trị byte đã encode: %20
Encode dấu % lần nữa: %2520
```

Một tầng decode `%2520` thành `%20`; nếu thêm tầng decode nữa, nó có thể thành dấu cách. Khi proxy, router và ứng dụng **decode khác số lần**, có thể sinh lỗi định tuyến, lọc dữ liệu hoặc path traversal.

**Không tự decode liên tục cho tới khi “hết dấu %”.** Mỗi tầng phải có hợp đồng rõ dữ liệu đang ở dạng **raw, encoded hay decoded**, và chỉ thực hiện bước biến đổi đúng một lần ở ranh giới đã định.

## 7. Nén dữ liệu: `Content-Encoding` giảm byte, không thay media type

Giả sử server trả JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"message":"Cà phê & trà"}
```

Nếu server chọn nén bằng gzip, response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip

[byte gzip, không phải JSON text in trực tiếp]
```

Trong cả hai trường hợp, **loại nội dung vẫn là JSON**. `Content-Encoding: gzip` chỉ ra representation đã được nén bằng gzip; client cần giải content coding (hoặc thư viện HTTP đã làm) trước khi parse JSON.

`Content-Encoding` khác với `Content-Type`:

| Header | Ví dụ | Trả lời câu hỏi |
|---|---|---|
| `Content-Type` | `application/json` | Sau khi xử lý content coding, nội dung thuộc định dạng gì? |
| `Content-Encoding` | `gzip` | Representation đã được content-code bằng cách nào? |
| `Content-Language` | `vi` | Nội dung dùng ngôn ngữ tự nhiên nào? |
| `Content-Length` | `357` | Độ dài byte được thông báo theo quy tắc HTTP là bao nhiêu? |
| `Transfer-Encoding` (HTTP/1.1) | `chunked` | Cách truyền/đóng khung thông điệp, không phải định dạng dữ liệu |

Các content coding thường gặp gồm `gzip`, `br` (Brotli) và `zstd` khi cả hai phía hỗ trợ. **Không phải mọi server/client đều hỗ trợ tất cả thuật toán.** Nếu không có content coding, representation được gửi không cần `Content-Encoding`; `identity` có ý nghĩa không áp dụng mã hóa nội dung bổ sung trong negotiation.

### `application/gzip` không giống `Content-Encoding: gzip`

Hai tình huống:

```http
Content-Type: application/gzip
```

Đây có thể là một **tệp gzip** mà người dùng muốn tải về và giữ nguyên dạng.

```http
Content-Type: application/json
Content-Encoding: gzip
```

Đây là một **JSON representation được nén** để truyền. Client giải gzip rồi parse JSON; nếu chỉ lưu raw byte gzip thành `output.json` mà không giải content coding, file đó không phải JSON text đọc trực tiếp được.

Không được dựa vào đuôi file `.gz` để tự quyết định một header có nghĩa gì. **Media type và content coding là hai trục metadata riêng.**

## 8. Client thương lượng nén với `Accept-Encoding`

Một request có thể nói client chấp nhận response nén bằng các coding nào:

```http
GET /api/products HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip, br
```

Server có thể chọn một coding phù hợp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[byte gzip của tài liệu JSON]
```

`Accept-Encoding` trong **request** biểu thị những content codings mà client chấp nhận cho **response**. `Content-Encoding` trong **response** nói coding **thực sự được áp dụng**. Đừng suy ra server chắc chắn sẽ dùng gzip chỉ vì client chấp nhận gzip.

Có thể dùng quality value để ưu tiên:

```http
Accept-Encoding: br;q=1.0, gzip;q=0.8, identity;q=0.5
```

`q` nằm từ `0` đến `1`; `q=0` nghĩa là không chấp nhận coding tương ứng theo quy tắc negotiation. Server còn cân nhắc hỗ trợ và chính sách nén. Nếu không có representation với coding được chấp nhận, server có thể trả `406 Not Acceptable`; trên thực tế những trường hợp như vậy cần đọc toàn bộ header và chính sách identity.

### Request body cũng có thể dùng `Content-Encoding`

Ví dụ client gửi **JSON được nén gzip**:

```http
POST /api/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json

[byte gzip của JSON]
```

Server chỉ xử lý đúng nếu endpoint và tầng HTTP của nó hỗ trợ content coding `gzip` cho request. Nếu không hỗ trợ, server có thể từ chối với `415 Unsupported Media Type` theo ngữ nghĩa HTTP.

Cần phân biệt: `Accept-Encoding` không biến **request body** thành gzip. **Bên gửi thực sự phải nén byte trước**, rồi mới khai báo `Content-Encoding: gzip`.

## 9. `Content-Length`, gzip và HTTP framing

Khi response được nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 124

[124 byte biểu diễn đã gzip]
```

`Content-Length: 124` trong ví dụ mô tả **124 byte nội dung đã được content-code**, không phải độ dài JSON sau giải nén. Nó cũng **không** phải tổng số byte của frame mạng, TLS record hay HTTP headers.

Mỗi tầng có nhiệm vụ riêng:

| Tầng | Công việc |
|---|---|
| JSON/HTML/XML | Cú pháp và ý nghĩa dữ liệu |
| UTF-8 | Biến ký tự thành byte |
| gzip/br/zstd | Nén representation bytes |
| HTTP/1.1 chunked hoặc HTTP/2/3 framing | Tổ chức byte trên giao thức |
| TLS/HTTPS | Bảo vệ giao tiếp trên kênh được thiết lập |

Với HTTP/1.1, có thể gặp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

4
null
0

```

Ví dụ thể hiện một chunk mang bốn byte JSON `null` rồi chunk `0` kết thúc. Trên wire, HTTP/1.1 yêu cầu CRLF theo cú pháp; trình bày trên chỉ để dễ đọc.

**`chunked` không phải thuật toán nén**: nó chỉ là transfer coding/đóng khung trong HTTP/1.1. HTTP/2 và HTTP/3 dùng frame riêng, không sử dụng `Transfer-Encoding: chunked` như HTTP/1.1.

Nếu body chỉ là những byte `gzip`, cần giải nén **sau khi lớp HTTP đã xử lý framing**. Client không được coi mỗi chunk hay DATA frame là một đoạn JSON có thể parse độc lập: ranh giới truyền tải có thể cắt ngang một ký tự UTF-8 hoặc token JSON.

## 10. Mã hóa bảo mật: HTTPS/TLS giải quyết vấn đề khác

**HTTPS** là HTTP được bảo vệ bằng **TLS** khi truyền qua một kết nối thích hợp. Khi TLS được thiết lập và chứng chỉ máy chủ được kiểm tra đúng, nó giúp cung cấp:

- **Confidentiality (bí mật):** bên quan sát không có khóa phù hợp không đọc được nội dung ứng dụng được bảo vệ trên kênh.
- **Integrity (toàn vẹn):** ngăn sửa nội dung truyền mà không bị phát hiện bằng cơ chế xác thực của TLS.
- **Authentication (xác thực đầu cuối kết nối):** client kiểm tra danh tính máy chủ qua chứng chỉ/tên host; mTLS có thể cung cấp xác thực client bằng chứng chỉ khi được cấu hình.

Ví dụ request:

```http
GET /api/payments?invoice=INV-42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Khi dùng `https://api.example.test/...`, phần HTTP được bảo vệ trên kênh TLS giữa những điểm TLS tương ứng. **Không có header `Content-Encoding: tls`**: TLS không phải content coding của HTTP representation.

### HTTPS bảo vệ gì và không bảo vệ gì?

- HTTPS bảo vệ **HTTP path, query, headers và body** trong quá trình truyền trên kênh TLS, nhưng những dữ liệu đó vẫn có thể hiện rõ ở **hai đầu kết nối**, ví dụ trình duyệt/server, reverse proxy nơi TLS kết thúc và hệ thống ghi log.
- **Địa chỉ IP** của kết nối vẫn có thể được quan sát. Một số thông tin khi thiết lập TLS/DNS có thể lộ tùy cơ chế kết nối và bảo vệ được triển khai; không coi HTTPS là ẩn danh toàn bộ lưu lượng.
- Nếu TLS kết thúc tại reverse proxy, đường truyền **từ proxy tới backend** cần được bảo vệ/kiểm soát riêng; HTTPS bên ngoài không tự bảo vệ mọi hop nội bộ.
- Nếu người dùng chia sẻ URL, query có thể xuất hiện trong lịch sử trình duyệt, log, analytics và các hệ thống liên quan. **URL encoding không giấu dữ liệu query** và HTTPS không xóa chúng khỏi log endpoint.
- TLS không mã hóa tệp **at rest** trên ổ đĩa hay dữ liệu trong cơ sở dữ liệu. Nếu cần, thiết kế thêm mã hóa lưu trữ/quản lý khóa và phân quyền.
- HTTPS không chứng minh **nội dung nghiệp vụ đúng**: JSON có thể sai schema, quyền truy cập có thể thiếu, hoặc server có thể bị xâm phạm.

**Không tắt kiểm tra chứng chỉ TLS chỉ để “cho HTTP request chạy được”.** Việc bỏ xác minh certificate/hostname làm mất khả năng tin cậy rằng client đang giao tiếp đúng máy chủ và có thể mở đường cho tấn công trung gian.

## 11. Base64, hash và chữ ký số không phải những thứ trên

Bốn cơ chế chính đã đủ dễ nhầm; còn một số kỹ thuật thường xuất hiện ở API và log cũng cần phân biệt.

| Kỹ thuật | Mục đích | Có khôi phục dữ liệu gốc? | Có bảo mật nội dung một mình? |
|---|---|---|---|
| UTF-8 | Ký tự Unicode → byte | Có, khi byte hợp lệ | Không |
| Percent/form encoding | Biểu diễn byte/ký tự trong thành phần URL/form | Có theo quy tắc parser | Không |
| gzip | Nén byte | Có nếu luồng hợp lệ | Không |
| Base64 | Biểu diễn byte bằng ký tự ASCII | Có | **Không** |
| Hex encoding | Biểu diễn byte bằng chữ số hex | Có | **Không** |
| Hash mật mã (SHA-256...) | Tạo dấu vân tay một chiều | Không khôi phục trực tiếp | Không cung cấp bí mật; cần xét ngữ cảnh |
| MAC/chữ ký số | Kiểm tra toàn vẹn và nguồn gốc theo khóa/thuật toán | Không phải thao tác giải mã | Không che giấu plaintext |
| Mã hóa đối xứng (AEAD...) | Bảo mật dữ liệu với khóa và xác thực toàn vẹn | Có với khóa và dữ liệu xác thực hợp lệ | Có nếu thiết kế đúng |
| TLS của HTTPS | Bảo vệ kênh giao tiếp HTTP | Bên nhận hợp lệ giải TLS được | Có trên kênh TLS được bảo vệ |

### Base64 chỉ là binary-to-text encoding

Ví dụ:

```text
Chữ gốc:    Hi
UTF-8 hex:  48 69
Base64:     SGk=
```

Ai biết thuật toán Base64 đều có thể giải `SGk=` về hai byte `48 69` rồi ra chữ `Hi`. **Không cần mật khẩu hay khóa bí mật**. Vì vậy đừng gửi thông tin nhạy cảm ở dạng Base64 rồi coi như đã được mã hóa bảo mật.

Một số API nhúng file nhỏ trong JSON qua Base64:

```json
{"fileBase64":"SGk="}
```

Đây là cách tạo representation text của byte, **không phải cơ chế nén**; Base64 thông thường làm tăng kích thước khoảng một phần ba trước các overhead khác. Với file lớn, thường nên truyền byte/stream hoặc multipart theo hợp đồng.

### Hash không phải encryption

Hash mật mã có thể dùng để kiểm tra byte nhận về so với **giá trị hash đáng tin cậy**. Nhưng hash không giúp giữ bí mật dữ liệu và cũng không chứng minh ai tạo thông điệp nếu không có cơ chế xác thực nguồn hash. Đối với password, dùng **password hashing chuyên dụng, có salt và tham số phù hợp**, không chỉ hash nhanh như SHA-256 trần.

Khi cần mã hóa nội dung ở tầng ứng dụng để bảo vệ vượt qua nơi TLS kết thúc, phải thiết kế quản lý khóa, nonce, xác thực toàn vẹn và vòng đời dữ liệu. Nên dùng **thư viện mã hóa có xác thực** được đánh giá và cấu hình phù hợp, không tự chế thuật toán hoặc tự xem encoding là encryption.

## 12. Ví dụ tổng hợp: URL-encode, JSON UTF-8, gzip và HTTPS

Giả sử client muốn tìm kiếm với từ khóa `Cà phê` và gửi thêm một body JSON mô tả tiêu chí.

Đầu tiên, xây dựng query theo form encoding UTF-8:

```text
Từ khóa gốc:       Cà phê
Query đã encode:    q=C%C3%A0+ph%C3%AA
```

Sau đó tạo JSON representation:

```json
{"filter":{"inStock":true},"note":"Cà phê & trà"}
```

Chuỗi JSON phải được mã hóa thành byte UTF-8 trước khi có thể nén; nếu request dùng gzip, body là những byte gzip của JSON đó.

Một cách mô tả HTTP/1.1 dễ đọc:

```http
POST /search?q=C%C3%A0+ph%C3%AA HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json
Accept-Encoding: gzip

[body là byte gzip của JSON UTF-8, không phải văn bản trong ngoặc]
```

Client gửi request tới URL `https://api.example.test/search?...` qua kết nối HTTPS. TLS bảo vệ luồng HTTP ở tầng truyền, **không xuất hiện như `Content-Encoding`**.

Phía server cần:

1. Nhận và kiểm tra thông điệp HTTP/TLS theo tầng kết nối phù hợp.
2. Parse path `/search` và query `q=...` theo ngữ nghĩa ứng dụng (ví dụ form-style query).
3. Nhận body HTTP và xử lý framing; áp dụng hạn mức byte.
4. Xem `Content-Encoding: gzip`: nếu hỗ trợ thì **giải nén có giới hạn**.
5. Xem `Content-Type: application/json`: giải mã UTF-8 và parse JSON.
6. Validate schema, kiểm tra quyền và nghiệp vụ; không mặc định dữ liệu hợp lệ chỉ vì TLS thành công.
7. Trả status và representation phù hợp, chẳng hạn JSON đã gzip nếu response negotiation cho phép.

Nếu server trả response nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[byte gzip của response JSON]
```

Để đọc body, client trước hết phải xử lý content coding và sau đó parse JSON. Thư viện HTTP có thể **tự giải nén** tùy cấu hình; không tự gọi giải gzip lần hai nếu library đã cung cấp byte JSON giải nén.

### Điều gì xảy ra nếu bỏ một bước?

| Bỏ/đổi bước | Triệu chứng |
|---|---|
| URL-encode sai `&` trong query value | Server hiểu nhầm thành tham số mới |
| Dùng Latin-1 để decode byte UTF-8 | Tiếng Việt sai ký tự |
| Quên `Content-Encoding: gzip` khi gửi byte gzip | JSON parser nhận byte gzip, báo sai cú pháp |
| Đặt `Content-Encoding: gzip` nhưng gửi plain JSON | Bộ giải nén báo luồng gzip không hợp lệ |
| Chỉ đặt `Accept-Encoding: gzip` rồi giả định response đã nén | Đọc sai body thực tế nếu server không nén |
| Dùng HTTP thay vì HTTPS | Không có bảo vệ TLS cho HTTP trên đường truyền |
| Chỉ mã hóa Base64 dữ liệu nhạy cảm | Người đọc byte Base64 vẫn giải được dữ liệu |

## 13. Nén và cache: vai trò của `Vary: Accept-Encoding`

Một server có thể trả **cùng tài nguyên** ở dạng không nén hoặc gzip tùy `Accept-Encoding`.

Request A:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
```

Response A:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=60

[JSON đã gzip]
```

Client B không hỗ trợ gzip có thể yêu cầu response identity. Nếu một cache chia sẻ bỏ qua `Vary: Accept-Encoding`, nó có nguy cơ trả byte gzip cho bên nhận không hỗ trợ coding đó.

**`Vary: Accept-Encoding`** nói với cache rằng việc chọn representation phụ thuộc request header `Accept-Encoding`. Khi server còn chọn JSON/HTML theo `Accept`, có thể cần `Vary: Accept` hoặc kết hợp các trường liên quan.

### ETag và biến thể nén

`ETag` là validator cho representation. Cần chú ý **strong validator** phải tôn trọng khác biệt byte của representation; dạng gzip và dạng không nén thường không thể dùng cùng **strong ETag** nếu representation data đã khác nhau. Server và cache cần quản lý validator đúng theo quy tắc HTTP, không dùng checksum của JSON giải nén rồi mặc định nó cũng là strong ETag hợp lệ cho mọi biến thể nén.

Nếu client gửi `If-None-Match` và nhận `304 Not Modified`, response **không có body** để giải nén hay parse. Client/cache tái sử dụng representation đã lưu khi các điều kiện HTTP caching được đáp ứng.

### `Content-Length` không phải kích thước JSON sau giải nén

Một server dùng gzip có thể thông báo body 200 byte nhưng JSON sau giải nén dài 1.000 byte. Khi có `Content-Encoding`, `Content-Length` mô tả độ dài nội dung **đã content-encode** trong điều kiện header được áp dụng; client cần phân biệt kích thước truyền, kích thước sau giải nén, và độ dài chuỗi Unicode.

## 14. Chuyển hướng và URL: HTTPS không chữa lỗi encoding

Giả sử client gọi:

```http
GET /download?name=C%C3%A0+ph%C3%AA HTTP/1.1
Host: files.example.test
```

Server trả redirect:

```http
HTTP/1.1 302 Found
Location: /files/C%C3%A0%20ph%C3%AA.pdf
```

Hai URL có cách encode khác nhau vì một bên dùng **query kiểu form**, bên kia dùng **path segment**. Client phải xử lý `Location` bằng URL parser đúng ngữ nghĩa; không nên lấy toàn bộ `Location` rồi form-decode, cũng không tự decode `%2F` thành dấu `/` trước khi routing nếu điều đó làm thay đổi phân đoạn đường dẫn.

Chuyển hướng không tự xác nhận request an toàn. Khi đi từ URL `https://...` sang `http://...`, kênh mới không được TLS bảo vệ như ban đầu; client nên có chính sách **không tự động hạ cấp bảo mật** đối với dữ liệu nhạy cảm. Xem status `301`/`302`/`303`/`307`/`308` và quy tắc method/body của redirect, đặc biệt với request POST hoặc upload.

### URL encoding không phải validation hoặc escaping HTML

Một query value được percent-encode đúng vẫn có thể chứa **dữ liệu nguy hiểm** sau khi server decode. Chẳng hạn việc encode dấu nháy hoặc dấu `<` không ngăn SQL injection hay XSS nếu chương trình tiếp tục sử dụng giá trị không an toàn.

Cần dùng cơ chế riêng ở đúng ngữ cảnh:

- **Parameterized query** khi truy cập SQL.
- **Output encoding theo ngữ cảnh HTML/JavaScript** khi hiển thị nội dung không tin cậy.
- **Path normalization và kiểm tra quyền truy cập** đối với đường dẫn file.
- **Validation** miền giá trị, kiểu dữ liệu và giới hạn kích thước.

Không dùng percent-encoding như một “bộ lọc bảo mật” chung cho mọi input.

## 15. Thực hành với `curl`

Các host `example.test` ở đây là địa chỉ minh họa; để chạy cần thay bằng API thực tế bạn kiểm soát. Các lệnh dùng cú pháp Bash; trên PowerShell có thể cần đổi cách trích dẫn.

### A. URL-encode query đúng cách

```bash
curl -i -G 'https://api.example.test/search' \
  --data-urlencode 'q=Cà phê & trà'
```

`-G` đưa dữ liệu form vào query URL của một request GET. `--data-urlencode` mã hóa giá trị theo cú pháp của curl; dữ liệu đầu vào cần có **byte đúng UTF-8** nếu server nhận UTF-8.

Cú pháp tạo query có thể chứa:

```text
q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

Không cần tự thay mọi khoảng trắng thành `%20` trước khi gọi `--data-urlencode`, vì có thể dẫn đến double encoding.

### B. Yêu cầu response nén và để curl giải nén

```bash
curl -i --compressed \
  -H 'Accept: application/json' \
  'https://api.example.test/products'
```

`--compressed` yêu cầu response với các content coding curl hỗ trợ và **tự giải nén response tương ứng**. Vì vậy phần body nhìn thấy từ lệnh thường là **nội dung đã giải nén**, không phải các byte gzip thô.

Chỉ gửi thủ công:

```bash
curl -i \
  -H 'Accept-Encoding: gzip' \
  'https://api.example.test/products'
```

không bảo đảm curl sẽ tự giải nén theo đúng cách như `--compressed`; có nguy cơ in byte gzip nhị phân ra terminal. Khi debug compressed response, lưu byte vào file và dùng công cụ an toàn nếu cần quan sát raw data.

### C. Gửi JSON đã nén gzip

Trên hệ điều hành hỗ trợ lệnh `gzip`, giả sử bạn đã có file `body.json` hợp lệ được lưu UTF-8:

```bash
gzip -c body.json > body.json.gz

curl -i 'https://api.example.test/import' \
  -H 'Content-Type: application/json' \
  -H 'Content-Encoding: gzip' \
  -H 'Accept: application/json' \
  --data-binary @body.json.gz
```

`--data-binary @body.json.gz` gửi **byte gzip có sẵn**; curl không tự nén nội dung chỉ vì header `Content-Encoding: gzip`. Server phải hỗ trợ gzip request body; nếu không, có thể trả `415 Unsupported Media Type`.

### D. So sánh `HEAD` và `GET`

```bash
curl -I 'https://api.example.test/products'

curl -i --compressed 'https://api.example.test/products'
```

Lệnh `-I` gửi HEAD và chỉ đọc header; response HEAD không có body. Một số header như `Content-Type` hoặc `Content-Length` trên HEAD có thể mô tả response GET tương ứng. Đừng cố JSON.parse body của HEAD.

### E. Kiểm tra TLS

```bash
curl --verbose 'https://api.example.test/products'
```

Ở môi trường thật, thông tin verbose có thể giúp quan sát quá trình kết nối TLS và response headers. **Không thêm `--insecure` để bỏ qua kiểm tra chứng chỉ** trong luồng sử dụng bình thường. Đừng chia sẻ trace chứa cookie, token hoặc dữ liệu riêng tư.

## 16. Java: UTF-8, form encoding và gzip trong một ví dụ

Ví dụ Java 11+ dưới đây chuẩn bị một request POST JSON được nén gzip, đồng thời xây dựng URL query theo form-style encoding. Endpoint là giả định; đoạn code minh họa cách tạo request **mà không thực hiện lệnh gửi tới host không tồn tại**.

```java
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

public class EncodingLayersExample {
    public static void main(String[] args) throws Exception {
        String keyword = "Cà phê";
        String encodedQuery = URLEncoder.encode(
            keyword, StandardCharsets.UTF_8
        );

        String json = "{\"note\":\"Cà phê & trà\"}";
        byte[] utf8 = json.getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream compressed = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(compressed)) {
            gzip.write(utf8);
        }

        byte[] gzipBytes = compressed.toByteArray();
        URI uri = URI.create(
            "https://api.example.test/search?q=" + encodedQuery
        );

        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .header("Content-Type", "application/json")
            .header("Content-Encoding", "gzip")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(gzipBytes))
            .build();

        System.out.println(uri);
        // https://api.example.test/search?q=C%C3%A0+ph%C3%AA

        System.out.println("JSON UTF-8 bytes: " + utf8.length);
        System.out.println("gzip bytes: " + gzipBytes.length);
        System.out.println("Request coding: " +
            request.headers().firstValue("Content-Encoding").orElse(""));
    }
}
```

Bốn điều có thể kiểm chứng:

1. `URLEncoder.encode` chỉ được dùng với **giá trị tham số query** (`keyword`), không phải toàn bộ URL.
2. `json.getBytes(UTF_8)` biến JSON string thành **byte UTF-8**.
3. `GZIPOutputStream` nén những byte ấy; **byte gzip không phải JSON text**.
4. `Content-Type: application/json` và `Content-Encoding: gzip` mô tả hai lớp dữ liệu khác nhau. `https://` trong URI cho biết nếu một HTTP client thực hiện request đúng cách qua HTTPS, kênh HTTP sẽ được bảo vệ bằng TLS.

**Không kỳ vọng gzip luôn nhỏ hơn** với body rất ngắn: phần overhead của gzip có thể làm byte nén nhiều hơn byte gốc. Nén phù hợp tùy kích thước, loại nội dung và chi phí CPU.

### Bên nhận phải giải theo đúng lớp

Với một mảng byte thực sự là gzip của JSON, ứng dụng có thể đọc qua `GZIPInputStream`:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class DecompressExample {
    public static void main(String[] args) throws Exception {
        byte[] gzipBytes = buildGzipSample();

        try (GZIPInputStream input = new GZIPInputStream(
                new ByteArrayInputStream(gzipBytes))) {
            ByteArrayOutputStream jsonBytes = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;

            while ((count = input.read(buffer)) != -1) {
                jsonBytes.write(buffer, 0, count);
                if (jsonBytes.size() > 1_048_576) {
                    throw new IllegalStateException(
                        "Decompressed JSON is too large"
                    );
                }
            }

            String json = jsonBytes.toString(
                StandardCharsets.UTF_8.name()
            );
            System.out.println(json);
        }
    }

    // Tạo mẫu gzip tự chứa; ứng dụng thật lấy byte từ HTTP layer.
    static byte[] buildGzipSample() throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
            gzip.write("{\"ok\":true}".getBytes(StandardCharsets.UTF_8));
        }
        return output.toByteArray();
    }
}
```

Ví dụ tạo byte gzip từ JSON cố định để có thể chạy độc lập và minh họa luồng giải nén. Khi xử lý request/response thật, lớp HTTP có thể **đã tự giải content coding** hoặc chưa; phải đọc tài liệu/cấu hình thư viện trước khi giải thêm một lần. Cũng cần giới hạn **byte nén đầu vào, byte giải nén, thời gian và CPU** để tránh tải nén khuếch đại.

Với JSON thực tế, sau khi thu byte đã giải nén và giải mã đúng, nên dùng JSON parser để tạo DTO; không tự lấy trường JSON bằng `String.split` hoặc regex.

## 17. Chẩn đoán lỗi: xác định đúng tầng đang hỏng

| Triệu chứng | Tầng có thể sai | Cách xác minh |
|---|---|---|
| `CÃ  phÃª` thay vì `Cà phê` | Character encoding/decoding | Kiểm tra byte UTF-8 và charset/quy tắc media type |
| Server nhận `a b` thay vì `a+b` | Form URL decoding | Dấu `+` thật phải encode `%2B` |
| Query `a%2520b` xuất hiện | Double percent-encoding | Tìm tầng encode `%` thành `%25` |
| URL route sai sau decode `%2F` | Path percent-decoding/normalization | Xem xử lý URL ở proxy và router |
| JSON parser báo byte không hợp lệ đầu body | Có thể đang parse gzip như JSON | Xem `Content-Encoding` và byte thực |
| Gzip decoder báo invalid header | Có thể khai báo gzip nhưng body chưa nén | Đối chiếu header và byte thật |
| Response có `Content-Length` nhỏ nhưng giải nén quá lớn | Nén khuếch đại | Chặn byte sau giải nén |
| Client không giải được response `br` | Content coding không được hỗ trợ | Kiểm tra `Accept-Encoding` và `Content-Encoding` |
| `415 Unsupported Media Type` | Request media type/content coding không được hỗ trợ | Đọc `Content-Type`/`Content-Encoding` của request |
| `406 Not Acceptable` | Response negotiation không thỏa ưu tiên client | Đọc `Accept`/`Accept-Encoding` và chính sách server |
| TLS handshake/certificate failed | TLS/hostname/chứng chỉ | Kiểm tra URL HTTPS, thời hạn/chuỗi trust/hostname, không bỏ xác minh |
| `200 OK` nhưng client nhận HTML thay JSON | Proxy/trang login/redirect | Xem URL cuối, status, `Content-Type` và body |
| `304 Not Modified` có body rỗng | Cache validation | Tái sử dụng representation cache hợp lệ, không parse `304` |
| Byte file bị đổi sau khi đọc/ghi | Nhầm binary với character encoding | Dùng stream byte, không chuyển qua `String` |

### Trường hợp lỗi liên quan nhiều tầng

Một API trả `502 Bad Gateway` với body `text/html`, nhưng client mong `application/json` và nhận lỗi `SyntaxError`. Lỗi parser là **triệu chứng**, nguyên nhân gốc có thể là upstream đã ngắt kết nối. Không nên sửa bằng cách URL-encode body, bật gzip hay thay charset.

Tương tự, khi HTTPS thành công nhưng client nhận JSON sai schema, TLS chỉ chứng minh kênh đã được bảo vệ đúng theo giả định kết nối; **không xác thực dữ liệu nghiệp vụ**. Cần kiểm tra representation và hợp đồng API.

## 18. Bảo mật: dùng đúng cơ chế và đúng giới hạn

### URL encoding không giấu dữ liệu

`https://example.test/reset?token=...` có thể được bảo vệ trên đường truyền HTTPS nhưng **token vẫn có thể xuất hiện trong lịch sử trình duyệt, log hoặc các hệ thống truy cập URL**. Việc percent-encode token không thay đổi rủi ro đó. Tránh đưa bí mật vào URL nếu có thể thiết kế phương thức khác phù hợp.

### Nén có thể tạo rủi ro phụ thuộc ngữ cảnh

Compression không mã hóa dữ liệu. Ngoài **decompression bomb**, những hệ thống nén **bí mật** cùng dữ liệu có thể bị kẻ tấn công điều khiển, rồi làm lộ độ dài output, có thể gặp một nhóm **compression side-channel** trong một số mô hình tấn công (ví dụ những kỹ thuật liên quan CRIME/BREACH).

Điều này **không có nghĩa mọi response gzip đều nguy hiểm**, mà cần đánh giá việc nén chung secret với input do người ngoài kiểm soát, khả năng kẻ tấn công quan sát kích thước, và cơ chế phòng vệ phù hợp. Không tự kết luận “HTTPS nên nén gì cũng an toàn” hoặc “bật gzip là mã hóa”.

### Mã hóa dữ liệu đúng cách

Nếu yêu cầu bảo mật là **chống nghe lén trên đường truyền**, sử dụng HTTPS/TLS với kiểm tra chứng chỉ hợp lệ. Nếu yêu cầu là **chỉ người nhận cuối mới giải mã được kể cả khi qua proxy hoặc hệ thống lưu trữ**, có thể cần encryption ở tầng ứng dụng, cùng quản lý khóa, chính sách quyền, nonce và authenticated encryption được thư viện hỗ trợ.

Không tự viết “mã hóa” bằng XOR, Base64 hoặc percent-encoding. Một dữ liệu được encode khéo đến đâu vẫn có thể được decode mà không cần khóa.

### Xác thực và phân quyền không thay thế bởi TLS

TLS đảm bảo thuộc tính của **kênh kết nối**, không tự quyết định người dùng được xem tài khoản hay thực hiện giao dịch nào. API vẫn cần authentication, authorization, validation, chống lạm dụng và logging có kiểm soát.

## 19. Bài tập tự kiểm tra

**Câu 1.** Chuỗi `Cà phê` trong JSON được encode UTF-8 rồi gửi qua HTTP. Việc UTF-8 có làm bí mật nội dung không?

**Đáp án:** Không. UTF-8 là mã hóa ký tự để biến Unicode thành byte. Bên nhận biết UTF-8 có thể giải lại; muốn bảo mật kênh truyền cần HTTPS/TLS.

**Câu 2.** Trong query form `q=a+b`, parser `application/x-www-form-urlencoded` hiểu gì?

**Đáp án:** Giá trị `q` là `a b`. Muốn truyền dấu cộng thật, dùng `q=a%2Bb`.

**Câu 3.** Có nên gọi `URLEncoder` trên toàn chuỗi `https://api.example.test/a/b?q=x` không?

**Đáp án:** Không. `URLEncoder` dành cho tên/giá trị form, không cho URL đầy đủ. Hãy xây URL theo từng thành phần đúng ngữ nghĩa.

**Câu 4.** Response ghi `Content-Type: application/json` và `Content-Encoding: gzip`. Parser JSON phải đọc byte gzip trực tiếp không?

**Đáp án:** Không. Cần giải gzip (nếu thư viện HTTP chưa làm) rồi giải mã và parse JSON. `Content-Type` vẫn là JSON vì nó mô tả định dạng representation.

**Câu 5.** `Content-Type: application/gzip` có đồng nghĩa `Content-Encoding: gzip` không?

**Đáp án:** Không. Cái đầu có thể chỉ một tệp gzip như nội dung ứng dụng; cái sau chỉ content coding áp dụng cho representation, ví dụ JSON được nén.

**Câu 6.** Server trả gzip cho request chấp nhận gzip. Vì sao cân nhắc `Vary: Accept-Encoding`?

**Đáp án:** Để cache phân biệt các response variant được chọn theo header `Accept-Encoding`, tránh trả body gzip cho client không hỗ trợ.

**Câu 7.** HTTP/1.1 `Transfer-Encoding: chunked` có nghĩa body đã được nén không?

**Đáp án:** Không. Chunked là cơ chế transfer coding/framing HTTP/1.1. Nén được thể hiện riêng qua content coding như gzip.

**Câu 8.** Gửi password dưới dạng Base64 qua HTTP không có TLS có an toàn không?

**Đáp án:** Không. Base64 giải được mà không cần khóa; dùng HTTPS và phương thức xác thực được thiết kế phù hợp.

**Câu 9.** Response có `Content-Length: 150` và `Content-Encoding: gzip`. JSON giải nén có bắt buộc dài 150 byte không?

**Đáp án:** Không. Content-Length trong ví dụ đo byte nội dung đã gzip; JSON sau giải nén có thể dài hơn hoặc ngắn hơn.

**Câu 10.** Đã dùng HTTPS có cần validate JSON và quyền người dùng không?

**Đáp án:** Có. TLS bảo vệ kênh, không chứng minh payload tuân schema, người gửi có quyền sửa dữ liệu, hoặc file upload là an toàn.

**Câu 11.** Một API dùng gzip request nhưng server không hỗ trợ coding ấy. Status nào thường phù hợp?

**Đáp án:** `415 Unsupported Media Type` có thể áp dụng khi content coding của request không được hỗ trợ. Xem hợp đồng và thông tin lỗi server.

**Câu 12.** Request `Accept: application/json` nhưng response cuối là `text/html` sau redirect. Lỗi nằm ở UTF-8 hay URL encoding?

**Đáp án:** Không đủ bằng chứng cho hai loại lỗi đó. Trước tiên kiểm tra chuỗi redirect, authentication, URL cuối, status và `Content-Type`; JSON parser có thể đang được gọi trên trang HTML.

## Ghi nhớ

- **Character encoding** (UTF-8) chuyển ký tự thành byte; **URL encoding** biểu diễn byte trong thành phần URL/form; **compression** giảm byte; **encryption** bảo vệ bí mật/tính toàn vẹn theo mô hình an toàn.
- Dấu `+` chỉ có nghĩa là dấu cách trong **quy tắc form URL encoding**; path và JSON body không tự áp dụng cách hiểu đó. Encode/decode **đúng thành phần, đúng một lần**.
- **`Content-Type` mô tả media type**, **`Content-Encoding` mô tả content coding**, **`Accept-Encoding` nêu coding response mà client chấp nhận**, còn **TLS của HTTPS nằm ở tầng kết nối**, không phải HTTP content coding.
- **`Content-Length` đo byte**, không đo ký tự hay kích thước dữ liệu sau giải nén. `Transfer-Encoding: chunked` không phải nén và chỉ áp dụng theo framing HTTP/1.1.
- Cache và redirect phải giữ đúng biến thể và ngữ nghĩa URL. Khi gặp lỗi, kiểm tra **status, URL, headers, byte thực tế và parser** trước khi chọn cách sửa.
- URL encoding, Base64, hashing, compression và TLS có vai trò riêng; **không dùng một kỹ thuật như cách thay thế cho kỹ thuật khác**.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Encoding, Accept-Encoding và status](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1: message framing và chunked transfer coding](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 3986 — URI Generic Syntax: percent-encoding](https://www.rfc-editor.org/rfc/rfc3986.html)
- [WHATWG URL Standard — application/x-www-form-urlencoded](https://url.spec.whatwg.org/#application/x-www-form-urlencoded)
- [WHATWG Encoding Standard](https://encoding.spec.whatwg.org/)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 1952 — GZIP File Format Specification](https://www.rfc-editor.org/rfc/rfc1952.html)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding)
- [MDN — Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding)
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
- [Java SE 17 — URLEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html)
- [Java SE 17 — GZIPOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/GZIPOutputStream.html)
