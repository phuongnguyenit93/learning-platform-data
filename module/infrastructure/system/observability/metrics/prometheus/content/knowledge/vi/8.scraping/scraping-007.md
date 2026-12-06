# Đọc up, scrape_duration_seconds và số mẫu của mỗi lần thu thập

## Mục tiêu bài học

Một endpoint `/metrics` có thể trả HTTP 200 nhưng Prometheus vẫn coi scrape là thất bại vì payload không hợp lệ hoặc vượt giới hạn ingest. Ngược lại, Prometheus có thể scrape thành công trong khi tất cả metrics nghiệp vụ đã bị một quy tắc relabeling loại bỏ. Muốn phân biệt các tình huống này, người vận hành phải đọc **metrics về chính quá trình scrape** do Prometheus tự sinh.

Bài thuộc chương **Thu thập** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`: từ mô hình scrape, discovery, relabeling đến PromQL, alerting, lưu trữ TSDB và Grafana. Các tín hiệu trọng tâm gồm:

- `up`: lần scrape target thành công (1) hay thất bại (0).
- `scrape_duration_seconds`: thời lượng một lần scrape, đo bằng giây.
- `scrape_samples_scraped`: số mẫu mà target cung cấp ở lần scrape.
- `scrape_samples_post_metric_relabeling`: số mẫu còn lại sau bước metric relabeling.
- `scrape_series_added`: số series mới được thêm trong lần scrape, mang tính xấp xỉ.

Sau bài học, bạn có thể đọc được năm tín hiệu theo `job` và `instance`; xác định scrape gần timeout, sample count sụt giảm, metric relabeling làm mất dữ liệu, target biến mất khỏi discovery và nguy cơ cardinality tăng; cuối cùng xây dashboard và alert để giám sát **đường thu thập telemetry**.

## 1. Metrics scrape phát sinh ở đâu?

Prometheus tổ chức targets thành **job** và **instance**. Ví dụ job `payment-api` có hai replica `payment-api-a:8080` và `payment-api-b:8080`. Sau discovery và target relabeling, Prometheus chạy scrape loop cho mỗi target. Trong một lần scrape, server gửi HTTP request, nhận metrics, parse, áp dụng metric relabeling rồi ingest sample được chấp nhận vào TSDB.

~~~mermaid
flowchart LR
    SD["Discovery / static_configs"] --> TR["Target relabeling"]
    TR --> SC["HTTP scrape /metrics"]
    SC --> PARSE["Parse và kiểm tra mẫu"]
    PARSE --> MR["Metric relabeling"]
    MR --> TSDB["TSDB metrics ứng dụng"]
    PARSE --> META["Thống kê quá trình scrape"]
    MR --> META
    META --> TSDB
    TSDB --> Q["PromQL → Grafana / Alert rules"]
~~~

**Quan trọng:** các metrics như `up`, `scrape_duration_seconds` và `scrape_samples_scraped` được **Prometheus tự tạo**, không cần ứng dụng tự instrument. Chúng thuộc các series nhận diện bằng nhãn đích. Ví dụ một lần scrape thành công:

~~~text
up{job="payment-api",instance="payment-api-a:8080"} 1
scrape_duration_seconds{job="payment-api",instance="payment-api-a:8080"} 0.42
scrape_samples_scraped{job="payment-api",instance="payment-api-a:8080"} 2400
scrape_samples_post_metric_relabeling{job="payment-api",instance="payment-api-a:8080"} 1700
scrape_series_added{job="payment-api",instance="payment-api-a:8080"} 18
~~~

Đây là các **số liệu giả định**, không phải output lấy từ hệ thống cụ thể. Một sample metrics **không đồng nghĩa** một HTTP request, một sự kiện hay một giao dịch. Một counter có thể tăng hàng nghìn lần giữa hai lần scrape mà vẫn chỉ được xuất thành một sample.

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| `job` | Tên job thu thập do `job_name` quy định | `payment-api` |
| `instance` | Nhãn nhận diện target, mặc định thường là địa chỉ `host:port` | `payment-api-a:8080` |
| `service`, `environment`, `region` | Nhãn do cấu hình, discovery hoặc relabeling thêm | `payment-api`, `prod`, `ap-southeast-1` |

Nhãn `instance` có thể được thay đổi qua relabeling, nên khi điều tra hãy xem cả target URL thực tế trong trang **Targets**, đừng mặc định nhãn này luôn là hostname có thật.

## 2. Đọc up: có scrape thành công không?

### 2.1. Phân biệt 1, 0 và không có dữ liệu

`up` là gauge nhị phân:

| Trạng thái | Diễn giải | Không nên suy diễn |
|---|---|---|
| `up=1` | Prometheus scrape và xử lý dữ liệu target **thành công** | API nghiệp vụ chắc chắn khỏe, không có lỗi 5xx hay latency cao |
| `up=0` | Lần scrape **thất bại** | Toàn bộ service đã dừng hoặc lỗi chắc chắn nằm ở network |
| **Không có series `up`** | Không có phần tử khớp selector tại thời điểm truy vấn | Tương đương `up=0` |

Lỗi scrape có thể xuất phát từ DNS, TCP, TLS, authentication, HTTP response, Content-Type, payload parsing, timeout, duplicate series hoặc các giới hạn mẫu/nhãn. Một HTTP 200 chưa chắc là thành công nếu Prometheus không parse hoặc ingest được dữ liệu theo yêu cầu.

Ngược lại, `up=1` vẫn có thể đi cùng số sample sau metric relabeling bằng 0. Điều này có nghĩa scrape thành công, nhưng các sample ứng dụng có thể đã bị lọc.

### 2.2. PromQL theo target và job

~~~promql
# Xem trạng thái target.
up{job="payment-api"}
~~~

~~~promql
# Chỉ giữ target scrape lỗi.
up{job="payment-api"} == 0
~~~

~~~promql
# Số target có up=1 tại thời điểm truy vấn.
sum by (job) (up{job="payment-api"})
~~~

~~~promql
# Số target hiện có series up.
count by (job) (up{job="payment-api"})
~~~

Tỷ lệ target scrape thành công:

~~~promql
sum by (job) (up{job="payment-api"})
/
count by (job) (up{job="payment-api"})
~~~

Ví dụ có 4 target, 3 target UP và 1 target DOWN thì tỷ lệ là `3/4 = 75%`. Nhưng nếu target DOWN **biến mất khỏi discovery**, số target được đếm có thể giảm từ 4 xuống 3 và tỷ lệ bỗng thành 100%. Vì vậy, tỷ lệ này **không thay** việc so sánh với số replica/target mong đợi từ inventory.

### 2.3. Target DOWN và target biến mất là hai tình huống khác nhau

~~~promql
# Đã có target trong scrape loop nhưng lần scrape thất bại.
up{job="payment-api"} == 0
~~~

~~~promql
# Không có bất cứ series up nào của job.
absent(up{job="payment-api"})
~~~

`absent()` giúp phát hiện **toàn bộ job không có series**, không cho biết một instance nào đó đã mất nếu các instance khác vẫn còn. Có thể dùng selector đầy đủ cho instance cố định, hoặc một nguồn inventory/reconciliation để so sánh số target kỳ vọng với target đang phát hiện.

Target bị `relabel_configs` loại **trước scrape** sẽ không có một scrape loop tiếp tục sinh `up=0` cho target đó. Khi target biến khỏi service discovery, dữ liệu cũ có thể trở thành stale và không còn xuất hiện trong instant query. Không có series khác với giá trị 0.

### 2.4. Lịch sử scrape thành công

~~~promql
avg_over_time(up{job="payment-api"}[30m])
~~~

Vì `up` nhận giá trị 0 hoặc 1, trung bình theo thời gian xấp xỉ tỷ lệ **các lần scrape đã được ghi nhận thành công** trong cửa sổ 30 phút. Chỉ số này **không** đại diện trực tiếp cho availability của ứng dụng:

- Không tính những thời điểm **không có sample** như các scrape thất bại.
- Nếu Prometheus dừng, nó không thể tự ghi `up=0` cho toàn bộ khoảng downtime.
- Target trả metrics thành công không chứng minh xử lý nghiệp vụ thành công.

Khi cần availability theo người dùng, bổ sung blackbox probe hoặc metrics lỗi/độ trễ ứng dụng.

## 3. Đọc scrape_duration_seconds: lần scrape mất bao lâu?

`scrape_duration_seconds` là gauge đo **thời lượng của một lần scrape**, đơn vị **giây**. Nó khác với thời gian phản hồi API nghiệp vụ. Nếu giá trị là `0.42`, quá trình scrape mất khoảng **420 ms**; nếu giá trị là `8.5`, lần scrape mất **8,5 giây**.

Ví dụ cấu hình:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
~~~

`scrape_interval` là chu kỳ chạy scrape; `scrape_timeout` là thời hạn của từng lần scrape và không được dài hơn interval. Khi scrape thường xuyên gần timeout, mạng chậm, exporter phải tính số liệu tốn kém hoặc payload quá lớn có thể gây thất bại.

### 3.1. Truy vấn duration

~~~promql
scrape_duration_seconds{job="payment-api"}
~~~

~~~promql
max_over_time(scrape_duration_seconds{job="payment-api"}[15m])
~~~

~~~promql
avg_over_time(scrape_duration_seconds{job="payment-api"}[15m])
~~~

~~~promql
max by (job) (scrape_duration_seconds{job="payment-api"})
~~~

Các truy vấn trên lần lượt cho thời lượng gần nhất, thời lượng lớn nhất trong 15 phút, trung bình 15 phút và target có duration lớn nhất trong job (sau khi tổng hợp). Đừng dùng `rate(scrape_duration_seconds[5m])` để tính “thời gian scrape trung bình”: duration thay đổi lên xuống giữa các lần scrape và không phải counter.

### 3.2. So sánh với scrape_timeout_seconds

Nếu bật `extra_scrape_metrics: true` trên phiên bản Prometheus hỗ trợ, hệ thống xuất thêm gauge `scrape_timeout_seconds` và một số chỉ số giới hạn khác:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    extra_scrape_metrics: true
    static_configs:
      - targets: ["payment-api-a:8080"]
~~~

Tỷ lệ dùng ngân sách timeout:

~~~promql
scrape_duration_seconds{job="payment-api"}
/
scrape_timeout_seconds{job="payment-api"}
~~~

Nếu duration = 8,5 giây và timeout = 10 giây, tỷ lệ = `0.85` hay **85%**. Truy vấn để xem target đã scrape thành công nhưng gần timeout:

~~~promql
(
  scrape_duration_seconds{job="payment-api"}
  /
  scrape_timeout_seconds{job="payment-api"}
) > 0.8
and on (job, instance)
  (up{job="payment-api"} == 1)
~~~

Điều kiện `up==1` chỉ giữ trường hợp scrape thành công. Cần có cảnh báo `up==0` riêng vì target đã timeout có thể không còn xuất hiện trong kết quả của truy vấn trên. `extra_scrape_metrics` là cấu hình bổ sung: nếu `scrape_timeout_seconds` không có, hãy kiểm tra version/config trước khi diễn giải như timeout bằng 0.

## 4. Đọc số mẫu trước và sau metric relabeling

### 4.1. scrape_samples_scraped: số mẫu được xuất

`scrape_samples_scraped` cho biết số sample mà target cung cấp trong một lần scrape. Một sample là giá trị metrics theo thời điểm scrape, **không phải một request hoặc một giao dịch nghiệp vụ**.

~~~text
scrape_samples_scraped{job="payment-api",instance="payment-api-a:8080"} 2400
~~~

Cách đọc: endpoint xuất 2.400 sample ở lần thu thập được ghi nhận. Số này có thể thay đổi do ứng dụng thêm metric, histogram bucket, tập nhãn mới hoặc cập nhật exporter/client library. Một counter request có thể tăng hàng nghìn lần giữa hai lần scrape nhưng vẫn chỉ đóng góp một sample trong mỗi scrape.

### 4.2. scrape_samples_post_metric_relabeling: số mẫu còn lại

`scrape_samples_post_metric_relabeling` đếm số sample sau khi thực thi `metric_relabel_configs`. Ví dụ:

~~~text
scrape_samples_scraped{job="payment-api",instance="payment-api-a:8080"} 2400
scrape_samples_post_metric_relabeling{job="payment-api",instance="payment-api-a:8080"} 1700
~~~

Có thể suy ra khoảng **700 sample bị loại** và tỷ lệ giữ lại là **1.700/2.400 ≈ 70,8%**. Con số 70,8% không mặc nhiên là lỗi: có thể chủ động bỏ metrics debug. Tuy nhiên, nếu tỷ lệ sụt sau một lần deploy, cần kiểm tra thay đổi quy tắc drop.

Hai metrics mô tả bước scrape trước/sau relabeling. Chúng **không tự chứng minh tất cả sample đã được lưu bền vững vào TSDB** hoặc đã gửi thành công đến remote storage. Lỗi ingest, sample limit và lỗi remote write cần được kiểm tra riêng.

### 4.3. Truy vấn PromQL để so sánh

~~~promql
scrape_samples_scraped{job="payment-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="payment-api"}
~~~

Chênh lệch theo target:

~~~promql
scrape_samples_scraped{job="payment-api"}
-
scrape_samples_post_metric_relabeling{job="payment-api"}
~~~

Tỷ lệ giữ lại, chỉ cho target scrape thành công và có sample đầu vào:

~~~promql
(
  scrape_samples_post_metric_relabeling{job="payment-api"}
  /
  scrape_samples_scraped{job="payment-api"}
)
and on (job, instance)
  (scrape_samples_scraped{job="payment-api"} > 0)
and on (job, instance)
  (up{job="payment-api"} == 1)
~~~

Điều kiện số mẫu đầu vào >0 tránh chia cho 0, có thể sinh NaN. Điều kiện `up=1` ngăn việc hiểu thống kê của một scrape thất bại như kết quả đầy đủ.

Tổng sample sau relabeling tại các target đang xuất hiện trong job:

~~~promql
sum by (job) (
  scrape_samples_post_metric_relabeling{job="payment-api"}
)
~~~

Đây là **tổng ảnh chụp của lần scrape gần nhất**, không phải counter tích lũy về lượng dữ liệu ingest. Nếu số target giảm, tổng có thể giảm dù từng target còn lại không đổi. Hãy xem cùng `count by(job)(up)` để tránh nhầm thay đổi quy mô replica với thay đổi số metric.

### 4.4. Ví dụ ảnh hưởng của metric relabeling

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "payment-api-a:8080"
          - "payment-api-b:8080"
        labels:
          service: payment-api
          environment: staging

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "payment_debug_.*"
        action: drop
~~~

Với ví dụ 2.400 sample trước và 1.700 sample sau, **có thể** có 700 sample khớp mẫu `payment_debug_.*` và bị drop. Nhưng chỉ số lượng không cho biết tên metric bị drop; phải xem đúng cấu hình đang chạy.

| Cơ chế | Thời điểm áp dụng | Tác động |
|---|---|---|
| `relabel_configs` | Sau discovery, trước scrape | Đổi nhãn/địa chỉ hoặc bỏ hẳn target |
| `metric_relabel_configs` | Sau scrape, trước ingest | Đổi nhãn hoặc loại sample từ endpoint |
| Instrumentation/exporter | Trước khi trả `/metrics` | Quyết định sample được phát ra |
| `sample_limit` | Trên số mẫu sau metric relabeling | Nếu vượt giới hạn, **cả lần scrape thất bại** |

Metric relabeling diễn ra **sau khi tải payload**, nên drop 700 sample có thể giảm lượng dữ liệu ingest nhưng **không giảm công tạo metrics ở ứng dụng hoặc băng thông response**. Muốn giảm chi phí nguồn, phải chỉnh instrumentation hoặc exporter. Các metrics tự sinh của Prometheus như `up` không chịu `metric_relabel_configs` như các sample do endpoint xuất ra.

### 4.5. Khi nào sample count thay đổi là bình thường?

- Release thêm/bỏ metric hoặc đổi histogram buckets.
- Replica scale up/down, làm tổng theo job đổi dù count theo target ổn định.
- Traffic khiến các tổ hợp nhãn mới xuất hiện lần đầu.
- Exporter bật/tắt collector, đổi phiên bản hoặc cấu hình relabel.
- Lỗi scrape làm số count không phản ánh nội dung hợp lệ thường ngày.

Giá trị `up=1` với `scrape_samples_post_metric_relabeling=0` là một trường hợp cần điều tra: endpoint có thể trả mẫu rồi tất cả bị drop. Nhưng `up=1` với `scrape_samples_scraped=0` cũng có thể hợp lệ nếu endpoint cố ý chưa có metric động nào.

## 5. Đọc scrape_series_added và cardinality

`scrape_series_added` là **số series mới được thêm trong một lần scrape**, mang tính xấp xỉ, không phải tổng active series.

~~~text
scrape_series_added{job="payment-api",instance="payment-api-a:8080"} 18
~~~

Nếu số này cao liên tục, có thể ứng dụng đang tạo các tập label khác nhau theo mỗi sự kiện. Ví dụ không nên dùng:

~~~text
http_requests_total{route="/pay",request_id="req-001"} 1
http_requests_total{route="/pay",request_id="req-002"} 1
~~~

Mỗi `request_id` làm phát sinh series riêng. Không đặt `request_id`, `transaction_id`, `user_id`, email, URL chứa ID hay message lỗi động trong labels. Thay bằng các chiều hữu hạn như `method`, `provider`, `status_code` và route template.

~~~promql
scrape_series_added{job="payment-api"}
~~~

~~~promql
max_over_time(scrape_series_added{job="payment-api"}[30m])
~~~

Chỉ số này **không phải counter tăng dần**; không dùng `rate(scrape_series_added[5m])` để tính số series mới/giây. Khi nghiên cứu áp lực TSDB, xem cùng `prometheus_tsdb_head_series` và các metrics head series created/removed, bộ nhãn, số target và số buckets.

## 6. Các metrics bổ sung về giới hạn scrape

Với `extra_scrape_metrics: true`, một số bản Prometheus hiện hành có thể sinh:

| Metric | Ý nghĩa | Cần lưu ý |
|---|---|---|
| `scrape_timeout_seconds` | Ngưỡng timeout của target, đơn vị giây | So sánh với duration |
| `scrape_sample_limit` | Ngưỡng sample sau metric relabeling | `0` nghĩa là không đặt giới hạn |
| `scrape_body_size_bytes` | Số byte response chưa nén | Có giá trị đặc biệt khi lỗi |

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    sample_limit: 4000
    extra_scrape_metrics: true
    static_configs:
      - targets: ["payment-api-a:8080"]
~~~

Mức dùng sample limit chỉ với target **đã đặt limit dương**:

~~~promql
scrape_samples_post_metric_relabeling{job="payment-api"}
/
(scrape_sample_limit{job="payment-api"} > 0)
~~~

Nếu sample limit là 4.000, số sample sau relabel là 3.600 thì mức sử dụng là **90%**. Tránh chia trực tiếp cho 0 vì target không đặt giới hạn sẽ cho `+Inf`/NaN, làm biểu đồ khó hiểu.

Khi số sample sau relabel **vượt `sample_limit`**, toàn bộ scrape được coi là **thất bại**, dù HTTP endpoint trả 200. Các giới hạn khác như `body_size_limit`, `label_limit` hoặc giới hạn chiều dài nhãn cũng có thể làm `up=0`.

Theo tài liệu Prometheus, `scrape_body_size_bytes` hiển thị kích thước response chưa nén khi thành công. Nếu scrape thất bại do `body_size_limit`, giá trị có thể là **-1**; với các lỗi scrape khác, giá trị có thể là **0**. Đừng diễn giải mọi giá trị 0/-1 là response nhỏ và hợp lệ.

**Tương thích phiên bản:** Tài liệu cũ có thể mô tả flag `extra-scrape-metrics`, trong khi cấu hình mới có tùy chọn `extra_scrape_metrics` ở global hoặc job. Kiểm tra `promtool check config` theo **phiên bản đang chạy** trước khi triển khai.

## 7. Đọc một lần scrape thực tế: kết hợp các chỉ số

Giả sử job `payment-api` có hai target, chu kỳ 15 giây, timeout 10 giây. Bảng sau là **số liệu minh họa** ở một thời điểm:

| Chỉ số | Instance A | Instance B |
|---|---:|---:|
| `up` | 1 | 0 |
| `scrape_duration_seconds` | 0,42 | 10,00 |
| `scrape_samples_scraped` | 2.400 | 0 |
| `scrape_samples_post_metric_relabeling` | 1.700 | 0 |
| `scrape_series_added` | 18 | 0 |
| `scrape_timeout_seconds` | 10 | 10 |

**Instance A:** Scrape thành công, mất 420 ms, có 2.400 sample đầu vào và 1.700 sample sau relabeling, chênh lệch 700. Có 18 series mới ước lượng; cần xem chuỗi thời gian để biết đó là đợt khởi động hay churn liên tục.

**Instance B:** `up=0` và duration bằng 10 giây gợi ý timeout, nhưng chưa đủ để xác định. Các giá trị samples=0 ở đây **không chứng minh exporter thực sự không có metric**: lần scrape đã thất bại. Cần mở **Targets → Last Error** và kiểm tra mạng/exporter.

Bảng này cũng **không thể** chứng minh service đã xử lý 1.700 request, hay availability của API là 50%. Đó là metrics của **đường thu thập**, không phải metrics từ người dùng cuối.

### 7.1. Ma trận dấu hiệu

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| `up=0`, duration gần timeout | Exporter chậm, network timeout, response lớn | Target Last Error, logs, thời gian tạo response |
| `up=0`, duration rất ngắn | DNS, connect refused, TLS, auth, HTTP status, parse error | Mã HTTP, headers, lỗi parser/transport |
| `up=1`, scraped >0, post=0 | Metric relabeling drop toàn bộ sample | Quy tắc `metric_relabel_configs` và output `/metrics` |
| `up=1`, scraped=0 | Endpoint hợp lệ nhưng chưa có metric hoặc thiết kế exporter đặc thù | Nội dung response và metric contract |
| Post-relabeled giảm mạnh | Quy tắc drop đổi, metric bị bỏ, target thay đổi | Deployment diff, raw samples, số target |
| `scrape_series_added` cao liên tục | Nhãn động, series churn, tăng cardinality | Tập labels và TSDB head series |
| Không còn series `up` | Discovery thay đổi, target bị drop hoặc Prometheus/query sự cố | Target discovery, relabeling, trạng thái Prometheus |
| `up=1` nhưng alert SLO không có dữ liệu | Metric bị đổi tên, thiếu nhãn, bị relabel bỏ | Truy vấn raw metric và rules |

### 7.2. Vì sao HTTP 200 chưa chứng minh scrape thành công?

Kết nối HTTP có thể thành công nhưng payload metrics không hợp lệ, thiếu Content-Type cần thiết, chứa duplicate series hoặc vi phạm `sample_limit`/label limit. Prometheus phải hoàn tất parse và xử lý theo cấu hình thì `up` mới bằng 1.

Khi điều tra, mở trang **Status → Targets**, xem **Last Scrape**, **Scrape Duration** và **Last Error**, sau đó gọi endpoint từ **môi trường mạng của Prometheus**. Một lệnh `curl` trên laptop có thể hoạt động trong khi container/Pod Prometheus không thể kết nối target do DNS, firewall hoặc network policy.

## 8. Thiết kế dashboard PromQL cho scrape health

Một dashboard Grafana phù hợp nên có những panel sau:

| Panel | PromQL | Đơn vị/diễn giải |
|---|---|---|
| Scrape health | `up{job="payment-api"}` | 0/1 theo target |
| Target hiện diện | `count(up{job="payment-api"})` | Số target |
| Target scrape thành công | `sum(up{job="payment-api"})` | Số target |
| Duration hiện tại | `scrape_duration_seconds{job="payment-api"}` | Seconds |
| Duration lớn nhất 15 phút | `max_over_time(scrape_duration_seconds{job="payment-api"}[15m])` | Seconds |
| Mẫu được xuất | `scrape_samples_scraped{job="payment-api"}` | Samples/scrape |
| Mẫu qua relabeling | `scrape_samples_post_metric_relabeling{job="payment-api"}` | Samples/scrape |
| Series mới ước lượng | `scrape_series_added{job="payment-api"}` | New series/scrape |

Cấu hình chú giải như `{{job}} / {{instance}}` giúp xác định target. Hiển thị duration bằng giây (hoặc quy đổi sang mili giây trong panel), sample count bằng **samples per scrape**. Không đặt đơn vị samples/s nếu chưa thực sự chuyển đổi sang tốc độ.

Nếu Grafana cho phép biến `No data` thành giá trị 0, cần dùng cẩn thận. **Không có series** khác với `up=0`; thay cả hai thành 0 sẽ che lỗi discovery hoặc server giám sát dừng.

### 8.1. Ước lượng lượng dữ liệu theo ngày

Giả sử một target có khoảng **1.700 sample sau metric relabeling** mỗi **15 giây** và luôn scrape thành công. Số sample theo lý thuyết của **metrics ứng dụng** trong một ngày:

\[
N_{\mathrm{day}}
\approx 1700\times \frac{86\,400}{15}
=9\,792\,000\ \mathrm{samples/ngày/target}.
\]

Con số này **chưa gồm mọi metrics tự sinh**, chưa tính mất scrape, staleness, thay đổi số series, retention hay nén TSDB. Nhưng nó cho thấy tăng vài trăm sample trong mỗi scrape có thể tạo thêm hàng triệu mẫu/ngày khi nhân với số target và thời gian vận hành.

## 9. Alerting rules về scrape và chất lượng dữ liệu

Những rule dưới đây là **mẫu tham khảo** cho job `payment-api`. Phải hiệu chỉnh `for` và các ngưỡng theo baseline thực tế.

~~~yaml
groups:
  - name: payment-scrape-health
    interval: 30s
    rules:
      - alert: PaymentAPIScrapeFailed
        expr: up{job="payment-api"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Không scrape được {{ $labels.instance }}"
          description: "Kiểm tra DNS, HTTP/TLS, timeout, parser và scrape limits."

      - alert: PaymentAPIScrapeNearTimeout
        expr: |
          (
            scrape_duration_seconds{job="payment-api"}
            /
            scrape_timeout_seconds{job="payment-api"}
          ) > 0.8
          and on (job, instance)
          (up{job="payment-api"} == 1)
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape của {{ $labels.instance }} dùng >80% timeout"

      - alert: PaymentAPIMetricsFilteredToZero
        expr: |
          (scrape_samples_post_metric_relabeling{job="payment-api"} == 0)
          and on (job, instance)
          (scrape_samples_scraped{job="payment-api"} > 0)
          and on (job, instance)
          (up{job="payment-api"} == 1)
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape thành công nhưng không còn mẫu sau relabeling"
~~~

Cách hiểu:

- `PaymentAPIScrapeNearTimeout` yêu cầu `extra_scrape_metrics: true` để có `scrape_timeout_seconds`.
- `PaymentAPIMetricsFilteredToZero` chỉ nên bật cho job **kỳ vọng luôn có sample** sau relabeling.
- `for: 2m` yêu cầu điều kiện còn đúng liên tục đủ lâu trước khi alert chuyển firing.
- Cảnh báo scrape failure không phát hiện **đầy đủ mọi trường hợp target biến mất** khỏi service discovery.

Cảnh báo toàn bộ job không còn series:

~~~yaml
# Đặt đoạn này dưới groups[].rules trong một rule file thực tế.
- alert: PaymentAPIJobAbsent
  expr: absent(up{job="payment-api"})
  for: 5m
  labels:
    severity: critical
    team: platform
  annotations:
    summary: "Không thấy bất kỳ target nào thuộc job payment-api"
~~~

Lưu ý: `absent(up{job="payment-api"})` chỉ phát hiện **toàn bộ job vắng mặt**. Nếu thiếu 1 trong 3 replica, cần nguồn đếm số replica/target kỳ vọng, hoặc một selector cụ thể theo instance.

Kiểm tra syntax:

~~~bash
promtool check config prometheus.yml
promtool check rules payment-scrape-health.rules.yml
~~~

Sau khi nạp rules, xem `/api/v1/rules`, `/api/v1/alerts`, dữ liệu thực và routing Alertmanager. Rule được parse thành công chưa đồng nghĩa alert được đánh giá như dự kiến ở các tình huống edge case.

## 10. Quy trình điều tra thiếu hoặc sai dữ liệu

Khi dashboard Prometheus/Grafana đột nhiên có khoảng trống, thực hiện tuần tự:

1. **Target có tồn tại không?** Kiểm tra `up{job="...",instance="..."}`. Nếu không có series, xem discovery và target relabeling. Nếu có `up=0`, chuyển bước tiếp.
2. **Prometheus ghi nhận lỗi gì?** Mở trang Targets hoặc `/api/v1/targets`, đọc `lastError`, `lastScrape` và logs. Không suy ra nguyên nhân chỉ từ `up`.
3. **Kết nối từ đúng nơi chạy Prometheus.** Kiểm tra hostname, port, `metrics_path`, HTTP scheme, auth, TLS, Content-Type, parse errors; thử request từ container/Pod hoặc môi trường mạng tương đương.
4. **Duration có gần timeout?** Xem `scrape_duration_seconds`, `scrape_timeout_seconds`; đo độ dài response và thời gian exporter xử lý.
5. **Các mẫu bị lọc bao nhiêu?** So sánh `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling`; xem metric contract và `metric_relabel_configs`.
6. **Series có tăng bất thường?** Kiểm tra `scrape_series_added`, head series, nhãn động, histogram buckets và số target.
7. **Query/rule/panel có đúng không?** Kiểm tra raw metric, PromQL selectors, recording/alerting rules, datasource Grafana và range thời gian. Tách riêng sự cố thu thập khỏi sự cố dashboard.

Các tình huống lỗi thường gặp:

| Lỗi | Dấu hiệu | Cách xử lý |
|---|---|---|
| Dùng `localhost` sai giữa container | `up=0`, connect refused | Dùng DNS service và network thích hợp |
| Exporter tính metrics quá lâu | Duration sát timeout | Tối ưu exporter, cache phép tính nặng, xét khoảng scrape và timeout |
| Regex drop quá rộng | `up=1` nhưng post thấp hoặc 0 | Rà soát và sửa metric relabeling |
| Vượt sample limit | HTTP có thể 200 nhưng `up=0` | Giảm series/nhãn; điều chỉnh limit dựa trên ngân sách |
| Target biến mất | Series `up` biến khỏi instant query | Kiểm tra discovery/relabeling và inventory |
| TSDB tăng nhanh | `scrape_series_added` cao kéo dài | Loại labels chứa ID hoặc giá trị động |
| Panel tô xanh khi không có dữ liệu | No data bị thay bằng 0 | Tách absent, 0 và NaN trong dashboard |
| `up=1`, request 5xx tăng | Scrape hoạt động nhưng ứng dụng lỗi | Thêm metrics lỗi, độ trễ và blackbox/SLO |

## 11. Bài tập tự kiểm tra

### Bài A — Tính số mẫu bị loại

~~~text
up{job="checkout",instance="a:8080"} 1
scrape_duration_seconds{job="checkout",instance="a:8080"} 0.25
scrape_samples_scraped{job="checkout",instance="a:8080"} 1200
scrape_samples_post_metric_relabeling{job="checkout",instance="a:8080"} 900
scrape_series_added{job="checkout",instance="a:8080"} 3
~~~

**Yêu cầu:** Tính số mẫu bị loại, tỷ lệ giữ và giải thích có thể suy ra số request đã xử lý hay không.

**Hướng giải:** 1.200 − 900 = **300 sample**, tỷ lệ giữ 900/1.200 = **75%**. Không suy ra request count. `scrape_series_added=3` là số series mới ước lượng, không phải số request.

### Bài B — Hai target có up=0

Target A có `scrape_duration_seconds=9.98`, target B có duration `0.03`; cả hai có timeout 10 giây.

**Hướng giải:** A đáng nghi timeout, B có thể gặp lỗi nhanh như DNS, connect refused, TLS hoặc parse; không thể khẳng định chỉ từ duration. Xem **Last Error** của mỗi target để biết nguyên nhân.

### Bài C — Tỷ lệ target UP tăng khi thiếu replica

Trước deploy: `sum(up)=3` và `count(up)=4`. Sau deploy: một target DOWN bị bỏ khỏi discovery, nên `sum(up)=3` và `count(up)=3`.

**Hướng giải:** Tỷ lệ từ 75% thành 100% vì **mẫu số giảm**. Cần kiểm tra số replica kỳ vọng và target discovery, không kết luận sự cố đã tự hết.

### Bài D — Gần timeout

Target có `scrape_duration_seconds=8.3` và `scrape_timeout_seconds=10`. Tính tỷ lệ và viết biểu thức tìm các target vượt 80%.

~~~promql
(
  scrape_duration_seconds{job="checkout"}
  /
  scrape_timeout_seconds{job="checkout"}
) > 0.8
~~~

**Hướng giải:** 8,3/10 = **0,83** nên target khớp. `scrape_timeout_seconds` cần được bật qua `extra_scrape_metrics` ở phiên bản hỗ trợ.

### Bài E — Nhãn gây churn

Sau release, `scrape_series_added` cao liên tục và TSDB head series tăng. Một counter có label `transaction_id`.

**Hướng giải:** Đổi instrumentation để giữ nhãn hữu hạn như `provider`, `result`, `method`. Dùng log/trace có phân quyền để tra từng transaction ID. Theo dõi lại series added và head series sau sửa.

## 12. Checklist trước khi đưa vào production

- [ ] Có dashboard theo `job`/`instance` cho `up`, duration, sample count trước/sau relabeling và `scrape_series_added`.
- [ ] Cảnh báo `up=0` và trường hợp target/job absent được thiết kế theo inventory kỳ vọng.
- [ ] Không nhầm `up=1` với ứng dụng khỏe; có metrics SLO lỗi/latency riêng.
- [ ] `scrape_interval`/`scrape_timeout` phù hợp với chi phí exporter và độ nhạy giám sát.
- [ ] Các phép chia cho `scrape_sample_limit` loại trường hợp limit bằng 0.
- [ ] Khi số mẫu giảm, đã kiểm tra số target, relabeling và metric contract.
- [ ] Đã phân biệt số sample trong mỗi scrape với số sự kiện hoặc request của ứng dụng.
- [ ] Đã kiểm tra cardinality, không dùng ID động trong metric labels.
- [ ] Scrape failure được điều tra từ Last Error, không suy luận chỉ từ duration.
- [ ] Grafana phân biệt no data, giá trị 0 và NaN, tránh hiển thị trạng thái khỏe sai.
- [ ] `promtool check config` và `promtool check rules` đạt theo phiên bản thực tế.
- [ ] Các alerts có `for`, phạm vi và điều kiện dữ liệu đủ rõ để hạn chế nhiễu.

**Điểm cần nhớ:** Hãy đọc trạng thái thu thập theo thứ tự **target có tồn tại → `up` là 0 hay 1 → duration có sát timeout → số mẫu trước/sau relabeling → `scrape_series_added` có churn không**. Chuỗi kiểm tra này xác định sự cố telemetry nhanh, tránh che mất target hoặc metric và giúp kiểm soát chi phí Prometheus TSDB.

## Tài liệu tham khảo

1. [Prometheus — Jobs and instances: metrics tự sinh](https://prometheus.io/docs/concepts/jobs_instances/)
2. [Prometheus — Configuration: scrape, limits và relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
3. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
4. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
5. [Prometheus — Querying basics, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
6. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/)
