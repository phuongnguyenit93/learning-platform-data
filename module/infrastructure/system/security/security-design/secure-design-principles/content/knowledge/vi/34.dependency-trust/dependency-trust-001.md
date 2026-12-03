# Trusted component trong thiết kế

> **Chương:** Dependency trust  
> **Chủ đề:** Trusted component trong thiết kế  
> **Phạm vi:** Security Design — Secure Design Principles. Thiết kế hệ thống có đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **trusted component**, **trust boundary**, **trust anchor**, **trusted computing base (TCB)** và phân biệt giữa được cấp quyền tin cậy với thực sự đáng tin cậy.
2. Xác định những thành phần mà tính đúng đắn của chúng là điều kiện để một thuộc tính bảo mật được duy trì.
3. Phân tích quan hệ tin cậy giữa frontend, gateway, identity provider, policy engine, dịch vụ nghiệp vụ, kho dữ liệu, KMS, pipeline phát hành và dịch vụ bên thứ ba.
4. Hạn chế đặc quyền, quyền truy cập dữ liệu và khả năng thay đổi chính sách của thành phần được tin cậy để giảm phạm vi tác động khi xảy ra sự cố.
5. Thiết kế cách xác minh danh tính và tính toàn vẹn của workload, artifact và thông điệp qua ranh giới tin cậy.
6. Áp dụng complete mediation, secure defaults, defense in depth và fail secure trong luồng đồng bộ, bất đồng bộ và khi dependency không khả dụng.
7. Xây dựng yêu cầu kiểm thử, giám sát, quy trình cập nhật, thu hồi tin cậy và checklist review kiến trúc.
8. Thực hành đưa ra quyết định về trusted component trên một nền tảng SaaS có nhiều tenant.

## 1. Trusted component là gì?

**Trusted component** là một thành phần được kiến trúc **đặt niềm tin để thực hiện một vai trò có ảnh hưởng đến bảo mật**. Nếu thành phần đó sai, bị chiếm quyền hoặc hành xử ngoài giả định, một hoặc nhiều mục tiêu bảo mật có thể không còn được bảo đảm.

Ví dụ: một API giao trách nhiệm xác định người dùng cho identity provider (IdP). Khi API chấp nhận một token hợp lệ từ IdP, nó tin vào một tập thuộc tính đã được IdP xác nhận. Nếu IdP bị chiếm quyền và phát token trái phép, API có thể cấp quyền cho sai chủ thể. IdP vì vậy là một thành phần quan trọng trong chuỗi tin cậy đối với tính xác thực danh tính.

Tương tự:

- **Policy engine** được tin để trả quyết định quyền theo chính sách đang có hiệu lực.
- **KMS/HSM** được tin trong phạm vi bảo vệ, quản lý hoặc thực hiện thao tác với khóa mật mã.
- **Database** được tin để bảo toàn một số tính chất về transaction và dữ liệu đã commit.
- **Artifact registry và pipeline CI/CD** có thể được tin để phát hành đúng image hoặc package đã được phê duyệt.
- **Service mesh / API gateway** có thể được tin cho một tập chức năng như xác thực service-to-service, rate limit hoặc ingress controls.

Chú ý sự khác biệt quan trọng:

> **Được tin cậy trong thiết kế không có nghĩa là đã được chứng minh an toàn tuyệt đối.** Nó có nghĩa kiến trúc hiện đang phụ thuộc vào hành vi của thành phần đó cho một kết quả bảo mật cụ thể.

Bởi vậy, câu hỏi thiết kế phải chuyển từ “Có tin thư viện hoặc dịch vụ này không?” sang:

**“Chúng ta đang tin thành phần này để bảo đảm thuộc tính nào, dựa trên bằng chứng nào, với quyền hạn bao nhiêu, tại ranh giới nào và sẽ ra sao nếu giả định đó sai?”**

### 1.1. Trusted khác với trustworthy

| Thuật ngữ | Ý nghĩa trong review kiến trúc |
|---|---|
| **Trusted** | Kiến trúc giao một trách nhiệm hoặc quyền lực bảo mật cho thành phần. |
| **Trustworthy** | Có bằng chứng và đặc tính hỗ trợ việc tin cậy ở mức cần thiết: thiết kế, kiểm thử, bảo vệ, vận hành, đánh giá. |
| **Verified** | Một thuộc tính hoặc điều kiện đã được kiểm tra trong phạm vi, thời điểm và phương pháp xác định. |
| **Authorized** | Thành phần được chính sách cho phép thực hiện hành động cụ thể trên tài nguyên cụ thể. |
| **Healthy/available** | Thành phần còn hoạt động hoặc trả kết quả; điều này không tự chứng minh danh tính, tính toàn vẹn hay quyền hạn. |

Một service trả HTTP 200 đều đặn có thể **available** nhưng không hề **authorized** để đọc dữ liệu tenant khác. Một artifact được ký hợp lệ có thể được xác nhận đến từ pipeline đã biết, nhưng chữ ký không chứng minh mã nguồn không có lỗ hổng. Một nhà cung cấp nổi tiếng có thể có năng lực vận hành tốt, song vẫn cần giới hạn những gì họ được phép làm trong hệ thống của mình.

## 2. Trusted component là một phần của mô hình tin cậy

Để thiết kế an toàn, cần xem xét ba tầng:

1. **Giả định:** hệ thống giả định điều gì phải đúng?
2. **Trao quyền:** thành phần nào có khả năng khiến điều đó đúng hoặc sai?
3. **Bằng chứng:** làm sao xác minh giả định khi thiết kế, lúc chạy và sau sự cố?

Ví dụ giả định “không người dùng T1 nào đọc được tài liệu T2” phụ thuộc vào:

- Identity service xác minh principal và tenant membership.
- API truy xuất đúng resource trong phạm vi tenant.
- Authorization service kiểm tra action trên tài nguyên thực.
- Database hoặc tầng dữ liệu thực thi ràng buộc truy vấn và quyền khi áp dụng.
- Các đường admin, batch và worker không bỏ qua kiểm tra.
- Cấu hình triển khai không làm lộ một đường truy cập trực tiếp trái chính sách.

Nếu mỗi service tự nhận “tôi tin request đã được kiểm tra ở nơi khác” mà không có thỏa thuận và ranh giới rõ, chuỗi tin cậy dễ đứt.

### 2.1. Tin cậy luôn có phạm vi

Không nên đánh dấu một dependency là “trusted = true” cho mọi việc. Có thể tin một service để:

- Xác nhận tính hợp lệ của token.
- Cung cấp timestamp vận hành.
- Trả thông tin quyền trong một tenant.
- Lưu giao dịch với bảo đảm transaction cụ thể.
- Phát hành artifact từ một quy trình kiểm soát.

Nhưng từ đó **không suy ra** service có quyền đọc mọi tài liệu, ký mọi artifact, đổi chính sách hoặc tự tạo danh tính quản trị.

Một trust relationship nên được viết theo mẫu:

~~~text
Consumer: report-api
Provider: identity-service
Trusted assertion: authenticated subject_id and authentication context
Proof: verified signed token with issuer/audience/expiry checks
Scope: production tenant access only
Not delegated: permission to export any report
Failure: reject unauthenticated request
Review owner: Identity + Security
~~~

Ở đây identity-service hỗ trợ **authentication**, còn report-api hoặc policy enforcement vẫn phải thực hiện **authorization theo tài nguyên**.

## 3. Trusted computing base (TCB)

**Trusted Computing Base (TCB)** là tập hợp những thành phần phần cứng, firmware, phần mềm và cơ chế bảo vệ có hành vi đúng đắn cần thiết để thực thi một chính sách bảo mật hoặc giữ một thuộc tính bảo mật đã xác định.

Không có một danh sách TCB tuyệt đối cho mọi hệ thống. Tập thành phần phụ thuộc **thuộc tính muốn bảo vệ** và **ranh giới của mô hình phân tích**.

Ví dụ:

| Thuộc tính bảo mật | Các thành phần có thể thuộc TCB liên quan |
|---|---|
| Chỉ người đã xác thực được sử dụng API | IdP, bộ xác minh token, quản lý khóa ký, cấu hình trust anchors. |
| Chỉ thành viên tenant được xem báo cáo | Lớp kiểm tra quyền, tầng truy vấn dữ liệu, policy state, nguồn membership. |
| Khóa mã hóa dữ liệu không bị lộ | KMS/HSM, cơ chế phân quyền gọi khóa, hệ điều hành/runtime trong phạm vi đe dọa. |
| Image triển khai đến từ quy trình phát hành hợp lệ | Source control permissions, build pipeline, signing identity, registry, verifier/deployment policy. |
| Bằng chứng audit không thể bị sửa bởi account ứng dụng | Audit writer, storage controls, IAM, retention policy, hệ thống quản trị khóa và quy trình độc lập. |

Một dependency nằm trong TCB cho một thuộc tính không có nghĩa mọi tính năng của dependency đó đều đáng tin. Việc thiết kế **TCB nhỏ, quyền hẹp, dễ kiểm tra** giúp giảm số chỗ mà một lỗi có thể phá vỡ chính sách.

### 3.1. Tính chất của reference monitor

Một điểm kiểm soát truy cập có thể được xem dưới mô hình **reference monitor** với ba mục tiêu kinh điển:

1. **Complete mediation:** mọi truy cập thuộc phạm vi bảo vệ đều được kiểm tra; không có đường bỏ qua.
2. **Tamper resistance:** chủ thể bị kiểm soát không thể tự ý sửa hoặc vô hiệu hóa cơ chế.
3. **Verifiability / small enough to analyze:** cơ chế đủ rõ và có thể xem xét, kiểm thử, đánh giá tính đúng đắn.

Ví dụ, một API chỉ ẩn nút “Delete” trên frontend không có complete mediation. Nếu người dùng gọi thẳng endpoint delete mà backend không kiểm tra quyền, cơ chế bảo vệ đã bị bỏ qua.

### 3.2. “TCB càng nhỏ càng tốt” cần hiểu thực tế

Thu nhỏ TCB **không nhất thiết giảm số lượng package trên đĩa**. Mục tiêu là giảm số thành phần mà việc bị kiểm soát của chúng có thể trực tiếp phá vỡ thuộc tính bảo mật.

Ví dụ, một thư viện hiển thị biểu đồ nên không có khóa ký JWT, không được quyền sửa policy và không có quyền truy xuất cơ sở dữ liệu. Khi đó lỗ hổng trong biểu đồ vẫn cần xử lý, nhưng quyền được cấp hẹp giúp giảm tác động.

## 4. Trust boundary và luồng dữ liệu

**Trust boundary** là ranh giới giữa các miền có giả định, quyền hoặc mức kiểm soát khác nhau. Dữ liệu khi đi qua ranh giới phải được kiểm tra phù hợp với mục đích.

~~~mermaid
flowchart LR
    C["Browser không đáng tin"] --> G["Edge / Gateway"]
    G --> A["Business API"]
    A --> P["Policy service"]
    A --> D[("Business database")]
    A --> Q["Queue"]
    Q --> W["Worker"]
    W --> S[("Object storage")]
    I["Identity provider"] --> A
    K["KMS / Key service"] --> A
    CI["CI/CD + Artifact registry"] --> DEP["Deployment control"]
    DEP --> A
    DEP --> W
~~~

Các đường trên không có nghĩa tất cả thành phần tự động thuộc cùng miền tin cậy. Cần xem từng mũi tên: bên nào kiểm soát dữ liệu gửi, cơ chế nào xác minh nguồn, quyết định nào được ủy quyền và mục tiêu bảo mật nào được phụ thuộc.

### 4.1. Những kiểm tra tại ranh giới

| Ranh giới | Đầu vào không được tin mặc định | Kiểm soát nên cân nhắc |
|---|---|---|
| Browser → API | user_id, role, tenant, header tự khai, payload. | Authentication, schema validation, authorization theo resource. |
| API → IdP | Claims/token trả về hoặc token từ client. | Signature, issuer, audience, expiry, key rotation, policy về algorithm và loại token. |
| API → policy service | Principal, action, resource, policy decision. | Service authentication, policy binding, versioning, request integrity. |
| API → queue → worker | Job payload, người khởi tạo, quyền được cấp từ thời điểm trước. | Identity workload, capability scope, chống replay, reauthorization khi cần. |
| Service → database | SQL/query, tenant selector, transaction context. | Parameterized query, quyền DB tối thiểu, tenant isolation và constraints. |
| Build → registry → deploy | Image, digest, metadata provenance và quyền deploy. | Signature/provenance verification, allowlisted source, policy enforcement. |
| Service → KMS | Yêu cầu mã hóa/giải mã và key identifier. | Authn/Authz theo key, purpose, network boundary, audit và quota. |
| Service → bên thứ ba | Request hoặc webhook từ nhà cung cấp. | Xác minh endpoint, xác thực thông điệp, phạm vi dữ liệu, timeout, replay controls. |

**Tự xưng là nội bộ không phải bằng chứng đáng tin.** Một service nằm trong VPC hoặc cluster riêng vẫn có thể bị khai thác hoặc cấu hình sai.

## 5. Khi nào một component được phép là trusted?

Quyết định tin cậy cần dựa trên **năng lực, bằng chứng, mức quyền và hậu quả nếu sai**, chứ không dựa vào nhãn “official”, tên nhà cung cấp hoặc mã nguồn mở/đóng.

### 5.1. Các câu hỏi bắt buộc

- Thành phần giải quyết chức năng bảo mật nào?
- Có phương án giảm số thuộc tính phải tin vào nó không?
- Ai sở hữu mã nguồn, artifact, cấu hình và quyền vận hành?
- Danh tính của component được xác minh thế nào khi build, deploy và runtime?
- Component được quyền đọc/ghi những tài nguyên nào? Có quyền quản trị lan rộng không?
- Có cơ chế kiểm chứng hành vi, kiểm toán, cập nhật và thu hồi quyền không?
- Khi lỗi hoặc bị chiếm quyền, hệ thống vẫn bảo vệ được điều gì?
- Những dependency transitively được component đó tin cậy là gì?
- Có dấu hiệu nào giúp phát hiện giả định tin cậy đã bị phá vỡ?

### 5.2. Ma trận đánh giá

| Tiêu chí | Bằng chứng cần yêu cầu | Dấu hiệu cần review thêm |
|---|---|---|
| Identity | Workload identity/certificate được xác minh; nguồn cấp định danh được quản lý. | Tin tên hostname, IP hoặc header thuần túy. |
| Software integrity | Artifact digest/provenance và kiểm tra khi triển khai. | Tự động chạy artifact không rõ nguồn hoặc tag mutable không kiểm soát. |
| Authorization | Quyền theo action/resource/tenant; thời hạn và phạm vi rõ. | Service account có quyền admin toàn hệ thống. |
| Isolation | Process, container, network, tenant và dữ liệu được phân tách. | Một lỗi dịch vụ có thể đọc toàn bộ dữ liệu khách hàng. |
| Change management | Review, phê duyệt, rollout, rollback và audit. | Thay policy/khóa/production bằng thao tác không truy cứu được. |
| Dependency governance | Inventory, nguồn, version, quy trình cập nhật và phản ứng lỗ hổng. | Dependency không ai sở hữu hoặc tự cập nhật không kiểm soát. |
| Failure behavior | Timeout, fallback, retry, circuit breaker và trạng thái fail secure. | Khi dependency lỗi, bỏ qua authentication/authorization. |
| Observability | Security events, integrity signals, source health, điều tra. | Không phát hiện được component bị thay hoặc mất kết nối. |

Không nên biến ma trận thành một điểm số “trusted 95/100” rồi miễn xem xét. Những yếu tố trọng yếu như khả năng giả mạo identity hoặc quyền ký token có thể là điều kiện chặn tuyệt đối.

## 6. Least privilege cho trusted component

Tin một thành phần càng nhiều quyền, hậu quả khi nó bị xâm nhập càng lớn. **Least privilege** vì thế quan trọng ngay cả với các component rất đáng tin.

Ví dụ service gửi email thông báo kết quả học tập chỉ cần quyền gửi thông báo tới địa chỉ được xác minh theo mẫu; nó thường không cần:

- Quyền đọc toàn bộ tài liệu học tập.
- Quyền sửa vai trò của người dùng.
- Quyền truy cập khóa ký authentication token.
- Quyền xem lịch sử audit toàn hệ thống.
- Quyền thay cấu hình firewall hoặc deployment.

### 6.1. Các chiều giới hạn quyền

| Chiều quyền | Giới hạn phù hợp |
|---|---|
| Subject | Chỉ workload identity cụ thể được phép thực thi hành động. |
| Action | Read, append, update, delete, decrypt, sign được tách theo nhu cầu. |
| Resource | Key, bucket, database, tenant, API hoặc file cụ thể. |
| Time | Credential ngắn hạn, quyền tạm, tự hết hạn. |
| Environment | Test không truy cập được production secret/production storage. |
| Network | Chỉ các outbound destination cần thiết. |
| Data | Chỉ fields/rows/tài nguyên phục vụ mục đích. |
| Delegation | Chỉ được nhân danh người dùng trong action/scope được cấp. |

### 6.2. Blast radius

**Blast radius** là phạm vi hậu quả khi một thành phần hỏng hoặc bị chiếm quyền. Nếu một collector logs có quyền đọc database và dùng khóa quản trị cloud, việc mất quyền collector có thể ảnh hưởng tới dữ liệu và hạ tầng ngoài vai trò quan sát.

Giảm blast radius bằng:

1. Phân tách workload identities và môi trường.
2. Tách quyền truy cập key, database, audit storage và CI/CD.
3. Quản lý secrets theo nhu cầu và vòng đời.
4. Giới hạn network egress/ingress và quyền gọi API.
5. Không dùng shared admin token cho nhiều service.
6. Có cơ chế revoke/rotate credential nhanh với phương án khôi phục.
7. Kiểm thử quyền bằng hành động bị từ chối, không chỉ bằng cấu hình trên giấy.

## 7. Identity provider là trusted component, nhưng không phải policy engine

Một IdP được tin để xác thực principal hoặc đưa ra claims theo cấu hình; nó không tự động có quyền cấp truy cập vào mọi resource nghiệp vụ.

### 7.1. Chuỗi kiểm tra token

API nhận bearer token và phải kiểm tra các điều kiện thích hợp:

- Signature bằng thuật toán được chấp nhận và khóa phù hợp.
- Issuer đúng nhà phát hành mà API tin.
- Audience đúng tài nguyên hoặc ứng dụng nhận token.
- Expiry, not-before và các ràng buộc thời gian phù hợp.
- Token type/scopes và claims cần thiết cho mục đích.
- Quy trình key rotation, revocation/session invalidation theo threat model.
- Tenant, membership và quyền trên resource **ở nguồn đáng tin tại thời điểm phù hợp**.

**Giải mã JWT không có nghĩa đã xác thực JWT.** Cũng không được tin thông tin role do body hoặc header của client tự gửi.

### 7.2. Ví dụ sai và đúng

Không an toàn:

~~~python
def export_report(request):
    actor = request.json["user_id"]
    tenant = request.headers["X-Tenant-Id"]
    if request.json["is_admin"]:
        return storage.export(tenant, request.json["report_id"])
~~~

Ở đây mọi dữ kiện dùng cấp quyền đều nằm trong request do client kiểm soát.

Tư duy đúng hơn:

~~~python
# Pseudocode minh họa: các hàm auth, policy, DB phải được triển khai riêng.
def export_report(request):
    principal = verify_authentication(request)
    report = load_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="report.export",
        resource=report,
    )
    if not decision.allowed:
        record_security_decision(principal, report, decision)
        raise Forbidden()

    return create_export_job(
        initiated_by=principal.id,
        tenant_id=principal.tenant_id,
        report_id=report.id,
    )
~~~

**Danh tính đáng tin cậy không thay thế kiểm tra quyền tài nguyên**. Ngay cả token được ký hợp lệ cũng không cho phép bỏ qua tenant isolation hoặc trạng thái policy mới.

## 8. Trust vào gateway và giới hạn của nó

API gateway hoặc service mesh có thể xử lý TLS, mTLS, xác thực ban đầu, routing và rate limit. Nhưng cần xác định thành phần phía sau đang tin **dữ kiện nào** và cách ngăn client giả mạo.

Một lỗi phổ biến:

~~~text
Client:
  GET /admin/action
  X-Authenticated-User: admin

Backend:
  trust X-Authenticated-User header -> allow
~~~

Nếu client có thể truy cập backend trực tiếp hoặc gateway không xóa/ghi đè header, người dùng tự khai được danh tính admin.

### 8.1. Các biện pháp

- Gateway xóa hoặc ghi đè header identity do client gửi.
- Backend chỉ nhận kết nối từ đường được bảo vệ, kèm workload authentication phù hợp.
- Có cơ chế xác minh ngữ cảnh user được truyền từ gateway, ví dụ token nội bộ giới hạn audience/scope khi cần.
- Backend kiểm tra authorization trên resource thực; gateway không biết toàn bộ trạng thái nghiệp vụ.
- Kiểm thử bypass qua direct service URL, internal load balancer, job runner và admin endpoint.
- Khi gateway hoặc identity bridge lỗi, backend không tự suy ra principal hợp lệ.

**mTLS chứng minh danh tính workload trong phạm vi PKI đã cấu hình**, không tự chứng minh workload được phép làm mọi việc. Authorization vẫn phải dựa trên identity, action và resource.

## 9. Policy engine và complete mediation

Một policy engine có thể là trusted component vì nhiều service phụ thuộc vào quyết định allow/deny. Tuy nhiên, policy engine chỉ an toàn nếu:

1. Có nguồn principal/resource/action đáng tin.
2. Policy và dữ liệu đầu vào đúng phiên bản, đúng ngữ cảnh.
3. Mọi đường thực thi liên quan đều kiểm tra quyền.
4. Quyết định không bị client hoặc service trung gian sửa.
5. Kết quả deny, error và unknown được xử lý an toàn.

### 9.1. Decision không phải execution

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Business API
    participant P as Policy engine
    participant D as Database
    participant X as Audit outbox
    U->>A: Request change role
    A->>P: Check actor + resource + action
    P-->>A: allow / deny / error
    alt allow
        A->>D: Commit role change
        A->>X: Record durable audit with transaction
        A-->>U: Applied after commit
    else deny or invalid decision
        A-->>U: Denied / not applied
    end
~~~

Sơ đồ nhấn mạnh ý tưởng, còn transaction outbox phải nằm cùng ranh giới commit phù hợp khi cần bảo đảm atomicity. Không báo success chỉ vì policy engine trả allow; còn phải xác minh thực thi.

### 9.2. Khi policy engine không khả dụng

| Thao tác | Hành vi an toàn cần xác định |
|---|---|
| Truy cập dữ liệu nhạy cảm chưa được xác minh | Deny hoặc hoãn, không mặc định allow. |
| Thay đổi vai trò, khóa, chính sách | Không commit nếu không xác định được quyền cần thiết. |
| Đọc tài nguyên công khai theo định nghĩa riêng | Có thể tiếp tục theo chính sách công khai đã xác định, không dựa vào việc policy engine lỗi. |
| Tác vụ cần availability đặc biệt | Chỉ dùng cache/capability còn hiệu lực theo thiết kế có kiểm soát, giới hạn scope, thời gian và điều kiện thu hồi. |

**Fail secure không đồng nghĩa tắt toàn bộ hệ thống mỗi khi một metric lỗi.** Điều cần tránh là chuyển từ trạng thái “chưa thể xác minh” sang “đã được cho phép” ngoài chính sách.

### 9.3. Cache authorization cũng là một dependency đáng tin

Cache policy có thể cũ sau khi thu hồi quyền. Cần xác định TTL, consistency và trường hợp phải kiểm tra lại. Một thao tác quản trị hoặc xuất dữ liệu nhạy cảm có thể yêu cầu quyết định mới hơn thao tác đọc ít rủi ro. Đánh giá nguy cơ stale allow và cách vô hiệu cache.

## 10. Dependency trust trong service-to-service

Một service gọi service khác không mặc nhiên tạo ra chuỗi quyền hợp lệ. Cần phân biệt:

- **Caller identity:** service nào tạo request.
- **End-user identity:** người dùng nào khởi tạo nghiệp vụ.
- **Executor identity:** service nào thực hiện tác động.
- **Delegation:** service có được phép hành động thay mặt người dùng trong scope nào.
- **Resource authorization:** quyền trên tài nguyên thực.

Ví dụ API tạo job xuất dữ liệu, worker thực thi sau 20 phút. Worker biết request được gửi bởi API chưa đủ để chứng minh người dùng vẫn được phép xuất khi job chạy.

### 10.1. Ba mô hình cần cân nhắc

| Mô hình | Cách sử dụng | Nguy cơ cần kiểm soát |
|---|---|---|
| Worker kiểm tra lại policy | Khi chạy, worker lấy job data đáng tin rồi reauthorize. | Policy có thể đổi; cần xử lý job đã tạo trước khi quyền bị thu hồi. |
| Capability giới hạn | Job có capability ký/ràng buộc action, scope, hạn dùng. | Phải chống replay và cấp quyền vượt scope; bảo vệ signing authority. |
| Ủy quyền đã được ghi nhận | Job mang approval/reference, worker kiểm tra còn hiệu lực. | Phải xác minh nguồn phê duyệt, version và quyền revoke. |

Không có mô hình duy nhất cho mọi nghiệp vụ. Với export nhạy cảm, thường cần ghi rõ **quyền được đánh giá tại thời điểm tạo yêu cầu hay tại thời điểm thực thi**.

### 10.2. Không tin toàn bộ message queue

Queue có thể đảm bảo vận chuyển và định tuyến theo cấu hình, nhưng payload vẫn là dữ liệu có thể bị giả mạo từ một producer bị chiếm quyền. Worker nên xác thực nguồn, action, tenant, idempotency key, trạng thái job và phạm vi thực thi. Hệ thống cần kiểm soát quyền publish/consume theo topic và tránh để một service không liên quan enqueue job quản trị.

## 11. Thư viện và package của bên thứ ba

Dependency trust không chỉ là network service. Một thư viện chạy trong tiến trình ứng dụng có thể được hưởng **mọi quyền của process** nếu không được cô lập: đọc biến môi trường, truy cập file, memory, network và secrets trong phạm vi runtime.

### 11.1. Vì sao dependency phổ biến vẫn cần review?

- Package hoặc maintainer có thể bị chiếm quyền.
- Một phiên bản có thể có lỗ hổng chưa được phát hiện.
- Dependency gián tiếp có thể thay đổi ngoài dự kiến.
- Script cài đặt/build có thể thực thi code trong môi trường CI.
- Tên package gần giống có thể dẫn tới dependency confusion hoặc typosquatting.
- Một dependency hợp lệ có thể yêu cầu quyền quá rộng so với mục đích.

**Nguồn công khai, số lượt tải cao hoặc giấy phép phù hợp không chứng minh package an toàn.** Chúng chỉ là một phần thông tin lựa chọn.

### 11.2. Biện pháp thiết kế và vận hành

| Giai đoạn | Kiểm soát |
|---|---|
| Lựa chọn | Xác định tính cần thiết, tác động khi hỏng, chính sách bảo trì và nguồn. |
| Khai báo | Khóa version qua manifest/lockfile theo công nghệ; tránh phụ thuộc vào tag mơ hồ. |
| Tải về | Registry được chấp nhận, xác minh integrity theo cơ chế ecosystem. |
| Build | Giới hạn quyền network/secret của install scripts và build jobs. |
| Phân tích | Inventory/SBOM, đánh giá lỗ hổng và rủi ro trong ngữ cảnh sử dụng. |
| Phát hành | Artifact provenance/signing phù hợp và kiểm tra tại deployment. |
| Vận hành | Theo dõi thay đổi, cập nhật an toàn, rollback và khôi phục. |
| Gỡ bỏ | Loại dependency không sử dụng hoặc không còn được duy trì. |

SBOM là **danh mục thành phần**, hữu ích cho phát hiện phạm vi ảnh hưởng khi có cảnh báo lỗ hổng; tự nó không chứng minh mọi thành phần an toàn. Lockfile giúp tính lặp lại của dependency resolution, nhưng không tự đảm bảo code đã được kiểm chứng bảo mật.

### 11.3. Giảm quyền của build và runtime

Một package dùng để dựng giao diện không nên có quyền production database. CI job không cần đọc khóa ký token của production. Khi có thể, build trong môi trường cách ly và dùng credential ngắn hạn. Với plugin có thể chạy code tùy ý, cân nhắc sandbox, permission manifest và giới hạn network/filesystem.

## 12. Chuỗi cung ứng phần mềm là một trust chain

Trust vào artifact không bắt đầu tại lúc chạy container. Nó liên quan nhiều mắt xích:

~~~mermaid
flowchart LR
    DEV["Developer identity"] --> SRC["Source repository"]
    SRC --> BUILD["Build runner"]
    DEP["Dependencies"] --> BUILD
    BUILD --> ART["Artifact + provenance"]
    ART --> REG["Registry"]
    REG --> V["Deployment verifier"]
    V --> RUN["Runtime workload"]
    POL["Release policy"] --> V
~~~

Đối với từng mắt xích, cần biết ai có quyền sửa, danh tính được xác minh thế nào và bên tiêu thụ kiểm tra điều gì.

### 12.1. Giới hạn của chữ ký

Chữ ký số của artifact có thể chứng minh artifact được ký bằng khóa tương ứng và không bị thay đổi sau khi ký, nếu quá trình xác minh và khóa đáng tin. Nó **không tự chứng minh**:

- Source code không có lỗ hổng.
- Người ký đã review logic nghiệp vụ.
- Build environment không bị xâm nhập.
- Package dependency không có mã độc.
- Artifact được phép chạy trong mọi tenant hoặc môi trường.

Vì thế cần thêm chính sách: **ai được ký, được build từ repository/branch nào, pipeline nào được chấp nhận, version/digest nào được phép triển khai**.

### 12.2. Tính bất biến khi triển khai

Dùng image digest hoặc cơ chế định danh artifact bất biến giúp xác định đúng bytes. Tag như latest có thể thay đổi nội dung theo thời gian. Cần xác minh provenance/digest tại ranh giới triển khai, quản lý ngoại lệ và có quy trình rollback tới artifact được phê duyệt.

Một artifact được ký nhưng sai source/branch hoặc sai môi trường vẫn có thể không đáp ứng chính sách phát hành.

## 13. Trust anchor, PKI và quản lý khóa

**Trust anchor** là điểm khởi đầu mà hệ thống chủ động chấp nhận để xác minh một chuỗi tin cậy. Ví dụ, root certificate trong trust store hoặc khóa công khai của nhà phát hành token được cấu hình đáng tin.

Trust anchor là giả định bảo mật trọng yếu: nếu một root CA hoặc signing key bị lộ, nhiều xác nhận phía sau có thể bị ảnh hưởng.

### 13.1. Các câu hỏi cần trả lời

- Trust store chứa những root/key nào và ai thay đổi được?
- Có giới hạn issuer/audience/hostname/usage không?
- Có kiểm tra chain, expiry, key usage và các ràng buộc theo giao thức không?
- Có chính sách rotation/revocation, xử lý cert hết hạn không?
- Có cơ chế loại một anchor bị lộ khỏi hệ thống không?
- Private key được lưu ở đâu, ai dùng được và có audit không?
- Workload được cấp credential bằng quy trình nào; credential tồn tại bao lâu?

### 13.2. KMS/HSM được tin trong phạm vi nào?

KMS hoặc HSM có thể cung cấp lưu giữ và thao tác khóa được kiểm soát. Nhưng để an toàn cần phối hợp:

1. IAM kiểm soát ai có quyền gọi thao tác với key.
2. Policy hạn chế context, purpose và môi trường.
3. Ứng dụng không vô tình ghi plaintext/secret vào log.
4. Network, runtime và caller identity được bảo vệ.
5. Có rotation, disable, recover, audit và giám sát.
6. Xem xét rủi ro khi dịch vụ khóa không khả dụng.

KMS có thể bảo vệ key material rất tốt, nhưng nếu một service account được cấp quyền decrypt quá rộng, việc chiếm quyền service đó vẫn có thể dẫn tới lộ dữ liệu.

## 14. Phần cứng, boot chain và attestation

Trong hệ thống có yêu cầu đảm bảo cao, phần cứng, firmware và quá trình khởi động cũng có thể thuộc một phần chuỗi tin cậy. Các khái niệm:

- **Root of trust:** tập cơ chế nền tảng được hệ thống tin để bắt đầu đo/kiểm chứng một chuỗi.
- **Secure/verified boot:** cơ chế xác minh các thành phần khởi động theo chính sách, hạn chế chạy image không hợp lệ.
- **Measured boot:** ghi nhận phép đo của các thành phần trong chuỗi khởi động để phục vụ đánh giá.
- **Remote attestation:** cung cấp bằng chứng từ môi trường chạy cho một verifier theo mô hình cụ thể.

Những biện pháp này có thể giúp đánh giá môi trường chạy nhưng **không tự chứng minh mọi logic ứng dụng an toàn**. Attestation có phạm vi, assumptions, threat model và giới hạn: verifier, root keys, chính sách chấp nhận kết quả, khả năng side-channel và lifecycle đều cần xem xét.

Không cần áp dụng TEE hoặc attestation cho mọi web service. Chỉ tăng mức phức tạp này khi mục tiêu rủi ro và tài sản yêu cầu.

## 15. Dịch vụ bên ngoài và SaaS là dependency trust

Hệ thống có thể phụ thuộc dịch vụ gửi email, quản lý thanh toán, tìm kiếm, phân tích, bản đồ, dịch vụ xác thực hoặc lưu trữ bên thứ ba. Chúng thường nằm ngoài phạm vi quản trị trực tiếp.

### 15.1. Không mở quyền theo danh tiếng nhà cung cấp

Trước khi tích hợp, cần xác định:

- Dữ liệu gì sẽ ra khỏi hệ thống và vì mục đích nào?
- Nhà cung cấp có quyền lưu, xử lý, sao chép hoặc chuyển tiếp dữ liệu ra sao?
- Credential nào được dùng; có thể giới hạn và thu hồi không?
- API có xác thực mạnh, giới hạn request và phản hồi theo schema không?
- Cách xử lý downtime, rate limit, timeout, duplicate callback và thay đổi API?
- Có cần kiểm soát khu vực lưu trữ, thời hạn giữ dữ liệu và quyền truy cập nhân sự?
- Nếu bên thứ ba bị chiếm quyền, có thể tác động đến hệ thống nội bộ ở phạm vi nào?

### 15.2. Trust boundary ở webhook

Một webhook gửi tới API nên được coi là **dữ liệu từ một hệ thống khác**. Một ví dụ an toàn cần:

1. Xác minh chữ ký/HMAC hoặc phương pháp xác thực do giao thức hỗ trợ.
2. Ràng buộc chữ ký với raw payload và thông tin version/secret đúng.
3. Kiểm tra timestamp, nonce hoặc event ID để giảm replay theo chính sách.
4. Parse schema với giới hạn độ dài và loại dữ liệu.
5. Tra cứu/đối chiếu trạng thái nghiệp vụ ở nguồn đáng tin khi cần.
6. Xử lý idempotent vì bên gửi có thể retry.
7. Không dùng trường actor_role hay is_paid trong payload làm quyết định duy nhất nếu chưa có bảo đảm nghiệp vụ cần thiết.

Chữ ký của nhà cung cấp chứng minh thông điệp đến từ nguồn có khóa, **không nhất thiết chứng minh nội dung được phép vượt mọi chính sách nội bộ**.

## 16. DNS, mạng và service discovery: những điều không được suy luận

Một hostname trả về địa chỉ IP hoặc một service chạy trong private network không có nghĩa caller đã được xác thực hoặc đã có quyền.

- DNS hỗ trợ tìm endpoint; cần cơ chế xác minh endpoint phù hợp như TLS hostname verification và trust anchors khi kết nối.
- IP allowlist có thể giảm bề mặt nhưng không thay thế authentication và authorization, đặc biệt trong môi trường dynamic.
- Kubernetes namespace, VPC hay subnet là ranh giới quản trị/network, **không tự bảo đảm tenant isolation** ở lớp ứng dụng.
- Sidecar và mesh proxy có thể xác thực workload, nhưng phải kiểm tra routing, bypass path và cấu hình policy.
- Service discovery không đảm bảo một component nhận đúng quyền hành động chỉ vì có thể được tìm thấy.

### 16.1. Mô hình zero trust theo ngữ cảnh

Trong tư duy zero trust, không cấp quyền chỉ vì nguồn ở trong một mạng được gọi là “nội bộ”. Mỗi request hoặc phiên cần được đánh giá theo danh tính, quyền, trạng thái thiết bị/workload và ngữ cảnh phù hợp. Không có nghĩa phải thêm hộp thoại cho mọi packet; cần thiết kế các điểm kiểm soát và cơ chế cấp quyền hiệu quả, nhất quán.

## 17. Các quyết định không được giao cho component sai vai trò

Một trong những rủi ro lớn nhất là **trust expansion**: một component đang được tin cho nhiệm vụ A dần được giao nhiệm vụ B, C mà không review.

| Component | Có thể được tin cho | Không nên mặc định tin cho |
|---|---|---|
| Frontend | Trình bày tùy chọn và trạng thái. | Xác quyết người dùng có quyền quản trị. |
| API gateway | Ingress TLS, routing, rate limit, xác thực ở biên. | Quyết định mọi quyền tài nguyên mà chỉ domain service biết. |
| Identity provider | Xác thực danh tính và claims phù hợp. | Tự quyết định quyền xóa tài liệu cụ thể trong mọi ứng dụng. |
| Queue | Chuyển message theo cơ chế đã cấu hình. | Chứng minh nội dung job còn được phân quyền hợp lệ. |
| Policy engine | Đánh giá policy trong scope đã định. | Chứng minh transaction đã commit hoặc dữ liệu đã được xuất. |
| Artifact signer | Xác nhận chữ ký bằng khóa được tin. | Chứng minh code đã kiểm thử đầy đủ và không có bug. |
| KMS | Bảo vệ và thực hiện thao tác khóa được phép. | Ngăn service có quyền decrypt rộng lạm dụng kết quả. |
| Monitoring agent | Thu thập tín hiệu và tình trạng hệ thống. | Có toàn quyền sửa dữ liệu hoặc chính sách production. |
| External webhook | Truyền event do bên phát xác nhận. | Tự tạo quyền trên tài nguyên nội bộ không qua policy. |

Đây là một cách áp dụng **separation of duties** cho kiến trúc: phân tách các quyết định và quyền lực có thể dẫn tới vi phạm bảo mật.

## 18. Chuỗi tin cậy trong hệ thống nhiều tenant

**Tình huống:** Nền tảng học tập doanh nghiệp phục vụ tenant T9 và T12. Người dùng có thể xuất báo cáo tiến độ; worker nền tạo file và gửi liên kết tới object storage. Hệ thống dùng IdP bên ngoài và một policy service.

### 18.1. Chuỗi bình thường

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Report API
    participant I as Identity verifier
    participant P as Policy
    participant DB as Tenant DB
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>API: Export report T9
    API->>I: Verify identity and token claims
    I-->>API: Principal U42 / tenant scope
    API->>DB: Load report scoped to T9
    DB-->>API: Resource report R7
    API->>P: Check action + principal + R7
    P-->>API: Allow / Deny
    alt Allow
        API->>Q: Create export job scoped to T9
        Q->>W: Deliver job
        W->>P: Recheck or verify scoped capability
        W->>S: Write object in tenant-scoped location
        W-->>API: Outcome
    else Deny
        API-->>U: No export
    end
~~~

### 18.2. Các giả định đáng nghi vấn

- Nếu IdP trả token hợp lệ nhưng người dùng thuộc T12, report-api có ràng buộc tài nguyên về T9 không?
- Nếu backend nhận tenant từ request body, ai ngăn U42 tự đổi tenant_id?
- Nếu policy engine trả allow trước khi người dùng bị thu hồi quyền, worker có được phép chạy sau một giờ?
- Nếu worker chạy bằng service account có quyền truy cập mọi bucket, điều gì ngăn nó ghi sang tenant khác?
- Nếu object storage phát signed URL, quyền tải và thời hạn URL có phù hợp không?
- Nếu queue bị một service không liên quan ghi message, worker có kiểm tra nguồn và trạng thái job không?
- Nếu kho audit hỏng, hành động nhạy cảm có còn được phép commit theo chính sách không?

### 18.3. Cách thu hẹp trust

1. Identity verifier xác thực token; API lấy principal từ ngữ cảnh đã xác minh.
2. API truy vấn tài nguyên có ràng buộc tenant và kiểm tra policy trên resource thực.
3. Job lưu initiator, tenant, report ID, operation ID và policy context có nguồn đáng tin.
4. Worker xác minh job, quyền/chứng từ ủy nhiệm, giới hạn tài nguyên và trạng thái.
5. Storage có quyền hạn và đường dẫn được giới hạn theo tenant; không dùng một bucket credential với quyền quá rộng nếu có thể tránh.
6. Access link chỉ có thời hạn/scope cần thiết; không log credential hoặc URL có token.
7. Có audit của yêu cầu, quyết định, job và kết quả thực tế; giám sát sự cố dependency.

## 19. Fail secure và graceful degradation

Dependency luôn có thể timeout, lỗi config, certificate hết hạn, bị rate limit hoặc trả dữ liệu không hợp lệ. Kế hoạch lỗi cần được xác định **trước triển khai**, nhất là với thành phần được tin cho quyết định bảo mật.

| Dependency hỏng | Kỳ vọng bảo mật | Phương án kỹ thuật |
|---|---|---|
| IdP hoặc token verifier | Không xác định được principal thì không cấp quyền cần xác thực. | Deny/hoãn; thông báo retry an toàn; giám sát. |
| Policy engine | Không suy diễn allow khi không xác minh được quyền. | Fail closed cho hành động cần kiểm soát; cache có ràng buộc khi được thiết kế trước. |
| KMS | Không dùng plaintext key dự phòng không được phê duyệt. | Buffer/hoãn thao tác cần key; degraded mode đã đánh giá. |
| Artifact registry | Không chạy image không được xác minh hoặc kéo từ nguồn tùy ý. | Giữ phiên bản đã được phê duyệt hoặc hoãn deploy. |
| External notification | Không để thất bại gửi email tạo thành công giả của thao tác nhạy cảm. | Outbox và retry, phân biệt trạng thái nghiệp vụ với trạng thái notification. |
| Audit pipeline | Không làm mất bằng chứng bắt buộc trong im lặng. | Outbox bền, retry; với một số thao tác rủi ro cao cần hoãn/từ chối. |
| DNS/service discovery | Không chuyển qua endpoint không được xác thực. | Circuit breaker, retry có giới hạn, fail theo chính sách. |

**Graceful degradation** chỉ an toàn khi chức năng suy giảm đã được phân tích. Ví dụ, nếu hệ thống không thể gửi email thông báo, nó vẫn có thể cập nhật quyền sau commit và retry notification; nhưng nếu không thể xác thực user, không được trả dữ liệu riêng tư chỉ để duy trì availability.

### 19.1. Retry và circuit breaker không thay authorization

Retry giúp chịu lỗi tạm thời nhưng có thể lặp một hành động đã thành công. Với thao tác có side effect, cần idempotency key, trạng thái operation và tránh tạo quyền hoặc thanh toán trùng.

Circuit breaker giới hạn request tới dependency lỗi, nhưng không được tự thay đổi quyết định quyền sang allow. Khi circuit mở, phản hồi phải theo failure policy đã định.

## 20. Quản trị thay đổi, cập nhật và thu hồi tin cậy

Component được tin hôm nay có thể cần bị thu hồi quyền ngày mai vì lộ khóa, lỗ hổng, sai chính sách hoặc thay đổi nhà cung cấp.

### 20.1. Quy trình vòng đời

~~~mermaid
flowchart LR
    S["Chọn thành phần và mục tiêu tin cậy"] --> E["Đánh giá bằng chứng / rủi ro"]
    E --> A["Cấp quyền tối thiểu"]
    A --> D["Triển khai artifact được phê duyệt"]
    D --> M["Giám sát identity, integrity, behavior"]
    M --> R{"Có thay đổi hoặc dấu hiệu rủi ro?"}
    R -->|Có| V["Review, rotate, revoke, patch"]
    V --> E
    R -->|Không| M
~~~

Khi nghi ngờ component bị chiếm quyền:

1. Xác định chính sách/thuộc tính phụ thuộc vào component đó.
2. Khoanh vùng workload identity, credential, key và tài nguyên đã có quyền.
3. Thu hồi/rotate credential phù hợp, không phá khả năng khôi phục không cần thiết.
4. Thay artifact/cấu hình bằng phiên bản đã được xác minh hoặc vô hiệu hóa dependency.
5. Kiểm tra lại dữ liệu, quyền truy cập, audit và kết quả nghiệp vụ có thể bị tác động.
6. Điều tra nguyên nhân, lỗ hổng trong trust boundary và nâng cấp kiểm soát.
7. Ghi quyết định phục hồi và người chịu trách nhiệm phê duyệt.

### 20.2. Thay đổi trust anchor là thay đổi nhạy cảm

Thêm root CA, cho phép issuer mới, thay public key ký token hoặc đổi policy artifact signing cần review tương xứng với rủi ro. Một thay đổi nhầm trust store có thể khiến hệ thống chấp nhận identity hoặc artifact không được phép.

## 21. Observability của trusted component

Không có khả năng quan sát, tổ chức có thể không phát hiện chuỗi tin cậy đã bị phá vỡ. Những tín hiệu nên xem xét:

| Tín hiệu | Câu hỏi |
|---|---|
| authentication_verification_failures | Có token/chứng chỉ sai issuer, audience, expiry hoặc chữ ký? |
| authorization_decision_errors | Policy service có timeout, lỗi schema hoặc trả trạng thái bất thường? |
| privileged_service_actions | Workload có đang dùng quyền nhạy cảm vượt baseline? |
| key_access_denied / key_usage | Có truy vấn KMS không được phép hoặc dùng khóa ngoài scope? |
| deployment_verification_failures | Có image/signature/provenance không đáp ứng policy? |
| dependency_version_drift | Runtime có đúng version/digest được phê duyệt? |
| queue_invalid_jobs / replay | Có job sai nguồn, lặp hoặc scope không hợp lệ? |
| cross_tenant_access_denied | Có dấu hiệu truy cập sai tenant hoặc resource scope? |
| trust_anchor_config_changes | Ai thay issuer, root CA, signing policy hoặc key? |
| collector/source_missing | Nguồn audit/telemetry bị tắt hoặc gián đoạn? |

Phân biệt **security audit bắt buộc** với debug logs/traces có thể lấy mẫu. Không ghi access token, secret key, cookie hoặc URL mang credential vào telemetry. Metrics có cardinality phù hợp, không mặc định dùng user_id làm nhãn.

### 21.1. Không có alert không chứng minh không có sự cố

Sự im lặng có thể do nguồn log bị tắt, collector lỗi, dữ liệu bị lấy mẫu hoặc kẻ tấn công đã chiếm quyền phát sự kiện. Cần đo coverage, độ trễ ingest, missing-source và đối soát với trạng thái nghiệp vụ.

## 22. Kiểm thử trust assumptions

Một test hữu ích phải tìm cách **làm sai giả định tin cậy**, không chỉ xác minh luồng thành công.

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Token issuer sai | Gửi token có issuer ngoài allowlist. | Từ chối xác thực; không có quyền. |
| Token audience sai | Gửi token hợp lệ cho hệ thống khác. | Từ chối; không nhận nhầm token. |
| Token hết hạn | Sử dụng token không còn hiệu lực. | Từ chối theo chính sách, log mã lỗi an toàn. |
| Header identity giả | Client đặt X-Authenticated-User=admin. | Backend không tin header tự khai. |
| Bypass gateway | Gọi trực tiếp service nội bộ khi có đường kỹ thuật. | Bị chặn hoặc vẫn có kiểm tra tương đương. |
| Cross-tenant | U của T9 yêu cầu resource T12. | Từ chối, không lộ dữ liệu, ghi sự kiện phù hợp. |
| Policy timeout | Cắt kết nối đến policy engine. | Không chuyển thành allow; phản hồi fail secure. |
| Stale authorization | Thu hồi role trong lúc worker/job chờ. | Xử lý theo chính sách hiệu lực đã định, có test cụ thể. |
| Queue spoofing | Producer không có quyền gửi job quản trị. | Bị từ chối publish hoặc worker không thực thi. |
| Artifact không được ký | Deploy image thiếu bằng chứng được yêu cầu. | Deployment policy chặn. |
| Artifact ký nhưng sai nguồn | Dùng image có chữ ký hợp lệ nhưng từ pipeline khác. | Policy nguồn/attestation phù hợp chặn. |
| Secret scope sai | Service dùng key của service/tenant khác. | KMS từ chối. |
| External webhook replay | Phát lại cùng message. | Chặn hoặc xử lý idempotent, không nhân đôi side effect. |
| Audit pipeline outage | Ngắt collector trong thời gian test. | Backlog/alert hoặc từ chối thao tác bắt buộc audit theo chính sách. |
| Dependency compromise simulation | Giả định một service bị chiếm quyền trong test. | Xác nhận blast radius theo quyền đã giới hạn. |
| Unauthorized config change | Thử sửa trust anchor/policy bằng identity không đủ quyền. | Bị chặn và ghi audit. |

Kiểm thử dùng dữ liệu giả và môi trường kiểm soát. Đọc kết quả thực từ API, DB, quyền và audit; chỉ nhìn status code hoặc logger call là chưa đủ.

## 23. Tình huống thiết kế: service email bị xâm nhập

**Bối cảnh:** Nền tảng học tập dùng notification service gửi email xác nhận xuất báo cáo. Vì “tiện”, notification service được cấp quyền đọc mọi báo cáo, truy cập object storage và có token quản trị API để lấy tên người dùng.

Khi notification service bị chiếm quyền, đối thủ có thể tải dữ liệu nhạy cảm, đổi quyền, phát link giả và thậm chí sửa cấu hình của dịch vụ khác. Đây là lỗi **trust expansion và quyền quá rộng**, không chỉ là lỗi thư viện.

### 23.1. Thiết kế cải thiện

- API nghiệp vụ tạo thông báo đã được rút gọn: loại template, người nhận đã được xác minh, operation ID và metadata cần thiết.
- Notification service chỉ có quyền đọc message từ topic liên quan và gọi provider gửi email với scope cần thiết.
- Không cấp quyền đọc database báo cáo hoặc quyền quản trị chung.
- Khi cần URL, tạo link scoped và time-limited ở service có thẩm quyền; hạn chế đưa URL mang token vào log.
- Xác thực producer để không service nào cũng có thể gửi nội dung giả danh hệ thống.
- Có anti-replay/idempotency cho yêu cầu gửi, rate limit và cảnh báo lưu lượng khác thường.
- Nếu email provider lỗi, nghiệp vụ giữ trạng thái “đã xử lý, đang chờ thông báo” phù hợp, không tự mở quyền hoặc lặp xuất dữ liệu.

### 23.2. Câu hỏi điều tra

- Service đã được cấp những IAM actions nào?
- Có network egress tới database/KMS không?
- Credential production được lưu, rotate và audit thế nào?
- Có thể xác định những thông báo và dữ liệu đã bị truy cập không?
- Có thể cô lập notification service mà không cắt xác thực/phân quyền của hệ thống khác không?

Tình huống cho thấy một component có chức năng ít nhạy cảm vẫn có thể trở thành điểm xâm nhập nguy hiểm nếu được cấp quá nhiều quyền.

## 24. Vai trò và quyết định kiến trúc

Trusted component cần có **người sở hữu giả định tin cậy**, không chỉ có người chịu trách nhiệm uptime.

| Vai trò | Trách nhiệm |
|---|---|
| System/security architect | Xác định tài sản, TCB, ranh giới tin cậy, trust assumptions và biện pháp giảm blast radius. |
| Identity/IAM owner | Quản trị principal, token, cert, service identity, policy, delegation và revocation. |
| Development owner | Xác minh đầu vào, ràng buộc tenant/resource, xử lý fail secure và kiểm thử mọi đường thực thi. |
| Platform/SRE | Quản trị runtime, secrets, registry, CI/CD, cấu hình triển khai, observability và phục hồi. |
| Data owner | Quyết định quyền đọc/ghi dữ liệu, độ nhạy, lưu giữ và phạm vi tenant. |
| Incident response | Điều tra compromise, xác định phạm vi ảnh hưởng, giữ bằng chứng và điều phối thu hồi. |
| Vendor/integration owner | Đánh giá nhà cung cấp, dữ liệu chuyển ra ngoài, hợp đồng kỹ thuật, kế hoạch thay thế và rủi ro. |

### 24.1. Mẫu Architecture Decision Record

~~~text
Tên: Trusted component cho xác thực API báo cáo
Tài sản: Tài khoản và báo cáo doanh nghiệp theo tenant
Thuộc tính bảo mật: Chỉ principal hợp lệ có quyền mới được export

Trusted dependencies:
  - Identity issuer: phát và ký token theo chính sách
  - Token verifier: kiểm tra issuer, audience, signature, expiry
  - Policy enforcement: kiểm tra action trên resource và tenant
  - KMS: thao tác key trong scope được cấp

Không trao quyền:
  - Frontend tự khai role hoặc tenant
  - Gateway tự quyết định mọi quyền tài nguyên
  - Worker dùng quyền export toàn hệ thống
  - Notification service đọc report database

Trust boundaries:
  - Client -> API
  - API -> IdP / policy / data store
  - API -> queue -> worker
  - Build -> registry -> deploy

Evidence:
  - Workload identity và TLS authentication
  - Artifact digest/provenance theo release policy
  - IAM policy, auth tests, audit logs, restore tests

Failure:
  - Token/policy unverifiable => deny / defer theo policy
  - KMS unavailable => không dùng plaintext fallback
  - Audit unavailable => tuân thủ quy tắc lưu bền và hành vi đã duyệt

Change owner: Identity + Security + Platform
Residual risks: IdP compromise, stolen signer key, stale rights, metadata leaks
Review triggers: New issuer, new signing key, new role, new runtime,
                 new vendor, cross-tenant feature or incident
~~~

ADR nên mô tả lựa chọn thực tế cùng bằng chứng đã kiểm tra. Một câu “chúng tôi tin nhà cung cấp X” không đủ để chứng minh kiến trúc có thể bảo vệ tài sản.

## 25. Checklist review trusted component

- [ ] Tài sản và thuộc tính bảo mật cần giữ đã được xác định rõ.
- [ ] Có danh sách thành phần mà hành vi đúng là điều kiện để thuộc tính đó được bảo đảm.
- [ ] Đã phân biệt trusted, trustworthy, verified, authorized và available.
- [ ] Có ranh giới tin cậy cho client, gateway, app, IdP, policy, database, queue, worker, KMS, CI/CD và bên thứ ba liên quan.
- [ ] Mỗi quan hệ tin cậy có mục đích, nguồn chứng minh, phạm vi và người sở hữu.
- [ ] TCB được giảm phù hợp; component phụ trợ không có quyền quản trị ngoài nhu cầu.
- [ ] Principal, issuer, audience, signature, expiry và resource policy được kiểm tra theo giao thức.
- [ ] Không tin actor/tenant/role/approval do client tự khai.
- [ ] Service-to-service có danh tính workload và authorization theo action/resource.
- [ ] Queue/worker có chống message giả, replay, stale authorization và duplicate side effect.
- [ ] Gateway, admin API, batch, migration và CLI không tạo đường bypass chính sách.
- [ ] Secrets và khóa tách quyền; có rotation, revocation, audit và kế hoạch recovery.
- [ ] Package/dependency được quản lý nguồn, version, integrity và cập nhật theo rủi ro.
- [ ] Artifact deployment có kiểm tra digest/provenance/signature theo chính sách phù hợp.
- [ ] Các trust anchors và policy ký/phát hành có quyền thay đổi hạn chế.
- [ ] Provider bên thứ ba có phạm vi dữ liệu/quyền tối thiểu và phương án gián đoạn.
- [ ] Đã định nghĩa timeout, retry, circuit breaker, cache và fail secure cho dependency quan trọng.
- [ ] Có observability về thay đổi quyền, trust anchors, artifact và missing audit sources.
- [ ] Đã kiểm thử compromise giả lập để ước lượng blast radius.
- [ ] Có kế hoạch revoke/rotate, cô lập, rollback và điều tra.
- [ ] Rủi ro còn lại và giả định chưa chứng minh được ghi rõ trong quyết định kiến trúc.

## 26. Bài tập vận dụng

**Bối cảnh:** Bạn thiết kế một SaaS quản lý tài liệu và tiến độ đào tạo cho nhiều tenant. Hệ thống dùng SSO bên ngoài, gateway, một API nghiệp vụ, policy service, database, queue/worker xuất báo cáo, object storage, email provider và pipeline CI/CD.

Tình huống: một service email bị chiếm quyền, một nhân viên bị thu hồi quyền export khi job vẫn còn trong queue, và nhà cung cấp IdP thay khóa ký token. Hãy thiết kế:

1. Danh sách trusted components cho thuộc tính “không ai xuất được báo cáo tenant khác”.
2. Ranh giới tin cậy nào bắt buộc xác thực nguồn và kiểm tra quyền?
3. Quyền tối thiểu của notification service, export worker và policy service.
4. Cơ chế xử lý token issuer/key rotation mà vẫn từ chối token không hợp lệ.
5. Chiến lược xử lý quyền bị thu hồi khi job đang chờ: reauthorize hay scoped capability?
6. Phương án artifact trust trong pipeline để chặn image không được phê duyệt.
7. Khi policy engine/KMS/registry/audit pipeline lỗi, thao tác nào bị hoãn hoặc từ chối?
8. Sự kiện nào cần ghi để điều tra service compromise và thay đổi policy?
9. Cách kiểm tra một dịch vụ bị chiếm quyền không thể dùng credential của nó đọc mọi tenant.
10. Kế hoạch cô lập, thu hồi credential và phục hồi khi một trust anchor bị lộ.

### 26.1. Gợi ý lời giải

- Xác định đúng thuộc tính bảo mật trước rồi suy ra TCB: IdP/verifier, policy enforcement, dữ liệu membership/resource, worker authorization và storage scope có vai trò rõ.
- Mọi chặng nhận principal hoặc policy decision phải xác minh nguồn và scope, không tin client hoặc message queue theo tên gọi.
- Email service chỉ nhận payload thông báo và quyền gửi; không có khóa ký token, quyền đọc toàn bộ báo cáo hay quyền quản trị.
- Worker dùng reauthorization tại thời điểm thực thi hoặc capability có action/tenant/report/expiry phù hợp; chính sách xác định cách thu hồi.
- Runtime chỉ chạy image được xác minh nguồn và integrity theo release policy, có đường rollback.
- Không fallback sang allow khi chưa xác định quyền. Theo dõi queue, policy errors, key usage và changes của trust anchors.
- Kiểm thử cross-tenant bằng API, job payload, direct storage access và compromised-service simulation trong môi trường kiểm soát.

## 27. Ghi nhớ

**Trusted component** là thành phần được hệ thống phụ thuộc để bảo đảm một kết quả bảo mật. Vì vậy mỗi quyết định tin cậy phải nêu cụ thể **tin ai, tin vào điều gì, bằng chứng nào, trong phạm vi nào và nếu sai thì hậu quả ra sao**. Một component được cấp tin cậy không tự động trở thành an toàn tuyệt đối.

Kiến trúc an toàn giữ TCB và quyền hạn cần thiết ở mức có thể kiểm soát; xác minh identity và integrity tại ranh giới; duy trì authorization theo tài nguyên; không mở rộng quyền chỉ vì service thuộc mạng nội bộ hay package phổ biến; bảo vệ chuỗi build–deploy–runtime; và xác định hành vi fail secure khi dependency không hoạt động.

Khi review thiết kế, hãy hỏi: **“Nếu thành phần này bị lỗi hoặc bị chiếm quyền, chính sách nào sẽ bị phá vỡ, ai phát hiện, phạm vi thiệt hại tới đâu và hệ thống có thể thu hồi niềm tin mà vẫn bảo vệ dữ liệu không?”** Câu trả lời là nền tảng để đưa dependency trust thành một quyết định kiến trúc kiểm chứng được.
