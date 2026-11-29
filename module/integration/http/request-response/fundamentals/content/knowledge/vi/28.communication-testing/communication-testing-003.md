# Kiểm thử nội dung rỗng, HEAD, 204 và 304

Trong hành trình HTTP request–response, **không có dữ liệu trong phần thân phản hồi** không phải lúc nào cũng mang cùng một ý nghĩa. Client có thể nhận một biểu diễn rỗng thật sự, một phản hồi chỉ trả metadata, một thao tác thành công nhưng không cần trả nội dung, hoặc một thông báo rằng biểu diễn đã lưu trong cache vẫn dùng được. Nếu chỉ kiểm tra `response.body.length == 0`, bài kiểm thử có thể bỏ sót lỗi về method, status code, header, cache và ranh giới thông điệp.

Bài thuộc chương **Kiểm thử giao tiếp**, trong phạm vi module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**: hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để client và server giao tiếp đúng ngữ nghĩa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **body dài 0 byte** với **phản hồi không được phép mang body**.
2. Thiết kế kiểm thử cho `HEAD`, `204 No Content` và `304 Not Modified` theo đúng ngữ nghĩa HTTP.
3. Kiểm tra `Content-Length`, `ETag`, `Last-Modified`, `Cache-Control`, `Vary` và các header liên quan mà không suy diễn sai từ việc thiếu body.
4. Thực hiện các luồng GET → HEAD, GET → conditional GET và thao tác trả 204 bằng `curl` hoặc Java `HttpClient`.
5. Nhận diện lỗi đóng gói thông điệp có thể làm lệch ranh giới response trên kết nối HTTP/1.1 tái sử dụng.

## 2. Trước tiên: “rỗng” có ít nhất bốn trường hợp

| Tình huống | Ví dụ | Body của response | Điều cần xác nhận |
| --- | --- | --- | --- |
| Biểu diễn rỗng hợp lệ | `GET /reports/empty` → `200 OK`, `Content-Length: 0` | Có thể có body dài **0 byte** | Status, nội dung mong đợi và độ dài biểu diễn |
| Yêu cầu chỉ lấy metadata | `HEAD /documents/42` → `200 OK` | **Không có** body theo phương thức HEAD | Header mô tả đúng biểu diễn mà GET tương ứng sẽ trả |
| Thao tác thành công, không trả nội dung | `POST /documents/42/ack` → `204 No Content` | **Không được có** body | Status 204; không có body, trailer hay `Content-Length` |
| Biểu diễn trong cache chưa thay đổi | Conditional `GET /documents/42` → `304 Not Modified` | **Không được có** body | Điều kiện request, validator, metadata cache; dùng lại bản đã lưu |

Sự phân biệt quan trọng nhất:

- `200 OK` với `Content-Length: 0` nói rằng response *có thể mang biểu diễn*, và biểu diễn lần này dài 0 byte.
- `HEAD` là một **request method**: bất kể response có status 200, 404 hay redirect, server không gửi response content cho yêu cầu HEAD.
- `204` và `304` là **status code** quy định response không được chứa content. Chúng vẫn có thể mang một số header có ý nghĩa.
- `304` không có nghĩa resource rỗng. Body cần hiển thị hoặc sử dụng thường đã nằm trong cache từ phản hồi `200` trước đó.

Vì vậy, một assertion chỉ nhìn vào độ dài body không đủ để khẳng định các tình huống trên đúng.

## 3. HEAD: lấy thông tin như GET mà không tải biểu diễn

### 3.1. Ngữ nghĩa của HEAD

`HEAD` giống `GET` về đối tượng tài nguyên và phần lớn cách xử lý, ngoại trừ server **không được gửi nội dung phản hồi**. Nó hữu ích khi client muốn xem metadata (ví dụ: `Content-Type`, `Content-Length`, `ETag`, `Last-Modified`, `Cache-Control`) trước khi cân nhắc GET hoặc muốn kiểm tra sự tồn tại, khả năng truy cập và thay đổi tài nguyên.

Với cùng URL, cùng header thương lượng nội dung và cùng trạng thái tài nguyên, HEAD thường nhận status cùng ý nghĩa với GET. HEAD **không bảo đảm luôn trả 200**: tài nguyên không tồn tại vẫn có thể trả 404; tài nguyên cần chuyển hướng có thể trả 301/302/307/308 kèm `Location`; điều kiện cache có thể dẫn đến 304.

Server **nên** gửi các header giống response GET tương ứng, nhưng có thể bỏ qua một số header chỉ tính được khi tạo nội dung. Vì vậy, không nên so sánh hai tập header theo kiểu bằng nhau tuyệt đối: `Date` có thể khác, và HEAD được phép không có `Content-Length`.

### 3.2. `Content-Length` trên HEAD không đo body của HEAD

Ví dụ với biểu diễn JSON gồm đúng **20 byte ASCII**:

~~~http
GET /documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 20
ETag: "doc-v3"
Cache-Control: private, max-age=60
Vary: Accept

{"id":42,"name":"A"}
~~~

HEAD tương ứng có thể trả:

~~~http
HEAD /documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 20
ETag: "doc-v3"
Cache-Control: private, max-age=60
Vary: Accept

~~~

Phần rỗng sau dòng trắng kết thúc header ở ví dụ HEAD là **kết thúc response**, không phải điểm bắt đầu một body 20 byte. `Content-Length: 20` hợp lệ vì nó chỉ độ dài nội dung **sẽ được gửi nếu yêu cầu tương ứng là GET**. Nếu server gửi `Content-Length` trong HEAD, giá trị phải phù hợp với số byte nội dung của response GET tương ứng; nếu không biết chính xác thì nên bỏ header đó.

Khi kiểm thử HEAD:

1. Gửi GET vào một fixture ổn định, lưu status, media type, ETag và số byte biểu diễn thực tế.
2. Gửi HEAD với **cùng URL và các header chọn biểu diễn** (như `Accept`, `Accept-Language`, `Accept-Encoding` nếu dùng).
3. Xác nhận status và các metadata được hợp đồng API quy định là nhất quán; body HEAD bằng 0 byte.
4. Nếu HEAD có `Content-Length`, đối chiếu với độ dài nội dung **của GET tương ứng**, không so sánh với độ dài body HEAD.
5. Lặp lại cho 404, redirect và điều kiện cache nếu endpoint hỗ trợ.

Chú ý: Nếu GET trả nội dung nén hoặc thay đổi theo `Accept`, `Accept-Encoding`, ngôn ngữ, xác thực hay `Vary`, phải so sánh **cùng một biến thể**. Không lấy độ dài JSON chưa nén để kiểm tra `Content-Length` của biến thể nén.

## 4. 204 No Content: thao tác thành công, không có nội dung trả về

`204 No Content` thuộc nhóm 2xx: server đã thực hiện thành công request và **không cần gửi thêm nội dung phản hồi**. Ví dụ thực tế là cập nhật một trạng thái, đánh dấu đã đọc hoặc DELETE khi API chọn không trả representation.

~~~http
POST /documents/42/ack HTTP/1.1
Host: api.example.test
Content-Length: 0

HTTP/1.1 204 No Content
ETag: "doc-v4"
Cache-Control: no-store

~~~

Đây là một response 204 hợp lệ theo quy tắc body: dòng trắng chấm dứt thông điệp. `ETag` có thể cho client biết phiên bản mới sau thao tác. Không được tự suy rằng *mọi* endpoint DELETE/POST đều phải trả 204: API có thể quy định 200, 201 hoặc status khác.

Đối với **response 204**:

- Không có response content và không có trailer; thông điệp kết thúc ngay sau phần header.
- **Không được gửi `Content-Length`, kể cả `Content-Length: 0`.**
- Trong HTTP/1.1, không được gửi `Transfer-Encoding` cho response 204.
- Không trả JSON `{}`, `null`, chuỗi rỗng được serialize thành literal, HTML báo thành công hoặc byte xuống dòng như body.
- Các header có nghĩa như `ETag` hoặc `Cache-Control` vẫn có thể xuất hiện; chỉ thấy một header không có nghĩa là có body.

Nếu ứng dụng muốn trả đối tượng kết quả dạng JSON, status phù hợp thường là `200 OK` (hoặc status khác theo hợp đồng), cùng body và `Content-Type` phù hợp. Tránh cài đặt “204 + body” với hy vọng client tự bỏ qua: một số client có thể nuốt dữ liệu sai chuẩn, che giấu lỗi phía server.

## 5. 304 Not Modified: phản hồi cho điều kiện cache

### 5.1. Luồng xác thực cache bằng ETag

Giả sử client đã GET và lưu body cùng `ETag: "doc-v3"`. Khi cần kiểm tra lại phiên bản, nó gửi điều kiện `If-None-Match`:

~~~http
GET /documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "doc-v3"

HTTP/1.1 304 Not Modified
ETag: "doc-v3"
Cache-Control: private, max-age=60
Vary: Accept
Content-Length: 20

~~~

`304` có nghĩa: một yêu cầu **GET hoặc HEAD có điều kiện** sẽ được đáp ứng bằng `200 OK` nếu không vì điều kiện xác thực cache cho thấy representation chưa thay đổi. Server không gửi lại body; client/cache tiếp tục dùng biểu diễn cũ và cập nhật metadata cache phù hợp từ response 304.

Ở ví dụ trên, `Content-Length: 20` trên **304 của conditional GET** là hợp lệ **chỉ vì** body của 200 tương ứng sẽ dài 20 byte. Nó **không** báo rằng response 304 có 20 byte body. Server có thể bỏ `Content-Length` trên 304. Ngược lại, gửi `Content-Length: 0` trong khi biểu diễn 200 tương ứng dài 20 byte là sai.

Nếu nội dung đã đổi (ví dụ ETag hiện tại là `"doc-v4"`), request có `If-None-Match: "doc-v3"` thường phải nhận `200 OK` với biểu diễn mới và validator mới, thay vì 304.

### 5.2. `If-Modified-Since` và thứ tự ưu tiên

Khi resource có `Last-Modified`, client có thể gửi:

~~~http
GET /documents/42 HTTP/1.1
Host: api.example.test
If-Modified-Since: Sun, 29 Nov 2026 10:00:00 GMT
~~~

Nếu biểu diễn không được sửa kể từ mốc đó và điều kiện áp dụng, server có thể trả 304. Thời gian sửa đổi thường có độ phân giải đến giây; `ETag` thường là lựa chọn tốt hơn để nhận diện phiên bản chính xác.

Nếu request chứa **cả** `If-None-Match` và `If-Modified-Since`, `If-None-Match` được ưu tiên; không đánh giá chúng như hai điều kiện độc lập bắt buộc đều đúng. Với phương thức thay đổi dữ liệu (không phải GET/HEAD), một `If-None-Match` không thỏa có thể dẫn đến `412 Precondition Failed`, **không** phải mặc định 304.

### 5.3. Điều kiện để bài kiểm thử 304 có ý nghĩa

Chuẩn bị ít nhất một bản GET 200 đã lưu, cùng validator và cùng biến thể nội dung. Sau đó kiểm tra:

- **Chưa thay đổi:** conditional GET với ETag hiện tại → 304, không có body, ETag/metadata cache nhất quán.
- **Đã thay đổi:** cập nhật fixture sang phiên bản mới, gửi validator cũ → 200 và body phiên bản mới.
- **Khác biến thể:** thay `Accept` hoặc `Accept-Language` theo `Vary` → cache không được dùng nhầm body thuộc biến thể khác; validator phải được hiểu trong phạm vi biểu diễn phù hợp.
- **Không có bản cache:** 304 tự nó không cung cấp body để dựng resource; cần có bản đã lưu hoặc thực hiện lại GET không điều kiện.
- **Không gửi điều kiện:** GET thông thường không được dùng 304 để thay cho “thành công không có dữ liệu”.

Metadata trên 304 có thể phục vụ cập nhật cache, chẳng hạn `Cache-Control`, `Date`, `ETag`, `Expires`, `Vary`, `Content-Location`. Nếu một trong các header này sẽ được gửi trong 200 tương ứng thì các quy tắc HTTP còn yêu cầu server duy trì những header thích hợp trên 304. Không cần và không nên kiểm tra 304 như một “200 với body rỗng”.

## 6. Header và ranh giới thông điệp: các điểm dễ sai

| Phản hồi | `Content-Length` | Body / content | Kiểm thử quan trọng |
| --- | --- | --- | --- |
| GET → `200`, biểu diễn 0 byte | Có thể là `0` | Được phép có biểu diễn dài 0 byte | Status đúng; số byte thực nhận bằng 0 |
| HEAD → `200` | **Có thể có**, bằng độ dài nội dung GET tương ứng nếu được gửi | **Không có** | Không đọc tiếp một body chỉ vì header ghi độ dài dương |
| Bất kỳ method → `204` | **Cấm**, kể cả `0` | **Cấm**, kể cả trailer | Kết thúc response ngay sau header |
| Conditional GET → `304` | **Có thể có** nếu bằng độ dài nội dung của `200` tương ứng | **Cấm**, kể cả trailer | Validator đúng; không đọc body; giữ đúng cache |

Quy tắc 204 vẫn áp dụng nếu request là HEAD: **không** vì HEAD cho phép `Content-Length` mô tả GET mà thêm header bị cấm trên status 204.

Trong **HTTP/1.1**, response cho HEAD hoặc có status 204/304 kết thúc ngay sau dòng trống kết thúc header, *bất kể* có header độ dài được phép xuất hiện ở HEAD/304. Nếu server vô tình ghi thêm byte body, client có thể xem chúng là byte đầu của response kế tiếp trên cùng kết nối keep-alive, dẫn đến lỗi phân tích status line, nhầm response, treo kết nối hoặc đóng kết nối. `Transfer-Encoding` bị cấm trên response 204; không nên suy ra rằng cứ thấy `Transfer-Encoding` trên HEAD/304 thì response có body để đọc.

Trong **HTTP/2 và HTTP/3**, việc đóng gói dùng frame/stream thay cho dòng trống HTTP/1.1; ý nghĩa **không có response content** của HEAD, 204 và 304 vẫn giữ nguyên. `Transfer-Encoding` kiểu HTTP/1.1 không phải cách framing ở HTTP/2/3. Test cần đánh giá ngữ nghĩa response và kết thúc stream đúng cách, không áp một parser raw HTTP/1.1 lên traffic HTTP/2/3.

Một phép thử hữu ích là gửi ngay một GET hợp lệ sau HEAD/204/304 trên kết nối HTTP/1.1 được tái sử dụng và xác nhận response GET tiếp theo vẫn đọc được đầy đủ, đúng status, đúng body. Điều này có thể phát hiện byte thừa trên đường truyền mà assertion body của thư viện HTTP đã tự bỏ qua chưa chắc phát hiện được.

## 7. Thiết kế bộ ca kiểm thử

Giả sử một API thử nghiệm có:

- `GET /documents/42`: tài liệu ổn định, body JSON có nội dung và validator `ETag`.
- `HEAD /documents/42`: cùng tài liệu; hỗ trợ HEAD.
- `POST /documents/42/ack`: thao tác xác nhận, hợp đồng quy định thành công bằng `204`.
- `GET /documents/empty`: tài liệu có representation rỗng hợp lệ và hợp đồng trả `200`.

Các endpoint trên chỉ là fixture minh họa; khi kiểm thử dự án thật phải căn cứ hợp đồng API của dự án.

| ID | Request / điều kiện | Kết quả mong đợi | Lỗi mục tiêu |
| --- | --- | --- | --- |
| T01 | GET tài liệu có nội dung | 200, body đúng, validator nhất quán | Sai dữ liệu nền khiến so sánh HEAD/304 vô nghĩa |
| T02 | GET tài liệu có biểu diễn rỗng | 200, body 0 byte; `Content-Length: 0` nếu có | Nhầm 200 rỗng thành 204 |
| T03 | HEAD tài liệu có nội dung | 200, body 0 byte; metadata phù hợp GET | Trả body JSON cho HEAD |
| T04 | HEAD có `Content-Length` | Bằng độ dài biểu diễn GET tương ứng | Đặt `Content-Length: 0` theo body HEAD |
| T05 | HEAD tới URL thiếu / redirect | 404 hoặc 3xx theo fixture; body vẫn rỗng, `Location` hợp lệ nếu chuyển hướng | Ép HEAD luôn 200 hoặc có body lỗi |
| T06 | POST ack thành công | 204, không body, không trailer, không `Content-Length` | Trả `{}` / `null` hoặc `Content-Length: 0` |
| T07 | POST ack thành công và có ETag | 204 vẫn có thể có ETag hợp lệ | Nhầm “không body” với “không header” |
| T08 | GET với `If-None-Match` hiện tại | 304, body 0 byte, metadata cache phù hợp | Trả 200 không cần thiết hoặc 304 kèm body |
| T09 | GET với `If-None-Match` cũ | 200, body và ETag phiên bản mới | Trả 304 dù nội dung đã đổi |
| T10 | GET với `If-Modified-Since` hợp lệ | 304 khi không đổi; 200 khi đã đổi | So sánh mốc thời gian sai |
| T11 | GET với cả hai validator | Ưu tiên `If-None-Match` | Xác thực sai thứ tự điều kiện |
| T12 | HEAD có điều kiện | Có thể 304 nếu thỏa logic cache; body vẫn rỗng | Bỏ qua điều kiện chỉ vì method HEAD |
| T13 | GET khác biến thể do `Vary` | Không dùng nhầm cache/ETag của biến thể khác | Trả dữ liệu sai ngôn ngữ/media type |
| T14 | HEAD/204/304 rồi GET trên cùng kết nối HTTP/1.1 | GET tiếp theo vẫn parse đúng | Byte body thừa làm lệch ranh giới thông điệp |

Nên kiểm thử ở **hai lớp**: lớp client/API để kiểm tra status, header, body được expose; và lớp HTTP thực tế (server integration hoặc capture raw traffic) để bắt lỗi framing, header bị cấm và byte thừa. Một thư viện client có thể tự bỏ nội dung sai chuẩn trong 204/304, nên `body.length == 0` ở phía client là điều kiện cần nhưng chưa đủ cho chất lượng server.

## 8. Thực hành nhanh bằng curl

Giả sử server fixture đang chạy ở `http://localhost:8080`. Các lệnh dưới đây dùng cú pháp shell POSIX; nếu dùng PowerShell, thay cách khai báo `BASE` và chỗ nhận `/dev/null` theo môi trường.

~~~bash
BASE=http://localhost:8080

# 1. GET thông thường: xem header, đếm byte response body.
curl -sS -D - -o /dev/null \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42"

# 2. HEAD đúng cách: -I/--head (không dùng -X HEAD để mô phỏng).
curl -sS -I \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42"

# 3. GET có điều kiện: ETag phải lấy từ GET thực tế trước đó.
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "doc-v3"' \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42"

# 4. Gọi endpoint mà hợp đồng quy định trả 204.
curl -sS -D - -o /dev/null \
  -X POST \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42/ack"

# 5. Xem trao đổi header ở HTTP/1.1 để nghiên cứu framing.
curl --http1.1 -v -I "$BASE/documents/42"
~~~

Đọc kết quả theo thứ tự:

1. Dòng status có đúng tình huống không (200, 204 hay 304)?
2. `bytes=%{size_download}` có bằng 0 với HEAD/204/304 không? Đếm byte này phản ánh dữ liệu client nhận làm body, **chưa chứng minh** server không ghi byte thừa trên wire.
3. HEAD có metadata phù hợp GET không? Nếu có `Content-Length`, giá trị đó phải là kích thước biểu diễn GET, có thể lớn hơn 0.
4. 204 có gửi `Content-Length` hoặc `Transfer-Encoding` sai quy tắc không?
5. 304 có đi kèm validator và các cache header phù hợp không? Nếu có `Content-Length`, nó có bằng số byte sẽ được gửi bởi GET 200 cùng biến thể không?

Lưu ý: `curl -X HEAD` chỉ đổi chữ method của request; nó không thiết lập đầy đủ chế độ xử lý HEAD như `-I` và có thể gây hành vi khó hiểu nếu server gửi `Content-Length` dương. Để kiểm thử HEAD, dùng `-I`/`--head`.

## 9. Ví dụ integration test Java với HttpClient và JUnit 5

Đoạn sau kiểm thử một fixture HTTP có đúng ba endpoint mô tả ở phần 7. Chạy trên JDK 17+ với JUnit Jupiter 5. Dùng `BodyHandlers.ofByteArray()` để tránh việc so sánh chuỗi làm sai lệch kích thước byte. Các yêu cầu dùng cùng client, cùng URI và cùng biến thể.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BodylessHttpResponseTest {
    private final HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();
    private final URI document = URI.create("http://localhost:8080/documents/42");

    private HttpResponse<byte[]> send(HttpRequest request) throws Exception {
        return client.send(request, HttpResponse.BodyHandlers.ofByteArray());
    }

    @Test
    void headReportsMetadataButHasNoBody() throws Exception {
        var get = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json").GET().build());
        assertEquals(200, get.statusCode());
        assertTrue(get.body().length > 0);

        var head = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json")
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build());
        assertEquals(200, head.statusCode());
        assertEquals(0, head.body().length);
        assertEquals(get.headers().firstValue("Content-Type"),
                head.headers().firstValue("Content-Type"));
        head.headers().firstValue("Content-Length").ifPresent(length ->
                assertEquals(get.body().length, Long.parseLong(length)));
    }

    @Test
    void conditionalGetReturns304ForUnchangedRepresentation() throws Exception {
        var first = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json").GET().build());
        assertEquals(200, first.statusCode());
        String etag = first.headers().firstValue("ETag").orElseThrow();

        var again = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json")
                .header("If-None-Match", etag)
                .GET().build());
        assertEquals(304, again.statusCode());
        assertEquals(0, again.body().length);
        again.headers().firstValue("Content-Length").ifPresent(length ->
                assertEquals(first.body().length, Long.parseLong(length)));
    }

    @Test
    void noContentHasNeitherBodyNorContentLength() throws Exception {
        URI ack = URI.create("http://localhost:8080/documents/42/ack");
        var response = send(HttpRequest.newBuilder(ack)
                .POST(HttpRequest.BodyPublishers.noBody()).build());

        assertEquals(204, response.statusCode());
        assertEquals(0, response.body().length);
        assertTrue(response.headers().firstValue("Content-Length").isEmpty());
    }
}
~~~

Các assertion trên xác minh **hành vi quan sát từ Java client**. Để kiểm tra toàn bộ tính đúng chuẩn của server, bổ sung kiểm thử tầng giao thức cho trường hợp 204/304/HEAD có byte thừa, trailer hoặc framing sai; một client thường đã bỏ hoặc ẩn các byte không được phép trước khi trả `HttpResponse`.

Đối với fixture động, hãy cố định phiên bản dữ liệu trong suốt test hoặc tạo dữ liệu riêng cho từng test. Nếu một tiến trình khác sửa tài liệu giữa GET và HEAD/conditional GET, những kiểm tra so sánh ETag, độ dài và 304 có thể sai vì điều kiện đầu vào thay đổi, không phải vì HTTP implementation sai.

## 10. Những sai lầm thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân thường gặp | Cách sửa / xác minh |
| --- | --- | --- |
| HEAD có body rỗng nhưng `Content-Length: 20` và test báo lỗi | Test nhầm `Content-Length` với body thực nhận của HEAD | Đối chiếu 20 byte với GET cùng biến thể; body HEAD vẫn phải 0 byte |
| 204 có `Content-Length: 0` | Framework/middleware tự thêm header độ dài | Bỏ `Content-Length` khỏi response 204, kể cả giá trị 0 |
| 204 trả chuỗi `null` hoặc `{}` | Bộ serialize vẫn ghi body sau khi status đã là 204 | Không serialize content cho 204; nếu cần trả JSON thì dùng status phù hợp |
| Conditional GET trả 304 nhưng giao diện trống | Client dùng body của 304 thay cho bản trong cache | Dùng lại biểu diễn đã cache và áp dụng cập nhật metadata từ 304 |
| 304 kèm `Content-Length: 0` trong khi GET 200 có dữ liệu | Server đặt độ dài theo body 304, thay vì biểu diễn 200 tương ứng | Bỏ `Content-Length` hoặc đặt chính xác độ dài của GET tương ứng |
| Đổi `Accept-Language` nhưng vẫn nhận body cũ | Cache bỏ qua `Vary` / biến thể | Kiểm tra khóa cache, header `Vary` và validator theo từng representation |
| HEAD/204/304 đầu tiên ổn, request tiếp theo trên keep-alive lỗi | Có byte body thừa hoặc framing HTTP/1.1 sai | Kiểm tra raw traffic và parser; xác nhận ranh giới sau dòng trống |
| Chỉ có GET thông thường nhưng server trả 304 | Logic condition/cache sai hoặc proxy gửi request có điều kiện ngoài dự tính | Xem toàn bộ request header và trace từ proxy/cache |
| GET trả 200 body rỗng nhưng test đòi 204 | Dùng status làm dấu hiệu độ dài thay vì ngữ nghĩa thao tác | Giữ 200 nếu hợp đồng cho phép biểu diễn rỗng; dùng 204 khi không gửi nội dung sau thao tác |

Không kiểm tra byte thừa chỉ bằng cách ép thư viện deserialize JSON: HEAD/204/304 vốn không có body hợp lệ để deserialize. Lỗi parsing khi cố parse 304 không chứng minh server sai; có thể chính client đang xử lý nhầm response.

## 11. Checklist trước khi chấp nhận một implementation

- [ ] Mỗi endpoint có hợp đồng rõ: GET 200 (kể cả rỗng), HEAD, 204 sau thao tác hay 304 để tái xác thực cache.
- [ ] HEAD không gửi content, kể cả khi GET sẽ trả body hoặc status là lỗi/redirect; header và `Content-Length` (nếu có) mô tả đúng GET tương ứng.
- [ ] 204 không gửi content, trailer, `Content-Length` hoặc `Transfer-Encoding` của HTTP/1.1.
- [ ] 304 chỉ xuất hiện khi conditional GET/HEAD phù hợp; không gửi content/trailer; `Content-Length` (nếu có trong conditional GET) đúng bằng kích thước nội dung GET 200 tương ứng.
- [ ] `ETag`, `Last-Modified`, `If-None-Match`, `If-Modified-Since`, `Cache-Control` và `Vary` được kiểm thử với cả tài nguyên giữ nguyên lẫn đã cập nhật.
- [ ] Test GET/HEAD/304 đối chiếu cùng URL, cùng điều kiện xác thực và cùng biến thể nội dung.
- [ ] Kết nối HTTP/1.1 tiếp tục nhận được request–response kế tiếp mà không lệch framing sau HEAD/204/304.
- [ ] Có cả test tại lớp HTTP client và kiểm tra tầng giao thức cho header bị cấm hoặc byte thừa nếu hệ thống quản lý HTTP server/proxy trực tiếp.

## 12. Câu hỏi tự kiểm tra

1. HEAD trả `Content-Length: 4096` nhưng body dài 0 byte. Đây có phải lỗi không? **Không**, nếu GET tương ứng sẽ gửi 4096 byte và HEAD không gửi body.
2. Response `204` có `Content-Length: 0` có hợp lệ không? **Không**. Header này bị cấm trên 204.
3. Response `304` có `Content-Length: 4096` nhưng không có body có hợp lệ không? **Có thể**, nếu đây là response của conditional GET mà GET 200 tương ứng sẽ gửi đúng 4096 byte.
4. Khi nhận 304, client có nên thay cache bằng body rỗng vừa nhận không? **Không**. Client dùng bản đã cache nếu còn phù hợp và cập nhật metadata cần thiết.
5. GET trả 200, body rỗng và HEAD trả 200, body rỗng. Làm sao biết chúng khác nhau? **Xem method, status, header và ngữ nghĩa**: GET có biểu diễn dài 0 byte; HEAD bị cấm gửi response content dù biểu diễn GET dài bao nhiêu.

**Tài liệu chuẩn để đối chiếu:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (HEAD, `Content-Length`, 204, 304); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (cache và revalidation); [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html) (message framing và ranh giới body).
