# absent và absent_over_time để phát hiện dữ liệu không tồn tại

## 1. Vì sao cần truy vấn sự **vắng mặt** của dữ liệu?

Trong hệ thống Prometheus, một metric có giá trị bằng **0** và một metric **không tồn tại trong kết quả truy vấn** là hai tình huống khác nhau. Sự khác biệt đặc biệt quan trọng đối với cảnh báo vận hành:

- Một exporter đang được scrape thành công có thể xuất gauge `queue_depth=0`. Đây là **dữ liệu có mặt**, cho biết hàng đợi đang rỗng.
- Một target có `up=0` nghĩa là Prometheus **vẫn biết target**, nhưng lần scrape gần nhất thất bại.
- Nếu target bị loại khỏi discovery, bị đổi nhãn, bị xóa hoặc chưa bao giờ được scrape, selector `up{...}` có thể trả về **không có mẫu nào**. Khi đó biểu thức `up == 0` không nhất thiết phát hiện được sự cố.
- Với batch job, không xuất hiện dữ liệu mới có thể là lỗi vận hành, nhưng **metric vẫn được exporter hoặc Pushgateway trả lại với giá trị cũ** thì các hàm phát hiện vắng mặt cũng chưa đủ để xác định tác vụ bỏ lịch.

PromQL cung cấp hai hàm để kiểm tra tình trạng **không có series phù hợp**:

1. `absent(v)`: kiểm tra **instant vector** tại thời điểm đánh giá.
2. `absent_over_time(v[range])`: kiểm tra **range vector** trong một cửa sổ thời gian.

Bài học thuộc chương **Hàm PromQL** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Kỹ năng này kết nối chuỗi thời gian, scrape, discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana và xử lý vấn đề hiệu năng/cardinality.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Diễn giải đúng kiểu dữ liệu, cú pháp và kết quả của `absent()` và `absent_over_time()`.
2. Phân biệt `up=0`, một sample bằng 0, **instant vector rỗng** và **range vector không chứa mẫu**.
3. Hiểu giới hạn của lookback delta, staleness markers và khoảng chọn dữ liệu.
4. Viết alerts cho **mất toàn bộ job**, **mất một metric quan trọng** và **thiếu dữ liệu liên tục trong N phút**.
5. Giải thích vì sao một truy vấn `absent()` không tự động tìm được từng replica bị thiếu khi những replica khác vẫn hoạt động.
6. Dùng danh sách đối tượng kỳ vọng hoặc metric inventory để phát hiện **từng target** bị mất.
7. Tránh báo động giả do cấu hình selector, thời gian khởi động, thay đổi nhãn, retention hoặc tắt dịch vụ có chủ đích.

## 2. Dữ liệu ví dụ: lỗi scrape không giống mất target

Giả sử dịch vụ `checkout` có ba instance được kỳ vọng:

~~~text
Instance kỳ vọng:
  checkout-a:9100
  checkout-b:9100
  checkout-c:9100
~~~

Tại 10:00, Prometheus thực tế có các mẫu:

~~~text
up{job="checkout",instance="checkout-a:9100"} 1
up{job="checkout",instance="checkout-b:9100"} 0
~~~

Đọc đúng trạng thái:

| Instance | Có series `up` hiện tại? | Giá trị | Diễn giải |
| --- | --- | ---: | --- |
| `checkout-a:9100` | Có | 1 | Scrape thành công |
| `checkout-b:9100` | Có | 0 | Target được biết nhưng scrape lỗi |
| `checkout-c:9100` | Không | — | Không có series phù hợp ở thời điểm này |

Ta **không thể kết luận ngay** c đã ngừng hoạt động. Có thể c bị xóa khỏi Kubernetes, bị relabel drop, job bị đổi tên, query dùng sai label, scrape chưa từng bắt đầu hoặc dữ liệu đã stale.

### 2.1. Các truy vấn cơ sở

~~~promql
# Các target được Prometheus quan sát ở thời điểm đánh giá.
up{job="checkout"}

# Chỉ giữ những target có lần scrape gần nhất thất bại.
up{job="checkout"} == 0

# Thử tìm target c bằng selector cụ thể.
up{job="checkout",instance="checkout-c:9100"}
~~~

Với bộ dữ liệu ví dụ:

- Câu đầu trả a=1, b=0.
- Câu thứ hai trả **b=0**, vì phép so sánh thông thường **lọc những series không thỏa điều kiện**.
- Câu thứ ba trả **instant vector rỗng**.

Muốn biết “không có bất kỳ series nào cho target c” cần kiểm tra **sự hiện diện**, không chỉ so sánh giá trị.

## 3. Hàm `absent()`: phát hiện instant vector rỗng

### 3.1. Cú pháp

~~~promql
absent(v instant-vector)
~~~

`absent()` nhận một **instant vector** và trả:

- **Vector rỗng** nếu đối số chứa **ít nhất một sample**.
- **Instant vector gồm một sample có giá trị 1** nếu đối số **không chứa sample nào**.

Điểm nhấn: kết quả có thể chứa **một sample 1** hoặc **không có sample**. Hàm **không** trả “mỗi chuỗi đầu vào một cờ 0/1” giống toán tử so sánh `bool`.

### 3.2. Ví dụ một metric hoàn toàn vắng mặt

~~~promql
absent(nonexistent_metric{job="checkout"})
~~~

Nếu không có sample khớp, kết quả có hình thức:

~~~text
{job="checkout"} 1
~~~

Prometheus có thể suy ra nhãn `job="checkout"` từ matcher bằng chuỗi trong selector. Nó không tự thêm danh sách các instance đã tồn tại trong quá khứ.

Với metric đang có dữ liệu:

~~~promql
absent(up{job="checkout"})
~~~

Do a và b vẫn xuất hiện, kết quả là:

~~~text
<empty instant vector>
~~~

**Ý nghĩa chính xác:** không thể nói cả job checkout biến mất nếu ít nhất một sample `up` của job vẫn hiện diện.

### 3.3. Kiểm tra một target cụ thể

~~~promql
absent(up{job="checkout",instance="checkout-c:9100"})
~~~

Với ví dụ ở mục 2, kết quả:

~~~text
{job="checkout",instance="checkout-c:9100"} 1
~~~

Vì selector sử dụng matcher bằng giá trị cụ thể, Prometheus có thể suy ra hai nhãn `job` và `instance` cho sample kết quả. Nếu target c xuất hiện trở lại, hàm trả **vector rỗng**, kể cả khi `up=0`.

Đây là thiết kế hợp lý: `absent()` chỉ hỏi **có sample không?**, không hỏi **scrape thành công không?**.

### 3.4. Hàm không coi giá trị 0 là vắng mặt

~~~promql
absent(up{job="checkout",instance="checkout-b:9100"})
~~~

Vì b có sample `up=0`, kết quả vẫn là:

~~~text
<empty instant vector>
~~~

Nhớ rằng:

- `up == 0`: kiểm tra **giá trị 0** của các target hiện diện.
- `absent(up)`: kiểm tra **không có sample nào** của selector.
- Hai bài toán khác nhau, thường cần cảnh báo riêng.

### 3.5. Không phụ thuộc giá trị sample

Ví dụ metric `queue_depth` có:

~~~text
queue_depth{service="checkout"} 0
~~~

~~~promql
absent(queue_depth{service="checkout"})
~~~

trả vector rỗng, vì sample có mặt mặc dù giá trị là **0**.

Tương tự, nếu sample bằng một số âm, số rất lớn hoặc `NaN` nhưng vẫn hiện diện như một sample hợp lệ trong instant vector, `absent()` không diễn giải giá trị ấy thành “không có dữ liệu”. Việc so sánh giá trị là trách nhiệm của biểu thức khác.

## 4. Hàm `absent_over_time()`: phát hiện không có mẫu trong cả cửa sổ

### 4.1. Cú pháp

~~~promql
absent_over_time(v range-vector)
~~~

Ví dụ:

~~~promql
absent_over_time(up{job="checkout"}[10m])
~~~

Hàm trả:

- **Vector rỗng** nếu range vector đầu vào chứa **ít nhất một mẫu** của ít nhất một series phù hợp trong cửa sổ.
- **Instant vector một sample giá trị 1** nếu **không có mẫu nào** trong toàn bộ cửa sổ được chọn.

Các sample được đọc từ một *range selector* như `[10m]`. Hàm không đếm bao nhiêu mẫu hoặc đọc giá trị 0/1 bên trong; nó chỉ hỏi **cửa sổ có bất cứ sample nào không?**

### 4.2. So sánh với `absent()` tại cùng một thời điểm

Giả sử thời điểm đánh giá là **10:00**, target `checkout-c` từng có sample cuối vào **09:53** (7 phút trước) nhưng hiện không có sample mới, lookback delta mặc định là 5 phút và không có dữ liệu ở các mốc sau 09:53.

| Biểu thức | Kết quả tại 10:00 | Vì sao |
| --- | --- | --- |
| `up{instance="checkout-c:9100"}` | Không có sample | Mẫu 09:53 đã ngoài lookback 5 phút |
| `absent(up{instance="checkout-c:9100"})` | Một sample 1 | Instant vector rỗng |
| `absent_over_time(up{instance="checkout-c:9100"}[10m])` | Vector rỗng | Mẫu 09:53 **vẫn nằm trong cửa sổ 09:50–10:00** |
| `absent_over_time(up{instance="checkout-c:9100"}[5m])` | Một sample 1 | Không có mẫu trong cửa sổ 09:55–10:00 |

Đây là ví dụ minh họa khi không có staleness marker ảnh hưởng đến lựa chọn instant; trong thực tế cần xem thêm mục 7.

**Ý nghĩa:** `absent_over_time()` trả lời câu hỏi khắt khe hơn: “Trong cả khoảng vừa qua, có bất kỳ sample nào không?”, thay vì chỉ hỏi trạng thái tại **một mốc**.

### 4.3. Chọn khoảng phù hợp

~~~promql
# Không có sample trong 2 phút gần đây.
absent_over_time(my_heartbeat_metric[2m])

# Không có sample trong 15 phút gần đây.
absent_over_time(my_heartbeat_metric[15m])

# Không có sample trong 1 giờ gần đây.
absent_over_time(my_heartbeat_metric[1h])
~~~

Cửa sổ càng dài thì hàm **càng cần thời gian thiếu dữ liệu lâu hơn** trước khi trả sample 1, với điều kiện trước đó có dữ liệu đều đặn.

Không chọn cửa sổ quá ngắn so với scrape interval:

- Nếu scrape interval là 60 giây, cửa sổ `[30s]` có thể tình cờ không chứa sample tại một bước đánh giá bình thường.
- Nếu scrape interval là 15 giây và hệ thống đôi lúc scrape trễ, cửa sổ `[1m]` thường có khả năng chịu sai lệch hơn `[15s]`.
- Với remote write hoặc truy vấn từ backend từ xa, độ trễ ingest làm thời điểm dữ liệu sẵn sàng khác thời điểm sample được scrape.

Cửa sổ phù hợp phụ thuộc **độ trễ tối đa chấp nhận, chu kỳ scrape, jitter, failure mode và nguồn dữ liệu** chứ không có một con số áp dụng cho mọi job.

## 5. So sánh trực tiếp hai hàm

| Thuộc tính | `absent(v)` | `absent_over_time(v[W])` |
| --- | --- | --- |
| Kiểu đầu vào | Instant vector | Range vector |
| Phạm vi hỏi | Có sample ở thời điểm đánh giá không? | Có sample nào trong cửa sổ W không? |
| Kết quả khi có mẫu | Vector rỗng | Vector rỗng |
| Kết quả khi không có mẫu | Một sample giá trị 1 | Một sample giá trị 1 |
| Phụ thuộc lookback của instant selector? | Có, với selector thông thường | Range selector đọc mẫu trực tiếp trong cửa sổ W |
| Tự phát hiện giá trị metric bằng 0? | Không | Không |
| Tự phát hiện từng instance mất khi các instance khác còn? | Không | Không |
| Thích hợp | Mất hoàn toàn metric/job ngay tại một mốc | Không còn sample trong N phút |
| Ví dụ | `absent(up{job="checkout"})` | `absent_over_time(up{job="checkout"}[10m])` |

### 5.1. Bộ ba trạng thái cần phân biệt

Giả sử selector cụ thể `up{job="checkout",instance="checkout-c:9100"}`:

1. **Có sample 1**: `up==1` đúng, `up==0` sai; cả hai hàm absent **không phát tín hiệu**, nếu trong cửa sổ cũng có mẫu.
2. **Có sample 0**: `up==0` đúng, `absent(up)` vẫn không phát tín hiệu và `absent_over_time` vẫn không phát tín hiệu.
3. **Không có sample**: `up==0` thường không trả gì; `absent(up)` có thể trả 1; `absent_over_time(up[10m])` trả 1 **chỉ nếu suốt 10 phút không có mẫu**.

### 5.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Cần phát hiện điều gì?"] --> B{"Có target trong Prometheus nhưng scrape lỗi?"}
    B -->|"Có"| C["up == 0"]
    B -->|"Không / cần kiểm tra mất dữ liệu"| D{"Cần kiểm tra thời điểm hiện tại?"}
    D -->|"Có"| E["absent(metric{...})"]
    D -->|"Không, cần cả khoảng W"| F["absent_over_time(metric{...}[W])"]
    E --> G["Hàm trả 1 nếu vector đầu vào rỗng"]
    F --> H["Hàm trả 1 nếu không có mẫu nào trong W"]
    G --> I["Xác minh selector, owner và số đối tượng kỳ vọng"]
    H --> I
~~~

Sơ đồ này chỉ chọn loại kiểm tra; trong vận hành cần biết **có phải metric bắt buộc phải tồn tại hay không** trước khi biến kết quả thành cảnh báo.

## 6. Nhãn đầu ra: Prometheus chỉ suy ra được một phần thông tin

### 6.1. Kết quả không nhất thiết có đầy đủ nhãn mong muốn

Trong tình huống không có mẫu đầu vào, `absent()` và `absent_over_time()` cố gắng **suy ra các nhãn từ selector**. Với matcher bằng giá trị cụ thể:

~~~promql
absent(up{job="checkout",namespace="production"})
~~~

kết quả khi thiếu có thể mang:

~~~text
{job="checkout",namespace="production"} 1
~~~

Nhưng với selector regex:

~~~promql
absent(up{job=~"checkout|payment"})
~~~

nếu không có series nào khớp, hàm không thể biết **job nào trong hai job** cần cảnh báo. Nó chỉ trả **một sample tổng quát** (không tự tách thành hai sample `checkout` và `payment`).

Tương tự:

~~~promql
absent(up{job="checkout",instance=~"checkout-.*"})
~~~

không tạo một sample cho từng instance có thể khớp regex. Nó không có **nguồn inventory** để suy ra các instance đáng ra phải tồn tại.

### 6.2. Cấu trúc biểu thức ảnh hưởng cách suy ra nhãn

Ví dụ:

~~~promql
# Có matcher cụ thể; có thể suy ra job.
absent(up{job="checkout"})

# Biểu thức đã bị tổng hợp; không còn đủ thông tin matcher để suy ra nhãn.
absent(sum(up{job="checkout"}))
~~~

Khi đối số được biến đổi qua biểu thức tổng hợp như `sum(...)`, nhãn đầu ra của `absent()` có thể là **tập nhãn rỗng**, ngay cả khi trong biểu thức bên trong có matcher `job="checkout"`.

Không nên viết alert annotations dựa trên `{{ $labels.job }}` mà chưa xem **nhãn thực sự của vector kết quả**. Với cảnh báo theo từng job cố định, có thể dùng `labels:` trong alerting rule để bổ sung định danh:

~~~yaml
labels:
  service: checkout
  severity: warning
~~~

Đừng dựa vào regex selector để Prometheus tự suy ra danh sách những đối tượng mà bạn chưa cung cấp.

### 6.3. Bài toán “mỗi nhóm cần một cảnh báo” không tự giải được bằng absent

Giả sử có ba dịch vụ `checkout`, `payment`, `search`:

~~~promql
absent(up{job=~"checkout|payment|search"})
~~~

Nếu checkout và payment còn ít nhất một mẫu nhưng search biến mất, toàn bộ selector vẫn **không rỗng**. Kết quả `absent(...)` sẽ **rỗng**, hoàn toàn không báo search mất.

Muốn phát hiện từng nhóm, cần:

- Viết các alerts có selector cụ thể cho từng dịch vụ bắt buộc.
- Hoặc duy trì **metric inventory/expected** làm nguồn các danh tính cần tồn tại.
- Hoặc so sánh số replica dự kiến với các target/metrics được quan sát, có thiết kế nhãn ghép chính xác.

## 7. Lookback delta, staleness và scrape interval

### 7.1. Vì sao metric có thể “biến mất”?

Một instant vector selector như:

~~~promql
my_metric{job="checkout"}
~~~

thường chọn mẫu gần nhất trong **lookback delta** trước thời điểm đánh giá. Mặc định ở Prometheus Server là khoảng **5 phút**, có thể cấu hình lại.

Nếu không có sample mới trong khoảng đó, series có thể không còn hiện diện với selector instant, ngay cả khi TSDB vẫn lưu mẫu cũ.

Ngoài ra Prometheus có cơ chế **staleness markers** khi target hoặc series ngừng hiện diện. Những marker này làm instant selector dừng dùng một sample cũ như dữ liệu hiện tại.

**Hệ quả:** `absent(metric)` có thể xuất hiện **trước khi** toàn bộ một khoảng dài không còn mẫu, trong khi `absent_over_time(metric[30m])` vẫn im lặng nếu lịch sử 30 phút còn sample.

### 7.2. Range selector và staleness marker

Range vector selector đọc các mẫu **trong cửa sổ đã chỉ định**; các stale markers không được xem là mẫu bình thường để tính hàm range. Nếu trước khi target mất vẫn có sample trong `[10m]`, `absent_over_time(metric[10m])` có thể tiếp tục rỗng cho đến khi sample cuối ra khỏi cửa sổ.

Điều đó không mâu thuẫn với việc `absent(metric)` đã phát hiện instant vector rỗng.

### 7.3. Lựa chọn cửa sổ đối với alert

Giả sử scrape interval 15 giây, Prometheus đánh giá rules mỗi 30 giây. Có hai cách biểu diễn “không có dữ liệu đủ lâu”:

**Cách A — kiểm tra instant và dùng `for`:**

~~~yaml
- alert: CheckoutNoMetricNow
  expr: absent(up{job="checkout"})
  for: 10m
~~~

Ở đây biểu thức `absent(...)` phải liên tục trả sample trong **10 phút đánh giá liên tiếp** (trừ trường hợp keep_firing_for, restart, missing evaluations... tùy cấu hình rule engine).

**Cách B — kiểm tra cửa sổ lịch sử:**

~~~yaml
- alert: CheckoutNoMetricForTenMinutes
  expr: absent_over_time(up{job="checkout"}[10m])
~~~

Hàm chỉ bắt đầu trả sample 1 khi **không còn bất kỳ mẫu nào trong cửa sổ 10 phút** tại thời điểm đánh giá. Không cần thêm `for: 10m` để đạt ý nghĩa cửa sổ tối thiểu mười phút.

Nếu viết đồng thời:

~~~yaml
- alert: CheckoutNoMetricLonger
  expr: absent_over_time(up{job="checkout"}[10m])
  for: 10m
~~~

thì cảnh báo đòi hỏi **một cửa sổ không mẫu đủ 10 phút** và sau đó điều kiện ấy còn đúng **10 phút đánh giá nữa**. Với dữ liệu đã từng đều đặn, thời gian từ sample cuối tới firing có thể gần 20 phút cộng độ lệch lịch đánh giá. Điều này đôi khi có chủ đích, nhưng thường là nhầm lẫn.

Cả hai kiểu đều phụ thuộc cách Prometheus vận hành, thời gian đánh giá và quy tắc alert. Chọn dựa trên mục tiêu cụ thể, không mặc định `absent_over_time[10m]` luôn tốt hơn `absent(...) for:10m`.

## 8. Viết alerting rules cho dữ liệu không tồn tại

### 8.1. Phát hiện toàn bộ job checkout biến mất

~~~yaml
groups:
  - name: checkout-presence
    interval: 30s
    rules:
      - alert: CheckoutScrapeTargetsMissing
        expr: |
          absent(up{job="checkout"})
        for: 5m
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "Không còn target nào của checkout trong Prometheus"
          description: "Không tìm thấy up{job=\"checkout\"} liên tục trong 5 phút."
~~~

Cảnh báo này kiểm tra **toàn bộ job không còn series `up` nào**. Nó **không** phát hiện một trong mười replica bị mất nếu chín replica vẫn tồn tại.

Điều này có thể phù hợp khi dịch vụ phải luôn có **ít nhất một target**. Với dịch vụ có quy mô 10 replicas theo yêu cầu, phải bổ sung kiểm tra **số target mong đợi**, không coi `absent(up{job="checkout"})` là đủ.

### 8.2. Phát hiện không có mẫu trong 15 phút

~~~yaml
groups:
  - name: checkout-data-window
    interval: 1m
    rules:
      - alert: CheckoutMetricAbsentFor15Minutes
        expr: |
          absent_over_time(
            http_server_requests_seconds_count{job="checkout"}[15m]
          )
        labels:
          severity: warning
          service: checkout
        annotations:
          summary: "Không có mẫu HTTP request metric trong 15 phút"
          description: "Không thấy bất kỳ sample nào của http_server_requests_seconds_count trong 15 phút."
~~~

Giới hạn: `http_server_requests_seconds_count` là metric chỉ tồn tại khi instrumentation đã tạo meter tương ứng; nếu ứng dụng **chưa hề nhận request**, nó có thể chưa tạo series, dù ứng dụng vẫn khỏe. Trong trường hợp chỉ cần biết exporter còn sống, nên giám sát `up` hoặc một heartbeat được **xuất đều đặn**, không mặc định HTTP count phải luôn tồn tại.

### 8.3. Kiểm tra cả scrape failure và target mất

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Scrape thất bại tại {{ $labels.instance }}"

      - alert: CheckoutAllTargetsMissing
        expr: absent(up{job="checkout"})
        for: 5m
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "Không thấy target checkout"

      - alert: CheckoutUpMetricAbsentOverTime
        expr: absent_over_time(up{job="checkout"}[15m])
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "Không có up của checkout trong 15 phút"
~~~

Hai alert sau có thể **cùng firing** nếu job đã biến mất đủ lâu. Đây là lựa chọn về mức độ cảnh báo và mục tiêu vận hành; nên xác định quan hệ grouping/inhibition trong Alertmanager để tránh thông báo trùng gây nhiễu.

**Không dùng**:

~~~yaml
# Sai nếu định chỉ cảnh báo target down:
- alert: ScrapeFailedWrong
  expr: up{job="checkout"} == bool 0
~~~

Với `bool`, target khỏe vẫn trả một sample giá trị 0, và Prometheus alerting dựa vào **sự hiện diện của phần tử vector**, không tự coi 0 là “không kích hoạt”. Dùng `up == 0` để lọc target lỗi.

### 8.4. Kiểm tra cú pháp và trạng thái rule

Sau khi cập nhật tệp rules:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
~~~

Lệnh kiểm tra cú pháp và cấu trúc rules; nó **không** chứng minh selector có dữ liệu, cửa sổ hợp lý hay nghiệp vụ cần metric đó thật.

Trong Prometheus UI, xem mục **Rules**, **Alerts**, kiểm tra Pending/Firing/Inactive và giá trị biểu thức ở chế độ **Table**. Theo dõi cả cách Alertmanager grouping, silencing và inhibition diễn giải các nhãn kết quả.

## 9. Phát hiện từng target biến mất bằng inventory/expected metrics

### 9.1. Vì sao `absent()` không thể tự suy ra từng Pod?

Giả sử kỳ vọng a, b, c. Nếu a và b vẫn có `up`:

~~~promql
absent(up{job="checkout"})
~~~

sẽ trả vector rỗng. Không có thông tin nào trong biểu thức cho Prometheus biết **instance c là đối tượng bắt buộc**.

Nếu danh sách instance cố định, có thể khai báo alerts riêng:

~~~promql
absent(up{job="checkout",instance="checkout-c:9100"})
~~~

Nhưng nếu Kubernetes tạo Pod mới với tên/IP động, phương pháp viết cứng instance không bền vững.

### 9.2. Dùng nguồn inventory làm danh sách kỳ vọng

Giả sử bạn có một metric **do hệ thống inventory tự xuất**:

~~~text
expected_scrape_target{job="checkout",instance="checkout-a:9100"} 1
expected_scrape_target{job="checkout",instance="checkout-b:9100"} 1
expected_scrape_target{job="checkout",instance="checkout-c:9100"} 1
~~~

Trong khi `up` chỉ có a, b. Khi đó:

~~~promql
expected_scrape_target{job="checkout"} == 1
unless on(job, instance)
up{job="checkout"}
~~~

Kết quả:

~~~text
expected_scrape_target{job="checkout",instance="checkout-c:9100"} 1
~~~

Đây là cách dùng **toán tử tập hợp `unless`** để giữ những sample phía trái không có đối tượng matching bên phải.

**Phân biệt các trạng thái:**

- `up=0`: series tồn tại ở phía phải, nên `unless` **không đánh dấu là missing**. Viết alert `up == 0` riêng.
- Missing c: không có series `up` khớp, nên c được giữ ở kết quả.
- Nếu metric `expected_scrape_target` cũng mất, `unless` **không biết c phải tồn tại**. Inventory cũng phải được giám sát.

Metric `expected_scrape_target` trong ví dụ là **metric giả định**, không phải metric tự sinh sẵn của Prometheus. Trong Kubernetes, có thể xây logic dựa trên metrics từ kube-state-metrics như số replicas desired/available, nhưng phải chuẩn hóa nhãn và hiểu rằng **desired replicas** không nhất thiết tương ứng trực tiếp với số scrape targets (một Pod nhiều exporter/port; một job có nhiều target cho một Pod).

### 9.3. So sánh số target với số replica kỳ vọng

Nếu bạn có metric ổn định biểu diễn số target kỳ vọng theo `service`:

~~~text
service_scrape_targets_expected{service="checkout",namespace="production"} 3
~~~

và series `up` đã được gắn cùng nhãn:

~~~promql
service_scrape_targets_expected{service="checkout"}
>
on(service, namespace)
(
  count by (service, namespace) (
    up{service="checkout"}
  )
)
~~~

Điều kiện chỉ giữ những service có số target kỳ vọng lớn hơn số target quan sát được **khi cả hai vế có dữ liệu để ghép**.

**Bẫy:** nếu count bên phải **không có sample** vì hoàn toàn không còn `up`, phép so sánh không tạo số 0 tự động. Cần một giải pháp có inventory để bù count=0 có cùng labels hoặc dùng cảnh báo riêng cho missing toàn job. Ví dụ:

~~~promql
service_scrape_targets_expected{service="checkout"} > 0
unless on(service, namespace)
count by (service, namespace) (up{service="checkout"})
~~~

Vế `unless` chỉ phát hiện **không còn series count nào** cho service tương ứng. Có thể dùng kết hợp với phép so sánh số lượng ở trên để bao phủ cả hai trường hợp.

Không sử dụng `or vector(0)` một cách máy móc trong bài toán **nhiều service**, vì vector 0 mặc định **không có nhãn service/namespace** để ghép cho từng nhóm.

## 10. Dữ liệu **không tồn tại** khác dữ liệu **không thay đổi**

### 10.1. Counter không tăng vì không có request

Giả sử ứng dụng vẫn xuất:

~~~text
http_requests_total{service="checkout"} 2000
~~~

vào mỗi lần scrape, nhưng không có request mới suốt 30 phút; giá trị vẫn là 2000 ở tất cả các mẫu.

~~~promql
absent_over_time(http_requests_total{service="checkout"}[30m])
~~~

trả vector rỗng vì **có rất nhiều sample**, dù giá trị counter không đổi.

Nếu muốn giám sát “có ít nhất một request trong 30 phút không?”, cần diễn đạt bằng mức tăng counter, ví dụ:

~~~promql
increase(http_requests_total{service="checkout"}[30m]) == 0
~~~

hoặc với nhiều replica:

~~~promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[30m])
) == 0
~~~

Các công thức này chỉ có ý nghĩa **khi metric có đủ dữ liệu** trong cửa sổ để tính increase và khi nghiệp vụ thật sự kỳ vọng có request. Nếu metric vắng mặt hoàn toàn, kết quả không tự trở thành số 0; kiểm tra sự thiếu sample **riêng**.

Nếu hệ thống chỉ phát series sau request đầu tiên, “không có sample” có thể là hành vi bình thường trước khi route được gọi. Vì thế cần định nghĩa rõ **hợp đồng instrumentation** trước khi thiết lập alert.

### 10.2. Pushgateway vẫn scrape được metrics cũ

Một batch job đẩy snapshot tới Pushgateway lúc 02:00, rồi **không chạy tiếp**. Pushgateway tiếp tục trả cùng snapshot ở các lần scrape sau.

~~~promql
absent_over_time(batch_last_run_success{job="nightly_job"}[24h])
~~~

có thể luôn rỗng vì Prometheus **liên tục nhận mẫu** từ Pushgateway, dù giá trị stale theo **ngữ nghĩa nghiệp vụ**.

Để phát hiện batch bỏ lịch, dùng thời điểm lần push hoặc lần hoàn thành:

~~~promql
time() - push_time_seconds{job="nightly_job"} > 27 * 3600
~~~

hoặc:

~~~promql
time() - batch_last_run_timestamp_seconds{job="nightly_job"} > 27 * 3600
~~~

Khi nhóm biến mất hoàn toàn, cần cảnh báo missing riêng:

~~~promql
absent(push_time_seconds{job="nightly_job"})
~~~

**Kết luận:** `absent_over_time` không phải một hàm đo “metric đã bao lâu chưa thay đổi giá trị”. Nó chỉ biết **có hay không có sample trong khoảng dữ liệu**.

### 10.3. Heartbeat metric và tính tin cậy

Một heartbeat tốt cho Prometheus cần có contract rõ:

- Target được scrape đều đặn hoặc pusher cập nhật timestamp nghiệp vụ đúng lúc.
- Nhãn nhận diện workload ổn định, không dùng ID thay đổi theo từng request.
- Biết chính xác lúc nào metric phải hiện diện và kỳ vọng tối thiểu theo lịch.
- Biết liệu exporter có giữ giá trị cũ hay không.

Nếu exporter luôn xuất `heartbeat 1` dù quá trình xử lý nghiệp vụ bị treo, `absent_over_time(heartbeat[5m])` **không phát hiện** treo nghiệp vụ. Cần heartbeat timestamp thực sự được cập nhật bởi logic cần theo dõi.

## 11. Dùng `offset` và `@` để điều tra thiếu dữ liệu trong quá khứ

Hai hàm absent có thể đi cùng các modifier thời gian để điều tra sự cố đã diễn ra.

### 11.1. Kiểm tra thiếu dữ liệu một giờ trước

~~~promql
absent(up{job="checkout"} offset 1h)
~~~

Tại thời điểm đánh giá T, biểu thức hỏi liệu instant selector `up{job="checkout"}` **tại mốc T - 1 giờ** có rỗng không.

Để kiểm tra toàn bộ cửa sổ 10 phút **kết thúc một giờ trước**:

~~~promql
absent_over_time(up{job="checkout"}[10m] offset 1h)
~~~

Đây là câu hỏi lịch sử khác với “có mẫu trong 10 phút hiện tại không”.

### 11.2. Cố định Unix timestamp

~~~promql
absent(up{job="checkout"} @ 1704067200)

absent_over_time(
  up{job="checkout"}[10m] @ 1704067200
)
~~~

Mốc `1704067200` tương ứng **2024-01-01 00:00:00 UTC**. Dùng khi muốn tái hiện một sự cố trong dữ liệu lịch sử **nếu TSDB còn retention ở mốc đó**.

Lưu ý:

- `@`/`offset` được đặt trên **selector** (hoặc range selector) bên trong hàm absent, không đặt tùy ý sau lời gọi hàm.
- `@` dùng **Unix seconds**, không dùng epoch milliseconds.
- `absent_over_time(metric[10m] @ timestamp)` kiểm tra **cửa sổ kết thúc ở timestamp**, không đọc đúng một sample đơn lẻ.
- Nếu truy vấn ngoài retention, hàm có thể trả 1 dù lúc đó hệ thống **từng có dữ liệu** nhưng hiện không còn lưu. Đừng diễn giải thiếu dữ liệu trong TSDB cũ là bằng chứng service đã ngừng chạy.

### 11.3. Điều tra timeline có staleness

Nếu muốn biết khoảng nào không có bất cứ sample nào trong 10 phút trước từng bước, chạy range query:

~~~promql
absent_over_time(up{job="checkout"}[10m])
~~~

trên khoảng thời gian nhiều giờ trong Prometheus UI/Grafana. Điểm xuất hiện giá trị **1** cho biết ở bước đánh giá đó cửa sổ tương ứng không chứa sample phù hợp.

Tuy nhiên, khi job có nhiều target, nếu **ít nhất một target** có sample, biểu thức tổng thể không báo “một target khác đã mất”. Muốn dựng timeline từng đối tượng bắt buộc, cần selector cụ thể hoặc nguồn inventory.

## 12. Tối ưu cardinality và chi phí truy vấn

### 12.1. Truy vấn `absent` không tự làm tăng số time series được scrape

Các hàm `absent()` và `absent_over_time()` tạo **kết quả tại thời điểm truy vấn**; chúng không bắt exporter thu thập thêm dữ liệu và không tự tạo thêm series trong TSDB chỉ vì truy vấn được đánh giá.

Tuy nhiên:

- Nếu lưu kết quả vào **recording rule**, bạn sẽ ghi các time series mới có tên recording rule.
- Nếu dùng matcher rộng để tìm sự vắng mặt trên khối lượng dữ liệu lớn, truy vấn vẫn phải kiểm tra các series và có thể gây tải.
- Với range selector dài và cardinality cao, lượng dữ liệu cần truy xuất lớn hơn.
- Một alert cho hàng nghìn selector cố định có thể tạo chi phí quản trị và nhãn cao; không sinh một alert rule thủ công cho mỗi Pod động nếu có cách tốt hơn bằng inventory.

### 12.2. Chọn selector vừa chính xác vừa bền vững

~~~promql
# Chọn đích cụ thể của một job:
absent(up{job="checkout"})

# Có thêm namespace khi nhãn này thật sự tồn tại trên up:
absent(up{job="checkout",namespace="production"})
~~~

Nếu bạn giả định `namespace` đã được relabel từ Kubernetes nhưng thực tế metric `up` chưa có nhãn ấy, biểu thức thứ hai **luôn trả 1** dù job vẫn chạy.

Vì vậy hãy kiểm tra:

~~~promql
up{job="checkout"}
~~~

trước, xem nhãn thực tế ở **Table**, sau đó mới viết selector absent. Tránh copy nhãn từ dashboard khác mà không kiểm tra schema thực tế.

### 12.3. Không dùng nhãn quá động để theo dõi sự hiện diện

Ví dụ này mong manh:

~~~promql
absent(up{job="checkout",pod="checkout-6bb4fdc7d5-g9abc"})
~~~

Pod có thể được thay mới sau rollout, và label `pod` chuyển sang tên khác. Alert cũ khi đó báo thiếu Pod đã **được thay thế đúng cách**, không nhất thiết là sự cố dịch vụ.

Nếu kỳ vọng là **ít nhất một instance của service**, dùng nhãn ổn định như `job`, `service` và `namespace`. Nếu kỳ vọng là **đủ N replicas**, đối chiếu số replica dự kiến từ orchestrator hoặc nguồn inventory tin cậy thay vì đóng đinh tên Pod.

## 13. Hành vi của alerting rules, Grafana và biểu đồ

### 13.1. Hàm absent trả 1 hoặc rỗng, không trả 0

Với hàm:

~~~promql
absent(up{job="checkout"})
~~~

khi có metric, biểu thức trả **vector rỗng** chứ không trả `0`.

Khi không có metric, hàm trả một sample giá trị **1**.

Điều này rất hợp với Prometheus alerting rules: khi có sample 1, alert có thể ở trạng thái pending/firing theo `for`; khi expression rỗng, alert không còn điều kiện kích hoạt.

### 13.2. Vì sao Grafana có thể hiển thị “No data”?

Dashboard hiển thị **No data** khi vector trống; đó là kết quả **bình thường** của `absent()` khi dữ liệu mục tiêu tồn tại.

Nếu bạn muốn panel hiển thị cờ số **0/1** thay vì “No data”, có thể dùng fallback cho **một kiểm tra toàn cục**:

~~~promql
absent(up{job="checkout"}) or vector(0)
~~~

Ý nghĩa:

- Nếu không có bất kỳ `up{job="checkout"}`: vế trái trả 1, fallback không cần dùng.
- Nếu có ít nhất một sample `up`: vế trái rỗng, `vector(0)` tạo số 0.

**Cảnh báo về nhãn:** sample 1 có thể mang `job="checkout"`, còn sample 0 từ `vector(0)` **không có nhãn job**. Điều này có thể gây vấn đề nếu bạn kỳ vọng một legend/series có **label set thống nhất** qua cả hai trạng thái. Cần thiết kế vector gốc và nhãn ổn định hoặc xử lý ở tầng dashboard, không giả định fallback tự giữ nhãn.

### 13.3. Phân biệt No data với lỗi datasource

Nếu truy vấn absent không có sample, điều đó khác với trường hợp Prometheus query API lỗi, timeout hoặc Grafana không kết nối datasource. Hãy phân biệt:

1. **Biểu thức chạy thành công nhưng trả vector rỗng**: có thể là trạng thái khỏe cho `absent()`.
2. **Query API lỗi hoặc không chạy được**: không thể suy luận metric có mặt hay vắng mặt.
3. **Prometheus hoàn toàn ngừng hoạt động**: các recording/alerting rules chạy trong chính Prometheus ấy có thể không đánh giá được. Cần giám sát chéo (HA Prometheus, external monitoring) cho tầng monitoring.

Vì vậy, một alert `absent(up)` bên trong Prometheus **không thể tự bảo đảm phát hiện chính Prometheus đã tắt**.

## 14. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/xử lý |
| --- | --- | --- |
| `absent(up{job="checkout"})` không báo mất một Pod | Các Pod khác vẫn có sample `up` | Dùng inventory/expected replicas; đừng coi job-wide absent là per-Pod alert |
| `up == 0` không báo khi cả job biến mất | Không có sample nào để so sánh | Dùng `absent(up{job="checkout"})` hoặc `absent_over_time(...)` |
| `absent(metric)` trả 1 dù app đang chạy | Sai metric name, label matcher hoặc metric chưa được tạo | Kiểm tra `/metrics`, Targets và nhãn thực tế |
| `absent_over_time(metric[10m])` không báo ngay khi target mất | Cửa sổ 10m còn mẫu lịch sử | Đây là hành vi mong đợi; chọn cửa sổ/ngưỡng phù hợp |
| `absent_over_time(metric[30s])` báo động giả | Scrape interval 60s hoặc có jitter | Dùng cửa sổ đủ rộng so với chu kỳ và độ trễ |
| `absent(metric)` và `absent_over_time(metric[10m])` cho kết quả khác | Instant selector chịu lookback/staleness, range selector còn mẫu lịch sử | Xem timestamp mẫu cuối và quy tắc lookback |
| Metric counter không tăng nhưng absent không báo | Sample vẫn được exporter xuất đều | Dùng `increase()`/`changes()` khi phù hợp, không dùng absent để đo thay đổi giá trị |
| Batch bỏ lịch nhưng `absent_over_time` không báo | Pushgateway giữ snapshot và vẫn bị scrape | Dùng `time()-push_time_seconds` hoặc business timestamp |
| Cảnh báo phát ngay khi triển khai job mới | Metric chưa từng có sample | Thiết kế thời gian khởi tạo/grace period và điều kiện kỳ vọng |
| Alert cũ báo thiếu Pod sau rollout thành công | Selector hard-code tên Pod/IP cũ | Dùng service-level inventory hoặc số replica dự kiến |
| Kết quả absent thiếu nhãn `instance` | Hàm không thể suy ra giá trị từ regex hoặc biểu thức đã aggregate | Dùng matcher cố định hoặc inventory, thêm nhãn alert rõ ràng |
| `absent(sum(metric))` không có nhãn như mong muốn | Aggregation làm mất cấu trúc nhãn | Kiểm tra vector output, khai báo labels trong alert |
| Dùng `or vector(0)` và mất nhãn ở trạng thái khỏe | Vector fallback không có nhãn | Chuẩn hóa nhãn hoặc dùng panel-specific No data handling |
| `absent(metric @ timestamp)` trả 1 ở mốc xa xưa | Dữ liệu đã ra khỏi retention | Kiểm tra lịch sử có còn ở backend trước khi kết luận |
| `absent_over_time(...) for:10m` bị trễ gần 20 phút | Cộng thêm for sau khi cửa sổ đã đủ 10 phút thiếu mẫu | Xác định rõ ngưỡng thời gian muốn cảnh báo |
| Không có alert nào khi Prometheus down | Rule engine Prometheus ngừng đánh giá | Thiết kế giám sát ngoài/HA cho chính Prometheus |
| Regex selector làm mất toàn bộ alert per service | Một service còn sample làm cả selector không rỗng | Dùng expected inventory hay rules theo từng service cố định |

## 15. Bài thực hành: kiểm chứng từng trạng thái

### 15.1. Môi trường giả định

Giả sử một hệ thống quan sát có:

~~~text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0

up{job="payment",instance="p1"} 1

queue_depth{job="checkout"} 0
~~~

Không có series nào cho `up{job="search"}`. Instance `c` của checkout được kỳ vọng có mặt nhưng không xuất hiện trong `up`.

**Bước 1 — Tìm target scrape thất bại.**

~~~promql
up{job="checkout"} == 0
~~~

Dự kiến chỉ có `instance="b"` với giá trị 0.

**Bước 2 — Tìm job mất hoàn toàn.**

~~~promql
absent(up{job="search"})
~~~

Dự kiến có một sample 1 mang nhãn `job="search"`.

**Bước 3 — Giải thích vì sao checkout không được coi là mất toàn bộ.**

~~~promql
absent(up{job="checkout"})
~~~

Dự kiến vector rỗng vì a và b có sample.

**Bước 4 — Kiểm tra instance c cụ thể.**

~~~promql
absent(up{job="checkout",instance="c"})
~~~

Dự kiến một sample 1 mang `job="checkout",instance="c"`.

**Bước 5 — Kiểm tra queue có giá trị 0.**

~~~promql
absent(queue_depth{job="checkout"})
~~~

Dự kiến vector rỗng vì `queue_depth=0` vẫn là sample hiện diện.

**Bước 6 — So sánh theo thời gian.**

Nếu instance c có sample lần cuối 7 phút trước:

~~~promql
absent(up{job="checkout",instance="c"})

absent_over_time(up{job="checkout",instance="c"}[10m])
~~~

Với lookback 5 phút và cửa sổ 10 phút, biểu thức đầu có thể trả 1 còn biểu thức sau vẫn rỗng. Sau khi sample cuối ra khỏi cửa sổ 10 phút, cả hai có thể trả 1.

**Bước 7 — Dựng một biểu đồ.**

Tạo panel trong Grafana cho:

~~~promql
absent_over_time(up{job="search"}[5m])
~~~

Chọn phạm vi thời gian chứa một đoạn job search từng có sample và sau đó biến mất. Quan sát các bước evaluation mà hàm trả 1, đối chiếu với `up{job="search"}` và lịch scrape.

**Bước 8 — Viết cảnh báo.**

Tạo alert cho job search bắt buộc tồn tại, dùng `absent(up{job="search"})` với `for: 5m`. Đảm bảo cảnh báo có label `service="search"` nếu output không chứa nhãn cần thiết, và có runbook kiểm tra namespace, discovery, relabeling và Targets.

## 16. Câu hỏi ôn tập có đáp án

**Câu 1.** `absent(up{job="checkout"})` trả kết quả gì nếu có ba target với `up` lần lượt 1, 0, 1?

*Đáp án:* **Vector rỗng**; có các sample `up` phù hợp, bất kể giá trị bằng 0 hay 1.

**Câu 2.** Khi nào `absent(up{job="checkout"})` có thể trả một sample 1?

*Đáp án:* Khi instant vector `up{job="checkout"}` **không có bất kỳ sample nào** tại thời điểm đánh giá.

**Câu 3.** Sự khác biệt chính giữa `absent()` và `absent_over_time()` là gì?

*Đáp án:* `absent()` kiểm tra **instant vector** tại một mốc; `absent_over_time()` kiểm tra **range vector** trong một cửa sổ. Cả hai trả 1 khi đầu vào rỗng và trả vector rỗng khi có sample.

**Câu 4.** Một metric có giá trị 0 liên tục. `absent_over_time(metric[1h])` có trả 1 không?

*Đáp án:* **Không**, nếu có sample trong cửa sổ một giờ. Hàm không quan tâm sample có giá trị bao nhiêu.

**Câu 5.** Job checkout có 10 Pod; 9 Pod còn metrics, một Pod bị mất khỏi discovery. `absent(up{job="checkout"})` có báo không?

*Đáp án:* **Không**, vì selector vẫn có sample. Cần metric inventory/số replica kỳ vọng hoặc selector cụ thể của Pod để phát hiện từng đích thiếu.

**Câu 6.** Có nên dùng `absent_over_time(pushgateway_job_result[24h])` để phát hiện batch không chạy trong một ngày?

*Đáp án:* Thường **không đủ**, vì Pushgateway vẫn có thể trả snapshot cũ ở mọi lần scrape. Cần timestamp lần push/lần chạy và đối chiếu lịch kỳ vọng.

**Câu 7.** Vì sao `absent(metric) or vector(0)` có thể làm legend thay đổi?

*Đáp án:* Kết quả của `absent(metric)` có thể được suy ra các nhãn từ selector, còn sample của `vector(0)` không có nhãn; hai trạng thái không nhất thiết có label set giống nhau.

**Câu 8.** Với scrape interval 60 giây, `absent_over_time(up[30s])` có thể báo sai dù scrape đều không?

*Đáp án:* Có. Tại một số bước đánh giá, cửa sổ 30 giây không chứa sample nào. Cần chọn cửa sổ lớn hơn khoảng scrape và tính jitter.

**Câu 9.** Alert dùng `absent_over_time(metric[10m])` và `for:10m`. Khi nào firing?

*Đáp án:* Chỉ sau khi **cửa sổ 10 phút đã rỗng**, và điều kiện đó tiếp tục đúng **10 phút** nữa theo các lần đánh giá. Không tương đương “firing ngay khi mất mẫu 10 phút”.

**Câu 10.** Một query absent ở năm 2024 trả 1 nhưng Prometheus chỉ lưu 15 ngày. Có thể khẳng định metric đã không tồn tại năm 2024 không?

*Đáp án:* **Không**. Dữ liệu có thể đã hết retention. Không có dữ liệu được lưu hiện tại không đồng nghĩa lịch sử sự kiện chưa từng xảy ra.

## 17. Checklist vận hành

- [ ] Xác định rõ đang giám sát **giá trị**, **sự hiện diện tức thời** hay **sự hiện diện trong một cửa sổ**.
- [ ] Với scrape failure, dùng `up == 0`; với mất toàn job, dùng `absent(up{job="..."})`.
- [ ] Với không có sample liên tục trong khoảng, dùng `absent_over_time(metric[W])`.
- [ ] Kiểm tra metric và label matcher trên kết quả `up{...}` trước khi viết `absent()`.
- [ ] Không coi giá trị 0 là dữ liệu mất.
- [ ] Không coi absence của một metric không bắt buộc là sự cố vận hành.
- [ ] Chọn cửa sổ dài hơn scrape interval, có tính jitter/ingest latency.
- [ ] Hiểu lookback delta và staleness có thể làm `absent()` khác `absent_over_time()`.
- [ ] Không cộng `for` với cửa sổ thiếu mẫu một cách vô thức.
- [ ] Biết `absent()` và `absent_over_time()` trả một sample 1 hoặc vector rỗng, không trả danh sách per-instance tự động.
- [ ] Dùng inventory/replicas expected để giám sát từng đối tượng khi các target khác còn tồn tại.
- [ ] Cảnh báo mất metrics có owner, phạm vi namespace/service và runbook cụ thể.
- [ ] Đánh giá trường hợp job mới chưa có metric và job đã nghỉ hẳn để tránh báo giả.
- [ ] Với Pushgateway/batch, kiểm tra timestamp nghiệp vụ thay vì chỉ kiểm tra sample có tồn tại.
- [ ] Giám sát chính Prometheus/remote data source từ bên ngoài hoặc triển khai HA phù hợp.
- [ ] Kiểm tra biểu thức ở dạng Table, đối chiếu Targets, Service Discovery và exporter.
- [ ] Dùng `promtool check rules` và thử alerts trong môi trường kiểm soát.
- [ ] Cân nhắc cardinality và độ rộng selector khi chạy range query dài.

**Ghi nhớ:** `absent()` hỏi **“có sample tại thời điểm này không?”**, còn `absent_over_time()` hỏi **“có sample nào trong cả khoảng này không?”**. Khi đầu vào rỗng, hai hàm trả một sample 1; khi có mẫu, chúng trả vector rỗng. Đây là phép kiểm tra **sự hiện diện của dữ liệu**, không phải phép kiểm tra giá trị 0, sự thay đổi counter hay sự thành công của nghiệp vụ. Để cảnh báo chính xác, luôn gắn kết quả với quy mô target kỳ vọng, vòng đời metric, cửa sổ scrape và tín hiệu sức khỏe của hệ thống quan sát.

## Tài liệu tham khảo

- [Prometheus — PromQL functions: absent và absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL basics: instant vectors, range vectors, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL operators: and, or, unless, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Alerting rules và for](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — When to use Pushgateway](https://prometheus.io/docs/practices/pushing/)
