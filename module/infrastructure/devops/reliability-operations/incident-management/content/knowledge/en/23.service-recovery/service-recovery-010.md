# Xác định điều kiện quay lại phương án giảm thiểu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **phương án giảm thiểu đang bảo vệ dịch vụ**, **thử nghiệm phục hồi** và **khôi phục hoàn toàn**; xác định rõ trạng thái an toàn cần quay lại khi thử nghiệm phục hồi gây suy giảm.
- Xác định các điều kiện quay lại mitigation từ mức độ ảnh hưởng người dùng, SLI/SLO, error budget burn, saturation, dependency, data correctness, security và phạm vi rollout.
- Thiết kế **rollback/return criteria** có ngưỡng, thời gian duy trì, cohort, nguồn đo, owner và hành động cụ thể; tách hard stop khỏi điều kiện thống kê cần thêm mẫu.
- Phân biệt rollback, roll-forward, failback, feature disable, traffic shift, rate limiting và compensation; chọn hành động tương thích với trạng thái dữ liệu và side effects.
- Thử nghiệm phục hồi theo canary/staged rollout, tăng traffic từng nấc và giữ một đường quay về known-safe mitigation đã được kiểm chứng.
- Tránh flapping bằng hysteresis, cooldown và cửa sổ đánh giá; không dùng các cơ chế này để trì hoãn phản ứng với hard safety breach.
- Xác minh phương án giảm thiểu thực sự có hiệu lực sau khi quay lại, theo dõi residual và quyết định thử lại, giữ mitigation hay bàn giao.
- Điều phối quyết định trong Incident Command, truyền thông chính xác và cập nhật runbook/postmortem cho **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao cần xác định trước điều kiện quay lại phương án giảm thiểu?

Trong một incident thanh toán, đội đã khôi phục API bằng cách giảm concurrency của worker reconciliation và giới hạn một số chức năng phụ. Sau 30 phút, các chỉ số chính ổn định. Đội bắt đầu tăng concurrency và bật lại chức năng đã tắt. Khi traffic tăng, DB pool wait tăng nhanh, provider trả 429 và checkout latency vượt ngưỡng.

Nếu đội không có tiêu chí quay lại mitigation, họ có thể tiếp tục thử tăng tải vì nghĩ rằng “chỉ cần thêm vài phút là ổn”, hoặc tranh luận về việc ai có quyền dừng. Trong lúc đó, phạm vi ảnh hưởng mở rộng và phương án bảo vệ trước đó đã không còn được giữ sẵn.

**Quay lại phương án giảm thiểu** là hành động đưa dịch vụ về trạng thái vận hành đã được xác định là an toàn hơn khi một bước phục hồi hoặc một thay đổi mới làm tăng rủi ro vượt ngưỡng chấp nhận. Tùy tình huống, hành động có thể là:
- Giảm traffic về mức đã kiểm chứng.
- Tắt lại feature hoặc consumer vừa được bật.
- Khôi phục rate limit/concurrency cap trước đó.
- Chuyển traffic về region/cluster đang ổn định.
- Dùng degraded mode hoặc read-only mode.
- Tạm dừng batch/replay/worker gây cạnh tranh tài nguyên.
- Revert artifact/configuration nếu tương thích dữ liệu và có thể thực hiện an toàn.
- Giữ nguyên hệ thống đang chạy và dùng roll-forward/fix-forward nếu rollback tạo rủi ro lớn hơn.

Mitigation có thể không khôi phục mọi chức năng. Nó được chọn vì bảo vệ được những journey quan trọng trong khi giới hạn tác động. Khi thử nghiệm recovery, đội cần biết **điểm quay về**, điều kiện kích hoạt và cách xác minh đã quay về thành công.

Trong chương **Phục hồi dịch vụ**, quyết định này có bốn mục tiêu:

1. **Giới hạn tác động:** ngăn recovery attempt làm sự cố lan rộng hoặc tái diễn.
2. **Bảo vệ trạng thái dữ liệu:** tránh rollback gây mất dữ liệu đã commit, duplicate side effect hoặc phá schema compatibility.
3. **Khôi phục known-safe state:** đưa traffic/configuration/workload về trạng thái có bằng chứng an toàn.
4. **Giữ quyền chủ động:** IC và đội thực thi có trigger, owner, hành động và tiêu chí xác nhận rõ ràng.

> **Nguyên tắc:** Trước khi thử phục hồi, phải biết điều gì sẽ khiến đội dừng, phương án giảm thiểu nào sẽ được kích hoạt, ai thực hiện và tín hiệu nào chứng minh mitigation đã có hiệu lực trở lại.

### 1.1. Mitigation, recovery và rollback là các trạng thái khác nhau

| Trạng thái | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Mitigated** | Giảm tác động hiện tại bằng một cấu hình/workload đã biết | Tắt feature lỗi, giới hạn worker, chuyển traffic |
| **Recovery candidate** | Một thay đổi đang được thử để tiến gần trạng thái bình thường | Bật lại 5% traffic, nâng concurrency một nấc |
| **Observing** | Đánh giá thay đổi trong scope và cửa sổ đã định | Theo dõi SLI, dependency, business outcomes |
| **Recovered** | Tiêu chí phục hồi đã đạt trong phạm vi xác định | Traffic và business outcomes ổn định |
| **Return to mitigation** | Dừng recovery candidate và đưa dịch vụ về known-safe mitigation | Tắt lại feature, giảm traffic, khôi phục cap |
| **Re-plan** | Chọn cách phục hồi khác sau khi đã ổn định | Roll-forward fix, thay đổi thứ tự rollout |

Rollback không phải lúc nào cũng là “cài lại phiên bản trước”. Nếu migration đã thay đổi schema hoặc side effect đã xảy ra, revert binary có thể gây lỗi dữ liệu. Mục tiêu là quay về trạng thái an toàn; kỹ thuật thực hiện có thể là rollback, roll-forward hoặc chuyển chế độ.

### 1.2. Phải xác định trạng thái quay về trước khi bắt đầu recovery

Một recovery plan nên ghi:
- Mitigation baseline/version/configuration đang hoạt động.
- Traffic split, concurrency/rate cap, feature flags và worker state.
- Những dependency đang được bảo vệ.
- Dữ liệu/schema đã thay đổi và khả năng tương thích ngược.
- Các side effects có thể không đảo ngược.
- Lệnh/thao tác đưa hệ thống về mitigation.
- Owner, quyền thực hiện và observer.
- Thời gian dự kiến để mitigation có hiệu lực.
- Tín hiệu xác nhận trạng thái an toàn đã trở lại.

Nếu không có trạng thái quay về có thể tái lập, đội chưa sẵn sàng mở rộng recovery.

## 2. Phân loại trigger quay lại mitigation

### 2.1. Hard safety triggers

Đây là các điều kiện cần hành động ngay theo policy, không chờ đủ số mẫu hoặc hết cửa sổ:
- Duplicate payment/charge/refund hoặc side effect tài chính không được phép.
- Wrong-tenant access, data leakage hoặc authorization bypass.
- Mất dữ liệu đã commit, corruption hoặc sai lệch ledger nghiêm trọng.
- Ghi đè state mới bằng event cũ hoặc vi phạm ordering gây hậu quả nghiệp vụ.
- Worker cũ tiếp tục ghi sau khi mất lease/fencing token.
- Recovery change mở rộng blast radius vượt giới hạn đã duyệt.
- Mất khả năng kiểm soát traffic/worker hoặc không thể dừng thay đổi.
- Safety control, audit hoặc telemetry trọng yếu mất trong khi tiếp tục recovery sẽ tạo rủi ro không thể đánh giá.

Khi hard trigger xảy ra:
1. Dừng bước recovery đang mở rộng.
2. Kích hoạt mitigation đã định.
3. Bảo toàn evidence và trạng thái liên quan.
4. Xác minh mitigation có hiệu lực.
5. Mở nhánh xử lý data/security/payment nếu cần.

Không đợi hai cửa sổ 5 phút nếu đã xác nhận duplicate charge hoặc truy cập sai tenant.

### 2.2. User-impact triggers

Các tín hiệu người dùng có thể kích hoạt quay lại mitigation:
- SLI/SLO vượt ngưỡng dừng đã định.
- Error budget burn tăng nhanh hơn mức chấp nhận.
- Latency p95/p99 vượt ngưỡng trong số cửa sổ liên tiếp đã chọn.
- Tỷ lệ timeout, failed checkout, login failure hoặc request rejection tăng.
- Một cohort/region quan trọng suy giảm dù aggregate toàn hệ thống vẫn tốt.
- Admission control từ chối quá nhiều traffic mới.
- Business deadline bị vi phạm hoặc kết quả cuối giảm dưới ngưỡng.

Cần ghi denominator và scope. SLI 99,9% trên traffic còn lại có thể che việc hệ thống từ chối 30% requests trước khi chúng vào service. Đo cả successful service lẫn rejected/deferred demand.

### 2.3. Capacity và dependency triggers

Một recovery attempt có thể làm hệ thống quá tải trước khi user SLI xấu:
- DB pool wait, lock wait hoặc active connections vượt guardrail.
- CPU, memory, thread pool, file descriptors hoặc network saturation.
- Provider 429/5xx, quota exhaustion hoặc Retry-After tăng.
- Queue age, in-flight age, retry backlog hoặc DLQ tăng nhanh.
- Circuit breaker mở liên tục.
- Cache miss/origin load tăng bất thường.
- Autoscaling không theo kịp hoặc failover làm nóng dependency còn lại.

Đây là leading signals. Nếu đã biết một mức saturation sẽ nhanh chóng gây lỗi người dùng, trigger có thể được đặt trước khi SLI vượt ngưỡng.

### 2.4. Data và business correctness triggers

Không chỉ latency mới quyết định quay lại mitigation. Ví dụ:
- Order state transition không hợp lệ.
- Inventory âm hoặc reservation/release không khớp.
- Payment provider và local ledger không reconcile.
- Event sequence bị đảo.
- Backfill/replay tạo duplicate hoặc bỏ sót operation.
- Export count/checksum không khớp.
- Một business outcome chưa mature nhưng recovery plan định mở rộng bước tiếp theo.

Một số sai lệch có thể được cô lập theo cohort. Nếu không có cách cô lập đáng tin cậy, dừng toàn bộ recovery step liên quan và giữ mitigation.

### 2.5. Operational-control triggers

Quay lại mitigation cũng có thể cần thiết khi:
- Không xác định được phiên bản/config thực tế đang chạy.
- Rollout propagation không đồng nhất.
- Không có người có quyền thực hiện thao tác dừng.
- Dashboard/telemetry không đủ để đánh giá recovery candidate.
- Rollback path đã bị thay đổi hoặc không còn dùng được.
- Handoff/communication không rõ ai đang điều phối.
- Một thay đổi khác đồng thời làm mất khả năng quy kết tác động.

Thiếu bằng chứng không có nghĩa là hệ thống đang lỗi; nhưng cũng không phải cơ sở để tiếp tục mở rộng một thay đổi rủi ro.

## 3. Viết điều kiện quay lại thành tiêu chí có thể hành động

### 3.1. Một trigger phải có đủ sáu thành phần

| Thành phần | Câu hỏi |
| --- | --- |
| **Signal** | Metric/event nào kích hoạt? |
| **Scope** | Service, region, route, tenant, version hay job class nào? |
| **Threshold** | Ngưỡng cụ thể là bao nhiêu? |
| **Duration/sample** | Hard trigger ngay hay cần số cửa sổ/mẫu? |
| **Action** | Ai dừng gì và quay về mitigation nào? |
| **Verification** | Tín hiệu nào xác nhận mitigation đã có hiệu lực? |

Ví dụ chưa đủ: “Nếu latency xấu thì rollback.”

Ví dụ có thể thực hiện:
- “Nếu checkout p99 vượt 900 ms trong hai cửa sổ 3 phút liên tiếp ở canary cohort, dừng traffic ramp, chuyển canary về 0% và giữ feature flag tắt; nếu p99 vượt 1.500 ms ở bất kỳ cửa sổ nào, thực hiện ngay.”
- “Nếu provider 429 vượt 5% trong 2 phút hoặc Retry-After vượt 30 giây, giảm worker concurrency về mức mitigation đã ghi và tạm dừng replay lane.”
- “Nếu xuất hiện một duplicate capture đã xác nhận, dừng toàn bộ capture replay, giữ operation ở UNKNOWN/incident review và đối soát provider trước khi tiếp tục.”

Các ngưỡng là ví dụ đào tạo; production phải dùng SLO, capacity test, provider contract và business risk thực tế.

### 3.2. Tách hard trigger và statistical trigger

| Loại | Ví dụ | Cách phản ứng |
| --- | --- | --- |
| Hard trigger | Duplicate charge, wrong-tenant access, committed data loss | Dừng ngay, kích hoạt mitigation/safety procedure |
| Fast operational trigger | DB pool wait vượt hard cap, provider quota cạn | Dừng ramp hoặc giảm tải theo runbook |
| Statistical trigger | p99 xấu trong 2–3 cửa sổ, error rate tăng | Xem scope/sample, rồi HOLD/return theo tiêu chí |
| Trend trigger | Queue age tăng liên tục, retry amplification đi lên | Dừng tăng tải, xác minh xu hướng và capacity |
| Missing-evidence trigger | Telemetry trọng yếu mất, rollout state không rõ | HOLD; không mở rộng recovery cho đến khi có bằng chứng |

Không đặt cùng một logic “hai cửa sổ liên tiếp” cho tất cả trigger. Điều kiện an toàn phải được xử lý tức thời.

### 3.3. Dùng cả ngưỡng tuyệt đối và thay đổi so với baseline

Ngưỡng tuyệt đối hữu ích khi có SLO/capacity limit. Mức thay đổi so với baseline giúp phát hiện bất thường sớm:
- p99 tăng gấp 2 lần baseline.
- DB pool wait tăng 4 lần so với cùng giờ.
- Provider 429 tăng 3 lần so với cohort trước.
- Queue age tăng liên tục dù arrivals không đổi.

Dùng baseline tương đương về giờ, traffic mix, region, route và tenant tier. Không so peak với off-peak hoặc cohort khác nhau.

### 3.4. Xác định blast radius và mức độ tự động hóa

Một trigger cần nói rõ:
- Chỉ dừng canary hay tắt feature toàn bộ?
- Chỉ pause một queue hay tất cả worker pools?
- Chuyển traffic về một region hay giảm tổng traffic?
- Có tự động rollback hay cần IC phê duyệt?
- Hành động nào có thể thực hiện tự động vì reversible, hành động nào cần người duyệt?
- Có nguy cơ action tự động làm tăng tải ở dependency khác không?

Tự động hóa chỉ phù hợp khi trigger tin cậy, action reversible, scope rõ và đã thử nghiệm. Hard safety automation phải được thiết kế để fail-safe, có audit và không phụ thuộc duy nhất vào dashboard có thể mất dữ liệu.

## 4. Thiết kế known-safe mitigation và đường quay về

### 4.1. Mitigation baseline

Một mitigation baseline phải được mô tả bằng trạng thái thực tế, không phải câu “quay lại như cũ”. Ghi:
- Artifact/build/version.
- Feature flags.
- Traffic routing/split.
- Worker concurrency/rate limits.
- Queue pause/resume state.
- DB pool/resource limits.
- Dependency/provider budgets.
- Region/zone health và failover state.
- Schema/data compatibility.
- Những tính năng đang degraded/disabled.

Lưu bằng chứng cấu hình trước khi recovery attempt. Nếu baseline thay đổi giữa incident, ghi version mới và lý do.

### 4.2. Đường quay về có thể thực thi

Mỗi hành động quay về cần có:
1. Trigger và người có quyền kích hoạt.
2. Thứ tự các bước để tránh race.
3. Lệnh/API/configuration action hoặc thao tác đã được kiểm thử.
4. Phạm vi áp dụng và thời gian propagation.
5. Điều kiện dừng nếu chính thao tác quay về thất bại.
6. Cách xác minh actual state.
7. Cách xử lý partial rollback.
8. Owner của dependency và data reconciliation.

Không chỉ kiểm tra command trả success. Xác minh traffic thực tế, effective config, worker state và business outcomes.

### 4.3. Rollback, roll-forward hay chuyển mode?

| Tình huống | Lựa chọn thường phù hợp | Lý do cần cân nhắc |
| --- | --- | --- |
| Feature flag mới gây lỗi, không có side effect irreversible | Tắt flag/quay về mitigation | Reversible và scope rõ |
| Binary mới lỗi, schema tương thích ngược | Rollback artifact | Phiên bản trước có thể chạy an toàn |
| Schema migration đã destructive | Roll-forward hoặc compatibility fix | Binary cũ có thể không đọc schema mới |
| Dữ liệu đã ghi sai | Dừng writes liên quan, reconcile/repair | Rollback binary không sửa dữ liệu |
| Provider quá tải do worker | Giảm/pause worker và tuân quota | Revert code không giải quyết quota tức thời |
| Một region lỗi, region còn lại khỏe | Traffic shift/failover có kiểm soát | Phải kiểm tra capacity region nhận tải |
| Side effect đã commit bên ngoài | Reconcile/compensation được duyệt | Không thể “rollback” giao dịch bên ngoài bằng đổi config |
| Không rõ actual state | HOLD, đóng băng rollout và điều tra | Không tiếp tục thay đổi trong trạng thái mù |

Rollback là một phương án kỹ thuật, không phải mục tiêu tự thân. Chọn hành động làm giảm rủi ro nhanh nhất mà vẫn giữ tính đúng của dữ liệu.

### 4.4. Kiểm tra compatibility trước rollback

Trước khi revert artifact hoặc schema-dependent config:
- Binary cũ có đọc được schema hiện tại không?
- Event/message mới có được consumer cũ hỗ trợ không?
- Feature flag đã tạo dữ liệu ở format mới chưa?
- Có migration đã xóa/đổi field không?
- Side effect đã phát ra ngoài hệ thống chưa?
- Có write path nào vẫn chạy trong lúc rollback không?
- Có cần drain/pause worker trước khi chuyển version?
- Có thể revert một phần mà tạo mixed-version incompatibility không?

Nếu compatibility không được xác nhận, ưu tiên pause/limit/disable feature hoặc roll-forward fix đã kiểm thử.

## 5. Thử phục hồi theo từng nấc, giữ mitigation làm đường lui

### 5.1. Staged recovery

Một quy trình mẫu:
1. Giữ mitigation baseline và xác minh trạng thái.
2. Chọn một thay đổi nhỏ có giả thuyết cụ thể.
3. Áp dụng cho canary/cohort giới hạn.
4. Xác minh T_effective và telemetry coverage.
5. Quan sát fast signals, service SLI, business outcomes và safety gates.
6. ADVANCE một nấc khi exit criteria đạt.
7. HOLD nếu chưa đủ mẫu hoặc outcome chưa mature.
8. RETURN TO MITIGATION nếu trigger vi phạm.
9. Đối soát kết quả và cập nhật recovery plan trước khi thử lại.

```mermaid
stateDiagram-v2
    [*] --> MITIGATED: known-safe baseline verified
    MITIGATED --> RECOVERY_CANDIDATE: IC approves scoped change
    RECOVERY_CANDIDATE --> OBSERVING: T_effective confirmed
    OBSERVING --> NEXT_STAGE: gates pass and sample matures
    NEXT_STAGE --> RECOVERY_CANDIDATE: next rollout step
    NEXT_STAGE --> RECOVERED: all scoped exit criteria pass
    RECOVERY_CANDIDATE --> RETURNING: hard or quantitative trigger
    OBSERVING --> RETURNING: regression or safety trigger
    RETURNING --> VERIFYING_MITIGATION: stop rollout and apply baseline
    VERIFYING_MITIGATION --> MITIGATED: actual state and outcomes verified
    VERIFYING_MITIGATION --> SAFE_FORWARD_STATE: baseline cannot be restored safely
    MITIGATED --> REPLAN: evidence and root cause reviewed
    SAFE_FORWARD_STATE --> REPLAN
    REPLAN --> RECOVERY_CANDIDATE: new hypothesis and approval
    RECOVERED --> [*]
```

Không thực hiện nhiều thay đổi không liên quan cùng lúc. Nếu có thể, mỗi nấc chỉ thay đổi một biến chính để xác định tác động.

### 5.2. Canary và traffic ramp

Ví dụ tỷ lệ traffic đào tạo:
- 1% canary.
- 5%.
- 10%.
- 25%.
- 50%.
- 100%.

Tỷ lệ này không phải chuẩn. Cỡ canary phải đủ mẫu để quan sát và đủ nhỏ để giới hạn blast radius. Một canary 1% trên dịch vụ low-volume có thể không tạo đủ requests; khi đó cần synthetic test hoặc một cohort được chọn có kiểm soát.

Mỗi nấc cần:
- Thời gian quan sát tối thiểu phù hợp.
- Sample/denominator.
- Cohort/control comparison.
- Hard gates.
- Owner và decision time.
- Trigger quay về mitigation.
- Thời gian propagation và xác minh.

### 5.3. Không tăng nhiều nguồn tải cùng lúc

Khi phục hồi worker, tránh đồng thời:
- Tăng concurrency.
- Bỏ rate limit.
- Bật replay backlog.
- Bật feature mới.
- Chuyển traffic sang region vừa failover.

Các thay đổi này có thể cộng dồn và tạo một tải lớn hơn khả năng dependency. Tăng từng yếu tố hoặc dùng một kế hoạch capacity đã được kiểm chứng.

### 5.4. Giữ đường lui sẵn sàng trong suốt rollout

Trước mỗi nấc:
- Xác minh mitigation vẫn có thể tái kích hoạt.
- Kiểm tra quyền và người trực có mặt.
- Không xóa config/artifact baseline trước khi hết cửa sổ.
- Giữ feature flag/traffic routing control hoạt động.
- Kiểm tra queue/worker có thể pause an toàn.
- Xác định partial rollout behavior.
- Ghi lại T_apply/T_effective và rollback time.

Không dọn artifact, xóa flag hoặc bỏ runbook mitigation chỉ vì một canary xanh.

## 6. Hysteresis, cooldown và tránh flapping

### 6.1. Vì sao hệ thống có thể flapping?

Nếu trigger bật ở p99 > 500 ms và cho phép tiếp tục khi p99 < 500 ms, một metric dao động quanh 500 ms có thể làm đội liên tục:
- Bật recovery.
- Dừng recovery.
- Quay lại mitigation.
- Thử recovery lại.
- Lặp lại cùng thay đổi mà không hiểu nguyên nhân.

Điều này tạo nhiều config churn, làm khó phân tích và có thể tăng outage.

### 6.2. Dùng hysteresis

Hysteresis đặt ngưỡng vào và ngưỡng thoát khác nhau. Ví dụ:
- RETURN TO MITIGATION nếu p99 vượt 900 ms trong 2 cửa sổ 3 phút.
- Chỉ xem xét recovery lại khi p99 dưới 500 ms trong 3 cửa sổ liên tiếp và dependency headroom đạt.
- Không quay lại recovery chỉ vì một mẫu đơn lẻ giảm dưới 500 ms.

Các con số là ví dụ; threshold phải được lấy từ SLO và capacity thực.

### 6.3. Cooldown có giới hạn

Sau khi quay lại mitigation:
- Chờ propagation và xác minh trạng thái.
- Không thử lại cùng thay đổi ngay lập tức.
- Thu thập evidence về nguyên nhân regression.
- Chỉ mở recovery attempt mới khi có hypothesis hoặc thay đổi điều kiện.
- Đặt review time để tránh giữ trạng thái chờ vô hạn.

Cooldown không áp dụng để trì hoãn hard safety action. Nó ngăn thử đi thử lại một recovery step chưa được sửa.

### 6.4. Hysteresis không thay thế hard stop

Một duplicate payment hoặc data corruption không cần chờ hai cửa sổ. Hysteresis chỉ phù hợp với tín hiệu nhiễu/dao động có thể đánh giá theo thời gian. Hard safety trigger phải có đường phản ứng riêng, tức thời.

## 7. Định lượng ngưỡng theo SLI, burn rate và capacity

### 7.1. SLI theo cohort

Tính success rate trên cùng một cohort và cùng semantics:
- Successful eligible requests / total eligible requests.
- Không đưa rejected/deferred demand ra ngoài denominator mà không báo cáo.
- Business outcome chỉ tính khi mature.
- Tách route/region/tenant tier nếu rủi ro khác nhau.

Ví dụ:
- Baseline checkout SLI 99,8%.
- Canary checkout SLI 98,9% trong hai cửa sổ đủ mẫu.
- Control cohort vẫn 99,7%.

Sự chênh lệch và scope có thể là trigger quay lại mitigation dù aggregate vẫn đạt 99,5%.

### 7.2. Error budget burn rate

Burn rate đo tốc độ tiêu thụ error budget so với tốc độ cho phép trong cửa sổ SLO. Dùng nhiều cửa sổ:
- Cửa sổ ngắn phát hiện tác động mạnh tức thời.
- Cửa sổ dài tránh phản ứng quá mức với một spike nhỏ.
- Hard user-impact threshold vẫn có ưu tiên cao hơn thống kê burn.

Không copy ngưỡng burn rate từ dịch vụ khác; phụ thuộc SLO window, budget và impact.

### 7.3. Capacity guardrails

Đặt ngưỡng dưới điểm saturation đã biết:
- DB connection/pool wait.
- CPU/memory/GC.
- Provider quota/429.
- Queue age/in-flight.
- Worker concurrency và retry amplification.
- Region failover headroom.

Recovery có thể làm SLI chưa xấu ngay nhưng tiêu thụ hết headroom. Nếu không còn khả năng hấp thụ burst/failover, dừng ramp trước khi người dùng bị ảnh hưởng.

### 7.4. So sánh canary với control

Nếu có control cohort:
- So cùng thời gian và workload.
- Cùng route/region/tenant tier.
- Theo dõi difference in error rate/latency.
- Ghi traffic split và sample.
- Đảm bảo control không bị ảnh hưởng bởi shared dependency của canary.

Canary/control cùng dùng DB pool chung không phải hai nhóm độc lập hoàn toàn. Khi canary làm DB bão hòa, control cũng bị ảnh hưởng; theo dõi resource-level signals để tránh đánh giá sai.

## 8. Quyền quyết định và phối hợp Incident Command

### 8.1. Ai có quyền kích hoạt quay về mitigation?

Quy trình phải xác định:
- IC có quyền ra lệnh dừng rollout/return to mitigation.
- Executor có quyền thực hiện action đã duyệt.
- Technical lead có thể kích hoạt hard stop theo runbook nếu không thể chờ IC.
- Business/data/security owner tham gia khi side effects hoặc dữ liệu nhạy cảm liên quan.
- Người quan sát độc lập xác nhận trạng thái thực tế.

Không để một kỹ sư phải tự tranh luận quyền dừng khi hard trigger đã xảy ra.

### 8.2. Ma trận trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident Commander | Chốt trigger, scope, quyết định, escalation và communication |
| Technical/Operations Lead | Đánh giá trạng thái, đề xuất action, xác minh effective state |
| Executor | Thực hiện stop/rollback/traffic shift theo runbook |
| Signal Owner | Theo dõi metrics, coverage, cohort và cảnh báo |
| Business/Data Owner | Xác nhận business correctness và residual |
| Security/Payment SME | Xử lý hard safety/data/financial events |
| Scribe | Ghi T_apply/T_effective, trigger, decision, evidence |
| Observer | Đối chiếu actual state độc lập sau hành động |

### 8.3. Quy trình ra quyết định

1. Nêu tín hiệu, scope, thời điểm và độ tin cậy.
2. Đối chiếu trigger đã duyệt; xác định hard hay statistical.
3. Xác định blast radius nếu tiếp tục.
4. Chọn mitigation action và thứ tự thực hiện.
5. IC ra lệnh; executor thực hiện và ghi T_apply.
6. Signal owner xác minh T_effective và actual state.
7. Đối chiếu user/business outcomes và residual.
8. IC quyết định giữ mitigation, re-plan hoặc kết thúc incident.

Nếu action tự động đã được phê duyệt và hard trigger xảy ra, hệ thống có thể kích hoạt ngay; IC vẫn cần được thông báo và giữ quyền điều phối.

## 9. Case study giả định: quay lại mitigation khi tăng tải worker gây regression

> **Dịch vụ, số liệu, ngưỡng và thời gian trong case này là giả định đào tạo.** Không dùng làm SLO hoặc policy mặc định.

### 9.1. Bối cảnh

Một dịch vụ checkout gặp DB pool exhaustion do worker reconciliation chạy đồng thời với traffic mới. Đội đã mitigation bằng cách:
- Giảm worker concurrency từ 80 xuống 20.
- Giới hạn provider calls ở 40 requests/giây.
- Tạm dừng một replay lane.
- Giữ checkout traffic ở mức bình thường có kiểm soát.

Sau 20 phút, checkout SLI và DB pool wait ổn định. Đội thử phục hồi bằng cách tăng concurrency worker từ 20 lên 35.

### 9.2. Baseline và trigger được duyệt

Mitigation baseline:
- Worker concurrency = 20.
- Provider rate cap = 40 rps.
- Replay lane = PAUSED.
- Checkout traffic = 100% trong giới hạn admission control đã định.
- DB pool wait p95 dưới 25 ms.

Recovery trigger:
- DB pool wait p95 > 60 ms trong 2 cửa sổ 2 phút: dừng ramp và quay về concurrency 20.
- Checkout p99 > 900 ms trong 2 cửa sổ 2 phút: quay về mitigation.
- Checkout p99 > 1.500 ms bất kỳ lúc nào: hard fast stop.
- Provider 429 > 5% trong 2 phút: giảm/pause worker.
- Duplicate payment hoặc ledger mismatch nghiêm trọng: hard stop ngay.

Recovery exit:
- Concurrency 35 được giữ qua cửa sổ quan sát đã định.
- Checkout SLI >= 99,5%, p99 <= 700 ms.
- DB pool wait p95 <= 35 ms.
- Provider 429 trong budget.
- Retry amplification không tăng và không có correctness issue.

### 9.3. Diễn biến thử nghiệm

| Thời điểm | Hành động/tín hiệu | Kết quả |
| --- | --- | --- |
| 10:00 | Mitigation baseline ổn định | Concurrency 20; DB wait p95 18 ms |
| 10:20 | Bắt đầu recovery step | Tăng concurrency lên 35 |
| 10:22 | DB wait p95 | 42 ms; còn dưới trigger |
| 10:24 | DB wait p95 | 67 ms; cửa sổ đầu vượt 60 ms |
| 10:26 | DB wait p95 | 72 ms; cửa sổ thứ hai vượt 60 ms |
| 10:26 | IC kích hoạt RETURN TO MITIGATION | Dừng ramp; executor đưa concurrency về 20 |
| 10:27 | Provider 429 | 6,2%; pause replay lane đã được giữ |
| 10:29 | Config effective | Worker concurrency 20 trên toàn bộ scope |
| 10:32 | DB wait p95 | 24 ms, xu hướng giảm |
| 10:35 | Checkout p99 | 520 ms; SLI 99,7% |
| 10:40 | Business outcomes | Không phát hiện ledger mismatch/duplicate trong scope đã mature |
| 10:45 | IC review | Giữ mitigation, không thử tăng concurrency lại |

Tại 10:26, hai cửa sổ DB pool wait liên tiếp vượt ngưỡng đã duyệt. Đội dừng recovery dù checkout p99 chưa vượt hard threshold. Đây là leading signal cho thấy capacity headroom đang bị tiêu thụ.

### 9.4. Xác minh đã quay về mitigation

Không chỉ kiểm tra lệnh set concurrency trả success. Đội xác minh:
- Tất cả worker instances đang ở concurrency 20.
- Replay lane vẫn PAUSED.
- Provider rate cap vẫn 40 rps.
- DB pool wait p95 trở về 24 ms.
- Checkout p99/SLI đạt.
- Không có worker cũ hoặc config drift giữ concurrency 35.
- Business outcomes và ledger trong cohort đã mature không có sai lệch mới.

T_apply của hành động quay về là 10:26; T_effective là 10:29 sau propagation. Cửa sổ xác minh mitigation bắt đầu từ 10:29, không phải 10:26.

### 9.5. Quyết định sau khi quay về

IC giữ mitigation và chuyển recovery sang RE-PLAN. Đội điều tra:
- Worker class nào tạo DB query nặng?
- Connection pool có được chia sẻ với checkout?
- Provider 429 có làm retry amplification tăng?
- Concurrency 35 có được test dưới traffic peak không?
- Có thể tách pool/bulkhead hoặc giảm cost mỗi job không?

Recovery attempt tiếp theo cần thay đổi giả thuyết, ví dụ giới hạn DB-heavy worker riêng hoặc tối ưu query, sau đó canary lại. Không thử tăng concurrency 35 lần nữa khi chưa thay đổi điều kiện gây regression.

### 9.6. Timeline và số liệu tổng hợp

Giả định quan sát trước recovery có 12.000 checkout requests trong 20 phút, 11.970 on-time:

```text
Baseline SLI = 11,970 / 12,000 * 100 = 99.75%
```

Trong cửa sổ recovery 6 phút:
- 3.600 requests.
- 3.540 on-time.
- SLI = 3.540 / 3.600 = 98,33%.
- DB pool wait p95 vượt 60 ms trong hai cửa sổ 2 phút.
- Provider 429 đạt 6,2%.

Sau khi mitigation effective, cửa sổ 10 phút:
- 6.000 requests.
- 5.982 on-time.
- SLI = 5.982 / 6.000 = 99,70%.
- p99 = 520 ms.
- DB pool wait p95 = 24 ms.
- Không có hard correctness trigger trong cohort mature.

Các số liệu cho thấy recovery candidate gây regression, còn mitigation baseline khôi phục behavior trong scope đã kiểm tra. Chúng không chứng minh nguyên nhân gốc đã được sửa; vì vậy IC giữ mitigation và re-plan.

### 9.7. Truyền thông

**Khi dừng recovery:**

> Khi tăng tải worker, thời gian chờ cơ sở dữ liệu vượt ngưỡng đã xác định trong hai cửa sổ liên tiếp. Đội đã dừng bước phục hồi và đưa worker về mức giới hạn trước đó để bảo vệ giao dịch checkout. Chúng tôi đang kiểm tra chi phí xử lý và giới hạn tài nguyên trước lần thử tiếp theo.

**Khi mitigation đã được xác minh:**

> Worker đã trở lại mức concurrency an toàn và các chỉ số checkout/cơ sở dữ liệu đã về trong ngưỡng quan sát. Dịch vụ tiếp tục hoạt động với một số tác vụ nền bị giới hạn; đội đang lập kế hoạch phục hồi tiếp theo sau khi xử lý nguyên nhân gây quá tải.

## 10. Thực hiện quay lại mitigation theo từng loại thay đổi

### 10.1. Feature flag hoặc chức năng mới

- Dừng ramp và ghi cohort/version.
- Tắt flag ở đúng scope.
- Xác minh mọi instance nhận flag state.
- Kiểm tra side effects đã xảy ra trước khi tắt.
- Theo dõi request path cũ và dependency.
- Không bật lại cho đến khi có test và trigger mới.

Nếu feature đã ghi dữ liệu theo format mới, code path cũ có thể không tương thích. Cần compatibility adapter hoặc roll-forward.

### 10.2. Worker, queue và replay

- Pause replay/redrive lane.
- Giảm concurrency/rate về baseline.
- Giữ logical operation state, không ACK/skip để làm queue giảm.
- Kiểm tra in-flight jobs và worker lease.
- Reconcile UNKNOWN side effects.
- Giữ retry budget và DLQ owner.
- Xác minh foreground capacity.

Không kill worker mù khi nó đang giữa side effect; dùng graceful pause/drain hoặc fencing tùy semantics.

### 10.3. Routing, failover và region

- Dừng traffic ramp sang region mới.
- Xác minh region nhận traffic có đủ capacity.
- Shift traffic về known-good route nếu còn khỏe.
- Kiểm tra session affinity, DNS propagation và connection draining.
- Tránh failback tự động nếu region cũ vẫn suy giảm.
- Xác minh traffic distribution thực tế và dependency health.

Failback có thể tạo thêm tải vào region vừa phục hồi; cần capacity gate và staged shift.

### 10.4. Database và schema

- Dừng migration/write path gây lỗi nếu an toàn.
- Không revert schema destructive khi binary/data đã phụ thuộc.
- Giữ backup/transaction evidence.
- Dùng compatibility layer hoặc roll-forward migration đã kiểm thử.
- Đối soát dữ liệu và lock/connection state.
- Xác minh read/write paths trước khi mở traffic.

Đổi binary không tự khôi phục dữ liệu đã bị thay đổi.

### 10.5. Provider hoặc external dependency

- Giảm rate/concurrency theo quota.
- Tuân Retry-After.
- Pause noncritical workloads.
- Dùng fallback provider chỉ khi data/ordering/authorization semantics tương thích.
- Reconcile requests UNKNOWN.
- Theo dõi quota reset, circuit breaker và provider health.

Không chuyển tải sang provider dự phòng nếu chưa biết quota và failure mode của provider đó.

## 11. Khi rollback thất bại hoặc chỉ thành công một phần

### 11.1. Partial return

Một số instance có thể đã quay về mitigation, số khác vẫn chạy recovery candidate. Cần:
- Dừng mở rộng traffic.
- Xác định instance/config/version thực tế.
- Chốt một trạng thái an toàn cho từng cohort.
- Drain hoặc isolate instance lệch.
- Không cho mixed-version traffic nếu schema/protocol không tương thích.
- Ghi rõ phần chưa thể quay về.

### 11.2. Mitigation action không có hiệu lực

Nếu lệnh pause worker thành công nhưng worker vẫn xử lý:
- Kiểm tra queue lease, in-flight, consumer group và process thực tế.
- Dùng fencing/revoke token nếu cần.
- Chặn admission hoặc isolate dependency theo runbook.
- Giữ evidence trước khi force terminate.
- Escalate nếu không thể đảm bảo side effect.

Nếu traffic shift không có hiệu lực, kiểm tra DNS/cache/connection pool và load balancer state. Đừng lặp lệnh cùng một cách mà không kiểm tra effective state.

### 11.3. Khi không thể quay về trạng thái cũ

Có thể trạng thái cũ không còn khả thi vì:
- Schema đã đổi không tương thích.
- Provider đã commit side effect.
- Data migration đã hoàn tất.
- Region cũ đã mất capacity.
- Certificate/secret cũ đã hết hạn.
- Feature flag phụ thuộc dữ liệu mới.

Khi đó, chọn **safe forward state**:
- Pause writes/traffic liên quan.
- Giới hạn chức năng.
- Roll-forward fix.
- Tách cohort.
- Chuyển sang read-only/degraded mode.
- Reconcile/compensate theo business approval.

Ghi rõ đây là một mitigation mới, không gọi nhầm là rollback thành công.

## 12. Quan sát sau khi quay về mitigation

### 12.1. Xác minh actual state

Theo dõi:
- Effective config/version/feature flags.
- Traffic distribution và request volume.
- Worker concurrency, queue pause state và in-flight.
- DB/provider/resource headroom.
- SLI, latency, errors và rejected demand.
- Data correctness, operation ledger và reconciliation.
- Telemetry coverage và alert status.

Xác nhận action đã thực thi và trạng thái có hiệu lực. T_apply không bằng T_effective.

### 12.2. Cửa sổ xác minh mitigation

Cửa sổ này phải bao phủ:
- Thời gian propagation.
- Tín hiệu nhanh sau khi quay về.
- Cohort/business outcomes có maturity lag.
- Dependency retry/recovery cycle.
- Chu kỳ gây lỗi đã được biết nếu cần.

Không dùng một thời gian cố định cho mọi incident. Nếu mitigation là tắt feature có lỗi tức thời, fast window có thể đủ cho service signals nhưng business outcomes vẫn cần chờ. Nếu lỗi theo batch, phải theo dõi batch hoặc bàn giao residual.

### 12.3. Phân biệt mitigation stable và root cause fixed

- **Mitigation stable:** tác động đã được kiểm soát trong scope; dịch vụ vận hành ở degraded/limited mode.
- **Root cause fixed:** nguyên nhân đã được xử lý và kiểm chứng bằng test/evidence.
- **Recovery complete:** các chức năng/SLI/business outcomes đã trở lại tiêu chí mục tiêu.
- **Residual monitoring:** các rủi ro hoặc tác vụ còn lại đã được giao owner và ngưỡng tái mở.

Đừng tuyên bố root cause fixed chỉ vì rollback làm chỉ số xanh. Rollback có thể chỉ tránh kích hoạt đường lỗi.

## 13. Mẫu runbook và decision record

### 13.1. Mẫu YAML quay về mitigation

Mẫu dưới đây phục vụ đào tạo, không phải cấu hình production:

```yaml
service: checkout
purpose: "TRAINING_ONLY"
mitigation_baseline:
  artifact_or_version: "known-safe version/config"
  feature_flags: "recorded state"
  traffic_split: "recorded"
  worker_concurrency: "approved safe cap"
  provider_rate_limit: "approved quota"
  queue_state: "paused lanes listed"
return_triggers:
  hard:
    - duplicate_or_wrong_financial_effect
    - wrong_tenant_or_authorization_breach
    - committed_data_corruption
  quantitative:
    - signal: "checkout_p99"
      scope: "canary cohort"
      threshold: "service-defined"
      duration: "approved windows"
      action: "stop ramp and return traffic"
    - signal: "db_pool_wait_p95"
      scope: "shared database pool"
      threshold: "capacity guardrail"
      duration: "approved windows"
      action: "restore worker cap"
execution:
  stop_recovery: "freeze rollout and record actual state"
  return_action: "known-safe mitigation procedure"
  owner: "named executor"
  observer: "independent verification"
verification:
  effective_state: "config, traffic, workers, dependencies"
  business_outcomes: "mature cohort and reconciliation"
  telemetry: "coverage and freshness"
decision:
  incident_commander: "local incident policy"
  hold: "insufficient evidence"
  replan: "root cause or capacity change required"
audit:
  t_apply: "recorded"
  t_effective: "verified"
  trigger_evidence: "recorded"
  residual_owner: "required"
```

### 13.2. Mẫu decision record

```text
Incident / recovery attempt / change ID:
Current mitigation baseline and effective state:
Recovery candidate / cohort / traffic split:
Trigger signal / scope / threshold / duration:
Observed value / sample / timestamp / telemetry coverage:
Hard trigger or statistical trigger:
Blast radius if recovery continues:
Decision: ADVANCE / HOLD / RETURN TO MITIGATION / RE-PLAN:
IC / executor / observer / business or security owner:
Stop action / return action / T_apply:
T_effective / actual config / traffic / worker state:
Service SLI / dependency / capacity / business outcomes:
Data reconciliation / side effects / residual:
Mitigation verification window / result:
Next review / recovery hypothesis / re-escalation:
```

### 13.3. Mẫu rollback verification

```text
[ ] Recovery rollout stopped; no new cohort receives change.
[ ] Effective config/version/feature flag matches mitigation baseline.
[ ] Traffic routing and region distribution verified.
[ ] Worker/queue/concurrency/rate limits verified.
[ ] Dependency headroom and circuit breaker state verified.
[ ] No stale worker or config drift remains.
[ ] Business outcomes and side effects reconciled.
[ ] Telemetry coverage and alerts are healthy.
[ ] Residual work has owner and deadline.
[ ] IC records T_apply, T_effective and decision evidence.
```

## 14. Truy vấn và chỉ số minh họa

Metric và label dưới đây là ví dụ giả định. Cần xác minh metric type, semantics, scope, cardinality, scrape/ingest lag và retention trước khi dùng. Không chạy query nặng trên hệ thống đang suy giảm.

### 14.1. So sánh canary với control

```promql
sum by (cohort) (
  rate(requests_failed_total[5m])
)
/
clamp_min(
  sum by (cohort) (
    rate(requests_total[5m])
  ),
  1e-6
)
```

Canary/control phải cùng định nghĩa failure, cùng route/workload và cùng cửa sổ. Shared dependency có thể làm control bị ảnh hưởng; kết hợp resource metrics.

### 14.2. p99 theo cohort

```promql
histogram_quantile(
  0.99,
  sum by (le, cohort, route) (
    rate(request_duration_seconds_bucket[5m])
  )
)
```

Xem observation count cùng percentile. Không dùng p99 từ volume quá thấp như một hard conclusion.

### 14.3. Capacity và provider pressure

```promql
max by (pool) (
  db_pool_wait_p95_seconds
)
```

```promql
sum by (provider, outcome) (
  rate(provider_requests_total[2m])
)
```

Nếu provider metric chỉ đếm attempts, tách retry attempts khỏi logical operations. Rate tăng có thể là retry amplification chứ không phải business demand tăng.

### 14.4. Effective configuration

```promql
max by (service, region, version) (
  effective_config_generation
)
```

Metric này chỉ hữu ích nếu exporter phản ánh config đã áp dụng tại process/traffic path. Đối chiếu deployment/control plane và actual request labels; command accepted không chứng minh mọi instance đã hội tụ.

### 14.5. Tín hiệu hard safety

```promql
increase(confirmed_duplicate_financial_effect_total[5m])
```

Nếu counter tăng, kích hoạt quy trình safety tương ứng ngay; không đợi hết cửa sổ thống kê. Xác minh metric không bị reset/mất series và đối chiếu ledger.

## 15. Truyền thông và handoff

### 15.1. Khi quay lại mitigation

> Bước phục hồi vừa thử đã làm một số chỉ số tài nguyên vượt ngưỡng đã thống nhất. Đội đã dừng rollout và đưa dịch vụ về phương án giảm thiểu trước đó để bảo vệ các giao dịch đang hoạt động. Chức năng/tác vụ liên quan tiếp tục bị giới hạn trong khi nhóm kiểm tra nguyên nhân và chuẩn bị bước phục hồi tiếp theo.

### 15.2. Khi mitigation chưa thể xác minh hoàn toàn

> Các thao tác đưa cấu hình về mức giảm thiểu đã được thực hiện, nhưng một số instance/worker vẫn đang trong quá trình hội tụ. Đội đang kiểm tra trạng thái thực tế và giữ giới hạn traffic liên quan cho đến khi xác nhận toàn bộ phạm vi an toàn.

### 15.3. Khi giữ mitigation và re-plan

> Dịch vụ đang ổn định trong phương án giảm thiểu hiện tại. Lần thử phục hồi vừa rồi cho thấy giới hạn tài nguyên chưa đủ cho mức tải mục tiêu; đội sẽ điều chỉnh cách xử lý và chỉ thử lại sau khi có bằng chứng về capacity và điều kiện dừng.

### 15.4. Handoff

Handoff phải ghi:
- Mitigation baseline và trạng thái effective.
- Recovery candidate đã dừng ở đâu.
- Trigger đã xảy ra, giá trị và evidence.
- Những chức năng/tác vụ vẫn degraded.
- Dashboard/alerts và owner.
- Residual data/business reconciliation.
- Re-escalation threshold.
- Điều kiện và owner cho recovery attempt tiếp theo.

Không nói “rollback thành công” nếu chỉ có lệnh đã chạy mà chưa xác minh actual state.

## 16. Postmortem không đổ lỗi và game day

### 16.1. Câu hỏi hồi cứu

- Trigger quay lại mitigation có được định nghĩa trước recovery không?
- Ngưỡng có dựa trên SLO/capacity/business risk hay đặt tùy ý?
- Có hard safety signal nào bị trì hoãn vì chờ statistical window?
- Mitigation baseline có thể tái lập và effective state có được lưu?
- Rollback có tương thích schema/data và external side effects?
- Canary đủ mẫu và có đại diện cho cohort?
- Shared dependency có làm control cohort bị ảnh hưởng?
- Recovery có thay đổi nhiều biến cùng lúc?
- Có hysteresis/cooldown và review time hợp lý?
- Lệnh quay về thành công nhưng actual state có hội tụ không?
- Có partial rollback hoặc worker cũ tiếp tục ghi?
- Vì sao root cause chưa được sửa nhưng đội đã thử lại cùng cách?
- Handoff có owner và re-escalation threshold?

Không viết “người trực rollback chậm” như kết luận duy nhất. Tìm hiểu vì sao alert không có hard gate, quyền dừng không rõ, mitigation không được lưu dưới dạng baseline hoặc rollback chưa được kiểm thử.

### 16.2. Hành động cải tiến có thể kiểm định

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Không có trigger cụ thể | Return criteria theo signal/scope/threshold/action | Tabletop đưa ra số liệu và yêu cầu quyết định |
| Mitigation không tái lập | Lưu baseline/config snapshot và runbook | Game day khôi phục đúng baseline |
| Rollback binary không tương thích schema | Compatibility matrix và roll-forward plan | Test rollback sau migration |
| Canary thiếu mẫu | Sample floor/cohort plan | Test low-volume canary |
| Shared dependency che control | Resource-level signals và cohort isolation | Inject tải canary dùng chung DB |
| Flapping giữa recovery/mitigation | Hysteresis/cooldown/review gate | Tạo metric dao động quanh threshold |
| Lệnh rollback chạy nhưng state chưa effective | Verify config/traffic/worker actual state | Staged rollout có propagation delay |
| Hard safety không dừng ngay | Tách hard triggers khỏi statistical windows | Inject duplicate/data mismatch |
| Worker cũ vẫn chạy | Pause/fencing/lease validation | Worker cũ thử ghi sau return |
| Handoff thiếu residual owner | Decision record và handoff template | Tabletop đổi ca |

### 16.3. Game day quay lại mitigation

Trong sandbox/staging hoặc phạm vi được duyệt:

1. Khởi động từ mitigation baseline đã lưu.
2. Tạo recovery canary cho một cohort nhỏ.
3. Tăng tải worker để DB pool wait vượt trigger.
4. Yêu cầu observer phát hiện đúng scope, sample và thời điểm.
5. IC ra lệnh RETURN TO MITIGATION.
6. Executor dừng ramp và khôi phục concurrency/rate/feature state.
7. Làm chậm config propagation ở một instance để kiểm tra partial rollback.
8. Cho worker cũ tiếp tục chạy để kiểm tra fencing/lease.
9. Inject duplicate/data safety event để xác minh hard stop không chờ cửa sổ.
10. Đối chiếu actual config, traffic, dependency, SLI và business outcomes.
11. Viết communication, decision record, handoff và blameless postmortem.

Không gây tải hoặc side effect thật trên production nếu chưa có authorization, scope, stop conditions và rollback được duyệt.

## 17. Checklist trực on-call

- [ ] Mitigation baseline hiện tại có artifact/config/flag/traffic/worker state.
- [ ] Recovery hypothesis và cohort đã được chốt.
- [ ] Trigger hard safety, user impact, capacity, dependency và correctness được phân loại.
- [ ] Mỗi trigger có signal, scope, threshold, duration/sample, action và verification.
- [ ] Hard triggers có hành động tức thời, không chờ cửa sổ.
- [ ] Blast radius và phạm vi return đã rõ.
- [ ] Rollback/roll-forward/failback/feature disable được chọn theo compatibility.
- [ ] Data migration và external side effects đã được đánh giá.
- [ ] Mitigation path đã được thử nghiệm và có owner/quyền thực hiện.
- [ ] Canary/staged rollout có sample, observation window và exit criteria.
- [ ] Không thay đổi nhiều biến không liên quan cùng lúc.
- [ ] Hysteresis/cooldown không trì hoãn hard stop.
- [ ] Khi trigger xảy ra, rollout được freeze và action return được ghi nhận.
- [ ] T_apply và T_effective được phân biệt.
- [ ] Actual config, traffic, workers và dependencies được xác minh.
- [ ] Partial rollback/config drift/stale worker được kiểm tra.
- [ ] Business outcomes, data correctness và side effects được đối soát.
- [ ] IC ghi quyết định, evidence, residual và next recovery hypothesis.
- [ ] Handoff có owner, deadline, dashboard và re-escalation threshold.

## 18. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – DB pool trigger.** DB pool wait p95 vượt 60 ms trong hai cửa sổ 2 phút, trong khi checkout SLI vẫn đạt. Có nên tiếp tục ramp?

**Gợi ý:** Không nếu đây là trigger đã duyệt. Dừng ramp và quay về worker cap an toàn; pool wait là leading signal báo headroom đang cạn.

**Bài 2 – Hard safety.** Phát hiện một duplicate capture đã xác nhận. Có chờ thêm cửa sổ để chắc chắn không?

**Gợi ý:** Không. Hard safety trigger yêu cầu dừng ngay, bảo toàn evidence và reconciliation/payment response.

**Bài 3 – Trigger mơ hồ.** Runbook ghi “rollback nếu latency xấu”. Thiếu thông tin nào?

**Gợi ý:** Signal/metric, scope, threshold, duration/sample, action, owner và cách xác minh effective state.

**Bài 4 – T_apply/T_effective.** Lệnh return chạy 10:26, config propagation hoàn tất 10:29. Bắt đầu xác minh mitigation từ lúc nào?

**Gợi ý:** Từ 10:29 trong scope đã hội tụ, hoặc theo từng instance/region nếu thời gian khác nhau.

**Bài 5 – Schema destructive.** Binary mới đã migrate schema không tương thích ngược. Có nên rollback binary ngay?

**Gợi ý:** Không nếu binary cũ không đọc được schema. Dừng writes liên quan, dùng compatibility/roll-forward fix và kiểm tra data state.

**Bài 6 – Feature flag.** Feature mới gây lỗi và chưa tạo side effect không đảo ngược. Hành động return phù hợp?

**Gợi ý:** Dừng ramp, tắt flag trong scope, xác minh propagation và theo dõi user/dependency outcomes.

**Bài 7 – Canary thiếu mẫu.** Canary 1% chỉ có 8 requests trong 10 phút. p99 xanh. Có đủ bằng chứng advance?

**Gợi ý:** Không. Sample quá nhỏ; HOLD, tăng thời gian/cohort có kiểm soát hoặc dùng synthetic evidence được chấp thuận.

**Bài 8 – Shared dependency.** Canary và control cùng dùng DB; canary làm DB bão hòa khiến cả hai xấu. So sánh cohort có đủ không?

**Gợi ý:** Không độc lập. Phải xem resource-level signals, blast radius và giới hạn canary; có thể STOP nếu shared dependency bị đe dọa.

**Bài 9 – Hysteresis.** p99 dao động 490–510 ms quanh threshold 500 ms. Cần cơ chế gì?

**Gợi ý:** Hysteresis với ngưỡng vào/ra khác nhau, consecutive windows và cooldown; hard stop vẫn tách riêng.

**Bài 10 – Cooldown.** Sau khi quay về mitigation, có nên thử lại cùng concurrency sau 1 phút dù chưa điều tra?

**Gợi ý:** Không. Chờ propagation/verification, xác định nguyên nhân regression và chỉ thử lại khi hypothesis hoặc điều kiện đã thay đổi.

**Bài 11 – Provider 429.** Provider 429 vượt 5% trong 2 phút. Worker có nên tiếp tục retry nhanh?

**Gợi ý:** Không. Giảm/pause worker, tuân Retry-After và bảo vệ quota; retry nhanh có thể khuếch đại tải.

**Bài 12 – Aggregate SLI.** Global SLI 99,8% nhưng một region canary có 98,0%. Quyết định?

**Gợi ý:** Phân tách cohort và đánh giá blast radius. Nếu trigger region đã vi phạm, dừng/return cohort đó; aggregate không che được lỗi cục bộ.

**Bài 13 – Traffic rejection.** SLI tăng sau khi admission control từ chối 40% requests. Có thể xác nhận recovery?

**Gợi ý:** Không. Đo rejected/deferred demand và user journey; success ratio trên phần được nhận có thể gây hiểu nhầm.

**Bài 14 – Partial rollback.** 90% instances đã về mitigation, 10% vẫn chạy recovery candidate. Có thể báo rollback hoàn tất?

**Gợi ý:** Không. Freeze rollout, isolate/đưa phần còn lại về safe state, xác minh actual config và mixed-version compatibility.

**Bài 15 – Worker pause.** Lệnh pause queue thành công nhưng in-flight worker vẫn ghi dữ liệu. Cần kiểm tra gì?

**Gợi ý:** Lease, in-flight state, fencing token và side effect. Không kill mù; dừng an toàn và reconcile operations đang chạy.

**Bài 16 – Region failback.** Region cũ vừa hồi phục nhưng chưa có headroom cho traffic toàn phần. Có chuyển 100% traffic về đó?

**Gợi ý:** Không. Canary/staged traffic shift, capacity gates và theo dõi dependency; giữ region hiện tại làm đường lui nếu an toàn.

**Bài 17 – Rollback không đảo side effect.** Webhook đã được đối tác nhận trước khi rollback. Có thể coi rollback đã hủy webhook?

**Gợi ý:** Không. Side effect bên ngoài đã xảy ra; cần đối soát và compensation nếu business policy cho phép.

**Bài 18 – Hard trigger và statistical trigger.** Nêu một ví dụ mỗi loại.

**Gợi ý:** Hard: duplicate payment đã xác nhận. Statistical: p99 vượt 900 ms trong hai cửa sổ 3 phút. Loại đầu dừng ngay; loại sau theo sample/window đã duyệt.

**Bài 19 – Mitigation stable.** Sau return, SLI xanh nhưng một feature vẫn tắt. Dịch vụ đã recovered hoàn toàn chưa?

**Gợi ý:** Chỉ có thể xác nhận phục hồi trong scope/giới hạn đã nêu. Feature còn tắt là residual/degraded capability, cần owner và recovery plan.

**Bài 20 – Roll-forward.** Rollback binary nguy hiểm vì schema đã đổi. Phương án nào có thể an toàn hơn?

**Gợi ý:** Giữ writes/feature liên quan ở trạng thái hạn chế, áp dụng compatibility hoặc roll-forward fix đã kiểm thử; xác minh data state.

**Bài 21 – No telemetry.** Dashboard canary mất dữ liệu sau khi recovery bắt đầu. Có tiếp tục ramp?

**Gợi ý:** Không. HOLD/return theo policy vì không đủ bằng chứng kiểm soát; kiểm tra telemetry và nguồn độc lập.

**Bài 22 – Capacity headroom.** SLI vẫn đạt nhưng DB còn 2% headroom trước saturation. Có advance?

**Gợi ý:** Không nếu headroom thấp hơn guardrail. Dừng ramp/quay về cap; bảo vệ burst và failover capacity.

**Bài 23 – Case arithmetic.** 5.982 on-time trên 6.000 requests sau mitigation. SLI là bao nhiêu?

**Gợi ý:** 5.982/6.000 × 100 = **99,70%**.

**Bài 24 – Viết status update.** Soạn một thông báo khi recovery bị dừng và dịch vụ đã quay về mitigation.

**Gợi ý:** “Bước phục hồi làm thời gian chờ cơ sở dữ liệu vượt ngưỡng đã xác định. Đội đã dừng rollout và đưa worker về mức giới hạn an toàn; checkout hiện đáp ứng tiêu chí quan sát. Một số tác vụ nền tiếp tục bị giới hạn trong khi nhóm kiểm tra nguyên nhân trước lần thử tiếp theo.”

---

**Ghi nhớ:** **Xác định điều kiện quay lại phương án giảm thiểu** là chuẩn bị sẵn một trạng thái known-safe và các trigger đủ rõ để dừng recovery trước khi tác động lan rộng. Trigger phải có signal, scope, threshold, duration/sample, action và verification; hard safety breach luôn dừng ngay. Chọn rollback, roll-forward, feature disable hay traffic shift theo khả năng tương thích dữ liệu và side effects. Sau khi return, xác minh T_effective và actual state, đối soát business outcomes, giữ mitigation nếu cần và chỉ thử lại khi có giả thuyết mới. IC ghi bằng chứng, residual, owner và ngưỡng tái mở để việc phục hồi có thể tiếp tục an toàn.

