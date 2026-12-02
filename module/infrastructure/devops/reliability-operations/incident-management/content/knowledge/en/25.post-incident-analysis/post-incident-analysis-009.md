# Phân tích thất bại của các lớp phòng vệ và khả năng phục hồi

Một hệ thống có thể có nhiều lớp phòng vệ nhưng vẫn xảy ra sự cố nghiêm trọng. Alert đã được cấu hình, circuit breaker đã tồn tại, retry có giới hạn, dashboard có đủ biểu đồ và runbook đã được phê duyệt. Tuy nhiên, khi provider chậm, các lớp retry ở client, gateway và worker khuếch đại traffic; circuit breaker dùng chung pool nên không cô lập được checkout; alert chỉ nhìn CPU nên phát hiện muộn; runbook hướng dẫn retry thủ công trong khi payment outcome chưa xác định. Mỗi control đều có vẻ hợp lý khi xem riêng, nhưng toàn bộ hệ thống vẫn thất bại.

Phân tích sau sự cố cần trả lời sâu hơn câu hỏi “điều gì gây ra incident?”. Cần hiểu **những lớp phòng vệ nào được kỳ vọng ngăn chặn, phát hiện, giới hạn hoặc phục hồi failure; chúng đã hoạt động ra sao trong điều kiện thực tế; vì sao chúng không đủ hiệu lực; và hệ thống đã thích nghi hoặc mất khả năng phục hồi ở đâu**.

Phân tích này không nhằm tìm một lớp “đáng trách”. Nó nhằm khám phá các điều kiện kỹ thuật, tổ chức và vận hành khiến nhiều hàng rào cùng suy yếu: cấu hình mặc định không an toàn, tín hiệu quan sát thiếu, quyền quyết định chậm, phụ thuộc chung, capacity margin thấp, giả định sai về dependency hoặc thiếu cơ chế phục hồi dữ liệu.

**Sau bài học, bạn có thể:**

- Tái dựng failure path từ trigger tới impact và recovery.
- Lập bản đồ các lớp phòng vệ theo prevention, detection, mitigation và recovery.
- Phân biệt control tồn tại, được thiết kế đúng, đang vận hành và thực sự hiệu quả.
- Phân tích barrier failure, degradation, bypass và common-cause failure.
- Dùng Swiss Cheese, Bow-Tie, fault tree và event tree có giới hạn phù hợp.
- Đánh giá khả năng phục hồi qua anticipate, monitor, respond và learn.
- Chuyển findings thành thay đổi ở nhiều lớp, tránh chỉ vá symptom.

Nội dung thuộc chương **Phân tích sau sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

## 1. Tại sao cần phân tích các lớp phòng vệ?

Một incident hiếm khi chỉ là một lỗi đơn lẻ. Thường có chuỗi điều kiện và failure modes:

1. Một trigger xuất hiện: provider latency, traffic burst, deployment, credential expiry hoặc node failure.
2. Một weakness khiến trigger tạo ra lỗi: retry không có shared budget, queue không bounded, config không validate.
3. Một hoặc nhiều preventive controls không ngăn được lỗi.
4. Detection controls phát hiện muộn hoặc không chỉ ra đúng impact.
5. Mitigation controls không cô lập được blast radius hoặc tạo side effects.
6. Recovery controls không khôi phục được state/data đúng cách.
7. Các điều kiện tổ chức như thiếu owner, quyền hạn hoặc capacity kéo dài thời gian impact.

Nếu postmortem chỉ ghi “provider timeout làm checkout lỗi” thì bỏ qua câu hỏi vì sao timeout có thể lan thành pool exhaustion, vì sao alert không báo sớm, vì sao các giao dịch không thể xác định trạng thái và vì sao mitigation chưa phục hồi hoàn toàn.

### 1.1. Bốn câu hỏi cho mỗi lớp

- **Designed:** Control được thiết kế để ngăn hoặc giảm failure nào?
- **Available:** Control có tồn tại và áp dụng đúng scope/version không?
- **Operating:** Control có thực sự chạy khi điều kiện kích hoạt xảy ra không?
- **Effective:** Control có đạt outcome cần thiết trong incident không?

### 1.2. Tồn tại không đồng nghĩa hiệu quả

| Quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Circuit breaker có trong code. | Có implementation. | Có trip đúng khi dependency chậm. |
| Alert rule đã deploy. | Rule tồn tại ở environment đó. | Metric có sample và alert tới đúng người. |
| Runbook có trang hướng dẫn. | Tài liệu tồn tại. | Người trực tìm thấy và thực hiện đúng. |
| Backup job xanh. | Job báo thành công. | Restore được dữ liệu đúng RPO/RTO. |
| Autoscaling bật. | Policy tồn tại. | Scale đủ nhanh trước khi queue/CPU cạn. |

### 1.3. Phân tích hệ thống, không chấm điểm con người

Một operator có thể không thực hiện một bước runbook vì:

- Bước đó không khả thi trong tình huống thực tế.
- Quyền truy cập chưa được cấp.
- Dashboard không cho thấy điều kiện cần.
- Hướng dẫn mâu thuẫn với incident commander.
- Hệ thống quá tải khiến lệnh timeout.
- Thời gian áp lực làm lựa chọn trở nên khó khăn.

Hãy phân tích công cụ, quy trình, workload, decision rights và điều kiện công việc trước khi kết luận về hành vi cá nhân.

## 2. Phân biệt defense-in-depth và resilience

**Defense-in-depth** tổ chức nhiều control để một failure không dễ dàng dẫn tới hậu quả nghiêm trọng. **Resilience** mô tả khả năng hệ thống và tổ chức dự đoán, theo dõi, ứng phó và học hỏi khi điều kiện thay đổi hoặc vượt giả định.

Hai khái niệm liên quan nhưng không giống nhau:

| Khía cạnh | Defense-in-depth | Resilience |
|---|---|---|
| Trọng tâm | Nhiều barrier/control quanh failure path. | Duy trì/adapt chức năng khi điều kiện biến động. |
| Câu hỏi | Các lớp nào ngăn/giới hạn sự cố? | Hệ thống nhận biết, thích nghi và phục hồi ra sao? |
| Thành phần | Prevention, detection, mitigation, recovery controls. | Anticipate, monitor, respond, learn. |
| Bằng chứng | Control test, coverage, trip behavior, isolation. | Adaptation, recovery, decision speed, learning loop. |
| Rủi ro | Nhiều lớp nhưng có thể cùng phụ thuộc một điểm lỗi. | Có thể có năng lực ứng phó nhưng thiếu barrier ngăn tái diễn. |

### 2.1. Nhiều lớp không nhất thiết độc lập

Ba alert có thể cùng đọc một metric sai. Hai region có thể cùng dùng một control plane. Hai backup có thể cùng bị mã hóa bởi cùng credential. Một retry policy ở nhiều tầng có thể khuếch đại thay vì tạo thêm bảo vệ.

Số lượng control không nói lên độ bền. Cần kiểm tra:

- Các control có failure modes khác nhau không?
- Có common dependency hoặc common configuration không?
- Một trigger có thể vô hiệu hóa nhiều lớp cùng lúc không?
- Các lớp có thể kiểm chứng độc lập không?

### 2.2. Resilience không chỉ là failover

Failover là một capability cụ thể. Resilience còn gồm:

- Dự báo peak và dependency changes.
- Phát hiện drift và suy giảm trước khi thành outage.
- Điều chỉnh tải, degrade feature hoặc chuyển mode.
- Giữ data invariants trong partial failure.
- Khôi phục có thứ tự và xác minh user outcome.
- Học từ near miss, exercise và incident.

## 3. Tái dựng failure path trước khi đánh giá controls

Đừng bắt đầu bằng danh sách control trong architecture document. Bắt đầu từ những gì đã xảy ra trong incident.

### 3.1. Failure path

Một failure path có thể mô tả:

**Trigger → local failure → propagation → user impact → detection → response → recovery.**

Ví dụ payment:

| Giai đoạn | Quan sát |
|---|---|
| Trigger | Provider latency tăng đột ngột. |
| Local failure | Request timeout sau khi provider có thể đã capture. |
| Propagation | Client, gateway và worker retry đồng thời; outbound pool bão hòa. |
| User impact | Checkout chậm; một số payment operation ở trạng thái unknown. |
| Detection | CPU alert phát, nhưng logical outcome alert không có. |
| Response | Giảm concurrency, rollback config, dừng manual retry. |
| Recovery | Checkout trở lại baseline; reconciliation cần xử lý unknown outcomes. |

### 3.2. Dùng timeline có độ phân giải phù hợp

Ghi các mốc:

- Trigger bắt đầu.
- Control lẽ ra phải kích hoạt.
- Control thực tế kích hoạt hoặc không kích hoạt.
- Propagation sang dependency/region/tenant.
- User impact bắt đầu.
- Detection và declaration.
- Mitigation được áp dụng.
- Recovery signal đạt.
- Data/backlog reconciliation hoàn tất.

Nếu timestamp không chính xác, ghi range hoặc uncertainty; không ép timeline thành độ chính xác giả.

### 3.3. Phân biệt trigger, contributing condition và root cause

- **Trigger:** sự kiện gần thời điểm incident, ví dụ provider latency spike.
- **Contributing condition:** điều kiện khiến tác động nặng hơn, ví dụ retry budget bị nhân lên qua nhiều tầng.
- **Propagation mechanism:** đường lan truyền, ví dụ outbound pool dùng chung.
- **Control failure:** barrier không ngăn/phát hiện/giới hạn được như kỳ vọng.
- **Systemic cause:** điều kiện nền trong thiết kế, vận hành hoặc quản trị tạo ra khả năng lặp lại.

Một incident có thể có nhiều contributing conditions và nhiều control failures. Không buộc mọi thứ vào một “root cause” duy nhất.

### 3.4. Dùng counterfactual để kiểm tra barrier

Hỏi:

> Nếu control X hoạt động đúng như thiết kế, outcome nào đã khác?

Ví dụ:

- Nếu retry budget được chia sẻ theo logical operation, attempts có còn khuếch đại?
- Nếu payment worker có bulkhead riêng, checkout có giữ được capacity?
- Nếu alert oldest unknown age hoạt động, support có nhận cảnh báo sớm hơn?
- Nếu reconciliation có stable reference, có thể xác định final state nhanh hơn không?

Counterfactual phải dựa trên cơ chế hợp lý và evidence/test; không khẳng định chắc chắn một control đơn lẻ sẽ ngăn toàn bộ incident.

## 4. Phân loại các lớp phòng vệ

Một control có thể phục vụ nhiều mục tiêu, nhưng hãy ghi mục tiêu chính và outcome mong đợi.

| Lớp | Mục tiêu | Ví dụ |
|---|---|---|
| **Prevention** | Giảm likelihood hoặc loại bỏ weakness. | Input validation, retry budget, schema constraint, safe default. |
| **Detection** | Nhận biết failure/impact đủ sớm. | SLI alert, synthetic check, anomaly detection, audit event. |
| **Mitigation/containment** | Giới hạn propagation và blast radius. | Bulkhead, rate limit, circuit breaker, tenant isolation. |
| **Recovery** | Khôi phục service/data về trạng thái đúng. | Failover, rollback, replay, backup restore, reconciliation. |
| **Operational governance** | Bảo đảm người có quyền và năng lực hành động. | Incident Command, escalation, runbook, access policy. |
| **Learning/adaptation** | Cập nhật controls theo evidence mới. | Game day, postmortem actions, control review. |

### 4.1. Một control có thể có nhiều vai trò

Circuit breaker vừa mitigation, vừa tạo signal cho detection nếu trạng thái trip được quan sát. Nhưng nếu breaker mở mà không có alert, nó có thể giảm tải mà không báo cho người trực. Phân loại theo outcome, không chỉ theo tên công nghệ.

### 4.2. Phân biệt control và capability

- Control là cơ chế/biện pháp cụ thể.
- Capability là năng lực tổng hợp để đạt một outcome.

Ví dụ: dashboard, alert routing, on-call coverage và triage runbook kết hợp tạo thành detection/response capability. Một dashboard riêng không đại diện toàn bộ capability.

## 5. Lập bản đồ barrier/control

Tạo bảng barrier map theo failure path:

| Failure stage | Expected barrier | Owner | Evidence | Kết quả trong incident |
|---|---|---|---|---|
| Request burst | Admission control | API platform | Load test/config | Không giới hạn đủ theo tenant. |
| Retry amplification | Shared retry budget | Service owners | Trace/test | Budget khác nhau ở từng layer. |
| Provider slowdown | Circuit breaker/bulkhead | Payment platform | Trip metrics | Breaker không cô lập pool. |
| Outcome unknown | Durable state + reconciliation | Payment/data | Ledger audit | Unknown backlog tăng. |
| Detection | Logical outcome/oldest-age alert | SRE | Alert history | Chỉ CPU alert phát. |
| Recovery | Status lookup/replay | Payment ops | Game day | Manual process chậm và thiếu ownership. |

### 5.1. Các trường nên ghi cho mỗi barrier

- Barrier ID và tên.
- Failure mode nó được thiết kế để xử lý.
- Loại: prevention/detection/mitigation/recovery.
- Trigger và điều kiện kích hoạt.
- Expected behavior/outcome.
- Scope: service, region, tenant, route, data class.
- Owner vận hành.
- Dependency và assumption.
- Test/monitoring evidence.
- Kết quả trong incident.
- Degradation/gap.
- Action cần thiết.

### 5.2. Đánh dấu barrier theo trạng thái

Có thể dùng:

- **Worked:** đã hoạt động đúng trong scope.
- **Partially worked:** giảm một phần impact nhưng còn gap.
- **Failed:** không đạt behavior cần thiết.
- **Unavailable:** không có hoặc không thể truy cập.
- **Bypassed:** bị bỏ qua hoặc đường đi khác không qua control.
- **Not triggered:** điều kiện kích hoạt không xảy ra.
- **Unknown:** evidence chưa đủ để kết luận.

“Not triggered” không tự động là lỗi. Có thể trigger không xảy ra hoặc control không được thiết kế cho failure đó. Cần xác định bằng evidence.

### 5.3. Tránh đánh giá chỉ theo trạng thái cuối

Một control có thể đã kích hoạt nhưng quá muộn. Ví dụ circuit breaker mở sau khi pool đã bão hòa. Ghi cả:

- Thời điểm trigger đủ điều kiện.
- Thời điểm control kích hoạt.
- Impact đã xảy ra trước đó.
- Mức impact được ngăn sau khi control hoạt động.

## 6. Đánh giá control theo bốn tầng

Đừng hỏi duy nhất “có control không?”. Đánh giá bốn tầng:

| Tầng | Câu hỏi | Bằng chứng |
|---|---|---|
| **Existence** | Control có tồn tại? | Code/config/policy/runbook. |
| **Design adequacy** | Thiết kế có bao phủ failure mode và scope? | Design review, threat/failure analysis, contract. |
| **Operational execution** | Control có chạy và có người vận hành? | Runtime metrics, audit, alert history, exercise. |
| **Effectiveness** | Control có giảm risk/outcome theo mục tiêu? | Fault injection, game day, incident data, recovery test. |

### 6.1. Ví dụ alert

- Existence: alert rule đã deploy.
- Design: rule dùng đúng logical operation metric, threshold và cohort.
- Execution: metric có sample; alert evaluation và routing hoạt động.
- Effectiveness: alert phát đủ sớm để responder thực hiện containment trước khi impact vượt budget.

### 6.2. Ví dụ backup

- Existence: backup job có lịch.
- Design: backup bao phủ dữ liệu cần khôi phục và retention phù hợp.
- Execution: backup hoàn thành, integrity check chạy.
- Effectiveness: restore drill đạt RPO/RTO và data consistency.

### 6.3. Control drift

Control có thể từng hiệu quả nhưng suy giảm theo thời gian:

- Config mới không còn áp dụng policy cũ.
- Service mới không đăng ký alert.
- Owner thay đổi, quyền truy cập hết hạn.
- Traffic tăng vượt capacity assumptions.
- Dependency/API contract đổi.
- Runbook không cập nhật sau kiến trúc mới.

Postmortem cần xem control drift và thời điểm nó xuất hiện, không chỉ trạng thái tại ngày incident.

## 7. Phân tích vì sao barrier suy yếu hoặc thất bại

Một barrier có thể không hoạt động vì nhiều nhóm nguyên nhân:

### 7.1. Design gap

- Failure mode chưa được nghĩ tới.
- Trigger threshold quá muộn.
- Control chỉ bảo vệ request, không bảo vệ logical operation.
- Scope không bao gồm tenant/region/version mới.
- Timeout/budget không end-to-end.

### 7.2. Implementation gap

- Config sai hoặc chưa deploy.
- Code path bypass control.
- Race condition.
- Default không an toàn.
- Error handling không bao phủ partial failure.

### 7.3. Operational gap

- Alert không route.
- Owner không rõ.
- Runbook thiếu quyền hoặc bước kiểm tra.
- Backup không được restore test.
- Control bị tắt nhưng không có expiry.

### 7.4. Capacity/timing gap

- Control phản ứng chậm hơn tốc độ propagation.
- Autoscaling không theo kịp queue growth.
- Circuit breaker trip sau khi pool exhaustion.
- Recovery throughput thấp hơn incoming backlog.

### 7.5. Human-system interaction gap

- Dashboard thể hiện metric không đúng câu hỏi.
- Nhiều alert mâu thuẫn.
- Hướng dẫn response không phù hợp với mode failure.
- Quyền phê duyệt tạo delay.
- Người trực không có context về state machine/data semantics.

### 7.6. External/common-cause gap

- Nhiều control phụ thuộc cùng identity provider, network hoặc control plane.
- Vendor outage ảnh hưởng cả primary và backup path.
- Cùng một config rollout làm nhiều region mất isolation.
- Một credential/secret bị lỗi làm cả monitoring và recovery automation mất quyền.

## 8. Phân biệt control failure và control degradation

Không phải control chỉ có hai trạng thái hoạt động/không hoạt động.

| Trạng thái | Ví dụ | Câu hỏi phân tích |
|---|---|---|
| **Failed** | Alert không phát dù threshold đã vượt. | Vì sao rule/metric/routing không hoạt động? |
| **Delayed** | Alert phát sau khi impact đã lan rộng. | Evaluation window/ingestion/threshold có quá chậm? |
| **Partial** | Chỉ region A có alert. | Coverage theo region/cohort ra sao? |
| **Bypassed** | Manual retry đi ngoài retry budget. | Vì sao đường bypass tồn tại và được sử dụng? |
| **Degraded** | Autoscaling tăng capacity nhưng thiếu quota. | Assumption capacity nào không còn đúng? |
| **Overwhelmed** | On-call nhận quá nhiều alert. | Signal/noise và prioritization có vấn đề? |
| **Misleading** | Dashboard xanh vì metric không có sample. | No-data semantics và freshness được thiết kế thế nào? |
| **Conflicting** | Alert báo healthy, synthetic báo fail. | Nguồn đo khác nhau ở đâu? |

### 8.1. Control có thể làm việc đúng nhưng outcome vẫn xấu

Rate limiter có thể reject đúng theo policy, nhưng policy được đặt quá thấp khiến checkout fail. Alert có thể phát đúng khi queue age vượt threshold, nhưng threshold đã muộn so với business deadline. Hãy đánh giá cả execution và design adequacy.

### 8.2. Control có thể tạo side effect

Ví dụ circuit breaker mở toàn bộ dependency:

- Giảm tải provider.
- Nhưng chặn cả requests có thể xử lý thành công.
- Dồn backlog sang queue khác.
- Tạo retry burst khi breaker half-open.

Ghi cả lợi ích, side effects và risk mới do control tạo ra.

## 9. Common-cause failure và sự phụ thuộc giữa các lớp

Nhiều barrier có thể cùng thất bại do một nguyên nhân chung. Đây là lý do “thêm một lớp nữa” chưa chắc tăng độ an toàn.

### 9.1. Các common causes thường gặp

- Cùng metric/telemetry pipeline.
- Cùng DNS/network/control plane.
- Cùng identity provider hoặc credential.
- Cùng deployment/config source.
- Cùng vendor hoặc region.
- Cùng resource pool.
- Cùng assumption về timeout/retry semantics.
- Cùng người/nhóm phải thực hiện mọi recovery steps.

### 9.2. Ví dụ: backup không độc lập

Primary database và backup replication cùng phụ thuộc một credential. Khi credential bị revoke:

- Primary service mất quyền truy cập.
- Replication không thể ghi backup.
- Restore automation cũng không thể authenticate.

Ba thành phần có vẻ là ba lớp, nhưng cùng một common cause làm cả ba suy yếu.

### 9.3. Phân tích independence

Với mỗi cặp barrier, hỏi:

- Có chung failure domain không?
- Có chung config/credential/control plane không?
- Có cùng data source không?
- Có cùng operator/approval path không?
- Có thể kiểm tra độc lập không?
- Có degraded mode khi dependency chung mất không?

### 9.4. Không giả định redundancy bằng independence

Hai instance, hai region hoặc hai alert route chưa chắc độc lập. Phải chứng minh failure domains khác nhau và test failure của dependency chung.

## 10. Swiss Cheese Model: các lớp có lỗ hổng cùng thẳng hàng

Swiss Cheese Model minh họa rằng mỗi lớp phòng vệ có điểm yếu riêng. Sự cố nghiêm trọng xảy ra khi các lỗ hổng ở nhiều lớp cùng tạo thành một đường đi cho hazard tới impact.

~~~mermaid
flowchart LR
    A["Trigger / hazard"] --> B["Prevention barrier"]
    B --> C["Detection barrier"]
    C --> D["Mitigation barrier"]
    D --> E["Recovery barrier"]
    E --> F["User / business impact"]
    B -. "design / config gap" .-> G["Barrier weakness"]
    C -. "coverage / latency gap" .-> G
    D -. "common dependency" .-> G
    E -. "restore / ownership gap" .-> G
~~~

### 10.1. Lỗ hổng không nhất thiết là lỗi cá nhân

“Lỗ hổng” có thể là:

- Thiếu test cho partial commit.
- Alert không bao phủ mobile cohort.
- Retry ở nhiều tầng không chia sẻ budget.
- Runbook cần quyền mà on-call không có.
- Backup restore chưa từng được diễn tập.
- Temporary control không có expiry.
- Recovery throughput thấp hơn backlog growth.

### 10.2. Không đếm số lớp rồi kết luận an toàn

Một hệ thống có bốn lớp nhưng cả bốn phụ thuộc cùng telemetry pipeline có thể dễ thất bại hơn hệ thống có ba lớp độc lập và được kiểm tra thực tế. Đánh giá vị trí lỗ hổng, overlap và common causes.

### 10.3. Swiss Cheese không phải mô hình dự đoán xác suất

Đây là mô hình tư duy để tìm cách failure xuyên qua barriers. Không tự gán mỗi “lỗ” một xác suất rồi nhân các xác suất nếu chưa có dữ liệu và giả định độc lập phù hợp.

## 11. Bow-Tie Analysis: từ threat tới consequence

Bow-Tie đặt một **top event** ở giữa:

- Bên trái: threats và preventive barriers.
- Bên phải: consequences và mitigative/recovery barriers.

Ví dụ top event: **Payment service mất khả năng xác định final outcome của một nhóm logical operations**.

| Trước top event — threat/prevention | Top event | Sau top event — consequence/mitigation |
|---|---|---|
| Provider latency spike; retry budget; idempotency key; admission control. | Operation outcome trở thành unknown. | Duplicate charge, order mismatch, support escalation. |
| Contract validation; timeout semantics; stable reference. | | Durable pending state; reconciliation; customer communication. |
| Dependency health monitoring; bounded queue. | | Quarantine; manual review có kiểm soát; audit. |

### 11.1. Hỏi đúng câu hỏi ở mỗi phía

**Threat/prevention:**

- Điều kiện nào có thể tạo top event?
- Preventive barrier nào được kỳ vọng ngăn?
- Barrier có scope và trigger đủ không?

**Consequence/mitigation:**

- Nếu top event xảy ra, hậu quả nào có thể xuất hiện?
- Control nào giới hạn mỗi hậu quả?
- Recovery có giữ data/business invariants không?

### 11.2. Một top event có nhiều consequence

Không gom mọi thứ vào “service outage”. Một top event có thể gây:

- User-facing degradation.
- Data inconsistency.
- Financial impact.
- Security/privacy exposure.
- Backlog accumulation.
- Operational overload.

Mỗi consequence có barrier và owner khác nhau.

### 11.3. Bow-Tie giúp tìm action hai phía

Nếu postmortem chỉ tạo action detection sau top event, prevention vẫn yếu. Nếu chỉ thêm prevention, response có thể vẫn chậm khi trigger vượt giả định. Một portfolio tốt cân bằng hai phía.

## 12. Fault Tree và Event Tree

Fault Tree phân tích các điều kiện có thể kết hợp để dẫn tới top event. Event Tree phân tích các nhánh hậu quả tùy việc barriers có hoạt động hay không.

### 12.1. Fault tree minh họa

Giả sử top event là checkout capacity exhaustion:

~~~mermaid
flowchart TD
    T["Checkout capacity exhausted"] --> O{"OR"}
    O --> G1{"AND"}
    G1 --> B["Provider latency high"]
    G1 --> F["Insufficient isolation / pool headroom"]
    O --> G2{"AND"}
    G2 --> D["No shared retry budget"]
    G2 --> E["Multiple retrying layers"]
~~~

Sơ đồ trên minh họa một giả thuyết cấu trúc. Trong fault tree chính thức, cần xác định rõ logic AND/OR giữa các nhánh và kiểm tra evidence. Không coi các node trong sơ đồ đơn giản là một xác suất đã được tính.

### 12.2. Event tree minh họa

| Trigger | Detection timely? | Bulkhead effective? | Recovery path works? | Possible outcome |
|---|---|---|---|---|
| Provider slow | Có | Có | Có | Impact nhỏ, phục hồi nhanh. |
| Provider slow | Có | Không | Có | Blast radius lớn hơn, nhưng có thể phục hồi. |
| Provider slow | Không | Không | Một phần | Major incident và backlog kéo dài. |
| Provider slow | Không | Không | Không | Impact kéo dài, cần escalation/alternate recovery. |

### 12.3. Khi nào dùng mô hình định lượng?

Chỉ định lượng khi:

- Có failure/event data đủ tốt.
- Logic AND/OR và assumptions rõ.
- Independence/common-cause được xử lý.
- Có chuyên môn reliability/safety phù hợp.
- Kết quả được trình bày như estimate, không phải sự thật tuyệt đối.

Nếu không, dùng mô hình định tính để cấu trúc câu hỏi và evidence.

## 13. Đánh giá chất lượng barrier

Không chỉ hỏi barrier có pass/fail trong incident. Đánh giá các thuộc tính:

| Thuộc tính | Câu hỏi |
|---|---|
| **Coverage** | Bao phủ service, region, tenant, version và failure modes nào? |
| **Timeliness** | Kích hoạt đủ sớm so với tốc độ impact không? |
| **Reliability** | Có hoạt động lặp lại được và ít false negative? |
| **Specificity** | Có chỉ đúng cohort/failure để responder hành động? |
| **Independence** | Có chung dependency/common cause với barrier khác? |
| **Operability** | On-call có quyền, kỹ năng và runbook để sử dụng? |
| **Reversibility** | Có thể dừng/rollback khi control gây side effect? |
| **Verifiability** | Có test/evidence chứng minh hiệu quả? |
| **Maintainability** | Có owner, review cadence và chống config drift? |

### 13.1. Coverage

Một alert chỉ bao phủ region A không bảo vệ region B. Một circuit breaker chỉ ở gateway không bảo vệ worker retry trực tiếp provider. Ghi rõ denominator và excluded paths.

### 13.2. Timeliness

So sánh thời gian:

- Failure signal xuất hiện.
- Barrier đủ điều kiện kích hoạt.
- Barrier thực sự kích hoạt.
- User impact vượt ngưỡng.

Một barrier đúng nhưng trễ có thể vẫn hữu ích để giảm phần impact còn lại, nhưng không nên được báo là đã ngăn incident.

### 13.3. Specificity/actionability

Alert “CPU cao” có thể đúng nhưng không đủ cho người trực biết nên làm gì. Alert tốt cung cấp service, dependency, cohort, severity, current symptom và runbook.

### 13.4. Operability

Control phụ thuộc vào thao tác thủ công cần:

- Quyền truy cập.
- Runbook đã exercise.
- Safe commands/expected output.
- Decision authority.
- Escalation path.
- Người thay thế khi owner unavailable.

### 13.5. Maintainability

Control không có owner có thể drift hoặc bị vô hiệu hóa. Ghi owner, review date, dependency changes và test cadence.

## 14. Resilience: bốn năng lực cốt lõi

Resilience có thể được xem qua bốn năng lực liên tục:

1. **Anticipate — dự đoán:** nhận biết điều kiện có thể gây stress/failure.
2. **Monitor — theo dõi:** nhận biết trạng thái hiện tại và tín hiệu suy giảm.
3. **Respond — ứng phó:** điều chỉnh hành động khi tình huống xảy ra.
4. **Learn — học hỏi:** thay đổi hệ thống sau incident, near miss và exercise.

~~~mermaid
flowchart TD
    A["Anticipate\nDự đoán thay đổi và stressors"] --> B["Monitor\nTheo dõi service và môi trường"]
    B --> C["Respond\nĐiều chỉnh để duy trì chức năng"]
    C --> D["Learn\nCập nhật mô hình, controls và năng lực"]
    D --> A
~~~

### 14.1. Các năng lực tương tác

Monitoring tốt giúp respond đúng. Response ghi lại evidence giúp learn. Learning cập nhật threat model giúp anticipate. Nếu một năng lực yếu, các năng lực khác có thể bị giới hạn:

- Không anticipate peak nên capacity margin không đủ.
- Không monitor queue age nên phát hiện muộn.
- Không respond được do thiếu quyền.
- Không learn từ near miss nên cùng failure path tái diễn.

### 14.2. Resilience không phải “luôn luôn hoạt động”

Một hệ thống resilient vẫn có thể degraded hoặc mất một số chức năng. Mục tiêu là duy trì những chức năng quan trọng, giới hạn hậu quả và phục hồi có kiểm soát, đồng thời bảo vệ invariants.

## 15. Anticipate: dự đoán stressors và thay đổi

Anticipation không phải đoán chính xác incident tiếp theo. Nó là khả năng nhận biết thay đổi và giả định dễ bị phá vỡ.

### 15.1. Nguồn stressor

- Traffic peak, burst, seasonality.
- Tenant growth/hot tenant.
- Provider quota/latency/contract changes.
- Deployment, schema migration, feature flag.
- Credential/certificate expiry.
- Region/network degradation.
- Team/on-call/ownership changes.
- New client versions or retry behavior.
- Data volume/cardinality growth.

### 15.2. Các câu hỏi anticipation

- Capacity assumptions nào đang được dùng?
- Dependency nào là shared failure domain?
- Traffic mix có thay đổi?
- Có control nào phụ thuộc manual action?
- Có temporary exception/config nào sắp hết hạn?
- Failure nào có thể vượt qua current test scenarios?
- Có near miss hoặc signal yếu nào lặp lại?

### 15.3. Evidence của anticipation

- Capacity forecasts và headroom.
- Dependency reviews.
- Expiry/rotation tracking.
- Pre-release risk reviews.
- Threat/failure scenario register.
- Game day plans.
- Change impact analysis.

### 15.4. Failure mode: chỉ dự đoán điều đã xảy ra

Nếu chỉ thêm action sau mỗi incident giống hệt, hệ thống có thể bỏ qua biến thể mới. Dùng failure mechanisms để mở rộng scenario: timeout trước/sau commit, duplicate/out-of-order event, common credential failure, no-data, overload và recovery interruption.

## 16. Monitor: nhận biết trạng thái và suy giảm

Monitoring resilience cần đo cả trạng thái kỹ thuật lẫn khả năng thực hiện user/business function.

### 16.1. Leading và lagging indicators

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| **Leading** | Queue oldest age, retry amplification, pool saturation, telemetry freshness. | Cảnh báo điều kiện có thể dẫn tới impact. |
| **Lagging** | Failed orders, payment mismatch, customer tickets, downtime. | Cho biết impact đã xảy ra. |

### 16.2. Monitor theo logical operation và user journey

Đừng chỉ theo request/CPU. Cần biết:

- Logical operation có final outcome không?
- User journey có hoàn tất trong deadline?
- Backlog có tăng nhanh hơn tốc độ drain?
- Tenant/region nào đang bị starvation?
- Dependency chậm có làm core path bị ảnh hưởng?
- Data reconciliation có đang tạo mismatch?

### 16.3. Monitoring coverage là một control

Ghi:

- Expected telemetry sources.
- Last successful sample.
- Missing series detection.
- Sampling/drop rates.
- Cardinality changes.
- Dashboard/alert owner.
- Synthetic coverage.

No-data phải được thể hiện riêng, không phải healthy.

### 16.4. Monitor degradation trước khi outage

Theo dõi xu hướng:

- p95/p99 latency.
- Retry/operation ratio.
- Oldest queue age.
- Pool utilization/headroom.
- Circuit breaker open duration.
- Error budget burn.
- Reconciliation lag.
- Alert delivery latency.

Một metric riêng lẻ không đủ; kết hợp tín hiệu để hiểu failure path.

## 17. Respond: khả năng điều chỉnh trong điều kiện thực tế

Response không chỉ là chạy checklist. Đó là khả năng lựa chọn hành động phù hợp với tình huống đang thay đổi và giữ các invariants quan trọng.

### 17.1. Năng lực response

- Declare severity và thiết lập Incident Command.
- Chọn containment có blast radius giới hạn.
- Điều chỉnh traffic/concurrency/feature mode.
- Duy trì data correctness và user safety.
- Gọi đúng service/vendor/data/security owners.
- Quyết định khi evidence không đầy đủ.
- Kiểm tra side effects và rollback.
- Xác nhận recovery theo scope.

### 17.2. Flexibility có guardrails

Responder có thể cần đi lệch runbook khi tình huống khác giả định. Điều đó cần:

- Nêu lý do và evidence.
- Người có quyền quyết định.
- Scope/time limit.
- Safety/rollback guard.
- Ghi lại hành động và kết quả.
- Review sau incident.

### 17.3. Response capacity và quyền hạn

Một runbook yêu cầu failover nhưng on-call không có quyền hoặc phải chờ nhiều approval có thể làm response chậm. Đánh giá decision rights, break-glass access, escalation và người thay thế.

### 17.4. Không hy sinh invariants để phục hồi nhanh

Ví dụ không nên hướng dẫn retry payment unknown chỉ để làm queue giảm. Recovery phải cân bằng availability, data correctness, security và customer impact.

## 18. Learn: biến incident thành thay đổi bền vững

Learning không dừng ở postmortem document hoặc danh sách ticket.

### 18.1. Learning loop

1. Thu thập evidence và timeline.
2. Xác định failure path/barrier failures.
3. So sánh giả định với điều thực tế.
4. Tạo action ở đúng lớp control.
5. Thử nghiệm/diễn tập.
6. Đo effectiveness.
7. Cập nhật runbook, architecture, training và risk model.
8. Kiểm tra control drift và recurrence.

### 18.2. Học từ near miss

Near miss là sự kiện mà barrier ngăn được impact hoặc impact tình cờ không xảy ra. Nó cung cấp evidence về điểm yếu trước khi có major incident.

Ví dụ: retry amplification bắt đầu nhưng bulkhead giữ checkout; alert phát trễ nhưng on-call phát hiện qua customer reports. Không chờ incident lớn mới tạo action.

### 18.3. Learning cần kiểm tra lại

Một action Done chỉ là output. Đặt review:

- Control có hoạt động trong game day?
- Scope mới có được bao phủ?
- Owner có duy trì?
- Metric/alert còn sample?
- Failure mechanism có xuất hiện ở service khác?
- Residual risk có thay đổi?

## 19. Adaptive capacity và trade-offs

Resilience đòi hỏi khả năng điều chỉnh nhưng mọi điều chỉnh đều có cost và risk.

### 19.1. Adaptive capacity

Ví dụ:

- Tạm disable feature phụ để giữ core checkout.
- Giới hạn tenant burst để bảo vệ fairness.
- Chuyển sang degraded mode khi provider chậm.
- Tăng manual review khi automated reconciliation không đáng tin.
- Chuyển traffic sang region khác khi capacity và data consistency đã xác nhận.

### 19.2. Trade-off cần được ghi

| Điều chỉnh | Lợi ích | Risk/chi phí mới |
|---|---|---|
| Disable recommendation | Giữ worker cho checkout. | Giảm trải nghiệm discovery. |
| Rate limit tenant burst | Bảo vệ tenant khác. | Rejected demand/contract impact. |
| Manual reconciliation | Giữ correctness khi automation lỗi. | Chậm, tốn người và dễ thao tác sai. |
| Failover region | Tránh dependency/zone lỗi. | Capacity, replication lag, split-brain risk. |
| Serve stale cache | Giữ availability. | Freshness/data correctness risk. |

### 19.3. Degraded mode cần policy trước

Định nghĩa:

- Core functions phải giữ.
- Features có thể disable.
- Data classes nào không được stale.
- Tenant/priority fairness.
- Admission/rejection behavior.
- Exit criteria.
- Người phê duyệt và expiry.

Nếu đợi incident mới nghĩ degraded mode, response có thể quá chậm hoặc chọn trade-off không an toàn.

## 20. Failure path khi resilience capacity suy giảm

Một hệ thống có thể vẫn phục vụ request nhưng mất dần khả năng phục hồi:

- Queue backlog tăng.
- Headroom giảm.
- Alert noise tăng.
- On-call mệt mỏi.
- Temporary config tích lũy.
- Manual reconciliation backlog tăng.
- Vendor quota gần cạn.

### 20.1. Resilience debt

Resilience debt là các quyết định tạm thời, gap hoặc operational burden làm giảm khả năng ứng phó về sau:

- Circuit breaker bị disable để giảm false positives.
- Runbook chứa lệnh không còn hợp lệ.
- Manual failover chưa được diễn tập.
- Backup restore phụ thuộc một cá nhân.
- Temporary rate limit không có expiry.
- Alert không có owner.

### 20.2. Dấu hiệu resilience debt

- Near miss lặp lại.
- Recovery time tăng.
- Action overdue/blocked.
- Manual steps tăng.
- Capacity headroom giảm.
- Không thể xác minh data state nhanh.
- Các control phụ thuộc chung ngày càng nhiều.

### 20.3. Ghi debt thành risk/action

Không chỉ thêm nhãn “tech debt”. Ghi failure mechanism, consequence, owner, control hiện tại, evidence và trigger review.

## 21. Quy trình barrier analysis sau incident

Một quy trình có cấu trúc giúp tránh nhảy ngay từ symptom sang action.

### 21.1. Sáu bước

1. **Chọn top event và impact:** điều gì đã xảy ra, ai/điều gì bị ảnh hưởng?
2. **Tái dựng timeline/failure path:** trigger, propagation, detection, mitigation, recovery.
3. **Liệt kê expected barriers:** control nào lẽ ra ngăn, phát hiện, giới hạn hoặc phục hồi?
4. **Kiểm tra bằng evidence:** control tồn tại, thiết kế, vận hành và hiệu quả tới đâu?
5. **Tìm interaction/common cause:** những barrier nào phụ thuộc hoặc làm suy yếu lẫn nhau?
6. **Đề xuất thay đổi và verification:** action nào giảm risk ở từng lớp, bằng chứng gì xác nhận?

### 21.2. Câu hỏi phỏng vấn

- Control được thiết kế để xử lý failure mode nào?
- Trigger của control là gì?
- Điều kiện trigger có thực sự xảy ra?
- Control có được áp dụng trên đúng scope?
- Nó kích hoạt lúc nào so với impact?
- Có đường bypass hoặc alternate path?
- Có dependency chung với control khác?
- Có side effect hoặc trade-off?
- Ai biết control đã hoạt động?
- Có test gần đây chứng minh effectiveness?
- Điều gì đã khiến responder phải thích nghi?

### 21.3. Phân biệt evidence với hồi tưởng

Ký ức của responder quan trọng nhưng có thể sai lệch sau áp lực incident. Đối chiếu:

- Event logs và timestamps.
- Config/deployment history.
- Alert/notification history.
- Trace/metric/queue data.
- Change/approval records.
- Chat/decision logs.
- Interview nhiều vai trò.

Nếu nguồn mâu thuẫn, ghi uncertainty và lý do; không chọn nguồn thuận tiện nhất.

## 22. Barrier analysis worksheet

Mẫu sau có thể dùng trong postmortem workshop:

| Trường | Nội dung |
|---|---|
| Barrier ID/name | Tên control hoặc capability. |
| Failure mode | Failure mà barrier được kỳ vọng xử lý. |
| Intended function | Prevent/detect/mitigate/recover. |
| Trigger | Điều kiện kích hoạt. |
| Expected behavior | Kết quả đúng khi hoạt động. |
| Scope/coverage | Services, routes, regions, tenants, versions. |
| Owner | Người/nhóm vận hành và duy trì. |
| Dependencies | Shared config, network, identity, telemetry, vendor. |
| Incident evidence | Thời điểm, logs, metrics, decisions. |
| Observed result | Worked/partial/failed/bypassed/unknown. |
| Degradation reason | Design, implementation, operations, capacity, common cause. |
| Side effects | Tác động phụ do control tạo ra. |
| Improvement | Thay đổi cần làm. |
| Verification | Test, game day, metric, owner và review date. |

### 22.1. Ví dụ worksheet rút gọn

| Barrier | Intended behavior | Evidence | Finding |
|---|---|---|---|
| Retry budget | Giới hạn attempts theo logical operation. | Attempts/op tăng lên 4,0; mỗi layer có policy riêng. | Không có shared budget end-to-end. |
| Circuit breaker | Ngăn provider chậm chiếm pool. | Breaker mở nhưng worker pool vẫn bị giữ bởi in-flight calls. | Timeout/cancellation semantics chưa giải phóng resource kịp. |
| Alert | Phát hiện pending payment vượt deadline. | Chỉ CPU alert phát. | Chưa có logical outcome/oldest-age signal. |
| Reconciliation | Xác định final state sau timeout. | 640 operations pending/unknown. | Stable reference và automated status lookup thiếu. |

### 22.2. Không ép tất cả findings thành control failure

Một control có thể chưa được thiết kế cho failure mode này. Ghi rõ “coverage gap” hoặc “not in scope” thay vì kết luận control “failed” nếu nó chưa từng có trách nhiệm xử lý.

## 23. Từ barrier findings tới improvement portfolio

Một finding tốt nên dẫn tới một hoặc nhiều actions có outcome khác nhau:

| Finding | Prevention | Detection | Mitigation | Recovery |
|---|---|---|---|---|
| Retry amplification | Shared retry budget, deadline propagation. | Attempts/logical op alert. | Bulkhead, concurrency cap. | Drain/reconcile pending work. |
| Unknown payment outcome | Stable idempotency reference. | Oldest unknown age. | Quarantine, stop unsafe retries. | Provider status lookup/reconciliation. |
| Tenant starvation | Fair scheduler/quotas. | Per-tenant oldest age and goodput. | Per-tenant admission control. | Rebalance/drain backlog safely. |
| Region failover risk | Compatibility and capacity planning. | Replication lag/health signals. | Traffic shaping. | Failback with consistency checks. |

### 23.1. Đừng chỉ sửa lớp đã phát hiện lỗi

Nếu alert phát muộn, thêm alert có thể cần thiết nhưng chưa chắc ngăn failure. Tìm xem prevention, mitigation và recovery có gap gì. Ngược lại, nếu prevention không thể loại bỏ failure, detection/response vẫn cần đủ mạnh.

### 23.2. Ưu tiên theo risk reduction và dependency

Xem:

- Impact nếu barrier tiếp tục yếu.
- Likelihood/exposure và recurrence.
- Blast radius.
- Thời gian tới khi có guard.
- Cost/dependency/operational burden.
- Confidence rằng action thực sự cải thiện barrier.
- Common-cause risks mới do thiết kế.

Một action shared platform có thể giảm risk cho nhiều services; một action cục bộ có thể giảm một failure mode nghiêm trọng. Đánh giá theo risk context thay vì số ticket.

### 23.3. Interim control và systemic fix

Nếu systemic redesign cần nhiều tuần, tạo interim guard:

- Scope rõ.
- Owner vận hành.
- Side effects.
- Expiry/review date.
- Exit criteria.
- Systemic milestone.

Không để temporary mitigation tồn tại vô thời hạn.

## 24. Đo lường barrier effectiveness và resilience

Không có một resilience score duy nhất phù hợp cho mọi hệ thống. Chọn metrics theo failure mechanisms và capability cần đánh giá.

### 24.1. Barrier performance

| Metric | Công thức/ý nghĩa | Câu hỏi |
|---|---|---|
| **Detection latency** | Thời gian từ impact/signal onset tới detection. | Phát hiện sớm đến đâu? |
| **Containment latency** | Từ detection/declaration tới containment có hiệu lực. | Bao lâu mới giới hạn propagation? |
| **Barrier coverage** | Scope được control bao phủ / scope yêu cầu. | Có cohort nào ngoài hàng rào? |
| **Control test pass rate** | Scenario tests pass / scenarios được chạy. | Control hoạt động với failure modes đã chọn? |
| **Restore validation rate** | Restore drills đạt criteria / restore drills. | Backup có thể khôi phục thật? |
| **Alert delivery success** | Alerts delivered đúng route / alerts cần paging. | Detection có tới đúng người? |
| **Residual risk trend** | Risk sau controls theo thời gian. | Exposure còn lại thay đổi ra sao? |

### 24.2. Resilience indicators

- Time to detect.
- Time to contain.
- Time to restore critical user journey.
- Time to reconcile data.
- Recovery point/time objectives đạt hay không.
- Backlog growth/drain rate.
- Capacity headroom trong degraded mode.
- Số lượng/manual steps cần để recover.
- Tỷ lệ action được verify effectiveness.
- Near miss recurrence và control drift.

### 24.3. Không dùng MTTR như thước đo duy nhất

MTTR có thể che các khác biệt:

- Service hồi phục nhưng data chưa reconcile.
- Một region healthy nhưng cohort khác vẫn lỗi.
- Rollback nhanh nhưng root cause vẫn còn.
- Incident được resolve nhanh vì impact chưa được phát hiện.

Tách time to contain, time to restore service, time to recover data và time to validate.

### 24.4. Baseline và cohort

Metrics cần:

- Baseline/time window.
- Service/region/tenant scope.
- Denominator/sample.
- No-data behavior.
- Event timestamp semantics.
- Owner và review cadence.

Không so sánh hai services nếu semantics/coverage khác nhau.

### 24.5. Ví dụ PromQL minh họa

Các metric là tên giả định, cần instrument/export và xác minh semantics trước khi dùng.

~~~promql
# Retry amplification theo logical operation
sum by (service, dependency) (
  rate(outbound_attempts_total[5m])
)
/
clamp_min(
  sum by (service, dependency) (
    rate(logical_operations_started_total[5m])
  ),
  0.000001
)

# Oldest backlog age
max by (service, queue, priority) (
  queue_oldest_pending_age_seconds
)

# Circuit breaker open duration / observation
max by (service, dependency) (
  circuit_breaker_open
)

# Recovery telemetry freshness
max by (service, region) (
  time() - last_successful_telemetry_timestamp_seconds
)
~~~

Các query này hỗ trợ quan sát; chúng không tự chứng minh barrier effectiveness. Ví dụ retry ratio thấp có thể do traffic ngừng hoàn toàn. Luôn xem goodput, sample count và user outcomes cùng lúc.

## 25. Resilience review theo service

Một service review định kỳ có thể dùng scorecard định tính:

| Capability | Weak | Developing | Demonstrated |
|---|---|---|---|
| **Anticipate** | Không có stressor/dependency review. | Có capacity/failure scenario review nhưng chưa định kỳ. | Assumptions, changes, peak và common causes được review/diễn tập. |
| **Monitor** | Chỉ có resource metrics, coverage không rõ. | Có SLI/alerts nhưng còn gap/no-data. | User journey, dependency, data state và telemetry freshness được bao phủ. |
| **Respond** | Runbook/authority không rõ. | Có IC/runbook nhưng ít exercise. | Role, decision rights, safe actions và degraded modes được diễn tập. |
| **Learn** | Actions chỉ đóng ticket. | Có postmortem và action tracking. | Barrier effectiveness, near miss, recurrence và control drift được review. |

### 25.1. Scorecard không phải chứng nhận an toàn

“Demonstrated” chỉ có nghĩa evidence đã được quan sát trong scope/time window đã nêu. Nó không đảm bảo không có failure modes khác. Ghi evidence và limitation cạnh mỗi rating.

### 25.2. Review theo failure mode trọng yếu

Không review resilience chỉ bằng checklist chung. Chọn các failure modes quan trọng:

- Dependency outage/latency.
- Traffic spike/tenant burst.
- Region/network partition.
- Data corruption/partial commit.
- Credential/config failure.
- Queue backlog and poison messages.
- Telemetry/alerting failure.
- Recovery/restore failure.

### 25.3. Đưa capability gaps vào roadmap

Ví dụ:

- Anticipate yếu → capacity forecast và dependency change review.
- Monitor yếu → logical outcome/coverage metrics.
- Respond yếu → safe degraded mode và game day.
- Learn yếu → verification review và control drift audit.

## 26. Thiết kế game day để kiểm tra các lớp phòng vệ

Game day phải kiểm tra failure path và interaction giữa controls, không chỉ xác nhận một alert có phát.

### 26.1. Scenario design

- Chọn failure mechanism.
- Xác định scope và safety guard.
- Viết expected barrier behavior.
- Chọn inject point và fault duration.
- Xác định user/data invariants.
- Giao controller, observer và incident roles.
- Định nghĩa stop conditions.
- Thu thập evidence và debrief.

### 26.2. Ví dụ: provider latency

| Inject | Barrier cần quan sát | Pass evidence |
|---|---|---|
| Provider latency tăng | Timeout/deadline budget | Attempts không khuếch đại ngoài budget. |
| Provider trả 429 | Backoff/Retry-After | Không tạo retry storm. |
| Response mất sau commit | Idempotency/pending state | Không duplicate effect; operation reconcile được. |
| Queue backlog tăng | Admission/bounded queue | Core checkout giữ headroom. |
| Alert telemetry mất | No-data detection | Coverage gap được phát hiện. |
| Recovery provider | Reconciliation/drain | Backlog drain có giới hạn, final state đúng. |

### 26.3. Stop conditions

- Data integrity bị đe dọa ngoài test scope.
- Fault inject lan sang production cohort không được phê duyệt.
- Kill switch/rollback không hoạt động.
- Observability mất khiến không thể biết impact.
- Test tạo tải hoặc chi phí vượt guard.

### 26.4. Game day không phải diễn tập để chứng minh mọi thứ xanh

Mục tiêu là tìm ra assumptions sai và barrier gaps trong môi trường kiểm soát. Ghi cả failure, unexpected behavior và các thao tác phải thực hiện thủ công.

## 27. Ví dụ phân tích toàn bộ failure path

### 27.1. Incident giả định

Payment provider latency tăng trong giờ cao điểm. Retry ở client, gateway và worker cùng hoạt động. Outbound pool cạn; checkout degraded. Provider có thể đã capture một số requests trước khi response timeout. CPU alert phát nhưng logical outcome detection không có. Sau khi giảm concurrency, checkout hồi phục; 640 operations vẫn pending/unknown.

### 27.2. Failure path

~~~mermaid
flowchart TD
    A["Provider latency spike"] --> B["Request timeout"]
    B --> C["Retries at client / gateway / worker"]
    C --> D["Outbound pool saturation"]
    D --> E["Checkout degradation"]
    E --> F["CPU alert detects late"]
    F --> G["Concurrency reduction / rollback"]
    G --> H["Checkout recovers"]
    B --> I["Provider may have committed"]
    I --> J["Payment outcome unknown"]
    J --> K["Reconciliation backlog"]
~~~

### 27.3. Barrier map

| Lớp | Expected control | Kết quả | Finding |
|---|---|---|---|
| Prevention | Shared retry budget/deadline | Failed | Mỗi layer tự retry. |
| Prevention | Idempotency reference | Partial | Client key không được giữ ở mọi path. |
| Detection | Logical outcome/attempt ratio | Failed | Không có alert phù hợp. |
| Detection | CPU/pool alert | Worked late | Phát khi saturation đã xảy ra. |
| Mitigation | Bulkhead | Partial | Pool vẫn shared. |
| Mitigation | Concurrency cap | Worked | Giảm propagation sau khi được áp dụng. |
| Recovery | Reconciliation | Partial | Manual process, backlog lớn. |
| Operations | Incident roles/runbook | Partial | Payment unknown procedure thiếu. |

### 27.4. Common causes

- Shared retry semantics chưa được thiết kế end-to-end.
- Nhiều layer cùng dựa trên timeout cục bộ.
- Metrics chủ yếu đếm HTTP request, không đếm logical operation.
- Worker và checkout dùng chung outbound capacity.
- Reconciliation chưa có owner/automation đủ mạnh.

### 27.5. Actions theo resilience capability

| Capability | Action | Verification |
|---|---|---|
| Anticipate | Review dependency quota, retry semantics và peak assumptions. | Architecture/failure review. |
| Monitor | Instrument attempts/logical op, oldest unknown age, pool headroom. | Alert test và no-data exercise. |
| Respond | Tách payment worker pool, define safe concurrency/degraded mode. | Provider latency game day. |
| Learn | Thêm postmortem action review và quarterly barrier test. | Evidence/recurrence review. |

### 27.6. Recovery acceptance

Không đánh dấu incident recovered chỉ vì CPU và HTTP errors trở lại baseline. Cần xác nhận:

- Checkout logical success theo region/client cohort.
- Outbound pool và queue backlog đã ổn định.
- Unknown payment operations có final state.
- Duplicate/missing effects được đối chiếu.
- Alert/telemetry coverage hoạt động.
- Support có wording và runbook cập nhật.

## 28. Những sai lầm khi phân tích barriers và resilience

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| **Chỉ tìm root cause đơn lẻ.** | Bỏ qua propagation và control failures. | Tái dựng failure path nhiều điều kiện. |
| **Đếm số controls.** | Redundancy giả do common cause. | Kiểm tra independence và shared dependencies. |
| **Control có nghĩa là control hiệu quả.** | Không kiểm tra runtime behavior. | Existence/design/operation/effectiveness. |
| **Đổ lỗi operator không theo runbook.** | Bỏ qua quyền, tool và điều kiện response. | Phân tích human-system interaction. |
| **Alert phát nên detection pass.** | Có thể phát quá muộn hoặc sai cohort. | Đo timeliness, coverage và actionability. |
| **CPU xanh nghĩa recovery.** | Data/user impact có thể còn. | Kiểm tra logical outcomes và reconciliation. |
| **Failover đồng nghĩa resilience.** | Bỏ qua consistency/capacity/common cause. | Test end-to-end failover và failback. |
| **Swiss Cheese dùng để tính xác suất tùy tiện.** | Tạo precision giả. | Dùng định tính nếu chưa đủ dữ liệu. |
| **Game day chỉ test happy path.** | Bỏ qua partial failure và interaction. | Test failure combinations có guard. |
| **Actions chỉ thêm monitoring.** | Biết lỗi sớm nhưng không giảm impact. | Cân bằng prevention/mitigation/recovery. |
| **Temporary control không expiry.** | Resilience debt tích lũy. | Owner, review, expiry và exit criteria. |
| **Đóng action là đã học xong.** | Không biết control có hiệu quả lâu dài. | Effectiveness review và drift monitoring. |

## 29. Runbook nhanh cho post-incident barrier review

~~~text
1. DEFINE TOP EVENT
   User/service/data outcome and scope.

2. RECONSTRUCT FAILURE PATH
   Trigger -> local failure -> propagation -> impact -> response -> recovery.

3. INVENTORY EXPECTED BARRIERS
   Prevention, detection, mitigation, recovery and operational governance.

4. VERIFY EACH BARRIER
   Existence, design, runtime execution, effectiveness.

5. CLASSIFY OBSERVED RESULT
   Worked, partial, failed, delayed, bypassed, unavailable or unknown.

6. CHECK INTERACTIONS
   Shared dependencies, common causes, feedback loops and side effects.

7. ASSESS RESILIENCE
   Anticipate, monitor, respond and learn.

8. FIND SYSTEM CONDITIONS
   Design, implementation, capacity, ownership, tooling and decision rights.

9. CREATE IMPROVEMENTS
   Balance prevention, detection, mitigation and recovery.

10. VERIFY
    Fault tests, game days, metrics, restore drills and evidence.

11. REVIEW DRIFT
    Owner, scope, config, dependency, expiry and recurring near misses.
~~~

### Checklist cho facilitator

- [ ] Top event và impact scope được định nghĩa?
- [ ] Timeline có timestamp/source và uncertainty?
- [ ] Failure path bao gồm trigger, propagation và recovery?
- [ ] Expected barriers được lập bản đồ?
- [ ] Mỗi control được xem ở bốn tầng?
- [ ] Common causes và dependencies được kiểm tra?
- [ ] Side effects/bypass/degradation được ghi?
- [ ] Human-system interaction được phân tích không blame?
- [ ] Anticipate/monitor/respond/learn có evidence?
- [ ] Findings dẫn tới actions ở nhiều lớp?
- [ ] Mỗi action có owner, verification và review?
- [ ] Temporary controls có expiry/exit criteria?

## 30. Bài tập tự kiểm tra và đáp án

### Bài 1 — Control existence

Circuit breaker đã có trong code nhưng không mở khi provider latency tăng. Có thể kết luận hệ thống có mitigation hiệu quả không?

**Đáp án:** Không. Chỉ chứng minh implementation tồn tại. Cần kiểm tra design threshold, runtime trigger, dependency và effectiveness.

### Bài 2 — Alert phát muộn

Alert phát đúng nhưng sau khi queue đã vượt business deadline. Control thuộc trạng thái nào?

**Đáp án:** Detection có hoạt động nhưng degraded/late về timeliness. Phân tích threshold, evaluation window, ingestion delay và leading signals.

### Bài 3 — Common cause

Hai region có cùng config service. Config service lỗi làm cả hai không thể deploy mitigation. Đây là loại failure nào?

**Đáp án:** Common-cause/shared dependency failure; redundancy về region không tạo independence ở control plane.

### Bài 4 — Swiss Cheese

Có bốn lớp: retry, alert, circuit breaker, runbook. Có thể kết luận hệ thống an toàn hơn hệ thống có ba lớp không?

**Đáp án:** Không. Phải xem coverage, independence, timing, operability và effectiveness; nhiều lớp có thể cùng chung lỗ hổng.

### Bài 5 — Trigger và root cause

Provider latency spike là trigger; retry amplification làm pool cạn. Có nên chỉ ghi root cause là provider latency?

**Đáp án:** Không. Cần ghi trigger và contributing mechanism; phân tích vì sao retry/bulkhead không giới hạn propagation.

### Bài 6 — Counterfactual

Nếu shared retry budget tồn tại, câu hỏi kiểm tra nào cần đặt ra?

**Đáp án:** Liệu attempts/logical operation có bị giới hạn khi client, gateway và worker cùng retry; cần trace/fault test để xác nhận, không giả định chắc chắn.

### Bài 7 — Backup

Backup job thành công nhưng restore drill chưa từng chạy. Control đang ở tầng nào?

**Đáp án:** Existence/operational execution có một phần evidence; effectiveness chưa được chứng minh. Cần restore test theo RPO/RTO.

### Bài 8 — Detection vs recovery

Alert oldest queue age phát đúng nhưng backlog không thể drain trước deadline. Control nào hoạt động và gap ở đâu?

**Đáp án:** Detection hoạt động; recovery/capacity/mitigation chưa đủ. Cần bounded admission, drain capacity hoặc degraded mode.

### Bài 9 — Control side effect

Circuit breaker mở toàn bộ provider calls, giảm pool saturation nhưng checkout fail nhiều hơn. Đánh giá thế nào?

**Đáp án:** Control đạt mục tiêu giảm dependency load nhưng tạo side effect lên user journey; design policy/threshold/fallback cần được review.

### Bài 10 — Bypass

On-call dùng manual retry ngoài retry budget vì runbook hướng dẫn như vậy. Có nên kết luận operator làm sai?

**Đáp án:** Không vội. Kiểm tra runbook, quyền, state visibility, áp lực incident và vì sao đường bypass tồn tại.

### Bài 11 — Resilience capacity

Service có capacity forecast tốt, alert đầy đủ, nhưng on-call không có quyền failover. Capability nào yếu?

**Đáp án:** Respond, đặc biệt decision rights/operability. Anticipate và monitor có thể mạnh nhưng không chuyển thành hành động.

### Bài 12 — Anticipate

Vendor sắp thay quota nhưng không có dependency review. Đây là gap nào?

**Đáp án:** Anticipate/change awareness. Cần contract/quota review và owner theo dõi.

### Bài 13 — Monitor

Dashboard CPU/Memory xanh nhưng logical payment unknown tăng. Gap?

**Đáp án:** Monitor không đo business/data state; cần logical outcome, oldest unknown age và reconciliation lag.

### Bài 14 — Learn

Near miss được ghi nhận nhưng không có action/test follow-up. Capability nào chưa hoàn chỉnh?

**Đáp án:** Learn. Cần chuyển near miss thành barrier improvement, owner và verification.

### Bài 15 — Bow-Tie

Top event là payment outcome unknown. Nêu một preventive barrier và một mitigative barrier.

**Đáp án:** Preventive: stable idempotency reference và retry budget. Mitigative: durable pending state, quarantine và reconciliation.

### Bài 16 — Fault tree

Pool exhaustion cần provider latency cao AND retry amplification trong mô hình giả định. Có thể nhân xác suất hai event ngay không?

**Đáp án:** Không nếu chưa chứng minh independence và logic. Hai event có thể phụ thuộc nhau; cần model và dữ liệu phù hợp.

### Bài 17 — Resilience debt

Temporary concurrency cap đã tồn tại sáu tháng, không owner/expiry. Rủi ro?

**Đáp án:** Resilience/operational debt. Có thể che systemic capacity weakness và tạo behavior drift; gán owner, review, expiry và systemic action.

### Bài 18 — MTTR

Service hồi phục trong 10 phút nhưng data reconciliation mất 4 giờ. Chỉ báo MTTR 10 phút có đầy đủ không?

**Đáp án:** Không. Tách time to contain, service restore và data recovery/reconciliation.

### Bài 19 — Game day

Game day chỉ xác nhận alert phát. Có đủ kiểm tra resilience không?

**Đáp án:** Không. Cần kiểm tra detection-to-response, mitigation, data invariants, recovery và common dependencies theo failure path.

### Bài 20 — Barrier portfolio

Postmortem đề xuất thêm dashboard sau khi alert phát muộn. Còn câu hỏi nào cần đặt trước khi kết thúc?

**Đáp án:** Vì sao detection trễ; prevention có giới hạn failure không; mitigation có cô lập blast radius không; recovery có đủ capacity/correctness không; dashboard mới có actionable/no-data handling và owner không.

## 31. Kết luận

**Phân tích các lớp phòng vệ và khả năng phục hồi giúp hiểu vì sao một trigger có thể vượt qua nhiều controls và biến thành impact kéo dài.** Bắt đầu bằng failure path thực tế, xác định top event, trigger, propagation và consequences. Lập bản đồ preventive, detective, mitigative, recovery và operational barriers; đánh giá từng barrier theo existence, design, execution và effectiveness.

Đừng chỉ đếm control hoặc tìm một root cause duy nhất. Kiểm tra coverage, timing, operability, side effects, bypass và common-cause failures. Dùng Swiss Cheese, Bow-Tie, Fault Tree hoặc Event Tree để cấu trúc phân tích, không tạo xác suất giả khi assumptions chưa đủ. Đánh giá resilience qua khả năng anticipate, monitor, respond và learn; kiểm tra cả near miss, control drift, capacity và decision rights.

Một postmortem tốt tạo ra improvement portfolio cân bằng nhiều lớp. Mỗi action cần outcome, owner và cách xác minh; interim control cần expiry; game day cần kiểm tra interactions và invariants; recovery phải bao gồm user journey lẫn data correctness. Mục tiêu là xây hệ thống có nhiều hàng rào thực sự độc lập và có thể vận hành, đồng thời có năng lực thích nghi và phục hồi khi các giả định ban đầu không còn đúng.
