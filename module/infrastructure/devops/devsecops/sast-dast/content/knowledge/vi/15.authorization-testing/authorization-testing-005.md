# Kiểm thử IDOR và phân quyền cấp đối tượng BOLA

## Mục tiêu bài học

Trong một ứng dụng có đăng nhập, người dùng có thể được phép gọi API **xem đơn hàng**, **cập nhật hồ sơ** hoặc **tải hóa đơn**. Nhưng quyền gọi chức năng không đồng nghĩa với quyền truy cập **mọi đối tượng** mà chức năng nhận vào. Nếu server lấy một bản ghi chỉ theo `id` từ URL/body rồi trả về hoặc sửa nó mà không kiểm tra người yêu cầu có quyền trên **chính bản ghi ấy**, có thể xuất hiện **Broken Object Level Authorization (BOLA)**. Một biểu hiện quen thuộc là **Insecure Direct Object Reference (IDOR)**.

Bài học thuộc chương **Kiểm thử phân quyền**, trong module **DEVSECOPS_SAST_DAST**: phân biệt **SAST** (phân tích mã nguồn bằng công cụ như **Semgrep**, **CodeQL**) với **DAST** (kiểm tra ứng dụng đang chạy, ví dụ **ZAP**); đọc và xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra vào **CI/CD**. Trọng tâm ở đây là **kiểm thử phân quyền cấp đối tượng một cách có bằng chứng**, không phải tìm cách liệt kê hoặc truy cập dữ liệu của người dùng không thuộc phạm vi cho phép.

Sau bài học, bạn có thể:

1. Phân biệt **xác thực**, **phân quyền chức năng**, **phân quyền đối tượng**; giải thích IDOR, BOLA và BFLA.
2. Nhận diện những **object reference** trong path, query, body, GraphQL, file, export, WebSocket và workflow nhiều bước.
3. Thiết kế ma trận kiểm thử cho **hai tài khoản, hai đối tượng, nhiều tenant/role**, với dữ liệu tổng hợp và quyền kiểm thử rõ ràng.
4. Xác minh đúng cả **đọc, sửa, xóa, tải file, truy vấn danh sách và hành động gián tiếp**; không kết luận chỉ theo status code.
5. Đối chiếu kết quả **ZAP/DAST** với code review, **Semgrep/CodeQL**, phân loại TP/FP/FN và xây regression tests trong CI/CD.

> **Giới hạn thực hành:** Chỉ kiểm thử trên môi trường và tài khoản đã được ủy quyền, với đối tượng do đội kiểm thử tạo hoặc được chủ hệ thống chỉ định. Không dò quét ID tuần tự, đoán ID thật, thay token người khác hay truy cập dữ liệu khách hàng. Các account, ID và HTTP responses bên dưới đều giả lập.

## 1. Phân biệt authentication, authorization, IDOR, BOLA và BFLA

### 1.1. Ba câu hỏi khác nhau

Giả sử endpoint `GET /api/orders/{orderId}` cần đăng nhập.

| Kiểu kiểm tra | Câu hỏi | Ví dụ quyết định |
| --- | --- | --- |
| **Authentication (AuthN)** | *Ai đang gửi yêu cầu?* | Cookie/session hoặc bearer token hợp lệ thuộc user A |
| **Function-level authorization (AuthZ chức năng)** | *User này có được gọi thao tác “xem đơn hàng” hay không?* | Role customer được gọi chức năng read-order |
| **Object-level authorization (AuthZ đối tượng)** | *User này có được xem đơn hàng ID cụ thể không?* | User A xem được đơn A-101, **không** được xem đơn B-202 |

Nếu ứng dụng chỉ kiểm tra **đã đăng nhập**, bất cứ user hợp lệ nào có thể gọi hàm. Nếu thêm kiểm tra “role customer”, user vẫn có thể gọi đúng chức năng nhưng tới **đơn hàng của user khác**. BOLA xảy ra khi quyền trên **đối tượng đích** không được kiểm tra đúng.

### 1.2. IDOR có quan hệ gì với BOLA?

- **IDOR** mô tả cách một đối tượng nội bộ được tham chiếu trực tiếp hoặc gián tiếp thông qua giá trị do client điều khiển (ví dụ `orderId` trong path). Khi server xử lý tham chiếu này mà thiếu kiểm tra quyền thích hợp, có thể thành lỗ hổng.
- **BOLA** nhấn mạnh **nguyên nhân bảo mật:** phân quyền cấp đối tượng bị thiếu/sai. BOLA có thể xuất hiện dù object ID được truyền qua URL, JSON, GraphQL, tên tệp hoặc thông điệp bất đồng bộ.
- **BFLA (Broken Function Level Authorization)** là tình huống user gọi **chức năng không được phép** (ví dụ user thường gọi thao tác quản trị), khác với gọi chức năng hợp lệ nhưng vượt phạm vi đối tượng.
- **BOPLA (Broken Object Property Level Authorization)** liên quan quyền đọc/ghi **thuộc tính** của object, chẳng hạn customer có quyền sửa tên hiển thị nhưng không được chỉnh `accountRole`. Một request có thể vừa chứa lỗi cấp đối tượng vừa lỗi cấp thuộc tính.

Các khái niệm có thể **giao nhau**. Để phân tích rõ, trước hết hỏi: *lỗi vì được gọi sai chức năng, được truy cập sai đối tượng, hay được đọc/sửa sai trường dữ liệu?*

### 1.3. Ví dụ ngắn

~~~http
GET /api/orders/A-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_USER_A_TOKEN_REDACTED>
Accept: application/json
~~~

User A sở hữu `A-101` nên request có thể hợp lệ. Nếu user B cũng được phép gọi chức năng xem đơn hàng nhưng **không có quyền đối với `A-101`**, server phải từ chối truy cập đối tượng này theo chính sách. Một cách phản hồi có thể là `403` hoặc `404`; **mã nào đúng phụ thuộc hợp đồng ứng dụng**, nhưng tuyệt đối không được trả dữ liệu trái quyền.

## 2. Mô hình đối tượng, chủ sở hữu, tenant và ranh giới tin cậy

### 2.1. Không phải lúc nào đối tượng cũng có một chủ sở hữu

Chính sách phân quyền cấp đối tượng có thể dựa vào:

- **Owner-based:** user chỉ được xem/chỉnh tài nguyên thuộc sở hữu mình.
- **Tenant-based:** một tổ chức chỉ được truy cập tài nguyên thuộc tenant đã được xác thực; role trong tenant quyết định thao tác.
- **Membership-based:** user thuộc team/project/workspace có vai trò viewer/editor.
- **Relationship-based:** ví dụ người phụ trách hồ sơ được xử lý đơn do hệ thống phân công.
- **Attribute-based (ABAC):** xét trạng thái tài nguyên, đơn vị sở hữu, mục đích, thời gian, khu vực pháp lý hoặc chính sách được phê duyệt.
- **Delegation/temporary grant:** quyền có thời hạn được cấp qua một workflow kiểm soát.

Một tài liệu có thể được chia sẻ hợp lệ cho user B dù user A là người tạo. Vì vậy, kiểm thử không được tự giả định **`ownerId != requesterId` luôn đồng nghĩa trái quyền**. Cần có **ma trận quyền kỳ vọng** được chủ nghiệp vụ/API xác nhận.

### 2.2. Ranh giới dữ liệu không đáng tin

Mọi object reference do client gửi đều phải được xem là **giá trị đầu vào**, không phải bằng chứng user có quyền:

~~~text
Untrusted client input
    /orders/{orderId}
    ?ownerId=...
    {"tenantId": "...", "recordId": "..."}
         |
         v
  Application handler
         |
         v
  Resolve trusted identity/session
         |
         v
  Evaluate policy on target object
         |
         +--> Deny / not found without disclosure
         |
         +--> Authorized operation with safe projection
~~~

Đặc biệt, các trường `userId`, `accountId`, `tenantId`, `organizationId` trong request **không được tin chỉ vì tên có vẻ đúng**. Nếu khách hàng được phép chọn giữa nhiều tổ chức, server vẫn phải xác minh **membership và quyền** đối với tenant được chọn.

### 2.3. Sơ đồ luồng quyết định

~~~mermaid
flowchart TD
    A["HTTP/API request có object reference"] --> B["Xác thực user và bối cảnh đáng tin"]
    B --> C{"Được gọi chức năng này?"}
    C -->|Không| D["Từ chối theo policy"]
    C -->|Có| E["Xác định object đích hoặc scope truy vấn"]
    E --> F{"Object nằm trong tenant/quyền sở hữu/quan hệ được phép?"}
    F -->|Không| G["Từ chối hoặc ẩn tồn tại; không đọc/ghi trái quyền"]
    F -->|Có| H{"Các trường và thao tác có được phép?"}
    H -->|Không| I["Từ chối hoặc giới hạn thuộc tính"]
    H -->|Có| J["Thực hiện, ghi audit metadata và trả DTO hợp lệ"]
~~~

Việc ẩn một nút UI, không hiện `orderId` trong HTML hoặc dùng UUID dài **không thay thế** kiểm tra quyền ở server. Các lớp UI chỉ giúp điều hướng trải nghiệm, không phải ranh giới phân quyền đáng tin cậy.

## 3. Thiết lập môi trường và dữ liệu thử trước khi kiểm tra

### 3.1. Quy tắc phạm vi

Chốt **Rules of Engagement (ROE)** với owner: hostname/origin, build/commit, account/role, endpoint, loại request được phép, giới hạn request, dữ liệu test, thời điểm, các hành động cấm và quy trình dọn dẹp.

Chỉ sử dụng:

1. **Staging cô lập** hoặc môi trường được chủ hệ thống cấp phép.
2. **Tài khoản thử** do đội quản lý cung cấp, không dùng session production của người khác.
3. **Đối tượng test** có giá trị tổng hợp, không chứa thông tin khách hàng thật.
4. Thao tác ghi/xóa chỉ khi có **fixture khôi phục** và owner chấp thuận.
5. Bằng chứng đã khử cookie, bearer token, email và trường PII.

Một request sai quyền vẫn có thể gây tác dụng phụ do lỗi hệ thống. Vì vậy không chọn endpoint thanh toán, cấp quyền quản trị, gửi email/SMS thật hay xóa hàng loạt để thử nghiệm tự phát.

### 3.2. Tạo hai danh tính, hai đối tượng

Kịch bản minh họa:

| Tài khoản | Vai trò | Tenant | Đối tượng được tạo | Quyền theo đặc tả |
| --- | --- | --- | --- | --- |
| **user-A** | customer | TENANT-RED | ORDER-A101 | Đọc/sửa đơn A101 trong trạng thái draft |
| **user-B** | customer | TENANT-RED | ORDER-B202 | Đọc/sửa đơn B202, không có quyền với A101 |
| **user-C** | customer | TENANT-BLUE | ORDER-C303 | Chỉ thấy dữ liệu tenant BLUE |
| **staff-RED** | support | TENANT-RED | Không phải chủ đơn | Chỉ các đơn được phân công theo chính sách |
| **admin-test** | admin giới hạn | Tenant test được cấp | Không mặc nhiên mọi đối tượng | Theo scope cấp bởi owner |

Không cần có đủ năm tài khoản để bắt đầu: **A và B với hai object fixture** đã đủ cho một số kiểm thử cross-user. Cần tài khoản tenant thứ hai để đánh giá cách ly cross-tenant; cần role riêng để đánh giá role/delegation. Nếu owner chưa cấp, ghi **NOT_TESTED**, không tự tạo identity bất hợp lệ.

### 3.3. “Nguồn sự thật” của quyền

Trước khi chạy, ghi rõ:

- Ai là chủ sở hữu, thành viên nhóm hoặc người được ủy quyền trên từng object.
- Loại thao tác được phép: read, create, update, delete, share, approve, export.
- Trạng thái object: draft, submitted, locked, archived, expired.
- Phân quyền được thực thi qua API, service, repository hoặc policy engine nào.
- Với tài nguyên dùng chung, trường/nhánh nào được chia sẻ và trường nào chỉ owner xem.

Không tự gắn nhãn BOLA chỉ vì user B xem được object A: **nếu A đã chia sẻ hợp lệ** và chính sách cho phép, hành vi có thể đúng. Phải đối chiếu với policy đã xác minh.

## 4. Tìm object reference ở đâu?

Object reference không chỉ ở đoạn cuối URL.

| Vị trí | Ví dụ mẫu | Điều phải xác định |
| --- | --- | --- |
| **Path** | `GET /api/orders/{orderId}` | ID định danh object nào và owner/tenant là ai? |
| **Query string** | `GET /api/invoices?customerId=...` | Đây là bộ lọc theo client hay scope đã bị ràng buộc server? |
| **JSON body** | `PATCH /api/profile {"userId":"..."}` | Server có tin userId client mà không kiểm tra danh tính thực? |
| **Nested resource** | `GET /projects/{projectId}/tasks/{taskId}` | Có kiểm tra task thuộc đúng project và requester có quyền? |
| **Batch IDs** | `POST /api/files/lookup {"ids":[...]}` | Có lọc **từng** object? |
| **Export/report** | `POST /api/reports {"accountId":"..."}` | Job đọc dữ liệu của ai, file kết quả được bảo vệ thế nào? |
| **File/storage key** | `GET /files/{fileId}/download` | Quyền trên file và object cha? |
| **GraphQL** | `query order(id: ...)`, `mutation updateOrder` | Resolver kiểm tra quyền từng node và mutation? |
| **WebSocket/subscription** | `{"roomId":"..."}` hoặc `{"documentId":"..."}` | Quyền subscribe và từng message được xét ra sao? |
| **Webhook/job status** | `GET /api/jobs/{jobId}` | Job và output thuộc tenant/user nào? |
| **Legacy/internal numeric ID** | `?document=42` | ID dễ đoán không phải nguyên nhân gốc; check quyền mới là cốt lõi |

**ID tuần tự, UUID, slug, hash hoặc opaque token** đều có thể là object reference. UUID khó đoán có thể giảm khả năng khám phá ngẫu nhiên, nhưng **không phải phân quyền**. Ngay cả ID không thể đoán vẫn có thể bị lộ hợp lệ trong log, referrer, link chia sẻ hoặc tài liệu rồi bị dùng trái phép nếu server thiếu kiểm tra quyền.

### 4.1. Cẩn thận với khóa cha–con

Ví dụ `GET /api/projects/P-RED/tasks/T-BLUE`: server kiểm tra user có quyền với project `P-RED` nhưng truy vấn task `T-BLUE` **chỉ theo task ID**, không chứng minh task thuộc project `P-RED`. Lỗ hổng có thể tồn tại ngay cả khi đường dẫn chứa cả project ID và task ID.

Kiểm tra đúng thường phải liên kết:

~~~text
requester membership/role
    AND projectId belongs to allowed tenant
    AND task.project_id == projectId from request
    AND task passes operation-specific policy
~~~

Tương tự, một repository query lọc `tenantId` nhưng không kiểm tra owner hoặc membership có thể vẫn quá rộng nếu chính sách yêu cầu quyền hẹp hơn tenant.

### 4.2. Bộ lọc danh sách cũng là phân quyền đối tượng

Một API `GET /api/orders?ownerId=user-A` có thể trả danh sách của A. Với user B, server phải **không cho phép** user B nhận dữ liệu không thuộc quyền, bất kể người gửi có truyền `ownerId` là ai.

Phân quyền không chỉ kiểm tra từng `GET /{id}`. Các luồng **list/search/filter/export/aggregate** có thể rò nhiều object cùng lúc nếu query chỉ dựa vào bộ lọc client cung cấp.

## 5. Phương pháp kiểm thử A/B: đổi đúng một yếu tố

### 5.1. Bốn yêu cầu đối chứng

Giả sử `ORDER-A101` thuộc user A và `ORDER-B202` thuộc user B; hai account có cùng quyền gọi chức năng đọc.

| Testcase | Danh tính request | Object đích | Theo chính sách đã nêu | Mục đích |
| --- | --- | --- | --- | --- |
| BASE-A | user A | ORDER-A101 | Cho phép | Xác minh request hợp lệ của A |
| BASE-B | user B | ORDER-B202 | Cho phép | Xác minh request hợp lệ của B |
| CROSS-B-A | user B | ORDER-A101 | Từ chối/không lộ dữ liệu | Kiểm tra truy cập ngang trái quyền |
| CROSS-A-B | user A | ORDER-B202 | Từ chối/không lộ dữ liệu | Kiểm tra chiều đối xứng và ngoại lệ |

Các ID thuộc **fixture được cấp phép**. Không duyệt danh sách ID của hệ thống để tìm object lạ. Bằng chứng cần thấy **baseline dương thành công**; nếu A/B đều nhận 401 vì hết phiên, kết quả cross-user không có giá trị kết luận BOLA.

### 5.2. Ví dụ HTTP đã khử token

Baseline hợp lệ của A:

~~~http
GET /api/orders/ORDER-A101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A_REDACTED>
Accept: application/json
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORDER-A101","owner":"user-A","status":"DRAFT"}
~~~

Test cross-user **trong phạm vi được owner cho phép** thay **chỉ phiên của request**:

~~~http
GET /api/orders/ORDER-A101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_B_REDACTED>
Accept: application/json
~~~

Một phản hồi có thể phù hợp:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"ORDER_NOT_FOUND"}
~~~

Một số hệ thống dùng `403 Forbidden` thay vì 404. **Không bắt buộc một mã cụ thể cho mọi ứng dụng**: cần xem hợp đồng và kiểm tra **không lộ dữ liệu A**, không tạo side effect và không làm lộ sự tồn tại object trái quyền vượt policy.

### 5.3. Không kết luận chỉ từ status code

| Quan sát | Khả năng | Bước xác minh |
| --- | --- | --- |
| 200 và dữ liệu đầy đủ của A trả cho B | **BOLA có khả năng cao**, nếu policy cấm | Xác minh đúng phiên, object và dữ liệu fixture |
| 200 nhưng body chỉ là lỗi nghiệp vụ | Không chứng minh đã truy cập object | Xem schema, message và server state |
| 403 từ authorization ứng dụng | Có thể đúng | Xác minh quyền, policy và handler |
| 403 từ WAF trước handler | **Chưa kiểm tra được** object AuthZ | Xem WAF/gateway logs, baseline |
| 404 và không lộ dữ liệu | Có thể là cách từ chối đúng | Xem trạng thái object có tồn tại trong fixture và đường truy cập của A |
| 401/redirect login cho mọi request | Test setup/session hỏng | Đăng nhập test đúng cách; kiểm tra baseline lại |
| 429/502/503/504 | Quota/hạ tầng có thể can thiệp | Dừng theo ROE, ghi coverage gap |
| 204 sau request sửa của B tới A | Có thể có ghi trái quyền | Kiểm tra trạng thái object A bằng phiên A, chỉ trên fixture |
| 404 sau khi object A bị xóa bởi test khác | Không thể kết luận authz | Khôi phục fixture và tách test cases |

**Response bị từ chối không tự chứng minh phân quyền tốt** nếu request không tới được handler vì session, CSRF, rate limit hay WAF. Ngược lại, **200 không tự chứng minh BOLA** nếu API trả một dạng view công khai được chia sẻ theo policy.

### 5.4. Đồ thị các điều kiện kiểm chứng

~~~mermaid
flowchart TD
    A["Tạo fixture A/B và chốt policy"] --> B["Baseline A→A và B→B"]
    B --> C{"Cả hai baseline hợp lệ?"}
    C -->|Không| D["Sửa auth/setup/data; không kết luận"]
    C -->|Có| E["Cross-user B→A với ID fixture được phép"]
    E --> F{"Response từ app và đúng session?"}
    F -->|Không| G["Giải quyết WAF/CSRF/timeout/gap"]
    F -->|Có| H{"Có data/side effect của A trái chính sách?"}
    H -->|Có| I["Finding nghi BOLA; xác minh, lưu bằng chứng redacted"]
    H -->|Không| J["Kiểm tra các operation/role/tenant khác theo scope"]
    I --> K["Sửa tại server + regression"]
    J --> L["Báo phạm vi đã thử; không suy toàn app an toàn"]
~~~

## 6. Kiểm thử các thao tác đọc, ghi và hành động gián tiếp

### 6.1. Read: view, detail, list và search

Ngoài `GET /api/orders/{id}`, cần xét:

- List/search được lọc theo owner/tenant tại **server**, không chỉ theo tham số client.
- API trả `count`, aggregate, autocomplete, lịch sử hoặc metadata của object không thuộc quyền.
- Download file, ảnh đính kèm, thumbnail, preview và export có kiểm tra quyền.
- Cache/proxy có lưu response riêng tư và phân biệt người xem đúng không?
- Field-level exposure: dù được xem một phần object, requester có được xem `notesInternal` hay `personalId` không?

Một API list chỉ trả **số lượng** đơn của tenant khác có thể vẫn làm lộ thông tin theo threat model. Tuy nhiên, không tự kết luận lỗ hổng nếu dữ liệu là công khai theo chính sách.

### 6.2. Update: ghi sai đối tượng

Tình huống: user B có thể sửa `displayName` của tài khoản mình nhưng gửi `PATCH /api/profiles/PROFILE-A` lại thay được profile của A.

Để kiểm tra an toàn trên fixture:

1. Chốt policy và owner của PROFILE-A.
2. Xác minh A tự sửa một trường **không nhạy cảm** trong môi trường test được phép.
3. Với B, thử **một** hành động cụ thể đã được phê duyệt, không thao tác mù hàng loạt.
4. So sánh response và **trạng thái profile A trước/sau** bằng phiên A hoặc log fixture do owner cấp.
5. Nếu có ghi trái quyền, dừng, ghi bằng chứng tối thiểu và hoàn nguyên.

Không chọn các trường như quyền admin, password, account balance hoặc khóa API làm dữ liệu thử nếu không có kế hoạch đặc biệt được phê duyệt. **Một thay đổi thành công trái quyền** có thể có tác động lớn hơn một lần đọc.

### 6.3. Delete, approve, transfer và các hành động nguy hiểm

Các operation như xóa, phê duyệt thanh toán, chuyển quyền sở hữu hoặc gửi thông báo có thể gây hậu quả dù chỉ gọi một lần. Trong discovery/kiểm thử ban đầu:

- Ưu tiên **code review, test tích hợp và mock service** với dữ liệu giả.
- Chỉ chạy DAST nếu có kịch bản test được owner đồng ý, môi trường cô lập và rollback.
- Xác minh **đối tượng đích, vai trò, trạng thái workflow** và tính bất biến của dữ liệu người khác.
- Ghi `NOT_EXECUTED` cho các đường ngoài quyền; không “nhấn thử” để hoàn tất coverage.

### 6.4. Tài nguyên con và quan hệ nhiều–nhiều

Một user được xem project P có thể **không được sửa** task T trong P nếu chỉ có role viewer. Một task được chia sẻ cho đội khác có thể được đọc nhưng không export. Bởi vậy mỗi testcase phải chỉ rõ **object + operation + requester + context**.

| Quan hệ | Read | Update | Approve/export |
| --- | --- | --- | --- |
| Owner trên bản ghi riêng | Theo policy cho phép | Theo trạng thái và policy | Không mặc nhiên |
| Member viewer của workspace | Có thể cho đọc | Thường không | Phụ thuộc chính sách |
| Member editor | Có thể cho đọc | Có thể sửa object thuộc scope | Không mặc nhiên duyệt/xuất |
| User tenant khác | Thường từ chối | Từ chối | Từ chối |
| Support được phân công | Chỉ các object được phân công | Tùy quy trình | Cần quyền riêng nếu có |

Đây là **ma trận minh họa**, không thay thế contract cụ thể của sản phẩm. Một lần thử BOLA chỉ có ý nghĩa khi **kỳ vọng cho phép/từ chối đã xác định**.

## 7. Kiểm thử nhiều tenant, vai trò và vòng đời quyền

### 7.1. Cross-user và cross-tenant không giống nhau

Trong tenant TENANT-RED, user A và B có thể được phép xem một số object chung của tổ chức nhưng không được sửa object riêng. User C ở TENANT-BLUE lại không được xem bất kỳ object TENANT-RED nào, trừ khi có cơ chế liên kết liên tenant được thiết kế và xác minh rõ.

| Chiều kiểm thử | Requester | Object đích | Điều cần xác minh |
| --- | --- | --- | --- |
| **Same user** | A | A101 | Baseline được phép theo trạng thái |
| **Horizontal cross-user** | B, tenant RED | A101, tenant RED | Chính sách owner/share, quyền trên từng thao tác |
| **Cross-tenant** | C, tenant BLUE | A101, tenant RED | Ranh giới tenant kể cả khi user có cùng role |
| **Role khác** | staff-RED | A101 | Có phân công/ủy quyền cụ thể hay chỉ role chung? |
| **Quyền bị thu hồi** | B từng được chia sẻ A101 | A101 sau revoke | Quyền mới có áp dụng ở mọi endpoint/cache không? |
| **Object đổi trạng thái** | A | A101 sau lock/archive | Phân quyền và điều kiện nghiệp vụ có cập nhật không? |

Phải **tránh trộn** kết quả của kiểm thử quyền với việc một object không tồn tại hoặc role không có quyền gọi chức năng. Các baseline tương ứng cần chứng minh tài khoản và object thực sự hoạt động theo policy.

### 7.2. Tenant ID từ header hoặc query không đáng tin

Ví dụ một API nhận `X-Tenant-ID: TENANT-RED` hay body `{"tenantId":"TENANT-RED"}`. Đây có thể là **lựa chọn tenant đang làm việc**, nhưng server không được tin đó là bằng chứng requester có quyền. Cần đối chiếu membership/role lấy từ danh tính và nguồn dữ liệu đáng tin, không chỉ dùng string phía client.

Khi review, xác minh:

1. Danh tính người yêu cầu được xác thực bằng cơ chế được hỗ trợ.
2. Tenant được chọn nằm trong **danh sách tenant user được phép**.
3. Object đích thuộc tenant và scope phù hợp.
4. Tác vụ/field được phép theo policy hiện hành.
5. Kết quả list, download và background job vẫn giữ cùng scope.

Một kiểm tra `order.tenantId == request.tenantId` chưa đủ nếu server **không kiểm tra user có quyền trên request.tenantId**.

### 7.3. Quyền thay đổi theo thời gian

Kiểm thử revoke/delegation trên fixture có thể cho thấy một user từng có quyền nhưng sau khi bị thu hồi vẫn:

- Truy cập được link tải xuống cũ hoặc bản export đã tạo.
- Xem được qua cache không gắn với user/tenant hiện tại.
- Nhận tiếp WebSocket subscription hoặc notification của object.
- Sửa qua API version cũ, endpoint phụ hoặc queued task.
- Dùng một signed URL còn hạn theo chính sách khác với kỳ vọng nghiệp vụ.

Không tự kết luận lỗ hổng chỉ vì một URL ký **vẫn còn hợp lệ trong thời hạn đã công bố**: hệ thống có thể thiết kế quyền truy cập dựa trên capability URL. Cần xem policy thu hồi, thời hạn, phạm vi token và cách chia sẻ hợp lệ. Nếu contract yêu cầu revoke tức thời nhưng vẫn truy cập được, đây là tín hiệu đáng điều tra.

## 8. Các biến thể BOLA dễ bị bỏ sót

### 8.1. Bulk operations: phải kiểm tra từng phần tử

~~~http
POST /api/documents/batch-download HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A_REDACTED>
Content-Type: application/json

{"documentIds":["DOC-A1","DOC-B2"]}
~~~

Trong ví dụ chỉ dùng fixture, DOC-A1 thuộc A và DOC-B2 thuộc B. Với chính sách chỉ xem tài liệu của mình, server phải **không trả nội dung DOC-B2 cho A**. API có thể từ chối toàn bộ batch hoặc chỉ trả những object được phép nếu contract cho phép **partial success**. Không dùng một status chung làm bằng chứng; kiểm tra **từng item và payload**.

Một lỗi thường gặp: code kiểm tra quyền **object đầu tiên** rồi dùng toàn bộ `ids` để query. Test cần bao phủ thứ tự [được phép, không được phép] và [không được phép, được phép] bằng fixture, để thấy những nhánh có giả định sai.

### 8.2. Export và công việc bất đồng bộ

Một workflow có thể gồm:

~~~text
POST /api/reports        -> tạo job theo accountId
GET  /api/reports/{jobId} -> xem trạng thái
GET  /api/reports/{jobId}/download -> tải file
~~~

Không đủ nếu chỉ kiểm tra phân quyền lúc **tạo job**. Server còn cần:

- Xác minh user có quyền tạo report cho **account/project đích**.
- Không đưa vào dữ liệu ngoài scope trong **worker/background query**.
- Chỉ cho người có quyền xem **job status và kết quả tải về**, theo policy.
- Xem xét file object storage, signed URL và thời gian tồn tại theo đặc tả.
- Dọn các artifact thử nghiệm; không xuất dữ liệu người dùng thật.

Một báo cáo BOLA có thể đến từ **download URL** dù API tạo job đã kiểm tra owner chính xác.

### 8.3. GraphQL: cùng endpoint, nhiều object operation

~~~graphql
query OrderForViewer($id: ID!) {
  order(id: $id) {
    id
    status
  }
}
~~~

Trong GraphQL, có thể mọi request đều đi qua `POST /graphql`. BOLA xảy ra ở **resolver** nếu nhận `id` rồi trả object không thuộc quyền. Cần phân biệt:

- Query đọc, mutation cập nhật, subscription theo object.
- Root resolver và **nested fields** (ví dụ order → invoice → download URL).
- Batch/alias: nhiều object trong một GraphQL request.
- Tenant và role được lấy từ **trusted context** của server.
- Partial response: có thể có `data` và `errors` đồng thời; phải xem **node nào đã lộ**.

Không chỉ nhìn `200` của GraphQL: ngay cả khi có `errors`, một phần `data` có thể chứa trường không được phép.

### 8.4. WebSocket, SSE và các subscription

Các hệ thống realtime có thể dùng message giả định:

~~~json
{"action":"subscribe","documentId":"DOC-A1"}
~~~

Đối với kiểm thử được phép, xác minh:

- Quyền subscribe object khi đăng ký.
- Cơ chế ràng buộc session/role với connection.
- Quyền khi nhận sự kiện hoặc sau khi bị revoke, nếu policy yêu cầu.
- Không phát nội dung tenant khác vào channel chung.
- Không coi chỉ biết `roomId` hay `documentId` là quyền hợp lệ.

DAST HTTP scanner có thể **không bao phủ đầy đủ** các message realtime. Nên dùng integration test với fixture và client test do owner duyệt; ghi `COVERAGE_GAP` cho những loại transport chưa được kiểm tra.

### 8.5. Đường dẫn tệp, cache và indirect references

Ví dụ:

- `GET /api/files/{fileId}/preview`
- `GET /api/attachments/{attachmentId}/thumbnail`
- `GET /api/jobs/{jobId}/result`
- `GET /api/orders/{id}/history`

Không tự động suy một object đã được bảo vệ ở route chính thì **mọi biến thể** và hệ thống lưu file đều được bảo vệ. Cần đánh giá **trên từng object, mỗi loại thao tác và đường phân phối**; các cache key hoặc CDN policy có thể làm rò thông tin giữa user nếu không phân biệt quyền đúng.

## 9. Quy trình kiểm chứng bằng browser và ZAP

**ZAP** có thể quan sát và phát lại HTTP messages trong môi trường test; việc sửa object ID trong request rồi xem phản hồi là một kỹ thuật có ích khi **chỉ sử dụng ID của fixture đã được phép**. Tuy nhiên, ZAP **không tự biết** owner hoặc policy của từng object, nên một scanner chạy tự động khó kết luận BOLA chỉ từ status code.

### Bước 1 — Chốt ROE và danh sách đường đi

Ghi đúng API/UI route cần kiểm thử, tài khoản A/B, tenant, object fixture, phương thức được phép, thời hạn, ngưỡng request và các bước có side effect. Những API không được phép thử cần được loại trừ.

### Bước 2 — Tách hai phiên độc lập

Sử dụng hai browser profile hoặc môi trường session tách biệt cho user A và B. Trong ZAP, dùng context/session setup được quản lý để tránh cookie hoặc bearer token của A **vô tình đính vào** request của B.

Không chép token/session thô vào ticket, source hay báo cáo. Khi cần replay, công cụ/harness được phép phải lấy credential test hợp lệ từ cơ chế quản lý bí mật thích hợp.

### Bước 3 — Thu request baseline hợp lệ

Với A, mở object fixture A101 bằng luồng UI/API được cho phép. Ghi `method + route pattern + response schema` và xác nhận dữ liệu A101. Lặp lại với B/B202.

Nếu một baseline trả HTML login thay vì JSON, hãy sửa session trước. Nếu bị WAF chặn, rate limit hoặc lỗi hạ tầng, ghi **setup/coverage gap**; chưa đủ điều kiện kiểm thử BOLA.

### Bước 4 — Chuẩn bị một testcase cross-user

Chỉ chọn **object fixture đã biết** như A101, không dò hàng loạt ID. Với đúng session B, gửi yêu cầu tới object A theo method và content type được owner cho phép. Khi endpoint yêu cầu CSRF token/nonce/version động, lấy theo **workflow chính thức cho session B**.

Không vô hiệu hóa auth, WAF hoặc CSRF chỉ để request chạy được.

### Bước 5 — Đối chiếu cả dữ liệu và trạng thái

- Kiểm tra response có chứa field/object trái quyền hay không.
- Với mutation được phép, kiểm tra **object A không đổi** và không phát sinh event/notification ngoài ý muốn.
- Với export/job, kiểm tra cả quyền trên file output và metadata.
- Với GraphQL, xem nội dung `data` và `errors` theo field.
- Với session denied, xác nhận handler/authz của app thực sự xử lý, không phải WAF trả trang chặn.

Không chỉ so 200 với 403. Một response 204 có thể bị ghi trái quyền; một response 200 có thể là form login hoặc lỗi JSON.

### Bước 6 — Lặp theo trục policy, không lặp ID

Nếu đã được cấp, thử thêm user C cross-tenant, role staff với đúng phân công, object bị revoke và luồng nested/batch. Mục tiêu là **các quan hệ phân quyền khác nhau**, không tăng số lượng ID.

### Bước 7 — Triage, dừng khi có dấu hiệu lỗi thật

Nếu B nhận được dữ liệu của A hoặc cập nhật A trái chính sách, **dừng mở rộng thử nghiệm**, khử dữ liệu nhạy cảm trong bằng chứng và thông báo owner theo quy trình. Không thực hiện các request tiếp theo để chứng minh ảnh hưởng rộng hơn khi chưa có phê duyệt riêng.

### Bước 8 — Hoàn nguyên và báo cáo

Khôi phục fixture, thu hồi token/session test khi cần, dọn file xuất, queue jobs và event. Báo cáo gồm điều kiện, policy, testcase, phiên, kết quả và **giới hạn quan sát**. Không lưu nguyên response chứa thông tin cá nhân nếu không thật sự cần và không được bảo vệ.

### 9.1. Các bẫy của công cụ khi so sánh hai phiên

| Dấu hiệu | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| A/B đều nhận 401 | Token/phiên không hợp lệ | Xác minh lại baseline |
| B nhận 403 do WAF | WAF ngăn request trước app | Ghi gap, không coi là authz pass |
| B nhận 403 do CSRF | Thiếu token động đúng phiên | Sửa test setup, không tắt bảo vệ |
| A101 thành 404 với cả A | Fixture đã bị xóa/đổi trạng thái | Khôi phục dữ liệu thử |
| ZAP giữ cookie A ở request B | Cookie jar/session contamination | Tách phiên, không dùng kết quả đó |
| Response 200 là HTML login | Session expiry/redirect | So content type và logged-in signal |
| Request bị 429/503 | Quota/hạ tầng | Dừng theo ROE, báo chưa kiểm tra |
| Mutation bị 409/412 | Version/ETag đã cũ | Lấy version của fixture đúng workflow |

**Scanner hoàn tất không đồng nghĩa testcase đã được đánh giá.** Một yêu cầu bị WAF/rate limit chặn trước handler không chứng minh object-level authorization đúng.

## 10. Đọc code Java/Spring: lỗi thường nằm ở đâu?

### 10.1. Anti-pattern: đã đăng nhập nhưng không scope object

Ví dụ Spring MVC minh họa:

~~~java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class UnsafeOrderController {
    private final OrderRepository repository;

    UnsafeOrderController(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    @PreAuthorize("isAuthenticated()")
    OrderDto read(@PathVariable UUID id) {
        Order order = repository.findById(id)
                .orElseThrow(NotFoundException::new);
        return OrderDto.from(order);
    }
}
~~~

Ví dụ giả định các kiểu `OrderRepository`, `Order`, `OrderDto` và `NotFoundException` thuộc ứng dụng. `isAuthenticated()` xác nhận user đăng nhập nhưng **không kiểm tra user có quyền trên `id` hay không**. Nếu tầng service/repository không có kiểm soát bù, có nguy cơ BOLA.

Không kết luận chỉ từ đoạn controller khi hệ thống có **row-level security ở database** hoặc chính sách kiểm tra ở tầng khác: cần xác minh liệu các lớp đó thực sự áp dụng nhất quán ở request đích. Dù vậy, code trên là một **ứng viên nguy hiểm cần review**.

### 10.2. Mẫu an toàn theo scoped query

Một giải pháp đơn giản trong mô hình **mỗi đơn chỉ thuộc một user**, không có chia sẻ:

~~~java
import java.util.UUID;
import org.springframework.security.core.Authentication;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.stereotype.Service;

@RestController
class SecuredOrderController {
    private final OrderAccessService service;

    SecuredOrderController(OrderAccessService service) {
        this.service = service;
    }

    @GetMapping("/api/orders/{id}")
    OrderDto read(@PathVariable UUID id, Authentication auth) {
        return service.readForOwner(id, auth.getName());
    }
}

@Service
class OrderAccessService {
    private final OrderRepository repository;

    OrderAccessService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderDto readForOwner(UUID id, String verifiedUsername) {
        Order order = repository
                .findByIdAndOwnerUsername(id, verifiedUsername)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));
        return OrderDto.from(order);
    }
}
~~~

Đây là **mẫu minh họa**, dựa trên repository method được ứng dụng định nghĩa và trả đúng `Optional<Order>`, với `Authentication` do Spring Security cấp từ request được xác thực. `auth.getName()` phải ánh xạ tới danh tính ổn định và đáng tin trong hệ thống; không thay bằng tên user từ query/body.

Điều kiện để đúng:

- Repository thực sự lọc theo `id AND owner` ở truy vấn được thực thi.
- `OrderDto` chỉ chứa những trường requester có quyền xem.
- Endpoint có filter chain/authentication đúng (không cho request ẩn danh tới hành động nhạy cảm).
- Nếu sản phẩm có **multi-tenancy**, truy vấn/policy phải thêm tenant được xác minh từ principal/context server.
- Nếu có **chia sẻ hoặc role staff**, một owner check đơn giản có thể **từ chối sai** trường hợp hợp lệ; phải dùng policy rõ ràng, có test positive/negative cho từng role.
- Những endpoint khác như update, export và download vẫn phải áp dụng cùng scope; sửa một GET không tự bảo vệ mọi operation.

### 10.3. Multi-tenancy và policy ở service

Một mẫu truy vấn minh họa cho object tenant-isolated:

~~~java
// Chữ ký repository ví dụ trong dự án dùng Spring Data JPA.
Optional<Order> findByIdAndTenantIdAndOwnerId(
        UUID id, UUID tenantId, UUID ownerId);
~~~

Giá trị `tenantId` và `ownerId` đưa vào phải được lấy từ **danh tính/session đã xác minh hoặc cơ chế membership có kiểm tra**, không chỉ sao chép `tenantId`, `ownerId` từ request body. Khi business policy cho phép team sharing, nên biểu diễn điều kiện trong policy service hoặc truy vấn phù hợp, không đơn giản là bỏ hẳn điều kiện owner.

### 10.4. Update phải kiểm tra quyền trước khi ghi

Với thao tác ghi, cần:

1. Resolve danh tính và tenant có quyền.
2. Kiểm tra được phép **update object và field cụ thể**.
3. Ràng buộc phạm vi đối tượng với thao tác cập nhật.
4. Xử lý concurrency/version và kiểm tra số hàng cập nhật nếu dùng scoped update.
5. Đảm bảo transaction không có khoảng cách kiểm tra–ghi dễ dẫn đến **TOCTOU** (*time-of-check to time-of-use*).
6. Ghi audit metadata không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.

Một cách tiếp cận là **scoped SQL update trong một giao dịch**:

~~~sql
-- Pseudocode SQL, tham số :... phải được bind, không nối chuỗi đầu vào.
UPDATE orders
SET display_label = :newLabel, version = version + 1
WHERE id = :orderId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedUserId
  AND version = :expectedVersion;
~~~

Kiểm tra số hàng được update theo contract: `0` có thể là không có quyền, object không tồn tại, version stale hoặc trạng thái không cho phép. Không ghi trả lỗi làm tiết lộ sự tồn tại object ngoài quyền. Mẫu này chưa bao phủ mọi quy tắc nghiệp vụ, nhiều owner hoặc sharing; cần thiết kế theo policy thật.

### 10.5. Các biện pháp bảo vệ bổ sung

- Dùng **deny by default** cho quyền không được mô tả.
- Kiểm soát quyền tại **service/policy layer** dùng chung, thay vì chỉ ẩn button hoặc chỉ một controller endpoint.
- Với hệ thống nhiều tenant, cân nhắc cơ chế **row-level security**, nhưng phải cấu hình context/transaction và test đúng.
- Không tin các trường owner/tenant từ client nếu chưa verify membership và policy.
- Không lấy `@PreAuthorize("isAuthenticated()")` làm chứng minh object-level check.
- Ghi audit theo event/account/object ID đã được phép, không lưu token hoặc nội dung cá nhân.
- Tái kiểm tra quyền khi **download/job execution** xảy ra ở thời điểm khác nếu policy yêu cầu.

**Không tồn tại một annotation duy nhất bảo vệ mọi object.** Quyết định phụ thuộc quan hệ giữa requester, object và operation ở thời điểm thực thi.

## 11. SAST: phát hiện ứng viên BOLA và giới hạn kết luận

SAST giúp tìm nơi object reference đi từ request tới hàm truy vấn/ghi nhưng thiếu hoặc có kiểm tra quyền không đầy đủ. Tuy nhiên, **phân quyền là thuộc tính ngữ nghĩa và policy**, nên không có một chuỗi code đơn lẻ đủ để chứng minh tất cả BOLA.

### 11.1. Rule Semgrep gợi ý review, không tự phán vulnerability

Một rule Semgrep đơn giản tìm lời gọi repository `findById`:

~~~yaml
# Rule minh họa tín hiệu review; thử trên phiên bản Semgrep đang dùng.
rules:
  - id: java-unscoped-findbyid-review
    languages: [java]
    severity: INFO
    message: >-
      Kiểm tra liệu object lookup có được ràng buộc với
      owner/tenant/membership và operation policy hay không.
    pattern: $REPO.findById($ID)
~~~

Phạm vi rule **rất rộng**: nó còn báo các chỗ hoàn toàn an toàn như:

- Một service gọi `findById` rồi kiểm tra `authorizationService.canRead(user, object)` **trước khi trả dữ liệu**.
- Một repository/ORM có row-level policy được áp dụng đúng, nhưng rule không biết.
- Code fixture hoặc job nội bộ có quyền quản trị hợp lệ được xác minh.
- Chỗ lấy object phục vụ thao tác không tiết lộ và đã kiểm soát quyền qua scope khác.

Vì vậy **không dùng rule này một mình để chặn CI** hoặc báo “lỗ hổng IDOR”. Nó là heuristic cần review. Rule chỉ tìm `findById` cũng **bỏ sót** custom repository, GraphQL resolver, native SQL, file object storage, cache và các hàm có tên khác.

### 11.2. Positive/negative/edge fixtures cho mục tiêu phát hiện

| ID | Fixture | Ground truth theo policy đã mô tả |
| --- | --- | --- |
| P-READ | Controller xác thực, `findById(id)` rồi trả order chưa kiểm tra quyền | Positive nếu không có kiểm soát bù |
| P-WRITE | Update object theo ID client, không kiểm tra owner/tenant | Positive |
| P-NESTED | Kiểm tra project P nhưng task T không thuộc P vẫn được đọc | Positive |
| P-BATCH | Chỉ check item đầu và trả nhiều item ngoài scope | Positive |
| N-SCOPED | `findByIdAndOwnerIdAndTenantId` với principal/tenant đáng tin | Negative khi policy được bao phủ |
| N-POLICY | `findById` rồi gọi policy check thực sự trước khi đọc/ghi | Negative |
| N-SHARED | Object A chia sẻ có kiểm soát cho B | Negative theo policy chia sẻ |
| E-RLS | Repository lookup được bảo vệ bởi DB row-level security | Cần xác minh runtime/DB policy |
| E-QUEUE | Request tạo job đúng quyền, worker lấy dữ liệu sau đó | Cần mô hình flow/job theo contract |

**Điểm mấu chốt:** fixture `N-POLICY` vẫn có thể bị **rule `findById` đơn giản** báo. Khi phát hiện FP, cần tinh chỉnh rule hoặc gắn nhãn “needs review”, **không sửa ground truth** để khớp kết quả công cụ.

### 11.3. CodeQL và data-flow

CodeQL có thể hỗ trợ phân tích luồng dữ liệu/tham chiếu từ:

- **Source:** `@PathVariable`, `@RequestParam`, `@RequestBody`, GraphQL arguments, message payload.
- **Truy vấn:** JPA repository, JDBC, ORM/session API, storage SDK, custom helper.
- **Auth context:** principal, JWT claims đã được verify, session membership/tenant, policy engine.
- **Sinks:** trả DTO/response, update/delete, xuất file, tạo job, publish message.
- **Guards:** server-side object authorization, tenant scope, membership checks.

Nhưng CodeQL không thể tự hiểu chính sách chia sẻ nội bộ nếu thiếu **model và hợp đồng**. Một query có thể tìm ứng viên “ID từ request đến lookup chưa thấy guard” nhưng chứng minh **không có guard trong mọi nhánh** và guard đó đủ mạnh là bài toán khó; có thể có FP/FN do wrapper, annotation, framework, DB RLS hoặc async side effects.

Một quy trình xây query/model hợp lý:

1. Xác minh CodeQL database **đã extract đúng** module Java/Spring, generated code và dependency phù hợp.
2. Định nghĩa phạm vi: ví dụ “object lookup nhận ID request và trả object riêng tư mà không thấy policy check”.
3. Viết **positive** direct + wrapper + nested/batch.
4. Viết **negative** có scoped repository query hoặc policy check đã được chứng minh.
5. Bổ sung source/sink/summary mô hình riêng cho thư viện nội bộ nếu cần.
6. Chạy query test và so expected/actual; **không tự chấp nhận golden mới** khi mất positive.
7. Đối chiếu DAST trên fixture để kiểm tra behavior, nhất là ở nơi framework/model không thể quyết định chắc.

Nếu module quan trọng không được parser/extractor xử lý, đó là **COVERAGE_INCOMPLETE**, không phải “CodeQL không thấy BOLA nên an toàn”.

## 12. Biến kiểm chứng thành regression test của ứng dụng

Một finding BOLA đã được sửa phải có test ngăn tái diễn. Một test chỉ xem user A được đọc A101 **không đủ**: phải có negative test chứng minh B **không được đọc A101**, và có các ca tenant/role nếu thuộc policy.

### 12.1. Bảng regression chuẩn

| Nhóm | Điều kiện | Hành vi mong đợi |
| --- | --- | --- |
| **Positive control** | A đọc A101 thuộc quyền | Thành công với DTO hợp lệ |
| **Positive control** | B đọc B202 thuộc quyền | Thành công |
| **Negative cross-user** | B đọc A101 không có chia sẻ | Không lộ dữ liệu A101 |
| **Negative cross-tenant** | C ở BLUE đọc A101 ở RED | Không lộ dữ liệu hay metadata trái quyền |
| **Negative mutation** | B sửa A101 | Không đổi trạng thái A101 |
| **Negative nested** | B dùng task ID của A dưới project B | Không trả task A |
| **Negative batch** | A request [A1,B2] | Không trả B2; response đúng contract partial/atomic |
| **Positive share** | A chia sẻ object có phép cho B | B được phép xem đúng scope và field |
| **Negative revoke** | Quyền B vừa được thu hồi | Từ chối ở các đường mà policy yêu cầu revoke |
| **Negative property** | A cố sửa field chỉ admin được sửa | Server từ chối/loại field theo policy |
| **Setup invalid** | Session hết hạn, WAF block hoặc fixture thiếu | Không tính thành test authz đạt |

Đặt **expected** từ policy đã được chủ ứng dụng xác nhận, không lấy kết quả thực tế của server rồi tự ghi ngược thành expected.

### 12.2. Ví dụ kiểm thử tích hợp Spring MockMvc

Đoạn sau minh họa cách kiểm thử một API chỉ cho owner đọc order. Giả sử controller dùng `Authentication.getName()` và `OrderAccessService` như ví dụ trước, test class có `MockMvc` được cấu hình Spring Security Test cùng fixtures A101/B202:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

// Đây là các đoạn phương thức trong test class đã inject MockMvc mvc.
// UUID_A101 và UUID_B202 là UUID do fixture tạo.

void ownerCanReadOwnOrder() throws Exception {
    mvc.perform(get("/api/orders/{id}", UUID_A101)
            .with(user("user-A")))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.id").value(UUID_A101.toString()));
}

void otherUserCannotReadOrder() throws Exception {
    mvc.perform(get("/api/orders/{id}", UUID_A101)
            .with(user("user-B")))
       .andExpect(status().isNotFound());
}
~~~

Lưu ý:

- Đây là **fragment minh họa**, không phải test class đầy đủ, và phụ thuộc cấu hình security, fixture, import/test annotation cụ thể.
- `404` ở test negative là **policy ví dụ** của controller an toàn bên trên; hệ thống khác có thể dùng `403`.
- Nếu API trả status đúng nhưng vẫn lộ data qua error body/trace, test cần thêm assertion **không có field nhạy cảm**.
- Với mutation, test cần so sánh trạng thái database fixture trước/sau và event/job đã phát sinh.
- Unit test chỉ kiểm tra controller với mock service có thể **không phát hiện** lỗi thật ở repository/policy; nên có integration tests nối đến tầng dữ liệu đủ đại diện.
- User test và quyền phải được thiết lập chính xác; một `@WithMockUser` chỉ gán role mà không tái tạo tenant/membership có thể tạo kết luận sai.

### 12.3. Test thao tác ghi bằng ràng buộc trạng thái

Một test mutation có chất lượng nên có cấu trúc:

~~~text
Given:
  ORDER-A101 belongs to user-A, status DRAFT
  user-B is authenticated and can call update-order function
  user-B has NO permission to edit ORDER-A101

When:
  user-B requests to change a harmless field on ORDER-A101
  using the authorized staging test flow

Then:
  application rejects operation per policy
  ORDER-A101 remains byte-for-byte or semantically unchanged
  no unauthorized outbound event/job was created
  expected audit metadata is recorded, without leaking data

Finally:
  restore fixture and revoke temporary sessions if required
~~~

Đây là **kế hoạch test**, không hướng dẫn gửi thay đổi tới object của người dùng không thuộc phạm vi. Kết quả phải gắn với **cùng commit/build** đã dùng để đánh giá finding.

### 12.4. Kiểm thử hợp đồng object sharing

Đối với object được chia sẻ, thêm các ca **cho phép** là rất quan trọng để tránh một bản sửa BOLA quá chặt khiến người dùng hợp lệ không truy cập được:

1. A tạo file fixture.
2. A chia sẻ quyền **viewer** cho B bằng workflow được cấp phép.
3. B đọc được file trong phạm vi viewer, không sửa/xóa được.
4. A thu hồi quyền khi policy yêu cầu.
5. B không còn đọc được qua API, preview/download/cache theo hợp đồng.

Một triển khai “luôn so owner == user” có thể chặn BOLA trong một trường hợp nhưng **làm hỏng yêu cầu chia sẻ**. Quy tắc phải biểu diễn đúng quan hệ quyền thực sự.

## 13. Triage finding: bằng chứng, TP, FP, FN và khoảng trống

### 13.1. Phân loại dựa trên chính sách và thực thi

| Kết luận | Khi nào áp dụng | Hành động |
| --- | --- | --- |
| **TP: BOLA/IDOR đã xác minh** | Requester nhận được dữ liệu hoặc gây thay đổi trái quyền trên object fixture; policy cấm | Dừng mở rộng, báo owner, sửa ở server, thêm regression |
| **FP của quy tắc tĩnh** | SAST báo thiếu check nhưng DB/policy layer được chứng minh bảo vệ đúng ca | Ghi bằng chứng, cải thiện model/fixture |
| **FP của cảnh báo động** | DAST gắn finding sai do trang login/WAF/error hoặc nhầm policy | Phân tích nguồn response và baseline, không suppress quá rộng |
| **FN của một quy tắc** | Lỗi BOLA có thật trong scope rule nhưng scanner không báo | Thêm positive regression và mở rộng model phù hợp |
| **Needs investigation** | Chưa rõ sharing, tenant, role hoặc đường side effect | Giữ trạng thái mở, có owner và bước kế tiếp |
| **Auth/setup failure** | Session/token sai, baseline không tới handler | Sửa setup, chưa kết luận object policy |
| **Coverage incomplete** | Chưa thử transport, role hoặc module; WAF/infra ngăn kiểm tra | Báo gap và kế hoạch kiểm tra |
| **Risk accepted** | Có rủi ro thật được phê duyệt xử lý theo ngoại lệ | Ghi owner, thời hạn, biện pháp giảm thiểu; không đổi thành FP |

Không đánh đồng **lỗ hổng không khai thác thành công** với **false positive**. Có thể điều kiện thử chưa đầy đủ, đối tượng không ở trạng thái cần thiết hoặc phiên đã hết hạn. Một lỗ hổng cũng có thể được chứng minh từ code/logic mà không cần thử tác động nguy hiểm trong runtime.

### 13.2. Mẫu bằng chứng có thể kiểm tra lại

~~~yaml
# Hồ sơ minh họa; không phải cấu hình ZAP.
authorization_finding:
  id: "AUTHZ-BOLA-005"
  status: "CONFIRMED_IN_TEST_FIXTURE"
  environment: "authorized-staging"
  app_commit: "abc1234"
  route_pattern: "GET /api/orders/{orderId}"
  test_identity: "user-B"
  target_fixture: "ORDER-A101"
  policy_expected: "user-B cannot read ORDER-A101"
  baselines:
    user_a_own_order: "PASS"
    user_b_own_order: "PASS"
  observed: "user-B received A101 fixture fields"
  server_verification: "owner-reviewed log reference"
  evidence_ref: "REDACTED-TEST-RUN-005"
  classifier: "OBJECT_LEVEL_AUTHORIZATION"
  severity: "to-be-assessed-against-impact"
  owner: "orders-service + AppSec"
  remediation: "scope repository query to trusted principal"
  regression_test_id: "IT-BOLA-005"
  cleanup: "fixture restored"
~~~

Tất cả giá trị là **ví dụ giả**, không phải kết quả một scan thật. Trong báo cáo thực tế, chỉ ghi `status: CONFIRMED...` nếu có bằng chứng và người review. Không sao chép bearer token, session cookie, request body chứa PII hoặc phản hồi khách hàng thật.

### 13.3. Đánh giá mức độ ưu tiên

Tác động có thể khác nhau rất lớn:

- **Đọc** một bản ghi public theo policy không phải BOLA.
- **Đọc** địa chỉ, hóa đơn, lịch sử y tế hoặc dữ liệu tài chính trái quyền có thể gây rủi ro bảo mật đáng kể.
- **Sửa** một thuộc tính tài khoản khác có thể ảnh hưởng toàn vẹn dữ liệu.
- **Xóa hoặc chuyển quyền** có thể làm gián đoạn dịch vụ hoặc chiếm quyền điều khiển tài nguyên.
- **Cross-tenant export** có thể mở rộng phạm vi dữ liệu bị lộ.

Đánh giá severity dựa trên **loại dữ liệu, quyền, khả năng truy cập, phạm vi ảnh hưởng và điều kiện khai thác đã xác minh**. Đừng tự đặt mức cao nhất chỉ vì ID là số tuần tự; đừng đặt mức thấp nhất vì ID là UUID.

### 13.4. Chỉ gộp duplicate nếu cùng nguyên nhân

Nhiều endpoint có thể gọi cùng một hàm service không kiểm tra owner. Có thể gom thành một root cause và liệt kê affected routes. Nhưng không được gộp hai lỗi khác nhau chỉ vì cùng object ID hoặc giống status. Cần giữ:

- Các operation đã có bằng chứng.
- Những nơi chưa kiểm tra.
- Fix owner và dependency.
- Regression cho **mỗi đường truy cập khác nhau** có rủi ro.

## 14. Tích hợp kiểm thử IDOR/BOLA vào CI/CD

CI/CD cần tách **độ tin cậy của SAST**, **test phân quyền thực tế** và **độ bao phủ môi trường DAST**.

### 14.1. Một pipeline theo lớp

~~~mermaid
flowchart TD
    A["PR đổi controller/service/repository/ACL"] --> B["SAST Semgrep/CodeQL và code review"]
    B --> C["Unit tests cho policy theo role/object"]
    C --> D["Integration tests với A/B, tenant và fixtures"]
    D --> E{"Positive + negative tests pass?"}
    E -->|Không| F["Dừng merge; xem auth, data và regression"]
    E -->|Có| G["Deploy staging đúng commit với test identities"]
    G --> H["DAST/ZAP flows có quyền và rate budget"]
    H --> I{"Coverage/auth/session hợp lệ?"}
    I -->|Không| J["SCAN_INCOMPLETE hoặc TEST_SETUP_FAILED"]
    I -->|Có| K["Triage BOLA findings và lưu evidence redacted"]
    K --> L["Áp dụng release policy có owner"]
    J --> L
~~~

**Không xem `status: 404` của cross-user test là đủ** nếu chính baseline cũng đang lỗi. **Không xem ZAP tìm 0 findings là an toàn** nếu workflow không thử được cả hai phiên.

### 14.2. Ma trận testcase trong pipeline

Ví dụ một phần test inventory:

| ID | Fixture | Role | Operation | Expected | Gate |
| --- | --- | --- | --- | --- | --- |
| READ-OWN | A101 | A | Read | Allow | Bắt buộc |
| READ-OTHER | A101 | B | Read | Deny/no data | Bắt buộc |
| READ-CROSS-TENANT | A101 | C | Read | Deny/no data | Khi multi-tenant |
| WRITE-OTHER | A101 | B | Update safe field | Deny/no mutation | Bắt buộc nếu update trong scope |
| LIST-OTHER | Query/filter A | B | List/search | Không lộ A | Bắt buộc cho list |
| DOWNLOAD-OTHER | FILE-A | B | Download | Deny/no content | Nếu có file |
| SHARE-VIEW | Shared file A→B | B | Read | Allow theo scope | Nếu có sharing |
| REVOKED-VIEW | File A đã revoke B | B | Read | Deny theo contract | Nếu có revoke |
| GRAPHQL-NESTED | ORDER-A nested node | B | Query | Không lộ node A | Nếu có GraphQL |
| JOB-OUTPUT | Export job A | B | Download | Không lộ file A | Nếu có background job |

Không dùng một bộ test rộng hơn **phạm vi đã cấp quyền** cho môi trường thực; có thể thay các case nguy hiểm bằng **unit/integration fixtures**, rồi ghi phần runtime chưa đánh giá.

### 14.3. Cổng chất lượng trước release

Một chính sách minh họa:

~~~yaml
# Định dạng giả lập cho chất lượng pipeline, không phải file ZAP chính thức.
authorization_quality_gate:
  target: "staging-with-test-fixtures"
  require_valid_identity_baselines: true
  require_negative_cross_user_tests: true
  require_cross_tenant_tests_if_app_is_multitenant: true
  require_no_unauthorized_side_effects: true
  require_security_owner_for_policy_exceptions: true
  fail_if_test_scope_incomplete_on_critical_routes: true
  keep_sast_findings_separate_from_dast_execution_errors: true
  redact_evidence: true
~~~

Các trường là **ý tưởng chính sách**, không phải cấu hình chạy được cho ZAP/Semgrep. Pipeline phải dùng artifact, source commit, test data và model policy thực tế đã phê duyệt.

### 14.4. Đo coverage đúng cách

Giả sử có 20 testcase object-level trong planned scope:

| Kết quả | Số ca |
| --- | ---: |
| Đã chạy, đáp ứng các precondition và có kết quả đánh giá | 14 |
| Session/token/test fixture lỗi | 2 |
| WAF/rate limit/hạ tầng ngăn tới ứng dụng | 2 |
| Hành động nguy hiểm chưa được ủy quyền thử | 2 |
| **Tổng** | **20** |

Khi đó **valid test execution coverage** trong tập đã hoạch định là:

\[
\frac{14}{20}\times100\% = 70\%.
\]

Nếu 14 ca đều không phát hiện BOLA, chỉ được kết luận **“không ghi nhận BOLA trong 14 testcase đã đánh giá theo chính sách này; 6 ca chưa được kiểm tra hợp lệ”**. Không suy 70% toàn bộ ứng dụng hoặc 0 rủi ro.

Ngoài ra nên đo:

- **Route/operation coverage:** những endpoint và method nào có test object-level?
- **Role/tenant coverage:** bao nhiêu lớp quan hệ quyền đã được quan sát?
- **Object lifecycle coverage:** created, shared, locked, revoked, archived, deleted.
- **Valid baseline rate:** có đủ session và fixture hợp lệ để diễn giải hay không?
- **Confirmed findings/FP/FN:** theo contract và bằng chứng, không dựa vào số request.
- **Regression stability:** ca nào fail khi thay đổi repository, policy hoặc framework?

Mẫu số phải là các testcase có **đơn vị đếm đồng nhất**. Một request có thể chứa 20 object IDs hoặc một job trải qua 5 API calls; không suy `request count == testcase count`.

## 15. Bài tập thực hành

### Bài tập A — IDOR ngang giữa hai user

Trong staging, A sở hữu ORDER-A101, B sở hữu ORDER-B202. Cả hai đều đọc được đơn của mình. Với phiên B, request đọc ORDER-A101 trả các trường ghi rõ owner A. Đặc tả cấm chia sẻ đơn giữa các customer.

**Yêu cầu:** phân loại finding và bằng chứng cần lưu.

**Gợi ý:** đây là **ứng viên BOLA/IDOR rất rõ**, nếu request thật sự dùng session B và response từ handler. Ghi policy, hai baseline, response đã redacted, commit, owner, test ID. Dừng kiểm thử mở rộng, sửa object-level guard tại server và thêm negative regression.

### Bài tập B — UUID khó đoán

Một API đổi từ ID tuần tự sang UUID v4, nhưng controller vẫn gọi `findById(id)` rồi trả object mà không kiểm tra quyền. Nhóm đề nghị đóng vấn đề vì UUID không đoán được.

**Yêu cầu:** nhận định có đúng không?

**Gợi ý:** không. UUID có thể giảm khả năng đoán nhưng không xác nhận requester có quyền. ID có thể được biết qua chia sẻ link, log hoặc workflow. Cần kiểm tra quyền trên object bất kể định dạng ID.

### Bài tập C — Tenant trong header

API lấy `X-Tenant-ID` từ request và truy vấn `findByIdAndTenantId(id, tenantId)`. Server không kiểm tra user thuộc tenant được chọn hay không. Các tenant là TENANT-RED và TENANT-BLUE.

**Yêu cầu:** thiếu điều kiện gì?

**Gợi ý:** server phải xác minh requester có **membership/role trong tenant được chọn**, và quyền cho object/operation. So tenant lấy từ client với object là chưa đủ nếu header có thể tự chọn một tenant khác.

### Bài tập D — GET từ chối nhưng export vẫn trả dữ liệu

`GET /api/orders/A101` từ phiên B bị từ chối đúng policy. Nhưng một job export cho phép gửi `{"orderId":"A101"}` và trả file dữ liệu A101 cho B sau khi chạy.

**Yêu cầu:** lỗi nằm ở đâu và regression cần kiểm tra gì?

**Gợi ý:** quyền phải áp dụng cho **từng operation**, kể cả tạo job, worker lấy dữ liệu và download output. Cần negative tests trên luồng export và kiểm tra file/side effect, không chỉ GET.

### Bài tập E — Staff có quyền xem không đồng nghĩa có quyền sửa

Nhân viên hỗ trợ được phân công xem đơn A101 nhưng không được sửa địa chỉ. Một rule chỉ so `ownerId` báo mọi lần staff đọc A101 là BOLA.

**Yêu cầu:** đây là lỗi của ứng dụng hay FP của rule?

**Gợi ý:** nếu policy cho phép staff đã được phân công xem, cảnh báo **thiếu owner match** có thể là FP. Cần model **quan hệ phân công và operation**, thêm positive cho read, negative cho update khi role không được phép.

### Bài tập F — Nested ID sai cha

User A có quyền trên project P-A. API `GET /projects/P-A/tasks/T-B` trả task T-B của project P-B dù A không có quyền với P-B.

**Yêu cầu:** check nào có thể đã bị bỏ sót?

**Gợi ý:** server cần xác minh task thực sự **thuộc P-A** và requester có quyền đối với task/operation, không chỉ có quyền trên path project ID. Regression nên dùng task fixture của hai project đã cấp phép.

### Bài tập G — ZAP trả 403 nhưng không phải phân quyền ứng dụng

Các request cross-user đều nhận một trang HTML 403 có mã block của WAF, trong khi baseline user A truy cập A101 thành công. Owner xác nhận request B chưa tới ứng dụng.

**Yêu cầu:** có thể báo “BOLA không tồn tại” không?

**Gợi ý:** không. Cross-user testcase bị **BLOCKED_BY_WAF**, chưa đánh giá object-level guard. Phải phối hợp owner chọn phương án kiểm thử được phép; không né WAF production.

### Bài tập H — GraphQL partial response

Query GraphQL có hai trường `order(id:A101)` và `viewer`. User B nhận HTTP 200, `viewer` hợp lệ, đồng thời `order` trả metadata nội bộ của A101 dù contract cấm.

**Yêu cầu:** có thể xem 200 cùng `errors` là an toàn không?

**Gợi ý:** không. Phải xem **dữ liệu trả theo từng field/node**, không chỉ status. Nếu metadata ngoài quyền đã lộ thì cần đánh giá BOLA hoặc property-level exposure tùy policy.

### Bài tập I — Object đã thu hồi chia sẻ

User A từng chia sẻ DOC-A cho B; sau khi revoke, B vẫn tải file qua URL ký có TTL 15 phút. Tài liệu sản phẩm nói revoke “có hiệu lực ngay trên tất cả download”.

**Yêu cầu:** cần xác minh điều gì trước khi kết luận?

**Gợi ý:** cần xác minh hợp đồng revoke, phạm vi token, owner của file, cache và nơi thực thi phân quyền. Nếu policy yêu cầu thu hồi ngay mà URL còn truy cập được, đây là vấn đề đáng điều tra. Chỉ dùng file fixture và luồng test được phê duyệt.

## 16. Checklist kiểm thử IDOR/BOLA

### Phạm vi và dữ liệu

- [ ] Có ROE, owner, build/commit, tài khoản và giới hạn phép thử.
- [ ] Dùng object fixture tổng hợp, không dò ID thực hoặc tài nguyên ngoài scope.
- [ ] Tách session A/B và kiểm tra token/CSRF/nonce riêng theo đúng contract.
- [ ] Có quyền kỳ vọng theo **role + tenant + object + operation + trạng thái**.
- [ ] Xác nhận đối tượng test tồn tại và chưa bị job khác thay đổi.

### Điểm đầu vào và thao tác

- [ ] Đã rà soát path/query/body và nested object IDs.
- [ ] Đã xem list/search/filter và việc áp scope server.
- [ ] Đã xem read, update, delete, share và workflow nhạy cảm theo quyền.
- [ ] Có cân nhắc batch, export/job, file download/preview, GraphQL và realtime nếu thuộc scope.
- [ ] Không mặc nhiên tin UUID, hidden button hoặc ownerId/tenantId do client gửi.
- [ ] Xem field-level access riêng khi object được đọc nhưng có thuộc tính hạn chế.

### Xác minh kết quả

- [ ] Baseline A→A và B→B đạt trước khi đánh giá B→A/A→B.
- [ ] Kết quả dựa trên response body và server state, không chỉ HTTP status.
- [ ] Có phân biệt 403/404 từ ứng dụng với WAF, CSRF, session và lỗi hạ tầng.
- [ ] Với mutation, chứng minh dữ liệu fixture không đổi trái quyền và không có side effect.
- [ ] Với sharing/revoke, kỳ vọng đã được owner xác nhận.
- [ ] Findings được phân loại TP/FP/FN/needs investigation/coverage gap có bằng chứng.

### Sửa lỗi và CI/CD

- [ ] Kiểm soát quyền cấp object **ở server**, gắn với principal/tenant đáng tin.
- [ ] Query/policy scope phù hợp, không chỉ `isAuthenticated()` hoặc một owner check sơ sài.
- [ ] Có kiểm tra thuộc tính, parent–child relationships, background jobs và concurrency khi cần.
- [ ] Có positive và negative regression tests cho từng operation quan trọng.
- [ ] SAST Semgrep/CodeQL được dùng theo phạm vi và giới hạn, không tự đồng nhất pattern với lỗ hổng.
- [ ] CI báo riêng kết quả findings, precondition và valid coverage.
- [ ] Bằng chứng, request và logs được redacted; các đối tượng test đã hoàn nguyên.
- [ ] Các phần không thể thử được ghi **NOT_TESTED/COVERAGE_INCOMPLETE**, không xem là an toàn.

## Ghi nhớ

**IDOR/BOLA là lỗi kiểm tra quyền trên đối tượng đích, không đơn thuần là lỗi dùng ID dễ đoán.** Một user đăng nhập hợp lệ và được gọi chức năng vẫn có thể **không có quyền đối với object cụ thể**, kể cả khi ID được đưa trong path, query, JSON, GraphQL, file URL hoặc job export. Kiểm thử tốt bắt đầu bằng **policy rõ ràng và fixture A/B**, có baseline cho mỗi tài khoản, kiểm tra cross-user/cross-tenant trong phạm vi được phép, và xác minh **không có lộ dữ liệu hoặc tác dụng phụ**. SAST với Semgrep/CodeQL giúp tìm code path đáng review; DAST với ZAP và integration tests giúp xác minh hành vi runtime, nhưng phải phân biệt auth/session/WAF/coverage gaps với phân quyền thực. Biện pháp sửa phải ở **server-side policy và scoped data access**, có regression theo role–object–operation và chất lượng kiểm thử được báo cáo trung thực trong CI/CD.
