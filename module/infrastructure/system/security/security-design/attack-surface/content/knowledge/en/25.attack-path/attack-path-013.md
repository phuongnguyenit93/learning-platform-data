# Path validation: xác minh đường tấn công bằng bằng chứng có kiểm soát

Path validation là quá trình xác minh một attack path có thực sự khả thi trong một phạm vi, môi trường và thời điểm xác định hay không. Một attack path thường được dựng từ nhiều node và edge: principal, tài nguyên, quyền, secret, service, network route, policy và hành động chuyển tiếp. Mỗi edge có thể đúng riêng lẻ nhưng cả chuỗi vẫn không khả thi vì thiếu một điều kiện, có kiểm soát chặn ở giữa hoặc bằng chứng đã lỗi thời. Ngược lại, một đường đi tưởng như không liên quan có thể trở nên khả thi khi một quyền gián tiếp hoặc trust relationship bị bỏ sót.

Path validation giúp chuyển một giả thuyết về rủi ro thành kết luận có thể kiểm tra lại. Việc xác minh cần trả lời: starting point là gì, target là gì, từng bước chuyển có điều kiện nào, quyền hiệu lực được tính ra sao, kiểm soát nào đang áp dụng, bằng chứng được lấy từ đâu và có thể chứng minh đường đi mà không gây tác động ngoài ý muốn hay không.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, path validation là bước nối giữa phát hiện attack path và quyết định khắc phục. Mục tiêu là xác nhận hoặc bác bỏ từng edge, đánh dấu rõ điều chưa biết, phân biệt đường đã bị chặn với đường chưa được kiểm tra, đo blast radius và cung cấp bằng chứng đủ để owner ưu tiên remediation. Kết quả phải có phạm vi, thời điểm, identity thử nghiệm, phiên bản policy và giới hạn của kết luận.

## 1. Path validation là gì?

Path validation là việc kiểm tra có hệ thống các node, edge, precondition và trust boundary của một đường tấn công. Validation có thể sử dụng cấu hình, policy, quyền hiệu lực, log, simulator, test identity, canary resource hoặc kiểm thử hành vi trong môi trường được phê duyệt.

Validation không chỉ hỏi “lỗ hổng có tồn tại không?”. Nó phải xác minh toàn bộ điều kiện để attacker đi từ nguồn đến mục tiêu:

- Starting point có thể đạt được trong threat model không?
- Principal ban đầu có thể thực hiện edge đầu tiên không?
- Edge có tạo ra identity, quyền hoặc dữ liệu mới không?
- Thành phần tiếp theo có tin hoặc chấp nhận kết quả của edge trước không?
- Các điều kiện tenant, audience, network, approval, time và state có khớp không?
- Có control nào chặn đường đi trước target không?
- Kết luận có đúng với cấu hình hiện tại và môi trường được đánh giá không?

Một path có thể được đánh giá là confirmed, blocked, partially validated, potential hoặc inconclusive. Không nên gộp các trạng thái này thành một nhãn “vulnerable” duy nhất.

### 1.1. Validation khác discovery và remediation

| Hoạt động | Câu hỏi chính | Kết quả |
|---|---|---|
| Discovery | Có những node, quyền, quan hệ và đường đi nào? | Candidate attack paths |
| Path validation | Đường đi nào khả thi, bị chặn hoặc chưa đủ bằng chứng? | Evidence-backed path status |
| Risk assessment | Path nào cần ưu tiên xử lý? | Risk ranking và residual risk |
| Remediation | Cần thay đổi gì để cắt hoặc giới hạn path? | Control/configuration change |
| Revalidation | Thay đổi có thực sự cắt path không? | Verified closure hoặc remaining path |

Một path được phát hiện không mặc nhiên là có thể khai thác. Một path được đánh dấu blocked cũng không đồng nghĩa toàn bộ attack surface đã an toàn; có thể còn đường thay thế đến cùng target.

## 2. Mô hình validation theo node, edge và precondition

Path validation cần bắt đầu từ đồ thị rõ ràng. Node đại diện cho principal hoặc tài nguyên; edge mô tả quan hệ hoặc hành động chuyển tiếp; precondition mô tả điều kiện phải đúng để edge hoạt động.

~~~mermaid
flowchart LR
    Source["Starting point"] --> E1["Edge 1: permission"]
    E1 --> N1["Intermediate identity"]
    N1 --> E2["Edge 2: trust / access"]
    E2 --> N2["Intermediate resource"]
    N2 --> E3["Edge 3: privileged action"]
    E3 --> Target["Target"]
    Evidence["Evidence set"] -. validates .-> E1
    Evidence -. validates .-> E2
    Evidence -. validates .-> E3
    Control["Control / guardrail"] -. may block .-> E2
~~~

Để xác minh đường đi, cần kiểm tra từng edge và mối liên kết giữa chúng. Nếu edge 1 tạo ra token có audience không phù hợp với edge 2, chuỗi không thể tiếp tục dù cả hai service đều tồn tại. Nếu edge 2 cần approval nhưng approval không thể được caller ban đầu đạt được, path bị chặn ở điều kiện đó.

### 2.1. Hồ sơ node

Một node nên ghi:

- ID duy nhất và loại node: user, group, role, workload, host, secret, service, database hoặc resource.
- Owner và miền quản trị.
- Tenant, account, project, namespace, environment hoặc region.
- Trạng thái và thời điểm quan sát.
- Mức đặc quyền hoặc độ nhạy cảm.
- Identity/context liên quan.
- Nguồn dữ liệu và độ tin cậy.

### 2.2. Hồ sơ edge

Một edge nên ghi:

- Principal hoặc node nguồn và node đích.
- Hành động: read, write, assume, impersonate, execute, delegate, modify hoặc access.
- Resource/action scope.
- Authentication và authorization condition.
- Network, time, approval và context condition.
- Cơ chế tạo ra bước chuyển.
- Control đang giới hạn hoặc chặn.
- Evidence và thời điểm thu thập.
- Kết quả validation và confidence.

Không dùng mô tả mơ hồ như “có quyền admin” nếu chưa chỉ ra principal, action, resource và điều kiện cụ thể.

## 3. Xác định giả thuyết cần kiểm chứng

Trước khi chạy test, chuyển path thành một giả thuyết có thể xác minh. Giả thuyết tốt mô tả điểm bắt đầu, điều kiện, hành động và kết quả dự kiến.

Ví dụ:

~~~text
Với principal Developer-A trong môi trường staging,
nếu principal có thể sửa workflow của repository R,
workflow được chạy với deployment identity D,
và D có quyền cập nhật policy của project P,
thì thay đổi workflow có thể khiến pipeline thực hiện hành động
với quyền cao hơn quyền trực tiếp của Developer-A.
~~~

Giả thuyết này cần được tách thành các câu hỏi độc lập:

1. Developer-A có quyền sửa workflow ở branch/environment nào?
2. Thay đổi đó có được merge hoặc thực thi không?
3. Workflow có nhận deployment identity D không?
4. Trust policy có ràng buộc repository, branch, environment và audience không?
5. D có quyền cập nhật policy nào trong project P?
6. Có approval hoặc guardrail độc lập cắt đường đi không?

Không bắt đầu bằng hành động có tác động cao. Trước hết thu thập cấu hình, quyền hiệu lực và bằng chứng read-only; chỉ thực hiện hành vi trong môi trường thử nghiệm đã được phê duyệt.

## 4. Phạm vi, authorization và quy tắc an toàn

Path validation có thể chạm đến danh tính, dữ liệu, hệ thống quản trị và production control plane. Mỗi hoạt động cần có phạm vi rõ ràng.

Trước khi kiểm thử, ghi:

- Hệ thống, tenant, account, project, namespace và environment được phép.
- Starting identity và target identity/resource.
- API, endpoint, host, service hoặc control plane được phép kiểm tra.
- Kỹ thuật được phép: read-only review, simulator, test request, canary hoặc controlled execution.
- Hành động bị cấm: thay đổi production privilege, lấy secret thật, dừng service, xóa dữ liệu hoặc vô hiệu audit.
- Thời gian kiểm thử, người liên hệ và quy trình dừng khẩn cấp.
- Giới hạn tốc độ, tải và dữ liệu.

Không suy ra quyền kiểm thử từ quyền truy cập kỹ thuật. Một tài khoản có thể gọi API không có nghĩa người kiểm thử được phép thực hiện privilege escalation trên production.

### 4.1. Nguyên tắc an toàn

- Ưu tiên đọc cấu hình và effective permission trước khi thử hành vi.
- Dùng test account, test role, test tenant và dữ liệu giả lập.
- Dùng canary resource thay secret hoặc dữ liệu thật.
- Không thử chiếm node, lấy credential, thay đổi IAM production hoặc tắt logging nếu chưa có phê duyệt cụ thể.
- Không thực hiện hành động không thể rollback hoặc có thể gây gián đoạn.
- Dừng khi phát hiện dữ liệu thật, tác động ngoài phạm vi hoặc hành vi khác với dự kiến.
- Ghi lại chính xác test nào đã chạy và test nào chưa chạy.

## 5. Chất lượng bằng chứng

Kết luận chỉ đáng tin khi bằng chứng đủ liên quan, mới, có nguồn và có thể truy vết.

### 5.1. Các loại evidence

| Evidence | Ví dụ | Giá trị |
|---|---|---|
| Configuration | IAM policy, RBAC binding, workflow, service config | Cho biết trạng thái cấu hình |
| Effective permission | Policy simulator, access review, permission evaluation | Cho biết quyền tổng hợp theo context |
| Runtime observation | Request result, audit event, process identity | Cho biết hành vi thực tế |
| Network evidence | Route, firewall, NetworkPolicy, proxy config | Xác minh reachability và boundary |
| Identity evidence | Group membership, token claim, role assumption | Xác minh principal và trust |
| Change history | Deployment, policy version, commit, approval | Xác minh thời điểm và nguồn thay đổi |
| Negative test | Denied request, policy deny, blocked connection | Chứng minh control chặn trong điều kiện test |
| Owner confirmation | Xác nhận mục đích và quy trình | Bổ sung ngữ cảnh, không thay thế technical evidence |

### 5.2. Đánh giá độ tin cậy

Xem xét:

- **Source:** evidence đến từ hệ thống authoritative hay bản sao?
- **Freshness:** được thu thập lúc nào, sau lần thay đổi gần nhất chưa?
- **Scope match:** có đúng account, tenant, environment và principal không?
- **Completeness:** có đủ policy, inherited role, resource policy và condition không?
- **Integrity:** evidence có bị sửa hoặc thiếu provenance không?
- **Reproducibility:** người khác có thể lặp lại cùng kiểm tra không?
- **Correlation:** các bằng chứng có cùng thời gian, identity và request context không?

Ảnh chụp màn hình không có context, policy export thiếu inherited permission hoặc log không có request ID có thể hữu ích nhưng không đủ để chứng minh toàn bộ path.

### 5.3. Evidence không phải là credential

Không đưa token, password, private key, cookie, secret value hoặc dữ liệu khách hàng vào báo cáo. Dùng secret reference, principal ID, token identifier đã hash, request ID và policy version. Nếu evidence gốc chứa bí mật, lưu trong kho có access control riêng và chỉ liên kết bằng reference.

## 6. Trạng thái validation và confidence

Mỗi edge và toàn bộ path cần trạng thái riêng. Một edge confirmed không làm toàn bộ path confirmed nếu edge kế tiếp chưa được xác minh.

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Confirmed | Tất cả điều kiện quan trọng của edge/path được xác minh trong phạm vi | Có thể dùng làm bằng chứng cho risk decision |
| Blocked | Một control đã được xác minh chặn edge/path trong điều kiện test | Ghi rõ control, vị trí và điều kiện |
| Partially validated | Một số edge đã xác minh, một số edge chưa đủ bằng chứng | Không kết luận toàn bộ path |
| Potential | Có dấu hiệu nhưng còn giả thuyết quan trọng | Cần thu thập thêm evidence |
| Inconclusive | Evidence mâu thuẫn, thiếu hoặc test không thể kết luận | Ghi lý do và bước tiếp theo |
| Not tested | Chưa thực hiện validation | Không được diễn giải là blocked |
| Out of scope | Nằm ngoài phạm vi được phép | Ghi rõ lý do và owner |

### 6.1. Confidence

Có thể dùng ba mức:

- **High:** evidence authoritative, mới, đúng scope và có thể tái lập; các precondition quan trọng đã được xác minh.
- **Medium:** phần lớn evidence phù hợp nhưng còn một điều kiện hoặc dependency chưa được kiểm tra trực tiếp.
- **Low:** phụ thuộc nhiều giả định, dữ liệu cũ hoặc nguồn không authoritative.

Confidence mô tả độ tin cậy của kết luận, không phải mức độ nghiêm trọng. Một path có impact rất cao nhưng confidence thấp vẫn có thể cần ưu tiên xác minh.

### 6.2. Path status không chỉ là trạng thái của edge cuối

Một path gồm nhiều edge nối tiếp. Nếu edge đầu confirmed, edge giữa potential và edge cuối chưa test, toàn bộ path không thể được ghi confirmed. Nên ghi trạng thái từng edge và trạng thái path tổng thể theo điều kiện cần thiết của toàn chuỗi.

## 7. Kiểm tra identity và quyền hiệu lực

Một đường tấn công thường phụ thuộc vào identity context. Cần xác minh principal thực tế và quyền tổng hợp, không chỉ role hiển thị trong giao diện.

Kiểm tra:

- Subject, actor, client và workload identity.
- Group membership, nested group và dynamic group.
- Role assignment trực tiếp và gián tiếp.
- Resource-based policy và identity-based policy.
- Trust policy, delegation, impersonation và federation.
- Permission boundary, session policy, deny rule và condition.
- Tenant, project, account, namespace và resource scope.
- Token issuer, audience, scope, expiry và authentication context.
- Quyền có hiệu lực theo thời gian hoặc approval.

### 7.1. Xác minh quyền gián tiếp

Nếu principal A có thể thay đổi cấu hình mà workload B tiêu thụ, cần xác minh cả quyền ghi của A và quyền thực thi của B. Không kết luận A có quyền deploy chỉ vì A có thể sửa một file pipeline; cần kiểm tra trigger, branch protection, runner, approval, secret availability và deployment identity.

### 7.2. Xác minh deny và precedence

Một allow policy có thể bị explicit deny, permission boundary, organization policy hoặc condition giới hạn. Ngược lại, resource-based policy hoặc delegated trust có thể tạo đường cho phép mà identity policy không thể hiện. Phải dùng semantics của nền tảng để đánh giá effective permission.

## 8. Kiểm tra network reachability và trust boundary

Reachability là một precondition quan trọng nhưng không đồng nghĩa với khả năng truy cập dữ liệu hoặc thực hiện hành động.

Phân biệt:

- Có route đến host/service.
- Có thể mở kết nối đến port.
- TLS và peer identity được xác minh.
- Request được authentication.
- Principal được authorization.
- Resource và action nằm trong scope.

Kiểm tra route qua ingress, gateway, service mesh, firewall, security group, NetworkPolicy, private endpoint, bastion và direct backend path. Xác minh cả đường bypass proxy hoặc management port riêng.

Không kết luận một edge bị chặn chỉ vì một firewall rule có vẻ deny. Cần xem thứ tự rule, source/destination, stateful behavior, route, IPv4/IPv6, alternate interface và network policy khác.

## 9. Validation ở lớp ứng dụng và API

Đối với API path, xác minh các lớp authorization theo đúng thứ tự:

1. Endpoint/function authorization.
2. Object/record authorization.
3. Field/property authorization.
4. Tenant/organization boundary.
5. Business workflow và state transition.
6. Quyền ở nested resource, export, search và background job.

### 9.1. Kiểm tra positive và negative

Một test cần có principal được phép và principal không được phép. Nếu chỉ test user hợp lệ, chưa chứng minh server chặn caller khác. Nếu chỉ test 403, chưa chứng minh user hợp lệ có thể thực hiện nghiệp vụ.

Ví dụ:

| Principal | Resource | Action | Kết quả mong đợi |
|---|---|---|---|
| Owner | Object của mình | Read | Allow |
| User khác | Object không thuộc mình | Read | Deny |
| Support có ticket | Field được phép | Read | Allow theo policy |
| Support không có ticket | Field restricted | Read | Deny |
| User thường | Role field | Update | Deny |
| Admin được duyệt | Policy trong scope | Update | Allow và audit |

### 9.2. Kiểm tra các đường API phụ

Không chỉ kiểm tra endpoint chính. Xem GraphQL resolver, batch API, export, report, webhook, event, mobile endpoint, internal API, cache và search index. Một path có thể bị chặn ở REST nhưng vẫn khả thi qua một consumer khác.

### 9.3. Validation không làm lộ dữ liệu

Dùng synthetic object và canary field. Không cần đọc dữ liệu thật để chứng minh API trả field ngoài quyền. Với test negative, xác minh response, audit metadata và side effect; tránh lưu response có secret vào evidence.

## 10. Validation trong cloud IAM

Cloud permission thường phụ thuộc vào nhiều policy và condition. Dùng policy simulator hoặc access analyzer của nền tảng khi có thể, nhưng cần kiểm tra đúng principal, resource, action, context và thời điểm.

Các câu hỏi:

- Principal có thể assume role không?
- Trust policy có giới hạn source principal, subject, audience và external ID?
- Role có quyền tạo hoặc sửa policy khác không?
- Resource-based policy có mở quyền ngoài account không?
- Permission boundary/organization guardrail có được áp dụng?
- Secret/KMS key có thể đọc hoặc decrypt bởi identity nào?
- Có đường cross-account hoặc cross-project không?
- Quyền chỉ tồn tại trong session hoặc thời gian approval nào?

### 10.1. Policy simulator

Simulator giúp đánh giá policy theo input đã chọn. Cần ghi rõ:

- Principal và session context.
- Action và resource ARN/identifier.
- Condition key và giá trị đầu vào.
- Policy set được simulator sử dụng.
- Policy hoặc resource nào không được đưa vào mô hình.
- Thời điểm và version của cấu hình.

Simulator không tự động chứng minh mọi đường runtime, token exchange hoặc network condition. Kết quả allow/deny chỉ áp dụng cho input và policy được mô hình hóa.

## 11. Validation trong Kubernetes và container

Xác minh Kubernetes path cần kết hợp RBAC, admission policy, pod specification, service account, node identity, network và runtime.

Kiểm tra:

- User/service account có verb và resource nào?
- Có thể tạo Pod dùng service account khác không?
- Có thể đọc Secret hoặc TokenRequest không?
- Admission policy có chặn privileged mode, hostPath và capability không?
- Workload có host namespace hoặc node access không?
- Service account token có audience và expiry phù hợp không?
- Node role và cloud workload identity có scope nào?
- Có thể truy cập kubelet, metadata endpoint hoặc control plane từ Pod không?

### 11.1. Kiểm tra bằng cấu hình trước

Đọc RBAC binding, Role/ClusterRole, Pod security context, volume mount, service account, admission configuration và NetworkPolicy. Nếu cần test hành vi, dùng namespace và node pool riêng, test identity không có quyền production.

### 11.2. Phân biệt control plane và data plane

Quyền tạo workload không đồng nghĩa quyền sửa cluster control plane. Quyền exec vào Pod không đồng nghĩa quyền truy cập node. Mỗi bước cần precondition riêng như runtime isolation, host mount, service account permission hoặc node credential. Tránh suy luận từ một setting đơn lẻ.

## 12. Validation trong CI/CD và supply chain

Một pipeline có thể là bridge giữa quyền sửa source và quyền deploy. Validation cần theo dõi source change đến execution identity và target resource.

Kiểm tra:

- Repository permission, branch protection và required review.
- Workflow trigger và quyền của token trong từng job.
- Runner trust, ephemeral lifecycle và isolation.
- Secret access từ fork hoặc untrusted branch.
- Workload identity binding và audience.
- Artifact provenance, signature và source revision.
- Environment approval và deploy permission.
- Khả năng pipeline sửa IAM, RBAC hoặc audit control.

Không test bằng cách đưa mã độc vào pipeline production. Dùng branch và runner thử nghiệm, artifact canary và deployment target giả lập. Nếu chỉ có cấu hình để chứng minh path, ghi rõ runtime execution chưa được test.

## 13. Validation credential path và secret access

Credential path cần xác minh cả quyền đọc secret lẫn quyền mà credential đó đại diện.

Kiểm tra:

- Principal nào có thể list/read/decrypt secret?
- Secret được dùng bởi service, environment và tenant nào?
- Credential có scope, audience, expiry hoặc client binding nào?
- Có rotation và revocation không?
- Secret có xuất hiện trong log, artifact, backup hoặc environment không?
- Consumer có thể sử dụng credential từ network hoặc host nào?

Dùng canary secret với quyền vô hại để xác minh access path. Không lấy secret production để chứng minh một principal có quyền đọc secret. Nếu policy cho phép read, nhưng credential thật chưa được truy xuất, ghi riêng “secret access permission confirmed” và “credential use not tested”.

## 14. Kiểm tra control đang cắt path

Một control chỉ được coi là cắt edge khi evidence chứng minh control có hiệu lực trong đúng context.

Ví dụ:

- MFA chỉ cắt path nếu principal phải thực hiện challenge đó và attacker không có session/token đã xác thực sẵn.
- NetworkPolicy chỉ cắt path nếu traffic không có alternate route hoặc namespace exception.
- Approval chỉ cắt path nếu người khởi tạo không thể tự phê duyệt hoặc bypass.
- Permission boundary chỉ cắt path nếu policy áp dụng cho principal/resource và không có quyền thay đổi boundary.
- Token audience restriction chỉ cắt path nếu resource server thực sự kiểm tra audience.
- Logging chỉ hỗ trợ detection; không tự động ngăn path.

### 14.1. Preventive, detective và compensating control

| Loại control | Vai trò | Có thể kết luận path blocked? |
|---|---|---|
| Preventive | Ngăn hành động hoặc bước chuyển | Có, nếu đã xác minh điều kiện áp dụng |
| Detective | Phát hiện hành động hoặc chuỗi sự kiện | Không; chỉ giảm thời gian phát hiện |
| Responsive | Thu hồi, cô lập hoặc rollback sau sự kiện | Không ngăn bước đầu; giảm tác động |
| Compensating | Giảm rủi ro khi chưa sửa được nguyên nhân | Chỉ khi phạm vi và hiệu lực đủ để chặn edge cụ thể |

Không đánh dấu path blocked chỉ vì có SIEM alert, EDR hoặc quy trình incident response. Những biện pháp đó có thể phát hiện hoặc xử lý sau khi bước leo thang đã xảy ra.

## 15. Negative testing và kiểm tra từ chối

Negative test xác minh caller không đủ quyền không thể thực hiện bước chuyển. Cần kiểm tra cả response và side effect.

Ví dụ:

- Request bị trả 403 nhưng background job vẫn được enqueue.
- API trả lỗi nhưng transaction đã ghi một phần dữ liệu.
- Gateway từ chối nhưng backend endpoint có thể gọi trực tiếp.
- UI ẩn action nhưng API vẫn cho phép.
- Policy deny ở một region nhưng resource khác có rule riêng.
- Role bị thu hồi nhưng session/token cũ vẫn được chấp nhận.

Một negative test chỉ pass khi hành động bị từ chối ở nơi thực thi và không có side effect ngoài ý muốn. Ghi nhận status code, audit event, database state test, queue event và downstream call theo mức cần thiết.

## 16. Kiểm tra time, state và race condition

Một edge có thể chỉ khả dụng trong một khoảng thời gian hoặc khi trạng thái nghiệp vụ cụ thể.

Các yếu tố:

- Role assignment có expiry hoặc activation window.
- Just-in-time elevation và approval window.
- Token expiry, refresh rotation và revocation propagation.
- Account disabled nhưng session chưa bị hủy.
- Membership thay đổi nhưng cache chưa invalidated.
- Workflow chuyển trạng thái giữa request và execution.
- Race giữa revoke và resource access.
- Background job chạy sau khi quyền caller bị thu hồi.

Không tạo race condition có tác động thật trên production. Dùng test harness, fake clock, test identity và môi trường có thể reset. Ghi rõ thời điểm policy snapshot và thời điểm hành động được thực thi.

## 17. Reproducibility và chain of custody

Một kết quả validation cần cho phép người khác hiểu và tái lập mà không cần nhận credential hoặc dữ liệu nhạy cảm.

Ghi:

- Path ID và version.
- Starting principal và test identity.
- Target resource giả lập hoặc identifier đã bảo vệ.
- Môi trường, tenant, account, region và namespace.
- Policy/configuration version hoặc commit.
- Thời điểm bắt đầu/kết thúc và timezone.
- Test case, input không nhạy cảm và expected result.
- Output đã redacted, request ID và audit correlation.
- Công cụ/phiên bản dùng để đánh giá.
- Người thực hiện và reviewer.
- Giới hạn, assumption và phần chưa test.

Evidence có thể được hash hoặc lưu ở kho có kiểm soát. Không đưa token, password, private key hoặc payload nhạy cảm vào ticket, chat hoặc báo cáo chung.

## 18. False positive, false negative và giới hạn

### 18.1. False positive

Path có vẻ tồn tại nhưng thực tế bị chặn bởi:

- Explicit deny hoặc policy boundary chưa được đưa vào graph.
- Branch protection hoặc approval bắt buộc.
- Audience/subject condition không khớp.
- Network route không tồn tại.
- Secret không được mount vào workload.
- Resource không thuộc tenant/account dự kiến.
- Quyền chỉ áp dụng trong môi trường test.

### 18.2. False negative

Path bị bỏ sót vì:

- Chỉ xem direct role, không xem quyền inherited/transitive.
- Không kiểm tra service account, delegated trust hoặc background worker.
- Bỏ qua alternate API, export, GraphQL hoặc direct backend route.
- Dữ liệu inventory cũ hoặc thiếu resource.
- Không tính resource-based policy hoặc cross-account trust.
- Không xem pipeline và secret chaining.
- Chỉ test principal hợp lệ, không test principal quyền thấp.

### 18.3. Nêu giới hạn kết luận

Nếu không thể test production, ghi “runtime production path not exercised” thay vì “not exploitable”. Nếu simulator không mô hình hóa network, ghi “network reachability not covered”. Nếu owner xác nhận có approval nhưng chưa có evidence, ghi “approval process reported, not independently verified”.

## 19. Đánh giá risk sau validation

Validation cung cấp confidence và điều kiện khả thi; risk assessment cần kết hợp impact và blast radius.

Các chiều đánh giá:

- Khả năng đạt starting point.
- Số lượng và độ khó của precondition.
- Số edge đã confirmed.
- Target criticality.
- Mức quyền đạt được.
- Phạm vi tenant/account/service.
- Khả năng tạo thêm identity hoặc thay đổi trust root.
- Khả năng phát hiện trước khi target bị ảnh hưởng.
- Thời gian revoke/rollback.
- Confidence và freshness của evidence.

### 19.1. Ưu tiên remediation

Ưu tiên cao khi:

- Path đã confirmed và dẫn đến quyền quản trị hoặc dữ liệu restricted.
- Một edge cho phép tạo thêm quyền hoặc thay đổi security control.
- Một identity dùng chung ảnh hưởng nhiều service/tenant.
- Control hiện tại chỉ phát hiện sau khi attacker đã đạt target.
- Có credential/token sống lâu và khó revoke.

Path potential nhưng target rất quan trọng có thể được ưu tiên xác minh trước. Đừng hạ mức ưu tiên chỉ vì chưa có exploit proof nếu evidence cấu hình cho thấy một đường có khả năng cao.

## 20. Revalidation sau remediation

Sau khi sửa, cần kiểm tra lại đúng edge và các đường thay thế.

Quy trình:

1. Ghi nhận remediation change, owner, commit/change ID và thời điểm.
2. Xác minh cấu hình mới đã được triển khai đúng environment.
3. Lấy lại effective permission và trust relationship.
4. Lặp lại positive test để bảo đảm chức năng hợp lệ vẫn hoạt động.
5. Lặp lại negative test để chứng minh caller không đủ quyền bị chặn.
6. Kiểm tra alternate path và direct access.
7. Kiểm tra cache, token, session và policy propagation.
8. Xác minh audit và alert vẫn hoạt động.
9. Cập nhật edge status và path status.
10. Ghi residual risk, assumption và ngày review tiếp theo.

Không đóng path chỉ vì một policy file đã được sửa. Cần xác minh runtime đã nhận policy, resource server đã áp dụng và quyền cũ không còn hiệu lực qua cache/session/token.

## 21. Ví dụ thực tế: xác minh đường từ developer đến deployment identity

Một nhóm phát hiện candidate path: developer có quyền sửa workflow; pipeline chạy với deployment identity; identity có thể assume role triển khai; role có quyền thay đổi production resource.

### 21.1. Chia path thành edge

| Edge | Giả thuyết | Evidence cần có |
|---|---|---|
| E1 | Developer sửa workflow | Repository permission, branch rule, review |
| E2 | Workflow chạy thay đổi | Trigger, runner config, protected environment |
| E3 | Pipeline nhận deployment identity | Workload identity binding, token audience |
| E4 | Identity assume role | Trust policy, effective permission |
| E5 | Role thay đổi production | Action/resource policy, simulator hoặc test |

### 21.2. Cách validation

1. Đọc repository permission và branch protection bằng quyền read-only.
2. Xác minh workflow trigger và liệu pull request từ fork có được cấp secret không.
3. Đọc runner configuration và deployment identity binding.
4. Kiểm tra trust policy có giới hạn repository, branch, environment và audience không.
5. Dùng policy simulator để xác minh action/resource của role.
6. Kiểm tra production approval và người phê duyệt có độc lập không.
7. Nếu cần hành vi runtime, dùng test repository, test identity và test project.

### 21.3. Kết luận mẫu

Giả sử E1 và E3–E5 được xác minh bằng cấu hình authoritative; E2 chưa được chạy vì production workflow nằm ngoài phạm vi test. Kết quả không nên ghi toàn path confirmed. Ghi E1, E3, E4, E5 confirmed; E2 partially validated hoặc inconclusive; path tổng thể potential/partially validated tùy điều kiện còn thiếu. Đề xuất test E2 trong staging hoặc xác minh approval/trigger bằng audit evidence.

Nếu remediation bổ sung independent approval và giới hạn identity theo environment, cần revalidate cả E2 và E3 để chứng minh bước chuyển đã bị cắt.

## 22. Hồ sơ path validation

Một báo cáo validation nên có:

| Trường | Nội dung |
|---|---|
| Validation ID | Định danh đợt xác minh |
| Path ID/version | Attack path và phiên bản graph |
| Scope | Hệ thống, tenant, account, environment và thời gian |
| Starting point | Principal/test identity và quyền ban đầu |
| Target | Resource/hành động đặc quyền |
| Edge results | Trạng thái từng edge và precondition |
| Evidence references | Config, log, simulator, test result và change ID |
| Controls | Preventive, detective, responsive và compensating |
| Confidence | High/medium/low theo tiêu chí |
| Path status | Confirmed, blocked, partially validated, potential, inconclusive |
| Risk | Likelihood, impact, blast radius và residual risk |
| Limitations | Những gì chưa test hoặc không thuộc phạm vi |
| Remediation | Owner, change ID và due date |
| Revalidation | Test cần lặp lại và điều kiện đóng |
| Reviewer | Người thực hiện và người kiểm tra độc lập |

## 23. Quy trình path validation có kiểm soát

1. **Chọn candidate path:** lấy một path có target và starting point rõ.
2. **Xác nhận phạm vi:** kiểm tra system, identity, tenant, environment và quyền test.
3. **Chuẩn hóa graph:** node, edge, precondition, trust boundary và control.
4. **Xây dựng test hypothesis:** viết rõ hành động, điều kiện và kết quả mong đợi.
5. **Thu thập baseline:** config version, effective permission, identity và audit source.
6. **Xác minh read-only:** dùng policy, config, route, membership và simulator.
7. **Chọn test an toàn:** test identity, canary resource, negative test hoặc staging.
8. **Thực hiện edge test:** từng bước một, ghi output và dừng nếu ngoài scope.
9. **Đánh giá control:** xác minh control có thực sự chặn edge hay chỉ phát hiện.
10. **Đánh dấu trạng thái:** confirmed, blocked, partial, potential hoặc inconclusive.
11. **Đánh giá risk:** impact, blast radius, confidence và residual risk.
12. **Báo cáo:** evidence reference, assumption, limitation, owner và remediation.
13. **Revalidate:** kiểm tra sau thay đổi và tìm alternate path.

## 24. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Starting identity được xác định | Principal, role, tenant và environment có evidence |
| Target được định nghĩa | Resource và hành động đặc quyền cụ thể |
| Mỗi edge có precondition | Không có bước chuyển mơ hồ |
| Effective permission được tính | Có inherited/resource policy và condition liên quan |
| Network reachability được kiểm tra | Phân biệt route, authentication và authorization |
| Policy simulator được dùng | Ghi input, policy coverage và giới hạn |
| Positive test | Principal hợp lệ vẫn thực hiện được hành động dự kiến |
| Negative test | Principal không đủ quyền bị chặn và không có side effect |
| Approval control | Người khởi tạo không tự phê duyệt hoặc bypass |
| Token/session state | Expiry, audience, revoke và cache được xem xét |
| Secret path | Dùng canary, không lấy secret thật |
| CI/CD path | Dùng branch/runner/environment thử nghiệm |
| Kubernetes path | Dùng namespace/test node và không tác động cluster production |
| Evidence integrity | Có nguồn, thời điểm, scope và reference |
| Control classification | Phân biệt preventive với detective/response |
| Path status | Không đánh dấu confirmed khi còn edge chưa xác minh |
| Remediation | Có owner, change ID và validation plan |
| Revalidation | Positive/negative test và alternate path được kiểm tra |

Lưu test identity, path ID, edge ID, policy version, request ID, thời điểm và kết quả. Không lưu token, password, private key, secret value hoặc dữ liệu khách hàng thật vào báo cáo.

## 25. Sai lầm thường gặp

- **Đánh đồng discovery với validation:** candidate path chưa chắc khả thi.
- **Chỉ kiểm tra edge cuối:** bỏ qua điều kiện và trust boundary ở các bước trước.
- **Coi simulator là bằng chứng runtime đầy đủ:** simulator chỉ mô hình hóa input và policy được cung cấp.
- **Coi network reachability là authorization:** mở port không đồng nghĩa được phép hành động.
- **Đánh dấu blocked vì có alert:** detective control không ngăn edge.
- **Đánh dấu not tested thành blocked:** thiếu test không phải bằng chứng bị chặn.
- **Không ghi thời điểm và version:** evidence có thể không còn đúng sau policy change.
- **Chỉ dùng screenshot:** thiếu nguồn, scope và khả năng tái lập.
- **Dùng secret thật làm proof:** tạo thêm rủi ro lộ credential.
- **Test trực tiếp trên production không có scope:** có thể gây tác động không mong muốn.
- **Bỏ qua alternate path:** một edge bị cắt không có nghĩa target không còn đường khác.
- **Đóng path sau khi sửa file:** runtime, cache, token và session có thể còn quyền cũ.
- **Không ghi limitation:** người đọc có thể hiểu quá mức kết luận.
- **Không revalidate positive case:** remediation có thể làm hỏng luồng hợp lệ.

## 26. Tự kiểm tra

1. Path validation khác discovery và remediation như thế nào?
2. Một edge cần những precondition và evidence nào?
3. Vì sao phải xác minh từng edge thay vì chỉ kiểm tra target?
4. Confirmed, blocked, partially validated và inconclusive khác nhau ra sao?
5. Evidence nào authoritative và làm thế nào đánh giá freshness?
6. Policy simulator có thể chứng minh điều gì và không thể chứng minh điều gì?
7. Vì sao negative test phải kiểm tra side effect?
8. Làm thế nào phân biệt preventive control với detective control?
9. Khi nào dùng canary resource thay vì secret hoặc dữ liệu thật?
10. Cần làm gì khi một edge không thể test trong production?
11. Làm thế nào đánh giá confidence, blast radius và residual risk?
12. Sau remediation cần revalidate những thành phần nào trước khi đóng path?

Khi trả lời được các câu hỏi này, bạn có thể xác minh một attack path bằng từng edge và precondition, thu thập evidence có nguồn và thời điểm, kiểm thử trong phạm vi an toàn, phân biệt điều đã chứng minh với điều chưa biết và xác nhận remediation thực sự cắt đường đi. Một kết luận path validation tốt phải cho người review biết chính xác điều gì đã được kiểm tra, điều gì chưa được kiểm tra, vì sao kết luận đáng tin và bước nào cần tiếp theo.
