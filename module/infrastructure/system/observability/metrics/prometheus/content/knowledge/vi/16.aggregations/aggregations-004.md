# topk, bottomk và giới hạn của thứ hạng thay đổi theo thời gian

## Mục tiêu bài học

Trong một hệ thống quan sát có hàng trăm máy chủ, Pod hoặc dịch vụ, người vận hành thường không muốn xem mọi time series trên cùng một biểu đồ. Hai câu hỏi quen thuộc là:

- **Máy nào đang tiêu thụ CPU nhiều nhất?**
- **Filesystem nào có tỷ lệ dung lượng khả dụng thấp nhất?**

PromQL cung cấp hai phép tổng hợp rất phù hợp cho kiểu truy vấn này: `topk(k, v)` lấy những phần tử có **giá trị lớn nhất**; `bottomk(k, v)` lấy những phần tử có **giá trị nhỏ nhất** từ một instant vector. Tuy nhiên, nhóm đứng đầu có thể thay đổi giữa hai lần đánh giá. Vì vậy **`topk(5, ...)` trong một range query không nhất thiết tạo ra một đồ thị chỉ có năm đường**.

Bài thuộc chương **Phép tổng hợp** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung kết nối việc thu thập metrics qua scrape, service discovery và relabeling với cách thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana và tối ưu hiệu năng/cardinality. Phạm vi tập trung vào ý nghĩa **xếp hạng tại một thời điểm**, giới hạn khi thứ hạng thay đổi theo thời gian, và cách chọn truy vấn đúng với mục đích dashboard hoặc cảnh báo.

Sau bài học, bạn có thể:

1. Viết `topk` và `bottomk`, giải thích chúng **giữ lại nhãn gốc của các phần tử được chọn**.
2. Dùng `by (...)` và `without (...)` để xếp hạng **độc lập trong từng nhóm**; phân biệt với `sum by (...)`.
3. Tạo Top N theo **giá trị hiện tại**, theo **tốc độ Counter** hoặc theo **tỷ lệ đã chuẩn hóa**.
4. Phân tích một bảng dữ liệu qua nhiều mốc và giải thích vì sao đồ thị range query có nhiều hơn `k` series.
5. Chọn cách thể hiện **Top N động theo từng bước** hoặc **Top N cố định theo tiêu chí cuối khoảng/xuyên suốt khoảng**.
6. Hiểu hiệu ứng của `step`, nhãn thay đổi, NaN, native histograms và những giá trị thiếu.
7. Tránh dùng Top N để vô tình bỏ sót cảnh báo hoặc tưởng rằng truy vấn đã giảm cardinality ingest.

## 1. Khởi đầu: Top N là phép chọn phần tử, không phải tính tổng

Giả sử tại **12:00** có năm Gauge về tải công việc:

```text
example_queue_depth{service="checkout",instance="a"} 90
example_queue_depth{service="checkout",instance="b"} 80
example_queue_depth{service="checkout",instance="c"} 70
example_queue_depth{service="checkout",instance="d"} 60
example_queue_depth{service="checkout",instance="e"} 40
```

Đây là dữ liệu **minh họa**. Truy vấn:

```promql
topk(2, example_queue_depth{service="checkout"})
```

chọn hai series có giá trị lớn nhất ở mốc này:

```text
example_queue_depth{service="checkout",instance="a"} 90
example_queue_depth{service="checkout",instance="b"} 80
```

Trong khi đó:

```promql
bottomk(2, example_queue_depth{service="checkout"})
```

chọn hai series nhỏ nhất:

```text
example_queue_depth{service="checkout",instance="e"} 40
example_queue_depth{service="checkout",instance="d"} 60
```

**Quan trọng:** `topk`/`bottomk` **không đổi** giá trị `90` thành hạng `1` hoặc `80` thành hạng `2`; chúng trả lại **giá trị metric gốc** của những phần tử được chọn. Tương tự, chúng không cộng chúng thành `170` hay lấy trung bình `85`.

### 1.1. Cú pháp

```promql
topk(k, instant_vector)
bottomk(k, instant_vector)

# Dạng có chia nhóm
topk by (group_label) (k, instant_vector)
bottomk by (group_label) (k, instant_vector)

# Dạng nhóm theo tất cả nhãn trừ các nhãn chỉ định
topk without (excluded_label) (k, instant_vector)
```

Trong các ví dụ cơ bản, `k` là số nguyên dương xác định số phần tử muốn giữ lại ở **mỗi nhóm**. Nếu một nhóm chỉ có ba phần tử hợp lệ nhưng đặt `k=5`, không có nghĩa Prometheus phải sinh thêm hai chuỗi giả: nhóm có thể trả tối đa ba phần tử. `k=1` dùng để chọn giá trị lớn nhất/nhỏ nhất **cùng các nhãn gốc tương ứng**.

### 1.2. Input và output

| Đặc điểm | `topk(k, v)` | `bottomk(k, v)` |
|---|---|---|
| Input | Một **instant vector** tại thời điểm đánh giá | Một **instant vector** |
| Tiêu chí | Giá trị sample float **lớn nhất** | Giá trị sample float **nhỏ nhất** |
| Output | Tập con tối đa `k` phần tử/nhóm | Tập con tối đa `k` phần tử/nhóm |
| Giá trị trả về | Giá trị sample gốc, **không phải số thứ hạng** | Giá trị sample gốc |
| Nhãn kết quả | **Giữ nguyên nhãn của từng series đã chọn** | **Giữ nguyên nhãn** |
| Có xử lý Counter reset? | Không; bản thân nó chỉ xếp hạng giá trị đầu vào | Không |
| Range query | Chọn lại thành viên ở **mỗi thời điểm đánh giá** | Tương tự |

Các phép tổng hợp `sum`, `avg` hay `count` thường tạo series mới có tập nhãn đã được giảm theo phép nhóm. `topk` và `bottomk` đặc biệt ở chỗ **chọn nguyên những phần tử đầu vào**, vì vậy labels gốc vẫn được giữ.

### 1.3. So sánh với `max`, `min`, `sort`

```promql
max(example_queue_depth{service="checkout"})

topk(1, example_queue_depth{service="checkout"})
```

`max` cho biết **mức cao nhất** nhưng thường không còn nhãn `instance` của phần tử cao nhất khi tổng hợp toàn bộ. `topk(1, ...)` trả lại **series của instance được chọn**, hữu ích khi phải biết “máy nào” đứng đầu.

`sort_desc(vector)` sắp xếp **toàn bộ** float samples theo giá trị giảm dần trong instant query, không phải phép chọn Top N. Nếu cần chỉ giữ năm phần tử, dùng `topk(5, v)` thay vì chỉ `sort_desc(v)`.

## 2. Xếp hạng một vector được tạo từ phép tính, không chỉ metric thô

Một input cho `topk` không bắt buộc là metric viết trần. Nó có thể là một biểu thức tạo **instant vector**, chẳng hạn `rate()`, tỷ lệ, phép toán số hay phép `sum by (...)`.

### 2.1. Top 5 instance theo request/giây

```promql
topk(
  5,
  sum by (job, instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
```

Cách đọc theo thứ tự:

1. Chọn các Counter `http_requests_total` của job checkout.
2. `rate(...[5m])` ước lượng request/giây cho **mỗi series**, có xử lý Counter reset.
3. `sum by (job, instance)` cộng các chiều như `method`, `route` và `status` thành tổng tốc độ request **mỗi instance**.
4. `topk(5, ...)` chọn tối đa năm **instance** có tốc độ cao nhất **tại thời điểm đánh giá**.

**Không dùng**:

```promql
topk(5, http_requests_total{job="checkout"})
```

nếu muốn biết “instance đang nhận nhiều request/giây nhất”. Giá trị Counter thô là **tổng tích lũy từ trước**, nên instance chạy lâu có thể đứng đầu dù lưu lượng hiện tại thấp. Ngoài ra, mỗi tổ hợp `instance,method,route,status` có thể đứng riêng trong bảng xếp hạng nếu chưa tổng hợp.

### 2.2. Top 5 filesystem theo tỷ lệ sử dụng

Ví dụ Node Exporter:

```promql
topk(
  5,
  1 -
  node_filesystem_avail_bytes{
    job="node-exporter",
    fstype!~"tmpfs|overlay"
  }
  /
  node_filesystem_size_bytes{
    job="node-exporter",
    fstype!~"tmpfs|overlay"
  }
)
```

Biểu thức `1 - avail/size` đo **tỷ lệ không còn khả dụng** tương ứng theo các series có bộ nhãn khớp. `topk` sau đó chọn các filesystem có tỷ lệ cao nhất. Các nhãn `device`, `mountpoint`, `instance` vẫn được giữ nếu phép chia khớp đúng theo nhãn.

**Điều kiện áp dụng:** xác minh metric và nhãn có thật, tránh filesystem ảo hoặc mounts lặp. Phải bảo đảm mẫu số lớn hơn 0 và hai vế thật sự chỉ cùng filesystem; không coi đây là phép đo chính xác tuyệt đối về tỷ lệ dung lượng “đã dùng” trong mọi filesystem. Giá trị `avail` có thể khác `size-used` trên một số loại filesystem vì reserved blocks, snapshot và cơ chế quota.

Nếu muốn tìm **năm filesystem còn ít phần trăm dung lượng khả dụng nhất**, cách trực tiếp hơn là:

```promql
bottomk(
  5,
  node_filesystem_avail_bytes{job="node-exporter"}
  /
  node_filesystem_size_bytes{job="node-exporter"}
)
```

Hai cách có thể liên quan qua phép biến đổi `1 - x`, nhưng phải dùng **cùng tập series hợp lệ** và xử lý mẫu số, mounts đúng với câu hỏi.

### 2.3. Top 3 máy CPU hoạt động mạnh

```promql
topk(
  3,
  sum by (instance) (
    rate(node_cpu_seconds_total{
      job="node-exporter",
      mode!="idle"
    }[5m])
  )
)
```

Kết quả xấp xỉ số **CPU cores không idle đang được dùng** mỗi giây, vì các mode và CPU của một instance được cộng lại. Đây **không phải** tỷ lệ 0–100% đã chuẩn hóa theo số CPU của host. Máy 64 cores có thể đứng đầu so với máy 4 cores dù tỷ lệ sử dụng tương đối thấp hơn.

Nếu cần xếp hạng theo **tỷ lệ bận so với số cores**, phải tính mẫu số phù hợp (ví dụ số CPU/cores đo được) trước khi `topk`. Chọn loại đại lượng đúng trước khi so sánh thứ hạng.

## 3. `by` và `without`: Top N **trong từng nhóm**

Giả sử lúc 12:00 có dữ liệu:

| `job` | `instance` | `example_queue_depth` |
|---|---|---:|
| api | api-a | 90 |
| api | api-b | 70 |
| api | api-c | 30 |
| worker | worker-x | 110 |
| worker | worker-y | 50 |
| worker | worker-z | 40 |

### 3.1. Không có `by`: toàn cục

```promql
topk(2, example_queue_depth)
```

Chỉ chọn **2 phần tử lớn nhất trong toàn bộ input**: `worker-x=110` và `api-a=90`.

### 3.2. Có `by(job)`: hai phần tử mỗi job

```promql
topk by (job) (2, example_queue_depth)
```

Kết quả gồm **4 series**:

| Nhóm | Series được giữ |
|---|---|
| api | api-a=90; api-b=70 |
| worker | worker-x=110; worker-y=50 |

Tương tự:

```promql
bottomk by (job) (2, example_queue_depth)
```

chọn hai phần tử nhỏ nhất **mỗi job**: api-c=30, api-b=70; worker-z=40, worker-y=50.

**Điểm rất dễ nhầm:** `topk by (job) (2, v)` **không** làm mất nhãn `instance` trong output như `sum by(job)(v)`. Với topk, `by` chỉ xác định **phân vùng dùng để xếp hạng**, còn những phần tử được chọn vẫn có toàn bộ nhãn gốc. Nhờ vậy có thể biết instance nào đứng đầu trong từng job.

### 3.3. `without(instance)` có nghĩa gì?

```promql
topk without (instance) (2, example_queue_depth)
```

Prometheus tạo các nhóm theo **mọi nhãn còn lại sau khi loại `instance` khỏi khóa nhóm**, rồi lấy tối đa hai phần tử trong **mỗi nhóm**. Nó **không** xóa nhãn `instance` khỏi các output series được giữ.

Ví dụ nếu input ngoài `job` và `instance` còn có `environment`, `region`, `route`, thì các nhóm có thể được phân chia theo cả những nhãn này. Kết quả **không nhất thiết** bằng `topk by(job)`.

### 3.4. Bao nhiêu series có thể trả khi dùng nhóm?

Giả sử có 10 job, mỗi job có ít nhất 5 instance:

```promql
topk by (job) (3, some_metric)
```

có thể trả **30 series tại một thời điểm**, vì mỗi job được xếp hạng riêng. Tham số `3` giới hạn **số phần tử mỗi nhóm**, **không phải 3 cho toàn bộ query**.

Để lấy Top 3 job theo **tổng request rate** thay vì Top 3 instance trong mỗi job:

```promql
topk(
  3,
  sum by (job) (
    rate(http_requests_total[5m])
  )
)
```

`sum by(job)` trước tạo **một giá trị cho mỗi job**, rồi `topk` xếp hạng các job đó. Đổi thứ tự phép tính thường đổi hoàn toàn câu hỏi.

## 4. Điều quan trọng nhất: thứ hạng thay đổi theo thời gian

### 4.1. Một bảng nhiều thời điểm

Giả sử có năm instance cùng xuất một Gauge, và ta quan sát ba mốc:

| Instance | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| A | 90 | 20 | 88 |
| B | 80 | 110 | 15 |
| C | 70 | 60 | 100 |
| D | 60 | 100 | 50 |
| E | 40 | 50 | 70 |

Với biểu thức:

```promql
topk(2, example_queue_depth)
```

kết quả tại **mỗi mốc**:

| Evaluation timestamp | Top 1 | Top 2 |
|---|---|---|
| 12:00 | A = 90 | B = 80 |
| 12:01 | B = 110 | D = 100 |
| 12:02 | C = 100 | A = 88 |

Tại **từng mốc**, chỉ có **hai** phần tử. Nhưng tập các instance từng xuất hiện trong Top 2 suốt ba mốc là **A, B, C, D**: **bốn** time series khác nhau.

```mermaid
flowchart TB
    Q["query_range: topk(2, metric), step=1m"] --> T0["12:00 → A, B"]
    Q --> T1["12:01 → B, D"]
    Q --> T2["12:02 → C, A"]
    T0 --> U["Hợp nhãn trên toàn range: A, B, C, D"]
    T1 --> U
    T2 --> U
    U --> G["Biểu đồ có thể có 4 đường, mỗi đường chỉ có các điểm mà nó lọt Top 2"]
```

Đây là **hành vi đúng**, không phải Prometheus bỏ qua `k=2`.

### 4.2. Vì sao range query có thể trả hơn k series?

HTTP `/api/v1/query_range` đánh giá biểu thức ở dãy timestamp:

```text
start, start + step, start + 2*step, ... <= end
```

Tại **mỗi mốc**, Prometheus lấy instant vector và thực hiện `topk(2, ...)` độc lập. API ghép kết quả theo bộ nhãn series để tạo các đường theo thời gian. Khi thành viên Top 2 đổi giữa các mốc, API cần giữ tất cả series đã từng lọt nhóm đứng đầu.

Đối với ví dụ trên, một biểu diễn điểm có thể là:

| Series | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| A | 90 | *(không được chọn)* | 88 |
| B | 80 | 110 | *(không được chọn)* |
| C | *(không được chọn)* | *(không được chọn)* | 100 |
| D | *(không được chọn)* | 100 | *(không được chọn)* |

Các ô “không được chọn” **không có sample do `topk` trả tại bước đó**, ngay cả khi metric gốc có sample hợp lệ trong TSDB. **Không được mặc định chúng bằng 0.** Chúng đơn giản **không nằm trong Top 2 ở bước đó**.

Nếu Grafana nối các điểm rời của cùng series thành đường liên tục hoặc hiển thị `No value` theo một cách nào đó, phải xem cấu hình panel và dữ liệu API để tránh nhầm lẫn.

### 4.3. `bottomk` có giới hạn thời gian tương tự

Với cùng dữ liệu, xét:

```promql
bottomk(2, example_queue_depth)
```

| Evaluation timestamp | Bottom 1 | Bottom 2 |
|---|---|---|
| 12:00 | E = 40 | D = 60 |
| 12:01 | A = 20 | E = 50 |
| 12:02 | B = 15 | D = 50 |

Tập các instance từng xuất hiện trong Bottom 2 cũng gồm **bốn** series: E, D, A, B. Do đó, **không phải chỉ `topk` mới có hiện tượng nhiều đường trên range query**; `bottomk` cũng chọn lại thành viên tại mỗi mốc.

### 4.4. Những gì `k` thực sự bảo đảm

Với `topk(2, metric)` không chia nhóm, ở **mỗi evaluation timestamp có đủ input float samples hợp lệ**, Prometheus trả **tối đa hai phần tử**. Nó **không** bảo đảm:

- Cả range query chỉ có hai tên series.
- Hai phần tử này đứng đầu ở **mọi thời điểm** của khoảng xem.
- Phần tử từng đứng đầu luôn còn trong result ở các mốc sau.
- Kết quả giữa hai mốc có **xếp hạng ổn định** hoặc giống nhau.
- Mọi series được chọn đều có dữ liệu liên tục trong toàn khoảng.

Giới hạn này là **ngữ nghĩa** của phép đánh giá lặp lại; không thể sửa chỉ bằng cách đổi màu legend của Grafana.

## 5. Thứ tự sắp xếp: instant query khác range query

Tài liệu Prometheus quy định:

- Trong **instant query**, `topk` trả các float samples theo **giá trị giảm dần**, `bottomk` theo **giá trị tăng dần**.
- Khi có `by`/`without`, các phần tử **bên trong mỗi nhóm** được sắp thứ tự theo giá trị; thứ tự giữa những nhóm **không được bảo đảm**.
- Với **range query**, **không áp dụng sorting theo giá trị** như instant query. Range query có một trật tự output cố định dành cho các time series, chứ không có một thứ hạng duy nhất hợp lệ cho mọi mốc.

### 5.1. Đừng đọc vị trí trong legend như thứ hạng hiện tại

Giả sử Grafana hiển thị legend theo thứ tự A, B, C, D cho một range query `topk(2, metric)`. Không thể kết luận A luôn hạng nhất hoặc D hạng tư. Những giá trị trong legend có thể được Grafana sắp theo **tên**, **giá trị cuối**, **trung bình**, hoặc một phép biến đổi riêng của panel; đó không phải quy tắc chung của PromQL.

Để xem **thứ hạng tại thời điểm hiện tại**, chạy **instant query**:

```promql
topk(5, node_load1{job="node-exporter"})
```

Để xem **nhóm cao nhất tại mỗi mốc lịch sử**, dùng **range query** tương đương và hiểu rằng thành viên thay đổi.

### 5.2. `sort_desc` không biến range query thành bảng xếp hạng cố định

```promql
sort_desc(topk(5, node_load1{job="node-exporter"}))
```

Trong instant query, nó vẫn liên quan đến thứ tự sắp xếp float samples hiện tại. Nhưng trong range query, `sort_desc` **không bắt mọi timestamp dùng cùng năm series** và không tạo thứ hạng nhất quán xuyên thời gian.

Muốn một bảng “Top 5 lúc này” trong Grafana, nên chọn **Query type: Instant** và hiển thị dạng Table/Stat thích hợp. Muốn biểu đồ “Top 5 thay đổi như thế nào”, cần định nghĩa rõ **tiêu chí cố định thành viên** hoặc chấp nhận tập series thay đổi.

## 6. Các kiểu “Top N theo thời gian” là những bài toán khác nhau

Người dùng có thể nói “cho tôi Top 5 trong 24 giờ”, nhưng chưa rõ muốn gì:

| Mục tiêu thực sự | Câu hỏi | Cách tiếp cận |
|---|---|---|
| **Top N ngay lúc này** | Năm máy nhiều request/giây nhất tại một mốc | `topk(5, expr)` bằng **instant query**. |
| **Top N động** | Ở **mỗi phút**, máy nào lọt Top 5? | `topk(5, expr)` bằng **range query**; số series toàn kết quả có thể vượt 5. |
| **Top N tại cuối khoảng** | Chọn năm máy đứng đầu ở mốc end, rồi vẽ **toàn lịch sử** của chúng | Cố định membership theo `@ end()` và dùng phép lọc vector. |
| **Top N theo trung bình** | Trong 24 giờ, năm máy có **giá trị trung bình cao nhất** là ai? | Xếp hạng `avg_over_time` trên khoảng cố định, rồi vẽ lịch sử nhóm đó. |
| **Top N theo đỉnh** | Năm máy có **mức cực đại** cao nhất trong khoảng là ai? | Xếp hạng `max_over_time` trên khoảng cố định. |
| **Top N theo tổng khối lượng** | Năm dịch vụ có **tổng request** nhiều nhất trong khoảng | Tính `increase` trên Counter hoặc thống kê tương đương, sau đó `topk`. |

**Không có một biểu thức `topk(5, metric)` duy nhất** cùng lúc giải quyết tất cả các câu hỏi trên. Việc chọn tiêu chí ảnh hưởng trực tiếp danh sách phần tử được hiển thị.

## 7. Chọn **nhóm cố định** rồi vẽ lịch sử của nhóm đó

Đây là cách xử lý khi mục tiêu là **“chỉ thấy đúng ba đường trên biểu đồ 24 giờ”** thay vì biết ai lọt Top 3 tại từng phút.

### 7.1. Top 3 tại **cuối khoảng query**

Giả sử mỗi instance có một series `node_load1`. Một truy vấn range thường:

```promql
topk(3, node_load1{job="node-exporter"})
```

chọn lại Top 3 ở mọi mốc, vì thế có thể xuất ra hơn ba đường. Để chọn **ba instance đứng đầu tại thời điểm `end`** rồi vẽ lịch sử của chính chúng, có thể dùng:

```promql
node_load1{job="node-exporter"}
and on (job, instance)
topk(
  3,
  node_load1{job="node-exporter"} @ end()
)
```

**Cách diễn giải:**

1. Vế phải `node_load1{...} @ end()` luôn đọc giá trị metric tại **mốc end của toàn bộ range query**.
2. `topk(3, ...)` chọn **cùng ba phần tử** ở mọi outer evaluation timestamp.
3. Phép `and on(job,instance)` chỉ giữ những series lịch sử ở vế trái có cặp `job,instance` thuộc nhóm được chọn ở vế phải.
4. Giá trị **được vẽ** là giá trị gốc của vế trái tại **từng mốc lịch sử**, **không phải** giá trị cố định ở end.

Với một hệ thống mà `(job,instance)` định danh duy nhất mỗi series trong câu hỏi này, query có thể vẽ tối đa ba instance đã được chọn. Nếu còn nhãn `cluster`, `environment` hoặc những chiều khác phân biệt các series khác nhau, cần thêm nhãn định danh phù hợp vào `on(...)` hoặc tổng hợp trước để tránh lọc nhầm nhiều series cùng instance.

**Giới hạn:** một trong ba instance được chọn tại end có thể **chưa tồn tại** ở đầu khoảng lịch sử, đã thay `instance` sau restart hoặc bị stale. Khi ấy series lịch sử của nó có thể có **ít điểm**, không phải toàn dải 24 giờ. Dùng `@ end()` chỉ cố định **membership**, không tạo dữ liệu cho khoảng không có sample.

### 7.2. Top 3 theo trung bình trong 1 giờ cuối, vẽ giá trị gốc

Nếu muốn chọn ba host có **load trung bình cao nhất trong giờ cuối của range query**, dùng:

```promql
node_load1{job="node-exporter"}
and on (job, instance)
topk(
  3,
  avg_over_time(
    node_load1{job="node-exporter"}[1h] @ end()
  )
)
```

Vế phải được tính theo **cửa sổ một giờ trước `end`** và giữ nguyên cho mọi outer evaluation step. Vế trái vẫn cung cấp **lịch sử raw load** tại từng mốc range query.

`avg_over_time()` tính trung bình **các sample trong cửa sổ**, không tự là trung bình có trọng số theo thời lượng của các khoảng không đều giữa hai scrape. Với dữ liệu scrape đều đặn, đây thường là chỉ số dễ hiểu; với dữ liệu rất thưa hoặc thiếu dài, phải cân nhắc ý nghĩa và kiểm tra `count_over_time`.

### 7.3. Top 3 theo đỉnh cao nhất trong 1 giờ

```promql
node_load1{job="node-exporter"}
and on (job, instance)
topk(
  3,
  max_over_time(
    node_load1{job="node-exporter"}[1h] @ end()
  )
)
```

Đây là một câu hỏi **khác hẳn** trung bình: một host chỉ tăng load đột biến trong vài phút có thể lọt Top 3 theo đỉnh nhưng không lọt theo trung bình.

### 7.4. Top N theo request-rate trung bình trên khoảng xem

Đối với Counter, phải tính `rate` **trước khi** lấy trung bình theo thời gian. Nếu muốn xếp hạng **instance theo tốc độ request trung bình trong giờ cuối**, có thể dùng một **subquery**:

```promql
topk(
  3,
  avg_over_time(
    (
      sum by (job, instance) (
        rate(http_requests_total{job="checkout"}[5m])
      )
    )[1h:1m] @ end()
  )
)
```

Ở đây:

- `[5m]` là cửa sổ tính `rate` từ raw Counter.
- `[1h:1m]` đánh giá biểu thức tốc độ theo resolution một phút trên cửa sổ một giờ.
- `@ end()` cố định subquery vào **cuối khoảng truy vấn ngoài**.
- `avg_over_time` lấy trung bình các **giá trị rate đã được tính**.
- `topk(3, ...)` chọn ba instance theo tốc độ trung bình đó.

Kết quả của biểu thức trên là **giá trị xếp hạng** tại một mốc. Để vẽ cả đường tốc độ lịch sử của ba instance đã chọn, kết hợp với biểu thức tốc độ chạy ở các mốc bên ngoài:

```promql
(
  sum by (job, instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
and on (job, instance)
topk(
  3,
  avg_over_time(
    (
      sum by (job, instance) (
        rate(http_requests_total{job="checkout"}[5m])
      )
    )[1h:1m] @ end()
  )
)
```

Đây là ví dụ **nâng cao**: subquery và phép tổng hợp nhiều cấp có thể tiêu tốn tài nguyên. Khi dùng thường xuyên, cân nhắc recording rule cho **request rate theo instance** trước, rồi xếp hạng trên series đã ghi lại. Thay cửa sổ một giờ bằng khoảng có ý nghĩa nghiệp vụ (không mặc định bằng đúng chiều dài của dashboard nếu dashboard thay đổi liên tục).

### 7.5. Kỹ thuật cố định nhóm có hệ quả “nhìn vào tương lai”

Khi range query đang vẽ một thời điểm **trước end**, vế phải với `@ end()` dùng kết quả được biết ở **cuối khoảng query** để chọn thành viên. Đây là hành vi chủ đích để **vẽ lịch sử của nhóm được xác định về sau**, nhưng **không phải** bằng chứng rằng máy ấy đã nằm Top 3 tại thời điểm lịch sử đó.

Ví dụ: host C chỉ đạt đỉnh lúc 12:00 cuối khoảng, nhưng đồ thị có đường của C từ 08:00. Điều đó có nghĩa “C thuộc nhóm được chọn ở end và đây là lịch sử của C”, **không** phải “C đã đứng đầu suốt 4 giờ”.

Không dùng kỹ thuật cố định nhóm này khi mục tiêu phân tích **Top N thực tế tại từng thời điểm**. Khi đó phải dùng Top N động và chấp nhận thành viên thay đổi.

## 8. Chọn Top N bằng dashboard variables / query hai bước

Nếu muốn kiểm soát danh sách series trong Grafana mà không đặt biểu thức `@ end()` dài, có thể tách thành **hai quyết định**:

1. Chạy một **instant query** để xác định danh sách instance theo tiêu chí như top average, top peak hoặc top current.
2. Dùng danh sách đó làm bộ lọc cho **range query** vẽ toàn bộ lịch sử, ví dụ `instance=~"host-a:9100|host-b:9100|host-c:9100"` (giá trị chỉ minh họa).

Với Grafana, có thể dùng query variables và interpolation để chọn Top N cho panel khác. Cần cấu hình làm mới biến khi khoảng thời gian thay đổi nếu tiêu chí chọn dựa trên khung thời gian của dashboard.

**Lưu ý bảo mật/cú pháp:** khi đưa các label values thành regex, các dấu chấm, ngoặc và ký tự regex đặc biệt phải được escape hoặc dùng cơ chế formatter/interpolation an toàn của Grafana. Không ghép chuỗi người dùng tùy ý thành `=~` mà không kiểm soát. Một label value `host.example.com:9100` chứa dấu chấm `.`, nếu đưa trực tiếp vào regex thì có thể khớp rộng hơn ý định.

### 8.1. Biến “Top N theo trung bình”

Một mô hình tham khảo là sử dụng instant query:

```promql
topk(
  5,
  avg_over_time(node_load1{job="node-exporter"}[24h])
)
```

để lấy năm nhãn `instance` cần vẽ, rồi đưa vào:

```promql
node_load1{
  job="node-exporter",
  instance=~"host-a:9100|host-b:9100|host-c:9100|host-d:9100|host-e:9100"
}
```

để vẽ lịch sử. Đây là ví dụ **danh sách cố định**; trong dashboard thật cần một biến được truy xuất và thay thế an toàn, không copy/paste thủ công lâu dài.

Không nên áp dụng `topk(5, ...)` lần nữa trong truy vấn vẽ nếu mục đích là **giữ nguyên năm instance**, vì phép đó lại chọn lại nhóm tại từng step.

## 9. Ties, NaN, histograms và các giá trị không hiện diện

### 9.1. Hai phần tử bằng nhau ở ranh giới k

Giả sử:

| Instance | Giá trị |
|---|---:|
| A | 100 |
| B | 70 |
| C | 70 |
| D | 20 |

Với `topk(2, metric)`, A chắc chắn nằm trong nhóm có giá trị cao nhất; chỉ **một trong B/C** có thể được giữ nếu cần chọn đúng hai phần tử. **Không được mặc định** rằng cả B và C đều được đưa vào chỉ vì cùng bằng 70, và **không nên phụ thuộc** vào một thứ tự giải quyết hòa ổn định giữa các mốc.

Nếu dữ liệu thực có nhiều series cùng giá trị (ví dụ tất cả `up=1`), “Top 3” chỉ là chọn **ba trong số nhiều series bằng nhau**, không phải xếp hạng có ý nghĩa nghiệp vụ.

### 9.2. `NaN` và native histogram

Theo tài liệu Prometheus hiện hành:

- `topk` và `bottomk` thao tác trên **float samples**.
- Các **native histogram samples** trong input được **bỏ qua**, với thông tin cấp **info annotation** trong những ngữ cảnh API hỗ trợ.
- Giá trị `NaN` được coi là **xa nhất khỏi nhóm trên/dưới**; không được hiểu như một số đo hợp lệ lớn hơn mọi số hoặc nhỏ hơn mọi số.

Nếu có cả float samples và native histograms, số phần tử có thể lựa chọn dựa trên floats **ít hơn** số time series xuất hiện trong input logic. Với histogram dạng classic bucket, từng bucket `_bucket` là float Counter, nhưng việc lấy Top 5 raw bucket values thường **không diễn đạt latency cao nhất**.

Nếu muốn xếp hạng độ trễ HTTP, hãy tạo **giá trị định lượng thích hợp** trước, chẳng hạn:

```promql
topk(
  5,
  histogram_quantile(
    0.95,
    sum by (job, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
```

Ví dụ trên dùng **classic histogram** và giữ `le` để tính quantile trước khi xếp hạng theo `job`. Kết quả chỉ có ý nghĩa nếu các histogram buckets được instrument đúng, có đủ dữ liệu và aggregation phù hợp; latency percentile có caveat riêng. Không áp dụng trực tiếp mẫu trên cho **native histogram** nếu không điều chỉnh cách tính theo định dạng metric thực tế.

### 9.3. Missing series và giá trị 0 khác nhau

```promql
bottomk(3, up{job="node-exporter"})
```

Nếu có ba target `up=0`, `bottomk` thường chọn chúng trước những target có `up=1`. Nhưng nếu **mọi target đều `up=1`**, `bottomk` vẫn có thể chọn ba target khỏe mạnh vì đó là ba phần tử nhỏ nhất hiện có.

Ngược lại, một target **biến mất khỏi service discovery** có thể không còn series `up` hiện hành để chọn. `bottomk` không tạo series cho target vắng mặt.

Vì vậy:

```promql
# Chỉ giữ các target đang có up=0, rồi lấy tối đa 3 để xem nhanh.
bottomk(3, up{job="node-exporter"} == 0)
```

khác hẳn với `bottomk(3, up{job="node-exporter"})`. Và nếu cần cảnh báo **mọi** target down, không nên chặn số lượng bằng `bottomk(3, ...)`; dùng:

```promql
up{job="node-exporter"} == 0
```

### 9.4. Ranking dữ liệu âm và dữ liệu rất thấp

`bottomk` chọn **giá trị số thấp nhất**, không phải “mức độ lỗi nặng nhất” trong mọi metric. Nếu metric là free bytes, giá trị thấp là xấu; nếu metric là negative error rate hoặc một độ lệch âm, ý nghĩa có thể khác.

Khi xếp hạng các metric có đơn vị khác nhau hoặc các host có năng lực rất khác nhau, hãy **chuẩn hóa** trước: tỷ lệ sử dụng, error fraction, request/s trên capacity, dung lượng trống theo %, hoặc latency được tổng hợp hợp lệ.

## 10. Step, thời gian scrape và thứ hạng biến động

### 10.1. Range query đánh giá lại Top N ở từng bước

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=topk(2, node_load1{job="node-exporter"})' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

Client yêu cầu các mốc đánh giá 12:00, 12:01, ..., 12:10; `topk(2, ...)` chạy tại **từng mốc**. Mỗi mốc tối đa hai phần tử không nhóm, nhưng tổng số series theo thời gian có thể lớn hơn hai.

### 10.2. Đổi `step` có thể đổi tập Top N quan sát được

Nếu một host tăng CPU rất nhanh trong khoảng 12:02–12:03 nhưng client chỉ hỏi tại 12:00 và 12:05, nó có thể **chưa từng lọt Top N trong các mốc của range query đó**, dù raw samples trong TSDB có ghi nhận spike.

Khi giảm `step` từ 5 phút xuống 30 giây, có nhiều mốc xếp hạng hơn và host có spike ngắn có thể xuất hiện trong result. Điều này không chứng minh dữ liệu gốc mới được thu thập; đó là thay đổi **lưới đánh giá**.

Ngược lại, tăng step có thể làm **ít series được chọn hơn** trên toàn khoảng, vì ít cơ hội để các series chuyển hạng được quan sát.

### 10.3. `step` khác `[5m]`

```promql
topk(
  5,
  sum by (instance) (
    rate(http_requests_total[5m])
  )
)
```

Giả sử scrape mỗi 15 giây, API range query `step=1m`:

| Tham số | Điều nó điều khiển |
|---|---|
| `scrape_interval=15s` | Tần suất Prometheus thu thập Counter gốc. |
| `[5m]` | Cửa sổ raw samples để tính **request rate** tại từng mốc. |
| `step=1m` | Khoảng cách các lần tính lại **rate, sum và topk**. |
| `k=5` | Số phần tử được chọn **tại mỗi mốc**, không phải số series toàn range. |

Đừng cố giảm việc chuyển hạng bằng cách đặt `[5m]` bằng `step` một cách máy móc. `rate` cần đủ raw samples, còn `step` liên quan đến độ phân giải và chi phí truy vấn.

### 10.4. Cửa sổ dài hơn làm thứ hạng mượt hơn — nhưng cũng có tradeoff

Ví dụ:

```promql
topk(
  3,
  sum by (instance) (rate(http_requests_total[1m]))
)

topk(
  3,
  sum by (instance) (rate(http_requests_total[15m]))
)
```

Nếu scrape đủ dày, `[1m]` phản ứng nhanh hơn với thay đổi, trong khi `[15m]` làm tốc độ trung bình ít nhạy với spike ngắn. Do đó thứ hạng của hai truy vấn **có thể khác nhau**. Một cửa sổ dài hơn không phải lúc nào cũng tốt: nó có thể che giấu đột biến cần phản ứng tức thì.

Đặt cửa sổ dựa trên mục tiêu vận hành, khoảng scrape, mức nhiễu và dữ liệu lịch sử; không chọn chỉ vì muốn dashboard có đúng năm đường.

## 11. `topk` và `bottomk` không phải công cụ thay thế giám sát sự cố

### 11.1. “Top N” vẫn có kết quả khi mọi thứ khỏe

```promql
topk(5, http_error_rate_fraction)
```

giả sử metric `http_error_rate_fraction` biểu diễn tỷ lệ lỗi. Dù **mọi dịch vụ đều chỉ lỗi 0,01%**, biểu thức vẫn có thể trả năm dịch vụ cao nhất. Thứ hạng cao nhất **không đồng nghĩa vượt ngưỡng SLO**.

Tương tự:

```promql
bottomk(5, node_filesystem_avail_bytes)
```

vẫn có thể trả năm filesystem nhiều dung lượng trống nếu toàn bộ đội máy có filesystem rất lớn. Để phát hiện tình trạng nguy hiểm, cần **so sánh với ngưỡng**.

### 11.2. Không giới hạn số incident bằng `bottomk(3, ...)`

Một anti-pattern:

```promql
# Cảnh báo chỉ tối đa 3 filesystem thiếu dung lượng.
bottomk(3, node_filesystem_avail_bytes{job="node-exporter"})
  < 5 * 1024^3
```

Nếu có **20 filesystem** dưới ngưỡng, truy vấn này chỉ có thể đưa **tối đa 3** vào cảnh báo tại mỗi mốc (không chia nhóm), **bỏ sót 17 cái còn lại**. Đây là giới hạn mong muốn với dashboard “Top 3 cần ưu tiên xem”, nhưng thường **không phù hợp** khi nhiệm vụ là cảnh báo tất cả sự cố.

Một alerting expression bao phủ toàn bộ:

```promql
node_filesystem_avail_bytes{
  job="node-exporter",
  mountpoint="/var"
} < 5 * 1024^3
```

Để kiểm tra theo tỷ lệ và kết hợp trạng thái read-only, mount type, thiết kế alert thực tế có thể phức tạp hơn. Điểm cốt lõi: **điều kiện nghiệp vụ quyết định cảnh báo**, không phải số lượng phần tử xếp hạng.

### 11.3. Alerting membership có thể “nhảy” giữa các target

Ví dụ:

```promql
topk(
  3,
  sum by (instance) (rate(http_requests_total[5m]))
) > 1000
```

Nếu nhiều instance đang trên ngưỡng 1000 request/s nhưng chỉ ba được chọn, instance ở hạng tư có thể **không được alert**, dù vẫn vượt ngưỡng. Khi thứ hạng đổi, cùng một instance có thể vào/ra tập Top 3, làm điều kiện `for: 5m` không duy trì liên tục cho nó, gây alert chập chờn.

Nếu mục tiêu là phát hiện **mọi instance quá tải**:

```promql
sum by (instance) (
  rate(http_requests_total[5m])
) > 1000
```

Sau đó mới dùng Grafana Top N để **ưu tiên trực quan**, thay vì để ranking làm giảm độ bao phủ cảnh báo.

### 11.4. Phân biệt lỗi scrape với giá trị thấp

Khi exporter không scrape được, những metric ứng dụng khác có thể vắng hoặc stale; `bottomk` chỉ xếp hạng **những phần tử còn hiện diện**, không mặc định chèn giá trị 0 cho missing. Theo dõi `up`, service discovery và số target mong đợi độc lập để tránh “thấy chỉ ba máy nên nghĩ các máy còn lại khỏe”.

## 12. Chi phí truy vấn và cardinality

### 12.1. `topk(5, ...)` không chỉ đọc năm series

Để biết năm phần tử lớn nhất, Prometheus thường phải **tìm và tính các ứng viên** thuộc input expression:

```promql
topk(
  5,
  sum by (instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Nếu có hàng triệu raw series của `http_requests_total`, engine phải xử lý tập ứng viên lớn (phụ thuộc tối ưu nội bộ) trước khi chọn Top 5. Việc output chỉ có năm series **không** đồng nghĩa truy vấn hoặc TSDB “chỉ dùng bộ nhớ của năm series”.

`topk` cũng **không loại** các series không được chọn khỏi TSDB, không làm giảm số request scrape và không thay đổi cardinality đã ingest.

### 12.2. Cách giảm chi phí thực tế

1. **Lọc đúng metric/job/cluster/environment** ngay từ đầu để không xét những series không liên quan.
2. **Tổng hợp trước khi xếp hạng** khi thực thể cần so sánh là job, instance hoặc service thay vì từng cặp `route,status`.
3. **Dùng recording rule** cho biểu thức đắt, ví dụ `rate()` và `sum by(instance)` trên dữ liệu có nhiều chiều; xếp hạng trên kết quả đã ghi.
4. **Giới hạn thời gian truy vấn/step** hợp lý; đừng dùng một range query quá dày trên nhiều ngày khi chỉ cần snapshot hiện tại.
5. **Duy trì labels có cardinality hữu hạn** (route template, method, status code, service name) thay vì request ID, user ID hoặc full path động.
6. **Kiểm tra số lượng series** ứng viên, kết quả query và tài nguyên Prometheus, thay vì xem Top N như giải pháp tổng quát chữa mọi vấn đề hiệu năng.

### 12.3. Ví dụ recording rule cho rate theo instance

```yaml
groups:
  - name: api-aggregation.rules
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (job, instance) (
            rate(http_requests_total{job="api"}[5m])
          )
```

Với rule này, dashboard có thể hỏi:

```promql
topk(5, instance:http_requests:rate5m{job="api"})
```

Thứ hạng vẫn có thể đổi theo thời gian: recording rule **giảm chi phí tính lại** nhưng **không thay đổi ngữ nghĩa `topk`** của range query. Recording rule còn có nhịp đánh giá riêng, thường khiến các sample đầu vào cách nhau theo `evaluation_interval`/`group.interval`; do đó phải hiểu ngữ nghĩa thời gian khi so sánh với biểu thức live.

## 13. Quy trình kiểm tra một dashboard Top N thực tế

### 13.1. Bắt đầu từ câu hỏi nghiệp vụ

Trước khi viết PromQL, cần xác định:

1. **Đối tượng xếp hạng là gì?** Instance, Pod, deployment, service, job, cluster hay filesystem?
2. **Đại lượng để xếp hạng?** Gauge hiện tại, rate Counter, tỷ lệ lỗi, phần trăm CPU, độ trễ p95, hay dung lượng trống tuyệt đối?
3. **Tiêu chí thời gian?** Giá trị **ngay hiện tại**, giá trị **tại từng step**, trung bình một giờ, cực đại 24 giờ hay tổng request cả ngày?
4. **Số lượng k?** Toàn cục hay **mỗi nhóm**? Nếu `topk by(job)(5,...)` và có 10 job, có thể hiển thị 50 series tại một timestamp.
5. **Dùng kết quả cho việc gì?** Bảng ưu tiên điều tra, biểu đồ lịch sử, capacity planning hay cảnh báo cần bao phủ tất cả đối tượng?

Hai câu hỏi “Top 5 CPU bận nhất” và “Top 5 CPU usage cao nhất” có thể khác nhau trên máy có số cores khác nhau. Tương tự, “Top 5 dịch vụ có **số lỗi/s** cao nhất” khác với “Top 5 dịch vụ có **tỷ lệ lỗi %** cao nhất”.

### 13.2. Kiểm tra trong Prometheus Expression Browser

Với ví dụ request-rate, thử theo từng bước:

```promql
# 1. Kiểm tra Counter gốc và các nhãn
http_requests_total{job="api"}

# 2. Kiểm tra rate riêng từng series
rate(http_requests_total{job="api"}[5m])

# 3. Kiểm tra tổng theo instance
sum by (job, instance) (
  rate(http_requests_total{job="api"}[5m])
)

# 4. Xếp hạng top 5 instance tại một thời điểm
topk(5,
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Xác nhận ở mỗi bước liệu có đủ raw samples, selectors đúng và nhãn `job,instance` có định danh chính xác thực thể cần so sánh. Nếu query cuối trả rỗng, đừng mặc định `topk` lỗi: lỗi có thể đến từ không có metric, `rate` thiếu mẫu, relabeling đổi nhãn hoặc cửa sổ quá ngắn.

### 13.3. Đối chiếu instant và range API

Một instant query:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=topk(2, node_load1{job="node-exporter"})' \
  --data-urlencode 'time=2026-12-01T12:05:00Z'
```

Một range query cùng biểu thức:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=topk(2, node_load1{job="node-exporter"})' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

Tại mốc 12:05, về mặt ngữ nghĩa hai truy vấn đánh giá cùng một biểu thức trên cùng dữ liệu và nên chọn cùng nhóm Top 2 nếu các tham số tương ứng giống nhau. Nhưng range query trả **lịch sử những nhóm từng được chọn**, nên tổng số label sets trong response có thể lớn hơn hai.

Phải kiểm tra **timestamps thật** trong response: nếu client căn chỉnh `start` khác đi thì có thể **không có mốc chính xác 12:05** để so sánh.

### 13.4. Kiểm tra Grafana

Trong Grafana Prometheus datasource:

- **Query type: Instant** để hiển thị bảng xếp hạng **tại một mốc**, chẳng hạn Table hoặc Stat.
- **Query type: Range** để vẽ nhiều giá trị qua thời gian; `topk` có thể chọn những series khác nhau ở từng step.
- **Query Inspector** để xem `start`, `end`, `step` và các label sets thực sự được trả về.
- **Legend/Transformations** để biết panel đang sắp theo **tên series**, **last value**, **max**, **mean** hay thiết lập khác.
- **Min step/Max data points** để hiểu vì sao mốc xếp hạng thay đổi khi zoom hoặc refresh.

Grafana có thể căn chỉnh mốc đầu/cuối theo step. Một sự thay đổi nhẹ của start/end có thể đổi cửa sổ `rate` và thứ hạng ở ranh giới. Không lấy việc legend hiển thị một series đứng đầu làm bằng chứng nó đứng đầu trong **toàn bộ khoảng**.

### 13.5. Kiểm tra các khoảng không có điểm

Khi một series A có giá trị 90 lúc 12:00, không có điểm lúc 12:01, rồi 88 lúc 12:02, hãy thử truy vấn metric **không có `topk`** tại 12:01:

```promql
example_queue_depth{instance="a"}
```

Nếu raw metric vẫn có điểm tại 12:01 nhưng Top 2 không chứa A, khoảng trống là do A **không đủ hạng** ở mốc đó. Nếu raw metric cũng vắng, hãy kiểm tra target scrape, series staleness và các label khác. Hai nguyên nhân khác nhau cần cách xử lý khác nhau.

## 14. Các lỗi thường gặp

| Hiện tượng | Lý do có thể | Cách xử lý |
|---|---|---|
| `topk(5, metric)` hiện 17 đường trên graph | Các nhóm Top 5 thay đổi qua mỗi evaluation step | Chấp nhận Top N động hoặc cố định membership theo end/average/peak. |
| Bảng Top 5 chứa nhiều series của một host | Input có nhiều nhãn như `method`, `status`, `route` | `sum by(job,instance)` hoặc phép tổng hợp đúng trước `topk`. |
| Một máy cũ luôn đứng đầu Top request | Xếp hạng giá trị thô của Counter tích lũy | `rate(counter[5m])` trước khi rank. |
| `topk by(job)(5,...)` hiện hơn 5 kết quả tại một timestamp | `k` áp dụng **mỗi nhóm job**, không áp dụng toàn cục | Bỏ `by` hoặc tổng hợp theo job trước khi rank. |
| `topk without(instance)` vẫn trả nhãn instance | `without` chỉ xác định bucket xếp hạng | Dùng `sum without(instance)` trước nếu mục tiêu là loại chiều instance khỏi kết quả. |
| Legend không sắp đúng giá trị ở từng thời điểm | Range query không duy trì thứ tự theo giá trị | Dùng instant table cho current rank, hoặc panel transform theo tiêu chí riêng. |
| Một instance ra/vào Top N rất liên tục | Giá trị của các ứng viên gần nhau, có nhiễu hoặc tie | Chọn cửa sổ smoothing phù hợp, giải thích ranking động hoặc cố định tập. |
| Top N có những giá trị `up=1` bình thường | Top/bottom vẫn chọn k phần tử kể cả khi tất cả khỏe | Lọc điều kiện lỗi `up==0` khi câu hỏi là target down. |
| Query `bottomk` không thấy target mất tích | Không có series hiện hành để được chọn | Theo dõi inventory, discovery, `up` và missing data riêng. |
| `topk` không trả các native histograms | Operator chỉ xếp hạng float samples | Chuyển histogram thành scalar/float measurement phù hợp, xem API infos. |
| Top N tie bị thay đổi sau refresh | Giá trị bằng nhau ở ranh giới k, không có thứ tự phụ ổn định để dựa vào | Không dùng membership tại biên tie làm định danh duy nhất cho logic quan trọng. |
| Top CPU bận nhất không trùng Top CPU % | Dùng tổng số CPU cores bận thay vì tỷ lệ chuẩn hóa | Chọn giá trị xếp hạng đúng theo số cores/capacity. |
| Top request-rate alert thiếu nhiều instance quá tải | `topk` cắt số series trước khi so ngưỡng | Cảnh báo bằng threshold trên **mọi** instance; chỉ dùng ranking để ưu tiên dashboard. |
| `topk(5, ...)` vẫn query chậm | Input chứa quá nhiều series hoặc subquery/rate nặng | Lọc input, recording rule, cải thiện label cardinality, điều chỉnh step/range. |

## 15. Bài thực hành: giải thích xếp hạng tại từng thời điểm

**Bối cảnh:** năm instance A–E có một Gauge `demo_load` với các giá trị sau (dữ liệu lý thuyết để luyện ngữ nghĩa PromQL):

| Instance | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| A | 90 | 20 | 88 |
| B | 80 | 110 | 15 |
| C | 70 | 60 | 100 |
| D | 60 | 100 | 50 |
| E | 40 | 50 | 70 |

Giả sử mỗi hàng tương ứng với một time series có nhãn `instance` riêng; các mốc 12:00, 12:01, 12:02 là evaluation timestamps và các giá trị đã được engine xác định hợp lệ tại từng mốc.

### 15.1. Câu hỏi 1 — Top 2 mỗi mốc

**Yêu cầu:** với `topk(2, demo_load)`, ghi hai instance được chọn tại mỗi thời điểm.

**Lời giải:**

| Mốc | Top 2 |
|---|---|
| 12:00 | A=90, B=80 |
| 12:01 | B=110, D=100 |
| 12:02 | C=100, A=88 |

**Kết luận:** `topk` được tính lại ở mỗi step, không giữ cố định A và B từ mốc đầu.

### 15.2. Câu hỏi 2 — Tại sao graph có bốn đường?

**Yêu cầu:** range query cùng biểu thức với `step=1m` từ 12:00 tới 12:02 trả những instance nào trên toàn range?

**Lời giải:** hợp của các tập ở câu 1 là **A, B, C, D**, bốn series. E không từng lọt Top 2 nên không xuất hiện trong kết quả. Tại mỗi mốc chỉ có hai series, nhưng toàn khoảng có bốn label sets.

### 15.3. Câu hỏi 3 — Bottom 2 mỗi mốc

**Lời giải cho `bottomk(2, demo_load)`:**

| Mốc | Bottom 2 |
|---|---|
| 12:00 | E=40, D=60 |
| 12:01 | A=20, E=50 |
| 12:02 | B=15, D=50 |

Hợp các series qua ba mốc là **E, D, A, B**: cũng bốn đường. `bottomk` không có ngoại lệ nào bảo đảm chỉ hai series cho toàn range.

### 15.4. Câu hỏi 4 — Chỉ vẽ nhóm Top 2 tại end

Giả sử `end=12:02`. Muốn vẽ lịch sử **hai instance đứng đầu ở cuối khoảng**, hãy xác định nhóm và các giá trị tương ứng trên toàn ba mốc.

**Lời giải:** cuối khoảng Top 2 là **C và A**. Lịch sử nguyên của hai instance:

| Instance | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| C | 70 | 60 | 100 |
| A | 90 | 20 | 88 |

Một công thức phù hợp:

```promql
demo_load
and on(instance)
topk(2, demo_load @ end())
```

Trong ví dụ, `instance` là định danh duy nhất. Trong thực tế có thêm nhãn phân biệt cluster/job, phải chọn tập match labels phù hợp. **Không** diễn giải C luôn đứng đầu ở 12:00 và 12:01; nó chỉ được chọn vì hạng tại `end`.

### 15.5. Câu hỏi 5 — Top 2 theo giá trị trung bình của ba mốc

Tính trung bình số học đơn giản từ ba điểm của bảng (đây là phép tính minh họa, **không phải** khẳng định `avg_over_time` luôn trả đúng những con số này khi timestamps/raw samples khác).

```text
A = (90 + 20 + 88)/3 = 66
B = (80 + 110 + 15)/3 ≈ 68,33
C = (70 + 60 + 100)/3 ≈ 76,67
D = (60 + 100 + 50)/3 = 70
E = (40 + 50 + 70)/3 ≈ 53,33
```

**Lời giải:** Top 2 theo trung bình là **C và D**, không phải Top 2 tại end **C và A**. Một tiêu chí thời gian khác tạo một danh sách khác.

### 15.6. Câu hỏi 6 — Top 2 theo giá trị cực đại

Các giá trị lớn nhất trên ba mốc:

```text
A=90, B=110, C=100, D=100, E=70
```

**Lời giải:** B chắc chắn đứng đầu, nhưng **C và D hòa 100** ở ranh giới hạng hai. `topk(2, ...)` không có nghĩa phải trả cả B, C, D. Nếu yêu cầu **giữ tất cả đồng hạng**, cần một logic threshold/ranking riêng chứ không suy ra trực tiếp từ k.

### 15.7. Câu hỏi 7 — Top 2 mỗi job

Giả sử có hai job:

```text
job="api":    A=90, B=70, C=30
job="worker": X=110, Y=50, Z=40
```

**Hỏi:** `topk by(job) (2, demo_load)` có thể trả bao nhiêu series ở mốc này và các nhãn nào?

**Lời giải:** **bốn series**: A, B của api; X, Y của worker. Các series **vẫn giữ nhãn instance**. Nếu chỉ muốn hai series lớn nhất toàn cục, phải dùng `topk(2, demo_load)` không chia `by`.

### 15.8. Câu hỏi 8 — Top 3 instance theo request/giây

Metric `http_requests_total` có các label `job`, `instance`, `method`, `route` và `status`. Viết PromQL chọn ba instance của job checkout có tốc độ request lớn nhất.

**Lời giải:**

```promql
topk(
  3,
  sum by (job, instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
```

`rate` phải đứng **trước** `sum` để xử lý reset của Counter theo từng series. `sum by(job,instance)` mới tạo giá trị so sánh **từng instance**. Nếu `topk` áp dụng trực tiếp trên raw Counter, thứ hạng không phản ánh request/giây.

### 15.9. Câu hỏi 9 — Filesystem còn ít dung lượng

Một máy còn 10 GiB trên filesystem tổng 20 GiB; máy khác còn 20 GiB trên filesystem tổng 100 GiB. Nếu dùng `bottomk(1, node_filesystem_avail_bytes)`, máy nào được chọn? Nếu xếp hạng theo **phần trăm dung lượng còn trống**, máy nào xấu hơn?

**Lời giải:**

- Theo **bytes còn trống tuyệt đối**, 10 GiB nhỏ hơn 20 GiB → chọn máy thứ nhất.
- Theo **tỷ lệ còn trống**, 10/20 = 50%, 20/100 = 20% → máy thứ hai có tỷ lệ trống thấp hơn.

Không phải truy vấn nào đúng về mặt toán học cũng đúng về **câu hỏi nghiệp vụ**. Chọn thước đo và mức chuẩn hóa trước khi `bottomk`.

### 15.10. Câu hỏi 10 — Đếm tình huống `up=0`

Năm target có `up` lần lượt:

```text
1, 1, 1, 1, 1
```

**Hỏi:** `bottomk(2, up)` có trả kết quả không? Nó có báo target down không?

**Lời giải:** có thể chọn hai target bất kỳ có `up=1` (tất cả đều hòa giá trị), nên **không hề chứng minh target down**. Muốn chọn target down phải dùng `up == 0`; muốn cảnh báo tất cả target down, **không giới hạn bằng `bottomk`**.

### 15.11. Câu hỏi 11 — Một ngưỡng alert gặp nhiều vi phạm

Giả sử có 12 instance, cả 12 đều có `request_rate > 1000`. Điều gì xảy ra nếu rule dùng:

```promql
topk(3, request_rate) > 1000
```

**Lời giải:** chỉ có tối đa **ba instance** được chọn tại mỗi mốc, vì vậy rule có thể **bỏ sót chín instance còn lại**. Để phát hiện tất cả vi phạm, dùng:

```promql
request_rate > 1000
```

Sau đó có thể tạo một dashboard `topk(3, request_rate)` nhằm **ưu tiên điều tra**.

### 15.12. Câu hỏi 12 — Khi thay `step` từ 5m thành 30s

Một host chỉ spike trong 45 giây, còn lại thấp hơn các host khác. Điều gì có thể xảy ra với range query `topk(5, metric)` khi giảm step?

**Lời giải:** bước nhỏ hơn làm engine **đánh giá tại nhiều mốc hơn**; host spike có cơ hội lọt Top 5 trong kết quả, làm số series xuất hiện trên cả range tăng. **Scrape interval không tự thay đổi**; vẫn phải có raw samples đủ phản ánh spike.

### 15.13. Câu hỏi 13 — Top N có giảm TSDB cardinality không?

**Lời giải:** không. `topk` được tính lúc **query** và không làm Prometheus ngừng thu thập những series không được chọn. Muốn giảm cardinality ingest, phải cải thiện instrumentation, nhãn và relabeling trong pipeline thu thập hoặc giới hạn dữ liệu đầu vào phù hợp.

### 15.14. Lab có thể thực hiện

Trong môi trường Prometheus đã scrape Node Exporter:

1. Mở **Expression Browser** và chạy `node_load1{job="node-exporter"}` để xem mỗi instance có bao nhiêu series.
2. Chạy `topk(3, node_load1{job="node-exporter"})` dưới dạng instant query; ghi lại ba instance và giá trị.
3. Dùng cùng biểu thức dưới dạng range query trong 1–24 giờ; xem có bao nhiêu nhãn `instance` xuất hiện trên toàn khoảng.
4. Đổi step (ví dụ 30 giây, 1 phút, 5 phút), so sánh số series được chọn và các mốc. Đừng thay đổi scrape config của production chỉ để làm bài.
5. Thử biểu thức **cố định tại end** ở mục 7.1; xác minh chỉ các instance được chọn ở cuối khoảng có lịch sử được hiển thị.
6. Thử **Top 3 theo trung bình một giờ cuối** ở mục 7.2, đối chiếu khác biệt giữa “top tại end” và “top theo average”.
7. Với Counter có thật, thử `topk(3, sum by(instance)(rate(metric[5m])))`, so sánh với `topk(3, metric)` để thấy vấn đề rank theo Counter tích lũy.
8. Khi có nhiều nhóm, thử `topk by(job)(2, ...)` và đếm xem k áp dụng **mỗi nhóm** hay toàn cục.

**Tiêu chí hoàn thành:** người học giải thích được vì sao Top 3 range query có thể xuất nhiều hơn ba đường; tự chọn đúng tiêu chí Top N động/cố định; không nhầm `by` với loại bỏ labels và không dùng Top N làm mất sự cố cần cảnh báo.

## 16. Checklist ghi nhớ

- `topk(k, v)` và `bottomk(k, v)` chọn lần lượt **k float samples lớn nhất/nhỏ nhất** từ instant vector, giữ **giá trị và bộ nhãn gốc** của từng phần tử được chọn.
- `by(...)`/`without(...)` xác định **nhóm xếp hạng**, **không xóa labels** trên các series đã chọn. Với nhiều nhóm, số kết quả tại một mốc có thể lớn hơn k.
- `topk(5, metric)` trong **instant query** thường cho tối đa năm phần tử toàn cục và có thứ tự theo giá trị; **range query đánh giá lại Top 5 ở từng step** và có thể trả hơn năm label sets trên toàn khoảng.
- Những đường không xuất hiện ở một vài step có thể là do **không lọt Top N**, không phải vì metric gốc bằng 0 hoặc không được scrape.
- `bottomk` có cùng giới hạn thời gian, không tự phân biệt **0**, missing series, target down hay trạng thái khỏe.
- Muốn **nhóm cố định theo end** để vẽ lịch sử, có thể chọn bằng `topk(k, metric @ end())` và lọc vế trái qua `and on(labels)`; điều đó **không** nói nhóm này đứng đầu ở mọi mốc lịch sử.
- Muốn Top N theo **trung bình/đỉnh/tổng lưu lượng**, hãy xác định tiêu chí cửa sổ và loại metric, tính giá trị xếp hạng trước; `avg_over_time`, `max_over_time`, `rate`, `increase` giải quyết các câu hỏi khác nhau.
- Với Counter, **`rate()` trước `sum()` trước `topk()`** khi muốn rank tốc độ theo thực thể. Với filesystem/CPU, phải cân nhắc tỷ lệ so với dung lượng hoặc số CPU cores.
- **Ties** ở ranh giới k, `NaN`, native histogram, missing samples và thay đổi labels có thể ảnh hưởng membership; đừng dựa vào thứ tự tie để ra quyết định quan trọng.
- **Không dùng Top N để giới hạn các cảnh báo cần bao phủ mọi vi phạm.** Alert bằng ngưỡng trên đầy đủ series; dùng Top N cho phân tích ưu tiên và dashboard.
- `topk` không xóa metric khỏi TSDB, không giảm scrape/cardinality gốc; lọc selector, cải thiện labels, dùng recording rules và `step` phù hợp để tối ưu truy vấn.

## Tài liệu tham khảo

- [Prometheus — Query operators / Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): ngữ nghĩa `topk`, `bottomk`, `by`/`without`, thứ tự instant/range, NaN và native histogram samples.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant và range vectors, `step`, `@ start()`/`@ end()`, lookback và subqueries.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `avg_over_time`, `max_over_time`, `histogram_quantile` và `sort_desc`.
- [Prometheus — HTTP API / Range queries](https://prometheus.io/docs/prometheus/latest/querying/api/#range-queries): `start`, `end`, `step` và kiểu kết quả matrix.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Instant vs Range query, Query Inspector, căn chỉnh step và cách hiển thị kết quả.
- [Robust Perception — Graph Top N time series in Grafana](https://www.robustperception.io/graph-top-n-time-series-in-grafana/): giải thích vì sao range query `topk` có hơn N series và cách chọn N series rồi vẽ riêng lịch sử.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): ghi trước các biểu thức tốn kém để tối ưu dashboard.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế nhãn ổn định và kiểm soát cardinality.
