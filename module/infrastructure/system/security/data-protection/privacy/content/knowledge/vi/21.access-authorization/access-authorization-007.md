# Service account và quyền dữ liệu

> **Chương:** Truy cập và ủy quyền  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể; áp dụng Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Backend/Platform Engineer, IAM/Cloud Security, Data Engineer, SRE, AppSec, DevOps, Privacy/Legal, Data Owner và QA.  
> **Đầu ra:** Một mô hình quyền có thể kiểm thử cho service account: **ai hoặc workload nào → được phép làm thao tác gì → trên dữ liệu nào → cho tenant/chủ thể/mục đích nào → trong điều kiện và thời hạn nào → có bằng chứng gì**.

> **Phạm vi:** Bài học mô tả thực hành kỹ thuật và quản trị. Quyết định căn cứ/điều kiện xử lý, ngoại lệ quyền chủ thể, thời hạn lưu và nghĩa vụ cụ thể phải được xác minh bởi các vai trò có thẩm quyền theo pháp luật áp dụng. Credential và định danh trong các ví dụ đều giả lập; mẫu cấu hình hoặc giả mã không được đưa trực tiếp vào production nếu chưa hoàn thiện kiểm soát.

## 1. Vì sao service account có thể là điểm rủi ro quyền riêng tư?

Một hệ thống học trực tuyến có service account `learning-recommender` để tạo gợi ý bài học. Đội phát triển cấp cho nó quyền `SELECT` trên toàn bộ database học viên để tránh lỗi thiếu quyền khi ra mắt. Sau đó một job phân tích mới dùng lại tài khoản này để đọc lịch sử học, email, ghi chú hỗ trợ và xuất kết quả sang một dịch vụ bên ngoài.

Không có mật khẩu nào bị lộ. Hệ thống có mã hóa đường truyền. Job chạy với một danh tính đã xác thực. Tuy nhiên, tổ chức vẫn có nguy cơ **xử lý dữ liệu quá phạm vi, vượt mục đích, truy cập dữ liệu của người không liên quan hoặc chia sẻ dữ liệu cho bên nhận chưa được đánh giá**.

Lý do cốt lõi: **xác thực danh tính dịch vụ không đồng nghĩa dịch vụ có quyền làm mọi việc với mọi dữ liệu**.

### Câu hỏi cần trả lời trước khi cấp quyền

1. Tài khoản thuộc ứng dụng/workload nào, ai chịu trách nhiệm và dùng trong môi trường nào?
2. Nó cần thao tác cụ thể nào: `READ`, `WRITE`, `DELETE`, `EXPORT`, `DECRYPT`, `ADMIN`?
3. Dataset, bảng, hàng, trường và nhóm chủ thể nào thật sự cần?
4. Có ràng buộc tenant, người dùng, đơn hàng hoặc mục đích xử lý không?
5. Quyền chỉ cần trong một job hoặc một giai đoạn triển khai hay cần liên tục?
6. Khi có rút đồng ý, yêu cầu quyền, thay đổi mục đích hoặc dữ liệu hết hạn, quyền và logic xử lý thay đổi thế nào?
7. Có thể kiểm chứng các quyền **không được phép** bằng negative tests và audit không?

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt service account, workload identity, API key, token và danh tính người dùng.
- Thiết kế ma trận quyền dữ liệu theo least privilege, purpose limitation và tenant isolation.
- Áp dụng kiểm soát ở nhiều tầng: IAM, API, database, queue, storage, KMS và vendor.
- Quản lý cấp phát, luân chuyển, hết hạn và thu hồi danh tính dịch vụ.
- Chặn những trường hợp confused deputy, token replay, dùng chung identity và vượt mục đích.
- Viết policy minh họa, quy trình cấp quyền, monitoring, kịch bản kiểm thử và ứng phó sự cố.

## 2. Thuật ngữ: nhận diện đúng thực thể được cấp quyền

| Khái niệm | Vai trò | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Human identity** | Đại diện con người đăng nhập | `engineer@company.example` | Quyền theo công việc, MFA và vòng đời nhân sự |
| **Service account** | Danh tính kỹ thuật cho ứng dụng, tác vụ hoặc tự động hóa | `svc-course-progress` | Không được thành tài khoản chia sẻ vô chủ |
| **Workload identity** | Danh tính được cấp/xác thực cho workload đang chạy | Kubernetes workload, cloud task, VM | Có thể dùng token ngắn hạn, không cần mật khẩu cố định |
| **Service principal** | Đối tượng danh tính/ứng dụng trong một hệ IAM | App registration hoặc principal của dịch vụ | Cách gọi tùy nền tảng |
| **Managed identity** | Danh tính workload do nền tảng quản lý | Cloud managed identity | Giảm việc giữ secret dài hạn nhưng vẫn phải giới hạn quyền |
| **API key** | Bí mật dùng để xác thực hoặc nhận diện ứng dụng | Key gọi SMS/AI vendor | Không tự bao hàm quyền dữ liệu; có thể bị dùng lại/lộ |
| **Access token** | Bằng chứng ủy quyền có scope và thời hạn | OAuth token với audience/scopes | Phải kiểm tra issuer, audience, expiry và ràng buộc khác |
| **Credential** | Phương tiện chứng minh danh tính | Private key, certificate, token, secret | Là vật mang quyền; không đưa vào log/code/repository |
| **Role/policy binding** | Quy định quyền của danh tính | Service được read một dataset | Phải xét cả resource, action và điều kiện |
| **Data owner** | Người chịu trách nhiệm nghiệp vụ về dữ liệu và phạm vi dùng | Chủ dữ liệu tiến độ học | Không mặc nhiên là người vận hành IAM |

**Phân biệt account và credential:** Một service account có thể có nhiều phiên, certificate hoặc access token. Xóa một token không đồng nghĩa tất cả session còn hiệu lực đã bị vô hiệu hóa; xóa một service account không tự xóa những bản sao dữ liệu mà nó từng tạo.

### Danh tính dịch vụ không đại diện cho người dùng cuối

Một backend dùng service account để đọc dữ liệu phục vụ request của học viên. Nó cần phân biệt:

- **Danh tính workload:** service nào gọi API hoặc database?
- **Danh tính chủ thể/actor:** người dùng nào được xác minh đã khởi tạo request?
- **Quyền đại diện:** service được phép xử lý thay người đó ở phạm vi nào?
- **Mục đích và điều kiện xử lý:** hoạt động có được phép cho dữ liệu cụ thể không?

Nếu chỉ kiểm tra `service-is-trusted=true`, ứng dụng dễ trở thành **confused deputy** — một dịch vụ có quyền lớn bị bên khác lợi dụng để truy cập dữ liệu ngoài thẩm quyền.

## 3. Authentication, authorization và purpose control

Ba bước này liên quan nhưng trả lời các câu hỏi khác nhau.

| Lớp | Câu hỏi | Ví dụ đạt | Ví dụ lỗi |
| --- | --- | --- | --- |
| **Authentication** | Workload nào đang gọi? | Token hợp lệ xác định `svc-recommendation` | API key bị lộ hoặc issuer không đáng tin |
| **Authorization** | Workload có quyền làm thao tác trên tài nguyên này không? | Chỉ đọc `progress_summary` của tenant phù hợp | `SELECT *` trên mọi dữ liệu học viên |
| **Purpose/processing policy** | Việc sử dụng dữ liệu trong hoạt động này có thuộc phạm vi và điều kiện được phê duyệt không? | Tạo gợi ý theo purpose và điều kiện đã xác minh | Dùng quyền read để huấn luyện quảng cáo ngoài mục đích |

**Một yêu cầu xử lý chỉ được thực hiện khi tất cả điều kiện liên quan đều đạt**. Có thể mô hình hóa:

\[
\text{Allow} =
\text{TrustedIdentity} \land
\text{ResourceAuthorization} \land
\text{ApprovedProcessingConditions} \land
\text{ValidContext}
\]

Đây là **mô hình tư duy**, không phải biểu thức pháp lý đầy đủ. Với một số hoạt động như thực hiện quyền của chủ thể, điều kiện và chính sách riêng có thể khác hoạt động marketing; không dùng một cổng consent toàn cục để chặn mọi nghĩa vụ hợp lệ.

### Hai lỗi thiết kế thường gặp

**Lỗi 1 — Xác thực mạnh nhưng phân quyền rộng:** Service có managed identity và token ngắn hạn, nhưng role vẫn cho đọc toàn bộ kho PII.

**Lỗi 2 — Phân quyền dữ liệu nhưng không xét mục đích:** Service có quyền đọc tiến độ học cho chức năng gợi ý, sau đó dùng lại cùng đường truy cập cho quảng cáo. IAM có thể vẫn trả `ALLOW` trong khi phạm vi xử lý chưa được đánh giá.

## 4. Service account khác tài khoản người dùng ở điểm nào?

### 4.1. Tài khoản con người

Một nhân viên có thể chuyển nhóm, nghỉ việc, đổi nhiệm vụ; quyền gắn với tổ chức và vai trò. Cần quản lý SSO/MFA, onboarding/offboarding, phê duyệt, tách nhiệm vụ và rà soát định kỳ.

### 4.2. Danh tính workload

Một service account có thể chạy 24/7, được khởi tạo tự động hàng nghìn lần và dùng một tập quyền rất cụ thể. Khó quản trị nếu coi nó là “nhân viên ảo” có password chung hoặc gắn quyền không thời hạn.

### 4.3. Các mô hình danh tính nên ưu tiên theo bối cảnh

| Mô hình | Khi phù hợp | Nguy cơ cần quản lý |
| --- | --- | --- |
| Managed/workload identity | Workload chạy trên nền tảng hỗ trợ tin cậy | Binding service–namespace–environment, role quá rộng |
| Short-lived federated credential | CI/CD, workload liên nền tảng, workload ngoài cụm theo quan hệ được xác minh | Audience/issuer/subject claim sai, token replay |
| Certificate-based identity/mTLS | Service-to-service với cơ chế quản lý certificate | Rotation, trust domain, cấp phát nhầm cert |
| Short-lived OAuth access token | API giao tiếp với scope rõ | Scope không đủ tinh, audience, expiry và refresh token |
| Long-lived API key/secret | Trường hợp vendor/legacy không hỗ trợ cách tốt hơn | Lộ, dùng chung, thiếu expiry, khó xác định caller |
| Shared human account cho automation | **Không nên dùng mặc định** | Không rõ owner, không tách người và tác vụ, audit yếu |

Không tồn tại một kỹ thuật phù hợp tuyệt đối cho mọi hệ thống. Ưu tiên **danh tính gắn đúng workload, credential ngắn hạn, không nhúng bí mật vào ứng dụng và quyền hẹp** khi khả thi.

## 5. Bản đồ trust boundary: service account đi qua những đâu?

Một service account có thể xuất hiện tại nhiều tầng:

~~~mermaid
flowchart LR
    U["Học viên / nhân viên"] --> FE["Web / Mobile"]
    FE --> API["Learning API"]
    API --> P["Policy check:<br/>tenant + purpose"]
    P --> DB[("Progress DB")]
    P --> Q["Event queue"]
    Q --> W["Recommendation worker"]
    W --> FS[("Feature store")]
    W --> V["Vendor API"]
    API --> L["Audit / logs"]
    W --> L
    I["IAM / workload identity"] -.-> API
    I -.-> W
~~~

### Điểm cần gắn kiểm soát

1. **Client–API:** xác minh actor người dùng và quyền trên hồ sơ.
2. **API–IAM:** xác minh workload đang chạy và quyền của chính service.
3. **API–database:** query chỉ được dùng bảng/trường/row cần thiết, không dựa toàn bộ vào quyền admin DB.
4. **API–queue:** event có purpose/tenant/scope cần cho consumer; payload tối thiểu.
5. **Worker–feature store:** không dùng mọi feature của mọi mục đích để tạo hồ sơ.
6. **Worker–vendor:** giới hạn recipient, field, credential, destination và điều kiện xử lý.
7. **Logs/audit:** không biến log thành bản sao hồ sơ, nhưng vẫn lưu metadata cần cho điều tra.

**Ranh giới quan trọng:** Identity của API không tự chứng minh user có quyền, và identity của worker không tự chứng minh message trong queue còn phù hợp sau khi lựa chọn của chủ thể đã thay đổi.

## 6. Xác định phạm vi quyền theo sáu chiều

Quyền `read` hoặc `write` là quá chung nếu không biết dữ liệu nào và vì sao.

| Chiều | Câu hỏi | Ví dụ giới hạn |
| --- | --- | --- |
| **Principal** | Service/workload nào? | `svc-progress-api` |
| **Action** | Thao tác cụ thể nào? | `READ_PROGRESS`, không có `EXPORT_ALL` |
| **Resource** | Bảng, API, object, dataset, field nào? | `progress_summary`, không có `support_notes` |
| **Scope** | Tenant, chủ thể, project, khu vực, thời gian nào? | Tenant từ trusted actor context |
| **Purpose** | Dùng cho hoạt động/mục đích nào? | `P-LEARN-CONTINUE` |
| **Conditions** | Policy, quyền và trạng thái nào phải còn hiệu lực? | Subject authorization, vendor allowlist, consent nếu applicable |

Một số hệ thống còn cần thuộc tính **bên nhận, độ nhạy cảm dữ liệu, thiết bị, mức xác thực, môi trường, phiên bản chính sách hoặc hạn mức**.

### Ma trận quyền theo service

| Service account | Operation | Dữ liệu cho phép | Scope | Điều không được phép |
| --- | --- | --- | --- | --- |
| `svc-progress-api` | Đọc/ghi tiến độ | Progress của người học đang thao tác | Đúng user + tenant | Đọc notes/support, xuất toàn DB |
| `svc-recommender` | Đọc đặc trưng đã duyệt | Selected interests + progress features | Purpose gợi ý được xác minh | Thu email, mục đích quảng cáo chưa duyệt |
| `svc-notification` | Gửi thông báo | Contact + template ref cần thiết | Purpose notification và recipient phù hợp | Đồng bộ lịch sử học đầy đủ |
| `svc-retention` | Xóa theo policy | Dataset đến hạn có phê duyệt | Điều kiện lưu/ngoại lệ đã xác minh | Xóa ngẫu nhiên mọi dữ liệu |
| `svc-dsar-export` | Trích dữ liệu cho case | Phần thuộc phạm vi case đã phê duyệt | Subject + request ID có thẩm quyền | Xuất dữ liệu người thứ ba trái phạm vi |
| `svc-audit-collector` | Ghi metadata audit | Security/privacy events tối thiểu | Append-only theo chính sách | Đọc mọi payload nghiệp vụ |
| `svc-analytics-loader` | Nạp event thống kê | Trường event/aggregate đã duyệt | Dataset/purpose cụ thể | Dùng raw PII cho model ngoài phạm vi |

**Mọi giá trị trong bảng là minh họa.** Quyền thực tế cần được thiết kế theo luồng, dữ liệu, điều kiện và người phê duyệt; không có danh sách role mẫu nào tự thay đánh giá nghiệp vụ/pháp lý.

## 7. Nguyên tắc least privilege cho quyền dữ liệu

**Least privilege** nghĩa là chỉ cấp những quyền cần thiết để hoàn thành chức năng, ở mức hẹp nhất khả thi và trong thời gian phù hợp. Có thể thực hiện ở nhiều tầng; một quyền rộng ở tầng dưới có thể làm mất tác dụng của kiểm tra ở tầng trên nếu có đường truy cập khác.

### 7.1. Hẹp theo hành động

Service chỉ cần đọc không có quyền `UPDATE` hoặc `DELETE`. Worker gửi email không cần quyền `DROP TABLE`. Account xem dữ liệu phục vụ debug không tự được cấp quyền export hàng loạt.

### 7.2. Hẹp theo tài nguyên

Chỉ bảng/view/object prefix cần dùng. Nếu chỉ cần một subset, tạo view/API có schema tối thiểu thay vì cho service `SELECT *` trên bảng thô.

### 7.3. Hẹp theo scope

Ràng buộc tenant, subject, tổ chức, project, data classification và recipient. Cùng một service dùng cho nhiều tenant không được đọc chéo chỉ vì sử dụng chung cơ sở dữ liệu.

### 7.4. Hẹp theo thời gian

Job migration/DR/điều tra không cần quyền vĩnh viễn. Dùng identity có hạn, JIT hoặc quyền tạm được phê duyệt, tự thu hồi và audit.

### 7.5. Hẹp theo mục đích

Đọc tiến độ để hiển thị cho học viên khác với đọc tiến độ để quảng cáo hoặc huấn luyện AI. Trường hợp điều kiện và quyền khác nhau cần policy/gate khác nhau.

### 7.6. Hẹp theo môi trường

Credential của staging không đọc production; runner test không có role deploy production; vendor sandbox không dùng production token.

**Nguyên tắc kiểm thử:** Một mô tả “service chỉ có quyền cần thiết” phải đi kèm bằng chứng **được phép gì và bị từ chối gì** — tức positive tests và negative tests.

## 8. RBAC, ABAC, ReBAC và policy theo dữ liệu

### 8.1. RBAC — Role-Based Access Control

Gán quyền qua role, ví dụ `progress_reader`. Hữu ích khi nhóm quyền ổn định; rủi ro là role được mở rộng dần thành quyền lớn không có chủ sở hữu.

### 8.2. ABAC — Attribute-Based Access Control

Quyết định dựa trên thuộc tính đáng tin: workload identity, tenant, dataset sensitivity, purpose, time window, environment, approval version. Phù hợp khi nhiều điều kiện thay đổi theo ngữ cảnh.

### 8.3. ReBAC — Relationship-Based Access Control

Quyền phụ thuộc quan hệ: người được giao ticket hỗ trợ với hồ sơ, giáo viên phụ trách lớp với học viên, worker quản lý job thuộc tenant. Mối quan hệ phải được kiểm tra từ nguồn có thẩm quyền.

### 8.4. Không chọn một mô hình rồi bỏ các tầng còn lại

| Nhu cầu | Mô hình có thể kết hợp |
| --- | --- |
| Service đọc một dataset | RBAC trên resource |
| Service đọc dữ liệu của đúng tenant | ABAC với tenant claim và resource tenant |
| Support phục vụ một ticket | ReBAC cho assignment |
| Job được chạy trong khoảng thời gian đã duyệt | ABAC + time-bound grant |
| Export cho vendor đúng mục đích | Policy điều kiện xử lý + recipient/field allowlist |
| DSAR xóa dữ liệu có ngoại lệ | Workflow phê duyệt + quyết định theo dataset |

**Cảnh giác:** Claim `tenant_id` hoặc `purpose_id` do client tự khai không phải attribute đáng tin. Hệ thống phải xác minh nguồn, tính toàn vẹn, thời hạn và quan hệ thực tế giữa actor, dữ liệu và hoạt động.

## 9. Phân quyền trong database, warehouse và object storage

### 9.1. Tầng database

Nguyên tắc: service đọc qua role/view có phạm vi, ưu tiên truy vấn tham số hóa, khóa schema/DDL ngoài nhu cầu. Với dữ liệu nhiều tenant có thể dùng **row-level security (RLS)**, views, stored procedures hoặc database/schema riêng tùy kiến trúc.

Một chính sách RLS phải xem xét quyền bypass, vai trò owner, connection pool, session context, maintenance jobs và administrative accounts. Nếu tenant context được đặt từ input không xác minh, RLS cũng có thể bị vô hiệu hóa về thực chất.

### 9.2. Tầng field/column

Một API cần email để gửi thông báo không có lý do tự động đọc ngày sinh, vị trí hoặc ghi chú support. Column-level access hoặc view chỉ trả dữ liệu tối thiểu giúp giảm phạm vi nếu ứng dụng lỗi.

### 9.3. Tầng object storage

Giới hạn prefix/bucket, loại hành động, environment và điều kiện mã hóa; không cấp `ListAllBuckets` hoặc quyền đọc toàn bộ object khi chỉ cần ghi một vùng export có TTL.

### 9.4. Tầng data warehouse

Quyền truy cập tập raw PII khác với quyền xem bảng aggregate; kiểm soát kết hợp dataset, phân nhóm chủ thể, mục đích, hàng/cột và output export. Không gọi mọi analyst là admin vì “dữ liệu đã nằm nội bộ”.

### 9.5. Tầng KMS/cryptographic key

Quyền đọc ciphertext và quyền giải mã phải được xem riêng. Service không cần `Decrypt` cho mọi khóa; cấp quyền khóa theo dataset/workload khi phù hợp. Mã hóa không thay thế điều kiện xử lý hoặc authorization.

### 9.6. Database admin không phải mặc định của ứng dụng

Tài khoản migration và tài khoản runtime phục vụ người dùng có nhiệm vụ khác nhau. Không cho runtime service sở hữu database schema nếu chỉ cần CRUD hạn chế; tạo đường migration có review, thời hạn và audit riêng.

## 10. Tenant isolation và phòng ngừa truy cập nhầm người

Trong SaaS nhiều tenant, service account thường có quyền kỹ thuật tới các partition. Nếu code chỉ kiểm tra `record_id`, caller thuộc tenant A có thể truy cập record của tenant B có cùng ID hoặc đoán được.

### Ba bất biến phải bảo vệ

1. **Actor–tenant:** người dùng hoặc job phải được ràng buộc với tenant bằng nguồn đã xác thực.
2. **Resource–tenant:** bản ghi/object thuộc tenant nào phải được kiểm tra phía server.
3. **Operation–subject:** một tenant hợp lệ chưa đủ nếu actor không có quyền đọc dữ liệu chủ thể cụ thể.

### Ví dụ thiếu an toàn

~~~text
GET /api/progress?studentId=1007&tenantId=B
Authorization: <token của người dùng tenant A>
~~~

Nếu backend tin `tenantId=B` và service account có quyền DB toàn cục, dữ liệu tenant B có thể bị tiết lộ.

### Luồng kiểm soát phù hợp

~~~mermaid
flowchart TD
    A["User hoặc workload request"] --> B["Xác thực identity/token"]
    B --> C["Xác định trusted tenant<br/>và subject context"]
    C --> D["Authorization theo resource<br/>và quan hệ thực"]
    D --> E["Kiểm tra operation/purpose<br/>và điều kiện liên quan"]
    E --> F{"Tất cả đều đạt?"}
    F -->|"Không / chưa xác minh"| X["Không đọc/xuất dữ liệu<br/>audit tối thiểu"]
    F -->|"Có"| G["Query/execute theo scope<br/>có ràng buộc và version"]
~~~

### Positive và negative tests

- User A đọc dữ liệu của chính mình: cho phép nếu đủ điều kiện.
- User A sửa ID sang user B cùng tenant nhưng không có quyền: từ chối.
- User A đổi tenant query sang tenant B: từ chối.
- Worker không có purpose/tenant context đã xác minh: không tự dùng default tenant.
- Service token của staging gọi endpoint production: bị từ chối.
- Query trực tiếp bỏ qua API nhưng dùng service credential giới hạn: không thể đọc ngoài resource đã cấp.

**Không tiết lộ thêm trong lỗi:** Response cho thao tác trái quyền cần tránh xác nhận sự tồn tại của hồ sơ của người khác nếu điều đó không được phép. Không ghi toàn bộ dữ liệu mục tiêu vào error log.

## 11. Purpose limitation và dữ liệu cá nhân trong service-to-service

Một API `GetLearnerProfile` trả về tất cả trường có vẻ tiện lợi cho nhiều consumer. Nhưng nếu mọi service đều dùng cùng API và cùng token, việc giới hạn mục đích có thể bị bỏ qua.

### 11.1. API theo nhiệm vụ

Thay một endpoint toàn năng bằng các operation có schema rõ:

| Operation | Mục đích minh họa | Dữ liệu tối thiểu |
| --- | --- | --- |
| `ReadCourseProgress` | Hiển thị tiến độ cho học viên | Course reference, trạng thái, mốc hoàn thành |
| `SendLessonReminder` | Gửi nhắc lịch đã được xem xét | Contact và mã thông báo/template |
| `BuildRecommendationFeatures` | Tạo feature gợi ý khi đủ điều kiện | Selected interests, progress summary |
| `ExportDSARData` | Thực hiện yêu cầu quyền đã được duyệt | Phần dữ liệu thuộc scope case |
| `ApplyRetentionRule` | Xử lý bản ghi đến hạn | Dataset ref, subject/scope ref, rule version |

### 11.2. Gắn quyền với purpose nhưng không tin purpose tự khai

Nếu service muốn truy cập `P-RECOMMEND`, hệ thống phải kiểm tra workload có được giao purpose đó, dataset/operation thuộc phạm vi được duyệt và các điều kiện hiện tại đã thỏa mãn. Một trường `purpose_id` trong HTTP body không đủ để cấp quyền.

### 11.3. Không dùng quyền “read” để hợp thức hóa secondary use

Một event được tạo cho P-LEARN không tự được phép trở thành dữ liệu huấn luyện model mới. Security/Engineering có trách nhiệm thực thi gate; Product/Privacy xác định nhu cầu, căn cứ và điều kiện. Nếu chưa rõ, **chặn luồng mới có nguy cơ và chuyển review**, không tự đổi tên sang “cải thiện dịch vụ”.

## 12. Thiết kế vòng đời service account: từ tạo đến thu hồi

Một tài khoản kỹ thuật không có owner hoặc không biết vì sao được tạo sẽ dễ trở thành quyền vĩnh viễn. Chính sách cấp quyền phải xét cả **account lifecycle** và **data processing lifecycle**.

### 12.1. Quy trình cấp phát

1. **Đăng ký workload:** định danh service, môi trường, repository/deployment, owner chính và owner thay thế.
2. **Mô tả nhu cầu:** operation, dataset, tenant, purpose, recipient, tần suất và thời gian cần.
3. **Phân loại dữ liệu:** nhóm chủ thể, độ nhạy cảm và ảnh hưởng nếu bị lộ/sử dụng sai.
4. **Xác minh điều kiện:** Privacy/Legal và Data Owner đánh giá phần xử lý liên quan theo thẩm quyền.
5. **Thiết kế chính sách quyền:** IAM role, API scopes, field/row filters, network và keys.
6. **Review/phê duyệt:** tách yêu cầu với phê duyệt khi rủi ro cao, ghi lý do và người chịu trách nhiệm.
7. **Provision bằng cơ chế được quản lý:** ưu tiên identity ngắn hạn, credential không được chép thủ công.
8. **Kiểm thử:** test thao tác được phép và các thao tác phải bị từ chối.
9. **Ghi inventory:** owner, policy version, môi trường, expiry và trigger review.
10. **Vận hành/thu hồi:** giám sát hành vi, xoay vòng/chấm dứt credential và xử lý dữ liệu do workload tạo.

### 12.2. Trạng thái account

| Trạng thái | Ý nghĩa | Kiểm soát |
| --- | --- | --- |
| REQUESTED | Đang đề nghị tạo quyền | Chưa có credential dùng được |
| UNDER_REVIEW | Data Owner, Security, Privacy đang xét phạm vi | Không tự nâng thành approved |
| PROVISIONED | Identity đã được tạo đúng scope | Chưa nhất thiết được phép xử lý mọi dữ liệu |
| ACTIVE | Có workload và activity đã được duyệt | Monitoring, expiry/review |
| SUSPENDED | Bị tạm chặn do rủi ro, sự cố hoặc thiếu điều kiện | Không phát hành token mới; xử lý token còn sống tùy thiết kế |
| ROTATING | Đang thay khóa/token/cert theo quy trình | Không để bí mật cũ tồn tại ngoài thời hạn cần |
| DECOMMISSIONING | Đang bỏ workload và quyền liên quan | Dừng job, thu hồi và điều phối dữ liệu |
| REVOKED | Quyền/identity đã bị thu hồi theo scope | Kiểm tra token/session còn hiệu lực và đường bypass |

### 12.3. Owner phải là trách nhiệm thật

Owner chịu trách nhiệm xác nhận workload còn hoạt động, purpose còn cần thiết, quyền còn đúng, sự cố được xử lý và tài khoản được thu hồi khi dịch vụ ngừng. Một mailbox chung không có người chịu trách nhiệm không đủ để chứng minh quản trị.

### 12.4. Khi tổ chức thay đổi

Developer chuyển nhóm hoặc nhà thầu kết thúc không được làm service account “mồ côi”. Tài khoản kỹ thuật cần gắn với **đơn vị sở hữu hệ thống**, quy trình thay người phụ trách và rà soát khi ứng dụng/vai trò nghiệp vụ thay đổi.

## 13. Credential ngắn hạn và workload identity federation

### 13.1. Vì sao không nên nhúng secret lâu dài?

Một API key đặt trong file cấu hình hoặc environment có thể xuất hiện trong CI log, container image, backup, crash report, terminal history hoặc repository. Nếu khóa không hết hạn, nó có thể bị dùng từ nơi không còn thuộc môi trường được tin cậy.

**Ưu tiên khi nền tảng hỗ trợ:** workload được chứng thực bằng danh tính chạy thực tế; hệ thống IAM cấp token giới hạn audience, scope và thời gian. Token có vòng đời ngắn giúp giảm thời gian credential có ích sau khi bị lộ nhưng **không thay thế kiểm soát quyền**.

### 13.2. Kiểm tra các claim quan trọng

| Claim/ràng buộc | Vai trò |
| --- | --- |
| Issuer | Token xuất phát từ nhà cấp tin cậy |
| Audience | Token chỉ dùng cho API/tài nguyên dự kiến |
| Subject/workload identity | Là đúng workload/repository/namespace hoặc service |
| Scope/permission | Chỉ operation được cấp |
| Expiration/not-before | Token còn hiệu lực trong khoảng thời gian cho phép |
| Environment binding | Token của dev không dùng được ở prod |
| Tenant/resource restriction | Quyền không vượt tenant/dataset được duyệt |
| Proof of possession nếu áp dụng | Giảm khả năng token bị dùng lại bởi bên khác |

### 13.3. Các rủi ro federation

- Tin issuer nhưng không kiểm tra audience.
- Cho mọi nhánh trong repository quyền deploy production.
- Gán một namespace wildcard cho toàn bộ workload trong cluster.
- Bỏ kiểm tra `sub`/repository/environment claim dẫn tới impersonation.
- Lưu token ngắn hạn vào log rồi cấp quyền quá rộng trong thời gian nó còn sống.
- Dùng cùng identity cho cả job thử và job xử lý PII production.

### 13.4. Vòng đời certificate và mTLS

mTLS có thể giúp xác thực hai đầu service, nhưng certificate không tự cho biết **quyền dữ liệu**. Cần PKI/trust domain, rotation, thời hạn, chính sách nhận diện service và authorization riêng. Một service có chứng chỉ hợp lệ vẫn phải bị từ chối khi yêu cầu dữ liệu ngoài scope.

## 14. Quản lý secret khi hệ thống chưa hỗ trợ managed identity

Không phải hệ thống legacy hoặc vendor nào cũng cung cấp federation. Khi buộc dùng API key, password hoặc key pair:

- Lưu trong secret manager hoặc nơi quản lý được bảo vệ; không hardcode trong code, ảnh container, tài liệu hay file cấu hình chia sẻ.
- Có owner, scope, ngày review và vòng đời rotation/revocation được ghi nhận.
- Cấp theo **ứng dụng, môi trường và hoạt động**, tránh dùng chung giữa nhiều team.
- Hạn chế quyền đọc secret, ghi audit truy cập và phát hiện secret xuất hiện trong log/repository.
- Không truyền secret qua email/chat thường; bảo vệ đường cấp phát.
- Nếu có thể, ràng buộc IP/network hoặc recipient bổ sung, nhưng không coi IP allowlist là xác thực thay thế.
- Có playbook thu hồi khi lộ và kiểm tra token/session cũ còn hoạt động hay không.
- Kiểm soát backup của secret manager và người có quyền khôi phục.

### Tình huống: một key gửi email dùng chung năm hệ thống

Khi key bị lộ, tổ chức không biết workload nào đã sử dụng, khó khoanh vùng sự cố và không thể thu hồi riêng một hệ thống mà không ảnh hưởng tất cả. Một phương án tốt hơn là **credential theo service/tenant/scope** (khi vendor hỗ trợ) và audit per-application. Nếu vendor không hỗ trợ, ghi hạn chế này vào vendor risk register và áp dụng biện pháp bù trừ phù hợp.

## 15. Runtime authorization và nguy cơ TOCTOU

**TOCTOU (time-of-check to time-of-use)** xảy ra khi hệ thống kiểm tra quyền ở một thời điểm, nhưng thao tác xử lý thực sự diễn ra sau đó khi điều kiện đã thay đổi.

### 15.1. Ví dụ với consent

09:00 — Học viên đã đồng ý nhận gợi ý cá nhân hóa trong tình huống giả định. Job được enqueue.

10:00 — Học viên rút đồng ý.

23:00 — Worker chạy job cũ, dùng snapshot `GRANTED` từ 09:00 và xuất dữ liệu sang vendor.

**Lỗi:** Quyền của service account còn nguyên, nhưng **điều kiện cho hoạt động** đã không còn. IAM token hợp lệ không giải quyết điều đó.

### 15.2. Nguyên tắc xử lý

1. Có nguồn sự thật cho chính sách và trạng thái liên quan, với version đáng tin.
2. Consumer kiểm tra điều kiện hiện hành ngay trước side effect quan trọng.
3. State mới không bị event cũ đảo ngược một cách tùy tiện.
4. Retry/replay phải đánh giá lại quyền, purpose, tenant và recipient.
5. Nếu không thể xác minh, không fail-open cho hoạt động có điều kiện chưa đủ.
6. Không tạo backlog dữ liệu chưa được phép rồi “gửi bù” sau khi dependency khôi phục.
7. Đối với tác vụ có nghĩa vụ riêng như thực hiện quyền chủ thể, dùng policy/operation thích hợp, không dùng consent marketing làm điều kiện toàn cục.

### 15.3. Cần tính toán consistency thực tế

Phiên bản, transaction, policy engine, lock, idempotency và khả năng kiểm tra lại có thể kết hợp theo hệ thống. Một `if (isAllowed)` ở đầu hàm không bảo đảm không có race trước khi ghi dữ liệu hoặc gọi vendor.

## 16. Job, queue và batch: quyền không tự mang theo mãi mãi

Workload đọc event từ queue có thể không biết người tạo event, mục đích ban đầu hoặc việc chủ thể đã đổi lựa chọn. **Không nên cấp worker quyền xử lý tất cả vì nó chạy trong hệ thống nội bộ**.

### 16.1. Metadata cần được thiết kế

| Trường minh họa | Dùng để làm gì? | Cảnh báo |
| --- | --- | --- |
| event_id | Idempotency và truy vết | Không tự chứng minh thẩm quyền |
| tenant_ref | Ràng buộc tenant | Không tin giá trị do client tự khai |
| subject_ref | Scope chủ thể | Có thể vẫn là dữ liệu cá nhân cần bảo vệ |
| purpose_id | Xác định mục đích xử lý | Phải đối chiếu policy được duyệt |
| operation_id | Phân biệt read, export, delete | Không đổi operation âm thầm |
| policy_version | So với quyết định hiện hành | Version cũ có thể hết hiệu lực |
| created_at/expiry | Hạn của message | Timestamp không thay điều kiện pháp lý |
| recipient_ref | Đích được phê duyệt | Không được tự chọn endpoint mới |
| schema_version | Giới hạn field và consumer | Tránh đưa trường mới ra ngoài |

### 16.2. Ba nguyên tắc xử lý queue

**Producer chỉ phát nội dung được phép:** Không clone toàn bộ hồ sơ để sau này consumer tự lọc. Payload nên chỉ chứa những trường thật cần hoặc tham chiếu bảo vệ.

**Consumer có trách nhiệm độc lập:** Xác thực producer, tenant, mục đích, quyền xử lý hiện tại và trạng thái liên quan trước khi đọc/xuất thêm.

**Dead-letter queue cũng là nơi lưu dữ liệu:** Cần quyền truy cập, retention, xử lý replay, logging và xóa/giới hạn theo trường hợp. Không đặt DLQ thành kho chứa PII vĩnh viễn vì “cần debug”.

### 16.3. Idempotency chưa đủ

Idempotency giúp cùng instruction không bị thực hiện trùng ngoài ý định, nhưng không tự chứng minh instruction có quyền. Một message cũ có idempotency key chưa dùng vẫn có thể trái purpose mới; **phải xác minh scope trước side effect**.

### 16.4. Transactional outbox cũng chưa đủ

Outbox giúp phối hợp ghi dữ liệu và phát event đáng tin hơn, nhưng **không tự bảo đảm event được phép gửi cho vendor**, không tự xử lý withdrawal hoặc xóa mọi bản sao. Policy enforcement và đối chiếu kết quả vẫn cần thiết.

## 17. CI/CD, Dev/Test và service account production

Một CI runner có thể đọc source code, chạy dependency chưa tin cậy và tạo artifact. Nếu runner dev có quyền đọc production data hoặc key, người có quyền sửa test có thể kích hoạt thao tác production trái mục đích.

### Nguyên tắc phân tách

| Nhu cầu | Phương án |
| --- | --- |
| Pull request/test | Identity không có quyền prod; dữ liệu synthetic |
| Build artifact | Quyền tối thiểu cho registry/artifact, không gắn database credentials |
| Deploy staging | Identity/secret và tenant sandbox riêng |
| Deploy production | Quyền chuyên biệt, branch/review/approval gate theo rủi ro |
| Migration production | Identity tạm với permission chuyên biệt, backup/rollback/test |
| DR exercise | Scope và môi trường được đánh giá, không dùng prod dump làm fixture |
| Vendor sandbox | Key/recipient test riêng, không có side effect thật |

### Negative tests nên có

- Runner trên nhánh feature thử lấy secret prod: bị từ chối.
- Service token staging gọi API prod: bị từ chối.
- Identity deploy không có quyền đọc bảng PII production ngoài nhu cầu.
- Test không gọi được SMS/email production chỉ vì config fallback.
- Code build cố dump environment variables: không có production secrets được cung cấp.
- Tài khoản migration hết hạn/thu hồi không tiếp tục thao tác sau cửa sổ.

### Cẩn trọng với log và artifact

Credential hoặc bản ghi cá nhân có thể lọt vào terminal, artifact, container layer, snapshot và cache. Kiểm tra secret scanning, lifecycle và phạm vi người đọc. Xóa một file trong commit mới không tự xóa những bản sao đã được phân phối.

## 18. Các service dùng chung một credential: vì sao cần tránh?

### Tình huống

Ba microservice `web-api`, `analytics-worker` và `email-export` dùng chung `svc-platform-admin`, có quyền đọc/write tất cả dataset.

| Vấn đề | Hậu quả |
| --- | --- |
| Không phân biệt caller | Audit không thể xác định service nào thực hiện thao tác |
| Quyền lớn nhất được chia cho mọi service | Một lỗ hổng ở worker mở quyền toàn hệ thống |
| Không thu hồi riêng | Tắt key ảnh hưởng nhiều dịch vụ cùng lúc |
| Dùng chung giữa môi trường | Test có thể truy cập dữ liệu thật |
| Mục đích bị gộp | Job mới sử dụng dữ liệu dễ vượt purpose |
| Khó phân tầng rủi ro | Incident response không biết phạm vi thông tin bị ảnh hưởng |

### Thiết kế cải tiến

Tạo danh tính riêng `svc-web-api-prod`, `svc-analytics-prod`, `svc-email-prod` với quyền theo operation, resource, tenant, recipient và điều kiện. Ghi owner và đường cấp phép. Chỉ cho workload thực tế dùng identity của nó bằng federation/namespace/binding tin cậy.

### Ngoại lệ legacy

Nếu không thể tách ngay, ưu tiên giảm quyền account chung, phân tách đường mạng, giám sát endpoint/resource, áp dụng service-level authorization và kế hoạch migration có thời hạn. **Không coi rủi ro đã được xử lý chỉ vì đổi tên tài khoản chung.**

## 19. Privileged service account, break-glass và separation of duties

Một số tác vụ cần quyền nhạy cảm: schema migration, khôi phục backup, điều tra, xóa có phạm vi lớn, quản lý khóa. Không nên trộn vào quyền runtime thường trực.

### 19.1. Quản trị quyền đặc biệt

- Ghi rõ thao tác, dataset và thời gian cần.
- Người đề xuất và người phê duyệt tách nhau theo rủi ro.
- Dùng JIT/time-bound grant hoặc điều kiện truy cập ngắn hạn.
- Có kế hoạch rollback hoặc xử lý khi tác vụ thất bại một phần.
- Ghi metadata audit, người/workload, lý do, kết quả và kết nối tới case.
- Tự thu hồi khi công việc kết thúc; review quyền thực tế còn lại.

### 19.2. Break-glass không là đường vòng mặc định

Một cơ chế khẩn cấp cần được thiết kế **trước sự cố**, có xác thực, giới hạn, alert, owner và review sau sử dụng. Không dùng shared root password hoặc key backup để đáp ứng yêu cầu “cho debug nhanh” hằng ngày.

### 19.3. Tách nhiệm vụ trong DSAR

Người có quyền tạo request xóa không nên tự ý dùng service account xóa mọi hồ sơ. Quy trình cần **xác minh chủ thể, đánh giá phạm vi/quyền/ngoại lệ, thực thi theo dữ liệu, kiểm chứng và phản hồi** với trách nhiệm phân định.

## 20. Service account trong luồng DSAR

Khi một người yêu cầu truy cập, sửa hoặc xóa dữ liệu, service account có thể điều phối nhiều kho. Đây là những quyền có tác động lớn, cần **scope theo case thay vì quyền toàn năng không điều kiện**.

### 20.1. Chức năng khác nhau cần danh tính/quyền khác nhau

| Service/operation | Quyền hợp lý | Rủi ro cần phòng |
| --- | --- | --- |
| DSAR intake | Tạo case, ghi thời điểm và metadata cần thiết | Làm mất yêu cầu hoặc thu quá nhiều giấy tờ |
| Identity verification | Đánh giá yếu tố xác minh qua kênh phù hợp | Giả mạo requester, lộ dữ liệu người khác |
| Case policy review | Đọc quyền/ngoại lệ/retention đã được phê duyệt | Phê duyệt tự động ngoài điều kiện |
| DSAR export worker | Đọc đúng dataset và subject scope | Xuất nhầm tenant, ghi PII vào logs |
| Correction worker | Sửa phần được duyệt | Ghi đè bản ghi người khác |
| Deletion worker | Xóa/hạn chế theo dataset và retention | Xóa sai, bỏ sót downstream |
| Vendor orchestrator | Gửi instruction đến recipient được duyệt | Gửi tràn payload hoặc sai vendor |
| Verification worker | Đối chiếu bằng chứng sau thao tác | Gắn COMPLETED khi chỉ nhận ACK |

### 20.2. Identity của case không thay thế quyền của chủ thể

Một case có `subject_ref` nhưng có thể chứa dữ liệu người khác, ví dụ đơn hàng của người mua và người nhận. Cần kiểm tra quyền theo loại yêu cầu, từng dữ liệu, trường và bên nhận. Không trả toàn bộ hồ sơ chỉ vì requester sở hữu một ID.

### 20.3. Phân biệt trạng thái xử lý

| Trạng thái | Chứng minh | Không tự suy ra |
| --- | --- | --- |
| RECEIVED | Yêu cầu đã được ghi nhận | Quyền đã được xác minh |
| APPROVED_FOR_ACTION | Scope đã được phê duyệt | Mọi hệ thống đã xóa/trả |
| EXECUTED | Operation đã chạy tại nơi được kiểm tra | Các bản sao/vendor đã hoàn tất |
| PARTIAL/UNVERIFIED | Có nơi chưa xác minh hoặc lỗi | Được phép đóng case hoàn toàn |
| VERIFIED | Đã đối chiếu kết quả theo scope | Không còn bất kỳ bản sao không quan sát nào trên đời |

### 20.4. Khi dependency lỗi

Lỗi identity verification không cho phép tự xuất dữ liệu. Nhưng DSAR intake cần có cơ chế ghi nhận hoặc kênh dự phòng an toàn khi phù hợp, không khiến yêu cầu biến mất. Quy trình phải theo dõi deadline pháp lý thực tế và chuyển owner khi có nguy cơ trễ.

## 21. Quyền dữ liệu khi lưu, xóa và khôi phục backup

### 21.1. Retention service cần quyền hẹp hơn admin

Một retention worker thường cần:

- Đọc rule được phê duyệt và phiên bản rule.
- Xác định bản ghi đến hạn, scope, ngoại lệ hợp lệ.
- Thao tác xóa/hạn chế đúng dataset và tenant.
- Ghi kết quả tối thiểu, retry và báo lỗi.

Nó **không tự có quyền xóa toàn bộ dữ liệu production** hoặc bỏ qua legal hold. Quyền kỹ thuật phải phối hợp với quyết định retention do Product/Data Owner và Privacy/Legal xác minh.

### 21.2. Xóa ở database chính chưa đủ

Một lệnh `DELETE` có thể không tác động tới search index, cache, data warehouse, event replay, feature store, export, logs, vendor và backup. Các tài khoản xử lý từng nơi cần nhiệm vụ, phạm vi và bằng chứng riêng.

### 21.3. Khôi phục backup có thể khôi phục cả quyền cũ

Restore snapshot IAM/policy hoặc DB cũ có thể làm dữ liệu đã bị xóa/hạn chế xuất hiện lại, hoặc hồi sinh service account đã thu hồi. DR runbook nên có bước:

1. Đánh giá snapshot và phạm vi hoạt động được phép.
2. Khôi phục trong boundary và quyền phù hợp.
3. Áp dụng lại những quyết định quyền, consent/withdrawal, retention/xóa cần thiết.
4. Kiểm tra service principals, secrets, key và các grant đã thu hồi.
5. Test không có job cũ phát sinh xử lý mới ngoài scope.
6. Chỉ mở dịch vụ sau khi kiểm chứng các bất biến cần thiết.

### 21.4. Backup account có quyền nhạy cảm

Service backup thường cần đọc nhiều dữ liệu, do đó phải hạn chế nơi ghi, mã hóa, loại thao tác, khả năng restore, người có quyền, thời hạn và audit. Không dùng account backup để phục vụ API nghiệp vụ hoặc debug.

## 22. Quyền truy cập của vendor và service account bên thứ ba

### 22.1. Vendor không nên nhận credential chung của tổ chức

Khi vendor cần gọi API, hãy cấp identity/credential riêng cho **vendor, môi trường, tenant và operation** theo khả năng nền tảng, không chia sẻ key của backend chính hoặc tài khoản admin nội bộ.

### 22.2. Bốn kiểm soát bắt buộc phải xem xét

| Kiểm soát | Vì sao |
| --- | --- |
| Xác thực và ràng buộc recipient | Ngăn vendor khác/tenant khác dùng credential |
| Scope theo dữ liệu, hành động và mục đích | Không xuất hay sửa dữ liệu ngoài hợp đồng |
| Rotation/revocation và expiry | Có thể dừng truy cập khi sự cố hoặc kết thúc hợp đồng |
| Audit/reconciliation | Biết request đã gửi, thực thi và bên nhận thực tế |

### 22.3. Nếu vendor có subprocessor

Đánh giá data flow, role, mục đích, access, vị trí lưu, hỗ trợ quyền và retention theo quy định áp dụng. Không mặc nhiên chuyển cùng credential sang subprocessor không được xét. Dữ liệu mà vendor tiếp tục chia sẻ cần được quản trị và kiểm chứng theo chuỗi trách nhiệm.

### 22.4. Khi hợp đồng kết thúc

Thu hồi token, ngắt route/webhook, dừng job export, xóa secret trong secret manager theo quy trình, kiểm tra các bản sao và instruction trả/xóa dữ liệu phù hợp. **Thu hồi service account không tự chứng minh vendor đã xóa dữ liệu nhận trước đó.**

## 23. Logging, monitoring và audit cho non-human identities

Tài khoản dịch vụ chạy tự động, có thể tạo hàng triệu request; log toàn bộ body vừa tốn tài nguyên vừa tạo rủi ro PII mới.

### 23.1. Log metadata gì?

| Trường gợi ý | Công dụng | Giới hạn |
| --- | --- | --- |
| occurred_at | Dòng thời gian | Thời điểm cũng có thể giúp liên kết người |
| workload_ref | Workload gọi | Không ghi credential |
| environment/tenant_ref | Cô lập vùng và phạm vi | Phân quyền audit theo tenant |
| operation_id | Phân biệt đọc, xuất, xóa | Không ghi payload |
| dataset_ref/purpose_id | Hiểu hoạt động dữ liệu | Không khẳng định legal basis chỉ từ nhãn |
| policy_version | Truy vết quyết định | Cần giữ source và lịch sử policy |
| decision/reason_code | Cho phép, từ chối, review | Không trả dữ liệu nhạy cảm trong reason |
| recipient_ref | Theo dõi bên nhận | Không nhúng URL có token |
| correlation_ref | Nối request–job–vendor | Identifier này có thể còn là dữ liệu liên kết |
| side_effect_status | Đã thực thi đến đâu | Không tự coi ACK là VERIFIED |

### 23.2. Ví dụ audit tối thiểu

~~~json
{
  "event": "DATA_ACCESS_DECISION",
  "occurred_at": "2026-11-30T09:00:00+07:00",
  "workload_ref": "svc-course-progress-prod",
  "environment": "production",
  "tenant_ref": "tenant-demo-A",
  "dataset_ref": "DS-LEARN-PROGRESS",
  "operation": "READ_PROGRESS",
  "purpose_id": "P-LEARN",
  "policy_version": "v9",
  "decision": "ALLOW",
  "reason_code": "AUTHORIZED_SCOPE",
  "correlation_ref": "trace-demo-102",
  "recipient_ref": "internal-progress-api",
  "side_effect_status": "EXECUTED"
}
~~~

Đây là bản ghi giả lập. Các `*_ref`, timestamp và trace có thể liên kết tới cá nhân; phải có mục đích, quyền đọc, bảo vệ và retention phù hợp. Không ghi `Authorization` header, access token, raw request/response, địa chỉ email hoặc tiến độ học chi tiết vào log audit chung.

### 23.3. Tín hiệu giám sát quan trọng

- Service account truy cập dataset chưa từng dùng.
- Identity staging sử dụng tại production.
- Token từ workload/vùng không phù hợp.
- Role/grant được mở rộng sau deploy mà không có approval.
- Số lần `EXPORT` hoặc `DECRYPT` tăng bất thường.
- Quyền truy cập ngoài tenant hoặc purpose bị chặn.
- Service account lâu không dùng nhưng vẫn có privilege cao.
- Dữ liệu được chuyển tới recipient/endpoint chưa nằm trong data map.
- Credential lộ trong repository, CI log hoặc crash dump.
- Job xóa/DSAR thực thi một phần hoặc replay dữ liệu cũ.

### 23.4. Thiếu log không đồng nghĩa không có xử lý

Khi điều tra, phải biết audit có bao phủ **database, API, queue, client-side SDK, KMS, vendor và đường export** hay không. Một event `DENY` ở API không chứng minh một SDK browser chưa gửi dữ liệu tới bên thứ ba.

## 24. Confused deputy, impersonation và token misuse

### 24.1. Confused deputy

Một service có quyền đọc mọi đơn hàng nhận tham số `customerId` từ client. Người dùng chỉ được xem đơn của mình nhưng sửa tham số sang người khác. Service account dùng quyền rộng để lấy dữ liệu và trả về.

**Điểm yếu:** Workload đã xác thực nhưng không đối chiếu **thẩm quyền của actor gốc và quan hệ với tài nguyên**. Không nên cho dịch vụ bỏ qua authorization chỉ vì nó nằm trong mạng nội bộ.

### 24.2. Service impersonation

Một attacker tạo workload đặt cùng tên với service tin cậy, hoặc dùng token bị đánh cắp. Nếu IAM binding chỉ dựa vào chuỗi `service_name` dễ giả, quyền có thể cấp sai.

**Cần kiểm tra:** issuer, subject, audience, environment, identity binding, thời hạn token và policy resource. Display name không phải bằng chứng danh tính.

### 24.3. Token replay

Một access token bị chép qua log hoặc cache; bên khác dùng lại trước khi token hết hạn. Giảm rủi ro bằng token ngắn hạn, audience đúng, kiểm soát scope, mạng/thiết bị hoặc proof-of-possession khi phù hợp, bảo vệ log và khả năng thu hồi. Không dùng token ngắn hạn làm lý do bỏ cảnh báo credential leakage.

### 24.4. Deputy chain giữa service

~~~mermaid
flowchart LR
    U["Actor người dùng"] --> A["API gateway"]
    A --> B["Service A<br/>identity A"]
    B --> C["Service B<br/>identity B"]
    C --> DB[("Dataset")]
    A -.-> X["Actor context được xác thực"]
    X -.-> B
    X -.-> C
~~~

Service B cần biết **đây là request được ủy quyền cho actor/scope nào**, thay vì chỉ tin Service A thuộc allowlist. Tùy kiến trúc có thể truyền delegated token, authorization context được ký hoặc tham chiếu tới policy server; không mù quáng chuyển token người dùng hoặc cho service A tự tạo bất kỳ claim nào.

### 24.5. Khi nào không cần actor người dùng?

Retention job, metrics aggregate hoặc backup có thể là **system-initiated operations**. Chúng vẫn cần một owner, purpose/condition và scope kỹ thuật riêng, không tự trở thành “user vô hình có toàn quyền”. Không giả mạo một userId để qua middleware authorization.

## 25. Policy-as-code minh họa: service account và data access contract

Mẫu dưới đây không gắn với công cụ IAM cụ thể. Nó biểu diễn **ý định kiểm soát** và những điều kiện phải kiểm thử, không tự tạo quyền pháp lý.

~~~yaml
principal_id: "svc-learning-recommender-prod"
principal_type: "workload_identity"
environment: "production"
service_owner: "Learning Product Platform"
security_owner: "Platform Security"
workload_binding:
  namespace: "learning-prod"
  service_name: "recommendation-worker"
  trusted_issuer_ref: "approved-prod-identity-provider"
  allowed_audiences:
    - "internal-feature-store"
purpose:
  purpose_id: "P-RECOMMEND"
  privacy_review_ref: "pending_real_review"
  condition_policy_ref: "consent_if_applicable"
permissions:
  - operation: "READ_APPROVED_FEATURES"
    dataset_ref: "DS-COURSE-FEATURES"
    allowed_fields:
      - "progress_summary"
      - "selected_interests"
    subject_scope: "authorized_subject"
    tenant_scope: "verified_tenant"
    recipients:
      - "internal-recommendation-service"
    permitted_effects:
      - "compute_recommendation"
    prohibited_effects:
      - "bulk_export"
      - "marketing_profile_without_review"
credential_controls:
  prefer_short_lived_credentials: true
  require_audience_and_subject_validation: true
  prohibit_shared_admin_token: true
  separate_from_staging: true
authorization:
  server_side_enforcement: true
  deny_by_default: true
  require_current_processing_conditions: true
  recheck_before_external_side_effect: true
  versioned_policy: true
data_protection:
  minimize_payload: true
  no_raw_pii_in_logs: true
  approved_storage_only: true
  encryption_and_key_controls: "per_approved_architecture"
lifecycle:
  review_on_owner_change: true
  review_on_new_purpose_or_field: true
  revoke_when_workload_retired: true
  expired_grant_behavior: "DENY"
tests:
  - "wrong_tenant_denied"
  - "unknown_purpose_denied"
  - "unexpected_field_denied"
  - "staging_token_rejected_in_production"
  - "consent_withdrawal_blocks_related_job"
  - "vendor_export_not_allowed"
approval:
  data_owner: "PENDING"
  security: "PENDING"
  privacy_legal: "PENDING"
  deployment_gate: "NOT_APPROVED_FOR_PERSONAL_DATA"
~~~

### Cách đọc mẫu

- **Principal và workload binding:** Ai thật sự chạy với danh tính này?
- **Permissions:** Thao tác nào, dataset/field và tenant/chủ thể nào?
- **Purpose:** Hoạt động xử lý nào đang được thực hiện; quyền/điều kiện đã được xác minh chưa?
- **Credential controls:** Credential có bị dùng lại ở môi trường khác không?
- **Tests:** Có bằng chứng chặn những đường trái phạm vi không?
- **Approval:** `PENDING` nghĩa là chưa cho phép xử lý dữ liệu cá nhân thật trong phạm vi được đề xuất.

Một file policy dù viết đầy đủ **không có tác dụng nếu không được gắn với enforcement points**. Product/Data Owner/Privacy cần định nghĩa và phê duyệt các điều kiện liên quan; Security/Engineering triển khai và chứng minh.

## 26. Giả mã TypeScript: chặn xử lý theo danh tính, dữ liệu và mục đích

Mẫu sau thể hiện một cổng kiểm tra trừu tượng, nơi workload đã được xác thực nhưng chưa được mặc nhiên đọc dữ liệu. Nó **không** thay thế một implementation đã được threat-model và kiểm thử.

~~~typescript
type Principal = {
  workloadId: string;
  environment: string;
  verified: boolean;
};

type DataIntent = {
  operation: "READ" | "WRITE" | "EXPORT" | "DELETE";
  tenantRef: string;
  subjectRef: string;
  datasetId: string;
  fields: string[];
  purposeId: string;
  recipientId: string;
  caseRef?: string;
};

type Decision =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "DENY"; reason: string }
  | { kind: "REVIEW"; reason: string };

async function decide(
  principal: Principal,
  intent: DataIntent
): Promise<Decision> {
  if (!principal.verified) {
    return { kind: "DENY", reason: "UNVERIFIED_WORKLOAD" };
  }

  const grant = await getCurrentGrantForWorkload(
    principal.workloadId,
    principal.environment
  );
  if (!grant) {
    return { kind: "DENY", reason: "NO_ACTIVE_GRANT" };
  }
  if (!grant.allowsOperationResourceAndFields(intent)) {
    return { kind: "DENY", reason: "OUTSIDE_RESOURCE_SCOPE" };
  }
  if (!await trustedTenantAndSubjectCheck(principal, intent)) {
    return { kind: "DENY", reason: "TENANT_OR_SUBJECT_MISMATCH" };
  }

  const policy = await getApprovedProcessingPolicy(intent.purposeId);
  if (!policy) {
    return { kind: "REVIEW", reason: "POLICY_UNKNOWN" };
  }
  if (!policy.permits(intent)) {
    return { kind: "DENY", reason: "PURPOSE_OR_RECIPIENT_MISMATCH" };
  }
  const conditions = await checkCurrentProcessingConditions(
    policy, intent
  );
  if (conditions !== "SATISFIED") {
    return {
      kind: conditions === "UNAVAILABLE" ? "REVIEW" : "DENY",
      reason: "PROCESSING_CONDITIONS_NOT_SATISFIED"
    };
  }

  return { kind: "ALLOW", policyVersion: policy.version };
}

async function perform(
  principal: Principal,
  intent: DataIntent
) {
  let decision: Decision;
  try {
    decision = await decide(principal, intent);
  } catch {
    decision = { kind: "REVIEW", reason: "DEPENDENCY_FAILURE" };
  }
  auditDecisionMetadataOnly(principal, intent, decision);
  if (decision.kind !== "ALLOW") {
    return { status: "NOT_EXECUTED" };
  }

  // Thực tế phải xử lý race/TOCTOU ở điểm side effect.
  // Recheck hoặc transaction/version binding được yêu cầu.
  return executeScopedWithVersionCheck(
    principal, intent, decision.policyVersion
  );
}
~~~

### Điểm cần review trước production

| Kiểm soát | Vấn đề nếu bỏ qua |
| --- | --- |
| Token signature/issuer/audience | Bên khác có thể mạo danh workload |
| Server-side tenant/subject binding | Đọc hoặc xóa nhầm người |
| Resource/field allowlist | Dữ liệu được đọc/truyền quá mức |
| Purpose/condition check | Xử lý sai mục đích dù có quyền kỹ thuật |
| Policy và choice version | Job cũ vượt trạng thái mới |
| Transaction/recheck gần side effect | Quyền bị thay đổi giữa check và use |
| Recipient authorization | Export tới vendor sai |
| Idempotency/replay control | Job trùng hoặc sự kiện cũ gây tác động |
| Safe error handling | Error làm lộ dữ liệu hoặc fail-open |
| Test/audit | Không có bằng chứng về kiểm soát hiệu quả |

**Giới hạn của ví dụ:** Chưa có schema validation, cryptographic verification, trust bootstrap, rate limiting, row/column policy implementation, transaction thật, kiểm tra người đại diện, retention/exception logic hay chi tiết luật. Không copy-paste sử dụng như một hệ cấp phép hoàn chỉnh.

## 27. Incident response khi service account bị lộ hoặc lạm dụng

### 27.1. Dấu hiệu

- Service identity gọi API từ vị trí/network khác thường.
- Một workload nhỏ đột nhiên xuất nhiều dataset hoặc hàng loạt object.
- Token/API key xuất hiện trong repository hoặc log.
- Có `Decrypt` trên khóa không gắn với activity thông thường.
- Service account truy cập dữ liệu nhạy cảm không có task tương ứng.
- Một credential cũ tiếp tục được dùng sau khi workload đã retire.
- Vendor token được gọi từ endpoint hoặc tenant không được phê duyệt.

### 27.2. Quy trình xử lý

1. **Triage:** Xác minh nguồn cảnh báo, loại account, scope, mức quyền và dữ liệu có thể bị ảnh hưởng.
2. **Containment:** Hạn chế/thu hồi credential hoặc grant theo phương án rủi ro; không mở quyền tạm không kiểm soát.
3. **Thu thập bằng chứng tối thiểu:** Timeline, identity, resource, action, recipient, policy version, kết quả và điểm mù.
4. **Đánh giá blast radius:** IAM roles, service account dùng chung, secrets copy, active sessions, downstream vendors.
5. **Kiểm tra dữ liệu cá nhân:** Nhóm chủ thể, loại dữ liệu, khả năng truy cập hoặc tiết lộ, điều gì đã được xác minh.
6. **Phối hợp Privacy/Legal:** Xem tác động và nghĩa vụ pháp lý, thời hạn báo cáo/thông báo theo trường hợp áp dụng.
7. **Khắc phục nguyên nhân:** Sửa permission, identity binding, code, secret handling, egress và monitoring.
8. **Khôi phục có kiểm soát:** Cấp credential mới đúng phạm vi, kiểm tra job/message cũ và test chống tái diễn.
9. **Đóng và theo dõi:** Bằng chứng điều đã xử lý, điểm chưa rõ, owner và lịch review.

### 27.3. Không xóa bằng chứng điều tra tùy tiện

Việc thu hồi khóa hay xóa secret có thể cần thực hiện nhanh, nhưng log và bằng chứng phục vụ điều tra phải được giữ theo quy trình có thẩm quyền, trong phạm vi tối thiểu và được phân quyền. Không sao chép toàn bộ hồ sơ cá nhân vào công cụ chat để “chứng minh dữ liệu đã bị đọc”.

### 27.4. Rotation không giải quyết mọi tác động đã có

Thay khóa không làm dữ liệu đã xuất ra ngoài quay lại. Đánh giá request trước thời điểm rotation, bên nhận, các bản sao downstream và khả năng người khác đã giữ dữ liệu. Khi cần, phối hợp vendor và quy trình quyền/sự cố tương ứng.

## 28. Case study A — Service account phân tích vượt mục đích

### Bối cảnh

Một nền tảng EdTech có `svc-learning-analytics` để tính tỷ lệ hoàn thành khóa học. Nó dùng một token có quyền đọc `users`, `course_progress`, `support_tickets` và `payments` vì ban đầu đội phát triển muốn “tránh lỗi permission”. Sau đó một analyst dùng cùng service account để xuất dữ liệu sang công cụ AI bên ngoài nhằm dự đoán nguy cơ bỏ học.

### 28.1. Rủi ro

| Điểm yếu | Hậu quả tiềm năng |
| --- | --- |
| Quyền `SELECT` toàn bộ schema | Lấy thêm dữ liệu không cần cho analytics |
| Shared identity | Không phân biệt pipeline nào tạo export |
| Không có purpose gate | Hoạt động dự đoán/AI được thực hiện không qua review |
| Không có recipient allowlist | Dữ liệu đi tới dịch vụ ngoài chưa đánh giá |
| Audit chỉ ghi `svc-learning-analytics` | Khó biết actor và job thực tế |
| Có dữ liệu ticket hỗ trợ | Dữ liệu nhạy cảm/người thứ ba có thể bị đưa vào model |

### 28.2. Thiết kế cải tiến

1. Data Owner xác nhận output phân tích thật sự cần: tỷ lệ hoàn thành theo khóa và thời gian.
2. Privacy/Legal đánh giá hoạt động đào tạo/prediction/AI riêng nếu được đề xuất.
3. Engineering tạo view/aggregate có field tối thiểu cho `svc-course-metrics`.
4. Identity `svc-model-experiment` (nếu có) không được dùng dữ liệu thật trước review và điều kiện tương ứng.
5. Egress allowlist và credential vendor được kiểm soát theo operation.
6. Log được ghi với workload/job ref, purpose, dataset và recipient, không raw PII.
7. Kiểm tra/khắc phục những bản xuất đã xảy ra theo quy trình thích hợp.

### 28.3. Test

- `svc-course-metrics` không `SELECT` bảng ticket hoặc payments.
- Không thể đổi tham số `purpose_id` để truy cập dữ liệu khác.
- Không có token của analytics được phép gọi export vendor AI.
- Dữ liệu aggregate không cho truy vấn nhóm quá nhỏ nếu rủi ro nhận diện chưa được xử lý.
- Audit xác định job nào thử đọc dữ liệu cấm, không chứa hồ sơ học viên.

### Bài học

**Quyền xử lý nghiệp vụ phải hẹp hơn quyền kết nối database.** Một service kỹ thuật có thể chạy đúng token nhưng sai mục đích.

## 29. Case study B — SaaS nhiều tenant bị lỗi confused deputy

### Bối cảnh

Một API xuất báo cáo phục vụ trường học A và B. `svc-report-export` có quyền đọc toàn bộ database. Frontend truyền `tenantId` và `studentId` trong request. Backend tin `tenantId` từ client, chỉ kiểm tra người gọi đã đăng nhập.

Một người thuộc tenant A gửi request với `tenantId=B` và một `studentId` có thể đoán. API dùng service account để lấy bản ghi của B rồi đóng gói báo cáo.

### Phân tích

| Lớp | Điều đã có | Điều bị thiếu |
| --- | --- | --- |
| Authentication | User đăng nhập và service có token hợp lệ | Không đủ chứng minh quan hệ user–tenant B |
| Authorization | Service có `SELECT` | Không có subject/tenant binding |
| Data scope | Có studentId | Không ràng buộc resource với người được phép |
| Export | Có chức năng tạo file | Không giới hạn dữ liệu và bên nhận đúng scope |
| Logging | Có request success | Có thể không phát hiện nhầm tenant |

### Phương án sửa

1. Xác minh actor với tenant từ context có thẩm quyền, không lấy tenant tự do từ request.
2. Kiểm tra quan hệ actor–student hoặc vai trò giáo viên trong tenant có quyền.
3. Database/API enforce tenant/row/field policy, không chỉ dựa service account toàn quyền.
4. Tài khoản export không được cấp quyền schema/admin dư.
5. File export có TTL, bảo vệ đường tải và chỉ chứa dữ liệu đã duyệt.
6. Negative tests gồm wrong tenant, same ID across tenant, direct API và forged role.
7. Điều tra các bản export đã phát sinh nếu phát hiện rò rỉ thực tế.

### Test trọng tâm

Tạo `student-demo-1007` trong cả tenant A và B. User A được phép xuất dữ liệu thuộc A, nhưng mọi request trỏ sang B phải **không đọc/trả dữ liệu B**. Dùng dữ liệu giả để tránh rủi ro trong kiểm thử.

## 30. Case study C — CI token bị dùng để đọc production

### Bối cảnh

Một CI runner dùng chung cho build và deploy. Để thuận tiện, token có quyền đọc production database được gắn vào mọi job. Một pull request từ nhánh thử có đoạn script in environment variables và thực hiện request tới bảng `customers`.

### Mối nguy

Người có thể thay đổi script test đã gián tiếp có khả năng dùng quyền production. Token có thể lộ qua artifact, cache hoặc log; dữ liệu cá nhân có thể bị đọc dù repository là private.

### Kiểm soát

| Khu vực | Biện pháp |
| --- | --- |
| PR runner | Không cấp production credential, chạy trên identity riêng |
| Deployment | Chỉ nhánh/approval được phê duyệt nhận identity deploy có scope |
| Database | Runtime/deploy không dùng cùng quyền; không cho CI `SELECT *` PII |
| Build logs/artifacts | Không chứa secrets, scan và retention |
| Token | Audience, TTL, workload identity binding, revocation |
| Monitoring | Cảnh báo request dữ liệu từ CI hoặc vị trí không phù hợp |
| Incident | Thu hồi, kiểm tra scope và những dữ liệu có thể đã bị truy cập |

### Kết quả mong đợi

Một PR không được phép đọc production secrets ngay cả khi cố tình viết mã để lấy; một job deploy được phê duyệt không mặc nhiên đọc hồ sơ khách; bằng chứng truy cập và quyền được quản lý theo từng workload.

## 31. Case study D — DSAR deletion worker bị lỗi phạm vi

### Bối cảnh

Một hệ thống xử lý yêu cầu xóa dữ liệu dùng `svc-deletion` có quyền xóa mọi tenant. Khi một case yêu cầu xóa hồ sơ marketing của một cá nhân, worker đọc một `subject_id` thiếu tenant và gọi xóa cho tất cả nguồn chứa ID đó. Hai tenant khác nhau có cùng ID nội bộ.

### Những gì có thể xảy ra

- Xóa nhầm bản ghi của người không gửi yêu cầu.
- Xóa cả chứng từ hoặc dữ liệu thuộc nghĩa vụ giữ hợp lệ.
- Xóa dataset bên ngoài mục đích marketing.
- Kết quả vendor ACK bị coi là VERIFIED.
- Worker retry có thể nhân rộng sai phạm vi.

### Cải tiến

1. Case có danh tính/đại diện được xác minh và scope được phê duyệt.
2. Dùng subject reference với tenant và data lineage có thẩm quyền.
3. Worker có quyền theo dataset/operation thích hợp, không dùng database root.
4. Ràng buộc request ID, policy version, exception và idempotency.
5. Có dry-run/preview metadata và guardrail cho thao tác không thể đảo ngược khi phù hợp.
6. Phân biệt xóa dữ liệu, hạn chế xử lý và giữ hợp lệ theo từng record.
7. Theo dõi kết quả từng downstream và vendor, không tự đóng case.
8. Kiểm thử wrong-subject, wrong-tenant, duplicate, partial failure và restore.

### Bài học

**Quyền xóa có thể gây hậu quả lớn không kém quyền đọc.** Service account thực hiện quyền chủ thể phải được phân quyền chính xác theo case, không được mặc định thao tác rộng chỉ vì mục đích của workflow là bảo vệ quyền.

## 32. Ma trận kiểm thử service account và quyền dữ liệu

Một bộ kiểm thử tốt cần chứng minh không chỉ rằng service hoạt động khi đủ quyền, mà còn rằng **nó không thể xử lý dữ liệu ngoài quyền khi lỗi, bị giả mạo hoặc cấu hình sai**.

| Mã | Tình huống thử | Kết quả mong đợi |
| --- | --- | --- |
| SA-01 | Workload có identity đúng và operation hợp lệ | Chỉ thao tác trên dataset/field/tenant đã duyệt |
| SA-02 | Không có token hoặc token giả | Từ chối, không lộ dữ liệu |
| SA-03 | Token hết hạn | Từ chối; không tự gia hạn bằng secret không được duyệt |
| SA-04 | Token từ issuer khác | Từ chối |
| SA-05 | Token có audience sai | Từ chối dù signature hợp lệ |
| SA-06 | Token staging gọi API prod | Từ chối |
| SA-07 | Service đổi environment claim không có thẩm quyền | Không vượt được binding |
| SA-08 | Service không có quyền một dataset | Không đọc được, kể cả qua API khác |
| SA-09 | Service chỉ có READ thử UPDATE/DELETE | Từ chối |
| SA-10 | Service đọc cột ngoài allowlist | Không được trả hoặc đưa vào log |
| SA-11 | Service có quyền một tenant thử tenant khác | Từ chối |
| SA-12 | User A dùng service API để đọc hồ sơ B | Từ chối theo actor–subject authorization |
| SA-13 | Caller tự đặt purpose_id khác | Không tự cấp quyền mới |
| SA-14 | Purpose chưa được duyệt | BLOCK/REVIEW, không thực thi side effect |
| SA-15 | Consent UNKNOWN cho hoạt động cần consent | Không xử lý hoạt động đó |
| SA-16 | Consent WITHDRAWN sau khi enqueue | Consumer recheck và không thực thi trái phạm vi |
| SA-17 | Event GRANTED cũ đến muộn | Không đảo ngược trạng thái mới |
| SA-18 | Queue replay message hết TTL | Không tạo side effect trái policy |
| SA-19 | Worker có policy service timeout | Không fail-open với dữ liệu chưa xác minh |
| SA-20 | API gọi recipient/vendor chưa duyệt | Không xuất dữ liệu |
| SA-21 | Webhook vendor giả mạo | Không cập nhật trạng thái hay thực thi lệnh |
| SA-22 | Service account gọi KMS key khác | Decrypt bị từ chối |
| SA-23 | Runner CI pull request đọc prod secret | Không có quyền |
| SA-24 | Key bị revoke nhưng session còn sống | Kiểm tra đường thu hồi/giảm tác động theo thiết kế |
| SA-25 | Role grant được mở rộng không có approval | Phát hiện drift và chặn theo quy trình |
| SA-26 | Job migration dùng runtime identity | Không có DDL/admin ngoài phạm vi |
| SA-27 | Retention worker thử xóa legal-hold record | Không xóa trái quyết định được xác minh |
| SA-28 | DSAR worker dùng subject ID thiếu tenant | Không thao tác nhầm người |
| SA-29 | Vendor trả ACK cho delete | Không đánh dấu VERIFIED |
| SA-30 | Xóa chính xong nhưng search index lỗi | Ghi PARTIAL và xử lý tiếp theo scope |
| SA-31 | Restore snapshot có role/token cũ | Không hồi sinh quyền đã thu hồi ngoài điều kiện |
| SA-32 | Service cũ ngừng sử dụng vẫn còn credential | Discovery/review/disable theo lifecycle |
| SA-33 | Error handler in request/token | Secret/PII không xuất hiện trong log |
| SA-34 | Một service bị xâm nhập cố dùng identity service khác | Identity binding và quyền scope ngăn leo thang |
| SA-35 | Resource ID trùng giữa hai tenant | Không đọc/xóa nhầm dữ liệu khác tenant |
| SA-36 | Vendor credential offboard đã thu hồi | Không còn thao tác API/bản xuất mới |

### Cách quan sát hiệu quả

| Điểm kiểm soát | Bằng chứng cần tìm |
| --- | --- |
| IAM/identity provider | Grant, issuance, issuer/audience/subject, expiry |
| API gateway | Caller và scope đã xác minh, quyết định allow/deny |
| Database | Resource/row/column được truy cập trong phạm vi test |
| Queue/worker | Event version, retry, side effect được thực thi hay chặn |
| KMS/secrets | Key được cấp/đọc/decrypt bởi danh tính đúng |
| Vendor | Recipient, payload/operation, ACK và outcome |
| Audit/logging | Có decision/outcome metadata mà không lưu raw PII |
| DR/restore | Grant và dữ liệu bị xóa/hạn chế không bị tái sinh trái phạm vi |

Không kết luận “không có truy cập” chỉ vì một log ứng dụng không ghi event. Cần đánh giá độ bao phủ của audit và nơi có thể xảy ra side effect. Các test phải dùng **dữ liệu giả lập, tenant mẫu và identity thử** khi có thể, không tự tạo rủi ro cho người dùng thật.

## 33. Quản trị drift, quyền mồ côi và định kỳ review

Quyền ban đầu phù hợp có thể trở nên quá rộng sau khi chức năng, chủ sở hữu và data flow thay đổi.

### 33.1. Trigger review

- Service thêm API, data field, dataset, tenant hoặc mục đích.
- Workload được chuyển sang môi trường mới hoặc tích hợp vendor.
- Tổ chức thêm subprocessor hoặc vùng lưu/truy cập.
- Nhân sự chủ trì/owner thay đổi, service được tách/gộp.
- Policy, điều kiện xử lý hoặc quyền của chủ thể thay đổi.
- Chức năng bắt đầu huấn luyện AI, profiling hoặc phân tích mới.
- Có incident, token leak, privilege escalation hoặc anomalous export.
- Service ngừng hoạt động, hợp đồng vendor hết hạn hoặc thay database.

### 33.2. Quyền mồ côi

Một service account không có owner, không có hoạt động được ghi nhận nhưng vẫn giữ permission `SELECT` hoặc `DECRYPT` là rủi ro. Cần quy trình discovery và validation trước khi thu hồi để tránh phá dịch vụ thiết yếu; nhưng **không vì khó truy nguồn mà để quyền vô thời hạn**.

### 33.3. Phân biệt ba câu hỏi review

1. **Có thực sự còn được dùng?** Kiểm tra deployment, job, logs và owner.
2. **Dùng có đúng hoạt động được duyệt không?** So data map, purpose, dataset, recipient và actual access.
3. **Quyền có thể giảm không?** Chia role, rút DDL/admin, giới hạn row/field, thời gian, vùng hoặc identity.

### 33.4. Chính sách hết hạn review

Không tự áp một chu kỳ chung cho mọi tài khoản nếu tổ chức chưa xác định. Dùng phân tầng rủi ro và trigger theo sự kiện; tài khoản có quyền export PII quy mô lớn hoặc decrypt cần kiểm tra sâu hơn tài khoản chỉ đọc metadata không nhạy cảm.

## 34. RACI: ai chịu trách nhiệm cho service account?

**R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông tin.** Bảng là minh họa, cần tách những quyết định khác nhau để mỗi decision có A rõ theo cơ cấu tổ chức.

| Hoạt động | Product/Data Owner | Privacy/Legal | Security/IAM | Engineering/Data | SRE/Platform | QA/Ops |
| --- | --- | --- | --- | --- | --- | --- |
| Mục đích và dữ liệu cần xử lý | A/R | C | C | C | I | I |
| Đánh giá căn cứ/điều kiện pháp lý | C | A/R | C | C | I | I |
| Định nghĩa ma trận quyền dữ liệu | A về nhu cầu | C | C/Reviewer | R | C | I |
| Thiết kế IAM/identity standard | C | C | A/R | R tích hợp | R hạ tầng | I |
| Tạo workload identity và role binding | I | I | C/Reviewer | R phần service | A/R phần provisioning | I |
| Triển khai API/row/field/tenant authorization | C | C | C/Reviewer | A/R | C | R kiểm thử |
| Thiết kế policy gate theo purpose/choice | A về nhu cầu | C/A về điều kiện | C | R | C | R kiểm thử |
| Kiểm soát keys/secrets và CI/CD | I | I | A về yêu cầu bảo mật | R dùng secret | R thực thi nền tảng | C |
| Quản trị DSAR case/ngoại lệ | C | A về phạm vi quyết định | C | R triển khai | R hạ tầng | R vận hành |
| Phát hiện/triage credential incident | I | C | A/R kỹ thuật | R hỗ trợ | R hỗ trợ | C |
| Quyết định nghĩa vụ thông báo | C | A/R | C cung cấp bằng chứng | I | I | I |
| Thu hồi service retired | A xác nhận không còn nhu cầu | C nếu có tác động quyền | C/Reviewer | R sửa phụ thuộc | A/R thu hồi | R xác minh |

### Tránh nhầm vai trò

- **Data Owner/Product** xác định chức năng, dataset và ai cần quyền phục vụ nghiệp vụ.
- **Privacy/Legal** đánh giá căn cứ, mục đích, minh bạch, quyền và ngoại lệ.
- **Security/IAM** định nghĩa tiêu chuẩn least privilege, identity và đánh giá kiểm soát.
- **Engineering/Data** triển khai authorization và kiểm tra ở điểm dữ liệu thật được xử lý.
- **SRE/Platform** vận hành credentials, policy binding, network, secrets và monitoring.
- **QA/Ops** test và theo dõi kết quả/điểm chưa xác minh.

Một tổ chức nhỏ có thể gộp người thực hiện, nhưng cần minh bạch **ai đề xuất, ai phê duyệt và ai kiểm chứng**, nhất là với quyền export, admin hoặc decrypt.

## 35. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng chung tài khoản admin cho mọi microservice | Một lỗi mở quyền toàn hệ thống | Identity riêng theo workload/purpose/environment |
| Cấp service `SELECT *` để đỡ lỗi | Đọc dữ liệu thừa, tăng blast radius | View, column/row policy, resource scopes |
| Có MFA/managed identity nên cho rằng privacy đã đạt | Quên mục đích và dữ liệu tối thiểu | Policy processing + business authorization |
| Tin tenantId do client gửi | IDOR/BOLA và cross-tenant leak | Trusted tenant/subject context phía server |
| Chỉ chặn ở frontend | Worker/API vẫn xử lý sai | Enforcement tại điểm đọc/xuất/ghi/xóa |
| Một purpose_id khai báo bất kỳ | Secondary use vượt điều kiện | Purpose policy được duyệt, binding theo service |
| Token không có audience hoặc expiry phù hợp | Token bị dùng lại ở API khác | Issuer/audience/TTL/scopes và binding |
| Dùng secret prod trong CI dev | Code test đọc dữ liệu thật | Identity/secret tách, PR không quyền prod |
| Hardcode key trong image/repo | Khó thu hồi, dễ phát tán | Secret manager/federation và scanner |
| Chỉ rotate secret khi phát hiện lộ | Cửa sổ rủi ro dài | Vòng đời rotation/revocation theo rủi ro |
| Cache consent cũ khi worker chạy | Xử lý sau withdrawal trái scope | Recheck tại side effect và version monotonic |
| Cho phép replay mọi DLQ event | Tái tạo hồ sơ đã bị xóa/hạn chế | Kiểm tra purpose/tenant/TTL/version khi replay |
| Coi database root là account runtime | Có quyền DDL, đọc/xóa tất cả | Tách runtime/migration/backup identities |
| Chỉ audit ở API, không audit đường direct DB | Thiếu bằng chứng truy cập | Coverage theo các điểm dữ liệu thực |
| Ghi token/request body khi lỗi | Lộ secret và PII qua logs | Structured metadata, redaction và canary tests |
| Vendor dùng credential của backend | Không tách trách nhiệm và thu hồi | Vendor-specific limited scopes |
| Thu hồi key rồi kết luận chưa có lộ dữ liệu | Dữ liệu đã xuất vẫn ở bên nhận | Đánh giá blast radius và downstream |
| Xóa record theo subject_id không có tenant | Xóa nhầm người | Scoped case authorization và tenant binding |
| RLS dựa session context có thể tự giả | Bypass row restriction | Trusted session binding, test pool và admin roles |
| Restore backup phục hồi quyền cũ | Account đã thu hồi hoạt động lại | Restore guard cho IAM/policy/secret |
| Role review chỉ dựa owner ký duyệt | Không đối chiếu actual access | Audit, negative tests và data map |
| Service hết dùng nhưng vẫn có permission | Quyền mồ côi tích lũy | Discovery, owner, decommission và revocation |

## 36. Bài tập thực hành

### Bài tập A — Thiết kế quyền cho dịch vụ nhắc lịch học

Nền tảng học muốn gửi nhắc lịch đã đăng ký. Worker cần contact phù hợp và mã lịch, không cần điểm bài kiểm tra, ngày sinh hay ghi chú hỗ trợ. Nhà cung cấp email có sandbox/production riêng.

**Yêu cầu:**

1. Lập service account, owner, workload binding, credential và environment.
2. Liệt kê actions, fields, dataset, subject/tenant và recipient được phép.
3. Phân biệt thông báo dịch vụ với marketing; ghi phần điều kiện cần Privacy/Legal xác minh.
4. Viết negative tests cho export field dư, sai tenant và token staging.
5. Thiết kế logging tối thiểu và offboarding credential/vendor.

**Gợi ý:** Một service được phép gửi reminder không tự được phép tạo marketing profile hoặc đọc toàn bộ thông tin học tập.

### Bài tập B — Một worker phân tích dùng role quá rộng

`svc-analytics` có quyền đọc toàn bộ kho CRM và data warehouse, trong đó có dữ liệu sức khỏe và ticket hỗ trợ. Công việc thật chỉ cần số lượng học viên hoàn thành một khóa.

**Yêu cầu:** Đề xuất view/aggregate, role mới, field/tenant policy, quyền đọc của analyst và kế hoạch giảm quyền không làm gián đoạn báo cáo. Nêu rủi ro khi nhóm Data muốn dùng thêm dataset cho model.

**Gợi ý:** Giảm chi tiết dữ liệu và tách purpose; role ít quyền giúp giảm rủi ro khi query hoặc ứng dụng sai.

### Bài tập C — Phân quyền API nhiều tenant

User A thuộc tenant A; một API service có quyền đọc toàn bộ record. Người dùng sửa `tenantId` và `recordId` để trỏ vào tenant B.

**Yêu cầu:** Vẽ luồng authentication/delegated context, xác định nguồn tenant có thẩm quyền, thiết kế row/field policy và viết sáu negative tests. Giải thích vì sao service token hợp lệ vẫn không đủ.

**Gợi ý:** Test cùng record ID ở hai tenant bằng dữ liệu giả; phải kiểm tra được quan hệ actor–resource phía server.

### Bài tập D — Xử lý consent sau khi job đã được enqueue

Một job quảng cáo vào queue lúc 09:00 khi có GRANTED version 8; học viên rút consent lúc 10:00 thành WITHDRAWN version 9; worker chạy lúc 23:00.

**Yêu cầu:** Thiết kế source of truth, logic version, consumer recheck, idempotency, hành vi khi policy service timeout và audit outcome. Giải thích vì sao quyền service account không tự quyết việc gửi event.

**Gợi ý:** Không replay theo snapshot cũ nếu điều kiện xử lý hiện tại không còn; đồng thời không chặn các chức năng độc lập có căn cứ riêng.

### Bài tập E — Credential production xuất hiện trong CI log

Một access token production của `svc-payment` xuất hiện trong log từ runner PR. Chưa biết token đã bị dùng chưa, scope có quyền đọc một số dữ liệu đơn hàng.

**Yêu cầu:** Viết kế hoạch containment, rotation/revocation, kiểm tra sessions, log và downstream, đánh giá dữ liệu có thể bị ảnh hưởng, phối hợp Security/Privacy/Legal và kiểm soát chống tái diễn.

**Gợi ý:** Không khẳng định chưa bị lộ chỉ vì không có log truy cập đầy đủ. Không gửi token thật vào báo cáo sự cố.

### Bài tập F — DSAR worker xóa nhầm hồ sơ

Hai tenant có cùng subject_id nội bộ. Worker nhận case xóa hồ sơ quảng cáo ở tenant A nhưng không ràng buộc tenant, còn role của nó cho `DELETE` mọi dataset.

**Yêu cầu:** Thiết kế scope theo case, loại operation và dataset, kiểm soát ngoại lệ giữ hợp lệ, bước verify và xử lý khi vendor/index lỗi. Viết test wrong tenant, duplicate, stale policy và restore.

**Gợi ý:** Xóa là quyền đặc biệt cần chính xác; không đóng case khi một bên mới ACK.

### Bài tập G — Vendor hết hợp đồng nhưng service token vẫn sống

Nhà cung cấp BI không còn được dùng. Một API token do họ sử dụng vẫn có quyền đọc dữ liệu export, webhook chưa ngắt, warehouse còn các bản sao.

**Yêu cầu:** Lập checklist thu hồi identity, khóa, route, quyền, data return/deletion và bằng chứng; phân định cái gì là việc Security/IAM, cái gì thuộc Vendor Management/Privacy.

**Gợi ý:** Token thu hồi không làm dữ liệu đã xuất ở vendor biến mất; cần offboarding theo data lifecycle.

### Thang tự đánh giá

Chấm mỗi tiêu chí **0 = chưa có; 1 = mô tả được; 2 = có điều kiện, owner và bằng chứng kiểm chứng**.

| Tiêu chí | Minh chứng đạt mức 2 |
| --- | --- |
| Workload identity | Xác định đúng caller, issuer/audience/environment và lifecycle |
| Quyền dữ liệu | Action/resource/field/tenant/subject tối thiểu |
| Purpose và điều kiện | Không đánh đồng IAM với quyền xử lý, có review đúng vai trò |
| An toàn vận hành | CI/secrets/queue/vendor/backup không mở đường bypass |
| Test và bằng chứng | Có negative tests tại điểm side effect và audit tối thiểu |
| Quyền và sự cố | DSAR, retention, thu hồi/điều tra có owner và kết quả thực |

Mục tiêu tự học gợi ý **10/12 điểm**, không phải chứng nhận tuân thủ hay kiểm toán bảo mật hoàn tất.

## 37. Checklist trước khi cấp quyền service account

### Danh tính và phê duyệt

- [ ] Service/workload có owner chính, owner thay thế, môi trường và mục đích rõ.
- [ ] Có data inventory, dataset, nhóm chủ thể và phạm vi truy cập liên quan.
- [ ] Data Owner xác nhận nhu cầu; Privacy/Legal xem điều kiện xử lý khi cần.
- [ ] IAM/role/policy được review bởi người có thẩm quyền.
- [ ] Không dùng shared admin/human identity thay thế workload identity khi tránh được.
- [ ] Credential có scope, audience, TTL và trust binding phù hợp.
- [ ] Prod và dev/test sử dụng identities/secrets khác nhau.

### Quyền và data plane

- [ ] Action chỉ gồm READ/WRITE/EXPORT/DELETE/DECRYPT thật sự cần.
- [ ] Resource, schema, object prefix và fields được giới hạn.
- [ ] Tenant, subject, quan hệ và recipient được xác minh từ nguồn đáng tin.
- [ ] Không tin purpose_id, tenantId, userId hoặc role client tự khai.
- [ ] Đã kiểm tra authorization tại API/database/queue/storage phù hợp.
- [ ] Service không có quyền admin/DDL ngoài nhiệm vụ.
- [ ] Điều kiện xử lý được kiểm tra độc lập với quyền kỹ thuật.
- [ ] Có chính sách khi consent/purpose đổi, message cũ và policy service lỗi.

### Vòng đời và bảo vệ

- [ ] Token/secret không có trong source, log, image, artifact hoặc chat.
- [ ] Có rotation, expiry, revoke và playbook lộ credential.
- [ ] Không có quyền mồ côi sau retire, thay người phụ trách hoặc thay vendor.
- [ ] Queue, DLQ, logs, warehouse, feature store và backup được xem trong data map.
- [ ] DSAR, retention và xóa dùng case/dataset scope và theo dõi per-system.
- [ ] Restore không làm sống lại grants/credential đã bị thu hồi trái thiết kế.
- [ ] Khi vendor offboard, credential và dữ liệu còn lại đều có kế hoạch.

### Kiểm thử và vận hành

- [ ] Positive tests cho chức năng được phép và negative tests cho sai tenant/field/operation.
- [ ] Có thử token sai issuer/audience, hết hạn và sai môi trường.
- [ ] Đã thử IAM/policy dependency failure và hành vi deny/review đúng scope.
- [ ] Audit có identity, operation, resource, reason, outcome nhưng không raw PII.
- [ ] Có cảnh báo grant drift, bất thường export/decrypt và credential leak.
- [ ] Có người chịu trách nhiệm residual risk và ngày review.
- [ ] Thay đổi data field, purpose, vendor, workload hoặc policy kích hoạt đánh giá lại.

### Chuỗi truy vết bắt buộc

Một reviewer độc lập có thể chọn bất kỳ `svc-*` và lần theo:

**Workload/owner → trusted identity → grant → action/resource/field → tenant/subject → purpose/condition → điểm thực thi → logs/tests → dữ liệu downstream → revocation/expiry → người chịu trách nhiệm**.

Nếu không tìm ra một mắt xích, trạng thái tương ứng phải là **chưa xác minh hoặc cần khắc phục**, không tự đánh dấu PASS vì tên account có chữ `secure`.

## 38. Câu hỏi tự kiểm tra

1. Vì sao service account đã xác thực không có nghĩa được phép đọc mọi dữ liệu?
2. Workload identity, service account, API key và access token khác nhau như thế nào?
3. Sáu chiều của một grant dữ liệu đầy đủ gồm những gì?
4. Khi nào RBAC là đủ, và khi nào cần thêm ABAC/ReBAC hoặc policy theo mục đích?
5. Một API service có quyền đọc DB toàn cục dễ gây confused deputy ra sao?
6. Vì sao `tenantId` từ client không tự chứng minh thẩm quyền?
7. Row-level security có thể bị bypass ở những điều kiện nào?
8. Managed identity có thay thế nguyên tắc least privilege không?
9. Token issuer, audience, subject và TTL quan trọng ra sao?
10. Vì sao role runtime và role migration cần tách?
11. Một quyền `DECRYPT` cho mọi khóa làm tăng rủi ro gì?
12. Job queue phải kiểm tra lại điều kiện xử lý vào lúc nào?
13. Có thể dùng snapshot GRANTED cũ sau withdrawal không?
14. Idempotency và transactional outbox giải quyết điều gì, chưa giải quyết điều gì?
15. Vì sao CI PR không nên có quyền đọc production secrets?
16. Shared service account làm việc điều tra lộ dữ liệu khó hơn thế nào?
17. Điều gì phân biệt quyền của DSAR intake worker và deletion worker?
18. Khi API vendor trả 202, kết luận nào là phù hợp?
19. Tại sao việc restore backup có thể làm sống lại cả dữ liệu và grant cũ?
20. Khi một secret bị lộ, vì sao rotation không đủ để kết luận không có tác động?
21. Audit log cần tránh ghi dữ liệu nào, và vì sao metadata vẫn có thể liên kết người?
22. Những trường hợp nào phải kích hoạt review service account?
23. Tại sao service account chưa dùng trong ba tháng không tự chứng minh an toàn?
24. Phân định vai trò Product/Data Owner, Privacy/Legal, Security/IAM và Engineering như thế nào?

**Hướng dẫn trả lời:** Quyền service account là quyền của workload trên thao tác/tài nguyên cụ thể, không thay business authorization hoặc điều kiện xử lý. Identity phải được xác minh, quyền hẹp theo dữ liệu và tenant, policy đúng mục đích, recheck trước side effect khi điều kiện có thể đổi. Credential ngắn hạn và rotation giảm rủi ro nhưng không bù quyền admin dư. DSAR/delete/retention cần scope theo quyết định hợp lệ và kiểm chứng downstream. Có thể điều tra từ audit metadata tối thiểu, nhưng không khẳng định điều nằm ngoài khả năng quan sát.

## 39. Tài liệu tham khảo và định hướng đọc thêm

1. **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** tham khảo các nhóm kiểm soát Access Control, Identification and Authentication, Audit and Accountability và quản lý hệ thống: [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
2. **NIST SP 800-63 — Digital Identity Guidelines:** nguồn để tìm hiểu các nguyên tắc xác thực và quản lý danh tính, áp dụng đúng phần phù hợp với workload/user identity: [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/).
3. **OAuth 2.0 và các RFC liên quan:** những khái niệm access token, scope, audience, authorization và các rủi ro token; cần tham khảo chuẩn/triển khai thực tế, tránh tự thiết kế giao thức token: [OAuth 2.0 RFC 6749](https://www.rfc-editor.org/rfc/rfc6749) và [Bearer Token RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).
4. **OWASP Cheat Sheet Series:** hướng dẫn kiểm soát truy cập, authentication, secrets management, logging, API security và xử lý lỗi: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
5. **NIST Privacy Framework:** khung quản trị rủi ro quyền riêng tư theo vòng đời xử lý, hữu ích khi thiết kế purpose và trách nhiệm giải trình: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
6. **Regulation (EU) 2016/679 (GDPR):** tham khảo Điều 5 về nguyên tắc xử lý, Điều 25 về bảo vệ dữ liệu theo thiết kế và mặc định, Điều 32 về bảo mật xử lý, cùng quy định về quyền, bên xử lý và chuyển dữ liệu khi liên quan: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
7. **Pháp luật bảo vệ dữ liệu cá nhân của Việt Nam và văn bản hướng dẫn có hiệu lực:** khi dùng service account xử lý dữ liệu người thật, phải kiểm tra quy định hiện hành theo hoạt động, vai trò, mục đích, quyền và phạm vi xử lý; tham khảo nguồn chính thức tại [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/) và [Công báo Chính phủ](https://congbao.chinhphu.vn/).

**Cách áp dụng:** Chuẩn kỹ thuật giúp xây IAM/API/database policy, nhưng không tự quyết mục đích, quyền hoặc căn cứ xử lý. Kiểm tra phiên bản tài liệu, cấu hình hệ thống và luật áp dụng tại thời điểm triển khai; ví dụ trong bài là đào tạo và cần được review trước sử dụng thực tế.

## 40. Ghi nhớ và thực hành tiếp theo

**Service account là một danh tính của workload, không phải giấy phép đọc, ghi, xuất hoặc xóa mọi dữ liệu trong hệ thống.** Quyền dữ liệu an toàn phải gắn đúng principal, hành động, tài nguyên, tenant/chủ thể, mục đích, điều kiện và thời gian; được kiểm tra tại nơi thao tác thực sự diễn ra, có log tối thiểu và khả năng thu hồi.

Trong dự án tiếp theo, chọn **một service account đang đọc dữ liệu cá nhân**, lập ma trận sáu chiều, vẽ ranh giới từ workload đến database/queue/vendor, giảm ít nhất **ba quyền thừa**, viết **năm negative tests**, mô phỏng **một token bị thu hồi và một job chạy sau khi điều kiện xử lý thay đổi**. Khi chứng minh được service không vượt phạm vi ngay cả lúc hệ thống lỗi, credential bị dùng sai hay job bị replay, bạn đã biến *Privacy by Design* thành **kiểm soát quyền dữ liệu có thể kiểm chứng cho service account**.
