# CORS và upload trực tiếp từ trình duyệt lên Alibaba Cloud OSS

## 1. Bài toán: tải tệp lên OSS mà không chuyển byte qua Spring Boot

Trong một nền tảng học tập sử dụng **Alibaba Cloud Object Storage Service (OSS)**, học viên cần nộp bài tập PDF, ảnh hoặc video, trong khi giảng viên tải giáo trình lên thư viện. Một thiết kế truyền thống cho trình duyệt gửi tệp đến API **Spring Boot** trên ECS, rồi ứng dụng Java đọc tệp và tải lại lên OSS:

~~~mermaid
flowchart LR
    B["Trình duyệt"] -->|"Upload toàn bộ file"| API["Spring Boot / ECS"]
    API -->|"Upload file lần thứ hai"| OSS["OSS Bucket"]
~~~

Cách này đưa dữ liệu qua máy chủ ứng dụng hai lần, tiêu tốn bandwidth, bộ nhớ/bộ đệm và connection. Upload một video lớn có thể khiến request chờ lâu, timeout, tăng chi phí hoặc làm ảnh hưởng API phục vụ khóa học.

Với **browser direct upload**, Spring Boot **vẫn kiểm tra danh tính và quyền nộp bài**, nhưng chỉ cấp một khả năng upload có giới hạn thời gian/quyền. Byte của tệp đi **trực tiếp từ trình duyệt đến OSS**:

~~~mermaid
sequenceDiagram
    participant U as Học viên / Browser
    participant API as Spring Boot API
    participant STS as STS / OSS signing service
    participant OSS as OSS Bucket
    U->>API: Xin quyền upload (filename, type, size)
    API->>API: Xác thực và kiểm tra quyền khóa học
    API->>STS: Tạo credential/signature giới hạn
    STS-->>API: Credential / policy / signed URL
    API-->>U: Upload ticket ngắn hạn
    U->>OSS: OPTIONS preflight nếu cần
    OSS-->>U: CORS headers phù hợp
    U->>OSS: PUT / POST / SDK multipart upload
    OSS-->>U: Phản hồi upload
    U->>API: Thông báo upload đã gửi (object key)
    API->>OSS: Xác minh object bằng quyền server
    API-->>U: Trạng thái đã xác nhận / đang kiểm duyệt
~~~

Bài học thuộc chương **Object Storage Service** của module **CLOUD_PROVIDERS_ALIBABA**, kết nối với RAM, STS, VPC, ECS, Spring Boot, bảo mật, giám sát và chi phí. Mục tiêu là hiểu **CORS**, chọn đúng phương pháp upload trực tiếp, xây dựng **luồng cấp quyền ngắn hạn an toàn** và vận hành được khi lưu lượng tăng.

Sau bài học, người học có thể:

1. Giải thích **same-origin policy, preflight OPTIONS** và các trường của OSS CORS rule.
2. Phân biệt **CORS**, **RAM/STS authorization**, **bucket policy**, **signature** và **TLS**.
3. So sánh **presigned PUT URL**, **POST form policy** và **STS + OSS Browser.js SDK**.
4. Thiết kế API Spring Boot cấp ticket upload không chứa AccessKey dài hạn.
5. Chỉ cho học viên ghi đúng prefix, giới hạn tệp và xác minh kết quả upload.
6. Kiểm thử lỗi CORS, chữ ký, HTTP method, endpoint và multipart upload.
7. Theo dõi hiệu năng, số request, lưu trữ, traffic, chi phí và phòng chống lạm dụng.

## 2. CORS là gì? Vì sao trình duyệt kiểm tra?

### 2.1. Same-origin policy

**Origin** được xác định bởi bộ ba **scheme + hostname + port**. Trình duyệt áp dụng **same-origin policy** để hạn chế JavaScript đọc phản hồi từ origin khác, trừ khi dịch vụ đích cho phép bằng **Cross-Origin Resource Sharing (CORS)**.

| Trang đang chạy | Tài nguyên được gọi | Có cross-origin? | Lý do |
| --- | --- | --- | --- |
| https://app.example.com | https://app.example.com/api/uploads | Không | Cùng scheme/host/port |
| https://app.example.com | https://api.example.com/uploads | Có | Khác subdomain |
| https://app.example.com | http://app.example.com/uploads | Có | Khác scheme |
| https://app.example.com | https://app.example.com:8443/uploads | Có | Khác port |
| https://app.example.com | https://learning-uploads.oss-cn-hangzhou.aliyuncs.com/file.pdf | Có | Domain OSS khác domain frontend |

Trong mô hình browser direct upload, trang ở **https://app.example.com** gọi **OSS endpoint**, nên request thường là cross-origin.

**CORS không phải firewall, không phải IAM và không chứng minh người gọi là học viên đã đăng nhập.** Lệnh `curl`, ứng dụng backend, SDK server-side hoặc một client tự lập trình có thể gửi HTTP request mà không thực thi hạn chế CORS như trình duyệt. Dù CORS rule chỉ cho phép một website, một người có credential hợp lệ vẫn có thể gọi API từ client khác nếu RAM và OSS cho phép.

### 2.2. Request đơn giản và preflight

Một số yêu cầu CORS thuộc loại **simple requests** và không cần vòng hỏi trước. Ví dụ GET/HEAD hoặc POST có Content-Type thuộc nhóm được tiêu chuẩn cho phép và không có custom header ngoài phạm vi safelist.

Các request sau thường tạo **preflight**:

- `PUT` lên OSS, dù chỉ dùng một tệp nhỏ.
- `POST` có Content-Type không thuộc nhóm simple request.
- Request có header như `Authorization` hoặc `x-oss-*`.
- Request từ OSS Browser SDK kèm chữ ký và metadata header không nằm trong nhóm CORS-safelisted.

Trình duyệt gửi `OPTIONS` trước, kèm những header mô tả **request chính dự kiến**:

~~~http
OPTIONS /assignments/student-42/report.pdf HTTP/1.1
Host: learning-uploads.oss-cn-hangzhou.aliyuncs.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-oss-meta-upload-id
~~~

OSS so khớp origin, method và request headers với CORS rule của **bucket**. Nếu khớp, phản hồi có thể chứa:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: PUT,POST
Access-Control-Allow-Headers: content-type,x-oss-meta-upload-id
Access-Control-Max-Age: 600
Vary: Origin
~~~

Các header trên là **ví dụ minh họa**, không đảm bảo mọi phiên bản OSS phản hồi đúng danh sách và giá trị như vậy. Trình duyệt quyết định có gửi request chính hay không dựa trên kết quả preflight.

### 2.3. CORS rule không chứa OPTIONS trong Allowed Methods

Khi cấu hình OSS bucket CORS, **Allowed Methods** là các thao tác cần cho request chính, chẳng hạn **GET, PUT, POST, DELETE, HEAD**. Không cần tự thêm **OPTIONS** như một method nghiệp vụ trong trường này; OSS tự xử lý preflight OPTIONS theo rule.

Nếu request dự kiến `PUT` nhưng rule chỉ cho `POST`, preflight sẽ không cho phép request PUT. Nếu rule cho PUT nhưng không cho header `content-type` được yêu cầu, preflight cũng có thể thất bại.

### 2.4. CORS hoạt động thế nào khi upload thành công hoặc lỗi?

- **Preflight thất bại:** trình duyệt thường **không gửi** PUT/POST thực tế. Developer Tools có thể ghi lỗi “blocked by CORS policy”.
- **Preflight thành công nhưng OSS trả 403:** request đã tới OSS và bị từ chối vì chữ ký, quyền, policy hoặc điều kiện khác. Nếu response thiếu CORS header phù hợp, trình duyệt có thể hiển thị thông báo CORS làm che lỗi gốc.
- **Upload thành công nhưng JavaScript không đọc được ETag:** có thể do **Exposed Headers** chưa cho phép script đọc header đó.
- **CORS cho phép origin nhưng credential hết hạn:** vẫn upload thất bại; CORS không làm signature hoặc STS token còn hiệu lực.

Do đó, khi điều tra phải xem riêng **OPTIONS** và **PUT/POST**, HTTP status, response header, OSS request ID và thông tin audit.

## 3. Cấu hình CORS rule trên OSS bucket

### 3.1. Các trường quan trọng

| Trường OSS CORS | Ý nghĩa | Ví dụ cho môi trường production |
| --- | --- | --- |
| **Origin** | Website được phép truy cập qua browser | `https://app.example.com` |
| **Allowed Methods** | HTTP method thực tế | PUT, POST; GET/HEAD chỉ khi dùng |
| **Allowed Headers** | Request headers được phép trên preflight | `content-type`, `x-oss-*`; mở rộng khi thật sự cần |
| **Exposed Headers** | Response headers JS được phép đọc | `ETag`, `x-oss-request-id` |
| **Cache Timeout (Seconds)** | Thời gian browser cache kết quả preflight | 600 giây như một giá trị thử nghiệm |
| **Vary: Origin** | Phân tách cache của trung gian theo Origin khi cần | Bật nếu có nhiều origins hoặc wildcard |

Các giá trị trong bảng là **mẫu cấu hình**, không phải default settings. Giá trị phù hợp phụ thuộc endpoint, headers của SDK và mô hình frontend.

### 3.2. Tạo rule qua console

Quy trình tham khảo ở giao diện OSS:

1. Vào **OSS Console → Buckets**, chọn đúng bucket đích và region.
2. Mở phần **Content Security → CORS** hoặc mục CORS tương ứng của giao diện hiện hành.
3. Chọn **Create Rule**.
4. Đặt Origin là `https://app.example.com`, không dùng `*` nếu bucket/private upload không cần mọi website.
5. Chọn **PUT** cho presigned PUT, **POST** cho form upload, hoặc cả hai nếu sản phẩm thực sự sử dụng.
6. Đặt Allowed Headers đúng các header do `fetch`, HTML form hoặc Browser SDK gửi; ưu tiên khai báo tường minh ở production khi có thể.
7. Đặt Exposed Headers như `ETag` và `x-oss-request-id` để JavaScript lấy kết quả/chẩn đoán.
8. Chọn Cache Timeout theo yêu cầu hiệu năng và tốc độ thay đổi cấu hình.
9. Bật **Vary: Origin** nếu dùng nhiều website hoặc wildcard.
10. Lưu lại, thử trực tiếp từ trình duyệt và ghi nhận kết quả OPTIONS.

**OSS xét CORS rules theo thứ tự và chọn rule phù hợp đầu tiên.** Một rule rộng đứng trước có thể làm thay đổi kết quả so với rule cụ thể phía sau. Cần đánh giá thứ tự, không chỉ kiểm tra sự tồn tại của một rule.

### 3.3. Ví dụ cấu hình mô tả

~~~yaml
# Mẫu đọc hiểu, không phải API payload gửi được vào OSS.
ossBucketCors:
  - origin: "https://app.example.com"
    allowedMethods:
      - PUT
      - POST
    allowedHeaders:
      - "content-type"
      - "x-oss-*"
    exposedHeaders:
      - "ETag"
      - "x-oss-request-id"
    maxAgeSeconds: 600
    varyOrigin: true
~~~

Nếu OSS Browser SDK cần thêm headers khác, cập nhật danh sách dựa trên **Access-Control-Request-Headers** thực tế của preflight. Tài liệu Alibaba Cloud có ví dụ Allowed Headers = **`*`** cho upload khi nhiều header SDK khó dự báo; tuy nhiên, với môi trường cần chính sách chặt, hãy giới hạn phương thức và headers theo thực tế, không dùng wildcard tùy tiện.

### 3.4. Vì sao không nên dùng Origin = *?

Nếu mọi website đều được CORS cho phép, JavaScript ở một domain khác có thể truy cập response phù hợp khi nó có một URL/credential hợp lệ. Điều này **không cấp trực tiếp** quyền ghi OSS, nhưng làm mất một lớp hạn chế browser ngoài mong muốn.

Nếu dùng nhiều môi trường:

- `https://app.example.com`: production.
- `https://staging.example.com`: staging.
- `http://localhost:5173`: máy phát triển, chỉ khi được phê duyệt.
- Tránh mở `http://localhost:*` hoặc `https://*.example.com` không cần thiết, vì có thể bao gồm các subdomain không thuộc nhóm tin cậy.

Có thể tạo rule riêng cho từng origin hoặc nhiều origin theo khả năng OSS. Đặc biệt với wildcard/multi-origin, bật **Vary: Origin** khi có lớp cache trung gian để giảm nguy cơ trả CORS header của một origin cho origin khác.

### 3.5. CORS qua CDN hoặc custom domain

Nếu frontend gọi **OSS qua domain CDN** thay vì endpoint bucket trực tiếp, request có thể được CDN xử lý trước. CORS có thể được cấu hình tại CDN hoặc OSS theo khả năng sản phẩm, nhưng cần bảo đảm response không có **hai Access-Control-Allow-Origin** mâu thuẫn hoặc header cache sai.

Đường **upload** nên được thiết kế trên endpoint OSS hoặc custom domain upload được hỗ trợ, không mặc định domain CDN dùng cho phân phối file cũng thích hợp cho PUT/POST. Nếu dùng domain riêng, phải kiểm tra DNS CNAME, TLS certificate, endpoint và hành vi ký Host trong request.

## 4. Ba cách cấp quyền upload trực tiếp từ browser

Tài liệu OSS Browser.js SDK cập nhật năm 2026 nêu **ba phương án chính**:

| Phương án | Browser làm gì? | Server cấp gì? | Multipart/resume? | Phù hợp |
| --- | --- | --- | --- | --- |
| **Presigned PUT URL** | `fetch(url, {method: "PUT", body: file})` | URL ký sẵn cho một object và các header được ký | Không tự hỗ trợ multipart chỉ bằng một PutObject URL | Ảnh, PDF, tệp nhỏ/vừa, luồng đơn giản |
| **POST policy + form upload** | Gửi **FormData**/HTML form với policy và chữ ký | Chữ ký, chính sách giới hạn prefix, size, type, expiry | Không; PostObject/form upload có giới hạn kích thước | Form có ràng buộc file rõ ràng |
| **STS credentials + Browser.js SDK** | SDK ký request bằng credentials tạm thời | STS AccessKey ID, AccessKey Secret, Security Token và scope | Có thể dùng multipart/resumable upload | File lớn, video, upload gián đoạn, nhiều request |

Cả ba mô hình đều yêu cầu backend **xác thực và cấp quyền trước khi cấp credential/ticket**; credential chính (nếu có) phải nằm ở server, không nằm trong HTML/JavaScript phân phối cho client.

**Điểm cần biết về giới hạn:** theo tài liệu OSS ngày 23/09/2026, **form upload/PostObject không hỗ trợ multipart/resumable và giới hạn object 5 GB**. Với video lớn hoặc mạng kém, cân nhắc Browser.js SDK multipart hoặc một luồng multipart có chữ ký riêng cho từng part.

### 4.1. Cách chọn nhanh

- **Ảnh đại diện một lần:** presigned PUT URL, server cấp object key duy nhất, expiry ngắn và kiểm tra object sau upload.
- **Bài tập PDF cần giới hạn dung lượng ngay ở policy upload:** POST form với điều kiện **content-length-range** và prefix.
- **Video nhiều GB cần resume, progress, concurrency:** STS credentials với scope hạn chế và OSS Browser.js multipart/resumable.
- **Client bên ngoài trình duyệt:** CORS thường không phải vấn đề; vẫn phải kiểm tra RAM, signature, TLS và endpoint.
- **Luồng rất nhạy cảm:** kiểm tra thêm antivirus/quarantine, quyền bài tập, khả năng upload ghi đè và bước xác nhận server-side.

## 5. Kiến trúc bảo mật: không bao giờ cấp AccessKey dài hạn cho browser

### 5.1. Các danh tính trong mô hình

| Danh tính | Tồn tại ở đâu? | Nhiệm vụ |
| --- | --- | --- |
| Học viên đã đăng nhập | Session/JWT của ứng dụng | Được phép nộp bài tập nào |
| Spring Boot backend | ECS/ACK hoặc môi trường server | Xác minh quyền, cấp ticket và xác nhận object |
| Backend instance RAM role | Alibaba Cloud runtime | Gọi STS/OSS theo quyền được duyệt; tránh AccessKey cố định |
| Upload RAM role/STS session | Browser nhận temporary credentials nếu chọn STS | Chỉ thao tác OSS trong prefix/hành động được cấp |
| Presigned URL hoặc POST signature | Browser nhận qua API authenticated | Tạm thời cho phép một thao tác/nhóm điều kiện đã ký |
| OSS bucket policy / ACL | OSS | Kiểm soát principal, action, resource và các điều kiện liên quan |

CORS giới hạn **hành vi JavaScript trên browser**, còn RAM/bucket policy và chữ ký kiểm tra **quyền API thật**.

### 5.2. Phân vùng object key theo user/assignment

Ví dụ bucket **learning-uploads-private** chứa key:

~~~text
assignments/
  course-101/
    student-42/
      9b7d4f2e-20261129-report.pdf
  course-102/
    student-88/
      ab09df52-project.zip
~~~

Object key nên do **server tạo**, không tin chuỗi nguyên bản do browser gửi. Người học không được sửa `student-42` thành `student-88` rồi xin ký thành công. Server cần kiểm tra học viên đang đăng nhập có quyền với course/assignment, sau đó tạo object key theo **ID đã xác minh + nonce/UUID ngẫu nhiên**.

Không đặt số thẻ, email, token hoặc dữ liệu riêng tư vào object key vì key có thể xuất hiện trong log, signed URL hoặc audit.

### 5.3. Ví dụ RAM policy tối thiểu

Đây là **mẫu giới hạn quyền cho role upload của một session**, không nên dùng chung một role quyền rộng cho mọi sinh viên nếu session policy không giới hạn thêm theo từng người:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:learning-uploads-private/assignments/course-101/student-42/*"
      ]
    }
  ]
}
~~~

Trong STS flow, có thể dùng **role permission policy** làm giới hạn trên và một **session policy** để thu hẹp tiếp theo từng student/prefix. Nếu dùng multipart, cần đối chiếu các **OSS API Action** bổ sung tương ứng với initiate/upload/complete/abort/list parts theo SDK và yêu cầu nghiệp vụ, không suy diễn một policy PutObject luôn đủ cho mọi hoạt động.

**Không cấp:** `oss:*`, `oss:DeleteObject`, `oss:ListBuckets` hoặc `AdministratorAccess` cho browser chỉ cần tải bài.

### 5.4. Những giới hạn bắt buộc ở backend

Trước khi cấp upload ticket:

1. Xác thực session/JWT; có CSRF protection nếu dùng cookie/session và endpoint thay đổi trạng thái.
2. Kiểm tra quyền ghi vào bài tập và hạn nộp.
3. Giới hạn số upload mỗi user/course/phút và dung lượng tổng.
4. Validate tên file để hiển thị, phần mở rộng, loại nội dung dự kiến và dung lượng khai báo.
5. Sinh object key mới, không tin key do người dùng đề xuất.
6. Gán expiry ngắn, ví dụ vài phút phù hợp kết nối người dùng.
7. Nếu cần giới hạn kích thước **ở tầng OSS**, cân nhắc POST policy với **content-length-range**. Với presigned PUT, **không mặc định** việc client khai báo `size` làm OSS tự chặn mọi byte vượt giới hạn.
8. Ghi bản ghi upload ở trạng thái **PENDING**, liên kết với principal và object key, không ghi signed URL hoặc STS token vào log.
9. Sau upload, tự truy vấn OSS để xác nhận object rồi mới chuyển thành **VERIFIED/READY**, theo workflow kiểm tra malware/metadata nếu cần.

Một signed URL có thể hoạt động như một **bearer capability**: bất kỳ ai có URL đó trong thời hạn hiệu lực có thể sử dụng đúng quyền mà URL cho phép. Đừng để URL lọt vào log, referrer, ticket, analytics hoặc phản hồi công khai.

## 6. Phương án A: presigned PUT URL

### 6.1. Luồng cơ bản

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Boot
    participant OSS as OSS
    B->>S: POST /api/uploads/presign
    Note over B,S: Phiên đăng nhập hợp lệ, thông tin tệp
    S->>S: Kiểm tra quyền, tạo object key, ký PUT
    S-->>B: putUrl, objectKey, contentType, expiresAt
    B->>OSS: OPTIONS preflight PUT
    OSS-->>B: CORS response
    B->>OSS: PUT raw file bytes + headers đã ký
    OSS-->>B: 200/204 hoặc response được định nghĩa
    B->>S: POST /api/uploads/complete
    S->>OSS: HEAD object / kiểm tra size, metadata
    OSS-->>S: Object metadata
    S-->>B: Upload verified hoặc pending scan
~~~

Trong ví dụ này, backend **không chuyển byte file** mà chỉ cấp URL và xác minh sau khi upload.

### 6.2. Contract API minh họa

Request từ frontend tới Spring Boot (JSON, không chứa byte tệp):

~~~http
POST /api/uploads/presign HTTP/1.1
Host: api.example.com
Content-Type: application/json
Authorization: Bearer <app-session-token>

{
  "assignmentId": "assignment-101",
  "filename": "bai-tap.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 204800
}
~~~

Response do backend cấp:

~~~json
{
  "uploadId": "upl_91d2f0",
  "method": "PUT",
  "putUrl": "https://<bucket-endpoint>/<object-key>?<signed-query>",
  "objectKey": "assignments/course-101/student-42/uuid.pdf",
  "contentType": "application/pdf",
  "expiresAt": "2026-11-29T08:05:00Z"
}
~~~

Dữ liệu trong URL dùng **placeholder**, không phải link hợp lệ để gửi request. Server không nên trả AccessKey Secret; signature được tạo phía server bằng cơ chế ký OSS V4 phù hợp.

### 6.3. JavaScript browser upload bằng fetch

~~~javascript
async function uploadAssignment(file, assignmentId) {
  if (!file) throw new Error("Chưa chọn tệp");

  // Backend phải xác thực, kiểm tra quyền và cấp objectKey do server tạo.
  const ticketResponse = await fetch("/api/uploads/presign", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      assignmentId: assignmentId,
      filename: file.name,
      contentType: file.type || "application/octet-stream",
      sizeBytes: file.size
    })
  });

  if (!ticketResponse.ok) {
    throw new Error("Không được cấp quyền upload");
  }

  const ticket = await ticketResponse.json();

  // PUT là raw bytes, KHÔNG gửi FormData cho presigned PutObject.
  // Content-Type phải khớp header mà backend đã dùng khi ký (nếu đã ký).
  const ossResponse = await fetch(ticket.putUrl, {
    method: "PUT",
    headers: { "Content-Type": ticket.contentType },
    body: file
  });

  if (!ossResponse.ok) {
    throw new Error("OSS upload failed: " + ossResponse.status);
  }

  // Không chuyển sang READY chỉ dựa trên lời khẳng định của browser.
  const completeResponse = await fetch("/api/uploads/complete", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ uploadId: ticket.uploadId })
  });

  if (!completeResponse.ok) {
    throw new Error("Upload xong nhưng backend chưa xác minh được");
  }

  return await completeResponse.json();
}
~~~

Nếu API của frontend dùng cookie và cần CSRF token, phải đưa CSRF token vào request đúng theo framework bảo mật. Đoạn code trên mô tả luồng; chưa có form HTML, xử lý progress, retry hoặc giao diện hiển thị.

### 6.4. Java/Spring Boot: nơi tạo ticket phải ở server

Ví dụ dưới đây là **sơ đồ lớp ở mức minh họa**, chưa phải project có thể biên dịch một mình; `UploadTicketService` phải được triển khai với SDK OSS, danh tính ứng dụng, xác thực và lưu upload record:

~~~java
@RestController
@RequestMapping("/api/uploads")
public class UploadTicketController {
    private final UploadTicketService uploadTicketService;

    public UploadTicketController(UploadTicketService uploadTicketService) {
        this.uploadTicketService = uploadTicketService;
    }

    @PostMapping("/presign")
    public UploadTicket presign(Principal principal,
                               @RequestBody UploadIntent request) {
        // Service phải kiểm tra principal có quyền nộp assignment hay không.
        // Service tự tạo objectKey + expiry, không tin client-supplied key.
        // Sau đó dùng OSS SDK ký request PUT với Signature V4.
        return uploadTicketService.authorizeAndSign(principal, request);
    }

    // Contract minh họa, record yêu cầu Java phiên bản hỗ trợ.
    public record UploadIntent(String assignmentId,
                               String filename,
                               String contentType,
                               long sizeBytes) {}

    public record UploadTicket(String uploadId,
                               String putUrl,
                               String objectKey,
                               String contentType,
                               Instant expiresAt) {}
}
~~~

Trong service ký URL, các bước:

1. Dùng **SDK OSS Java** tương thích phiên bản và **credentials provider** dành cho runtime (ưu tiên ECS RAM role/STS).
2. Chọn đúng region/bucket, tạo `GeneratePresignedUrlRequest` với **HttpMethod.PUT** hoặc API ký mới tương đương.
3. Dùng **Signature V4 (OSS4-HMAC-SHA256)** theo hướng dẫn hiện hành; không tự tính HMAC nếu SDK hỗ trợ.
4. Nếu ký `Content-Type`, gắn **đúng content type** vào yêu cầu ký và bắt client gửi chính xác header đó.
5. Giới hạn expiry, trả URL và object key server tạo. Không log URL đầy đủ.
6. Lưu upload record PENDING để bước xác minh chỉ chấp nhận đúng object key của chính uploadId.

**Đặc biệt:** một signed PUT URL không phải một form POST. Không gửi **`FormData`** làm body cho presigned PUT, vì OSS sẽ nhận multipart/form-data thay vì bytes file mong muốn.

### 6.5. Vì sao SignatureDoesNotMatch thường xảy ra?

Chữ ký có thể phụ thuộc vào HTTP method, Host/endpoint, canonical URI, query, thời điểm và các **signed headers**. Trường hợp thường gặp:

- Backend ký `Content-Type: application/pdf` nhưng browser gửi `application/octet-stream`.
- Backend ký một `x-oss-meta-*` header mà client bỏ hoặc thay giá trị.
- Client dùng **POST** với signed URL được tạo cho **PUT**.
- URL bị decode/re-encode làm thay đổi chuỗi query ký.
- Chuyển host sang domain CDN/custom không khớp host được ký.
- Đồng hồ phía ký, region, phiên bản chữ ký hoặc temporary token không phù hợp.

Một lỗi **HTTP 403 SignatureDoesNotMatch** là vấn đề request/authentication ở OSS, **không được sửa chỉ bằng nới CORS**.

## 7. Phương án B: POST policy và HTML form

### 7.1. Khi nào POST policy phù hợp?

Phương án **PostObject** phù hợp khi browser có một tệp cần upload bằng **multipart/form-data** và backend muốn ký chính sách với điều kiện về:

- Bucket đích.
- Prefix hoặc object key.
- Thời gian hết hạn.
- Kích thước được chấp nhận bằng **content-length-range**.
- Content type và các field được đưa vào policy theo điều kiện hỗ trợ.
- Những thuộc tính biểu mẫu khác được OSS xác nhận.

Khác presigned PUT, **POST policy có cấu trúc điều kiện rõ ràng** cho một số thuộc tính. Điều này rất hữu ích để OSS từ chối file vượt ngưỡng thay vì chỉ tin `sizeBytes` do client gửi.

### 7.2. Policy JSON minh họa

~~~json
{
  "expiration": "2026-11-29T08:05:00.000Z",
  "conditions": [
    {"bucket": "learning-uploads-private"},
    ["starts-with", "$key", "assignments/course-101/student-42/"],
    ["content-length-range", 1, 10485760]
  ]
}
~~~

Bài mẫu cho tệp từ **1 byte đến 10 MiB** theo điều kiện content-length-range. Đây là **phần policy trước khi ký**, không phải ticket đầy đủ có thể gửi trực tiếp lên OSS. Khi sử dụng **Signature V4**, còn cần các form fields và điều kiện bắt buộc như signature-version, credential scope, algorithm, timestamp, security token (nếu dùng STS) theo phương thức ký đang áp dụng. Dùng SDK/tài liệu OSS chính thức để tạo toàn bộ fields; đừng copy một snippet chữ ký V1 cũ vào hệ thống V4.

### 7.3. HTML form upload với dữ liệu ký do backend cấp

Backend có thể trả:

~~~json
{
  "host": "https://<oss-bucket-host>",
  "objectKey": "assignments/course-101/student-42/uuid.pdf",
  "formFields": {
    "key": "assignments/course-101/student-42/uuid.pdf",
    "policy": "<base64-encoded-policy>",
    "x-oss-signature-version": "OSS4-HMAC-SHA256",
    "x-oss-signature": "<signature>",
    "x-oss-credential": "<scoped-credential>",
    "x-oss-date": "<signed-date>"
  }
}
~~~

**Đây là contract có placeholder**, không phải danh sách đầy đủ và cố định cho mọi loại chữ ký. Nếu ký bằng temporary credentials, cần thêm field token theo quy định phiên bản. Backend phải trả **đúng các field được SDK tạo**, trình duyệt không tự thay đổi.

Frontend minh họa:

~~~javascript
async function uploadWithPostPolicy(file, ticket) {
  const form = new FormData();

  // Các field đã ký phải giữ nguyên tên và giá trị do backend cấp.
  for (const [key, value] of Object.entries(ticket.formFields)) {
    form.append(key, value);
  }

  // Đặt file sau các policy fields theo yêu cầu PostObject.
  form.append("file", file);

  const response = await fetch(ticket.host, {
    method: "POST",
    body: form
    // KHÔNG tự đặt Content-Type: multipart/form-data ở đây.
    // Browser cần tự thêm boundary vào Content-Type.
  });

  if (!response.ok) {
    throw new Error("POST upload failed: " + response.status);
  }

  return response;
}
~~~

Lưu ý cần cấu hình **CORS Allowed Methods: POST** và headers tương ứng; không nhất thiết request form POST đơn giản phải qua preflight, nhưng **không được giả định mọi form upload đều không có preflight**, vì custom headers hoặc cách gửi có thể thay đổi hành vi.

### 7.4. Giới hạn quan trọng của form upload

- Theo tài liệu OSS, **PostObject/form upload giới hạn object tối đa 5 GB**.
- Không cung cấp cơ chế multipart/resumable upload theo mô hình này.
- Policy có thời hạn; request gửi khi hết hạn sẽ bị từ chối.
- Prefix dạng `starts-with` chỉ giới hạn tiền tố, **không tự xác thực** user đã đăng nhập hay mapping course/student.
- Tệp có Content-Type khai báo là PDF **không bảo đảm nội dung thực sự là PDF an toàn**; backend cần kiểm chứng sau upload.
- Nếu ứng dụng cần tránh ghi đè key, hãy cấp key mới duy nhất hoặc dùng cơ chế điều kiện phù hợp theo OSS.

## 8. Phương án C: STS credentials và Browser.js SDK

### 8.1. Tại sao STS phù hợp với file lớn?

**Security Token Service (STS)** cho backend assume một RAM role và cấp credentials tạm thời gồm:

- **AccessKey ID** tạm thời.
- **AccessKey Secret** tạm thời.
- **Security Token**.
- **Expiration**.

Browser.js SDK dùng bộ credentials này để ký các OSS requests trong thời gian phiên còn hiệu lực. Với file lớn, SDK có thể sử dụng **multipart/resumable upload** và làm nhiều request cho các part.

**Khác biệt bảo mật:** STS AccessKey Secret **được chuyển tới browser** và vẫn là thông tin nhạy cảm, dù có thời hạn. Vì vậy, phải cấp session ngắn, scope tối thiểu, bảo vệ endpoint cấp STS và chống XSS; không nói “temporary = không cần bảo vệ”.

### 8.2. Luồng cấp STS

~~~mermaid
sequenceDiagram
    participant B as OSS Browser.js SDK
    participant API as Spring Boot API
    participant STS as Security Token Service
    participant OSS as OSS
    B->>API: Xin upload credentials cho assignment
    API->>API: Authn, authz, quota và object prefix
    API->>STS: AssumeRole (session policy giới hạn)
    STS-->>API: Temporary AK / Secret / Token / expiry
    API-->>B: STS credentials và bucket/region/prefix
    B->>OSS: Init multipart + UploadPart + Complete
    OSS-->>B: Object hoàn tất
    B->>API: Gửi uploadId/objectKey xác nhận
    API->>OSS: HEAD / verify object
~~~

Trong mô hình này server **không phải trung gian byte file**, nhưng vẫn điều khiển cấp quyền và xác nhận object hoàn tất.

### 8.3. Cấp scope cho mỗi session

Giả sử role nền có quyền upload bucket **learning-uploads-private**, backend cần thêm session policy chỉ cho một học viên:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-uploads-private/assignments/course-101/student-42/*"
      ]
    }
  ]
}
~~~

Đây là **ví dụ thao tác upload đơn**. Với multipart, phải bổ sung những actions đúng API mà SDK gọi theo tài liệu OSS và không cấp vượt mức cần thiết. Session policy phải **thu hẹp** quyền của role nền; nó không được dùng để mở rộng quyền role.

Server cũng cần giới hạn thời hạn STS phù hợp với thời lượng upload. Với video lớn, expiry quá ngắn sẽ làm các part cuối lỗi; có thể cấp mới thông qua endpoint authenticated, nhưng cần tránh mở quyền quá rộng để “khắc phục” lỗi token hết hạn.

### 8.4. Những lưu ý với Browser.js SDK

- Cài và cấu hình đúng phiên bản **ali-oss** hoặc Browser.js SDK được Alibaba Cloud hỗ trợ.
- Chỉ truyền temporary credentials và thông số bucket/region/endpoint cần thiết cho client.
- Dùng cơ chế upload và refresh token theo API SDK tương ứng; không giữ token cũ sau expiry.
- Cấu hình CORS bao gồm các method và headers mà SDK thực sự gửi.
- Không ghi temporary AccessKey Secret/Security Token vào console log, error monitoring hoặc localStorage dài hạn.
- Phân biệt **upload hoàn tất từng part** và **CompleteMultipartUpload thành công**; chỉ sau Complete mới coi object hoàn chỉnh.
- Cleanup unfinished multipart uploads theo quy tắc OSS để tránh tồn tại nhiều part không còn dùng.
- Nếu cần callback backend, phải xác minh tính xác thực và nguồn callback theo hướng dẫn, không tin thông báo client thuần túy.

## 9. Multipart và resumable upload cho video/bài giảng lớn

### 9.1. Ba giai đoạn multipart

**Multipart upload** chia file thành nhiều phần, truyền từng phần rồi ghép thành object:

~~~mermaid
flowchart TD
    FILE["File video lớn"] --> INIT["InitiateMultipartUpload -> UploadId"]
    INIT --> P1["UploadPart 1"]
    INIT --> P2["UploadPart 2"]
    INIT --> P3["UploadPart N"]
    P1 --> COMPLETE["CompleteMultipartUpload"]
    P2 --> COMPLETE
    P3 --> COMPLETE
    COMPLETE --> VERIFY["HEAD / verify object và trạng thái"]
    INIT -. "Upload bị bỏ dở" .-> ABORT["AbortMultipartUpload / lifecycle cleanup"]
~~~

Tính năng cho phép retry chỉ part lỗi và tiếp tục từ checkpoint khi SDK hỗ trợ. Phương pháp upload từng part có thêm request, quyền và trạng thái; không phải cứ gọi một presigned URL cho PutObject là tự biến thành multipart.

### 9.2. Thiết kế kích thước part và concurrency

Các yếu tố cần đo:

- Kích thước file, tốc độ uplink của người học và RTT tới region OSS.
- Số part, kích thước part và giới hạn của OSS; theo tài liệu multipart, mỗi part có ngưỡng kích thước/giới hạn sản phẩm, và part cuối có quy tắc riêng.
- Số request song song: quá nhiều có thể nghẽn uplink, tăng CPU và chi phí request.
- Memory phía browser: không đọc toàn bộ video nhiều GB vào RAM khi có thể stream/chunk.
- Khả năng resume sau refresh tab và các hạn chế lưu checkpoint trong browser.
- Temporary credential expiry trong lúc upload và khả năng renew hợp lệ.
- Chi phí của multipart upload chưa complete: cần abort/lifecycle cleanup.

### 9.3. Khi nào không nên dùng multipart?

Một avatar 300 KiB thường đơn giản hơn với presigned PUT. Multipart có overhead khởi tạo và hoàn tất, nhiều request và yêu cầu trạng thái; chỉ dùng khi kích thước hoặc độ ổn định mạng mang lại lợi ích rõ rệt.

## 10. Xác nhận upload: không tin client đã gửi thành công

### 10.1. Hai trạng thái khác nhau

Một response HTTP thành công từ OSS cho biết **OSS đã chấp nhận thao tác upload** theo API tương ứng. Nó **không đủ** để xác nhận:

- Người upload thực sự có quyền nộp cho bài tập đó tại thời điểm hệ thống đánh giá.
- Nội dung là PDF/video hợp lệ, không chứa mã độc.
- Object có đúng kích thước, MIME thực và checksum như dự kiến.
- Tệp hoàn chỉnh và phù hợp để giảng viên tải xuống.
- Metadata trong database khớp object key đã lưu.

Backend nên giữ trạng thái ví dụ:

~~~text
PENDING       -> đã cấp upload ticket
UPLOADING     -> client đang gửi (trạng thái tham khảo)
UPLOADED      -> client báo đã gửi, chưa được server xác minh
VERIFYING     -> server HEAD object / kiểm tra metadata
QUARANTINED   -> chờ quét file/kiểm duyệt
READY         -> đã xác minh, được phép công bố trong hệ thống
REJECTED      -> sai loại file, nội dung hoặc quyền
EXPIRED       -> ticket hết hạn, không có upload hợp lệ
~~~

### 10.2. Server-side verification

Khi browser gọi **POST /api/uploads/complete** với **uploadId**:

1. Spring Boot tìm record PENDING tương ứng, xác thực user/session.
2. Lấy **objectKey do server đã ghi lại**, không dùng objectKey bất kỳ do client gửi.
3. Dùng quyền server-side để **HEAD object** trong OSS, kiểm tra tồn tại.
4. Đối chiếu size, Content-Type/metadata đáng tin cậy, version/ETag nếu phù hợp.
5. Với file nhạy cảm, đưa vào pipeline **malware scanning**, MIME sniffing, kiểm tra nội dung và chính sách kiểm duyệt.
6. Đánh dấu READY khi đạt yêu cầu; nếu không, giữ quarantine và xóa/thu hồi theo chính sách.
7. Liên kết file với assignment/tenant ở database chỉ sau khi kiểm tra hợp lệ.

**Không mặc định ETag là MD5 của toàn tệp.** Với multipart upload, server-side encryption hoặc biến thể API, ETag có thể không đại diện checksum MD5 đơn giản. Khi cần tính toàn vẹn, dùng checksum/object metadata và cơ chế xác minh được OSS hỗ trợ.

### 10.3. Tránh ghi đè và “confused deputy”

Một URL PUT còn hiệu lực có thể bị dùng lại để **ghi đè object key đã ký**, tùy điều kiện yêu cầu. Tạo **object key ngẫu nhiên, duy nhất cho mỗi ticket**, không cấp URL ký cho một đường file đang được sử dụng công khai.

Tránh để user điều khiển tùy ý bucket, endpoint, Key Prefix hoặc Role ARN mà backend dùng để ký. Đó là đường **confused deputy**: backend có quyền lớn bị lợi dụng tạo quyền ghi vào tài nguyên ngoài phạm vi user.

## 11. Kiểm thử CORS và upload bằng Developer Tools và curl

### 11.1. Kiểm tra preflight bằng công cụ CLI

Sau khi tạo OSS bucket/endpoint thật, có thể mô phỏng **OPTIONS**:

~~~bash
# URL hoàn toàn minh họa; thay bằng bucket endpoint và object key thực.
OSS_OBJECT_URL="https://learning-uploads.oss-cn-hangzhou.aliyuncs.com/assignments/test.txt"

curl -i -X OPTIONS "$OSS_OBJECT_URL" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-oss-meta-upload-id"
~~~

Kiểm tra response có **Access-Control-Allow-Origin**, **Allow-Methods** và **Allow-Headers** khớp request hay không. Nếu đã có rule nhưng vẫn lỗi, kiểm tra **rule order**, cached preflight, endpoint thật và wildcard.

**Curl không tự thực thi CORS như trình duyệt**; lệnh trên chỉ hiển thị phản hồi CORS của OSS. Kết quả cuối cùng vẫn phải kiểm tra trong Browser Developer Tools.

### 11.2. Kiểm tra upload signed PUT bằng curl

Nếu backend đã cấp presigned URL thật và có thể dùng trên máy test:

~~~bash
# Chỉ chạy với một URL được cấp riêng cho môi trường kiểm thử.
# Không dán presigned URL thật vào ticket hoặc nhật ký công khai.
curl --fail-with-body -X PUT \
  -H "Content-Type: application/pdf" \
  --upload-file "./sample.pdf" \
  "<PRESIGNED_PUT_URL>"
~~~

**Lưu ý:** `--fail-with-body` cần phiên bản curl hỗ trợ. Content-Type phải trùng giá trị đã ký nếu header được đưa vào signature. Nếu server không ký Content-Type, vẫn phải tuân thủ yêu cầu của OSS và SDK/URL đã cấp; không tự thêm header tùy ý.

### 11.3. Những gì phải xem ở Network tab

Khi browser báo “CORS error”, kiểm tra:

1. Request `OPTIONS` có tồn tại không?
2. Nó gửi **Origin** nào? Có đúng **scheme/host/port** với rule?
3. **Access-Control-Request-Method** là PUT hay POST?
4. **Access-Control-Request-Headers** chứa những header nào?
5. Response status và CORS headers của OPTIONS?
6. Nếu preflight thành công, request PUT/POST có được gửi không?
7. Request PUT/POST trả 403, 405, 404, 413 hay 5xx?
8. Response có **x-oss-request-id** để điều tra không?
9. Backend ticket có hết hạn, method và objectKey có đúng không?
10. Có CDN, proxy, custom domain hoặc redirect thay đổi Host và header không?

### 11.4. Ma trận kiểm thử tích cực và tiêu cực

| Tình huống | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Website hợp lệ upload PUT | Origin chính xác, ticket còn hiệu lực | OPTIONS và PUT thành công |
| Website không trong whitelist | Origin không khớp | Browser chặn theo CORS |
| Method sai | Dùng POST cho presigned PUT | Bị từ chối; không “sửa” bằng cho mọi method |
| Sai Content-Type đã ký | Backend ký PDF, client gửi octet-stream | Lỗi signature nếu header tham gia ký |
| Hết hạn URL | Gửi sau expiresAt | OSS từ chối |
| Object key ngoài prefix | STS/session policy giới hạn đúng | AccessDenied |
| User A xin URL cho student B | Backend xác thực tài nguyên | Từ chối cấp ticket |
| Tệp vượt giới hạn POST policy | content-length-range nhỏ hơn file | OSS từ chối |
| Frontend không đọc được ETag | Thiếu Exposed Header | Upload có thể thành công nhưng script không đọc ETag |
| Upload thành công nhưng scan lỗi | File không đạt kiểm tra | Không chuyển READY |
| Upload multipart bỏ dở | Không Complete/Abort | Cleanup theo lifecycle và runbook |
| Xem từ curl | Client không phải browser | CORS không thay thế RAM/signature |

Không sử dụng tài liệu học viên thật để thử malware, ghi đè, xóa hoặc gây tải bất thường. Dùng bucket và tài khoản thử nghiệm được cấp phép.

## 12. Lỗi thường gặp và cách phân biệt

### 12.1. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| “No Access-Control-Allow-Origin” | Origin/method/header không khớp; proxy/CDN cache | OPTIONS, rule order, hostname và CDN |
| Preflight 403 | Allowed Methods/Headers thiếu hoặc Origin không hợp lệ | So sánh Access-Control-Request-* với CORS |
| Browser báo CORS nhưng OSS cũng có 403 | OSS từ chối quyền/chữ ký, error response thiếu CORS headers | Request ID và response body khi truy cập an toàn |
| HTTP 403 SignatureDoesNotMatch | Sai method, Host, Content-Type, signed headers hoặc URL bị sửa | So sánh request thực với yêu cầu được ký |
| HTTP 403 AccessDenied | RAM/STS/bucket policy chặn prefix/hành động | Principal, Action, Resource, expiry |
| HTTP 405 Method Not Allowed | Dùng POST vào URL PUT hoặc sai API endpoint | Kiểm tra method và upload mode |
| HTTP 404 NoSuchBucket/NoSuchKey | Sai bucket, region, object key hoặc route | Đối chiếu host, key và region |
| Request 413 hoặc file size error | Quá giới hạn object/policy/proxy | Kiểm tra POST policy, file size, endpoint |
| Upload được nhưng không đọc ETag | Exposed Headers chưa khai báo | CORS Exposed Headers |
| Browser upload bị treo | Mạng người dùng, expiry, file lớn, retry không phù hợp | DevTools, timeout và multipart |
| File trong OSS nhưng database không cập nhật | Complete callback chưa xác minh, job verify lỗi | Upload record, HEAD object, queue |
| Upload khác environment thất bại | CORS whitelist chỉ có production | Origin dev/staging, protocol/port |
| STS upload part cuối lỗi | Temporary token hết hạn giữa các part | Expiration, renew workflow và retry |
| Kết quả khác khi qua CDN | CORS header bị cache/lặp hoặc CDN không hỗ trợ PUT | Kiểm tra đường upload và Vary: Origin |
| Browser console có “mixed content” | Trang HTTPS gọi endpoint HTTP | Dùng HTTPS hợp lệ cho OSS |
| Tại region China mainland data API thất bại | Ràng buộc custom domain ở một số tài khoản mới | Kiểm tra chính sách region/CNAME của OSS |

### 12.2. Một số anti-pattern cần tránh

**Mở CORS Origin = * để “cấp quyền” nộp bài.** Sai: CORS không phải IAM; phải dùng STS, signature và kiểm tra quyền học viên.

**Đưa AccessKey Secret dài hạn vào JavaScript bundle.** Bất kỳ ai có bundle đều có thể lấy khóa. Dùng server ký URL hoặc cấp STS ngắn hạn.

**Tin size/type do client khai báo.** File.type, filename và sizeBytes có thể bị sửa; backend phải xác minh, policy OSS phải giới hạn khi khả thi.

**Dùng client-provided objectKey trực tiếp trong signer.** Dễ khiến học viên ghi đè tệp của người khác hoặc upload ngoài prefix.

**Ký PUT rồi gửi FormData.** Không đúng payload PutObject và dễ tạo file có nội dung sai hoặc SignatureDoesNotMatch.

**Ký Content-Type nhưng client tự đổi giá trị.** Signature phụ thuộc signed headers nên request thất bại.

**Đánh dấu bài nộp thành công chỉ từ phản hồi frontend.** Client có thể báo sai; cần server HEAD object và quy trình scan/verify.

**Không cleanup multipart chưa hoàn thành.** Có thể phát sinh lưu trữ/phí các part bị bỏ dở.

**Dùng một bucket public-read/write cho upload học viên.** Dễ rò rỉ dữ liệu; giữ bucket private, phân quyền đọc/ghi theo nghiệp vụ.

**Dùng GET public URL để kiểm tra upload riêng tư.** Private bucket trả 403 dù object tồn tại; dùng HEAD bằng server principal có quyền.

**Xóa metadata của upload nhưng để object tồn tại vô thời hạn.** Cần cơ chế lifecycle cho PENDING/EXPIRED, orphaned objects và retention.

## 13. Kiến trúc Spring Boot + OSS cho nền tảng học tập

### 13.1. Yêu cầu giả định

Nền tảng gồm:

- **Frontend SPA** ở `https://app.example.com`.
- **Spring Boot API** ở `https://api.example.com` chạy trên ECS/ACK.
- OSS bucket riêng `learning-uploads-private` thuộc một region được hỗ trợ.
- Học viên được nộp **PDF tối đa 10 MiB** cho bài tập đã đăng ký.
- Giảng viên có thể đăng video vài GB; áp dụng upload multipart có resume.
- Backend xác thực user/tenant/assignment, không công khai file ngay sau upload.
- Có bước kiểm tra file, lưu metadata và giám sát chi phí OSS.

### 13.2. Kiến trúc đề xuất

~~~mermaid
flowchart TB
    B["Browser: app.example.com"] -->|"JSON upload ticket"| API["Spring Boot API"]
    API --> DB[("RDS: upload records / quyền")]
    API -->|"AssumeRole hoặc tạo signature"| IAM["RAM / STS / OSS signer"]
    B -->|"Presigned PUT cho PDF"| OSS[("Private OSS bucket")]
    B -->|"STS + multipart cho video"| OSS
    API -->|"HEAD object / verify"| OSS
    OSS -. "Event/callback nếu triển khai" .-> WORKER["Scanner / Metadata Worker"]
    WORKER --> DB
    API -. "Logs / metrics" .-> OBS["CloudMonitor / SLS / Audit"]
    OSS -. "Request, storage, egress, cost" .-> OBS
~~~

Trong mô hình này, **browser** có quyền upload hẹp và ngắn hạn; **Spring Boot** giữ quyền xác nhận nghiệp vụ, phân loại, xóa nội dung nguy hiểm hoặc cấp signed download URL khi được phép. Không dùng cùng upload credential cho việc đọc file riêng tư của người khác.

### 13.3. Các bước triển khai

**Bước 1 — Tạo bucket private.** Chọn region gần đối tượng người dùng và đáp ứng chính sách dữ liệu. Không bật public write. Cân nhắc server-side encryption, versioning, lifecycle, logging theo mục tiêu.

**Bước 2 — Tạo RAM role/signer identity.** Trên ECS, ưu tiên instance RAM role/STS thay vì AccessKey cố định trong `application.yml`. Gắn quyền tối thiểu với bucket/prefix. Với upload multipart, rà soát Actions cần thiết.

**Bước 3 — Cấu hình CORS.** Chỉ cho `https://app.example.com` và môi trường được duyệt, method PUT/POST, headers SDK gửi, expose ETag/request ID. Đặt MaxAge thích hợp và Vary: Origin khi nhiều origins.

**Bước 4 — Tạo API ticket.** Route `POST /api/uploads/presign` cho PDF; route cấp STS/session cho video. Áp dụng session auth/CSRF khi cần, rate limit và quota. Server tự sinh object key.

**Bước 5 — Upload từ frontend.** PDF dùng presigned PUT raw bytes, video dùng Browser.js multipart. Hiển thị progress/retry và expiry rõ ràng. Không log signed URL/token.

**Bước 6 — Xác minh.** Browser gọi complete, server HEAD object và kiểm tra metadata. Đẩy file vào quarantine/scan khi cần rồi đánh dấu READY.

**Bước 7 — Bảo vệ tải xuống.** Bucket vẫn private; giáo viên/học viên chỉ nhận signed GET URL hoặc luồng có auth phù hợp sau khi backend kiểm tra quyền.

**Bước 8 — Kiểm thử lỗi.** CORS origin sai, Content-Type mismatch, presigned URL hết hạn, student khác prefix, file vượt hạn mức, scan fail, multipart bỏ dở.

**Bước 9 — Theo dõi.** Metric upload success, 403, network timeout, duration p95, bytes, OSS request count/storage và chi phí.

**Bước 10 — Vận hành.** Runbook rotation key/STS role, bucket CORS thay đổi, lifecycle cleanup, incident response và quyền xóa/thu hồi.

### 13.4. Mẫu upload record

~~~json
{
  "uploadId": "upl_91d2f0",
  "ownerUserId": "student-42",
  "assignmentId": "assignment-101",
  "bucket": "learning-uploads-private",
  "objectKey": "assignments/course-101/student-42/uuid.pdf",
  "declaredContentType": "application/pdf",
  "declaredSizeBytes": 204800,
  "status": "PENDING",
  "expiresAt": "2026-11-29T08:05:00Z",
  "verifiedAt": null
}
~~~

Đây là dữ liệu minh họa. Record cần quyền truy cập theo tenant; không chứa presigned URL, AccessKey Secret, STS token hay policy signature.

## 14. Hiệu năng, availability và chi phí

### 14.1. Lợi ích và đánh đổi

Direct upload giúp:

- Giảm byte đi qua ECS/Spring Boot.
- Giảm bộ nhớ và thời gian giữ HTTP connections trên backend.
- Tách tải upload khỏi tải xử lý khóa học.
- Hỗ trợ file lớn tốt hơn nếu dùng multipart/resume.

Nhưng vẫn có các chi phí và độ trễ khác:

- Browser phải gửi **preflight OPTIONS** cho nhiều request; MaxAge có thể giảm số lần hỏi lặp lại.
- OSS request phí, storage, network egress hoặc traffic liên region theo chính sách sản phẩm.
- KMS encryption, snapshot/backup và scan file nếu cấu hình.
- Multipart nhiều part làm tăng số API requests; bỏ dở có thể để lại dữ liệu part chưa complete.
- Backend vẫn phải gọi STS/OSS HEAD và thực hiện verification, xử lý file.
- Người dùng ở xa region OSS có thể có RTT lớn; cần đo throughput từng vùng.

### 14.2. Một bài toán dung lượng

Giả sử **2.000 học viên** mỗi ngày nộp file trung bình **4 MiB**:

~~~text
2.000 × 4 MiB = 8.000 MiB ≈ 7,81 GiB mỗi ngày.

Trong 30 ngày:
7,81 GiB/ngày × 30 ≈ 234,4 GiB dữ liệu mới.

Chưa tính:
- Versioning và dữ liệu cũ.
- File bị từ chối nhưng chưa cleanup.
- Multipart uploads chưa complete.
- Bản sao, KMS, scan, request, log và data transfer.
~~~

Mô hình chỉ là ước lượng dung lượng; **không phải hóa đơn**. Với video, nhu cầu có thể tăng hàng chục hoặc hàng trăm lần. Cần sử dụng biểu phí OSS đúng region, storage class, request và traffic thực tế.

### 14.3. Các metric nên theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| Upload ticket issued/succeeded/expired | Tỷ lệ cấp ticket và hoàn tất |
| CORS OPTIONS failure | Lỗi preflight theo origin/method/header |
| OSS 403 by error code | Phân biệt signature, permission, expired token |
| Upload duration p50/p95/p99 | Trải nghiệm người dùng |
| Bytes uploaded / student / course | Dung lượng và quota |
| Multipart unfinished count/bytes | Dữ liệu/chi phí bỏ dở |
| Verification failures | File sai/thiếu, scan fail hoặc metadata không khớp |
| STS issue rate / errors | Ổn định và bảo mật endpoint cấp credential |
| OSS request/traffic/storage cost | Ngân sách và tăng trưởng |
| Backend CPU/bandwidth before/after | Giá trị thu được từ direct upload |

Không log **raw Authorization header, STS Security Token, AccessKey Secret hoặc signed URL query**. Với HTTP 403/500, lưu mã lỗi và `x-oss-request-id` khi khả dụng để tìm nguyên nhân.

## 15. Checklist bảo mật và vận hành

- [ ] OSS bucket private, không public-write; phân loại rõ file công khai và riêng tư.
- [ ] Frontend và OSS endpoint dùng HTTPS; hostname/certificate và region đúng.
- [ ] CORS Origin đúng scheme/domain/port, không dùng wildcard không cần thiết.
- [ ] CORS Allowed Methods, Allowed Headers và Exposed Headers đúng thực tế.
- [ ] Có kiểm tra OPTIONS preflight và PUT/POST riêng trong DevTools.
- [ ] Bật Vary: Origin khi dùng nhiều origins/wildcard và có cache trung gian.
- [ ] Endpoint cấp ticket/STS yêu cầu authentication, authorization và CSRF protection khi phù hợp.
- [ ] Browser không nhận AccessKey dài hạn; STS/token/signed URL ngắn hạn và được bảo vệ.
- [ ] RAM policy/session policy chỉ cho action và prefix cần thiết.
- [ ] Object key do server sinh, không cho user tùy ý chọn bucket hoặc prefix.
- [ ] Không tin file extension/MIME/size do client tự khai; có policy và kiểm tra server.
- [ ] Presigned PUT dùng raw bytes; Content-Type và signed headers đồng nhất.
- [ ] POST policy có expiration, prefix và content-length-range.
- [ ] Multipart có abort/cleanup, resume, retry có giới hạn và kiểm tra token expiry.
- [ ] Sau upload, backend HEAD/verify object trước khi READY.
- [ ] Có quét mã độc/kiểm duyệt khi xử lý tài liệu người dùng tải lên.
- [ ] Có quota/rate limiting/guardrail tránh lạm dụng làm tăng phí OSS.
- [ ] Có audit và người chịu trách nhiệm khi sửa CORS, role, policy, bucket settings.
- [ ] Có dashboard upload errors, request count, bandwidth, storage và chi phí.
- [ ] Có runbook rollback CORS và xử lý SignatureDoesNotMatch, AccessDenied, HTTP 5xx.

## 16. Câu hỏi ôn tập

1. Origin được xác định bởi những thành phần nào? Vì sao `app.example.com` và `api.example.com` là cross-origin?
2. Vì sao một browser upload PUT lên OSS thường gửi OPTIONS trước?
3. Có cần thêm OPTIONS vào OSS Allowed Methods không? Vì sao?
4. CORS có đủ để chặn một attacker dùng `curl` với credentials hợp lệ không?
5. Allowed Headers và Exposed Headers khác nhau ở điểm nào?
6. Khi nào cần bật Vary: Origin?
7. Presigned PUT URL khác POST policy form upload như thế nào?
8. Vì sao fetch PUT không nên dùng FormData?
9. Tại sao Content-Type khác lúc ký có thể gây SignatureDoesNotMatch?
10. POST policy có thể giới hạn file size theo điều kiện nào?
11. Vì sao STS Browser.js phù hợp với multipart/resumable upload hơn signed PUT đơn?
12. Temporary STS credentials có cần bảo vệ như secret không?
13. Vì sao backend phải sinh object key thay vì dùng nguyên filename do học viên gửi?
14. Nếu browser báo upload thành công, tại sao backend vẫn cần HEAD object/verify?
15. Vì sao ETag không luôn là MD5 của file nguyên vẹn?
16. Một upload multipart bị bỏ dở có ảnh hưởng chi phí không?
17. Nếu preflight thành công nhưng OSS trả 403, nên kiểm tra gì trước khi mở CORS?
18. Với bucket private, tại sao không nên dùng GET public URL để xác nhận object tồn tại?
19. Những chi phí nào có thể tăng dù dữ liệu không đi qua Spring Boot?
20. Bạn sẽ thiết kế upload video 3 GB cho học viên mạng chập chờn như thế nào?

**Gợi ý trả lời:** (1) Scheme/host/port; khác subdomain là khác origin. (2) PUT không thuộc simple method nên browser kiểm tra CORS trước. (3) Không; CORS Allowed Methods mô tả request thật, OSS xử lý preflight. (4) Không; CORS là chính sách browser, quyền API phụ thuộc credential/IAM. (5) Allowed kiểm soát request header khi preflight, Exposed cho JS đọc response header. (6) Khi có multi-origin/wildcard và cache trung gian. (7) PUT ký một thao tác/object; POST form ký policy và gửi form fields. (8) PUT cần raw file bytes. (9) Signed headers phải khớp. (10) content-length-range. (11) STS SDK ký nhiều requests/parts và resume. (12) Có, trong thời hạn sống vẫn có thể bị lạm dụng. (13) Chống ghi đè và vượt phạm vi quyền. (14) Client có thể giả mạo thành công hoặc metadata không đạt. (15) Multipart/encryption có ngữ nghĩa ETag khác. (16) Có, cần cleanup. (17) Kiểm tra method, ký URL, token, RAM/bucket policy và request ID. (18) Bucket private trả 403 kể cả object có tồn tại. (19) OSS requests, storage, egress, multipart, scan/KMS/logging. (20) STS role scope hẹp, Browser.js multipart/resume, giới hạn concurrency, refresh token và verify/cleanup.

## 17. Tài liệu Alibaba Cloud chính thức

Các thông số có thể thay đổi theo region, thời điểm và phiên bản SDK. Trước triển khai production, đối chiếu những tài liệu sau:

- [OSS: CORS](https://www.alibabacloud.com/help/en/oss/user-guide/configure-cross-origin-resource-sharing) — origin, allowed methods/headers, exposed headers, preflight, cache timeout và Vary: Origin; cập nhật 26/10/2026.
- [OSS: Upload files directly from a client](https://www.alibabacloud.com/help/en/oss/user-guide/uploading-objects-to-oss-directly-from-clients/) — cách chuyển byte từ client tới OSS, tránh relay qua server.
- [OSS Browser.js SDK: Authorizing access](https://www.alibabacloud.com/help/en/oss/developer-reference/authorize-access-6) — so sánh STS, POST policy và presigned URL; cập nhật 26/08/2026.
- [OSS: Server-side signing for direct upload](https://www.alibabacloud.com/help/en/oss/user-guide/obtain-signature-information-from-the-server-and-upload-data-to-oss) — triển khai POST policy và chữ ký server-side.
- [OSS: Form upload](https://www.alibabacloud.com/help/en/oss/user-guide/form-upload) — PostObject, giới hạn 5 GB và các điều kiện ký.
- [OSS: Use a presigned URL to handle object uploads](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — PutObject URL, expiry và ký request.
- [OSS: V4 signatures in presigned URLs](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls) — phương thức ký được khuyến nghị.
- [OSS: Multipart upload](https://www.alibabacloud.com/help/en/oss/user-guide/multipart-upload) — Initiate, UploadPart, Complete, retry và quản lý upload dang dở.
- [OSS: Browser.js SDK multipart upload](https://www.alibabacloud.com/help/en/oss/developer-reference/multipart-upload-11) — upload file lớn trực tiếp trong trình duyệt.
- [OSS: cors-options command](https://www.alibabacloud.com/help/en/oss/developer-reference/cors-options) — kiểm tra preflight và rule matching bằng công cụ OSS.

**Kết luận:** CORS là bước để **trình duyệt được phép gọi OSS từ một origin khác**; nó không cấp quyền ghi bucket. Thiết kế direct upload đúng phải kết hợp **RAM/STS hoặc chữ ký ngắn hạn**, **object key và policy giới hạn**, **quy trình xác minh server-side**, **bảo vệ dữ liệu riêng tư**, **khả năng retry/multipart** và **giám sát chi phí**. Khi thực hiện đầy đủ, Spring Boot chỉ xử lý điều phối và nghiệp vụ, còn OSS nhận trực tiếp dữ liệu lớn từ người dùng, giúp nền tảng Alibaba Cloud ổn định và mở rộng an toàn.
