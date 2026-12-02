# Theo dõi tần suất tái diễn và hiệu quả hành động sau sự cố

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Đo lường vận hành

Sau một incident, nhóm có thể hoàn thành nhiều action: bổ sung alert, thay đổi kiến trúc, cập nhật runbook, thêm guardrail, diễn tập hoặc cải thiện quy trình bàn giao. Tuy nhiên, việc action được đánh dấu hoàn tất chưa chứng minh rủi ro đã giảm. Nếu cùng failure mode tiếp tục xuất hiện, hoặc tác động vẫn nghiêm trọng dù tên incident khác đi, tổ chức cần xem lại cách phân loại sự cố, chất lượng hành động và cách đo hiệu quả.

Theo dõi tần suất tái diễn giúp trả lời **sự cố tương tự có tiếp tục xảy ra không, ở đâu, với mức độ và xu hướng thế nào**. Đánh giá hiệu quả action giúp trả lời **thay đổi đã thực sự giảm khả năng xảy ra, rút ngắn thời gian phát hiện/phục hồi hoặc giới hạn tác động chưa**. Hai câu hỏi cần được phân tích cùng nhau, vì số incident được ghi nhận có thể tăng khi khả năng phát hiện tốt hơn, còn số incident giảm có thể do thiếu telemetry hoặc thay đổi cách phân loại.

Bài học thuộc năng lực quản lý sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông, postmortem, cải tiến runbook và diễn tập. Các chỉ số vận hành cần giúp đội học từ dữ liệu, ưu tiên cải tiến và xác minh kết quả theo thời gian.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Định nghĩa thế nào là incident tái diễn và phân biệt cùng failure mode với sự cố chỉ giống triệu chứng.
2. Xây dựng taxonomy và liên kết incident với service, dependency, contributing factor và action.
3. Chọn mẫu số phù hợp để tính tần suất tái diễn, thay vì chỉ đếm số ticket.
4. Theo dõi tần suất, thời gian tới lần tái diễn, mức độ nghiêm trọng và phạm vi ảnh hưởng.
5. Đánh giá action bằng kết quả triển khai, mức độ áp dụng, hiệu quả kiểm soát và sự tái diễn sau hành động.
6. So sánh trước/sau có xét tới lưu lượng, mùa vụ, thay đổi phát hiện và các yếu tố gây nhiễu.
7. Diễn giải chỉ số với giới hạn dữ liệu, tránh kết luận nhân quả quá mức.
8. Thiết lập dashboard, review cadence và ngưỡng escalates để biến số liệu thành quyết định cải tiến.

## 2. Phân biệt tái diễn, incident tương tự và triệu chứng lặp lại

Không phải hai incident có cùng mã lỗi hoặc cùng tên service đều có cùng nguyên nhân. Ngược lại, một failure mode có thể biểu hiện qua nhiều triệu chứng và nhiều service khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Same incident** | Các alert/ticket cùng thuộc một incident đang diễn ra | Alert 5xx và support ticket trong cùng outage |
| **Recurrence** | Một failure mode hoặc điều kiện góp phần đã xuất hiện lại sau khi incident trước được xử lý | Connection pool lại cạn sau một lần đã có action cải tiến |
| **Similar symptom** | Biểu hiện giống nhau nhưng cơ chế có thể khác | Hai lần đều thấy HTTP 502, một lần do gateway, lần khác do upstream |
| **Related incident** | Có chung dependency, control gap hoặc contributing factor | Nhiều service lỗi do DNS nội bộ |
| **Regression** | Một thay đổi làm tái xuất hiện lỗi đã được khắc phục trước đó | Release mới làm hỏng lại behavior đã sửa |
| **Near miss** | Điều kiện có thể dẫn tới incident nhưng được phát hiện/chặn trước khi tạo tác động đáng kể | Canary chặn rollout khi error rate tăng |

### Định nghĩa recurrence cần được thống nhất

Trước khi tính metric, tổ chức cần quy định:

- Incident nào được tính là một lần tái diễn.
- Failure mode được xác định theo service, dependency, trigger, contributing factor hay cơ chế kỹ thuật.
- Khoảng thời gian hoặc điều kiện phân biệt một incident mới với alert lặp trong cùng incident.
- Cách xử lý incident có nhiều nguyên nhân hoặc nhiều service.
- Cách xử lý incident được phát hiện muộn hoặc được phân loại lại sau postmortem.
- Ai có quyền xác nhận liên kết recurrence và cách lưu evidence.

Một incident mới chỉ nên được liên kết với incident cũ khi có căn cứ về failure mode hoặc điều kiện góp phần chung. Nếu chỉ giống triệu chứng, ghi là similar symptom hoặc related incident cho tới khi có bằng chứng tốt hơn.

## 3. Xây dựng taxonomy để nhận diện recurrence

Taxonomy giúp nhóm sự cố có thể so sánh qua thời gian. Nó cần đủ ổn định để phân tích xu hướng nhưng vẫn cho phép cập nhật khi hiểu biết kỹ thuật thay đổi.

### Các chiều phân loại hữu ích

| Chiều | Ví dụ |
|---|---|
| Service / capability | checkout, identity, order processing |
| Failure mode | connection exhaustion, timeout, queue backlog, config drift |
| Trigger | traffic spike, deploy, certificate expiry, dependency outage |
| Contributing factor | thiếu alert, retry không giới hạn, runbook không rõ |
| Dependency | database, message broker, DNS, payment provider |
| Environment / region | production, region A, cluster B |
| Impact | transaction failure, data inconsistency, latency degradation |
| Detection gap | alert miss, telemetry stale, user report first |
| Mitigation | rollback, traffic shift, rate limit, restart |
| Related action | postmortem action ID, control ID, change ID |

Không dùng một trường tự do duy nhất như “root cause” để đại diện cho mọi thứ. Tách symptom, trigger, failure mode, contributing factor và root cause đã xác nhận. Một incident có thể có nhiều contributing factor, nhưng cần ghi rõ vai trò của từng yếu tố.

### Ví dụ taxonomy

| Incident | Symptom | Failure mode đã xác nhận | Contributing factor | Liên kết |
|---|---|---|---|---|
| INC-101 | Checkout timeout | Connection pool exhaustion | Không có alert pool wait | INC-088, ACT-12 |
| INC-124 | Order processing chậm | Consumer throughput thấp | Retry làm tăng backlog | INC-109, ACT-27 |
| INC-139 | Checkout 502 | Upstream provider timeout | Dashboard chưa phân đoạn region | ACT-31 |

Ví dụ chỉ minh họa. Nếu failure mode của INC-139 chưa được xác nhận, không gán vào cùng nhóm với INC-101 chỉ vì cùng ảnh hưởng checkout.

## 4. Chọn mẫu số phù hợp để đo tần suất tái diễn

Đếm số incident là điểm bắt đầu, nhưng có thể gây hiểu lầm khi lưu lượng, thời gian hoạt động hoặc quy mô hệ thống thay đổi.

### 4.1. Count trong một khoảng thời gian

Số incident theo failure mode trong tuần/tháng/quý giúp phát hiện xu hướng ban đầu. Tuy nhiên, count không điều chỉnh theo exposure. Một service có traffic tăng gấp đôi có thể có nhiều incident hơn dù tỷ lệ lỗi trên mỗi request giảm.

### 4.2. Rate theo exposure

Chọn mẫu số phù hợp với cơ chế rủi ro:

| Mẫu số | Phù hợp khi | Ví dụ chỉ số |
|---|---|---|
| Request volume | Lỗi liên quan request | Incident trên một triệu request |
| Transaction volume | Rủi ro gắn với giao dịch nghiệp vụ | Incident trên 100.000 giao dịch |
| Service-hours | Sự cố theo thời gian vận hành | Incident trên 1.000 service-hours |
| Deployments | Lỗi liên quan thay đổi phát hành | Incident trên 100 lần deploy |
| Jobs/messages processed | Lỗi trong xử lý batch hoặc queue | Incident trên một triệu message |
| Customer/tenant exposure | Tác động theo nhóm khách hàng | Tỷ lệ tenant bị ảnh hưởng trong kỳ |

Không có mẫu số tốt cho mọi failure mode. Ví dụ, certificate expiry phù hợp hơn với số certificate-months hoặc số lần gia hạn, còn request timeout có thể phù hợp với request volume. Chọn mẫu số có quan hệ hợp lý với cơ hội xảy ra failure.

### 4.3. Công thức rate

\[
\text{Recurrence rate} =
\frac{\text{Số incident thuộc failure mode trong kỳ}}
{\text{Tổng request trong kỳ}}
\times K
\]

Trong đó \(K\) là hệ số quy đổi, chẳng hạn một triệu request. Ghi rõ kỳ đo, đơn vị, cách deduplicate incident và failure mode được tính.

Ví dụ giả định:

- Tháng A: 4 incident trên 20 triệu request.
- Tháng B: 5 incident trên 50 triệu request.

Count tăng từ 4 lên 5, nhưng rate giảm từ 0,20 xuống 0,10 incident trên một triệu request. Chỉ nhìn count có thể kết luận sai rằng rủi ro tăng.

Với số sự kiện ít, rate có thể dao động lớn. Luôn hiển thị count và denominator cùng nhau; không diễn giải một thay đổi nhỏ như bằng chứng chắc chắn về cải thiện.

## 5. Các chỉ số recurrence nên theo dõi

| Metric | Cách tính / định nghĩa | Câu hỏi trả lời |
|---|---|---|
| **Recurrence count** | Số incident được liên kết cùng failure mode trong kỳ | Bao nhiêu lần xuất hiện lại? |
| **Recurrence rate** | Count chia exposure phù hợp | Tần suất có thay đổi khi quy mô hoạt động thay đổi? |
| **Time to recurrence** | Thời gian từ khi incident/action trước được xác nhận tới recurrence tiếp theo | Rủi ro quay lại nhanh hay chậm? |
| **Repeat severity** | Severity của các lần tái diễn | Tác động có giảm hay tăng? |
| **Affected exposure** | Request, transaction, tenant hoặc region bị ảnh hưởng | Phạm vi tác động thay đổi ra sao? |
| **Recurring failure modes** | Nhóm failure mode có nhiều lần tái diễn | Rủi ro nào cần ưu tiên? |
| **Recurrence after action** | Recurrence xảy ra sau action đã verified | Control có giữ hiệu quả theo thời gian? |
| **Near-miss frequency** | Số lần control chặn được tình huống tương tự | Hệ thống có phát hiện sớm hơn không? |
| **Detection source mix** | Tỷ lệ incident do alert, synthetic, support hoặc user report phát hiện | Khả năng phát hiện đang thay đổi thế nào? |

### Time to recurrence

Có thể tính từ thời điểm action được verified hoặc incident trước được đóng tới lần recurrence tiếp theo. Cần chọn một mốc nhất quán:

- Từ incident resolved: đo khoảng thời gian giữa các lần sự cố.
- Từ action verified: đo thời gian sau khi control được triển khai và xác minh.
- Từ rollout control: đo khoảng thời gian sau khi thay đổi có hiệu lực.

Không trộn các mốc này trong cùng một metric. Nếu failure mode không xuất hiện lại trong cửa sổ quan sát, ghi “chưa quan sát thấy recurrence trong X ngày/tháng”, không khẳng định rủi ro đã biến mất.

### Severity và impact của recurrence

Một recurrence có severity thấp hơn không nhất thiết chứng minh action hiệu quả. Có thể lưu lượng thấp hoặc incident được phát hiện sớm. So sánh thêm request/transaction exposure, duration, số tenant, error budget burn và nhu cầu mitigation.

## 6. Đo hiệu quả action theo chuỗi kết quả

Một action sau incident thường có nhiều lớp kết quả. Không nên gộp chúng thành một trường done.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Implemented** | Thay đổi đã được triển khai chưa? | Alert rule đã được deploy |
| **Adopted** | Đội vận hành có sử dụng đúng không? | On-call đã nhận alert và dùng dashboard |
| **Control effective** | Guardrail có hoạt động trong tình huống mục tiêu không? | Test alert được định tuyến đúng và phát hiện lỗi mô phỏng |
| **Risk reduced** | Khả năng hoặc tác động của failure mode có giảm không? | Retry storm được giới hạn |
| **Outcome sustained** | Hiệu quả có duy trì qua thời gian và thay đổi hệ thống không? | Không tái diễn trong nhiều chu kỳ exposure phù hợp |

Một action có thể implemented nhưng chưa adopted, hoặc được sử dụng nhưng control không đủ hiệu quả. Cần xác định tiêu chí cho từng lớp ngay khi tạo action.

### Ví dụ

Action: “Thêm alert cho connection pool wait.”

- Implemented: metric và alert rule đã được triển khai.
- Adopted: alert được routing tới on-call và có owner xử lý.
- Control effective: game day mô phỏng pool wait, alert firing đúng và cung cấp dashboard link.
- Risk reduced: đội phát hiện sớm trước khi checkout timeout trên diện rộng.
- Outcome sustained: theo dõi các chu kỳ traffic cao tiếp theo, kiểm tra alert coverage và recurrence.

Nếu chỉ kiểm tra rule đã merge, chưa thể kết luận action đã làm giảm rủi ro.

## 7. Chỉ số đánh giá hiệu quả action

Có thể kết hợp các nhóm chỉ số sau:

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Delivery | Action implementation rate | Tỷ lệ action đã triển khai theo tiêu chí |
| Verification | Verification completion rate | Tỷ lệ action có evidence kiểm chứng |
| Adoption | Operational adoption | Mức độ quy trình/công cụ mới được sử dụng |
| Detection | MTTD hoặc thời gian từ triệu chứng tới phát hiện | Khả năng nhận biết sớm |
| Response | Time to mitigation / recovery | Tốc độ kiểm soát và phục hồi |
| Recurrence | Failure-mode recurrence rate | Tần suất failure mode xuất hiện lại |
| Impact | Error budget burn, affected transactions, duration | Mức thiệt hại/tác động |
| Sustainability | Control regression / drift | Control có bị mất hiệu lực sau thay đổi không |

MTTD và thời gian phục hồi cần định nghĩa mốc bắt đầu/kết thúc rõ. Ví dụ, MTTD có thể tính từ event start ước lượng tới alert acknowledged hoặc tới khi incident được nhận diện; hai cách đo trả lời câu hỏi khác nhau. Không so sánh số liệu giữa đội nếu cách định nghĩa khác nhau.

### Action effectiveness không phải một điểm số duy nhất

Có thể dùng một đánh giá định tính:

- **Effective:** control hoạt động trong tình huống mục tiêu, có evidence và kết quả rủi ro giảm phù hợp.
- **Partially effective:** một phần mục tiêu đạt, nhưng còn phạm vi hoặc failure mode chưa được kiểm soát.
- **Ineffective:** action không đạt mục tiêu hoặc failure mode vẫn xuất hiện với tác động tương đương.
- **Not yet evaluated:** mới triển khai hoặc chưa đủ exposure để kết luận.
- **Obsolete / superseded:** bối cảnh thay đổi; cần kiểm tra control thay thế và liên kết record.

Không gán Effective chỉ vì chưa có incident mới trong một khoảng ngắn. Cần xem exposure, cơ hội xảy ra failure, chất lượng detection và các điều kiện có thể làm control bị bypass.

## 8. So sánh trước và sau action

So sánh trước/sau là cách phổ biến nhưng dễ dẫn đến kết luận sai nếu hai giai đoạn khác nhau về traffic, mùa vụ, phiên bản, phạm vi khách hàng hoặc khả năng phát hiện.

### 8.1. Xác định cửa sổ baseline và follow-up

Chọn khoảng thời gian trước và sau đủ đại diện cho chu kỳ hoạt động. Ghi rõ:

- Baseline window.
- Ngày action có hiệu lực và ngày verified.
- Follow-up window.
- Exposure trong từng cửa sổ.
- Các thay đổi đồng thời.
- Mức độ đầy đủ của telemetry.
- Failure mode và phạm vi được theo dõi.

Không dùng thời gian action chưa triển khai hoặc chưa được xác minh làm giai đoạn “sau”.

### 8.2. So sánh rate, không chỉ count

Ví dụ giả định:

| Chỉ số | Trước action | Sau action |
|---|---:|---:|
| Incident cùng failure mode | 6 | 2 |
| Request volume | 30 triệu | 25 triệu |
| Rate trên một triệu request | 0,20 | 0,08 |
| Tổng thời gian ảnh hưởng | 180 phút | 35 phút |
| Affected transactions | 2.400 | 420 |

Dữ liệu gợi ý tần suất và tác động giảm, nhưng cần kiểm tra thời lượng cửa sổ, thay đổi detection và các yếu tố khác trước khi kết luận action gây ra mức giảm đó.

### 8.3. Xem xét yếu tố gây nhiễu

- Traffic hoặc transaction mix thay đổi.
- Deploy khác hoặc thay đổi kiến trúc diễn ra cùng lúc.
- Alert coverage được cải thiện nên số incident được ghi nhận tăng.
- Phân loại incident được chuẩn hóa, khiến các trường hợp trước đây không được tính nay được đưa vào.
- Một failure mode bị đổi tên hoặc chia nhóm.
- Mùa vụ, campaign hoặc tải đột biến làm thay đổi exposure.
- Một dependency hoặc vendor thay đổi hành vi.

Nếu có thể, so sánh với service/cohort tương tự chưa áp dụng action, hoặc dùng rollout theo giai đoạn để đánh giá. Không trì hoãn một control an toàn cần thiết chỉ để tạo nhóm đối chứng. Trong nhiều trường hợp, bằng chứng thực tế chỉ hỗ trợ kết luận “có liên hệ với cải thiện”, không đủ chứng minh quan hệ nhân quả tuyệt đối.

## 9. Cohort và phạm vi đánh giá

Để biết action có tác dụng ở đâu, cần theo dõi theo cohort:

- Service hoặc component đã nhận action.
- Region/cluster đã rollout control.
- Version hoặc release.
- Tenant tier hoặc nhóm traffic.
- Loại request/transaction.
- Thời điểm action được triển khai và verified.
- Nhóm incident có cùng failure mode.

Ví dụ, alert mới chỉ được triển khai tại region A. Không nên gộp region B chưa có alert vào cùng cohort “sau action”. Nếu recurrence chỉ được phát hiện ở A do alert mới, số incident quan sát có thể tăng trong khi khả năng phát hiện được cải thiện.

Cần ghi rõ coverage: phần trăm service/region/traffic được bảo vệ. Action chưa phủ toàn bộ hệ thống không nên được đánh giá như thể đã triển khai toàn diện.

## 10. Phân tích recurrence bằng SQL

Ví dụ SQL sau minh họa cách đếm incident theo failure mode và tính rate trên request volume. Tên bảng và trường là giả định; cần thay bằng schema thực tế. Query chỉ đọc và nên chạy trên warehouse/analytics replica được phê duyệt.

~~~sql
WITH incidents_by_mode AS (
    SELECT
        failure_mode_id,
        DATE_TRUNC('month', resolved_at) AS month,
        COUNT(DISTINCT incident_id) AS incident_count
    FROM incident_records
    WHERE environment = 'production'
      AND resolved_at >= :start_time
      AND resolved_at < :end_time
      AND recurrence_classification = 'confirmed'
    GROUP BY
        failure_mode_id,
        DATE_TRUNC('month', resolved_at)
),
exposure_by_month AS (
    SELECT
        DATE_TRUNC('month', bucket_start) AS month,
        SUM(request_count) AS request_volume
    FROM service_request_rollups
    WHERE service_name = :service_name
      AND environment = 'production'
      AND bucket_start >= :start_time
      AND bucket_start < :end_time
    GROUP BY DATE_TRUNC('month', bucket_start)
)
SELECT
    i.failure_mode_id,
    i.month,
    i.incident_count,
    e.request_volume,
    1000000.0 * i.incident_count
      / NULLIF(e.request_volume, 0) AS incidents_per_million_requests
FROM incidents_by_mode i
JOIN exposure_by_month e
  ON e.month = i.month
ORDER BY i.month, i.failure_mode_id;
~~~

Lưu ý khi áp dụng:

- Xác minh recurrence_classification được gán theo quy trình thống nhất.
- Đảm bảo incident count và request volume cùng service, region và thời gian.
- Không dùng resolved_at nếu mục tiêu là đo thời điểm bắt đầu; chọn event time phù hợp.
- Nếu một incident có nhiều failure mode, xác định rõ đếm một lần theo incident hay một lần cho mỗi mode.
- Kiểm tra tháng có exposure bằng zero hoặc thiếu rollup.
- Không dùng query này như bằng chứng nhân quả về action.

### Đo recurrence sau khi action verified

Có thể nối incident với action và thời điểm verified để xác định các incident mới sau mốc control có hiệu lực. Cần tránh tính incident xảy ra trước action nhưng được nhập vào hệ thống muộn là recurrence sau action. Dùng event start time và verified timestamp, đồng thời kiểm tra classification.

## 11. Theo dõi action effectiveness trong action register

Action register nên bổ sung trường đo lường để mỗi action có thể được đánh giá sau triển khai.

| Trường | Mục đích |
|---|---|
| **Failure mode addressed** | Nhóm rủi ro action muốn xử lý |
| **Baseline metric** | Giá trị hoặc phạm vi trước action |
| **Target outcome** | Kết quả mong muốn |
| **Implementation date** | Ngày thay đổi có hiệu lực |
| **Verification date** | Ngày control được kiểm tra |
| **Coverage** | Service/region/traffic đã được bảo vệ |
| **Verification method** | Test, exercise, telemetry hoặc audit |
| **Follow-up window** | Khoảng thời gian đánh giá duy trì |
| **Recurrence link** | Incident mới có liên quan |
| **Effectiveness status** | Effective, partial, ineffective, pending |
| **Residual risk** | Phần rủi ro còn lại |
| **Review owner** | Người chịu trách nhiệm xem xét lại |

### Mẫu action record

~~~yaml
action_id: PIR-ACT-042
source_incident: INC-EXAMPLE-001
failure_mode_id: FM-CHECKOUT-POOL-01
title: "Alert connection pool wait trước khi checkout timeout"
owner: "Checkout SRE"
status: verified
implementation_date: "2026-11-20"
verification_date: "2026-11-22"
baseline:
  metric: "checkout_timeout_rate"
  window: "28 ngày trước action"
  value: "0.18 incident trên một triệu request"
target_outcome:
  description: "Phát hiện pool wait trước khi lỗi checkout lan rộng"
verification:
  method: "Game day mô phỏng pool pressure"
  evidence: "Test record và alert event reference"
coverage:
  regions:
    - region-a
  traffic_percent: "theo rollout record"
follow_up:
  window: "Đánh giá sau các chu kỳ traffic đại diện"
  recurrence_count: 0
  effectiveness: pending
residual_risk:
  description: "Các region chưa rollout chưa được đánh giá"
review_owner: "Reliability lead"
~~~

recurrence_count: 0 trong ví dụ chỉ là quan sát tại thời điểm ghi; nó không đủ để tự kết luận action effective. Phải xét follow-up window, exposure, coverage và test evidence.

## 12. Dashboard theo dõi recurrence và action effectiveness

Dashboard nên phục vụ các câu hỏi quyết định, không chỉ trình bày nhiều biểu đồ.

### Bố cục gợi ý

| Khu vực | Nội dung | Câu hỏi |
|---|---|---|
| **Recurrence overview** | Count/rate theo failure mode và thời gian | Nhóm lỗi nào đang tái diễn? |
| **Impact trend** | Severity, affected transactions, duration, error budget | Tác động có giảm không? |
| **Time to recurrence** | Phân bố thời gian giữa các lần xuất hiện | Control giữ được bao lâu? |
| **Action status** | Open, overdue, blocked, verified, obsolete | Cải tiến nào chưa hoàn tất? |
| **Action effectiveness** | Implemented, adopted, verified, effective | Action đã tạo kết quả chưa? |
| **Coverage** | Service/region/traffic có control | Còn phạm vi nào chưa được bảo vệ? |
| **Detection quality** | Alert, synthetic, support, user report mix | Khả năng phát hiện thay đổi ra sao? |
| **Regression / drift** | Control failure, config drift, recurrence after change | Hiệu quả có bị suy giảm? |

### Bộ lọc cần có

- Service và service tier.
- Failure mode / contributing factor.
- Environment và region.
- Severity.
- Incident start time.
- Action ID và action verified date.
- Release/version.
- Detection source.
- Cohort/coverage.

Không mặc định count toàn tổ chức là đủ. Cần cho phép xem chi tiết theo failure mode và mở evidence nguồn.

## 13. Đọc số liệu một cách thận trọng

### Số incident tăng có thể là tín hiệu tốt

Nếu tổ chức bổ sung alert, cải thiện reporting hoặc chuẩn hóa taxonomy, số incident được ghi nhận có thể tăng vì detection tốt hơn. Hãy xem detection source, near misses, thời gian phát hiện và tỷ lệ sự cố do người dùng báo trước.

### Không tái diễn chưa chắc đã giảm rủi ro

Một failure mode hiếm có thể chưa xuất hiện lại trong cửa sổ ngắn. Nếu chỉ có ít deploy hoặc ít transaction, chưa có đủ exposure để đánh giá. Ghi “chưa quan sát thấy” cùng mẫu số và thời gian theo dõi.

### Severity giảm có thể do nhiều yếu tố

Action có thể giới hạn tác động, nhưng cũng có thể traffic thấp hoặc người trực phát hiện sớm do alert khác. So sánh thêm recurrence rate, impact per incident, duration và detection coverage.

### Tránh Simpson's paradox

Rate tổng thể có thể giảm trong khi rate của từng region tăng nếu tỷ trọng traffic chuyển sang region có rủi ro thấp. Khi có nhiều cohort, phân tích cả aggregate lẫn từng cohort để tránh kết luận sai.

### Không dùng metric để xếp hạng cá nhân

Recurrence là tín hiệu về hệ thống, thiết kế, quy trình và điều kiện vận hành. Dùng số liệu để tìm cơ hội cải tiến, không dùng đơn lẻ để đánh giá hoặc trừng phạt người trực.

## 14. Quy trình review hiệu quả định kỳ

Một vòng review có thể thực hiện như sau:

1. Chốt dữ liệu incident và action trong kỳ; xác minh taxonomy, deduplication và exposure.
2. Xác định failure mode có recurrence hoặc impact tăng.
3. Liên kết incident mới với action đã triển khai/verified.
4. Kiểm tra coverage và hiệu lực control ở từng cohort.
5. So sánh baseline/follow-up, xem yếu tố gây nhiễu và độ đầy đủ telemetry.
6. Phân loại action effective, partial, ineffective hoặc not yet evaluated.
7. Xác định residual risk và action cần bổ sung.
8. Giao owner, deadline và cách xác minh.
9. Cập nhật dashboard, postmortem và runbook khi cần.
10. Theo dõi kết quả trong kỳ tiếp theo.

### Câu hỏi trong buổi operational review

- Failure mode nào tái diễn nhiều nhất hoặc gây tác động lớn nhất?
- Có action nào đã verified nhưng incident vẫn lặp lại?
- Có action nào implemented nhưng coverage còn thấp?
- Có sự thay đổi nào trong detection khiến số incident ghi nhận tăng?
- Có action nào bị blocked hoặc quá hạn trong thời gian dài?
- Control nào đang có dấu hiệu drift hoặc bị bypass?
- Dữ liệu hiện có đủ để kết luận hiệu quả chưa?
- Rủi ro nào cần được chấp nhận hoặc escalates bởi người có thẩm quyền?

## 15. Ví dụ thực hành: đánh giá action giảm retry storm

### Bối cảnh

Một dịch vụ xử lý đơn hàng nhiều lần bị backlog tăng do consumer retry liên tục khi downstream database chậm. Postmortem tạo action giới hạn retry, thêm exponential backoff và dashboard theo dõi oldest-message age.

### Baseline

Trong 60 ngày trước action:

- 5 incident cùng failure mode được xác nhận.
- Tổng exposure 12 triệu message.
- 3 incident gây backlog vượt ngưỡng vận hành.
- Median time to mitigation là 42 phút.

### Sau action

Trong 60 ngày sau khi action được verified:

- 1 incident cùng failure mode được ghi nhận.
- Exposure 15 triệu message.
- Backlog không vượt ngưỡng nghiêm trọng.
- Time to mitigation của incident đó là 11 phút.
- Game day cho thấy retry budget và backoff hoạt động theo policy.

Rate minh họa:

- Trước: \(5 / 12 = 0,417\) incident trên một triệu message.
- Sau: \(1 / 15 = 0,067\) incident trên một triệu message.

Số liệu gợi ý recurrence giảm và tác động cũng thấp hơn. Tuy nhiên, cần kiểm tra taxonomy có nhất quán, traffic mix có thay đổi, detection coverage có khác và các thay đổi database có diễn ra cùng kỳ không. Game day chứng minh control hoạt động trong kịch bản mô phỏng; follow-up production mới cung cấp thêm bằng chứng về hiệu quả duy trì.

### Kết luận phù hợp

Có thể ghi: “Action đã được triển khai và verified trong game day. Trong follow-up window 60 ngày, recurrence rate quan sát được thấp hơn baseline và không có incident vượt ngưỡng backlog nghiêm trọng. Kết quả ủng hộ hiệu quả của retry control; tiếp tục theo dõi thêm exposure và database latency để đánh giá độ bền.”

Không nên ghi “action đã loại bỏ hoàn toàn retry storm” vì một cửa sổ 60 ngày chưa chứng minh rủi ro bằng zero.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Đếm incident mà không có taxonomy | Gộp các failure mode khác nhau | Phân loại symptom, failure mode và contributing factor |
| Chỉ nhìn count, không nhìn exposure | Kết luận sai khi traffic thay đổi | Tính rate với mẫu số phù hợp |
| Gắn recurrence chỉ vì cùng HTTP status | Liên kết sai incident | Xác minh cơ chế hoặc ghi related/similar |
| Đánh dấu action effective ngay khi merge | Không biết control có hoạt động không | Tách implementation, adoption, verification và outcome |
| Dùng không tái diễn làm bằng chứng tuyệt đối | Bỏ qua cửa sổ ngắn hoặc exposure thấp | Ghi follow-up window và denominator |
| Bỏ qua thay đổi detection | Hiểu nhầm số incident tăng là chất lượng giảm | Theo dõi detection source và coverage |
| So sánh hai kỳ có traffic mix khác nhau | Bị nhiễu bởi cohort | Phân tích theo region, tenant, version và request type |
| Đổi taxonomy giữa kỳ mà không backfill | Xu hướng không thể so sánh | Version taxonomy và ghi mapping |
| Chỉ đo action đúng hạn | Khuyến khích đóng nhanh | Đo verification và effectiveness |
| Xếp hạng đội theo recurrence đơn lẻ | Tạo động cơ che giấu incident | Dùng dữ liệu để học và cải tiến hệ thống |

## 17. Bài tập tự kiểm tra

**Câu 1.** Số incident tăng từ 4 lên 6 sau khi bổ sung alert. Có thể kết luận reliability xấu đi không?

**Gợi ý:** Chưa. Kiểm tra detection coverage, nguồn phát hiện, taxonomy và exposure. Có thể tổ chức đang ghi nhận tốt hơn các sự cố trước đây bị bỏ sót.

**Câu 2.** Hai incident đều có HTTP 502 ở checkout. Có nên gắn là recurrence không?

**Gợi ý:** Chỉ khi có bằng chứng failure mode hoặc contributing factor chung. Nếu chưa rõ, ghi similar symptom hoặc related incident và tiếp tục điều tra.

**Câu 3.** Action đã merge và deploy, nhưng chưa test alert routing. Trạng thái effectiveness nên là gì?

**Gợi ý:** Implementation complete, effectiveness chưa verified. Cần test routing và xác nhận người trực nhận được thông tin hành động được.

**Câu 4.** Không có recurrence trong 14 ngày sau action. Có thể đóng đánh giá là effective không?

**Gợi ý:** Chưa đủ nếu failure mode hiếm hoặc exposure thấp. Kiểm tra số request/transaction, chu kỳ tải, coverage và follow-up window phù hợp.

**Câu 5.** Recurrence rate toàn cầu giảm nhưng rate tại region A tăng. Nên báo cáo thế nào?

**Gợi ý:** Báo cáo cả aggregate và cohort. Kiểm tra thay đổi traffic mix và coverage; không để kết quả tổng che khuất rủi ro theo region.

## 18. Checklist theo dõi recurrence và hiệu quả action

- [ ] Recurrence được định nghĩa rõ và phân biệt với similar symptom.
- [ ] Taxonomy có service, failure mode, trigger và contributing factor.
- [ ] Incident được deduplicate và liên kết bằng evidence.
- [ ] Metric có count, denominator, kỳ đo và đơn vị.
- [ ] Mẫu số phù hợp với cơ hội xảy ra failure.
- [ ] Có theo dõi recurrence rate, time to recurrence, severity và impact.
- [ ] Action có failure mode addressed, baseline và target outcome.
- [ ] Implementation, adoption, verification và effectiveness được tách riêng.
- [ ] Có follow-up window và exposure đủ đại diện.
- [ ] So sánh trước/sau đã xem xét seasonality, traffic mix và detection changes.
- [ ] Coverage theo service/region/traffic được ghi rõ.
- [ ] Action chưa hiệu quả có residual risk và owner tiếp tục xử lý.
- [ ] Dashboard cho phép xem aggregate và cohort.
- [ ] Review cadence có owner, decision log và escalation path.
- [ ] Không dùng recurrence metric để quy trách nhiệm cá nhân.
- [ ] Kết luận nêu rõ giới hạn dữ liệu và mức độ chắc chắn.

**Đầu ra của việc đo lường tốt** là hiểu biết có căn cứ về việc failure mode có tái diễn hay không, action đã triển khai tới đâu và rủi ro thực tế đã giảm ở phạm vi nào. Khi count, exposure, impact, coverage và verification được xem cùng nhau, đội có thể ưu tiên đúng cải tiến và tránh nhầm một trạng thái “đã hoàn thành” với một hệ thống thực sự đáng tin cậy hơn.
