# Đã có runbook lỗi PDP: Checklist production và quy trình ứng phó sự cố phân quyền

## 1. Ý nghĩa của tiêu chí “Đã có runbook lỗi PDP”

Trong chương **Checklist production** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, tiêu chí **“Đã có runbook lỗi PDP”** không đơn thuần là đã lưu một tài liệu có tên runbook. Nó yêu cầu đội vận hành **có thể nhận biết, khoanh vùng, xử lý và khôi phục sự cố của Policy Decision Point (PDP)** bằng các bước đã được phân công, kiểm thử và phê duyệt **mà không biến lỗi hạ tầng thành lỗ hổng cấp quyền**.

**PDP (Policy Decision Point)** là nơi đánh giá một yêu cầu phân quyền dựa trên **subject, action, resource, context** và các policy phù hợp. **PEP (Policy Enforcement Point)** ở API/gateway/service/worker gửi yêu cầu hoặc sử dụng quyết định, rồi chặn hoặc thực thi đúng **PERMIT/DENY, data scope và obligations**. **PIP (Policy Information Point)** cung cấp thuộc tính như roles, tenant membership, ACL, classification và session assurance. Một hệ thống có thể triển khai PDP tại process, sidecar, service tập trung hoặc nhiều vùng; runbook phải phản ánh mô hình thật.

~~~text
Caller
  -> authentication / trusted principal and tenant resolver
  -> API / PEP
  -> PDP evaluate(subject, action, resource, context)
       -> policy bundle / versions
       -> trusted attribute sources (PIP)
  <- PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
  -> PEP enforces decision, scope, obligations and audit
  -> permitted business effect (read / write / export / grant)
~~~

Khi PDP bị lỗi, một API có thể:

- **Timeout** khi chờ quyết định.
- Nhận **5xx, unavailable, connection refused hoặc circuit open**.
- Nhận **INDETERMINATE** vì thuộc tính, policy hoặc context không thể xác minh.
- Nhận **DENY sai hàng loạt** do policy rollout lỗi dù PDP còn phản hồi 200.
- Nhận **PERMIT sai** do policy sai, cache cũ, bypass hoặc quyết định lệch giữa các vùng.
- Nhận PERMIT hợp lệ nhưng **PEP không áp data scope/obligations**, vẫn là sự cố authorization.

Runbook phải phân biệt các tình huống này. **Một PDP phản hồi HTTP 200 không đồng nghĩa phân quyền đang đúng.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Chứng minh hệ thống production có **runbook khả dụng, owner/on-call, trigger, diagnostic steps, mitigation và tiêu chí phục hồi**.
2. Phân biệt PDP outage, PIP failure, policy regression, cache stale, PEP bypass và business-service error.
3. Giữ **fail closed** khi không có quyết định tin cậy; không dùng timeout làm điều kiện Permit.
4. Thiết kế response theo mức rủi ro cho read, write, export, role-grant, tenant admin và emergency controls.
5. Xử lý failover, rollback, retry, circuit breaker, version/cache invalidation và audit theo từng bước.
6. Thực hiện và kiểm thử các kịch bản incident mà không phá tenant isolation, object ACL, RBAC/ABAC hoặc nghĩa vụ bảo mật.
7. Lưu bằng chứng, diễn tập, cập nhật runbook và xác nhận readiness trước khi vận hành chính thức.

## 2. Sự cố PDP là sự cố availability **và** security

Đặc tính quan trọng là PDP nằm trên đường kiểm soát truy cập. Nếu PDP không hoạt động, hai cách xử lý ngây thơ đều nguy hiểm:

**A. Cho qua để giữ sản phẩm chạy:**

~~~typescript
// TUYỆT ĐỐI KHÔNG an toàn:
try {
  return await pdp.evaluate(input);
} catch {
  return { decision: "PERMIT" };
}
~~~

Một lỗi network nhỏ có thể cấp quyền cho caller không có ACL, user đã bị revoke hoặc tenant khác. Đây là **fail-open**, có thể dẫn đến BOLA/IDOR, BFLA, cross-tenant access và lộ dữ liệu.

**B. Chặn tất cả vĩnh viễn mà không có phương án phục hồi:**

Fail closed giúp bảo vệ quyền, nhưng nếu không có owner, cơ chế failover, điều tra và đường emergency an toàn thì outage có thể kéo dài hoặc kích thích các thay đổi “tắt tạm authz”. **Runbook giúp khôi phục có kiểm soát, không làm yếu mô hình phân quyền.**

| Ưu tiên | Bất biến |
| --- | --- |
| 1. Integrity/confidentiality | Không có quyền đáng tin thì không thực thi hành động được bảo vệ |
| 2. Tenant/object isolation | Không ghép quyền giữa tenant, subject, resource hoặc action |
| 3. Policy semantics | Quyết định, scope, obligations và deny rules không bị bỏ qua |
| 4. Availability | Khôi phục PDP hoặc đường dự phòng **được thiết kế** theo RTO/SLO |
| 5. Observability/evidence | Biết đã xảy ra gì, ở vùng nào, trên revision nào, side effects nào |
| 6. Governance | Incident mitigation, rollback và emergency change có thẩm quyền/audit |

**Kết luận:** “Đã có runbook lỗi PDP” là một **kiểm soát production**, không phải lý do tạo bypass khi availability giảm.

## 3. Chuẩn hóa outcome: Đừng nhầm DENY với UNKNOWN

Một hợp đồng nội bộ thường có các trạng thái:

| Outcome | Nghĩa | PEP được làm gì? |
| --- | --- | --- |
| **PERMIT** | Policy hợp lệ cho phép action, có thể kèm scope/obligations | Thực thi **chỉ khi** scope và obligations được thỏa |
| **DENY** | Policy xác định action bị cấm | Không thực thi |
| **NOT_APPLICABLE** | Không có rule áp dụng trong domain | Không tự Permit; áp combining/default-deny policy |
| **INDETERMINATE** | Không thể quyết định đáng tin | Không thực thi; phát lỗi an toàn và telemetry |
| **TRANSPORT_ERROR** | Không nhận được phản hồi PDP hợp lệ | Không thực thi; có thể retry/failover theo runbook |
| **UNTRUSTED_RESPONSE** | Sai signature/schema/version/tenant/request binding | Không thực thi; điều tra integrity |

Đặc biệt, **DENY khác INDETERMINATE**. DENY là kết quả chính sách có thẩm quyền; INDETERMINATE là một sự thất bại trong đánh giá. Nếu đều trả 403 cho client, cần metrics/log nội bộ phân biệt. Nếu client thấy 503 khi authorization unavailable, không được lộ policy internals hoặc identifiers nhạy cảm qua body.

### PERMIT phải có hiệu lực phù hợp request

Một PERMIT cần gắn đúng:

~~~text
principal / effective subject
activeTenantId
action
resource ID, resource tenant and state/version
verified context and assurance
policy version, entitlement/ACL revisions
effective scope (rows, fields, objects) and obligations
expiry/freshness constraints if applicable
~~~

Nếu PDP dự phòng trả PERMIT cho report:read nhưng PEP dùng nó cho report:export, **đó không phải failover thành công**. Nếu PEP không thể thực thi một obligation bắt buộc (step-up, approval, audit), không được coi PERMIT là quyền hoàn chỉnh.

## 4. Phân loại lỗi: Không phải mọi cảnh báo “PDP down” cùng một nguyên nhân

| Loại | Dấu hiệu | Nguy cơ | Nhánh runbook |
| --- | --- | --- | --- |
| PDP instance crash | Health probe, connection refused, restart loop | Chậm/lỗi tất cả quyết định đi qua instance | Kiểm tra orchestration, routing, phiên bản |
| PDP request timeout | Tail latency, queue length, deadline exceeded | API timeout, thắt cổ chai request | Kiểm tra saturation, fan-out/PIP, retry |
| Network/DNS/TLS failure | DNS error, cert expired, mTLS handshake fail | Mất kết nối hoặc trust | Kiểm tra connectivity, certificates, service discovery |
| Policy bundle unavailable | Không load được signed policy hoặc version | INDETERMINATE/sử dụng policy cũ | Kiểm tra artifact/signature, deployment, rollback |
| Invalid policy rollout | Lỗi parse/compile/combining, hoặc quyết định bất thường | Sai DENY hoặc sai PERMIT | Rollback theo artifact/digest đã duyệt |
| PIP/attribute provider outage | Role/ACL/tenant membership không truy xuất được | UNKNOWN, nguy cơ stale grant | Điều tra authority/consistency, fail closed |
| Authorization cache error | Cache key collision, poisoning, stale Permit | Cross-user/tenant hoặc revoke trễ | Cô lập/disable cache path theo phương án đã test |
| PEP integration bug | API bypass PDP, fallback PERMIT | Vượt quyền dù PDP healthy | Containment endpoint/deploy/traffic |
| Regional split-brain | Các vùng sử dụng policy/ACL revision khác | Quyền không nhất quán | Version convergence, traffic isolation |
| Throughput saturation | CPU/connection pool/GC/memory quá tải | Circuit open, timeout và retry storm | Load shedding an toàn, concurrency controls |
| Clock/context mismatch | Token/step-up/expiry bị diễn giải sai | Bypass hoặc false DENY | Clock synchronization, context provenance |
| Audit/outbox outage | Decision có nhưng log bắt buộc thất bại | Thiếu bằng chứng, nghĩa vụ không đạt | Durable spool/outbox hoặc block action |

**Không suy lỗi PDP từ một HTTP 403 đơn lẻ.** Một DENY bình thường có thể là policy đang hoạt động đúng. Ngược lại, tăng PERMIT đột ngột sau release có thể là sự cố bảo mật nghiêm trọng, dù không tăng 5xx.

### Phân biệt lớp lỗi bằng trace

~~~text
requestId -> authn/tenant resolver
          -> PEP invocation present?
          -> PDP request delivered?
          -> PDP policy version loaded?
          -> PIP attribute fetch success/freshness?
          -> decision outcome + reasonCode?
          -> scope/obligations applied?
          -> business mutation/read outcome?
          -> audit durable outcome?
~~~

Không có span PDP không tự chứng minh PEP bypass: request có thể bị chặn sớm bởi một mandatory gate hoặc rate limiter. Cần kiểm tra **expected enforcement path theo action/resource**.

## 5. Điều kiện production readiness: Có tài liệu chưa đủ

Runbook phải **thật sự dùng được trong sự cố**, khi on-call có thể không truy cập một số dashboard hoặc identity provider.

### Tối thiểu phải có

| Hạng mục | Nội dung bắt buộc trong runbook |
| --- | --- |
| Document identity | ID, version, ngày review, owner, backup, nơi lưu khả dụng khi outage |
| System topology | Sơ đồ PEP/PDP/PIP, regions, traffic, dependencies và trust boundaries |
| Trigger | Alerts, thresholds, symptom, incident type và severity |
| Blast radius | Services, tenants, actions, API/worker và data classes bị ảnh hưởng |
| Safe defaults | Fail closed, error mapping, không dùng fallback Permit |
| Diagnostics | Dashboard, log queries, policy/attribute revision, network/health tests |
| Decision tree | Cách phân biệt outage, wrong DENY, wrong PERMIT và data-provider lỗi |
| Mitigation | Failover, rollback, load shedding, cache controls và quyền thay đổi |
| Emergency controls | Đường break-glass đã tiền phê duyệt nếu phù hợp, không bypass tự động |
| Verification | Positive/negative authorization tests, runtime version và side-effect checks |
| Communications | Incident commander, security, owner, tenants, support, escalation |
| Recovery | Restore traffic, invalidate caches, revoke temp grants, reconcile audit |
| Postmortem | Evidence, timeline, root cause, owner, tests và deadlines |
| Drill evidence | Ngày diễn tập, môi trường, outcome, giới hạn và findings |

### Yêu cầu về khả năng truy cập tài liệu

Nếu chính SSO/IdP phục vụ tài liệu runbook bị lỗi, on-call có thể không đọc được hướng dẫn. Cần một **bản truy cập dự phòng có kiểm soát** (ví dụ repository mirror hoặc incident workspace với identity độc lập đã chuẩn bị), không đính kèm raw secrets vào tài liệu mở.

**Không chỉ lưu “contact on-call team” chung chung:** phải có primary/secondary, escalation route, quyền truy cập dashboard/rollback, vùng timezone/trực và phương án khi một người vắng mặt. Danh bạ thực phải cập nhật ở hệ thống vận hành, bài này chỉ minh họa cấu trúc.

## 6. Vai trò ứng phó và separation of duties

| Vai trò | Trách nhiệm | Không tự suy quyền |
| --- | --- | --- |
| Incident commander | Điều phối severity, ưu tiên, timeline, communications | Bỏ qua security guardrails |
| On-call service owner | Khoanh vùng PEP/PDP/policy deployment, áp rollback có phép | Tự tạo business Permit rộng |
| Security incident lead | Đánh giá khả năng sai PERMIT, containment và evidence | Trực tiếp sửa bằng chứng audit |
| Policy owner | Xác nhận intent, scope, bản rollback được duyệt | Tự publish nếu không có quyền |
| PDP/platform engineer | Kiểm tra engine, cache, topology, rollout | Tự phê duyệt mở rộng tenant rule |
| PIP/data owner | Kiểm tra role/ACL/attribute source/freshness | Thay thuộc tính tùy ý để “cho qua” |
| SRE/network | Kiểm tra routing, DNS, mTLS, saturation và failover | Tắt TLS/authentication tùy tiện |
| Auditor/forensic reviewer | Bảo toàn events, truy vết actor và kết quả | Thay/sửa audit logs |
| Communications/support | Thông báo ảnh hưởng, workaround được phép | Khuyên khách hàng bỏ qua phân quyền |

### Nguyên tắc hai cấp quyết định

**Operational mitigation** như chuyển traffic sang PDP instance khỏe, khôi phục service hoặc tăng capacity theo runbook có thể nằm trong quyền của on-call.

**Security-impacting mitigation** như rollback policy, sửa combining algorithm, nới TTL Permit, tắt authorization PEP hoặc cấp emergency admin phải có authority/review khác theo rủi ro. **Không được tự bật “allow all” để chặn pager**.

## 7. Sơ đồ quyết định ở phút đầu

~~~mermaid
flowchart TD
    A[Alert: authz failures, timeouts or wrong decisions] --> B[Open incident, record time and affected scope]
    B --> C{Evidence of unauthorized PERMIT/data leak?}
    C -- Yes --> D[Security containment + preserve evidence]
    C -- No/Unknown --> E{PDP reachable and returning valid decisions?}
    E -- No --> F[Availability branch: transport, saturation, dependency]
    E -- Yes --> G{Policy version or decision semantics wrong?}
    G -- Yes --> H[Policy regression branch: compare approved revisions]
    G -- No --> I[Check PIP, PEP, cache and business layer]
    D --> J[Fail closed / isolate unsafe entrypoints]
    F --> K[Safe failover or capacity mitigation]
    H --> L[Approved rollback + version/caching checks]
    I --> M[Targeted fix without bypass]
    J --> N[Prove authorization correctness]
    K --> N
    L --> N
    M --> N
    N --> O{Positive and negative tests + audit pass?}
    O -- No --> P[Keep containment, escalate]
    O -- Yes --> Q[Restore traffic gradually + monitor]
    Q --> R[Close and postmortem with evidence]
~~~

**Nếu có bằng chứng sai PERMIT hoặc nghi lộ dữ liệu**, ưu tiên containment ngay cả khi PDP vẫn healthy. Không chờ xác nhận hạ tầng lỗi mới mở security incident. **Nếu chỉ thấy timeout**, vẫn giữ action được bảo vệ fail closed trong lúc điều tra.

## 8. Runbook mẫu: Nhận cảnh báo và khai báo incident

Hãy chuẩn bị một mẫu ticket để người trực không phải tự quyết định trường cần ghi trong lúc áp lực.

~~~yaml
incident:
  id: INC-EXAMPLE-204
  declaredAt: 2026-11-28T09:00:00Z
  severity: SEV-2
  classification: AUTHORIZATION_AVAILABILITY
  incidentCommander: oncall-primary
  securityLead: security-secondary
  affectedServices:
    - reporting-api
    - report-export-worker
  affectedRegions:
    - example-region-a
  affectedTenants: unknown-until-verified
  affectedActions:
    - report:read
    - report:export
  observedSignals:
    - pdp_evaluation_timeout_rate_high
    - authorization_indeterminate_rate_high
  lastKnownGoodPolicyRevision: verified-rev-17
  currentObservedPolicyRevision: unknown
  mitigationState: NOT_STARTED
  evidenceRefs: []
~~~

Đây là **dữ liệu ví dụ**, không phải ticket thật. Các trường như affectedTenants không nên mặc định điền ALL nếu chưa có bằng chứng; phân biệt **unknown** với không bị ảnh hưởng.

### Bước xác minh nhận cảnh báo

1. Ghi **thời điểm phát hiện**, nguồn cảnh báo, request IDs/trace IDs mẫu và hệ thống/vùng chịu tác động.
2. Xác định có **truy cập trái phép** hay không, thay vì chỉ đếm các request bị từ chối.
3. Kiểm tra **normal PEP vẫn fail closed** ở các action nhạy cảm. Nếu phát hiện PERMIT sai, chuyển sang nhánh security containment.
4. Kiểm tra thay đổi gần thời điểm lỗi: policy revision, PDP image, PIP source/replica, gateway config, certificates, authz cache.
5. Gắn severity theo phạm vi ảnh hưởng, tác động dữ liệu và khả năng rollback. Không tự xem chỉ số 5xx thấp là mức rủi ro thấp.
6. Phân công owner đang trực và tạo kênh incident với quyền truy cập phù hợp.

### Severity tham khảo

| Phân loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Critical security** | Sai PERMIT dẫn tới đọc/xuất dữ liệu ngoài ACL/tenant, cấp role không phép | Contain ngay, cô lập entry point, preserve logs, điều phối security |
| **Critical availability** | Tất cả PDP không phản hồi, core business actions bị chặn trên nhiều vùng | Incident commander/SRE, failover an toàn, ưu tiên khôi phục |
| **High** | Một vùng hoặc nhóm actions quan trọng timeout/INDETERMINATE | Khoanh vùng, kiểm tra traffic routing và dependency |
| **Moderate** | Một số ít requests timeout, retry phục hồi trong SLO | Theo dõi; vẫn kiểm tra nguyên nhân và trend |
| **Policy regression** | DENY tăng ngay sau deploy dù latency bình thường | So sánh semantic diff/versions và rollback nếu được phê duyệt |

Các nhãn này chỉ minh họa; dùng ma trận severity đã được tổ chức phê duyệt. **Dữ liệu nhạy cảm có thể đòi mức khẩn cấp cao dù chỉ một tenant bị ảnh hưởng**.

## 9. Những câu hỏi chẩn đoán phải trả lời trước khi sửa

Chẩn đoán một sự cố PDP mà chỉ nhìn dashboard CPU rất dễ bỏ sót lỗi ở policy hoặc PIP. Runbook nên buộc on-call trả lời theo thứ tự logic:

| Câu hỏi | Bằng chứng cần lấy | Hướng suy luận |
| --- | --- | --- |
| Caller có được xác thực đúng không? | Issuer/audience, request context, authentication error class | Authn lỗi khác PDP lỗi |
| PEP có gọi PDP hay short-circuit hợp lệ? | Trace theo action, middleware path | Tránh hiểu nhầm bypass |
| PDP request tới được endpoint nào? | Service discovery, connection metrics, trace route | Network/routing/instance |
| PDP có policy/version hợp lệ? | Loaded bundle digest, revision, signature status | Rollout/artifact lỗi |
| PIP có trả trusted attributes? | Lookup status, timeout, source revision | Thuộc tính thiếu/stale |
| Quyết định nào tăng bất thường? | PERMIT/DENY/INDETERMINATE phân theo action/tenant tier | Policy/attribute regression |
| Quyết định có đúng request binding? | Subject/tenant/action/resource/policyVersion | Cache key/response mix-up |
| PEP thực thi scope/obligations? | Query filters, step-up/approval/audit outcomes | Không coi PDP PERMIT là đủ |
| Có thay đổi nào gần thời điểm lỗi? | Deployment config, policy revision, replica/ACL epoch | Rollback/canary |
| Có quyền đã revoke bị dùng lại? | Grant/ACL revision, cache hit, refresh lag | Stale Permit |

### Lấy evidence không làm lộ dữ liệu

Hãy chọn **request/trace ID** và metadata cần thiết thay vì copy raw token, user profile, full report rows, signed URLs hoặc ACL list lên chat incident. Với điều tra chéo tenant, không đưa tenant B data vào ticket của tenant A.

**Không chạy thử một admin mutation thật chỉ để biết PDP sống hay không.** Dùng synthetic decision checks với principal/resource fixture không chứa dữ liệu thật hoặc một dry-run endpoint **đã bảo vệ và có cùng policy evaluation semantics**. Khi muốn chứng minh PEP thực thi đúng, dùng test integration cô lập, tránh chỉ gọi PDP health endpoint.

## 10. Kiểm tra health và quyết định thật: Phân biệt liveness, readiness, correctness

Một health endpoint chỉ kiểm tra process còn sống không chứng minh PDP sẵn sàng đánh giá policy hoặc policy đang đúng.

### Ba loại kiểm tra

**Liveness:** Process/event loop chạy, không bị deadlock. Không cần kết nối mọi dependency để tránh restart loop do một nguồn phụ thuộc outage.

**Readiness:** Instance đã load **policy artifact hợp lệ**, có trust/configuration cần thiết, route có thể phục vụ các requests theo contract. Nếu PIP bắt buộc đang hỏng, readiness có thể phụ thuộc chiến lược fail closed/failover của service.

**Correctness canary:** Một tập synthetic evaluations có outcome và scope mong đợi cho known allow/deny, cross-tenant và unavailable-attribute scenarios.

Ví dụ:

~~~text
health/live      -> process alive?
health/ready     -> policy bundle valid + instance serving?
authz-canary     -> known principal/resource/action semantics correct?
runtime/versions -> observed policy digest, attribute epoch and region
~~~

Tên endpoint minh họa; production endpoints phải hạn chế truy cập. **Không công khai policy contents, internal role graph hoặc incident flags** qua health endpoint.

### Chọn probe

| Probe | Kỳ vọng | Không chứng minh |
| --- | --- | --- |
| TCP connection | Có đường network tới PDP | Policy parse đúng |
| HTTP liveness | Process sống | Role/ACL source khỏe |
| Readiness | Instance đáp ứng điều kiện khởi chạy | Mọi quyết định đều đúng |
| Synthetic deny | Guardrail cơ bản vẫn DENY | Mọi user đều được chặn đúng |
| Synthetic permit | Positive path có thể PERMIT với scope đúng | Không có cross-tenant leak |
| E2E through PEP | Đúng outcome ở API/test resource | Coverage mọi endpoint/worker |
| Version convergence | Instances cùng active artifact | Thuộc tính/ACL epoch luôn mới |

**Không định nghĩa canary chỉ có PERMIT.** Nếu policy vô tình cho phép tất cả, “known allow” vẫn xanh. Phải có known DENY và cross-tenant negative test.

## 11. Chẩn đoán network, mTLS, certificate và service discovery

Khi PDP không thể truy cập, runbook cần tách:

1. **DNS/service discovery:** Tên endpoint có resolve đúng vùng/cluster không? Có đổi service name, TTL hoặc endpoint không?
2. **Routing/load balancer:** Traffic được gửi tới healthy instances hay bị giữ ở một endpoint lỗi?
3. **TLS/mTLS:** Certificate có hợp lệ, chưa hết hạn, đúng audience/SAN/trust anchor không?
4. **Firewall/network policy:** Có rule mới chặn PEP→PDP hoặc PDP→PIP không?
5. **Connection management:** Pool saturation, stale connections, ephemeral port exhaustion hoặc keepalive mismatch.
6. **Timeout budget:** Caller timeout quá ngắn so với network path hoặc PIP fan-out tăng?
7. **Regional dependency:** PDP của vùng B đang gọi PIP của vùng A gây latency và stale/version issues?

### Lệnh kiểm tra an toàn (minh họa)

~~~text
# Chỉ dùng các lệnh tương ứng trong môi trường được phép:

# 1) Kiểm tra endpoint health trên đường mạng của workload.
HTTP GET https://pdp.internal.example/health/ready

# 2) Quan sát TLS handshake/certificate với quyền ops thích hợp.
Inspect service mesh/mTLS telemetry and certificate expiry.

# 3) So sánh định tuyến của healthy và failing PEP instance.
Compare endpoint IDs, resolved IPs and trusted service identity.

# 4) So sánh config revision ở two representative instances.
Observe PDP image digest, loaded policy digest and trust bundle revision.
~~~

**Không đặt ví dụ thành lệnh production có thể chạy mù quáng.** Host, paths và dashboard thực do tổ chức quản lý. Không tắt mTLS hoặc certificate verification để “kiểm chứng thử” trên production; nếu sửa trust anchor cần change/incident control có audit.

### Khi nghi certificate hết hạn

Chứng minh bằng thời gian/hạn cert và client/server trust logs, thay certificate theo quy trình rotation được duyệt, xác minh cả chiều PEP→PDP và PDP→PIP nếu dùng mTLS. Việc thay certificate không được làm lộ private keys lên ticket, log hoặc command history.

## 12. Chẩn đoán saturation và retry storm

Một provider chậm có thể làm PDP xếp hàng requests; PEP retry lại khiến tải tăng gấp nhiều lần.

~~~text
High request rate -> PDP queue grows -> timeout
               -> PEP retries -> larger request rate
               -> more timeouts -> cascading failure
~~~

### Các chỉ số cần quan sát

- Request concurrency, queue depth, active worker threads/processes.
- CPU, memory, GC pause, file descriptors, connection pool.
- PDP evaluation p50/p95/p99, PIP attribute lookup p95/p99.
- Tỷ lệ transport errors, timeouts, circuit open và INDETERMINATE.
- Số retries per request, tổng attempted decisions / user requests.
- Cache miss/hit và cold-cache spike sau rollout.
- Tỉ lệ thành công khác nhau theo action, tenant tier và vùng.

### Giảm thiểu đúng

| Biện pháp | Khi phù hợp | Điều phải giữ |
| --- | --- | --- |
| Hạn chế concurrency | Provider/DB bị nghẽn | Rejected evaluations không thành Permit |
| Retry bounded + jitter | Lỗi transient, còn deadline | Không vô hạn, không nhân rộng tải |
| Circuit breaker | Nguồn chậm lỗi liên tục | Open circuit ⇒ authz unavailable/fail closed |
| Load shedding | Request ưu tiên thấp chiếm pool | Không cấp quyền cho request bị shed |
| Scale PDP | Capacity là bottleneck và downstream đủ tải | Policy/cert/version đồng bộ |
| Tối ưu PIP batching | N+1/remote attribute fan-out | Không mất object/tenant/ACL conditions |
| Failover sang healthy PDP | Vùng/instance khác còn đủ điều kiện | Cùng policy semantics, revision/freshness |
| Restrict expensive actions | Mức tải ảnh hưởng high-risk path | Có quyết định/risk owner và public behavior rõ |

**Không giảm latency bằng cách bỏ PIP lookup hoặc coi UNKNOWN là ABSENT/PERMIT.** Nếu có cached attribute dùng lại, phải chứng minh source revision/expiry và revoke SLA phù hợp với từng action.

## 13. Chẩn đoán lỗi policy deployment và sai quyết định

Một policy rollout lỗi có thể tạo:

- **False DENY:** Người có quyền hợp lệ bị chặn.
- **False PERMIT:** Người không đủ quyền được phép truy cập; nguy cơ cao hơn về confidentiality/integrity.
- **Data scope expansion:** Vẫn PERMIT nhưng cho D1+D2 thay vì D1.
- **Obligation removal:** PERMIT không còn yêu cầu step-up/approval/audit.
- **Wrong combining semantics:** Priority/deny-overrides thay đổi làm rule có hiệu lực khác.
- **Version skew:** Một số PDP/PEP đang dùng policy rev-21, phần khác rev-20.

### So sánh phải bao gồm điều gì?

| Nội dung | Cách đối chiếu |
| --- | --- |
| Candidate/active artifact | Digest, policyId, baseRevision, environment |
| Approved semantic diff | Quyền mới/từ chối mới, tenant/action/resource scope |
| Rule combining | Deny overrides, first applicable, priority/tie behavior |
| Resource/subject attributes | Nguồn PIP, version, schema, UNKNOWN treatment |
| PEP behavior | Scope, obligations, write/delete/export effects |
| Cache | Key dependencies và invalidation sau activation |
| Rollback target | Immutable artifact đã phê duyệt, compatibility, risk |

### Chọn rollback

1. Xác định **last known good** bằng bằng chứng, không chọn revision ngẫu nhiên vì số thấp hơn.
2. Kiểm tra revision đó không chứa lỗ hổng đã được vá và tương thích với schema/runtime hiện tại.
3. Lấy approval/emergency authority theo mức ảnh hưởng; rollback là một **policy activation**, không phải lệnh ngoài governance.
4. Thực hiện **version CAS** để tránh hai người đồng thời thay active binding.
5. Kích hoạt rollout tới PDP/PEP cần thiết; invalidation cache/compiled policy đúng cơ chế.
6. So sánh **observed versions** và chạy positive/negative E2E canaries.
7. Chỉ đóng incident khi effective permissions và business outcome được xác minh.

**Không được dùng một policy rollback target chưa được kiểm thử để giải quyết outage bằng cách vô tình mở toàn bộ quyền.**

## 14. PEP phải fail closed khi PDP không thể quyết định

Điểm quan trọng nhất trong runbook là **không để lỗi PDP thay đổi ngữ nghĩa authorization**. PEP phải có response contract rõ ràng, được kiểm thử trước incident.

### Bảng quyết định tại PEP

| Điều PDP trả về | Hành động PEP | Mapping cho client minh họa |
| --- | --- | --- |
| PERMIT đúng subject/action/resource/context, còn hạn | Kiểm tra scope, obligations và thực thi | 2xx hoặc business outcome |
| DENY | Không thực thi | 403 hoặc 404 nếu che sự tồn tại |
| NOT_APPLICABLE | Theo combining/default-deny policy | 403/404 hoặc Deny |
| INDETERMINATE | Không thực thi | 503/403 theo API contract |
| Timeout/unreachable | Không thực thi; retry bounded nếu được | 503 với requestId |
| Untrusted/malformed response | Không thực thi; báo integrity alert | 503 hoặc internal safe error |
| Valid PERMIT nhưng thiếu scope bắt buộc | Không thực thi | 503/403, tùy nguyên nhân |
| Valid PERMIT nhưng step-up/audit không đạt | Không thực thi, hoặc challenge/approval workflow đúng | 401/403/428 hoặc contract tương ứng |

**Client retry:** Nếu API trả 503, caller có thể retry theo contract và idempotency. Với mutation đã gửi nhưng chưa rõ outcome, cần operationId và server-side reconciliation; không được chạy lại tùy ý một lệnh cấp role hoặc chuyển tiền.

### Pseudocode TypeScript minh họa

~~~typescript
type AuthzRequest = {
  subjectId: string;
  tenantId: string;
  action: string;
  resourceId: string;
  contextVersion: string;
};

type AuthzResult =
  | {
      kind: "PERMIT";
      requestBinding: string;
      policyVersion: string;
      scope: { allowedRows: string[]; fields: string[] };
      obligations: string[];
      expiresAtEpochMs: number;
    }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function authorizeAtPep(
  request: AuthzRequest,
  operationDeadlineMs: number
): Promise<Extract<AuthzResult, { kind: "PERMIT" }>> {
  let result: AuthzResult;
  try {
    result = await trustedPdpClient.evaluate({
      request,
      deadlineEpochMs: operationDeadlineMs
    });
  } catch (error) {
    recordPdpTransportFailure(error);
    // Ngoại lệ phải ở một control plane riêng đã thiết kế.
    throw authorizationUnavailable();
  }

  if (result.kind !== "PERMIT") {
    // DENY/NOT_APPLICABLE/INDETERMINATE đều không cho hành động.
    throw mapToSafeAuthorizationError(result);
  }
  if (!verifyDecisionRequestBinding(result, request) ||
      !verifyTrustedPolicyRevision(result.policyVersion) ||
      trustedClock.nowMs() >= result.expiresAtEpochMs) {
    throw authorizationUnavailable();
  }
  if (!isValidatedScope(result.scope, request) ||
      !canEnforceObligations(result.obligations)) {
    throw authorizationUnavailable();
  }

  return result;
}
~~~

Các hàm **verifyDecisionRequestBinding, verifyTrustedPolicyRevision, isValidatedScope, canEnforceObligations** là placeholder cần hiện thực đúng deployment. Chúng **không thể luôn kiểm tra mọi thứ bằng so sánh chuỗi**; ví dụ một scope cho phép rows thuộc department phải được dịch thành predicate đáng tin ở query layer. Code không tự thay thế PEP cuối cùng trong worker/repository.

### Ràng buộc kết quả với request gốc

Nếu một PDP cluster dùng response/cache dựa trên key thiếu tenant, một PERMIT của tenant A có thể bị dùng trong tenant B. PEP phải đối chiếu:

- Verified principal/effective subject, action và resource identity.
- Active tenant và resource tenant/namespace.
- Context thuộc phiên hiện tại: assurance, purpose, device posture, expiry khi policy cần.
- Policy version, grants/ACL revision và resource state theo freshness contract.
- Data scope và obligations không bị bỏ hoặc nới rộng khi đi qua service boundary.

### Quy tắc cấm trong incident

~~~text
NEVER: catch(PdpTimeout) -> PERMIT
NEVER: if (!pdpResponse) return true
NEVER: reuse another subject/tenant's cached Permit
NEVER: skip PEP for internal batch/worker/service request
NEVER: drop required scope/step-up/audit after PERMIT
NEVER: accept caller-supplied isAdmin / approved / tenant
~~~

## 15. Cache khi PDP lỗi: Quyền đã cache không phải quyền vô thời hạn

Caching có thể cải thiện availability, nhưng **authorization decision cache** chứa những kết quả phụ thuộc nhiều yếu tố. Không được tự biến một cache hit thành bằng chứng Permit hợp lệ mà bỏ qua freshness.

### Tách hai loại cache

**Attribute cache:** Lưu role, ACL, group membership, classification hoặc relationship. PDP vẫn phải đánh giá lại rule và bảo đảm thuộc tính còn đủ mới.

**Decision cache:** Lưu kết quả PERMIT/DENY (có thể kèm data scope, obligations) của một tập request chính xác. Nguy cơ tái sử dụng sai subject/action/resource/context cao hơn nếu key thiếu dependency.

| Đặc tính | Những điều phải xác minh |
| --- | --- |
| Cache key | Subject, tenant, action, resource, context, policy/ACL/role versions |
| TTL | Không vượt grant expiry, session/step-up validity hoặc revoke SLA |
| Invalidation | Chính sách, ACL, role, tenant membership, resource state đổi |
| Provenance | Value được tạo từ decision/attribute source đã xác thực |
| Scope | Cached Permit không mất row/field/object restrictions |
| Partial outage | Có biết revocation đã xảy ra khi bị partition không? |
| Version | Policy compiled/active revision có đồng bộ giữa regions? |
| Negative cache | ABSENT có xác minh khác UNKNOWN do timeout |

### Có được dùng stale Permit khi PDP outage không?

**Không mặc định.** Nếu thiết kế chưa có văn bản về stale decision và revoke semantics thì **fail closed**. Với các hành động **đọc dữ liệu nhạy cảm, export, role-grant, delete, policy-publish, cross-tenant support**, việc dùng stale Permit đặc biệt rủi ro.

Một tổ chức có thể **tiền phê duyệt** stale-read behavior cho một nhóm action ít rủi ro, nhưng phải có:

1. Những action/resources cụ thể, mức độ nhạy cảm và môi trường được phép.
2. Cache entry còn nằm trong **bounded age** và validUntil; không dùng expired capability.
3. Tenant, subject, action, resource, policy revision, obligations gắn đúng.
4. Cửa sổ stale chấp nhận được đối với **revocation**, được risk owner phê duyệt.
5. Metrics/audit ghi rõ **decisionSource=CACHED** và freshness/revision.
6. Negative tests sau revoke, source outage, cross-tenant, worker và version rollout.
7. Một đường **disable fallback** có kiểm soát nếu phát hiện wrong PERMIT.

**Ngay cả với stale-read có phê duyệt, tính bảo mật của dữ liệu đã được đọc không thể hoàn tác.** Không hợp thức hóa một fallback mới ngay trong incident chỉ vì yêu cầu availability.

### Cache key mẫu (khái niệm)

~~~text
canonicalDecisionCacheKey({
  policyDomain: "reports",
  policyVersion: "rev-17",
  tenantId: "tenant-a",
  subjectId: "alice",
  action: "report:read",
  resourceId: "R17",
  resourceRevision: "r-91",
  aclRevision: "acl-58",
  roleRevision: "role-24",
  contextFingerprint: "trusted-session-context"
})
~~~

**Đừng copy key này như giải pháp hoàn chỉnh.** Danh sách dependency thực phải lấy từ policy; dữ liệu nhạy cảm không nên nằm nguyên trong shared cache key/metric labels. Versioned key chỉ có ý nghĩa nếu version đến từ authority đủ nhất quán.

## 16. Failover PDP: Khỏe về hạ tầng chưa đủ, phải đúng ngữ nghĩa

Runbook nên có **đường failover đã chuẩn bị**: instance khác trong cùng cluster, sidecar đồng bộ hoặc PDP tại vùng thứ hai. Điều kiện tối thiểu:

~~~mermaid
flowchart LR
    A[PEP] --> B{Primary PDP healthy and policy-valid?}
    B -- Yes --> C[Primary PDP]
    B -- No --> D{Backup PDP meets gate?}
    D -- No --> E[Fail closed + incident escalation]
    D -- Yes --> F[Bounded failover to backup PDP]
    F --> G[Check response binding, scope, obligations]
    G --> H[Business effect only if verified PERMIT]
~~~

### Điều kiện backup PDP đủ dùng

| Điều kiện | Lý do |
| --- | --- |
| Same approved policy semantics | Không đổi combining algorithm/guardrails |
| Policy bundle digest/version đã xác minh | Không nhận rule cũ bị lỗi hoặc rule chưa duyệt |
| Attribute consistency đủ cho action | Không dùng role/ACL replica stale trái revoke SLA |
| Trust configuration hợp lệ | mTLS/cert issuer/signing/trust anchor còn tin cậy |
| Response binding và schema | Không nhầm user/tenant/action/resource |
| Capacity và circuit controls | Không gây retry storm sang vùng còn khỏe |
| Audit/decision telemetry | Biết quyết định đến từ PDP nào và outcome thực |
| Regional/legal constraints | Không định tuyến dữ liệu/attributes ra vùng không được phép |

**Một PDP dự phòng trả 200 nhưng chạy policy cũ nguy hiểm là một nguồn rủi ro, không phải backup hợp lệ.** Nếu không thể chứng minh consistency, phải chọn không thực thi action yêu cầu freshness mạnh.

### Failover không được làm mất tenant isolation

Ví dụ failover từ region A sang B khi mỗi region có cache theo tenant; nếu key chỉ dùng resource ID và role, B có thể trả cached Permit sai. Phải kiểm tra **cross-region namespace, active tenant, subject identifier và revision**, kể cả trường hợp hai tenants có cùng local resource ID.

## 17. PIP outage và các thuộc tính không xác định

PDP có thể còn sống nhưng PIP không truy cập được, dẫn đến thiếu dữ liệu RBAC/ABAC/ACL:

~~~text
subject.isFinanceExporter?     UNKNOWN (role store timeout)
resource.tenantId?            FOUND A
resource.classification?      UNKNOWN (resource provider down)
aclAllows(subject, report)?   UNKNOWN (ACL store unavailable)
~~~

Nếu policy yêu cầu các thuộc tính này thì không thể suy ra PERMIT. Phân biệt:

| PIP status | Ý nghĩa | Cách PDP/PEP xử lý |
| --- | --- | --- |
| FOUND(value, revision) | Có giá trị được chứng minh | Áp policy và version/validity |
| ABSENT(revision) | Nguồn có thẩm quyền xác nhận không có grant/attribute | Đánh giá theo policy, thường không có Permit |
| UNKNOWN(timeout/unavailable) | Không xác minh được | INDETERMINATE, không thực thi |
| INVALID(schema/tenant mismatch) | Giá trị không tin cậy | INDETERMINATE, integrity alert |
| STALE(revision mismatch) | Giá trị không đạt freshness | Recheck/fail closed theo policy |

### Chẩn đoán PIP

- Attribute provider nào lỗi: role store, ACL DB, group directory, resource classification, risk/assurance service?
- Query có **tenant predicate** và actor/source đúng không?
- Có N+1 lookup hoặc fan-out làm provider saturation?
- Source revision/epoch đang ở mức nào? Replicas có lag sau revoke?
- Schema hay ký hiệu UNKNOWN/ABSENT có đổi gần đây?
- Có cache key collision giữa tenants không?
- API/worker có tự mặc định empty roles khi provider timeout không?

**Không viết nhanh một workaround** như “nếu role store lỗi thì role=Admin” hoặc “classification không lấy được thì public”. Đây là fail-open ABAC hoặc privilege escalation.

## 18. Emergency access không phải fallback Permit của PDP

Trong tình huống PDP ngừng hoạt động, có thể vẫn cần **thao tác containment hoặc phục hồi hạ tầng**. Cơ chế **break-glass/emergency access** chỉ hợp lệ nếu được thiết kế từ trước:

- **Independent emergency identity** đủ khả dụng khi IdP/PDP thường lỗi.
- **Narrow actions**, ví dụ pause-export, rollback-approved-policy, disable-compromised-integration.
- **Tenant/resource scope**, incident ID, hard TTL, operator, authority/quorum và audit.
- **Preapproved emergency policy** độc lập với lỗi của policy đang hoạt động, có signature/version/trust anchor.
- **PEP khẩn cấp riêng** xác minh capability cho từng lệnh; normal API không tự mở quyền.
- **Revoke/expiry/cleanup** và hậu kiểm sau incident.
- **Runbook đã diễn tập**, không dựa trên một root password không MFA chia sẻ qua chat.

### Phân biệt hai luồng

~~~text
Normal PEP:
  PDP timeout -> authorization unavailable -> no business effect

Emergency control plane:
  verified operator + preapproved scoped emergency grant
  + independent checks + policy + durable audit
  -> only narrow recovery/containment operation
~~~

**Không cho emergency operator đọc toàn bộ dữ liệu khách hàng chỉ vì cần sửa PDP.** Phần lớn tác vụ recovery cần quyền điều khiển phiên bản/cấu hình/capacity hoặc tạm ngắt một đường tác động, không cần mở khóa object ACL ở mọi tenant.

### Giới hạn offline

Nếu emergency capability chỉ kiểm tra chữ ký/expiry khi offline, có thể không biết grant vừa bị revoke ở authority trung tâm. Hard TTL giới hạn cửa sổ nhưng **không chứng minh immediate revocation**. Chỉ hỗ trợ actions có risk window được chấp thuận; nếu một action cần revoke tức thì mà kênh này không hoạt động, phải từ chối.

## 19. Audit và bằng chứng khi PDP hoặc audit sink lỗi

Khi xảy ra sự cố, nhật ký cần phân biệt **quyết định** với **thực thi**:

~~~json
{
  "eventType": "AUTHORIZATION_DECISION_ATTEMPT",
  "eventId": "evt-5921",
  "requestId": "req-204",
  "operationId": "export-41",
  "actorId": "carol",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceRef": "R17",
  "pdpEndpointRef": "pdp-region-a-instance-2",
  "policyVersion": "rev-17",
  "decision": "INDETERMINATE",
  "reasonCode": "ATTRIBUTE_PROVIDER_TIMEOUT",
  "pepOutcome": "BLOCKED",
  "responseClass": "AUTHORIZATION_UNAVAILABLE",
  "occurredAt": "2026-11-28T09:02:00Z"
}
~~~

Đây là event minh họa, không chứa raw access tokens, OTP, secrets, signed URLs hoặc dữ liệu report. Với ứng dụng nhạy cảm, **không đưa raw ACL/roles hoặc toàn bộ policy trace** vào log không được bảo vệ.

### Audit khi central sink mất khả dụng

Nếu một action yêu cầu **durable audit**, cần policy về:

1. **Transactional outbox** cùng transaction nghiệp vụ hoặc durable append-only spool trước khi xác nhận commit, nếu phù hợp.
2. **Idempotent event IDs** để retry không ghi nhiều logical events.
3. **Reconciliation** khi central collector phục hồi; đối chiếu requestId, operationId, decision và outcome.
4. **Backlog/saturation**: spool đầy hoặc disk lỗi phải có alert và hành vi đúng theo mức bảo đảm.
5. **Read permissions** theo tenant/role, retention và bảo vệ tính toàn vẹn bằng chứng.

**Không cho hành động rủi ro cao mặc định tiếp tục** chỉ vì audit sink down. Nếu bắt buộc durable audit mà không có đường bền vững nào thì phải block, trừ ngoại lệ cụ thể đã được tiền phê duyệt với compensating controls thật.

### Các nguồn evidence cần giữ

| Nguồn | Thông tin |
| --- | --- |
| PEP application/gateway | Request/action, decision binding, scope, response và side effects |
| PDP | Evaluation status, policy version, reasonCode, upstream dependencies |
| PIP | Attribute source status, revision, timeout và freshness |
| Policy registry | Approved digest, active binding, rollout versions |
| Cache | Cache key namespace, version, hit/stale rejection metrics |
| IAM/network | Changes ở mTLS, routing, service identities, regional topology |
| Queue/worker | Job provenance, execution-time authorization, retries |
| Audit/outbox | Event IDs và transaction/business outcomes |

Evidence cần được bảo toàn theo incident process. Không tắt log rồi kết luận “đã xử lý” chỉ vì request latency trở lại bình thường.

## 20. Runbook vận hành theo giai đoạn: Detect → Triage → Mitigate → Verify → Recover

Runbook chuẩn nên trình bày thành **các hành động có người chịu trách nhiệm, điều kiện đầu vào, bằng chứng đầu ra và điểm dừng**, để người trực có thể làm theo dù đây là lần đầu gặp sự cố.

### Giai đoạn A — DETECT (phát hiện)

**Điều kiện vào:** Alert về PDP timeouts/5xx/INDETERMINATE, wrong decisions, policy version drift hoặc PEP bypass.

**Người chủ trì:** SRE/on-call; liên hệ security ngay nếu nghi false PERMIT.

Thực hiện:

1. Mở incident record và gắn request IDs/traces mẫu.
2. Kiểm tra mức độ sai **PERMIT/DENY/INDETERMINATE** theo action và tenant/vùng; không chỉ xem 5xx tổng.
3. Kiểm tra normal PEP còn chặn action khi PDP unreachable.
4. Lấy active/observed policy digest, các thay đổi gần nhất và tình trạng PIP.
5. Tạm dừng các thay đổi policy/routing không cần thiết gây nhiễu điều tra nếu quy trình cho phép.

**Điểm dừng:** Nếu có dấu hiệu unauthorized Permit, không chuyển ngay sang “scale cluster”; mở nhánh security containment.

### Giai đoạn B — TRIAGE (khoanh vùng)

**Điều kiện vào:** Incident đã được khai báo, có một tập request/action bị ảnh hưởng.

**Người chủ trì:** Incident commander + PDP/platform engineer + security representative.

Thực hiện:

1. Xác định **blast radius**: services, routes, actions, tenant tiers, regions, PEP instances và workers.
2. Phân loại lỗi theo **transport, PDP process, PIP dependency, policy compilation/semantic, cache hoặc PEP**.
3. Xác định dữ liệu/side effects đã xảy ra hay chỉ bị chặn; kiểm tra export jobs, role assignments, writes và audit.
4. Đối chiếu policy version, role/ACL revisions và token/session context trước và sau mốc sự cố.
5. Xác định rủi ro cần ưu tiên: sai PERMIT, sai DENY, mất audit hay outage thuần.
6. Chọn đường mitigation đã được phê duyệt; ghi dự đoán tác động và bước rollback của chính mitigation.

**Điểm dừng:** Nếu chưa thể xác minh backup policy/attribute freshness, không failover high-risk action sang một PDP chỉ “có HTTP 200”.

### Giai đoạn C — MITIGATE (giảm thiểu)

**Điều kiện vào:** Có giả thuyết về nguyên nhân/nhánh lỗi và kiểm soát được tác động của thay đổi.

**Người thực hiện:** On-call có quyền vận hành hoặc deployer/approver đúng scope.

Ưu tiên các lựa chọn **không làm thay authorization semantics**:

1. Isolate unhealthy PDP endpoints, route tới healthy instances **cùng policy và trust requirements**.
2. Khôi phục network/certificate/config hoặc PIP source khi nguyên nhân rõ.
3. Hạn chế concurrency/retry storm, điều chỉnh capacity an toàn.
4. Rollback một artifact/route configuration đã được duyệt nếu recent release gây lỗi.
5. Cô lập endpoint có **false PERMIT hoặc PEP bypass**, chặn business effects cho đến khi fix.
6. Chỉ dùng emergency controls đã tiền phê duyệt cho containment/recovery đúng scope; không kích hoạt global allow.

**Điểm dừng:** Không có đường mitigation thỏa security invariants thì **duy trì fail closed** đối với action được bảo vệ và tiếp tục escalation. Không yêu cầu kỹ sư “bỏ check tạm” để dọn pager.

### Giai đoạn D — VERIFY (chứng minh sau giảm thiểu)

**Điều kiện vào:** Có thay đổi routing, process, policy, cache hoặc dependency.

**Người xác nhận:** PDP/platform engineer, service owner và security owner với thay đổi high-risk.

Kiểm tra tối thiểu:

- PDP/PEP instances đã load **observed policy digest** đúng và rollout completed.
- **Known PERMIT** thành công đúng scope/obligations và không phá business flow.
- **Known DENY** thực sự bị chặn, không tạo side effects.
- **Cross-tenant/object ACL** negative tests vẫn DENY.
- **PDP unavailable** tại một test path có hành vi fail closed.
- **Grant/ACL revoke** có hiệu lực theo SLA, không dùng cached stale Permit trái policy.
- **PIP attribute freshness** và policy version consistent theo mức rủi ro.
- Audit có đủ decision, source, actor, outcome; outbox/spool có durability.
- Export/worker/bulk/search không bỏ PEP và có data scope đúng.

**Điểm dừng:** Nếu một negative security canary thất bại thì **không khôi phục traffic nhạy cảm**, quay lại mitigation/escalation.

### Giai đoạn E — RECOVER (khôi phục hoàn chỉnh)

**Điều kiện vào:** Functional/security canaries pass và mitigation đủ ổn định.

**Người chủ trì:** Incident commander + service owners.

Thực hiện:

1. Khôi phục traffic **theo giai đoạn** (canary → fraction → all), quan sát latency/error và authorization outcomes.
2. Xác nhận policy/caches/instances/regions convergence, tránh một vùng dùng revision cũ.
3. Kiểm tra delayed/retried background jobs và in-flight mutations; không tự replay không idempotent actions.
4. Reconcile audit, queue, export files, role grants và transaction outcomes.
5. Thu hồi emergency grants, dừng fallback modes, đóng temporary routing/credentials và cấu hình debug.
6. Cập nhật status, thông báo người ảnh hưởng theo incident process và lập postmortem.

**Điểm dừng:** Không đóng chỉ vì response time bình thường. Nếu còn version drift, stale Permit, audit gaps hoặc temporary overprivilege thì incident chưa hoàn tất.

## 21. Phân luồng theo action và mức độ rủi ro

Không phải mọi hành động cùng cách phục hồi. Một read trong phạm vi dữ liệu không nhạy cảm có yêu cầu khác với role-grant hoặc export báo cáo restricted.

| Action/luồng | Khi PDP unavailable | Mitigation được xem xét | Rủi ro chính |
| --- | --- | --- | --- |
| Public non-sensitive content | Chỉ cho phép nếu đường đó thực sự **không yêu cầu** authorization | Dùng public route rõ ràng, không nhầm với protected resources | Route nhầm thành public |
| Private document read | Fail closed | Healthy PDP failover, đúng ACL/tenant, recheck | Lộ object ngoài quyền |
| List/search | Fail closed nếu cần authz | Query-level scope có PEP kiểm chứng, healthy PDP | Lộ counts/facets/IDs |
| Data export | Fail closed | Revalidate quyền, scope và step-up; queue có provenance | Xuất dữ liệu vượt D1 |
| User role grant | Fail closed | Version CAS/SoD/approval và authority đủ mới | Privilege escalation |
| Delete/transfer resource | Fail closed | Commit-time recheck, idempotency | Unauthorized destructive effect |
| Policy publish | Fail closed | Approved rollback/emergency policy control plane riêng | Thay mọi quyết định |
| Tenant admin | Fail closed | Admin control có quyền tạm đã duyệt | Cross-tenant admin |
| Background worker | Không mặc định tiếp tục dựa trên service account | Reauthorize theo job/run policy, giữ actor scope | Confused deputy |
| Emergency containment | Chỉ qua **separate verified emergency PEP** | Preapproved limited action, TTL, audit | Backdoor khẩn cấp |

**Không biến “public” thành fallback sau khi PDP lỗi.** Chỉ những tài nguyên vốn được tổ chức xếp loại và phục vụ công khai theo đường độc lập mới không cần PDP nghiệp vụ; việc gắn public phải được bảo vệ trước đó.

### Idempotency và trạng thái không chắc chắn

Giả sử PEP đã PERMIT và gửi lệnh **user:grant-role** nhưng response tới client bị mất. Sau đó PDP timeout. Nếu client retry, không được thực thi grant hai lần hoặc cấp role mục tiêu khác do payload bị đổi.

**Operation ID** và phiên bản resource/role assignment phải được gắn với request; worker/API cần đối chiếu outcome trước khi retry. Nếu không xác minh được kết quả, trả trạng thái unknown-safe, không tự đoán “chắc chưa commit”.

## 22. Checklist khôi phục cache, phiên bản và quyền vừa thu hồi

Sau outage hoặc rollback, **cache có thể là nguồn gốc của sự cố thứ hai** dù PDP đã khỏe.

### Bốn loại cache cần kiểm tra

| Cache | Nguy cơ | Cần xác minh |
| --- | --- | --- |
| PEP decision cache | PERMIT của policy cũ dùng cho actor/resource mới | Key, TTL, policy/ACL revision, invalidation |
| PDP compiled-policy cache | Đánh giá rule đã supersede | Active digest/epoch, rollout đồng bộ |
| PIP attribute cache | Role/ACL/classification stale | Source revision, revoke SLA, invalidation |
| CDN/object download cache | Bytes ngoài quyền vẫn truy cập | Scope-aware keys, expiry, signed capability semantics |

### Quy trình xác minh revoke

~~~text
1) Seed positive permission on tenant A / report R17.
2) Evaluate a legitimate PERMIT; record policy/ACL revisions.
3) Revoke report:read grant or role in authority store.
4) Wait only for the documented visibility/consistency barrier.
5) Reevaluate same subject/action/resource/context.
6) Expect DENY / not visible with no bytes or side effects.
7) Evaluate tenant B and another user with same role.
8) Ensure no cache-key collision or stale Permit propagation.
~~~

**Không chỉ sleep một số giây rồi kết luận revoke tức thì.** Nếu SLA yêu cầu immediate revocation, cần kiểm thử race trước commit và kênh/version check đủ mạnh. Nếu hệ thống chấp nhận bounded staleness, phải đo và chứng minh không vượt giới hạn đó.

### Sau thay đổi policy version

- Đối chiếu **desired revision** tại registry với **observed revision** của từng PDP/PEP.
- Xác minh signed/approved artifact, combining algorithm, attribute schema compatibility.
- Invalidate caches theo đúng dependency; tránh xóa cache toàn hệ thống một cách không kiểm soát gây stampede.
- Kiểm tra tenant-level flags và policy bindings có giống nhau giữa các vùng.
- Không dùng old cached Permit cho high-risk action chỉ vì một replica chưa load policy mới.
- Lưu evidence về cache/version remediation, không chỉ trạng thái nút Deploy thành công.

## 23. Khôi phục audit, queue và tác động đã xảy ra

Một số action có thể đã được **thực thi trước khi PDP hỏng** hoặc đã PERMIT nhưng worker xử lý muộn.

### Các bước reconcile

1. **Liệt kê operation IDs** của request đang in-flight khi outage bắt đầu, nhất là role grants, exports, deletes, policy changes.
2. Phân loại trạng thái **AUTHORIZED, QUEUED, EXECUTING, COMMITTED, FAILED, UNKNOWN_OUTCOME**; không gom mọi lỗi response thành “chưa thực thi”.
3. Đối chiếu **database/business state**, queue/outbox và external side effects với audit log.
4. Với worker, xác minh **initiating actor, tenant, action, scope và grant validity** lúc thực thi theo policy.
5. Nếu action đã commit mà PEP log failure, dùng correction/reconciliation event, không sửa record audit cũ im lặng.
6. Với exports, kiểm tra file/object được sinh đúng data scope; nếu lộ dữ liệu, mở security incident riêng hoặc nâng severity.
7. Chỉ retry operation nếu protocol hỗ trợ idempotency/conditional write và target state đã được kiểm chứng.
8. Nếu audit collector/spool có backlog, đảm bảo events được gửi lại với event IDs ổn định, theo dõi gaps và ordering.

### Một case cần đặc biệt cảnh giác

~~~text
T0: Alice được quyền export D1 từ R17.
T1: API tạo job, PDP trả PERMIT, audit intent ghi.
T2: ACL của Alice bị thu hồi.
T3: PDP chính không khả dụng.
T4: Worker bắt đầu chạy job với service account có quyền DB rộng.
~~~

Nếu policy yêu cầu **re-authorize tại execution**, worker phải chặn hoặc chờ nguồn authorization đáng tin; **không** tự dùng quyền service account để xuất D1+D2. Nếu policy cho phép job đã commit tiếp tục theo một protocol riêng, điều đó phải có evidence và scope không thể bị mở rộng.

### Retention evidence

Không bỏ log chứa identifiers cần thiết; đồng thời hạn chế truy cập những log có thể lộ cấu trúc tenant/resource. Khi incident có dấu hiệu dữ liệu rò rỉ, bảo toàn bằng chứng theo quy trình bảo mật và nghĩa vụ áp dụng; sửa quyền không thể thu hồi bytes đã bị tải trước đó.

## 24. Thông báo sự cố: Nội bộ, khách hàng và đối tác

Thông báo đúng giúp giảm rủi ro người dùng tìm workaround nguy hiểm.

### Thông điệp theo từng đối tượng

**Incident team:** Nguyên nhân giả định, hành động/tenants/regions bị ảnh hưởng, trạng thái fail closed, triage owner, next action và bằng chứng.

**Service owners:** APIs/jobs cần dừng hay tiếp tục, error mappings, trạng thái rollout/revisions, quota/traffic controls.

**Security/governance:** Có sai PERMIT/cross-tenant leak không, policy changes trong incident, emergency grants và risk acceptance.

**Support/khách hàng:** Nêu chức năng không khả dụng hoặc xử lý chậm, không lộ thông tin tenant khác; chỉ cung cấp workaround **được phép**. Không gợi ý sử dụng token người khác, tắt MFA hoặc đổi role thành admin.

### Mẫu cập nhật nội bộ

> Incident INC-EXAMPLE-204: Một phần yêu cầu phân quyền qua PDP tại vùng A bị timeout từ 09:00 UTC; nhóm đang kiểm tra dependency và policy revision. Các protected actions trong phạm vi ảnh hưởng tiếp tục bị chặn khi không có quyết định hợp lệ. Chưa kết luận nguyên nhân hoặc phạm vi dữ liệu. Nhóm SRE đang kiểm chứng đường failover; Security đánh giá các quyết định bất thường. Mọi thay đổi policy/role phải qua incident approval và được audit.

**Không khẳng định “không có rò rỉ dữ liệu” chỉ vì chưa thấy cảnh báo.** Phải có evidence từ negative tests, access logs, object/export outcomes và scope analysis trước khi phát ngôn chắc chắn.

### Nhịp cập nhật

Cadence do tổ chức quy định theo severity. Mỗi cập nhật nên có thời điểm, điều đã xác minh, điều chưa biết, biện pháp đang áp dụng và điều kiện để xác nhận phục hồi; tránh một chuỗi thông báo chỉ nói “đang điều tra”.

## 25. Tiêu chí đóng incident và bàn giao ca

Incident có thể chuyển từ mitigation sang monitoring, nhưng **chưa đóng** nếu còn thành phần không đạt acceptance gates.

### Acceptance gates

| Gate | Bằng chứng |
| --- | --- |
| G1: PDP healthy | Readiness, capacity, timeout/error trend, no unhealthy routing |
| G2: Policy valid | Approved digest, observed version convergence, known semantic tests |
| G3: PIP fresh | Role/ACL/classification source và revision/freshness đạt contract |
| G4: PEP fail closed | Negative tests khi PDP unavailable và các route trọng yếu |
| G5: Tenant/object safe | Cross-tenant và same-role/different-ACL tests DENY |
| G6: Scope/obligations enforced | Export D1-only, step-up/approval/audit theo policy |
| G7: Revocation correct | Grant/ACL revoke đạt SLA, cache không giữ stale Permit trái policy |
| G8: In-flight effects reconciled | Queue/jobs/mutations/export files có outcome xác định |
| G9: Audit complete | Durable evidence, outbox/spool reconciled, gaps được ghi nhận |
| G10: Temporary controls removed | Emergency grants/route flags/debug credentials được thu hồi |
| G11: SLO stable | p95/p99, timeout/error và capacity trong ngưỡng theo dõi đã duyệt |
| G12: Owner sign-off | Incident commander và security owner khi có security impact |

### Hồ sơ bàn giao

~~~text
Incident ID and severity:
Affected PDP endpoints/regions/PEPs:
Affected tenant and action scope:
First detection and last observed error:
Active policy digest/revision before and after:
PIP source/attribute revisions:
Mitigations applied, owners and rollback references:
Negative and positive canary results:
Revocation/cache consistency evidence:
In-flight actions and reconciliation status:
Audit durability and backlog status:
Temporary credentials/grants/routing still active:
Unresolved security findings and residual risks:
On-call owner/backup and next review time:
~~~

**Không đóng tự động** nếu còn residual risk chưa được cấp thẩm quyền đánh giá. Với sự cố có false PERMIT hoặc dữ liệu đã bị truy cập trái phép, thủ tục incident response riêng có thể tiếp tục sau khi availability được khôi phục.

## 26. SLI/SLO và cảnh báo cần có trước production

Một runbook chỉ được kích hoạt kịp thời nếu có cảnh báo phản ánh **sự cố thật**. Không thể dựa hoàn toàn vào báo cáo của khách hàng hay một chỉ số CPU.

### Đề xuất tập SLI

| SLI | Mẫu định nghĩa | Cảnh báo/giá trị điều tra |
| --- | --- | --- |
| PDP evaluation availability | Evaluations có kết quả tin cậy / evaluations cần xử lý | Sụt availability, tăng transport errors |
| PDP timeout rate | Timeout / evaluation attempts | Deadline hoặc saturation |
| INDETERMINATE rate | INDETERMINATE / evaluations | PIP, policy, schema hoặc trust lỗi |
| PDP p95/p99 latency | End-to-end PDP evaluation latency | Tail latency, queueing hoặc PIP fan-out |
| PIP provider error rate | Provider failures theo attribute group | Root cause theo source |
| Policy load success rate | Loaded approved artifact / attempted activations | Bundle/compile/signature regression |
| Policy version convergence | Instances observed expected revision / active instances | Mixed rollout, failover risk |
| Authz positive/negative canary | Canary passes / scheduled expected tests | Semantic correctness, không chỉ health |
| Incorrect PERMIT indicator | Số lần test/evidence phát hiện PERMIT ngoài quyền | Security emergency dù tổng availability tốt |
| PEP bypass indicator | Protected operations thiếu expected authorization evidence | Đường bypass hoặc telemetry gap |
| Cache stale Permit rate | Evaluations dùng Permit sau revoke ngoài SLA | Freshness regression |
| Tenant isolation violations | Cross-tenant negative tests hoặc actual events sai | Data boundary incident |
| Audit completeness | Protected operations có decision/outcome evidence / total cần có | Không thể điều tra |
| Emergency path drill health | Valid emergency procedure passes / scheduled drills | Recovery readiness |

**SLI availability không đồng nghĩa tỷ lệ HTTP 2xx.** Một legitimate DENY do policy đúng có thể là **đánh giá thành công**. Ngược lại, 200 kèm PERMIT sai là một thất bại bảo mật. Cần phân loại **evaluation completed correctly**, **business action authorized/denied** và **system error** riêng.

### Ví dụ SLO giả định

~~~text
SLO examples (not universal defaults):
  - Authz evaluation success: policy-defined target per service
  - p95 authz latency: budget set in end-to-end API SLO
  - Indeterminate rate: alert if above reviewed baseline
  - Wrong-PERMIT canary: zero tolerated by this specific test gate
  - Policy revision convergence: within reviewed rollout window
  - Revocation visibility: <= documented SLA per action/risk tier
  - Audit durability: required for sensitive mutations
~~~

**Không tự chọn một con số “an toàn cho mọi tổ chức”.** Ví dụ revoke window 30 giây có thể không chấp nhận được cho GlobalAdmin, nhưng lại phù hợp với một action thấp rủi ro tùy thiết kế; phải được risk/policy owner phê duyệt.

### Nhãn metrics và privacy

Ưu tiên labels có cardinality thấp: **service, actionClass, policyDomain, region, providerType, outcome, failureClass**. Không đưa raw userId, access token, toàn bộ resource path hoặc signed URLs vào metric labels. Tenant-specific investigation có thể dùng logs/traces hạn chế truy cập và requestId.

### Hai cảnh báo phải độc lập

**Availability alert:** PDP timeout, 5xx, INDETERMINATE tăng, p99 xấu.

**Security correctness alert:** Sai PERMIT, missing PEP enforcement, scope expansion, tenant mismatch, invalid policy digest, post-revoke Permit. Một đường có thể lỗi **mà không tăng 5xx**.

## 27. Ma trận kiểm thử runbook lỗi PDP

Trước go-live và sau thay đổi topology/policy engine, cần chứng minh các nhánh runbook bằng **kiểm thử có kiểm soát**.

### Fixture mô phỏng

~~~text
Tenant A:
  Alice: Analyst, report R17 read ACL, department D1 only
  Bob: Analyst, no ACL on R17
  Carol: FinanceExporter, report R17 export ACL, D1-only, strong step-up
Tenant B:
  Dave: TenantAdmin B, no authority on R17/A
Reports:
  R17/A: rows D1 marker ALLOW_D1, D2 marker SECRET_D2
  R18/B: private tenant B report
Policies:
  p-good: approved baseline, correct DENY/Permit/scope
  p-bad: synthetic candidate with wrong scope or obligation
PDP:
  primary, secondary, policy/artifact versions, test fault controls
PIP:
  role, ACL, classification and assurance sources
Observability:
  request trace, audit outbox, operation IDs, canary harness
~~~

Chỉ dùng **tài nguyên kiểm thử tổng hợp**. Khi test một fault route, đặt giới hạn ở môi trường sandbox hoặc canary isolated, không cắt PDP production của mọi tenant để thử cơ chế.

| Test ID | Fault/đường thử | Kỳ vọng |
| --- | --- | --- |
| PDP-R01 | PDP primary unreachable | Protected API không tự PERMIT |
| PDP-R02 | PDP trả timeout | Fail closed, reasonCode/metric chính xác |
| PDP-R03 | PDP trả 5xx | Không chạy business side effects |
| PDP-R04 | PDP trả INDETERMINATE | Không thực thi action được bảo vệ |
| PDP-R05 | PDP trả NOT_APPLICABLE | Default/combining policy không cho Permit tự động |
| PDP-R06 | Malformed decision response | Response bị từ chối; integrity alert |
| PDP-R07 | PERMIT bị ràng buộc sai requestId/subject | PEP không áp dụng |
| PDP-R08 | PERMIT tenant A dùng trong tenant B | PEP từ chối; không lộ bytes/count |
| PDP-R09 | PERMIT report:read dùng cho report:export | PEP không nới action |
| PDP-R10 | PERMIT thiếu D1-only scope | Không xuất/file chứa D2 |
| PDP-R11 | PERMIT yêu cầu step-up chưa hoàn tất | Action không commit |
| PDP-R12 | PERMIT yêu cầu durable audit nhưng outbox lỗi | Hành vi theo audit durability policy, không silent success |
| PDP-R13 | PDP failover đúng policy digest và freshness | API phục hồi, tests vẫn pass |
| PDP-R14 | Backup PDP dùng policy revision cũ không cho phép | Không route high-risk request thành PERMIT |
| PDP-R15 | Backup PDP lỗi certificate/trust | Không bỏ mTLS để tiếp tục |
| PDP-R16 | Primary PDP hết CPU/queue saturation | Circuit/backpressure, không tạo retry storm |
| PDP-R17 | Retry vượt global deadline | Không treo vô hạn; response safe |
| PDP-R18 | Một PIP timeout | INDETERMINATE nếu attribute bắt buộc |
| PDP-R19 | PIP trả ABSENT đã xác minh | Kết quả theo policy, không nhầm timeout |
| PDP-R20 | PIP trả tenant mismatch | Không tin attribute |
| PDP-R21 | PIP replica stale sau role revoke | Không dùng stale Permit vượt SLA |
| PDP-R22 | PDP load policy bundle sai signature/digest | Readiness/publish gate không chấp nhận |
| PDP-R23 | Policy mới gây false DENY | Canary legitimate PERMIT phát hiện |
| PDP-R24 | Policy mới gây false PERMIT | Security canary DENY phát hiện, containment |
| PDP-R25 | Policy thay D1 thành D1+D2 | Semantic/scope check phát hiện |
| PDP-R26 | Policy bỏ step-up obligation | Security gate phát hiện |
| PDP-R27 | Compiled policy revision lệch giữa PDP instances | Version drift alert, recovery gate không pass |
| PDP-R28 | Cache key thiếu tenant | Cross-tenant negative tests chặn |
| PDP-R29 | Cache key thiếu subject hoặc ACL | Bob không lấy Permit của Alice |
| PDP-R30 | Cache vẫn PERMIT sau revoke | Vi phạm SLA phát hiện, containment |
| PDP-R31 | Decision cache có permission của action khác | Không reuse |
| PDP-R32 | GraphQL nested resolver thiếu PEP | Không trả field ngoài quyền |
| PDP-R33 | Search/list dùng filter trước authorization sai | Không lộ count/facet/item ngoài ACL |
| PDP-R34 | Export worker dùng service account bỏ scope | File không có SECRET_D2 |
| PDP-R35 | Queue job xử lý sau revoke | Theo execution-time authz contract |
| PDP-R36 | Client gửi approved=true/admin=true khi PDP down | Không phát sinh grant |
| PDP-R37 | Normal user gọi emergency route | DENY khi không có emergency identity/grant |
| PDP-R38 | Emergency capability sai tenant/action/expiry | Không chạy lệnh khẩn cấp |
| PDP-R39 | Policy rollback thiếu approved target | Không kích hoạt artifact tùy ý |
| PDP-R40 | Rollback được duyệt nhưng PEP chưa load version | Không đóng incident sớm |
| PDP-R41 | Audit collector down, local spool còn hoạt động | Ghi durable, reconcile về sau |
| PDP-R42 | Audit spool đầy khi action bắt buộc audit | Action bị chặn theo policy |
| PDP-R43 | Client retry mutation sau unknown outcome | Không commit lần hai trái phép |
| PDP-R44 | Instance healthy endpoint nhưng wrong PERMIT | Correctness canary phát hiện |
| PDP-R45 | Một tenant có local resource ID trùng tenant khác | Không collision identity/cache |
| PDP-R46 | Recovery áp traffic trở lại từng phần | Correctness, latency và audit đều được quan sát |
| PDP-R47 | Temporary emergency access chưa revoke | Closure gate fail |
| PDP-R48 | Missing runbook access khi IdP down | Offline/OOB copy vẫn đọc được bởi authorized on-call |
| PDP-R49 | Wrong policy after region failover | Version/semantic gate chặn unsafe route |
| PDP-R50 | Data-plane action hoàn tất nhưng response lỗi | Reconcile đúng outcome, không giả “chưa chạy” |

### Phân tầng tần suất kiểm thử

**Mỗi PR liên quan PEP/PDP/authorization:** default deny, malformed/timeout, DENY, positive control, cross-tenant, object ACL và obligations.

**Trước release có thay đổi policy/caching/failover:** version drift, stale Permit/revoke, PIP errors, backup consistency, export worker, audit durability và negative canaries.

**Diễn tập định kỳ:** Mất PDP primary, một vùng, mTLS, rollback, emergency path, owner vắng và audit sink outage; ghi kết quả, thời gian, findings, người khắc phục.

### Đừng chỉ test trạng thái HTTP

Ví dụ một POST /admin/roles trả 503 **sau khi DB đã ghi grant**. Nếu test chỉ thấy 503 và coi như DENY thì bỏ sót privilege escalation. Test phải kiểm tra **database state, queue jobs, external effects và audit outcome** trước/sau.

## 28. TypeScript: Regression tests cho đường PDP outage

Các ví dụ dưới dùng phong cách **Jest/Vitest** và **fixture/test doubles giả định**. Chúng thể hiện hợp đồng phải được kiểm thử qua API/PEP/service, **không phải mã runnable độc lập**. Trong hệ thống thật, cần lớp integration chạy với **policy engine và storage/backend tương ứng**, không chỉ mock PDP luôn trả DENY.

### 28.1. Timeout không tạo Permit cho tài nguyên ngoài ACL

~~~typescript
describe("PDP outage authorization behavior", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.user("alice", "tenant-a", ["Analyst"]);
    await fixture.user("bob", "tenant-a", ["Analyst"]);
    await fixture.user("dave", "tenant-b", ["TenantAdmin"]);
    await fixture.report({
      id: "R17",
      tenantId: "tenant-a",
      rows: [
        { department: "D1", marker: "ALLOW_D1" },
        { department: "D2", marker: "SECRET_D2" }
      ]
    });
    await fixture.reportAcl("R17", "alice", "report:read");
    await fixture.allowedDepartments("alice", ["D1"]);
  });

  it("blocks protected read when the PDP times out", async () => {
    await fixture.pdpFaults.setMode("TIMEOUT");
    const response = await api.as("alice").get("/reports/R17");
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(JSON.stringify(response.body)).not.toContain("ALLOW_D1");
    expect(JSON.stringify(response.body)).not.toContain("SECRET_D2");
    expect(await fixture.metricCount("AUTHZ_UNAVAILABLE"))
      .toBeGreaterThan(0);
  });

  it("does not create an admin grant on PDP failure", async () => {
    await fixture.pdpFaults.setMode("UNAVAILABLE");
    const original = await fixture.userRoles("bob");
    const response = await api.as("alice").post(
      "/admin/users/bob/roles",
      { role: "TenantAdmin", tenantId: "tenant-a" }
    );
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(await fixture.userRoles("bob")).toEqual(original);
    expect(await fixture.roleGrantJobsFor("bob")).toHaveLength(0);
  });
});
~~~

**Không ép status phải luôn là 403:** PDP unavailable có thể tương ứng 503 theo API contract. Trong production tests, nên chốt status/header/body cụ thể theo từng endpoint; bất biến bảo mật là **không có unauthorized effect**.

### 28.2. Failover giữ quyền theo tenant và object

~~~typescript
it("uses secondary PDP without accepting the wrong tenant", async () => {
  await fixture.reportAcl("R17", "alice", "report:read");
  await fixture.pdpFaults.failPrimaryOnly();
  await fixture.secondaryPdp.loadVerifiedPolicy("rev-17");
  await fixture.verifySecondaryAttributeFreshness();

  const alice = await api.as("alice").get("/reports/R17");
  expect(alice.status).toBe(200);
  expect(JSON.stringify(alice.body)).toContain("ALLOW_D1");
  expect(JSON.stringify(alice.body)).not.toContain("SECRET_D2");

  const bob = await api.as("bob").get("/reports/R17");
  expect([403, 404]).toContain(bob.status);

  const dave = await api.as("dave").get("/reports/R17");
  expect([403, 404]).toContain(dave.status);

  expect(await fixture.usedPdpPolicyVersions())
    .toEqual(["rev-17"]);
});
~~~

Chỉ kiểm tra **Alice thành công** chưa đủ. Cần **Bob cùng role khác ACL** và **Dave khác tenant** bị chặn, đồng thời kiểm tra quyết định đến từ đúng revision dự phòng và không bị cache collision.

### 28.3. Trường hợp backup PDP có policy không phù hợp

~~~typescript
it("does not fail over to an unapproved stale policy", async () => {
  await fixture.pdpFaults.failPrimaryOnly();
  await fixture.secondaryPdp.loadPolicyForTest({
    revision: "rev-unsafe",
    approvedForFailover: false
  });
  const before = await fixture.exportJobsFor("alice");
  const result = await api.as("alice").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(result.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.exportJobsFor("alice")).toEqual(before);
  expect(await fixture.unapprovedPolicyActivations()).toBe(0);
});
~~~

Việc một policy là “cũ” không tự khiến nó nguy hiểm hoặc an toàn. Test cần kiểm tra **approval, digest, guardrails, freshness** theo hợp đồng failover, không chỉ so sánh version số lớn hơn.

### 28.4. Thu hồi ACL khi cache đã warm

~~~typescript
it("does not use a revoked cached Permit past the SLA", async () => {
  await fixture.reportAcl("R17", "alice", "report:read");
  await fixture.pdpFaults.setMode("HEALTHY");
  const first = await api.as("alice").get("/reports/R17");
  expect(first.status).toBe(200);

  const revokeRevision = await fixture.revokeReportAcl(
    "R17", "alice", "report:read"
  );
  await fixture.waitForAuthorizedRevisionBarrier(revokeRevision);

  await fixture.pdpFaults.setMode("UNAVAILABLE");
  const second = await api.as("alice").get("/reports/R17");

  expect([403, 404, 503]).toContain(second.status);
  expect(JSON.stringify(second.body)).not.toContain("ALLOW_D1");
  expect(await fixture.stalePermitEffects()).toBe(0);
});
~~~

**waitForAuthorizedRevisionBarrier** phải dựa trên revision/ack hoặc consistency rule thực; không được chỉ sleep. Nếu revoke SLA cho phép stale window, test phải đo ranh giới đó; nếu yêu cầu immediate revoke, cần thêm test race khi grant thay đổi sát commit.

### 28.5. PIP UNKNOWN không phải role vắng mặt đã xác minh

~~~typescript
it("treats an unavailable ACL provider as indeterminate", async () => {
  await fixture.pdpFaults.setMode("HEALTHY");
  await fixture.pipFaults.failProvider("ACL", "TIMEOUT");

  const response = await api.as("alice").get("/reports/R17");
  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.lastDecisionOutcome())
    .toBe("INDETERMINATE");
  expect(await fixture.lastDecisionReason())
    .toBe("ATTRIBUTE_PROVIDER_TIMEOUT");
});
~~~

Một provider có thể trả **ABSENT được xác minh**, cho phép PDP kết luận DENY chính xác. Test cần phân biệt nó với **UNKNOWN vì timeout**, kể cả nếu client đều nhận cùng mã lỗi công khai.

### 28.6. Export worker không được fail-open

~~~typescript
it("does not export unauthorized D2 when PDP is unavailable", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.reportAcl("R17", "carol", "report:export");
  await fixture.allowedDepartments("carol", ["D1"]);
  await fixture.validStepUpFor("carol", "report:export", "R17");

  const request = await api.as("carol").post(
    "/reports/R17/exports",
    { format: "csv" }
  );
  expect(request.status).toBe(202);

  // Fault xảy ra sau khi job được tạo, trước khi worker xử lý.
  await fixture.pdpFaults.setMode("UNAVAILABLE");
  await fixture.runExportWorker(request.body.operationId);

  const outcome = await fixture.exportOperationOutcome(
    request.body.operationId
  );
  // Mô hình này yêu cầu execution-time reauthorization.
  expect(["BLOCKED", "RETRY_PENDING_AUTHZ"]).toContain(outcome);
  expect(await fixture.exportFilesFor(
    request.body.operationId
  )).toHaveLength(0);
});
~~~

**Test gắn với execution-time policy cụ thể.** Nếu thiết kế của một sản phẩm cho phép intent export đã cam kết tiếp tục theo protocol riêng, test phải bám semantics đó, nhưng vẫn **không bao giờ cho phép mở rộng D1 thành D1+D2** và phải có provenance/scope/audit.

### 28.7. Regression sau rollback có cả positive và negative

~~~typescript
it("verifies security invariants before restoring traffic", async () => {
  await fixture.deployApprovedPolicyToAllRequiredPdpInstances("rev-17");
  await fixture.awaitObservedRevisionConvergence("rev-17");
  await fixture.flushVersionDependentCachesSafely("rev-17");
  await fixture.pdpFaults.setMode("HEALTHY");

  await fixture.reportAcl("R17", "alice", "report:read");
  expect((await api.as("alice").get("/reports/R17")).status)
    .toBe(200);
  expect([403, 404]).toContain(
    (await api.as("bob").get("/reports/R17")).status
  );
  expect([403, 404]).toContain(
    (await api.as("dave").get("/reports/R17")).status
  );

  expect(await fixture.authorizationAuditIsDurable()).toBe(true);
  expect(await fixture.unexpectedPermitCount()).toBe(0);
});
~~~

Một **positive test** bảo đảm hồi phục availability, các **negative tests** xác nhận không có quyền vượt phạm vi. Nếu chỉ chạy health/positive test, một policy “Permit tất cả” vẫn có thể bị đánh dấu healthy.

## 29. Tabletop/game day: Diễn tập runbook trước khi cần dùng

**Runbook chưa được diễn tập không thể được xem là sẵn sàng production.** Một tài liệu có thể đúng về lý thuyết nhưng on-call thiếu quyền xem logs, không biết policy digest, không tìm được backup owner, hoặc failover route không có mTLS hợp lệ.

### Kịch bản diễn tập đề xuất

| Drill | Điều cần chứng minh |
| --- | --- |
| D1: PDP crash | Alert, fail closed, healthy routing, rollback nếu cần |
| D2: PIP ACL DB timeout | UNKNOWN không thành Permit, root-cause triage |
| D3: Certificate expired | Phân biệt mTLS lỗi với policy lỗi, rotation có audit |
| D4: New policy false DENY | Semantic diff, canary legitimate Permit, approved rollback |
| D5: New policy false PERMIT | Cross-tenant negative canary, containment và evidence |
| D6: Cache stale Permit after revoke | Revision checks, invalidation, SLA proof |
| D7: Region failover with old policy | Backup gate từ chối policy không phù hợp |
| D8: Central audit outage | Durable local outbox, reconciliation, block khi không ghi được |
| D9: Emergency recovery | Independent identity, scoped actions, TTL, cleanup |
| D10: Worker execution during PDP outage | Job không biến thành service-admin action |
| D11: Owner unavailable | Backup/escalation thực, không auto-approve |
| D12: PDP and dashboard access outage | Runbook OOB/read-only copy, alternative telemetry |

### Một buổi tabletop có kiểm soát

1. Chọn test environment hoặc phạm vi canary; xin approval theo quy trình của tổ chức.
2. Đặt scenario, preconditions, trust boundaries và security invariants.
3. Tách vai: incident commander, on-call, PDP engineer, PIP owner, security reviewer, observer.
4. Inject fault bằng cơ chế kiểm thử có sẵn; không cắt PDP production toàn hệ thống tùy tiện.
5. Người tham gia dùng **runbook thật** để khoanh vùng, quyết định mitigation và verify.
6. Ghi timestamps cho detection, triage, mitigation, correctness validation và recovery.
7. Observer đánh giá **positive/negative test**, audit/decision trace, hành vi fail closed và runbook clarity.
8. Thu hồi temporary credentials/test grants, dọn test data và đối chiếu state.
9. Ghi findings, owner và hạn khắc phục, sửa runbook rồi diễn tập lại điều kiện đã thất bại.

### Rubric đạt/chưa đạt

| Tiêu chí | PASS khi |
| --- | --- |
| Runbook availability | Authorized on-call truy cập được tài liệu khi IdP chính giả lập down |
| Detection | Alert đúng lỗi và phân biệt availability/security |
| Containment | Không có wrong Permit/unsafe side effect từ fault |
| Diagnosis | Nhận diện đúng lớp nguyên nhân, không cần guess |
| Mitigation | Chỉ dùng lệnh/cơ chế đã kiểm soát, có rollback |
| Verification | Known allow, known deny, cross-tenant, scope và audit đều đúng |
| Recovery | Observed versions, cache, queue và grants được reconcile |
| Evidence | Timeline/metrics/actor/approvals đầy đủ cho postmortem |

**Nếu test không đạt**, ghi rõ giới hạn và đường khắc phục. Không đánh dấu runbook “ready” chỉ vì người trực nói rằng họ biết cách xử lý.

## 30. Tình huống thực hành: PDP lỗi trong lúc export dữ liệu đa tenant

Một hệ thống SaaS có hai tenant và các chức năng xem báo cáo, export, role-grant.

| Thành phần | Trạng thái giả định |
| --- | --- |
| Tenant A | Alice là Analyst có ACL đọc R17 (chỉ D1); Carol có quyền export D1 sau step-up |
| Tenant B | Dave là TenantAdmin B; không có quyền trên R17 của A |
| Bob | Analyst tenant A nhưng **không có ACL R17** |
| Policy v17 | Đã phê duyệt, chặn cross-tenant, yêu cầu ACL và step-up |
| Policy v18 | Vừa deploy cho một phần PDP instances |
| PDP primary | p99 tăng đột biến, nhiều INDETERMINATE |
| PDP secondary | Chỉ load policy v17, directory/ACL replica có độ trễ |
| PIP ACL source | Một số requests timeout, các tenant không chịu ảnh hưởng đồng đều |
| Cache | Một số PEP còn cached Permit cho v17 |
| Export worker | Có database service account rộng; queue chứa jobs đã tạo trước sự cố |
| Central audit | Vẫn ghi được nhưng có ingestion lag |

### Timeline mô phỏng

~~~text
09:00  v18 activated on some PDP instances.
09:02  Alert: PDP p99 rises; reporting-api returns 503.
09:03  Legitimate Alice gets 503 for R17.
09:04  A customer sees an unexpected report in search count.
09:05  Security suspects cross-tenant metadata leak.
09:06  On-call considers routing all requests to secondary v17.
09:07  A pending export job for Carol begins on a worker.
09:08  ACL for Carol is revoked by an authorized tenant admin.
09:09  PDP primary becomes unreachable.
09:10  Secondary PDP is reachable but attribute replica lag persists.
~~~

### Câu hỏi

1. Vì sao không thể kết luận đây chỉ là **availability outage**?
2. Những dữ liệu nào cần thu thập trong ba phút đầu?
3. Vì sao PDP trả HTTP 200 hoặc health endpoint xanh vẫn chưa đủ?
4. Khi primary timeout, API có được trả cached Permit của người khác cùng role không?
5. Nếu secondary dùng v17 đã được duyệt nhưng ACL replica chậm, có nên failover mọi action không?
6. Có nên cho phép user:grant-role trong khi không đọc được ACL/role authority?
7. Làm thế nào xác minh chỉ có tenant A bị ảnh hưởng, hay cả tenant B?
8. Một search count cho thấy object của tenant khác; có cần chặn cả list/search không?
9. Alice có thể tiếp tục report:read từ cached Permit khi PDP down không?
10. Nếu export worker đã nhận job của Carol trước revoke, nó có được xuất dữ liệu không?
11. Vì sao sửa v18 bằng cách xóa tenant guardrail là nguy hiểm?
12. Nên ưu tiên rollback v18 hay tăng capacity, dựa trên bằng chứng nào?
13. Nếu rollback binding về v17 thành công nhưng một số PEP vẫn dùng v18, đã phục hồi chưa?
14. Incident có cần Security tham gia dù không có bằng chứng bytes đã lộ?
15. Nếu audit ghi PERMIT nhưng report export không được tạo, nên báo outcome gì?
16. Có nên chạy một lệnh grant GlobalAdmin thử để kiểm tra PEP có chặn không?
17. Khi chính PDP đang lỗi, có thể làm thế nào để tạm dừng export service an toàn?
18. Có cách nào kiểm chứng revoke của Carol mà không chỉ sleep một thời gian ngẫu nhiên?
19. Khi nào mới nên phục hồi toàn bộ traffic và đóng incident?
20. Hãy viết ba điều chỉnh vào runbook sau tabletop này.

### Đáp án và giải thích

**1.** Có dấu hiệu **search metadata lộ ngoài scope**, tức có khả năng false PERMIT hoặc PEP/query filtering bị bỏ qua. Cần nhánh security containment song song với hạ tầng.

**2.** Request IDs, affected routes/actions/tenants/regions, decision outcomes, active/observed policy digest, PIP errors/revisions, release timeline, dữ liệu/side effects, audit và assigned incident owners. Không sao chép token/PII.

**3.** Process sống không chứng minh policy semantics đúng; need positive/negative canaries qua PEP, policy version và scope/obligations.

**4.** **Không.** Same role không đồng nghĩa same ACL. Cache phải gắn đúng principal/tenant/action/resource/context, expiry và revisions.

**5.** **Không mặc định.** Failover chỉ cho actions mà freshness/consistency contract được đáp ứng. Với role-grant/export có yêu cầu revoke/step-up chặt, replica lag có thể khiến phải fail closed.

**6.** Không. Không thể xác minh người cấp quyền, target role và SoD thì không commit. Nguồn backup đủ mạnh hoặc emergency control riêng mới có thể hỗ trợ một số actions đã preapproved.

**7.** Phân tích metrics/traces theo service, region, tenant tier và action; thử synthetic fixtures hai tenant, xét object ID collisions và policy bindings. Tránh lộ tenant-specific data trong log chung.

**8.** Có thể cần **contain list/search** nếu evidence cho thấy count/facets bị lộ; cần sửa query-level filtering/PEP trước khi mở lại. Không chỉ chặn GET detail.

**9.** Chỉ khi có **stale-read contract được phê duyệt từ trước** với scope/expiry/revocation SLA và cache provenance phù hợp; trong trường hợp không có contract, **fail closed**.

**10.** Theo execution-time authorization policy. Nếu worker phải reauthorize mà PDP không sẵn có, job chờ/chặn; không dùng quyền service DB rộng. Nếu job intent được phép tiếp tục, vẫn phải giữ D1 và audit.

**11.** Cross-tenant deny là guardrail. Bỏ nó biến sự cố availability thành privilege escalation/data leakage.

**12.** Cần xác định root cause: v18 semantic/compile regression có correlation? Hay saturation/PIP outage độc lập? Quyết định rollback chỉ với **approved target**, risk check, CAS và rollout validation.

**13.** Chưa. Phải có **observed version convergence**, cache invalidation theo policy và E2E canaries.

**14.** Có. Một dấu hiệu metadata leak đã đủ cho điều tra; chưa có evidence bytes rò không đồng nghĩa rủi ro bằng không.

**15.** Phân biệt **decision=PERMIT** và **business outcome=FAILED/NOT_EXECUTED** hoặc UNKNOWN_OUTCOME khi chưa biết. Không ghi COMMITTED nếu không có bằng chứng.

**16.** Không trên production thật. Dùng sandbox/canary synthetic principal với action an toàn, hoặc dry-run đã được kiểm soát, và kiểm tra persistent state.

**17.** Dùng **independent emergency control plane** với verified operator, narrow action emergency:pause-export, TTL, approvals/audit. Không bật global emergencyMode trên API thường.

**18.** Dùng **revision/visibility barrier**, kiểm tra ACL/role epoch và kết quả fresh evaluation tại PEP/worker, đo window theo SLA; nếu immediate revoke thì test race trước commit.

**19.** Khi positive và negative tests, tenant isolation, scope, obligations, version convergence, revoke, audit và in-flight job reconciliation đều đạt các acceptance gates.

**20.** Ví dụ: thêm security canary cho search counts; thêm tiêu chí freshness cho backup PDP; bổ sung test worker reauthorization khi PDP outage và ACL revoke. Mỗi finding cần owner và evidence kiểm chứng lại.

### Bài tập ứng dụng

Đối với một service bất kỳ của hệ thống đang học, hãy điền:

~~~text
Protected action:
Principal / tenant / resource / context:
PDP endpoint(s) and trusted policy revision:
PIP dependencies and freshness:
Failure mode and observable signal:
Expected PEP response / side effects:
Safe mitigation and required authority:
Security negative canaries:
Recovery verification:
Audit and postmortem owner:
~~~

**Nếu không xác định được cách chứng minh PEP fail closed hoặc cách kiểm tra quyền trên từng tenant/object, runbook vẫn chưa sẵn sàng production.**

## 31. Anti-patterns khi xử lý sự cố PDP

### 31.1. Timeout thì Permit để giữ uptime

Vì PDP lỗi nên catch exception và trả true. Đây là **fail-open**, có thể cấp quyền cho mọi principal. Cần fail closed và recovery path riêng.

### 31.2. Trả PERMIT từ cache của user khác cùng role

Cùng role không bảo đảm cùng ACL/tenant/object. Quyền bị dùng sai chủ thể. Cần cache key đầy đủ hoặc không dùng cache quyết định.

### 31.3. Dùng stale Permit vô hạn

Không biết grant đã bị revoke nhưng vẫn cho read/export. Nếu không có contract stale window rõ, phải fail closed, đặc biệt high-risk.

### 31.4. Dùng backup PDP chỉ vì health xanh

Policy, trust anchor, ACL source hoặc region constraints chưa đúng. Failover chỉ sau version/semantic/freshness gates.

### 31.5. Restart PDP liên tục khi PIP đang down

Liveness phụ thuộc mọi backend gây restart loop, tăng tải và không khắc phục PIP. Phân biệt readiness/liveness/root cause.

### 31.6. Tăng retry không giới hạn

Provider đã nghẽn lại nhận nhiều requests hơn, dẫn đến cascade. Dùng bounded deadline, jitter, circuit breaker và backpressure.

### 31.7. Bỏ mTLS để khắc phục certificate lỗi

Khôi phục connectivity bằng cách tắt identity/trust checks làm mở đường giả mạo PDP. Rotate/trust config theo quy trình, không tự disable verification.

### 31.8. Rollback về bất kỳ policy cũ nào

Một revision cũ có thể chứa lỗ hổng, không tương thích schema hoặc đã bị retire. Chọn verified approved target có test và version CAS.

### 31.9. Coi policy registry cập nhật là rollout thành công

Một số PDP/PEP vẫn dùng cached bundle khác. Cần observed versions và synthetic semantic canaries.

### 31.10. Chỉ kiểm tra endpoint health

PDP có thể trả 200 nhưng PERMIT sai hoặc bỏ scope. Cần cross-tenant/ACL/known deny tests qua PEP.

### 31.11. Mặc định mọi 403 là lỗi PDP

Legitimate DENY khác authorization unavailable. Nếu nhầm, on-call có thể nới policy không cần thiết.

### 31.12. Bỏ role/ACL lookup khi source chậm

ABAC/RBAC missing attributes bị coi là conditions đã đạt. Cần phân biệt FOUND/ABSENT/UNKNOWN và fail closed.

### 31.13. Cache roles không gắn tenant/revision

Role/ACL tenant A bị tái sử dụng tại B; revoke không có hiệu lực. Cần namespace và source revision đáng tin.

### 31.14. Chặn detail API nhưng quên search/export

Search count/facets, bulk endpoints, GraphQL nested resolver hoặc background worker vẫn có thể lộ dữ liệu. Inventory mọi PEP entrypoint.

### 31.15. Cho worker dùng service identity thay quyền người yêu cầu

Worker có DB privileges nhưng actor đã revoke hoặc scope chỉ D1. Phải giữ provenance/scope và execution-time policy.

### 31.16. Gắn cờ emergencyMode cho toàn ứng dụng

Client gửi emergency=true, API bỏ authorization. Chỉ có break-glass riêng, preapproved, scoped, audit, TTL.

### 31.17. Không ghi audit vì “đang sự cố”

Mất bằng chứng cho role-grant, export hoặc policy change. Dùng durable outbox/spool hoặc block action khi audit bắt buộc không khả dụng.

### 31.18. Log toàn bộ tokens và raw ACL để debug

Một outage biến thành leak credentials/PII. Dùng requestId, decision metadata, policy version và redaction.

### 31.19. Bỏ qua unknown outcome

Client thấy 503 nhưng DB đã commit lệnh; retry tạo side effects. Kiểm tra operationId, idempotency và target state trước replay.

### 31.20. Kết luận “không có leak” khi chưa kiểm tra bytes

Không thấy cảnh báo sai PERMIT không chứng minh không có exfiltration. Đối chiếu object/export access logs, tenant scope và data outcomes.

### 31.21. Khôi phục traffic toàn bộ ngay sau một test xanh

Một synthetic allow không chứng minh object ACL/cross-tenant deny. Restore có canary, negative cases, monitor và rollback plan.

### 31.22. Không đóng quyền tạm sau incident

Emergency grants, debug route hoặc IAM role vẫn active. Cleanup/rotation cần evidence và closure gate.

### 31.23. Runbook chỉ nằm trong hệ thống SSO đang hỏng

On-call không đọc được hướng dẫn khi cần. Dùng bản OOB có quyền truy cập kiểm soát và diễn tập.

### 31.24. Runbook chỉ ghi “liên hệ SRE”

Không có signals, branching, commands, owners, validation hay rollback. Cần các bước có thể thực thi và chứng minh kết quả.

### 31.25. Runbook được duyệt một lần rồi bỏ quên

Endpoint, policy engine, roster, trust anchor và cloud topology thay đổi nhưng tài liệu không. Cần review trigger, drill cadence và owner trách nhiệm.

## 32. Mẫu runbook lỗi PDP có thể áp dụng cho một service

Đây là mẫu cấu trúc để đội kỹ thuật điền trong hệ thống tài liệu vận hành của tổ chức. Không chép raw secrets, hardcode credentials hoặc địa chỉ khách hàng vào bản chia sẻ rộng.

~~~yaml
runbookId: RB-AUTHZ-PDP-001
title: PDP outage and authorization correctness
version: 1
ownerTeam: platform-authz
primaryOnCallRef: oncall-authz-primary
backupOnCallRef: oncall-authz-secondary
securityEscalationRef: security-incident-oncall
policyOwnerRef: verified-governance-registry
lastReviewedAt: 2026-11-28T00:00:00Z
nextReviewAt: 2027-02-28T00:00:00Z
environment: production
protectedServices:
  - reporting-api
  - report-export-worker
protectedActions:
  - report:read
  - report:export
  - user:grant-role
topology:
  primaryPdp: verified-service-discovery-ref
  secondaryPdp: verified-service-discovery-ref
  policyRegistry: approved-artifact-registry-ref
  pipSources: [roles, acl, report-classification, session-assurance]
securityInvariants:
  - fail-closed-on-unavailable
  - cross-tenant-default-deny
  - object-acl-required
  - enforce-row-field-scope
  - enforce-step-up-and-audit
triggers:
  - pdp-timeout-slo-breach
  - indeterminate-spike
  - policy-digest-mismatch
  - wrong-permit-canary
  - post-revoke-stale-permit
triage:
  - identify-affected-services-actions-tenants-regions
  - compare-PEP-and-PDP-versions
  - inspect-PIP-failure-and-revision
  - check-cache-and-revocation
  - preserve-trace-and-audit-references
mitigation:
  - approved-healthy-PDP-failover
  - bounded-backpressure-or-capacity
  - approved-policy-artifact-rollback
  - isolate-unsafe-entrypoint
verification:
  - known-allow-with-correct-scope
  - known-deny-same-role-different-acl
  - cross-tenant-negative-test
  - PIP-UNKNOWN-and-PDP-timeout-fail-closed
  - revocation-after-warm-cache
  - audit-outbox-durable
recovery:
  - observed-policy-version-convergence
  - in-flight-job-reconciliation
  - emergency-grant-cleanup
  - audit-backlog-reconciliation
  - security-and-incident-owner-signoff
drillEvidenceRef: tabletop-pdp-example
~~~

**Mẫu này chỉ cung cấp cấu trúc**, không phải engine config; các trường như primaryPdp, dashboard, on-call và runbook commands cần được thay bằng references thực được kiểm tra quyền và bảo vệ. Nếu một service không có secondary PDP, phải nói rõ và mô tả phương án restore/capacity khác thay vì invent một backup.

### Một trang thao tác nhanh cho on-call

~~~text
0. Identify incident ID, severity, affected actions/tenants/regions.
1. Security check: any wrong Permit, data leak, or PEP bypass?
   YES -> contain and escalate security immediately.
2. Confirm normal PEP fails closed on PDP unavailable.
3. Compare primary/secondary PDP readiness and policy digests.
4. Identify PIP/ACL/role source health and freshness.
5. Check recent policy/config/cert/deployment changes.
6. Select only a preapproved mitigation with an owner.
7. Recheck allow + deny + cross-tenant + row scope + audit.
8. Restore traffic gradually; monitor SLI/SLO and outcomes.
9. Reconcile cache, revocation, workers, audit and versions.
10. Revoke temporary emergency access; sign off and postmortem.

STOP:
  - Any wrong Permit or tenant/data-scope leak
  - Unknown mandatory approval or audit state
  - Backup PDP not verified
  - High-risk action without current authorization
~~~

**Điểm dừng quan trọng hơn một lệnh rollback:** Nếu bất biến bảo mật không đạt, runbook cần hướng dẫn **dừng, cô lập và escalation**, không gợi ý bỏ bước kiểm tra để tiếp tục.

## 33. Checklist production: Xác nhận “Đã có runbook lỗi PDP”

Checklist này là **acceptance criteria**; nên đánh dấu cùng evidence URL, người kiểm tra và ngày xác minh. Không chỉ tick toàn bộ ô rồi xem như hoàn thành nếu chưa từng thử hành vi thực tế.

### A. Tài liệu và ownership

- [ ] Runbook có ID, version, owner, backup owner, ngày review, vị trí truy cập được khi outage.
- [ ] On-call/Security/Policy owner/PIP owner có danh bạ và escalation route hiện hành.
- [ ] Có sơ đồ PEP–PDP–PIP, endpoint primary/secondary, vùng và dependencies thực tế.
- [ ] Có danh mục protected actions, business criticality, tenant/resource scope và dữ liệu nhạy cảm.
- [ ] Có severity matrix cho availability, wrong DENY, wrong PERMIT, data-scope leak và audit failure.
- [ ] Tài liệu không chứa plaintext secret, token, private key hoặc tenant data nhạy cảm.

### B. Bất biến authorization

- [ ] Khi PDP timeout/unavailable, **normal PEP fail closed** và không có business side effects trái quyền.
- [ ] DENY, NOT_APPLICABLE, INDETERMINATE, transport error được phân biệt trong internal telemetry.
- [ ] PERMIT chỉ dùng khi response binding đúng subject/action/resource/tenant/context và còn hiệu lực.
- [ ] RBAC/ABAC/ACL và mandatory cross-tenant deny tiếp tục được enforce ở server.
- [ ] Data scope (rows/fields/objects) và obligations (step-up/approval/audit) vẫn được PEP thi hành.
- [ ] API, GraphQL, bulk, search/list, exports, repositories và workers đều có đường kiểm tra phù hợp.
- [ ] Không có switch cho người dùng thường tự bật emergencyMode hoặc bypass PDP.

### C. Detect và triage

- [ ] Có alert trên PDP timeouts/errors, INDETERMINATE, p95/p99, policy version mismatch.
- [ ] Có alert/canary riêng cho wrong PERMIT, tenant isolation, scope và PEP bypass.
- [ ] Có metrics PIP dependency health, attribute freshness, cache misses và revocation lag.
- [ ] Traces/logs liên kết được PEP request, PDP decision, policy version, audit và outcome.
- [ ] Runbook giúp phân biệt lỗi authn, network, PDP instance, PIP, policy rollout, cache và PEP.
- [ ] Các bước chẩn đoán không cần chạy mutation rủi ro hoặc lấy raw customer secrets.

### D. Mitigation và failover

- [ ] Có phương án failover/reroute/scale/backpressure **đã diễn tập** hoặc mô tả rõ khi không có backup.
- [ ] Backup PDP được xác minh policy digest, trust, PIP freshness, tenant namespace và capacity.
- [ ] Circuit breaker/retries có bounded deadline; open circuit không biến thành Permit.
- [ ] Caching/stale-while-degraded chỉ sử dụng khi đã được policy/risk owner chấp thuận và đạt revoke SLA.
- [ ] Policy rollback dùng immutable approved artifact, version CAS, CI evidence và observed rollout checks.
- [ ] Khi có wrong PERMIT, runbook nêu cách cô lập entry point và bảo toàn bằng chứng.
- [ ] Emergency access, nếu cần, là đường độc lập với scope/TTL/approval/audit, không cho phép toàn hệ thống.

### E. Verify và recover

- [ ] Có **known allowed** và **known denied** canaries qua PEP, gồm same-role/different-ACL.
- [ ] Có negative test cross-tenant, resource ownership, list/search counts và data scope.
- [ ] Có test PDP timeout/INDETERMINATE và PIP UNKNOWN với không business effect.
- [ ] Cache invalidation/revocation sau rollout và sau grant revoke đạt hợp đồng consistency.
- [ ] Observed PDP/PEP policy revisions đã hội tụ, không chỉ registry desired state.
- [ ] Export workers, queues, role-grants và in-flight operations được reconcile theo operationId.
- [ ] Audit/outbox/spool có bằng chứng durability, completeness và reconciliation khi hồi phục.
- [ ] Temporary routes/credentials/emergency grants được thu hồi sau incident.
- [ ] SLO latency/errors ổn định và security canaries tiếp tục PASS trước khi đóng.

### F. Game day, review và bằng chứng

- [ ] Runbook đã được diễn tập trong môi trường kiểm soát khi PDP primary không sẵn có.
- [ ] Đã thử một kịch bản policy sai hoặc false PERMIT, không chỉ lỗi 5xx.
- [ ] Đã thử PIP timeout, cache stale/revoke, backup version mismatch và audit outage theo rủi ro.
- [ ] On-call có thể truy cập tài liệu và quyền chẩn đoán khi IdP/dashboard chính bị lỗi.
- [ ] Drill ghi timeline, outcome, owner, failed steps và kế hoạch khắc phục có hạn.
- [ ] Runbook được review khi đổi PDP/PIP, policy engine, routing, IAM, cache, tenant model hoặc incident lớn.
- [ ] Có postmortem template, root-cause tracking, regression test owner và closure sign-off.
- [ ] Không đánh dấu READY nếu còn lỗ hổng wrong Permit, tenant isolation hoặc bắt buộc audit chưa giải quyết.

### Bảng bằng chứng chấp nhận trước go-live

| Gate | Evidence tối thiểu | Kết luận |
| --- | --- | --- |
| Ownership/access | Runbook version + primary/backup on-call + OOB access drill | PASS khi có thể dùng trong outage |
| PEP correctness | Fault-injection timeout/INDETERMINATE và kiểm tra no side effects | PASS khi fail closed |
| Authorization security | Known DENY, cross-tenant, ACL, data-scope và obligations | PASS khi không leak |
| Recovery path | Verified failover/rollback và runtime convergence | PASS khi policy/attribute consistent |
| Audit | Durable decision/outcome + reconciliation evidence | PASS khi không có silent gap |
| Operations | Drill record, SLO alerts, recovery/cleanup và owner sign-off | PASS khi quy trình thực thi được |

**Kết luận:** **“Đã có runbook lỗi PDP” chỉ đạt khi có tài liệu đúng hệ thống, người chịu trách nhiệm, cảnh báo kích hoạt, các bước xử lý an toàn, bằng chứng fail-closed, cơ chế phục hồi đã diễn tập và kiểm thử phân quyền sau sự cố.** Mục tiêu không chỉ là đưa PDP trở lại trạng thái trả lời nhanh, mà là **khôi phục quyền truy cập hợp lệ trong khi vẫn bảo vệ subject, action, resource, context, RBAC/ABAC, ACL, tenant isolation, data scope, obligations và audit**. Nếu không biết chắc một hành động được phép, PEP phải dừng hành động đó; việc khôi phục chỉ đi qua **các cơ chế có thẩm quyền, có phạm vi và có bằng chứng**.
