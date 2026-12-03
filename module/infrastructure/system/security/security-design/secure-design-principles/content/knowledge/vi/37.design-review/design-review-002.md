# Liệt kê asset và trust boundary

Một quyết định kiến trúc chỉ có thể được đánh giá về bảo mật khi nhóm thiết kế biết rõ **đang bảo vệ cái gì**, **tài sản nằm ở đâu**, **ai có thể tác động tới nó**, **dữ liệu đi qua những thành phần nào** và **ở đâu mức bảo đảm về danh tính, dữ liệu hoặc quyền thay đổi**. Nếu không liệt kê đầy đủ asset và trust boundary, các biện pháp như xác thực, phân quyền, mã hóa hay giám sát có thể được áp dụng sai vị trí: API bên ngoài được bảo vệ nghiêm ngặt nhưng queue nội bộ chấp nhận command giả; database được mã hóa nhưng file export ở object storage lại công khai; người dùng tenant A không truy cập trực tiếp dữ liệu B nhưng có thể tải bản sao qua cache chung.

Trong chương **Design review** của module **Security Design – Secure Design Principles**, việc **liệt kê asset và trust boundary** là đầu vào cho threat modeling, lựa chọn kiểm soát, định nghĩa bất biến bảo mật và tiêu chí kiểm thử trước khi triển khai. Bài học vận dụng các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, **giảm bề mặt tấn công** và đánh giá quyết định kiến trúc dựa trên bằng chứng.

> Asset inventory trả lời câu hỏi “Điều gì cần bảo vệ?”; trust boundary map trả lời “Khi nào một yêu cầu, dữ liệu hoặc danh tính phải được xác minh lại?”. Hai danh mục phải liên kết với nhau bằng luồng dữ liệu và quyền truy cập cụ thể, không chỉ tồn tại như hai bảng độc lập.

Bài viết dùng ví dụ xuyên suốt về một **nền tảng học trực tuyến đa tenant**. Người học đăng nhập, xem khóa học và tiến độ; quản trị viên tổ chức xuất báo cáo; hệ thống có API, identity provider, queue, background worker, database, object storage, analytics và nhà cung cấp email. Mọi tên và cấu hình trong ví dụ là giả định để học thiết kế, không phải thông tin về một hệ thống production thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích asset, security objective, data classification, ownership, trust boundary và data flow.
2. Liệt kê cả tài sản hữu hình, logic, dữ liệu, danh tính, secret, cấu hình, chuỗi cung ứng và khả năng khôi phục.
3. Phân biệt asset, component, data store, entry point, actor, trust assumption và security control.
4. Xây dựng asset inventory có ID, owner, mục đích, phân loại, vị trí, luồng dữ liệu, quyền truy cập, vòng đời và bất biến cần bảo vệ.
5. Vẽ sơ đồ ngữ cảnh và data-flow diagram có đánh dấu process, data store, external entity và ranh giới tin cậy.
6. Nhận diện ranh giới giữa client/server, user/workload, các service, tenant, cloud account, control plane/data plane, queue/worker và bên thứ ba.
7. Chỉ ra việc cùng công ty, cùng mạng hoặc cùng cluster không tự tạo quyền tin cậy.
8. Liên kết từng luồng qua boundary với identity, authentication, authorization, scope, integrity, confidentiality, audit và failure behavior.
9. Suy ra threat scenario có thể kiểm thử từ bảng asset–flow–boundary và ưu tiên những vấn đề có tác động lớn.
10. Tạo đầu ra design review dùng được cho triển khai, kiểm thử, vận hành và cập nhật khi kiến trúc thay đổi.

## 2. Asset là gì trong security design?

**Asset** là bất kỳ thứ gì có giá trị cần được bảo vệ khỏi sự tiết lộ, sửa đổi, lạm dụng, gián đoạn hoặc mất khả năng khôi phục. Giá trị có thể nằm ở dữ liệu, tính đúng của quyết định, khả năng cung cấp dịch vụ, danh tính, uy tín, bằng chứng hay đặc quyền điều khiển.

Không nên hiểu asset chỉ là “máy chủ và database”. Trong kiến trúc hiện đại, nhiều tài sản quan trọng không phải là một server độc lập.

| Loại asset | Ví dụ | Điều cần bảo vệ |
|---|---|---|
| Dữ liệu nghiệp vụ | Hồ sơ học viên, điểm, tiến độ | Bí mật, đúng phạm vi tenant, toàn vẹn |
| Dữ liệu nhạy cảm | Email, dữ liệu thanh toán, báo cáo cá nhân | Quyền riêng tư, quyền truy cập, thời hạn lưu |
| Danh tính | User, service principal, session | Không bị giả mạo, không bị lạm quyền |
| Quyền và chính sách | IAM role, authorization rules | Không bị mở rộng trái phép, có version/audit |
| Secret và khóa | Signing key, DB credential, API token | Bí mật, vòng đời, thu hồi, sử dụng đúng mục đích |
| Dữ liệu cấu hình | Feature flag, routing, tenant mapping | Không bị đổi ngoài quy trình |
| Mã nguồn và artifact | Repository, image, dependency, SBOM | Nguồn gốc, tính toàn vẹn, cập nhật an toàn |
| Dữ liệu trung gian | Queue message, cache, temp file | Scope, thời hạn, replay, nội dung |
| Bằng chứng và audit | Security event, policy decision, trace | Tính toàn vẹn, tính đầy đủ, quyền đọc |
| Hạ tầng và dịch vụ | API, queue, network, KMS, IdP | Khả dụng, cô lập, khôi phục |
| Khả năng vận hành | Backup, restore key, runbook, recovery plan | Phục hồi đúng và an toàn |
| Quan hệ tin cậy | Delegation grant, mTLS trust root, token issuer | Không bị mạo danh hoặc chuyển quyền sai |

Một asset có thể có nhiều bản sao và hình thức biểu diễn. Ví dụ dữ liệu tiến độ học tập xuất hiện đồng thời trong database chính, cache, event stream, báo cáo CSV, hệ thống analytics, backup và log debug. **Liệt kê database chính không có nghĩa đã liệt kê toàn bộ asset dữ liệu đó.**

## 3. Asset, component và boundary khác nhau thế nào?

Ba khái niệm thường bị trộn lẫn:

- **Asset:** thứ có giá trị cần bảo vệ, chẳng hạn dữ liệu học viên hoặc signing key.
- **Component:** thành phần xử lý, lưu hoặc truyền asset, chẳng hạn Learning API, Export Worker, object storage.
- **Trust boundary:** điểm chuyển giữa các miền có giả định, chủ thể hoặc mức bảo đảm khác nhau, chẳng hạn client → API hoặc producer → queue consumer.

Ví dụ: một file báo cáo chứa thông tin học viên là asset; Report Export Worker là component tạo file; đường worker → object storage là một trust boundary cần chính sách xác thực và quyền ghi. Object storage tự nó cũng là hạ tầng quan trọng, đồng thời các access policies và encryption keys của nó cũng là asset riêng.

### 3.1. Không đồng nhất host với quyền sở hữu dữ liệu

Một service có thể được một nhóm vận hành nhưng lưu dữ liệu do nhóm khác sở hữu. Owner của component chịu trách nhiệm vận hành, owner của dữ liệu chịu trách nhiệm yêu cầu xử lý; hai vai trò có thể khác nhau.

### 3.2. Asset không chỉ là thông tin được lưu

Một **quyết định phân quyền chính xác**, **đường dẫn khôi phục an toàn**, **chứng cứ audit đầy đủ** hay **khả năng ngăn export trái phép** cũng là giá trị cần bảo vệ. Liệt kê asset tốt phải bao gồm cả các tính chất và khả năng mà hệ thống phải duy trì.

## 4. Xác định phạm vi trước khi liệt kê

Asset inventory không cần bao quát toàn bộ doanh nghiệp trong một design review nhỏ, nhưng phải **đủ rộng để không bỏ lỡ tác động của thay đổi**.

Ví dụ một thay đổi “thêm chức năng tải báo cáo học tập” cần xem xét tối thiểu:

1. Dữ liệu học tập ở nguồn.
2. Danh tính người yêu cầu và quyền với tenant.
3. API tạo yêu cầu và authorization policy.
4. Queue/job state và workload identity.
5. Worker đọc dữ liệu và tạo file.
6. Object storage, encryption và download link.
7. Cache, analytics hoặc notification có nhận kết quả.
8. Audit, log, trace và alert liên quan.
9. Retention, xóa file, quyền riêng tư, backup và rollback.
10. Bên thứ ba nhận dữ liệu hoặc hỗ trợ chuyển phát nếu có.

**Phạm vi review** nên ghi rõ chức năng, môi trường, tenant, loại dữ liệu, sơ đồ phụ thuộc, phiên bản thiết kế và các hạng mục cố ý chưa xem xét.

### 4.1. Câu hỏi chốt phạm vi

- Thay đổi tạo thêm **đường vào** nào?
- Có thêm **cách đọc hoặc xuất dữ liệu** nào?
- Có thêm **quyền, secret hoặc workload identity** nào?
- Dữ liệu có tạo bản sao, dữ liệu dẫn xuất hoặc lưu ngoài vùng quản lý cũ không?
- Tác vụ có thể chạy bất đồng bộ sau khi actor đổi quyền không?
- Có bên thứ ba, SaaS, cloud account hoặc môi trường mới không?
- Nếu thay đổi thất bại, component nào bị ảnh hưởng?
- Có trạng thái/quyền cũ mà phiên bản mới không hiểu không?

## 5. Thu thập asset theo nhiều hướng

Chỉ hỏi “Hệ thống dùng những database nào?” sẽ bỏ sót nhiều tài sản. Nên khảo sát theo **dữ liệu, danh tính, quyền, lưu trữ, luồng xử lý, vận hành và chuỗi cung ứng**.

### 5.1. Theo dữ liệu

Bắt đầu từ các object nghiệp vụ: user, course, enrollment, grade, progress, payment, export. Hỏi dữ liệu được thu ở đâu, ai xử lý, tạo bản sao nào, có retention bao lâu và có quyền xóa/ẩn danh hay không.

### 5.2. Theo hành động

Liệt kê các hành động có tác động cao: đăng nhập, cấp role, tạo tenant, export dữ liệu, đổi email, reset credential, deploy, đổi cấu hình, rotate key, restore backup. Mỗi action sẽ tiết lộ những asset và security decision liên quan.

### 5.3. Theo identity và quyền

Liệt kê principal là user, support agent, admin, robot, workload identity, CI job, external integration, emergency access. Với mỗi principal ghi scope, issuer, audience, privilege và vòng đời. Một credential có thể là asset nhạy cảm dù không được lưu trong database nghiệp vụ.

### 5.4. Theo dữ liệu ngoài đường chính

Xem queue, DLQ, cache, search index, CDN, temporary object, file export, report attachment, email, analytics events, logs, traces, crash dumps, backups và staging. Đây là nơi dữ liệu nhạy cảm hay bị bỏ sót khỏi design review.

### 5.5. Theo khả năng phục hồi

Xác định backup, khóa giải mã backup, bản sao cấu hình, runbook, recovery image, break-glass account và hệ thống cung cấp chính sách/identity. **Backup không khôi phục được vì thiếu khóa** là một lỗi bảo vệ asset, dù mọi database chính vẫn đang được mã hóa.

## 6. Phân loại asset bằng các mục tiêu bảo vệ

Một asset có thể cần nhiều mục tiêu bảo vệ đồng thời:

| Mục tiêu | Câu hỏi | Ví dụ |
|---|---|---|
| Confidentiality | Ai không được biết nội dung hoặc metadata? | Không lộ email và điểm của tenant B |
| Integrity | Điều gì không được thay đổi sai? | Grade không bị worker khác sửa |
| Availability | Khi nào tài sản phải sẵn sàng? | API học tập hoạt động khi báo cáo quá tải |
| Authenticity | Có chắc nguồn/danh tính đúng không? | Event role grant từ service được phép |
| Accountability | Có truy vết được actor, action và outcome? | Biết ai khởi tạo một bản export |
| Privacy | Dữ liệu có được xử lý đúng mục đích và phạm vi? | Không dùng audit data cho marketing |
| Recoverability | Có khôi phục an toàn khi sự cố? | Restore file và quyền với state đúng |
| Non-repudiation theo ngữ cảnh | Có đủ chứng cứ cho hành động quan trọng? | Phiên bản policy và quyết định đã ký/ghi audit |

Không nên áp đặt mức độ nghiêm trọng cho asset chỉ theo tên. Một file tiến độ tổng hợp đã được ẩn danh đúng cách có thể có rủi ro khác bản export gồm tên/email và ghi chú nhạy cảm. Độ nhạy phụ thuộc **nội dung, khả năng liên kết, số lượng, người nhận và hậu quả**.

### 6.1. Ví dụ phân loại

| Asset | Confidentiality | Integrity | Availability | Ghi chú |
|---|---|---|---|---|
| Access token | Rất cao | Cao | Theo khả năng refresh | Token lộ có thể cho phép hành động |
| Kết quả học tập cá nhân | Cao | Cao | Trung bình | Liên quan quyền riêng tư và quyết định học tập |
| IAM policy | Trung bình về nội dung | Rất cao | Cao | Sửa sai có thể mở rộng quyền |
| Audit trail | Cao tùy dữ liệu | Rất cao | Cao | Cần chứng minh tính đầy đủ và nguồn gốc |
| Marketing preferences | Cao nếu liên kết danh tính | Cao | Trung bình | Sai trạng thái có thể xử lý dữ liệu trái lựa chọn |
| Backup encryption key | Rất cao | Rất cao | Rất cao khi khôi phục | Mất key có thể làm mất khả năng phục hồi |
| Public course catalog | Thấp nếu thực sự công khai | Cao | Cao | Data public vẫn cần chống sửa sai |
| CI deployment credential | Rất cao | Rất cao | Theo release | Có thể thay artifact production |

Những mức đánh giá này chỉ mang tính minh họa; tổ chức cần định nghĩa taxonomy, tiêu chí và risk owner rõ.

## 7. Mẫu asset inventory đủ để review

Một bảng asset chỉ có tên và owner thường không đủ. Mẫu sau thể hiện các trường hữu ích:

| Trường | Ý nghĩa |
|---|---|
| asset_id | ID ổn định, không phụ thuộc tên display |
| asset_name/type | Tên và nhóm asset |
| business_value | Tại sao quan trọng, chức năng phụ thuộc |
| owner / custodian | Người quyết định yêu cầu và người vận hành |
| data_classification | Độ nhạy và quy tắc xử lý |
| security_objectives | Confidentiality, integrity, availability... |
| location/copies | Nơi ở chính và bản sao |
| producer/source | Nguồn tạo ra asset |
| consumers | Ai đọc, sửa, xuất, nhận |
| allowed_purposes | Mục đích được sử dụng |
| principal_permissions | Những danh tính/role được phép thao tác |
| retention/expiry | Vòng đời và cơ chế xóa |
| backup/recovery | Cách bảo vệ và phục hồi |
| trust_boundaries | Các boundary asset đi qua |
| threats/invariants | Những sai lệch không được xảy ra |
| evidence/tests | Test chứng minh kiểm soát |
| owner_review_date | Thời điểm cần xác minh lại |

### 7.1. Ví dụ một bản ghi

~~~yaml
asset_id: ASSET-LEARNING-REPORT-001
name: "Báo cáo tiến độ học tập của tenant"
type: "derived-data-artifact"
owner: "learning-domain"
custodian: "report-export-platform"
classification: "confidential-personal-data"
security_objectives:
  - confidentiality
  - integrity
  - privacy
  - accountability
sources:
  - "authorized-learning-progress-view"
locations:
  - "temporary-object-storage"
  - "backup-or-replica-if-applicable"
allowed_purpose: "tenant-learning-progress-report"
allowed_consumers:
  - "authorized-tenant-report-download"
retention_policy: "configured-per-approved-data-policy"
trust_boundaries:
  - TB-API-TO-WORKER
  - TB-WORKER-TO-STORAGE
  - TB-STORAGE-TO-DOWNLOAD
invariants:
  - "No cross-tenant data in content or metadata"
  - "No access after required revocation or expiry condition"
evidence:
  - "resource-authorization-decision"
  - "object-policy-negative-test"
  - "download-expiry-test"
~~~

Đây là dữ liệu mô tả học thuật; tên policy và storage thật phải được gắn theo triển khai. Đừng lưu mật khẩu, token hoặc key material trực tiếp trong asset inventory. Chỉ lưu **tham chiếu** tới secret management hoặc tài liệu có quyền xem phù hợp.

## 8. Tính cả các bản sao và dữ liệu dẫn xuất

Vòng đời dữ liệu hiện đại tạo nhiều bản sao:

~~~mermaid
flowchart LR
    U[Người dùng / API] --> D[(Primary DB)]
    D --> C[(Cache)]
    D --> Q[(Event Stream)]
    Q --> A[(Analytics Lake)]
    D --> W[Export Worker]
    W --> O[(Export Object)]
    O --> P[Download / Partner]
    D --> B[(Backups)]
    W --> L[(Logs / Traces)]
~~~

Một thiết kế chỉ bảo vệ Primary DB không tự bảo vệ các bản sao khác. Với mỗi bản sao, cần biết:

- Có dữ liệu cá nhân/nhạy cảm nào, ở độ chi tiết nào?
- Nó được tạo để phục vụ purpose nào?
- Có tenant scope và access policy riêng không?
- Có mã hóa, retention, expiry và xóa đúng không?
- Khi dữ liệu gốc bị sửa/xóa hoặc quyền thay đổi, bản sao xử lý ra sao?
- Có event/audit nào chứng minh việc tạo, chuyển và xóa bản sao?
- Bản sao có thể được dùng để suy ra thông tin mà nguồn không cho phép lộ không?

### 8.1. Asset ẩn trong metadata

Object key, error message, queue header, log line, trace tag và số lượng bản ghi có thể tiết lộ tenant ID, email, resource existence hoặc hoạt động nhạy cảm. Không xem metadata luôn là public. Liệt kê các metadata fields quan trọng như asset hoặc thành phần của data flow cần kiểm soát.

## 9. Trust boundary là gì?

**Trust boundary** là ranh giới mà tại đó giả định về nguồn dữ liệu, danh tính, quyền, mức kiểm soát hoặc khả năng bảo vệ **thay đổi**. Dữ liệu đi qua boundary cần được xác minh và chuyển đổi theo một security contract phù hợp.

Trust boundary **không nhất thiết là một đường network**. Một lời gọi hàm tới thư viện của bên thứ ba có thể đưa dữ liệu vào code không được kiểm soát như core module; một queue message nội bộ có thể mang field từ client; một người dùng cùng tenant có thể bị cấm xem dữ liệu của vai trò khác.

### 9.1. Những loại boundary thường gặp

| Boundary | Thay đổi điều gì | Kiểm soát cần xem |
|---|---|---|
| Browser/mobile → API | Input và danh tính client chưa tin cậy | AuthN, AuthZ, validation, CSRF/replay |
| Public network → gateway | Nguồn và lưu lượng không kiểm soát | TLS, rate-limit, ingress policy |
| Gateway → service | Chuyển security context qua hop | Verified identity, audience, propagation |
| Service A → service B | Workload identity và quyền action | mTLS/token, per-service AuthZ |
| Tenant A → shared processing | Phạm vi dữ liệu và quyền khác nhau | Tenant isolation, policy, data scope |
| Queue producer → consumer | Message async, replay, thiếu ngữ cảnh | Producer ACL, schema, provenance, idempotency |
| Application → database | Lớp logic sang nguồn dữ liệu có thẩm quyền | DB role, row/object-level authorization |
| Worker → object storage | Tạo bản sao/đường tải dữ liệu | Bucket policy, prefix, encryption, TTL |
| Control plane → runtime | Cấu hình/quyền thay đổi cách service chạy | Approval, IAM, audit, provenance |
| CI/CD → production | Artifact được phép thực thi | Signing/provenance, deploy authorization |
| Tổ chức → bên thứ ba | Khả năng kiểm soát dữ liệu giảm | Contract, data minimization, identity, ack |
| Người vận hành → tài nguyên production | Đặc quyền cao, thao tác thủ công | MFA, JIT, break-glass, audit |
| Identity provider → ứng dụng | Assertion danh tính được tin cậy | Issuer, audience, signature, subject mapping |
| Runtime → logging/telemetry | Dữ liệu có thể rời boundary bảo vệ chính | Redaction, access control, integrity |

### 9.2. Cùng mạng không đồng nghĩa cùng trust

Service Billing và Learning có thể chạy trong cùng cluster nhưng xử lý dữ liệu, owner, role và mục đích khác nhau. Một workload được mTLS xác thực là worker nội bộ vẫn chưa được cấp quyền đọc tất cả bảng Billing. **Authentication của một peer và authorization của hành động là hai kiểm tra khác nhau.**

### 9.3. Trust không bắc cầu mặc định

Nếu A có quyền gửi email qua B và B được phép sử dụng nhà cung cấp C, điều đó không nghĩa C có quyền đọc dữ liệu người dùng của A. Mỗi lần dữ liệu hay quyền được chuyển tiếp phải có quyết định về **recipient, purpose, scope, retention và tính hợp lệ của delegation**.

## 10. Xác định boundary từ luồng dữ liệu, không chỉ từ sơ đồ mạng

Một sơ đồ VPC có thể bỏ sót worker, webhook, file, queue và người vận hành. Vì vậy nên dùng **data-flow diagram (DFD)** có bốn loại đối tượng:

- **External entity:** actor hoặc hệ thống ngoài phạm vi xử lý được review.
- **Process:** service, worker, API, job hoặc hoạt động biến đổi.
- **Data store:** DB, queue, cache, object storage, backup.
- **Data flow:** yêu cầu, response, event, file, credential, data read/write.

Đánh dấu boundary khi flow đi qua vùng có khác biệt về quyền hoặc nguồn bảo đảm.

### 10.1. Sơ đồ ngữ cảnh (Level 0)

~~~mermaid
flowchart LR
    U[Người học / Admin] --> P[Nền tảng học trực tuyến]
    P --> I[Identity Provider]
    P --> E[Email Provider]
    P --> A[Analytics Provider]
    OP[Người vận hành] --> P
~~~

Ở mức này, platform là một khối. Nó giúp nhìn ranh giới ngoài tổ chức nhưng chưa đủ để đánh giá lỗi cross-tenant trong nội bộ.

### 10.2. DFD chi tiết (Level 1)

~~~mermaid
flowchart LR
    U[Browser / Mobile] --> G[Gateway]
    G --> API[Learning API]
    API --> ID[Identity / Policy]
    API --> DB[(Learning Database)]
    API --> Q[(Job Queue)]
    Q --> W[Export Worker]
    W --> DB
    W --> O[(Object Storage)]
    API --> N[Notification Service]
    N --> X[External Email Provider]
    API --> L[(Audit / Telemetry)]
    W --> L
    OP[Support Operator] --> S[Support Portal]
    S --> API
~~~

Từ Level 1 có thể đánh số các flow và boundary:

- TB-01: browser → gateway.
- TB-02: gateway → Learning API.
- TB-03: API → Identity/Policy.
- TB-04: API → queue và worker.
- TB-05: worker → database.
- TB-06: worker → object storage.
- TB-07: notification → provider bên ngoài.
- TB-08: support operator → support portal → API.
- TB-09: các service → audit pipeline.

### 10.3. Khi nào cần Level 2?

Với luồng rủi ro cao như export, grant role, payment hoặc key management, chia nhỏ process để thấy **authorization decision, commit point, outbox, retry, download gate và external side effect**. Ranh giới quan trọng có thể nằm *bên trong* một box Level 1.

## 11. Gắn thông tin cụ thể cho từng data flow

Một mũi tên trong sơ đồ không đủ. Mỗi flow nên có thông tin có thể sử dụng để review.

| Trường flow | Câu hỏi | Ví dụ |
|---|---|---|
| flow_id | Định danh liên kết diagram với bảng test? | DF-EXPORT-04 |
| source → destination | Ai tạo và ai nhận? | Report API → Job Queue |
| transport | HTTP, gRPC, queue, SQL, file? | Durable message |
| data_schema | Loại dữ liệu và trường quan trọng? | command_id, actor_ref, tenant_ref |
| classification | Mức nhạy cảm? | Internal + personal reference |
| identity | Ai được xác thực tại cạnh này? | workload/report-api |
| authorization | Hành động và scope nào được phép? | enqueue report.export for verified tenant |
| integrity | Message có thể bị sửa/replay không? | Producer ACL, event ID, schema version |
| confidentiality | Cần mã hóa hoặc lọc trường nào? | Không chứa raw token |
| retention | Dữ liệu nằm ở queue/DLQ bao lâu? | Theo approved policy |
| failure behavior | Khi target lỗi thì sao? | Retry bounded, no false completed |
| telemetry | Event/metric gì chứng minh? | outbox lag, command state, audit |
| trust_boundary | Flow vượt ranh giới nào? | TB-04 |

Nếu một trường quan trọng là **unknown**, không âm thầm điền bằng phỏng đoán. Ghi giả định, owner cần xác minh và ảnh hưởng của việc chưa biết tới quyết định thiết kế.

## 12. Asset owner, security owner và operator

Liệt kê asset cần biết **ai chịu trách nhiệm về quyết định**, không chỉ ai đang trả tiền cho tài nguyên.

| Vai trò | Trách nhiệm |
|---|---|
| Business/data owner | Giá trị, mục đích, mức độ nhạy cảm, phạm vi sử dụng |
| Service owner | Cấu trúc xử lý, API contract, reliability và cấu hình |
| Security owner | Security baseline, threat assumptions, phương án kiểm soát |
| Privacy/legal owner khi liên quan | Chính sách xử lý dữ liệu, nghĩa vụ và retention |
| IAM/Platform owner | Identity, role, keys, network, runtime controls |
| Incident/operations owner | Audit, detection, on-call, recovery |
| Reviewer | Kiểm tra bằng chứng, giả định và các ngoại lệ |
| Risk acceptor có thẩm quyền | Quyết định chấp nhận rủi ro tồn đọng trong phạm vi được giao |

Trong thiết kế phân tán, chủ dữ liệu có thể khác chủ service nhận dữ liệu. Một component được triển khai bởi team A không tự được quyền sử dụng dữ liệu thuộc domain B chỉ vì cả hai cùng công ty.

### 12.1. Kiểm tra owner không còn hoạt động

Các asset không có owner rõ ràng, repo không còn maintainer, secret do nhân viên đã nghỉ tạo hoặc backup không ai kiểm tra thường là rủi ro cao. Inventory nên hỗ trợ rà soát owner và vòng đời, không chỉ phục vụ một buổi review.

## 13. Liệt kê các asset danh tính và credential

Danh tính là một trong những asset bị bỏ sót khi chỉ nhìn dữ liệu nghiệp vụ.

### 13.1. Các loại principal

- Human user, tenant admin, support agent, platform operator.
- Service principal, workload identity, CI/CD identity, monitoring agent.
- Third-party integration identity, callback signer, partner service account.
- Emergency/break-glass account và role delegation.
- Machine certificate, signing key và trust root.
- Anonymous session/device identifier khi ảnh hưởng data access.

### 13.2. Các trường cần inventory

Với từng principal hoặc class, ghi issuer, subject/identity source, audience, environment, owner, quyền được cấp, tenant/resource scope, cách xác thực, thời hạn, rotation, revocation và nơi credential được sử dụng.

### 13.3. Không ghi secret trực tiếp

Asset inventory không phải secret vault. Chỉ lưu secret reference, rotation owner, security classification và kiểm soát truy cập. Nếu đưa token/plaintext credential vào tài liệu review chia sẻ rộng, chính inventory trở thành nguồn lộ secret.

### 13.4. Phát hiện quyền kế thừa quá rộng

Một worker dùng chung identity với admin service có thể có quyền không cần. Review nên hỏi: nếu credential worker bị lộ, attacker có thể truy cập tài sản gì qua từng trust boundary? Kết quả này thường quan trọng hơn việc token có hết hạn đúng hay không.

## 14. Asset là quyền và quyết định, không chỉ dữ liệu

Một số tài sản kiểm soát toàn bộ hệ thống:

- Chính sách AuthZ và tenant mapping.
- IAM trust policy cho phép assume role.
- Role binding và delegation grants.
- Feature flags bật/tắt đường nghiệp vụ hoặc audit.
- Cấu hình ingress, egress, route và service mesh.
- Retention, deletion, consent/purpose mapping.
- Alert routing, detection rules và on-call targets.
- Release approvals, artifact provenance, deployment permissions.
- KMS key policy và khả năng giải mã backup.
- DNS, signing trust root, certificate authority configuration.

**Integrity** của policy có thể quan trọng hơn confidentiality của chính file cấu hình. Ví dụ attacker không cần biết nội dung role policy nếu có thể sửa policy để cho phép wildcard permission. Design review phải chỉ rõ ai có quyền đổi, phê duyệt ở đâu, audit ra sao và rollback an toàn như thế nào.

## 15. Control plane và data plane là boundary khác nhau

**Data plane** là nơi các request và dữ liệu nghiệp vụ được xử lý. **Control plane** là nơi cấu hình, quyền, rollout, certificate, routing, secret hoặc policy được quản trị. Một kẻ tấn công kiểm soát control plane có thể thay đổi những điều kiện mà data plane dựa vào.

### 15.1. Ví dụ boundary

~~~mermaid
flowchart TD
    Dev[Developer / Maintainer] --> CI[Build & CI]
    CI --> REG[Artifact Registry]
    Admin[Platform Admin] --> CP[Deployment / IAM Control Plane]
    REG --> CP
    CP --> RUN[Runtime Services]
    RUN --> DB[(Business Data)]
    CP --> AUDIT[(Control-plane Audit)]
    RUN --> AUDIT
~~~

### 15.2. Những câu hỏi review

- Ai được đổi IAM policy và service account binding?
- Artifact được xác minh digest, provenance và release authorization thế nào?
- Pipeline build có secret/role production không?
- Config drift có được phát hiện và khôi phục không?
- Có thể tắt audit hoặc alert route mà không có bằng chứng ngoài chính hệ thống bị tắt không?
- Khi control plane bị lỗi, data plane có giữ nguyên quyền hay fail-open?

Không nên đặt toàn bộ tin cậy vào CI/CD chỉ vì pipeline do công ty vận hành. Đây là một trust boundary có quyền cao và có thể bị xâm nhập hoặc cấu hình sai.

## 16. Con người và quy trình vận hành là phần của sơ đồ

Các luồng dễ bị bỏ quên:

1. Support operator truy vấn trực tiếp DB để hỗ trợ khách hàng.
2. SRE dùng break-glass role khi production lỗi.
3. Developer tải snapshot production về máy cá nhân.
4. Nhân viên tạo file export thủ công gửi qua email.
5. Vendor support nhận log hoặc crash dump.
6. Người vận hành sửa feature flag để tắt một kiểm soát.
7. On-call dùng automation có quyền revoke token hoặc rollout.
8. Hệ thống ticket chứa thông tin chủ thể và attachment nhạy cảm.

Các hành động này có thể không xuất hiện trong data flow nghiệp vụ bình thường, nhưng vẫn đi qua ranh giới người dùng–hạ tầng–dữ liệu. Review cần xác định scope, approval, thời hạn quyền, audit, separation of duties và cách phục hồi.

## 17. Phân loại trust boundary theo nguyên nhân thay đổi mức bảo đảm

Một boundary có thể thuộc nhiều loại cùng lúc:

| Nguyên nhân | Ví dụ | Phép xác minh cần thiết |
|---|---|---|
| Danh tính chưa xác minh | Client → API | AuthN tại trusted boundary |
| Quyền khác nhau | API → billing records | Action/resource AuthZ |
| Người quản trị khác nhau | Tổ chức → SaaS provider | Contract, credential, evidence |
| Dữ liệu đổi độ nhạy | Raw records → aggregate report | Data minimization, inference risk |
| Diễn giải dữ liệu đổi | JSON từ user → internal command | Validation, provenance |
| Thời gian quyết định thay đổi | Enqueue → worker execution | Recheck auth, freshness |
| Môi trường đổi | Staging → production | Identity/environment isolation |
| Đường điều khiển đổi | CI → runtime config | Supply-chain verification |
| Tài nguyên lưu trữ đổi | DB → object/CDN | IAM, encryption, expiry |
| Chủ thể được đại diện đổi | Support actor → customer subject | Delegation scope và audit |
| Mục đích xử lý đổi | Learning data → marketing | Purpose/consent/policy checks |
| Trạng thái tin cậy đổi | Active token → revoked token | Revocation semantics |

Đánh số và mô tả boundary theo **nguồn và đích cụ thể**, không dùng tên quá tổng quát như “internal boundary” nếu bên trong có nhiều lớp khác biệt.

## 18. Ví dụ chi tiết: asset inventory cho nền tảng học trực tuyến

Giả sử nền tảng hỗ trợ hai tenant A và B; admin mỗi tenant được tải báo cáo tổng hợp riêng.

| Asset ID | Asset | Owner | Bảo vệ chính | Nơi tồn tại |
|---|---|---|---|---|
| AS-01 | Hồ sơ học viên | Learning domain | C/I/Privacy | Learning DB, backup |
| AS-02 | Tiến độ và điểm | Learning domain | C/I | DB, cache, report |
| AS-03 | User/workload identities | Identity team | Authenticity/I | IdP, workload authority |
| AS-04 | Tenant/role policy | IAM/security | I/Availability | Policy store, cache |
| AS-05 | Export command và job state | Reports team | I/Accountability | DB, outbox, queue |
| AS-06 | File báo cáo tạm | Learning/data owner | C/Privacy | Object storage |
| AS-07 | Signed link hoặc download grant | Reports/security | C/Integrity | Gateway, token/URL |
| AS-08 | Object storage IAM policy | Platform team | I | Control plane |
| AS-09 | Audit event | Security operations | I/Accountability | Event pipeline, audit store |
| AS-10 | Marketing contact & preferences | Privacy/marketing | C/I/Privacy | Preference service, provider |
| AS-11 | Runtime secrets | Platform/security | C/I | Secret manager |
| AS-12 | Build artifact/deployment policy | Platform/security | I | CI, registry, control plane |
| AS-13 | Backup và restore key | Platform/DR | C/I/Recovery | Backup/KMS |
| AS-14 | Operational logs/traces | Platform/security | C/I | Log and tracing platform |
| AS-15 | Support delegation/tickets | Support/security | C/I/Accountability | Support system |

Đây là **bản đầu**; khi review chi tiết, cần xác minh từng bản sao, loại dữ liệu, version policy, mọi actor được phép và retention. Không vì đã có asset ID mà coi thông tin đã được chứng thực.

### 18.1. Những asset thường bị quên trong ví dụ

- Dead-letter queue lưu message lỗi kèm identifiers.
- Một file tạm chưa được cleanup sau worker crash.
- URL tải đã copy vào email hoặc support ticket.
- Export file trong CDN cache.
- DB snapshot được tạo khi điều tra sự cố.
- Kết quả aggregate có thể làm lộ dữ liệu tenant nhỏ.
- Role của nhà cung cấp hỗ trợ lưu trữ.
- KMS key bị tắt khiến backup không thể restore.
- Worker credential đang dùng chung với một dịch vụ khác.

## 19. Trust boundary inventory tương ứng

| Boundary ID | Nguồn → đích | Rủi ro trọng tâm | Kiểm soát cần xác nhận |
|---|---|---|---|
| TB-01 | Browser → Gateway | Client spoof, input ác ý | Session AuthN, validation, rate control |
| TB-02 | Gateway → Learning API | Sai identity context, header giả | Trusted forwarding, AuthZ |
| TB-03 | API → Policy/IdP | Token sai audience, cache cũ | Issuer/audience, scope, fail-safe |
| TB-04 | API → Command DB/outbox | Enqueue trước khi kiểm tra quyền | Transaction ordering, command integrity |
| TB-05 | Queue → Export Worker | Producer giả, replay, tenant bị sửa | Producer AuthN, version, recheck |
| TB-06 | Worker → Learning DB | Đọc vượt scope bằng quyền hệ thống | DB role/row-level controls, queries |
| TB-07 | Worker → Object Storage | File public hoặc sai tenant | Prefix IAM, encryption, retention |
| TB-08 | Object Store → Downloader | Link chia sẻ sai scope | Download gate, URL TTL/revocation |
| TB-09 | Service → Audit Store | Event giả/thiếu, PII trong log | Provenance, durable outbox, redaction |
| TB-10 | Notification → Email Provider | Chia sẻ ngoài mục đích | Recipient/purpose policy, secure delivery |
| TB-11 | Support Portal → API | Nhân viên vượt quyền khách hàng | Delegation, approval, audit |
| TB-12 | CI/CD → Production Runtime | Artifact/config bị sửa | Provenance, deploy AuthZ, policy |
| TB-13 | Production → Backup/Restore | Bản sao thiếu bảo vệ | Encryption, key availability, restore test |
| TB-14 | Tenant A → shared storage/compute | Lẫn dữ liệu A và B | Tenant-aware keys, access enforcement |

Mỗi boundary trong bảng có thể có nhiều controls. **Mục tiêu inventory là làm rõ quyết định cần review**, không tự tuyên bố hệ thống đã triển khai đầy đủ các controls.

## 20. Đi sâu vào luồng export end-to-end

Một chuỗi export tưởng đơn giản gồm nhiều lần thay đổi ngữ cảnh.

### 20.1. Bước 1: người dùng tạo yêu cầu

Admin A gửi request export report của tenant A. Gateway xác minh session. Learning API phải đánh giá **actor, action, resource, tenant và policy version**; tenant từ URL chỉ là input chưa đáng tin cho đến khi được xác minh.

### 20.2. Bước 2: command được enqueue

API tạo command và outbox bền vững. Command chứa **verified tenant scope và initiator** được xác nhận từ nguồn có thẩm quyền. Không dùng body actor_id do client khai làm ngữ cảnh phân quyền. Nếu transaction rollback, không được phát command khiến worker tạo report.

### 20.3. Bước 3: worker xử lý

Queue delivery không tự chứng minh command hợp lệ. Worker xác minh producer và authoritative command state, recheck quyền tại điểm thực thi theo policy, kiểm tra cancellation/revocation, đồng thời xử lý retry/idempotency.

### 20.4. Bước 4: đọc dữ liệu

Worker chỉ được đọc dữ liệu cần cho báo cáo qua view hoặc query giới hạn. Database permission nên không cho worker đọc raw billing hay tenant khác. Output dùng **schema allowlist**, tránh serialize mọi field của entity.

### 20.5. Bước 5: ghi file

Object storage có IAM/prefix hoặc control tương đương, mã hóa và retention. Sau lỗi ghi, không được công khai object dở dang. Object metadata cũng không được làm lộ dữ liệu ngoài phạm vi.

### 20.6. Bước 6: cấp quyền tải

Download link hoặc gateway phải kiểm tra đối tượng được phép, thời hạn và các ràng buộc liên quan. Một signed URL đã được phát hành có thể là một capability độc lập với session; cần test việc revoke role hoặc xóa report tác động ra sao.

### 20.7. Bước 7: audit và cleanup

Ghi requested, denied, accepted, completed, failed và downloaded theo ngữ nghĩa thật. Có thể đối soát job committed với audit completed; cleanup object/credential/link thử theo quy trình. Không kết luận “báo cáo an toàn” chỉ vì API trả HTTP 200.

## 21. Asset–boundary–threat là một quan hệ nhiều-nhiều

Một asset có thể đi qua nhiều boundary; một boundary có thể chứa nhiều asset; một threat có thể tác động nhiều asset.

Ví dụ AS-06 (file báo cáo) đi qua TB-07 và TB-08. Threat disclosure xuất hiện khi object ACL rộng hoặc URL bị lộ; threat integrity xảy ra nếu worker ghi đè file của tenant khác; threat availability xảy ra khi storage lỗi hoặc object bị xóa sai.

### 21.1. Bảng liên kết để thiết kế kiểm soát

| Asset | Boundary | Threat scenario | Invariant | Test |
|---|---|---|---|---|
| AS-02 Progress | TB-06 Worker→DB | Worker đọc B khi job thuộc A | Không row B trong query/output | E2E-TENANT-01 |
| AS-03 Workload identity | TB-05 Queue→Worker | Workload lạ gửi job | Reject producer sai scope | INT-PRODUCER-02 |
| AS-04 Role policy | TB-03 API→Policy | Policy unavailable dẫn fail-open | Không ALLOW khi state unknown | FAILSAFE-03 |
| AS-06 Export object | TB-07 Worker→Storage | File bị ghi public | Default private và IAM đúng | IAM-OBJECT-04 |
| AS-07 Download grant | TB-08 Store→Downloader | Link truy cập sau expiry | Link không vượt contract | E2E-URL-05 |
| AS-09 Audit | TB-09 Service→Audit | Job committed không có event | Gap được phát hiện | AUDIT-RECON-06 |
| AS-12 Artifact | TB-12 CI→Prod | Deploy image không được duyệt | Chỉ artifact allowed | RELEASE-07 |
| AS-13 Backup | TB-13 Prod→Backup | Không thể restore do thiếu key | Khôi phục an toàn | DR-RESTORE-08 |

Bảng này giúp kiến trúc chuyển từ “đã vẽ xong” sang “có yêu cầu bảo mật có thể xác minh”.

## 22. Từ trust boundary suy ra threat scenario

Có thể dùng STRIDE hoặc thư viện threat nội bộ làm khung hỏi:

| Loại | Câu hỏi khi một flow qua boundary | Ví dụ |
|---|---|---|
| Spoofing | Caller/producer có thể giả danh không? | Client tự gửi X-Admin-User |
| Tampering | Payload, config, event hoặc object có thể bị sửa? | Queue job đổi tenant ID |
| Repudiation | Có thể phủ nhận hoặc không truy vết action? | Audit chỉ ghi actor=system |
| Information disclosure | Dữ liệu/metadata bị lộ cho ai không nên nhận? | Link report B gửi A |
| Denial of service | Caller có thể làm cạn tài nguyên của bên kia? | Export vô hạn làm nghẽn DB |
| Elevation of privilege | Component được phép làm thay điều caller không được phép? | Confused deputy ở worker |

Các nhóm này không thay thế đánh giá privacy, supply chain, availability, key management và tính toàn vẹn của business workflow.

### 22.1. Threat statement phải cụ thể

Không viết “Có thể bị hack”. Viết: “Một producer có quyền gửi lên queue chung nhưng không có quyền đọc dữ liệu tenant B có thể đưa command với tenant_ref=B; worker sử dụng DB role rộng và tin payload, dẫn đến xuất dữ liệu B”.

Threat cụ thể giúp xác định ranh giới cần tăng kiểm soát và xây test có ground truth.

### 22.2. Kẻ tấn công không chỉ từ Internet

Nguồn tấn công có thể là tài khoản quyền thấp, service bị chiếm quyền, misconfigured CI pipeline, nhân viên có quyền không đúng phạm vi hoặc vendor callback giả. Review nên phân biệt năng lực attacker, vị trí ban đầu, những quyền họ có sẵn và giới hạn mong muốn.

## 23. Phát hiện confused deputy từ asset inventory

**Confused deputy** là lỗi một component quyền rộng thực hiện tác vụ thay caller thiếu quyền, vì nó không giới hạn việc dùng quyền của mình theo quyền của người khởi tạo.

Ví dụ Report Worker được phép đọc mọi bản ghi trong Learning DB để phục vụ nhiều tenant. Admin A nhập tenant=B và API chỉ kiểm tra “đã đăng nhập”; worker dùng quyền hệ thống để đọc B.

### 23.1. Câu hỏi phát hiện

- Workload có quyền kỹ thuật rộng hơn quyền của user không?
- Quyền của caller có được ràng buộc vào action/resource cụ thể?
- Nguồn tenant/resource có được xác minh tại boundary?
- Worker có quyền tự tạo command hay chỉ thực hiện command được chấp thuận?
- DB/IAM có chặn được khi application validation thất bại?
- Auditing có ghi cả initiator và executor không?

### 23.2. Kiểm soát và test

Dùng application AuthZ tại API, authoritative command provenance và recheck ở worker, DB/row-level controls hoặc data access hạn chế, IAM riêng cho workload. Test admin A→B phải xác minh không có command committed, không có DB read trái scope và không có object B; không chỉ assert response 403.

## 24. Asset ở điểm thay đổi quyền theo thời gian

Một quyết định ban đầu có thể không còn hợp lệ lúc công việc xảy ra: role được revoke, tenant đổi owner, consent bị rút, link hết hạn hoặc credential bị rotation.

### 24.1. Boundary thời gian

**Time-of-check/time-of-use** là ranh giới giữa lúc kiểm tra và lúc sử dụng điều kiện đó. Với job bất đồng bộ, đôi khi cách nhau hàng giờ. Liệt kê current policy, event version, role state, queued command và link grant như những asset liên quan.

### 24.2. Ví dụ

- 09:00: admin A được phép xuất báo cáo A; API enqueue.
- 09:01: role admin bị thu hồi.
- 09:05: worker xử lý command cũ.
- 09:06: link tải được phát.

Nếu thiết kế yêu cầu áp dụng revoke trước lúc export, worker phải recheck. Nếu có ngoại lệ giữ hiệu lực của lệnh đã phê duyệt, phải được ghi rõ về mục đích, thời hạn, phạm vi và bằng chứng; không được ngầm giả định.

### 24.3. Event đến sai thứ tự

Producer gửi ROLE_GRANTED v8 rồi ROLE_REVOKED v9; queue delivery có thể nhận v9 trước v8. Consumer không được dùng “message đến sau cùng là mới nhất”. Dùng monotonic version/sequence từ nguồn có thẩm quyền, dedup và compare-and-set; test hành động thực tế sau khi các event đến.

## 25. Trust assumption cần được ghi riêng khỏi evidence

Một thiết kế thường có câu “service nội bộ đã qua gateway” hoặc “queue chỉ nhận message từ API”. Những câu đó là **giả định cần xác minh**.

### 25.1. Bảng assumption

| Assumption | Cách kiểm chứng | Nếu sai thì sao |
|---|---|---|
| Chỉ Report API có thể gửi export command | Queue ACL và producer negative test | Worker nhận lệnh giả |
| Worker chỉ đọc tenant trong command | DB scope/row query output test | Cross-tenant disclosure |
| Mọi request tới service đều qua gateway | Network topology, direct-endpoint test | Bypass AuthN/rate-limit |
| Event audit không bị bỏ | Outbox ↔ collector reconciliation | Mất khả năng điều tra |
| Secret không nằm trong image | Secret scanning/artifact inspection | Credential exposure |
| Object được xóa sau TTL | Lifecycle và expiration test | Dữ liệu tồn tại ngoài hạn |
| Provider tuân thủ suppression | Callback/ack và hợp đồng | Dữ liệu xử lý sau withdrawal |
| Staging không truy cập production | Identity/network deny test | Rò rỉ giữa môi trường |
| Backup giải mã được | Restore drill với key quản lý đúng | Recovery failure |

**Assumption không được đánh dấu như một control đã hoàn thành.** Nếu chưa kiểm chứng, lưu trạng thái UNKNOWN, owner, action và deadline review.

## 26. Ưu tiên asset và boundary theo rủi ro

Không phải tất cả asset có cùng tác động và không phải mọi boundary đều cần đầu tư ngang nhau. Có thể dùng ma trận định tính kết hợp:

- Độ nhạy và giá trị của asset.
- Tác động mất Confidentiality/Integrity/Availability/Privacy.
- Khả năng attacker chạm boundary và quyền ban đầu cần có.
- Quy mô dữ liệu, số tenant hoặc số tài khoản bị tác động.
- Sự tồn tại của control độc lập và khả năng phát hiện lỗi.
- Khả năng thu hồi/khôi phục nếu tác dụng đã xảy ra.
- Độ phức tạp của flow, số hop, lỗi cấu hình hoặc thay đổi version.
- Tần suất và lịch sử thay đổi của component.

### 26.1. Ví dụ phân loại ưu tiên

| Kịch bản | Tác động | Phơi lộ | Ưu tiên minh họa |
|---|---|---|---|
| Workload có quyền đọc toàn bộ Billing DB | Rất cao | Cao nếu có shared credential | Critical |
| File export cá nhân có link public | Rất cao | Cao | Critical |
| Audit event thiếu actor sau worker retry | Cao | Trung bình | High |
| Debug log chứa data classification nội bộ | Trung bình/cao tùy dữ liệu | Trung bình | Review-specific |
| Public catalog read outage | Khả dụng cao, bí mật thấp | Cao | Theo SLO |
| Bản sao dữ liệu trong cache chưa có TTL | Cao nếu chứa PII | Trung bình | High |

Các nhãn chỉ minh họa cách đặt vấn đề. Không đưa ra một điểm rủi ro có vẻ chính xác nếu không có tiêu chí, dữ liệu và người chịu trách nhiệm.

### 26.2. Đặt ưu tiên cho điểm có quyền khuếch đại

KMS, IdP, policy engine, CI/CD và operator control plane thường có **blast radius** lớn. Dù ít dữ liệu nghiệp vụ lưu trực tiếp, chúng có thể chi phối quyền truy cập toàn hệ thống. Review asset inventory không nên chỉ tập trung vào nơi có PII mà bỏ qua nơi **cấp hoặc mở quyền**.

## 27. Kiểm soát theo boundary và fail-safe

Khi đã xác định asset–boundary–threat, chọn control phù hợp. Tránh chỉ viết “mã hóa + xác thực” cho tất cả ranh giới.

| Boundary | Kiểm soát phòng ngừa | Kiểm soát phát hiện | Lỗi cần xử lý |
|---|---|---|---|
| Client→API | AuthN, AuthZ, input validation | Denial/audit, rate anomaly | Deny khi identity unknown |
| API→Worker | Provenance, schema, recheck | Command/audit reconciliation | Hold invalid command |
| Worker→DB | Workload role, tenant scope | Query audit, denied access | Không fallback superuser |
| Worker→Storage | Prefix IAM, encryption, private ACL | Object policy drift, export audit | Cleanup partial object |
| Storage→User | Download gate/expiry | Access log, anomaly | Không public fallback |
| CI→Runtime | Artifact digest/provenance, approval | Config drift, deploy audit | Block unverified release |
| Control plane→IAM | Just-in-time, separation of duties | Policy-change detection | Revoke unauthorized change |
| Service→Provider | Scoped credentials, allowed data | Delivery/ack reconciliation | Pending và escalation |
| Runtime→Audit | Durable outbox, producer identity | Missing signal alert | Degraded state, safe hold if required |

### 27.1. Xác định fail-safe theo chức năng

Khi policy service không sẵn sàng, một API nhạy cảm nên từ chối hoặc giữ chờ thay vì allow mặc định. Khi export worker lỗi, hệ thống học trực tuyến có thể tiếp tục phục vụ bài học trong khi chức năng export bị tạm dừng. **Fail-safe không đồng nghĩa tắt mọi chức năng**, mà là giữ các bất biến bảo mật trong trạng thái suy giảm hợp lý.

### 27.2. Defense in depth

Nếu API quên filter tenant, lớp DB/IAM vẫn nên ngăn truy cập ngoài scope khi khả thi. Nếu worker bị chiếm quyền, network policy và credential scope vẫn giới hạn tác động. Nếu audit producer bị tắt, có thể dùng transaction/outbox reconciliation và independent health signal để phát hiện.

Không sử dụng một lớp duy nhất làm bằng chứng cho các lớp khác.

## 28. Từ review sang acceptance criteria

Một review tốt phải kết thúc bằng **điều kiện nghiệm thu có thể kiểm chứng**, gắn owner và test.

### 28.1. Ví dụ acceptance criteria

| ID | Điều kiện cần đạt | Bằng chứng |
|---|---|---|
| AC-01 | Admin tenant A không truy cập được dữ liệu B qua API/worker/download | E2E negative, object inspection |
| AC-02 | Worker workload không có quyền đọc dữ liệu Billing | IAM/DB deny test |
| AC-03 | Job giả mạo producer bị từ chối | Queue producer ACL, worker event |
| AC-04 | Quyền revoked được thực thi đúng tại execution boundary | Revocation race test |
| AC-05 | Export không có cột ngoài allowlist | Artifact field scan |
| AC-06 | Object đã hết TTL không tải được | Expiry/lifecycle test |
| AC-07 | Policy unavailable không dẫn tới allow | Fault injection |
| AC-08 | Mỗi export committed có audit theo contract | Reconciliation test |
| AC-09 | Event duplicate không tạo tác dụng phụ lặp | Idempotency test |
| AC-10 | Rollback không mở rộng dữ liệu do schema version | Mixed-version test |
| AC-11 | Alert route không bị tắt im lặng | Control-plane audit test |
| AC-12 | Backup được restore bằng key hiện hành trong giới hạn | Recovery drill |

### 28.2. Kiểm thử ở các mức

- **Unit test:** business authorization và data validation.
- **Contract test:** event schema, token audience, data/output schema.
- **Integration test:** IAM, DB row scope, producer ACL, object policies.
- **End-to-end test:** actor → API → queue → worker → storage → download.
- **Failure injection:** policy outage, queue retry, storage fail, clock skew.
- **Canary security checks:** synthetic identity/tenant với production config đã được phê duyệt.
- **Recovery drill:** rollback/migration, restore, key rotation và permission revocation.

### 28.3. Không dùng mock để chứng minh trust boundary thật

Một mock AuthZ luôn ALLOW giúp kiểm tra nhánh xử lý, nhưng không chứng minh service có thực sự xác minh issuer/audience hay không. Khi kết luận một boundary an toàn, phải có test trên cơ chế thật hoặc tương đương đủ đại diện; ghi rõ phần nào còn chưa được thử.

## 29. Kịch bản workshop design review

### 29.1. Đề bài

Nền tảng học trực tuyến cho phép admin tải CSV chứa tiến độ học viên. Luồng hiện tại: browser → API → queue → worker → Learning DB → object storage → signed URL. Một service analytics dự kiến nhận thêm event xuất báo cáo. Hệ thống chạy nhiều tenant trên cùng cluster và DB.

### 29.2. Bước 1: liệt kê asset trong 15 phút

Các nhóm xác định **dữ liệu gốc**, **file CSV**, **signed URL**, **tenant policy**, **admin identity**, **worker credential**, **queue payload**, **audit events** và **object encryption key**. Với mỗi asset ghi owner, classification, location, copies và security objective.

Nếu chỉ liệt kê database, cần bổ sung signed URL, DLQ, cache, file tạm và backup.

### 29.3. Bước 2: vẽ boundary

Đánh dấu client/API, API/queue, queue/worker, worker/DB, worker/storage, storage/downloader, worker/analytics, runtime/audit, operator/control plane. Với mỗi cạnh mô tả caller identity, action/resource/tenant và cách xác minh.

### 29.4. Bước 3: attacker story

Admin A thử tạo report B bằng thay ID. Một workload khác có quyền kết nối queue đưa command giả. Worker bị restart làm job chạy hai lần. Một URL report cũ được chuyển cho người không có quyền. Analytics nhận dữ liệu raw ngoài mục đích đã công bố.

### 29.5. Bước 4: bất biến

- Không có dữ liệu B trong output A.
- Queue không tự trao quyền nghiệp vụ cho consumer.
- Worker không được dùng DB superuser hoặc token chung nếu không cần.
- Event thiếu verified tenant bị từ chối.
- Không có report public khi storage/permission service lỗi.
- Analytics chỉ nhận dữ liệu đúng purpose và schema.
- Mỗi completed export có artifact thực và audit đúng outcome.

### 29.6. Bước 5: bằng chứng

Gắn từng bất biến với AuthZ decision, DB/object state, queue producer identity, IAM policy, data contract, object access test, audit reconciliation và alerts. Chỉ hoàn thành review khi có **bằng chứng hoặc action có owner** cho những khoảng trống quan trọng.

## 30. Thường gặp: asset bị quên hoặc boundary bị đặt sai

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Liệt kê server mà không liệt kê dữ liệu | Không biết dữ liệu nhạy cảm đi đâu | Data inventory theo source/copy/purpose |
| Chỉ vẽ external firewall | Bỏ qua service/tenant boundary | DFD nhiều cấp |
| Tất cả service cùng cluster đều trusted | Lateral movement | Workload identity và per-service policy |
| Asset owner = server owner | Trách nhiệm xử lý dữ liệu mơ hồ | Tách business/data và service custodians |
| Chỉ bảo vệ DB chính | File export/cache/backups lộ | Liệt kê bản sao và lifecycle |
| Không liệt kê quyền/secret | Không biết blast radius | Inventory IAM, token, keys, control plane |
| Một mũi tên “API gọi DB” | Không thấy action/tenant/role | Annotated data-flow catalog |
| Coi internal queue luôn an toàn | Job spoofing/confused deputy | Producer auth, command provenance |
| Coi TLS là AuthZ | Peer hợp lệ được làm mọi việc | Action/resource authorization |
| Coi audit event là ground truth duy nhất | Nhầm requested/committed | Đối soát transaction/outbox |
| Coi signed URL chỉ là một string | Link không bị revoke khi quyền đổi | Capability lifecycle review |
| Bỏ qua support và break-glass | Đường quyền rộng không kiểm soát | Human/operator flow |
| Bỏ qua CI/CD và IaC | Control plane bị mở quyền | Artifact/provenance/policy review |
| Không phân biệt assumption và fact | Review tưởng đã kiểm chứng | Evidence/owner/status rõ |
| Không xem dữ liệu dẫn xuất | Mất quyền xóa/retention | Data lineage và copies |
| Không test negative path | Bỏ lỗ hổng cross-tenant | Deny/side-effect assertions |
| Một bảng inventory chỉ tạo một lần | Không theo kịp kiến trúc | Update theo thay đổi và periodic review |

## 31. Template thực hành cho một buổi design review

Dưới đây là cấu trúc có thể dùng ngay trong một tài liệu review, không cần phần mềm chuyên dụng.

~~~yaml
review:
  review_id: "DR-SEC-2026-EXAMPLE"
  feature: "Tenant learning report export"
  change_owner: "learning-team"
  review_scope: "API, queue, worker, DB, object storage, download"
  environments:
    - staging
    - production
  data_types:
    - learning_progress
    - user_reference
  assumptions:
    - id: "ASM-01"
      statement: "Only authorized API workload can enqueue export"
      verification: "queue ACL + negative integration test"
      status: "unverified"
  assets:
    - id: "AS-REPORT-01"
      name: "Derived report object"
      classification: "confidential"
      owner: "learning-domain"
      objectives: ["confidentiality", "integrity", "privacy"]
      locations: ["object-storage"]
  boundaries:
    - id: "TB-QUEUE-WORKER"
      source: "export-command-queue"
      destination: "export-worker"
      identity: "verified-producer-and-worker-identity"
      required_controls:
        - "producer-authentication"
        - "schema-version-validation"
        - "tenant-scope-verification"
        - "idempotency"
  risks:
    - id: "RISK-01"
      asset_ids: ["AS-REPORT-01"]
      boundary_ids: ["TB-QUEUE-WORKER"]
      scenario: "Forged command produces cross-tenant export"
      invariant: "No export without authorized verified scope"
      required_test: "E2E-CROSS-TENANT-NEGATIVE"
      owner: "report-platform"
      status: "open"
~~~

Điền **owner, security objective, trust boundary, assumptions và test** quan trọng hơn việc dùng tên trường chính xác như mẫu. Cần kiểm soát quyền xem tài liệu nếu nó chứa topology nội bộ, danh sách role hoặc chi tiết bảo mật nhạy cảm; không đưa secret vào review artifact.

## 32. Cách đánh giá tính đầy đủ của inventory

Không có inventory nào chứng minh tuyệt đối rằng mọi asset đều đã được liệt kê. Tuy nhiên, có thể kiểm tra bằng nhiều đối chiếu độc lập:

1. **Luồng nghiệp vụ:** mỗi user journey và critical action có dữ liệu, service và output tương ứng trong inventory.
2. **DFD:** mỗi data store/process/edge đều có asset hoặc được giải thích là không cần asset riêng.
3. **Runtime:** service identities, role, resource, buckets, queues và environment được map về owner.
4. **Data lifecycle:** các bản sao, log, cache, export, analytics và backup đều được xét.
5. **Threat model:** mỗi threat scenario có asset và boundary rõ, hoặc được ghi là gap.
6. **Security tests:** các critical invariants có test và nguồn oracle.
7. **Operations:** có người xử lý credential compromise, event gap, permission drift và restore.
8. **Changes:** bất cứ component, endpoint, data store, provider, purpose hay quyền mới đều kích hoạt review cập nhật.

### 32.1. Coverage không phải số lượng asset

Một inventory có 1.000 bản ghi không nhất thiết tốt hơn 100 bản ghi nếu nó không ghi quyền, trust boundary và copy. Hãy đo **coverage theo critical data flows, high-impact assets và trust boundaries được xác minh**, không chỉ đếm dòng.

### 32.2. Phân biệt PASS, GAP và UNKNOWN

- **PASS:** đã có evidence phù hợp cho assertion trong phạm vi.
- **GAP:** control/test cần thiết chưa có hoặc thất bại.
- **UNKNOWN:** thiếu thông tin để đánh giá, chưa được suy thành an toàn.
- **OUT_OF_SCOPE:** được loại khỏi review có lý do và owner.
- **RISK_ACCEPTED:** ngoại lệ được phê duyệt trong thời hạn và phạm vi cụ thể, không đồng nghĩa control đã có.

Không đóng review bằng việc tự coi UNKNOWN là PASS.

## 33. Checklist asset inventory

- [ ] Phạm vi review, feature, environment và owner đã xác định.
- [ ] Có dữ liệu nghiệp vụ, PII, dữ liệu dẫn xuất và metadata nhạy cảm.
- [ ] Có user/workload identities, sessions, credentials và keys.
- [ ] Có IAM policy, tenant mapping, delegation và các quyết định phân quyền.
- [ ] Có queue, DLQ, cache, search index, object, log và analytics.
- [ ] Có CI/CD artifact, config, feature flag và control-plane access.
- [ ] Có backups, restore keys, runbook và break-glass access.
- [ ] Có bản sao đi tới bên thứ ba và cơ chế chia sẻ/xóa dữ liệu.
- [ ] Mỗi asset có ID, owner, classification và security objectives.
- [ ] Mỗi asset có location, producer, consumers và retention/expiry.
- [ ] Asset có quyền cao hoặc blast radius lớn được ưu tiên review.
- [ ] Không lưu raw secret trong inventory hoặc sơ đồ.

## 34. Checklist trust boundary

- [ ] Có sơ đồ Level 0 và Level 1; Level 2 cho luồng rủi ro cao.
- [ ] Mọi đường client → server được đánh giá input và identity.
- [ ] Mọi service-to-service path có workload identity và action scope.
- [ ] Token issuer, audience, expiry và delegation được mô tả.
- [ ] Tenant isolation xuất hiện ở API, worker, DB, cache và storage.
- [ ] Queue event được kiểm tra producer, schema, replay và version.
- [ ] Control plane/CI/CD và human/operator flow được xem xét.
- [ ] Bên thứ ba được coi là boundary riêng, không mặc định cùng trust.
- [ ] Mọi data flow có classification, purpose, retention và telemetry.
- [ ] State change, revocation, cache và job asynchronous được đánh giá theo thời gian.
- [ ] Failure behavior bảo vệ invariant, không fail-open vì nội bộ.
- [ ] Controls có owner và phép thử chứng minh độc lập.

## 35. Câu hỏi tự kiểm tra và bài tập

### Bài tập A — Một database nhưng nhiều bản sao

Một nhóm chỉ liệt kê Learning DB là asset chứa dữ liệu học viên. Luồng export tạo CSV trên object storage, gửi signed URL qua email và lưu command vào DLQ khi lỗi.

**Yêu cầu:** bổ sung tối thiểu năm asset hoặc dạng bản sao bị bỏ sót, cùng classification và retention cần xem.

**Gợi ý:** CSV object, URL capability, queue/DLQ payload, email/link metadata, audit event, object backup hoặc cache. Không tự suy cùng policy với DB.

### Bài tập B — Mạng nội bộ được coi là trusted

Billing Service cho mọi workload trong VPC gọi endpoint invoice vì “đều là hệ thống nội bộ”.

**Yêu cầu:** chỉ ra trust boundary thực và đề xuất ba kiểm soát.

**Gợi ý:** service identity, per-action/resource AuthZ và data scope; VPC chỉ là lớp network. Thử workload hợp lệ nhưng không có quyền invoice.

### Bài tập C — Trust boundary của job bất đồng bộ

API kiểm tra role lúc enqueue lúc 09:00. User bị revoke lúc 09:02, worker xử lý lúc 09:10.

**Yêu cầu:** xác định boundary theo thời gian và xây test.

**Gợi ý:** command/permission state là asset, queue→worker là trust boundary, recheck theo policy ở điểm thực thi và kiểm tra artifact/side effect.

### Bài tập D — Chưa biết owner của khóa backup

Hệ thống có backup được mã hóa nhưng không biết owner của key hoặc ai có quyền restore.

**Yêu cầu:** giải thích vì sao đây là thiếu sót của asset inventory và design review.

**Gợi ý:** asset backup và key có mục tiêu recoverability, confidentiality, integrity; cần owner, lifecycle, quyền, rotation và restore drill.

### Bài tập E — Support role xuyên tenant

Support agent có quyền xem ticket nhưng API dùng role “internal-admin” và có thể truy vấn học viên của mọi tenant.

**Yêu cầu:** lập asset–boundary–threat map.

**Gợi ý:** support identity, delegation grant, tenant/user data; boundary support portal→API→DB; threat confused deputy, kiểm tra ticket scope, thời hạn và actor audit.

### Bài tập F — Logging là một đường xuất dữ liệu

Worker tạo report nhưng ghi toàn bộ nội dung vào debug logs. Logs được gửi tới nhà cung cấp observability ngoài tổ chức.

**Yêu cầu:** tìm boundary bị bỏ sót và kiểm soát cần thêm.

**Gợi ý:** runtime→log collector→external SaaS, data minimization/redaction, access control, retention, purpose, nhà cung cấp và negative fixture kiểm tra secret/PII.

### Bài tập G — Review chỉ có một sơ đồ kiến trúc

Buổi review có hình các service và network nhưng không có ID asset, owner, dòng dữ liệu, quyền hoặc test.

**Yêu cầu:** đề xuất những đầu ra tối thiểu để review có thể ra quyết định.

**Gợi ý:** asset inventory, annotated DFD, boundary registry, assumptions, threats, invariants, control matrix, test mapping và risk owners.

### Bài tập H — Component mới làm lộ trường dữ liệu

Một developer thêm field private_notes vào entity. Export Worker serialize nguyên object; file CSV có thêm private_notes mà không ai sửa API contract.

**Yêu cầu:** xác định asset, boundary và test hồi quy.

**Gợi ý:** data classification của private_notes, DB→worker→object boundary, output allowlist và kiểm tra file thực tế với negative fixture.

### Bài tập I — Chính sách alert bị thay đổi

Một tài khoản CI có quyền triển khai code đồng thời có quyền tắt mọi security alert và sửa audit retention.

**Yêu cầu:** xác định asset quyền lực và boundary control plane.

**Gợi ý:** CI credential, IAM policy, alert routing, audit retention; least privilege, separation of duties, approval và independent audit. Đây là asset quan trọng dù không trực tiếp chứa hồ sơ học viên.

### Bài tập J — Đánh giá ưu tiên

Có hai vấn đề: public course catalog đôi khi chậm và worker export đang dùng DB superuser trên dữ liệu nhiều tenant.

**Yêu cầu:** ưu tiên review theo impact, exposure và blast radius; nêu giới hạn thông tin còn thiếu.

**Gợi ý:** worker quyền rộng có thể gây disclosure diện rộng nên cần ưu tiên kiểm tra quyền; đồng thời availability của catalog cần đo theo SLO. Không khẳng định thứ tự tuyệt đối nếu chưa biết tác động và khả năng khai thác.

## 36. Kết luận

**Liệt kê asset và trust boundary** là công việc thiết kế nền tảng, không phải phần phụ lục cho một biểu mẫu compliance. Asset inventory xác định giá trị, dữ liệu, quyền, cấu hình và khả năng phục hồi phải được bảo vệ; trust boundary map xác định nơi **những giả định về danh tính, nguồn dữ liệu và quyền không còn được mặc nhiên kế thừa**.

Một design review hiệu quả kết hợp **asset inventory, data-flow diagram, boundary registry, assumptions, threat scenarios, invariants, controls và test evidence**. Nó không chỉ nêu “có database, có API, có TLS” mà trả lời được: **ai có quyền với tài sản nào, qua ranh giới nào, hành động nào cần kiểm tra lại, khi một lớp thất bại điều gì vẫn phải được bảo vệ, và bằng chứng nào chứng minh thiết kế đạt yêu cầu?**

Khi các asset quan trọng, bản sao dữ liệu, quyền điều khiển, trust boundary và luồng bất đồng bộ đều được nhìn thấy, tổ chức mới có cơ sở để áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công một cách có kiểm chứng. Đây cũng là đầu vào thiết yếu để cập nhật threat model, chọn security tests và đánh giá mọi thay đổi kiến trúc trước khi phát hành.
