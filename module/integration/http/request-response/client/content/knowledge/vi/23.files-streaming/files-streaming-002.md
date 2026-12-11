# Upload file, form field và nhiều phần multipart

## 1. Tình huống: một HTTP request phải mang cả dữ liệu và nhiều tệp

Một ứng dụng tích hợp gửi hồ sơ lên đối tác. Trong **một logical operation**, API yêu cầu:

- `caseId`: mã hồ sơ.
- `description`: văn bản UTF-8 do người dùng nhập.
- `tags`: nhiều giá trị, được phép lặp tên field.
- `metadata`: JSON chứa các thuộc tính nghiệp vụ.
- `documents`: hai hoặc nhiều file PDF/PNG với tên riêng.
- Một bearer token hoặc mTLS identity dành riêng cho đối tác.

Nếu chỉ gửi một JSON object có đường dẫn file local, **đối tác không nhận được bytes của file**. Nếu chuyển cả file thành Base64 nằm trong JSON, payload tăng kích thước và dễ bị gom vào bộ nhớ. Nếu dùng `application/x-www-form-urlencoded`, bạn không có khung dữ liệu nhị phân đa phần theo hợp đồng.

Trong bài này, ta sử dụng `multipart/form-data`: một HTTP request có **nhiều part**, mỗi part có phần headers và body riêng, được phân tách bằng một `boundary`. Đây là lựa chọn rất phổ biến khi cùng lúc gửi **form fields + files**.

Bài học thuộc chương **File và streaming** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module bao quát việc thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, headers, methods, responses, xác thực, timeout, retry, connection pools, quan sát và kiểm thử mạng bất thường. Trọng tâm ở đây là **upload file, form field và nhiều phần multipart**, với sự khác biệt giữa API đồng bộ và reactive, bộ nhớ khi upload lớn, tính lặp lại của request body và bảo vệ dữ liệu.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Đọc và giải thích `multipart/form-data` ở mức HTTP bytes, `boundary`, `Content-Disposition`, `name`, `filename` và `Content-Type` theo part.
2. Phân biệt `multipart/form-data`, `application/x-www-form-urlencoded`, JSON, raw binary upload và presigned upload.
3. Tạo multipart có field văn bản, JSON part, **nhiều file cùng tên field**, đúng Unicode/encoding theo contract.
4. Sử dụng Spring `RestClient` + `MultiValueMap`, `Resource`, `HttpEntity` và `WebClient` + `MultipartBodyBuilder`/`PartEvent`.
5. Sử dụng JDK 17 `HttpRequest.BodyPublishers.concat` và Apache HttpClient 5 `MultipartEntityBuilder` khi không muốn dựa vào Spring.
6. Chọn file-backed streaming thay `byte[]` cho upload lớn, hiểu backpressure, `Content-Length`, chunked transfer và `Expect: 100-continue`.
7. Phân biệt body replayable với one-shot, thiết kế retry/idempotency, timeout, cancellation và cleanup.
8. Kiểm tra security: file type, filename, path, size, tenant, malware, SSRF, credential scope và multipart parser limits.
9. Viết integration tests kiểm tra **số parts, thứ tự khi cần, đúng bytes, Content-Type, boundary**, sự cố mạng và giới hạn bộ nhớ.

**Phạm vi ví dụ:** Java 17, Spring Framework 6.x/Boot 3.x, Project Reactor 3.x, Apache HttpClient 5.x, OkHttp 4.x/5.x khi thích hợp. API có thể đổi theo phiên bản; kiểm tra BOM và hướng dẫn chính thức của thư viện đã chọn. Các host `example.invalid` và đường dẫn test chỉ dùng để minh họa.

## 2. Multipart là một body gồm nhiều “phong bì” nhỏ

Một `multipart/form-data` HTTP request có:

- **Request line**: thường `POST /uploads`, đôi khi `PUT` theo hợp đồng.
- **Headers ở cấp request**, đặc biệt `Content-Type: multipart/form-data; boundary=...`.
- **Body** gồm các part.
- Mỗi part bắt đầu bằng delimiter `--boundary`, tiếp theo **part headers**, dòng trống, rồi **body bytes của part**.
- Cuối body là delimiter đóng `--boundary--`.

Dạng khái niệm:

```text
POST /v1/cases/submit HTTP/1.1
Host: upload.partner.example.invalid
Authorization: Bearer [redacted]
Content-Type: multipart/form-data; boundary=boundary_Example123

--boundary_Example123
Content-Disposition: form-data; name="caseId"
Content-Type: text/plain; charset=UTF-8

case-42
--boundary_Example123
Content-Disposition: form-data; name="description"
Content-Type: text/plain; charset=UTF-8

Hồ sơ cần xác minh
--boundary_Example123
Content-Disposition: form-data; name="documents"; filename="invoice.pdf"
Content-Type: application/pdf

[raw PDF bytes, not text]
--boundary_Example123
Content-Disposition: form-data; name="documents"; filename="photo.png"
Content-Type: image/png

[raw PNG bytes, not text]
--boundary_Example123--
```

**Lưu ý:** biểu diễn trên bỏ qua CRLF ở mức byte và dùng các placeholder cho file binary để dễ đọc. Payload thực phải tuân thủ framing MIME. Những chữ `[raw PDF bytes]` không được gửi literal.

### 2.1. CRLF không phải chi tiết trang trí

Trong MIME multipart, delimiter được xây theo CRLF và `--`, chẳng hạn:

```text
--boundary_Example123\r\n
Content-Disposition: form-data; name="caseId"\r\n
\r\n
case-42\r\n
--boundary_Example123\r\n
...
--boundary_Example123--\r\n
```

Các ký tự `\r\n` trên là **ký hiệu đại diện hai bytes CR và LF**, không phải chuỗi backslash-r-backslash-n. Phần body nhị phân không được giải mã thành String rồi ghép vì có thể thay đổi bytes. Một thư viện multipart đáng tin sẽ sinh delimiter, escaping và CRLF chính xác.

### 2.2. Boundary phải khớp header và bytes

`Content-Type` ở request nói `boundary=X` thì delimiter trong body **bắt buộc** dùng cùng giá trị `X`. `boundary` không được xuất hiện như một delimiter trong nội dung part (theo MIME rules); các thư viện thường tạo boundary đủ ngẫu nhiên để giảm khả năng đụng.

**Không** tự viết:

```java
request.contentType(
    MediaType.parseMediaType("multipart/form-data; boundary=my-fixed"));
```

trong khi để `MultipartBodyBuilder`/converter tự sinh boundary khác. Trường hợp phổ biến là chỉ đặt `MediaType.MULTIPART_FORM_DATA` (không hardcode boundary), để **encoder** quyết định và gắn tham số `boundary`.

## 3. Những quy định quan trọng của RFC 7578

`RFC 7578` xác định `multipart/form-data` cho forms. Những điểm cần ghi nhớ:

1. Boundary parameter là bắt buộc ở top-level Content-Type.
2. Mỗi part phải có `Content-Disposition: form-data` với tham số `name`.
3. File part *nên* có `filename` nếu có tên file; có những use case không có filename.
4. File part *có thể* khai `Content-Type`, thường dùng media type thật hoặc `application/octet-stream` khi chưa biết.
5. **Nhiều files cho một field** được truyền thành **nhiều top-level parts có cùng `name`**, không dùng nested `multipart/mixed` theo cách cũ của RFC 2388 (đã lỗi thời khi gửi mới).
6. Có thể có **nhiều form fields cùng `name`**; nhiều server frameworks xem đó là danh sách.
7. `Content-Transfer-Encoding` trong form-data qua HTTP binary transport là cơ chế legacy **không nên sinh mới**.
8. `filename*` theo RFC 5987 **không được dùng** trong `multipart/form-data` theo RFC 7578; cần tuân thủ quy tắc filename/Unicode và hợp đồng interoperability.
9. Order và duplicate field names có thể có ý nghĩa với một số API; đừng chuyển `MultiValueMap` thành `Map<String,String>` mất dữ liệu.

Nguồn: RFC 7578 sections 4.1–4.8, https://www.rfc-editor.org/rfc/rfc7578.

### 3.1. Form-data khác multipart/mixed

`multipart/mixed` có mục đích MIME khác; việc lồng nhiều file trong nested multipart/mixed từng được một RFC cũ gợi ý nhưng RFC 7578 yêu cầu gửi **mỗi file thành một part riêng**, dùng chung `name`. Đừng thiết kế API mới yêu cầu nested multipart/mixed khi mục tiêu đơn giản là upload nhiều file trong một HTML/form-data field.

### 3.2. Part headers không phải request headers

`Content-Type: multipart/form-data; boundary=...` ở **toàn request** khác với `Content-Type: application/pdf` của **một file part**. `Content-Disposition` trong một part mô tả field; `Content-Disposition` của HTTP response dùng tải file về là một ngữ cảnh khác.

## 4. So sánh các cách đưa dữ liệu lên HTTP

| Kiểu request body | Ví dụ | Điểm mạnh | Giới hạn |
|---|---|---|---|
| `application/json` | JSON object | Metadata có schema rõ | Binary phải mã hóa/đính kèm cách khác |
| `application/x-www-form-urlencoded` | `name=An&tag=A&tag=B` | Form fields đơn giản | Không có per-file binary part |
| `multipart/form-data` | Nhiều fields + files + JSON parts | Một request chứa các loại part khác nhau | Parser và framing phức tạp hơn |
| Raw `application/octet-stream` | Upload file bytes trực tiếp | Stream đơn giản, ít overhead | Metadata cần headers/query/request khác |
| `PUT` presigned object URL | Upload tới object storage | Không chuyển toàn file qua integration server | Token/URL expiry, security, completion workflow |
| Chunked/resumable upload protocol | Nhiều upload operations | Tiếp tục được sau gián đoạn | Trạng thái upload/chunk checksums phức tạp |

### 4.1. Form URL encoded không phải multipart

`MultiValueMap<String,String>` gửi bằng Spring `RestClient` có thể được serialize thành `application/x-www-form-urlencoded` khi chỉ có text parts, **không tự nhiên thành multipart** trừ khi Content-Type/part types chỉ rõ. Khi cần file, hãy đặt `MediaType.MULTIPART_FORM_DATA` và dùng `MultiValueMap<String,Object>` hoặc `MultipartBodyBuilder` phù hợp.

### 4.2. Base64 bên trong JSON là tradeoff có chủ đích

Base64 tăng kích thước biểu diễn khoảng một phần ba so với binary gốc (chưa kể JSON/metadata) và thường cần thêm allocations. Có trường hợp protocol bắt buộc JSON+base64, nhưng với file lớn và nhiều attachments nên cân nhắc multipart hoặc direct object-storage upload.

### 4.3. “Multipart” chưa chắc có nghĩa streaming mọi part

Một encoder có thể gửi file `Resource` theo stream, nhưng một part JSON POJO thường được encode thành bytes/buffer riêng. `bodyToMono` hoặc một outbound body builder không đảm bảo heap usage nhỏ; xem lifecycle của **mọi** part types và backend, không chỉ tên media type.

## 5. Hợp đồng API minh họa cho nhiều form fields và files

Một API giả định:

```text
POST /v1/cases/attachments
Authorization: Bearer [scoped token]
Content-Type: multipart/form-data; boundary=<generated>

Parts:
  caseId       text/plain; charset=UTF-8      exactly 1
  description  text/plain; charset=UTF-8      optional
  tags         text/plain; charset=UTF-8      0..N (repeat name)
  metadata     application/json               exactly 1
  documents    application/pdf|image/png       1..5 (repeat name)
```

Ví dụ body fields:

| Thứ tự minh họa | `name` | `filename` | `Content-Type` | Nội dung |
|---|---|---|---|---|
| 1 | `caseId` | Không | `text/plain; charset=UTF-8` | `case-42` |
| 2 | `description` | Không | `text/plain; charset=UTF-8` | `Hồ sơ yêu cầu xác minh` |
| 3 | `tags` | Không | `text/plain` | `finance` |
| 4 | `tags` | Không | `text/plain` | `priority` |
| 5 | `metadata` | Không | `application/json` | `{"source":"portal","version":2}` |
| 6 | `documents` | `invoice.pdf` | `application/pdf` | Raw bytes |
| 7 | `documents` | `photo.png` | `image/png` | Raw bytes |

**Hợp đồng phải nói rõ** field names phân biệt chữ hoa/thường hay không, thứ tự có quan trọng không, có cho duplicate singleton fields không, file count/size limit, filename charset và `application/json` part có bắt buộc không. Không suy từ số file local thành contract; API có thể chỉ cho một part tên `file` hoặc yêu cầu `documents[]` thay vì `documents`. Với chuẩn RFC, một tên field được lặp là cách biểu diễn nhiều file; **tên field cụ thể** vẫn phải theo API.

### 5.1. Phân biệt “một phần JSON” và “toàn body JSON”

Nếu `metadata` là JSON part, top-level request vẫn là `multipart/form-data`. Phần `metadata` cần `Content-Type: application/json`, serializer tương ứng và schema validation. Nếu truyền String chứa JSON nhưng quên part Content-Type, backend có thể xem là text/plain và `@RequestPart MetadataDto` không decode như dự định.

### 5.2. Khi server chỉ muốn string fields

Một field text chứa JSON dưới dạng String có thể là contract hợp lệ, nhưng cần nêu rõ phía server sẽ parse String thành JSON. Không mặc định một POJO Java ở client biến thành JSON part nếu cấu hình Jackson converter chưa được cài.

## 6. Form field lặp và nhiều file cùng tên

Một `MultiValueMap` có thể lưu **nhiều values cho cùng key**:

```java
MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("caseId", "case-42");
parts.add("tags", "finance");
parts.add("tags", "priority");
parts.add("documents", new FileSystemResource(firstPdf));
parts.add("documents", new FileSystemResource(secondPdf));
```

Kết quả mong muốn là có **hai `tags` parts và hai `documents` parts**. Nếu dùng `parts.set("documents", ...)` lần thứ hai, nhiều implementations sẽ ghi đè danh sách giá trị cũ, chỉ còn một file.

```text
name="documents"; filename="first.pdf"
name="documents"; filename="second.pdf"
```

Lặp `name` đúng chuẩn. Một implementation không thể nhận nhiều file nếu chỉ đọc `getFirst("documents")`; phía nhận phải dùng danh sách tương ứng.

### 6.1. Không giả định order là định danh

Server thường parse theo field names và không nên phụ thuộc order khi không được contract xác nhận. Nếu có `documents[0]` tương ứng `titles[0]`, việc trộn thứ tự có thể gây mismatch; tốt hơn dùng part metadata có explicit document IDs, hoặc endpoint schema định nghĩa correlation rõ.

`MultiValueMap` thường bảo toàn insertion order ở level data structure như `LinkedMultiValueMap`, nhưng truyền qua proxies/libraries cần test byte-level nếu order thực sự là hợp đồng.

## 7. Filename, Content-Type, encoding và part metadata

`name` xác định **field name**; `filename` là tên file được phía gửi đề xuất. `filename` **không phải đường dẫn lưu trữ an toàn**, cũng không phải chứng cứ file type.

Ví dụ:

```text
Content-Disposition: form-data; name="documents"; filename="invoice.pdf"
Content-Type: application/pdf

[%PDF... bytes]
```

Một phía nhận có thể nhận `filename="../config.yml"`, tên có dấu, encoded names hoặc file name chứa control chars. RFC 7578 cảnh báo không dùng filename một cách mù quáng.

### 7.1. Khi client upload file do người dùng chọn

- Dùng tên file đã được validate/sanitize theo contract hoặc một server-generated name.
- Không lấy untrusted filename rồi tạo local path ngoài thư mục được phép.
- Loại đường dẫn, slash/backslash, NUL/control chars và các tên rủi ro theo OS.
- Không chuyển raw filename chưa xác thực vào `Content-Disposition` bằng string concatenation.
- Giới hạn độ dài filename cả tính theo ký tự lẫn bytes encoding.
- Một số API cần giữ display name gốc; lưu riêng như metadata có kiểm soát, không làm filesystem key.

### 7.2. Unicode và RFC 7578

Tên field và filename không phải lúc nào cũng ASCII. RFC 7578 nói tới percent-encoding và những triển khai thực tế dùng UTF-8, nhưng **không cho sử dụng tham số `filename*` theo RFC 5987** khi sinh form-data. Hãy kiểm tra API partner hỗ trợ Unicode hay quy định chỉ ASCII; khi không chắc, có thể dùng ASCII-safe filename cho transport và giữ display name Unicode trong JSON part.

**Không** tự sáng tạo escaping header `filename="..."` bằng nối chuỗi; dùng thư viện multipart có escaping đúng. Nếu cần bổ sung tên file theo encoding đặc thù partner, test bằng stub nhận **raw Content-Disposition bytes** và hỏi contract bên đối tác.

### 7.3. Content-Type không xác minh file thật

`application/pdf` trong part header do caller quyết định; phía server phải kiểm thực tế file signature/type, size, parser safety và malware policy. Với client, kiểm MIME type để xây request đúng, nhưng đừng coi metadata do user nhập là proof.

### 7.4. Part-specific headers

Spring `HttpEntity` hoặc `MultipartBodyBuilder.PartBuilder` cho phép đặt `Content-Type`, `Content-Disposition` và một số headers theo part. Chỉ thêm headers mà API thực sự yêu cầu; RFC 7578 giới hạn những headers MIME có ý nghĩa chuẩn, các trường lạ có thể bị phía nhận bỏ qua. Không phát tán `Authorization`, cookies hoặc trace secrets ở từng part.

## 8. Content-Length, Transfer-Encoding và boundary

Multipart tổng thể có thể có `Content-Length` biết trước nếu **tất cả parts** và framing đều có độ dài tính được. Với streaming nguồn có length chưa biết, HTTP/1.1 có thể dùng `Transfer-Encoding: chunked`; HTTP/2 dùng DATA frames và kết thúc stream, không dùng chunked transfer coding của HTTP/1.1.

| Trường hợp | Có thể biết tổng length? | Hệ quả |
|---|---|---|
| Text parts + file `Path` có size ổn định | Thường có thể | Writer có thể gửi Content-Length |
| Một `InputStream` one-shot không rõ length | Có thể không | Chunked/streaming theo transport |
| `Flux<DataBuffer>` phát dữ liệu biến thiên | Có thể không | Cần streaming framing phù hợp |
| Cả body được gom thành `byte[]` | Biết length | Heap tăng theo tổng request |
| Payload thay đổi trên disk giữa đo và gửi | Length có thể không còn đúng | Race/corruption/retry mismatch |

Đừng tự đặt `Content-Length` bằng `Files.size(file)` rồi quên overhead của boundary, part headers, CRLF và các fields khác. Header này phải chính xác với **toàn multipart body**, không chỉ bytes file.

### 8.1. Server hoặc proxy có thể yêu cầu độ dài biết trước

Một vài API gateway/legacy upstream từ chối chunked uploads hoặc trả 411 Length Required. Nếu đã biết path/size và library có thể tính length, chọn file-backed repeatable body. Nếu nguồn không có length (live stream), cần staging spool có quota hoặc API resumable/chunked được hỗ trợ.

**Không** ép Content-Length sai để vượt 411; sai framing có thể gây request truncation, connection poisoning hoặc request smuggling ở đường proxy.

### 8.2. Expect: 100-continue không bảo đảm không tốn upload bytes

HTTP/1.1 `Expect: 100-continue` cho phép client chờ quyết định ban đầu từ server trước khi gửi body lớn, để có thể tránh upload nếu server từ chối dựa trên headers/auth/size. Tuy nhiên proxy/server/client behaviors và timeouts khác nhau; client có thể tiếp tục gửi body sau thời gian chờ hoặc nhận final status. Nó **không thay** request authentication, size limits, idempotency hay error handling.

## 9. Tài nguyên: tại sao không nên materialize upload lớn trong heap?

Giả sử 100 upload cùng lúc, mỗi upload gồm hai files 20 MiB và vài fields. Nếu code đọc toàn bộ files thành `byte[]`, chỉ file bytes đã có thể chiếm khoảng:

\[
100 \times 2 \times 20\ \mathrm{MiB} = 4000\ \mathrm{MiB}
\]

Chưa tính copies của encoder, TLS buffers, object overhead và response handling. Dùng `FileSystemResource`, `BodyPublishers.ofFile` hoặc file-backed streaming giúp giảm nhu cầu **materialize toàn bộ file ở heap**, nhưng không làm tổng tài nguyên bằng 0: vẫn có network buffers, file descriptors, disk I/O, CPU và connections.

### 9.1. Những giới hạn cần cấu hình

- Maximum **tổng số bytes** của toàn upload, không chỉ từng file.
- Maximum bytes **mỗi file/part**, số parts và số files.
- Maximum **form field length**, field count và JSON depth.
- Maximum pending uploads/concurrent uploads và per-user/tenant quota.
- Maximum total upload duration, pool-acquire/connect/TLS/write/read timeouts.
- Temp disk quota/retention, open file handles, file-system permissions.
- Multipart parser max headers/boundary size ở phía server.
- Request cancellation và cleanup khi upstream chậm hoặc trả status lỗi.

### 9.2. Backpressure đúng scope

Trong Reactor, downstream `request(n)` có thể hạn chế bao nhiêu `DataBuffer` events được đẩy trong pipeline, nhưng không có nghĩa upstream server chỉ chấp nhận n bytes hay không có network buffers. Với upload, **request body producer** phải phát theo demand; một producer tự đọc toàn bộ file vào `List<byte[]>` trước khi phát là **không streaming thực sự**.

Đừng dùng `DataBufferUtils.read(...).collectList()` để tạo một multipart part lớn; nếu cần truyền file, giữ `Flux<DataBuffer>` hoặc file-backed `Resource` theo contract.

## 10. Dựng request bằng curl để xác minh hợp đồng

Một lệnh curl cho API minh họa:

```bash
curl --request POST \
  "https://upload.partner.example.invalid/v1/cases/attachments" \
  --header "Authorization: Bearer [test-token]" \
  --form "caseId=case-42" \
  --form "description=Hồ sơ cần xác minh" \
  --form "tags=finance" \
  --form "tags=priority" \
  --form "metadata={\"source\":\"portal\",\"version\":2};type=application/json" \
  --form "documents=@invoice.pdf;type=application/pdf" \
  --form "documents=@photo.png;type=image/png"
```

**Đây là lệnh minh họa**, không chạy với token thật trong shell history, không gửi lên endpoint ngoài quyền kiểm soát. `curl -F` tạo multipart boundary và body; việc gõ thủ công `Content-Type: multipart/form-data` với boundary không phù hợp có thể làm hỏng body.

Curl giúp kiểm tra contract với stub, nhưng không thay integration test của Java encoder: các implementations có thể khác filename/charset, part type, content length và request body replay behavior.

### 10.1. Thuộc tính cần đo ở server stub

- Có đúng số occurrences của `tags`/`documents` hay không.
- Metadata thực sự parse được thành JSON theo Content-Type.
- File bytes khớp checksum của source, không đổi CRLF/binary.
- Part `Content-Disposition` có đúng `name` và `filename`.
- Header top-level có boundary matching body.
- Response success đến sau khi server nhận **đầy đủ** body.
- Không bị auto redirect làm gửi file/tokens tới URL khác.

## 11. Spring RestClient: MultiValueMap chứa String, Resource và HttpEntity

Spring Framework hỗ trợ multipart trên `RestClient` bằng `MultiValueMap<String,Object>`. Với file trên disk, `FileSystemResource` có thể giữ file-backed content để converter đọc/gửi, thay vì load toàn bộ thành `byte[]`.

```java
public UploadResult uploadCase(
        RestClient uploadClient,
        String caseId,
        String description,
        Path invoice,
        Path photo) {

    MultiValueMap<String, Object> parts =
        new LinkedMultiValueMap<>();

    parts.add("caseId", caseId);
    parts.add("description", description);
    parts.add("tags", "finance");
    parts.add("tags", "priority");

    parts.add("documents", new FileSystemResource(invoice));
    parts.add("documents", new FileSystemResource(photo));

    HttpHeaders metadataHeaders = new HttpHeaders();
    metadataHeaders.setContentType(MediaType.APPLICATION_JSON);

    Map<String, Object> metadata = Map.of(
        "source", "portal", "version", 2
    );

    parts.add("metadata",
        new HttpEntity<>(metadata, metadataHeaders));

    return uploadClient.post()
        .uri("/v1/cases/attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .body(UploadResult.class);
}
```

Giả định `uploadClient` có base URL cố định tới partner, auth/TLS/pool/timeouts được cấu hình, và `UploadResult` là DTO đúng hợp đồng. Imports: `MultiValueMap`, `LinkedMultiValueMap`, `HttpEntity`, `HttpHeaders`, `MediaType`, `FileSystemResource`, `RestClient`, `Path`, `Map`.

**Lưu ý đúng tầng:**

- `.contentType(MediaType.MULTIPART_FORM_DATA)` chọn converter; **không tự gắn boundary**.
- `parts.add` giữ các values trùng field name; dùng `set` hoặc một `Map` sẽ mất files/fields.
- `FileSystemResource` có filename lấy từ path, nếu contract cần tên vận chuyển khác phải chọn Resource/custom metadata đúng.
- JSON object được serialize bởi message converters thích hợp; với Jackson trên classpath, có thể encode thành JSON. Không dùng một `String` chứa JSON khi API yêu cầu part `application/json` mà không khai type.
- `RestClient` đồng bộ có thể giữ thread và connection đang upload; cần giới hạn concurrency, disk I/O, timeout và response body lifecycle.
- Kết quả `.body(UploadResult.class)` có thể là `null` nếu response không body; nếu API trả 201/204, chọn `toEntity` hoặc `toBodilessEntity` theo contract.

### 11.1. Đặt Content-Type và filename cho từng file part

```java
HttpHeaders pdfHeaders = new HttpHeaders();
pdfHeaders.setContentType(
    MediaType.APPLICATION_PDF);
pdfHeaders.setContentDisposition(
    ContentDisposition.formData()
        .name("documents")
        .filename("invoice.pdf")
        .build());

parts.add("documents", new HttpEntity<>(
    new FileSystemResource(invoice), pdfHeaders));
```

Khi đã dùng `HttpEntity` với `Content-Disposition` tùy chỉnh, kiểm tra converter không làm thay `name`/`filename` ngoài ý muốn. Dùng `ContentDisposition.formData()` builder thay vì ghép chuỗi header thủ công, và test behavior cho Unicode trên đúng Spring version.

### 11.2. Có cần set Content-Type cho mọi text field?

Không nhất thiết; Spring converters có thể chọn mặc định phù hợp. Nhưng nếu đối tác yêu cầu `text/plain; charset=UTF-8` rõ ràng, có thể bọc field trong `HttpEntity` với part headers:

```java
HttpHeaders textHeaders = new HttpHeaders();
textHeaders.setContentType(
    new MediaType("text", "plain", StandardCharsets.UTF_8));

parts.add("description", new HttpEntity<>(
    description, textHeaders));
```

**Không** đặt `Content-Type: application/json` ở **top-level** khi body là multipart. Chỉ metadata part mới có JSON media type, còn request tổng là `multipart/form-data`.

## 12. Spring Resource: FileSystemResource, ByteArrayResource, InputStreamResource

Không phải mọi `Resource` có semantics giống nhau. Một multipart encoder cần biết **tên file**, khả năng mở lại input và đôi khi **độ dài** part.

| Resource | Cách giữ dữ liệu | `getFilename()` | Khả năng đọc lại | Khi phù hợp |
|---|---|---|---|---|
| `FileSystemResource` | File trên disk | Thường tên file cuối path | Có thể mở lại nếu file tồn tại/ổn định | File upload lớn |
| `PathResource` | Path trên disk | Thường filename từ path | Có thể đọc lại nếu file ổn định | File upload lớn |
| `ByteArrayResource` | `byte[]` đã nằm trong heap | Mặc định thường `null` | Có thể đọc nhiều lần | File rất nhỏ/test |
| `InputStreamResource` | InputStream hoặc một nguồn stream có semantics cụ thể | Thường `null` | Thường **one-shot**, `isOpen()` | Chỉ khi hiểu rõ ownership |
| Custom `AbstractResource` | Theo implementation | Phải định nghĩa rõ | Tùy mở mới mỗi lần | Khi có source không phải file |
| `ClassPathResource` | Resource từ classpath | Có tên nếu có path | Thường đọc được nhiều lần | Fixture/test hoặc file tĩnh |

### 12.1. FileSystemResource là lựa chọn tốt cho file lớn đã được staging

```java
Path staged = Path.of("/var/app/staging/upload-42.pdf");

if (!Files.isRegularFile(staged)
        || Files.size(staged) > MAX_FILE_BYTES) {
    throw new IllegalArgumentException(
        "Invalid staged upload file");
}

Resource file = new FileSystemResource(staged);
parts.add("documents", file);
```

`MAX_FILE_BYTES` là business constant được định nghĩa trong app. Đoạn code chỉ minh họa precheck; giữa `Files.size` và lúc transport mở file, file có thể bị thay thế hoặc đổi bytes. Production nên staging file thuộc quyền service vào thư mục protected, đặt file read-only/snapshot theo policy và kiểm checksum.

### 12.2. ByteArrayResource cần filename rõ

```java
byte[] thumbnail = generateSmallThumbnail();

ByteArrayResource resource = new ByteArrayResource(thumbnail) {
    @Override
    public String getFilename() {
        return "thumbnail.png";
    }
};

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.IMAGE_PNG);
parts.add("documents",
    new HttpEntity<>(resource, headers));
```

Ví dụ hợp lý nếu `thumbnail` nhỏ và số uploads bị giới hạn. `ByteArrayResource` thường không mang filename mặc định; khi thiếu `filename`, server có thể coi đây là form field hoặc mất tên tệp theo contract. Không dùng `Files.readAllBytes(largeFile)` chỉ để tiện truyền cho `ByteArrayResource`.

### 12.3. InputStreamResource không phải Resource replayable

`InputStreamResource` thường mô tả một stream đang mở và trả `isOpen()==true`. Nó không phù hợp khi request có thể bị encoder/client đọc lại, retry hoặc cần biết `contentLength`. Javadoc Spring khuyến nghị ưu tiên file-based/byte-array resources khi có thể.

Một implementation custom `AbstractResource` có thể mở stream mới trong `getInputStream()`, định nghĩa `contentLength()` và `getFilename()`, nhưng cần **hợp đồng rõ** về ownership, exceptions, cancellation và replayability. Nếu cần retry, staging xuống file ổn định thường an toàn/dễ kiểm tra hơn.

### 12.4. Resource không phải security boundary

`FileSystemResource(Path)` nhận path mà process có quyền đọc. Nếu caller có thể gửi arbitrary absolute path, ứng dụng có nguy cơ làm lộ local files, secret mounts hoặc host-path files qua upload. Bắt buộc kiểm path theo root đã được phê duyệt, xử lý symlinks/race, quyền file, tenant ownership và metadata audit trước khi tạo resource.

## 13. RestClient với nhiều file có headers riêng

Giả sử mỗi file có content type riêng:

```java
static HttpEntity<Resource> filePart(
        Path path, String safeFilename, MediaType type) {

    HttpHeaders h = new HttpHeaders();
    h.setContentType(type);
    h.setContentDisposition(
        ContentDisposition.formData()
            .name("documents")
            .filename(safeFilename)
            .build()
    );

    return new HttpEntity<>(
        new FileSystemResource(path), h);
}

MultiValueMap<String, Object> body =
    new LinkedMultiValueMap<>();

body.add("caseId", "case-42");
body.add("documents", filePart(
    firstPdf, "invoice.pdf", MediaType.APPLICATION_PDF));
body.add("documents", filePart(
    secondPng, "photo.png", MediaType.IMAGE_PNG));
```

**Vì sao không tạo một `MultipartFile[]` ở client?** `MultipartFile` là abstraction của Spring chủ yếu đại diện file nhận trong **Servlet server request**, không phải object bắt buộc để phát outbound request. Ở outbound, `Resource`/`HttpEntity` hoặc `MultipartBodyBuilder` phù hợp hơn.

### 13.1. Response contract quan trọng như request contract

`RestClient.retrieve()` xử lý HTTP 4xx/5xx theo status handlers và có thể ném exceptions. Nhưng:

- `201 Created` có thể trả ID trong JSON hoặc `Location` header.
- `202 Accepted` nghĩa là upload/processing tiếp tục bất đồng bộ; phải poll trạng thái hoặc nhận callback.
- `204 No Content` có body rỗng; `.body(UploadResult.class)` có thể trả `null`.
- `207 Multi-Status` (nếu API chọn dùng) hoặc JSON 200 có `errors[]` có thể mô tả partial per-file outcome.
- `413 Payload Too Large`, `415 Unsupported Media Type`, `422 Unprocessable Content` là lỗi hợp đồng, không nên retry payload y hệt.
- `429/503` cần quota/backoff và idempotency trước khi retry.

Không coi `HTTP status 200` là chứng cứ virus scan đã xong hoặc mọi file được lưu bền vững nếu API nói chỉ “accepted”.

## 14. WebClient cơ bản: MultipartBodyBuilder

Spring WebClient là API reactive, hỗ trợ multipart qua `MultipartBodyBuilder`. Mỗi `part(name, content)` có thể nhận String, Resource, POJO hoặc `HttpEntity`, và cho cấu hình part headers.

```java
public Mono<UploadResult> uploadCaseReactive(
        WebClient webClient,
        Path firstPdf,
        Path secondPng) {

    MultipartBodyBuilder builder =
        new MultipartBodyBuilder();

    builder.part("caseId", "case-42")
        .contentType(MediaType.TEXT_PLAIN);

    builder.part("description",
        "Hồ sơ cần xác minh");

    builder.part("tags", "finance");
    builder.part("tags", "priority");

    builder.part("metadata",
            Map.of("source", "portal", "version", 2))
        .contentType(MediaType.APPLICATION_JSON);

    builder.part("documents",
            new FileSystemResource(firstPdf))
        .filename("invoice.pdf")
        .contentType(MediaType.APPLICATION_PDF);

    builder.part("documents",
            new FileSystemResource(secondPng))
        .filename("photo.png")
        .contentType(MediaType.IMAGE_PNG);

    MultiValueMap<String, HttpEntity<?>> parts =
        builder.build();

    return webClient.post()
        .uri("/v1/cases/attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .bodyValue(parts)
        .retrieve()
        .bodyToMono(UploadResult.class);
}
```

Các imports chính: `org.springframework.http.client.MultipartBodyBuilder`, `org.springframework.core.io.FileSystemResource`, `HttpEntity`, `MultiValueMap`, `WebClient`, `Mono`.

**Giải thích:**

- `.part("documents", ...)` được gọi **hai lần** để có hai file parts cùng `name`.
- `.filename(...)` thiết lập filename cho part, không thay tên file trên disk.
- `.contentType(...)` của PartBuilder là Content-Type **riêng part**, khác `webClient.post().contentType(...)`.
- `builder.build()` tạo `MultiValueMap` phục vụ encoder; không tự gửi HTTP.
- `Mono` là lazy: request thực sự bắt đầu **khi subscribe**.
- `bodyValue(parts)` không chứng minh mọi phần đều unbuffered; Resource file và JSON/object converters có semantics khác nhau.

Không gọi `.block()` trên Netty event-loop chỉ để “đợi upload xong”. Hãy trả `Mono` hoặc compose với pipeline đang chạy. Background jobs có thể subscribe dưới lifecycle owner rõ, với bounded concurrency.

### 14.1. Dạng ngắn với BodyInserters.fromMultipartData

```java
Mono<Void> result = webClient.post()
    .uri("/v1/upload")
    .body(
        BodyInserters
            .fromMultipartData("caseId", "case-42")
            .with("documents",
                new FileSystemResource(invoice)))
    .retrieve()
    .bodyToMono(Void.class);
```

Dùng khi số parts ít. Với per-part JSON/media type, repeated fields/filename tùy chỉnh và nhiều file, `MultipartBodyBuilder` dễ đọc, dễ test hơn.

### 14.2. Reactive request không đồng nghĩa tự động retry an toàn

Nếu dùng `.retryWhen(...)` phía sau `WebClient`:

- Body phải có khả năng phát lại đúng bytes ở subscription mới.
- File phải còn tồn tại/không bị sửa giữa các attempts.
- Server phải có idempotency contract, đặc biệt khi upload dẫn tới tạo attachment mới.
- Fallback/cancellation phải release DataBuffers.
- Mọi attempt cần rate limiter/bulkhead/deadline phù hợp.

Một publisher từ upload in-flight chỉ phát được một lần sẽ không trở nên replayable chỉ vì nằm trong `Mono.defer`.

## 15. WebClient: asyncPart cho nguồn dữ liệu reactive

`MultipartBodyBuilder.asyncPart` nhận một `Publisher` cho part content, kèm element type. Khi nguồn là file trên disk và có thể cung cấp `Flux<DataBuffer>`, phần bytes có thể được phát theo demand.

Ví dụ:

```java
Path largeFile = Path.of(
    "/var/app/staging/large-report.bin");

Flux<DataBuffer> fileChunks = DataBufferUtils.read(
    largeFile,
    new DefaultDataBufferFactory(),
    64 * 1024
);

MultipartBodyBuilder builder =
    new MultipartBodyBuilder();

builder.part("caseId", "case-42");

builder.asyncPart(
        "documents", fileChunks, DataBuffer.class)
    .filename("large-report.bin")
    .contentType(MediaType.APPLICATION_OCTET_STREAM);

Mono<UploadResult> upload = webClient.post()
    .uri("/v1/cases/attachments")
    .contentType(MediaType.MULTIPART_FORM_DATA)
    .bodyValue(builder.build())
    .retrieve()
    .bodyToMono(UploadResult.class);
```

`DataBufferUtils.read(Path, DataBufferFactory, bufferSize)` đọc thành `Flux<DataBuffer>` và đóng underlying channel khi Flux kết thúc/cancel theo contract Spring. `DefaultDataBufferFactory` tạo buffers không pooled; khi dùng Netty pooled buffers cần xem ownership và release semantics.

**Cần hiểu trước production:**

1. `64 * 1024` là kích thước buffer mục tiêu của **một lần đọc**, không phải trần toàn bộ upload memory.
2. `asyncPart` cho publisher không biết length có thể khiến HTTP encoder sử dụng streaming transfer với tổng Content-Length chưa biết.
3. Không ghép `fileChunks.collectList()` để “đợi đủ file”: làm mất ưu điểm streaming.
4. Nếu file bị thay đổi giữa subscriptions, retry có thể gửi bytes không nhất quán.
5. Không giả định mọi reactive codecs, outbound connectors và proxies hỗ trợ cùng cơ chế streaming.
6. Trên cancellation, kiểm tra channel đóng và DataBuffer không leak; nếu dùng pooled buffers, xử lý `doOnDiscard` theo ownership và operator cụ thể.

### 15.1. Hợp đồng của một publisher file part

Một publisher upload phải:

- Emit bytes **đúng thứ tự**.
- Hoàn thành (terminal complete) khi hết file.
- Không emit `null`, không tự emit lỗi sau completion.
- Tuân thủ demand hoặc bounded buffering.
- Hỗ trợ cancellation không giữ file descriptor mãi.
- Báo error cho read failure thay vì bỏ qua rồi gửi request partial như thành công.
- Có chính sách re-subscription nếu retry được bật.

Một live `Flux<DataBuffer>` từ inbound request **không tự có** khả năng replay. Nếu cần retry, phải spool/snapshot hoặc áp protocol resumable/idempotent.

## 16. PartEvent: stream tuần tự cả cấu trúc multipart

Từ Spring Framework 6.0, `PartEvent` cho phép biểu diễn multipart như một stream các sự kiện. `FormPartEvent.create` tạo event cho form field; `FilePartEvent.create` tạo stream file events từ Resource hoặc `Flux<DataBuffer>`.

```java
Resource first = new FileSystemResource(invoice);
Resource second = new FileSystemResource(photo);

Flux<PartEvent> events = Flux.concat(
    FormPartEvent.create("caseId", "case-42"),
    FormPartEvent.create("tags", "finance"),
    FormPartEvent.create("tags", "priority"),
    FilePartEvent.create("documents", first),
    FilePartEvent.create("documents", second)
);

Mono<UploadResult> response = webClient.post()
    .uri("/v1/cases/attachments")
    .body(events, PartEvent.class)
    .retrieve()
    .bodyToMono(UploadResult.class);
```

`FilePartEvent.create` có overloads hỗ trợ Resource/Path hoặc explicit filename, Content-Type và Flux<DataBuffer>. Khi cần sửa part headers, dùng overload có `Consumer<HttpHeaders>` hoặc xây `MultipartBodyBuilder` nếu dễ hiểu hơn.

### 16.1. Không tự sắp xếp xen kẽ chunks giữa các parts

Multipart có delimiter và part headers. Nếu một file cần nhiều DataBuffers, **các chunks của file đó** phải thuộc **cùng một part liên tục** cho đến event cuối. Đừng dùng `flatMap` không bảo toàn order để trộn chunks của hai files; `Flux.concat` giữ thứ tự các phần. `PartEvent.isLast()` cho biết event kết thúc một part.

### 16.2. Khi cần proxy/replay một inbound multipart

Spring WebFlux có thể đọc inbound multipart thành `Flux<PartEvent>` và chuyển trực tiếp làm outbound request:

```java
@PostMapping(
    path = "/relay",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
public Mono<Void> relay(
        @RequestBody Flux<PartEvent> incoming) {

    return downstreamWebClient.post()
        .uri("/v1/receive")
        .body(incoming, PartEvent.class)
        .retrieve()
        .bodyToMono(Void.class);
}
```

Đây là skeleton **relay streaming** khi hai phía đã có hợp đồng tin cậy, đúng field structure và HTTP security context. Nó không phải khuyến nghị công khai một generic multipart relay:

- Phải authenticate/authorize caller và downstream.
- Phải kiểm field names, filenames, part count, types, total bytes và nested structures theo policy.
- Không relay arbitrary `Authorization`/`Host`/cookies headers từ inbound.
- Một inbound `Flux<PartEvent>` thường **one-shot**; không tự retry outbound POST sau khi một phần body đã gửi.
- `PartEvent.content()` có thể chứa pooled `DataBuffer`; khi filter/discard/reject, cần **consume hoặc release** buffer. Chỉ dựa vào garbage collector là không đủ.
- Nếu phần upload là tệp nguy cơ cao, dùng quarantine/scan và staged workflow trước khi gửi partner thay vì streaming thẳng.
- Nếu downstream trả lỗi giữa upload, cần propagation/cancellation và cleanup; không tự đảm bảo server đã rollback.

## 17. DataBuffer ownership khi upload và relay

`DataBuffer` có thể bọc Netty pooled `ByteBuf` với reference counting. Ai **đang sở hữu** buffer chịu trách nhiệm chuyển/tiêu thụ/release đúng một lần theo contract.

Ví dụ một pipeline lọc buffers có thể cần:

```java
Flux<DataBuffer> source =
    incomingFilePart.content();

Flux<DataBuffer> checked =
    source
        .doOnNext(buffer -> {
            // Chỉ quan sát nhanh, không mutate bytes.
            uploadMetrics.recordBytes(
                buffer.readableByteCount());
        })
        .doOnDiscard(
            DataBuffer.class, DataBufferUtils::release);
```

`doOnDiscard` chỉ giúp trong những operator hỗ trợ discard hook khi buffer **bị bỏ** trước khi writer nhận, không tự làm mọi case leak-safe. Khi buffer được chuyển cho message writer, **đừng** tự release sớm rồi gây use-after-release hoặc double release. Với `PartEvent`, nếu logic của bạn tiêu thụ một event mà không forward nội dung, phải giải phóng `event.content()` theo contract Spring.

### 17.1. Các tình huống cleanup phải thử

- Caller hủy subscription khi 30% file đã gửi.
- Downstream trả 413 sau headers hoặc giữa body.
- TLS connection reset khi đang upload.
- File bị xóa/sai permission trong lúc đọc.
- Gateway timeout giữa part 2 và part 3.
- Encoder/metadata JSON part ném exception trước khi file part bắt đầu.
- App shutdown trong lúc có nhiều uploads.
- HTTP request retry sau một attempt đã gửi part bytes.

Không thể chứng minh cleanup chỉ bằng test `Mono.just(ok)`; cần integration test với HTTP server giữ body/chậm đọc/đóng kết nối.

## 18. JDK HttpClient 17: BodyPublishers.concat để tự tạo multipart

JDK `java.net.http.HttpRequest.BodyPublishers` có `ofFile`, `ofString`, `ofInputStream`, `ofByteArray` và `concat` (có từ Java 16). **JDK HttpClient không cung cấp high-level multipart builder tương đương `MultipartBodyBuilder`** trong các API Java 17 thông dụng.

Một ví dụ **cố định schema** ghép form field và hai files bằng các `BodyPublisher`:

```java
static HttpRequest.BodyPublisher multipartBody(
        String boundary,
        String caseId,
        Path firstPdf,
        Path secondPng)
        throws FileNotFoundException {

    List<HttpRequest.BodyPublisher> chunks =
        new ArrayList<>();

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "--" + boundary + "\r\n"
        + "Content-Disposition: form-data; "
        + "name=\"caseId\"\r\n"
        + "Content-Type: text/plain; charset=UTF-8\r\n"
        + "\r\n"
        + caseId + "\r\n",
        StandardCharsets.UTF_8));

    addFile(chunks, boundary, firstPdf,
        "invoice.pdf", "application/pdf");

    addFile(chunks, boundary, secondPng,
        "photo.png", "image/png");

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "--" + boundary + "--\r\n",
        StandardCharsets.UTF_8));

    return HttpRequest.BodyPublishers.concat(
        chunks.toArray(new HttpRequest.BodyPublisher[0]));
}

static void addFile(
        List<HttpRequest.BodyPublisher> chunks,
        String boundary,
        Path source,
        String safeName,
        String contentType)
        throws FileNotFoundException {

    // Chỉ tên/các MIME types do server-side code chọn.
    if (!safeName.matches("[A-Za-z0-9._-]{1,100}")) {
        throw new IllegalArgumentException("Bad filename");
    }

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "--" + boundary + "\r\n"
        + "Content-Disposition: form-data; "
        + "name=\"documents\"; filename=\""
        + safeName + "\"\r\n"
        + "Content-Type: " + contentType + "\r\n"
        + "\r\n",
        StandardCharsets.UTF_8));

    chunks.add(HttpRequest.BodyPublishers.ofFile(source));

    chunks.add(HttpRequest.BodyPublishers.ofString(
        "\r\n", StandardCharsets.UTF_8));
}
```

Dùng:

```java
String boundary =
    "----JavaUpload-" + UUID.randomUUID();

HttpRequest request = HttpRequest.newBuilder(
        URI.create(
            "https://upload.partner.example.invalid/v1/cases/attachments"))
    .header("Content-Type",
        "multipart/form-data; boundary=" + boundary)
    .timeout(Duration.ofSeconds(60))
    .POST(multipartBody(
        boundary, "case-42", invoice, photo))
    .build();

HttpResponse<String> response = httpClient.send(
    request, HttpResponse.BodyHandlers.ofString());
```

**Giới hạn và yêu cầu an toàn:**

- Đây là **mẫu học tập có schema cố định**, không phải một multipart encoder tổng quát. Tên field, filename và media type phải được kiểm/escape chặt; không nối raw user input vào header.
- `caseId` là **body của text part**, không phải header; vẫn cần giới hạn length, validation và đảm bảo nó không tình cờ chứa chuỗi delimiter. Random boundary có xác suất trùng cực thấp nhưng RFC yêu cầu không xuất hiện như delimiter trong body; sản phẩm nghiêm ngặt nên dùng thư viện đã xử lý MIME framing.
- Body publishers gửi file bytes trực tiếp mà không phải tạo `byte[]` lớn; encoder tạo CRLF/header segments nhỏ.
- `BodyPublishers.concat` có known length chỉ khi **mọi publishers** có known length; không tự set `Content-Length`.
- `ofFile` đọc file vào lúc gửi; source file phải tồn tại và không đổi giữa attempts. Một FileNotFound/permission error cũng có thể xảy ra khi body đang publish.
- `concat` có thể được subscribe nhiều lần, và publishers bên trong cũng có thể bị subscribe lại; khả năng replay đúng bytes vẫn phụ thuộc nguồn và idempotency server.
- Đừng cấp cùng boundary với custom user-provided text mà không hiểu collision policy; dùng một multipart library khi cần Unicode/special part headers/field counts động.

### 18.1. ofInputStream và retry

`BodyPublishers.ofInputStream(Supplier<InputStream>)` được thiết kế để gọi supplier khi phải gửi lại request body. Nếu supplier chỉ trả **cùng một InputStream đã bị tiêu thụ**, attempt sau có thể thiếu bytes hoặc lỗi. Supplier phải **mở stream mới từ nguồn có thể replay**, quản lý exception/close đúng, và request operation vẫn phải idempotent.

### 18.2. Gửi JSON part trong JDK custom body

Khi cần `metadata`, thêm header segment có `Content-Disposition: form-data; name="metadata"`, `Content-Type: application/json` và JSON bytes được serialize bằng Jackson/JSON encoder an toàn. Đừng nhúng raw JSON từ user trực tiếp vào header hoặc lẫn vào boundary. Với nhiều fields/files động, custom MIME encoder cần giải quyết order, Unicode, escaping, exact length, cancellation và malformed input; ưu tiên Spring/Apache multipart builder.

## 19. Apache HttpClient 5: MultipartEntityBuilder

Apache HttpClient 5 có `org.apache.hc.client5.http.entity.mime.MultipartEntityBuilder` để tạo multipart form-data, hỗ trợ text body, file/body bytes và input stream. Với file-backed `FileBody`, thư viện có thể serialize multipart mà không buộc tải toàn bộ file vào Java heap.

```java
HttpEntity entity = MultipartEntityBuilder.create()
    .addTextBody(
        "caseId", "case-42",
        ContentType.TEXT_PLAIN.withCharset(
            StandardCharsets.UTF_8))
    .addTextBody(
        "tags", "finance",
        ContentType.TEXT_PLAIN.withCharset(
            StandardCharsets.UTF_8))
    .addTextBody(
        "tags", "priority",
        ContentType.TEXT_PLAIN.withCharset(
            StandardCharsets.UTF_8))
    .addTextBody(
        "metadata",
        "{\"source\":\"portal\",\"version\":2}",
        ContentType.APPLICATION_JSON)
    .addBinaryBody(
        "documents",
        invoice.toFile(),
        ContentType.create("application/pdf"),
        "invoice.pdf")
    .addBinaryBody(
        "documents",
        photo.toFile(),
        ContentType.create("image/png"),
        "photo.png")
    .build();

HttpPost post = new HttpPost(
    "https://upload.partner.example.invalid/v1/cases/attachments");
post.setEntity(entity);

int status = apacheHttpClient.execute(
    post, response -> response.getCode());
```

`apacheHttpClient` là `CloseableHttpClient` singleton/bean do ứng dụng quản lý. Response handler chỉ trả status cho ngắn gọn, **không** decode body/verify upload result; production cần xử lý success/error payload, timeouts, request ID và cleanup. JSON part trong ví dụ là String đã được cung cấp có kiểm soát; với business DTO dùng JSON serializer và schema phù hợp.

**Chú ý:**

- `MultipartEntityBuilder` tự sinh boundary tương ứng entity Content-Type; không tự hardcode header riêng.
- `addTextBody` và `addBinaryBody` gọi nhiều lần với cùng tên để tạo repeated parts.
- `File` body có khả năng mở lại, nhưng chỉ replay đúng bytes nếu file không đổi; `InputStream` body thường **non-repeatable**.
- `MultipartEntityBuilder.addBinaryBody(String, Path)` có ở các bản Apache mới (ví dụ 5.6); nếu dùng 5.2–5.5, overload `File` có tính tương thích rộng hơn.
- Có sự khác biệt API và charset/escaping giữa Apache 5.x versions và các multipart modes; chọn mode/charset theo hợp đồng đối tác và integration tests.
- `HttpEntity.isRepeatable()` cho biết capability của entity implementation, **không** đảm bảo retry side-effect-safe.
- Đối với `CloseableHttpClient.execute`, dùng response handler hoặc try-with-resources cho `CloseableHttpResponse`, không bỏ quên consumption/closure.

### 19.1. InputStreamBody cần lifecycle riêng

`MultipartEntityBuilder.addBinaryBody(..., InputStream, ContentType, filename)` nhận một stream có thể đã mở. Sau attempt lỗi, stream có thể đã bị tiêu thụ một phần và không thể replay; phải bảo đảm ai sẽ close stream và xử lý cancellation. Với upload lớn từ inbound one-shot stream, thường nên dùng workflow không retry hoặc staging file có quota trước khi phát.

### 19.2. Pool và Apache request config

Multipart không thay pool/timeout: cấu hình connection manager max total/per-route, acquire/connect/response timeouts, TLS, proxy và redirect policy riêng. Một upload lâu giữ leased connection tới khi body gửi xong và response xử lý đúng; retry bừa làm tăng cạnh tranh pool và tải server.

## 20. OkHttp: MultipartBody.Builder

OkHttp cũng cung cấp builder cho `multipart/form-data`, gắn `name` và `filename` vào từng `RequestBody`:

```java
MediaType pdf = MediaType.parse("application/pdf");
MediaType png = MediaType.parse("image/png");

RequestBody body = new MultipartBody.Builder()
    .setType(MultipartBody.FORM)
    .addFormDataPart("caseId", "case-42")
    .addFormDataPart("tags", "finance")
    .addFormDataPart("tags", "priority")
    .addFormDataPart(
        "documents", "invoice.pdf",
        RequestBody.create(pdf, invoice.toFile()))
    .addFormDataPart(
        "documents", "photo.png",
        RequestBody.create(png, photo.toFile()))
    .build();

Request request = new Request.Builder()
    .url("https://upload.partner.example.invalid/v1/cases/attachments")
    .post(body)
    .build();

try (Response response =
         okHttpClient.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "Upload HTTP " + response.code());
    }
}
```

Ví dụ dùng **Java-facing API của OkHttp 4.x**; một số overload `RequestBody.create(...)` đã đổi thứ tự parameters/được deprecated giữa các dòng OkHttp. Với OkHttp 5.x hoặc Kotlin, tham khảo overloads thực tế/BOM. Không copy source code của OkHttp 3.x cũ mà không kiểm thử.

`OkHttpClient` nên được tái sử dụng với connection pool/dispatcher/call timeout được quản lý. `Call.execute()` là blocking; gọi nó trên Reactor Netty event-loop là chống mẫu.

**Điểm cần xác minh:** outbound request có nhiều `documents` parts, form fields có đúng encoding, tất cả file bytes gửi nguyên, header authorization gắn đúng partner. Client phải xử lý cả server errors và file read errors, không chỉ response 2xx.

## 21. Server-side contract dùng để kiểm tương thích client

Bài tập này tập trung **HTTP client**, nhưng hiểu cách server decode giúp thiết kế test. Ví dụ một Spring MVC endpoint có thể nhận:

```java
@PostMapping(
    path = "/v1/cases/attachments",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
public ResponseEntity<UploadResult> receive(
        @RequestParam("caseId") String caseId,
        @RequestParam(name = "tags", required = false)
            List<String> tags,
        @RequestPart("metadata") CaseMetadata metadata,
        @RequestPart("documents")
            List<MultipartFile> documents) {

    // Validate count, bytes, type, auth, tenant and quotas.
    // Stage, scan, then commit, returning a typed result.
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(new UploadResult(/* server-defined fields */));
}
```

Đây là **skeleton server-side kiểm tra hợp đồng**, chưa có validation/implementation thực; `CaseMetadata` và `UploadResult` là application DTOs. `@RequestPart("metadata")` cần Content-Type cho JSON part và message converter thích hợp, còn `@RequestPart List<MultipartFile>` nhận nhiều occurrences của field `documents`.

Một server WebFlux có thể dùng `FilePart`/`PartEvent`; `MultipartFile` là abstraction Servlet và không thể tự đưa vào mọi reactive upload endpoint.

### 21.1. Nhận nhiều files khác field names

Đừng nhầm:

- `documents` lặp 3 lần: ba files cho **cùng field**.
- `frontImage` và `backImage`: hai field names **khác** theo API contract.
- `attachments[0]`, `attachments[1]`: naming pattern tùy backend framework, không phải bắt buộc của RFC.
- Nested multipart/mixed: legacy form-data, không nên gửi mới.
- ZIP archive chứa nhiều files trong **một file part**: dữ liệu và rủi ro giải nén hoàn toàn khác.

Test phải xác minh server parser thực nhận **đúng number of file parts**, không chỉ rằng HTTP request có status 200.

## 22. Retry và idempotency: body replayable vẫn chưa đủ

**Replayable body** nghĩa là client có thể phát lại cùng bytes của multipart, có thể từ file-backed source hoặc một supplier mở lại stream. **Idempotent operation** nghĩa là retry cùng một logical operation không tạo thêm side effect ngoài hợp đồng. Hai điều kiện **khác nhau**.

Ví dụ upload tạo attachment records:

```text
Attempt 1:
  Client sends all file bytes.
  Server stores files, commits database.
  Response 201 is lost due to connection reset.

Attempt 2:
  Client sends exactly the same multipart body again.
  Without idempotency: server may create duplicate records/files.
```

`FileSystemResource` replayable hoặc `BodyPublishers.ofFile` không làm server hiểu hai attempts là cùng một business operation.

### 22.1. Idempotency-Key và business operation ID

Nếu partner hỗ trợ idempotency:

```http
POST /v1/cases/attachments HTTP/1.1
Idempotency-Key: operation-41f6c2
Content-Type: multipart/form-data; boundary=<generated>
Authorization: Bearer [redacted]
```

- Key được tạo **một lần cho logical operation**, giữ nguyên trên mọi attempts.
- Server lưu kết quả xử lý/deduplicate theo key, identity/tenant và request fingerprint.
- Nếu một attempt mới có cùng key nhưng content khác, server nên xử lý conflict theo contract.
- Không generate key mới bên trong retry loop.
- Không dùng chung key cho hai uploads khác nhau; đừng log raw secret-like keys ở các nơi không cần thiết.
- Thời gian giữ idempotency record và behavior sau TTL phải được API định nghĩa.

`Idempotency-Key` là một quy ước API có thể được chuẩn hóa/tùy biến theo đối tác; không giả định mọi Resource Server tự hỗ trợ chỉ vì header hiện diện. Nếu server không có hợp đồng deduplication, **không retry tự động khi outcome UNKNOWN**.

### 22.2. Body bytes thay đổi giữa attempts

Ngay cả khi cùng source path, file có thể bị mutate trước attempt 2:

- Header `Content-Length` đã tính theo size cũ.
- File bytes mới khác checksum của attempt trước.
- Server idempotency fingerprint có thể coi là conflict.
- File bị move/xóa khiến second attempt lỗi.
- Một JSON metadata part có timestamp/nonce được tạo lại mỗi subscription.

Cần **snapshot/stage immutable file**, tính checksum khi cần, giữ metadata/field order ổn định và tạo operation ID trước retry. Nếu tài nguyên không thể replay hoặc business không chấp nhận duplicate, tắt automatic retries cho upload.

### 22.3. Phân loại lỗi trước khi retry

| Lỗi | Retry ngay? | Nhận xét |
|---|---|---|
| 400 malformed multipart/boundary | Không | Sửa encoder/schema |
| 401/403 | Không retry file upload mù | Kiểm auth/scope, không bypass |
| 409 idempotency conflict | Không gửi body khác dưới cùng key | Query/resolve outcome |
| 411 Length Required | Không retry y hệt unknown-length body | Chọn known length/staging |
| 413 Payload Too Large | Không | Chia/sửa payload nếu API hỗ trợ |
| 415 Unsupported Media Type | Không | Sửa Content-Type/part |
| 422 validation failed | Không | Sửa data contract |
| 429 rate limited | Có thể backoff | Theo Retry-After và total deadline |
| 502/503/504 | Có thể khi idempotent | Giới hạn attempts, backoff+jitter |
| TCP reset sau gửi body | Outcome UNKNOWN | Reconcile trước hoặc idempotency contract |
| File read error local | Thường không | File/permission/integrity lỗi |
| Bulkhead full | Không retry tức thì | Local overload; admission policy |
| Timeout | Không suy server chưa commit | Check status/reconciliation |

### 22.4. Resilience decorator đặt ở scope nào?

Một pipeline thích hợp cho idempotent/replayable upload có thể là:

```text
OverallDeadline(
  CircuitBreaker(
    Retry(bounded, idempotent-only)(
      RateLimiter(per HTTP attempt)(
        Bulkhead(per HTTP attempt)(
          HTTP multipart upload
        )
      )
    )
  )
)
```

- Bulkhead cap là số uploads concurrently active, không phải file parts.
- RateLimiter tính mỗi outbound HTTP attempt, không phải mỗi file part.
- Deadline bao gồm pool acquire, connect/TLS, gửi body, chờ server response, retries/backoff.
- Retry không lặp `CallNotPermittedException` hoặc `BulkheadFullException` mù.
- Không dùng một per-attempt response timeout để ngụ ý đã có **total upload deadline**.

## 23. Upload là giao dịch hai chiều: request chưa hoàn tất thì status có thể chưa đủ

Một HTTP client có thể nhận lỗi ở các mốc khác nhau:

```mermaid
flowchart TD
    A["Acquire connection"] --> B["DNS/TCP/TLS"]
    B --> C["Send request headers"]
    C --> D["Send part 1: form fields"]
    D --> E["Send file chunks"]
    E --> F["Send closing boundary"]
    F --> G["Wait response headers"]
    G --> H["Read/validate result body"]
    H --> I["Business commit observed"]
    B --> X["Network failure"]
    D --> X
    E --> X
    F --> X
    G --> X
    X --> Y{"Server side effect known?"}
    Y -->|"No, or unknown"| Z["Status query/reconciliation"]
    Y -->|"Idempotent retry supported"| R["Retry within budget"]
```

Một connection reset trong `E` có thể xảy ra sau khi server đã nhận một phần bytes; một reset trong `G` có thể xảy ra sau khi server đã commit. **Không** trả “upload thất bại chắc chắn” chỉ vì client thấy timeout. Dùng trạng thái `PENDING`/`UNKNOWN` và lookup endpoint nếu hợp đồng hỗ trợ.

### 23.1. Tách nhận file và xử lý file

Một API tốt cho file lớn thường:

1. Nhận bytes + xác thực + giới hạn.
2. Ghi staging/temp object.
3. Verify checksum/size/schema.
4. Scan/transform theo policy.
5. Commit metadata/file ownership.
6. Trả upload ID/status có thể tra cứu.

Nếu service trả `202 Accepted` vì scan bất đồng bộ, client phải theo dõi trạng thái hoàn tất, không biến “accepted” thành “đã xử lý thành công”.

### 23.2. Partial success và bù trừ

Nếu một request có 5 file parts, server có thể:

- Atomic commit cả 5 hoặc rollback tất cả.
- Lưu 3/5 rồi trả danh sách outcomes.
- Tạo upload session với từng file statuses.

Hợp đồng phải nói rõ atomicity, lỗi per-file, cleanup parts và cách retry **những file nào** mà không nhân side effects. Không dựa vào một status 200/207 chung để suy mọi part đã thành công.

## 24. Cancellation, resource cleanup và “upload bị ngắt”

Cancellation có thể đến từ caller, gateway timeout, shutdown hoặc Reactor `timeout()`:

- Body publisher phải ngừng đọc file/giải phóng handle.
- HTTP client phải release connection hoặc reset stream theo backend.
- DataBuffers đã discard phải được release nếu pooled.
- Local temp file phải có owner và cleanup khi không còn cần hoặc hết TTL.
- Remote server **có thể** tiếp tục xử lý bytes đã nhận; cần reconciliation nếu side effect.
- Bulkhead permit chỉ release khi logical execution/lifecycle tương ứng kết thúc.
- Metrics phân biệt `completed`, `failed`, `cancelled` và `unknown outcome`.

Không tự `subscribe()` trong helper rồi trả response thành công trước khi `Mono` hoàn tất. Trong WebFlux, thường trả publisher để framework điều phối cancellation/response lifecycle.

### 24.1. Giới hạn upload time không chỉ là response timeout

Một file 2 GiB trên mạng chậm có thể tốn hàng phút để gửi body. `responseTimeout` của transport không luôn bảo vệ **toàn thời gian từ đầu upload đến khi nhận đủ response**. Cần overall deadline ở scope logical operation, có kiểm tra upload throughput/idle write nếu backend hỗ trợ, và timeout pool acquire, connect, TLS, server response riêng.

### 24.2. Temp files phải có trạng thái

Một file staged thuộc một logical upload operation nên có: owner/tenant, ID, path, size, checksum, createdAt/expiry, trạng thái `READY/IN_FLIGHT/COMPLETED/FAILED/UNKNOWN`. Chỉ cleanup theo policy; không xóa staged file ngay khi request timeout nếu cần reconciliation/retry hợp lệ. Ngược lại, đừng giữ vô hạn khiến disk đầy.

## 25. Security: outbound upload có thể làm lộ file/credential

Multipart upload không chỉ có rủi ro từ **server nhận file**; HTTP client có thể bị lợi dụng để **đọc file local hoặc chuyển tài liệu nhạy cảm sang nơi không được phép**.

### 25.1. Path traversal và local file exfiltration

Sai:

```java
Path chosen = Path.of(request.getParameter("filePath"));
parts.add("documents", new FileSystemResource(chosen));
```

Nếu user input được dùng nguyên làm local path, attacker có thể đọc file config, secret mount hoặc tenant khác. Đúng hơn:

- Nhận **file ID** hoặc staged upload ID đã được server cấp.
- Lookup owner/tenant trong database.
- Resolve path trong storage root được phê duyệt, kiểm symlink và file type.
- Không theo arbitrary absolute paths từ user.
- Dùng dedicated file service có least-privilege filesystem permissions.

### 25.2. Outbound destination/SSRF

Không gửi file hoặc `Authorization` tới URL từ user mà thiếu kiểm scheme, exact hostname, port, IP/connect-time allowlist và redirects. Kể cả nếu file lấy từ nguồn an toàn, **destination** có thể sai. Tách RestClient/WebClient theo đối tác với base URL/trust boundary cố định và policy TLS/credentials riêng.

### 25.3. Content validation và malware

OWASP File Upload Cheat Sheet khuyến nghị nhiều lớp ở phía nhận:

- Allowlist file extensions/types theo nghiệp vụ.
- Không tin `Content-Type` do client gửi như chứng cứ file thật.
- Kiểm file signature/content, đồng thời hiểu signature không đủ chống mọi attack.
- Giới hạn file size, count, compressed/uncompressed ratio và parser resources.
- Đổi tên lưu trữ, tránh webroot trực tiếp, kiểm authorization/tenant.
- Scan antivirus/sandbox/CDR khi áp dụng, không xử lý file như executable.
- Chặn archive bombs, XSS trong tài liệu hiển thị và unsafe parsers.

Ở phía gửi, cần bảo vệ dữ liệu bí mật, encryption/TLS, checksums và đúng partner; **không** gắn multipart boundary/filename do attacker điều khiển trực tiếp vào raw HTTP header.

### 25.4. Giới hạn trước khi phát request

| Giới hạn | Nếu bỏ qua |
|---|---|
| Số files và parts | Too many parts, parser/memory exhaustion |
| Mỗi file và tổng bytes | Disk/network/heap abuse |
| Field text length | JSON/converter memory exhaustion |
| Filename và headers length | Header injection/parser overload |
| Concurrent uploads | Pool/socket/thread starvation |
| Allowed destination và methods | Exfiltration/SSRF |
| Token scopes và mTLS identity | Credential leakage/cross-tenant access |
| Retry count và business deadline | Duplicate files, cascading upstream overload |

## 26. Upload bằng presigned URL hoặc resumable protocol

Khi files có kích thước hàng trăm MiB/GB, đi qua integration server để tạo multipart không phải lúc nào cũng tối ưu.

### 26.1. Presigned direct upload

Một cách khác:

1. Backend authenticate user/tenant và xin một URL/token upload có **phạm vi hẹp và thời hạn ngắn** từ object storage.
2. Client gửi raw bytes trực tiếp đến object storage.
3. App nhận object ID/checksum, xác minh hoàn tất/ownership.
4. App gắn metadata hoặc báo đối tác đã có object.
5. Expired/unused upload được cleanup.

Presigned URL là một bearer capability; không log đầy đủ URL/query token và không cho người nhận đổi object key tùy ý. Không dùng URL presigned upload như một generic fetch SSRF primitive. Nếu đối tác yêu cầu `multipart/form-data` trực tiếp thì vẫn phải theo contract của họ.

### 26.2. “Multipart upload” của object storage là khái niệm khác

S3 và các object stores có **multipart upload API** chia một object thành nhiều **parts của upload session** với part numbers/ETags; nó **không đồng nghĩa** MIME `multipart/form-data` có `Content-Disposition` và boundary. Một hệ thống có thể dùng cả hai ở các tầng khác nhau, nhưng thuật ngữ phải được phân biệt khi thiết kế.

### 26.3. Resumable upload không phải HTTP retry của một POST duy nhất

Các giao thức chia chunk/resume như tus hoặc custom upload sessions có upload offset, chunk checksum, commit/abort và trạng thái server. Chúng cho phép tiếp tục sau mất mạng chính xác hơn việc retry gửi lại cả 2 GiB. Đổi lại là state/protocol complexity, cần có idempotency, expiry và access controls theo từng session.

## 27. TLS, proxy và auth ảnh hưởng upload như thế nào?

- **TLS/mTLS:** bảo vệ kênh/identity, nhưng không làm upload tự idempotent.
- **Proxy:** có thể giới hạn body size, buffering, chunked support, idle timeout và `100-continue`; test đường proxy thật.
- **Authorization:** chọn token đúng partner/tenant, không forward token khi redirect cross-origin.
- **Server API gateway:** có thể trả 413 trước backend app; client phải phân biệt gateway/body limit với business validation.
- **Connection pool:** upload lớn giữ leased connection lâu; số upload concurrent cần bulkhead riêng.
- **HTTP/2:** nhiều streams có thể dùng chung một TLS connection, không nhầm số connection với số upload đang chạy.
- **Timeout:** connect và read timeout không nhất thiết giới hạn tổng thời gian gửi body; áp deadline rõ.
- **Request signing:** ký HTTP headers/body digest có thể cần biết exact bytes, boundary và Content-Length. Nếu chữ ký phụ thuộc boundary sinh ngẫu nhiên, phải ký **bytes thực sẽ được gửi**, không ký JSON metadata rồi hy vọng đủ.

### 27.1. Không biến một request thành nhiều operations vô tình

Nếu interceptor tự retry, gateway tự retry và application cũng `retryWhen`, một upload logical có thể phát nhiều requests ngoài dự định. Kiểm tra HTTP client transport auto-retry, redirects và failover. Với file upload không có idempotency, nên tắt automatic retries hoặc kiểm rất chặt điều kiện replay.

### 27.2. Multipart và 100-continue

Với backend hỗ trợ, `Expect: 100-continue` có thể giảm lưu lượng khi server từ chối upload ngay từ headers, chẳng hạn unauthorized hoặc body quá lớn. Nó không thay body size validation, không ngăn mọi file bytes đã in-flight và không khẳng định server không xử lý nếu client timeout. Khi qua proxy, cần test `100 Continue`, final 4xx, timeout và fallback gửi body theo thực tế transport.

## 28. Theo dõi upload: tách logical operation, HTTP attempt và file part

Upload có nhiều scope đo khác nhau:

| Scope | Đơn vị | Cần quan sát |
|---|---|---|
| Logical upload | Một hồ sơ/nghiệp vụ | Started, completed, failed, unknown, duration |
| HTTP attempt | Một request thực gửi tới server | Status, bytes sent, retry number, network error |
| Multipart part | Một field/file trong request | Field name đã kiểm soát, size, content type, checksum |
| Connection | TLS/HTTP transport | Pool acquire, connect, TLS, write stall, reuse |
| Staging file | Local disk/object | Size, checksum, owner, TTL, lifecycle |
| Remote processing | API/worker phía nhận | Accepted, scanned, committed, partial failure |

### 28.1. Metrics gợi ý

| Metric đề xuất | Diễn giải |
|---|---|
| `upload.operations.total{outcome}` | Thành công, thất bại, unknown |
| `upload.operations.duration` | Thời lượng toàn logical upload |
| `upload.http.attempts.total{status}` | Attempts thực tới upstream |
| `upload.bytes.sent` | Bytes request đã viết xuống transport theo instrumented backend |
| `upload.files.count` | Số file parts mỗi operation |
| `upload.file.bytes` | Kích thước file đã staging |
| `upload.request.bytes.total` | Tổng body (gồm form fields/framing) nếu đo được |
| `upload.inflight` | Uploads đang hoạt động |
| `upload.retries.total{reason}` | Phân loại retries |
| `upload.cancellations.total` | Caller cancel/shutdown/deadline |
| `upload.staging.orphans` | File tạm không có owner hoặc quá TTL |
| `upload.validation.rejected{reason}` | Vượt size, wrong MIME, unknown field |
| `upload.remote.pending.age` | Thời gian chờ remote scan/commit |

Đây là **gợi ý tên metric**, không mặc định Spring/Apache/JDK tự sinh đầy đủ. Một `uploaded_bytes_sent` đo tại publisher không đồng nghĩa server **đã nhận và lưu** từng byte: bytes có thể đang nằm ở TLS/socket buffers hoặc bị lỗi trước server parse. Phân biệt `attempt bytes written`, `remote acknowledged result` và `business committed`.

### 28.2. Không log multipart body

Multipart có thể chứa hộ chiếu, hóa đơn, file ảnh, API tokens và thông tin cá nhân. Không bật full-body request logging trong RestClient/WebClient/OkHttp interceptor, reverse proxy hoặc tracing. Các metric labels chỉ nên gồm upstream name, operation type, part name từ allowlist và status class; không chứa filename do user nhập, raw content, token, request URL query hay checksum nhạy cảm nếu policy không cho phép.

### 28.3. Tiến độ upload phải có ý nghĩa

Nếu UI hiển thị 100% khi client đã viết xong bytes nhưng server còn virus scan/commit, người dùng có thể hiểu lầm đã hoàn tất. Đề xuất trạng thái:

```text
PREPARING -> UPLOADING -> REMOTE_RECEIVED
          -> VALIDATING/SCANNING -> COMPLETED

          -> FAILED / CANCELLED / UNKNOWN
```

Server trả 202 nên được biểu diễn `REMOTE_RECEIVED` hoặc `PROCESSING` theo contract, không tự coi là `COMPLETED`.

## 29. Kiểm thử multipart cần dựa trên HTTP bytes thực

Một integration test tốt dùng **HTTP server stub** và request parser (MockWebServer, WireMock hoặc server test có multipart support), không chỉ mock `RestClient`/`WebClient` trả `Mono.just(result)`.

### 29.1. Bằng chứng cần thu thập

1. HTTP method và URI đúng.
2. Top-level `Content-Type` là `multipart/form-data` và có một `boundary` hợp lệ.
3. Delimiters trong body khớp header boundary, có closing delimiter.
4. `Content-Disposition` mỗi part là `form-data` với `name` đúng.
5. File part có `filename`, `Content-Type` và raw bytes đúng.
6. Repeated fields: `tags` hai occurrences, `documents` hai occurrences.
7. JSON part `metadata` có `application/json`, parse ra đúng DTO.
8. Từng field text UTF-8 được decode đúng.
9. Không có `Content-Length` sai, MIME headers chứa injection, hoặc body bị truncation.
10. HTTP response status/body được parse đúng sau khi upload kết thúc.

### 29.2. Không test binary bằng contains(String)

Một bài test dạng:

```java
String raw = recorded.getBody().readUtf8();
assertTrue(raw.contains("invoice.pdf"));
```

có thể giúp debug phần text headers cho **fixture ASCII nhỏ**, nhưng **không chứng minh binary integrity** và có thể làm hỏng logic khi file chứa bytes không phải UTF-8. Với file PDF/PNG thực, parse MIME parts thành **raw byte arrays hoặc streams**, so sánh SHA-256/byte-for-byte với fixture.

### 29.3. MockWebServer: skeleton nhận một POST

```java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
        .setResponseCode(201)
        .setHeader(
            "Content-Type", "application/json")
        .setBody("{\"uploadId\":\"up-42\"}"));
    server.start();

    RestClient client = RestClient.builder()
        .baseUrl(server.url("/").toString())
        .build();

    MultiValueMap<String, Object> parts =
        new LinkedMultiValueMap<>();

    parts.add("caseId", "case-42");
    parts.add("tags", "finance");
    parts.add("tags", "priority");
    parts.add("documents",
        new FileSystemResource(testPdfPath));
    parts.add("documents",
        new FileSystemResource(testPngPath));

    ResponseEntity<String> response = client.post()
        .uri("/v1/cases/attachments")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .toEntity(String.class);

    assertEquals(201,
        response.getStatusCode().value());

    RecordedRequest request =
        server.takeRequest(5, TimeUnit.SECONDS);

    assertNotNull(request);
    assertEquals("POST", request.getMethod());

    String contentType =
        request.getHeader("Content-Type");

    assertNotNull(contentType);
    assertTrue(contentType.startsWith(
        "multipart/form-data;"));

    // Parse request.getBody().readByteArray()
    // bằng parser multipart của fixture test,
    // rồi assert từng field/file và checksum.
}
```

Cấu hình `MockWebServer`/`MockResponse`/`RecordedRequest` là ví dụ theo API OkHttp MockWebServer thường gặp; phiên bản 5.x có artifact/package khác, cần kiểm BOM. `testPdfPath` và `testPngPath` là test fixtures trong workspace kiểm soát, không phải file bất kỳ.

Quan trọng: `MockWebServer` thường cung cấp request body bytes, **không tự là bộ phân tích multipart đầy đủ** cho mọi version. Dùng parser MIME test đáng tin hoặc một server Spring test endpoint thực sự. **Không** assert rằng chuỗi boundary phải cố định; mỗi invocation có thể sinh một boundary khác.

## 30. Ma trận kiểm thử theo tình huống mạng, dữ liệu và concurrency

| Tình huống | Kết quả phải kiểm |
|---|---|
| Một text field và một file | `Content-Disposition`/bytes/type đúng |
| Hai files cùng field `documents` | Đúng hai parts với cùng `name` |
| Hai text `tags` trùng tên | Không ghi đè value trước |
| Metadata là JSON DTO | `application/json` part và parse thành công |
| File tên Unicode | Encoding theo contract; không header injection |
| Filename chứa CRLF/quote/path separators | Bị sanitize/reject; không phá MIME framing |
| Empty file | Gửi part có 0 file bytes đúng contract |
| Optional field thiếu | Chỉ bỏ part được phép, không gửi literal `null` |
| 20 files khi max 5 | Client pre-validation fail trước network |
| File vượt size cap | Không upload; audit đúng |
| Tổng parts vượt cap | Không làm parser exhaustion |
| File binary chứa CR/LF hoặc byte 0x00 | Bytes không bị decode/sửa |
| File bị sửa giữa retry | Checksum/immutable snapshot policy |
| File bị xóa sau precheck | Error, không báo upload thành công |
| JSON converter ném lỗi | Không rò handle/pool; không gửi partial success |
| Upstream trả 400/415/422 | Không retry vô hạn |
| Upstream trả 413 | Dừng upload, cleanup; không gửi lại nguyên payload |
| Gateway trả 411 | Chọn protocol phù hợp, không fake Content-Length |
| Proxy không hỗ trợ chunked | Fallback staging/known length theo contract |
| 100-continue rồi 417/final rejection | Không giả định body đã/không gửi nếu thiếu evidence |
| Server đọc rất chậm | Bounded buffers, write deadline, concurrency cap |
| Server reset sau 50% upload | Cancellation, unknown outcome, cleanup |
| Server commit rồi response bị mất | Idempotency/reconciliation |
| Caller cancel `Mono` | File channel/connection/buffers cleanup |
| Redirect 302 sang origin khác | Không gửi Authorization/file trái allowlist |
| TLS/mTLS handshake error | Không coi là lỗi validation của file |
| 100 concurrent uploads | Bulkhead cap, pool pending, memory/disk bounds |
| Two pods cùng retry một upload | Logical operation ID và dedup contract |
| HTTP/2 many streams | Logical upload concurrency không nhầm socket count |
| Multipart body với field injection | Parse/encode an toàn, schema được kiểm |
| Remote trả 202 processing | Không hiện trạng thái completed quá sớm |

Không dùng `Thread.sleep` cố định để chứng minh concurrency. Với server test có latch/scheduler, giữ hai HTTP uploads đang tiến hành rồi assert bulkhead của client không để attempt thứ ba bắt đầu; dùng test deadline để CI không treo.

### 30.1. Test repeatability bằng hai subscriptions/attempts

Với một body được cho phép retry:

1. Snapshot hai source files và metadata/operation ID.
2. Server stub nhận attempt 1, đọc đủ multipart body rồi cố ý cắt response.
3. Client retry **chỉ nếu** hợp đồng idempotency có hiệu lực.
4. Server nhận attempt 2.
5. Parse cả hai attempts; assert **cùng field values/file checksums**, cho phép boundary khác nếu semantic content giống.
6. Assert chỉ một business commit xảy ra theo operation ID.
7. Với `InputStreamResource`/one-shot inbound body, test nên chứng minh adapter **không retry** hoặc đã spool/snapshot đúng.

**Không** lấy “HTTP request body identical bytes including boundary” làm yêu cầu mặc định. Encoder có thể sinh boundary mới mỗi attempt; logical equality là values, filenames, metadata và file bytes theo contract.

### 30.2. Test byte count không đủ chứng minh integrity

Hai files khác bytes vẫn có cùng size. Với fixtures, tính SHA-256 cho raw file content trước và sau khi parser MIME tách part. Nếu API có checksum header/part metadata, đối chiếu ở server; tránh hash cả framing khi hợp đồng chỉ yêu cầu hash file bytes.

### 30.3. Test memory có ý nghĩa

Một upload file 500 MiB trên máy có heap giới hạn không nên cần tạo `byte[500 MiB]`. Theo dõi heap/direct memory, số DataBuffers đang sống, file descriptors, upload throughput, pool active connections và cancellation. Không dùng `getBody().readByteArray()` trong **load test thực với file lớn**, vì chính test stub sẽ gom body vào RAM và làm sai phép đo; dùng streaming server sink để tính hash/incremental byte count.

## 31. Phân tích sự cố thường gặp

### 31.1. Server nhận 1 file thay vì 3

**Triệu chứng:** multipart request có ba đường dẫn file trong code nhưng API nhận chỉ một attachment.

**Nguyên nhân:** dùng `Map.put` hoặc `MultiValueMap.set` thay `add`; hoặc gửi nested multipart/mixed mà server không hỗ trợ.

**Khắc phục:** tạo mỗi file thành một top-level part có cùng `name="documents"`, test số occurrences sau parsing.

### 31.2. Metadata JSON trở thành chuỗi text

**Triệu chứng:** server trả 415/422 hoặc `@RequestPart MetadataDto` không parse.

**Nguyên nhân:** client gửi `metadata` là String với `text/plain` hoặc top-level `application/json` sai.

**Khắc phục:** bọc DTO trong `HttpEntity`/`MultipartBodyBuilder.part(...).contentType(application/json)`, có Jackson converter và kiểm raw part Content-Type.

### 31.3. File upload lỗi khi retry lần hai

**Triệu chứng:** attempt đầu gửi một phần file, attempt sau nhận empty stream hoặc IOException.

**Nguyên nhân:** `InputStreamResource`/hot publisher one-shot đã bị consume; source file đã bị xóa; hoặc retry không re-create body.

**Khắc phục:** tắt retry với source không replayable; nếu nghiệp vụ yêu cầu retry thì staging/snapshot file, giữ operation idempotency key và test two-attempt parity.

### 31.4. Upload 1 GiB làm JVM OOM

**Triệu chứng:** application dùng `byte[]`/`collectList()` hoặc `ByteArrayResource` từ `Files.readAllBytes`.

**Nguyên nhân:** materialize toàn bộ file và có nhiều uploads concurrent.

**Khắc phục:** file-backed `Resource`/`ofFile` hoặc bounded `Flux<DataBuffer>`, global bulkhead, byte/part caps và disk staging quota.

### 31.5. Upload qua proxy trả 411 hoặc 413

**Triệu chứng:** local direct works, production gateway rejects body.

**Nguyên nhân:** chunked upload không được hỗ trợ hoặc gateway có max body size thấp hơn application server.

**Khắc phục:** đối chiếu contract từng hop, tính length đúng qua encoder, kiểm proxy policy; dùng known-length/file-backed body hoặc chia protocol khi được hỗ trợ. Không tự đặt sai Content-Length.

### 31.6. Trả 201 nhưng chỉ có hai trong ba files

**Triệu chứng:** UI báo thành công, server response mang `failedFiles` hoặc một async status chưa hoàn tất.

**Nguyên nhân:** client chỉ kiểm status, bỏ response schema/partial outcomes.

**Khắc phục:** parse typed UploadResult, validate per-file status và reconcile theo contract; không suy 201/202 tương đương atomic commit tất cả parts nếu API không hứa.

### 31.7. File được gửi sang đối tác sai

**Triệu chứng:** một WebClient chung có absolute URL, bearer default và redirect đến origin mới.

**Nguyên nhân:** destination không allowlist/SSRF, credential scoping sai.

**Khắc phục:** một client/adapter riêng per partner, URL validation, disable cross-origin redirects, TLS hostname check và network egress controls.

### 31.8. DataBuffer leak sau khi caller cancel

**Triệu chứng:** memory/direct buffer tăng theo upload bị hủy.

**Nguyên nhân:** `PartEvent.content()` bị discard mà không release, hoặc giữ DataBuffer trong queue ngoài Reactor.

**Khắc phục:** kiểm ownership/discard và cancellation qua integration tests; không release sớm buffers đã trao cho writer, tránh double-release.

## 32. So sánh thực hành các HTTP client

| Client | Multipart API | File-backed upload | Streaming/Publisher | Cảnh báo trọng yếu |
|---|---|---|---|---|
| Spring RestClient | `MultiValueMap` + `HttpEntity` | `FileSystemResource`/`PathResource` | Blocking request factory semantics | Không mất repeated parts, có timeouts/pool |
| Spring WebClient | `MultipartBodyBuilder` | `Resource` | `asyncPart`, `PartEvent` | Subscription/cancellation, DataBuffer lifecycle |
| JDK HttpClient 17 | Tự ghép `BodyPublishers.concat` | `BodyPublishers.ofFile` | `ofInputStream`, `fromPublisher` | Không có high-level multipart builder, escaping |
| Apache HttpClient 5 | `MultipartEntityBuilder` | `FileBody` | `InputStreamBody` | Repeatability, version-specific overloads |
| OkHttp | `MultipartBody.Builder` | File-backed `RequestBody` | Custom RequestBody/duplex theo version | Không nhầm sync/async Dispatcher và retries |
| Raw HTTP transport | Tự encode MIME | Tùy implementation | Tùy | Rủi ro boundary/CRLF/header injection |

**Không có client “tốt nhất cho mọi tải”**. Ưu tiên thư viện khớp execution model (sync/reactive), biết quản lý connection pool, TLS/auth, multipart encoding, timeout, cancellation và observability. Với file cực lớn/resume, cân nhắc protocol chuyên dụng thay vì ép một multipart POST.

## 33. Checklist trước production

- [ ] Có hợp đồng chính xác: method, path, field names, optional/required, max files, sizes và outcomes.
- [ ] Request top-level `Content-Type` là `multipart/form-data` với boundary được encoder quản lý.
- [ ] Không hardcode boundary mâu thuẫn với body.
- [ ] Mỗi file có `Content-Disposition` với `name` và `filename` theo contract.
- [ ] Nhiều files cùng field được truyền bằng **nhiều top-level parts cùng name**.
- [ ] Repeated text fields dùng `add`/builder, không vô tình overwrite.
- [ ] Metadata JSON part có `application/json` và converter đúng.
- [ ] Text field charset/Unicode filename đã được test với partner.
- [ ] Không tự dùng `filename*` cho RFC 7578 form-data.
- [ ] Không đưa arbitrary user text vào MIME header bằng string concatenation.
- [ ] File path/tenant ownership được xác thực; không cho arbitrary filesystem reads.
- [ ] File content type, extension, signature, malware scan policy rõ.
- [ ] Có trần file count, part count, per-file bytes, total bytes, field size và headers.
- [ ] File lớn dùng file-backed/streaming source, tránh `readAllBytes` và `collectList`.
- [ ] Resource filename rõ nếu dùng `ByteArrayResource` hoặc custom resources.
- [ ] `InputStreamResource`/`Flux` one-shot không bị retry sai.
- [ ] Source file được snapshot/immutable khi cần retry.
- [ ] HTTP client có pool, connect/TLS/write/read/overall deadlines phù hợp.
- [ ] Có bulkhead cho số concurrent uploads và quota per tenant.
- [ ] Có retry budget, backoff+jitter, RateLimiter theo HTTP attempts.
- [ ] Upload có side effect chỉ retry khi API hỗ trợ idempotency/reconciliation.
- [ ] `Idempotency-Key` ổn định qua attempts, server fingerprint contract rõ.
- [ ] 413/415/422 được xử lý như errors hợp đồng, không retry y hệt.
- [ ] 429/503 tôn trọng quota, Retry-After và remaining deadline.
- [ ] 201/202/204/partial per-file result được hiểu đúng.
- [ ] Temp staging có disk quota, retention/cleanup và owner.
- [ ] Cancellation giải phóng file channels, DataBuffers và pool connections.
- [ ] Không follow redirects sang origin ngoài allowlist; credential scoped đúng.
- [ ] TLS/mTLS, OAuth, destination IP/SSRF policy được áp cho upload.
- [ ] Không log body multipart, file bytes, token, filename/user data không cần thiết.
- [ ] Metrics phân biệt logical operation, HTTP attempts, bytes written và remote commit.
- [ ] HTTP server stub test verify real part parser, correct bytes/headers/repetitions.
- [ ] Có test server slow, network reset, body cut, redirect, 100-continue và retry.
- [ ] Có test trên đường proxy/gateway, không chỉ direct localhost.
- [ ] Có stress/load test file lớn và nhiều uploads concurrent.
- [ ] Có runbook cho trạng thái UNKNOWN và remote partial commit.

## 34. Câu hỏi và bài tập tự kiểm tra

1. Khi nào nên chọn `multipart/form-data` thay vì JSON hoặc raw file upload?
2. Boundary có vai trò gì và vì sao header phải khớp delimiter bytes?
3. CRLF trong MIME multipart ảnh hưởng parser như thế nào?
4. `Content-Type` cấp request khác gì `Content-Type` của một file part?
5. Vì sao `name` và `filename` là hai tham số khác nhau?
6. RFC 7578 yêu cầu gửi nhiều files cùng một form field ra sao?
7. Vì sao nested `multipart/mixed` không nên là định dạng mặc định khi upload nhiều files?
8. `MultiValueMap.add` khác `set` như thế nào?
9. Metadata POJO cần cấu hình gì để thành JSON part thay vì text/plain?
10. Vì sao `ByteArrayResource` có thể cần override `getFilename()`?
11. `InputStreamResource` có hạn chế gì khi retry?
12. `FileSystemResource` giúp tránh OOM nhưng còn rủi ro gì với source path và file mutation?
13. WebClient `MultipartBodyBuilder.asyncPart` nhận những dữ liệu nào?
14. `PartEvent` khác `MultiValueMap` ở hình thức streaming multipart ra sao?
15. Vì sao không nên `flatMap` trộn DataBuffer events của hai file parts?
16. Khi relay inbound multipart, ai chịu trách nhiệm release một event bị discard?
17. JDK 17 có sẵn high-level multipart builder không? `BodyPublishers.concat` giúp gì?
18. Khi `BodyPublishers.concat` có thể được subscribe lại, điều kiện nào để bytes giống attempt đầu?
19. Apache MultipartEntityBuilder file-based khác InputStreamBody về khả năng repeat?
20. Vì sao body replayable không đủ để retry một upload POST có side effect?
21. `Idempotency-Key` nên được tạo ở scope HTTP attempt hay logical operation?
22. Client bị reset sau khi server đã commit upload: phải xử lý trạng thái thế nào?
23. 411, 413, 415, 422 có nên retry y hệt request không?
24. Vì sao Content-Length của multipart không bằng tổng file sizes?
25. HTTP/2 upload có sử dụng HTTP/1.1 chunked transfer coding không?
26. `Expect: 100-continue` có thay yêu cầu validation/idempotency không?
27. Vì sao upload large file qua reverse proxy có thể bị lỗi dù local test qua direct hoạt động?
28. Một endpoint có 5 files trong cùng multipart request, xử lý partial success nên có contract gì?
29. Vì sao file upload có thể gây SSRF hoặc local file exfiltration?
30. Làm sao đo upload progress khác với remote file commit progress?
31. Thiết kế integration test chứng minh có đúng hai `documents` parts và hai `tags` parts.
32. Với PDF binary, tại sao dùng `getBody().readUtf8().contains(...)` không đủ để test integrity?
33. Thiết kế test retry với file snapshot và idempotency key ổn định.
34. Với 100 concurrent uploads × 2 files × 20 MiB, lượng file bytes nếu đọc tất cả vào heap là bao nhiêu?
35. Hãy viết một RestClient hoặc WebClient adapter cho API case upload với file count/size limits, JSON metadata, typed response và safe cancellation.

## 35. Tài liệu chính thức và tiêu chuẩn

- **RFC 7578 — Returning Values from Forms: multipart/form-data:** boundary, Content-Disposition, filename, repeated fields, nhiều file cùng name và encoding. https://www.rfc-editor.org/rfc/rfc7578
- **RFC 2046 — MIME Part Two: Media Types:** multipart framing, boundary and CRLF rules. https://www.rfc-editor.org/rfc/rfc2046
- **RFC 9110 — HTTP Semantics:** POST/PUT, status codes, representation metadata, 100-continue. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9112 — HTTP/1.1:** message framing/Transfer-Encoding. https://www.rfc-editor.org/rfc/rfc9112
- **RFC 9113 — HTTP/2:** DATA frames, stream lifecycles và flow control. https://www.rfc-editor.org/rfc/rfc9113
- **Spring Framework 6.x — Rest Clients, Multipart:** `MultiValueMap<String,Object>`, Resource, HttpEntity và converters. https://docs.spring.io/spring-framework/reference/6.2/integration/rest-clients.html
- **Spring Framework 6.x — WebClient Request Body:** `MultipartBodyBuilder`, `BodyInserters.fromMultipartData`, `PartEvent`. https://docs.spring.io/spring-framework/reference/6.2/web/webflux-webclient/client-body.html
- **Spring Framework 6.2 — MultipartBodyBuilder Javadoc:** `part`, `asyncPart`, filename/contentType. https://docs.spring.io/spring-framework/docs/6.2.4/javadoc-api/org/springframework/http/client/MultipartBodyBuilder.html
- **Spring Framework 6.2 — FilePartEvent Javadoc:** tạo multipart event từ Resource/Path/Flux<DataBuffer>. https://docs.spring.io/spring-framework/docs/6.2.8/javadoc-api/org/springframework/http/codec/multipart/FilePartEvent.html
- **Spring Framework 6.2 — DataBufferUtils Javadoc:** `read(Path,...)`, ownership và resource cleanup. https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html
- **Spring Framework 6.2 — InputStreamResource Javadoc:** one-shot behavior và repeatable resource caveats. https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/core/io/InputStreamResource.html
- **Java SE 17 — HttpRequest.BodyPublishers:** `concat`, `ofFile`, `ofInputStream`, known length. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html
- **Apache HttpClient 5.6 — MultipartEntityBuilder:** `addTextBody`, `addBinaryBody` và entity API. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/entity/mime/MultipartEntityBuilder.html
- **OkHttp — Recipes, PostMultipart:** `MultipartBody.Builder` và `addFormDataPart`. https://square.github.io/okhttp/recipes/
- **OWASP — File Upload Cheat Sheet:** file size/type/extension, storage, malware, filename và parser security. https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- **OWASP — SSRF Prevention Cheat Sheet:** destination allowlist và network egress khi outbound URL có thể bị điều khiển. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

**Ghi nhớ:** `multipart/form-data` là **một HTTP body chứa nhiều parts** với boundary do encoder quản lý, chứ không phải nhiều HTTP requests. File và form fields dùng `Content-Disposition: form-data; name="..."`; nhiều files cùng field phải có **nhiều parts cùng `name`**. Với Spring, dùng `RestClient + MultiValueMap/Resource/HttpEntity` hoặc `WebClient + MultipartBodyBuilder/PartEvent`; với JDK 17 có thể ghép `BodyPublishers.concat` nhưng phải tự bảo đảm MIME framing. Upload lớn cần file-backed streaming, capacity limits, cleanup và network tests; **body replayable không đồng nghĩa POST idempotent**. Nếu request lỗi sau khi server có thể đã nhận bytes, xử lý `UNKNOWN` bằng idempotency/reconciliation thay vì retry mù.



