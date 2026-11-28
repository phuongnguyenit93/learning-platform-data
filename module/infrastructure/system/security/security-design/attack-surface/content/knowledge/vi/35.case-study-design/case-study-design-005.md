# Vẽ trust boundary: mô hình hóa ranh giới tin cậy trong hệ thống

**Trust boundary** là ranh giới tại đó giả định về danh tính, quyền, mức độ kiểm soát, độ tin cậy hoặc trách nhiệm bảo vệ thay đổi. Khi dữ liệu, request, identity hoặc lệnh đi qua boundary, hệ thống cần xác minh lại những giả định liên quan thay vì mặc nhiên tin nguồn gửi.

Trust boundary có thể xuất hiện giữa Internet và ứng dụng, browser và API, tenant này với tenant khác, application service và database, workload và cloud control plane, CI runner và production environment, hoặc tổ chức và vendor. Boundary không chỉ là một firewall hay subnet. Một service nằm trong cùng VPC vẫn có thể thuộc security domain khác vì dùng identity, owner, data class hoặc quyền quản trị khác.

Vẽ trust boundary giúp nhóm phát triển nhìn thấy nơi dữ liệu đi qua vùng tin cậy khác, nơi cần authentication/authorization, nơi phải kiểm tra input, và nơi một credential hoặc lỗi cấu hình có thể mở rộng quyền. Một sơ đồ tốt hỗ trợ threat modeling, attack surface inventory, review kiến trúc và kiểm thử có phạm vi. Nó mô tả giả định tin cậy và kiểm soát ở từng điểm chuyển tiếp để người khác có thể xác minh.

## Trust boundary là gì?

Trust boundary là nơi một thành phần không thể dựa vào cùng mức tin cậy với thành phần ở phía bên kia. Khi một request đi qua boundary, receiver cần xác minh nguồn, quyền, tính toàn vẹn và dữ liệu theo policy của chính nó.

Ví dụ:

- Browser gửi request đến API: server không được tin dữ liệu client chỉ vì người dùng đã đăng nhập.
- Service A gọi Service B: B phải xác minh service identity và quyền của action cụ thể.
- Workload gọi cloud API: cloud control plane phải đánh giá workload identity và IAM policy.
- Tenant A gửi file vào hệ thống: worker không được dùng tenant ID trong payload như bằng chứng ownership.
- CI pipeline phát hành artifact: production deployment cần xác minh artifact provenance và approval.
- Ứng dụng gửi dữ liệu cho vendor: cần xác minh destination, mục đích, data class và hợp đồng.

### Phân biệt boundary, zone và control

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Trust zone | Nhóm thành phần có giả định và policy tương đồng | Public edge, application zone, data zone |
| Trust boundary | Ranh giới giữa hai vùng có mức tin cậy hoặc trách nhiệm khác nhau | Browser-to-API, app-to-database |
| Security control | Cơ chế bảo vệ tại hoặc quanh boundary | Authentication, authorization, mTLS, firewall |
| Network boundary | Ranh giới dựa trên routing/segmentation | Public subnet và private subnet |
| Identity boundary | Ranh giới giữa principal, tenant, role hoặc delegation | User identity và workload identity |
| Administrative boundary | Ranh giới quyền quản trị và trách nhiệm vận hành | Development account và production account |

Một network boundary có thể trùng với trust boundary, nhưng không nhất thiết. Hai workload trong cùng subnet có thể không tin cậy lẫn nhau; hai service qua network khác nhau có thể cùng một trust domain nếu identity và policy được kiểm soát tương đương. Không dùng vị trí mạng làm bằng chứng duy nhất về trust.

## Vì sao cần vẽ trust boundary?

Sơ đồ giúp làm rõ những giả định thường bị ẩn trong code hoặc cấu hình:

- Ai được phép gửi dữ liệu hoặc lệnh vào thành phần?
- Receiver xác minh identity và quyền như thế nào?
- Dữ liệu nào được phép đi qua boundary?
- Input được validate ở đâu?
- Có tenant, account, region hoặc environment nào bị trộn lẫn không?
- Credential nào được chuyển tiếp hoặc sử dụng ở phía bên kia?
- Boundary có kiểm soát integrity, encryption, replay và audit không?
- Nếu một thành phần bị chiếm, attacker có thể đi tiếp qua boundary nào?
- Vendor hoặc service bên ngoài có thể truy cập dữ liệu nào?
- Ai sở hữu boundary và ai chịu trách nhiệm xử lý finding?

Không có trust boundary rõ ràng, nhóm có thể nhầm rằng một service nội bộ luôn đáng tin, một API gateway đã xác thực request là mọi service đều được phép, hoặc một tenant context ở frontend đủ để giới hạn dữ liệu.

## Các loại trust boundary thường gặp

### Internet và public edge

Boundary giữa Internet và hệ thống do tổ chức quản lý. Thành phần public có thể gồm DNS, CDN, WAF, load balancer, API gateway và web application.

Kiểm soát cần xem xét:

- TLS và certificate validation.
- DDoS/rate limiting và request size.
- WAF/API gateway policy.
- Authentication và session management.
- Input validation và schema enforcement.
- Public endpoint inventory và exposure monitoring.
- Logging và correlation từ edge đến backend.

WAF hoặc gateway không thay thế authorization trong service. Request hợp lệ ở edge vẫn có thể không được phép truy cập một object hoặc tenant cụ thể.

### Client và backend

Browser, mobile app, desktop client hoặc thiết bị IoT nằm ngoài vùng kiểm soát trực tiếp của backend. Client có thể bị sửa đổi, giả lập hoặc chạy phiên bản cũ.

Không tin:

- User ID, role, tenant ID hoặc owner ID do client gửi.
- Hidden field, button state hoặc route guard ở frontend.
- Client timestamp hoặc approval flag.
- Local storage và cache như nguồn sự thật.
- Device attribute chưa được xác minh.

Backend cần xác minh session/token, audience, issuer, expiry, action và resource scope. Với device trust, cần đánh giá posture bằng nguồn tin cậy và policy server-side.

### Service-to-service

Hai service có thể chạy trong cùng cluster nhưng có identity, owner và quyền khác nhau. Network reachability chỉ cho biết có thể kết nối, không chứng minh caller được phép thực hiện action.

Kiểm soát:

- Workload identity hoặc service certificate.
- mTLS khi phù hợp.
- Authorization theo service principal, action và resource.
- Scope hẹp và token ngắn hạn.
- Schema validation và message integrity.
- Network policy và service mesh policy.
- Audit theo caller/callee và correlation ID.

### Tenant-to-tenant

Boundary giữa dữ liệu và quyền của các khách hàng hoặc tổ chức khác nhau. Đây là boundary quan trọng trong SaaS, multi-tenant database, object storage và message processing.

Kiểm soát:

- Tenant context lấy từ identity/membership đã xác minh.
- Row-level authorization và tenant-scoped query.
- Database constraint hoặc row-level security khi phù hợp.
- Cache key, queue, object path và idempotency key có tenant scope.
- Không tin tenant ID do client hoặc message payload tự khai báo.
- Kiểm thử cross-tenant access bằng tenant giả lập.

### Application và data store

Database, object storage, cache, search index và backup thường chứa dữ liệu nhạy cảm. Boundary này cần kiểm soát cả identity, quyền, network và data protection.

Kiểm soát:

- Service identity riêng và database role tối thiểu.
- Encryption in transit và at rest.
- Secret/key management.
- Query authorization và tenant scope.
- Audit read/write/delete.
- Backup access và retention.
- Network segmentation và private endpoint.

### Workload và cloud control plane

Workload có thể dùng instance profile, service account, managed identity hoặc OIDC federation để gọi cloud API. Boundary này cần phân biệt quyền chạy ứng dụng với quyền quản trị hạ tầng.

Kiểm soát:

- IAM role theo workload và resource.
- Trust policy giới hạn principal, audience và context.
- Credential ngắn hạn và có thể revoke.
- Không gắn quyền admin rộng vào service account.
- Metadata access được giới hạn.
- Audit control-plane API.
- Tách production account/project và administrative identity.

### CI/CD và production

Build pipeline, source repository, registry, signing service và production deployment có trust level khác nhau. Một pull request không tin cậy không nên có cùng quyền với release workflow.

Kiểm soát:

- Branch protection và code review.
- Runner isolation và job permission.
- OIDC trust condition hẹp.
- Artifact digest, signature và provenance.
- Approval cho production environment.
- Registry ACL và immutable artifact reference.
- Deployment admission verification.

### Tổ chức và vendor

Khi dữ liệu rời khỏi tổ chức, trust boundary thay đổi về ownership, pháp lý, identity, retention và khả năng kiểm soát.

Kiểm soát:

- Vendor/processor identity và endpoint allowlist.
- Data minimization và classification.
- Encryption và key ownership.
- Contract, DPA và subprocessor review.
- Retention/deletion evidence.
- Egress monitoring và audit receipt.
- Quy trình thu hồi integration và credential.

## Thành phần của trust boundary diagram

Một sơ đồ có thể dùng data flow diagram làm nền và bổ sung trust zone, boundary, identity, data class và control.

### Thành phần nên có

- External actor và system.
- Process/service/worker.
- Data store, queue, cache và file storage.
- Data flow có hướng và giao thức.
- Trust zone có tên rõ ràng.
- Trust boundary được đánh dấu dễ nhận biết.
- Identity/principal ở từng kết nối.
- Data classification và mục đích.
- Security control tại boundary.
- Owner hoặc hệ thống chịu trách nhiệm.

### Quy ước ký hiệu

| Ký hiệu | Ý nghĩa |
|---|---|
| Hình chữ nhật | Actor, service hoặc process |
| Hình trụ | Database hoặc data store |
| Mũi tên | Data/request/control flow |
| Khung nhóm | Trust zone hoặc security domain |
| Đường phân cách có nhãn | Trust boundary |
| Nhãn trên flow | Protocol, identity, data class hoặc action |
| Ghi chú cạnh boundary | Authentication, authorization, validation, encryption, audit |

Giữ ký hiệu nhất quán trong cùng module. Nếu dùng Mermaid, có thể dùng subgraph để thể hiện zone và ghi boundary bằng nhãn hoặc đường phân cách riêng. Không để người đọc phải đoán đường nào là trust boundary.

## Quy trình vẽ trust boundary

### 1. Xác định mục tiêu và scope

Nêu câu hỏi cần trả lời: đánh giá một API, một luồng dữ liệu, một workload, một tenant boundary hay toàn bộ hệ thống. Xác định service, environment, region, account và loại dữ liệu nằm trong scope.

### 2. Liệt kê actor và thành phần

Liệt kê user, partner, service, worker, gateway, database, queue, storage, identity provider, admin plane và external system. Ghi owner và vai trò.

### 3. Phân loại trust zone

Nhóm thành phần theo identity, ownership, administrative control, network exposure, data sensitivity và policy. Không nhóm chỉ dựa vào subnet nếu các thành phần có quyền hoặc trách nhiệm khác nhau.

### 4. Đánh dấu trust boundary

Đặt boundary nơi có thay đổi về:

- Identity issuer hoặc principal.
- Tenant/account/organization.
- Network exposure hoặc egress control.
- Data classification hoặc processing purpose.
- Administrative ownership.
- Execution privilege hoặc process isolation.
- External vendor hoặc third-party responsibility.

### 5. Vẽ data flow và control flow

Vẽ hướng dữ liệu, request, event, credential reference và administrative command. Ghi protocol, port, schema, identity và data class khi có ý nghĩa.

### 6. Ghi control tại boundary

Với mỗi crossing, xác định authentication, authorization, input validation, encryption, integrity, rate limit, audit, egress và data minimization. Ghi rõ control nằm ở sender, receiver hay network layer.

### 7. Xác minh bằng cấu hình và runtime

Đối chiếu sơ đồ với API gateway, IAM, firewall, route, service mesh, database policy, deployment manifest, queue ACL và telemetry. Không coi sơ đồ thiết kế là bằng chứng runtime.

### 8. Review, lưu owner và cập nhật

Review với owner của hai phía boundary. Ghi giả định, evidence, gap, risk, decision và ngày xác minh. Cập nhật khi thêm service, vendor, tenant, data flow hoặc quyền mới.

## Case study: nền tảng xử lý tài liệu đa tenant

Một SaaS nhận hóa đơn và hợp đồng từ khách hàng, chạy OCR, lưu kết quả và cho phép người dùng tìm kiếm. Một số tài liệu được gửi đến vendor OCR. Hệ thống có public API, application service, queue, worker, object storage, database, analytics và admin console.

### Xác định trust zone

- **Zone A – External:** browser/client của khách hàng và vendor OCR.
- **Zone B – Public edge:** CDN, WAF, API gateway.
- **Zone C – Application:** API service và business service.
- **Zone D – Processing:** queue và worker xử lý tài liệu.
- **Zone E – Data:** object storage, database và search index.
- **Zone F – Administration:** control plane, admin console, CI/CD và identity management.

### Sơ đồ trust boundary

~~~mermaid
flowchart TB
    subgraph EXT["Zone A - External"]
        USER[Customer browser]
        OCR[External OCR vendor]
    end
    subgraph EDGE["Zone B - Public edge"]
        WAF[WAF / API gateway]
    end
    subgraph APP["Zone C - Application"]
        API[Document API]
        AUTH[Identity and tenant policy]
    end
    subgraph PROC["Zone D - Processing"]
        Q[Document queue]
        WORKER[OCR worker]
    end
    subgraph DATA["Zone E - Data"]
        OBJ[(Private object storage)]
        DB[(Tenant-scoped database)]
        IDX[(Search index)]
    end
    subgraph ADMIN["Zone F - Administration"]
        CI[CI / release]
        CONTROL[Admin control plane]
    end
    USER -->|TB-1 HTTPS + user token| WAF
    WAF -->|TB-2 authenticated API request| API
    API --> AUTH
    API -->|TB-3 scoped job message| Q
    API -->|TB-4 tenant-scoped metadata| DB
    Q -->|TB-5 worker identity| WORKER
    WORKER -->|TB-6 object access| OBJ
    WORKER -->|TB-7 OCR request / minimized data| OCR
    OCR -->|TB-8 result callback| WORKER
    WORKER -->|TB-9 validated result| DB
    WORKER --> IDX
    CI -->|TB-10 signed artifact deployment| CONTROL
    CONTROL --> API
    CONTROL --> WORKER
~~~

Các nhãn TB-1 đến TB-10 là định danh boundary để liên kết với bảng kiểm soát. Sơ đồ là mô hình minh họa; khi áp dụng cần xác minh các kết nối, identity và destination thực tế.

### Phân tích từng boundary

| Boundary | Điều thay đổi | Kiểm soát cần có | Evidence |
|---|---|---|---|
| TB-1 Client → Edge | External client vào public service | TLS, WAF, request size, rate limit | Gateway/WAF log, certificate config |
| TB-2 Edge → API | Gateway chuyển request đến application | Service identity, route policy, authentication context | Gateway config, service auth log |
| TB-3 API → Queue | Synchronous request thành asynchronous job | Producer identity, schema validation, message integrity, tenant scope | Queue ACL, message audit |
| TB-4 API → Database | Application truy cập dữ liệu tenant | DB role, row-level authorization, encryption, audit | IAM/DB policy, query audit |
| TB-5 Queue → Worker | Message được thực thi bởi worker | Consumer identity, message validation, replay/idempotency | Queue consumer log, worker trace |
| TB-6 Worker → Storage | Worker đọc/ghi tài liệu | Bucket ACL, object path scope, encryption, retention | Storage access log, policy |
| TB-7 Worker → Vendor | Dữ liệu rời tổ chức | Egress allowlist, data minimization, TLS, contract | Proxy log, vendor config, DPA |
| TB-8 Vendor → Worker | Callback từ bên ngoài | Signature/authentication, replay protection, schema validation | Callback audit, signature result |
| TB-9 Worker → Database | Kết quả OCR cập nhật dữ liệu | Tenant binding, field validation, service role | DB audit, worker identity |
| TB-10 CI → Admin plane | Release artifact vào production | Branch protection, provenance, approval, deployment identity | CI audit, attestation, deployment log |

### Threats cần xem xét

- Client thay tenant ID để truy cập tài liệu tenant khác.
- Message queue nhận payload giả hoặc bị replay.
- Worker có quyền đọc toàn bộ bucket thay vì prefix/tenant cần thiết.
- Vendor nhận dữ liệu vượt mục đích OCR hoặc giữ lâu hơn policy.
- Callback giả mạo làm thay đổi trạng thái xử lý.
- Worker bị chiếm có thể truy cập database hoặc egress rộng.
- Admin identity dùng chung với workload identity.
- Artifact chưa được xác minh provenance được triển khai vào production.

### Cải thiện sơ đồ sau review

Nếu review phát hiện worker dùng chung role với API và có quyền đọc mọi tenant, tách identity theo workload và giới hạn resource scope. Nếu vendor OCR có quyền gọi ngược vào API nội bộ, thay bằng callback endpoint riêng có signature verification và allowlist. Nếu queue không ghi tenant binding, bổ sung message schema có tenant reference được tạo từ context server-side.

## STRIDE tại trust boundary

STRIDE giúp rà soát mối đe dọa ở mỗi boundary. Không phải boundary nào cũng có đủ sáu nhóm threat, nhưng cần xem xét có hệ thống.

| STRIDE | Câu hỏi tại boundary | Ví dụ |
|---|---|---|
| Spoofing | Attacker có thể giả identity hoặc nguồn gửi không? | Giả service callback hoặc producer |
| Tampering | Dữ liệu/message có thể bị sửa không? | Sửa tenant ID hoặc file reference |
| Repudiation | Có thể phủ nhận hành động do thiếu audit không? | Không có actor/job ID |
| Information disclosure | Dữ liệu có thể vượt scope hoặc lộ qua response/log không? | Cross-tenant query hoặc vendor telemetry |
| Denial of service | Boundary có thể bị lạm dụng để cạn tài nguyên không? | Upload lớn, queue flood, expensive parser |
| Elevation of privilege | Crossing có thể mở rộng quyền không? | Workload role quá rộng hoặc confused deputy |

Với mỗi threat, ghi attacker capability, prerequisite, asset bị ảnh hưởng, control hiện có, evidence và owner. Không chỉ ghi tên STRIDE mà không liên kết với flow cụ thể.

## Kiểm tra boundary có thực sự được bảo vệ

Một boundary được vẽ trên sơ đồ chưa có nghĩa nó được enforce. Cần xác minh:

- Receiver xác thực peer bằng cơ chế nào?
- Identity có thể bị giả mạo hoặc replay không?
- Authorization có kiểm tra action và resource cụ thể không?
- Sender có thể gửi dữ liệu vượt schema hoặc data class không?
- Secret/token có được chuyển qua boundary không cần thiết không?
- Network rule có cho phép đường vòng hoặc alternate route không?
- TLS/mTLS có xác minh peer identity đúng không?
- Log có ghi actor, resource, result và correlation không?
- Control có được kiểm thử khi lỗi, retry hoặc failover không?
- Ai có quyền thay đổi policy của boundary?

### Boundary control matrix

Mỗi boundary nên có một bảng control:

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Identity | Ai gửi và receiver xác minh bằng gì? |
| Authorization | Action/resource nào được phép? |
| Input validation | Schema, size, type và canonicalization ra sao? |
| Confidentiality | Data có được mã hóa và giảm thiểu không? |
| Integrity | Message, artifact hoặc callback có được xác minh không? |
| Replay | Nonce, timestamp, idempotency hoặc expiry có không? |
| Network | Route, egress, port và destination có bị giới hạn không? |
| Audit | Có event và correlation để điều tra không? |
| Availability | Rate, timeout, quota và backpressure có không? |
| Ownership | Ai vận hành, review và xử lý exception? |

## Những lỗi thường gặp khi vẽ trust boundary

- **Chỉ vẽ subnet hoặc firewall.** Identity, tenant, admin, data và vendor boundary có thể quan trọng hơn network.
- **Mọi service nội bộ đều tin cậy.** Service nội bộ vẫn cần xác thực và authorization.
- **Gateway xác thực rồi backend không cần kiểm tra.** Backend vẫn phải enforce object/action permission.
- **Tenant là một field trong request.** Tenant context cần được xác minh từ nguồn server-side.
- **Chỉ vẽ đường dữ liệu thành công.** Cần xem retry, dead-letter, error path, callback và failover.
- **Không ghi identity trên flow.** Người đọc không biết principal nào được dùng.
- **Không ghi data class.** Không thể xác định dữ liệu nào được phép qua boundary.
- **Một sơ đồ bao phủ mọi mức chi tiết.** Sơ đồ quá lớn khó review; cần chia context và detail diagram có liên kết.
- **Boundary được vẽ là đã được enforce.** Phải kiểm tra config, runtime và evidence.
- **Không cập nhật sau thay đổi.** Sơ đồ cũ có thể che giấu trust path mới.

## Thiết kế Trust boundary inventory

| Trường | Nội dung |
|---|---|
| Boundary ID | Định danh ổn định |
| Boundary name | Tên dễ hiểu |
| From zone / To zone | Hai trust zone |
| Components | Actor, service, store và platform |
| Owner | Team hai phía và owner điều phối |
| Flow | Data/request/control flow đi qua |
| Data class | Loại dữ liệu và độ nhạy cảm |
| Identity | Principal, issuer, audience và credential |
| Authorization | Action/resource/scope policy |
| Network | Protocol, port, route, egress và peer |
| Protection | TLS, integrity, validation, rate và audit |
| Assumptions | Giả định trust cần xác minh |
| Threats | STRIDE/threat scenario liên quan |
| Evidence | Config, log, test và policy reference |
| Status | Verified, partial, gap hoặc unknown |
| Review | Last verified, trigger và next review |

Không lưu secret hoặc payload nhạy cảm trong inventory. Dùng reference đến policy, identity record, evidence store và sơ đồ versioned.

## Quy trình khám phá và đánh giá trust boundary

### 1. Xác định scope và mục tiêu

Chọn hệ thống, flow, asset, environment và data class. Nêu câu hỏi cần trả lời và người dùng sơ đồ.

### 2. Liệt kê actor, process và data store

Thu thập client, partner, gateway, service, worker, queue, database, storage, control plane và admin interface.

### 3. Phân loại trust zone

Nhóm theo identity, ownership, privilege, data classification, network exposure và trách nhiệm vận hành.

### 4. Vẽ flow và boundary

Vẽ data/control flow có hướng; đánh dấu boundary nơi trust assumption thay đổi. Gắn protocol, identity, data class và flow ID.

### 5. Ghi control và threat

Với mỗi crossing, ghi authentication, authorization, validation, encryption, integrity, egress, audit và STRIDE scenario.

### 6. Xác minh cấu hình và runtime

Đối chiếu network/IAM/API/queue/storage/CI policy, telemetry và test evidence. Ghi rõ control thiếu hoặc chưa xác minh.

### 7. Review với owner hai phía

Xác nhận giả định, trách nhiệm, exception và control. Ưu tiên boundary dẫn đến dữ liệu hoặc quyền có impact cao.

### 8. Cập nhật inventory và duy trì

Lưu version, owner, evidence, gap, remediation và review trigger. Cập nhật khi thêm flow, service, tenant, vendor hoặc identity.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh boundary được enforce:

- Actor ngoài zone không thể gọi endpoint hoặc action không được phép.
- Service identity được xác minh ở receiver.
- Tenant context không thể bị thay bằng payload không tin cậy.
- Message/callback không thể replay hoặc sửa ngoài policy.
- Data store chỉ cho phép principal và scope cần thiết.
- Vendor chỉ nhận data class và destination được phê duyệt.
- Egress rule chặn route ngoài dự kiến.
- CI artifact được xác minh trước khi qua boundary production.
- Admin identity tách khỏi workload identity.
- Audit ghi caller, callee, action, resource, result và correlation.
- Failure, retry, failover và dead-letter không bỏ qua policy.
- Boundary inventory phản ánh cấu hình và runtime hiện tại.

Dùng test identity, tenant và dữ liệu tổng hợp trong sandbox. Không thử vượt boundary production hoặc truy cập dữ liệu tenant khác ngoài phạm vi được phê duyệt.

## Duy trì trust boundary theo vòng đời

Review lại khi:

- Thêm API, service, queue, worker, database hoặc storage.
- Thêm tenant, account, region hoặc environment.
- Thay identity provider, workload identity, role hoặc trust policy.
- Thay network route, egress, service mesh hoặc gateway.
- Thêm vendor, subprocessor hoặc integration.
- Thay data class, schema, transformation hoặc retention.
- Thay CI/CD, registry, signing hoặc deployment flow.
- Thay admin plane, break-glass hoặc operational ownership.
- Có incident, pentest finding hoặc control bypass.

Các chỉ số hữu ích:

- Tỷ lệ boundary quan trọng có owner và sơ đồ versioned.
- Tỷ lệ boundary có identity và authorization evidence.
- Số boundary chưa xác minh hoặc có control gap.
- Số cross-tenant/cross-account finding.
- Tỷ lệ flow external có destination và data class inventory.
- Thời gian cập nhật sơ đồ sau thay đổi kiến trúc.
- Số exception quá hạn.
- Tỷ lệ boundary có test evidence gần nhất.

Không xem số lượng boundary được vẽ là thước đo thành công. Giá trị nằm ở việc các boundary quan trọng được xác minh, có owner và có kiểm soát hiệu quả.

## Tự kiểm tra

1. Trust boundary là gì và khác network boundary như thế nào?
2. Vì sao hai service trong cùng VPC vẫn có thể thuộc trust zone khác?
3. Những yếu tố nào làm thay đổi trust assumption?
4. Một trust boundary diagram cần thể hiện thành phần và metadata nào?
5. Vì sao cần ghi identity, data class và owner trên flow?
6. STRIDE hỗ trợ phân tích boundary như thế nào?
7. Làm thế nào xác minh boundary được enforce thay vì chỉ tồn tại trên sơ đồ?
8. Trong case study SaaS, những boundary nào cần bảo vệ tenant và vendor data?
9. Khi nào cần cập nhật sơ đồ trust boundary?
10. Evidence nào chứng minh control tại boundary hoạt động?

## Kết luận

Trust boundary là nơi giả định về identity, quyền, data, network hoặc trách nhiệm bảo vệ thay đổi. Vẽ boundary giúp xác định nơi cần xác thực, authorization, validation, encryption, integrity, egress và audit. Một sơ đồ hữu ích phải có actor, service, store, flow, trust zone, boundary, identity, data class, control và owner; sau đó được đối chiếu với cấu hình và runtime evidence. Duy trì inventory và review theo thay đổi giúp tổ chức phát hiện sớm đường vượt trust boundary và thiết kế kiểm soát đúng tại điểm chuyển tiếp.
