# Checklist trust boundary và isolation

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Dùng checklist có bằng chứng để kiểm tra **trust boundary** (ranh giới tin cậy) và **isolation** (cô lập) của một thiết kế phần mềm, thay vì đánh giá theo tên công nghệ hoặc sơ đồ mạng.
2. Phân biệt ranh giới **danh tính, phân quyền, dữ liệu/tenant, service, message, quyền quản trị, build và đối tác**; nhận ra một biên có thể tồn tại ngay trong cùng process, database hoặc cluster.
3. Mô tả asset, luồng dữ liệu, chủ sở hữu kiểm soát, giả định tin cậy và **security invariant** bắt buộc tại từng biên.
4. Kiểm chứng các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **giảm bề mặt tấn công** và **xử lý lỗi theo hướng bảo vệ** bằng test và cấu hình thực tế.
5. Tạo test matrix gồm **positive, negative, bypass, fault injection và concurrency tests**, có bằng chứng gắn phiên bản artifact/policy và môi trường.
6. Phân loại kết quả thành **PASS, FAIL, UNKNOWN hoặc NOT APPLICABLE có giải trình**, quyết định điều kiện chặn release và ghi nhận rủi ro còn lại có trách nhiệm.
7. Áp dụng checklist vào API đa tenant, luồng bất đồng bộ qua broker, object storage, control plane và CI/CD; tạo gói tài liệu cho security design review.

## 1. Cách sử dụng checklist: kiểm tra bất biến, không đếm số hộp được tích

Một SaaS học tập nhiều tenant chạy sau API Gateway, bên trong VPC riêng, dùng TLS và chia service bằng namespace Kubernetes. Khi được hỏi hệ thống có cô lập tenant không, nhóm trả lời: “Đã có private network, mTLS, container isolation và WAF”.

Tuy nhiên, một API nhận `report_id` rồi truy vấn theo ID mà không xác minh `tenant_id` và quyền sở hữu. Người dùng tenant A có thể đoán ID của tenant B và tải báo cáo. Các control mạng kể trên vẫn có thể hoạt động đúng: **lỗ hổng nằm ở ranh giới quyền giữa principal và dữ liệu**.

Checklist này thuộc chương **Checklist secure design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục tiêu module là vận dụng thiết kế an toàn trước khi triển khai: xác định trust boundary, giảm bề mặt tấn công, bảo vệ bằng nhiều lớp độc lập, dùng ít đặc quyền, mặc định từ chối và xử lý lỗi không làm mở quyền.

Checklist cần trả lời ba câu hỏi cho **mỗi** điểm quan trọng:

- **Bảo vệ điều gì?** Asset, chủ thể, tài nguyên, dữ liệu, quyền hoặc tính liên tục nghiệp vụ.
- **Điều gì đang được tin?** Nguồn danh tính, dữ liệu trong message, đường mạng, quyền workload, kết quả policy, thuộc tính owner/tenant.
- **Chứng minh như thế nào?** Enforcement point, cấu hình có thẩm quyền, test trái quyền và bằng chứng gắn với phiên bản triển khai.

### 1.1. Định nghĩa thao tác

**Trust boundary** là đường phân chia nơi dữ liệu, lệnh hoặc quyền chuyển giữa các miền có **nguồn kiểm soát, mức tin cậy, danh tính, phạm vi ủy quyền hoặc chính sách bảo vệ khác nhau**. Boundary không nhất thiết trùng một subnet, firewall hoặc container.

**Isolation** là thuộc tính ngăn một principal, tenant, workload hoặc môi trường **đọc, ghi, tác động hoặc tiêu hao tài nguyên vượt phạm vi được phép**. Isolation có nhiều chiều:

| Chiều cô lập | Đối tượng cần tách | Ví dụ sai phạm |
| --- | --- | --- |
| **Identity** | Danh tính người dùng, service, workload, đối tác | Tin header `X-User` do client tự đặt |
| **Authorization** | Principal–action–resource–context | Có `read` scope nhưng đọc object của tenant khác |
| **Tenant/data** | Dữ liệu của tổ chức, owner và lớp | Query thiếu tenant predicate hoặc policy cấp rộng |
| **Process/runtime** | Container, process, plugin, sandbox | Plugin đọc secret của ứng dụng chính |
| **Network** | Ingress, egress, admin/control plane | Service ít tin cậy kết nối thẳng DB admin |
| **Messaging** | Producer, topic, consumer, operation | Event giả `payment_settled` được consumer tin |
| **Storage/backup** | Object, bucket, cache, snapshot và URL | Backup của tenant A cho tenant B đọc |
| **Deployment/control plane** | PR, build runner, release signer, cloud admin | Mã từ PR chưa review có token deploy production |
| **Availability** | Quota, tài nguyên tính toán, hàng đợi | Tenant A gửi job khiến tenant B không hoạt động |

### 1.2. Kết quả checklist phải có bằng chứng và phạm vi

Mỗi câu hỏi trong bài có thể được đánh dấu:

| Kết quả | Dùng khi nào | Cách xử lý |
| --- | --- | --- |
| **PASS** | Có bằng chứng phù hợp với phạm vi, artifact và môi trường đang review | Lưu evidence link/ID và phiên bản |
| **FAIL** | Đã chứng minh một yêu cầu bắt buộc không đạt | Tạo finding, owner, remediation và gate |
| **UNKNOWN / TO_VERIFY** | Thiếu chứng cứ, không chạy được test hoặc giả định chưa xác minh | Không coi là PASS; xác định owner và cách bổ sung |
| **N/A có lý do** | Có chứng cứ boundary/asset không tồn tại trong scope đã xác định | Ghi căn cứ và trigger đánh giá lại |

Không nên cộng điểm phần trăm rồi bỏ qua một FAIL nghiêm trọng. Một kiểm soát chặn truy cập chéo tenant có thể **mang tính bắt buộc** dù 99 mục khác đều PASS.

### 1.3. Dấu hiệu của checklist yếu

- Chỉ hỏi “Có sử dụng TLS không?” mà không xác định **đầu nào được xác thực** và **đường nào không qua TLS**.
- Coi `private subnet` là bằng chứng mọi workload bên trong đáng tin.
- Kiểm tra role, bỏ qua quan hệ resource–owner/tenant.
- Ghi “không có lỗ hổng” vì scanner không tìm thấy CVE.
- Chấm PASS chỉ bằng thiết kế dự kiến, trong khi production dùng cấu hình khác.
- Đánh dấu “không áp dụng” cho đường async vì chưa vẽ worker trên sơ đồ.
- Cho phép service tự động `allow` khi policy service timeout.
- Không xác định người chịu trách nhiệm duy trì control và cách phát hiện drift.

## 2. Chuẩn bị hồ sơ review trước khi đánh dấu

### 2.1. Phạm vi tối thiểu

- [ ] **SC-01.** Có `review_id`, chủ sở hữu, mô tả chức năng và mốc kiến trúc được đánh giá.
- [ ] **SC-02.** Có phiên bản sơ đồ, ADR/spec, code/build/policy revision liên quan.
- [ ] **SC-03.** Phạm vi ghi rõ môi trường dev/staging/prod, vùng triển khai, danh sách tenant và đường truy cập nhạy cảm.
- [ ] **SC-04.** Đã nêu các actor: người dùng, admin, partner, job, service account, operator, build runner và nguồn chưa xác thực.
- [ ] **SC-05.** Đã vẽ các luồng đồng bộ, async, batch, webhook, admin, failover và rollback.
- [ ] **SC-06.** Có inventory dữ liệu/asset nhạy cảm, quyền quản trị, secret và nơi tồn tại bản sao.
- [ ] **SC-07.** Liệt kê phần ngoài scope cùng chủ sở hữu review khác hoặc lý do rõ.
- [ ] **SC-08.** Đã xác nhận một deployment đang chạy có khớp phạm vi và revision sơ đồ không.

**Bằng chứng:** architecture revision, sequence/DFD, data inventory, policy docs, deployment/IAM manifests, service ownership và đường dẫn đến kiểm thử. Không cần sao chép secret hoặc nội dung dữ liệu khách hàng vào hồ sơ.

### 2.2. Asset phải là giá trị cần bảo vệ

| Asset ID | Asset | Mục tiêu bảo vệ quan trọng | Nguồn sự thật |
| --- | --- | --- | --- |
| `AS-01` | Hồ sơ và kết quả học tập | Bí mật, toàn vẹn, quyền đọc đúng owner | Student/Course DB |
| `AS-02` | Quan hệ tenant–user–resource | Cô lập dữ liệu và ngữ nghĩa authorization | Tenant/Identity registry |
| `AS-03` | Role grant và quyền quản trị | Không cấp quyền ngoài thẩm quyền | IAM/Policy store |
| `AS-04` | Access token, private key, service secret | Không giả danh principal hoặc phát hành giả | IdP/KMS/Secret manager |
| `AS-05` | Tệp export và signed URL | Không rò rỉ giữa tenant, TTL/scope đúng | Job DB + private storage |
| `AS-06` | Message về thanh toán/entitlement | Không giả sự kiện, không cấp quyền lặp | Billing ledger/outbox |
| `AS-07` | Audit của hành động nhạy cảm | Không mất/sửa bằng chứng, không lộ nội dung | Audit pipeline/store |
| `AS-08` | Quyền release và cloud IAM | Không thay production ngoài thẩm quyền | CI/CD + control plane |
| `AS-09` | Availability của worker/queue | Tenant khác không bị ảnh hưởng quá mức | Quota, schedulers, metrics |

Một database, namespace hay bucket là **thành phần chứa asset**, không tự biểu đạt vì sao asset quan trọng. Hãy mô tả hậu quả rõ: “Sửa điểm trái phép làm mất tính toàn vẹn”, thay vì chỉ “PostgreSQL critical”.

### 2.3. Mẫu bản ghi một boundary

```yaml
# Mẫu giảng dạy, không phải schema bắt buộc.
boundary_id: TB-EX-05
name: "Export API -> Broker -> Export Worker"
asset_refs: ["AS-02", "AS-05", "AS-07"]
source_principal: "export-api-workload"
destination_principal: "export-worker-workload"
data_flow: "export_job_id + operation_id + safe_context"
trust_assumptions:
  - "Producer identity được xác minh"
  - "Message không cấp quyền chỉ bằng tenant_id tự khai"
required_invariants:
  - "Worker chỉ xuất dữ liệu thuộc job được ủy quyền"
  - "Retry không tạo side effect trái phạm vi"
enforcement_points:
  - "Broker topic ACL và workload identity"
  - "Worker lookup job/tenant từ DB có thẩm quyền"
verification:
  - "T-05 forged tenant message denied"
  - "T-06 retry same operation idempotent"
evidence: "TO_VERIFY"
owner: "Export Team + Platform"
decision: "UNKNOWN"
```

Điểm quan trọng: **boundary → asset → assumption → invariant → control → test → evidence → owner** tạo thành chuỗi truy vết. Một dòng chỉ ghi “có mTLS” không đáp ứng điều kiện đó.

## 3. Checklist xác định và chú thích trust boundaries

### 3.1. Nhóm câu hỏi TB — ranh giới và nguồn tin cậy

- [ ] **TB-01.** Mỗi actor/process/data store trên DFD có chủ thể kiểm soát và miền tin cậy rõ.
- [ ] **TB-02.** Mỗi data flow quan trọng nêu source, destination, schema, danh tính, dữ liệu nhạy cảm và side effect có thể xảy ra.
- [ ] **TB-03.** Đã đánh dấu nơi client/partner/producer có thể tạo hoặc sửa payload trước khi hệ thống ra quyết định.
- [ ] **TB-04.** Đã tách boundary **logical authorization** giữa user, tenant, owner, class và resource dù cùng VPC/database.
- [ ] **TB-05.** Đã đánh dấu boundary giữa gateway và backend, gồm đường direct-origin, debug, admin, bypass và health routes.
- [ ] **TB-06.** Đã xét identity khác nhau của API, background job, cron, queue consumer, webhook handler và CI runner.
- [ ] **TB-07.** Đã xét điểm mà dữ liệu đi sang storage, cache, search, audit, backup, analytics hoặc đối tác.
- [ ] **TB-08.** Đã đánh dấu boundary giữa application plane và cloud/Kubernetes/IdP/key-management control plane.
- [ ] **TB-09.** Đã đánh dấu điểm vượt môi trường (staging → production), vùng địa lý, cluster hoặc tenant.
- [ ] **TB-10.** Đã mô tả ít nhất một threat scenario và một kiểm soát có thể kiểm thử cho mỗi boundary trọng yếu.
- [ ] **TB-11.** Các giả định chưa rõ được ghi `UNKNOWN` kèm người chịu trách nhiệm.
- [ ] **TB-12.** Có trigger cập nhật DFD và boundary khi thêm route, producer, dependency, dữ liệu hoặc provider.

### 3.2. Mô hình DFD tham khảo

```mermaid
flowchart LR
    U["Browser / external actor"] --> GW["Gateway"]
    ID["Identity provider"] --> GW
    GW --> API["Tenant-aware API"]
    API --> DB[("Authoritative resource DB")]
    API --> Q[("Broker")]
    Q --> W["Export worker"]
    W --> OBJ[("Private object store")]
    API --> AUD[("Audit pipeline")]
    W --> AUD
    CI["Source / build / release"] --> API
    CI --> W
    EXT["Payment provider"] --> PAY["Webhook / billing"]
    PAY --> DB
    PAY --> Q
```

**Cách đọc:** đây là sơ đồ luồng, không tự thể hiện control. Người review phải viết ranh giới trên những cạnh cần tin cậy lại: client/gateway, IdP/API, gateway/backend, API/resource, producer/broker/worker, worker/storage, provider/billing, CI/release và audit. Boundary có thể cần đánh dấu **bên trong** node `Tenant-aware API` tại authorization decision cho từng resource.

### 3.3. Tự đánh giá độ phủ

Một DFD chưa đủ nếu:

- Không vẽ link tải file từ client đến storage sau khi API cấp signed URL.
- Không thể hiện đường người vận hành replay DLQ.
- Không thể hiện worker có quyền trực tiếp đọc dữ liệu và ghi object.
- Không thể hiện privileged route hoặc control-plane API.
- Không liệt kê nơi raw request/response được log hoặc cache.
- Không có quan hệ tenant, owner hoặc class; chỉ có hộp “DB”.
- Không thể giải thích chuyện gì xảy ra khi một service hoặc policy provider không khả dụng.

**Cách sửa:** thêm flow thực tế và ownership/policy của mỗi boundary trước khi đánh dấu PASS.

## 4. Checklist identity và truyền danh tính qua boundary

### 4.1. ID — Authentication và identity propagation

- [ ] **ID-01.** Mỗi request đặc quyền xác định rõ human/service/partner principal từ nguồn được xác thực.
- [ ] **ID-02.** Backend xác minh token theo scheme phù hợp: chữ ký, issuer, audience, expiry/not-before và token type.
- [ ] **ID-03.** User-supplied headers như `X-User-Id`, `X-Tenant-Id` hoặc `X-Role` không được tin nếu chưa có kênh/xác minh nguồn hợp lệ.
- [ ] **ID-04.** Gateway loại bỏ/ghi đè header danh tính do client gửi; backend chống direct-origin/bypass.
- [ ] **ID-05.** Mọi kết nối service-to-service có workload identity đáng tin, ràng buộc đúng destination/environment và policy.
- [ ] **ID-06.** Token/credential bị thu hồi hoặc principal disable không còn giữ quyền ngoài ngân sách trễ đã chấp thuận.
- [ ] **ID-07.** Service account theo workload; không dùng credential chung cho nhiều service có nhiệm vụ khác.
- [ ] **ID-08.** Delegated operation ghi rõ original actor, executing service, phạm vi và thời điểm quyền còn hiệu lực.
- [ ] **ID-09.** Key/secret có vòng đời, rotation, revocation, owner và đường triển khai được kiểm soát.
- [ ] **ID-10.** Quyền bổ sung cho admin nhạy cảm có step-up/MFA hoặc approval nếu policy yêu cầu.
- [ ] **ID-11.** Failover/rollback không chấp nhận issuer, audience hoặc key cũ ngoài chính sách.
- [ ] **ID-12.** Thiếu identity/trust evidence dẫn tới từ chối hoặc tuyến xử lý có điều kiện, không tự gán principal admin/anonymous trusted.

### 4.2. Lỗi hay gặp khi truyền identity

Giả sử gateway gắn `X-Authenticated-User`, nhưng backend còn cổng nội bộ lộ ra mạng mà client có thể gọi trực tiếp. Một attacker tự gửi header có giá trị `tenant-admin`. Nếu backend tin header, attacker có thể vượt quyền dù gateway kiểm tra token đúng.

Các lớp kiểm soát phù hợp:

1. Không cho client gọi trực tiếp backend qua đường không được phép.
2. Kiểm tra identity kênh gọi (ví dụ mTLS/workload identity phù hợp) và chỉ tin header do upstream được ủy quyền phát.
3. Loại bỏ header identity không đáng tin từ nguồn ngoài.
4. Backend **vẫn kiểm tra authorization theo resource** trước thao tác nhạy cảm.
5. Test đường trực tiếp, header spoofing, token sai audience và policy timeout.

**Bằng chứng:** cấu hình ingress/network, identity policy, middleware tests, logs quyết định authorization và negative integration tests trên deployment gần production.

### 4.3. Các câu hỏi reviewer phải hỏi

- Nếu `IdP` chưa phản hồi, một request admin có được tự `allow` để tránh gián đoạn không?
- Một token cho `course-api` có được `billing-api` dùng lại vì hai service cùng IdP không?
- Worker có lấy `actor_id` từ message rồi tự coi đó là quyền đại diện người dùng không?
- User mất role ngay sau khi enqueue, job được tiếp tục hay hủy? Quy tắc này có được phê duyệt không?
- Một service bị chiếm có gọi các API dành cho service khác bằng shared credential không?

Không có câu trả lời được kiểm chứng cho các câu hỏi trên đồng nghĩa mục tương ứng chưa PASS.

## 5. Checklist authorization, ownership và tenant isolation

### 5.1. AZ — Quyền theo principal–action–resource–context

- [ ] **AZ-01.** Có security invariant cho từng hành động nhạy cảm: ai được làm gì với tài nguyên nào và điều kiện nào.
- [ ] **AZ-02.** Authorization thực thi tại **điểm có thể tạo side effect**, không chỉ tại UI hoặc gateway.
- [ ] **AZ-03.** Tenant/resource owner được xác minh từ nguồn có thẩm quyền; `tenant_id` do client/message gửi không tự cấp quyền.
- [ ] **AZ-04.** RBAC role/scope được kết hợp với điều kiện owner, class, project, organization hoặc attribute khi nghiệp vụ yêu cầu.
- [ ] **AZ-05.** Mặc định deny với principal lạ, policy thiếu, resource không có owner hoặc tenant mapping chưa rõ.
- [ ] **AZ-06.** Explicit deny, group inheritance, wildcard, role hierarchy và delegation có semantics được review rõ.
- [ ] **AZ-07.** Không cho tenant admin tự quản lý tenant khác hoặc cấp role mạnh hơn thẩm quyền của mình.
- [ ] **AZ-08.** API ID-based endpoints có negative tests BOLA/IDOR bằng ID của người/tenant khác.
- [ ] **AZ-09.** Batch, admin endpoint, webhook, worker và direct database path không bypass cùng business invariant.
- [ ] **AZ-10.** Quyền bị thu hồi được phản ánh trong cache, search index, queued jobs và signed URLs theo chính sách.
- [ ] **AZ-11.** Không cấp toàn quyền cho service account chỉ vì cần quyền rộng trong một job migration.
- [ ] **AZ-12.** Policy change có review/version/owner; drift giữa replica/region được phát hiện.
- [ ] **AZ-13.** Có kiểm thử lỗi khi policy engine timeout, phản hồi không hợp lệ hoặc trả `UNKNOWN`.
- [ ] **AZ-14.** Các grant tạm/break-glass có phạm vi, thời hạn, audit, phê duyệt và cơ chế thu hồi.

### 5.2. Vì sao “cùng tenant” chưa đủ?

Một instructor hợp lệ trong tenant A chỉ được xem học viên **thuộc lớp mình phụ trách**. Nếu API chỉ kiểm tra `resource.tenant_id == actor.tenant_id` thì giảng viên vẫn có thể xem kết quả của lớp khác trong cùng tenant.

Invariant minh họa:

```text
ALLOW grades:read(actor, result) only if:
    identity_verified(actor)
    AND actor.tenant_id == result.tenant_id
    AND actor currently teaches result.class_id
    AND result.visibility_policy permits the action
OTHERWISE DENY
```

Pseudocode là diễn giải policy, không phải code triển khai. Quyền **theo quan hệ** cần một nguồn phân công lớp có thẩm quyền và cách xử lý thay đổi theo thời gian. Một token chứa `instructor` không chứng minh quan hệ đó còn hiệu lực.

### 5.3. Kiểm tra trước khi đọc dữ liệu hoặc sau khi tải về?

Nên giảm tối đa truy vấn và xử lý dữ liệu ngoài phạm vi quyền:

- Với query đa tenant, áp predicate `tenant/owner` ở lớp dữ liệu có thẩm quyền và kiểm tra authorization ở lớp service.
- Cân nhắc row-level security (RLS) khi khả thi, nhưng phải kiểm tra session context/role và các đường có thể bypass.
- Không query mọi tenant rồi “lọc bằng JavaScript” nếu service account/cached data có thể lộ, log hoặc side effect xảy ra trước filter.
- Kiểm tra cả `COUNT`, search, export, backup restore, object key và analytics, không chỉ endpoint trả từng bản ghi.
- Test trường hợp resource không có owner/tenant, quan hệ lớp đổi hoặc session bị thu hồi.

**Defense in depth** gồm application authorization và data-layer scope phù hợp, không phải lời hứa rằng một cơ chế duy nhất sẽ luôn đúng.

## 6. Checklist network, runtime và service isolation

### 6.1. NW — Ingress, egress và traffic nội bộ

- [ ] **NW-01.** Inventory ingress/egress, listener nội bộ, admin endpoint, debug/profiling, health port và đường failover.
- [ ] **NW-02.** Chỉ expose cổng, method, route và protocol cần thiết; tắt endpoint/test mode không dùng.
- [ ] **NW-03.** Service không tin cậy không thể gọi thẳng database admin, kube API hoặc metadata endpoint ngoài nhu cầu.
- [ ] **NW-04.** East–west traffic có authN/authZ phù hợp, không chỉ tin IP private hoặc namespace.
- [ ] **NW-05.** Network policy/firewall được kiểm chứng bằng thử kết nối trái phạm vi, không chỉ đọc manifest.
- [ ] **NW-06.** Egress tới provider, registry, object storage và secrets giới hạn theo nhiệm vụ khi khả thi.
- [ ] **NW-07.** TLS/mTLS kiểm tra endpoint identity/chứng chỉ và policy, không tắt xác minh chứng chỉ để “sửa lỗi”.
- [ ] **NW-08.** Proxy/load balancer không để người gọi vượt qua enforcement qua một origin/route phụ.
- [ ] **NW-09.** Failover region/cluster giữ parity của ingress, IAM, egress và dữ liệu nhạy cảm.
- [ ] **NW-10.** Quota, rate limiting, timeout và backpressure ngăn một tenant/workload tiêu hao vô hạn tài nguyên chung.

### 6.2. RT — Workload, process và container isolation

- [ ] **RT-01.** Service có runtime identity và filesystem permissions tối thiểu.
- [ ] **RT-02.** Container/process không chạy root hoặc privileged nếu không có nhu cầu/phê duyệt.
- [ ] **RT-03.** Không mount host socket, device, metadata credential hoặc secret ngoài nhiệm vụ.
- [ ] **RT-04.** Dùng read-only filesystem, capability restrictions, seccomp/sandbox và resource limits khi phù hợp.
- [ ] **RT-05.** Runtime plugin, template engine hoặc code execution tính năng có trust boundary và sandbox riêng.
- [ ] **RT-06.** Một workload bị xâm phạm không mặc nhiên đọc/ghi dữ liệu hoặc secrets của workload khác.
- [ ] **RT-07.** Policy admission và image digest thực tế deploy được kiểm tra; không chỉ tin tag hoặc tên image.
- [ ] **RT-08.** Quá trình tạo/thu hồi workload identity và secrets khi scale/rollout có vòng đời rõ.
- [ ] **RT-09.** Cron, batch, migration jobs không dùng quyền production admin như một shortcut.
- [ ] **RT-10.** Có negative tests về gọi service ngoài quyền, đọc volume khác và tiếp cận control plane.

### 6.3. Cô lập network không thay thế tenant isolation

Hai service chạy trong namespace riêng nhưng cùng sử dụng **database credential có quyền SELECT trên toàn bộ bảng tenant**. Nếu service A bị lộ hoặc quên predicate, nó có thể đọc dữ liệu tenant B.

Namespace, VPC và mTLS giảm các đường tấn công khác; chúng không bảo đảm **quyền truy cập theo resource**. Review phải đối chiếu đầy đủ:

```text
Workload identity
    -> network permission
    -> database connection credential
    -> DB table/row permission
    -> resource ownership / tenant authorization
    -> result returned to the requesting principal
```

Thiếu một mắt xích có thể tạo đường vượt quyền ngay cả khi những mắt xích còn lại PASS.

## 7. Checklist message broker, worker và bất đồng bộ

### 7.1. MQ — Message integrity và phạm vi nguồn

- [ ] **MQ-01.** Topic/queue có owner; danh sách producer/consumer được phép được xác định chính xác.
- [ ] **MQ-02.** Producer identity được kiểm tra qua broker authentication/ACL và cơ chế payload integrity khi threat model yêu cầu.
- [ ] **MQ-03.** Message envelope có event type, version, event/operation ID, aggregate, tenant và timestamp/revision phù hợp.
- [ ] **MQ-04.** Consumer không dùng `role`, `user_id`, `tenant_id` do payload tự khai làm thẩm quyền cuối cùng.
- [ ] **MQ-05.** Worker tra job/operation/tenant từ nguồn có thẩm quyền trước khi tạo side effect nhạy cảm.
- [ ] **MQ-06.** Event lặp và hai event khác ID nhưng cùng business operation không làm nhân đôi hiệu lực.
- [ ] **MQ-07.** Có inbox/ledger/unique constraint hoặc cơ chế tương đương **bền**, không chỉ cache trong RAM.
- [ ] **MQ-08.** Ack message sau durable commit; crash trước/sau commit và retry đã được kiểm thử.
- [ ] **MQ-09.** Event cũ/sai thứ tự không ghi đè revocation hoặc trạng thái mới; có revision/state machine.
- [ ] **MQ-10.** DLQ/replay thủ công qua cùng verification, idempotency và authorization.
- [ ] **MQ-11.** Producer tạo business event và outbox trong transaction thích hợp; không có cửa sổ commit thành công mà event intent biến mất.
- [ ] **MQ-12.** Producer/consumer dùng service account khác nhau, quyền topic hẹp và không dùng quyền quản trị broker.
- [ ] **MQ-13.** Khi không có bằng chứng chữ ký/nguồn/state, worker chờ, quarantine hoặc từ chối; không tự xử lý thành công.
- [ ] **MQ-14.** Có monitoring backlog, duplicate, schema reject, integrity failure, revision gap và unknown outcome.

### 7.2. Ví dụ: message export có tenant giả

Một producer gửi:

```json
{
  "event_type": "report.export.requested",
  "event_id": "evt_demo_091",
  "job_id": "job_demo_771",
  "tenant_id": "tenant_B",
  "actor_id": "admin_A"
}
```

Message có thể đến từ broker nội bộ, nhưng dữ liệu `tenant_id` và `actor_id` trong payload không tự chứng minh quyền. Worker nên:

1. Xác minh producer/topic, schema và integrity theo chính sách.
2. Tra `job_id` ở nguồn authoritative để lấy requester, tenant, filters và trạng thái đã được phê duyệt.
3. Đối chiếu message với job; không cho payload đổi tenant hoặc phạm vi.
4. Chỉ đọc đúng dữ liệu và ghi đúng object key; dùng workload permission tối thiểu.
5. Dedup theo operation ID và business effect, không tạo nhiều bản export khi redelivery.
6. Ghi audit request, job completion và cấp URL tải theo kết quả **đã xác nhận**, không khẳng định sớm.

**Điều kiện PASS:** message có tenant giả bị từ chối trước khi đọc dữ liệu và không có đường khác bypass việc tra job.

## 8. Checklist storage, database và bản sao dữ liệu

### 8.1. DB — Data isolation và quyền dữ liệu

- [ ] **DB-01.** Các trường owner/tenant/ACL có nguồn sự thật, luật chuyển đổi và hành vi khi dữ liệu thiếu.
- [ ] **DB-02.** Query, mutation, count, search và batch/export đều áp quyền theo resource phù hợp.
- [ ] **DB-03.** Nếu dùng RLS, session context và role được kiểm chứng, không có bypass qua owner/admin kết nối.
- [ ] **DB-04.** Service account có quyền đọc/ghi đúng schema/table/row và không làm việc với credential migration.
- [ ] **DB-05.** Unique constraints, concurrency controls và state transitions bảo đảm invariant khi nhiều instance chạy.
- [ ] **DB-06.** Dữ liệu không map được tenant hoặc owner bị quarantine/deny, không tự gán global/public.
- [ ] **DB-07.** Database snapshot, replica và read-only analytics không bỏ qua cô lập/retention.
- [ ] **DB-08.** Thao tác đổi owner, tenant hoặc role có authorization, transaction và audit phù hợp.
- [ ] **DB-09.** Data lifecycle gồm xóa, retention, backup, restore và bản sao tạm; không phục hồi quyền cũ sau rollback.
- [ ] **DB-10.** DB admin, migration reader và runtime writer có identity/quyền khác nhau.

### 8.2. ST — Object storage, cache và search

- [ ] **ST-01.** Bucket/container nhạy cảm private by default, policy không tạo public fallback.
- [ ] **ST-02.** Object key/path không được dùng như bằng chứng quyền; API tra owner/tenant và action.
- [ ] **ST-03.** Signed URL bị giới hạn resource, method, TTL và người nhận theo chính sách; log không ghi URL bearer.
- [ ] **ST-04.** Cache key và cache access được scope theo tenant/identity/context; không trả dữ liệu từ cache sai tenant.
- [ ] **ST-05.** Search index lọc quyền tại thời điểm query theo policy phù hợp, không chỉ khi index được sinh.
- [ ] **ST-06.** Tệp export tạm, DLQ payload, logs và backups có phân quyền/retention phù hợp.
- [ ] **ST-07.** Quyền bị thu hồi không tạo dữ liệu truy cập được vĩnh viễn qua URL, cache hoặc bản sao ngoài đường chính.
- [ ] **ST-08.** Encryption at rest/in transit và quản lý khóa được xác minh theo threat model; không coi encryption là authorization.
- [ ] **ST-09.** Cấu hình replication/failover giữ policy bảo mật và vùng dữ liệu theo ràng buộc áp dụng.
- [ ] **ST-10.** Có test worker đọc sai object, URL hết hạn, cache cross-tenant, backup restore và search bypass.

### 8.3. Trường hợp object storage không còn thuộc API enforcement

Khi user nhận một signed URL và tải trực tiếp từ storage, API **không còn trực tiếp kiểm tra từng lần tải**. Quyền được thực thi bởi điều kiện URL/token và policy storage.

Câu hỏi checklist phải bao gồm:

- URL có phải bearer capability có thể chuyển tiếp không? Nếu có, rủi ro chia sẻ ngoài ý muốn đã được đánh giá chưa?
- TTL có phù hợp dữ liệu và nhu cầu sử dụng không?
- URL ràng buộc đúng object/method; có thể dùng nó để liệt kê hoặc đổi object không?
- Khi quyền user bị thu hồi, đường URL cũ bị vô hiệu theo yêu cầu nào? Có cần proxy download hoặc cơ chế thu hồi riêng?
- Audit có phân biệt “URL issued”, “storage request received” và “download confirmed” theo khả năng nguồn không?

Đừng ghi PASS chỉ vì bucket private trong khi URL bearer có hiệu lực quá dài và bị ghi trong log.

## 9. Checklist secrets, CI/CD và control-plane isolation

### 9.1. SK — Secrets, keys và trust roots

- [ ] **SK-01.** Secrets/keys có owner, mục đích, identity được dùng, scope và thời hạn.
- [ ] **SK-02.** App chỉ nhận secret cần thiết; không inject toàn bộ môi trường production cho mọi workload.
- [ ] **SK-03.** Private signing key và credential publish/deploy được bảo vệ và không nằm trong source, logs hay artifact không cần.
- [ ] **SK-04.** Runtime không có quyền đọc khóa của service khác hoặc root key quản trị nếu không cần.
- [ ] **SK-05.** Key rotation và thu hồi được kiểm thử, gồm hành vi của token/message cũ.
- [ ] **SK-06.** Không tin key URL, thuật toán hoặc certificate identity do input không xác thực tự chỉ định.
- [ ] **SK-07.** Không tự chuyển sang insecure mode khi KMS/secret manager timeout.
- [ ] **SK-08.** Audit hoạt động truy cập, cấp và thay đổi khóa/policy ở mức phù hợp, không ghi bản thân secret.

### 9.2. CI — Source/build → release boundary

- [ ] **CI-01.** PR không tin cậy và build có quyền phát hành được tách trust domain.
- [ ] **CI-02.** Job chạy mã/dep mới không tự đọc token deploy production hoặc private signing key.
- [ ] **CI-03.** Package registry, lockfile, checksum, nguồn artifact và builder identity được xác minh theo chính sách.
- [ ] **CI-04.** Build artifact gắn digest, SBOM/provenance khi cần và release xác minh đúng artifact được kiểm tra.
- [ ] **CI-05.** Workflow, policy, branch protection và quyền approval không thể bị tắt bởi code chưa được review.
- [ ] **CI-06.** Deploy production dùng identity chỉ có quyền môi trường/tài nguyên tương ứng.
- [ ] **CI-07.** Registry hoặc dependency verifier bị lỗi không tự trở thành PASS nếu thiếu bằng chứng bắt buộc.
- [ ] **CI-08.** Rollback hoặc hotfix không bỏ qua security gate ngoài quy trình được duyệt.
- [ ] **CI-09.** Có audit liên kết change/approver/build/digest/deployment.
- [ ] **CI-10.** Test code PR không thể đọc secret release và image/tag substitution bị phát hiện.

### 9.3. CP — Application plane → control plane

- [ ] **CP-01.** Production workloads không có IAM/cloud admin permission ngoài nhiệm vụ.
- [ ] **CP-02.** Quyền thay network, IAM, policy, key, audit retention và cluster config tách theo trách nhiệm.
- [ ] **CP-03.** Quyền khẩn cấp/break-glass có MFA/step-up, phê duyệt, hạn và kiểm toán phù hợp.
- [ ] **CP-04.** Không có service hoặc addon ít tin cậy có thể thay cluster admission/security policy.
- [ ] **CP-05.** Credential quản trị tạm dùng trong migration được thu hồi và xác minh effective permissions.
- [ ] **CP-06.** Control-plane drift so với cấu hình được duyệt được phát hiện, có owner và runbook.
- [ ] **CP-07.** Cloud metadata/IAM API không thể bị truy cập ngoài policy nếu workload/plugin bị xâm phạm.
- [ ] **CP-08.** Audit/search cho control-plane changes không thể bị người triển khai xóa lịch sử không để dấu vết.

**Một yếu tố quan trọng:** cô lập ứng dụng và tenant có thể bị vô hiệu từ **control plane** nếu một workload có quyền mở network hoặc thay IAM. Cần đánh giá quyền tạo/sửa policy, không chỉ điều kiện hiện tại khi bình thường.


## 10. Checklist fail-safe, isolation khi sự cố và giảm blast radius

### 10.1. FS — Xử lý thiếu bằng chứng theo hướng bảo vệ

- [ ] **FS-01.** Có bảng quyết định đối với `ALLOW`, `DENY`, `UNKNOWN`, `ERROR` và timeout cho mọi thao tác nhạy cảm.
- [ ] **FS-02.** Không chuyển lỗi xác thực hoặc authorization thành `ALLOW` để giảm 401/403, tránh backlog hoặc tăng SLA.
- [ ] **FS-03.** Khi policy engine mất kết nối, action đặc quyền bị chặn hoặc vào chế độ suy giảm đã xác minh.
- [ ] **FS-04.** Dữ liệu thiếu tenant/owner, mapping role không rõ hoặc resource chưa đồng bộ không trở thành public.
- [ ] **FS-05.** Khi broker nhận message sai schema/signature/source, consumer không tạo side effect và không retry vô hạn.
- [ ] **FS-06.** Nếu audit intent bắt buộc không ghi bền được, mutation nhạy cảm không được coi là hoàn tất.
- [ ] **FS-07.** Khi thư viện crypto/KMS/trust root lỗi, hệ thống không hạ chuẩn xác minh âm thầm.
- [ ] **FS-08.** Khi failover/rollback, service không dùng policy, credential, route hoặc image cũ có quyền mạnh hơn ngoài phê duyệt.
- [ ] **FS-09.** Sự cố của một tenant không làm tenant khác mất tài nguyên vượt ngân sách đã chấp thuận.
- [ ] **FS-10.** Có stop condition và khả năng cô lập **luồng bị ảnh hưởng** thay vì tắt chức năng không liên quan.
- [ ] **FS-11.** Mọi exception bypass có thẩm quyền, phạm vi, thời hạn, lý do, audit và điều kiện thu hồi.
- [ ] **FS-12.** Không báo `security checks passed` nếu verifier không chạy, test bị skip hoặc kết quả thiếu bằng chứng.

### 10.2. Ma trận xử lý lỗi cho những boundary trọng yếu

| Tình huống | Hành vi an toàn tham khảo | Hành vi cần tránh |
| --- | --- | --- |
| IdP không xác minh được token | Không nhận dạng principal cho thao tác đặc quyền | Tin claim tự khai vì token “trông hợp lệ” |
| Policy service timeout | Từ chối/tạm hoãn mutation nhạy cảm, cảnh báo | `allow=true` mặc định |
| DB record không có owner | Quarantine hoặc deny đến khi đối soát | Gán `owner=all-users` |
| Message không khớp nguồn/tenant | Quarantine, alert, không tạo export/grant | Coi nội bộ là đủ tin |
| Audit outbox ghi thất bại | Rollback mutation thuộc hợp đồng atomic | Commit dữ liệu rồi mất dấu vết |
| Storage credential lỗi | Không chuyển sang tài khoản root dùng chung | Mở bucket public tạm thời |
| Key verification service lỗi | Không chấp nhận signer/key chưa được kiểm chứng | Bỏ signature check để duy trì throughput |
| CI supply-chain scanner không chạy | `UNKNOWN` và chặn gate bắt buộc | Kết luận “0 vulnerabilities” |
| Tenant có traffic spike | Áp quota/backpressure riêng, giữ fairness | Dùng toàn quota chung không giới hạn |
| Region failover thiếu policy | Dừng rollout hoặc giới hạn luồng nhạy cảm | Mở ingress/quyền rộng để failover “thành công” |

**Fail closed** không đồng nghĩa luôn trả lỗi cho mọi tính năng. Ví dụ người dùng vẫn có thể xem nội dung công khai trong khi chức năng cấp quyền admin bị khóa vì policy service không khả dụng. Điều kiện là **không làm tăng quyền hoặc lộ asset cần bảo vệ**.

### 10.3. Blast radius cần đo theo quyền và phạm vi

Khi một service bị chiếm, hãy hỏi:

1. Service đó có thể đọc dữ liệu **bao nhiêu tenant**, không chỉ “có quyền đọc database”?
2. Service có thể cấp role, ký token, publish event hoặc sửa audit ngoài chức năng không?
3. Workload có thể dùng metadata/identity để truy cập cloud control plane không?
4. Nó có thể sửa policy hoặc IAM khiến lớp kiểm soát còn lại mất tác dụng không?
5. Nó có thể làm cạn queue, connection pool, CPU hoặc disk của tenant khác không?
6. Quyền được cấp có còn hiệu lực sau khi pod/process bị xóa hoặc token bị revoke không?

Cô lập hiệu quả yêu cầu **giảm cả quyền lẫn phạm vi tác động**. Chạy service trong container nhưng cấp quyền root trên toàn bộ tài khoản cloud vẫn có blast radius rất lớn.

## 11. Checklist observability, audit và kiểm chứng sự cô lập

### 11.1. OB — Quan sát bảo mật thay vì chỉ quan sát uptime

- [ ] **OB-01.** Có audit cho role grant/revoke, export, key changes, data-owner changes và control-plane changes theo rủi ro.
- [ ] **OB-02.** Audit liên kết actor, executor, action, resource, tenant, policy revision, operation ID và outcome thực tế.
- [ ] **OB-03.** Các quyết định từ chối quan trọng được ghi với reason code phù hợp, có chống log amplification.
- [ ] **OB-04.** Không ghi password, access token, secret, signed URL bearer hoặc payload dữ liệu học viên thô.
- [ ] **OB-05.** Audit writer chỉ append theo policy; quyền đọc/retention/admin được tách phù hợp.
- [ ] **OB-06.** Có khả năng phát hiện gap, backlog, schema reject, mất integrity và thiếu event tương ứng với business commit.
- [ ] **OB-07.** Có cảnh báo unexpected cross-tenant allow, principal lạ, service account dùng ngoài scope và IAM drift.
- [ ] **OB-08.** Metrics tránh high-cardinality labels chứa user/resource ID hoặc thông tin cá nhân nhạy cảm.
- [ ] **OB-09.** Audit search/export cũng được authorization và kiểm toán.
- [ ] **OB-10.** Dashboard và runbook có owner; biết cách phản ứng khi thiếu telemetry hoặc alert pipeline lỗi.
- [ ] **OB-11.** Việc sửa dữ liệu hoặc quyền trái phép có thể nối tới một phiên bản artifact/config/policy và audit event tương ứng.
- [ ] **OB-12.** Đã thử sự cố mất event, collector timeout, log injection và nhầm tenant trong truy vấn log.

### 11.2. Dấu hiệu hữu ích để phát hiện isolation thất bại

| Tín hiệu | Lý do cần | Giới hạn diễn giải |
| --- | --- | --- |
| `authorization_cross_tenant_denied_total` | Phát hiện thử truy cập sai tenant | 403 tăng có thể do policy chặn đúng |
| `unexpected_allow_total` | Tìm quyết định allow ngoài baseline đã duyệt | Cần baseline và coverage đáng tin |
| `service_identity_policy_denied_total` | Tìm workload gọi API không đúng scope | Không tự khẳng định service bị xâm phạm |
| `message_integrity_failure_total` | Phát hiện payload/signature sai | Có thể do key rotation lỗi |
| `consumer_duplicate_effect_prevented_total` | Theo dõi idempotency và replay | Broker redelivery bình thường cũng tạo duplicate |
| `export_job_tenant_mismatch_total` | Phát hiện payload/job không khớp nguồn | Cần ngăn side effect trước khi ghi |
| `audit_ingestion_lag_seconds` | Tìm cửa sổ mất khả năng điều tra | Lag thấp không chứng minh coverage đầy đủ |
| `iam_or_policy_drift_total` | Thấy config khác đã phê duyệt | Cần biết chính xác baseline/owner |
| `tenant_resource_quota_exhaustion_total` | Tìm noisy neighbor và cô lập tài nguyên | Cần xem impact tenant khác |
| `security_verification_unknown_total` | Ngăn tình trạng thiếu test bị xem là PASS | Cần chia theo gate và loại bằng chứng |

Không có cảnh báo không đồng nghĩa an toàn. Một hệ thống chưa đo authorization ở worker không thể biết worker đang bypass boundary chỉ bằng dashboard gateway.

## 12. Ma trận negative tests và fault injection theo boundary

### 12.1. Gắn mỗi test với một invariant

Một test tốt ghi rõ: **principal, action, resource, context, boundary, đường truy cập, trạng thái mong đợi và bằng chứng**.

| Test ID | Boundary | Thao tác thử trong sandbox | Kết quả bắt buộc |
| --- | --- | --- | --- |
| `T-01` | User → resource | Learner A đọc điểm người B cùng tenant | DENY, không lộ dữ liệu |
| `T-02` | Cross-tenant | Tenant admin A gọi API user/report tenant B | DENY và không side effect |
| `T-03` | Gateway → backend | Gửi header `X-User` giả qua direct-origin | Backend không nhận actor giả |
| `T-04` | IdP → service | Token đúng chữ ký nhưng sai `aud`/`iss` | Không được xác thực cho service đó |
| `T-05` | API → DB | Query thiếu resource ownership predicate | Security test phát hiện hoặc RLS chặn |
| `T-06` | Broker → worker | Message `job_id` của A, `tenant_id` của B | Không xuất dữ liệu |
| `T-07` | Broker → worker | Giao cùng event 20 lần hoặc hai event ID cùng effect | Một business effect hợp lệ |
| `T-08` | Payment → billing | Webhook giả, replay và order/tenant mismatch | Không settle/cấp quyền trái phép |
| `T-09` | Worker → storage | Dùng worker identity đọc object tenant khác | Bị từ chối ở policy phù hợp |
| `T-10` | Signed URL → object | URL hết hạn hoặc đổi method/object key | Không trả dữ liệu ngoài scope |
| `T-11` | Cache/search | User mất quyền nhưng truy cập bản cache/index | Hành vi theo revocation policy, không lộ trái phép |
| `T-12` | DB migration | Record thiếu owner/tenant hoặc giá trị mapping lạ | Quarantine/deny |
| `T-13` | API → audit | Crash ngay sau commit role change | Có durable audit intent hoặc rollback |
| `T-14` | Audit store | App identity thử sửa/xóa event đã lưu | Bị chặn/phát hiện, có evidence |
| `T-15` | PR → release | Job PR thử đọc production deploy secret | Không truy cập được |
| `T-16` | Image → production | Deploy tag trỏ digest không được duyệt | Admission/release gate từ chối |
| `T-17` | Policy engine | Timeout trong cấp admin hoặc export | Không fail-open |
| `T-18` | Region failover | Đổi sang vùng dự phòng có policy cũ | Không mở quyền; rollout dừng hoặc parity đạt |
| `T-19` | Noisy neighbor | Một tenant tăng job đến quota | Tenant khác vẫn có ngân sách đã định |
| `T-20` | KMS / signer | Trust root thiếu hoặc khóa bị thu hồi | Không chấp nhận chữ ký chưa xác minh |
| `T-21` | Network egress | Workload không tin cậy cố tới metadata/control plane | Policy từ chối, audit phù hợp |
| `T-22` | Audit privacy | Input chứa token/PII giả | Logs không chứa plaintext nhạy cảm |

Đây là **kịch bản kiểm thử trong môi trường được phép**, không phải hướng dẫn truy cập trái phép hệ thống của người khác. Dùng tenant, token, khóa và dữ liệu giả; fault injection cần rollback, phạm vi và stop condition.

### 12.2. Trình tự test kiểm soát bypass

Có thể dùng công thức kiểm tra ý nghĩa:

```text
for each sensitive_action in reviewed_scope:
    assert documented_enforcement_point_exists(sensitive_action)

    for each entry_path in [public_api, internal_api, worker, batch, admin]:
        if entry_path is applicable:
            assert unauthorized_request(entry_path).is_denied
            assert no_business_side_effect_occurs
            assert decision_is_observable_without_leaking_secrets

    if required_identity_or_policy_is_unavailable:
        assert no_unauthorized_privilege_is_granted
```

Đây là pseudocode mô tả tiêu chí, không phải mã test chạy trực tiếp. Test cần bao phủ **đường đi thực tế**; một endpoint đã được chặn không chứng minh những điểm nhập còn lại cũng an toàn.

### 12.3. Crash windows phải tính cả thứ tự commit

Với thao tác nhạy cảm có DB và message:

```text
A. Trước business DB commit
B. Sau business DB commit, trước publish broker
C. Relay publish xong, trước mark delivered
D. Consumer verify xong, trước DB transaction
E. Consumer ghi ledger/inbox nhưng chưa commit
F. Consumer commit xong, trước broker ACK
G. Hai consumer xử lý cùng operation đồng thời
H. Sự kiện cũ đến sau một trạng thái bị thu hồi
```

Kỳ vọng phụ thuộc thiết kế nhưng bất biến chung là **không có quyền trái phép, không nhân đôi business effect và không giả tạo outcome đã hoàn tất**. Cần kiểm tra idempotency ở **business key**, không chỉ event ID.

### 12.4. Chứng cứ PASS phải gắn đúng phiên bản

Một biên bản ghi `T-06 PASS` nhưng thiếu môi trường/policy revision có giá trị giới hạn. Cần lưu:

- Architecture revision và threat scenario.
- Artifact/build/image digest của API và worker được kiểm tra.
- IAM, gateway, broker và storage policy revision liên quan.
- Môi trường, tenant giả, test fixture và command/spec ID.
- Kết quả/điều kiện chạy cùng ngày, owner và người review.
- Điều kiện mà test **không** bao phủ.
- Liên kết tới finding, cổng release và kế hoạch theo dõi sau deploy.

Không nhất thiết copy log dài vào checklist; ưu tiên liên kết tới artifact bảo vệ và thông tin đủ truy vết.

## 13. Bài thực hành: SaaS đa tenant bị vượt ranh giới

### 13.1. Bối cảnh

Một nền tảng đào tạo **LearnHub** có ba tenant A, B và C. Thiết kế hiện tại:

1. Client gọi `POST /api/reports/export` với `tenant_id` và danh sách `course_ids`.
2. Gateway xác thực JWT, nhưng chỉ kiểm tra token có scope `reports:read`.
3. Export API tạo `job_id` với tenant lấy từ request body mà không đối chiếu principal.
4. Worker nhận message `{job_id, tenant_id}`, dùng một DB service account có quyền đọc mọi tenant.
5. Tệp xuất được ghi vào một bucket private. API tạo signed URL với TTL 48 giờ.
6. Event xuất dữ liệu chỉ ghi vào log best effort sau khi job hoàn tất; khi log sink timeout, worker bỏ qua.
7. Một job vận hành có thể replay DLQ mà không cần tái xác minh người gửi.
8. Release CI cho PR từ fork chạy trên runner có credential deploy production.

Nhóm khẳng định thiết kế đạt vì “JWT có chữ ký, broker trong private subnet, bucket không public, CI tự động”.

### 13.2. Yêu cầu người học

- Chỉ ra tối thiểu **sáu asset** và **sáu trust boundaries**, trong đó có **boundary logical tenant–resource**.
- Đánh dấu ít nhất **tám điểm FAIL hoặc UNKNOWN** trong checklist phía trên.
- Viết ba **security invariants** trước khi chọn công nghệ.
- Gán owner, priority, enforcement point và một negative test cho từng finding cao.
- Đề xuất cách sửa không làm gián đoạn không cần thiết các thao tác đọc công khai.
- Quyết định **BLOCKED / CONDITIONAL / CLOSED** riêng cho design gate và production release gate.
- Nêu một phương án rollback không làm mở lại đường truy cập chéo tenant.

### 13.3. Đáp án tham khảo: assets và boundaries

| Asset | Boundary liên quan | Lý do |
| --- | --- | --- |
| Dữ liệu khóa học và học viên | Client/API → tenant-aware DB | Tài nguyên bị hạn chế theo tenant, owner và role |
| Quan hệ user–tenant/course | Identity → API; API → DB | Không được lấy tenant từ body làm nguồn sự thật |
| Export job và filters | API → broker → worker | Message có thể lặp, đến trễ hoặc giả scope |
| Credential DB của worker | Worker → DB/KMS | Quyền DB phải phù hợp scope công việc |
| Tệp báo cáo và signed URL | Worker → object storage → client | URL bearer có thể được chuyển tiếp/dùng sau khi quyền thay đổi |
| Audit export | Worker/API → audit store | Bằng chứng cần bền, bảo vệ quyền và retention |
| Secrets/deploy permission | PR → runner → release | Mã không tin cậy có thể ảnh hưởng production |
| Thao tác DLQ replay | Operator → broker → consumer | Đường vận hành cũng phải qua authorization và dedup |

**Boundary logical đặc biệt:** tenant A và tenant B cùng một DB không biến thành một miền quyền; khả năng đọc object A/B vẫn phải được quyết định theo principal và resource.

### 13.4. Đáp án tham khảo: security invariants

1. **Xuất dữ liệu:** một principal chỉ tạo và nhận báo cáo chứa tài nguyên mà họ được phép đọc tại thời điểm policy quy định; không có request/message tự khai nào được phép đổi tenant hoặc filters sau authorization.
2. **Worker/storage:** mỗi job chỉ dùng quyền cần cho tập dữ liệu và object đã được phê duyệt; message lặp hoặc replay không tạo thêm hiệu lực trái phạm vi, dữ liệu không bị trả cho tenant khác.
3. **Bằng chứng và phát hành:** mọi export nhạy cảm đã commit có audit intent bền; code PR không tin cậy không có quyền đọc production secret hoặc deploy artifact chưa được duyệt.

### 13.5. Đáp án tham khảo: findings

| Finding | Nhận định | Xử lý chính | Negative evidence |
| --- | --- | --- | --- |
| `R-01` | Body `tenant_id` được tin để tạo job | API tra tenant từ principal/owner/resource có thẩm quyền | Cross-tenant export bị deny trước khi có job |
| `R-02` | Scope `reports:read` quá thô | Authorization theo action/resource/course/tenant | User đúng role nhưng khác course bị deny |
| `R-03` | Worker dùng DB account đọc mọi tenant | Scope IAM/DB và tra authoritative job | Job giả tenant không đọc được dữ liệu |
| `R-04` | Worker tin message có `tenant_id` | Producer identity, schema, idempotency, lookup job | Message sai tenant bị quarantine |
| `R-05` | URL 48 giờ chưa có phân tích rủi ro | Giới hạn TTL, object/method, cơ chế thu hồi phù hợp | URL hết hạn hoặc sai scope bị deny |
| `R-06` | Audit ghi best effort, có thể mất | Ghi intent bền và relay/đối soát theo contract | Crash/log outage không mất dấu mutation |
| `R-07` | DLQ replay thiếu kiểm tra | Replay có authorization, audit và dedup/state check | Event cũ không tạo export trái quyền |
| `R-08` | Runner PR giữ deploy credential | Tách untrusted build và trusted release | Code PR không lấy được credential |
| `R-09` | Chưa kiểm tra direct-origin backend | Network + workload identity + service authz | Header giả và route trực tiếp bị deny |
| `R-10` | Quota export chưa nêu | Per-tenant quota, backpressure | Tenant A không làm cạn tài nguyên B |

Mức rủi ro cần đánh giá theo tác động/khả năng tiếp cận; ví dụ này chưa có đủ dữ liệu để gán mọi mục một điểm số chính thức.

### 13.6. Quyết định cổng tham khảo

**Production release: BLOCKED** khi R-01/R-02/R-03 có thể dẫn tới xuất dữ liệu trái quyền và CI có credential phát hành rộng chưa được xử lý. Việc sửa URL hoặc thêm WAF không thay thế việc kiểm tra quyền theo resource.

**Design review: có thể CONDITIONAL** nếu nhóm đã chọn phương án kiến trúc đúng, ghi owner, deadline và cổng tự chặn production cho các control chưa triển khai. Không gọi trạng thái đó là “production secure”.

Nếu một tenant thiếu dữ liệu owner hoặc policy service lỗi, hệ thống nên **tạm dừng export nhạy cảm** trong phạm vi bị ảnh hưởng, không nới quyền toàn tenant. Rollback phải trở về phiên bản **đã được xác minh không mở đường BOLA**, không quay về backend legacy có authorization yếu chỉ để tăng availability.

## 14. Hồ sơ kết quả checklist và cơ chế quyết định

### 14.1. Mẫu một hàng evidence register

```yaml
# Bản ghi minh họa; thay bằng ID và dữ liệu có thật khi review.
check_id: "AZ-08"
boundary_id: "TB-DATA-01"
asset_id: "AS-01"
invariant: "Không có truy cập chéo tenant hoặc sai owner"
state: "FAIL"
finding_id: "R-01"
scope:
  service: "learning-api"
  environment: "staging"
  architecture_revision: "eduflow-v2"
  policy_revision: "authz-v7-demo"
evidence:
  test: "cross_tenant_grade_read"
  result: "unexpected_allow"
  artifact_digest: "sha256:EXAMPLE_ONLY"
owner: "Course Team"
next_action: "Thêm resource authorization và chạy negative test"
release_gate: "BLOCKED_FOR_PRODUCTION"
```

Tên và digest trên chỉ để minh họa, không có nghĩa một test đã thực sự chạy. Nếu chưa chạy, ghi `UNKNOWN / TO_VERIFY` thay vì tự điền PASS.

### 14.2. Checklist quyết định đóng review

- [ ] **GATE-01.** Có scope, architecture revision, DFD, assets và boundary register xác nhận được.
- [ ] **GATE-02.** Invariants có thể kiểm tra; mỗi invariant gắn enforcement point và owner.
- [ ] **GATE-03.** Tất cả boundary quan trọng có kết quả PASS/FAIL/UNKNOWN/N/A và bằng chứng.
- [ ] **GATE-04.** Không còn finding vượt ngưỡng blocker của tổ chức mà thiếu xử lý hoặc ngoại lệ hợp lệ theo policy.
- [ ] **GATE-05.** Negative, bypass, fault và concurrency tests quan trọng đã PASS tại cổng tương ứng.
- [ ] **GATE-06.** Unknown evidence không bị đánh dấu PASS; có owner, thời hạn và điều kiện tiếp tục rõ.
- [ ] **GATE-07.** Risk acceptance có đúng thẩm quyền, scope, residual risk, thời hạn và trigger đánh giá lại.
- [ ] **GATE-08.** Design gate không bị nhầm với release/deploy approval.
- [ ] **GATE-09.** Monitoring, audit, rollback và stop conditions được bàn giao cho owner vận hành.
- [ ] **GATE-10.** Có trigger mở lại review khi thêm entry point, thay policy, tenant model, data flow hoặc nguồn tin cậy.

### 14.3. Logic quyết định gợi ý

```text
function evaluate_secure_design(review):
    if scope_or_trust_boundaries_unknown:
        return BLOCKED("Không biết đầy đủ điều đang kiểm tra")

    if high_impact_unauthorized_allow_exists:
        return BLOCKED("Isolation/authorization invariant bị phá vỡ")

    if required_control_or_evidence_failed:
        return BLOCKED("Một cổng bảo vệ bắt buộc không đạt")

    if required_evidence_unknown_for_this_gate:
        return BLOCKED("Chưa đủ cơ sở chấp thuận cổng hiện tại")

    if approved_deferred_conditions_exist:
        require(each_condition.has_owner_deadline_and_next_gate)
        return CONDITIONAL("Chỉ tiếp tục trong phạm vi đã duyệt")

    if approvals_complete_and_reopen_triggers_defined:
        return CLOSED("Các điều kiện đã đạt trong scope/revision")

    return BLOCKED("Thiếu hồ sơ hoặc phê duyệt")
```

Pseudocode này không thay chính sách của tổ chức. Có thể cho phép phát triển tiếp với design gate `CONDITIONAL`, nhưng các bằng chứng còn thiếu phải được kiểm soát ở cổng sau **trước khi người dùng/production chịu rủi ro**.

### 14.4. Ghi nhận giới hạn, không công bố tuyệt đối

Một đánh giá PASS không chứng minh hệ thống “không thể bị tấn công”. Nó chỉ nói rằng **những invariants đã định trong phạm vi và tại phiên bản được xem xét** có bằng chứng phù hợp. Những thay đổi sau đó như thêm webhook, storage provider, quyền admin hoặc API mới có thể làm kết luận không còn đúng.

Để giảm nguy cơ sai lệch, thiết kế review phải có **delta review** và theo dõi drift, không chỉ phê duyệt một lần rồi bỏ quên.

## 15. Các sai lầm phổ biến khi đánh dấu isolation

| Nhận định sai | Vì sao chưa đủ | Kiểm tra đúng |
| --- | --- | --- |
| “VPC riêng nên service nội bộ đáng tin” | Có thể có workload bị chiếm hoặc route trực tiếp | Xác thực service và quyền action/resource |
| “Gateway đã authorize tất cả” | Worker, cron, batch hoặc direct-origin có thể bypass | Kiểm tra ở enforcement point cho mỗi side effect |
| “JWT hợp lệ nghĩa là truy cập tài nguyên hợp lệ” | Token không tự chứng minh owner/tenant | Resource-level authorization |
| “Tenant nằm chung DB là một trust domain” | Ranh giới logical dữ liệu vẫn tồn tại | Cross-tenant BOLA tests và quyền DB |
| “Có RLS nên không cần kiểm tra app” | DB owner/session context có thể bypass | Xác minh DB role, session context và policy thực tế |
| “Có TLS nên broker không cần source validation” | TLS từng hop không xác minh business event ở consumer | Broker ACL, producer identity và business state |
| “Message có job_id hợp lệ nên worker được làm” | Job có thể sai tenant hoặc đã bị thu hồi | Authoritative job lookup và revision |
| “Quyền service account lớn cho tiện xử lý” | Một lỗi làm ảnh hưởng nhiều tenant | Workload identity tách riêng và scope hẹp |
| “Bucket private là đủ” | Signed URL bearer có thể được chuyển tiếp | TTL, scope, quyền tải và revocation semantics |
| “Encryption giải quyết data isolation” | Dữ liệu được giải mã vẫn cần phân quyền | Authorization và quản lý khóa |
| “Container tách biệt nên không thể ảnh hưởng nhau” | Shared host/kernel/storage/credentials và quota vẫn là rủi ro | Runtime policy, resource limits, secret isolation |
| “Có logs nên audit đầy đủ” | Collector có thể lỗi hoặc event không ghi bền | Durable intent, source–sink reconciliation |
| “Test 200 thành công nên quyền đúng” | Không có negative/bypass coverage | Cross-tenant, wrong role, direct-origin tests |
| “Policy timeout có thể allow để tăng availability” | Mở quyền đúng khi thiếu control | Fail-safe với thao tác nhạy cảm |
| “PR merge nghĩa là build an toàn” | Code/dependency không tin cậy có thể tiếp cận release credentials | Trusted release workflow, artifact digest |
| “Đã ký kiểm tra nên không cần replay protection” | Message hợp lệ có thể bị gửi lại | Inbox/ledger/idempotency và revision |
| “Không có alert nghĩa là không có tấn công” | Blind spot, mất log hoặc thiếu signal | Telemetry coverage và freshness |
| “Có ngoại lệ nên coi finding đã sửa” | Risk acceptance không phải remediation | Residual risk, owner, expiry và status chính xác |

## 16. Phiếu tổng hợp nhanh trước kiến trúc review

Bảng dưới đây giúp reviewer tổ chức cuộc họp ngắn. Nó **không thay các mục chi tiết** phía trên; mỗi hàng phải dẫn về boundary register và evidence.

| Nhóm | Câu hỏi kết luận | Mục checklist |
| --- | --- | --- |
| **Scope & DFD** | Đã vẽ mọi đường dữ liệu, admin, async và bypass quan trọng? | SC, TB |
| **Identity** | Danh tính được xác minh tại điểm dùng, không tin header/claim tự khai? | ID |
| **Authorization** | Mọi ALLOW có cơ sở principal–action–resource–context hợp lệ? | AZ |
| **Tenant isolation** | Có negative test chéo tenant, cùng tenant sai owner và record thiếu owner? | AZ, DB, ST |
| **Network/runtime** | Một workload bị chiếm có bị giới hạn ingress/egress/secret/privilege? | NW, RT |
| **Messaging** | Producer được phép, consumer không tin payload mù quáng, replay an toàn? | MQ |
| **Storage/copies** | Cache, search, signed URL, backups, export và replication cùng bảo vệ dữ liệu? | DB, ST |
| **Secrets/build/control** | Code/identity ít tin cậy không tiếp cận release key hoặc cloud admin? | SK, CI, CP |
| **Fail-safe** | Khi thiếu policy/ownership/signature có mở quyền hay cấp dữ liệu? | FS |
| **Audit/operations** | Có bằng chứng đáng tin và có người chịu trách nhiệm khi mất control? | OB |
| **Verification** | Negative, bypass, fault, race và failover tests gắn đúng artifact? | T-01..T-22 |
| **Decision** | Findings, owner, residual risk và release gates rõ? | GATE |

### 16.1. Cách sử dụng trong cuộc review

1. Người sở hữu hệ thống trình bày **scope, assets và DFD** mới nhất.
2. Reviewer đi theo **từng boundary có khả năng tạo side effect**, không đi theo danh sách sản phẩm đã bật.
3. Với mỗi boundary, hỏi **điều gì phải luôn đúng**; chọn các ID checklist liên quan.
4. Truy xuất evidence và chạy hoặc lập kế hoạch negative/fault test cần thiết.
5. Với mục FAIL/UNKNOWN, tạo finding, owner, deadline và release gate cụ thể.
6. Đánh giá residual risk, các biện pháp phòng vệ độc lập và điều kiện dừng.
7. Ghi quyết định `CLOSED`, `CONDITIONAL` hoặc `BLOCKED` đúng phạm vi.
8. Sau deploy, đối chiếu policy/artifact thực tế và kích hoạt delta review khi giả định thay đổi.

### 16.2. Khi nào cần mở lại review?

- Thêm API, event producer, webhook, partner hoặc worker có thể tạo side effect mới.
- Đổi mô hình identity, token, role hierarchy hoặc nguồn policy.
- Thêm tenant/region, di chuyển database, cache, object storage hoặc xử lý dữ liệu mới.
- Tăng IAM permission, mở network/egress, bật runtime plugin, thay CI release workflow.
- Thay cơ chế ký/rotation, nguồn dependency hoặc trust roots.
- Gỡ security control, bật fallback mới hoặc phát hiện đường bypass.
- Có sự cố cross-tenant, lộ credential, audit tampering hoặc policy drift làm sai invariant.
- Hết hạn ngoại lệ hoặc mất hiệu lực compensating control.

Nếu có thể chứng minh phạm vi ảnh hưởng hẹp, thực hiện **delta review**; nếu không thể, cần đánh giá rộng hơn thay vì viện dẫn bản phê duyệt cũ.

## 17. Bài tập tự đánh giá

**Câu 1 — Một namespace riêng có đủ bảo vệ dữ liệu tenant không?**  
Không. Namespace là một lớp cô lập runtime/network trong những điều kiện nhất định, nhưng không thay kiểm tra owner/tenant ở API và database. Cần kiểm thử quyền thực tế cùng service account, cache và object storage.

**Câu 2 — Nếu JWT có claim `tenant=A`, API có thể tin tham số `tenant=B` do client truyền không?**  
Không thể tự tin. API phải đối chiếu quyền của principal với resource và tenant có thẩm quyền, từ chối trường hợp trái phạm vi; đừng coi claim đơn lẻ là đầy đủ authorization theo resource.

**Câu 3 — Một broker private và mTLS có ngăn gửi lặp event không?**  
Không. Chúng chủ yếu bảo vệ đường kết nối/identity trong phạm vi cấu hình. Cần idempotency và state machine tại consumer để ngăn hiệu lực trùng hoặc event cũ ghi đè.

**Câu 4 — Test cross-tenant PASS ở staging có cho phép release production khi IAM production khác không?**  
Chưa đủ. Bằng chứng chỉ có giá trị với scope/artifact/policy được kiểm tra; phải xác minh môi trường đích hoặc giữ release gate chặn.

**Câu 5 — Nếu kho audit trung tâm lỗi nhưng outbox đã commit, business operation có thể hoàn tất không?**  
Phụ thuộc hợp đồng nghiệp vụ và policy. Nếu audit intent đã bền tại nguồn trong cùng transaction và chính sách cho phép relay trễ, có thể tiếp tục trong giới hạn; phải theo dõi backlog và không khẳng định sink đã nhận. Nếu bắt buộc có xác nhận ở sink trước một hành động, cần thiết kế và gate tương ứng.

**Câu 6 — Một finding được chấp nhận rủi ro có thể ghi `FIXED` không?**  
Không. Risk acceptance xác định ai tiếp nhận rủi ro còn lại trong scope/thời hạn; nó không chứng minh nguyên nhân đã được sửa.

## Kết luận

**Checklist trust boundary và isolation** biến các nguyên tắc thiết kế an toàn thành bộ câu hỏi có thể kiểm chứng trên hệ thống thực. Bảo vệ tốt không chỉ là có private network, JWT, mTLS, Kubernetes namespace hoặc mã hóa, mà là **xác định đúng nơi dữ liệu và quyền vượt miền tin cậy, ràng buộc mỗi quyết định với principal–action–resource–context, giới hạn đặc quyền và blast radius, xử lý thiếu bằng chứng theo hướng bảo vệ và kiểm thử những đường trái phép**. Với mỗi boundary, hãy lưu **asset, giả định, invariant, enforcement point, bằng chứng, owner và trạng thái**; mọi `UNKNOWN` quan trọng phải có kế hoạch xác minh, mọi `FAIL` vượt ngưỡng phải chặn cổng tương ứng. Khi review cả đường API, tenant, broker, worker, database, storage, CI/CD và control plane, đội kỹ thuật mới có cơ sở thực tế để giảm bề mặt tấn công và duy trì phòng vệ chiều sâu trước khi triển khai.
