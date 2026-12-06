# Tính mức sử dụng CPU từ thời gian tích lũy của hệ điều hành

## 1. Vì sao CPU utilization trong Prometheus không phải một gauge có sẵn?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics bằng scrape, service discovery và relabeling, lưu dữ liệu trong TSDB, dùng PromQL để xây dựng dashboard Grafana, recording rules và alerting rules. Một chỉ số vận hành quen thuộc là **mức sử dụng CPU (%)**, nhưng khi quan sát Linux qua **Node Exporter**, metric nền tảng thường không phải “CPU hiện đang 83%”. Nó là **thời gian CPU tích lũy** cho từng logical CPU và từng chế độ hoạt động.

Metric quan trọng:

```promql
node_cpu_seconds_total{job="node",instance="node-a:9100",cpu="0",mode="idle"}
```

Giá trị mẫu là **tổng số giây CPU đã được ghi nhận ở chế độ `idle`**, tích lũy kể từ khi bộ đếm bắt đầu, không phải tỷ lệ 0–100%. Một giá trị như `93012.4` chỉ nói rằng đã tích lũy hơn 93 nghìn giây idle trong lịch sử bộ đếm; không nói CPU bận bao nhiêu ngay lúc query.

Để biết mức sử dụng trong một khoảng, ta phải tính **tốc độ tăng của bộ đếm theo thời gian thực** rồi chuẩn hóa theo số logical CPU:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Biểu thức trả **phần trăm thời gian không ở chế độ `idle`** trung bình trên các logical CPU của mỗi target trong 5 phút gần nhất. Đây là một định nghĩa thường dùng của *host CPU non-idle utilization*. Nó **bao gồm cả `iowait` và `steal`** trong phần còn lại, nên chưa hẳn tương đương tỷ lệ thời gian CPU thực sự chạy instruction của ứng dụng; phần 8 phân tích sự khác nhau.

Sau bài học thuộc chương **Truy vấn vận hành**, bạn sẽ:

1. Đọc `/proc/stat`, metric `node_cpu_seconds_total` và ý nghĩa của các nhãn `cpu`/`mode`.
2. Tính bằng tay mức sử dụng CPU từ **chênh lệch thời gian tích lũy** giữa hai mẫu.
3. Viết PromQL cho mỗi core, toàn host, theo mode, quy đổi ra **core-equivalent** và so sánh nhiều host.
4. Hiểu `rate()`, `irate()`, `increase()`, `sum()`/`avg()`, window và counter reset.
5. Phân biệt **non-idle**, **CPU đang thực thi**, **iowait**, **steal**, **load average** và CPU của tiến trình/container.
6. Thiết kế dashboard/rules và runbook kiểm tra độ tin cậy, nhãn, capacity, scrape gap và cardinality.

## 2. Từ `/proc/stat` đến `node_cpu_seconds_total`

Trên Linux, kernel công bố số liệu CPU dưới `/proc/stat`. Dạng rút gọn:

```text
cpu  1402334 216 980331 20133776 17653 0 38942 123 0 0
cpu0 353100 50 241500 5041000 4400 0 9000 23 0 0
cpu1 350500 66 244331 5029000 4300 0 8800 30 0 0
...
```

Các cột là **thời lượng tính theo đơn vị USER_HZ/tick của kernel**, không mặc định là giây trong file nguồn. Node Exporter chuyển chúng thành **giây** và công bố thành nhiều time series:

```text
node_cpu_seconds_total{cpu="0",mode="user"}   3531.00
node_cpu_seconds_total{cpu="0",mode="system"} 2415.00
node_cpu_seconds_total{cpu="0",mode="idle"}  50410.00
node_cpu_seconds_total{cpu="1",mode="idle"}  50290.00
```

Các số trên là ví dụ độc lập, **không phải** bản dump chính xác được biến đổi từng cột từ dữ liệu rút gọn trước đó. Điều cần hiểu là **mỗi tổ hợp (target, cpu, mode) là một counter series**.

| Nhãn / phần tên | Ý nghĩa | Cảnh báo khi dùng |
| --- | --- | --- |
| `node_cpu_seconds_total` | Thời gian CPU tích lũy, tính bằng **giây CPU** | Đây là counter, không phải % tức thời |
| `job` | Tên scrape job của Prometheus, ví dụ `node` | Tránh cộng hai scrape jobs cùng một host |
| `instance` | Định danh target scrape, ví dụ `node-a:9100` | Có thể trùng ở hai cluster, phải giữ nhãn cluster nếu cần |
| `cpu` | Chỉ số logical CPU, ví dụ `0`, `1` | Một máy có nhiều logical CPU/hyperthread |
| `mode` | Trạng thái CPU: `idle`, `user`, `system`... | Không cộng `guest` trùng với `user` |

### 2.1. Các mode Linux cần hiểu

| Mode | Ý nghĩa thực dụng | Phù hợp để xem khi |
| --- | --- | --- |
| `user` | CPU đang chạy mã không đặc quyền ở user space | Tải ứng dụng, tác vụ tính toán |
| `nice` | User space được điều chỉnh nice priority | Tải tiến trình ưu tiên thấp |
| `system` | CPU thực thi trong kernel | Syscall, hoạt động hệ điều hành |
| `idle` | CPU không làm việc ở tác vụ khác và đang idle | Tính phần thời gian rảnh |
| `iowait` | Thời gian được kernel hạch toán là đợi I/O khi CPU ở trạng thái chờ | Điều tra nghẽn đĩa/I/O, với giới hạn đo |
| `irq` | Phục vụ hardware interrupts | Tải ngắt thiết bị |
| `softirq` | Phục vụ software interrupts | Mạng, xử lý deferred interrupt |
| `steal` | CPU time bị hypervisor lấy đi trong môi trường ảo hóa | VM thiếu CPU vật lý hoặc contention từ host |
| `guest`, `guest_nice` | Thời gian CPU chạy guest VM | **Đã được tính trong `user`/`nice`** trên Linux, tránh cộng đôi |

**Bẫy lớn:** `iowait` không phải “CPU đang tính toán”. Kernel Linux cảnh báo `iowait` có nhiều hạn chế ngữ nghĩa trên hệ thống đa core và có thể biến động không hoàn toàn trực quan. `steal` lại là phần thời gian vCPU **không thực sự được host cấp để chạy**. Vì vậy biểu thức `1 - idle` đo **non-idle**, không mặc định đo phần “CPU hữu ích” của một chương trình.

### 2.2. Kiểm tra mode và số logical CPU tại nguồn

Trên máy Linux có Node Exporter:

```bash
grep '^cpu' /proc/stat | head
curl -fsS http://localhost:9100/metrics \
  | grep '^node_cpu_seconds_total' | head -n 20
```

Lệnh chỉ có ý nghĩa khi Node Exporter đang chạy và có thể truy cập cổng 9100 trên máy đó. Nếu chỉ có quyền Prometheus, dùng Expression Browser để xem:

```promql
node_cpu_seconds_total{job="node"}
```

Và số logical CPU đang có series `idle` tại thời điểm đánh giá:

```promql
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Số này là **số logical CPU quan sát được qua metric**, không nhất thiết bằng số CPU quota mà một container được phép sử dụng.

## 3. Nguyên tắc toán học: lấy chênh lệch trước khi tính %

Gọi `C_{i,m}(t)` là counter số **giây CPU** tích lũy ở logical CPU `i`, mode `m`, tại thời điểm `t`. Nếu xét hai mẫu cách nhau `Δt` giây thực:

\[
r_{i,m} \approx \frac{C_{i,m}(t_2)-C_{i,m}(t_1)}{t_2-t_1}
\]

Đơn vị của `r` là **giây CPU/giây thực**, tức một tỷ lệ:

- Với **một logical CPU**, `rate(idle) ≈ 1` nghĩa là hầu như toàn bộ khoảng thời gian đang idle.
- `rate(idle) ≈ 0.25` nghĩa là khoảng **25% thời gian CPU đó idle**, còn khoảng **75% không idle**.
- Với `N` logical CPU đang được theo dõi nhất quán, cộng rate của toàn bộ các core theo mode có thể đạt **N giây CPU/giây**.

Mức non-idle của **một core**:

\[
\text{nonidle}_i = 100\left(1-r_{i,\mathrm{idle}}\right)\%
\]

Mức non-idle của **toàn host** (nếu `N` core cùng hoạt động và được đo nhất quán):

\[
\text{nonidle}_{host}
=100\left(1-\frac{1}{N}\sum_{i=1}^{N}r_{i,\mathrm{idle}}\right)\%
\]

**Hai điểm cần nhớ:** phải lấy **tốc độ** của counter, và muốn tỷ lệ host 0–100% phải **chia cho số logical CPU** (ở đây dùng `avg` của idle-rate theo từng CPU). Nếu muốn biết số **core-equivalent** đang không idle, không chia cho `N`.

## 4. Ví dụ bốn logical CPU: tính tay từng bước

Giả sử host có bốn logical CPU. Các bộ đếm theo mode tăng trong **60 giây thực**, không có CPU hotplug, không có counter reset, mỗi core có tổng thời lượng các mode loại trừ nhau là **60 giây**:

| CPU | Δidle (s) | Δuser (s) | Δsystem (s) | Δiowait (s) | Δsteal (s) | Tổng Δmode (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| cpu0 | 51 | 6 | 3 | 0 | 0 | **60** |
| cpu1 | 30 | 20 | 5 | 5 | 0 | **60** |
| cpu2 | 60 | 0 | 0 | 0 | 0 | **60** |
| cpu3 | 9 | 30 | 12 | 6 | 3 | **60** |
| **Tổng** | **150** | **56** | **20** | **11** | **3** | **240** |

Trong ví dụ này `nice`, `irq` và `softirq` tăng 0; không có khách ảo hóa gây double-count qua `guest`. Tổng số **CPU-seconds có thể hạch toán** là `4 × 60 = 240` giây CPU.

### 4.1. Mức non-idle trên từng core

```text
cpu0: idle-rate = 51/60 = 0.85   => non-idle = 15%
cpu1: idle-rate = 30/60 = 0.50   => non-idle = 50%
cpu2: idle-rate = 60/60 = 1.00   => non-idle =  0%
cpu3: idle-rate =  9/60 = 0.15   => non-idle = 85%
```

Khi hiển thị mỗi logical CPU, ta sẽ thấy bốn tỷ lệ **15%, 50%, 0%, 85%**.

### 4.2. Mức non-idle chung của host

Tổng thời gian idle 150 giây trên 240 giây CPU:

```text
Tỷ lệ idle  = 150 / 240 × 100 = 62.5%
Tỷ lệ non-idle = (1 - 150/240) × 100 = 37.5%
```

Cũng có thể lấy trung bình bốn core: `(15 + 50 + 0 + 85)/4 = 37.5%`.

**Quan trọng:** Host bốn logical CPU **37,5%** không có nghĩa “chỉ 0,375 core hoạt động”. Số core-equivalent non-idle:

```text
(240 - 150) CPU-seconds / 60 wall-seconds = 1.5 core-equivalents
```

Host này đã tiêu thụ/không-idle một lượng thời gian tương đương **1,5 logical CPU chạy ở 100%** trong khoảng, nhưng có thể được phân bổ đồng thời lên nhiều logical CPU theo scheduler.

### 4.3. Non-idle không đồng nghĩa thời gian thực thi instruction

Trong số 90 giây CPU không idle có:

```text
user + system  = 56 + 20 = 76 s
iowait         = 11 s
steal          =  3 s
Tổng non-idle  = 90 s
```

Tỷ lệ **user + system** (bỏ `iowait` và `steal` trong bộ dữ liệu này) là:

```text
76 / 240 × 100 ≈ 31.67%
```

Tỷ lệ `iowait` xấp xỉ 4,58% và `steal` 1,25%. Cộng lại thành 37,5%. Đây là lý do phải ghi rõ dashboard đang đo **non-idle** hay **CPU execution modes**; hai kết quả **31,67%** và **37,5%** đều hợp lý cho **hai định nghĩa khác nhau**.

### 4.4. Cách đối chiếu bằng `rate()`

Nếu mọi counter tăng đúng như bảng và hai scrape cách nhau đủ để `rate(...[m])` xác định chênh lệch, giá trị idle-rate theo cpu xấp xỉ:

```text
node_cpu_seconds_total{cpu="0",mode="idle"} → rate ≈ 0.85
node_cpu_seconds_total{cpu="1",mode="idle"} → rate ≈ 0.50
node_cpu_seconds_total{cpu="2",mode="idle"} → rate ≈ 1.00
node_cpu_seconds_total{cpu="3",mode="idle"} → rate ≈ 0.15
```

Trong Prometheus thật, `rate()` còn có logic xử lý reset và ngoại suy tới ranh giới cửa sổ, nên không phải lúc nào cũng bằng công thức hai mẫu đơn giản đến từng chữ số thập phân. Bộ số liệu trên dùng để kiểm chứng **thang đo, cách tổng hợp và ý nghĩa vật lý**.

## 5. PromQL tính CPU non-idle theo từng host

Biểu thức được sử dụng phổ biến nhất:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Từng thành phần có nhiệm vụ riêng:

1. Selector `node_cpu_seconds_total{job="node",mode="idle"}` chọn **một counter idle cho mỗi logical CPU** trên mỗi instance.
2. Range `[5m]` lấy **nhiều mẫu theo thời gian** để so chênh lệch.
3. `rate(...[5m])` trả tốc độ tăng của idle time, thường gần trong khoảng 0–1 giây idle/giây thực **mỗi logical CPU**.
4. `avg by (job, instance)` lấy trung bình các logical CPU của **cùng một target**.
5. `1 - ...` đổi idle-fraction thành **non-idle-fraction**.
6. Nhân `100` để hiển thị **%** trên thang 0–100.

```mermaid
flowchart TD
    A["node_cpu_seconds_total{mode=idle}<br/>counter từng logical CPU"] --> B["[5m]: mẫu trong cửa sổ"]
    B --> C["rate(): giây idle mỗi giây thực<br/>trên từng core"]
    C --> D["avg by (job, instance)<br/>idle fraction trung bình toàn host"]
    D --> E["1 - idle fraction"]
    E --> F["×100 = % non-idle toàn host"]
```

**Tại sao phải giữ `job`?** Nếu nhiều scrape job có cùng giá trị `instance` hoặc hệ thống federate dữ liệu, chỉ `avg by(instance)` có thể vô tình trộn các nguồn. Nếu lưu metrics từ nhiều cluster, nên nhóm theo `cluster,job,instance` (khi nhãn `cluster` thực sự tồn tại và là identity).

### 5.1. Tỷ lệ CPU non-idle theo từng logical CPU

```promql
100 * (
  1 -
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Kết quả giữ nhãn `cpu`. Với host bốn logical CPU trong phần 4, các phần tử gần bằng 15%, 50%, 0%, 85%.

Truy vấn này hữu ích để phát hiện **một core bị ghim tải** dù trung bình toàn máy thấp, chẳng hạn một thread đơn nhân đang bão hòa. Nó không cho biết tác vụ nào đang chạy; cần profiler, tracing, process metrics hoặc công cụ hệ điều hành để tìm nguồn tiêu thụ CPU.

### 5.2. Số core-equivalent đang non-idle

```promql
sum by (job, instance) (
  1 - rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Với ví dụ bốn core ở phần 4, kết quả gần **1,5**. Đơn vị đúng là **logical CPU equivalents**, không phải 1,5%.

Để quy ra % toàn host, có thể chia cho số logical CPU còn xuất hiện trong vector:

```promql
100 *
sum by (job, instance) (
  1 - rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
/
count by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Trong điều kiện ổn định với cùng tập core và mẫu hợp lệ, cách chia này cho giá trị tương đương `100 × (1 - avg(idle_rate))`. Biểu thức `avg` ở mục 5 ngắn và dễ vận hành hơn cho mức sử dụng host thông thường.

**Lưu ý hotplug/offline CPU:** nếu một số logical CPU không còn phát series hoặc mới xuất hiện giữa cửa sổ, mẫu số `count` có thể biến động. Cần theo dõi số logical CPU và sự hiện diện series trước khi coi một điểm tăng CPU là thay đổi tải thật.

### 5.3. % CPU idle

```promql
100 *
avg by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Đây là **idle%**. Nếu dashboard bên cạnh hiển thị **non-idle%**, tổng hai chỉ số lý tưởng xấp xỉ 100% (cùng cửa sổ, cùng nguồn, cùng tập core). Nếu tổng chênh xa, hãy kiểm tra query, nhãn, thời gian và các series bị thiếu trước khi tự điều chỉnh bằng `clamp_*`.

### 5.4. Top host có % non-idle cao

```promql
topk(
  5,
  100 * (
    1 -
    avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  )
)
```

Kết quả gồm tối đa năm host có non-idle cao nhất tại thời điểm đánh giá. Khi vẽ đồ thị range query, thành viên `topk` có thể thay đổi theo thời gian; đừng nhầm vị trí dòng thứ nhất ở mọi thời điểm là cùng một host. Khi alert, nên dùng điều kiện theo nhãn host thay vì vị trí xếp hạng động.

## 6. Vì sao `rate()` là bước bắt buộc với counter CPU-seconds?

`node_cpu_seconds_total` là counter tích lũy, có thể rất lớn sau nhiều ngày uptime. Dùng trực tiếp:

```promql
node_cpu_seconds_total{job="node",mode="idle"}
```

chỉ cho ta **số giây idle đã tích lũy**, không đo phần trăm hiện tại. Những cách xử lý như `100 - node_cpu_seconds_total` hoặc `avg(node_cpu_seconds_total)` cũng sai đơn vị.

`rate(v range-vector)` nhận các mẫu counter trong một cửa sổ và tính **tốc độ tăng trung bình trên giây**; nó có cơ chế xử lý counter reset được quan sát và ngoại suy tới biên cửa sổ. Do vậy biểu thức CPU chuẩn áp dụng:

```promql
rate(node_cpu_seconds_total{mode="idle"}[5m])
```

**Trước khi** tổng hợp theo `instance`. Không cố cộng raw counter của nhiều core/host rồi mới tìm `rate`: nếu một core reset hoặc một nguồn xuất hiện lại, tổng raw có thể che dấu hiệu giảm của một series.

### 6.1. So sánh `rate` với `irate`

```promql
100 * (
  1 -
  avg by (job, instance) (
    irate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

`irate()` dùng **hai mẫu mới nhất** trong range để ước lượng tốc độ tức thời, nên biểu đồ có thể phản ứng mạnh với một giai đoạn tăng CPU ngắn. Nó thích hợp với những dashboard muốn quan sát biến động nhanh, nhưng dễ nhiễu bởi jitter và ít ổn định nếu dùng làm điều kiện cảnh báo.

| Thuộc tính | `rate(...[5m])` | `irate(...[5m])` |
| --- | --- | --- |
| Mẫu được sử dụng | Các mẫu trong range để ước lượng tốc độ trung bình | Hai mẫu mới nhất trong range |
| Độ mượt | Thường mượt hơn | Phản ứng nhanh nhưng dễ nhiễu |
| Độ nhạy spike ngắn | Có thể làm mượt spike | Dễ hiển thị spike |
| Alert có `for` | **Ưu tiên** | Tránh dùng mặc định vì một spike/dao động có thể khiến điều kiện bật/tắt |
| Thứ tự aggregation | `rate` trước `avg/sum` | `irate` trước `avg/sum` |

**Cẩn trọng:** `irate(metric[5m])` không có nghĩa lấy trung bình 5 phút; range 5 phút chủ yếu giới hạn việc **tìm hai mẫu mới nhất**. Nếu cần đo mức CPU sustained cao trong 10 phút, `rate` với cửa sổ phù hợp là điểm xuất phát tốt hơn.

### 6.2. Có thể dùng `increase()` không?

`increase(node_cpu_seconds_total{mode="user"}[5m])` ước lượng **số giây CPU ở user mode tích lũy trong 5 phút**, sau điều chỉnh reset/ngoại suy. Với một core dùng trung bình 0,4 giây CPU/giây thực, mức tăng trong 300 giây có thể khoảng **120 CPU-seconds**.

Muốn quy ra core-equivalent, chia cho **300 wall-seconds**:

```promql
increase(node_cpu_seconds_total{job="node",mode="user"}[5m]) / 300
```

Khi cửa sổ và dữ liệu giống nhau, biểu thức gần bằng `rate(...[5m])`. Dùng `rate` thường dễ đọc hơn và là lựa chọn tốt cho recording rules. Không dùng `increase` rồi nhân 100 trực tiếp để coi kết quả là %, vì đơn vị của nó vẫn là **CPU-seconds trong cả cửa sổ**.

### 6.3. Chọn window đủ lớn

| Scrape interval | Cửa sổ ví dụ | Lưu ý |
| --- | --- | --- |
| 15 s | `[1m]` cho dashboard phản ứng nhanh hoặc `[5m]` cho quan sát ổn định | Một phút có ít mẫu hơn, dễ nhảy |
| 30 s | `[2m]`–`[5m]` | Đảm bảo đủ điểm để xử lý miss scrape |
| 60 s | `[5m]` hoặc dài hơn | `[1m]` có thể có quá ít mẫu |
| Host ít khi được scrape | Cần kiểm tra lại cấu hình scrape và độ tin cậy | Không giải quyết bằng cách tăng range vô hạn |

Kinh nghiệm phổ biến: bắt đầu với cửa sổ ít nhất khoảng **bốn lần scrape interval**, rồi điều chỉnh theo mức cần phản ứng và độ mượt. Đây là **nguyên tắc thiết kế vận hành**, không phải một ràng buộc cú pháp của PromQL.

## 7. Tỷ lệ các mode CPU và cách trình bày stacked panel

Muốn phân tích **CPU time đang đi đâu**, có thể nhóm rate theo `mode` trước, sau đó chuẩn hóa theo số logical CPU.

### 7.1. % tổng capacity của host cho mỗi mode

```promql
100 *
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",mode!~"guest|guest_nice"
  }[5m])
)
/
on(job, instance) group_left
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Giải thích:

- Phía trái `sum by(job,instance,mode)` cộng mode time của **tất cả core** cho một host: đơn vị CPU-seconds/second.
- Phía phải `count by(job,instance)` là **số logical CPU** của host được quan sát.
- `on(job,instance) group_left` dùng phép matching **many-to-one**, vì phía trái có nhiều `mode` trên một host nhưng phía phải chỉ có một số CPU.
- `mode!~"guest|guest_nice"` loại các mode đã nằm trong user/nice để **tránh đếm đôi** trong tổng các mode.

Kết quả là một series % cho mỗi `mode` của mỗi host. Nếu scrape đủ và kernel hạch toán nhất quán, các mode độc lập cộng lại **xấp xỉ 100%**. Sự lệch nhỏ có thể do jitter/đếm ticks, nhưng lệch lớn cần điều tra relabeling, core mất dữ liệu, mode bị thiếu hoặc exporter đặc thù.

**Bẫy:** nếu dùng `sum by(instance,mode)` mà không chia số logical CPU, một host 32 core có thể trả mode `user = 12`, nghĩa là 12 core-equivalent, **không phải 12%**. Bật chế độ biểu đồ stacked 100% trong Grafana không thay thế việc kiểm tra định nghĩa dữ liệu nền.

### 7.2. % user mode trên toàn host

```promql
100 *
sum by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="user"}[5m])
)
/
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Kết quả là **tỷ trọng tổng capacity host dành cho user mode**, không phải tỷ trọng `user` trong riêng phần CPU đang busy. Đó là hai đại lượng khác:

- `user% trên toàn host`: `user_cpu_seconds / (N × wall_seconds) × 100`.
- `user% trong non-idle`: `user_cpu_seconds / non_idle_cpu_seconds × 100`, phụ thuộc non-idle được định nghĩa thế nào và có thể nhiễu khi gần 0.

Để điều tra CPU saturation, nên bắt đầu từ % toàn host cùng breakdown mode và các chỉ số hàng đợi, không chỉ nhìn một tỷ lệ giữa các mode.

### 7.3. CPU ở kernel mode và interrupt

Để xem phần host time thuộc kernel/system mode:

```promql
100 *
sum by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="system"}[5m])
)
/
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Khi phần `system` tăng cao cùng `irq/softirq`, cần kiểm tra workload syscall, network traffic, disk I/O hoặc interrupt handling. **Không cộng `guest` và `guest_nice` vào nhóm user/system** như thể chúng là CPU time mới; trên Linux các giá trị guest thường đã được tính trong user/nice.

## 8. Ba định nghĩa CPU utilization cần phân biệt

Từ dữ liệu node exporter, có ít nhất ba khái niệm thường bị gọi chung là “CPU usage”:

| Đại lượng | Công thức khái niệm | Bao gồm iowait? | Bao gồm steal? |
| --- | --- | --- | --- |
| **Non-idle time %** | `100 × (1 - idle fraction)` | **Có**, vì không phải idle | **Có**, vì không phải idle |
| **CPU execution-mode %** | `100 × (user+nice+system+irq+softirq) / capacity` | **Không** | **Không** |
| **CPU availability excluding iowait** | Phụ thuộc định nghĩa theo dashboard, ví dụ `100 × (1 - idle - iowait)` | Loại khỏi phần bận | Thường vẫn tính steal, trừ khi loại thêm |

Các công cụ hệ điều hành như `top`, `mpstat`, dashboard Grafana hay cloud provider có thể dùng **định nghĩa khác nhau**, cửa sổ khác nhau hoặc dữ liệu nguồn khác nhau. Không nên kết luận một trong các nguồn sai chỉ vì số CPU% không khớp mà chưa xác nhận **định nghĩa và đơn vị**.

### 8.1. % non-idle theo PromQL

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Đây là phép tính nhanh, dễ hiểu và phù hợp cho một dashboard host capacity **nếu được đặt tên chính xác là non-idle%**.

### 8.2. % thời gian CPU chạy các chế độ thực thi

Nếu muốn không tính `idle`, `iowait` và `steal` vào lượng CPU thực thi, có thể cộng **trực tiếp các mode chọn lọc**:

```promql
100 *
sum by (job, instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode=~"user|nice|system|irq|softirq"
  }[5m])
)
/
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Với bộ dữ liệu phần 4, kết quả xấp xỉ **31,67%**, không phải 37,5%. Nếu host chạy guest VM, user/nice vốn đã chứa một phần guest time theo Linux; không cộng thêm guest như một mode độc lập. Nếu hạ tầng hỗ trợ khác Linux hoặc exporter có bộ mode khác, cần điều chỉnh định nghĩa theo nguồn.

### 8.3. Đo `iowait` và `steal` riêng

**I/O wait fraction:**

```promql
100 *
avg by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="iowait"}[5m])
)
```

**Steal fraction:**

```promql
100 *
avg by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="steal"}[5m])
)
```

Theo bảng 4 core, `iowait ≈ 4,58%` và `steal ≈ 1,25%` toàn host. Một VM có `steal` cao có thể bị hypervisor cạnh tranh vCPU, dù mức CPU execution của ứng dụng thấp. Một host có `iowait` cao cần kiểm tra latency/queue của thiết bị lưu trữ và I/O workload, không chỉ cố tăng CPU quota.

**Giới hạn kỹ thuật của iowait:** tài liệu kernel Linux cảnh báo `iowait` không phải một thước đo thời gian chờ I/O hoàn hảo, đặc biệt trên hệ thống nhiều CPU; có thể có sai lệch hoặc decrease. `rate()` trên một counter có decrease có thể coi đó như reset. Dùng iowait như **tín hiệu định hướng điều tra**, không tự suy rằng 1% iowait = 1% request chờ disk.

### 8.4. Vì sao `1 - idle - iowait` đôi khi khác bảng thực thi?

Ví dụ:

```promql
100 * (
  1
  - avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  - avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="iowait"}[5m])
    )
)
```

Kết quả vẫn **bao gồm `steal`** và các mode khác ngoài idle/iowait. Nó không hoàn toàn tương đương tổng `user|nice|system|irq|softirq` nếu có steal. Ngoài ra, nếu iowait series **không tồn tại** cho một host, phép trừ vector có thể tạo **kết quả rỗng** do không khớp nhãn, không phải tự trừ 0.

Khi cần định nghĩa rõ execution-mode, phép cộng trực tiếp đúng các mode mong muốn ở mục 8.2 thường dễ kiểm tra hơn.

## 9. Mức sử dụng CPU không đồng nghĩa CPU saturation hay Linux load average

**CPU utilization**: tỷ lệ thời gian CPU được hạch toán ở mode nào. **CPU saturation**: có công việc muốn chạy nhưng đang phải **xếp hàng/chờ tài nguyên CPU**. Một hệ thống có mức non-idle cao có thể xử lý công việc đều đặn và vẫn đáp ứng SLO; ngược lại CPU% chưa cao nhưng một thread đơn nhân hoặc một cgroup đã hết quota cũng có thể gây hàng đợi.

Linux **load average** là một chỉ số riêng, gồm các tác vụ runnable và một số tác vụ uninterruptible (thường liên quan I/O), không phải phần trăm CPU. Node Exporter có thể xuất:

```promql
node_load1{job="node"}
```

```promql
node_load5{job="node"}
```

```promql
node_load15{job="node"}
```

Đơn vị là **load average**, không phải %. Host 4 core có `node_load1=4` không có nghĩa chính xác 100% CPU utilization; có thể có tác vụ đang đợi I/O hoặc các core hoạt động không đều.

### 9.1. Load per logical CPU như một tín hiệu phụ

```promql
node_load1{job="node"}
/
on(job, instance)
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Đây là **load average chia logical CPU quan sát được**; một giá trị >1 có thể đáng điều tra, nhưng không tự chứng minh CPU đã bị bão hòa vì load bao gồm nhiều loại tác vụ chờ. Nếu muốn đánh giá saturation đúng, kết hợp với **run queue, PSI CPU pressure (nếu collector hỗ trợ), request latency, throttling, CPU mode và tình trạng I/O**.

### 9.2. Một core nóng dù trung bình toàn host thấp

Host 16 logical CPU có thể chỉ 10–15% non-idle trung bình, nhưng một core đang 100% vì ứng dụng chỉ có một thread xử lý critical path. Xem per-core query ở mục 5.1:

```promql
100 * (
  1 -
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Sau đó đối chiếu thread/process profiler, latency, GC và số worker. Không kết luận “host còn 85% CPU nên không thể là bottleneck” nếu workload bị giới hạn theo thread hoặc quota.

### 9.3. Bảng phân biệt tín hiệu

| Metric / truy vấn | Đo điều gì? | Không nên suy ra |
| --- | --- | --- |
| `100 × (1 - avg(rate(idle)))` | % thời gian host không idle | % CPU ứng dụng riêng hoặc mức saturation chắc chắn |
| `rate(node_cpu_seconds_total{mode="user"})` | Tỷ lệ thời gian chạy user mode trên từng core | Chỉ một tiến trình cụ thể |
| `rate(node_cpu_seconds_total{mode="iowait"})` | Thời gian được kernel hạch toán iowait | Độ trễ I/O của từng request |
| `rate(node_cpu_seconds_total{mode="steal"})` | Tỷ lệ CPU time bị hypervisor lấy | Mỗi lần ứng dụng bị throttle bởi cgroup |
| `node_load1` | Load average 1 phút | 1 = 100% CPU |
| `rate(process_cpu_seconds_total[5m])` | CPU-seconds/second của **tiến trình instrument** | % toàn host nếu không chia capacity |
| `rate(container_cpu_usage_seconds_total[5m])` | CPU-seconds/second của container theo nguồn cAdvisor | % CPU quota nếu chưa xác định quota |

## 10. CPU host khác CPU của tiến trình và container

**Node Exporter** nhìn CPU time của hệ điều hành ở cấp host/namespace mà exporter được phép quan sát. Tỷ lệ từ `node_cpu_seconds_total` là **tỷ lệ toàn host** (hoặc hệ điều hành được exporter nhìn thấy). Nó không tách riêng Java service, Pod, container hoặc PID.

### 10.1. CPU của một tiến trình ứng dụng

Một ứng dụng hoặc exporter có thể công bố:

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
```

Kết quả ở đơn vị **CPU-seconds/second**, tức **core-equivalent** của tiến trình: 0.5 nghĩa là trung bình dùng tương đương nửa logical CPU; 2.0 nghĩa là tương đương hai logical CPU. Một tiến trình đa luồng **có thể >1**; đó không phải lỗi rate.

Muốn quy ra “% của một core”:

```promql
100 * rate(process_cpu_seconds_total{job="checkout"}[5m])
```

Giá trị này có thể lên 200% nếu tiến trình dùng hai core-equivalent, vì nó được chuẩn hóa theo **một core**, không theo toàn host.

Muốn % theo capacity host, cần ghép với số logical CPU **đúng host đó** bằng nhãn thống nhất. Không mặc định ghép theo `instance` vì instance của ứng dụng thường là port 8080, còn instance của Node Exporter là port 9100; chúng không cùng khóa nếu chưa thiết kế labels và service discovery phù hợp.

### 10.2. CPU của container / Kubernetes Pod

Trong nhiều triển khai Kubernetes, dữ liệu cAdvisor hoặc container runtime có thể cung cấp:

```promql
rate(container_cpu_usage_seconds_total{
  namespace="shop",container="checkout"
}[5m])
```

Đây cũng là **CPU core-equivalent** của container. Nếu trả 0.7, container đang tiêu thụ trung bình khoảng 0,7 logical CPU. Để tính “% của một core”, nhân 100; để tính “% quota của container”, phải chia cho **quota/limit CPU phù hợp** và chú ý cgroup version, số replicas, nhãn Pod/container, quota vô hạn hoặc không được cấu hình.

**Ví dụ minh họa:** container dùng 0.7 core và có CPU limit 1 core → khoảng 70% limit. Nếu limit là 0.5 core, 0.7 core trung bình có thể cho thấy dữ liệu lấy ở ngữ nghĩa/cửa sổ khác hoặc cấu hình quota/measurement cần xác minh, vì không nên suy một container bị giới hạn cứng 0.5 core có thể chạy ổn định 0.7 core trong cùng điều kiện quota. Không lấy số CPU% host thay cho container CPU limit.

Container throttling là một vấn đề khác: ứng dụng có thể bị giới hạn CPU dù **host vẫn còn idle**. Theo dõi metrics throttling của cgroup/runtime nếu exporter công bố, đồng thời kiểm tra latency và hàng đợi.

### 10.3. Phạm vi metrics và việc trùng nhãn

Một node có thể chạy nhiều Pod; mỗi Pod có nhiều container; cùng một host còn có tiến trình hệ điều hành. Không cộng `node_cpu_seconds_total` với `container_cpu_usage_seconds_total` để tạo “CPU toàn cụm”: đây là **hai góc nhìn về cùng thời gian tài nguyên**, cộng vào sẽ đếm đôi. Muốn báo cáo cấp cluster, hãy xác định rõ:

- Tổng capacity đang xét: tổng logical CPU host, CPU allocatable của Kubernetes hay quota?
- Nguồn dữ liệu: host node, container usage hay process usage?
- Tập nhãn: `cluster,node,namespace,pod,container` có duy nhất không?
- Cửa sổ: scrape 15 giây, rate 5 phút hay dashboard panel downsampled?

Không trộn lẫn các mẫu từ nhiều host dưới một giá trị `instance` giống nhau; nếu số liệu đã bị gộp ở relabeling, PromQL khó khôi phục nguồn.

## 11. Thực hành: thu thập CPU time qua Node Exporter

Phần này giả định bạn có một Linux host thử nghiệm và Prometheus được phép scrape Node Exporter. Không cần làm thay đổi config production chỉ để chạy ví dụ.

### Bước 1 — Khởi chạy hoặc kiểm tra Node Exporter

Node Exporter thường cung cấp endpoint HTTP ở cổng **9100**. Trong lab có thể chạy binary đã được cài đặt và kiểm soát sẵn:

```bash
./node_exporter --web.listen-address="127.0.0.1:9100"
```

Lệnh chỉ minh họa khi binary và hệ điều hành phù hợp; không mặc định binary đã tồn tại trong thư mục hiện tại. Trong Kubernetes hoặc VM thật, thường có systemd/DaemonSet/service quản lý exporter thay vì khởi chạy tay.

Kiểm tra metric:

```bash
curl -fsS http://127.0.0.1:9100/metrics \
  | grep '^node_cpu_seconds_total{' | head -n 20
```

Nếu Node Exporter chạy ở host khác, thay địa chỉ tương ứng. Endpoint chứa dữ liệu hạ tầng; giới hạn truy cập qua mạng nội bộ, firewall và cơ chế xác thực thích hợp. Đừng tùy tiện mở cổng 9100 ra Internet.

### Bước 2 — Cấu hình scrape từ Prometheus

Một scrape job trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node
    metrics_path: /metrics
    scrape_timeout: 5s
    static_configs:
      - targets:
          - 'node-a.internal:9100'
          - 'node-b.internal:9100'
        labels:
          environment: staging
```

Ví dụ này độc lập và chỉ dùng cho lab/staging. Nếu Prometheus đang có cấu hình global và scrape jobs khác, **không thay toàn bộ file** bằng ví dụ; chỉ tích hợp job cần thiết theo quy trình thay đổi của hệ thống. Với Kubernetes/VM autoscaling, ưu tiên service discovery thay vì giữ IP tĩnh.

Kiểm tra cấu hình trước khi reload:

```bash
promtool check config prometheus.yml
```

Trang **Status → Targets** phải hiển thị các target cần giám sát với trạng thái scrape phù hợp; dùng:

```promql
up{job="node"}
```

Giá trị `up=1` chứng tỏ lần scrape thành công, **không tự bảo đảm** mọi metric CPU đều được công bố hoặc mọi core được thu thập. Kiểm tra thêm raw selector.

### Bước 3 — Kiểm tra số CPU và nhịp cập nhật

```promql
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

```promql
count_over_time(
  node_cpu_seconds_total{job="node",mode="idle"}[5m]
)
```

Truy vấn đầu cho số logical CPU **đang có idle series**; truy vấn thứ hai trả số scrape mẫu trong 5 phút **cho từng series core**. Với scrape 15 giây, có thể mong đợi khoảng hai chục mẫu trong cửa sổ ổn định, nhưng không đòi một số tuyệt đối chính xác vì ranh giới thời gian, miss scrape và lúc target mới xuất hiện.

### Bước 4 — Xem idle-rate trước khi tính %

```promql
rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
```

Nếu rate quanh 0.85 cho một core, suy ra core đó có khoảng **15% non-idle** trong cửa sổ. Dùng:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

để tính CPU non-idle host. Sau khi đo được baseline ở trạng thái nhàn rỗi, tạo workload **kiểm soát và được phép** trong môi trường lab, rồi quan sát mức thay đổi. Không chạy stress test trên production hoặc chia sẻ một máy đang phục vụ người khác nếu chưa được cho phép.

### Bước 5 — Kiểm tra workload và tín hiệu bổ trợ

Quan sát cùng lúc:

```promql
node_load1{job="node"}
```

```promql
100 * avg by (job,instance) (
  rate(node_cpu_seconds_total{job="node",mode="iowait"}[5m])
)
```

```promql
100 * avg by (job,instance) (
  rate(node_cpu_seconds_total{job="node",mode="steal"}[5m])
)
```

Nếu CPU non-idle tăng nhưng iowait/steal gần 0 và latency ứng dụng chưa xấu, có thể máy đang tính toán thực sự và chưa bị saturation. Nếu non-idle tăng cùng iowait, hãy điều tra disk I/O. Nếu steal tăng trên VM, hãy kiểm tra tình trạng host/hypervisor.

## 12. Thiết kế dashboard Grafana theo đúng đơn vị

Một dashboard CPU nên trả lời **“mức CPU hiện tại bao nhiêu và có gây ảnh hưởng đến dịch vụ không?”**, thay vì chỉ có một gauge nhiều màu.

| Panel | PromQL / nguồn | Đơn vị hiển thị | Giải thích |
| --- | --- | --- | --- |
| Host non-idle | `100 × (1 - avg by(job,instance)(rate(idle[5m])))` | Percent (0–100) | % không idle trong 5 phút |
| Per-core non-idle | `100 × (1 - rate(idle[5m]))` | Percent (0–100) | Tìm core nóng bất thường |
| Busy core-equivalents | `sum by(job,instance)(1 - rate(idle[5m]))` | Core-equivalent | Số core tương đương non-idle |
| User/system/irq | Rate các mode được chuẩn hóa theo core count | Percent (0–100) | Xem CPU chạy ở đâu |
| I/O wait | `100 × avg(rate(iowait[5m]))` | Percent (0–100) | Tín hiệu điều tra I/O |
| Steal | `100 × avg(rate(steal[5m]))` | Percent (0–100) | Tín hiệu contention của VM |
| Load average | `node_load1`, `node_load5` | Load, không phải % | Bổ sung bối cảnh saturation |
| Scrape health | `up{job="node"}` | 0/1 | Phát hiện collector không được scrape |

Trong bảng, `idle` là cách viết tắt cho selector `node_cpu_seconds_total{job="node",mode="idle"}`, **không phải tên metric `idle` thật**. Khi thiết lập panel, sử dụng biểu thức hoàn chỉnh ở các phần trước.

### 12.1. Chọn cùng range trên các panel

Nếu panel non-idle dùng `rate(...[5m])` nhưng panel iowait dùng `irate(...[30s])`, hai panel sẽ phản ứng theo thời gian khác nhau, khiến người đọc hiểu sai tương quan. Có thể cố ý dùng hai phạm vi cho mục đích khác, nhưng nên **ghi rõ “5m average” hoặc “instant-like irate”** trên tiêu đề panel.

Với Grafana, datasource Prometheus có thể hỗ trợ biến như `$__rate_interval` để chọn range đủ lớn theo scrape cadence. Ví dụ:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[$__rate_interval])
  )
)
```

Biến này được **Grafana thay thế trước khi gửi PromQL**; nó **không phải cú pháp native PromQL chạy trực tiếp** trong Prometheus Expression Browser. Nếu kiểm tra ở Prometheus UI hoặc recording rule, dùng duration thật như `[5m]`.

### 12.2. Nhãn cho dashboard đa cluster

Nếu hệ thống có nhãn `cluster`, dùng:

```promql
100 * (
  1 -
  avg by (cluster, job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[5m])
  )
)
```

Một host có thể cùng tên ở hai cluster; nếu aggregation chỉ giữ `instance`, Prometheus có thể vô tình ghép hai nguồn. **Đừng tạo nhãn cluster giả trong query nếu hệ thống thực chưa instrument/discover nó**; cần chuẩn hóa label qua scrape/relabeling hoặc external labels/federation theo kiến trúc thật.

## 13. Recording rules và alerting rules cho CPU host

### 13.1. Recording rule để tái sử dụng CPU non-idle

```yaml
groups:
  - name: node-cpu-operational
    interval: 30s
    rules:
      - record: node:cpu_nonidle:ratio5m
        expr: |
          1 - avg by (job, instance) (
            rate(node_cpu_seconds_total{
              job="node",mode="idle"
            }[5m])
          )

      - record: node:cpu_nonidle_cores:rate5m
        expr: |
          sum by (job, instance) (
            1 - rate(node_cpu_seconds_total{
              job="node",mode="idle"
            }[5m])
          )
```

Ở đây recording rule đầu trả **tỷ lệ 0–1**, không nhân 100; rule thứ hai trả **core-equivalent**, không phải phần trăm. Đặt tên có gợi ý đơn vị và thời gian giúp tránh dùng sai trong alert hoặc panel. Nếu hệ thống có `cluster`, bổ sung nhãn đó vào mọi aggregation.

### 13.2. Alert mức non-idle cao kéo dài

```yaml
groups:
  - name: node-cpu-alerts
    rules:
      - alert: NodeHighCPUTime
        expr: |
          100 * (
            1 - avg by (job, instance) (
              rate(node_cpu_seconds_total{
                job="node",mode="idle"
              }[5m])
            )
          ) > 85
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "CPU non-idle cao trên {{ $labels.instance }}"
          description: "Mức non-idle >85% qua các lần đánh giá; kiểm tra iowait, steal, per-core, load và latency ứng dụng."
```

Giải thích:

- `[5m]` là **cửa sổ để tính rate**.
- `> 85` là **ngưỡng phần trăm** sau khi đã nhân 100.
- `for: 10m` yêu cầu biểu thức tiếp tục đúng đủ lâu qua các lần evaluation, **không phải** dùng dữ liệu 10 phút thay cho `[5m]`.
- Nếu CPU metric mất hẳn, alert có thể trả vector rỗng và **không firing**. Phải có alert riêng cho `up`, target missing và nguồn số liệu cần giám sát.

Ngưỡng 85% chỉ để minh họa. Một batch worker có thể chạy CPU 95% ổn định mà vẫn khỏe; một dịch vụ latency-sensitive với một thread nóng có thể gặp sự cố dù host trung bình chưa vượt 85%. Cảnh báo sản xuất nên dựa trên **SLO, run queue, saturation, môi trường ảo hóa và đặc điểm workload**.

### 13.3. Alert steal cao trên VM

```yaml
groups:
  - name: node-virtualization
    rules:
      - alert: NodeCPUStealElevated
        expr: |
          100 * avg by (job, instance) (
            rate(node_cpu_seconds_total{
              job="node",mode="steal"
            }[5m])
          ) > 5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "CPU steal >5% trên {{ $labels.instance }}"
```

Đây là ví dụ cho host ảo hóa có `steal` metric đáng tin; không áp dụng nguyên trạng cho mọi máy vật lý hoặc hạ tầng cloud. Một alert steal cao nên kèm kiểm tra hiệu năng ứng dụng và khả năng cấp phát vCPU của hạ tầng.

### 13.4. Kiểm tra file rules

```bash
promtool check rules node-cpu.rules.yml
```

Lệnh giúp phát hiện lỗi cú pháp/định dạng của file rules. **Nó không chứng minh** target đang có metric, rằng `mode="idle"` tồn tại hay ngưỡng đã phù hợp. Cần chạy expression trên dữ liệu staging/production-like và đối chiếu với công cụ host thực tế trước khi đưa vào cảnh báo.

## 14. Runbook: CPU% rỗng, âm, vượt 100 hoặc khác `top`

Nếu một query CPU đã chạy đúng cú pháp nhưng trả số bất thường, kiểm tra từ **target scrape → series CPU gốc → tốc độ từng core → aggregation → cách hiển thị**.

```mermaid
flowchart TD
    A["CPU% bất thường hoặc không có"] --> B{"node-exporter UP?"}
    B -->|Không| C["Kiểm tra Targets, port 9100, mạng và discovery"]
    B -->|Có| D{"Có node_cpu_seconds_total mode=idle?"}
    D -->|Không| E["Kiểm tra /metrics, collector,<br/>metric relabeling và nhãn"]
    D -->|Có| F{"rate idle đủ mẫu?"}
    F -->|Không| G["Kiểm tra scrape interval,<br/>staleness và count_over_time"]
    F -->|Có| H{"Số logical CPU ổn định?"}
    H -->|Không| I["Kiểm tra hotplug, trùng target<br/>và nhãn cluster/instance"]
    H -->|Có| J["So window, iowait, steal,<br/>CPU quota và công cụ OS"]
```

### 14.1. Bộ truy vấn chẩn đoán

**Trạng thái scrape:**

```promql
up{job="node"}
```

**Counter CPU idle gốc theo từng core:**

```promql
node_cpu_seconds_total{job="node",mode="idle"}
```

**Số logical CPU:**

```promql
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

**Đếm các samples trong range theo core:**

```promql
count_over_time(
  node_cpu_seconds_total{job="node",mode="idle"}[5m]
)
```

**Idle-rate trên từng core:**

```promql
rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
```

**Non-idle % trên mỗi host:**

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

**Breakdown CPU time theo mode, đơn vị core-equivalent:**

```promql
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",mode!~"guest|guest_nice"
  }[5m])
)
```

Kết quả breakdown ở đây **chưa được chia cho số core**. Nếu muốn % mode của toàn host, áp dụng công thức ở mục 7.1.

### 14.2. Khi `up=1` nhưng metric CPU không có

`up=1` chứng tỏ scrape HTTP thành công; nó không bảo đảm exporter đã công bố mọi metric mong muốn. Các nguyên nhân có thể là:

- CPU collector không được bật hoặc bản exporter/OS không hỗ trợ metric.
- Metric bị loại bởi `metric_relabel_configs` sau khi Prometheus tải endpoint.
- Giá trị `job`/`mode` khác ví dụ; selector không khớp nên vector rỗng.
- Exporter phát timestamps không hợp lệ/cũ hoặc ingest bị lỗi.
- Target mới xuất hiện, chưa có đủ mẫu để tính `rate(...[5m])`.

Hãy kiểm tra body endpoint và Targets, thay vì áp dụng `or vector(0)` cho tất cả truy vấn. **Không có mẫu** khác với **CPU thực sự idle 100%**.

### 14.3. Khi CPU% âm hoặc >100%

Với một host Linux ổn định và counter hợp lệ, idle-rate một core thường gần 0–1, nên biểu thức 100 × (1 − avg idle-rate) thường gần 0–100. Nếu vượt biên:

1. Kiểm tra có dùng **`sum`** thay vì **`avg`** trên nhiều core không. `1 - sum(rate(idle))` của host 8 core có thể âm sâu.
2. Kiểm tra có **nhân 100 hai lần** hay Grafana hiểu tỷ lệ 0–1 là tỷ lệ 0–100 không.
3. Kiểm tra reset, CPU hotplug/offline, scrape gap, mismatch clock và nhãn trùng giữa các host.
4. Kiểm tra có nhầm metric **counter giây CPU** với một gauge CPU% từ exporter khác hay không.
5. Kiểm tra bộ mode và nguồn exporter, nhất là trong môi trường ảo hóa hoặc container.

Có thể clamp chỉ để giới hạn **cách hiển thị** sau khi đã điều tra nguồn:

```promql
clamp_max(
  clamp_min(
    100 * (
      1 - avg by (job, instance) (
        rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
      )
    ),
    0
  ),
  100
)
```

**Không dùng clamp để sửa lỗi nguồn dữ liệu**; nó có thể che một counter/reset/label issue. Giữ cả biểu thức gốc để đối chiếu.

### 14.4. Vì sao khác `top` hoặc `mpstat`?

So sánh từng điều kiện:

- **Cửa sổ:** `top` có thể nhìn vài giây; `rate(...[5m])` lấy trung bình qua năm phút.
- **Định nghĩa:** `top` tách `us,sy,ni,id,wa,hi,si,st`; `1 - idle` bao gồm `wa` và `st`, trong khi một báo cáo CPU execution có thể không.
- **Phạm vi:** host metrics, PID và container metrics đo các tầng khác nhau.
- **Capacity:** logical CPUs của host khác vCPU quota/limit của Pod.
- **Thời gian:** restart, miss scrape và timestamp khác nhau có thể làm kết quả query lịch sử khác số hiện tại.

Khi điều tra, chọn cùng host, cùng khoảng, cùng khái niệm utilization và đối chiếu các mode, load cùng latency ứng dụng.

### 14.5. Host mất khỏi discovery nhưng aggregate vẫn trả số

Một truy vấn tính trung bình CPU trên những host **còn có dữ liệu** vẫn có thể chạy bình thường khi một host bị gỡ khỏi discovery. Nó không tự đếm được host đáng lẽ phải tồn tại. Kiểm tra tập target hiện hành với inventory/workload mong đợi.

```promql
absent_over_time(node_cpu_seconds_total{
  job="node",mode="idle"
}[10m])
```

Chỉ báo khi **không có bất kỳ** series phù hợp nào trong 10 phút. Nó **không phát hiện một host cụ thể** bị mất nếu những host khác vẫn có CPU metric. Để phát hiện per-host missing, cần nguồn danh sách host mong đợi hoặc selector chỉ đúng host đó.

## 15. Bài tập thực hành có đáp án

### Bài 1 — Một core idle-rate = 0,65

Một logical CPU có:

```text
rate(node_cpu_seconds_total{cpu="0",mode="idle"}[5m]) ≈ 0.65
```

**Câu hỏi:** % non-idle của core đó là bao nhiêu?

**Đáp án:** `(1 - 0.65) × 100 = 35%`. Không thể từ con số này biết ngay tỷ lệ user/system, iowait và steal trong 35%.

### Bài 2 — Bốn core không đồng đều

Idle-rate của bốn core là `0.85`, `0.50`, `1.00`, `0.15`.

**Câu hỏi:** % non-idle của host và số core-equivalent?

**Đáp án:**

```text
avg(idle)  = (0.85+0.50+1.00+0.15)/4 = 0.625
non-idle%  = (1 - 0.625)×100 = 37.5%
busy cores = (1 - 0.625)×4 = 1.5
```

Giá trị 1,5 là **logical CPU equivalents**, không phải 1,5%.

### Bài 3 — Chênh lệch hai core trong 60 giây

Cho hai core có `Δidle` lần lượt là 40 và 55 giây CPU trong 60 giây thực.

**Câu hỏi:** non-idle của từng core, toàn host và core-equivalent?

**Đáp án:**

```text
cpu0: (1 - 40/60)×100 ≈ 33.33%
cpu1: (1 - 55/60)×100 ≈  8.33%
host: (120 - (40+55))/120×100 ≈ 20.83%
cores: (120 - 95)/60 ≈ 0.4167
```

Không cộng 33,33% + 8,33% rồi gọi kết quả là % toàn host; phải lấy trung bình trên hai core.

### Bài 4 — Non-idle và execution khác nhau

Host có `idle 65%`, `iowait 20%`, `steal 5%`, các mode user/nice/system/irq/softirq tổng là 10%.

**Đáp án:** non-idle = `100 - 65 = 35%`. Phần thực thi được chọn trong ví dụ = **10%**. Khoảng chênh 25 điểm phần trăm nằm ở iowait và steal; không gọi 35% là thời gian CPU thực thi ứng dụng.

### Bài 5 — Sửa truy vấn âm trên host 8 core

Đồng nghiệp viết:

```promql
100 * (
  1 - sum by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

**Câu hỏi:** Tại sao kết quả có thể âm? Sửa thế nào?

**Đáp án:** tổng idle-rate của 8 core có thể khoảng 6 CPU-seconds/second, khiến `1 - 6 = -5`. Muốn tỷ lệ 0–100 phải lấy **trung bình**, không lấy tổng:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

Ở hệ thống nhiều cluster/jobs, nên giữ thêm các nhãn phân biệt nguồn.

### Bài 6 — Process CPU 250% có phải lỗi?

`100 × rate(process_cpu_seconds_total[5m])` trả **250** cho một tiến trình đa luồng trên host 8 logical CPU.

**Đáp án:** Không nhất thiết lỗi. Nó bằng **250% của một logical CPU**, hay **2,5 core-equivalents**. Nếu quy theo capacity 8 logical CPU của host và không có giới hạn khác, nó tương đương `2.5/8 × 100 = 31.25%` tổng capacity host. Không gọi trực tiếp 250 là 250% capacity toàn host.

### Bài 7 — Rate hay irate cho alert?

Một dashboard cần nhìn spike CPU ngắn; một alert cần CPU sustained >85% trong khoảng đủ dài.

**Đáp án:** dashboard có thể dùng `irate(idle[2m])` rồi tổng hợp để nhạy với spike, nhưng phải ghi rõ nó dễ nhiễu; alert thường ưu tiên `rate(idle[5m])` kết hợp `for: 10m`, hoặc thời gian phù hợp SLO. Không dùng `irate` để cảnh báo sustained chỉ vì nó phản ứng nhanh.

### Bài 8 — Container bị throttle khi host idle

Host non-idle 20%, nhưng Pod checkout latency tăng và metrics cgroup cho thấy CPU throttling cao.

**Đáp án:** Pod có thể đụng **CPU quota** dù host còn capacity. Kiểm tra `container_cpu_usage_seconds_total`, limit/quota, throttling, số worker và latency. Không dùng host non-idle thấp để loại trừ bottleneck cấp container.

### Bài 9 — Load average không phải %

Host có 16 logical CPU, `node_load1=8` và host non-idle 20%.

**Đáp án:** load mỗi core xấp xỉ `8/16 = 0.5`, **không phải 50% CPU**. Load có thể gồm tác vụ chờ I/O; không thể suy host CPU saturated chỉ từ một giá trị load. Xem CPU modes, run queue/PSI nếu có và latency thực tế.

### Bài 10 — Target biến mất nhưng CPU=0?

Dashboard dùng `... or vector(0)` nên sau khi host bị loại khỏi discovery, nó hiển thị 0%.

**Đáp án:** Đó có thể là **0 giả do bù missing data**, không chứng minh host đang idle. Phải phân biệt `up=0` (scrape failed), `up` vắng mặt (target có thể rời discovery) và giá trị CPU thực sự idle. Một cảnh báo độ phủ cần biết số host/target mong đợi.

## 16. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| CPU% >100 hoặc âm | Dùng `sum` thay `avg`, nhân 100 sai, mode bị double-count | Kiểm tra công thức và đơn vị |
| CPU% toàn host thấp nhưng một thread chậm | Một core bị bão hòa, workload đơn luồng | Xem CPU per-core và profiler |
| CPU non-idle cao, CPU execution không cao | `iowait` hoặc `steal` lớn | Tách mode, xem I/O và hypervisor |
| `node_load1` cao mà CPU% thấp | Tác vụ runnable/uninterruptible đang chờ | Điều tra run queue, I/O, PSI |
| Dashboard khác `top` | Window, định nghĩa non-idle, phạm vi đo khác | So cùng host, window và mode |
| `rate` rỗng | Chưa đủ mẫu, selector sai, exporter mới xuất hiện | Xem `count_over_time`, Targets |
| Có `up=1` nhưng thiếu CPU metric | Collector tắt, relabel drop, metric/labels khác | So body `/metrics` và TSDB |
| CPU nhảy sau scale/resize | Số core hoặc quota thay đổi | Kiểm tra count core và capacity |
| Alert CPU im lặng khi host mất | Biểu thức trả vector rỗng | Theo dõi target missing/coverage riêng |
| CPU container >100% | Quy theo **một core**, tiến trình đa luồng | Đổi đơn vị sang core-equivalent hoặc % quota |
| CPU host còn idle nhưng app bị throttled | Container chạm CPU limit | Xem cgroup throttling và latency |
| Tổng mode >100% | Cộng `guest/guest_nice` trùng user/nice hoặc nhãn sai | Loại mode trùng, kiểm tra nguồn |
| Một CPU mode rate giảm bất thường | Kernel iowait, reset, timestamp, ingest | Kiểm tra mode, source và cửa sổ |
| Cluster CPU trung bình nhìn ổn sau node mất | Chỉ aggregate các node còn dữ liệu | Đối chiếu inventory/replica mong đợi |

## 17. Checklist triển khai trong môi trường thực

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Nguồn dữ liệu đúng? | Host Linux có Node Exporter công bố `node_cpu_seconds_total` |
| Đã xác nhận collector/mode? | Có mỗi `cpu` một series `idle`, kiểm tra các mode khác |
| Cùng một host được scrape một lần? | Không trộn các backend, target identity ổn định |
| Cửa sổ rate đủ mẫu? | Phù hợp `scrape_interval` và có xử lý miss scrape |
| Đã xử lý reset? | `rate()` trên counter gốc **trước aggregation** |
| Đúng cách chuẩn hóa? | `avg` cho tỷ lệ host; `sum` cho core-equivalent |
| Phân biệt % và core-equivalent? | Dashboard/rule name nói rõ đơn vị |
| Định nghĩa utilization rõ? | Non-idle có gồm iowait và steal; execution modes được tách |
| Không cộng đôi guest? | `guest/guest_nice` không cộng riêng với user/nice |
| Nguồn multi-cluster đúng? | Giữ nhãn cluster/job/instance khi cần |
| Không nhầm với process/container? | Quota, host capacity và cgroup được hiểu đúng |
| Có tín hiệu saturation bổ trợ? | Load, CPU pressure/run queue, throttling và latency |
| No-data được nhận diện? | Có alert scrape/discovery/coverage riêng |
| Alert được thử nghiệm? | Kiểm tra PromQL, threshold, `for`, SLO và rollout |
| Security exporter được bảo đảm? | `/metrics` trên mạng kiểm soát, tránh mở công khai |

## 18. Tóm tắt

**Linux đo CPU bằng các bộ đếm thời gian tích lũy theo core và mode.** Node Exporter biểu diễn chúng thành `node_cpu_seconds_total{cpu,mode}` theo giây CPU. Để tính tỷ lệ CPU host trong một cửa sổ, phải biến counter thành **tốc độ tăng trên giây** bằng `rate()`, rồi chuẩn hóa theo số logical CPU.

Truy vấn non-idle thông dụng:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[5m])
  )
)
```

Hãy nhớ:

1. **`rate()` trước `avg/sum`** khi xử lý counter per-core.
2. **`avg(idle-rate)`** cho tỷ lệ CPU host; **`sum(1-idle-rate)`** cho số core-equivalent.
3. **Non-idle khác CPU execution** vì có thể bao gồm `iowait` và `steal`; tải CPU khác load average và saturation.
4. **CPU host khác CPU tiến trình/container**; process có thể dùng nhiều core, container có thể throttled dù host còn idle.
5. **Mất dữ liệu không bằng 0% CPU**; cần theo dõi scrape, discovery, labels và số host/replica mong đợi.

Khi đánh giá hiệu năng, kết hợp non-idle%, per-core, mode breakdown, load, latency ứng dụng và metrics quota/throttling. Đọc đúng CPU time là bước nền tảng để xây dashboard Grafana và alerting rules có ý nghĩa, thay vì chỉ đo một phần trăm không rõ định nghĩa.

### Tài liệu tham khảo chính thức

- [Prometheus — Monitoring Linux host metrics with the Node Exporter](https://prometheus.io/docs/guides/node-exporter/): cách scrape Node Exporter và metric `node_cpu_seconds_total`.
- [Prometheus — Query functions: rate, irate và increase](https://prometheus.io/docs/prometheus/latest/querying/functions/): tốc độ counter, reset, ngoại suy và thứ tự trước aggregation.
- [Prometheus — Operators and aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/): `avg by`, `sum by`, `count by` và ghép vector.
- [Linux kernel — The /proc Filesystem](https://www.kernel.org/doc/html/latest/filesystems/proc.html): các trường `/proc/stat`, CPU time modes và giới hạn của `iowait`.
- [Linux proc_stat(5)](https://man7.org/linux/man-pages/man5/proc_stat.5.html): giải thích user/nice/system/idle/iowait/irq/steal và đơn vị kernel ticks.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expression, `for` và thời điểm firing.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): lưu kết quả tính CPU cho dashboard và tái sử dụng.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape jobs, relabeling, timeout và interval.
