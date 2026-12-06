# Xây dựng dữ liệu đầu vào nhỏ với kết quả truy vấn có thể tính bằng tay

## 1. Vì sao một bài kiểm thử PromQL nên bắt đầu với vài con số dễ nhẩm?

Trong một hệ thống quan sát Prometheus, một biểu thức PromQL có thể chạy rất nhanh và trả ra đường biểu đồ trông hợp lý nhưng **vẫn sai về ngữ nghĩa**. Ví dụ, để tính tỷ lệ lỗi HTTP của dịch vụ `checkout`, bạn viết:

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Trên môi trường thật có hàng trăm Pods, hàng nghìn chuỗi thời gian và nhiều lần reset counter, rất khó nhận ra lỗi nếu biểu thức vô tình cộng thêm một nguồn trùng, thiếu một nhãn hoặc dùng sai mẫu số. Cách kiểm tra có tính giải thích cao là **tạo một bộ dữ liệu tổng hợp đủ nhỏ để tính từng bước bằng tay**, rồi dùng `promtool test rules` so kết quả engine với đáp án dự kiến.

Ví dụ, nếu ta chủ động thiết kế:

- Instance `a`: 1 request/s, trong đó 0,25 request/s là lỗi.
- Instance `b`: 2 requests/s, trong đó 0,5 request/s là lỗi.
- Cả hai ổn định trong nhiều phút, không reset counter.

Khi đó, không cần Prometheus cũng tính được:

\[
R_{\text{all}}=1+2=3\ \text{requests/s},\qquad
R_{\text{5xx}}=0.25+0.5=0.75\ \text{requests/s}.
\]

Tỷ lệ lỗi là:

\[
\frac{R_{\text{5xx}}}{R_{\text{all}}}=\frac{0.75}{3}=0.25=25\%.
\]

Nếu PromQL trả 50%, biểu thức hoặc labels đầu vào có vấn đề. Nếu test trả đúng 25%, ta mới có một bằng chứng **cho trường hợp cụ thể ấy**; chưa thể khẳng định mọi trường hợp production đều đúng.

Bài thuộc chương **Kiểm thử**, tiêu đề **“Xây dựng dữ liệu đầu vào nhỏ với kết quả truy vấn có thể tính bằng tay”** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi module bao gồm mô hình metrics/time series, scrape, service discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana và hiệu năng/cardinality. Chủ đề này nối kiến thức PromQL với phương pháp kiểm thử có thể lặp lại. Không có yêu cầu bổ sung trong `SPECIAL_NOTE`.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Chọn một bộ dữ liệu chỉ có **một hoặc hai instances, vài labels và 5–7 timestamps**.
2. Phân biệt đầu vào `Gauge`, `Counter` và classic histogram buckets.
3. Tính tay `sum`, `avg`, `count`, `max`, bộ lọc so sánh, `bool`, `rate`, `increase`, tỷ lệ lỗi và `histogram_quantile` ở một trường hợp đơn giản.
4. Hiểu nhãn `__name__`, nhãn `service/instance/code`, vector matching và thời điểm đánh giá.
5. Biểu diễn samples bằng cú pháp rút gọn `a+bxN` của `promtool test rules`.
6. Tạo một cặp file **rules YAML** và **unit test YAML** có expected values tính được bằng tay.
7. Kiểm thử cả recording rule và alert `for`, gồm trường hợp chưa firing và đã firing.
8. Thiết kế negative cases: thiếu sample, stale marker, counter reset, nhãn thừa và chia cho mẫu số 0.
9. Phân biệt lỗi ở input data, expression, expected output và config/runtime.
10. Hiểu những gì unit test **chưa** kiểm tra: scrape thực, service discovery, network, TSDB I/O, Grafana và Alertmanager delivery.
11. Xây dựng một thang kiểm thử từ unit test đến staging integration và production canary.

## 2. Mô hình tư duy: đầu vào nhỏ → phép tính tay → kết quả PromQL

```mermaid
flowchart LR
    CASE["Giả thuyết có thể kiểm chứng<br/>Ví dụ checkout error ratio 25%"]
    DATA["Bảng samples nhỏ<br/>7 timestamps, 2 instances"]
    CALC["Tính tay rates,<br/>labels và kết quả"]
    TEST["promtool test rules<br/>expected labels + values"]
    DIFF["So actual với expected"]
    FIX["Sửa input / expression<br/>hoặc quy tắc nghiệp vụ"]

    CASE --> DATA --> CALC --> TEST --> DIFF
    DIFF -->|"Sai"| FIX --> DATA
    DIFF -->|"Đúng"| DONE["Lưu test vào CI"]
```

Nguyên tắc:

- **Một giả thuyết cho một kiểm thử**: “Tổng RPS checkout là 3” dễ kiểm hơn “dashboard có vẻ hợp lý”.
- **Chọn số cố ý**: 15, 30, 45 hoặc 60 increments/phút giúp quy đổi sang requests/s.
- **Giữ số labels ít**: hai instances, hai HTTP codes và một service là đủ luyện aggregation.
- **Thời gian phải được ghi rõ**: một `rate[2m]` ở `t=4m` cần samples thuộc đúng cửa sổ.
- **Expected output phải được tính trước**: không copy kết quả Prometheus sang `exp_samples` rồi gọi đó là đáp án chuẩn.
- **Tạo ca đối nghịch**: sau happy path, đưa missing, stale, counter reset và labels khác nhau vào để tìm giả định sai.
- **Xác minh cả labels**: hai sample values bằng nhau nhưng labels sai vẫn là kết quả sai cho rule/dashboard.

### 2.1. Unit test không chạy exporter thật

`promtool test rules` đọc file rule và file test data; nó tạo một tập time series tổng hợp, evaluate PromQL/rules ở các mốc đã định. Nó không nhất thiết cần khởi động HTTP server Prometheus, không gọi Kubernetes API và không scrape một ứng dụng thật.

Vì vậy, khi bài cho lệnh:

```bash
promtool test rules checkout.test.yml
```

đó là **hướng dẫn để người học chạy trong lab của họ**, không phải xác nhận worker đã chạy lệnh. Các file YAML ở đây là code blocks trong bài, không phải file mới được tạo trong repository.

## 3. Bảng dữ liệu chuẩn: bảy phút, hai instances, hai HTTP codes

Quy ước:

- Mỗi phút tạo một sample, tại `t=0m,1m,\ldots,6m`.
- `service="checkout"` cho mọi HTTP counter.
- `instance="a"` hoặc `instance="b"`.
- `code="200"` là request thành công; `code="500"` là lỗi.
- Các counters tăng đều; **không** có restart/reset trong test chuẩn.
- Có thêm một Gauge `queue_depth` và hai series `up` để luyện các thao tác khác.

### 3.1. Counter values theo thời gian

| Phút `t` | a — 200 | a — 500 | b — 200 | b — 500 | Tổng HTTP |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0m | 0 | 0 | 0 | 0 | 0 |
| 1m | 45 | 15 | 90 | 30 | 180 |
| 2m | 90 | 30 | 180 | 60 | 360 |
| 3m | 135 | 45 | 270 | 90 | 540 |
| 4m | 180 | 60 | 360 | 120 | 720 |
| 5m | 225 | 75 | 450 | 150 | 900 |
| 6m | 270 | 90 | 540 | 180 | 1.080 |

**Bốn counters là cumulative**, không phải số requests của riêng mỗi phút. Tại phút 4, tổng raw counter là 720 kể từ lúc bắt đầu; *requests/s* phải được suy từ tốc độ thay đổi, không lấy `720/4` rồi gọi là RPS nếu không xét đơn vị/thời gian.

Tại mỗi phút:

- Instance a thêm `45+15=60` requests → `60/60=1` request/s.
- Instance b thêm `90+30=120` requests → `120/60=2` requests/s.
- Toàn service thêm `180` requests → `180/60=3` requests/s.
- HTTP 500 thêm `15+30=45` requests → `45/60=0,75` request/s.

### 3.2. Gauge và health

| Phút `t` | `queue_depth{instance="a"}` | `queue_depth{instance="b"}` | `up(a)` | `up(b)` |
| ---: | ---: | ---: | ---: | ---: |
| 0m | 2 | 1 | 1 | 1 |
| 1m | 4 | 1 | 1 | 1 |
| 2m | 6 | 2 | 1 | 1 |
| 3m | 8 | 2 | 1 | 1 |
| 4m | 10 | 3 | 1 | 1 |
| 5m | 12 | 3 | 1 | 1 |
| 6m | 14 | 4 | 1 | 1 |

Gauge `queue_depth` là giá trị tức thời, không phải counter. Không dùng `rate(queue_depth[2m])` để gọi là “số requests/s”: biến động độ dài hàng đợi có thể tăng/giảm do backlog, dequeue và arrival rate, không phản ánh một monotonic event counter.

### 3.3. Địa chỉ metric đầy đủ

Ví dụ một series:

```text
http_requests_total{
  service="checkout",
  instance="a",
  code="500"
}
```

Đây là **một** time series với các samples `0,15,30,45,...`. Các nhãn quan trọng cho bài tính:

- `service`: gom hai instances thành kết quả toàn dịch vụ.
- `instance`: phân biệt a và b.
- `code`: chọn numerator errors và denominator all requests.
- `__name__`: `http_requests_total`, giúp chọn đúng counter family.

**Không thêm nhãn `path` hoặc `pod_uid`** khi chưa cần; nhiều nhãn sẽ làm bài tính tay khó mà không giúp giải thích phép toán cốt lõi.

## 4. Kỹ thuật viết dữ liệu ngắn bằng cú pháp promtool

Prometheus hỗ trợ mô tả synthetic samples như sau:

```yaml
input_series:
  - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
    values: '0+45x6'
```

Với `interval: 1m` và thời gian bắt đầu mặc định 0, chuỗi `0+45x6` có **bảy** samples:

```text
t=0m  : 0
t=1m  : 45
t=2m  : 90
t=3m  : 135
t=4m  : 180
t=5m  : 225
t=6m  : 270
```

### 4.1. Ký hiệu rút gọn

| `values` | Dữ liệu tạo ra | Ý nghĩa |
| --- | --- | --- |
| `0+45x6` | 0, 45, 90, 135, 180, 225, 270 | 1 số đầu + 6 bước |
| `2+2x6` | 2, 4, 6, 8, 10, 12, 14 | Gauge a của bài |
| `1x6` | 1,1,1,1,1,1,1 | 7 samples constant 1 |
| `7` | 7 | Chỉ 1 sample |
| `5 6 7` | 5,6,7 | 3 samples explicit |
| `10-3x2` | 10,7,4 | 1 số đầu + 2 bước giảm |
| `1 _x2 4` | 1,missing,missing,4 | Không có samples ở 2 slots |
| `1 stale 2` | 1, stale marker, 2 | Series đánh dấu stale ở slot thứ hai |

**Bẫy quan trọng:** `1x6` là **7** samples, không phải 6. `a+bxN` tạo một sample bắt đầu và `N` samples bổ sung.

### 4.2. Missing và stale không đồng nghĩa

- `_`: không có sample tại slot đó.
- `stale`: explicit stale marker, báo series không còn hiện diện kể từ thời điểm đó cho instant selectors cho tới khi có sample mới.

Nếu chỉ có một slot thiếu, instant query có thể vẫn dùng mẫu trước theo lookback. Nếu có stale marker, một instant query tại/qua mốc stale sẽ không chỉ lấy mẫu cũ theo cách tương tự. Ta sẽ kiểm thử riêng ở các mục sau.

### 4.3. Vì sao không dùng dữ liệu thật copy từ production?

Bạn có thể dùng một trace thực để xây regression case, nhưng một chuỗi production 10.000 samples với 20 labels không phải bài tập tính tay tốt. Trước tiên tạo mẫu **đúng và tối giản** để chứng minh semantics; sau đó bổ sung regression cases trích từ bug thực đã được giảm thiểu/anonymize.

## 5. Thời gian đánh giá và cửa sổ range vector

Một biểu thức:

```promql
rate(http_requests_total[2m])
```

tại thời điểm `t=4m` xem các samples trong khoảng `(2m,4m]` — **biên trái mở, biên phải đóng**. Khi lấy đúng các slots t=0..6m với interval 1m, range này chứa các samples tại `3m` và `4m`; **không chứa mẫu tại đúng t=2m**.

Vì thế, nếu counter a/code=200:

- `t=3m`: 135.
- `t=4m`: 180.
- Chênh lệch: 45 requests trong 60 giây giữa hai samples.

Prometheus `rate` **ngoại suy** ra tốc độ trung bình/s theo các samples có mặt và độ dài range. Với samples đều và tình huống tuyến tính như bài này, kết quả là `45/60=0,75` request/s. Không nhầm việc range `2m` bắt buộc phải có đúng mẫu t=2m: biên trái mở khiến nó không nằm trong vector.

### 5.1. Dễ kiểm hơn với window 3 phút

Ở t=4m, `rate(http_requests_total[3m])` xem khoảng `(1m,4m]`, gồm t=2m,3m,4m. Với a/code=200, chênh lệch từ 90 đến 180 trong 120 giây → `0,75/s`, và Prometheus ngoại suy theo biên range.

Bài tập tính tay sẽ chủ yếu dùng các chuỗi **tăng đều**, vì như vậy `rate` trả đúng độ dốc bất kể cửa sổ 2m hay 3m có ít mẫu, miễn có ≥2 samples và không gặp reset/missing phức tạp.

### 5.2. Không lấy last-first chia mù theo window

Tại `t=4m`, có hai samples trong `(2m,4m]` cách nhau 60s chứ không phải 120s. Nếu bạn tính `(180-135)/120=0,375` vì thấy `[2m]`, kết quả sẽ sai.

Prometheus `rate` dựa khoảng cách giữa samples và cơ chế extrapolation, **không** chỉ lấy hiệu chia cho độ dài range một cách máy móc.

### 5.3. `eval_time` của promtool

Trong file test:

```yaml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'demo_counter_total'
        values: '0+60x6'
    promql_expr_test:
      - expr: 'rate(demo_counter_total[2m])'
        eval_time: 4m
        exp_samples:
          - labels: '{}'
            value: 1
```

Đây là **ví dụ về thời gian**; để kiểm tra một rule recording, các file rule tương ứng vẫn cần `rule_files` và một định nghĩa rule hợp lệ ở top-level test file. Ở ví dụ này, giá trị 1 được tính từ counter tăng 60/min.

**Lưu ý:** Trong `promql_expr_test` của biểu thức trả một kết quả không có metric name/labels sau `rate`, giá trị `labels: '{}'` đại diện vector sample labelset rỗng. Nếu bạn test trực tiếp `rate(demo_counter_total[2m])`, PromQL giữ lại **series labels** ngoại trừ metric name; ở đây metric không có labels nên kết quả là `{}`.

## 6. Tính tay phép cộng Gauge tại t=4m

Với `queue_depth`, tại t=4m:

```text
instance=a : 10
instance=b : 3
```

### 6.1. Tổng Gauge của service

```promql
sum by(service) (queue_depth{service="checkout"})
```

Kết quả:

```text
{service="checkout"} 13
```

Metric name thường bị bỏ bởi aggregate operator. Trong expected của `promtool`, kiểm tra nhãn đầu ra `{service="checkout"}`, **không** mặc định thêm `queue_depth`.

### 6.2. Trung bình Gauge

```promql
avg by(service) (queue_depth{service="checkout"})
```

Kết quả:

\[
(10+3)/2=6.5
\]

`avg` là trung bình theo **số series hiện diện**, không theo số requests hay số Pods trong inventory. Nếu instance b biến mất, trung bình còn 10 chứ không phải 6,5.

### 6.3. Min/max

```promql
max by(service) (queue_depth{service="checkout"})
```

Kết quả `10`.

```promql
min by(service) (queue_depth{service="checkout"})
```

Kết quả `3`.

### 6.4. Đếm series

```promql
count by(service) (queue_depth{service="checkout"})
```

Kết quả `2` — có hai **series**, không có nghĩa có hai items trong hàng đợi.

### 6.5. Bảng oracle

| Biểu thức | Đáp án t=4m | Đầu ra có metric name không? |
| --- | ---: | --- |
| `sum by(service)(queue_depth)` | 13 | Không |
| `avg by(service)(queue_depth)` | 6,5 | Không |
| `max by(service)(queue_depth)` | 10 | Không |
| `min by(service)(queue_depth)` | 3 | Không |
| `count by(service)(queue_depth)` | 2 | Không |

## 7. Bộ lọc so sánh và toán tử bool

Đây là cặp thao tác dễ bị hiểu nhầm trong dashboards/alerts.

### 7.1. So sánh mặc định lọc vector, không trả 0/1 cho mọi series

```promql
queue_depth{service="checkout"} > 5
```

Tại t=4m:

```text
queue_depth{service="checkout",instance="a"} 10
```

Instance b có giá trị 3 không đạt điều kiện → **bị loại khỏi vector**, không trở thành value 0. Kết quả của instance a vẫn là 10, không phải 1.

### 7.2. So sánh có bool trả 0/1

```promql
queue_depth{service="checkout"} > bool 5
```

Tại t=4m:

```text
{service="checkout",instance="a"} 1
{service="checkout",instance="b"} 0
```

Khi có `bool`, giá trị là 1/0 cho các sample được so sánh; metric name có thể bị bỏ. Một series **hoàn toàn không tồn tại** vẫn không được tạo thành sample `0` chỉ vì có `bool`.

### 7.3. Đếm số instances vượt ngưỡng

```promql
sum by(service) (
  queue_depth{service="checkout"} > bool 5
)
```

Tại t=4m: `1+0=1` instance vượt ngưỡng.

Cẩn thận với:

```promql
count(
  queue_depth{service="checkout"} > bool 5
)
```

Kết quả sẽ đếm **cả hai series hiện diện**, kể cả value 0 → `2`, không phải số instances quá tải. Muốn đếm số series thỏa điều kiện, dùng `count(queue_depth > 5)` (nhưng nếu không có series thỏa, kết quả có thể rỗng) hoặc `sum(queue_depth > bool 5)`.

## 8. Tính tay tốc độ Counter theo từng series

Ở t=4m:

| Series | t=3m | t=4m | Chênh lệch/phút | Rate |
| --- | ---: | ---: | ---: | ---: |
| `a,code=200` | 135 | 180 | 45 | 0,75/s |
| `a,code=500` | 45 | 60 | 15 | 0,25/s |
| `b,code=200` | 270 | 360 | 90 | 1,5/s |
| `b,code=500` | 90 | 120 | 30 | 0,5/s |

### 8.1. Rate mỗi series

```promql
rate(http_requests_total{service="checkout"}[2m])
```

Kết quả có bốn series (trong dữ liệu chuẩn) với các giá trị `0,75`; `0,25`; `1,5`; `0,5`.

### 8.2. Tổng RPS trên cả service

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Tính tay:

\[
0.75 + 0.25 + 1.5 + 0.5 = 3\ \text{requests/s}.
\]

### 8.3. Phân nhóm theo instance

```promql
sum by(service, instance) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Kết quả:

```text
{service="checkout",instance="a"} 1
{service="checkout",instance="b"} 2
```

### 8.4. Rate trước, sum sau

`rate` cần thấy counter resets của **từng time series**. Vì thế nên:

```promql
sum by(service) (rate(http_requests_total[2m]))
```

Không thay bằng dạng “sum counter trước rồi rate” mà chưa chứng minh semantics đúng, bởi một instance reset có thể bị che bởi instance khác tiếp tục tăng.

### 8.5. Đơn vị

`http_requests_total` đếm requests. `rate(...[2m])` trả requests/second, **không phải requests/minute**. Muốn biểu diễn requests/min, có thể nhân `60` sau khi tính rate.

## 9. Tính tay error ratio — mục tiêu 25%

### 9.1. Tử số

```promql
sum by(service) (
  rate(http_requests_total{service="checkout",code=~"5.."}[2m])
)
```

Chỉ chọn hai series code=500:

\[
R_{5xx}=0.25+0.5=0.75\ \text{requests/s}.
\]

### 9.2. Mẫu số

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Tổng cả 200 và 500:

\[
R_{\mathrm{all}}=0.75+0.25+1.5+0.5=3.
\]

### 9.3. Tỷ lệ

```promql
sum by(service) (
  rate(http_requests_total{service="checkout",code=~"5.."}[2m])
)
/
sum by(service) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Kết quả:

```text
{service="checkout"} 0.25
```

Khi muốn phần trăm, nhân `100` để hiển thị `25%`; **alert threshold `> 0.2` nghĩa là lớn hơn 20%**, không phải 0,2%.

### 9.4. Vì sao label matching ở phép chia hoạt động?

Cả tử và mẫu đều được `sum by(service)`, mỗi phía còn đúng nhãn `service="checkout"`, nên phép chia **one-to-one matching** có thể thực hiện.

Nếu tử số dùng `sum by(service,instance)` còn mẫu số chỉ `sum by(service)`, hai vector có tập labels không khớp; biểu thức có thể trả **rỗng** hoặc cần `on(...) group_left/right` theo quan hệ cardinality. Không xem rỗng là tỷ lệ 0.

### 9.5. Không lấy trung bình các tỷ lệ instance mà không cân trọng số

Instance a: error ratio `0,25/1=25%`.

Instance b: error ratio `0,5/2=25%`.

Trong ví dụ chuẩn hai tỷ lệ bằng nhau nên `avg` cũng là 25%. Nhưng nếu workload khác nhau và tỷ lệ khác nhau, `avg(error_ratio_per_instance)` có thể khác rất lớn với `sum(error rate)/sum(total rate)`. Tạo negative test ở mục mở rộng để không học một quy tắc sai từ happy path.

## 10. Xác định oracle đầy đủ, gồm cả nhãn

Một kết quả kỳ vọng tốt phải trả lời đồng thời:

1. **Tại thời điểm nào?** `eval_time: 4m`.
2. **Biểu thức nào?** Ví dụ `sum by(service)(rate(...[2m]))`.
3. **Có bao nhiêu vector samples?** Một cho service checkout.
4. **Nhãn kết quả?** `{service="checkout"}`.
5. **Giá trị?** `3`.
6. **Đơn vị?** requests/s.
7. **Vì sao?** Tổng tốc độ của bốn counter series.

Ví dụ bản ghi oracle:

| Trường | Giá trị |
| --- | --- |
| Input | Bốn counters t=0..6m, interval=1m |
| Query | `sum by(service)(rate(http_requests_total[2m]))` |
| Time | 4m |
| Result labelset | `{service="checkout"}` |
| Result value | 3 |
| Verification | a: 1/s, b: 2/s → 3/s |

Nếu test chỉ assert value `3` nhưng để labels không đúng, recording rule có thể phát metric theo nhãn khác khiến Grafana/alerts không tìm thấy. Vì vậy **expected labels là một phần của đáp án**.

## 11. Thiết kế hợp đồng kiểm thử trước khi viết YAML

Tạo hai file **trên máy thực hành của người học**:

```text
promql-handcheck/
├── checkout.rules.yml
└── checkout.test.yml
```

Đây là ví dụ về file lab; worker **không** tạo chúng trong repository. Mục tiêu là kiểm thử cả **biểu thức PromQL** và **recording/alerting rules** bằng dữ liệu có oracle độc lập.

| Đối tượng | Thời điểm | Expected |
| --- | --- | --- |
| `sum by(service)(queue_depth)` | 4m | 13 |
| `avg by(service)(queue_depth)` | 4m | 6,5 |
| `sum by(service)(queue_depth > bool 5)` | 4m | 1 |
| HTTP RPS instance a, b | 4m | 1/s, 2/s |
| HTTP RPS toàn service | 4m | 3/s |
| HTTP 500 RPS | 4m | 0,75/s |
| HTTP error ratio | 4m | 0,25 |
| Alert `for: 2m` | 2m | Chưa firing |
| Alert `for: 2m` | 3m | Một alert firing |

### 11.1. Vì sao recording rules ở trước alert?

Recording rules tạo metric `service:http_requests:rate2m` và `service:http_errors:ratio2m`, còn alert đọc metric ratio. Trong **cùng group**, rules được đánh giá theo thứ tự liệt kê, giúp producer có kết quả trước consumer tại lần evaluation đó.

### 11.2. Vì sao unit test phải assert labels?

Biểu thức đúng value `3` nhưng tạo `{service="checkout",instance="a"}` thay vì `{service="checkout"}` vẫn sai với mục tiêu tổng hợp service. Expected labels và metric name có giá trị như expected number.

## 12. File checkout.rules.yml hoàn chỉnh

Tạo file `checkout.rules.yml`:

```yaml
groups:
  - name: checkout.rules
    interval: 1m
    rules:
      - record: service:http_requests:rate2m
        expr: |
          sum by(service) (
            rate(http_requests_total[2m])
          )

      - record: service:http_errors:ratio2m
        expr: |
          sum by(service) (
            rate(http_requests_total{code="500"}[2m])
          )
          /
          sum by(service) (
            rate(http_requests_total[2m])
          )

      - alert: CheckoutErrorRatioTooHigh
        expr: service:http_errors:ratio2m > 0.20
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High 5xx ratio for {{ $labels.service }}"
```

Giải thích:

- Group `checkout.rules` chạy mỗi `1m`.
- Tại `t=4m`, rate recording có giá trị `3/s`.
- Ratio recording có giá trị `0.25` (25%).
- Alert threshold `0.20` nghĩa là **20%**, không phải 0,2%.
- Alert cần duy trì true trong `2m` mới firing.
- Annotation dùng Go template `{{ $labels.service }}`, nên expected summary là `High 5xx ratio for checkout`.

Không đặt alert ở một group độc lập rồi giả định nó chắc chắn được evaluate sau recording rules group khác. Nếu cần nhiều groups, phải kiểm soát dependencies và cách test group ordering một cách minh bạch.

## 13. File checkout.test.yml hoàn chỉnh

Tạo file `checkout.test.yml` cùng thư mục:

```yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: checkout-small-dataset
    interval: 1m

    input_series:
      - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
        values: '0+45x6'
      - series: 'http_requests_total{service="checkout",instance="a",code="500"}'
        values: '0+15x6'
      - series: 'http_requests_total{service="checkout",instance="b",code="200"}'
        values: '0+90x6'
      - series: 'http_requests_total{service="checkout",instance="b",code="500"}'
        values: '0+30x6'

      - series: 'queue_depth{service="checkout",instance="a"}'
        values: '2+2x6'
      - series: 'queue_depth{service="checkout",instance="b"}'
        values: '1 1 2 2 3 3 4'

      - series: 'up{job="checkout",instance="a"}'
        values: '1x6'
      - series: 'up{job="checkout",instance="b"}'
        values: '1x6'

    promql_expr_test:
      - expr: 'sum by(service) (queue_depth)'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 13

      - expr: 'avg by(service) (queue_depth)'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 6.5

      - expr: 'sum by(service) (queue_depth > bool 5)'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 1

      - expr: 'sum by(service,instance) (rate(http_requests_total[2m]))'
        eval_time: 4m
        exp_samples:
          - labels: '{instance="a",service="checkout"}'
            value: 1
          - labels: '{instance="b",service="checkout"}'
            value: 2

      - expr: 'sum by(service) (rate(http_requests_total{code="500"}[2m]))'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0.75

      - expr: 'service:http_requests:rate2m'
        eval_time: 4m
        exp_samples:
          - labels: 'service:http_requests:rate2m{service="checkout"}'
            value: 3

      - expr: 'service:http_errors:ratio2m'
        eval_time: 4m
        exp_samples:
          - labels: 'service:http_errors:ratio2m{service="checkout"}'
            value: 0.25

    alert_rule_test:
      - eval_time: 2m
        alertname: CheckoutErrorRatioTooHigh
        exp_alerts: []

      - eval_time: 3m
        alertname: CheckoutErrorRatioTooHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "High 5xx ratio for checkout"
```

### 13.1. Cú pháp quan trọng

- `rule_files` ở **top-level** test file trỏ tới rules YAML.
- `evaluation_interval` ở top-level điều khiển cadence đánh giá, còn `tests[].interval` điều khiển khoảng cách input samples.
- `promql_expr_test` có `expr`, `eval_time` và `exp_samples` chứa cả `labels` lẫn `value`.
- `alert_rule_test` có `alertname`, `eval_time`, `exp_alerts` và labels/annotations dự kiến.
- `exp_alerts: []` nghĩa là **không mong đợi alert firing** ở mốc đó.
- `fuzzy_compare: true` chỉ cho phép sai số floating point **rất nhỏ**, không bỏ qua chênh lệch 3 so với 4.

### 13.2. Vì sao có `up` trong dữ liệu?

Hai `up` series giúp bổ sung test cho health/absent ở phần mở rộng. Chúng không làm thay đổi các phép tính RPS vì expression chỉ chọn `http_requests_total` hoặc `queue_depth`.

### 13.3. Cách chạy

Từ thư mục chứa cả hai file:

```bash
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
```

Đây là lệnh **hướng dẫn người học**, không phải một lab đã được worker thực thi. Nếu dùng binary cũ không hỗ trợ một field test mới, phải kiểm tra version/docs của chính promtool đó.

## 14. Tính tay đối chiếu từng expected value

Tại `t=4m`:

| Mục | Tính tay | Expected |
| --- | --- | ---: |
| Queue sum | `10+3` | 13 |
| Queue avg | `(10+3)/2` | 6,5 |
| Số queue vượt 5 | `1+0` | 1 |
| A HTTP rate | `45/60+15/60` | 1/s |
| B HTTP rate | `90/60+30/60` | 2/s |
| Tất cả HTTP | `1+2` | 3/s |
| HTTP 500 | `15/60+30/60` | 0,75/s |
| Error ratio | `0,75/3` | 0,25 |

Để giảm nguy cơ **hai lỗi triệt tiêu**, hãy assert **tốc độ từng instance**, **tốc độ HTTP 500**, **tổng HTTP** và **ratio**, không chỉ kết quả ratio. Một duplicate scrape làm cả tử/mẫu tăng gấp đôi có thể khiến tỷ lệ 25% vẫn trông hợp lý dù counts đều sai.

### 14.1. Metric name của aggregation khác recording rule

Biểu thức trực tiếp:

```promql
sum by(service) (rate(http_requests_total[2m]))
```

trả `{service="checkout"} 3` (không có metric name). Khi được lưu bởi recording rule:

```text
service:http_requests:rate2m{service="checkout"} 3
```

phải có metric name của recording rule. Nếu expected labels viết sai, promtool có thể báo mismatch dù giá trị đúng.

### 14.2. Đơn vị

`rate(http_requests_total[2m])` trả requests/s; giá trị `3` tương ứng 180 requests/minute. `service:http_errors:ratio2m` trả tỷ lệ không đơn vị; `0.25` tương đương 25%.

## 15. Tính tay timeline `for: 2m`

Vì test có `interval:1m` và rule group `interval:1m`:

| Eval time | Samples cho rate | Error ratio | Alert |
| --- | --- | ---: | --- |
| 0m | Mỗi series mới có một sample | Chưa có ratio | Inactive |
| 1m | Có t0, t1 | 0,25 | Bắt đầu Pending |
| 2m | Có đủ samples | 0,25 | Pending |
| 3m | Có đủ samples | 0,25 | Firing |
| 4m | Có đủ samples | 0,25 | Firing |
| 5m | Có đủ samples | 0,25 | Firing |

**Tại t=1m, counter bắt đầu từ 0 có thể khiến các `rate` absolute bị ngoại suy theo biên cửa sổ khác t=4m**. Tuy nhiên tất cả bốn counters cùng bắt đầu 0 và cùng cadence nên tử và mẫu tỷ lệ vẫn bằng 0,25. Đừng tự suy rằng `rate` ở t=1m đã đúng steady-state 3/s; sử dụng t=4m để xác minh các absolute rates.

### 15.1. Tại sao t=2m chưa firing?

Condition bắt đầu true ở t=1m. Tới t=2m mới trải qua một phút, chưa đạt `for: 2m`.

### 15.2. Tại sao t=3m firing?

Condition true liên tục từ t=1m đến t=3m, đủ hai phút. Expected alert có:

```yaml
exp_labels:
  service: checkout
  severity: warning
exp_annotations:
  summary: "High 5xx ratio for checkout"
```

### 15.3. `alert_rule_test` không trực tiếp khẳng định Pending

`exp_alerts: []` kiểm tra **firing alerts** vắng tại thời điểm đó. Nó không phủ định trạng thái Pending trong nội bộ rule engine. Nếu muốn kiểm tra thời gian chuyển trạng thái, assert cả mốc chưa firing và mốc đã firing.

## 16. Tạo một test thất bại có chủ đích

Trên **bản sao của file lab**, đổi một expected:

```yaml
- expr: 'service:http_requests:rate2m'
  eval_time: 4m
  exp_samples:
    - labels: 'service:http_requests:rate2m{service="checkout"}'
      value: 4  # SAI CÓ CHỦ ĐÍCH, đáp án đúng là 3
```

Chạy:

```bash
promtool test rules checkout.test.yml
```

Expected 4 khác actual 3 → **test phải báo fail**. Sửa về `3` và chạy lại. Negative-check này kiểm tra assertion được thực thi thật, không bị bỏ qua do nhầm tên key/test expression.

### 16.1. Ba loại thất bại

1. **Schema/parse:** YAML indentation, duration syntax, field bị đặt sai, test file/rules file không được tìm thấy.
2. **Expression evaluation:** PromQL không hợp lệ, vector matching cardinality lỗi, missing scalar/vector sample.
3. **Assertion mismatch:** Actual labels/value/alerts khác expected.

Phân biệt loại lỗi trước khi sửa. Đừng sửa đáp án cho bằng actual khi chưa hiểu tại sao.

## 17. Những sai lầm khiến kiểm thử “xanh” nhưng sai ý nghĩa

### 17.1. Copy actual vào expected

Nếu oracle được lấy từ chính câu query đang nghi ngờ, test không có kiểm chứng độc lập. Ghi phép tính tay và sample table **trước** khi chạy.

### 17.2. Chỉ assert một giá trị aggregate

Hai lỗi ở numerator/denominator có thể triệt tiêu. Thêm assertions ở level series, intermediate rate và aggregate.

### 17.3. Bỏ qua labels

Giá trị 3 với `service="checkout",instance="a"` không tương đương giá trị 3 với `service="checkout"`. Unit test phải kiểm tra chính xác vector sample labelsets.

### 17.4. Không tách input interval khỏi evaluation interval

Dữ liệu mỗi 1m nhưng rules evaluate mỗi 30s có thể tạo một timeline alert khác. Viết rõ `interval` của `input_series`, group interval và `eval_time`.

### 17.5. Nhầm số samples trong `a+bxN`

`0+45x6` có bảy samples, tới t=6m. Nếu chỉ tạo `0+45x2` rồi test t=6m, đây không còn steady-state input tới mốc ấy.

### 17.6. Nhầm metric name sau `sum`

Aggregation bỏ metric name. Recording rule cấp metric name mới. Expected labels phải phản ánh **chính expression đang test**.

### 17.7. Bỏ qua counter reset và ngoại suy

Lấy `last-first` chia thẳng cho `range length` đôi khi sai bởi boundaries, resets và missing samples. Ta sẽ tạo ca riêng để thấy sự khác biệt thay vì vô tình chọn một happy path che khuất bug.

### 17.8. Bật `fuzzy_compare` rồi bỏ qua sai lệch lớn

`fuzzy_compare` chỉ xử lý sai số floating point cực nhỏ, không chấp nhận nghiệp vụ sai. Nếu expected 0,25 nhưng actual 0,5, lỗi không thể “bỏ qua bằng fuzzy”.

## 18. Ca đối nghịch: tỷ lệ lỗi trung bình theo instance có thể sai

Trong bộ dữ liệu chuẩn, a và b đều có tỷ lệ lỗi 25%; trung bình hai tỷ lệ vẫn bằng 25%. Điều này dễ khiến người học suy ra quy tắc **sai** rằng luôn có thể `avg(error_ratio_per_instance)` để tính tỷ lệ lỗi cả service.

Tạo **một test case khác**, không sửa input của happy path:

- Instance a xử lý 1 request/s, 50% là lỗi.
- Instance b xử lý 9 requests/s, 0% lỗi.

### 18.1. Dữ liệu tối giản

```yaml
input_series:
  - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
    values: '0+30x6'
  - series: 'http_requests_total{service="checkout",instance="a",code="500"}'
    values: '0+30x6'
  - series: 'http_requests_total{service="checkout",instance="b",code="200"}'
    values: '0+540x6'
  - series: 'http_requests_total{service="checkout",instance="b",code="500"}'
    values: '0x6'
```

### 18.2. Tổng tỷ lệ đúng

Tốc độ lỗi: `30/60=0,5/s` (a), `0/s` (b).

Tổng tốc độ: `1+9=10/s`.

\[
\mathrm{ErrorRatio}_{\text{service}}=\frac{0.5+0}{1+9}=0.05=5\%.
\]

Biểu thức đúng:

```promql
sum by(service) (
  rate(http_requests_total{code="500"}[2m])
)
/
sum by(service) (
  rate(http_requests_total[2m])
)
```

### 18.3. Trung bình tỷ lệ mỗi instance là sai

A có 50% lỗi, B có 0%. Nếu tính:

\[
(50\%+0\%)/2=25\%
\]

thì vượt quá tỷ lệ tổng đúng `5%` tới 5 lần.

Một expression làm điều tương tự:

```promql
avg by(service) (
  sum by(service,instance) (
    rate(http_requests_total{code="500"}[2m])
  )
  /
  sum by(service,instance) (
    rate(http_requests_total[2m])
  )
)
```

Tại t=4m sẽ cho `0.25`, **không phải 0.05**.

### 18.4. Bài học

**Tỷ lệ service phải lấy tổng tử số chia tổng mẫu số**, không lấy trung bình unweighted của tỷ lệ các instances khi traffic khác nhau. Đây là một trong những regression tests quan trọng nhất đối với SLI/error budget.

## 19. Ca đối nghịch: missing sample không giống stale marker

Trong dữ liệu thật, một lần scrape có thể bị bỏ qua, một target có thể biến mất hoàn toàn hoặc một series có stale marker. Ta dùng hai series `up` để minh họa:

```yaml
# Đây là một tests[] item BỔ SUNG trong file promtool test YAML.
- name: missing-versus-stale
  interval: 1m
  input_series:
    - series: 'up{job="lab",instance="skip"}'
      values: '1 1 _ _ 1'
    - series: 'up{job="lab",instance="stale"}'
      values: '1 1 stale _ 1'

  promql_expr_test:
    - expr: 'up{job="lab",instance="skip"}'
      eval_time: 2m
      exp_samples:
        - labels: 'up{instance="skip",job="lab"}'
          value: 1

    - expr: 'absent(up{job="lab",instance="stale"})'
      eval_time: 2m
      exp_samples:
        - labels: '{instance="stale",job="lab"}'
          value: 1
```

**Chú ý:** đoạn này được thêm làm **một phần tử thứ hai của `tests:`** trong file test hợp lệ, không phải một top-level test file chỉ có dấu `-`. Không dùng bản test thật có duplicate `tests` keys.

### 19.1. Tính tay trường hợp `_`

`instance="skip"`:

| Time | Dữ liệu input | Instant query ở t=2m |
| --- | --- | --- |
| 0m | 1 | Có |
| 1m | 1 | Có |
| 2m | `_` (không có sample mới) | Có thể dùng sample t=1m trong lookback |
| 3m | `_` | Cũng có thể còn thấy sample cũ |
| 4m | 1 | Có sample mới |

Prometheus instant selector có thể lấy sample gần nhất **trong lookback window** (mặc định thường 5 phút) nếu không có stale marker. Vì thế `_` **không** mặc định biến series thành 0 hoặc lập tức xóa nó.

### 19.2. Tính tay trường hợp `stale`

`instance="stale"`:

- t=0m: 1.
- t=1m: 1.
- t=2m: explicit stale marker.
- t=3m: không có sample.
- t=4m: có sample 1 mới.

At t=2m, instant selector không thấy series active; `absent(...)` có kết quả 1. Khi sample t4m xuất hiện, series có thể trở lại.

### 19.3. Range selector và stale

Range vector functions thường bỏ qua stale markers như điểm dữ liệu, nhưng phạm vi samples và interpolation vẫn quyết định kết quả. Một `rate` cần ≥2 float samples hợp lệ; không được tự thay stale bằng số 0.

### 19.4. Tại sao test này quan trọng cho alerting?

Một biểu thức `up == 0` phản ánh scrape failed có sample 0. Một target bị xóa khỏi discovery có thể khiến `up` mất hẳn. `absent`/inventory check hữu ích khi biết trước target phải tồn tại, nhưng một alert dựa trên `absent` **cũng phụ thuộc rule evaluator còn chạy**.

## 20. Ca đối nghịch: counter reset và extrapolation

Chọn một counter nhỏ với một lần reset:

| Phút | 0m | 1m | 2m | 3m | 4m | 5m | 6m |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lab_reset_total` | 0 | 60 | 120 | 0 | 60 | 120 | 180 |

Viết input:

```yaml
- series: 'lab_reset_total{instance="a"}'
  values: '0 60 120 0 60 120 180'
```

### 20.1. Vì sao không tính hiệu cuối-trước đơn giản?

Tại t=4m, `lab_reset_total[3m]` chọn samples trong `(1m,4m]`, tức:

```text
t=2m: 120
t=3m:   0   <-- reset
t=4m:  60
```

Lấy `60-120=-60` rồi kết luận counter rate âm là sai. Prometheus nhận ra một lần giảm và điều chỉnh reset.

### 20.2. Hàm resets

```promql
resets(lab_reset_total[3m])
```

Tại t=4m, **expected = 1** vì có một lần giảm `120 → 0` trong samples đã chọn.

### 20.3. Increase có thể ngoại suy, không nhất thiết là số nguyên observed

Với dữ liệu trên:

1. Chênh lệch từ sample đầu 120 đến sample cuối 60 là `-60`.
2. Bù một counter reset bằng giá trị trước reset 120 → corrected delta `60` trong khoảng sampled span `2m`.
3. Biên trái của range `(1m,4m]` cách first sample t2m **1 phút**, nằm trong ngưỡng ngoại suy thông thường.
4. Prometheus ước lượng increase cho toàn cửa sổ 3 phút: `60 × (3/2)=90`.

```promql
increase(lab_reset_total[3m])
```

Ở t=4m, với cách ngoại suy chuẩn và dữ liệu được tạo đều, expected `90`. Nó **không** phải đơn thuần 60 đã quan sát giữa t2 và t4; increase được extrapolate cho toàn range.

### 20.4. Rate và irate cho kết quả khác nhau

```promql
rate(lab_reset_total[3m])
```

Tại t=4m:

\[
90 / 180 = 0.5\ \text{per second}.
\]

```promql
irate(lab_reset_total[3m])
```

`irate` chỉ dùng **hai samples cuối** (t3=0, t4=60) nên:

\[
60/60=1\ \text{per second}.
\]

Đây là hai phép toán có semantics khác nhau, không phải một trong hai “tính sai”. Với alerts và recording rules quan tâm xu hướng dài hạn, `rate` thường phù hợp hơn `irate`.

### 20.5. Đừng định nghĩa kỳ vọng từ last-first raw counter

Một test chỉ chứa counters không reset có thể cho kết quả đúng dù rule sai cách aggregate trước rate. Thêm một ca reset để đảm bảo query là `sum(rate(...))`, không phải `rate(sum(...))` theo dữ liệu có nhiều instances.

### 20.6. Giới hạn diễn giải

Sau counter reset, events xảy ra trước reset nhưng sau lần scrape gần nhất có thể không được quan sát. `rate` điều chỉnh reset dựa trên samples, không thể tái tạo một cách thần kỳ số events không từng được expose.

## 21. Ca classic histogram: tính tay quantile bằng ba buckets

Một classic histogram cho thời gian xử lý request có **cumulative buckets**:

```text
http_request_duration_seconds_bucket{service="checkout",le="0.1"}
http_request_duration_seconds_bucket{service="checkout",le="0.5"}
http_request_duration_seconds_bucket{service="checkout",le="+Inf"}
```

Tạo dữ liệu mỗi 1 phút:

```yaml
input_series:
  - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.1"}'
    values: '0+12x6'
  - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.5"}'
    values: '0+24x6'
  - series: 'http_request_duration_seconds_bucket{service="checkout",le="+Inf"}'
    values: '0+30x6'
```

### 21.1. Ý nghĩa cumulative buckets

Trong mỗi phút:

- Có `12` requests với duration ≤0,1s.
- Có `24` requests với duration ≤0,5s **bao gồm cả 12 requests dưới 0,1s**.
- Tổng requests là `30` qua `+Inf` bucket.

Số requests trong khoảng `(0.1,0.5]` là `24-12=12`, không phải 24 cộng với 12.

### 21.2. Tính rate ở t=4m

```promql
sum by(service,le) (
  rate(http_request_duration_seconds_bucket[2m])
)
```

Với samples tăng đều:

| le | Tăng mỗi phút | Rate |
| --- | ---: | ---: |
| 0.1 | 12 | 0,2/s |
| 0.5 | 24 | 0,4/s |
| +Inf | 30 | 0,5/s |

### 21.3. Tính p50 bằng tay

Tổng phân phối = `0,5/s`.

Percentile 50% tương ứng số đếm tích lũy:

\[
0.5 \times 0.5=0.25\ \text{requests/s}.
\]

Bucket đầu `le=0.1` có 0,2/s, chưa đạt 0,25/s. Bucket thứ hai `le=0.5` có 0,4/s, nên percentile nằm trong `(0.1,0.5]`.

Nội suy tuyến tính:

\[
0.1+\frac{0.25-0.2}{0.4-0.2}\times(0.5-0.1)
=0.1+0.25\times0.4
=0.2\ \text{giây}.
\]

### 21.4. Query histogram_quantile

```promql
histogram_quantile(
  0.5,
  sum by(service,le) (
    rate(http_request_duration_seconds_bucket[2m])
  )
)
```

Expected tại t=4m:

```text
{service="checkout"} 0.2
```

Đây là **ước lượng quantile từ buckets**, không chứng minh median thực của raw request durations bằng đúng 0,2s. Histogram quantile nội suy theo giả định trong bucket; nó không nhìn raw observations.

### 21.5. Hai lỗi phổ biến khi tự tạo histogram inputs

1. Bucket counts **phải tích lũy không giảm theo `le`** (với cùng timestamp/labels). Ví dụ 0.1=20, 0.5=10 là invalid histogram semantics.
2. `le="+Inf"` phải có để xác định tổng observations theo classic histogram. Nếu thiếu, query có thể trả NaN/warnings hoặc kết quả không đủ ý nghĩa.

### 21.6. Đừng mất nhãn `le` khi tổng hợp

```promql
sum by(service) (
  rate(http_request_duration_seconds_bucket[2m])
)
```

làm mất `le` trước `histogram_quantile`, phá semantics classic histogram. Cần `sum by(service,le)` để vẫn biết giới hạn mỗi bucket.

### 21.7. Native histogram là bài kiểm thử khác

Native histogram samples có cấu trúc riêng, không phải loạt classic `_bucket{le=...}`. `promtool` có notation native histogram, nhưng không nên trộn vào ca ba buckets cơ bản nếu mục tiêu là tính p50 bằng tay. Học đủ classic case rồi mới mở rộng.

## 22. Vector matching: cùng giá trị nhưng khác labelset có thể cho vector rỗng

Ta có:

```text
http_requests_total{service="checkout",instance="a",code="200"}
http_requests_total{service="checkout",instance="a",code="500"}
http_requests_total{service="checkout",instance="b",code="200"}
http_requests_total{service="checkout",instance="b",code="500"}
```

và:

```text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 1
```

### 22.1. Sai khi tưởng mọi labels tự match

```promql
rate(http_requests_total[2m]) * up{job="checkout"}
```

Hai phía có labels khác nhau: bên trái có `service,instance,code`, bên phải có `job,instance`. Mặc định vector-vector arithmetic dùng matching toàn bộ tập nhãn không kể metric name, nên không có cặp phù hợp và có thể trả vector rỗng.

### 22.2. Chọn đúng key và cardinality

Một `up` series cho mỗi instance, nhưng **hai HTTP code series** mỗi instance. Đây là many-to-one matching:

```promql
rate(http_requests_total[2m])
* on(instance) group_left(job)
  up{job="checkout"}
```

- `on(instance)`: match theo nhãn instance.
- `group_left(job)`: cho phép nhiều series bên trái ứng với một bên phải, mang thêm nhãn `job` từ phía phải.
- `up` có value 1 cho a/b nên không làm đổi tốc độ.
- Nếu b có `up=0`, tốc độ của b bị nhân thành 0 **nhưng không tự xóa history**. Đây là một phép toán đúng công thức, không nhất thiết là cách thiết kế SLI tốt (một target down có thể vẫn có samples cũ).

### 22.3. Tính tay sau join

```promql
sum by(service) (
  rate(http_requests_total[2m])
  * on(instance) group_left(job)
    up{job="checkout"}
)
```

Tại t=4m:

\[
(0.75+0.25)\times1 + (1.5+0.5)\times1 = 3.
\]

Kết quả `{service="checkout"} 3`.

### 22.4. Rủi ro many-to-many

Nếu bên phải có hai `up` series với cùng `instance` nhưng khác jobs, `on(instance)` có thể làm RHS không còn unique; `group_left` sẽ gặp duplicate matching/ambiguous cardinality. Khi tạo data test, **tạo cố ý một RHS duplicate instance** để bắt lỗi thay vì lẳng lặng loại một series.

### 22.5. Không dùng group_left chỉ để “làm cho query chạy”

Phải xác định quan hệ logic: nhiều series code-status của một instance match đúng một target-health series. Nếu join key là `instance` nhưng hai clusters dùng cùng hostname, cần thêm `cluster`/namespace để không ghép nhầm.

## 23. Cửa sổ offset, at và start_timestamp

### 23.1. Lấy Gauge của một phút trước

Ở t=4m:

```promql
sum by(service) (
  queue_depth{service="checkout"} offset 1m
)
```

Đọc các giá trị tại t=3m:

- A = 8.
- B = 2.
- Tổng = 10.

**Không** dùng các giá trị tại t=4m (13) khi biểu thức có `offset 1m`. Test này phát hiện lỗi “quên offset” rất rõ vì expected 10 khác current 13.

### 23.2. Timestamp của time() trong promtool

Mặc định test không đặt `start_timestamp` thì base time là Unix epoch 0. Tại `eval_time: 4m`:

```promql
time()
```

giá trị là `240` (giây kể từ epoch), không phải số 4.

### 23.3. start_timestamp tùy chọn

Các Prometheus versions gần đây hỗ trợ:

```yaml
tests:
  - name: custom-start-time
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'queue_depth{instance="a"}'
        values: '2 4 6'
    promql_expr_test:
      - expr: 'queue_depth{instance="a"}'
        eval_time: 2m
        exp_samples:
          - labels: 'queue_depth{instance="a"}'
            value: 6
```

`eval_time` vẫn là **offset tương đối** so với `start_timestamp`, không phải absolute timestamp. Các hàm `time()`/day-of-week có thể phụ thuộc base time; nếu test loại đó, phải nêu rõ start.

## 24. Zero denominator: dữ liệu không có không nhất thiết bằng 0%

Một câu hỏi quan trọng: Nếu cả service không có request nào thì error ratio là bao nhiêu?

### 24.1. Counter rates đều bằng 0

Giả sử:

```yaml
input_series:
  - series: 'http_requests_total{service="checkout",code="200"}'
    values: '0x6'
  - series: 'http_requests_total{service="checkout",code="500"}'
    values: '0x6'
```

Ở t=4m: tử số = 0, mẫu số = 0.

Trong toán học và IEEE floating-point, `0/0` là **NaN**, không phải 0%. PromQL có semantics floating point nên không được tự viết expected 0 cho một tỷ lệ không xác định.

### 24.2. Thiếu cả metric family

Nếu không có series phù hợp, một phép `sum by(service)` có thể không có output vector; phép chia có thể trả **vector rỗng** thay vì NaN sample. Đó là hai trường hợp khác nhau:

- Có numerator/denominator samples nhưng denominator = 0.
- Không có samples/series để tạo numerator hoặc denominator.

### 24.3. Không dùng clamp_min để che mọi trường hợp

```promql
sum(rate(http_requests_total{code="500"}[2m]))
/
clamp_min(sum(rate(http_requests_total[2m])), 0.001)
```

Có thể cho một giá trị số khi mẫu số gần 0, nhưng điều đó là **quyết định nghiệp vụ**, không làm undefined trở thành một tỷ lệ thật. Với SLI, có thể cần thiết kế riêng “no traffic”, missing instrumentation và low-traffic error budget policies.

### 24.4. Unit tests cần một case “không xác định”

Nếu query production cần hiển thị `No Data` hoặc bỏ qua low-traffic window, hãy viết test riêng cho chính semantics đó. Đừng copy default 0/100% một cách máy móc.

## 25. Thêm một service để bắt lỗi gom nhóm sai

Bộ dữ liệu chuẩn chỉ có `service="checkout"`. Một query quên `by(service)` có thể vẫn trả value 3, khiến sai lầm không lộ.

Thêm hai series của `service="inventory"`:

```yaml
input_series:
  - series: 'http_requests_total{service="inventory",instance="c",code="200"}'
    values: '0+60x6'
  - series: 'http_requests_total{service="inventory",instance="c",code="500"}'
    values: '0x6'
```

Tại t=4m:

- Checkout: `3/s`.
- Inventory: `1/s`.
- Tổng toàn hệ thống: `4/s`.

### 25.1. Query có grouping

```promql
sum by(service) (
  rate(http_requests_total[2m])
)
```

Kỳ vọng **hai samples**:

```text
{service="checkout"} 3
{service="inventory"} 1
```

### 25.2. Query bỏ grouping

```promql
sum(rate(http_requests_total[2m]))
```

Kết quả `{} 4`. Nếu mục tiêu là recording metric per-service, kết quả này **sai labels và sai intent** dù total system RPS=4 có thể là một giá trị hữu ích ở chỗ khác.

### 25.3. Scope của unit-test cases

Để không phá expected `3` của bài đầu, thêm Inventory trong **test group độc lập** hoặc đổi expected của nhóm test tương ứng. Mỗi `tests[]` item trong promtool là một scenario riêng; đừng trộn data của các scenario rồi quên cập nhật oracle.

## 26. Kiểm thử empty vector và nhãn không tồn tại

### 26.1. Bộ lọc không khớp

```promql
queue_depth{service="billing"}
```

Bộ dữ liệu chuẩn không có billing nên expected là **empty vector**, không phải một sample có value 0.

Trong `promql_expr_test`:

```yaml
- expr: 'queue_depth{service="billing"}'
  eval_time: 4m
  exp_samples: []
```

### 26.2. absent tạo vector 1 khi series thiếu

```promql
absent(queue_depth{service="billing"})
```

Với equality label matcher, có thể trả một sample mang `{service="billing"}` và value 1.

Unit test:

```yaml
- expr: 'absent(queue_depth{service="billing"})'
  eval_time: 4m
  exp_samples:
    - labels: '{service="billing"}'
      value: 1
```

### 26.3. Biểu thức Boolean không tự tạo series mất

```promql
queue_depth{service="billing"} > bool 5
```

Vì không có input vector, output vẫn **empty**, không sinh `{service="billing"} 0`.

### 26.4. Kiểm tra cả hai phía

Nếu một dashboard muốn phân biệt “không có data” với “value thấp hơn threshold”, các unit tests `empty` và `bool=0` sẽ bắt được sự khác biệt.

## 27. Một nhóm test riêng cho classic histogram

Đưa item sau vào `tests:` của file lab để kiểm tra quantile độc lập:

```yaml
- name: classic-histogram-p50
  interval: 1m
  input_series:
    - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.1"}'
      values: '0+12x6'
    - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.5"}'
      values: '0+24x6'
    - series: 'http_request_duration_seconds_bucket{service="checkout",le="+Inf"}'
      values: '0+30x6'

  promql_expr_test:
    - expr: |
        histogram_quantile(
          0.5,
          sum by(service,le) (
            rate(http_request_duration_seconds_bucket[2m])
          )
        )
      eval_time: 4m
      exp_samples:
        - labels: '{service="checkout"}'
          value: 0.2
```

Nội suy đã tính `0,2s` ở mục 21. Tên test `classic-histogram-p50` làm rõ đây là **tính quantile từ classic histogram bucket family**, không dùng native histogram format.

Với floating point, `fuzzy_compare: true` ở file test top-level hỗ trợ chênh lệch bit-level nhỏ. Nếu actual khác xa 0,2, trước hết kiểm tra bucket cumulative input, `le` grouping và expression, không tăng tolerance không giới hạn.

## 28. Kiểm thử thứ tự rule groups, không nhầm với cơ chế scheduling production

Trong file `checkout.rules.yml`, hai recording rules và alert nằm **cùng một group** nên thứ tự các rules là rõ ràng. Nhưng giả sử team tách chúng thành hai groups:

```yaml
groups:
  - name: checkout-producer
    interval: 1m
    rules:
      - record: service:http_requests:rate2m
        expr: |
          sum by(service) (
            rate(http_requests_total[2m])
          )
      - record: service:http_errors:ratio2m
        expr: |
          sum by(service) (
            rate(http_requests_total{code="500"}[2m])
          )
          /
          sum by(service) (
            rate(http_requests_total[2m])
          )

  - name: checkout-consumer
    interval: 1m
    rules:
      - alert: CheckoutErrorRatioTooHigh
        expr: service:http_errors:ratio2m > 0.20
        for: 2m
        labels:
          severity: warning
```

Ở đây có phụ thuộc **consumer cần producer đã ghi sample**. Trong unit test Prometheus hỗ trợ:

```yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m

group_eval_order:
  - checkout-producer
  - checkout-consumer

tests:
  - name: ordered-groups
    interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout",code="200"}'
        values: '0+45x6'
      - series: 'http_requests_total{service="checkout",code="500"}'
        values: '0+15x6'
    promql_expr_test:
      - expr: 'service:http_errors:ratio2m'
        eval_time: 4m
        exp_samples:
          - labels: 'service:http_errors:ratio2m{service="checkout"}'
            value: 0.25
```

**Cảnh báo quan trọng:** `group_eval_order` chỉ ấn định thứ tự group **trong unit test** cho những group được liệt kê; nó **không** phải một option đảm bảo scheduler của Prometheus production sẽ chạy groups tương ứng theo thứ tự đó.

### 28.1. Thiết kế tránh race cross-group

- Nếu producer/consumer có quan hệ chặt, cân nhắc để chúng trong **cùng group** với producer đứng trước.
- Nếu cần tách groups, thiết kế latency/evaluation/offset hoặc chia API boundaries phù hợp, thay vì giả định order ngầm.
- Một unit test có `group_eval_order` PASS có thể chứng minh **logic khi dữ liệu upstream có sẵn**; nó không chứng minh production không có scheduling race.
- Nếu group chạy trên **Prometheus replicas khác nhau**, còn có delay remote write/query/federation bổ sung.

### 28.2. Kết quả kiểm thử luôn gắn với giả định

Trong trường hợp dùng `group_eval_order`, mô tả rõ "producer đã chạy trước consumer ở cùng evaluation time". Nếu cấu hình production khác, đó là một **giả định cần tích hợp test** hoặc thay kiến trúc.

## 29. Chiến lược thêm test theo từng tầng, tránh dữ liệu to ngay từ đầu

### 29.1. Tầng 1 — Arithmetic tối giản

Một metric Gauge, hai series và một timestamp:

```text
queue_depth{instance="a",service="checkout"} 10
queue_depth{instance="b",service="checkout"} 3
```

Assert `sum=13`, `avg=6.5`, `max=10`.

### 29.2. Tầng 2 — Counter đều theo thời gian

Một Counter tăng 60/min trong bảy phút; assert `rate[2m]=1/s` tại t=4m. Đây là bước đầu học duration/range/extrapolation.

### 29.3. Tầng 3 — Labels và aggregation

Hai instances × hai HTTP codes; assert group-by/service và ratio. Dữ liệu có thể có một service thứ hai để bắt lỗi gom nhóm.

### 29.4. Tầng 4 — Alert state

Thêm `for`, test hai mốc pending/firing, rồi thử một phút condition false làm reset trạng thái Pending.

### 29.5. Tầng 5 — Edge cases

Missing, stale, reset, labels collision, no traffic, zero denominator, histogram buckets và native histogram compatibility.

### 29.6. Tầng 6 — Integration

Dùng Prometheus/Collector/exporter thật trong staging để kiểm tra scrape, endpoints, access, relabeling, remote storage và delivery. Không xem `promtool test rules` PASS là toàn bộ pipeline production đã đúng.

## 30. Bài thực hành alert condition bị ngắt giữa khoảng for

Giả sử rule:

```yaml
- alert: QueueTooDeep
  expr: queue_depth{service="checkout"} > 5
  for: 2m
```

Dùng một series Gauge với giá trị:

```yaml
- series: 'queue_depth{service="checkout",instance="a"}'
  values: '0 6 6 2 6 6 6 6'
```

Evaluation interval 1m. Timeline:

| Time | Gauge | Condition >5 | Alert |
| --- | ---: | --- | --- |
| 0m | 0 | false | Inactive |
| 1m | 6 | true | Pending |
| 2m | 6 | true | Pending |
| 3m | 2 | false | Pending bị reset / Inactive |
| 4m | 6 | true | Pending mới |
| 5m | 6 | true | Pending |
| 6m | 6 | true | Firing |
| 7m | 6 | true | Firing |

### 30.1. Vì sao phép thử này có giá trị?

Nếu bạn chỉ tạo dữ liệu condition luôn true từ t=1m, một alert sai implementation có thể tình cờ firing đúng t3m. Thêm mốc condition false tại t3m khiến test phát hiện logic `for` không duy trì liên tục.

### 30.2. Những gì phải assert

- Không có firing alert tại t=2m.
- Không có firing alert tại t=3m (sau khi condition false).
- Không có firing alert tại t=5m.
- Có firing alert tại t=6m.

Để kiểm tra bằng `promtool`, thêm rule vào file rules phù hợp và một test group riêng với input series trên; không trộn với queue series của happy path vốn có hai instances.

### 30.3. `for` khác `keep_firing_for`

`for` yêu cầu condition duy trì true trước khi firing. `keep_firing_for` (nếu được cấu hình ở Prometheus version hỗ trợ) giữ một alert firing thêm một thời gian khi condition không còn true để giảm flapping. Đó là **một semantics khác**, cần unit test riêng và không có trong rule mẫu `QueueTooDeep` này.

## 31. Runbook khi promtool test rules báo FAIL

### Bước 1 — Đọc đúng lớp lỗi

| Dạng báo lỗi | Cần xem trước | Tránh làm |
| --- | --- | --- |
| Không tìm thấy test/rule file | Working directory, `rule_files` path | Tạo duplicate rules trong folder khác |
| YAML parser error | Indent, quotes, `tests`/`input_series` nesting | Bỏ qua bằng YAML lỏng |
| PromQL parse error | Tên hàm, vector matching, duration syntax | Thay bằng query hằng số để PASS |
| “Expected samples ... got ...” | Nhãn + giá trị + eval_time | Sửa oracle thành actual không kiểm tra |
| Alert firing không đúng mốc | `for`, input slots, evaluation interval | Chỉ thêm `for` tùy tiện |
| Empty result thay vì số 0 | Missing/stale, selector/labels | Tự `or vector(0)` che lỗi |
| Có nhiều series thay vì một | Thiếu `by(service)`, extra label | Xóa labels identity trước khi hiểu |
| Float sai một chút | Extrapolation, reset, finite precision | Tăng tolerance quá mức |
| Lỗi chỉ trên một promtool version | Metric names, feature flag, test schema | Kết luận engine production sai |

### Bước 2 — Kiểm tra timestamp của từng sample

Vẽ bảng:

```text
interval=1m
input: 0+45x6
t=0 0
t=1 45
t=2 90
t=3 135
t=4 180
t=5 225
t=6 270
```

Sau đó xác định range selector tại `eval_time` có những timestamps nào; nhớ left-open/right-closed.

### Bước 3 — Tính lại một expression trung gian

Nếu ratio sai, tách:

```promql
sum by(service)(rate(http_requests_total[2m]))
```

và:

```promql
sum by(service)(rate(http_requests_total{code="500"}[2m]))
```

Đối chiếu từng instance/counter trước khi phép chia. Tránh debug một expression dài có joins, histogram, alerts và offsets cùng lúc.

### Bước 4 — Xem raw labels

`count by(service,instance,code)` giúp biết có bao nhiêu series cho mỗi group. Nếu metric name/labels khác, xem recording rule và `by/without/on/group_left`.

### Bước 5 — Xác minh metric type

- Counter → `rate/increase/resets`.
- Gauge → `sum/avg/min/max`, `avg_over_time`, `delta` theo nhu cầu.
- Classic histogram → `_bucket{le=...}`, giữ `le` khi aggregate.
- Native histogram → data type riêng; không tự dùng classic bucket tests làm oracle.

### Bước 6 — Kiểm tra thời gian alert

Vẽ trạng thái Inactive → Pending → Firing theo mỗi evaluation. Test case không firing nhưng Pending là hợp lệ nếu `for` chưa đủ. Thử một lần condition false để xác minh reset.

### Bước 7 — Sửa và chạy lại

```bash
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
```

Lưu lại nguyên nhân, test case và phép tính tay tương ứng. Nếu sửa expression, đừng bỏ test cũ chỉ vì nay nó fail; xác định semantics mới có chủ đích.

## 32. Kiểm thử gì trước khi đưa rule vào CI?

### 32.1. Phân biệt ba lệnh/loại kiểm tra

| Kiểm tra | Làm gì? | Không làm gì? |
| --- | --- | --- |
| `promtool check rules` | Parse/validate cấu trúc rules | Không chứng minh expressions trả đúng data |
| `promtool test rules` | Evaluate rules/PromQL trên synthetic input, so expected | Không scrape Kubernetes/HTTP exporter thật |
| Staging/integration | Chạy target discovery/scrape/rules/Alertmanager thật | Chưa chứng minh mọi sự cố production đã được mô phỏng |

### 32.2. Pipeline CI gợi ý

Trong CI, dùng **promtool version được quản lý**, nhất quán với Prometheus target version. Ví dụ script shell:

```bash
set -eu

promtool --version
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
```

CI fail khi một lệnh trả non-zero; không thêm `|| true` khiến test fail vẫn được merge.

### 32.3. Vì sao pin version?

PromQL features, experimental functions, native histogram notation và test schema có thể thay theo Prometheus versions. Test PASS ở promtool phiên bản mới không tự chứng minh rule được parse/evaluate tương tự trong Prometheus binary đang chạy bản cũ.

### 32.4. Chỉ thay test cùng với rule theo review

Khi sửa recording rule expression, review cả:

- Expected values và hand calculations.
- Expected metric labels/name.
- Dependent alert thresholds.
- Grafana panels/recording rules khác dùng output metric.
- Dữ liệu migration và `evaluation_interval`.

Nếu expected đổi, nêu lý do nghiệp vụ, không chỉ viết “cập nhật snapshots”.

### 32.5. Test càng nhỏ càng hữu ích khi có lỗi

Một test group có 8 input series, 7 timestamps và 7 assertions dễ debug hơn một test group có 1.000 time series và hàng trăm labels. Khi case cần phức tạp, tách theo invariant rõ và giữ bảng oracle kèm comment.

## 33. Checklist phân loại lỗi khi một query trả số sai

1. **Input có đúng metric family không?** `http_requests_total` hay `http_requests_created`, histogram `_count`?
2. **Loại metric đúng không?** Counter hay Gauge?
3. **Tập labels đúng chưa?** `service,instance,code` có thiếu/bị drop không?
4. **Có hơn một source mô tả cùng workload?** Duplicate scrape/HA/external copy?
5. **Time series có sample tại `eval_time` không?** Range/lookback/stale?
6. **Range selector chọn những samples nào?** Left-open boundary đã xét?
7. **Counter có reset không?** Dùng rate trước sum?
8. **Biểu thức cần scalar, instant vector hay range vector?**
9. **`sum by/without` có giữ đúng group labels?**
10. **Binary vector matching có one-to-one hay many-to-one?** `on/ignoring/group_left/right` đúng?
11. **Có samples absent hay sample 0?** Hai thứ khác nhau.
12. **Tỷ lệ cần weighted tổng hay trung bình tỷ lệ?**
13. **Histogram buckets có cumulative và le=+Inf đầy đủ không?**
14. **Expected value được tính bằng tay, không copy từ actual?**
15. **Unit test có kiểm tra cả value và labels?**
16. **Alert `for` có đủ evaluation steps, có lần false reset?**
17. **promtool version khớp runtime Prometheus?**
18. **Integration sau unit test có kiểm tra scrape, rules, notification path?**

## 34. Bài tập kiểm tra hiểu biết — có đáp án và phép tính

Các câu dưới đây dùng **bộ dữ liệu chuẩn ở mục 3**, trừ khi nêu rõ input khác. Mục đích là người học tự ghi đáp án trước, rồi mới xem lời giải.

### Bài 1 — Giải mã expanding notation

`values: '0+45x6'` và `interval: 1m` tạo bao nhiêu samples?

*Đáp án:* 7 samples tại phút 0–6, lần lượt 0,45,90,135,180,225,270. Ký hiệu `x6` chỉ 6 bước sau giá trị đầu.

### Bài 2 — Counter raw value

Tại t=4m, tổng bốn HTTP counters bằng bao nhiêu?

*Đáp án:* `180+60+360+120=720` cumulative requests kể từ thời điểm khởi đầu. Không nhầm 720 với requests/s.

### Bài 3 — Tổng HTTP rate của a

Tại t=4m, tốc độ HTTP của instance a?

*Đáp án:* `(45+15)/60=1` request/s.

### Bài 4 — Tổng HTTP rate của b

Tại t=4m, tốc độ HTTP của instance b?

*Đáp án:* `(90+30)/60=2` requests/s.

### Bài 5 — Tổng checkout rate

`sum by(service)(rate(http_requests_total[2m]))` tại t=4m?

*Đáp án:* `1+2=3` requests/s, output labelset `{service="checkout"}`.

### Bài 6 — Error rate

`sum by(service)(rate(http_requests_total{code="500"}[2m]))` tại t=4m?

*Đáp án:* `15/60+30/60=0,75` requests/s.

### Bài 7 — Error ratio

Lấy 5xx rate chia all rate bằng bao nhiêu?

*Đáp án:* `0,75/3=0,25=25%`.

### Bài 8 — Gauge sum

`sum by(service)(queue_depth)` tại t=4m?

*Đáp án:* A=10, B=3 → `13`.

### Bài 9 — Gauge avg

`avg by(service)(queue_depth)` tại t=4m?

*Đáp án:* `(10+3)/2=6,5`.

### Bài 10 — Gauge max/min

`max` và `min` theo service tại t=4m?

*Đáp án:* Max `10`, min `3`.

### Bài 11 — Count by service

`count by(service)(queue_depth)` tại t=4m?

*Đáp án:* `2` series đang có, không phải queue length 13.

### Bài 12 — So sánh không có bool

`queue_depth > 5` tại t=4m có bao nhiêu samples?

*Đáp án:* Chỉ instance a, value `10`. Instance b bị loại; không có sample 0 cho b.

### Bài 13 — So sánh có bool

`queue_depth > bool 5` tại t=4m?

*Đáp án:* Hai samples với values `1` cho a, `0` cho b.

### Bài 14 — Vì sao count(bool) không là số vượt ngưỡng?

`count(queue_depth > bool 5)` tại t=4m bằng bao nhiêu?

*Đáp án:* `2` vì `count` đếm hai samples hiện diện. Muốn số vượt ngưỡng, dùng `sum(queue_depth > bool 5)` → 1.

### Bài 15 — Nhãn sau sum

Biểu thức `sum by(service)(queue_depth)` còn metric name `queue_depth` không?

*Đáp án:* Không. Output sample là `{service="checkout"}` với value 13.

### Bài 16 — Nhãn sau recording rule

Recording `service:http_requests:rate2m` trả tên metric nào?

*Đáp án:* `service:http_requests:rate2m{service="checkout"}`, value 3 ở t=4m. Recording rule đặt tên mới.

### Bài 17 — Range vector ở t=4m

`http_requests_total[2m]` bao gồm samples vào phút nào nếu interval 1m?

*Đáp án:* t=3m và t=4m; t=2m nằm ngay biên trái mở nên không được chọn.

### Bài 18 — Cách đổi đơn vị

Nếu `rate` là 3 requests/s thì trong một phút là bao nhiêu requests theo tốc độ không đổi?

*Đáp án:* `3×60=180` requests/min. Đó là suy từ rate, không phải giá trị raw counter.

### Bài 19 — Alert pending/firing

Một alert `for: 2m` bắt đầu condition true ở t=1m, mỗi phút evaluate, không bị ngắt. Khi nào firing?

*Đáp án:* Tại t=3m. Tại t=2m mới trôi qua 1 phút.

### Bài 20 — Condition bị ngắt

Nếu condition true ở t1,t2, false t3, true t4,t5,t6, `for:2m` firing khi nào?

*Đáp án:* t=6m. False ở t3 làm lần Pending ban đầu bị reset.

### Bài 21 — Missing sample

Một series có `1 1 _ _ 1`, query instant tại t=2m có nhất thiết rỗng không?

*Đáp án:* Không. Có thể dùng sample t=1m trong lookback khi không có stale marker.

### Bài 22 — Stale marker

Một series có `1 1 stale _ 1`, query instant tại t=2m?

*Đáp án:* Series không được xem là còn active tại stale marker; `absent` với equality matchers tương ứng có thể trả 1.

### Bài 23 — Counter reset

`lab_reset_total` lần lượt 0,60,120,0,60,120,180. `resets(lab_reset_total[3m])` ở t=4m bằng bao nhiêu?

*Đáp án:* `1`, vì cửa sổ chứa t2=120,t3=0,t4=60 và một lần giảm.

### Bài 24 — Increase có extrapolation

Với bộ reset ở bài 23, vì sao `increase(lab_reset_total[3m])` tại t4m có thể là 90 thay vì 60?

*Đáp án:* Corrected delta trên sampled span 2m là 60; Prometheus ngoại suy thêm 1m ở biên trái cửa sổ 3m → `60×1,5=90` theo thuật toán rate/increase chuẩn.

### Bài 25 — irate khác rate

Tại t4m bộ reset, `irate` dùng hai samples cuối t3=0,t4=60 → bao nhiêu?

*Đáp án:* `60/60=1/s`. `rate[3m]` đã điều chỉnh/reset/extrapolation cả range nên cho `90/180=0,5/s`.

### Bài 26 — Error ratio weighted

A có 1 RPS/50% errors; B có 9 RPS/0% errors. Tỷ lệ toàn service?

*Đáp án:* `0,5/10=5%`. Trung bình tỷ lệ 25% là không đúng trọng số traffic.

### Bài 27 — Classic histogram

Rate buckets `le=0.1:0,2/s`, `le=0.5:0,4/s`, `le=+Inf:0,5/s`. p50 nội suy?

*Đáp án:* 0,25/s nằm trong bucket (0,1,0,5]; `0,1 + ((0,25−0,2)/(0,4−0,2))×0,4 = 0,2s`.

### Bài 28 — Missing le

Nếu làm `sum by(service)(rate(metric_bucket[2m]))` trước `histogram_quantile`, thiếu nhãn nào?

*Đáp án:* `le`, cần `sum by(service,le)` cho classic buckets.

### Bài 29 — Offset

`sum by(service)(queue_depth offset 1m)` ở t4m?

*Đáp án:* Đọc t3m: a=8, b=2 → tổng `10`.

### Bài 30 — start_timestamp/time

Không chỉ định `start_timestamp`, `eval_time: 4m`, `time()` cho kết quả gì?

*Đáp án:* `240` Unix seconds (mặc định base 0), không phải 4.

### Bài 31 — Empty vector

`queue_depth{service="billing"}` khi input chỉ có checkout?

*Đáp án:* Empty vector, không phải sample giá trị 0.

### Bài 32 — absent

`absent(queue_depth{service="billing"})` có thể trả gì?

*Đáp án:* Sample value 1 với label `service="billing"` suy từ equality matcher, khi không có input series matching.

### Bài 33 — Zero denominator

Cả success rate và error rate đều 0, biểu thức ratio `0/0` là bao nhiêu?

*Đáp án:* NaN, không tự bằng 0%. Nếu không có series, output có thể là vector rỗng; phải phân biệt.

### Bài 34 — Thêm một service

Checkout 3 RPS và inventory 1 RPS. `sum(rate(...))` toàn hệ thống?

*Đáp án:* 4 RPS không có nhãn `service`. `sum by(service)` phải cho hai samples: checkout 3, inventory 1.

### Bài 35 — Cross-group evaluation

`group_eval_order` trong test file có bảo đảm Prometheus production luôn đánh giá producer trước consumer ở hai groups không?

*Đáp án:* Không. Nó ấn định thứ tự khi unit test; production scheduling cần thiết kế khác hoặc cùng group để duy trì dependency order rõ.

### Bài 36 — Hạn chế của unit test

`promtool test rules` PASS có chứng minh ServiceMonitor của Kubernetes đã scrape được ứng dụng không?

*Đáp án:* Không. Unit test chạy data synthetic; cần integration test về API discovery, relabel, network và exporter.

## 35. Câu hỏi phỏng vấn và định hướng trả lời

**1. Vì sao nên tạo dataset 2 instances × 2 status thay vì dùng production series?**

*Gợi ý:* Expected values tính bằng tay; dễ khoanh vùng sai labels, grouping và counter semantics.

**2. Giải thích `a+bxN` và vì sao `1x6` có bảy samples.**

*Gợi ý:* Một điểm ban đầu cộng N increments.

**3. Phân biệt `promtool check rules` và `promtool test rules`.**

*Gợi ý:* Syntax/schema vs PromQL evaluation trên synthetic input.

**4. Vì sao nên assert labels khi kiểm thử recording rule?**

*Gợi ý:* Metric name và grouping key quyết định downstream dashboards/alerts.

**5. Tại sao `rate(counter[2m])` không đơn giản là last-first chia 120s?**

*Gợi ý:* Range biên trái mở, có số samples khác nhau; rate extrapolates và xử lý resets.

**6. Vì sao `sum(rate(counter))` an toàn hơn `rate(sum(counter))`?**

*Gợi ý:* Reset phải được phát hiện trên từng series trước aggregation.

**7. Khi nào `avg(error_ratio_per_instance)` cho kết quả sai?**

*Gợi ý:* Instances có request volumes khác nhau; weighted aggregate phải tổng rates trước rồi chia.

**8. Phân biệt `_` và `stale` trong promtool input.**

*Gợi ý:* Missing slot có thể còn instant lookback; stale marker chấm dứt series availability.

**9. Vì sao `up > bool 0` có sample 0 khác với series up hoàn toàn mất?**

*Gợi ý:* Bool không tạo series cho vector empty.

**10. Làm sao tính tay p50 của classic histogram với ba cumulative buckets?**

*Gợi ý:* Quantile target trên tổng +Inf, xác định bucket, nội suy tuyến tính; giữ `le`.

**11. Khi alert `for: 2m` chưa firing ở t2m, đã có thể Pending chưa?**

*Gợi ý:* Có; `alert_rule_test` chỉ check firing alerts tại eval_time.

**12. Vì sao test PASS không đồng nghĩa pipeline metrics production đúng?**

*Gợi ý:* Không kiểm tra scrape/discovery/TLS/TSDB IO/Alertmanager delivery; test pyramid.

## 36. Checklist nghiệm thu bộ dữ liệu nhỏ

### 36.1. Input

- [ ] Mỗi metric family có tên và loại rõ (Counter/Gauge/classic histogram).
- [ ] Chỉ dùng số instances, labels, timestamps vừa đủ cho một giả thuyết.
- [ ] Bảng samples khai rõ `interval` và start time.
- [ ] Đã đếm chính xác số samples trong `a+bxN`.
- [ ] Values Counter tăng đều trong happy path, có case reset riêng.
- [ ] Missing `_` và stale được test riêng, không thay bằng 0 vô thức.
- [ ] Gauge/histogram bucket semantics được giữ đúng.
- [ ] Labels `service,instance,code,le` được chọn có chủ đích.

### 36.2. Oracle

- [ ] Có phép tính tay cho từng expected value.
- [ ] `rate` ghi rõ đơn vị và sample window.
- [ ] `increase` nhận biết extrapolation/counter resets.
- [ ] Ratio tính tổng tử/tổng mẫu theo cùng service scope.
- [ ] Zero denominator/absent được phân biệt khỏi số 0.
- [ ] Histogram quantile ghi rõ bucket boundaries và interpolation.
- [ ] Expected samples có đúng metric name/labelset/cardinality.
- [ ] Alert expected có timeline Pending/Firing và template annotations.

### 36.3. Công cụ

- [ ] Rules file được kiểm tra bằng `promtool check rules`.
- [ ] Test file được kiểm tra bằng `promtool test rules`.
- [ ] `rule_files` paths đúng và không bị duplicate keys YAML.
- [ ] `evaluation_interval`, group interval và `tests[].interval` khớp với giả định.
- [ ] `start_timestamp`/`eval_time` relative được hiểu đúng.
- [ ] `fuzzy_compare` không dùng để bỏ qua sai nghiệp vụ.
- [ ] Có ít nhất một intentional failure test để thấy assertion thật sự chạy.
- [ ] Promtool binary version khớp Prometheus runtime target version.

### 36.4. CI và triển khai

- [ ] Mỗi bug được giảm thành một test case nhỏ có expected rõ.
- [ ] Các cases độc lập có tên `tests[].name` mô tả mục đích.
- [ ] Không sửa expected chỉ để làm pipeline xanh.
- [ ] Có negative cases về missing/stale/reset/labels/zero traffic.
- [ ] Khi sửa rules, review dashboard/alert dependencies.
- [ ] CI fail khi check/test báo nonzero exit.
- [ ] Staging có kiểm tra real targets/scrape/ingest/notifications.
- [ ] Không dùng kết quả unit test làm bằng chứng duy nhất cho production SLO.

## 37. Tổng kết và tài liệu tham khảo

### 37.1. Tóm tắt kiến thức cần mang theo

1. **Chọn số dễ tính trước**: một hoặc hai instances, vài nhãn và các increments/phút chia hết cho 60.
2. **Tách oracle khỏi engine**: bảng số và phép tính tay là nguồn kỳ vọng; promtool kiểm chứng engine/rules có khớp hay không.
3. **Nhớ `a+bxN` tạo N+1 samples** và `eval_time` là mốc đánh giá trên timeline synthetic.
4. **Rate không chỉ lấy hiệu chia độ dài cửa sổ**: phải xét range boundary, extrapolation và resets.
5. **Counter cần `rate` trước `sum`**, Gauge có thể `sum/avg/max/count` trực tiếp.
6. **So sánh không bool lọc vector**, với `bool` tạo 0/1 cho samples đang hiện diện; không tạo series mất.
7. **Tỷ lệ toàn service** lấy tổng error rate chia tổng all rate, không lấy trung bình các instance ratios nếu traffic khác nhau.
8. **Expected labels quan trọng như expected values**, đặc biệt sau `sum by` và recording rules.
9. **Classic histogram** có buckets tích lũy và phải giữ nhãn `le` khi tổng hợp; p50/p95 là ước lượng nội suy.
10. **Empty, missing, stale, NaN và value 0 là các trạng thái khác nhau**; unit test nên có ca riêng.
11. **Alert `for` cần timeline đủ evaluation steps**, assert mốc chưa firing và đã firing, thử một mốc condition false để thấy Pending reset.
12. **`group_eval_order` là hướng dẫn cho unit test**, không phải guarantee của production scheduling.
13. **Kiểm thử tăng dần** từ arithmetic → rates → ratios → labels → alerts → edge cases → integration.
14. **`promtool test rules` không thay end-to-end test** cho scrape, discovery, relabel, storage, Grafana và notification delivery.
15. **STEP 4 NEW chỉ xác nhận bài được ghi và readback**, chưa phải kiểm định chuyên môn STEP 6 hay kết quả chạy lab thật.

### 37.2. Tài liệu tham khảo chính thức

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): cú pháp `rule_files`, `evaluation_interval`, `tests`, `input_series`, `promql_expr_test`, `alert_rule_test`, `group_eval_order`, `fuzzy_compare` và `start_timestamp`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `test rules`, các flags debugging.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording/alerting groups và evaluation behavior.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels/annotations.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, offsets, timestamps, staleness và lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `resets`, `absent`, `absent_over_time`, `histogram_quantile`.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, comparisons, `bool` và vector matching.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time-series identity và labels.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histogram cumulative bucket semantics, quantiles.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): cách biểu diễn native histogram khác classic `le` buckets.
- [PromLabs — How Exactly Does PromQL Calculate Rates?](https://promlabs.com/blog/2021/01/29/how-exactly-does-promql-calculate-rates/): minh họa extrapolation và reset logic.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): evaluation interval, scrape config, recording/alerting behavior.
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/): đặt tên và tổng hợp rule outputs.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): version/experimental PromQL features.
