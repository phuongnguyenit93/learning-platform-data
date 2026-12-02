# Bảo vệ upload bằng giới hạn kích thước, loại nội dung và cách lưu trữ

## 1. File upload là điểm tiếp nhận dữ liệu không tin cậy

Một API cho phép khách hàng tải lên giấy tờ tùy thân để xác minh hồ sơ. Client gửi `POST /v1/verification-documents` cùng một file có tên `identity.pdf` và khai báo `Content-Type: application/pdf`. Nếu backend lập tức ghi file vào thư mục web công khai theo tên gốc rồi trả URL, một request tưởng như bình thường có thể gây nhiều vấn đề:

- File thực chất không phải PDF, nhưng được đổi đuôi và khai MIME giả.
- Nội dung có mã độc, script, tài liệu khai thác lỗi parser hoặc tệp đa định dạng (*polyglot*).
- File nhỏ lúc truyền nhưng giải nén/giải mã thành dữ liệu rất lớn, làm cạn RAM, CPU hoặc dung lượng.
- Tên file chứa đường dẫn như `../../config.json` hoặc ký tự điều khiển.
- Nhiều request song song làm đầy storage, chiếm băng thông và khiến dịch vụ không xử lý được yêu cầu hợp lệ.
- File được mở cho tải về trước khi quét, hoặc được gắn nhầm vào hồ sơ của tenant khác.
- Client bị timeout sau khi server lưu file và gửi lại, tạo nhiều bản sao không kiểm soát.

Không có một biện pháp đơn lẻ giải quyết tất cả. Upload an toàn đòi hỏi **phòng thủ nhiều lớp** từ gateway, parser, validator, nơi lưu trữ, bộ quét, chính sách truy cập đến cách phục vụ file cho người dùng.

Bài thuộc chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** của module `INTEGRATION_API_FUNDAMENTALS`. Trong cách nhìn API như hợp đồng giao tiếp giữa các hệ thống, các quy tắc về giới hạn byte, định dạng được chấp nhận, thời điểm công bố và lỗi phải rõ ràng như schema JSON hay HTTP method. Bảo mật cần đồng thời phù hợp với **độ tin cậy, hiệu năng và khả năng tương thích** của từng consumer.

**Sau bài học**, người học có thể:

1. Xác định mô hình đe dọa của endpoint upload thay vì tin một trường `file`.
2. Định nghĩa giới hạn kích thước ở nhiều tầng và đếm bytes thực nhận.
3. Xây chính sách **allowlist** loại tệp và kiểm tra nội dung thực, không chỉ extension/MIME.
4. Thiết kế lưu trữ **private staging/quarantine → kiểm tra → công bố**, chống path traversal và truy cập trái quyền.
5. Thiết kế quy trình quét, xử lý bất đồng bộ, URL ký, retry và cleanup.
6. Quy định status/error contract, đo lường lạm dụng và kiểm thử end-to-end.

## 2. Mô hình đe dọa: ai có thể gửi gì và điều gì cần bảo vệ?

Một file upload là dữ liệu từ ranh giới tin cậy bên ngoài, kể cả khi người gửi đã đăng nhập. Tài khoản hợp lệ có thể bị chiếm đoạt; đối tác tích hợp có thể cấu hình sai; file do một người dùng thiện chí gửi có thể đã nhiễm nội dung nguy hiểm.

| Tài sản cần bảo vệ | Mối đe dọa minh họa | Hậu quả |
|---|---|---|
| **CPU, RAM và băng thông** | File quá lớn, tốc độ gửi rất chậm, ZIP bomb, ảnh có kích thước pixel khổng lồ | Từ chối dịch vụ, latency tăng, cạn tài nguyên |
| **Filesystem/object storage** | Path traversal, tên file trùng, ghi đè, object chưa kiểm tra | Mất dữ liệu, lộ file, phát tán nội dung nguy hiểm |
| **Parser và worker** | PDF/ảnh/tệp nén được thiết kế để khai thác lỗi xử lý | Thực thi mã trái phép hoặc treo tiến trình |
| **Browser và người tải về** | HTML/SVG/script được phục vụ cùng origin như ứng dụng | XSS, đánh cắp phiên hoặc tương tác ngoài ý muốn |
| **Dữ liệu tenant/khách hàng** | Chỉ kiểm tra attachment ID, không kiểm tra owner/tenant | Broken Object Level Authorization, lộ hồ sơ |
| **Tính toàn vẹn nghiệp vụ** | Trùng upload sau timeout, file giả mạo loại chứng từ | Liên kết hồ sơ sai, nhập liệu/đối soát sai |
| **Chi phí vận hành** | Tạo hàng nghìn session dở, lưu bản sao không hết hạn | Phát sinh chi phí storage và job queue |
| **Quyền riêng tư** | File chứa PII; log filename, URL ký hoặc bytes thô | Rò dữ liệu và vi phạm chính sách lưu giữ |

### Đừng đồng nhất “upload thành công” với “tệp an toàn”

Cần tách ít nhất ba mốc:

1. **Đã nhận đủ bytes** và có thể kiểm tra tính toàn vẹn dữ liệu truyền.
2. **Đã tạo bản ghi tài nguyên upload** trong hệ thống.
3. **Đã kiểm tra xong và được phép sử dụng/tải xuống** theo chính sách.

Một API có thể trả `201 Created` ở mốc 2 nếu attachment resource thực sự đã được tạo, nhưng trường trạng thái vẫn là `PENDING_SCAN`. Hoặc API trả `202 Accepted` nếu yêu cầu xử lý tài liệu chưa hoàn tất và công bố nơi theo dõi. **Không dùng status HTTP như tuyên bố an toàn của nội dung nếu pipeline chưa hoàn thành.**

## 3. Đường đi của file và các ranh giới cần kiểm soát

Giả sử kiến trúc:

```text
Client
  → CDN/WAF/API Gateway
  → Upload API
  → Vùng lưu tạm (private)
  → Quét/kiểm tra nội dung
  → Storage đã duyệt (private)
  → Download API hoặc URL truy cập có kiểm soát
```

Mỗi tầng có nhiệm vụ khác nhau:

- **Gateway:** xác thực bước đầu, hạn mức kết nối, byte limit tổng, rate limit và timeout. Không dựa hoàn toàn vào `Content-Length` do client khai.
- **Upload API:** phân quyền đúng hồ sơ/tenant, phân tích multipart, kiểm tra metadata, hạn mức theo loại nghiệp vụ và đếm stream.
- **Validator:** kiểm tra dữ liệu thực, loại file, cấu trúc/độ phức tạp, checksum, giới hạn giải mã và chính sách.
- **Quarantine:** chỉ lưu riêng tư, không phục vụ công khai, không bị thực thi hay đọc trái quyền.
- **Scanner/processor:** chạy với quyền tối thiểu và giới hạn CPU/RAM/thời gian; có trạng thái thất bại và retry rõ.
- **Publish/storage:** chỉ công bố sau khi đủ điều kiện, liên kết đúng owner/tenant và kiểm tra quyền ở mỗi lần đọc.
- **Download layer:** xác định đúng MIME, disposition, cache, signed URL, phiên bản và quyền truy cập.

```mermaid
flowchart TD
    A[Client gửi upload] --> B[Gateway: auth, rate/size/time limits]
    B --> C[API: authz đối tượng, parse và validate]
    C --> D[Stream đến private quarantine]
    D --> E[Kiểm tra định dạng, size thực, hash]
    E --> F[Quét malware và xử lý theo policy]
    F --> G{Đủ điều kiện công bố?}
    G -- Không --> H[REJECTED / ERROR; khóa truy cập + cleanup]
    G -- Có --> I[Commit READY và liên kết owner/tenant]
    I --> J[Download có authz và header an toàn]
```

**Quy tắc bảo vệ cốt lõi:** trước khi đạt trạng thái `READY`, file không được xuất hiện tại URL công khai chỉ bằng cách đoán tên hay nhận trước một liên kết storage.

## 4. Giới hạn kích thước phải có nhiều tầng

Không nên chỉ đặt một tham số `maxFileSize` ở controller. Request có thể gồm nhiều part, metadata lớn hoặc payload được truyền dần; nhiều request đồng thời có thể vượt quota tổng dù từng file không vượt ngưỡng.

### 4.1. Những giới hạn cần định nghĩa

| Giới hạn | Ví dụ hợp đồng giả định | Tầng thực thi |
|---|---|---|
| **File chính** | Tối đa **10 MiB** = `10,485,760` byte | Parser và streaming validator |
| **Toàn HTTP body** | Tối đa **12 MiB** bao gồm multipart overhead | Gateway và Upload API |
| **Metadata text/JSON** | Mỗi trường không quá **8 KiB** | Parser + schema validation |
| **Số part** | 1 file chính, 0–2 ảnh phụ, tối đa 6 part toàn request | Multipart parser |
| **Tên file khai báo** | Tối đa 255 ký tự theo chính sách | Filename validation |
| **Số file cho một hồ sơ** | Tối đa 20 attachment đang được giữ | Business/tenant quota |
| **Dung lượng tenant** | Tổng storage theo gói/phê duyệt | Quota service/storage |
| **Request đồng thời** | Số upload active giới hạn theo user/tenant | Gateway/admission control |
| **Thời gian nhận dữ liệu** | Deadline/idle timeout có kiểm soát | Gateway, connection handler |
| **Giải mã/giải nén** | Tổng bytes, số entry, pixel và độ sâu có giới hạn | Worker/parser sandbox |

**Các con số trong bảng là ví dụ đào tạo, không phải giới hạn tiêu chuẩn.** Tổ chức phải chọn theo loại chứng từ, năng lực hệ thống, chi phí và nhu cầu thực tế.

### 4.2. Phân biệt MB và MiB

- `10 MB` theo hệ thập phân là `10,000,000` byte.
- `10 MiB` theo hệ nhị phân là `10 × 1,048,576 = 10,485,760` byte.

Contract và message lỗi phải dùng một cách tính nhất quán. Nếu frontend hiển thị “10 MB” nhưng gateway đặt ngưỡng 10 MiB, client có thể gặp lỗi biên khó giải thích.

### 4.3. Hạn mức không chỉ theo một request

Một tài khoản có thể gửi 1.000 request, mỗi request 9 MiB: tất cả đều dưới ngưỡng file nhưng tổng gần 9 GiB. Vì vậy cần **quota theo user, app, tenant, IP/risk signal và storage lifecycle** ở phạm vi phù hợp.

Rate limit chỉ đếm số request cũng chưa đủ; file rất lớn có chi phí cao hơn request JSON nhỏ. Có thể dùng hạn mức **bytes nhận mỗi khoảng thời gian, số upload đồng thời, số session mở, dung lượng staging và số job quét đang chờ**.

## 5. Không tin Content-Length, phải đếm bytes thực nhận

Client có thể khai:

```http
POST /v1/attachments HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 5000

<file bytes>
```

Nhưng backend không được chỉ đọc `Content-Length` rồi coi file chắc chắn 5000 byte. Tùy phiên bản HTTP, framing và cách proxy xử lý, request có thể được gửi dạng stream; bất kỳ tầng nào cũng phải bảo vệ trước lỗi phân tích hoặc những luồng vượt giới hạn.

Một quy trình đúng về mặt khái niệm:

```text
maxBytes = giới hạn theo tài nguyên và chính sách
receivedBytes = 0

for each chunk từ stream được HTTP stack phân tích hợp lệ:
    receivedBytes += chunk.length
    if receivedBytes > maxBytes:
        ngừng tiếp nhận an toàn
        đánh dấu upload thất bại
        dọn phần staging hoặc đặt TTL cleanup
        trả lỗi/đóng kết nối theo giao thức phù hợp

chỉ khi EOF hợp lệ và validation hoàn tất:
    cho phép chuyển sang bước kiểm tra file
```

Đây là **pseudocode kiến trúc**, không phải thư viện hoặc endpoint sẵn dùng. Hãy sử dụng HTTP server/framework có xử lý framing đúng chuẩn, tránh tự diễn giải `Transfer-Encoding` và `Content-Length` theo những quy tắc không nhất quán giữa proxy và backend.

### 5.1. Giới hạn trước và trong khi stream

Nếu `Content-Length` có mặt và lớn hơn ngưỡng, server có thể từ chối sớm để tiết kiệm tài nguyên. Nếu header vắng mặt hoặc dưới ngưỡng, vẫn **phải đếm byte thực nhận**. Không đọc toàn bộ body vào RAM rồi mới kiểm tra size: lúc đó rủi ro cạn RAM đã xảy ra.

### 5.2. Backpressure và request gửi rất chậm

Một client gửi vài byte mỗi giây có thể giữ connection và slot upload quá lâu. Cần timeouts, idle time, tốc độ tối thiểu khi phù hợp, giới hạn active connections và **backpressure** từ storage/worker. Không phát hành hàng nghìn temporary files cho các kết nối chưa gửi đủ dữ liệu.

### 5.3. Header không phải bằng chứng hoàn tất

`Content-Length`, `filename` và checksum do client công bố đều cần được đối chiếu với bytes thực. Nếu request mất kết nối giữa chừng, không đánh dấu file `READY` hoặc tạo representation mô tả một blob đầy đủ khi bytes chưa hoàn tất.

## 6. Multipart cần kiểm tra tổng thể và từng part

Một endpoint gửi file kèm dữ liệu khai báo thường dùng `multipart/form-data`. Request có boundary và nhiều part; mỗi part có header riêng.

Ví dụ **minh họa**:

```http
POST /v1/verification-documents HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: multipart/form-data; boundary=UploadBoundary42

--UploadBoundary42
Content-Disposition: form-data; name="documentType"

IDENTITY_PROOF
--UploadBoundary42
Content-Disposition: form-data; name="caseId"

case_42
--UploadBoundary42
Content-Disposition: form-data; name="file"; filename="identity.pdf"
Content-Type: application/pdf

<binary PDF bytes>
--UploadBoundary42--
```

Ví dụ đã lược chi tiết CRLF của MIME và ký hiệu `<binary PDF bytes>` không phải file PDF thật. Khi triển khai, dùng thư viện multipart hiểu đúng RFC 7578 và để client tool/browser tự tạo boundary phù hợp.

### 6.1. Các điều kiện cần bảo vệ

- Header request phải công bố `boundary` đúng với body.
- Field bắt buộc như `file`, `caseId` và `documentType` cần có mặt đúng số lần theo hợp đồng.
- Giới hạn **số part, kích thước header, kích thước field text, kích thước file và tổng body**.
- Nếu một field chỉ cho phép một giá trị, **hai part cùng tên với giá trị khác nhau** phải có chính sách rõ; từ chối thay vì để parser chọn đầu/cuối tùy môi trường.
- Không mặc định client gửi part theo thứ tự cố định; nếu parser streaming yêu cầu ràng buộc thứ tự, phải tài liệu hóa/thiết kế lại.
- Không tin `Content-Type` riêng của part như bằng chứng định dạng thực.
- Không dùng `filename` do client khai để ghi file trực tiếp vào filesystem.
- Không cho part chưa khai báo bỏ qua giới hạn hoặc được lưu vào kho mặc định.

### 6.2. Client không tự đặt header multipart thiếu boundary

Với browser `FormData`, thông thường để runtime thiết lập:

```js
const form = new FormData();
form.append("documentType", "IDENTITY_PROOF");
form.append("caseId", "case_42");
form.append("file", selectedFile);

await fetch("/v1/verification-documents", {
  method: "POST",
  body: form
  // Không tự ghi Content-Type: multipart/form-data thiếu boundary.
});
```

Đây là minh họa cách xây request; cần bổ sung authentication/session/CSRF handling theo môi trường thực tế. `Content-Type` request phải khớp encoding thật do runtime tạo.

### 6.3. Multipart không phải upload theo từng phần qua nhiều request

Một **multipart body** là một HTTP request chứa nhiều part. Một **resumable/chunked upload protocol** có thể dùng nhiều request đến một upload session. Đừng coi hai cơ chế tương đương; chúng có các giới hạn, recovery và trạng thái khác nhau.

## 7. Tên file là metadata không tin cậy

Client có thể gửi `filename` bất kỳ, bao gồm:

```text
../../config.json
..\..\appsettings.json
C:\Users\somebody\secret.txt
identity.pdf.exe
report<script>.html
..%2F..%2Fprivate.dat
ảnh-gốc.png
```

Không lấy trực tiếp `filename` làm đường dẫn lưu:

```text
KHÔNG AN TOÀN:
storageRoot + "/" + clientFilename
```

Nếu backend decode, chuẩn hóa đường dẫn hoặc chuyển hệ điều hành không đúng, chuỗi có thể dẫn tới **path traversal**, ghi đè object, xóa nhầm file hoặc truy cập ngoài thư mục dự kiến.

### 7.1. Tạo storage key riêng

Một thiết kế an toàn hơn:

```text
attachmentId = ID được server cấp
storageKey = "quarantine/" + tenantInternalKey + "/" + attachmentId + "/blob"
originalFilename = metadata đã được kiểm tra/giới hạn
```

- File lưu dưới **khóa do server sinh**, không phụ thuộc tên gốc.
- `originalFilename` chỉ được dùng để hiển thị hoặc làm tên gợi ý khi tải, sau khi xử lý an toàn.
- Không cấp quyền ghi tùy ý đến bất kỳ đường dẫn hoặc bucket/key nào client muốn.
- Không cho upload ghi đè source code, template, cấu hình, nội dung tĩnh hoặc dữ liệu người dùng khác.
- Nếu dùng filesystem, tránh symlink traversal, kiểm tra canonical path an toàn, quyền truy cập và hành vi tạo file nguyên tử.
- Nếu dùng object storage, giới hạn prefix/bucket, IAM policy và người được phép ghi/đọc/xóa.

### 7.2. Xử lý Unicode và tên gợi ý an toàn

Tên có dấu tiếng Việt là dữ liệu hợp lệ đối với nhiều use case. Tuy nhiên, phải giới hạn độ dài, ký tự điều khiển, dấu phân tách path và các tên đặc biệt của hệ điều hành. Hãy lưu tên gốc ở dạng metadata sau khi xử lý theo chính sách; không buộc người dùng đổi tên chỉ vì client không dùng ASCII.

Khi tải về, response `Content-Disposition` cần được xây bằng encoder đúng chuẩn, không nối trực tiếp chuỗi chưa kiểm tra vào header. Tên tải xuống không được chứa CRLF khiến response bị chèn header trái phép.

## 8. MIME, extension và magic bytes là ba tín hiệu khác nhau

Giả sử API chỉ cho phép PDF và ảnh JPEG/PNG. Một request có thể khai:

```text
filename="identity.pdf"
Content-Type: application/pdf
```

nhưng body lại là HTML hoặc bytes không hợp lệ. Phần mở rộng và part `Content-Type` **do client cung cấp**, không đủ chứng minh định dạng.

| Tín hiệu | Ví dụ | Giá trị | Giới hạn |
|---|---|---|---|
| **Extension** | `.pdf` | Hữu ích cho UI, mô tả kỳ vọng | Đổi tên dễ dàng, có thể có đuôi kép |
| **Declared MIME** | `application/pdf` | Client nói định dạng dự kiến | Có thể bị giả mạo |
| **File signature / magic bytes** | Header tương ứng của định dạng | Cho phép loại trừ nhiều file giả | Không chứng minh toàn bộ cấu trúc hợp lệ hoặc sạch |
| **Parser có giới hạn** | Parse PDF/PNG theo thư viện được cập nhật | Hiểu cấu trúc và metadata thực | Parser có thể có lỗ hổng; cần sandbox và giới hạn |
| **Malware scan/CDR** | Quét nội dung, tái cấu trúc tệp | Giảm một số rủi ro nội dung nguy hiểm | Không bảo đảm phát hiện mọi mẫu hoặc mọi kỹ thuật mới |
| **Business validation** | Số trang, độ phân giải, thông tin bắt buộc | Xác định có dùng được cho nghiệp vụ không | Không thay thế kiểm tra an toàn kỹ thuật |

### 8.1. Allowlist thay vì blacklist

Nếu nghiệp vụ chỉ cần PDF, JPEG và PNG, hãy **chỉ cho phép ba định dạng đó**. Blacklist `.exe`/`.bat` không đủ vì nội dung có thể bị đánh lừa qua extension lạ, tệp đa định dạng, content sniffing hoặc parser dễ bị tấn công.

Đặc biệt, HTML/SVG có khả năng chứa nội dung chủ động (script, liên kết ngoài, tài nguyên tham chiếu) và cần chính sách khác với ảnh bitmap. Không cho phép mọi `image/*` rồi coi SVG tương đương PNG.

### 8.2. Một signature hợp lệ chưa đủ

Một file có thể bắt đầu bằng bytes giống PDF nhưng mang dữ liệu lỗi ở phần còn lại; ZIP có thể chứa script hoặc entry nguy hiểm; một số file được thiết kế để hợp lệ theo nhiều định dạng (*polyglot*).

Do đó nên kết hợp **signature, parser, giới hạn độ phức tạp, scan và chính sách sử dụng**, chứ không coi “5 bytes đầu đúng” là đã an toàn.

### 8.3. Content-Type của download cần dựa vào loại đã xác minh

Sau khi kiểm tra, metadata được lưu có thể gồm:

```json
{
  "attachmentId": "att_501",
  "declaredContentType": "application/pdf",
  "validatedContentType": "application/pdf",
  "sizeBytes": 829440,
  "status": "READY"
}
```

Đây là schema ví dụ. Nếu declared và validated khác nhau, API cần quyết định từ chối hay xử lý theo một quy tắc chuyển đổi tường minh; **không âm thầm gắn nhãn PDF cho HTML rồi phục vụ dưới origin của ứng dụng**.

## 9. Kiểm tra định dạng chuyên biệt và giới hạn khi giải mã

### 9.1. PDF

PDF có thể chứa cấu trúc phức tạp, JavaScript, action nhúng, file đính kèm hoặc nội dung được khai thác qua lỗi parser. Cần:

- Parse bằng thư viện/worker được cập nhật, giới hạn CPU/RAM/thời gian.
- Cân nhắc khóa script, liên kết ngoài hoặc nội dung chủ động theo use case.
- Giới hạn số trang, kích thước đối tượng, độ sâu và mức giải mã.
- Quét và/hoặc **Content Disarm and Reconstruction (CDR)** khi phù hợp: tái tạo bản PDF được phép từ nội dung đã xử lý.
- Phân biệt **file gốc cách ly** với **file đã xử lý để công bố**; hai bản có thể có hash khác nhau.
- Nếu không đọc được file hoặc file mã hóa mà hệ thống không xử lý được, từ chối theo hợp đồng thay vì tự coi an toàn.

### 9.2. JPEG/PNG và ảnh

Ảnh có thể có kích thước tệp nhỏ nhưng chứa thông tin dimensions rất lớn, khiến decoder phân bổ RAM khổng lồ. Hãy giới hạn **chiều rộng, chiều cao, tổng pixel, số frame và thời gian decode**. Cân nhắc re-encode bằng pipeline an toàn để loại bỏ metadata và nội dung không cần.

Ảnh có thể chứa EXIF vị trí/thiết bị. Nếu nghiệp vụ không cần, cân nhắc loại bỏ metadata khi công bố để giảm rò quyền riêng tư; vẫn phải giữ bản gốc theo chính sách lưu giữ nếu có yêu cầu pháp lý/đối soát.

### 9.3. ZIP và định dạng lưu trữ

Nếu cho phép ZIP, phải tính cả rủi ro **decompression bomb**: file nén vài KB có thể giải nén ra nhiều GB. Giới hạn:

- Tổng byte sau giải nén, từng entry và số lượng entry.
- Độ sâu lồng nhau (archive trong archive).
- Độ sâu path, ký tự đặc biệt, symlink/hardlink và entry dẫn ngoài thư mục.
- Tỷ lệ nén bất thường, thời gian CPU, bộ nhớ và disk sử dụng.
- Phép giải nén phải chạy trong vùng cô lập, không được tạo file ngoài thư mục staging.

**Giới hạn 10 MiB của file ZIP truyền lên không thể thay thế giới hạn bytes sau giải nén.**

### 9.4. CSV, Office, SVG và HTML

- **CSV:** khi xuất/tải rồi mở bằng ứng dụng bảng tính, giá trị do user cung cấp có thể bị diễn giải thành công thức; cần chống *formula injection* theo định dạng đích.
- **Office/PDF có macro/active content:** cần chính sách chấp nhận hoặc loại bỏ, không chỉ nhìn MIME.
- **SVG/HTML:** có thể chứa script hoặc tham chiếu ngoài; nếu không cần, từ chối. Nếu cần, phải xử lý/công bố qua môi trường an toàn, không tự coi nó như ảnh bitmap.
- **Tệp có liên kết ngoài:** các bộ chuyển đổi/previewer có thể tải tài nguyên từ URL nhúng, dẫn tới SSRF. Giới hạn outbound network và dùng sandbox phù hợp.

**Lưu ý:** danh sách này là rủi ro điển hình để thiết kế phòng vệ, không phải hướng dẫn khai thác. Lựa chọn kiểm tra thực tế phải dựa vào loại file mà API cho phép.

## 10. Kiểm tra đầy đủ nhưng không làm hỏng hiệu năng

Một thiết kế xấu là đọc toàn bộ file vào RAM, parse nhiều lần trong request đồng bộ, rồi vừa ghi storage vừa trả URL công khai ngay. Với hàng trăm upload song song, bộ nhớ và thời gian phản hồi sẽ tăng mạnh.

Chiến lược thường phù hợp:

1. **Giới hạn sớm** tại gateway và admission control.
2. **Stream** bytes vào private staging với số lượng kết nối/stream có giới hạn.
3. Tính hash và đếm bytes theo cách không yêu cầu giữ cả file trong RAM.
4. Thực hiện kiểm tra file structure mức cần thiết, có giới hạn tài nguyên.
5. Đưa tác vụ quét/biến đổi nặng sang worker có hàng đợi kiểm soát.
6. Chỉ chuyển sang `READY` khi policy của hệ thống xác nhận đầy đủ.
7. Dọn staging khi thất bại/hết hạn; tính quota cả dữ liệu chờ và dữ liệu bị từ chối.

### Bảng cân nhắc

| Phương án | Lợi ích | Rủi ro cần xử lý |
|---|---|---|
| Đọc toàn bộ vào RAM | Dễ lập trình với file nhỏ | Memory spike, OOM, DoS |
| Streaming vào staging | Giới hạn RAM tốt hơn | Cần cleanup, quota, state machine |
| Quét đồng bộ trong request | Client biết kết quả ngay nếu nhanh | Timeout, worker quá tải, request kéo dài |
| Quét bất đồng bộ | Cách ly xử lý nặng, scale độc lập | Cần trạng thái, retry, TTL, quan sát |
| Upload trực tiếp vào object storage | Giảm băng thông đi qua app server | Presigned URL/metadata phải ràng buộc, validate lại object |

Không có quy tắc mọi upload phải bất đồng bộ. File rất nhỏ trong hệ thống kiểm soát chặt có thể được kiểm tra đồng bộ; nhưng **hợp đồng phải nêu chính xác khi nào file được coi là đã được chấp nhận và sử dụng được**.

## 11. Vùng lưu trữ quarantine: mặc định không ai bên ngoài đọc được

Một mô hình bảo mật dễ kiểm chứng là dùng hai trạng thái lưu trữ khác nhau:

```text
Quarantine (private, chưa tin cậy)
    ├── bytes đầy đủ đã nhận
    ├── metadata kiểm tra
    ├── trạng thái PENDING_SCAN / SCANNING / REJECTED
    └── không có URL download công khai

Published (private, chỉ truy cập qua policy)
    ├── object đã kiểm tra được phép
    ├── trạng thái READY
    ├── owner/tenant và phiên bản cố định
    └── download qua API hoặc URL ký có kiểm soát
```

Quarantine có thể là bucket riêng, prefix riêng với IAM tách biệt hoặc storage khác, tùy threat model. **Tách prefix trong cùng bucket không tự đủ** nếu policy IAM vẫn cho mọi ứng dụng đọc mọi object.

### Quy tắc cần kiểm chứng

- Upload writer chỉ được ghi vào staging do server kiểm soát.
- Scanner được đọc staging và ghi kết quả ở phạm vi cần thiết.
- Download service không có đường trả file chưa `READY`.
- Client không được chọn object key hay bucket bằng tham số tùy ý.
- Quyền đọc/xóa storage được phân biệt theo workload, không dùng một tài khoản quyền admin cho tất cả service.
- Bản ghi metadata có `tenantId`, `ownerResourceId` và `storageKey` do backend xác lập từ ngữ cảnh tin cậy.
- Đường công bố phải kiểm tra đồng bộ metadata–object, tránh trạng thái metadata READY nhưng bytes chưa có hoặc nhầm object khác.

### Không đặt file dưới web root hoặc thư mục thực thi

Nếu upload nằm trong thư mục mà web server tự động phục vụ như static asset, một URL có thể truy cập file **trước khi qua API authorization**. Nếu thư mục được runtime coi là executable/script, rủi ro càng lớn. Hãy tách storage file khỏi code/config và chỉ phục vụ qua một lớp truy cập có kiểm soát.

## 12. Trạng thái xử lý cần tách rõ với HTTP status

Một tài nguyên attachment có thể có state machine:

```mermaid
stateDiagram-v2
    [*] --> UPLOADING
    UPLOADING --> RECEIVED: Nhận đủ bytes, hash hợp lệ
    UPLOADING --> ABORTED: Hết hạn hoặc ngắt
    RECEIVED --> SCANNING: Worker bắt đầu
    SCANNING --> READY: Đạt mọi kiểm tra
    SCANNING --> REJECTED: Phát hiện nguy hiểm/không hợp lệ
    SCANNING --> ERROR: Lỗi xử lý tạm thời
    ERROR --> SCANNING: Retry có kiểm soát
    ERROR --> REJECTED: Quá retry/hết hạn theo policy
    READY --> DELETED: Hết retention/xóa hợp lệ
    REJECTED --> DELETED: Cleanup
    ABORTED --> DELETED: Cleanup
```

Các trạng thái là **enum ứng dụng minh họa**, không phải status HTTP chuẩn.

### 12.1. Trường hợp 201 Created

Nếu attachment resource `att_501` đã được tạo và lưu đầy đủ bytes nhưng đang chờ quét:

```http
HTTP/1.1 201 Created
Location: /v1/attachments/att_501
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "att_501",
  "status": "PENDING_SCAN",
  "fileName": "identity.pdf",
  "sizeBytes": 829440,
  "downloadAvailable": false
}
```

`201` **chỉ xác nhận tạo attachment resource**, không có nghĩa tệp đã an toàn. Hợp đồng phải nói rõ tài nguyên chưa dùng được cho đến `READY`.

### 12.2. Trường hợp 202 Accepted

Nếu API nhận **yêu cầu xử lý file** nhưng chưa hoàn thành công việc mà endpoint cam kết:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op_901"
}
```

`Location` làm URL theo dõi trên `202` là **quy ước ứng dụng được công bố**, không phải ngữ nghĩa bắt buộc của HTTP cho mọi response 202. Client cần `GET` status theo hợp đồng, không giả định báo cáo/tệp đã sẵn sàng.

### 12.3. Không phục vụ tệp khi chưa READY

Nếu `GET /v1/attachments/att_501/content` tới lúc quét chưa xong, server phải có hành vi rõ. Ví dụ có thể trả lỗi `409 Conflict` với mã `FILE_NOT_READY` và đường theo dõi, hoặc phản hồi khác theo API contract. **Không trả chính bytes chưa được quét** chỉ vì file đã tồn tại trên disk.

## 13. Scanner, CDR và xử lý khi công cụ kiểm tra gặp lỗi

Antivirus có thể phát hiện nhiều mẫu độc hại đã biết, nhưng không bảo đảm mọi file an toàn. CDR có thể loại bớt active content bằng cách tái cấu trúc file, nhưng vẫn có giới hạn theo loại tệp và việc tái tạo có thể làm mất một số chi tiết.

### Chính sách nên phân biệt

- **CLEAN/APPROVED:** nội dung đã vượt qua các bước được quy định, đủ điều kiện công bố theo use case.
- **REJECTED:** phát hiện không đạt chính sách, định dạng không cho phép hoặc nội dung nguy hiểm.
- **UNKNOWN/ERROR:** scanner timeout, signature database chưa có, worker crash hoặc file không thể phân tích.
- **PENDING:** chưa đến lượt hoặc đang xử lý.

Không coi `UNKNOWN/ERROR` là `CLEAN` để tăng tỷ lệ upload thành công. Với dữ liệu nhạy cảm, thường nên **fail closed**: chưa đủ bằng chứng thì giữ file ở quarantine, không phát hành.

### Worker phải hoạt động trong sandbox

- Quyền truy cập hệ thống tối thiểu, giới hạn CPU/RAM/disk/time.
- Không có quyền ghi vào code/config, secret hoặc vùng storage của tenant khác.
- Hạn chế outbound network, tránh file có link ngoài gây SSRF trong quá trình preview/OCR.
- Parser/thư viện được cập nhật và giám sát lỗi.
- Không tự chạy executable hoặc macro nhúng trong file.
- Tách log/quyền vận hành của scanner khỏi public API nếu có thể.

Một kết quả quét đã đạt tại T1 không có nghĩa file có thể **bị ghi đè nội dung ở cùng object key** mà vẫn giữ `READY`. Nên dùng object bất biến/versioned hoặc buộc thay đổi bytes chuyển lại trạng thái cần kiểm tra.

## 14. TOCTOU: kiểm tra một file rồi công bố file khác

Một lỗi tinh vi là **Time-of-check to time-of-use (TOCTOU)**:

1. Upload API nhận object tại `uploads/att_501`.
2. Scanner đọc và kiểm tra nội dung A, đánh dấu `READY`.
3. Sau đó một client hoặc service khác ghi đè cùng key bằng nội dung B.
4. Download API phục vụ B dù B chưa từng được quét.

Để tránh, cần ràng buộc **quyết định kiểm tra với đúng phiên bản bytes**:

- Gán object version/generation hoặc khóa bất biến theo policy.
- Lưu checksum/hash (ví dụ SHA-256) trên bytes đã kiểm tra, cùng metadata bản đã công bố.
- Không cấp quyền ghi đè published object cho upload client.
- Quá trình publish có điều kiện hoặc sao chép từ object đã kiểm tra sang key chỉ đọc.
- Download chỉ tham chiếu phiên bản/đối tượng đã được duyệt.
- Nếu có biến đổi ảnh/PDF, phải xác định hash của **file gốc** và **file được phát hành** riêng.

`ETag` của object storage không phải lúc nào cũng là SHA-256 của nội dung; tùy cơ chế multipart, encryption và provider. Không giả định chỉ cần so ETag là đã có bằng chứng hash mật mã phù hợp.

## 15. Upload trực tiếp lên object storage bằng URL ký

Để giảm tải băng thông trên application server, API có thể cấp một URL ký có hạn cho client upload vào private staging:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Upload API
    participant S as Private Object Storage
    participant W as Scan Worker
    C->>A: Xin tạo upload, metadata và kích thước dự kiến
    A->>A: Xác thực/quota, cấp uploadId và key staging
    A-->>C: URL ký có hạn + method/headers/constraints
    C->>S: PUT/POST bytes theo điều kiện được ký
    S-->>C: Kết quả nhận bytes
    C->>A: Yêu cầu hoàn tất uploadId
    A->>S: HEAD/đọc/xác minh object/version/bytes/hash
    A->>W: Quét object private đã được chốt
    W-->>A: Kết quả APPROVED hoặc REJECTED
    A-->>C: Attachment READY hoặc lỗi/trạng thái tương ứng
```

### 15.1. Những ràng buộc cần có

- URL gắn với **storage key do server phát hành**, không phải bucket/key do client tự chọn.
- Thời hạn ngắn phù hợp use case và không vượt quá chính sách.
- Method (`PUT`/`POST`) và headers/điều kiện được ràng buộc theo khả năng provider.
- Giới hạn độ lớn ở provider/policy **nếu cơ chế ký hỗ trợ**, đồng thời **xác minh lại kích thước thực** phía server sau upload.
- Hạn mức tổng, quota tenant và session phải được kiểm tra cả lúc cấp URL lẫn trước khi publish.
- Bucket/prefix staging không public, không cho anonymous list/read.
- Bước hoàn tất không tin `client says uploaded`; server xác minh object, version và nội dung.
- URL ký có thể đóng vai trò **capability**; không log toàn bộ, không gửi cho bên khác, không nhúng vào analytics.
- Sau khi hết hạn hoặc hủy upload, phải xử lý khả năng object còn tồn tại và cleanup.

**Điểm dễ nhầm:** Một presigned PUT URL không tự luôn bảo đảm giới hạn byte cụ thể. Khả năng ràng buộc kích thước phụ thuộc provider/giao thức/chính sách ký; server cần có bước xác minh và không công bố file vượt ngưỡng.

### 15.2. Không cấp URL tải trước khi quét

Upload URL và download URL có mục đích khác nhau. Một URL ghi staging có thể chỉ được phép `PUT`, nhưng không có nghĩa client phải được phép `GET` chính object staging. File chỉ được công bố qua đường đọc phù hợp **sau khi đã đạt chính sách kiểm tra**.

## 16. Resumable upload, chunk và giới hạn từng phần

File lớn có thể cần upload theo nhiều request để retry từng phần. Một giao thức ví dụ:

```text
POST /v1/upload-sessions
PUT  /v1/upload-sessions/{id}/parts/{number}
GET  /v1/upload-sessions/{id}
POST /v1/upload-sessions/{id}/completions
```

Đây là **giao thức ứng dụng minh họa**, không phải chuẩn chung áp đặt cho mọi API. Trong hợp đồng cần quy định:

- Tổng size dự kiến, size từng part và số part tối đa.
- Vị trí/thứ tự/ID part, checksum và xử lý gửi trùng.
- User/tenant nào sở hữu session, thời gian sống và quota staging.
- Cách server báo những part đã được lưu khi response bị mất.
- Điều kiện hoàn tất: mọi part đủ, đúng thứ tự, đúng hash, không vượt tổng hạn mức.
- Scanner quét **file hoàn chỉnh** hoặc phiên bản được dựng lại, không chỉ một part riêng.
- Hai request `complete` đồng thời không được tạo hai published attachment.
- Phần staging không hợp lệ/hết hạn phải được dọn.

### 16.1. Không chỉ giới hạn kích thước từng chunk

Nếu mỗi chunk tối đa 5 MiB nhưng client tạo một triệu chunk, tổng vẫn có thể vượt nhiều TB. Phải kiểm tra **cumulative bytes + part count + quota + TTL** tại nguồn có thẩm quyền, kể cả khi direct upload qua storage provider.

### 16.2. Khi response hoàn tất bị mất

Client gửi `complete`, backend đã kết hợp file và tạo `att_501`, nhưng response bị mất. Client không được mặc định việc hoàn tất thất bại và mở session mới. Cần **idempotency theo uploadId/business intent**, khả năng GET session/result và kết quả được giữ trong thời gian hợp đồng.

## 17. Tính toàn vẹn dữ liệu và checksum khác kiểm tra an toàn

Checksum/digest dùng để xác minh **bytes đã nhận có khớp với bytes được kỳ vọng không**. Ví dụ client tính SHA-256, server tính lại sau upload; nếu khác, request bị lỗi toàn vẹn.

API có thể dùng `Content-Digest` theo RFC 9530 hoặc metadata checksum trong giao thức session, tùy kiểu request và hệ sinh thái. Điều quan trọng là **thuật toán, cách mã hóa giá trị, phạm vi bytes và thời điểm kiểm tra phải rõ**.

| Cơ chế | Giải quyết điều gì? | Không giải quyết |
|---|---|---|
| TLS | Bảo mật/toàn vẹn dữ liệu trên một kết nối | Nội dung file độc hại do chính client gửi |
| SHA-256/content digest | Phát hiện bytes khác nhau trong phạm vi kiểm tra | File có mã độc nhưng hash vẫn khớp |
| File signature/parser | Xác định/kiểm tra loại nội dung có vẻ đúng | Không bảo đảm mọi mẫu độc hại bị loại |
| Malware scan | Giảm rủi ro một số nội dung nguy hiểm | Không chứng minh an toàn tuyệt đối |
| Authorization | Bên gọi có quyền trên đối tượng | Nội dung file có được phép chạy/hiển thị không |
| Quarantine/ACL | Ngăn truy cập file chưa được phép | Không tự đảm bảo file sau quét không bị thay đổi |

Checksum do client tự khai không phải **chữ ký số của người gửi**. Nếu cần nguồn gốc/tính không chối bỏ theo nghiệp vụ, phải dùng cơ chế chữ ký và trust model thích hợp, không chỉ dựa vào hash.

## 18. Phân quyền upload và tải file theo đúng tài nguyên

Một request có access token hợp lệ vẫn có thể nhằm vào hồ sơ ngoài quyền. Ví dụ:

```http
POST /v1/cases/case_42/attachments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: multipart/form-data; boundary=...
```

Server cần xác minh caller **được phép thêm tài liệu vào case_42** và case đó thuộc tenant phù hợp; không tin path ID như bằng chứng quyền.

Khi file đã sẵn sàng:

```http
GET /v1/attachments/att_501/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Download API phải kiểm tra quyền **đối với chính attachment**, quan hệ với hồ sơ và policy hiện hành. Không chỉ kiểm tra `att_501` có tồn tại.

### 18.1. Mọi đường truy cập đều phải chịu policy

- Upload, thay thế nội dung và yêu cầu hủy.
- GET metadata, GET bytes, HEAD, tải từng byte `Range`.
- Thumbnail, preview, OCR text, conversion output.
- Export/batch và operation status.
- URL ký, CDN/cache và storage trực tiếp.
- Tác vụ worker hoặc service nội bộ đọc file.

Một phần dữ liệu được dẫn xuất như thumbnail có thể chứa PII. Đừng chỉ bảo vệ bản gốc rồi để preview public.

### 18.2. Không dùng file ID khó đoán thay authorization

UUID/ULID hoặc ID ngẫu nhiên giúp giảm dò đoán, nhưng nếu URL bị sao chép từ log hoặc lịch sử thì bên khác vẫn có thể biết ID. Cần **BOLA protection** và hạn chế metadata lộ qua message lỗi, cache hay index.

### 18.3. CORS/CSRF không phải cùng vấn đề

CORS kiểm soát khả năng đọc response của JavaScript theo nguồn gốc trình duyệt, **không thay thế phân quyền API**. Nếu ứng dụng dùng cookie tự động gửi để xác thực upload, cần đánh giá **CSRF** phù hợp. Chỉ cho phép origin trong CORS hoặc chỉ dùng multipart không tự loại bỏ CSRF trong mọi trường hợp.

## 19. Lưu trữ an toàn: quyền, mã hóa, phiên bản và xóa

### 19.1. Private-by-default

- Bucket/volume không public theo mặc định.
- Không bật liệt kê object công khai.
- Tách quyền upload writer, scanner và download reader.
- Dùng encryption at rest/KMS phù hợp chính sách; chỉ workload được phép mới có quyền giải mã.
- Giới hạn cross-region replication và nơi lưu PII theo yêu cầu doanh nghiệp.
- Không lưu secret, access key hoặc presigned URL dài hạn trong metadata không bảo vệ.

### 19.2. Bảo vệ chống ghi đè

Một object key đã được `READY` cần bất biến hoặc versioned theo policy. Nếu cho phép thay file, hãy tạo **phiên bản mới đi qua cùng pipeline scan**, rồi thay pointer tới phiên bản mới sau khi duyệt. Không lấy trạng thái `READY` cũ áp cho bytes mới.

### 19.3. Dọn dẹp file mồ côi và phiên hết hạn

Nếu upload bị ngắt sau 7 MiB, server cần quy trình dọn staging khi hết thời hạn, cả với storage trực tiếp. Cần tránh giữ vô hạn:

- Multipart chunks chưa complete.
- Quarantine objects bị từ chối.
- Thumbnail/previews sinh dở.
- Các version cũ không còn thuộc retention.
- URL ký/operation status không còn cần sử dụng.

Cleanup phải tôn trọng yêu cầu lưu giữ chứng cứ, audit và chính sách xóa có hiệu lực. Xóa metadata trước mà bỏ lại blob có thể tạo rò rỉ dữ liệu không được quản lý.

### 19.4. Backup và recovery

Bản sao lưu cũng chứa bytes nhạy cảm hoặc nguy hiểm; cần mã hóa, phân quyền và retention. Khi phục hồi, không tự phát hành các object staging chưa duyệt chỉ vì chúng có mặt trong backup. State machine và metadata phê duyệt phải được khôi phục nhất quán.

## 20. Phục vụ file sau upload: tránh phát tán nội dung không tin cậy

Một file đã vượt qua chính sách scan có thể vẫn cần cách phục vụ an toàn. Với báo cáo/ảnh công khai, chiến lược khác tài liệu nhận dạng cá nhân.

Ví dụ tải PDF private:

```http
GET /v1/attachments/att_501/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="identity.pdf"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff
ETag: "att_501-version_3"

<binary PDF bytes>
```

Chú thích: ví dụ là placeholder, không phải PDF thật. `Content-Type` nên phản ánh định dạng đã xác minh của **bản công bố**, không lấy tùy ý từ MIME của client.

### 20.1. Content-Disposition

`attachment` gợi ý browser tải xuống thay vì hiển thị inline. `filename` chỉ là **tên gợi ý**, phải xử lý ký tự đặc biệt an toàn. Với tên quốc tế hóa, response có thể dùng `filename*` theo RFC 6266/8187, khác ngữ nghĩa `filename*` trong multipart request theo RFC 7578.

### 20.2. Không phục vụ active content cùng origin ứng dụng

HTML/SVG hoặc những tệp có nội dung chủ động có thể bị browser thực thi khi phục vụ dưới origin có cookie/session của hệ thống. Khi thực sự cần hỗ trợ, nên cân nhắc origin riêng không có quyền với ứng dụng, sandbox, CSP và `Content-Disposition`/`nosniff` phù hợp. Đừng mặc định `nosniff` một mình chặn mọi hình thức thực thi nội dung độc hại.

### 20.3. Cache và URL ký

Với tài liệu nhạy cảm, `Cache-Control: private, no-store` có thể phù hợp. Nếu dùng URL ký có hạn qua CDN/storage, phải bảo vệ chữ ký, hạn sử dụng và cache key; không tạo shared-cache có thể phục vụ cùng nội dung cho user khác sau khi policy thay đổi.

## 21. HTTP status và error contract khi từ chối upload

HTTP status giúp client nhận ra **lỗi cú pháp, lỗi chính sách, lỗi giới hạn hay lỗi xử lý**. Chọn status nhất quán và mô tả trong hợp đồng.

| Status | Trường hợp minh họa | Hành vi phù hợp |
|---|---|---|
| `201 Created` | Tài nguyên attachment đã được tạo | Trả `Location` của attachment và trạng thái quét nếu chưa READY |
| `202 Accepted` | Đã tiếp nhận yêu cầu xử lý nhưng chưa hoàn thành | Cung cấp cơ chế theo dõi; không cam kết file đã sạch |
| `400 Bad Request` | Multipart sai boundary, thiếu field bắt buộc theo policy cú pháp | Sửa request; không retry mù |
| `401 Unauthorized` | Thiếu/sai credential | Xử lý authentication; có challenge phù hợp |
| `403 Forbidden` | Không có quyền upload vào case/tenant | Không gửi lại để vượt quyền |
| `404 Not Found` | Resource đích không tồn tại/không được công bố | Tránh tiết lộ resource tenant khác |
| `409 Conflict` | Upload session đã hoàn tất, object chưa READY hoặc state không cho phép | Theo mã lỗi và điều kiện nghiệp vụ |
| `412 Precondition Failed` | `If-Match`/`If-None-Match` không thỏa | Đọc lại version/đối soát |
| `413 Content Too Large` | Body/file vượt ngưỡng cho phép | Giảm file hoặc chọn luồng được hỗ trợ |
| `415 Unsupported Media Type` | Media type bị từ chối | Chọn định dạng được phép |
| `422 Unprocessable Content` | Parse được nhưng nội dung/schema không đạt chính sách | Sửa file/metadata |
| `429 Too Many Requests` | Vượt rate/byte/concurrency quota theo policy | Backoff và tôn trọng `Retry-After` nếu có |
| `503 Service Unavailable` | Scanner/storage tạm thời chưa đáp ứng | Retry có giới hạn hoặc theo dõi trạng thái đã tạo |

`413` có thể được server phát hiện khi đang stream hoặc ngay từ header. Trong trường hợp đó, kết nối có thể bị ngắt trước khi client nhận đầy đủ body lỗi; **không hứa mọi lần từ chối upload đều trả JSON đẹp**.

### Problem Details cho lỗi kích thước

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/upload-too-large",
  "title": "Uploaded content exceeds the limit",
  "status": 413,
  "detail": "The primary file must not exceed 10 MiB.",
  "maxFileBytes": 10485760,
  "maxRequestBytes": 12582912
}
```

`maxFileBytes` và `maxRequestBytes` là **extension members do API tự định nghĩa**, không phải trường bắt buộc của RFC 9457.

### File bị phát hiện malware sau khi đã nhận

Không nên ghi `201` hoặc `202` rồi mong thay đổi HTTP status của response đã gửi khi scanner phát hiện file nguy hiểm sau đó. Khi quét bất đồng bộ, **lưu kết quả trong attachment/operation state**, ví dụ `REJECTED` với lý do được phép công bố. Không lộ chi tiết signature, engine hoặc nội dung nhạy cảm có thể giúp lách hệ thống phòng vệ.

## 22. Retry, timeout và idempotency trong upload

Giả sử Upload API đã lưu file và tạo attachment `att_501` nhưng response `201` bị mất. Client chỉ thấy timeout.

**Timeout không chứng minh upload thất bại.** Nếu client gửi POST mới với định danh mới, có thể tạo thêm attachment, tốn storage và khiến nghiệp vụ liên kết hai file giống nhau.

Một hợp đồng có độ tin cậy cao cần:

1. Client sinh **Idempotency-Key** trước request đầu và giữ nguyên cho cùng ý định upload.
2. Server gắn key với client/tenant/operation và metadata/nội dung theo quy tắc; chống race khi hai request cùng key.
3. Trong thời hạn cam kết, retry cùng key không tạo thêm effect; response có thể trả lại attachment/operation cũ theo contract.
4. Nếu cùng key nhưng payload có ý nghĩa khác, từ chối bằng lỗi thích hợp.
5. Có endpoint tra cứu upload/session hoặc clientRequestId để client lấy lại ID sau response bị mất.
6. Khi vẫn không thể xác định kết quả, client cần đối soát thay vì tự tạo lệnh khác.
7. Có TTL cho key, session và staging; dọn file dở mà không mất kết quả đã được commit.

`Idempotency-Key` trong ví dụ là **cơ chế ứng dụng khi server công bố hỗ trợ**, không phải tính năng mọi POST tự có. Với multipart/direct upload, nội dung có thể lớn; server cần thiết kế fingerprint/checksum và mức so khớp payload rõ ràng, không bắt buộc giữ toàn bộ bytes request trong RAM.

### Tách hash giống nhau khỏi ý định giống nhau

Hai người khác nhau có thể upload hai bản giống hệt về bytes nhưng phục vụ **hai hồ sơ khác nhau**. Chỉ dùng SHA-256 làm khóa dedup toàn hệ thống có thể gây nhầm owner, rò tồn tại nội dung hoặc xóa nhầm quyền. Hash phục vụ toàn vẹn/dedup có kiểm soát; idempotency cần gắn **ý định, đối tượng và phạm vi quyền**.

## 23. OpenAPI: mô tả đúng hợp đồng và bổ sung chính sách security

Một bản **OpenAPI 3.1 rút gọn** cho endpoint upload:

```yaml
openapi: 3.1.0
info:
  title: Document Upload API
  version: 1.0.0
paths:
  /v1/verification-documents:
    post:
      summary: Tiếp nhận tài liệu xác minh vào vùng cách ly
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required: [caseId, documentType, file]
              properties:
                caseId:
                  type: string
                  minLength: 1
                documentType:
                  type: string
                  enum: [IDENTITY_PROOF, ADDRESS_PROOF]
                file:
                  type: string
                  format: binary
            encoding:
              file:
                contentType: application/pdf, image/jpeg, image/png
      responses:
        "201":
          description: Attachment đã được tạo; có thể còn chờ quét
          headers:
            Location:
              description: URI tài nguyên attachment
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [PENDING_SCAN, SCANNING, READY, REJECTED]
        "400":
          description: Multipart hoặc metadata không hợp lệ
        "401":
          description: Thiếu hoặc sai xác thực
        "403":
          description: Không có quyền trên hồ sơ
        "413":
          description: Vượt giới hạn kích thước
        "415":
          description: Loại nội dung không được chấp nhận
        "422":
          description: Nội dung đã parse nhưng vi phạm chính sách
        "429":
          description: Vượt hạn mức upload
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Lưu ý:

- `format: binary` trong OpenAPI mô tả bytes file trong multipart; không thay validation thực tế.
- `encoding.file.contentType` mô tả các media type cho phép; server vẫn phải kiểm tra bytes và chính sách.
- **Giới hạn file 10 MiB, request 12 MiB, số part, quotas, scan và storage** cần được mô tả bổ sung trong tài liệu/API contract và triển khai tại gateway/server/storage.
- Nếu API có `202`/operation, cần mô tả thêm responses và schema status, không giả định mọi upload luôn `201`.
- `requestBody.required` khác `schema.required`: body phải tồn tại và những part được liệt kê cũng phải có mặt.
- OpenAPI mô tả security scheme, nhưng **không thay thế object-level authorization** trên `caseId` hoặc tenant.

## 24. Quan sát lạm dụng và xử lý sự cố

Một API upload cần log/metric đủ để phát hiện:

- Spike số upload hoặc bytes nhận trong một tenant.
- Tỷ lệ `413`, `415`, `422` và `429` tăng bất thường.
- Nhiều request dở hoặc rất chậm, thời gian giữ kết nối kéo dài.
- Quarantine tăng nhanh, cleanup backlog hoặc staging sắp đầy.
- Scanner queue dài, timeout, engine/signature update thất bại.
- Tỷ lệ `REJECTED` bất thường theo loại file hoặc nguồn tích hợp.
- Nhiều signed URL được cấp nhưng không hoàn tất, hoặc được dùng nhiều ngoài dự kiến.
- Cross-tenant denied access, cố truy vấn ID attachment của người khác.
- Khác biệt giữa bytes khai báo, bytes thực nhận, hash và object metadata.
- Lỗi chuyển trạng thái `PENDING_SCAN` → `READY` hoặc orphan object sau crash.

### Logging an toàn

Có thể ghi:

```json
{
  "requestId": "req_901",
  "tenantId": "tenant_9",
  "uploadId": "up_71",
  "attachmentId": "att_501",
  "declaredType": "application/pdf",
  "validatedType": "application/pdf",
  "sizeBytes": 829440,
  "decision": "QUARANTINED",
  "reasonCode": "PENDING_SCAN",
  "durationMs": 128
}
```

Đây là log schema minh họa. Không ghi **raw file bytes, token, private key, signed URL nguyên vẹn, thông tin cá nhân hoặc filename nhạy cảm** nếu không thật sự cần và được bảo vệ. Với tenant ID, khả năng dùng định danh giả danh hóa hoặc phân quyền log cũng cần được cân nhắc theo chính sách.

### Phản ứng khi phát hiện lỗ hổng

Nếu hệ thống phát hiện parser bị khai thác hoặc một batch file đã được công bố không an toàn:

1. Tạm hạn chế loại file/đường upload nguy hiểm theo khả năng.
2. Cô lập các object liên quan và vô hiệu hóa link tải công khai phù hợp.
3. Đối soát theo phiên bản bytes/hash để biết file nào đã qua scanner cũ.
4. Cập nhật parser/scan policy và quét lại những file cần thiết.
5. Điều tra truy cập/audit, xử lý khóa/token hoặc quyền bị lộ nếu có.
6. Thông báo cho bên liên quan theo quy trình sự cố và yêu cầu bảo vệ dữ liệu.

Đừng sửa trạng thái `READY` bằng tay mà bỏ qua bằng chứng kiểm tra; mỗi quyết định phát hành/hủy phát hành nên có dấu vết kiểm toán.

## 25. Ma trận kiểm thử bảo mật end-to-end

Kiểm thử phải đi qua **endpoint công khai và hạ tầng thực tế**, không chỉ gọi trực tiếp controller. Một bộ kiểm thử chỉ “gửi file PDF nhỏ và nhận 201” không đủ.

| Tình huống | Kết quả cần xác minh |
|---|---|
| PDF hợp lệ dưới giới hạn | Được nhận, vào staging, qua scan rồi READY và tải đúng quyền. |
| Body vượt 12 MiB nhưng khai `Content-Length` nhỏ | Không vượt giới hạn thực nhận; không OOM/ghi vô hạn. |
| Không có `Content-Length` | Server vẫn áp giới hạn bytes thực và timeout. |
| Một file 10 MiB + metadata vượt tổng request | Từ chối theo ngưỡng tổng, không chỉ per-file. |
| Nhiều file/part vượt số lượng cho phép | Không bỏ qua giới hạn hoặc ghi part thừa. |
| Part `file` thiếu hoặc bị lặp mơ hồ | Trả lỗi nhất quán, không tùy parser lấy part đầu/cuối. |
| Multipart boundary sai | Không tạo attachment READY; cleanup phần dở. |
| `filename=../../config.json` | Không ghi ngoài staging hoặc ghi đè file. |
| Filename chứa Unicode/CRLF | Không chèn header, không làm hỏng path, tên gợi ý download an toàn. |
| Extension .pdf nhưng bytes HTML | Bị từ chối theo allowlist kiểm tra nội dung. |
| Part `Content-Type: image/png` nhưng bytes khác PNG | Không tin MIME client; không công bố. |
| File có magic bytes đúng nhưng cấu trúc lỗi | Parser/validation xử lý an toàn, không đánh dấu sạch tùy tiện. |
| ZIP bomb/ảnh khai pixel cực lớn | Giới hạn sau giải mã, CPU/RAM/disk; worker không sập hệ thống. |
| File gây scanner timeout | Giữ UNKNOWN/ERROR/quarantine; không fail open. |
| File được duyệt rồi object bị ghi đè | Không phục vụ bytes chưa quét; version/hash được ràng buộc. |
| Upload song song cùng một filename | Không ghi đè object nhau; storage key server cấp. |
| Gửi 1000 request nhỏ cùng lúc | Concurrency/rate/byte quota hoạt động; dịch vụ vẫn xử lý có kiểm soát. |
| Request gửi từng byte rất chậm | Timeout/idle protection, không giữ slot vô hạn. |
| Direct upload URL ký hết hạn | Không cho ghi mới ngoài điều kiện; object dở được cleanup. |
| URL ký trỏ ngoài key đã cấp | Bị từ chối; client không sửa bucket/key tùy ý. |
| Multipart upload session với 1000 chunks | Tổng bytes/part count/quota được giới hạn. |
| Mất response sau khi server commit | Retry cùng key không tạo attachment thứ hai. |
| Hai request complete session cùng lúc | Chỉ một kết quả nghiệp vụ được commit. |
| User tenant A tải attachment tenant B | Bị từ chối, kể cả biết đúng ID hoặc URL metadata. |
| Preview/thumbnail chưa quét | Không có đường công bố từ staging. |
| File HTML/SVG bị gửi như ảnh | Bị từ chối hoặc sandbox theo chính sách; không tạo XSS cùng origin. |
| Tải file riêng qua CDN/shared cache | Không rò dữ liệu giữa user/tenant. |
| Xóa/hết hạn attachment | Blob, preview, backup/retention xử lý theo chính sách. |
| Scanner service mất khả năng xử lý | Upload status phản ánh trạng thái, không tự đổi thành READY. |
| Gateway và backend có limit khác nhau | Hành vi thống nhất; client biết điều kiện từ chối phù hợp. |

### 25.1. Kiểm thử request multipart bằng curl

```bash
curl -i --max-time 60 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Idempotency-Key: demo-upload-intent-001' \
  -F 'caseId=case_42' \
  -F 'documentType=IDENTITY_PROOF' \
  -F 'file=@./identity.pdf;type=application/pdf' \
  'https://api.example.test/v1/verification-documents'
```

`-F` để curl tạo multipart body và boundary. Đừng tự đặt header `Content-Type: multipart/form-data` thiếu boundary. `example.test` là miền giả định; dùng file test không nhạy cảm và credential thử nghiệm hợp lệ. **Câu lệnh trên không có nghĩa đã tự kiểm thử nội dung độc hại**; cần test riêng ở môi trường cô lập với quy trình được phê duyệt.

### 25.2. Kiểm tra trạng thái và quyền tải

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/attachments/att_501'

curl -I --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/attachments/att_501/content'
```

Kiểm tra `status`, `Content-Type`, `Content-Disposition` và cache policy, nhưng **HEAD thành công không thay thế kiểm thử GET bytes và phân quyền**. Trong test cross-tenant, phải dùng user/tenant test thực sự khác nhau và xác minh cả download lẫn preview đều bị chặn.

## 26. Bài tập tình huống: cổng nhận giấy tờ khách hàng

Một công ty xây API xác minh hồ sơ:

```text
POST /v1/cases/{caseId}/attachments
GET  /v1/attachments/{attachmentId}
GET  /v1/attachments/{attachmentId}/content
```

Yêu cầu:

- Chỉ nhận PDF/JPEG/PNG tối đa **10 MiB/file**, request tối đa **12 MiB**.
- Người dùng chỉ được upload/tải tài liệu thuộc `caseId` của mình hoặc được phân công.
- File phải ở private staging cho đến khi kiểm tra xong; scanner đôi khi mất 30 giây.
- Tài liệu PDF có thể chứa nội dung nhúng; hệ thống tạo preview ảnh riêng.
- Một nhóm muốn dùng `filename` làm object key để “dễ kiểm tra”.
- Gateway giới hạn 12 MiB nhưng Upload API chỉ kiểm tra `Content-Length`; staging không có quota.
- Object storage được cấp presigned PUT URL nhưng backend tin client nói “đã upload thành công” mà không xác minh object.
- Khi server tạo attachment nhưng response mất, mobile app gửi lại POST với key mới.
- Một nhân viên muốn bật public-read cho bucket staging để preview nhanh.
- Báo cáo cần xóa tài liệu khi hết retention, nhưng các thumbnail cũ chưa có cơ chế dọn.

**Câu hỏi:**

1. Liệt kê ít nhất **sáu rủi ro** trong thiết kế hiện tại, nhóm theo size, content, storage, access và reliability.
2. Thiết kế **giới hạn nhiều tầng**: per-file, request tổng, số part, concurrent uploads, tenant quota và post-decode.
3. Vì sao `Content-Length` và `Content-Type: application/pdf` không đủ để xác minh file?
4. Đề xuất cách tạo `storageKey`, lưu filename, bảo vệ path và owner/tenant.
5. Thiết kế state machine để không công bố file khi còn `PENDING_SCAN` hoặc `UNKNOWN`.
6. Cần chống TOCTOU thế nào nếu object có thể bị thay bytes sau quét?
7. Trong luồng presigned URL, vì sao cần server HEAD/validate object thay vì tin client?
8. Nếu request đã tạo attachment nhưng response mất, client và server cần làm gì để không trùng?
9. Với preview và download, cần kiểm tra quyền, header và cache ra sao?
10. Liệt kê tối thiểu **tám contract tests** đảm bảo phòng vệ và xử lý lỗi chính xác.

### Gợi ý giải quyết

- **(1)** Rủi ro gồm OOM/request kéo dài, MIME giả, parser exploit/ZIP bomb, path traversal/overwrite, public staging, cross-tenant download, TOCTOU, trùng file sau timeout, storage quota không giới hạn và preview mồ côi.
- **(2)** Limit 10 MiB mỗi file và 12 MiB body, cộng giới hạn part/text/filename, byte budget theo tenant, concurrency/rate, thời gian và CPU/RAM sau giải mã.
- **(3)** `Content-Length` có thể thiếu hoặc sai; `Content-Type` là dữ liệu do client khai. Phải đếm stream, đối chiếu chữ ký/cấu trúc và quét theo loại.
- **(4)** Server cấp attachment ID và key private không suy ra từ filename; tên gốc là metadata đã xử lý; owner/tenant từ ngữ cảnh được xác minh.
- **(5)** `UPLOADING → RECEIVED → SCANNING → READY/REJECTED`, lỗi scanner giữ ở quarantine; chỉ READY được tải.
- **(6)** Object immutable/versioned, hash đúng bytes đã scan, publish có điều kiện, không cho ghi đè bản READY.
- **(7)** Client không phải nguồn có thẩm quyền cho storage. Server phải xác nhận object, byte count, checksum/version, quyền và policy.
- **(8)** Client giữ idempotency key; server chống trùng và có endpoint tra cứu/đối soát khi response bị mất.
- **(9)** Phân quyền theo chính attachment, tenant, case và policy; preview cùng mức bảo vệ; `Content-Disposition`, `Content-Type`, `no-store` phù hợp cho PII.
- **(10)** Test file vượt ngưỡng không Content-Length, MIME giả, multipart field trùng, tên traversal, scanner timeout, object đổi sau scan, public access, cross-tenant, mất response và cleanup.

**Bài tập mở rộng:** Hãy viết bản hợp đồng gồm OpenAPI response `201`/`202`/`413`/`415`/`422`, bảng state machine và ma trận quyền của ba workload `upload-api`, `scanner`, `download-api` trên hai vùng `quarantine` và `published`. Giải thích tại sao chỉ riêng `application/pdf` trong schema không bảo đảm file an toàn.

## 27. Checklist trước khi phát hành endpoint upload

- [ ] Đã lập threat model cho DoS, parser, active content, storage, tenant và privacy.
- [ ] Giới hạn **file size, body size, part count, field size, timeout, concurrency và quota** tại các tầng phù hợp.
- [ ] Backend **đếm bytes thực nhận**, không chỉ tin `Content-Length`.
- [ ] Cho phép loại file theo **allowlist** đúng use case; không chỉ blacklist extension nguy hiểm.
- [ ] Kiểm tra declared MIME, file signature, parser và rủi ro nội dung; không coi magic bytes là bảo đảm sạch.
- [ ] Các định dạng phức tạp có giới hạn **post-decode bytes, pixel, CPU, RAM, depth**.
- [ ] `filename` được xem là metadata không tin cậy; storage key do server sinh, không có path traversal.
- [ ] File lưu vào **private quarantine**, không public hoặc thực thi trước khi đạt READY.
- [ ] Scanner/CDR có sandbox, timeout và chính sách fail closed; ERROR/UNKNOWN không được công bố.
- [ ] Quyết định scan gắn với **object version/hash bất biến**, tránh TOCTOU.
- [ ] Presigned URL ràng buộc method, object, TTL và điều kiện trong khả năng provider; server xác minh lại bytes.
- [ ] Upload session/chunk có tổng quota, TTL, checksum, cleanup và xử lý complete idempotent.
- [ ] Có trạng thái và HTTP contract rõ: `201`/`202` khác READY, lỗi `413`/`415`/`422`/`429` nhất quán.
- [ ] Retry sau timeout không tạo file trùng; idempotency và endpoint tra cứu đã được kiểm thử.
- [ ] Tất cả đường đọc, preview, download, HEAD, export và cache được phân quyền theo tài nguyên/tenant.
- [ ] Download trả MIME đã xác minh, disposition và cache policy phù hợp; không phát active content cùng origin tùy tiện.
- [ ] Log/metric không chứa raw bytes, token, signed URL hoặc PII không cần thiết.
- [ ] Có cleanup/lifecycle cho staging, rejected files, previews, versions, backups theo retention.
- [ ] Kiểm thử end-to-end từ gateway đến storage/scanner và đối chiếu state sau mỗi lỗi.

## 28. Ghi nhớ

**Upload an toàn là một quy trình xác minh và công bố có kiểm soát, không phải một lệnh lưu bytes đơn giản.** Giới hạn kích thước phải thực thi theo bytes thực nhận, số part, thời gian, concurrency, quota và chi phí giải mã. Định dạng phải được đánh giá từ nhiều tín hiệu—MIME do client khai, phần mở rộng, signature, parser và quét nội dung—thay vì tin một tên file có đuôi `.pdf`.

Nơi lưu trữ cần **private-by-default**, key do server sinh và file được giữ trong **quarantine** trước khi đạt `READY`. Scanner có thể lỗi; khi thiếu bằng chứng an toàn, không công bố. File đã được duyệt phải gắn với đúng phiên bản bytes để tránh TOCTOU, còn người tải phải được phân quyền theo tenant/tài nguyên. Với upload trực tiếp, resumable, retry và timeout, API cần idempotency, trạng thái có thể tra cứu và cleanup. Những quy tắc này là một phần của **hợp đồng tích hợp HTTP và chính sách vận hành** vì chúng bảo vệ cả dữ liệu, người dùng và khả năng phục vụ của hệ thống.

**Tài liệu tham khảo:** [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) (threats, validation, storage và scanning); [OWASP API Security Top 10](https://owasp.org/API-Security/) (object authorization, resource consumption); [RFC 7578 — multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578) (cú pháp multipart/filename); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (status, header, representation); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 6266 — HTTP Content-Disposition](https://www.rfc-editor.org/rfc/rfc6266) (download filename); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (tính toàn vẹn); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (lỗi); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả request/response schema).
