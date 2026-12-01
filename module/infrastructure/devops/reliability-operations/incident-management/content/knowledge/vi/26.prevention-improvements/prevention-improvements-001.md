# Phân loại hành động ngăn tái diễn, giảm tác động và tăng khả năng phát hiện

Sau một sự cố thanh toán, đội kỹ thuật có thể tạo ra một danh sách dài: tăng timeout, thêm replicas, bổ sung dashboard, viết lại runbook, diễn tập, nâng cấp database và yêu cầu on-call chú ý hơn. Sáu tháng sau, một lỗi dependency tương tự lại xảy ra. Lần này cảnh báo đến sớm hơn, nhưng retry vẫn khuếch đại tải và nhiều giao dịch vẫn ở trạng thái không xác định. Danh sách hành động cũ có thể đã đóng, nhưng **rủi ro mà sự cố phơi bày chưa được xử lý đúng cách**.

Để cải tiến sau sự cố có tác dụng, cần phân loại hành động theo **mục tiêu mà chúng thay đổi**:

1. **Ngăn tái diễn (prevention):** giảm khả năng điều kiện gây sự cố xuất hiện, hoặc loại bỏ nguyên nhân/hệ thống dễ tổn thương.
2. **Giảm tác động (mitigation/containment):** giới hạn phạm vi, thời gian, mức độ lan truyền hoặc hậu quả khi sự cố vẫn xảy ra.
3. **Tăng khả năng phát hiện (detection):** rút ngắn thời gian nhận biết, định vị và xác nhận tín hiệu bất thường trước khi tác động lan rộng.

Ba mục tiêu bổ trợ nhau nhưng không thay thế nhau. Dashboard tốt không ngăn dependency lỗi; circuit breaker không nhất thiết ngăn lỗi ban đầu; nâng cấp dependency không bảo đảm đội trực phát hiện sớm khi một vùng vẫn gặp lỗi. Một chương trình cải tiến đáng tin cậy cần **phối hợp cả ba lớp, gắn từng hành động với rủi ro cụ thể, owner, tiêu chí nghiệm thu và bằng chứng hiệu quả**.

Bài học thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng, Incident Command, điều tra, giảm thiểu và xác nhận khôi phục đến truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Phân biệt hành động **ngăn nguyên nhân/tái diễn**, **giảm blast radius/hậu quả** và **phát hiện sớm/xác nhận chính xác**.
2. Chuyển phát hiện postmortem thành các hành động cụ thể, kiểm chứng được, không dừng ở khẩu hiệu hoặc nhắc nhở cá nhân.
3. Ưu tiên backlog theo rủi ro, mức giảm rủi ro kỳ vọng, phạm vi ảnh hưởng, độ tin cậy bằng chứng, chi phí và thời gian triển khai.
4. Giao owner, deadline, dependency, acceptance criteria và effectiveness measures cho từng hành động.
5. Đánh giá hiệu quả cải tiến qua game day, change validation, recurrence signals và operational outcomes.

## 1. Ba mục tiêu cải tiến sau sự cố

Một sự cố thường có nhiều lớp nguyên nhân và nhiều cơ hội cải thiện. Hãy hỏi ba câu riêng:

- **Làm sao để điều kiện gây sự cố ít có khả năng xuất hiện hơn?**
- **Nếu vẫn xảy ra, làm sao để ít người dùng/dữ liệu/dịch vụ bị ảnh hưởng hơn?**
- **Nếu vẫn ảnh hưởng, làm sao để chúng ta biết sớm và hiểu đúng hơn?**

| Mục tiêu | Câu hỏi trung tâm | Kết quả mong muốn | Ví dụ |
|---|---|---|---|
| **Prevention** | Có thể loại bỏ hoặc giảm xác suất trigger/vulnerability? | Ít sự cố cùng cơ chế hơn. | Sửa transaction/query regression; validate config trước rollout; loại bỏ retry không giới hạn. |
| **Mitigation** | Khi lỗi xảy ra, có thể giới hạn blast radius và hậu quả? | Tác động nhỏ hơn, phục hồi dễ hơn. | Bulkhead, tenant isolation, bounded queue, failover, graceful degradation. |
| **Detection** | Tín hiệu nào cho biết người dùng đang bị ảnh hưởng? | Phát hiện và định vị nhanh, ít false/no-data green. | Journey SLI, overdue-pending alert, synthetic probe theo region. |

### 1.1. Ví dụ một sự cố có ba lớp hành động

**Sự cố:** một dependency payment chậm. Client và service retry không có budget, làm số calls tăng, connection pool cạn. Alert chỉ dựa CPU nên phát muộn; người dùng thấy timeout và không biết giao dịch đã capture hay chưa.

| Lớp | Hành động | Điều nó thay đổi |
|---|---|---|
| **Ngăn tái diễn** | Phân loại retryable errors, deadline propagation, retry budget và idempotency key. | Giảm xác suất retry storm và side effects trùng. |
| **Giảm tác động** | Outbound concurrency cap, bulkhead payment, admission control, degraded checkout state. | Giới hạn số calls và cô lập dependency lỗi. |
| **Tăng phát hiện** | Alert logical payment outcome, provider latency/429, unknown transactions và pool wait. | Phát hiện sớm cả tác động nghiệp vụ lẫn bottleneck. |

Không hành động nào trong bảng đảm bảo sự cố không bao giờ xảy ra. Mục tiêu là **giảm xác suất, giới hạn hậu quả và rút ngắn thời gian mù thông tin**.

### 1.2. Phân loại theo mục tiêu chính và mục tiêu phụ

Một hành động có thể hỗ trợ nhiều mục tiêu. Ví dụ, một canary rollout có thể giảm blast radius (mitigation) và tạo cơ hội phát hiện regression sớm (detection). Khi đưa vào backlog, ghi:

- **Primary objective:** mục tiêu chính mà hành động phải đạt.
- **Secondary benefit:** lợi ích phụ nếu có.
- **Risk mechanism:** rủi ro nào được tác động.
- **Evidence:** làm sao biết hành động có hiệu quả.

Đừng ép mọi việc vào một nhãn duy nhất nếu làm mất ý nghĩa. Nhưng phải có **một mục tiêu chính và một tiêu chí nghiệm thu rõ** để tránh action item “làm đủ thứ”.

## 2. Phân biệt trigger, contributing conditions, latent weaknesses và impact

Postmortem thường nêu một sự kiện gần thời điểm incident, nhưng cải tiến cần nhìn cả hệ thống.

| Thành phần | Ý nghĩa | Ví dụ trong sự cố quá tải |
|---|---|---|
| **Trigger** | Sự kiện khởi phát cụ thể. | Payment provider tăng latency hoặc một deploy thay đổi timeout. |
| **Contributing condition** | Điều kiện làm sự cố dễ xảy ra/nặng hơn. | Retry nhiều tầng, connection pool dùng chung, không có deadline. |
| **Latent weakness** | Điểm yếu tồn tại lâu nhưng chưa gây tác động rõ. | Không có per-dependency concurrency cap; runbook chỉ nhìn CPU. |
| **Propagation path** | Cách lỗi lan qua các thành phần. | Timeout → retry → outbound calls tăng → pool cạn → checkout timeout. |
| **Impact** | Hậu quả đối với người dùng/dữ liệu/dịch vụ. | Giao dịch pending, duplicate risk, checkout không hoàn tất. |
| **Recovery gap** | Điều kiện làm việc phục hồi chậm hoặc khó xác nhận. | Không có payment reconciliation và unknown-outcome dashboard. |

### 2.1. Vì sao sửa trigger đơn lẻ thường chưa đủ?

Nếu provider chậm do một outage hiếm, đội có thể chỉ yêu cầu provider cải thiện availability. Nhưng hệ thống vẫn có retry không giới hạn và không có bulkhead. Khi một dependency khác chậm, cùng cơ chế khuếch đại sẽ tái diễn.

Một cải tiến tốt thường hỏi:

1. Có thể giảm xác suất trigger không?
2. Có thể loại bỏ contributing condition nào?
3. Có thể thêm guard cho latent weakness?
4. Có thể cắt propagation path?
5. Có thể giảm hậu quả nghiệp vụ?
6. Có thể phát hiện và phục hồi sớm hơn?

### 2.2. Không biến postmortem thành danh sách người cần “cẩn thận hơn”

Hành động như “on-call cần chú ý”, “developer phải test kỹ” hoặc “mọi người cần tuân thủ quy trình” thường không có cơ chế thực thi và khó đo. Nếu cần cải thiện kỹ năng, hãy gắn với **training cụ thể, diễn tập, quan sát năng lực và điều kiện hoàn thành**. Đồng thời sửa guard, tooling, review, rollout và quyền quyết định để người vận hành có thể làm đúng trong điều kiện áp lực.

## 3. Taxonomy: ngăn tái diễn (Prevention)

Prevention làm giảm xác suất incident bằng cách **loại bỏ nguyên nhân, giảm lỗi được đưa vào hệ thống, hoặc ngăn một điều kiện nguy hiểm trở thành trạng thái production**.

| Nhóm prevention | Cơ chế | Ví dụ |
|---|---|---|
| **Design/architecture** | Loại bỏ single point of failure, giảm coupling, thiết kế idempotency và isolation. | Bulkhead ở thiết kế, bounded concurrency, durable state machine. |
| **Code/logic correctness** | Sửa logic tạo lỗi hoặc trạng thái không hợp lệ. | Fix transaction boundary, race, retry classification, timeout propagation. |
| **Configuration guard** | Ngăn cấu hình nguy hiểm được áp dụng. | Validate pool size, timeout, TTL và retry budget trước deploy. |
| **Change safety** | Giảm xác suất regression do thay đổi. | Canary, progressive delivery, automated rollback, compatibility checks. |
| **Capacity engineering** | Giảm nguy cơ vượt công suất trong workload dự kiến. | Load test theo mix, headroom policy, quota model, hot partition tests. |
| **Dependency resilience** | Giảm phụ thuộc hoặc giới hạn lỗi từ bên ngoài. | Contract tests, timeout budget, circuit breaker, fallback đã duyệt. |
| **Data correctness** | Ngăn duplicate/missing/stale/cross-tenant. | Idempotency, version guard, authorization-aware cache keys. |
| **Operational design** | Làm thao tác vận hành khó sai hơn. | Safe defaults, guarded runbook commands, change approvals có ngữ cảnh. |

### 3.1. Prevention không có nghĩa là “không bao giờ lỗi”

Một service không thể loại bỏ mọi lỗi provider, phần cứng, mạng hay con người. Prevention nên tập trung vào **cơ chế có thể kiểm soát**:

- Loại bỏ retry không giới hạn.
- Ngăn cấu hình vượt quota.
- Ngăn deploy tương thích một phần làm sai schema.
- Không cho phép queue tăng vô hạn.
- Ngăn một tenant chiếm toàn bộ worker capacity.
- Ngăn một operation tạo side effect trùng.

### 3.2. Ví dụ acceptance criteria

Hành động yếu:

> “Cải thiện retry logic.”

Hành động có thể nghiệm thu:

> “Mỗi logical payment operation truyền cùng idempotency key qua các attempts; chỉ retry các lỗi được phân loại transient; tổng attempts và elapsed retry time không vượt budget của request deadline. Integration test mô phỏng timeout sau provider capture phải tạo đúng một payment effect và có thể truy vấn final outcome.”

Acceptance criteria cụ thể giúp reviewer biết **điều gì thay đổi và bằng chứng nào chứng minh**.

## 4. Taxonomy: giảm tác động (Mitigation / Containment)

Mitigation giả định lỗi vẫn có thể xảy ra. Mục tiêu là **cắt đường lan truyền, giới hạn blast radius, bảo vệ phần quan trọng và làm hậu quả có thể đảo ngược/khôi phục**.

| Nhóm mitigation | Cơ chế | Ví dụ |
|---|---|---|
| **Bulkhead/isolation** | Chia sẻ tài nguyên có giới hạn theo dependency/tenant/priority. | Pool riêng cho payment và recommendation. |
| **Admission/rate/concurrency control** | Không nhận nhiều hơn khả năng an toàn. | Max in-flight payment calls; tenant quota. |
| **Backpressure/bounded queue** | Báo upstream giảm tốc; chặn backlog vô hạn. | Queue max age/size và producer pause. |
| **Graceful degradation** | Tắt hoặc giảm tính năng phụ, giữ core journey. | Bỏ recommendation khi DB quá tải. |
| **Circuit breaker/fail fast** | Ngừng gọi dependency đang lỗi trong thời gian có kiểm soát. | Payment provider breaker và recovery probe. |
| **Fault isolation/segmentation** | Hạn chế lỗi lan qua vùng, shard, tenant hoặc workload. | Region isolation, per-tenant concurrency. |
| **Failover/traffic shift** | Chuyển traffic khỏi thành phần/vùng lỗi nếu đích có capacity. | Route sang region dự phòng đã warm. |
| **Data safety/reconciliation** | Giảm side effects và quản lý trạng thái không xác định. | Idempotency, pending state, reconciliation queue. |
| **Rollback/feature disable** | Đưa hệ thống về cấu hình/phiên bản an toàn. | Rollback query regression, tắt feature flag có scope. |
| **Recovery reserve** | Giữ năng lực cho control plane và thao tác phục hồi. | Capacity reserve cho health, admin, rollback và telemetry. |

### 4.1. Mitigation khác prevention ở đâu?

Circuit breaker thường không ngăn provider lỗi. Nó **giảm số calls tiếp tục đi vào provider khi lỗi đã xảy ra**. Đây là mitigation. Nếu thêm contract test và timeout policy để tránh cấu hình gọi sai, đó là prevention. Nếu alert phát hiện breaker mở và user journey fail, đó là detection.

### 4.2. Không tạo mitigation làm lỗi khác

- Rate limit có thể giảm tải nhưng gây từ chối nhiều user; cần fairness và thông báo.
- Stale fallback có thể giữ latency nhưng gây sai dữ liệu; cần freshness contract.
- Failover có thể chuyển tải tới region dự phòng đang cold; cần capacity/warm-up.
- Pause batch có thể giữ checkout nhưng tạo backlog quá hạn; cần drain owner.
- Circuit breaker có thể mở quá lâu; cần half-open policy và probe an toàn.

Mỗi mitigation cần **guard cho hậu quả phụ**, không chỉ metric của bottleneck ban đầu.

## 5. Taxonomy: tăng khả năng phát hiện (Detection)

Detection làm giảm **thời gian từ khi tác động bắt đầu đến khi đội ngũ nhận biết, phân loại và định vị được vấn đề**.

| Nhóm detection | Mục tiêu | Ví dụ |
|---|---|---|
| **User-facing SLI/SLO** | Phát hiện trải nghiệm và kết quả nghiệp vụ không đạt. | Checkout on-time success, login journey latency. |
| **Golden signals** | Phát hiện latency, traffic, errors, saturation. | Request latency, 5xx, queue age, pool pending. |
| **Dependency signals** | Phát hiện thành phần dùng chung đang suy giảm. | Provider 429, DB lock wait, cache miss/origin fetch. |
| **Data integrity signals** | Phát hiện duplicate, missing, mismatch hoặc stale. | Payment reconciliation lag, order-state mismatch. |
| **Synthetic/RUM** | Kiểm tra journey chủ động và thực tế. | Region probes, client errors, mobile version cohorts. |
| **Change correlation** | Liên kết tín hiệu với deploy/config/flag/traffic shift. | Release markers, config audit, feature flag changes. |
| **Coverage/telemetry health** | Phát hiện dashboard đang mù. | Scrape gaps, no-data alerts, collector failures. |
| **Runbook/triage readiness** | Giúp người trực hiểu tín hiệu và hành động. | Alert annotations, owner, links, first checks. |

### 5.1. Detection tốt phải hành động được

Một alert “CPU > 80%” có thể hữu ích, nhưng thiếu:

- Service/journey và user impact liên quan.
- Resource/node/region cụ thể.
- Tốc độ tăng và thời gian duy trì.
- Owner/route và runbook.
- Điều kiện no-data hoặc scrape failure.
- Hướng dẫn xác minh trước khi scale hoặc shed.

Một alert có ích hơn có thể là:

> “Checkout on-time success ở region A dưới SLO trong 5 phút; 320 logical operations đã vượt deadline, payment provider p95 tăng và pool pending đang cao. Kiểm tra dashboard payment dependency và runbook INC-PAYMENT-04.”

### 5.2. Detection không chỉ là alert

Detection còn bao gồm:

- User report/support channel có triage và correlation.
- Synthetic journey định kỳ.
- Reconciliation phát hiện unknown outcomes.
- Change monitoring sau deploy.
- Game day và chaos experiment phát hiện blind spots.
- Dashboard coverage giúp biết khi nào không đủ bằng chứng.

Một alert không có owner, không có hành động hoặc không được kiểm tra trong diễn tập là **một tín hiệu chưa được chuyển thành năng lực phát hiện**.

## 6. So sánh ba lớp theo vòng đời sự cố

~~~mermaid
flowchart LR
    A["Trước incident"] --> B["Trigger / failure"]
    B --> C["Tác động lan truyền"]
    C --> D["Detection / response"]
    D --> E["Recovery"]
    E --> F["Learning"]
    F --> A
    A1["PREVENTION: giảm xác suất"] -.-> A
    B1["MITIGATION: giới hạn blast radius"] -.-> C
    D1["DETECTION: nhận biết và định vị sớm"] -.-> D
    F1["Actions có owner + evidence"] -.-> F
~~~

| Câu hỏi hậu kiểm | Prevention | Mitigation | Detection |
|---|---|---|---|
| Vì sao sự cố có thể xảy ra? | Loại bỏ trigger/weakness. | Không nhất thiết thay đổi trigger. | Phát hiện tín hiệu trước tác động lớn. |
| Vì sao lan rộng? | Giảm xác suất điều kiện khuếch đại. | Cắt propagation path và cô lập. | Phát hiện blast radius và dependency. |
| Vì sao tác động kéo dài? | Giảm khả năng lỗi tương tự. | Giữ đường phục hồi, failover/fallback. | Giảm MTTD và thời gian định vị. |
| Vì sao hậu quả khó xác minh? | Thiết kế durable/idempotent state. | Reconciliation/fallback có giới hạn. | Business outcome telemetry và data alerts. |

### 6.1. Một postmortem, nhiều hành động thuộc ba lớp

**Finding:** một queue worker xử lý chậm; queue không có giới hạn, autoscaler tăng workers dù DB đã bão hòa; alert chỉ nhìn queue depth, không có oldest age hoặc logical completion.

- **Prevention:** tối ưu query giữ transaction lâu; kiểm tra load test với dependency saturation; thêm dependency-aware autoscaling guard.
- **Mitigation:** bounded queue, per-dependency concurrency cap, pause batch và priority classes.
- **Detection:** alert queue oldest age, DB pool pending, on-time logical completion và rejected/deferred demand.

Ba nhóm cần phối hợp. Nếu chỉ thêm alert, queue vẫn tăng; nếu chỉ bounded queue, người dùng có thể bị từ chối mà đội không biết; nếu chỉ tối ưu query, một provider khác vẫn có thể làm worker pool bão hòa.

## 7. Phân loại corrective, preventive, detective và recovery actions

Một số tổ chức dùng các nhãn corrective/preventive/detective/recovery. Chúng có thể ánh xạ vào ba mục tiêu chính:

| Nhãn hành động | Ý nghĩa | Lớp gần nhất |
|---|---|---|
| **Corrective** | Sửa lỗi/điều kiện đã được xác nhận. | Thường là Prevention; đôi khi khôi phục baseline. |
| **Preventive** | Ngăn điều kiện tương tự xuất hiện. | Prevention. |
| **Detective** | Phát hiện sự kiện/tác động và cảnh báo. | Detection. |
| **Mitigative/containment** | Giới hạn tác động khi lỗi xảy ra. | Mitigation. |
| **Recovery/resilience** | Khôi phục dịch vụ/dữ liệu an toàn. | Mitigation và recovery capability; detection có thể xác nhận. |

Không nên nhầm **corrective action** với “fix nhanh trong incident”. Ví dụ rollback là mitigation/recovery cho incident hiện tại; sửa regression và thêm compatibility tests là prevention cho lần sau.

### 7.1. Ví dụ phân loại

| Hành động | Primary class | Secondary benefit |
|---|---|---|
| Fix lỗi giữ DB transaction lâu. | Prevention | Giảm latency/capacity pressure. |
| Thêm DB pool concurrency cap. | Mitigation | Có thể phát hiện saturation qua rejection metrics. |
| Thêm alert overdue payment operations. | Detection | Rút ngắn triage và reconciliation. |
| Thêm idempotency cho payment retry. | Prevention | Giảm duplicate impact khi retry xảy ra. |
| Thêm payment bulkhead. | Mitigation | Cô lập dependency failure. |
| Thêm canary + automated rollback. | Prevention/change safety | Detection sớm trong rollout, mitigation bằng rollback. |
| Tạo synthetic checkout theo region. | Detection | Kiểm chứng recovery. |
| Viết lại runbook có safe commands. | Mitigation readiness | Detection/triage nhanh hơn. |
| Diễn tập incident command. | Operational resilience | Detection/response/mitigation. |

### 7.2. Hành động có nhiều mục tiêu

Nếu action “canary release với automatic rollback” được tạo:

- Primary: **prevention/change safety** vì giảm khả năng regression ảnh hưởng toàn bộ.
- Secondary: **detection** vì cohort canary cho tín hiệu sớm.
- Secondary: **mitigation** vì rollback tự động giới hạn blast radius.

Acceptance criteria nên đo cả **canary coverage, detection threshold, rollback trigger, rollback time và user impact**, không chỉ ghi “đã bật canary”.

## 8. Phân loại hành động theo tầng kiểm soát

Ngoài mục tiêu prevention/mitigation/detection, hãy chỉ ra **tầng kiểm soát** mà hành động tác động. Điều này giúp tránh việc mọi action item đều kết thúc bằng “thêm alert” hoặc “viết tài liệu”.

| Tầng | Câu hỏi | Ví dụ hành động |
|---|---|---|
| **Product/business policy** | Mức rủi ro, freshness, ưu tiên và degraded mode nào được chấp nhận? | Xác định payment pending workflow, thứ tự feature khi overload. |
| **Architecture** | Failure có bị cô lập hay lan qua hệ thống? | Bulkhead, cell/region isolation, durable queue. |
| **Application/code** | Logic có tạo retry, race, duplicate hoặc state không hợp lệ? | Idempotency, timeout propagation, transaction fix. |
| **Configuration/platform** | Cấu hình có thể vượt giới hạn hoặc áp dụng sai? | Config validation, quota guard, safe defaults. |
| **Deployment/change** | Regression có thể lan rộng trước khi phát hiện? | Canary, progressive rollout, automated rollback. |
| **Observability** | Người trực có thấy user impact và dependency signals? | SLI, RUM, traces, no-data alerts. |
| **Operational process** | Đội có biết quyền quyết định và cách thực hiện an toàn? | Incident roles, change approval, runbook. |
| **People/capability** | Nhóm có kỹ năng thực hành cần thiết? | Game day, incident command drills, pair on-call. |

### 8.1. Đừng để một lớp kiểm soát thay thế tất cả

Ví dụ, viết runbook là cần thiết nhưng không thay cho **safe automation** nếu lệnh thủ công quá dễ gây lỗi. Thêm monitoring là hữu ích nhưng không thay cho **capacity guard**. Training là cần thiết nhưng không thay cho **thiết kế giảm khả năng thao tác nguy hiểm**.

Một postmortem trưởng thành thường có sự kết hợp:

- **Engineering control:** hệ thống tự ngăn hoặc giới hạn hành vi nguy hiểm.
- **Operational control:** người vận hành có quy trình, quyền và công cụ phù hợp.
- **Detection control:** tín hiệu xác minh hiệu quả và phát hiện khi guard thất bại.
- **Learning control:** game day, review và đo lường để biết cải tiến có còn hiệu lực.

## 9. Từ finding thành action item có thể thực hiện

Một finding trong postmortem thường là mô tả hoặc giả thuyết. Action item phải chuyển nó thành **thay đổi cụ thể có thể kiểm chứng**.

### 9.1. Chuỗi chuyển đổi

~~~mermaid
flowchart TD
    A["Incident evidence"] --> B["Finding / contributing condition"]
    B --> C["Risk statement"]
    C --> D["Choose objective: prevention / mitigation / detection"]
    D --> E["Design one or more actions"]
    E --> F["Owner + priority + due date + dependencies"]
    F --> G["Acceptance criteria + effectiveness measure"]
    G --> H["Implement / review / test"]
    H --> I["Verify in production or controlled exercise"]
    I --> J{"Risk reduced and guard works?"}
    J -->|"No"| E
    J -->|"Yes"| K["Close with evidence and monitor"]
~~~

### 9.2. Viết risk statement

Một risk statement tốt có cấu trúc:

> **Khi** [điều kiện/trigger], **do** [weakness/contributing condition], **có thể xảy ra** [failure/propagation], **dẫn đến** [user/business impact], **trong phạm vi** [service/cohort/dependency].

Ví dụ:

> Khi payment provider tăng latency, service có thể retry đồng thời ở client, gateway và worker do chưa có retry budget chung; số outbound attempts tăng, chiếm connection pool của checkout và tạo nhiều giao dịch unknown cho khách hàng tại region A.

Risk statement giúp chọn hành động đúng:

- Prevention: truyền deadline, phân loại retryable errors và áp retry budget end-to-end.
- Mitigation: payment bulkhead và outbound concurrency cap.
- Detection: alert retry amplification, unknown payment outcomes và checkout on-time SLI.

### 9.3. Mẫu action item tốt

Một action item nên có:

1. **Title:** động từ + thay đổi cụ thể.
2. **Risk/finding link:** incident, finding và evidence.
3. **Primary objective:** prevention, mitigation hoặc detection.
4. **Scope:** service, route, dependency, region, cohort.
5. **Owner:** một người chịu trách nhiệm điều phối đến khi nghiệm thu.
6. **Contributors/reviewer:** nhóm cần tham gia và người duyệt kỹ thuật/nghiệp vụ.
7. **Priority/due date:** thứ tự và mốc hoàn thành.
8. **Dependencies:** công việc, vendor, migration, approval cần trước.
9. **Acceptance criteria:** điều kiện kiểm tra được.
10. **Effectiveness measure:** tín hiệu cho biết rủi ro đã giảm sau khi triển khai.
11. **Rollback/operational impact:** cách xử lý nếu thay đổi làm xấu hệ thống.
12. **Evidence link:** test, dashboard, PR, game day, change record.

### 9.4. So sánh câu chữ

| Mơ hồ/khó nghiệm thu | Cụ thể/có thể nghiệm thu |
|---|---|
| “Tối ưu database.” | “Thêm index cho query Q đã xác định; kiểm tra execution plan trên dữ liệu đại diện; p95 query dưới ngưỡng X tại workload mix Y và không tăng write latency vượt guard.” |
| “Cải thiện alert.” | “Alert logical payment operations overdue theo region/provider; có owner, runbook và test phát cảnh báo trong game day trong vòng N phút kể từ khi deadline bị vượt.” |
| “Đào tạo on-call.” | “Tổ chức diễn tập 2 tình huống dependency timeout và payment unknown; mọi ca trực thực hiện triage, giữ idempotency và mở đúng escalation theo rubric.” |
| “Thêm retry.” | “Chỉ retry lỗi transient được duyệt, tối đa N attempts trong deadline budget, exponential backoff với jitter và idempotency; test không tăng attempts vượt budget khi provider 429.” |
| “Scale hệ thống.” | “Thêm worker capacity ở image processing sau khi chứng minh DB/vendor còn headroom; canary 10% traffic và đo goodput/queue age.” |
| “Cải thiện monitoring.” | “Dashboard có RUM checkout success, on-time logical outcome, pending age, payment unknown và sample coverage theo region/client.” |

## 10. Ưu tiên backlog cải tiến theo rủi ro

Sau incident có thể có hàng chục findings nhưng nguồn lực hữu hạn. Ưu tiên cần dựa trên **mức rủi ro còn lại và hiệu quả giảm rủi ro**, không chỉ độ dễ làm hoặc người đề xuất.

### 10.1. Các yếu tố đánh giá

| Yếu tố | Câu hỏi |
|---|---|
| **Severity/impact** | Nếu tái diễn, hậu quả đối với user, dữ liệu, an toàn, pháp lý hoặc doanh thu? |
| **Likelihood/exposure** | Điều kiện có thường xuất hiện? Có nhiều service/tenant phụ thuộc? |
| **Blast radius** | Bao nhiêu vùng, dịch vụ, tenant hoặc giao dịch có thể bị ảnh hưởng? |
| **Detectability** | Nếu tái diễn, đội có phát hiện trước khi impact lớn? |
| **Recurrence evidence** | Cùng cơ chế đã xảy ra bao nhiêu lần, hoặc có near miss? |
| **Risk reduction** | Hành động giảm xác suất, mức độ hoặc thời gian ảnh hưởng bao nhiêu? |
| **Confidence** | Có bằng chứng đủ mạnh rằng hành động xử lý đúng cơ chế? |
| **Time to benefit** | Bao lâu mới có guard chạy production? |
| **Cost/complexity** | Engineering effort, operational burden, migration risk, vendor dependency. |
| **Reversibility** | Có thể rollout/rollback an toàn và từng bước? |

### 10.2. Ma trận ưu tiên định tính

| | Khả năng xảy ra/tiếp xúc thấp | Khả năng xảy ra/tiếp xúc trung bình | Khả năng xảy ra/tiếp xúc cao |
|---|---|---|---|
| **Impact nghiêm trọng** | Xem xét guard tối thiểu và kiểm thử. | Ưu tiên cao, cần owner và mốc cụ thể. | Ưu tiên khẩn, xem xét containment ngay. |
| **Impact đáng kể** | Lập kế hoạch theo capacity. | Đưa vào backlog ưu tiên. | Ưu tiên cao, giảm exposure. |
| **Impact thấp** | Theo dõi hoặc chấp nhận có chủ đích. | Cân đối chi phí/benefit. | Xử lý nếu rẻ, có thể tích lũy thành rủi ro lớn. |

Ma trận chỉ hỗ trợ trao đổi; **safety/security/data integrity hoặc nghĩa vụ pháp lý** có thể yêu cầu ưu tiên cao dù likelihood thấp. Không dùng điểm trung bình để hạ thấp rủi ro nghiêm trọng.

### 10.3. Risk score chỉ là công cụ so sánh, không phải sự thật

Một mô hình nội bộ có thể dùng:

\[
R = I \times L \times E
\]

Trong đó \(I\) là impact, \(L\) là likelihood và \(E\) là exposure/extent theo thang đã thống nhất. Có thể thêm detectability hoặc control effectiveness nếu định nghĩa rõ.

Không cộng/trộn thang ordinal như thể là xác suất chính xác. Một điểm risk score 60 không chứng minh rủi ro gấp đôi điểm 30. Dùng score để **xếp hàng tương đối**, sau đó review bằng evidence, business context và chuyên gia.

### 10.4. Ước lượng risk reduction của hành động

Có thể dùng một phép đánh giá đơn giản:

\[
\text{Expected risk reduction}
\approx
\text{Current risk}
\times
\text{Control effectiveness}
\times
\text{Implementation confidence}
\]

Các hệ số là **ước lượng phục vụ quyết định**, không phải xác suất được đo nếu không có dữ liệu. Hành động có hiệu quả lý thuyết cao nhưng confidence thấp có thể cần spike/prototype hoặc game day trước khi cam kết.

### 10.5. Ưu tiên theo time-to-risk-reduction

Một số hành động nhỏ có thể giảm rủi ro ngay:

- Giảm retry budget trong config có guard.
- Thêm alert cho logical overdue operations.
- Pause một batch đã xác định là gây tải trong giờ peak.
- Sửa runbook để kiểm tra user journey và no-data.

Trong khi đó, tái kiến trúc payment workflow có thể mất nhiều tháng. Có thể lập **lộ trình theo lớp**: containment ngắn hạn, guard trung hạn, architecture prevention dài hạn. Không dùng biện pháp tạm thời như lý do trì hoãn vô hạn giải pháp gốc.

## 11. Mức độ khẩn cấp và loại hành động

Không phải action item nào cũng cần hoàn tất trước lần deploy kế tiếp. Chia theo **mức rủi ro còn lại, khả năng tái diễn và thời gian cần để giảm exposure**.

| Mức | Khi phù hợp | Kỳ vọng |
|---|---|---|
| **Immediate containment** | Rủi ro đang hiện hữu, có thể tái diễn ngay hoặc tiếp tục gây impact. | Thực hiện guard an toàn trong incident/ca trực; có owner và review. |
| **Urgent corrective** | Finding nghiêm trọng, cơ chế đã được xác minh, tái diễn có hậu quả lớn. | Có kế hoạch ưu tiên, deadline gần và acceptance rõ. |
| **Planned systemic improvement** | Thay đổi kiến trúc, data model, capacity hoặc automation cần phối hợp. | Roadmap, milestones, risk controls và interim mitigation. |
| **Operational hardening** | Runbook, alert, ownership, training, game day. | Hoàn thành theo lịch, đo năng lực và cập nhật định kỳ. |
| **Accepted residual risk** | Chi phí xử lý vượt lợi ích hoặc rủi ro đã nằm trong ngưỡng chấp nhận. | Có người chấp nhận, rationale, expiry/review date và trigger xem xét lại. |

### 11.1. Không để “accepted risk” thành nơi chôn action item

Risk acceptance cần:

- Người có thẩm quyền chấp nhận theo policy.
- Mô tả rủi ro và phạm vi còn lại.
- Lý do chưa xử lý, biện pháp hiện có.
- Ngày xem xét lại hoặc ngày hết hiệu lực.
- Trigger tái mở khi recurrence, traffic, business criticality hoặc threat thay đổi.

“Chưa có thời gian” không phải một risk acceptance đầy đủ.

## 12. Ownership: một người chịu trách nhiệm đến khi có bằng chứng

Một action item có thể cần nhiều nhóm nhưng phải có **một accountable owner**. Owner không nhất thiết tự viết toàn bộ code; họ chịu trách nhiệm điều phối, tháo gỡ dependency, cập nhật trạng thái và bảo đảm acceptance criteria được xác nhận.

| Vai trò | Trách nhiệm |
|---|---|
| **Accountable owner** | Chịu trách nhiệm đầu-cuối cho action item, due date và evidence. |
| **Implementer/contributor** | Thực hiện phần việc kỹ thuật hoặc vận hành. |
| **Reviewer** | Kiểm tra thiết kế, an toàn, correctness và compatibility. |
| **Business/data approver** | Duyệt thay đổi ảnh hưởng priority, freshness, transaction, customer contract hoặc data integrity. |
| **Verifier** | Xác nhận acceptance/effectiveness bằng test, metric hoặc game day. |
| **Risk owner** | Chấp nhận residual risk nếu hành động bị hoãn/không thực hiện. |

### 12.1. Tránh owner tập thể

“Platform team” hoặc “mọi service owners” không đủ rõ nếu không có một người điều phối. Ghi một accountable owner cụ thể, sau đó liệt kê contributor teams. Khi owner đổi vai trò/nghỉ phép, **chuyển giao ownership có xác nhận** thay vì để ticket vô chủ.

### 12.2. Owner không đồng nghĩa người gây ra lỗi

Giao action cho nhóm có khả năng sửa hệ thống hoặc kiểm soát rủi ro, không gán trách nhiệm trừng phạt cho cá nhân liên quan đến thao tác. Blameless không xóa accountability; nó làm rõ **ai chịu trách nhiệm đưa thay đổi đến trạng thái có thể kiểm chứng**, trong bối cảnh tổ chức và công cụ cho phép.

## 13. Acceptance criteria và effectiveness measures

Hai loại tiêu chí trả lời hai câu hỏi khác nhau:

- **Acceptance criteria:** thay đổi đã được triển khai đúng và đáp ứng yêu cầu kỹ thuật/nghiệp vụ chưa?
- **Effectiveness measure:** sau khi triển khai, rủi ro thực tế có giảm và guard có hoạt động trong điều kiện đại diện không?

| Loại | Ví dụ | Thời điểm |
|---|---|---|
| **Implementation complete** | Code/config/alert/runbook đã được merge/deploy/publish. | Khi thực hiện. |
| **Functional acceptance** | Test chứng minh retry budget không vượt deadline và idempotency không tạo side effect trùng. | Trước/đến lúc release. |
| **Operational acceptance** | Alert route tới đúng on-call, runbook có quyền và người trực thực hiện được. | Diễn tập hoặc production validation. |
| **Effectiveness** | Trong game day, provider latency tăng nhưng outbound calls vẫn trong budget, checkout không vượt SLO. | Sau rollout/diễn tập và theo dõi thực tế. |
| **Sustained effectiveness** | Guard còn hoạt động sau nhiều release, peak cycles và owner handoff. | Theo chu kỳ review. |

### 13.1. Viết acceptance criteria theo dạng có thể quan sát

Mẫu:

> Khi **[điều kiện test]**, hệ thống phải **[hành vi mong muốn]** trong **[scope/giới hạn]**, và **[side effect/risk]** không vượt **[guard]**. Bằng chứng là **[test/metric/game day]** được xác nhận bởi **[verifier]**.

Ví dụ:

> Khi payment provider trả 429 hoặc timeout, service không gửi quá 3 attempts cho một logical operation trong deadline 8 giây; cùng idempotency key được giữ xuyên attempts; outbound concurrency không vượt budget; logical payment outcome chuyển sang pending/unknown khi chưa xác định. Integration test và game day phải chứng minh không có charge trùng và alert unknown outcome phát trong 2 phút.

### 13.2. Tránh tiêu chí không có ngưỡng hoặc phạm vi

Các câu “latency tốt hơn”, “alert nhanh hơn”, “không tái diễn”, “runbook dễ hiểu” chưa đủ. Cần:

- Ngưỡng/target hoặc cách đánh giá định tính có rubric.
- Scope service, route, cohort, environment và workload.
- Mẫu số, sample count và time window.
- Người xác nhận.
- Cách xử lý nếu test không đạt.

Không tự đặt một ngưỡng production chỉ để ticket có số. Ngưỡng cần theo SLO, contract, baseline hoặc capacity test được phê duyệt.

## 14. Đo hiệu quả: leading indicators và lagging indicators

Một action item không nên được đánh giá chỉ bằng số sự cố tái diễn, vì sự cố hiếm có thể chưa xuất hiện trong nhiều tháng. Kết hợp **leading indicators** (guard đang hoạt động) và **lagging indicators** (hậu quả thực tế).

| Lớp | Leading indicators | Lagging indicators |
|---|---|---|
| **Prevention** | Tỷ lệ deploy có canary; config validation pass; retry budget coverage; tests cho invariants. | Recurrence rate; change-induced incident rate; duplicate/missing transactions. |
| **Mitigation** | Bulkhead coverage; bounded queue; failover readiness; feature fallback được thử. | Blast radius; số user/transaction bị ảnh hưởng; duration; data loss/duplicate. |
| **Detection** | SLI coverage; alert test pass; synthetic coverage; telemetry availability. | MTTD; time-to-triage; time-to-diagnosis; incident duration. |
| **Recovery** | Reconciliation automation; recovery evidence pack completeness; game day pass. | Time to user recovery; overdue pending; post-incident backlog. |
| **Operational learning** | Action item age/owner coverage; runbook exercise completion. | Repeated findings; stale actions; unresolved residual risk. |

### 14.1. Recurrence rate

Một metric có thể theo dõi:

\[
\text{Recurrence rate}=
\frac{\text{Incidents cùng failure mechanism trong kỳ}}
{\text{Tổng incidents trong kỳ}}
\]

Nhưng cần định nghĩa “cùng failure mechanism” bằng taxonomy/root-cause tags đã được review. Không gộp mọi sự cố có cùng HTTP 500 thành một loại. Với số lượng sự cố ít, báo **count và confidence/context**, không diễn giải tỷ lệ dao động nhỏ như xu hướng chắc chắn.

### 14.2. MTTD và time-to-diagnosis

\[
\text{MTTD}=\text{Detected time}-\text{Impact start}
\]

\[
\text{Time to diagnosis}=\text{Diagnosis confirmed}-\text{Detected time}
\]

MTTD chỉ có ý nghĩa nếu impact start được ước lượng nhất quán và nguồn telemetry đủ coverage. Detection tốt có thể giảm MTTD nhưng không nhất thiết giảm time-to-diagnosis nếu alert không định vị được bottleneck. Theo dõi riêng **signal quality, false positives, false negatives và no-data**.

### 14.3. Blast radius và impact duration

Đo theo:

- Số tenants/regions/routes/users bị ảnh hưởng.
- Logical operations failed/late/unknown.
- Số dịch vụ phụ thuộc bị lan tác động.
- Thời gian từ first impact đến impact end.
- Số operations cần reconciliation.

Một hành động mitigation có thể không làm giảm số incidents nhưng giảm **số người dùng và thời gian ảnh hưởng**. Đó vẫn là cải tiến có giá trị.

### 14.4. Không tối ưu một metric làm xấu metric khác

Ví dụ:

- Tăng alert threshold có thể giảm false positives nhưng tăng false negatives/MTTD.
- Rate limit mạnh có thể giảm latency của accepted requests nhưng tăng rejected demand.
- Stale fallback có thể giảm p95 nhưng làm freshness/correctness xấu.
- Thêm replicas có thể giảm CPU per pod nhưng tăng DB contention.

Mỗi effectiveness review phải xem **trade-offs và guardrails**, không thưởng một chỉ số đơn lẻ.

## 15. Workflow quản lý action items từ postmortem tới đóng

~~~mermaid
flowchart TD
    A["Postmortem findings"] --> B["Risk statement + evidence"]
    B --> C["Deduplicate / link existing work"]
    C --> D["Classify objective and control layer"]
    D --> E["Prioritize by residual risk"]
    E --> F["Assign owner, due date, dependencies"]
    F --> G["Define acceptance + effectiveness"]
    G --> H["Implement / review / test"]
    H --> I["Deploy with change safety"]
    I --> J["Verify in production or controlled exercise"]
    J --> K{"Evidence meets criteria?"}
    K -->|"No"| L["Rework / escalate / accept residual risk formally"]
    L --> G
    K -->|"Yes"| M["Close with evidence"]
    M --> N["Review sustained effectiveness"]
~~~

### 15.1. Trạng thái action item

Một workflow có thể gồm:

| Trạng thái | Ý nghĩa | Điều kiện chuyển |
|---|---|---|
| **Proposed** | Finding đã chuyển thành đề xuất. | Có risk statement và evidence ban đầu. |
| **Triaged** | Đã phân loại objective, scope và priority. | Có risk owner/priority. |
| **Planned** | Có owner, deadline, dependencies và acceptance. | Được đưa vào capacity plan. |
| **In progress** | Đang thực hiện. | Có progress và blockers được cập nhật. |
| **Implemented** | Thay đổi đã được triển khai. | Có implementation evidence. |
| **Verifying** | Đang test/evaluate effectiveness. | Có test/game day/production observation. |
| **Done** | Acceptance và required verification đạt. | Verifier xác nhận và evidence được lưu. |
| **Accepted risk** | Không xử lý hiện tại theo quyết định có thẩm quyền. | Có rationale, approver và review/expiry. |
| **Cancelled/merged** | Không còn cần riêng hoặc được thay thế. | Link tới action khác và lý do. |

Không chuyển **Implemented → Done** chỉ vì PR đã merge. Nếu action là tăng detection, cần chứng minh alert phát đúng và route tới owner. Nếu action là mitigation, cần diễn tập hoặc controlled test cho thấy blast radius được giới hạn.

### 15.2. Deduplicate nhưng không làm mất nguồn gốc

Nhiều postmortems có thể tạo cùng một action: thêm overdue-payment alert. Có thể gộp thành một epic/task chung, nhưng giữ links tới **mọi incident/finding** để biết phạm vi và risk rationale. Nếu task chung bị hoãn, các incident owners vẫn nhìn thấy residual risk.

### 15.3. Dependency và blockers

Ghi rõ khi action phụ thuộc:

- Data migration hoặc schema compatibility.
- Vendor feature/contract.
- Security/legal/product approval.
- Platform capacity hoặc release window.
- Instrumentation/telemetry rollout.
- Team khác phải thay đổi API/contract.

Blocker phải có **owner và next review**, không chỉ một nhãn “blocked”. Nếu delay làm rủi ro tăng, escalates hoặc dùng interim mitigation đã duyệt.

## 16. Quản lý backlog và tránh action item quá hạn

### 16.1. Review cadence

Một nhịp quản lý thực tế:

- **Ngay sau postmortem:** xác nhận findings, risk statements và immediate containment.
- **Hàng tuần:** review urgent actions, blockers, overdue items và residual risk.
- **Hàng tháng:** review systemic improvements, recurrence, effectiveness metrics và capacity.
- **Theo quý hoặc sau major change:** đánh giá control vẫn hoạt động, owner còn phù hợp, runbook/game day còn hiệu lực.

Cadence phải phù hợp tổ chức; quan trọng là action items **không biến mất sau buổi postmortem**.

### 16.2. Không dùng số lượng ticket đóng làm KPI chất lượng

Nếu chỉ đo “90% action items closed”, đội có thể chọn việc dễ, viết lại tài liệu và bỏ qua rủi ro kiến trúc lớn. Kết hợp:

- Risk-weighted overdue actions.
- Tỷ lệ action có owner và acceptance criteria.
- Số action được verify effectiveness.
- Recurrence và blast-radius trends.
- Accepted risks hết hạn chưa review.
- Action items bị reopen hoặc failed acceptance.

### 16.3. Chia nhỏ action lớn

Một action “tái kiến trúc toàn bộ payment system” khó theo dõi. Có thể chia:

1. **Containment:** retry budget và outbound cap.
2. **Detection:** unknown outcome SLI/alert.
3. **Data safety:** reconciliation/idempotency coverage.
4. **Architecture:** payment state machine và isolation.
5. **Validation:** game day provider timeout/partial failure.

Giữ một parent risk/epic để đảm bảo các phần phối hợp và không coi containment tạm thời là giải pháp gốc.

## 17. Thiết kế prevention/mitigation/detection theo từng failure mechanism

### 17.1. Retry storm / dependency overload

| Lớp | Hành động gợi ý | Cách kiểm chứng |
|---|---|---|
| **Prevention** | Retry classification, end-to-end deadline, budget, exponential backoff/jitter, idempotency. | Test 429/timeout/partial commit; attempts/logical op không vượt budget. |
| **Mitigation** | Bulkhead, outbound concurrency cap, circuit breaker, admission và degraded fallback. | Game day provider chậm; core flow giữ SLO, provider calls bị giới hạn. |
| **Detection** | Attempts/logical operation, provider p95/429, unknown outcomes, pool pending, user journey SLI. | Inject latency; alert đúng owner trước khi blast radius lớn. |

### 17.2. Database saturation / lock contention

| Lớp | Hành động gợi ý | Cách kiểm chứng |
|---|---|---|
| **Prevention** | Query/index/transaction fixes, schema migration checks, load test workload mix. | Benchmark với dữ liệu đại diện, query p95/locks và correctness đạt guard. |
| **Mitigation** | DB connection budget, per-workload pool, priority, pause batch, shed expensive reads. | Inject lock contention; checkout giữ capacity và backlog phụ được quản lý. |
| **Detection** | Pool wait, lock wait, oldest transaction, logical completion/deadline, DB saturation. | Game day phát hiện đúng DB bottleneck dù app CPU thấp. |

### 17.3. Cache stampede / hot shard

| Lớp | Hành động gợi ý | Cách kiểm chứng |
|---|---|---|
| **Prevention** | TTL jitter trong freshness contract, key canonicalization, invalidation/version guard. | Test synchronized expiry và invalidate race. |
| **Mitigation** | Single-flight, origin budget, bounded stale, hot-key isolation, targeted warm-up. | Một hot key burst không tạo duplicate origin calls vượt budget. |
| **Detection** | Per-layer hit/miss/bypass, origin fetch/miss, per-shard ops, eviction, user latency. | Inject hot shard; alert không bị aggregate che. |

### 17.4. Queue backlog / worker starvation

| Lớp | Hành động gợi ý | Cách kiểm chứng |
|---|---|---|
| **Prevention** | Idempotent jobs, bounded work, fair scheduling, dependency-aware autoscaling. | Load test producer/worker mismatch và duplicate delivery. |
| **Mitigation** | Backpressure, queue bound, priority classes, pause low-priority jobs. | Burst vượt capacity; oldest age có guard và core queue vẫn tiến triển. |
| **Detection** | Queue age, accepted/completed/rejected, DLQ, deadline misses, worker wait states. | Inject stuck worker; alert trước khi deadline critical bị vượt. |

### 17.5. Deployment/config regression

| Lớp | Hành động gợi ý | Cách kiểm chứng |
|---|---|---|
| **Prevention** | Contract/compatibility tests, config validation, safe defaults, progressive delivery. | Invalid config bị chặn; canary không lan toàn bộ. |
| **Mitigation** | Automated rollback, feature flags, traffic shift và rollback playbook. | Inject regression ở canary; rollback trong guard. |
| **Detection** | Change markers, canary cohort SLI, error/latency/business outcomes. | Alert gắn đúng release và route. |

### 17.6. Data corruption / duplicate / unknown outcome

| Lớp | Hành động gợi ý | Cách kiểm chứng |
|---|---|---|
| **Prevention** | Idempotency, transaction boundaries, version/CAS, schema validation. | Fault injection giữa commit và response; không tạo duplicate. |
| **Mitigation** | Quarantine, reconciliation queue, compensating workflow, manual review có kiểm soát. | Unknown outcomes được quản lý, không mất audit. |
| **Detection** | Ledger mismatch, duplicate side effects, overdue pending, freshness/access violations. | Inject missing callback/duplicate event; alert và reconciliation phát hiện. |

Các bảng này là điểm bắt đầu. Mỗi service cần mapping tới **failure modes thực tế, data contract và dependency topology**, không copy nguyên một checklist mà không xác minh.

## 18. PromQL minh họa để theo dõi effectiveness

Các metric dưới đây là tên giả định. Cần xác minh instrumentation, labels, counter semantics, sampling và denominator trước khi dùng.

### 18.1. Recurrence và incident outcomes

~~~promql
# Sự cố theo mechanism và severity:
sum by (failure_mechanism, severity) (
  increase(incidents_declared_total[30d])
)

# User-impacting logical operations:
sum by (service, journey) (
  increase(logical_operations_user_impact_total[30d])
)

# Thời gian phát hiện trung bình theo incident (nếu histogram được instrument):
histogram_quantile(
  0.50,
  sum by (le, service) (
    rate(incident_detection_delay_seconds_bucket[30d])
  )
)
~~~

Không dùng label tự do như incident title hoặc raw customer name. failure_mechanism phải là taxonomy có quản trị, nếu không dữ liệu recurrence bị phân mảnh thành nhiều tên khác nhau.

### 18.2. Action backlog và verification

~~~promql
# Action items quá hạn theo objective:
sum by (objective, priority, owner_team) (
  action_items_overdue
)

# Action items đã implemented nhưng chưa verify:
sum by (objective, service) (
  action_items{state="verifying"}
)

# Tỷ lệ action items có acceptance evidence:
sum by (objective) (
  action_items{acceptance_evidence="present"}
)
/
clamp_min(
  sum by (objective) (
    action_items{state=~"implemented|verifying|done"}
  ),
  0.000001
)
~~~

Các series này có thể đến từ issue tracker export hoặc reporting pipeline. Không gắn owner cá nhân vào labels có cardinality cao nếu không cần; dashboard tổ chức có thể aggregate theo team và link tới hệ thống quản lý công việc.

### 18.3. Detection coverage và no-data

~~~promql
# Synthetic journey probes thành công theo vùng:
sum by (journey, region) (
  rate(synthetic_journey_checks_total{outcome="success"}[5m])
)

# Tổng số probe outcomes:
sum by (journey, region) (
  rate(synthetic_journey_checks_total[5m])
)

# Telemetry ingestion lag:
max by (collector, region) (
  telemetry_ingestion_lag_seconds
)
~~~

Một vùng không có probe samples phải là **unknown/no-data**, không tự thành 100% success. Cần alert riêng cho probe schedule/collector failure.

### 18.4. Mitigation effectiveness

~~~promql
# Logical attempts trung bình trên mỗi operation, nếu counter cùng scope:
sum by (service, dependency) (
  rate(dependency_attempts_total[5m])
)
/
clamp_min(
  sum by (service, dependency) (
    rate(logical_dependency_operations_total[5m])
  ),
  0.000001
)

# Rejected demand:
sum by (service, reason, priority) (
  rate(admission_rejections_total[5m])
)

# User-visible on-time outcomes:
sum by (service, journey) (
  rate(user_journey_on_time_success_total[5m])
)
~~~

Attempts/operation ratio chỉ có ý nghĩa nếu hai counters cùng dependency, cùng cohort và mỗi logical operation được đếm đúng một lần. Theo dõi cùng **goodput, rejected demand và deadline misses** để không kết luận một mitigation tốt chỉ vì giảm attempts.

## 19. SQL phân tích backlog cải tiến và recurrence

Các truy vấn dưới đây dùng cú pháp PostgreSQL và **schema giả định**. Chúng minh họa cách phân tích action items và incident findings; cần map sang issue tracker/data warehouse thực tế, phân quyền và taxonomy đã được quản trị.

Giả sử:

- improvement_actions: action_id, incident_id, finding_id, title, objective, control_layer, priority, state, owner_team, created_at, due_at, completed_at, verified_at, accepted_risk_until.
- incident_findings: finding_id, incident_id, failure_mechanism, impact_class, region, recurrence_group.
- incidents: incident_id, declared_at, impact_start_at, impact_end_at, service, severity, status.

### 19.1. Action items quá hạn theo objective và priority

~~~sql
SELECT
    objective,
    priority,
    owner_team,
    COUNT(*) AS overdue_actions,
    MIN(due_at) AS oldest_due_at,
    MAX(CURRENT_DATE - due_at::date) AS max_days_overdue
FROM improvement_actions
WHERE state NOT IN ('done', 'cancelled', 'merged', 'accepted_risk')
  AND due_at < CURRENT_TIMESTAMP
GROUP BY objective, priority, owner_team
ORDER BY
    CASE priority
      WHEN 'critical' THEN 1
      WHEN 'high' THEN 2
      WHEN 'medium' THEN 3
      ELSE 4
    END,
    max_days_overdue DESC;
~~~

Truy vấn cần quy định timezone, due date semantics và cách xử lý trạng thái blocked. Action blocked không tự biến mất khỏi overdue report; cần hiển thị blocker và owner riêng.

### 19.2. Tỷ lệ action được verify theo objective

~~~sql
SELECT
    objective,
    COUNT(*) FILTER (
      WHERE state IN ('implemented', 'verifying', 'done')
    ) AS implemented_or_later,
    COUNT(*) FILTER (
      WHERE state = 'done'
        AND verified_at IS NOT NULL
    ) AS verified_done,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE state = 'done'
          AND verified_at IS NOT NULL
      )
      / NULLIF(
          COUNT(*) FILTER (
            WHERE state IN ('implemented', 'verifying', 'done')
          ),
          0
        ),
      1
    ) AS verified_pct
FROM improvement_actions
GROUP BY objective
ORDER BY objective;
~~~

Đây là **tỷ lệ trong tập action đã implemented trở đi**, không phải tỷ lệ mọi action được đề xuất. Một action có verified_at vẫn cần evidence link và acceptance result; timestamp đơn lẻ không chứng minh hiệu quả.

### 19.3. Recurrence theo failure mechanism

~~~sql
SELECT
    f.failure_mechanism,
    COUNT(DISTINCT i.incident_id) AS incident_count,
    COUNT(DISTINCT f.recurrence_group) AS recurrence_groups,
    MIN(i.impact_start_at) AS first_impact_in_period,
    MAX(i.impact_start_at) AS latest_impact_in_period,
    COUNT(DISTINCT i.incident_id) FILTER (
      WHERE i.severity IN ('SEV1', 'SEV2')
    ) AS high_severity_incidents
FROM incidents i
JOIN incident_findings f
  ON f.incident_id = i.incident_id
WHERE i.impact_start_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
  AND i.impact_start_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
GROUP BY f.failure_mechanism
ORDER BY high_severity_incidents DESC, incident_count DESC;
~~~

Recurrence chỉ có ý nghĩa khi taxonomy nhất quán và finding được review. Một incident có nhiều findings có thể xuất hiện trong nhiều nhóm; không cộng các dòng mechanism rồi gọi đó là số incident duy nhất toàn module.

### 19.4. Accepted risks sắp hết hạn

~~~sql
SELECT
    action_id,
    title,
    objective,
    priority,
    owner_team,
    accepted_risk_until
FROM improvement_actions
WHERE state = 'accepted_risk'
  AND accepted_risk_until IS NOT NULL
  AND accepted_risk_until <= CURRENT_TIMESTAMP + INTERVAL '30 days'
ORDER BY accepted_risk_until;
~~~

Accepted risk không có expiry/review date cần được đưa vào review, không để tồn tại vô thời hạn vì không còn ai theo dõi.

## 20. Mẫu action register có cấu trúc

Một action register giúp nối **finding → risk → objective → implementation → verification → effectiveness**.

~~~yaml
action_id: ACT-PAY-042
title: 'Giới hạn retry payment theo deadline và logical operation'
source:
  incident_id: INC-PAY-184
  finding_id: FIND-07
  evidence:
    - 'Provider timeout làm attempts tăng 4.2 lần trên mỗi logical operation'
    - 'Unknown payment outcomes tăng ở region-a'
risk:
  statement: >-
    Khi provider chậm, nhiều lớp retry có thể khuếch đại calls,
    chiếm connection pool và tạo giao dịch không xác định.
  failure_mechanism: dependency_retry_amplification
  residual_impact: 'Checkout timeout, pending payment và duplicate risk'
classification:
  primary_objective: prevention
  secondary_objectives:
    - mitigation
    - detection
  control_layer:
    - application
    - dependency
    - observability
priority: high
owner:
  accountable: 'Payment service owner'
  contributors:
    - 'API platform'
    - 'SRE'
  verifier: 'Reliability lead'
approval:
  business: 'Payment product owner'
  security_data: 'Data owner khi thay đổi state/retention'
due_at: '2026-12-15'
dependencies:
  - 'Provider error classification contract'
  - 'Logical operation idempotency support'
acceptance:
  - 'Retry chỉ áp dụng lỗi transient đã phân loại'
  - 'Attempts và elapsed retry time không vượt budget'
  - 'Idempotency reference ổn định qua attempts'
  - 'Unknown outcome có state và reconciliation path'
effectiveness:
  - 'Game day provider timeout/429 không tạo retry amplification ngoài budget'
  - 'Không phát sinh duplicate payment effect'
  - 'Unknown outcomes được phát hiện trong ngưỡng đã duyệt'
rollback:
  - 'Feature/config có thể tắt theo scope nếu error classification sai'
state: planned
evidence_links:
  implementation: ''
  tests: ''
  game_day: ''
  production_review: ''
review_at: '2027-01-15'
~~~

Đây là mẫu quản lý công việc, không phải file cấu hình runtime. Không lưu secret, payment token hoặc dữ liệu khách hàng trong action register. Evidence links cần trỏ tới hệ thống có phân quyền; giữ retention phù hợp.

## 21. Case study: phân loại hành động sau sự cố retry storm

### 21.1. Bối cảnh và evidence

Một payment provider chậm trong 12 phút. Service và gateway cùng retry; một số lỗi 429 bị coi là transient có thể retry ngay. Payment API latency tăng, outbound connection pool cạn, checkout on-time success giảm. Một phần giao dịch đã capture nhưng response timeout; người dùng không biết trạng thái cuối.

**Tác động giả định:**

| Tín hiệu | Baseline | Trong incident |
|---|---:|---:|
| Logical payment operations/s | 250 | 270 |
| Provider attempts/s | 260 | 1.080 |
| Attempts/logical operation | ~1,04 | ~4,0 |
| Checkout on-time success | 99,7% | 82% |
| Unknown payment outcomes | 3 | 640 |
| Outbound pool pending | 2 | 180 |
| MTTD từ user impact | — | 6 phút |
| Time to diagnosis từ detection | — | 14 phút |

Số liệu là **minh họa**; các counters phải cùng scope và logical operations được đếm một lần. Attempts tăng 4 lần là bằng chứng retry amplification, không tự chứng minh provider là nguyên nhân gốc duy nhất.

### 21.2. Findings

1. Client, gateway và worker có retry policy riêng, không có end-to-end budget.
2. HTTP 429 được retry ngay, bỏ qua Retry-After.
3. Payment calls không có bulkhead riêng với recommendation/other dependencies.
4. Timeout sau capture không có state inquiry tự động theo stable reference.
5. Dashboard nhìn HTTP error rate và CPU, thiếu attempts/logical operation và unknown payment outcomes.
6. Synthetic probe chỉ gọi health endpoint, không thử payment journey sandbox.

### 21.3. Action register phân theo ba mục tiêu

| Finding | Prevention | Mitigation | Detection |
|---|---|---|---|
| Retry nhiều lớp, không budget. | Một retry policy theo logical deadline, transient classification, jitter và idempotency. | Outbound concurrency cap và retry budget guard. | Attempts/logical operation và provider 429 alert. |
| 429 retry ngay. | Tuân thủ Retry-After, backoff và jitter. | Circuit breaker/rate limiter theo provider quota. | Alert 429 rate, Retry-After compliance và retry burst. |
| Payment dùng chung pool. | Thiết kế dependency isolation. | Bulkhead riêng và admission control. | Pool pending theo dependency và checkout SLI. |
| Unknown outcome không được quản lý. | Stable operation/reference và idempotent state machine. | Reconciliation queue, status inquiry, quarantine. | Overdue unknown outcome alert và ledger mismatch. |
| Dashboard thiếu business impact. | Chuẩn hóa logical operation events. | Recovery evidence pack cho payment journey. | On-time success, pending age, RUM/synthetic payment flow. |
| Synthetic chỉ health endpoint. | Thiết kế test contract cho payment sandbox. | Canary transaction giới hạn trong sandbox. | Probe failure theo region và journey. |

### 21.4. Ưu tiên theo thời gian giảm rủi ro

| Giai đoạn | Hành động | Lý do |
|---|---|---|
| **Ngay lập tức** | Tôn trọng 429/Retry-After, giới hạn outbound attempts và thêm runbook unknown outcome. | Giảm retry amplification và hướng dẫn người trực an toàn. |
| **Ngắn hạn** | Alert attempts/logical op, pool pending và overdue unknown outcomes. | Rút ngắn detection/triage. |
| **Ngắn hạn** | Payment bulkhead và concurrency budget. | Cô lập provider failure khỏi checkout workers khác. |
| **Trung hạn** | Idempotent payment state machine và automated reconciliation. | Ngăn duplicate/missing và quản lý trạng thái sau timeout. |
| **Trung hạn** | End-to-end retry/deadline contract qua client/gateway/worker. | Loại bỏ policy xung đột. |
| **Dài hạn** | Capacity/failure testing với provider quota, partial response và regional failover. | Xác minh resilience trong workload thực tế. |

### 21.5. Acceptance và effectiveness

- Integration test mô phỏng **429, timeout trước commit, timeout sau capture và duplicate callback**.
- Mỗi logical operation không vượt retry budget đã duyệt; idempotency reference không đổi.
- Provider calls bị giới hạn trong concurrency/rate budget.
- Unknown outcome có state, owner, deadline và reconciliation.
- Synthetic sandbox journey chạy theo region/route được chọn, không tạo charge thật.
- Game day chứng minh checkout vẫn có thể xác định trạng thái; dashboard phát hiện attempts amplification và unknown outcomes.
- Sau rollout, review nhiều peak cycles; không có duplicate effect, unknown overdue hoặc regression SLO ngoài guard.

Không đóng action chỉ vì retry code đã merge. Cần **test partial failures, game day và production evidence** để xác nhận cả prevention, mitigation và detection.

## 22. Xây roadmap cải tiến theo lớp thời gian

Một roadmap có thể chia thành ba chân trời:

| Chân trời | Mục tiêu | Loại hành động | Ví dụ |
|---|---|---|---|
| **0–7 ngày: Contain** | Giảm exposure hiện tại, tăng khả năng ứng phó. | Mitigation + detection quick wins. | Retry cap, alert unknown outcome, safe runbook, pause batch trong peak theo policy. |
| **1–6 tuần: Harden** | Sửa weakness đã xác minh và nâng guard. | Prevention + mitigation. | Idempotency, bulkhead, bounded queue, config validation, canary. |
| **1–3 tháng hoặc hơn: Systemic** | Thay đổi kiến trúc/quy trình bền vững. | Prevention + sustained detection. | State machine, dependency isolation, SLI platform, automated reconciliation, capacity model. |

Thời gian là **ví dụ lập kế hoạch**, không phải deadline cố định. Một rủi ro safety/security có thể cần immediate action; một migration phức tạp cần milestones và interim controls.

### 22.1. Dependency-aware roadmap

Nếu một action cần nhiều nhóm:

1. Chốt risk owner và sponsor.
2. Chia milestone theo dependency có thể hoàn thành độc lập.
3. Ghi interim mitigation trong thời gian chờ.
4. Định nghĩa contract/API/schema tương thích.
5. Đặt review checkpoint và điều kiện escalate.
6. Xác minh toàn bộ flow sau khi tích hợp.

### 22.2. Roadmap không phải danh sách dự án tách rời

Nối mỗi initiative về **failure mechanism và incident evidence**. Nếu dự án không giảm risk được chỉ ra, cần xem lại scope. Một platform upgrade có thể có giá trị chung, nhưng phải chứng minh nó cải thiện failure mode nào và cách đo ra sao.

## 23. Review hiệu lực của controls sau khi đã đóng action

Một action item có thể đạt acceptance lúc triển khai nhưng mất hiệu lực về sau:

- Alert bị đổi label hoặc threshold sau refactor.
- Runbook trỏ tới dashboard đã bị xóa.
- Feature flag mới thay thế guard cũ.
- Owner/team thay đổi và không ai review accepted risk.
- Traffic mix thay đổi khiến capacity assumption không còn đúng.
- Một dependency mới tạo propagation path khác.

Vì vậy cần phân biệt **đóng action** và **duy trì control**.

### 23.1. Control review

Theo chu kỳ hoặc sau major change, hỏi:

1. Control có còn tồn tại và đang được bật ở đúng scope?
2. Có telemetry cho biết control hoạt động không?
3. Có bypass path hoặc configuration drift?
4. Có false positive/false negative hoặc tác động phụ mới?
5. Owner và escalation route còn đúng?
6. Runbook/test có khớp implementation hiện tại?
7. Game day gần nhất có kiểm chứng đúng failure mechanism?
8. Residual risk có thay đổi vì traffic, dependency hoặc business criticality?

### 23.2. Control inventory

Một service có thể duy trì bảng kiểm soát:

| Control | Mục tiêu | Owner | Evidence | Review cadence |
|---|---|---|---|---|
| Payment retry budget | Prevention | Payment owner | Integration tests, attempts/op metric | Sau mỗi thay đổi retry/client |
| Payment bulkhead | Mitigation | Platform owner | Concurrency dashboard, fault test | Hàng quý/major config |
| Unknown payment alert | Detection | On-call/observability | Alert test và reconciliation lag | Hàng tháng |
| Recovery runbook | Operational readiness | Incident program owner | Game day/incident review | Sau incident và mỗi quý |
| Payment reconciliation | Data safety/recovery | Data owner | Ledger audit và exception report | Theo settlement cycle |

### 23.3. Drift detection

Một control nên có thể kiểm tra tự động khi phù hợp:

- Config retry attempts không vượt policy.
- Pool/concurrency limits không vượt dependency budget.
- Required alerts có tồn tại và route tới đúng receiver.
- Synthetic schedules không bị disable ngoài thời hạn.
- Feature flags degraded mode có expiry.
- Accepted risk chưa quá review date.

Đừng tạo một hệ thống inventory phức tạp hơn controls mà không có owner. Bắt đầu từ controls quan trọng nhất với rủi ro cao.

## 24. Game day: kiểm chứng cả ba lớp cải tiến

Một game day tốt không chỉ tạo lỗi rồi xem alert có phát. Nó kiểm tra **prevention có chặn điều kiện nguy hiểm, mitigation có giới hạn impact, detection có phát hiện đúng và người vận hành có thực hiện được**.

### 24.1. Kịch bản theo mục tiêu

| Failure mechanism | Prevention test | Mitigation test | Detection test |
|---|---|---|---|
| **Retry storm** | Test config/client không vượt retry budget. | Inject provider latency/429, đo outbound cap và bulkhead. | Alert attempts/logical operation, unknown outcomes và user SLI. |
| **DB saturation** | Kiểm tra query plan, transaction và load profile. | Inject lock/pool pressure, pause batch và giữ core flow. | DB pool/lock alert và on-time logical completion. |
| **Cache stampede** | Test TTL jitter, key/version validation. | Inject hot-key expiry, đo single-flight/origin budget. | Per-shard ops, origin fetch/miss và user latency. |
| **Queue backlog** | Kiểm tra bounded queue, idempotent job. | Tăng producer rate, test backpressure/priority. | Oldest age, overdue jobs, DLQ và completion SLI. |
| **Bad deployment** | Contract/config validation trước rollout. | Inject regression vào canary, rollback có giới hạn. | Canary cohort SLI và change correlation. |
| **Data inconsistency** | Test transaction/idempotency/version guard. | Quarantine/reconciliation/compensation. | Ledger mismatch và unknown outcome alert. |

### 24.2. Quy trình game day

1. Chọn incident/failure mechanism và xác định scope sandbox/canary.
2. Ghi baseline user SLI, dependency health, capacity và data invariants.
3. Xác nhận người tham gia, quyền dừng, rollback và giới hạn blast radius.
4. Kiểm tra prevention guard trước khi inject fault.
5. Inject một fault có kiểm soát, ghi event time và expected signal.
6. Quan sát detection: alert nào phát, bao lâu, có đúng owner và runbook?
7. Quan sát mitigation: blast radius, rejected/deferred demand, core flow và data correctness.
8. Thực hiện recovery, kiểm tra reconciliation và restore.
9. Thu thập evidence, ghi false assumptions và action items mới.
10. Review lại acceptance/effectiveness; không coi game day pass là bằng chứng mọi production conditions đều an toàn.

### 24.3. Tiêu chí thành công

- Failure injection không vượt scope và có thể dừng/rollback.
- Prevention test chặn được cấu hình hoặc hành vi nguy hiểm đã chọn.
- Mitigation giới hạn được resource/user/data impact theo guard.
- Detection phát đúng tín hiệu, đúng owner, đúng thời gian mục tiêu.
- Runbook có thể thực hiện được trong thời gian diễn tập.
- Người tham gia phân biệt trigger, contributing conditions và downstream symptoms.
- Evidence được lưu và action items mới có owner/priority/acceptance.

## 25. Runbook phân loại và quản lý hành động sau incident

~~~text
1. CAPTURE FINDING
   Ghi evidence, timeline, impact, trigger và contributing conditions.

2. WRITE RISK STATEMENT
   Điều kiện nào có thể dẫn tới failure/propagation/user impact?

3. CLASSIFY PRIMARY OBJECTIVE
   PREVENTION: giảm likelihood / loại bỏ weakness.
   MITIGATION: giới hạn blast radius / hậu quả.
   DETECTION: rút ngắn nhận biết / định vị.

4. MAP CONTROL LAYER
   Product, architecture, code, config, deployment,
   observability, operations, capability.

5. DESIGN ACTION
   Viết thay đổi cụ thể, scope, risk link và secondary benefit.

6. PRIORITIZE
   Impact, likelihood, exposure, recurrence, risk reduction,
   confidence, cost và time-to-benefit.

7. ASSIGN
   Accountable owner, contributors, reviewer, approver,
   verifier, due date và dependencies.

8. DEFINE ACCEPTANCE
   Testable behavior, threshold, scope, sample/window,
   effectiveness measure và rollback.

9. IMPLEMENT
   Review, test, rollout an toàn, cập nhật runbook/telemetry.

10. VERIFY
    Test, game day hoặc production evidence; kiểm tra trade-offs.

11. CLOSE WITH EVIDENCE
    Link PR/test/dashboard/game day, verifier và residual risk.

12. REVIEW SUSTAINED CONTROL
    Owner, drift, recurrence, effectiveness và review date.
~~~

### Checklist cho người điều phối postmortem

- [ ] Finding có evidence và impact cụ thể?
- [ ] Trigger, contributing condition, latent weakness và propagation path đã tách?
- [ ] Action có primary objective: prevention, mitigation hoặc detection?
- [ ] Đã map tới control layer phù hợp?
- [ ] Action thay đổi cơ chế hệ thống, không chỉ yêu cầu cá nhân “chú ý hơn”?
- [ ] Có risk statement, scope và liên kết incident/finding?
- [ ] Priority dựa trên risk reduction, recurrence, confidence và time-to-benefit?
- [ ] Có một accountable owner, contributors, reviewer và verifier?
- [ ] Có due date, dependencies, blockers và next review?
- [ ] Acceptance criteria quan sát/kiểm thử được?
- [ ] Effectiveness measure có leading và lagging signals?
- [ ] Có kiểm tra tác động phụ và rollback?
- [ ] Game day/controlled test chứng minh control hoạt động?
- [ ] Evidence được lưu và action không đóng chỉ vì merge/deploy?
- [ ] Residual risk có approver, rationale và expiry/review date?

## 26. Sai lầm thường gặp khi cải tiến sau sự cố

| Sai lầm | Vì sao không đủ | Cách làm tốt hơn |
|---|---|---|
| **Chỉ thêm dashboard.** | Phát hiện tốt hơn nhưng nguyên nhân/impact path còn nguyên. | Phân loại cả prevention và mitigation. |
| **Chỉ sửa trigger.** | Contributing conditions vẫn có thể khuếch đại lỗi khác. | Sửa propagation path và latent weaknesses. |
| **Mọi action đều là “thêm alert”.** | Không giảm xác suất hay blast radius. | Đặt câu hỏi cho ba mục tiêu riêng. |
| **“On-call cần cẩn thận hơn.”** | Không có cơ chế, acceptance hoặc guard. | Cải thiện safe defaults, tooling, quyền và training có kiểm chứng. |
| **Đóng ticket khi PR merge.** | Chưa chứng minh runtime/operational effectiveness. | Verifying state, game day và production evidence. |
| **Ưu tiên việc dễ.** | Rủi ro lớn có thể bị trì hoãn. | Risk-weighted prioritization và residual risk review. |
| **Không có một accountable owner.** | Công việc bị chia nhỏ và không ai chịu trách nhiệm cuối. | Một owner, contributors rõ. |
| **Due date không có capacity.** | Action tồn đọng hoặc hoàn thành hình thức. | Gắn roadmap, sponsor và escalation. |
| **Accepted risk không có expiry.** | Rủi ro bị quên, không review khi điều kiện đổi. | Approver, rationale, review/expiry date. |
| **Chỉ đo recurrence.** | Sự cố hiếm nên chưa xuất hiện không chứng minh guard tốt. | Leading indicators + lagging outcomes + game day. |
| **Tối ưu MTTD bằng alert quá nhạy.** | False positives và alert fatigue tăng. | Signal quality, precision/coverage và actionability. |
| **Gộp mọi HTTP 500 thành một root cause.** | Taxonomy mất ý nghĩa, recurrence sai. | Failure mechanism có review và evidence. |
| **Game day không có rollback.** | Thử nghiệm có thể tạo impact thật và khó dừng. | Scope, abort conditions, owner, safe environment. |
| **Mitigation tạm thời thành vĩnh viễn.** | Residual risk không còn được nhìn thấy. | Parent risk, expiry và systemic roadmap. |
| **Chỉ đếm số action items đóng.** | Khuyến khích đóng việc dễ, không đo risk reduction. | Đo verified effectiveness và recurrence/blast radius. |

## 27. Bài tập tự kiểm tra và đáp án

### Bài 1 — Phân loại alert

Sau incident, đội thêm alert khi payment provider p95 vượt ngưỡng. Đây là prevention, mitigation hay detection?

**Đáp án:** **Detection** là mục tiêu chính. Alert không tự ngăn provider chậm hoặc giới hạn impact; cần thêm retry budget/bulkhead nếu muốn có prevention/mitigation.

### Bài 2 — Circuit breaker

Đội thêm circuit breaker để ngừng gọi dependency đang lỗi. Hành động thuộc lớp nào?

**Đáp án:** **Mitigation**, vì nó cắt calls và giới hạn propagation khi dependency lỗi. Contract tests/config validation có thể là prevention bổ sung.

### Bài 3 — Sửa query regression

Sau incident DB saturation, đội tối ưu query giữ transaction lâu. Phân loại?

**Đáp án:** **Prevention** là chính, vì giảm điều kiện gây saturation; có thể đồng thời tăng capacity headroom.

### Bài 4 — Synthetic checkout

Đội tạo synthetic checkout sandbox theo từng region để kiểm tra user journey. Mục tiêu chính?

**Đáp án:** **Detection** và recovery verification. Nó phát hiện hành trình lỗi, nhưng không tự ngăn sự cố.

### Bài 5 — Một finding, ba hành động

Provider timeout tạo retry storm. Hãy nêu một hành động cho mỗi lớp.

**Đáp án mẫu:** Prevention: retry budget/deadline/idempotency; Mitigation: outbound concurrency cap/bulkhead; Detection: attempts per logical operation, provider 429 và unknown-outcome alert.

### Bài 6 — Hành động mơ hồ

Action “cải thiện monitoring” có đủ để đưa vào backlog không?

**Đáp án:** **Chưa.** Cần nêu signal, scope, denominator, threshold, owner, alert route, runbook và acceptance test.

### Bài 7 — Risk statement

Viết risk statement cho queue không giới hạn khi workers bị DB chậm.

**Đáp án mẫu:** Khi DB latency tăng, worker throughput giảm nhưng producer vẫn enqueue không giới hạn; backlog và memory tăng, công việc vượt deadline và dịch vụ có thể mất khả năng xử lý. Scope là queue X và các logical jobs phụ thuộc DB.

### Bài 8 — Owner

Action được giao cho “Platform team” nhưng không có người điều phối. Rủi ro quản lý là gì?

**Đáp án:** Không ai chịu trách nhiệm đầu-cuối, dependencies và deadline có thể bị bỏ quên. Gán một accountable owner, liệt kê contributors và verifier.

### Bài 9 — Acceptance hay effectiveness?

PR đã merge và unit tests pass. Action có thể đánh dấu Done không?

**Đáp án:** **Chưa nếu action yêu cầu operational/effectiveness verification.** Cần test tích hợp, rollout, game day hoặc production evidence theo acceptance.

### Bài 10 — Chọn ưu tiên

Một lỗi có likelihood thấp nhưng có thể làm mất dữ liệu thanh toán; một lỗi UI nhỏ xảy ra thường xuyên. Có nên ưu tiên lỗi UI vì recurrence cao?

**Đáp án:** Không chỉ dựa recurrence. Impact dữ liệu nghiêm trọng có thể cần priority cao theo risk policy dù likelihood thấp. Đánh giá cả severity, exposure và nghĩa vụ.

### Bài 11 — Risk score

Một nhóm gán risk score 80 và nhóm khác 40. Có thể kết luận rủi ro đầu gấp đôi?

**Đáp án:** **Không.** Score ordinal/ước lượng dùng để xếp tương đối theo thang nội bộ, không phải xác suất/thiệt hại chính xác nếu chưa có model định lượng hợp lệ.

### Bài 12 — Leading vs lagging

Tỷ lệ canary deployment tăng từ 20% lên 95%, nhưng change-induced incidents không giảm. Hai số liệu đại diện gì?

**Đáp án:** Canary coverage là **leading indicator**; incidents là **lagging indicator**. Cần kiểm tra canary signal/threshold/traffic representativeness và rollback behavior, không chỉ tỷ lệ bật canary.

### Bài 13 — MTTD

Alert phát nhanh hơn nhưng false positives tăng gấp 10 lần. Có thể kết luận detection đã tốt hơn không?

**Đáp án:** **Chưa.** Cần đánh giá precision, false negatives, alert fatigue, actionability và user impact; MTTD đơn lẻ không đủ.

### Bài 14 — Gộp findings

Ba postmortems đều đề xuất overdue-payment alert. Có thể gộp thành một action chung không?

**Đáp án:** **Có**, nếu giữ liên kết tới cả ba incident/findings, scope và residual risks. Owner chung phải theo dõi blocker và priority.

### Bài 15 — Accepted risk

Một action bị hoãn vô thời hạn vì thiếu capacity và được ghi “accepted risk”, không có approver hoặc ngày review. Hợp lệ không?

**Đáp án:** **Không đầy đủ.** Cần người có thẩm quyền, rationale, scope, controls hiện có và expiry/review date.

### Bài 16 — Mitigation có tác dụng phụ

Rate limit làm DB khỏe nhưng từ chối 50% checkout requests. Action mitigation có thành công không?

**Đáp án:** Có thể containment đã giảm DB impact, nhưng phải đánh giá rejected demand, fairness và business outcome. Không thể tuyên bố toàn bộ rủi ro đã được giải quyết.

### Bài 17 — Game day

Một game day chỉ xác nhận alert phát, không thử mitigation hoặc recovery. Đã kiểm chứng đủ ba lớp chưa?

**Đáp án:** **Chưa.** Detection được kiểm tra một phần; cần kiểm tra prevention guard và mitigation blast-radius/recovery behavior.

### Bài 18 — Recurrence

Trong quý không có incident cùng failure mechanism, nhưng chưa từng diễn tập guard mới. Có thể nói prevention hiệu quả tuyệt đối?

**Đáp án:** **Không.** Không tái diễn trong kỳ là lagging evidence hạn chế; cần leading indicators, test/game day và xem traffic exposure có đủ không.

### Bài 19 — Mục tiêu phụ

Canary rollout giúp phát hiện regression sớm và rollback trước khi lan rộng. Primary objective nên ghi thế nào?

**Đáp án mẫu:** Primary là prevention/change safety hoặc mitigation tùy risk statement; secondary là detection và blast-radius reduction. Ghi rõ tiêu chí cho từng lợi ích.

### Bài 20 — Đóng action

Action retry budget đã deploy, integration test pass, nhưng chưa có game day provider timeout và chưa đo attempts/logical operation. Có thể Done không?

**Đáp án:** Theo acceptance đã đặt, **chưa**. Chuyển Verifying, chạy game day/controlled test và xác nhận metric trong scope. Nếu không thể kiểm chứng, risk owner phải quyết định và ghi residual risk.

## 28. Kết luận

**Cải tiến sau sự cố cần được phân loại theo rủi ro mà nó làm thay đổi.** Prevention giảm xác suất trigger hoặc loại bỏ weakness; mitigation giới hạn blast radius và hậu quả; detection rút ngắn thời gian nhận biết, định vị và xác minh. Một postmortem tốt thường tạo ra nhiều hành động ở cả ba lớp, thay vì chỉ thêm alert hoặc viết lại tài liệu.

Để hành động có giá trị, hãy nối **evidence → finding → risk statement → objective → control layer → owner → acceptance → effectiveness**. Ưu tiên theo impact, likelihood, exposure, recurrence, confidence và time-to-risk-reduction. Giao một accountable owner, ghi dependency và residual risk, không đánh dấu Done chỉ vì code đã merge. Dùng leading indicators, lagging outcomes, game day và review định kỳ để biết controls có còn hiệu lực sau nhiều release.

Một chương trình cải tiến trưởng thành không hứa rằng sự cố sẽ không bao giờ xảy ra. Nó chứng minh rằng hệ thống **ít có khả năng lặp lại failure mechanism đã biết, có thể cô lập và giảm hậu quả khi lỗi xảy ra, và phát hiện sớm hơn với bằng chứng đáng tin cậy**. Đây là cách biến postmortem thành năng lực vận hành bền vững thay vì một danh sách ticket ngắn hạn.
