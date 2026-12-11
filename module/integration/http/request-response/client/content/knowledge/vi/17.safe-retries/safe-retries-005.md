# Body có thể phát lại và giới hạn của InputStream hoặc dữ liệu một lần

## 1. Bối cảnh: một request có thể phải gửi body nhiều lần

Giả sử một dịch vụ bán hàng gửi HTTP POST kèm JSON để tạo đơn hàng. Client bắt đầu gửi request nhưng TCP connection bị reset trước khi nhận response. Từ phía client, không rõ server đã nhận bao nhiêu byte và liệu server đã tạo đơn hàng hay chưa.

Nếu tự động thử lại, có ít nhất hai câu hỏi **độc lập**:

1. **Có thể tạo lại body cho lần gửi tiếp theo không?** Byte array, file cố định và nguồn có khả năng mở stream mới khác với `InputStream` đã đọc hoặc dữ liệu sự kiện chỉ xuất hiện một lần.
2. **Có được phép thực hiện lại thao tác HTTP không?** Body có thể phát lại hoàn hảo nhưng POST tạo đơn hàng vẫn có thể gây đơn hàng trùng khi server đã xử lý lần đầu.

Hai điều kiện này thường bị gộp làm một, dẫn đến bug khó tái hiện: lần retry gửi body rỗng, chữ ký không còn hợp lệ, multipart mất file, hoặc nghiệp vụ thanh toán chạy hai lần.

Bài này nằm trong chương **Thử lại an toàn**, thuộc module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng đến thiết kế HTTP client đáng tin cậy, từ URI, header, HTTP method và response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử những tình huống mạng bất thường. Trọng tâm ở đây là **khả năng phát lại request body (request-body replayability)**, đặc biệt với `InputStream` và nguồn dữ liệu chỉ đọc được một lần.

**Sau bài học, bạn sẽ có thể:**

- Phân biệt một request **có body phát lại được**, một thao tác **idempotent**, và một lỗi **đáng thử lại**.
- Phát hiện nguồn one-shot: `InputStream`, generator, stream từ message broker, upload của người dùng, reactive hot publisher và body có side effect.
- Thiết kế body provider có thể mở lại nguồn bằng snapshot file, mảng byte bất biến trong phạm vi operation, hoặc `Supplier<InputStream>`.
- Hiểu ảnh hưởng của redirect 307/308, xác thực 401/407, proxy và retry ở tầng HTTP transport.
- Áp dụng tương ứng cho JDK HttpClient, Apache HttpClient 5, OkHttp, Spring RestClient/WebClient và Spring Cloud OpenFeign.
- Xây chính sách retry có deadline, backoff, idempotency key, response cleanup và test xác minh byte body giữa các attempt.

Ví dụ sử dụng Java 17, Spring Framework 6.x, Reactor 3.x, Apache HttpClient 5 và các API OkHttp/Feign phổ biến. **Phải kiểm tra đúng phiên bản** khi cấu hình tính năng retry tự động, handler upload hoặc transport streaming: một lớp Spring có thể đổi backend HTTP mà không đổi chữ ký method.

## 2. Ba điều kiện phải thỏa trước khi retry

Chỉ nên phát lại một request khi vượt qua cả ba cổng:

| Cổng kiểm tra | Câu hỏi | Ví dụ PASS | Ví dụ FAIL |
|---|---|---|---|
| **Lỗi có khả năng phục hồi** | Trạng thái/lỗi có thể biến mất khi gửi lại không? | 503 tạm thời, 429 theo hợp đồng, kết nối bị reset | 400 payload sai schema, 403 thiếu quyền |
| **Body có thể tạo lại** | Mỗi attempt có nhận body hợp lệ với nội dung ổn định không? | Snapshot byte[], file không đổi có thể mở lại | Cùng `InputStream` đã tiêu thụ, hot Flux |
| **Hành vi có thể lặp an toàn** | Hai lần thực thi có gây side effect không mong muốn không? | GET đọc tài nguyên; PUT có idempotent semantics và contract tương thích | POST tạo giao dịch không có deduplication |

Thêm **cổng thứ tư về ngân sách thời gian**: remaining deadline còn đủ để chờ backoff, acquire connection, gửi body và đọc response hay không?

```mermaid
flowchart TD
    A["Attempt đầu thất bại"] --> B{"Lỗi đủ điều kiện retry?"}
    B -->|Không| F["Trả lỗi nguyên nhân / xử lý nghiệp vụ"]
    B -->|Có| C{"Body có thể phát lại đúng?"}
    C -->|Không| G["Không retry; khôi phục nguồn hoặc dừng"]
    C -->|Có| D{"Thao tác an toàn khi gửi lại?"}
    D -->|Không| H["Tra cứu trạng thái/idempotency trước khi retry"]
    D -->|Có| E{"Còn budget và permit?"}
    E -->|Không| I["Dừng theo deadline / retry budget"]
    E -->|Có| J["Backoff + jitter; tạo attempt mới"]
    J --> K["Gửi lại đúng body và key"]
```

**Khả năng phát lại là điều kiện cần nhưng không đủ.** Không áp `retryWhen(...)`, `@Retryable` hoặc Feign Retryer vào mọi phương thức ghi chỉ vì payload hiện là JSON DTO.

## 3. Một TCP lỗi có thể để server ở trạng thái nào?

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant N as Network
    participant S as Server
    C->>N: POST /orders + request headers
    N->>S: Headers tới server
    C->>N: Body phần đầu
    N->>S: Body một phần
    Note over C,S: Connection reset trước response
    C-xN: IOException / timeout
    Note over S: Có thể chưa xử lý, đã từ chối, hoặc đã commit
    C->>S: Retry? Cần body replay và idempotency
    S-->>C: Response theo key/contract
```

Các khả năng sau có thể dẫn tới cùng một exception ở client:

- Request **chưa từng rời máy**: DNS failure, pool acquire failure, connect refused.
- Server mới nhận một phần body và chưa thể xử lý.
- Server đã nhận đầy đủ body, thực hiện transaction và commit, nhưng response headers bị mất.
- Server đã trả status/headers nhưng client bị reset khi đọc response body.
- Proxy đã gửi request đến upstream rồi ngắt kết nối với client.

Không thể quyết định “chưa có side effect” chỉ dựa vào `SocketTimeoutException`. Một retry an toàn cho thao tác ghi cần hợp đồng nghiệp vụ: idempotency key, transaction ID cố định, unique constraint, API tra cứu trạng thái hoặc cơ chế đối soát.

### 3.1. Transport có thể tự phát lại request trước code retry của bạn

Một số HTTP client có cơ chế retry các lỗi network nhất định, chuyển hướng hoặc xác thực thử thách. Tùy library và cấu hình, một request có thể được gửi lại ngay bên trong `client.execute()` trước khi `RetryTemplate`/`retryWhen` phía ngoài được kích hoạt.

Vì thế phải kiểm tra **số HTTP attempts thực tế ở upstream**, không chỉ đếm số lần gọi method trong adapter. Nếu vận hành có hai tầng retry, tổng attempts có thể nhân lên và vượt ngân sách.

## 4. “Repeatable” thực sự có nghĩa gì?

Một body **repeatable** khi nguồn/producer có thể cung cấp dữ liệu hợp lệ **cho mỗi lần thực thi yêu cầu** mà không cần dựa vào trạng thái đã bị tiêu thụ. Một số backend có API kiểm tra riêng như Apache `HttpEntity.isRepeatable()` hoặc OkHttp `RequestBody.isOneShot()`.

Cần phân biệt ba mức:

1. **Có thể tạo lại byte sequence:** mỗi lần mở nguồn đọc từ đầu, gửi đúng số byte. Cần cho content digest/chữ ký dựa trên bytes.
2. **Có thể tái tạo nội dung cùng ngữ nghĩa:** JSON hoặc multipart có thể thay đổi thứ tự property/boundary nhưng vẫn biểu đạt cùng một yêu cầu; điều này chưa đủ nếu server kiểm tra digest của payload.
3. **Có thể thực thi lại hành động:** thao tác tạo/cập nhật vẫn bảo toàn kết quả nghiệp vụ khi lặp; đây là yêu cầu idempotency, độc lập với hai mức trên.

**Ví dụ:** `FileEntity` có thể được thư viện phân loại là repeatable vì mở lại file; nếu tiến trình khác thay nội dung file giữa hai attempts, payload không còn giống nhau. Vì vậy cờ `isRepeatable()` không tự bảo đảm dữ liệu **bất biến**.

### 4.1. Body có trạng thái

```java
InputStream source = Files.newInputStream(path);

// Lần đầu đọc một phần; vị trí bên trong source đã thay đổi.
byte[] firstChunk = source.readNBytes(8192);

// Lần sau lấy lại cùng source: không quay về đầu file.
byte[] nextChunk = source.readNBytes(8192);
```

Một `InputStream` thông thường là con trỏ tới chuỗi byte với trạng thái đọc. Sau khi đạt EOF hoặc đóng, không thể giả định đọc lại từ đầu.

`mark(int)`/`reset()` cũng **không phải** giải pháp replay tổng quát: nhiều stream không hỗ trợ mark, read limit có thể bị vượt, kết nối mạng không quay ngược thời gian và stream có thể đã bị đóng bởi thư viện HTTP.

### 4.2. “Đọc lại object” cũng có thể thay đổi payload

```java
record UploadCommand(String id, Instant createdAt) {}

// Nếu mỗi attempt tạo Instant.now(), request không còn giống nhau.
UploadCommand attempt1 = new UploadCommand("x-7", Instant.now());
UploadCommand attempt2 = new UploadCommand("x-7", Instant.now());
```

Không tạo timestamp, nonce, sequence, idempotency key hoặc chữ ký HMAC mới tùy tiện sau mỗi retry nếu contract yêu cầu một operation logic duy nhất. Mỗi attempt được phép có trace/span ID riêng nhưng **operation ID** và dữ liệu nghiệp vụ phải ổn định theo policy.

## 5. Bảng phân loại các nguồn request body

| Nguồn | Replayability thường gặp | Rủi ro chính | Giải pháp |
|---|---|---|---|
| `String` cố định | Thường repeatable | Charset khác giữa attempts | Encode cùng UTF-8/media type |
| `byte[]` | Thường repeatable | Array bị sửa/memory lớn | Snapshot/copy ở đầu operation |
| Immutable DTO JSON | Có thể tái serialize | Jackson config, thời gian ngẫu nhiên, field thay đổi | Chốt DTO/config trước retry, test bytes |
| `ByteArrayInputStream` mới từ byte[] | Repeatable nếu tạo **mới mỗi attempt** | Dùng chung một stream đã đọc | Supplier tạo instance mới |
| `ByteArrayInputStream` **cùng instance** | One-shot về vị trí đọc thực tế | Lần sau bắt đầu ở EOF | Không share; tạo mới |
| `Path` tới file không đổi | Thường có thể mở lại | File bị ghi/đổi/xóa | Snapshot file + checksum/size |
| `FileInputStream` đang mở | One-shot | Position, close, concurrent reads | Mở stream mới cho mỗi attempt |
| `InputStreamResource` quanh stream mở | Thường single-use | Không reopen an toàn | `FileSystemResource` hoặc nguồn mới nếu phù hợp |
| HTTP multipart gồm file tĩnh | Có thể repeatable | Part streaming, boundary, token, file mutation | Snapshot mọi part, test transport |
| Multipart có camera/live stream | One-shot | Không thể quay lại dữ liệu đã phát | Không retry hoặc spool trước |
| Reactive `Flux.just(...)` dữ liệu ổn định | Cold/re-subscribable trong trường hợp đơn giản | Dữ liệu mutable; tạo bytes sau mỗi lần | Xác nhận mỗi subscription tái phát |
| Reactive hot `Flux`/unicast sink | Có thể one-shot | Đã emit/mất dữ liệu trước subscriber mới | Snapshot hoặc nguồn có thể replay |
| Kafka consumer / queue message stream | Thường single-consume | Offset/ack, ordering, side effects | Durable snapshot, operation ID |
| Generator ngẫu nhiên hoặc time-based | Có thể phát lại nhưng không giống dữ liệu | Tạo payload khác khi retry | Đóng băng seed/output ở mức operation |

Đây là **đánh giá nguồn dữ liệu**, không phải cam kết mọi HTTP library diễn giải giống nhau. Một DTO repeatable về lý thuyết vẫn có thể gặp lỗi nếu encoder ghi trực tiếp từ InputStream một lần hoặc đã nhận multipart part kiểu one-shot.

## 6. InputStream: giới hạn của dữ liệu chỉ đọc một lần

### 6.1. Dùng lại cùng InputStream có thể tạo body rỗng

Mẫu cần tránh:

```java
InputStream stream = Files.newInputStream(uploadPath);

for (int attempt = 1; attempt <= 3; attempt++) {
    // Mã giả: nếu hàm này consume/close stream ở lần 1,
    // lần 2 không thể giả định stream còn ở vị trí ban đầu.
    sendBody(stream);
}
```

`sendBody` là hàm minh họa, **không** phải API Spring/JDK. Nó cho thấy lỗi kiến trúc: vòng retry chỉ lặp lại lời gọi nhưng **không tái tạo nguồn body**.

Hậu quả phụ thuộc backend:

- Lần sau gửi rỗng và server nhận Content-Length/byte count sai.
- Stream đã đóng, ghi body ném `IOException`.
- Một nửa payload được gửi khiến server trả 400, 408 hoặc reset.
- Thư viện phát hiện non-repeatable và từ chối retry ngay.
- Lỗi xảy ra trước khi handler nhận được status, làm chẩn đoán khó khăn.

### 6.2. Khi nào có thể mở stream mới?

Một `Path` trỏ đến file không đổi có thể dùng làm **factory cho nhiều InputStream**:

```java
Path snapshotFile = Path.of("/data/outbox/order-42.json");

Supplier<InputStream> openFresh = () -> {
    try {
        return Files.newInputStream(snapshotFile);
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
};
```

Mỗi lần gọi `openFresh.get()` phải tạo một luồng mới. Người tạo hoặc HTTP client phải chịu trách nhiệm đóng luồng đúng API. **Không** trả cùng một `FileInputStream` đã mở từ bên ngoài supplier.

Supplier chỉ bảo đảm có thể mở lại, không bảo đảm **nội dung file không thay đổi**. Nếu file đang được sửa, cần snapshot độc lập, quyền truy cập phù hợp, kiểm tra size/checksum và quản lý vòng đời cho tới khi các attempts kết thúc.

### 6.3. Nếu nguồn là socket, stdin hoặc stream trực tiếp từ người dùng?

Với `System.in`, live camera, upload body đang được browser stream, websocket feed hoặc một response body nhận từ upstream khác, có thể **không thể lấy lại bytes từ đầu**.

Lựa chọn:

- **Dừng retry** đối với những lỗi xảy ra sau khi bắt đầu gửi body.
- **Buffer trong RAM** nếu payload nhỏ và có giới hạn kích thước.
- **Spool ra file tạm trên disk** rồi chỉ gửi HTTP request khi snapshot hoàn tất.
- **Thiết kế protocol resumable** có offset/chunk ID/checksum hoặc API upload session.
- **Gửi tham chiếu object đã lưu** thay vì truyền trực tiếp stream nhiều lần.

Không gọi một nguồn “repeatable” chỉ vì Java class của nó có method `read()`.

### 6.4. Buffering là một quyết định tài nguyên và bảo mật

Buffering toàn body có thể tạo replayability nhưng gây:

- Heap pressure/GC pause và OutOfMemoryError khi hàng trăm upload đồng thời.
- Disk exhaustion nếu spool file không có quota, TTL và cleanup.
- Ghi dữ liệu nhạy cảm ra ổ đĩa không mã hóa; cần quyền file, encryption/retention phù hợp.
- Tăng latency vì phải đọc hết body trước khi bắt đầu HTTP request.
- Không thể đáp ứng stream liên tục vô hạn như SSE/telemetry live.

Đặt rõ `maxBodyBytes`, `maxSpoolBytes`, tổng concurrency và deadline. Dọn snapshot khi operation hoàn tất, lỗi, hủy hoặc timeout. Không giữ file tạm vô hạn chỉ vì server chưa trả response.

## 7. Thiết kế BodySource có khả năng mở lại

Một pattern hữu ích là tách **mô tả nguồn dữ liệu** khỏi **con trỏ đọc của một attempt**:

```java
public interface ReplayableBodySource {
    InputStream openStream() throws IOException;
    long size() throws IOException;
}
```

Triển khai dựa trên snapshot byte[]:

```java
public final class ByteArrayBodySource implements ReplayableBodySource {
    private final byte[] bytes;

    public ByteArrayBodySource(byte[] input) {
        this.bytes = Arrays.copyOf(input, input.length);
    }

    @Override
    public InputStream openStream() {
        return new ByteArrayInputStream(bytes);
    }

    @Override
    public long size() {
        return bytes.length;
    }
}
```

Lớp này tạo **InputStream mới** trên cùng một mảng byte private, không cho caller sửa. Bản thân việc trả `ByteArrayInputStream` không có nghĩa thư viện HTTP sẽ tự đóng đúng cách; cần nối nó vào API phát body phù hợp.

Một triển khai cho file:

```java
public record FileSnapshotBodySource(Path snapshot)
        implements ReplayableBodySource {

    @Override
    public InputStream openStream() throws IOException {
        return Files.newInputStream(snapshot);
    }

    @Override
    public long size() throws IOException {
        return Files.size(snapshot);
    }
}
```

Đây mới là **cơ chế mở lại nguồn**. Production cần bảo đảm file snapshot không bị thay đổi; có thể lưu SHA-256 và size ở đầu operation rồi kiểm tra, hoặc dùng object storage có version ID/generation bất biến.

### 7.1. Bất biến cần được giữ giữa attempts

Với một logical operation:

```text
Operation ID = op-42
Idempotency-Key = op-42
HTTP method = POST
URI = /orders
Content-Type = application/json
Logical body = snapshot #sha256:...
Attempt 1 = same operation + same body
Attempt 2 = same operation + same body
```

Các giá trị như `traceparent`/`X-Request-Attempt` có thể đổi theo attempt nếu contract cho phép, nhưng operation identifier, dữ liệu nghiệp vụ, chữ ký và hash phải được quản lý nhất quán.

Nếu HMAC signature phụ thuộc timestamp/nonce theo attempt, có thể cần ký lại **chính xác bytes của attempt đó**. Không vừa đổi payload bytes vừa gửi lại checksum/chữ ký cũ. Tách rõ *request body snapshot* và *per-attempt authentication metadata*.

## 8. Content-Length, chunked transfer và multipart có ảnh hưởng gì?

### 8.1. Content-Length không có nghĩa repeatable

Biết `Content-Length: 1024` chỉ nói dự kiến gửi 1024 octets. Một `InputStream` đã tiêu thụ vẫn không thể phát lại dù length biết từ trước.

Khi retry, nếu stream chỉ còn 400 bytes mà header vẫn 1024, HTTP client có thể phát lỗi framing hoặc server chờ thêm bytes. Đừng tự giữ Content-Length cũ khi đã thay đổi body source.

### 8.2. Chunked cũng không làm stream quay lại được

`Transfer-Encoding: chunked` cho phép phát body khi chưa biết tổng kích thước theo cách framing HTTP/1.1. Nó **không cung cấp replay**. HTTP/2 không dùng chunked transfer coding; DATA frames/stream flow control khác với nguồn byte của application.

### 8.3. Multipart phức tạp hơn một file

Một multipart POST có thể chứa:

- Metadata JSON part.
- File part.
- Tên file, media type và các part headers.
- Boundary do encoder sinh.
- Một phần streaming một lần.

Nếu chỉ file part có khả năng mở lại còn metadata generator đã thay đổi, toàn request không còn ổn định. Với signed payload, boundary khác nhau giữa attempts cũng có thể khiến body digest khác dù ý nghĩa các parts không đổi. Khi cần **byte-for-byte replay**, phải snapshot **toàn multipart representation** hoặc có quy trình ký lại đúng body phát ra.

Không tự đặt Content-Type `multipart/form-data` kèm boundary cố định không khớp body encoder. Hãy để encoder quản lý boundary và kiểm thử thực tế.

### 8.4. Nén, mã hóa và chữ ký

Nếu request body bị nén (`Content-Encoding: gzip`), encrypted hoặc signed, cần xác định replay ở **trước** hay **sau** bước transformation. Một gzip encoder có timestamp header, IV ngẫu nhiên hoặc output không deterministic có thể tạo byte khác dù JSON nguồn giống nhau.

Hãy chọn rõ hợp đồng:

- Server chấp nhận nội dung tương đương sau giải nén/giải mã.
- Hay server yêu cầu chính xác bytes + digest + signature giống attempt trước?

Thử lại an toàn phải đáp ứng hợp đồng thực, không chỉ so sánh DTO fields.

## 9. Vì sao redirect và challenge authentication đòi replay?

Không chỉ retry do 503; client còn có thể cần gửi body lần nữa trong cùng một logical request:

| Tình huống | Lý do body cần phát lại | Cảnh báo |
|---|---|---|
| `307 Temporary Redirect` | Gửi lại cùng method và body tại URI mới | Chỉ follow host được phép; kiểm tra Authorization |
| `308 Permanent Redirect` | Tương tự 307 nhưng permanent | Không chuyển credential sang origin lạ |
| `301/302` | Một số client có thể đổi POST thành GET theo policy | Không suy ra body luôn replay; test method cuối |
| `401 Unauthorized` + challenge | Auth mechanism có thể yêu cầu thực thi lại request | Client có thể đã gửi body ở attempt đầu |
| `407 Proxy Authentication Required` | Proxy có thể yêu cầu xác thực lại | Không lộ token/upstream auth cho proxy |
| Retry kết nối stale | Transport thử lại sau socket bị đóng | Side effect phía server có thể không chắc chắn |
| `Expect: 100-continue` | Server có thể từ chối sớm trước body | Không bảo đảm body chưa bao giờ được gửi |

**Không** follow redirect tự động với Authorization, cookie, token hoặc payload nhạy cảm tới URI nằm ngoài allowlist. Logic idempotency và replayability vẫn phải được đánh giá dù việc gửi lại do thư viện tự xử lý.

### 9.1. Expect: 100-continue không giải quyết replay

Với `Expect: 100-continue`, client có thể chờ phản hồi `100 Continue` trước khi stream body lớn. Server có cơ hội trả 401, 413 hoặc từ chối sớm. Nhưng:

- Server/proxy không nhất thiết hỗ trợ như mong đợi.
- Client có timeout chờ 100 và có thể tiếp tục gửi body theo policy.
- Sau khi body bắt đầu gửi, lỗi network vẫn có thể xảy ra.

Đây là kỹ thuật giảm gửi dữ liệu vô ích, **không thay thế** replayable body hoặc idempotency key.

## 10. JDK HttpClient: BodyPublisher và Supplier<InputStream>

`java.net.http.HttpRequest.BodyPublishers` cung cấp các factory với khả năng lặp khác nhau.

### 10.1. Body nhỏ: ofString, ofByteArray

```java
byte[] bodySnapshot =
    "{\"orderId\":\"o-42\",\"quantity\":2}"
        .getBytes(StandardCharsets.UTF_8);

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://orders.example/api/orders"))
    .timeout(Duration.ofSeconds(4))
    .header("Content-Type", "application/json")
    .header("Idempotency-Key", operationId)
    .POST(HttpRequest.BodyPublishers.ofByteArray(bodySnapshot))
    .build();
```

`BodyPublishers.ofString(...)` và `ofByteArray(...)` có thể cung cấp lại nội dung nếu HTTP transport yêu cầu re-subscribe. Tuy nhiên, caller không nên sửa mảng `bodySnapshot` sau khi tạo publisher. Khi muốn bảo đảm ổn định, tạo private copy dùng riêng cho operation.

**Đừng** đọc toàn bộ upload hàng GB vào byte[] chỉ để có replay. Dùng file/supplier khi payload lớn và ổn định.

### 10.2. Body lớn: ofFile(Path)

```java
Path snapshot = Path.of("/data/outbox/order-42.bin");

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://upload.example/api/imports"))
    .header("Content-Type", "application/octet-stream")
    .header("Idempotency-Key", operationId)
    .POST(HttpRequest.BodyPublishers.ofFile(snapshot))
    .build();
```

`ofFile` đọc dữ liệu file khi request body được phát; file phải tồn tại, có quyền đọc và giữ nội dung phù hợp suốt retry. Nếu file bị thay đổi giữa attempts, việc “mở lại được” không đồng nghĩa “payload không đổi”.

Trường hợp nhạy cảm cần tạo snapshot có ownership rõ trước khi xây request, lưu checksum và khóa vòng đời file cho đến khi operation hoàn tất.

### 10.3. ofInputStream(Supplier): mỗi lần gọi phải mở stream mới

`BodyPublishers.ofInputStream(...)` nhận `Supplier<? extends InputStream>` **chính để hỗ trợ gửi lại request khi cần**, vì JDK không tự buffer toàn bộ stream.

```java
Path snapshot = Path.of("/data/outbox/order-42.bin");

Supplier<InputStream> freshStream = () -> {
    try {
        return Files.newInputStream(snapshot);
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
};

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://upload.example/api/imports"))
    .header("Content-Type", "application/octet-stream")
    .header("Idempotency-Key", operationId)
    .POST(HttpRequest.BodyPublishers.ofInputStream(freshStream))
    .build();
```

JDK Javadoc nêu supplier **có thể được gọi nhiều lần** nếu request cần được gửi lại. Nếu supplier trả `null` ở một lần gọi tiếp theo, request có thể thất bại; đây không phải chiến lược fallback an toàn.

**SAI:**

```java
InputStream same = Files.newInputStream(snapshot);

// Cùng stream được trả mọi lần, không đảm bảo replay:
Supplier<InputStream> broken = () -> same;
```

Một supplier hợp lệ phải tạo **input stream mới** mỗi lần; cả stream hiện tại lẫn file snapshot phải được đóng/dọn đúng ownership. Producer có thể bị hủy giữa lúc đang đọc, nên cần test cancellation và không dùng supplier có state dùng chung thiếu đồng bộ.

### 10.4. fromPublisher chỉ repeatable nếu Publisher có thể subscribe lại

JDK `BodyPublishers.fromPublisher(Flow.Publisher<? extends ByteBuffer>)` không tự chứng minh `publisher` hỗ trợ repeat subscriptions. Nếu publisher đọc từ network queue chỉ phát một lần hoặc giữ vị trí giữa các subscriptions, request không thể tự động replay.

Không được suy: “đã dùng Flow.Publisher thì mặc định repeatable”. Kiểm tra cả nguồn và behavior khi subscription thứ hai bắt đầu.

### 10.5. Chú ý auto redirect và HTTP request timeout

`HttpClient` có policy redirect được cấu hình trên builder; không có nghĩa mọi request sẽ follow redirect. `HttpRequest.timeout(...)` giới hạn thời gian theo semantics JDK, không thay bảo đảm về việc server không có side effect.

Ngay cả khi BodyPublisher mở lại được, **không** tự bật retry POST khi server có thể đã ghi dữ liệu. Kết hợp operation ID và API deduplication.

## 11. Apache HttpClient 5: HttpEntity.isRepeatable()

Apache HC5 cung cấp biểu thức trực tiếp để kiểm tra khả năng phát lại của entity: `HttpEntity.isRepeatable()`.

| Entity phổ biến | `isRepeatable()` thường trả | Ghi chú |
|---|---|---|
| `StringEntity` | `true` | Text có nội dung lưu bên trong |
| `ByteArrayEntity` | `true` | Dữ liệu byte nằm trong memory |
| `FileEntity` | `true` | Mở lại file; nội dung có thể bị thay đổi nếu file không snapshot |
| `InputStreamEntity` | **`false`** | Giữ một stream có vị trí đọc, không tự quay lại |
| `BufferedHttpEntity` | Phụ thuộc wrapper; có thể buffer nguồn non-repeatable | Cân nhắc memory limit và behavior thực tế |

Javadoc Apache xác nhận `InputStreamEntity.isRepeatable()` trả `false` và `FileEntity.isRepeatable()` trả `true`. Đây là tín hiệu hữu ích để backend nhận ra request không an toàn để tự phát lại ở mức transport. Dù vậy, không phải mọi retry policy tự động truy vấn cờ này theo cách giống nhau.

### 11.1. Cách tạo file entity có thể phát lại

```java
Path snapshot = Path.of("/data/outbox/order-42.bin");

HttpPost request = new HttpPost(
    "https://upload.example/api/imports"
);
request.setHeader(
    HttpHeaders.CONTENT_TYPE, "application/octet-stream"
);
request.setHeader("Idempotency-Key", operationId);
request.setEntity(
    new FileEntity(
        snapshot.toFile(),
        ContentType.APPLICATION_OCTET_STREAM
    )
);
```

`FileEntity` có thể tạo lại nội dung từ file. Để thử lại ở tầng application, tốt hơn xây **HttpPost mới cho từng attempt**, cùng snapshot file và operation key. Apache docs cảnh báo classic request/entity objects không nên chia sẻ đồng thời giữa nhiều thread và không tự do tái thực thi nếu state đã thay đổi.

### 11.2. InputStreamEntity non-repeatable

```java
InputStream oneShot = Files.newInputStream(snapshot);

HttpPost request = new HttpPost(
    "https://upload.example/api/imports"
);
request.setEntity(
    new InputStreamEntity(
        oneShot, ContentType.APPLICATION_OCTET_STREAM
    )
);

// Entity giữ stream one-shot:
boolean repeatable = request.getEntity().isRepeatable();
// repeatable == false
```

Đoạn minh họa này **không thực thi HTTP request**; nếu code thực thi, cần quản lý đóng stream và response theo API. Đừng bắt exception rồi tái sử dụng cùng entity trong vòng for.

### 11.3. Response handler và tài nguyên

```java
int status = apacheClient.execute(
    request,
    response -> {
        int code = response.getCode();
        // Đọc hoặc tiêu thụ response body theo hợp đồng.
        EntityUtils.consume(response.getEntity());
        return code;
    }
);
```

Ví dụ giả định `apacheClient` là `CloseableHttpClient` dùng chung. Response handler giúp giải phóng tài nguyên theo API của Apache. Đối với body lỗi cần parse, phải đọc có giới hạn và xử lý status, không bỏ qua tất cả error bodies rồi trả thành công giả.

**Không** coi `isRepeatable()==true` là quyết định retry cuối cùng: POST có thể tạo trùng dữ liệu và retry phải có deadline/backoff/idempotency.

## 12. OkHttp: RequestBody.isOneShot() và duplex

Trong OkHttp, body request có thể được hiện thực bằng một `RequestBody` tùy chỉnh. Method `isOneShot()` cung cấp tín hiệu body có thể chỉ được gửi một lần. Trong một số cấu hình, OkHttp có thể thử lại khi route lỗi, proxy authentication hoặc redirect; với body one-shot, tự phát lại có thể không khả thi.

### 12.1. Một body một lần từ InputStream

Ví dụ OkHttp 4.x với Java:

```java
InputStream source = Files.newInputStream(snapshot);

RequestBody oneShot = new RequestBody() {
    @Override
    public MediaType contentType() {
        return MediaType.get("application/octet-stream");
    }

    @Override
    public boolean isOneShot() {
        return true;
    }

    @Override
    public void writeTo(BufferedSink sink) throws IOException {
        try (InputStream in = source) {
            byte[] buffer = new byte[16 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                sink.write(buffer, 0, n);
            }
        }
    }
};
```

Code này trình bày rõ **one-shot contract**; cần bảo đảm stream được đóng cả khi request không được gửi hoặc bị hủy trước khi `writeTo` chạy. Một triển khai production nên có lifecycle owner riêng, không chỉ dựa vào `writeTo` để dọn stream.

**Không** gọi lại `writeTo` trên cùng body rồi kỳ vọng `source` đã tự quay về đầu. Không được bỏ `isOneShot()==true` để “ép thư viện retry”; thay vào đó, xây body bằng dữ liệu có thể phát lại thật hoặc từ chối retry.

### 12.2. Body file và bytes

OkHttp cung cấp các factory tạo `RequestBody` từ bytes, text hoặc file. Khi nguồn ổn định, chúng phù hợp hơn việc chia sẻ `InputStream` đã mở. Tuy nhiên, nếu file được cập nhật trong lúc gửi lại, nội dung vẫn có thể khác.

`RequestBody.isDuplex()` là hợp đồng khác: duplex cho phép request và response tương tác đồng thời trên protocol phù hợp (chẳng hạn HTTP/2). Không xem duplex streaming là payload phát lại được chỉ nhờ một cờ. Kiểm tra phiên bản OkHttp và thiết kế one-shot/duplex cùng nhau.

### 12.3. ResponseBody cũng cần close

```java
Call call = okHttpClient.newCall(request);

try (Response response = call.execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "HTTP " + response.code()
        );
    }
    // Consume response body trước khi thoát scope,
    // hoặc close() để không giữ connection bị lease.
}
```

Nếu retry ở application level, **mỗi attempt phải tạo một `Call` mới** vì `Call` chỉ được thực hiện một lần. Có thể dùng cùng immutable `Request` chứa body thật sự replayable theo policy, nhưng không dùng một `Call` lần hai. Hãy đóng response trước backoff/attempt tiếp theo, tránh pool starvation.

## 13. Spring RestClient và RestTemplate: Resource cũng có vòng đời

Spring dùng `HttpMessageConverter` và `ClientHttpRequestFactory` để ghi request body. Với JSON DTO, converter có thể serialize lại object nếu nó vẫn ổn định. Với upload từ `Resource`, khác biệt nguồn rất quan trọng:

| Resource/input | Đặc điểm | Cẩn trọng khi retry |
|---|---|---|
| `ByteArrayResource` | Dữ liệu ở memory; `getInputStream()` có thể tạo stream mới | Kích thước, memory, tính bất biến của byte[] |
| `FileSystemResource` | Mở file từ filesystem | File phải tồn tại và không đổi, đóng nguồn đúng |
| `InputStreamResource` | Bọc `InputStream` đang mở; thường single-use | Không giả định mở lại được |
| DTO thông thường | Encode bằng converter | Field/mappers và operation context phải ổn định |
| Streaming body callback | Tự viết vào output stream | Nếu callback đọc stream đã dùng thì không replay |

### 13.1. RestClient với body từ snapshot byte[]

```java
byte[] bodySnapshot = Files.readAllBytes(snapshotFile);

ResponseEntity<Void> result = restClient.post()
    .uri("/api/uploads")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .header("Idempotency-Key", operationId)
    .body(bodySnapshot)
    .retrieve()
    .toBodilessEntity();
```

Ví dụ minh họa body nhỏ, nằm trong giới hạn RAM. Với file lớn, `Files.readAllBytes` có thể làm cạn heap; dùng `FileSystemResource` và transport phù hợp khi contract yêu cầu streaming. Không tự retry phương thức POST nếu chưa có idempotency agreement.

### 13.2. InputStreamResource là cạm bẫy khi request được gửi lần hai

```java
InputStream input = Files.newInputStream(snapshotFile);
InputStreamResource resource = new InputStreamResource(input);

// Không dùng lại resource này cho nhiều lần gửi:
// source là stream đã mở với vị trí đọc có trạng thái.
```

Một số converter có hành vi đặc biệt với `InputStreamResource` vì `contentLength()` có thể tiêu thụ stream. Spring cung cấp `FileSystemResource` hoặc `ByteArrayResource` khi cần nguồn có khả năng tạo stream mới. Nhưng **backend HTTP và encoder thực tế** phải được kiểm thử: việc Resource mở lại được không chứng minh một request callback đã được xây từ stream one-shot là repeatable.

### 13.3. Retry nên nằm ở adapter, không rải trong call site

Nếu muốn retry một PUT với body JSON ổn định, tạo snapshot một lần trước retry scope và tái tạo request trong mỗi attempt. Đừng tạo `Instant.now()` hay body dùng chung mutable ở bên trong vòng lặp.

`RestClient` không có một chính sách retry toàn cục tự động áp dụng cho mọi lời gọi theo mặc định; nếu dùng Spring Retry/Resilience4j, phải xác định ranh giới và tránh hai lớp cùng retry.

## 14. Spring WebClient: re-subscribe không bảo đảm nguồn có thể lặp

`WebClient` trả về `Mono`/`Flux`, và Reactor `retryWhen` thực hiện **resubscription** vào publisher upstream khi lỗi phù hợp. Nhưng việc có thể subscribe lại publisher HTTP không có nghĩa mọi **body publisher bên trong** đều tái phát dữ liệu.

### 14.1. DTO ổn định và retry có giới hạn

```java
CreateOrderDto command = new CreateOrderDto(
    "order-42", 2
);

Mono<OrderDto> result = Mono.defer(() ->
    webClient.post()
        .uri("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationId)
        .bodyValue(command)
        .retrieve()
        .bodyToMono(OrderDto.class)
).retryWhen(
    Retry.backoff(2, Duration.ofMillis(200))
        .filter(error ->
            error instanceof WebClientResponseException ex
                && ex.getStatusCode().value() == 503
        )
).timeout(Duration.ofSeconds(4));
```

`CreateOrderDto` và `OrderDto` là DTO giả định. **Chỉ dùng kiểu retry POST này nếu server công nhận operationId/idempotency key và đảm bảo deduplication**. Trong một request không thể tự cam kết idempotency, mẫu này **không an toàn** dù `command` có thể serialize nhiều lần.

`Mono.defer(...)` giúp tạo **HTTP request spec mới khi subscribe lại**, nhưng chỉ giải quyết phía **pipeline creation**; nếu body của request tự lấy từ stream đã dùng, `defer` không cứu được nguồn đó.

### 14.2. Đưa một stream đã tiêu thụ vào Flux là sai

```java
InputStream source = Files.newInputStream(snapshot);

// Mã giả: nguồn InputStream chung đã giữ vị trí đọc.
// Dù Flux được subscribe nhiều lần, source không tự quay đầu.
Flux<DataBuffer> broken = someAdapterUsing(source);
```

`someAdapterUsing` là hàm minh họa, không phải API Spring. Một publisher **hot**, `Sinks.Many`, `UnicastProcessor` cũ hoặc dữ liệu lấy từ queue live cũng có thể không phát lại những events đã qua khi subscriber thứ hai xuất hiện.

### 14.3. Dùng DataBufferUtils.read(Path) từ snapshot file

```java
Path snapshotFile =
    Path.of("/data/outbox/order-42.bin");

Mono<Void> upload = Mono.defer(() -> {
    Flux<DataBuffer> bytes = DataBufferUtils.read(
        snapshotFile,
        new DefaultDataBufferFactory(),
        16 * 1024
    );

    return webClient.put()
        .uri("/api/imports/{id}", importId)
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .body(BodyInserters.fromDataBuffers(bytes))
        .retrieve()
        .bodyToMono(Void.class);
});
```

`DataBufferUtils.read(Path,...)` cung cấp publisher đọc từ file và mở/kết thúc tài nguyên theo lifecycle subscription. Mỗi lần subscribe vào pipeline từ `Mono.defer` tạo lại nguồn file thay vì chia sẻ một `InputStream` đã mở. Phải bảo đảm file snapshot không đổi và không bị xóa trước khi các attempts kết thúc.

**Chưa gắn retry vào ví dụ trên** vì cần policy nghiệp vụ, idempotency và deadline riêng. Khi bổ sung, dùng `retryWhen` bên ngoài `Mono.defer` với giới hạn và error filter phù hợp.

### 14.4. DataBuffer, pooled memory và cancellation

`DataBuffer` có thể backed by Netty pooled/referenced-counted buffers. Không cache một `DataBuffer` đã được downstream giải phóng để phát lại cho attempt tiếp theo. Khi tự xây publisher từ `DataBuffer`, phải xác định ai retain/release buffer và xử lý cả error/cancel/discard path.

Tránh:

- `Flux.just(dataBuffer)` rồi retry với cùng object sau khi đã bị release.
- Ghi DataBuffer vào collection không giới hạn để “tự buffer lại”.
- Bỏ cancellation cleanup của file channel hoặc stream.
- `doOnNext` đọc hoặc làm thay đổi vị trí buffer trước khi HTTP writer tiêu thụ.

Nếu cần replay một payload nhỏ, cache **immutable bytes**, rồi tạo DataBuffer mới từ bytes mỗi subscription theo policy. Với file lớn, nên đọc lại file snapshot.

### 14.5. Cold, hot, cache và replay operator

`Flux.defer(...)` giúp tạo pipeline mới; `Flux.cache()` hoặc `replay()` giữ dữ liệu phát ra để subscriber mới dùng lại, nhưng có chi phí memory và quy tắc retention riêng. Không dùng `cache()` vô hạn cho upload lớn hoặc live feed.

Một publisher có thể là **cold** nhưng vẫn không repeatable nếu closure giữ cùng stream one-shot. Điều kiện thực sự là **mỗi subscription phải có nguồn mới hoặc snapshot có thể phát lại**, không chỉ tên operator.

## 15. Spring Cloud OpenFeign và Request body

Spring Cloud OpenFeign thường dùng `SpringEncoder` và các `HttpMessageConverter` để chuyển request DTO thành bytes. Với JSON DTO nhỏ, encoding có thể phù hợp cho việc phát lại khi object và config ổn định. Nhưng:

- `@RequestBody InputStream` hoặc custom encoder streaming có thể là one-shot.
- Multipart có `MultipartFile`, `Resource` hay custom streaming part cần test reopenability.
- Feign core, transport và `Retryer` quyết định cách retry; không suy behavior chỉ từ annotation.
- Spring Cloud OpenFeign có `Retryer.NEVER_RETRY` theo cấu hình mặc định được tài liệu mô tả, **khác với default của Feign Core thuần**; cũng phải kiểm tra retry ở Spring Retry/Resilience4j bên ngoài.

Ví dụ interface:

```java
@FeignClient(
    name = "documentApi",
    url = "${clients.document.base-url}"
)
interface DocumentClient {
    @PostMapping(
        value = "/api/documents",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    DocumentResult create(
        @RequestHeader("Idempotency-Key") String operationId,
        @RequestBody DocumentCommand command
    );
}
```

`DocumentResult` và `DocumentCommand` do ứng dụng định nghĩa. Giữ `operationId` và `command` ổn định nếu policy thực sự retry POST. Không đặt một configuration class thay `Retryer` toàn cục rồi nghĩ chỉ client này được ảnh hưởng; Spring Cloud OpenFeign có per-client contexts/properties cần kiểm chứng.

## 16. Idempotency key: giải quyết tính an toàn nghiệp vụ

Một API có thể nhận header:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: op-42

{"productId":"p-7","quantity":2}
```

Lần thứ hai cùng key phải tuân theo **quy tắc server công bố**, chẳng hạn trả lại cùng kết quả cho request có payload tương đương, và từ chối nếu cùng key nhưng payload khác. **HTTP RFC không tự bảo đảm server nào cũng hỗ trợ header này**; ứng dụng phải đọc contract và thử nghiệm.

### 16.1. Nên sinh key khi nào?

Sinh **một lần trước logical operation** và giữ qua tất cả attempts:

```java
String operationId = UUID.randomUUID().toString();
byte[] bodySnapshot = serializeOnce(command);

// Retry từng attempt với cùng operationId và bodySnapshot.
```

`serializeOnce` là helper giả định, không phải API Spring/Jackson. Key phải có độ duy nhất phù hợp phạm vi nghiệp vụ, gắn với người dùng/tenant và retention của server. Không ghi thông tin bí mật vào key.

### 16.2. Chống lặp cần diễn ra ở server

Một thiết kế robust phía server có thể:

1. Lưu key + hash/canonical representation của request trong transaction phù hợp.
2. Gán trạng thái `PROCESSING`/`SUCCEEDED`/`FAILED` theo chính sách.
3. Đảm bảo hai request cùng key đến đồng thời không cùng tạo bản ghi.
4. Trả outcome nhất quán hoặc mã báo đang xử lý.
5. Định nghĩa TTL và hành vi khi key hết hạn.
6. Từ chối một key được dùng lại với payload khác.

Nếu client chỉ giữ cùng header nhưng server không deduplicate, retry vẫn có thể tạo trùng. Khi bị timeout không biết trạng thái, ưu tiên API **tra cứu theo operation ID** hoặc reconciliation.

### 16.3. Idempotent HTTP method không có nghĩa mọi tích hợp thực tế đều vô hại

Theo HTTP semantics, GET/HEAD/OPTIONS/TRACE là safe methods theo ý định, PUT và DELETE có idempotent semantics, POST/PATCH không mặc định idempotent. Nhưng:

- GET có thể bị triển khai sai gây side effect, hoặc endpoint trả dữ liệu thay đổi giữa attempts.
- PUT ghi lại cùng representation có thể tạo audit events, notifications hoặc version increments nếu server không thực hiện idempotency đúng contract.
- DELETE lặp có thể trả status khác 204/404, nhưng effect mong muốn “resource không còn” vẫn có thể đã đạt.
- POST/PATCH có thể an toàn để retry **nếu** API cung cấp idempotency contract.

Phải phân biệt **idempotent effect** với “status/body lần 1 và lần 2 hoàn toàn giống nhau”.

## 17. Chọn retry theo kết quả và trạng thái gửi body

| Kết quả attempt | Có nên thử lại? | Điều kiện body | Điều kiện nghiệp vụ |
|---|---|---|---|
| Pool-acquire timeout trước khi gửi | Có thể | Không nhất thiết đã dùng body; vẫn cần tạo request mới đúng | Deadline và admission còn |
| DNS failure/connect refused | Có thể theo policy | Body chưa gửi trong nhiều trường hợp nhưng không mặc định mọi exception giống nhau | Kiểm tra host/config, không retry vô hạn |
| TCP reset khi đang upload | Không tự động | Phải tạo lại body đầy đủ | Side effect không chắc chắn, nhất là POST |
| Timeout chờ response headers | Chỉ khi an toàn | Body có thể đã gửi hết | Phải có idempotency/dedup hoặc method phù hợp |
| Body response bị cắt sau 200 | Tùy operation | Nếu gửi lại request thì body request phải có thể phát lại | GET có thể tải lại/Range; POST có thể đã commit |
| 400 / 422 validation | Thường không | Không cứu được payload sai | Phải sửa request |
| 401 challenge | Có thể sau refresh hợp lệ | Body phải có thể resend nếu đã gửi | Giới hạn refresh/retry; bảo vệ token |
| 403 | Thường không | Không liên quan | Cần quyền/policy mới |
| 409 / 412 | Không retry nguyên trạng | Có thể có body nhưng state precondition sai | Giải quyết conflict/ETag |
| 429 | Có thể | Replayable | `Retry-After`, quota, deadline |
| 503 | Có thể | Replayable | Backoff, capacity và idempotency |
| 500 | Không phải luôn nên retry | Replayable | Có thể là lỗi cố định; cần contract |
| Redirect 307/308 | Có thể theo policy | Body replayable | URI mới được phép, auth an toàn |

**Không** đồng nhất “network exception” với “chưa gửi bất kỳ byte nào” khi không có telemetry rõ. Với side-effecting operations, nếu không thể biết upstream đã commit chưa, tra cứu trạng thái tốt hơn retry mù.

## 18. Retry budget, backoff và Retry-After

Ngay cả khi request repeatable và idempotent, thử lại quá nhiều có thể gây retry storm và bão hòa connection pool.

Giả sử tổng business deadline 5 giây:

- Attempt 1: chờ pool 500 ms + gửi 300 ms + chờ response 1,5 s.
- Backoff: 400 ms.
- Remaining budget còn khoảng 2,3 s.
- Nếu attempt 2 dự kiến cần 3 s, không hợp lý cứ cấp full timeout 3 s rồi vượt SLO.

### 18.1. Exponential backoff với jitter

Một chuỗi ví dụ: 200 ms, 400 ms, 800 ms, nhưng thêm jitter để các client không retry đồng pha. Đặt trần delay, số attempts và total deadline. Không khuyến nghị retry tức thì mọi request khi nhận 503.

### 18.2. Retry-After không thay business deadline

Header `Retry-After` có thể dùng giá trị số giây hoặc HTTP-date. Với 429/503, nếu server yêu cầu chờ lâu hơn remaining deadline, hãy **dừng/hoãn workflow** thay vì giữ thread/connection chờ vô hạn.

Khi server trả HTTP-date, cần chú ý đồng hồ giữa client và server, Date header và việc tính khoảng chờ; không lấy chuỗi thô làm số milliseconds.

### 18.3. Không nhân retry giữa các tầng

Nếu HTTP transport có 1 retry ẩn, application retry tối đa 3 lần và gateway cũng retry, số attempts tới upstream có thể cao hơn rất nhiều so với cấu hình từng lớp. Thiết kế **một policy retry chủ đạo**, hoặc ít nhất có retry budget chung.

Theo dõi `logical_operations` và `http_attempts` riêng để nhìn thấy amplification.

## 19. Khi body không replay được, có những lựa chọn nào?

| Phương án | Khi phù hợp | Chi phí/rủi ro |
|---|---|---|
| **Không retry** | Stream live, lệnh có side effect không dedup | Có thể phải báo lỗi/chờ đối soát |
| **Snapshot nhỏ trong RAM** | DTO/JSON/byte[] dưới giới hạn | Heap, concurrency |
| **Spool file tạm** | Upload lớn cần replay và ổ đĩa đủ | I/O, quota, encryption, cleanup |
| **Bắt nguồn phát lại** | File/object store versioned, replayable queue | Phải cố định version/offset |
| **Chunked/resumable upload protocol** | File rất lớn, mạng bất ổn | API session/offset/checksum phức tạp |
| **Outbox/work queue** | Lệnh bất đồng bộ cần delivery có đối soát | Exactly-once effect cần server dedup |
| **Get status rồi quyết định** | POST có operation ID, server hỗ trợ lookup | Thêm API và trạng thái giao dịch |

**Không có cách phổ quát biến một live InputStream đã tiêu thụ thành stream mới.** Muốn replay phải có nguồn durable hoặc một cơ chế lưu lại dữ liệu trước khi nó biến mất.

### 19.1. Chiến lược spool an toàn

Quy trình:

1. Kiểm tra dung lượng dự kiến và quota disk.
2. Tạo temp file có quyền truy cập tối thiểu.
3. Stream dữ liệu đến temp file và ghi `size`/checksum; từ chối vượt giới hạn.
4. Flush/close file, chỉ đánh dấu snapshot hợp lệ sau EOF thành công.
5. Tạo mỗi HTTP attempt từ snapshot bất biến.
6. Áp idempotency/deadline.
7. Khi không còn attempt nào dùng file, xóa trong `finally`/lifecycle cleanup; có job dọn orphan files sau crash.

Một temp file chưa ghi xong **không** được dùng làm body retry: attempts có thể thấy length khác nhau và gửi dữ liệu không hoàn chỉnh.

## 20. Test “có phát lại được” bằng byte thật

Viết unit test chỉ assert `retryWhen` chạy 2 lần **chưa đủ**. Cần kiểm tra ở stub server rằng mọi attempt thực sự nhận được body hợp lệ.

### 20.1. Ma trận test thiết yếu

| Test | Input/giả lập | Assertion |
|---|---|---|
| Byte array hai attempts | 503 rồi 201 | Body bytes hai lần bằng nhau |
| File snapshot | Hai attempts, file không đổi | Size/hash giống nhau |
| File bị sửa giữa attempts | Snapshot bị can thiệp | Phát hiện vi phạm invariant và dừng |
| InputStream one-shot | Đã consume một lần | Attempt 2 không được gửi hoặc lỗi rõ; không báo thành công |
| JDK Supplier mở mới | Server buộc gửi lại theo policy | Supplier tạo stream mới mỗi invocation |
| Supplier trả stream cũ | Failing fixture | Test bắt payload rỗng/truncated |
| Multipart upload | JSON part + file part | Đủ parts, checksum, boundary hợp lệ |
| WebClient cold publisher | Retry 503 | Publisher body emit đủ lại |
| WebClient hot/unicast source | Retry | Fail rõ, không giả định resubscription phát lại |
| OkHttp RequestBody isOneShot | Simulate follow-up/network | Không re-execute one-shot body theo policy |
| Apache InputStreamEntity | isRepeatable false | Không ép automatic replay |
| 401/407 challenge | Auth handshake | Không lộ credentials, body policy đúng |
| 307/308 redirect | Redirect đến host được phép | Method/body theo contract; host allowlist |
| 429 Retry-After | Header có seconds/date | Backoff và deadline đúng |
| Timeout sau commit POST | Server lưu order nhưng mất response | Retry cùng key không tạo trùng |
| GET 503 | Retry tối đa N | Số attempts ≤ budget |
| 400/422 | Request sai | Chỉ một attempt |
| Response body chưa đóng | Retry từ 503 | Không làm cạn pool |
| Hủy giữa upload | Cancel/cắt socket | Stream/file handle được đóng |
| Bài test với nhiều pod | N request đồng thời | Server dedup bảo toàn effect |

### 20.2. HTTP stub test mẫu: 503 rồi 201

Với MockWebServer 4.x, có thể chuẩn bị response theo thứ tự:

```java
MockWebServer server = new MockWebServer();
server.start();

try {
    server.enqueue(
        new MockResponse().setResponseCode(503)
    );
    server.enqueue(
        new MockResponse().setResponseCode(201)
    );

    // Ở đây gọi adapter với chính sách retry do ứng dụng định nghĩa.
    // Adapter cần trỏ vào server.url("/orders") và gửi cùng snapshot.
    invokeUploadWithRetry(server.url("/orders").toString());

    RecordedRequest first = server.takeRequest(
        3, TimeUnit.SECONDS
    );
    RecordedRequest second = server.takeRequest(
        3, TimeUnit.SECONDS
    );

    assertNotNull(first);
    assertNotNull(second);
    assertEquals(
        first.getBody().readByteString(),
        second.getBody().readByteString()
    );
} finally {
    server.shutdown();
}
```

`invokeUploadWithRetry` là helper test **do ứng dụng tự định nghĩa**, không phải method MockWebServer. Bản mẫu lược bỏ imports/JUnit fixture. Để test idempotency, assert thêm HTTP method, `Idempotency-Key`, Content-Type và mã kết quả. Với multipart có boundary sinh lại, không nên buộc toàn body bytes giống nhau nếu contract chỉ cần nội dung các parts giống nhau; hãy parse và so sánh từng part. Nếu có request signature theo bytes thì phải kiểm tra chữ ký tương ứng.

### 20.3. Test network reset sau khi server đã đọc body

Muốn chứng minh retry không tạo side effect trùng:

1. Stub server nhận trọn body và ghi key vào state giả lập.
2. Server cố ý cắt connection **trước response** hoặc trả response không đầy đủ.
3. Client ghi nhận trạng thái chưa chắc chắn, quyết định retry/reconcile theo policy.
4. Nếu retry, server nhìn thấy cùng `Idempotency-Key` và cùng payload, trả cùng operation outcome.
5. Assert số **business creations** là 1, dù HTTP attempt count có thể là 2.
6. Assert body source mỗi attempt được mở mới và stream được đóng khi kết thúc.

Test này khác hoàn toàn việc chỉ stub 503 ngay khi chưa đọc body: đó chưa kiểm chứng vùng nguy hiểm “server đã commit nhưng response mất”.

### 20.4. Test cancellation và tài nguyên

- Đặt counter `openStreamCount` và `closeStreamCount` bằng wrapper test, assert không leak sau cancel/error.
- Với file snapshot, xác minh file còn tồn tại trong tất cả attempts và được dọn sau khi operation hết.
- Đưa body vào stream chậm có latch và hủy trước EOF; kiểm tra application không coi response là success.
- Với Spring WebClient/Netty pooled buffers, có thể bật leak detection trong integration test và kiểm tra memory usage.
- Kiểm tra body bytes/hashes **ở server**, không chỉ phía encoder trước khi truyền mạng.

## 21. Ba tình huống lỗi production

### 21.1. Một lần 503 làm mất file upload

**Hiện tượng:** lần đầu POST file thất bại với 503; retry lập tức trả 201, nhưng server lưu file dung lượng 0.

**Nguyên nhân khả dĩ:** code reuse `FileInputStream` hoặc `InputStreamResource` đã ở EOF. Retry chỉ gọi lại method chứ không mở lại dữ liệu.

**Khắc phục:** tạo snapshot và mở stream mới mỗi attempt; test byte count + checksum tại upstream; nếu endpoint không hỗ trợ retry an toàn, dừng/reconcile thay vì gửi lại.

### 21.2. PUT JSON được retry nhưng chữ ký invalid

**Hiện tượng:** DTO giữ nguyên fields nghiệp vụ, nhưng attempt 2 bị 401/403 do signature khác body.

**Nguyên nhân khả dĩ:** encoder sinh field timestamp thay đổi, JSON field order khác, gzip/nonce khác hoặc signature được tính trên bytes cũ.

**Khắc phục:** xác định hợp đồng signing. Snapshot payload bytes hoặc tái ký body bytes thực sự gửi ở từng attempt; tránh thay operation semantics. Kiểm tra mã hóa UTF-8 và content headers.

### 21.3. POST payment bị tạo hai giao dịch

**Hiện tượng:** client timeout chờ response, retry body thành công nhưng payment provider ghi hai transactions.

**Nguyên nhân:** request body repeatable nhưng server không áp idempotency; lần đầu có thể đã commit.

**Khắc phục:** dùng idempotency key theo hợp đồng provider, payment operation ID bất biến, API tra cứu trạng thái và reconciliation; không retry timeout chỉ vì `IOException` hoặc `503`. Nếu provider không có deduplication, đưa trạng thái vào workflow “UNKNOWN / NEEDS_RECONCILIATION”.

## 22. Quan sát và bảo mật

### 22.1. Metrics nên có

| Chỉ số | Ý nghĩa |
|---|---|
| `logical_operation_count` | Số yêu cầu nghiệp vụ, không phải số HTTP attempts |
| `http_attempt_count` | Tổng số lần thực sự gửi HTTP request |
| `retry_count` và `retry_reason` | Retry amplification và nguyên nhân |
| `body_source_type` | JSON, byte[], immutable file, InputStream, multipart, reactive |
| `body_replayable_policy` | Cờ/đánh giá source theo contract |
| `body_bytes_per_attempt` | Phát hiện attempt 2 có size khác attempt 1 |
| `body_open_count` / `body_close_count` | Phát hiện stream leak trong test/telemetry |
| `idempotency_conflict_count` | Cùng key khác payload hoặc server báo conflict |
| `deadline_exceeded_count` | Hết ngân sách tổng |
| `pool_acquire_timeout` | Nút thắt tài nguyên trước khi gửi |
| `downstream_status` và `network_error_category` | Phân biệt 503 thật với socket/reset |

Không đưa `Idempotency-Key`, full URL, token hoặc body raw làm metric labels. Có thể ghi một operation ID để trace ở môi trường được bảo vệ, nhưng hạn chế log PII và header bí mật.

### 22.2. Security khi spool body

- Temp files phải nằm trong thư mục chuyên dụng, chống path traversal và có quyền tối thiểu.
- Giới hạn file size, concurrency và dung lượng tổng.
- Không ghi plaintext secrets trên disk khi chính sách dữ liệu yêu cầu mã hóa.
- Có cơ chế cleanup khi crash và shutdown.
- Không follow redirect tự động để phát lại body nhạy cảm sang host khác.
- HMAC/digest phải dựa trên bytes đúng và thuật toán được contract chấp nhận.
- Không dùng `Content-Length` làm bằng chứng payload tin cậy: kiểm tra hash/format theo yêu cầu.

## 23. Quy trình quyết định retry và replay trong dự án

Một checklist theo thứ tự vận hành:

1. **Xác định endpoint:** GET/PUT/DELETE/POST/PATCH, side effects và hợp đồng idempotency.
2. **Xác định nguồn body:** bytes, JSON DTO, file, InputStream, multipart hoặc reactive publisher.
3. **Chốt representation:** snapshot nội dung, charset, Content-Type, filename/parts, operation ID, digest nếu có.
4. **Phân định owner:** ai mở/đóng stream, ai xóa temp file, ai ngừng ghi khi cancel.
5. **Đánh giá thư viện:** auto retries, redirects, auth challenge, request body one-shot flags và actual backend.
6. **Phân loại lỗi:** transport trước gửi, status có thể retry, decode/validation không retry.
7. **Định nghĩa ngân sách:** max attempts, backoff/jitter, Retry-After, remaining deadline.
8. **Đặt concurrency limit:** không cho retry vượt quota của upstream hay làm bão hòa pool.
9. **Tạo request mới cho attempt:** stable body, operation key; không share mutable stream/request spec khi unsafe.
10. **Đóng response trước retry:** giải phóng socket/body, giữ telemetry.
11. **Test thật:** server nhận đủ bytes/hash ở từng attempt, side effect vẫn đúng.
12. **Quan sát sau deploy:** HTTP attempt amplification, idempotency conflicts và throughput/latency.

**Quy tắc dừng:** nếu một trong ba điều kiện *retryable failure*, *replayable body* hoặc *safe semantics* không thỏa, đừng thử lại tự động. Đưa kết quả sang error/reconciliation workflow có trạng thái rõ.

## 24. Các hiểu lầm thường gặp

1. **“InputStream có thể đọc lại chỉ bằng gọi read() lần nữa.”** Không: cursor đã tiến tới EOF.
2. **“mark/reset luôn giúp stream repeatable.”** Không: có stream không hỗ trợ, read limit và close làm vô hiệu.
3. **“Supplier<InputStream> là đủ, dù luôn trả cùng stream.”** Không: phải tạo instance mới thật.
4. **“Có Content-Length nên body phát lại được.”** Không: length không cấp quyền rewind.
5. **“Chunked encoding làm tự retry được.”** Không: chunking chỉ là framing.
6. **“FileEntity repeatable nghĩa là file không thay đổi.”** Không: phải có immutable snapshot.
7. **“ByteArrayEntity repeatable thì POST an toàn.”** Không: idempotency là cổng độc lập.
8. **“retryWhen resubscribe nên mọi Flux có body đều phát lại.”** Không: hot/one-shot source không phát dữ liệu cũ.
9. **“Flux.cache() giải quyết mọi upload lớn.”** Không: memory/retention có thể vô hạn.
10. **“InputStreamResource thích hợp cho nhiều retry.”** Không: thường single-use.
11. **“Retryer của Feign Core và Spring Cloud OpenFeign giống nhau.”** Không nhất thiết; kiểm tra mặc định và config.
12. **“OkHttp ConnectionPool và Dispatcher tự làm body repeatable.”** Không: network/pool khác request-body source.
13. **“OkHttp Call có thể execute() lần nữa.”** Không: tạo Call mới mỗi attempt.
14. **“Có 503 thì retry ngay.”** Không: xem Retry-After, budget và side effects.
15. **“Timeout chờ response chứng minh server chưa xử lý.”** Không: server có thể đã commit.
16. **“Idempotency-Key là tiêu chuẩn tự được mọi API hiểu.”** Không: phải có contract và server dedup.
17. **“307/308 redirect chỉ đổi URL, không liên quan body.”** Sai: phải resend method/body.
18. **“100-continue bảo đảm request body chưa gửi trong mọi lỗi.”** Không: phụ thuộc transport/timeout.
19. **“Multipart file ổn định nên chữ ký byte-for-byte cũng ổn định.”** Chưa chắc: boundary và transformation có thể thay.
20. **“Một network retry chỉ tạo một retry phía server.”** Không nếu transport/gateway cũng retry.
21. **“Đã close response 200 thì body upload cũng được close đúng.”** Không: request/response resource owners là hai phần cần kiểm tra.
22. **“Một test mock converter pass chứng minh payload attempt 2 đúng.”** Không: phải đọc bytes tại HTTP stub.

## 25. Checklist trước khi triển khai production

- [ ] Có phân biệt **retryable failure**, **replayable body** và **safe side effect**.
- [ ] Đã xác định route, HTTP method và idempotency contract từng endpoint.
- [ ] Chốt operation ID/idempotency key trước attempt đầu.
- [ ] DTO, JSON, filename, multipart parts và checksum ổn định qua attempts.
- [ ] Không reuse một `InputStream` hoặc resource one-shot đã consume.
- [ ] JDK `ofInputStream` supplier mở stream mới cho mỗi lần gọi.
- [ ] Với file, có immutable snapshot và kiểm tra size/hash nếu cần.
- [ ] Với Apache, phân biệt `InputStreamEntity.isRepeatable()==false` và `FileEntity==true`.
- [ ] Với OkHttp, khai báo one-shot đúng, tạo `Call` mới mỗi attempt và close response.
- [ ] Với WebClient, retry chỉ khi body publisher có thể subscribe lại thật; không reuse pooled DataBuffer.
- [ ] Với RestClient, không giả định `InputStreamResource` có thể reopen.
- [ ] Với OpenFeign, xác định Encoder/Retryer/backend và số actual attempts.
- [ ] Redirect 307/308, 401/407 challenge được test nếu có thể resend body.
- [ ] Không chuyển Authorization hoặc body nhạy cảm tới redirect host lạ.
- [ ] Giới hạn bytes RAM, disk spool và số upload concurrent.
- [ ] Có cancellation cleanup cả input stream, HTTP response và snapshot file.
- [ ] Retry theo status/lỗi được phân loại, không lặp vô hạn 400/422.
- [ ] Có bounded attempts, exponential backoff + jitter, Retry-After và total deadline.
- [ ] Retry POST/PATCH phải có API deduplication/idempotency hoặc workflow đối soát.
- [ ] Thống kê logical operation vs actual HTTP attempts.
- [ ] Test response mất sau khi server commit và assert chỉ có một side effect.
- [ ] Test byte/hash payload qua ít nhất hai attempts trên stub server thật.
- [ ] Có test cancel giữa upload, file mutation, partial write và stream leak.
- [ ] Không log raw payload, tokens hoặc idempotency key như metric label.

## 26. Bài tập tự kiểm tra

1. Một request có body là `ByteArrayInputStream` đã mở. Gửi thất bại sau 100 byte. Vì sao retry dùng cùng instance là sai?
2. Một `Supplier<InputStream>` trả cùng `FileInputStream`. Có đáp ứng `BodyPublishers.ofInputStream` không? Tại sao?
3. `HttpEntity.isRepeatable()` của Apache `InputStreamEntity` và `FileEntity` khác nhau thế nào? Điều gì vẫn có thể làm file replay sai?
4. Với OkHttp, `RequestBody.isOneShot()` dùng khi nào và vì sao không được đặt false để “ép retry”?
5. `Call.execute()` của OkHttp có chạy lại được trên chính `Call` cũ không?
6. Một GET bodyToFlux nhận hot stream từ queue: vì sao `retryWhen` có thể gây thiếu dữ liệu?
7. `Mono.defer` có làm một shared InputStream thành nguồn repeatable được không?
8. Vì sao `DataBuffer` đã release không thể được phát lại ở attempt khác?
9. PUT idempotent nhưng payload chứa `Instant.now()` mỗi attempt sẽ gặp rủi ro gì?
10. POST có body byte-for-byte giống nhau nhưng không có idempotency key. Có an toàn sau timeout chờ response không?
11. `307` và `308` ảnh hưởng đến request method/body như thế nào?
12. Khi server trả 401 sau khi đã đọc một phần request, auth challenge có thể cần điều kiện gì để resend?
13. Vì sao `Expect: 100-continue` chỉ giảm rủi ro gửi body không cần thiết, không bảo đảm replay?
14. Với multipart, vì sao so sánh toàn byte array hai attempts đôi khi không phù hợp nếu boundary được sinh lại?
15. Khi nào nên spool upload ra file tạm, và cơ chế cleanup/quota cần gì?
16. Làm sao kiểm chứng server chỉ tạo một đơn hàng dù client phát hai HTTP attempts?
17. Theo bạn một 429 có `Retry-After: 30` trong khi còn deadline 4 giây nên xử lý ra sao?
18. Nếu transport âm thầm retry 1 lần và service có max 3 attempts, cần đo biến gì để phát hiện amplification?
19. Đề xuất test dùng HTTP server thật để phân biệt “server chưa đọc body” và “server đã commit nhưng response mất”.
20. Thiết kế adapter upload 500 MB với snapshot file, checksum, hạn mức storage, idempotency key và retry có budget.

## 27. Tài liệu tham khảo

- **Java SE 17 — HttpRequest.BodyPublishers:** `ofByteArray`, `ofFile`, `ofInputStream(Supplier)`, `fromPublisher` và mục đích của supplier khi cần gửi lại. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html
- **Java SE 17 — HttpRequest.Builder:** cấu hình method/body, timeout, `expectContinue`. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Apache HttpComponents Core — HttpEntity:** `isRepeatable()`, `getContent()`, `writeTo()`, resource lifecycle. https://hc.apache.org/httpcomponents-core-5.4.x/current/httpcore5/apidocs/org/apache/hc/core5/http/HttpEntity.html
- **Apache HttpComponents — InputStreamEntity:** cờ `isRepeatable() == false`. https://hc.apache.org/httpcomponents-core-5.4.x/current/httpcore5/apidocs/org/apache/hc/core5/http/io/entity/InputStreamEntity.html
- **Apache HttpComponents — FileEntity:** cờ `isRepeatable() == true` và open file. https://hc.apache.org/httpcomponents-core-5.4.x/current/httpcore5/apidocs/org/apache/hc/core5/http/io/entity/FileEntity.html
- **Apache HttpClient 5 — Getting Started:** vòng đời classic request/entity và cảnh báo về thread-safety/re-execution. https://hc.apache.org/httpcomponents-client-5.7.x/getting-started.html
- **OkHttp — RequestBody:** `isOneShot()`, `isDuplex()` và `writeTo()` theo phiên bản. https://square.github.io/okhttp/
- **OkHttp — Calls:** one-shot Call, cancellation và response body close. https://square.github.io/okhttp/features/calls/
- **Spring Framework — WebClient Request Body:** `bodyValue`, `BodyInserters`, form/multipart và stream. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-body.html
- **Spring Framework — DataBufferUtils:** đọc file bằng Flux<DataBuffer>, release và resource lifecycle. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html
- **Spring Framework — REST Clients:** RestClient/RestTemplate, request factories và message conversion. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Cloud OpenFeign — Reference:** SpringEncoder, Retryer config, transport và client-specific settings. https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html
- **Project Reactor — Retry & Publisher Semantics:** `retryWhen`, `defer`, cold/hot publishers và cancellation. https://projectreactor.io/docs/core/release/reference/
- **RFC 9110 — HTTP Semantics:** idempotent methods, redirects, 100 Continue, 429/503 và `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9112 — HTTP/1.1:** Content-Length, transfer encoding, request framing. https://www.rfc-editor.org/rfc/rfc9112

**Kết luận:** Một request có thể thử lại an toàn chỉ khi **lỗi xứng đáng thử lại**, **request body có thể tái tạo đầy đủ**, **thao tác nghiệp vụ chấp nhận thực thi lặp**, và **còn ngân sách thời gian**. `InputStream`, nguồn dữ liệu một lần, hot publishers và các part streaming **không tự trở thành repeatable** khi thêm vòng `retry`. Hãy snapshot hoặc mở lại nguồn có chủ đích, giữ operation/idempotency key ổn định, dọn tài nguyên đúng và kiểm thử byte payload lẫn side effect thật trên HTTP server.
