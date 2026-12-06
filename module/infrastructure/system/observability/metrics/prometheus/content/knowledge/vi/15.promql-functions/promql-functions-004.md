# resets và changes để quan sát đặt lại hoặc thay đổi giá trị

## 1. Mục tiêu

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics qua scrape, discovery và relabeling, lưu thành TSDB, rồi dùng PromQL cho Grafana, recording rules và cảnh báo. Bài này giải thích hai hàm `resets()` và `changes()` khi quan sát sự biến động của dữ liệu.

Hai câu hỏi tưởng giống nhau nhưng có ý nghĩa khác hẳn:

- **`resets(v range-vector)`:** đếm những lần **counter có dấu hiệu đặt lại** giữa các mẫu liên tiếp trong cửa sổ.
- **`changes(v range-vector)`:** đếm **mọi lần giá trị của một series thay đổi** giữa các mẫu liên tiếp.

Một counter tăng từ 100 lên 110 là **một change**, nhưng **không phải reset**. Một gauge giảm từ 10 xuống 5 có thể hoàn toàn bình thường; dùng `resets()` trên gauge dễ dẫn đến suy luận sai. Giá trị hàm trả về chỉ phản ánh **các mẫu Prometheus thực sự ghi nhận**, không phải nhật ký đầy đủ mọi sự kiện đã xảy ra bên trong ứng dụng.

**Mục tiêu học tập:** tính bằng tay hai hàm trên dữ liệu có timestamp; chọn đúng hàm cho counter/gauge/`up`/histogram; viết PromQL điều tra theo instance; nhận diện giới hạn do scrape thiếu mẫu hoặc nhãn bị trộn; và kiểm chứng trước khi đưa biểu thức vào alerting rule.

## 2. Phân biệt counter, gauge và histogram

| Kiểu metric | Ngữ nghĩa | Ví dụ | Hàm phù hợp khi điều tra |
| --- | --- | --- | --- |
| **Counter** | Tăng hoặc giữ nguyên theo thời gian, nhưng có thể giảm khi reset | `http_requests_total`, `process_cpu_seconds_total` | `resets()` để tìm dấu hiệu đặt lại; `rate()`/`increase()` để đo lưu lượng |
| **Gauge** | Có thể tăng, giảm hoặc đứng yên bình thường | `queue_depth`, `memory_usage_bytes`, `up` | `changes()` nếu cần đếm số lần giá trị đổi |
| **Classic histogram** | Nhiều series float `_bucket`, `_count`, `_sum` | `http_request_duration_seconds_count` | `resets()` trên các series bucket/count mang tính counter |
| **Native histogram** | Một sample histogram chứa count và bucket, có thể là counter/gauge histogram | `http_request_duration_seconds` dạng native | Cả hai hàm hỗ trợ; reset xét nhiều thành phần bên trong |

Một metric `queue_depth` giảm từ 9 xuống 4 có thể chỉ nghĩa là worker đã xử lý 5 tác vụ. Counter `http_requests_total` giảm từ 1000 xuống 10 có thể do exporter hoặc tiến trình khởi động lại, **nhưng cũng có thể do Prometheus đang nhìn nhầm hai backend như một instance**.

Với series float, PromQL không lưu một kiểu riêng để phân biệt counter với gauge; tên `_total` chỉ là quy ước. Luôn đọc định nghĩa metric trong instrumentation/exporter trước khi chọn hàm.

## 3. Dữ liệu đối chứng: tính bằng tay

Giả sử có ba series độc lập với sáu mẫu trong một range:

| Thời điểm | `http_requests_total` (counter) | `queue_depth` (gauge) | `up` (trạng thái) |
| --- | ---: | ---: | ---: |
| 12:00 | 95 | 5 | 1 |
| 12:01 | 100 | 5 | 1 |
| 12:02 | 105 | 7 | 0 |
| 12:03 | 4 | 7 | 0 |
| 12:04 | 12 | 7 | 1 |
| 12:05 | 15 | 8 | 1 |

**Lưu ý:** bảng là phép đối chứng **riêng cho từng cột**, không phải lịch scrape duy nhất hoàn toàn nhất quán. Trong hệ thống thật, nếu `up=0` vì scrape lỗi, metric từ cùng lần scrape thường không có mẫu mới. Ta cố ý tách các cột để hiểu logic đếm, còn phần vận hành sẽ xem xử lý scrape fail.

### 3.1. Counter

```text
95  -> 100 : tăng  → changes +1, resets +0
100 -> 105 : tăng  → changes +1, resets +0
105 -> 4   : giảm  → changes +1, resets +1
4   -> 12  : tăng  → changes +1, resets +0
12  -> 15  : tăng  → changes +1, resets +0

Kết quả: resets = 1, changes = 5
```

### 3.2. Gauge và trạng thái

```text
queue_depth: 5 -> 5 -> 7 -> 7 -> 7 -> 8  : changes = 2
up:          1 -> 1 -> 0 -> 0 -> 1 -> 1  : changes = 2
```

| Hàm trên dữ liệu tương ứng | Kết quả | Vì sao |
| --- | ---: | --- |
| `resets(http_requests_total[6m])` | **1** | Chỉ cặp 105 → 4 giảm |
| `changes(http_requests_total[6m])` | **5** | Cả năm cặp đổi giá trị |
| `changes(queue_depth[6m])` | **2** | Chỉ 5 → 7 và 7 → 8 đổi |
| `changes(up[6m])` | **2** | Có một chuyển DOWN và một chuyển UP |

Kết quả chỉ đúng khi cửa sổ chứa đủ sáu mẫu. Nếu query ở mốc khác, tập mẫu nằm trong cửa sổ sẽ khác. Với cả hai hàm, một biến động lớn **không** được đếm nhiều hơn một lần chỉ vì độ chênh lớn: `5 → 6` và `5 → 600` đều là **một change**.

## 4. Cách hoạt động của `resets()`

```promql
resets(http_requests_total{job="checkout"}[15m])
```

`resets()` nhận **range vector** và trả **instant vector** theo từng series. Đối với counter float, nếu mẫu mới **nhỏ hơn** mẫu ngay trước nó trong range thì Prometheus tính một lần reset:

```mermaid
flowchart TD
    A["Mẫu counter trong range"] --> B["So sánh hai mẫu liền nhau"]
    B --> C{"Mẫu mới nhỏ hơn mẫu trước?"}
    C -->|Có| D["Cộng 1 reset"]
    C -->|Không| E["Không cộng"]
    D --> F{"Còn cặp mẫu?"}
    E --> F
    F -->|Có| B
    F -->|Không| G["Trả số reset của từng series"]
```

**Ý nghĩa chính xác:** một giá trị `resets=1` cho thấy một lần giảm được **diễn giải như counter reset**. Nó không khẳng định một JVM đã restart đúng một lần. Counter có thể được tạo lại trong cùng tiến trình, bị thay nguồn đo, hoặc ghép nhầm từ các replica.

### 4.1. So sánh với `rate()` và `increase()`

```promql
rate(http_requests_total{job="checkout"}[5m])
```

```promql
increase(http_requests_total{job="checkout"}[5m])
```

`rate()` ước lượng tốc độ **mỗi giây**, còn `increase()` ước lượng lượng tăng trong cửa sổ. Cả hai xử lý những counter reset quan sát được và có thể ngoại suy ra mép cửa sổ. `resets()` chỉ đếm **lần đặt lại**; không phải số request, lượng tăng hay mức downtime.

Một truy vấn `resets()` thích hợp để điều tra reset; muốn dựng throughput dashboard hoặc SLI, nên dùng `rate()`/`increase()`.

## 5. Cách hoạt động của `changes()`

```promql
changes(queue_depth{job="worker"}[30m])
```

`changes()` cũng nhận range vector và trả instant vector, nhưng với dữ liệu float, nó đếm **mọi cặp giá trị liên tiếp không bằng nhau**, bất kể tăng hay giảm.

```text
10 -> 10 -> 12 -> 12 -> 11 -> 11 -> 14
       0      +1     0      +1     0      +1

changes = 3
```

Ứng dụng phổ biến:

- `changes(up{job="api"}[30m])`: số lần target đổi trạng thái scrape UP/DOWN được quan sát.
- `changes(process_start_time_seconds{job="api"}[1h])`: số lần giá trị **thời điểm bắt đầu tiến trình** mà exporter công bố thay đổi.
- `changes(leader_state[15m])`: số lần metric trạng thái leader đổi, **nếu** ứng dụng thật có metric đó.
- `changes(circuit_breaker_state[30m])`: quan sát sự chuyển trạng thái circuit breaker có số trạng thái hữu hạn.

**Khi không nên dùng:** một gauge như `memory_usage_bytes` có thể đổi ở hầu hết các lần scrape, nên `changes(memory_usage_bytes[30m])` lớn không tự chứng minh memory leak. Tương tự, một counter có traffic đều thường tăng ở mọi lần scrape; `changes(http_requests_total[30m])` không phải chỉ số request/giây.

### 5.1. Bảng so sánh

| Cặp mẫu float | `resets()` nếu coi là counter | `changes()` |
| --- | ---: | ---: |
| 100 → 100 | 0 | 0 |
| 100 → 110 | 0 | 1 |
| 110 → 3 | 1 | 1 |
| 3 → 4 | 0 | 1 |
| 4 → 0 | 1 | 1 |

Hãy nhớ: **`resets` phát hiện dấu hiệu reset của counter; `changes` đếm các lần giá trị khác đi**. Nếu dùng `resets` trên gauge, việc gauge giảm vẫn có thể bị hiểu là reset dù đó là hành vi bình thường.

## 6. Truy vấn PromQL điều tra theo instance

Giả sử job `checkout` có nhiều instance, mỗi instance được scrape trực tiếp và giữ nhãn `instance` ổn định.

### 6.1. Liệt kê series có counter reset

```promql
resets(http_requests_total{job="checkout"}[15m]) > 0
```

Toán tử so sánh `> 0` mặc định **lọc** các series có số reset dương và giữ giá trị số reset. Nếu muốn giá trị cờ 0/1 cho **những series đã hiện diện**, dùng:

```promql
resets(http_requests_total{job="checkout"}[15m]) > bool 0
```

Chú ý `bool` không tự sinh ra series chưa từng tồn tại. Một series bị mất khỏi service discovery vẫn có thể vắng mặt hoàn toàn, không xuất hiện dưới dạng số 0.

### 6.2. Dùng `max` khi cần xác định instance có dấu hiệu reset

```promql
max by (job, instance) (
  resets(http_requests_total{job="checkout"}[15m])
)
```

Một lần restart có thể làm nhiều counter series theo `route`, `method` và `code` cùng giảm. `max by (job,instance)` lấy số reset **lớn nhất** trên các series của instance, tránh cộng các dấu hiệu của cùng một reset rồi nhầm thành nhiều lần restart.

Để chỉ xem instance có dấu hiệu:

```promql
max by (job, instance) (
  resets(http_requests_total{job="checkout"}[15m])
) > 0
```

**Giới hạn:** `max` không phải bộ đếm chính xác số lần khởi động lại tiến trình. Các series có thể có thời gian xuất hiện khác nhau hoặc reset độc lập; một số lần restart không đủ mẫu để phát hiện.

### 6.3. Khi nào dùng `count` hoặc `sum`?

```promql
count by (job, instance) (
  resets(http_requests_total{job="checkout"}[15m]) > 0
)
```

Kết quả là **số series counter** có ít nhất một lần giảm trên một instance, **không phải số restart**. Nếu một lần khởi động lại khiến 40 chuỗi nhãn cùng reset, kết quả có thể là 40.

```promql
sum by (job) (
  resets(http_requests_total{job="checkout"}[15m])
)
```

Đây là **tổng số reset của các series**, không phải tổng số restart của máy/Pod. Chỉ dùng số này khi bạn thực sự muốn biết mức độ lan rộng của reset ở cấp series.

### 6.4. Dùng `changes(up)` khi nghi ngờ target flapping

```promql
changes(up{job="checkout"}[30m])
```

Với `up` là trạng thái 0/1:

```text
1 -> 1 -> 0 -> 0 -> 1 -> 1   → changes = 2
```

Hai lần chuyển tương ứng sang DOWN rồi trở lại UP. Điều đó **không** chứng minh JVM restart hai lần: endpoint metrics có thể lỗi mà tiến trình nghiệp vụ vẫn chạy. Để lọc các target đổi trạng thái nhiều:

```promql
changes(up{job="checkout"}[30m]) > 2
```

Ngưỡng `> 2` là ví dụ; cần điều chỉnh theo độ nhạy mong muốn và scrape interval thực tế.

### 6.5. Kiểm chứng bằng thời điểm bắt đầu tiến trình

```promql
changes(process_start_time_seconds{job="checkout"}[1h])
```

`process_start_time_seconds` thường là **gauge timestamp** giữ nguyên trong vòng đời của tiến trình. Một thay đổi ở đây là dấu hiệu hỗ trợ rằng exporter đang công bố một thời điểm khởi động mới; cần xác nhận bằng event rollout, container restart, log và trạng thái host.

Có thể tìm instance có **cả hai** dấu hiệu trong cùng một giờ:

```promql
(
  max by (job, instance) (
    resets(http_requests_total{job="checkout"}[1h])
  ) > 0
)
and on(job, instance)
(
  changes(process_start_time_seconds{job="checkout"}[1h]) > 0
)
```

Hai dấu hiệu xuất hiện trong **cùng một cửa sổ một giờ** không chứng minh chúng xảy ra **chính xác cùng timestamp**. Nếu exporter không công bố metric start time hoặc nó thiếu mẫu, biểu thức có thể rỗng dù có restart thực tế.

## 7. Tại sao phải tính trên từng series trước khi tổng hợp?

Hai replica A và B có counter độc lập:

```text
12:00 A = 100, B = 200  → tổng = 300
12:01 A = 5,   B = 305  → tổng = 310
```

A đã giảm từ 100 xuống 5; B tăng từ 200 lên 305. Nếu chỉ quan sát **tổng** hai instance, ta thấy 300 → 310, **không có dấu hiệu giảm**. Reset ở A bị sự tăng ở B che mất.

Nguyên tắc: áp dụng `resets()` trên từng series gốc, **sau đó** tổng hợp nếu cần. Cũng vậy, với counter throughput, áp dụng `rate()` trước `sum()` để xử lý reset riêng cho từng instance.

Không xóa hoặc ghi đè nhãn `instance` của nhiều tiến trình khác nhau chỉ để giảm cardinality. Nếu hai backend có metric độc lập nhưng cùng nhãn sau relabeling, Prometheus có thể mất danh tính chuỗi hoặc tạo xung đột. Một khi nguồn đã bị gộp **trước ingest**, PromQL không thể khôi phục danh tính của từng backend.

### 7.1. Rủi ro load balancer

```mermaid
flowchart LR
    P[Prometheus] -->|GET /metrics| LB[Load balancer]
    LB -->|lần 1| A[Instance A: counter 10000]
    LB -->|lần 2| B[Instance B: counter 800]
    LB -->|lần 3| A2[Instance A: counter 10020]
    LB -->|lần 4| B2[Instance B: counter 840]
```

Nếu mọi lần scrape mang nhãn `instance="checkout-lb"`, Prometheus có thể nhìn một series thay đổi `10000 → 800 → 10020 → 840`. `resets()` sẽ thấy các lần giảm, nhưng không có nghĩa A hay B restart. Cách đúng là scrape từng Pod/VM/exporter riêng, giữ nhãn ổn định, rồi dùng PromQL tổng hợp dữ liệu theo dịch vụ.

## 8. Cửa sổ thời gian và giới hạn quan sát

### 8.1. Một restart có thể không được nhận diện

```text
12:00:00  Prometheus scrape counter = 100
12:00:10  Tiến trình restart, counter về 0
12:00:50  Counter tăng nhanh trở lại 125
12:01:00  Prometheus scrape counter = 130
```

Hai mẫu Prometheus có là **100 và 130**; không có cặp giảm nào, nên `resets()` có thể trả **0** dù restart thật sự đã xảy ra. Các hàm PromQL không thể biết mọi chuyển biến giữa hai kỳ scrape.

Ngược lại, nếu counter restart **hai lần giữa cùng hai kỳ scrape**, nhưng Prometheus chỉ thấy một lần giảm, `resets()` cũng không tự đếm được hai sự kiện.

### 8.2. Một scrape lỗi không đồng nghĩa counter reset

```text
12:00  http_requests_total=100, up=1
12:01  scrape thất bại, up=0; không ghi metric nghiệp vụ mới
12:02  scrape phục hồi, http_requests_total=130, up=1
```

`changes(up[5m])` có thể ghi nhận hai chuyển trạng thái; `resets(http_requests_total[5m])` có thể là 0 vì các mẫu counter hợp lệ được quan sát là 100 và 130.

### 8.3. Window quá ngắn không đủ cặp mẫu

```promql
resets(http_requests_total[1m])
```

Nếu scrape interval cũng 1 phút, nhiều lúc range chỉ có một mẫu. **Một mẫu không thể cho biết có lần giảm giữa hai mẫu hay không**. Kết quả 0 (nếu có phần tử) không phải bằng chứng chắc chắn rằng tiến trình chưa restart.

Kiểm tra số mẫu:

```promql
count_over_time(http_requests_total{job="checkout"}[15m])
```

Chọn cửa sổ đủ chứa nhiều kỳ scrape; ví dụ với scrape 15 giây có thể bắt đầu từ `[5m]` hoặc `[15m]` tùy mục đích. Cửa sổ càng dài thì **một reset cũ vẫn được đếm trong nhiều thời điểm đánh giá**, nên đừng cộng các điểm trên biểu đồ rolling window như các sự kiện độc lập.

### 8.4. Range vector và cửa sổ trượt

Một instant selector như `http_requests_total{job="checkout"}` thường chọn **mẫu mới nhất còn hợp lệ** ở thời điểm đánh giá, với quy tắc lookback và staleness. Trong khi đó, `http_requests_total{job="checkout"}[15m]` chọn **nhiều mẫu trong cửa sổ 15 phút** để `resets()` và `changes()` so cặp.

Range selector thông thường dùng khoảng **mở bên trái, đóng bên phải**. Khi mẫu thể hiện lần reset đã rời cửa sổ, kết quả có thể trở về 0 dù TSDB vẫn còn lịch sử. Trong Grafana range query, một reset có thể được đếm ở nhiều bước đánh giá có cửa sổ chồng lấn: **không cộng các điểm trên đồ thị rolling window để suy ra số lần restart**.

## 9. Mất dữ liệu, staleness và kết quả rỗng

| Tình huống | Diễn giải phù hợp |
| --- | --- |
| Có nhiều mẫu counter nhưng không có cặp giảm | `resets=0` là kết quả quan sát trong range |
| Gauge có nhiều mẫu giống nhau | `changes=0` là kết quả quan sát |
| Chỉ một mẫu trong range | Không đủ cặp để phát hiện thay đổi |
| Target biến mất khỏi discovery | Không có scrape mới, series có thể biến mất khỏi truy vấn |
| Scrape lỗi, metric nghiệp vụ stale | Instant query có thể rỗng; range vẫn có thể chứa mẫu cũ |
| Selector không khớp series nào | Vector rỗng, **không phải một số 0** |

Đôi khi dashboard dùng:

```promql
sum(resets(http_requests_total{job="checkout"}[15m])) or vector(0)
```

Điều này có thể hữu ích nếu đã **định nghĩa rõ không có series = 0 sự kiện** trong chỉ số ấy. Nhưng nó cũng có thể che việc toàn bộ job biến khỏi discovery. **Không dùng `or vector(0)` mặc định để xóa trạng thái no-data.**

Một kiểm tra độc lập khi hoàn toàn **không có metric** phù hợp trong 10 phút:

```promql
absent_over_time(http_requests_total{job="checkout"}[10m])
```

Nếu job có nhiều instance, biểu thức chỉ báo khi **không có bất kỳ series phù hợp nào**; một instance mất dữ liệu có thể bị che bởi instance còn hoạt động. Cần so sánh tập target thực tế với số replica mong muốn để có độ phủ giám sát đúng.

### 9.1. `up` là trạng thái, không phải counter

`up=1` nghĩa là lần scrape gần nhất thành công; `up=0` nghĩa là scrape thất bại. Dùng:

```promql
changes(up{job="checkout"}[30m])
```

để đếm chuyển trạng thái 1 ↔ 0. Ngược lại:

```promql
resets(up{job="checkout"}[30m])
```

không phải phép đếm restart: chuyển 1 → 0 ở một gauge có thể bị `resets` diễn giải như float counter giảm. Nếu target bị loại khỏi discovery, `up` có thể biến mất thay vì ghi tiếp `up=0`. Vì vậy theo dõi flapping và độ phủ target là hai việc riêng.

## 10. Khi nào `changes()` có ích với trạng thái nghiệp vụ?

Giả sử ứng dụng instrument:

```text
leader_active{instance="node-a"} 1
leader_active{instance="node-b"} 0
```

Nếu node A đổi 1 → 0 → 1, `changes(leader_active{instance="node-a"}[30m])` có thể bằng 2. Nhưng nếu exporter **bỏ hẳn series** khi node không còn là leader, thay vì công bố giá trị 0, hàm không nhất thiết thấy được chuyển trạng thái. Muốn dùng `changes()` đáng tin cậy, nguồn dữ liệu nên xuất một series ổn định qua các trạng thái và có số giá trị được định nghĩa rõ.

Tên `leader_active` chỉ là metric minh họa, không phải tên mặc định của Prometheus.

### 10.1. Một change nhỏ và một change lớn đều là một lần

```text
A: 5 → 6
B: 5 → 600
```

Cả hai đều có `changes=1` nếu range chỉ chứa hai mẫu. Muốn phát hiện queue tăng tới giá trị không chấp nhận được, dùng ngưỡng:

```promql
queue_depth > 500
```

Muốn xem sự thay đổi giữa đầu và cuối khoảng cho gauge, có thể cân nhắc `delta(queue_depth[5m])` với ngữ nghĩa ngoại suy, không dùng `changes()` để suy ra tổng độ chênh.

## 11. Native histogram: quy tắc reset không chỉ là một số giảm

Khi Prometheus sử dụng **native histogram**, một sample chứa count, bucket và metadata schema thay vì chỉ một giá trị float. Với **counter histogram**, `resets()` xét những dấu hiệu như:

- Tổng **count** quan sát giảm.
- Một bucket giảm số quan sát, kể cả zero bucket nếu có.
- Bucket từng chứa quan sát nay biến mất.
- Zero-bucket width thu hẹp, hoặc thay đổi schema **không tương thích** với việc giảm độ phân giải hợp lệ.
- Chuyển giữa float sample và histogram sample trong cùng series được tính là reset theo semantics Prometheus hiện hành.
- Chuyển giữa native histogram kiểu counter và kiểu gauge cũng được tính là reset; không vì thế mà `resets()` trở thành hàm nên dùng cho gauge histogram.

**Lưu ý:** giá trị **sum** của histogram có thể giảm nếu có quan sát âm. Đó không nhất thiết là reset; Prometheus xử lý native histogram dựa vào cấu trúc bucket/count và schema thay vì chỉ nhìn sum.

Với metric được ingest thật sự dưới dạng **native histogram**:

```promql
resets(http_request_duration_seconds{job="checkout"}[30m])
```

Với **classic histogram**, các series `_bucket`, `_count`, `_sum` là float metrics tách biệt. Khi muốn biết số lượng quan sát có reset:

```promql
resets(http_request_duration_seconds_count{job="checkout"}[30m])
```

Hoặc xem bucket tổng:

```promql
resets(http_request_duration_seconds_bucket{
  job="checkout",le="+Inf"
}[30m])
```

Không loại nhãn `le` bằng metric relabeling: nó định danh ranh giới bucket và giúp classic histogram giữ đầy đủ cấu trúc.

### 11.1. `changes()` trên native histogram

`changes()` đếm lúc **giá trị histogram thay đổi** giữa các mẫu. Chuyển float → histogram hoặc histogram → float được tính là change. Nhưng chỉ thay đổi loại **counter histogram ↔ gauge histogram**, nếu các giá trị còn lại hoàn toàn giống nhau, **không** được tính là change theo tài liệu Prometheus hiện hành.

Histogram đo traffic thường thay đổi bucket/count ở hầu hết các lần scrape; vì vậy `changes(native_histogram[30m])` lớn không tự chứng minh restart.

Nếu cần tốc độ số quan sát của một **native counter histogram**:

```promql
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
```

Biểu thức này chỉ dành cho native histogram. Với classic histogram, dùng `rate(http_request_duration_seconds_count[5m])`. Nếu đổi phiên bản Micrometer/Prometheus client hoặc kiểu sample float ↔ histogram, `resets`/`changes` có thể tăng do **đổi biểu diễn**, không nhất thiết do JVM restart.

## 12. Runbook điều tra khi `resets()` tăng bất thường

```mermaid
flowchart TD
    A["resets(metric[15m]) > 0"] --> B{"Metric có thật là counter?"}
    B -->|Không| C["Nếu gauge: xem changes, delta và ngưỡng"]
    B -->|Có| D{"Target có định danh instance ổn định?"}
    D -->|Không| E["Kiểm tra load balancer, discovery, relabel"]
    D -->|Có| F{"Có bằng chứng restart tiến trình?"}
    F -->|Có| G["Đối chiếu process start time, Pod events và logs"]
    F -->|Không| H["Kiểm tra exporter, meter recreation, đổi client"]
    G --> I["Xem cửa sổ và tác động lên rate/increase"]
    H --> I
```

Quy trình thực hành:

1. **Mở series gốc:** xác định tên metric, loại float/native histogram và bộ nhãn `job/instance/route`. Tìm cặp mẫu giảm cụ thể.
2. **Đo lượng mẫu:** kiểm tra `count_over_time(...[15m])`, `scrape_interval` và số lần scrape lỗi.
3. **Đối chiếu trạng thái scrape:** xem `up`, `scrape_duration_seconds`, trang Status → Targets và `lastError`.
4. **Kiểm tra discovery/relabeling:** scraper có trỏ đúng từng Pod/VM/exporter không? Có đang scrape load balancer hay gắn trùng `instance`?
5. **Kiểm chứng vòng đời:** so `process_start_time_seconds`, Pod restart, deployment rollout, process logs và host events.
6. **Kiểm tra instrumentation:** một thư viện có tạo lại counter bên trong cùng tiến trình? Có chuyển kiểu metric khi nâng cấp?
7. **Đánh giá tác động và rollback:** xem `rate/increase`, dashboard Grafana, recording/alerting rules; so dữ liệu trước–sau cấu hình.

### 12.1. Bộ truy vấn dùng trong runbook

```promql
# Tìm reset theo từng series
resets(http_requests_total{job="checkout"}[30m])
```

```promql
# Reset cao nhất được quan sát trên từng instance
max by (job, instance) (
  resets(http_requests_total{job="checkout"}[30m])
)
```

```promql
# Thời điểm bắt đầu tiến trình có đổi không?
changes(process_start_time_seconds{job="checkout"}[30m])
```

```promql
# Trạng thái scrape đổi bao nhiêu lần?
changes(up{job="checkout"}[30m])
```

```promql
# Số mẫu có trong range
count_over_time(http_requests_total{job="checkout"}[30m])
```

```promql
# Tốc độ request cho từng instance
sum by (instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Các dòng bắt đầu bằng dấu `#` là chú thích minh họa trong tài liệu; nếu môi trường PromQL không chấp nhận comment, chỉ sử dụng phần biểu thức. Các tên metric cũng cần đối chiếu với exporter thật.

## 13. Thiết kế recording và alerting rules

### 13.1. Cảnh báo khi có dấu hiệu counter reset

Một file Prometheus rules minh họa:

```yaml
groups:
  - name: checkout-observability
    interval: 30s
    rules:
      - record: checkout:http_counter_resets:max15m
        expr: |
          max by (job, instance) (
            resets(http_requests_total{job="checkout"}[15m])
          )

      - alert: CheckoutUnexpectedCounterReset
        expr: checkout:http_counter_resets:max15m > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "Counter giảm trên instance {{ $labels.instance }}"
          description: "Kiểm tra process start time, rollout, URL scrape và nhãn instance."
```

Alert này là tín hiệu hỗ trợ **điều tra**, không phải bằng chứng lỗi ứng dụng nghiêm trọng. Một lần reset còn nằm trong cửa sổ 15 phút có thể khiến biểu thức dương ở **nhiều chu kỳ evaluation**. Vì vậy không được coi mỗi lần alert được đánh giá là một sự kiện restart mới.

### 13.2. Cảnh báo target flapping

```yaml
groups:
  - name: scrape-stability
    rules:
      - alert: ScrapeTargetFlapping
        expr: changes(up{job="checkout"}[30m]) >= 4
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.instance }} đổi trạng thái scrape nhiều lần"
```

Điều kiện yêu cầu ít nhất bốn lần chuyển UP/DOWN trong **cửa sổ 30 phút**. Thuộc tính `for: 5m` là khoảng thời gian điều kiện phải duy trì trước khi alert firing, **khác** range `[30m]` trong PromQL. Nếu target bị loại khỏi service discovery, alert này có thể không có series để báo, vì vậy cần kiểm tra số target/replica mong đợi riêng.

### 13.3. Chọn đúng truy vấn cho throughput

**Request mỗi giây:**

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

**Tổng mức tăng request ước tính trong 5 phút:**

```promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
)
```

**Số reset của counter:**

```promql
resets(http_requests_total{service="checkout"}[5m])
```

Ba truy vấn trả lời **ba câu hỏi khác nhau**. Không dùng `changes(http_requests_total[5m])` như một chỉ số throughput; counter có thể tăng hàng nghìn request giữa hai scrape nhưng `changes` chỉ tăng một lần cho cặp mẫu đó.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách giải quyết |
| --- | --- | --- |
| `resets(queue_depth[15m])` lớn | Dùng hàm dành cho counter trên gauge | Dùng `changes` hoặc phép so sánh/ngưỡng gauge |
| `changes(http_requests_total[30m])` lớn | Counter tăng ở hầu hết mỗi lần scrape | Dùng `rate`/`increase` nếu cần lưu lượng |
| Log có restart nhưng `resets=0` | Reset xảy ra giữa hai lần scrape, không thấy cặp giảm | Xem mẫu gốc, nhịp scrape và process start time |
| Nhiều counter cùng reset nên tưởng nhiều restart | Nhiều series theo method/route/code thuộc một process | Dùng `max by(instance)` và đối chiếu sự kiện thực |
| Reset tăng sau khi đưa LB vào scrape | Nhiều backend trả counter độc lập cùng nhãn | Scrape từng instance ổn định |
| `up` đổi nhưng counter vẫn tăng | Endpoint metrics lỗi rồi phục hồi, tiến trình chưa chắc restart | Theo dõi `changes(up)` riêng |
| Không có kết quả `resets` | Selector sai hoặc series không còn mẫu trong range | Kiểm tra `up`, Targets, discovery, lookback |
| Native histogram báo reset sau nâng cấp | Schema/bucket/type thay đổi | Kiểm tra bản Prometheus, client, kiểu mẫu |
| Recording rule báo 1 qua nhiều lần chạy | Một reset còn ở trong rolling window | Không cộng mỗi evaluation như một sự kiện mới |
| Alert không firing khi thiếu metric | Biểu thức reset không có phần tử thay vì trả 0/1 | Thiết kế alert no-data, độ phủ discovery riêng |

## 15. Bài tập thực hành và đáp án

### Bài A — Đếm trên counter float

Giả sử có sáu mẫu liên tiếp:

```text
http_requests_total: 10, 18, 18, 3, 8, 8
```

**Câu hỏi:** nếu cửa sổ chứa cả sáu mẫu, `resets` và `changes` bằng bao nhiêu?

**Đáp án:** `resets=1` tại cặp 18 → 3; `changes=3` tại 10 → 18, 18 → 3 và 3 → 8. Hai cặp giữ nguyên không được tính.

### Bài B — Gauge giảm có phải restart?

```text
active_connections: 12, 9, 9, 15, 8
```

**Đáp án:** `changes=3` (12 → 9, 9 → 15, 15 → 8). Nếu gọi `resets` trên gauge, hai lần giảm có thể bị đếm như “reset” nhưng đó không phải bằng chứng restart: số kết nối hoạt động tăng giảm bình thường.

### Bài C — Scrape UP/DOWN

```text
up: 1, 1, 0, 0, 1, 0, 1
```

**Đáp án:** `changes(up[...])=4` do bốn chuyển trạng thái 1 → 0, 0 → 1, 1 → 0, 0 → 1. Không có căn cứ để khẳng định ứng dụng restart bốn lần.

### Bài D — Một restart, nhiều counter series

Instance A có hai series `http_requests_total` phân biệt bằng nhãn `method`. Cả hai reset một lần khi tiến trình A restart. Instance B có hai series nhưng không reset.

**Câu hỏi:** `sum(resets(http_requests_total[30m]))` có thể bằng 2 không? Có phải hai lần restart?

**Đáp án:** Có thể bằng 2, vì có **hai series** cùng giảm. Không phải hai restart. Để xem theo instance:

```promql
max by (instance) (
  resets(http_requests_total[30m])
)
```

Kết quả có thể là A = 1, B = 0. Muốn xác nhận một restart, đối chiếu `process_start_time_seconds`, container events hoặc log.

### Bài E — Restart bị bỏ lỡ giữa hai lần scrape

Prometheus chỉ ghi:

```text
12:00:00  counter = 120
12:01:00  counter = 125
```

Nhưng exporter thực sự restart lúc 12:00:20 và counter đã tăng từ 0 lên 125 trước lần scrape tiếp theo.

**Đáp án:** `resets` có thể bằng **0** vì hai mẫu quan sát không thể hiện giảm. Đây là giới hạn của sampling, không phải bằng chứng không restart. Cần đối chứng với metric khởi động tiến trình hoặc log.

### Bài F — Classic hay native histogram?

Bạn thấy exporter trả:

```text
http_request_duration_seconds_bucket{le="0.1"} 100
http_request_duration_seconds_bucket{le="0.5"} 180
http_request_duration_seconds_bucket{le="+Inf"} 200
http_request_duration_seconds_count 200
```

**Câu hỏi:** dùng hàm nào để quan sát reset của số lần đo?

**Đáp án:** đây là **classic histogram**, nên dùng:

```promql
resets(http_request_duration_seconds_count[30m])
```

Nếu Prometheus thực sự ingest **native histogram** tên `http_request_duration_seconds`, có thể dùng `resets(http_request_duration_seconds[30m])` với quy tắc reset histogram đầy đủ. Đừng sao chép biểu thức native vào hệ thống chỉ có series classic `_bucket/_count/_sum`.

### Bài G — Chọn truy vấn theo mục tiêu

| Mục tiêu | Biểu thức |
| --- | --- |
| Request/giây | `rate(http_requests_total[5m])` |
| Số request tăng trong 5 phút | `increase(http_requests_total[5m])` |
| Counter có giảm trong 15 phút? | `resets(http_requests_total[15m]) > 0` |
| Trạng thái UP/DOWN đổi mấy lần? | `changes(up[30m])` |
| Thời điểm bắt đầu tiến trình đổi chưa? | `changes(process_start_time_seconds[1h]) > 0` |
| Gauge queue đang có bao nhiêu tác vụ? | `queue_depth` |
| Metric không có bất kỳ mẫu nào trong 10 phút? | `absent_over_time(metric[10m])` |

## 16. Checklist trước khi dùng trong sản xuất

| Câu hỏi | Điều kiện kiểm chứng |
| --- | --- |
| Đúng kiểu metric chưa? | Biết counter/gauge/native histogram từ instrumentation |
| Chọn đúng hàm chưa? | Reset counter → `resets`, thay đổi giá trị → `changes` |
| Cửa sổ có đủ mẫu? | Có nhiều cặp mẫu hợp lệ với scrape interval |
| Nhãn instance đã giữ nguyên? | Không trộn nguồn qua LB/relabeling |
| Có nhầm reset với restart không? | Đã đối chiếu start time, logs và sự kiện hạ tầng |
| Missing data đã được xử lý chưa? | Có kiểm tra `up`, discovery và cảnh báo no-data riêng |
| Có hiểu window trượt? | Một reset được đếm ở nhiều query steps |
| Có histogram native không? | Biết sample type và hành vi hàm theo phiên bản |
| Alert có phù hợp khi rollout bình thường? | Có kiểm tra staging, ngưỡng và suppression hợp lý |

## 17. Kết luận

**`resets()` đếm những lần counter có dấu hiệu đặt lại; `changes()` đếm mọi lần giá trị của cùng series đổi.** Cả hai dùng range vector và chỉ dựa trên **các mẫu thực tế Prometheus đã thu thập**. Với counter float, giảm giữa hai mẫu liên tiếp được xem là reset; với gauge, giảm có thể bình thường; với native histogram, việc phát hiện reset còn xét bucket, count và schema.

Muốn dùng hai hàm một cách đáng tin cậy, hãy scrape đúng từng instance, giữ nhãn định danh, chọn window đủ mẫu, đừng coi mỗi reset là một restart và đừng cộng reset của nhiều series rồi gọi là số sự kiện tiến trình. Kết hợp kết quả với `up`, service discovery, `process_start_time_seconds`, log và dữ liệu đối chứng trước khi thiết kế recording/alerting rules và dashboard Grafana.

### Tài liệu tham khảo chính thức

- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): định nghĩa `resets()`, `changes()`, `rate()`, `increase()` và native histogram.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vector, nhãn series, thời điểm đánh giá và staleness.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): các series classic histogram và giới hạn của sum với giá trị âm.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): chi tiết phát hiện reset ở count/bucket/schema.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): biểu thức cảnh báo và ngữ nghĩa `for`.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance` và metric `up`.
