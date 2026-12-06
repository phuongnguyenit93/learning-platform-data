# Khác biệt giữa tính trước định kỳ với truy vấn trực tiếp dữ liệu gốc

## Mục tiêu và bối cảnh

Trong Prometheus, một biểu đồ Grafana có thể chạy trực tiếp biểu thức `sum by(job)(rate(http_requests_total[5m]))` trên các counter đã scrape. Một lựa chọn khác là **recording rule** tính sẵn biểu thức ấy mỗi 30 giây hoặc mỗi phút, lưu thành một **time series mới**, rồi dashboard chỉ đọc tên metric đã tính.

Hai cách có thể trả giá trị gần giống nhau khi nhìn tổng quan, nhưng **không tương đương ở mọi thời điểm**. Recording rule có lịch tính riêng, giá trị đã được chụp tại những mốc nhất định, phụ thuộc dữ liệu đã ingest khi tính, và tạo thêm series trong TSDB. Truy vấn trực tiếp có thể tính tại mốc Grafana yêu cầu, với cửa sổ/nhãn/logic vừa thay đổi, nhưng phải chịu chi phí PromQL trên dữ liệu nguồn mỗi lần đọc.

Bài thuộc chương **Quy tắc ghi** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`. Nó kết nối scrape, chuỗi thời gian, PromQL, recording/alerting rules, TSDB, Grafana và bài toán cardinality, latency, hiệu năng.

Sau bài học, bạn sẽ có thể:

1. Mô tả đường dữ liệu của **truy vấn trực tiếp** và **tính trước định kỳ**.
2. Phân biệt mốc **scrape**, mốc **rule evaluation** và mốc **query_range/Grafana**.
3. Giải thích vì sao giá trị trực tiếp và giá trị đã ghi có thể khác dù PromQL nguồn giống nhau.
4. Thiết kế recording rule đúng cách, gồm `interval`, `query_offset`, labels, metric name và thứ tự đánh giá.
5. Hiểu đánh đổi giữa **chi phí CPU/query**, **độ mới**, **độ phân giải**, **storage** và **cardinality**.
6. Tránh nhầm lẫn khi tính `rate`, tổng hợp nhiều series, lấy trung bình tỷ lệ và sử dụng recorded ratio.
7. Xử lý rule bị chậm, missed evaluations, series stale, thay đổi cấu hình và thiếu lịch sử.
8. Kiểm chứng bằng `promtool`, HTTP API, PromQL, dashboards, thử nghiệm và checklist vận hành.

**Luận điểm chính:** Recording rule là một **bản ghi kết quả PromQL được tính định kỳ**, không phải một “lối tắt” luôn đồng nhất với việc chạy PromQL gốc ở mọi mốc thời gian.

## 1. Hai đường xử lý cùng một chỉ số

### 1.1. Truy vấn trực tiếp dữ liệu gốc (*on-demand query*)

Giả sử service xuất:

~~~text
http_requests_total{job="checkout-api",instance="a:8080",code="200"} 12400
http_requests_total{job="checkout-api",instance="a:8080",code="500"} 250
http_requests_total{job="checkout-api",instance="b:8080",code="200"} 15700
~~~

Prometheus scrape metrics vào TSDB, Grafana gửi truy vấn:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Mỗi khi panel refresh hoặc người dùng thay khoảng thời gian:

- Grafana gửi instant query hoặc `query_range` với các mốc đánh giá.
- PromQL engine đọc các counter gốc phù hợp ở từng cửa sổ `[5m]`.
- `rate()` tính tốc độ của **từng counter**, điều chỉnh reset và ngoại suy theo samples.
- `sum by(job)` gộp các instance/status thành một tốc độ request/giây theo job.
- Kết quả trả qua API; **không tự động tạo time series mới trong TSDB** chỉ vì có người query.

Nếu 50 dashboard dùng lại biểu thức đó, có thể có nhiều lần tính lại từ dữ liệu nguồn, trừ khi lớp cache hoặc backend cụ thể có tối ưu. Không nên giả định luôn có query cache.

### 1.2. Tính trước định kỳ (*recording rule*)

Trong một rule file:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
~~~

Prometheus dùng **rule manager** đánh giá `expr` mỗi 30 giây (khi rule group được nạp và vận hành bình thường), rồi ghi các phần tử kết quả thành các series mang tên `job:http_requests:rate5m`.

Grafana có thể đọc:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

Lúc này Grafana không yêu cầu thực thi lại `rate(http_requests_total[5m])` khi đọc metric đã ghi. Nó chỉ truy vấn một series kết quả đã được lưu; PromQL vẫn phải tra dữ liệu và có thể tính thêm nếu dashboard dùng hàm hoặc aggregation trên series đó.

### 1.3. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TB
  E["Ứng dụng / Exporter"] --> S["Scrape / ingest vào Prometheus"]
  S --> R["Raw series trong TSDB<br/>http_requests_total"]

  R --> Q["Query engine<br/>sum(rate(raw[5m]))"]
  Q --> D["Grafana truy vấn trực tiếp<br/>theo T của dashboard"]

  R --> G["Rule manager<br/>đánh giá tại T_rule định kỳ"]
  G --> N["Recorded series trong TSDB<br/>job:http_requests:rate5m"]
  N --> F["Grafana đọc recorded metric<br/>theo T của dashboard"]

  G --> A["Alerting rule có thể<br/>dùng recorded metric"]
~~~

Cả hai đường cùng dựa trên PromQL/TSDB, nhưng **nơi trả giá bằng CPU** và **thời điểm cố định kết quả** khác nhau.

## 2. Bảng so sánh: khác biệt quyết định lựa chọn

| Tiêu chí | Truy vấn trực tiếp dữ liệu gốc | Recording rule tính trước |
|---|---|---|
| Khi nào tính? | Mỗi lần có truy vấn, tại mốc T do API yêu cầu | Tại các vòng đánh giá của rule group |
| Ai quyết định T? | Grafana, người dùng, API `time`/`start/end/step` | Rule scheduler và `query_offset` nếu có |
| Đọc dữ liệu | Raw series/cửa sổ tại T | Series kết quả được ghi ở các T_rule đã qua |
| Giá trị ở mốc giữa hai vòng rule | Tính mới theo raw samples | Thường chọn sample recorded gần nhất trong lookback, hoặc absent |
| Chi phí một dashboard read | Có thể cao với selector/range/aggregation lớn | Thường thấp hơn nếu biểu thức nặng đã được ghi |
| Chi phí phía server lúc không ai xem | Không có chi phí riêng cho biểu thức ấy | Rule vẫn được tính đều, dù không có dashboard nào xem |
| Chi phí lưu trữ | Không sinh thêm recorded series | Tạo thêm time series, samples, index và churn |
| Độ phân giải nguồn còn dùng được | Có thể chọn `step`/T theo raw data sẵn có | Độ phân giải recorded bị giới hạn bởi lịch rule, dù Grafana chọn step nhỏ |
| Dễ đổi logic/nhãn | Chỉnh query và đọc lại raw data còn giữ | Chỉnh rule chỉ ảnh hưởng kết quả được ghi sau đó, trừ khi backfill |
| Lịch sử sau khi tạo query | Có thể tính lại từ raw trong retention | Recorded metric không tự có lịch sử trước khi rule hoạt động |
| Khi rule bị lỗi/chậm | Không phụ thuộc rule này | Có thể thiếu các recorded samples |
| Lúc raw data bị xóa theo retention | Không thể tính trực tiếp từ raw đã hết hạn | Recorded result có thể còn nếu retention/storage backend giữ nó |
| Mức độ phù hợp | Khám phá, adhoc, debug, metric ít dùng, cần linh hoạt | Dashboard/alert lặp thường xuyên, phép tính nặng, chuẩn hóa SLI |

**Không chọn recording rule chỉ vì biểu thức dài.** Nếu biểu thức chỉ đọc vài chục series, được dùng rất hiếm hoặc luôn cần tham số tùy biến, chi phí rule chạy 24/7 có thể lớn hơn lợi ích.

## 3. Ba đồng hồ: scrape, rule và dashboard

Nhiều khác biệt bắt nguồn từ việc nhầm ba loại mốc thời gian:

| Đồng hồ | Cấu hình/ví dụ | Vai trò |
|---|---|---|
| **Scrape** | `scrape_interval: 15s` | Thu thập samples từ target |
| **Rule evaluation** | `interval: 1m` | Tính biểu thức và ghi recorded sample |
| **Dashboard/query_range** | `step=10s` | Chọn các mốc T để đọc/đánh giá biểu thức trên biểu đồ |

Ba đồng hồ **không cần trùng nhau**. `interval` của rule group không tự thay `scrape_interval`. `step` của Grafana nhỏ hơn `interval` của rule cũng không tạo thêm recorded samples.

### 3.1. Một timeline minh họa

Giả sử các counter được scrape mỗi 15 giây; recording rule chạy mỗi phút:

~~~text
Raw counter samples:
12:04:00, 12:04:15, 12:04:30, 12:04:45, 12:05:00, ...

Rule evaluations:
12:04:00, 12:05:00, 12:06:00, ...

Grafana query_range với step 15s:
12:04:00, 12:04:15, 12:04:30, 12:04:45, 12:05:00, ...
~~~

Tại `T=12:04:30`:

- **Direct query:** đánh giá `sum(rate(raw[5m]))` tại 12:04:30, đọc cửa sổ khoảng `(11:59:30,12:04:30]`.
- **Recorded query:** đọc `job:http_requests:rate5m` tại 12:04:30; sample recorded mới nhất có thể là **12:04:00** (nếu không stale và nằm trong lookback).
- **Không có phép tính lại ở 12:04:30** chỉ vì người dùng hỏi tên metric recorded.

Nếu sự kiện xảy ra từ 12:04:10 đến 12:04:50, truy vấn trực tiếp tại 12:04:30 có thể phản ánh dữ liệu ingest tới thời điểm ấy. Recorded query tại 12:04:30 vẫn đọc kết quả cũ; vòng rule 12:05:00 mới có cơ hội phản ánh thay đổi.

### 3.2. Đánh giá tại một mốc không phải “query lấy trạng thái realtime”

Một instant vector selector như:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

có thể lấy sample ghi trước T nhờ **lookback delta**, mặc định thường 5 phút. Nó không tự nội suy lại từ raw counter hay kéo lại toàn bộ phép `rate` mỗi lần Grafana refresh.

Để xem timestamp của sample recorded đang được chọn:

~~~promql
timestamp(job:http_requests:rate5m{job="checkout-api"})
~~~

Để đo độ tuổi sample (giây):

~~~promql
time()
-
timestamp(job:http_requests:rate5m{job="checkout-api"})
~~~

Giá trị khoảng 40–60 giây có thể bình thường nếu rule group chạy mỗi phút và truy vấn xảy ra giữa các lần ghi. Nếu tuổi tăng quá lâu hoặc series absent, cần xem tình trạng rule evaluation và storage, không tự kết luận ứng dụng không có lưu lượng.

### 3.3. Rule cùng nhóm được tính liên tiếp tại cùng một T

Các rules trong **một rule group** được đánh giá **tuần tự** và có **cùng evaluation timestamp**. Ví dụ rule B có thể dùng kết quả rule A trong cùng nhóm sau khi A đã chạy thành công:

~~~yaml
groups:
  - name: checkout-same-group
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - record: job:http_requests:rate5m:positive
        expr: job:http_requests:rate5m > 0
~~~

Điều này cho phép xây các bước tính theo thứ tự **trong một nhóm**. Tuy nhiên:

- Không nên giả định **thứ tự giữa các rule groups khác nhau**; các group có thể được đánh giá độc lập/đồng thời.
- Rule phụ thuộc ở nhóm khác có thể đọc dữ liệu của vòng trước, không phải kết quả vừa tính ở cùng giây.
- Nếu đổi `query_offset`, interval hoặc chia nhóm, phải kiểm tra lại thời điểm dữ liệu phụ thuộc sẵn có.
- Khi rule A thất bại hoặc không có phần tử đầu ra, rule B có thể không có dữ liệu, chứ không được tự điền 0.

## 4. Thí nghiệm số: vì sao kết quả có thể khác?

### 4.1. Gauge biến động giữa hai lần tính định kỳ

Giả sử đã ingest các sample:

| Thời điểm UTC | `queue_depth{job="checkout-api"}` |
|---|---:|
| 12:04:00 | 3 |
| 12:04:15 | 10 |
| 12:04:30 | 80 |
| 12:04:45 | 2 |
| 12:05:00 | 2 |

Recording rule chạy **mỗi 1 phút**:

~~~yaml
- record: job:queue_depth:sum
  expr: sum by (job) (queue_depth)
~~~

Giả sử các vòng rule tại 12:04:00 và 12:05:00 thành công, không có `query_offset`, sample tương ứng đã ingest. Recorded time series sẽ có:

~~~text
job:queue_depth:sum{job="checkout-api"} @12:04:00 = 3
job:queue_depth:sum{job="checkout-api"} @12:05:00 = 2
~~~

| Mốc Grafana query | Direct `sum by(job)(queue_depth)` | Recorded `job:queue_depth:sum` |
|---|---:|---:|
| 12:04:00 | 3 | 3 |
| 12:04:15 | 10 | 3 |
| 12:04:30 | **80** | **3** |
| 12:04:45 | 2 | 3 |
| 12:05:00 | 2 | 2 |

Tại 12:04:30, direct = 80 còn recorded = 3. Không có lỗi PromQL: biểu thức direct đọc sample gauge ở mốc đang hỏi, trong khi selector recorded tìm kết quả gần nhất của lịch rule.

Sau 12:05, recorded gauge vẫn **không có giá trị 80** vì spike đã kết thúc trước vòng đánh giá tiếp theo. Raw sample 80 có thể vẫn ở TSDB. Recording rule loại này **lấy mẫu lại** giá trị tức thời theo lịch riêng và có thể bỏ đỉnh ngắn.

### 4.2. Một rule dùng max_over_time có thể giữ được đỉnh

Thay rule:

~~~yaml
- record: job:queue_depth:max5m
  expr: |
    max by (job) (
      max_over_time(queue_depth[5m])
    )
~~~

Tại vòng 12:05:00, `[5m]` chứa sample 80 của 12:04:30, nên max có thể bằng 80, **nếu raw sample đã có và vòng rule thành công**.

Cần phân biệt ba trường hợp:

- `sum(queue_depth)` tại mỗi vòng có thể bỏ lỡ spike giữa các lần tính.
- `max_over_time(queue_depth[5m])` giữ được spike **đã được scrape** nếu nó còn trong cửa sổ.
- Nếu spike xảy ra hoàn toàn giữa hai lần **scrape**, cả query trực tiếp lẫn rule đều không có sample để nhìn thấy.

Chọn đúng **biểu thức thống kê** quan trọng không kém chọn `interval`.

### 4.3. Counter rate: cửa sổ trượt theo T

Giả sử query `sum by(job)(rate(http_requests_total[5m]))` cho các kết quả **minh họa**:

| Mốc T | Direct | Rule chạy mỗi phút |
|---|---:|---:|
| 12:04:00 | 8 req/s | Ghi 8 req/s |
| 12:04:30 | 13 req/s | Không có vòng rule |
| 12:05:00 | 20 req/s | Ghi 20 req/s |

Khi query ở 12:04:30, direct tính trên cửa sổ `(11:59:30,12:04:30]` và cho 13 req/s. Query recorded thường chọn sample 12:04:00 = 8 req/s. `step` nhỏ của Grafana **không tạo thêm vòng ghi rule**.

`rate(...[5m])` với `interval: 1m` vẫn là **tốc độ 5 phút**, được cập nhật mỗi phút; không tự đổi thành rate 1 phút. Nếu đặt `interval: 30s`, cửa sổ rate vẫn 5 phút nhưng được tính dày hơn.

## 5. Lab: cấu hình tính trước total rate và error ratio

### 5.1. prometheus.yml

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/checkout.rules.yml

scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - checkout-api:8080
~~~

`checkout-api:8080` là endpoint minh họa; cần thay thành địa chỉ thực sự truy cập được từ Prometheus. Ví dụ này không có hàm ý rằng service đã tồn tại ở máy người đọc.

- `scrape_interval`: chu kỳ thu thập nguồn.
- `evaluation_interval`: chu kỳ mặc định cho rule groups.
- `interval` của group có thể override mặc định toàn cục.
- `rule_files`: đường dẫn chứa YAML rules, không phải nơi lưu TSDB.

### 5.2. checkout.rules.yml

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )

      - record: job:http_errors:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[5m]
            )
          )

      - record: job:http_errors_per_requests:ratio_rate5m
        expr: |
          (
            (
              job:http_errors:rate5m
              or on (job)
              (0 * job:http_requests:rate5m)
            )
            /
            job:http_requests:rate5m
          )
          and on (job)
          (job:http_requests:rate5m > 0)
~~~

Các rule chạy lần lượt trong cùng group, cùng mốc đánh giá:

1. Ghi toàn bộ request/giây vào `job:http_requests:rate5m`.
2. Ghi 5xx/giây vào `job:http_errors:rate5m`; series lỗi có thể absent nếu nhãn 5xx chưa từng được tạo.
3. Chia các recorded rates và lưu tỷ lệ lỗi khi mẫu số dương. `or on(job) (0*total)` là fallback **chỉ** cho job có total rate; nó không thay missing telemetry bằng 0.

Giả định instrumentation có `http_requests_total` là counter và `code` là nhãn HTTP status. Nếu nhãn thực dùng `status_code` hoặc gateway đo request khác ứng dụng, phải chỉnh metric contract trước khi tin vào ratio. Mốc `T=0 request/s` không có tỷ lệ lỗi về mặt toán học; query trên loại bỏ giá trị này.

**Tên recorded metric** với dấu hai chấm là tên do người vận hành đặt theo quy ước, không phải metric tự động do Prometheus sinh.

### 5.3. So sánh cùng đơn vị, cùng mốc

Direct:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Recorded:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

Cả hai cùng đơn vị **request/giây** và cùng bộ nhãn `job` nếu rule hoạt động đúng. Nhưng chúng chỉ có cơ hội gần bằng khi **cùng evaluation T, raw samples tương đương, query_offset không làm lệch T**, và recorded rule đã được đánh giá thành công tại mốc ấy.

Hiệu số ở cùng thời điểm query:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
-
on (job)
job:http_requests:rate5m{job="checkout-api"}
~~~

Nếu một vế **absent**, phép trừ không trả phần tử cho job đó; đây **không phải** sai số bằng 0. Cần kiểm tra riêng hai vế và sự có mặt của sample.

### 5.4. Alert đọc recorded ratio

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: job:http_errors_per_requests:ratio_rate5m{job="checkout-api"} > 0.05
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi 5xx của {{ $labels.job }} vượt 5%"
~~~

Alert này giảm chi phí tính ratio mỗi vòng nhưng phụ thuộc **đường ghi upstream**. Hai groups chạy cùng `interval` không bảo đảm **group recorded chạy trước group alert** ở cùng T. Khi cần phụ thuộc chính xác trong một vòng, bố trí rules cùng group theo thứ tự; còn nếu tách groups, cần xử lý độ trễ và chấp nhận/kiểm thử sự khác biệt.

`for: 5m` là thời gian alert phải liên tục thỏa điều kiện qua các vòng đánh giá, **không làm `rate(...[5m])` thành cửa sổ 10 phút**.

### 5.5. Kiểm tra file và nạp rules

Sau khi tạo những file lab tương ứng:

~~~bash
promtool check config prometheus.yml
promtool check rules checkout.rules.yml
~~~

Prometheus có thể reload bằng `SIGHUP`. Nếu quá trình đã bật `--web.enable-lifecycle` và endpoint được bảo vệ đúng mức, có thể dùng:

~~~bash
curl -X POST http://127.0.0.1:9090/-/reload
~~~

Không công khai lifecycle API ra Internet. Hai lệnh `promtool check` kiểm tra cú pháp/cấu hình, **không chứng minh** rule có input sample, chạy đủ nhanh hoặc ghi ratio đúng. Đây là những thao tác mẫu cho môi trường lab, không phải lệnh đã chạy trên hệ thống người dùng.

## 6. Recording rule không biến một công thức sai thành đúng

Recording rule chỉ **lưu lại kết quả của biểu thức**. Nó không tự sửa metric contract, counter reset, phép tính tỷ lệ hay nhãn bị mất.

### 6.1. Rate trước, tổng hợp sau

Đúng:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

Sai về ngữ nghĩa counter khi cộng raw counters trước rồi mới lấy rate:

~~~promql
rate(
  (sum by (job) (http_requests_total))[5m:30s]
)
~~~

Một replica restart có thể reset counter trong khi replica khác vẫn tăng; cộng raw counters trước có thể che reset. `rate` cần xử lý **từng series counter** trước, sau đó mới `sum`. Quy tắc này áp dụng cho cả direct query và recording rule.

### 6.2. Ghi tử và mẫu để tổng hợp tỷ lệ chính xác

Ví dụ:

| Replica | Request/5m | Lỗi/5m | Tỷ lệ riêng |
|---|---:|---:|---:|
| a | 10 | 5 | 50% |
| b | 990 | 5 | ≈0,505% |

Tỷ lệ lỗi toàn dịch vụ:

\[
(5+5)/(10+990)=1\%.
\]

Trung bình không trọng số hai tỷ lệ ≈**25,25%**, sai nghiêm trọng. Không dùng `avg by(job)(instance:error_ratio)` như shortcut cho toàn job. Nên recording **total rate** và **error rate** ở mức nhãn đủ chi tiết, tổng hợp tử/mẫu riêng, rồi mới chia.

Với histogram latency, tương tự không cộng/trung bình các phân vị p95 của nhiều replica để suy ra p95 của toàn dịch vụ; cần tổng hợp phân phối hoặc bucket/count phù hợp trước khi tính phân vị.

### 6.3. Recorded rate không phải counter mới

`job:http_requests:rate5m` có đơn vị **request/giây**, tăng giảm theo tải; nó không phải counter tích lũy.

Sai nếu muốn tính thêm số request/giây:

~~~promql
rate(job:http_requests:rate5m[5m])
~~~

Sai nếu muốn tổng số request trong một giờ:

~~~promql
increase(job:http_requests:rate5m[1h])
~~~

`rate/increase` áp dụng logic counter/reset lên chuỗi đã là rate, làm sai đại lượng. Nếu raw còn giữ:

~~~promql
sum by (job) (
  increase(http_requests_total[1h])
)
~~~

Nếu chỉ còn recorded rate, việc ước lượng tổng request qua **tích phân gần đúng theo thời gian** đòi hỏi giả định về cadence và khoảng thiếu; không tái tạo chính xác mọi raw counter change/reset từ các snapshot rate đã ghi.

### 6.4. Recorded p95/average không tự gộp được theo thời gian

Giả sử rule tạo:

~~~promql
job:http_request_duration_seconds:p95_5m
~~~

Và dashboard dùng:

~~~promql
avg_over_time(job:http_request_duration_seconds:p95_5m[1h])
~~~

Kết quả là **trung bình các p95 5 phút** tại các mốc rule, **không phải p95 của toàn bộ requests trong giờ**. Tương tự, `max_over_time(recorded_gauge[1h])` chỉ lấy max trong **những sample recorded**, có thể bỏ spike giữa hai vòng.

Muốn p95 của tất cả request trong giờ, cần có histogram bucket/count hoặc native histograms được xử lý đúng, rồi tính `histogram_quantile`; không thể lấy trung bình vài p95 đã tính sẵn.

### 6.5. Recording rule giống materialized view có mất thông tin

Khi tạo recorded metric, bạn đã “đóng băng” thiết kế của view: biểu thức, khoảng thời gian `[5m]`, các nhãn `by/without`, thời điểm ghi và mức aggregate.

Nếu rule `sum by(job)` đã bỏ `route`/`instance`, query sau này:

~~~promql
job:http_requests:rate5m{route="/checkout"}
~~~

không thể phục hồi các chiều bị bỏ. Direct query trên raw (nếu còn retention và nhãn ấy) vẫn có thể phân tích route. Đây là lý do tránh ghi trước quá thô nếu các dashboard/alerts còn cần chiều phân tích chi tiết.

## 7. Hai tầng lấy mẫu và ngữ nghĩa truy vấn lịch sử

### 7.1. Mốc query và mốc rule không giống nhau

Với Prometheus 3.x, `rate(counter[5m])` tại T đọc raw trong `(T−5m,T]`. Rule chỉ tính ở `T_rule`. Khi query recorded metric tại `T_query`, Prometheus **không đọc lại raw counter**, mà chọn recorded sample mới nhất có timestamp tại hoặc trước `T_query` trong lookback, nếu hợp lệ.

Điều này tạo các trạng thái:

- `T_query` trùng `T_rule`: hai kết quả có thể gần bằng nếu cùng raw snapshot và offset.
- `T_query` giữa hai vòng: recorded query có thể giữ giá trị cũ.
- `T_query` sau vòng missed: recorded sample có thể cũ hơn đáng kể.
- `T_query` quá xa sample cuối hoặc series stale: recorded metric **absent**, không phải 0.
- `T_query` trước khi rule được tạo: recorded metric chưa có lịch sử, dù raw có.

### 7.2. query_range step không tạo thêm recorded samples

Nếu một giờ có 60 recorded samples (mỗi phút), Grafana query_range với `step=10s` có thể đánh giá khoảng 361 mốc. Nhiều mốc đọc lại **cùng recorded sample** theo lookback. Grafana có nhiều điểm vẽ nhưng Prometheus không tạo thêm các recorded snapshots.

Step rất nhỏ có thể còn tăng chi phí API mà không mang thêm thông tin thật. Với biểu đồ dài, chọn step phù hợp cadence recorded rule.

### 7.3. last_over_time có thể che dữ liệu cũ

~~~promql
last_over_time(job:http_requests:rate5m[15m])
~~~

có thể trả recorded sample của 10 phút trước. Đây là giá trị lịch sử cuối trong cửa sổ, **không chứng minh rule vẫn chạy**.

Kiểm tra tuổi sample đang được instant selector chọn:

~~~promql
time()
-
timestamp(job:http_requests:rate5m)
~~~

Giá trị là **giây**. Nếu dùng `query_offset`, timestamp recorded được dịch vào quá khứ có chủ ý; phải so tuổi sample với **mức trễ kỳ vọng**, không bắt nó luôn gần thời gian thực.

### 7.4. Staleness và lỗi toàn vòng đánh giá

Khi rule evaluation thành công nhưng không trả phần tử từng có (ví dụ input đã mất), recorded series có thể được đánh dấu stale. Instant selector sẽ không kéo lại giá trị trước stale marker vô hạn.

Nếu **toàn bộ vòng evaluation thất bại**, behavior của gap/staleness có thể khác. Theo tài liệu Prometheus, khi rule vượt `limit`, kết quả bị loại và **không ghi stale markers** cho vòng đó. Trong lookback, dashboard có thể tiếp tục đọc mẫu recorded cũ mà tưởng mới.

Vì vậy không chỉ kiểm tra `absent(recorded_metric)`. Cần xem rule health, missed evaluations, sample age và raw source.

### 7.5. Raw data đến muộn không tự sửa recorded history

Ví dụ:

~~~text
12:05:00  rule tính tại T=12:05, mới có raw tới 12:04:45
12:05:08  sample nguồn có timestamp 12:05:00 mới được ingest
12:06:00  rule chạy vòng tiếp theo
~~~

Nếu backend cho phép ingest sample cũ, direct query lịch sử cho T=12:05 sau 12:05:08 có thể đọc thêm sample này. Recorded output ghi từ vòng 12:05 vẫn là kết quả trước đó, **không tự được sửa**.

Nên so cả **evaluation timestamp** lẫn **thời điểm data được ingest** nếu query direct lịch sử và recorded metric bất đồng, đặc biệt trong pipeline remote write hoặc collector có độ trễ.

## 8. query_offset: cố ý đổi độ mới lấy sự đầy đủ dữ liệu

Prometheus hỗ trợ `query_offset` cho rule group (hoặc mặc định qua `global.rule_query_offset`), giúp **dịch mốc đánh giá rule vào quá khứ**:

~~~yaml
groups:
  - name: checkout-delayed
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:http_requests:rate5m_delayed
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
~~~

Nếu scheduler chạy vòng tại wall-clock **12:06:00**, group có `query_offset: 1m` được đánh giá ở **12:05:00**; `[5m]` đọc khoảng `(12:00,12:05]`, recorded output mang timestamp đánh giá đã dịch.

### 8.1. Khi nào nên dùng?

- Scrape thỉnh thoảng trễ vì exporter/network.
- Prometheus nhận data từ collector hoặc remote write với độ trễ ingest.
- Rule sử dụng `smoothed` ở các phiên bản hỗ trợ, cần sample **sau biên phải** để nội suy.
- Evaluation interval rất ngắn so với thời gian raw samples thực sự ổn định.

Tài liệu Prometheus khuyến cáo với `smoothed` trong rules nên dùng query offset đủ để có sample phía sau; với cảnh báo quan trọng nên cân nhắc ít nhất một scrape interval.

### 8.2. Đánh đổi

| Không offset | `query_offset: 1m` |
|---|---|
| Output gần wall-clock hơn | Output bị dịch một phút |
| Có thể đọc thiếu mẫu vừa xảy ra | Có thêm thời gian ingest |
| Alert/biểu đồ phản ứng sớm hơn | Thường phản ứng chậm hơn |
| So direct ở T hiện tại dễ hơn | Phải so direct tại **T đã dịch** |

Đừng so direct tại 12:06 với recorded sample **được tính theo 12:05** rồi kết luận rule sai. Dùng `timestamp(recorded_metric)` để xác định T recorded, sau đó chạy direct query tại mốc ấy.

### 8.3. Offset không sửa được dữ liệu nguồn lỗi

`query_offset` không tự scrape thêm sample đã mất, không phục hồi metric bị relabeling drop, không sửa counter reset sai, không bảo đảm ingest hoàn chỉnh nếu data đến muộn vô hạn, và không tạo lịch sử trước lúc rule được triển khai.

Cũng không nhầm `query_offset` của **cả group** với `metric offset 1m`, vốn dịch **một selector** bên trong biểu thức. Chọn offset dựa trên độ trễ ingest thực đo và mục tiêu phát hiện sự cố, không tăng vô hạn để che lỗi pipeline.

## 9. Hiệu năng: tiết kiệm CPU lúc đọc, trả giá lúc ghi

### 9.1. Mô hình chi phí minh họa

Giả sử một biểu thức nặng duyệt nhiều nghìn series, được 20 Grafana panels dùng lại. Mỗi panel refresh **30 giây**, mỗi lần query_range có khoảng **720 bước** để vẽ 12 giờ ở step 1 phút.

Không giả định cache, số lần đánh giá root expression trực tiếp trong **một phút** xấp xỉ:

\[
20\times2\times720=28{,}800\ \text{điểm đánh giá/phút}.
\]

Nếu thay bằng một recording rule chạy mỗi 30 giây, biểu thức nặng tính khoảng **2 lần/phút**. Tuy nhiên, 20 panels vẫn phải truy vấn và vẽ các recorded samples. Số lần đọc recorded có thể nhiều, nhưng mỗi điểm thường nhẹ hơn so với quét raw counter/range/aggregation.

Các con số chỉ là **mô hình để hình dung quy mô**, không phải benchmark. Cache, remote query, query planner, concurrency, TSDB layout và số series sau aggregation làm chi phí thực tế khác.

### 9.2. Khi recording rules thường có lợi

- Nhiều dashboard/alert cùng tính `sum(rate(...))` hoặc histogram aggregation.
- Query nặng, nhiều series, nhiều mốc lịch sử.
- Kết quả chuẩn hóa được nhiều team dùng với cùng ngữ nghĩa.
- Recording rule giảm đáng kể số series đầu ra, ví dụ từ hàng trăm nghìn series method/route/instance về vài trăm nhóm job/cluster.
- Giảm độ trễ panel/alert đủ quan trọng để chấp nhận chi phí tính nền.

### 9.3. Khi không đáng tính trước

- Query hiếm khi dùng để debug.
- Raw selector nhỏ, direct query đã rất nhanh.
- Người dùng cần thay cửa sổ/nhãn tùy ý.
- Rule chạy cả ngày nhưng gần như không ai xem kết quả.
- Biểu đồ cần độ phân giải cao hơn interval rule.
- Output có cardinality rất lớn và nhiều nhãn dynamic.
- Backend có query caching/pre-aggregation làm recording rule bổ sung ít lợi ích.

Không áp dụng luật “biểu thức dài hơn 10 dòng phải recording” hay “mỗi panel phải có một rule”. Hãy đo **tần suất đọc**, query duration, số samples xử lý, số series output và storage overhead.

### 9.4. Mô hình đánh đổi định tính

\[
C_{\rm direct}\approx Q\times C_{\rm heavy}
\]

\[
C_{\rm recording}\approx E\times C_{\rm heavy}
+Q\times C_{\rm cheap\_read}+C_{\rm TSDB\_write/storage}.
\]

`Q` là số lượt đánh giá/đọc của dashboard, `E` là số vòng rule. Nếu `Q` cao, `E` nhỏ hơn nhiều và `C_heavy` lớn, recording có thể lợi. Nếu `Q` thấp, chạy `E` liên tục có thể là lãng phí.

Đây là **mô hình quyết định**, không phải công thức dự báo CPU chính xác.

### 9.5. Query lịch sử và chi phí remote backend

Truy vấn trực tiếp một khoảng lịch sử dài có thể rất tốn vì phải đọc raw samples. Recorded time series có thể nhẹ hơn khi đã được lưu liên tục; tuy nhiên:

- Có thể thiếu lịch sử trước ngày rule được tạo.
- Storage chứa cả raw và recorded metrics.
- Nếu rule giữ rất nhiều labels, series mới có thể tốn đáng kể.
- Với Thanos/Mimir/remote read, phải đo ở backend thực, không suy từ Prometheus local.

## 10. Cardinality và lưu trữ: không phải rule nào cũng tiết kiệm

### 10.1. Một rule ít series và một rule nhiều series

So sánh:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

và:

~~~promql
rate(http_requests_total[5m])
~~~

Giả sử nguồn có **100.000 series** theo `instance, route, method, code`:

- Rule đầu có thể chỉ tạo vài chục series theo job.
- Rule sau có thể ghi gần **100.000 series recorded**, mỗi series thêm chuỗi sample khác với các nhãn đã có ở nguồn.

Cả hai đều “tính trước”, nhưng rule sau có thể tăng đáng kể index/TSDB footprint và không giảm nhiều số series cần trả ra dashboard.

### 10.2. Ước tính samples ghi thêm

Một rule tạo `S` series ổn định, chạy mỗi `I` giây trong `D` ngày:

\[
N_{\rm samples}\approx S\times\frac{86400}{I}\times D.
\]

Ví dụ `S=2.000`, `I=30s` và `D=30`:

\[
N_{\rm samples}=2.000\times2.880\times30=172.800.000.
\]

Đây là **ước tính số sample**, không phải số byte. Compression, chunks, index, native histogram, series churn và retention backend ảnh hưởng dung lượng thực. Nếu output chỉ có 20 series, cùng interval và ngày giữ liệu, số sample giảm 100 lần.

### 10.3. Labels thêm/ghi đè đổi time series identity

Rule có thể khai báo labels:

~~~yaml
groups:
  - name: checkout-rules
    labels:
      team: payments
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
        labels:
          environment: prod
~~~

Group/rule labels được thêm hoặc ghi đè vào output; labels ở rule ưu tiên nếu trùng key với group labels. Khi `team` hoặc `environment` đổi, series output có thể có **identity mới**, làm tăng churn và ảnh hưởng alert/Grafana.

Không đưa request ID, user ID, full URL chứa ID, trace ID hoặc deployment hash thay liên tục vào recorded labels nếu không thực sự cần.

### 10.4. Quy ước đặt tên ghi rõ phép tính

Prometheus khuyến nghị:

~~~text
level:metric:operations
~~~

Ví dụ:

~~~text
job:http_requests:rate5m
job:http_errors:rate5m
job:http_errors_per_requests:ratio_rate5m
~~~

- `level`: mức aggregate và labels được giữ (job, cluster, instance...).
- `metric`: đại lượng nền, không đặt `_total` cho kết quả đã là rate.
- `operations`: cách tính và cửa sổ như `rate5m`, `ratio_rate5m`.

Tên đúng **không thay kiểm tra labels thực**. Metric tên `job:...` nhưng output vẫn còn `instance`/`code` có thể khiến người dùng hiểu nhầm mức tổng hợp.

### 10.5. Recording rule không tự đặt retention riêng

Recording rule **không xóa raw data**. Trong Prometheus thông thường, cả raw và recorded series chịu chính sách retention TSDB áp dụng. Muốn giữ aggregate dài hơn raw cần kiến trúc retention/downsampling/remote backend riêng. Với federation, HA replicas, Thanos/Mimir hoặc remote write, phải xem **nơi rule chạy, nơi ghi và nơi query** để tính chi phí thực.

## 11. Vòng rule chậm, thất bại và khoảng trống recorded data

### 11.1. Bị missed khi thời gian chạy vượt interval

Nếu một rule group chưa kết thúc trước lịch vòng tiếp theo, vòng mới có thể bị **bỏ qua**. Những vòng tiếp tục bị bỏ qua cho tới khi vòng đang chạy kết thúc hoặc timeout.

Ví dụ `interval: 30s`:

~~~text
12:00:00  Bắt đầu evaluation A
12:00:30  A chưa xong: bỏ lỡ vòng định kỳ
12:01:00  A vẫn chưa xong: tiếp tục bỏ lỡ
12:01:10  A kết thúc
12:01:30  Vòng sau có thể được thực hiện
~~~

Timeline mang tính minh họa; pha scheduler thực có thể khác. Vấn đề chính là **không có recorded sample tại mốc đã bỏ lỡ**, không phải Prometheus tự tính bù mọi vòng missed.

### 11.2. Metrics tự giám sát rule manager

Prometheus có các metrics thường dùng:

~~~promql
prometheus_rule_group_iterations_missed_total
~~~

Đếm vòng group bị lỡ do vòng trước quá chậm. Để xem số vòng bỏ lỡ tăng trong 10 phút:

~~~promql
increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
~~~

Xem độ dài vòng gần nhất:

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

Xem số lần rule evaluation thất bại:

~~~promql
prometheus_rule_evaluation_failures_total
~~~

Các metric có labels tùy bản server. Hãy query raw để xem `rule_group`, `file` hoặc những nhãn thực sự tồn tại trước khi copy query alert cụ thể cho production.

### 11.3. So duration với interval

Nếu `interval=30s` mà group mất 29s, biên an toàn đã rất thấp; 35s có thể làm miss. Một điều kiện minh họa:

~~~promql
prometheus_rule_group_last_duration_seconds > 25
~~~

Ngưỡng **25 giây** chỉ hợp lý khi nhóm đó dự kiến chạy mỗi 30s, không phải ngưỡng chung cho mọi groups. Khi có nhiều groups khác interval, cần so với ngưỡng từng group. Điều tra duration cũng nên xem query latency, CPU, memory, storage và remote backend.

### 11.4. limit bảo vệ tài nguyên nhưng có thể khiến rule lỗi

~~~yaml
groups:
  - name: checkout-limited
    interval: 30s
    limit: 1000
    rules:
      - record: instance_path:http_requests:rate5m
        expr: rate(http_requests_total[5m])
~~~

`limit` giới hạn số series recording rule tạo (hoặc số alerts của alerting rule). Khi vượt, kết quả của rule bị **loại** và đánh giá báo lỗi; nó **không tự cắt xuống 1.000 series rồi lưu phần đầu**. Vì vậy limit là giới hạn bảo vệ, không thay thiết kế cardinality.

Cần xem nhãn nào phát triển không kiểm soát, sửa aggregation/selector, hoặc chia phạm vi có chủ đích. Không nâng limit vô hạn khi rule có nhãn unbounded.

### 11.5. No data có nhiều nguyên nhân

Khi recorded metric vắng mặt ở T, ít nhất bốn khả năng:

1. Raw counter chưa đủ sample cho `rate()`.
2. Rule expression trả vector rỗng hợp lệ.
3. Rule group missed, thất bại hoặc chưa được nạp.
4. Metric name/labels đổi, selector dashboard không còn khớp.

Các nguyên nhân phải điều tra riêng. **Không fill “No data” thành 0** nếu recorded metric được dùng cho alert quan trọng.

## 12. Tách rule groups: song song và thứ tự phụ thuộc

### 12.1. Trong một group, thứ tự có ý nghĩa

~~~yaml
groups:
  - name: checkout-dependent
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - record: job:http_requests:rate5m:positive
        expr: job:http_requests:rate5m > 0
~~~

Rule thứ hai có thể đọc kết quả vừa được rule đầu ghi vì rules trong cùng group được đánh giá **tuần tự, cùng timestamp**. Không tự đảo thứ tự khi một rule có phụ thuộc.

### 12.2. Giữa hai groups, không có bảo đảm “cùng vòng”

~~~yaml
groups:
  - name: raw-aggregation
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

  - name: derived-indicators
    interval: 30s
    rules:
      - record: job:http_requests:rate5m:positive
        expr: job:http_requests:rate5m > 0
~~~

Hai groups có thể chạy độc lập hoặc đồng thời. Group thứ hai có thể đọc recorded sample từ **vòng trước**; cùng `interval: 30s` không đủ để cam kết nhóm downstream luôn thấy kết quả vừa tính ở cùng T.

### 12.3. Khi nào nên tách?

- Các rules nặng **không phụ thuộc** cần chạy độc lập.
- Nhóm cần interval/query_offset khác nhau.
- Alert critical cần cô lập khỏi dashboard aggregation rất nặng.
- Nhóm histogram có `limit` hoặc tải khác các quy tắc đơn giản.

Với phụ thuộc, lập sơ đồ:

~~~mermaid
flowchart LR
  A["Raw http_requests_total"] --> B["job:http_requests:rate5m"]
  A --> C["job:http_errors:rate5m"]
  B --> D["job:error_ratio"]
  C --> D
  D --> E["Alert: HighErrorRatio"]
~~~

Ưu tiên đặt các phụ thuộc bắt buộc **cùng group theo đúng thứ tự**, nếu có thể. Nếu tách, cần đo độ trễ và kiểm tra nhóm downstream đọc dữ liệu ở mốc nào.

## 13. Thay đổi rule, lịch sử và backfill

### 13.1. Rule mới không có lịch sử trước ngày triển khai

Bạn tạo `job:http_requests:rate5m` hôm nay. Raw `http_requests_total` có thể đã lưu 14 ngày, nhưng recorded metric chỉ có samples từ lúc group bắt đầu đánh giá thành công. Query recorded cho tuần trước có thể hiện **No data**, trong khi direct query trên raw vẫn có kết quả.

Prometheus không mặc định quay ngược thời gian chạy rule để tạo lịch sử.

### 13.2. Thay expression nhưng giữ tên gây trộn ngữ nghĩa lịch sử

Trước rollout:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

Sau rollout:

~~~promql
sum by (job) (rate(http_requests_total[10m]))
~~~

Nếu cả hai vẫn ghi tên `job:http_requests:rate5m`, lịch sử metric sẽ chứa kết quả **5 phút** trước deploy và kết quả **10 phút** sau deploy, nhưng tên không phản ánh sự khác nhau.

Cần quản lý **version/contract của recorded metric**:

1. Đổi tên khi thay ngữ nghĩa (ví dụ `job:http_requests:rate10m`).
2. Có thể chạy song song rule cũ/mới trong giai đoạn chuyển đổi.
3. Cập nhật dashboard và alert có kiểm thử.
4. Theo dõi chi phí lưu thêm series.
5. Chỉ bỏ rule cũ khi các downstream consumers đã chuyển.

### 13.3. Đổi labels cũng làm thay đổi identity

`sum by(job)` chuyển thành `sum by(job,cluster)` tạo series mới theo labels. Panel có thể hiển thị một series cũ không có cluster và nhiều series mới có cluster; alert routing có thể thay đổi. Đây là **thay đổi data contract**, không chỉ đổi chú thích.

### 13.4. Backfill có thể làm nhưng không mặc định an toàn

Prometheus có công cụ `promtool tsdb create-blocks-from rules` để tạo TSDB blocks lịch sử từ rule files. Nó có thể hữu ích khi cần recorded data trước thời điểm rule triển khai.

Cần lưu ý:

- Backfill phải đọc data lịch sử và có thể tốn tài nguyên.
- Chạy trùng khoảng có nguy cơ tạo blocks chồng lấp/lặp dữ liệu.
- Phải quản lý việc đưa blocks vào storage directory và tương thích backend/version.
- Alerting rules không được backfill như recording rules theo công cụ đó.
- Tài liệu Prometheus ghi rõ trong quá trình backfill, **rules trong cùng group không thể dựa trực tiếp vào kết quả của rule đứng trước trong cùng lượt backfill**. Phải tổ chức các lượt tạo dữ liệu phụ thuộc phù hợp.
- Cần backup và có kế hoạch rollback trước khi tác động TSDB production.

Không tự chạy backfill trên môi trường thật chỉ vì panel recorded có khoảng lịch sử trống. Hãy quyết định rõ **giá trị kinh doanh của dữ liệu lịch sử** và mức rủi ro vận hành.

### 13.5. Retention raw và recorded là quyết định riêng

Recording rules **không tự xóa raw** hay tạo retention dài hạn riêng. Trên Prometheus thông thường, raw và recorded series được giữ theo chính sách storage chung. Muốn raw ngắn hạn nhưng aggregate dài hạn phải thiết kế storage/remote retention/downsampling phù hợp.

Khi raw hết retention, direct query lịch sử có thể không còn tính được. Recorded metric chỉ còn nếu backend lưu nó tương ứng; đừng xem đây là bảo đảm mặc định.

## 14. Đối chiếu direct với recorded ở đúng mốc thời gian

### 14.1. Ba biểu thức cần chạy cạnh nhau

Chọn một mốc T mà recorded rule đã ghi sample thành công.

**Direct query:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

**Recorded query:**

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

**Tuổi recorded sample:**

~~~promql
time()
-
timestamp(job:http_requests:rate5m{job="checkout-api"})
~~~

Nếu hai vế khác nhau, đừng vội cho rằng công thức sai. Trước tiên phải biết **timestamp thực của recorded sample**, có `query_offset` hay không, và raw samples đã ingest trước vòng rule chưa.

### 14.2. HTTP API tại T cố định

Giả sử Prometheus ở `127.0.0.1:9090`, và có dữ liệu vào `2026-12-06T02:00:00Z`:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total{job="checkout-api"}[5m]))' \
  --data-urlencode 'time=2026-12-06T02:00:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

~~~bash
curl -G -fsS \
  --data-urlencode 'query=job:http_requests:rate5m{job="checkout-api"}' \
  --data-urlencode 'time=2026-12-06T02:00:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

Mốc UTC trên là **ví dụ**, không bảo đảm hệ thống của người học có dữ liệu tại thời điểm đó. Thay URL, tên job và mốc bằng giá trị thực.

Kiểm tra trong JSON `status`, `data.resultType`, `data.result`, các nhãn/values và `warnings`/`infos` nếu có. Query API thành công nhưng `result=[]` **không phải** giá trị 0.

### 14.3. So hiệu số khi cả hai bên đều có dữ liệu

~~~promql
abs(
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
  -
  on (job)
  job:http_requests:rate5m{job="checkout-api"}
)
~~~

Output là chênh lệch tuyệt đối theo **request/giây**. Nếu một phía absent, phép toán vector có thể trả vector rỗng, **không** có nghĩa chênh lệch bằng 0. Muốn tìm job chỉ có direct mà thiếu recorded:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
unless on (job)
job:http_requests:rate5m{job="checkout-api"}
~~~

Câu này là **kiểm tra unmatched**, không thay thế rule-health monitoring.

### 14.4. Checklist tái hiện khác biệt

1. Có đang hỏi cùng **Prometheus/backend**? Grafana đôi khi dùng Thanos/Mimir thay vì local instance.
2. Cùng mốc T? So `time=...`, không mở hai panel ở hai thời gian khác nhau.
3. Recorded sample có timestamp nào? Xem `timestamp(recorded_metric)`.
4. Có `query_offset`? Direct phải được đánh giá ở mốc đã dịch.
5. Raw data tới TSDB lúc nào? Có sample đến muộn sau vòng rule không?
6. Có skipped/failed group iterations?
7. Tên/expression/labels rule có đổi giữa khoảng lịch sử không?
8. Có reset, stale, một series không đủ sample hoặc khác nhãn aggregation không?
9. Có caching/downsampling/HA dedup/external labels thay đổi dữ liệu truy vấn không?
10. Sau khi loại các nguyên nhân trên, độ lệch còn lại có phù hợp mức chấp nhận về sampling/latency không?

## 15. Kiểm thử và xác minh trước khi dùng recording rule

### 15.1. Kiểm tra cú pháp chưa đủ

~~~bash
promtool check config prometheus.yml
promtool check rules checkout.rules.yml
~~~

Các lệnh này phát hiện lỗi YAML/PromQL có thể kiểm tra tĩnh, nhưng không bảo đảm counter thực có đủ sample, ratio đúng theo SLO, rule không miss vòng, hay nhãn không tăng cardinality.

Đối với rule dùng trong alert, nên có **unit tests** với dữ liệu input kiểm soát, sau đó chạy thử trên staging và so output với direct query.

### 15.2. Ví dụ unit test nhỏ, dễ tính tay

Giả sử file `queue.rules.yml` có:

~~~yaml
groups:
  - name: queue-summaries
    interval: 1m
    rules:
      - record: job:queue_depth:sum
        expr: sum by (job) (queue_depth)
~~~

File kiểm thử `queue.test.yml`:

~~~yaml
rule_files:
  - queue.rules.yml

evaluation_interval: 1m

tests:
  - name: two-replicas-summed
    interval: 1m
    input_series:
      - series: 'queue_depth{job="api",instance="a"}'
        values: '5 7 9 11'
      - series: 'queue_depth{job="api",instance="b"}'
        values: '1 2 3 4'

    promql_expr_test:
      - expr: 'job:queue_depth:sum{job="api"}'
        eval_time: 2m
        exp_samples:
          - labels: 'job:queue_depth:sum{job="api"}'
            value: 12
~~~

Ở `T=2m`, raw gauges theo thứ tự là 9 (a) và 3 (b), nên tổng 12. Cấu trúc `promql_expr_test` kiểm tra **output recorded metric** theo mốc đánh giá của test.

Chạy trong môi trường thử nghiệm đã tạo hai file:

~~~bash
promtool test rules queue.test.yml
~~~

Đây là **mẫu để người học tự thực hành**, không phải test đã được chạy trong repo hoặc trên server đang làm việc. Khi đưa vào dự án, dùng `promtool` cùng phiên bản phù hợp với Prometheus đích.

### 15.3. Những ca kiểm thử nên có

| Ca | Đầu vào | Kỳ vọng |
|---|---|---|
| Có hai instance | Raw gauges/counters ở cả hai | Kết quả aggregate theo nhãn chính xác |
| Một counter reset | Counter giảm về 0 ở một instance | `rate` trước `sum` xử lý reset đúng |
| Không có error series | Total rate >0, 5xx absent | Fallback tỷ lệ lỗi xử lý đúng theo metric contract |
| Không có request | Total rate=0 | Ratio không tự trở thành 0/0=0 |
| Raw metric mất | Selector rỗng/stale | Rule không sinh số 0 giả |
| Đổi labels | Thêm cluster hoặc route | Output giữ đúng nhãn/không gộp nhầm |
| Sai kiểu histogram | Mixed float/histogram samples | Xem warnings, không coi missing là zero |
| Trùng group/metric name | Hai rules ghi cùng tên/bộ nhãn | Cấu hình được kiểm tra và sửa trước production |
| Rule bị chậm | Eval vượt interval | Giám sát missed iterations/gaps |
| Thay `query_offset` | Raw đến trễ | So đúng timestamp, chấp nhận trade-off latency |

### 15.4. Xem rule health sau khi reload

Prometheus cung cấp trang **Rules** và HTTP API:

~~~text
GET /api/v1/rules
~~~

API trả metadata về rule groups/rules, trạng thái sức khỏe, thời điểm và thời lượng đánh giá theo các field được phiên bản đó hỗ trợ. Các field cụ thể có thể thay đổi; hãy xem response thật trước khi viết automation.

Từ máy có quyền truy cập:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/rules
~~~

Kết hợp với PromQL:

~~~promql
increase(prometheus_rule_group_iterations_missed_total[10m])
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[10m])
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

Và kiểm tra recorded series thực:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

Một rule xuất hiện trong danh sách **không** chứng minh đã có recorded samples nếu input rỗng hoặc evaluation chưa chạy.

## 16. Khi nào nên tính trước, khi nào nên giữ direct query?

### 16.1. Một cây quyết định thực dụng

~~~mermaid
flowchart TD
  A["Có truy vấn cần vận hành"] --> B{"Nhiều nơi lặp lại<br/>cùng biểu thức?"}
  B -- "Không" --> D["Direct trên raw"]
  B -- "Có" --> C{"Truy vấn nặng<br/>hoặc chậm?"}
  C -- "Không" --> D
  C -- "Có" --> E{"Chấp nhận độ trễ<br/>theo lịch rule?"}
  E -- "Không" --> F["Tối ưu direct/caching/backend"]
  E -- "Có" --> G{"Output ít series,<br/>labels ổn định?"}
  G -- "Không" --> H["Giảm cardinality trước"]
  G -- "Có" --> I["Recording rule + monitoring<br/>giữ raw để debug"]
~~~

Đây là sơ đồ ra quyết định **định tính**, không phải thuật toán chọn cấu hình tối ưu cho mọi backend. Trong hệ thống lớn, có thể kết hợp recording rules, query cache, remote storage và các tầng pre-aggregation khác.

### 16.2. Những trường hợp điển hình

| Mục tiêu | Hướng thường phù hợp | Vì sao |
|---|---|---|
| Developer khám phá metric mới | Direct query | Đổi selector/nhãn nhanh |
| Điều tra incident cần mốc từng giây | Direct trên raw | Chọn T và cửa sổ tùy ý |
| 30 dashboards dùng total request rate | Recording rule | Tính một lần định kỳ, dùng lại |
| SLI job-level error ratio nhiều nơi dùng | Ghi tử/mẫu rồi tính ratio | Bảo toàn ngữ nghĩa khi aggregate |
| Alert critical cần phát hiện cực nhanh | Đánh giá end-to-end; có thể direct | Một tầng recording có thể thêm độ trễ |
| Lịch sử 90 ngày, raw chỉ giữ 15 ngày | Thiết kế remote retention/downsampling | Rule một mình không tự kéo dài retention |
| Metric nhiều nhãn cardinality cao | Aggregate tới nhãn cần thiết trước khi ghi | Tránh tạo nhiều series dẫn xuất |
| Query ad hoc cần đổi `[5m]` sang `[1h]` | Direct hoặc rules thiết kế riêng | Recorded rate5m không tương đương rate1h |

### 16.3. Document metric contract cho kết quả đã ghi

Một recorded metric nên được mô tả:

~~~text
Name:        job:http_requests:rate5m
Source:      http_requests_total
Expression:  sum by(job)(rate(http_requests_total[5m]))
Unit:        requests/second
Labels:      job
Window:      5 minutes
Cadence:     every 30 seconds
Offset:      none
Owner:       Platform Observability (example)
~~~

`Owner` là vai trò minh họa, không phải tên một đội cụ thể. Khi đổi window, interval, labels, query_offset hoặc phiên bản engine, nên ghi lại thay đổi và kiểm thử downstream consumers.

## 17. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Direct có data, recorded không có | Rule mới, lỗi hoặc output rỗng | `/api/v1/rules`, raw, recorded, metrics health |
| Direct tại 12:04:30 khác recorded | Recorded gần nhất từ vòng trước | `timestamp(recorded_metric)` |
| Recorded graph bậc thang | `step` nhỏ hơn rule interval | Chọn step hợp lý, xem cadence |
| Raw gauge spike nhưng recorded không thấy | Spike giữa vòng rule | Cân nhắc `max_over_time` nếu cần cực trị |
| Có gaps giữa recorded samples | Missed/failed evaluations | `prometheus_rule_group_iterations_missed_total`, duration |
| Alert dựa recorded phản ứng chậm | Rule interval, offset, group schedule, `for` | Tính end-to-end detection latency |
| Recorded ratio có NaN | Mẫu số 0 hoặc contract sai | Guard mẫu số, check idle/missing |
| Avg recorded ratios sai | Trung bình tỷ lệ không có trọng số | Cộng tử/mẫu riêng rồi chia |
| `rate(recorded_rate[5m])` sai | Recorded rate không phải counter | Dùng raw counter hoặc công thức thích hợp |
| Lịch sử trước rollout rỗng | Không có recorded backfill mặc định | Direct/raw hoặc backfill có kiểm soát |
| Đổi `[5m]` thành `[10m]` nhưng giữ tên | Trộn hai metric contracts | Đổi tên/version, rollout |
| Đổi labels tạo nhiều series | Thay time series identity/churn | So labels, cardinality |
| Rule lỗi khi output tăng | Group limit hoặc query resource limit | Tối ưu aggregation, kiểm tra errors |
| Group downstream trễ một vòng | Phụ thuộc tách hai groups | Xem thứ tự evaluation và dependencies |
| Direct và recorded khác cùng T | Query offset hoặc sample ingest muộn | So T ghi thực và dữ liệu raw có tại thời điểm rule |
| Dashboard hiển thị giá trị cũ | Lookback hoặc `last_over_time` | Tuổi sample, stale/health |
| Recorded tốn nhiều storage | Rule giữ nhiều nhãn | Tính số series và số samples/ngày |
| P95 recorded không khớp p95 raw | Avg p95 khác phân vị tổng | Ghi buckets/histogram đúng cách |
| Remote backend khác local | HA dedup, external labels, query version | So cùng nguồn, cùng mốc, cùng labels |

### 17.1. Trình tự xử lý trực ca

1. Kiểm tra **raw metrics** và `up`.
2. Query recorded metric và timestamp của sample được chọn.
3. Xem nhóm Rules, trạng thái health, last evaluation, duration.
4. Kiểm tra missed iterations và errors.
5. Chạy direct query **tại đúng T_rule**, có xét `query_offset`.
6. So nhãn, đơn vị và số series output.
7. Kiểm tra reset, sample age, scrape/relabeling, ingest delay.
8. Nếu có alerts phụ thuộc recorded metric, đánh giá no-data/routing.
9. Chọn biện pháp tối ưu interval/aggregation/offset dựa trên nguyên nhân.
10. Xác minh lại **độ chính xác, độ mới và chi phí** sau thay đổi.

## 18. Bài tập thực hành có đáp án

### Bài A — Direct và recorded ở mốc giữa hai vòng

Một gauge được scrape ở các thời điểm 12:04:00=3, 12:04:30=80, 12:05:00=2. Rule `job:queue_depth:sum` tính `sum(queue_depth)` mỗi phút tại 12:04 và 12:05. Truy vấn ở 12:04:30 sẽ thấy gì?

**Đáp án:** Direct query có thể thấy **80**; recorded query thường thấy **3** từ sample rule 12:04. Rule chưa đánh giá tại 12:04:30. Số đo ghi trước và số đo trực tiếp không bắt buộc đồng nhất ở mốc đó.

### Bài B — Tăng step Grafana có cải thiện dữ liệu recorded?

Một recording rule chạy mỗi phút, Grafana `query_range` với step 5 giây. Có thêm 12 recorded samples trong mỗi phút không?

**Đáp án:** Không. API tạo thêm các **mốc đánh giá**, thường dùng lại cùng recorded sample nhờ lookback. Muốn tăng mật độ recorded samples phải xem xét `interval` của rule; muốn quan sát biến động gốc ở mốc tùy ý có thể dùng direct query.

### Bài C — Cửa sổ 5 phút và chu kỳ rule 1 phút

Rule:

~~~yaml
interval: 1m
rules:
  - record: job:http_requests:rate5m
    expr: sum by(job)(rate(http_requests_total[5m]))
~~~

Tại mỗi lần chạy, Prometheus đang đo rate trong bao lâu?

**Đáp án:** **5 phút** trước mỗi mốc rule, không phải 1 phút. `interval` là chu kỳ ghi kết quả, `[5m]` là cửa sổ raw samples để tính rate.

### Bài D — Tác động của query_offset

Scheduler chạy lúc 12:06:00, group có `query_offset: 1m`. Query `rate(counter[5m])` sẽ nhìn cửa sổ nào?

**Đáp án:** Mốc đánh giá đã dịch là **12:05:00**; cửa sổ Prometheus 3.x là `(12:00,12:05]`. So với direct tại 12:06 có thể khác dù cả hai cùng biểu thức.

### Bài E — Khi nào có thể bỏ lỡ spike?

Gauge tăng từ 2 lên 90 và về 2 trong 20 giây; scrape interval 5 giây nhưng recording rule `sum(gauge)` chạy mỗi phút. Có bảo đảm recorded metric lưu 90 không?

**Đáp án:** Không. Dù raw có sample 90, rule instant có thể không chạy trong 20 giây spike. `max_over_time(gauge[5m])` ở rule có thể giữ được đỉnh đã scrape nếu spike còn trong cửa sổ khi rule chạy.

### Bài F — Tổng hợp ratio nhiều replica

Replica A có 5 lỗi/10 request, replica B 5 lỗi/990 request. Tỷ lệ lỗi toàn service bao nhiêu? Có thể lấy trung bình hai recorded ratios không?

**Đáp án:** `(5+5)/(10+990)=1%`. Trung bình hai tỷ lệ riêng ≈25,25%, **sai**. Cần tổng hợp errors và total requests riêng rồi chia.

### Bài G — Recorded rate là counter hay gauge?

Rule ghi `sum(rate(requests_total[5m]))`. Sau đó dùng `increase(recorded_rate[1h])` để tính request count có đúng không?

**Đáp án:** Không. Recorded output là tốc độ request/giây, biến động lên xuống, không phải counter tích lũy. Dùng raw `increase(requests_total[1h])` nếu còn dữ liệu, hoặc bài toán tích phân xấp xỉ có điều kiện nếu chỉ còn recorded rate.

### Bài H — Chi phí ghi thêm

Một rule có 2.000 output series, chạy mỗi 30 giây trong 30 ngày. Ước tính có bao nhiêu samples?

**Đáp án:** `2.000×(86.400/30)×30 = 172.800.000` samples. Đây không phải số byte. TSDB compression và index quyết định dung lượng.

### Bài I — Rule có output 1.500 series, limit 1.000

Rule group đặt `limit: 1000`. Có được lưu 1.000 series đầu tiên và bỏ 500 series cuối không?

**Đáp án:** **Không.** Khi vượt limit, kết quả của rule bị loại và evaluation báo lỗi. Phải giảm cardinality hoặc điều chỉnh giới hạn theo capacity thực.

### Bài J — Hai groups cùng interval có luôn đồng bộ?

Một group ghi `job:http_requests:rate5m`, group khác ngay lập tức dùng metric đó. Cả hai interval 30 giây. Có bảo đảm group downstream đọc sample vừa ghi ở cùng T không?

**Đáp án:** Không. Groups có thể chạy độc lập/đồng thời. Nếu cần thứ tự trong một vòng, bố trí rules phụ thuộc **cùng group theo thứ tự**, hoặc chấp nhận và kiểm thử độ trễ.

### Bài K — Rule mới và dashboard 14 ngày

Raw counter có lịch sử 14 ngày; recording rule mới tạo lúc 10:00 hôm nay. Query recorded 7 ngày trước trả No data. Vì sao?

**Đáp án:** Rule không tự tính lịch sử trước lúc triển khai. Nếu raw còn, query trực tiếp trên raw; muốn recorded history phải cân nhắc backfill có kiểm soát.

### Bài L — Đổi cửa sổ nhưng giữ metric name

Rule cũ ghi rate5m, rule mới dùng `rate(counter[10m])` nhưng vẫn tên `job:http_requests:rate5m`. Rủi ro gì?

**Đáp án:** Một recorded time series có lịch sử trộn hai ngữ nghĩa; dashboard, SLO và alerts có thể bị sai. Nên đổi tên/phiên bản, chạy song song khi cần và cập nhật consumers.

### Bài M — Recorded metric biến mất

Một recorded rate không xuất hiện trong 8 phút. Có thể kết luận job không có traffic không?

**Đáp án:** Không. Có thể input absent, rule lỗi, skipped iterations, rule bị đổi tên hoặc query sai nhãn. Phải kiểm tra raw traffic, `up`, rule health, timestamps và missed evaluations. Không chuyển No data thành 0.

### Bài N — Query direct và recorded có thể khác dù cùng T?

Rule được đánh giá ở 12:05 khi sample mới nhất chưa ingest. Sau đó sample nguồn timestamp 12:05 đến TSDB. Người dùng chạy direct query lịch sử tại 12:05 và thấy số khác recorded 12:05. Có thể xảy ra không?

**Đáp án:** Có, với pipeline/backend cho phép sample đến muộn. Recorded output thường không tự bị tính lại khi raw tới sau vòng rule. `query_offset` có thể giảm rủi ro nhưng thêm độ trễ.

### Bài O — Chọn giải pháp cho query ít sử dụng

Một query đọc 20 series, chạy trong vài mili giây, chỉ dùng mỗi tháng một lần để điều tra. Có nên lập recording rule mỗi 15 giây không?

**Đáp án:** Thường **không**. Rule tạo chi phí CPU/ghi nền liên tục nhưng ít lượt truy vấn. Giữ direct query sẽ đơn giản và linh hoạt hơn.

## 19. Checklist đưa recording rule vào production

- [ ] Đã xác định **câu hỏi vận hành**, giá trị của việc tính trước và đối tượng đọc kết quả.
- [ ] Có bằng chứng query direct chậm/tốn tài nguyên hoặc được dùng lặp lại nhiều lần.
- [ ] Biết metric nguồn là **counter, gauge, classic/native histogram** và các nhãn phân biệt.
- [ ] `rate()` của counter được áp dụng **trước** `sum()`.
- [ ] Với ratio, gộp tử/mẫu riêng rồi chia; không trung bình ratios không trọng số.
- [ ] Không áp dụng `rate()/increase()` vào recorded rate như vào counter gốc.
- [ ] Tên `level:metric:operations` phản ánh đúng đơn vị, aggregation level và cửa sổ.
- [ ] Rule group `interval` đủ dày cho mục tiêu hiển thị/alert nhưng không làm quá tải.
- [ ] Phân biệt `scrape_interval`, `evaluation_interval` và `query_range step`.
- [ ] Khi có `query_offset`, đã ghi rõ độ trễ, T được ghi và tác động đến SLO/alert.
- [ ] Nếu dùng `smoothed`, đã xem xét sample sau biên và offset cần thiết.
- [ ] Các rules phụ thuộc được sắp **cùng group theo đúng thứ tự** khi cần dữ liệu cùng vòng.
- [ ] Không phụ thuộc ngầm vào thứ tự của những groups độc lập.
- [ ] Labels output đúng contract; không bỏ nhãn cần cho dashboard/alert.
- [ ] Không đưa nhãn dynamic/high-cardinality không cần thiết vào output.
- [ ] Đã ước tính số series/samples mới, chi phí index, retention và remote write.
- [ ] Group `limit` được thiết kế chủ động; biết vượt limit làm rule evaluation lỗi.
- [ ] Đã test no-data, counter reset, label change và độ trễ ingest.
- [ ] Đã kiểm tra `promtool check config`, `promtool check rules` và `promtool test rules` khi thích hợp.
- [ ] Có giám sát `prometheus_rule_group_iterations_missed_total` và duration/failures.
- [ ] Có phương pháp kiểm tra **tuổi recorded sample** và phân biệt stale với giá trị 0.
- [ ] Đã đối chiếu direct và recorded tại **cùng evaluation timestamp** trước rollout.
- [ ] Alert dùng recorded data có kiểm thử end-to-end latency và no-data handling.
- [ ] Đã có kế hoạch đổi tên/version khi thay biểu thức, cửa sổ hoặc labels.
- [ ] Biết recording rule mới không tự có lịch sử trước khi triển khai.
- [ ] Backfill và retention dài hạn chỉ thực hiện theo quy trình có backup/rollback.
- [ ] Grafana dashboard có thể đọc recorded metric để nhanh, nhưng vẫn giữ truy vấn raw phục vụ incident/debug.

**Điểm cần nhớ:** Truy vấn trực tiếp tính một biểu thức **theo mốc T do người hỏi chọn**, trên raw samples còn lưu. Recording rule tính biểu thức đó **tại các T_rule định kỳ** và lưu output thành **một time series khác**. Đánh đổi là CPU/query latency giảm khi đọc lặp lại, nhưng thêm chi phí đánh giá nền, storage, độ trễ, độ phân giải và rủi ro missing recorded samples. Thiết kế tốt thường **ghi trước các đại lượng phổ biến và ổn định**, đồng thời **giữ raw queries để xác minh và điều tra**.

## Tài liệu tham khảo

1. [Prometheus — Defining recording rules: interval, limit, query_offset, reload, missed evaluations](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
2. [Prometheus — Best practices for recording rule names and aggregation](https://prometheus.io/docs/practices/rules/)
3. [Prometheus — Configuration: scrape_interval, evaluation_interval, rule_query_offset](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
4. [Prometheus — Querying basics: evaluation time, range selectors, lookback and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
5. [Prometheus — Query functions: rate, increase, over_time and histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
6. [Prometheus — Query operators: aggregation, vector matching, comparison](https://prometheus.io/docs/prometheus/latest/querying/operators/)
7. [Prometheus — HTTP API: instant/range queries and rules endpoint](https://prometheus.io/docs/prometheus/latest/querying/api/)
8. [Prometheus — Unit testing for rules with promtool](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
9. [Prometheus — TSDB storage and backfilling for recording rules](https://prometheus.io/docs/prometheus/latest/storage/)
10. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
11. [Prometheus — promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
12. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
