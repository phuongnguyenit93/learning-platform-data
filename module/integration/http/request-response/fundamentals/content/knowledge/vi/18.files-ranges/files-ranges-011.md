# Giới hạn kích thước, truyền theo dòng và tránh giữ tệp lớn trong bộ nhớ

Một API nhận tệp 3 GiB có thể gặp lỗi bộ nhớ dù máy chủ còn rất nhiều dung lượng ổ đĩa. Nguyên nhân không nhất thiết là “tệp quá lớn so với HTTP”, mà có thể vì code đã gọi `readAllBytes()`, chuyển cả body thành `byte[]`/`String`, parse multipart vào bộ nhớ, giải nén nội dung quá lớn hoặc giữ nhiều upload đồng thời. Một API tải tệp xuống cũng có rủi ro tương tự nếu nó tạo `byte[]` cho toàn file trước khi gửi response.

**Truyền theo dòng (*streaming*)** nhằm xử lý dữ liệu **từng phần nhỏ**, không yêu cầu toàn bộ nội dung cùng nằm trong RAM. Nhưng streaming **không tự thay thế** giới hạn byte, hạn ngạch ổ đĩa, kiểm soát thời gian, số kết nối, kiểm tra bảo mật và xử lý lỗi. Ngược lại, đặt `Content-Length` hoặc `Transfer-Encoding: chunked` cũng **không tự biến** một chương trình đang buffer toàn bộ nội dung thành streaming.

Bài thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module hướng tới hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, đồng thời thực hành cache, redirect, content negotiation và lỗi truyền tải. Trọng tâm ở đây là **thiết kế upload và download tệp lớn qua HTTP mà không giữ toàn bộ tệp trong bộ nhớ**, từ lựa chọn giới hạn, framing, streaming API đến kiểm thử và vận hành.

Sau bài học, bạn có thể:

- Phân biệt **kích thước request/response content**, **dữ liệu sau giải nén**, **tệp lưu trên đĩa** và **overhead multipart**.
- Thiết kế giới hạn theo nhiều lớp: proxy, server, framework, ứng dụng, bộ giải nén, storage, tenant và concurrency.
- Giải thích `Content-Length`, HTTP/1.1 chunked transfer, HTTP/2–3 DATA frames và vì sao chúng không bảo đảm ứng dụng đang streaming.
- Dùng buffer cố định và đếm byte thực đọc/ghi để ngăn vượt giới hạn, kể cả khi `Content-Length` thiếu hoặc không đáng tin.
- Phân biệt multipart được framework **spool vào tệp tạm** với raw request body **đọc dần qua stream**.
- Tạo API upload/download bằng Java và Spring MVC; hiểu trade-off với Spring WebFlux/backpressure.
- Kết hợp `Range`/`Content-Range` để tải tiếp tệp lớn mà không tải lại vô ích.
- Chẩn đoán OOM, disk full, partial writes, timeout, zip bomb, slow clients và lỗi sau khi response đã commit.

## 1. Vì sao một tệp 3 GiB có thể làm ứng dụng hết RAM?

Giả sử một endpoint tải tệp lên có đoạn code:

```java
// KHÔNG NÊN dùng cho file lớn.
byte[] allBytes = request.getInputStream().readAllBytes();
storage.save(allBytes);
```

Nó phải giữ toàn bộ body trong một mảng. Với tệp 3 GiB, một Java `byte[]` đơn lẻ còn bị ràng buộc bởi giới hạn chỉ số mảng/heap JVM; ngay cả với file nhỏ hơn, nhiều request đồng thời và các bản sao byte trong framework có thể khiến heap bị áp lực rất lớn.

Một download controller cũng có thể mắc lỗi tương tự:

```java
// KHÔNG NÊN khi tệp có thể rất lớn.
byte[] file = Files.readAllBytes(path);
return ResponseEntity.ok().body(file);
```

Hệ thống có thể phải giữ mảng `file`, các buffer ở socket, serialization framework, cùng những dữ liệu đang xử lý của request khác. Nếu có 50 request đồng thời, bộ nhớ dùng cho tệp có thể tăng gần theo số request.

### 1.1. Truyền theo dòng dùng buffer cố định

Mẫu nền tảng cho việc **sao chép byte không cần giữ toàn bộ file**:

```java
byte[] buffer = new byte[64 * 1024]; // 64 KiB
int n;
while ((n = input.read(buffer)) != -1) {
    if (n == 0) {
        continue;
    }
    output.write(buffer, 0, n);
}
```

Mảng 64 KiB có thể được tái sử dụng để truyền nhiều GiB. Dung lượng RAM dành cho **buffer ứng dụng này** gần như không đổi theo kích thước file. Tuy nhiên các tầng TLS, kernel, servlet container, proxy và storage **vẫn có những buffer riêng**; tổng RAM thực không đơn giản bằng đúng 64 KiB.

### 1.2. Độ phức tạp bộ nhớ

Giả sử:

- Kích thước file: `F` byte.
- Số request upload/download đồng thời: `C`.
- Mỗi request dùng buffer ứng dụng `B` byte.
- Những bộ đệm khác: `M_0`.

**Buffer toàn file** có thể cần bộ nhớ xấp xỉ:

\[
M_\text{buffer-all} \sim C \times F + M_0.
\]

**Streaming dùng buffer cố định** thường gần hơn với:

\[
M_\text{stream} \sim C \times B + M_0.
\]

Ví dụ **20 request**, mỗi buffer **64 KiB**:

\[
20 \times 64\ \mathrm{KiB}=1\,280\ \mathrm{KiB}\approx 1{,}25\ \mathrm{MiB}.
\]

Đây chỉ là **chi phí của các mảng buffer được nêu**, không phải dự báo heap/RSS toàn tiến trình. Với nhiều stream, vẫn cần giới hạn **số kết nối, thread, bộ giải nén, queue, buffer của framework và disk I/O**.

### 1.3. “Streaming” không có nghĩa dữ liệu không bao giờ nằm trên đĩa

Ba mô hình khác nhau:

| Mô hình | Byte được giữ ở đâu? | Đặc điểm |
|---|---|---|
| Buffer toàn body | `byte[]`/`String` trong heap. | Đơn giản nhưng rủi ro OOM với file lớn. |
| Streaming tới storage | Đọc buffer nhỏ, ghi dần ra file/object store. | RAM ứng dụng thường bị chặn, cần xử lý lỗi giữa chừng. |
| Multipart spooling | Servlet/container ghi part tới file tạm rồi controller nhận `MultipartFile`. | RAM có thể nhỏ nhưng **ổ tạm** vẫn có thể đầy; upload đã được đọc trước khi controller xử lý. |

**Không được coi việc “không OOM” là đủ** nếu tệp lớn đã chuyển rủi ro sang `/tmp`, phân vùng chứa container hoặc object storage.

## 2. Xác định chính xác “kích thước” cần giới hạn

Một endpoint nhận file có nhiều số kích thước cùng tồn tại. Chính sách “tối đa 100 MiB” chưa đủ rõ nếu không ghi **100 MiB của đối tượng nào**.

### 2.1. Request content so với file trong multipart

Request multipart có thể gồm:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=Boundary123

--Boundary123
Content-Disposition: form-data; name="description"

Quarterly report
--Boundary123
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

[byte PDF]
--Boundary123--
```

Đây là **minh họa cấu trúc**, không phải byte stream multipart hoàn chỉnh: các ký hiệu trong ngoặc là chú thích và multipart thực yêu cầu boundary/CRLF đúng MIME.

Kích thước **toàn request body** bao gồm file bytes, text fields, MIME boundaries, CRLF và part headers. Vì vậy:

```text
multipartRequestBytes
  = filePartBytes
  + fieldBytes
  + multipartHeadersAndBoundaryBytes
  + các part khác
```

Giới hạn **mỗi file** và giới hạn **toàn request** phải được thiết kế riêng. Không đặt cả hai bằng đúng 100 MiB rồi mong một file 100 MiB cộng metadata luôn được chấp nhận.

### 2.2. Payload “trên wire” so với dữ liệu sau giải nén

HTTP có thể áp `Content-Encoding: gzip`. Nếu client gửi 10 MiB gzip nhưng sau giải nén tạo 2 GiB:

- **Byte content đã content-encode** có thể chỉ 10 MiB.
- **Byte sau giải nén** là 2 GiB.
- File được lưu có thể là compressed bytes hoặc decoded bytes, tùy contract.
- RAM/CPU/disk có thể bị tiêu hao ở tầng giải nén, **vượt xa** giới hạn chỉ tính trên byte nén.

Giới hạn phải ghi rõ nó đo **encoded content**, **decoded content**, **file part**, hay cả ba. Khi ứng dụng tự giải nén ZIP/archive, cần **giới hạn tổng byte giải nén, số entry, chiều sâu, tỉ lệ mở rộng và thời gian**.

### 2.3. MiB khác MB

\[
1\ \mathrm{MiB}=1\,048\,576\ \text{byte};\qquad
1\ \mathrm{MB}=1\,000\,000\ \text{byte}.
\]

Với 100 MiB:

\[
100\times 1\,048\,576=104\,857\,600\ \text{byte}.
\]

Trong config, tài liệu API và tests, nên nêu rõ đơn vị. Nếu framework nhận giá trị như `100MB`, phải đối chiếu **quy tắc giải mã đơn vị của phiên bản framework**; đừng tự suy từ chuỗi hiển thị.

### 2.4. Bảng các giới hạn nên có

| Giới hạn | Đối tượng được kiểm soát | Nếu thiếu sẽ thế nào? |
|---|---|---|
| **Header size** | URL/request headers/cookie/Range list. | Request quá nhiều headers, parser abuse. |
| **Total request body size** | Tất cả content của request. | Bypass giới hạn qua nhiều parts. |
| **Per-file size** | Byte của một file part hoặc raw upload object. | Một file quá lớn chiếm disk. |
| **Số part/field** | Multipart form fields và files. | Nhiều part nhỏ gây CPU/disk exhaustion. |
| **Decoded-size limit** | Dữ liệu sau gzip/ZIP/decompression. | Zip bomb hoặc compression bomb. |
| **File/path count** | Số file tạo được mỗi lượt upload. | Quá nhiều temp files/inodes. |
| **Temporary disk quota** | Storage tạm dành cho uploads. | Hết `/tmp` làm hỏng dịch vụ khác. |
| **Stored bytes quota** | Tổng dung lượng per user/tenant. | Một tenant chiếm toàn storage. |
| **Concurrency cap** | Số upload/download đang hoạt động. | Nhiều buffer/thread/socket cùng lúc. |
| **Duration/rate limits** | Thời gian, idle timeout và throughput tối thiểu khi cần. | Slow uploads giữ tài nguyên vô hạn. |
| **Download egress/response cap** | Băng thông, kích thước response theo endpoint. | Chi phí egress hoặc truyền quá mức. |
| **Range count/total** | Số khoảng byte và độ phức tạp một Range GET. | Range flood, multipart overhead, random I/O. |

Không có một giá trị max chung chuẩn cho mọi ứng dụng. Tệp avatar 5 MiB, video 2 GiB và snapshot 50 GiB cần chính sách khác nhau.

## 3. Giới hạn ở những tầng nào?

Một request thường qua nhiều chặng:

```mermaid
flowchart LR
    A["Client"] --> B["CDN / WAF"]
    B --> C["Reverse proxy / ingress"]
    C --> D["HTTP server / servlet container"]
    D --> E["Multipart parser / decoder"]
    E --> F["Application streaming logic"]
    F --> G["Temporary disk / object storage"]
```

Mỗi chặng có thể:

- **Từ chối sớm** dựa vào headers hoặc quota.
- **Buffer** body trước khi chuyển đến chặng tiếp theo.
- **Truyền theo dòng** với bộ đệm và backpressure.
- Áp giới hạn khác với các chặng còn lại.

### 3.1. Phân biệt giới hạn *hard* và ngưỡng cảnh báo

Ví dụ một dịch vụ chỉ cho phép **file ≤ 100 MiB**:

| Lớp | Chính sách minh họa, không phải mặc định |
|---|---|
| API contract | Tối đa 100 MiB cho **một file raw**. |
| Edge/ingress | Giới hạn tổng request vừa đủ cho endpoint và overhead nếu multipart. |
| Multipart parser | Giới hạn từng file, toàn request, số field/part. |
| Ứng dụng | Đếm byte thực đọc và dừng khi vượt 100 MiB. |
| Storage | Quota theo user/tenant, free-space reservation. |
| Giải nén | Giới hạn decoded byte và expansion ratio nếu có decode. |
| Monitoring | Cảnh báo khi gần quota, timeout bất thường hoặc tỉ lệ `413` tăng. |

**Không** đặt giới hạn proxy nhỏ hơn contract một cách vô tình: API ghi 100 MiB nhưng ingress từ chối mọi request lớn hơn 10 MiB sẽ tạo trải nghiệm không nhất quán. Tuy nhiên, nếu một lớp có giới hạn bảo mật chặt hơn thì phải **công bố và kiểm thử** rõ.

### 3.2. Giới hạn sớm theo `Content-Length`

Client có thể gửi:

```http
POST /v1/files/raw HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 209715200

[200 MiB content]
```

Nếu policy tối đa 100 MiB, server **có thể từ chối sớm** khi đọc headers, không cần nhận hết body.

Nhưng `Content-Length` chỉ phản ánh **độ dài body đã công bố**, không phải bằng chứng caller sẽ gửi đúng số byte thực tế hay rằng dữ liệu decoded/storage cũng nằm trong giới hạn. Nếu body không có `Content-Length` hoặc bị truyền theo cách khác, logic vẫn phải **đếm byte thật nhận được**.

### 3.3. Giới hạn khi đang đọc

Cách kiểm tra bền vững cho raw upload:

```text
maxBytes = 100 MiB
received = 0
for each chunk:
    if chunkLength > maxBytes - received:
        reject and stop consuming/processing according to server policy
    process or write chunk
    received += chunkLength
```

Dùng phép so `chunkLength > maxBytes - received` sau khi đã xác minh `received ≤ maxBytes` giúp tránh overflow khi cộng `received + chunkLength`. Không đợi đọc toàn file vào `byte[]` rồi mới kiểm tra size.

### 3.4. `413 Content Too Large` và các status liên quan

| Status | Tình huống hay gặp | Không nên nhầm với |
|---|---|---|
| **`413 Content Too Large`** | Request content vượt giới hạn server cho phép. | `416` của Range GET. |
| **`431 Request Header Fields Too Large`** | Tổng/đơn lẻ header fields vượt giới hạn. | Kích thước file upload. |
| **`414 URI Too Long`** | Request-target/URI dài không được xử lý. | Raw body 1 GiB. |
| **`400 Bad Request`** | Request sai cú pháp hoặc framing malformed. | Mọi upload quá lớn đều là `400`. |
| **`408 Request Timeout`** | Server không nhận đủ request trong khoảng thời gian chờ thích hợp. | Content quá lớn mặc định. |
| **`429 Too Many Requests`** | Vượt rate limit/quota request. | Tệp đơn lẻ quá kích thước. |
| **`507 Insufficient Storage`** | Server không đủ dung lượng để hoàn thành yêu cầu theo semantics thích hợp. | Mọi disk full đều phải là `507`. |
| **`416 Range Not Satisfiable`** | Một Range request không được đáp ứng. | Giới hạn kích thước request upload. |

`413` là status chuẩn cho **request content quá lớn**; RFC 9110 cho phép server đóng kết nối hoặc đưa thông tin retry trong một số trường hợp. Không cố giữ kết nối và đọc vô hạn sau khi đã vượt policy; cách cleanup/drain phụ thuộc HTTP version, keep-alive và framework.

### 3.5. Một response lỗi chưa chắc tới được client

Nếu client đang gửi body rất lớn và server từ chối giữa chừng, client có thể:

- Nhận final HTTP `413`.
- Thấy kết nối đóng/reset hoặc upload write error.
- Không nhận được response hoàn chỉnh do mạng/stream bị ngắt.

Client không được tự gán status `413` khi **không có final response**; lỗi transport và HTTP response là hai sự kiện khác nhau.

## 4. HTTP framing không đồng nghĩa với ứng dụng streaming

### 4.1. HTTP/1.1 có `Content-Length`

```http
POST /v1/files/raw HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[đúng 1048576 byte content trong request hoàn chỉnh]
```

`Content-Length` giúp xác định số byte content kỳ vọng của request, nhưng **không yêu cầu** app giữ toàn bộ content trong bộ nhớ. Server có thể đọc dần từng 64 KiB.

### 4.2. HTTP/1.1 dùng chunked transfer coding

Ví dụ message body truyền bằng các chunk:

```http
POST /v1/files/raw HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Ví dụ này minh họa dữ liệu `Wikipedia` (4 + 5 = 9 byte), với framing CRLF bắt buộc **không hiển thị trực quan đầy đủ**. Chunk sizes `4`, `5`, `0` và CRLF thuộc **HTTP/1.1 transfer framing**, không phải byte của tệp sau khi server giải mã transfer coding.

**Chunked không phải HTTP `Range`**, không phải multipart, và không bảo đảm Java controller đang streaming: một proxy hoặc framework vẫn có thể buffer toàn bộ body dù HTTP/1.1 dùng chunked.

**Không phát đồng thời `Content-Length` và `Transfer-Encoding` trong cùng message theo cách tự tạo framing mâu thuẫn.** Với request có framing bất thường, dùng HTTP server/parser chuẩn và xử lý an toàn để tránh request smuggling.

### 4.3. HTTP/2 và HTTP/3

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Header framing | Header lines và HTTP/1.1 message syntax. | HEADERS frames/HPACK. | HEADERS frames/QPACK. |
| Content transmission | Body framing HTTP/1.1; chunked khi thích hợp. | DATA frames trên streams. | DATA frames trên QUIC streams. |
| `Content-Length` | Có thể hiện diện theo semantics. | Có thể hiện diện khi đúng byte length. | Có thể hiện diện khi đúng byte length. |
| Chunked transfer coding | Có trong HTTP/1.1. | **Không dùng `Transfer-Encoding: chunked`**. | **Không dùng `Transfer-Encoding: chunked`**. |
| `Range` và `Content-Range` | Các byte offsets thuộc selected representation. | Cùng ngữ nghĩa. | Cùng ngữ nghĩa. |

**DATA frame ≠ file chunk của ứng dụng.** Khung DATA do giao thức tạo có thể cắt tại vị trí khác với chunk upload, multipart part hoặc byte range.

### 4.4. `Expect: 100-continue` giúp tránh gửi body vô ích

Với request lớn, client HTTP/1.1 có thể gửi headers chứa:

```http
Expect: 100-continue
```

Client chờ một khoảng phù hợp trước khi gửi body; server có thể trả **`100 Continue`** để báo tiếp tục gửi hoặc **một final status như `413`/`401`** từ sớm khi đã biết request không được chấp nhận. Nhưng:

- **`100 Continue` không xác nhận upload đã thành công**, chỉ là informational response.
- Client có thể gửi body sau thời gian chờ nếu chưa thấy `100` hoặc final response.
- Proxy/framework có thể có chính sách riêng, nên vẫn phải giới hạn byte trong khi nhận.
- `Expect` không thay thế authentication, disk quota hay việc đếm actual bytes.

### 4.5. `Content-Encoding` và chuyện streaming giải nén

`Content-Encoding: gzip` không nói rằng ứng dụng **phải giữ toàn bộ dữ liệu giải nén** trong RAM. Một decoder có thể xử lý theo luồng, nhưng vẫn cần:

- Giới hạn **compressed bytes** đầu vào.
- Giới hạn **decompressed bytes** đầu ra.
- Giới hạn **CPU/thời gian** và compression ratio.
- Loại bỏ dữ liệu tạm khi giải nén thất bại.
- Xác định byte nào được tính hash/range trước và sau content coding.

Với ZIP, TAR hoặc các container file, việc giải nén toàn bộ vào bộ nhớ hay ổ đĩa trước khi kiểm tra entries cũng nguy hiểm. Đây là **tầng xử lý nội dung ứng dụng**, không đơn giản là message framing của HTTP.

## 5. Upload raw body qua Servlet: đọc đến đâu, kiểm tra đến đó

Một API có thể nhận **toàn bộ request body là một file**, không dùng `multipart/form-data`:

```http
POST /v1/uploads/raw HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/octet-stream
Content-Length: 1048576

[byte file]
```

Khi chọn contract này, endpoint cần biết metadata (tên gợi ý, media type, checksum, idempotency key...) được gửi qua **headers hoặc bước tạo upload session riêng**, với validation phù hợp. Một header filename từ client vẫn là **dữ liệu không đáng tin**, không được dùng trực tiếp làm filesystem path.

### 5.1. Controller Spring MVC nhận raw stream có giới hạn

Ví dụ Java 17+ và Spring Boot 3/Spring MVC, dùng một **service lưu trữ do ứng dụng tự cung cấp**:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.Principal;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

record UploadReceipt(String objectId, long sizeBytes) {}

interface UploadStorage {
    void requireUploadPermission(Principal caller);
    UploadReceipt publishValidated(
            Path stagingFile, long size, Principal caller)
            throws IOException;
}

@RestController
class RawUploadController {
    // Ví dụ. Directory phải được cấp quyền, kiểm soát quota và tạo sẵn.
    private static final Path STAGING =
            Path.of("/srv/app-upload-staging");
    private static final long LIMIT = 32L * 1024 * 1024; // 32 MiB
    private final UploadStorage storage;

    RawUploadController(UploadStorage storage) {
        this.storage = storage;
    }

    @PostMapping(
        path = "/v1/uploads/raw",
        consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE)
    ResponseEntity<UploadReceipt> upload(HttpServletRequest request)
            throws IOException {
        Principal caller = request.getUserPrincipal();
        storage.requireUploadPermission(caller);

        long declared = request.getContentLengthLong();
        if (declared > LIMIT) {
            throw new ResponseStatusException(
                    HttpStatus.valueOf(413), "Upload exceeds limit");
        }

        Path temp = Files.createTempFile(STAGING, "raw-", ".part");
        try {
            long received = 0;
            try (InputStream in = request.getInputStream();
                 OutputStream out = Files.newOutputStream(
                     temp, StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {
                byte[] buffer = new byte[64 * 1024];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n == 0) continue;
                    // Chống vượt giới hạn, kể cả khi Content-Length vắng mặt.
                    if (n > LIMIT - received) {
                        throw new ResponseStatusException(
                            HttpStatus.valueOf(413),
                            "Upload exceeds limit");
                    }
                    out.write(buffer, 0, n);
                    received += n;
                }
            }

            if (declared >= 0 && declared != received) {
                throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Body length mismatch");
            }

            // Service phải validate content, quota và publish an toàn.
            UploadReceipt result =
                    storage.publishValidated(temp, received, caller);
            return ResponseEntity.status(HttpStatus.CREATED).body(result);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

Đây là **mẫu minh họa chính sách và byte counting**, không phải một endpoint production hoàn chỉnh. `UploadStorage` là interface giả định, phải thực hiện virus/content checks phù hợp, quota, object-level authorization, lưu trữ bền vững/atomic publication, metadata và audit. Cần cấu hình directory tạm có quyền chặt, dung lượng hữu hạn và quy tắc cleanup khi process crash.

**Những điểm kỹ thuật cần hiểu:**

- `request.getContentLengthLong()` có thể trả **-1** nếu độ dài chưa biết; trường hợp đó vẫn đếm byte thực nhận trong vòng lặp.
- `n > LIMIT - received` ngăn vượt giới hạn, đồng thời tránh overflow do cộng trước.
- `Files.createTempFile` tạo một file tạm độc lập cho request; không dùng original filename làm đường dẫn.
- Nếu ghi đầy ổ đĩa hoặc đọc request body lỗi, `IOException` có thể xuất hiện; file tạm vẫn cần cleanup.
- Một `ResponseStatusException(413)` khi đang đọc body không bảo đảm client sẽ thấy status; server/proxy có thể đóng stream/kết nối.
- Lớp trước controller (ingress, HTTP server) có thể đã buffer một phần hoặc toàn bộ body. **Controller đọc stream không chứng minh end-to-end streaming**.
- Nếu cần nhận file hơn 32 MiB, hãy đổi **hợp đồng giới hạn ở tất cả các tầng**; đừng xóa giới hạn và hy vọng buffer nhỏ giải quyết mọi thứ.

### 5.2. Tránh `InputStream.readAllBytes()` và `byte[]`

So sánh:

```java
// Dễ OOM: giữ mọi byte của request trong RAM.
byte[] payload = request.getInputStream().readAllBytes();

// Tốt hơn cho file lớn: đọc và xử lý theo buffer cố định,
// có byte counter, deadline, quota và cleanup.
byte[] buffer = new byte[64 * 1024];
int n;
while ((n = input.read(buffer)) != -1) {
    if (n == 0) continue;
    // validate quota; then write exactly n bytes
    output.write(buffer, 0, n);
}
```

Trong code thực, **kiểm tra byte limit trước `output.write`**, như controller ở trên. Ví dụ thứ hai chỉ diễn đạt ý tưởng luồng đọc/ghi, chưa đầy đủ policy.

### 5.3. Không được tin `Content-Length` là “file thực nhận”

| Trường hợp | Cần xử lý |
|---|---|
| `Content-Length` lớn hơn policy | Có thể từ chối sớm, `413` khi thích hợp. |
| Không có `Content-Length` | Đếm byte khi đọc; không suy body bằng 0. |
| Đọc bị ngắt trước khi hoàn tất | Không publish object thiếu byte. |
| Byte thực vượt policy | Dừng và hủy tệp tạm; phản hồi theo tình trạng kết nối. |
| Body kết thúc nhưng metadata/length không phù hợp | Xử lý malformed/truncated request hoặc lỗi framing thích hợp. |
| HTTP parser đã xác định framing mâu thuẫn | Dùng hành vi của container/parser chuẩn; không tự viết HTTP framing bên trong controller. |

### 5.4. Trả `201` chỉ sau khi object đã được lưu hợp lệ

Nếu API có semantics “POST tạo một resource”, `201 Created` chỉ nên được dùng sau khi điều kiện tạo resource đã hoàn thành theo contract, không phải ngay khi socket nhận được byte cuối. Nếu upload chỉ được xếp vào hàng đợi scan/processing, `202 Accepted` có thể phù hợp hơn, kèm trạng thái xử lý riêng. Một raw upload **không tự động luôn là `201`**; status do contract nghiệp vụ quyết định.

### 5.5. Client hủy giữa upload

Người dùng đóng trình duyệt sau khi gửi 70% body. Server không nên giữ 70% đó như một file hoàn chỉnh hoặc gắn `status=READY`. Cần cleanup hoặc một **upload session** có trạng thái `IN_PROGRESS`, timeout và quy tắc resume chuyên biệt. **HTTP `Range` của GET không định nghĩa upload resume**; nếu upload có thể tiếp tục, thiết kế offset/session/chunk API riêng.

## 6. Multipart: framework có thể buffer/spool trước khi controller chạy

`multipart/form-data` phù hợp với file **kèm metadata form**. Ở Spring MVC, `MultipartFile` tiện lợi, nhưng việc controller nhận object đó không có nghĩa tệp “đang được đọc byte-by-byte trực tiếp từ network” tại thời điểm method chạy.

### 6.1. Ví dụ cấu hình giới hạn multipart trong Spring Boot

```yaml
spring:
  servlet:
    multipart:
      enabled: true
      max-file-size: 100MB
      max-request-size: 110MB
      file-size-threshold: 0B
      location: /srv/app-upload-staging
```

**Đây là ví dụ cấu hình, không phải mô tả mặc định của Spring Boot.** Hãy xác minh cú pháp đơn vị kích thước, phiên bản framework, resolver đang dùng và cấu hình thực ở container. Các ý chính:

- `max-file-size`: giới hạn cho **một file**.
- `max-request-size`: giới hạn cho **toàn multipart request**, gồm file(s) và form overhead.
- `file-size-threshold`: ngưỡng ghi multipart file content xuống disk thay vì giữ trong memory theo cơ chế servlet/container được dùng.
- `location`: nơi đặt temporary multipart files; đường dẫn phải tồn tại, writable và có disk quota.

Giới hạn ở ingress/proxy, Servlet container, quota người dùng và storage **vẫn cần được cấu hình đồng bộ**. Đừng coi hai property Spring là bộ bảo vệ toàn hệ thống.

### 6.2. Upload controller với `MultipartFile`

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@RestController
class MultipartUploadController {
    private static final long FILE_LIMIT = 32L * 1024 * 1024;
    private final ValidatedFileStorage storage;

    MultipartUploadController(ValidatedFileStorage storage) {
        this.storage = storage;
    }

    @PostMapping(
        path = "/v1/uploads/form",
        consumes = "multipart/form-data")
    ResponseEntity<String> upload(
            @RequestParam("file") MultipartFile file)
            throws IOException {
        if (file.isEmpty()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Missing or empty file");
        }
        if (file.getSize() > FILE_LIMIT) {
            throw new ResponseStatusException(
                    HttpStatus.valueOf(413), "File exceeds limit");
        }
        try (InputStream in = file.getInputStream()) {
            String id = storage.storeBoundedAndAuthorized(
                    in, FILE_LIMIT);
            return ResponseEntity.status(HttpStatus.CREATED).body(id);
        }
    }
}
```

`ValidatedFileStorage` là **dependency giả định** phải xử lý auth/quota, đọc có giới hạn, kiểm tra nội dung và lưu an toàn. Ví dụ controller minh họa cách **không gọi `file.getBytes()`**. Với file rỗng, code trên đang **chọn chính sách từ chối bằng `400`** để ngắn gọn; trong API thật có thể cho phép file rỗng theo contract. `413` chỉ dành cho trường hợp vượt size limit thích hợp, không phải mọi trường hợp thiếu file.

Quan trọng: **`MultipartFile.getInputStream()` chỉ giúp đọc file part theo dòng**. Servlet multipart resolver có thể đã parse và spool toàn bộ part lên đĩa **trước khi controller vào method**. Vì vậy **kích thước upload phải được chặn ở resolver và ingress** chứ không chỉ trong controller.

### 6.3. `file.getBytes()` và `transferTo()` khác nhau thế nào?

```java
// Không nên với file lớn: tạo byte[] cho toàn file part.
byte[] bytes = file.getBytes();
```

Trong khi đó:

```java
// Có thể dùng để chuyển một MultipartFile đã được framework nhận.
file.transferTo(serverControlledTarget);
```

`transferTo` có thể thực hiện move/copy theo implementation và container. Nó **không thay thế** bước xác thực, kiểm tra file thực, quota, format/virus scans, object identity và cleanup; cũng không chứng minh request được stream trực tiếp từ network tới target.

Không dùng:

```java
// KHÔNG AN TOÀN: original filename do caller gửi.
Path target = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(target);
```

Tên tệp gốc có thể chứa path separators, Unicode gây nhầm lẫn, tên trùng hoặc ký tự không hợp lệ. Hãy tạo storage key server kiểm soát và lưu filename chỉ như **metadata đã chuẩn hóa**.

### 6.4. Multipart nhỏ nhưng rất nhiều parts

Một request có 10.000 phần nhỏ có thể vượt mức chịu tải của parser/metadata dù từng file part đều nhỏ hơn `max-file-size`. Ngoài byte limit, cần giới hạn:

- Số fields và số file parts.
- Độ dài tên field, filename và part headers.
- Tổng request body.
- CPU/time parsing và kích thước metadata.
- Số temporary files/inodes.

Khả năng cấu hình từng giới hạn thay đổi theo Servlet container và multipart library. Phải kiểm tra **đúng stack đang triển khai**; không bịa ra một property Spring duy nhất sẽ kiểm soát toàn bộ.

### 6.5. Multipart vs raw streaming: chọn theo bài toán

| Tiêu chí | Raw `application/octet-stream` | `multipart/form-data` |
|---|---|---|
| Dữ liệu chính | Một body file trực tiếp. | Một hoặc nhiều part, có metadata form. |
| Metadata | Header hoặc API/session phụ. | Field của form, part headers. |
| Streaming | Có thể đọc `ServletInputStream` ngay trong controller. | Có thể đã spool trước controller tùy resolver. |
| Giới hạn | App raw byte counter + ingress/container. | Multipart parser limits + ingress + app/storage quota. |
| Rủi ro chính | Đọc unlimited, stream bị cắt, request kéo dài. | Temp disk exhaustion, nhiều parts, parser overhead. |
| Khi nên chọn | Large object upload với protocol rõ ràng. | Form upload truyền thống, file kèm các field nhỏ. |

Với tệp rất lớn, có thể cân nhắc **direct-to-object-storage upload** bằng URL có chữ ký hoặc upload session chia part. Khi đó app server không phải proxy toàn bộ byte; tuy nhiên nó vẫn phải quản lý **quyền, quota, session, completion verification và lifecycle**.

## 7. Download file lớn: không xây `byte[]` cho toàn response

Trường hợp tải xuống cũng cần streaming. Server phải:

1. Xác thực caller và kiểm tra quyền file.
2. Chọn **một object/version ổn định**.
3. Xác định media type, content coding, ETag/Last-Modified khi phù hợp.
4. Stream đúng byte từ storage tới response, dùng buffer hữu hạn.
5. Xử lý timeout/client disconnect và không giả vờ đã gửi đủ khi stream đứt.

### 7.1. Spring MVC `ResponseEntity<Resource>`

Với tệp trên filesystem ổn định:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(Path immutablePath, String safeFilename,
                     String strongEtag, MediaType mediaType) {}

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final DownloadCatalog catalog;

    FileDownloadController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Catalog xác thực principal, kiểm tra quyền và trả object bất biến.
        DownloadAsset asset = catalog.findReadable(id);
        Resource resource =
                new FileSystemResource(asset.immutablePath());
        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.mediaType())
                .eTag(asset.strongEtag())
                .header("Content-Disposition", disposition.toString())
                .header("Accept-Ranges", "bytes")
                .body(resource);
    }
}
```

`DownloadCatalog` là **service giả định**, không phải class Spring có sẵn. Cần bảo đảm object path do server quản lý, immutable/snapshot, metadata đúng và authorization. Với kiểu `Resource` thích hợp, converter của Spring MVC **có thể** hỗ trợ byte ranges, nhưng phải test **đúng phiên bản Spring/container** và sự kết hợp với preconditions/`If-Range`. Chỉ thêm header `Accept-Ranges: bytes` **không bảo đảm** controller thực tế xử lý `206` đúng.

### 7.2. `StreamingResponseBody` để chủ động xuất theo dòng

Một ví dụ dành cho download **toàn file**, không tự triển khai Range:

```java
import java.io.InputStream;
import java.nio.file.Files;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
class FullFileStreamController {
    private final DownloadCatalog catalog;

    FullFileStreamController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/v1/files/current/full")
    ResponseEntity<StreamingResponseBody> download() {
        DownloadAsset asset = catalog.currentReadableImmutable();

        StreamingResponseBody stream = output -> {
            try (InputStream in =
                         Files.newInputStream(asset.immutablePath())) {
                byte[] buffer = new byte[64 * 1024];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n > 0) output.write(buffer, 0, n);
                }
            }
        };

        return ResponseEntity.ok()
                .contentType(asset.mediaType())
                .eTag(asset.strongEtag())
                .body(stream);
    }
}
```

Đây là code **minh họa** với `DownloadCatalog`/`DownloadAsset` được định nghĩa như service/domain model riêng. File nên là immutable hoặc có snapshot. **`StreamingResponseBody` không tự tạo `206`/`Content-Range` cho `Range`**; nếu endpoint cần resume, phải dùng cơ chế Range được kiểm chứng hoặc tự hiện thực correct partial responses.

Với Spring MVC, streaming asynchronous có thể cần cấu hình **task executor/async timeout** phù hợp; nếu có nhiều tải dài mà mỗi stream chiếm worker thread, server vẫn cạn threads dù heap không đầy.

### 7.3. Khi nào công bố `Content-Length`?

Nếu server biết chính xác số byte representation sẽ gửi, `Content-Length` giúp client dự đoán tiến độ và phát hiện truncated response. Nhưng nếu content sẽ bị thay đổi/encode/compress trên đường truyền, hoặc không biết tổng độ dài thực, **không tự gắn một Content-Length cũ**.

Ở HTTP/1.1, server có thể sử dụng message framing thích hợp khi không biết length trước. Ở HTTP/2/3, body được truyền qua DATA frames. Trong mọi trường hợp, **ứng dụng vẫn phải quản lý số byte thực ghi**, và client cần biết khi response không hoàn tất.

### 7.4. “Zero-copy” là một tối ưu, không phải hợp đồng HTTP

Một số server/OS có cơ chế `sendfile`/zero-copy, giảm số lần copy giữa user space và kernel khi gửi file tĩnh. Tối ưu này phụ thuộc container, TLS, filesystem và cấu hình; không được xem nó như bảo đảm một controller bất kỳ dùng 0 byte RAM. Streaming với buffer hữu hạn vẫn là mô hình đúng về bộ nhớ dù không có zero-copy.

### 7.5. Không lộ file bằng `Range` hoặc HEAD

Một request `Range: bytes=0-0` chỉ yêu cầu 1 byte nhưng vẫn phải qua **object-level authorization**. `HEAD` hoặc `416 Content-Range: bytes */N` cũng có thể làm lộ độ dài tệp; metadata cần chịu cùng chính sách quyền với download.

## 8. Java `HttpClient`: tải response lớn mà không giữ body trong RAM

Java 11+ có `java.net.http.HttpClient` với nhiều `BodyHandler`. Cách chọn handler ảnh hưởng trực tiếp tới memory, file I/O và thời điểm biết status response.

### 8.1. So sánh `BodyHandlers`

| Handler | Hành vi thường dùng | Điểm cần lưu ý |
|---|---|---|
| `ofByteArray()` | Thu tất cả response content thành `byte[]`. | **Không phù hợp** cho tệp có thể rất lớn. |
| `ofString()` | Tạo `String` từ response content. | Dành cho text nhỏ; thêm chi phí decode/bộ nhớ. |
| `ofFile(path)` | Ghi response content vào file do handler quản lý. | Cần kiểm tra status và tránh ghi nhầm error/`200` vào file tạm có dữ liệu. |
| `ofInputStream()` | Cung cấp `InputStream` để ứng dụng đọc dần. | Có thể kiểm tra response status/headers rồi quyết định chỗ ghi, nhưng phải **đóng stream**. |
| `ofPublisher()` | Cung cấp publisher của các byte buffers. | Hữu ích với subscriber/backpressure, cần quản lý subscription và lỗi. |
| `discarding()` | Bỏ nội dung response. | Phù hợp khi chủ động không cần body; vẫn phải xử lý status. |

Đừng chọn handler chỉ vì code ví dụ ngắn. Một request `Range: bytes=N-` có thể nhận **`200 OK` với toàn file** nếu server bỏ qua Range hoặc `If-Range` không khớp. `ofByteArray()` có thể khiến một “resume request” bất ngờ chiếm RAM tương ứng **full file**.

### 8.2. Ví dụ client tải toàn bộ response vào file tạm với byte limit

Ví dụ Java 17+:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class BoundedFileDownload {
    private static final long MAX_BYTES = 256L * 1024 * 1024;

    public static long downloadFull(URI uri, Path stagingFile)
            throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream in = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Expected full 200; got " + response.statusCode());
            }

            long declared = response.headers()
                    .firstValueAsLong("Content-Length")
                    .orElse(-1L);
            if (declared > MAX_BYTES) {
                throw new IllegalStateException("Response too large");
            }

            long written = 0;
            try (OutputStream out = Files.newOutputStream(
                    stagingFile,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
                byte[] buffer = new byte[64 * 1024];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    if (n == 0) continue;
                    if (n > MAX_BYTES - written) {
                        throw new IllegalStateException(
                                "Response exceeded byte limit");
                    }
                    out.write(buffer, 0, n);
                    written += n;
                }
            }

            if (declared >= 0 && declared != written) {
                throw new IllegalStateException("Truncated response");
            }
            return written;
        }
    }
}
```

**Hạn chế cố ý của ví dụ:** Đây là **full download**, chưa hỗ trợ resume, redirects hay checksum, chưa cleanup file khi có lỗi và chưa validate content coding/representation có thật là identity. `stagingFile` phải là đường dẫn **được ứng dụng tạo và kiểm soát**, không phải filename từ header. Chỉ sau khi hash/format/quota/integrity đạt mới publish file.

`ofInputStream()` giúp ứng dụng quyết định theo status trước khi copy. Nhưng nó không tự giải quyết timeout, idle connection, stop/cancel, disk quota, checksum hoặc nội dung bị intermediary biến đổi.

### 8.3. Streaming không loại trừ disk full

`Files.newOutputStream` có thể lỗi khi ổ đĩa đầy, quyền ghi thay đổi hoặc media storage hỏng. Khi đó cần:

1. Đóng input/body stream để giải phóng HTTP connection resources.
2. Đóng file stream.
3. Xóa hoặc đánh dấu file tạm bị lỗi.
4. Không ghi metadata “download completed”.
5. Nếu retry, tính lại trạng thái từ **byte đã được xác minh**, không chỉ từ số byte HTTP đã nhận.

### 8.4. Tải tiếp bằng `Range` không được append theo status 2xx

Với một file tạm đã có N byte, request:

```http
GET /files/large.bin HTTP/1.1
Host: api.example.test
Range: bytes=104857600-
If-Range: "large-file-v3"
Accept-Encoding: identity

```

Khi nhận `206`, cần parse `Content-Range`, xác minh `first == N`, total, validator và body. Khi nhận `200`, phải **khởi tạo/tải lại toàn bộ representation**; không append vào file cũ. `416` không tự chứng minh file đã hoàn tất. Đọc headers xong rồi mới chọn ghi/append/truncate.

### 8.5. HTTP error body cũng có thể lớn

Ngay cả với response `400`/`413`/`500`, đừng đọc vô hạn body lỗi vào RAM chỉ để log. Có thể đọc tối đa vài KiB để ghi nhận message, sau đó đóng stream. Cần che token, PII, signed URLs và byte tệp khỏi log.

## 9. Spring WebFlux: backpressure, `DataBuffer` và giới hạn codec

Spring WebFlux dùng luồng reactive, thích hợp cho một số workload có nhiều kết nối I/O mà không muốn **mỗi luồng đọc cần một thread chặn riêng**. Nhưng reactive không tự có nghĩa là “không buffering”.

### 9.1. Vì sao `Mono<byte[]>`/`Mono<String>` vẫn có thể OOM?

Nếu controller gom toàn bộ request body bằng `collectList()`, `DataBufferUtils.join(...)` hoặc decode thành một object rất lớn, nó vẫn có thể giữ nhiều byte trong RAM. Việc code trả `Mono` hay `Flux` không làm thay đổi bản chất **aggregate toàn body**.

Một số codecs có ngưỡng buffer trong memory và có thể phát sinh `DataBufferLimitException` khi vượt giới hạn. Cấu hình `maxInMemorySize` áp dụng cho **những thao tác codec/buffering tương ứng**, không phải một giới hạn tổng cho mọi raw streaming route.

### 9.2. Luồng `Flux<DataBuffer>` cần tiêu thụ có kiểm soát

Sơ đồ khái niệm:

```mermaid
flowchart LR
    A["Network DATA/body bytes"] --> B["Flux<DataBuffer>"]
    B --> C["Kiểm tra accumulated byte limit"]
    C --> D["Backpressure-aware file/storage writer"]
    D --> E["Finalize, validate, commit"]
```

Một pipeline reactive đúng cần:

- Kiểm tra **total bytes đã đọc**, không chỉ `Content-Length`.
- Ghi theo luồng tới disk/object storage với tốc độ tiêu thụ thực.
- Không `collectList` toàn file hoặc tạo queue không giới hạn.
- Quản lý **release/retain** của `DataBuffer` theo contract API, kể cả lỗi, cancel và discard.
- Không chặn Netty event-loop bằng `Files.write`, virus scan, JDBC hoặc code CPU-intensive tùy tiện.
- Cleanup file tạm khi publisher bị cancel/error.

### 9.3. `DataBufferUtils.write` không tự hoàn thành chính sách upload

Spring có tiện ích `DataBufferUtils.write(...)` để chuyển dữ liệu từ publisher ra file/stream. Nhưng người triển khai vẫn phải thiết kế:

1. Limit trên tổng byte **đã đi qua** pipeline.
2. Xử lý `DataBuffer` sở hữu/release đúng.
3. Quản lý cancellation/error và temp-file cleanup.
4. Ghi có quota, timeout và backpressure.
5. Kiểm tra checksum/content type/virus scan, quyền và công bố object đúng trạng thái.

Một đoạn như `request.getBody().collectList()` không được coi là streaming an toàn chỉ vì nguồn là `Flux<DataBuffer>`.

### 9.4. Backpressure là gì?

Nếu writer chỉ ghi ổ đĩa được 10 MiB/s nhưng inbound stream có thể đạt 100 MiB/s, hệ thống cần **làm chậm upstream** hoặc giới hạn hàng đợi để dữ liệu không chất đống trong memory.

Backpressure cho phép downstream biểu đạt khả năng tiêu thụ, nhưng:

- Không thay thế disk quota.
- Không ngăn malicious client gửi rất chậm (*slow upload*).
- Không tự giới hạn kích thước object.
- Không bảo đảm mọi connector/proxy phía trước đều truyền backpressure end-to-end.
- Không miễn trừ trách nhiệm cleanup khi client disconnect.

### 9.5. Cần biết chỗ nào đang **blocking**

| Công việc | Rủi ro trong reactive/event loop | Biện pháp |
|---|---|---|
| Đọc/ghi file bằng blocking stream | Event-loop bị chặn. | Dùng API phù hợp hoặc scheduler dành cho blocking I/O. |
| Virus scanning CPU-heavy | Làm giảm khả năng xử lý các stream khác. | Tách sang worker/resource pool giới hạn. |
| Hash SHA-256 toàn file | Tốn CPU theo byte, dù không cần nhiều RAM. | Giới hạn concurrency, có thể thực hiện theo luồng. |
| Gọi database đồng bộ | Blocking request path. | Driver/reactive adapter phù hợp hoặc isolate. |
| Tạo `byte[]`/`String` từ toàn body | RAM vẫn tăng theo file. | Stream + giới hạn aggregate size. |

Chọn Spring MVC hay WebFlux theo hạ tầng, loại storage, chiến lược thread/concurrency và kỹ năng vận hành. Không có lý do mặc định phải chuyển toàn bộ hệ thống sang reactive chỉ để gửi một tệp lớn; Servlet streaming với giới hạn đúng cũng có thể đáp ứng.

## 10. Range, `206` và resume giúp giảm băng thông cho download lớn

Với file lớn đã tải dở, `Range` có thể tránh tải lại những byte đã xác minh. Nhưng nó không phải một cách **loại bỏ giới hạn bộ nhớ** nếu client vẫn dùng `BodyHandlers.ofByteArray()` hoặc server vẫn buffer toàn response.

### 10.1. Tính toán một đoạn thực tế

Giả sử selected representation dài **1.048.576.000 byte** (1.000 MiB). Client đã lưu đúng **524.288.000 byte** đầu (500 MiB). Byte còn thiếu đầu tiên là offset 524.288.000.

```http
GET /files/big.iso HTTP/1.1
Host: api.example.test
Range: bytes=524288000-
If-Range: "iso-v4"
Accept-Encoding: identity

```

Nếu validator còn khớp, server xử lý Range có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 524288000-1048575999/1048576000
Content-Length: 524288000
ETag: "iso-v4"

[524288000 byte của cùng selected representation]
```

Client phải **stream 500 MiB còn lại vào đúng offset**, không giữ toàn bộ 500 MiB trong RAM. `Content-Length` phản ánh chiều dài **response content hiện tại**; `Content-Range` phản ánh total representation.

### 10.2. Nếu file thay đổi giữa các lần tải

Khi `If-Range` không khớp, server bỏ qua Range và thường trả full `200`. Client **không append full response vào file cũ**; nó phải tạo file tạm mới cho representation mới. Một ETag mạnh phải phản ánh đúng selected representation, không được chỉ dựa vào filename/size khi byte có thể đổi.

### 10.3. Nếu server trả `416`

Với file dài `N`, request `Range: bytes=N-` không còn byte để phục vụ. `416` có thể mang `Content-Range: bytes */N`. Client không nên lập tức tuyên bố download hoàn tất chỉ vì local file length cũng bằng N; file có thể chứa khoảng trống, byte trùng hoặc data của version khác. Cần kiểm tra **validator, byte coverage và integrity**.

### 10.4. Một `206` vẫn có thể bị cắt giữa chừng

Headers có thể khai 500 MiB nhưng kết nối ngắt sau 300 MiB thực nhận. Đừng tăng checkpoint theo byte **dự kiến**. Chỉ giữ phần đã ghi và xác minh, retry từ offset thực còn thiếu. Một response đã commit `206` không thể chuyển thành `500` giữa body.

### 10.5. Nhiều khoảng và `multipart/byteranges`

```http
Range: bytes=0-99,100000-100099
```

Server có thể trả `206` với `Content-Type: multipart/byteranges; boundary=...`; mỗi part có `Content-Range`. Body response chứa cả **MIME boundary/headers**, không phải chỉ 200 byte hữu ích. Nếu downloader chỉ hỗ trợ một prefix liên tục, hãy yêu cầu **một phạm vi** thay vì tự xử lý multipart phức tạp.

### 10.6. Truyền theo dòng qua object storage và CDN

Một CDN có thể lấy toàn object từ origin rồi phục vụ Range cho client; một reverse proxy có thể buffer body; object storage có thể hỗ trợ Range trực tiếp. Để biết memory và egress thực sự đi qua chặng nào, phải:

- Kiểm tra cấu hình proxy **request/response buffering**.
- Quan sát response headers cuối và byte thực gửi.
- Kiểm tra HTTP caching/ETag/Vary/content coding khi cache partial responses.
- Đo disk/network I/O ở origin và edge.
- Kiểm thử end-to-end thay vì chỉ thử controller trực tiếp.

### 10.7. Không coi một Range nhỏ là chi phí hệ thống nhỏ

Một request `Range: bytes=0-0` trả một byte nhưng vẫn tốn authentication, rate limiting, cache lookup, connection/TLS và có thể random I/O trên object lớn. Hàng nghìn ranges một byte có thể là **range flood**. Server cần giới hạn số request/ranges và chi phí, không chỉ response content length.

## 11. Tính ngân sách RAM, ổ tạm, băng thông và concurrency

Streaming giúp giảm bộ nhớ theo **file size**, nhưng không loại bỏ bài toán số lượng request và thời gian giữ tài nguyên.

### 11.1. Ví dụ năng lực cho 100 upload đồng thời

Giả sử hệ thống cho phép:

- Upload file tối đa **100 MiB**.
- Có tối đa **100 upload đồng thời**.
- Mỗi upload dùng buffer ứng dụng **64 KiB**.
- Multipart spooling hoặc raw upload dùng ổ tạm.

**Bộ nhớ riêng của 100 buffer:**

\[
100\times 64\ \mathrm{KiB} = 6\,400\ \mathrm{KiB}
\approx 6{,}25\ \mathrm{MiB}.
\]

**Dung lượng file tạm nếu cả 100 upload cùng gần chạm giới hạn:**

\[
100\times 100\ \mathrm{MiB}=10\,000\ \mathrm{MiB}
\approx 9{,}77\ \mathrm{GiB}.
\]

Tức là RAM dành cho những buffer được nêu chỉ khoảng vài MiB, trong khi temporary disk có thể cần **xấp xỉ 10 GiB cộng overhead**. Cộng thêm server buffers, TLS, threads, metadata, pending uploads và object staging.

Nếu vùng tạm chỉ có 4 GiB, hệ thống có thể hết ổ **dù endpoint hoàn toàn không gọi `readAllBytes()`**.

### 11.2. Giới hạn concurrency không phải chỉ giới hạn thread

Một upload dùng một worker thread trong mô hình blocking cũng có thể giữ:

- Kết nối client lâu, có thể vài phút/giờ.
- Socket buffer và TLS state.
- File descriptor.
- Temporary file và inode.
- Phiên quét virus hoặc giải nén.
- DB connection nếu code giữ transaction sai cách.
- Slot trong thread pool hoặc queue.

Ngay cả WebFlux không dùng một thread cho mỗi kết nối cũng vẫn cần quản lý những nguồn lực trên. **Không giữ transaction database mở suốt thời gian client upload hàng GiB** nếu nghiệp vụ có thể tách lưu object và commit metadata sau.

### 11.3. Băng thông và thời gian upload

Nếu tốc độ upload thực tế là **5 MiB/s**, một tệp **100 MiB** lý tưởng cần:

\[
100\ \mathrm{MiB} / (5\ \mathrm{MiB/s})=20\ \mathrm{s}.
\]

Đây là thời gian **truyền dữ liệu thuần ở tốc độ không đổi**, không tính RTT, TLS, retransmission, network contention, scanning và storage I/O. Nếu client chỉ gửi **10 KiB/s**, cùng tệp cần thời gian lâu hơn hàng trăm lần, có thể giữ tài nguyên quá lâu.

Cần **idle timeout**, **tổng duration budget**, và khi phù hợp **minimum sustained throughput** hoặc chính sách slow-client, nhưng cũng tránh loại bỏ vô lý người dùng trên mạng di động chậm. Không có một ngưỡng chung cho mọi khu vực/mạng.

### 11.4. Bốn loại quota bổ trợ nhau

| Loại quota | Ví dụ chính sách | Đối tượng |
|---|---|---|
| Per-object | Mỗi file tối đa 100 MiB. | Chặn một file quá lớn. |
| Per-request | Tổng multipart body tối đa 110 MiB. | Chặn nhiều parts cộng dồn. |
| Per-tenant | Tối đa 10 GiB đã lưu. | Tránh một tenant chiếm storage. |
| In-flight | Tối đa 4 upload đang chạy per user. | Giữ concurrency trong ngân sách. |

Ngoài ra còn quota egress, tổng requests/s, thời gian, decoded bytes và giới hạn file parts. Số minh họa trên là **chính sách ví dụ**, không phải mặc định hoặc khuyến nghị toàn cục.

### 11.5. Preflight reservation và cleanup

Với upload lớn, có thể dùng bước tạo upload session:

```text
POST /v1/upload-sessions        → kiểm tra auth/quota, cấp upload ID
PUT  /v1/upload-sessions/{id}  → stream bytes/chunks vào staging
POST /v1/upload-sessions/{id}/complete → validate checksum, commit
DELETE /v1/upload-sessions/{id} → cancel và cleanup
```

Đây là **contract ứng dụng minh họa**, không phải chuẩn giao thức HTTP resumable upload bắt buộc. Session cần expiration, idempotency, permission, storage quota và việc kiểm tra tất cả chunks thuộc cùng một object/version.

### 11.6. Upload thẳng tới object storage

Một thiết kế thường hiệu quả:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application API
    participant S as Object storage
    C->>A: Xin upload session / quyền và quota
    A-->>C: Session + upload URL/part specification
    C->>S: Upload bytes trực tiếp theo session
    S-->>C: Storage response / part identifiers
    C->>A: Yêu cầu complete với manifest
    A->>S: Xác minh object/parts/size/checksum
    S-->>A: Metadata verified
    A-->>C: Committed object ID / status
```

Ưu điểm là app server không cần làm data proxy cho nhiều GiB, nhưng **không được để client tự tuyên bố “đã upload xong”** chỉ dựa trên số part nó nghĩ đã gửi. API phải xác minh object storage báo gì, kiểm soát quyền upload, destination bucket/key, content type, tổng bytes và checksum theo yêu cầu. Không log signed upload URLs chưa hết hạn.

### 11.7. Mọi queue đều cần giới hạn

Một server có thể đọc stream vào `ArrayBlockingQueue` có bounded capacity rồi writer xử lý dần. Nếu dùng queue vô hạn và producer nhanh hơn consumer, memory vẫn tăng dù mỗi item chỉ là 64 KiB.

Tương tự, một reactive stream dùng `onBackpressureBuffer` không giới hạn có thể trở thành **buffer toàn upload dạng phân mảnh**. Streaming an toàn yêu cầu **bounded buffering + flow control + cancellation + cleanup**.

## 12. Timeouts và partial failures là một phần của API

### 12.1. Ba thời điểm lỗi cần phân biệt

1. **Trước khi có request body:** server phát hiện `Content-Length` quá lớn, auth sai hoặc header malformed. Có thể gửi final `413`/`401`/`400` sớm.
2. **Đang đọc request body:** byte thực vượt limit, client ngắt, disk full hoặc proxy đóng kết nối. Cần hủy file tạm và rollback metadata.
3. **Đang gửi response body:** client download ngắt hoặc storage lỗi sau khi response headers đã commit. Không thể thay status đã gửi thành một response lỗi JSON mới trong cùng stream.

### 12.2. Không hứa mọi lỗi đều thành một status HTTP

Ví dụ server phát `HTTP/1.1 200 OK` + `Content-Length: 104857600` rồi stream 20 MiB và ổ đĩa nguồn phát lỗi. Server **không thể quay lại đổi response đã commit thành `500`**. Client có thể thấy body ngắn hơn dự kiến hoặc reset, và cần coi download chưa hoàn tất.

Ngược lại, nếu lỗi được phát hiện **trước khi response bắt đầu**, server có thể trả `500`/`503` hoặc status khác thích hợp. Quan trọng là log/correlation ID phân biệt **error trước commit** và **error sau commit**.

### 12.3. Slowloris, slow upload và idle timeout

Một client gửi header/body rất chậm có thể chiếm kết nối trong thời gian dài. Server/proxy nên áp:

- Header read timeout.
- Request body idle timeout.
- Tổng request duration hoặc policy throughput hợp lý.
- Concurrency limit.
- Per-client/per-tenant rate limit.
- Circuit breaker/load shedding khi storage quá tải.

Các giá trị cần thử trên mạng thực và với người dùng hợp pháp, không “cấm mạng chậm” theo một ngưỡng tùy ý.

### 12.4. Client cancellation và cleanup

Khi người dùng hủy:

- Dừng đọc thêm body/không tiêu thụ CPU giải nén.
- Đóng network/file streams.
- Hủy hoặc đánh dấu upload session.
- Xóa file tạm không cần giữ; nếu hỗ trợ resume, lưu trạng thái **IN_PROGRESS** với TTL/quota rõ ràng.
- Không publish file thành phẩm hoặc trả metadata “READY” trước khi mọi bước kiểm tra đạt.

### 12.5. Retry: GET và POST có ý nghĩa khác nhau

GET thường có ngữ nghĩa safe và có thể retry có giới hạn khi network lỗi. POST upload có thể tạo resource; nếu client không nhận response sau khi gửi đủ bytes, nó **không biết server đã commit hay chưa**. Không retry mù quáng tạo file trùng. Dùng **idempotency key**, upload session ID, object version/status endpoint và quy tắc commit idempotent theo contract.

### 12.6. Tải tiếp trên byte đúng là bài toán storage state

Giả sử client đang upload file bằng các chunks do ứng dụng tự định nghĩa. Nó cần biết session đã lưu **những part nào và checksum nào**, không chỉ socket gửi được bao nhiêu byte. Với download, nó cần biết local file đã ghi và xác minh **những byte nào**, không chỉ HTTP server công bố `Content-Length`. Hai hướng cùng cần trạng thái bền vững nhưng **không dùng chung một ý nghĩa chuẩn của `Range`**.

## 13. Bảo mật tệp lớn: ngoài kích thước còn có nội dung

### 13.1. Filename là metadata không đáng tin

Một request multipart có thể gắn filename như:

```text
../../config.yml
C:\Windows\system.ini
report.pdf.exe
file-with-control-characters
```

Không ghi trực tiếp filename vào đường dẫn storage. Tạo object ID hoặc storage key server kiểm soát, chuẩn hóa metadata hiển thị, và áp policy tránh path traversal, symlink/hardlink race, filename collision, Unicode confusables khi cần.

### 13.2. Media type do client khai có thể sai

`Content-Type: image/png` hoặc filename `photo.png` **không chứng minh bytes là PNG hợp lệ**. Tùy mức rủi ro, cần kiểm tra signature/format bằng parser an toàn, giải nén có giới hạn, virus/malware scanning hoặc định dạng whitelist. Đừng xử lý mọi file upload như dữ liệu đáng tin chỉ vì Content-Type trông hợp lệ.

### 13.3. Zip bomb và decompression limit

Một archive nén chỉ vài MiB có thể giải nén thành hàng GiB/TiB hoặc hàng triệu file nhỏ. Giới hạn network body không đủ; cần kiểm soát:

1. Tổng decoded bytes.
2. Số entries.
3. Dung lượng từng entry.
4. Độ sâu thư mục/nested archives.
5. Số lần giải nén lồng nhau.
6. Thời gian/CPU.
7. Đường dẫn entry khi extract để tránh **zip slip/path traversal**.

Không bao giờ giải nén một archive không đáng tin trực tiếp vào thư mục ứng dụng có quyền ghi rộng mà chưa kiểm tra các ràng buộc đó.

### 13.4. Multipart parser, request smuggling và framing

Không tự parse raw HTTP/1.1 bằng `split("\\r\\n")` hoặc trộn `Content-Length` với `Transfer-Encoding` sai chuẩn. Dùng HTTP server/parser được bảo trì, giới hạn headers, và đảm bảo proxy/origin thống nhất framing để tránh request desynchronization/smuggling.

Multipart boundary/part header có thể được tạo có chủ đích để làm parser quá tải. Giới hạn **cả request size lẫn metadata/part count**, và dùng thư viện có bảo trì.

### 13.5. Thông tin nhạy cảm và cache

Tệp được tải xuống có thể chứa dữ liệu khách hàng. `Content-Disposition: attachment` không ngăn cache lưu nó. Chọn `Cache-Control: private`/`no-store` phù hợp, đảm bảo CDN cache key/authorization đúng và không phát byte trước khi phân quyền.

Ngay cả request `Range: bytes=0-0` hoặc `HEAD` cũng có thể làm lộ byte hoặc `Content-Length`/ETag nhạy cảm. Giới hạn kích thước không phải cơ chế authorization.

### 13.6. Integrity và trust của nguồn

Khi cần bảo vệ tệp khỏi hỏng dữ liệu:

- Tính SHA-256 toàn file hoặc từng chunk **theo đúng byte representation được quy định**.
- Lấy expected digest từ manifest/kênh tin cậy.
- Xác thực chữ ký hoặc publisher khi có yêu cầu chống giả mạo.
- Không coi opaque ETag bắt buộc là MD5/SHA-256.
- Không coi byte count/`Content-Length` là bằng chứng integrity.

Với HTTP, RFC 9530 định nghĩa `Content-Digest` và `Repr-Digest`, nhưng phải phân biệt digest của **message content** với digest của **selected representation**. Khi dùng `206`, digest một response có thể chỉ bao phủ **partial content**, không phải file hoàn chỉnh.

### 13.7. Quota và công bằng giữa người dùng

Một user có thể mở 100 phiên upload, mỗi phiên mới gửi vài byte mỗi giây, giữ tài nguyên dù chưa vượt giới hạn file. Cần quota/rate limits per user/IP/tenant, số phiên đang mở, reserved storage, TTL và số request đồng thời. Không dựa vào `413` như biện pháp chống mọi dạng DoS.

## 14. Chẩn đoán lỗi khi truyền tệp lớn

### 14.1. Ma trận nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
|---|---|---|
| JVM `OutOfMemoryError` khi upload 2 GiB | `readAllBytes()`, `MultipartFile.getBytes()`, aggregate body hoặc nhiều bản sao buffer. | Profile heap; dùng bounded streaming, giới hạn concurrency. |
| Heap không cao nhưng pod bị OOMKilled | Native memory, direct buffers, thread stacks, container memory hoặc tmpfs tính vào memory limit. | Đọc RSS/container metrics; kiểm tra `/tmp` là disk hay memory-backed. |
| Upload `413` dù file nằm trong API contract | Ingress/proxy nhỏ hơn app limit, hoặc multipart overhead làm total request vượt limit. | Truy vết chặng trả `413`, so per-file và total caps. |
| Upload `431` | Header fields quá lớn, cookie hoặc metadata trong header. | Giảm header, kiểm tra limit; không coi là body quá lớn. |
| Upload `400` với request body | Framing malformed, multipart boundary sai, request bị cắt. | Phân tích parser errors, Content-Length/Transfer-Encoding. |
| Upload `408`/timeout | Client chậm, idle timeout, reverse proxy/gateway timeout. | Xem từng timeout và tốc độ thực; cân nhắc session upload. |
| Client không nhận HTTP status | TLS/connection reset khi đang gửi hoặc trước response. | Phân biệt transport error với `413`/`500` thực. |
| Controller không chạy, file vẫn chiếm ổ tạm | Multipart resolver/servlet đã spool trước controller. | Kiểm tra temp directory, multipart parser và cleanup. |
| Disk full dù request nhỏ | Nhiều upload đồng thời, temp files bỏ sót, multipart part flood. | Quota, TTL cleanup, session/inode metrics. |
| `MultipartFile.getSize()` nhỏ nhưng disk đầy | Nhiều parts, requests đồng thời hoặc file tạm cũ chưa xóa. | Tổng request/concurrency/storage quota. |
| Raw streaming endpoint vượt limit | Chỉ kiểm tra `Content-Length`, không đếm actual bytes. | Đếm trong loop và dừng trước write vượt cap. |
| Upload nén nhỏ nhưng giải nén phá ổ | Compression bomb, ZIP nhiều entries. | Giới hạn decoded bytes, ratio, entries, recursion/time. |
| Download trả `200` nhưng file thiếu | Response stream bị cắt, client disconnect, storage I/O lỗi sau commit. | Kiểm tra byte count, `Content-Length`, checksum, transport logs. |
| Download RAM tăng theo kích thước file | `Files.readAllBytes()` hoặc `ofByteArray()`. | `Resource`/`StreamingResponseBody`/`ofInputStream()`. |
| Download file hỏng khi resume | Append `200`, `Content-Range` lệch hoặc khác ETag/coding. | Rẽ nhánh theo status, validate offset/validator/hash. |
| `206 multipart` bị ghi như file binary | Không parse MIME parts. | Xác minh `Content-Type: multipart/byteranges`. |
| `Range` GET trả `200` | Server bỏ qua Range, `If-Range` không khớp hoặc edge policy. | Treat as full response; kiểm tra chặng trả. |
| `416` khi resume | Offset vượt resource length hoặc range set không thỏa. | Đọc `Content-Range: bytes */N`, validator/coverage. |
| Spring WebFlux báo `DataBufferLimitException` | Codec gom/deserialize quá nhiều byte vào memory. | Stream DataBuffers, kiểm tra `maxInMemorySize`/body handling. |
| WebFlux có memory leak sau cancel | `DataBuffer` không release/discard đúng. | Kiểm tra ownership/cancellation/test leak detection. |
| CPU cao khi multipart nhỏ | Quá nhiều parts, boundary/metadata parsing hoặc antivirus. | Giới hạn part count, profiling và concurrency. |
| Ghi file tạm xong nhưng không có object hợp lệ | Lỗi commit/scanning, cleanup không nhất quán. | Tách `STAGING` vs `READY`, transactional metadata/publish. |
| Không có log ở origin nhưng client nhận `413` | WAF, gateway hoặc CDN đã từ chối trước. | Truy vết edge/proxy logs và correlation IDs. |
| File được lưu đúng bytes nhưng user không có quyền | Authorization sai trước khi đọc/lưu. | Kiểm tra ACL, tenant/object authorization, audit. |

### 14.2. Quy trình debug có hệ thống

1. **Phân loại hướng:** upload request content hay download response content?
2. **Xác định chặng:** client → CDN/WAF → ingress → servlet/Netty → controller → storage.
3. **Đọc final status thực nhận**; nếu không có, ghi rõ transport failure.
4. **Xem `Content-Length`/framing** nhưng không tin header là byte count thực.
5. **Kiểm tra các byte counter:** bytes inbound, bytes decoded, bytes stored, bytes outbound.
6. **Kiểm tra RAM/RSS, native buffers, disk space/inodes và concurrency**.
7. **Xem framework path:** multipart resolver, Spring MVC message converter hay WebFlux codec?
8. **Kiểm tra auth/quotas** tại thời điểm request bắt đầu và khi stream đang chạy.
9. **Kiểm tra object lifecycle:** temp file có bị bỏ sót hoặc được publish quá sớm không?
10. **Kiểm tra integrity:** checksum, validator, coding và partial coverage nếu có resume.

### 14.3. Structured log nên chứa gì?

Ví dụ **log do ứng dụng tự định nghĩa**:

```text
requestId=req-1011
method=POST
route=/v1/uploads/raw
principalBucket=tenant-7
declaredContentLength=104857600
actualBytesRead=83886080
decodedBytes=83886080
temporaryStorageKey=redacted-id
uploadLimitBytes=104857600
outcome=CLIENT_DISCONNECTED
stagingCleanup=SUCCESS
requestDurationMs=18432
responseStatus=NONE
```

`responseStatus=NONE` là giá trị **log nghiệp vụ** chỉ trường hợp không quan sát được final status, **không phải HTTP status chuẩn**. Chỉ ghi `actualBytesRead` nếu thật sự đo được; không sao chép token, nội dung file, signed URLs hoặc raw filename chứa dữ liệu nhạy cảm vào log.

### 14.4. Metrics gợi ý

| Metric | Ý nghĩa |
|---|---|
| `uploads_in_flight` | Số upload đang hoạt động. |
| `upload_bytes_received_total` | Tổng byte request body đã đọc thực. |
| `upload_rejected_total{reason=...}` | Phân loại 413, auth, quota, parser, storage errors. |
| `staging_disk_bytes` | Dung lượng tạm đang chiếm. |
| `staging_file_count` | Số tệp tạm/inodes. |
| `upload_duration_seconds` | Phân phối thời gian hoàn thành hoặc thất bại. |
| `download_bytes_sent_total` | Byte thực sự truyền được (tại chặng có thể đo). |
| `download_aborted_total` | Stream bị ngắt hoặc client cancel. |
| `multipart_parse_failures_total` | Lỗi parse/giới hạn multipart. |
| `decompression_rejected_total` | Bị chặn vì decoded bytes/ratio/entries/time. |

Đây là tên metric gợi ý, **không phải metric Spring hoặc Prometheus bắt buộc**. Không đặt user ID/file name ở metric labels có cardinality cao; đưa correlation ID vào tracing/log được bảo vệ khi cần.

## 15. Kiểm thử theo ranh giới và lỗi giữa chừng

Kiểm thử chỉ gửi một file nhỏ rồi nhận `201` là chưa đủ. Các lỗi bộ nhớ và ổ đĩa thường chỉ lộ ra khi **nhiều request đồng thời**, ở đúng ranh giới size limit hoặc khi **mạng/ổ đĩa ngắt giữa stream**.

### 15.1. Bộ test upload

| Test | Input | Điều cần xác nhận |
|---|---|---|
| File rỗng | 0 byte | Endpoint nhận hay từ chối theo contract, không mặc định 413. |
| Nhỏ hơn giới hạn | Limit - 1 byte | Được xử lý theo policy, không OOM. |
| Bằng giới hạn | Limit byte | Được chấp nhận nếu contract dùng `≤`. |
| Vượt 1 byte | Limit + 1 byte | Bị từ chối, không publish object. |
| `Content-Length` lớn hơn giới hạn | Header biết sớm | Phát hiện sớm, response/connection xử lý đúng. |
| Không có `Content-Length` | Body truyền theo framing hợp lệ | Byte counter vẫn chặn vượt limit. |
| Declared length thấp nhưng body bất thường | Request malformed/framing conflict | Parser chuẩn từ chối/đóng an toàn, không bypass. |
| Body ngắt giữa chừng | Client đóng stream sau một phần | Temp cleanup hoặc session partial theo policy. |
| Multipart một file đúng limit + fields | Body vượt per-request limit | Phân biệt per-file và total multipart. |
| Multipart rất nhiều fields | Hàng nghìn parts nhỏ | Limit part count/metadata/time hiệu lực. |
| ZIP có expansion ratio rất lớn | Ít byte nén, nhiều byte giải nén | Chặn decoded size/time/entry count. |
| Disk full ở giữa upload | Storage write trả lỗi | Không publish, cleanup và quan sát được lỗi. |
| 100 upload song song | Tối đa/đạt quota concurrent | Không hết RAM/disk, có backpressure/rate limits. |
| Caller không được quyền | Token sai hoặc tenant khác | Không ghi/commit object ngoài quyền. |
| Filename chứa path traversal | `../...` | Không ghi ngoài storage root. |
| Duplicate upload retry | Client mất response sau complete | Idempotency/session tránh object trùng. |

### 15.2. Bộ test download

| Test | Input | Điều cần xác nhận |
|---|---|---|
| Full GET tệp lớn | File nhiều GiB | RAM không tăng tuyến tính theo file size. |
| HEAD | Không tải content | Headers đúng, không gửi byte body. |
| Client download chậm | Đọc response rất chậm | Bộ đệm có giới hạn, không tích tụ vô hạn. |
| Client ngắt giữa stream | Đóng kết nối sau N byte | Server cleanup, log bytes thật, không giả status mới. |
| `Range: bytes=0-99` | Tệp 1.000 byte | Nếu hỗ trợ, `206` đúng 100 byte và `Content-Range`. |
| `Range: bytes=900-1200` | File 1.000 byte | Có thể kẹp tới 999, không đọc ngoài biên. |
| `Range: bytes=1000-` | File 1.000 byte | `416` hoặc fallback theo semantics. |
| `If-Range` strong ETag còn khớp | Resume | Partial đúng version. |
| `If-Range` stale | File đã đổi | Full `200`, client không append. |
| Gzip vs identity | Cùng URL, khác byte lengths | Không ghép selected representations khác nhau. |
| Multi-range | Hai đoạn không liên tục | MIME parts/overhead đúng nếu hỗ trợ. |
| Disk/network lỗi sau headers | Stream bị cắt | Client nhận lỗi/truncated body; không commit. |
| CDN/proxy bật buffering | Tệp lớn qua edge | Quan sát disk/RAM, latency, headers ở từng hop. |
| Tệp riêng tư + Range | Caller không có ACL | Không rò rỉ byte, ETag, length. |

### 15.3. Thử upload bằng `curl`

Ví dụ endpoint giả định ở `localhost:8080`, file test do bạn sở hữu:

```bash
curl --http1.1 \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @./sample.bin \
  -D - \
  'http://localhost:8080/v1/uploads/raw'
```

`--data-binary @...` gửi byte file làm request content. Nó **không bảo đảm client sẽ gửi theo kiểu transfer chunked** hoặc tự kiểm tra quota phía server. Lưu ý shell có thể chứa token nếu lệnh thêm `Authorization`; không chia sẻ token ở output/log.

Multipart:

```bash
curl --http1.1 \
  -F 'description=Quarterly report' \
  -F 'file=@./sample.bin;type=application/octet-stream' \
  -D - \
  'http://localhost:8080/v1/uploads/form'
```

`-F` tạo multipart form body, nên **total request body lớn hơn file size**. Không tự đặt `Content-Type: multipart/form-data` thủ công mà quên boundary; để curl tạo header/boundary đúng.

### 15.4. Tạo file kiểm thử có kích thước biết trước

Trên hệ thống có `dd` và nguồn byte phù hợp:

```bash
dd if=/dev/zero of=./sample-1mib.bin bs=1048576 count=1
```

Đây là **1 MiB byte 0**, thích hợp kiểm tra giới hạn/kích thước, **không đại diện file có entropy cao hoặc nội dung hợp lệ** theo định dạng PDF/PNG. Để kiểm thử buffer/throughput khác nhau, nên dùng fixtures đa dạng.

Trên PowerShell, có thể dùng code test tạo stream có giới hạn, nhưng đừng chạy tool tạo nhiều file GiB trên máy production hay ổ tạm chung. Test gần quota cần **môi trường riêng có giới hạn tài nguyên**.

### 15.5. Kiểm thử boundary với byte cap thật

Ví dụ policy 32 MiB:

```text
N = 33554432 bytes
Case A: N - 1 = 33554431 bytes → hợp lệ về size
Case B: N     = 33554432 bytes → hợp lệ nếu cho phép <= N
Case C: N + 1 = 33554433 bytes → vượt giới hạn
```

Nếu request là multipart, cần quyết định xét **file part size** hay **request body size**. Một file part đúng 32 MiB cộng part headers có thể vượt một **total request limit** cũng đặt đúng 32 MiB; đó không phải lỗi số học của `MultipartFile` mà là thiết kế quota thiếu overhead.

### 15.6. Test streaming không dùng quá RAM bằng quan sát

Đo heap/RSS khi:

1. Upload tệp 1 MiB.
2. Upload tệp 100 MiB.
3. Upload tệp 1 GiB trong môi trường cho phép.
4. Thử nhiều upload đồng thời.

Nếu memory tăng gần tuyến tính theo file size, có thể vẫn tồn tại buffer-all ở một tầng nào đó. Nhưng đừng kết luận từ heap một mình: **tmpfs, native buffers, socket buffers và mapped files** có thể tiêu thụ memory ngoài Java heap.

### 15.7. Test phản hồi sớm `413` với `Expect: 100-continue`

Khi HTTP stack/client hỗ trợ, thử request lớn có `Expect: 100-continue` để kiểm tra server có thể từ chối từ headers trước khi gửi body không. Tuy nhiên, phải test cả trường hợp client **vẫn gửi body sau wait timeout**, và không dựa hoàn toàn vào `100` để bảo vệ service.

### 15.8. Test sau khi headers đã commit

Cho download server bắt đầu phát `200` rồi cố ý ngắt stream giữa chừng. Client phải thấy **tệp chưa hoàn thành**, không tin `Content-Length` hoặc status `200` một mình. Server phải cleanup, không cố tạo JSON `500` ngay giữa binary response.

## 16. Bài tập tình huống có đáp án

### Bài 1 — Tại sao `readAllBytes()` nguy hiểm?

Một controller gọi `request.getInputStream().readAllBytes()` với upload 2 GiB. Vấn đề có thể gặp?

**Đáp án:** Toàn body được đưa vào một `byte[]`, tăng sử dụng heap theo file size và có nguy cơ OOM/giới hạn Java array. Dùng buffer cố định, streaming và giới hạn byte thực đọc.

### Bài 2 — Buffer 64 KiB cho file 3 GiB

Một chương trình dùng buffer 64 KiB, đọc tới EOF và ghi từng phần. Có cần một mảng 3 GiB không?

**Đáp án:** Không. Mảng 64 KiB được tái sử dụng; RAM dành cho buffer đó không tăng theo file size. Nhưng vẫn có buffers ở các tầng khác và chi phí storage/concurrency.

### Bài 3 — Concurrency và RAM

Có 20 uploads đồng thời, mỗi request dùng buffer 64 KiB. Tổng dung lượng những buffer này là bao nhiêu?

**Đáp án:** **1.280 KiB ≈ 1,25 MiB**. Không tính native memory, TLS, threads, framework và storage buffers.

### Bài 4 — Disk quota khi 100 uploads

Mỗi upload có thể spool 100 MiB vào ổ tạm, tối đa 100 upload đồng thời. Worst-case file bytes chiếm khoảng bao nhiêu?

**Đáp án:** **10.000 MiB ≈ 9,77 GiB**, chưa tính metadata và overhead. Streaming không loại bỏ disk quota.

### Bài 5 — MiB và MB

Một giới hạn nói “100 MiB”. Chính xác bao nhiêu byte?

**Đáp án:** **104.857.600 byte**. Không nhầm với 100 MB = 100.000.000 byte.

### Bài 6 — File part và total multipart request

Một file part đúng 100 MiB và form có thêm description, headers và boundaries. Total multipart request có bằng 100 MiB không?

**Đáp án:** Thường **lớn hơn 100 MiB**. Cần per-file và total-request limits riêng, có overhead hợp lý.

### Bài 7 — `Content-Length` đủ nhỏ

Request có `Content-Length: 10 MiB` nhưng endpoint policy 20 MiB. Có được bỏ hẳn kiểm tra byte khi đọc?

**Đáp án:** Không. Cần kiểm tra byte thực đọc, request framing, decoded size và storage quotas; header không thay cho giới hạn runtime.

### Bài 8 — Không có `Content-Length`

HTTP request hợp lệ không công bố trước kích thước content. Server có thể tiếp tục streaming an toàn không?

**Đáp án:** Có, nếu parser xác định framing và app **đếm byte trên mỗi chunk**, dừng khi vượt max, kèm timeout/quota.

### Bài 9 — `413` khác `416`

Upload POST vượt body limit 100 MiB. Nên nghĩ đến `413` hay `416`?

**Đáp án:** **`413 Content Too Large`** cho request content vượt limit. `416` dùng trong ngữ nghĩa byte-range GET không thể được đáp ứng.

### Bài 10 — `431` nghĩa gì?

Một request chứa 500 header fields rất dài nhưng body chỉ 1 KiB. Status nào có thể phù hợp?

**Đáp án:** **`431 Request Header Fields Too Large`** khi header fields vượt giới hạn, không phải vì file lớn.

### Bài 11 — Gửi chunked có nghĩa ứng dụng streaming?

Client HTTP/1.1 gửi `Transfer-Encoding: chunked`. Spring controller có chắc không buffer toàn bộ request?

**Đáp án:** Không. Chunked chỉ là transfer framing; proxy/multipart parser/framework có thể buffer trước controller.

### Bài 12 — HTTP/2 DATA frame

HTTP/2 gửi 20 DATA frames cho một file. Có nghĩa file được ứng dụng xử lý đúng 20 chunks hay ranges không?

**Đáp án:** Không. DATA frames là transport framing, độc lập với application chunks, multipart parts hoặc HTTP byte ranges.

### Bài 13 — `Expect: 100-continue`

Client gửi headers lớn kèm `Expect: 100-continue` và server trả `100 Continue`. Upload đã thành công chưa?

**Đáp án:** Chưa. `100` chỉ cho biết có thể tiếp tục gửi request content; vẫn cần final response sau khi xử lý body, auth và storage.

### Bài 14 — Giải nén quá lớn

Client gửi gzip body 10 MiB nhưng sau giải nén thành 2 GiB. Request byte limit 100 MiB đã đủ bảo vệ storage chưa?

**Đáp án:** Chưa. Cần giới hạn **decoded bytes**, ratio, CPU/time và nơi lưu dữ liệu đã giải nén.

### Bài 15 — ZIP bomb

Một ZIP chỉ 5 MiB nhưng chứa 1 triệu entries sau extract. Dù decoded byte limit chưa vượt, còn vấn đề nào?

**Đáp án:** Số file/inode, CPU, đường dẫn, nested archives và overhead metadata. Cần giới hạn **entry count/depth/time** và chống zip slip.

### Bài 16 — `MultipartFile.getBytes()`

Controller Spring MVC nhận `MultipartFile` và gọi `getBytes()` cho file 500 MiB. Tại sao có rủi ro?

**Đáp án:** Nó tạo/giữ toàn file part trong một mảng, dù multipart parser đã spool part lên disk. Nên đọc stream hoặc chuyển file an toàn với size/quota checks.

### Bài 17 — MultipartFile đã spool

Controller nhận `MultipartFile` nhưng không thấy RAM tăng. Có thể kết luận upload dùng zero disk space trước controller?

**Đáp án:** Không. Servlet/container có thể đã ghi part vào **temporary disk**, cần theo dõi và giới hạn vùng tạm.

### Bài 18 — `file-size-threshold`

Một cấu hình đặt threshold multipart rất nhỏ. Có thể giảm RAM nhưng tăng điều gì?

**Đáp án:** Tăng việc **spool xuống disk**, I/O, temp files và quota cần thiết. Không thay thế max-file/max-request.

### Bài 19 — `transferTo()` có tự bảo vệ path?

Code dùng `file.transferTo(uploadRoot.resolve(file.getOriginalFilename()))`. Có an toàn không?

**Đáp án:** Không. Original filename không đáng tin, có thể gây path traversal/collision. Tạo storage key do server kiểm soát và kiểm tra metadata.

### Bài 20 — Controller bị bỏ qua bởi upload lỗi

Spring MVC controller không có log, nhưng ổ tạm tăng rồi request bị từ chối. Có thể xảy ra tại đâu?

**Đáp án:** Multipart resolver/servlet, ingress hoặc proxy có thể đọc/spool trước khi method controller chạy. Cần quan sát từng chặng.

### Bài 21 — `BodyHandlers.ofByteArray()`

Java client định lấy nốt 10 MiB nhưng server bỏ qua `Range`, trả full 5 GiB. Dùng `ofByteArray()` có nguy cơ gì?

**Đáp án:** Dễ OOM vì client cố thu toàn full response vào RAM. Dùng streaming handler, phân nhánh `200`/`206` và quota.

### Bài 22 — `ofInputStream()` và status

Java HttpClient dùng `ofInputStream()`. Lợi ích chính cho resumable download?

**Đáp án:** Có thể đọc status/headers rồi chọn stream vào file mới hay ghi theo offset, thay vì luôn thu body vào RAM. Vẫn cần đóng stream và integrity checks.

### Bài 23 — `ResponseEntity<Resource>`

Spring MVC trả `FileSystemResource`. Có chắc mọi phiên bản Spring tự xử lý `If-Range` và multi-range đúng không?

**Đáp án:** Không được mặc định. Phải kiểm thử đúng Spring/container/proxy và kiểu resource, status, validators, headers.

### Bài 24 — `StreamingResponseBody` và `Range`

Một controller dùng `StreamingResponseBody` để ghi toàn file dần. Client gửi `Range: bytes=400-`. Controller có tự trả `206` không?

**Đáp án:** Không tự động chỉ vì là streaming body. Nếu cần partial download, phải có cơ chế Range đúng hoặc endpoint khác hỗ trợ.

### Bài 25 — Lỗi sau khi response commit

Server đã gửi `200 OK` rồi lỗi I/O sau 20 MiB của file 100 MiB. Có thể đổi status thành `500` giữa body không?

**Đáp án:** Không. Status đã commit. Client phải phát hiện truncated stream; server log/cleanup theo transport failure.

### Bài 26 — `Range` không sửa được buffer-all

Client gửi `Range` để nhận 500 MiB còn lại rồi dùng `BodyHandlers.ofByteArray()`. Bộ nhớ đã được đảm bảo bounded?

**Đáp án:** Không. Dù response là `206`, vẫn có thể thu 500 MiB vào mảng. Cần đọc/ghi theo stream.

### Bài 27 — Range bắt đầu tại byte cuối

File 1.000 byte, client gửi `Range: bytes=999-`. Nếu phục vụ, đoạn gồm bao nhiêu byte?

**Đáp án:** **Một byte**, ở offset 999.

### Bài 28 — Range bắt đầu bằng total

File 1.000 byte, client gửi `Range: bytes=1000-`. Một response thích hợp khi server từ chối phạm vi không thỏa?

**Đáp án:** `416 Range Not Satisfiable`, thường kèm `Content-Range: bytes */1000` nếu biết total. Server cũng có thể bỏ qua Range trả full `200`.

### Bài 29 — `206` có `Content-Length` nhỏ hơn total

Response `206` mang `Content-Range: bytes 400-999/1000` và `Content-Length: 600`. Có sai vì file dài 1.000 byte không?

**Đáp án:** Không. `Content-Length` là **response body** 600 byte; total representation là 1.000.

### Bài 30 — `200` khi resume

Client đã lưu 400 byte v7, nhận `200` full v8 sau `If-Range` mismatch. Có được append vào v7 không?

**Đáp án:** Không. Phải thay file tạm bằng full representation mới, không ghép hai versions.

### Bài 31 — Content coding và offset

Byte range `400-` được dùng với representation gzip nhưng client lưu byte sau giải nén. Có thể dùng offset sau giải nén để resume gzip không?

**Đáp án:** Không. Range áp dụng cho selected representation đã content-encode; offsets phải tương ứng cùng byte representation.

### Bài 32 — Sparse file

Downloader tải song song chunk cuối trước, file length bằng total nhưng một chunk giữa chưa tải. Có thể publish completed không?

**Đáp án:** Không. Phải kiểm tra **range coverage** hoặc chunk manifest, không chỉ tổng file length.

### Bài 33 — WebFlux `collectList()`

Controller WebFlux nhận `Flux<DataBuffer>` rồi gọi `collectList()` cho toàn body 3 GiB. Có thực sự stream bounded không?

**Đáp án:** Không. Nó gom mọi buffer lại trước khi xử lý; RAM có thể tăng theo body size.

### Bài 34 — Backpressure có thay disk quota?

Writer xử lý chậm, reactive pipeline có backpressure. Vậy hệ thống không cần giới hạn file size/temp disk nữa?

**Đáp án:** Sai. Backpressure giúp điều tiết tốc độ/queue; không giới hạn tổng bytes, thời gian hoặc disk capacity.

### Bài 35 — Số buffer chưa nói hết RSS

Ứng dụng có 100 buffer 64 KiB nhưng pod bị OOMKilled. Có phải tính toán 6,25 MiB sai?

**Đáp án:** Không nhất thiết. 6,25 MiB chỉ tính các mảng buffer đó; còn native/direct buffers, threads, TLS, tmpfs, framework và các thành phần khác.

### Bài 36 — Request có rất nhiều parts

Một multipart request gồm 10.000 file parts, mỗi part 1 KiB. `max-file-size=10MB` đủ chặn abuse?

**Đáp án:** Không. Cần giới hạn **part count, total request, temp files, metadata và CPU/time**.

### Bài 37 — Disk full giữa upload

Server nhận được toàn bộ 100 MiB qua network nhưng chỉ ghi thành công 90 MiB vì disk full. Có được `201 Created` không?

**Đáp án:** Không nếu contract yêu cầu tạo object hoàn chỉnh. Phải xử lý storage failure, cleanup và không publish file thiếu.

### Bài 38 — Upload retry sau mất response

Client POST file, server lưu xong nhưng response bị mất. Client retry POST mù quáng có nguy cơ gì?

**Đáp án:** Có thể tạo resource trùng hoặc lặp side effects. Cần idempotency key, upload session/status query hoặc contract retry an toàn.

### Bài 39 — File private và HEAD

Caller không có quyền tải file, nhưng server trả `Content-Length`/ETag qua HEAD. Có vấn đề không?

**Đáp án:** Có thể lộ metadata nhạy cảm. Cần áp object-level authorization trên GET, HEAD và Range nhất quán.

### Bài 40 — Hash khác ETag

Một server trả `ETag: "object-version-123"`. Client có thể coi chuỗi đó là SHA-256 toàn file để kiểm integrity không?

**Đáp án:** Không. ETag là opaque validator, không mặc nhiên là hash. Dùng checksum/digest được định nghĩa rõ từ nguồn tin cậy.

## 17. Checklist triển khai streaming và giới hạn kích thước

| Câu hỏi cần trả lời | Trạng thái mong muốn |
|---|---|
| Endpoint nhận raw body hay multipart? | Contract và byte boundary được định nghĩa rõ. |
| File limit và total-request limit có khác nhau? | Có, tính cả multipart overhead. |
| Đơn vị MiB/MB đã nhất quán? | Có trong API, config và tests. |
| Ingress/WAF/CDN có body/header limit đồng bộ? | Không từ chối ngoài dự kiến so với contract. |
| Servlet/Netty/multipart parser có giới hạn? | Có, không chỉ kiểm tra trong controller. |
| Có kiểm tra `Content-Length` sớm nếu có? | Có, nhưng **không tin header thay byte counter**. |
| Có byte counter khi streaming? | Có, chống vượt cap và integer overflow. |
| Có đọc toàn body vào `byte[]`/`String`? | Không cho file có thể lớn. |
| Có `getBytes()`/`readAllBytes()` ở code path lớn? | Được loại bỏ hoặc giới hạn rõ. |
| Buffer size có hữu hạn? | Có, ví dụ 64 KiB tùy I/O profiling. |
| Queue giữa producer/consumer có bounded capacity? | Có, có flow control/backpressure. |
| Có giới hạn concurrency? | Có theo user/tenant/service và storage capability. |
| Có quota temporary disk? | Có, giám sát byte và inode. |
| Temp directory có permission và cleanup? | Có, kể cả crash/timeout/cancel. |
| Có kiểm tra decoded size của gzip/ZIP? | Có, kèm ratio/depth/entries/CPU. |
| Có validate content type/format an toàn? | Có theo trust/risk profile. |
| Original filename có bị dùng làm path? | Không, storage key do server cấp. |
| Có giới hạn request duration/idle timeout? | Có, phù hợp mạng và workload. |
| Có tránh giữ DB transaction qua upload lâu? | Có khi thiết kế cho phép. |
| `413`/`431`/`408`/`429`/`416` được phân biệt? | Có, không gán status theo suy đoán. |
| Không có final HTTP status được phân biệt? | Có, xử lý transport errors riêng. |
| Có kiểm soát lỗi disk full sau khi nhận body? | Không publish object thiếu. |
| Có status/metadata rõ khi upload đang xử lý? | Có `STAGING`/`READY` hoặc session lifecycle. |
| Có idempotency cho upload retry? | Có nếu POST/complete có thể bị gửi lại. |
| Spring multipart config có kiểm chứng phiên bản? | Có và đã test size/part count/temp disk. |
| WebFlux `DataBuffer` có release/cancel đúng? | Có, không gom toàn body. |
| Download dùng `Resource`/streaming thay vì byte[]? | Có với file lớn. |
| Download có cần `Range`? | Nếu có, test `206`/`416`/`If-Range` đúng chuẩn. |
| Client dùng stream/file handler cho download lớn? | Có, không `ofByteArray()` vô hạn. |
| Client phân nhánh `200`/`206`/`416` khi resume? | Có, không append full `200`. |
| Response Content-Length/Content-Range/coding đúng? | Có, phản ánh selected representation. |
| Có byte count/integrity sau transport failure? | Có, không tin header đã giao hết byte. |
| Có kiểm tra checksum khi contract yêu cầu? | Có, từ nguồn tin cậy và đúng bytes. |
| Có object-level authorization trước byte/metadata? | Có với GET/HEAD/Range và upload. |
| Cache private có chính sách đúng? | Không rò rỉ qua CDN/proxy. |
| Có kiểm tra redirect/signed URLs? | Không chuyển secrets sang host không tin cậy. |
| Có test concurrency/OOM/temp disk/duration? | Có trong môi trường giới hạn tài nguyên. |
| Có quan sát byte thật, RSS, disk, status? | Có metrics/traces/logs không lộ dữ liệu nhạy cảm. |

## Ghi nhớ

**Streaming xử lý tệp bằng các phần nhỏ thay vì giữ cả tệp trong RAM.** Nhưng nó chỉ giải quyết một phần bài toán: hệ thống còn phải chặn **tổng byte, số request đồng thời, thời gian, decoded size, temp disk usage và nguy cơ parser abuse**. `Content-Length`, chunked transfer hoặc HTTP/2 DATA frames là thông tin framing/transport, **không phải bằng chứng ứng dụng đang streaming**.

Ở phía **upload**, phân biệt raw body với `multipart/form-data`: Servlet multipart parser có thể spool tệp xuống đĩa **trước khi controller chạy**. Ở phía **download**, chọn `Resource` hoặc streaming output phù hợp; **không giả định streaming toàn file tự xử lý `Range`**. Khi tiếp tục tải, `206`/`Content-Range` cùng validator giúp đặt byte đúng vị trí; `200` cần coi là full response; `416` không tự xác nhận file đã hoàn tất.

**Một hệ thống truyền file an toàn phải giới hạn, quan sát, xác minh và dọn dẹp:** đếm byte thật, không tin headers một mình, giới hạn RAM/disk/concurrency, áp quyền trước khi đọc byte hay tiết lộ metadata, kiểm tra file format/integrity theo nhu cầu và chỉ publish object đã hoàn chỉnh. Khi stream bị ngắt sau khi headers đã commit, xử lý **lỗi truyền tải**, không dựng một HTTP status mới ở giữa body.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: message content, `Content-Length`, `Range`/`Content-Range`, `Expect`, `413`/`416`); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*, chunked transfer framing); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 7578 (*multipart/form-data*); RFC 9530 (*Digest Fields*, `Content-Digest` và `Repr-Digest`); RFC 9457 (*Problem Details for HTTP APIs*). Với Spring MVC, Spring WebFlux, Servlet container, Java `HttpClient`, reverse proxy, CDN và object storage, cần kiểm thử trên **đúng phiên bản triển khai, cấu hình giới hạn và selected representation thực tế**.





