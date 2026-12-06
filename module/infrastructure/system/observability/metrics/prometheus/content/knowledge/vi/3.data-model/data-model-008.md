# Dữ liệu thưa, chuỗi chưa tồn tại và giá trị bằng không trong Prometheus

## 1. Tại sao cần phân biệt “0” và “không có dữ liệu”?

Trong chương **Mô hình dữ liệu** của module **OBSERVABILITY_METRICS_PROMETHEUS**, một nguyên tắc quyết định độ tin cậy của giám sát là: **giá trị bằng 0 là một phép đo có thật; không tìm thấy time series là trạng thái thiếu thông tin**. Hai trường hợp có thể cho ra biểu đồ gần giống nhau nếu dashboard tự điền giá trị, nhưng ý nghĩa vận hành và cách xử lý sự cố khác nhau.

Ví dụ, dịch vụ checkout có metric `checkout_payment_failures_total`:

```text
checkout_payment_failures_total{service="checkout",reason="timeout"} 0
```

Giá trị `0` là bằng chứng exporter đã công bố một Counter cho nhóm `reason="timeout"`, hiện chưa ghi nhận lỗi timeout kể từ lúc Counter được khởi tạo/reset. Ngược lại, nếu **không có dòng metric đó**, bạn chưa biết liệu nhóm lỗi chưa từng xảy ra, ứng dụng không khởi tạo series, thư viện instrumentation lỗi, label đã đổi hay Prometheus chưa thu thập được.

Việc coi “không có dữ liệu” là “0” có thể làm sai tỷ lệ lỗi, che mất sự cố pipeline, biến một cảnh báo cần thiết thành trạng thái xanh giả và gây hiểu lầm khi dùng Grafana.

Sau bài này, bạn có thể:

1. Phân biệt mẫu có giá trị **0**, series **chưa tồn tại**, series **không còn được xuất**, dữ liệu **thưa**, và giá trị đặc biệt **NaN**.
2. Dự đoán kết quả của instant/range query khi một metric chưa từng xuất hiện hoặc ngừng xuất hiện.
3. Sử dụng `absent`, `absent_over_time`, `count_over_time`, `present_over_time` và `up` đúng ngữ cảnh.
4. Hiểu khi nào nên khởi tạo metric bằng 0 tại instrumentation, khi nào không được tự bù 0.
5. Thiết kế recording/alerting rules, dashboard và runbook phân biệt “không có sự kiện” với “không quan sát được”.

## 2. Mô hình dữ liệu: danh tính chuỗi và các mẫu

Prometheus lưu các mẫu dạng **timestamp + value** theo một danh tính time series được xác định bằng **tên metric + toàn bộ tập nhãn**. Ví dụ:

```text
# Cùng danh tính chuỗi, ba mẫu ở ba thời điểm khác nhau
t=00s  http_requests_total{service="checkout",code="500"} 0
t=15s  http_requests_total{service="checkout",code="500"} 0
t=30s  http_requests_total{service="checkout",code="500"} 2
```

Mẫu ở `t=00s` và `t=15s` thực sự có giá trị 0. Chúng **không bị bỏ qua** chỉ vì bằng 0. Nếu tại `t=45s` exporter không còn phát ra series này, đó là chuyện khác: chuỗi có thể ngừng được cập nhật, trở thành **stale** trong truy vấn hiện tại, nhưng các mẫu lịch sử vẫn được giữ theo chính sách lưu trữ.

### Những trạng thái dễ nhầm

| Trạng thái | Có mẫu giá trị thật? | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| **Giá trị 0** | Có, value = `0` | Phép đo cho biết đại lượng đang bằng 0 theo định nghĩa metric | Số công việc đang chờ = 0 |
| **Series chưa từng xuất hiện** | Không | Có thể chưa có sự kiện, chưa khởi tạo child có label, không có target hoặc metric chưa được instrument | Counter cho `reason="timeout"` chưa được tạo |
| **Series từng có, sau đó ngừng phát** | Có trong lịch sử; hiện tại có thể không | Series bị bỏ khỏi exposition, nhãn thay đổi hoặc target biến mất | Một queue bị xóa, một Pod được thay |
| **Dữ liệu thưa (*sparse*)** | Có ít mẫu hoặc các mẫu cách nhau xa | Khoảng trống do chu kỳ scrape, sampling, ứng dụng xuất gián đoạn hoặc dữ liệu bị thiếu | Event-based Gauge chỉ hiện khi có đối tượng |
| **Scrape lỗi** | Metric ứng dụng có thể thiếu; `up=0` cho target vẫn được theo dõi | Prometheus không lấy được mẫu từ target ở lần scrape đó | Timeout, HTTP lỗi, TLS hoặc DNS |
| **NaN / +Inf / -Inf** | Có thể là giá trị số đặc biệt trong ngữ cảnh hỗ trợ | Giá trị số không hữu hạn, **khác** 0 và khác hoàn toàn không có series | Phép tính `0/0` cho ra NaN |

**Không có mẫu không phải là mẫu mang giá trị 0 hoặc NaN.** Trong PromQL, đa số biểu thức áp dụng trên một instant vector rỗng vẫn cho **vector rỗng**; chúng không sinh tự động một sample giá trị 0.

Đặc biệt, một nhãn chưa từng có giá trị nhất định cũng không có nghĩa series tồn tại với giá trị 0. Hai selector sau có thể trả số lượng series khác nhau:

```promql
checkout_payment_failures_total{reason="timeout"}
checkout_payment_failures_total{reason="declined"}
```

Giả sử exporter mới chỉ tạo series `declined`; selector `timeout` sẽ không trả kết quả, kể cả nếu về nghiệp vụ chưa ghi nhận timeout nào.

## 3. Minh họa theo dòng thời gian

Một target `checkout:8080` được scrape mỗi 15 giây. Với metric Gauge `checkout_queue_depth`:

| Thời điểm | Nguồn `/metrics` | Lần scrape | `up` | Truy vấn metric ứng dụng |
| --- | --- | --- | --- | --- |
| 10:00:00 | `checkout_queue_depth 0` | Thành công | `1` | Có sample giá trị 0 |
| 10:00:15 | `checkout_queue_depth 0` | Thành công | `1` | Có sample giá trị 0 |
| 10:00:30 | `checkout_queue_depth 12` | Thành công | `1` | Có sample giá trị 12 |
| 10:00:45 | Không còn dòng `checkout_queue_depth` | Thành công | `1` | Chuỗi cũ không còn được xuất |
| 10:01:00 | Endpoint không trả lời | Thất bại | `0` | Không có mẫu ứng dụng hợp lệ ở lần scrape lỗi |
| 10:01:15 | `checkout_queue_depth 0` | Thành công | `1` | Series xuất hiện trở lại với mẫu 0 |

Với lần scrape thành công ở 10:00:45 nhưng thiếu metric, Prometheus nhận biết chuỗi vừa biến mất và thường đưa ra **staleness marker** để instant query không tiếp tục coi giá trị 12 cũ là trạng thái hiện tại. Lần scrape thất bại cũng dẫn đến các chuỗi ứng dụng đã thu thập ở lần trước trở thành stale, trong khi `up` của target được đặt là 0.

```mermaid
flowchart TD
    A["Prometheus đã biết một target?"] -->|Có| B{"Lần scrape thành công?"}
    A -->|Không| C["Không có series up cho target đó<br/>cần kiểm tra discovery/config"]
    B -->|Không| D["up = 0<br/>metric ứng dụng không được cập nhật"]
    B -->|Có| E{"Dòng metric mong đợi có xuất hiện?"}
    E -->|Có| F["Mẫu thực: 0, khác 0 hoặc giá trị đặc biệt"]
    E -->|Không| G["Không có mẫu mới cho metric<br/>có thể trở thành stale"]
```

Điểm cần nhớ: **`up=1` chỉ cho biết scrape thành công**, không bảo đảm **mọi metric kỳ vọng** đều được phát ra. Khi một nhãn bị đổi, target vẫn có thể `UP` nhưng selector dùng nhãn cũ trả về rỗng vì series cũ đã ngừng xuất hiện.

## 4. Staleness, lookback và dữ liệu lịch sử

Prometheus cố gắng ngăn một chuỗi cũ bị hiển thị như trạng thái hiện tại khi nguồn đã biến mất:

- **Staleness marker:** khi phát hiện một chuỗi không còn có mặt trong lần scrape thành công hoặc scrape target thất bại, Prometheus đánh dấu series đó là stale. Marker này có ngữ nghĩa nội bộ; đừng nhầm với việc ứng dụng gửi một giá trị NaN thông thường.
- **Target bị xóa khỏi service discovery:** việc xác định stale có thể bị trì hoãn trong khoảng thời gian ngắn, tùy tiến trình discovery và scrape. Nếu Prometheus restart trước khi ghi marker, hành vi truy vấn có thể dựa vào lookback.
- **Lookback cho instant vector selector:** trong các thiết lập mặc định thông dụng, Prometheus tìm mẫu gần nhất trong khoảng **5 phút** trước thời điểm đánh giá. Khi có stale marker thì series bị coi là đã hết hiệu lực ngay ở ranh giới đó; không nên giả định lúc nào nó cũng tiếp tục hiển thị đủ 5 phút.
- **Range vector:** các hàm như `count_over_time(metric[10m])` vẫn có thể tính trên các **mẫu lịch sử thực** trong cửa sổ; staleness marker không được coi như một mẫu thông thường trong phép tính range.
- **Retention:** dữ liệu đã ghi không tự biến thành 0 hay bị xóa ngay khi series stale. Nó còn tồn tại trong TSDB đến khi hết retention hoặc có thao tác quản trị phù hợp.

Ví dụ minh họa (các timestamp mang tính khái niệm):

```text
t=0    metric{service="checkout"} 7
t=15   metric{service="checkout"} 9
t=30   metric ngừng xuất -> stale marker
t=45   instant query metric => không có series hiện hành
t=45   count_over_time(metric[1m]) => vẫn thấy số mẫu trước đó
```

Một truy vấn instant:

```promql
checkout_queue_depth{service="checkout"}
```

chỉ trả các series có mẫu hiện hành hợp lệ theo lookback/staleness. Truy vấn range:

```promql
count_over_time(checkout_queue_depth{service="checkout"}[10m])
```

cho biết mỗi series có bao nhiêu mẫu được ghi **trong 10 phút gần nhất**, nên có thể còn trả kết quả sau khi instant selector không còn trả gì. Nếu cửa sổ không có mẫu, range selector của series đó cũng không tạo ra chuỗi đầu ra.

**Không nhầm với “metric đứng yên”:** nếu endpoint tiếp tục xuất `checkout_queue_depth 7` mỗi 15 giây, Prometheus có các mẫu mới cùng giá trị 7. Series vẫn hoạt động, dù giá trị không đổi. Muốn biết chính hệ thống đo lường có cập nhật từ nguồn hay không, cần thêm metric heartbeat hoặc thời điểm cập nhật cuối từ **ứng dụng**, thay vì chỉ nhìn sự thay đổi của Gauge.

## 5. Vì sao dữ liệu thưa xuất hiện?

### 5.1. Counter chỉ tạo khi event đầu tiên xảy ra

Nhiều thư viện instrumentation cho phép metric có nhãn được tạo **theo nhu cầu**. Với Counter có nhãn `reason`, nếu chương trình chỉ gọi `inc()` khi phát sinh timeout, thì child `reason="timeout"` có thể chưa tồn tại trước lần lỗi đầu tiên. Kết quả:

```text
# Chỉ thấy declined, không thấy timeout:
checkout_failures_total{reason="declined"} 3
```

Trong trường hợp business biết trước tập kết quả hữu hạn, có thể **khởi tạo child theo nhãn** với giá trị 0 ngay khi ứng dụng khởi động. Điều này giúp biểu đồ không bị “No data” trong giai đoạn chưa có lỗi.

### 5.2. Gauge chỉ xuất khi một đối tượng đang tồn tại

Ví dụ queue `payments` chỉ được tạo khi có tác vụ. Nếu exporter bỏ hẳn series khi queue trống, biểu thức `checkout_queue_depth{queue="payments"}` sẽ trống thay vì về 0. Đối với queue cố định, thường có ích nếu vẫn xuất `checkout_queue_depth 0`. Với hàng triệu đối tượng tạm thời, không nên tạo series 0 cho mọi ID chỉ để lấp đầy biểu đồ: đó là nguồn cardinality lớn.

### 5.3. Discovery, relabeling và nhãn thay đổi

Các nguyên nhân dữ liệu “mất” khỏi selector gồm:

- Target chưa được discovery nên không có `up` tương ứng.
- `relabel_configs` loại bỏ target trước khi scrape hoặc đổi `job`, `instance`, `env`.
- `metric_relabel_configs` loại metric/nhãn trước ingest (không áp dụng cho các chuỗi tự sinh như `up`).
- Exporter đổi tên metric sau nâng cấp hoặc đổi giá trị nhãn khiến Prometheus coi đó là **danh tính series mới**.
- Một Pod/instance cũ bị thay thế; series theo nhãn `pod` hoặc `instance` cũng bị thay thế.

Không thể chữa đúng vấn đề bằng cách tự điền 0 mà chưa xác định nguyên nhân mất dữ liệu.

### 5.4. Scrape interval, query window và samples không đủ

Prometheus lấy mẫu theo lịch, không ghi lại mọi biến đổi giữa hai lần scrape. Với `scrape_interval=30s`, một sự kiện kéo dài 3 giây có thể không xuất hiện trong Gauge, ngay cả khi ứng dụng đã từng đo đúng. Counter sẽ thích hợp hơn nếu mục tiêu là đếm số sự kiện trong thời gian đó.

Các hàm theo tốc độ Counter như `rate(metric[1m])` cần **ít nhất hai mẫu** trong cửa sổ để tính; một chuỗi mới chỉ có một mẫu có thể khiến `rate` không trả kết quả. Một Counter có giá trị 0 ở hai lần scrape liên tiếp, ngược lại, có thể cho `rate=0` hợp lệ.

| Tình huống trong `[1m]` | Selector tức thời | `rate(counter[1m])` | Diễn giải |
| --- | --- | --- | --- |
| Counter hiện hành với nhiều mẫu đều bằng 0 | Trả 0 | Có thể trả 0 | Đã quan sát đủ để thấy không tăng |
| Counter mới chỉ có đúng một mẫu | Trả giá trị mới nhất | Không đủ mẫu, thường không trả chuỗi | Chưa suy ra được tốc độ |
| Counter chưa từng được xuất | Không có series | Không có series | Chưa có dữ liệu |
| Counter đã ngừng xuất, còn mẫu lịch sử trong cửa sổ | Có thể đã stale | Có thể vẫn tính được nếu còn đủ mẫu trong range | Kết quả dựa trên lịch sử, cần đánh giá độ mới |

Đừng giảm `scrape_interval` hoặc kéo dài cửa sổ một cách máy móc: phải cân đối chi phí ingest, mục tiêu cảnh báo, tuổi dữ liệu và sự ổn định của tín hiệu.

## 6. Instrumentation: khi nào chủ động phát ra zero?

### 6.1. Chỉ khởi tạo những tổ hợp nhãn biết trước

Giả sử service thanh toán có ba kết quả cố định: `success`, `declined` và `timeout`. Với thư viện Python `prometheus_client`, có thể khởi tạo những Counter child này bằng 0:

```python
from prometheus_client import Counter, Gauge

payments_total = Counter(
    "checkout_payments_total",
    "Total number of checkout payment attempts.",
    ["result"],
)

for result in ("success", "declined", "timeout"):
    payments_total.labels(result=result).inc(0)

# Mỗi khi ghi nhận timeout:
payments_total.labels(result="timeout").inc()

# Queue cố định: 0 có nghĩa hệ thống đo được queue đang trống.
queue_depth = Gauge(
    "checkout_queue_depth",
    "Number of checkout jobs waiting.",
    ["queue"],
)
queue_depth.labels(queue="payments").set(0)
```

Counter có thể xuất các series với nhãn `result` trước cả khi sự kiện xảy ra. Nhờ vậy:

```promql
checkout_payments_total{result="timeout"}
```

có thể trả mẫu bằng 0 ngay từ đầu, thay vì rỗng. Với Gauge, chỉ nên `set(0)` khi ứng dụng **thực sự biết** trạng thái hiện tại bằng 0, không phải vì truy cập queue thất bại hay chưa thu thập được dữ liệu.

**Chú ý:** ví dụ này dùng các nhãn thuộc tập giá trị đã biết, kích thước nhỏ. Không khởi tạo `user_id`, `request_id`, `session_id` hoặc toàn bộ ID đơn hàng bằng 0. Mỗi cặp metric và tập nhãn mới đều tạo thêm series, tăng RAM, WAL/TSDB và chi phí truy vấn.

### 6.2. Nếu không chắc trạng thái, đừng giả mạo zero

Một cách thiết kế tốt cho hàng đợi là xuất:

```text
checkout_queue_depth{queue="payments"} 0
checkout_queue_last_refresh_timestamp_seconds{queue="payments"} 1760000000
```

Trong đó:

- `checkout_queue_depth` là **giá trị đo cuối cùng**, có thể bằng 0 khi xác nhận queue trống.
- `checkout_queue_last_refresh_timestamp_seconds` ghi thời điểm Unix tính bằng giây của lần lấy trạng thái thành công từ queue manager.

Khi API queue manager lỗi, không nên chạy `queue_depth.set(0)`. Nếu vẫn xuất giá trị cache từ lần đo trước, hãy **đánh dấu độ mới** bằng timestamp hoặc health metric để người dùng biết giá trị đang cũ. Prometheus vẫn có thể tiếp tục scrape endpoint và `up=1`, nhưng điều này không đảm bảo queue đã được đo lại thành công.

PromQL kiểm tra độ cũ:

```promql
time() - checkout_queue_last_refresh_timestamp_seconds{queue="payments"}
```

Kết quả có đơn vị giây. Nó đo tuổi lần cập nhật do **ứng dụng ghi nhận**, khác với `timestamp(checkout_queue_depth)` vốn thường phản ánh thời điểm Prometheus scrape được mẫu (dù ứng dụng có thể tiếp tục xuất lại giá trị cache).

### 6.3. Những kiểu metric nào cần phát zero?

| Loại metric | Khi zero hợp lệ | Khi không nên tự tạo zero |
| --- | --- | --- |
| Counter | Không xảy ra sự kiện nào kể từ khi khởi tạo hoặc reset | Không có nguồn đo, không biết service/nhãn nào cần theo dõi |
| Gauge | Phép đo xác nhận trạng thái bằng 0, ví dụ queue trống | Nguồn trạng thái đang lỗi hoặc chưa từng trả lời |
| Classic histogram | Có thể có các bucket/count bằng 0 trước quan sát đầu tiên tùy client, với tập nhãn hữu hạn | Không instrument histogram theo từng request ID hay tạo bucket giả |
| Metrics tuổi dữ liệu/health | Dùng 0 khi ý nghĩa là “0 giây” hoặc “0 lỗi” hợp lệ | Không dùng 0 thay thế timestamp bị thiếu |

Khi thiết kế API/metrics, cần trả lời: **“Vắng series nghĩa là gì?”** Nếu ý nghĩa không rõ ràng, recording/alerting rule sẽ dễ viết sai.

## 7. PromQL: zero, vector rỗng và các hàm phát hiện thiếu dữ liệu

### 7.1. Phép so sánh không tự sinh kết quả

Giả sử không có series `checkout_queue_depth{queue="payments"}`:

```promql
checkout_queue_depth{queue="payments"} == 0
checkout_queue_depth{queue="payments"} == bool 0
checkout_queue_depth{queue="payments"} > 0
```

Cả ba đều xử lý trên **input rỗng**, nên không có series đầu ra. Từ khóa `bool` chỉ thay đổi cách áp dụng phép so sánh cho **những phần tử tồn tại**: phần tử thỏa điều kiện thành 1, không thỏa thành 0; nó không biến một series chưa tồn tại thành một phần tử giá trị 0.

Ví dụ khi metric có một series giá trị 0:

| Truy vấn | Kết quả với một sample giá trị 0 |
| --- | --- |
| `metric == 0` | Giữ sample tương ứng vì điều kiện đúng |
| `metric > 0` | Không có phần tử đó trong kết quả |
| `metric > bool 0` | Phần tử tương ứng nhận giá trị 0 |
| `metric == bool 0` | Phần tử tương ứng nhận giá trị 1 |

Tương tự, aggregation như `sum(metric)` trên input rỗng **không phải luôn tạo một series giá trị 0**; người viết truy vấn cần quyết định có muốn giá trị mặc định hay không.

### 7.2. `absent` và `absent_over_time`

`absent(v)` trả về một instant vector có một sample giá trị **1** khi đầu vào `v` là rỗng, và trả vector rỗng khi `v` có phần tử. Điều này hữu ích để phát hiện metric kỳ vọng không tồn tại tại thời điểm đánh giá:

```promql
absent(checkout_queue_depth{job="checkout",queue="payments"})
```

`absent_over_time(v[10m])` phát hiện việc **không có mẫu nào trong 10 phút**:

```promql
absent_over_time(
  checkout_queue_depth{job="checkout",queue="payments"}[10m]
)
```

Một ví dụ so sánh:

| Tình trạng | `checkout_queue_depth == 0` | `absent(checkout_queue_depth)` | `absent_over_time(checkout_queue_depth[10m])` |
| --- | --- | --- | --- |
| Đang có series, value = 0 | Có phần tử tương ứng | Rỗng | Rỗng |
| Đang có series, value = 7 | Rỗng | Rỗng | Rỗng |
| Series vừa ngừng xuất và stale, nhưng còn mẫu trong 10 phút | Rỗng | Có thể trả 1 khi không còn phần tử hiện hành | Rỗng do vẫn có mẫu trong cửa sổ |
| Không có series/mẫu nào cả trong 10 phút | Rỗng | Trả 1 | Trả 1 |

Đây là ví dụ **cho một series cụ thể**; các biểu thức absent có thể tạo các nhãn suy ra từ bộ lọc bằng chính xác (`=`) nhưng không tạo một kết quả riêng cho mọi instance/queue còn thiếu. Nếu selector khớp ít nhất một series, `absent` tổng thể trả rỗng dù một số series khác đã mất. Muốn phát hiện **mỗi instance mong đợi**, bạn cần tập target hoặc inventory tham chiếu.

### 7.3. `count_over_time` và `present_over_time`

```promql
count_over_time(
  checkout_queue_depth{queue="payments"}[10m]
)

present_over_time(
  checkout_queue_depth{queue="payments"}[10m]
)

last_over_time(
  checkout_queue_depth{queue="payments"}[10m]
)
```

- `count_over_time` đếm **số mẫu** có trong cửa sổ cho từng chuỗi, **không** cộng các giá trị mẫu và không cho biết queue có bao nhiêu job.
- `present_over_time` trả **1** cho mỗi series có ít nhất một mẫu trong cửa sổ.
- `last_over_time` trả giá trị của mẫu gần nhất **trong cửa sổ**, có thể là giá trị cũ nếu series đã stale. Nó không chứng minh endpoint còn đang cập nhật.
- Nếu hoàn toàn không có mẫu trong cửa sổ, các hàm trên không tự tạo series trả 0.

Kiểm tra tần suất scrape kỳ vọng trước khi diễn giải số mẫu: với scrape mỗi 15 giây, một cửa sổ 5 phút có thể có khoảng 20 mẫu khi hoạt động đều, nhưng không mặc định chính xác 20 do lệch pha, lỗi scrape và ranh giới thời gian.

### 7.4. `rate` và `increase` khi Counter thưa

Cho Counter đã được khởi tạo:

```text
t=0s   checkout_payment_failures_total{reason="timeout"} 0
t=15s  checkout_payment_failures_total{reason="timeout"} 0
t=30s  checkout_payment_failures_total{reason="timeout"} 0
```

Truy vấn:

```promql
rate(checkout_payment_failures_total{reason="timeout"}[1m])
increase(checkout_payment_failures_total{reason="timeout"}[1m])
```

có thể cho kết quả **0** khi cửa sổ chứa ít nhất hai mẫu hợp lệ và Counter không tăng. Nếu Counter mới chỉ có một mẫu hoặc chưa từng tồn tại, các biểu thức này không có đủ dữ liệu để tính. `increase` cũng có thể là số thực do cơ chế ngoại suy theo cửa sổ; không dùng phép tăng Counter để suy ra “không có sự kiện” khi metric hoàn toàn vắng mặt.

## 8. Bù zero bằng PromQL: có thể làm, nhưng phải nêu rõ điều kiện

### 8.1. Dùng `or vector(0)` cho một số tổng toàn cục

Đối với truy vấn muốn có **một giá trị tổng duy nhất**:

```promql
sum(rate(checkout_payment_failures_total{reason="timeout"}[5m]))
or vector(0)
```

`or` giữ phần tử bên trái khi có dữ liệu; nếu biểu thức bên trái rỗng, `vector(0)` cung cấp một **sample không có nhãn** giá trị 0. Đây là lựa chọn hiển thị/tính toán của người viết query, **không phải bằng chứng hệ thống thực sự đo được số lỗi bằng 0**.

Không áp dụng `or vector(0)` một cách vô điều kiện cho các truy vấn theo `service`, `instance` hoặc `queue`: `vector(0)` chỉ tạo **một series không có nhãn**, không tự sinh một zero cho từng nhãn còn thiếu. Khi service hoàn toàn ngừng scrape, phép bù này cũng có thể **che giấu lỗi**.

### 8.2. Bù zero có điều kiện bằng một tập series tham chiếu

Giả sử mọi target của job `checkout` đều được Prometheus biết qua `up`. Muốn hiển thị **tổng tốc độ timeout mỗi job** bằng 0 khi Counter chưa có mẫu nhưng job vẫn có ít nhất một target `UP`:

```promql
sum by (job) (
  rate(checkout_payment_failures_total{job="checkout",reason="timeout"}[5m])
)
or on (job)
(
  0 * count by (job) (up{job="checkout"} == 1)
)
```

Vế phải chỉ tạo một dòng zero cho job khi có ít nhất một target với `up==1`; vì vậy nó bảo toàn nhãn `job` của kết quả. Cách này tránh bù 0 khi **không có target nào scrape thành công**, nhưng vẫn không chứng minh ứng dụng đã instrument Counter đúng. Nếu metric bị xóa sau deployment mà target vẫn `UP`, kết quả có thể là 0 giả. Phải có một quy tắc kiểm tra tính hiện diện của metric kỳ vọng hoặc một hợp đồng instrumentation riêng.

Với **mỗi queue/instance**, chỉ có thể bù zero đáng tin nếu có **tập nhãn tham chiếu đầy đủ và ổn định** tương ứng với các queue/instance được mong đợi. Một scalar 0 đơn lẻ không biết phải tạo series cho nhãn nào. Cũng không nên bù 0 cho Gauge toàn cục đang không đo được: dữ liệu thiếu lúc đó là một sự cố quan sát.

### 8.3. Quy tắc sử dụng fallback

| Mục đích | Có thể bù 0? | Điều kiện |
| --- | --- | --- |
| Tổng số lỗi hiển thị của một service vốn biết chắc đang được theo dõi | Có thể | Có kiểm tra sức khỏe nguồn riêng và định nghĩa rõ fallback |
| Bảng số liệu “không phát sinh giao dịch” với Counter đã khởi tạo | Thường không cần | Giá trị 0 thật đã được instrument |
| Gauge queue khi API nguồn lỗi | **Không** | Giữ trạng thái unknown/stale và đánh giá freshness |
| Alert phát hiện exporter mất kết nối | **Không** | Cần `up==0` hoặc kiểm tra target discovery |
| So sánh SLO khi mẫu số traffic biến mất | Không tự ý bù 0 | Phân biệt không có lưu lượng với mất đo lường |
| Sinh zero cho mọi nhãn động chưa từng tồn tại | Tránh | Không có inventory và dễ làm tăng cardinality |

Trong Grafana, tùy chọn hiển thị “null as zero”, biểu đồ nối các điểm hoặc phép transform tương tự chỉ thay đổi **hình ảnh**. Chúng không biến mẫu thiếu thành phép đo hợp lệ trong TSDB và có thể khiến sự cố scrape trông như một giai đoạn hoạt động tốt.

## 9. Alerting: tách sự cố nghiệp vụ khỏi mất quan sát

Một hệ thống alert ổn định cần phân biệt ít nhất ba loại trạng thái:

1. **Tín hiệu nghiệp vụ xấu:** ví dụ queue depth vượt 100, tỷ lệ lỗi tăng.
2. **Target đã biết nhưng scrape thất bại:** `up==0`.
3. **Metric kỳ vọng vắng mặt dù scrape thành công:** lỗi instrumentation, đổi nhãn hoặc exporter không còn phát metric.

### 9.1. Target đã biết nhưng không scrape được

```yaml
groups:
  - name: checkout-observability
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được target checkout"
          description: "Kiểm tra endpoint /metrics, DNS, TLS, firewall và tiến trình."
```

Rule này hoạt động với target đã biết và tạo series `up`. **Nếu cả target bị loại khỏi service discovery và không còn series `up`**, selector `up{job="checkout"} == 0` có thể trả rỗng; không thể dựa vào rule này để phát hiện mọi trường hợp mất target.

### 9.2. Không có bất kỳ target nào cho job được mong đợi

Nếu môi trường **bắt buộc** phải luôn có ít nhất một target `job="checkout"`:

```promql
absent(up{job="checkout"})
```

Rule có thể dùng `for: 2m` để tránh cảnh báo thoáng qua trong rollout. **Nhược điểm:** biểu thức chỉ cho biết không có **bất kỳ** series `up` nào khớp job; nếu 1 trong 10 instance biến mất còn 9 instance hoạt động, biểu thức sẽ **không cảnh báo**. Muốn kiểm tra số replica phải so sánh với quy mô kỳ vọng do hệ thống triển khai hoặc inventory cung cấp.

### 9.3. Scrape UP nhưng metric bắt buộc bị mất

Khi kỳ vọng **mỗi target checkout còn chạy** phải công bố metric `checkout_queue_depth` (bất kể giá trị bằng bao nhiêu), có thể lấy tập target hiện hành rồi loại bỏ các target có metric:

```promql
(up{job="checkout"} == 1)
unless on (job, instance)
checkout_queue_depth{job="checkout"}
```

Biểu thức giữ lại các target có `up=1` nhưng **không có series `checkout_queue_depth` khớp `job,instance`**. Nó phù hợp nếu exporter công bố ít nhất một series queue depth cho mỗi target. Nếu bạn cần đảm bảo **từng queue cố định** như `payments` và `refunds` đều có mặt, phải có inventory hoặc metric tham chiếu chứa nhãn `queue`: biểu thức trên chỉ kiểm tra hiện diện ở cấp target.

Với một service có hợp đồng phát metric toàn cục duy nhất, có thể dùng:

```promql
absent_over_time(
  checkout_queue_depth{job="checkout",queue="payments"}[5m]
)
```

Nó báo khi không còn **mẫu nào** trong 5 phút cho selector đó, nhưng tự nó không cho biết lý do do target down, exporter lỗi hay queue không tồn tại. Tách rule theo nguyên nhân giúp runbook hành động chính xác.

### 9.4. Tránh báo lỗi về “0” khi mất dữ liệu

Một rule kiểu:

```promql
checkout_queue_depth{job="checkout"} == 0
```

chỉ so sánh những series đang tồn tại. Nếu target mất, nó không còn trả về phần tử cần đánh giá. Ngược lại, dùng `or vector(0)` trong biểu thức cảnh báo về “không có lỗi” sẽ dễ biến mất dữ liệu thành trạng thái khỏe giả. Với alert quan trọng, luôn hỏi: **“Điều gì xảy ra nếu input trống?”**

Alertmanager chỉ xử lý cảnh báo mà Prometheus đã tạo/đưa vào firing; nó không tự đoán một metric bị thiếu phải được coi là 0. Định tuyến cảnh báo qua Alertmanager cần cấu hình riêng và kiểm thử đầu-cuối.

## 10. Lab tự kiểm chứng: zero → có giá trị → mất series → zero

Lab dùng Python `prometheus-client` và Prometheus. Mục tiêu là tạo **một Gauge có nhãn** rồi cố ý **xóa child metric khỏi exposition** để thấy sự khác nhau giữa giá trị 0 và không có series. Chạy lab trong môi trường thử nghiệm; không thay đổi targets/rules của production.

### Bước 1 — Tạo nguồn metrics có thể tái hiện

Tạo `sparse_demo.py`:

```python
import time
from prometheus_client import Counter, Gauge, start_http_server

queue_depth = Gauge(
    "demo_queue_depth",
    "Number of jobs in the payments queue.",
    ["queue"],
)
events = Counter(
    "demo_jobs_received_total",
    "Number of received jobs in the demo.",
)

start_http_server(8000)
events.inc(0)

print("Phase A: gauge is present and equals zero")
queue_depth.labels(queue="payments").set(0)
time.sleep(35)

print("Phase B: same series, value is four")
queue_depth.labels(queue="payments").set(4)
events.inc(4)
time.sleep(35)

print("Phase C: remove labelled child; exporter stays alive")
queue_depth.remove("payments")
time.sleep(90)

print("Phase D: recreate the child with an actual zero sample")
queue_depth.labels(queue="payments").set(0)
while True:
    time.sleep(5)
```

Chạy:

```bash
python -m pip install prometheus-client
python sparse_demo.py
```

Trong một terminal khác:

```bash
curl -fsS http://127.0.0.1:8000/metrics
```

Kết quả tùy giai đoạn: A có `demo_queue_depth{queue="payments"} 0`; B có mẫu bằng `4`; C **không còn dòng** `demo_queue_depth` của queue đó trong exposition; D có sample 0 trở lại. Trong giai đoạn C, endpoint vẫn phục vụ HTTP nên Prometheus có thể tiếp tục trả `up=1` cho target.

### Bước 2 — Cấu hình scrape

Đặt cấu hình tối thiểu ở `prometheus.yml` trong lab:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: sparse-demo
    static_configs:
      - targets: ["127.0.0.1:8000"]
        labels:
          env: lab
          service: checkout
```

Cấu hình trên giả sử Python và Prometheus chạy trên **cùng host ngoài container**. Nếu Prometheus chạy trong container, địa chỉ `127.0.0.1` là chính container đó; phải dùng hostname/IP có thể truy cập được từ mạng của Prometheus. Xác minh cấu hình bằng `promtool check config prometheus.yml` nếu có, khởi động/reload Prometheus, rồi kiểm tra `/targets` cho job `sparse-demo`.

### Bước 3 — So sánh các truy vấn ở từng giai đoạn

Chạy **từng biểu thức**:

```promql
up{job="sparse-demo"}

demo_queue_depth{job="sparse-demo",queue="payments"}

demo_queue_depth{job="sparse-demo",queue="payments"} == 0

absent(demo_queue_depth{job="sparse-demo",queue="payments"})

count_over_time(demo_queue_depth{job="sparse-demo",queue="payments"}[5m])

present_over_time(demo_queue_depth{job="sparse-demo",queue="payments"}[5m])
```

Kỳ vọng:

| Giai đoạn | `up` | Instant query `demo_queue_depth` | `absent(demo_queue_depth{...})` | Range có mẫu cũ? |
| --- | ---: | --- | --- | --- |
| A — zero thật | 1 | `0` | Rỗng | Có |
| B — có backlog | 1 | `4` | Rỗng | Có |
| C — metric bị xóa | 1 | Rỗng sau khi nhận biết stale | Giá trị 1 khi rỗng | Còn mẫu trong cửa sổ |
| D — xuất lại zero | 1 | `0` | Rỗng | Có |

Trong C, sau hơn một phút không có mẫu mới, `absent_over_time(demo_queue_depth{queue="payments"}[1m])` sẽ trả 1. Với `[5m]`, bạn còn thấy các mẫu A/B trong cửa sổ nên `absent_over_time(...[5m])` chưa phát hiện trống hoàn toàn. Đây là lý do cần đặt cửa sổ phù hợp mục đích giám sát.

### Bước 4 — Mô phỏng target down, tách khỏi metric thiếu

Sau khi đã quan sát giai đoạn D, dừng script Python bằng `Ctrl+C`. Target vẫn có thể được Prometheus biết nhưng lần scrape tiếp theo thất bại: `up{job="sparse-demo"}` trở về `0`. So sánh với giai đoạn C, khi `up=1` nhưng Gauge biến mất. Cả hai có thể dẫn đến không thấy metric ứng dụng, nhưng đường điều tra khác nhau.

Khởi động script lại để thấy trạng thái A và số liệu mới. Không diễn giải việc Counter reset do restart như một chuỗi không tồn tại; chỉ số Counter có thể bắt đầu lại từ 0 và vẫn cần đủ mẫu cho `rate`.

### Bước 5 — Thử alert phát hiện metric bị mất

Ví dụ rule dùng trong lab, với `rule_files` đã được Prometheus khai báo:

```yaml
groups:
  - name: sparse-demo-alerts
    interval: 5s
    rules:
      - alert: DemoTargetDown
        expr: up{job="sparse-demo"} == 0
        for: 15s
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được sparse demo"

      - alert: DemoGaugeMissing
        expr: absent_over_time(
          demo_queue_depth{job="sparse-demo",queue="payments"}[1m]
        )
        for: 10s
        labels:
          severity: warning
        annotations:
          summary: "Gauge payments biến mất hơn một phút"
```

Kiểm tra rule bằng `promtool check rules rules.yml` khi có công cụ, bảo đảm file được nạp trong `rule_files`, rồi quan sát trang `/alerts`. Giai đoạn C kéo dài 90 giây để có khoảng thời gian phù hợp kiểm tra `absent_over_time(...[1m])` và `for: 10s`. Nếu scrape/evaluation khởi động trễ hoặc chưa có dữ liệu lịch sử, thời điểm firing có thể khác; không giả định cứ đúng 70 giây là cảnh báo sẽ firing.

**Giới hạn của lab:** thử nghiệm mô tả logic rule trong Prometheus. Muốn gửi thông báo thực tế phải kết nối Alertmanager và cấu hình receiver. Việc nạp rule hợp lệ không thay thế kiểm tra trạng thái alerts và tính đúng đắn của nguồn dữ liệu.

## 11. Recording rules, Grafana và tác động lên vận hành TSDB

### 11.1. Recording rule có thể khuếch đại sự nhầm lẫn

Giả sử recording rule:

```yaml
groups:
  - name: checkout-rates
    rules:
      - record: checkout:payment_timeouts:rate5m
        expr: sum(rate(checkout_payment_failures_total{reason="timeout"}[5m]))
```

Nếu Counter đầu vào chưa được khởi tạo hoặc có quá ít mẫu, biểu thức có thể trả rỗng và recording rule không tạo một sample zero thay thế. Nếu sửa thành:

```yaml
      - record: checkout:payment_timeouts:rate5m
        expr: sum(rate(checkout_payment_failures_total{reason="timeout"}[5m])) or vector(0)
```

thì rule có thể xuất zero cả khi instrumentation bị hỏng. Quyết định này cần mô tả rõ trong hợp đồng dữ liệu và đi kèm kiểm tra sức khỏe pipeline; không được coi zero là “chứng nhận không có lỗi”.

### 11.2. Grafana: trạng thái “No data” có ý nghĩa

Một dashboard có ba chỉ báo độc lập sẽ đáng tin hơn một số tổng bị bù 0:

| Panel | PromQL | Khi nào cần chú ý |
| --- | --- | --- |
| **Scrape health** | `up{job="checkout"}` | `0`: target đã biết scrape lỗi; rỗng: có thể không được discovery |
| **Metric presence** | `absent_over_time(checkout_queue_depth{job="checkout"}[5m])` | Có giá trị 1: không có mẫu khớp selector trong 5 phút |
| **Business metric** | `checkout_queue_depth{job="checkout"}` | `0`: đã đo queue trống; rỗng: cần kiểm tra |

Nếu một panel hiển thị dữ liệu trống, kiểm tra selector, khoảng thời gian, datasource, scrape và instrumentation trước khi áp dụng tùy chọn “replace null with zero”. Số liệu cho người trực ca nên phân biệt **Unknown/No data** với trạng thái OK.

### 11.3. Dữ liệu thưa không đồng nghĩa ít chi phí

Một series được phát rất hiếm có thể có ít mẫu, nhưng nếu mỗi lần phát mang nhãn biến thiên (`request_id`, `user_id`, `pod_uid` đổi liên tục), tổng số danh tính series trong TSDB có thể rất lớn. Việc tự khởi tạo hàng triệu series zero cũng làm tăng cardinality dù giá trị đều bằng 0.

Theo dõi những tín hiệu liên quan:

```promql
prometheus_tsdb_head_series
scrape_samples_scraped{job="checkout"}
scrape_samples_post_metric_relabeling{job="checkout"}
up{job="checkout"}
```

`prometheus_tsdb_head_series` phản ánh số series ở TSDB head của Prometheus, không phải số lỗi nghiệp vụ. Hai metric scrape giúp so sánh số mẫu được scrape và số mẫu còn sau metric relabeling; một số tự động có thể khác nhau theo version/cấu hình. Nếu số series tăng mạnh sau khi khởi tạo zero hàng loạt, phải kiểm tra nhãn và exporter thay vì chỉ mở rộng RAM.

## 12. Runbook phân biệt dữ liệu bằng zero và dữ liệu biến mất

Khi dashboard bất ngờ hiển thị zero hoặc “No data”, làm theo thứ tự:

1. **Chọn đúng câu hỏi nghiệp vụ:** “Không có request?”, “Queue thật sự rỗng?” hay “Prometheus không đo được?”. Đừng kết luận trước khi xem nguồn.
2. **Kiểm tra discovery và target:** vào `/targets`, xem target mong đợi có được khám phá không. Với target có trong danh sách, kiểm tra `up`, lỗi HTTP/DNS/TLS và thời gian scrape.
3. **Đọc exposition trực tiếp:** từ cùng mạng mà Prometheus chạy, xem `/metrics` có tên metric và bộ nhãn mong đợi không. Nếu thấy mẫu `0`, đó là dữ liệu đã phát; nếu không có dòng, quay về instrumentation.
4. **Kiểm tra relabeling:** target relabeling có drop target? metric relabeling có drop metric hoặc đổi nhãn? Tên metric có thay sau deployment?
5. **So sánh instant và range query:** dùng selector raw, `count_over_time(metric[5m])`, `absent(metric)`, `absent_over_time(metric[5m])` để biết chỉ mất trong hiện tại hay đã không có mẫu đủ lâu.
6. **Kiểm tra ngữ nghĩa Counter/Gauge:** đã khởi tạo child của Counter có nhãn chưa? Gauge zero có xuất phát từ phép đo thành công? Có stale cache hoặc thiếu đủ mẫu cho `rate`?
7. **Rà soát dashboard và alert:** có `or vector(0)` hoặc transform null→zero làm che mất lỗi? Alert có nhánh riêng cho mất target/metric không?
8. **Đánh giá chi phí:** nếu khởi tạo zero để sửa tình trạng thưa, có tăng quá nhiều series hoặc cardinality không?

### Một số chẩn đoán thường gặp

| Dấu hiệu | Khả năng nguyên nhân | Hành động |
| --- | --- | --- |
| `up=1`, Gauge không có | Exporter không phát metric, metric relabeling drop, tên/nhãn đổi | Xem `/metrics` và cấu hình relabeling |
| `up=0`, metric không có | Scrape thất bại | Khắc phục endpoint, mạng, TLS, timeout |
| Không có cả `up` cho job | Không có target được discovery hoặc job sai | Kiểm tra service discovery và `relabel_configs` |
| Counter giá trị 0 nhưng `rate` rỗng | Chưa đủ hai mẫu trong window hoặc mới reset | Đợi đủ mẫu, chọn cửa sổ theo scrape interval |
| Counter chưa có series trong khi chưa phát sinh lỗi | Child nhãn chưa được khởi tạo | Khởi tạo zero cho nhãn hữu hạn đã biết, sau khi xác nhận ngữ nghĩa |
| Gauge bằng 0 dù nguồn không truy cập được | Code đã gán zero mặc định khi lỗi | Sửa instrumentation, xuất health/freshness riêng |
| Instant query rỗng, range còn mẫu | Series stale hoặc không còn cập nhật nhưng dữ liệu lịch sử còn | Dò thời điểm ngừng phát, xem target và nhãn |
| Dashboard toàn số 0 sau deployment | Query fallback hoặc Grafana null→zero che thay đổi nhãn | Xem raw PromQL, selector, deployment diff |
| Metric xuất quá nhiều series “0” | Khởi tạo các tổ hợp nhãn động không kiểm soát | Giảm nhãn, chỉ tạo tập nhãn hữu hạn cần quan sát |

## 13. Bài tập và câu hỏi tự kiểm tra

### Bài 1 — Đọc ba trạng thái

Trong ba tình huống sau, sự kiện nào được chứng minh?

```text
A. checkout_queue_depth{queue="payments"} 0
B. checkout_queue_depth{queue="payments"} không có dòng trên /metrics
C. up{job="checkout",instance="checkout:8080"} 0
```

**Đáp án:** A chứng minh exporter đã phát sample Gauge 0 tại thời điểm quan sát; còn phải biết Gauge có được cập nhật đúng từ nguồn hay không. B chỉ cho biết metric vắng mặt, không chứng minh queue trống. C cho biết một target được Prometheus theo dõi nhưng lần scrape không thành công; nó không tự chứng minh checkout hoàn toàn ngừng phục vụ nghiệp vụ.

### Bài 2 — Đọc Counter thưa

Tại `t=0` ứng dụng chưa có Counter child `reason="timeout"`. `t=30s` xảy ra timeout đầu tiên khiến metric xuất hiện với value 1. Prometheus scrape mỗi 15 giây. Tại `t=35s` chạy `rate(counter[1m])` và không thấy kết quả. Có phải tốc độ lỗi bằng 0?

**Đáp án:** Không thể kết luận. Có thể lúc đó chỉ có một mẫu cho series mới; `rate` cần ít nhất hai mẫu. Việc khởi tạo child zero khi ứng dụng khởi động giúp phân biệt “chưa có sự kiện” với “chưa có series”.

### Bài 3 — Viết truy vấn phù hợp

Yêu cầu gồm:

1. Kiểm tra target `checkout` bị lỗi scrape.
2. Báo khi toàn bộ job `checkout` không có target nào được Prometheus biết.
3. Báo khi không có mẫu `checkout_queue_depth{queue="payments"}` trong 10 phút.
4. Kiểm tra số mẫu Gauge trong 5 phút.

**Một đáp án hợp lý:**

```promql
up{job="checkout"} == 0

absent(up{job="checkout"})

absent_over_time(checkout_queue_depth{job="checkout",queue="payments"}[10m])

count_over_time(checkout_queue_depth{job="checkout",queue="payments"}[5m])
```

Mỗi truy vấn cần chạy riêng. Các biểu thức có phạm vi khác nhau: target down, không còn targets, metric mất dài hạn và số mẫu đã thu thập. Với nhiều targets/queues, phải bổ sung inventory hoặc phép so sánh tập để phát hiện đầy đủ trường hợp thiếu từng đối tượng.

### Bài 4 — Thiết kế dashboard đáng tin

Một Grafana panel thể hiện `sum(rate(checkout_payment_failures_total[5m])) or vector(0)` và luôn có màu xanh khi số lỗi là 0. Hãy chỉ ra ba trường hợp mà panel có thể khiến người vận hành hiểu sai.

**Gợi ý:** (1) ứng dụng chưa khởi tạo Counter child; (2) tất cả targets không scrape được hoặc không còn được discovery; (3) metric bị đổi tên/nhãn hoặc bị drop sau relabeling. Trong cả ba tình huống, fallback `vector(0)` có thể xuất 0 dù không còn phép đo đáng tin. Bổ sung panels/alerts kiểm tra `up`, sự hiện diện và độ mới metric.

### Bài 5 — Lý giải một sai lầm về staleness

Một Gauge có mẫu `7` lúc 10:00, ngừng xuất lúc 10:01. Đến 10:02, instant query không còn thấy series; `last_over_time(gauge[5m])` vẫn trả 7. Có mâu thuẫn không?

**Đáp án:** Không. Instant query tôn trọng ngữ nghĩa staleness, còn range query vẫn đọc mẫu thực trong cửa sổ 5 phút. `last_over_time` không khẳng định Gauge đang được cập nhật ở 10:02. Muốn kiểm tra độ mới nghiệp vụ, dùng timestamp do ứng dụng cập nhật lúc đo thành công.

## 14. Những nguyên tắc cần mang sang PromQL và vận hành

1. **0 có nghĩa là có dữ liệu:** đó là một sample đã đo; đừng đồng nhất với “chưa có lỗi” nếu không kiểm chứng chất lượng nguồn.
2. **Không có series là thiếu thông tin:** có thể do chưa từng tạo child nhãn, relabeling, discovery, scrape lỗi hoặc metric bị thay đổi.
3. **Dữ liệu thưa khác dữ liệu sai:** nhưng nó có thể làm `rate` thiếu mẫu, biểu đồ rời rạc và alert khó đánh giá.
4. **Staleness khác xóa lịch sử:** instant query có thể rỗng trong khi range vẫn xem được các mẫu cũ.
5. **Chỉ khởi tạo zero cho các nhãn hữu hạn có ý nghĩa:** ưu tiên sửa instrumentation trước khi dùng fallback PromQL.
6. **Không bù zero trong cảnh báo sức khỏe dữ liệu:** tách rõ lỗi nghiệp vụ, scrape failure, thiếu target và thiếu metric.
7. **Giữ nhãn ổn định và quan sát cardinality:** mọi thay đổi nhãn tạo danh tính series mới, ảnh hưởng truy vấn, rules, Grafana và TSDB.

Người vận hành Prometheus cần biết không chỉ **con số đang là bao nhiêu**, mà còn **con số đó có thực sự được quan sát gần đây từ nguồn đáng tin hay không**. Phân biệt zero, series chưa tồn tại và dữ liệu thưa là nền tảng để xây dựng truy vấn PromQL đúng, alerting rules hành động được và dashboard không che khuất sự cố.
