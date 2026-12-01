# Kiểm thử quy tắc bằng dữ liệu thời gian mẫu với promtool

Một alert rule có thể nhìn hợp lý khi đọc PromQL nhưng vẫn firing sai thời điểm, không firing khi thiếu dữ liệu hoặc giữ trạng thái pending lâu hơn dự kiến. Chỉ chạy `promtool check rules` mới xác nhận được cú pháp và một phần tính hợp lệ của rule; nó không chứng minh điều kiện alert hoạt động đúng qua thời gian. Để kiểm tra hành vi, cần cung cấp chuỗi mẫu metric theo từng thời điểm, cho Prometheus rule engine đánh giá và so sánh alert hoặc kết quả PromQL với kết quả mong đợi.

`promtool test rules` hỗ trợ viết các kịch bản thời gian lặp lại được cho alerting rules và recording rules. Ta có thể kiểm tra một target bị down, `for` khiến alert chuyển từ pending sang firing sau bao lâu, alert resolve khi metric phục hồi, nhãn/annotation được render ra sao và biểu thức có xử lý đúng các trường hợp biên hay không. Các bài test này giúp phát hiện lỗi trước khi rule được nạp vào production.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt kiểm tra cú pháp rule với kiểm thử hành vi theo thời gian.
- Tổ chức rule file và test fixture cho `promtool test rules`.
- Mô tả chuỗi sample bằng `input_series`, `interval` và `values`.
- Kiểm tra alert firing, pending, resolve, labels và annotations.
- Kiểm tra biểu thức PromQL bằng `promql_expr_test`.
- Thiết kế test cho threshold, `for`, missing data, nhiều instance và counter reset.
- Chạy test cục bộ và tích hợp vào CI với phiên bản Prometheus phù hợp.
- Hiểu giới hạn của promtool và bổ sung kiểm thử routing/delivery ở lớp Alertmanager.

## 1. `promtool check rules` và `promtool test rules` khác nhau thế nào?

Hai lệnh giải quyết hai câu hỏi khác nhau:

| Lệnh | Mục đích | Phát hiện được | Không chứng minh được |
|---|---|---|---|
| `promtool check rules` | Kiểm tra rule files | YAML/PromQL sai cú pháp, một số lỗi cấu trúc và biểu thức | Alert firing đúng thời điểm với dữ liệu thực tế |
| `promtool test rules` | Đánh giá rule trên chuỗi sample mẫu | Logic firing/resolved, `for`, nhãn, annotation, kết quả biểu thức tại các mốc thời gian | Alertmanager route, inhibition, receiver API hoặc notification tới người trực |

Một rule hợp lệ về cú pháp vẫn có thể sai logic. Ví dụ, `error_ratio > 0.05` có thể firing khi chỉ có một request lỗi trên tổng hai request; hoặc rule `up == 0` có thể không phát hiện target biến mất vì series không còn tồn tại. Test theo thời gian giúp biến các kỳ vọng đó thành kịch bản có thể chạy lại.

## 2. Cấu trúc test file

Một test file thường khai báo rule files cần nạp, chu kỳ đánh giá và danh sách test:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series: []
    alert_rule_test: []
    promql_expr_test: []
```

Ý nghĩa các phần:

- `rule_files`: danh sách file chứa alerting/recording rules cần kiểm thử.
- `evaluation_interval`: chu kỳ rule evaluation trong test.
- `tests`: các kịch bản độc lập.
- `interval`: khoảng cách giữa các sample trong kịch bản đó; nếu bỏ qua, test dùng giá trị mặc định theo phiên bản promtool.
- `input_series`: chuỗi metric mẫu và labels theo thời gian.
- `alert_rule_test`: kiểm tra alert nào tồn tại tại một `eval_time`, cùng labels/annotations mong đợi.
- `promql_expr_test`: kiểm tra giá trị của một biểu thức PromQL tại một thời điểm.

Đặt test file ở thư mục test của repository và tham chiếu rule file bằng đường dẫn tương đối phù hợp với working directory khi chạy lệnh. Trong CI, dùng working directory cố định để tránh test chạy được trên máy cá nhân nhưng hỏng ở pipeline.

## 3. Tạo rule mẫu để kiểm thử

Giả sử cần cảnh báo khi target API không scrape được liên tục trong 5 phút. Rule file `alerts.yml`:

```yaml
groups:
  - name: api-availability
    rules:
      - alert: ApiTargetDown
        expr: up{job="api"} == 0
        for: 5m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "API target is down"
          description: "Target {{ $labels.instance }} is unavailable."
```

Rule này tạo alert cho từng series `up` thuộc job `api` khi giá trị bằng 0. Trạng thái bắt đầu là pending; nếu điều kiện vẫn đúng đủ 5 phút thì alert chuyển sang firing. Nếu điều kiện không còn đúng trước khi đủ thời gian, alert không firing.

Để viết test tốt, trước hết xác định rõ các kỳ vọng:

- Khi `up=1`, không có alert.
- Khi `up=0` lần đầu, alert ở pending.
- Nếu `up=0` liên tục đủ 5 phút, alert firing.
- Nếu `up` trở lại 1 trước khi đủ 5 phút, alert không firing.
- Khi alert đã firing và `up` trở lại 1, alert resolve ở lần evaluation tiếp theo.
- Labels và annotations có đúng giá trị cần dùng cho routing và người trực không?

## 4. Hiểu chuỗi sample trong `input_series`

`input_series` khai báo một time series với tên metric, labels và các giá trị theo từng `interval`:

```yaml
input_series:
  - series: 'up{job="api", instance="api-1"}'
    values: '1 0 0 0 0 0 0'
```

Nếu `interval: 1m`, các giá trị lần lượt nằm tại thời điểm 0m, 1m, 2m và tiếp tục mỗi phút. Trong ví dụ trên, target ban đầu up, rồi chuyển xuống 0 và giữ nguyên.

Một số dạng giá trị thường dùng:

| Cách viết | Ý nghĩa |
|---|---|
| `1 1 0 0 0` | Liệt kê từng sample theo interval |
| `0+1x5` | Bắt đầu ở 0, tăng 1 mỗi sample, lặp 5 lần theo cú pháp shorthand của promtool |
| `_` | Không có sample tại vị trí đó |
| `stale` | Đánh dấu sample stale theo cú pháp test của Prometheus |

Shorthand giúp viết chuỗi dài gọn hơn, nhưng khi test logic nhạy theo thời điểm, liệt kê giá trị rõ ràng thường dễ đọc hơn. Kiểm tra cú pháp `values` theo phiên bản promtool được pin trong dự án.

Mỗi series cần có labels đủ để mô phỏng các chiều mà rule sử dụng. Nếu biểu thức group theo `service` và `region`, test phải cung cấp hai labels đó; nếu không, test có thể bỏ sót lỗi join hoặc aggregation.

## 5. Test alert chỉ firing sau `for`

Tạo test file `alerts_test.yml`:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api", instance="api-1"}'
        values: '1 0 0 0 0 0 0'

    alert_rule_test:
      - eval_time: 5m
        alertname: ApiTargetDown
        exp_alerts: []

      - eval_time: 6m
        alertname: ApiTargetDown
        exp_alerts:
          - exp_labels:
              instance: api-1
              job: api
              severity: page
              team: platform
            exp_annotations:
              summary: "API target is down"
              description: "Target api-1 is unavailable."
```

Với sample đầu tiên tại 0m là `up=1`, điều kiện bắt đầu đúng tại 1m. Ở 5m, điều kiện mới tồn tại 4 phút nên chưa đủ `for: 5m`. Ở 6m, điều kiện đã duy trì đủ 5 phút và alert được kỳ vọng firing.

`exp_labels` gồm labels từ input series và labels được khai báo trong rule. `alertname` được chỉ định riêng ở trường `alertname`, không cần lặp lại trong `exp_labels`. `exp_annotations` kiểm tra nội dung sau khi template được render. Nếu annotation chứa giá trị biến động, hãy cung cấp đúng labels/sample để kết quả xác định.

## 6. Test resolve khi metric phục hồi

Test cần xác nhận alert không bị giữ firing sau khi điều kiện đã hết. Với rule trên, chuỗi sample có thể chuyển `up` về 1 sau khi alert đã firing:

```yaml
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api", instance="api-1"}'
        values: '1 0 0 0 0 0 0 1'

    alert_rule_test:
      - eval_time: 6m
        alertname: ApiTargetDown
        exp_alerts:
          - exp_labels:
              instance: api-1
              job: api
              severity: page
              team: platform
            exp_annotations:
              summary: "API target is down"
              description: "Target api-1 is unavailable."

      - eval_time: 7m
        alertname: ApiTargetDown
        exp_alerts: []
```

Ở 6m alert đang firing. Tại 7m, `up=1` nên biểu thức không còn trả về alert instance; test kỳ vọng danh sách rỗng. Điều này kiểm tra trạng thái rule sau phục hồi. Việc Alertmanager gửi notification resolved tới receiver vẫn cần test riêng ở lớp Alertmanager.

Nếu rule có `keep_firing_for`, cần bổ sung test cho khoảng thời gian giữ firing sau khi biểu thức không còn đúng. Cú pháp và hành vi phụ thuộc phiên bản Prometheus; CI nên dùng cùng phiên bản với production.

## 7. Test nhiều instance và labels

Alert thường được tạo cho từng label set. Test nhiều target giúp phát hiện việc aggregation vô tình gộp hoặc bỏ sót một instance:

```yaml
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api", instance="api-1", region="ap-southeast-1"}'
        values: '1 0 0 0 0 0 0'
      - series: 'up{job="api", instance="api-2", region="ap-southeast-2"}'
        values: '1 1 1 1 1 1 1'

    alert_rule_test:
      - eval_time: 6m
        alertname: ApiTargetDown
        exp_alerts:
          - exp_labels:
              instance: api-1
              job: api
              region: ap-southeast-1
              severity: page
              team: platform
            exp_annotations:
              summary: "API target is down"
              description: "Target api-1 is unavailable."
```

Chỉ `api-1` bị down; `api-2` vẫn khỏe nên không được xuất hiện trong kết quả. Đây là test quan trọng khi rule dùng labels để route theo region hoặc service. Nếu đổi rule sang aggregation làm mất label `region`, hãy kiểm tra xem điều đó có chủ ý hay khiến alert không còn được định tuyến đúng.

## 8. Test biểu thức PromQL với `promql_expr_test`

`promql_expr_test` kiểm tra kết quả một biểu thức tại `eval_time`. Ví dụ tính error ratio theo service từ hai counter:

```yaml
tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout", code="500"}'
        values: '0 10 20 30 40 50'
      - series: 'http_requests_total{service="checkout", code="200"}'
        values: '0 90 180 270 360 450'

    promql_expr_test:
      - expr: |
          sum by (service) (
            rate(http_requests_total{code="500"}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total[5m])
          )
        eval_time: 5m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0.1
```

Trong cửa sổ 5 phút, counter 500 tăng 50 và tổng request tăng 500, nên tỷ lệ mong đợi là 0,1 (10%). Test này xác nhận phép tính và nhãn đầu ra. Hãy thêm test với nhiều service/region để đảm bảo `sum by` giữ đúng chiều định tuyến.

Đối với biểu thức có thể trả về vector rỗng, hãy kiểm tra cả trường hợp có dữ liệu và không có dữ liệu. Vector rỗng không giống số 0; alert có thể không firing khi series biến mất. Nếu cần phát hiện missing series, test riêng `absent()` hoặc phép so sánh với inventory kỳ vọng.

## 9. Test điều kiện thiếu dữ liệu và series biến mất

Một lỗi thường gặp là viết alert chỉ kiểm tra `metric == 0`, trong khi metric không còn được scrape sẽ biến mất hoàn toàn. Ví dụ `up == 0` bắt được target scrape được nhưng báo down; nó không nhất thiết bắt được target biến mất khỏi service discovery.

Các tình huống nên có test riêng:

- Series tồn tại và giá trị bằng 0.
- Series tồn tại và giá trị bình thường.
- Series không có sample ở một hoặc nhiều thời điểm.
- Series được đánh dấu stale.
- Toàn bộ metric selector không có series.
- Chỉ một instance/partition biến mất trong khi các instance khác vẫn tồn tại.

Với `absent(up{job="api"})`, test cần xác định selector có còn series nào hay không. Nếu muốn phát hiện một target cụ thể bị mất trong danh sách kỳ vọng, cần so sánh với inventory target dự kiến; `absent()` trên toàn job chỉ phát hiện khi không còn series nào khớp selector.

Không biến missing data thành zero một cách tự động. Một phép `or vector(0)` có thể hữu ích trong một số phép tính, nhưng có thể che lỗi scrape nếu không có alert telemetry riêng.

## 10. Test threshold và điều kiện kết hợp

Với rule có nhiều điều kiện, hãy test từng nhánh:

- Metric vừa dưới ngưỡng.
- Metric đúng bằng ngưỡng nếu toán tử là `>` hay `>=`.
- Metric vượt ngưỡng nhưng traffic dưới minimum.
- Metric vượt ngưỡng và traffic đủ lớn.
- Một chiều label khớp nhưng chiều còn lại không khớp.
- Một điều kiện đúng nhưng điều kiện kết hợp còn lại sai.

Ví dụ rule:

```yaml
- alert: CheckoutErrorRatioHigh
  expr: |
    (
      sum by (service, region) (
        rate(http_requests_total{code=~"5.."}[5m])
      )
      /
      sum by (service, region) (
        rate(http_requests_total[5m])
      )
    ) > 0.05
    and on (service, region)
    sum by (service, region) (
      rate(http_requests_total[5m])
    ) > 1
  for: 5m
  labels:
    severity: page
```

Test cần chứng minh tỷ lệ lỗi cao nhưng traffic thấp không page, còn tỷ lệ cao và traffic đủ lớn sẽ pending rồi firing sau 5 phút. Thêm một test riêng cho service/region khác để bảo đảm phép `and on (service, region)` không ghép nhầm series.

## 11. Test counter reset, histogram và cửa sổ thời gian

Các hàm PromQL như `rate()` và `increase()` cần test với dữ liệu đại diện:

- Counter tăng đều.
- Counter reset về 0 sau restart.
- Không đủ sample trong range vector.
- Có khoảng trống hoặc stale sample.
- Histogram bucket tăng và giữ quan hệ bucket hợp lệ.
- Cửa sổ đánh giá có ít mẫu hoặc traffic thấp.

`rate()` được thiết kế để xử lý counter reset, nhưng test nên xác nhận biểu thức thực tế của bạn không bị sai do nhãn, scrape gap hoặc aggregation. Với histogram, kiểm tra đúng metric bucket, `le` và phép tổng hợp trước `histogram_quantile()`.

Không chỉ test một thời điểm thuận lợi. Một biểu thức có thể đúng tại 5m nhưng sai khi counter reset hoặc series mới xuất hiện ở 6m.

## 12. Kiểm tra labels và annotations của alert

Alert labels thường được dùng để grouping, routing và inhibition. Annotation hiển thị nội dung cho người trực. Test nên kiểm tra:

- `severity`, `team`, `service`, `environment` và `region` có giá trị đúng.
- Không vô tình loại bỏ label cần định tuyến trong aggregation.
- Template như `{{ $labels.instance }}` render đúng.
- Annotation có summary, description và runbook link cần thiết.
- Không đưa giá trị cardinality cao vào labels chỉ để hiển thị; dùng annotations cho chi tiết biến động.

Ví dụ một alert có labels đúng nhưng annotation thiếu instance có thể vẫn route đúng, song người trực khó xác định target bị lỗi. Kiểm tra cả hai phần để bảo đảm alert vừa định tuyến được vừa hành động được.

## 13. Tổ chức test theo ma trận hành vi

Một test suite nên tập trung vào hành vi và điều kiện biên, không chỉ tạo một test “happy path”.

| Nhóm test | Dữ liệu đầu vào | Kỳ vọng |
|---|---|---|
| Bình thường | Metric trong vùng khỏe | Không firing |
| Vượt ngưỡng ngắn | Metric vượt rồi hồi phục trước `for` | Không firing |
| Vượt ngưỡng kéo dài | Metric vượt liên tục đủ `for` | Firing đúng mốc |
| Phục hồi | Metric trở về bình thường | Resolve theo rule semantics |
| Nhiều instance | Một target lỗi, target khác khỏe | Chỉ target lỗi firing |
| Traffic thấp | Ratio cao nhưng mẫu số thấp | Không page nếu rule yêu cầu minimum traffic |
| Missing data | Series rỗng/stale/biến mất | Hành vi No Data được xác định rõ |
| Counter reset | Counter quay về 0 | `rate`/`increase` không tạo kết quả sai |
| Label mismatch | Thiếu hoặc khác service/region | Không route/aggregate nhầm |
| Template | Labels và annotations có dữ liệu mẫu | Nội dung render đúng |

Với mỗi test, ghi rõ lý do nghiệp vụ. Ví dụ “không firing khi vượt ngưỡng dưới 5 phút” quan trọng vì tránh page do spike ngắn; “firing khi vượt 5 phút” bảo đảm `for` không trì hoãn quá mức.

## 14. Chạy promtool cục bộ

Sau khi tạo rule file và test file, chạy kiểm tra cú pháp trước rồi chạy test:

```bash
promtool check rules rules/alerts.yml
promtool test rules rules/alerts_test.yml
```

Nếu test file tham chiếu nhiều rule file, kiểm tra tất cả đường dẫn trong `rule_files`. Chạy lệnh từ working directory đã quy định trong repository hoặc dùng đường dẫn phù hợp. Khi có nhiều test file, có thể truyền các file test theo cú pháp mà phiên bản promtool đang dùng hỗ trợ.

Khi lệnh thất bại:

1. Đọc tên test, alertname và `eval_time` bị lỗi.
2. So sánh `exp_alerts` với labels/annotations thực tế.
3. Kiểm tra sample tại thời điểm ngay trước và ngay sau mốc lỗi.
4. Kiểm tra `for`, `evaluation_interval`, test `interval` và cửa sổ PromQL.
5. Kiểm tra labels sau aggregation và phép join `on`/`ignoring`.
6. Sửa test fixture hoặc rule theo ý nghĩa mong muốn; không thay expected output chỉ để làm test xanh nếu chưa xác nhận logic.

Một lỗi `exp_alerts` không khớp có thể do rule sai, nhưng cũng có thể do test đang giả định sai thời điểm hoặc thiếu label. Hãy kiểm tra cả hai phía.

## 15. Đưa kiểm thử rule vào CI

CI nên chạy các bước tối thiểu:

```bash
promtool --version
promtool check rules rules/*.yml
promtool test rules tests/*.yml
```

Glob và cách shell mở rộng đường dẫn phụ thuộc môi trường CI; nếu dùng PowerShell hoặc runner Windows, hãy truyền danh sách file theo cách runner hỗ trợ. Pin phiên bản Prometheus/promtool hoặc image theo phiên bản production để tránh khác biệt parser và tính năng.

Một pipeline thực dụng:

1. Lint/format YAML và kiểm tra cấu trúc file.
2. Chạy `promtool check rules` cho tất cả rule files.
3. Chạy `promtool test rules` cho tất cả test fixtures.
4. Lưu output test làm artifact khi thất bại.
5. Chặn merge nếu test không đạt hoặc test fixture không được cập nhật cùng rule.
6. Sau deploy, kiểm tra rule được Prometheus load thành công và alert state thực tế.

Không để test dùng phiên bản mới hơn production mà không có kế hoạch nâng cấp. Một rule có thể hợp lệ với promtool mới nhưng chưa được phiên bản đang chạy hỗ trợ.

## 16. Giới hạn của promtool và lớp kiểm thử tiếp theo

`promtool test rules` kiểm tra Prometheus rule evaluation trên dữ liệu mẫu. Nó không kiểm tra:

- Alertmanager route tree và `continue`.
- Grouping, `group_wait`, `group_interval` và `repeat_interval` thực tế.
- Inhibition, silence và receiver integration.
- Webhook/API authentication, rate limit, retry hoặc delivery.
- Notification tới đúng on-call channel, ticket hay incident.
- Dashboard, runbook link hoặc quyền truy cập của người trực.

Vì vậy, chia test theo lớp:

| Lớp | Cách kiểm tra |
|---|---|
| Prometheus rules | `promtool check rules`, `promtool test rules` |
| Alertmanager config | `amtool check-config` |
| Route matching | `amtool config routes test` với label set đại diện |
| Notification integration | Staging receiver/webhook giả lập và test delivery |
| On-call workflow | Diễn tập từ firing, acknowledge, resolved tới incident update |

Một bộ test rule xanh là điều kiện cần, không phải bằng chứng toàn bộ đường cảnh báo hoạt động.

## 17. Những lỗi thường gặp

- **Chỉ chạy `check rules`:** cú pháp đúng nhưng thời điểm firing sai. Thêm test dữ liệu theo thời gian.
- **Không test `for`:** alert có thể firing quá sớm hoặc quá muộn. Kiểm tra ngay trước và sau mốc đủ thời gian.
- **Chỉ test một series:** bỏ sót lỗi labels/aggregation khi có nhiều instance. Tạo nhiều label set.
- **Nhầm missing series với giá trị 0:** alert có thể không phát hiện target biến mất. Test `absent()` và inventory.
- **Không test recovery:** alert có thể không resolve theo kỳ vọng. Thêm chuỗi sample phục hồi.
- **Expected labels thiếu hoặc thừa:** test thất bại hoặc không phát hiện mất label routing. Kiểm tra labels sau biểu thức và rule.
- **Test fixture dùng interval không khớp evaluation:** kết luận sai về `for` và range vector. Ghi rõ thời điểm sample và evaluation.
- **Chỉ kiểm tra happy path:** không phát hiện traffic thấp, counter reset, stale data hoặc flapping. Dùng ma trận tình huống.
- **Chạy promtool khác phiên bản production:** khác biệt cú pháp/tính năng. Pin phiên bản trong CI.
- **Cho rằng promtool test Alertmanager:** bỏ sót route và receiver lỗi. Bổ sung test theo từng lớp.

## 18. Checklist trước khi merge alert rule

- [ ] Rule file vượt qua `promtool check rules`.
- [ ] Có test bình thường và test điều kiện firing.
- [ ] Có test mốc ngay trước/sau `for`.
- [ ] Có test resolve sau phục hồi.
- [ ] Có test nhiều instance và labels cần định tuyến.
- [ ] Có test threshold boundary và traffic thấp nếu rule dùng ratio.
- [ ] Có test missing/stale series nếu metric có thể biến mất.
- [ ] Có test counter reset/range vector nếu dùng `rate` hoặc `increase`.
- [ ] Labels và annotations được kiểm tra sau template rendering.
- [ ] Test dùng đúng evaluation interval và phiên bản promtool tương thích production.
- [ ] CI chạy cả check và test, lưu output khi thất bại.
- [ ] Route, inhibition, receiver và notification được kiểm tra ở lớp riêng.

### Bài tập vận dụng

Một rule `ApiTargetDown` dùng `up{job="api"} == 0` với `for: 5m`. Một kỹ sư viết test với `interval: 1m`, input series `1 0 0 0 0 0 0` và kỳ vọng alert firing tại `eval_time: 5m`. Test thất bại vì không có alert firing. Khi kiểm tra lại, target bắt đầu down ở sample tại 1m.

Hãy trả lời:

1. Vì sao kỳ vọng firing tại 5m không đúng?
2. Nên kiểm tra trạng thái ở 5m và 6m thế nào?
3. Cần thêm test nào để xác nhận alert resolve sau khi `up` trở lại 1?
4. Vì sao test này không chứng minh notification resolved đã tới đúng receiver?

**Gợi ý đáp án:** Điều kiện bắt đầu đúng tại 1m, nên tới 5m mới kéo dài 4 phút; `for: 5m` chỉ đủ tại 6m. Ở 5m kỳ vọng `exp_alerts: []`, ở 6m kỳ vọng alert với labels/annotations đúng. Thêm chuỗi sample có `up` trở lại 1 sau khi alert đã firing và kiểm tra `exp_alerts: []` tại evaluation kế tiếp. Promtool chỉ kiểm thử rule evaluation; cần test Alertmanager route và receiver riêng để xác nhận delivery resolved.

## Kết luận

Kiểm thử quy tắc bằng dữ liệu thời gian mẫu biến kỳ vọng vận hành thành các kịch bản có thể chạy lại. Dùng `input_series` để mô phỏng metric, `alert_rule_test` để kiểm tra firing/resolved và labels/annotations, `promql_expr_test` để xác nhận phép tính. Bao phủ cả `for`, threshold boundary, missing data, nhiều instance, counter reset và recovery. Chạy `promtool check rules` cùng `promtool test rules` trong CI với phiên bản tương thích production, rồi kiểm thử Alertmanager và receiver ở các lớp riêng để xác nhận toàn bộ đường cảnh báo.
