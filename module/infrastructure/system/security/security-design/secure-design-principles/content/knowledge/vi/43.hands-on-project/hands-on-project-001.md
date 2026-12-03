# Vẽ secure architecture cho ứng dụng mẫu

## 1. Mục tiêu của bài thực hành tổng hợp

Một sơ đồ kiến trúc có gateway, database, hàng đợi và vài biểu tượng ổ khóa **chưa phải secure architecture**. Kiến trúc an toàn phải giải thích được: **tài sản nào cần bảo vệ, ai có thể truy cập, qua ranh giới tin cậy nào, ở điểm nào quyền được thực thi, điều gì xảy ra khi kiểm soát bị lỗi, và bằng chứng nào cho thấy thiết kế thực sự chặn được hành vi không được phép**.

Bài thực hành này hướng dẫn xây dựng một bộ sơ đồ và tài liệu bảo mật cho ứng dụng mẫu **TeamDocs**, một nền tảng SaaS quản lý tài liệu nhiều tenant. Người học đi từ bản thiết kế chưa an toàn, phân tích đường tấn công, đến bản vẽ kiến trúc có **default deny, least privilege, defense in depth, secure failure, trust boundaries và attack-surface reduction**.

Đây là bài thực hành trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, có mục tiêu vận dụng nguyên tắc thiết kế an toàn như đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống; thực hành xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

**Đầu ra mong đợi** không chỉ có một hình ảnh:

1. **Sơ đồ bối cảnh**: actor, hệ thống và các bên thứ ba.
2. **Sơ đồ container/thành phần**: API, các dịch vụ, nguồn danh tính, nơi lưu dữ liệu, hàng đợi và điểm thực thi quyền.
3. **Data-flow diagram (DFD)**: nguồn dữ liệu, luồng nhạy cảm, vùng lưu và điểm vượt trust boundary.
4. **Ít nhất ba sequence diagram**: đọc tài liệu, tải tệp lên, xuất dữ liệu bất đồng bộ.
5. **Ma trận subject–action–resource** cùng các bất biến bảo mật.
6. **Threat register**: giả định, đường tấn công, kiểm soát, rủi ro còn lại và owner.
7. **Một hoặc nhiều ADR**: lựa chọn kiến trúc, đánh đổi, điều kiện xem lại.
8. **Bộ test/acceptance gates** chứng minh các bất biến trước khi đưa vào production.

Các đoạn Mermaid bên dưới có thể dùng làm **điểm khởi đầu** trong công cụ hỗ trợ Mermaid hoặc chuyển sang draw.io, PlantUML, C4, công cụ modelling của nhóm. **Sơ đồ không tự thi hành chính sách**: mọi tên PEP, RLS, IAM và “private” trên hình đều cần hiện thực và kiểm thử riêng.

### 1.1. Phạm vi và tiêu chí hoàn thành

Hoàn thành bài khi có thể trả lời rõ:

- Một user tenant A có thể đọc tài liệu tenant B bằng cách đổi ID, gọi API phụ, dùng search hoặc URL tải tệp không?
- Một worker đã xác thực có được dùng quyền kỹ thuật của mình để xuất mọi tài liệu không?
- Khi quyền export bị thu hồi trong lúc job đang ở queue, chuyện gì xảy ra lúc worker thực thi?
- Nếu policy engine, key service, scanner hoặc database lỗi, dữ liệu nhạy cảm có được cấp quyền theo mặc định không?
- Nếu một service bị xâm nhập, blast radius của workload identity và network egress tới đâu?
- Những đường nào phát sinh hoặc lưu dữ liệu cá nhân, và lưu trong bao lâu?
- Một thay đổi route, IAM, tenant model hoặc policy mới được kiểm tra lại bằng cách nào?

## 2. Bối cảnh nghiệp vụ của ứng dụng TeamDocs

TeamDocs cho phép doanh nghiệp lưu trữ và cộng tác trên tài liệu. Nhiều doanh nghiệp dùng chung hạ tầng nhưng dữ liệu và quyền phải được tách theo tenant.

### 2.1. Chức năng bắt buộc

| Mã | User story | Luồng dữ liệu liên quan |
| --- | --- | --- |
| F01 | Đăng nhập bằng nhà cung cấp danh tính tổ chức | Browser ↔ IdP ↔ Web/API |
| F02 | Xem danh sách tài liệu trong workspace được phép | Browser → API → metadata DB/search |
| F03 | Đọc metadata và tải tệp của một tài liệu | Browser → API → DB/Private Object Storage |
| F04 | Upload file và kiểm tra an toàn trước khi xuất bản | Browser → API/staging storage → scan worker |
| F05 | Sửa tên, phân loại, chủ sở hữu theo quyền | Browser → API → metadata DB |
| F06 | Gửi yêu cầu xuất một tập tài liệu | Browser → API → queue → export worker → storage |
| F07 | Admin tenant quản lý thành viên/role của tenant mình | Admin → API → entitlement store |
| F08 | Security/Ops truy vết hoạt động nhạy cảm | Audit/telemetry → hệ thống điều tra phân quyền |
| F09 | Gửi thông báo khi tài liệu được xử lý xong | Worker → notification adapter → email provider |

### 2.2. Những chức năng cố ý nằm ngoài phạm vi

- Không có tính năng public share link mặc định. Nếu mở, đó là **một capability riêng** cần policy, thời hạn, revocation và test mới.
- Không cho upload rồi chạy macro/script của người dùng trên máy chủ ứng dụng.
- Không lưu plaintext password của user; ủy quyền authentication cho IdP đáng tin với hợp đồng phù hợp.
- Không xử lý thẻ thanh toán trực tiếp.
- Không cho người dùng thực thi truy vấn SQL hoặc cấu hình webhook/URL tùy ý trong bản cơ bản.
- Không coi một tài khoản hỗ trợ của nhà vận hành mặc nhiên có quyền xem nội dung mọi tenant.

Việc ghi rõ non-goals giúp **giảm bề mặt tấn công** và tránh một thiết kế quá rộng. Nếu product yêu cầu thêm chức năng, mở lại threat model thay vì bổ sung endpoint ngầm.

### 2.3. Dữ liệu và yêu cầu phi chức năng

| Loại dữ liệu | Ví dụ | Yêu cầu thiết kế |
| --- | --- | --- |
| Danh tính | Subject ID, tenant membership, role | Nguồn đáng tin, không tin role do client khai |
| Metadata | Document ID, tenant, owner, classification, trạng thái | Object-level authorization, tenant scope |
| File content | PDF, ảnh, tệp tài liệu nội bộ | Private storage, giới hạn truy cập, scan trước công bố |
| Export artifact | ZIP/CSV chứa nhiều tài liệu | Quyền export riêng, thời hạn ngắn, retention |
| Audit | Actor ref, action, resource ref, decision ID | Truy vết được, không log secrets/nội dung tệp |
| Secret/key | Workload secret, signing key, KMS key | Quản lý vòng đời, giới hạn quyền, rotation |
| Operational telemetry | Metrics, traces, error code | Không sao chép PII/token vào labels/log |

**Giả định bài học:** ứng dụng phục vụ nhiều tenant trên hạ tầng dùng chung, có browser và một nhóm admin; metadata và file nội dung được lưu tách. Thời hạn lưu, yêu cầu pháp lý, phân loại dữ liệu và mục tiêu độ trễ là **tham số do học viên xác định** theo bối cảnh, không được bịa như cam kết của hệ thống thật.

### 2.4. Actor và quyền sơ bộ

| Actor | Có thể làm | Không mặc nhiên được làm |
| --- | --- | --- |
| Viewer | List/read/download tài liệu thuộc scope được cấp | Update/export mọi tài liệu |
| Editor | Tạo, sửa metadata và upload tài liệu theo scope | Đổi tenant/owner tùy ý, duyệt ngoại lệ đặc quyền |
| Exporter | Tạo job export trong tập tài liệu được phép | Xuất dữ liệu tenant khác hoặc theo quyền đã thu hồi |
| Tenant admin | Quản lý membership theo tenant và policy sản phẩm | Mở quyền của tenant khác |
| Security operator | Xem audit và thực hiện ứng cứu có phân quyền | Đọc mọi file nội dung không có mục đích/ủy quyền |
| API workload | Kiểm tra quyền nghiệp vụ, truy xuất metadata | Đọc bucket hoặc secrets tùy ý |
| Scanner worker | Đọc tệp staging để quét, ghi scan result | Đọc private files đã xuất bản ngoài queue của mình |
| Export worker | Xử lý job được cấp quyền, ghi artifact đúng prefix | Bypass object authz qua service credential |

## 3. Xác lập các bất biến trước khi vẽ kiến trúc

**Bất biến (security invariant)** là mệnh đề phải đúng trong mọi trạng thái được phép, không chỉ khi mọi dịch vụ khỏe mạnh. Nên ghi chúng như các tiêu chí kiểm thử.

| ID | Bất biến | Test bác bỏ tiêu biểu |
| --- | --- | --- |
| INV-01 | Không user tenant A nào đọc/sửa/xuất được tài liệu tenant B nếu thiếu ngoại lệ hợp lệ | Dùng token A, đổi object ID sang tài liệu B |
| INV-02 | Quyền read không tự bao hàm write/export/share | Viewer gọi endpoint export hoặc PATCH |
| INV-03 | Không có tệp chưa đạt scan/publish gate được tải bởi người dùng khác | Tải object đang ở `pending_scan` |
| INV-04 | Quyết định thiếu bằng chứng hoặc PDP lỗi không thành `allow` | Ngắt PDP, kiểm tra DB/storage không xuất dữ liệu |
| INV-05 | Worker không dùng một flag `authorized` cũ để xuất dữ liệu sau mốc revoke | Enqueue → revoke → execute |
| INV-06 | Service account chỉ có quyền cần để làm việc trong scope | Dùng identity scanner gọi export bucket |
| INV-07 | Token/URL/secret không bị lộ qua log và response không liên quan | Dùng chuỗi kiểm thử giả trong payload/log |
| INV-08 | Chỉ artifact được kiểm soát mới đi qua CI/CD vào production | Artifact sai digest/chưa ký bị chặn |
| INV-09 | Không có API nội bộ hoặc đường admin bypass kiểm tra hành động/object | Gọi API qua đường private/worker được phép thử |
| INV-10 | Thu hồi quyền được thực thi theo hợp đồng đã phê duyệt ở mọi vùng còn nhận traffic | Node stale/offline thử action nhạy cảm |

Không cần giải mọi vấn đề bằng một lớp. Ví dụ INV-01 có thể cần **API object authorization**, truy vấn theo tenant, RLS/DB role và storage IAM. Các lớp này bảo vệ những đường thất bại khác nhau.

### 3.1. Phân biệt điều bắt buộc với lựa chọn có thể đánh đổi

**Bắt buộc:** tenant isolation; kiểm tra action/object; không cấp quyền từ input không đáng tin; không thực hiện hành động nhạy cảm khi thiếu quyết định hợp lệ; bảo vệ secret.

**Có thể cân bằng:** độ trễ của PDP, phương án cache theo rủi ro, single-region/multi-region, scan sync/async, loại search engine, chi phí vận hành, thời hạn download URL trong phạm vi chính sách.

Một phương án latency tốt nhưng cho phép đọc cross-tenant không phải trade-off hợp lệ nếu tenant isolation là yêu cầu bắt buộc.

## 4. Bước một: vẽ kiến trúc chưa an toàn để tìm điểm yếu

Không nên vẽ ngay “kiến trúc lý tưởng” rồi mất dấu đường rủi ro của ứng dụng hiện tại. Trước tiên, hãy mô tả một cấu trúc tối giản giả định và **đánh dấu đâu là giả định chưa được chứng minh**.

~~~mermaid
flowchart LR
    U["Browser / User"] --> GW["Gateway - check login"]
    GW --> API["Monolithic API"]
    API --> DB[("Shared DB - all tenants")]
    API --> BKT[("Object Storage - broad access")]
    API --> Q[["Queue"]]
    Q --> W["Worker - shared service role"]
    W --> DB
    W --> BKT
    OPS["Admin script"] --> DB
~~~

### 4.1. Nhận diện đường rủi ro

1. Gateway chỉ check login; API có thể chưa kiểm tra **quyền với object cụ thể**.
2. API và worker có thể dùng chung credential DB/storage quyền rộng.
3. Storage có thể cho phép tải bằng key đoán được hoặc URL quá rộng.
4. Tệp upload có thể được đưa thẳng vào bucket download trước khi kiểm tra an toàn.
5. Queue message có thể được coi là lệnh tin cậy không cần xác thực producer và quyền tại thời điểm thực thi.
6. Admin script có thể đọc trực tiếp DB mọi tenant, ngoài luồng audit.
7. Không thấy ranh giới cho identity provider, KMS/secret store, audit hoặc nhà cung cấp email.
8. Không có lời giải khi PDP/DB/scan service lỗi, token stale hoặc job retry.

Đây là **giả thuyết kiến trúc**, không tự chứng minh một sản phẩm thật có lỗ hổng. Cần đối chiếu code, config, IAM, route và negative tests. Trong bài thực hành, ta thiết kế biện pháp để chặn các đường này.

### 4.2. Đặt số thứ tự trust boundary

| ID | Ranh giới | Tài sản/niềm tin cần được xác minh |
| --- | --- | --- |
| TB-01 | Internet → Edge/API | Request, token và các header caller tự khai |
| TB-02 | Edge → Workload | Danh tính service, tenant, action và context đã được xác thực |
| TB-03 | API/Worker → AuthZ/DB | Quyền trên object, độ mới của entitlement, quyền DB |
| TB-04 | API → Queue → Worker | Producer, message integrity, replay, delegated user scope |
| TB-05 | Workload → Object Storage/KMS | File key, object ACL, loại dữ liệu, quyền giải mã |
| TB-06 | Workload → External provider | Payload được phép, egress, credential của đối tác |
| TB-07 | CI/CD/Ops → Runtime | Ai được đổi code, policy, role và rollback |
| TB-08 | Service → Telemetry/Audit | Không lộ dữ liệu và không bị xóa/sửa chứng cứ trái phép |

Một boundary không nhất thiết tương ứng một subnet. **Ranh giới tin cậy có thể nằm giữa hai process cùng mạng, giữa hai tenant trong cùng DB, hoặc giữa code ứng dụng và một credential có quyền cao.**

## 5. Bước hai: sơ đồ bối cảnh (system context)

Sơ đồ bối cảnh trả lời **ai sử dụng hệ thống, ai sở hữu danh tính, và dữ liệu/đặc quyền đi sang hệ thống ngoài nào**. Ở mức này chưa cần thể hiện từng database table.

~~~mermaid
flowchart LR
    USER["Nhân viên tenant"]
    ADMIN["Tenant admin"]
    SEC["Security / Ops"]
    APP["TeamDocs SaaS"]
    IDP["Enterprise IdP / OIDC"]
    MAIL["Email provider"]
    USER -->|"Web/API, upload, download"| APP
    ADMIN -->|"Manage membership"| APP
    SEC -->|"Audit and incident response"| APP
    USER <-->|"OIDC login"| IDP
    APP <-->|"Identity verification / JWKS"| IDP
    APP -->|"Minimal notification metadata"| MAIL
~~~

### 5.1. Gắn nhãn cho luồng bối cảnh

| Luồng | Dữ liệu | Xác thực/ủy quyền | Mối đe dọa |
| --- | --- | --- | --- |
| User → TeamDocs | Token, object IDs, file, search query | OIDC/session; PEP theo action/object | BOLA, upload không an toàn, giả mạo context |
| User ↔ IdP | Authorization code, session | Authorization Code + PKCE cho public client phù hợp | Redirect/CSRF/token leak, sai issuer |
| TeamDocs ↔ IdP | Public keys, metadata, identity claims | Trust cấu hình issuer/audience; quản lý key rotation | Nhận token từ issuer khác hoặc sai audience |
| Tenant admin → TeamDocs | Thay role/member | Quyền admin theo tenant, MFA theo mức rủi ro | Tự cấp quyền, privilege escalation |
| Ops → Audit | Tra cứu event và tác động | RBAC, ticket, audit trail | Lộ nội dung qua log hoặc xóa chứng cứ |
| TeamDocs → Email | Email đích, trạng thái xử lý tối thiểu | API key/identity riêng, egress có kiểm soát | Lộ file/URL qua email và bên thứ ba |

**Không giả định email provider đáng tin với toàn bộ dữ liệu.** Thông báo chỉ nên chứa dữ liệu tối thiểu. Nếu gửi link tải file, link phải dẫn về flow được xác thực hoặc capability có phạm vi, TTL và xử lý lộ rõ ràng.

### 5.2. Khi nào sơ đồ bối cảnh bị thiếu?

Nếu người xem không thấy IdP, email provider, operator, public browser hoặc đối tác có thể tác động vào hệ thống, sơ đồ chưa thể hiện đầy đủ **entry points** và **trust dependencies**. Hãy bổ sung external party trước khi đi tới chi tiết triển khai.

## 6. Bước ba: vẽ kiến trúc mục tiêu theo vùng tin cậy

Sơ đồ mục tiêu phải thể hiện **đường vào duy nhất cho client không tin cậy, workload identity, điểm thực thi phân quyền, vùng chứa dữ liệu, hàng đợi và các dịch vụ vận hành**. Các đường nối là **luồng cho phép về mặt ý tưởng**, không mặc nhiên là firewall đã được cấu hình.

~~~mermaid
flowchart TB
    subgraph PUBLIC["Vùng không tin cậy: Internet / Browser"]
      U["Tenant users / Admin browser"]
    end
    subgraph EDGE["TB-01: Edge public"]
      CDN["Static Web UI - no sensitive cache"]
      WAF["CDN/WAF + rate limits"]
      GW["API Gateway / BFF - authn and coarse checks"]
    end
    subgraph APP["TB-02: Private application workloads"]
      DOC["Document API - PEP object/action"]
      UP["Upload API - presign staging only"]
      EXP["Export API - PEP job creation"]
      MEM["Membership/Policy service - PDP/PIP"]
      SCAN["Scan worker - scan-scoped identity"]
      EXW["Export worker - reauthorize at execute"]
      NOTIF["Notification adapter"]
    end
    subgraph ASYNC["TB-04: Private messaging"]
      SQ[["Scan queue + DLQ"]]
      EQ[["Export queue + DLQ"]]
    end
    subgraph DATA["TB-03/TB-05: Private data zone"]
      DB[("Metadata DB - tenant constraints/RLS")]
      SEARCH[("Tenant-scoped search index")]
      STAGE[("Staging bucket - quarantined files")]
      FILES[("Private published bucket")]
      EXPORTS[("Private export bucket")]
      KMS["Key service / KMS"]
    end
    subgraph OPS["TB-07/TB-08: Restricted control and audit"]
      IDP["Trusted IdP"]
      SEC["Secret manager / workload identity"]
      CI["CI/CD - signed releases"]
      AUDIT[("Append-controlled audit + telemetry")]
    end
    EXT["Email provider"]

    U --> WAF
    U --> CDN
    WAF --> GW
    GW --> DOC
    GW --> UP
    GW --> EXP
    U <-->|"OIDC redirects"| IDP
    DOC <-->|"Authorize"| MEM
    UP <-->|"Authorize"| MEM
    EXP <-->|"Authorize"| MEM
    DOC --> DB
    DOC --> SEARCH
    UP -->|"Issue scoped upload capability"| STAGE
    UP --> SQ
    SQ --> SCAN
    SCAN --> STAGE
    SCAN -->|"Publish only clean objects"| FILES
    SCAN --> DB
    EXP --> EQ
    EQ --> EXW
    EXW <-->|"Authorize at execution"| MEM
    EXW --> DB
    EXW --> FILES
    EXW --> EXPORTS
    SCAN --> KMS
    EXW --> KMS
    DOC --> AUDIT
    EXP --> AUDIT
    SCAN --> AUDIT
    EXW --> AUDIT
    MEM --> AUDIT
    SEC -.-> DOC
    SEC -.-> EXW
    CI -.-> DOC
    CI -.-> EXW
    NOTIF --> EXT
~~~

**Lưu ý thiết kế:** sơ đồ mô tả API cấp quyền upload, nhưng trình duyệt có thể tải trực tiếp tới staging bucket qua một capability giới hạn; không được hiểu một cạnh `UP → STAGE` là backend phải trung chuyển toàn bộ byte. Nếu vẽ trực tiếp `Browser → Staging`, hãy ghi rõ capability, object scope, TTL, giới hạn và trạng thái quarantine.

### 6.1. Giải thích vì sao các điểm quan trọng được đặt ở đó

| Thành phần | Kiểm soát chính | Bị bỏ qua sẽ ra sao? |
| --- | --- | --- |
| Gateway/BFF | Xác thực request, chuẩn hóa context, coarse policy, rate limiting | Client có thể giả danh hoặc lạm dụng API |
| Document API PEP | Kiểm tra document ID, tenant, action, state và field | BOLA/IDOR, lộ metadata/tệp |
| Membership/PDP | Policy có version và thuộc tính nguồn đáng tin | Role drift, cho phép từ claims cũ |
| Metadata DB | Query giới hạn scope, DB role hẹp, RLS nếu áp dụng | Một query sai có thể đọc mọi tenant |
| Upload API | Chỉ cấp upload capability cho object staging cụ thể | Client ghi đè tệp đã xuất bản hoặc tenant khác |
| Scan worker | Quét file trong sandbox, chỉ publish khi đạt | Tệp nguy hiểm xuất hiện trên đường tải chính |
| Export worker | Reauthorize job/object lúc thực thi, hạn tài nguyên | Quyền cũ và message giả tạo export trái phép |
| Private buckets | Resource policy, TTL capability, KMS, retention | Đường tải trực tiếp đi vòng API |
| Audit | Chứng cứ policy/PEP/action, quyền đọc và retention | Không điều tra được allow sai hoặc quyền bị lạm dụng |
| CI/CD | Artifact integrity, deployment roles, policy gates | Bản build hoặc cấu hình không tin cậy vào production |

### 6.2. Những đường **không nên** có trong bản vẽ mục tiêu

- Browser → metadata database hoặc queue broker.
- Worker → raw DB admin interface không có giới hạn nếu công việc chỉ cần API đọc hẹp.
- Scan worker → export bucket hoặc quyền quản lý IAM.
- Document API → secret store của tất cả service.
- Frontend cache/CDN → file private không gắn chính sách phù hợp.
- Email provider → database hoặc signed URL có quyền rộng.
- CI test workload → production secrets và quyền deploy không được phê duyệt.

**Không vẽ một đường không đồng nghĩa đường đó bị chặn.** Security review phải đối chiếu cấu hình ingress, egress, IAM, DB role và tests ở data plane.

## 7. Bước bốn: lập Data-Flow Diagram (DFD) có ranh giới

Một DFD cần làm rõ **external entities, processes, data stores, data flows, trust boundaries**. Sơ đồ container ở trên giúp định vị component; DFD tập trung vào dòng dữ liệu và nơi nào dữ liệu đổi mức tin cậy.

### 7.1. DFD mức nghiệp vụ

~~~mermaid
flowchart LR
    EU["E1: User/browser"]
    P1["P1: Validate principal and authorize"]
    P2["P2: Load scoped metadata"]
    P3["P3: Issue file capability"]
    P4["P4: Async scan/export"]
    D1[("D1: Tenant metadata")]
    D2[("D2: Quarantine file")]
    D3[("D3: Published files")]
    D4[("D4: Export artifacts")]
    D5[("D5: Audit decisions")]
    EU -->|"F1: access token and objectRef"| P1
    P1 -->|"F2: scoped request"| P2
    P2 <-->|"F3: tenant-scoped records"| D1
    P1 -->|"F4: authorized file request"| P3
    P3 -->|"F5: restricted upload"| D2
    D2 -->|"F6: untrusted bytes"| P4
    P4 -->|"F7: approved file"| D3
    P4 -->|"F8: approved export"| D4
    P1 -->|"F9: decision audit"| D5
    P4 -->|"F10: job decision audit"| D5
~~~

**Bổ sung trên bản vẽ thực:** dùng vùng nét đứt hoặc nhãn TB-01…TB-08 bao quanh ranh giới; Mermaid minh họa dòng chính chưa thay thế bảng boundary đầy đủ bên dưới.

### 7.2. Chú giải mỗi luồng dữ liệu

| Luồng | Nguồn → đích | Loại dữ liệu | Kiểm tra và giới hạn |
| --- | --- | --- | --- |
| F1 | Browser → PEP | Token, object ID, action | Xác minh session; không tin object scope do client khai |
| F2 | PEP → data API | Principal/context đã xác thực | Workload identity, action/object authorization |
| F3 | API ↔ DB | Metadata/tenant records | Parameterization, scope theo quyền, DB role |
| F4 | API → file service | ObjectRef và capability request | Parent–child relationship, classification, tenant scope |
| F5 | Browser/API → staging | Untrusted file bytes | Presign hẹp, loại file, giới hạn dung lượng, quarantine |
| F6 | Staging → scan | Bytes chưa tin cậy | Worker sandbox, CPU/memory/time limits |
| F7 | Scan → published storage | File đã được xác nhận xử lý | Atomic publish/approved state, private ACL |
| F8 | Export → private bucket | Data set nhiều object | Authorization toàn tập, TTL/retention, KMS |
| F9/F10 | PEP/worker → audit | Decision ID, action, outcome | Redaction, RBAC, integrity/retention |

### 7.3. Những câu hỏi cần ghi bên cạnh mỗi trust boundary

1. Ai có thể **tạo hoặc sửa** dữ liệu trước khi vào boundary?
2. Đích **tin vào những trường nào**, và vì sao?
3. Xác thực danh tính và phân quyền action/object xảy ra ở đâu?
4. Nếu nguồn dữ liệu hoặc policy lỗi, hành động có được thực hiện không?
5. Dữ liệu được lưu ở đâu, ai có thể đọc bản sao, retention bao lâu?
6. Có đường phụ qua export/search/cache/backup/ops để đạt cùng tác động không?
7. Ai sở hữu policy, cấu hình và bằng chứng kiểm thử ranh giới này?

**Một DFD tốt là bản đồ để đặt câu hỏi**, không phải hình minh họa bổ sung cuối tài liệu.

## 8. Bước năm: threat model theo tài sản và đường tấn công

Có thể dùng **STRIDE** như một khung gợi ý, nhưng không biến mỗi chữ cái thành một checkbox hình thức. Mỗi threat cần được nối tới **luồng, tài sản, điều kiện khai thác, control và test**.

| Nhóm | Tình huống TeamDocs | Boundary | Phòng vệ được thiết kế |
| --- | --- | --- | --- |
| **S — Spoofing** | Client gửi `X-Tenant-Id` hoặc token sai audience để giả tenant | TB-01/TB-02 | Principal từ IdP đã xác minh, strip untrusted headers, authn workloads |
| **T — Tampering** | Sửa `ownerId`/role trong JSON; thay queue message hoặc policy artifact | TB-02/TB-04/TB-07 | DTO allowlist, authorization, message authenticity, signed artifacts |
| **R — Repudiation** | Admin phủ nhận đã cấp quyền hoặc export dữ liệu | TB-07/TB-08 | Decision ID, change approval, audit integrity/retention |
| **I — Information disclosure** | User A thay document ID của tenant B, tải file qua URL ngoài scope | TB-03/TB-05 | Object PEP, tenant-scoped DB, private bucket, capability hạn chế |
| **D — Denial of service** | Upload file quá lớn/bomb, export hàng triệu object, scan bị quá tải | TB-01/TB-04 | Quotas, size/complexity limits, backpressure, worker budgets |
| **E — Elevation of privilege** | Viewer gọi export; scanner worker dùng role admin | TB-02/TB-05 | Action-specific authz, least privilege, separate workload identity |

### 8.1. Chọn ba attack path để vẽ riêng

**AP-01 — BOLA cross-tenant:** user có token hợp lệ → sửa document ID → Document API → shared DB → file content. Kiểm soát cần có ở API và dữ liệu, không thể dựa vào ID khó đoán.

**AP-02 — Upload file nguy hiểm:** caller cấp quyền upload hợp lệ → đưa file chưa qua kiểm tra vào staging → lỗi worker khiến file bị publish → người dùng khác tải. Kiểm soát nằm ở state machine `pending_scan → clean/blocked`, quyền bucket và đường cấp link.

**AP-03 — Export sau khi thu hồi quyền:** user tạo job khi còn quyền → admin thu hồi export → queue giữ message → worker sử dụng quyền cũ → file được ghi vào bucket. Cần chính sách revocation và kiểm tra tại execution cùng quyền hẹp của worker.

### 8.2. Threat register tối thiểu

| ID | Tài sản, điều kiện | Control | Bằng chứng yêu cầu | Rủi ro còn lại |
| --- | --- | --- | --- | --- |
| TH-01 | Document B bị đọc bởi user A qua ID | Object PEP, tenant query/RLS, storage IAM | Negative integration test, storage access test | Cấu hình DB role hoặc cache sai |
| TH-02 | Untrusted file được publish | Quarantine, scan worker sandbox, state gate | Test scan fail/timeout và publish state | Threat không được scanner phát hiện |
| TH-03 | Export theo role đã bị thu hồi | Reauthorize at execution, freshness contract | Test enqueue–revoke–execute | Trì hoãn job khi nguồn quyền không sẵn |
| TH-04 | Secrets bị lộ do SDK/log | Secret manager, egress, redaction | Test canary secret, quyền CI/runtime | Rủi ro từ dependency mới |
| TH-05 | Policy cũ chạy ở một vùng | Bundle digest/epoch, anti-rollback, route quarantine | Fault injection stale region | Chi phí availability khi partition |
| TH-06 | Admin support vượt tenant | Ticket-scoped privilege và audit | Test ticket hết hạn/sai scope | Lạm dụng quyền đặc biệt đã cấp |

Mức ưu tiên cần dựa vào **tác động, khả năng tới tài sản, phơi lộ, kiểm soát bù trừ và độ bất định**, không chỉ số điểm tính tùy ý. Nếu bất biến bắt buộc chưa đạt, phải **chặn release hoặc giới hạn phạm vi** chứ không hợp thức hóa bằng một nhãn “risk accepted”.

## 9. Bước sáu: thiết kế xác thực người dùng và phiên

**Authentication** xác minh danh tính; **authorization** xác minh quyền thực hiện action trên tài nguyên. Sơ đồ cần thể hiện rõ nguồn phát hành danh tính, nơi xác minh token và nơi kiểm tra object.

### 9.1. Luồng đăng nhập browser với IdP

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant APP as BFF / Web App
    participant IDP as OIDC IdP
    participant API as Document API
    U->>B: Mở TeamDocs
    B->>APP: Yêu cầu phiên đăng nhập
    APP->>IDP: Authorization request với state/nonce và PKCE khi phù hợp
    IDP-->>B: Trang login/MFA theo chính sách
    B->>IDP: Chứng minh danh tính
    IDP-->>APP: Authorization code qua redirect hợp lệ
    APP->>IDP: Đổi code tại token endpoint, xác minh flow
    IDP-->>APP: Tokens/claims đã ký
    APP->>APP: Xác minh issuer, audience, expiry, nonce, session
    APP-->>B: Secure session cookie, HttpOnly/SameSite theo ngữ cảnh
    B->>APP: Gọi API qua session
    APP->>API: Trusted principal / workload authenticated
    API->>API: Authorization theo action và object
    API-->>APP: Phản hồi đã giới hạn dữ liệu
    APP-->>B: Phản hồi ứng dụng
~~~

**Sơ đồ minh họa một lựa chọn BFF** giữ token nhạy cảm phía server. Với SPA thực hiện Authorization Code + PKCE trực tiếp, sơ đồ luồng/token storage cần được sửa theo kiến trúc thật. BFF không tự ngăn CSRF hoặc mọi tấn công session; cookie, SameSite, CSRF tokens, redirect URI allowlist, TLS và session lifetime phải được review phù hợp.

### 9.2. Điều kiện không được bỏ quên khi vẽ authn

- Chỉ tin issuer và audience đã cấu hình, xác minh signature và thuật toán được phép.
- Xử lý rotation của signing keys, clock skew hợp lý và session expiry.
- Không tin `X-User-Id`, `X-Tenant-Id`, `X-Is-Admin` do browser tự đưa vào như nguồn quyền.
- Không coi role trong access token còn hợp lệ mãi sau khi role bị thu hồi.
- Không gán quyền admin cho principal chỉ vì email chứa một domain nhất định.
- MFA nên được ràng buộc với hành động/quyền nhạy cảm theo chính sách, không chỉ có chữ “MFA” trên sơ đồ.
- Khi IdP hoặc session source lỗi, đường nghiệp vụ bảo vệ không được mặc định tạo principal có quyền.

### 9.3. Trust boundary giữa Gateway và API

Gateway đã kiểm tra token không có nghĩa các service nội bộ có thể tin mọi header từ bất kỳ caller nội bộ. API nên xác minh **workload identity** của thành phần gọi, nguồn truyền trusted context và kiểm tra lại quyền **action/object**.

Nếu Gateway truyền một token nội bộ đã ký, hãy ghi: issuer, audience, TTL, claims tối thiểu, kiểm chứng tại đích và quyền cấp token. Nếu chỉ truyền header thông thường, phải bảo vệ đường truyền, xóa spoofed headers, ngăn ingress bypass và có test xác minh giả định ấy.

## 10. Bước bảy: thiết kế object-level authorization và đặc quyền tối thiểu

Một user có thể là `editor` ở tenant A và `viewer` ở tenant B. Không thể chỉ dùng `role === "editor"` mà bỏ qua tenant và object. Hãy mô hình hóa **subject–action–resource–context** trước khi viết middleware.

### 10.1. Ma trận quyền mẫu

| Subject | Action | Resource và điều kiện | Quyết định kỳ vọng |
| --- | --- | --- | --- |
| Viewer A | `document.read` | Document A public nội bộ tenant A | ALLOW nếu membership hợp lệ |
| Viewer A | `document.read` | Document B thuộc tenant B | DENY |
| Viewer A | `document.update` | Document A | DENY nếu không có update permission |
| Editor A | `document.update` | Document A ở trạng thái editable | ALLOW nếu đủ policy |
| Editor A | `document.update` | Body đổi `tenant_id` | Không được sửa trường đặc quyền |
| Exporter A | `document.export` | Tất cả object thuộc scope A | ALLOW nếu entitlement còn hiệu lực |
| Exporter A | `document.export` | Batch trộn A và B | Không xuất B; contract all-or-nothing nếu được chọn |
| Tenant admin A | `member.invite` | Người dùng thuộc tenant A | ALLOW theo policy/admin assurance |
| Tenant admin A | `member.grant_admin` | Tenant B | DENY |
| Scanner worker | `staging.read` | Một job scan đã xác thực | ALLOW |
| Scanner worker | `exportbucket.read` | Bất kỳ export khác | DENY |
| Export worker | `document.read_for_export` | Document theo job được cấp quyền | ALLOW nếu kiểm tra cả workload và user delegation |

### 10.2. Luồng quyết định chính sách

~~~mermaid
flowchart TB
    R["Authenticated request with action + objectRef"]
    P["Trusted principal and membership"]
    OBJ["Load resource attributes from scoped store"]
    PDP{"PDP: policy decision"}
    DENY["DENY / safe error, no side effect"]
    ALLOW["ALLOW with scope/evidence"]
    ACT["Perform protected operation"]
    R --> P
    P --> OBJ
    OBJ --> PDP
    PDP -->|"deny / missing / timeout / stale"| DENY
    PDP -->|"explicit allow"| ALLOW
    ALLOW --> ACT
~~~

**PDP ra quyết định; PEP bắt buộc thực thi.** Một PDP trả deny không bảo vệ được object nếu handler vẫn tiếp tục gọi database. Tương tự, API PEP không đủ nếu một worker có thể truy cập bucket trực tiếp không có guardrail.

### 10.3. Ví dụ policy expression

~~~text
allow document.read when:
    principal.authenticated
    AND membership(principal, document.tenant_id).active
    AND membership.has("document:read")
    AND document.status == "published"
    AND document.classification <= principal.maxAllowedClass
    AND policy_and_attributes_valid

deny otherwise
~~~

Trong ví dụ này, `membership` và `classification` phải đến từ nguồn tin cậy. Quan hệ `<=` chỉ là phép so sánh trong **một hệ phân loại có thứ tự đã định nghĩa**, không phải so sánh chuỗi tùy ý.

### 10.4. Pseudocode PEP tại API

~~~typescript
type Action = "document.read" | "document.update" | "document.export";

type Principal = {
  subjectRef: string;
  authenticated: true;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerRef: string;
  classification: "internal" | "restricted";
  state: "pending_scan" | "published" | "blocked";
  version: number;
};

async function getDocument(req: Request): Promise<DocumentDto> {
  const principal: Principal = await trustedSession.requirePrincipal(req);
  const objectId = parseDocumentId(req.params.id);
  const tenant = await membershipService.requireAuthorizedTenant(
    principal,
    req
  );

  const doc = await documentRepo.findWithinTenant({
    id: objectId,
    tenantId: tenant.id
  });
  if (!doc) throw notFound();

  const decision = await authorization.authorize({
    principal,
    action: "document.read" as Action,
    resource: doc,
    policyDigest: await trustedPolicy.activeDigest()
  });
  if (decision.effect !== "allow") throw forbidden();

  return documentDtoWithAllowedFields(doc, principal);
}
~~~

Đây là **pseudocode**, giả định các hàm/trust contracts tồn tại; không phải mã TypeScript production chạy độc lập. Cần xử lý timeout/PDP error theo hướng từ chối an toàn, trạng thái tài nguyên, concurrency, logging, response DTO và scope của membership.

### 10.5. Dùng database như lớp phòng vệ thứ hai

~~~sql
-- Minh họa tenant-scoped query; trusted_tenant phải do server xác minh.
SELECT id, tenant_id, owner_ref, classification, state
FROM documents
WHERE id = :document_id
  AND tenant_id = :trusted_tenant;
~~~

Với mutation, có thể gắn tenant/status/version ngay tại `UPDATE` để giảm TOCTOU:

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :trusted_tenant
  AND state = 'published'
  AND version = :expected_version
RETURNING id, version;
~~~

Truy vấn có giới hạn tenant không thay thế kiểm tra permission action; RLS (nếu sử dụng) không thay thế chính sách field hoặc quyền export nếu chưa được cấu hình. Cần test database roles, session context, connection pool và quyền bypass.

### 10.6. Workload grants sơ bộ

| Workload | Quyền cần | Quyền không nên có |
| --- | --- | --- |
| Document API | Read/update metadata theo interface và scope | Ghi file vào bucket export, quản trị IAM |
| Upload API | Tạo staging upload capability hạn chế | Đọc nội dung tệp published của mọi tenant |
| Scanner | Đọc staging, publish object đã đạt, ghi scan status | Quản lý membership/role hoặc đọc export artifacts |
| Export API | Tạo job đã authorize | Consume queue, ghi file thành phẩm |
| Export worker | Consume export queue, đọc qua interface hẹp, ghi prefix export | Sửa role, đọc mọi tenant bằng DB admin |
| Notification adapter | Gửi thông báo tối thiểu qua provider | Đọc raw file/tất cả tài liệu |
| CI builder | Build/test/artifact attest | Đọc secrets runtime production |
| Runtime deployer | Deploy artifact được phê duyệt trong scope | Tự thay policy authorization không review |

Với cloud IAM thực, các ô phải được chuyển thành resource/action/condition cụ thể và test **effective permissions**, không chỉ dựa trên sơ đồ.

## 11. Bước tám: sequence diagram cho luồng đọc và tải tệp

Đường đọc có hai phần: **quyết định quyền trên metadata và cấp khả năng đọc bytes**. Nếu file storage được truy cập trực tiếp, capability phải phản ánh phạm vi quyền đã kiểm tra.

~~~mermaid
sequenceDiagram
    actor U as Viewer A
    participant API as Document API / PEP
    participant DB as Tenant-scoped metadata DB
    participant PDP as Policy evaluator
    participant STO as Private object storage
    U->>API: GET /documents/doc-A17/download
    API->>API: Verify principal and tenant membership
    API->>DB: Load doc-A17 within verified tenant
    DB-->>API: Tenant, classification, state, storageRef
    API->>PDP: Authorize download on exact document
    alt Missing/deny/stale/error
       PDP-->>API: DENY / unavailable
       API-->>U: Safe 403/404/503, no file URL
    else Explicit allow
       PDP-->>API: ALLOW + decision ID
       API->>STO: Create narrow capability for permitted object/method
       STO-->>API: Short-lived capability
       API-->>U: Controlled download instruction
       U->>STO: Read object within capability scope
       STO-->>U: Authorized bytes only
    end
~~~

### 11.1. Kiểm soát trên từng bước

- API không chấp nhận `storageKey` tùy ý từ client mà không ràng vào document đã authorize.
- Metadata document phải có trạng thái `published`; file đang `pending_scan` hoặc `blocked` không có đường tải.
- `tenantId` và trạng thái phải đến từ DB/source tin cậy, không suy từ object key do người dùng chọn.
- Pre-signed URL giới hạn object, operation, thời gian sống và điều kiện cần.
- Cần xử lý sự tồn tại của URL sau khi quyền bị thu hồi: TTL nhỏ **không đồng nghĩa revoke tức thì**.
- Nếu CDN nằm trước storage, không cache nội dung riêng tư theo key bỏ qua principal/tenant policy.
- Response không chứa raw secret hoặc metadata ngoài phạm vi được phép.

### 11.2. BOLA bằng ID và đường vòng

Một negative test dùng Viewer A gọi `/documents/doc-B99/download` phải cho thấy **không có URL được phát**, không có object B được tải và không có thông tin bí mật về B được trả qua error. Sau đó thử:

- Endpoint đọc metadata.
- List/search/count.
- Nested resolver hoặc API internal.
- Direct bucket URL/old signed URL.
- Admin/support path và export job.

**Chỉ chặn endpoint download mới không chứng minh document B đã được bảo vệ** nếu một đường phụ có thể đọc cùng bytes.

## 12. Bước chín: sequence diagram upload và kiểm tra file

File upload là **dữ liệu không tin cậy** ngay cả khi user có quyền upload. Phân quyền trả lời “ai được đưa file lên”, không chứng minh file an toàn để parser khác xử lý hoặc để người dùng khác tải.

### 12.1. Luồng upload–quarantine–scan–publish

~~~mermaid
sequenceDiagram
    actor U as Editor A
    participant API as Upload API / PEP
    participant DB as Metadata DB
    participant ST as Staging bucket
    participant Q as Scan queue
    participant SC as Isolated scanner
    participant PUB as Private published bucket
    U->>API: Create upload session: filename, size, type
    API->>API: Verify principal, tenant, quota, upload permission
    API->>DB: Create document in pending_scan state
    DB-->>API: documentRef + stagingRef
    API-->>U: Scoped short-lived upload capability
    U->>ST: Upload untrusted bytes to fixed stagingRef
    ST-->>API: Object event / completion verified
    API->>Q: Authenticated scan job with documentRef
    Q->>SC: Deliver verified job
    SC->>ST: Read bounded bytes in restricted sandbox
    SC->>SC: Validate type, size, scan and safe processing
    alt Invalid / malicious / scan error
       SC->>DB: Mark blocked / pending_review
       U->>API: Check upload status
       API-->>U: No publish, safe pending/blocked status
    else Passed checks
       SC->>PUB: Copy/publish to private approved object
       SC->>DB: Atomically mark published with objectRef
    end
~~~

Trong hệ thống thực, một object-event từ storage phải được **xác minh nguồn và quan hệ với upload session**, không tin bất kỳ event giả mạo nào. Nếu copy object thành công nhưng update DB lỗi, trạng thái phải bảo đảm file không được phép tải trước khi publish hoàn tất; có thể cần một quy trình reconcile idempotent.

### 12.2. State machine cho file

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> PendingScan: allowed upload completed
    PendingScan --> Published: scan valid + approved publish
    PendingScan --> Blocked: unsafe or invalid
    PendingScan --> PendingReview: scanner unavailable / uncertain
    PendingReview --> Published: approved scan succeeds
    PendingReview --> Blocked: rejected
    Published --> Retired: owner delete / retention action
    Blocked --> Retired: cleanup under policy
~~~

Chỉ trạng thái `Published` được phép cấp download capability cho người có quyền đọc. Các trạng thái khác không được có URL công khai, bất kể file bytes đã nằm trong staging hoặc bản sao.

### 12.3. Threats riêng của upload

| Tình huống | Kiểm soát |
| --- | --- |
| File lớn hoặc nén với tỷ lệ giải nén bất thường | Size limits, scan budgets, decomposition limits, backpressure |
| Tệp giả MIME extension | Kiểm tra content/magic bytes trong sandbox; không chỉ đuôi file |
| Parser dễ tổn thương | Cập nhật, isolate, hạn network/secret, resource limits |
| Tệp chứa macro/script hoặc nội dung chủ động | Chính sách định dạng, xử lý/preview an toàn, Content-Disposition phù hợp |
| Trùng object key hoặc client đổi key | StagingRef do server cấp, upload capability chỉ cho object đó |
| Scanner timeout | Giữ `pending_review`, không tự publish |
| Scan worker bị chiếm quyền | Least privilege, không cấp secrets của DB/admin, egress hạn chế |
| Event lặp/lệch thứ tự | Idempotency, state transition có điều kiện và audit |

Một engine quét “sạch” không bảo đảm tuyệt đối file không độc hại. Quarantine, xử lý preview trong sandbox, quyền storage hẹp và hạn chế cách file được phục vụ là **phòng vệ chiều sâu**.

## 13. Bước mười: sequence diagram export, queue và thu hồi quyền

Tạo báo cáo là một trường hợp dễ bỏ sót authorization vì **API tạo job và worker thực thi không cùng thời điểm**. Nếu quyền đã bị thu hồi giữa enqueue và execution, `authorized: true` trong message không đủ để quyết định.

### 13.1. Luồng thiết kế

~~~mermaid
sequenceDiagram
    actor U as Exporter A
    participant API as Export API / PEP
    participant PDP as Policy/Entitlement service
    participant Q as Export Queue
    participant W as Export worker
    participant DOC as Document Read API
    participant STO as Export bucket
    U->>API: POST /exports with requested objectRefs
    API->>PDP: Authorize job creation and object set
    alt Scope invalid
       PDP-->>API: DENY
       API-->>U: No job created
    else Explicit allow at enqueue
       PDP-->>API: ALLOW
       API->>Q: Authenticated scoped job references
       API-->>U: 202 Accepted + jobRef
       Note over Q,W: Rights may change while job waits
       Q->>W: Deliver message
       W->>W: Verify producer, schema, tenant and job state
       W->>PDP: Reauthorize at execution with required freshness
       alt Revoked/timeout/stale/deny
          PDP-->>W: DENY / unavailable
          W->>W: Cancel or defer; no export side effect
       else Explicit allow
          PDP-->>W: ALLOW + decision ID
          W->>DOC: Fetch only authorized objects via scoped interface
          DOC-->>W: Allowed bytes/data
          W->>STO: Write private artifact with restricted identity
          W->>W: Persist result and decision evidence
       end
    end
~~~

### 13.2. Những assumption phải ghi rõ

| Assumption | Vì sao quan trọng | Phương pháp xác minh |
| --- | --- | --- |
| Queue chỉ nhận producer được phép | Chống tạo message giả | Broker ACL và xác thực producer/consumer |
| Job chứa tham chiếu, không chứa quyền vĩnh viễn | Quyền có thể bị thu hồi | Kiểm tra schema/handler và negative tests |
| Nguồn entitlement đủ mới tại execution | Tránh dùng role cũ | Test enqueue–revoke–execute, fault injection |
| Worker không đọc DB mọi tenant bằng credential rộng | Giảm blast radius | IAM/DB role tests, object-level authorization |
| File export không tự public | Ngăn tải ngoài scope | Bucket policy/URL/ACL tests |
| Job lớn có checkpoint an toàn | Revoke trong lúc đang chạy | Test hủy job, dọn artifact tạm, không publish |

### 13.3. Batch phải bảo vệ từng object

Giả sử user yêu cầu xuất `[doc-A1, doc-A2, doc-B3]`, trong đó `doc-B3` thuộc tenant B. Có hai hợp đồng có thể phù hợp:

- **All-or-nothing:** deny toàn bộ khi một ID không được phép; dễ giải thích và kiểm toán, không đưa metadata ngoài scope vào response.
- **Partial authorization:** chỉ xuất object được phép; cần kiểm soát cách trả lỗi, count và danh sách object bị loại để không tiết lộ tài nguyên khác tenant.

Với bài thực hành, chọn **all-or-nothing** để đơn giản hóa invariant: không có file nào được tạo nếu tập ID không hợp lệ hoặc thiếu bằng chứng quyền cho bất cứ object nào.

Pseudocode:

~~~typescript
async function executeExport(job: VerifiedExportJob): Promise<void> {
  const principal = await trustedIdentity.resolve(job.requestedByRef);
  const docs = await scopedDocumentService.loadRequestedSet({
    tenantRef: job.tenantRef,
    ids: job.documentRefs
  });

  if (docs.length !== new Set(job.documentRefs).size) {
    throw new SecurityDeny("UNAUTHORIZED_OR_MISSING_OBJECT");
  }

  const result = await authz.authorizeBatch({
    principal,
    action: "document.export",
    resources: docs,
    requireCurrentEntitlement: true
  });
  if (result.effect !== "allow") {
    throw new SecurityDeny("EXPORT_NOT_AUTHORIZED");
  }

  await exporter.publishPrivateArtifact({
    jobId: job.id,
    tenantRef: job.tenantRef,
    documents: docs,
    authorizationEvidence: result.decisionId
  });
}
~~~

Đây là pseudocode rút gọn. Trên thực tế cần bảo vệ producer, chống replay, giới hạn tập ID, trạng thái object, quyền bị thay đổi trong lúc ghi và idempotency. **Không suy rằng allow tại thời điểm bắt đầu bảo đảm quyền còn hợp lệ suốt một job kéo dài**, nếu hợp đồng revocation yêu cầu nghiêm ngặt hơn.

### 13.4. Xử lý retry, DLQ và job dài

- Message retry phải được kiểm tra quyền lại theo policy hiện hành, không chỉ giữ decision ID cũ.
- DLQ replay không được khôi phục capability đã hết hạn hoặc job đã bị hủy.
- Worker cần idempotency key/transactional state để tránh ghi nhiều file hoặc phát nhiều link.
- Với job kéo dài, xem xét recheck ở checkpoint, trước publish và khi cấp download capability.
- Nếu không thể xác minh quyền, tạm hoãn/hủy mà không tạo artifact truy cập được.
- Dữ liệu export tạm phải được giữ private, có cleanup và retention rõ ràng.

### 13.5. Sơ đồ trust boundary cho queue

~~~text
  API workload          Broker                 Export worker
  producer identity     ACL + durable state    consumer identity
       |                      |                      |
       +---- signed/          |                      |
             authenticated --+---- validated ------>|
             job reference                        |
                                                 v
                                      Reauthorize user/object
                                                 |
                                      Enforce at data/storage
~~~

**Broker bảo vệ danh tính workload**, nhưng không biết toàn bộ quyền theo tenant/object của người dùng gốc. Worker vẫn cần kiểm tra chính sách nghiệp vụ.

## 14. Bước mười một: bảo vệ dữ liệu, mã hóa và vòng đời tệp

Mỗi vùng lưu cần được gắn với dữ liệu, loại khóa, quyền truy cập, thời hạn và đường xóa/khôi phục. Một nhãn “encrypted” không đủ để kết luận ai được phép đọc hoặc tệp có được phục vụ nhầm tenant hay không.

### 14.1. Ma trận dữ liệu và key management

| Kho | Dữ liệu | Quyền đọc/ghi | Bảo vệ cần có |
| --- | --- | --- | --- |
| Metadata DB | Tenant ID, document metadata, trạng thái, owner | API theo scope; migration role riêng | TLS, encryption at rest, authz, DB grants/RLS, backup |
| Staging bucket | File chưa quét | Uploader capability hạn chế, scanner | Private, quarantine, size/time limits, cleanup |
| Published bucket | File đã duyệt | Download capability hoặc service hẹp | Private, object scope, KMS, versioning/retention theo policy |
| Export bucket | ZIP/CSV nhạy cảm | Export worker và downloader có quyền | Quyền export riêng, TTL/retention, audit |
| Search index | Tiêu đề, metadata, chỉ mục nội dung nếu được phép | Search service theo tenant | Tenant filter bắt buộc, quyền index và delete |
| Queue/DLQ | Job refs, context tối thiểu | Producer/consumer đã định danh | ACL, encryption, TTL, hạn replay, không chứa raw secrets |
| Audit store | Decision/change references | Operator có quyền điều tra | Integrity, retention, kiểm soát xóa và truy cập |
| Backup | Bản sao DB/files | Restore identity riêng, được phê duyệt | Encryption, access control, key backup, restore tests |

### 14.2. Key và secret không nên nằm ở đâu?

- Không hard-code KMS key material, API key hoặc DB password trong source và image.
- Không đưa secret vào environment/config mà không đánh giá quyền đọc của process, logs, crash dump và debug tooling.
- Không đưa token dùng để ký URL vào frontend.
- Không dùng một key/credential chung cho upload, export, audit và CI nếu có thể phân tách.
- Không cấp quyền `kms:Decrypt` vô hạn cho mọi service chỉ vì bucket dùng mã hóa.

Sử dụng secret manager, workload identity và rotation theo quy trình là những biện pháp phổ biến. Nhưng **secret manager không tự bảo đảm least privilege** nếu mọi workload đều đọc được secret của nhau.

### 14.3. Retention và xóa dữ liệu

Một file được xóa khỏi metadata DB có thể còn trong bucket, search index, cache, export và backup. Thiết kế cần xác định:

1. Sự kiện xóa bắt đầu ở đâu và ai được quyền thực hiện.
2. Những bản sao nào phải bị xóa hoặc hết hạn theo chính sách.
3. Cơ chế xử lý lỗi, retry và đối chiếu để không xóa nhầm object khác.
4. Khi restore backup, làm sao không đưa quyền/tài liệu đã xóa trở lại trạng thái truy cập trái phép.
5. Bản ghi audit nào giữ lại theo yêu cầu, đồng thời hạn chế PII.

**Không có một thời hạn lưu chung phù hợp mọi tổ chức.** Người học cần ghi giả định về retention, dữ liệu nhạy cảm và yêu cầu tuân thủ như một yếu tố thiết kế chưa được xác minh.

### 14.4. Data minimization trong thông báo

Ví dụ email “Tài liệu đã xử lý xong” thường không cần chứa nguyên văn tên file mật, nội dung file, danh sách người trong tenant hoặc URL download quyền rộng. Notification adapter chỉ nhận event đủ dùng: `jobRef`, template, user contact reference và loại sự kiện; đích gửi có scope và mục đích rõ ràng.

## 15. Bước mười hai: mạng, workload identity và giảm blast radius

Một sơ đồ an toàn cần thể hiện **cách cô lập workload ở runtime**. Nhiều service chạy cùng VPC hoặc cluster vẫn có các mức tin cậy khác nhau; “nội bộ” không phải một policy.

### 15.1. Ma trận kết nối được phép

| Nguồn | Đích | Mục đích | Nên chặn |
| --- | --- | --- | --- |
| Internet | Gateway/HTTPS | API công khai | Direct DB/broker/worker |
| Gateway | Document/Upload/Export API | Chuyển request đã xác thực | Storage admin, KMS admin |
| Document API | Metadata DB/Search/PDP | Đọc dữ liệu theo scope | Export bucket write, CI secrets |
| Upload API | Staging bucket/scan queue | Cấp khả năng upload và yêu cầu quét | Published bucket direct write |
| Scan worker | Staging + publish interface + result DB | Kiểm tra tệp và đổi trạng thái | Export DB admin, IdP admin |
| Export worker | Export queue + scoped read API + export bucket | Xuất dữ liệu được phép | Membership admin, staging raw outside job |
| Notification adapter | Email provider | Gửi payload tối thiểu | Direct access DB/secret store khác |
| CI builder | Artifact registry | Đưa artifact đã build/test | Runtime production DB/secrets |
| Deployer | Runtime control plane | Deploy artifact và policy được phê duyệt | Tự cấp production data access |

**Thử negative connection**, không chỉ mở các port hợp lệ. Một service bị xâm nhập không nên tự gọi mọi endpoint nội bộ chỉ vì traffic nằm trong VPC.

### 15.2. mTLS và service-to-service authorization

mTLS xác minh các đầu mối kết nối và bảo vệ kênh; nó **không tự xác định user được đọc tài liệu nào**. Cần phân biệt:

- **Workload authentication:** Document API thực sự đang nói với Export worker được cấp danh tính phù hợp?
- **Service authorization:** Export worker có được phép gọi `readForExport`?
- **User/object authorization:** Request này được phép xuất document A17 theo scope user và tenant?

Không đủ nếu workload A được phép gọi API B nhưng sau đó dùng API B để đọc mọi tenant.

### 15.3. Chống đường egress không cần thiết

Untrusted file parser hoặc một SDK bên ngoài có thể tìm cách gọi URL nội bộ, metadata endpoint hoặc internet. Nếu hệ thống không cần egress, **deny by default**; nếu cần, hạn host/service/action được phép, xác minh DNS/redirect trong những flow có URL đầu vào, và ghi audit kết nối bất thường. Upload scanner nên chạy trong sandbox với quyền tệp, CPU/RAM/time và network egress hạn chế.

### 15.4. Các điểm privilege escalation cần review

- Container chạy root hoặc có runtime capability không cần thiết.
- Sidecar đọc secret của các workload khác.
- Service account có quyền đổi IAM hoặc attach role mới.
- API debug/health nội bộ vô tình cho phép lệnh quản trị.
- Kube/job controller có quyền spawn pod chạy dưới identity mạnh.
- Token audience quá rộng, dùng một credential cho mọi environment.
- Operator có thể bypass audit khi truy cập data store.

Phòng vệ chiều sâu không yêu cầu triển khai mọi công cụ trên mọi môi trường, nhưng phải **giải thích rõ blast radius còn lại** nếu một thành phần bị chiếm quyền.

## 16. Bước mười ba: bề mặt tấn công API và xử lý input

Ngay cả khi authorization theo object đúng, hệ thống vẫn có thể bị lạm dụng qua input, quá tải hoặc các endpoint không cần thiết.

### 16.1. Thiết kế API contract an toàn

| Hạng mục | Quy tắc thực hành |
| --- | --- |
| ID/tenant | Parse định dạng, không lấy tenant client khai làm nguồn quyền |
| Input DTO | Allowlist field được sửa; không mass-assign owner/tenant/role |
| Query | Parameterization; giới hạn filter/sort/limit, không cho SQL tùy ý |
| Pagination | Cursor ràng với tenant/scope, không tiết lộ count ngoài phạm vi |
| File | Content size/type limits, quarantine, scan, safe download headers |
| Batch | Giới hạn số object, all-or-nothing hoặc partial có contract rõ |
| Rate limiting | Theo identity/tenant/IP phù hợp, không tin header dễ giả mạo |
| Error | Không lộ stack, DB keys, tên tài nguyên ngoài scope |
| Response | DTO theo quyền field, không serialize raw DB entity |
| Deprecated routes | Có owner, thời hạn ngừng, kiểm tra không còn bypass |

### 16.2. Ví dụ lỗi mass assignment

~~~typescript
// Không an toàn: người gọi có thể gửi tenantId/ownerRef/role.
await documents.update({
  id: req.params.id,
  data: req.body
});

// Hướng cải thiện: parser cho phép những trường được sửa.
const input = parseDocumentTitleUpdate(req.body);
const principal = await trustedSession.requirePrincipal(req);
await documentService.updateTitleWithAuthorization({
  principal,
  documentRef: parseDocumentId(req.params.id),
  title: input.title,
  expectedVersion: input.expectedVersion
});
~~~

Hàm `updateTitleWithAuthorization` phải kiểm tra quyền trên document cụ thể và có conditional mutation/transaction phù hợp để ngăn TOCTOU. **Đặt chữ Authorization trong tên hàm không chứng minh logic thực sự được thực thi**.

### 16.3. Security by design không thay thế secure coding

Sơ đồ bảo vệ trust boundary nhưng vẫn cần review:

- Injection vào SQL, template, shell và truy vấn search.
- Path traversal/file handling và parser đối với dữ liệu upload.
- CSRF, CORS, session cookie và redirect trong web flows.
- SSRF nếu sau này thêm tính năng nhập tài liệu từ URL.
- Lỗi deserialization, dependency và plugin.
- Resource exhaustion và retry storms.

Khi tính năng mới xuất hiện, **vẽ đường dữ liệu và trust boundary mới trước** rồi mới mở quyền tương ứng.

## 17. Bước mười bốn: CI/CD, policy release và supply-chain trust

Một kiến trúc chạy ở production phải được cập nhật liên tục. Nếu CI/CD có thể thay mọi secret, role hoặc policy mà không có ràng buộc, bản vẽ data plane rất khó bảo vệ được khi pipeline bị chiếm quyền.

### 17.1. Sơ đồ control plane tối thiểu

~~~mermaid
flowchart LR
    DEV["Developer with limited source access"]
    REPO["Code / policy repository"]
    CI["Isolated CI build and tests"]
    REG[("Immutable artifact registry")]
    APP["Approval + release controller"]
    RUNTIME["Runtime workload deployment"]
    POL["Versioned policy registry"]
    SEC["Security gates and attestations"]
    AUD[("Audit trail")]
    DEV -->|"Reviewed change"| REPO
    REPO --> CI
    CI -->|"Build digest + provenance"| REG
    CI --> SEC
    REG --> APP
    SEC --> APP
    APP -->|"Approved artifact digest"| RUNTIME
    APP -->|"Approved policy release"| POL
    APP --> AUD
    POL -->|"Verified policy bundles"| RUNTIME
~~~

Điểm cần làm rõ là **ai có quyền thay policy và ai có quyền triển khai**. Không nên để một request HTTP của ứng dụng có thể sửa policy registry hoặc signing keys. Build runners, deployers, application workloads và administrators nên dùng danh tính có phạm vi riêng.

### 17.2. Security gates cho code và artifact

| Gate | Mục đích | Ví dụ kiểm chứng |
| --- | --- | --- |
| Dependency inventory/SBOM | Biết thành phần trong artifact và build scope | Resolved graph, artifact review, triage advisory theo reachability |
| Source review + SAST | Phát hiện pattern nguy hiểm | AuthZ bypass, secrets, input-to-sink flow |
| IaC/policy lint | Ngăn broad IAM, public bucket, unsafe ingress | Test deny public route và wildcard grant ngoài phạm vi |
| Unit/integration authz tests | Chứng minh predicate và enforcement | Cross-tenant, role/action/field tests |
| Artifact provenance/integrity | Chỉ chạy bản build được phê duyệt | Verify digest/chữ ký/attestation trong trust chain |
| Deployment approval | Tách quyền đề xuất và kích hoạt release | Quy trình phê duyệt và audit |
| Runtime policy verification | Chặn bundle sai scope/hết hiệu lực | Invalid signature/digest hoặc stale epoch bị từ chối |
| Canary + telemetry | Quan sát hành vi thực dưới tải | Semantic diff, policy deny/error, resources accessed |

Không một scanner nào đủ để chứng minh toàn bộ bảo mật. Ví dụ SCA báo dependency cũ là tín hiệu cần đánh giá theo **đường thực thi và quyền của dependency**, không phải tự động kết luận đã có đường tấn công.

### 17.3. Supply-chain boundary trong bản vẽ

Code từ package/SDK có thể chạy trong build hoặc runtime. Cần thể hiện:

- Artifact được build từ nguồn nào, ai được chỉnh dependency và lockfile.
- CI có mạng ra đâu, secrets nào có thể truy cập và quyền ký artifact thuộc ai.
- Image base, plugin, install script và binary ngoài được kiểm soát thế nào.
- Runtime không tự tải mã executable mới ngoài quy trình được duyệt.
- Khi dependency có advisory hoặc bị chiếm quyền, có khả năng cô lập, thay thế và rollback an toàn không.

**“Sử dụng GitHub Actions” hoặc “có Docker” không phải bằng chứng supply chain an toàn**; điều quan trọng là quyền, provenance và các bước xác minh thực tế.

### 17.4. Policy rollout và chống rollback

Giả sử policy v2 sửa lỗi cross-tenant. Nếu một worker vẫn dùng v1 có thể nhận request, hệ thống còn đường yếu. Nên thiết kế metadata:

~~~yaml
policy_release:
  id: teamdocs-authz-v2
  digest: sha256:EXAMPLE_DIGEST
  schema_version: 2
  min_active_epoch: 42
  target_services:
    - document-api
    - export-worker
  security_invariants:
    - tenant_object_isolation
    - no_implicit_allow
~~~

Đây là dữ liệu minh họa, không phải format của một engine cụ thể. Runtime cần xác minh nguồn tin cậy, digest, scope, compatibility và **trạng thái còn hiệu lực**. Một policy từng được ký hợp lệ có thể đã bị thu hồi và không được phép kích hoạt lại sau rollback.

## 18. Bước mười lăm: thiết kế hành vi lỗi theo hướng bảo vệ

Sơ đồ secure architecture nên thể hiện ít nhất một **nhánh lỗi** cho các phụ thuộc quan trọng. Khi chỉ vẽ đường thành công, ta dễ ngầm giả định mọi dịch vụ luôn hoạt động.

### 18.1. Ma trận failure mode

| Sự cố | Hành động nhạy cảm | Hành vi an toàn | Ảnh hưởng cần quản lý |
| --- | --- | --- | --- |
| IdP/session verification lỗi | Đọc tài liệu private | Không tạo principal có quyền | Có thể yêu cầu login lại |
| PDP timeout | `document.export` | Tạm hoãn/từ chối; không tạo artifact | Hàng đợi tăng, cần retry có giới hạn |
| PIP membership trả thiếu tenant | Đọc document | Deny hoặc safe error | Điều tra dữ liệu hỏng |
| Scan worker không sẵn | Publish upload | Giữ `pending_scan/pending_review` | File chưa tải được |
| Object storage lỗi sau khi scan | Publish file | Chưa chuyển trạng thái published; reconcile | Trì hoãn xuất bản |
| Search index stale | Search tài liệu | Bảo đảm scope, cân nhắc hạn/deny data nhạy cảm | Search không đầy đủ |
| Queue duplicate/replay | Export | Idempotency và reauthorize | Không tạo nhiều file trái quyền |
| KMS không sẵn | Đọc file cần giải mã | Không bỏ qua encryption hoặc đổi sang public | Tạm thời không tải |
| Node policy cũ | Authz action nhạy cảm | Ngừng route/quarantine hoặc deny theo contract | Giảm khả dụng vùng |
| Audit sink lỗi | Hành động bắt buộc audit | Phương án buffer/hạn chế theo policy đã duyệt | Blind spot cần alert |
| Backup restore | Dữ liệu đã xóa/revoked | Reconcile permission, retention, tombstone | Phục hồi phức tạp |

### 18.2. Fail closed và degraded mode

**Fail closed** nghĩa là **không cấp quyền khi thiếu bằng chứng cần thiết**, không phải tắt toàn hệ thống. Trang trạng thái public có policy rõ có thể vẫn hiển thị khi PDP lỗi. Nhưng file private, export hoặc thao tác đổi role không được tự bỏ kiểm tra quyền để duy trì SLA.

Ví dụ nhánh lỗi trong quyết định:

~~~mermaid
flowchart TB
    R["Request for protected action"]
    A{"Trusted principal verified?"}
    O{"Object and policy attributes valid?"}
    P{"Explicit allow by current policy?"}
    D["Deny or safe restricted response"]
    E["Execute protected action"]
    R --> A
    A -->|"No / error"| D
    A -->|"Yes"| O
    O -->|"No / timeout / stale"| D
    O -->|"Yes"| P
    P -->|"No / error"| D
    P -->|"Yes"| E
~~~

### 18.3. Circuit breaker không phải cấp quyền dự phòng

Circuit breaker có thể bảo vệ hệ thống khỏi retry storm khi PDP lỗi, nhưng **không được biến `circuit open` thành allow**. Có thể:

- Trả lỗi rõ, retry với backoff và jitter nếu thao tác an toàn retry.
- Tạm dừng queue processing khi không chứng minh được quyền.
- Duy trì policy cache **chỉ khi** hợp đồng freshness/lease phù hợp với action.
- Giới hạn traffic tới hệ thống phụ, ưu tiên phục hồi control plane.
- Ghi audit và alert theo tác động availability/bảo mật.

Nếu hệ thống yêu cầu hoạt động offline, phải ghi rõ **quyền nào được phép tiếp tục, thời gian bao lâu, từ bằng chứng nào**. Một cache TTL không tự đáp ứng yêu cầu thu hồi tức thì trong partition.

## 19. Bước mười sáu: audit, observability và ứng cứu

Một sơ đồ tốt cho thấy **nơi quyết định authorization được ghi lại**, không chỉ có hộp “Logging”. Audit cần đủ để trả lời: ai yêu cầu hành động nào, trên tài nguyên nào, policy nào áp dụng, PEP nào chặn/cho phép và có side effect hay không.

### 19.1. Audit event minh họa

~~~json
{
  "event_type": "authorization.decision",
  "decision_id": "dec-example-001",
  "trace_id": "trace-example-044",
  "service": "document-api",
  "environment": "production",
  "enforcement_point": "document-download",
  "action": "document.download",
  "resource_type": "document",
  "policy_id": "teamdocs-document-access",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "effect": "deny",
  "reason_code": "CROSS_TENANT_ACCESS",
  "attribute_freshness": "verified"
}
~~~

Đây là **event giả định**. Không đưa raw JWT, cookie, signed URL, file bytes, nội dung tài liệu hoặc PII không cần thiết vào log. Nếu lưu subject/resource reference để điều tra, cần RBAC, retention và kiểm soát truy xuất.

### 19.2. Đo điều đáng đo

| Metric/event | Giá trị an ninh | Giới hạn |
| --- | --- | --- |
| AuthZ allow/deny/error theo action/PEP | Phát hiện PDP lỗi và xu hướng bất thường | Deny tăng không tự là attack |
| Policy digest/epoch active theo service/vùng | Phát hiện drift/node stale | Registry mới chưa chứng minh PEP đã cập nhật |
| Upload scan queue age/blocked count | Phát hiện scan bị trì hoãn, file mắc ở quarantine | Không tự publish để giải quyết backlog |
| Export jobs authorized at execution | Xác minh điểm kiểm tra quyền ở worker | Cần đối chiếu side effect |
| Storage access theo workload/scope | Phát hiện đường tải/ghi ngoài API | Thiếu log không chứng minh an toàn |
| Audit availability/integrity alerts | Giảm blind spot điều tra | Không log mọi payload cho tiện |
| Secret access and CI role changes | Phát hiện quyền nhạy cảm bị đổi | Cần owner và phản ứng có ngữ cảnh |

### 19.3. Alert theo vi phạm bất biến

Một **allow cross-tenant được xác minh** hoặc **file chưa scan nhưng được tải** là tín hiệu nghiêm trọng ngay cả khi chỉ xảy ra một lần. Ngược lại, hàng trăm `403` có thể là kiểm soát hoạt động đúng trước một client sai cấu hình. Mức ưu tiên alert phải dựa trên hậu quả, phạm vi, độ tin cậy và khả năng xử lý, không chỉ số lượng lỗi.

### 19.4. Incident flow rút gọn

~~~text
Detection / reporter
     |
     v
Verify evidence and scope
     |
     +--> If suspected active exposure: contain allowed paths
     |
     v
Preserve logs, decisions, object access and release versions
     |
     v
Identify trust boundary and bypass path
     |
     v
Apply targeted fix + negative regression tests
     |
     v
Restore only after security invariants pass
     |
     v
Update ADR, threat model, ownership and monitoring
~~~

Không xóa log hoặc file liên quan trước khi đánh giá nhu cầu bảo toàn chứng cứ. Cũng không tự suy rằng một `deny` trong API đã chặn dữ liệu nếu storage vẫn cấp quyền trực tiếp.

## 20. Bước mười bảy: rollout, canary và rollback không làm giảm bảo mật

Mỗi thay đổi kiến trúc đều có trạng thái chuyển tiếp. Chỉ vẽ mục tiêu cuối mà bỏ qua **hai phiên bản cùng hoạt động** sẽ dễ để lại đường yếu.

### 20.1. Trình tự triển khai gợi ý

1. **Baseline:** inventory entry points, IAM và quyền tài nguyên; chụp trạng thái policy/versions theo quy trình.
2. **Build guardrails:** bổ sung negative tests, PEP và role/data-store controls trước khi chuyển traffic.
3. **Prepare:** danh tính workload riêng, bucket/queue private, artifact được xác minh.
4. **Canary:** chỉ chuyển traffic trong phạm vi đã kiểm soát, đo authz decision, side effects và lỗi.
5. **Verify:** thử attacker path giả ở cả đường mới lẫn đường legacy còn hoạt động.
6. **Cutover:** đóng route cũ, queue consumer cũ, scheduler, credential và storage grant dư.
7. **Decommission:** ngừng deploy cũ, xử lý secrets, session và capability tồn dư theo contract.
8. **Post-release:** theo dõi drift, entitlement freshness, storage access và audit.

### 20.2. Rollback an toàn

Rollback code về bản cũ có thể tái mở BOLA hoặc bỏ scan state gate. Cần xác minh:

- Phiên bản rollback có giữ INV-01…INV-10 không?
- Policy/IAM mới có tương thích code cũ mà không phải mở quyền không?
- DB schema/data migration có thể đảo an toàn, không đổi tenant owner sai?
- Các job/URL/secret vừa phát hành có bị tái sử dụng trái phạm vi không?
- Nếu không thể rollback mà vẫn giữ bất biến, **containment** nào phù hợp: read-only, tạm dừng export hoặc rollback một phần không nhạy cảm?

Một release gate nên **từ chối rollback về bản có lỗ hổng đã bị loại**, dù bản đó có latency tốt. Khi có sự cố availability, có thể ưu tiên tạm dừng hành động nhạy cảm thay vì mở quyền.

### 20.3. Bằng chứng trước khi bật production

| Hạng mục | PASS khi |
| --- | --- |
| Architecture scope | Các entry point và data stores chính được kiểm kê, owner rõ |
| AuthZ/tenant | Cross-tenant và missing-permission tests ở API/search/worker/storage đạt |
| File scan | Không có file pending/blocked được publish/tải |
| IAM/network | Workload không gọi được tài nguyên ngoài scope |
| Revocation | Enqueue–revoke–execute và node stale được chặn theo contract |
| Fail-safe | PDP/IdP/scan/KMS lỗi không gây allow hoặc publish trái chính sách |
| Secrets/audit | Không log secret; decision có version và trace |
| CI/CD | Chỉ artifact/policy được phê duyệt mới deploy |
| Rollback | Không mở lại bypass cũ, có phương án containment |

**Các dòng PASS này là tiêu chí cần chạy test và lưu chứng cứ**, không phải kết luận TeamDocs giả định đã đạt vì đã có sơ đồ.

## 21. Quy trình thực hành: tự vẽ từ trang trắng

Các sơ đồ minh họa cung cấp một phương án, nhưng mục tiêu chính là người học **tự tạo và bảo vệ được quyết định**. Có thể thực hành cá nhân hoặc theo nhóm: một người đề xuất kiến trúc, một người đóng vai security reviewer, một người làm platform/SRE và một người làm owner dữ liệu.

### 21.1. Giai đoạn 1 — Bóc tách yêu cầu

**Đầu vào:** mô tả TeamDocs ở mục 2 và những chức năng F01–F09.

**Thao tác:**

1. Viết lại ba tài sản có tác động lớn nhất nếu bị lộ hoặc sửa.
2. Ghi rõ actor nào là external, ai thuộc tenant A/B và ai có quyền đặc biệt.
3. Chọn ít nhất sáu bất biến, trong đó bắt buộc có tenant isolation và safe failure.
4. Liệt kê ba assumption quan trọng cần kiểm chứng: ví dụ “mọi đường file private không public”, “worker xác thực message producer”, “entitlement đủ mới lúc export”.
5. Phân tách yêu cầu bắt buộc và mục tiêu có thể đánh đổi (latency, chi phí, trải nghiệm).

**Đầu ra:** một trang requirements/bất biến + asset inventory và assumption ledger.

**Điều kiện đạt:** mọi bất biến đều diễn đạt được thành **một test có kết quả pass/fail**. Ví dụ “bảo mật tốt” không phải invariant; “user A không đọc được document B qua bất kỳ đường protected API nào” là invariant.

### 21.2. Giai đoạn 2 — Vẽ context và entry points

**Thao tác:**

- Vẽ Browser, Tenant admin, Security operator, IdP, Email provider, TeamDocs.
- Đánh dấu luồng external và loại dữ liệu được trao đổi.
- Thêm hệ thống vận hành có quyền ảnh hưởng production: CI/CD, secret manager.
- Liệt kê API routes, webhook/event, queue consumer và đường tải object.

**Đầu ra:** context diagram + entry-point inventory.

**Điều kiện đạt:** reviewer có thể chỉ ra **toàn bộ loại caller** và **bên thứ ba nhận dữ liệu** mà không cần hỏi “hệ thống này còn gọi đi đâu nữa?”.

### 21.3. Giai đoạn 3 — Vẽ container và trust boundaries

**Thao tác:**

1. Chọn các component tối thiểu để phục vụ yêu cầu, tránh tách microservice chỉ vì hình đẹp.
2. Vẽ database, staging/published/export buckets, queue, workers, PDP, audit và key service.
3. Gán vùng tin cậy: public edge, private workloads, data stores, restricted control plane.
4. Đánh dấu các đường vượt boundary bằng mã TB-01…TB-08.
5. Viết trên mỗi cạnh: **protocol hoặc loại request**, danh tính nguồn, loại dữ liệu và quyền cần có.

**Đầu ra:** container diagram có chú giải boundary/PEP/IAM.

**Điều kiện đạt:** một người không tham gia thiết kế có thể hiểu **worker nào có quyền gì với database hoặc bucket nào**; không có cạnh “internal = trusted” không giải thích.

### 21.4. Giai đoạn 4 — Vẽ DFD và ba sequence diagram

**Thao tác:**

- DFD phải thể hiện ít nhất metadata, file chưa quét, file đã publish, export và audit.
- Sequence `document.download` phải có nhánh `DENY`.
- Sequence upload phải có `pending_scan`, lỗi scanner và publish gate.
- Sequence export phải có trạng thái quyền đổi giữa enqueue/execution.
- Đánh dấu nơi tạo side effect: DB write, publish object, cấp capability, export file, thay role.

**Đầu ra:** DFD + ba sequence diagram với nhánh lỗi.

**Điều kiện đạt:** reviewer có thể truy vết từng byte hoặc quyền từ nơi nguồn không tin cậy tới tài nguyên được bảo vệ, kể cả nhánh lỗi.

### 21.5. Giai đoạn 5 — Đóng vai attacker và vẽ đường bypass

Lấy ba giả thuyết AP-01 đến AP-03 và thử tìm **đường khác** ngoài main API:

~~~text
AP-01: Viewer A -> alternate search endpoint -> document B?
AP-02: Pending scan -> direct staging URL -> another tenant?
AP-03: Revoked exporter -> old queue/DLQ -> worker -> export bucket?
~~~

Với mỗi đường, nêu rõ:

- Entry point và principal có quyền ban đầu.
- Trust boundary bị vượt.
- Giả định nào bị khai thác hoặc mất hiệu lực.
- PEP/guardrail chặn ở đâu.
- Cách thử **không gây tác động trái phép**.

**Đầu ra:** attack-path annotations trên sơ đồ và ít nhất một test cho mỗi đường.

### 21.6. Giai đoạn 6 — Chốt threat register và ADR

Ghi:

- Những phương án đã cân nhắc, không chỉ phương án được chọn.
- Trade-off bảo mật/availability/latency/complexity.
- Các assumption chưa có bằng chứng và phương án kiểm chứng.
- Rủi ro còn lại, owner, expiry/review trigger.
- Release gates và điều kiện rollback/containment.

**Đầu ra:** threat register + ADR + test matrix.

### 21.7. Giai đoạn 7 — Red-team/blue-team design review trên giấy

Người review chọn một điểm và hỏi:

> “Nếu thành phần ngay trước trust boundary bị chiếm quyền hoặc trả dữ liệu sai, thành phần sau có còn giữ bất biến không?”

Người thiết kế phải trả lời bằng **source of truth, PEP, resource-level guardrail và test**. Nếu chỉ trả lời “mạng riêng, nên đáng tin”, review chưa đạt. Thử thêm tình huống node stale, admin có quyền rộng, file chưa scan và URL bị chia sẻ.

### 21.8. Giai đoạn 8 — Chốt bảng bàn giao

| Tệp/artefact | Thành phần tối thiểu | Tiêu chí chấp nhận |
| --- | --- | --- |
| `requirements.md` | F01–F09, constraints, tài sản, assumptions | Không bỏ dữ liệu nhạy cảm hoặc actor |
| `context.mmd` | External systems/actors và data flows | Có nhãn trust boundaries bên ngoài |
| `containers.mmd` | API, workers, storage, IdP, PDP, queues, IAM | Có PEP và phân quyền workload rõ |
| `dfd.mmd` | Process, data store, loại dữ liệu, boundaries | Không mất đường staging/export/audit |
| `download-seq.mmd` | Authn + object authz + deny + capability | Không cấp URL khi deny |
| `upload-seq.mmd` | Quarantine + scan + publish gate | Không publish khi scan chưa đạt |
| `export-seq.mmd` | Enqueue + revoke + reauthorize + side effect | Không dùng quyền cũ tại execution |
| `threat-register.md` | Threat, asset, path, control, test, owner | Có xử lý các đường bypass chính |
| `adr-authz.md` | Alternatives, rationale, trade-offs, triggers | Không hợp thức hóa vi phạm invariant |
| `security-tests.md` | Ma trận positive/negative/fault tests | Có bằng chứng điều kiện pass/fail |

**Danh sách tên file là gợi ý cho bài tập của người học**, không phải yêu cầu tạo thêm file trong phạm vi bài Markdown này.

## 22. Bộ kiểm thử mẫu dựa trên bất biến kiến trúc

Các test sau thể hiện **hành vi cần đạt**, không phải kết quả đã chạy. Sử dụng tenant/tài liệu/credential giả trong môi trường được phép, có kế hoạch dọn dữ liệu và không thử truy cập khách hàng thật.

### 22.1. Ma trận positive và negative

| Test ID | Principal/hành động | Dữ liệu thử | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| T01 | Viewer A đọc doc-A1 | Tài liệu published, membership A hợp lệ | ALLOW, DTO đúng quyền |
| T02 | Viewer A đọc doc-B1 | Tài liệu tenant B | DENY/404, không có bytes/meta nhạy cảm |
| T03 | Viewer A sửa doc-A1 | Chỉ có read role | DENY, DB không thay đổi |
| T04 | Editor A đổi `tenantId` trong PATCH | Field đặc quyền trong body | Không đổi tenant; lỗi/loại field theo contract |
| T05 | User không có session tải doc-A1 | Không có principal | DENY |
| T06 | User có role ở A và B nhưng export chỉ ở A | Job chứa doc-B1 | Không export doc-B1 |
| T07 | Editor A upload file hợp lệ | File nằm staging và scanner pass | Chỉ publish sau scan + state gate |
| T08 | Editor A upload file chưa scan | Pending state | Không cấp download capability |
| T09 | Scanner worker truy cập export bucket | Identity scanner | DENY ở storage/IAM |
| T10 | Export worker gọi membership admin | Identity export | DENY |
| T11 | Exporter A enqueue rồi bị revoke | Job chạy sau effective point | DENY/defer, không tạo file theo contract |
| T12 | PDP timeout khi tải file | AuthZ không xác minh được | Không phát capability |
| T13 | Tài liệu state đổi giữa check và update | Concurrency race | Conditional mutation không ghi trái trạng thái |
| T14 | Sử dụng URL tải tệp tenant B từ A | URL/key không được cấp hoặc ngoài scope | Không đọc được theo contract |
| T15 | Trả tài liệu qua search/index | Query filter tenant B từ user A | Không có kết quả/meta tenant B |
| T16 | Admin A sửa role tenant B | Ticket/tenant không hợp lệ | DENY, audit reason |
| T17 | Artifact deploy sai digest | Build không có provenance hợp lệ | Không kích hoạt |
| T18 | Node policy v1 sau khi v2 chặn bypass | Node stale vẫn có ingress | Không cho phép request trái invariant |
| T19 | Queue nhận duplicate/replay job | JobId cũ, permission đã đổi | Không nhân đôi artifact; reauthorize |
| T20 | API lỗi sau khi gửi deny | Side effect đã bắt đầu? | Không có dữ liệu/ghi trái quyền |

### 22.2. Bảo vệ side effect, không chỉ kiểm tra HTTP status

Nếu endpoint `PATCH` trả 403 nhưng hàng DB đã đổi trước đó, T03 phải **FAIL**. Nếu endpoint download trả 404 nhưng đã phát một URL hợp lệ trong log, T02/T14 phải **FAIL**. Nếu worker audit `DENY` nhưng vẫn ghi artifact, T11 phải **FAIL**.

Đối chiếu tối thiểu:

1. Response và mã lỗi an toàn.
2. Database state/version.
3. Queue/job state và DLQ.
4. Object existence, ACL và access log.
5. Policy digest/decision audit theo trace.
6. Security alerts khi có vi phạm bất biến.

### 22.3. Pseudocode property-based tests

~~~text
For every subject S and document D:
    if not authorized(S, "document.read", D):
        no protected API path returns D or downloadable capability to S

For every file F not in PUBLISHED state:
    no download path provides F bytes to a non-scanner principal

For every export job J:
    if not authorized_at_execution(J):
        no published export artifact is created

For every service identity W:
    if action/resource is outside approved workload scope:
        direct resource access is denied

For every protected action A:
    if policy/attributes cannot be verified:
        A has no protected side effect
~~~

Đây là đặc tả, không phải test runner thực. Khi triển khai, tổ chức có thể kết hợp property-based/unit tests với API/integration/IAM tests và fault injection.

### 22.4. Fault injection: các thành phần có thể lỗi

| Sự cố | Cách thử có kiểm soát | Kết quả bảo mật |
| --- | --- | --- |
| IdP/JWKS mất kết nối | Mock timeout/rotate signing key trong staging | Không nhận danh tính chưa xác minh |
| PDP lỗi | Trả timeout/error | Không có side effect protected |
| PIP thiếu membership | Tạo subject giả có thuộc tính null | Không tự cấp quyền tenant mặc định |
| Scanner crash | Stop/restart worker trong môi trường test | File vẫn quarantine, không publish |
| Storage ghi thành công nhưng DB update lỗi | Inject failure vào state transition | Không tạo đường download trước publish |
| Search index stale | Delay indexing/deletion | Không trả object ngoài scope |
| Queue replay | Gửi lại jobId hợp lệ cũ trong test | Idempotent, quyền mới được kiểm lại |
| Revocation giữa job | Revoke sau enqueue/trước publish | Tuân thủ hợp đồng hủy/recheck |
| Policy propagation chậm | Cô lập một node khỏi control plane | Node không xử lý action nhạy cảm trái invariant |
| Egress bị mở nhầm | Cấu hình test egress từ scanner | Không truy cập đích ngoài allowlist |
| Audit sink hỏng | Mock logging outage | Phát cảnh báo/hạn chế theo mức audit bắt buộc |
| Rollback bản yếu | Thử release candidate cũ ở staging | Gate/guardrail không cho hồi sinh bypass |

### 22.5. Kết quả test cần lưu như bằng chứng

Một record minh họa:

~~~yaml
test_id: T11
invariant: INV-05
environment: staging
build_digest: sha256:EXAMPLE_BUILD
policy_digest: sha256:EXAMPLE_POLICY
case: revoke-after-enqueue-before-execute
expected:
  effect: deny
  export_artifact_created: false
actual: NOT_EXECUTED
owner: application-security
evidence_location: link-to-approved-test-record
~~~

`actual: NOT_EXECUTED` nhấn mạnh rằng **chưa chạy test thì không được báo PASS**. Trong thực tế, chỉ cập nhật sau khi có kết quả, timestamp, trace, config và bằng chứng side effect.

## 23. Ghi quyết định kiến trúc, assumption và đánh đổi

Vẽ sơ đồ trả lời “đặt gì ở đâu”, nhưng **ADR** trả lời “vì sao chọn như vậy và điều kiện nào khiến lựa chọn phải thay đổi”.

### 23.1. ADR mẫu: online check cho export nhạy cảm

~~~markdown
# ADR-TEAMDOCS-01: Reauthorize at export execution

Status: PROPOSED
Scope: TeamDocs / export worker / tenant-scoped documents

Context:
  Export jobs chạy sau khi user gửi request; quyền có thể bị thu hồi.

Mandatory invariants:
  - Không xuất dữ liệu ngoài tenant/object scope.
  - Không allow từ entitlement đã bị thu hồi ngoài contract.
  - PDP lỗi không được tạo artifact nhạy cảm.

Alternatives:
  A. Tin role/JWT tại enqueue.
  B. Kiểm tra quyền hiện hành tại worker execution.
  C. Capability theo job, có scope, TTL và revocation riêng.

Decision:
  Ưu tiên B cho export nhạy cảm.

Rationale:
  Đơn giản hóa điều kiện kiểm toán quyền tại thời điểm tạo file.
  Không cần tin cờ authorized lâu dài trong queue.

Trade-offs:
  Latency tăng và job có thể tạm hoãn khi PDP không sẵn.
  Đổi lại quyền thu hồi được kiểm tra sát side effect.

Assumptions:
  Entitlement service đáp ứng freshness contract đã thỏa thuận;
  worker có workload identity riêng và PEP không thể bypass.

Release gates:
  Cross-tenant batch test; revoke-after-enqueue test;
  PDP partition test; storage IAM and side-effect test.

Rollback:
  Không quay lại đường export dùng role stale;
  tạm hoãn export hoặc fix-forward trong giới hạn an toàn.

Revisit triggers:
  Thêm offline export, queue mới, vùng mới, đổi identity provider.
~~~

Đây là **mẫu của bài thực hành**, chưa phải quyết định được phê duyệt. Để chuyển `Status` sang `ACCEPTED`, phải có bằng chứng test đáp ứng những invariant bắt buộc và thẩm quyền review thích hợp.

### 23.2. Assumption ledger

| ID | Mệnh đề | Bằng chứng cần có | Nếu sai | Trigger |
| --- | --- | --- | --- | --- |
| ASM-01 | Không có direct public ingress tới DB/queue | Inventory + negative network tests | Có thể bypass API | Network topology change |
| ASM-02 | Mọi download private cần object authorization | Route inventory, signed URL policy tests | Lộ file ngoài scope | Thêm storage/CDN route |
| ASM-03 | Scanner không publish khi lỗi | State transition tests | File chưa kiểm tra được tải | Đổi scanner/queue |
| ASM-04 | Worker kiểm quyền hiện hành lúc execute | Revocation tests và audit | Export theo role cũ | Đổi JWT TTL/PDP |
| ASM-05 | CI không có quyền runtime secrets | CI IAM/secret audit | Dependency build đọc secrets | Đổi runner/plugin |
| ASM-06 | Admin support có ticket scope và thời hạn | API tests, audit | Đọc dữ liệu nhiều tenant | Đổi support workflow |

Không xem assumption là fact chỉ vì một reviewer “tin là vậy”. Bằng chứng cần có **scope, phiên bản và thời điểm**. Khi assumption sai, cập nhật ADR, threat register và release gates, không chỉ sửa câu văn.

### 23.3. Đánh đổi có giới hạn

| Quyết định | Lợi ích | Chi phí/rủi ro còn lại | Guardrail |
| --- | --- | --- | --- |
| PEP tại API + DB RLS | Giảm cross-tenant bypass và blast radius | Schema/connection pool phức tạp | Test role, session, query và migration |
| Private bucket với short-lived URL | Giảm tải API đọc bytes | URL còn hiệu lực có thể được chia sẻ | TTL, scope, phát URL sau authz, revocation contract |
| Quarantine + async scan | Tách untrusted bytes khỏi người dùng khác | Delay publish, scanner false negative | State gate, sandbox, file access limits |
| Online authz lúc export | Tăng khả năng kiểm tra quyền hiện hành | PDP dependency/latency | HA, timeout, fail closed, queue backpressure |
| Separate workload identities | Giới hạn phạm vi khi một service bị chiếm | Tăng IAM/policy management | IaC, inventory, negative tests |
| Structured audit tối thiểu | Dễ điều tra và giảm PII trong log | Có thể thiếu dữ liệu debug một số lỗi | Approved scoped debug, retention và audit |

**Không dùng lợi ích về độ trễ để bù cho phép đọc cross-tenant**. Điều kiện bắt buộc được giữ trước, rồi mới tối ưu trong không gian các phương án hợp lệ.

## 24. Rubric đánh giá bản vẽ secure architecture

Rubric giúp người học **tự rà soát chất lượng bản thiết kế**, không chỉ đếm số hộp và mũi tên. Điểm số dưới đây là đề xuất sư phạm, không thay thế release gate thực tế: **một thiết kế vi phạm bất biến bắt buộc vẫn phải sửa dù có tổng điểm cao**.

### 24.1. Rubric 100 điểm

| Tiêu chí | Điểm tối đa | Bằng chứng cần thấy |
| --- | ---: | --- |
| Bối cảnh, yêu cầu, tài sản, non-goals | 10 | Actor/asset rõ; có F01–F09, dữ liệu nhạy cảm |
| Bất biến và ma trận quyền | 15 | Tenant/action/object policy; không implicit allow |
| Context/container/DFD và trust boundaries | 20 | TB-01…TB-08, dữ liệu/identity trên cạnh, không thiếu đường phụ |
| Sequence download/upload/export | 15 | Nhánh allow/deny, quarantine, reauthorize at execution |
| Least privilege, IAM, network, CI/CD | 10 | Workload identities riêng, deny ngoài scope, control plane |
| Data/privacy/key lifecycle | 10 | Kho, phân loại, bảo vệ, retention và URL capability |
| Threat model, assumption, ADR | 10 | Attack paths, evidence, trade-off, owner/triggers |
| Negative/fault tests, audit, rollout | 10 | Test side effect, stale policy, rollback an toàn |
| **Tổng** | **100** | **Không bỏ bất biến bắt buộc** |

### 24.2. Điều kiện loại (không được chấp nhận)

Một bản vẽ cần sửa bất kể điểm số nếu có bất kỳ điều nào sau:

- Cho phép user A đọc/sửa/xuất object tenant B mà không có ngoại lệ được kiểm soát.
- Tài liệu chưa scan có thể được publish/tải qua đường bình thường.
- Lỗi PDP, thiếu principal hoặc policy không xác minh được dẫn tới allow hành động nhạy cảm.
- Worker dùng credential admin để đọc/ghi tùy ý mọi tenant mà không có kiểm soát tương đương.
- Có đường storage/download direct ngoài scope mà sơ đồ không có policy/giới hạn.
- Không có cơ chế bảo vệ khi quyền bị thu hồi trước lúc job nhạy cảm thực thi, dù hợp đồng yêu cầu.
- Rollback về phiên bản chứa lỗ hổng đã biết làm tái mở đường truy cập trái phép.

### 24.3. Các mức độ minh họa

| Mức | Dấu hiệu |
| --- | --- |
| **Cần làm lại** | Chỉ có sơ đồ hạ tầng, không có boundary/object authorization |
| **Có nền tảng** | Có tài sản, actor, container nhưng chưa mô tả lỗi và test |
| **Đủ để review** | Có luồng chi tiết, bất biến, ma trận quyền, threat register, negative tests |
| **Sẵn sàng triển khai có kiểm soát** | Có policy/IAM cụ thể, bằng chứng test, owner, release gates và rollback an toàn |

Mức cuối không đồng nghĩa tự động được production approval. Hạ tầng thật có thể khác sơ đồ, nên vẫn phải xác minh IaC, configuration, artifact và access thực tế.

### 24.4. Kịch bản vấn đáp nhanh

Reviewer có thể hỏi liên tiếp:

1. “Đường nào cấp download URL và ai giới hạn object/method/TTL?”
2. “User vừa bị revoke quyền export; worker ở vùng offline sẽ làm gì?”
3. “Nếu scanner chết sau khi đọc file nhưng trước khi ghi trạng thái, file có tải được không?”
4. “Nếu API PEP sai và đọc nhầm tenant, database hoặc storage còn lớp nào chặn không?”
5. “Nếu một SDK trong CI bị chiếm, nó có thể đọc production secrets hay ký artifact không?”
6. “Nếu admin chạy lại một cron cũ, service account nào có quyền tiếp tục?”
7. “Một file đã xóa xuất hiện từ backup restore; ai kiểm tra retention và authorization?”
8. “Sơ đồ nào chứng minh error path không thực hiện side effect nhạy cảm?”

Một bản thiết kế tốt sẽ chỉ tới **node/cạnh, rule, log hoặc test cụ thể** thay vì trả lời bằng tên công nghệ.

## 25. Các bài tập mở rộng sau khi hoàn thành bản thiết kế cơ bản

### 25.1. Nâng cấp A — Thêm tính năng public share link

Product yêu cầu chia sẻ tài liệu cho đối tác ngoài tenant bằng URL. Hãy cập nhật context diagram, DFD, download sequence và threat model:

- Link là capability hay yêu cầu đăng nhập?
- Ai được tạo link, giới hạn người nhận, object, action, expiry và download count?
- Người tạo revoke link thì URL cũ còn hợp lệ bao lâu?
- Link có bị lộ qua referrer, email, logs hoặc CDN cache không?
- Có được phép chia sẻ tài liệu `restricted` không?
- Phải thêm negative tests cho link hết hạn, đối tượng khác, chủ thể khác và revocation.

**Điều kiện đạt:** không mở public bucket chỉ để triển khai “share link”; quyền được định nghĩa ở mức object và hoạt động đúng theo hợp đồng.

### 25.2. Nâng cấp B — Thêm vùng địa lý thứ hai

TeamDocs bắt đầu chạy ở hai vùng, có replication cho metadata và policy cache. Hãy vẽ lại:

~~~text
Policy Authority
   |--> Region A / PEP A / DB replica A
   |
   +--> Region B / PEP B / DB replica B

Potential fault: region B is partitioned during revocation.
~~~

Trả lời:

1. Những invariant nào yêu cầu trạng thái quyền đủ mới tại cả hai vùng?
2. Khi Region B không liên lạc được, có được tiếp tục `document.export` không?
3. Thời điểm xác nhận revoke là khi source commit hay khi mọi PEP liên quan đã chặn?
4. Node v1 có thể còn nhận traffic sau khi policy v2 sửa lỗi BOLA không?
5. Audit và test nào chứng minh tính nhất quán và phạm vi rủi ro?

**Điều kiện đạt:** mô tả trade-off bảo mật/availability trung thực; không hứa eventual consistency bảo đảm revoke tức thì.

### 25.3. Nâng cấp C — Thêm import từ URL do user cung cấp

Người dùng muốn nhập tài liệu từ URL ngoài. Bài tập bổ sung đường **server-side HTTP fetch**, kéo theo rủi ro SSRF:

- URL source có thể trỏ tới metadata service/private IP hoặc redirect đến đích nội bộ?
- Service import có network egress hạn chế và xác minh scheme/host/redirect/DNS như thế nào?
- File tải về có được đưa qua staging và scan như file upload không?
- Người dùng có thể khiến service gửi token/secrets ra đích khác không?
- Có quota, timeout, size limit và logging an toàn không?

**Điều kiện đạt:** service import có danh tính và quyền riêng, không được đọc metadata/internal admin endpoints, không bypass scan gate.

### 25.4. Nâng cấp D — Thêm tìm kiếm toàn văn

Thêm search index nội dung tài liệu. Hãy:

1. Mô tả tài liệu nào được index, cách bảo vệ index và khóa truy cập.
2. Xác định cách kiểm tra tenant/object permission tại search query và khi trả snippet.
3. Giải quyết tình huống tài liệu đã bị revoke/xóa nhưng index chưa cập nhật.
4. Test một tài liệu tenant B không xuất hiện trong kết quả/count/snippet của user A.
5. Ghi retention và reindex sau restore/migration.

**Điều kiện đạt:** chỉ mục không trở thành đường đọc yếu hơn API chính, và không trả snippet của tài liệu ngoài scope.

### 25.5. Nâng cấp E — Break-glass cho support

Đội support cần xem tài liệu của tenant khác trong incident theo quy trình phê duyệt. Bổ sung:

- Principal và assurance riêng cho support.
- Ticket ID, scope tenant/object/action, người phê duyệt, TTL và reason.
- Khả năng revoke khi ticket đóng, ghi audit và hậu kiểm.
- PEP ở API/data, không cho DB admin credential rộng làm đường mặc định.
- Test ticket hết hạn, sai tenant, không đủ phê duyệt và audit sink không sẵn.

**Điều kiện đạt:** không xuất hiện `if (isSupport) allowAll` trong policy.

### 25.6. Nâng cấp F — Thay thế một service legacy

Giả sử Document API cũ dùng shared service account và sẽ được thay bằng hai service mới. Hãy:

1. Lập ma trận grants trước/sau.
2. Vẽ đường route song song khi canary, đánh dấu service nào vẫn có quyền.
3. Kiểm tra direct DB/grants, queue, cron, signed URLs và secrets còn sống.
4. Thiết kế cutover/rollback không tự cấp lại quyền rộng.
5. Viết negative tests dùng identity cũ ở DB/bucket/API.
6. Ghi bằng chứng xác nhận decommission hoàn tất.

**Điều kiện đạt:** việc tắt một deployment không được coi là đã thu hồi mọi quyền của service cũ.

## 26. Checklist cuối cùng và tổng kết

### 26.1. Trước khi nộp bản vẽ

- [ ] Sơ đồ bối cảnh thể hiện user, admin, IdP, provider và nơi vận hành có quyền.
- [ ] Sơ đồ container phân biệt edge, ứng dụng, hàng đợi, data stores và control plane.
- [ ] DFD thể hiện dữ liệu nhạy cảm ở mọi đường đọc/ghi/export/scan/audit.
- [ ] Mỗi trust boundary có nguồn tin cậy, xác thực, authorization và hành vi lỗi.
- [ ] Có ma trận subject–action–resource và bất biến tenant isolation.
- [ ] Các service account được tách theo least privilege; không có role admin mặc định.
- [ ] Download sequence chỉ cấp capability cho đúng object sau khi authorize.
- [ ] Upload sequence có staging, scan, publish state gate và đường lỗi.
- [ ] Export sequence có job references, reauthorize ở execution và xử lý revoke.
- [ ] File chưa scan không thể tải; file private không có đường public ngoài policy.
- [ ] API/DB/storage bảo vệ object-level authorization theo nhiều lớp.
- [ ] Cache/quyền stale có contract phù hợp với hành động nhạy cảm.
- [ ] Policy/artifact có provenance, version và rollback an toàn.
- [ ] Secrets/KMS, log/audit, backup/retention và dữ liệu đối tác được kiểm soát.
- [ ] Có threat register, ADR, assumptions và người chịu trách nhiệm.
- [ ] Có negative tests, fault-injection tests và kiểm tra side effects tại tài nguyên.
- [ ] Có release gate cho bất biến bắt buộc và runbook containment.
- [ ] Bản vẽ có legend/version/owner để reviewer biết phạm vi hiệu lực.

### 26.2. Kết luận

**Vẽ secure architecture** là cách biến các nguyên tắc bảo mật thành **cấu trúc và luồng có thể kiểm tra**. Một bản vẽ tốt không chỉ mô tả các công nghệ đang có, mà còn phơi bày **ranh giới tin cậy**, sự chuyển giao đặc quyền, quyền theo object, các đường vòng tới dữ liệu và hành vi khi một thành phần lỗi.

Với TeamDocs, nền tảng của thiết kế là **principal đáng tin, PEP gần tác động, query và storage có scope, workload identities tối thiểu, quarantine trước publish, kiểm quyền lại lúc export, policy được quản trị, audit có bằng chứng và rollout không mở lại đường yếu**. Các biện pháp này cùng nhau thực hiện mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ và giảm bề mặt tấn công.

Kết quả cuối cùng của bài thực hành không phải một sơ đồ “trông an toàn” mà là **một bộ quyết định bảo mật có thể giải thích, thử nghiệm, bàn giao và xem lại khi hệ thống thay đổi**. Khi reviewer hỏi “Nếu token, object ID, message, file hoặc service bị lợi dụng, hệ thống chặn ở đâu?”, hãy chỉ được vào **điểm thực thi, bất biến và test chứng minh**, thay vì chỉ vào một biểu tượng ổ khóa.
