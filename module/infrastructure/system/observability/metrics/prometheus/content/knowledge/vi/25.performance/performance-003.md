# Tốc độ thay đổi tập nhãn và chi phí tạo chuỗi mới

## Mục tiêu bài học

Trong Prometheus, một time series không chỉ có *tên metric*: nó được nhận diện bởi **tên metric và toàn bộ tập cặp nhãn–giá trị**. Nếu tập nhãn thay đổi liên tục, Prometheus phải tiếp nhận nhiều series khác nhau, ngay cả khi tất cả chỉ mô tả cùng một loại sự kiện nghiệp vụ.

Ví dụ, ứng dụng xuất một counter đo HTTP requests:

~~~text
http_requests_total{job="checkout-api",route="/orders/{id}",code="200"} 100
~~~

Nếu mọi request được gắn thêm `request_id` duy nhất:

~~~text
http_requests_total{job="checkout-api",route="/orders/{id}",code="200",request_id="req-000001"} 1
http_requests_total{job="checkout-api",route="/orders/{id}",code="200",request_id="req-000002"} 1
http_requests_total{job="checkout-api",route="/orders/{id}",code="200",request_id="req-000003"} 1
~~~

thì mỗi giá trị `request_id` tạo **một time series mới**. Một dashboard chỉ cần tốc độ request theo route có thể vô tình khiến TSDB phải quản lý hàng trăm nghìn series thoáng qua.

Bài thuộc chương **Hiệu năng** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, gắn thiết kế nhãn với scrape, discovery/relabeling, TSDB/WAL, PromQL, recording rules, Grafana và chi phí vận hành.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **cardinality**, **churn (tốc độ tạo và biến mất series)**, ingest samples và số target.
2. Giải thích vì sao cardinality hiện tại thấp vẫn có thể đi cùng churn cao và tải TSDB lớn.
3. Xác định những nguồn nhãn động: request ID, raw path, session ID, pod UID, container/task ID, rollout hash và nhãn exporter tự đổi.
4. Theo dõi `prometheus_tsdb_head_series_created_total`, `...removed_total`, `...head_series` và `scrape_series_added` đúng ngữ nghĩa.
5. Ước lượng chi phí theo **số series tạo mới/giây, số sample/series, kích thước label set, nhịp scrape** và retention.
6. Phân biệt ảnh hưởng lên RAM, CPU, inverted index/postings, WAL, compaction, remote write và query.
7. Điều tra nguồn churn theo job/instance bằng scrape metrics và phân tích cardinality TSDB.
8. Sửa instrumentation bằng nhãn hữu hạn, ổn định và hợp đồng metrics rõ ràng; dùng relabeling có kiểm soát khi chưa thể sửa nguồn.
9. Thiết kế cảnh báo, giới hạn an toàn và kế hoạch rollout để không làm mất telemetry quan trọng.
10. Thực hành phân tích tình huống, đọc PromQL, và hoàn thành checklist production.

**Thông điệp chính:** **Nhiều series đang tồn tại** và **tạo quá nhiều series mới mỗi giây** là hai vấn đề khác nhau. Cần đo và xử lý cả **số lượng** lẫn **tốc độ thay đổi tập nhãn**.

## 1. Những khái niệm bắt buộc phân biệt

### 1.1. Time series identity là cả tập nhãn

Theo mô hình dữ liệu Prometheus, một time series có định danh bởi tên metric và các nhãn:

~~~text
http_requests_total{job="api",instance="a:8080",method="GET",route="/orders",code="200"}
~~~

Đổi một cặp nhãn là đổi identity:

~~~text
http_requests_total{job="api",instance="a:8080",method="GET",route="/orders",code="500"}
~~~

Hai mẫu ở trên thuộc **hai series khác nhau** vì `code` khác. Nếu chỉ **giá trị sample** thay đổi trên cùng tập nhãn, đó là một **sample mới của cùng series**, không phải một series mới.

Tên metric thực chất tham gia identity như nhãn đặc biệt `__name__`. Các external/target/metric labels sau các giai đoạn relabeling ảnh hưởng tập nhãn được lưu thực tế.

### 1.2. Cardinality: có bao nhiêu identity cần quản lý?

Trong bài này, đặt:

\[
C_{\text{head}}(t)=\text{số time series hiện nằm trong TSDB head tại thời điểm }t.
\]

Chỉ báo quan sát thường dùng:

~~~promql
prometheus_tsdb_head_series
~~~

Đây là **số series thuộc head**, không phải số active targets, số requests/giây hoặc tổng distinct series đã từng xuất hiện trong toàn bộ retention. Một series đã ngừng xuất sample có thể vẫn còn ở head cho tới khi GC/truncation loại bỏ; vì vậy không gọi `head_series` là “số series đang gửi sample ngay lúc này”.

### 1.3. Churn: mỗi đơn vị thời gian có bao nhiêu series mới?

Đặt:

\[
\lambda_{\text{create}} =
\frac{\text{số lần tạo series mới trong một khoảng}}{\text{độ dài khoảng tính bằng giây}}.
\]

Đơn vị **series/giây**. Trong Prometheus server, có thể ước lượng từ:

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Metric là **counter số lần tạo series trong head**, không phải counter HTTP requests. Chú ý khi process restart, counter reset và series có thể được dựng lại: cần ghép `up`, `process_start_time_seconds`, triển khai và dữ liệu từ giám sát ngoài khi phân tích churn trong khoảng restart.

Tốc độ loại khỏi head, thường liên quan head truncation/garbage collection:

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

**Không đồng nhất** “series removed khỏi head” với “ứng dụng vừa ngừng xuất nhãn ở scrape hiện tại”. Việc removed phụ thuộc cách TSDB giữ series và các chu kỳ compaction/truncation.

### 1.4. So sánh bốn đại lượng

| Chỉ báo | Câu hỏi | Đơn vị | Đọc qua |
|---|---|---|---|
| Head cardinality | Trong head đang có bao nhiêu series? | series | `prometheus_tsdb_head_series` |
| Creation churn | Head phải tạo bao nhiêu identity mới mỗi giây? | series/s | `rate(...series_created_total[5m])` |
| Removal | Bao nhiêu identity bị loại khỏi head mỗi giây? | series/s | `rate(...series_removed_total[5m])` |
| Sample ingest | Có bao nhiêu sample mới được append mỗi giây? | samples/s | `rate(...head_samples_appended_total[5m])` |
| Scrape-target churn | Một target có bao nhiêu identity mới trong mỗi lần scrape? | series/scrape | `scrape_series_added` |

Đối với `head_samples_appended_total`, các bản Prometheus mới có thể có label `type` như float/histogram; khi aggregate qua các loại sample phải giữ/loại nhãn `type` có chủ đích.

### 1.5. “Churn thấp” không đồng nghĩa “cardinality thấp”

Hai hệ thống giả định có cùng số series hiện tại:

| | Hệ thống A | Hệ thống B |
|---|---:|---:|
| `head_series` gần hiện tại | 100.000 | 100.000 |
| Tạo series mới trung bình | 2/s | 100/s |
| Series created trong 1 giờ | 7.200 | 360.000 |
| Ngữ cảnh | Nhiều counter ổn định theo job | Nhãn thay đổi theo task/session |
| Rủi ro chính | Chi phí giữ nhiều series | Chi phí tạo identity/churn, WAL/index/GC |

Các số chỉ minh họa hai kiểu workload, không phải benchmark. **Cùng snapshot 100.000 series** không cho biết mức churn trong giờ qua. Churn còn có thể gây chi phí dù số series head không tăng đáng kể vì series cũ được loại bỏ theo vòng đời.

## 2. Tập nhãn thay đổi như thế nào?

### 2.1. Thay sample value, giữ labels: không tạo identity mới

~~~text
queue_depth{job="checkout",instance="a:8080"} 10
queue_depth{job="checkout",instance="a:8080"} 11
queue_depth{job="checkout",instance="a:8080"} 12
~~~

Nếu các dòng tương ứng các lần scrape khác timestamp, chúng đều thuộc **một series**. Prometheus append thêm samples vào cùng identity.

Counter reset cũng không tự tạo series mới nếu nhãn không đổi:

~~~text
requests_total{job="checkout",instance="a:8080"} 1500
requests_total{job="checkout",instance="a:8080"} 1
~~~

`rate()` xử lý reset theo samples cùng series; **reset value** khác với **identity churn**.

### 2.2. Đổi một label value: series mới

~~~text
queue_depth{job="checkout",instance="a:8080",deployment="blue"} 10
queue_depth{job="checkout",instance="a:8080",deployment="green"} 11
~~~

Hai series khác nhau. Giá trị cũ không biến mất khỏi TSDB ngay chỉ vì nhãn mới xuất hiện.

Tình huống phổ biến:

- Pod/container mới có nhãn `pod`, `container_id` hoặc `pod_uid` khác.
- Kết quả relabeling đưa deployment hash/rollout revision vào metrics.
- Exporter gắn timestamp, random token hoặc ID vòng đời tác vụ vào label.
- Bộ định tuyến/SDK thay `route="/orders/{id}"` bằng `route="/orders/109381"`.

### 2.3. Các nhãn động đặc biệt nguy hiểm

| Label | Giá trị tốt (hữu hạn) | Giá trị rủi ro |
|---|---|---|
| `route` | `/users/{id}`, `/orders/{id}` | `/users/8432` |
| `method` | GET, POST, PUT, DELETE | Chuỗi tạo ngẫu nhiên |
| `code` | 200, 404, 500 hoặc nhóm 2xx/5xx | Chữ chứa ID chi tiết mỗi request |
| `region` | ap-southeast-1, eu-west-1 | Hostname đầy đủ đổi liên tục |
| `tenant_tier` | free, standard, enterprise | `tenant_id` không giới hạn |
| `task_type` | import, export, reconcile | `task_id` duy nhất mỗi lần chạy |
| `exception_class` | TimeoutError, ValidationError | Full exception message chứa ID |
| `pod` | Tên pod khi cần drilldown | Pod UID trên quá nhiều metric dài hạn |
| `build_version` | Phiên bản có tần suất deploy chậm | Timestamp build thay mỗi phút |

Một label **có giá trị ổn định trong 10 phút** vẫn có thể tạo churn lớn nếu giá trị thay đổi ở mỗi deployment và nhân lên hàng nghìn metrics.

### 2.4. Cardinality của nhiều dimensions có tính nhân

Giả sử một metric có các nhãn với số giá trị tối đa:

~~~text
method = 4
route  = 100
code   = 8
region = 3
instance = 50
~~~

Nếu mọi tổ hợp đều xảy ra, số identity tối đa về mặt tổ hợp là:

\[
4\times100\times8\times3\times50=480{,}000.
\]

Không phải hệ thống luôn sinh đủ 480.000: nhiều tổ hợp có thể không bao giờ xảy ra. Nhưng đây là **khả năng bùng nổ** khi các dimensions kết hợp.

Thêm `user_id` với 100.000 giá trị có thể làm trần lý thuyết tăng thêm 100.000 lần nếu tổ hợp được quan sát đủ nhiều. Vì vậy không đánh giá một nhãn mới chỉ bằng câu “nó có vài giá trị mỗi phút”.

### 2.5. Nhãn Kubernetes: churn hợp lý và churn tránh được

Pod replacement tạo một số identity mới là **hành vi bình thường** nếu metrics giữ nhãn `pod` hoặc `instance`; nó giúp điều tra một replica. Vấn đề là:

- Số pod churn tăng bất thường do CrashLoopBackOff.
- Một metric đắt tiền thêm `pod_uid`, `container_id`, `image_id` dù dashboard chỉ cần `service`.
- Prometheus scrape cùng endpoint qua nhiều jobs/sd configs, làm trùng telemetry.
- Thời gian sống mỗi series ngắn hơn nhiều so với thời gian giữ nó trong head/retention.

Không tự xóa hết `pod` ở mọi metric: cần giữ labels cho điều tra CPU/memory theo pod. **Chọn chiều theo nhu cầu vận hành và ngân sách cardinality**, khác nhau theo metric và data product.

## 3. Vì sao tạo một series mới tốn hơn append thêm sample?

### 3.1. Đường đi từ metric đến TSDB

~~~mermaid
flowchart TB
  A["Exporter tạo metric + labels"] --> B["Prometheus scrape"]
  B --> C["Target/metric relabeling"]
  C --> D{"Time series identity<br/>đã có trong head?"}
  D -- "Có" --> E["Append sample vào series hiện có"]
  D -- "Chưa" --> F["Khởi tạo series identity<br/>labels, reference, metadata"]
  F --> G["Cập nhật index/postings trong head"]
  G --> H["Ghi các WAL records liên quan<br/>series/samples"]
  H --> E
  E --> I["TSDB head, chunks, query"]
  I --> J["Block compaction/retention"]
  H --> K["Remote-write WAL reader<br/>và series label cache"]
~~~

Sơ đồ là **mô hình khái niệm**; thứ tự call/ghi WAL/chunk/commit và định dạng record phụ thuộc phiên bản và cơ chế append. Điểm mấu chốt là **series mới cần xây identity và cấu trúc tra cứu**, còn sample tiếp theo trên identity cũ tái dùng được nhiều cấu trúc đã có.

### 3.2. Những loại chi phí phát sinh

| Tầng | Khi series mới xuất hiện |
|---|---|
| Parser/scrape | Phải đọc và chuẩn hóa metric/labels |
| Identity lookup | Hash/tìm tập labels, so collision, tạo series reference khi chưa tồn tại |
| Head memory | Giữ metadata, label set, object và chunk state của series |
| Index/postings | Cập nhật ánh xạ nhãn→series để query lọc nhanh |
| WAL | Ghi metadata series và samples cần phục hồi; churn tăng dữ liệu WAL |
| CPU/GC | Cấp phát/thu hồi bộ nhớ và xử lý nhiều series identity |
| Compaction | Chuyển nhiều series ngắn thành block index/chunks; có overhead per-series |
| Query | Matchers/grouping có thể phải duyệt nhiều series hoặc postings dài |
| Remote write | Cache series-reference→labels và tạo payload cho các identity mới |

Không có con số cố định “mỗi series tốn đúng 2 KB RAM” áp dụng mọi phiên bản. Chi phí thực phụ thuộc chiều dài labels, số labels, tỉ lệ samples/series, histograms, head chunks, Go runtime, concurrent queries, remote write và retention.

### 3.3. Một series ít samples vẫn có chi phí cố định

Ví dụ mỗi request sinh một identity mới:

~~~text
http_requests_total{request_id="a1"} 1
http_requests_total{request_id="a2"} 1
http_requests_total{request_id="a3"} 1
~~~

Nếu các identity chỉ có một sample trong vòng đời, phần metadata, index, WAL và cấu trúc cần tạo có thể **chiếm tỷ trọng chi phí lớn** so với bytes nén của sample.

Ngược lại, một counter ổn định theo `job,instance,code` có thể được scrape mỗi 15 giây trong nhiều ngày: các samples tiếp theo thường được lưu hiệu quả hơn vì identity được tái sử dụng.

### 3.4. TSDB head vs persisted blocks

Prometheus có các blocks cục bộ với index/chunks/metadata; head chứa dữ liệu mới và được WAL bảo vệ. Series ngừng xuất hiện **không nhất thiết được xóa ngay** khỏi head. Việc cắt đoạn/compaction/GC tuân theo vòng đời TSDB, vì vậy churn cao có thể khiến head vẫn quản lý rất nhiều identity đã cũ.

Khi dùng remote storage hoặc downsampling, mỗi backend có cách tính cost riêng. **Đừng chỉ nhìn dung lượng chunks đã nén trong block** để ước lượng tổng chi phí của churn.

## 4. Công thức ước lượng và ví dụ định lượng

### 4.1. Bốn biến cần theo dõi

Đặt:

\[
C = \text{số series ổn định hoặc series trong head},\quad
\lambda = \text{series mới/giây},
\]

\[
f = \text{lần scrape/giây/series đang hoạt động},\quad
T = \text{thời gian quan sát}.
\]

Hai hệ thống có cùng `C` và `f` vẫn có thể khác đáng kể về `\lambda`.

**Lưu ý:** Với series tồn tại rất ngắn, không thể tính chính xác sample/s chỉ từ `C×f` vì `C_head` còn chứa những series cũ chưa được xóa. Dùng **measured appended samples/s** thay vì giả sử mọi series head đều được scrape liên tục.

### 4.2. Series identities được tạo trong một ngày

\[
N_{\text{created/day}}\approx\lambda\times 86400.
\]

Giả sử:

- `\lambda=0.5` series/s → **43.200** creation events/ngày.
- `\lambda=100` series/s → **8.640.000** creation events/ngày.
- `\lambda=1000` series/s → **86.400.000** creation events/ngày.

Đó là **số lần tạo identity trong head** theo phép tính tốc độ giả định, không nhất thiết là số **distinct label sets toàn retention**. Sau khi series bị loại khỏi head rồi được xuất hiện lại, cùng label set có thể được tính là lần tạo mới khác.

### 4.3. Nhịp tạo mới và tuổi thọ series

Giả sử cứ mỗi giây có 50 task IDs mới, mỗi task kéo dài 20 giây và exporter xuất một gauge riêng:

~~~text
task_duration_seconds{task_id="t000001"} 0.12
task_duration_seconds{task_id="t000002"} 0.35
...
~~~

Ở trạng thái steady-state có khoảng:

\[
50\text{ tasks/s}\times20\text{ s}=1000
\]

task đang chạy, nhưng chỉ tính **identity đã tạo** trong một giờ:

\[
50\times3600=180{,}000.
\]

Mức active đồng thời **1.000** không mô tả được khối lượng **180.000 identities/giờ** TSDB phải tiếp nhận. Số head series thực còn phụ thuộc chu kỳ GC/compaction, không nhất thiết là 1.000.

Giải pháp metric thường phù hợp hơn:

~~~text
task_completed_total{task_type="import",result="success"} 103822
task_duration_seconds_bucket{task_type="import",le="0.5"} 4000
task_duration_seconds_sum{task_type="import"} 9130
task_duration_seconds_count{task_type="import"} 4120
~~~

Task ID cụ thể để trong logs/traces/event store, không làm metric label.

### 4.4. Dung lượng disk: tại sao samples/s chưa đủ?

Tài liệu Prometheus cho local storage nêu một ước lượng dung lượng blocks khoảng **1–2 bytes mỗi sample** đối với dữ liệu phù hợp, nhưng đó chỉ là ước lượng **phần sample đã nén**, không bao trùm overhead series identity, index, WAL, head, chunk metadata, retention/compaction và remote write.

Một mô hình năng lực định tính:

\[
D_{\text{total}}\approx D_{\text{samples/chunks}}
+D_{\text{index/labels}}
+D_{\text{WAL/head}}
+D_{\text{compaction buffer}}.
\]

Với churn cao, `D_index/labels` và `D_WAL/head` có thể lớn hơn dự kiến so với mô hình chỉ lấy `samples/s × bytes/sample`.

### 4.5. Chi phí tính theo phút vẫn phải gắn với bối cảnh

| Workload giả định | Series mới/giây | Samples/giây | Cảnh báo chính |
|---|---:|---:|---|
| Nhiều counter ổn định | 1 | 50.000 | Head cardinality/quy mô ingest |
| Nhãn task ID ngắn hạn | 200 | 10.000 | Series churn cao, WAL/GC, index |
| Metric theo mỗi request ID | 2.000 | 2.500 | Mỗi identity gần một sample, rất kém hiệu quả |
| Nhiều pod churn | 100 khi rollout, ~0 bình thường | 40.000 | Spike sau deploy, cần so baseline |
| Scrape trùng qua nhiều jobs | Có thể thấp nếu ổn định | 100.000 | Sample ingest và duplication dù churn không cao |

Các số được **đặt giả định để phân tích**, không phải ngưỡng chính thức. Đừng đặt alert `series_created_total > 100` trên mọi Prometheus mà không đo tải và baseline của instance đó.


## 5. Đo churn của TSDB bằng PromQL

### 5.1. Các self-metrics cần quan sát

| Metric | Loại | Ý nghĩa |
|---|---|---|
| `prometheus_tsdb_head_series` | Gauge | Số series hiện trong head |
| `prometheus_tsdb_head_series_created_total` | Counter | Số lần tạo series trong head |
| `prometheus_tsdb_head_series_removed_total` | Counter | Số lần loại series khỏi head |
| `prometheus_tsdb_head_samples_appended_total` | CounterVec | Số samples đã append, có thể có nhãn `type` |
| `prometheus_tsdb_head_chunks` | Gauge | Số chunks trong head |
| `prometheus_tsdb_head_chunks_created_total` | Counter | Số chunks mới được tạo |
| `prometheus_tsdb_head_gc_duration_seconds` | Summary | Thời gian garbage collection của head |
| `prometheus_tsdb_wal_truncate_duration_seconds` | Summary | Thời gian WAL truncation |

Tên và nhãn được đối chiếu với instrumentation TSDB nhưng một số metrics có thể khác theo phiên bản và mode. Nếu Prometheus chưa được self-scrape, PromQL trên chính instance đó **không tự có** các samples của những metrics trên.

### 5.2. Số series hiện có và tốc độ tạo/xóa

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

Đơn vị tương ứng là **series**, **series/giây** và **series/giây**. Hai counters đo activity ở head; việc removed liên quan head lifecycle/GC, **không phải số target vừa biến mất khỏi service discovery tại đúng giây ấy**.

Để ước lượng số lần tạo trong một giờ:

~~~promql
increase(prometheus_tsdb_head_series_created_total[1h])
~~~

`increase` ngoại suy ở biên range nên có thể trả số thập phân, không phải danh sách event chính xác. Xem cả cửa sổ `[5m]` và `[1h]` để phân biệt spike ngắn và mức nền.

### 5.3. Created trừ removed không phải churn

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
-
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

Chênh lệch ở đây là **net change tốc độ tạo/truncation**, không phải tổng số series mới cần quản lý. Nếu tạo 100 series/s và loại 100 series/s, hiệu số gần 0 trong khi TSDB vẫn phải chịu **100 creations mỗi giây**.

Để phát hiện churn, xem created rate **riêng**. Removal rate là thông tin bổ trợ về head lifecycle.

### 5.4. So với ingest samples/giây

~~~promql
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

Nếu có label `type`, biểu thức gộp các loại samples nhưng giữ nhãn instance/job khác. Ví dụ kết quả 20.000 samples/s và created rate 200 series/s cho thấy workload tạo khoảng **một identity mới trên 100 samples được append** trong khoảng quan sát (chỉ là tỷ lệ volume thăm dò).

Có thể tính:

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
/
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

Biểu thức có thể empty/`NaN`/`+Inf` khi mẫu số thiếu hoặc 0. Không ép những trường hợp ấy thành “churn 0%”. Chỉ diễn giải ở nơi cả hai counter hiện diện, cùng Prometheus instance và mẫu số dương.

Một native histogram là **sample có cấu trúc** với nhiều buckets bên trong; không thể suy chi phí memory tương đương float chỉ từ số sample. Đây là một **tỷ lệ quan sát về shape của dữ liệu**, không phải SLI chuẩn.

### 5.5. Khởi động lại và head replay

`series_created_total` là counter của tiến trình hiện hành. Sau restart hoặc WAL replay, hoạt động tạo lại series trong head và việc counter reset có thể khiến đồ thị xuất hiện spike không liên quan request IDs của application.

Khi created rate tăng bất thường:

- Đối chiếu `process_start_time_seconds`, logs và rollout timeline.
- Xem `up`/self-scrape có gap không.
- So `scrape_series_added` của các targets sau khi ổn định.
- Không kết luận instrumentation lỗi chỉ dựa trên một spike ngay sau startup.

Không lấy `sum(rate(...))` trên cả HA replicas rồi gọi đó là churn của một TSDB: mỗi replica có head và counters riêng; tổng là chi phí nhiều process, **không phải unique series nghiệp vụ sau dedup**.

### 5.6. Không có metric khác với metric bằng zero

~~~promql
absent(prometheus_tsdb_head_series_created_total)
~~~

Trả tín hiệu absence theo selector, không chứng minh churn=0. Một process down hoặc không self-scrape có thể không có time series để query. Tránh tùy tiện cấu hình “No data as 0” trên panel giám sát TSDB health.


## 6. Khoanh vùng target churn bằng scrape metrics

### 6.1. `scrape_series_added` đo điều gì?

Prometheus tạo metric per-target:

~~~promql
scrape_series_added{job="api",instance="app-1:8080"}
~~~

Đây là **số lượng series mới gần đúng trong lần scrape**, không phải counter tích lũy. Một target mới hoặc scrape cache mới khởi tạo có thể báo một giá trị lớn ngay lần scrape đầu dù tất cả labels ổn định.

Không dùng:

~~~promql
rate(scrape_series_added[5m])
~~~

để đo creation churn, vì `rate()` dành cho counter; `scrape_series_added` là gauge per-scrape.

### 6.2. Target nào vừa sinh nhiều series?

~~~promql
topk(10, scrape_series_added)
~~~

Đây là top 10 theo **lần scrape gần nhất**. Để ước lượng tổng additions của những scrapes đã quan sát trong một giờ:

~~~promql
topk(
  10,
  sum_over_time(scrape_series_added[1h])
)
~~~

`sum_over_time` cộng các gauge values **mà Prometheus đã thu thập** trong cửa sổ, không phải counter `increase`. Nếu metric được self-scrape hoặc thu thập qua backend khác với tần suất thấp hơn scrape target gốc, có thể **bỏ lỡ các gauge values trung gian**; kết quả chỉ là xấp xỉ.

Để tổng theo job:

~~~promql
sum by (job) (
  sum_over_time(scrape_series_added[1h])
)
~~~

Nếu nhiều Prometheus HA replicas scrape trùng targets, chọn đúng nguồn instance; không cộng qua HA rồi gọi đó là “số unique series toàn hệ thống”.

### 6.3. Đọc cùng scrape samples và `up`

~~~promql
scrape_samples_scraped{job="api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="api"}
~~~

~~~promql
up{job="api"}
~~~

- `scrape_samples_scraped`: tổng số samples target đã xuất trong lần scrape.
- `scrape_samples_post_metric_relabeling`: số samples còn lại sau metric relabeling.
- `scrape_series_added`: số series mới **ước lượng** trong scrape cache.

Ví dụ:

| Target | Samples/scrape | New series/scrape | Ý nghĩa |
|---|---:|---:|---|
| A | 10.000 | 0 sau startup | Ingest cao, churn thấp |
| B | 200 | 180 | Ingest thấp nhưng churn rất cao |
| C | 5.000 | 5.000 ở lần đầu | Target mới; có thể bình thường |
| D | 3.000 | 3.000 mỗi lần | Khả năng label thay đổi theo scrape |
| E | 0 vì scrape lỗi | 0 hoặc absent | Không thể kết luận “churn khỏe” |

Giá trị `scrape_series_added` **không đồng nhất tuyệt đối** với số series được TSDB head tạo; scrape cache và ingestion layer có ranh giới khác nhau. Sau restart/config reload hoặc failed scrapes, con số có thể nhiễu.

### 6.4. Một tỷ lệ theo target chỉ để thăm dò

~~~promql
scrape_series_added{job="api"}
/
scrape_samples_post_metric_relabeling{job="api"}
~~~

Chỉ diễn giải khi mẫu số dương, hai metrics có cùng labels/cùng lần scrape và target đang khỏe. Vì numerator là ước tính, đây **không phải** tỷ lệ phần trăm exact. Đối với histogram, exemplar hoặc sample type khác nhau, một series mới không đồng nghĩa một request.

Một cách an toàn là hiển thị **ba panels**: additions, samples sau relabeling và `up`. Khi denominator bằng 0 hoặc absent, hiển thị **No data** thay vì ép thành 0%.

## 7. TSDB status API: tìm metric và nhãn nào gây churn

### 7.1. HTTP snapshot của head cardinality

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
~~~

Các trường đáng chú ý:

- `headStats.numSeries`: số series head tại snapshot.
- `seriesCountByMetricName`: tên metric có nhiều head series.
- `labelValueCountByLabelName`: nhãn có nhiều giá trị distinct.
- `memoryInBytesByLabelName`: thống kê bytes của label values theo cách API tính, **không phải toàn bộ heap/RSS**.
- `seriesCountByLabelValuePair`: số series mang một cặp label name=value.

`limit` giới hạn số items trong các bảng thống kê, không hạn chế cardinality. Đây là API **read-only**, nhưng metric/labels có thể lộ topology hoặc metadata nội bộ; chỉ truy cập từ mạng/quyền được cấp.

### 7.2. Lấy top metrics và label names

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq -r '.data.seriesCountByMetricName[] | [.name,.value] | @tsv'
~~~

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq -r '.data.labelValueCountByLabelName[] | [.name,.value] | @tsv'
~~~

Ví dụ một nhóm kết quả giả định:

~~~text
http_requests_total       360000
process_cpu_seconds_total   10000

route                     300000
pod                         5000
~~~

Nếu `route` có 300.000 giá trị distinct, đó là dấu hiệu nghiêm trọng cần xem SDK có xuất raw HTTP path chứa ID hay không. Nhưng snapshot **không cho biết tốc độ** tạo chúng; phải phối hợp created rate/scrape additions theo thời gian.

### 7.3. Đếm label pairs không phải phép cộng unique series

Nếu `seriesCountByLabelValuePair` báo:

~~~text
job=api                   300000
namespace=payments        200000
~~~

thì không cộng thành 500.000 distinct series: một series có thể đồng thời chứa cả hai nhãn. Muốn biết tổng head series, đọc `headStats.numSeries`; muốn biết exact impact của label trong một metric, phải thu thêm mẫu series có giới hạn hoặc phân tích TSDB.

### 7.4. Quy trình ghép ba nguồn bằng chứng

1. **Theo thời gian:** `rate(prometheus_tsdb_head_series_created_total[5m])` tăng từ khi nào?
2. **Theo scrape target:** `topk(10,scrape_series_added)` hoặc tổng trong một giờ trỏ về target nào?
3. **Theo TSDB head:** metric/nhãn nào đứng đầu `seriesCountByMetricName` và `labelValueCountByLabelName`?
4. **Theo ứng dụng:** deployment/SDK/relabeling nào vừa đổi labels?
5. **Theo lưu trữ:** CPU, memory, WAL, query latency, remote write backlog có tăng cùng mốc?
6. **Theo xác minh:** Sửa nhãn trong staging, rồi kiểm chứng churn trở về baseline mà alerts vẫn đủ data.

`/api/v1/status/tsdb` là snapshot, không phải nhật ký từng creation event. Đừng chỉ chụp một lần khi sự cố đã kết thúc và khẳng định đã xác định nguồn gốc churn.


## 8. Churn ảnh hưởng hiệu năng Prometheus ở những đâu?

### 8.1. CPU khi scrape và tạo identity

Khi có nhiều label sets mới, Prometheus cần parse scrape payload, áp dụng relabeling, chuẩn hóa labels, tìm series đã tồn tại và tạo series metadata nếu chưa có. Ở TSDB head, các series mới còn cần tham gia cấu trúc index/postings để đáp ứng query.

Không nên đo riêng `prometheus_engine_query_duration_seconds` rồi kết luận toàn bộ CPU tăng do churn: CPU cũng có thể tăng do **quá nhiều queries, tăng scrape frequency, remote write serialization hoặc GC**. Phải so nhiều signals.

### 8.2. RAM và Go garbage collector

Head phải giữ nhiều objects và metadata hơn. Series tồn tại ít samples vẫn phải có identity/labels để có thể truy vấn. Churn cao tạo nhiều objects mới, có thể khiến:

- Go heap allocation rate và GC tăng.
- Resident memory tăng hoặc dao động theo head truncation.
- Một số query khó dự đoán số series match.
- Remote-write series cache phát triển trong thời gian nhiều identity còn được tham chiếu.

Metrics gợi ý:

~~~promql
process_resident_memory_bytes
~~~

~~~promql
go_memstats_heap_alloc_bytes
~~~

Tên Go/runtime self-metrics có thể khác theo phiên bản exporter/runtime; hãy query raw `/metrics` để xem sự hiện diện. **RAM tăng không tự chứng minh churn**: native histograms, query memory, chunk caches, remote write queues, lượng sample giữ trong head đều có thể đóng góp.

### 8.3. WAL và TSDB block/index

Prometheus lưu dữ liệu mới ở head và WAL, sau đó compact thành blocks cục bộ. Với các label sets mới liên tục:

- WAL cần thêm thông tin định danh series và samples để phục hồi.
- Head index/postings phải xử lý nhiều giá trị labels.
- Blocks có thể chứa nhiều series rất ngắn, chi phí per-series index/metadata lớn so với số sample.
- Compaction và head garbage collection phải quản lý nhiều identities.
- Khi volume gần đầy, compaction có thể cần thêm khoảng trống tạm; không chỉ tính bytes nén của samples.

Theo docs Prometheus, WAL được chia segments thường 128 MB và persisted blocks có index/chunks/metadata riêng. Không xem WAL size lớn như bằng chứng “cứ xóa WAL để giảm chi phí”; đó là dữ liệu phục hồi của TSDB.

### 8.4. Query, Grafana và nhãn trùng

Một query như:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

có thể vẫn phải **đọc nhiều raw series** trước khi gộp thành một line trên Grafana. Việc biểu đồ chỉ vẽ `1` đường `job="api"` không chứng minh query engine chỉ xử lý một series.

Nếu `http_requests_total` mang `request_id`, số series cần quét và match có thể rất lớn, ngay cả khi `sum by(job)` bỏ label đó ở output. Recording rules có thể giảm chi phí **đọc lại** cho dashboard nhưng **không loại chi phí ingest/TSDB head** của raw series đầu vào.

### 8.5. Remote write: series cache và network

Tài liệu Prometheus remote-write tuning chỉ ra remote writer giữ một **mapping series ID → labels** cho series được đọc từ WAL. Churn cao làm mapping/cache và đường serialization nặng hơn, tăng footprint memory/CPU, ngay cả khi số samples/s không lớn.

Self-metrics hữu ích nếu có remote write:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

Khi backlog tăng, cần xem thêm receiver, network, queue shards và remote write retry; **không** giải quyết bằng xóa `wal/`. Tùy backend, cost có thể dựa trên active series, retained samples, bytes ingest, index hoặc một kết hợp — đo theo hợp đồng của backend.

### 8.6. Head series có thể cao cả sau khi nguồn đã sửa

Giả sử một exporter từng tạo 1 triệu series theo `session_id`, sau đó SDK được sửa để bỏ nhãn động. Sau rollout:

- `scrape_series_added` của target có thể giảm mạnh.
- `rate(head_series_created_total[5m])` có thể giảm về baseline.
- `head_series` **chưa chắc giảm ngay** vì metadata/series cũ còn trong head cho đến khi bị GC/truncation.
- Disk usage cũng không giảm tức thì vì blocks/retention còn giữ dữ liệu cũ.

Đừng đánh giá fix thất bại chỉ vì head cardinality chưa giảm sau vài phút. Hãy theo dõi **churn mới, sample count, head lifecycle, blocks và retention**.

### 8.7. Alert noise và hiệu quả phân tích

Nhãn không ổn định còn gây vấn đề về chất lượng quan sát:

- Alert rule tạo một alert identity mới khi `pod_uid` đổi liên tục.
- Dashboard legends bị bùng nổ; topk khó đọc.
- `rate()` không có đủ samples trên một series sống quá ngắn.
- Service-level SLI có thể bị xáo trộn khi instance/route label thay đổi giữa scrape.
- Remote backend khó deduplicate khi external labels không nhất quán.

Chi phí churn vì vậy không chỉ là tiền/CPU; nó còn làm **khó phát hiện và điều tra sự cố**.

## 9. Nguồn tạo series mới theo từng tầng vận hành

### 9.1. Instrumentation dùng ID biến thiên theo request

Các ví dụ đáng nghi:

~~~text
http_requests_total{request_id="b6d..."} 1
user_login_total{email="someone@example.com"} 1
payment_attempts_total{transaction_id="txn-0091291"} 1
api_latency_seconds{path="/orders/874230"} 0.13
~~~

Ngay cả khi ứng dụng chỉ có 100 requests/s, nếu mỗi request tạo một ID mới, thì **trong một giờ** có thể xuất hiện khoảng 360.000 label values mới trên một metric, chưa tính các chiều khác.

ID để **logs, traces, audit/event storage**. Metrics nên biểu diễn các nhóm hữu hạn như route pattern, operation, outcome, code class hoặc tenant tier.

### 9.2. Service discovery và Kubernetes churn

Target lifecycle thường tạo nhãn `instance`, `pod`, `namespace`, `container`. Một số churn hợp lý khi autoscaling hoặc rolling update. Đáng nghi nếu:

- Pod crash liên tục dẫn đến identity mới mỗi phút.
- Một scrape job sao chép metadata thay đổi từng deployment sang mọi metric.
- Discovered target được thêm rồi xóa liên tục do cấu hình discovery lỗi.
- Có nhiều discovery rules cùng scrape một pod qua các endpoint giống nhau.
- Exporter làm metrics phụ thuộc PID/worker ID mới trong mỗi vòng.

Biểu hiện cần so cùng nhau:

~~~promql
sum by (job) (scrape_series_added)
~~~

~~~promql
sum by (job) (scrape_samples_scraped)
~~~

~~~promql
count by (job) (up)
~~~

`count by(job)(up)` cho số target series hiện có tại T (kể cả `up=0`) chứ không phải số target thay đổi trong một giờ. Nếu cần target churn thực, xem events/discovery history và metadata orchestration.

### 9.3. Nhãn do relabeling tạo ra

Prometheus có nhiều giai đoạn:

| Giai đoạn | Đối tượng | Ví dụ chi phí |
|---|---|---|
| `relabel_configs` | Targets trước scrape | Copy pod UID/deployment hash từ service discovery thành target label và áp dụng cho tất cả metrics |
| Exporter instrumentation | Mỗi metric tại nguồn | Đưa request/session ID hoặc raw path vào metric |
| `metric_relabel_configs` | Samples sau scrape, trước ingest | Giữ/drop/đổi label values; có thể giảm hoặc tạo identity mới |
| Recording rules | Series **mới** được ghi từ PromQL | Output còn nhãn high-cardinality hoặc nhiều rules trùng ý nghĩa |
| Remote `write_relabel_configs` | Samples gửi tới từng remote destination | Chỉ giảm data gửi remote, **không** xóa chi phí local TSDB đã ghi |

Một rule `labelmap` được cấu hình quá rộng có thể copy những metadata labels không cần thiết. Nhưng cũng có các labels là căn cứ isolation/routing: chỉ drop sau khi kiểm tra quyền phân biệt series và downstream consumers.

### 9.4. Classic histograms và nhiều buckets

Classic histogram xuất các series như:

~~~text
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 100
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 400
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 500
http_request_duration_seconds_sum{route="/orders"} 67.4
http_request_duration_seconds_count{route="/orders"} 500
~~~

Mỗi bucket `le` là một series khác nhau, và `_sum`/`_count` là các series riêng. Một histogram với 12 buckets, 100 routes, 10 instances có thể tạo khoảng **14 × 100 × 10 = 14.000** series nếu mỗi tổ hợp tồn tại đầy đủ.

Nếu `route` có giá trị raw path theo từng request, số series có thể nhân lên rất lớn.

Native histograms biểu diễn một phân phối trong **một sample có cấu trúc**, không dùng một float series cho mỗi bucket classic; tuy nhiên native histogram có chi phí sample/encoding/compatibility riêng. Không khẳng định chuyển native histogram **luôn** tiết kiệm RAM/disk trong mọi workload — cần benchmark theo phiên bản, bucket schema và distribution thực.

### 9.5. Record rules “ghi bớt” chưa chắc tiết kiệm

~~~yaml
groups:
  - name: costly-recording
    rules:
      - record: instance:request_rate5m
        expr: rate(http_requests_total[5m])
~~~

Biểu thức vẫn giữ gần như toàn bộ bộ nhãn đầu vào; nó có thể **nhân thêm số series lưu**. Nếu mục tiêu dashboard là rate theo job, chọn hợp lý hơn:

~~~yaml
groups:
  - name: service-aggregation
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
~~~

Điều này thường giảm số recorded output series, nhưng **raw series vẫn đã được scrape và ingest**. Do đó, recording rules là công cụ giảm chi phí query lặp lại, không phải cách sửa instrumentation high churn tại nguồn.


## 10. Khắc phục từ instrumentation: thiết kế nhãn bền vững

### 10.1. Phân biệt “chiều có ích” với “định danh từng sự kiện”

Metrics dùng để tổng hợp/tính rate và cảnh báo, nên ưu tiên dimensions **có số lượng giá trị hữu hạn và có khả năng tái sử dụng**.

Ví dụ một HTTP server:

~~~text
# Tốt: route pattern được chuẩn hóa
http_requests_total{method="GET",route="/orders/{id}",code="200"} 1000

# Rủi ro: raw path tạo identity theo từng order ID
http_requests_total{method="GET",path="/orders/90212",code="200"} 1
http_requests_total{method="GET",path="/orders/90213",code="200"} 1
~~~

Raw path giúp điều tra từng request nhưng không phải dimension phù hợp cho metric. Nếu cần xem request 90213, sử dụng logs/traces với quyền truy cập và sampling phù hợp.

### 10.2. Ví dụ Go client với labels ổn định

Giả sử ứng dụng có HTTP router biết route template:

~~~go
var httpRequests = prometheus.NewCounterVec(
    prometheus.CounterOpts{
        Name: "http_requests_total",
        Help: "Number of handled HTTP requests by route and status.",
    },
    []string{"method", "route", "code"},
)

// Khi một request kết thúc:
// routePattern lấy từ HTTP router (ví dụ "/orders/{id}").
// Không lấy req.URL.Path thô để làm label.
httpRequests.WithLabelValues(
    method,
    routePattern,
    statusCodeString,
).Inc()
~~~

Đây là **đoạn minh họa instrumentation**, không phải chương trình hoàn chỉnh; cần import Prometheus Go client, đăng ký metric với registry, định nghĩa các biến và xử lý route not-found có kiểm soát.

Những yêu cầu quan trọng:

- `routePattern` phải là template ổn định, không phải path chứa ID.
- `method` và `code` lấy từ danh sách có giới hạn hợp lý.
- Không đưa request body, authorization token, email, account ID hoặc raw exception message vào metric labels.
- Với route chưa match, dùng nhãn nhóm hữu hạn như `route="unmatched"`, không trả về raw path.
- Nhãn tenant chỉ nên dùng nếu số tenant có giới hạn rõ và có mục tiêu SLO riêng. Không mặc định thêm tenant ID vào mọi metric.

### 10.3. Histogram đo phân phối, không đo từng sự kiện riêng biệt

Thay vì:

~~~text
request_duration_seconds{request_id="req001"} 0.101
request_duration_seconds{request_id="req002"} 0.143
~~~

dùng histogram có dimensions hữu hạn:

~~~text
request_duration_seconds_bucket{route="/orders/{id}",le="0.1"} 100
request_duration_seconds_bucket{route="/orders/{id}",le="0.5"} 220
request_duration_seconds_bucket{route="/orders/{id}",le="+Inf"} 250
request_duration_seconds_sum{route="/orders/{id}"} 63.5
request_duration_seconds_count{route="/orders/{id}"} 250
~~~

Một request đóng góp vào histogram count/sum/buckets theo cấu hình client, nhưng không tạo một **time series mới theo request**. Nếu cần truy vết một request chậm cụ thể, dùng exemplar hoặc trace linkage khi hệ thống hỗ trợ, có kiểm soát số lượng/retention/chi phí.

### 10.4. Khởi tạo zero cho nhóm labels hữu hạn

Một số client libraries không tạo metric con `code="500"` cho tới lần lỗi đầu tiên. Với **các tổ hợp hữu hạn đã biết**, có thể khởi tạo metric zero lúc startup để tránh absence khó diễn giải:

~~~go
httpRequests.WithLabelValues("GET", "/orders/{id}", "500").Add(0)
~~~

Tuy nhiên, không khởi tạo mọi tổ hợp tưởng tượng có hàng triệu users/routes. Việc `Add(0)` cũng tạo identity nếu chưa có; chỉ dùng cho **nhãn hợp đồng hữu hạn**.

### 10.5. Thiết kế metric contract

Một đặc tả tối thiểu:

~~~text
Metric: http_requests_total
Type: Counter
Unit: requests
Labels:
  method: GET,POST,PUT,DELETE
  route: danh sách route templates được version hóa
  code: mã HTTP 100..599 thực dùng hoặc status class
Prohibited: user_id, request_id, email, raw_path, trace_id
Owner: service team (minh họa)
Cardinality budget: có giới hạn được review trước rollout
Retention/downstream: dashboards, recording/alert rules, remote write
~~~

`Owner` và ngân sách là mẫu để người học điền, không phải policy có sẵn của một tổ chức cụ thể.

Một PR đổi `route` từ template sang raw path là **thay đổi hợp đồng dữ liệu**, phải review hiệu năng và kiểm thử ngay cả khi application behavior vẫn đúng.

## 11. Relabeling: kiểm soát churn khi chưa sửa được nguồn

### 11.1. Chọn đúng giai đoạn

- `relabel_configs`: xử lý labels của **target** trước scrape (có thể drop targets/copy metadata).
- `metric_relabel_configs`: xử lý/dropping **samples đã scrape trước ingest** vào local TSDB.
- `write_relabel_configs` trong `remote_write`: lọc/chỉnh labels **trước khi gửi remote**, thường không giúp giảm chi phí **local TSDB đã ingest**.
- Recording rules: tạo series kết quả từ dữ liệu đã ingest; không sửa chi phí raw series đã ghi.

Một sai lầm phổ biến là đặt `write_relabel_configs` và nghĩ nó sẽ hạ `prometheus_tsdb_head_series_created_total` trên Prometheus local. Nếu local vẫn ingest raw metrics, metric này có thể không giảm.

### 11.2. Giải pháp ngắn hạn: loại một metric không cần thiết

Giả sử exporter có metric debug theo request ID:

~~~text
debug_request_by_id_total{request_id="..."} 1
~~~

Nếu đã kiểm tra rằng metric này **không phục vụ alerts/SLI quan trọng**, cấu hình một scrape job có thể dùng:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_by_id_total'
        action: drop
~~~

Lệnh `action: drop` loại **samples của metric debug** trước khi vào TSDB. Nó không sửa CPU/network đã tiêu tốn cho việc exporter tạo và Prometheus tải/parse scrape body, nhưng có thể giảm local ingest/cardinality và remote volume downstream.

Địa chỉ `checkout-api:8080` là minh họa, cần thay bằng target thật. Trước khi nạp config, chạy kiểm tra `promtool check config` và xác minh không drop metric đang phục vụ cảnh báo.

### 11.3. Vì sao labeldrop không phải phép tổng hợp?

Đây là **phương án nguy hiểm** nếu dùng tùy tiện:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'request_id'
~~~

Giả sử exporter xuất:

~~~text
requests_total{request_id="a"} 1
requests_total{request_id="b"} 1
~~~

Sau `labeldrop` cả hai có cùng identity:

~~~text
requests_total{} 1
requests_total{} 1
~~~

**Metric relabeling không có phép sum** biến hai counter thành `requests_total{} 2`. Trùng identity với samples cùng timestamp có thể gây duplicate-sample handling/rejections, hoặc làm mất khả năng phân biệt thông tin. Đây không phải cách hợp lệ để “gộp 2 request thành counter tổng”.

Giải pháp đúng là sửa instrumentation tại nguồn để emit **một counter tăng dần** cho tập labels hữu hạn, hoặc drop toàn metric debug nếu không dùng. Chỉ dùng `labeldrop` khi đã chứng minh sau drop mỗi sample vẫn có identity duy nhất và ngữ nghĩa đại lượng được giữ nguyên.

### 11.4. Giữ tính duy nhất khi drop target metadata

Ví dụ nhãn `pod_uid` xuất hiện trên mọi series nhưng `instance` và `job` đã đủ phân biệt các target trong phạm vi scrape. Có thể cân nhắc loại `pod_uid` khỏi target labels nếu không cần, nhưng chỉ sau khi kiểm tra:

- Hai target có thể trùng `job,instance` không?
- Có nhiều cluster/namespace dùng cùng host:port không?
- Alert routing/dashboards có phụ thuộc pod UID không?
- Có thể mất khả năng phân biệt samples từ HA replicas/duplicate targets không?

Việc drop một nhãn duy nhất phân biệt hai sources có thể khiến sample collision hoặc trộn dữ liệu giữa targets. **Metric labels là một phần của tính đúng đắn**, không chỉ chi phí lưu trữ.

### 11.5. `sample_limit` và `label_limit` không phải “bộ nén cardinality”

Prometheus có các giới hạn per-scrape:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 20000
    label_limit: 40
    static_configs:
      - targets: ["checkout-api:8080"]
~~~

Ý nghĩa theo docs hiện hành:

- `sample_limit` giới hạn **số samples sau metric relabeling trong một scrape**; vượt giới hạn thì **toàn bộ scrape được coi là failed**, không phải lưu 20.000 samples đầu tiên.
- `label_limit` giới hạn **số nhãn trên một sample sau metric relabeling**; vượt ở một sample làm scrape failed.
- Cả hai **không trực tiếp giới hạn distinct label values theo thời gian**. Một target xuất mỗi lần 100 samples có 100 request IDs mới vẫn có thể dưới `sample_limit=20000` mà churn rất lớn.

Các ngưỡng 20.000 và 40 chỉ là **ví dụ lab**; ngưỡng production phải dựa trên nguồn dữ liệu, SLI và khả năng scrape thực. Nếu limit gây `up=0`, đừng hiểu đó là exporter không phản hồi: có thể scrape bị Prometheus đánh dấu failed do vượt limit.

### 11.6. Phòng vệ nhiều lớp

1. **Ưu tiên sửa SDK/Exporter**: gỡ unbounded dimensions và giảm volume ngay tại nguồn.
2. Đặt metric contract, test route patterns và CI lint nếu có.
3. Dùng `metric_relabel_configs` để drop những metrics thực sự không dùng trong giai đoạn chuyển đổi.
4. Dùng per-scrape limits như **safety guards**; kiểm thử alert khi toàn scrape bị fail.
5. Giám sát churn, samples và target health trước/sau rollout.
6. Có kế hoạch loại bỏ workaround khi instrumentation đã được sửa.

Không chỉ tăng `scrape_interval` để “chữa” high-cardinality label sets. Nó giảm số lần scrape và thường giảm sample throughput, nhưng một exporter vẫn có thể tạo **các identities mới mỗi lần**. Tốc độ churn còn phụ thuộc tần suất đổi nhãn và lifetime của series.


## 12. Đặt ngân sách cardinality và churn cho dịch vụ

### 12.1. Vì sao cần hai ngân sách riêng?

Một service có thể duy trì 200.000 series ổn định và ingest 200.000 samples mỗi 30 giây. Service khác chỉ có 10.000 series hoạt động nhưng liên tục tạo 1.000 identities mới mỗi giây. Chỉ giới hạn “số series hiện có” sẽ bỏ sót kiểu workload thứ hai.

Nên theo dõi ít nhất:

| Ngân sách | Đơn vị | Câu hỏi |
|---|---|---|
| Active/Head cardinality | series | Cùng lúc TSDB phải giữ bao nhiêu series? |
| Creation churn | series/s hoặc creations/h | Mỗi giờ phải khởi tạo bao nhiêu identities mới? |
| Sample ingest rate | samples/s | Tốc độ append samples vào storage là bao nhiêu? |
| Label value cardinality | distinct values/label | Nhãn nào có nhiều giá trị phân biệt? |
| Series per metric | series/metric | Một metric family có chiếm phần lớn head? |
| Remote write pending | samples | Có backlog khi gửi remote không? |
| Query latency/memory | s/bytes | Dashboard/rules có bị tác động? |

### 12.2. Một phiếu đề xuất ngân sách minh họa

~~~text
Service: checkout-api
Metric: http_requests_total
Required labels:
  method: tối đa 6 giá trị
  route: khoảng 120 templates đã duyệt
  code: tối đa khoảng 20 mã được ứng dụng trả
  instance: hiện khoảng 20 replicas
Estimated upper bound: 6 x 120 x 20 x 20 = 288000 series
Expected observed: ít hơn nhiều vì không phải tổ hợp nào cũng xảy ra
Prohibited: request_id, user_id, raw_path
Expected churn: chủ yếu khi route được thêm hoặc pods thay đổi
Owner: checkout team (ví dụ)
Change control: SDK/router label contract reviewed before rollout
~~~

Đây là **mẫu để thảo luận**, không phải mục tiêu mặc định Prometheus. Ước tính worst case có thể quá cao hoặc quá thấp nếu nhiều metrics/histogram buckets, tenants, methods và HA labels còn chưa đưa vào.

### 12.3. Phân biệt ngưỡng hard limit với ngưỡng cảnh báo

- **Warning threshold:** cảnh báo sớm khi churn vượt baseline ổn định đủ lâu.
- **Escalation threshold:** kích hoạt điều tra chuyên sâu khi đồng thời có CPU, RSS, query latency hoặc remote backlog tăng.
- **Hard safety limit:** ngăn scrape quá lớn/labels quá dài; có thể làm **scrape failed** nên phải cân nhắc telemetry quan trọng bị ảnh hưởng.

Không đặt hard limit làm “bộ chọn 20.000 series tốt nhất”: `sample_limit` không chọn mẫu tốt, nó có thể khiến **toàn scrape thất bại**.

### 12.4. Tính ngưỡng theo tải thực

Giả sử Prometheus X ổn định ở:

~~~text
Created series baseline: 3–5/s
Head series baseline:   120000–140000
Samples appended:       30000/s
CPU steady-state:       30% node allocation
~~~

Nếu created rate tăng lên **150/s** trong 20 phút sau rollout, đây là sự kiện cần điều tra ngay cả khi head count chưa vượt một ngưỡng tuyệt đối.

Nhưng với Prometheus Y chuyên scrape thousands of ephemeral batch workers, 150/s có thể là tải thường ngày được định mức sẵn. Ngưỡng phụ thuộc **kiến trúc, baseline, ngày/giờ, kế hoạch deploy và tài nguyên**.

### 12.5. Đừng quên thời gian sống của identity

Một nhãn `task_id` có thể tạo 100 series/s, mỗi series sống 10 giây. Một snapshot live workload chỉ có khoảng 1.000 tasks đồng thời, nhưng TSDB phải lưu nhiều identities hơn trong head và retention. Biểu đồ cardinality current cần được đặt cạnh **creation events/hour** để nhận diện trường hợp này.

## 13. Recording rules và alerting cho churn

### 13.1. Recording rules tổng hợp các self-metrics

Để nhiều dashboard dùng cùng query, có thể tạo recording rules:

~~~yaml
groups:
  - name: prometheus-tsdb-performance
    interval: 1m
    rules:
      - record: instance:tsdb_series_created:rate5m
        expr: |
          rate(prometheus_tsdb_head_series_created_total[5m])

      - record: instance:tsdb_series_removed:rate5m
        expr: |
          rate(prometheus_tsdb_head_series_removed_total[5m])

      - record: instance:tsdb_samples_appended:rate5m
        expr: |
          sum without (type) (
            rate(prometheus_tsdb_head_samples_appended_total[5m])
          )
~~~

Các tên là convention minh họa. Mức `instance:` ở tên có ý nghĩa khi query output còn `instance` của **Prometheus server**. Nếu dữ liệu từ nhiều Prometheus instances có cùng `instance` trên federation, nên giữ thêm nhãn `cluster/prometheus` phù hợp.

Recording rule không cần thiết nếu chỉ có một dashboard nhỏ và query direct đã nhẹ; ghi thêm series có chi phí TSDB. Nhớ **recording rule chỉ tối ưu việc đọc**, không ngăn series raw churn.

### 13.2. Alert churn duy trì ở mức cao

Một rule mẫu:

~~~yaml
groups:
  - name: prometheus-tsdb-churn-alerts
    interval: 1m
    rules:
      - alert: PrometheusHighSeriesCreationRate
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total[10m]
          ) > 50
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "TSDB {{ $labels.instance }} có tốc độ tạo series cao"
          description: "Kiểm tra target scrape_series_added, labels, rollout và TSDB resources."
~~~

Ngưỡng **50 series/giây** và `for:10m` chỉ minh họa. Trên môi trường thật phải chọn bằng lịch sử, tăng trưởng targets và storage capacity. `for` không tự bỏ qua spike do restart; alert có thể cần thêm ràng buộc về uptime hoặc routing để tránh noise.

Một Prometheus bị down **không tự gửi alert của chính nó**. Nên dùng hệ thống giám sát ngoài/HA để theo dõi health process.

### 13.3. Phát hiện target có nhiều additions kéo dài

~~~yaml
groups:
  - name: scrape-series-alerts
    rules:
      - alert: TargetCreatesTooManySeriesPerScrape
        expr: |
          (scrape_series_added > 500)
          and on (job, instance)
          (up == 1)
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.job }}/{{ $labels.instance }} tạo nhiều series mới mỗi scrape"
~~~

Đây chỉ là guard để điều tra sustained churn; `scrape_series_added` là **ước lượng**, có thể spike ở lần scrape đầu hoặc khi cache reset. Nếu scrape interval rất dài, `for:10m` cũng không tương đương “ít nhất 10 lần scrape”; phải diễn giải dựa trên evaluation interval và cadence của target.

Một target xuất 1.000 samples/scrape mà tạo 600 series mới là nghi ngờ; target mới xuất 10.000 series trong lần scrape đầu nhưng đứng yên sau đó có thể hợp lệ.

### 13.4. Cảnh báo thiếu telemetry cũng rất quan trọng

~~~promql
up{job="prometheus"} == 0
~~~

hoặc target scrape failure:

~~~promql
up{job="checkout-api"} == 0
~~~

Churn alert chỉ hoạt động khi Prometheus còn thu được self-metrics. Một exporter bị `sample_limit` từ chối có thể khiến `up=0`, nhưng `scrape_series_added`/samples gauges không còn đáng tin để khẳng định churn vừa giảm.

### 13.5. Dashboard mẫu cho người trực ca

| Panel | Query | Dùng để |
|---|---|---|
| Head series | `prometheus_tsdb_head_series` | Snapshot cardinality |
| Churn 5m | `rate(prometheus_tsdb_head_series_created_total[5m])` | Bắt spike |
| Churn 1h | `rate(prometheus_tsdb_head_series_created_total[1h])` | Baseline |
| Head removals | `rate(prometheus_tsdb_head_series_removed_total[5m])` | Hiểu head GC |
| Sample ingest | `sum without(type)(rate(prometheus_tsdb_head_samples_appended_total[5m]))` | Phân biệt ingest vs churn |
| Top target additions | `topk(10,scrape_series_added)` | Khoanh vùng nguồn |
| Top additions trong 1h | `topk(10,sum_over_time(scrape_series_added[1h]))` | Tổng số series mới quan sát qua các scrapes |
| Current scrape samples | `scrape_samples_post_metric_relabeling` | Khối lượng ingest theo target |
| Scrape health | `up` | Biết target nào bị fail |
| Memory | `process_resident_memory_bytes` | Tác động lên process |
| Remote backlog | `prometheus_remote_storage_samples_pending` | Tác động remote writer |

Bố trí panel đầu vào theo **Prometheus instance**, sau đó drilldown target. Không hiển thị đồng thời hàng chục nghìn label values trên Grafana; dùng topk và filters để giảm tải và bảo vệ thông tin nhạy cảm.

## 14. Quy trình điều tra khi churn tăng đột biến

### 14.1. Bước 1 — Chốt bằng chứng và mốc thời gian

Ghi:

~~~text
Prometheus build/revision:
Prometheus instance/cluster:
Thời điểm UTC bắt đầu spike:
head_series_created rate trước/sau:
head_series trước/sau:
samples_appended rate trước/sau:
CPU/RSS/GC/WAL disk:
Các deploy/SDK/scrape-config changes gần nhất:
~~~

Không trộn dữ liệu từ HA replica A trước deploy với replica B sau deploy mà không ghi rõ source.

### 14.2. Bước 2 — Loại các nguyên nhân quan sát giả

Kiểm tra:

- Prometheus process vừa restart hoặc replay WAL?
- Scrape cache vừa reset vì reload/reconfigure?
- Target vừa được thêm lần đầu hoặc replica vừa scale out?
- Có thay đổi scrape interval làm số sample khác?
- `up` và self-scrape có đủ samples trong cửa sổ `rate`?
- Có thay đổi datasource, remote read hoặc HA dedup trong Grafana không?

Chỉ khi thấy **churn tiếp diễn sau giai đoạn khởi động** mới gán nguyên nhân cho metric contract một cách chắc chắn.

### 14.3. Bước 3 — Chọn target đáng nghi

~~~promql
topk(20, scrape_series_added)
~~~

~~~promql
topk(20, sum_over_time(scrape_series_added[1h]))
~~~

Xem `job`, `instance`, `up` và timestamps. Một target newly discovered có thể đứng đầu trong lần đầu; target gây churn thật thường **tiếp tục báo additions** ở nhiều lần scrape.

### 14.4. Bước 4 — Tìm metric và nhãn

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq '.data | {headStats, seriesCountByMetricName, labelValueCountByLabelName}'
~~~

Xác định:

- Một metric chiếm đa số series?
- Nhãn `route` tăng distinct values sau SDK change?
- `pod_uid` hoặc `container_id` chiếm nhiều series do rollout?
- Một histogram có số buckets/routes quá lớn?
- Một recording rule copy toàn bộ labels thay vì aggregate?

Nếu cần query `/api/v1/series` để xem labels, luôn giới hạn phạm vi/thời gian và cẩn thận số lượng data trả về. Không đổ toàn bộ raw high-cardinality metadata ra CI logs.

### 14.5. Bước 5 — Đối chiếu thay đổi nguồn

Xem code/config do đội sở hữu cung cấp:

- HTTP router có trả template hay raw path?
- Collector thêm một label mới trong mỗi scrape?
- K8s relabeling có copy labels `__meta_kubernetes_*` quá rộng?
- Exporter thêm task ID hoặc timestamp?
- Scrape job bị nhân đôi targets?
- Recording rules và remote write configs có thay đổi không?

Không sửa bất kỳ relabeling production nào trước khi hiểu metric SLI/alerts/downstream phụ thuộc labels đó.

### 14.6. Bước 6 — Giảm chi phí có kiểm soát

Thứ tự ưu tiên:

1. Sửa instrumentation phát ra label values ổn định.
2. Thử với staging/traffic sample đại diện.
3. Nếu chưa sửa nguồn kịp, drop **metric debug không cần thiết** trước ingest có kiểm soát.
4. Rollout từng phần, theo dõi `up`, sample count và các metrics SLO.
5. Xác minh churn, CPU/RSS/remote backlog giảm trong cửa sổ đủ dài.
6. Khi fix ổn định, xem lại các workaround/limits và tài liệu contract.

Không mặc định giảm scrape frequency hoặc nâng memory limit để che sự cố; chúng có thể chỉ đẩy lùi thời điểm hết tài nguyên.

### 14.7. Bước 7 — Đóng incident bằng các phép kiểm tra đúng

Một fix được coi hiệu quả khi:

- Created rate trở về mức kỳ vọng sau rollout/restart.
- `scrape_series_added` của target đáng nghi không còn tăng đều bất thường.
- Labels mới tuân thủ tập giá trị hữu hạn.
- `up`/sample data không bị mất bởi drop/limit.
- Query, recording/alert rules và Grafana vẫn cho kết quả đúng.
- Resource trends giảm hoặc ổn định; head cardinality/disk có thể cần thêm thời gian để phản ánh.

Ghi lại timeline và metric contract thay đổi để ngăn phát sinh churn lần nữa.


## 15. Lab quan sát churn bằng các thao tác chỉ đọc

### 15.1. Điều kiện

Lab giả định Prometheus server ở `127.0.0.1:9090` hoặc địa chỉ nội bộ tương đương, có quyền **đọc** HTTP API và PromQL, có self-scrape và ít nhất một job ứng dụng. Các lệnh là ví dụ cho người học **chưa được chạy** trên hạ tầng đang thao tác.

**Không tạo hàng triệu labels ngẫu nhiên trên production** chỉ để tạo spike minh họa. Nếu cần benchmark, dùng môi trường cô lập, giới hạn CPU/RAM/disk và dữ liệu dùng một lần.

### 15.2. Bước A — Xác nhận self-metrics

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_tsdb_head_series_created_total
~~~

~~~promql
prometheus_tsdb_head_series_removed_total
~~~

Nếu kết quả rỗng, xác minh `up{job="prometheus"}`, datasource và metric names/version. Không coi absence của metric là churn bằng 0.

### 15.3. Bước B — Churn so với cardinality

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

~~~promql
increase(prometheus_tsdb_head_series_created_total[1h])
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Vẽ ba panels cùng source, ghi creation rate hiện tại, số series head, creation events trong giờ qua và mốc restart gần nhất. Khi rate biến động, không lấy một snapshot `rate5m×3600` để thay `increase[1h]`.

### 15.4. Bước C — Tìm target đáng nghi

~~~promql
topk(10, scrape_series_added)
~~~

~~~promql
topk(10, sum_over_time(scrape_series_added[1h]))
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

Kết hợp `job`/`instance`, `up` và lịch deployment. Một target mới xuất hiện trong topk ở lần scrape đầu có thể bình thường; target liên tục báo additions ở nhiều lần scrape mới đáng nghi.

### 15.5. Bước D — Xem metric và label bằng HTTP API

~~~bash
BASE='http://127.0.0.1:9090'

curl -fsS "$BASE/api/v1/status/tsdb?limit=20" \
  | jq '.data.headStats'

curl -fsS "$BASE/api/v1/status/tsdb?limit=20" \
  | jq -r '.data.seriesCountByMetricName[] | [.name,.value] | @tsv'

curl -fsS "$BASE/api/v1/status/tsdb?limit=20" \
  | jq -r '.data.labelValueCountByLabelName[] | [.name,.value] | @tsv'
~~~

Các endpoint trên là GET/read-only. Thay `BASE` theo mạng/TLS được phép. Không gửi toàn bộ label values/metadata nội bộ lên ticket công khai hoặc CI logs.

### 15.6. Bước E — Viết giả thuyết có thể bác bỏ

Ví dụ: “Sau rollout SDK, churn tăng 3→200 series/s. `scrape_series_added` của `checkout-api` tăng mỗi scrape và `route` có 100.000 distinct values. Giả thuyết: exporter dùng raw path thay route template.”

Kiểm chứng bằng code config/router, một vài dòng metrics **được redact** và staging traffic. Nếu fix đúng, created rate/scrape additions phải giảm trong khi request count/error ratio và `up` vẫn hợp lệ.

### 15.7. Bước F — So trước/sau

| Chỉ số | Trước sửa | Sau sửa khi ổn định |
|---|---|---|
| Created rate | Cao | Gần baseline |
| `scrape_series_added` | Cao mỗi scrape | Thấp trừ series mới hợp lệ |
| `head_series` | Có thể cao | Có thể giảm theo head lifecycle |
| `up` | 1 | Vẫn 1 |
| Request/error SLI | Có dữ liệu | Không bị mất |
| CPU/RSS/WAL/remote pending | Có thể tăng | Xu hướng ổn định |
| Label values | Unbounded | Bounded |

Không yêu cầu head series giảm ngay ở lần scrape đầu sau rollout: series cũ có thể còn trong head và blocks cho tới khi bị GC/truncation/retention.

## 16. Chọn cách thiết kế theo mục tiêu quan sát

### 16.1. Khi cần SLO theo tenant

Không phải mọi `tenant_id` đều bị cấm: một hệ thống có vài chục tenants doanh nghiệp, dimension ổn định và yêu cầu SLO riêng có thể cho phép metric per-tenant **với ngân sách/owner rõ ràng**. Nhưng một dịch vụ có hàng triệu tenants hoặc session IDs không nên thêm chiều này vào toàn bộ metrics.

Một hướng cân bằng: service metrics gộp theo `tenant_tier` hoặc `region`; per-tenant metrics chỉ cho tập có SLO rõ; chi tiết request qua logs/traces/events. Prometheus không thay transactional event store cho billing/financial records.

### 16.2. Khi muốn biết task nào thất bại

Thay:

~~~text
job_failed_total{task_id="task-018392"} 1
~~~

bằng:

~~~text
job_failed_total{task_type="invoice-import",reason="timeout"} 98
job_completed_total{task_type="invoice-import",result="success"} 2300
~~~

ID từng task và stacktrace nằm trong logs/traces. Nếu muốn số tasks đang chạy, dùng gauge theo task_type hữu hạn. Nếu cần đo duration distribution, dùng histogram theo task_type/outcome.

### 16.3. Khi vẫn cần drilldown theo pod

Giữ `pod`/`instance` trên các metrics cần xem replica lỗi, nhưng hạn chế mang `pod_uid`, `container_id` và `image_digest` vào mọi series nếu không có nhu cầu. Recording rules theo `job,namespace,service` phục vụ dashboard tổng; raw per-pod còn dùng cho điều tra.

Không drop `cluster` nếu nhiều clusters dùng cùng job/instance identity; aggregation và uniqueness có thể bị sai.

### 16.4. Khi thêm buckets vào histogram

Trước khi tăng buckets hoặc labels của classic histogram:

1. Tính số series tối đa có thể phát sinh từ buckets × routes × instances.
2. Chỉ giữ độ phân giải phục vụ SLO/dashboard.
3. Xem native histogram nếu client/backend hỗ trợ, nhưng benchmark memory/query/storage thực tế.
4. Theo dõi sample throughput, churn, head series và remote write sau rollout.

### 16.5. Khi mục tiêu chỉ là giảm remote storage cost

`write_relabel_configs` lọc trước khi gửi remote nhưng **không làm local TSDB ngừng ingest**. Nếu cần giảm head creation churn thì phải sửa ở instrumentation hoặc trước local ingest; nếu chỉ muốn giảm remote volume thì remote filtering có thể phù hợp.

### 16.6. Khi muốn giảm retention

Giảm `storage.tsdb.retention.time` làm ít blocks lịch sử được giữ hơn, nhưng **không loại chi phí tạo identity trong head ngay lúc ingest**. Nếu CPU/RAM tăng vì high churn, retention ngắn không thay được label contract tốt.


## 17. Bảng xử lý sự cố nhanh

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra phù hợp |
|---|---|---|
| `head_series` cao liên tục | Nhiều series ổn định hoặc series cũ còn head | Xem created rate, removed rate và TSDB status |
| `head_series` ít đổi nhưng CPU/GC tăng | Series mới liên tục tạo và series cũ bị GC | Xem created rate, head GC, sample rate |
| `created_total` tăng mạnh ngay sau restart | Head reinitialization/WAL replay và restart counter | So `process_start_time_seconds`, logs, scrape cache |
| `scrape_series_added` spike ở một target mới | Target vừa được discover | Theo dõi vài scrapes sau khi target ổn định |
| `scrape_series_added` cao mỗi lần | Unbounded labels hoặc xuất nhiều series mới mỗi scrape | Xem raw metric contract/TSDB top labels |
| `scrape_samples_scraped` lớn, additions thấp | Ingest volume cao nhưng identities ổn định | Điều tra scrape interval/sample volume |
| `scrape_samples_scraped` nhỏ, additions gần bằng samples | Mỗi sample thuộc một identity mới | Kiểm tra request/session/task IDs |
| `route` có rất nhiều distinct values | Raw HTTP paths chứa IDs | Chuyển sang router path template |
| `pod_uid` hoặc `container_id` tăng mạnh | Crash loops, rapid churn hoặc relabel metadata rộng | Xem K8s events/rollouts và target relabeling |
| `head_series_created_total` tăng sau thêm histogram buckets | Thêm `le` values và dimensions | Tính bucket × label combinations |
| Memory tăng mà created rate không đổi | Query load, samples/chunks, histograms, queues | So RSS, head chunks, query/remote metrics |
| WAL/disk tăng bất thường | Churn cao, ingest cao, compaction hoặc WAL truncation | Xem created rate, appends, disk, logs |
| Remote backlog tăng sau churn | Remote series cache/queue overhead hoặc receiver/network lỗi | `prometheus_remote_storage_samples_pending` và receiver health |
| `scrape_samples_post_metric_relabeling` giảm, `up=1` | Metric filtering có hiệu lực | Kiểm tra downstream metrics/alerts còn đầy đủ |
| `up=0` sau bật `sample_limit` | Toàn scrape thất bại khi vượt ngưỡng | Kiểm tra scrape error/config và output volume |
| Xóa `request_id` nhưng vẫn lỗi ingest | Sample identities trùng sau `labeldrop` | Sửa counter tại nguồn; metric relabeling không sum |
| Dropping `pod_uid` làm số liệu sai | Hai sources trùng identity sau drop | Khôi phục nhãn phân biệt, sửa relabel logic |
| Recording rule giảm query latency nhưng RAM vẫn tăng | Raw high-churn vẫn được ingest | Sửa instrumentation/metric relabel trước TSDB |
| Đặt `write_relabel_configs` mà head churn không giảm | Chỉ lọc remote write | Dùng giải pháp upstream/local ingest nếu mục tiêu là local |
| Retention giảm nhưng churn vẫn cao | Retention không giảm work tạo series hiện tại | Sửa label dimensions, không chỉ cắt history |
| Panel “0 churn” khi Prometheus down | No-data fill zero | Thêm self-scrape/up/externally monitored health |
| Churn alert quá ồn khi deployment | Series mới hợp lệ trong rollout | Dùng baseline/for, correlation deployments, review ngưỡng |
| Churn alert không thấy target gây lỗi | Created_total chỉ đo tổng TSDB | Dùng `scrape_series_added` và TSDB status |
| Alert theo `avg(instance:error_ratio)` sai | Trung bình tỷ lệ không trọng số | Cộng tử/mẫu riêng, giữ grouping phù hợp |
| Metric có labels cardinality thấp nhưng nhiều series | Nhiều dimensions nhân với nhau | Xem combinations, histogram buckets và instances |
| Query `sum by(job)` chậm nhưng chỉ một line | Phải quét nhiều raw series trước aggregate | Sửa ingest shape, recording rules có chọn lọc |
| Head series không giảm sau fix | Series cũ chưa qua GC/truncation/retention | Theo dõi created rate trước, head/disk theo thời gian |

### 17.1. Một chuỗi câu hỏi ngắn cho người trực ca

1. Có phải **đúng Prometheus instance** và cùng datasource không?
2. Churn thực là bao nhiêu creations/s, chứ không chỉ head cardinality?
3. Spike có trùng restart/rollout/new targets không?
4. Target nào báo additions liên tục?
5. Metric và label nào có số lượng distinct lớn?
6. Đã có thay đổi nào ở SDK, routing, discovery hoặc relabeling?
7. Có data SLI quan trọng bị mất nếu drop/filter/limit không?
8. CPU, RAM, WAL, query và remote writer có bị tác động đo được không?
9. Fix nguồn đã được kiểm thử và rollout có giám sát chưa?
10. Bao lâu mới có thể kỳ vọng head/blocks cũ được xử lý hết?

## 18. Bài tập có đáp án

### Bài A — Một label mới có tạo series không?

Hai samples:

~~~text
requests_total{job="api",route="/orders",code="200"} 123
requests_total{job="api",route="/orders",code="200"} 124
~~~

Có bao nhiêu series?

**Đáp án:** Một, vì tên metric và toàn bộ labels giống nhau; giá trị sample thay đổi không tạo identity mới.

### Bài B — Thêm request ID

Mỗi request có `request_id` riêng, tốc độ 500 requests/s, tất cả được xuất thành metric label. Trong một phút có thể tạo tối đa bao nhiêu identity mới chỉ từ dimension ấy?

**Đáp án:** Khoảng **30.000 identities/phút** nếu một request tạo một time series label set mới và tất cả đều được xuất/scrape. Đây là trần theo giả định một series/request, không phải dữ liệu thực đã đo.

### Bài C — Nhân cardinality

Có 4 methods, 100 route templates, 8 status codes, 3 regions, 50 instances. Nếu mọi kết hợp xuất hiện, tổng tối đa?

**Đáp án:** `4×100×8×3×50=480.000` series cho một metric; thực tế có thể thấp hơn khi combinations không xảy ra.

### Bài D — Churn khác head size

A và B đều có 100.000 head series. A tạo 2 series/s, B tạo 100 series/s. B tạo bao nhiêu identity events trong một giờ?

**Đáp án:** `100×3600=360.000` creation events, còn A khoảng 7.200. Snapshot head bằng nhau không nghĩa chi phí churn bằng nhau.

### Bài E — Phân biệt gauge và counter

Câu nào dùng đúng?

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

hay

~~~promql
rate(scrape_series_added[5m])
~~~

**Đáp án:** Câu đầu dùng đúng counter created_total để lấy series/s. `scrape_series_added` là gauge số series mới gần đúng **mỗi lần scrape**, không nên dùng `rate` như counter.

### Bài F — Cộng churn một giờ theo target

Muốn xem tổng số additions per-target được báo qua các scrapes trong một giờ, PromQL gì?

**Đáp án:**

~~~promql
sum_over_time(scrape_series_added[1h])
~~~

Đây là tổng **gauge samples đã quan sát**, chỉ xấp xỉ; có thể bỏ lỡ giá trị giữa các lần scrape của Prometheus monitoring chính mình hoặc bị nhiễu khi scrape cache reset.

### Bài G — `created−removed=0` có nghĩa churn bằng 0?

Created 80/s, removed 80/s. Hệ thống có churn không?

**Đáp án:** **Có**, gross creation churn vẫn 80/s. Hiệu ròng bằng 0 không chứng minh không có chi phí tạo series.

### Bài H — `count_over_time` có đếm series mới không?

~~~promql
count_over_time(http_requests_total[5m])
~~~

trả 20. Có phải đã tạo 20 series mới?

**Đáp án:** Không. Hàm đếm **20 samples trong range của từng series**, không đếm identity creations. Dùng TSDB created counter và scrape additions để điều tra churn.

### Bài I — Histogram classic tăng số series

Histogram có 10 bucket boundaries (gồm +Inf) và thêm `_sum`/`_count`, 100 routes và 10 instances. Khi mọi tổ hợp hiện diện, có bao nhiêu series?

**Đáp án:** `(10+2)×100×10=12.000` series. Chưa tính các dimensions khác như method/code.

### Bài J — `labeldrop` có gộp counters không?

Exporter có:

~~~text
requests_total{request_id="a"} 1
requests_total{request_id="b"} 1
~~~

Sau bỏ `request_id` có tự xuất `requests_total{} 2` không?

**Đáp án:** Không. Metric relabeling không tổng hợp bằng phép cộng; cả hai có thể trùng identity và gặp duplicate-sample handling. Phải sửa instrumentation để một counter tích lũy đúng nghĩa hoặc drop metric debug không cần.

### Bài K — Vượt sample_limit

Job có `sample_limit: 20000`. Sau metric relabeling một lần scrape vẫn có 21.000 samples. Prometheus có nhận 20.000 và bỏ 1.000 không?

**Đáp án:** Không. Theo cấu hình Prometheus, **toàn bộ scrape bị coi là thất bại**; cần kiểm tra `up` và scrape error. `sample_limit` không giải quyết distinct label values tăng qua nhiều scrapes.

### Bài L — Remote write filtering

`write_relabel_configs` bỏ metric debug trước khi gửi remote. `prometheus_tsdb_head_series_created_total` trên local có chắc giảm không?

**Đáp án:** Không. Local TSDB đã ingest samples trước khi remote write filtering. Muốn giảm local churn phải sửa source hoặc lọc trước local ingest.

### Bài M — Recording rule có loại chi phí raw không?

Rule `sum by(job)(rate(http_requests_total[5m]))` tạo một line trên Grafana. Nếu raw có 1 triệu request ID series, local TSDB còn phải giữ chúng không?

**Đáp án:** Có, nếu vẫn được scrape/ingest. Recording rule có thể giảm chi phí query dashboard lặp lại nhưng không sửa raw labels high churn.

### Bài N — Head không giảm ngay sau fix

Từ 1000 creations/s xuống 2/s sau sửa exporter, head_series vẫn cao trong 10 phút. Fix thất bại?

**Đáp án:** Chưa thể kết luận. Series cũ còn trong head tới vòng GC/truncation. Đo created rate/scrape additions, sau đó xem head trend, index/blocks và storage về lâu dài.

### Bài O — Churn sau Prometheus restart

`created_total` có spike lúc process vừa restart, `scrape_series_added` cũng spike ở lần scrape đầu. Có thể khẳng định SDK vừa tạo labels động?

**Đáp án:** Không. Head replay và scrape cache initialization có thể gây spike. Kiểm tra `process_start_time_seconds`, logs, target lifecycle và mức churn sau khi ổn định.

### Bài P — So sánh sample ingest và churn

Target A scrape 10.000 samples mỗi 15 giây và không thêm series sau lần đầu. Target B scrape 200 samples nhưng có 180 series mới mỗi lần. Target nào có churn cao?

**Đáp án:** **B** có churn cao theo mỗi scrape; A có sample ingest volume cao nhưng label sets ổn định. Cần xem cả hai loại tải chứ không chọn một metric duy nhất.

### Bài Q — Chọn dimension cho mục tiêu nghiệp vụ

Đội muốn đo tỷ lệ lỗi theo **enterprise/free** và tra cứu một request cụ thể. Nên thêm `user_id`, `request_id` vào Prometheus labels không?

**Đáp án:** Nên dùng `tenant_tier="enterprise|free"` hoặc outcome/status labels hữu hạn cho metrics; đưa `request_id` vào logs/traces để drilldown. Không đưa ID từng request/user vào tất cả series.

### Bài R — Khi nào giới hạn labels có thể gây mất telemetry?

Một scrape có một sample chứa 45 labels nhưng `label_limit: 40`. Kết quả?

**Đáp án:** Toàn scrape có thể bị đánh dấu failed vì có sample vượt giới hạn sau metric relabeling. Đây là guardrail, không tự loại 5 labels thừa. Cần sửa instrumentation hoặc cấu hình nhãn trước khi thay ngưỡng.


## 19. Checklist production: kiểm soát tốc độ tạo chuỗi mới

### 19.1. Hợp đồng metric và nhãn

- [ ] Mỗi metric quan trọng có owner và mô tả ngữ nghĩa/đơn vị rõ ràng.
- [ ] Đã phân biệt **event identity** với **dimension cần aggregate**.
- [ ] Không dùng `request_id`, `trace_id`, `user_id`, email, session ID hoặc raw exception message làm nhãn thường.
- [ ] Nhãn `route` là route template (`/orders/{id}`), không phải raw URL path.
- [ ] Có kiểm tra nhãn tăng giá trị theo mỗi request, job run, pod restart hoặc deployment.
- [ ] Các dimensions có danh sách giá trị hữu hạn hoặc ngân sách đã được chấp thuận.
- [ ] Không tự thêm toàn bộ Kubernetes discovered metadata vào mọi metric.
- [ ] Đã ước tính tác động nhân của labels và classic histogram buckets.
- [ ] Những series cần phân biệt theo instance/cluster/tenant không bị làm mất uniqueness.
- [ ] Với metrics ít giá trị labels hữu hạn, đã cân nhắc zero initialization một cách có kiểm soát.
- [ ] Logs/traces/events được dùng cho chi tiết từng ID thay vì ép Prometheus lưu như label.
- [ ] Sửa labels của exporter/SDK phải đi qua review và kiểm thử hợp đồng telemetry.

### 19.2. Đo lường churn, không chỉ cardinality

- [ ] Có panel `prometheus_tsdb_head_series` theo từng Prometheus instance.
- [ ] Có panel `rate(prometheus_tsdb_head_series_created_total[5m])` và cửa sổ dài hơn để biết baseline.
- [ ] Có panel `rate(prometheus_tsdb_head_series_removed_total[5m])` để hiểu head lifecycle, không nhầm là target removal.
- [ ] Không lấy created trừ removed để kết luận gross churn bằng 0.
- [ ] Có số đo appended samples/s để tách vấn đề high ingest khỏi high churn.
- [ ] Có `scrape_series_added` và `scrape_samples_post_metric_relabeling` để tìm target gây additions.
- [ ] Không dùng `rate(scrape_series_added[5m])` như đối với counter.
- [ ] Khi dùng `sum_over_time(scrape_series_added[1h])`, đã biết đó chỉ là xấp xỉ theo các gauge samples được quan sát.
- [ ] Có kiểm tra `up` và absence của self-metrics; không fill no-data thành zero.
- [ ] Có đối chiếu process restart/replay và lần đầu discover target để loại các spikes bình thường.
- [ ] Khi HA, đã xác định đang đo một TSDB instance hay tổng chi phí nhiều replicas.
- [ ] Chỉ số `created_total` được đọc trong bối cảnh counter reset/replay, không dùng như danh sách distinct identities tuyệt đối.

### 19.3. Phân tích chi phí và root cause

- [ ] Đã chụp `/api/v1/status/tsdb` với giới hạn danh sách hợp lý.
- [ ] Có đọc `seriesCountByMetricName` và `labelValueCountByLabelName` thay vì chỉ `headStats.numSeries`.
- [ ] Không cộng label-pair counts thành tổng unique series.
- [ ] Không nhầm `memoryInBytesByLabelName` với tổng RAM process.
- [ ] Đã xem CPU/RSS/GC, head chunks, disk/WAL, query latency và remote write backlog.
- [ ] Đã kiểm tra khả năng scrape trùng qua nhiều jobs và việc target churn do Kubernetes.
- [ ] Đã phân biệt việc giữ series cũ trong head với việc vẫn đang tạo series mới.
- [ ] Không lấy một biểu đồ Grafana chỉ có một line làm bằng chứng raw query có ít series.
- [ ] Đã kiểm tra recording rules có giảm nhãn output hay chỉ sao chép raw cardinality.
- [ ] Có ước tính công suất theo creations/s, samples/s, labels bytes, retention và capacity.

### 19.4. Khắc phục và các giới hạn an toàn

- [ ] Ưu tiên sửa instrumentation tại nguồn trước các workaround phía Prometheus.
- [ ] Nếu drop metric bằng `metric_relabel_configs`, đã xác nhận không làm mất alert/SLI/dashboard cần thiết.
- [ ] Không dùng `labeldrop` như phép sum; đã kiểm tra collision/duplicate identity.
- [ ] Không coi `write_relabel_configs` là biện pháp giảm local TSDB ingest.
- [ ] Hiểu `sample_limit` và `label_limit` có thể khiến **toàn scrape failed**.
- [ ] Không xem việc giảm `scrape_interval`/retention là giải pháp toàn diện cho churn.
- [ ] Không xóa WAL hoặc TSDB blocks để chữa chi phí nhãn một cách đột ngột.
- [ ] Ngưỡng alert creation rate được chọn dựa trên baseline và capacity, có xử lý noise khi rollout.
- [ ] Có giám sát độc lập khi Prometheus tự giám sát chính nó bị down.
- [ ] Rollout sửa telemetry theo từng nhóm, có kiểm tra `up` và downstream SLI.
- [ ] Nếu một nhãn cần per-tenant/per-pod drilldown, có owner/quota/retention và quyết định rõ về chi phí.

### 19.5. Xác nhận cải thiện

- [ ] Churn rate và scrape additions trở về baseline sau khi giai đoạn khởi động/rollout ổn định.
- [ ] Số lượng nhãn mới được kiểm soát, không còn raw IDs trong metric label values.
- [ ] Head cardinality/blocks giảm hoặc ổn định theo đúng vòng đời TSDB, không đòi giảm tức thời.
- [ ] Sample ingest và request/error/latency SLI vẫn đầy đủ, không bị filter nhầm.
- [ ] `up` vẫn khỏe và không có scrape failure do limits.
- [ ] Remote write queue, query latency và resource footprint có cải thiện đo được.
- [ ] Quyết định đã được ghi vào metric contract/runbook và CI/review để tránh tái diễn.
- [ ] Incident report ghi rõ các mốc UTC, Prometheus instance, thay đổi labels và số liệu trước/sau.

**Điểm cần nhớ:** Hiệu năng Prometheus không chỉ phụ thuộc **có bao nhiêu series trong head** mà còn phụ thuộc **tốc độ liên tục sinh series mới do nhãn thay đổi**. Mỗi identity mới có chi phí metadata/index/WAL/head/GC và có thể tăng remote-write memory, trong khi một series ổn định có thể append samples hiệu quả hơn. Hãy đo **created rate + scrape additions + head cardinality + sample ingest + resource health**, sau đó sửa **nhãn động tại nguồn**; relabeling chỉ là công cụ bổ trợ có điều kiện.

## Tài liệu tham khảo

1. [Prometheus — Metric and label naming: mỗi tổ hợp labels tạo time series mới](https://prometheus.io/docs/practices/naming/)
2. [Prometheus — The Zen of Prometheus: cardinality và design conventions](https://prometheus.io/docs/practices/the_zen/)
3. [Prometheus — Data model: identity theo metric name và label set](https://prometheus.io/docs/concepts/data_model/)
4. [Prometheus — Jobs and instances: up, scrape samples, scrape_series_added](https://prometheus.io/docs/concepts/jobs_instances/)
5. [Prometheus — Local storage: head, WAL, blocks, retention và compaction](https://prometheus.io/docs/prometheus/latest/storage/)
6. [Prometheus — HTTP API: TSDB head status và top cardinality statistics](https://prometheus.io/docs/prometheus/latest/querying/api/)
7. [Prometheus — Configuration: target relabeling, metric relabeling, scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
8. [Prometheus — Query functions: rate, increase, sum_over_time, absent](https://prometheus.io/docs/prometheus/latest/querying/functions/)
9. [Prometheus — Query operators: sum by, topk, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
10. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
11. [Prometheus — Remote write tuning: WAL reader, series cache, memory và backlog](https://prometheus.io/docs/practices/remote_write/)
12. [Prometheus — Recording rules: groups và evaluation](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
13. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
14. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
15. [Prometheus TSDB — Head instrumentation trong mã nguồn dự án](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go)
16. [Robust Perception — Finding churning targets with scrape_series_added](https://www.robustperception.io/finding-churning-targets-in-prometheus-with-scrape_series_added/)

**Ghi chú phiên bản:** Những tên self-metrics và HTTP API được diễn giải dựa trên tài liệu Prometheus công khai tại ngày 06/12/2026. Chi tiết tên/labels, cache behavior và feature flags có thể đổi theo bản phát hành. Trong production hãy xác minh **build version, metrics thực xuất ở `/metrics`, cấu hình đã nạp và schema API của tiến trình**; tất cả ngưỡng/số liệu workload trong bài là ví dụ, không phải giới hạn chính thức.
