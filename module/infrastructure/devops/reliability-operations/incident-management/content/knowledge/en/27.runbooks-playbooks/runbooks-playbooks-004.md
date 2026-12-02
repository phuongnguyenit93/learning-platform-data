# Mô tả hành động, quyền cần có và giới hạn tác động

Trong một incident, runbook có thể hướng dẫn “restart payment worker”, “disable feature flag”, “scale thêm replicas”, “drain node” hoặc “fail over database”. Nhưng một động từ ngắn không đủ để một responder thực hiện an toàn. Restart workload nào, ở namespace/region nào, cần quyền gì, ai phê duyệt, có bao nhiêu request bị gián đoạn, thao tác mất bao lâu, điều kiện nào phải dừng và làm sao xác nhận trạng thái sau đó?

Một hành động vận hành thiếu giới hạn tác động có thể biến sự cố cục bộ thành outage toàn hệ thống. Một lệnh kubectl delete pods không có selector rõ có thể xóa nhầm workload; một lệnh replay không có idempotency có thể tạo side effect trùng; một failover không kiểm tra replication lag có thể làm mất dữ liệu; một emergency permission không hết hạn có thể trở thành quyền quản trị thường trực.

Runbook tốt phải mô tả hành động theo cách người có thẩm quyền có thể hiểu, kiểm tra, thực hiện và xác minh. Mỗi hành động cần trả lời sáu câu hỏi:

1. **Khi nào** được phép thực hiện?
2. **Ai** được phép thực hiện và cần approval nào?
3. **Tác động ở đâu và tới mức nào?**
4. **Thực hiện thế nào**, với preconditions và guardrails nào?
5. **Khi nào phải dừng hoặc rollback?**
6. **Bằng chứng nào xác nhận kết quả?**

Nguyên tắc xuyên suốt là **quyền hạn phải vừa đủ với hành động, scope phải nhỏ nhất có thể, và tác động phải có giới hạn đo được**. Trong tình huống khẩn cấp, quy trình có thể được rút gọn theo policy, nhưng không được làm mất identity, accountability, audit và safety boundaries.

Bài học thuộc chương **Runbook và playbook** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Viết action card với trigger, preconditions, expected effect và verification.
- Mô tả permission, identity, role, scope và approval.
- Thiết kế giới hạn blast radius theo service, region, tenant, percentage và thời gian.
- Phân biệt read-only, reversible, disruptive và destructive actions.
- Áp dụng dry-run, idempotency, concurrency/rate limits và safety gates.
- Định nghĩa stop conditions, rollback và escalation.
- Ghi audit trail và xác nhận kết quả sau thao tác.

## 1. Một action trong runbook phải là hợp đồng vận hành

“Restart service” là một ý tưởng. Action vận hành cần xác định rõ điều kiện, quyền, phạm vi và kết quả.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Trigger** | Điều gì cho phép xem xét action? | Worker lag vượt ngưỡng trong 10 phút. |
| **Preconditions** | Điều gì phải đúng trước khi chạy? | Queue đã bounded; in-flight jobs có retry-safe semantics. |
| **Actor** | Ai thực hiện? | Payment on-call có role payment-operator. |
| **Permission** | Quyền nào cần thiết? | Restart workload trong namespace payment-prod, không có quyền cluster-admin. |
| **Approval** | Ai phê duyệt? | Service owner/IC theo severity và policy. |
| **Scope** | Đối tượng nào bị tác động? | Một worker deployment ở region A. |
| **Impact bound** | Tác động tối đa cho phép? | Tối đa một replica mỗi lần; giữ tối thiểu N healthy replicas. |
| **Execution** | Các bước thực hiện? | Inspect → dry-run → restart one replica → observe. |
| **Stop/rollback** | Khi nào dừng? | Error rate tăng hoặc healthy replicas dưới floor. |
| **Verification** | Làm sao biết thành công? | Queue age giảm, jobs complete, no duplicate effects. |
| **Audit** | Ghi lại điều gì? | Actor, approval, target, timestamp, result, evidence. |

### 1.1. Viết bằng động từ và đối tượng cụ thể

Không viết:

> Restart payment.

Viết:

> Restart tối đa một replica của deployment payment-worker tại namespace production của region A, sau khi xác nhận còn ít nhất hai replicas healthy và không có migration/maintenance đang chạy. Giữ concurrency hiện tại; quan sát queue age, job completion và payment error rate trong 5 phút trước khi xem xét replica tiếp theo.

Tên service, namespace và số lượng trong ví dụ phải được thay bằng giá trị đã xác minh từ môi trường thực tế.

### 1.2. Một action, một outcome chính

Không gộp “restart worker, scale database, disable retries và replay queue” thành một action duy nhất. Chia thành các bước có decision point và verification riêng. Một bước có thể làm thay đổi điều kiện an toàn của bước kế tiếp.

### 1.3. Phân biệt action với rationale

- **Rationale:** vì sao cần thao tác.
- **Action:** điều gì sẽ được thay đổi.
- **Guardrail:** giới hạn không được vượt.
- **Verification:** điều gì chứng minh outcome.

Người trực cần thấy cả bốn, không phải tự suy ra guardrail từ đoạn giải thích.

## 2. Mô tả trigger và preconditions

Action không nên được thực hiện chỉ vì một alert phát. Trigger cho biết khi nào hành động có thể được cân nhắc; preconditions cho biết liệu môi trường hiện tại có an toàn để thực hiện không.

### 2.1. Trigger phải gắn với failure mode

Ví dụ:

- Queue oldest age vượt business deadline.
- Circuit breaker mở liên tục và dependency health đã được xác nhận.
- Một region mất khả năng phục vụ nhưng region dự phòng có đủ capacity.
- Error rate tăng sau deployment và canary evidence chỉ ra regression.
- Credential sắp hết hạn và rotation window đã được xác nhận.

Không dùng “service unhealthy” nếu không nêu signal, scope và thời gian.

### 2.2. Preconditions là các điều kiện bắt buộc

Ví dụ trước khi restart worker:

- Đã xác định đúng cluster, namespace và deployment.
- Actor đang dùng identity cá nhân/được cấp riêng.
- Có đủ healthy capacity để chịu mất một replica.
- In-flight jobs có cơ chế retry/recovery an toàn.
- Không có data migration hoặc maintenance conflict.
- Queue depth/oldest age đã được ghi nhận.
- Có quyền rollback/stop và người liên hệ nếu verification fail.

### 2.3. Phân biệt required và recommended checks

| Loại | Ý nghĩa | Nếu không đạt |
|---|---|---|
| **Required precondition** | Điều kiện an toàn bắt buộc. | Không thực hiện; escalate. |
| **Recommended check** | Tăng confidence hoặc giảm rủi ro. | Ghi rõ vì sao bỏ qua và ai chấp nhận. |
| **Informational** | Context giúp người vận hành hiểu. | Không chặn action. |

Không đặt một safety invariant vào mục “recommended”.

### 2.4. Preconditions có thể hết hiệu lực

Một dashboard snapshot từ 20 phút trước có thể không còn phản ánh capacity hiện tại. Với điều kiện biến động nhanh, xác minh ngay trước thao tác:

- Healthy replica count.
- Current leader/primary.
- Replication lag.
- Queue depth.
- Active deployment/maintenance.
- Feature flag current value.
- Current incident owner/approval.

### 2.5. Nếu precondition không thể kiểm tra

Ghi unknown và dừng action nếu điều kiện đó bảo vệ data integrity, safety hoặc blast radius. Không coi missing telemetry là pass.

## 3. Mô tả expected effect và side effects

Người thực hiện cần biết action sẽ thay đổi trạng thái nào và điều gì có thể xảy ra ngoài ý muốn.

### 3.1. Expected effect

Viết thành outcome quan sát được:

- Restart một replica, không làm mất toàn bộ worker capacity.
- Disable một feature ở cohort đã chỉ định.
- Giảm concurrency xuống mức được duyệt.
- Drain một queue partition với rate giới hạn.
- Chuyển traffic một phần sang region dự phòng.
- Rotate một credential và xác nhận consumer mới authenticate thành công.

### 3.2. Side effects cần công bố

- Connection reset hoặc in-flight request fail.
- Queue backlog tăng tạm thời.
- Cache cold-start và latency spike.
- Retry/replay có thể tạo duplicate nếu semantics không idempotent.
- Failover có thể tăng replication lag hoặc split-brain risk.
- Disable feature có thể ảnh hưởng revenue/user journey.
- Credential rotation có thể làm consumer cũ mất quyền.

### 3.3. Phân biệt expected side effect và stop condition

Một transient latency increase có thể nằm trong giới hạn chấp nhận; error budget burn hoặc data mismatch có thể là điều kiện dừng ngay. Runbook phải nêu threshold/decision, không chỉ liệt kê “có thể có side effects”.

### 3.4. Expected effect không phải lời hứa

Action “scale thêm replicas” không đảm bảo queue sẽ drain nếu bottleneck nằm ở provider quota hoặc database. Ghi rõ outcome trực tiếp của action và các dependency cần theo dõi.

## 4. Phân loại mức độ rủi ro của hành động

Một taxonomy đơn giản giúp chọn permission và approval phù hợp. Tổ chức cần điều chỉnh theo risk policy của mình.

| Class | Mô tả | Ví dụ | Governance gợi ý |
|---|---|---|---|
| **A — Read-only** | Không thay đổi trạng thái hệ thống. | Xem metrics, describe resource, query read replica. | Role đọc có scope; ghi audit khi cần. |
| **B — Reversible low-impact** | Thay đổi nhỏ, có rollback nhanh. | Restart một replica, chỉnh canary percentage nhỏ. | On-call role, preconditions, giới hạn scope. |
| **C — Disruptive** | Có thể ảnh hưởng user traffic/data processing. | Failover, disable feature core, drain queue, scale down. | Approval theo policy, IC/service owner, staged execution. |
| **D — Destructive/high-consequence** | Có thể mất dữ liệu, thay đổi không đảo ngược hoặc mở rộng blast radius lớn. | Delete persistent data, force promote replica có lag, mass replay. | Quy trình chuyên biệt, dual control, explicit authorization, backup/restore proof. |

### 4.1. Không gán class chỉ theo tên lệnh

restart có thể là Class B với một stateless replica, nhưng Class C nếu restart toàn bộ payment fleet trong peak. scale có thể tăng capacity an toàn, nhưng scale-down database primary có thể gây outage.

### 4.2. Risk class theo hậu quả và khả năng đảo ngược

Đánh giá:

- Data loss/corruption potential.
- User/customer impact.
- Blast radius.
- Reversibility.
- Detection/verification quality.
- Time pressure.
- Dependency/common-cause.
- Regulatory/security obligations.

### 4.3. Khi chưa rõ class

Chọn class bảo thủ hơn cho tới khi service owner/risk owner xác nhận. Không tự hạ class để giảm approval burden.

## 5. Permission: xác định ai được làm gì

Runbook phải nêu quyền cụ thể thay vì “cần quyền admin”.

### 5.1. Mô hình least privilege

Permission nên giới hạn theo:

- **Identity:** người hoặc workload identity cụ thể.
- **Action:** get/list/patch/restart/scale/failover/replay.
- **Resource:** deployment, queue, database, feature flag.
- **Namespace/project/account:** môi trường và ownership boundary.
- **Region/cluster:** failure domain.
- **Time:** thời hạn quyền.
- **Condition:** incident ID, approved ticket, MFA, device/session posture.

### 5.2. Role-based access control (RBAC)

Role gom các quyền theo nhiệm vụ:

| Role minh họa | Được phép | Không mặc định được phép |
|---|---|---|
| incident-observer | Xem dashboard/log đã phân quyền. | Thay đổi production. |
| service-operator | Restart/scale resource trong service scope. | Cluster-wide admin hoặc xóa persistent data. |
| queue-operator | Pause/resume queue, inspect backlog. | Mass purge/replay không giới hạn. |
| database-operator | Read health/replication, thao tác failover theo policy. | Force promote khi chưa kiểm tra data loss risk. |
| incident-commander | Điều phối và phê duyệt theo delegated authority. | Tự động có mọi technical permissions. |

Role names chỉ là ví dụ. Map sang identity provider, cloud IAM, Kubernetes RBAC và policy nội bộ thực tế.

### 5.3. Attribute-based access control (ABAC)

ABAC có thể thêm điều kiện:

- Incident ID hợp lệ.
- Severity đủ điều kiện.
- Actor thuộc on-call rotation.
- Target resource có label/service ownership đúng.
- Permission chỉ có hiệu lực trong một khoảng thời gian.
- Action nằm trong allowlist.

### 5.4. Workload identity khác human identity

Automation nên dùng workload/service identity riêng, scope hẹp và credential rotation. Không nhúng personal token vào script hoặc dùng chung credential giữa các responder.

### 5.5. Không chia sẻ tài khoản

Mỗi thao tác cần truy ra actor thực. Shared admin account làm mất accountability và khó điều tra. Dùng individual identity, delegated role hoặc audited break-glass.

## 6. Approval và separation of duties

Quyền thực hiện và quyền phê duyệt là hai câu hỏi khác nhau. Người có quyền chạy lệnh không nhất thiết có quyền chấp nhận risk của hành động đó.

### 6.1. Approval matrix

| Action class | Người thực hiện | Approval gợi ý | Evidence trước khi chạy |
|---|---|---|---|
| A — Read-only | Responder có access phù hợp | Thường không cần approval riêng | Scope và data access. |
| B — Reversible low-impact | On-call/service operator | Theo runbook hoặc delegated authority | Preconditions, target, rollback. |
| C — Disruptive | Operator có role chuyên biệt | IC + service owner/incident policy | Impact assessment, capacity, stop criteria. |
| D — Destructive/high-consequence | Operator được chỉ định | Dual approval/explicit risk authority theo policy | Backup/restore proof, exact target, peer verification. |

Đây là khung tham khảo. Incident severity, regulatory obligations và risk policy có thể yêu cầu approval khác.

### 6.2. Separation of duties

Với thao tác high-consequence, tách các trách nhiệm:

- Người đề xuất action.
- Người xác minh target/preconditions.
- Người phê duyệt.
- Người thực hiện.
- Người xác nhận kết quả.

Một người có thể kiêm nhiều vai trò với action rủi ro thấp. Với destructive action, nên có second-person verification độc lập.

### 6.3. Approval phải gắn với scope

Approval “đồng ý failover” chưa đủ. Ghi:

- Primary/target cụ thể.
- Region/cluster/database.
- Điều kiện replication lag.
- Data loss tolerance.
- Expected user impact.
- Stop/abort conditions.
- Người chịu trách nhiệm quyết định.

Nếu target hoặc scope thay đổi, approval cũ có thể không còn hợp lệ.

### 6.4. Approval khẩn cấp

Trong major incident, có thể dùng delegated authority hoặc emergency approval theo policy. Ghi lại:

- Vì sao không thể theo quy trình thường.
- Ai ra quyết định và căn cứ authority.
- Action/scope/thời hạn.
- Người được thông báo.
- Review sau thao tác.

Không biến “đang có incident” thành quyền tự do thực hiện mọi thao tác.

## 7. Just-in-time access và break-glass

Quyền quản trị dài hạn làm tăng blast radius khi credential bị lộ hoặc thao tác nhầm. JIT cấp quyền trong khoảng thời gian và scope cần thiết; break-glass dành cho tình huống khẩn cấp khi access thường lệ không đáp ứng.

### 7.1. JIT access

Một request JIT nên ghi:

- Incident/ticket reference.
- Actor và role hiện tại.
- Permission/resource cụ thể.
- Lý do và action dự kiến.
- Approver.
- Start/end time.
- MFA/strong authentication.
- Audit destination.
- Revocation/expiry behavior.

### 7.2. Thời hạn quyền

Quyền nên tự hết hạn theo thời gian ngắn nhất đáp ứng nhiệm vụ. Nếu cần gia hạn:

- Nêu lý do.
- Xác minh incident vẫn active.
- Xác minh target/scope còn đúng.
- Approver xác nhận lại.
- Ghi thời điểm mới.

Không để JIT role thành permanent membership do quên thu hồi.

### 7.3. Break-glass controls

- Chỉ dùng khi điều kiện policy được đáp ứng.
- Identity cá nhân, MFA và strong audit.
- Scope/permissions tối thiểu cho task.
- Alert khi quyền được kích hoạt.
- Ghi command/action history.
- Expiry/revocation tự động nếu khả thi.
- Post-use review bắt buộc.

### 7.4. Break-glass không bỏ qua safety invariant

Nếu thao tác có thể gây data loss, destructive scope hoặc ảnh hưởng diện rộng, vẫn cần các guardrails và authority tương ứng. Emergency access không biến thao tác nguy hiểm thành thao tác an toàn.

### 7.5. Credential không khả dụng

Nếu không thể xác thực actor hoặc không có audit trail, dừng thao tác privileged trừ khi có cơ chế emergency được policy phê duyệt và ghi nhận. Không chia sẻ password/token qua chat để tiết kiệm thời gian.

## 8. Giới hạn blast radius theo nhiều chiều

Blast radius là phạm vi tác động khi action gây lỗi hoặc có side effect. Một giới hạn tốt phải cụ thể và có thể kiểm tra.

### 8.1. Các chiều giới hạn

| Chiều | Ví dụ giới hạn |
|---|---|
| **Service** | Chỉ payment-worker, không chạm checkout-api. |
| **Environment** | Chỉ production region A, không áp dụng staging/region khác. |
| **Region/zone** | Một zone hoặc một region mỗi lần. |
| **Tenant/customer cohort** | Chỉ allowlist tenant/test cohort. |
| **Traffic percentage** | Canary tối đa 5% trước checkpoint. |
| **Resource count** | Một replica/node/partition mỗi lần. |
| **Data range** | Chỉ records trong time range và status đã xác định. |
| **Time** | Action window 10 phút; hết hạn phải dừng/review. |
| **Concurrency/rate** | Tối đa N workers hoặc R operations/s. |
| **Cost/quota** | Không vượt budget/quota đã duyệt. |

### 8.2. Scope phải có allowlist

Ưu tiên target allowlist được xác minh. Nếu dùng selector/label, kiểm tra:

- Selector có khớp đúng resource?
- Có resource mới vô tình mang cùng label?
- Namespace/account/region có đúng?
- Count thực tế có nằm trong bound?
- Có target ngoài scope bị bao gồm?

### 8.3. Exact target trước wildcard

Các selector rộng như all namespaces, all tenants hoặc all partitions cần approval/guard đặc biệt. Runbook nên bắt đầu từ exact target, sau đó mở rộng từng bước dựa trên evidence.

### 8.4. Bound phải có số hoặc điều kiện rõ

Không viết:

> Chỉ tác động một phần nhỏ.

Viết:

> Bắt đầu với tối đa một replica tại region A; không tiếp tục nếu healthy replica count thấp hơn floor đã duyệt hoặc checkout SLI giảm quá stop threshold.

### 8.5. Scope expansion là một decision mới

Sau mỗi stage:

- Thu thập verification evidence.
- So sánh impact với guardrails.
- IC/owner quyết định tiếp tục, giữ nguyên hoặc rollback.
- Ghi lại target và approval cho stage kế tiếp.

Không tự động mở rộng chỉ vì bước trước không báo lỗi.

## 9. Time bounds và expiry cho hành động

Một action không có giới hạn thời gian có thể để hệ thống ở trạng thái degraded vô thời hạn.

### 9.1. Các loại thời gian

- **Execution timeout:** tối đa bao lâu một lệnh được chạy.
- **Observation window:** cần quan sát bao lâu trước khi quyết định tiếp.
- **Action expiry:** khi nào quyền hoặc thay đổi tạm thời hết hiệu lực.
- **Review checkpoint:** lúc nào owner phải xem xét lại.
- **Recovery deadline:** business/system deadline cần giữ.

### 9.2. Ví dụ

> Giảm worker concurrency xuống mức 20 trong tối đa 30 phút. Quan sát goodput, oldest queue age và provider quota mỗi 5 phút. Nếu queue age tiếp tục tăng trong hai checkpoint liên tiếp hoặc checkout SLI vượt stop threshold, dừng mở rộng và escalate. Sau 30 phút, service owner phải gia hạn có approval hoặc khôi phục giá trị trước đó.

Con số minh họa phải được hiệu chỉnh theo capacity và SLO thực tế.

### 9.3. Không để temporary state không owner

Mọi temporary change cần:

- Owner vận hành.
- Giá trị trước thay đổi.
- Giá trị mới.
- Expiry/review time.
- Điều kiện restore.
- Alert nếu expiry bị bỏ lỡ.

## 10. Rate limit, concurrency limit và execution budget

Hành động tự động hoặc lặp có thể khuếch đại sự cố nếu không có budget.

### 10.1. Rate limit

Giới hạn số thao tác trong một đơn vị thời gian:

- API calls/s.
- Queue messages/minute.
- Replay records/minute.
- Tenant actions/hour.

### 10.2. Concurrency limit

Giới hạn số thao tác đồng thời:

- Một node drain tại một thời điểm.
- Một database failover operation.
- Tối đa N reconciliation workers.
- Một region canary trước khi mở rộng.

### 10.3. Execution budget

Ghi:

- Max attempts.
- Max duration.
- Max records/objects.
- Max concurrency.
- Max rate.
- Max cost/quota.

### 10.4. Backpressure và queueing

Nếu action tạo thêm work, phải biết nơi work được giữ, giới hạn queue và behavior khi đầy. Không chuyển overload từ service này sang service khác mà không giới hạn.

### 10.5. Rate limit không thay thế idempotency

Một action replay chạy chậm vẫn có thể tạo duplicate effects nếu chạy lại sau timeout. Cần idempotency key, checkpoint và deduplication semantics.

## 11. Dry-run và preview

Dry-run cho phép kiểm tra target và dự kiến thay đổi trước khi thực thi. Nó hữu ích nhưng không chứng minh thao tác thật sẽ an toàn.

### 11.1. Dry-run phải cho thấy

- Target/resource được chọn.
- Số lượng đối tượng.
- Scope/region/tenant.
- Thay đổi dự kiến.
- Preconditions pass/fail.
- Permission/approval được nhận diện.
- Warnings/side effects.
- Các target bị loại.

### 11.2. So sánh preview với actual

Sau khi chạy, ghi:

- Preview timestamp.
- Actual execution timestamp.
- Target count dự kiến/thực tế.
- Config/version thay đổi.
- Các object không thực hiện được.
- Side effects.

Nếu actual scope khác preview, dừng và điều tra.

### 11.3. Dry-run không đảm bảo không có side effect

Một số hệ thống chỉ mô phỏng validation, không mô phỏng concurrency, race, quota hoặc dependency behavior. Runbook phải nói rõ giới hạn của dry-run.

### 11.4. Không dùng dry-run làm approval

Preview pass không thay thế người có thẩm quyền phê duyệt action class C/D.

## 12. Idempotency và safe retry cho runbook actions

Responder có thể không biết lệnh đã hoàn thành hay chưa nếu terminal timeout hoặc session disconnect. Chạy lại action không idempotent có thể nhân đôi side effect.

### 12.1. Idempotent action

Action idempotent có thể được thực hiện nhiều lần với cùng input mà không làm outcome thay đổi ngoài dự kiến. Ví dụ set feature flag về giá trị cụ thể có thể idempotent nếu target/version được xác định; “increment concurrency by 10” không idempotent nếu chạy lặp.

### 12.2. Ghi execution ID/checkpoint

Với thao tác replay/migration/reconciliation:

- Unique execution ID.
- Stable item/operation key.
- Checkpoint/offset.
- Deduplication.
- Retry policy.
- Partial completion state.
- Resume/abort procedure.

### 12.3. Khi không biết lệnh đã chạy hay chưa

Không chạy lại ngay. Trước hết:

1. Kiểm tra state thực tế.
2. Tìm audit/execution ID.
3. Đối chiếu side effects.
4. Xác định action có idempotent không.
5. Chỉ retry theo procedure đã duyệt.

### 12.4. Không coi command exit code là outcome

Lệnh có thể trả timeout trong khi thay đổi đã được áp dụng. Ngược lại, exit code 0 có thể chỉ xác nhận request accepted, không chứng minh service đã healthy.

## 13. Preconditions cho thao tác dữ liệu và database

Thao tác dữ liệu có thể không đảo ngược. Permission và impact boundaries phải nghiêm ngặt hơn thao tác stateless.

### 13.1. Trước failover/promote

- Xác định primary và candidate.
- Kiểm tra replication lag và last durable commit.
- Xác nhận quorum/leader state.
- Đánh giá split-brain risk.
- Xác định RPO/data-loss tolerance.
- Kiểm tra client routing và fencing.
- Có owner/approval theo policy.
- Có recovery/failback plan.

### 13.2. Trước replay/reprocess

- Xác định source range/partition.
- Xác nhận idempotency/deduplication.
- Ước lượng rate, concurrency và downstream capacity.
- Kiểm tra poison messages/invalid records.
- Định nghĩa DLQ/quarantine.
- Có stop condition và checkpoint.
- Ghi expected side effects.

### 13.3. Trước data correction

- Có exact query/target range.
- Preview row count.
- Backup/snapshot hoặc recovery path đã xác nhận.
- Peer review query.
- Transaction boundary rõ.
- Audit before/after.
- Approval của data owner.

### 13.4. Không đưa lệnh destructive tổng quát vào runbook

Không cung cấp một lệnh DELETE/UPDATE không có filter, không có preview hoặc không có transaction/recovery guard. Nếu phải có thao tác destructive, dùng procedure chuyên biệt, target allowlist, second-person verification và exact change record.

## 14. Stop conditions và abort criteria

Stop condition phải được viết trước khi action bắt đầu. Trong incident, responder không nên tự nghĩ ngưỡng dừng khi hệ thống đã có side effect.

### 14.1. Các nhóm stop conditions

- **Safety:** data integrity/security invariant bị đe dọa.
- **Scope:** target thực tế vượt allowlist hoặc blast-radius bound.
- **Capacity:** healthy replicas/headroom xuống dưới floor.
- **User impact:** SLI/error budget vượt threshold.
- **Dependency:** provider/quota/replication state không còn đáp ứng precondition.
- **Observability:** telemetry mất khiến không xác định được tác động.
- **Time:** action/execution window hết hạn.
- **Authority:** approval hết hạn hoặc incident owner thay đổi.

### 14.2. Stop phải là một hành động rõ

Không chỉ viết “stop if things get worse”. Nêu:

1. Signal nào kích hoạt stop.
2. Ai có quyền ra lệnh stop.
3. Lệnh/biện pháp nào dừng thêm thay đổi.
4. Hệ thống được giữ ở trạng thái nào.
5. Ai cần được thông báo.
6. Điều kiện nào cho phép tiếp tục.

### 14.3. Stop không luôn đồng nghĩa rollback

Nếu rollback có thể làm mất dữ liệu hoặc tạo side effect lớn hơn, stop expansion trước, giữ state an toàn và escalate. Runbook phải phân biệt:

- Stop new executions.
- Pause/disable automation.
- Roll back config/code.
- Restore prior traffic routing.
- Resume only after approval.

### 14.4. Không bỏ qua stop condition dưới áp lực

Nếu stop condition bị chạm, chỉ tiếp tục khi decision owner có thẩm quyền đánh giá evidence, risk và alternative. Ghi rõ decision và rationale.

## 15. Rollback và recovery path

Rollback cần được mô tả trước khi thực hiện action, kể cả khi action có vẻ reversible.

### 15.1. Rollback plan

- Trạng thái/config trước thay đổi.
- Cách restore chính xác.
- Người có quyền restore.
- Điều kiện rollback.
- Side effects có thể còn lại.
- Data migration/compatibility constraints.
- Verification sau rollback.
- Escalation nếu rollback thất bại.

### 15.2. Reversible không có nghĩa là không có hậu quả

Tắt feature flag có thể đảo lại nhanh, nhưng các user đã bắt đầu journey có thể ở trạng thái dang dở. Restart service có thể khôi phục process nhưng không tự phục hồi in-flight work. Ghi cả residual effects.

### 15.3. Roll-forward khi rollback không an toàn

Nếu schema migration không tương thích hoặc data đã thay đổi, rollback code có thể làm hỏng state. Runbook cần chỉ ra:

- Khi nào không được rollback.
- Forward-fix được duyệt.
- Data repair/reconciliation owner.
- Stop further rollout.
- Restore/backup decision path.

### 15.4. Verification sau rollback

Không chỉ xác nhận config trở lại giá trị cũ. Kiểm tra user journey, dependency, data state, backlog, telemetry và side effects.

## 16. Post-action verification

Mỗi action phải có expected result và verification riêng. Nếu không xác nhận được, trạng thái là unknown/monitoring, không tự đánh dấu thành công.

### 16.1. Verification theo action type

| Action | Verification |
|---|---|
| Restart workload | Replica count, readiness, error rate, in-flight work, queue age. |
| Scale out | Healthy capacity, scheduling, goodput, dependency saturation. |
| Disable feature | Flag value/scope, core journey, downstream load, user impact. |
| Drain node | Workload rescheduled, PDB/availability, node empty, no stuck pods. |
| Replay queue | Processed count, duplicate effects, DLQ, checkpoint, downstream rate. |
| Failover | Leader/fencing, replication state, read/write path, data consistency, user journey. |
| Rotate credential | New consumers authenticate, old credential revoked, no hidden stale clients. |

### 16.2. Kiểm tra trước và sau

Ghi baseline trước action và snapshot sau action:

- Timestamp.
- Scope/target.
- Config/version.
- Metric values.
- Expected vs actual.
- Side effects.
- Remaining work.

### 16.3. Verification phải theo logical outcome

Ví dụ payment:

- Không chỉ kiểm tra HTTP 200.
- Kiểm tra final payment state.
- Đối chiếu provider/internal ledger.
- Kiểm tra duplicate/missing effects.
- Xác định pending/unknown còn lại.

### 16.4. Ai xác nhận?

Action class A/B có thể được operator xác nhận theo policy. Class C/D nên có verifier/service owner hoặc data/security owner phù hợp. Người thực hiện không nên là người duy nhất xác nhận thao tác destructive đã an toàn.

## 17. Audit trail và evidence

Audit trail phải đủ để tái dựng ai đã làm gì, vào lúc nào, trên target nào, theo authority nào và kết quả ra sao.

### 17.1. Audit fields

- Incident ID/change/ticket.
- Action ID và version của runbook.
- Actor identity/workload identity.
- Approver và approval timestamp.
- Role/permission/JIT grant reference.
- Target/scope/selector.
- Preconditions result.
- Dry-run/preview output.
- Command/API request reference.
- Start/end time và execution ID.
- Result/exit status.
- Before/after state.
- Stop/rollback decisions.
- Evidence links.

### 17.2. Không lưu secret trong audit

Ghi credential reference/identity metadata, không ghi password, token, private key hoặc raw sensitive payload. Log phải có access control và retention theo policy.

### 17.3. Audit phải chống sửa đổi tùy tiện

Với action có hậu quả cao, dùng audit source độc lập hoặc append-only theo khả năng nền tảng. Người thực hiện action không nên có quyền xóa history liên quan.

### 17.4. Ghi cả hành động bị hủy

Attempt bị abort cũng là evidence quan trọng:

- Preconditions nào fail?
- Target nào đã preview?
- Ai dừng và vì sao?
- Có partial side effect không?
- Cần follow-up gì?

## 18. Mô tả action cho automation và self-service tools

Automation có thể thực hiện nhanh hơn con người, nhưng tốc độ làm blast radius tăng nếu thiếu guardrails.

### 18.1. Automation contract

Mỗi automation cần:

- Input schema và validation.
- Actor/workload identity.
- Allowed targets.
- Permission scope.
- Approval/confirmation rule.
- Dry-run/preview.
- Idempotency/execution ID.
- Rate/concurrency/time limits.
- Stop/kill switch.
- Audit output.
- Post-action verification.

### 18.2. Safe defaults

- Default là read-only/preview nếu có thể.
- Target phải được chọn rõ.
- Không mặc định all regions/all tenants.
- Có max count/rate/concurrency.
- Reject nếu preconditions thiếu hoặc telemetry stale.
- Reject nếu approval không còn hiệu lực.
- Không retry destructive operation một cách mù quáng.

### 18.3. Interactive confirmation

Trước action class C/D, hiển thị:

- Environment/account/region.
- Exact targets và count.
- Expected change.
- Impact bound.
- Approval reference.
- Stop/rollback summary.

Confirmation phải được gắn với payload/scope đã preview. Nếu payload thay đổi, cần preview/approval lại.

### 18.4. Kill switch

Automation có thể bị dừng độc lập với hệ thống mà nó đang điều khiển. Kiểm tra:

- Ai có quyền kích hoạt?
- Có thể stop queue/worker đang chạy?
- Partial execution được ghi nhận thế nào?
- Có thể resume an toàn không?
- Kill switch có phụ thuộc cùng control plane bị lỗi không?

## 19. Action patterns cho thao tác phổ biến

### 19.1. Restart một replica

**Mục đích:** khôi phục một process bị stuck khi service còn đủ capacity.

**Preconditions:** xác minh workload stateless hoặc in-flight work có recovery; healthy replicas trên floor; đúng namespace/region; không có migration.

**Permission:** service operator với quyền patch/restart đúng deployment scope.

**Impact bound:** một replica mỗi lần; không restart toàn deployment.

**Stop:** readiness giảm dưới floor, error rate tăng, queue age tăng liên tục.

**Verification:** replica ready, traffic phân phối, queue/job completion bình thường.

### 19.2. Scale out worker

**Mục đích:** tăng processing capacity khi downstream còn headroom.

**Preconditions:** provider/database quota đủ; worker không bị bottleneck CPU-independent; queue partitioning cho phép parallelism.

**Permission:** scale trong service namespace và min/max đã duyệt.

**Impact bound:** tăng theo stage; giới hạn max replicas và concurrency.

**Stop:** downstream saturation, throttling, error rate hoặc cost vượt guard.

**Verification:** goodput tăng, oldest age giảm, downstream giữ SLO.

### 19.3. Disable feature flag

**Mục đích:** giảm load hoặc ngăn code path gây impact.

**Preconditions:** xác định exact flag, owner, cohort và fallback behavior.

**Permission:** feature-flag operator; approval theo business criticality.

**Impact bound:** bắt đầu cohort nhỏ hoặc region cụ thể; ghi expiry.

**Stop:** core journey suy giảm hoặc fallback gây data inconsistency.

**Verification:** flag value/scope, user journey, downstream load và residual state.

### 19.4. Pause queue consumer

**Mục đích:** ngăn xử lý tiếp khi downstream không an toàn.

**Preconditions:** queue durable, backlog capacity đủ, producer behavior hiểu rõ.

**Permission:** queue operator trên queue/consumer cụ thể.

**Impact bound:** một consumer group/partition; không pause toàn bộ event platform.

**Stop/review:** backlog/retention deadline sắp chạm; consumer pause có expiry.

**Verification:** consumption rate về 0 ở scope dự kiến, backlog tăng có giới hạn, producer được theo dõi.

### 19.5. Replay messages

**Mục đích:** xử lý lại message bị bỏ lỡ/failed sau khi nguyên nhân đã được khắc phục.

**Preconditions:** source range, checkpoint, idempotency, poison message handling, downstream capacity.

**Permission:** replay operator; approval của service/data owner theo risk.

**Impact bound:** batch nhỏ, rate/concurrency limit, partition allowlist.

**Stop:** duplicate effect, DLQ tăng, latency/queue age vượt guard.

**Verification:** processed count, final state, duplicates, checkpoint và reconciliation.

### 19.6. Failover region/database

**Mục đích:** chuyển serving/primary role khi failure domain hiện tại không thể đáp ứng.

**Preconditions:** candidate health, replication lag, quorum/fencing, capacity, data-loss tolerance, routing readiness.

**Permission:** operator role chuyên biệt và explicit approval.

**Impact bound:** exact service/database/region; không đồng thời promote nhiều candidates.

**Stop:** split-brain signal, replication state unknown, fencing failure hoặc data-loss risk vượt authority.

**Verification:** single writer, read/write path, consistency, user journey, replication recovery.

### 19.7. Rotate credential

**Mục đích:** thay credential sắp hết hạn hoặc bị nghi ngờ lộ.

**Preconditions:** inventory consumers, overlap window, secret distribution, rollback/revoke plan.

**Permission:** secret manager role theo secret path; không cần broad admin.

**Impact bound:** một credential/service cohort mỗi lần.

**Stop:** consumer authentication failures vượt guard hoặc secret distribution không đầy đủ.

**Verification:** new credential hoạt động, old credential revoked theo plan, no stale consumers.

### 19.8. Drain node

**Mục đích:** đưa workload ra khỏi node trước maintenance hoặc khi node có dấu hiệu lỗi.

**Preconditions:** workload distribution, PodDisruptionBudget, spare capacity, stateful volumes và topology constraints đã kiểm tra.

**Permission:** cluster operator có quyền drain node cụ thể, không cần cluster-admin nếu policy cho phép scope hẹp.

**Impact bound:** một node mỗi lần; không drain đồng thời các node cùng failure domain.

**Stop:** eviction bị block, healthy capacity dưới floor, stateful workload không detach/reattach an toàn.

**Verification:** workload rescheduled, readiness đạt, volume attach đúng, no unexpected disruption.

### 19.9. Thay đổi runtime configuration

**Mục đích:** điều chỉnh timeout, concurrency, rate hoặc feature behavior.

**Preconditions:** xác định source of truth, config version, allowed range, precedence và propagation time.

**Permission:** config operator chỉ cho service/keys đã duyệt.

**Impact bound:** một key/cohort/region mỗi lần; giá trị nằm trong min/max policy.

**Stop:** config propagation không đồng nhất, metric xấu đi hoặc service không đọc được config.

**Verification:** effective config tại runtime, behavior và rollback value.

### 19.10. Purge/delete data

**Mục đích:** chỉ dùng khi có procedure chuyên biệt cho data cleanup đã được phê duyệt.

**Preconditions:** exact dataset/range, retention/legal hold, backup/restore, preview row count, peer-reviewed query và data owner approval.

**Permission:** narrowly scoped data operator; destructive permission có thời hạn.

**Impact bound:** batch/range allowlist; giới hạn row count; transaction/rollback nếu nền tảng hỗ trợ.

**Stop:** row count vượt preview, target không đúng, lock/replication lag vượt guard hoặc audit mismatch.

**Verification:** before/after counts, integrity constraints, downstream consistency và audit.

Không đặt một lệnh purge tổng quát vào runbook response thường ngày. Tách thành procedure có change record và dual control.

## 20. Mẫu action card cho runbook

Một action card nên đứng độc lập đủ để responder thực hiện mà không phải suy diễn từ nhiều trang khác nhau.

~~~yaml
action_id: ACT-PAY-RESTART-01
title: 'Restart tối đa một payment worker replica'
purpose:
  failure_mode: 'Worker process bị stuck, không xử lý jobs dù dependency đã khỏe'
  expected_effect: 'Khôi phục một worker process mà không làm mất toàn bộ capacity'
classification:
  risk_class: B
  reversible: true
trigger:
  signals:
    - 'Worker heartbeat stale trên ngưỡng đã duyệt'
    - 'Queue oldest age tăng dù downstream healthy'
preconditions:
  required:
    - 'Đúng cluster, namespace, region và deployment'
    - 'Ít nhất hai replicas khác đang healthy'
    - 'In-flight jobs có retry/idempotency semantics'
    - 'Không có migration hoặc maintenance conflict'
  recommended:
    - 'Ghi baseline queue age và completion rate'
permissions:
  actor_role: 'service-operator'
  resource_scope: 'payment-worker deployment, region A'
  actions:
    - 'read deployment/pod status'
    - 'restart one replica'
  approval:
    required: true
    approver: 'payment service owner hoặc IC theo policy'
    reference: 'incident ID'
impact_bounds:
  max_replicas_per_step: 1
  min_healthy_replicas: 2
  region_allowlist:
    - 'region-a'
  execution_timeout_seconds: 120
  observation_window_seconds: 300
stop_conditions:
  - 'Healthy replicas thấp hơn floor'
  - 'Checkout error rate vượt stop threshold'
  - 'Queue oldest age tiếp tục tăng trong hai checkpoint'
rollback:
  method: 'Stop further restarts; restore previous deployment/config nếu có thay đổi'
  owner: 'payment service owner'
verification:
  - 'Replica readiness và heartbeat trở lại'
  - 'Job completion rate phục hồi'
  - 'Không tăng duplicate payment effects'
audit:
  required:
    - 'actor'
    - 'approver'
    - 'incident_id'
    - 'target'
    - 'timestamp'
    - 'before_after_state'
    - 'evidence_link'
~~~

Đây là mẫu mô tả, không phải cấu hình automation sẵn sàng chạy. Tên role, target, thresholds và approval phải map với hệ thống thật.

### 20.1. Những trường không nên bỏ

- Exact target và environment.
- Required preconditions.
- Permission/action/resource scope.
- Approval rule.
- Impact bound.
- Stop condition.
- Verification.
- Audit.

### 20.2. Tách action card khỏi policy reference

Action card có thể link tới policy chung về JIT, data handling hoặc severity. Nhưng thông tin quyết định trực tiếp việc có được chạy hay không phải xuất hiện ngay trong card, không bắt người trực tìm kiếm trong lúc khẩn cấp.

## 21. Ví dụ lệnh kiểm tra an toàn và preview

Ví dụ dưới đây minh họa cách tách inspect khỏi mutate. Thay placeholder bằng target đã xác minh; không copy nguyên mẫu vào production.

### 21.1. Kubernetes: inspect trước khi thay đổi

~~~bash
# Read-only: xác minh context và namespace
kubectl config current-context
kubectl get namespace payment-prod

# Read-only: xem đúng deployment và replica count
kubectl -n payment-prod get deployment payment-worker
kubectl -n payment-prod get pods -l app=payment-worker -o wide

# Read-only: kiểm tra disruption budget và events
kubectl -n payment-prod get pdb
kubectl -n payment-prod get events --sort-by=.lastTimestamp
~~~

Các lệnh này chỉ là ví dụ. Tên context/namespace/label phải được xác nhận và permission read phải phù hợp.

### 21.2. Kubernetes: preview manifest

~~~bash
# Preview diff trước khi apply
kubectl diff -n payment-prod -f approved-worker-config.yaml

# Kiểm tra manifest client-side/server-side theo policy cluster
kubectl apply --dry-run=server -n payment-prod -f approved-worker-config.yaml
~~~

Dry-run server-side kiểm tra một phần validation của API; nó không mô phỏng toàn bộ scheduling, runtime behavior hoặc downstream impact.

### 21.3. Thực hiện có giới hạn

Khi runbook cho phép restart một pod cụ thể, target phải được lấy từ danh sách đã xác minh và peer-check. Không dùng wildcard hoặc selector rộng nếu chưa biết số object khớp. Thực hiện một target, quan sát, rồi mới quyết định bước kế tiếp.

### 21.4. Không paste secret vào command line

Command line có thể xuất hiện trong shell history, process list hoặc audit. Dùng secret manager/workload identity theo policy; không truyền token/password dưới dạng argument hoặc ghi vào incident chat.

## 22. Ví dụ thao tác database có guardrails

Các ví dụ dưới đây tập trung vào cấu trúc kiểm soát; không thay thế DBA procedure hoặc data change review.

### 22.1. Preview row count

~~~sql
BEGIN TRANSACTION READ ONLY;

SELECT COUNT(*) AS candidate_rows
FROM payment_operations
WHERE state = 'unknown'
  AND created_at >= :approved_start_time
  AND created_at < :approved_end_time
  AND provider = :approved_provider;

ROLLBACK;
~~~

Truy vấn phải được peer review và giới hạn bằng exact range/provider. Bind parameters thay vì ghép chuỗi từ input không tin cậy.

### 22.2. Chỉ đọc trước khi sửa

~~~sql
SELECT
    operation_id,
    state,
    provider_reference,
    updated_at
FROM payment_operations
WHERE operation_id = :approved_operation_id;
~~~

### 22.3. Khi cần correction

Procedure phải xác định:

- Exact rows/keys.
- Before image.
- Expected after image.
- Transaction boundary.
- Concurrency/locking behavior.
- Rollback/recovery.
- Dual review.
- Audit.

Không đặt câu lệnh UPDATE/DELETE production tổng quát vào playbook nếu chưa có exact approved parameters và procedure chuyên biệt.

## 23. Decision flow trước khi thực hiện action

~~~mermaid
flowchart TD
    A["Action proposed"] --> B{"Trigger and preconditions pass?"}
    B -->|No| C["Do not execute; gather evidence or escalate"]
    B -->|Yes| D{"Risk class and authority known?"}
    D -->|No| C
    D -->|Yes| E["Preview exact target and impact bound"]
    E --> F{"Approval required and valid?"}
    F -->|No / expired| C
    F -->|Yes / not required| G["Execute one bounded step"]
    G --> H{"Stop condition reached?"}
    H -->|Yes| I["Stop / safe state / rollback decision"]
    H -->|No| J["Verify expected effect and side effects"]
    J --> K{"Evidence passes?"}
    K -->|No| I
    K -->|Yes| L["Record audit and next checkpoint"]
    L --> M{"Expand scope?"}
    M -->|Yes| D
    M -->|No| N["Complete action and hand off"]
~~~

### 23.1. Decision không được bỏ qua

- Trigger/preconditions fail → không chạy.
- Permission/approval không rõ → không chạy.
- Preview vượt scope → sửa target và preview lại.
- Stop condition chạm → dừng và đánh giá.
- Verification không đạt → không mở rộng scope.
- Scope expansion → decision/approval mới.

### 23.2. Incident Commander không thay thế resource owner

IC điều phối và có thể có delegated authority. Nhưng service/data/security owner vẫn cần tham gia khi policy yêu cầu quyết định chuyên môn hoặc chấp nhận risk thuộc phạm vi của họ.

## 24. Permission preflight và xử lý access failure

Permission cần được xác minh trước khi action bắt đầu, không phải giữa lúc thao tác đang dở.

### 24.1. Preflight access

- Actor đăng nhập bằng identity riêng.
- MFA/session requirements đạt.
- Current role/permission đúng action.
- Resource scope khớp target.
- JIT grant còn hiệu lực.
- Approval reference hợp lệ.
- Audit logging hoạt động.
- Có đường escalation nếu quyền thiếu.

### 24.2. Permission denied

Khi permission bị từ chối:

1. Không thử tài khoản khác hoặc credential dùng chung.
2. Kiểm tra actor, target và action có đúng scope không.
3. Xác minh JIT request/approval.
4. Gọi access owner/incident commander theo escalation path.
5. Nếu cần quyền khẩn cấp, dùng break-glass policy.
6. Ghi denial và quyết định tiếp theo.

### 24.3. Không mở rộng quyền để chữa lỗi scope

Nếu role không cho phép target, trước hết xác minh target có đúng service/region không. Không xin cluster-admin chỉ vì một role scoped không thể thao tác vào resource ngoài scope.

### 24.4. Quyền bị thu hồi giữa action

Không cố tiếp tục bằng session/token khác. Kiểm tra partial execution và state thực tế; ghi nhận thay đổi đã áp dụng hay chưa. Nếu cần tiếp tục, xin grant mới với scope/approval rõ.

## 25. Quản lý approval và execution state

Một action có thể đi qua nhiều trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Preflight
    Preflight --> Rejected: Preconditions fail
    Preflight --> AwaitingApproval: Approval required
    Preflight --> Authorized: Approval not required
    AwaitingApproval --> Authorized: Valid approval
    AwaitingApproval --> Expired: Approval timeout
    Authorized --> Previewed
    Previewed --> Executing: Target and bounds verified
    Executing --> Stopped: Stop condition
    Executing --> Verifying: Execution finished
    Stopped --> Reviewing
    Verifying --> Completed: Evidence passes
    Verifying --> Reviewing: Evidence fails/unknown
    Reviewing --> Authorized: New decision
    Completed --> [*]
    Rejected --> [*]
    Expired --> [*]
~~~

### 25.1. Approval lifecycle

- Approval có incident ID, action ID và exact scope.
- Approval có thời hạn.
- Scope/payload thay đổi thì cần preview và approval lại.
- Approver phải có authority tương ứng.
- Execution phải liên kết approval reference.
- Hủy action phải thu hồi grant không còn cần.

### 25.2. Approval timeout

Nếu approver không phản hồi:

- Giữ action ở AwaitingApproval.
- Escalate tới alternate approver đã định nghĩa.
- Không tự suy diễn im lặng là đồng ý.
- Chọn containment khác nằm trong authority hiện có nếu cần.

### 25.3. Approval không thay thế precondition

Approver có thể cho phép một risk đã được đánh giá, nhưng không thể biến một target chưa xác định hoặc telemetry mất thành điều kiện an toàn. Preconditions bắt buộc vẫn phải được kiểm tra.

## 26. Bảo vệ scope trong automation và shell

Các lỗi thường đến từ input rộng, selector không rõ hoặc script lấy target từ biến sai.

### 26.1. Validate target

- Reject empty target.
- Reject wildcard nếu không có explicit approval.
- Allowlist environment/region/resource type.
- Check resolved target count.
- Check owner/service labels.
- Require exact confirmation khi target count vượt bound.

### 26.2. Fail closed

Nếu không thể xác định:

- Current context.
- Environment.
- Resource owner.
- Target count.
- Approval state.
- Permission scope.

thì automation phải dừng, không tự chọn default rộng nhất.

### 26.3. Tránh shell injection và input confusion

- Không ghép input chat/user trực tiếp vào shell command.
- Validate identifier theo allowlist/format.
- Dùng argument arrays/structured APIs khi có thể.
- Không evaluate command text từ ticket.
- Quote/escape input theo shell cụ thể.
- Log command metadata mà không log secret.

### 26.4. Kiểm tra environment/context

Với công cụ multi-cluster/account, in và xác minh context/account/region trước mỗi mutating action. Không dựa vào terminal tab đang mở hoặc context được chọn từ lần thao tác trước.

## 27. Tính toán impact bound trước khi chạy

Giới hạn tác động cần dựa trên capacity và user impact, không chỉ một con số tùy ý.

### 27.1. Capacity floor

Nếu có N replicas healthy và action làm mất tối đa k replicas, cần kiểm tra:

- Remaining capacity có đáp ứng expected load không?
- Có spare capacity trong failure domain khác không?
- PodDisruptionBudget/quorum có được giữ?
- Downstream có chịu được traffic chuyển sang không?

Không mặc định số replica là đại diện cho throughput; mỗi replica có thể khác capacity.

### 27.2. Traffic percentage

Canary percentage cần xét:

- Request volume thực tế.
- Tenant/region distribution.
- Error budget.
- Sample size.
- Dependency quota.
- Blast radius nếu config sai.

5% traffic ở một tenant lớn có thể lớn hơn 50% traffic của một tenant nhỏ. Phải mô tả cohort và volume, không chỉ phần trăm.

### 27.3. Data range

Với replay/correction:

- Start/end timestamp và timezone.
- Partition/key range.
- State filter.
- Max records.
- Max runtime.
- Deduplication key.
- Expected downstream effects.

### 27.4. Impact estimate có uncertainty

Ghi range và giả định. Nếu không ước lượng được, bắt đầu bằng smallest safe batch, đo thực tế rồi mới quyết định mở rộng.

## 28. Action execution log

Một execution log tối thiểu:

~~~text
Incident ID:
Action ID / runbook version:
Risk class:
Actor identity:
Approver / approval reference:
JIT grant reference:
Target / scope:
Preconditions:
Preview result:
Start / end time:
Execution ID:
Expected effect:
Actual effect:
Stop conditions reached:
Rollback / recovery:
Verification evidence:
Residual impact:
Next owner / review:
~~~

### 28.1. Ghi cả kết quả ngoài dự kiến

Nếu action hoàn thành nhưng side effect khác dự kiến, ghi rõ. Đừng chỉ ghi “success” dựa trên exit code.

### 28.2. Evidence link

Liên kết tới:

- Audit event.
- Deployment/config diff.
- Dashboard/time range.
- Logs/traces đã mask.
- Approval record.
- Before/after snapshots.

### 28.3. Handoff

Nếu temporary action vẫn đang có hiệu lực, người nhận phải biết:

- Current state/value.
- Owner.
- Expiry.
- Rollback method.
- Side effects.
- Review checkpoint.

## 29. Case study: restart worker hay scale out?

### 29.1. Tình huống

Payment worker queue oldest age tăng. Một số pods có heartbeat stale; provider latency cũng tăng. Có đề xuất restart toàn deployment hoặc scale worker gấp đôi.

**Tín hiệu giả định:**

| Signal | Giá trị | Ý nghĩa |
|---|---:|---|
| Queue oldest age | 9 phút | Đã vượt business target 5 phút. |
| Healthy worker replicas | 3/6 | Capacity giảm một nửa. |
| Provider latency p95 | 2,4 giây | Dependency đang chậm. |
| Provider throttling | 18% | Tăng tải có thể làm tình hình xấu hơn. |
| Payment unknown operations | 120 | Data outcome cần bảo vệ. |

### 29.2. Hai đề xuất ban đầu

**A — Restart toàn bộ worker deployment:** có thể giải phóng process stuck nhưng làm mất toàn bộ processing capacity tạm thời và không xử lý provider throttling.

**B — Scale worker gấp đôi:** có thể tăng concurrency tới provider đang throttling, làm retry/backlog amplification nặng hơn.

### 29.3. Preflight và decision

| Kiểm tra | Kết quả |
|---|---|
| Provider còn headroom? | Không; throttling 18%. |
| Có thể restart toàn bộ? | Không; healthy capacity đã thấp. |
| Có một replica stuck đã xác nhận? | Có, hai replicas stale. |
| In-flight work retry-safe? | Chỉ một subset đã xác nhận. |
| Có action an toàn hơn? | Pause scheduling cho stale worker, restart từng replica theo giới hạn. |

### 29.4. Action được chọn

- Risk class B/C tùy policy vì có thể gián đoạn processing.
- Actor: payment service operator.
- Approval: service owner/IC theo incident policy.
- Scope: tối đa một stale replica mỗi lần ở region A.
- Preconditions: còn tối thiểu hai healthy replicas; in-flight work của target được drain/quarantine.
- Impact bound: không tăng concurrency; không scale vượt provider budget.
- Stop: healthy replicas dưới floor, duplicate effect, provider throttling tăng hoặc checkout SLI xấu đi.
- Verification: heartbeat/readiness, job completion, oldest age, provider throttling và payment reconciliation.

### 29.5. Kết quả giả định

Sau khi xử lý từng replica:

- Healthy workers trở lại 5/6.
- Provider throttling giảm khi concurrency giữ nguyên.
- Queue oldest age bắt đầu giảm.
- 120 unknown operations được giữ trong reconciliation path, không replay mù.

Action không tự động kết thúc incident. Cần theo dõi queue drain và final payment outcomes.

### 29.6. Bài học

- Restart và scale là hai action khác nhau, có impact khác nhau.
- Thêm capacity không giúp khi bottleneck là dependency quota.
- Scope từng replica giảm blast radius.
- Unknown data state phải được bảo vệ trong suốt thao tác.
- Approval không thay preconditions và post-action verification.

## 30. Sai lầm thường gặp khi mô tả action và quyền

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| **“Cần quyền admin.”** | Quyền quá rộng, không biết target. | Nêu action/resource/scope/time. |
| **Không nêu actor.** | Không rõ ai chịu trách nhiệm. | Individual identity và role cụ thể. |
| **Approval không gắn scope.** | Thực hiện vượt điều đã duyệt. | Approval theo exact target/payload. |
| **Restart all.** | Blast radius lớn. | Một target mỗi bước, verify rồi mở rộng. |
| **Wildcard selector.** | Chọn nhầm resource. | Allowlist, preview count, peer-check. |
| **Không có expiry.** | Temporary change/permission tồn tại lâu. | Expiry, owner và review alert. |
| **Dry-run được coi là an toàn tuyệt đối.** | Bỏ qua runtime/race/quota. | Nêu dry-run limitations và canary. |
| **Retry command khi timeout.** | Duplicate side effects. | Check state/execution ID trước retry. |
| **Exit code 0 nghĩa thành công.** | Business outcome chưa được kiểm tra. | Post-action verification. |
| **Rollback không có trong card.** | Không biết cách phục hồi. | Viết rollback/forward-fix trước. |
| **IC có mọi quyền.** | Nhầm coordination với technical authority. | Delegated authority và resource-owner approval. |
| **Break-glass không audit.** | Không truy được actor/action. | Individual identity, MFA, logging, review. |
| **Scale để chữa mọi backlog.** | Có thể quá tải downstream. | Kiểm tra bottleneck/quota trước. |
| **Replay không idempotent.** | Duplicate processing. | Stable key, checkpoint, rate bound. |
| **Không ghi action bị abort.** | Mất evidence về safety gate. | Ghi denial/stop và partial effects. |

## 31. Đo lường chất lượng action/runbook

Không đo runbook bằng số trang hoặc số bước. Đo khả năng giúp người có thẩm quyền thực hiện đúng, trong scope đã định và xác minh được kết quả.

| Indicator | Câu hỏi | Cách sử dụng |
|---|---|---|
| **Action completeness** | Có trigger, preconditions, permission, impact bound, stop và verification? | Phát hiện action card thiếu trường. |
| **Permission clarity** | Operator có biết role/scope/approval? | Giảm quyền admin chung và access delay. |
| **Precondition pass rate** | Bao nhiêu lần action bị chặn bởi precondition? | Tìm drift hoặc thiết kế không phù hợp. |
| **Scope variance** | Actual target khác preview bao nhiêu? | Phát hiện selector/automation sai. |
| **Abort rate** | Bao nhiêu action bị dừng bởi safety gate? | Không mặc định là xấu; review xem guard hoạt động đúng. |
| **Verification completeness** | Có evidence sau action? | Ngăn kết luận dựa trên command result. |
| **Rollback readiness** | Rollback/forward-fix đã được test? | Đánh giá reversibility thực tế. |
| **JIT expiry compliance** | Quyền khẩn cấp có bị thu hồi đúng hạn? | Kiểm soát privilege drift. |
| **Runbook exercise pass** | Người trực thực hiện đúng trong game day? | Kiểm tra operability. |
| **Action-induced impact** | Side effects do action tạo ra? | Cải thiện guardrails và impact bounds. |

### 31.1. Không thưởng cho việc “không abort”

Abort có thể là kết quả tốt nếu precondition fail hoặc target sai. Không dùng abort rate thấp làm KPI độc lập; xem cả false abort, missed guard và outcome.

### 31.2. Review theo action class

Class C/D cần review:

- Approval path.
- Scope boundaries.
- Permission/JIT/break-glass.
- Stop/rollback.
- Independent verification.
- Audit completeness.

### 31.3. Review sau mỗi lần sử dụng

Sau action quan trọng, hỏi:

- Action có đúng target?
- Permission có đủ và vừa đủ?
- Preview có khớp actual?
- Có side effect ngoài dự kiến?
- Stop conditions có phù hợp?
- Verification có đủ?
- Runbook có thiếu bước hoặc tạo delay?

## 32. Lifecycle của runbook action

Một action cần được quản lý như một control có owner và vòng đời.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Reviewed: Technical and risk review
    Reviewed --> Tested: Lab / staging / game day
    Tested --> Approved: Owner sign-off
    Approved --> Active: Published with access policy
    Active --> UnderReview: Incident / change / expiry
    UnderReview --> Active: Revalidated
    UnderReview --> Deprecated: Unsafe or obsolete
    Deprecated --> Draft: Redesign
    Active --> Suspended: Safety issue
    Suspended --> UnderReview: Investigation complete
~~~

### 32.1. Ownership

Mỗi action card cần:

- Content owner.
- Technical approver.
- Operational owner.
- Permission/policy owner.
- Last tested date.
- Next review date.
- Supported service/version/scope.

### 32.2. Trigger để review

- Incident/near miss sử dụng action.
- Service architecture/deployment change.
- Permission model thay đổi.
- Dependency/provider contract thay đổi.
- Runbook command/API deprecated.
- Action có unexpected side effect.
- Owner hoặc on-call model thay đổi.
- JIT/break-glass policy cập nhật.

### 32.3. Deprecation

Nếu action không còn an toàn:

- Đánh dấu suspended/deprecated.
- Thông báo on-call và incident commanders.
- Gỡ khỏi automation menu nếu có.
- Giữ history và lý do.
- Cung cấp safe alternative.
- Re-enable chỉ sau test/approval.

## 33. Checklist thiết kế action card

### Nội dung và điều kiện

- [ ] Purpose/failure mode rõ?
- [ ] Trigger có signal, scope và time window?
- [ ] Required preconditions phân biệt với recommended checks?
- [ ] Expected effect và side effects được nêu?
- [ ] Action class/risk level được xác định?

### Identity, permission và approval

- [ ] Actor/role rõ?
- [ ] Resource/action/namespace/region scope tối thiểu?
- [ ] Human identity và workload identity tách biệt?
- [ ] Approval gắn với exact target/scope?
- [ ] JIT/break-glass có expiry và audit?
- [ ] Separation of duties phù hợp risk?

### Blast radius và execution

- [ ] Target allowlist/selector được preview?
- [ ] Có max object/record/region/tenant/percentage?
- [ ] Có concurrency/rate/time/cost budget?
- [ ] Dry-run limitations được ghi?
- [ ] Idempotency/execution ID/checkpoint có phù hợp?
- [ ] Không dùng wildcard hoặc destructive default?

### Safety và recovery

- [ ] Stop/abort conditions đo được?
- [ ] Rollback/forward-fix được mô tả?
- [ ] Verification có expected result?
- [ ] Data/user invariants được bảo vệ?
- [ ] Side effects và temporary state có owner/expiry?
- [ ] Audit/evidence được lưu an toàn?

### Lifecycle

- [ ] Owner/reviewer/tester rõ?
- [ ] Action đã được exercise?
- [ ] Version/scope/last-tested date có ghi?
- [ ] Có review trigger và deprecation path?

## 34. Bài tập tự kiểm tra và đáp án

### Bài 1 — Viết lại action

“Restart payment” là chỉ dẫn duy nhất trong runbook. Cần bổ sung gì?

**Đáp án:** Target deployment/region/namespace, trigger, preconditions, actor/permission/approval, replica limit, stop conditions, rollback và verification.

### Bài 2 — Least privilege

On-call cần restart một deployment nhưng chỉ được cấp cluster-admin. Thiết kế permission có vấn đề gì?

**Đáp án:** Scope quá rộng. Cần role giới hạn resource/action/namespace và thời hạn, theo permission model của nền tảng.

### Bài 3 — Approval scope

Service owner duyệt failover region A. Operator chuyển sang region B vì region A không khả dụng. Approval cũ còn hiệu lực không?

**Đáp án:** Không mặc định. Target/scope thay đổi nên phải đánh giá và xin approval phù hợp lại.

### Bài 4 — Break-glass

Một responder dùng tài khoản admin dùng chung để tiết kiệm thời gian. Rủi ro?

**Đáp án:** Mất attribution/audit, credential sharing và privilege không kiểm soát. Dùng individual identity, MFA, emergency grant có scope/expiry.

### Bài 5 — Blast radius

“Scale thêm một ít” có đủ rõ không?

**Đáp án:** Không. Nêu current/max replicas, region/tenant, concurrency, downstream headroom và stop thresholds.

### Bài 6 — Wildcard

Selector khớp 42 pods thay vì 4 pods dự kiến. Hành động đúng?

**Đáp án:** Không execute. Kiểm tra labels/scope, sửa selector và preview lại; không tiếp tục dựa vào assumption.

### Bài 7 — Dry-run

Server-side dry-run pass. Có thể kết luận runtime action an toàn không?

**Đáp án:** Không. Dry-run chỉ kiểm tra một phần validation; cần xem scheduling, capacity, concurrency, dependencies và canary.

### Bài 8 — Command timeout

Command restart timeout nhưng terminal mất kết nối. Có nên chạy lại ngay?

**Đáp án:** Không. Kiểm tra resource state/audit/execution ID và partial side effects; xác định idempotency trước khi retry.

### Bài 9 — Scale out

Queue backlog tăng nhưng provider đang throttling. Có nên scale worker gấp đôi?

**Đáp án:** Không khi chưa kiểm tra downstream headroom. Có thể làm throttling/retries nặng hơn; kiểm tra bottleneck và concurrency budget.

### Bài 10 — Replay

Queue replay không có stable key/checkpoint. Rủi ro?

**Đáp án:** Duplicate side effects, mất vị trí xử lý và retry không an toàn. Cần idempotency/deduplication, checkpoint, rate limit và stop condition.

### Bài 11 — Database failover

Candidate có replication lag không rõ. Có được force promote không?

**Đáp án:** Không theo runbook thông thường. Unknown replication state là precondition fail; cần DBA/data authority đánh giá RPO và risk.

### Bài 12 — Temporary permission

JIT access còn hiệu lực sau khi incident kết thúc. Cần làm gì?

**Đáp án:** Thu hồi ngay hoặc để expiry policy tự động, xác nhận grant đã revoke và ghi audit.

### Bài 13 — Stop condition

Healthy replicas xuống dưới floor giữa lúc restart. Operator nên làm gì?

**Đáp án:** Dừng các bước tiếp theo, giữ trạng thái an toàn, thông báo IC/service owner và đánh giá rollback/recovery.

### Bài 14 — Rollback

Feature flag được bật lại nhưng user journey vẫn lỗi. Đã rollback thành công chưa?

**Đáp án:** Chưa đủ. Cần kiểm tra effective flag, cache/config propagation, in-flight state, downstream và user journey.

### Bài 15 — Audit

Runbook ghi “operator executed successfully” nhưng không có target/approval/time. Thiếu gì?

**Đáp án:** Actor, action ID/version, incident, approval, exact target, timestamp, preview, before/after, result và evidence.

### Bài 16 — Read-only

Một query read-only trả dữ liệu payment có PII. Có thể chia sẻ output vào incident channel không?

**Đáp án:** Không mặc định. Tuân thủ access/data minimization, mask hoặc aggregate và link tới store có phân quyền.

### Bài 17 — Permission denied

Operator bị từ chối quyền trên namespace khác. Có nên xin cluster-admin?

**Đáp án:** Không. Xác minh target/ownership; nếu target hợp lệ, xin role scoped/JIT qua approval path.

### Bài 18 — Action class

Restart một stateless replica khác gì restart toàn fleet?

**Đáp án:** Risk class và blast radius khác. Phân loại theo hậu quả, capacity còn lại, reversibility và scope, không theo tên lệnh.

### Bài 19 — Data cleanup

Một lệnh delete có filter theo ngày nhưng chưa preview row count/backup. Có thể đưa vào incident playbook?

**Đáp án:** Không như thao tác sẵn sàng chạy. Cần exact range, peer review, preview, backup/restore proof, dual approval và audit.

### Bài 20 — Case decision

Worker lag tăng, provider throttling cao, chỉ còn ba replicas healthy. Chọn restart toàn bộ, scale gấp đôi hay xử lý một replica stale có kiểm soát?

**Đáp án:** Chưa đủ dữ kiện để chạy ngay. Xác minh in-flight work, capacity floor và exact stale target. Nếu preconditions đạt, xử lý từng replica trong giới hạn, giữ concurrency, có approval/stop/verification; không restart toàn bộ hoặc scale mù.

## 35. Kết luận

**Một action runbook chỉ an toàn khi người thực hiện biết chính xác điều kiện, quyền hạn, target, giới hạn tác động và cách xác minh.** Mô tả trigger/preconditions, expected effect, side effects và risk class; cấp permission theo identity/action/resource/scope/time; gắn approval với đúng target và decision authority.

Giới hạn blast radius theo service, region, tenant, percentage, object count, rate, concurrency, time và cost. Dùng preview/dry-run nhưng hiểu giới hạn của chúng; thiết kế idempotency/checkpoint cho thao tác có thể retry; định nghĩa stop/abort, rollback và post-action verification trước khi chạy. Ghi audit đầy đủ, bảo vệ secret/data và thu hồi quyền khẩn cấp sau khi hoàn tất.

Runbook không chỉ là danh sách lệnh. Nó là một **hợp đồng vận hành có giới hạn và trách nhiệm rõ ràng**: ai được làm gì, trong điều kiện nào, trên phạm vi nào, tác động tối đa ra sao và evidence nào cho phép tiếp tục. Khi action card được review, exercise và cập nhật theo thay đổi hệ thống, responder có thể hành động nhanh mà vẫn giữ blast radius trong tầm kiểm soát.
