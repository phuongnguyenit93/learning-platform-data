# Tính rate trước khi tổng hợp các counter có thể đặt lại độc lập

## 1. Vấn đề: tổng Counter rồi mới tính tốc độ có thể sai nghiêm trọng

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, mỗi instance ứng dụng, exporter hoặc process thường duy trì Counter riêng: số HTTP requests, số lỗi, số byte truyền, số lần xử lý công việc. Prometheus scrape các Counter này thành **nhiều time series**, lưu vào TSDB, rồi truy vấn bằng PromQL để vẽ Grafana và xây recording/alerting rules.

Counter chỉ có một nguyên tắc chính: **tăng hoặc giữ nguyên trong suốt vòng đời của cùng một bộ đếm; khi tiến trình khởi động lại hoặc bộ đếm được tạo mới, nó có thể trở về 0**. Các instance có thể khởi động lại **độc lập**. Vì vậy nếu cộng các giá trị Counter tích lũy của nhiều instance thành một dãy tổng trước khi phát hiện reset, tổng ấy **không còn là Counter đơn có vòng đời rõ ràng**.

Quy tắc thực hành quan trọng nhất của bài:

```promql
# ĐÚNG: tính tốc độ và xử lý reset trên từng series trước khi cộng.
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Không thay thế bằng cách tính rate trên tổng Counter đã được tạo ở bước trước:

```promql
# SAI KIỂU: sum() trả instant vector; rate() cần range vector.
rate(sum by (job) (http_requests_total{job="api"}))

# CHẠY ĐƯỢC về mặt cú pháp nhờ subquery, nhưng có thể SAI kết quả:
rate(
  (sum by (job) (http_requests_total{job="api"}))[5m:30s]
)
```

Biểu thức thứ hai dùng subquery để biến dãy **tổng các Counter thô tại nhiều mốc** thành range vector. Dù parser chấp nhận, nó vẫn làm mất thông tin reset của từng instance. Ngoài ra, subquery thường nặng hơn khi đánh giá trên nhiều bước.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao Counter phải được tính `rate()` **trước** `sum()` khi nhiều nguồn có thể reset độc lập.
2. Tự tính ví dụ với hai replica để phát hiện **spike giả** hoặc **reset bị che**.
3. Dùng `sum by (...)` và `sum without (...)` mà không làm mất nhãn nhận diện nguồn quá sớm.
4. Phân biệt `rate()`, `irate()`, `increase()` và `resets()` trong các truy vấn tổng hợp.
5. Áp dụng thứ tự đúng cho request rate, error ratio, network/disk, classic và native histogram.
6. Xây recording/alerting rules, dashboard và quy trình kiểm chứng sau rolling restart.

## 2. Counter, time series và phép tổng hợp không giống nhau

Giả sử một dịch vụ API có hai replica:

```text
http_requests_total{job="api",instance="api-1:8080"} 100
http_requests_total{job="api",instance="api-2:8080"} 200
```

Đây là **hai Counter độc lập** vì hai bộ nhãn khác nhau. Chúng có thể tăng với tốc độ khác nhau hoặc khởi động lại tại những thời điểm khác nhau.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Giá trị Counter thô | Từ khi bộ đếm hiện tại được tạo, đã đếm bao nhiêu? | `http_requests_total{instance="api-1"}` |
| Rate của một Counter | Trung bình số lần tăng mỗi giây trong cửa sổ? | `rate(http_requests_total{instance="api-1"}[5m])` |
| Tổng các rate | Toàn nhóm xử lý bao nhiêu lần mỗi giây? | `sum by(job)(rate(http_requests_total[5m]))` |
| Tổng các giá trị Counter | Tổng số tích lũy của các bộ đếm **tại mốc đang hỏi**? | `sum by(job)(http_requests_total)` |

`sum(http_requests_total)` **có thể chạy và trả số** nhưng không có nghĩa nó tạo một Counter tổng đáng tin cậy để đem tính `rate`, nhất là khi replicas restart khác lúc. Một tổng Counter thô chỉ là ảnh chụp tổng các giá trị tích lũy, không giữ lại lịch sử reset của từng series.

**Công thức cần ghi nhớ:**

\[
\text{Tốc độ nhóm}(t)
= \sum_{i \in \text{series trong nhóm}}
\operatorname{rate}(C_i[t-W,t])
\]

Ở đây `C_i` là Counter độc lập của instance `i` và `W` là cửa sổ như 5 phút. Thực tế `rate()` của Prometheus **ngoại suy tới ranh giới cửa sổ** và điều chỉnh reset, nên không chỉ là phép trừ hai điểm rồi chia chính xác cho `W`. Công thức mô tả **thứ tự thao tác**, không phải mã giả tự triển khai thuật toán Prometheus.

## 3. Vì sao phải xử lý reset theo từng instance?

```mermaid
flowchart TD
    A["Counter A<br/>100 → 110 → 4 → 14<br/>restart tại bước 3"] --> RA["rate(A[5m])<br/>phát hiện reset của A"]
    B["Counter B<br/>200 → 215 → 230 → 245"] --> RB["rate(B[5m])<br/>không có reset"]
    RA --> GOOD["sum(rate(A), rate(B))<br/>tốc độ nhóm hợp ngữ nghĩa"]
    RB --> GOOD
    A --> SUMBAD["sum(Counter thô)<br/>300 → 325 → 234 → 259"]
    B --> SUMBAD
    SUMBAD --> BAD["rate(tổng)<br/>mất danh tính reset A;<br/>có thể tạo spike giả"]
```

Để tính rate, Prometheus quan sát các samples của **một series** theo thời gian. Với Counter dạng float, một lần **giảm từ sample trước sang sample sau** thường được hiểu là reset và được điều chỉnh khi tính tăng trưởng. Vì A và B không cùng vòng đời, phải để Prometheus nhìn thấy A và B **riêng biệt trong toàn bộ range vector**.

### Dữ liệu giả định cho hai instance

Giả sử mỗi bước dưới đây cách nhau **1 phút**; bảng minh họa số Counter thô:

| Thời điểm | A (restart giữa t1 và t2) | B (không restart) | A + B |
| --- | ---: | ---: | ---: |
| t0 | 100 | 200 | 300 |
| t1 | 110 | 215 | 325 |
| t2 | 4 | 230 | 234 |
| t3 | 14 | 245 | 259 |

Phân tích từng khoảng:

| Khoảng | Thay đổi A có xét reset | Thay đổi B | Tổng tăng hợp ngữ nghĩa | Thay đổi tổng thô |
| --- | ---: | ---: | ---: | ---: |
| t0 → t1 | +10 | +15 | +25 | +25 |
| t1 → t2 | +4 sau reset | +15 | **+19** | **-91** |
| t2 → t3 | +10 | +15 | +25 | +25 |
| **Cả ba khoảng** | **+24** | **+45** | **+69** | Tổng cuối - tổng đầu = -41 |

Giả định của ví dụ: sau reset, A bắt đầu lại từ 0, và lần đo đầu sau reset là 4. **Không biết chính xác số events xảy ra giữa hai scrape quanh lúc restart**, nên “+4” là mức tăng có thể suy ra theo các mẫu quan sát, không phải chân lý tuyệt đối về mọi request từng xảy ra.

### Nếu tính rate trên chuỗi tổng thì chuyện gì xảy ra?

Chuỗi tổng đi từ **325 xuống 234**, nên bộ phát hiện reset của `rate()` trên chuỗi tổng có thể coi **toàn bộ tổng vừa reset**. Theo cách điều chỉnh reset kiểu Counter, bước ấy dễ bị hiểu như đóng góp **234** thay vì **19**. Trong ví dụ rút gọn, tổng tăng đã điều chỉnh của chuỗi tổng có thể gần **25 + 234 + 25 = 284**, trong khi tổng tăng theo từng series chỉ là **69**.

**Các số 284 và 69 là minh họa phép điều chỉnh giữa những samples liên tiếp**, không phải cam kết rằng chạy một câu `rate(...[5m])` trên Prometheus sẽ trả đúng `284/180` hoặc `69/180`: `rate()` còn ngoại suy đến ranh giới cửa sổ và phụ thuộc lịch scrape. Điều quan trọng là **tổng trước làm mất reset độc lập**, dẫn tới spike giả.

## 4. Trường hợp còn nguy hiểm hơn: reset bị mức tăng khác che mất

Không phải reset nào cũng làm chuỗi tổng đi xuống. Giả sử instance A reset nhưng instance B tăng mạnh:

| Thời điểm | A | B | Tổng |
| --- | ---: | ---: | ---: |
| t1 | 50 | 220 | 270 |
| t2 | 2 (sau reset) | 280 | 282 |

Trong khoảng t1 → t2:

- A giảm từ 50 xuống 2: thuật toán Counter có thể phát hiện reset của A và tính phần tăng quan sát được sau reset là **+2**.
- B tăng 220 → 280: tăng **+60**.
- Tổng tăng hợp ngữ nghĩa theo từng Counter: **2 + 60 = 62**.
- Tổng thô tăng 270 → 282: chỉ **+12**, hoàn toàn **không cho thấy reset**.

Nếu tính `rate()` trên series tổng, Prometheus thấy một chuỗi chỉ tăng **270 → 282**, không có dấu hiệu giảm để phát hiện reset của A. Tốc độ nhóm có thể bị **đánh giá thấp**, và điều tra viên có thể không nhận ra quá trình A khởi động lại.

Như vậy, lỗi của “aggregate trước, rate sau” có thể diễn ra **hai chiều**:

1. Tổng giảm khi một nguồn reset → **spike giả** vì reset tổng bị hiểu sai.
2. Tổng vẫn tăng nhờ nguồn khác → **reset bị che**, làm tốc độ bị tính thiếu.

**Không thể sửa hoàn toàn từ chuỗi tổng đã ghi sẵn**, vì thông tin từng nguồn đã bị loại bỏ. Muốn tính đúng, cần giữ Counter per-instance tới lúc `rate()` hoàn tất.

## 5. Cú pháp PromQL đúng và sai: đi từ type system

### Đúng: `rate` của từng series, rồi `sum` theo nhóm

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Phân tích kiểu dữ liệu từ trong ra ngoài:

| Biểu thức | Kiểu | Điều gì được giữ? |
| --- | --- | --- |
| `http_requests_total{job="api"}` | Instant vector | Một sample hiện tại của mỗi series |
| `http_requests_total{job="api"}[5m]` | **Range vector** | Dãy samples cho **từng** bộ nhãn/instance |
| `rate(...[5m])` | **Instant vector** | Một giá trị tốc độ/giây cho **từng series** |
| `sum by (job)(rate(...))` | **Instant vector** | Một tốc độ tổng cho mỗi `job` |

### Sai kiểu: `rate` không nhận instant vector

```promql
# Ví dụ cố ý SAI:
rate(sum by (job) (http_requests_total{job="api"}))
```

Aggregation `sum` nhận instant vector và trả instant vector, còn `rate` yêu cầu **range vector**. Prometheus sẽ từ chối biểu thức do **type mismatch**.

### Chạy được nhưng sai ngữ nghĩa: subquery sau tổng

```promql
# Cú pháp có thể hợp lệ, nhưng không giữ được reset riêng lẻ.
rate(
  (sum by (job) (http_requests_total{job="api"}))[5m:30s]
)
```

Subquery `[5m:30s]` đánh giá tổng giá trị Counter thô qua từng bước, tạo range vector tổng. Khi `rate` chạy, nó chỉ thấy **một tổng theo job**, không thấy từng instance đã reset. Hơn nữa, một số step có thể lấy samples từ các scrape khác thời điểm nên tổng này chịu tác động của lookback, staleness và sự xuất hiện/biến mất replica.

**Nếu đã viết đúng `sum(rate(...))` thì không cần subquery chỉ để lấy lịch sử cho Graph.** HTTP `query_range` hoặc Grafana có thể đánh giá biểu thức đúng ở nhiều mốc.

## 6. `sum by` và `sum without`: chọn nhóm sau rate

Giả sử các Counter có nhãn:

```text
http_requests_total{
  cluster="hcm-prod",
  job="api",
  service="orders",
  instance="10.0.1.1:8080",
  method="GET",
  status="200"
}
```

Muốn tốc độ theo **cluster và service**, không phân biệt replica:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Muốn tách thêm method và status:

```promql
sum by (cluster, service, method, status) (
  rate(http_requests_total{job="api"}[5m])
)
```

Muốn giữ mọi nhãn khác ngoài instance:

```promql
sum without (instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

### Khác nhau như thế nào?

- `sum by (cluster, service)` **chỉ giữ** hai nhãn đó trong đầu ra, loại các chiều khác khỏi khóa nhóm.
- `sum without (instance)` **loại** `instance` nhưng **giữ mọi nhãn còn lại**. Nếu có nhãn `pod`, `container`, `version` hoặc `region`, chúng vẫn tách nhóm. Có thể người viết tưởng đã gộp replicas nhưng thực tế chưa gộp.
- Khi một metric có thêm nhãn mới sau rollout, `without(instance)` có thể thay đổi số nhóm mà không ai nhận ra; `by(...)` thường tạo contract rõ hơn cho dashboard/recording rule.

**Chọn nhãn nhóm theo câu hỏi vận hành.** Không gộp `cluster` khi hai cluster có cùng `job="api"` nhưng hoàn toàn độc lập; đừng đặt `user_id` hay `request_id` vào nhãn metric để rồi “gộp bỏ” trên mỗi query, vì cardinality đã phát sinh ở TSDB.

## 7. Các hàm tốc độ có cùng nguyên tắc thứ tự

| Hàm | Đầu vào / đầu ra | Cách dùng chính | Lưu ý về reset |
| --- | --- | --- | --- |
| `rate(v[5m])` | Range vector → instant vector | Tốc độ Counter/giây, biểu đồ và alert ổn định | Điều chỉnh reset cho từng series |
| `irate(v[5m])` | Range vector → instant vector | Tốc độ nhanh từ **hai mẫu cuối**, quan sát biến động tức thời | Phải tính per-series trước aggregation |
| `increase(v[1h])` | Range vector → instant vector | Số tăng ước tính trong cửa sổ | Tương đương về ngữ nghĩa với `rate(v[1h])*3600`, có ngoại suy |
| `resets(v[1h])` | Range vector → instant vector | Số lần Counter reset **được quan sát** | Cần áp dụng trên series gốc |

### `rate` cho cảnh báo và dashboard chính

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

`rate()` dùng nhiều samples trong cửa sổ, điều chỉnh Counter reset và ngoại suy về biên cửa sổ. Đây là lựa chọn thường được khuyến nghị cho alerts, recording rules và đồ thị tốc độ không quá giật.

### `irate` cho biến động nhanh

```promql
sum by (job) (
  irate(http_requests_total[5m])
)
```

`irate()` chủ yếu dùng **hai samples cuối cùng** trong range vector. Nó dễ dao động mạnh nếu request burst, scrape jitter hoặc reset gần đây; hạn chế dùng trực tiếp với cảnh báo có `for` vì một giá trị thấp giữa chừng có thể làm reset trạng thái pending. **Thứ tự vẫn là irate trước, sum sau.**

### `increase` cho số lượng tăng ước tính

```promql
sum by (job) (
  increase(http_requests_total[1h])
)
```

Trong cửa sổ một giờ, biểu thức cho mức tăng Counter ước tính theo job. Do ngoại suy ranh giới, `increase()` có thể ra **giá trị thập phân** kể cả khi Counter ghi số nguyên. Không gọi nó “đếm chính xác từng request” khi thiếu scrapes hoặc exporter reset giữa hai lần đo.

### `resets` để xác nhận giả thuyết

```promql
# Mỗi series có bao nhiêu lần giảm Counter được phát hiện?
resets(http_requests_total{job="api"}[1h])

# Tổng số reset được quan sát qua các instances
sum by (job) (
  resets(http_requests_total{job="api"}[1h])
)
```

Một process restart có thể khiến **nhiều Counter của cùng process** reset; đừng cộng tất cả metric names rồi coi đó là số restart duy nhất. `resets()` cũng có giới hạn: reset xảy ra rồi Counter tăng vượt mức cũ giữa hai scrapes có thể **không được phát hiện** từ các samples đã quan sát.

## 8. Lỗi thao tác: `rate(sum(...)` và `sum(rate(...))` không giao hoán

Về toán học, đạo hàm của tổng hàm trơn bằng tổng đạo hàm. Vậy tại sao trên Prometheus lại không nên “đổi chỗ” `rate` và `sum`?

Vì **Counter là đại lượng rời rạc, có reset độc lập**, còn `rate()` của Prometheus là **thuật toán trên chuỗi samples**, có điều chỉnh reset và ngoại suy. Nó **không** đơn thuần tính đạo hàm tuyến tính của một đại lượng liên tục hoàn hảo.

\[
\sum_i \operatorname{rate}(C_i)
\;\neq\;
\operatorname{rate}\!\left(\sum_i C_i\right)
\quad\text{khi có reset độc lập.}
\]

Các nguyên nhân ngoài reset còn gồm:

- **Scrape lệch thời gian**: một replica được scrape 10:00:01, replica khác 10:00:08.
- **Mất samples**: không phải mọi series có cùng số điểm trong cửa sổ.
- **Series xuất hiện/biến mất** do rolling deployment hoặc autoscaling.
- **Staleness/lookback**: tổng ở từng bước có thể thay đổi thành viên.
- **Extrapolation**: `rate` theo từng series ước tính ở ranh giới cửa sổ từ những mẫu khác nhau.

Ngay cả khi không có reset, hai cách làm cũng có thể khác do cách kết hợp các samples và thời điểm. **Không dùng một ví dụ “lúc bình thường kết quả bằng nhau” để suy ra phép hoán đổi luôn đúng.**

## 9. Rolling restart và autoscaling: lý do quy tắc này quan trọng trong production

Trong Kubernetes, một deployment có thể thay pod `api-7f84...` bằng `api-9a11...`. Mỗi tiến trình mới có một Counter bắt đầu từ 0. Khi ứng dụng scale từ 2 lên 4 replicas, hai Counter mới xuất hiện đồng thời với các bộ đếm cũ.

```mermaid
sequenceDiagram
    participant K as Kubernetes / orchestrator
    participant A as Replica A
    participant B as Replica B
    participant P as Prometheus
    K->>A: Restart A
    Note over A: Counter A reset về 0
    B->>B: B vẫn xử lý requests
    P->>A: Scrape A
    P->>B: Scrape B
    Note over P: rate(A) thấy reset của A;<br/>rate(B) thấy tăng bình thường
    P->>P: sum(rate(A),rate(B))
```

### Series identity phải phân biệt từng nguồn

Thông thường Prometheus có các nhãn `job`, `instance` và đôi khi `pod`, `namespace`, `cluster`. Tập nhãn cuối cùng phải đủ để các Counter **không va chạm**.

Sai lầm nghiêm trọng là dùng `metric_relabel_configs` xóa `instance` và `pod` **trước khi ghi TSDB** với mục tiêu “gộp các replica”:

```yaml
# Ví dụ KHÔNG KHUYẾN NGHỊ: có thể nhập các Counter độc lập
# thành cùng danh tính series.
metric_relabel_configs:
  - action: labeldrop
    regex: "instance|pod"
```

Nếu tên metric và mọi nhãn còn lại giống nhau, nhiều nguồn sẽ tạo samples có cùng danh tính, có thể gây duplicate/out-of-order hoặc bộ Counter giả với reset không thể xử lý đúng.

**Tổng hợp là thao tác truy vấn**, không phải xóa nhãn phân biệt nguồn trước ingest. Hãy giữ series gốc để `rate` phát hiện reset, rồi dùng `sum by(...)` loại nhãn instance/pod khỏi **kết quả**.

### Đổi tên instance khi deploy

Với pod mới có nhãn khác, Prometheus thấy một **series mới**, không nhất thiết một lần giảm trong cùng series cũ. `rate()` chỉ tạo kết quả khi có đủ samples cho series mới trong cửa sổ; tổng có thể tạm giảm trong giai đoạn chuyển giao. **Rate trước rồi sum sau là đúng ngữ nghĩa nhưng không bảo đảm biểu đồ không có khoảng trống trong rollout.**

## 10. Cửa sổ `rate[5m]`: đủ mẫu và đủ độ ổn định

`rate()` cần một range vector có **ít nhất hai samples phù hợp** cho mỗi series để tính tốc độ. Giả sử job được scrape 15 giây/lần:

```promql
rate(http_requests_total{job="api"}[5m])
```

Cửa sổ 5 phút thường chứa đủ samples để làm mượt các thay đổi ngắn và chịu một số scrapes bị lỡ. Tuy nhiên 5 phút **không phải con số bắt buộc**; phải chọn từ tần suất scrape, độ dài sự cố cần phát hiện và độ ồn chấp nhận được.

| Tình huống | Cửa sổ quá ngắn | Cửa sổ quá dài |
| --- | --- | --- |
| Target mới khởi động | Thiếu hai samples → rate rỗng | Chứa các giai đoạn thay đổi mức tải |
| Scrape lỗi một vài lần | Có thể ra gap | Có thể che sự cố ngắn |
| Request burst ngắn | Nhìn được biến động hơn, nhưng nhiễu | Làm mượt và chậm phản ứng |
| Dashboard theo ngày/tuần | Step khác range dễ gây nhầm | Phải cân bằng chi phí query |

### Step của Graph không phải cửa sổ rate

Trong Grafana:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[$__rate_interval])
)
```

`$__rate_interval` là macro được **Grafana thay thế trước khi gửi PromQL**, không phải cú pháp PromQL hiểu trực tiếp trong expression browser. Grafana thường chọn range đủ dài tương đối với scrape interval, giúp tránh cửa sổ quá ngắn, nhưng vẫn phải cấu hình data source và scrape interval chính xác.

`query_range.step` quyết định **khoảng cách giữa các lần đánh giá**. `[5m]` quyết định **raw samples cần đọc cho từng lần đánh giá**. Giảm step xuống 5 giây không khiến Prometheus scrape thêm samples giữa các lần HTTP GET thực tế.

## 11. Tổng request/giây của một dịch vụ và tỉ lệ lỗi 5xx

Giả sử ứng dụng xuất Counter:

```text
http_requests_total{job="api",instance="a",method="GET",status="200"}
http_requests_total{job="api",instance="a",method="GET",status="500"}
http_requests_total{job="api",instance="b",method="GET",status="200"}
http_requests_total{job="api",instance="b",method="GET",status="500"}
```

### Tổng số HTTP requests/giây

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

### Số requests 5xx/giây

```promql
sum by (job) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
```

### Tỉ lệ lỗi 5xx

```promql
sum by (job) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Cả tử và mẫu đều tính rate per-series trước khi tổng hợp.** Các hai vế giữ cùng nhãn `job` nên vector matching có thể kết hợp đúng. Nếu giám sát nhiều cluster có `job` giống nhau, dùng `sum by (cluster, job)` ở **cả hai vế**.

**Với traffic bằng 0:** mẫu số có thể bằng 0 hoặc không có dữ liệu; kết quả có thể `NaN`/rỗng. Không gán “0% lỗi” vô điều kiện khi thật ra thiếu scrape. Với SLO/error budget, cần thêm điều kiện **đủ lưu lượng và dữ liệu**.

### Thống kê theo route template

```promql
sum by (job, route) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
```

Nhãn `route` nên là **route template** như `/orders/{id}`, không phải URL chứa ID đơn hàng. Tính rate trước sum **không giải quyết cardinality** nếu instrumentation tạo `request_id` hay URL động.

## 12. Classic Histogram: bucket Counter cũng reset độc lập

Classic histogram thường tạo các series float:

```text
http_request_duration_seconds_bucket{job="api",instance="a",le="0.1"}  200
http_request_duration_seconds_bucket{job="api",instance="a",le="0.5"}  450
http_request_duration_seconds_bucket{job="api",instance="a",le="+Inf"} 500
http_request_duration_seconds_count{job="api",instance="a"} 500
http_request_duration_seconds_sum{job="api",instance="a"} 70.2
```

Mỗi `_bucket` là một **Counter tích lũy theo ngưỡng `le`**, `_count` đếm observations, `_sum` là tổng các giá trị observation. Với độ trễ không âm, `_sum` cũng thường hành xử như Counter; nếu có **observations âm**, `_sum` có thể giảm hợp lệ và `rate()` trên classic `_sum` có thể hiểu nhầm là reset. Đây là giới hạn thiết kế cần biết, không phải lý do bỏ nguyên tắc rate trước sum cho các bucket/count Counter.

### p95 đúng: rate từng bucket rồi cộng theo `le`

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Thứ tự:

1. `_bucket{instance="a",le="0.1"}[5m]`, `_bucket{instance="b",le="0.1"}[5m]` ... giữ riêng Counter của từng instance.
2. `rate()` nhận diện reset và trả tốc độ bucket/giây cho từng series.
3. `sum by (job,le)` cộng tốc độ của các instance **cùng bucket boundary**.
4. `histogram_quantile(0.95, ...)` nội suy p95 trên phân phối **gộp**.

**Giữ `le`** khi tổng hợp classic histogram trước `histogram_quantile`. Nếu xóa `le`, không còn đủ thông tin bucket boundary để ước lượng quantile.

### Sai: tổng Counter bucket thô trước khi lấy rate

```promql
# Chạy được bằng subquery nhưng không xử lý reset độc lập đúng.
histogram_quantile(
  0.95,
  rate(
    (sum by (job, le) (
      http_request_duration_seconds_bucket{job="api"}
    ))[5m:30s]
  )
)
```

Ngoài reset, các bucket có thể chịu thời gian scrape lệch và mất replica, làm các series tổng có thành viên thay đổi.

### Average latency từ `_sum` và `_count`

```promql
sum by (job) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

Đây là **mean latency** theo tỷ lệ tổng thời lượng/tổng số requests, **không phải p95**. Không tính `avg` các latency trung bình từng instance nếu muốn mean toàn fleet, vì mỗi instance có lượng traffic khác nhau. Với observations không âm, công thức classic `_sum/_count` ở trên thông dụng và đúng hơn việc lấy trung bình không trọng số giữa replicas.

## 13. Native Histogram: rate toàn bộ histogram trước khi gộp

Trong Prometheus có hỗ trợ **native histograms**, một time series có thể lưu **histogram samples** thay vì nhiều float bucket series `le` riêng. Counter histogram có count, sum và bucket populations; từng histogram series của replica vẫn có thể reset **độc lập**.

```promql
# Native histogram, chỉ đúng nếu metric thật sự là loại native.
sum by (job) (
  rate(http_request_duration_seconds{job="api"}[5m])
)
```

`rate()` xử lý reset của **histogram counter ở cấp mỗi series**, rồi `sum` gộp các histogram-rate đã tạo. Không cộng native **counter histograms thô theo replicas** rồi mới áp dụng `rate()` trên subquery tổng.

### Quantile của native histogram toàn fleet

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Khác classic histogram, native histogram **không cần giữ nhãn `le`** khi tổng hợp. Tên metric phải phản ánh histogram native thực được phát ra, không phải dùng bừa `_bucket` classic.

### Average từ native histogram

```promql
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Hoặc:

```promql
sum by (job) (
  histogram_sum(rate(http_request_duration_seconds{job="api"}[5m]))
)
/
sum by (job) (
  histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
)
```

Các cách tính đều tuân thủ tinh thần **rate trên mỗi Counter histogram trước khi tổng hợp số liệu giữa replicas**.

**Giới hạn:** Nếu một range chứa cả float và native histogram samples, `rate` có thể bỏ series và trả warning. Nếu các native histogram có layout/bucket schema không tương thích hoặc phép `sum` trộn float và histogram, PromQL cũng có thể bỏ phần tử và kèm chú thích. Khi nâng cấp histogram, kiểm tra warnings/infos của query API, khả năng tương thích và kết quả cardinality.

## 14. Node Exporter: CPU, disk và network cũng theo nguyên tắc này

### CPU seconds Counter của từng logical CPU

`node_cpu_seconds_total{cpu="0",mode="idle"}` là Counter thời gian tích lũy. Muốn phần thời gian không idle của một máy:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

`rate` chạy trước khi `avg by(instance)` tổng hợp các logical CPU. Mỗi CPU/mode có Counter riêng. **Không tính rate trên một `sum` CPU seconds thô rồi coi đó là phần trăm CPU**; còn phải chuẩn hóa theo số CPU và ngữ nghĩa `mode`.

### Network bytes/giây qua các interface

```promql
# Tổng byte nhận/giây của các interfaces được chọn, theo host
sum by (instance) (
  rate(node_network_receive_bytes_total{
    job="node",device!~"lo|veth.*"
  }[5m])
)
```

Thứ tự rate trước sum giúp xử lý Counter reset riêng của interface khi driver reset hoặc host restart. Nhưng cần chọn interfaces đúng: bridge, overlay, VLAN và physical NIC có thể đếm **cùng lưu lượng ở nhiều tầng**; chỉ vì làm rate đúng không có nghĩa tổng là traffic vật lý chính xác.

### Disk bytes/s theo host

```promql
sum by (instance) (
  rate(node_disk_read_bytes_total{job="node",device!~"loop.*"}[5m])
)
```

Với RAID/LVM/device mapper, nhiều devices có thể là tầng của cùng I/O. Chọn lớp device phù hợp, giữ nhãn `instance` khi cần phát hiện host nào gặp bottleneck.

## 15. Recording rules: ghi sẵn rate đúng chứ không ghi tổng Counter thô để dùng lại

Recording rules giúp tiết kiệm CPU khi Grafana và alerts cùng dùng phép tổng hợp nặng. Mẫu nên ghi lại **tốc độ đã xử lý reset**, không ghi một Counter tổng rồi dự định `rate` nó sau này.

```yaml
groups:
  - name: api-rate-recordings
    interval: 30s
    rules:
      - record: job_cluster:http_requests:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: job_cluster:http_errors_5xx:rate5m
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )
```

Sau khi nạp đúng `rule_files`, Prometheus có thể cung cấp:

```promql
job_cluster:http_requests:rate5m
job_cluster:http_errors_5xx:rate5m
```

Đây là **Gauge-like derived series** (tốc độ đã tính theo từng kỳ rule evaluation), **không phải Counter tích lũy**. Không dùng:

```promql
# SAI ngữ nghĩa: rate lại một tốc độ đã được tính.
rate(job_cluster:http_requests:rate5m[5m])
```

Nếu cần tốc độ ổn định hơn, thay cửa sổ `rate` nguồn hoặc dùng các hàm phù hợp trên Gauge đã ghi, không gọi `rate` của Counter thêm lần nữa.

### Mẫu recording rule không nên chọn

```yaml
groups:
  - name: unsafe-counter-rollup
    rules:
      - record: job:http_requests_total
        expr: |
          sum by (job) (http_requests_total)
```

Nếu sau đó có người dùng `rate(job:http_requests_total[5m])`, họ đang tính rate **của tổng Counter thô đã mất thông tin reset**. Đặt tên có hậu tố `_total` còn khiến người đọc tưởng đây là Counter với một vòng đời thống nhất. Có thể lưu tổng Counter thô để quan sát ảnh chụp trạng thái nếu có nhu cầu rất cụ thể, nhưng **không nên dùng nó làm nguồn mặc định để tính throughput/SLO**.

## 16. Alerting: ngưỡng tốc độ, error rate và reset

### Alert tổng tốc độ request thấp

```yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - alert: ApiTrafficRateLow
        expr: |
          sum by (cluster, job) (
            rate(http_requests_total{job="api"}[5m])
          ) < 1
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ request API thấp trên {{ $labels.cluster }}"
```

**Cảnh báo này chỉ có ý nghĩa nếu hệ thống thực sự phải có ít nhất 1 request/giây.** Một API có lưu lượng hợp lệ bằng 0 theo giờ thấp điểm sẽ bị báo sai nếu dùng ngưỡng cứng. Ngoài ra, khi không còn series, `sum(rate(...))` có thể trả **vector rỗng** thay vì số 0; alert `< 1` không tự phát hiện thiếu dữ liệu.

### Alert error ratio với điều kiện có traffic

```promql
(
  sum by (cluster, job) (
    rate(http_requests_total{job="api",status=~"5.."}[5m])
  )
  /
  sum by (cluster, job) (
    rate(http_requests_total{job="api"}[5m])
  )
) > 0.05
and on (cluster, job)
(
  sum by (cluster, job) (
    rate(http_requests_total{job="api"}[5m])
  ) > 1
)
```

Biểu thức phát hiện **error ratio > 5%** trong nhóm có traffic > 1 request/giây. Đây là ví dụ; ngưỡng phải theo SLO. **Alert về lỗi scrape và missing targets vẫn phải độc lập** vì biểu thức có thể rỗng khi metrics mất.

### Alert một Counter có reset nhiều lần

```promql
resets(http_requests_total{job="api"}[30m]) > 2
```

Thay vì tổng hợp rate, quy tắc này giúp tìm **instance/series** có nhiều lần giảm Counter quan sát được. Chỉ dùng làm tín hiệu hỗ trợ: không phải mọi Counter reset đồng nghĩa process crash; instrumentation hoặc exporter có thể tự thay đổi vòng đời của bộ đếm.

## 17. Thiếu dữ liệu, staleness và việc tính tổng qua những series còn sống

`sum(rate(...))` là **cách tính đúng theo những series có dữ liệu được chọn**, nhưng không đảm bảo tất cả replicas mong đợi đều còn hoạt động.

Ví dụ deployment cần bốn replicas, một replica bị xóa khỏi service discovery. Truy vấn tổng vẫn có thể trả tốc độ của ba replicas còn lại. Đặc biệt ngay sau khi biến mất, các **raw samples cũ** có thể còn trong `[5m]` và đóng góp vào `rate` trong một thời gian, tùy timestamp và staleness.

### Kiểm tra scrape status tách khỏi throughput

```promql
# Target vẫn được theo dõi nhưng scrape lỗi
up{job="api"} == 0

# Toàn bộ selector job không có target nào
absent(up{job="api"})

# Số target hiện có ít hơn mức cố định 4 (chỉ dùng nếu đó là contract)
(count(up{job="api"}) or vector(0)) < 4
```

Trong hệ thống autoscaling, đừng gán cố định số 4 nếu số replicas mong đợi có thể thay đổi; lấy desired replicas từ orchestrator hoặc số nguồn discovery kỳ vọng.

### Vì sao `or vector(0)` không phải cách sửa mọi khoảng trống?

```promql
sum(rate(http_requests_total{job="api"}[5m])) or vector(0)
```

Biểu thức trên có thể tạo một giá trị 0 khi query không trả series. Nhưng **No data khác traffic = 0**: trong trường hợp mất scrape/TSDB, số 0 giả có thể làm dashboard đẹp hơn nhưng khiến điều tra SLO sai. Chỉ dùng fallback khi có **contract rõ ràng** và alert health độc lập.

## 18. Tại sao tổng nhiều `rate` có thể nhảy khi rollout dù đã đúng?

Khi một pod mới bắt đầu ở t0 và chỉ có một sample Counter, `rate(new_pod[5m])` chưa đủ hai samples nên không có đầu ra. Khi đủ hai samples, tốc độ của pod bắt đầu xuất hiện trong tổng.

Đồng thời, series pod cũ có thể còn samples trong range selector trong một thời gian dù đã ngừng hiện diện ở instant selector. Vì vậy:

- Tổng tốc độ có thể thay đổi do **membership của nhóm**.
- Một số điểm của biểu đồ có thể phản ánh **cửa sổ nhìn lại** chứ không chỉ trạng thái live lúc đó.
- Timestamp nhận metric, query step và `scrape_interval` có thể làm khác hình dạng quanh rollout.

**Rate trước sum bảo vệ reset độc lập, không xóa mọi artefact do sampling.** Để giảm sai lệch: chọn window đủ rộng, scrape ổn định, giữ labels duy nhất và quan sát đồng thời target health/replica count.

### Chẩn đoán một spike tổng

```promql
# 1. Tốc độ trên từng instance
rate(http_requests_total{job="api"}[5m])

# 2. Tổng tốc độ tính đúng
sum by (job) (rate(http_requests_total{job="api"}[5m]))

# 3. Các reset quan sát được
resets(http_requests_total{job="api"}[30m])

# 4. Có sample trong cửa sổ không?
count_over_time(http_requests_total{job="api"}[5m])

# 5. Target có scrape được không?
up{job="api"}
```

Nếu tổng tăng bất thường đồng thời một replica reset, hãy kiểm tra query đang là `sum(rate(...))` hay dựa vào một recording rule tổng Counter thô. Nếu đã đúng, xét các nguyên nhân thật: tăng lưu lượng, route mới, scrape gaps, thay label và series trùng.

## 19. So sánh Prometheus với tính toán thủ công từ mẫu

Một bài kiểm chứng có ba bước:

1. Lấy **raw samples của từng instance** trong khoảng mong muốn bằng instant query cho range selector:

   `http_requests_total{job="api"}[5m]`
2. Ghi nhận những lần giá trị **giảm** giữa hai samples liên tiếp của **từng instance**.
3. So `rate(http_requests_total[5m])` theo từng series với `sum(rate(...))`. Nếu cần tổng, cộng **các tốc độ đã tính**, không cộng giá trị Counter trước.

**Cẩn thận:** Không được yêu cầu `rate` trả đúng “(sample cuối - sample đầu) / 300” trong mọi trường hợp. Thuật toán Prometheus điều chỉnh Counter reset và **ngoại suy tới biên cửa sổ**, nên có thể khác phép tính tay đơn giản.

### Tại sao cần nhìn cả raw Counter lẫn rate?

- Raw Counter cho dấu hiệu process restart/reset, nhưng số tích lũy không biểu diễn ngay throughput.
- `rate()` cho throughput theo giây; có thể rỗng khi không đủ samples.
- `resets()` cho số reset **được quan sát**.
- `up` cho trạng thái scrape, không chứng minh Counter có tăng.
- `scrape_samples_scraped` và `scrape_duration_seconds` giúp xác minh chất lượng thu thập.

## 20. Lab thực hành trên Prometheus UI

Giả định hệ thống có job `api` với ít nhất hai instances cùng xuất `http_requests_total`. Nếu metric thật có tên khác (ví dụ `http_server_requests_seconds_count` từ Spring Boot/Micrometer), thay đúng tên trong tất cả biểu thức; không tự đoán rằng mọi exporter dùng cùng tên.

### Bước 1 — Kiểm tra danh tính các series

```promql
http_requests_total{job="api"}
```

Trong Table, kiểm tra `job`, `instance`, `pod`, `status`, `method`. Nếu các series từ hai replicas có **cùng toàn bộ bộ nhãn**, cần sửa instrumentation/relabeling trước khi tiếp tục phân tích.

### Bước 2 — Vẽ Counter theo từng replica

```promql
http_requests_total{job="api"}
```

Trong Graph, lọc theo `instance` để thấy những đường tăng liên tục và các lần rơi gần 0 khi restart. Nhận xét: hai đường có thể reset **khác thời điểm**.

### Bước 3 — So rate từng series

```promql
rate(http_requests_total{job="api"}[5m])
```

Mỗi labelset nguồn có một giá trị tốc độ. Với Counter nhiều nhãn `status/method`, mỗi tổ hợp cũng là một series riêng.

### Bước 4 — Tổng hợp rate

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Kiểm tra tổng có đúng với các series rate đã thấy trong Table ở **cùng evaluation time** hay không.

### Bước 5 — So sánh với tổng Counter thô

```promql
sum by (job) (
  http_requests_total{job="api"}
)
```

Tại một thời điểm, biểu thức này chỉ là **tổng giá trị tích lũy**; qua thời gian có thể tăng/giảm khi replicas restart. **Không diễn giải nó là throughput**.

### Bước 6 — Xem reset

```promql
resets(http_requests_total{job="api"}[1h])
```

So nhãn instance/reset count với log deployment/restart. Nếu không thấy reset nhưng nghi ngờ restart, có thể series đã đổi nhãn hoặc reset bị ẩn giữa scrapes; kiểm tra `process_start_time_seconds` khi có metric đó.

### Bước 7 — Dùng `increase`

```promql
sum by (job) (
  increase(http_requests_total{job="api"}[1h])
)
```

Thay vì tốc độ/giây, đây là số tăng ước lượng trong một giờ. Thử so với `sum(rate(...[1h])) * 3600` ở cùng thời điểm.

### Bước 8 — Theo dõi quanh rollout có kiểm soát

Chỉ trong **môi trường thử nghiệm được phép**, restart một replica hoặc quan sát lần rollout đã diễn ra. So `sum(rate(...))` với per-instance rates và `resets`. Không restart production chỉ để chứng minh một bài học PromQL.

## 21. Các tình huống hay gây kết quả sai

| Lỗi | Triệu chứng | Sửa thế nào? |
| --- | --- | --- |
| Dùng `rate(sum(counter))` | Parser/type checker báo sai kiểu | `sum(rate(counter[5m]))` |
| Dùng subquery trên tổng Counter thô | Có spike giả hoặc reset bị che | Rate từng Counter trước aggregation |
| Ghi recording rule tổng Counter thô rồi rate nó | Đồ thị sai khi rolling restart | Ghi recording rule `sum(rate(...))` |
| `sum by(job)` gộp nhầm nhiều cluster | Throughput toàn cụm bị cộng chồng | Giữ `cluster`, `service` trong khóa nhóm |
| `sum without(instance)` vẫn giữ `pod` | Nhiều nhóm hơn dự kiến | Chọn `sum by(...)` rõ contract |
| Xóa `instance` ở metric relabeling trước ingest | Collisions hoặc duplicate samples | Giữ danh tính Counter gốc đến sau rate |
| Dùng `irate` cho alert lâu dài | Rung chuông hoặc mất `for` do dao động | Dùng `rate` với cửa sổ phù hợp |
| Dùng `rate` trên Gauge RAM | Kết quả sai ngữ nghĩa | Đọc Gauge trực tiếp, dùng hàm Gauge phù hợp |
| Dùng `increase` như số request tuyệt đối chính xác | Kết quả thập phân do ngoại suy | Gọi là mức tăng ước tính; đối chiếu logs nếu cần exact |
| Tổng histogram bucket bỏ `le` | `histogram_quantile` không có bucket boundaries | `sum by(le,job)(rate(..._bucket[5m]))` |
| Lấy trung bình các latency mean của replicas | Replica traffic cao/thấp bị cho trọng số như nhau | Tổng `rate(_sum)` chia tổng `rate(_count)` |
| Không có rate cho pod mới | Cửa sổ thiếu hai samples | Chờ đủ scrape; không gán 0 giả |
| Tổng rate vẫn có số khi pod mất | Các pod còn lại/series lịch sử vẫn đóng góp | Giám sát `up` và số replica riêng |
| Counter label `user_id` biến thiên vô hạn | Cardinality lớn, query chậm | Thiết kế instrumentation nhãn hữu hạn |

## 22. Bài tập tình huống có đáp án

### Bài 1 — Chọn biểu thức đúng

**Đề:** Có năm replicas API, Counter `http_requests_total` reset khi từng replica restart. Chọn biểu thức tổng request/giây.

**Đáp án:**

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Vì `rate()` xử lý reset trên từng series trước khi tổng hợp.

### Bài 2 — Tính thủ công một lần reset

**Đề:** A: 110 → 4 (restart, Counter về 0), B: 215 → 230. Phần tăng quan sát được đã điều chỉnh reset là bao nhiêu?

**Đáp án:** A đóng góp khoảng **4** sau reset, B đóng góp **15**; tổng **19**. Tổng thô từ 325 → 234 giảm 91, không thể dùng mức giảm đó làm tốc độ request.

### Bài 3 — Reset bị che

**Đề:** A: 50 → 2 (reset), B: 220 → 280. Tổng thô 270 → 282. Vì sao `rate` trên tổng thô thấp hơn thực tế?

**Đáp án:** Tổng thô chỉ tăng 12 nên không có dấu hiệu reset; trong khi theo từng nguồn, mức tăng quan sát được là **2 + 60 = 62**. Mất thông tin reset của A.

### Bài 4 — Mục tiêu là số requests trong 1 giờ

**Đề:** Muốn mức tăng requests ước tính, không phải request/giây.

**Đáp án:**

```promql
sum by (job) (
  increase(http_requests_total{job="api"}[1h])
)
```

`increase` cũng xử lý reset per-series và ngoại suy, nên có thể trả số thập phân.

### Bài 5 — Vì sao `sum without(instance)` chưa gộp hết?

**Đề:** Các series có cả `instance` và `pod`. `sum without(instance)(rate(...))` trả nhiều kết quả cho cùng job.

**Đáp án:** `without(instance)` vẫn giữ `pod`. Dùng `sum by(job,cluster)(rate(...))` nếu muốn một nhóm theo cluster/job, hoặc bỏ thêm nhãn phù hợp sau khi hiểu toàn bộ labelset.

### Bài 6 — Error ratio có nên tính rate trước aggregation không?

**Đáp án:** Có. Cả numerator 5xx và denominator total phải dùng `rate(counter[5m])` per-series, sau đó `sum by(job)` trước khi chia. Đừng chia raw Counter tổng tích lũy; kết quả không phải error ratio trong cửa sổ gần đây.

### Bài 7 — Native histogram

**Đề:** Cần p95 toàn job từ native histogram `http_request_duration_seconds` của nhiều replicas.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

`rate` xử lý Counter histogram trên từng replica, rồi `sum` gộp phân phối trước khi ước lượng p95.

### Bài 8 — Classic histogram

**Đề:** Cần p95 toàn job từ classic `http_request_duration_seconds_bucket`.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

Phải giữ `le` trong aggregation classic.

### Bài 9 — Alert traffic đột ngột bằng 0

**Đề:** Sau khi tất cả targets biến mất khỏi discovery, `sum(rate(counter[5m])) < 1` có chắc firing không?

**Đáp án:** Không. Kết quả có thể rỗng và không còn alert, hoặc tạm còn giá trị từ samples lịch sử. Cần thêm kiểm tra `absent(up{job=...})` và số target mong đợi, cùng cảnh báo `up==0` cho target vẫn được scrape.

### Bài 10 — Có thể dùng `rate` để cộng RAM không?

**Đề:** Muốn tổng RAM khả dụng qua các hosts từ `node_memory_MemAvailable_bytes`.

**Đáp án:** Đây là Gauge, dùng `sum(node_memory_MemAvailable_bytes{job="node"})` nếu tổng RAM khả dụng toàn fleet thực sự là câu hỏi cần trả lời; **không dùng `sum(rate(...))`**.

### Bài 11 — CPU %

**Đề:** Vì sao muốn %CPU không idle theo host lại dùng `avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m]))` chứ không dùng `sum(node_cpu_seconds_total)`?

**Đáp án:** Counter CPU seconds tích lũy theo từng logical CPU/mode. Cần tốc độ thời gian idle trên mỗi CPU, rồi **lấy trung bình** để được tỷ lệ 0–1 theo host; tổng Counter tích lũy không phải phần trăm sử dụng.

### Bài 12 — Recording rule đặt tên `_total`

**Đề:** Team lưu `record: job:http_requests_total` với `expr: sum by(job)(http_requests_total)` rồi dùng `rate(job:http_requests_total[5m])`. Vấn đề?

**Đáp án:** Counter tổng có thể giảm/không giảm giả theo các resets độc lập. Recording rule tốt hơn ghi **`sum by(job)(rate(http_requests_total[5m]))`** và tên phản ánh tốc độ như `job:http_requests:rate5m`.

## 23. Checklist review query trước khi đưa vào production

1. Metric nguồn thực sự là **Counter** (hoặc counter histogram), không phải Gauge?
2. Counter có được tạo độc lập ở **mỗi process/instance/CPU/device** và có thể reset khác lúc?
3. `rate()`/`irate()`/`increase()` đã chạy **trên từng series trước khi sum/avg** chưa?
4. Có dùng subquery để làm `rate` trên tổng Counter thô không? Nếu có, cần thiết kế lại.
5. Có giữ nhãn nguồn (`instance`/`pod`...) đủ lâu để phát hiện reset trước aggregation?
6. Có nguy cơ hai series nguồn bị **collision** do relabeling xóa nhãn trước TSDB?
7. `sum by(...)` có giữ khóa phân biệt `cluster`, `service`, `route` theo câu hỏi thật không?
8. Cửa sổ `[5m]` có đủ samples so với `scrape_interval` và mức ổn định cần thiết?
9. Khi số replica thay đổi, có nhận biết effect của **series xuất hiện/biến mất** ngoài reset không?
10. Dashboard có phân biệt `No data` với throughput thực sự bằng 0?
11. Với error ratio, tử/mẫu có cùng nhóm labels và đều **rate trước sum**?
12. Với classic histogram, có giữ `le` khi tổng hợp trước `histogram_quantile()`?
13. Với native histogram, có `rate(histogram[...])` trước `sum` và đọc warnings khi trộn sample types?
14. Có tránh lấy trung bình thô giữa latency means của replicas thay vì trọng số theo count?
15. Các recording rules có đặt tên `:rate5m` và không biến tổng thô thành Counter giả?
16. Alerts traffic/error có xem xét **thiếu target, scrape lỗi, traffic=0, ít mẫu**?
17. Có dùng `resets()` và log restart để kiểm chứng bất thường, hiểu giới hạn phát hiện reset?
18. Có giữ cardinality ở mức an toàn và không đưa ID động vào labels?
19. Đã kiểm tra PromQL tại Table và Graph **cùng mốc thời gian**, và xem số samples scrape?
20. Đã thử tình huống **một replica reset, replica khác tăng mạnh** để bảo đảm query không tạo spike giả hoặc bỏ sót reset?

**Tổng kết:** Để tính throughput đáng tin cậy trên nhiều Counter có thể restart độc lập, **hãy tính `rate()` trên từng time series trước, rồi `sum()` các tốc độ cùng nhóm**. Không chỉ là yêu cầu cú pháp: đó là điều kiện để Prometheus **nhận ra reset tại đúng Counter nguồn**. Với `irate()`, `increase()`, các bucket của classic histogram và counter native histogram, nguyên tắc vẫn giữ nguyên. Kết hợp thứ tự đúng với nhãn nguồn ổn định, cửa sổ đủ samples và kiểm tra `up`/target inventory giúp dashboard Grafana, recording rules và alerting rules tránh cả **spike giả** lẫn **mất dữ liệu bị che khuất**.

### Tài liệu tham khảo chính thức

- [Prometheus – Query functions: rate, irate, increase, resets](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Operators: sum, by, without và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Histograms and summaries: rate trước aggregation](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Native Histograms: counter reset và aggregation](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – Querying basics: range selectors, subqueries và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
