# Rà soát kết quả, cải tiến quy tắc và hoàn thiện hồ sơ chiến lược

Một chiến lược cảnh báo không hoàn tất khi rule đã được tạo hoặc dashboard đã hiển thị màu xanh. Cần chứng minh cảnh báo phát hiện đúng điều kiện, tới đúng người, đủ sớm để hành động, không tạo quá nhiều nhiễu và có hướng dẫn xử lý được kiểm thử. Sau mỗi đợt triển khai hoặc sự cố, đội vận hành phải xem lại bằng chứng, xác định khoảng trống, cải tiến có kiểm soát và cập nhật hồ sơ để người khác hiểu vì sao hệ thống được thiết kế như hiện tại.

Bài thực hành này mô phỏng một vòng rà soát từ đầu đến cuối. Người học sẽ thu thập kết quả vận hành, chấm điểm chất lượng, phân tích các rule yếu, chọn thay đổi ưu tiên, kiểm thử trước khi phát hành, đo hiệu quả sau thay đổi và hoàn thiện hồ sơ chiến lược cảnh báo. Mục tiêu là tạo ra một quy trình lặp lại được, có bằng chứng và có người chịu trách nhiệm.

## Mục tiêu thực hành

Sau bài học, người học có thể:

- Xây dựng baseline từ alert history, incident, SLO, notification delivery và phản hồi của người trực.
- Đánh giá alert theo khả năng phát hiện, tính hành động, định tuyến, độ nhiễu và mức độ bao phủ.
- Phân biệt false positive, duplicate, symptom alert, missing detection và delivery failure.
- Xác định rule cần giữ, hiệu chỉnh, hợp nhất, thay thế hoặc nghỉ hưu.
- Ưu tiên cải tiến dựa trên tác động người dùng, rủi ro và chi phí xử lý.
- Kiểm thử thay đổi bằng dữ liệu mẫu, replay, staging và diễn tập.
- So sánh kết quả trước/sau mà không đánh đồng giảm notification với tăng chất lượng.
- Hoàn thiện hồ sơ chiến lược có phạm vi, owner, SLO, rule inventory, routing, runbook, test evidence, ngoại lệ và lịch rà soát.

## 1. Kết quả cần bàn giao

Cuối bài thực hành, nhóm cần có năm đầu ra:

1. **Review scorecard:** số liệu và đánh giá theo từng chiều chất lượng cảnh báo.
2. **Improvement backlog:** danh sách vấn đề, mức ưu tiên, owner, hành động và hạn xử lý.
3. **Rule change record:** thay đổi rule/route/template, lý do, test và phương án rollback.
4. **Evidence report:** kết quả test, so sánh trước/sau và các rủi ro còn lại.
5. **Alerting strategy dossier:** hồ sơ chiến lược hiện hành, đủ để vận hành, audit và tiếp tục cải tiến.

Không điền trạng thái “đạt” chỉ vì tài liệu đã có đủ mục. Mỗi kết luận quan trọng cần có nguồn bằng chứng hoặc ghi rõ là giả định/chưa đo được.

## 2. Chuẩn bị phạm vi và dữ liệu đầu vào

Trước khi đánh giá, xác định phạm vi review:

- Service, môi trường, region/cluster và nhóm workload.
- Khoảng thời gian quan sát, ví dụ 30 ngày gần nhất hoặc một chu kỳ phát hành.
- Mức độ quan trọng của service và các SLO liên quan.
- Các rule, notification policy, receiver/contact point và runbook nằm trong phạm vi.
- Incident và thay đổi lớn xảy ra trong khoảng thời gian đó.
- Các đội sở hữu và người trực tham gia review.

Thu thập dữ liệu từ những nguồn phù hợp:

| Nguồn | Bằng chứng cần lấy | Câu hỏi chính |
|---|---|---|
| Prometheus/Grafana alert history | Firing, pending, resolved, No Data, Error, thời lượng | Rule có phát hiện đúng và đúng lúc không? |
| Alertmanager/Grafana notifications | Group, receiver, delivery success/failure, retry | Notification có tới đúng nơi không? |
| Incident/ticket system | Severity, acknowledge, mitigation, restore, closure | Alert có dẫn tới hành động và kết quả không? |
| SLI/SLO dashboard | Error budget, burn rate, availability, latency | Cảnh báo có bám sát tác động người dùng không? |
| Runbook và service catalog | Owner, dependency, escalation, thao tác | Người nhận có đủ thông tin để xử lý không? |
| Test/CI reports | Rule tests, route tests, canary, receiver tests | Hành vi có được kiểm chứng trước khi phát hành không? |
| Change/deploy history | Release, config, threshold, route changes | Vấn đề bắt đầu sau thay đổi nào? |

Chuẩn hóa timezone và định nghĩa thời gian trước khi tính số liệu. Ví dụ, `notification_sent_at`, `acknowledged_at` và `incident_created_at` là các mốc khác nhau; không dùng lẫn để tính MTTA hoặc detection delay.

## 3. Xây baseline có thể so sánh

Baseline phải phản ánh cả hoạt động bình thường và các sự kiện có ý nghĩa. Chọn cửa sổ đủ dài để bao gồm chu kỳ tải, lịch batch, ngày nghỉ hoặc đợt deploy thường gặp. Nếu chỉ dùng một ngày yên tĩnh, kết luận về noise và capacity có thể sai.

Tối thiểu nên thống kê:

- Số alert instance theo `alertname`, service, severity và failure domain.
- Số notification group, notification attempt, retry và delivery failure theo receiver.
- Số incident hợp lệ, incident không có hành động và duplicate incident.
- Thời gian từ lúc điều kiện xảy ra tới lúc alert firing, notification tới receiver và người trực acknowledge.
- Số lần alert flapping, No Data, Error và alert không có owner/runbook.
- Số lần SLO burn hoặc tác động người dùng xảy ra mà không có alert tương ứng.
- Tỷ lệ test rule/route/receiver đạt và số rule chưa có test.

Ghi lại định nghĩa từng chỉ số. Ví dụ “notification count” có thể tính số group notification, số lần gửi thực tế hoặc số retry; ba số này không tương đương. Baseline chỉ có ý nghĩa khi tử số, mẫu số, cửa sổ và cách loại trừ được mô tả rõ.

## 4. Scorecard chất lượng cảnh báo

Đánh giá mỗi rule hoặc nhóm rule theo các chiều sau:

| Chiều đánh giá | Câu hỏi | Bằng chứng gợi ý |
|---|---|---|
| Detection coverage | Các failure mode quan trọng có được phát hiện? | Incident replay, failure-mode matrix, SLO events |
| Detection delay | Alert có firing đủ sớm? | Event timeline, evaluation interval, `for`, burn-rate window |
| Actionability | Người nhận có biết bước tiếp theo? | Runbook, owner, phản hồi on-call, incident notes |
| Routing | Có đúng đội và đúng severity? | Labels, route test, contact point, delivery records |
| Noise | Có false positive, duplicate, flapping hoặc symptom spam? | Alert history, grouping, inhibition, incident correlation |
| Data quality | Metric có mới, đủ mẫu và đúng semantics? | Scrape health, No Data/Error, watermark, sample count |
| Security | Payload có tránh PII/secret và link an toàn? | Rule/template scan, canary test, access review |
| Maintainability | Rule có owner, mô tả, test và lịch review? | Rule inventory, Git history, CI result |

Có thể chấm từng chiều theo thang 0–3:

| Điểm | Ý nghĩa |
|---|---|
| 0 | Không có hoặc không hoạt động; chưa có bằng chứng |
| 1 | Có cấu hình nhưng chưa kiểm chứng hoặc còn lỗi đáng kể |
| 2 | Hoạt động và có test; còn một số khoảng trống có owner xử lý |
| 3 | Có bằng chứng vận hành, owner rõ, đạt mục tiêu và được review định kỳ |

Không cộng điểm để che một lỗ hổng nghiêm trọng. Một rule có tổng điểm cao nhưng không phát hiện outage của service tier-1 vẫn không đạt. Dùng scorecard để chỉ ra vấn đề; quyết định release phải dựa trên các tiêu chí bắt buộc theo tier và SLO.

## 5. Phân loại vấn đề tìm được

Khi review alert history và incident, phân loại từng trường hợp:

| Loại | Định nghĩa thực dụng | Ví dụ |
|---|---|---|
| True positive, actionable | Alert đúng và dẫn tới hành động có ích | Error budget burn tăng, on-call giảm thiểu lỗi |
| True positive, non-actionable | Triệu chứng đúng nhưng không có hành động riêng | Nhiều pod alert cùng một node failure |
| False positive | Alert firing nhưng điều kiện không phản ánh sự cố cần phản ứng | Tỷ lệ lỗi cao do mẫu số quá thấp |
| Duplicate | Nhiều alert/notification biểu diễn cùng một sự cố và cùng hành động | Service latency và nhiều pod latency cùng page một team |
| Flapping | Cùng alert chuyển trạng thái liên tục quanh ngưỡng | CPU alert firing/resolved mỗi vài phút |
| Missing detection | Có tác động hoặc failure mode nhưng không có alert phù hợp | Queue age vượt deadline nhưng chỉ theo dõi queue depth |
| Misrouted | Alert đúng nhưng tới sai đội, kênh hoặc severity | Production page tới channel staging |
| Delivery failure | Alert active nhưng notification không tới đích | Webhook trả 429, credential hết hạn |
| Stale/irrelevant | Notification đến muộn hoặc không còn hành động được | Firing cũ gửi sau khi incident đã resolved |
| Data/telemetry failure | Không thể kết luận sức khỏe do metric/query/target lỗi | Series biến mất bị hiểu nhầm là Normal |

Phân loại giúp tránh giải pháp sai. False positive cần sửa logic/threshold; duplicate cần xem grouping/inhibition; misroute cần sửa labels/route; delivery failure cần sửa receiver/queue; missing detection cần bổ sung tín hiệu hoặc test coverage.

## 6. Đánh giá mức độ bao phủ theo failure mode và SLO

Không đánh giá coverage bằng số lượng rule. Một trăm rule có thể vẫn bỏ lỡ một failure mode quan trọng. Hãy lập ma trận theo service journey và tác động:

| Failure mode | Tín hiệu quan sát | SLI/SLO chịu tác động | Alert hiện tại | Khoảng trống |
|---|---|---|---|---|
| Request lỗi tăng | Error ratio, success rate | Availability/success | `Checkout5xxHigh` | Thiếu minimum traffic hoặc phân tách endpoint |
| Request chậm | p95/p99, timeout | Latency | `CheckoutLatencyHigh` | Chưa gắn với traffic và SLO burn |
| Dependency unavailable | Timeout, connection error | Availability | `PaymentDependencyDown` | Chưa rõ owner/fallback |
| Queue xử lý chậm | Oldest age, lag, throughput | Freshness/completion | `OrderQueueBacklog` | Chỉ theo depth, chưa theo deadline |
| Job không hoàn tất | Last success, checkpoint, watermark | Data freshness | `ReconciliationStale` | Chưa phân biệt empty-run và missing input |
| Tài nguyên bão hòa | Throttling, pressure, OOM | Latency/availability | `NodeCpuHigh` | Utilization không phản ánh pod bị throttled |
| Telemetry mất | Scrape, heartbeat, query error | Observability | `TargetMissing` | Chưa phân biệt No Data và service down |

Thêm các failure mode theo kiến trúc thật của service. Với mỗi dòng, ghi rõ nguồn metric, cách tính, ngưỡng, cửa sổ, owner, runbook và test. Nếu không có alert, ghi đó là gap có mức ưu tiên, không tự tạo rule chỉ để lấp bảng.

### 6.1. Phân biệt cảnh báo tác động và cảnh báo nguyên nhân

Alert tác động thường trả lời “người dùng hoặc SLO có bị ảnh hưởng không?”. Alert nguyên nhân giúp trả lời “thành phần nào có thể gây ra tác động?”. Cả hai hữu ích nhưng không nhất thiết có cùng severity.

- Alert SLO burn hoặc error ratio diện rộng có thể page đội chịu trách nhiệm service.
- Alert node CPU, disk hoặc dependency có thể là warning nếu chưa có tác động và còn headroom.
- OOM lặp, queue age sắp vượt deadline hoặc disk time-to-full quá ngắn có thể cần page dù SLI chưa suy giảm rõ.
- Alert telemetry cần route tới owner quan sát nếu không thể đánh giá sức khỏe service.

Ghi rõ vai trò của mỗi rule trong hồ sơ để người review không nhầm alert chẩn đoán với alert cần đánh thức on-call.

## 7. Đo noise và khả năng hành động

Không có một chỉ số noise duy nhất. Dùng một nhóm số liệu:

| Chỉ số | Cách tính gợi ý | Điều cần lưu ý |
|---|---|---|
| Duplicate notification ratio | Notification được xác định trùng / tổng notification | Cần định nghĩa cùng incident, fingerprint và hành động |
| Non-actionable page ratio | Page không dẫn tới hành động / tổng page đã review | Cần phân loại bởi người trực, không suy từ severity |
| Flapping rate | Số alert có nhiều lần chuyển trạng thái trong cửa sổ / alert được theo dõi | Định nghĩa số lần chuyển và cửa sổ |
| Delivery failure rate | Delivery attempt thất bại / tổng attempt | Tách retry và lỗi vĩnh viễn |
| Missing detection count | Incident có tác động nhưng thiếu alert / incident đã review | Dựa trên postmortem và incident timeline |
| Runbook coverage | Alert quan trọng có runbook phù hợp / tổng alert quan trọng | Link tồn tại chưa chứng minh nội dung hữu ích |
| Ownership coverage | Alert có owner chính và backup / tổng alert đang hoạt động | Owner phải còn hiệu lực |

Ví dụ, trong 30 ngày có 120 notification page. Review cho thấy 24 notification là duplicate của incident khác và 12 page không có hành động riêng. Có thể tính:

\[
\text{Duplicate ratio} = \frac{24}{120} = 20\%
\]

\[
\text{Non-actionable ratio} = \frac{12}{120} = 10\%
\]

Hai nhóm có thể giao nhau. Không cộng chúng thành 30% noise nếu chưa khử trùng lặp. Ghi rõ quy tắc phân loại và giữ liên kết tới các incident đã review.

## 8. Đánh giá SLO và thời điểm phát cảnh báo

Với service có SLO, kiểm tra alert có phản ứng theo mức tiêu thụ error budget và thời gian còn lại hay không. Một threshold cố định có thể không phù hợp khi traffic hoặc độ quan trọng thay đổi.

Review cần trả lời:

- SLI có phản ánh đúng journey quan trọng của người dùng không?
- SLO target và compliance window có được ghi rõ không?
- Alert dùng multi-window/multi-burn-rate hay threshold đơn giản? Lý do?
- Cảnh báo có đủ nhanh để đội trực giảm thiểu trước khi budget bị tiêu thụ quá mức không?
- Tải thấp có làm tỷ lệ dao động và tạo page sai không?
- Error budget exhausted có tạo hành động quản trị phù hợp không?

Ví dụ, một service có SLO availability 99,9% theo cửa sổ 30 ngày. Review không chỉ xem tỷ lệ hiện tại; cần xem burn rate ở cửa sổ ngắn và dài, số request hợp lệ, vùng bị ảnh hưởng và thời gian phản ứng. Nếu SLO bị tiêu thụ nhanh trong 5 phút nhưng cửa sổ dài chưa thay đổi nhiều, cảnh báo multi-window có thể phát hiện sớm hơn một threshold theo ngày.

Không sao chép ngưỡng giữa các service chỉ vì chúng dùng cùng framework. Giữ cấu trúc rule có thể tái sử dụng, nhưng hiệu chỉnh target, traffic floor, window và severity theo hợp đồng dịch vụ.

## 9. Review labels, naming, grouping và inhibition

Với từng alert, kiểm tra:

- Tên alert mô tả rõ tín hiệu hoặc tác động, không gắn tên người hay giá trị biến động.
- Labels có `service`, `environment`, `team`, `severity` và failure domain cần thiết.
- Không có request ID, email, token, raw URL hoặc dữ liệu cardinality cao trong labels.
- Grouping gom đúng phạm vi hành động nhưng không trộn region/cluster độc lập.
- Inhibition có quan hệ nguyên nhân rõ và `equal` theo labels phù hợp.
- Route order, matcher và `continue` có chủ đích.
- Warning, page, ticket và telemetry alert tới đúng receiver.
- Repeat interval, acknowledgement và escalation không làm alert chưa xử lý bị quên.

Ví dụ review một route:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment, cluster, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: primary-oncall
    - matchers:
        - severity="warning"
      receiver: team-triage
```

Đây chỉ là ví dụ để review cấu trúc; các timer và receiver phải phù hợp chính sách thực tế. Test route bằng label sets đại diện, bao gồm alert không có `team`, region khác nhau và severity không hợp lệ.

## 10. Review runbook và khả năng xử lý

Một alert quan trọng cần chỉ rõ người nhận và hành động đầu tiên. Kiểm tra runbook theo các câu hỏi:

1. Runbook có mở được từ notification không?
2. Nội dung có đúng phiên bản service và môi trường không?
3. Metric/threshold trong runbook có khớp rule đang chạy không?
4. Có bước xác minh trước khi thay đổi production không?
5. Có nhánh theo region, endpoint, release, dependency hoặc data freshness không?
6. Có phân biệt mitigation với root-cause fix không?
7. Có owner, escalation, quyền cần thiết và điều kiện rollback không?
8. Có tiêu chí phục hồi và điều kiện đóng incident không?

Hãy yêu cầu một người trực chưa viết runbook thực hiện tabletop hoặc diễn tập. Nếu họ phải hỏi người viết mới biết dashboard nào mở hoặc thao tác nào an toàn, runbook chưa hoàn tất.

## 11. Review telemetry, data freshness và observability của chính alert

Alert chỉ đáng tin khi dữ liệu đầu vào đáng tin. Với mỗi rule, kiểm tra:

- Metric có được scrape hoặc query thành công không?
- Series biến mất có được phát hiện không?
- No Data, stale sample và query Error có semantics rõ không?
- Counter reset, low traffic và sample count có được xử lý không?
- Job nền có last-success, progress, checkpoint hoặc watermark phù hợp không?
- Resource alert có xem saturation/pressure cùng utilization không?
- Rule evaluation delay và notification delivery có được theo dõi riêng không?

Một chiến lược tốt cũng giám sát đường cảnh báo: rule evaluation, alert state, Alertmanager/Grafana notification pipeline, queue depth, oldest age, receiver failure và end-to-end canary. Nếu không, đội có thể không biết khi chính hệ thống cảnh báo bị hỏng.

## 12. Chọn cải tiến theo tác động và rủi ro

Không sửa mọi rule cùng lúc. Xếp hạng backlog theo bốn yếu tố:

- **Impact:** mức độ ảnh hưởng tới người dùng, SLO, dữ liệu hoặc nghĩa vụ vận hành.
- **Likelihood:** khả năng lỗi xảy ra hoặc tái diễn.
- **Detection gap:** mức độ thiếu cảnh báo hoặc trễ phát hiện hiện tại.
- **Effort/risk:** chi phí, độ phức tạp và nguy cơ thay đổi làm mất coverage.

Một cách ưu tiên đơn giản là dùng ma trận:

| Mức | Điều kiện | Hành động |
|---|---|---|
| P0 | Alert quan trọng bị mất, route sai hoặc secret/PII lộ | Khắc phục ngay theo incident/change process |
| P1 | Failure mode SLO quan trọng chưa được phát hiện hoặc page trễ | Ưu tiên trong chu kỳ gần nhất |
| P2 | Noise/duplicate cao, runbook thiếu, owner không rõ | Lên backlog có owner và deadline |
| P3 | Cải thiện mô tả, dashboard hoặc chuẩn hóa không ảnh hưởng detection | Gom vào đợt bảo trì |

Nếu dùng điểm số, ghi công thức và lý do. Không để một điểm tổng tự động quyết định mức ưu tiên khi có rủi ro bảo mật hoặc mất detection nghiêm trọng.

## 13. Chọn hành động: giữ, tune, merge, replace hay retire

Mỗi rule trong inventory cần một quyết định rõ:

| Quyết định | Khi nào dùng | Bằng chứng cần có |
|---|---|---|
| Keep | Rule phát hiện đúng, action rõ và đạt SLO | Test, owner, runbook và lịch sử vận hành |
| Tune | Threshold, `for`, window, labels hoặc severity chưa phù hợp | Baseline, replay và test biên |
| Merge/group | Nhiều rule trùng cùng failure domain/hành động | Incident correlation và route/grouping test |
| Replace | Tín hiệu hiện tại không phản ánh tác động hoặc semantics đã lỗi thời | Failure-mode gap, metric mới và parity test |
| Retire | Không còn workload/owner hoặc đã có coverage thay thế | Dependency check, consumer sign-off và rollback window |

Không retire một alert chỉ vì 30 ngày không firing. Nó có thể bảo vệ failure mode hiếm nhưng nghiêm trọng. Cần xem criticality, kiến trúc, lịch sử sự cố, test/fault injection và tín hiệu thay thế.

## 14. Thay đổi rule có kiểm soát

Mỗi thay đổi nên có một mục đích kiểm chứng được. Ví dụ “giảm notification” quá chung; mục tiêu tốt hơn là “gộp các PodNotReady cùng node vào một notification, đồng thời giữ alert NodeUnavailable và các region độc lập”.

Quy trình đề xuất:

1. Ghi vấn đề và bằng chứng hiện tại.
2. Nêu giả thuyết vì sao rule/route tạo kết quả chưa tốt.
3. Xác định hành vi mong muốn trước khi sửa.
4. Chọn thay đổi nhỏ nhất có thể giải quyết nguyên nhân.
5. Viết test firing, resolve, threshold boundary, missing data và label/routing.
6. Kiểm tra cú pháp bằng `promtool check rules` hoặc công cụ tương ứng.
7. Test route bằng `amtool` hoặc Grafana policy preview/test.
8. Chạy staging, replay hoặc shadow notification.
9. Triển khai từng bước và theo dõi alert coverage/delivery.
10. Rollback nếu alert quan trọng bị mất, trễ hoặc route sai.

Không thay expected test result chỉ để test xanh nếu chưa xác nhận ý nghĩa nghiệp vụ. Giữ lại diff, người review, thời gian triển khai và kết quả sau thay đổi.

## 15. Đo hiệu quả sau cải tiến

So sánh cùng định nghĩa và khoảng thời gian có thể đối chiếu. Nếu sau thay đổi không có sự cố tương tự, dùng replay/fault injection để kiểm tra detection coverage; không kết luận rằng rule mới tốt chỉ vì không có notification.

Các chiều so sánh:

| Chỉ số | Trước | Sau | Điều kiện đạt |
|---|---:|---:|---|
| Valid actionable pages | Baseline | Đo lại | Không giảm ngoài dự kiến |
| Duplicate notification ratio | Baseline | Đo lại | Giảm theo mục tiêu |
| Non-actionable page ratio | Baseline | Đo lại | Giảm, có phân loại và mẫu review |
| Detection delay | Baseline | Đo lại | Không vượt objective |
| Delivery success | Baseline | Đo lại | Đạt ngưỡng reliability đã định |
| Queue oldest age | Baseline | Đo lại | Trong giới hạn vận hành |
| Missing detection trong replay | Baseline | Đo lại | Không có regression nghiêm trọng |
| Runbook/owner/test coverage | Baseline | Đo lại | Đạt yêu cầu theo service tier |

Ví dụ, duplicate ratio giảm từ 20% xuống 8% là cải thiện 12 điểm phần trăm, tương đương giảm tương đối 60%. Cần báo cả hai cách diễn đạt để tránh nhầm. Nếu MTTA tăng hoặc một failure mode bị bỏ lỡ, thay đổi chưa đạt dù notification volume giảm.

### 15.1. Đọc kết quả khi mẫu nhỏ

Nếu chỉ có vài incident trong cửa sổ sau thay đổi, tỷ lệ có thể biến động mạnh. Ghi số lượng tuyệt đối, khoảng thời gian và độ tin cậy của kết luận. Dùng test/replay để bổ sung bằng chứng, nhưng phân biệt rõ kết quả mô phỏng với kết quả production.

## 16. Hoàn thiện hồ sơ chiến lược cảnh báo

Hồ sơ chiến lược là nguồn tham chiếu cho owner, reviewer và người trực. Nó nên trả lời: dịch vụ nào được bảo vệ, mục tiêu nào cần đạt, ai sở hữu, alert nào đang hoạt động, dữ liệu nào được dùng, thông báo đi đâu, xử lý thế nào và bằng chứng nào cho thấy thiết kế có hiệu quả.

Các phần tối thiểu:

1. **Document control:** tên, phiên bản, trạng thái, ngày review, người viết/reviewer và change reference.
2. **Purpose and scope:** service, môi trường, region, workload và phần nằm ngoài phạm vi.
3. **Service context:** tier, user journey, dependency và service owner.
4. **Objectives:** SLI/SLO, error budget, freshness/latency/availability objectives.
5. **Ownership:** primary/backup team, on-call schedule, escalation và service catalog reference.
6. **Signal inventory:** metric, unit, source, labels, query, freshness và known limitation.
7. **Rule inventory:** alertname, condition, threshold, window, `for`, severity, owner và runbook.
8. **Grouping/routing:** group key, route/policy, receiver, inhibition và silence/mute policy.
9. **Notification contract:** firing/resolved, retry, acknowledgement, escalation và delivery evidence.
10. **Security/governance:** data classification, label allowlist, secret handling, RBAC và retention.
11. **Runbooks:** xác minh, nhánh chẩn đoán, mitigation, escalation và recovery criteria.
12. **Testing:** rule tests, route tests, receiver/canary tests, replay và fault injection.
13. **Results:** baseline, scorecard, incident evidence và cải tiến gần nhất.
14. **Exceptions and risks:** ngoại lệ có owner, lý do, expiry và biện pháp bù.
15. **Review cadence:** lịch review, trigger review sớm và người chịu trách nhiệm.

## 17. Mẫu hồ sơ có thể điền

Sử dụng mẫu dưới đây làm bản nháp. Thay placeholder bằng thông tin đã xác minh; không bịa số liệu hoặc owner. Nếu chưa có bằng chứng, ghi `TBD` kèm người chịu trách nhiệm và hạn hoàn thành.

```yaml
alerting_strategy:
  document:
    title: "[Service] Alerting Strategy"
    version: "0.1"
    status: draft
    last_reviewed_at: "[UTC timestamp]"
    owner: "[team/service owner]"
    reviewers: []
    change_reference: "[PR/change/ticket]"

  scope:
    service: "[service name]"
    tier: "[tier]"
    environments: [production]
    regions: []
    included_workloads: []
    exclusions: []

  objectives:
    slis: []
    slos: []
    freshness_objectives: []
    response_objectives: []

  ownership:
    primary_team: "[team]"
    backup_team: "[team]"
    on_call_reference: "[schedule link]"
    escalation_reference: "[policy link]"

  signals: []
  rules: []
  routing: []
  inhibition: []
  notification_contract: {}
  security_controls: []
  runbooks: []
  tests: []

  review:
    baseline_window: "[start/end UTC]"
    scorecard: {}
    findings: []
    improvement_items: []
    residual_risks: []

  exceptions: []
  next_review_at: "[UTC timestamp]"
```

Đây là cấu trúc hồ sơ tham khảo, không phải schema YAML bắt buộc của hệ thống. Điều chỉnh theo chuẩn tài liệu của tổ chức và lưu trong kho được quản lý phiên bản. Không đưa secret, PII hoặc token vào hồ sơ.

## 18. Quản lý ngoại lệ và rủi ro còn lại

Một số rule có thể chưa đạt chuẩn vì giới hạn telemetry, dependency hoặc khả năng của nền tảng. Không che giấu các khoảng trống này.

Mỗi ngoại lệ cần có:

- Mô tả chính xác phần chưa đáp ứng.
- Tác động nếu failure mode xảy ra.
- Lý do chưa thể khắc phục ngay.
- Biện pháp bù, ví dụ synthetic check, manual review hoặc dashboard watch.
- Owner có thẩm quyền chấp nhận rủi ro.
- Ngày hết hạn và ngày review lại.
- Điều kiện đóng ngoại lệ.

Không dùng ngoại lệ vô thời hạn. Khi hết hạn, phải đóng, gia hạn có phê duyệt hoặc nâng thành backlog ưu tiên.

## 19. Lịch review và trigger review sớm

Chọn nhịp review theo tier và tốc độ thay đổi của service. Ví dụ:

| Loại review | Nhịp gợi ý | Nội dung |
|---|---|---|
| Tier-1/critical | Hàng tháng và sau incident lớn | SLO, detection gap, route, delivery, runbook, owner |
| Tier-2 | Hàng quý và sau thay đổi kiến trúc | Threshold, noise, test coverage, dependency |
| Tier-3/internal | Theo quý hoặc nửa năm | Rule relevance, ownership, stale alert, cost |
| Sau incident | Trong post-incident review | Alert có phát hiện, định tuyến và hỗ trợ xử lý đúng không? |
| Sau migration/platform change | Trước và sau cutover | State parity, labels, notification, rollback |

Trigger review sớm khi service đổi SLO, thêm region, thay dependency, chuyển on-call, thay datasource, đổi alert platform, phát hiện lộ dữ liệu hoặc có incident không được phát hiện đúng lúc.

## 20. Bài thực hành: rà soát một service checkout

### Bối cảnh

Một service checkout chạy production ở hai region. Nhóm vận hành có các alert sau:

| Alert | Điều kiện hiện tại | Severity | Vấn đề được phản ánh từ review |
|---|---|---|---|
| `Checkout5xxHigh` | Error ratio > 5% trong 5m, `for: 2m` | page | Có page khi traffic rất thấp |
| `CheckoutP95High` | p95 > 800 ms trong 5m | page | Trùng nhiều instance và thiếu runbook theo endpoint |
| `CheckoutCpuHigh` | CPU utilization node > 90% trong 10m | page | Node CPU cao nhưng chưa có tác động service; pod throttling lại không được phát hiện |
| `PaymentProviderTimeout` | Timeout ratio > 3% trong 5m | warning | Chưa route tới owner payment integration |
| `OrderQueueDepthHigh` | Queue depth > 20.000 | warning | Không theo dõi oldest age hoặc deadline nghiệp vụ |
| `CheckoutTargetMissing` | `up == 0` | warning | Không phát hiện target series biến mất khỏi discovery |

Trong 30 ngày:

- Có 120 page notifications; 24 notification được xác định là duplicate và 12 page không dẫn tới hành động riêng. Hai nhóm có thể giao nhau.
- 3 incident có SLO impact nhưng alert đầu tiên đến muộn hơn 10 phút.
- 2 lần webhook delivery thất bại do receiver rate limit.
- 1 incident queue backlog vượt deadline dù queue depth chưa vượt ngưỡng.
- 2 alert rule chưa có test `promtool`; 3 runbook không có người xác nhận gần đây.
- Chưa có review gần nhất cho No Data/Error behavior sau thay đổi datasource.

### Nhiệm vụ A — Xây scorecard và phân loại

1. Chấm điểm từng chiều detection, delay, actionability, routing, noise, data quality, security và maintainability.
2. Phân loại các vấn đề trong bảng alert theo false positive, duplicate, missing detection, misroute, delivery failure hoặc telemetry gap.
3. Xác định alert nào là impact alert và alert nào là diagnostic/resource alert.
4. Ghi bằng chứng còn thiếu thay vì tự suy diễn.

### Nhiệm vụ B — Chọn cải tiến ưu tiên

Đề xuất ít nhất năm cải tiến, mỗi cải tiến phải có:

- Vấn đề và bằng chứng.
- Hành vi hiện tại và hành vi mong muốn.
- Thay đổi rule/route/template/runbook cụ thể.
- Rủi ro che mất detection hoặc làm tăng delay.
- Test cần chạy và owner chịu trách nhiệm.
- Điều kiện rollback.

### Nhiệm vụ C — Viết test cho thay đổi

Viết các kịch bản kiểm thử tối thiểu:

1. Error ratio cao nhưng traffic dưới floor: không page.
2. Error ratio cao và traffic đủ: pending rồi page đúng thời gian.
3. Một region lỗi, region còn lại khỏe: route/group không trộn hai failure domain.
4. Node CPU cao nhưng SLI khỏe: warning/ticket theo chính sách, không page chỉ từ utilization.
5. Pod bị throttling cùng latency tăng: alert impact được phát hiện.
6. Queue depth thấp hơn ngưỡng nhưng oldest age vượt deadline: alert theo age firing.
7. Target series biến mất: telemetry/discovery alert phát hiện được.
8. Webhook trả 429: retry/backoff hoạt động, queue oldest age được theo dõi.
9. No Data/Error sau datasource change: không bị ánh xạ nhầm thành Normal.
10. Firing/resolved notification: tới đúng receiver và cập nhật đúng incident/thread.

### Nhiệm vụ D — Hoàn thiện hồ sơ

Điền mẫu ở phần 17 bằng dữ liệu từ bài thực hành. Đặt `TBD` cho mục chưa có bằng chứng, gán owner và due date. Tạo danh sách ngoại lệ có expiry; xác định ngày review tiếp theo.

## 21. Ví dụ improvement backlog và change record

Ví dụ backlog:

| ID | Vấn đề | Ưu tiên | Hành động | Owner | Điều kiện hoàn tất |
|---|---|---|---|---|---|
| ALRT-01 | Error ratio page khi traffic thấp | P1 | Thêm traffic floor và test boundary | Checkout team | Test low/high traffic đạt; không bỏ lỡ replay incident |
| ALRT-02 | P95 alert duplicate theo instance | P2 | Chuẩn hóa labels và group theo service/region | SRE | Group test giữ riêng hai region |
| ALRT-03 | CPU node page không có impact | P2 | Tách capacity warning và workload saturation alert | Platform | CPU warning không page; throttling + latency được phát hiện |
| ALRT-04 | Queue age vượt deadline nhưng không alert | P1 | Bổ sung oldest-age SLI/alert | Data/Order team | Replay quá deadline tạo alert đúng thời điểm |
| ALRT-05 | Target discovery mất series không được phát hiện | P1 | So sánh target inventory kỳ vọng | Platform | Test missing series phát hiện một target biến mất |
| ALRT-06 | Webhook rate limit | P1 | Bounded retry, backoff, jitter và queue monitoring | Observability | Test 429 không tạo retry storm; delivery đạt mục tiêu |

Ví dụ change record:

```yaml
change:
  id: ALRT-01
  title: Add traffic floor to checkout error alert
  owner: checkout-team
  reviewer: sre-oncall
  reason: "Low request volume caused unstable error ratio pages."
  before:
    condition: "error_ratio > 0.05"
    for: 2m
  after:
    condition: "error_ratio > 0.05 and request_rate > 1"
    for: 2m
  tests:
    - low_traffic_high_ratio_no_page
    - sustained_high_ratio_with_traffic_pages
    - region_labels_preserved
  rollout: staging_then_canary
  rollback_if:
    - "replayed critical incident is not detected"
    - "detection delay exceeds the agreed objective"
  evidence: "[CI run / replay report / change reference]"
```

Các giá trị trong ví dụ là giả định cho bài tập, không phải ngưỡng khuyến nghị cho mọi service. Đặc biệt, traffic floor `1` cần được hiệu chỉnh theo throughput thực tế và mức độ quan trọng của endpoint.

## 22. Tiêu chí chấp nhận kết quả thực hành

Bài thực hành đạt khi:

- Có baseline và định nghĩa chỉ số đủ để người khác tính lại.
- Scorecard có bằng chứng, không chỉ có điểm.
- Các vấn đề được phân loại đúng theo nguyên nhân.
- Improvement backlog có ưu tiên, owner, hạn và điều kiện hoàn tất.
- Mỗi thay đổi có test cho trường hợp tốt, xấu và biên quan trọng.
- Không giảm noise bằng cách che alert độc lập hoặc trì hoãn detection vượt objective.
- Có bằng chứng route, receiver và resolved notification.
- Hồ sơ chiến lược có phiên bản, scope, SLO, ownership, rule inventory, runbook, test, security và ngoại lệ.
- Mục chưa biết được ghi `TBD`, có owner và due date.
- Có ngày review tiếp theo và trigger review sớm.

## 23. Những lỗi thường gặp khi review và hoàn thiện hồ sơ

- **Chỉ đếm số notification:** không phân biệt retry, duplicate và incident độc lập. Chuẩn hóa định nghĩa trước khi tính.
- **Giảm page bằng cách tăng mọi timer:** có thể làm chậm phát hiện sự cố thật. Test detection delay và SLO burn.
- **Chấm điểm theo cảm giác:** khó so sánh giữa đội. Gắn mỗi điểm với log, test, incident hoặc owner evidence.
- **Coi không firing là rule tốt:** có thể là missing detection hoặc dữ liệu không được scrape. Replay failure mode.
- **Retire alert vì lâu không dùng:** có thể bỏ mất bảo vệ cho failure hiếm. Xác minh criticality và coverage thay thế.
- **Gộp alert theo tên giống nhau:** các service/region có thể cần hành động khác. Group theo failure domain và owner.
- **Hồ sơ chỉ chứa cấu hình hiện tại:** không có lý do, lịch sử, test hoặc ngoại lệ. Ghi decision và change reference.
- **Để TBD không có owner:** khoảng trống kéo dài vô hạn. Gắn due date và escalation.
- **Đóng cải tiến khi CI xanh:** CI không chứng minh receiver hoặc on-call workflow hoạt động. Bổ sung end-to-end test.
- **Không review sau migration:** semantics No Data/Error, pending/recovery và resolved có thể thay đổi. Chạy parity test.

## 24. Checklist hoàn thiện hồ sơ chiến lược

- [ ] Phạm vi service, tier, environment, region và dependency đã rõ.
- [ ] SLI/SLO, error budget và response objectives được ghi bằng định nghĩa đo được.
- [ ] Owner chính, backup, on-call và escalation đã xác nhận.
- [ ] Signal inventory có metric, unit, source, freshness và giới hạn.
- [ ] Rule inventory có query, threshold, window, `for`, severity, labels và runbook.
- [ ] Alert impact và diagnostic được phân biệt.
- [ ] Grouping, inhibition, routing, silence/mute và repeat policy có test.
- [ ] Firing/resolved delivery, retry và receiver health có bằng chứng.
- [ ] No Data, Error, missing series và stale data có semantics rõ.
- [ ] Security controls bao gồm label allowlist, secret handling, RBAC và retention.
- [ ] Runbook có xác minh, mitigation, escalation, rollback và recovery criteria.
- [ ] Rule/route/receiver test được lưu cùng phiên bản cấu hình.
- [ ] Baseline, scorecard và improvement backlog có owner.
- [ ] Ngoại lệ có lý do, biện pháp bù, người chấp nhận và expiry.
- [ ] Hồ sơ có version, reviewer, change reference và ngày review tiếp theo.

## 25. Tự đánh giá sau bài thực hành

Trả lời các câu hỏi sau bằng bằng chứng của bài tập:

1. Có bao nhiêu page notification thực sự dẫn tới hành động? Cách phân loại duplicate và non-actionable có chồng lấn không?
2. Failure mode nào có tác động SLO nhưng hiện chưa được phát hiện đủ sớm?
3. Thay đổi nào giảm noise mà vẫn giữ detection coverage? Test nào chứng minh điều đó?
4. Nếu receiver lỗi trong 15 phút, đội có biết queue oldest age và delivery status không?
5. Nếu metric biến mất, hệ thống phân biệt No Data với Normal bằng cách nào?
6. Ai sở hữu từng rule quan trọng và ai là backup khi primary team không phản hồi?
7. Ngoại lệ nào còn mở, khi nào hết hạn và ai chấp nhận rủi ro?
8. Hồ sơ hiện tại có giúp một người mới trực hiểu alert và xử lý bước đầu mà không cần hỏi tác giả không?

Mỗi câu trả lời nên dẫn tới một bằng chứng hoặc một action item. Nếu không có dữ liệu, ghi rõ khoảng trống thay vì đoán.

## Kết luận

Rà soát chiến lược cảnh báo là một vòng cải tiến dựa trên bằng chứng. Bắt đầu bằng baseline và scorecard; phân loại false positive, duplicate, missing detection, misroute và delivery failure; đánh giá coverage theo failure mode và SLO; sau đó chọn thay đổi nhỏ, có test và rollback. Đo lại cả noise lẫn khả năng phát hiện, thời gian phản ứng và độ tin cậy delivery. Hồ sơ chiến lược chỉ hoàn thiện khi có owner, mục tiêu, rule inventory, routing, runbook, security, test evidence, ngoại lệ có hạn và lịch review tiếp theo.
