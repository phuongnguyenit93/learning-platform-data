# Giám sát lỗi truy vấn, thời gian đánh giá và quy tắc bị bỏ lỡ

Một alert rule chỉ bảo vệ dịch vụ khi hệ thống có thể đọc dữ liệu, chạy truy vấn, đánh giá điều kiện đúng lịch và chuyển trạng thái tới notification pipeline. Nếu query lỗi, evaluation kéo dài hơn chu kỳ, rule group bị bỏ lỡ hoặc dữ liệu không được cập nhật, cảnh báo có thể đến muộn hoặc không xuất hiện. Dashboard dịch vụ vẫn có thể trông bình thường nếu chính pipeline đánh giá alert đang gặp lỗi.

Trong DEVOPS_ALERTING_STRATEGY, độ tin cậy của cảnh báo phải được giám sát như một dịch vụ production. Cần phân biệt lỗi truy vấn với không có dữ liệu, đo thời gian đánh giá và độ trễ lịch chạy, phát hiện rule group không được đánh giá, theo dõi cấu hình và tài nguyên của evaluator, rồi kiểm tra độc lập đường gửi notification. Bài học này mô tả cách lập tín hiệu, đọc metric, điều tra nguyên nhân và kiểm thử để biết alert rule có thực sự được chạy đúng hạn hay không.

## 1. Nhìn toàn bộ chuỗi đánh giá alert

Một rule không chạy độc lập. Nó phụ thuộc vào nhiều thành phần:

```mermaid
flowchart LR
    A[Ứng dụng / exporter] --> B[Scrape hoặc ingest]
    B --> C[TSDB / log store / data source]
    C --> D[Query engine]
    D --> E[Rule scheduler / evaluator]
    E --> F[Rule state: normal, pending, firing, error/no data]
    F --> G[Alertmanager / Grafana notification policy]
    G --> H[Contact point / receiver]
    H --> I[Người trực hoặc hệ thống đích]
```

Mỗi chặng có thể hỏng theo cách khác nhau:

| Chặng | Lỗi thường gặp | Dấu hiệu cần theo dõi |
|---|---|---|
| Scrape/ingest | Target down, remote write lag, log pipeline drop | Scrape health, ingest lag, target count, sample freshness |
| Data source | Store unavailable, timeout, permission denied | Query error, datasource health, request latency |
| Query engine | Query quá tốn tài nguyên, timeout, memory pressure | Query duration, timeout/error count, concurrency, queue |
| Scheduler/evaluator | Group không được chạy, evaluation chậm hoặc bị bỏ lỡ | Last evaluation time, duration, missed iteration, scheduler lag |
| Rule state | No Data/Error bị hiểu nhầm, state giữ cũ | Rule state, evaluation result, state transition timestamp |
| Notification pipeline | Alert không được gửi, receiver lỗi hoặc route sai | Notification attempts, delivery failures, queue/retry |

Để khoanh vùng đúng, phải biết lỗi dừng ở bước nào. Query chạy thành công không chứng minh notification đã gửi; notification gửi thành công cũng không chứng minh rule được đánh giá đúng lịch trong mọi chu kỳ.

## 2. Phân biệt các trạng thái đánh giá

Các trạng thái sau không đồng nghĩa:

- **Evaluation success:** evaluator chạy query và xử lý kết quả theo rule mà không gặp lỗi thực thi.
- **Evaluation error:** query hoặc quá trình đánh giá thất bại, ví dụ timeout, lỗi cú pháp, lỗi datasource hoặc vượt giới hạn tài nguyên.
- **No Data:** query chạy nhưng không trả về series/row phù hợp hoặc không có dữ liệu trong phạm vi đánh giá.
- **Stale data:** có dữ liệu nhưng timestamp/sample không còn mới so với thời điểm hiện tại.
- **Missed evaluation:** một lần đánh giá dự kiến không diễn ra hoặc không hoàn thành đúng lịch theo semantics của scheduler.
- **Slow evaluation:** lần đánh giá có chạy nhưng mất thời gian quá dài so với chu kỳ hoặc ngân sách độ trễ.
- **Notification failure:** alert đã được tạo/cập nhật nhưng không chuyển được tới receiver theo hợp đồng gửi.

Một query trả về rỗng có thể là kết quả hợp lệ, chẳng hạn không có request lỗi trong cửa sổ. Nhưng nếu metric bắt buộc biến mất vì exporter down, kết quả rỗng không thể được hiểu là hệ thống khỏe. Cần phân biệt no-data có chủ đích với mất telemetry.

## 3. Thời gian đánh giá và các mốc cần đo

Với một rule group có evaluation interval là (I), hệ thống thường dự kiến chạy đánh giá theo chu kỳ đó. Các mốc nên được quan sát riêng:

| Mốc | Ý nghĩa |
|---|---|
| `scheduled_at` | Thời điểm scheduler dự kiến chạy lần đánh giá |
| `evaluation_started_at` | Evaluator thực sự bắt đầu chạy |
| `evaluation_finished_at` | Lần đánh giá kết thúc hoặc trả lỗi |
| `evaluation_duration` | Thời gian từ bắt đầu tới kết thúc |
| `last_success_at` | Lần gần nhất query/rule được đánh giá thành công |
| `last_attempt_at` | Lần gần nhất evaluator thử chạy, kể cả thất bại |
| `notification_sent_at` | Thời điểm notification được tạo/gửi sau khi state thay đổi |

Hai phép đo đặc biệt quan trọng:

\[
\text{Evaluation duration} = \text{finished\_at} - \text{started\_at}
\]

\[
\text{Evaluation age} = \text{now} - \text{last evaluation timestamp}
\]

Duration cho biết một lần chạy tốn bao lâu; age cho biết evaluator đã không chạy trong bao lâu. Duration thấp ở lần chạy gần nhất không chứng minh scheduler vẫn tiếp tục chạy. Ngược lại, một lần evaluation kéo dài 40 giây có thể vẫn hoàn thành trước chu kỳ 1 phút nhưng gần như không còn headroom.

## 4. Missed evaluation khác với evaluation chậm

Một lần đánh giá chậm vẫn có thể hoàn thành. Một lần bị bỏ lỡ có thể không bắt đầu hoặc không được scheduler thực hiện trong slot dự kiến. Tùy engine và phiên bản, cách scheduler xử lý khi lần trước chưa kết thúc có thể là bỏ slot, xếp hàng, chạy nối tiếp hoặc ghi nhận missed iteration.

Ví dụ rule group chạy mỗi 60 giây:

```text
10:00:00  Evaluation bắt đầu
10:00:48  Evaluation kết thúc
10:01:00  Slot kế tiếp đến hạn
10:01:50  Evaluation tiếp theo kết thúc
```

Trong ví dụ, evaluation duration gần chu kỳ và có thể gây trễ state/notification. Nếu scheduler không thể bắt đầu slot 10:02:00 do backlog hoặc worker thiếu, đó có thể là missed iteration theo metric của engine.

Không suy ra missed evaluation chỉ từ việc không thấy notification. Rule có thể đã được đánh giá thành công và kết quả là normal; alert có thể đang pending; notification có thể bị group, inhibit, silence hoặc route sang contact point khác. Cần xem timestamp evaluation và rule state trước khi kết luận.

## 5. Những nguyên nhân phổ biến khiến query evaluation lỗi

| Nhóm nguyên nhân | Ví dụ | Bằng chứng cần tìm |
|---|---|---|
| Query syntax/semantics | Metric đổi tên, label không còn, PromQL/LogQL sai cú pháp | Error message, query inspector, rule definition |
| Data source | Endpoint không truy cập được, TLS/auth lỗi, rate limit | Datasource health, HTTP status, provider logs |
| Query quá nặng | Range quá dài, cardinality cao, join/subquery phức tạp | Duration, samples scanned, memory/CPU, query log |
| Resource exhaustion | Evaluator thiếu CPU/RAM, GC pause, OOM/restart | Container metrics, restart reason, scheduler backlog |
| Concurrency | Quá nhiều rule cùng đánh giá, nhiều query đồng thời | Active evaluations, queue, duration theo group |
| Storage/remote read | TSDB compaction, remote store chậm, timeout | Storage latency, remote read error, ingestion lag |
| Rule configuration | Rule group invalid, file chưa load, group bị disable | Reload result, config validation, rule inventory |
| Permission/tenant | Datasource credential hết hạn, tenant scope sai | Auth error, permission audit, tenant mapping |

Một lỗi query lặp lại thường tạo ra nhiều log nhưng không nhất thiết tạo alert service-level. Cần có cảnh báo độc lập về evaluation failure và query pipeline để người trực biết các rule quan trọng có thể đang mất khả năng phát hiện.

## 6. Theo dõi metric nội bộ của Prometheus

Prometheus thường cung cấp các metric nội bộ hữu ích cho rule evaluation. Tên metric, label và availability có thể thay đổi theo phiên bản hoặc bản phân phối; hãy kiểm tra endpoint `/metrics` của đúng instance đang chạy trước khi đưa query vào production.

Các metric thường gặp gồm:

| Metric | Cách dùng |
|---|---|
| `prometheus_rule_evaluation_failures_total` | Đếm lỗi trong quá trình đánh giá rule |
| `prometheus_rule_evaluations_total` | Đếm số lần đánh giá rule |
| `prometheus_rule_evaluation_duration_seconds` | Phân bố thời gian đánh giá rule |
| `prometheus_rule_group_iterations_missed_total` | Đếm iteration của rule group bị bỏ lỡ nếu phiên bản cung cấp |
| `prometheus_rule_group_last_evaluation_timestamp_seconds` | Timestamp lần đánh giá gần nhất của group nếu có |
| `prometheus_rule_group_last_duration_seconds` | Duration lần đánh giá gần nhất của group nếu có |

Một số metric có thể không tồn tại ở phiên bản cũ, tên/label có thể khác hoặc chỉ xuất hiện khi subsystem tương ứng được bật. Không copy nguyên query từ tài liệu khác mà chưa xác minh series thực tế.

### Đếm lỗi đánh giá trong 5 phút

```promql
sum(increase(prometheus_rule_evaluation_failures_total[5m]))
```

Nếu metric có label `rule_group` hoặc `rule`, có thể phân đoạn:

```promql
sum by (rule_group) (
  increase(prometheus_rule_evaluation_failures_total[5m])
)
```

### Tỷ lệ lỗi đánh giá

```promql
sum(rate(prometheus_rule_evaluation_failures_total[5m]))
/
clamp_min(
  sum(rate(prometheus_rule_evaluations_total[5m])),
  1e-9
)
```

Tỷ lệ giúp phân biệt một lỗi đơn lẻ với lỗi thường xuyên. Tuy nhiên, một rule quan trọng có thể chỉ đánh giá một lần mỗi vài phút; tỷ lệ tổng toàn Prometheus có thể che lỗi của group đó. Nên theo dõi cả tổng quan lẫn group trọng yếu.

## 7. Đo evaluation duration và headroom

Nếu evaluation interval là 1 phút, một rule group mất 55 giây mỗi lần chạy đang ở trạng thái mong manh dù vẫn hoàn tất. Một lần chậm hơn interval có thể làm scheduler bỏ slot hoặc backlog tùy cách triển khai.

Với histogram duration:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(prometheus_rule_evaluation_duration_seconds_bucket[5m])
  )
)
```

Để phân đoạn theo group nếu metric có label:

```promql
histogram_quantile(
  0.95,
  sum by (rule_group, le) (
    rate(prometheus_rule_evaluation_duration_seconds_bucket[5m])
  )
)
```

So sánh duration với interval của group, không chỉ với một ngưỡng cố định toàn hệ thống. Có thể đặt warning khi p95 vượt 50–70% interval và page/urgent ticket khi duration thường xuyên chạm hoặc vượt interval đối với rule có criticality cao. Các tỷ lệ là điểm khởi đầu cần hiệu chỉnh.

Headroom là phần thời gian còn lại để hoàn tất evaluation trước slot kế tiếp. Nếu duration tăng liên tục, query có thể vẫn thành công nhưng độ trễ phát hiện tăng, đặc biệt khi có nhiều group chạy cùng thời điểm.

## 8. Phát hiện rule group không được đánh giá

Nếu metric last evaluation timestamp có sẵn, có thể đo tuổi lần đánh giá gần nhất:

```promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds
```

Ví dụ cảnh báo group không được đánh giá trong hơn 2 phút:

```promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 120
```

Ngưỡng phải dựa trên interval thực tế của group. Với group chạy mỗi 5 phút, ngưỡng 120 giây sẽ luôn firing dù hệ thống hoạt động đúng. Với group chạy mỗi 30 giây, chờ 10 phút mới cảnh báo có thể quá muộn.

Metric `prometheus_rule_group_iterations_missed_total` (nếu có) cho biết số slot bị bỏ lỡ:

```promql
sum by (rule_group) (
  increase(prometheus_rule_group_iterations_missed_total[10m])
) > 0
```

Khi không có metric per-group, dùng metric health tổng hợp, log evaluator hoặc API/rule status của nền tảng. Cần kết hợp `absent()` hoặc inventory rule groups để phát hiện group biến mất hoàn toàn; một query chỉ lọc trên metric tồn tại sẽ không phát hiện series đã mất.

## 9. Phân biệt no-data, stale data và query error

Ba tình huống cần có hành vi khác nhau:

| Tình huống | Query có chạy? | Kết quả | Phản ứng gợi ý |
|---|---|---|---|
| No Data hợp lệ | Có | Không có series/row trong cửa sổ | Có thể giữ normal hoặc chuyển no-data theo ngữ nghĩa rule |
| Stale data | Có thể có | Series tồn tại nhưng sample cũ/không cập nhật | Cảnh báo freshness/ingestion; không xem như healthy |
| Query error | Không hoàn tất thành công | Timeout, parse, auth hoặc datasource error | Ghi evaluation error, điều tra query/data source và cảnh báo pipeline |

Ví dụ, `up == 0` có thể phát hiện target scrape thất bại nếu series vẫn tồn tại. Nhưng nếu target bị xóa khỏi service discovery, series `up` có thể biến mất; khi đó cần alert cho target expected inventory hoặc dùng `absent()` theo cách phù hợp. Với log query, không có log trong cửa sổ có thể là bình thường hoặc shipper đang chết; cần metric pipeline health riêng.

Trong Grafana Alerting, trạng thái No Data và Error có thể được cấu hình để giữ trạng thái, tạo alert riêng hoặc xử lý theo policy của phiên bản. Hãy kiểm tra hành vi thực tế của rule group và lựa chọn xử lý No Data/Error; không giả định mọi Grafana instance dùng cùng cấu hình mặc định.

## 10. Grafana Alerting: theo dõi trạng thái rule và evaluator

Grafana Unified Alerting có thể đánh giá rule theo scheduler nội bộ hoặc thông qua data source-managed rules, tùy loại rule và cấu hình. Khi điều tra, cần xác định rule thuộc loại nào vì nơi đánh giá và metric nội bộ khác nhau.

Những thông tin nên kiểm tra:

- Rule state: Normal, Pending, Alerting/Firing, No Data hoặc Error tùy phiên bản/UI.
- Evaluation group/interval và thời điểm evaluation gần nhất.
- Query inspector và lỗi từ datasource.
- Evaluation duration và thời gian chờ scheduler nếu metric cung cấp.
- Datasource UID, health, credential và timeout.
- Rule provisioning/reload errors, folder/namespace và quyền truy cập.
- Grafana server logs và alerting subsystem metrics.

Grafana có các metric nội bộ cho alerting/evaluation nhưng tên và label phụ thuộc phiên bản. Hãy kiểm tra `/metrics` của Grafana và tài liệu tương ứng phiên bản đang chạy trước khi xây dashboard. Không dùng metric notification delivery để kết luận evaluation thành công; đó là các chặng khác nhau.

## 11. Query chậm: tối ưu theo dữ liệu và cấu trúc rule

Query chậm thường là nguyên nhân làm evaluation duration tăng. Những vấn đề phổ biến:

- Range selector quá dài hoặc subquery có độ phân giải quá nhỏ.
- Cardinality cao do label động như request ID, user ID hoặc raw URL.
- Join vector không cần thiết hoặc join trên nhiều label.
- Dùng regex rộng khiến query quét quá nhiều series/log streams.
- Tính quantile từ dữ liệu chưa aggregate đúng hoặc quét histogram quá lớn.
- Nhiều rule lặp lại cùng một phép tính đắt tiền.
- Query chạm remote store/remote read có latency cao.
- Một rule group có quá nhiều rule và chạy cùng thời điểm với nhóm khác.

Các cách cải thiện:

1. Dùng recording rules cho biểu thức tổng hợp đắt tiền được tái sử dụng.
2. Giảm label cardinality ngay ở instrumentation và pipeline ingest.
3. Giới hạn time range, resolution và scope theo service/environment.
4. Lọc label cụ thể trước khi dùng regex hoặc phép biến đổi phức tạp.
5. Tách rule group theo criticality và chu kỳ đánh giá phù hợp.
6. Tránh chạy hàng trăm query giống nhau; chuẩn hóa biểu thức dùng chung.
7. Đo samples scanned, query duration và memory trước/sau thay đổi.
8. Kiểm tra ảnh hưởng tới độ trễ detection trước khi tăng evaluation interval.

Không tăng interval để che query chậm nếu điều đó làm cảnh báo SLO đến muộn. Cần xem alert criticality, detection objective và ngân sách độ trễ của service.

## 12. Rule group scheduling và tải evaluator

Rule group gom các rule được đánh giá cùng lịch hoặc cùng ngữ cảnh. Quá nhiều rule trong một group, query nặng hoặc lịch chạy trùng nhau có thể tạo burst tải.

Kiểm tra:

- Số rule trong mỗi group và tổng số group.
- Evaluation interval, offset hoặc cách phân tán lịch nếu nền tảng hỗ trợ.
- Duration p50/p95/max của từng group.
- Số lần missed iteration và queue/backlog nếu có.
- CPU, memory, GC, goroutine/thread và restart của evaluator.
- Concurrency limit, query timeout và datasource rate limit.
- Group nào chứa rule SLO/page quan trọng nhất.

Không đặt tất cả rule critical vào cùng một group chỉ vì muốn chúng chạy đồng thời. Một query chậm có thể làm cả group bị ảnh hưởng tùy semantics của engine. Ngược lại, tách quá nhiều group với interval rất ngắn có thể tăng overhead scheduler. Thiết kế group theo dependency, criticality và đặc tính query.

## 13. Rule bị bỏ lỡ vì cấu hình hoặc triển khai

Không phải mọi rule không chạy đều do query engine quá tải. Rule có thể không được nạp hoặc không còn tồn tại:

- File rule sai YAML, sai PromQL hoặc không pass validation.
- Reload thất bại nhưng deployment vẫn tiếp tục.
- Rule group bị disable, namespace/folder bị đổi hoặc data source UID không hợp lệ.
- ConfigMap/secret mount cũ, rule file chưa được đồng bộ tới instance.
- Sharding/tenant assignment khiến rule chạy ở evaluator khác với nơi đang quan sát.
- Label selector hoặc discovery không còn chọn đúng rule.
- Một thay đổi provisioning xóa hoặc ghi đè rule.

Theo dõi số rule/group expected so với loaded, kết quả config reload, rule inventory và trạng thái provisioning. Dùng validation trong CI trước khi deploy và kiểm tra sau deploy rằng rule xuất hiện ở đúng evaluator/tenant.

Với Prometheus, có thể kiểm tra rule files bằng `promtool check rules` trong pipeline hoặc trước rollout. Cú pháp lệnh và version của promtool nên khớp phiên bản Prometheus production. Validation file thành công chưa chứng minh query chạy thành công với dữ liệu thật; cần kiểm thử runtime sau deploy.

## 14. Tách lỗi evaluation khỏi lỗi notification

Một alert có thể đã được đánh giá và chuyển sang firing nhưng notification không tới người nhận. Ngược lại, evaluator có thể lỗi khiến alert không được tạo. Hai nhóm cần dashboard và alert độc lập.

| Bằng chứng | Khả năng xảy ra | Hướng điều tra |
|---|---|---|
| Evaluation success, rule firing, không có notification | Route, group wait, inhibit, silence hoặc contact point | Kiểm tra notification policy, Alertmanager state, silence và receiver |
| Evaluation error, không có state update | Query/datasource/evaluator | Kiểm tra query error, scheduler và rule group |
| Rule normal, không có notification | Có thể là kết quả đúng | Kiểm tra query result và threshold, không mặc định lỗi gửi |
| Notification attempt thất bại | Receiver/provider/network/credential | Kiểm tra retry, response code, delivery state và fallback |
| Không thấy rule trong inventory | Config/provisioning/sharding | Kiểm tra deploy, reload, tenant và rule ownership |

Đo riêng các SLI của pipeline: tỷ lệ evaluation thành công, evaluation age, evaluation duration, missed iteration, alert state propagation latency, notification success và end-to-end delivery/ACK. Một pipeline chỉ đáng tin khi tất cả các chặng quan trọng đáp ứng mục tiêu.

## 15. Đặt SLO cho rule evaluation

Một SLO nội bộ cho evaluator có thể gồm:

| SLI | Định nghĩa ví dụ | Mục tiêu tham khảo |
|---|---|---|
| Evaluation success ratio | Số lần đánh giá thành công / tổng lần đánh giá dự kiến hoặc attempt theo định nghĩa | 99,9% trong 30 ngày |
| Evaluation freshness | Tỷ lệ group critical được đánh giá trong khoảng interval + grace | 99,9% |
| Evaluation duration | p95 duration so với interval của group | p95 dưới 50% interval |
| Missed iteration | Số iteration bỏ lỡ của group critical | Không có miss kéo dài hoặc lặp lại |
| Rule availability | Tỷ lệ rule expected được load và enabled | 100% rule critical |
| State propagation latency | Từ evaluation result tới state visible | Theo detection objective |

Các con số chỉ là ví dụ. Mẫu số cần được định nghĩa cẩn thận: một lần đánh giá lỗi có thể vẫn là attempt; một slot bị bỏ lỡ có thể không xuất hiện trong counter evaluations. Dùng cả missed iteration và last-evaluation freshness để tránh chỉ đo các lần đã chạy.

Không để SLO tổng hợp che một rule quan trọng. Có thể đặt mục tiêu riêng cho nhóm page SLO, security và availability, vì một lỗi ở rule critical có hậu quả lớn hơn nhiều rule informational.

## 16. Cảnh báo chính pipeline evaluator

Các alert nên bao phủ nhiều failure mode:

1. Evaluation failure tăng liên tục.
2. Evaluation duration tiến gần hoặc vượt interval.
3. Rule group last evaluation age vượt giới hạn.
4. Missed iteration counter tăng.
5. Số rule/group loaded thấp hơn inventory kỳ vọng.
6. Datasource query error/timeout tăng.
7. Evaluator CPU/memory/GC/restart bất thường.
8. Scrape/ingestion lag làm dữ liệu đầu vào stale.
9. Notification pipeline lỗi dù rule evaluation thành công.

Ví dụ alert cho lỗi evaluation:

```yaml
groups:
  - name: alert-evaluator-health
    rules:
      - alert: PrometheusRuleEvaluationFailures
        expr: increase(prometheus_rule_evaluation_failures_total[5m]) > 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Prometheus rule evaluation đang lỗi"
          description: "Kiểm tra query, datasource và evaluator logs; một số rule có thể không cập nhật state."
          runbook_url: "https://runbooks.example/rule-evaluation"
```

Ví dụ freshness cho group:

```yaml
      - alert: PrometheusRuleGroupEvaluationStale
        expr: time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 120
        for: 1m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: "Rule group không được đánh giá đúng hạn"
          description: "Xác minh evaluation interval, scheduler, query duration và group inventory."
          runbook_url: "https://runbooks.example/rule-evaluation"
```

Ngưỡng 120 giây chỉ phù hợp với group có interval ngắn hơn đáng kể. Trong production, hãy tách theo interval/criticality hoặc tạo recording rule chuẩn hóa `evaluation_age / group_interval`. Xác minh metric và label tồn tại trong phiên bản triển khai trước khi bật rule; nếu metric bị mất, bổ sung alert `absent()` hoặc inventory check.

## 17. Runbook điều tra query evaluation error

Khi nhận cảnh báo evaluation error:

1. Xác định evaluator/tenant, rule name, rule group và thời điểm lỗi.
2. Kiểm tra error message, query inspector hoặc log evaluator; phân biệt parse error, timeout, auth và datasource unavailable.
3. Chạy lại query trong cùng data source, cùng tenant và time range gần thời điểm lỗi.
4. Kiểm tra query duration, series/samples scanned, cardinality và memory.
5. Kiểm tra datasource health, credentials, TLS, rate limit và network.
6. Xác định lỗi ảnh hưởng một rule, một group, một datasource hay toàn evaluator.
7. Nếu query mới vừa deploy, so sánh phiên bản trước và sau; rollback theo quy trình nếu có bằng chứng regression.
8. Kiểm tra rule state và alert nào có thể bị stale hoặc không được cập nhật.
9. Xác minh notification pipeline riêng để biết alert đã firing có được gửi không.
10. Sau sửa lỗi, xác nhận nhiều chu kỳ evaluation liên tiếp thành công và freshness trở lại bình thường.

Không chỉ xóa alert sau khi query chạy lại một lần. Cần xác nhận lỗi không tái diễn, group có headroom và rule critical không bị bỏ lỡ trong các chu kỳ tiếp theo.

## 18. Runbook điều tra rule bị bỏ lỡ hoặc đánh giá trễ

1. Đọc evaluation interval và timestamp lần chạy gần nhất của group.
2. So sánh duration p50/p95/max với interval; xem missed iteration counter.
3. Kiểm tra số rule/group expected so với loaded/enabled.
4. Kiểm tra CPU, memory, GC, restart, concurrency và scheduler backlog.
5. Xác định group có query chậm hoặc burst đồng thời với group khác không.
6. Kiểm tra data source/remote store latency và ingestion freshness.
7. Xem deployment, config reload, sharding hoặc tenant assignment gần đây.
8. Ưu tiên phục hồi rule SLO/security/page trước; tối ưu hoặc tạm giảm tải rule informational theo change process.
9. Chia group, tối ưu query hoặc điều chỉnh interval chỉ sau khi đánh giá detection objective.
10. Theo dõi ít nhất vài chu kỳ và xác nhận missed iteration không tăng, last evaluation age nằm trong ngưỡng.

Nếu không biết rule critical nào đang không chạy, inventory/expected rule count là bước đầu tiên cần khôi phục. Không xóa hoặc disable rule chỉ để làm scheduler nhẹ hơn khi chưa đánh giá tác động tới coverage.

## 19. Kiểm thử độ tin cậy của evaluation pipeline

Kiểm thử phải chứng minh cả thành công lẫn khả năng phát hiện thất bại:

1. **Query syntax error:** triển khai query sai trong môi trường thử; xác nhận evaluation failure được ghi và route tới observability owner.
2. **Datasource timeout:** mô phỏng timeout/permission failure; xác nhận phân loại error và không coi là No Data bình thường.
3. **No Data hợp lệ:** dùng query không có kết quả theo thiết kế; xác nhận state handling đúng policy.
4. **Stale series:** dừng exporter nhưng giữ target hoặc tạo scrape gap; xác nhận freshness alert phát hiện dữ liệu cũ.
5. **Missing target/series:** bỏ target khỏi discovery; xác nhận `absent()`/inventory check phát hiện series biến mất.
6. **Slow query:** chạy query tốn tài nguyên có giới hạn trong staging; xác nhận duration warning trước khi missed evaluation xảy ra.
7. **Evaluation overload:** tăng số rule hoặc concurrency trong môi trường thử; xác nhận scheduler lag/missed iteration được quan sát.
8. **Rule group không được load:** deploy file invalid hoặc thay đổi selector; xác nhận config validation/reload và inventory check phát hiện thiếu rule.
9. **Evaluator restart:** khởi động lại evaluator; xác nhận restart, recovery và freshness được theo dõi.
10. **Notification failure riêng biệt:** cho rule firing nhưng receiver lỗi; xác nhận evaluation SLI vẫn thành công trong khi notification SLI thất bại.
11. **Recording rule dependency:** làm recording rule upstream thiếu dữ liệu; xác nhận downstream alert không bị hiểu nhầm là healthy.
12. **Recovery:** sửa query/data source; xác nhận nhiều lần evaluation liên tiếp thành công và state được cập nhật đúng.

Sau diễn tập, đo evaluation success ratio, duration p95, freshness, missed iterations, rule coverage, query timeout, notification failure và thời gian từ lỗi evaluator tới lúc đội trực biết được. Cần kiểm tra cả rule quan trọng và rule ít quan trọng để tránh pipeline health alert chỉ bảo vệ chính nó mà không bảo vệ coverage thực tế.

## 20. Mẫu đặc tả giám sát cho một rule group

```text
Evaluator / tenant / cluster:
Rule group và rule criticality:
Owner team:
Data source và dependency:
Evaluation interval:
Expected rule count / loaded rule count:
Last evaluation timestamp:
Last successful evaluation timestamp:
Evaluation duration p50/p95/max:
Evaluation failures và error type:
Missed iteration count:
Query timeout / samples / cardinality:
Datasource latency / availability:
Input data freshness / scrape lag:
No Data / Error state policy:
Alert state propagation objective:
Notification receiver và delivery SLI:
Runbook / dashboard / query inspector:
Change/release gần nhất:
Hành động giảm tải an toàn:
Điều kiện xác nhận phục hồi:
Kịch bản kiểm thử và ngày review:
```

Trước khi coi alert pipeline đáng tin cậy, hãy xác nhận rule expected được load; query có thể chạy trong ngân sách thời gian; evaluator hoàn thành đúng chu kỳ; no-data, stale và error được phân biệt; missed evaluation được phát hiện độc lập; và notification delivery được giám sát ở một lớp riêng. Khi theo dõi được cả kết quả lẫn lịch chạy, đội vận hành mới biết một cảnh báo không xuất hiện vì dịch vụ khỏe hay vì chính hệ thống cảnh báo đã ngừng quan sát.
