# Retry upload, phát lại request body và hạn chế của dữ liệu một lần

> **Chương:** File và streaming  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Upload file, multipart và HTTP request body dạng stream; quyết định retry dựa trên **khả năng phát lại bytes**, **ngữ nghĩa nghiệp vụ** và **trạng thái xử lý không chắc chắn**. Các ví dụ dùng Java 17+, JDK HttpClient, Spring Framework 6.1+ và Reactor. Phải đối chiếu version transport, server contract và hướng dẫn sử dụng trước khi áp dụng production.

## 1. Bài toán mở đầu: upload thất bại không có nghĩa file chưa được lưu

Ứng dụng gửi file báo cáo dung lượng 800 MiB lên một đối tác:

```http
POST /v1/reports HTTP/1.1
Host: files.partner.example
Content-Type: application/octet-stream
Idempotency-Key: report-batch-2026-12-11-42
Content-Length: 838860800

<800 MiB dữ liệu nhị phân>
```

Khi client đã gửi 790 MiB, kết nối bị reset. Ở góc nhìn client, operation thất bại với exception. Nhưng server có thể:

- Chưa nhận được bất kỳ byte body nào.
- Nhận một phần và loại bỏ upload tạm.
- Nhận đủ file nhờ proxy đã buffer trước đó.
- Lưu file hoàn chỉnh, tạo record trong database, nhưng response chưa về.
- Đã bắt đầu xử lý hậu kỳ bất đồng bộ sau khi ghi file.

Nếu client retry bằng **cùng một `InputStream` đã đọc gần hết**, attempt mới có thể gửi một body rỗng hoặc chỉ gửi phần còn lại. Nếu client mở lại file từ đầu và retry POST mà **không có cơ chế chống trùng**, server có thể lưu hai file hoặc tạo hai job.

Vì vậy, retry upload có **hai điều kiện độc lập**:

1. **Khả năng phát lại transport:** có tạo lại được request body chính xác, với cùng nội dung logic, đúng metadata, checksum và độ dài không?
2. **An toàn nghiệp vụ:** nếu request đầu đã được server xử lý, một lần gửi lại có tạo thêm side effect không?

Chỉ khi hai điều kiện đều đạt, đồng thời lỗi có khả năng hồi phục và vẫn còn deadline/retry budget, retry tự động mới đáng xem xét.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **replayable**, **one-shot** và **streaming** request bodies; hiểu tại sao streaming không đồng nghĩa one-shot.
- Phân loại failure ở pha kết nối, upload body, chờ headers và đọc response.
- Phân biệt **HTTP retry nguyên request** với **resume upload theo offset/chunk**.
- Tạo lại body an toàn từ `byte[]`, file path, stream supplier, Spring `Resource` và publisher Reactor.
- Dùng JDK HttpClient `BodyPublishers.ofFile`, `ofInputStream` đúng cách; tránh reuse một stream đã tiêu thụ.
- Hiểu multipart boundary, content length, checksum, file changes và cách đóng tài nguyên.
- Đặt idempotency key ổn định theo **logical upload operation**, không theo từng attempt.
- Cân nhắc `Retry-After`, backoff có jitter, tổng thời gian, băng thông và tải hệ thống.
- Kiểm thử upload body thật qua HTTP mock server, lỗi trước/sau khi server xử lý và cleanup khi hủy.

## 2. Những khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Streaming body** | Dữ liệu được cung cấp theo từng phần, không nhất thiết giữ toàn bộ trong RAM | Đọc file thành nhiều khối 64 KiB |
| **Replayable body** | Có thể tạo lại **đầy đủ** body cho một attempt mới | File không đổi, mở lại từ đầu mỗi lần |
| **One-shot body** | Dữ liệu chỉ tiêu thụ được một lần theo nguồn hiện tại | Stream từ socket live, pipe hoặc InputStream đã mở |
| **Idempotent operation** | Gửi lặp lại có cùng intended effect như một lần theo contract | PUT thay thế cùng một resource phiên bản cố định |
| **Idempotency key** | Định danh logical operation để server có thể chống xử lý trùng | POST tạo upload với cùng operation key |
| **Retry** | Gửi lại một HTTP request sau lỗi hoặc response được chọn | Thử lại POST nguyên file |
| **Resume** | Tiếp tục truyền phần dữ liệu còn thiếu của một upload session | Gửi chunk kế tiếp tại offset xác nhận |
| **Deduplication** | Server phát hiện và xử lý request/chunk trùng theo contract | Trả lại upload ID cũ |
| **Cancellation** | Client cố gắng dừng transfer/subscription | Cancel `Mono`/`CompletableFuture` |

### 2.1. Streaming vẫn có thể replayable

Một file 10 GiB được đọc theo các khối 64 KiB từ disk không nằm trọn trong RAM, nhưng nếu file được giữ cố định và mỗi attempt **mở file handle mới**, toàn bộ 10 GiB có thể gửi lại. Đây là **streaming replayable**.

Ngược lại, một `InputStream` được tạo từ camera hoặc socket chỉ đọc một lần. Không thể “seek về 0” nếu nguồn không hỗ trợ. Đây là **streaming one-shot**.

Một `byte[]` trong memory thường replayable vì có thể đọc lại bytes, nhưng nếu dữ liệu là một mutable buffer bị sửa giữa attempts, request logic vẫn có thể khác.

### 2.2. Replayable không đồng nghĩa an toàn để retry

File đã cố định và có checksum hợp lệ **chỉ giải quyết phần truyền dữ liệu**. Nếu endpoint là:

```http
POST /v1/payments/attachments
```

và mỗi lần POST tạo một attachment record mới, gửi lại nguyên file hai lần có thể tạo hai record. Cần server-supported idempotency key, upload session hoặc tra cứu operation status.

### 2.3. Idempotency không thay replayability

Server hỗ trợ `Idempotency-Key` nhưng attempt đầu đã tiêu thụ một `InputStream` một lần. Attempt thứ hai vẫn không gửi đủ bytes; server có thể từ chối body mismatch. Idempotency key **không tự rewind stream**.

### 2.4. Retry nguyên file khác resume

```text
Retry nguyên request:
  lần 1: bytes 0..699 MiB  -> lỗi
  lần 2: bytes 0..799 MiB  -> bắt đầu lại từ 0

Resumable upload theo contract:
  lần 1: server đã xác nhận bytes 0..699 MiB
  hỏi status/offset được server xác nhận
  lần 2: gửi bytes 700..799 MiB tới cùng upload session
```

Không tự giả định offset từ số bytes client ghi ra socket; **ACK của server hoặc operation status** mới là nguồn đáng tin cậy. Một lời gọi `OutputStream.write(...)` thành công chỉ cho biết bytes được bàn giao cho một lớp I/O, không chứng minh bytes đã bền vững ở server.

## 3. Phân loại trạng thái xử lý khi upload lỗi

Đối với upload lớn, exception có thể xuất hiện ở nhiều pha:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Proxy / gateway
    participant S as Upload server
    C->>P: DNS + TCP + TLS
    C->>P: Request headers
    C->>P: Body chunks 1..N
    P->>S: Forward headers/body
    S->>S: Staging + validation + commit
    S-->>P: 201 / 202 / 4xx / 5xx
    P-->>C: HTTP response
    Note over C,S: Kết nối có thể đứt ở bất kỳ thời điểm nào
```

### 3.1. Ba trạng thái quyết định

| Trạng thái client biết | Bằng chứng điển hình | Ý nghĩa đối với retry |
| --- | --- | --- |
| **Chắc chắn chưa gửi HTTP request** | DNS failure trước khi kết nối; lỗi config phát hiện trước call; pool reject trước khi gửi | Có thể xem xét retry nếu transient, body có thể phát lại |
| **Đã nhận HTTP response** | 400, 401, 409, 413, 429, 503, 201, 202 | Phân loại status và **contract server**, không chỉ exception |
| **Outcome unknown** | Write timeout, reset giữa body, read timeout sau upload, response mất | Server có thể đã staging/commit; cần deduplication/đối soát |

Lưu ý: một lỗi `connect timeout` thường nghĩa request chưa đi qua connection đó, nhưng khi có proxy, connection reuse, authentication/redirect hoặc retry tự động trong transport, phải xem bằng chứng từng attempt. **Không suy “chưa gửi” chỉ vì exception không có HTTP status.**

### 3.2. Ma trận lỗi và hành động sơ bộ

| Lỗi/tình huống | Retry nguyên request? | Phân tích |
| --- | --- | --- |
| DNS tạm thời trước gửi | Có điều kiện | Phải có body replayable, DNS/config có khả năng hồi phục |
| Certificate invalid/hostname mismatch | Không | Sửa TLS trust/hostname; không tắt verification |
| Connect refused/timeout | Có điều kiện | Xác minh chưa gửi request, không retry config sai vô hạn |
| HTTP 400/415/422 | Thường không | Sửa body, Content-Type hoặc payload schema |
| HTTP 401 | Chỉ follow-up auth có giới hạn | Refresh credential đúng audience, **body vẫn phải replayable** |
| HTTP 403 | Không | Thiếu quyền; không thay bằng retry |
| HTTP 409/412 | Không mù | Version conflict, upload offset/ETag hoặc key mismatch |
| HTTP 413 | Không retry y nguyên | Payload quá lớn; đổi hợp đồng/chunking nếu server hỗ trợ |
| HTTP 408/429/502/503/504 | Có điều kiện | Phụ thuộc retry policy, `Retry-After`, outcome, idempotency |
| Reset giữa upload | Không tự động nếu thiếu contract | Body một phần có thể tới server |
| Timeout sau khi gửi hết bytes | Chỉ khi an toàn | Server có thể đã commit |
| JSON decode failure của response | Thường không | Có thể server hoàn tất upload; cần status lookup |
| Upload bị caller cancel | Không retry ngầm | Ngừng các attempts tiếp theo, reconcile nếu operation side effecting |

**Lưu ý về HTTP 5xx:** Một 503 không chứng minh server chưa đọc body; một 504 từ gateway không chứng minh origin chưa commit. Policy an toàn còn phụ thuộc idempotency và khả năng phát lại.

## 4. HTTP method và semantics cho upload

### 4.1. PUT thường idempotent theo intended effect

```http
PUT /v1/files/report-42 HTTP/1.1
If-Match: "file-version-7"
Content-Type: application/octet-stream
Content-Length: 524288

<nội dung file cố định>
```

PUT có ngữ nghĩa idempotent trong HTTP: gửi cùng representation tới cùng resource thường tạo intended effect tương đương một lần. Tuy nhiên:

- `If-Match` có thể khiến attempt đầu thành công rồi attempt sau trả 412 do ETag đã đổi.
- Server có thể tạo audit entries, events hoặc accounting mỗi lần; chúng không mặc nhiên là duplicate business resource, nhưng vẫn có chi phí.
- Bảo đảm an toàn còn phụ thuộc contract resource và các tác dụng ngoài ý muốn do provider triển khai.
- File phải được gửi lại cùng bytes/metadata và preconditions theo policy.

Một HTTP method idempotent **không** có nghĩa mọi lần retry trả cùng HTTP status/body.

### 4.2. POST thường cần idempotency/deduplication

```http
POST /v1/uploads HTTP/1.1
Idempotency-Key: logical-upload-42
Content-Type: application/octet-stream
```

POST không idempotent mặc định. Server **phải công bố và thực thi** việc xử lý cùng key; chỉ có header không tự tạo exactly-once guarantee.

### 4.3. PATCH, DELETE và upload session

Một protocol resumable có thể dùng `PATCH` để cập nhật bytes tại offset. PATCH không idempotent mặc định, nhưng **hợp đồng session + offset + checksum** có thể quy định việc gửi lại chunk tại offset cũ được kiểm tra và không apply hai lần.

Một `DELETE /uploads/{id}` dùng để hủy session có thể idempotent về intended effect; vẫn cần kiểm tra response/cleanup semantics. Nếu session đã finalize và tạo resource, DELETE session không nhất thiết xóa resource cuối cùng.

## 5. Body source nào phát lại được?

| Nguồn body | Có thể tái tạo mỗi attempt? | Nguy cơ chính |
| --- | --- | --- |
| `byte[]`/immutable byte buffer | Thường có | Memory lớn, mutable data thay đổi |
| `String`/DTO serialize lại | Thường có | Serializer/timestamp/token/signature thay đổi |
| `Path`/`File` cố định | Có thể mở lại | File bị sửa/xóa, permissions, symlink/race |
| `InputStream` đã mở | Không mặc định | Position đã tiến, stream bị đóng |
| `Supplier<InputStream>` mở mới từ file | Có thể | Supplier phải trả stream **mới** mỗi lần |
| Spring `FileSystemResource` | Thường có | Reopen từ path; file có thể đổi |
| Spring `InputStreamResource` | Thường **one-shot** | Được thiết kế cho stream đang mở |
| Reactor `Flux<DataBuffer>` đọc file mỗi subscription | Có thể nếu source cold | File vẫn phải ổn định; cleanup DataBuffer/channel |
| Reactor hot publisher/multicast upload | Thường không | Dữ liệu đã phát trước subscription mới bị mất |
| Socket/camera/pipe/live stream | Không | Nguồn một lần, không seek/rewind |
| Multipart có nhiều parts | Chỉ khi **mọi part** replayable | Một part InputStream có thể phá cả request |

### 5.1. Chỉ gọi `reset()` trên InputStream là chưa đủ

Một số `InputStream` hỗ trợ `mark`/`reset`, nhiều loại không hỗ trợ hoặc có giới hạn buffer/read limit. Không tự giả định:

```java
InputStream source = obtainInputStream();
source.reset(); // Có thể ném IOException hoặc không quay về đầu như mong đợi.
```

Ngay cả khi reset được, concurrency và close lifecycle vẫn phức tạp; một stream object không nên được dùng đồng thời bởi hai attempts. **Mỗi attempt cần body source độc lập**, hoặc một durable upload/session protocol.

### 5.2. File path không bảo đảm file bất biến

Nếu attempt đầu đọc file ở t=0, attempt sau mở lại ở t=10s và file vừa bị thay thế, bytes có thể khác trong khi idempotency key vẫn giữ nguyên. Cần:

- Staging file theo operation ID trong thư mục được bảo vệ.
- Chặn overwrite/rename không kiểm soát trong vòng đời operation.
- Theo dõi size, hash và file identity/version phù hợp.
- Không tin metadata duy nhất như mtime nếu cần integrity mạnh.
- Dùng object storage immutable version hoặc content-addressed staging khi thích hợp.
- Cleanup sau khi nhận confirmed final status; tránh xóa source khi đang còn retry/resume.

### 5.3. Streaming + Content-Length/chunked transfer

Với HTTP/1.1, một client có thể gửi body với `Content-Length` xác định hoặc `Transfer-Encoding: chunked` khi không biết tổng độ dài; HTTP/2 dùng DATA frames theo framing riêng. **Chunked Transfer-Encoding không phải resumable upload**: nó chỉ phân khung dữ liệu trong một HTTP message và không cung cấp offset để tiếp tục sau khi kết nối đứt.

Nếu upstream yêu cầu `Content-Length`, client phải biết size và đảm bảo stream gửi đúng số bytes. Đừng tự đặt Content-Length 100 MiB khi file có thể thay đổi/producer chỉ phát 99 MiB. Với multipart, phần HTTP entity bao gồm boundary/headers/CRLF nên `Content-Length` của **cả request** không chỉ bằng tổng kích thước file parts.

## 6. Ba chiến lược khi cần upload đáng tin

### 6.1. Chiến lược A — Retry nguyên request

Thích hợp khi:

- File/DTO nhỏ đến trung bình hoặc chi phí gửi lại chấp nhận được.
- Nguồn có thể mở lại từ đầu.
- Endpoint PUT idempotent hoặc POST có idempotency key được server hỗ trợ.
- Lỗi thuộc danh sách retryable, deadline và retry budget còn.

Nhược điểm: mỗi attempt có thể truyền lại toàn bộ bytes, gây tải network, CPU hashing và traffic đối tác.

### 6.2. Chiến lược B — Resumable upload theo server protocol

Thích hợp khi:

- File lớn, mạng thiếu ổn định hoặc upload xuyên mạng di động.
- Server hỗ trợ upload session, offsets, parts, checksums và finalize.
- Có API tra cứu confirmed progress sau disconnect.

Client chỉ tiếp tục bytes/parts mà server chưa xác nhận. Phải làm theo **protocol của provider**, không tự thiết kế offset dựa trên số bytes local đã ghi.

### 6.3. Chiến lược C — Ghi durable job rồi upload bất đồng bộ

Thích hợp khi:

- Upload không cần xong trong inbound HTTP request.
- Có thể lưu file vào durable staging/object storage.
- Cần backpressure, retry ngoài thời gian request và quan sát trạng thái.

Ví dụ: API nhận file, trả `202 Accepted` kèm `operationId`; một worker gửi upload ra đối tác, checkpoint trạng thái và xử lý retry/resume. `202` chỉ nghĩa thao tác được chấp nhận, **không phải bằng chứng upload downstream đã hoàn tất**.

### 6.4. So sánh chi phí truyền lại

Giả sử file 1 GiB, hai attempts đầu thất bại sau khi gửi khoảng 800 MiB, attempt thứ ba thành công:

```text
Upload nguyên request:
  attempt 1: ~800 MiB
  attempt 2: ~800 MiB
  attempt 3: 1024 MiB
  tổng truyền: ~2624 MiB, chưa tính overhead

Resumable upload (nếu server xác nhận được offsets):
  dữ liệu duy nhất cần upload: ~1024 MiB
  có thể có một số bytes/chunk gửi lại do ACK mất
```

Resume có thể giảm đáng kể traffic, nhưng session state, checksums, finalize và cleanup phức tạp hơn. Không tự giả định overhead resume bằng zero.

## 7. Thiết kế logical upload operation

Một operation upload nên có identity rõ ràng:

```text
operationId   = up-2026-42
destination   = approved-files-service
method        = POST /v1/uploads
payloadSize   = 838860800 bytes
payloadDigest = sha256:...
contentType   = application/octet-stream
metadata      = { tenantRef, filename, checksum }
idempotencyKey = stable-key-for-up-2026-42
deadline      = monotonic / remaining budget

attempt #1 -> same key, same logical bytes
attempt #2 -> same key, same logical bytes
attempt #3 -> same key, same logical bytes
```

**Không sinh `Idempotency-Key` mới bên trong retry callback.** Một key mới có thể làm server xem là một upload hoàn toàn mới.

### 7.1. Hợp đồng idempotency phía server phải rõ

Cần biết ít nhất:

1. Key áp dụng theo principal, tenant, route và method nào?
2. Cùng key với khác body/digest/metadata được xử lý ra sao?
3. Khi request đầu đang xử lý, request thứ hai cùng key bị chờ, trả 409, hay trả operation status?
4. Server ghi idempotency record và side effect với atomicity nào?
5. Server lưu key bao lâu? Sau retention hết hạn, retry có thể tạo đối tượng mới không?
6. Retry nhận lại response cũ hay một operation ID để polling?
7. Có endpoint đối soát theo key/upload ID/checksum không?
8. Có cơ chế phân biệt staging, committed, processing và failed không?

Nếu không có contract và server đã có thể xử lý request, **không retry POST mù**; trả outcome unknown và đối soát bằng business reference.

### 7.2. Kết quả upload cần phân biệt trạng thái

| Trạng thái logic | Ý nghĩa |
| --- | --- |
| `NOT_STARTED` | Chưa gửi request nào |
| `UPLOADING` | Đang truyền bytes |
| `STAGED` | Server đã nhận/stage, chưa finalize |
| `COMMITTED` | File đã được lưu theo contract |
| `PROCESSING` | Xử lý hậu kỳ đang chạy |
| `COMPLETED` | Workflow nghiệp vụ hoàn thành |
| `FAILED` | Server xác nhận thất bại |
| `UNKNOWN` | Client không xác nhận được kết quả |
| `CANCEL_REQUESTED` | Client yêu cầu hủy, chưa chắc server đã dừng |

Không tự map timeout thành `FAILED` nếu server có thể đã commit, và không map response `202` thành `COMPLETED`.

## 8. JDK HttpClient: byte array, file và stream supplier

JDK HttpClient xây request body qua `HttpRequest.BodyPublisher`. Cách tạo publisher quyết định body có thể được gửi lại hay không, chứ không phải việc request object có bất biến.

### 8.1. Các BodyPublishers phổ biến

| API | Mô hình nguồn | Gợi ý |
| --- | --- | --- |
| `BodyPublishers.ofByteArray(byte[])` | Bytes ở memory | Dữ liệu nhỏ, bảo vệ immutable snapshot |
| `BodyPublishers.ofString(String)` | Chuỗi được mã hóa thành bytes | DTO nhỏ, JSON cố định |
| `BodyPublishers.ofFile(Path)` | Đọc file path | File lớn đã staging và bảo đảm không bị thay đổi |
| `BodyPublishers.ofInputStream(Supplier<InputStream>)` | Mỗi lần cần body gọi supplier lấy stream | Supplier phải trả **stream mới**, không reuse |
| `BodyPublishers.fromPublisher(Publisher<ByteBuffer>)` | Reactive publisher do ứng dụng cung cấp | Replay phụ thuộc **publisher thực tế** |
| `BodyPublishers.noBody()` | Không có payload | Không áp dụng với upload có dữ liệu |

Đối với `ofFile` và `ofInputStream`, **streaming** không cần buffer toàn bộ file trong memory. Khi phát lại request, phải bảo đảm source tồn tại, cùng bytes, và body publisher/stream có hợp đồng repeatability thích hợp.

### 8.2. Upload bằng file path cố định

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public final class JdkFileUploadClient {
    private final HttpClient client;
    private final URI target;

    public JdkFileUploadClient(HttpClient client, URI target) {
        this.client = client;
        this.target = target;
    }

    public HttpResponse<String> uploadOnce(
            Path stagedFile, String operationKey)
            throws IOException, InterruptedException {

        if (!Files.isRegularFile(stagedFile)
                || !Files.isReadable(stagedFile)) {
            throw new IOException("Upload source is unavailable");
        }

        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(15))
                .header("Content-Type", "application/octet-stream")
                .header("Idempotency-Key", operationKey)
                .POST(HttpRequest.BodyPublishers.ofFile(stagedFile))
                .build();

        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    }
}
```

Ví dụ này gửi **một attempt**. Nó chưa tự retry và chưa bảo đảm idempotency: server phải thực thi key. File phải được cố định trước khi gọi; `Files.isRegularFile(...)` là bước preflight nhưng **không loại bỏ TOCTOU race** giữa kiểm tra và đọc file.

**Không đặt file path do người dùng đưa vào thẳng filesystem mà không kiểm tra.** Staging path cần có owner, giới hạn kích thước, quyền truy cập, kiểm soát symlink/path traversal và cleanup sau finalize.

### 8.3. Supplier<InputStream> phải mở nguồn mới

**Sai** — một stream bị tái sử dụng:

```java
InputStream alreadyOpen = Files.newInputStream(stagedFile);

// Sai: mỗi lần supplier bị gọi đều trả về cùng object đã đọc dở.
HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(
                () -> alreadyOpen);
```

Sau lần gửi đầu, vị trí đọc có thể ở EOF hoặc stream đã bị đóng. Một retry hoặc authentication follow-up có thể nhận body thiếu.

**Đúng** — mở lại file trong supplier:

```java
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(stagedFile);
            } catch (java.io.IOException ex) {
                throw new UncheckedIOException(
                        "Cannot reopen upload source", ex);
            }
        });
```

Đặt supplier trong request body publisher cho phép JDK mở một stream mới khi cần một subscription/attempt. Việc JDK gọi supplier bao nhiêu lần còn tùy send, re-send, protocol và transport. Vì vậy:

- Không gắn side effects không idempotent vào supplier.
- Không dùng supplier trả cùng object hoặc bytes thay đổi.
- Không phụ thuộc số lần supplier được gọi bằng đúng số HTTP attempts.
- Đảm bảo mỗi stream do supplier tạo có lifecycle/close đúng theo contract của BodyPublisher.
- Theo dõi lỗi mở file riêng với lỗi network; một source đã biến mất không phải transient HTTP failure.

### 8.4. API byte array cho file nhỏ

```java
byte[] fixedBytes = Files.readAllBytes(stagedFile);

HttpRequest request = HttpRequest.newBuilder(target)
        .header("Content-Type", "application/octet-stream")
        .header("Idempotency-Key", operationKey)
        .POST(HttpRequest.BodyPublishers.ofByteArray(fixedBytes))
        .build();
```

`readAllBytes` giữ trọn payload trong heap; chỉ dùng khi kích thước nhỏ, đã giới hạn và memory budget cho phép. Không đọc file 10 GiB vào `byte[]` để giải quyết retry. Nếu sử dụng byte array, giữ nó immutable trong logic; không sửa bytes khi concurrent attempts đang dùng.

## 9. JDK HttpClient: vòng retry có giới hạn và outcome unknown

Ví dụ chỉ retry response `429`/`503` của một POST **khi provider bảo đảm deduplication theo key**, body file không đổi, retry budget/deadline đủ và không có retry ở tầng dưới làm nhân attempts.

### 9.1. Xây request mới theo từng attempt

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class BoundedUploadRetry {
    private final HttpClient client;
    private final URI target;

    public BoundedUploadRetry(HttpClient client, URI target) {
        this.client = client;
        this.target = target;
    }

    public HttpResponse<String> upload(
            Path immutableStagedFile,
            String fixedOperationKey)
            throws IOException, InterruptedException {

        final int maxAttempts = 3;  // Gồm cả lần đầu.

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // BodyPublisher mới; file vẫn là cùng snapshot nội dung.
            HttpRequest request = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofSeconds(6))
                    .header("Content-Type",
                            "application/octet-stream")
                    .header("Idempotency-Key", fixedOperationKey)
                    .POST(HttpRequest.BodyPublishers.ofFile(
                            immutableStagedFile))
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
            int status = response.statusCode();

            if (status >= 200 && status < 300) {
                return response;
            }

            boolean retryableStatus = status == 429
                    || status == 503;
            if (!retryableStatus || attempt == maxAttempts) {
                return response;
            }

            long maxBackoffMs = Math.min(
                    1000L, 100L << (attempt - 1));
            long jitterMs = ThreadLocalRandom.current()
                    .nextLong(maxBackoffMs + 1);
            Thread.sleep(jitterMs);
        }

        throw new IllegalStateException("Unreachable");
    }
}
```

**Quan trọng:** đây là ví dụ vòng lặp HTTP status cho việc học, **chưa production-ready**:

- Không xử lý `Retry-After`; production phải tôn trọng delta-seconds/HTTP-date, retry budget và remaining deadline.
- Không tự retry `IOException` vì write/read/reset exception có thể là **outcome unknown**.
- `HttpRequest.timeout` ở đây là giới hạn cho từng attempt, **không phải** toàn logical upload.
- `Thread.sleep` giữ worker; không được dùng vòng lặp blocking trên Reactor event-loop.
- Nếu API tạo resource chỉ hỗ trợ POST không idempotent, **không dùng ví dụ** dù đã gắn header.
- Error response body cần được giới hạn; response rất lớn không nên `ofString` không giới hạn.
- Tránh retry 429/503 khi content đã commit nhưng provider không thực thi idempotency contract.

### 9.2. Vì sao không có `catch(IOException) -> retry`?

`IOException` có thể chỉ DNS tạm thời, TCP failure trước gửi, lỗi mở source, TLS config, reset giữa file, timeout đọc response, hoặc server/proxy đã xử lý nhưng trả response không thành công. Không có một boolean `isRetryable(IOException)` đúng cho mọi trường hợp.

Một production classifier nên nhận thêm:

```java
enum UploadProcessingState {
    DEFINITELY_NOT_SENT,
    RESPONSE_RECEIVED,
    OUTCOME_UNKNOWN
}

record UploadRetryContext(
        String operationId,
        String idempotencyKey,
        boolean bodyReplayable,
        boolean serverDeduplicatesKey,
        UploadProcessingState processingState,
        int attemptsUsed,
        Duration remainingBudget) {}
```

Khi `OUTCOME_UNKNOWN` và server **không** deduplicate, không phát lại POST; chuyển sang operation status lookup/reconciliation. Khi có idempotency contract, retry vẫn phải giữ same payload/key, giới hạn attempts và xem retention window.

### 9.3. Cancellation của `sendAsync`

`HttpClient.sendAsync(...)` trả `CompletableFuture<HttpResponse<T>>`. Khi tổng deadline hết, caller có thể gọi `cancel(true)` để **yêu cầu** hủy HTTP exchange. Nhưng:

- Cancellation phía client có thể xảy ra sau khi server đã nhận đầy đủ upload.
- Đã gửi một phần body không bảo đảm đã được persist.
- `CompletableFuture.cancel(true)` không phải lệnh rollback server.
- Với nhiều futures được fan-out, chỉ cancel future tổng hợp không tự hủy các futures con; phải giữ handles và cancel rõ ràng.

Nên quan sát request bytes, subscription/future state, server operation ID và outcome unknown riêng.

## 10. Spring RestClient: Resource và request factory

`RestClient` là Spring HTTP facade. Việc upload có buffer hay stream, source có thể phát lại không, tự follow redirect và timeout semantics ra sao còn phụ thuộc `ClientHttpRequestFactory`: JDK, Apache HC5 hoặc factory khác.

### 10.1. FileSystemResource để gửi file nguyên body

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestClientFileGateway {
    private final RestClient client;

    public RestClientFileGateway(RestClient client) {
        this.client = client;
    }

    public UploadReceipt upload(Path stagedFile, String key) {
        FileSystemResource file =
                new FileSystemResource(stagedFile);

        return client.post()
                .uri("/v1/uploads")
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .header("Idempotency-Key", key)
                .body(file)
                .retrieve()
                .body(UploadReceipt.class);
    }
}
```

`UploadReceipt` là DTO ứng dụng. FileSystemResource có thể mở lại stream từ path, không giữ một `InputStream` đã tiêu thụ. Nhưng **không tự kết luận nó bảo đảm zero-copy hoặc hoàn toàn không buffer**: kiểm tra converter, request factory, Spring version và connector bằng integration test với file lớn.

### 10.2. Không dùng InputStreamResource one-shot cho retry

Phản mẫu:

```java
InputStream stream = Files.newInputStream(stagedFile);
InputStreamResource oneShot = new InputStreamResource(stream);

// Nếu HTTP retry hoặc application retry gửi lại resource,
// lần tiếp theo có thể không còn nội dung hợp lệ.
restClient.post()
        .uri("/v1/uploads")
        .body(oneShot)
        .retrieve()
        .toBodilessEntity();
```

`InputStreamResource` bọc một stream đang mở; một số converter có hành vi đặc biệt về content length và resource openness. Không cố gọi `contentLength()` hoặc tái sử dụng resource này để đoán repeatability. Nếu source là file staging, dùng `FileSystemResource` hoặc API source factory có thể mở lại; nếu source live không thể replay, **đánh dấu one-shot và cấm retry tự động**.

### 10.3. Multipart với FileSystemResource

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> parts =
        new LinkedMultiValueMap<>();
parts.add("file", new FileSystemResource(stagedFile));
parts.add("purpose", "compliance-report");

UploadReceipt receipt = restClient.post()
        .uri("/v1/report-attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .header("Idempotency-Key", fixedKey)
        .body(parts)
        .retrieve()
        .body(UploadReceipt.class);
```

Multipart metadata/boundary có thể được tạo lại khi serialize. Hai attempts có thể chứa **cùng file bytes và fields** nhưng raw HTTP body khác vì boundary thay đổi. Nếu server idempotency dựa trên byte-for-byte hash của **cả multipart encoding**, phải hiểu contract và làm cho payload canonical/stable theo yêu cầu; tốt hơn nếu server tính semantic digest từ file/fields.

**Không chia sẻ một multipart map chứa stream đã mở giữa attempts.** Chỉ dùng nguồn của từng part có thể mở lại. Nếu một part là live stream, toàn bộ multipart request có thể không replayable.

### 10.4. Redirect và retry tiềm ẩn từ request factory

Một transport có thể thực hiện follow-up vì redirect/authentication/recovered connection ngoài application retry loop. Với POST/multipart:

- `307/308` có ngữ nghĩa giữ method/body cho redirect (khi follow được phép); chúng có thể đòi body replayable.
- `301/302/303` có hành vi chuyển method tùy client/spec; không tự tin là upload giữ nguyên semantics.
- Không gửi `Authorization` hoặc `Idempotency-Key` nhạy cảm tới origin chưa duyệt qua redirect.
- Chính sách egress/URI phải kiểm tra mỗi target; mặc định tắt redirect cho upload khi không cần.
- Kiểm thử request count thực qua mock server, không chỉ số lần gọi `RestClient`.

## 11. Spring WebClient: mỗi subscription phải có body source hợp lệ

WebClient trả publisher lạnh cho HTTP exchange thông thường. Khi kết quả được subscribe, request mới được thực hiện. `retryWhen` thường **resubscribe** vào nguồn, có thể tạo HTTP attempt tiếp theo.

### 11.1. FileSystemResource + Mono.defer

```java
import java.nio.file.Path;
import java.time.Duration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class ReactiveUploadGateway {
    private final WebClient client;

    public ReactiveUploadGateway(WebClient client) {
        this.client = client;
    }

    public Mono<String> uploadReport(
            Path immutableStagedFile, String operationKey) {
        Mono<String> attempt = Mono.defer(() ->
                client.post()
                        .uri("/v1/uploads")
                        .header("Idempotency-Key", operationKey)
                        .contentType(
                                MediaType.APPLICATION_OCTET_STREAM)
                        .body(BodyInserters.fromResource(
                                new FileSystemResource(
                                        immutableStagedFile)))
                        .retrieve()
                        .bodyToMono(String.class));

        return attempt
                .retryWhen(Retry.backoff(
                                2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(error ->
                                error instanceof WebClientResponseException ex
                                && (ex.getStatusCode().value() == 429
                                    || ex.getStatusCode().value() == 503)))
                .timeout(Duration.ofSeconds(12));
    }
}
```

Trong ví dụ:

- `Mono.defer` tạo lại request spec và `FileSystemResource` cho mỗi subscription/attempt.
- `retryWhen` chỉ retry HTTP response 429/503, tối đa **hai retries sau initial attempt** (tối đa ba attempts).
- `timeout` ở ngoài retry giới hạn **thời gian toàn chuỗi publisher** trong ví dụ.
- File phải immutable xuyên operation, key phải ổn định và **server bắt buộc có deduplication contract** cho POST; nếu không, không bật retry này.
- Không retry tự động write timeout/response reset vì ví dụ không thể phân loại outcome.
- Chưa parse `Retry-After`; production phải phối hợp header với backoff, deadline và rate control.
- Chưa cấu hình connect/response timeout, pooling và body size limits trên `ClientHttpConnector`.

Ví dụ không gọi `block()` hoặc `subscribe()` trong gateway. Spring WebFlux controller có thể return `Mono` để framework quản lý lifecycle.

### 11.2. `Mono.defer` không thần kỳ biến one-shot thành replayable

Phản mẫu:

```java
InputStream alreadyOpen = Files.newInputStream(stagedFile);

Mono<String> request = Mono.defer(() ->
        webClient.post()
                .uri("/v1/uploads")
                .body(BodyInserters.fromResource(
                        new InputStreamResource(alreadyOpen)))
                .retrieve()
                .bodyToMono(String.class));
```

`Mono.defer` tạo lại request spec, nhưng mỗi lần vẫn dùng **cùng InputStream**. Nguồn bytes không replayable. Không thêm `retryWhen` để “thử lại” và mong stream tự quay về đầu.

### 11.3. Cold Flux<DataBuffer> có thể mở file mỗi subscription

Khi cần kiểm soát chunk size, một nguồn đọc từ file theo từng `DataBuffer`:

```java
import java.nio.file.Path;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<DataBuffer> fileBytes = Flux.defer(() ->
        DataBufferUtils.read(
                stagedFile,
                new DefaultDataBufferFactory(),
                64 * 1024));

Mono<String> upload = Mono.defer(() ->
        webClient.put()
                .uri("/v1/files/{id}", fileId)
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(BodyInserters.fromDataBuffers(fileBytes))
                .retrieve()
                .bodyToMono(String.class));
```

`DataBufferUtils.read(Path, DataBufferFactory, int)` mở luồng đọc file theo subscription, đóng resources theo termination/cancellation contract của utility; cách transfer/release buffers còn phụ thuộc sink/connector. Các `DataBuffer` bị discard/không transfer phải được release theo rules của Spring; không tự `cache()` hoặc chia sẻ Netty pooled buffers qua nhiều subscriptions.

**Quan trọng:** cold Flux chỉ giúp **tạo lại quá trình đọc**, không bảo đảm file contents giữ nguyên. Với HTTP retry phải giữ stable snapshot và có deduplication theo ngữ nghĩa.

### 11.4. Vì sao hot stream và processor dùng một lần không retry được?

```java
// Nguồn chỉ phát dữ liệu khi thiết bị tạo ra; dữ liệu cũ không phát lại.
Flux<DataBuffer> liveSource = receiveFromLiveSensor();

Mono<String> upload = webClient.post()
        .uri("/v1/live-stream")
        .body(BodyInserters.fromDataBuffers(liveSource))
        .retrieve()
        .bodyToMono(String.class);
```

Nếu subscription bị cancel hoặc transport reset, một subscription mới có thể chỉ thấy **phần dữ liệu tương lai**, mất dữ liệu quá khứ. `retryWhen` với hot publisher không thể khôi phục các bytes đã phát. Nếu nghiệp vụ yêu cầu không mất dữ liệu, producer phải lưu vào durable log/file/object storage có sequence/checkpoint trước khi gửi.

### 11.5. Multipart WebClient

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

Mono<String> sendMultipart = Mono.defer(() ->
        webClient.post()
                .uri("/v1/attachments")
                .header("Idempotency-Key", operationKey)
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(BodyInserters.fromMultipartData(
                        "file", new FileSystemResource(stagedFile)))
                .retrieve()
                .bodyToMono(String.class));
```

Trong request multipart, phải xác minh tất cả parts (files, JSON, streamed parts) có thể tái tạo. Boundary có thể khác giữa attempts; server/client có thể cần checksum của **file bytes** thay vì hash raw multipart entity.

### 11.6. Response bị cancel không chứng minh upload rollback

Nếu outer `Mono.timeout(...)` kích hoạt:

- Reactor cancel upstream subscription.
- Connector có thể hủy HTTP exchange, close connection hoặc giải phóng buffers.
- Server vẫn có thể đã nhận/commit file.
- Các retries/callbacks ngoài publisher nếu đã tự `subscribe()` có thể tiếp tục chạy và trở thành orphan work.

Không dùng việc nhận `TimeoutException` làm tín hiệu sinh operation key mới. Kết quả cần được ghi là outcome unknown khi server có khả năng đã xử lý.

## 12. Apache HttpClient 5 và OkHttp: repeatability là thuộc tính của entity/body

Đối với thư viện khác JDK/Spring, nguyên tắc vẫn giống nhau: **body publisher/entity phải tạo lại được bytes**, và operation phải retry an toàn.

### 12.1. Apache HttpClient 5

Trong Apache HC5, các request entities có thuộc tính repeatability:

- File-based entity thường có thể mở lại file theo contract của entity/transport.
- `InputStreamEntity` trên một stream đã mở thường **không repeatable**.
- Một implementation custom entity có thể khai báo isRepeatable theo logic của nó.

Khi cấu hình automatic retries trong HC5, kiểm tra handler/entity class/HC5 version:

1. Entity có `isRepeatable()` đúng với bytes thực hay không?
2. Request có đã bắt đầu gửi/được server chấp nhận trước reset hay chưa?
3. Client có retry dù request là POST non-idempotent không?
4. Redirect/authentication retries có tạo follow-up ngoài vòng application retry không?
5. Response entity được consume/close để connection manager tái sử dụng đúng không?

Không ép `isRepeatable() = true` cho entity one-shot chỉ để qua retry filter; việc đó tạo body rỗng/thiếu thay vì khắc phục lỗi.

### 12.2. OkHttp

Trong OkHttp (tùy version) `RequestBody.isOneShot()` giúp client biết một body không thể tự phát lại sau khi truyền. Một custom body streaming từ live InputStream nên biểu thị đúng bản chất one-shot thay vì để mặc định có thể retry.

Điểm cần nhớ:

- **Một `Call` chỉ execute/enqueue một lần**; để gửi attempt mới, tạo `Call` mới bằng `OkHttpClient.newCall(request)` theo contract.
- Một `RequestBody` đọc file ổn định có thể được tạo lại; một body đọc từ stream đã mở thì không.
- OkHttp có thể tự thực hiện follow-up/connection recovery theo settings; kiểm thử số HTTP requests thật.
- `retryOnConnectionFailure` và `isOneShot` không thay idempotency key.
- HTTP response phải được đóng; leak response body làm cạn connection pool.
- Authenticator/redirect follow-ups không được chuyển credential sang origin không được phép.

Không đánh đồng `isOneShot() == false` với “retry operation an toàn”. Nó chỉ nói về phía nguồn bytes/body, không nói POST có side effect hay không.

## 13. Multipart: phát lại body và các trường hợp khó

Một multipart request thường có nhiều phần:

```http
POST /v1/attachments HTTP/1.1
Content-Type: multipart/form-data; boundary=BOUNDARY123
Idempotency-Key: op-42

--BOUNDARY123
Content-Disposition: form-data; name="document"; filename="report.csv"
Content-Type: text/csv

<file bytes>
--BOUNDARY123
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"category":"report"}
--BOUNDARY123--
```

**Để replay multipart an toàn**, cần:

- Từng file part có nguồn mở lại được; không dùng stream đã đọc một lần.
- JSON/metadata fields ổn định theo logical upload operation.
- Filename được sanitize, không đưa path tuyệt đối của local filesystem lên server.
- Content type được kiểm tra theo hợp đồng; không tin chỉ từ file extension.
- Multipart boundary và CRLF được serializer tạo chính xác, không tự nối chuỗi thủ công nếu không cần.
- Không hardcode toàn entity Content-Length bằng file length.
- Nếu server kiểm tra digest của toàn request, hiểu liệu boundary thay đổi có gây mismatch.
- Checksum của từng part/file có thể độc lập với multipart serialization.
- Mọi temporary resources/file handles được đóng trên complete/error/cancel.
- Retry chỉ khi server deduplicates operation hoặc endpoint idempotent theo contract.

### 13.1. Một part one-shot làm cả multipart không replayable

Ví dụ multipart gồm file từ `Path` và part ảnh từ live camera `InputStream`. File có thể mở lại nhưng camera không. Retry toàn multipart **không thể tái tạo request ban đầu**. Cần staging camera stream trước hoặc chuyển sang một upload session protocol.

### 13.2. Upload lớn qua multipart không đồng nghĩa multipart API của cloud storage

`multipart/form-data` là định dạng **một HTTP entity** với nhiều parts. “Multipart upload” của object storage có thể là **nhiều HTTP operations** theo upload ID, part number, checksum và finalize manifest. Chúng là hai khái niệm khác nhau.

Để resume, bạn cần upload session/chunk protocol của provider; một `multipart/form-data` request lớn không tự cho phép resume giữa chừng.

## 14. Resumable upload: offset và ACK do server quyết định

Với file lớn hoặc mạng thường xuyên mất kết nối, cơ chế retry nguyên request có thể tốn nhiều băng thông. Một resumable protocol cho phép hỏi server đã xác nhận tới đâu rồi gửi tiếp.

### 14.1. Mô hình session

```mermaid
sequenceDiagram
    participant C as Upload client
    participant S as Upload server
    C->>S: Create session (size, metadata, key)
    S-->>C: Upload ID + offset=0
    C->>S: Upload bytes [0..chunk A)
    S-->>C: ACK confirmed offset=A
    C->>S: Upload bytes [A..chunk B)
    Note over C,S: Connection reset; client không biết chunk B đã lưu chưa
    C->>S: Query session offset
    S-->>C: Confirmed offset=B
    C->>S: Upload bytes [B..end)
    S-->>C: ACK offset=total
    C->>S: Finalize / commit (nếu protocol yêu cầu)
    S-->>C: Final resource ID / accepted operation ID
```

Trong sơ đồ, offset B do **server** trả về sau khi client query; không lấy từ bộ đếm bytes đã `write` lên socket. Server có thể đã lưu nhiều hoặc ít hơn client nghĩ.

### 14.2. Một protocol cụ thể: ý tưởng kiểu tus

Một số provider hỗ trợ [tus resumable upload protocol](https://tus.io/protocols/resumable-upload). Ví dụ thông điệp **minh họa cho tus 1.0.0** (chi tiết creation/finalization/extension phụ thuộc server):

```http
POST /files HTTP/1.1
Tus-Resumable: 1.0.0
Upload-Length: 1000000

HTTP/1.1 201 Created
Location: /files/upload-42
```

Khi cần tra cứu progress:

```http
HEAD /files/upload-42 HTTP/1.1
Tus-Resumable: 1.0.0

HTTP/1.1 200 OK
Upload-Offset: 655360
Upload-Length: 1000000
```

Gửi phần còn thiếu tại **offset server đã xác nhận**:

```http
PATCH /files/upload-42 HTTP/1.1
Tus-Resumable: 1.0.0
Upload-Offset: 655360
Content-Type: application/offset+octet-stream

<bytes từ offset 655360>

HTTP/1.1 204 No Content
Upload-Offset: 1000000
```

Đây **không phải** cú pháp bắt buộc cho mọi API upload. Một số đối tác có protocol độc quyền với `Content-Range`, một số dùng multipart upload/session IDs, và các phiên bản/extension của tus có quy tắc riêng. Chỉ dùng headers/status/offset theo tài liệu server đã ký hợp đồng.

### 14.3. Offset mismatch là vấn đề consistency

Nếu client gửi offset 655360 nhưng server đã lưu đến 786432, server có thể trả conflict theo protocol. Không tự gửi lại chunk cũ mà giả định server sẽ bỏ qua. Quy trình:

1. Dừng gửi bytes.
2. Query session state/confirmed offset.
3. Xác minh operation ID, file size/digest và session validity.
4. Seek tới vị trí server xác nhận trên **bản file immutable**.
5. Tiếp tục nếu protocol cho phép và deadline còn.
6. Nếu server đã finalize, tra cứu final resource thay vì bắt đầu upload mới.

### 14.4. Chunk-level retry và integrity

Nếu server nhận từng chunk có identifier:

- Gắn `uploadId` và `chunkIndex` hoặc `offset` theo contract.
- Gửi cùng bytes và cùng checksum cho cùng chunk khi retry.
- Server phải xử lý duplicate chunk một cách idempotent.
- Đảm bảo chunks không bị lắp sai thứ tự, thiếu hoặc trùng.
- Xác minh final file digest/length khi complete.
- Đừng coi ACK của một chunk là toàn bộ file đã commit.

Một chunk checksum giúp phát hiện corruption của chunk; một **whole-file checksum** bảo đảm file cuối cùng đúng nội dung kỳ vọng.

### 14.5. Cloud object storage multipart API

Ở những provider như S3-compatible storage, một flow thường gồm tạo multipart upload, upload từng part, theo dõi part number/ID, rồi complete với manifest. Nhưng:

- Cấu trúc headers/status/ETag/checksum phụ thuộc provider và version.
- `ETag` không được mặc định coi là MD5 của toàn object, đặc biệt với multipart/encryption.
- Upload cùng part number có thể thay thế version cũ tùy protocol; phải kiểm tra hợp đồng.
- Nếu complete response bị mất, cần HEAD/status lookup object hoặc operation trước khi complete lại.
- Abandoned sessions/parts có thể phát sinh phí và cần garbage collection/lifecycle rule.

Không dùng quy tắc chung của HTTP multipart/form-data để suy ra semantics của object storage multipart API.

## 15. Integrity: checksum, size và file snapshot

Retry upload không chỉ là “body gửi được lần nữa” mà còn là **đúng body cần gửi**.

### 15.1. Chốt snapshot trước khi upload

Một workflow an toàn:

```text
Receive original upload
  -> validate size/type/tenant quota
  -> write to durable staged file/object version
  -> close writer; seal immutable content
  -> compute SHA-256 + size
  -> create operationId/idempotencyKey
  -> perform network attempts or resumable session
  -> verify server ACK/final digest
  -> mark COMPLETED
  -> cleanup staged data by retention policy
```

Không vừa cho thread A ghi file vừa cho thread B retry đọc cùng file nếu protocol yêu cầu immutable bytes. Đối với nguồn live không thể lưu toàn bộ, phải chấp nhận contract “không retry” hoặc thiết kế durable segmented log.

### 15.2. SHA-256 trên file được staging

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path path) throws IOException {
    try {
        MessageDigest digest =
                MessageDigest.getInstance("SHA-256");

        try (InputStream in = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                digest.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException(
                "SHA-256 unavailable in runtime", ex);
    }
}
```

Ví dụ đọc theo khối, không đưa toàn file vào heap. Tính digest một lần từ staging và giữ snapshot bất biến. Nếu cần xác minh trước mỗi attempt do nguồn có thể thay đổi, phải tính chi phí đọc lại rất lớn và tránh race giữa digest/reopen; giải pháp tốt hơn là versioned immutable storage.

### 15.3. Checksum header phải theo contract của provider

Có thể gửi digest/size bằng metadata, request headers hoặc session creation payload, nhưng tên header và encoding (hex/base64), phạm vi hash (raw file, transformed bytes, multipart entity) **khác nhau theo API**.

Không tự gắn một `Content-MD5` hoặc `ETag` và coi là xác minh SHA-256. Hãy:

1. Chọn thuật toán được provider hỗ trợ.
2. Xác định hash tính trên **bytes nào**.
3. Gửi đúng encoding/metadata.
4. Kiểm tra response/checksum server hoặc query final object.
5. Không chấp nhận size/hash mismatch chỉ vì status là 200/201.

### 15.4. TOCTOU, symlink và path traversal

Nếu upload source path do user chọn, một file có thể bị thay thế giữa lần validate và lần mở lại. Nên:

- Copy/stream vào staging directory chỉ ứng dụng có quyền ghi.
- Chuẩn hóa tên logic tách khỏi đường dẫn filesystem.
- Không tin `filename` của multipart để tạo target path tùy ý.
- Giới hạn owner/permissions, không follow symlink không mong muốn.
- Thực hiện kiểm tra content type dựa trên content/contract, không chỉ extension.
- Có quota/disk watermarks, virus scanning nếu dữ liệu không tin cậy.

**Idempotency key + file path bị thay đổi** là một tổ hợp nguy hiểm: cùng key nhưng bytes khác tạo conflict và làm khó đối soát.

## 16. Retry budget, backoff và thời hạn toàn upload

### 16.1. Ba giới hạn độc lập

Một upload retry policy nên giới hạn:

- **Số attempts:** gồm lần đầu + retries, ví dụ tối đa 3 attempts.
- **Tổng thời gian:** deadline của logical upload, tính cả chờ queue, network, backoff, token refresh, kiểm tra status và finalize.
- **Tổng tải/bandwidth:** số bytes có thể gửi lại và retry budget cho cả service/partner.

Nếu upload 10 GiB và phải gửi lại toàn bộ sau mỗi reset, một cấu hình 5 attempts có thể làm tăng network traffic lên nhiều lần. Thực tế cần kết hợp **resumable protocol và rate/concurrency controls**.

### 16.2. Exponential backoff và jitter

Một công thức:

\[
cap_n = \min(D_{max}, D_{base}\,2^{n-1})
\]

\[
delay_n \sim Uniform(0, cap_n)
\]

Với `D_base = 250 ms`, `D_max = 4 s`:

| Retry lần thứ | Backoff cap | Khoảng full jitter |
| ---: | ---: | --- |
| 1 | 250 ms | 0–250 ms |
| 2 | 500 ms | 0–500 ms |
| 3 | 1.000 ms | 0–1.000 ms |
| 4 | 2.000 ms | 0–2.000 ms |
| 5+ | 4.000 ms | 0–4.000 ms |

Jitter giảm hiện tượng các clients cùng retry lúc upstream hồi phục. Với 429/503 có `Retry-After`, phải tôn trọng thời gian server yêu cầu theo policy, không retry sớm hơn chỉ vì local backoff ngắn.

### 16.3. Retry-After không mặc định đủ thời gian

Header `Retry-After` có thể là delta-seconds hoặc HTTP-date. Nếu server yêu cầu chờ 30 giây nhưng inbound request còn deadline 3 giây:

- **Không ngủ 30 giây** rồi retry trong operation đã hết SLA.
- Không bỏ qua Retry-After để retry sau 100 ms.
- Trả trạng thái rate-limited/accepted job phù hợp và có thể tiếp tục bằng durable background workflow nếu nghiệp vụ cho phép.
- Không tạo một async retry orphan chạy sau khi caller đã cancel, trừ khi workflow đó được sở hữu/ghi durable.

### 16.4. Đồng hồ deadline đơn điệu trong JVM

```java
import java.time.Duration;

public final class UploadDeadline {
    private final long beginNanos = System.nanoTime();
    private final long budgetNanos;

    public UploadDeadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget <= 0");
        }
        this.budgetNanos = budget.toNanos();
    }

    public Duration remainingOrZero() {
        long left = budgetNanos -
                (System.nanoTime() - beginNanos);
        return left <= 0
                ? Duration.ZERO
                : Duration.ofNanos(left);
    }
}
```

`System.nanoTime()` dùng để đo elapsed time trong cùng process, **không gửi trực tiếp qua mạng**. Production cần giới hạn `Duration` tránh overflow, chuyển remaining budget giữa các services theo giao thức rõ ràng và xử lý clock skew nếu dùng absolute wall-clock deadline.

### 16.5. Ước lượng bandwidth budget

Trước khi retry, cân nhắc:

- File size còn lại hoặc toàn file phải phát lại.
- Throughput quan sát được và p95/p99.
- Thời gian handshake, proxy/pool lease, checksum/finalize.
- Retry-After + backoff.
- Tổng concurrent uploads và giới hạn băng thông tenant/provider.

Nếu file 5 GiB, throughput thực 20 MiB/s thì chỉ riêng truyền đầy đủ mất xấp xỉ 256 giây. Một deadline 5 giây cho upload sync rõ ràng không phù hợp. Chuyển sang durable/background/resumable flow thay vì tăng số retries.

## 17. HTTP/2, proxy, 100 Continue và redirect không cứu được body one-shot

### 17.1. Expect: 100-continue

Một HTTP client có thể hỗ trợ `Expect: 100-continue` để chờ server đồng ý nhận body trước khi gửi lượng dữ liệu lớn. Điều này có thể giúp tránh upload khi server từ chối sớm vì authentication/size, **nhưng không phải cam kết server chưa xử lý khi kết nối đứt**.

Ở JDK HttpClient:

```java
HttpRequest request = HttpRequest.newBuilder(target)
        .expectContinue(true)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(stagedFile))
        .build();
```

Proxy/gateway và server có thể xử lý interim responses theo các cách khác nhau; hãy kiểm thử với stack thực. Nếu body đã bắt đầu gửi, cần trạng thái xử lý như phần 3.

### 17.2. HTTP/2 stream reset

HTTP/2 multiplexes nhiều streams trên một connection. Một stream reset/cancel không đồng nghĩa toàn connection đóng, nhưng server có thể đã đọc data frames và commit side effect trước khi client nhìn thấy lỗi.

Không kết luận “RST_STREAM nghĩa server chưa nhận POST”. Đặc biệt với upload qua proxy/CDN, application layer có thể đã hoàn tất việc nhận dữ liệu ở một tầng khác.

### 17.3. Redirect 307/308 và body repeatability

Redirect 307/308 được thiết kế giữ method khi chuyển sang URI mới. Một client có thể cần gửi lại body lên URL đích, điều không thể nếu body one-shot.

Với upload cần bảo mật:

- Tắt automatic redirect khi không có contract cho phép.
- Validate lại scheme/host/port/IP ở mỗi hop và chống SSRF.
- Không forward Bearer token/secret/idempotency key sang origin không được duyệt.
- Không chuyển HTTPS→HTTP.
- Giữ cùng deadline; không reset timeout khi sang target mới.
- Cân nhắc liệu redirect có tạo hai endpoints chấp nhận side effect không.

**HTTP 308 Permanent Redirect** không được mặc định hiểu là “resume upload”; một số protocol/provider dùng các status/headers riêng cho upload session. Phải tuân thủ contract server thay vì suy từ số status.

### 17.4. Proxy buffering và outcome unknown

Proxy có thể:

1. Nhận toàn bộ request body từ client.
2. Buffer một phần hoặc toàn bộ.
3. Forward lên origin sau đó.
4. Đứt kết nối với client trước khi origin trả response.

Client thấy lỗi sau khi gửi đủ bytes nhưng không biết origin đã commit hay chưa. Ngược lại, client gửi chưa đủ bytes tới proxy nhưng origin có thể đã nhận/đang xử lý theo streaming semantics. **Không suy server state từ progress bar của client**.

## 18. Cancellation, backpressure và cleanup

### 18.1. Khi caller hủy giữa upload

Trong WebClient:

```java
Mono<String> operation = uploadGateway.uploadReport(
        stagedFile, operationKey);

Mono<String> monitored = operation.doFinally(signal -> {
    // SignalType.CANCEL: subscription bị hủy ở phía client.
    // Chỉ ghi metrics/cleanup; không kết luận server rollback.
    recordUploadSignal(signal);
});
```

Nếu outer `Mono.timeout` hết hạn, nó cancel upstream. Reactor Netty có thể đóng/hủy exchange và giải phóng buffers; server vẫn có thể tiếp tục xử lý. Đừng tự `subscribe()` một upload trong service rồi trả Mono khác cho controller; orphan subscription sẽ không nhận cancellation từ caller.

### 18.2. Backpressure giúp tránh buffer không kiểm soát

Streaming upload nên đọc từ disk/source theo khả năng network/connector tiêu thụ:

- Không `Files.readAllBytes` với file multi-GiB.
- Không `collectList()` toàn bộ `DataBuffer` trước khi gửi.
- Không dùng `Flux.create` phát nhanh không kiểm soát vào hàng đợi vô hạn.
- Dùng `DataBufferUtils.read`/file resource hoặc stream publisher hỗ trợ backpressure.
- Giới hạn số upload đồng thời theo disk IOPS, network bandwidth và pool.
- Đo buffering và memory sử dụng thực, không chỉ heap Java nếu dùng Netty direct memory.

Backpressure **không tự giải quyết idempotency** hoặc cho phép rewind nguồn live đã phát.

### 18.3. Resource lifecycle theo nhánh thành công/lỗi/cancel

| Resource | Complete | Error/timeout | Cancel |
| --- | --- | --- | --- |
| File InputStream | Close | Close | Best-effort close theo publisher/transport |
| Reactive DataBuffer | Được chuyển giao/release theo contract | Release buffers chưa chuyển giao | Release/discard pending buffers |
| HTTP request body publisher | Terminate | Terminate/error | Cancel subscription |
| HTTP response entity | Consume/close | Consume/close hoặc abort theo library | Abort/close |
| Pool connection | Return khi reusable | Close/evict nếu corrupt | Release hoặc close theo connector |
| Multipart temp file | Giữ tới confirmed finalization | Giữ cho retry/reconcile | Giữ hoặc cleanup theo operation state |
| Upload session | Finalize/close | Query/retry/abort nếu contract hỗ trợ | Không assume abort thành công |
| Bulkhead permit | Release | Release | Release |

### 18.4. Không giữ file handle quá sớm

Nếu một upload job có thể chờ queue 10 phút, không mở `FileInputStream` trước khi job được schedule; open tại attempt/subscription. Điều này giảm resource leak, nhưng tăng yêu cầu staging file phải tồn tại và immutable suốt vòng đời operation.

### 18.5. Cleanup khi server đã commit nhưng response mất

Nếu client xóa staged file ngay khi HTTP future lỗi, sau đó không thể retry/đối soát nếu provider chưa finalize. Nhưng nếu giữ mãi staging file, disk sẽ cạn. Cần lifecycle:

```text
COMPLETED / FAILED confirmed
     -> cleanup source/session theo retention policy
UNKNOWN
     -> giữ operation record + source tạm
     -> reconcile theo key/session/status
     -> quyết định completed/failed/compensate
     -> cleanup sau khi xác nhận hoặc TTL hết
```

Không xóa source chỉ vì timeout, và không giữ dữ liệu nhạy cảm vô thời hạn.

## 19. Bảo mật upload, quyền truy cập và dữ liệu nhạy cảm

Upload thường chứa nội dung nhạy cảm, credentials và metadata file. Bên cạnh retry, cần:

- HTTPS với hostname verification/truststore đúng, mTLS nếu hợp đồng yêu cầu.
- Service-specific OAuth scopes/audience; không dùng token có quyền rộng hoặc forward sang redirect khác host.
- Destination allowlist và egress policy; không nhận upload URL tùy ý từ caller nếu không có validation ở connect/network boundary.
- Giới hạn file size, content type, filename, số parts, depth metadata và quota theo tenant.
- Phòng path traversal, symlink races và local staging permissions.
- Mã hóa staging/object storage at rest khi chính sách dữ liệu yêu cầu.
- Dọn temporary files sau retention, không xóa khi còn job đang reconcile.
- Không log raw body, signed upload URLs, access token hoặc checksum nếu checksum được xem là thông tin nhạy cảm trong hệ thống.
- Không để file đã qua virus/malware scan ở trạng thái “được phép download” trước khi scan/validation hoàn tất nếu nghiệp vụ yêu cầu.
- Giới hạn tổng bandwidth và concurrent uploads để chống denial-of-service.

Với **presigned upload URLs**, URL thường mang credential trong query string; tránh log/tracing raw URL, cấm redirect ngoài destination được phê duyệt, tôn trọng expiration và method/headers đã ký. Nếu URL hết hạn giữa retry, phải xin URL mới qua authorized control plane; điều đó không có nghĩa được tự tạo một logical upload mới.

## 20. Kiểm thử repeatability bằng HTTP server thật

Một unit test chỉ kiểm tra Java Supplier được gọi bao nhiêu lần chưa đủ. Cần đếm **HTTP requests nhận tại server**, nội dung thực, headers/key và kết quả business.

### 20.1. JDK HttpClient: supplier trả stream mới qua hai sends

Ví dụ dùng JUnit Jupiter và OkHttp MockWebServer 4.x. File fixture nhỏ để kiểm tra bytes; production vẫn phải stream file lớn.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkReplayableBodyTest {

    @Test
    void newInputStreamPerSendPreservesBody() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("busy"));
        server.enqueue(new MockResponse()
                .setResponseCode(201).setBody("stored"));
        server.start();

        try {
            byte[] payload = "fixed-upload-data"
                    .getBytes(StandardCharsets.UTF_8);
            AtomicInteger streamOpens = new AtomicInteger();

            HttpRequest.BodyPublisher publisher =
                    HttpRequest.BodyPublishers.ofInputStream(() -> {
                        streamOpens.incrementAndGet();
                        return new ByteArrayInputStream(payload);
                    });

            HttpRequest request = HttpRequest.newBuilder(
                            server.url("/upload").uri())
                    .timeout(Duration.ofSeconds(3))
                    .header("Idempotency-Key", "operation-42")
                    .POST(publisher)
                    .build();

            HttpClient client = HttpClient.newHttpClient();
            assertEquals(503, client.send(request,
                    HttpResponse.BodyHandlers.ofString()).statusCode());
            assertEquals(201, client.send(request,
                    HttpResponse.BodyHandlers.ofString()).statusCode());

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertArrayEquals(payload,
                    first.getBody().readByteArray());
            assertArrayEquals(payload,
                    second.getBody().readByteArray());
            assertEquals("operation-42",
                    first.getHeader("Idempotency-Key"));
            assertEquals("operation-42",
                    second.getHeader("Idempotency-Key"));
            assertTrue(streamOpens.get() >= 2);
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test chủ động thực hiện **hai sends** thay vì dùng retry policy thực, nên nó kiểm tra repeatability của publisher và key trên wire. Số lần supplier được gọi có thể phụ thuộc transport, vì vậy assertion là `>=2`, không giả định đúng bằng hai trong mọi trường hợp. Phải kiểm tra response body/HTTP attempts và server contract riêng trước khi tự động retry 503.

### 20.2. Test phản mẫu one-shot

Một test có thể cố tình dùng:

```java
InputStream oneShot =
        new ByteArrayInputStream("first-only".getBytes(UTF_8));
HttpRequest.BodyPublisher unsafe =
        HttpRequest.BodyPublishers.ofInputStream(() -> oneShot);
```

Sau lần gửi đầu, attempt thứ hai có thể không còn bytes hoặc phát lỗi tùy framing/client behavior. Không nên viết assertion phụ thuộc chính xác “second request luôn rỗng”, vì implementation có thể báo lỗi sớm. **Assertion nghiệp vụ đúng** là policy không được tạo retry khi source chỉ có một stream, hoặc phải thay bằng supplier tạo stream mới trước khi bật retry.

### 20.3. WebClient: 503 rồi 201, file bytes và key không đổi

Ví dụ dùng `FileSystemResource`, WebClient, Reactor Test và MockWebServer. Test chỉ làm việc với dữ liệu nhỏ, không chạy public Internet.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class WebClientReplayableUploadTest {
    @TempDir Path tempDir;

    @Test
    void twoAttemptsUseSameFileAndSameOperationKey()
            throws Exception {
        Path file = tempDir.resolve("report.bin");
        byte[] expected = "immutable-file-data"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        Files.write(file, expected);

        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("temporary"));
        server.enqueue(new MockResponse()
                .setResponseCode(201).setBody("stored"));
        server.start();

        try {
            WebClient client = WebClient.create(
                    server.url("/").toString());

            Mono<String> upload = Mono.defer(() ->
                    client.post()
                            .uri("/upload")
                            .contentType(
                                    MediaType.APPLICATION_OCTET_STREAM)
                            .header("Idempotency-Key", "op-42")
                            .body(BodyInserters.fromResource(
                                    new FileSystemResource(file)))
                            .retrieve()
                            .bodyToMono(String.class))
                    .retryWhen(Retry.fixedDelay(
                                    1, Duration.ofMillis(20))
                            .filter(error ->
                                    error instanceof
                                            WebClientResponseException ex
                                    && ex.getStatusCode().value() == 503));

            StepVerifier.create(upload)
                    .expectNext("stored")
                    .verifyComplete();

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertArrayEquals(expected, first.getBody().readByteArray());
            assertArrayEquals(expected, second.getBody().readByteArray());
            assertEquals("op-42",
                    first.getHeader("Idempotency-Key"));
            assertEquals("op-42",
                    second.getHeader("Idempotency-Key"));
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test kiểm tra **hai HTTP attempts thực sự** và bytes/key giống nhau. Nó **không chứng minh** đối tác sẽ lưu một resource duy nhất; MockWebServer theo mặc định chỉ phát hai responses. Để chứng minh idempotency, test phải có **server-side deduplication store**.

### 20.4. Test 400/413 không retry

Fixture:

```text
Server returns: HTTP 413 Content Too Large
Client source: replayable FileSystemResource
Retry filter: allowlist only 429/503

Assert:
  - Caller nhận lỗi HTTP 413.
  - HTTP request count == 1.
  - Không tự split multipart hoặc retry nguyên 10 GiB.
  - Nếu provider có resumable API, caller chọn flow đó sau khi xử lý contract.
```

Tương tự, 400/415/422 phải được sửa request/schema/content type trước; một body replayable không làm các status này thành transient.

## 21. Kiểm thử outcome unknown: server đã commit nhưng response mất

### 21.1. Tình huống quan trọng nhất cho POST upload

Để kiểm tra thật sự **an toàn nghiệp vụ**, dựng một HTTP server fixture có store theo idempotency key:

```mermaid
sequenceDiagram
    participant C as Upload client
    participant S as Test upload server
    participant D as Idempotency store
    C->>S: POST full file key=op-42
    S->>D: Store file/operation atomically
    D-->>S: operationId=upload-1
    Note over C,S: Server close connection before response
    S--xC: IOException / no 201 received
    C->>S: GET status by operation key / retry same key
    S->>D: Lookup op-42
    D-->>S: upload-1 already committed
    S-->>C: Same operationId / status
```

**Assert phía server:**

- Store chỉ có **một** logical upload cho `op-42`.
- Nếu request thứ hai cùng key nhưng khác digest, server từ chối theo contract.
- Nếu retry được phép, key và payload không đổi.
- Nếu provider không hỗ trợ key/status lookup, client **không tự retry mù** sau connection reset.
- Client báo `UNKNOWN` trong trường hợp chưa xác nhận commit.

Đoạn test này yêu cầu fixture có logic server-side; chỉ dùng hai `MockResponse` không thể tự mô phỏng deduplication semantics.

### 21.2. Không dùng số bytes socket làm server ACK

Trong fault injection, có thể cho server đọc n bytes rồi ngắt kết nối, hoặc nhận đủ bytes rồi ngắt trước response. Ở client:

```text
bytes submitted to local transport = 10,000,000
bytes acknowledged by server protocol = unknown
server committed file = unknown
```

Không gán “server đã nhận 10 MB” chỉ vì counter ở client tăng. Muốn resume phải hỏi session state của server.

### 21.3. Test mismatch cùng idempotency key

Một idempotency store đúng nên phân biệt:

```text
key=op-42, sha256=A -> first commit
key=op-42, sha256=A -> return same logical operation
key=op-42, sha256=B -> conflict / reject mismatched payload
```

Khi key bị reuse bởi hai business operations khác nhau, không thể coi header đó là cơ chế chống trùng an toàn. Sinh key ở tầng orchestration theo logical operation, không phải ngẫu nhiên theo HTTP attempt.

## 22. Test matrix cho upload retries, streaming và cleanup

| Kịch bản | Fixture | Kỳ vọng |
| --- | --- | --- |
| Byte array nhỏ, 503→201 | 2 responses | Cùng bytes/key, 2 attempts nếu contract cho phép |
| File immutable, 503→201 | FileSystemResource | Mở lại file, body giống nhau |
| InputStream một lần | Stream không thể rewind | Retry bị chặn hoặc fail rõ; không tạo upload rỗng |
| Multipart có một part one-shot | Live stream + file | Không retry toàn multipart |
| File thay đổi giữa attempts | Staging bị thay thế có chủ đích trong test | Hash/size mismatch -> dừng, không dùng cùng key |
| 401 token hết hạn | Auth refresh fixture | Chỉ retry có giới hạn nếu body replayable |
| 403 | Denied scope | Không retry |
| 409/412 | Offset hoặc version conflict | Query/resolve state; không lặp request mù |
| 413 | Payload quá lớn | Không retry y nguyên |
| 429/503 + Retry-After | Header delta/date | Delay tôn trọng server và deadline |
| TCP connect failure | Port test không listen | Phân loại chưa gửi; không retry vô hạn |
| Reset giữa body | Server đọc một phần rồi close | Outcome unknown; không giả định chưa commit |
| Reset sau commit | Store commit rồi close | Deduplication/status lookup -> một operation |
| HTTP 202 | Accepted async job | Theo dõi operation ID, không coi là completed |
| HTTP 201 response mất | Server commit, client timeout | Query status/reconcile |
| Client cancel giữa file | Cancel Reactor/JDK future | Cleanup client; remote state chưa chắc |
| HTTP/2 stream reset | H2 test fixture | Không suy origin chưa nhận bytes |
| Redirect 307 sang origin khác | 2 servers | Không forward credential/body tùy ý |
| Streaming body chậm | Slow trickle | Timeout/deadline/cancel phù hợp |
| Chunk retry cùng offset | Resumable server | Không duplicate bytes, checksum đúng |
| Offset lệch sau lost ACK | Query session | Resume từ offset **server** xác nhận |
| Chunk checksum sai | Server reject | Dừng/correct source, không finalize |
| Finalize response mất | Complete rồi drop response | Query final resource, không tạo session mới |
| Nhiều uploads song song | Load test có pool/queue | Concurrency/bandwidth có giới hạn |
| Disk full hoặc source mất | Simulated storage error | Phân biệt local I/O và upstream error |
| Error body rất lớn | Server 500 + payload lớn | Client giới hạn decode/logging |
| Cancellation trong multipart | Client cancel khi một part đang phát | Stream/buffer/permit cleanup |

### 22.1. Đo thực tế ở ít nhất ba vị trí

1. **Logical operation:** một lần người dùng yêu cầu upload, operation ID, key, final status.
2. **HTTP attempts:** mỗi request được HTTP connector tạo, method, status/error, bytes sent/received.
3. **Server-side store/session:** mỗi operation/file/chunk được nhận, offset và commit state.

Đo một nơi sẽ không đủ phân biệt “hai attempts nhưng một operation” với “hai operation trùng” hoặc “client timeout nhưng server đã commit”.

### 22.2. Không chạy load test file rất lớn vô tình trong CI thường

Unit/integration tests dùng payload nhỏ nhưng kiểm tra bytes, headers, state machine và cleanup. Stress tests dùng kích thước lớn, slow networks, HTTP/2, proxy và failure injection riêng có quota/isolated environment. Không tải dữ liệu nhạy cảm thật lên mock/public server để test.

## 23. Những phản mẫu thường làm mất dữ liệu hoặc tạo upload trùng

### 23.1. Retry mọi IOException của POST

```java
try {
    return upload(file);
} catch (IOException ex) {
    return upload(file); // Sai nếu outcome unknown và không có dedupe.
}
```

IOException không biết server đã commit hay chưa. Phân loại failure phase, kiểm tra idempotency/session contract và tra cứu trạng thái trước khi retry.

### 23.2. Reuse một InputStream cho tất cả attempts

```java
InputStream in = Files.newInputStream(path);
Supplier<InputStream> bad = () -> in; // Sai: stream một lần.
```

Mỗi attempt phải có nguồn độc lập nếu muốn replay. Một stream từ socket/camera không thể tự rewind; cần staging hoặc protocol có offsets.

### 23.3. Gắn idempotency key mới mỗi retry

```java
Mono<String> bad = Mono.defer(() ->
        sendFile(UUID.randomUUID().toString()))
        .retry(2);
```

Hai retries có thể bị server coi là hai uploads mới. Tạo key **trước** retry orchestration và giữ nguyên trong một logical operation.

### 23.4. Dùng `Mono.defer` nhưng body vẫn one-shot

`Mono.defer` chỉ trì hoãn/tạo lại một publisher; nó không tự rewind `InputStream` đã mở. Test phải xác minh **bytes của từng HTTP attempt**, không chỉ số subscription.

### 23.5. Buffer file lớn để có thể retry

```java
byte[] hugeFile = Files.readAllBytes(path); // Có thể làm cạn heap.
```

Với file lớn, dùng file-based streaming/staging, concurrency limits và resumable upload. Heap usage không phải giới hạn tài nguyên duy nhất; direct buffers, disk I/O và network cũng cần quản lý.

### 23.6. Coi HTTP chunked transfer là resume

`Transfer-Encoding: chunked` phân khung một HTTP message, **không** tạo upload ID hay confirmed offset. Nếu kết nối chết, không thể tự gửi tiếp từ nơi client ghi dở nếu server không có resume contract.

### 23.7. Retry upload sau HTTP 413 mà không thay gì

Payload vượt giới hạn server/proxy. Lặp lại cùng body chỉ tăng tải. Cần xem file-size limit, loại media, dùng upload session/chunk protocol được server hỗ trợ hoặc trả lỗi đúng cho caller.

### 23.8. Coi “đã ghi đủ bytes” là “server hoàn tất”

`InputStream` đọc tới EOF và socket write thành công không tương đương server đã persist/commit/virus-scan/finalize. Cần nhận response/status/checksum và xử lý lỗi response bị mất.

### 23.9. Tin rằng timeout/cancel rollback file

Khi caller timeout, server có thể đã tạo object hoặc job. Không tự bắt đầu một operation mới nếu chưa đối soát, và không xóa staging source quá sớm.

### 23.10. Multipart map chứa InputStreamResource dùng nhiều lần

Một part one-shot đủ khiến multipart không replayable. Dùng `FileSystemResource`/supplier mở mới hoặc đánh dấu cả operation không retry.

### 23.11. Retry 429/503 ngay lập tức và không có deadline tổng

Upload nguyên file lặp lại có thể làm upstream quá tải. Tôn trọng `Retry-After`, exponential backoff với jitter, cap attempts, retry budget và remaining deadline. Nếu request caller đã hết hạn, không tiếp tục retry ngầm.

### 23.12. Không đóng response/stream sau lỗi

Response body chưa đóng có thể giữ connection; pooled `DataBuffer` không release có thể làm cạn direct memory; temporary staging file không cleanup có thể làm đầy disk. Test cả complete/error/cancel.

### 23.13. Log raw upload body hoặc presigned URL

File có thể chứa PII/secrets; presigned URL có thể mang quyền trong query. Log operation ID, approved service alias, size, digest khi policy cho phép, byte/attempt counters và error class; không log raw token/body.

### 23.14. Hai tầng retry không phối hợp

HTTP transport, client adapter, gateway và service mesh đều có thể retry. Nếu mỗi tầng cho 3 attempts, một user action có thể khuếch đại requests. Chọn nơi sở hữu retry theo **ngữ nghĩa upload**; đo attempts tại connector và server.

### 23.15. Upload session bị bỏ quên

Resumable/multipart uploads có thể tạo parts tạm. Nếu client crash/timeout, cần TTL, abandoned session cleanup và reconcile. Không giả định tất cả temporary parts tự biến mất sau `cancel`.

## 24. Bài tập tình huống và đáp án định hướng

### Bài A — Stream từ file bị mất nửa chừng

Client dùng `ofInputStream(() -> existingStream)`, attempt đầu gửi 60% file rồi reset. Attempt hai nhận body rỗng.

**Định hướng:** Supplier đang trả cùng stream. Dùng `ofFile(stagedPath)` hoặc supplier mở `Files.newInputStream(...)` mới mỗi attempt, sau khi đảm bảo file snapshot bất biến. Vẫn phải xem operation idempotency.

### Bài B — Upload đã commit nhưng response 201 không tới

Server ghi file và upload record thành công, nhưng gateway timeout trước khi trả response. Client muốn retry POST.

**Định hướng:** Outcome unknown. Query operation theo key/upload ID. Nếu provider deduplicate cùng key và payload, có thể retry cùng key theo retention contract; nếu không, không retry mù.

### Bài C — File thay đổi giữa hai attempts

Staged file được một worker khác cập nhật sau attempt đầu. Client retry cùng key nhưng bytes khác.

**Định hướng:** Sai invariants. Dùng immutable version/content-addressed staging, kiểm tra hash/size, không chấp nhận key trùng payload khác. Một thay đổi file có ý nghĩa là một logical upload operation khác.

### Bài D — Multipart gồm hai files và một live stream

File A và B từ disk replayable, part C đến từ camera live InputStream. Upload bị reset.

**Định hướng:** Multipart toàn request **không replayable** chỉ vì một part one-shot. Stage live source trước khi upload hoặc dùng stream/session protocol có checkpoint; không bật automatic retry cho toàn multipart.

### Bài E — Response 429 với Retry-After dài hơn deadline

Provider yêu cầu chờ 60 giây, caller còn 4 giây.

**Định hướng:** Không retry trong operation hiện tại. Trả rate-limited/deferred status phù hợp; nếu yêu cầu xử lý nền, lưu durable operation và scheduling theo Retry-After ngoài inbound request.

### Bài F — PUT idempotent nhưng If-Match trả 412

Attempt đầu PUT hoàn tất, response bị mất. Attempt sau cùng If-Match ETag cũ trả 412.

**Định hướng:** Không coi 412 là lỗi mạng transient. Query resource/version và xác minh nội dung/digest; lần đầu có thể đã thành công. Không tự cập nhật ETag để overwrite một version mới khi chưa có quyết định nghiệp vụ.

### Bài G — Client gửi 700 MiB, server ACK 512 MiB

Client nghĩ đã upload 700 MiB nên định bắt đầu từ 700 MiB.

**Định hướng:** Resume từ **offset server xác nhận 512 MiB** theo protocol, không từ local write progress. Có thể gửi lại chunk bị mất ACK với key/offset/checksum để server deduplicate.

### Bài H — Multipart/form-data có thể resume không?

Một request multipart 5 GiB bị ngắt ở phần thứ ba. Developer muốn gửi tiếp HTTP body sau boundary bị đứt.

**Định hướng:** Một multipart/form-data HTTP message đơn không có upload-offset protocol. Dùng provider-supported resumable/chunk multipart API hoặc gửi lại toàn request chỉ khi replayable và idempotent.

### Bài I — WebClient retry trên hot publisher

`Flux<DataBuffer>` nhận từ Kafka/live sensor đã phát dữ liệu trước khi retry. `retryWhen` tạo subscription mới nhưng bytes cũ biến mất.

**Định hướng:** Hot/one-shot publisher không replay lại lịch sử. Cần durable log có offsets, staging file hoặc có replayable source factory. Không nghĩ `Mono.defer` có thể tái tạo bytes đã mất.

### Bài J — Body checksum khác sau khi upload lại

File content giống nhau nhưng multipart boundary khác giữa attempts; server kiểm tra SHA-256 của cả multipart HTTP entity và báo mismatch.

**Định hướng:** Phân biệt logical file digest với wire multipart digest. Hợp đồng idempotency/checksum phải quy định canonical payload; nếu bắt buộc hash toàn multipart, serializer phải bảo đảm bytes ổn định hoặc server phải hỗ trợ semantic checksum. Không đơn giản bỏ kiểm tra integrity.

### Bài K — Một upload 10 GiB trong HTTP request deadline 3 giây

Kết nối thực tế truyền 25 MiB/s. Cấu hình ba retries và timeout 3 giây mỗi attempt.

**Định hướng:** Ngay cả một lần truyền đầy đủ cũng cần hàng trăm giây. Chuyển sang async durable job và resumable upload; đặt SLA cho tiếp nhận job khác với SLA hoàn tất upload. Không tăng retries để giải quyết thiếu thời gian vật lý.

### Bài L — Cancel sau khi upload 100% thì server thế nào?

Client gửi xong file và cancel trong lúc đợi virus scanning. UI hiện “đã hủy”.

**Định hướng:** Chỉ biết client đã dừng chờ. Server có thể đã ghi file và đang scan. Tách `CANCEL_REQUESTED` khỏi confirmed `CANCELLED`/`COMPLETED`; nếu có abort API, gọi theo contract rồi query status.

### Bài M — Source bị xóa sau timeout

Upload job lỗi timeout, cleanup xóa staging file ngay. Operation được xác nhận là chưa commit và cần retry.

**Định hướng:** Không thể replay nếu source không còn. Lifecycle staging cần giữ bytes qua trạng thái UNKNOWN/reconcile hoặc kết thúc theo retention policy. Tránh giữ vô hạn bằng TTL và storage quota.

### Bài N — HTTP client nâng phiên bản, retry bỗng tăng

Sau nâng version, transport tự follow redirect/recover connection nhiều hơn. Application vẫn retry hai lần nhưng origin thấy sáu attempts.

**Định hướng:** Kiểm tra auto-retry, redirect, authentication follow-up của transport, gateway/service mesh và code `retryWhen`. Đếm requests thực. Không suy số attempts từ số lần invoke method Java.

### Bài O — 202 Accepted nhưng upload chưa sẵn sàng

Server trả 202 và operation ID. Client đánh dấu upload COMPLETED ngay.

**Định hướng:** 202 chỉ chấp nhận việc xử lý. Polling/callback theo operation ID để biết trạng thái final, xác thực checksum và business result. Không POST lại chỉ vì background job chưa hoàn tất.

## 25. Checklist trước khi bật retry cho upload trong production

### Ngữ nghĩa và hợp đồng server

- [ ] Biết endpoint PUT/POST/PATCH và side effects của mỗi lần gọi.
- [ ] Phân loại lỗi: chắc chắn chưa gửi, có HTTP response, outcome unknown.
- [ ] Có idempotency/deduplication contract trước khi retry POST đã có thể được xử lý.
- [ ] Giữ cùng operation ID/key, payload và metadata qua attempts.
- [ ] Biết scope, retention window, concurrent key behavior và mismatch policy.
- [ ] Có API tra cứu status hoặc quy trình đối soát cho outcome unknown.
- [ ] Hiểu 200/201/202/204, 409/412, 413, 429/503/504 theo contract.
- [ ] Không coi server ACK một chunk là final business completion.

### Body source và dữ liệu

- [ ] Body source được xác minh replayable, không chỉ được gọi là streaming.
- [ ] InputStreamSupplier mở **stream mới** mỗi attempt; không reuse object.
- [ ] Source từ file/Path đã staging và immutable trong toàn operation.
- [ ] Size, digest, content type và metadata được giữ ổn định.
- [ ] Một part one-shot làm cả multipart request không được retry tự động.
- [ ] Không dùng `readAllBytes` cho payload lớn gây áp lực heap.
- [ ] Không tự cho phép retry vì `Mono.defer` nếu underlying source one-shot.
- [ ] Không `cache()` hoặc chia sẻ pooled `DataBuffer` không có lifecycle rõ.
- [ ] Có strategy cho live stream: durable log/staging hoặc không retry.
- [ ] Có per-tenant quotas, staging permissions và temporary file cleanup.

### HTTP client, transport và security

- [ ] JDK `ofFile`/`ofInputStream` được dùng đúng repeatability contract.
- [ ] RestClient Resource converter/request factory thực được kiểm tra streaming/buffering.
- [ ] WebClient body publisher cold, resubscribe tạo source mới và có backpressure.
- [ ] Apache HC5 entity/OkHttp RequestBody xác định one-shot đúng.
- [ ] Test 100 Continue, HTTP/2, redirects, proxy và auth follow-ups theo stack thực.
- [ ] Không follow redirect cross-origin với token/body mà không có policy duyệt đích.
- [ ] HTTPS/TLS verification, mTLS, OAuth scopes, egress policies được áp dụng.
- [ ] Response/error bodies và data buffers được đóng/release trên complete/error/cancel.
- [ ] Có size/stream length/time limits và giới hạn concurrent uploads.

### Retry policy và ngân sách

- [ ] Status/error allowlist theo API, không retry mọi IOException.
- [ ] 400/403/413/415/422 không retry mù.
- [ ] 401 token refresh có giới hạn và body phải replayable.
- [ ] 429/503 tôn trọng Retry-After; fallback delay có jitter.
- [ ] Max attempts được tính rõ **tổng attempts** hay số retries.
- [ ] Deadline tổng bao gồm upload, backoff, token refresh, retry và finalize.
- [ ] Không gửi attempt mới khi caller đã cancel/operation deadline đã hết.
- [ ] Có retry budget và bandwidth/concurrency controls tránh retry storm.
- [ ] Không để transport, app, gateway và mesh cùng retry độc lập không kiểm soát.
- [ ] Mỗi retry có cùng logical bytes/key, không tạo operation mới ngẫu nhiên.

### Resumable và cleanup

- [ ] Nếu file lớn, đã đánh giá resumable session thay cho full-file retry.
- [ ] Offset/part state lấy từ **server confirmed ACK**, không từ local bytesWritten.
- [ ] Mỗi chunk có ID/offset và checksum phù hợp contract.
- [ ] Upload session có TTL, finalize, abort/reconcile và abandoned-parts cleanup.
- [ ] Client không coi timeout/cancel là rollback server.
- [ ] Staging source được giữ khi outcome unknown cho đến khi đối soát/retention quyết định.
- [ ] Final digest/size và server operation status đã được xác minh.

### Kiểm thử và vận hành

- [ ] Test file replayable hai attempts: content/key trên wire giống nhau.
- [ ] Test stream một lần không cho retry hoặc báo lỗi rõ.
- [ ] Test 503→201, 413 không retry, 401 follow-up hữu hạn, 429 Retry-After.
- [ ] Test reset giữa body, reset sau commit và response bị mất.
- [ ] Test idempotency dedupe: hai attempts nhưng một logical upload.
- [ ] Test mismatch cùng key nhưng digest khác bị reject.
- [ ] Test resume offset lệch, duplicate chunk và finalize response mất.
- [ ] Test cancellation release stream, connection, buffer, permit và temporary resources.
- [ ] Metrics tách logical operations, HTTP attempts, bytes sent, upload offset, retries và unknown outcomes.
- [ ] Logs/traces không chứa raw file content, token, presigned URL hoặc PII.
- [ ] Có alert cho repeated upload failures, bandwidth amplification, disk fullness và orphan upload sessions.

## 26. Tóm tắt quyết định kỹ thuật

Trước khi bật retry upload, hãy đi theo thứ tự sau:

```mermaid
flowchart TD
    A["Upload failure / uncertain response"] --> B{"Có response HTTP?"}
    B -- "Có" --> C["Phân loại status + provider contract"]
    B -- "Không" --> D{"Chắc chắn request chưa gửi?"}
    D -- "Không rõ" --> E["OUTCOME_UNKNOWN"]
    D -- "Chắc chắn chưa gửi" --> F["Kiểm tra transient failure"]
    C --> G{"Lỗi retryable theo contract?"}
    F --> G
    E --> H{"Có idempotency / status lookup?"}
    H -- "Không" --> X["STOP: reconcile / return UNKNOWN"]
    H -- "Có" --> I["Tra cứu hoặc retry cùng key theo contract"]
    G -- "Không" --> Y["STOP: sửa input/auth/state hoặc trả lỗi"]
    G -- "Có" --> I
    I --> J{"Body replayable?"}
    J -- "Không" --> K{"Có resumable upload?"}
    K -- "Có" --> L["Query server offset và resume"]
    K -- "Không" --> Z["STOP: staging lại hoặc cần nguồn mới"]
    J -- "Có" --> M{"Còn deadline, attempts, retry budget?"}
    M -- "Không" --> X
    M -- "Có" --> N["Retry same logical bytes + key, backoff"]
    N --> O["Xác minh server ACK/final status/checksum"]
    L --> O
```

**Kết luận:** Đối với file và streaming, quyết định retry chỉ đúng khi kết hợp ba lớp: **(1) body có thể phát lại đầy đủ**, **(2) operation được lặp lại an toàn hoặc có idempotency/resume contract**, **(3) vẫn còn deadline, attempt và bandwidth budget**. File-based stream có thể replayable nếu mở nguồn mới từ snapshot bất biến; InputStream, live publisher hoặc một multipart part one-shot có thể không. Khi connection reset hoặc response mất, server có thể đã commit: **không suy thất bại nghiệp vụ từ lỗi transport**. Với upload lớn, ưu tiên protocol resumable có offset/checksum do server xác nhận thay vì gửi lại toàn file; luôn kiểm thử bytes, HTTP attempts, operation IDs và cleanup thực tế.
