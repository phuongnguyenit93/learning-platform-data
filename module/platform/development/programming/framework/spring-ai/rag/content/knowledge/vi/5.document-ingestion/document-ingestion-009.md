# Giới hạn kích thước, nguồn truy cập và tài liệu không đọc được

Pipeline nạp tài liệu của ứng dụng Retrieval-Augmented Generation (RAG) phải xử lý dữ liệu đến từ nhiều nguồn: người dùng tải lên, kho lưu trữ nội bộ, hệ thống quản lý tài liệu hoặc dịch vụ bên ngoài. Không phải file nào cũng an toàn, hợp lệ hoặc có thể trích xuất thành văn bản. Một file rất lớn có thể làm cạn bộ nhớ; một URL do người dùng cung cấp có thể dẫn tới dịch vụ nội bộ; một PDF bị hỏng hoặc mã hóa có thể khiến parser thất bại.

Với ứng dụng Spring AI, `DocumentReader` và các reader cụ thể giúp chuyển nguồn dữ liệu thành `Document` để tiếp tục chunking, embedding và lưu vào vector store. Reader chỉ là một phần của pipeline. Ứng dụng cần kiểm soát kích thước, loại nội dung, quyền truy cập, thời gian xử lý và cách phục hồi lỗi trước khi chấp nhận tài liệu vào chỉ mục. Mục tiêu là bảo đảm mỗi tài liệu được xử lý trong giới hạn tài nguyên, đúng phạm vi truy cập và có trạng thái rõ ràng khi không thể đọc.

## 1. Những giới hạn cần kiểm soát

Không nên chỉ đặt một giới hạn kích thước cho file tải lên rồi xem đó là đủ. Một tài liệu đi qua nhiều tầng, mỗi tầng tiêu thụ loại tài nguyên khác nhau:

| Tầng | Giới hạn cần xem xét | Rủi ro khi không kiểm soát |
|---|---|---|
| HTTP upload | Kích thước request và từng file | Request lớn chiếm băng thông, heap hoặc dung lượng tạm |
| Lưu trữ đầu vào | Dung lượng theo tenant, người dùng và thời gian lưu | Kho lưu trữ đầy hoặc bị lạm dụng |
| Định dạng và giải nén | Loại file, kích thước sau giải nén, số entry | File giả mạo, archive bomb hoặc payload không mong muốn |
| Parser/OCR | Số trang, thời gian, bộ nhớ, số ký tự và số ảnh | Parser chạy quá lâu, tiêu thụ CPU/RAM hoặc tạo đầu ra khổng lồ |
| Chunking | Kích thước chunk, tổng số chunk và overlap | Số lượng vector tăng đột biến |
| Embedding | Batch size, token, giới hạn provider và số request đồng thời | Timeout, throttling và chi phí tăng |
| Vector store | Kích thước batch, metadata và dung lượng index | Ghi thất bại, tăng độ trễ hoặc cạn lưu trữ |

Các giới hạn nên được cấu hình theo loại tài liệu và mục đích sử dụng. Ví dụ, một PDF báo cáo 300 trang có thể hợp lệ trong quy trình xử lý nền, trong khi endpoint đồng bộ cần phản hồi nhanh có thể chỉ chấp nhận file nhỏ hơn. Hãy phân biệt giới hạn kỹ thuật, hạn mức sản phẩm và giới hạn của nhà cung cấp model.

## 2. Giới hạn upload trong Spring Boot

Với ứng dụng nhận multipart upload, Spring Boot cho phép đặt giới hạn request và file trong cấu hình:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 20MB
      max-request-size: 25MB
      file-size-threshold: 1MB
```

`max-file-size` giới hạn kích thước một file; `max-request-size` giới hạn tổng request multipart. `file-size-threshold` xác định ngưỡng để dữ liệu multipart được ghi ra vùng lưu trữ tạm thay vì giữ toàn bộ trong bộ nhớ. Các giá trị trên chỉ là ví dụ khởi đầu, cần điều chỉnh theo tài nguyên triển khai và yêu cầu nghiệp vụ.

Giới hạn tại Spring Boot cần đồng bộ với reverse proxy, API gateway, load balancer và servlet container. Nếu proxy giới hạn thấp hơn, request có thể bị từ chối trước khi tới ứng dụng. Nếu proxy cho phép request lớn hơn nhiều so với ứng dụng, hệ thống vẫn phải xử lý lỗi từ tầng ứng dụng một cách rõ ràng.

Không nên đọc toàn bộ file lớn vào một `byte[]` chỉ để kiểm tra hoặc chuyển tiếp. Hãy xử lý theo stream, ghi vào vùng staging có quota, tính checksum trong lúc đọc và xóa file tạm khi kết thúc hoặc thất bại. Tên file do client gửi lên chỉ nên dùng làm thông tin hiển thị đã làm sạch; không ghép trực tiếp tên đó vào đường dẫn lưu trữ.

## 3. Xác minh loại file và nội dung đầu vào

Tên mở rộng và HTTP `Content-Type` do client gửi không đủ để xác định định dạng thực. Một file có tên `report.pdf` vẫn có thể chứa nội dung khác. Cần kết hợp:

- Allowlist các định dạng nghiệp vụ chấp nhận, ví dụ PDF, DOCX, TXT hoặc HTML.
- Kiểm tra kích thước thực tế khi đọc stream, kể cả khi client khai báo `Content-Length`.
- Kiểm tra chữ ký file (magic bytes) hoặc dùng thư viện nhận diện định dạng như Apache Tika.
- Từ chối file rỗng, file không hợp lệ và định dạng không được hỗ trợ.
- Quét malware theo chính sách của môi trường trước khi parser xử lý.
- Với archive hoặc định dạng có thể giải nén, giới hạn tổng dung lượng sau giải nén, số entry và độ sâu lồng nhau.

Không nên chỉ dựa vào đuôi file để chọn `DocumentReader`. Sau khi xác định định dạng, chọn reader tương ứng và kiểm tra kết quả trích xuất. Ví dụ, PDF có thể dùng PDF reader, DOCX dùng reader hỗ trợ Office, còn văn bản thuần có thể được đọc bằng reader đơn giản. Với file scan hoặc ảnh, cần OCR thay vì kỳ vọng parser text thông thường sẽ đọc được.

Một bước kiểm tra đầu vào ở mức ứng dụng có thể được tổ chức như sau:

```java
public record AcceptedUpload(
    String originalName,
    String detectedMediaType,
    long size,
    String sha256
) {}

public AcceptedUpload validateUpload(MultipartFile file) throws IOException {
    if (file == null || file.isEmpty()) {
        throw new IllegalArgumentException("File is empty");
    }

    long maxBytes = 20L * 1024 * 1024;
    if (file.getSize() > maxBytes) {
        throw new IllegalArgumentException("File exceeds the upload limit");
    }

    String detectedType;
    try (InputStream input = file.getInputStream()) {
        detectedType = tika.detect(input);
    }

    Set<String> allowedTypes = Set.of(
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain"
    );

    if (!allowedTypes.contains(detectedType)) {
        throw new IllegalArgumentException("Unsupported document type");
    }

    return new AcceptedUpload(
        sanitizeDisplayName(file.getOriginalFilename()),
        detectedType,
        file.getSize(),
        calculateSha256(file.getInputStream())
    );
}
```

Đây là ví dụ minh họa ranh giới kiểm tra, giả định ứng dụng đã cấu hình `tika`, `sanitizeDisplayName` và `calculateSha256`. Trong mã thực tế, nên tính checksum ngay trong lần stream đầu tiên hoặc lưu staging file rồi xử lý lại từ file đó; tránh mở nhiều stream không cần thiết. `MultipartFile.getSize()` cũng không thay thế kiểm tra số byte thực đọc. Nếu cần bảo đảm giới hạn trong lúc stream, bộ sao chép phải dừng ngay khi vượt `maxBytes`.

## 4. Kiểm soát nguồn truy cập

Nguồn dữ liệu không chỉ là file upload. Ứng dụng RAG có thể lấy tài liệu từ object storage, hệ thống quản lý nội dung, API nội bộ, website hoặc connector. Mỗi nguồn có mô hình xác thực và ranh giới tin cậy riêng.

### 4.1. Nguồn nội bộ và kho lưu trữ

Với nguồn nội bộ, ưu tiên dùng định danh tài liệu hoặc object key do hệ thống quản lý thay vì nhận đường dẫn filesystem tùy ý. Service nạp dữ liệu cần xác minh:

- Người yêu cầu có quyền đọc tài liệu nguồn.
- Tài liệu thuộc tenant hoặc phạm vi dữ liệu nào.
- Phiên bản nguồn và trạng thái hiệu lực của tài liệu.
- Credential dùng để truy cập nguồn được lấy từ secret store hoặc identity context đáng tin cậy.
- URI hoặc object key được ánh xạ tới vùng lưu trữ đã được cho phép.

Không cho phép client truyền một đường dẫn filesystem tùy ý rồi dùng `FileSystemResource` để đọc. Cách đó có thể dẫn tới path traversal hoặc đọc file cấu hình, secret và dữ liệu của hệ điều hành. Hãy ánh xạ ID tài liệu sang object key sau khi kiểm tra quyền và bảo đảm thao tác nằm trong namespace được cấp phép.

### 4.2. URL bên ngoài và nguy cơ SSRF

Nếu ứng dụng cho phép người dùng gửi URL để nạp tài liệu, endpoint đó trở thành điểm có thể bị khai thác Server-Side Request Forgery (SSRF). Kẻ tấn công có thể thử yêu cầu ứng dụng truy cập loopback, địa chỉ private, metadata endpoint của cloud, cổng quản trị hoặc dịch vụ chỉ có thể truy cập từ mạng nội bộ.

Các biện pháp cần kết hợp:

- Chỉ cho phép scheme cần thiết, thường là `https`; từ chối `file:`, `ftp:`, `jar:` và scheme không dự kiến.
- Dùng allowlist hostname hoặc danh sách domain đã được quản trị khi nghiệp vụ cho phép.
- Resolve DNS và chặn địa chỉ loopback, private, link-local, multicast, unspecified và các dải địa chỉ nhạy cảm; kiểm tra lại sau redirect và khi kết nối thực tế.
- Tắt redirect tự động hoặc giới hạn redirect; xác minh lại hostname và địa chỉ đích ở từng bước.
- Giới hạn connect timeout, response timeout, số byte tải về và số lần redirect.
- Dùng egress proxy hoặc network policy để chặn truy cập tới mạng nội bộ và metadata service.
- Không chuyển tiếp cookie, bearer token hoặc credential của người dùng tới domain khác.

Chỉ kiểm tra chuỗi URL hoặc hostname trước khi gọi HTTP client là chưa đủ, vì DNS có thể thay đổi giữa lúc kiểm tra và lúc kết nối (DNS rebinding). Chính sách mạng ở tầng egress là lớp bảo vệ quan trọng. Không dùng `new URL(userInput).openStream()` hoặc một HTTP client có redirect mặc định để tải mọi URL tùy ý.

### 4.3. Credential và phạm vi tenant

Khi kết nối nguồn cần xác thực, dùng credential riêng cho service hoặc token được cấp đúng audience và scope. Không lưu access token trong metadata của `Document`, nội dung chunk hoặc log. Nếu nguồn có dữ liệu nhiều tenant, phải xác định tenant từ identity đã xác thực và áp dụng filter ở tầng truy xuất; không lấy tenant ID do client tự gửi làm bằng chứng quyền truy cập.

## 5. Giới hạn khi đọc và xử lý tài liệu

Sau khi nhận file hợp lệ, parser vẫn có thể tiêu thụ tài nguyên vượt dự kiến. Cần đặt giới hạn riêng cho từng bước:

| Bước | Ví dụ giới hạn |
|---|---|
| PDF parser | Số trang tối đa, thời gian parse, bộ nhớ và số ảnh cần xử lý |
| Office/archive | Số entry, kích thước giải nén, độ sâu archive và tổng thời gian |
| OCR | Số trang OCR đồng thời, độ phân giải render, timeout và tổng số pixel |
| Text extraction | Số ký tự đầu ra, số block và tỷ lệ nội dung rỗng |
| Chunking | Số chunk tối đa trên tài liệu, token tối đa mỗi chunk và overlap |
| Embedding | Batch size, token mỗi batch, concurrency và retry budget |
| Vector store | Kích thước batch, thời gian ghi và số lần retry |

Các con số cụ thể phụ thuộc tài nguyên và dịch vụ. Một giới hạn trang cố định có thể phù hợp với hợp đồng PDF, nhưng không thay thế giới hạn thời gian và bộ nhớ vì có trang chứa ảnh độ phân giải rất cao. Với parser không có khả năng đặt timeout nội bộ, chạy xử lý trong worker hoặc process/container có giới hạn CPU, memory và thời gian.

Nên giới hạn số tác vụ parse đồng thời. Nếu nhiều người tải lên cùng lúc, mỗi file riêng lẻ có thể nằm trong giới hạn nhưng tổng số tác vụ vẫn làm cạn CPU, heap hoặc dung lượng tạm. Dùng bounded queue, semaphore hoặc worker pool có giới hạn; từ chối hoặc trì hoãn tác vụ khi hàng đợi đầy.

## 6. Phân loại tài liệu không đọc được

“Không đọc được” có nhiều nguyên nhân và mỗi loại cần cách xử lý khác nhau. Không nên gom tất cả thành một lỗi chung hoặc âm thầm bỏ qua trang lỗi.

| Nhóm lỗi | Dấu hiệu | Cách xử lý |
|---|---|---|
| File hỏng | Parser báo lỗi cấu trúc, EOF bất thường hoặc không mở được | Đánh dấu thất bại; cho phép tải lại hoặc yêu cầu bản mới |
| Định dạng không hỗ trợ | MIME/định dạng không nằm trong allowlist | Từ chối sớm và trả lý do rõ ràng |
| File mã hóa/mật khẩu | Parser yêu cầu password hoặc không giải mã được | Yêu cầu người dùng cung cấp qua kênh an toàn hoặc từ chối theo chính sách |
| PDF scan | Không có text layer hoặc kết quả text gần như rỗng | Chuyển sang OCR nếu được hỗ trợ |
| OCR chất lượng thấp | Nhiều ký tự lỗi, confidence thấp hoặc thiếu dấu | Đánh dấu cần kiểm tra, thử tiền xử lý hoặc yêu cầu bản tốt hơn |
| Tài liệu quá lớn | Vượt giới hạn byte, trang, ký tự hoặc thời gian | Từ chối hoặc chuyển sang quy trình batch có quota cao hơn |
| Nguồn không truy cập được | 401/403, 404, timeout, DNS hoặc lỗi mạng | Kiểm tra quyền, trạng thái nguồn; retry có điều kiện |
| Trích xuất một phần | Một số trang đọc được, một số trang lỗi | Ghi nhận trang thành công/thất bại và áp dụng chính sách partial ingestion |
| Nội dung rỗng hoặc không hữu ích | Chỉ có header/footer, ký tự rác hoặc text quá ít | Không lập chỉ mục; đưa vào hàng đợi kiểm tra |

Tài liệu mã hóa không đồng nghĩa với tài liệu bị hỏng. Nếu nghiệp vụ cho phép xử lý file có mật khẩu, cần có quy trình nhận password an toàn, không ghi password vào log và xóa khỏi bộ nhớ sau khi sử dụng. Không thử dò hoặc phá mật khẩu tài liệu.

## 7. Trạng thái xử lý và phục hồi lỗi

Nên quản lý trạng thái theo tài liệu và, khi cần, theo từng trang hoặc từng giai đoạn. Một state machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Không hợp lệ hoặc vượt quota
    VALIDATING --> STAGED: Đầu vào được chấp nhận
    STAGED --> EXTRACTING
    EXTRACTING --> EXTRACTED: Đọc đủ nội dung
    EXTRACTING --> PARTIAL: Một phần trang thất bại
    EXTRACTING --> RETRY_WAIT: Lỗi tạm thời
    EXTRACTING --> UNREADABLE: Lỗi không thể phục hồi
    RETRY_WAIT --> EXTRACTING: Còn retry budget
    EXTRACTED --> CHUNKING
    PARTIAL --> REVIEW: Cần chính sách xử lý một phần
    CHUNKING --> EMBEDDING
    EMBEDDING --> INDEXING
    INDEXING --> INDEXED
    REVIEW --> INDEXED: Được chấp nhận theo chính sách
    REVIEW --> REJECTED: Không đạt yêu cầu
```

Có thể bổ sung trạng thái `CANCELLED`, `QUARANTINED` hoặc `DELETED` tùy vòng đời. Mỗi lần chuyển trạng thái nên ghi thời điểm, mã lỗi, bước lỗi, số lần thử và correlation ID. Tránh ghi nội dung nhạy cảm vào trường lỗi.

### Retry có điều kiện

Retry phù hợp với lỗi tạm thời như timeout mạng, HTTP 429, một số lỗi 5xx hoặc provider embedding tạm thời không khả dụng. Retry không giải quyết file hỏng, định dạng không hỗ trợ, sai quyền hoặc tài liệu bị khóa. Dùng exponential backoff có jitter, giới hạn số lần thử và tổng thời gian; tôn trọng `Retry-After` khi provider trả về.

Khi hết retry budget, chuyển tài liệu sang trạng thái chờ xử lý hoặc dead-letter queue để có thể điều tra. Không retry vô hạn vì có thể tạo vòng lặp tải nguồn, tăng chi phí và làm nghẽn hàng đợi.

### Xử lý một phần

Với PDF nhiều trang, có thể một số trang đọc được và một số trang lỗi. Chính sách cần được xác định theo loại tài liệu:

- Từ chối toàn bộ tài liệu nếu thiếu bất kỳ trang bắt buộc nào.
- Cho phép lập chỉ mục các trang thành công nhưng đánh dấu tài liệu là `PARTIAL`, không tuyên bố đã nạp đầy đủ.
- Yêu cầu người vận hành hoặc chủ tài liệu xác nhận trước khi công bố phiên bản mới.

Không âm thầm bỏ qua trang lỗi rồi đánh dấu tài liệu `INDEXED`. Điều đó tạo ấn tượng sai rằng toàn bộ nguồn đã được đưa vào RAG và có thể làm câu trả lời thiếu bằng chứng quan trọng.

## 8. Không để tài liệu lỗi làm hỏng chỉ mục đang hoạt động

Nên tách vùng staging khỏi chỉ mục đang phục vụ truy vấn. Một quy trình an toàn:

1. Lưu file vào staging với ID và checksum.
2. Kiểm tra quyền, loại file, kích thước và quota.
3. Trích xuất và kiểm tra chất lượng; ghi nhận trang hoặc phần bị lỗi.
4. Chia chunk, gắn metadata và tạo embedding.
5. Ghi các vector vào vùng/version chưa được công bố.
6. Kiểm tra số chunk, metadata bắt buộc và trạng thái ghi.
7. Chỉ chuyển phiên bản sang `ACTIVE` khi đạt chính sách chất lượng.
8. Dọn dữ liệu staging và phiên bản cũ theo chính sách lưu giữ.

Nếu một tài liệu mới không đọc được, phiên bản đang hoạt động trước đó vẫn có thể tiếp tục phục vụ truy vấn nếu chính sách nguồn cho phép. Nếu tài liệu bị thu hồi hoặc không còn quyền sử dụng, phải vô hiệu hóa nguồn cũ theo yêu cầu quản trị, không giữ lại chỉ vì lần nạp mới thất bại.

Các thao tác nạp nên idempotent. Cùng một `sourceId`, `sourceVersion` và pipeline version không tạo nhiều bản sao chunk khi job được chạy lại. Dùng checksum, ID chunk xác định, upsert hoặc bảng theo dõi trạng thái để nhận biết công việc đã hoàn tất.

## 9. Giới hạn chi phí và chống lạm dụng

Ngoài giới hạn kỹ thuật, cần quota theo người dùng, tenant hoặc nguồn dữ liệu. Có thể giới hạn:

- Tổng byte upload trong ngày/tháng.
- Số tài liệu đang chờ xử lý và số job đồng thời.
- Số trang OCR hoặc tổng số pixel được xử lý.
- Tổng token embedding và số lần gọi provider.
- Số chunk tối đa được lập chỉ mục cho một tài liệu.
- Dung lượng lưu trữ và thời gian giữ file gốc.

Ước lượng chi phí trước khi chạy pipeline nặng, đặc biệt với OCR và embedding. Nếu vượt quota, trả trạng thái dễ hiểu và cho phép người dùng chọn xử lý batch, giảm phạm vi hoặc liên hệ quản trị viên theo quy trình sản phẩm. Không để người dùng lặp upload cùng một file tạo ra nhiều lượt embedding không cần thiết; checksum có thể hỗ trợ phát hiện file trùng, nhưng phải tính cả tenant và quyền để tránh làm lộ sự tồn tại của tài liệu người khác.

## 10. Quan sát và thông tin lỗi

Mỗi tài liệu nên có `ingestionId` hoặc correlation ID để nối log qua các bước. Các metric có thể theo dõi gồm:

| Nhóm | Metric |
|---|---|
| Đầu vào | Số upload, byte nhận, loại file, số file bị từ chối và lý do |
| Nguồn | Tỷ lệ HTTP 401/403/404/429/5xx, timeout, redirect và lỗi DNS |
| Parser | Thời gian đọc, số trang, số ký tự, số trang lỗi, tỷ lệ text rỗng |
| OCR | Số trang OCR, confidence, thời gian và tỷ lệ phải kiểm tra |
| Tài nguyên | CPU, heap, dung lượng staging, queue depth và số job đồng thời |
| Indexing | Số chunk, token embedding, vector ghi thành công/thất bại và thời gian cập nhật |
| Chất lượng | Tỷ lệ tài liệu `PARTIAL`/`UNREADABLE`, metadata thiếu và tài liệu bị loại |

Log nên ghi mã lỗi, bước lỗi, loại nguồn, kích thước, thời gian và ID nội bộ. Không ghi API key, password PDF, signed URL đầy đủ, nội dung tài liệu hoặc token truy cập. Khi cần chẩn đoán, dùng bản mẫu đã được phê duyệt hoặc môi trường kiểm thử với dữ liệu đã loại thông tin nhạy cảm.

## 11. Ví dụ tổ chức service nạp tài liệu

Có thể chia pipeline thành các service Spring riêng để mỗi trách nhiệm có thể kiểm thử và giới hạn độc lập:

```java
public interface SourceAccessPolicy {
    AuthorizedSource authorize(IngestionRequest request, UserContext user);
}

public interface DocumentValidator {
    ValidatedDocument validate(StagedFile file);
}

public interface DocumentExtractor {
    ExtractionResult extract(ValidatedDocument document);
}

public interface ExtractionQualityChecker {
    QualityReport inspect(ExtractionResult result);
}

public interface IngestionCoordinator {
    IngestionStatus ingest(IngestionRequest request, UserContext user);
}
```

Các interface này là thiết kế minh họa của ứng dụng, không phải API có sẵn của Spring AI. `DocumentExtractor` có thể ủy quyền cho `PagePdfDocumentReader`, reader Office hoặc OCR adapter. `SourceAccessPolicy` kiểm tra nguồn và quyền trước khi tải; `DocumentValidator` áp dụng quota và allowlist; `ExtractionQualityChecker` quyết định tài liệu có đủ chất lượng để chuyển sang chunking hay không.

Không nên để controller tự tải URL, parse PDF, gọi embedding và ghi vector trong cùng một request đồng bộ. Controller nên xác thực yêu cầu, tạo ingestion job và trả ID/trạng thái; worker xử lý theo hàng đợi với giới hạn concurrency và timeout. Với tài liệu nhỏ cần phản hồi tức thời, vẫn phải giữ các giới hạn và cơ chế hủy phù hợp.

## 12. Checklist trước khi đưa pipeline vào vận hành

1. Đặt giới hạn request/file ở gateway và Spring Boot; kiểm tra số byte thực đọc.
2. Đặt quota lưu trữ và xử lý theo người dùng/tenant.
3. Chấp nhận allowlist định dạng, kiểm tra magic bytes và quét malware theo chính sách.
4. Giới hạn kích thước giải nén, số trang, thời gian parser, OCR và số ký tự đầu ra.
5. Chỉ đọc nguồn nội bộ qua ID/object key được phân quyền.
6. Nếu tải URL, áp dụng allowlist, kiểm tra DNS/IP, redirect, timeout, byte limit và egress policy để chống SSRF.
7. Quản lý credential ngoài metadata và log; kiểm tra quyền ở cả bước nạp lẫn bước truy xuất.
8. Phân loại lỗi file hỏng, mã hóa, không hỗ trợ, scan, partial và lỗi mạng.
9. Dùng retry có điều kiện, backoff, giới hạn số lần và dead-letter queue.
10. Không công bố tài liệu `PARTIAL` hoặc `UNREADABLE` như một lần nạp đầy đủ.
11. Dùng staging, trạng thái phiên bản và thao tác idempotent để bảo vệ chỉ mục đang hoạt động.
12. Theo dõi metric, log an toàn, chi phí và tài nguyên theo từng giai đoạn.

Một pipeline nạp tài liệu đáng tin cậy cần biết rõ file đến từ đâu, ai được phép đọc, bao nhiêu tài nguyên được sử dụng và điều gì xảy ra khi parser thất bại. Khi giới hạn được áp dụng xuyên suốt từ upload đến indexing, ứng dụng Spring AI có thể xử lý tài liệu lớn và nguồn đa dạng mà vẫn kiểm soát được bảo mật, chất lượng dữ liệu, khả năng phục hồi và chi phí vận hành.
