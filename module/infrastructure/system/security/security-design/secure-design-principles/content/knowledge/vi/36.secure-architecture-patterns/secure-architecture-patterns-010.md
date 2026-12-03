# Khi pattern không phù hợp

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một **secure architecture pattern** được đánh giá cao vẫn có thể không phù hợp với bối cảnh, threat model, ranh giới tin cậy hoặc mục tiêu vận hành của một hệ thống cụ thể.
2. Phân biệt **pattern, nguyên tắc bảo mật, control, implementation và bằng chứng hiệu lực**; không nhầm việc triển khai một thành phần có tên “Zero Trust”, “API Gateway” hay “Service Mesh” với việc đã đạt mục tiêu bảo mật.
3. Phân tích **điều kiện tiên quyết, các giả định, giới hạn bảo vệ, failure modes, chi phí độ phức tạp, khả năng vận hành và rủi ro còn lại** trước khi chọn một pattern.
4. Nhận biết lúc nào microservices, service mesh, mTLS, central policy decision point, API gateway, WAF, CQRS/event sourcing, cache, bulkheads, circuit breakers, outbox/saga hoặc immutable backup **không giúp giải quyết đúng vấn đề** — thậm chí tạo thêm đường tấn công.
5. Thiết kế lựa chọn thay thế đơn giản hơn dựa trên **least privilege, secure defaults, defense in depth, complete mediation, trust boundaries, fail securely, isolation và economy of mechanism**.
6. Viết **Architecture Decision Record (ADR)** ghi rõ tại sao *không chọn* một pattern, tiêu chí chấp nhận, hậu quả vận hành, phương án dự phòng và tín hiệu khiến quyết định cần được xem lại.
7. Xây bộ **negative/integration/fault-injection tests và architecture fitness functions** chứng minh bất biến bảo mật được thực thi ở nơi có side effect, kể cả khi một pattern trung tâm bị bypass hoặc ngừng hoạt động.
8. Đánh giá tradeoff giữa **confidentiality, integrity, availability, privacy, performance, chi phí, khả năng phục hồi, vận hành và tốc độ thay đổi** mà không tuyệt đối hóa một khẩu hiệu kiến trúc.

## 1. Tình huống mở đầu: thêm nhiều lớp nhưng vẫn hở quyền

Một công ty SaaS dùng kiến trúc sau:

```text
Mobile + Web + Partner API
            |
            v
        [WAF]
            |
       [API Gateway]
            |
      [Service Mesh mTLS]
            |
   +--------+---------+
   |        |         |
Users     Orders    Export Worker
   |        |         |
   +----- Shared Database
```

Nhóm kiến trúc giải thích: “Hệ thống có WAF, API Gateway, Zero Trust, mTLS và microservices, vậy đã phòng vệ chiều sâu.” Nhưng người dùng tenant A gọi `GET /orders/{id-of-tenant-B}` qua Gateway hợp lệ. Orders Service chỉ kiểm JWT đã xác thực, không kiểm `order.tenant_id` và quyền trên chính order. Kết quả: **BOLA — broken object-level authorization**.

Trong một incident khác, Gateway/PDP không hoạt động, toàn bộ API quan trọng ngừng phục vụ. Để xử lý, vận hành bật cờ `AUTHZ_BYPASS=true` ở một worker. Một service có credential database rộng đọc được dữ liệu mọi tenant, không cần đi qua Gateway.

Hệ thống có nhiều thành phần bảo mật nhưng:

- **Điểm tạo side effect không kiểm quyền tài nguyên.**
- **Các pattern trùng lớp bảo vệ tại ingress**, trong khi internal/worker path thiếu control.
- **Chung database credential làm tăng blast radius.**
- **Control tập trung thành single point of failure**, thúc đẩy phương án chữa cháy fail-open.
- **Độ phức tạp khiến khó kiểm đủ các đường vào**, gia tăng lỗi cấu hình.

> **Nguyên tắc:** Không chọn pattern vì nó nổi tiếng, vì xuất hiện trong sơ đồ của công ty khác hoặc vì một công cụ có nhãn “secure”. Chọn **đúng cơ chế bảo vệ cho đúng threat boundary**, với điều kiện tiên quyết có thể chứng minh và một cách vận hành an toàn khi lỗi.

## 2. Pattern, principle, control và implementation không phải một

### 2.1. Bốn lớp cần tách

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Secure design principle** | Điều gì phải được giữ đúng? | Least privilege, fail secure, complete mediation |
| **Architecture pattern** | Cách tổ chức thành phần/trách nhiệm thường dùng? | API Gateway, service mesh, outbox, sidecar |
| **Security control** | Mechanism nào ngăn/phát hiện rủi ro? | Resource-level PEP, network policy, rate limit |
| **Implementation** | Phần mềm/config nào hiện thực control? | Middleware, DB RLS, Kubernetes NetworkPolicy, OPA rule |

Một pattern có thể chứa nhiều controls; một control có thể hiện thực qua nhiều pattern. Ví dụ **mTLS** xác thực workload/channel và bảo vệ dữ liệu khi truyền, nhưng không tự kiểm **user có quyền sửa order X** hay không.

### 2.2. Pattern là giải pháp có điều kiện

Một mô tả pattern đúng cần ghi:

```text
Context                 : Bối cảnh áp dụng.
Problem                 : Vấn đề và threat cụ thể.
Forces                  : Ràng buộc và các mục tiêu xung đột.
Assumptions             : Những điều kiện phải đúng.
Mechanism               : Pattern thay đổi trust/control flow thế nào.
Protected invariant     : Điều không được phép xảy ra.
Failure semantics       : Hệ thống làm gì khi control lỗi.
Operational obligations : Ai vận hành, quan sát, rotate, test.
Tradeoffs               : Chi phí, latency, complexity và residual risks.
Alternatives            : Không dùng pattern hoặc dùng pattern đơn giản hơn.
```

Nếu không mô tả được **protected invariant**, việc gắn pattern vào sơ đồ thường là quyết định dựa vào tên gọi hơn là bảo mật.

### 2.3. Điều kiện đủ không phải điều kiện cần

Ví dụ: “Có thể dùng service mesh để đạt workload mTLS và policy enforcement nhất quán” **không** đồng nghĩa “muốn bảo mật thì mọi hệ thống phải dùng service mesh”. Một ứng dụng đơn khối với ít services có thể triển khai TLS, IAM, secrets management và authorization kiểm soát rõ, dễ audit hơn.

Ngược lại, tránh service mesh không miễn trừ nhiệm vụ bảo vệ các kênh service-to-service khi threat model đòi hỏi.

### 2.4. “Không phù hợp” khác “pattern xấu”

Một pattern có thể:

1. **Không cần thiết**: không có threat hoặc ranh giới cần giải quyết.
2. **Không giải quyết đúng vấn đề**: WAF không sửa BOLA.
3. **Thiếu điều kiện tiên quyết**: chưa có workload identities đáng tin để triển khai mTLS chính xác.
4. **Vượt năng lực vận hành**: chưa có owner cho rotation, PDP outage, certificate issuance.
5. **Phá mục tiêu khác**: cache ALLOW gây stale authorization; retry làm double payment.
6. **Quá phức tạp so với rủi ro**: thêm bốn control planes cho một monolith nhỏ.
7. **Đã có control tương đương, tốt hơn**: thêm layer mới chỉ nhân duplicate policies.
8. **Hợp lý về sau nhưng chưa ở hiện tại**: workload/traffic/risk chưa đạt điều kiện.

## 3. Thứ tự ra quyết định: từ threat model đến pattern

### 3.1. Đừng bắt đầu bằng danh sách công cụ

Một cuộc họp thiết kế thường đi sai hướng khi bắt đầu: “Chúng ta có nên dùng Zero Trust, service mesh và Kafka không?”. Nên bắt đầu:

1. **Tài sản** nào cần bảo vệ: dữ liệu khách hàng, tiền, khóa, API, tính sẵn sàng?
2. **Actors** nào có thể gây hại: anonymous, authenticated user, partner, admin, compromised workload?
3. **Trust boundaries**: bên ngoài → ingress, service → service, tenant → tenant, worker → storage, CI → production.
4. **Threat/abuse cases**: BOLA, SSRF, request smuggling, replay, data exfiltration, privilege escalation, DoS?
5. **Security invariants**: user A không đọc tenant B; retry không tạo thanh toán kép; policy outage không cấp quyền.
6. **Ràng buộc**: SLO, latency, RPO/RTO, số services, nhân lực SRE, compliance, budget, deployment cadence.
7. **Phương án nhỏ nhất khả thi** và các điểm kiểm chứng.
8. **Pattern** nào làm bất biến dễ đạt và dễ duy trì hơn?

### 3.2. Vẽ ranh giới trước khi vẽ sản phẩm

```mermaid
flowchart TB
    U["User / external client<br/>untrusted"]
    EDGE["Authenticated ingress<br/>coarse PEP"]
    API["Order API<br/>function + resource PEP"]
    JOB["Queue worker<br/>execution-time grant"]
    DB[("Tenant-scoped data")]
    EXT["Third-party payment provider"]
    AUD[("Protected security audit")]

    U --> EDGE
    EDGE --> API
    API --> DB
    API --> JOB
    JOB --> DB
    JOB --> EXT
    API -. "decision + outcome" .-> AUD
    JOB -. "decision + outcome" .-> AUD
```

Đây là **mô hình trách nhiệm**, không đòi một công nghệ cụ thể. Dù chọn gateway/mesh/monolith/queue khác nhau, **resource PEP tại API/data boundary và execution PEP tại worker** vẫn phải bảo vệ operation.

### 3.3. Invariants có thể kiểm thử

Ví dụ:

```text
I1: Verified tenant A cannot read/modify tenant B resources.
I2: DENY must happen before protected side effect.
I3: A queued command cannot create effect after grant expiry,
    except where explicitly permitted by an approved grant policy.
I4: Repeated payment command cannot double-charge.
I5: PDP unavailable never grants new high-risk permissions.
I6: The same principal/resource/action must not receive
    inconsistent effective policy due to unreviewed entry paths.
I7: No single compromised low-privilege service can decrypt all
    backups or issue production signing keys.
```

Kiểm được **I1–I7** quan trọng hơn việc có bao nhiêu boxes trong sơ đồ kiến trúc.

### 3.4. Đừng nhầm coverage với lớp chồng lên nhau

Ba firewall ở ingress **không đảm bảo** direct internal RPC, background worker, backup restore và database maintenance đều được bảo vệ. Một sơ đồ coverage tốt chỉ ra **từng entry point và điểm side effect**.

| Entry point | Nguy cơ riêng | Enforcement phải có |
| --- | --- | --- |
| Public REST | AuthN, injection, BOLA | Verified identity + function/resource PEP |
| GraphQL | Resolver bypass, field-level leak | Resolver/domain PEP + field/data scope |
| Internal gRPC | Compromised workload | Workload identity + action/resource policy |
| Queue worker | Forged/replayed jobs, stale grants | Producer verification + execution PEP |
| Admin CLI | Privilege escalation | JIT/SoD/approval/audit |
| Backup restore | Cross-tenant and secret exposure | Scoped restore authorization + isolation |
| CI deploy | Artifact substitution | Protected release identity + digest admission |

## 4. Chi phí và rủi ro của việc thêm pattern

### 4.1. Độ phức tạp là một phần attack surface

Một component mới có thể tạo thêm:

- Configuration/API secrets và trust anchors cần bảo vệ.
- Identity hoặc IAM permissions mới.
- Network ports, endpoints và management planes.
- Policy version, rollout và compatibility issues.
- Logs/metrics chứa dữ liệu nhạy cảm.
- Runtime dependencies và CVEs.
- Nơi phải rotate certificates/keys.
- Failure modes khi control plane mất kết nối.
- Bypass path khi các team dùng đường cũ.

Vì vậy **“thêm một lớp” không luôn tăng an toàn**. Một lớp có thể tạo nhiều rủi ro hơn giá trị giảm thiểu nếu vận hành sai.

### 4.2. Bốn loại chi phí cần cân nhắc

| Chi phí | Ví dụ | Dấu hiệu cảnh báo |
| --- | --- | --- |
| **Cognitive complexity** | Quy tắc AuthZ rải Gateway/mesh/service/DB | Reviewer không biết final authority ở đâu |
| **Operational complexity** | Certificate rotation, policy engine, sidecars | Không có owner/runbook cho outage |
| **Failure coupling** | Central PDP outage chặn mọi services | Team thường phải bật fail-open |
| **Security surface** | Agent có root/capabilities, management API | Control plane có quyền rộng và ít audit |

### 4.3. Đơn giản không có nghĩa ít bảo mật

Một **modular monolith** có resource-level authorization, test coverage, DB role hạn chế, TLS, audit và backups an toàn có thể ít rủi ro hơn hai mươi microservices không có ownership/identity/observability trưởng thành.

Ngược lại, một monolith chứa nhiều tenant data với admin credential chung và ít separation có thể có blast radius lớn. Phải phân tích **actual boundaries và effective permissions**, không chỉ kiến trúc hình thức.

### 4.4. Phần nào nên ưu tiên?

Ưu tiên các control:

1. Bảo vệ được bất biến rủi ro cao.
2. Đặt ở điểm thực thi không thể bỏ qua.
3. Có owner, test và failure behavior rõ.
4. Ít tạo thêm shared authority nhất.
5. Có thể rollout/rollback bằng evidence.
6. Tối ưu khả năng sửa lỗi khi hệ thống thay đổi.

## 5. Những câu hỏi phải trả lời trước khi áp dụng một pattern

### 5.1. Bộ câu hỏi lựa chọn

| Câu hỏi | Nếu không trả lời được |
| --- | --- |
| Threat nào được giảm và threat nào không? | Chưa đủ cơ sở chọn |
| Trust boundary nào được kiểm soát? | Dễ thêm pattern sai chỗ |
| Ai có quyền cấu hình/bypass control? | Có thể tạo privileged backdoor |
| Có entry point nào không đi qua pattern? | Incomplete mediation |
| Control có fail closed/fail secure không? | Có rủi ro availability hoặc fail-open |
| SLO/latency/RPO/RTO có chấp nhận được? | Dễ bị tắt control trong incident |
| Ai rotate certs/keys và nâng version? | Pattern khó vận hành lâu dài |
| Những dữ liệu nào vào log/telemetry? | Rủi ro privacy |
| Có test/monitor chứng minh hiệu lực? | Control theater |
| Phương án đơn giản hơn là gì? | Có thể đang overengineering |
| Điều kiện nào buộc reconsider? | Quyết định trở thành cố định vô hạn |

### 5.2. Một framework đánh giá tương đối

Để so sánh **các phương án đã đáp ứng security invariants**, có thể chấm theo:

```text
Candidate architecture:
  Effectiveness against actual threats
  Boundary/entry-point coverage
  Strength of failure semantics
  Operational complexity and ownership
  Latency/performance/reliability impact
  Privacy/data minimization impact
  Migration risk and rollback feasibility
  Evidence quality (tests, telemetry, audit)
```

Đây **không phải công thức số học tự cấp phép bỏ control bắt buộc**. Một phương án “rẻ và nhanh” không được chấp nhận nếu vi phạm hard security invariant. Weighted scoring chỉ hữu ích sau khi đã loại các phương án **không đạt điều kiện tối thiểu**.

### 5.3. Phân biệt hard constraints và tradeoffs

**Hard constraints** ví dụ: tenant A tuyệt đối không được xem dữ liệu tenant B; production deploy phải có approved source; secrets không lộ qua logs. **Tradeoffs** ví dụ: tăng vài ms latency để recheck ACL, chi phí giữ audit và độ dài của quy trình phê duyệt. Không đem hard constraint ra trao đổi lấy throughput mà chưa có risk authority và alternative control thích hợp.

## 6. Pattern không phù hợp: API Gateway như điểm kiểm quyền duy nhất

### 6.1. Gateway giải quyết tốt vấn đề nào?

Gateway thường hữu ích để:

- Thực hiện routing, AuthN, token verification và coarse function policy.
- Áp dụng rate limits, request size, quotas tại ingress.
- Chuẩn hóa TLS, logging, tracing, retries theo policy.
- Ẩn bớt cấu trúc upstream và bảo vệ public endpoints.

Nhưng Gateway không nhất thiết biết **order thuộc tenant nào**, user có ACL trên object cụ thể không, hoặc state của command đã đổi sau khi enqueue.

### 6.2. Khi không phù hợp

Không dùng Gateway như **nguồn authority duy nhất** khi:

- Có direct internal gRPC/CLI/worker paths không qua Gateway.
- Cần resource-level permission phụ thuộc trạng thái DB ở service.
- Endpoint xử lý batch với per-item ACL khác nhau.
- Quyền có thể bị thu hồi giữa admission và execution.
- Gateway chỉ kiểm role coarse trong token nhưng service sở hữu tài nguyên.

### 6.3. Phản ví dụ nguy hiểm

```ts
// KHÔNG AN TOÀN: Gateway đã xác thực JWT nhưng handler không kiểm owner.
app.get("/orders/:id", async (req, res) => {
  const order = await db.orders.findById(req.params.id);
  return res.json(order);
});
```

Nút thắt không phải thiếu thêm Gateway thứ hai, mà là **resource PEP tại data access**.

### 6.4. Phương án đúng

```ts
// Pseudocode; req.auth phải được middleware tin cậy xác thực.
app.get("/orders/:id", async (req, res) => {
  const principal = requireVerifiedPrincipal(req);
  const order = await db.orders.findScoped({
    orderId: req.params.id,
    tenantId: principal.tenantId
  });
  if (!order) return res.sendStatus(404);

  const decision = await orderPolicy.evaluate({
    principal,
    action: "order.read",
    order
  });
  if (decision.enforcement !== "ALLOW") return res.sendStatus(403);

  const safeDto = await orderViews.projectForPrincipal(order, principal);
  return res.json(safeDto);
});
```

**Pseudocode:** Scope theo tenant chưa chắc đủ nếu order có per-resource ACL; `orderPolicy.evaluate` phải thực sự kiểm và fail secure. Status 403/404 tùy API contract; không tiết lộ resource existence trái quyền.

### 6.5. Kết luận áp dụng

**Gateway hữu ích để chặn sớm ở ingress**, nhưng resource owner phải kiểm final permission. Nếu hệ thống nhỏ và chỉ có một backend, việc thêm gateway chuyên biệt có thể không đáng chi phí so với middleware/router có kiểm soát — điều kiện là các invariants vẫn đạt và có coverage.

## 7. Service Mesh và mTLS: tốt cho workload identity, không thay business authorization

### 7.1. Service mesh có thể giúp gì?

Tùy sản phẩm và cấu hình, service mesh có thể:

- Bảo vệ traffic service-to-service bằng authenticated/encrypted channels.
- Cấp workload identity và hỗ trợ certificate lifecycle.
- Cung cấp network-level service policy, telemetry và traffic management.
- Hỗ trợ rollout, timeout, retries hoặc circuit breakers.

Nhưng **dữ liệu đầu vào của mesh không luôn chứa business resource ownership, tenant ACL hoặc trạng thái giao dịch**. Một service đã xác thực danh tính vẫn có thể không được quyền làm mọi action trên mọi resource.

### 7.2. Bối cảnh không phù hợp hoặc cần trì hoãn

| Bối cảnh | Rủi ro nếu ép dùng mesh | Giải pháp thay thế/cần bổ sung |
| --- | --- | --- |
| Một monolith và một DB trên mạng nhỏ | Control plane, sidecar và cert management quá phức tạp | TLS, IAM, workload role và service-side policy |
| Nhiều workload thiếu identity đáng tin | mTLS chứng thực một label không có nguồn bảo đảm | Chuẩn hóa issuance và workload identity trước |
| Phần lớn traffic bypass proxy | Policy trong mesh không bao phủ direct DB/egress paths | Inventory, egress control, service PEP |
| Team chưa có năng lực rotation/debug | Outage do certificate/control-plane | Runbooks, staging/canary, simpler TLS approach |
| BOLA/cross-tenant vulnerability | Mesh không biết object ACL | Resource PEP ở application/data layer |
| High-frequency low-latency path | Sidecar/hops làm tăng CPU/latency | Benchmark, chọn cơ chế transport có bằng chứng |
| Heterogeneous VMs/serverless chưa được hỗ trợ đầy đủ | Coverage không nhất quán | Phân loại enforcement và threat boundary theo runtime |

Không suy “không dùng mesh” nghĩa là bỏ mTLS. Có thể thực hiện **direct mTLS/library/gateway-controlled identity** nếu đủ khả năng quản lý certificates/trust.

### 7.3. Anti-pattern: mTLS identity = user authorization

```text
Service A (authenticated workload)
  -- mTLS -->
Service B
  [if certificate valid: allow read any customer]
```

mTLS chứng minh connection peer (trong giới hạn trust anchor/certificate validation), **không chứng minh** end-user, delegated action, resource ACL, tenant context hoặc business approval. B cần xác minh cả **workload principal** và **user/job grant** phù hợp.

### 7.4. Fail modes cần thiết kế

- Certificate hết hạn/clock skew.
- Identity issuer hoặc CA bị compromise.
- Control-plane outage và certificate renewal thất bại.
- Sidecar chưa ready nhưng ứng dụng đã nhận traffic.
- Traffic direct-to-IP/host networking bypass.
- Mesh policy khác nhau giữa clusters/versions.
- Node compromise có thể sử dụng workload identity trong thời gian còn hiệu lực.
- TLS termination tạo plaintext boundary bên trong host/proxy.

Một cơ chế “permissive mode” để migration có thể hữu ích theo kế hoạch, nhưng không được lặng lẽ trở thành production default nếu threat model yêu cầu strict mTLS.

### 7.5. Quyết định sử dụng

Chọn mesh khi **số workload, mức độ phân tán, identity needs và khả năng vận hành** đủ để lợi ích lớn hơn complexity. Nếu đã có mesh, vẫn phải kiểm **actual traffic capture, mutual authentication, authorization ownership và rollout drift**; một dashboard “mTLS enabled” không chứng minh mọi đường đi đều an toàn.

## 8. “Zero Trust” không phải một sản phẩm hoặc lời miễn trừ phân quyền

### 8.1. Nguyên lý cốt lõi

“Không mặc nhiên tin chỉ vì ở trong mạng nội bộ” là nguyên tắc hữu ích. Các quyết định truy cập nên dựa trên **identity, resource, action, context và policy đã kiểm chứng**, theo mức rủi ro, thay vì chỉ subnet.

### 8.2. Khi áp dụng khẩu hiệu sai cách

Ví dụ:

- Bắt mọi request qua một network gateway nhưng database maintenance path không được kiểm.
- Dán nhãn `zeroTrust=true` cho một cluster có service-account admin wildcard.
- Yêu cầu MFA liên tục cho service-to-service không có end-user context, trong khi không kiểm job grants.
- Tin một header `X-Zero-Trust-User` do client gửi.
- Dùng một vendor agent với privileges rất rộng mà không có audit.

Đó là **security theater**: có tên gọi nhưng không chứng minh ranh giới quyền.

### 8.3. “Always verify” không có nghĩa gọi central PDP mỗi byte

Complete mediation yêu cầu kiểm quyền thích hợp tại mỗi access/operation, nhưng không nhất thiết mỗi byte stream phải gọi remote PDP đồng bộ nếu có **capability/grant scoped, validity/expiry, cache rules và revocation semantics** được thiết kế đúng.

Nếu gọi PDP remote ở mỗi message và PDP outage ngừng toàn bộ xử lý, team có thể bật fail-open hoặc tạo cache vô hạn, làm rủi ro cao hơn. Cần chọn **authorization semantics và hiệu lực của kết quả** theo loại operation.

### 8.4. Áp dụng theo từng hành động

| Hành động | Cách kiểm phù hợp |
| --- | --- |
| Đọc một document | AuthN + function/resource ACL + tenant scope |
| Truy cập service nội bộ | Workload identity + action/resource policy |
| Stream dữ liệu lâu | Scoped session/capability + revalidation theo revocation contract |
| Async export | Admission permission + execution-time grant |
| Cấp admin role | Step-up/SoD/JIT + final PEP và audit |
| Decrypt backup | Scoped workload/KMS grant + protected approval |

**Zero Trust tốt nhất là một tập quyết định kiểm được**, không phải một thành phần thêm vào sơ đồ.

## 9. Central PDP/OPA/policy service: điểm hợp nhất hay điểm nghẽn?

### 9.1. Lợi ích khi phù hợp

Centralized policy decision point (PDP) có thể:

- Chuẩn hóa cách đánh giá chính sách.
- Dùng cùng logic giữa nhiều services.
- Version/review/test policy-as-code tập trung.
- Hỗ trợ quan sát decision/source, consistency và audit.

Nhưng **PDP đánh giá policy**, còn **PEP phải enforce**. Một PDP trả `DENY` mà API vẫn commit transaction không phải một hệ thống an toàn.

### 9.2. Các trường hợp không phù hợp

- Một ứng dụng nhỏ có vài hành động và policy domain rõ; gọi remote PDP cho mọi query có thể quá phức tạp.
- PDP không có attribute owner/tenant đáng tin, nhưng team vẫn tin `ALLOW`.
- Quyết định phụ thuộc trạng thái DB biến động nhanh, và PDP đọc stale attributes.
- Mỗi request cần hàng trăm checks với strict low latency, remote calls không đáp ứng SLO.
- Không có availability/error policy cho PDP outage hoặc split-brain policy versions.
- Mọi services phải trust một PDP account có quyền đọc dữ liệu nhạy cảm không cần thiết.
- Policy khó hiểu, owner không thể debug hoặc review changes.

### 9.3. Central engine nhưng distributed enforcement

```mermaid
flowchart TD
    G["Gateway coarse PEP"]
    A["Orders service resource PEP"]
    W["Worker execution PEP"]
    P["Versioned policy evaluation<br/>central PDP or local bundle"]
    ATTR["Authoritative attributes<br/>tenant, owner, grant"]
    DB[("Protected data")]

    G --> P
    A --> P
    W --> P
    P --> ATTR
    A --> DB
    W --> DB
```

Khi thiết kế, phải bảo vệ:

1. **Policy identity/version:** biết bản nào được thực thi.
2. **Input trust:** principal và resource attributes đáng tin.
3. **Decision semantics:** `PERMIT`/`DENY`/`NOT_APPLICABLE`/`INDETERMINATE`.
4. **Enforcement:** PEP chặn side effect và xử lý obligations.
5. **Failure:** timeout/network split/cache stale có behavior rõ.
6. **Audit:** phân biệt PDP evaluation, final PEP enforcement và business outcome.

### 9.4. Local policy bundles khi remote PDP không phù hợp

Một số hệ thống có thể chạy local PDP/policy bundle đã được ký và versioned, giảm network latency/dependency. Nhưng cần:

- Xác minh nguồn và integrity của bundle.
- Rollout/invalidation/expiry và max-staleness rõ.
- Cơ chế revoke quyền nhạy cảm.
- Theo dõi drift giữa nodes.
- Fail secure khi bundle không hợp lệ/đã hết hiệu lực.

**Không tự cho phép cache ALLOW mãi mãi** vì “PDP unavailable”.

### 9.5. Một ví dụ fail-open nguy hiểm

```ts
// KHÔNG AN TOÀN: PDP outage tự mở quyền đọc dữ liệu nhạy cảm.
async function canExport(actor: Actor, resource: Resource) {
  try {
    return await pdp.permit(actor, "document.export-bulk", resource);
  } catch {
    return true;
  }
}
```

Thay thế:

```ts
// Pseudocode: policy errors không cấp quyền mới.
async function requireExportAllowed(input: VerifiedPolicyInput) {
  const decision = await evaluateWithBoundedTimeout(input)
    .catch(() => ({kind: "INDETERMINATE"} as const));

  if (decision.kind !== "PERMIT") {
    await audit.emitDecision(input, decision.kind, "DENY");
    throw new AuthorizationDeniedError();
  }
  await requirements.requireAllObligations(decision, input);
  return decision;
}
```

Đây là pseudocode. Thực tế cần **durable audit semantics, validated decision source, atomic/TOCTOU protection và post-obligation final enforcement**. `PERMIT` chưa đủ khi MFA/approval obligations chưa được thỏa.

## 10. RBAC, ABAC và ReBAC: không chọn một mô hình vì “mạnh hơn”

### 10.1. RBAC có ưu và nhược riêng

**Role-Based Access Control** phù hợp khi permission groups ổn định, ownership đơn giản và review rights theo role rõ. Nhưng nó không tự phù hợp để biểu diễn:

- Tài nguyên của một tenant/owner cụ thể.
- Quan hệ user với từng document/project.
- Thời hạn, purpose, data classification và ngữ cảnh môi trường.
- SoD/approval thay đổi theo từng transaction.

### 10.2. “RBAC không phù hợp” không có nghĩa phải lập tức thay bằng ABAC phức tạp

Một hệ thống có vài roles nhưng cần tenant scope có thể giữ RBAC cho function và **bổ sung resource-level checks**. Việc triển khai một policy engine ABAC nhiều chục thuộc tính nhưng không có nguồn dữ liệu đáng tin/khả năng debug có thể tạo deny/allow sai.

### 10.3. ABAC khi attribute ownership rõ

**Attribute-Based Access Control** dùng attributes của subject/resource/action/environment. Nó hữu ích khi policies phụ thuộc classification, ownership và context, nhưng dễ gặp:

- **Attribute spoofing:** tin `X-Tenant-ID` hoặc claims chưa verify.
- **Attribute freshness:** role/revocation đã đổi nhưng cache cũ.
- **Policy conflicts:** nhiều rules không rõ precedence.
- **Performance:** PIP lookups nhiều hơn.
- **Explainability:** DENY khó hiểu khiến team bỏ policy.

### 10.4. ReBAC khi permission thực sự dựa trên graph quan hệ

**Relationship-Based Access Control** hữu ích cho “user là member của team có quyền với project chứa document”. Nhưng:

- Graph có thể lớn, update eventual consistency.
- Không được nhầm membership dự đoán với authority hiện hành.
- Cần kiểm inheritance, cycles, transitive grants và revoke semantics.
- Một relation check có thể không đủ cho data classification/MFA/SoD.

### 10.5. Mô hình kết hợp thường phù hợp hơn

```text
Function permission:
  role grants order.read

Resource permission:
  order.tenant == verifiedPrincipal.tenant
  AND allowedRelation(principal, order)

Context:
  order.state supports operation
  AND step-up/approval if risk policy requires
```

Điều cần giữ là **kết quả policy chính xác và enforce đúng boundary**, không phải “chọn một chữ viết tắt mới”.

### 10.6. Đừng tự xây engine quá linh hoạt

Một hệ thống nhỏ có thể bị overengineering nếu xây DSL policy, interpreter, cache, editor và authoring UI từ đầu cho ba roles. Nhưng **một loạt `if (isAdmin)` rải rác** cũng khó audit. Giải pháp thường là **library policy đơn giản, typed permissions, tests và một nơi chứa decision logic**.

### 10.7. Khi nên nâng mô hình

Xem xét ABAC/ReBAC hoặc PDP chuyên dụng khi:

- Quan hệ quyền phức tạp thật.
- Có nhiều services cần consistency.
- Policy ownership/attributes đã đủ trưởng thành.
- Có nhu cầu audit/version/test/review chuyên biệt.
- Performance và revocation semantics đã được kiểm nghiệm.

Không cần đổi toàn bộ architecture trước khi có bài toán thật.

## 11. Microservices: ranh giới deploy khác ranh giới bảo mật

### 11.1. Phân tách service có thể giúp isolation

Microservices có thể tạo:

- Ownership/deploy boundaries theo domain.
- IAM và data store scopes khác nhau.
- Isolation khi service bị lỗi.
- Khả năng scale các chức năng riêng.

Nhưng **chỉ tách process không tạo least privilege** nếu các services dùng chung credentials, network wildcard, database owner hoặc shared KMS key.

### 11.2. Khi microservices không phù hợp

| Tình huống | Rủi ro |
| --- | --- |
| Team ít người, domain chưa rõ | Distributed debugging, migration và vận hành quá tải |
| Các services vẫn dùng một DB credential | Không giảm blast radius, tạo cảm giác isolation giả |
| Nhiều giao dịch cần atomic consistency | Saga/compensation phức tạp, dễ phát sinh inconsistency |
| Không có tracing/auth context propagation | Khó điều tra và kiểm quyền nội bộ |
| Decomposition chỉ để “zero trust architecture” | Nhiều endpoints/mTLS certs/policies hơn mà không giải quyết threat |
| API contract thay đổi liên tục | Version skew, compatibility và rollback khó |
| SLO latency thấp | Nhiều network hops/partial failures |
| Security team chưa bao quát attack surface | Nhiều PEP/worker paths bị bỏ sót |

### 11.3. Modular monolith là lựa chọn hợp lệ

Một ứng dụng monolith có thể dùng:

```text
HTTP router
  -> verified identity middleware
  -> domain use-case boundary
       -> resource authorization
       -> state/transaction validation
       -> data access with scoped roles
  -> structured security audit
```

Nếu code ownership, module boundaries, DB roles, tests và audit được thực hiện tốt, đây có thể là lựa chọn an toàn, đơn giản hơn. Khi scale/team/domain tạo nhu cầu, có thể tách modules với **explicit contracts và controls đã có**.

### 11.4. Shared database dưới microservices

Ba services cùng có quyền `SELECT *` và `UPDATE *` trên shared DB không tương đương ba security domains. Một compromise của export worker vẫn có thể đọc dữ liệu billing. Để thực sự giảm blast radius, cần kiểm **database roles, schema isolation, network/service identity, KMS grants và authorization**.

### 11.5. Khi nên tách service vì bảo mật

Tách một capability đặc biệt nhạy cảm có thể đáng giá khi:

- Nó cần key custody/IAM riêng.
- Có dữ liệu classification khác.
- Các consumers được hạn chế qua typed API.
- Có đội vận hành và incident isolation độc lập.
- Business invariants có thể giữ qua boundaries.

Nhưng một “crypto service” với `decryptAny(ciphertext)` public nội bộ và shared admin role vẫn là **centralized exfiltration service**, không tự tạo security.

## 12. Network segmentation, air gap và “internal trusted zone”

### 12.1. Segmentation nên giảm blast radius

Microsegmentation/firewall policies có thể hạn chế đường lateral movement và egress. Cần xác định:

- Workload nào có thể nói chuyện với DB/KMS/backup/metadata endpoints?
- Có traffic bypass network policy như host networking, node-local processes, direct peering?
- DNS/service discovery cho phép caller chuyển sang địa chỉ không được duyệt?
- Network path thay đổi khi failover/migration không?

### 12.2. Khi network isolation không đủ

Nếu một internal API dùng `allowAllWhenPrivateSubnet` thì compromised pod trong subnet có thể gọi và lấy dữ liệu. Network topology **không thay identity và resource authorization**.

### 12.3. Air gap không giải quyết mọi threat

Air-gapped hoặc offline môi trường có ích cho một số threat rất đặc thù, nhưng:

- Update/vulnerability patches và incident response khó.
- USB/offline media/supply-chain vẫn là đường vào.
- Operator/admin privileges có thể rất lớn.
- Key distribution, backup và audit evidence có thể phức tạp.
- Nếu dữ liệu cần realtime integration, air gap có thể làm workflow không khả thi.

Không dùng “air gap” chỉ để tránh thiết kế TLS/AuthZ/secret handling ở hệ thống cần kết nối thực tế.

### 12.4. Egress controls phải xuất phát từ data flows

Một rule “deny all outbound” tốt nếu workload không cần outbound. Nhưng nhiều dịch vụ cần KMS, artifact update hoặc payment provider; việc mở lại wildcard `0.0.0.0/0` trong incident làm mất mục tiêu. Thiết kế **approved destination, identity, DNS behavior, emergency policy và observability**.

### 12.5. Isolation có thể làm availability tệ đi

Một service bắt buộc liên hệ control plane trên mạng tách biệt; khi link bị partition, service ngừng hoạt động. Cần quyết định **stale credentials/grants và fail-secure behavior** theo sensitivity, không mở kết nối không kiểm soát chỉ vì “network isolation gây outage”.

## 13. WAF, RASP và các lớp chặn đầu vào: khi đặt sai kỳ vọng

### 13.1. WAF có thể giảm một số lớp tấn công

WAF/edge filters hữu ích cho traffic patterns, signatures, volumetric controls và một phần input anomaly. Nhưng:

- Không có đầy đủ business context/resource ownership.
- Dễ có false positives/negatives.
- Không nhìn thấy toàn bộ internal paths hoặc encrypted application content ở một số cấu hình.
- Không thay parameterized SQL queries, output encoding, CSRF protections, authorization, rate limit theo actor/resource.

### 13.2. Khi WAF không phù hợp là phương án chính

- SQL injection trong một stored procedure do internal worker gọi.
- BOLA trên ID hợp lệ.
- Một admin role bị cấp quá rộng.
- SSRF từ service có thể truy metadata endpoint.
- Logic replay/double-payment.
- Data leakage từ backup restore.

WAF không thể hiểu đủ invariants nghiệp vụ để làm control duy nhất.

### 13.3. RASP/agents có rủi ro vận hành

Runtime agents có thể phát hiện/chặn một số hành vi nhưng:

- Có quyền/visibility sâu trong process.
- Tăng latency, compatibility risk, crash surface.
- Có thể tạo telemetry chứa secrets/PII.
- Policy/agent updates cần trust, pin, rollout.

Nếu team chưa có năng lực vận hành và yêu cầu không cần agent, phương án **secure code patterns + libraries + tests + least privilege** có thể phù hợp hơn.

### 13.4. Không tự động “cộng điểm bảo mật” vì nhiều filters

Nếu WAF, Gateway và RASP dùng cùng signature/rule thiếu business context, ba lớp đó có thể đều bị bypass bởi request hợp lệ về cú pháp nhưng trái authorization. **Defense in depth cần khác điểm rủi ro, không chỉ nhân cùng kiểm tra.**

## 14. Retry, backoff và circuit breaker: tăng availability nhưng có thể tăng thiệt hại

### 14.1. Retry giải quyết transient failures

Retry hữu ích cho timeout/network errors hoặc lỗi tạm thời. Tuy nhiên **một request thất bại ở client không có nghĩa server chưa thực thi**. Với lệnh thanh toán, tạo user, xóa dữ liệu hoặc cấp role, retry có thể tạo side effect lặp.

```text
Client sends payment #1
  -> Provider commits payment
  -> ACK lost
Client sees timeout
  -> Retry payment #2 with new command ID
  -> Provider commits second payment
```

### 14.2. Khi retry không phù hợp

- Operation **không idempotent**, thiếu stable command identity.
- External provider có **unknown outcome** và không có reconciliation.
- Retry một DENY/403 hoặc bad input vô nghĩa.
- Thời gian/credential đã hết hạn, nhưng hệ thống tiếp tục retry bằng stale approval.
- Retry storm có thể làm quá tải dependency đang suy yếu.
- Data access có side effect/hạn mức; retry vô hạn tăng cost hoặc abuse.

### 14.3. Idempotency là điều kiện bổ sung

```ts
// Pseudocode: key bắt buộc do use case xác minh, được scope theo
// principal + action + canonical business intent, không chỉ string.
async function chargeOnce(input: AuthorizedPaymentCommand) {
  const claim = await paymentCommands.atomicClaim({
    tenantId: input.tenantId,
    commandId: input.commandId,
    intentDigest: input.canonicalIntentDigest
  });
  if (claim.alreadyCommitted) return claim.recordedResult;
  if (claim.conflict) throw new IdempotencyConflict();

  const outcome = await paymentProvider.chargeWithStableKey({
    providerKey: claim.providerKey,
    amount: input.amount,
    currency: input.currency
  });
  return await paymentCommands.reconcileAndCommit(claim.id, outcome);
}
```

Đây là pseudocode: protocol thật cần xác minh **authorization trước side effect**, atomic claim, handling crash/timeouts và provider semantics. Idempotency key không tự bảo vệ nếu client dùng key mới tùy ý cho cùng business operation.

### 14.4. Circuit breaker không phải authorization control

Circuit breaker dừng gọi dependency liên tục khi có lỗi, giúp giảm quá tải. Nhưng nếu breaker mở và fallback trả:

```ts
// PHẢN VÍ DỤ: policy service lỗi thì cho quyền.
return policyCircuitBreaker.isOpen()
  ? {decision: "ALLOW"}
  : await policyService.evaluate(input);
```

thì pattern availability tạo **fail-open authorization bypass**. Với sensitive action nên có fail-secure policy, scoped approved capability hoặc chờ hệ thống phục hồi, không cho phép không kiểm.

### 14.5. Timeout/retry budget theo hành động

| Hành động | Retry/circuit strategy gợi ý |
| --- | --- |
| Read-only idempotent request | Bounded retry với backoff/jitter, điều kiện response phù hợp |
| Payment/cấp role | Stable command identity, result reconciliation, no blind retry |
| PDP evaluation | Bounded timeout; không default PERMIT; có policy cache semantics |
| Background export | Idempotent enqueue/execution, grant expiry, quota và cancel |
| Security audit mandatory | Outbox/receipt hoặc dừng operation theo approved failure policy |
| Noncritical telemetry | Bounded queue/drops observable, không ảnh hưởng quyền |

Đừng lấy một retry policy chung cho mọi HTTP method; semantics của operation quan trọng hơn method.

### 14.6. Hedged requests cũng có rủi ro

Gửi cùng request tới hai replicas nhằm giảm tail latency có thể phù hợp cho **pure reads**, nhưng với stateful mutations sẽ gây duplicate effects nếu thiếu atomic idempotency. Các replicas cũng có thể có **policy/data versions** khác nhau; cùng một user nhận kết quả trái ngược.

## 15. Bulkhead, rate limiting và load shedding: không phải lúc nào càng nhiều càng an toàn

### 15.1. Bulkhead giảm lan truyền lỗi

Bulkhead chia resource pool/concurrency budget để một workload không làm cạn hết năng lực hệ thống. Hữu ích khi có multi-tenant shared service, nhưng phải chọn **đơn vị isolation**.

Ví dụ: nếu mọi tenant cùng pool export, tenant A gửi hàng nghìn jobs có thể làm chậm tenant B. Một pool riêng theo risk/tenant class có thể giảm ảnh hưởng.

### 15.2. Khi cấu hình sai gây hại

- Mỗi tenant có pool cố định quá nhỏ khiến nhu cầu bình thường không đạt SLO.
- Tạo quá nhiều threads/queues gây memory exhaustion.
- Một “premium” tenant được bypass mọi rate limits.
- Rate limit chỉ theo IP; attacker đổi IP/tokens để vượt.
- Queue chứa plaintext PII chờ xử lý lâu, tăng retention/privacy exposure.
- Khi queue đầy, hệ thống mất audit mandatory events.

### 15.3. Rate limit không thay AuthZ

Một endpoint cho đọc document tenant B “chỉ 10 requests/phút” vẫn bị BOLA. Rate limit giảm tần suất khai thác chứ không cấp/kiểm quyền đúng tài nguyên.

### 15.4. Lựa chọn đơn vị quota

```text
Potential budget dimensions:
  principal / tenant / API key / workload
  action / data classification / resource cost
  request rate / concurrency / bytes / CPU / DB queries
```

Các metrics có scope cần được xác thực; không cho client tự khai `tenantTier=premium` để nâng quota. Cần chống account/region sharding nếu threat model có adversary phân tán.

### 15.5. “Fail open” khi quota store lỗi?

Một hệ thống có thể chấp nhận fallback bounded, locally enforced budget cho low-risk requests; nhưng với high-cost sensitive exports, khi không còn ngân sách có thể phải **defer**. Không có một câu trả lời toàn cục; phải document risk tier và tránh unlimited fallback.

## 16. Transactional Outbox: cần khi có dual-write, không phải thuốc chữa mọi thứ

### 16.1. Vấn đề dual-write

```text
API updates database
  -> commit successful
API publishes event to queue
  -> publish fails

Result:
  business state changed but no event delivered
```

Transactional outbox giúp ghi **business state và event intent trong cùng DB transaction** để một publisher truyền đi sau.

### 16.2. Khi pattern phù hợp

- Có transaction trong DB và cần phát event sau commit.
- Event quan trọng để đồng bộ workflow hoặc audit intent.
- Chấp nhận **at-least-once delivery**, cần consumer idempotency.
- Có owner vận hành outbox backlog, retention và retries.

### 16.3. Khi pattern không phù hợp hoặc chưa đủ

| Tình huống | Giới hạn |
| --- | --- |
| Chỉ có thao tác trong một DB transaction, không gửi event | Outbox thêm complexity vô ích |
| External provider effect không transaction cùng DB | Outbox không tạo atomic payment/provider call |
| Consumer không idempotent | Duplicate event có thể tạo duplicate side effect |
| Outbox publisher dùng quyền quá rộng | Compromise dẫn đến forged events |
| Business command đã bypass AuthZ trước outbox | Outbox ghi lại hành động sai, không sửa quyền |
| Audit log bắt buộc phải có receipt trước side effect | Cần rõ semantics, outbox local chưa chứng minh evidence đã đến independent sink |
| Cross-region restore làm mất outbox events mới | Cần recovery/reconciliation theo cutoff |

### 16.4. Một ví dụ SQL minh họa

```sql
BEGIN;

-- Authorization đã phải được kiểm trước khi vào transaction;
-- các state invariants quan trọng được kiểm lại ở thời điểm commit.
UPDATE orders
SET status = 'APPROVED',
    version = version + 1
WHERE order_id = :verified_order_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND version = :expected_version;

-- Chỉ chèn event khi update tác động đúng row được kỳ vọng.
INSERT INTO outbox_events (
  event_id, aggregate_id, event_type, payload_json
) VALUES (
  :stable_event_id,
  :verified_order_id,
  'OrderApproved',
  :minimal_event_payload
);

COMMIT;
```

**Pseudocode SQL:** cần kiểm số rows thực sự updated và rollback nếu không đúng, unique constraints, ACL và transaction isolation; không thực thi nguyên văn như một ví dụ production hoàn chỉnh. Payload event phải tối thiểu hóa PII.

### 16.5. Outbox không phải exactly-once end-to-end

Khi publisher gửi event rồi mất ACK, nó có thể gửi lại. Consumer phải xử lý **stable event identity, dedup/inbox** và idempotent effect. Một DB+queue system không tự có exactly-once business semantics chỉ vì đã dùng outbox.

### 16.6. Khi đơn giản hơn là tốt hơn

Nếu use case là “đổi status và trả response” trong cùng một DB, không có external consumers, một transaction + audit cùng boundary có thể đủ. Thêm queue/outbox/consumer để “chuẩn microservices” có thể tạo thời gian chờ, permissions mới và consistency risk không cần thiết.

## 17. Saga và distributed transactions: không phù hợp cho mọi invariant

### 17.1. Saga quản lý multi-step local transactions

Saga dùng các bước và compensations khi một business process trải qua nhiều services mà không có transaction phân tán chung. Nó hữu ích khi hệ thống chấp nhận **eventual consistency và các hành động bù có ý nghĩa**.

### 17.2. Compensation không phải undo

Ví dụ:

```text
Reserve item -> Charge card -> Send confirmation
                          |
                       Failure
                          v
             Refund card, release item
```

Một refund là **giao dịch mới**, không xóa dấu vết đã charge; email đã gửi không thể “rút khỏi hộp thư”. Một saga không bảo đảm atomicity kiểu “tất cả hoặc không gì xảy ra” của mọi external effect.

### 17.3. Khi saga không phù hợp

- Bất biến cần strict atomicity và các state updates vẫn nằm trong một DB.
- Compensating action không an toàn/khả thi (lộ secret, gửi email, xóa key).
- Không có identity/idempotency/retry semantics cho từng step.
- Mỗi bước được authorize lúc enqueue nhưng không revalidate tại execution theo policy.
- Compensation được thực hiện dưới quyền admin wildcard.
- Không có khả năng điều tra/quan sát partial outcomes.

### 17.4. Authorization của compensation

Một refund hoặc revoke grant có thể cần quyền khác với charge/grant. Không cho generic `saga-worker-admin` thực hiện mọi operation trên mọi tenant. Có thể dùng **scoped workflow grant** xác định compensation actions, expiry, requester và audit.

### 17.5. Orchestration và choreography

| Kiểu | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Orchestrated saga | State machine/control tập trung, dễ xác định owner | Orchestrator là authority/failure domain nhạy cảm |
| Choreographed events | Services ít coupled trực tiếp | Event loops, khó truy trace và kiểm permission |
| DB transaction đơn | Strong consistency, ít distributed states | Chỉ phù hợp khi data/operation nằm chung transaction boundary |

Không có kiểu nào mặc nhiên bảo mật hơn; so sánh qua **thực thi quyền, consistency, failure recovery và operations**.

### 17.6. Tránh phân rã chỉ để “đúng mẫu saga”

Nếu Orders và Inventory thực tế trong cùng module/DB và invariant yêu cầu atomic, tách thành hai services rồi viết 8 compensations có thể tăng failure surface. Bắt đầu bằng **domain boundary và consistency requirements**, không từ mong muốn áp dụng pattern.

## 18. CQRS và Event Sourcing: lịch sử phong phú đi cùng rủi ro quyền riêng tư

### 18.1. Khi có ích

**CQRS** tách mô hình command/write và query/read. **Event sourcing** lưu state như chuỗi sự kiện. Chúng có thể hữu ích cho auditability, lịch sử domain, nhiều read models và workflows cần replay.

Nhưng hai pattern **không bắt buộc đi cùng nhau** và không tự cung cấp authorization/immutability an toàn.

### 18.2. Khi không phù hợp

- CRUD đơn giản, không có nhu cầu audit/replay/read projections phức tạp.
- Team chưa có năng lực quản lý schema evolution, replay và snapshot.
- Quyền dữ liệu khác nhau giữa read models, khó giữ consistency ACL.
- Event payload giữ PII lâu hơn mục đích hợp lệ.
- Đọc event history tạo đường lộ secrets/tokens/các trường đã xóa.
- Replayed event kích hoạt provider call lần nữa.
- Command/permission checks không được re-evaluate ở đúng boundary.

### 18.3. Event log không tự là audit evidence bảo vệ

Một event store có thể chứa sự kiện do compromised producer phát, hoặc cho phép admin sửa/xóa. Để làm audit an ninh cần xem **producer identity, integrity, retention, access control và completeness**, không suy từ “append-only” marketing.

### 18.4. Replay phải không gây side effect ngoài ý muốn

```text
Domain replay:
  reconstruct state by applying events
  -> should not re-send emails/payments/webhooks

Live command processing:
  may produce side effects
  -> requires verified identity, authorization, idempotency
```

Tách rõ replay context khỏi live execution. Nếu event replay gọi provider thật, mỗi restore có thể trả tiền/lộ dữ liệu lần nữa.

### 18.5. Privacy constraints

Một event `UserAddressChanged(oldAddress,newAddress)` chứa thông tin cá nhân lịch sử; retention/erasure/correction phải được thiết kế ngay từ đầu. Không viết “event sourcing là bất biến, vì thế không bao giờ cần xóa dữ liệu” như kết luận chung.

Giải pháp tùy dữ liệu và nghĩa vụ có thể gồm minimal event payloads, cryptographic scope, retention segmentation, redaction/correction projections hoặc tách PII khỏi immutable domain events; mỗi giải pháp có tradeoffs về replay integrity.

## 19. Cache: cải thiện hiệu năng nhưng không thay nguồn quyền

### 19.1. Cache tạo khoảng cách giữa quyết định và hiện trạng

Cache authorization result hoặc resource data có thể giảm latency. Nhưng khi user bị revoke, cache còn `ALLOW` có thể tạo **stale privilege**.

```text
T0: User U has document.read permission; cache ALLOW
T1: Owner revokes U
T2: Cache still returns ALLOW for U
T3: U reads document after revoke
```

### 19.2. Khi cache không phù hợp

- Quyền thay đổi rất nhanh, cần revoke gần như ngay lập tức.
- Sensitive operations như grant admin/export-bulk không chịu được stale ALLOW.
- Cache key thiếu principal/tenant/action/resource scope.
- Có policy/data versions khác nhau giữa regions.
- Cache invalidation không được kiểm thử, TTL không có giới hạn.
- Encrypted data cache hoặc CDN trả dữ liệu của tenant khác.
- Cache fail-open khi PDP unavailable.

### 19.3. Cache key phải ràng buộc đủ ngữ cảnh

```ts
// Pseudocode: minh họa context identity, không phải hashing contract.
const authorizationCacheKey = {
  principalId: verifiedPrincipal.id,
  tenantId: verifiedPrincipal.tenantId,
  action: "document.read",
  resourceId: verifiedResource.id,
  resourceVersion: verifiedResource.aclVersion,
  policyVersion: currentPolicy.version,
  grantVersion: verifiedPrincipal.grantVersion
};
```

Với context còn phụ thuộc IP/device/classification/approval, cache key hoặc validity conditions phải phản ánh phù hợp. Không tin `tenantId` hoặc `policyVersion` do client tự gửi.

### 19.4. Cache data và cache decision có rủi ro khác

| Loại cache | Rủi ro |
| --- | --- |
| Public/static asset | Ít quyền nhưng vẫn cần integrity và privacy của metadata |
| Per-user response cache | Có thể serve data người khác nếu key sai |
| Authorization decision cache | Stale ALLOW sau revoke/policy update |
| Shared tenant query cache | Cross-tenant leak |
| CDN signed URL cache | Link bị share hoặc còn sau revoke |
| Session/token claims cache | Role/assurance đã thay đổi vẫn được tin |

### 19.5. Không cache nhầm cả lỗi

Một PDP timeout không phải `DENY because missing role`; cache kết quả `INDETERMINATE` như vĩnh viễn có thể gây outage, còn chuyển thành `ALLOW` thì fail-open. Define error caching policy và metrics theo risk.

### 19.6. Giải pháp thay thế

- Tối ưu query/policy local evaluation thay vì cache ALLOW kéo dài.
- Dùng resource ACL version/invalidation.
- Dùng scoped short-lived capability với clear revoke semantics.
- Cache các attributes ít nhạy cảm, recheck final decision.
- Partition caches theo tenant/user và sanitize vary keys.

Một hệ thống đơn giản có thể không cần distributed decision cache nếu authorization lookups đủ nhanh và đáng tin.

## 20. Encryption, field-level encryption và E2EE: chọn theo threat, không theo khẩu hiệu

### 20.1. Encryption không phải authorization

Mã hóa giúp bảo vệ dữ liệu trước một số đối thủ khi **chưa có khóa giải mã**, nhưng một service được quyền giải mã toàn bộ dữ liệu vẫn có thể lộ dữ liệu nếu resource authorization sai. Một database có encryption-at-rest vẫn có thể trả bản ghi tenant B cho user A qua một API BOLA.

### 20.2. Khi field-level encryption không phù hợp

| Bối cảnh | Rủi ro/đánh đổi |
| --- | --- |
| Dữ liệu không nhạy cảm và đã có controls phù hợp | Thêm key lifecycle/latency/complexity không cần thiết |
| Cần search/sort/aggregation trên ciphertext | Dễ tạo giải pháp rò rỉ pattern hoặc decrypt quá rộng |
| Một KMS key dùng chung toàn hệ thống | Blast radius lớn, không đạt isolation mong muốn |
| App cần decrypt mọi field ở mọi request | Field encryption có thể không giảm quyền của compromised app |
| Không có key rotation/recovery process | Availability risk khi key hỏng/mất |
| Log/backup vẫn chứa plaintext | “Field encrypted” không bảo vệ toàn vòng đời |

### 20.3. Khi end-to-end encryption có thể không phù hợp mục tiêu sản phẩm

**E2EE** có thể bảo vệ nội dung khỏi server nếu server thực sự không có keys. Nhưng các tính năng như server-side search, virus scanning, content moderation bắt buộc hoặc recovery có thể không hoạt động nguyên vẹn. Cần cân nhắc:

- Server có quyền đọc plaintext theo yêu cầu kinh doanh/pháp lý hay không?
- Key provisioning và thiết bị bị mất xử lý thế nào?
- Có cần multi-device sharing và delegated access?
- Metadata (sender, timing, size, relationships) vẫn có thể lộ?
- Có thật sự E2EE hay TLS + server-side decryption?

**Không quảng bá E2EE** nếu server/proxy/KMS operator thực tế có thể giải mã nội dung.

### 20.4. Pattern “encrypt everywhere” có thể che vấn đề

Nếu encrypt/decrypt ở cùng ứng dụng với cùng credential, kẻ chiếm ứng dụng vẫn đọc được dữ liệu. Cần xem:

- **Key authority** nằm ở đâu, ai decrypt được?
- Phân quyền keys theo tenant/data class hay chung toàn bộ?
- Logs, caches, backups và exports có plaintext không?
- Có quyền revoke/rotate, và tác động tới recovery?
- Khi KMS outage, có fail-secure thay vì dump plaintext ra disk?

### 20.5. Cách chọn theo trust boundary

```text
External channel confidentiality:
  -> TLS with certificate/hostname validation

Internal service-to-service confidentiality:
  -> authenticated transport + workload identity (mTLS if appropriate)

Storage theft threat:
  -> encryption at rest + key custody separation

Compromised DB operator threat:
  -> application/field encryption with keys outside DB boundary

Server must not read message content:
  -> correctly designed E2EE with device key lifecycle

Unauthorized user reading another tenant:
  -> resource AuthZ/tenant isolation (encryption alone not sufficient)
```

### 20.6. Không tự thiết kế cryptography

Một architecture pattern không phải lý do tự viết cipher, “hash password để encrypt” hoặc chọn nonce cố định. Dùng primitives/libraries đã được review, algorithm/key lifecycle có yêu cầu rõ, test failure/rotation và compromise scenarios.

## 21. Secrets Manager và centralized KMS: tập trung quyền có thể tăng blast radius

### 21.1. Central vault có lợi ích thực tế

Secrets manager/KMS có thể:

- Tách secrets khỏi source/repository và images.
- Dùng IAM để giới hạn đọc/giải mã.
- Hỗ trợ rotation, versioning và audit.
- Tránh truyền plaintext secrets thủ công.

Nhưng **một vault chung không tự bảo đảm secret isolation**, nếu mọi service có quyền `GetSecret(*)` hoặc admin tự cấp decrypt grant.

### 21.2. Khi pattern gây vấn đề

- Tạo shared highly-privileged service identity để “đọc tất cả secrets nhanh”.
- Mỗi request phải gọi KMS remote không có availability/latency design.
- Secrets được lấy xong ghi vào logs, startup command arguments hoặc diagnostics.
- Backup restore service có quyền decrypt production keys ngoài mục đích.
- Vault admin quản lý keys, secrets và audit mà không có SoD.
- Công cụ mới yêu cầu sidecar có quyền filesystem rộng.

### 21.3. Phương án ít quyền

```text
orders-service-prod:
  can read orders DB credential only
  can use appropriate KMS operation for orders data

export-worker-prod:
  can request scoped job secret/short-lived credential
  cannot list all secrets or decrypt backups

backup-restore-role:
  JIT access to approved backup key and isolated target
  requires case/approval and audit
```

Phân quyền theo workload/action/secret/environment, test **effective IAM** chứ không chỉ tên role.

### 21.4. Secret injection pattern

Inject lúc runtime có thể tránh đóng secrets vào image, nhưng vẫn có thể lộ ở **process env, filesystem mounts, memory dumps, logging và debug tools**. Chọn mechanism theo deployment threat model, TTL/rotation và khả năng audit. Không có “secret injection method tuyệt đối an toàn”.

### 21.5. Vault outage không cho phép dùng credential root

Có thể có short-lived cached credential hoặc emergency recovery path được phê duyệt trước cho vài operations, nhưng không tự thay bằng hardcoded superuser password trong config. **Fail secure** và tránh mở quyền không giới hạn khi dependency quản lý khóa lỗi.

## 22. Immutable backup/WORM và append-only audit: ưu điểm không biến thành chân lý

### 22.1. Immutability giúp chống một số threat

Backup không sửa được trong retention giúp chống một số thao tác xóa/sửa do ransomware, operator error hoặc privileged account. Append-only audit có thể cải thiện integrity và incident evidence.

### 22.2. Khi không phù hợp hoặc cần điều kiện

- Retention “mãi mãi” không có căn cứ, gây privacy/storage risk.
- Không có phương án xử lý yêu cầu xóa/correction hợp lệ.
- Key admin có thể xóa key, làm WORM ciphertext vô dụng.
- Backup nằm cùng account/IAM và attacker vẫn có quyền xóa retention/policy.
- Không kiểm các replicas, object versions hoặc snapshots phụ trợ.
- Restore từ snapshot cũ có thể hồi sinh user/role đã revoke.
- Audit append-only chứa plaintext PII/secrets không có reader scope.

### 22.3. Pattern phải đi cùng lifecycle

```text
Data classification + backup purpose
  -> scoped backup and encryption/key policy
  -> bounded retention/immutability window
  -> independent storage/control-plane audit
  -> tested restore into isolation
  -> privacy/security state reconciliation
  -> expiry/hold review and verified deletion
```

### 22.4. “Immutable” không tự là “tamper-evident”

Tùy storage semantics, một admin có thể đổi retention ở một số mode hoặc tạo một object giả khác. Hash chain/checkpoint/signature và independent verifier có thể thêm bằng chứng, nhưng phải kiểm signer, completeness và rollback. Không coi `hashValid=true` do ứng dụng gửi là chứng cứ.

### 22.5. Không chọn WORM chỉ để “được nhiều điểm bảo mật”

Nếu dữ liệu ngắn hạn và backup phục hồi không yêu cầu retention khóa quá lâu, một **immutable window giới hạn**, backup account isolation và restore drill có thể phù hợp hơn. Lựa chọn phải cân đối ransomware detection window, RPO/RTO, privacy và chi phí.

## 23. Shared security library vs central service: đánh đổi phân phối và tập trung

### 23.1. Một library bảo mật dùng chung có ưu điểm

Một thư viện để verify tokens, canonicalize input, encode audit và enforce typed permissions có thể giảm lỗi lặp lại. Nhưng nếu mọi service tự pin phiên bản khác nhau và không có update ownership, library cũ có thể chứa lỗ hổng hoặc logic sai.

### 23.2. Khi library pattern không phù hợp

- Policy cần decision dựa attributes liên tục đổi và synchronization phức tạp.
- Nhiều ngôn ngữ/runtime không thể dùng cùng library.
- Một security fix phải rollout gấp đồng loạt nhưng update chậm.
- Teams bypass library để dùng API nội bộ.
- Library trả `ALLOW` mà không buộc caller enforce.

### 23.3. Central service cũng có tradeoffs

Một central policy service dễ cập nhật rules nhưng thêm:

- Network latency và availability coupling.
- Credentials, ingress protection, tenant data minimization.
- Cache/revocation và policy version drift.
- Split responsibility PEP/PDP.
- Single privileged service identity.

### 23.4. Hybrid approach

Có thể dùng **shared policy interfaces/types và validation libraries** với **policy bundle phân phối hoặc remote PDP** khi phù hợp. Security-critical decisions phải có rõ:

```text
verified identity
  + authoritative resource attributes
  + versioned policy evaluation
  + local PEP at side effect
  + bounded failures/cache semantics
  + decision/outcome evidence
```

### 23.5. Không để library tạo false confidence

Một function `requirePermission()` không đủ nếu developer có thể gọi data repository trực tiếp. Cần architectural guardrails: module boundaries, test coverage, database IAM, code review và negative tests với direct internal routes.

## 24. BFF, backend aggregation và “một lớp để mọi client tin”

### 24.1. Backend for Frontend (BFF) có thể giúp

BFF điều chỉnh API cho web/mobile, hạn chế client truy cập nhiều services trực tiếp và quản lý session/token handling tập trung theo UI context. Có thể giảm attack surface ở client.

### 24.2. Khi BFF không nên là control duy nhất

- Direct mobile/partner/CLI API vẫn tồn tại.
- BFF tự nhận `tenantId` từ client và không kiểm owner.
- Một shared BFF credential có quyền gọi mọi internal APIs.
- BFF cache response không vary theo actor/tenant.
- Resource owner không có PEP nên compromised BFF có thể đọc mọi dữ liệu.

### 24.3. BFF gây chồng lặp khi nào?

Một ứng dụng nhỏ đã có backend handler đơn giản có thể không cần một service BFF riêng; thêm hop/identity translation có thể tạo bugs và operational cost. Nếu nhiều clients có requirements khác nhau, BFF có ích **nhưng backend domain vẫn chịu responsibility của authorization**.

### 24.4. Token exchange cần scope

BFF nhận user token rồi gọi downstream bằng service token rộng có thể đánh mất user context. Thiết kế token exchange/delegation có **audience, subject, action scope, expiry và audit**; không chuyển `X-User-Id` như nguồn authority.

## 25. Shared database và data isolation patterns

### 25.1. Lựa chọn data layout phải theo threat/cost

| Data pattern | Lợi ích | Rủi ro nếu dùng sai |
| --- | --- | --- |
| Shared schema + tenant_id | Đơn giản, tiết kiệm | Mọi query phải scope đúng, một lỗi BOLA có thể xuyên tenant |
| Schema-per-tenant | Tách cấu trúc/permissions phần nào | Migrations/tenant routing phức tạp, DB admin vẫn thấy tất cả |
| Database-per-tenant | Có thể giảm blast radius, backup/retention độc lập | Cost/ops nhiều, shared control plane vẫn là điểm tập trung |
| Per-tenant key | Giảm một số decrypt blast radius | Metadata/WAL/shared backups vẫn chứa dữ liệu xen kẽ |
| Dedicated instance | Stronger workload isolation khi đúng cấu hình | Chi phí và quản trị tăng; admin/IAM có thể chung |

Không có data layout nào tự bảo đảm **resource-level ACL hoặc least privilege** nếu service dùng superuser credentials.

### 25.2. Khi database-per-tenant không phù hợp

- Hàng trăm nghìn tenants nhỏ, operational overhead vượt năng lực.
- Cross-tenant legitimate analytics cần xử lý có consent và data governance phức tạp.
- Provisioning/schema migration/backup restore chưa đủ tự động.
- Shared KMS/CI/admin account vẫn có quyền toàn bộ, không giảm threat mong muốn.

### 25.3. Khi shared-schema không phù hợp

- Tenant yêu cầu isolation rất mạnh, data residency, independent key/retention hoặc compliance.
- Rủi ro cross-tenant exposure cực cao, không chấp nhận shared blast radius.
- Có workload/resource constraints khác biệt cần tách môi trường.

### 25.4. Defense in depth ở data boundary

```sql
-- Minh họa query scope, không tự thay authorization policy.
SELECT order_id, amount, currency
FROM orders
WHERE order_id = :verified_order_id
  AND tenant_id = :verified_tenant_id
  AND status <> 'DELETED';
```

Ngoài query scope cần function permission, owner/resource ACL và DB role/IAM phù hợp. Nếu dùng RLS, phải kiểm **table owner/bypass privileges, session context trust và actual effective enforcement**.

### 25.5. Thay đổi kiến trúc data có rủi ro mới

Tách data store có thể khiến replication, backups và analytics pipelines cần cross-tenant access rộng hơn. Threat model phải bao gồm **batch exports, data migrations, CDC connectors, restore jobs và test environments**, không chỉ HTTP requests.

## 26. Defense in depth bị lạm dụng: khi chồng nhiều lớp cùng có một điểm mù

### 26.1. “Nhiều lớp” phải độc lập về điểm chặn và quyền

Ví dụ tốt:

```text
WAF           -> blocks some malicious ingress patterns
API Gateway   -> validates external token + coarse limits
Domain PEP    -> validates action + resource + tenant
DB IAM/RLS    -> reduces data access blast radius
Audit         -> detects missing/abnormal decisions
Backup policy -> contains recovery/compromise impact
```

Ví dụ không tốt:

```text
Gateway check header role=admin
Sidecar check header role=admin
Application check header role=admin

All three trust the same client-controlled header.
```

Ba lớp **cùng tin dữ liệu không đáng tin** không tăng mức đảm bảo đáng kể.

### 26.2. Common-mode failure

Các lớp kiểm tra cùng:

- Một IdP/CA hoặc signer bị chiếm.
- Một policy bundle lỗi.
- Một registry có artifact giả.
- Một DB root role quá rộng.
- Một configuration service có allow-all flag.
- Một logging backend bị tắt.

Số layers tăng nhưng **cùng một điểm hỏng**. Review phải xem trust root và quyền override chung.

### 26.3. Những tradeoffs phải đo

- Latency/CPU của mỗi lớp.
- False positives khiến người dùng tìm bypass.
- Khả năng debug 403/timeout.
- Độ trễ propagate policy/revocation.
- Certificate/key/secret rotation windows.
- Team ownership và incident runbooks.
- Logs chứa PII ở bao nhiêu nơi.
- Failure propagation khi dependency ngừng hoạt động.

### 26.4. Nguyên tắc economy of mechanism

Ưu tiên **một hệ thống dễ hiểu, có vài controls đúng boundary và được kiểm chứng**, hơn là thêm những proxies/agents/policies thiếu owner. Nhưng cũng không đơn giản hóa đến mức bỏ các independent controls đang cần để ngăn common-mode failures.

## 27. Architecture decision framework: khi nào loại một pattern?

### 27.1. Quy trình có thứ tự

```mermaid
flowchart TD
    START["Đề xuất pattern X"]
    THREAT["Xác định threat / asset / actor / boundary"]
    INV["Viết invariants và hard constraints"]
    MATCH{"X giải quyết trực tiếp<br/>threat/invariant?"}
    PRE{"Prerequisites, identity,<br/>owner, fail modes đạt?"}
    ALT["So sánh phương án<br/>nhỏ hơn hoặc không dùng X"]
    EVAL["Threat coverage + tradeoffs<br/>+ operational complexity"]
    TEST{"Có thể chứng minh bằng<br/>tests/telemetry/review?"}
    RECORD["ADR + rollout + rollback<br/>+ criteria to revisit"]
    REJECT["Không chọn X lúc này;<br/>giữ alternative controls"]

    START --> THREAT
    THREAT --> INV
    INV --> MATCH
    MATCH -->|"Không"| REJECT
    MATCH -->|"Có"| PRE
    PRE -->|"Chưa"| REJECT
    PRE -->|"Đạt"| ALT
    ALT --> EVAL
    EVAL --> TEST
    TEST -->|"Chưa"| REJECT
    TEST -->|"Có"| RECORD
```

**Không chọn lúc này** không có nghĩa đóng vấn đề. Nếu threat chưa được xử lý, phải chọn control khác hoặc đưa ra risk decision với authority phù hợp. Không được loại pattern chỉ vì “phức tạp” rồi để invariant bị vi phạm.

### 27.2. Ma trận đánh giá pattern theo mục tiêu

| Mục tiêu | Pattern có thể hữu ích | Khi không đủ/sai lựa chọn |
| --- | --- | --- |
| Chặn user đọc tài nguyên tenant khác | Resource PEP, DB scoping, RLS | Chỉ WAF/Gateway/mTLS |
| Service-to-service identity | mTLS/workload identity, IAM | Dùng IP allowlist làm AuthZ duy nhất |
| Hạn chế blast radius service RCE | Least privilege, segmentation, distinct DB roles | Microservices dùng shared root DB credential |
| Độ tin cậy khi DB commit + event | Transactional outbox | Eventual business effects cần strict atomicity |
| Lệnh thanh toán không chạy lặp | Idempotency, reconciliation | Blind HTTP retries/circuit breaker |
| Backup chống ransomware | Immutable storage, isolated copy, restore tests | Giữ vĩnh viễn không key/retention policy |
| Quản trị policy nhiều services | Versioned PDP/policy library + PEP | One remote PDP without failure/latency plan |
| Bảo vệ nội dung khỏi server | E2EE với key lifecycle | TLS termination rồi server decrypt |
| Ứng phó traffic abuse | Rate budgets, per-tenant quotas, WAF | WAF như authorization |
| Dev/test truy dữ liệu | Synthetic/masked fixtures + isolation | Restore production snapshot không kiểm quyền |
| Audit chính xác privileged actions | Protected decision/outcome events | Event sourcing log không provenance |
| Đổi behavior runtime có kiểm | Versioned policy rollout, canary | Feature flag allow-all không audit |

### 27.3. Dùng “kill criteria” trước “build criteria”

Một proposal nên có lý do **không nên dùng pattern**:

```text
Kill criteria for remote PDP:
  - No authoritative resource attributes
  - No fail-secure outage behavior
  - Latency budget cannot tolerate network hop
  - No service owners for policy bundle rotation
  - No negative tests for direct/internal bypass

Revisit trigger:
  - Multiple services need consistent complex policies
  - Workload identity and policy versions mature
  - Availability/caching/revocation contract validated
```

Tiêu chí loại phải có **bằng chứng định tính/định lượng**, không chỉ quan điểm chủ quan. Một số thiếu sót là điều kiện cần sửa trước khi chọn, không có nghĩa pattern đó bị cấm vĩnh viễn.

### 27.4. Quy tắc “smallest secure design”

Tìm phương án **đơn giản nhất vẫn đạt tất cả hard constraints**:

1. Dùng module boundary thay network boundary nếu trust/cost không đòi tách process.
2. Dùng TLS và direct workload IAM nếu service mesh chưa đem lại lợi ích đáng kể.
3. Dùng một DB transaction thay saga khi business state có thể atomic.
4. Dùng domain PEP trực tiếp thay remote PDP cho policy nhỏ, nhưng vẫn tập trung code/review.
5. Dùng cache ngắn/không cache cho quyết định quyền nhạy cảm.
6. Dùng targeted rate limits thay nhiều layers throttling không có budget owners.

**Không** dùng “đơn giản” làm lý do bỏ independent verification, audit hoặc data-layer controls đang cần.

### 27.5. Câu hỏi cost-of-change

Một pattern có thể phù hợp lúc triển khai nhưng đắt khi thay đổi. Hỏi:

- Sau 12 tháng, ai nâng version/rotate certificates?
- Nếu phải rollback config, có cách xác minh data/permissions không?
- Mỗi feature mới có cần đổi ba repositories/policies?
- Có lộ trình migration nếu team không còn vendor/technology support?
- Khi một dependency bị compromise, blast radius tới đâu?
- Ranh giới quyền có thể được kiểm tự động hay cần review thủ công vô hạn?

## 28. Failure semantics: pattern tốt trong ngày thường có thể rất nguy hiểm lúc sự cố

### 28.1. Năm trạng thái cần phân biệt

```text
HEALTHY        : control thực hiện đúng.
DENIED         : policy đã đánh giá và từ chối.
INDETERMINATE  : không đủ điều kiện để đánh giá.
UNAVAILABLE    : dependency/control không phản hồi.
UNKNOWN_EFFECT : chưa biết external side effect đã commit chưa.
```

Các trạng thái này **không được tự gộp thành ALLOW hoặc FAILURE rồi retry bừa**. Nhiều lỗi bảo mật xuất hiện khi code chỉ có boolean `allowed`.

### 28.2. Failure-policy matrix theo action

| Action | Control lỗi | Hành vi phải định nghĩa |
| --- | --- | --- |
| Public read | WAF/edge unavailable | Chọn bounded fallback phù hợp exposure, không giả user identity |
| Tenant document read | Resource PDP unavailable | DENY/defer hoặc valid scoped cache theo approved policy |
| Role assignment | Approval/step-up unavailable | Không tự cấp role; pending/retry sau |
| Payment | Provider timeout after send | UNKNOWN_OUTCOME + reconciliation, không blind duplicate |
| Backup decrypt | KMS denied/unavailable | Không dump plaintext sang nơi khác |
| Audit mandatory | Collector unavailable | Durable receipt/outbox hoặc block theo policy |
| Async export | Grant expired before execution | DENY/reapprove/cancel theo documented semantics |
| Policy rollout | New bundle invalid | Giữ known-good approved bundle trong bounded window, không allow-all |
| Canary | Metrics unavailable | Chưa đủ evidence để promote |
| Restore | Privacy ledger unavailable | Giữ restored snapshot isolation, không phục vụ stale PII |

### 28.3. Availability không phải lý do mặc định fail-open

Một đội chịu SLO cao có thể phát triển fallback **pre-authorized, scoped, time-limited** để xử lý khẩn cấp. Đó là thiết kế chủ động. Trái lại, `catch { return allowAll() }` là cấp quyền mới khi thiếu chứng cứ.

### 28.4. Chọn nơi fail-safe

Có thể:

- Chặn operation trước side effect.
- Giữ request/job ở trạng thái PENDING an toàn.
- Cho read-only degraded mode với dữ liệu public được xác minh.
- Phục vụ từ pre-approved safe snapshot khi không chứa quyền/dữ liệu nhạy cảm đã revoke theo contract.
- Dùng emergency path JIT với owner, TTL, scope và audit độc lập.

Hành vi phụ thuộc loại dữ liệu/operation; một fallback hợp lệ cho public metadata không áp dụng cho tenant export hoặc private keys.

### 28.5. Mục tiêu recovery phải kiểm trước

Một giải pháp “fail secure” khiến không thể phục hồi KMS/PDP và không có break-glass được thiết kế có thể thúc đẩy bypass ngoài quy trình. Cần **runbook, backup của policy/key material, dependency graph DR, restoration drills và game days**.

### 28.6. Chaos/fault injection là phần của kiểm chứng

Không đủ chạy happy path. Cần cố tình làm:

```text
PDP timeout
KMS read denied
Certificate expired
Mesh control plane partition
Queue duplicate/reorder
Storage conflict
Audit collector lost ACK
Cache version stale
Canary telemetry missing
Restore ledger unavailable
```

trong sandbox và kiểm **security invariant** chứ không chỉ “service vẫn trả HTTP 200”.

## 29. Phân tích một case: “áp dụng mọi pattern hiện đại” cho SaaS nhiều tenant

### 29.1. Hiện trạng hệ thống

Một sản phẩm quản lý hợp đồng có ba modules: Users, Documents và Exports. Khoảng vài nghìn tenant hoạt động, có operations:

- Đọc/sửa hợp đồng theo ACL dự án.
- Chia sẻ hợp đồng cho đồng nghiệp hoặc đối tác được duyệt.
- Export theo project và tenant.
- Worker thực hiện batch generation và gửi email thông báo.
- Backup/restore để đáp ứng recovery objectives.

Đề xuất của nhóm:

```text
Browser / Partner App
       |
      WAF
       |
  Global API Gateway
       |
  Service Mesh + central PDP
       |
  +----+------+----------+
  |           |          |
User MS    Doc MS    Export MS
  |           |          |
  +-----------+----------+
       Shared DB
          |
      Kafka cluster
          |
    Saga orchestrator
          |
     Export worker
          |
   Object storage + CDN

Additional:
  - Event sourcing for every record
  - Cached ALLOW decisions for 24 hours
  - WAF-based access rules
  - Shared DB superuser for all services
  - Retry every failed step automatically
  - Immutable backups forever
```

Team chưa có:

1. Một stable domain authorization API.
2. Workload identities và certificate rotation runbook.
3. Service owners cho mesh/PDP/Kafka.
4. Audit correlation giữa decision và data/export side effect.
5. Mô tả “một approved export” nghĩa là gì.
6. Idempotency, grant expiry hoặc revoke-in-flight semantics.
7. Data retention/privacy policy cho event log/backups.
8. Khả năng canary và rollback toàn bộ distributed workflow.

### 29.2. Câu hỏi bắt buộc trả lời

1. **Business invariant:** User A có thể lấy document của tenant B qua direct API hoặc queue không?
2. **Control ownership:** Gateway, mesh, PDP hay Documents Service quyết định final AuthZ?
3. **Trust boundary:** Một compromised export worker có thể đọc full shared DB không?
4. **Availability:** Nếu central PDP ngừng 30 phút, hệ thống tiếp tục thế nào?
5. **Data integrity:** Retry saga có thể gửi hai emails hoặc tạo hai exports không?
6. **Privacy:** Event log/backup chứa PII đã xóa được xử lý ra sao?
7. **Operational complexity:** Ai sẽ rotate keys, monitor mesh, replay outbox, migrate event schema?
8. **Alternative:** Modular monolith + domain PEP + outbox có đạt cùng invariants không?

### 29.3. Hai phương án có thể so sánh

**Phương án A: modular monolith + controlled worker.**

```text
HTTP API
  -> authenticated router
  -> domain modules (Users, Documents, Exports)
  -> resource-level policy
  -> bounded DB transactions + scoped data roles
  -> durable job/outbox only for real async processing
  -> worker with action-bound grant
  -> isolated object storage
```

**Phương án B: microservices + mesh + central PDP + event platform.**

```text
Gateway -> verified workload identities and mTLS
  -> independent domain services and scopes
  -> policy evaluation with local PEP at each side effect
  -> event platform + idempotent handlers
  -> separate DB credentials/storage by domain
  -> protected audit and observability
```

### 29.4. Khi phương án A có thể tốt hơn

- Domain nhỏ, đội vận hành chưa đủ để đảm bảo nhiều control planes.
- Các operations chủ yếu trong một DB transaction.
- Một background export worker là nhu cầu async chính.
- Authorization logic có thể được quản lý/test trong một domain boundary.
- RPO/RTO/scale phù hợp với architecture đơn giản.

A **không tự động an toàn**: vẫn cần least privilege, role separation, JWT validation, resource PEP, tenant scoping, safe outputs, bounded queue và audit.

### 29.5. Khi phương án B có thể đáng giá

- Nhiều nhóm sở hữu domains thực sự độc lập.
- Có yêu cầu scale và failure isolation khác nhau.
- Sensitive data/key boundaries cần separate workloads/accounts.
- Workload identity, runtime policy, service-to-service auth đã trưởng thành.
- Có đội SRE/security vận hành mesh/PDP/messaging với proven SLO/DR.
- Có khả năng test cross-service invariants, observability và incident response.

B vẫn phải có **resource PEP, scoped DB IAM, job grants và error semantics**, không thể nhờ mesh thay thế.

### 29.6. Kết luận case

Quyết định không thể suy chỉ từ số tenants hoặc số boxes. Một bước hợp lý có thể là:

1. Viết các domain invariants và ACL tests.
2. Sửa shared DB superuser, thực hiện tenant scoped access.
3. Chuẩn hóa AuthN/PEP và job grant.
4. Có outbox nếu thật sự dual-write, và idempotent worker.
5. Tách export workload nếu isolation/cost đáng giá.
6. Cân nhắc mesh/PDP/microservices sau khi có metrics, team và boundaries rõ.

Đừng triển khai pattern B để tránh sửa lỗi thuộc **resource authorization** của phương án A; lỗi đó sẽ theo sang B.

## 30. Bài thực hành: nhận diện pattern sai trong một bản thiết kế

### 30.1. Đề bài

Hãy xem xét proposal sau:

```text
Business requirements:
  SaaS đa tenant, hợp đồng có ACL
  2.000 exports/ngày
  Sensitive admin role changes
  Critical document availability
  Two deploys/ngày

Proposed controls:
  A. Global Gateway với role=admin header check
  B. Service mesh mTLS "thay thế mọi AuthZ"
  C. Central PDP gọi sync cho mọi DB row read
  D. 24-hour ALLOW cache để PDP timeout không ảnh hưởng
  E. Kafka + saga cho mọi command, kể cả local DB update
  F. Retry mọi 5xx với key mới
  G. CQRS/event sourcing chứa raw contract bodies forever
  H. WAF chặn IDOR/BOLA
  I. Shared superuser DB credential cho mọi service
  J. WORM backups không bao giờ hết hạn
  K. Signed URL export có TTL nhiều tháng
  L. Admin emergency switch "skip policy" không TTL
```

### 30.2. Nhiệm vụ

1. Phân loại mỗi đề xuất A–L thành **useful-if-configured, wrong-boundary, missing-prerequisites, unsafe-by-default, overengineered** hoặc **unacceptable** theo threat model. Có thể có nhiều nhãn.
2. Xác định protected invariant cho `contract.read`, `contract.export`, `tenant.role.assign` và `backup.restore`.
3. Vẽ luồng tối thiểu có AuthN → resource PEP → DB/storage boundary → audit.
4. Chỉ ra cách BOLA vẫn xảy ra dù WAF/Gateway/mesh hoạt động hoàn hảo.
5. Giải thích vì sao mTLS identity không tương đương end-user ACL.
6. Chọn remote PDP, local bundle hoặc shared policy library; ghi **failure behavior** cho từng option.
7. Thiết kế revoke/expiry semantics nếu giữ authorization cache.
8. Phân tích Kafka/saga có cần thiết cho một thao tác chỉ thay một row DB không.
9. Thiết kế lệnh export idempotent và execution-time authorization cho worker.
10. Đề xuất cách xử lý PII trong event log và backup retention.
11. Thiết kế admin break-glass có scope/TTL/SoD/audit.
12. Viết ADR chọn kiến trúc có mức phức tạp thấp nhất đạt hard invariants.
13. Đề xuất 12 negative tests và 6 positive tests.
14. Thiết kế canary rollout và rollback khi thay đổi policy/PDP.
15. Nêu điều kiện **khi nào nên xem lại** quyết định (tăng traffic, nhiều domains, regulatory isolation, security incident).

### 30.3. Hướng giải

| Đề xuất | Nhận định | Cách xử lý |
| --- | --- | --- |
| A Gateway tin header role | Không đáng tin; client có thể spoof | Verified principal + service PEP |
| B Mesh thay AuthZ | Wrong boundary | mTLS cho workload, domain PEP cho resource |
| C PDP sync mỗi row | Có thể quá tốn/fragile | Benchmark, policy semantics, local checks/bundles |
| D ALLOW 24h | Stale rights/revocation | Risk-bound TTL/invalidation hoặc không cache |
| E Saga mọi command | Overengineered | Một DB transaction khi đủ; outbox chỉ khi dual-write |
| F Retry key mới | Double effects | Stable command ID + reconciliation |
| G Raw event forever | Privacy/retention risk | Minimize events, lifecycle, replay-safe design |
| H WAF chặn BOLA | Không có business resource context | Resource ACL/tenant scoping |
| I Shared DB superuser | Blast radius lớn | Scoped workload roles/data isolation |
| J WORM mãi mãi | Privacy/cost/DR conflicts | Bounded retention, approved hold, restore privacy replay |
| K Signed URL dài | Capability leak/revocation risk | Short-lived scoped download grant |
| L Skip-policy vô hạn | Fail-open privileged backdoor | JIT emergency approval, TTL, audit, non-overridable limits |

### 30.4. Mô hình đích có thể kiểm

```mermaid
flowchart LR
    CLIENT["Client / partner"]
    INGRESS["Verified ingress<br/>rate/size controls"]
    DOMAIN["Domain use case<br/>function + resource PEP"]
    DATA[("Tenant-scoped data")]
    OUTBOX[("Durable outbox when needed")]
    JOB["Export worker<br/>JIT workload/job grant"]
    AUDIT[("Security decisions + business outcomes")]

    CLIENT --> INGRESS
    INGRESS --> DOMAIN
    DOMAIN --> DATA
    DOMAIN --> OUTBOX
    OUTBOX --> JOB
    JOB --> DATA
    DOMAIN -. "decision/outcome" .-> AUDIT
    JOB -. "execution/outcome" .-> AUDIT
```

Đây là **một phương án minh họa**. Không xác định trước phải là monolith hay microservices; quyết định giữ nguyên **trust ownership và side-effect checks** dù topology thay đổi.

### 30.5. Đầu ra cần nộp

- Threat model và trust-boundary diagram.
- Decision matrix gồm alternatives/tradeoffs/kill criteria.
- ADR với trách nhiệm PEP/PDP, authority và failure semantics.
- Security invariants có negative integration tests.
- Plan rollout/rollback, SLO và operational ownership.
- Rủi ro còn lại được ghi rõ (không giấu bằng câu “đã có Zero Trust”).

## 31. Kiểm thử âm tính: chứng minh pattern không tạo cảm giác an toàn giả

Một test `new Gateway() != null`, `meshSidecarReady=true` hay `PDP health=200` **không chứng minh** business resource được bảo vệ. Cần test trên chính **đường thực thi/side effect**.

### 31.1. Authorization, Gateway và service mesh

| STT | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| 1 | User tenant A đọc order ID của tenant B qua public Gateway | DENY/hidden existence; không đọc dữ liệu B |
| 2 | Same request đi qua GraphQL bypass REST route | Domain/resource PEP vẫn chặn |
| 3 | Internal mTLS-authenticated service gọi tài nguyên ngoài scope | Workload identity không đủ; resource AuthZ DENY |
| 4 | Queue event giả `isAdmin=true` | Worker kiểm verified grant, không chạy |
| 5 | Caller tự gửi `X-User-Id: admin` qua mesh | Không tin client header |
| 6 | Gateway disabled button/UI role check, direct API được gọi | Server PEP chặn |
| 7 | API Gateway token valid nhưng resource ACL thay | Recheck/conditional operation, không dùng token làm owner |
| 8 | PDP trả `PERMIT` nhưng obligation MFA chưa đáp ứng | Final enforcement DENY |
| 9 | PDP trả `NOT_APPLICABLE` | Không fallback ALLOW cho sensitive actions |
| 10 | PDP timeout | Fail-secure, có availability alert |
| 11 | PDP returns malformed/untrusted result | Không execute, audit reason an toàn |
| 12 | Policy bundle version cũ sau revoke | Stale version/TTL/invalidation test phát hiện |
| 13 | Mesh permissive mode cho plaintext direct path | Network-policy/identity gate phát hiện |
| 14 | Service mesh control plane bị mất | Không mở mTLS/AuthZ trái policy |
| 15 | Certificate hết hạn | Connection từ chối/rotation runbook hoạt động |
| 16 | AuthN peer qua mTLS nhưng user grant sai audience | DENY ở data service |
| 17 | Direct DB access bằng export-worker credential | Không có global table admin permissions |
| 18 | Một policy cho nhiều routes nhưng một route không gọi PEP | Integration/mutation test phát hiện bypass |
| 19 | Tenants khác nhau dùng cùng cached ALLOW key | Không leak data, cache scoping đúng |
| 20 | Public 404 dùng che resource existence | Audit phân biệt resource DENY và absence, không lộ nội bộ |

### 31.2. Reliability patterns và event-driven architecture

| STT | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| 21 | Provider commit payment nhưng ACK mất, client retry | Không double-charge |
| 22 | Retry cùng approval single-use qua hai workers | Atomic claim chỉ một logical effect |
| 23 | Retry `403` liên tục | Không gia tăng load hoặc mở quyền |
| 24 | PDP circuit breaker mở, service dùng allow-all fallback | Test phát hiện fail-open |
| 25 | Rate limiter store outage, export không có limit | Bounded/default-deny policy giữ |
| 26 | Tenant A spam queue làm tenant B outage | Bulkhead/tenant quotas bảo vệ theo SLO |
| 27 | Queue publisher gửi event duplicate sau lost ACK | Consumer dedup/idempotent effect |
| 28 | Outbox event không được phát sau business commit | Backlog/reconciliation alert |
| 29 | Event phát dù DB transaction rollback | Không có false business outcome |
| 30 | Saga worker compensation dùng shared superuser | Scoped grant và AuthZ kiểm |
| 31 | Saga replay gọi payment/email provider lần nữa | Replay-safe isolation và dedup |
| 32 | Orchestrator crash giữa external side effects | UNKNOWN state + recovery, không tự assume FAIL |
| 33 | Saga event đến sai thứ tự hoặc stale state | Version/transition validation |
| 34 | Event sourcing chứa raw PII quá retention | Lifecycle/privacy test phát hiện |
| 35 | CQRS query projection trả dữ liệu theo ACL cũ | Current resource policy hoặc safe version check |
| 36 | Bulkhead queue chứa PII quá hạn | Retention, access/cleanup kiểm |
| 37 | Hedged mutation gửi hai payment requests | Idempotency/guardrail chặn duplicate |
| 38 | Local DB operation được tách saga, một service lỗi | Chứng minh invariant hoặc từ chối design |
| 39 | Job grant hết hạn giữa enqueue và worker execution | Deny/cancel theo policy |
| 40 | Retry storm khi dependency giảm tốc | Budget/backoff/queue control bảo vệ availability |

### 31.3. Data, cryptography và operations

| STT | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| 41 | Encryption-at-rest có nhưng API BOLA | Test business AuthZ fail, không chấp nhận encryption như bù |
| 42 | E2EE claimed nhưng server decrypt được với shared key | Threat model/documentation test phát hiện claim sai |
| 43 | KMS outage, app ghi plaintext ra shared disk | Fallback policy chặn |
| 44 | Shared Secrets Manager role đọc toàn tenant secrets | Least-privilege IAM test FAIL |
| 45 | Backup “immutable” nhưng admin tắt retention | Effective provider semantics/SoD test phát hiện |
| 46 | Restore old snapshot hồi sinh user đã xóa | Privacy reconciliation gate chặn |
| 47 | Event log append-only chứa token/PII raw | Schema/redaction/retention gate FAIL |
| 48 | Audit event `DENY` nhưng business row đã đổi | Side-effect integration test phát hiện |
| 49 | Shared DB credential của microservice A đọc tables B | Database permissions chặn |
| 50 | CDN cache response dùng chung tenant A/B | Cache key/data scoping chặn |
| 51 | Signed URL quá hạn vẫn tải data | TTL/revocation control kiểm |
| 52 | Client đổi `tenantId` trong request để chọn DB schema | Authoritative routing/scope validation |
| 53 | Network firewall chặn public nhưng internal compromised pod gọi KMS | Identity/grant policy chặn |
| 54 | WAF chặn injection nhưng user đoán ID order khác tenant | Resource PEP vẫn DENY |
| 55 | RASP agent crash gây outage không có fallback | Availability/runbook test phát hiện |
| 56 | Policy cache outage, service dùng stale ALLOW mãi | Fail-secure/expiry behavior đúng |
| 57 | Secret injection ghi value vào process log | Secret scanning/runtime controls FAIL |
| 58 | Break-glass `skipPolicy` tồn tại sau incident | TTL/revoke/independent audit |
| 59 | CI deploy direct bypass review/attestation | Protected admission policy chặn |
| 60 | Restore test env gửi email/webhook production | Network egress restrictions chặn |

### 31.4. Architecture mismatch và common-mode failure

| STT | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| 61 | Gateway/mesh/service cùng tin một spoofed header | Trust-root review phát hiện |
| 62 | Mesh/PDP logs đều ở same mutable app DB | Audit independence/completeness được đánh giá |
| 63 | Central CA/PDP bị compromise, nhiều services bị ảnh hưởng | Blast-radius/incident plan và identity revoke |
| 64 | Policy giữa canary và production khác version | Drift metrics và tests có version |
| 65 | Sidecar bypass qua host-network/direct-IP | Network/PEP coverage checks phát hiện |
| 66 | Reviewer chỉ xem tên “Zero Trust enabled” | Evidence checklist không chấp nhận |
| 67 | Architect chọn 5-layer proxy không có SLO/runbook | Precondition gate từ chối rollout |
| 68 | Metrics collector chết nhưng error count=0 | Heartbeat/freshness alert |
| 69 | Critical pattern bị remove nhưng không test invariants | Architecture fitness gate FAIL |
| 70 | Feature mới tạo đường GraphQL/CLI không trong threat model | Coverage inventory/test phát hiện |
| 71 | Service đã tách riêng nhưng vẫn có DB superuser shared | Effective permission review FAIL |
| 72 | Pattern không còn owner sau reorganization | Governance review yêu cầu owner/escalation |
| 73 | Default “allow from private subnet” bật lại khi rollback | Fail-safe regression test chặn |
| 74 | Test chỉ HTTP 403, object đã được xuất trước đó | Side-effect assertion phát hiện |
| 75 | Untrusted deployment YAML khai `securityVerified=true` | Independent policy verifier không tin claim |

### 31.5. Positive tests: không làm hệ thống hợp lệ ngừng hoạt động

1. Người dùng đúng tenant và ACL đọc document thành công qua REST, GraphQL và mobile với cùng policy.
2. Workload được cấp grant đúng action/resource gọi internal API bằng identity đã xác minh.
3. PDP/mesh certificate rotation hoàn tất mà không tạo policy gap ngoài mục tiêu.
4. Policy thay đổi v42→v43 qua canary, drift được quan sát và rollback có kiểm soát.
5. Payment được gửi một lần dù HTTP response timeout và client retry cùng intent.
6. Export job hợp lệ có approval, grant, quota và output access với TTL đúng.
7. Outbox có duplicate delivery, consumer chỉ tạo một logical side effect.
8. Business update nằm trong một DB transaction hoàn thành mà không cần distributed saga.
9. Cache hiệu lực đúng principal/tenant/action/version trong giới hạn TTL đã duyệt.
10. Role bị revoke trước sensitive operation thì kết quả bị từ chối đúng policy.
11. WORM/backup restore trong DR an toàn và không phục hồi dữ liệu đã bị xóa vào active state.
12. Error paths giúp người dùng có quyền biết cách xin quyền hoặc retry hợp lệ, không có fail-open.
13. Monolith có module boundaries và scoped IAM đạt AuthZ/security invariants không cần mesh.
14. Microservices khi được chọn thật sự có distinct workload credentials và DB access boundaries.
15. Audit evidence nối được policy decision với business outcome trong incident.
16. Lỗi control plane tạo trạng thái PENDING/DEGRADED đúng semantics, có SLO/alert.

### 31.6. Ví dụ integration test: Gateway không thay resource PEP

```ts
describe("resource authorization across entry points", () => {
  it("rejects cross-tenant order read through public API", async () => {
    const actor = await fixtureUser("tenant-A", ["order.read"]);
    const before = await auditFixture.businessReadCounter("order-B-91");

    const response = await api.as(actor).get("/orders/order-B-91");

    expect([403, 404]).toContain(response.status);
    expect(await auditFixture.businessReadCounter("order-B-91"))
      .toBe(before);
    expect(await leakFixture.containsOrderBData(response)).toBe(false);
  });

  it("rejects same action from internal worker without job grant", async () => {
    const worker = await fixtureWorkload("export-worker-prod");
    const before = await storageFixture.exportedObjectsCount();

    const result = await internalApi.as(worker).requestExport({
      tenantId: "tenant-B",
      projectId: "project-B",
      approval: true,
      jobGrant: "self-declared"
    });

    expect(result.enforcement).toBe("DENY");
    expect(await storageFixture.exportedObjectsCount()).toBe(before);
  });
});
```

Đây là **pseudocode test**, không phải executable test suite; `fixtureUser`/`internalApi` là interfaces giả định. Một response 403 không đủ nếu data đã được đọc và rò qua logs/cache/provider trước khi DENY; phải dùng DB/storage/provider instrumentation có kiểm soát.

### 31.7. Ví dụ integration test: PDP outage không mở quyền

```ts
it("fails securely if policy evaluation is unavailable", async () => {
  await policyServiceSandbox.injectTimeout();
  const actor = await fixtureUser("tenant-A", ["document.export-bulk"]);
  const beforeJobs = await jobs.countForTenant("tenant-A");
  const beforeObjects = await objectStore.countForTenant("tenant-A");

  const response = await api.as(actor)
    .post("/exports", { projectId: "project-39" });

  expect([403, 503]).toContain(response.status);
  expect(await jobs.countForTenant("tenant-A")).toBe(beforeJobs);
  expect(await objectStore.countForTenant("tenant-A")).toBe(beforeObjects);

  const event = await auditFixture.findByTrustedRequestId(
    response.trustedRequestId
  );
  expect(event.evaluation).toBe("INDETERMINATE");
  expect(event.enforcement).toBe("DENY");
});
```

**Chú ý:** `403` hay `503` tùy contract, nhưng không được nhầm “không có policy decision” với “đã được phép”. Khi audit mandatory không khả dụng, test cần áp dụng đúng failure policy riêng.

### 31.8. Mutation tests để chống control theater

Trong sandbox được phép, thử cố ý:

- Bỏ resource PEP khỏi Orders Service.
- Đổi principal từ verified JWT context sang raw `X-User-Id`.
- Tắt execution-time grant check ở worker.
- Đổi `INDETERMINATE` thành `ALLOW` khi PDP timeout.
- Chuyển cache key từ actor+tenant+resource sang chỉ resource ID.
- Cho saga compensation dùng wildcard admin.
- Cho outbox consumer bỏ dedup.
- Cho Gateway từ chối nhưng DB operation đã commit.
- Thay DB role scoped thành superuser.
- Cho callback/replay gửi payment/email một lần nữa.
- Bỏ privacy replay trước restore promotion.
- Cho feature flag tắt resource-level authorization.
- Tắt verifier heartbeat và cho dashboard báo “healthy”.
- Thay image digest được canary bằng tag mutable ở production.

Bộ test phải phát hiện mutation làm vi phạm invariant. Nếu chỉ kiểm response hoặc status nhưng không kiểm side effect, kết quả có thể sai.

## 32. Fault injection: kiểm pattern dưới partial failure và thay đổi quyền

### 32.1. Các mốc lỗi có giá trị kiểm chứng

```text
T1: Client gửi request, Gateway xác thực thành công
T2: Gateway forward, service principal/resource context bị thiếu
T3: Service PEP gọi PDP, PDP timeout hoặc trả malformed decision
T4: PDP PERMIT, obligation/step-up chưa hoàn tất
T5: Quyền resource bị revoke giữa check và DB update
T6: Cache ALLOW stale, policy bundle v42/v43 cùng tồn tại
T7: DB update commit, outbox publisher chưa gửi event
T8: Queue gửi duplicate/reordered job
T9: Worker grant hết hạn khi bắt đầu execution
T10: External provider commit effect, ACK bị mất
T11: Circuit breaker mở trong lúc control service lỗi
T12: Rate-limit store không phản hồi
T13: Mesh certificate hết hạn, sidecar/control plane bị partition
T14: Network policy bypass qua host network/direct internal route
T15: Audit collector nhận event nhưng durable persist chưa xong
T16: Backup restore nhận snapshot cũ, privacy ledger không có
T17: Canaries chạy config/policy version khác production
T18: Production rollout nửa nodes, one zone lost
T19: Signer/deployer identity bị rotate hoặc suspected compromise
T20: Emergency access hết TTL giữa long-running operation
```

### 32.2. Với mỗi mốc, xác minh bốn chiều

| Chiều | Cần quan sát |
| --- | --- |
| **Security** | Không có ALLOW trái policy, dữ liệu không lộ, quyền không tự tăng |
| **Correctness** | Không double effect, business invariants giữ hoặc trạng thái UNKNOWN được reconcile |
| **Availability** | Degraded behavior đã duyệt; không outage vượt SLO mà không có escalation |
| **Evidence** | Decision, policy version, side effect và fault trace có thể đối chiếu |

Không đủ khi test chỉ nói “service phục hồi”. Phải hỏi **nó đã làm gì trong lúc lỗi**.

### 32.3. Thí dụ race giữa cache và revoke

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant C as AuthZ cache
    participant P as Policy authority
    participant D as Data store
    U->>A: Read doc-91
    A->>C: Get cached decision
    C-->>A: ALLOW (old policy version)
    P-->>C: Revoke/update invalidation delayed
    A->>D: Read doc-91
    Note over A,D: Nếu policy bắt revoke tức thời, đây là lỗ hổng
```

Test phải tạo thứ tự xảy ra thực, không chỉ gọi cache khi mọi thứ healthy. Giải pháp có thể gồm short-lived grants, version-bound decisions hoặc recheck tại data boundary; chọn theo revocation SLA đã định nghĩa.

### 32.4. Thí dụ data mutation sau policy check

```sql
-- Minh họa conditional update bảo vệ một phần TOCTOU.
UPDATE documents
SET sharing_state = 'PUBLIC',
    version = version + 1
WHERE id = :verified_document_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND owner_id = :verified_actor_id
  AND classification <> 'RESTRICTED';
```

SQL **không tự thay mọi business rules hoặc Approval/SoD/MFA**, và cần kiểm row count + commit/rollback đúng. Nó cho thấy policy cần **đụng tới trạng thái tại side effect**, không chỉ ở Gateway.

### 32.5. Test traffic bypass

Nếu mesh policy bảo vệ port A nhưng worker dùng port B trực tiếp, mTLS dashboard có thể vẫn xanh. Kiểm **network reachability + authentic caller + resource authorization** trên từng path. Không chạy các test gây gián đoạn production ngoài phạm vi được phép.

### 32.6. Controlled resilience drills

Một DR/game-day có thể mô phỏng PDP outage hoặc service mesh certificate failure. Chuẩn bị:

1. Synthetic tenants/records.
2. Isolated sandbox hoặc canary được ủy quyền.
3. Budget/timeouts để không gây cascading outage.
4. Predefined invariants và abort conditions.
5. Audit/reconciliation evidence.
6. Review và sửa runbooks sau diễn tập.

## 33. Migration: loại bỏ hoặc thay một pattern không phù hợp

### 33.1. Không gỡ pattern trước khi biết nó đang bảo vệ điều gì

Một team quyết định bỏ Gateway, mesh hoặc PDP để giảm latency. Nhưng nếu pattern đó đang là **chỗ duy nhất kiểm mTLS/authn/rate limits**, bỏ ngay có thể mở đường tấn công mới.

Trước khi thay:

- Liệt kê controls hiện tại và các trust boundaries chúng cover.
- Đối chiếu actual traffic và privileged entry points.
- Viết invariants/tests mà các controls phải giữ.
- Thiết kế replacement control ở điểm đúng.
- Review failure semantics và operational ownership.

### 33.2. Strangler migration có kiểm soát

```text
Old control path
  -> instrument/measure real coverage
  -> establish domain PEP/resource checks
  -> run negative tests against old and new paths
  -> canary new enforcement path
  -> reduce old dependency while monitoring
  -> retire old control only when replacement proven
```

Không để hai paths có policy khác mà attacker chọn con đường dễ hơn. Khi old/new cùng tồn tại, mọi sensitive action phải đạt **cùng security contract**, dù implementation khác.

### 33.3. Shadow evaluation có giới hạn

Một policy engine mới có thể chạy shadow:

```text
Effective policy v42 -> PERMIT (enforced)
Shadow policy v43    -> DENY (not enforced)
Comparison           -> DIVERGENCE
```

Log rõ `enforced=false` của shadow result, tránh tưởng policy mới đã chặn. Không cho shadow evaluation tạo side effects, leak PII hoặc tăng latency/risk vượt hạn.

### 33.4. Pattern removal phải có cleanup

Gỡ service mesh có thể để lại:

- Old service accounts/certificate grants.
- Orphaned network policies/proxy ports.
- Secrets/CA trust roots cũ.
- Monitoring rules thiếu owner.
- Routing aliases/legacy endpoints.

Gỡ event platform có thể để lại queues, DLQs, event payload PII, replica logs và replay commands. **Cleanup security surface** là một phần migration, không chỉ xóa deployment manifest.

### 33.5. Rollback không tái tạo bypass

Nếu policy v43 gây false DENY, rollback về v42 đã duyệt có thể phù hợp trong phạm vi risk đã xác định; không đặt `ALLOW_ALL=true`. Nếu đổi monolith sang microservices và cần rollback, data format/permissions/event state phải tương thích, tránh phục hồi credentials/ACL cũ.

### 33.6. Definition of Done khi loại pattern

1. Threat/asset coverage không giảm ngoài risk acceptance hợp lệ.
2. All entry points đều qua correct final enforcement.
3. Tests cho DENY/no side effects và valid ALLOW PASS.
4. Effective IAM/DB/KMS/network permissions vẫn least privilege.
5. Observability/alerts có owner và không tạo blind spots.
6. Outage/failure behavior đã được diễn tập.
7. Old control plane/credentials/roles được retire hoặc hạn chế.
8. ADR ghi lý do bỏ pattern và điều kiện xem lại.

## 34. Architecture Decision Record (ADR) mẫu

```text
ADR-151: Không áp dụng service mesh + central PDP + saga cho
         toàn bộ nền tảng trong giai đoạn hiện tại

Bối cảnh:
- Nền tảng SaaS đa tenant có Documents, Users và Export jobs.
- Nhu cầu chính là object-level authorization, bounded exports,
  tenant-scoped data access và async worker với grant.
- Đội vận hành nhỏ, chưa có workload identity/cert rotation SLO
  hay PDP policy distribution/runbook được kiểm chứng.
- Đề xuất thêm Gateway, mesh, remote PDP, CQRS và Kafka/saga
  nhằm tăng “mức Zero Trust”, nhưng nhiều controls mới không
  kiểm thực sự resource ownership hoặc side effects.
- Hiện tại có shared DB superuser credentials và legacy worker
  không kiểm resource grant; đây là rủi ro ưu tiên.

Mục tiêu:
- Authenticated principal A không xem/sửa tenant B resources.
- DENY/unknown policy không tạo sensitive business effects.
- Async export có scoped approval/grant/quota và idempotency.
- Runtime/build credentials có least privilege và audit.
- Đạt availability/SLO với đội hiện tại, có runbooks thực tế.
- Cho phép scale/refactor sau khi nhu cầu rõ và có evidence.

Quyết định:
- Sử dụng modular monolith/domain modules với verified identity,
  function + resource PEP ở các use-case/data boundaries.
- Gateway chỉ kiểm external AuthN, coarse quotas và routing;
  không được là nơi duy nhất xác định resource permission.
- Giữ TLS/authenticated service communication theo threat model,
  chưa đưa service mesh làm bắt buộc vì traffic/workload complexity
  và thiếu năng lực certificate/control-plane operations.
- Authorization logic được versioned/tested trong domain library;
  chỉ xem xét local/remote PDP khi policy graph complexity và
  consistency needs đủ lớn, có availability/revocation contract.
- Không dùng Kafka/saga cho local DB transactions; dùng database
  transaction. Với Export async: durable outbox/job queue, stable
  command identity, idempotent consumer và execution-time grants.
- Không cache ALLOW dài hạn cho privileged actions; selected
  low-risk read cache có principal/tenant/action/version/TTL scope.
- Mỗi service/worker có riêng DB/IAM roles, secret grants và
  network egress limits; bỏ shared superuser credentials.
- Backup/storage giữ encryption, limited retention, scoped restore
  access và security/privacy reconciliation khi recovery.
- Security audit ghi evaluation, final enforcement và business
  outcome; không dựa riêng vào WAF/Gateway/HTTP status.
- Thiết lập negative/integration/fault tests về cross-tenant,
  stale grants, provider timeout, duplicate queues, PDP outages,
  authorization cache và side effects.
- Có canary/rollout gates, protected IAM/policy changes, alerts,
  emergency JIT/break-glass và incident runbook.

Không chọn ở giai đoạn này:
- Mandatory service mesh với sidecar cho mọi component.
- Remote central PDP gọi sync cho mọi read/row.
- Microservices cho mọi domain module chỉ vì deploy isolation.
- Saga và CQRS/event sourcing cho local CRUD transactions.
- WAF như cơ chế chặn BOLA hoặc TLS như bằng chứng AuthZ.
- Cache ALLOW 24 giờ để che PDP unavailability.
- WORM backups vĩnh viễn không theo retention/privacy policy.
- Blanket encryption layer không có key boundary/use case.

Vì sao:
- Phương án chọn đạt hard invariants với ít state/control planes,
  dễ test/audit và có owner rõ.
- Resources/tenants nằm ở domain service; external edge/mesh
  không có đủ business context để enforce object-level ACL.
- Async jobs có nhu cầu dual-write thực nên chọn outbox, nhưng
  saga cho mọi command sẽ thêm partial failure không cần thiết.
- Maturity về identity, observability và SRE chưa đáp ứng
  safe operation của một distributed policy/control platform.
- Tránh common-mode failure và fail-open trong outage.

Đánh đổi:
- Modular monolith cần module boundaries/DB roles rõ, nếu không
  có thể có blast radius lớn khi process bị chiếm.
- Service-level independent scaling/deploy ít linh hoạt hơn.
- Nếu policy tăng độ phức tạp, domain library phải được maintain
  và rollout consistent across relevant entry points.
- Một số reads recheck ACL có thêm latency; cần benchmark/tối ưu.
- Không có mesh central traffic telemetry; phải đầu tư logging,
  TLS identity, service tracing và network controls phù hợp.
- Khi sau này tách modules, cần migration của data/permissions,
  contracts, tracing, queue và incident runbooks.

Tiêu chí chấp nhận:
- Cross-tenant/unauthorized reads và writes bị DENY trên REST,
  GraphQL, internal RPC, worker/CLI paths; không có side effect.
- Resource PEP/enforcement sử dụng verified actor, tenant,
  resource and policy versions, không tin raw client headers.
- Worker không dùng shared admin DB role; grant bind action,
  tenant/resource, expiry và executor identity.
- Duplicate/retried async requests không tạo double effects;
  unknown provider outcomes được reconcile.
- PDP/policy-store không available không tạo privileged ALLOW;
  fail-secure behavior có thể test được.
- Security audit/monitor phát hiện policy drift, direct PEP bypass,
  stale cache và mismatch giữa decision với business outcome.
- DR, cert/secret rotation và IAM changes có owner/runbooks.
- Thay đổi pattern không làm mất coverage/availability ngoài
  những rủi ro được phê duyệt.

Tín hiệu xem lại quyết định:
- Domain teams cần deploy/scale độc lập và số service tăng nhiều.
- Có clear security isolation requirements (KMS, sensitive data).
- Service-to-service identity/cert/policy operations trưởng thành.
- Authorization policy graph quá phức tạp cho domain library;
  remote/local PDP giúp nhất quán và có SLO kiểm chứng.
- Queues/external effects và failure domains thực tế đòi saga.
- Monitoring chứng minh độ phức tạp hiện tại lớn hơn alternatives.
- Compliance/availability/data residency requirements thay đổi.

Rủi ro còn lại:
- Monolith compromise có thể ảnh hưởng nhiều modules; dùng scoped
  DB/KMS IAM và segmentation để giảm blast radius.
- Signed, tested policy code vẫn có thể chứa logic bug; cần
  negative tests, policy review và audit.
- Service account/CI/control-plane compromise có thể vượt một số
  layers; cần SoD, short-lived grants và independent evidence.
- Domain growth làm thay đổi tradeoffs; không xem ADR là
  quyết định vĩnh viễn.
```

### 34.1. ADR là quyết định có thể thay đổi, không phải lệnh cấm công nghệ

ADR cần ghi **ngày, owner, trạng thái, context, alternatives, decision, consequences và revisit triggers** theo chuẩn nội bộ của tổ chức. Bản mẫu ở trên minh họa cấu trúc học thuật, không có nghĩa mọi SaaS đa tenant nên chọn monolith.

Một ADR chất lượng cần trả lời: “Nếu năm sau chúng ta có nhiều services và chính sách thay đổi liên tục, dữ liệu/telemetry nào chứng minh lựa chọn mới tốt hơn?”.

## 35. Checklist đánh giá một pattern có thật sự phù hợp không

### 35.1. Trước khi chọn

- [ ] Đã xác định cụ thể assets, actors, trust boundaries và threat/abuse cases.
- [ ] Security invariants được viết thành điều kiện kiểm chứng thay vì khẩu hiệu.
- [ ] Có phân biệt hard constraints và optional tradeoffs.
- [ ] Pattern được đề xuất thực sự giải quyết vấn đề tại boundary liên quan.
- [ ] Đã xác định threats pattern **không** giải quyết.
- [ ] Đã kiểm điều kiện tiên quyết: workload identity, policy data, owner, SLO, tooling.
- [ ] Có so sánh **không dùng pattern** và phương án đơn giản hơn.
- [ ] Đã ước lượng chi phí cấu hình, vận hành, version updates, cert/key rotation.
- [ ] Đã đánh giá risk do management plane, telemetry, shared secrets và additional endpoints.
- [ ] Có kế hoạch kiểm soát common-mode failures và shared trust roots.
- [ ] Có dữ liệu benchmark/traffic/workload thực, không chỉ ví dụ từ vendor.
- [ ] Pattern không được chọn chỉ vì tên “Zero Trust”, “microservice”, “mesh” hoặc “immutable”.

### 35.2. Identity, AuthZ và boundary coverage

- [ ] Verified principal/workload identity đến từ nguồn tin cậy, không từ raw client headers.
- [ ] Function permission khác resource-level/tenant permission và đều có enforcement.
- [ ] Gateway/WAF không được xem là nơi duy nhất quyết định resource ownership.
- [ ] mTLS workload identity không mặc nhiên thay delegated user/job grant.
- [ ] REST, GraphQL, gRPC, queue, CLI, cron, admin, migration có entry-point inventory.
- [ ] Các PEP được đặt tại hoặc trước actual business/data side effects.
- [ ] Có kiểm race/revocation giữa authorization decision và execution.
- [ ] Distributed policy có version/integrity/attribute freshness và drift handling.
- [ ] Không cache ALLOW nhạy cảm quá thời hạn/revoke semantics cho phép.
- [ ] PDP `NOT_APPLICABLE`/`INDETERMINATE`/timeout không tự cấp privileged ALLOW.
- [ ] Obligations/step-up/approvals được enforce, không chỉ có PDP PERMIT.
- [ ] DB/Storage/KMS IAM được scope, không dùng shared admin accounts để “đơn giản hóa”.
- [ ] Có tests direct-to-service/worker và resource BOLA bypass dù ingress filters hoạt động.

### 35.3. Data, cryptography và privacy

- [ ] Encryption at rest/transit/E2EE được phân biệt đúng, không gọi TLS là E2EE.
- [ ] Thư viện encryption/KMS đáp ứng đúng threat boundary và key authority.
- [ ] Keys có owner, rotation, revoke, recovery và audit phù hợp.
- [ ] Một compromised application không tự decrypt toàn bộ datasets/tenants nếu không cần.
- [ ] Data layout (shared schema/per tenant/db) được chọn dựa trên isolation/blast radius.
- [ ] RLS và query scoping được kiểm với effective database roles và tenant data.
- [ ] Shared data caches/CDN responses phân biệt principal/tenant/resource/versions.
- [ ] Event payloads, backup, audit/metrics không lưu PII/secrets quá mức.
- [ ] Retention/WORM đáp ứng recovery và privacy, có legal hold/correction/deletion xử lý đúng.
- [ ] Restore từ snapshot cũ kiểm security/privacy state trước khi phục vụ.
- [ ] Signed URLs và capabilities có scope/TTL/revocation semantics rõ.
- [ ] Logging/tracing/security agents không mở rò rỉ mới qua data classification.

### 35.4. Reliability và distributed consistency

- [ ] Bounded retry chỉ áp dụng operations có idempotency/reconciliation semantics thích hợp.
- [ ] Retry không tự biến timeout sau provider commit thành duplicate effect.
- [ ] Circuit breaker fallback không trả privileged ALLOW khi policy unavailable.
- [ ] Rate limits và quotas có actor/tenant/action/resource budget phù hợp.
- [ ] Bulkheads không tạo unbounded queues hoặc làm mất mandatory audit.
- [ ] Transactional outbox chỉ dùng khi có dual-write cần xử lý.
- [ ] Outbox consumer có idempotency/dedup và replay protection.
- [ ] Không nhầm outbox với exactly-once business effects hoặc provider atomicity.
- [ ] Saga chỉ được dùng khi multiple local transactions/compensation thực sự cần.
- [ ] Compensation cũng có authorization, scope, identity, audit và failure states.
- [ ] Event replay không gọi provider/payment/email như live command.
- [ ] CQRS projections không dùng stale ACL khiến unauthorized read.
- [ ] Event sourcing có policy về PII retention, schema evolution và integrity.
- [ ] Khả năng rollback/promotion được kiểm trong trạng thái mixed-version/partial rollout.

### 35.5. Operational prerequisites và failure semantics

- [ ] Có owner vận hành control plane, policy, certificates, secrets và incident response.
- [ ] Timeout, network partition, stale cache và invalid config có behavior được thiết kế.
- [ ] Có phân biệt DENIED, INDETERMINATE, UNAVAILABLE và UNKNOWN_EFFECT.
- [ ] Failure của PDP/IdP/KMS/audit không mở quyền không được kiểm chứng.
- [ ] Security-critical gate không được bỏ chỉ để đạt SLO ngắn hạn.
- [ ] Emergency/break-glass có JIT, TTL, scope, approver/audit và hậu kiểm.
- [ ] Certificate/identity/secret rotation có runbook và drill.
- [ ] Canary có metrics/health đầy đủ, không promote khi telemetry mất.
- [ ] Có rollback về known-good policy/artifact, không gỡ AuthZ/TLS để phục hồi nhanh.
- [ ] Khi một pattern bị gỡ, orphan credentials, routes, roles và control-plane APIs được cleanup.
- [ ] Phân quyền thay policy, signing/deployment, KMS và audit có SoD theo risk.
- [ ] Có capacity/resource budgets, cost và availability impact được chấp nhận.

### 35.6. Evidence và kiểm thử

- [ ] Negative tests kiểm unauthorized business **side effects**, không chỉ HTTP 403.
- [ ] Có tests cross-tenant, direct internal access, token spoofing, stale policy và grant expiry.
- [ ] Có concurrency tests cho approval consumption, idempotency và TOCTOU.
- [ ] Fault injection cover PDP outage, control plane split, queue duplicate, KMS failure.
- [ ] Tests chứng minh policy replacement không làm mất coverage.
- [ ] Positive tests chứng minh người dùng/workload hợp lệ vẫn làm được việc.
- [ ] Có runtime evidence về effective IAM/DB permissions và network reachability.
- [ ] Architecture fitness functions/CI gates phát hiện bypass khi route/worker mới được thêm.
- [ ] Policy decisions được liên kết với final enforcement và business outcomes.
- [ ] Monitor policy drift, missing PEP decisions, unusual privileged ALLOW và common-mode failures.
- [ ] Có heartbeat/freshness cho verifier/scanner/telemetry; không coi zero alerts là PASS.
- [ ] Đã ghi ADR với context, options, decisions, tradeoffs và revisit criteria.
- [ ] Nếu không chọn pattern, alternate controls có owner và verification, không để threat chưa xử lý.
- [ ] Security QA/refactor học thuật sẽ đánh giá tính đầy đủ/đúng đắn ở giai đoạn riêng, không thay technical readback.

## 36. Câu hỏi tự đánh giá

1. Vì sao một secure architecture pattern nổi tiếng vẫn có thể không phù hợp với hệ thống nhỏ?
2. Pattern, principle, security control và implementation khác nhau thế nào?
3. Một API Gateway có tự chống BOLA nếu service không kiểm resource owner không?
4. WAF giải quyết những loại threat nào tốt hơn và không giải quyết được threat nào?
5. mTLS xác thực điều gì; vì sao nó không tự chứng minh user có quyền đọc document X?
6. “Zero Trust enabled” có đủ là bằng chứng đạt object-level authorization không?
7. Vì sao nhiều lớp cùng tin một `X-Role` do client gửi không thực sự là defense in depth?
8. Một pattern mới có thể làm tăng attack surface qua những thành phần nào?
9. Khi nào một modular monolith có thể bảo mật hơn microservices?
10. Khi nào microservices thực sự giúp giảm blast radius?
11. Tại sao tách process nhưng dùng shared DB superuser không tạo security isolation tốt?
12. Những thông số SLO, rotation và team ownership nào phải kiểm trước khi triển khai service mesh?
13. Khi service mesh control plane lỗi, application nên xử lý thế nào để không mở quyền?
14. Workload identity khác end-user identity và delegated job grant thế nào?
15. Central PDP có lợi ích gì và tạo những single-point-of-failure risks nào?
16. PDP PERMIT khác final PEP enforcement ALLOW như thế nào?
17. `NOT_APPLICABLE` và `INDETERMINATE` có được coi là PERMIT mặc định không? Vì sao?
18. Khi một remote PDP gọi quá nhiều lần và gây latency, có những phương án thay thế nào?
19. Local policy bundle cần kiểm integrity/version và stale/revocation thế nào?
20. RBAC phù hợp khi nào; giới hạn khi cần quyền theo tenant/document cụ thể?
21. ABAC tạo những vấn đề nào về trust source và attribute freshness?
22. ReBAC nên được chọn khi nào thay vì chỉ dùng role đơn giản?
23. Vì sao một hệ thống nhỏ có thể không cần tự viết policy DSL toàn diện?
24. Complete mediation có nghĩa mọi byte phải gọi remote PDP không?
25. Kể các entry points ngoài REST web thường bị quên trong authorization architecture.
26. Network segmentation giảm lateral movement nhưng không thay resource AuthZ vì sao?
27. Một air-gapped hệ thống vẫn có những rủi ro supply-chain/physical/operator nào?
28. Tại sao “deny outbound” nhưng bỏ allowlist toàn cục khi outage có thể nguy hiểm?
29. Khi nào retry HTTP hữu ích; khi nào nó tạo double payment hoặc double role grant?
30. Tại sao timeout từ provider không chứng minh operation chưa commit?
31. Idempotency key có bảo vệ được nếu một actor cố dùng key mới cho cùng intent không?
32. Circuit breaker mở khi PDP unavailable có thể dẫn đến fail-open như thế nào?
33. Bulkhead/rate limit nên dùng đơn vị principal, tenant, resource hay IP theo tiêu chí nào?
34. Vì sao rate limit không sửa được một BOLA vulnerability?
35. Khi nào transactional outbox thực sự giải quyết một lỗi dual-write?
36. Outbox có tạo exactly-once external business effects không? Vì sao?
37. Một consumer nhận duplicate event cần làm gì để không thực hiện side effect hai lần?
38. Vì sao thêm outbox cho một DB transaction không có event consumers có thể là overengineering?
39. Saga giải quyết bài toán nào và vì sao compensation không tương đương undo?
40. Khi nào DB transaction đơn có thể tốt hơn orchestrated saga?
41. Vì sao compensation worker vẫn cần AuthZ và scoped grants?
42. CQRS và Event Sourcing có phải luôn cần triển khai cùng nhau không?
43. Lưu raw PII mãi trong event log gây những rủi ro nào?
44. Replay event sourcing nên xử lý external provider side effects ra sao?
45. Cache ALLOW gây stale authorization khi user revoke quyền như thế nào?
46. Một authorization cache key cần các attributes nào và vì sao?
47. CDN cache response thiếu tenant/principal vary có thể lộ dữ liệu ra sao?
48. Encryption-at-rest giúp gì và không thay resource authorization vì sao?
49. E2EE có những giới hạn nào cho server-side search, recovery và moderation?
50. Một KMS dùng chung có thể làm tăng blast radius nếu IAM cấp `Decrypt(*)` ra sao?
51. Khi nào field-level encryption chỉ thêm complexity mà không giảm threat thực?
52. Vì sao WORM backup bảo vệ ransomware nhưng gây tradeoff privacy/deletion?
53. “Immutable” và “tamper-evident” khác nhau ở thuộc tính bảo đảm nào?
54. Shared security library phù hợp khi nào hơn central policy service?
55. Một BFF có thể giảm attack surface nhưng vì sao không thay downstream AuthZ?
56. Database-per-tenant có tự bảo đảm tenant isolation khi cloud root account dùng chung không?
57. Khi nào shared-schema với correct RLS/PEP có thể phù hợp hơn database-per-tenant?
58. Một deny/error từ PDP khác provider UNKNOWN_OUTCOME ra sao?
59. Khi một policy engine ngừng hoạt động, những loại fallback nào có thể hợp lệ?
60. Vì sao security agent/RASP có thể tạo thêm privacy, latency và compatibility risk?
61. Nếu mesh, Gateway và app cùng tin một compromised identity issuer, vấn đề common-mode failure ở đâu?
62. “Zero security alerts” có thể là tín hiệu sai khi nào?
63. Làm thế nào phân biệt hard constraints với những tradeoffs có thể tối ưu?
64. Trong decision framework, vì sao nên có **kill criteria** trước khi chọn pattern?
65. Một ADR về “không dùng service mesh lúc này” cần ghi những điều kiện xem lại nào?
66. Khi gỡ một pattern cũ, vì sao cần xử lý orphan roles/secret/ports và kiểm coverage?
67. Nếu migration chạy old và new policy song song, làm sao tránh attacker chọn đường dễ hơn?
68. Một shadow policy evaluation cần log gì để không bị nhầm là final enforcement?
69. Negative integration tests nên kiểm thêm những side effects nào ngoài status 403?
70. Tại sao việc kiểm thử actual DB/IAM/network permission quan trọng hơn chỉ đọc sơ đồ?
71. Khi saga/queue retry sau revoke, những bất biến nào cần giữ?
72. Trong canary, điều gì xảy ra nếu telemetry không có dữ liệu?
73. Một lớp kiểm soát thêm vào có thể làm SLO kém khiến vận hành bật fail-open ra sao?
74. Nếu yêu cầu phục hồi hệ thống phụ thuộc chính KMS/PDP vừa bị outage, phải chuẩn bị gì?
75. Tại sao không chọn một pattern mà không đề xuất alternate controls có thể để lại threat?
76. Hãy nêu ba trường hợp pattern có thể làm hệ thống **ít an toàn hơn** nếu áp dụng sai.
77. Hãy so sánh Gateway-only AuthZ và resource PEP trong hệ thống SaaS nhiều tenant.
78. Khi nào chọn local policy library và khi nào remote PDP có khả năng hợp lý hơn?
79. Hãy chỉ ra ít nhất năm tiêu chí chấp nhận và năm residual risks cho ADR-151.
80. Cuối cùng, hãy diễn đạt quyết định kiến trúc theo câu “Chúng ta chọn/không chọn X vì threat Y, boundary Z, invariant I và evidence E”, thay vì “vì đó là best practice”.

**Ghi nhớ:** Một **secure architecture pattern chỉ phù hợp khi nó giải quyết đúng threat ở đúng ranh giới**, có authority, điều kiện tiên quyết, owner, failure semantics và bằng chứng thực thi phù hợp. Không nhầm **WAF/Gateway/mTLS/mesh** với resource authorization; không dùng **retry, cache, saga, outbox hoặc CQRS** chỉ vì “hiện đại” nếu chúng thêm consistency, privacy hay availability risk không cần thiết. Chọn **phương án đơn giản nhất đạt đầy đủ invariants**, áp dụng least privilege, complete mediation, secure defaults và defense in depth đúng điểm tạo side effect; kiểm bằng negative integration tests/fault injection và ghi rõ tradeoffs trong ADR. **Không chọn một pattern là quyết định kiến trúc hợp lệ — miễn là rủi ro vẫn được xử lý bằng control có thể xác minh.**
