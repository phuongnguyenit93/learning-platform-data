# Unicode, khoảng trắng và các ký tự đặc biệt trong đường dẫn

## 1. Vì sao ký tự trong URL có thể làm lời gọi HTTP sai?

Một HTTP client có thể gọi đúng API nhưng vẫn nhận `404 Not Found`, truy xuất sai tài nguyên hoặc bị lỗi `400 Bad Request` chỉ vì xử lý tên đường dẫn chưa đúng. Những tên như `Báo cáo tháng 12.pdf`, `cà phê`, `a/b` hoặc `100% hoàn thành` là dữ liệu rất bình thường đối với người dùng, nhưng **ký tự trong dữ liệu** có thể mang **ý nghĩa cú pháp** khi xuất hiện trong URI.

Ví dụ, ứng dụng muốn lấy tài liệu có tên chính xác là `hồ sơ/2026 #1?.pdf` qua API:

```text
GET https://files.example.com/v1/files/{filename}
```

Nếu nối thẳng tên vào đường dẫn:

```text
https://files.example.com/v1/files/hồ sơ/2026 #1?.pdf
```

URI này vừa chứa khoảng trắng chưa được mã hóa, vừa có dấu `/` được hiểu là phân tách nhiều đoạn path, dấu `#` mở đầu fragment, còn `?` có thể mở đầu query nếu xuất hiện trước fragment. Client có thể từ chối URI hoặc gửi đến server một tài nguyên khác ý định.

Trong chương **URI và tham số** thuộc module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, chúng ta học cách **đặt dữ liệu Unicode, khoảng trắng và ký tự đặc biệt đúng chỗ trong đường dẫn HTTP**. Điều này là nền tảng để thiết kế client tin cậy bằng JDK `HttpClient`, Spring `RestClient` hoặc `WebClient`; timeout, retry và quản lý kết nối không thể sửa một URI được tạo sai ngay từ đầu.

Sau bài học, bạn sẽ:

- Phân biệt URL/URI, path, path segment, query, fragment và ranh giới giữa dữ liệu với dấu phân cách.
- Giải thích vì sao ký tự Unicode được mã hóa theo UTF-8 thành chuỗi percent-encoding `%HH`.
- Mã hóa đúng khoảng trắng `%20` và không nhầm dấu `+` của form encoding với path.
- Xử lý `/`, `?`, `#`, `%`, `+`, `;`, dấu tiếng Việt và emoji trong path segment.
- Tạo request an toàn bằng Java/Spring, tránh encode hai lần, lỗi Unicode normalization và lỗi diễn giải path qua proxy/server.
- Xây ma trận kiểm thử URI với những trường hợp dễ gây lỗi ở ranh giới client–server.

## 2. Giải phẫu URI và ý nghĩa của từng ký tự

Xét URI:

```text
https://api.example.com:443/v1/files/bao-cao.pdf?download=true#preview
\_____/\_____________/\_/ \_________________/ \____________/ \_____/
 scheme      host      port       path             query       fragment
```

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Scheme** | Quy định cách truy cập tài nguyên | `https` |
| **Authority** | Thường chứa host và port; có thể chứa userinfo trong cú pháp URI | `api.example.com:443` |
| **Path** | Định vị tài nguyên theo đường dẫn | `/v1/files/bao-cao.pdf` |
| **Path segment** | Một đoạn được phân tách bởi dấu `/` trong path | `v1`, `files`, `bao-cao.pdf` |
| **Query** | Dữ liệu tham số sau dấu `?` | `download=true` |
| **Fragment** | Tham chiếu phần nội dung phía client sau `#` | `preview` |

**Fragment không được gửi như một phần request target của HTTP.** Với URI trên, HTTP/1.1 thường gửi request target gồm path và query, chẳng hạn `/v1/files/bao-cao.pdf?download=true`; HTTP/2 biểu diễn thông tin tương ứng trong pseudo-header `:path`. Đoạn `#preview` không phải dữ liệu mà server nhận được để tìm tên file.

Hai dấu `/` cùng xuất hiện trong một URL có thể giữ vai trò hoàn toàn khác nhau:

- `/v1/files/abc`: các dấu `/` là **cú pháp phân đoạn**.
- Tên file có nội dung `a/b`: dấu `/` là **dữ liệu của một tên**, cần được mã hóa thành `%2F` nếu API thật sự chấp nhận tên này là một path segment duy nhất.

Đừng trộn lẫn **path** và **query**. Một giá trị tìm kiếm chứa khoảng trắng có thể được đặt trong query parameter; một tên tài nguyên dùng làm định danh route thường nằm trong path. Chúng có quy tắc mã hóa và diễn giải khác nhau.

## 3. Percent-encoding và UTF-8 hoạt động như thế nào?

URI theo cú pháp RFC 3986 dùng ký tự ASCII. Khi đưa Unicode vào đường dẫn gửi qua HTTP, cách dùng phổ biến là **chuyển chuỗi Unicode thành dãy byte UTF-8, rồi biểu diễn những byte cần escape bằng `%HH`**, trong đó `HH` là hai chữ số thập lục phân.

Ví dụ chữ `à`:

1. Ký tự `à` tương ứng Unicode code point `U+00E0`.
2. UTF-8 biểu diễn nó bằng hai byte `C3 A0`.
3. Mã hóa trong URI thành `%C3%A0`.

Tương tự:

| Dữ liệu gốc | Byte UTF-8 liên quan | Biểu diễn khi dùng như một path segment được mã hóa |
| --- | --- | --- |
| `a` | `61` | `a` |
| Khoảng trắng | `20` | `%20` |
| `à` | `C3 A0` | `%C3%A0` |
| `đ` | `C4 91` | `%C4%91` |
| `📦` | `F0 9F 93 A6` | `%F0%9F%93%A6` |
| `cà phê` | Nhiều byte UTF-8 | `c%C3%A0%20ph%C3%AA` |

**Không dùng `%uXXXX` hoặc coi một Unicode code point luôn ứng với đúng một byte.** UTF-8 dùng từ một đến bốn byte cho mỗi code point. Emoji là trường hợp dễ bộc lộ lỗi khi code tự chuyển đổi chuỗi theo đơn vị `char` của Java mà không xử lý surrogate pair.

### 3.1. Ký tự unreserved và reserved

Theo RFC 3986, nhóm **unreserved** gồm:

```text
A-Z  a-z  0-9  -  .  _  ~
```

Các ký tự này có thể xuất hiện trực tiếp trong URI. Các nhóm ký tự **reserved** có thể mang ý nghĩa cú pháp:

```text
Gen-delims:  : / ? # [ ] @
Sub-delims:  ! $ & ' ( ) * + , ; =
```

Một ký tự reserved không phải lúc nào cũng cần percent-encode trong **mọi thành phần URI**. Điều quan trọng là **đúng ngữ cảnh**:

- Dấu `/` để phân cách segment thì phải giữ nguyên.
- Dấu `/` nằm trong *dữ liệu của một segment* thì phải mã hóa `%2F`.
- Dấu `?` để bắt đầu query thì phải giữ nguyên.
- Dấu `?` trong tên tài liệu thì phải mã hóa `%3F`.
- Dấu `#` nằm trong dữ liệu path thì phải mã hóa `%23`; nếu để thô, nó sẽ bắt đầu fragment.

Percent-encoding thường dùng chữ hex hoa để dễ đọc (`%2F`), nhưng `%2f` diễn đạt cùng byte. Sự tương đương về byte này không có nghĩa mọi tầng proxy/router đều xử lý path giống nhau.

## 4. Khoảng trắng `%20` khác dấu cộng `+`

**Trong path, khoảng trắng phải được percent-encode thành `%20`.** Cú pháp `application/x-www-form-urlencoded` dành cho form dùng quy ước riêng, trong đó dấu `+` biểu diễn khoảng trắng. Quy ước ấy **không phải quy tắc chung cho path segment**.

Ví dụ đầu vào `bài viết` (hoặc bất kỳ tên chứa khoảng trắng) phải có khoảng trắng được biểu diễn thành `%20` khi mã hóa đường dẫn. Với chuỗi đơn giản:

| Đầu vào | Path segment được mã hóa | Ý nghĩa |
| --- | --- | --- |
| `hello world` | `hello%20world` | Khoảng trắng thực sự |
| `hello+world` | `hello%2Bworld` | Dấu cộng là dữ liệu, mã hóa rõ ràng |
| `hello/world` | `hello%2Fworld` | Dấu gạch chéo thuộc tên, không tách route |
| `hello?world` | `hello%3Fworld` | Dấu hỏi thuộc tên, không mở query |
| `hello#world` | `hello%23world` | Dấu thăng thuộc tên, không mở fragment |
| `100%` | `100%25` | Ký hiệu phần trăm là dữ liệu |
| `%2F` | `%252F` | Đầu vào gồm ba ký tự literal `%`, `2`, `F` |

Trong Java, `URLEncoder.encode("hello world", UTF_8)` cho kết quả `hello+world` vì `URLEncoder` thực hiện **HTML form encoding**. Vì thế **không sử dụng `URLEncoder` như một bộ mã hóa path segment tổng quát**. Một backend có thể giữ nguyên `+` trong path, trong khi tầng khác có thể diễn giải theo form; sự nhập nhằng này khiến client và server không nhất quán.

Đối với **query**, cũng không nên nối chuỗi thô tùy tiện. Nhiều framework giải mã query theo quy ước form và coi `+` là khoảng trắng; hãy dùng query-parameter builder của thư viện và thống nhất contract với server.

## 5. Mã hóa dữ liệu theo đúng ranh giới thành phần

Tình huống: API nhận tên tài liệu theo route `/v1/files/{filename}`, và tên thật là `nhóm A/bản #1?.pdf`.

Giải pháp đúng là:

1. Xác định phần **route cố định**: `/v1/files/`.
2. Xác định phần **dữ liệu**: một giá trị `filename`, dù nó chứa `/` hoặc `?`.
3. Percent-encode **riêng giá trị của một path segment** theo UTF-8.
4. Ghép route cố định với giá trị đã mã hóa một lần, hoặc để URI template builder đáng tin cậy mở rộng biến.
5. Dùng URI kết quả cho HTTP request; không tiếp tục encode cả URL như một chuỗi dữ liệu.

Ví dụ một phần URI hợp lệ:

```text
/v1/files/nh%C3%B3m%20A%2Fb%E1%BA%A3n%20%231%3F.pdf
```

Khi **server giải mã một lần theo UTF-8** và ứng dụng định tuyến giữ nguyên cấu trúc một segment, giá trị được khôi phục là `nhóm A/bản #1?.pdf`. Tuy nhiên, một số proxy hoặc server **không cho phép encoded slash `%2F` hoặc tự giải mã nó trước khi route**, dẫn đến khác biệt cấu trúc. Vì vậy phải kiểm thử cụ thể route và chính sách gateway; nếu cần hỗ trợ tên chứa slash trên nhiều tầng không đồng nhất, nên cân nhắc định danh thay thế hoặc thiết kế API không đặt nguyên tên vào một path segment.

### 5.1. Đừng encode toàn bộ URL một lần

Giả sử lấy chuỗi `https://api.example.com/v1/files/a/b` rồi encode mọi ký tự reserved, các dấu `:` và `/` thuộc cú pháp URL cũng bị escape. Kết quả không còn một absolute URI theo ý muốn. Hãy dùng **URI builder theo từng thành phần**, hoặc giữ base URI/path cố định và chỉ mã hóa dữ liệu cần chèn.

### 5.2. Đừng encode hai lần

Nếu giá trị gốc là `a/b`, lần mã hóa thứ nhất tạo `a%2Fb`. Nếu lại đưa `a%2Fb` vào builder coi nó là **giá trị thô**, dấu `%` sẽ bị mã hóa tiếp thành `%25`, tạo `a%252Fb`. Sau một lần giải mã, server nhận chuỗi literal `a%2Fb`, không phải `a/b`.

Ngược lại, nếu **giá trị gốc thực sự là chuỗi ba ký tự `%2F`**, dạng mã hóa đúng lại là `%252F`. Vì thế cần quy ước rõ **đầu vào của adapter là dữ liệu thô hay dữ liệu đã percent-encode**; không thể quyết định bằng cách nhìn một chuỗi có chứa `%` rồi đoán.

## 6. Ví dụ JDK `HttpClient`: mã hóa một path segment

JDK `java.net.URI` quản lý cú pháp URI, nhưng không nên lấy `URLEncoder` để chèn trực tiếp một tên file vào path. Ví dụ dưới đây cài một hàm nhỏ **mã hóa UTF-8 cho một path segment**, giữ nguyên các byte ASCII unreserved và percent-encode các byte còn lại.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public final class FileRequestFactory {
    private static final char[] HEX = "0123456789ABCDEF".toCharArray();
    private static final String BASE_URL =
            "https://files.example.com/v1/files/";

    // Đầu vào là một segment CHƯA được percent-encode.
    public static String encodePathSegment(String raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.equals(".") || raw.equals("..")) {
            throw new IllegalArgumentException("Dot segment không hợp lệ");
        }

        byte[] bytes = raw.getBytes(StandardCharsets.UTF_8);
        StringBuilder result = new StringBuilder(bytes.length * 3);

        for (byte b : bytes) {
            int value = b & 0xFF;
            if (isUnreserved(value)) {
                result.append((char) value);
            } else {
                result.append('%');
                result.append(HEX[value >>> 4]);
                result.append(HEX[value & 0x0F]);
            }
        }
        return result.toString();
    }

    private static boolean isUnreserved(int b) {
        return (b >= 'A' && b <= 'Z')
                || (b >= 'a' && b <= 'z')
                || (b >= '0' && b <= '9')
                || b == '-' || b == '.' || b == '_' || b == '~';
    }

    public static HttpRequest getFileRequest(String filename) {
        String segment = encodePathSegment(filename);
        URI uri = URI.create(BASE_URL + segment);

        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/octet-stream")
                .GET()
                .build();
    }

    public static void main(String[] args) {
        HttpRequest request =
                getFileRequest("nhóm A/bản #1?.pdf");
        System.out.println(request.uri().toASCIIString());
        // https://files.example.com/v1/files/
        // nh%C3%B3m%20A%2Fb%E1%BA%A3n%20%231%3F.pdf
        // (Hai dòng comment phía trên nối liền thành một URI.)
    }
}
```

Lớp trên chỉ **tạo request**; tên miền `files.example.com` là địa chỉ minh họa. Khi tích hợp thực tế, tạo và tái sử dụng `HttpClient`, cấu hình timeout kết nối, xác thực, gửi request và xử lý status/body. Mã hóa path không thay thế được xử lý lỗi mạng hoặc kiểm soát retry.

Chú ý cách triển khai:

- Hàm mã hóa từ **byte UTF-8**, không từ từng `char`; vì vậy xử lý đúng emoji và các ký tự ngoài BMP được biểu diễn hợp lệ.
- `%` luôn được escape trong đầu vào thô; không nhận dữ liệu “đã encode sẵn” rồi đưa vào hàm này.
- Ví dụ từ chối đúng hai dot-segment `.` và `..` để tránh bị chuẩn hóa như thao tác di chuyển thư mục; ứng dụng thật còn cần quy định tên hợp lệ, độ dài tối đa, Unicode không hợp lệ và chính sách đường dẫn theo API đích.
- `BASE_URL` là giá trị tin cậy đã cấu hình. **Không** lấy toàn bộ host/scheme từ một tên file hoặc tham số đầu vào không kiểm soát.
- Nếu cần nhiều segment, mã hóa **từng giá trị segment** và giữ các dấu `/` phân tách route đúng vị trí.

Thực tế các framework URI builder thường thuận tiện hơn một bộ mã hóa tự viết. Hàm minh họa ở đây giúp thấy cơ chế và tạo kỳ vọng kiểm thử, không phải lời khuyên tự xây tất cả xử lý URI cho production.

## 7. Spring `RestClient` và `WebClient`: mở rộng URI template

### 7.1. Dùng biến URI dưới dạng dữ liệu thô

Với Spring hiện đại, cách thường dùng là chèn **giá trị chưa được mã hóa** vào URI template và để URI builder/factory thực hiện mã hóa. Ví dụ Spring `RestClient`:

```java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://files.example.com")
        .build();

String filename = "nhóm A/bản #1?.pdf"; // dữ liệu thô

byte[] bytes = client.get()
        .uri("/v1/files/{filename}", filename)
        .retrieve()
        .body(byte[].class);
```

Và với Spring `WebClient`:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.create("https://files.example.com");

String filename = "nhóm A/bản #1?.pdf"; // dữ liệu thô

Mono<byte[]> result = client.get()
        .uri("/v1/files/{filename}", filename)
        .retrieve()
        .bodyToMono(byte[].class);
```

Hai ví dụ chỉ minh họa xây URI và nhận dữ liệu. **Spring `RestClient` và `WebClient` dùng cấu hình `UriBuilderFactory`/URI encoding mode của ứng dụng**, không phải tất cả phiên bản và cấu hình đều có cùng hành vi. Với `DefaultUriBuilderFactory` ở chế độ `TEMPLATE_AND_VALUES` thường dùng, biến template được mã hóa chặt như dữ liệu, kể cả dấu `/` nằm trong giá trị. Nếu đổi sang chế độ khác, đánh dấu URI đã mã hóa hoặc truyền sẵn chuỗi `%2F`, kết quả có thể khác.

**Khuyến nghị:** viết kiểm thử để xác nhận URI thực tế có `%20`, `%2F`, `%23`, `%3F` theo hợp đồng API, nhất là khi ứng dụng đã tùy biến `UriBuilderFactory`.

### 7.2. Chọn `pathSegment` hay `path`?

URI builder thường phân biệt:

- **`path(...)`:** thêm phần path có thể chứa các dấu phân cách `/` thực sự.
- **`pathSegment(...)`:** thêm từng đoạn path, phù hợp khi giá trị là một định danh hoặc tên tài nguyên.

Ví dụ: route gồm ba segment `v1`, `files` và một `filename` thì cần bảo toàn dấu `/` nằm *bên trong filename* thành dữ liệu. Đừng để tên file được coi như **một phần path thô** có thể tự tạo thêm cấp thư mục.

Với Spring, có thể dùng biến template trong đường dẫn:

```java
client.get()
        .uri(builder -> builder
                .path("/v1/files/{filename}")
                .build(filename))
        .retrieve()
        .body(byte[].class);
```

Ví dụ này tiếp tục đưa `filename` ở dạng thô để cơ chế mở rộng biến xử lý. Nếu API không hỗ trợ tên chứa slash kể cả khi đã escape, hãy xác định lại contract: dùng một ID an toàn trong path và lưu tên người dùng như dữ liệu, hoặc chuyển tiêu chí tìm kiếm sang query.

## 8. Query parameter có cùng quy tắc với path không?

Không. Dù đều sử dụng percent-encoding, **query** có các dấu phân tách và quy ước diễn giải riêng. Ví dụ:

```text
GET /v1/files/search?name=nh%C3%B3m%20A%2Fb%E1%BA%A3n%20%231%3F.pdf
```

Ở đây tên tài liệu là **giá trị của query parameter `name`**, không nằm trong path. Nếu nối thủ công `?name=` + dữ liệu thô, những ký tự như `&`, `=` hoặc `#` có thể làm query bị phân tách hoặc cắt ngắn.

Với Spring:

```java
String filename = "nhóm A/bản #1?.pdf";

String json = client.get()
        .uri(builder -> builder
                .path("/v1/files/search")
                .queryParam("name", "{filename}")
                .build(filename))
        .retrieve()
        .body(String.class);
```

**Lưu ý đặc biệt với dấu cộng:** trong query chung, dấu `+` có thể là ký tự cộng; nhiều bộ giải mã form lại diễn giải nó thành khoảng trắng. Với các tham số chứa dấu cộng literal, nên mã hóa thành `%2B` thông qua cơ chế mã hóa URI variable rõ ràng và kiểm thử trên server thực tế.

| Ngữ cảnh | Ví dụ đầu vào | Cách thiết kế |
| --- | --- | --- |
| Một path segment | `a/b` | Mã hóa `/` thành `%2F` trong giá trị segment nếu route hỗ trợ |
| Một query value | `a&b=c` | Dùng query-parameter builder, không để `&` và `=` chia nhỏ giá trị |
| Form body `application/x-www-form-urlencoded` | `a b` | Dùng form encoder; `+` có thể đại diện khoảng trắng theo quy ước form |
| URL hoàn chỉnh | `https://api.example.com/v1/files/{id}` | Giữ nguyên cú pháp URI, chỉ encode các giá trị thành phần |

## 9. Unicode normalization: “nhìn giống nhau” không luôn là cùng byte

Một ký tự hiển thị có thể tồn tại dưới nhiều chuỗi code point Unicode. Ví dụ chữ **é** có thể biểu diễn:

- Dạng ghép sẵn **U+00E9**, mã hóa UTF-8 thành `%C3%A9`.
- Dạng **`e` + U+0301** (dấu sắc kết hợp), mã hóa UTF-8 thành `e%CC%81`.

Hai chuỗi có thể hiển thị giống nhau nhưng **percent-encoding khác nhau**, dẫn đến URL khác nhau, cache key khác nhau, chữ ký request khác nhau hoặc server coi là hai định danh khác nhau. Với tiếng Việt, dấu thanh và dấu kết hợp khiến vấn đề này đáng chú ý.

Khi hợp đồng API quy định dùng **Unicode NFC**, có thể chuẩn hóa *giá trị dữ liệu thô* trước khi mã hóa:

```java
import java.text.Normalizer;

String normalized =
        Normalizer.normalize(filename, Normalizer.Form.NFC);
String encoded = FileRequestFactory.encodePathSegment(normalized);
```

**Không tự chuẩn hóa tùy tiện** nếu API coi byte hoặc chuỗi code point gốc là định danh chính xác (ví dụ tên file phân biệt dạng Unicode, object storage key, chữ ký URL hoặc hệ thống kiểm soát tính toàn vẹn). Client và server phải thống nhất **chuẩn hóa lúc nào, trước hay sau xác thực/chữ ký**, và cách so sánh định danh.

## 10. Những giới hạn giữa client, proxy và server

Một URI được mã hóa đúng theo cú pháp **chưa bảo đảm** mọi hệ thống trung gian diễn giải nó giống nhau.

### 10.1. Encoded slash, backslash và route matching

Một số reverse proxy, servlet container hoặc bộ định tuyến chặn `%2F`, giải mã nó thành `/` quá sớm, hoặc có cài đặt khác nhau cho dấu gạch chéo ngược `%5C`. Tên tài nguyên như `a/b` có thể trở thành hai segment, bị từ chối hoặc đến endpoint khác. Không nên giải quyết bằng cách encode lặp `%252F` để “qua mặt” bộ định tuyến; cần chỉnh contract và cấu hình ở các tầng được phép, sau đó kiểm thử end-to-end.

### 10.2. Dot-segment và path traversal

Hai segment `.` và `..` có ý nghĩa chuẩn hóa đường dẫn. Khi tên tài nguyên hoặc tham số có thể ảnh hưởng đến đường dẫn file thực, nguy cơ truy cập ngoài thư mục dự kiến tăng lên, đặc biệt nếu các tầng **giải mã và chuẩn hóa theo thứ tự khác nhau**.

Nguyên tắc an toàn:

1. Xác định các giá trị path segment được phép từ yêu cầu nghiệp vụ.
2. Mã hóa chúng đúng **một lần** ở ranh giới tạo URI.
3. Server kiểm tra và ánh xạ định danh đến tài nguyên theo quy tắc riêng; không biến dữ liệu URL chưa kiểm tra thành đường dẫn filesystem.
4. Kiểm thử cả các biến thể `..`, `%2E%2E`, `%252E%252E`, dấu slash/backslash và cách gateway xử lý.

Đổi chữ hoa/thường của mã hex hoặc encode sâu thêm không thay thế kiểm soát quyền truy cập trên server.

### 10.3. Phần trăm không hợp lệ và double decoding

Chuỗi `%` hoặc `%GG` không phải percent-escape hợp lệ. Cách client và server từ chối hoặc giữ nguyên chúng phụ thuộc API, nhưng adapter nên làm rõ **đầu vào là raw string** và để builder mã hóa dấu `%` thành `%25`. Không trộn sẵn một số segment đã mã hóa với một số segment thô mà thiếu một quy tắc rõ ràng.

Nếu một gateway giải mã `%252F` thành `%2F`, rồi backend lại giải mã lần nữa thành `/`, ý nghĩa path đã thay đổi. Đây là lý do phải kiểm tra toàn tuyến và tránh cấu hình **double decoding**.

### 10.4. Độ dài URI và khả năng tương thích

Tên Unicode dài có thể nở thành nhiều byte UTF-8 và mỗi byte cần escape tạo ba ký tự ASCII. Proxy, gateway và server có thể giới hạn độ dài request target hoặc từng segment. HTTP không đưa ra một “độ dài URL tối đa cho mọi hệ thống” mà ứng dụng có thể mặc nhiên dựa vào; hãy đặt giới hạn nghiệp vụ hợp lý và kiểm thử ràng buộc của hạ tầng.

Nếu dữ liệu có cấu trúc lớn, không nên nhồi vào path hoặc query chỉ vì client có thể mã hóa được: sử dụng body và phương thức API thích hợp theo contract.

## 11. Kết hợp URI đúng với độ tin cậy của HTTP client

| Mối quan tâm | Liên hệ với đường dẫn Unicode và ký tự đặc biệt |
| --- | --- |
| **HTTP method** | Path chỉ định tài nguyên; GET/PUT/DELETE có tác động khác nhau, nên URI sai có thể đọc/sửa/xóa sai tài nguyên |
| **Xác thực và chữ ký** | Ký request hoặc canonical URL cần thống nhất cách encode, chuẩn hóa Unicode và thứ tự query với phía server |
| **Timeout và retry** | Retry lặp lại một URI sai không chữa được lỗi; cần phân biệt lỗi URI/cấu hình với lỗi mạng tạm thời |
| **HTTP status** | `400` có thể liên quan URI không hợp lệ; `404` có thể do route/encoded slash; không tự suy luận từ status mà bỏ qua log request target đã được che dữ liệu nhạy cảm |
| **Connection pooling** | Không thay thế xử lý URI; một client có pool tốt vẫn gọi sai path nếu escape sai |
| **Quan sát** | Log route mẫu như `/v1/files/{filename}`, tránh dùng toàn bộ filename/URI làm metric label vì nhạy cảm và độ phân biệt cao |
| **Kiểm thử** | Cần test request target/encoded path ở HTTP server giả lập, và test end-to-end qua proxy/gateway thực tế |

Đặc biệt với `PUT` hay `DELETE`, việc dữ liệu đầu vào chứa `/` hoặc `..` có thể khiến ứng dụng thao tác lên **khác tài nguyên định danh mong muốn**. Hãy xác định định danh và quyền truy cập ở server; client chỉ có trách nhiệm diễn đạt đúng URI.

## 12. Ma trận kiểm thử cần có

Giả sử adapter nhận **một giá trị raw filename**, đưa vào route `/v1/files/{filename}` và mã hóa theo UTF-8 từng path segment. Các kỳ vọng kỹ thuật:

| Filename thô | Segment kỳ vọng sau mã hóa | Điều cần kiểm tra |
| --- | --- | --- |
| `report.pdf` | `report.pdf` | ASCII unreserved giữ nguyên |
| `hello world` | `hello%20world` | Không dùng `+` cho khoảng trắng trong path |
| `cà phê` | `c%C3%A0%20ph%C3%AA` | UTF-8 đúng cho dấu tiếng Việt |
| `đ` | `%C4%91` | Không mất dấu hoặc chuyển sai encoding |
| `📦` | `%F0%9F%93%A6` | Emoji được mã hóa theo UTF-8 |
| `a/b` | `a%2Fb` | Không làm phát sinh segment mới ở client |
| `a?b` | `a%3Fb` | Không làm phát sinh query |
| `a#b` | `a%23b` | Không làm phát sinh fragment |
| `a+b` | `a%2Bb` | Dấu cộng literal vẫn là dữ liệu |
| `100%` | `100%25` | Phần trăm được escape |
| `%2F` | `%252F` | Phân biệt raw data với giá trị đã encode |
| `a;b` | `a%3Bb` | Không bị diễn giải thành cú pháp path parameter nếu hạ tầng dùng quy ước đó |
| `..` | Từ chối theo chính sách ví dụ | Không tạo dot segment trực tiếp |

Ngoài unit test cho bộ mã hóa/builder, cần kiểm tra trên **HTTP test server**:

- **Request target thực tế** nhận được có đúng encoded path hay không; server phải phản hồi chính xác tên file sau một lần giải mã.
- **Truyền qua gateway/proxy:** encoded slash `%2F`, percent `%25`, backslash `%5C` và Unicode có bị từ chối hoặc route lại hay không.
- **Sai sót cấu hình encoding mode:** builder có double-encode `%` hoặc để nguyên dấu `/` trong biến không.
- **Chuẩn hóa Unicode:** chuỗi NFC và NFD được coi là giống hay khác theo contract.
- **Giới hạn độ dài và bảo mật:** tên cực dài, dot segments, double decoding, path traversal và kiểm soát quyền truy cập.
- **Quan sát và lỗi:** status 400/404 được ánh xạ đúng, log không tiết lộ tên file nhạy cảm hay header xác thực, metric không dùng giá trị filename làm nhãn.

Kiểm thử URI cần tách khỏi kiểm thử retry: khi request lỗi vì mã hóa path sai, **không retry** theo cơ chế dành cho lỗi mạng tạm thời. Với API ghi dữ liệu, cần thêm kiểm thử idempotency nếu có khả năng timeout sau khi request đã gửi.

## 13. Ví dụ phân tích một lỗi thực tế

Hệ thống quản lý hồ sơ có API `GET /v1/files/{filename}`. Người dùng tải file tên `dự án A/đợt #2+.pdf`. Lập trình viên ban đầu viết:

```java
String url = "https://files.example.com/v1/files/" + filename;
HttpRequest request = HttpRequest.newBuilder(
        java.net.URI.create(url)).GET().build();
```

Kết quả có thể lỗi ngay khi tạo URI vì có khoảng trắng. Nếu tên không có khoảng trắng, các ký tự `/`, `#`, `?` vẫn có thể làm thay đổi cấu trúc request. Thay vì xóa dấu tiếng Việt hoặc replace từng ký tự bằng tay:

1. Giữ nguyên **giá trị tên file thô** theo hợp đồng.
2. Chuyển tên thành **một path segment đã mã hóa** qua URI builder phù hợp hoặc hàm mã hóa đã kiểm thử.
3. Gửi request đến URI kết quả.
4. Xác nhận server/gateway thực sự hỗ trợ tên chứa encoded slash; nếu không, thay hợp đồng API (ví dụ dùng một ID trong path).
5. Kiểm tra cache key, chữ ký request và log/tracing nếu có lớp trung gian.

Một điểm quan trọng: **không nên chữa lỗi 404 do URI bằng việc tăng timeout hay thêm retry**. Hành vi ấy chỉ gây nhiều request sai hơn và che nguyên nhân ban đầu.

## 14. Tổng kết

Khi dùng Unicode, khoảng trắng và ký tự đặc biệt trong đường dẫn HTTP, **ranh giới giữa cú pháp URI và dữ liệu người dùng quyết định cách mã hóa**. URI có các dấu phân cách như `/`, `?`, `#`; giá trị nằm trong một path segment cần được chuyển thành byte UTF-8 và percent-encode những byte có ý nghĩa đặc biệt. Khoảng trắng trong path được biểu diễn bằng `%20`; dấu `+` của form encoding không phải cách viết tương đương tổng quát.

Với JDK `HttpClient`, hãy xây `URI` từ các thành phần đã xử lý đúng hoặc dùng bộ mã hóa segment đáng tin cậy. Với Spring `RestClient` và `WebClient`, ưu tiên URI template/builder và truyền **giá trị thô** theo encoding mode được kiểm thử. Đồng thời phải thống nhất Unicode normalization, kiểm soát encoded slash, tránh encode hai lần và xác minh cách gateway/server giải mã. Một HTTP client đáng tin cậy không chỉ gửi request đúng cú pháp mà còn phải **trỏ tới chính xác tài nguyên mà nghiệp vụ dự định**.
