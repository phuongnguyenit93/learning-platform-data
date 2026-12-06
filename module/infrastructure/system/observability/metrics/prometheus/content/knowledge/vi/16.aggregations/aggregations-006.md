# Độ lệch chuẩn, phương sai và phạm vi sử dụng trong phân tích

Hai cụm ứng dụng có thể cùng đạt mức CPU trung bình 35%, nhưng một cụm phân tải khá đều, trong khi cụm còn lại có một replica quá tải và nhiều replica gần như nhàn rỗi. Nếu chỉ dùng `avg()`, sự khác biệt đó bị che khuất. **Độ lệch chuẩn** và **phương sai** giúp định lượng mức độ phân tán của các giá trị quanh trung bình, bổ sung cho các phép tổng hợp `sum`, `avg`, `min` và `max` trong PromQL.

Trong chương **Phép tổng hợp** của module `OBSERVABILITY_METRICS_PROMETHEUS`, chúng ta sẽ sử dụng `stddev`, `stdvar`, `stddev_over_time` và `stdvar_over_time` để phân tích sự chênh lệch giữa các replica, độ biến động của một metric theo thời gian, chất lượng phân tải và tính ổn định của tài nguyên. Bài liên hệ trực tiếp tới chuỗi thu thập metrics từ scrape/discovery/relabeling, việc chọn nhãn khi truy vấn PromQL, thiết kế recording/alerting rules, hiển thị Grafana và kiểm soát tải/cardinality trong Prometheus TSDB.

**Phân biệt ngay từ đầu:** `stddev` và `stdvar` là **toán tử aggregation giữa các phần tử của một instant vector tại cùng thời điểm đánh giá**; `stddev_over_time` và `stdvar_over_time` là **hàm tính trên các mẫu theo thời gian của từng series trong một range vector**. Chúng trả lời những câu hỏi khác nhau, dù tên trông gần giống nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa thống kê của **population variance** và **population standard deviation**, bao gồm công thức và đơn vị.
2. Viết đúng `stddev(v)`, `stdvar(v)` và cú pháp `by(...)` / `without(...)` để xác định nhóm series cần so sánh.
3. Phân biệt độ phân tán **giữa các instance/pod** với biến động **theo thời gian** của một instance.
4. Sử dụng `stddev_over_time(metric[30m])` và subquery `stddev_over_time(rate(counter[5m])[1h:1m])` đúng kiểu dữ liệu.
5. Biết khi nào cần chuẩn hóa bằng **hệ số biến thiên** (coefficient of variation, CV), khi nào phải cân nhắc số phần tử và nhãn bị thiếu.
6. Nhận diện lỗi phổ biến với Counter, histogram, trọng số traffic, ngoại lệ/outlier, mixed float–native histogram và dữ liệu stale.
7. Áp dụng trong dashboard Grafana, alerting/recording rules và quy trình điều tra bất cân bằng giữa các replica.

## 2. Từ trung bình đến phương sai và độ lệch chuẩn

Xét **bốn replica** của một dịch vụ, mức sử dụng CPU tại cùng thời điểm lần lượt là:

```text
replica-a: 0.20 CPU core
replica-b: 0.30 CPU core
replica-c: 0.30 CPU core
replica-d: 0.60 CPU core
```

Đây là các **giá trị đo giả lập** theo đơn vị CPU core. Nếu mỗi replica có giới hạn 1 core, chúng tương ứng 20%, 30%, 30% và 60% của một core. Nếu quota CPU của các replica khác nhau, **không được tự gọi 0.60 core là 60% quota** mà chưa chia đúng giới hạn.

### 2.1. Trung bình

Với \(N\) quan sát \(x_1,\ldots,x_N\), trung bình:

\[
\mu = \frac{1}{N}\sum_{i=1}^{N}x_i
\]

Với bốn replica trên:

\[
\mu = \frac{0.20+0.30+0.30+0.60}{4} = 0.35\ \text{core}
\]

### 2.2. Phương sai tổng thể (population variance)

Phương sai đo **trung bình bình phương khoảng cách tới trung bình**:

\[
\sigma^2 = \frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2
\]

| Replica | Giá trị \(x_i\) | \(x_i-\mu\) | \((x_i-\mu)^2\) |
|---|---:|---:|---:|
| A | 0.20 | -0.15 | 0.0225 |
| B | 0.30 | -0.05 | 0.0025 |
| C | 0.30 | -0.05 | 0.0025 |
| D | 0.60 | +0.25 | 0.0625 |
| **Tổng** | **1.40** | **0** | **0.0900** |

\[
\sigma^2 = \frac{0.0900}{4} = 0.0225\ \text{core}^2
\]

Phương sai có **đơn vị bình phương**: nếu số liệu là giây thì variance mang đơn vị giây²; nếu là CPU core thì là core². Vì vậy variance hữu ích cho phép tính thống kê, nhưng có thể khó diễn giải trực tiếp với người trực vận hành.

### 2.3. Độ lệch chuẩn tổng thể (population standard deviation)

Độ lệch chuẩn là căn bậc hai của phương sai:

\[
\sigma = \sqrt{\sigma^2} = \sqrt{0.0225} = 0.15\ \text{core}
\]

**Đơn vị của độ lệch chuẩn giống đơn vị của metric gốc.** Ở ví dụ này, độ phân tán là 0.15 CPU core (nếu quy về 1-core quota thì bằng **15 điểm phần trăm**). Đừng nhầm “15 điểm phần trăm” với “CPU tăng 15% tương đối”.

### 2.4. Vì sao chia cho \(N\), không phải \(N-1\)?

Prometheus `stddev` và `stdvar` dùng **công thức tổng thể** (*population*), chia cho **số giá trị thực có trong nhóm tại thời điểm đánh giá** \(N\), chứ không dùng mẫu thống kê (*sample*) với hiệu chỉnh Bessel \(N-1\).

| Cách tính | Mẫu số | Với bốn giá trị ví dụ |
|---|---:|---:|
| Population variance, PromQL `stdvar` | \(N=4\) | 0.0225 core² |
| Population standard deviation, PromQL `stddev` | \(\sqrt{\sigma^2}\) | 0.15 core |
| Sample variance dùng trong một số phần mềm thống kê | \(N-1=3\) | 0.0300 core² |
| Sample standard deviation | \(\sqrt{0.0300}\) | xấp xỉ 0.1732 core |

Nếu đối chiếu PromQL với Excel/Pandas/R, phải chọn **công thức population** tương ứng; nếu không, bạn có thể kết luận sai rằng Prometheus tính toán không chính xác.

## 3. stddev và stdvar: tổng hợp **giữa các series**

Các toán tử aggregation PromQL:

```promql
stddev(process_resident_memory_bytes{job="api"})
```

```promql
stdvar(process_resident_memory_bytes{job="api"})
```

Ở mỗi thời điểm đánh giá, Prometheus lấy **một giá trị float đang hiện hành từ mỗi series** của instant vector đầu vào rồi tính phương sai/độ lệch chuẩn qua những phần tử đó. Không có bước tự lấy 5 phút dữ liệu lịch sử ở đây.

### 3.1. Kiểu dữ liệu và cú pháp

```text
stddev(<instant-vector-expression>)
stdvar(<instant-vector-expression>)

stddev by (<label_list>) (<instant-vector-expression>)
stdvar by (<label_list>) (<instant-vector-expression>)

stddev without (<label_list>) (<instant-vector-expression>)
stdvar without (<label_list>) (<instant-vector-expression>)
```

Ví dụ:

```promql
# Độ lệch chuẩn của RSS memory giữa các process thuộc từng job.
stddev by (job) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

```promql
# Phương sai của RSS memory giữa các process thuộc từng job.
stdvar by (job) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

**Không nhầm:** một series `process_resident_memory_bytes` đo RAM resident của một process; nếu mỗi target đại diện nhiều process hoặc metric bị nhân đôi bởi nhiều nguồn scrape, mỗi phần tử vẫn có trọng số **một** trong tính toán. Cần xác định “một điểm dữ liệu” đại diện cho process, instance, pod hay node trước khi diễn giải độ phân tán.

### 3.2. Không dùng một Counter tích lũy làm đầu vào nếu muốn so throughput

**Sai mục tiêu:**

```promql
stddev by (job) (
  http_requests_total{job="api"}
)
```

Kết quả đo mức phân tán của **giá trị Counter tích lũy**, chịu ảnh hưởng rất lớn bởi thời gian uptime/restart và số lần request kể từ lần reset. Nó **không** đo sự chênh lệch tải **hiện tại** giữa các instance.

**Đúng ý định đo throughput:**

```promql
stddev by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Tuy nhiên, đoạn này chỉ đúng “giữa các instance” nếu mỗi instance có **một series Counter duy nhất**. Với Counter có nhiều labels `status`, `method`, `route`, mỗi phần tử là một tổ hợp nhãn, nên `stddev by(job)` đang so **mọi chuỗi status/method/route/instance**, không phải tải tổng của mỗi instance.

**Muốn so tải tổng của các instance**, cần tính rate theo từng series rồi **cộng trong mỗi instance trước**:

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Như vậy đầu vào của `stddev by(job)` chứa **một rate tổng trên mỗi instance**, đúng đối tượng so sánh.

## 4. by và without quyết định nhóm so sánh

Giả sử:

```text
process_resident_memory_bytes{job="api",environment="production",instance="api-a"} 400000000
process_resident_memory_bytes{job="api",environment="production",instance="api-b"} 450000000
process_resident_memory_bytes{job="api",environment="staging",instance="api-stg"} 300000000
process_resident_memory_bytes{job="worker",environment="production",instance="worker-a"} 270000000
process_resident_memory_bytes{job="worker",environment="production",instance="worker-b"} 300000000
```

Chọn nhóm là quyết định **ngữ nghĩa**, không chỉ là cú pháp:

| Biểu thức | Những giá trị được so sánh trong từng nhóm |
|---|---|
| `stddev(process_resident_memory_bytes)` | Tất cả process của mọi job và môi trường đang được chọn, trộn chung |
| `stddev by(job)(...)` | Các process cùng job, **có thể trộn production với staging** |
| `stddev by(job, environment)(...)` | Các process cùng job **và** cùng environment |
| `stddev without(instance)(...)` | Nhóm theo **mọi nhãn còn lại** trừ instance (và tên metric); cần kiểm tra các chiều khác |
| `stddev by(environment)(...)` | Các process cùng environment, **có thể trộn api và worker** |

**Cú pháp thường dùng:**

```promql
stddev by (job, environment) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

Tương đương về mục tiêu nhóm *nếu tập nhãn đầu vào chỉ có `job`, `environment`, `instance`*:

```promql
stddev without (instance) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

Nhưng nếu về sau được thêm nhãn `zone`, `pod` hoặc `team`, hai cách **có thể không còn tương đương**: `without(instance)` vẫn giữ các nhãn khác và tạo nhóm chi tiết hơn, còn `by(job,environment)` loại chúng. Với dashboard production có mục tiêu nhóm rõ ràng, `by(...)` thường dễ giữ ổn định ngữ nghĩa khi schema nhãn thay đổi.

### Một ví dụ đối chiếu kết quả

Trên dữ liệu giả lập:

- `api/production` có 400 MB và 450 MB, nên trung bình là 425 MB, độ lệch chuẩn **25 MB**, phương sai **625 MB²**.
- `worker/production` có 270 MB và 300 MB, nên trung bình là 285 MB, độ lệch chuẩn **15 MB**.
- `api/staging` chỉ có một giá trị 300 MB, nên độ lệch chuẩn **0** đối với nhóm một phần tử.

**Diễn giải:** độ lệch chuẩn 0 của staging **không chứng minh dịch vụ cân bằng tải**; chỉ có **một quan sát**, không có gì để so. Khi dùng dashboard/alert, nên hiển thị **số series hợp lệ trong nhóm** bên cạnh trung bình và độ lệch chuẩn.

## 5. Mỗi nhóm có N phần tử: n=1, n=0 và giá trị thiếu

| Số giá trị float có mặt trong nhóm | Kết quả thường gặp của stddev/stdvar | Điều có thể kết luận |
|---|---|---|
| \(N \ge 2\) | Tính population variance/stddev | Đo được mức phân tán của **các giá trị đang có**, không tự nói có đầy đủ mọi replica |
| \(N=1\) | `stddev=0`, `stdvar=0` (với giá trị hữu hạn) | **Không đủ** để đánh giá mức đồng đều của một cụm nhiều replica |
| \(N=0\) | **Không có phần tử kết quả cho nhóm đó** | Empty vector khác giá trị 0 |
| Có `NaN`, `+Inf` hoặc `-Inf` | Có thể sinh kết quả không hữu hạn theo IEEE 754 | Phải điều tra số liệu, không tự ép NaN thành 0 |
| Có native histogram samples | `stddev/stdvar` **bỏ qua histogram samples**, có annotation mức info | Không được coi histogram như một float thông thường |

Ví dụ đếm **số process có mặt** cho mỗi job:

```promql
count by (job) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

Nếu job mong đợi bốn replicas nhưng chỉ còn hai series, độ lệch chuẩn được tính trên **hai series còn thấy**, không tính những replica bị mất là 0. Một trường hợp nguy hiểm: replica quá tải đột nhiên không còn scrape được, khiến độ lệch chuẩn giảm, dashboard nhìn “đều tải hơn” trong khi hệ thống đang hỏng.

**Không dùng mỗi `count by(job)(...)` làm expected inventory**: nó chỉ đếm số series hiện tại. Cần đối chiếu số replicas từ deployment/Service Discovery hoặc một nguồn kỳ vọng khác để phát hiện mất target.

## 6. stddev_over_time và stdvar_over_time: biến thiên **trong từng series**

Hai hàm này nhận **range vector** và trả **instant vector**:

```promql
# Độ lệch chuẩn mức sử dụng memory của từng instance trong 30 phút.
stddev_over_time(
  process_resident_memory_bytes{job="api"}[30m]
)
```

```promql
# Phương sai của chính chuỗi memory trong 30 phút.
stdvar_over_time(
  process_resident_memory_bytes{job="api"}[30m]
)
```

Không có `by(...)` trực tiếp trên `stddev_over_time` vì đây là **hàm trên từng series**, không phải toán tử aggregation nhóm nhiều series. Output giữ các nhãn phân biệt từng series; nếu muốn gộp kết quả, có thể bọc bằng aggregation khác với ý nghĩa rõ ràng.

| Câu hỏi | Công cụ đúng |
|---|---|
| Tại thời điểm này, RAM của các replica api lệch nhau bao nhiêu? | `stddev by(job)(process_resident_memory_bytes)` |
| RAM của **replica api-a** biến động trong 30 phút qua ra sao? | `stddev_over_time(process_resident_memory_bytes{instance="api-a"}[30m])` |
| CPU load có dao động mạnh theo thời gian ở từng node? | `stddev_over_time(node_load1[1h])` |
| Request rate của toàn job biến thiên theo thời gian? | **Subquery** trên rate đã được aggregate, rồi `stddev_over_time` |

### 6.1. Một chuỗi theo thời gian minh họa

Giả sử `queue_depth` của một worker nhận bốn mẫu theo các mốc đều nhau:

```text
11:00  2 jobs
11:05  2 jobs
11:10  6 jobs
11:15  10 jobs
```

Trung bình là \((2+2+6+10)/4=5\) jobs; phương sai tổng thể:

\[
\frac{(2-5)^2+(2-5)^2+(6-5)^2+(10-5)^2}{4}
=\frac{44}{4}=11\ \text{jobs}^2
\]

Độ lệch chuẩn là \(\sqrt{11}\approx3.317\) jobs. Với đúng bốn samples đó:

```promql
stdvar_over_time(queue_depth{job="worker",instance="worker-a"}[20m])
```

```promql
stddev_over_time(queue_depth{job="worker",instance="worker-a"}[20m])
```

có thể trả khoảng 11 và 3.317 nếu cửa sổ thực tế lấy **đúng bốn samples**. Phải kiểm tra các mốc và biên cửa sổ (biên trái mở, biên phải đóng); nếu lấy thêm hoặc bớt sample, kết quả sẽ khác.

### 6.2. Hàm over_time cân đều **các samples**, không cân theo thời lượng

Prometheus coi các samples được chọn có **trọng số như nhau**, kể cả khi khoảng cách thời gian giữa chúng không đều. Ví dụ exporter gửi dày trong 10 phút đầu và thưa trong 10 phút cuối: `stddev_over_time` tính trên tất cả samples có mặt, không tự hiệu chỉnh để mỗi phút có trọng số ngang nhau.

Vì vậy khi đo độ ổn định theo thời gian, cần xem `scrape_interval`, scrape gaps, stale markers và dữ liệu thực có mặt. Một dải bị mất mẫu không có nghĩa metric bằng 0 trong dải đó.

## 7. Subquery: đo độ lệch chuẩn của **rate theo thời gian**

Counter tích lũy gần như luôn tăng, nên:

```promql
# Dễ gây hiểu nhầm nếu cần "traffic dao động":
stddev_over_time(http_requests_total{job="api"}[1h])
```

chỉ phản ánh độ phân tán của **giá trị Counter tích lũy** trong một giờ; nó tăng theo traffic/uptime và bị ảnh hưởng reset. Nếu muốn đo **mức dao động request rate trong một giờ**, hãy tạo chuỗi các kết quả `rate` bằng subquery:

```promql
stddev_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
```

Đọc từ trong ra ngoài:

1. `[5m]` lấy samples Counter để tính **rate trung bình 5 phút**, đơn vị requests/s.
2. `rate(...)` trả một **instant vector** tại mỗi thời điểm nội bộ.
3. `[1h:1m]` đánh giá lại biểu thức rate tại nhiều mốc cách 1 phút trong một giờ, tạo **range vector** của các giá trị rate.
4. `stddev_over_time(...)` tính độ lệch chuẩn trên chuỗi rate ấy **cho từng series Counter**.

Nếu muốn độ biến thiên của **tổng rate của job** thay vì từng instance/method/status, cần aggregate đúng thứ tự:

```promql
stddev_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

Kết quả là độ lệch chuẩn theo **thời gian** của **tổng request rate job api**. Nó khác hẳn:

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Biểu thức sau đo độ lệch **giữa các instance tại cùng một mốc**. Không gộp hai kết quả vào một panel có tên chung “stddev request” mà không chú thích trục và ý nghĩa.

### 7.1. Một query_range không phải một subquery

Grafana gọi `/api/v1/query_range` với nhiều bước đánh giá bên ngoài sẽ vẽ một **đường thời gian** của `stddev by(job)(...)`, nhưng **mỗi điểm trên đường** vẫn đo phân tán **giữa các instance** tại mốc đó. Điều này không tự biến toán tử `stddev` thành `stddev_over_time`.

Ngược lại, `stddev_over_time(rate(...)[1h:1m])` tại một instant query đã nhìn **một giờ lịch sử** bên trong, dù kết quả ngoài chỉ có **một điểm**. Phân biệt hai tầng này đặc biệt quan trọng khi dashboard đặt step 5m nhưng subquery chọn step 1m.

## 8. Phạm vi sử dụng 1 — cân bằng tải giữa các replica

Một ứng dụng có các replica phục vụ request có thể cần phân phối traffic tương đối đồng đều để tránh một replica bị quá tải, các replica khác không được tận dụng.

### 8.1. Đầu tiên tạo một rate trên mỗi instance

```promql
sum by (job, instance) (
  rate(http_requests_total{job="api",environment="production"}[5m])
)
```

Trong nhiều hệ thống, metric `http_requests_total` có các nhãn `method`, `status`, `route`. Phép `sum by(job,instance)` bỏ các chiều đó để tạo **tổng request/s trên mỗi instance**. Nếu một request được instrument ở nhiều nơi/metrics khác nhau, phải xác minh bạn **không đếm đôi**.

### 8.2. Xem ba thống kê cùng nhau

```promql
# Mean request rate/instance.
avg by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api",environment="production"}[5m])
  )
)
```

```promql
# Stddev request rate giữa các instances.
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api",environment="production"}[5m])
  )
)
```

```promql
# Số instances đang có rate hợp lệ ở thời điểm query.
count by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api",environment="production"}[5m])
  )
)
```

Khi mean ổn định nhưng stddev tăng, có thể do chênh lệch phân phối request, sticky sessions, load balancer, cache warm-up hoặc một vài instance chậm hơn. Nhưng **stddev tăng không tự chứng minh có lỗi**: traffic có thể được chủ ý phân theo shard, zone, workload hoặc các instance có năng lực khác nhau.

### 8.3. Cần chuẩn hóa khi replica có quy mô khác nhau

Một replica 4 CPU cores và một replica 1 CPU core **không nên bắt buộc có cùng số request/s**. Nếu mục tiêu là kiểm tra mức độ sử dụng tài nguyên so với capacity, hãy dùng **giá trị đã chuẩn hóa theo quota/capacity** (với label matching đúng):

```promql
# Ví dụ khái niệm: mỗi series cpu_usage_cores và cpu_limit_cores
# phải ghép đúng một-một theo job, instance; metric name do hệ thống cung cấp.
stddev by (job) (
  cpu_usage_cores{job="api"}
  /
  on (job, instance)
  cpu_limit_cores{job="api"}
)
```

`cpu_usage_cores` và `cpu_limit_cores` ở đây là **metric minh họa** phải được tạo/kiểm chứng trước khi query. Không mặc định mọi cluster có chúng. Nếu giới hạn bằng 0, không có quota hoặc một vế thiếu series, phép chia có thể vô nghĩa hoặc mất series. Muốn xác định bất cân bằng thực sự, cần so trên **cùng mức capacity**, hoặc phân nhóm theo `instance_type`/`node_pool`.

## 9. Phạm vi sử dụng 2 — độ phân tán của CPU, RAM và hàng đợi

### 9.1. CPU utilization theo Pod

`container_cpu_usage_seconds_total` là Counter số giây CPU tiêu thụ; cần `rate()` trước khi so phân tán. Một triển khai cAdvisor/Kubernetes có thể dùng:

```promql
stddev by (namespace) (
  sum by (namespace, pod) (
    rate(
      container_cpu_usage_seconds_total{
        namespace="payments",
        container!="",
        container!="POD"
      }[5m]
    )
  )
)
```

Kết quả đơn vị là **CPU cores** (số giây CPU/giây) và so giữa các Pod trong namespace. **Không gọi đây là “CPU %”** nếu chưa chia cho capacity. Nhãn `container`, tên metric và việc có series tổng CPU giả hay không tùy collector; kiểm tra dữ liệu thực tế để tránh đếm kép.

### 9.2. RAM resident theo instance

```promql
stddev by (job) (
  process_resident_memory_bytes{job="api"}
)
```

Độ lệch chuẩn có đơn vị **bytes**; dùng quy đổi khi hiển thị:

```promql
stddev by (job) (
  process_resident_memory_bytes{job="api"}
)
/
1024
/
1024
```

Kết quả là MiB (mebibytes). **Phương sai** của bytes có đơn vị bytes², nên việc chia phương sai cho `1024*1024` chỉ chuyển đổi **một phần**, không ra MiB². Nếu muốn MiB² cần chia cho \((1024^2)^2=1024^4\); trong dashboard vận hành, stddev dễ đọc hơn.

### 9.3. Hàng đợi (Gauge) theo consumer

```promql
stddev by (queue) (
  worker_queue_depth{job="queue-consumer"}
)
```

Chỉ có ý nghĩa nếu mỗi series đại diện cho **một queue shard/consumer độc lập**, không phải mỗi instance **đều công bố cùng độ dài global queue**. Nếu một queue được nhiều exporters công bố giá trị giống nhau, stddev gần 0 phản ánh dữ liệu lặp, không chứng minh các consumer có công việc đều nhau.

Một metric dạng Gauge rất thích hợp cho `stddev_over_time` khi muốn biết backlog dao động:

```promql
stddev_over_time(
  worker_queue_depth{job="queue-consumer"}[30m]
)
```

Đó là sự dao động **trong mỗi series queue_depth theo 30 phút**, không phải mức khác nhau giữa consumers hiện tại.

## 10. Phạm vi sử dụng 3 — ổn định theo thời gian và phát hiện biến động

Một instance có RAM trung bình 800 MiB nhưng dao động mạnh giữa 300 MiB và 1,3 GiB sẽ có `stddev_over_time` cao hơn một instance ổn định quanh 800 MiB. Điều này hữu ích để:

- Tìm memory usage biến động khác thường do batch jobs, GC hoặc lifecycle của workload.
- Phát hiện sự thay đổi traffic theo giờ/đợt deploy (sau khi chuyển Counter sang `rate`).
- So sánh độ ổn định của queue length, active sessions, in-flight requests giữa các worker.
- Phát hiện một số bất thường về hoạt động trước khi chạm ngưỡng tuyệt đối.

Ví dụ:

```promql
stddev_over_time(
  process_resident_memory_bytes{job="api"}[1h]
)
```

Để so hệ thống có nhiều instance, có thể lấy số cao nhất trong các stddev theo instance:

```promql
max by (job) (
  stddev_over_time(
    process_resident_memory_bytes{job="api"}[1h]
  )
)
```

Đọc đúng: query thứ hai tìm **instance có độ lệch chuẩn theo thời gian lớn nhất trong job**, nhưng đầu ra chỉ chứa `job`, không cho biết instance nào. Muốn xác định thủ phạm, xem query `stddev_over_time(...)` theo `instance` hoặc dùng `topk()` trên kết quả.

### 10.1. Độ lệch chuẩn không định hướng xu thế

Hai series có cùng stddev có thể có hình dạng khác nhau:

- Dao động lên xuống quanh một mức trung bình ổn định.
- Tăng đều từng phút (trend).
- Phần lớn ổn định, thỉnh thoảng spike mạnh.

Stddev đo **độ phân tán**, không cho biết series tăng hay giảm, có chu kỳ hay có cấu trúc phụ thuộc thời gian. Một memory leak tăng đều có thể có stddev đáng kể, nhưng cần quan sát thêm `deriv()`/xu hướng, min/max, log và profile thay vì chỉ kết luận từ stddev.

## 11. Phạm vi sử dụng 4 — hệ số biến thiên (CV) để so tương đối

Độ lệch chuẩn tuyệt đối không giúp so công bằng các nhóm có mức trung bình rất khác nhau. Ví dụ:

| Nhóm | Mean request rate | Stddev | CV = stddev / mean |
|---|---:|---:|---:|
| Checkout | 100 req/s | 20 req/s | 0.20 = 20% |
| Catalog | 10 req/s | 5 req/s | 0.50 = 50% |

Checkout có stddev tuyệt đối lớn hơn (20 so với 5), nhưng catalog có **phân tán tương đối cao hơn** so với mean của chính nó.

\[
\mathrm{CV} = \frac{\sigma}{\mu}
\]

CV là **không thứ nguyên** nếu tử và mẫu cùng đơn vị. Với các đại lượng có mean gần 0, CV có thể tăng rất mạnh hoặc vô nghĩa; không dùng nó như một thước đo tuyệt đối khi traffic rất thấp hoặc âm/dương cân bằng nhau.

### 11.1. CV giữa các instance

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job=~"api|worker"}[5m])
  )
)
/
avg by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job=~"api|worker"}[5m])
  )
)
```

Lưu ý hai vế cùng group `by(job)`, nên việc chia ghép đúng từng job. Nếu trung bình = 0, giá trị CV không hữu ích; cần kiểm tra mean trước khi đặt ngưỡng. Nếu cần hiển thị %, nhân thêm 100:

```promql
100 *
(
  stddev by (job) (
    sum by (job, instance) (
      rate(http_requests_total{job=~"api|worker"}[5m])
    )
  )
  /
  avg by (job) (
    sum by (job, instance) (
      rate(http_requests_total{job=~"api|worker"}[5m])
    )
  )
)
```

**Không mặc định CV > 0.5 là sự cố.** Một queue sharded theo key, hệ thống sticky sessions hoặc một pool heterogeneous instances có thể có CV cao một cách hợp lý. Ngưỡng phải được hiệu chỉnh trên baseline của chính workload, trong giờ cao/thấp điểm và khi số replica thay đổi.

### 11.2. CV theo thời gian

Với Gauge có mean dương ổn định:

```promql
stddev_over_time(worker_queue_depth{job="worker"}[1h])
/
avg_over_time(worker_queue_depth{job="worker"}[1h])
```

Đây là **mức biến thiên tương đối theo thời gian của từng series**, không phải giữa các consumer. Nếu mean bằng 0 hoặc có dữ liệu thiếu, cần kiểm tra trước khi diễn giải.

## 12. Không nhầm stddev với p95, percentile hoặc độ lệch của request latency

Độ lệch chuẩn của **các giá trị p95 theo instance** không phải độ lệch chuẩn của **tất cả request latencies**. Tương tự, phương sai của các series `_bucket` là phương sai của **bucket counts**, không phải phương sai của thời gian xử lý từng request.

### 12.1. Một ví dụ dễ sai với classic histogram

```promql
# KHÔNG có nghĩa "độ lệch chuẩn latency của requests".
stddev by (job) (
  http_request_duration_seconds_bucket{job="api"}
)
```

Biểu thức này so các **Counter giá trị bucket tích lũy** của các series khác nhau (gồm nhiều ranh giới `le`, instance, route), không so từng latency observation.

Để tính **p95 tổng dịch vụ**, dùng histogram đúng ngữ nghĩa:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Muốn biết p95 **khác nhau giữa các instance** bao nhiêu:

```promql
stddev by (job) (
  histogram_quantile(
    0.95,
    sum by (job, instance, le) (
      rate(http_request_duration_seconds_bucket{job="api"}[5m])
    )
  )
)
```

Ở đây `histogram_quantile` tính **một p95 ước lượng trên mỗi instance**, rồi `stddev by(job)` đo độ lệch chuẩn **giữa những p95 theo instance**. **Nó vẫn không phải stddev của phân phối latency request** và cũng không phải p95 global. Hai instance có p95 giống nhau vẫn có thể có phân phối độ trễ khác nhau ở những phần khác của histogram.

### 12.2. Native histogram: stddev/stdvar không tính trực tiếp trên histogram sample

Prometheus có sample dạng float và native histogram. `stddev` và `stdvar` chỉ làm việc với **float samples**; histogram samples trong instant vector bị **bỏ qua kèm info-level annotation**. Các hàm `stddev_over_time`/`stdvar_over_time` cũng chỉ tính trên **float samples**, với hành vi xử lý histogram samples theo tài liệu phiên bản.

**Không làm như sau để “đo stddev của histogram”:**

```promql
stddev(http_request_duration_seconds{job="api"})
```

Nếu metric trên thực sự chứa native histogram samples, phép này không đo được phân tán latency bên trong các histogram đó. Để so **request rate của từng native histogram**, có thể chuyển counter histogram thành một giá trị float trước:

```promql
stddev by (job) (
  histogram_count(
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Với mỗi series native histogram, `rate` tạo histogram rate, `histogram_count` trả **số observations/giây** dạng float, rồi `stddev` so các rates giữa series. Nhưng đây là **phân tán traffic qua series**, không phải phân tán thời gian xử lý requests.

Muốn p95 global từ native histogram tương thích, dùng:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Không trộn công thức classic `_bucket/le` với native histogram sample tên gốc rồi coi chúng tương đương trong mọi trường hợp. Trước khi viết rules, kiểm tra type thực tế của series, khả năng tương thích histogram schemas và warnings của Prometheus.

## 13. Phân tán giữa các instance không phải phân tán của từng request

Khi tính `stddev by(job)(rate(...))` trên **một rate per instance**, mỗi instance có trọng số ngang nhau. Ví dụ:

```text
instance-a: 1000 requests/s
instance-b:   10 requests/s
instance-c:   10 requests/s
```

`stddev` đo sự khác biệt **giữa ba con số** này, không phải ngẫu nhiên chọn một HTTP request và đo một đại lượng trên request đó. Trọng số của instance-a **vẫn chỉ là một phần tử**, không phải 1000 lần trọng số của instance-b.

Điều này có hai hệ quả:

1. **Độ lệch chuẩn giữa các replica** phù hợp để đánh giá phân tải, nhưng **không** đại diện phân phối theo request nếu lưu lượng các replica khác nhau.
2. **Trung bình p95 của từng instance** hoặc stddev của các p95 không thay thế histogram được **aggregate trên observations** khi cần SLO/p95 global.

Nếu mục tiêu là phân tích trải nghiệm request, instrument histogram có bucket/độ phân giải phù hợp. Nếu muốn so tải instance, xác định rõ mỗi series đại diện cho một instance và các instance có cùng capacity hay không.

## 14. Dữ liệu thiếu, staleness và thay đổi số replica

Tại một thời điểm đánh giá, instant selector chỉ trả những series còn **hợp lệ theo lookback/staleness**. Nếu một target bị mất scrape, bị drop ở target relabeling, hoặc exporter không xuất metric nữa, nó có thể **không còn trong nhóm aggregation**.

### 14.1. Khi thiếu series, stddev có thể giảm giả

Giả sử ba instance có CPU core:

```text
api-a = 0.20
api-b = 0.25
api-c = 0.90
```

Stddev tương đối cao do api-c bận nhiều. Nếu api-c chết và biến mất khỏi selector, chỉ còn 0.20 và 0.25; độ lệch chuẩn **giảm rất mạnh**. Dashboard có thể trông “cân bằng” hơn chính lúc mất replica.

Vì vậy nên kiểm tra đồng thời:

```promql
# Số series CPU hiện có theo job.
count by (job) (
  process_cpu_seconds_total{job="api"}
)
```

```promql
# Các target còn active nhưng lần scrape lỗi.
up{job="api"} == 0
```

Với `process_cpu_seconds_total` dạng Counter, `count` chỉ đếm series hiện diện, **không đo CPU usage**. Để đo CPU usage cần `rate(process_cpu_seconds_total[5m])`. Đồng thời, `up==0` không phát hiện target đã **biến mất hoàn toàn** khỏi discovery; muốn biết thiếu replica phải đối chiếu với inventory/deployment hoặc số target kỳ vọng.

### 14.2. Khi nhóm chỉ còn một series

`stddev` trả 0 cho một nhóm chỉ có một float value hữu hạn. Không đặt alert như:

```promql
# DỄ SAI: stddev thấp có thể do chỉ còn một replica.
stddev by (job) (process_resident_memory_bytes{job="api"}) < 10000000
```

để kết luận “cụm cân bằng” nếu không thêm điều kiện về số replica. Cần bảo vệ bằng `count` và expected inventory. Khi cần phát hiện mất toàn bộ job, có thể xem `absent(up{job="api"})`; biểu thức này không tự phát hiện mất **một** replica trong job nhiều replicas.

### 14.3. NaN, Inf và số liệu không hợp lệ

PromQL dùng float IEEE 754; các mẫu `NaN`/`Inf` có thể tác động đến toán tử aggregation và đưa ra kết quả không hữu hạn. Đừng “sửa” mọi NaN bằng `or vector(0)`, vì như vậy có thể che cả việc metric biến mất và sai dữ liệu exporter.

Khi thấy stddev không hữu hạn, kiểm tra metric gốc, chia cho 0 trong các biểu thức chuẩn hóa, histogram type, số series trong nhóm và warnings/annotations từ query API.

## 15. Hệ số biến thiên và cảnh báo: đừng dùng một ngưỡng tuyệt đối mù quáng

Ví dụ một alert giúp phát hiện chênh lệch traffic giữa các instance. Trước tiên giả định đã có recording rule **một rate trên mỗi instance**, đơn vị request/s:

```yaml
groups:
  - name: traffic-by-instance
    interval: 1m
    rules:
      - record: job_instance:http_requests:rate5m
        expr: |
          sum by (job, instance) (
            rate(http_requests_total{job="api",environment="production"}[5m])
          )
```

Từ đó tính mean, stddev và CV:

```promql
avg by (job) (job_instance:http_requests:rate5m)
```

```promql
stddev by (job) (job_instance:http_requests:rate5m)
```

```promql
stddev by (job) (job_instance:http_requests:rate5m)
/
avg by (job) (job_instance:http_requests:rate5m)
```

Một cảnh báo **minh họa**, chỉ nên điều chỉnh sau khi có baseline:

```yaml
groups:
  - name: traffic-balance
    interval: 1m
    rules:
      - alert: ApiTrafficDistributionSkew
        expr: |
          (
            stddev by (job) (job_instance:http_requests:rate5m{job="api"})
            /
            avg by (job) (job_instance:http_requests:rate5m{job="api"})
          ) > 0.50
          and on (job)
          count by (job) (job_instance:http_requests:rate5m{job="api"}) >= 3
          and on (job)
          avg by (job) (job_instance:http_requests:rate5m{job="api"}) > 10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Phân tải request của job {{ $labels.job }} có độ lệch tương đối cao"
          description: "CV > 0.50 trong 10 phút, khi có ít nhất 3 instance và mean > 10 req/s."
```

**Vì sao có hai cổng điều kiện?**

- `count >= 3` giúp tránh kết luận từ nhóm quá ít phần tử; **vẫn cần** đối chiếu với số replica kỳ vọng ngoài PromQL.
- `avg > 10` tránh alert CV cao khi traffic cực thấp, mean gần 0 hoặc chỉ có một vài request ngẫu nhiên.
- `for: 10m` giảm báo động do thời điểm cân bằng lại khi rollout; đây không phải ngưỡng chuẩn cho mọi service.

**Quan trọng về logic PromQL:** so sánh `> 0.50` tạo instant vector chỉ gồm các nhóm vượt ngưỡng; `and on(job)` giữ lại các nhóm đồng thời thỏa điều kiện count và mean. Vì mọi vế đều đã tổng hợp `by(job)`, phép ghép dựa trên nhãn `job` là rõ ràng.

Nếu traffic phân theo zone/shard hoặc replica capacity khác nhau, CV cao có thể **đúng thiết kế**. Cảnh báo nên đi kèm thông tin phân phối `topk`/`bottomk`, số replica và sự kiện deployment/scale.

## 16. Khi nào **không** nên dùng stddev/stdvar?

| Câu hỏi nghiệp vụ | Công cụ phù hợp hơn | Vì sao |
|---|---|---|
| Tổng request/s toàn dịch vụ | `sum(rate(counter[5m]))` | Stddev không trả tổng |
| Request error ratio | `sum(rate(errors)) / sum(rate(all))` | Đó là **tỷ lệ**, không phải độ phân tán |
| p95 latency của tất cả requests | `histogram_quantile()` trên buckets/histogram đã aggregate | Stddev giữa series không mô tả phân phối từng request |
| Một replica CPU cao nhất | `max by(job)(...)` / `topk()` | Stddev không cho biết replica nào là cao nhất |
| Queue backlog tổng cộng | `sum(queue_depth)` nếu mỗi series là shard khác nhau | Stddev không cho tổng backlog |
| Chỉ cần biết có outlier không | Thêm `max`, `min`, `topk`, quantile và biểu đồ phân phối | Stddev nhạy với outliers nhưng không chỉ danh tính |
| Sự tăng đều của RAM theo thời gian | `deriv(gauge[1h])` hoặc query xu hướng | Stddev không cho biết hướng biến đổi |
| Mất replica/target | Expected inventory, `up`, `absent` và Service Discovery | Stddev có thể **giảm** khi một series mất |
| Số request trong 30 phút | `increase(counter[30m])` | Stddev không trả count |
| Cảnh báo một process có RSS trên 2 GiB | So ngưỡng `process_resident_memory_bytes > ...` | Ngưỡng tuyệt đối có thể cần hơn mức phân tán |

Trong nhiều dashboard, ba thông số **mean, stddev, count** cùng lúc sẽ hữu ích hơn mỗi stddev. Có thể bổ sung min/max, quantile và các biểu đồ series thô để thấy bản chất biến động.

## 17. Lỗi PromQL thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| `stddev(metric[5m])` báo lỗi kiểu dữ liệu | Aggregation `stddev` cần **instant vector**, còn `metric[5m]` là range vector | Dùng `stddev(metric)` hoặc `stddev_over_time(metric[5m])` theo câu hỏi |
| `stddev_over_time(metric)` báo lỗi kiểu dữ liệu | Hàm over_time cần **range vector** | Dùng `metric[5m]` hoặc subquery sau instant expression |
| Query trên Counter có stddev rất lớn | So Counter tích lũy khác thời gian uptime | Dùng `rate(counter[5m])` rồi so rate |
| `stddev by(job)(rate(counter[5m]))` cho kết quả lạ | Có nhiều series theo method/status/route trong một instance | `sum by(job,instance)` trước khi `stddev by(job)` |
| Stddev = 0 dù cụm nhiều replica | Chỉ còn một series, tất cả bằng nhau hoặc dữ liệu trùng lặp | Xem `count by(job)`, inventory, selector và labels |
| Stddev thấp dần khi pods chết | Series lỗi biến mất khỏi instant vector | Kiểm tra `up`, staleness, Service Discovery và expected replicas |
| `stdvar` khó diễn giải | Đơn vị là bình phương | Dùng `stddev` cùng đơn vị gốc hoặc giải thích variance |
| CV tăng vọt khi traffic thấp | Mean gần 0 | Đặt điều kiện mean tối thiểu và count tối thiểu |
| `stddev_over_time` che khoảng mất scrape | Hàm chỉ dùng samples có mặt | Xem `count_over_time` và `up`/missing data |
| NaN/Inf trong kết quả | Có non-finite samples hoặc phép chia 0 | Kiểm tra raw metric, mean, warnings |
| stddev trên native histogram cho rỗng | Aggregator không xử lý histogram sample | Chuyển sang float có ý nghĩa (ví dụ `histogram_count(rate(...))`) nếu mục tiêu là thông lượng |
| p95 latency và stddev p95 khác nhau | Hai khái niệm thống kê khác | Định nghĩa rõ p95 global hay độ phân tán p95 giữa instance |
| Hai dashboard có số khác nhau | Khác `by`/`without`, data source, query step, time range | So query đầy đủ và labels đang chọn |
| Dashboard chậm | Selector rất rộng, nhiều series/labels, nested subquery | Lọc sớm, group chính xác, tăng resolution và cân nhắc recording rule |

### 17.1. Thứ tự debug có ích

1. Truy vấn **metric gốc**, xác nhận giá trị, đơn vị và labels:

   ```promql
   process_resident_memory_bytes{job="api"}
   ```

2. Đếm số phần tử đang có:

   ```promql
   count by (job) (process_resident_memory_bytes{job="api"})
   ```

3. Xem mean, min/max:

   ```promql
   avg by (job) (process_resident_memory_bytes{job="api"})
   ```

   ```promql
   min by (job) (process_resident_memory_bytes{job="api"})
   ```

   ```promql
   max by (job) (process_resident_memory_bytes{job="api"})
   ```

4. Tính stddev/stdvar cùng `by(job)`, đối chiếu đơn vị và các series bất thường.
5. Nếu hỏi biến động thời gian, dùng `stddev_over_time(metric[30m])`; không đổi tên hàm nhưng giữ sai kiểu đầu vào.
6. Kiểm tra thang thời gian, scrape interval, thiếu samples, reset Counter, rollout, capacity và traffic weighting.
7. Quan sát warnings/annotations trên HTTP API hoặc Grafana Query Inspector nếu có native histogram/mixed types.

## 18. Bài thực hành 1 — tính tay và kiểm chứng với PromQL

### Phần A: bốn replica CPU

Sử dụng bốn giá trị giả lập ở mục 2: **0.20, 0.30, 0.30, 0.60 core**. Tự tính rồi kiểm tra:

| Đại lượng | Kết quả |
|---|---:|
| Số phần tử | 4 |
| Mean | 0.35 core |
| Population variance | 0.0225 core² |
| Population stddev | 0.15 core |
| Minimum / Maximum | 0.20 / 0.60 core |
| CV | \(0.15/0.35\approx0.4286\) hay khoảng 42.86% |

Nếu có Prometheus Server cho phép query, bạn có thể tạo một biểu thức **thuần PromQL**, không cần thêm exporter hoặc ghi dữ liệu:

```promql
# Dữ liệu mẫu instant vector nhân tạo từ vector(1);
# mỗi nhánh có một nhãn replica riêng.
label_replace(vector(0.2), "replica", "a", "__name__", ".*")
or
label_replace(vector(0.3), "replica", "b", "__name__", ".*")
or
label_replace(vector(0.3), "replica", "c", "__name__", ".*")
or
label_replace(vector(0.6), "replica", "d", "__name__", ".*")
```

**Cảnh báo tương thích:** `vector()` tạo sample không có `__name__`; `label_replace` với regex `".*"` vẫn khớp chuỗi rỗng và gắn nhãn `replica`. Nhưng một số version/tooling xử lý nhãn đặc biệt `__name__` khác nhau; để lab ổn định hơn có thể dùng bốn Gauge có sẵn hoặc ghi trực tiếp số liệu trên giấy. Không áp dụng label_replace giả lập này vào recording rules production.

Bọc biểu thức trên trong `stddev(...)` và `stdvar(...)` để đối chiếu 0.15 và 0.0225. Nếu kết quả khác, kiểm tra những nhánh nào được đưa vào instant vector và liệu tất cả có nhãn `replica` khác nhau.

### Phần B: kiểm tra grouping

Trên hệ thống thật:

```promql
stddev by (job, environment) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

So với:

```promql
stddev without (instance) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

Nếu nhãn ngoài `job`/`environment`/`instance` có mặt, ghi lại vì sao kết quả của hai query khác nhau; kiểm tra `count` từng nhóm để tránh suy luận từ nhóm một phần tử.

## 19. Bài thực hành 2 — phân tải theo replica và theo thời gian

### Phần A: tạo một rate per instance

1. Chọn Counter thật có nhiều labels, ví dụ `http_requests_total` hoặc một metric request count tương đương.
2. Chạy `rate(metric[5m])`, kiểm tra mỗi instance có bao nhiêu series do nhãn `method`/`status`.
3. Tổng hợp:

   ```promql
   sum by (job, instance) (
     rate(http_requests_total{job="api"}[5m])
   )
   ```

4. Tính `avg by(job)`, `stddev by(job)`, `stdvar by(job)` và `count by(job)` trên biểu thức đã tổng hợp.
5. Xác minh output của `stddev` có đơn vị request/s còn `stdvar` có đơn vị (request/s)².

### Phần B: đo biến động rate theo thời gian

```promql
stddev_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

So với stddev **giữa các instance**:

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Ghi rõ: expression thứ nhất đo dao động của **tổng traffic theo thời gian**; expression thứ hai đo **chênh lệch traffic giữa các instance ở cùng thời điểm**. Nếu instance có traffic tăng đều theo giờ nhưng hai instance luôn cân bằng, kết quả của chúng có thể rất khác.

### Phần C: quan sát hệ số biến thiên

1. Tính CV theo job từ mục 11.
2. Tạo một Grafana panel cho `avg`, một panel cho `stddev`, một panel CV và một panel `count`; ghi rõ đơn vị.
3. Quan sát thời gian rollout/scale up/down hoặc khi traffic tăng cao. Mọi thay đổi stddev phải được đặt cạnh thay đổi số replicas.
4. Đối chiếu với `min`/`max` và top instances; tự trả lời khi nào stddev cao là expected và khi nào đáng điều tra.

### Câu hỏi tự đánh giá

1. **`stddev` có dùng công thức sample chia \(N-1\) không?** Không, dùng population formula chia \(N\).
2. **Dữ liệu có đơn vị bytes thì `stdvar` trả đơn vị gì?** Bytes².
3. **`stddev by(job)(metric)` đo theo thời gian hay giữa series?** Giữa series tại một thời điểm đánh giá, theo từng job.
4. **`stddev_over_time(metric[1h])` đo điều gì?** Độ phân tán các samples float của mỗi series trong một giờ.
5. **`stddev by(job)(http_requests_total)` có đo imbalance request/s đúng không?** Không; phải `rate` Counter, và thường aggregate thành một rate per instance trước.
6. **Nhóm chỉ có một series và stddev=0 có nghĩa tải rất đều?** Không, chỉ có một quan sát.
7. **Một target biến mất có thể khiến stddev giảm không?** Có; vì group chỉ còn các series hiện diện.
8. **Stddev giữa các p95 theo instance có phải p95 global không?** Không.
9. **Stddev trực tiếp trên native histogram sample có cho variance của latency không?** Không; aggregator chỉ xử lý float.
10. **CV cao khi mean gần 0 có đáng tin không?** Thường không; cần đặt cổng mean/traffic và đánh giá nghiệp vụ.

## 20. Checklist đưa phân tích vào production

| Kiểm tra | Tiêu chí đạt |
|---|---|
| Câu hỏi thống kê | Xác định rõ phân tán **giữa các series** hay **theo thời gian** |
| Nhóm so sánh | `by(job,environment)`/`without(...)` phản ánh đúng ownership, không trộn staging |
| Tập quan sát | Một phần tử là process, instance, pod, queue hay request đã được xác định |
| Kiểu metric | Counter đã `rate` trước; Gauge dùng giá trị hiện tại hoặc range đúng ý nghĩa |
| Units | Stddev cùng đơn vị với nguồn, variance có đơn vị bình phương |
| Sampling | Biết population formula và trọng số bằng nhau giữa các series/samples |
| Cardinality | Giữ label selectors cụ thể, aggregate bớt method/status trước khi so instance |
| Replica count | Xem `count` và expected inventory, tránh kết luận từ một phần tử |
| Missing data | Kiểm tra `up`, staleness, scrape gaps và target relabeling |
| Mean gần 0 | CV được bảo vệ khỏi chia cho 0 và traffic quá thấp |
| Histogram | Không áp `stddev` trực tiếp lên native histogram hay classic bucket counts để suy ra latency SD |
| Alerting | Ngưỡng hiệu chỉnh theo baseline, có thời gian `for` và runbook |
| Grafana | Đặt nhãn trục và đơn vị đúng, so mean/stddev/count cùng khoảng |
| Hiệu năng | Subquery resolution/cửa sổ vừa đủ, recording rule cho tính toán lặp lại |
| Kiểm chứng | Thử dữ liệu minh họa và thực tế, đọc API warnings/annotations |

## 21. Tài liệu tham khảo chính thức

- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): cú pháp `stddev`, `stdvar`, `by`, `without`, population standard deviation/variance và hành vi native histogram.
- [Prometheus — Query functions / over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/#_aggregation_over_time): `stddev_over_time`, `stdvar_over_time`, cách các samples được cân trọng số trong range và histogram handling.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector/range vector, staleness, lookback và subquery `[range:resolution]`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `histogram_count()`, `histogram_quantile()`, `deriv()`.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): lý do phải aggregate buckets đúng cách khi tính quantile của latency.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): ghi sẵn biểu thức nặng, cấu trúc rule groups và output labels.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): viết cảnh báo `expr`, `for`, labels và annotations.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): kiểm tra instant queries, warnings/annotations, status của query.

**Ghi nhớ:** `stddev/stdvar` trả lời **“các series hiện có khác nhau bao nhiêu tại thời điểm này?”**; `stddev_over_time/stdvar_over_time` trả lời **“một series biến động bao nhiêu trong cửa sổ lịch sử?”**. Chọn đúng đơn vị quan sát, dùng **population formula**, `rate` trước khi so Counter, tính count/mean cùng stddev, và không nhầm phân tán giữa replicas với phân phối độ trễ của từng request. Một giá trị stddev thấp chỉ hữu ích khi bạn đã xác minh **đủ đối tượng cần quan sát**.
