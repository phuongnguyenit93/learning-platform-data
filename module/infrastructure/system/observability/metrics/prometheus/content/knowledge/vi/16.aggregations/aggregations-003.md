# count, count_values và group để quan sát phân bố chuỗi

## Mục tiêu bài học

Trong chương **Phép tổng hợp** của module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta học cách trả lời ba kiểu câu hỏi tưởng như giống nhau nhưng có ngữ nghĩa khác nhau:

- **`count`:** Có bao nhiêu phần tử time series **đang hiện diện** trong instant vector, theo từng nhóm?
- **`count_values`:** Có bao nhiêu series mang **cùng giá trị sample**; phân bố các giá trị đó theo nhãn mong muốn là gì?
- **`group`:** Những nhóm nhãn nào **có ít nhất một series**, không quan tâm số lượng hay giá trị sample?

Ba phép này hữu ích khi kiểm tra kết quả scrape, service discovery, relabeling, tác động nhãn/cardinality lên TSDB, phân bố trạng thái `up`, tình trạng các exporter và việc đổi phiên bản ứng dụng. Chúng cũng hỗ trợ truy vấn PromQL cho recording rules, alerting rules và dashboard Grafana. Nhưng không phép nào, khi dùng đơn lẻ, bảo đảm rằng một target biến mất khỏi discovery đã được phát hiện.

Sau bài này, bạn có thể:

1. Phân biệt **số series**, **giá trị của series**, **sự hiện diện của nhóm** và **số quan sát bên trong histogram**.
2. Viết `count(v)`, `count by (...) (v)` và `count without (...) (v)`; dự đoán số sample đầu ra và bộ nhãn còn lại.
3. Viết `count_values("label", v)` với `by` hoặc `without` để lập bảng tần suất của những **giá trị sample**, không nhầm với tần suất của nhãn nguồn.
4. Viết `group(v)` và các biến thể `by/without` để tạo **tín hiệu hiện diện bằng 1** cho các nhóm có phần tử.
5. Đọc đúng kết quả khi sample bằng 0, `up=0`, vector rỗng, sample stale, native histogram và các biểu thức `bool`.
6. Dùng các phép tổng hợp để điều tra phân bố targets, phân bố phiên bản, trạng thái scrape, nguy cơ cardinality và các loại “No data”.
7. Thực hành trên Prometheus bằng `up`, dữ liệu mẫu tính tay và một lab PromQL không cần tự viết exporter.

**Trọng tâm:** Đây là các **aggregation operators trên instant vector**. Bài không nhằm thay thế kiến thức về `rate`, vector matching, tổng hợp histogram quantiles hay toàn bộ hệ thống cảnh báo.

## 1. Trước khi tổng hợp: một instant vector thực sự chứa gì?

Prometheus lưu các mẫu theo time series có metric name và nhãn. Ở một **thời điểm đánh giá**, một selector như:

```promql
up{job=~"api|node"}
```

trả về **instant vector** gồm các series đang có sample phù hợp. Ví dụ giả định:

| Series | `job` | `instance` | `env` | Giá trị `up` |
| --- | --- | --- | --- | ---: |
| A | api | api-a:8080 | prod | 1 |
| B | api | api-b:8080 | prod | 0 |
| C | api | api-c:8080 | prod | 1 |
| D | node | node-a:9100 | prod | 1 |
| E | node | node-b:9100 | staging | 0 |

Đây là **năm phần tử khác nhau** của instant vector. Giá trị 0 của `up` vẫn là **một sample đang hiện diện**: nó nói rằng Prometheus biết target và lần scrape gần nhất thất bại. Không thể loại B/E khỏi phép đếm chỉ vì sample bằng 0.

```mermaid
flowchart LR
  D["Instant vector up<br/>A=1, B=0, C=1, D=1, E=0"] --> C["count<br/>đếm phần tử"]
  D --> V["count_values<br/>đếm theo sample value"]
  D --> G["group<br/>đánh dấu nhóm tồn tại"]
  C --> O1["5 series tất cả<br/>hoặc nhóm theo job"]
  V --> O2["value=1: 3 series<br/>value=0: 2 series"]
  G --> O3["api: 1<br/>node: 1"]
```

Với tập mẫu này:

- `count(up{job=~"api|node"})` cho **5**.
- `count_values("scrape_value", up{job=~"api|node"})` trả hai phần tử, tần suất giá trị `1` là **3** và `0` là **2**.
- `group by (job) (up{job=~"api|node"})` trả hai phần tử `{job="api"} 1` và `{job="node"} 1`.

**Đếm phần tử**, **đếm tần suất giá trị** và **đánh dấu nhóm hiện diện** là ba mục tiêu riêng.

### 1.1. “Series” trong một instant query không đồng nghĩa toàn bộ series TSDB

`count(metric)` đếm các phần tử có mặt trong **kết quả instant vector tại thời điểm đánh giá**. Nó **không** đo mọi series từng lưu trong TSDB, mọi series cũ nằm trong retention, hoặc mọi target lẽ ra phải tồn tại theo inventory.

Một series có thể không xuất hiện vì:

- Selector không match metric name hoặc labels.
- Target bị xóa khỏi service discovery, drop bởi relabeling hoặc chưa bao giờ được scrape.
- Dữ liệu không còn hiện hành vì staleness/lookback, quá lâu không có sample phù hợp.
- Một phép toán lọc trước đó đã loại series.
- Query bị giới hạn/hủy hoặc báo lỗi; trong trường hợp này không được coi lỗi query như kết quả count bằng 0.

Muốn quan sát active head series của TSDB, xem metric nội bộ như `prometheus_tsdb_head_series` trên server Prometheus thích hợp, kèm điều kiện phạm vi và hạn chế riêng; nó không thay thế `count(metric)` để khảo sát một họ metric cụ thể.

### 1.2. Kiểu đầu vào/đầu ra của aggregation operators

Các aggregation operators làm việc trên **instant vector** và trả **instant vector**. Số phần tử output có thể ít hơn vì chúng nhóm các phần tử input.

```promql
count(up)
group(up)
count_values("observed", up)
```

Ngược lại, `up[5m]` là **range vector**:

```promql
count(up[5m])
```

không phải cách hợp lệ để đếm các samples lịch sử. Nếu muốn đếm số scrape samples trong 5 phút **trên từng series**, dùng:

```promql
count_over_time(up[5m])
```

`count_over_time` là **range-vector function**, trả một instant vector các số lượng mẫu trong cửa sổ, khác với aggregation `count`.

## 2. Cú pháp chung: `by` và `without`

PromQL hỗ trợ cấu trúc:

```text
<aggregation> [by (<labels>) | without (<labels>)] (<vector-expression>)
```

Riêng `count_values` cần thêm một tham số **tên label đầu ra** dạng string literal:

```promql
count_values("observed", up)
count_values by (job) ("observed", up)
count_values without (instance) ("observed", up)
```

Hai vị trí cho modifier đều hợp lệ, ví dụ:

```promql
count by (job) (up)
count(up) by (job)
```

### 2.1. `by(...)` giữ lại chính những nhãn được liệt kê

```promql
count by (job, env) (up)
```

Giữ các nhãn `job` và `env` trong kết quả; bỏ `instance` và mọi nhãn khác. Những input có cùng cặp `(job, env)` được đếm chung.

Với năm series ví dụ:

```text
{job="api",env="prod"}       3
{job="node",env="prod"}      1
{job="node",env="staging"}   1
```

### 2.2. `without(...)` loại những nhãn được liệt kê

```promql
count without (instance) (up)
```

Bỏ `instance`, nhưng **giữ tất cả nhãn khác** còn trên vector (trừ tên metric). Trong ví dụ, `job` và `env` là các nhãn thường, nên kết quả nhóm theo chúng, có thể tương đương `count by(job,env)(up)` nếu input thực sự chỉ có ba nhãn `job`, `instance`, `env`.

Trong production, input còn có thể mang `namespace`, `cluster`, `region`, `pod`, `service` và nhiều nhãn bổ sung. Khi đó:

```promql
count without (instance) (up)
```

**không** tương đương `count by(job,env)(up)`: mọi nhãn không bị bỏ vẫn có thể chia thêm nhóm. Đây là lý do `by` thường dễ kiểm soát hơn khi xây dashboard/recording rules có hợp đồng nhãn rõ.

### 2.3. Không ghi `by` hoặc `without` thì sao?

```promql
count(up)
group(up)
count_values("observed", up)
```

Các phép tổng hợp chạy trên **tất cả các phần tử input**, không chia theo `job`/`env`. Với `count_values`, vẫn có một output **cho mỗi giá trị sample phân biệt**, và output mang nhãn bổ sung `observed`.

### 2.4. Kết quả thường bỏ metric name

Các aggregation operators như `count`, `group` và `count_values` tạo metric tổng hợp không còn cùng danh tính `__name__` của metric nguồn. Những labels được giữ bởi `by/without` vẫn có mặt; `count_values` thêm nhãn biểu diễn giá trị sample.

Không mong output `count by (job) (up)` vẫn có tên `up` và giá trị 1/0. Nó là một metric mới **chưa có tên** với giá trị là số lượng series, có thể đặt tên bằng recording rule.

## 3. `count`: đếm bao nhiêu phần tử có mặt trong mỗi nhóm?

Định nghĩa chính thức:

> `count(v)` trả số phần tử của instant vector tại thời điểm đánh giá; nếu không có phần tử, kết quả có thể không có sample.

Ví dụ với năm series `up` của bảng ở phần 1:

```promql
count(up{job=~"api|node"})
```

Kết quả khái niệm:

```text
{} 5
```

Những biến thể:

```promql
count by (job) (up{job=~"api|node"})
```

cho:

```text
{job="api"}  3
{job="node"} 2
```

Và:

```promql
count by (job, env) (up{job=~"api|node"})
```

cho:

```text
{job="api",env="prod"}        3
{job="node",env="prod"}       1
{job="node",env="staging"}    1
```

### 3.1. `count` đếm phần tử, không cộng sample values

Giả sử hai target:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

Khi đó:

```promql
count(up{job="api"})     # => 2
sum(up{job="api"})       # => 1
```

- `count`: có **2 series được biết đến**, kể cả target down.
- `sum`: có **1 target scrape thành công** vì giá trị `up` chỉ là 0 hoặc 1.
- `avg` (ngoài trọng tâm): tỷ lệ scrape thành công ở thời điểm hiện tại trong hai targets đã biết là 0,5, **không phải uptime 50% theo thời gian**.

Nếu một target đã **biến mất khỏi discovery**, nó có thể không còn có `up`; `count` lúc ấy giảm từ 2 xuống 1. Không có đủ thông tin trong `count(up)` để khẳng định target bị xóa là đúng hay sai nếu không đối chiếu inventory kỳ vọng.

### 3.2. Đếm số targets thất bại

```promql
count by (job) (up == 0)
```

Phép `== 0` (không có `bool`) là một **bộ lọc**: chỉ giữ những series có `up=0`. Sau đó `count by(job)` đếm chúng, nên kết quả là số targets down **trong mỗi job có ít nhất một target down**.

Với bảng input ban đầu:

```text
{job="api"}  1
{job="node"} 1
```

Ngược lại:

```promql
count by (job) (up)
```

đếm tất cả targets được biết đến, gồm cả down.

```promql
sum by (job) (up)
```

đếm các targets có `up=1`, khi đầu vào là chính metric `up` dạng 0/1.

### 3.3. Đếm số series nhưng không đếm số target

Ví dụ ứng dụng xuất Counter với nhãn `route` và `status`:

```text
http_requests_total{instance="a",route="/pay",status="200"} 2000
http_requests_total{instance="a",route="/pay",status="500"} 15
http_requests_total{instance="a",route="/cart",status="200"} 1800
```

```promql
count by (instance) (http_requests_total)
```

trả 3 cho instance `a` vì có **ba series với ba bộ nhãn khác nhau**. Nó **không** nói đã có 3 HTTP requests; tổng request tích lũy trong ví dụ này là 3815 (nếu các Counter dùng chung phạm vi và không bị reset/trùng đếm).

Nếu muốn đếm request/s, dùng `sum(rate(http_requests_total[5m]))`; nếu muốn số series per-instance, dùng `count by(instance)(http_requests_total)`.

### 3.4. Không có input: output không phải 0

```promql
count(nonexistent_metric_for_this_lab)
```

Khi selector thực sự rỗng, aggregation `count` trả **vector rỗng**, không phải một sample có giá trị `0`.

Muốn một tín hiệu 0 cho một group cố định đã biết, cần thiết kế cách bổ sung từ nguồn inventory/kỳ vọng hoặc xử lý trong dashboard tùy mục tiêu; không đơn giản coi “No data” là 0 khi việc vắng mặt có thể báo lỗi quan trọng.

## 4. `group`: nhóm có tồn tại, giá trị trả về luôn là 1

`group(v)` tạo một sample có **giá trị 1** cho **mỗi nhóm có ít nhất một phần tử** tại thời điểm đánh giá. Nó bỏ qua các giá trị float/histogram khi xác định kết quả, nhưng **không bỏ qua sự hiện diện của một sample bằng 0**.

Với năm series mẫu:

```promql
group by (job) (up{job=~"api|node"})
```

trả:

```text
{job="api"}  1
{job="node"} 1
```

Nếu `api` có 3 instances và `node` có 2 instances, kết quả vẫn 1 cho mỗi job. Số 1 mang nghĩa “có ít nhất một phần tử trong nhóm”, **không** phải “có một instance” hay “job khỏe”.

### 4.1. `group` không kiểm tra giá trị 1 của `up`

```promql
group by (job) (up)
```

Trả `1` cho job có ít nhất một `up`, **kể cả khi tất cả `up=0`**. Nếu muốn nhóm **có ít nhất một target đang scrape thành công**:

```promql
group by (job) (up == 1)
```

Phép lọc `up == 1` loại các target down trước, rồi `group` trả 1 nếu còn một target khỏe.

Nếu muốn nhóm **có ít nhất một target down**:

```promql
group by (job) (up == 0)
```

Khi không có target down nào trong một job, job đó **không xuất hiện** trong output; nó không có sample 0.

### 4.2. `group` khác phép `group_left` khi vector matching

Hai cú pháp sau không cùng nhiệm vụ:

```promql
group by (job) (up)
```

```promql
# Ví dụ vector matching thuộc một bài khác:
up * on(job) group_left(team) some_job_info
```

- `group(v)` là một **aggregation operator**, cho 1 khi nhóm có phần tử.
- `group_left`/`group_right` là **matching modifiers** cho phép ghép hai instant vectors với quan hệ nhiều-một hoặc một-nhiều.

Không thay `group by(...)` bằng `group_left` nếu chỉ muốn biết một job có dữ liệu hay không.

### 4.3. Khi nào `group` hữu ích?

- Tạo tập `{job,env}` đang có metrics, để so sánh những nhóm tồn tại tại một thời điểm.
- Làm một signal cho Grafana table: `1` nghĩa là “đã thấy group”, không đòi đếm tất cả target.
- Tạo điều kiện tiền kiểm “có ít nhất một series phù hợp”.
- Tránh lấy số sample metrics lớn làm giá trị cần hiển thị khi chỉ quan tâm sự hiện diện.

**Giới hạn:** `group` một mình không phát hiện nhóm **lẽ ra tồn tại nhưng đã biến mất**. Nó chỉ biết nhóm **đang có dữ liệu**. Muốn theo dõi nhóm bắt buộc, cần đối chiếu nguồn danh sách kỳ vọng hoặc xây kiểm tra `absent(...)` cho danh tính cụ thể.

## 5. `count_values`: tần suất của từng **giá trị sample**

`count_values(l, v)` trả **một series cho mỗi giá trị sample khác nhau** có trong `v` tại thời điểm đánh giá. Label mới có tên được chỉ định bởi `l` và **giá trị nhãn là biểu diễn chuỗi của giá trị sample**. Giá trị số của series kết quả là **số phần tử đầu vào mang cùng sample value**.

Cú pháp:

```promql
count_values("observed", up)
count_values by (job) ("observed", up)
```

Ở đây `"observed"` là **tên nhãn output được viết thành string literal**, không phải tên một metric và cũng không phải tên một label có sẵn mà hàm cần đọc. Dùng một tên mới, không trùng với những grouping labels bạn cần giữ, để người đọc không nhầm nghĩa.

Với năm series `up`:

```text
up{job="api",instance="api-a:8080"}  1
up{job="api",instance="api-b:8080"}  0
up{job="api",instance="api-c:8080"}  1
up{job="node",instance="node-a:9100"} 1
up{job="node",instance="node-b:9100"} 0
```

Truy vấn:

```promql
count_values("scrape_value", up{job=~"api|node"})
```

Output:

```text
{scrape_value="1"} 3
{scrape_value="0"} 2
```

Và:

```promql
count_values by (job) ("scrape_value", up{job=~"api|node"})
```

Output:

```text
{job="api",scrape_value="1"}  2
{job="api",scrape_value="0"}  1
{job="node",scrape_value="1"} 1
{job="node",scrape_value="0"} 1
```

**Giải thích:** Prometheus chia theo job trước, rồi đếm tần suất của **các giá trị sample** trong mỗi job. Nhãn `instance` bị bỏ vì `by(job)` không giữ nó.

### 5.1. `count_values` không nhóm theo giá trị nhãn của series

Giả sử metric thông tin phiên bản:

```text
app_build_info{job="api",instance="a",version="1.2.0"} 1
app_build_info{job="api",instance="b",version="1.2.0"} 1
app_build_info{job="api",instance="c",version="1.3.0"} 1
```

Sai mục tiêu nếu viết:

```promql
count_values("version_seen", app_build_info)
```

Cả ba sample values đều là **1**, nên output chỉ có `{version_seen="1"} 3`. Nó **không** xuất tần suất phiên bản `1.2.0` và `1.3.0` bởi phiên bản nằm trong **label**, không nằm trong sample value.

Đúng nếu muốn đếm số instances theo **label version**:

```promql
count by (version) (app_build_info)
```

Kết quả:

```text
{version="1.2.0"} 2
{version="1.3.0"} 1
```

Nếu cả `job` và `version` đều có ý nghĩa:

```promql
count by (job, version) (app_build_info)
```

**Quy tắc lựa chọn:**
- Giá trị cần phân bố đang ở **sample value** → `count_values`.
- Giá trị cần phân bố đang ở **label value** → `count by(label)`.

### 5.2. Ứng dụng với trạng thái và mã phiên bản dạng số

Một Gauge chỉ nhận giá trị **0, 1, 2** biểu diễn trạng thái queue hoặc readiness:

```text
legacy_worker_state{instance="a",pool="email"} 0
legacy_worker_state{instance="b",pool="email"} 1
legacy_worker_state{instance="c",pool="email"} 1
legacy_worker_state{instance="d",pool="email"} 2
```

```promql
count_values by (pool) ("state_value", legacy_worker_state)
```

trả:

```text
{pool="email",state_value="0"} 1
{pool="email",state_value="1"} 2
{pool="email",state_value="2"} 1
```

Hàm **không biết** các mã 0,1,2 có nghĩa offline/online/degraded; ý nghĩa nghiệp vụ phải do tài liệu metric hoặc dashboard mapping cung cấp. Không dùng mã trạng thái như một nhãn mới `state_value` nếu các giá trị có thể tăng vô hạn.

### 5.3. `count_values` có thể làm nổ số series output

Với metric gần như liên tục như `process_resident_memory_bytes`, mỗi instance thường có một giá trị float **khác nhau**. Khi chạy:

```promql
count_values("bytes_seen", process_resident_memory_bytes)
```

bạn có thể nhận gần như **một series output cho mỗi instance**, với nhãn `bytes_seen="..."` thay đổi liên tục theo thời gian. Nếu ghi thành recording rule, mỗi giá trị float mới có thể tạo **nhãn mới và series mới** trong TSDB, gây cardinality/churn cao.

`count_values` phù hợp với **giá trị thuộc một tập nhỏ, có ngữ nghĩa rời rạc**: `up` (0/1), mã trạng thái hữu hạn, build number nguyên hữu hạn hoặc trạng thái enum được biểu diễn dưới dạng số.

Nếu cần phân bố của số đo liên tục, cân nhắc:
- Sử dụng các phép histogram đúng chuẩn từ instrumentation, không biến từng giá trị float thành nhãn.
- Tạo các **bins** bằng cách làm tròn/phân loại **trước** `count_values`, nếu có định nghĩa nghiệp vụ rõ (và phải kiểm tra sample type).
- Tránh đặt recording rule trên phân bố thay đổi theo từng scrape nếu nó tạo quá nhiều series.

## 6. Ba phép tổng hợp cùng một dữ liệu: đọc output đúng

Dựa trên năm series `up` ở đầu bài, hãy so sánh:

| Biểu thức | Kết quả khái niệm | Trả lời câu hỏi |
| --- | --- | --- |
| `count(up)` | `{} 5` | Có bao nhiêu target series đang được biết tới? |
| `count by(job)(up)` | api:3, node:2 | Bao nhiêu series theo job? |
| `count by(job)(up==0)` | api:1, node:1 | Bao nhiêu target down theo job **có down**? |
| `sum by(job)(up)` | api:2, node:1 | Bao nhiêu target scrape thành công theo job? |
| `group(up)` | `{} 1` | Có ít nhất một `up` nào không? |
| `group by(job)(up)` | api:1, node:1 | Job nào hiện có `up` series? |
| `group by(job)(up==1)` | api:1, node:1 | Job nào có ít nhất một target UP? |
| `count_values("v",up)` | v="1":3, v="0":2 | Phân bố giá trị scrape 1/0 tổng thể? |
| `count_values by(job)("v",up)` | api/1:2, api/0:1, node/1:1, node/0:1 | Phân bố 1/0 theo job? |

Các kết quả trên là **đầu ra giả định** tại cùng một thời điểm đánh giá; môi trường thực có thể có nhãn bổ sung hoặc số target khác.

### 6.1. Đối chiếu bằng bộ ba câu hỏi

Trước một truy vấn aggregation, tự hỏi:

1. **Đang đếm đơn vị gì?** Series, target, sample value, hoặc một nhóm hiện diện?
2. **Đang chia theo nhãn nào?** `job`, `instance`, `env`, `namespace`, `service`, hay tất cả?
3. **Input đã được lọc đúng chưa?** `up==0`, `up==1`, `{job="api"}`, `rate(...)`, hay một selector có thể trả vector rỗng?

Một biểu thức PromQL đúng cú pháp vẫn có thể trả con số sai với câu hỏi nghiệp vụ nếu “đơn vị đếm” bị hiểu nhầm.

### 6.2. Không dùng `count_values` để thay thế `count` khi không cần phân bố giá trị

Nếu chỉ muốn “bao nhiêu series có mặt?”, `count(metric)` rõ ràng, ít kết quả hơn và không tạo nhãn động theo giá trị sample.

Nếu chỉ muốn “những nhóm `job` nào tồn tại?”, `group by(job)(metric)` hoặc `count by(job)(metric)` đều có thể cho biết nhóm nào hiện diện, nhưng:
- `group` dùng output 1 theo ngữ nghĩa có/không.
- `count` giữ đúng số lượng series.
- `count_values` không cần thiết trừ khi bạn thực sự muốn **histogram tần suất của sample values**.

## 7. Ảnh hưởng của `by` và `without` đến phân bố nhiều chiều

Xét sáu series của một Counter HTTP:

```text
http_requests_total{job="api",instance="a",env="prod",route="/pay",status="200"} 1200
http_requests_total{job="api",instance="a",env="prod",route="/pay",status="500"} 20
http_requests_total{job="api",instance="a",env="prod",route="/cart",status="200"} 900
http_requests_total{job="api",instance="b",env="prod",route="/pay",status="200"} 1050
http_requests_total{job="api",instance="b",env="prod",route="/pay",status="500"} 15
http_requests_total{job="api",instance="b",env="prod",route="/cart",status="200"} 800
```

Có **sáu series** nhưng tổng số HTTP requests tích lũy minh họa lớn hơn nhiều. Các query:

| Biểu thức | Kết quả | Ý nghĩa |
| --- | --- | --- |
| `count(http_requests_total)` | 6 | Số time series hiện diện |
| `count by(instance)(http_requests_total)` | a:3, b:3 | Số series trên mỗi instance |
| `count by(route)(http_requests_total)` | /pay:4, /cart:2 | Số series trên mỗi route |
| `count by(status)(http_requests_total)` | 200:4, 500:2 | Số series mang từng label status |
| `group by(route)(http_requests_total)` | /pay:1, /cart:1 | Route nào có ít nhất một series |
| `count without(instance,status)(http_requests_total)` | Nhóm theo mọi nhãn còn lại | Dễ chia nhóm khi nhãn nguồn thay đổi |

**Đừng nhầm:** `count by(status)(http_requests_total)` đếm số **bộ nhãn time series** có status 200/500, không đếm số HTTP responses tương ứng.

Nếu muốn đo **tốc độ request theo HTTP status**, cần xử lý giá trị Counter:

```promql
sum by (status) (
  rate(http_requests_total[5m])
)
```

### 7.1. `by` tạo hợp đồng nhãn output có thể dự đoán

```promql
count by (job, env) (up)
```

chỉ giữ hai nhãn `job` và `env`, bất kể service discovery trong tương lai thêm `zone`, `team`, `namespace` hay `pod_uid`. Điều này hữu ích khi tạo recording rule có tập nhãn output cố định.

Ngược lại:

```promql
count without (instance) (up)
```

giữ **mọi nhãn không bị bỏ**. Một nhãn mới như `pod_uid` có thể làm nhóm bị chia nhỏ, khiến dashboard thay đổi số hàng hoặc một rule tưởng đang đếm theo `job` lại có thêm chiều phân bố.

### 7.2. Phép tổng hợp lồng nhau đếm nhóm phân biệt

Đếm số job **có ít nhất một `up` series**:

```promql
count(group by (job) (up))
```

`group by(job)` tạo một phần tử value 1 cho mỗi job đang có sample, sau đó `count` đếm các phần tử đó. Đây là **số job phân biệt đang hiện diện**, không phải số targets.

Có thể viết:

```promql
count(count by (job) (up))
```

và nhận số nhóm tương tự, nhưng `group` thể hiện ý định “chỉ cần hiện diện” rõ ràng hơn.

Đếm số service phân biệt trong mỗi namespace (nếu `up` có hai nhãn ấy):

```promql
count by (namespace) (
  group by (namespace, service) (up)
)
```

Bước `group` tạo một phần tử cho mỗi cặp namespace–service có sample; bước `count by(namespace)` đếm số cặp ấy theo namespace.

### 7.3. Grouping modifier không phải điều kiện lọc

```promql
count by (job) (up)
```

không chọn riêng job `api`; nó giữ label `job` để chia nhóm. Muốn giới hạn:

```promql
count by (job) (up{job="api"})
```

`{job="api"}` mới là điều kiện lọc đầu vào.

## 8. Bẫy `bool` khi muốn đếm số UP/DOWN

Với metric `up`, **1** nghĩa là lần scrape thành công, **0** nghĩa là lần scrape thất bại. `up` có mặt cho những target vẫn được Prometheus theo dõi.

### 8.1. So sánh bình thường: lọc trước rồi đếm

```promql
count by (job) (up == 0)
```

So sánh `==0` không có `bool` loại các phần tử `up=1`; nó chỉ giữ những phần tử `up=0`. Sau đó `count` đếm các target DOWN. Job có **không có target DOWN** thường **không có output row**, chứ không có row bằng 0.

### 8.2. So sánh `bool`: giữ cả phần tử đúng và sai

```promql
up == bool 0
```

trả sample value **1** cho target DOWN và **0** cho target UP, nhưng **cả hai vẫn là các phần tử hiện diện**.

Do đó:

```promql
count by (job) (up == bool 0)
```

đếm **mọi target có `up`**, không phải chỉ DOWN.

Nếu muốn số DOWN **và row số 0** cho job có target nhưng tất cả đều UP:

```promql
sum by (job) (up == bool 0)
```

Ví dụ job api có `up=[1,0,1]`, job node có `up=[1,1]`:

```text
count by(job)(up == 0):      api=1; node không có row
sum by(job)(up == bool 0):   api=1; node=0
count by(job)(up == bool 0): api=3; node=2
```

Nếu **job không có bất kỳ `up` series nào**, cả `sum` và `count` vẫn không tạo ra sample 0 cho job đó. Trường hợp “No data” khác “có data nhưng không có DOWN”.

### 8.3. `group` và `bool` có bẫy tương tự

```promql
group by (job) (up == 1)
```

trả 1 cho job **có ít nhất một target UP**; nhóm chỉ có DOWN bị loại.

Nhưng:

```promql
group by (job) (up == bool 1)
```

trả 1 cho **mọi job có `up`**, kể cả job mà tất cả targets đều DOWN, bởi các sample zero do `bool` vẫn tồn tại.

**Quy tắc:** `group` và `count` quan tâm phần tử **có tồn tại hay không**, không quan tâm phần tử đang mang value 0 hay 1.

## 9. Series biến mất: absent, staleness và inventory kỳ vọng

### 9.1. `count` chỉ quan sát những gì hiện có

Giả sử service checkout có ba targets được khai báo:

```text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 1
up{job="checkout",instance="c"} 1
```

Sau khi target c bị xóa khỏi service discovery, time series của c có thể trở thành **stale** và biến mất khỏi instant query. Khi đó `count by(job)(up{job="checkout"})` giảm từ 3 xuống 2.

Điều này có thể là:
- Scale down hợp lệ từ ba xuống hai replicas.
- Inventory sai và vô tình làm mất một target đáng lẽ vẫn chạy.
- Selector/relabeling mới đã drop target.
- Chưa kịp scrape target mới sau rollout.

Không thể kết luận nguyên nhân chỉ từ một con số count. Cần đối chiếu nguồn sự thật về **số replicas kỳ vọng** hoặc service inventory.

### 9.2. `absent` phát hiện cả selector rỗng

```promql
absent(up{job="checkout"})
```

trả một phần tử value 1 nếu instant vector selector rỗng; nếu còn bất kỳ series nào, `absent` trả vector rỗng. Ngược lại:

```promql
count(up{job="checkout"})
```

trả số lượng khi có series, nhưng **cũng rỗng** nếu không có input.

Vì vậy, nếu job **bắt buộc phải luôn có target**, một alert dùng `absent(up{job="checkout"})` có thể bắt trường hợp biến mất hoàn toàn mà `up == 0` bỏ sót.

Nếu chỉ một trong ba target biến mất, `absent(up{job="checkout"})` vẫn rỗng vì còn hai target. Muốn kiểm tra thiếu replica cần nguồn expected count đáng tin cậy và nhãn đối chiếu, chẳng hạn kube-state-metrics khi đã triển khai.

### 9.3. Sample zero khác sample đã stale

| Tình trạng | `up` trong instant query | Ảnh hưởng lên aggregation |
| --- | --- | --- |
| Target active, scrape thành công | Có sample 1 | `count` tính 1; `group` tạo nhóm |
| Target active, scrape thất bại | Có sample 0 | `count` vẫn tính 1; `group` vẫn tạo nhóm |
| Target không còn trong discovery | Có thể không còn series hiện hành | Không đóng góp vào count/group/count_values |
| Job chưa có target nào | Selector rỗng | Các aggregations không tạo row 0 |
| Input chỉ chứa các sample zero | Có phần tử | `count` vẫn đếm; `group` vẫn trả 1 |

Khi `count` giảm hoặc một nhóm biến mất, kiểm tra **Service Discovery**, **Targets**, `/api/v1/targets?state=any` và log scrape; không chỉ xem biểu đồ Grafana.

### 9.4. Không dùng fallback zero để che trạng thái missing

Có thể thấy công thức:

```promql
count(up{job="checkout"}) or vector(0)
```

Nó có thể hữu ích khi một widget thật sự muốn hiển thị số 0 cho **một job đã biết** trong trường hợp không có series. Tuy nhiên đây là toán tử tập hợp `or`, không thuộc `count`, và output fallback có tập nhãn khác nếu bạn không tự xây nhãn phù hợp.

Nếu pipeline scrape/Prometheus query bị lỗi, hiển thị zero một cách mặc định có thể khiến người xem tưởng là “không có instance hợp lệ” thay vì “không thể truy vấn dữ liệu”. Chỉ dùng fallback khi phân biệt đủ các tình huống và có giám sát nguồn độc lập.

## 10. Native histogram và classic histogram: đếm series khác đếm quan sát

Prometheus hiện đại có **float samples** và **native histogram samples**. Theo tài liệu chính thức, cả `count`, `group` và `count_values` đều hỗ trợ native histogram samples.

### 10.1. Native histogram là một phần tử instant vector

Một native histogram có thể chứa thống kê của hàng nghìn observations, nhưng tại một thời điểm đánh giá nó là **một phần tử** của instant vector.

```promql
count(http_request_duration_seconds)
```

đếm số native histogram **series** hiện có, không phải tổng số requests đã được ghi nhận bên trong chúng.

Muốn đọc **count của các quan sát trong native histogram**:

```promql
histogram_count(http_request_duration_seconds)
```

Muốn tốc độ số quan sát/giây của native histogram Counter:

```promql
sum by (job) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
```

Công thức chỉ đúng nếu metric `http_request_duration_seconds` thực sự chứa native histogram Counter samples tương thích.

### 10.2. Classic histogram tạo nhiều float series theo `le`

Giả sử:

```text
http_request_duration_seconds_bucket{job="api",le="0.1"}  20
http_request_duration_seconds_bucket{job="api",le="0.5"}  90
http_request_duration_seconds_bucket{job="api",le="+Inf"} 100
http_request_duration_seconds_count{job="api"}           100
http_request_duration_seconds_sum{job="api"}             18
```

```promql
count(http_request_duration_seconds_bucket{job="api"})
```

trả 3 vì có ba bucket float series, **không phải 100 requests**.

Để tính tốc độ quan sát/giây từ classic histogram:

```promql
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

Đừng dùng `count_values` của các bucket values để tính latency quantile. Hãy dùng `histogram_quantile` trên các bucket rates theo đúng ngữ nghĩa histogram.

### 10.3. `count_values` hỗ trợ native histogram nhưng dễ tốn cardinality

Với histogram samples, `count_values("shape_value", metric)` dùng biểu diễn chuỗi rút gọn của **histogram sample** làm giá trị nhãn đầu ra.

Các histogram liên tục biến đổi theo thời gian khiến giá trị nhãn rất đa dạng. Do đó, ghi kết quả vào recording rule thường **không phù hợp** vì có thể tạo rất nhiều series có nhãn dài và không ổn định. Hãy dùng các hàm histogram chuyên biệt nếu muốn thống kê phân bố.

`group by(service)(native_histogram_metric)` chỉ trả value 1 cho mỗi service **có ít nhất một sample**, không chứng minh chất lượng latency/throughput.

## 11. Cardinality: đo theo phạm vi và tránh tạo nhãn mới từ float ngẫu nhiên

Một metric có bốn chiều:

- 20 instances
- 15 routes
- 5 HTTP status groups
- 4 methods

có thể tạo tối đa **20 × 15 × 5 × 4 = 6.000 series**, nếu mọi tổ hợp thực sự xuất hiện. Nếu thêm nhãn `request_id` với rất nhiều giá trị, số series có thể tăng mạnh.

### 11.1. Khảo sát bằng `count` và `group`

```promql
# Số series của một metric, theo từng service.
count by (service) (
  http_requests_total{job="checkout"}
)

# Số series theo instance, hỗ trợ phát hiện instance sinh quá nhiều labelsets.
count by (instance) (
  http_requests_total{job="checkout"}
)

# Số series theo route.
count by (route) (
  http_requests_total{job="checkout"}
)

# Số cặp (service, route) khác nhau có dữ liệu.
count(
  group by (service, route) (
    http_requests_total{job="checkout"}
  )
)
```

Những biểu thức trên đếm **những series hiện hành trong phạm vi metric đã chọn**, không phải tất cả series trong TSDB.

### 11.2. Đừng dùng `count_values` trên Gauge biến thiên liên tục

Ví dụ cần thận trọng:

```promql
count_values("memory_bytes_seen", process_resident_memory_bytes)
```

Mỗi instance có thể có giá trị bytes khác nhau ở từng scrape, làm output tạo **nhãn mới theo giá trị memory**. Nếu ghi thành recording rule hoặc dùng làm thông tin dashboard lâu dài, nó có thể tăng cardinality/churn và khó diễn giải.

Để biết số process samples đang có:

```promql
count by (job) (process_resident_memory_bytes)
```

Để biết mức memory trung bình/cao nhất:

```promql
avg by (job) (process_resident_memory_bytes)
max by (job) (process_resident_memory_bytes)
```

Đây là những câu hỏi khác nhau; chọn aggregation theo ý định thay vì áp `count_values` lên mọi metric.

### 11.3. `prometheus_tsdb_head_series` không đồng nghĩa `count(metric)`

`prometheus_tsdb_head_series` là metric nội bộ theo dõi số series trong head của một Prometheus TSDB. Nó có phạm vi và thời điểm lifecycle riêng, có thể tính cả series không còn trong instant vector của một selector cụ thể.

- `count(up)`: số series `up` có mặt ở thời điểm query.
- `count(http_requests_total)`: số series `http_requests_total` có mặt trong selector tương ứng.
- `prometheus_tsdb_head_series`: số series trong TSDB head của server, không giới hạn một metric name.
- Danh sách targets trong Service Discovery: số địa chỉ từ cơ chế discovery, có thể gồm target drop và không được scrape.

Đừng báo “tổng cardinality của Prometheus” bằng `count(up)`. Với nhu cầu toàn TSDB, dùng các metric/biện pháp profiling phù hợp và ghi rõ scope.

## 12. Ứng dụng trong service discovery và hệ thống nhiều instance

Các phép đếm trở nên hữu ích khi được kết hợp với nhãn từ static/file/HTTP/Kubernetes service discovery và target relabeling.

### 12.1. Quan sát số target đang có theo môi trường

```promql
count by (env, job) (up)
```

Biểu thức tạo một sample cho mỗi cặp `(env,job)` có ít nhất một target được Prometheus biết đến. Nếu một target bị `drop` trong `relabel_configs`, nó không có `up` và không đóng góp vào count, dù có thể vẫn thấy trong danh sách dropped targets qua API.

Khi nghi ngờ thiếu target, đối chiếu:

- Response của HTTP SD hoặc file target list, nếu dùng nguồn đó.
- Phần Service Discovery/Targets trong Prometheus.
- `/api/v1/targets?state=any` để xem active và dropped targets.
- `up` per instance sau scrape.

Nếu chỉ cần biết **những service nào đang có ít nhất một target** mang nhãn `service` không rỗng, không cần đếm số targets:

```promql
group by (service) (up{service!=""})
```

Output trả một sample giá trị `1` cho mỗi service có dữ liệu, **kể cả khi tất cả targets trong service có `up=0`**. Nó là tín hiệu hiện diện của nhóm, không phải kiểm tra sức khỏe. Khi cần tìm service có ít nhất một target scrape thành công, thêm bộ lọc `up{service!=""} == 1` trước `group`. Nếu discovery không gắn nhãn `service`, truy vấn trên sẽ không tìm thấy target; hãy xác minh nhãn thực qua API.

### 12.2. Phân bố trạng thái scrape theo zone

```promql
count_values by (zone) (
  "scrape_value",
  up{job="node-exporter"}
)
```

Khi có nhãn `zone` và các sample `up` mang value 0/1, output phân bố số target thành công/thất bại theo zone. Nếu một zone không có **bất kỳ target** nào, sẽ **không có row** cho zone đó.

`group by(zone)(up)` cũng chỉ liệt kê những zones đang có ít nhất một series. Nếu muốn xác minh mọi zone bắt buộc đều có exporter, cần danh sách zones kỳ vọng từ hệ thống khác.

### 12.3. Số service phân biệt có metrics theo namespace

```promql
count by (namespace) (
  group by (namespace, service) (
    up{namespace!=""}
  )
)
```

Điều kiện: `up` đã được gắn nhãn `namespace` và `service` nhất quán. Nếu service chỉ tồn tại ở nhãn `app` hoặc các tên tương đương, phải sửa selector theo dữ liệu thực.

Bước `group` tạo **một phần tử cho mỗi cặp namespace–service** có data. Bước `count` đếm các cặp ấy theo namespace. Kết quả **không** cho biết service đang healthy; các target `up=0` vẫn làm nhóm xuất hiện.

Muốn giới hạn ở những nhóm **có target scrape thành công**:

```promql
count by (namespace) (
  group by (namespace, service) (
    up{namespace!=""} == 1
  )
)
```

Nhóm chỉ DOWN không còn phần tử sau bộ lọc, nên không được đếm.

### 12.4. Phân bố phiên bản sau rollout Spring Boot

Giả sử mỗi Spring Boot instance có một series info:

```text
app_build_info{service="checkout",instance="a",version="2.4.0"} 1
app_build_info{service="checkout",instance="b",version="2.4.0"} 1
app_build_info{service="checkout",instance="c",version="2.5.0"} 1
```

Muốn đếm những series theo **label version**:

```promql
count by (service, version) (
  app_build_info{service="checkout"}
)
```

Kết quả: phiên bản `2.4.0` có hai series, `2.5.0` có một series.

Truy vấn `count_values("v", app_build_info)` sẽ chỉ thấy giá trị sample 1 với tần suất 3, **không biết hai phiên bản** vì phiên bản được gắn ở label. Khi muốn biết rollout đã hoàn tất chưa, phải so sánh phân bố này với mục tiêu release và số replicas mong đợi.

### 12.5. Khảo sát số series theo route, không phải request rate

```promql
count by (route) (
  http_requests_total{service="checkout"}
)
```

đếm số bộ nhãn chứa từng route. Nhưng:

```promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

mới là tốc độ request/giây. Hai truy vấn có thể tạo cùng tập nhãn output nhưng **đơn vị và ý nghĩa hoàn toàn khác nhau**. Đặt tiêu đề và đơn vị của panel Grafana sao cho người đọc không nhầm.

## 13. Recording rules, alerting rules và Grafana

### 13.1. Recording rules lưu số series theo job

Ví dụ:

```yaml
groups:
  - name: scrape-target-inventory
    interval: 30s
    rules:
      - record: job:target_series:count
        expr: count by (job) (up)

      - record: job:targets_up:count
        expr: sum by (job) (up)

      - record: job:targets_down:count
        expr: sum by (job) (up == bool 0)

      - record: job:has_target:group
        expr: group by (job) (up)
```

Đây là các biểu thức cho những target hiện có `up`. `job:target_series:count` cho số series `up` theo job, trong khi `job:targets_up:count` và `job:targets_down:count` dùng ngữ nghĩa 0/1 của `up`.

**Chi phí và giới hạn:**

- Các recording rules ghi series mới vào TSDB theo `interval` của nhóm; không mặc định tạo rules cho mọi phép tổng hợp đơn giản.
- Các series của một job đã biến mất khỏi input có thể ngừng được phát ra, không tạo row zero cho job.
- Không đặt tên chung chung như `target_count` mà không nêu scope và ý nghĩa; dùng naming convention thống nhất và mô tả alert/panel.

Kiểm tra quy tắc bằng `promtool check rules <file>` khi triển khai thực tế, và bảo đảm file rule được load trong `prometheus.yml`. Ví dụ trên chỉ minh họa nội dung YAML group, chưa bao gồm cấu hình toàn bộ Prometheus/Alertmanager.

### 13.2. Cảnh báo một target down khác mất hoàn toàn job

```yaml
groups:
  - name: scrape-presence
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Target checkout {{ $labels.instance }} không scrape được"

      - alert: CheckoutJobMissing
        expr: absent(up{job="checkout"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Không còn target checkout nào được Prometheus quan sát"
```

- Alert `CheckoutTargetDown` chỉ có element khi **target còn trong discovery nhưng scrape fail**.
- Alert `CheckoutJobMissing` phát hiện khi **không còn bất kỳ `up` series nào** của job.
- Một target biến mất trong ba target chưa chắc được hai alert trên phát hiện. Đó là bài toán **expected inventory**, không phải chỉ dùng `count` mà biết ngay.

### 13.3. Cảnh báo số lượng tối thiểu

Nếu chính sách nghiệp vụ quy định checkout phải có ít nhất ba targets đang được biết:

```promql
count(up{job="checkout"}) < 3
```

Khi có một hoặc hai target, điều kiện trả một phần tử đúng. Nhưng khi **không còn target nào**, `count` có thể trả vector rỗng, khiến điều kiện **không có element để alert**.

Vì vậy phải có cách bắt trường hợp không có input:

```promql
absent(up{job="checkout"})
```

hoặc so sánh với inventory kỳ vọng được materialize thành metric phù hợp. Trong ví dụ tối giản này, nên dùng **hai alert rules bổ sung**: một cho `count < 3`, một cho `absent`. Khi triển khai thực tế cần quyết định cách dedup/routing và điều kiện khác nhau cho từng môi trường.

### 13.4. Dashboard Grafana: chọn bảng, stat hay time series

| Câu hỏi hiển thị | Query phù hợp | Dạng hiển thị |
| --- | --- | --- |
| Số targets đang biết theo job | `count by(job)(up)` | Table/Stat |
| Số target UP theo job | `sum by(job)(up)` | Table/Stat |
| Số target DOWN bao gồm zero cho job hiện có | `sum by(job)(up==bool 0)` | Table |
| Phân bố UP/DOWN theo job | `count_values by(job)("scrape_value",up)` | Bảng hoặc stacked bar theo label `scrape_value` |
| Danh sách service đang có metrics | `group by(service)(up)` | Table (value 1) |
| Phân bố series theo HTTP route | `count by(route)(http_requests_total)` | Top table |
| Request rate theo route | `sum by(route)(rate(http_requests_total[5m]))` | Time series |

Nếu một dòng biến mất khỏi table, không vội áp chế độ “No data → 0”. Hãy xác định đó là tình huống hợp lệ (không còn instance) hay dấu hiệu discovery/scrape/query có vấn đề.

**Range query:** Grafana có thể chạy cùng biểu thức tại nhiều timestamps. `count by(job)(up)` lúc đó là **chuỗi biến động số target được biết theo thời gian**, không phải “tổng số target từng xuất hiện trong cả khoảng”. Một series của job có thể biến mất hoặc quay lại qua các steps.

## 14. Lab tối giản chạy ngay trên Prometheus

Lab này không yêu cầu dựng exporter mới. Bạn có thể dùng một Prometheus đang scrape chính nó hoặc một vài targets khác.

### 14.1. Tạo target tự scrape nếu cần

Ví dụ `prometheus.yml` cho một môi trường lab, **không thay thế cấu hình đang chạy** nếu đã có jobs:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Nếu Prometheus chạy trong container, `127.0.0.1:9090` nằm trong network namespace **của chính container Prometheus**. Tự scrape cổng 9090 của cùng process có thể hoạt động nếu server lắng nghe địa chỉ phù hợp; còn nếu chạy trong VM/container khác, hãy kiểm tra topology thực.

Kiểm tra cấu hình bằng:

```bash
promtool check config prometheus.yml
```

Rồi khởi động/reload Prometheus theo quy trình của lab, mở mục Targets và đợi ít nhất một lần scrape thành công.

### 14.2. Thực hành với `up`

Chạy từng query trong Prometheus expression browser hoặc Grafana Prometheus datasource:

```promql
up

count(up)

count by (job) (up)

sum by (job) (up)

group by (job) (up)

count_values("observed", up)

count_values by (job) ("observed", up)
```

Nếu lab chỉ có một target `prometheus` healthy, bạn sẽ thấy `up=1`, `count(up)=1`, `group by(job)(up)` cho một row `prometheus=1` và `count_values` cho bucket observed=1 có count 1. Nếu có nhiều targets, kết quả phụ thuộc toàn bộ các targets hiện diện.

### 14.3. Tạo DOWN target có kiểm soát

Có thể thêm một địa chỉ **loopback lab** mà chắc chắn không có service lắng nghe, ví dụ:

```yaml
scrape_configs:
  - job_name: demo-down
    scrape_interval: 15s
    static_configs:
      - targets:
          - "127.0.0.1:19999"
```

Đây là ví dụ **bổ sung một job vào danh sách `scrape_configs` đang có**, không phải tạo lại khóa root thứ hai. Chỉ làm trong môi trường lab; xác nhận cổng 19999 chưa có service nào trước khi thử.

Sau khi reload và scrape thất bại:

```promql
up{job="demo-down"}

count by (job) (up{job="demo-down"})

count by (job) (up{job="demo-down"} == 0)

sum by (job) (up{job="demo-down"} == bool 0)

group by (job) (up{job="demo-down"})

group by (job) (up{job="demo-down"} == 1)
```

Kỳ vọng cho target `demo-down`:

- `up=0`, nhưng `count=1` vì target vẫn là một phần tử.
- `count(up==0)=1` và `sum(up==bool 0)=1`.
- `group(up)=1` dù target down.
- `group(up==1)` **rỗng** vì không có target healthy.

Sau đó gỡ job `demo-down` khỏi file cấu hình lab và reload. Khi sample `up` không còn hiện hành, `count(up{job="demo-down"})` có thể trở thành vector rỗng, không phải sample zero. Đây là khác biệt giữa **target DOWN** và **target bị loại khỏi discovery**.

### 14.4. Một bộ mẫu giả lập hoàn toàn trong PromQL

Nếu không muốn sửa cấu hình hoặc phụ thuộc vào `up` thực, dùng `vector()` và `label_replace()` để tạo **ba series tổng hợp** chỉ trong query. Các biểu thức dưới đây không ghi thêm metrics vào TSDB.

Biểu thức tạo ba series `instance` với values 1, 0, 1:

```promql
label_replace(vector(1), "instance", "demo-a", "__name__", ".*")
or
label_replace(vector(0), "instance", "demo-b", "__name__", ".*")
or
label_replace(vector(1), "instance", "demo-c", "__name__", ".*")
```

Trong những biểu thức này, `label_replace` đặt nhãn `instance` với giá trị hằng bằng cách match chuỗi rỗng của nhãn `__name__` không có trên `vector()`. Operator tập hợp `or` nối các instant vectors có các bộ nhãn khác nhau; nếu cả ba element hiện diện, kết quả gồm ba series.

Để xem tần suất sample values từ chính vector tổng hợp ấy:

```promql
count_values(
  "observed",
  (
    label_replace(vector(1), "instance", "demo-a", "__name__", ".*")
    or
    label_replace(vector(0), "instance", "demo-b", "__name__", ".*")
    or
    label_replace(vector(1), "instance", "demo-c", "__name__", ".*")
  )
)
```

Kỳ vọng hai output: `{observed="1"} 2` và `{observed="0"} 1`. Điều này không cần Python, HTTP exporter hoặc một dataset bên ngoài.

Muốn đếm số element trong tập này:

```promql
count(
  label_replace(vector(1), "instance", "demo-a", "__name__", ".*")
  or label_replace(vector(0), "instance", "demo-b", "__name__", ".*")
  or label_replace(vector(1), "instance", "demo-c", "__name__", ".*")
)
```

kết quả là **3**, không phải 2, bởi phần tử có value 0 vẫn được tính.

### 14.5. Kiểm tra HTTP API

Với Prometheus lab trên cổng 9090:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count by (job) (up)'
```

Response thành công chứa `data.resultType="vector"`. Mỗi phần tử trong `data.result` có `metric` (các labels sau aggregation) và `value` (timestamp + số đếm biểu diễn thành chuỗi).

Một query trả thành công với `result: []` **khác** lỗi HTTP/query parse hoặc query timeout. Trước khi biến output API thành cảnh báo, cần kiểm tra trạng thái thành công của response và cả việc result rỗng.

## 15. Bài tập tính tay: hiểu từng dạng phân bố

Giả sử tại **một thời điểm đánh giá**, metric `demo_instance_state` có bảy series:

| `env` | `job` | `instance` | Sample value |
| --- | --- | --- | ---: |
| prod | api | api-a | 1 |
| prod | api | api-b | 1 |
| prod | api | api-c | 0 |
| staging | api | api-d | 2 |
| prod | db | db-a | 1 |
| prod | db | db-b | 0 |
| staging | db | db-c | 2 |

Đây là **dataset giả định**, không phải metric có sẵn trong Prometheus. Hãy làm bằng bảng trước khi thử mô phỏng bằng exporter hoặc một biểu thức PromQL tương đương.

### 15.1. Đếm tổng số phần tử

```promql
count(demo_instance_state)
```

**Đáp án:** 7. Mỗi hàng trong dataset là một series có sample tại thời điểm đánh giá, dù giá trị là 0, 1 hoặc 2.

### 15.2. Đếm theo job

```promql
count by (job) (demo_instance_state)
```

**Đáp án:**

```text
{job="api"} 4
{job="db"}  3
```

Những giá trị sample không tham gia tính số đếm, ngoài việc cho biết series đang có phần tử.

### 15.3. Đếm theo environment và job

```promql
count by (env, job) (demo_instance_state)
```

**Đáp án:**

```text
{env="prod",job="api"}      3
{env="staging",job="api"}   1
{env="prod",job="db"}       2
{env="staging",job="db"}    1
```

### 15.4. Đánh dấu nhóm có tồn tại

```promql
group by (env) (demo_instance_state)
```

**Đáp án:**

```text
{env="prod"}    1
{env="staging"} 1
```

`prod` có năm series và `staging` có hai series, nhưng `group` trả 1 cho cả hai nhóm.

### 15.5. Đếm theo các giá trị sample

```promql
count_values("state", demo_instance_state)
```

**Đáp án:**

```text
{state="0"} 2
{state="1"} 3
{state="2"} 2
```

Số 0 xuất hiện hai lần, số 1 ba lần và số 2 hai lần.

### 15.6. Phân bố sample theo job

```promql
count_values by (job) ("state", demo_instance_state)
```

**Đáp án:**

```text
{job="api",state="0"} 1
{job="api",state="1"} 2
{job="api",state="2"} 1
{job="db",state="0"}  1
{job="db",state="1"}  1
{job="db",state="2"}  1
```

### 15.7. Đếm các môi trường có ít nhất một instance state=1

```promql
count(group by (env) (demo_instance_state == 1))
```

**Đáp án:** 1, vì chỉ `prod` có series value 1. `staging` chỉ có hai samples value 2.

Nếu dùng `demo_instance_state == bool 1`, cả `prod` lẫn `staging` vẫn có elements (một số value 0 sau so sánh), và kết quả có thể thành 2: đây là bẫy rất thường gặp với `group`.

### 15.8. Câu hỏi nâng cao: khi xóa cả hai series staging

Giả sử service discovery không còn hai instances `api-d` và `db-c`, nên chúng không có sample hiện hành.

Dự đoán:

- `count(demo_instance_state)` giảm từ 7 xuống **5**.
- `group by(env)(demo_instance_state)` chỉ còn `{env="prod"} 1`; **không có** `{env="staging"} 0`.
- `count_values("state", demo_instance_state)` không còn bucket `state="2"`, bởi không có sample value 2; nó không giữ lại bucket có tần suất zero.
- Nếu môi trường staging **bắt buộc** phải chạy, cần đối chiếu inventory/cấu hình kỳ vọng, không chỉ nhìn những nhóm đang có sample.

## 16. Xử lý sự cố và những biểu thức dễ hiểu sai

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra hoặc sửa |
| --- | --- | --- |
| `count(up)` lớn hơn số target UP | `count` tính cả sample `up=0` | Dùng `sum(up)` để đếm targets UP trong những series đang biết |
| `count by(job)(up==0)` không có row cho job khỏe | So sánh thường lọc hết series không DOWN | Dùng `sum by(job)(up==bool 0)` nếu muốn zero cho job có targets |
| `count by(job)(up==bool 0)` đếm tất cả targets | `bool` trả cả sample 0 lẫn 1 | Muốn DOWN: `sum by(job)(up==bool 0)` |
| `group by(job)(up)` trả 1 dù mọi target DOWN | Group chỉ xét **hiện diện** | Dùng `group by(job)(up==1)` nếu muốn có target UP |
| `group by(job)(up==bool 1)` vẫn có nhóm toàn DOWN | `bool` giữ phần tử value 0 | Bỏ `bool` để lọc phần tử không đạt |
| `count(metric)` không trả 0 khi selector rỗng | Aggregation trên vector rỗng không tạo một sample zero | Phân biệt “No data” với zero; cân nhắc `absent(...)` hoặc inventory |
| `count_values("version", build_info)` chỉ có `version="1"` | Version thật là **label**, sample `build_info` đều là 1 | Dùng `count by(version)(build_info)` |
| `count_values("v", memory_bytes)` tạo nhiều hàng kỳ lạ | Mỗi float value khác nhau thành label | Không dùng trên Gauge liên tục; chọn count/avg/max/histogram |
| `count by(job)(http_requests_total)` không tương quan traffic | Nó đếm các labelsets, không đọc mức tăng Counter | Dùng `sum by(job)(rate(...[5m]))` |
| `count without(instance)(metric)` có quá nhiều hàng | Các labels khác vẫn được giữ | Dùng `count by(job,env)(metric)` nếu chỉ cần hai chiều |
| Sau rollout số series tăng gấp đôi | Đổi nhãn, thêm collectors hoặc scrape trùng | Kiểm tra labels, Targets, series count và cấu hình jobs |
| Sau scale down count giảm nhưng `up=0` không xuất hiện | Target đã bị gỡ khỏi discovery, không còn scrape | So sánh Service Discovery/Targets với expected replicas |
| `count(metric[5m])` báo lỗi kiểu | Range vector đưa trực tiếp vào aggregation | Dùng `count_over_time(metric[5m])` để đếm samples, hoặc instant-vector function |
| `count_values` trên native histogram tạo nhãn rất dài | Biểu diễn sample histogram thành label | Dùng histogram functions; tránh ghi dạng này vào recording rule |
| `group` ra 1, Grafana ghi “Healthy” dù service DOWN | Dùng sai tên panel/ý nghĩa của 1 | Đổi tên thành “Group present”, kết hợp query `up` |
| Một query rất chậm khi dùng `count` toàn bộ metric | Selector quá rộng, cardinality cao | Giới hạn job/service/namespace, giám sát query load |
| Dữ liệu có vẻ 0 nhưng API trả `result: []` | Zero được suy từ giao diện, không phải sample thật | Xem raw Prometheus query response |
| Số target trong `count(up)` khác số discovery API | Target drop, target chưa scrape, staleness và phạm vi khác nhau | Đối chiếu active/dropped targets và query timestamp |

### 16.1. Runbook điều tra theo thứ tự

1. **Viết rõ đơn vị cần đếm:** số targets, series, groups, giá trị sample, HTTP requests hay observations trong histogram.
2. **Chạy selector gốc:** `up{job="..."}`, `app_build_info` hoặc metric phù hợp để xem labels và sample values.
3. **Kiểm tra phạm vi:** `job`/`namespace`/`service`/`env` đã được chọn đúng chưa? Có nhãn khác làm tách nhóm không?
4. **Phân biệt loại toán tử:** `count`/`group` chỉ xét hiện diện; `count_values` xét sample value; `sum` cộng sample values.
5. **Kiểm tra điều kiện so sánh:** `== 0` lọc khác `== bool 0`. Đừng dùng `count` sau `bool` khi muốn đếm những phần tử đúng.
6. **Xem zero, empty và stale:** target DOWN có `up=0`; target bị gỡ có thể không còn series. Đừng gắn “0” vào một vector rỗng nếu chưa biết nguyên nhân.
7. **Kiểm tra kiểu sample:** classic histogram bucket floats và native histogram object có ý nghĩa khác biệt khi đếm observations.
8. **Đối chiếu với nguồn sự thật:** số Pod/replicas mong đợi, service discovery, target relabeling và exporter health.
9. **Giới hạn tải:** tránh wildcard selectors rất lớn hoặc ghi `count_values` các số thực liên tục thành recording rules.
10. **Đọc raw output:** kiểm tra labels, `value`, query error/warnings và thời điểm đánh giá trước khi gắn màu/trạng thái ở Grafana.

### 16.2. Câu hỏi thường gặp

**Hỏi:** `count by(job)(up)` có cho biết “bao nhiêu instance đang chạy” không?

**Đáp:** Nó cho biết số **series `up` của targets đang được Prometheus biết** theo job tại thời điểm query. Một target có thể có `up=0`, một process chạy nhưng không được discovery, hoặc một job scrape trùng một endpoint. Để khẳng định số instances đang chạy cần thêm kiểm tra backend/orchestrator.

**Hỏi:** `group by(job)(up)` có tương đương `count by(job)(up)>0` không?

**Đáp:** Với nhóm đang có samples, cả hai có thể trả một series cho biết nhóm tồn tại, nhưng **values khác nhau**: `group` luôn trả 1; so sánh mặc định `count>0` giữ giá trị count của nhóm (ví dụ 3), chứ không đổi thành 1. Dùng `count by(job)(up) > bool 0` nếu muốn 1/0 theo nhóm đã có input.

**Hỏi:** Vì sao `count_values` có nhãn mới tên do mình tự chọn?

**Đáp:** Tên nhãn đó giữ **biểu diễn chuỗi của sample value** để phân biệt các buckets kết quả, ví dụ `observed="0"`, `observed="1"`. Nó không đọc một nhãn nguồn có tên `observed`. Khi cần phân bố một **label nguồn**, dùng `count by(label)(metric)`.

**Hỏi:** Có thể dùng `count` để tính số sample trong 1 giờ không?

**Đáp:** Không trực tiếp. `count` xử lý instant vector; `count_over_time(metric[1h])` đếm số sample trong cửa sổ theo từng series. Nếu cần tổng số samples của nhiều series, có thể tổng hợp kết quả `count_over_time` thêm một lần, nhưng đó là câu hỏi khác “bao nhiêu time series hiện có”.

**Hỏi:** `count(metric)` có phải cardinality của TSDB không?

**Đáp:** Không. Nó chỉ đếm output của một instant-vector selector; các series cũ, không còn hiện hành hoặc của metrics khác không được tính. Quan sát TSDB bằng các công cụ/metrics chuyên biệt.

## 17. Checklist trước khi dùng ba aggregation operators

- [ ] Xác định câu hỏi là **đếm series**, **đếm tần suất sample values** hay **đánh dấu nhóm hiện diện**.
- [ ] Xác minh metric nguồn, kiểu instant vector và bộ labels có thật.
- [ ] Hiểu `count` tính cả phần tử mang value 0 và native histogram samples.
- [ ] Hiểu `group` trả value **1** cho nhóm có data, không phải số lượng hoặc sức khỏe.
- [ ] Hiểu `count_values` nhóm theo **sample value**, không theo label source.
- [ ] Với phân bố phiên bản nằm trong label, dùng `count by(version)` chứ không dùng `count_values` trên metric info luôn bằng 1.
- [ ] Chọn `by(...)` để giữ đúng các nhãn output mong muốn hoặc `without(...)` khi thực sự hiểu các nhãn còn lại.
- [ ] Đã kiểm tra điều kiện lọc `up==0` khác `up==bool 0`; không vô tình đếm cả targets healthy.
- [ ] Không gọi `count(up)` là số targets UP; so sánh thêm `sum(up)` hoặc filter theo `up==1`.
- [ ] Không hiểu vector rỗng là sample 0; có chính sách nhận diện missing target/metric.
- [ ] Với job bắt buộc, có kiểm tra `absent(...)` hoặc expected inventory, không chỉ nhìn `group`/`count`.
- [ ] Đã phân biệt count trên classic histogram buckets với số observations và native histogram `histogram_count`.
- [ ] Không dùng `count_values` trên float liên tục hoặc histogram representation làm nhãn recording rule nếu có nguy cơ churn.
- [ ] Khi tổng hợp Counter, không dùng `count` để tính request rate; dùng `rate` trước `sum` khi mục tiêu là throughput.
- [ ] Đã kiểm tra `/api/v1/targets?state=any`, Service Discovery và labels của `up` trước khi kết luận thiếu target.
- [ ] Đã kiểm tra raw query kết quả và test cả trường hợp sample 0, input rỗng, target down, target bị gỡ.
- [ ] Đã giới hạn selector đủ hẹp để tránh truy vấn cardinality lớn và query timeout.
- [ ] Với Grafana, đặt tiêu đề đúng: “series hiện diện”, “tần suất giá trị”, “nhóm tồn tại”, không gắn nhãn “Healthy” tùy tiện.
- [ ] Với recording/alerting rules, đánh giá chi phí TSDB, giá trị zero/missing và hành vi `for` trước khi đưa lên production.

## 18. Tài liệu tham khảo

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): định nghĩa chính thức của `count`, `count_values`, `group`, `by`, `without` và `bool`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types, staleness, lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `count_over_time`, `histogram_count`, `rate`, `absent` và `label_replace`.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): các ví dụ count series theo labels.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): ngữ nghĩa các phép tổng hợp trên histogram samples.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/targets` và kiểu output khi vector rỗng.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế nhãn và ảnh hưởng của cardinality.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): đặt tên output và điều kiện tạo time series mới.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): biểu thức, `for` và tình huống alert bị mất input.
