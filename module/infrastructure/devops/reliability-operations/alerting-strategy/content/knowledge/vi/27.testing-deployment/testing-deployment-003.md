# Kiểm thử reset counter, thay đổi nhãn và mở rộng số bản sao

Trong **DEVOPS_ALERTING_STRATEGY**, alert rule thường dựa trên metric counter để tính request rate, error ratio và throughput. Khi ứng dụng restart, pod được thay thế, labels thay đổi hoặc số replica tăng/giảm, tập time series mà Prometheus thu thập cũng thay đổi. Nếu rule không xử lý đúng các tình huống này, dashboard và cảnh báo có thể xuất hiện spike giả, mất một phần traffic, tạo nhiều alert instance hoặc bỏ sót sự cố thật.

Kiểm thử cần mô phỏng ít nhất ba thay đổi: **counter reset**, **label churn** và **replica scaling**. Mục tiêu là bảo đảm phép tính vẫn đúng khi process khởi động lại, pod mới xuất hiện với labels khác hoặc số bản sao của workload thay đổi trong rollout/HPA.

## 1. Hiểu counter và reset

Counter là metric chỉ tăng hoặc giữ nguyên trong vòng đời một process. Ví dụ: `http_requests_total`, `jobs_completed_total`, `payment_failures_total` và `bytes_sent_total`.

Counter có thể trở về 0 khi process khởi động lại. Đây là reset hợp lệ của một time series, không nhất thiết là dữ liệu giảm hoặc dịch vụ phục hồi. Khi Prometheus thấy giá trị mới thấp hơn giá trị trước, `rate()` và `increase()` có thể nhận diện counter reset và điều chỉnh phép tính.

| Thời điểm | Counter | Diễn giải |
|---|---:|---|
| 10:00 | 1.200 | Process đang chạy |
| 10:01 | 1.260 | Tăng 60 request |
| 10:02 | 1.310 | Tăng 50 request |
| 10:03 | 0 | Process restart, counter reset |
| 10:04 | 45 | Process mới xử lý 45 request |
| 10:05 | 105 | Process mới xử lý thêm 60 request |

Nếu lấy chênh lệch thô giữa 1.310 và 0, ta có thể hiểu nhầm counter giảm 1.310. Nếu coi 105 là tổng request từ đầu, ta bỏ mất hoạt động của process trước. Cần dùng hàm counter-aware trên từng time series.

- `rate(counter[5m])` ước tính tốc độ tăng trung bình mỗi giây trong cửa sổ 5 phút, có xử lý reset và extrapolation.
- `increase(counter[5m])` ước tính tổng lượng tăng trong cửa sổ, cũng xử lý reset và extrapolation. Kết quả có thể là số thập phân dù counter thực tế tăng theo số nguyên.
- `resets(counter[15m])` đếm số lần reset được phát hiện trong cửa sổ, hữu ích để điều tra restart bất thường.

Với counter, không dùng `delta()` hoặc phép trừ hai giá trị thô như thể metric là gauge. `delta()` phù hợp với gauge; counter cần `rate()` hoặc `increase()` để xử lý reset.

## 2. Áp dụng rate trước khi tổng hợp các replica

Một lỗi PromQL phổ biến là cộng counter của nhiều pod trước rồi mới tính rate. Cách này làm mất thông tin reset của từng series: khi một pod reset, tổng counter có thể giảm dù các pod khác vẫn tăng.

Hãy tính rate cho từng time series trước, sau đó mới tổng hợp:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Quy tắc quan trọng: với counter có nhiều instance, áp dụng `rate()` hoặc `increase()` trên từng series trước khi dùng `sum`, `avg` hay phép tổng hợp khác.

Ví dụ tính error ratio ở cấp service:

```promql
sum by (cluster, namespace, service, region) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, namespace, service, region) (
  rate(http_requests_total[5m])
)
```

Hai vế phải dùng cùng phạm vi labels và cùng cửa sổ. Bổ sung điều kiện minimum traffic hoặc xử lý mẫu số bằng 0; không để một tỷ lệ trên vài request tạo page giả.

## 3. Counter reset khác với label change

Prometheus nhận diện một time series bằng metric name và toàn bộ label set. Khi bất kỳ label nào thay đổi, đó là một time series mới. Ví dụ:

```text
http_requests_total{service="checkout",pod="checkout-abc"}
http_requests_total{service="checkout",pod="checkout-xyz"}
```

Hai pod tạo hai series khác nhau, dù cùng phục vụ một service. Khi pod cũ bị xóa và pod mới được tạo, series cũ ngừng xuất hiện và series mới bắt đầu với counter riêng. Đây không phải một counter duy nhất reset; đó là vòng đời của hai series khác nhau.

Label change có thể đến từ pod name/UID hoặc IP thay đổi, `version`/`revision` thay đổi sau deploy, `job`/`namespace`/`service` đổi tên, hoặc instrumentation/relabeling đổi schema.

Khi labels thay đổi, series cũ thường trở thành stale sau khi target không còn cung cấp nó; series mới cần đủ mẫu để các hàm range như `rate()` tính được. Trong giai đoạn chuyển tiếp, query có thể thấy cả series cũ lẫn mới trong cửa sổ lịch sử. Đây là thay đổi danh tính time series, không phải một counter tiếp nối liền mạch.

## 4. Tránh label churn và cardinality không kiểm soát

Labels nên mô tả các chiều ổn định và có giá trị vận hành. Các giá trị biến động theo từng request hoặc vòng đời ngắn có thể tạo ra rất nhiều series.

| Label | Thường phù hợp? | Lý do |
|---|---|---|
| `service` | Có | Định danh dịch vụ, hữu ích cho routing |
| `environment` | Có | Phân biệt production/staging |
| `region` hoặc `cluster` | Có | Phạm vi hạ tầng cần điều tra |
| `namespace` | Có | Phạm vi workload tương đối ổn định |
| `pod` hoặc `instance` | Có chọn lọc | Hữu ích để chẩn đoán replica nhưng thay đổi theo scaling |
| `version` | Có chọn lọc | Hữu ích khi phân tích rollout; cần giới hạn số giá trị đồng thời |
| `request_id` | Không | Gần như mỗi request một giá trị, cardinality rất lớn |
| `user_id` hoặc email | Không | Cardinality cao và có thể là dữ liệu nhạy cảm |
| Timestamp hoặc random ID | Không | Tạo series mới liên tục, không có giá trị aggregation ổn định |

Không nhất thiết loại bỏ `pod` khỏi mọi metric. Metric theo pod cần thiết để chẩn đoán replica lỗi. Nhưng alert cấp service nên tổng hợp theo labels ổn định như `cluster`, `namespace`, `service` và `region`, thay vì tạo một page riêng cho từng pod.

Khi đổi tên label hoặc schema, hãy coi đó là một thay đổi dữ liệu có migration plan. Không đổi đồng thời metric name, label keys, label values và alert rules mà không kiểm thử tương thích.

## 5. Mở rộng hoặc thu hẹp replica ảnh hưởng thế nào?

Khi Deployment tăng số replica từ 3 lên 8, số series theo pod/instance tăng; mỗi pod mới bắt đầu counter riêng; tổng request rate có thể tăng; request rate trung bình mỗi pod có thể giảm dù tổng traffic không đổi. Khi scale down, series cũ biến mất khỏi instant vector, nhưng query trên range window có thể còn thấy samples cũ cho tới khi cửa sổ trượt qua.

Đối với service-level throughput, thường cần tổng rate của các replica:

```promql
sum by (cluster, namespace, service, region) (
  rate(http_requests_total[5m])
)
```

Đối với tải trung bình mỗi pod, có thể chia tổng rate cho số pod đang sẵn sàng, nhưng mẫu số phải cùng scope và phản ánh replica thực sự Ready. Không dùng desired replicas nếu pod chưa sẵn sàng hoặc chưa được scrape. Không dùng `clamp_min` để che việc không có replica; alert zero available replicas vẫn cần thiết.

## 6. Phân biệt tổng traffic, traffic mỗi replica và error ratio

| Phép đo | Câu hỏi | Cách tổng hợp |
|---|---|---|
| Tổng request rate | Service nhận bao nhiêu request mỗi giây? | `sum(rate(counter[window]))` theo service |
| Request rate mỗi replica | Một replica trung bình xử lý bao nhiêu request? | Tổng rate chia số replica phù hợp hoặc phân tích theo pod |
| Error ratio | Tỷ lệ request lỗi của service là bao nhiêu? | Tổng error rate chia tổng request rate cùng scope |

Không dùng average của counter thô để tính service throughput. Nếu traffic giữa replica không đều, `avg(rate(...))` theo pod là mức trung bình của các series, không phải tổng traffic và có thể che một replica quá tải. Dùng percentile hoặc max theo pod để tìm mất cân bằng, nhưng giữ service-level aggregate để đánh giá tác động chung.

Ví dụ error ratio:

```promql
sum by (service, region) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
```

Khi replica tăng, cả tử và mẫu số được cộng từ các series có dữ liệu. Tỷ lệ vẫn có ý nghĩa nếu mọi replica dùng cùng instrumentation và labels. Nếu pod mới chạy phiên bản metric khác hoặc thiếu label, cần kiểm tra numerator và denominator có bao phủ cùng tập request không.

## 7. Kiểm thử tình huống counter reset

Hãy mô phỏng process restart trong khi service vẫn nhận traffic. Xác nhận:

1. Counter giảm về 0 hoặc giá trị thấp hơn được nhận diện là reset của series.
2. `rate()` và `increase()` không tạo spike âm hoặc khoảng mất traffic giả.
3. Tổng rate sau aggregation vẫn phản ánh hoạt động của replica còn lại.
4. Restart count hoặc process start time dùng để chẩn đoán, không nhầm reset đơn lẻ với sự cố người dùng.
5. Alert không firing/resolved liên tục chỉ vì counter reset.

Truy vấn điều tra:

```promql
resets(http_requests_total{service="checkout"}[15m])
```

Đếm reset theo service:

```promql
sum by (service, region) (
  resets(http_requests_total[15m])
)
```

Một lần reset có thể là kết quả bình thường của rollout. Chỉ cảnh báo khi tần suất restart/reset vượt mức mong đợi hoặc đi kèm ảnh hưởng như pod crash loop, request error tăng hay capacity suy giảm. `resets()` là tín hiệu chẩn đoán; nó không tự cho biết nguyên nhân restart.

## 8. Kiểm thử thay đổi nhãn trong rollout

Thay đổi labels cần được kiểm thử như thay đổi schema:

- Deploy phiên bản mới có thêm hoặc đổi label.
- Chạy song song pod phiên bản cũ và mới trong rolling update.
- Xác minh series cũ và mới được phân biệt đúng.
- Kiểm tra aggregation cấp service có giữ cùng label set đầu ra.
- Kiểm tra alert fingerprint có bị phân mảnh ngoài ý muốn.
- Xác minh dashboard không mất dữ liệu chỉ vì label key đổi.
- Đánh giá cardinality và số active series sau rollout.

Ví dụ, trước rollout metric có `app="checkout"`, sau rollout đổi thành `service="checkout"`. Nếu dashboard và alert chỉ truy vấn label `app`, series mới sẽ không được tính. Trong rolling update, query có thể chỉ nhìn thấy một phần traffic.

Nếu cần migration label, có thể phát song song label cũ và mới trong một giai đoạn tương thích, cập nhật consumer/rule để hỗ trợ cả hai, sau đó loại bỏ label cũ theo lịch. Tránh duy trì hai nguồn label lâu dài mà không có quy tắc ưu tiên rõ ràng.

## 9. Kiểm thử mở rộng và thu hẹp replica

| Kịch bản | Điều cần xác minh |
|---|---|
| Scale từ 3 lên 8 replica | Tổng rate không giảm giả; series mới được tính sau khi đủ samples |
| Scale từ 8 xuống 3 replica | Series cũ biến mất đúng; tổng rate không bị cộng đôi hoặc giữ stale vô hạn |
| Rolling update có pod cũ và mới | Aggregation không đếm request hai lần; labels/version được giữ có chủ đích |
| Một pod restart liên tục | Reset được xử lý; restart/crash alert có tín hiệu riêng |
| Pod mới chưa scrape được | Phân biệt no data với counter bằng 0 |
| Pod terminate giữa cửa sổ rate | Query không tạo spike giả từ series cũ/mới |
| Scale-to-zero theo lịch | Không page sai nếu đó là trạng thái mong đợi; vẫn phát hiện khi service cần chạy nhưng không có replica |
| HPA đạt max replicas nhưng queue age tăng | Cảnh báo saturation/capacity, không chỉ nhìn số replica |

Đừng chỉ kiểm tra replica count. Kiểm tra request distribution, readiness, scrape coverage, service SLI, queue age và tài nguyên node sau mỗi lần scale.

## 10. Mẫu PromQL nên dùng và nên tránh

| Mục đích | Nên dùng | Tránh |
|---|---|---|
| Tổng throughput | `sum by (service) (rate(requests_total[5m]))` | `rate(sum by (service)(requests_total)[5m])` |
| Tổng lỗi | `sum by (service) (rate(requests_total{status=~"5.."}[5m]))` | Cộng counter thô qua pod rồi mới tính rate |
| Error ratio | Tổng error rate chia tổng request rate cùng scope | Trung bình error ratio per-pod không trọng số khi traffic lệch |
| Số reset | `sum by (service) (resets(requests_total[15m]))` | Coi mọi reset là incident |
| Tải per replica | Tổng rate chia số replica Ready cùng scope | Dùng desired replicas khi pod chưa Ready hoặc chưa scrape |
| Phát hiện thiếu telemetry | `up == 0` và rule cho target/series missing | Coi series vắng mặt là giá trị 0 |

`rate()` cần đủ mẫu trong range vector; cửa sổ quá ngắn so với scrape interval có thể không đủ hai samples. Cửa sổ quá dài làm chậm phản ứng và làm mượt spike. Chọn cửa sổ dựa trên scrape interval, traffic, mục tiêu phát hiện và độ ổn định mong muốn.

Sau restart hoặc khi pod mới xuất hiện, cần thời gian để có đủ samples. Không xem vector rỗng trong vài giây đầu như throughput bằng 0 mà không xét target health và startup grace period.

## 11. Ví dụ alert rule cấp service chịu được replica churn

Ví dụ rule tính error ratio sau khi xử lý rate trên từng series:

```yaml
groups:
- name: checkout-service
  interval: 30s
  rules:
  - alert: CheckoutHigh5xxRate
    expr: |
      (
        sum by (cluster, namespace, service, region) (
          rate(http_requests_total{
            service="checkout",
            environment="production",
            code=~"5.."
          }[5m])
        )
        /
        sum by (cluster, namespace, service, region) (
          rate(http_requests_total{
            service="checkout",
            environment="production"
          }[5m])
        )
      ) > 0.05
    for: 3m
    labels:
      team: commerce
      severity: page
      alert_scope: service
    annotations:
      summary: "Checkout 5xx ratio vượt 5% tại {{ $labels.region }}"
      description: "Kiểm tra error ratio, rollout, pod readiness và dependency."
      runbook_url: "https://runbooks.example.invalid/checkout-high-5xx"
```

Ví dụ giả định `service`, `environment`, `code`, `cluster`, `namespace` và `region` tồn tại trên metric. Cần kiểm tra numerator/denominator cùng labels, mẫu số khác 0 và minimum request volume. Nếu labels không tồn tại trên metric gốc, hãy chuẩn hóa instrumentation hoặc relabeling; không giả định PromQL tự tạo label còn thiếu.

Vì biểu thức tổng hợp sau `rate()`, pod thêm/bớt không làm thay đổi cách xử lý reset ở từng counter. Tuy vậy, nếu pod mới chưa có đủ samples, tổng rate có thể tạm thiếu phần traffic của pod đó; theo dõi scrape coverage và readiness để giải thích giai đoạn warm-up.

## 12. Viết kiểm thử rule bằng promtool

Prometheus hỗ trợ rule unit tests để cung cấp chuỗi samples đầu vào và kiểm tra kết quả expression/alert. Điều này hữu ích để tái hiện reset và thay đổi số series mà không cần tạo sự cố trên production.

Ví dụ file test:

```yaml
rule_files: []
evaluation_interval: 1m

tests:
- interval: 1m
  input_series:
  - series: 'http_requests_total{job="api",instance="pod-a"}'
    values: '0 10 20 5 15 25'
  - series: 'http_requests_total{job="api",instance="pod-b"}'
    values: '0 10 20 30 40 50'
  promql_expr_test:
  - expr: resets(http_requests_total{job="api"}[5m])
    eval_time: 5m
    exp_samples:
    - labels: '{instance="pod-a",job="api"}'
      value: 1
    - labels: '{instance="pod-b",job="api"}'
      value: 0
  - expr: count by (job) (count by (job, instance) (http_requests_total{job="api"}))
    eval_time: 5m
    exp_samples:
    - labels: '{job="api"}'
      value: 2
```

Chuỗi của `pod-a` giảm từ 20 xuống 5, mô phỏng counter reset; `resets()` phải nhận diện một lần reset. Hai series mô phỏng hai replica cùng tồn tại. Đây là test expression, chưa thay thế việc test toàn bộ alert rule và notification routing.

Chạy kiểm thử:

```bash
promtool test rules counter-scaling.test.yml
```

Với rule production, thêm `rule_files` trỏ tới file rule cần test và viết `alert_rule_test` để xác minh trạng thái firing/resolved, labels và annotations. Đặt file test trong repository phù hợp và chạy cùng phiên bản promtool tương thích với Prometheus đang dùng.

## 13. Kiểm thử tích hợp trong staging

Thực hiện một kịch bản rollout có kiểm soát:

1. Ghi baseline: số replica, request rate, error ratio, scrape coverage và active series.
2. Khởi động thêm replica; xác nhận series mới xuất hiện và labels đúng.
3. Gửi traffic tổng hợp có kiểm soát; xác minh tổng rate tăng theo lượng request thực tế.
4. Restart một replica; xác minh counter reset không tạo spike hoặc âm giả.
5. Rolling update có label/version mới; kiểm tra query và alert bao phủ cả hai phiên bản.
6. Scale down; xác nhận series cũ stale và không còn được tính vào instant aggregation.
7. Kiểm tra alert state, grouping và notification không bị nhân bản theo từng pod.
8. So sánh Prometheus với access log hoặc request generator độc lập.
9. Kiểm tra HPA, readiness và service SLI trong toàn bộ quá trình.
10. Ghi nhận sai lệch, sửa rule và chạy lại unit/integration test.

Không chạy test gây restart/scale trên production nếu chưa có change được phê duyệt, giới hạn phạm vi và người giám sát.

## 14. Những sai lệch cần tìm khi kiểm thử

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Throughput giảm mạnh ngay sau restart | Query dùng counter thô hoặc rate trên tổng đã aggregate | So sánh `sum(rate(counter[5m]))` với query cũ và `resets()` |
| Spike rate sau rollout | Label set đổi, series cũ/mới bị tổng hợp sai hoặc instrumentation reset | Xem raw series theo pod/version và scrape timeline |
| Service rate thấp hơn traffic thực tế | Pod mới chưa đủ samples, scrape target thiếu hoặc metric label mismatch | So sánh target health, sample count, access log và request generator |
| Alert tạo một instance cho mỗi pod | Grouping/aggregation giữ label pod/instance | Kiểm tra output labels và bỏ label biến động ở service-level rule |
| Cardinality tăng đột biến | Thêm request/user/random label hoặc version churn | Kiểm tra active series và top labels theo cardinality |
| Error ratio nhảy khi scale up | Numerator/denominator khác tập series hoặc mẫu số thấp | So sánh label set, traffic volume và metric coverage |
| Alert resolved khi pod bị terminate | Series biến mất và query không còn trả kết quả | Kiểm tra no-data semantics, workload/service SLI và replica availability |
| `rate()` trả vector rỗng sau pod start | Chưa đủ samples trong cửa sổ | Kiểm tra scrape interval, startup time và range window |

## 15. Checklist trước khi triển khai

- [ ] Counter được nhận diện đúng và dùng `rate()`/`increase()` thay vì chênh lệch thô.
- [ ] Rate được tính trên từng series trước khi aggregate.
- [ ] Reset do restart không tạo spike/error ratio giả.
- [ ] Có tín hiệu riêng cho restart/crash loop khi cần.
- [ ] Label set ổn định và không chứa request/user/random ID.
- [ ] Label migration có giai đoạn tương thích và kiểm tra dashboard/alert consumers.
- [ ] Service-level query aggregate theo labels ổn định, không phân mảnh theo pod.
- [ ] Query xử lý scrape gap, no-data, mẫu số bằng 0 và minimum traffic.
- [ ] Replica scaling không làm sai tổng throughput hoặc error ratio.
- [ ] Per-pod load được phân biệt với service-wide total.
- [ ] Unit tests mô phỏng reset và nhiều series.
- [ ] Integration test bao gồm rollout, restart, scale up/down và label change.
- [ ] Alert grouping/routing không gửi page trùng cho từng replica.
- [ ] Có dashboard cho active series, scrape coverage, replica count và service SLI.
- [ ] Có rollback nếu label/schema change làm mất dữ liệu hoặc rule không còn match.

## 16. Theo dõi sau triển khai

Sau khi rollout rule hoặc instrumentation mới, theo dõi:

- **Counter reset rate:** số lần reset theo service/pod và tần suất restart tương ứng.
- **Active time series:** tổng số series và tốc độ tăng sau label/schema change.
- **Scrape coverage:** tỷ lệ target/replica đang được scrape thành công.
- **Series churn:** số series mới và series biến mất trong mỗi cửa sổ.
- **Replica count:** desired, ready và available replicas.
- **Service throughput:** tổng request rate theo service/region.
- **Per-replica load:** phân bố request rate giữa các pod để tìm mất cân bằng.
- **Error ratio và latency:** SLI/SLO trước, trong và sau rollout.
- **Alert cardinality:** số alert instances theo service và số page trùng do pod labels.

Nếu active series tăng mạnh nhưng traffic không tăng, kiểm tra label churn trước khi tăng tài nguyên Prometheus. Nếu service throughput sai sau scale, xác minh aggregation và scrape coverage. Nếu reset count tăng cùng crash loop, điều tra process health thay vì chỉ sửa PromQL.

## 17. Quy trình đánh giá một thay đổi deployment

Khi thay đổi instrumentation, labels hoặc replica count:

1. Xác định metric nào là counter, gauge hoặc histogram; ghi rõ semantics.
2. Ghi lại label schema hiện tại và labels dự kiến sau thay đổi.
3. Xác định rule/dashboard nào phụ thuộc các labels đó.
4. Viết hoặc cập nhật unit test cho reset, series replacement và aggregation.
5. Kiểm tra PromQL với dữ liệu đại diện, đặc biệt là rate-before-sum.
6. Chạy rollout staging và quan sát series churn, scrape coverage, replica count.
7. So sánh metric với nguồn kiểm chứng độc lập như access log hoặc request generator.
8. Kiểm tra alert fingerprint, grouping, routing và notification.
9. Chỉ triển khai production sau khi sai lệch được giải thích và có rollback.
10. Theo dõi sau deploy và cập nhật runbook/ownership khi cần.

Counter reset, label change và replica scaling là các sự kiện bình thường trong vòng đời một dịch vụ triển khai liên tục. Cảnh báo chỉ đáng tin khi rule hiểu đúng vòng đời time series: xử lý reset trên từng series, dùng labels ổn định cho aggregation, tính rate trước khi cộng replica và phân biệt dữ liệu thiếu với giá trị bằng không. Kiểm thử những tình huống này trước rollout giúp tránh page giả, giảm bỏ sót và giữ cho SLI/SLO phản ánh đúng hoạt động của dịch vụ.
