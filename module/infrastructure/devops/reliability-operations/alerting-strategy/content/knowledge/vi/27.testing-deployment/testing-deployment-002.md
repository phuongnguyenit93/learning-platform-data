# Kiểm thử khoảng thời gian, ngưỡng biên và chuỗi dữ liệu thiếu

Trong module **DEVOPS_ALERTING_STRATEGY**, một alert rule chỉ đáng tin cậy khi nó phản ứng đúng với thời gian, ngưỡng và tình trạng dữ liệu đầu vào. Rule có thể hoạt động đúng trong dashboard nhưng bỏ lỡ một lần vi phạm ngắn, kích hoạt sai tại ngưỡng biên, hoặc âm thầm ngừng đánh giá khi metric biến mất. Bài học này hướng dẫn kiểm thử ba nhóm tình huống thường gây lỗi: khoảng thời gian đánh giá và duy trì điều kiện, giá trị sát ngưỡng, và chuỗi dữ liệu thiếu hoặc gián đoạn.

Mục tiêu là chứng minh alert chuyển đúng trạng thái pending/firing/resolved, phát hiện được telemetry bị mất, phân biệt không có lưu lượng với không có dữ liệu và đưa ra kết quả lặp lại được trước khi triển khai.

## 1. Xác định các đồng hồ trong đường cảnh báo

Trước khi viết test, hãy phân biệt các khoảng thời gian khác nhau. Chúng tác động ở những tầng khác nhau và không thể thay thế lẫn nhau:

| Khoảng thời gian | Thành phần | Ý nghĩa |
|---|---|---|
| `scrape_interval` | Prometheus scrape config | Tần suất lấy mẫu từ target/exporter |
| `evaluation_interval` | Prometheus rule group | Tần suất đánh giá recording rule và alerting rule |
| Range window như `[5m]` | PromQL | Khoảng dữ liệu được dùng để tính toán tại mỗi lần đánh giá |
| `for` | Alerting rule | Thời gian điều kiện phải tiếp tục đúng trước khi alert chuyển từ pending sang firing |
| `keep_firing_for` | Alerting rule | Thời gian giữ alert firing sau khi biểu thức không còn trả về alert instance |
| `group_wait` | Alertmanager | Thời gian đợi trước thông báo đầu tiên của một alert group |
| `group_interval` | Alertmanager | Nhịp gửi cập nhật cho group đã được thông báo |
| `repeat_interval` | Alertmanager | Khoảng nhắc lại khi group vẫn có alert firing |

`scrape_interval` quyết định dữ liệu có sẵn thường xuyên đến đâu; `evaluation_interval` quyết định khi nào rule nhìn thấy dữ liệu; range window quyết định lượng lịch sử được dùng; `for` lọc điều kiện ngắn; Alertmanager điều khiển việc gửi thông báo sau khi alert đã được tạo. Khi đo độ trễ phát hiện, phải tính cả scrape, ingestion, evaluation và `for`.

## 2. Thiết kế thời gian đánh giá và điều kiện `for`

Giả sử rule được đánh giá mỗi 30 giây và có `for: 2m`. Khi biểu thức lần đầu đúng ở một lần đánh giá, alert vào trạng thái pending. Nếu biểu thức tiếp tục đúng qua các lần đánh giá cho đến khi đủ hai phút, alert chuyển sang firing. Thời điểm chuyển trạng thái thực tế được lượng tử hóa theo `evaluation_interval`; nó không nhất thiết xảy ra chính xác tại từng mili giây của mốc `for`.

Ví dụ minh họa:

```text
Evaluation interval: 30s
for: 2m

12:00:00  Biểu thức lần đầu đúng -> pending
12:00:30  Điều kiện vẫn đúng -> pending
12:01:00  Điều kiện vẫn đúng -> pending
12:01:30  Điều kiện vẫn đúng -> pending
12:02:00  Đủ thời gian duy trì -> firing
```

Trong test, hãy kiểm tra cả thời điểm ngay trước và tại lần đánh giá đủ `for`. Nếu `for` không phải bội số của evaluation interval, lần đánh giá đầu tiên sau khi đủ thời gian mới có thể chuyển firing. Tổng thời gian phát hiện còn phụ thuộc scrape và thời điểm dữ liệu được ghi nhận.

`for` giúp tránh page do một spike ngắn, nhưng có thể làm chậm cảnh báo sự cố nghiêm trọng. Hãy chọn nó theo tốc độ ảnh hưởng tới người dùng và thời gian đội trực cần phản ứng. Không dùng một giá trị `for` chung cho mọi tín hiệu.

### `keep_firing_for` và dữ liệu chập chờn

`keep_firing_for` giữ alert ở trạng thái firing trong một khoảng thời gian sau khi biểu thức không còn trả về alert instance. Nó hữu ích khi tín hiệu có thể dao động ngắn hoặc điều kiện vừa phục hồi nhưng cần xác nhận ổn định. Nó không phải cơ chế phát hiện missing data và không thay thế alert cho telemetry bị mất.

Nếu dữ liệu biến mất, biểu thức có thể không còn trả về series; alert instance có thể rời khỏi kết quả biểu thức. `keep_firing_for` có thể giữ firing tạm thời đối với alert đã firing, nhưng cần một rule riêng để cảnh báo dữ liệu không đến. Kiểm thử trường hợp pending rồi mất dữ liệu, firing rồi mất dữ liệu và firing rồi phục hồi để xác nhận trạng thái đúng với mục tiêu.

## 3. Kiểm thử ngưỡng biên

Mỗi ngưỡng cần xác định rõ toán tử và đơn vị. `> 0.05` có nghĩa chỉ kích hoạt khi giá trị lớn hơn 5%; `>= 0.05` bao gồm cả giá trị đúng 5%. Sự khác biệt này có thể làm alert kích hoạt sớm hoặc muộn hơn một lần đánh giá.

Với mỗi rule, xây ít nhất ba trường hợp:

- **Dưới ngưỡng:** giá trị nhỏ hơn ngưỡng một lượng có ý nghĩa.
- **Đúng ngưỡng:** giá trị bằng ngưỡng theo độ chính xác của metric và phép tính.
- **Trên ngưỡng:** giá trị lớn hơn ngưỡng một lượng có ý nghĩa.

Ví dụ, nếu tỷ lệ lỗi được đặt ở 5%, test phải xác minh 4,9%, 5,0% và 5,1% cho kết quả đúng với toán tử đã chọn. Đừng chỉ test một giá trị rất cao như 50%; test đó không phát hiện được lỗi `>`/`>=` hoặc làm tròn.

### Những điểm cần kiểm tra quanh ngưỡng

- **Đơn vị:** tỷ lệ 0,05 và 5 có ý nghĩa khác nhau nếu metric biểu diễn fraction hay percent.
- **Làm tròn:** dashboard có thể hiển thị 5,0% trong khi giá trị gốc là 4,96% hoặc 5,04%. Alert nên tính trên giá trị gốc; phần hiển thị chỉ phục vụ đọc.
- **Mẫu số:** tỷ lệ lỗi 1/1 bằng 100% nhưng có thể chưa đủ mẫu để page. Kết hợp điều kiện lưu lượng tối thiểu hoặc số lỗi tuyệt đối.
- **Mẫu số bằng 0:** không có request không đồng nghĩa tỷ lệ lỗi bằng 0. Phép chia có thể không trả series hoặc tạo giá trị không hữu ích tùy biểu thức.
- **Sai số số thực:** phép tính floating point và cách tạo dữ liệu test có thể khiến giá trị lý thuyết đúng ngưỡng lệch rất nhỏ. Dùng dữ liệu xác định và kiểm tra cả giá trị thực được tính.
- **Cửa sổ thời gian:** một spike ngắn có thể được làm mượt trong range window; thay đổi window làm thay đổi cả kết quả và thời điểm kích hoạt.

## 4. Hiểu ngữ nghĩa range window

Trong PromQL, range selector như `[5m]` lấy các sample trong khoảng thời gian mở ở bên trái và đóng ở bên phải: `(t-5m, t]`, với `t` là thời điểm đánh giá. Sample nằm đúng tại mốc `t-5m` không thuộc cửa sổ đó. Đây là chi tiết quan trọng khi test biên thời gian.

Ví dụ, tại thời điểm đánh giá 12:05:00 với `[5m]`, sample đúng 12:00:00 nằm ở biên trái và không được tính; sample sau 12:00:00 đến 12:05:00 được xét. Hãy tạo test có sample ngay trước, đúng tại và ngay sau biên để tránh hiểu nhầm vì dashboard chỉ hiển thị theo phút.

Các hàm `rate()` và `increase()` cần đủ sample để tính. Nếu trong range window chỉ có một sample, biểu thức có thể không trả về kết quả. Vì vậy, range window phải đủ dài so với scrape interval và dữ liệu thực tế; một rule dùng `[1m]` trong khi scrape mỗi 2 phút có thể thường xuyên thiếu sample.

Đừng nhầm thời gian của sample với thời điểm evaluation. Prometheus đánh giá biểu thức tại thời điểm hiện tại nhưng range vector sử dụng các sample có timestamp trong cửa sổ quá khứ. Khi dữ liệu đến muộn hoặc scrape bị gián đoạn, giá trị được tính có thể phản ánh một tập sample không đều.

## 5. Phân biệt zero, no traffic và missing data

Đây là một trong những lỗi alert phổ biến nhất. Ba tình huống có ý nghĩa khác nhau:

| Tình huống | Dữ liệu quan sát | Ý nghĩa |
|---|---|---|
| Zero hợp lệ | Series tồn tại và giá trị bằng 0 | Không ghi nhận sự kiện trong phạm vi đo |
| Không có traffic | Counter không tăng hoặc request rate bằng 0 | Có thể bình thường, hoặc có thể là sự cố nếu dịch vụ được kỳ vọng có traffic |
| Missing data | Không có series/sample phù hợp hoặc scrape không cập nhật | Không thể kết luận tín hiệu bằng 0; telemetry có thể đã mất |

Không thay missing data bằng zero một cách máy móc. `or vector(0)` có thể hữu ích khi metric vắng mặt thực sự có nghĩa là số lượng bằng 0, nhưng có thể che giấu lỗi exporter hoặc scrape. Chỉ dùng khi semantics của metric và phạm vi label đã được xác định.

Ví dụ, `sum(rate(http_requests_total[5m]))` có thể không trả kết quả nếu không có series phù hợp. Điều đó khác với một series hiện diện có rate bằng 0. Nếu muốn phát hiện không có traffic trong một dịch vụ vốn phải có traffic, hãy tạo alert riêng cho điều kiện đó và xác định lịch hoạt động.

## 6. Phát hiện chuỗi dữ liệu thiếu hoặc stale

Prometheus có thể đánh dấu series stale khi target biến mất hoặc không còn xuất sample. Instant vector selector chỉ trả series còn hợp lệ theo quy tắc staleness và lookback; range selector có thể vẫn dùng các sample cũ còn nằm trong cửa sổ của nó. Vì vậy, một biểu thức tính `rate()` có thể tiếp tục trả kết quả trong một khoảng sau lần scrape cuối, rồi biến mất khi các sample cũ ra khỏi range window.

Cần kiểm tra các trường hợp:

- Target vẫn tồn tại nhưng scrape thất bại (`up == 0`).
- Target hoặc series biến mất hoàn toàn, không còn cả `up`.
- Exporter vẫn scrape thành công nhưng metric cụ thể không được xuất.
- Một nhãn thay đổi khiến series cũ biến mất và series mới xuất hiện.
- Scrape bị gián đoạn một hoặc vài chu kỳ rồi hoạt động lại.
- Chỉ một instance hoặc partition thiếu dữ liệu trong khi các instance khác vẫn có sample.

### Các hàm hữu ích

- `absent(metric_selector)` trả về một vector khi selector không có series phù hợp tại thời điểm đánh giá.
- `absent_over_time(metric_selector[5m])` phát hiện không có sample phù hợp trong toàn bộ cửa sổ 5 phút.
- `up == 0` phát hiện target đã được cấu hình nhưng scrape thất bại.
- `count_over_time(metric[5m])` giúp kiểm tra số sample có trong cửa sổ.
- `present_over_time(metric[5m])` cho biết có ít nhất một sample trong cửa sổ, hữu ích khi kiểm tra sự hiện diện.

Ví dụ cảnh báo target không có sample `up` trong 5 phút:

```promql
absent_over_time(up{job="checkout-api", environment="prod"}[5m])
```

Ví dụ phát hiện một target có scrape thất bại liên tục:

```promql
max_over_time(up{job="checkout-api", environment="prod"}[5m]) == 0
```

Ví dụ kiểm tra metric nghiệp vụ không có sample trong 10 phút:

```promql
absent_over_time(checkout_requests_total{environment="prod"}[10m])
```

Những truy vấn này cần được điều chỉnh theo nhãn và lịch hoạt động thực tế. `absent_over_time` có thể không tự tạo đủ nhãn như `service`, `team` hoặc `region` nếu chúng không suy ra được từ selector; hãy bổ sung labels tĩnh trong alert rule và kiểm tra kết quả cuối cùng.

## 7. Tránh cảnh báo sai khi dịch vụ không có traffic

Không có request mới có thể là bình thường vào ban đêm, trong kỳ nghỉ hoặc với một API ít được sử dụng. Để phân biệt pipeline khỏe nhưng yên lặng với telemetry chết, dùng heartbeat hoặc synthetic check.

Một heartbeat tốt nên được cập nhật định kỳ bởi một thành phần độc lập với metric nghiệp vụ và có thể đi qua đường quan sát cần kiểm tra. Nếu chỉ kiểm tra `up == 1`, bạn mới biết Prometheus scrape được exporter; bạn chưa chắc metric nghiệp vụ được tạo đúng.

Trước khi đặt alert no-traffic, xác định:

- Dịch vụ có được kỳ vọng nhận traffic trong toàn bộ ngày hay chỉ trong lịch cụ thể?
- Mức traffic tối thiểu bình thường theo giờ/ngày là bao nhiêu?
- Có thể dùng synthetic request an toàn để kiểm tra hành trình quan trọng không?
- Metric heartbeat có cùng đường instrument với metric nghiệp vụ hay có failure mode độc lập?
- Khi không có traffic, có cần page ngay hay chỉ cảnh báo nếu heartbeat cũng mất?

Với hệ thống theo lịch, hãy đưa lịch vào điều kiện đánh giá hoặc dùng một metric trạng thái lịch chạy. Không page một job chỉ vì metric chưa xuất hiện trước thời điểm job được kỳ vọng bắt đầu.

## 8. Ví dụ alert rule và kiểm tra mẫu số

Ví dụ sau cảnh báo tỷ lệ 5xx từ 5% trở lên khi có ít nhất 100 request trong 5 phút. Tên metric và labels cần khớp với instrumentation thực tế:

```yaml
groups:
  - name: checkout-api.rules
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, environment) (
              increase(http_requests_total{
                service="checkout-api",
                environment="prod",
                status=~"5.."
              }[5m])
            )
            /
            sum by (service, environment) (
              increase(http_requests_total{
                service="checkout-api",
                environment="prod"
              }[5m])
            )
          ) >= 0.05
          and on (service, environment)
          sum by (service, environment) (
            increase(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[5m])
          ) >= 100
        for: 2m
        labels:
          service: checkout-api
          environment: prod
          severity: warning
          team: payments-platform
        annotations:
          summary: "Checkout API error ratio reached the threshold"
          description: "5xx ratio is {{ $value | humanizePercentage }} over the last 5 minutes."
          runbook_url: "https://runbooks.example.invalid/checkout/error-ratio"
```

Điều kiện `and on (service, environment)` giữ lại tỷ lệ chỉ khi mẫu số đủ lớn trong cùng service và environment. Nếu mẫu số bằng 0 hoặc không có series, alert tỷ lệ không tự kết luận là khỏe; cần alert riêng cho no-traffic hoặc missing telemetry khi phù hợp. URL `.invalid` chỉ là placeholder minh họa, phải thay bằng runbook thật trước khi triển khai.

## 9. Kiểm thử alert rule bằng promtool

`promtool test rules` cho phép tạo chuỗi sample giả lập, đặt evaluation interval và xác nhận alert xuất hiện ở thời điểm mong đợi. Đây là cách kiểm tra hồi quy cho `for`, ngưỡng, nhãn và annotations.

Ví dụ rule file `alerts.yml`:

```yaml
groups:
  - name: checkout-api.rules
    interval: 1m
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, environment) (
              rate(http_requests_total{status=~"5.."}[5m])
            )
            /
            sum by (service, environment) (
              rate(http_requests_total[5m])
            )
          ) >= 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout error ratio is high"
```

Ví dụ file test `alerts_test.yml`:

```yaml
rule_files:
  - alerts.yml
evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout-api",environment="prod",status="200"}'
        values: '0+9x10'
      - series: 'http_requests_total{service="checkout-api",environment="prod",status="500"}'
        values: '0+1x10'
    alert_rule_test:
      - eval_time: 6m
        alertname: CheckoutHighErrorRatio
        exp_alerts: []
      - eval_time: 7m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout-api
              environment: prod
              severity: warning
            exp_annotations:
              summary: "Checkout error ratio is high"
```

Trong ví dụ, hai chuỗi counter tăng lần lượt 9 và 1 đơn vị mỗi phút, tạo tỷ lệ 5xx khoảng 10% khi đã có đủ sample trong cửa sổ. Với evaluation interval một phút và `for: 2m`, test kiểm tra thời điểm trước và sau khi điều kiện đã duy trì đủ lâu. Khi áp dụng vào repo, hãy xác nhận cú pháp chuỗi sample và thời điểm evaluation bằng phiên bản `promtool` đang dùng; điều chỉnh `eval_time` nếu rule group có offset hoặc lịch đánh giá khác.

### Bộ test cần có

- Giá trị dưới ngưỡng, đúng ngưỡng và trên ngưỡng.
- Điều kiện đúng ngắn hơn `for`, đúng đủ `for` và mất điều kiện ngay trước mốc firing.
- Dữ liệu bị thiếu một chu kỳ scrape, nhiều chu kỳ scrape và biến mất hoàn toàn.
- Một series stale trong khi các series khác còn dữ liệu.
- Range window có đúng một sample, hai sample và sample đúng biên trái.
- Counter reset trong cửa sổ và dữ liệu đến trễ.
- Mẫu số bằng 0, mẫu số thấp hơn mức tối thiểu và không có series.
- Alert firing rồi mất dữ liệu, có và không có `keep_firing_for`.

## 10. Thiết kế ma trận kiểm thử ngưỡng và thời gian

Một ma trận nhỏ nhưng có chủ đích giúp phát hiện phần lớn lỗi biên:

| Chiều kiểm thử | Giá trị thử | Kết quả cần xác nhận |
|---|---|---|
| Ngưỡng | `threshold - epsilon` | Không firing nếu dùng `>` hoặc `>=` phù hợp |
| Ngưỡng | `threshold` chính xác | Kết quả khớp toán tử đã chọn |
| Ngưỡng | `threshold + epsilon` | Điều kiện vượt ngưỡng được nhận diện |
| `for` | Điều kiện đúng ngắn hơn `for` | Không chuyển firing |
| `for` | Điều kiện đúng đủ thời gian | Chuyển firing ở evaluation hợp lệ đầu tiên |
| `for` | Điều kiện bị ngắt rồi xuất hiện lại | Pending timer được xử lý theo semantics của rule |
| Range window | Sample đúng biên trái | Không được tính trong range selector |
| Missing data | Không có series trong cửa sổ | Missing-data alert kích hoạt theo thiết kế |
| Scrape failure | `up == 0` liên tục | Alert target down hoạt động |
| No traffic | Counter không tăng nhưng series còn | Không nhầm thành missing series |
| Recovery | Dữ liệu trở lại | Pending/firing/resolved và `keep_firing_for` đúng kỳ vọng |

Với `epsilon`, chọn một bước nhỏ nhưng có thể biểu diễn rõ trong dữ liệu test. Không dùng số cực nhỏ đến mức sai số floating point làm kết quả khó tái lập.

## 11. Kiểm tra dữ liệu thiếu trong từng tầng

Khi alert không kích hoạt, điều tra theo thứ tự để tránh sửa sai tầng:

1. **Target discovery:** target có còn trong service discovery không?
2. **Scrape:** `up` có tồn tại và bằng 1 không? Scrape error hoặc timeout có được ghi nhận không?
3. **Exporter:** metric cần thiết có còn được export và giữ đúng tên/labels không?
4. **Ingestion:** sample có được Prometheus nhận, timestamp có hợp lệ và không quá cũ không?
5. **Query:** selector có khớp labels thực tế? Range window có đủ sample? Có phép chia cho zero hoặc phép join làm mất series không?
6. **Rule evaluation:** rule group có được đánh giá, evaluation có lỗi hoặc bị trễ không?
7. **Alert state:** alert đang inactive, pending, firing hay bị giữ firing?
8. **Notification:** Alertmanager có nhận alert, route có match và receiver có gửi được không?

Dashboard có thể vẫn hiển thị sample cũ hoặc đường nối liên tục dù chuỗi dữ liệu mới đã ngừng. Hãy xem timestamp sample mới nhất và trạng thái scrape, không chỉ nhìn đường biểu đồ.

## 12. Triển khai thay đổi có kiểm soát

Trước khi đưa rule mới hoặc ngưỡng mới vào production:

- Chạy `promtool check rules` để xác minh rule file.
- Chạy `promtool test rules` với test case thời gian, biên và missing data.
- Kiểm tra recording rule và metric dependency được scrape đủ thường xuyên so với range window.
- Triển khai ở staging hoặc canary trước; so sánh alert firing với dữ liệu và incident thực tế.
- Quan sát pending duration, firing frequency, no-data alert và false positive sau deploy.
- Thay đổi một tham số mỗi lần khi điều tra hành vi sai để biết nguyên nhân.
- Chuẩn bị rollback và giữ lại phiên bản rule trước đó.

Không tăng `for` chỉ để giảm noise nếu nguyên nhân là dữ liệu thiếu; cũng không thay missing series bằng zero để làm alert biến mất. Mỗi thay đổi phải giữ được khả năng phân biệt dịch vụ khỏe, dịch vụ không có traffic và hệ thống giám sát không có dữ liệu.

## 13. Checklist nghiệm thu

- [ ] `scrape_interval`, `evaluation_interval`, range window và `for` được ghi rõ.
- [ ] Độ trễ phát hiện dự kiến tính đến scrape, ingestion và evaluation.
- [ ] Toán tử `>` hoặc `>=` khớp với yêu cầu ngưỡng.
- [ ] Có test dưới ngưỡng, đúng ngưỡng và trên ngưỡng.
- [ ] Có test ngay trước, tại và sau mốc `for`.
- [ ] Có test sample đúng biên range selector.
- [ ] Có test scrape failure, stale series, missing metric và no traffic.
- [ ] Có cách phát hiện telemetry bị mất độc lập với metric nghiệp vụ.
- [ ] Mẫu số bằng 0 và lưu lượng thấp được xử lý có chủ đích.
- [ ] `keep_firing_for` được kiểm thử riêng và không thay thế missing-data alert.
- [ ] `promtool check rules` và `promtool test rules` đều đạt.
- [ ] Sau triển khai, có dashboard theo dõi sample age, rule evaluation và alert state.

## Kết luận

Kiểm thử thời gian và dữ liệu phải bao phủ cả điều kiện đúng lẫn trường hợp không có đủ dữ liệu để đánh giá. Hãy phân biệt scrape, evaluation, range window, `for` và thời gian gửi thông báo; kiểm tra giá trị dưới, đúng và trên ngưỡng; mô phỏng sample ở biên thời gian, chuỗi stale và metric biến mất. Khi missing data được phát hiện riêng và các trạng thái pending/firing/resolved được kiểm thử bằng dữ liệu xác định, alert sẽ đáng tin cậy hơn khi chạy trong môi trường thực.
