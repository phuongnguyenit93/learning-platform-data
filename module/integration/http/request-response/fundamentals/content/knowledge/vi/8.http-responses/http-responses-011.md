# Đọc hết hoặc giải phóng nội dung phản hồi để hoàn tất vòng đời tài nguyên

Một HTTP request không thực sự “xong” đối với HTTP client chỉ vì đã nhận được **status code** và **response headers**. Nếu response có body đang được truyền theo luồng (*streaming*), client còn phải quyết định **đọc hết nội dung**, **chủ động bỏ qua nhưng tiêu thụ hết**, hay **dừng và giải phóng stream/response**. Nếu bỏ mặc nội dung dở dang, chương trình có thể giữ kết nối, chiếm chỗ trong connection pool, làm request tiếp theo bị chậm, hoặc vô tình đọc sai ranh giới thông điệp.

Ví dụ một ứng dụng Java gọi `GET /v1/reports/42`, chỉ xem `Content-Type` rồi trả về ngay mà **không đóng `InputStream` response**. Khi lặp lại việc này đủ nhiều lần, hệ thống có thể tích lũy các response chưa hoàn tất. Triệu chứng thường thấy là **request bị treo, hết kết nối khả dụng hoặc tăng tài nguyên**, dù phía server đã trả status `200 OK`.

Giải pháp không phải lúc nào cũng là “tải toàn bộ file vào RAM”. Nguyên tắc đúng hơn là:

> **Mỗi response có content phải có một chủ sở hữu chịu trách nhiệm tiêu thụ hoặc kết thúc luồng, và giải phóng tài nguyên ngay cả khi xử lý lỗi.**

Bài học này nằm trong chương **Phản hồi HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Chúng ta sẽ kết nối method, status code, header, body, phiên bản giao thức và vòng đời kết nối; thực hành đọc thông điệp, xử lý cache/redirect/content negotiation và phân biệt hoàn tất response với lỗi truyền tải.

## 1. “Nhận response” chưa chắc đã “đọc xong response”

Trong nhiều API HTTP, việc gọi hàm gửi request có thể đi qua các giai đoạn sau:

```mermaid
flowchart TD
    A["Tạo HTTP request"] --> B["Gửi request qua kết nối/stream"]
    B --> C["Nhận status và response headers"]
    C --> D{"Response có content?"}
    D -- "Không" --> E["Thông điệp hoàn tất theo HTTP semantics"]
    D -- "Có" --> F{"Ứng dụng còn cần body?"}
    F -- "Có" --> G["Đọc/stream đến hết message"]
    F -- "Không, nhỏ và được phép đọc" --> H["Tiêu thụ và bỏ nội dung"]
    F -- "Không, quá lớn/không cần đọc" --> I["Hủy/đóng stream theo HTTP client"]
    G --> J["Giải phóng reader/stream/response"]
    H --> J
    I --> J
    E --> K["Client có thể tiếp tục xử lý request khác"]
    J --> K
```

Cần phân biệt **ba mốc**:

1. **Nhận header:** client biết status và metadata, nhưng có thể **chưa nhận hết body**.
2. **Kết thúc HTTP response:** body đã đến ranh giới hợp lệ của thông điệp, hoặc stream đã bị chủ động hủy theo giao thức.
3. **Giải phóng tài nguyên ứng dụng:** reader, input stream, buffer, file output và các handle liên quan đã được đóng theo hợp đồng thư viện.

Đôi khi cả ba mốc nằm trong **một lệnh gọi** (thư viện đọc/đệm toàn bộ body). Đôi khi việc nhận headers hoàn tất trước, còn ứng dụng có **trách nhiệm quản lý body**.

### 1.1. “Tài nguyên” trong tiêu đề là những gì?

Ở đây, tài nguyên cần hoàn tất vòng đời **không chỉ là REST resource** tại URI. Đó còn là tài nguyên vận hành gắn với response:

| Tài nguyên | Vì sao bị ảnh hưởng nếu không xử lý body? |
|---|---|
| **Kết nối TCP/TLS** ở HTTP/1.1 | Có thể không sẵn sàng để tái sử dụng khi response trước chưa được tiêu thụ/đóng đúng cách |
| **Stream HTTP/2/HTTP/3** | Dữ liệu/flow-control của stream có thể còn chờ; cần đọc hoặc hủy stream theo giao thức |
| **Connection pool** | Một response chưa hoàn tất có thể giữ slot/capacity mà request sau cần |
| **Bộ đệm và vùng nhớ** | Tích lũy body không giới hạn có thể làm tăng RAM |
| **InputStream/Reader/Flow subscription** | Có thể còn nắm giữ tài nguyên hoặc việc đọc mạng |
| **File đích** khi tải xuống | Cần hoàn tất hoặc đóng file, xử lý file tải dở |
| **Log/trace của request** | Chỉ có status chưa chứng minh body được nhận đầy đủ hoặc parse thành công |

Đừng nhầm **đóng stream** với **xóa REST resource trên server**: việc gọi `close()` trên body không tự xóa đơn hàng, file hay tài nguyên ở URI.

## 2. Bốn hành động khác nhau: đọc, drain, cancel, close

Trong tài liệu thư viện, các từ này thường xuất hiện gần nhau nhưng **không tương đương**:

| Hành động | Mục đích | Tác động có thể có |
|---|---|---|
| **Read/consume** | Đọc byte body để xử lý, đến ranh giới response | Response hoàn tất; kết nối/stream có thể được giải phóng để sử dụng tiếp |
| **Drain/discard** | Đọc đến hết nhưng **không giữ nội dung** | Thường giúp HTTP/1.1 có cơ hội tái sử dụng kết nối, đổi lại tốn băng thông/thời gian đọc |
| **Cancel/abort** | Dừng nhận phần nội dung chưa cần | Có thể reset stream HTTP/2/3 hoặc làm đóng kết nối HTTP/1.1; **không đảm bảo giữ kết nối** |
| **Close/release** | Giải phóng handle của ứng dụng | Tùy HTTP library: có thể drain, cancel hoặc đóng socket/stream; phải đọc contract thư viện |

Ví dụ, nếu server trả file 2 GB mà ứng dụng chỉ cần đọc 200 byte đầu để xác minh magic bytes, **drain toàn bộ 2 GB** chỉ để cố tái sử dụng một kết nối thường là lãng phí. Nên **dừng và đóng/hủy stream** theo cơ chế thư viện, chấp nhận rằng kết nối có thể không được tái sử dụng.

Ngược lại, nếu server trả một body lỗi JSON nhỏ, việc tiêu thụ hết body và giải phóng response thường đơn giản và có ích hơn bỏ mặc vài trăm byte trong kết nối.

**Không có một thao tác “luôn tốt nhất” cho mọi trường hợp**. Quyết định phụ thuộc kích thước body, streaming hay không, băng thông, HTTP version và contract thư viện.

### 2.1. “Bỏ qua body” không đồng nghĩa “body biến mất”

Giả sử server trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Length: 20

{"code":"NOT_FOUND"}
```

Phần content có 20 byte ASCII. Nếu client đọc status `404` rồi **không đọc 20 byte và không đóng response**, những byte đó có thể vẫn thuộc thông điệp đang xử lý. Ứng dụng không được giả định thư viện tự giải phóng mọi thứ trong mọi chế độ streaming.

Nếu contract chỉ yêu cầu mã HTTP, client có thể chọn một **body handler loại bỏ nội dung** thay vì tự tạo `InputStream` rồi bỏ quên nó.

### 2.2. Response completion không đồng nghĩa application success

`GET /v1/orders/42` trả `404` với body lỗi **đọc hết hợp lệ**: vòng đời HTTP response hoàn tất, dù request không thành công theo status.

`GET /v1/data` trả `200` nhưng kết nối ngắt khi mới nhận nửa body: status HTTP là `200` nhưng content **chưa hoàn chỉnh**. Client phải xử lý lỗi đọc stream; không xem thao tác thành công về mặt dữ liệu chỉ dựa trên status.

Đây là hai trục độc lập:

| Trục | Câu hỏi |
|---|---|
| **HTTP outcome** | Status có ý nghĩa gì đối với request? |
| **Body/stream lifecycle** | Nội dung đã nhận đủ hay đã được hủy và tài nguyên được giải phóng chưa? |

## 3. HTTP biết body kết thúc lúc nào?

Một HTTP client đúng phải tuân theo **message framing**, không được đoán bằng cách “đọc tới khi thấy dấu `}` của JSON” hoặc “ngừng sau vài lần `read()` trả ít byte”.

### 3.1. HTTP/1.1 và Content-Length

Ví dụ:

```http
GET /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11

Hello world
```

`Hello world` có đúng **11 byte ASCII**, nên phản hồi hợp lệ nếu nhận đủ 11 byte content.

`Content-Length` **không** tính status line, header, dòng trống giữa headers và body. Nó là số byte content theo quy tắc HTTP, không phải số ký tự Unicode. Nếu kết nối ngắt sau 6 trong 11 byte, response bị **cắt thiếu**, không phải một body ngắn hợp lệ.

Với HTTP/1.1, khi response trước chưa được đọc hết, parser không thể tùy tiện lấy byte tiếp theo làm đầu response mới. Đây là lý do **tiêu thụ hoặc xử lý đóng kết nối đúng cách** có liên quan trực tiếp đến connection reuse.

### 3.2. HTTP/1.1 và Transfer-Encoding: chunked

Nếu không biết trước độ dài content, một sender HTTP/1.1 có thể dùng chunked framing:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 world
0

```

Đây là **cách trình bày dễ đọc** của chunked message; trên wire mỗi dòng framing và phần dữ liệu có CRLF đúng quy định. Hai chunk dữ liệu lần lượt có kích thước hệ thập lục phân `5` và `6`. Chunk cuối kích thước `0` đánh dấu kết thúc phần chunked content, có thể kèm **trailer fields** trước khi thông điệp hoàn tất.

Chỉ thấy chuỗi `Hello world` hoặc nhận một chunk ngắn **chưa đủ** để kết luận message đã hết. HTTP library cần xử lý chunk cuối, trailer và ranh giới thực tế.

Với HTTP/1.1, thông điệp không có `Content-Length` hoặc framing rõ ràng đôi khi được phân định bằng **đóng kết nối**, theo quy tắc của loại response. Trong trường hợp đó, không thể tái sử dụng chính kết nối đã đóng. Các quy tắc khác nhau còn phụ thuộc status, method và sự hiện diện của `Transfer-Encoding`.

### 3.3. HTTP/2 và HTTP/3: kết thúc theo stream

HTTP/2 và HTTP/3 không dùng `Transfer-Encoding: chunked` để xác định ranh giới response:

| Phiên bản | Cách biểu diễn status/headers | Cách biết body kết thúc |
|---|---|---|
| **HTTP/1.1** | Status line + các dòng header | Theo HTTP/1.1 message framing: độ dài, chunked, một số trường hợp đóng kết nối |
| **HTTP/2** | `:status` trong HEADERS frame | Stream kết thúc, thường qua cờ `END_STREAM`; có thể reset stream |
| **HTTP/3** | `:status` trong header block trên QUIC | Kết thúc stream QUIC theo framing HTTP/3; có thể hủy/reset stream |

Ở HTTP/2 và HTTP/3, nhiều request có thể dùng **các stream riêng trên cùng một kết nối**. Hủy một stream thường không yêu cầu đóng toàn bộ kết nối, nhưng không thể bỏ mặc dữ liệu/flow-control vô hạn. Cơ chế chính xác do HTTP library quản lý.

**Không áp dụng cách “đọc thêm N byte trên socket” của HTTP/1.1 cho HTTP/2/3**. Hãy tiêu thụ hoặc hủy đúng *response stream* thông qua API của thư viện.

### 3.4. Content-Encoding không thay thế message framing

`Content-Encoding: gzip` nói rằng byte representation đã được content-coded, **không** nói khi nào HTTP message kết thúc. Nếu response có cả:

```http
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 128
```

Thì `128` (khi hợp lệ) mô tả số byte **content đã áp dụng gzip**. Sau giải nén, JSON có thể dài hơn nhiều. Nhiều thư viện có thể tự giải nén trước khi đưa body cho ứng dụng, nên `body.length` ở tầng ứng dụng **không nhất thiết bằng `Content-Length` trên wire**.

HTTP client vẫn phải đọc đủ **content được truyền theo giao thức**, còn parser JSON phải nhìn thấy **nội dung sau khi giải content coding phù hợp**.

## 4. Các response không có body để đọc

Không phải response nào cũng có phần nội dung, và **không nên cố drain những byte vốn không tồn tại**.

| Trường hợp | Có response content không? | Điều client làm |
|---|---|---|
| Request dùng `HEAD` | **Không**, bất kể status | Đọc status/headers; không chờ body |
| `204 No Content` | **Không** | Hoàn tất response ngay sau headers |
| `205 Reset Content` | **Không được tạo content** | Xử lý tín hiệu reset tương ứng với API/UI contract |
| `304 Not Modified` | **Không** | Dùng lại representation đã cache nếu có bản phù hợp |
| `1xx` informational | Không có content của phản hồi cuối | Tiếp tục xử lý trao đổi cho đến final response thích hợp |
| `2xx` cho `CONNECT` thiết lập tunnel | Không có response content HTTP thông thường sau phần headers | Chuyển sang chế độ tunnel; không dùng body reader như GET |

**Ngoại lệ giao thức cần nhớ:** `101 Switching Protocols` chuyển sang protocol khác theo thỏa thuận; không phải một body HTTP để đọc đến EOF theo cách GET. Với các trường hợp tunnel/upgrade, vòng đời kết nối thuộc giao thức mới.

### 4.1. Content-Length trên HEAD và 304

```http
HEAD /files/manual.pdf HTTP/1.1
Host: files.example.test

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 8192

```

`8192` có thể mô tả **độ dài content của GET tương ứng**, **không** có nghĩa client phải đọc 8192 byte sau header của HEAD.

Tương tự, response `304` **không có body** dù nó có thể chứa `Content-Length`, nhưng chỉ khi giá trị trùng độ dài content của response `200` tương ứng.

Đối với response `204` và mọi `1xx`, server **không được gửi `Content-Length`**. Một client/parser phải xét **method và status trước**, không chỉ đọc giá trị Content-Length rồi chờ body bất chấp ngữ nghĩa.

### 4.2. Nhận 304 có cần đọc lại representation không?

Với conditional GET:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v5"

HTTP/1.1 304 Not Modified
ETag: "catalog-v5"
Cache-Control: max-age=120

```

`304` không chứa content mới để drain; client/cache có thể cập nhật metadata và sử dụng **representation đã lưu trước đó** theo quy tắc HTTP caching. Nếu không có bản cache phù hợp, bản thân 304 **không đủ dữ liệu** để dựng representation.

## 5. Vì sao không giải phóng response làm ảnh hưởng request tiếp theo?

Xét một ứng dụng dùng kết nối bền vững (*persistent connection*) ở HTTP/1.1:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as HTTP connection pool
    participant S as Server
    C->>P: Mượn kết nối
    P->>S: GET /v1/reports/42
    S-->>P: 200 + headers + body dài
    P-->>C: Trả status/headers và streaming body
    Note over C: Ứng dụng đọc vài byte rồi bỏ stream
    C->>P: Muốn gửi GET /v1/orders/1
    Note over P: Kết nối trước có thể chưa sẵn sàng
    Note over P: Pool chờ, mở kết nối khác hoặc báo lỗi
```

Nếu phần body response trước chưa được đọc đến ranh giới hoặc kết thúc theo cơ chế thư viện, HTTP/1.1 client **không thể an toàn tái dùng cùng byte stream** như thể response đã kết thúc.

Điều này có thể tạo:

- **Connection pool exhaustion:** nhiều response đang giữ kết nối/slot.
- **Latency tăng:** request sau phải chờ kết nối mới hoặc chờ body cũ được hoàn tất.
- **Socket/file descriptor tăng:** nếu có nhiều kết nối bị bỏ mặc hoặc mở thay thế.
- **Flow-control bị chặn:** đặc biệt với stream multiplexing khi ứng dụng không nhận/hủy dữ liệu đúng cách.
- **Lỗi nội dung không hoàn chỉnh:** ứng dụng coi status `200` là hoàn tất dù body chưa đọc đủ.

Tùy HTTP client, việc đóng stream chưa đọc hết **có thể** khiến client phải đóng kết nối HTTP/1.1 hoặc hủy stream thay vì tái sử dụng kết nối. Đây là **đánh đổi hợp lý** khi body quá lớn hoặc nguy hiểm để tải tiếp; việc giải phóng handle vẫn quan trọng hơn cố giữ một socket bằng mọi giá.

## 6. Lựa chọn chiến lược theo loại response

| Tình huống | Phương án thường hợp lý | Lý do |
|---|---|---|
| JSON thành công nhỏ, cần dữ liệu | Đọc hết và parse; đóng tài nguyên liên quan | Có dữ liệu hoàn chỉnh và giải phóng đúng |
| Body lỗi nhỏ, cần mã lỗi | Đọc có giới hạn, parse theo Content-Type; đóng | Hữu ích để hiển thị/chẩn đoán |
| Chỉ cần status, body nhỏ và đáng tin | Dùng handler **discarding** hoặc drain có giới hạn | Tiêu thụ mà không giữ trong RAM |
| File lớn cần lưu | Stream thẳng ra file; kiểm tra hoàn tất; đóng file/stream | Không phải buffer toàn bộ vào RAM |
| File lớn nhưng chỉ cần vài byte đầu | Đọc phần cần, sau đó **cancel/close** | Không tốn băng thông drain hàng GB |
| Streaming vô hạn: SSE/NDJSON liên tục | Đọc theo luồng, có điều kiện dừng; đóng/hủy khi kết thúc phiên | Không thể chờ EOF tự nhiên nếu stream kéo dài |
| `HEAD`/`204`/`304` | Không đọc body | Không có content theo ngữ nghĩa |
| Timeout/connection reset | Dọn dẹp, ghi nhận response thiếu; quyết định retry theo contract | Không giả vờ body đã đọc đủ |

### 6.1. Vì sao cần đặt giới hạn đọc?

Đọc toàn bộ response vào chuỗi hoặc byte array chỉ phù hợp nếu kích thước **đã được kiểm soát**. Một server lỗi hoặc nguồn không tin cậy có thể gửi:

- `Content-Length` rất lớn.
- Body streaming không có độ dài biết trước.
- JSON lớn hơn dự kiến.
- Nội dung gzip nhỏ trên wire nhưng **phình ra rất lớn** khi giải nén (*decompression bomb*).

Client nên có **timeout, kích thước tối đa sau giải mã, giới hạn JSON và khả năng hủy**. Không cấp phát bộ nhớ chỉ vì đọc thấy `Content-Length: 1000000000`.

### 6.2. Bỏ qua lỗi vẫn cần tiêu thụ hoặc đóng body

Một anti-pattern:

```text
response = send(request)
if response.status >= 400:
    return "Có lỗi"      # Bỏ mặc body/stream đang mở
return parse(response.body)
```

Nhánh lỗi thường bị chạy nhiều lần khi upstream có sự cố, nên một leak nhỏ ở đây có thể nhanh chóng dẫn tới pool exhaustion. Dù không cần nội dung lỗi, **chủ sở hữu response vẫn phải kết thúc vòng đời**.

## 7. Java 11+: BodyHandlers quyết định ai quản lý nội dung

Trong `java.net.http.HttpClient`, một `BodyHandler` chọn cách tiếp nhận body. Sự khác nhau giữa **handler đọc sẵn** và **handler cung cấp stream cho ứng dụng** rất đáng chú ý.

| BodyHandler | Cách hoạt động chính | Điều cần nhớ |
|---|---|---|
| `BodyHandlers.ofString()` | Thu nhận body và tạo chuỗi | Dễ dùng với text nhỏ; không có stream để app tự đọc tiếp, nhưng tốn RAM |
| `BodyHandlers.ofByteArray()` | Thu nhận body vào mảng byte | Hợp lý với payload nhỏ; cần kiểm soát kích thước |
| `BodyHandlers.discarding()` | Tiêu thụ và loại bỏ body, trả `Void` | Chọn khi **không cần content**; không cần cấp phát mảng body lớn |
| `BodyHandlers.ofFile(path)` | Ghi content vào file | Phù hợp tải xuống; quản lý file dở/đích theo contract |
| `BodyHandlers.ofInputStream()` | Cung cấp `InputStream` để app đọc dần | **Ứng dụng phải đọc hoặc đóng stream** |
| `BodyHandlers.ofLines()` | Cung cấp stream các dòng văn bản | Khi dùng cần đóng stream theo API, đặc biệt nếu không đọc hết |

Không có quy tắc rằng cứ `send()` trả về nghĩa là mọi handler đã tải toàn bộ body xong. Với `ofInputStream()`, response có thể được trả cho ứng dụng **khi stream body vẫn đang mở**; trách nhiệm của người gọi vì vậy khác với `ofByteArray()`.

### 7.1. Cách đơn giản khi không cần body: discarding()

Ví dụ chỉ cần biết status của một request:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class DiscardResponseBody {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/health"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(không có)"));

        // Không có mảng byte/chuỗi body để ứng dụng giữ lại.
        // Handler đã xử lý và loại bỏ phần content theo HTTP client.
    }
}
```

`BodyHandlers.discarding()` **vẫn nhận/tiêu thụ phần content** theo cơ chế HTTP client; nó không phải một “cú pháp đóng socket ngay lập tức”. Nếu endpoint vô tình trả file nhiều GB, chọn discarding có thể khiến ứng dụng **tải đủ dữ liệu để bỏ đi**, gây lãng phí. Với body rất lớn hoặc stream không kết thúc, cân nhắc hủy/đóng sớm thay vì chủ động drain.

### 7.2. Ví dụ streaming với InputStream và try-with-resources

Đây là cách đọc có giới hạn một response JSON nhỏ mà **luôn đóng stream**, kể cả khi parse/đọc gặp lỗi:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ReadAndCloseHttpBody {
    private static final long MAX_BODY_BYTES = 64 * 1024;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/42"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        int status = response.statusCode();
        System.out.println("HTTP status: " + status);

        try (InputStream body = response.body()) {
            if (status == 204 || status == 304) {
                // Không có response content theo ngữ nghĩa HTTP.
                return;
            }

            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!contentType.toLowerCase(java.util.Locale.ROOT)
                    .startsWith("application/json")) {
                // Không cố đọc JSON ngoài contract.
                // try-with-resources vẫn đóng body khi return.
                return;
            }

            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int n;
            while ((n = body.read(buffer)) != -1) {
                if ((long) out.size() + n > MAX_BODY_BYTES) {
                    throw new IOException("Response body vượt giới hạn");
                }
                out.write(buffer, 0, n);
            }

            byte[] completeBody = out.toByteArray();
            System.out.println("Đã đọc " + completeBody.length + " byte.");
            String jsonText = new String(completeBody, StandardCharsets.UTF_8);
            System.out.println("JSON text: " + jsonText);
            // Bước tiếp: parse JSON và xác thực schema theo API contract.
        }
    }
}
```

Điểm quan trọng:

1. `HttpResponse<InputStream>` chứa **stream do ứng dụng sở hữu**; phải xử lý trách nhiệm đóng.
2. `try (InputStream body = ...)` giúp gọi `close()` dù nhánh có `return` hay ném ngoại lệ.
3. Vòng `read()` lặp tới `-1` mới xác nhận đã đọc đến EOF của stream do thư viện cung cấp.
4. Nếu vượt giới hạn hoặc không đúng media type, code **đóng sớm**. Điều đó giải phóng handle, nhưng **không bảo đảm connection HTTP/1.1 được tái sử dụng**.
5. Ví dụ giả định body là JSON UTF-8 chưa có `Content-Encoding` cần giải thêm; trong production phải kiểm tra content coding, charset theo media type, giới hạn body **sau giải nén** và timeout.

**Lưu ý về trạng thái lỗi:** `400`/`404`/`500` vẫn có thể có body hữu ích. Mã trên đọc JSON nếu có đúng media type vì mục tiêu là minh họa vòng đời; ứng dụng thật cần tách **response thành công** và **lỗi dạng `application/problem+json`** bằng status và contract. Đóng stream vẫn bắt buộc cho cả hai.

### 7.3. Điều gì xảy ra nếu đọc nửa chừng rồi close?

Đối với `BodyHandlers.ofInputStream()`, gọi `close()` khi chưa đọc hết là cách **chấm dứt việc ứng dụng sử dụng stream**. HTTP client có thể cần hủy phần nhận tiếp theo, reset stream hoặc đóng kết nối tùy giao thức/triển khai. Không dựa vào một giả định cứng rằng close “tự drain hết” hoặc “chắc chắn trả socket vào pool”.

Khi thật sự muốn **giữ cơ hội tái sử dụng HTTP/1.1 connection**, việc **đọc hết body** theo framing có thể cần thiết. Nhưng nếu đọc thêm tốn quá nhiều tài nguyên, đóng/hủy sớm là lựa chọn phù hợp hơn. Ưu tiên **không leak** và **giới hạn tài nguyên**.

### 7.4. Streaming ra file và xử lý tải dở

`BodyHandlers.ofFile(path)` hữu ích khi tải tệp:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;

public class DownloadReport {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/files/report.csv"))
                .timeout(Duration.ofSeconds(30))
                .GET()
                .build();

        Path tempFile = Path.of("report-download.tmp");
        HttpResponse<Path> response = client.send(
                request, HttpResponse.BodyHandlers.ofFile(tempFile));

        if (response.statusCode() == 200) {
            System.out.println("Tải hoàn tất vào: " + response.body());
            // Sau khi kiểm tra content/định dạng, đổi tên file theo policy.
        } else {
            System.out.println("HTTP " + response.statusCode()
                    + "; file tạm có thể chứa body lỗi, cần xử lý/loại bỏ.");
        }
    }
}
```

Đây là **ví dụ minh họa**, không phải quy trình tải file production. Handler ghi body vào file **ngay cả khi status là lỗi**, nếu không có logic chọn handler theo status. Vì vậy cần sử dụng **file tạm**, phân biệt response `200`/`206`/lỗi, kiểm tra dung lượng/checksum nếu contract cung cấp, rồi mới đưa file vào vị trí chính thức; dọn file tạm khi thất bại. Không tự tạo folder ngoài phạm vi yêu cầu của hệ thống.

### 7.5. Khi dùng async và Flow API

Với `sendAsync()` hoặc `BodyHandlers.ofPublisher()`, ứng dụng cần hiểu ai sở hữu subscription, giới hạn demand/backpressure và cách cancel khi không còn cần dữ liệu. Nếu callback lỗi trước khi xử lý xong body, logic cleanup vẫn phải chạy.

Tương tự, `BodyHandlers.ofLines()` có thể cung cấp `Stream<String>`; người gọi cần **đóng stream** nếu không duyệt hết. Không chỉ dựa vào garbage collector để giải phóng kết nối đúng thời điểm.

## 8. JavaScript fetch: đọc body hoặc cancel stream

Trong trình duyệt và môi trường JavaScript hiện đại, `fetch()` trả một `Response`. Response có thể cung cấp `body` dạng `ReadableStream`; các hàm `json()`, `text()`, `arrayBuffer()` đọc body để tạo kết quả.

Ví dụ đơn giản:

```javascript
async function loadOrder(id) {
  const response = await fetch("/v1/orders/" + encodeURIComponent(id), {
    headers: { Accept: "application/json, application/problem+json" }
  });

  if (response.status === 204) {
    return null;
  }
  if (!response.ok) {
    // Minh họa với lỗi nhỏ; production nên giới hạn kích thước.
    const errorText = await response.text();
    throw new Error("HTTP " + response.status + ": " + errorText);
  }

  return await response.json();
}
```

Trong ví dụ này, `response.text()` và `response.json()` tiêu thụ body để tạo kết quả. Cần hiểu rằng chúng có thể dùng **bộ nhớ tỷ lệ với kích thước body**, không phù hợp với dữ liệu rất lớn hoặc stream vô hạn.

### 8.1. Khi chỉ cần đoạn đầu của dữ liệu

Để đọc tới giới hạn rồi chủ động hủy phần còn lại:

```javascript
async function readSmallResponse(url, maxBytes = 64 * 1024) {
  const response = await fetch(url);
  if (response.status === 204 || response.status === 304) {
    return { status: response.status, text: "" };
  }

  if (!response.body) {
    return { status: response.status, text: "" };
  }

  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break; // Đã đọc đến ranh giới do fetch cung cấp.

      total += value.byteLength;
      if (total > maxBytes) {
        // Dừng nhận phần còn lại, không drain vô hạn.
        await reader.cancel("Body exceeds limit");
        throw new Error("Response body quá lớn");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }

  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  return { status: response.status, text };
}
```

Ý nghĩa:

- Nếu đọc hết đến `done: true`, body được tiêu thụ qua stream.
- Nếu vượt giới hạn, `reader.cancel()` yêu cầu **ngừng nhận** phần còn lại theo cơ chế stream; điều này **không bảo đảm** tái sử dụng kết nối cụ thể.
- `finally` giải phóng lock của reader; bản thân `releaseLock()` **không thay thế** việc cancel/drain một stream bị bỏ giữa chừng.
- Ví dụ giả định text UTF-8; với JSON cần parse/xác thực schema, với binary không dùng `TextDecoder` tùy ý.

Khi request bị hủy do người dùng rời trang hoặc hết timeout, có thể dùng `AbortController` để abort fetch. Điều đó không giống “đã nhận đầy đủ response”; phải xử lý trạng thái aborted riêng, đặc biệt nếu request có tác dụng phụ.

### 8.2. Một HTTP 404 không làm fetch tự reject

`fetch()` thường resolve thành `Response` ngay cả khi status là `404` hoặc `500`. Ứng dụng phải kiểm tra `response.status` hoặc `response.ok` rồi **xử lý hoặc kết thúc body** ở nhánh lỗi.

Ngược lại, `fetch()` có thể reject vì lỗi mạng/chính sách trước khi có một HTTP response có thể đọc. Đừng tự gán mọi exception là `500 Internal Server Error`.

## 9. Error response, retry và redirect: những nhánh dễ quên cleanup

### 9.1. Response lỗi vẫn có body

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Connection: close

{"type":"about:blank","title":"Too Many Requests","status":429}
```

Client có thể chỉ cần `Retry-After: 30` mà không cần body. Nhưng nếu đang dùng stream, **vẫn phải tiêu thụ hoặc đóng** nội dung theo contract thư viện. `429` không có nghĩa body biến mất.

Nếu API trả Problem Details, nên đọc có giới hạn và parse theo `Content-Type`, không mặc định mọi gateway/proxy đều trả JSON.

### 9.2. 3xx redirect là một response riêng

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Server A
    participant B as Server B
    C->>A: GET /old
    A-->>C: 302 + Location: /new + optional body
    Note over C: Hoàn tất/hủy body của response 302 theo client
    C->>B: GET /new
    B-->>C: 200 + body
    Note over C: Đọc/hủy body của response 200
```

Nếu HTTP client **tự follow redirect**, thư viện thường quản lý response trung gian theo khả năng của nó. Nếu ứng dụng **tắt auto redirect và tự follow**, nó phải chịu trách nhiệm cho **mỗi response** trong chuỗi; đừng chỉ đóng body của response cuối cùng.

Quy tắc method vẫn quan trọng: `303` hướng tới GET/HEAD theo ngữ nghĩa phù hợp, `307`/`308` không thay method khi follow, và `301`/`302` có hành vi tương thích lịch sử với POST. Không tự phát lại dữ liệu nhạy cảm tới origin lạ.

### 9.3. Cache và việc tiêu thụ body

HTTP cache có thể lưu một representation sau khi **nhận đủ content** theo các điều kiện cache. Một body bị cắt ngang không được xem là một representation hoàn chỉnh chỉ vì đã có `200 OK`. HTTP caching có quy tắc về việc lưu và sử dụng **incomplete responses**, nhưng không được vô điều kiện phục vụ chúng như một response đầy đủ.

Với `304 Not Modified`, cache có thể sử dụng body đã lưu vì phản hồi 304 **không mang body mới**. Khi client làm conditional GET trực tiếp, nó cũng phải có bản representation phù hợp mới sử dụng được 304.

Nếu server trả `Vary: Accept-Encoding` hoặc nhiều loại biểu diễn theo `Accept`, body được đọc/giải mã phải tương ứng với biến thể đã chọn; không được kiểm tra JSON dựa trên lời hứa của request `Accept` mà bỏ qua `Content-Type` thực nhận.

## 10. Tải tệp lớn, Range và streaming dài hạn

### 10.1. Tải từng phần 206 Partial Content

Client yêu cầu một phần file:

```http
GET /files/archive.bin HTTP/1.1
Host: files.example.test
Range: bytes=0-3

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

Response hiện tại có **4 byte content**; representation đầy đủ dài **100 byte**. Đọc đủ 4 byte là **hoàn tất response 206 này**, không có nghĩa đã tải hết tài nguyên 100 byte.

Khi dùng nhiều request Range, **mỗi response** đều phải được đọc/hủy và giải phóng riêng. Không nối các mảnh tùy ý nếu chưa xác minh `Content-Range`, validator và tính nhất quán của file gốc.

### 10.2. Stream vô hạn: SSE hoặc NDJSON dài hạn

Với Server-Sent Events (`text/event-stream`) hoặc luồng NDJSON cập nhật liên tục, ứng dụng **không dự kiến đọc đến EOF ngay**. Vòng đời hợp lệ là:

1. Thiết lập stream và đọc từng sự kiện/record.
2. Áp dụng backpressure/giới hạn bộ đệm và timeout phù hợp.
3. Khi người dùng dừng theo dõi hoặc hết thời gian, **hủy/đóng stream**.
4. Dọn reader, subscription và tài nguyên UI/ứng dụng liên quan.

Không chọn `BodyHandlers.discarding()` cho một stream vô hạn rồi đợi nó kết thúc nếu mục tiêu là “kiểm tra status nhanh”. Việc drain một stream không kết thúc có thể khiến lời gọi chờ rất lâu.

### 10.3. Không tự dùng Content-Length làm số byte cần parse JSON

Nếu content được nén hoặc thư viện tự giải nén, độ dài ứng dụng nhìn thấy có thể khác Content-Length. Nếu HTTP/2/3 không có Content-Length, thư viện vẫn biết kết thúc stream. Parser JSON nên xử lý body **đã được HTTP client hoàn tất và giải content coding thích hợp**; không dùng con số header để cắt chuỗi JSON một cách tùy tiện.

## 11. Server và proxy cũng phải xử lý vòng đời đúng

Tuy bài tập trung vào HTTP client, máy chủ và các trung gian cũng có trách nhiệm với stream:

- **Server:** nếu không đọc toàn bộ request body vì phát hiện lỗi sớm, phải kết thúc/đóng/xử lý luồng request theo HTTP server framework để không làm hỏng kết nối tiếp theo.
- **Reverse proxy:** khi downstream client ngắt kết nối, proxy nên xử lý việc ngừng chuyển tiếp hoặc cancel upstream theo policy, tránh tiếp tục buffer vô hạn.
- **Gateway:** nếu upstream quá chậm hoặc trả body không hợp lệ, nó có thể kết thúc upstream stream và sinh `502`/`504`; phải áp dụng đúng framing/status.
- **Cache:** chỉ dùng lại dữ liệu theo quy tắc cache; phân biệt representation hoàn chỉnh và chưa hoàn chỉnh.
- **Streaming API:** cần xác định điều kiện kết thúc, heartbeat/backpressure và chính sách client hủy.

Ví dụ lỗi triển khai proxy: origin gửi `Content-Length: 1000` nhưng upstream connection bị reset sau 200 byte. Nếu proxy vẫn trả `200` và giả vờ body hoàn chỉnh cho client, đó là một lỗi nghiêm trọng về tính toàn vẹn response. Tầng trung gian phải xử lý tình trạng chưa hoàn chỉnh theo giao thức và khả năng đã gửi headers cho client.

## 12. Quan sát bằng curl mà không giữ body trong terminal

Các URL sau chỉ minh họa lệnh với hostname giả định `example.test`. Thay bằng endpoint thử nghiệm bạn kiểm soát.

```bash
# Xem headers và body (phù hợp body nhỏ, có thể in nhiều dữ liệu).
curl --http1.1 -i https://api.example.test/v1/orders/42

# Đọc và bỏ body, chỉ in HTTP status; trên Unix dùng /dev/null.
curl --http1.1 -sS \
  -o /dev/null \
  -w 'status=%{http_code}\n' \
  https://api.example.test/v1/orders/42

# Lưu headers riêng, body ra file đích tạm, phù hợp kiểm tra tải hoàn tất.
curl --http1.1 -sS \
  -D response-headers.txt \
  -o report.tmp \
  --max-time 30 \
  https://api.example.test/files/report.csv

# Gửi HEAD thật sự: không có response body.
curl --http1.1 -I https://api.example.test/files/report.csv

# Yêu cầu chỉ một range 4 byte.
curl --http1.1 -i \
  -H 'Range: bytes=0-3' \
  https://api.example.test/files/archive.bin
```

**Lưu ý về môi trường:** trên Windows khi gọi `curl.exe`, có thể dùng `-o NUL` thay cho `-o /dev/null` của Unix; các lệnh `curl` trong ví dụ dùng cú pháp shell Unix. Không ghi file ngoài vị trí được phép của môi trường thật.

Phân biệt:

- `-o /dev/null` vẫn khiến curl **nhận content rồi loại bỏ**; nó không tương đương với gửi HEAD.
- `-I` gửi **method HEAD**, nên không yêu cầu file body của GET.
- `-D` lưu response headers; `-o` lưu body. Nếu status là `404`/`500`, file đích có thể là **body lỗi**, không phải CSV mong muốn.
- `--max-time` giới hạn thời gian tổng của lệnh curl; hết thời gian có nghĩa hoạt động chưa hoàn tất, không phải HTTP `504` do server gửi.
- Nếu redirect được follow bằng `-L`, có thể có nhiều request và response; phải xem chuỗi status, không chỉ nhìn final response.

## 13. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `ofInputStream()`, đọc một phần rồi bỏ đối tượng response | Leak handle/giữ pool slot/stream | Luôn `try-with-resources`, đọc hoặc đóng |
| Nghĩ `send()` luôn tải hết body trước khi trả | Với streaming handler, body còn mở | Đọc contract BodyHandler và sở hữu lifecycle |
| Trả về ngay khi status `>=400` mà không xử lý body | Nhánh lỗi giữ stream/connection | Đọc có giới hạn, discard hoặc close |
| Draining file 2 GB chỉ để giữ một socket | Lãng phí băng thông và thời gian | Cancel/close sớm, chấp nhận mất khả năng reuse |
| Cho rằng `close()` luôn drain và reuse HTTP/1.1 connection | Hành vi phụ thuộc thư viện/protocol | Chỉ dựa trên guarantee của HTTP client |
| Đợi body trên `HEAD`/`204`/`304` | Chờ byte không tồn tại hoặc parse JSON rỗng | Xét method/status trước khi đọc |
| Dừng đọc chunked khi thấy dữ liệu ứng dụng đã đủ | Chưa tới chunk cuối/trailers | Để HTTP library xử lý framing |
| Xem `200` là body đã nhận đủ | Connection có thể reset giữa chừng | Kiểm tra EOF/completion và lỗi I/O |
| Đọc toàn bộ body không giới hạn RAM | OOM hoặc bị lợi dụng bằng response quá lớn | Stream, giới hạn kích thước và hủy |
| Cancel stream rồi ghi log “download completed” | Chỉ đọc một phần, không phải hoàn tất | Phân biệt completion vs cancellation |
| Chỉ đóng response cuối trong redirect chain tự quản lý | Response 3xx trung gian bị bỏ mặc | Kết thúc body mỗi hop theo contract |
| Dùng `Content-Length` sau giải nén để cắt JSON | Độ dài có thể thuộc byte content đã nén | Phân biệt framing/content coding/app bytes |

## 14. Bài tập tình huống

**A — Đọc nửa chừng rồi bỏ stream**

```text
Java HttpClient + BodyHandlers.ofInputStream()
GET /large-report
Nhận status 200 và đọc 1024 byte đầu.
Code return ngay, không đóng InputStream.
```

Hỏi: request có được xem là đã quản lý tài nguyên đúng chưa? Tác động tới pool có thể là gì?

**B — Chỉ cần status của một response nhỏ**

```text
Java HttpClient gửi GET /health
Ứng dụng không cần body, nhưng server có thể gửi một vài byte.
```

Hỏi: body handler nào phù hợp, và nó có ngừng nhận ngay hay tiêu thụ content?

**C — Content-Length khác số byte thực nhận**

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 11

Hello
```

Kết nối bị ngắt sau 5 byte content. Hỏi: đây có phải response hoàn chỉnh không?

**D — Response HEAD có Content-Length**

```http
HEAD /files/manual.pdf HTTP/1.1
Host: files.example.test

HTTP/1.1 200 OK
Content-Length: 8192

```

Hỏi: client cần đọc thêm 8192 byte body không?

**E — File tải xong hay tải từng phần?**

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

Hỏi: nếu nhận đủ 4 byte, response hoàn tất chưa? Toàn bộ file đã hoàn tất chưa?

**F — Streaming vô hạn**

```text
Client mở GET /v1/events với Content-Type: text/event-stream.
Đọc sự kiện liên tục, người dùng nhấn “Stop”.
```

Hỏi: nên chờ EOF vô hạn, bỏ mặc reader, hay hủy/đóng stream?

**G — Lỗi 504 sau POST**

```text
Client POST /v1/payments.
Gateway trả 504 Gateway Timeout.
Client đã đọc/đóng hoàn chỉnh body lỗi do gateway tạo.
```

Hỏi: xử lý body đúng đã chứng minh payment không xảy ra chưa?

**Đáp án:**

1. **A:** Chưa. Body stream vẫn do ứng dụng sở hữu nhưng bị bỏ mặc; có thể giữ kết nối/stream hoặc tài nguyên pool. Cần đọc hết hoặc đóng/hủy trong `finally`/try-with-resources.
2. **B:** Có thể dùng `BodyHandlers.discarding()` để tiêu thụ content mà không lưu; nó **không phải** mệnh lệnh cắt kết nối ngay lập tức.
3. **C:** Không. Chỉ nhận 5/11 byte rồi kết nối ngắt là response **incomplete**, dù đã nhận status `200`.
4. **D:** Không. HEAD **không có content**; `8192` chỉ có thể mô tả độ dài GET tương ứng.
5. **E:** Response `206` hoàn chỉnh nếu nhận đủ 4 byte đúng framing; representation đầy đủ dài 100 byte nên file **chưa tải đủ**.
6. **F:** Chủ động hủy/đóng stream và dọn tài nguyên khi người dùng dừng. Không chờ stream vô hạn tự kết thúc hoặc bỏ mặc reader.
7. **G:** Không. Hoàn tất vòng đời **response lỗi của gateway** và hoàn tất **thao tác ghi ở origin** là hai việc khác nhau. Cần tra cứu trạng thái/idempotency theo API contract.

## 15. Checklist triển khai: mỗi response phải có một điểm kết thúc rõ ràng

1. **Biết BodyHandler/HTTP library đang dùng:** buffering, file, stream hay publisher; ai chịu trách nhiệm giải phóng?
2. **Đọc method và status trước khi parse:** HEAD/204/304 và một số response đặc biệt không có content.
3. **Khi cần body:** đọc tới ranh giới hoàn chỉnh; giải mã Content-Encoding và kiểm tra Content-Type/schema thích hợp.
4. **Khi không cần body:** discard/drain nếu nhỏ và hữu ích, hoặc cancel/close nếu quá lớn/không thể chờ.
5. **Luôn cleanup ở mọi nhánh:** thành công, `4xx`/`5xx`, timeout, parse exception, cancel của người dùng.
6. **Đừng đồng nhất close với reuse:** kết nối HTTP/1.1 có thể bị đóng; HTTP/2/3 có thể reset stream; điều phụ thuộc giao thức và client.
7. **Giới hạn tài nguyên:** body bytes, decompressed bytes, thời gian, memory, file size, số stream/request đồng thời.
8. **Phân biệt status HTTP với hoàn tất body:** `200` cùng body thiếu là thất bại truyền tải; `404` đọc đủ vẫn là response hoàn chỉnh.
9. **Đọc đúng từng hop:** redirect, proxy/gateway và cache có thể tạo response khác nhau; xử lý body của mỗi response mình sở hữu.
10. **Xử lý bất đồng bộ/stream dài hạn:** backpressure và cơ chế cancel rõ ràng; không dựa vào garbage collector.
11. **Kiểm tra retry và tác dụng phụ:** hủy/timeout/`504` không chứng minh server chưa thực hiện POST; cần idempotency khi phù hợp.
12. **Giám sát end-to-end:** log status, byte nhận, lý do cancel/timeout, pool usage và latency; không ghi body/token nhạy cảm không cần thiết.

**Nguyên tắc cốt lõi:** nhận được **status và headers** mới chỉ là một giai đoạn của HTTP response. Với response có content, hãy **đọc hết theo framing**, **tiêu thụ và bỏ**, hoặc **hủy/đóng có kiểm soát** — tùy nhu cầu và kích thước. **Giải phóng stream/response ở mọi nhánh xử lý** để tránh giữ tài nguyên, nhưng đừng lầm tưởng đóng sớm luôn giữ được kết nối. Tách bạch **response hoàn chỉnh**, **kết quả HTTP**, và **kết quả nghiệp vụ** sẽ giúp HTTP client hoạt động ổn định qua cả HTTP/1.1, HTTP/2 và HTTP/3.
