# Emergency access: Truy cập khẩn cấp khi hệ thống phân quyền gặp sự cố

## 1. Emergency access là gì và tại sao cần thiết?

Trong chương **Availability** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **emergency access** (truy cập khẩn cấp, thường gọi là **break-glass access**) là một cơ chế được **chuẩn bị, giới hạn, kiểm soát và giám sát từ trước** để người hoặc dịch vụ được chỉ định thực hiện **một tập hành động tối thiểu cần thiết** khi luồng truy cập thông thường không sử dụng được hoặc khi đang xảy ra sự cố cần xử lý cấp bách.

Ví dụ hệ thống SaaS đang có sự cố nghiêm trọng: dịch vụ đăng nhập tập trung bị gián đoạn trong lúc đội vận hành cần tạm dừng một tác vụ gây rò rỉ dữ liệu. Nếu mọi quyền quản trị đều phụ thuộc vào cùng nhà cung cấp danh tính đang lỗi, đội trực không thể vào công cụ điều khiển. Tuy nhiên, một “cửa hậu cho phép tất cả khi đăng nhập lỗi” sẽ biến sự cố sẵn có thành **lỗ hổng chiếm quyền quản trị**. Emergency access phải giải quyết đồng thời hai yêu cầu:

1. **Availability:** người có trách nhiệm thực sự có đường xử lý một số hành động quan trọng khi các dependency thông thường ngừng hoạt động.
2. **Security:** người không được cấp thẩm quyền vẫn bị chặn; quyền khẩn cấp **không** tự mở rộng thành quyền vĩnh viễn, xuyên tenant hoặc không có dấu vết.

Một tình huống khác là PDP (**Policy Decision Point**) hay kho thuộc tính/ACL không sẵn có. API thông thường không thể xác định người dùng được phép hay không. **Cách xử lý mặc định cho hành động được bảo vệ vẫn là fail closed**; một đường emergency riêng chỉ được phép vận hành nếu đã có **chính sách tiền phê duyệt, danh tính tin cậy, phạm vi hạn chế, khả năng đánh giá độc lập và cơ chế audit/phục hồi được thiết kế**.

**Emergency access không phải “bất kỳ lỗi authorization nào cũng PERMIT”.** Nó là một loại **ủy quyền đặc biệt**, với subject, action, resource, context và điều kiện rủi ro cụ thể; vẫn phải được kiểm tra tại **PEP (Policy Enforcement Point)** ở server.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt emergency access, quyền quản trị thường xuyên, just-in-time (JIT) elevation và các cơ chế failover.
2. Thiết kế threat model, scope, người giám hộ, cơ chế kích hoạt, TTL và thu hồi quyền khẩn cấp.
3. Xác định đường xử lý khi IdP, PDP, policy store, network hoặc audit sink bị lỗi mà không tạo đường fail-open.
4. Ràng buộc cấp quyền khẩn cấp với danh tính, tenant, action, resource, phiên, lý do, thời điểm và nghĩa vụ.
5. Thiết kế audit, giám sát, cảnh báo và hậu kiểm kể cả trong chế độ degraded/offline có giới hạn.
6. Thực hành code, state machine, kiểm thử, diễn tập và đánh giá rủi ro còn lại.

## 2. Emergency access khác những cơ chế liên quan thế nào?

| Cơ chế | Mục đích | Điều kiện sử dụng | Điểm khác biệt chính |
| --- | --- | --- | --- |
| **Routine access** | Quyền nghiệp vụ hằng ngày | Đăng nhập, RBAC/ABAC/ACL thông thường | Không cần cơ chế sự cố đặc biệt |
| **Privileged access management (PAM)** | Kiểm soát truy cập đặc quyền | Quy trình và policy đặc quyền | Có thể hỗ trợ nhưng không đồng nhất với emergency |
| **Just-in-time (JIT) access** | Cấp quyền tạm thời đúng lúc | Request/approval dự kiến | Không nhất thiết đang có sự cố |
| **Break-glass/emergency access** | Khôi phục hoặc bảo vệ hệ thống lúc khẩn cấp | Incident/điều kiện khẩn cấp đã định nghĩa | Phạm vi đặc biệt, giám sát/hậu kiểm nghiêm ngặt |
| **Disaster recovery (DR) access** | Phục hồi hạ tầng/dữ liệu sau thảm họa | Mất site, vùng, database hay dịch vụ | Có thể dùng emergency credentials nhưng thêm phục hồi hạ tầng |
| **Business continuity** | Duy trì nghiệp vụ quan trọng | Chuyển quy trình, vận hành tạm | Không tự cho phép bỏ phân quyền |
| **Fail-open** | Tiếp tục xử lý bất kể đánh giá quyền thất bại | Lỗi PDP/IdP/ACL | Không phải một chiến lược emergency access an toàn |
| **Fail-closed** | Không thực thi khi không thể xác định quyền | Authorization unavailable | Mặc định an toàn, có thể giảm availability |

Ví dụ người quản trị cần mở thêm quyền trong hai giờ để sửa cấu hình vào giờ bảo trì: đó có thể là **JIT elevation bình thường**. Khi IdP mất kết nối và tài khoản vận hành dự phòng đã được chuẩn bị, luồng kích hoạt có thể là **emergency access**. Cả hai cần audit, TTL và least privilege; mức chuẩn bị cho dependency failure của emergency thường cao hơn.

### Không có “superuser mặc định” cho mọi tình huống

Thiết kế “một tài khoản root dùng chung, không MFA, quyền không giới hạn, mật khẩu giữ trong wiki” vừa tạo rủi ro chiếm quyền vừa gây khó quy trách nhiệm. Ngược lại, emergency account có thể là cần thiết ở một số hạ tầng, nhưng phải có biện pháp bù đắp: nguồn định danh tách biệt, custody chặt, xác thực mạnh khi khả thi, giới hạn thao tác, session recording, TTL và rotation sau sử dụng.

## 3. Threat model: Cái gì có thể hỏng hoặc bị lạm dụng?

Emergency access tồn tại vì **availability failure**, nhưng chính nó trở thành một tài sản cực kỳ nhạy cảm. Threat model nên phân tích cả sự cố thực sự và kẻ tấn công cố tình kích hoạt chế độ khẩn cấp.

| Mối đe dọa | Kịch bản | Hậu quả | Kiểm soát |
| --- | --- | --- | --- |
| IdP/SSO outage | Không đăng nhập bằng tài khoản thường | Mất khả năng xử lý incident | Emergency identity path tách dependency |
| PDP/policy outage | Không tính được PERMIT/DENY | Đình trệ hoặc fail-open nếu code sai | Fail closed, emergency policy local đã xác thực |
| Credential theft | Kẻ tấn công lấy emergency key | Leo thang quyền | Vault/HSM, MFA/hardware, monitoring, rotation |
| Fake emergency | Caller tự khai incident=true | Bypass approval | Trusted incident authority/activation |
| Excessive scope | Emergency role có quyền mọi tenant/action | Rò rỉ hoặc phá hủy trên diện rộng | Narrow capability, scoped policy, guardrails |
| Self-approval | Người đề xuất tự cấp emergency access | Vượt separation of duties | Dual control khi khả thi, hậu kiểm độc lập |
| Stale grant | TTL hết hoặc revoke nhưng quyền còn | Truy cập đặc quyền kéo dài | Bounded expiry, revocation checks |
| Audit disabled | Cấp quyền nhưng không lưu hành động | Không truy vết, khó phát hiện lạm dụng | Durable local spool, reconciliation, alert |
| Break-glass as backdoor | Service mặc định bỏ authz khi lỗi | BFLA/cross-tenant | Code path riêng, PEP không fail-open |
| Replay/forgery | Dùng lại approval/token phiên khác | Bypass one-time constraints | Bound grants/nonce/operation, replay checks |
| Availability attack | Kẻ tấn công làm PDP quá tải để mở emergency | Kích hoạt chế độ dễ lạm dụng | Emergency không tự bật từ timeout |
| Policy drift | Bản local emergency policy không còn đúng | Quyết định cũ, vượt scope | Signed/versioned emergency policy, drills |

**Không nhầm “service đang lỗi” với “caller được quyền khẩn cấp”.** Tình trạng sự cố là một điều kiện, không phải nguồn quyền. Người/thiết bị thực hiện emergency action vẫn phải có danh tính được xác minh và grant hợp lệ, gắn context do hệ thống tin cậy.

### Bất biến bảo mật

- Chỉ **principal đã được định danh/ủy quyền trước** hoặc được cấp qua quy trình khẩn cấp có kiểm soát mới có thể sử dụng.
- Quyền khẩn cấp có **action/resource/tenant scope, thời hạn và lý do** rõ ràng.
- **Default deny** vẫn áp dụng với mọi hành động không có emergency grant hợp lệ.
- **Tenant isolation và object ACL** không biến mất vì người gọi có tên role Emergency.
- Nghĩa vụ được định nghĩa (step-up, dual approval, audit) vẫn phải xử lý hoặc có **biện pháp bù đắp đã phê duyệt**.
- Hết hạn, thu hồi hoặc kết thúc sự cố phải loại quyền khỏi đường thực thi theo mức bảo đảm đã cam kết.
- Hệ thống phải biết **ai thực sự thao tác**, không chỉ tài khoản dùng chung.

## 4. Chọn tình huống nào mới được dùng emergency access

Các tình huống cần chuẩn bị có thể khác nhau đáng kể:

| Tình huống | Hành động tối thiểu thường cần | Không nên mặc định |
| --- | --- | --- |
| IdP/SSO ngừng hoạt động | Truy cập bảng điều khiển vận hành dự phòng, khôi phục cấu hình | Cho mọi người đăng nhập bỏ qua danh tính |
| PDP không sẵn có | Điều khiển tối thiểu đã tiền phê duyệt, giữ các API còn lại fail closed | Cho phép mọi request vì không đánh giá được |
| Sai policy làm khóa quản trị | Kích hoạt rollback policy revision qua kênh an toàn | Tự sửa policy trực tiếp không dấu vết |
| Phát hiện dữ liệu đang rò | Tạm ngắt export/webhook hoặc vô hiệu hóa integration | Cấp toàn bộ data-read cho emergency user |
| Region/site outage | Failover/restore từ hạ tầng dự phòng | Dùng dữ liệu replica cũ để cấp quyền nhạy cảm vô hạn |
| Mất quyền vận hành do cấu hình | Khôi phục membership/quyền tối thiểu đã xác minh | Tự cấp GlobalAdmin cho bất kỳ tài khoản support |
| Tenant không truy cập được | Hỗ trợ scoped recovery của tenant được yêu cầu | Support có quyền toàn bộ khách hàng mọi lúc |

### Không phải sự cố nào cũng cần quyền đọc dữ liệu

Khi nghi ngờ xuất dữ liệu trái phép, hành động an toàn thường là **tạm khóa một luồng export hoặc thu hồi token**, không phải mở quyền đọc tất cả báo cáo. Emergency capability nên ưu tiên **containment và recovery operations** có thể xác minh, chẳng hạn:

~~~text
ALLOW emergency:pause-export for tenant=A, incident=INC-42
ALLOW emergency:disable-integration for integration=IG-7
ALLOW emergency:rollback-policy for approved revision pair
DENY  emergency:download-all-customer-data
DENY  emergency:grant-unbounded-platform-admin
~~~

Danh sách là ví dụ thiết kế, không phải policy tự áp dụng. Những quyền thực sự cần thiết phụ thuộc sản phẩm và kế hoạch ứng phó sự cố đã được phê duyệt.

## 5. Phân loại đường emergency theo độ độc lập dependency

Một kiến trúc không thể dựa toàn bộ vào hệ thống đã được giả định là đang hỏng.

~~~mermaid
flowchart TD
    U[Emergency operator] --> E[Independent emergency authentication]
    E --> G[Emergency authorization gateway / PEP]
    G --> P[Trusted pre-provisioned emergency policy]
    G --> S[Scoped emergency controls]
    S --> T[Containment / recovery target]
    G --> L[Durable emergency audit / offline spool]
    L --> R[Central audit reconciliation on recovery]
    N[Normal IdP / PDP] -. Could be unavailable .-> G
~~~

Các chiến lược có thể chọn:

**A. Đường dự phòng vẫn có kết nối:** Dùng identity provider hoặc PDP ở vùng/cluster khác, với cơ chế failover và chính sách tương đương. Phù hợp khi hạ tầng có thể failover nhanh; phải tránh dùng replica permission quá cũ.

**B. Đường điều khiển tách biệt (out-of-band):** Một control plane khẩn cấp có authentication và authorization riêng, chỉ có vài action vận hành. Phù hợp khi control plane chính có nguy cơ mất hoàn toàn. Phải cô lập quyền hạ tầng, chống lạm dụng và bảo vệ kênh điều khiển.

**C. Credential/capability dự phòng đã chuẩn bị:** Tài khoản hoặc khóa khẩn cấp được lưu bảo mật, chỉ giải phóng qua custody/quorum đã định nghĩa. Cần giới hạn quyền, TTL và rotation; phải có biện pháp khác nếu vault/phê duyệt trực tuyến cũng mất.

**D. Local signed emergency policy:** Một PEP dự phòng đánh giá theo rule/version tiền phê duyệt mà không phải gọi PDP chính. Chỉ phù hợp khi có trust anchor và dữ liệu cần thiết đáng tin, cùng thời hạn/scope hữu hạn. Nếu policy hoặc role thực tế phụ thuộc thuộc tính không có tại chỗ, không thể suy ra PERMIT từ thiếu dữ liệu.

Không nhất thiết dùng cả bốn. Mỗi lựa chọn phải được đánh giá theo **single point of failure**, khả năng kiểm soát quyền, tính nhất quán, audit và độ phức tạp vận hành.

### Independence matrix

| Thành phần | Nếu hỏng | Điều cần có ở đường khẩn cấp |
| --- | --- | --- |
| SSO/IdP chính | Không thể đăng nhập thường | Identity proof độc lập và bảo vệ tương đương |
| PDP chính | Không đánh giá policy thường | Tập emergency actions được định nghĩa cục bộ hoặc PDP dự phòng |
| Directory/ACL | Không có attributes | Không phụ thuộc vào claims không kiểm chứng; scope preauthorized |
| Network/region | Không truy cập control plane chính | OOB network/secondary region theo khả năng |
| Central audit sink | Không ingest được sự kiện | Local append-only/durable queue nếu được policy cho phép |
| Vault/KMS | Không lấy được credential/key | Custody/quorum dự phòng đã thiết kế, hạn chế quyền |
| Revocation authority | Không biết grant hiện hành | Chỉ dùng quyền có validUntil ngắn theo risk đã duyệt; không tuyên bố revoke tức thời |

**Độc lập tuyệt đối khó đạt.** Phải tài liệu hóa dependency nào vẫn tồn tại và chế độ xử lý nếu cả nguồn chính lẫn nguồn dự phòng hỏng; trong trường hợp không thể xác minh danh tính/thẩm quyền đáng tin, không có cơ sở cho PERMIT.

## 6. Thiết kế emergency principal và quyền theo phạm vi

Không nên dùng chung một role **EmergencyAdmin = allow all**. Thay vào đó dùng mô hình:

~~~text
subject:
  operatorId / service identity / custody identity
action:
  emergency:pause-export | emergency:restore-policy | ...
resource:
  incident-bound tenant, system, integration, policy revision
context:
  incidentId, activation window, approved scope,
  assurance level, origin/environment, emergency policy version
~~~

Một quyền cấp:

~~~yaml
grantId: eg-104
incidentId: INC-42
subjectId: operator-7
tenantScope: tenant-a
actions:
  - emergency:pause-export
  - emergency:resume-export
resources:
  - export-service:tenant-a
validFrom: 2026-11-28T09:00:00Z
validUntil: 2026-11-28T10:00:00Z
approvedBy:
  - oncall-security-2
  - incident-commander-4
reasonCode: ACTIVE_DATA_EXFILTRATION_CONTAINMENT
policyRevision: emergency-policy-v7
~~~

Đây là **dữ liệu minh họa**, không phải một grant phát hành thật. Trong production, danh sách approvers/validUntil do nguồn tin cậy xác nhận; client không được gửi object YAML rồi tự được cấp quyền.

### Scope nên có các chiều nào?

| Chiều | Ví dụ | Nguy cơ khi bỏ |
| --- | --- | --- |
| Actor/credential | operator-7, hardware-bound key | Không quy trách nhiệm |
| Action | pause-export, rollback-policy | Một grant phục hồi thành quyền đọc dữ liệu |
| Tenant/environment | tenant A, production | Emergency trong A tác động B hoặc staging/prod lẫn nhau |
| Resource | export service A, revision 42 | Quyền lan tới mọi tài nguyên |
| Incident/purpose | INC-42, containment | Dùng quyền khẩn cấp cho công việc thường |
| Start/end | Một cửa sổ ngắn có expiry cứng | Quyền sống mãi |
| Assurance | Device/hardware MFA hoặc custodians | Kẻ biết mật khẩu dễ dùng |
| Risk/approval | Quorum và risk tier | Tự kích hoạt không độc lập |
| Policy version | emergency-policy-v7 | Không biết rule nào đã cấp quyền |

**Không được dùng TTL dài để “phòng khi cần”.** Thời hạn nên vừa đủ mục tiêu, yêu cầu gia hạn có ghi lý do và xét lại thẩm quyền. Grant quá hạn phải được từ chối ngay theo clock/consistency policy của đường emergency.

## 7. Strong authentication, custody và dual control

Đường truy cập khẩn cấp cần **tính sẵn có lẫn khả năng chống giả mạo**. Nếu nó dùng chung phụ thuộc với IdP đã lỗi, không giúp khôi phục. Nếu bảo vệ yếu hơn rất nhiều, nó có thể thành đường tấn công ưu tiên của kẻ xấu.

### Những cơ chế có thể phối hợp

- **Dedicated emergency identities:** Định danh riêng, không dùng tài khoản cá nhân thường để tránh lệ thuộc role/SSO chính.
- **Phishing-resistant MFA/hardware credentials** nếu hạ tầng cho phép và có phương án khi một thiết bị/custodian không khả dụng.
- **Credential vault có dual control:** Hai người độc lập tham gia giải phóng secret/credential khi chính sách yêu cầu.
- **HSM/KMS hoặc key custody tách biệt:** Với thiết kế có chữ ký offline, khóa chỉ được sử dụng trong phần cứng/nguồn tin cậy.
- **Session recording/command logging:** Giúp điều tra, có kiểm soát dữ liệu nhạy cảm.
- **Network restrictions:** Giới hạn qua OOB management plane hoặc bastion có kiểm soát, nhưng không coi địa chỉ IP là authentication.
- **Personnel readiness:** Nhiều custodian được huấn luyện, có dự phòng ngày nghỉ/mất liên lạc; không chỉ một người nắm mật khẩu.

### Hai người duyệt khi đang có incident

Quy định “hai người duyệt” tăng an toàn nhưng có thể làm mất availability nếu cả hai phụ thuộc cùng điện thoại/IdP đang hỏng. Một thiết kế tốt xác định **quorum khả thi khi suy giảm**, danh sách người thay thế, cơ chế xác thực độc lập, thời hạn và audit/hậu kiểm.

Đối với **thao tác containment không phá hủy**, có thể cân nhắc một operator đủ thẩm quyền với cảnh báo/hậu kiểm ngay sau đó theo policy. Đối với **thao tác không thể hoàn tác hoặc mở rộng quyền dữ liệu**, có thể vẫn cần quorum mạnh hoặc không cho phép trong chế độ emergency. Đây là lựa chọn rủi ro do tổ chức phê duyệt, không phải quy tắc chung.

### Không dùng shared credential mà không có quy trách nhiệm

Nếu kỹ thuật bắt buộc dùng một tài khoản hạ tầng chung, hệ thống custody cần ghi **ai đã nhận quyền truy cập**, session ID, thiết bị, thời hạn và từng command/action; sau sự cố phải rotation/thu hồi phù hợp. Không chỉ lưu “root đăng nhập” rồi không thể xác định nhân sự thực hiện.

## 8. Quy trình kích hoạt: Sự cố phải là điều kiện được xác minh

Một mẫu kích hoạt:

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> REQUESTED: Operator khai báo incident và scope
    REQUESTED --> CHALLENGED: Xác minh identity/assurance
    CHALLENGED --> APPROVED: Đủ authority/quorum
    CHALLENGED --> REJECTED: Không hợp lệ
    APPROVED --> ACTIVE: Phát hành capability thời hạn ngắn
    ACTIVE --> EXPIRED: Hết hạn
    ACTIVE --> REVOKED: Thu hồi sớm
    ACTIVE --> COMPLETED: Containment/recovery kết thúc
    COMPLETED --> REVIEWED: Reconcile audit + hậu kiểm
    EXPIRED --> REVIEWED
    REVOKED --> REVIEWED
    REJECTED --> [*]
    REVIEWED --> [*]
~~~

**PREPARED** nghĩa là đường emergency đã được cấu hình/diễn tập trước. Không tạo quyền root mới trong lúc hệ thống danh tính đang sập nếu không có nguồn thẩm quyền độc lập để kiểm chứng.

### Luồng hoạt động

1. Xác định incident hoặc điều kiện đã được thiết kế để kích hoạt; ghi incident ID và lý do.
2. Operator yêu cầu **action/resource/tenant scope tối thiểu**, nêu mục tiêu và mốc thời gian.
3. Dịch vụ emergency xác thực operator bằng cơ chế khả dụng độc lập với dependency chính đang lỗi.
4. Kiểm tra thẩm quyền, SoD/quorum hoặc quy trình ngoại lệ tiền phê duyệt.
5. Cấp **capability/grant không thể mở rộng tùy ý**, giới hạn thời hạn và ràng buộc incident.
6. PEP khẩn cấp xác minh capability, tenant, target, action và validity cho **mỗi lệnh**.
7. Ghi audit bền vững và gửi cảnh báo; nếu sink trung tâm lỗi, dùng cơ chế offline spool đã thiết kế.
8. Khi sự cố kết thúc, revoke/expire, đóng session, rotate credentials nếu cần và thực hiện hậu kiểm.

### Không tự kích hoạt vì lỗi PDP

Một mẫu nguy hiểm:

~~~typescript
// Không an toàn: mọi caller tự được cấp quyền khi PDP lỗi.
try {
  return await pdp.evaluate(request);
} catch {
  return { kind: "PERMIT" };
}
~~~

Mẫu đúng phải tách **normal authorization failure** và **emergency authorization path**. Khi PDP lỗi, request thường không được phép thực thi. Chỉ request **đã được xác thực bằng emergency identity và mang grant hợp lệ** mới được đánh giá bằng policy khẩn cấp cho tập action cho phép.

## 9. Kiểm soát ranh giới PEP/PDP khi chế độ khẩn cấp

Một cơ chế emergency access tốt không thay đổi cờ **authorizationDisabled=true** cho toàn server. Nó có **entry point hoặc policy domain riêng**, được thực thi ở backend:

~~~mermaid
flowchart TD
    A[Incoming operation] --> B{Emergency endpoint/action?}
    B -- No --> C[Normal PEP -> normal PDP]
    C --> D{Valid normal Permit?}
    D -- Yes --> E[Execute normal scoped action]
    D -- No/Unavailable --> F[Fail closed]
    B -- Yes --> G[Verify emergency identity and signed grant]
    G --> H{Incident, TTL, tenant, action, resource valid?}
    H -- No/Unknown --> F
    H -- Yes --> I[Emergency policy PEP: mandatory guardrails]
    I --> J{Approval/obligations/audit satisfied?}
    J -- No --> F
    J -- Yes --> K[Execute narrowly scoped recovery action]
    K --> L[Durable outcome audit + reconciliation]
~~~

**Một session khẩn cấp không biến mọi endpoint thông thường thành endpoint khẩn cấp.** Ví dụ người có emergency:pause-export chưa chắc có report:read, report:export hay user:grant-role. Nếu API dùng chung một bearer token, token vẫn phải mang audience/action/scope rõ, và từng PEP phải kiểm tra đúng action.

### Mandatory guardrails

Ngay trong chế độ emergency, những điều kiện sau không được bị một Permit tùy tiện ghi đè:

- Phân biệt **tenant quản trị** và **tenant tài nguyên**; ngoại lệ cross-tenant phải được cấp riêng.
- Không cho phép cập nhật policy, role grants hoặc key material ngoài action được phê duyệt.
- Kiểm tra target resource từ nguồn tin cậy, không sử dụng owner/tenant do client tự khai.
- Xác minh strong authentication/capability provenance và hạn dùng.
- Scope dữ liệu và nghĩa vụ audit không biến mất.
- Nếu không biết grant hợp lệ hay không, **không chấp nhận** chỉ vì incident đang active.

Các action containment như tạm ngắt service có thể được thiết kế thành **control plane nhỏ**, giảm phụ thuộc đọc nhiều thuộc tính động. Tuy nhiên phạm vi của chúng phải được giới hạn trước, không phải một PDP thu nhỏ với quyền tùy ý.

## 10. Policy-as-code cho emergency access

Để tránh việc điều hành ứng biến dựa trên trí nhớ, tổ chức nên định nghĩa **emergency policy** bằng cấu trúc có thể kiểm thử, version hóa và phê duyệt. Policy này phải mô tả **hành động được phép**, **điều kiện kích hoạt**, **nghĩa vụ**, **giới hạn không được ghi đè** và **cách kết thúc quyền**.

Ví dụ một DSL/YAML **minh họa**, không phải cú pháp của một engine cụ thể:

~~~yaml
policyId: emergency-operations
policyVersion: emergency-v7
defaultDecision: DENY
approvedEnvironment: production
identityIssuers:
  - verified-emergency-identity-authority
requirements:
  - verifySignedCapability
  - validateAudienceAndIssuer
  - validateIncidentBinding
  - validateExpiryAndNotBefore
  - verifyOperatorIsAllowedByEmergencyRoster
  - enforceTenantAndResourceScope
  - recordDurableAuditOrBlock
rules:
  - id: pause-tenant-export
    action: emergency:pause-export
    resourceType: tenant-export-controller
    effect: PERMIT
    conditions:
      incidentType: data-exposure
      operatorAssurance: strong
      maxGrantAgeMinutes: 60
    obligations:
      - emitHighPriorityAlert
      - appendEmergencyAudit
  - id: rollback-policy
    action: emergency:rollback-policy
    resourceType: policy-binding
    effect: PERMIT
    conditions:
      incidentType: authorization-outage
      approvedRollbackTarget: true
      requiresIndependentApproval: true
    obligations:
      - verifyArtifactDigest
      - appendEmergencyAudit
      - schedulePostIncidentReview
~~~

Mỗi **condition** phải được gắn với nguồn tin cậy. Ví dụ **operatorAssurance** do cơ chế xác thực khẩn cấp kiểm tra, không lấy từ request body; **approvedRollbackTarget** được chứng minh bằng artifact digest và danh sách target đã được ủy quyền, không do client gửi một boolean.

### Quy tắc để policy khẩn cấp có giá trị

1. Có **version/artifact digest**, được review và publish theo quy trình có authority tách biệt.
2. Áp dụng **default deny** cả khi không có rule match hoặc rule trả UNKNOWN.
3. Có **action vocabulary nhỏ**, tránh các wildcard như admin:* hoặc resource:* không được kiểm soát.
4. Hạn chế **tenant/resource scope** và policy combination; local rule không được tự ghi đè mandatory guardrail.
5. Biết rõ cách xử lý **INDETERMINATE**, mất audit, lỗi clock, lỗi đọc capability và revoke không khả dụng.
6. Có test tương đương giữa bản policy đang hoạt động và bản dùng dự phòng, trong giới hạn semantics được định nghĩa.
7. Bản local có **hạn hiệu lực hoặc checkpoint đáng tin**; không sử dụng mãi một policy đã bị supersede.

**Không được tự nạp policy chưa xác thực nguồn** từ một file do operator vừa upload vào đường emergency. Quyền sửa emergency policy phải có SoD, provenance và kiểm thử tối thiểu, vì người sửa policy có thể thay đổi toàn bộ quyền khẩn cấp.

## 11. Khi IdP, PDP hoặc policy store không sẵn có

Ba lỗi này không tương đương:

### 11.1. IdP/SSO outage

Khi không thể xác thực người dùng thường, **không suy rằng mọi request thiếu token là emergency request**. Cần đường đăng nhập khẩn cấp với identity/trust anchor riêng đã được provision trước, có kiểm soát trên thiết bị, issuer, challenge, expiry và quyền được cấp.

Ví dụ một control plane OOB có danh sách emergency operator và hardware-backed credential được quản lý riêng. Người này chỉ có thể gửi một số lệnh containment; việc vào control plane không cấp quyền đọc dữ liệu khách hàng thông thường.

### 11.2. PDP outage

Nếu PDP thường mất khả dụng nhưng IdP còn hoạt động, PEP thông thường có thể trả lỗi authorization unavailable và **không thực thi**. Đường khẩn cấp có thể dùng **emergency policy precompiled/signed** được kiểm chứng bằng key/trust anchor cục bộ cho một tập lệnh hạn chế.

Không dùng một cached PERMIT của luồng thường làm **emergency authorization** vì nó có thể thuộc tenant, action, policy version hoặc session khác. Các cached decisions vẫn phải tuân thủ semantics revoke/freshness của chúng.

### 11.3. Policy store hoặc attribute store outage

Nếu không tải được ACL, role, relationship hay classification, luồng thường không được mặc định coi thuộc tính thiếu là điều kiện cho phép. Đường khẩn cấp nên **giảm tập dependency** bằng cách chỉ hỗ trợ những hành động không cần dữ liệu đó hoặc dùng bằng chứng đã cấp trước có scope, validity và provenance.

**Một local snapshot không phải luôn còn hiện hành.** Nếu policy yêu cầu revoke tức thì, snapshot cũ không thể chứng minh điều đó khi nguồn revocation mất. Có thể lựa chọn **không cung cấp action nhạy cảm** trong giai đoạn mất liên lạc, và chỉ cho containment có mức rủi ro được duyệt.

### Bảng xử lý

| Sự cố | Request thông thường | Emergency request có grant hợp lệ | Khi cả nguồn khẩn cấp không xác minh được |
| --- | --- | --- | --- |
| IdP chính lỗi | Không cho người chưa xác thực thực thi | Xác thực bằng identity path độc lập | Từ chối |
| PDP chính lỗi | Fail closed với action được bảo vệ | Evaluate bằng emergency policy còn hợp lệ | Từ chối |
| ACL/role authority lỗi | Không tự PERMIT khi thiếu thuộc tính | Chỉ action không phụ thuộc thuộc tính thiếu, theo policy | Từ chối |
| Central audit lỗi | Hành động theo durability policy, không im lặng bỏ audit | Local durable spool nếu được phép và đủ điều kiện | Block action cần durable audit |
| Clock/revocation authority lỗi | Không khẳng định grant chưa hết hạn | Chỉ làm theo offline validity contract rất hạn chế | Từ chối khi không chứng minh validity |

### “No access” có thể là một kết quả availability có chủ đích

Một số thao tác như xuất toàn bộ dữ liệu, cấp admin xuyên tenant hoặc thay root policy **không cần thiết để khôi phục tức thời** và không được phép trong mode degraded. An toàn có thể đòi hỏi tạm dừng những thao tác đó, đồng thời vẫn cho thực hiện các lệnh containment ít quyền đã phê duyệt.

## 12. Offline capability và giới hạn không thể bỏ qua

Trong môi trường cô lập hoặc mất kết nối, một số hệ thống sử dụng **capability đã phát hành trước**, có chữ ký mà PEP dự phòng có thể xác minh cục bộ.

Một capability khái niệm:

~~~json
{
  "type": "emergency-capability",
  "issuer": "emergency-authority",
  "audience": "emergency-control-plane",
  "subjectId": "operator-7",
  "incidentId": "INC-42",
  "tenantId": "tenant-a",
  "actions": ["emergency:pause-export"],
  "resourceIds": ["export-controller-tenant-a"],
  "policyRevision": "emergency-v7",
  "notBefore": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T10:00:00Z",
  "capabilityId": "cap-104",
  "assuranceBinding": "verified-operator-session"
}
~~~

Đây là nội dung payload **chưa bao gồm chữ ký**, chỉ để học khái niệm. Một bản triển khai thực tế phải dùng định dạng/token library được kiểm thử, xác minh **signature, issuer, audience, key ID/rotation, not-before, expiry, subject binding, tenant, action, resource, incident và policy version**. Tránh tự triển khai phép ký/mã hóa.

### Offline verification làm được và không làm được gì?

**Có thể chứng minh**, nếu có trusted keys/clock: token xuất phát từ issuer được tin, chưa quá hạn theo thông tin cục bộ và scope ghi trong token tương ứng request.

**Không tự chứng minh được**: operator chưa bị vô hiệu sau lúc phát hành; grant chưa bị thu hồi tại authority trong lúc mất kết nối; incident còn active trên hệ thống trung tâm; resource state/ACL hiện hành không đổi.

Vì vậy, một token offline chỉ phù hợp khi **cửa sổ revoke không quan sát được đã được chấp nhận trong threat model**, TTL thực sự ngắn, action rất hẹp, và có quy trình containment/reconciliation. Với action bắt buộc immediate revoke, nếu không có kênh revocation còn sống, **phải từ chối**.

### Replay và binding

- Một capability chỉ cho **emergency:pause-export** không cho **emergency:resume-export** trừ khi cả hai được cấp.
- Capability dành cho tenant A không được dùng tại tenant B.
- Token gắn session/thiết bị nếu thiết kế hỗ trợ; đánh cắp token không nên đủ để người khác dùng.
- Với lệnh **one-time/không thể hoàn tác**, ràng buộc operationId/nonce và lưu trạng thái consumed theo storage còn hoạt động.
- Với lệnh có thể gọi nhiều lần, dùng idempotency key và audit mỗi lần thay vì mặc định “token dùng một lần”.
- Chống replay xuyên môi trường bằng **audience** và environment binding; không để token staging có tác dụng production.

Không có persistent state đáng tin thì không thể chứng minh một capability one-time chưa được tiêu thụ sau restart/offline sync. Nếu yêu cầu chống replay tuyệt đối, hành động đó cần bị chặn cho tới khi có state phù hợp.

## 13. Audit khi hệ thống trung tâm bị suy giảm

Emergency access có thể cần hoạt động **đúng lúc hệ thống log/audit trung tâm đang lỗi**. Không thể giải quyết bằng cách ghi “audit sau” mà không bảo đảm sự kiện tồn tại ở đâu.

Một sự kiện cần ghi:

~~~json
{
  "eventType": "EMERGENCY_ACTION_ATTEMPTED",
  "eventId": "evt-em-9001",
  "incidentId": "INC-42",
  "operationId": "op-pause-export-41",
  "actorId": "operator-7",
  "credentialOrSessionRef": "em-session-21",
  "tenantId": "tenant-a",
  "action": "emergency:pause-export",
  "resourceType": "tenant-export-controller",
  "resourceId": "export-controller-tenant-a",
  "capabilityId": "cap-104",
  "policyVersion": "emergency-v7",
  "decision": "PERMIT",
  "decisionSource": "EMERGENCY_POLICY",
  "occurredAt": "2026-11-28T09:12:00Z",
  "outcome": "REQUEST_ACCEPTED"
}
~~~

Để biết lệnh có thực sự tác động, cần thêm event **EMERGENCY_ACTION_COMMITTED/FAILED** hoặc trường outcome được cập nhật bằng sự kiện mới. **PERMIT và REQUEST_ACCEPTED không chứng minh pause đã hoàn tất**.

### Local durable spool / transactional outbox

Khi central audit sink mất kết nối:

1. Ghi audit event vào **local durable append-only storage/outbox** trước khi xác nhận hoàn tất, nếu chính sách yêu cầu.
2. Dùng eventId/operationId để xử lý retry **idempotent**.
3. Bảo vệ quyền ghi/đọc, chống sửa/xóa, mã hóa dữ liệu nhạy cảm và quản lý retention.
4. Theo dõi sức chứa, độ trễ, disk failure; không để spool đầy rồi silently drop records.
5. Khi kết nối phục hồi, **reconcile** audit events vào kho trung tâm, phát hiện thiếu/trùng/lệch thứ tự và đối chiếu outcome nghiệp vụ.
6. Lưu evidence về thời điểm ingest và thời điểm xảy ra sự kiện; clock offline có thể sai, cần reconciliation.

~~~mermaid
sequenceDiagram
    participant O as Emergency operator
    participant G as Emergency PEP
    participant S as Durable local spool
    participant T as Recovery target
    participant C as Central audit

    O->>G: Signed scoped emergency request
    G->>G: Verify identity, grant, policy, obligations
    G->>S: Append authorized-operation intent
    S-->>G: Durable acknowledgement
    G->>T: Execute permitted scoped control
    T-->>G: Outcome
    G->>S: Append outcome event
    Note over C: Central collector may be unavailable
    S-->>C: Reconcile events after recovery
~~~

**Lưu ý tính nguyên tử:** Với target ở một service khác, việc ghi local audit rồi gọi target **không phải transaction chung**. Nếu crash giữa hai bước, phải dùng operationId và reconcile trạng thái thực tế. Không được ghi event COMMITTED chỉ dựa trên intent; không dùng “audit đã ghi” để kết luận action chắc chắn đã xảy ra.

### Nếu spool cũng lỗi?

Với thao tác mà policy bắt buộc **durable audit**, nếu không thể ghi an toàn, PEP phải **chặn**. Với một số hoạt động containment có thể mang tính cứu hệ thống, tổ chức có thể **tiền phê duyệt một ngoại lệ cụ thể** với biện pháp bù đắp (nhân chứng độc lập, hệ thống ghi dự phòng, phiên kiểm soát, hậu kiểm), nhưng không được ngầm tự cho phép ở catch block khi audit lỗi.

### Không lộ bí mật trong emergency audit

Không ghi raw bearer token, mật khẩu emergency, private key, OTP, payload báo cáo khách hàng hoặc secrets vào log. Tham chiếu capability/session thay vì token gốc; kiểm soát quyền đọc audit xuyên tenant và ẩn thông tin vận hành nhạy cảm trong dashboard công khai.

## 14. Hết hạn, thu hồi và đóng emergency access

Một emergency grant **phải tự mất hiệu lực**, không chờ nhân viên nhớ tắt.

### Biện pháp

- **Hard expiry:** PEP kiểm tra validUntil cho từng lệnh, không dùng sliding TTL tự gia hạn dựa trên hoạt động.
- **Incident binding:** Kết thúc incident thì revoke/disable các grant liên quan sớm hơn TTL nếu authority còn liên lạc.
- **Explicit revocation:** Thu hồi capability/key/session qua kênh còn sống, có version/denylist nếu thiết kế yêu cầu.
- **Rotation:** Rotate credential/password/keys sau sử dụng hoặc khi nghi compromise theo runbook; tránh vô hiệu đồng loạt mọi đường recovery trước khi kiểm chứng thay thế.
- **Least-active duration:** Chỉ bật control plane/feature cần thiết, trở lại trạng thái đóng ngay khi khôi phục.
- **Post-incident attestation:** Xác nhận không còn active grant, session/credential tồn dư hoặc rule emergency mở rộng.

### Những giới hạn cần hiểu

Nếu token đã phát hành có chữ ký và PEP chỉ kiểm tra offline, **không thể thực thi revocation tức thời mà không có kênh trạng thái/revocation còn hoạt động**. Hard expiry hạn chế thời gian ảnh hưởng, nhưng không giải quyết toàn bộ cửa sổ sau revoke. Không được tuyên bố “revoke ngay lập tức” khi kiến trúc thực tế không hỗ trợ.

### Revoke giữa lúc hành động đang thực hiện

Ví dụ một emergency operator được phép rollback policy, nhưng grant bị thu hồi sau bước kiểm tra và trước commit. Đây là **TOCTOU (time-of-check to time-of-use)** trong authorization. Với action rủi ro cao, cần **commit-time authorization/version check** hoặc một protocol có tính nhất quán tương ứng. Nếu offline không thể xác minh revision/revocation theo chính sách bắt buộc, không thực thi action đó.

### Cleanup checklist sau incident

~~~text
1. Revoke hoặc chờ expiry được kiểm chứng mọi emergency grants.
2. Đóng active emergency sessions.
3. Rotate exposed/shared credentials và xác nhận backup custody.
4. Verify emergency policy trở về trạng thái pre-incident.
5. Reconcile local audit, action outcomes và alert delivery.
6. Review tenant/resource/action scope đã sử dụng.
7. Confirm production authorization path hoạt động bình thường.
8. Cập nhật runbook, risk register, tests và training.
~~~

Các bước nên được ghi nhận thành sự kiện vận hành. Việc “incident closed” trên ticket không tự chứng minh token hoặc service account đã mất quyền.

## 15. Availability engineering: RTO, RPO và emergency access

Hai đại lượng thường được dùng trong kế hoạch phục hồi:

- **RTO (Recovery Time Objective):** Mục tiêu thời gian khôi phục chức năng/dịch vụ trong phạm vi quy định.
- **RPO (Recovery Point Objective):** Mục tiêu độ mất dữ liệu có thể chấp nhận khi phục hồi. Với authorization, cần nói rõ dữ liệu nào: policy revisions, grants, audit events hoặc resource state.

**Không nhầm RPO với độ trễ thu hồi quyền.** Một backup chứa grants từ 30 phút trước có thể đáp ứng RPO dữ liệu nghiệp vụ nhưng tạo lại quyền đã bị thu hồi trong 30 phút đó. Khôi phục authorization store phải có **reconciliation/invalidation** của policy, ACL, revocations và phiên đang hoạt động.

### Các mục tiêu có thể đo

| Metric | Định nghĩa cần thống nhất |
| --- | --- |
| Emergency route availability | Tỷ lệ thử nghiệm/sự cố thực mà đường khẩn cấp dùng được |
| Time to verified operator access | Từ thời điểm kích hoạt đến khi hoàn tất identity/authority check |
| Time to scoped containment | Từ incident declaration đến lệnh containment đã xác nhận outcome |
| Emergency action deny rate | Các yêu cầu bị chặn đúng hoặc lỗi sai cần phân loại |
| Grant expiry/revocation lag | Khoảng thời gian grant vẫn có thể được dùng sau thời điểm cần hết hiệu lực |
| Audit durability rate | Tỷ lệ event được ghi bền vững trước thời điểm yêu cầu |
| Offline audit backlog age | Thời gian từ event xảy ra đến khi reconcile vào kho trung tâm |
| Policy/credential readiness | Phiên bản local policy, keys và roster đã được diễn tập/xác minh |
| Drill success rate | Tỷ lệ kịch bản phục hồi hoàn tất mà vẫn giữ bất biến bảo mật |

Những mục tiêu SLO phải được tổ chức định nghĩa theo hành động và rủi ro; **không có một TTL hoặc RTO mặc định an toàn** cho mọi hệ thống.

### Availability không chỉ là “gọi được endpoint”

Một emergency route trả HTTP 200 nhưng không thực sự pause export là thất bại. Một đường dự phòng có thể thực thi nhưng không truy được actor/audit hoặc chạm tenant khác cũng là thất bại. Cần đo **outcome, scope, durability và quyền** cùng với latency/availability.

### Single point of failure

Khi thiết kế, liệt kê những thành phần dùng chung với luồng bình thường: DNS, TLS CA/trust anchor, KMS, network, clock, storage, deployment, operator laptop, IAM policy. Nếu cả normal và emergency flow phụ thuộc cùng một KMS đang lỗi, emergency có thể chỉ “tồn tại trên sơ đồ”. Đồng thời, tạo hệ thống độc lập quá mức làm tăng công bảo trì và policy drift; cần cân bằng với diễn tập và kiểm chứng.

## 16. Ví dụ TypeScript: PEP khẩn cấp riêng và fail closed

Mã sau mô tả **hợp đồng backend**, không phải thư viện production. Nó giả định có emergencyIdentity, emergencyPolicyStore, capabilityVerifier và durableAuditStore được xây dựng/kiểm thử với trust anchor phù hợp. Hệ thống hiện thực phải kiểm soát concurrency, persistence, transaction, idempotency và revocation theo risk policy.

~~~typescript
type EmergencyPrincipal = {
  operatorId: string;
  emergencySessionId: string;
  assurance: "strong";
};

type EmergencyCommand = {
  action: "emergency:pause-export" |
          "emergency:rollback-policy";
  tenantId: string;
  resourceId: string;
  incidentId: string;
  operationId: string;
};

type EmergencyCapability = {
  capabilityId: string;
  operatorId: string;
  audience: string;
  issuer: string;
  incidentId: string;
  tenantId: string;
  allowedActions: readonly string[];
  allowedResourceIds: readonly string[];
  policyVersion: string;
  notBeforeEpochMs: number;
  expiresAtEpochMs: number;
};

type EmergencyDecision =
  | {
      kind: "PERMIT";
      grantId: string;
      operatorId: string;
      emergencySessionId: string;
      policyVersion: string;
      obligations: readonly string[];
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function authorizeEmergencyCommand(
  verifiedRequest: unknown,
  command: EmergencyCommand,
  signedCapability: string
): Promise<EmergencyDecision> {
  // Không dùng lỗi normal PDP để nâng người dùng thường
  // thành emergency principal.
  let actor: EmergencyPrincipal;
  try {
    actor = await emergencyIdentity.verifyIndependentSession(
      verifiedRequest
    );
  } catch {
    return { kind: "DENY", reasonCode: "EMERGENCY_IDENTITY_INVALID" };
  }

  // Thư viện phải kiểm tra signature/issuer/audience/key validity.
  const capabilityResult =
    await emergencyCapabilityVerifier.verify(signedCapability);
  if (capabilityResult.status !== "VALID") {
    return { kind: "DENY", reasonCode: "CAPABILITY_INVALID" };
  }
  const grant: EmergencyCapability = capabilityResult.value;

  // Đồng hồ dùng để kiểm tra expiry phải đáp ứng clock policy.
  const now = trustedClock.epochMilliseconds();
  if (
    now < grant.notBeforeEpochMs ||
    now >= grant.expiresAtEpochMs ||
    grant.operatorId !== actor.operatorId ||
    grant.audience !== "emergency-control-plane" ||
    grant.tenantId !== command.tenantId ||
    grant.incidentId !== command.incidentId ||
    !grant.allowedActions.includes(command.action) ||
    !grant.allowedResourceIds.includes(command.resourceId)
  ) {
    return { kind: "DENY", reasonCode: "EMERGENCY_SCOPE_MISMATCH" };
  }

  // Không nhận target tenant/resource từ body như authority.
  const resource = await emergencyTargets.resolveTrustedTarget({
    tenantId: command.tenantId,
    resourceId: command.resourceId,
    action: command.action
  });
  if (!resource || !resource.isInAuthorizedScope(grant)) {
    return { kind: "DENY", reasonCode: "TARGET_NOT_AUTHORIZED" };
  }

  // Cục bộ chỉ chấp nhận policy preapproved còn hiệu lực.
  const policy = await emergencyPolicyStore.loadVerified(
    grant.policyVersion
  );
  if (!policy || !policy.isApprovedAndLocallyValid(now)) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "EMERGENCY_POLICY_UNAVAILABLE"
    };
  }

  const validity = await emergencyGrantState.verifyUsability({
    actor, grant, incidentId: command.incidentId, now
  });
  // Khi offline, verifyUsability chỉ có thể đảm bảo theo
  // đặc tả offline đã duyệt; không giả vờ biết revoke mới.
  if (validity !== "USABLE") {
    return {
      kind: "INDETERMINATE",
      reasonCode: "EMERGENCY_GRANT_NOT_VERIFIABLE"
    };
  }

  const policyDecision = policy.evaluate({
    actor,
    grant,
    action: command.action,
    resource,
    context: {
      incidentId: command.incidentId,
      emergencySessionId: actor.emergencySessionId
    }
  });
  if (policyDecision.kind !== "PERMIT") {
    return policyDecision;
  }

  // Ràng buộc audit identity/grant với dữ liệu đã xác minh,
  // không dùng operatorId tự khai trong command.
  return {
    kind: "PERMIT",
    grantId: grant.capabilityId,
    operatorId: actor.operatorId,
    emergencySessionId: actor.emergencySessionId,
    policyVersion: policyDecision.policyVersion,
    obligations: policyDecision.obligations
  };
}
~~~

### Enforcement và audit tách biệt

~~~typescript
async function handleEmergencyCommand(
  verifiedRequest: unknown,
  command: EmergencyCommand,
  signedCapability: string
) {
  const decision = await authorizeEmergencyCommand(
    verifiedRequest,
    command,
    signedCapability
  );
  if (decision.kind !== "PERMIT") {
    throw mapToSafeEmergencyError(decision);
  }

  await emergencyObligations.assertForCurrentOperation({
    command,
    required: decision.obligations
  });

  // Durable intent trước khi thực thi nếu policy yêu cầu.
  await durableEmergencyAudit.recordIntentIdempotently({
    eventType: "EMERGENCY_ACTION_INTENT",
    operationId: command.operationId,
    incidentId: command.incidentId,
    operatorId: decision.operatorId,
    emergencySessionRef: decision.emergencySessionId,
    capabilityId: decision.grantId,
    action: command.action,
    tenantId: command.tenantId,
    resourceId: command.resourceId,
    policyVersion: decision.policyVersion
  });

  // Target service phải thực thi lại đúng resource/action scope
  // và idempotency; không dùng quyền workload để nới rộng.
  const outcome = await emergencyControls.executeScoped(
    command,
    decision
  );
  await durableEmergencyAudit.recordOutcomeIdempotently({
    operationId: command.operationId,
    outcome
  });
  return outcome;
}
~~~

**Điểm chưa được bảo đảm chỉ bằng pseudocode:**

1. Kiểm tra danh tính, grant và policy có thể xảy ra **trước revoke**; với action mạnh phải có version/recheck phù hợp lúc commit.
2. Việc ghi intent trước khi gọi target không là transaction toàn cục; crash/retry cần reconcile theo operationId và điều kiện idempotency.
3. Nếu recordOutcome lỗi sau khi target đã commit, không được replay mù quáng một mutation không idempotent. Cần trạng thái command/outcome trên target hoặc transaction/outbox ở nơi phù hợp.
4. **emergencyGrantState.verifyUsability** không thể hứa revoke tức thì nếu đang hoàn toàn offline; mode offline phải giới hạn scope, TTL và loại action.
5. **Trusted clock** và khả năng xử lý clock skew là một dependency; nếu clock không đáng tin mà grant hết hạn theo thời gian, từ chối những action không thể xác minh.
6. Action **emergency:rollback-policy** còn cần xác minh digest, target version và điều kiện an toàn của policy rollback; việc có grant không tự đủ.
7. Dữ liệu command phải được validate schema; incidentId, tenantId và resourceId không được trở thành nguồn authority chỉ vì có trong JSON.
8. Mã demo chưa đưa ra thực thi crypto; dùng thư viện đã được kiểm thử và cơ chế bảo vệ khóa, không tự viết verifier dựa trên so sánh chuỗi.

## 17. Quan hệ giữa emergency access, RBAC, ABAC, ACL và tenant

**RBAC:** Vai trò **EmergencyOperator** chỉ xác định một nhóm người/credential có thể tham gia quy trình. Role không tự cấp quyền mọi action hoặc object.

**ABAC:** Quyết định còn phụ thuộc thời gian, incident state, identity assurance, nguồn mạng/thiết bị được tin, risk tier, target classification và validity của grant.

**ACL/ownership:** Quyền khẩn cấp trên một resource có thể khác quyền thường, nhưng phải mô tả **object/resource scope** rõ ràng. Một operator được rollback policy tenant A không mặc nhiên được đọc customer records của tenant A.

**Tenant:** Emergency capability phải gắn tenant(s) chính xác. Nếu operator cấp platform được phép xử lý nhiều tenant, cần quy tắc scoped cross-tenant có approval/audit tương ứng, không dùng role tên PlatformAdmin làm wildcard vô hạn.

**PEP ở server:** Dù UI chỉ hiện nút emergency cho operator, API/CLI/worker phải kiểm tra action + target + capability. Không được cho phép trực tiếp từ browser gửi **emergencyMode=true**, **incidentActive=true** hoặc **approved=true** mà không có authority xác minh.

### Kết hợp với policy bình thường

Một chiến lược rõ ràng:

~~~text
if request is normal:
  normal authorization policy -> PEP
if request is for a predefined emergency action:
  independent emergency identity + scoped grant
  + emergency policy + mandatory guardrails -> emergency PEP
otherwise:
  DENY
~~~

Không kết hợp bằng cách **normal PERMIT OR emergencyMode**. Nếu hệ thống cho phép cả hai policy domains đối với cùng action, cần định nghĩa precedence và điều kiện rõ, kiểm thử rằng emergency capability không bỏ qua deny/tenant/data-scope bắt buộc.

## 18. Emergency rollback khi policy khóa nhầm hệ thống

Một lỗi availability điển hình: bản policy mới bị activate với DENY quá rộng, khiến ngay cả người quản trị thường cũng không có quyền **policy:publish** để sửa lại. Nếu đường khôi phục cũng dùng policy vừa bị lỗi, tổ chức có thể mất khả năng phục hồi.

### Kiến trúc rollback tối thiểu

1. **Immutable policy revisions:** Tập policy đã publish có revision ID và digest đã kiểm chứng.
2. **Approved rollback targets:** Kênh khẩn cấp biết một tập bản policy đã được review và cho phép khôi phục; không nhận artifact tùy ý.
3. **Independent approval authority:** Người được quyền rollback không phụ thuộc vào chính policy bị khóa để xác định thẩm quyền.
4. **Target scope:** Rollback đúng service/tenant/environment; không làm ảnh hưởng tất cả tenants vì một tenant gặp lỗi.
5. **Version check:** So sánh active revision hiện tại với revision được mong đợi, tránh ghi đè song song.
6. **Controlled activation:** Xác nhận target PDP/PEP load policy, xử lý cache invalidation và theo dõi mixed versions.
7. **Durable audit:** Ghi ai yêu cầu/duyệt, artifact digest, revision trước-sau, scope và kết quả thực.

### Pseudocode một lệnh rollback

~~~text
Emergency request:
  actor = verified emergency operator
  incident = INC-42
  action = emergency:rollback-policy
  policyId = tenant-a/report-access
  expectedActiveRevision = rev-18
  rollbackTargetRevision = rev-17

Authorization:
  verify emergency identity, grant and quorum
  verify approved immutable rollback artifact rev-17
  verify tenant, environment and version guard
  verify durable audit capability

Execution:
  create idempotent publication intent
  CAS active policy binding rev-18 -> rev-17
  trigger signed policy rollout and cache invalidation
  observe PDP/PEP activation outcome
  reconcile audit and revoke emergency grant
~~~

**Rollback không tự động an toàn chỉ vì revision cũ từng hoạt động.** Revision cũ có thể chứa lỗ hổng đã sửa, không tương thích với data schema mới hoặc bị supersede vì lý do pháp lý. Emergency policy cần định nghĩa ai được chọn rollback target, điều kiện validation tối thiểu và khi nào phải dừng thay vì khôi phục bản nguy hiểm.

### Mixed versions trong lúc khôi phục

PDP A có thể load rev-17 trong khi PDP B vẫn dùng rev-18. PEP có thể cache decision của rev-18. Không được tuyên bố “đã phục hồi” chỉ vì write vào policy store thành công. Cần **version visibility**, invalidation/epoch và có thể tạm chặn action rủi ro cho tới khi toàn bộ thành phần cần thiết đạt điều kiện activation.

## 19. Emergency access qua service-to-service và background worker

Emergency access thường có **con người yêu cầu, dịch vụ thực thi và một worker thực hiện sau**. Đây là nơi xuất hiện *confused deputy*: dịch vụ có quyền kỹ thuật rộng thực hiện ngoài scope của người đã yêu cầu.

Ví dụ: operator được quyền **emergency:pause-export** của tenant A, nhưng control plane có credential quản trị toàn hệ thống và gọi một worker nhận payload:

~~~json
{
  "tenantId": "tenant-a",
  "action": "pause-all-exports",
  "incidentId": "INC-42",
  "operationId": "op-41"
}
~~~

Nếu worker chỉ tin rằng “message đến từ queue nội bộ” thì một payload bị sửa thành tenant B hoặc action rộng có thể làm sai scope.

### Cách ràng buộc authority

**Trusted job envelope** cần:

- **initiating operator ID**, workload identity, emergency grant/capability reference;
- **incident ID, action, resource và tenant**, đã xác minh trước khi enqueue;
- **operation ID/idempotency key**, policy version và giới hạn hiệu lực;
- **provenance/integrity** của message phù hợp trust boundary;
- **audit reference** để nối intent và outcome;
- **revalidation policy** tại thời điểm worker chạy, đặc biệt nếu grant hết hạn/revoked.

Worker cần thực hiện **action authorization ở điểm thực thi**, dù bằng verified delegated capability hay fresh check từ emergency authority, và bảo vệ target resource ở service sở hữu. **Workload identity chứng minh worker là ai, không thay thế quyền nghiệp vụ của operator.**

### Job đến trễ sau khi incident kết thúc

Một message được tạo khi grant còn hiệu lực nhưng xử lý sau expiry. Chính sách có thể chọn:

1. **Require fresh grant at execution:** Không chạy nếu grant đã hết hạn/revoked. Phù hợp nhiều thao tác nhạy cảm.
2. **Irrevocable bounded command intent:** Cho phép một intent đã được commit/ghi nhận hợp lệ tiếp tục hoàn tất khi grant hết hạn, nhưng phải có protocol/scope/idempotency cụ thể được phê duyệt.

Không mặc định phương án thứ hai chỉ vì message nằm trong queue. Cần mô tả và kiểm thử đúng semantics; nếu không có đặc tả, **fail closed** khi không còn đủ bằng chứng.

## 20. Giám sát, cảnh báo và phát hiện lạm dụng đường khẩn cấp

Một đường emergency access hiếm được dùng, nên mỗi lần kích hoạt có giá trị giám sát cao. Tuy nhiên, cảnh báo phải có người nhận và quy trình xử lý; chỉ ghi một log không đủ.

### Event lifecycle

~~~text
EMERGENCY_ACCESS_REQUESTED
  -> EMERGENCY_IDENTITY_VERIFIED
  -> EMERGENCY_ACCESS_APPROVED / REJECTED
  -> EMERGENCY_GRANT_ACTIVATED
  -> EMERGENCY_ACTION_ATTEMPTED
  -> EMERGENCY_ACTION_COMMITTED / FAILED / BLOCKED
  -> EMERGENCY_GRANT_REVOKED / EXPIRED
  -> EMERGENCY_AUDIT_RECONCILED
  -> EMERGENCY_POST_INCIDENT_REVIEWED
~~~

Không phải mọi hệ thống cần từng tên event; điều quan trọng là có thể **đối chiếu từ yêu cầu cấp quyền đến tác động cuối cùng và thu hồi quyền**.

### Những tín hiệu đáng chú ý

| Tín hiệu | Rủi ro hoặc hành động điều tra |
| --- | --- |
| Emergency được kích hoạt ngoài incident hợp lệ | Có thể bị lạm dụng hoặc lỗi workflow |
| Operator không thuộc emergency roster | Giả mạo identity hoặc dữ liệu roster sai |
| Quá nhiều yêu cầu denied | Credential probing, sai cấu hình hoặc cố vượt scope |
| Action/resource/tenant ngoài grant | Cross-tenant/privilege escalation |
| Grant hết hạn nhưng vẫn có COMMITTED event | TTL/revocation/enforcement regression |
| Emergency sessions tồn tại sau incident close | Cleanup thất bại |
| Central audit mất sự kiện local spool | Mất bằng chứng hoặc ingestion failure |
| Policy revision không khớp giữa PEP và control plane | Policy drift/mixed rollout |
| Same capability dùng ở nhiều thiết bị/vùng bất thường | Token theft/replay risk |
| Emergency usage tăng đột biến | Dependency outage kéo dài hoặc đường khẩn cấp bị dùng như routine |

Nên có **alert trực tiếp cho security/on-call** khi grant được kích hoạt, khi action rủi ro cao được thực thi và khi audit backlog/rotation/revocation không hoàn tất. Giới hạn truy cập thông tin nhạy cảm của event; không đưa raw secrets vào metric labels.

### Tách attempted, authorized và executed

Một hành động DENY cần được ghi như bị từ chối, không có kết quả COMMITTED. Một action đã PERMIT nhưng target service timeout có thể có trạng thái UNKNOWN_OUTCOME cho tới khi reconcile. Điều tra không thể dựa chỉ vào HTTP 200/500 vì request có thể fail sau commit; cần operation ID và trạng thái target.

## 21. Game day và diễn tập emergency access

**Một emergency route chưa từng diễn tập không nên được coi là có availability đã kiểm chứng.** Tài khoản/khóa có thể hết hạn, roster sai, laptop không có quyền truy cập mạng OOB, trust anchor không đồng bộ hoặc policy local đã cũ.

### Kịch bản diễn tập

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| SSO/IdP outage | Operator xác thực bằng kênh dự phòng nhưng user thường không được bypass |
| PDP outage | Normal API fail closed, scoped emergency action vẫn có thể thực thi |
| Central audit sink outage | Local durable spool hoạt động; reconcile sau hồi phục |
| Vault unavailable | Cơ chế custody dự phòng đã thiết kế thật sự khả dụng hoặc runbook nêu giới hạn |
| Một custodian vắng mặt | Có người/quorum thay thế hợp lệ, không tự bỏ SoD |
| Emergency credential bị nghi lộ | Thu hồi, rotate, chuyển sang dự phòng đã kiểm chứng |
| Tenant A incident | Không có tác động tới tenant B |
| Policy rollback | Artifact digest đúng, version CAS, PEP/PDP activation và cache cập nhật |
| Expired/revoked grant | Không còn thực thi action dù session/UI đang mở |
| Worker xử lý job trễ | Không dùng scope/grant đã hết hiệu lực trái policy |
| Offline clock sai | Không chấp nhận grant khi validity không đáng tin |
| Audit spool đầy | Không silently drop audit; hành vi theo durability policy |

### Cách tổ chức diễn tập

1. **Chọn sandbox hoặc production-safe phạm vi nhỏ**, có cờ và approval để không tác động dữ liệu khách hàng thật.
2. Chuẩn bị một incident giả, target resource tổng hợp và nhân sự đóng vai operator, approver, auditor, observer.
3. Mô phỏng dependency failure ở lớp được phép trong test; không cắt IdP production của toàn công ty để “thử nhanh”.
4. Đo thời gian xác minh operator, cấp grant, thực thi action, thu hồi, audit/reconcile và restore normal path.
5. Thử **negative paths** như wrong tenant, expired capability, wrong audience, missing quorum, missing audit.
6. Ghi evidence, chỗ không đạt và owner khắc phục, cập nhật runbook và regression tests.
7. Thử nghiệm lại sau khi thay đổi IdP, PDP, trust anchor, policy hoặc runbook.

### Thước đo thành công

Một drill chỉ pass khi **đúng actor**, **đúng scoped action**, **đúng target**, **có xác minh thẩm quyền**, **có audit**, **không mở quyền cho request thường** và **đóng grant sạch sẽ**. Việc operator vào được console không đủ.

## 22. Ma trận kiểm thử bảo mật và availability

Các kiểm thử nên có unit policy tests, integration giữa emergency PEP và target service, failure injection và diễn tập quy trình. Dùng **tenant test riêng** và action không phá hủy; với mutation, kiểm tra trạng thái trước/sau.

| Test ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| EA-001 | Normal user gọi emergency endpoint khi PDP lỗi | DENY; không được nâng quyền |
| EA-002 | User gửi emergencyMode=true trong body | Không mở emergency access |
| EA-003 | Emergency operator chưa xác thực | DENY; không thực thi |
| EA-004 | Credential đúng nhưng không có emergency grant | DENY |
| EA-005 | Capability sai signature/issuer/audience | DENY |
| EA-006 | Capability dùng trước notBefore hoặc sau expiresAt | DENY |
| EA-007 | Capability tenant A tác động tenant B | DENY; không side effect |
| EA-008 | Capability pause-export gọi download-all | DENY |
| EA-009 | Resource ID không thuộc grant | DENY |
| EA-010 | Incident ID giả từ client | Không đủ điều kiện activate |
| EA-011 | Thiếu independent approval khi policy yêu cầu | DENY/không cấp grant |
| EA-012 | Một approver retry nhiều lần | Không nhân đôi quorum |
| EA-013 | Signed capability từ staging gọi production | DENY |
| EA-014 | Local emergency policy digest/expiry không hợp lệ | Fail closed |
| EA-015 | PDP thường unavailable | Normal actions bị chặn; only preapproved emergency actions hoạt động |
| EA-016 | IdP thường unavailable | Không cho anonymous normal request; kênh độc lập hoạt động |
| EA-017 | Attribute authority không rõ current revision | Không tự Permit một action cần freshness mạnh |
| EA-018 | Offline capability sau revoke | Hành vi đúng offline risk contract; không tuyên bố immediate revoke |
| EA-019 | Grant hết hạn trong session đang mở | Lệnh mới bị chặn |
| EA-020 | Grant thu hồi khi action sắp commit | Commit-time consistency phù hợp policy |
| EA-021 | Audit spool có dung lượng | Ghi bền vững, reconcile đúng event ID |
| EA-022 | Audit spool lỗi/đầy | Block action yêu cầu audit; không im lặng bỏ ghi |
| EA-023 | Execute thành công nhưng audit outcome retry | Không execute mutation lần nữa nếu chưa reconcile |
| EA-024 | Worker nhận job sai tenant/grant | Chặn ở worker PEP |
| EA-025 | Worker nhận job sau expiry | Không chạy khi policy yêu cầu fresh grant |
| EA-026 | Policy rollback digest khác bản duyệt | Không activate |
| EA-027 | Hai rollback cạnh tranh | Version CAS/idempotency ngăn ghi đè không kiểm soát |
| EA-028 | Mixed PDP/PEP versions sau rollback | Không công bố hoàn tất khi chưa đạt activation criteria |
| EA-029 | Khôi phục normal access | Emergency grants revoked/expired, normal PDP enforce lại |
| EA-030 | Emergency operator cố đọc dữ liệu khách hàng | DENY nếu scope chỉ cho containment |
| EA-031 | Support dùng emergency role xuyên tenant | Chỉ có action/resource tenant được cấp, không wildcard |
| EA-032 | Stale cache Permit sau incident | Không áp dụng grant cũ ngoài validity |
| EA-033 | Local audit không chứa actor/operator | Test fail, vì không đủ truy vết |
| EA-034 | Key rotation và quyền của credential cũ | Token cũ bị xử lý theo chính sách key validity/revoke |

### Phân nhóm ưu tiên kiểm thử

**Mỗi PR chạm authorization:** default deny, identity+tenant binding, invalid capability, action/resource scope, grant expiry và audit mandatory.

**Trước release high-risk:** IdP/PDP outage integration, revocation race, worker async, policy rollback CAS, key rotation và spool failure.

**Theo lịch/game day:** mất vùng, multi-region mixed versions, custodian unavailability, offline clock/revocation, audit reconciliation và hậu kiểm.

Không nên tự động bỏ những negative tests vì “khẩn cấp ít xảy ra”. Một code path hiếm được thực thi càng dễ tích tụ lỗi khi dependency và chính sách thay đổi.

## 23. Ví dụ TypeScript: Integration tests cho emergency access

Các ví dụ dùng test runner kiểu Jest/Vitest và **fixture giả định**: có thể mô phỏng normal IdP/PDP unavailable, dựng operator/grant/tenant, dùng một target control plane sandbox và đọc audit. Không nên dùng endpoint test có thể kích hoạt khẩn cấp trên production thật.

### 23.1. PDP lỗi không nâng quyền cho user thường

~~~typescript
describe("emergency authorization isolation", () => {
  beforeEach(async () => {
    await fixture.resetEmergencyTestEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.createUser("bob", "tenant-a", ["Viewer"]);
    await fixture.createEmergencyTarget({
      id: "export-controller-tenant-a",
      tenantId: "tenant-a",
      state: "RUNNING"
    });
  });

  it("does not make normal PDP outage a global permit", async () => {
    await fixture.normalPdp.setAvailability("DOWN");
    const before = await fixture.exportControllerState("tenant-a");

    const normal = await api.as("bob").post(
      "/tenants/tenant-a/exports/pause",
      { emergencyMode: true }
    );

    expect(normal.status).toBeGreaterThanOrEqual(400);
    expect(await fixture.exportControllerState("tenant-a"))
      .toEqual(before);

    const emergency = await emergencyApi.asNormalUser("bob").post(
      "/emergency/pause-export",
      { tenantId: "tenant-a", incidentId: "INC-42" }
    );
    expect([401, 403]).toContain(emergency.status);
    expect(await fixture.exportControllerState("tenant-a"))
      .toEqual(before);
  });
});
~~~

Phép thử kiểm tra **hai điểm vào**: route thường không được fail-open khi PDP lỗi, và route khẩn cấp không tin một normal user tự khai incident/emergencyMode.

### 23.2. Capability sai tenant/action không làm thay đổi state

~~~typescript
it("restricts emergency capability to exact tenant and action", async () => {
  await fixture.prepareVerifiedEmergencyOperator("operator-7");
  await fixture.issueTestEmergencyCapability({
    operatorId: "operator-7",
    incidentId: "INC-42",
    tenantId: "tenant-a",
    actions: ["emergency:pause-export"],
    resourceIds: ["export-controller-tenant-a"],
    expiresInSeconds: 600
  });

  const beforeB = await fixture.exportControllerState("tenant-b");
  const crossTenant = await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      incidentId: "INC-42",
      tenantId: "tenant-b",
      resourceId: "export-controller-tenant-b"
    }
  );

  expect([403, 404]).toContain(crossTenant.status);
  expect(await fixture.exportControllerState("tenant-b"))
    .toEqual(beforeB);

  const forbiddenAction = await emergencyApi.as("operator-7").post(
    "/emergency/download-all-data",
    { tenantId: "tenant-a", incidentId: "INC-42" }
  );
  expect([403, 404]).toContain(forbiddenAction.status);
  expect(await fixture.customerFilesProduced("tenant-a")).toBe(0);
});
~~~

Không tự gán quyền cho endpoint chỉ vì **một capability bất kỳ** hợp lệ; PEP phải kiểm tra **audience, subject, action, tenant, resource và validity**.

### 23.3. Grant hết hạn và session vẫn mở

~~~typescript
it("rejects commands after the hard expiry", async () => {
  await fixture.useControllableTrustedClock("2026-11-28T09:00:00Z");
  await fixture.prepareVerifiedEmergencyOperator("operator-7");
  await fixture.issueTestEmergencyCapability({
    operatorId: "operator-7",
    incidentId: "INC-42",
    tenantId: "tenant-a",
    actions: ["emergency:pause-export"],
    resourceIds: ["export-controller-tenant-a"],
    expiresInSeconds: 120
  });

  await fixture.advanceTrustedClockBySeconds(121);
  const before = await fixture.exportControllerState("tenant-a");
  const response = await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      tenantId: "tenant-a",
      resourceId: "export-controller-tenant-a",
      incidentId: "INC-42"
    }
  );

  expect([403, 401]).toContain(response.status);
  expect(await fixture.exportControllerState("tenant-a"))
    .toEqual(before);
});
~~~

Nên dùng **clock điều khiển được** trong test, không ngủ 121 giây. Cần thêm test clock skew/quá hạn đúng biên (**now == expiresAt**), key rotation và trường hợp session vẫn hợp lệ nhưng grant đã revoke.

### 23.4. Audit sink lỗi: Không được im lặng bỏ bằng chứng

~~~typescript
it("blocks a mandatory-audit action when durable spool fails", async () => {
  await fixture.prepareScopedEmergencyGrant({
    operatorId: "operator-7",
    tenantId: "tenant-a",
    action: "emergency:rollback-policy",
    incidentId: "INC-42"
  });
  await fixture.localAuditSpool.simulateDiskFull();

  const before = await fixture.activePolicyRevision("tenant-a");
  const response = await emergencyApi.as("operator-7").post(
    "/emergency/rollback-policy",
    {
      tenantId: "tenant-a",
      policyId: "report-access",
      targetRevision: "rev-17",
      incidentId: "INC-42"
    }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.activePolicyRevision("tenant-a"))
    .toEqual(before);
});
~~~

Nếu policy cho phép một containment action đặc biệt khi audit spool lỗi, phải có test **ngoại lệ chính xác và biện pháp bù đắp**, không được biến mọi lỗi audit thành Permit mặc định.

### 23.5. Reconcile audit và chống thực thi lặp

~~~typescript
it("reconciles a repeated outcome without reexecuting the command", async () => {
  await fixture.prepareScopedEmergencyGrant({
    operatorId: "operator-7",
    tenantId: "tenant-a",
    action: "emergency:pause-export",
    incidentId: "INC-42"
  });
  await fixture.centralAudit.setAvailability("DOWN");

  const operationId = "op-41";
  const first = await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      operationId,
      tenantId: "tenant-a",
      resourceId: "export-controller-tenant-a",
      incidentId: "INC-42"
    }
  );
  expect(first.status).toBe(200);
  expect(await fixture.localSpool.hasOperation(operationId))
    .toBe(true);

  // Mô phỏng retry với cùng operationId và cùng nội dung.
  await emergencyApi.as("operator-7").post(
    "/emergency/pause-export",
    {
      operationId,
      tenantId: "tenant-a",
      resourceId: "export-controller-tenant-a",
      incidentId: "INC-42"
    }
  );
  expect(await fixture.targetExecutionCount(operationId)).toBe(1);

  await fixture.centralAudit.setAvailability("UP");
  await fixture.reconcileEmergencyAudit();
  expect(await fixture.centralAudit.countOperation(operationId)).toBe(1);
});
~~~

Test phải phân biệt **idempotency của target action** và **deduplication của audit ingestion**: cả hai đều cần kiểm tra. Nếu thao tác không thể idempotent, protocol phải cung cấp cách truy tìm outcome trước khi retry thay vì gửi lại mù quáng.

### 23.6. Test rollback policy với digest và version

~~~typescript
it("does not rollback to an artifact that was not preapproved", async () => {
  await fixture.prepareScopedEmergencyGrant({
    operatorId: "operator-7",
    tenantId: "tenant-a",
    action: "emergency:rollback-policy",
    incidentId: "INC-42"
  });
  await fixture.setActivePolicy("tenant-a", "rev-18");
  const before = await fixture.activePolicyRevision("tenant-a");

  const response = await emergencyApi.as("operator-7").post(
    "/emergency/rollback-policy",
    {
      tenantId: "tenant-a",
      policyId: "report-access",
      targetRevision: "unapproved-rev",
      incidentId: "INC-42"
    }
  );

  expect([403, 409, 422]).toContain(response.status);
  expect(await fixture.activePolicyRevision("tenant-a"))
    .toEqual(before);
});
~~~

Những test này là **mã minh họa**. Trong hệ thống thực, test nên dùng fixture riêng, credential giả, actor scope và điều kiện concurrency thật; kết quả HTTP cụ thể phải được chốt theo API contract. Không chạy test rollback/containment với dữ liệu production không có kế hoạch an toàn.

## 24. Bài tập tình huống: Sự cố authorization lúc nửa đêm

Một công ty vận hành nền tảng SaaS nhiều tenant. Lúc 01:20, đội trực phát hiện export queue đang tạo nhiều file bất thường và SSO chính không đăng nhập được. PDP thông thường cũng đang không ổn định. Hệ thống có emergency control plane tách biệt với hai action:

~~~text
emergency:pause-export
emergency:rollback-policy
~~~

Các nhân vật và điều kiện:

| Thành phần | Trạng thái |
| --- | --- |
| Alice | On-call operator, nằm trong emergency roster |
| Bob | Security reviewer độc lập, online |
| Carol | Tenant Admin A, không thuộc emergency roster |
| Dave | Platform support, có delegation hết hạn từ hôm trước |
| Tenant A | Đang có export bất thường |
| Tenant B | Hoạt động bình thường |
| Emergency policy | v7, ký và provision sẵn tại control plane |
| Emergency credential | Phải xác thực bằng phương án tách SSO thường |
| Central audit | Tạm thời không thể ingest |
| Local spool | Còn dung lượng, kiểm tra durability thành công |
| Grants | Giới hạn tenant/action, hard TTL 30 phút, không tự gia hạn |

### Câu hỏi

1. Alice có được dùng normal login thất bại để yêu cầu API cấp PERMIT không?
2. Nếu SSO chính ngừng hoạt động, cần bằng chứng nào để xác thực Alice tại emergency plane?
3. Alice được cấp **emergency:pause-export tenant A**. Có được pause tenant B không?
4. Carol có role Tenant Admin A, có tự kích hoạt emergency route không?
5. Bob duyệt cho Alice nhưng Alice sửa payload thành **rollback-policy**. Approval cũ có còn hợp lệ không?
6. Central audit down, local spool hoạt động. Có thể thực thi pause-export không?
7. Local spool cũng đầy trước một lệnh rollback có policy yêu cầu durable audit. Có được tiếp tục không?
8. Một lệnh pause-export gửi thành công nhưng response bị mất, operator retry. Cần chống hậu quả gì?
9. Sau 30 phút, grant hết hạn nhưng browser vẫn mở. Alice có được tiếp tục gọi không?
10. PDP thường lên lại nhưng một số API dùng cache PERMIT từ trước sự cố. Cần kiểm tra gì?
11. Policy rev-18 vừa gây outage. Tại sao không thể rollback bất kỳ policy revision cũ nào?
12. Một worker nhận pause job sau khi incident đã đóng. Khi nào có thể tiếp tục chạy?
13. Nếu Alice mất quyền emergency khi control plane offline, có thể bảo đảm revoke tức thời không?
14. Cần thu thập bằng chứng nào để tuyên bố incident đã được xử lý và emergency access kết thúc?

### Đáp án và lý giải

**1.** Không. Lỗi IdP/PDP của luồng thường không tạo quyền. Normal request phải fail closed nếu không xác định được thẩm quyền.

**2.** Cơ chế authentication độc lập đã provision từ trước: operator identity, thiết bị/hardware credential hoặc phương án custody được phê duyệt, nguồn tin cậy và session binding. Không chấp nhận mỗi lời khai “tôi đang trực”.

**3.** Không. Grant được gắn tenant A, action và resource cụ thể; tenant B vẫn phải được bảo vệ.

**4.** Không nếu không có emergency identity/grant hợp lệ. Role Tenant Admin không đồng nghĩa emergency operator.

**5.** Không. Approval/capability phải gắn action, target, incident, policy version và payload/operation semantics; sửa nội dung cần xét lại.

**6.** Có thể, **nếu policy cho phép durable local spool làm bằng chứng tạm thời** và các điều kiện identity, scope, TTL, obligations vẫn đạt; phải reconcile khi central audit phục hồi.

**7.** Không đối với action bắt buộc durable audit. Không bỏ audit ngầm chỉ vì đang khẩn cấp; ngoại lệ nếu có phải được tiền phê duyệt và có biện pháp bù đắp thật.

**8.** Dùng operationId/idempotency và cơ chế xác minh outcome; không thực thi mutation lặp hoặc tạo hai audit events logical giống nhau vì retry.

**9.** Không. Mỗi lệnh phải kiểm tra hard expiry; browser session đang mở không gia hạn quyền.

**10.** Kiểm tra policy/ACL versions, cache invalidation, revoke SLA, scope và khả năng fail-closed khi dependency lỗi; recovery không có nghĩa tự chấp nhận cache cũ.

**11.** Revision cũ có thể có lỗ hổng, không tương thích dữ liệu/contract mới; chỉ rollback target đã được kiểm chứng, ràng buộc digest/base revision và approval phù hợp.

**12.** Theo policy execution-time authorization: thường cần grant còn hiệu lực hoặc intent không thể hủy đã được commit theo protocol rõ. Không tự chạy chỉ vì message nằm trong queue nội bộ.

**13.** Không nếu PEP offline chỉ kiểm tra capability có chữ ký và không nhận revocation. Có thể giới hạn TTL/scope và chọn không thực thi action cần immediate revoke.

**14.** Cần outcome của containment, policy/PEP versions, audit intent/outcome đã reconcile, actors/quorum, active grants đã revoke/expire, sessions đóng, credentials rotated nếu cần và hậu kiểm.

### Bài tập mở rộng

Hãy đề xuất **ít nhất ba emergency actions** phù hợp sản phẩm của bạn. Với từng action, tự viết:

~~~text
Action:
Business/security objective:
Actor and identity path:
Required approval:
Tenant/resource scope:
Grant TTL and revoke semantics:
Offline dependencies:
Audit durability requirement:
Compensation when a dependency is down:
Negative integration tests:
Cleanup and post-incident owner:
~~~

Nếu không thể mô tả một action **đủ hẹp để test và audit**, nên thiết kế lại thay vì cấp quyền “emergency admin toàn năng”.

## 25. Anti-patterns khi triển khai emergency access

### 25.1. Fail-open khi authorization service timeout

Đoạn code catch lỗi PDP rồi trả PERMIT cho mọi user. Đây là **authorization bypass**, không phải emergency access. Sửa bằng cách fail closed ở normal PEP và xây **emergency PEP độc lập** cho một số action tiền phê duyệt.

### 25.2. EmergencyMode là boolean từ request

API cho phép client gửi emergencyMode=true hoặc role=EmergencyAdmin để vượt guard. Một field trong body không chứng minh incident/authority. Sửa bằng verified emergency identity, signed/scoped grant và policy.

### 25.3. Một tài khoản root dùng chung không kiểm soát

Mọi operator dùng cùng mật khẩu, không thể quy trách nhiệm và không có rotation. Khi bắt buộc có shared credential, cần custody, attestation người dùng thật, session recording, giới hạn quyền và post-use rotation.

### 25.4. Đường dự phòng phụ thuộc 100% vào IdP đang lỗi

Emergency portal redirect tới đúng SSO bị outage. Về lý thuyết có quyền khẩn cấp, thực tế không có availability. Sửa bằng dependency mapping và diễn tập đường xác thực độc lập.

### 25.5. Một operator duy nhất giữ mọi khóa

Nếu người đó mất liên lạc hoặc thiết bị hỏng, cơ chế không thể dùng. Sửa bằng roster, custodian/quorum dự phòng, recovery process đã được bảo vệ, không chia mật khẩu qua chat không an toàn.

### 25.6. Dùng wildcard quyền toàn hệ thống

Grant emergency:* trên resource:* cho mọi tenant làm một lỗi credential thành thảm họa đa tenant. Sửa bằng action vocabulary hẹp, scope resource, tenant, environment và hạn cứng.

### 25.7. Emergency role tồn tại mãi sau incident

Quyền được thêm vào tài khoản thường nhưng không thu hồi. Sửa bằng grant TTL, incident binding, auto-expiry, phiên riêng và cleanup có evidence.

### 25.8. “Đã ghi audit” nhưng chỉ ghi vào memory

Service gửi log bất đồng bộ chưa có durability rồi crash. Sửa bằng local durable spool/outbox, event ID, retry, reconciliation, và block action nếu policy yêu cầu audit mà không thể ghi bền vững.

### 25.9. Coi audit intent là outcome

Ghi EMERGENCY_ACTION_COMMITTED trước khi target service thực sự làm xong. Sửa bằng intent/outcome riêng, idempotency và đối chiếu trạng thái thực tế.

### 25.10. Tin một signed token ngoại tuyến là revoke được tức thời

PEP chỉ xác minh chữ ký/expiry nhưng không có kết nối revocation. Một grant đã bị hủy ở authority có thể còn được dùng đến hết hạn. Sửa bằng mô tả offline risk window rõ ràng, TTL ngắn hoặc không cho action đòi immediate revoke.

### 25.11. Cache normal Permit trong emergency route

Một cache entry của user/tenant/action trước sự cố được tái sử dụng vì PDP lỗi. Sửa bằng policy domain/key khác, ràng buộc subject/action/resource/tenant và kiểm tra freshness; emergency không phải fallback Permit.

### 25.12. Worker dùng quyền database của mình làm quyền operator

API cho phép pause export tenant A, worker lại pause mọi tenants. Sửa bằng verified job envelope, exact target scope và enforcement lại ở worker/target.

### 25.13. Rollback tùy ý về revision cũ

Một bản policy từng chạy có thể chứa lỗ hổng hoặc không còn tương thích. Sửa bằng approved rollback target/digest, version CAS, validation và theo dõi rollout.

### 25.14. Không xác minh actor thật sau shared account

Audit chỉ có service=root mà thiếu operator nhận credential. Sửa bằng custody log và session binding, không ngụy tạo danh tính người dùng từ tên tài khoản chung.

### 25.15. Chỉ diễn tập happy path

Operator bấm một nút trong sandbox và được HTTP 200, không kiểm tra TTL, audit, tenant, IdP outage hay revoke. Sửa bằng failure injection có kiểm soát, negative tests và xác minh outcome.

### 25.16. Emergency access trở thành quy trình thường ngày

Nhân viên dùng break-glass để tránh JIT approval vì “nhanh hơn”. Sửa bằng cảnh báo trên mọi lần kích hoạt, incident binding, analytics bất thường và cải thiện routine privileged access cho nhu cầu hợp lệ.

### 25.17. Mở hạ tầng debug mà không đóng lại

Trong incident, team thêm firewall exception, temporary credentials, debug endpoint hoặc IP allowlist rộng nhưng không thu hồi. Sửa bằng change record, explicit expiry, kiểm thử cleanup, drift detection và hậu kiểm.

### 25.18. Tin sự thành công của control plane là thành công của incident

Grant được cấp và endpoint trả 200 nhưng target vẫn chạy export bất thường. Sửa bằng **outcome monitoring** từ target, alert và xác minh có thể khôi phục bình thường.

## 26. Runbook mẫu theo từng giai đoạn

Runbook cần viết **trước sự cố**, được review, version hóa, lưu ở nơi người trực có thể đọc khi hệ thống thường bị hỏng và được diễn tập định kỳ. Không đưa mật khẩu, private key hoặc toàn bộ secret recovery vào tài liệu phổ biến; chỉ mô tả nơi/cách truy cập theo quyền đã cấp.

### Giai đoạn A — Chuẩn bị (PREPARE)

| Hạng mục | Người/nhóm chịu trách nhiệm tham khảo | Bằng chứng |
| --- | --- | --- |
| Xác định danh sách emergency actions | Security + Service owner | Action catalog có threat model |
| Định nghĩa tenant/resource scope | Product/security owners | Policy và test cases |
| Provision emergency identity | IAM/security operations | Identity readiness/drill record |
| Chuẩn bị capability/custody | Security operations | Key inventory, quorum, rotation record |
| Phê duyệt emergency policy | Authorized policy approvers | Digest/version, signed artifact |
| Chuẩn bị durable audit | Platform/observability | Spool health và reconciliation test |
| Chuẩn bị recovery/rollback target | Platform release owners | Approved immutable revision |
| Lập danh sách on-call và thay thế | Incident management | Roster còn hiệu lực |
| Diễn tập failure modes | SRE + Security | Drill result và residual risks |

**Thành công của giai đoạn chuẩn bị** không phải “đã có account dự phòng” mà là: account có thể được xác thực khi IdP lỗi, chỉ có quyền cần thiết, audit hoạt động và negative tests chặn người ngoài phạm vi.

### Giai đoạn B — Kích hoạt (ACTIVATE)

1. Xác minh incident thuộc loại được phép sử dụng đường khẩn cấp và tạo incident ID.
2. Chỉ định incident commander, operator, approver/custodian và observer theo quy định.
3. Ghi mục tiêu rõ ràng: ví dụ “tạm dừng export ở tenant A”, không phải “lấy quyền toàn hệ thống”.
4. Xác thực operator bằng đường độc lập, kiểm tra thiết bị và authority.
5. Đánh giá quorum/SoD; nếu dùng đường ngoại lệ, ghi lý do và kiểm soát bù đắp.
6. Phát hành grant có scope/TTL hữu hạn; **không đưa secret lên ticket/chat công khai**.
7. Xác nhận notification tới security/on-call và local audit/spool sẵn sàng.

Nếu xác minh identity/quorum/grant thất bại, không tự bỏ qua vì thời gian gấp. Kích hoạt đường dự phòng khác **đã được preapproved** hoặc dừng action cho tới khi đủ điều kiện.

### Giai đoạn C — Thực thi (EXECUTE)

1. Operator gửi action/resource/tenant được grant cho phép.
2. Emergency PEP kiểm tra grant, trust, target, TTL và policy tại mỗi lệnh.
3. Ghi durable intent, dùng operationId/idempotency nếu action có mutation.
4. Target service/worker kiểm tra authorization scope và thực thi đúng lệnh.
5. Ghi outcome, xác minh dữ liệu/trạng thái thực tế từ nguồn tin cậy.
6. Theo dõi các lệnh ngoài scope, token replay, policy mismatch hoặc audit backlog.
7. Nếu action phải gia hạn, tạo grant mới hoặc quy trình gia hạn được phê duyệt; **không tự kéo dài TTL vì session còn mở**.

### Giai đoạn D — Kết thúc và phục hồi (RECOVER)

1. Xác nhận hệ thống thông thường đã phục hồi: IdP/PDP/attribute sources và policy version.
2. Revoke/expire emergency grants; đóng sessions, dừng/clear jobs không còn hợp lệ.
3. Đối chiếu credential inventory và rotation khi cần.
4. Kiểm tra action target/tenant không còn ở emergency configuration ngoài ý định.
5. Reconcile local audit; xác minh số event, event ID, outcome và khoảng thời gian offline.
6. Xem lại quyền, policy/ACL/cache revocation và mixed-region trạng thái sau phục hồi.
7. Thực hiện independent review, cập nhật risk register, test và runbook.

### Bằng chứng bàn giao cuối ca

~~~text
Incident ID:
Emergency operator(s) and authenticating authority:
Independent approver(s) / exception rationale:
Emergency capability IDs and validity windows:
Permitted actions, tenant/resource scope:
Executed operation IDs and observed outcomes:
Policy/artifact version before/after:
Audit durability/reconciliation status:
Credential rotation and grant revocation evidence:
Known gaps/residual risks and owners:
Post-incident review reference:
~~~

Bản bàn giao là metadata/bằng chứng có quyền truy cập kiểm soát; không chèn raw secret hoặc dữ liệu khách hàng.

## 27. Checklist thiết kế và vận hành Emergency access

- [ ] Tách quyền khẩn cấp khỏi quyền quản trị thường, JIT elevation và lỗi fail-open.
- [ ] Có use cases khẩn cấp cụ thể; chỉ cấp những action cần containment/recovery.
- [ ] Xác định asset, threat model, trust boundaries, offline dependencies và mức rủi ro còn lại.
- [ ] Emergency identity path được provision trước và **không phụ thuộc hoàn toàn vào IdP đang có thể hỏng**.
- [ ] Operator có identity/credential có thể quy trách nhiệm, authentication đủ mạnh theo threat model.
- [ ] Custodian, approver, người thay thế và SoD/quorum được định nghĩa cả khi một thành phần suy giảm.
- [ ] Không dùng emergencyMode=true từ client làm bằng chứng cấp quyền.
- [ ] Mỗi grant ràng buộc subject, action, tenant, resource, incident, environment và hard expiry.
- [ ] Emergency policy là revision/artifact đã review và xác thực provenance, mặc định DENY.
- [ ] Mandatory tenant isolation, object-level scope và rule nền tảng không bị Permit tùy ý ghi đè.
- [ ] Không tự dùng cached normal PERMIT để xử lý authorization outage.
- [ ] PEP ở server kiểm tra grant và scope cho từng lệnh; worker/CLI/target service vẫn enforce.
- [ ] Mất policy/attribute/clock/revocation authority được xử lý theo offline risk contract; không tuyên bố freshness không có thật.
- [ ] Action không thể xác minh quyền, target hay obligations thì không được thực thi.
- [ ] Step-up, approval hoặc kiểm soát bù đắp chỉ được bỏ/đổi theo chính sách tiền phê duyệt.
- [ ] Có local durable audit/outbox khi cần, bảo vệ integrity/confidentiality và reconcile sau khi hồi phục.
- [ ] Audit phản ánh actor thực, action/tenant/resource, decision source, policy version, intent và outcome.
- [ ] Khi audit durability bắt buộc nhưng không thể ghi, action được chặn trừ ngoại lệ đã thiết kế cụ thể.
- [ ] Định nghĩa retry/idempotency/operationId và cách đối chiếu outcome khi response thất lạc.
- [ ] Grant hết hạn tự động, revoke/cleanup có kiểm chứng, credential rotation sau sử dụng khi cần.
- [ ] Policy rollback chỉ dùng approved immutable artifact, target phù hợp và version CAS.
- [ ] Có cảnh báo ngay khi emergency grant kích hoạt, action rủi ro, scope mismatch hoặc audit backlog.
- [ ] Test IdP/PDP outage, wrong tenant/action, expired/replayed capability, audit failure, cache stale và worker async.
- [ ] Diễn tập ít nhất một kịch bản mà dependency bình thường thật sự unavailable trong môi trường an toàn.
- [ ] Đo RTO/SLO, time to containment, grant expiry, audit reconciliation và security outcomes.
- [ ] Sau incident, review độc lập xem action có đúng phạm vi, mọi grant đã thu hồi và runbook cần cải thiện gì.

**Ghi nhớ:** **Emergency access** là **đường ủy quyền dự phòng có kiểm soát**, không phải quyền “đăng nhập thất bại cũng cho phép”. Để vừa bảo đảm **availability** vừa bảo vệ **RBAC, ABAC, quyền theo đối tượng và tenant**, hệ thống cần **danh tính khẩn cấp độc lập, capability phạm vi hẹp và hết hạn cứng, PEP thực thi ở server, policy được phê duyệt, audit bền vững, cơ chế thu hồi/hậu kiểm và diễn tập thường xuyên**. Khi không thể chứng minh quyền cho một hành động được bảo vệ, lựa chọn an toàn vẫn là **fail closed**, còn khả năng phục hồi phải đến từ đường khẩn cấp đã được thiết kế trước thay vì một bypass tạm thời.
