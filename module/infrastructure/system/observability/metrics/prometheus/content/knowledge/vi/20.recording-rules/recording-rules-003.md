# Quy ước tên chuỗi kết quả và giữ nhãn cần cho truy vấn phía sau

## Mục tiêu bài học

**Recording rule** là một phép tính PromQL được Prometheus đánh giá định kỳ và **lưu kết quả thành một hoặc nhiều time series mới**. Nó giúp dashboard Grafana, alerting rules và các truy vấn thường xuyên không phải tính lại toàn bộ biểu thức tốn kém mỗi lần chạy.

Nhưng recording rule có thể trở thành nguồn lỗi khó phát hiện nếu:

- Tên metric kết quả không nói rõ đã tổng hợp ở mức nào, đơn vị gì, tính trên cửa sổ bao lâu.
- Biểu thức `sum by(...)` vô tình bỏ `cluster`, `job`, `namespace` hoặc `instance` mà truy vấn phía sau cần.
- Rule được đặt tên “job-level” nhưng kết quả vẫn chứa nhiều chiều `route`, `method` hoặc `replica`.
- Hai nguồn độc lập ghi **cùng metric name và cùng tập nhãn**, gây collision hoặc dữ liệu trùng.
- Một alert hoặc phép vector matching dựa trên nhãn đã bị loại nên trả kết quả sai, rỗng hoặc lỗi cardinality.

Vì vậy, khi thiết kế recording rules phải làm **hai việc đồng thời**: **đặt tên chuỗi kết quả đúng nghĩa**, và **giữ chính xác các nhãn cần dùng về sau**.

Bài thuộc chương **Quy tắc ghi** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung liên kết vận hành Prometheus từ scrape, discovery/relabeling, thiết kế nhãn và PromQL đến recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality.

Sau bài học, bạn có thể:

1. Áp dụng quy ước `level:metric:operations` của Prometheus, biết cách dùng `_total`, `rate5m`, `mean5m` và `ratio_rate5m` hợp lý.
2. Giải thích metric `record` được tạo từ kết quả `expr` và bộ nhãn của output đến từ đâu.
3. Phân biệt chính xác `sum by(...)` và `sum without(...)` trong việc **giữ/bỏ các chiều nhãn**.
4. Chọn mức tổng hợp theo **những truy vấn phía sau**: dashboard, alert theo service, theo instance, theo cluster và joins metadata.
5. Viết recording rules nhiều cấp, tính `rate` **trước `sum`**, và tính ratio bằng cách cộng tử/mẫu riêng.
6. Ngăn collision, duplicate series và nhãn ghi đè gây nhầm khi rule group hoặc rule-level `labels` được áp dụng.
7. Kiểm tra cấu hình bằng `promtool check rules`, API/PromQL, số series và nhãn trước–sau.

## 1. Tại sao tên và nhãn phải được thiết kế cùng nhau?

Hãy bắt đầu với Counter:

```text
http_requests_total{
  cluster="prod-a",
  environment="production",
  job="checkout",
  instance="10.0.1.11:8080",
  method="GET",
  status="200",
  route="/orders/{id}"
} 8200
```

Giả sử có nhiều `instance`, `method`, `status` và `route`. Một rule:

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

chỉ giữ **nhãn `job`**. Kết quả có thể là:

```text
{job="checkout"} 125
```

Nếu Prometheus đang lưu **hai cluster** với cùng `job="checkout"`, chúng đã bị **cộng chung**. Một dashboard muốn tách `cluster="prod-a"` và `cluster="prod-b"` **không thể khôi phục** chiều cluster từ kết quả này.

Một rule khác:

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

trả:

```text
{cluster="prod-a",environment="production",job="checkout"} 70
{cluster="prod-b",environment="production",job="checkout"} 55
```

Điều này cho phép truy vấn hoặc alert theo cluster về sau. **Tên chuỗi kết quả** cũng phải cho biết đây là **request rate cấp job trong phạm vi mỗi cluster/environment**, chứ không phải Counter nguyên thủy.

> **Nguyên tắc:** Tên metric cho người đọc biết “đây là đại lượng gì và đã xử lý ra sao”; nhãn giữ lại cho engine biết “đại lượng này thuộc thực thể và phạm vi nào”. Mất một trong hai có thể khiến kết quả đúng cú pháp nhưng sai nghĩa.

## 2. Recording rule ghi gì vào TSDB?

### 2.1. Vòng đời một rule

```mermaid
flowchart LR
    A["Exporter: http_requests_total"] --> B["Scrape và TSDB raw metrics"]
    B --> C["Rule group đánh giá expr theo interval"]
    C --> D["Kết quả instant vector"]
    D --> E["Đặt __name__ theo record, áp labels group/rule"]
    E --> F[("TSDB: recorded series")]
    F --> G["Dashboard Grafana"]
    F --> H["Alerting rules"]
    F --> I["Vector matching / aggregate tiếp"]
```

Mỗi **lần đánh giá**, Prometheus thực thi `expr` ở thời điểm đánh giá của rule group. Những phần tử trong kết quả tạo thành các samples được lưu lại dưới tên metric mà trường `record` khai báo.

**Ví dụ cấu trúc YAML:**

```yaml
groups:
  - name: api-request-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_requests_total{job="checkout"}[5m])
          )
```

Kết quả có thể được truy vấn bằng:

```promql
job:http_requests:rate5m{
  cluster="prod-a",
  environment="production",
  job="checkout"
}
```

Nếu giá trị trả về là `70`, đơn vị là **requests/giây**, không phải tổng 70 request trong năm phút. `rate(...[5m])` sử dụng cửa sổ 5 phút, còn rule group `interval: 1m` chỉ quyết định **mỗi phút có một sample recorded mới** nếu lần đánh giá thành công và dữ liệu có mặt.

### 2.2. Những thành phần điều khiển kết quả

| Thành phần | Vai trò | Tác động lên series đã ghi |
|---|---|---|
| `record` | Tên metric mới | Gán metric name cho **mọi phần tử output** của rule |
| `expr` | Biểu thức PromQL | Quyết định giá trị, số phần tử và nhãn ban đầu |
| `groups[].interval` | Chu kỳ đánh giá | Khoảng cách danh nghĩa giữa các recorded samples |
| `groups[].labels` | Các nhãn bổ sung/ghi đè cấp nhóm | Áp dụng lên output trước khi lưu |
| `rules[].labels` | Các nhãn bổ sung/ghi đè cấp rule | Ưu tiên hơn group labels khi cùng key |
| `groups[].limit` | Giới hạn số series của một recording rule trong group | Nếu vượt ngưỡng, **toàn bộ series của rule** bị bỏ trong lần đánh giá đó, kèm lỗi |
| `query_offset` | Dời thời điểm rule truy vấn dữ liệu về quá khứ | Giúp xử lý nguồn có độ trễ ingest; không thay đổi cách gọi tên nhãn |

**Không nhầm** `record` với `alert`. Recording rule ghi series mới; alerting rule tạo trạng thái alert pending/firing và có các trường `for`, `annotations` riêng.

### 2.3. Một metric name có thể chứa nhiều series

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, job) (
      rate(http_requests_total[5m])
    )
```

Prometheus có thể ghi:

```text
job:http_requests:rate5m{cluster="prod-a",job="checkout"} 70
job:http_requests:rate5m{cluster="prod-a",job="billing"} 35
job:http_requests:rate5m{cluster="prod-b",job="checkout"} 55
```

Cùng tên `job:http_requests:rate5m` nhưng **khác bộ nhãn**, nên là ba series. Không phải tạo ba `record` names riêng như `job_checkout_prod_a_requests`. Việc chọn dimensional labels giúp truy vấn lọc, tổng hợp và tái sử dụng linh hoạt hơn.

## 3. Quy ước tên `level:metric:operations`

Hướng dẫn chính thức của Prometheus khuyến nghị:

```text
level:metric:operations
```

Đây là **quy ước khuyến nghị**, không phải tất cả recording rules đều buộc tuân theo bằng cú pháp. Dấu hai chấm `:` được **dành cho metric tạo bởi recording rules**, hạn chế dùng trong tên metric phát trực tiếp từ exporter.

### 3.1. `level`: mức tổng hợp và những chiều còn lại

`level` nói tới **mức dữ liệu output**, ví dụ:

| `level` | Dữ liệu biểu diễn | Những nhãn thường cần |
|---|---|---|
| `instance` | Mỗi instance riêng biệt | `cluster`, `job`, `instance` |
| `instance_route` | Mỗi route trên một instance | `cluster`, `job`, `instance`, `route` |
| `job` | Mỗi job/service trong từng phạm vi | `cluster`, `environment`, `job` |
| `namespace` | Mỗi namespace trong cluster | `cluster`, `namespace` |
| `cluster` | Mỗi cluster | `cluster`, có thể `environment` |

Tên level là **một lời hứa về mức phân giải**, không tự áp đặt label set. Nếu đặt:

```yaml
- record: job:http_requests:rate5m
  expr: |
    rate(http_requests_total[5m])
```

nhưng output vẫn có `instance`, `route`, `method`, `status`, thì **tên “job” gây hiểu nhầm**. Tốt hơn là tổng hợp đúng mức job hoặc đặt một tên level phản ánh chiều chưa được tổng hợp.

**Không thể suy ra label set duy nhất chỉ từ một từ như “job”** trong hạ tầng nhiều cluster/tenant. Tên `job:...` thường hiểu là mỗi job **trong ngữ cảnh** của nhãn `cluster/environment/tenant` vẫn có; cần ghi rõ hợp đồng labels của rule.

### 3.2. `metric`: giữ nguồn gốc và đơn vị

Quy ước Prometheus khuyến nghị **giữ tên metric gốc**, trừ việc **bỏ hậu tố `_total` của Counter khi đã tính `rate()` hoặc `irate()`**:

```text
Raw Counter:     http_requests_total
Rate expression: rate(http_requests_total[5m])
Recorded name:   job:http_requests:rate5m
```

Điều này giúp phân biệt:

- `http_requests_total`: **Counter tích lũy** từ tiến trình.
- `job:http_requests:rate5m`: **Gauge-like precomputed rate**, đơn vị requests/s; không còn là Counter raw.

Với một metric có đơn vị:

```text
Raw Counter:      process_cpu_seconds_total
Rate result:      instance:process_cpu_seconds:rate5m
Đơn vị kết quả:   seconds/second ≈ cores CPU đang sử dụng
```

Vì `rate()` chuyển từ Counter sang tốc độ, giữ chữ `total` trong tên kết quả có thể khiến người dùng tưởng đó vẫn là Counter và **áp dụng `rate` thêm lần nữa**, gây sai nghĩa.

Không nên bỏ mọi hậu tố `_sum`/`_count` một cách mù quáng: đó có thể là những metric components cần thiết để tính mean hoặc histogram, hoặc một metric có nghĩa riêng. Quy ước tên cần phản ánh **đại lượng cuối cùng**, chứ không chỉ áp quy tắc thay chuỗi.

### 3.3. `operations`: những phép đã thực hiện, mới nhất trước

Các operations được ghi theo thứ tự **phép ngoài cùng/mới nhất trước**, theo hướng dẫn đặt tên Prometheus.

```text
job:http_requests:rate5m
job:request_latency_seconds:mean5m
job:request_failures_per_requests:ratio_rate5m
```

Diễn giải:

- `rate5m`: tính tốc độ theo cửa sổ năm phút.
- `mean5m`: trung bình một quan sát trên cửa sổ năm phút, thường từ tổng/đếm tương ứng.
- `ratio_rate5m`: tỷ lệ hai rate được tính trên cửa sổ năm phút.
- `_sum` có thể được lược trong tên chuỗi operations nếu phép cộng đã nằm trong logic tổng hợp và còn các operations khác, theo quy ước chính thức.

Ví dụ một rule `sum by (job) (rate(metric_total[5m]))` có phép tính ngoài cùng là `sum` và phép bên trong là `rate`, nhưng tên thông dụng có thể là `job:metric:rate5m` (không cần gắn `sum_rate5m` chỉ để kể lại phép tổng hợp). `level=job` đã cho biết mức aggregation.

### 3.4. Bảng tên tốt và dễ gây nhầm

| Tên | Nhận xét |
|---|---|
| `job:http_requests:rate5m` | Tốt cho **rate tổng theo job**, nếu labels phù hợp |
| `instance:http_requests:rate5m` | Tốt cho rate ở mức instance |
| `job:request_latency_seconds:mean5m` | Tốt cho mean latency (seconds), dựa trên sum/count |
| `job:request_failures_per_requests:ratio_rate5m` | Thể hiện ratio của lỗi trên tổng request |
| `requests_total_fast` | Không rõ level, cửa sổ, phép tính và đơn vị |
| `api_request_count` đặt cho `rate(...[5m])` | Sai nghĩa: rate/s không phải count tích lũy |
| `job:http_requests:rate5m` nhưng vẫn có `instance` | Tên level không phản ánh nhãn thực tế |
| `requests_per_minute` cho giá trị `rate(...[5m])` chưa nhân 60 | Sai đơn vị: `rate` trả **mỗi giây** |
| `http_requests_total` dùng làm tên recorded rate | Gây nhầm Counter nguyên thủy và chuỗi đã tính |

**Bất biến quan trọng:** tên metric recorded phải là **metric name hợp lệ** cho Prometheus; conventions có thể khác giữa tổ chức, nhưng cần nhất quán và không dùng tên có nghĩa sai.

## 4. Nhãn của chuỗi kết quả được giữ hoặc bị loại ở đâu?

Tập nhãn của recorded time series **không tự sao chép nguyên xi từ metric gốc**. Nó được quyết định bởi kết quả `expr`, sau đó có thể được bổ sung hoặc ghi đè bằng các trường `labels` của group/rule.

### 4.1. Nhãn khi chỉ tính `rate`

Giả sử input:

```text
http_requests_total{
  cluster="prod-a",job="checkout",instance="api-1",
  method="GET",status="200",route="/orders/{id}"
} 8000
```

Truy vấn:

```promql
rate(http_requests_total{job="checkout"}[5m])
```

trả **rate riêng cho mỗi label set**. Nó không tự bỏ `method`, `status` hay `route`. Kết quả vẫn phân biệt request rates theo những chiều đó.

Nếu recording rule:

```yaml
- record: instance_route_method_status:http_requests:rate5m
  expr: |
    rate(http_requests_total{job="checkout"}[5m])
```

thì metric name thay đổi, còn các nhãn ví dụ vẫn được giữ trên từng output series. Dạng tên này dài; thực tế chỉ nên giữ nhiều chiều nếu **downstream cần** hoặc một tên cấp như `instance_route:...` có hợp đồng labels cụ thể. Nếu muốn giảm số series recorded, cần tổng hợp có chủ đích.

### 4.2. `sum by(...)`: **chỉ giữ** các nhãn liệt kê

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

Nếu input chứa `cluster, environment, job, instance, method, status, route`, kết quả chỉ còn **`cluster` và `job`**. Các chiều khác bị **gộp**:

| Nhãn input | Có còn sau `sum by(cluster,job)`? | Giải thích |
|---|---|---|
| `cluster` | Có | Là khóa grouping |
| `job` | Có | Là khóa grouping |
| `environment` | **Không** | Không nằm trong `by` |
| `instance` | Không | Tổng hợp qua các instance |
| `method` | Không | Tổng hợp qua các method |
| `status` | Không | Tổng hợp qua các status |
| `route` | Không | Tổng hợp qua các route |

Trong hạ tầng có cả `staging` và `production` cùng job/cluster, bỏ `environment` thậm chí **cộng lẫn cả hai môi trường**; sau khi ghi chỉ còn một series, truy vấn sau đó không thể tách ngược ra.

Sửa:

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

**Khi nào nên dùng `by`?** Khi muốn một hợp đồng nhãn **chính xác và ổn định** (ví dụ mỗi `cluster,environment,job` là một series), không muốn một nhãn mới từ exporter vô tình làm tăng số series output.

### 4.3. `sum without(...)`: **bỏ** các nhãn liệt kê, giữ những nhãn còn lại

```promql
sum without (instance, method, status, route) (
  rate(http_requests_total[5m])
)
```

Với bộ nhãn ví dụ, kết quả giữ:

```text
cluster="prod-a",
environment="production",
job="checkout"
```

Các nhãn thông thường không liệt kê trong `without` (nếu có) cũng được giữ; **tên metric `__name__` không được giữ qua phép tổng hợp**, và trường `record` sẽ đặt tên metric mới khi lưu. Hướng dẫn recording rule chính thức của Prometheus **khuyến nghị dùng `without` khi tổng hợp** để tránh bỏ mất các nhãn bối cảnh quan trọng như `job` và hạn chế collision.

Tuy vậy, `without` chỉ an toàn nếu **biết đầy đủ chiều nhãn mong muốn loại**. Nếu exporter thêm nhãn mới `pod_uid` vào mọi series, `sum without(instance,method,status,route)` sẽ **giữ `pod_uid`** và có thể không còn một series duy nhất cho mỗi job.

Vì vậy có hai chiến lược hợp lệ:

- **Dùng `without` theo khuyến nghị Prometheus:** bảo tồn nhãn bối cảnh và các chiều chưa gộp; phù hợp khi muốn tránh vô ý gộp những môi trường khác nhau.
- **Dùng `by` với danh sách rõ ràng:** cố định hợp đồng labels cho chuỗi kết quả; phù hợp khi downstream cần **khóa join ổn định** và label schema đã được xác định.

Không dùng `without` hoặc `by` theo thói quen mà không kiểm tra **tập nhãn nguồn thực tế** và **downstream requirements**.

### 4.4. So sánh bằng cùng bộ input

Giả sử input có ba series:

```text
{cluster="prod-a",job="api",instance="a",route="/v1",status="200"} → 10/s
{cluster="prod-a",job="api",instance="a",route="/v1",status="500"} → 2/s
{cluster="prod-a",job="api",instance="b",route="/v2",status="200"} → 7/s
```

| Biểu thức | Các series đầu ra |
|---|---|
| `rate(metric[5m])` | 3 series riêng biệt |
| `sum by(cluster,job,instance)(rates)` | a = 12/s, b = 7/s |
| `sum by(cluster,job)(rates)` | 1 series: 19/s |
| `sum without(route,status)(rates)` | 2 series: a = 12/s, b = 7/s |
| `sum without(instance,route,status)(rates)` | 1 series: 19/s |

Ký hiệu `rates` trong bảng chỉ kết quả của `rate(metric[5m])`, **không phải metric có tên `rates` tồn tại sẵn**. Nếu muốn chạy trực tiếp trong PromQL, phải dùng biểu thức đầy đủ như:

```promql
sum without (instance, route, status) (
  rate(http_requests_total{cluster="prod-a",job="api"}[5m])
)
```

### 4.5. Tổng hợp không chỉ bỏ nhãn mà còn **thay đổi số học**

Hai series từ hai cluster khác nhau có thể cùng `instance="10.0.1.11:8080"`. Khi dùng `sum by(instance)` chúng có thể bị **cộng chung**, chứ không đơn thuần “bỏ nhãn cluster khỏi output”.

Ngược lại, nếu mục tiêu là so sánh **tỷ lệ** giữa các instance, `sum by(cluster,instance)` có thể cần thiết nhưng không phải với mọi loại metric:

- Counter: thường tính `rate` trên từng series **trước**, rồi cộng các rate.
- Gauge capacity: cộng nếu đại lượng cộng được (bytes khả dụng của **hai volume khác nhau** có thể cộng tùy mục tiêu; cùng volume bị scrape trùng thì không).
- Percent/ratio/quantile: không được cộng hoặc lấy trung bình tùy tiện nếu không có trọng số/ngữ nghĩa đúng.

Tên của recording rule không thể cứu một phép tổng hợp **sai công thức**.

## 5. Hợp đồng nhãn: thiết kế từ dashboard và alert ngược về rule

Trước khi ghi một metric, hãy xác định **truy vấn phía sau còn cần những chiều nào**. Tập nhãn output là một **giao diện dữ liệu** (*data contract*) giữa recording rule và các consumers.

### 5.1. Bảng yêu cầu nhãn theo use case

| Consumer | Cần làm gì? | Nhãn nên giữ ở metric recorded |
|---|---|---|
| Dashboard tổng request-rate mỗi service | Lọc cluster/env, so sánh job | `cluster`, `environment`, `job` |
| Dashboard so sánh instances | Top 5 instance trong từng job | `cluster`, `job`, `instance` |
| Alert request errors theo service | Alert mỗi job và phân vùng cluster | `cluster`, `environment`, `job` |
| Alert latency theo route | Phân biệt endpoint template | `cluster`, `job`, `route` |
| Join với metadata owner | Match theo khóa service/cluster | Các nhãn định danh **trùng ở cả hai phía**; thường `cluster`, `namespace`, `service` |
| Dashboard tổng toàn cluster | Tính tổng theo cluster sau đó | Có thể giữ `cluster`; không bắt buộc giữ `instance` |
| Multi-tenant query | Chặn trộn dữ liệu tenant | `tenant` hoặc nhãn phân vùng tương ứng, nếu có |

Không nhất thiết phải giữ **mọi nhãn trên mọi rule**. Nếu downstream chỉ cần cấp job, giữ route/method/status là tăng số series stored và tăng chi phí, trái mục đích tối ưu.

### 5.2. Một metric recorded không thể đáp ứng mọi cấp độ chi tiết

Giả sử hệ thống cần đồng thời:

1. Tổng requests/s **theo job**.
2. Requests/s **theo instance**.
3. Error rate **theo route/status**.

Không thể tạo **một** chuỗi cấp job đã bỏ `instance`, `route`, `status` rồi mong query sau “mở lại” những chiều đó. Cách hợp lý là tạo **những recording rules khác cấp độ**, mỗi cái có tên và label contract riêng:

```yaml
groups:
  - name: api-rate-levels
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, job, instance) (
            rate(http_requests_total{job="checkout"}[5m])
          )

      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            instance:http_requests:rate5m{job="checkout"}
          )
```

Ở đây **hai rules trong cùng group** được đánh giá tuần tự tại cùng mốc; rule thứ hai sử dụng series do rule thứ nhất đã ghi ở bước trước trong chu kỳ nếu không có lỗi. Cách chain này có thể tiết kiệm chi phí query nhưng cần hiểu rằng nếu rule upstream lỗi/thiếu dữ liệu, kết quả downstream cũng chịu ảnh hưởng.

**Lưu ý:** `instance:http_requests:rate5m` đã là **rate**, không phải Counter. Rule thứ hai được phép **sum những rate** từ các instance; không được dùng `rate(instance:http_requests:rate5m[5m])` như thể đó là Counter lần nữa.

### 5.3. Không dùng tên metric để mã hóa giá trị của label

Thay vì:

```text
checkout_prod_a_requests_rate5m
checkout_prod_b_requests_rate5m
billing_prod_a_requests_rate5m
```

nên giữ một metric được mô tả bằng labels:

```text
job:http_requests:rate5m{cluster="prod-a",job="checkout"}
job:http_requests:rate5m{cluster="prod-b",job="checkout"}
job:http_requests:rate5m{cluster="prod-a",job="billing"}
```

Nó giúp xây dashboard template theo `job`/`cluster`, grouping và alert rules nhất quán. Nếu số nhãn tăng không kiểm soát, giải pháp không phải nhét mọi tổ hợp vào metric name: cần sửa nhãn có cardinality cao ở instrumentation/relabeling.

### 5.4. Không bỏ nhãn dùng cho sự cô lập dữ liệu

Những nhãn như `tenant`, `environment` và `cluster` thường biểu thị **phạm vi**; bỏ chúng có thể gây tổng hợp sai giữa production/staging hoặc giữa khách hàng khác nhau. Nhưng việc giữ các nhãn trong recorded metric **không thay thế hệ thống phân quyền ở query layer**. Đây là thiết kế dữ liệu, không phải cơ chế kiểm soát truy cập bảo mật.

Ví dụ:

```promql
# Có nguy cơ cộng nhầm cùng job ở hai tenants.
sum by (job) (rate(http_requests_total[5m]))

# Giữ phân vùng tenant và cluster nếu có thực trong input.
sum by (tenant, cluster, job) (
  rate(http_requests_total[5m])
)
```

Nếu nguồn gốc **thiếu** nhãn `tenant`, viết `by(tenant)` không tự khôi phục định danh tenant: những series thiếu tenant vẫn có thể bị gộp với nhau. Cần sửa nguồn nhãn ở bước scrape/relabeling, không chỉ sửa PromQL.

## 6. Tạo recording rules cấp instance và job một cách có chủ đích

### 6.1. Rule cấp instance

```yaml
groups:
  - name: instance-throughput
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, environment, job, instance) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )
```

Nhãn output: `cluster`, `environment`, `job`, `instance`. Những chiều `status`, `method`, `route` đã được tổng hợp. Dùng cho:

```promql
# Top 5 instance hiện có request/s cao nhất.
topk(
  5,
  instance:http_requests:rate5m{
    cluster="prod-a",
    job="checkout"
  }
)

# Request/s mỗi instance theo cluster.
instance:http_requests:rate5m{cluster="prod-a"}
```

**Không** dùng rule này cho dashboard error rate theo `status` nếu nó đã bỏ `status`. Cần một chuỗi recorded riêng cho errors hoặc metric gốc để tính numerator.

### 6.2. Rule cấp job

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, environment, job) (
      rate(http_requests_total{
        job="checkout",
        environment="production"
      }[5m])
    )
```

Nhãn output: `cluster`, `environment`, `job`. Dùng cho:

```promql
job:http_requests:rate5m{
  cluster="prod-a",
  environment="production",
  job="checkout"
}
```

Nếu muốn cấp job **toàn bộ cluster**:

```promql
sum by (cluster) (
  job:http_requests:rate5m{environment="production"}
)
```

Các giá trị này đã là tốc độ requests/s, nên cộng rate theo job sẽ cho tổng tốc độ cluster. Tuy nhiên nếu nhiều jobs cùng scrape **cùng traffic stream** hoặc cùng request được đếm ở nhiều tầng, phép cộng có thể double count; phải xác nhận quan hệ instrumentation trước.

### 6.3. Khi nào nên `without`?

Nếu nguồn có:

```text
cluster, environment, job, instance, method, status, route
```

thì bản tương đương cấp job là:

```promql
sum without (instance, method, status, route) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Nó giữ `cluster,environment,job` **và bất kỳ nhãn nào khác chưa nằm trong `without`**. Đây là điểm khác biệt với `sum by(cluster,environment,job)`. Nếu nơi khác xuất thêm `service`, `namespace` hoặc `monitor`, hãy đánh giá xem chúng là chiều đáng giữ hay cần gộp; nếu không làm rõ thì recorded series có thể khác cấp độ so với tên.

## 7. Tính ratio: giữ cùng khóa nhãn của tử và mẫu

Một tỷ lệ lỗi HTTP được tính:

```text
error ratio = tốc độ request lỗi / tốc độ toàn bộ request
```

Để cho ra **một ratio mỗi job/cluster**, tử số và mẫu số phải được tổng hợp theo **cùng bộ nhãn**, với các phép đếm có chung định nghĩa workload.

### 7.1. Chuỗi rules có hợp đồng nhãn đồng nhất

```yaml
groups:
  - name: checkout-rates-and-ratio
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )

      - record: job:http_request_failures:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_requests_total{
              job="checkout",
              environment="production",
              status=~"5.."
            }[5m])
          )

      - record: job:http_request_failures_per_requests:ratio_rate5m
        expr: |
          (
            job:http_request_failures:rate5m
            or on (cluster, environment, job)
            0 * job:http_requests:rate5m
          )
          /
          on (cluster, environment, job)
          job:http_requests:rate5m
```

Ý nghĩa:

1. `job:http_requests:rate5m` giữ các nhãn `cluster,environment,job` và tính **tổng request/s**.
2. `job:http_request_failures:rate5m` giữ đúng những nhãn đó, nhưng chỉ chọn status 5xx để tính **lỗi/s**.
3. `or on(...) 0 * total` cung cấp **tử số 0** cho các job có total rate nhưng không có series lỗi trong cửa sổ; nếu không thêm bước này, các job chưa từng xuất 5xx có thể không có time series numerator.
4. Phép `/ on(...)` ghép theo cùng bộ nhãn; đầu ra là **ratio từ 0 đến 1** trong tình huống thông thường, nếu numerator là tập con đúng của denominator.

**Giới hạn cần kiểm tra:** nếu total rate bằng 0, phép chia có thể trả `NaN` hoặc giá trị không hữu hạn; không tự gán nó thành “0% lỗi” khi thực tế không có lưu lượng. Trong alert có thể lọc theo total rate lớn hơn một ngưỡng trước/sau phép chia theo yêu cầu.

`status=~"5.."` là regex khớp **toàn bộ label value** trong PromQL, phù hợp với những status code ba ký tự như `500`, `503`. Nếu exporter dùng nhãn `code` thay vì `status`, phải đổi selector tương ứng.

### 7.2. Vì sao không lấy trung bình các ratio theo instance?

Giả sử trong một cửa sổ:

| Instance | Request | Errors | Error ratio |
|---|---:|---:|---:|
| A | 10 | 1 | 10% |
| B | 990 | 10 | ≈1,01% |

Trung bình hai tỷ lệ đơn giản:

```text
(10% + 1,01%) / 2 ≈ 5,51%
```

Nhưng tỷ lệ lỗi thực của **toàn job** là:

```text
(1 + 10) / (10 + 990) = 11/1000 = 1,1%
```

Vì vậy **không** sử dụng:

```promql
# Sai mục tiêu: trung bình các ratio instance không được cân theo request volume.
avg by (cluster, job) (
  instance:http_request_failures_per_requests:ratio_rate5m
)
```

khi cần ratio cấp job. Hãy **cộng tử số riêng**, **cộng mẫu số riêng**, sau đó chia. Quy tắc này đặc biệt quan trọng khi sử dụng recorded metrics đã được giảm nhãn.

### 7.3. Tên ratio thể hiện cả hai vế

Theo quy ước Prometheus, tên ratio nên thể hiện **`numerator_per_denominator`** và operation `ratio`:

```text
job:http_request_failures_per_requests:ratio_rate5m
```

Tên `job:failure_rate:mean5m` dễ gây nhầm: “rate” có thể hiểu lỗi/s chứ không phải tỷ lệ errors/requests; “mean5m” gợi ý trung bình của những điểm đã đo. Một tên rõ ràng giảm nhầm lẫn khi rule được dùng trong nhiều dashboard và alert.

## 8. Mean latency: giữ đúng số quan sát và đơn vị

Histogram cổ điển có `_sum` và `_count`, đều là Counter nếu quan sát không âm và instrumentation tương ứng. Mean latency từ chúng được tính bằng **tổng duration rate / count rate**, không phải trung bình các instance means.

### 8.1. Ghi riêng sum rate và count rate

```yaml
groups:
  - name: checkout-mean-latency
    interval: 1m
    rules:
      - record: job:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_request_duration_seconds_sum{
              job="checkout"
            }[5m])
          )

      - record: job:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (cluster, environment, job) (
            rate(http_request_duration_seconds_count{
              job="checkout"
            }[5m])
          )

      - record: job:http_request_duration_seconds:mean5m
        expr: |
          job:http_request_duration_seconds_sum:rate5m
          /
          on (cluster, environment, job)
          job:http_request_duration_seconds_count:rate5m
```

Hai metric trung gian cùng có `cluster,environment,job` nên vector matching đúng nếu mỗi bộ nhãn chỉ có một series mỗi vế. Metric cuối:

```text
job:http_request_duration_seconds:mean5m{cluster="prod-a",job="checkout",...} 0.18
```

được hiểu là **mean latency ≈ 0,18 giây = 180 ms**.

**Lưu ý:** `_sum` trong histogram chỉ hoạt động như Counter khi giá trị quan sát không âm (latency seconds thường không âm). Với histogram chứa observations âm, tổng có thể giảm và `rate(_sum)` không còn cùng ngữ nghĩa Counter; cần xem instrumentation cụ thể.

### 8.2. Native histogram: giữ output labels sau `sum`

Nếu `http_request_duration_seconds` là **native counter histogram**:

```promql
histogram_avg(
  sum by (cluster, environment, job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

trả **float mean** cho mỗi bộ `(cluster,environment,job)`. Một recording rule thích hợp:

```yaml
- record: job:http_request_duration_seconds:mean5m
  expr: |
    histogram_avg(
      sum by (cluster, environment, job) (
        rate(http_request_duration_seconds[5m])
      )
    )
```

**Không** ghi cả rule classic và rule native **đồng thời cùng tên và cùng label set** nếu chúng biểu diễn cùng dữ liệu và cùng timestamp, vì có thể tạo **xung đột output** hoặc đo đếm trùng. Chọn pipeline phù hợp hoặc tách phạm vi metric/nhãn/record name có chủ đích trong giai đoạn migration.

### 8.3. Truy vấn phía sau về p95 khác mean

Mean là một **float** và không giữ thông tin phân phối. Từ `job:http_request_duration_seconds:mean5m`, không thể suy ra **p95** thật.

Nếu muốn p95 từ classic histogram, recording rule cần giữ **`le`** của bucket trong series trung gian:

```yaml
- record: job:http_request_duration_seconds_bucket:rate5m
  expr: |
    sum by (cluster, environment, job, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
```

Sau đó:

```promql
histogram_quantile(
  0.95,
  job:http_request_duration_seconds_bucket:rate5m
)
```

Nếu rule đã `sum by(cluster,environment,job)` **bỏ nhãn `le`**, classic bucket distribution không thể được khôi phục chỉ từ một số float recorded. Đây là ví dụ điển hình của việc **một nhãn kỹ thuật cũng có thể là nhãn bắt buộc cho truy vấn phía sau**.

Đối với native histogram, buckets nằm trong **sample histogram**, không phải nhãn `le`; có thể recording `sum by(cluster,environment,job)(rate(native_histogram[5m]))` dưới dạng histogram nếu Prometheus phiên bản đang dùng hỗ trợ, rồi `histogram_quantile` trên sample histogram đó.

## 9. Giữ nhãn để ghép vector với metadata

Một use case phổ biến: recorded request rate theo `service` cần kết hợp `service_owner_info` để hiển thị `team` của dịch vụ.

### 9.1. Cần chung một khóa định danh thật

Giả sử rate metric:

```text
service:http_requests:rate5m{
  cluster="prod-a",namespace="orders",service="checkout"
} 90
```

Metadata:

```text
service_owner_info{
  cluster="prod-a",namespace="orders",service="checkout",team="payments"
} 1
```

Truy vấn bổ sung nhãn:

```promql
service:http_requests:rate5m
  * on (cluster, namespace, service) group_left(team)
service_owner_info
```

Vế phải phải **duy nhất theo `(cluster,namespace,service)`**. `group_left(team)` lấy nhãn `team` từ phía metadata được coi là “one”, trong khi vế trái giữ các nhãn xác định serie rate.

### 9.2. Sai lầm: recording rule đã làm mất `namespace`

Nếu rule upstream là:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (cluster, service) (
      rate(http_requests_total[5m])
    )
```

thì khi gọi:

```promql
service:http_requests:rate5m
  * on (cluster, namespace, service) group_left(team)
service_owner_info
```

vế trái **không có `namespace`**, không thể match đúng với metadata của các namespace. Nếu hai namespace có cùng `service="checkout"`, chúng đã **bị cộng chung** trong recording rule; không thể “đem namespace quay lại” sau khi ghi.

Thiết kế đúng:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (cluster, namespace, service) (
      rate(http_requests_total[5m])
    )
```

**Điều kiện:** labels `cluster`, `namespace` và `service` phải thật sự có ở metrics raw; nếu không, chỉ định `by(namespace)` không tạo được phân vùng namespace chính xác.

### 9.3. Sai lầm khác: metadata không unique dù rule giữ đủ nhãn

```text
service_owner_info{cluster="prod-a",namespace="orders",service="checkout",team="payments",source="primary"} 1
service_owner_info{cluster="prod-a",namespace="orders",service="checkout",team="platform",source="legacy"} 1
```

Với `group_left`, hai series phía metadata có cùng khóa `(cluster,namespace,service)` → lỗi **many-to-many / duplicate match group**. Sửa bằng cách xác định nguồn owner đúng, ví dụ `source="primary"` nếu hệ thống xác nhận đó là source chuẩn, rồi kiểm tra:

```promql
count by (cluster, namespace, service) (
  service_owner_info{source="primary"}
) > 1
```

**Kết luận:** giữ đủ nhãn ở recorded metric là **điều kiện cần**, không đảm bảo input metadata phía kia đã unique.

### 9.4. Nếu cần join ở nhiều cấp, có thể cần nhiều rule

Ví dụ dashboard theo `namespace,service`, nhưng alert tổng theo `cluster,job`. Dùng **hai metric recorded riêng có hợp đồng labels khác nhau** thay vì một metric làm mất nhãn:

```promql
# Cấp service:
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)

# Cấp job:
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

Các metric mới cần **tên level khác nhau**, cùng conventions và tài liệu về nguồn metrics/units. Không dùng cùng `record` name cho hai aggregation levels chỉ dựa vào hy vọng nhãn sẽ “tự phân biệt”.

## 10. `labels` của rule và group: bổ sung, ghi đè, và các rủi ro

Trong file rule, Prometheus cho phép khai báo các labels ở **cấp group** và **cấp rule** để bổ sung hoặc ghi đè trước khi lưu kết quả:

```yaml
groups:
  - name: checkout-production
    interval: 1m
    labels:
      environment: production
      source: recording_rule
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )
        labels:
          source: recording_rule_checkout
```

Trong ví dụ:

1. `expr` tạo ra các series có nhãn `cluster` và `job`.
2. Cấp group thêm `environment="production"` và `source="recording_rule"`.
3. Cấp rule ghi đè `source` thành `recording_rule_checkout`.
4. `record` đặt metric name `job:http_requests:rate5m` cho output.

**Quy tắc ưu tiên:** nếu cùng một label key tồn tại cả cấp group và rule, **cấp rule thắng**. Khi label cũng tồn tại từ kết quả `expr`, các nhãn cấu hình có thể **ghi đè** giá trị nguồn.

### 10.1. Gắn nhãn môi trường có thể hợp lệ, nhưng không tạo phân vùng đã mất

Nếu `expr` chỉ đọc production:

```promql
sum by (cluster, job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

thì gắn `environment: production` ở rule/group có thể là cách ghi rõ phạm vi của output. Nhưng nếu `expr` **đã trộn production và staging**:

```promql
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

thì thêm:

```yaml
labels:
  environment: production
```

**không sửa được công thức sai**. Chuỗi mới vẫn là **tổng cả hai môi trường**, nhưng bị gắn nhãn production, dẫn đến dashboard và alert đưa ra kết luận sai.

### 10.2. Ghi đè một nhãn dùng làm khóa có thể tạo collision

Giả sử `expr` tạo hai series:

```text
{cluster="prod-a",job="checkout"} 70
{cluster="prod-b",job="checkout"} 55
```

Nếu cấu hình:

```yaml
labels:
  cluster: prod-a
```

thì cả hai output có thể trở thành **cùng tên metric và cùng label set**:

```text
job:http_requests:rate5m{cluster="prod-a",job="checkout"} ...
job:http_requests:rate5m{cluster="prod-a",job="checkout"} ...
```

Đây là **collision**. Prometheus có thể báo lỗi đánh giá hoặc lỗi append liên quan duplicate labelsets/samples; tuyệt đối không dùng `labels` để ép nhiều series khác nhau vào cùng một danh tính rồi hy vọng engine tự cộng chúng.

Muốn tổng hợp qua cluster, hãy thay đổi **`expr`** thành tổng hợp đúng và đặt tên level tương ứng; đừng ghi đè `cluster` của nhiều series thành cùng một giá trị.

### 10.3. Label `team` không phải nhãn cố định chung cho mọi service

Một rule cấp job gắn:

```yaml
labels:
  team: payments
```

chỉ đúng nếu **mọi series mà rule tạo ra** thực sự thuộc team payments. Nếu output chứa `checkout`, `billing`, `shipping` với owners khác nhau, gắn một `team` cố định làm sai metadata.

Khi cần owner biến đổi theo service, hãy join với metadata có khóa duy nhất bằng PromQL ở `expr` **nếu** data model đủ rõ, hoặc giữ `cluster,namespace,service` để query downstream join đúng sau này.

**Recording rule labels là dữ liệu cấu hình tĩnh**, không phải nơi tự chạy các phép truy vấn metadata hoặc alert annotation templates như `{{ $labels.team }}`. Tránh giả định chúng tự sinh giá trị động theo từng phần tử output.

### 10.4. External labels không thay thế nhãn lưu trong TSDB local

Các `external_labels` của Prometheus thường phục vụ nhận diện server/cluster khi giao tiếp với hệ thống ngoài như remote write/federation. Không nên dựa vào chúng như cách bảo đảm mọi series đã lưu trong **local TSDB** đều mang `cluster` để phân nhóm trong local PromQL.

Nếu recording rule cần phân biệt cluster **ngay trên Prometheus local**, phải kiểm tra cluster label tồn tại ở input metrics, trong cấu hình target labels/relabeling hoặc được áp đúng phạm vi ở rule; không suy đoán rằng external labels sẽ luôn hiện như một nhãn query bình thường ở mọi tầng.

## 11. Nhãn kết quả và chi phí cardinality

Một mục tiêu của recording rules là **giảm chi phí các truy vấn lặp lại**, nhưng chính recording rules cũng tạo **time series mới được ghi vào TSDB**. Số series này phụ thuộc số **tổ hợp nhãn còn lại sau `expr` và labels bổ sung**.

### 11.1. Ước lượng số series theo dimensions

Giả sử:

| Dimension | Số giá trị ví dụ |
|---|---:|
| `cluster` | 3 |
| `job` | 20 |
| `instance` mỗi job | 10 |
| `method` | 5 |
| `status` | 6 |
| `route` | 100 |

Nếu mọi tổ hợp đều tồn tại, số series raw có thể lên đến:

```text
3 × 20 × 10 × 5 × 6 × 100 = 1.800.000 series
```

Đây là **giới hạn nhân giả định**, không phải cam kết mọi hệ thống có đúng số đó. Nếu recording rule chỉ giữ `cluster,job`:

```text
3 × 20 = 60 series
```

Nếu giữ `cluster,job,instance`:

```text
3 × 20 × 10 = 600 series
```

Vậy giảm các chiều chỉ cần cho query sau có thể giảm mạnh số series recorded, tốc độ ghi và khối lượng query. Tuy nhiên rule vẫn phải **đọc dữ liệu raw đầu vào** để tính toán; việc tạo 60 series output không biến bài toán đọc 1,8 triệu series thành chi phí bằng không.

### 11.2. Cardinality của nhãn mới có thể nổ bất ngờ

Nếu exporter bỗng thêm nhãn `request_id` có một giá trị cho mỗi request, rồi rule dùng:

```promql
sum without (instance, route, method, status) (
  rate(http_requests_total[5m])
)
```

`request_id` **không bị loại**, nên rule vẫn có nhiều series riêng biệt. Đây là lý do `without` cần đi cùng kiểm soát schema và xem xét những labels mới.

Trong nhiều hệ thống, `by(cluster,environment,job)` giúp giữ output schema cố định hơn. Ngược lại, nếu bạn quên `tenant` trong `by`, sẽ gộp dữ liệu tenant khác nhau. **Không có cú pháp nào thay thế việc hiểu data model**.

### 11.3. Quan sát số series input và output bằng PromQL

```promql
# Số raw series đang hiện diện cho job.
count(http_requests_total{job="checkout"})

# Số series có mặt trong instant vector rate.
count(rate(http_requests_total{job="checkout"}[5m]))

# Số series tạo thành sau tổng hợp cấp job theo cluster.
count(
  sum by (cluster, job) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)

# Số recorded series hiện có.
count(job:http_requests:rate5m{job="checkout"})
```

Đối chiếu **số series và nhãn** đầu vào/đầu ra tại cùng thời điểm. Kết quả bằng 0 hoặc vector rỗng phải được phân biệt: một scalar count hoặc một instant vector có series ở đâu đó không phải cùng nghĩa.

### 11.4. Rule group `limit` không phải cách tối ưu data model

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    limit: 5000
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, job, instance) (
            rate(http_requests_total[5m])
          )
```

`limit` giới hạn **số series một recording rule được phép tạo ra trong một lần đánh giá**. Nếu vượt limit, Prometheus **loại toàn bộ series được tạo bởi rule đó trong lần đánh giá**, báo lỗi; nó **không** tự chọn 5.000 series “quan trọng nhất”. Không đặt `limit` thấp rồi kỳ vọng rule tự chạy chậm lại nhưng vẫn xuất một phần dữ liệu.

`limit` là **rào chắn** để phát hiện bùng nổ output; tối ưu đúng vẫn là chọn labels, giới hạn selector và cấu trúc rule hợp lý.

## 12. Thứ tự tính toán, sample timestamps và tính sẵn có

### 12.1. Rule group interval và query window khác nhau

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
rule_files:
  - /etc/prometheus/rules/*.yml
```

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total[5m])
          )
```

Giả sử target scrape mỗi 15 giây, rule group evaluate mỗi một phút:

- **15 giây**: chu kỳ scrape raw Counter.
- **5 phút**: chiều dài cửa sổ raw samples được `rate` xem xét.
- **1 phút**: khoảng cách danh nghĩa giữa các **recorded samples** mới.
- **`step` của Grafana**: độ phân giải query mà dashboard yêu cầu; không nhất thiết bằng 1 phút.

Nếu dashboard hỏi recorded metric với `step=10s`, engine có thể chọn lại cùng sample recorded gần nhất tại nhiều evaluation timestamps; nó không tự chạy lại rule cứ 10 giây.

### 12.2. Hai quy tắc trong cùng group được đánh giá tuần tự

```yaml
groups:
  - name: staged-rates
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (cluster, job, instance) (
            rate(http_requests_total[5m])
          )

      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            instance:http_requests:rate5m
          )
```

Prometheus đánh giá các rules **theo thứ tự trong cùng group tại cùng một evaluation time**. Quy tắc thứ hai dùng kết quả do quy tắc thứ nhất ghi. Điều này giúp giảm việc thực thi lại `rate` trên raw Counter cho một số chains.

**Không** giả định hai rule groups khác nhau sẽ được đánh giá theo một thứ tự phụ thuộc cụ thể chỉ vì chúng được viết trước trong file. Nếu downstream cần dữ liệu upstream cùng chu kỳ, đặt cùng group có thứ tự rõ ràng hoặc thiết kế tần suất/offset độc lập để tránh race.

### 12.3. Khi nguồn trễ, rule có thể thiếu sample mới

Nếu remote write receiver hoặc pipeline metrics có độ trễ ingest, một rule chạy “ngay bây giờ” có thể thiếu raw samples mới nhất. Rule group hỗ trợ `query_offset` trong phiên bản Prometheus có tính năng này:

```yaml
groups:
  - name: delayed-ingest-rates
    interval: 1m
    query_offset: 2m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total[5m])
          )
```

`query_offset` khiến group đánh giá dữ liệu ở một mốc **trễ hơn thực tại** để tăng khả năng sample đã đến đầy đủ. Giá trị offset phải chọn theo **độ trễ ingest thật**, không đặt ngẫu nhiên; nó làm thay đổi thời điểm dữ liệu mà rule nhìn thấy.

### 12.4. Rule missed evaluation không phải là 0

Nếu rule group không hoàn tất trước lịch evaluate tiếp theo, lần đánh giá kế có thể **bị bỏ qua**. Khi đó chuỗi recorded có khoảng trống trên đồ thị. Prometheus có metric như `rule_group_iterations_missed_total` để theo dõi missed group iterations; cần dùng selector/labels đúng với version đang chạy.

Không tự điền `0` rồi coi “request rate rơi về 0” khi recording rule **không được đánh giá**. Phải phân biệt **thiếu recorded sample**, **Counter raw không có dữ liệu**, và **request rate thực sự bằng 0**.

### 12.5. Recording rules không sửa được Counter reset bằng cách đặt tên

Sai:

```yaml
- record: job:http_requests:rate5m
  expr: |
    rate(
      sum by (cluster, job) (http_requests_total)[5m:]
    )
```

Trong ví dụ, tổng Counter raw được tạo trước rồi mới tính rate; nếu một instance reset trong khi instance khác tăng, reset có thể bị che hoặc bị diễn giải sai. Cú pháp subquery có thể hợp lệ nhưng **phép tính không đúng ngữ nghĩa Counter**.

Đúng:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, job) (
      rate(http_requests_total[5m])
    )
```

`rate` trước, `sum` sau. Tên metric ghi lại kết quả **không phải** bằng chứng toán học đúng; thứ tự thực thi trong `expr` mới quyết định.

## 13. Kiểm thử: tên, nhãn, giá trị và số series

### 13.1. Kiểm tra cú pháp với `promtool`

Sau khi chuẩn bị một rules file thực tế, kiểm tra:

```bash
promtool check rules /etc/prometheus/rules/checkout-recording.yml
```

`promtool check rules` phát hiện các lỗi YAML/PromQL và cấu trúc rule ở mức tĩnh. Một kết quả **PASS** chỉ chứng minh cú pháp và cấu trúc hợp lệ; **không** chứng minh tên đã đúng convention, nhãn còn phù hợp cho downstream hoặc số học ratio/mean đúng nghiệp vụ.

Prometheus thường nạp rules files qua:

```yaml
# prometheus.yml: cấu hình minh họa.
rule_files:
  - /etc/prometheus/rules/*.yml
```

Khi triển khai, cần kiểm tra file match glob, quyền đọc, đường dẫn container và cơ chế reload đang dùng. Prometheus chỉ áp dụng các cập nhật rules khi file hợp lệ; có thể kiểm tra trang **Status → Rules**, trang **Rules** hoặc API `/api/v1/rules` tùy giao diện/phiên bản.

### 13.2. So sánh output trực tiếp với biểu thức nguồn

Giả sử recording rule:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, environment, job) (
      rate(http_requests_total[5m])
    )
```

Trong Prometheus Expression Browser hoặc instant query API:

```promql
# Query nguồn:
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)

# Query recorded:
job:http_requests:rate5m
```

Chọn **cùng một thời điểm đánh giá** và biết độ trễ giữa raw scrape và rule evaluation. Không kỳ vọng hai giá trị luôn giống **chính xác** nếu query nguồn được tính lại tại thời điểm khác (ví dụ vài chục giây sau rule cuối), hoặc các raw samples đã thay đổi.

Kiểm tra từng series bằng full label set `cluster,environment,job`; không so sánh kết quả chỉ dựa vào thứ tự các dòng output.

### 13.3. Kiểm tra hợp đồng nhãn bằng các truy vấn đếm

```promql
# Đếm recorded series cấp job theo mỗi cluster/environment.
count by (cluster, environment) (
  job:http_requests:rate5m
)

# Tìm những khóa job có nhiều series hơn mong đợi.
count by (cluster, environment, job) (
  job:http_requests:rate5m
) > 1

# Tìm những series còn mang nhãn instance, dù rule được đặt tên job-level.
job:http_requests:rate5m{instance=~".+"}

# Kiểm tra có series thiếu cluster hoặc cluster rỗng.
job:http_requests:rate5m{cluster=""}
```

`count by(cluster,environment,job)(recorded)>1` là kiểm tra hữu ích nhưng thường **không thể** xảy ra với một metric name + chính xác một label set nếu toàn bộ series cùng có chỉ ba labels: TSDB không lưu hai series có cùng metric name và cùng toàn bộ nhãn. Nó sẽ phát hiện trường hợp **recorded metric vẫn còn các nhãn khác** (như `route`/`instance`) làm nhiều series trở thành trùng **khóa logic**, không phải trùng danh tính TSDB.

Nếu metric name được dùng ở hai recording rules khác nhau với tập nhãn cuối trùng hoàn toàn, đó là rủi ro **duplicate output/collision** ở lúc ghi chứ không phải lỗi có thể “đếm ra hai series cùng tên và cùng toàn bộ nhãn” sau ingest.

### 13.4. Kiểm tra nhãn còn cần cho vector matching

Nếu downstream định ghép:

```promql
job:http_requests:rate5m
  * on (cluster, job) group_left(team)
service_owner_info
```

thì trước khi đưa vào production, kiểm tra:

```promql
# Mỗi khóa phía one phải có đúng tối đa một metadata series.
count by (cluster, job) (service_owner_info) > 1

# Những recorded series không có metadata tương ứng?
job:http_requests:rate5m
  unless on (cluster, job)
service_owner_info
```

Những truy vấn này phải được điều chỉnh theo **khóa đúng của thực thể** (có thể cần `namespace`, `service` hoặc `tenant`), không chỉ vì tên metric có chữ `job`.

### 13.5. Unit test với `promtool test rules`

Prometheus hỗ trợ kiểm thử rule bằng dữ liệu giả và kiểm tra output ở một evaluation timestamp. Ví dụ sau là **hai đoạn cấu hình mẫu để người học tạo trong phòng lab**, không phải file đã được viết vào repository trong bài này.

**File minh họa `recording-example.yml`:**

```yaml
groups:
  - name: queue-aggregation
    interval: 1m
    rules:
      - record: job:queue_depth:sum
        expr: |
          sum by (cluster, job) (example_queue_depth)
```

**File minh họa `recording-test.yml`:**

```yaml
rule_files:
  - recording-example.yml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'example_queue_depth{cluster="prod-a",job="checkout",instance="a"}'
        values: '2 3 4'
      - series: 'example_queue_depth{cluster="prod-a",job="checkout",instance="b"}'
        values: '5 6 7'
    promql_expr_test:
      - expr: job:queue_depth:sum
        eval_time: 1m
        exp_samples:
          - labels: 'job:queue_depth:sum{cluster="prod-a",job="checkout"}'
            value: 9
```

Chạy trong thư mục chứa **cả hai file**:

```bash
promtool test rules recording-test.yml
```

Ở mốc một phút, `instance=a` có giá trị 3, `instance=b` có giá trị 6. Recording rule tổng hợp thành **9** và output chỉ còn `cluster`, `job`. Unit test xác minh **cả giá trị lẫn labels kết quả**, giúp phát hiện một sửa đổi vô ý làm thay đổi hợp đồng nhãn.

Nếu mục tiêu là kiểm thử Counter rate, cần dữ liệu mẫu đủ cửa sổ và lưu ý `rate` có quy tắc ngoại suy; tránh viết expected values bằng phép hiệu thô nếu timestamps/interval không đồng nhất.

### 13.6. Kiểm tra sau khi triển khai

Sau khi rule hoạt động, xác minh:

1. Rules list có rule mới và trạng thái **healthy**, không có lỗi evaluate.
2. Metric recorded xuất hiện trong instant query và có **đúng label keys**, không vô tình thiếu `cluster` hoặc mang thêm nhãn cardinality cao.
3. Giá trị tương ứng với biểu thức nguồn tại mốc phù hợp; không áp `rate` lên chuỗi đã là rate.
4. Có dữ liệu đủ gần hiện tại và không có gap bất thường do missed group iterations.
5. Grafana panels và alerting rules phía sau vẫn có kết quả đúng.
6. Số series recorded và tốc độ ghi phù hợp capacity plan.

## 14. Sai lầm thường gặp và bảng xử lý

| Triệu chứng | Nguyên nhân | Hướng kiểm tra/sửa |
|---|---|---|
| Metric recorded tên `*_total` nhưng giá trị là requests/s | Đặt tên như Counter raw cho kết quả `rate` | Theo quy ước bỏ `_total` và dùng `rate5m` |
| Dashboard lọc `cluster` không thấy kết quả | `sum by(job)` đã bỏ `cluster` | Giữ `cluster` từ `expr`; không thể lọc được nhãn đã mất |
| Production/staging bị cộng chung | `environment` không được giữ trong grouping | Lọc environment và giữ nhãn phạm vi đúng |
| Rule tên cấp job nhưng output có nhiều series cùng job | `without` chưa bỏ hết chiều theo route/instance hoặc nhãn mới được thêm | Dùng `count by(...)>1`; kiểm tra labels thực |
| Error ratio ở cấp job khác tổng errors/tổng requests | Trung bình ratio instances | Cộng numerator và denominator riêng rồi mới chia |
| Mean latency tính quá thấp hoặc quá cao | Trung bình những mean replicas có lưu lượng khác nhau | Cộng `_sum` và `_count` theo cùng group rồi chia |
| `histogram_quantile` không dùng được recorded classic buckets | Rule đã bỏ `le` | Giữ `le` khi record classic bucket rates |
| Vector matching trả rỗng | Rule đã bỏ `namespace`/`service`/`cluster` cần cho khóa | Thiết kế lại hợp đồng nhãn, giữ khóa từ đầu |
| Vector matching N:M lỗi sau khi dùng recorded metric | Output còn nhãn thừa hoặc phía metadata có nhiều series cùng khóa | Đếm `count by(match_labels)>1` hai bên |
| Nhãn `team` sai trên mọi series | Group label cố định phủ nhiều teams | Bỏ nhãn sai, dùng nguồn metadata đúng |
| Metric biến thành hai series cùng danh tính | Hai rules/sources ghi cùng name và final labels hoặc override label gây collision | Đổi tên rule/scope, sửa grouping và ownership |
| Sau deploy, một số jobs biến mất khỏi kết quả | Group `limit` vượt hoặc rule evaluation lỗi | Xem Status/Rules, `rule_group_iterations_missed_total` và logs |
| Recorded metric không cập nhật dù raw vẫn có | Rule group bị skip khi chạy chậm | Kiểm tra evaluation duration, query cost, interval |
| Dữ liệu ghi quá nhiều series | Giữ `route`, `user_id`, `request_id` trong recorded output | Cắt chiều không cần, cải thiện instrumentation |
| `rate(recorded_rate[5m])` gây đồ thị kỳ lạ | Tính rate lần hai trên chuỗi đã là Gauge-like rate | Query trực tiếp rate recorded hoặc tổng hợp thích hợp |
| Grafana có ít điểm hơn `step` mong đợi | Rule đánh giá ở interval dài hơn dashboard step hoặc mất sample | So recorded sample timestamps và lookback |
| `sum by(job)` trả một chuỗi đúng số học nhưng sai dịch vụ | `job` được dùng lại nhiều cluster hoặc tenants | Thêm đúng nhãn phạm vi và xác minh data model |
| Một metric name được dùng cho nhiều cấp aggregation | Tên không mã hóa level hoặc hợp đồng nhãn không thống nhất | Tạo series level-specific với tên khác nhau |

## 15. Một quy trình thiết kế và review recording rule

### Bước 1 — Viết câu hỏi phía sau bằng ngôn ngữ nghiệp vụ

Ví dụ: “Dashboard phải xem số requests/giây của từng service trong từng cluster, lọc được production, và alert phải tính tỷ lệ 5xx mỗi service”. Đây là ràng buộc mạnh hơn câu “muốn một rate nhanh”.

### Bước 2 — Ghi rõ mức phân giải và nhãn khóa

Ví dụ:

```text
Entity: một job trong một cluster và environment
Required output labels: cluster, environment, job
Optional labels: none
Discarded labels: instance, method, status, route
Recorded sample: requests/giây từ rate(counter[5m])
```

Nếu downstream cần `namespace`, thêm nó vào hợp đồng **trước khi** tạo rule. Nếu một metric không có đủ các nhãn để đáp ứng hợp đồng, sửa upstream hoặc chọn cách tính khác.

### Bước 3 — Đặt tên phù hợp với hợp đồng

```text
level:      job
metric:     http_requests    (từ http_requests_total sau rate)
operations: rate5m
=> job:http_requests:rate5m
```

### Bước 4 — Viết `expr` và đối chiếu số học

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

Hãy tự hỏi:

- Có cần lọc `job` hoặc `environment`?
- `rate` có được tính **trước `sum`** không?
- Các jobs/counters được cộng có đếm cùng một workload hay bị trùng?
- Các labels được giữ có thật trong raw time series không?

### Bước 5 — Kiểm tra tính duy nhất và số chiều

```promql
count by (cluster, environment, job) (
  sum by (cluster, environment, job) (
    rate(http_requests_total[5m])
  )
)
```

Thông thường mỗi output label set sẽ có count bằng **1** tại mốc có dữ liệu. Nếu một phép tổng hợp upstream còn các chiều khác, đếm sau cùng theo hợp đồng có thể phát hiện nhiều series chung khóa logic.

### Bước 6 — Xem thử downstream queries

```promql
# Dùng recorded metric trực tiếp:
job:http_requests:rate5m{cluster="prod-a",job="checkout"}

# Tính tổng trong một cluster:
sum by (cluster) (
  job:http_requests:rate5m{environment="production"}
)

# Join metadata nếu có khóa đúng và RHS unique:
job:http_requests:rate5m
  * on (cluster, job) group_left(team)
service_owner_info
```

Việc một query `group_left` có đúng hay không còn phụ thuộc metadata right-hand side; cần chạy `count by(cluster,job)(service_owner_info)>1` trước khi khẳng định an toàn.

### Bước 7 — Review thay đổi tên và nhãn như thay đổi API

Nếu thay:

```text
job:http_requests:rate5m{cluster,environment,job}
```

thành:

```text
job:http_requests:rate5m{job}
```

thì không chỉ “giảm labels để gọn”: bạn đã **thay đổi ngữ nghĩa phân nhóm và hợp đồng dữ liệu**. Đây có thể là breaking change đối với dashboards, alerting rules, metadata joins hoặc rule chains.

Quy trình migration nên có:

1. Thống kê consumers đang dùng metric recorded cũ.
2. Tạo metric mới với **tên mới** hoặc phạm vi có chủ đích nếu hai định nghĩa cần chạy song song.
3. Test cả giá trị lẫn labels và tính duy nhất; đừng tạo hai rule cùng tên/output labels.
4. Cập nhật dashboards/alerts và quan sát song song ở môi trường kiểm thử.
5. Chỉ ngừng rule cũ khi các consumers đã chuyển đổi và retention/recorded history được hiểu rõ.

## 16. Bài thực hành có lời giải

### 16.1. Bài 1 — xác định tên sau `rate` của Counter

Counter gốc:

```text
http_requests_total{cluster="prod-a",job="checkout",instance="api-1"} ...
```

Rule muốn ghi request/giây mỗi `job`, theo cửa sổ 5 phút và giữ `cluster`. Hãy đề xuất `record` và `expr`.

**Lời giải:**

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (cluster, job) (
      rate(http_requests_total[5m])
    )
```

`_total` được bỏ trong phần tên metric recorded vì đây là **rate**, không phải Counter tích lũy. `cluster,job` được giữ để hai job cùng tên ở hai cluster không bị gộp.

### 16.2. Bài 2 — `sum by(job)` làm mất gì?

Input có:

```text
{cluster,environment,job,instance,method,status,route}
```

Output của:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

còn những nhãn nào?

**Lời giải:** chỉ có **`job`**. Các nhãn khác đã bị tổng hợp và mất. Nếu dữ liệu raw từ nhiều cluster hoặc environment có cùng job, giá trị đã có thể bị cộng chung, không thể tách lại bằng selector sau đó.

### 16.3. Bài 3 — sửa giữ cluster và environment

Từ bài 2, downstream cần query:

```promql
job:http_requests:rate5m{
  cluster="prod-a",
  environment="production",
  job="checkout"
}
```

Hãy sửa `expr`.

**Lời giải:**

```promql
sum by (cluster, environment, job) (
  rate(http_requests_total[5m])
)
```

Đây là contract output theo ba nhãn. Các nhãn này phải hiện hữu với giá trị đúng trên raw series.

### 16.4. Bài 4 — `without` giữ gì?

Input có `cluster,environment,job,instance,method,status,route`. Query:

```promql
sum without (instance, method, status, route) (
  rate(http_requests_total[5m])
)
```

còn nhãn nào?

**Lời giải:** `cluster`, `environment` và `job`. Khác với `sum by(...)`, nếu exporter bổ sung nhãn `service` trong tương lai, nhãn này cũng sẽ được **giữ lại** trừ khi được đưa vào danh sách `without`.

### 16.5. Bài 5 — recording rule tên “job” nhưng còn `instance`

Một rule:

```yaml
- record: job:http_requests:rate5m
  expr: |
    sum without (method, status, route) (
      rate(http_requests_total[5m])
    )
```

với input có `instance`. Vấn đề là gì?

**Lời giải:** `instance` vẫn còn ở output. Rule chưa thật sự tổng hợp về cấp job, nên tên `job:...` gây hiểu nhầm. Nếu muốn mỗi `cluster,environment,job` một series, dùng `sum by(cluster,environment,job)` hoặc `sum without(instance,method,status,route)` khi nắm rõ labels còn lại.

### 16.6. Bài 6 — tỷ lệ lỗi và trọng số lưu lượng

Instance A có 10 requests, một lỗi. Instance B có 990 requests, 10 lỗi. Tính error ratio của **toàn job**; có nên lấy trung bình hai instance ratios không?

**Lời giải:** tổng lỗi = 11, tổng requests = 1000, ratio là **1,1%**. Trung bình 10% và khoảng 1,01% là **~5,51%**, sai về mục tiêu vì hai instance có lưu lượng rất khác nhau.

PromQL đúng về nguyên tắc:

```promql
sum by (cluster, job) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
on (cluster, job)
sum by (cluster, job) (
  rate(http_requests_total[5m])
)
```

Khi không có series lỗi, numerator có thể vắng; trong production cần thiết kế cách biểu diễn 0 và xử lý denominator=0.

### 16.7. Bài 7 — metric đã là rate

Có recorded metric `job:http_requests:rate5m`. Có nên gọi:

```promql
rate(job:http_requests:rate5m[5m])
```

để xem request/giây?

**Lời giải:** không. Series đã là **rate/giây**. Áp `rate` lần nữa sẽ lấy tốc độ thay đổi của một giá trị rate và sử dụng ngữ nghĩa Counter không phù hợp. Hãy truy vấn trực tiếp `job:http_requests:rate5m` hoặc tính aggregation hợp lý trên nó.

### 16.8. Bài 8 — ghi đè `cluster` làm gì?

`expr` tạo:

```text
{cluster="prod-a",job="checkout"} 70
{cluster="prod-b",job="checkout"} 55
```

Group labels:

```yaml
labels:
  cluster: prod-a
```

**Lời giải:** cả hai output có thể bị gán `cluster="prod-a"`, trở thành **cùng metric name và cùng bộ nhãn**, gây collision. Dữ liệu prod-b cũng bị gán nhãn sai. Không dùng labels override để tổng hợp; phải thiết kế đúng `expr` hoặc giữ original cluster.

### 16.9. Bài 9 — thứ tự ưu tiên labels

Group khai:

```yaml
labels:
  source: common
```

Rule khai:

```yaml
labels:
  source: checkout_rules
```

Giá trị `source` cuối cùng là gì?

**Lời giải:** `source="checkout_rules"` vì rule-level labels **ưu tiên hơn** group-level labels trên cùng key.

### 16.10. Bài 10 — giữ `le` cho classic histogram

Rule:

```yaml
- record: job:http_request_duration_seconds_bucket:rate5m
  expr: |
    sum by (job) (
      rate(http_request_duration_seconds_bucket[5m])
    )
```

Vì sao truy vấn downstream `histogram_quantile(0.95, recorded_metric)` có thể sai?

**Lời giải:** classic histogram cần nhãn **`le`** để biết biên bucket. Rule đã bỏ `le` và gộp tất cả bucket values thành một số float mỗi job. Sửa `sum by (cluster, job, le)` (và giữ thêm nhãn phạm vi cần thiết).

### 16.11. Bài 11 — chọn khóa metadata

Recorded metric giữ `cluster`, `namespace`, `service`; metric owner cũng có ba nhãn này và `team`. Hãy viết join để enrich `team`, với giả định mỗi service chỉ có **một owner record**.

**Lời giải:**

```promql
service:http_requests:rate5m
  * on (cluster, namespace, service) group_left(team)
service_owner_info
```

Vế phải cần unique:

```promql
count by (cluster, namespace, service) (
  service_owner_info
) > 1
```

Nếu có duplicate, phải xử lý metadata; `group_left` không cho phép N:M.

### 16.12. Bài 12 — thiếu metadata sau khi ghi

Một số service có recorded rate nhưng không xuất hiện khi join owner. Dùng truy vấn nào để thấy những service đó?

**Lời giải:**

```promql
service:http_requests:rate5m
  unless on (cluster, namespace, service)
service_owner_info
```

`unless` giữ các series bên trái **không có match** ở bên phải. Không khẳng định chúng có request rate bằng 0; có thể đơn giản là metadata thiếu hoặc nhãn không khớp.

### 16.13. Bài 13 — `limit: 200` trên rule có 250 output series

Điều gì xảy ra khi group `limit` là 200 và recording rule tạo 250 series ở một lần đánh giá?

**Lời giải:** Prometheus **bỏ toàn bộ 250 output series của rule cho lần đánh giá đó** và báo lỗi limit; không tự giữ lại 200 series tùy ý. `limit` là rào chắn an toàn, không phải toán tử `topk`.

### 16.14. Bài 14 — chia 0 trong ratio

Một job không có request trong khoảng 5 phút, numerator và denominator đều bằng 0 hoặc một bên vắng. Có thể báo error rate 0% một cách tuyệt đối không?

**Lời giải:** không. Tỷ lệ `0/0` không xác định; absence hoặc NaN không đồng nghĩa “0% lỗi” hay “100% thành công”. Xác định chính sách SLO đối với khoảng không có traffic và kết hợp điều kiện minimum request volume khi cần.

### 16.15. Bài 15 — lựa chọn cấp ghi cho dashboard instance

Một panel cần Top 5 instances theo request rate nhưng metric recorded chỉ có `cluster,job`. Có thể dùng `topk by(instance)` trên nó để khôi phục instances không?

**Lời giải:** không. Nhãn instance và phân bố request theo instance đã bị tổng hợp. Tạo rule cấp instance giữ `cluster,job,instance`, ví dụ `instance:http_requests:rate5m`, rồi áp `topk` lên kết quả.

### 16.16. Bài 16 — so sánh source query và recording rule

`expr` dùng `rate(metric_total[5m])`, rule evaluate lúc 12:00. Người học chạy trực tiếp cùng biểu thức lúc 12:00:45 và thấy số khác. Có thể kết luận rule đã tính sai không?

**Lời giải:** không nhất thiết. Hai evaluation timestamps khác nhau khiến các cửa sổ `[5m]` khác nhau, và raw samples mới có thể đã vào TSDB. Cần so sánh tại cùng thời điểm (ví dụ instant query với `time` bằng mốc ghi của rule) và cùng nguồn dữ liệu.

### 16.17. Bài 17 — đơn vị nào cho `rate(process_cpu_seconds_total[5m])`?

`rate(process_cpu_seconds_total[5m])` trả đại lượng nào, và đặt tên recorded ra sao ở mức instance?

**Lời giải:** đơn vị là **CPU seconds/second**, thường diễn giải như số CPU cores tương đương đang hoạt động. Tên gợi ý `instance:process_cpu_seconds:rate5m`. Nếu raw metric còn nhãn `cpu`, `mode`, cần chọn cách tổng hợp phù hợp với câu hỏi CPU usage; đừng tùy tiện cộng cả `idle` và `busy` rồi gọi đó là CPU utilization.

### 16.18. Bài 18 — unit test nhãn output

Hai Gauge input:

```text
example_queue_depth{cluster="prod-a",job="checkout",instance="a"} 3
example_queue_depth{cluster="prod-a",job="checkout",instance="b"} 6
```

Rule:

```promql
sum by (cluster, job) (example_queue_depth)
```

Output mong đợi?

**Lời giải:** một series với giá trị **9**, chỉ mang `cluster="prod-a"` và `job="checkout"` (cùng metric name mới do `record` chỉ định). Nhãn `instance` bị gộp. Ví dụ `promtool test rules` ở mục 13.5 có thể kiểm chứng điều này.

### 16.19. Bài 19 — giữ nhãn kỹ thuật nhưng không cần mọi nhãn

Classic histogram `http_request_duration_seconds_bucket` có `cluster,job,instance,route,le`. Downstream muốn p95 **mỗi job/cluster**, không cần route. Hãy chọn output labels.

**Lời giải:** giữ **`cluster,job,le`** trong recorded bucket rates; gộp `instance` và `route`:

```promql
sum by (cluster, job, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

Sau đó `histogram_quantile(0.95, recorded_bucket_rate)` trả p95 theo cluster/job. Nhãn `le` là chiều kỹ thuật thiết yếu cho **classic histogram**; nếu nguồn là **native histogram** thì cần cách tổng hợp khác.

### 16.20. Bài 20 — thay đổi label contract có phải breaking change?

Phiên bản cũ ghi:

```text
job:http_requests:rate5m{cluster,environment,job}
```

Phiên bản mới chỉ còn:

```text
job:http_requests:rate5m{job}
```

Đây có phải thay đổi chỉ về hình thức không?

**Lời giải:** **không**. Đây là thay đổi ngữ nghĩa aggregation, mất khả năng lọc theo cluster/environment, có thể trộn dữ liệu và làm hỏng alerts/joins. Cần review consumers, test, dùng tên mới hoặc kế hoạch migration thích hợp. Không coi đây là một sửa tên “vô hại”.

### 16.21. Lab trên Prometheus/Grafana

1. Chọn một Counter thật (ví dụ `http_requests_total`) và xem toàn bộ labels bằng instant query.
2. Ghi danh sách **labels buộc phải giữ** cho dashboard/alert dự định xây.
3. So sánh `sum by(...)` và `sum without(...)` trên cùng input; dùng `count(...)` và `count by(...)` để thấy số series.
4. Thiết kế một rule cấp instance và một rule cấp job, đặt tên theo `level:metric:operations`.
5. Dùng `promtool check rules` để kiểm tra cú pháp file mẫu trong lab.
6. Viết `promtool test rules` với hai input series có cùng job khác instance; xác minh labels và giá trị output.
7. Triển khai trong môi trường kiểm thử, kiểm tra trang Rules và query metric recorded.
8. Tạo panel Grafana theo `cluster,environment,job` và alert dùng ratio **tử/mẫu tổng hợp riêng**.
9. Kiểm tra join với một `*_info` metric có khóa duy nhất, dùng `unless` tìm phần không match.
10. Quan sát số recorded series và chu kỳ rule; xác nhận không tăng cardinality bất thường.

**Tiêu chí hoàn thành:** người học có thể mô tả bằng lời **đại lượng của recorded metric, đơn vị, cửa sổ, mức tổng hợp, nhãn còn lại, nhãn bị gộp và các truy vấn downstream hợp lệ**, đồng thời chứng minh điều đó bằng một bài unit test hoặc kiểm chứng PromQL.

## 17. Checklist review trước khi chấp nhận recording rule

- [ ] Tên tuân theo quy ước nhất quán, ưu tiên `level:metric:operations`.
- [ ] `level` đúng với mức nhãn output thực tế, không dùng cấp job cho dữ liệu còn chi tiết instance trừ khi có lý do rõ.
- [ ] Với Counter `rate`/`irate`, không làm người dùng nhầm output thành metric `_total` raw.
- [ ] `operations` nêu rõ cửa sổ `5m`/`1h` và phép tính thực, tránh sai đơn vị `/s` so với `/min`.
- [ ] Đã xác định đúng **entity**: instance, job, service, namespace, cluster hay tenant.
- [ ] Đã thống nhất **nhãn bắt buộc** cho dashboards, alerts, joins và phân vùng dữ liệu.
- [ ] Đã xem từng nhãn output sau `sum by` hoặc `sum without`, không chỉ xem tên metric.
- [ ] Không tổng hợp nhầm giữa production/staging, các cluster hay tenants.
- [ ] Nếu cần vector matching, recorded metric giữ **đúng match key**, và phía one của join unique.
- [ ] Nếu cần classic histogram quantile, rule giữ `le`; nếu native, hiểu cách lưu sample histogram.
- [ ] Nếu cần error ratio/mean, tính đúng **tử và mẫu riêng**, không trung bình ratio/mean từ các groups có trọng số khác nhau.
- [ ] Với Counter, `rate` trước `sum` để không che resets.
- [ ] Rule-level/group-level `labels` không ghi đè những nhãn định danh hoặc gắn metadata sai.
- [ ] Không có hai rules/sources tạo cùng record name + final labels tại cùng kỳ đánh giá.
- [ ] Đã ước lượng số **recorded series** và hiệu năng query; không dựa vào `limit` để cắt series tùy tiện.
- [ ] Cửa sổ `[5m]`, group `interval` và Grafana `step` được phân biệt rõ.
- [ ] Đã kiểm tra cú pháp bằng `promtool check rules` và lập test cho cả giá trị, labels với `promtool test rules` khi có điều kiện.
- [ ] Đã đối chiếu output với biểu thức nguồn tại timestamp phù hợp và xem sức khỏe rule group.
- [ ] Nếu thay đổi tên/nhãn, đã có phương án migration cho consumers và history.

## 18. Ghi nhớ cốt lõi

**Recording rule biến một biểu thức PromQL thành một metric mới có danh tính và hợp đồng nhãn của riêng nó.** Khi đã tổng hợp và lưu, những nhãn đã bỏ cùng độ chi tiết bị mất **không thể khôi phục bằng query downstream**.

Ba câu hỏi bắt buộc trước khi ghi:

1. **Tên nói đúng điều gì?** `level:metric:operations` có thể đọc thành “mức tổng hợp – metric gốc – phép đã tính”, ví dụ `job:http_requests:rate5m`.
2. **Kết quả giữ được gì?** `sum by` chỉ giữ nhãn chỉ định; `sum without` bỏ nhãn chỉ định và giữ các nhãn khác. Chọn theo hợp đồng nhãn và data model.
3. **Phía sau còn cần gì?** Dashboard lọc `cluster`, alert theo `job`, vector matching theo `namespace/service` hoặc percentile theo `le` đều cần các chiều tương ứng **từ lúc recording**.

Tối ưu recording rules **không đồng nghĩa loại càng nhiều nhãn càng tốt**; mục tiêu là **giảm chi phí lặp lại** nhưng vẫn bảo toàn các chiều thiết yếu để tính đúng và điều tra được hệ thống.

## 19. Tài liệu tham khảo

- [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): quy ước `level:metric:operations`, thứ tự operations, cách đặt tên rate/ratio/mean và lý do ưu tiên `without` khi tổng hợp.
- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cấu trúc `groups`, `record`, `expr`, `labels`, `interval`, `limit`, `query_offset`, nạp rule và kiểm tra cú pháp.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): cú pháp `promtool test rules`, `input_series`, `promql_expr_test`, `exp_samples` và evaluation timestamp.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`/`without`, vector matching `on`/`group_left`, phép tập hợp `and`/`unless`.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile` và các phép toán trên Counter/histogram.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đặt metric name hợp lệ, đơn vị đo, nhãn và rủi ro cardinality cao.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): nhận diện time series theo tên metric và tập nhãn, ý nghĩa dấu `:` trong recording rules.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant queries, range queries và endpoint kiểm tra rules.
