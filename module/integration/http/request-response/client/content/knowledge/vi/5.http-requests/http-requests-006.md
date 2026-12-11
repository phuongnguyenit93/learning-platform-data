# Form URL-encoded và multipart/form-data

## 1. Vai trò của hai định dạng form trong HTTP client

Trong chương **Yêu cầu HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chọn đúng định dạng request body là một phần thiết yếu của việc thiết kế HTTP client tin cậy. Một thao tác gửi biểu mẫu có thể dùng `application/x-www-form-urlencoded` hoặc `multipart/form-data`, nhưng cách mã hóa dữ liệu, cấu trúc byte, xử lý file và khả năng phát lại khi retry khác nhau.

Giả sử ứng dụng tích hợp dịch vụ cần đăng nhập vào hệ thống bên ngoài, gửi các tiêu chí tìm kiếm và tải tài liệu lên cổng hồ sơ. Một biểu mẫu chỉ gồm trường văn bản có thể phù hợp với URL-encoded; một biểu mẫu vừa có mô tả vừa có PDF thường cần multipart. Việc chọn sai media type có thể khiến server không nhận được trường, đọc sai tiếng Việt hoặc làm hỏng byte của file.

Bài học tập trung vào cách tạo và gửi request, bao gồm URI, header, body, xác thực, timeout, retry, kiểm thử và quan sát lỗi khi dùng JDK `HttpClient`, Spring `RestClient` và `WebClient`. Dữ liệu được encode đúng chỉ bảo đảm cấu trúc request; kết quả HTTP và nghiệp vụ vẫn phải được đánh giá riêng.

## 2. Khi nào chọn định dạng nào?

| Tiêu chí | `application/x-www-form-urlencoded` | `multipart/form-data` |
| --- | --- | --- |
| Cấu trúc | Chuỗi `name=value&name2=value2` | Nhiều part, mỗi part có header, body và boundary |
| Phù hợp | Trường văn bản nhỏ, một số API form/OAuth | File upload, trộn text với nhị phân |
| Encoding | Percent-encode tên và giá trị; dấu cách thành `+` | Nội dung mỗi part giữ dạng byte; metadata theo header part |
| Lặp tên trường | `tag=a&tag=b` | Nhiều part cùng `name="tag"` |
| File nhị phân | Không phù hợp để tải lên trực tiếp | Phù hợp để gửi file và nhiều phần hỗn hợp |
| Kích thước | Thường nhỏ | Có thể lớn và cần streaming |
| Rủi ro thường gặp | Encode sai charset, sai dấu `+` hoặc `&` | Boundary sai, CRLF sai, filename không an toàn |
| Trách nhiệm thư viện | Encode từng cặp và tính framing HTTP | Sinh boundary, xây part, stream file, tính framing |

**Không tự chọn media type theo cảm tính:** hợp đồng API quyết định endpoint chấp nhận kiểu body nào. Một API được định nghĩa nhận JSON phải được gửi `application/json` dù dữ liệu có dạng key-value. Hai form media type cũng không quyết định HTTP method: `POST` phổ biến, nhưng method phải theo hợp đồng.

## 3. application/x-www-form-urlencoded: các cặp tên–giá trị

Form URL-encoded biểu diễn dữ liệu bằng các cặp `name=value`, nối qua `&`. Encode từng **tên** và **giá trị** trước khi ghép; không encode toàn bộ chuỗi sau khi ghép.

Ví dụ:

~~~text
name=Mai+Anh&topic=java%2Bhttp&tag=client&tag=http
~~~

Kết quả giải mã theo quy tắc form:

| Tên trường | Giá trị |
| --- | --- |
| `name` | `Mai Anh` |
| `topic` | `java+http` |
| `tag` | `client` |
| `tag` | `http` |

Dấu cộng có hai ý nghĩa khác nhau: **dấu `+` trong body biểu diễn khoảng trắng**, còn dấu cộng thật trong dữ liệu được biểu diễn bằng `%2B`. Nếu gửi dữ liệu chứa `A+B` thành `A+B` mà không encode, server có thể đọc thành `A B`.

### 3.1. Encoding ký tự và Unicode

Quy tắc form encoding dùng các ký tự ASCII an toàn ở dạng nguyên văn; ký tự còn lại được chuyển thành byte theo charset được chọn rồi percent-encode `%HH`. Với tiếng Việt, hai bên nên thống nhất UTF-8 theo hợp đồng API.

| Dữ liệu gốc | Form encoding theo UTF-8 |
| --- | --- |
| `A B` | `A+B` |
| `A+B` | `A%2BB` |
| `x&y=z` | `x%26y%3Dz` |
| `Họ tên` | `H%E1%BB%8D+t%C3%AAn` |
| `a/b` | `a%2Fb` khi dùng Java `URLEncoder` |
| Tên `key`, giá trị rỗng | `key=` |

`&` và `=` có ý nghĩa cú pháp trong form. Nếu người dùng nhập `role=guest&admin=true` như một giá trị, toàn bộ giá trị phải được encode. Nối trực tiếp `"role=" + userInput` có thể khiến parser hiểu nhầm thành trường mới.

**Không dùng Java `URLEncoder` để encode toàn bộ URI/path.** Nó dành cho HTML form encoding; encode toàn bộ URI có thể làm hỏng dấu phân cách `/`, `?`, `&`, `=`. Với URI, dùng API URI builder phù hợp; với form, chỉ encode tên/giá trị từng trường.

### 3.2. Form body và HTTP request

Ví dụ endpoint OAuth nhận form body ASCII:

~~~http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json
Content-Length: 29

grant_type=client_credentials
~~~

`Content-Length: 29` là số byte của body ASCII minh họa. Trong chương trình thực tế, nên để HTTP client thiết lập framing. Với giá trị Unicode, phải phân biệt **số ký tự** và **số byte UTF-8**.

Nếu API yêu cầu UTF-8, `Content-Type: application/x-www-form-urlencoded; charset=UTF-8` có thể được sử dụng khi server chấp nhận tham số charset; một số giao thức định nghĩa charset riêng. Không dựa hoàn toàn vào mặc định không được ghi trong contract.

Cùng kiểu encoding có thể xuất hiện trong query của URL web, nhưng không phải mọi query parser đều hiểu dấu cộng như form. Không suy luận rằng cách mã hóa path, query và form body là một.

### 3.3. Nhiều giá trị, trường rỗng và thứ tự

~~~text
tag=java&tag=http
~~~

Hai cặp trên là hai giá trị riêng của cùng tên `tag`. Nó khác `tag=java%2Chttp`, trong đó chỉ có một giá trị `java,http`. Một số API dùng cú pháp `tag[]=java` hoặc `tag[0]=java`, nhưng đây là quy ước framework chứ không phải quy tắc chung của media type.

`flag=` (trường có mặt, giá trị rỗng) cũng có thể khác việc không gửi `flag`. Hợp đồng API cần quy định cách diễn giải. Để giữ tên lặp và thứ tự, cấu trúc như `List<Map.Entry<String, String>>` hoặc `MultiValueMap` thường phù hợp hơn một `Map<String, String>` thông thường.

## 4. Ví dụ form URL-encoded với JDK HttpClient

Java `URLEncoder` mã hóa từng trường. Ví dụ Java 17+ dưới đây cố ý lặp tên `tag` và dùng UTF-8:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class FormPostExample {
    static String formBody(List<Map.Entry<String, String>> fields) {
        return fields.stream()
                .map(entry ->
                        URLEncoder.encode(entry.getKey(), StandardCharsets.UTF_8)
                        + "="
                        + URLEncoder.encode(entry.getValue(), StandardCharsets.UTF_8))
                .collect(Collectors.joining("&"));
    }

    public static void main(String[] args) throws Exception {
        var fields = List.of(
                Map.entry("name", "Họ tên"),
                Map.entry("topic", "java+http"),
                Map.entry("tag", "java"),
                Map.entry("tag", "http"));

        String body = formBody(fields);
        // name=H%E1%BB%8D+t%C3%AAn&topic=java%2Bhttp&tag=java&tag=http

        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://api.example.com/forms"))
                .timeout(Duration.ofSeconds(8))
                .header("Content-Type",
                        "application/x-www-form-urlencoded; charset=UTF-8")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Response: " + response.body());
    }
}
~~~

`Map.entry` trong ví dụ không nhận null. Nếu mô hình dữ liệu cho phép trường không có giá trị, cần quyết định **bỏ trường**, **gửi chuỗi rỗng** hay báo lỗi validation. Không tự biến mọi null thành chuỗi `"null"`.

Trong production, tái sử dụng một `HttpClient` qua nhiều request, quản lý xác thực theo hợp đồng, xử lý `IOException`/timeout và phân loại status cùng kết quả nghiệp vụ. Không ghi body chứa mật khẩu, token hay thông tin cá nhân vào log.

## 5. multipart/form-data: nhiều phần trong một body

Multipart tách body thành các **part**. Mỗi part có các header riêng và phần nội dung; một chuỗi đặc biệt gọi là **boundary** xác định vị trí bắt đầu/kết thúc.

~~~mermaid
flowchart TD
    A["HTTP Content-Type và boundary"] --> B["Delimiter mở part 1"]
    B --> C["Headers part 1"]
    C --> D["Nội dung text part 1"]
    D --> E["Delimiter mở part 2"]
    E --> F["Headers part 2"]
    F --> G["Các byte của file"]
    G --> H["Delimiter đóng multipart"]
~~~

Ví dụ gửi mô tả tiếng Việt và file CSV. Trong wire format thực tế, các dòng framing của multipart dùng **CRLF (`\r\n`)**:

~~~http
POST /documents HTTP/1.1
Host: api.example.com
Content-Type: multipart/form-data; boundary=courseBoundary27
Accept: application/json

--courseBoundary27
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Báo cáo doanh thu
--courseBoundary27
Content-Disposition: form-data; name="file"; filename="report.csv"
Content-Type: text/csv

date,total
2026-12-01,250
--courseBoundary27--
~~~

Đây là cách trình bày dễ đọc, không phải literal dump byte. Khi gửi thực tế, HTTP client cần bảo đảm framing tổng thể và mọi delimiter có xuống dòng đúng. Phần file có thể là byte nhị phân bất kỳ, không thể xem là văn bản.

### 5.1. Hiểu đúng boundary

Header tổng thể:

~~~http
Content-Type: multipart/form-data; boundary=courseBoundary27
~~~

Trong body, delimiter mở part là `--courseBoundary27`. Delimiter cuối là `--courseBoundary27--`. Hai dấu gạch ngang đầu là một phần của delimiter **trong body**, không thuộc giá trị `boundary` trên header.

Giá trị boundary phải thống nhất giữa header và body và không xuất hiện như delimiter trong byte của part. Thư viện thường sinh chuỗi ngẫu nhiên đủ dài để giảm khả năng va chạm. Nếu ghi `Content-Type: multipart/form-data` mà thiếu boundary, hoặc khai báo boundary khác body, server thường không parse được.

**Với Spring và các builder multipart cấp cao, không tự ghép boundary thủ công.** Builder có nhiệm vụ sinh boundary và serialise body cùng một giá trị. Với JDK `HttpClient` nếu tự tạo multipart, trách nhiệm đó thuộc về người viết code.

### 5.2. Header từng part: name, filename và Content-Type

Trường văn bản:

~~~http
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8
~~~

Trường file:

~~~http
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf
~~~

- `name` là tên trường form, có thể được lặp ở các part khác nhau.
- `filename` là metadata tên file do client cung cấp; phía server không được tin như đường dẫn lưu trữ.
- `Content-Type` ở từng part mô tả nội dung part và **khác** `Content-Type` của toàn request.
- Không phải part nào cũng bắt buộc có `Content-Type`. Với text tiếng Việt, đặt `text/plain; charset=UTF-8` giúp giảm mơ hồ.
- Khi upload nhiều file dưới cùng một tên, cách phổ biến là nhiều part có cùng `name` nhưng khác `filename`; tránh dựa vào dấu `[]` nếu contract không quy định.

### 5.3. File là byte, không phải chuỗi URL-encoded

Không đưa byte file vào `URLEncoder` rồi gửi như form text. Việc đó có thể làm thay đổi byte, tăng dung lượng và mất khả năng diễn giải theo endpoint upload. Với multipart, phần thân file được giữ dạng byte; parser phía server tách các part dựa trên boundary.

Header part phải được xây an toàn. Không đưa trực tiếp filename hoặc field name bất kỳ chứa `"`, CR hoặc LF vào `Content-Disposition`. Theo RFC 7578, có thể dùng percent-encoding cho filename trong những tình huống cần tương thích ký tự đặc biệt; tham số `filename*` của các ngữ cảnh `Content-Disposition` khác **không được dùng** trong `multipart/form-data` theo RFC này. Tính tương thích của tên file Unicode cần được kiểm thử với API nhận.

Server phải tự kiểm tra file name, kích thước, nội dung và quyền truy cập; phía client tự lọc filename không bảo vệ được server trước client khác.

## 6. Tạo multipart/form-data với JDK HttpClient

JDK `HttpClient` không có multipart builder cấp cao như Spring. Có thể tự ghép các `BodyPublisher` theo đúng cấu trúc multipart. Với Java 17+, `HttpRequest.BodyPublishers.concat(...)` cho phép ghép các đoạn header/CRLF ở dạng byte với file được đọc từ đĩa.

Ví dụ sau gửi trường mô tả và một file CSV. File được đọc bằng `BodyPublishers.ofFile(...)`, tránh nạp toàn bộ file vào một `byte[]`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.UUID;

public class MultipartUploadExample {
    private static HttpRequest.BodyPublisher utf8(String value) {
        return HttpRequest.BodyPublishers.ofByteArray(
                value.getBytes(StandardCharsets.UTF_8));
    }

    // Chỉ dùng tên file ASCII đơn giản trong phần header minh họa.
    private static String safeFilename(Path file) {
        String filename = file.getFileName().toString();
        String safe = filename.replaceAll("[^A-Za-z0-9._-]", "_");
        return safe.isBlank() ? "upload.bin" : safe;
    }

    public static void main(String[] args) throws Exception {
        Path path = Path.of("report.csv");
        if (!Files.isRegularFile(path)) {
            throw new IllegalArgumentException("Upload file does not exist");
        }

        String boundary = "JavaBoundary"
                + UUID.randomUUID().toString().replace("-", "");

        String textPartHeader = "--" + boundary + "\r\n"
                + "Content-Disposition: form-data; name=\"description\"\r\n"
                + "Content-Type: text/plain; charset=UTF-8\r\n"
                + "\r\n";

        String filePartHeader = "\r\n--" + boundary + "\r\n"
                + "Content-Disposition: form-data; name=\"file\""
                + "; filename=\"" + safeFilename(path) + "\"\r\n"
                + "Content-Type: text/csv\r\n"
                + "\r\n";

        String closing = "\r\n--" + boundary + "--\r\n";

        HttpRequest.BodyPublisher body = HttpRequest.BodyPublishers.concat(
                utf8(textPartHeader),
                utf8("Báo cáo tháng 12"),
                utf8(filePartHeader),
                HttpRequest.BodyPublishers.ofFile(path),
                utf8(closing));

        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://api.example.com/documents"))
                .timeout(Duration.ofSeconds(30))
                .header("Content-Type",
                        "multipart/form-data; boundary=" + boundary)
                .header("Accept", "application/json")
                .POST(body)
                .build();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~

Giải thích các chi tiết quan trọng:

1. **Một boundary duy nhất** được tạo và dùng ở cả `Content-Type` của request lẫn các delimiter.
2. **Các đoạn `\r\n` được ghi tường minh**. Không dùng `System.lineSeparator()` vì newline của hệ điều hành có thể không phải CRLF.
3. **Các field được encode thành byte UTF-8**, còn file được truyền từ file publisher; bản thân file không bị biến thành chuỗi.
4. **Filename được giới hạn ASCII** cho ví dụ. Trong sản phẩm thật, nếu cần bảo toàn tên Unicode phải dùng một chiến lược encode/escape tương thích với server. Không dùng raw filename chưa kiểm tra để xây HTTP part header.
5. **Không tự đặt `Content-Length`**. Thư viện thực hiện framing HTTP dựa trên body publisher. Nếu publisher không biết trước độ dài, nó có thể áp dụng cơ chế truyền phù hợp với HTTP version.
6. **File phải ổn định trong lúc gửi**. Nếu bị ghi đè giữa chừng hoặc giữa hai attempt retry, request có thể mang nội dung khác với ban đầu.

Đây là multipart builder tối thiểu cho hai part với tên cố định, chưa giải quyết mọi trường hợp như filename quốc tế hóa, nhiều part động, content type tùy biến, stream một lần hay resource cleanup. Khi triển khai rộng, nên dùng thư viện multipart được kiểm chứng hoặc abstraction Spring thích hợp.

### 6.1. Vì sao header Content-Type phải khớp body?

Nếu client tạo boundary `JavaBoundary123` nhưng lại gửi header:

~~~http
Content-Type: multipart/form-data; boundary=OtherBoundary
~~~

server sẽ tìm delimiter `--OtherBoundary` và không nhận ra các part hiện có. Triệu chứng thường là `400 Bad Request`, “missing multipart file”, “invalid boundary” hoặc request bị từ chối ở tầng parser.

Một lỗi khác là tự gắn `Content-Type: multipart/form-data` **không kèm boundary** trong khi thư viện đã tự tạo body có boundary riêng. Với thư viện tự động, nên để thư viện quản lý đầy đủ cả serialization và header.

## 7. Dùng Spring RestClient cho form và multipart

Spring Framework 6.1+ cung cấp `RestClient` và hệ thống message converter để gửi form. Một `MultiValueMap` có thể chứa nhiều giá trị cho cùng tên field, tránh mất dữ liệu khi server mong đợi trường lặp.

### 7.1. Form URL-encoded

~~~java
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("name", "Họ tên");
form.add("tag", "java");
form.add("tag", "http");

String response = restClient.post()
        .uri("/forms")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(form)
        .retrieve()
        .body(String.class);
~~~

Spring converter phù hợp sẽ encode tên/giá trị và xây body. Với hợp đồng yêu cầu charset cụ thể, xác định codec/converter được dùng và cấu hình charset cho nhất quán; không giả định mọi server đều giải mã Unicode như nhau.

### 7.2. Multipart text và file

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Báo cáo tháng 12");
parts.add("file", new FileSystemResource(Path.of("report.csv")));

String response = restClient.post()
        .uri("/documents")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .body(String.class);
~~~

Đối tượng `FileSystemResource` tham chiếu file trên hệ thống chạy client; code cần kiểm tra file tồn tại, kích thước và quyền đọc. Spring tự tạo boundary và các header cần thiết. Nếu API quy định media type riêng cho part, có thể đưa part dưới dạng `HttpEntity<?>` kèm header tương ứng hoặc chọn builder phù hợp.

Trong `RestClient.retrieve()`, HTTP 4xx/5xx mặc định có thể phát sinh exception; đây là **lỗi HTTP có response**, khác với lỗi DNS/TCP/TLS khi chưa nhận được response hoàn chỉnh. Cần đọc/ánh xạ error body theo hợp đồng.

## 8. Dùng Spring WebClient cho multipart

Với ứng dụng reactive, `WebClient` kết hợp `MultipartBodyBuilder` để khai báo part và codec sinh body:

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

MultipartBodyBuilder multipart = new MultipartBodyBuilder();
multipart.part("description", "Báo cáo tháng 12")
        .contentType(MediaType.TEXT_PLAIN);
multipart.part("file", new FileSystemResource(Path.of("report.csv")))
        .contentType(MediaType.parseMediaType("text/csv"));

Mono<String> response = webClient.post()
        .uri("/documents")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(BodyInserters.fromMultipartData(multipart.build()))
        .retrieve()
        .bodyToMono(String.class);
~~~

`Mono<String>` mô tả tác vụ bất đồng bộ; việc gửi thường diễn ra khi reactive pipeline được subscribe. Không dùng `block()` tùy tiện trong luồng non-blocking. Với file lớn, chọn resource/codec hỗ trợ streaming và kiểm soát bộ nhớ. Nếu nguồn body là một stream chỉ đọc một lần, có thể **không phát lại được** trong lần retry.

### 8.1. So sánh cách xử lý HTTP response

| Thư viện | Gặp HTTP 4xx/5xx | Gặp lỗi truyền thông |
| --- | --- | --- |
| JDK `HttpClient.send` | Trả `HttpResponse` chứa status | Thường ném `IOException` hay lớp con; timeout có lớp exception riêng |
| Spring `RestClient.retrieve()` | Mặc định ném exception theo status | Exception khi kết nối, TLS, I/O không hoàn tất |
| Spring `WebClient.retrieve()` | Mặc định phát lỗi trong reactive pipeline | Phát tín hiệu lỗi I/O hoặc timeout trong pipeline |

Một response `202 Accepted` sau khi upload có thể chỉ là “đã nhận để xử lý”. Client cần tra cứu operation ID hoặc lắng nghe callback theo API để xác định nghiệp vụ hoàn tất. Không thể suy luận chỉ từ việc multipart được serialize đúng.

## 9. Body size, streaming và HTTP framing

Một form URL-encoded vài trăm byte thường dễ tạo sẵn chuỗi. Multipart có thể chứa file nhiều GB; nếu dùng `Files.readAllBytes(...)` với file lớn, heap dễ tăng mạnh hoặc cạn bộ nhớ. Những điểm cần xem xét:

- **BodyPublisher và replayability:** file publisher có thể đọc lại từ file, nhưng phải đảm bảo nội dung file ổn định. InputStream hoặc publisher một lần không tự nhiên có khả năng phát lại.
- **Content-Length và Transfer-Encoding:** với HTTP/1.1, client có thể dùng `Content-Length` khi biết trước kích thước, hoặc truyền chunked khi phù hợp. Với HTTP/2, DATA frames đảm nhiệm framing; không dùng chunked transfer coding HTTP/1.1.
- **Tài nguyên server:** server/gateway có thể giới hạn tổng kích thước request, số part, kích thước part riêng, dung lượng đĩa tạm và thời gian upload.
- **Timeout:** thời gian request có thể gồm kết nối, gửi body, chờ xử lý và đọc response. Một request tải file lớn cần ngân sách khác với form nhỏ.
- **Backpressure:** ở reactive client, tiêu thụ và phát dữ liệu cần phù hợp tốc độ mạng để tránh buffer không giới hạn.

Một số API hỗ trợ upload dạng chunk nhiều request, resumable upload hoặc pre-signed URL để gửi file lớn. Đó là **giao thức ở tầng ứng dụng** và phải theo tài liệu của dịch vụ; không tự chia multipart/form-data thành nhiều request nếu server không hỗ trợ.

## 10. Timeout, retry và kết quả chưa xác định

Trong ứng dụng tích hợp dịch vụ, request form/multipart có thể tạo dữ liệu thật. Nếu kết nối bị ngắt sau khi server nhận đủ body nhưng trước khi client nhận phản hồi, **client không biết chắc server đã lưu hay chưa**.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as API server
    C->>S: POST multipart (file + metadata)
    Note over S: Server lưu file thành công
    S--xC: Response bị mất do mạng
    Note over C: Timeout; kết quả phía server chưa rõ
    C->>S: GET trạng thái theo request ID
    S-->>C: File đã tồn tại
    Note over C: Không POST lại tạo bản sao
~~~

Cách xử lý hợp lý:

1. Xác định lỗi DNS, connect, TLS, timeout, read/write hay HTTP status; không gom tất cả thành “upload thất bại”.
2. Nếu server đã trả `409` hoặc `413`, xử lý theo hợp đồng; retry nguyên request nhiều lần thường không giải quyết được nguyên nhân.
3. Nếu mất kết nối sau khi gửi request, ưu tiên **idempotency key**, operation ID hoặc API tra cứu trạng thái nếu server hỗ trợ.
4. Chỉ retry khi thao tác và body an toàn để phát lại. Giữ cùng idempotency key cho cùng một thao tác logic; không tạo key mới sau mỗi attempt nếu contract yêu cầu dùng lại key.
5. Đặt giới hạn lần thử, exponential backoff/jitter và deadline tổng. Khi server trả `429` hay `503` cùng `Retry-After`, cân nhắc header đó theo chính sách retry.
6. Không tạo lại HTTP client trên mỗi attempt; dùng connection pool và cấu hình timeout có chủ đích.

**Lưu ý:** HTTP method `POST` không mặc nhiên idempotent. Sự hiện diện của header `Idempotency-Key` chỉ có hiệu lực nếu server thật sự hỗ trợ và định nghĩa phạm vi khóa.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Server báo thiếu field | Sai `name`, thiếu part, value bị tách do dấu `&` | Kiểm tra field names và body đã serialize |
| Giá trị dấu `+` bị đổi thành khoảng trắng | Dấu cộng thật không được mã hóa thành `%2B` | Kiểm tra encoding trên form body |
| Tiếng Việt bị lỗi dấu | Charset không nhất quán | Kiểm tra UTF-8 của encoder và decoder |
| Server báo thiếu boundary | Header `Content-Type` không có boundary | Để framework tạo hoặc ghép đúng header |
| Server parse 0 file | Sai `name="file"`, boundary, CRLF hoặc part header | Đối chiếu contract và byte thực tế |
| File trên server sai kích thước | Body bị cắt, stream đóng sớm, byte bị encode lại | So hash/byte count của file hai phía |
| `400 Bad Request` | Form/multipart sai cấu trúc | Kiểm tra mã lỗi từ parser và body theo bytes |
| `413 Content Too Large` | Vượt giới hạn request/part | Kiểm tra gateway/server limit; đổi chiến lược upload nếu cần |
| `415 Unsupported Media Type` | Media type toàn request hay từng part không được chấp nhận | Đối chiếu header với contract |
| `401/403` | Xác thực hoặc phân quyền chưa đúng | Kiểm tra token, scope, mTLS/proxy auth |
| `422` | Dữ liệu được nhận nhưng không qua validation nghiệp vụ | Đọc error body và sửa dữ liệu |
| Timeout sau upload | Server xử lý lâu hoặc response bị mất | Tra cứu trạng thái trước khi thử lại |

Khi debug multipart, cần nhìn **byte thực tế** vì log thường che khác biệt giữa `\n` và `\r\n`. Không bật logging toàn bộ request trong môi trường có file nhạy cảm, mật khẩu hay token.

## 12. Bảo mật cho form và multipart

### 12.1. Đối với form URL-encoded

- Dùng HTTPS khi truyền dữ liệu nhạy cảm.
- Không đặt mật khẩu, token hoặc dữ liệu cá nhân vào URL/query để thay thế form body.
- Encode từng tên và giá trị, tránh chèn thêm field ngoài ý muốn.
- Áp dụng giới hạn kích thước/số lượng trường và validation theo contract.
- Không log body của endpoint đăng nhập hoặc token.

### 12.2. Đối với file multipart

- Kiểm tra file tồn tại, kích thước và loại dữ liệu trước khi gửi; server vẫn phải tự xác thực.
- Không tin vào phần mở rộng hoặc media type do client cung cấp. Header `Content-Type: application/pdf` không chứng minh file thật là PDF.
- Không dùng `filename` như đường dẫn lưu file. Server phải xử lý path traversal, tên trùng, độ dài, ký tự điều khiển và chính sách đặt tên riêng.
- Không đưa raw user input vào header part; tránh CR/LF injection trong `Content-Disposition`.
- Giới hạn số part, dung lượng body, thời gian upload và kích thước lưu trữ tạm ở server.
- Nếu cần, kiểm tra nội dung và quét file theo chính sách bảo mật của hệ thống trước khi đưa vào xử lý.
- Không tiết lộ access token, private key, nội dung file hoặc tên file chứa thông tin cá nhân trong log/metric.
- Nhớ rằng multipart chỉ là định dạng đóng gói; nó **không tự mã hóa hay xác thực** dữ liệu. HTTPS/TLS và cơ chế auth vẫn cần được cấu hình riêng.

## 13. Quan sát và kiểm thử form upload

Trong telemetry, nên tách thông tin cấu trúc request khỏi dữ liệu nhạy cảm. Có thể ghi method, route chuẩn hóa, media type, số part, tổng byte, thời gian gửi, status HTTP, retry attempt và business outcome. Không dùng filename hay giá trị input làm metric label có cardinality cao.

### Ma trận kiểm thử thực hành

| Test case | Kỳ vọng |
| --- | --- |
| URL-encoded có khoảng trắng | Dấu cách được encode dạng `+` và server giải mã đúng |
| URL-encoded có `+`, `&`, `=` | Ký tự dữ liệu được percent-encode, không tạo field giả |
| URL-encoded có tiếng Việt | Unicode round-trip đúng bằng UTF-8 |
| Nhiều giá trị cùng field | Hai giá trị đến server, không bị ghi đè |
| Trường rỗng hoặc thiếu | Ứng xử theo hợp đồng, không tự gán null thành `"null"` |
| Multipart text + file | Đúng các part, đúng name, byte file không thay đổi |
| Nhiều file cùng field | Server nhận đủ số file |
| File nhị phân chứa CR/LF và dấu `&` | File giữ nguyên bytes, không bị xử lý như form text |
| Boundary thiếu/sai | Server trả lỗi parse và client phân loại đúng HTTP response |
| CRLF sai trong multipart | Test phát hiện body không tuân thủ framing |
| Filename có ký tự đặc biệt | Không injection; server nhận tên theo quy ước tương thích |
| File quá lớn | Phân loại `413`/lỗi giới hạn và giải phóng tài nguyên |
| Server đóng socket giữa upload | Client ghi nhận I/O failure; không khẳng định giao dịch chắc chắn chưa xử lý |
| Server nhận upload rồi mất response | Retry/đối soát không tạo tài nguyên trùng |
| `202 Accepted` sau upload | Client báo đang xử lý và có cơ chế theo dõi trạng thái cuối |

Dùng WireMock hoặc MockWebServer để kiểm tra request header/body và mô phỏng status, delay, disconnect. Để kiểm tra parser multipart thực tế, có thể chạy HTTP test server với multipart parser của framework đích. Khác biệt byte là quan trọng: body multipart hợp lệ cần boundary/CRLF nhất quán, chứ không chỉ “nhìn giống multipart” trong console.

Một kiểm tra byte-level hữu ích là bảo đảm body bắt đầu bằng `--<boundary>\r\n`, các header part kết thúc bằng `\r\n\r\n` và delimiter đóng có dạng `\r\n--<boundary>--\r\n` khi nó theo sau một part.

## 14. Bài tập tình huống

Ứng dụng tích hợp cổng hồ sơ có hai endpoint:

- `POST /cases/search` nhận `caseId` và nhiều `status` bằng `application/x-www-form-urlencoded`.
- `POST /cases/{id}/attachments` nhận `description` và file PDF bằng `multipart/form-data`; phản hồi `202 Accepted` cùng `operationId`.

Yêu cầu thực hành:

1. Tạo form chứa `caseId=HỒ SƠ 01` và hai giá trị `status=OPEN`, `status=PENDING`. Kiểm tra encoding UTF-8 và số giá trị server nhận.
2. Dùng multipart builder để gửi description tiếng Việt và một PDF. Xác minh boundary trong `Content-Type` khớp body, tên part đúng và hash byte file không đổi.
3. Mô phỏng `413`, `415`, timeout khi đang gửi và mất kết nối sau khi server đã nhận đủ file.
4. Với `202`, dùng `operationId` để theo dõi trạng thái xử lý; nếu timeout, dùng idempotency/đối soát để tránh tạo file trùng.
5. Ghi metric status, latency, số byte và attempt mà không lộ nội dung tài liệu hoặc dữ liệu cá nhân.

**Tiêu chí đạt:** client encode và serialize đúng, nhận diện được lỗi tầng mạng/HTTP/nghiệp vụ, có chính sách retry an toàn và không báo hoàn tất nghiệp vụ khi công việc vẫn đang xử lý.

## 15. Ghi nhớ

- `application/x-www-form-urlencoded` là tập cặp tên–giá trị được mã hóa theo quy tắc form: dấu cách thành `+`, dấu cộng thật thành `%2B`; encode tên và giá trị riêng.
- `multipart/form-data` chứa nhiều part với `Content-Disposition`, `Content-Type` tùy part và boundary. Boundary/header/body phải khớp; framing dùng CRLF.
- Multipart phù hợp upload file dạng byte; URL-encoded phù hợp dữ liệu form text. Tên trường lặp, charset và filename phải đúng hợp đồng.
- Ưu tiên multipart builder của Spring hoặc thư viện được kiểm chứng khi cấu trúc phức tạp; với JDK `HttpClient` có thể ghép `BodyPublisher` nếu hiểu đầy đủ wire format.
- Timeout khi gửi form/file không chứng minh server chưa ghi dữ liệu; idempotency, đối soát, giới hạn retry và quan sát trạng thái cuối là những thành phần quan trọng của HTTP client tin cậy.

Làm chủ hai định dạng này giúp ứng dụng tích hợp dịch vụ gửi chính xác dữ liệu form và file, đồng thời giữ được khả năng xử lý lỗi mạng, phản hồi HTTP, xác thực và kết quả nghiệp vụ một cách có kiểm soát.



