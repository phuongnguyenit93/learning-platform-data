# Dòng trạng thái HTTP/1.1 và vai trò giới hạn của cụm mô tả

Trong giao tiếp client–server qua HTTP, một phản hồi không chỉ có body JSON hay HTML. Ở **HTTP/1.1**, server bắt đầu mỗi phản hồi bằng một **dòng trạng thái** (*status line*) để báo phiên bản HTTP dùng trong thông điệp và mã trạng thái của request. Dòng này còn có một phần văn bản gọi là **cụm mô tả** (*reason phrase*), chẳng hạn `OK` hoặc `Not Found`. Cụm mô tả giúp con người đọc log, nhưng **không quyết định ngữ nghĩa của phản hồi**: client phải căn cứ vào **mã trạng thái số**.

Đây là một mảnh ghép quan trọng của hành trình HTTP request–response: URL và method cho biết client muốn làm gì; status code cho biết kết quả theo ngữ nghĩa HTTP; headers hướng dẫn cache, redirect, thương lượng nội dung và cách xử lý content; body mang dữ liệu nếu có. Đọc sai dòng trạng thái có thể khiến ứng dụng nhầm lỗi thành công, bỏ qua redirect hoặc báo lỗi truyền tải không chính xác.

Sau bài này, bạn có thể tự phân tích dòng trạng thái HTTP/1.1 ở mức cú pháp, phân biệt status code với reason phrase, đọc trace có nhiều phản hồi tạm thời, và hiểu vì sao HTTP/2/HTTP/3 không dùng dòng trạng thái dạng văn bản này trên đường truyền.

## 1. Dòng trạng thái nằm ở đâu trong response?

Ví dụ một request và response HTTP/1.1:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60
Connection: close

{"id":42,"name":"Keyboard"}
```

Trong đoạn trên:

- `GET /v1/products/42 HTTP/1.1` là **request line**, thuộc thông điệp client gửi.
- `HTTP/1.1 200 OK` là **status line**, mở đầu phản hồi server gửi.
- `Content-Type` và `Cache-Control` là **response headers**; chúng không nằm trong dòng trạng thái.
- Dòng trống kết thúc phần header; chuỗi JSON phía sau là **response content/body**.

Trong HTTP/1.1, thông điệp phản hồi có cấu trúc khái quát:

```text
HTTP/1.1 200 OK\r\n       ← status line
Content-Type: application/json\r\n
Cache-Control: no-store\r\n   ← header fields
Connection: close\r\n
\r\n                       ← kết thúc phần header
{"ok":true}                 ← response body (nếu có)
```

Ký hiệu `\r\n` là cặp byte **CRLF** (carriage return + line feed), dấu kết thúc dòng theo cú pháp HTTP/1.1. Trong log hoặc DevTools, công cụ có thể hiển thị xuống dòng thông thường thay vì viết nguyên hai ký tự `\r`, `\n` như ví dụ.

**Đừng nhầm request line với status line.** Request line có thứ tự `METHOD SP request-target SP HTTP-version`, còn status line có thứ tự `HTTP-version SP status-code SP reason-phrase`. Cả hai cùng có thể chứa `HTTP/1.1` nhưng ở vị trí khác nhau.

## 2. Cú pháp chính xác của status line trong HTTP/1.1

Có thể mô tả dòng trạng thái theo ngữ pháp HTTP như sau:

```abnf
status-line   = HTTP-version SP status-code SP [ reason-phrase ]
status-code   = 3DIGIT
```

Dấu `CRLF` kết thúc dòng trạng thái sau các thành phần này. Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `HTTP-version` | Phiên bản HTTP của thông điệp phản hồi | `HTTP/1.1` |
| `SP` thứ nhất | Một dấu cách ASCII (byte `0x20`) phân cách version và code | Dấu cách giữa `HTTP/1.1` và `200` |
| `status-code` | Chính xác ba chữ số thập phân | `200`, `301`, `404`, `503` |
| `SP` thứ hai | Dấu cách sau mã trạng thái | Dấu cách sau `404` |
| `reason-phrase` | Văn bản mô tả tùy chọn phục vụ con người | `OK`, `Not Found`, hoặc để trống |
| `CRLF` | Kết thúc dòng | Byte `0x0D 0x0A` |

Ví dụ nhìn theo từng đoạn:

```text
HTTP/1.1 404 Not Found\r\n
^^^^^^^^ ^^^ ^^^^^^^^^
version  code reason phrase
```

### 2.1. Cụm mô tả có thể hoàn toàn rỗng

Ở HTTP/1.1, **dấu cách sau status code vẫn thuộc cú pháp bắt buộc**, nhưng nội dung của reason phrase là **tùy chọn**:

```text
HTTP/1.1 204 \r\n
             ^
             SP vẫn có; reason phrase trống
```

Trong nhiều công cụ hiển thị, dấu cách cuối dòng không nhìn thấy rõ. Đừng kết luận cú pháp sai chỉ vì log không hiện chữ `No Content`. Ngược lại, chuỗi `HTTP/1.1 204` **không có dấu cách thứ hai** không khớp đúng mẫu status line nghiêm ngặt, dù một số bộ phân tích tương thích có thể xử lý linh hoạt.

Reason phrase có thể chứa khoảng trắng và ký tự văn bản được giao thức cho phép; vì vậy việc chỉ `split(" ")` rồi giả định reason phrase luôn là “từ thứ ba” sẽ sai với `Not Found`, `Service Unavailable` hay cụm chứa nhiều khoảng trắng. Cũng không nên giả định mã hóa ngôn ngữ của reason phrase là UTF-8.

### 2.2. Những điều dòng trạng thái *không* nói lên

Nhìn riêng `HTTP/1.1 200 OK`, bạn **chưa biết**:

- Body là JSON, HTML, file nhị phân hay không có content; phải đọc `Content-Type`, method và quy tắc nội dung của status.
- Response có thể lưu cache hay không; phải đọc các trường như `Cache-Control`, `ETag`, `Vary` và xét ngữ cảnh request.
- Server có đang yêu cầu chuyển hướng hay không nếu chưa đọc mã 3xx và `Location`.
- Kết nối có giữ để tái sử dụng hay không; cần đọc framing, headers liên quan và trạng thái kết nối.
- Toàn bộ body đã đến đủ hay chưa; status line có thể đã đến trong khi truyền content bị ngắt giữa chừng.

Phiên bản `HTTP/1.1` trong status line là **phiên bản giao thức ở tầng thông điệp này**, không phải phiên bản TLS, không chứng minh dùng HTTPS, và không chứng minh toàn bộ chuỗi CDN → proxy → server đều dùng HTTP/1.1.

## 3. Mã trạng thái số mới là phần quyết định ngữ nghĩa

HTTP status code có ba chữ số. **Chữ số đầu** xếp kết quả vào nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| `1xx` | Thông tin tạm thời, thường xuất hiện trước final response | `100 Continue`, `103 Early Hints` |
| `2xx` | Thành công theo ý nghĩa của mã cụ thể | `200 OK`, `201 Created`, `204 No Content` |
| `3xx` | Redirect hoặc kết quả liên quan đến cache/điều kiện | `301 Moved Permanently`, `304 Not Modified`, `307 Temporary Redirect` |
| `4xx` | Request không thể được đáp ứng do vấn đề phía client hoặc ngữ cảnh request | `400 Bad Request`, `401 Unauthorized`, `404 Not Found` |
| `5xx` | Server hoặc một tầng trung gian không thể hoàn thành request | `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable` |

Trong phạm vi các mã trạng thái được HTTP định nghĩa, ý nghĩa của `404` không thay đổi chỉ vì server đặt reason phrase là `OK`. Tương tự, `200` vẫn có nghĩa thành công theo ngữ nghĩa HTTP dù reason phrase bị đặt thành `Not Found`.

Ví dụ cố ý đặt reason phrase “không khớp” để kiểm tra cách đọc:

| Status line nhận được | Kết luận dựa trên code | Không nên kết luận |
|---|---|---|
| `HTTP/1.1 200 OK` | `200` — thành công | “Chắc chắn body là JSON hợp lệ” |
| `HTTP/1.1 200 Not Found` | Vẫn là `200` | “Request nhận `404`” |
| `HTTP/1.1 404 Everything Fine` | `404` — tài nguyên đích không tìm thấy/theo chính sách | “Request thành công vì có chữ Fine” |
| `HTTP/1.1 503 Back Soon` | `503` — dịch vụ hiện không sẵn sàng | “Retry ngay và vô hạn vì phrase bảo Soon” |
| `HTTP/1.1 204 ` | `204` — thành công, không có response content | “Response sai vì thiếu chữ No Content” |

Các reason phrase bất thường ở bảng trên chỉ dùng **minh họa nguyên tắc**; thực tế nên dùng cụm quen thuộc hoặc để trống để log dễ đọc. Ngay cả khi cụm mô tả có vẻ đúng, **hành động của client vẫn phải dựa vào status code và những thông tin cần thiết khác**.

### 3.1. Không gộp mọi 2xx, 3xx hoặc 4xx vào một hành vi

Chữ số đầu giúp phân nhóm, còn **toàn bộ ba chữ số** quyết định ngữ nghĩa cụ thể:

- `200` có thể có representation, còn `204` không có response content.
- `201` báo tạo tài nguyên; `202` chỉ báo request đã được chấp nhận để xử lý, **chưa bảo đảm công việc đã hoàn tất**.
- `301`/`302` và `307`/`308` có khác biệt về xử lý method khi redirect.
- `304` là tín hiệu dùng lại representation đã cache, không phải yêu cầu đi tới một URL mới.
- `401` liên quan đến xác thực; `403` thể hiện việc từ chối đáp ứng.
- `502`/`504` thường liên quan proxy hoặc gateway, trong khi lỗi kết nối trước khi nhận được status line **không phải** một mã HTTP do client tự gán.

Reason phrase không cung cấp ngoại lệ nào cho các quy tắc này.

## 4. Vai trò giới hạn của reason phrase

Trong HTTP/1.1, reason phrase là phần văn bản ngắn sau status code. Các server thường dùng cụm tiếng Anh quen thuộc, ví dụ:

```text
HTTP/1.1 200 OK
HTTP/1.1 201 Created
HTTP/1.1 301 Moved Permanently
HTTP/1.1 404 Not Found
HTTP/1.1 500 Internal Server Error
```

Tuy nhiên, reason phrase chỉ nhằm **giúp con người nhận biết ngắn gọn trạng thái**. Nó không phải định danh ổn định để hệ thống xử lý nghiệp vụ. Giao thức không yêu cầu client diễn giải reason phrase để xác định kết quả.

### 4.1. Vì sao không nên dựa vào reason phrase?

**Reason phrase không bắt buộc có nội dung.** Dòng `HTTP/1.1 200 ` với phrase rỗng vẫn có thể hợp lệ. Ứng dụng phụ thuộc vào `OK` sẽ bỏ sót phản hồi thành công này.

**Reason phrase không có giá trị chuẩn hóa bắt buộc.** Hai server, proxy hoặc thư viện có thể hiển thị `200 OK`, `200 Success` hoặc `200 `. Một server còn có thể dùng phrase gây hiểu nhầm; status code vẫn giữ nguyên.

**Reason phrase có thể thay đổi khi qua trung gian.** Proxy hoặc cổng kết nối có thể tạo response của chính nó, chuyển đổi cú pháp hay ghi lại phần mô tả. Muốn biết kết quả HTTP ở client, cần mã được nhận tại client, không suy đoán từ câu chữ ghi ở một tầng khác.

**Reason phrase không phải thông điệp lỗi chi tiết.** Không dùng câu `Not Found` để giải thích “thiếu tham số nào”, “quyền nào bị từ chối”, hay “nên retry sau bao lâu”. Hãy dùng headers thích hợp và, khi có, body lỗi có cấu trúc.

**Reason phrase có thể không tồn tại trong giao thức đang dùng.** HTTP/2 và HTTP/3 chuyển status bằng `:status` và không truyền reason phrase. Nếu logic cần tìm chữ `OK`, nó không có cơ sở khi đổi phiên bản.

### 4.2. Ví dụ cách kiểm tra sai và đúng

Giả sử một chương trình nhận response có mã `404` nhưng reason phrase `All Good`.

**Sai:**

```java
// Pseudocode minh họa cách xử lý sai:
if (reasonPhrase.equals("All Good") || reasonPhrase.equals("OK")) {
    showSuccess();
}
```

**Đúng về nguyên tắc:**

```java
// statusCode là số lấy từ HTTP client:
if (statusCode >= 200 && statusCode < 300) {
    handleSuccessfulHttpResponse();
} else if (statusCode == 404) {
    handleNotFound();
} else {
    handleOtherHttpStatus(statusCode);
}
```

Đoạn thứ hai mới chỉ minh họa cách **ra quyết định bằng status code**. Khi triển khai thực tế, vẫn cần xét riêng `204`, `304`, `HEAD`, redirect, `Content-Type` và trường hợp body bị lỗi trong lúc truyền. Nên dùng loại dữ liệu status code do thư viện cung cấp thay vì tự cắt chuỗi phản hồi từ socket.

## 5. Phân biệt reason phrase với headers và body

Cả ba đều có thể chứa từ ngữ dễ hiểu, nhưng vai trò khác nhau:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Đã vượt giới hạn yêu cầu."
}
```

| Vị trí | Dữ liệu | Vai trò |
|---|---|---|
| Status line | `429` | Mã trạng thái HTTP: client đang bị giới hạn tần suất request |
| Status line | `Too Many Requests` | Reason phrase để người đọc hiểu nhanh; không quyết định xử lý |
| Header | `Retry-After: 120` | Gợi ý chờ **120 giây** trước khi thử lại |
| Header | `Content-Type: application/problem+json` | Kiểu dữ liệu representation của response |
| Body | `detail` | Giải thích cụ thể cho ứng dụng/người dùng |

Nếu chỉ muốn biết response thuộc tình huống rate limit, hãy kiểm tra mã `429`. Nếu muốn biết khoảng trì hoãn được gợi ý, đọc `Retry-After`. Nếu muốn thông báo rõ hơn, parse body theo `Content-Type` và schema đã thống nhất. **Không cố đưa toàn bộ thông tin nghiệp vụ vào reason phrase.**

Trường hợp không có body cũng thường gặp:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

`204` là thành công và không có response content, không phải “server quên gửi JSON”. Nếu status line chỉ ghi `HTTP/1.1 204 `, kết luận này vẫn giữ nguyên.

## 6. Một request có thể có nhiều status line

Khi đọc log, thấy nhiều dòng mở đầu bằng `HTTP/1.1` **không nhất thiết** là protocol error. Một server có thể gửi các **informational responses** trước phản hồi cuối cùng.

### 6.1. Ví dụ `100 Continue` rồi `201 Created`

Client chuẩn bị upload nội dung lớn và dùng `Expect: 100-continue`:

```http
POST /files HTTP/1.1
Host: upload.example.test
Content-Type: application/octet-stream
Content-Length: 4096
Expect: 100-continue

```

Server có thể trả sớm:

```http
HTTP/1.1 100 Continue

```

Sau khi client gửi request body và server xử lý, phản hồi cuối cùng là:

```http
HTTP/1.1 201 Created
Location: /files/92
Content-Length: 0

```

Ở đây `100 Continue` và `201 Created` là **hai status lines của cùng một request** trong hai giai đoạn khác nhau. `100` không có response body và chưa kết luận upload thành công; `201` mới báo tài nguyên đã được tạo.

### 6.2. Ví dụ `103 Early Hints` rồi `200 OK`

```http
HTTP/1.1 103 Early Hints
Link: </assets/site.css>; rel=preload; as=style

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Connection: close

<!doctype html><html><body>Trang đã tải</body></html>
```

`103` chứa gợi ý giúp client chuẩn bị tài nguyên sớm; `200` mới quyết định kết quả cuối. Các dòng status đều có reason phrase riêng, nhưng client vẫn phải đọc các mã số. Status code `1xx` thông thường không có body.

**Ngoại lệ quan trọng:** `101 Switching Protocols` đánh dấu việc server đồng ý chuyển giao thức (chẳng hạn upgrade HTTP/1.1 sang WebSocket). Sau handshake hợp lệ, kết nối chuyển sang giao thức khác thay vì chờ một final HTTP response thông thường.

### 6.3. Redirect tạo request mới

Khác với informational response, `302 Found` là **phản hồi cuối cùng của request hiện tại**:

```text
Request #1: GET /old
Response #1: HTTP/1.1 302 Found
             Location: /new

Request #2: GET /new
Response #2: HTTP/1.1 200 OK
```

Nếu HTTP client tự theo redirect, log có thể hiện hai status lines này liền nhau. Chúng thuộc **hai request**, không phải một cặp `1xx` và final của cùng request. Với các redirect khác nhau, việc giữ hay đổi method phụ thuộc mã 3xx cụ thể và hành vi client; không suy luận từ reason phrase `Found` hay `Moved Permanently`.

## 7. HTTP/2 và HTTP/3 không gửi reason phrase trên wire

Status line là đặc trưng của cú pháp thông điệp HTTP/1.x. Trong HTTP/2 và HTTP/3, các thông điệp được mã hóa bằng frame và header fields; status được mang trong **pseudo-header `:status`**, không có `HTTP/1.1 200 OK` dạng dòng văn bản.

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Truyền status | Status line: `HTTP/1.1 200 OK` | `:status: 200` trong HEADERS | `:status: 200` trong HEADERS |
| Reason phrase | Có vị trí tùy chọn sau status code | **Không có** | **Không có** |
| Cách kết thúc phần header | Dòng trống sau các header lines | Framing của giao thức | Framing trên QUIC stream |
| Nơi tìm response content | Phần sau header theo quy tắc message framing HTTP/1.1 | DATA frames trên stream | DATA frames trên stream |

Ví dụ minh họa **dạng logic**, không phải byte trên đường truyền:

```text
HTTP/1.1:
HTTP/1.1 404 Not Found
Content-Type: application/json

HTTP/2 hoặc HTTP/3:
:status: 404
content-type: application/json
```

Nếu DevTools hoặc thư viện hiển thị `HTTP/2 200`, đó có thể là **dòng tóm tắt do công cụ tạo** cho người đọc, chứ không phải status line theo cú pháp HTTP/1.1 thực sự đi trên mạng. Thiết kế client dùng `statusCode()` sẽ phù hợp hơn qua nhiều phiên bản; thiết kế dựa vào `OK` hoặc `Not Found` trong reason phrase sẽ không tương thích.

Khi debug qua reverse proxy hoặc CDN, client có thể dùng HTTP/2 còn upstream về origin dùng HTTP/1.1. Vì vậy muốn xác định cú pháp status line thực tế, cần xem **đúng chặng giao thức** đang quan sát.

## 8. Đọc status line bằng công cụ

### 8.1. Quan sát với curl

Có thể dùng một URL công khai hoặc endpoint thử nghiệm do bạn kiểm soát:

```bash
# Yêu cầu HTTP/1.1 (qua TLS nếu dùng https) và in response headers + body.
curl --http1.1 -i https://example.org/

# Chỉ yêu cầu HEAD và hiển thị response headers.
curl --http1.1 -I https://example.org/

# Quan sát chi tiết request, response và tình trạng kết nối.
curl --http1.1 -v https://example.org/

# Giữ nguyên redirect 3xx để quan sát phản hồi của request hiện tại.
curl --http1.1 -i https://example.org/some-path

# Chỉ khi muốn đi tiếp các redirect mới bật -L.
curl --http1.1 -v -L https://example.org/some-path
```

Với `-i`, curl thường in status line của HTTP/1.1 rồi các headers và body. Với `-I`, curl **gửi method HEAD**, nên response có thể khác một request GET. Với `-v`, các dòng bắt đầu bằng `<` trong trace phản ánh dữ liệu response nhìn từ curl; các dòng `>` là request. `--http1.1` giúp tránh nhầm biểu diễn HTTP/2 hoặc HTTP/3 nhưng không bảo đảm mọi proxy trung gian đều dùng HTTP/1.1.

Nếu dùng proxy HTTPS, trace đôi khi có status của **CONNECT** thiết lập tunnel (chẳng hạn `HTTP/1.1 200 Connection established`) trước response của endpoint thực tế. Đây là **trao đổi HTTP riêng với proxy**, không được coi là kết quả ứng dụng của `GET` phía sau. Tương tự, `-L` có thể làm xuất hiện status của nhiều redirect hop.

Không nên sao chép nguyên log verbose có `Authorization`, `Cookie` hoặc token lên nơi công khai.

### 8.2. Đọc mã và phiên bản bằng Java 11+

Java `HttpClient` cho phép đọc **status code dạng số** và **phiên bản HTTP**, mà không yêu cầu tách status line hay reason phrase:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class InspectResponseStatus {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.org/"))
                .GET()
                .build();

        HttpResponse<Void> response =
                client.send(request, HttpResponse.BodyHandlers.discarding());

        int code = response.statusCode();
        System.out.println("HTTP version: " + response.version());
        System.out.println("HTTP status code: " + code);

        if (code >= 200 && code < 300) {
            System.out.println("Nhóm thành công.");
        } else if (code >= 300 && code < 400) {
            System.out.println("Nhóm 3xx; kiểm tra Location hoặc cache.");
        } else if (code >= 400) {
            System.out.println("Nhóm lỗi HTTP.");
        }

        System.out.println("Location: " + response.headers()
                .firstValue("Location").orElse("(không có)"));
    }
}
```

`response.version()` cho biết phiên bản của response do client thực sự sử dụng; cấu hình `HTTP_1_1` ở request biểu thị lựa chọn mong muốn, còn kết quả cuối cần được xác nhận từ thư viện. `response.statusCode()` mới là căn cứ để xử lý. API `java.net.http.HttpResponse` **không cung cấp reason phrase làm thông tin bắt buộc để ứng dụng suy luận kết quả**.

Trong ví dụ này, body được bỏ qua có chủ ý; nếu muốn đọc JSON, file hoặc một stream lớn, cần chọn `BodyHandler` phù hợp, xem `Content-Type` và xử lý lỗi truyền tải. Endpoint này chỉ phục vụ minh họa quan sát status; không bảo đảm sẽ có redirect hoặc mã lỗi cụ thể.

## 9. Phân tích lỗi cú pháp và lỗi truyền tải

Nếu xây một parser HTTP/1.1 hoặc đọc bản ghi wire, cần phân biệt **status line sai cú pháp**, **status code báo lỗi** và **lỗi kết nối khi chưa nhận được response**.

| Dòng/vấn đề quan sát được | Cách hiểu |
|---|---|
| `HTTP/1.1 404 Not Found` | Cú pháp status line hợp lệ; mã HTTP là `404` |
| `HTTP/1.1 404 All good` | Reason phrase khác thường, nhưng mã vẫn là `404` |
| `HTTP/1.1 200 ` | Reason phrase rỗng; phù hợp mẫu status line |
| `HTTP/1.1 20 OK` | Không phù hợp yêu cầu **ba chữ số** của status code |
| `HTTP/1.1 OK` | Thiếu status code ba chữ số và dấu phân cách đúng |
| Kết nối bị ngắt trước status line | Không có HTTP status code đáng tin cậy để phân loại |
| Nhận `HTTP/1.1 200 OK` rồi thiếu một phần body | Đã nhận status code, nhưng **response content chưa hoàn chỉnh** |

Khi tự đọc byte từ socket HTTP/1.1, parser phải xác định chính xác ranh giới `CRLF`, giới hạn kích thước dòng/header và quy tắc framing của response. Không nên nhận dữ liệu tùy ý rồi dùng `split(" ")` như một parser HTTP hoàn chỉnh: reason phrase có thể nhiều từ, có thể rỗng, hoặc chứa ký tự không phải một dấu cách thông thường. Cũng không sử dụng reason phrase hay header chưa được kiểm soát để dựng phản hồi, vì ký tự xuống dòng trong dữ liệu không tin cậy có thể phá cấu trúc thông điệp.

**Status-line có lỗi cú pháp không đồng nghĩa server đã trả `500`.** Nếu parser không thể đọc phản hồi, ứng dụng có thể nhận exception/protocol error; chỉ báo HTTP status khi thực sự nhận và giải mã được status. Ngược lại, nhận được mã `503` là một **HTTP response thực sự** từ server hay tầng trung gian, không phải timeout tự động sinh ra ở client.

## 10. Bài tập tự kiểm tra

Đọc từng tình huống và xác định phần nào thực sự quyết định xử lý:

**Tình huống A**

```http
HTTP/1.1 200 Service Unavailable
Content-Type: application/json
Connection: close

{"ok":true}
```

**Tình huống B**

```http
HTTP/1.1 404 OK
Content-Type: text/plain
Connection: close

Resource not found
```

**Tình huống C**

```http
HTTP/1.1 103 Early Hints
Link: </app.css>; rel=preload; as=style

HTTP/1.1 500 Internal Server Error
Content-Length: 0

```

**Tình huống D**

```http
HTTP/1.1 302 Found
Location: /new
Content-Length: 0

```

**Tình huống E**

```text
:status: 204
cache-control: no-store
```

**Đáp án và giải thích:**

1. **A:** `200` là status code; dù phrase ghi `Service Unavailable`, client nhận một phản hồi thuộc nhóm `2xx`. Nếu payload thật mang lỗi nghiệp vụ, đó là vấn đề contract của API, không thể sửa bằng cách đọc reason phrase.
2. **B:** `404` là mã HTTP báo không tìm thấy; `OK` chỉ là phrase và không làm mã thành `200`.
3. **C:** `103` là phản hồi tạm thời không có body; `500` là final response quyết định kết quả request.
4. **D:** `302` là phản hồi cuối cùng của request hiện tại. `Location` cho biết URI mà client có thể chuyển tới bằng request mới; chữ `Found` không định nghĩa quy tắc redirect.
5. **E:** Đây là kiểu thể hiện logic của header `:status` trong HTTP/2/HTTP/3, không phải HTTP/1.1 status line và không có reason phrase. `204` báo thành công và không có response content.

## 11. Checklist khi đọc status line HTTP/1.1

1. **Tìm đúng message:** đang đọc response của request nào, trên hop nào, có proxy hoặc redirect không?
2. **Tách đúng các trường:** HTTP-version, dấu cách, ba chữ số status code, dấu cách, reason phrase tùy chọn và CRLF.
3. **Dùng mã số để quyết định:** xét toàn bộ ba chữ số, không so sánh chữ `OK`, `Found` hay `Error`.
4. **Kiểm tra có phản hồi trung gian không:** `100`/`103` có thể đi trước final; `101` có luồng upgrade đặc biệt.
5. **Đọc headers liên quan:** `Location` cho redirect, `Retry-After` cho trì hoãn, `Content-Type` cho body, `Cache-Control`/`ETag` cho cache.
6. **Xác định body có được phép tồn tại không:** ví dụ `204`, `304` và response cho `HEAD` không có response content theo quy tắc giao thức.
7. **Kiểm tra truyền tải đã hoàn tất chưa:** nhận status line không đồng nghĩa nhận đủ body; lỗi DNS/TLS/timeout trước response không có status code.
8. **Xác nhận phiên bản:** HTTP/2/HTTP/3 dùng `:status`, không có reason phrase trên wire.

**Ghi nhớ:** trong HTTP/1.1, status line có cấu trúc **phiên bản + mã số + cụm mô tả tùy chọn**, ngăn cách bằng dấu cách và kết thúc bằng CRLF. Mã số thể hiện kết quả theo ngữ nghĩa HTTP; reason phrase chỉ hỗ trợ người đọc và có thể bị thay đổi hoặc bỏ trống. Client xử lý đúng phải dựa vào **status code, headers, body và ngữ cảnh request/kết nối**, chứ không dựa vào câu chữ phía sau mã trạng thái.
