# Lookback và cách chọn mẫu gần nhất cho instant vector

## 1. Bài toán: tại sao truy vấn lúc 12:00:40 vẫn có giá trị từ 12:00:30?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, dữ liệu được lấy qua scrape, service discovery và relabeling, lưu thành chuỗi thời gian trong TSDB, rồi được truy vấn bằng PromQL để xây dựng recording/alerting rules và dashboard Grafana. Scrape xảy ra theo lịch riêng của từng target; còn người vận hành có thể truy vấn ở **bất kỳ thời điểm nào**. Vì vậy thời điểm đánh giá PromQL thường **không trùng** với timestamp của mẫu mà Prometheus đã ingest.

Giả sử một target được scrape mỗi 30 giây:

```text
12:00:00   cpu_temperature_celsius{instance="node-a"} 60
12:00:30   cpu_temperature_celsius{instance="node-a"} 61
12:01:00   cpu_temperature_celsius{instance="node-a"} 62
```

Bạn yêu cầu một **instant query** tại **12:00:40**:

```promql
cpu_temperature_celsius{instance="node-a"}
```

Prometheus thường trả giá trị **61**, vì mẫu mới nhất **không muộn hơn** thời điểm 12:00:40 là mẫu 12:00:30. Nó **không** nội suy tuyến tính từ 61 lên 62 và **không** dùng mẫu 12:01:00 từ tương lai. Cơ chế chọn một mẫu gần nhất **ở phía quá khứ** này là trọng tâm của bài.

Sau bài học thuộc chương **Thời gian truy vấn**, người học có thể:

1. Giải thích ý nghĩa của thời điểm đánh giá, instant vector selector và **lookback delta**.
2. Tự tính mẫu nào được chọn từ bảng timestamp khi thời gian scrape và truy vấn không trùng nhau.
3. Phân biệt **lookback hết hạn** với **staleness marker**, target `up=0`, target biến mất và không có mẫu mới.
4. Phân biệt instant selector, range selector, instant query và range query với `step`.
5. Sử dụng `timestamp()`, `time()`, `last_over_time()`, `absent_over_time()` và API để điều tra “đường phẳng”, lỗ hổng dữ liệu và cảnh báo không firing.

## 2. Khái niệm nền tảng: thời điểm đánh giá và mẫu dữ liệu

Một **time series** được xác định bởi tên metric và tập nhãn. Mỗi mẫu trong series mang timestamp và giá trị; giá trị có thể là float hoặc native histogram tùy loại metric.

```text
Series:
  cpu_temperature_celsius{instance="node-a",job="node-exporter"}

Stored samples (timestamp, value):
  (12:00:00, 60)
  (12:00:30, 61)
  (12:01:00, 62)
```

Trong một instant query, Prometheus nhận **một thời điểm đánh giá** `t`. Với biểu thức là một *instant vector selector* như `cpu_temperature_celsius{instance="node-a"}`, Prometheus tìm một mẫu phù hợp cho **mỗi series**. Quy tắc thông thường:

- Chỉ xem các mẫu có timestamp **không sau** `t`.
- Chọn **mẫu mới nhất** còn hợp lệ trong giới hạn thời gian nhìn lại (*lookback delta*).
- Nếu không tìm được mẫu đủ gần, **không trả phần tử đó** trong instant vector.
- Nếu gặp dấu hiệu series đã **stale**, không lấy một mẫu cũ hơn marker để giả làm giá trị hiện tại.

Với Prometheus mặc định, lookback delta là **5 phút**. Có thể điều chỉnh bằng tham số máy chủ `--query.lookback-delta`; các phiên bản API Prometheus hiện đại cũng hỗ trợ ghi đè trên từng request qua `lookback_delta`. Luôn kiểm tra phiên bản và cấu hình đang vận hành trước khi giả định mặc định đã bị hoặc chưa bị thay đổi.

### 2.1. Phân biệt “mẫu gần nhất” với “mẫu gần nhất theo khoảng cách tuyệt đối”

Lookback ở đây **không tìm mẫu có timestamp gần `t` nhất ở cả hai phía**. Nó tìm mẫu **mới nhất trước hoặc tại `t`**. Ví dụ:

```text
Mẫu A tại 12:00:30, giá trị 61
Thời điểm đánh giá: 12:00:59
Mẫu B tại 12:01:00, giá trị 62

Tại 12:00:59 → chọn mẫu A, dù B chỉ cách 1 giây.
```

Lý do: query tại một thời điểm không được tự động sử dụng dữ liệu xảy ra sau thời điểm đó. Điều này đặc biệt quan trọng khi so sánh lịch sử, backtesting alert hoặc điều tra một sự cố theo timeline.

### 2.2. Instant vector chỉ có một mẫu cho mỗi series tại thời điểm đánh giá

Nếu truy vấn:

```promql
up{job="checkout"}
```

và Prometheus đang quản lý 3 target của job đó, kết quả có thể gồm 3 phần tử, mỗi phần tử mang tập nhãn `instance` khác nhau. **Instant vector** không có nghĩa “chỉ một số duy nhất”; nó là **tập series, mỗi series có tối đa một mẫu được chọn** tại thời điểm đánh giá.

Ngược lại, `sum(up{job="checkout"})` tổng hợp những phần tử hiện diện thành giá trị tổng; nếu một target biến mất khỏi truy vấn vì stale hoặc không được discovery giữ lại, `sum` chỉ cộng những phần tử còn có mặt, không tự suy ra tổng số replica đáng lẽ phải được giám sát.

## 3. Lookback delta: cửa sổ tìm mẫu quá khứ

Hình dung tại thời điểm `t`, selector tìm trong đoạn thời gian quá khứ dài `lookback delta`:

```text
                  cửa sổ tìm mẫu (mặc định 5 phút)
         ◄────────────────────────────────────────────►
       t - 5m                                        t
         |--------------------------------------------|
   quá cũ  ×          ● 11:59:20    ● 12:00:00       ↑ đánh giá 12:00:40

Chọn mẫu mới nhất ở bên trái t: 12:00:00.
```

Nếu mẫu mới nhất đã cách thời điểm đánh giá **hơn 5 phút**, selector không trả series đó. **Không có phép kéo dài vô hạn** giá trị cũ và cũng không có cơ chế tự điền số 0 cho một series mất dữ liệu.

### 3.1. Ví dụ với cùng một series

Giả sử series `queue_depth{queue="critical"}` chỉ còn mẫu cuối cùng lúc **12:00:00**, giá trị **7**, không có stale marker được ghi nhận sau mẫu đó, và server đang dùng lookback mặc định 5 phút:

| Thời điểm query | Tuổi của mẫu cuối | Kết quả của `queue_depth{queue="critical"}` |
| --- | --- | --- |
| 12:00:00 | 0 giây | **7** |
| 12:00:30 | 30 giây | **7** |
| 12:02:00 | 2 phút | **7** |
| 12:04:30 | 4 phút 30 giây | **7** |
| 12:06:00 | 6 phút | **Không có phần tử** |
| 12:10:00 | 10 phút | **Không có phần tử** |

Ví dụ cố ý không sử dụng mốc **đúng 5 phút** để tránh phụ thuộc chi tiết biên giới thời gian. Điều cần nắm là mẫu còn đủ mới thì được dùng, mẫu quá cũ thì biến mất khỏi instant vector.

**Một hệ quả vận hành:** nếu thực tế exporter đã dừng phát mẫu nhưng Prometheus chưa có staleness marker, dashboard có thể tiếp tục hiển thị giá trị 7 **trong một khoảng ngắn**, dù ứng dụng không còn công bố giá trị mới. Đây là hành vi chọn mẫu được thiết kế cho các lần scrape rời rạc, không phải bằng chứng rằng exporter vẫn hoạt động.

### 3.2. Lookback không giống retention

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| `scrape_interval` | Bao lâu scraper cố thu thập mẫu mới? | 15 giây |
| `scrape_timeout` | Chờ một lần scrape tối đa bao lâu? | 5 giây |
| `lookback delta` | Khi truy vấn tại `t`, mẫu cũ đến mức nào còn được chọn cho instant selector? | Mặc định 5 phút |
| `evaluation_interval` | Bao lâu recording/alerting rules được đánh giá? | 30 giây |
| TSDB retention | Giữ dữ liệu lịch sử trên đĩa bao lâu? | Ví dụ 15 ngày |
| Grafana query `step` | Khoảng cách giữa các thời điểm PromQL được đánh giá để vẽ đồ thị? | Ví dụ 1 phút |

Một mẫu 2 ngày tuổi **vẫn có thể được truy vấn ở mốc lịch sử tương ứng** nếu còn trong retention. Lookback 5 phút không có nghĩa Prometheus chỉ giữ 5 phút dữ liệu; nó chỉ quyết định cách instant selector chọn mẫu **tại một thời điểm đánh giá**.

## 4. Ví dụ timeline đầy đủ với nhiều lần scrape

Một instance `checkout-1:8080` được scrape mỗi 30 giây. Giả sử các mẫu của `http_requests_total`:

| Timestamp ghi nhận | Counter |
| --- | ---: |
| 12:00:00 | 100 |
| 12:00:30 | 105 |
| 12:01:00 | 113 |
| 12:01:30 | 118 |

Chúng ta thực hiện các instant query cho cùng biểu thức:

```promql
http_requests_total{job="checkout",instance="checkout-1:8080"}
```

| Thời điểm đánh giá | Mẫu được chọn | Giá trị |
| --- | --- | ---: |
| 12:00:05 | 12:00:00 | 100 |
| 12:00:29 | 12:00:00 | 100 |
| 12:00:30 | 12:00:30 | 105 |
| 12:00:44 | 12:00:30 | 105 |
| 12:01:15 | 12:01:00 | 113 |
| 12:01:31 | 12:01:30 | 118 |

Mỗi lần lấy một mẫu **mới nhất tại hoặc trước** mốc query. Selector không chia đôi khoảng thời gian để tính số trung bình và không cộng dồn các mẫu vào một giá trị mới.

```mermaid
flowchart LR
    S1["12:00:00<br/>100"] --> S2["12:00:30<br/>105"]
    S2 --> S3["12:01:00<br/>113"]
    S3 --> S4["12:01:30<br/>118"]
    Q1["Query<br/>12:00:44"] -.->|"chọn mẫu mới nhất trước query"| S2
    Q2["Query<br/>12:01:15"] -.->|"chọn mẫu mới nhất trước query"| S3
```

**Cảnh báo về cách hiển thị:** các công cụ vẽ đường có thể nối hai điểm trên biểu đồ, trông như có một đoạn thẳng giữa hai thời điểm. Đó có thể là **cách vẽ của UI**; bản thân instant selector không nội suy giá trị 109 tại 12:00:45 khi hai mẫu lân cận là 105 và 113.

## 5. Instant query và range query khác nhau ở đâu?

Prometheus có hai hình thức đánh giá truy vấn qua API:

- **Instant query:** đánh giá biểu thức PromQL **một lần tại một thời điểm**, ví dụ `12:00:44`.
- **Range query:** đánh giá **cùng biểu thức nhiều lần** tại các thời điểm cách đều từ `start` tới `end` theo tham số `step`.

Range query **không đổi định nghĩa của instant selector**. Tại **mỗi step**, nếu biểu thức có một instant selector, nó lại chọn mẫu mới nhất có hiệu lực tại step đó.

Ví dụ dữ liệu gốc ở phần 4, một range query với `step=15s` có thể cho kết quả:

| Thời điểm step | Mẫu gốc được chọn | Giá trị instant selector |
| --- | --- | ---: |
| 12:00:30 | 12:00:30 | 105 |
| 12:00:45 | 12:00:30 | 105 |
| 12:01:00 | 12:01:00 | 113 |
| 12:01:15 | 12:01:00 | 113 |
| 12:01:30 | 12:01:30 | 118 |

**Tại sao đồ thị có thể có hai điểm giống hệt nhau?** Range query chạy ở thời điểm 12:00:30 và 12:00:45, nhưng trong khoảng đó scraper chưa ghi mẫu mới, nên cả hai step đều chọn cùng một mẫu gốc 12:00:30.

### 5.1. Phân biệt `step` của query với `scrape_interval`

Nếu Prometheus scrape mỗi 30 giây còn Grafana gửi range query với step 10 giây, có thể có **nhiều điểm hiển thị lặp lại cùng một mẫu gốc**. Giảm step xuống 1 giây không tạo ra một triệu quan sát từ ứng dụng; nó chỉ tăng số thời điểm PromQL được đánh giá.

Nếu Grafana đặt step 2 phút, kết quả lại thưa hơn, dù Prometheus đã lưu các mẫu mỗi 30 giây. Khi muốn xem biến động ngắn, phải đảm bảo cả **scrape interval** và **độ phân giải query** phù hợp; chỉ chỉnh một phía có thể không đủ.

### 5.2. API mẫu để kiểm tra

Truy vấn instant ở một thời điểm ISO 8601:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{job="checkout"}' \
  --data-urlencode 'time=2026-12-06T12:00:45Z'
```

Truy vấn range:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:02:00Z' \
  --data-urlencode 'step=15s'
```

Những timestamp và nhãn trong lệnh là ví dụ; kết quả chỉ xuất hiện nếu server thật có dữ liệu tại các mốc đó. Hậu tố `Z` biểu thị thời gian UTC; cần chú ý múi giờ khi đối chiếu với thời gian hiển thị ở Grafana hoặc log ứng dụng.

**Điểm dễ nhầm trong JSON trả về:** range query thường gắn timestamp **thời điểm step** vào phần tử kết quả. Điều này **không chứng minh mẫu gốc được scrape đúng tại step**. Nếu cần timestamp mẫu gốc do instant selector chọn, dùng hàm `timestamp()` như phần 8.

## 6. Staleness: vì sao series biến mất **trước** khi hết lookback?

**Lookback chỉ là một phần của câu chuyện.** Prometheus có cơ chế đánh dấu series **stale** khi nguồn không còn công bố metric, một scrape thất bại hoặc target bị loại khỏi quá trình thu thập. Staleness marker biểu thị rằng giá trị cũ **không nên tiếp tục được coi là hiện tại**.

Giả sử:

```text
12:00:00  queue_depth{queue="critical"} 7
12:00:30  queue_depth{queue="critical"} 8
12:01:00  stale marker (metric không còn được target trả về)
12:01:30  query instant queue_depth
```

Dù mẫu `12:00:30` chỉ cách thời điểm query **1 phút**, instant selector **không** quay lại lấy mẫu 8 nếu đã gặp dấu hiệu stale ở 12:01:00. Kết quả thường là **không có phần tử**. Nếu sau đó có mẫu hợp lệ mới cho cùng series, series có thể xuất hiện trở lại.

```mermaid
flowchart TD
    Q[Instant selector tại thời điểm t] --> F{Có mẫu trước / tại t?}
    F -->|Không| N[Không trả series]
    F -->|Có| S{Mẫu hiện hành là stale marker?}
    S -->|Có| N
    S -->|Không| L{Mẫu nằm trong lookback?}
    L -->|Không| N
    L -->|Có| R[Trả mẫu mới nhất]
```

Sơ đồ trên tóm tắt hành vi quan sát khi instant selector gặp dữ liệu và marker trong quá trình tìm kiếm; một số chi tiết về thời điểm ghi marker phụ thuộc hoàn cảnh mất target và phiên bản Prometheus.

### 6.1. Target active nhưng scrape thất bại

Nếu target vẫn có trong scrape pool nhưng lần scrape gần nhất thất bại, Prometheus thường ghi:

```promql
up{job="checkout",instance="checkout-1:8080"}
```

với giá trị **0** cho lần scrape lỗi. Các metric nghiệp vụ của exporter có thể được đánh dấu stale và biến mất khỏi instant query ngay sau đó, dù mẫu trước vẫn còn trong 5 phút lookback.

Không được suy ra:

> “`up=0` thì metric cũ chắc chắn vẫn được trả lại 5 phút.”

Khi có marker stale, câu khẳng định đó không đúng.

### 6.2. Target biến mất khỏi service discovery

Khi một Pod bị xóa hoặc target bị loại bởi relabeling, Prometheus không còn lập lịch scrape target đó. Việc ghi stale marker cho các series cũ có thể **trễ hơn** thời điểm target biến mất (trong một số tình huống khoảng vài kỳ scrape). Nếu Prometheus bị restart trước khi marker được ghi, cơ chế lookback có thể trở thành đường dự phòng để ngừng hiển thị mẫu cũ sau một khoảng.

Vì vậy:

- **`up=0`:** thường chỉ target còn được quản lý nhưng lần scrape gần nhất thất bại.
- **Không thấy `up` của một instance:** có thể target không còn được discovery giữ lại, series đã stale hoặc chưa từng có mẫu.
- **Không thấy metric nghiệp vụ:** có thể do scrape lỗi, instrumentation bỏ metric, target biến mất hoặc giới hạn lookback; phải kiểm tra nhiều nguồn.

Để biết liệu số replica được giám sát có đủ hay không, cần so sánh **Status → Targets**, service discovery và nguồn trạng thái workload (ví dụ Kubernetes/kube-state-metrics). Chỉ đếm `sum(up)` không phát hiện đầy đủ những target bị mất khỏi discovery.

### 6.3. Phân biệt marker stale với dữ liệu hết retention

Staleness **không xóa ngay** các điểm dữ liệu cũ trong TSDB. Bạn vẫn có thể xem lịch sử bằng một truy vấn khoảng thời gian phù hợp khi dữ liệu còn trong retention, dù một instant query ở hiện tại không trả series. Retention quyết định bao lâu dữ liệu lịch sử còn trên đĩa; lookback/staleness quyết định mẫu nào được coi là hiện hành tại một thời điểm đánh giá.

## 7. Instant selector so với range selector `metric[10m]`

Một **instant selector**:

```promql
queue_depth{job="queue-exporter"}
```

trả tối đa một mẫu hợp lệ của mỗi series theo lookback. Một **range selector**:

```promql
queue_depth{job="queue-exporter"}[10m]
```

chọn **các mẫu trong cửa sổ 10 phút** trước và gồm thời điểm đánh giá, không áp dụng quy tắc “chỉ giữ một mẫu gần nhất của instant selector”. Range vector có nhiều mẫu, thích hợp cho các hàm phân tích chuỗi thời gian.

Với range selector thông thường, khoảng thời gian là **mở bên trái, đóng bên phải**: mẫu đúng ở mốc `t - 10m` bị loại, mẫu ở `t` được tính. Một mẫu cách 7 phút **có thể nằm trong** `metric[10m]` dù instant selector với lookback 5 phút **không** chọn nó.

### 7.1. `last_over_time()` không tương đương lookback mặc định

```promql
last_over_time(queue_depth{job="queue-exporter"}[10m])
```

Hàm này chọn **mẫu gần nhất trong range 10 phút** cho từng series. Giả sử mẫu thường cuối lúc 12:00:00, query tại 12:07:00:

- `queue_depth` có thể **không xuất hiện** vì mẫu cuối đã quá lookback mặc định 5 phút.
- `last_over_time(queue_depth[10m])` vẫn có thể trả giá trị cũ từ **12:00:00**, bởi 7 phút vẫn trong range 10 phút.

Điều đó không nhất thiết là bug; truy vấn đã yêu cầu một câu hỏi **khác**: “mẫu cuối trong 10 phút vừa qua là gì?” thay cho “mẫu nào còn được coi là hiện tại?”.

**Rủi ro:** nếu đem `last_over_time(metric[1h])` thay cho metric tức thời trong alert sức khỏe, bạn có thể hiển thị “vẫn có dữ liệu” quá lâu sau khi exporter dừng. Khi hiển thị giá trị cuối cùng cho phân tích lịch sử, nên kèm **tuổi của mẫu** và phân biệt rõ dữ liệu cũ với giá trị hiện hành.

### 7.2. `present_over_time()` và `absent_over_time()`

```promql
present_over_time(queue_depth{job="queue-exporter"}[10m])
```

Trả **1 cho các series có ít nhất một mẫu** trong range; nó không nói lần scrape gần nhất thành công.

```promql
absent_over_time(queue_depth{job="queue-exporter"}[10m])
```

Trả tín hiệu khi **không có mẫu phù hợp trong cả cửa sổ**. Đây là cách kiểm tra không có dữ liệu trong một khoảng thời gian, khác với chỉ nhìn kết quả instant vector rỗng tại một mốc.

Nếu một job có nhiều instance, biểu thức `absent_over_time(metric{job="..." }[10m])` có thể **không báo** khi chỉ một instance biến mất trong khi các instance khác vẫn có mẫu. Muốn kiểm tra mất từng instance phải có **tập instance mong đợi** từ hệ thống discovery/workload hoặc viết nhãn target cụ thể và bảo đảm tồn tại tương ứng.

### 7.3. `rate()` và `increase()` cần nhiều mẫu

```promql
rate(http_requests_total{job="checkout"}[5m])
```

`rate()` dùng **các mẫu trong range vector** để ước lượng tốc độ counter/giây và xử lý các counter reset được quan sát. Với counter dạng float, cần **ít nhất hai mẫu** trong cửa sổ mới có đủ thông tin tính tốc độ. Nếu một target scrape mỗi 5 phút và bạn truy vấn `rate(...[1m])`, nhiều thời điểm sẽ không đủ mẫu, dù một instant selector vẫn có thể trả giá trị counter gần nhất.

Trong vận hành, cửa sổ `rate()` thường cần đủ dài so với `scrape_interval`; quy tắc kinh nghiệm là bắt đầu từ **ít nhất khoảng bốn lần interval** rồi điều chỉnh theo độ mượt và khả năng phản ứng của alert. Đây là một kinh nghiệm chọn range, không phải cùng khái niệm với lookback delta.

### 7.4. Stale marker trong range vector

Các hàm làm việc với range vector thông thường xem **các mẫu dữ liệu thực trong khoảng** và không coi stale marker là một giá trị float bình thường. Vì vậy việc có một marker stale có thể khiến **instant selector rỗng**, trong khi `last_over_time(metric[10m])` vẫn tìm thấy một mẫu thật trước marker nếu nó còn nằm trong range.

Đây là lý do không nên chẩn đoán “Prometheus tự khôi phục dữ liệu đã stale” chỉ dựa vào một kết quả `last_over_time`: hai biểu thức có quy tắc lựa chọn mẫu khác nhau.

## 8. Kiểm tra timestamp gốc bằng `timestamp()` và `time()`

Để biết giá trị hiển thị là mẫu mới hay mẫu cũ, có thể dùng:

```promql
timestamp(queue_depth{job="queue-exporter"})
```

Hàm `timestamp()` với instant vector trả **timestamp của mẫu mà selector đã chọn**, ở dạng giây Unix epoch. Khi query tại một thời điểm không trùng scrape, timestamp đó có thể **cũ hơn thời điểm query**.

```promql
time()
```

Hàm `time()` trả **thời điểm đánh giá** của biểu thức PromQL theo giây Unix epoch. Do đó một cách xem **tuổi mẫu**:

```promql
time() - timestamp(queue_depth{job="queue-exporter"})
```

Ví dụ query tại 12:00:40, mẫu gốc mới nhất 12:00:30 → giá trị **10 giây**. Khi query tại 12:02:00, mẫu mới nhất vẫn ở 12:00:30 → **90 giây**, nếu chưa có stale marker và còn trong lookback.

**Hai chú ý quan trọng:**

- Khi instant selector đã trả **vector rỗng** (do stale hoặc quá lookback), `timestamp(...)` cũng không trả phần tử cho series đó. Một biểu thức kiểm tra tuổi mẫu như `time() - timestamp(metric) > 120` không thể tự phát hiện mọi trường hợp series mất hẳn: nếu không có series thì **không còn phần tử để so sánh**.
- Timestamp của giá trị trong **JSON kết quả query_range** thường là thời điểm **step**, không phải timestamp mà `timestamp()` trả cho mẫu gốc được dùng ở step đó. Hãy phân biệt hai lớp thời gian trước khi kết luận “mẫu đã được thu thập tại đúng step”.

### 8.1. Ví dụ chẩn đoán một metric trễ

Giả sử cần kiểm tra độ tuổi mẫu của một service:

```promql
time() - timestamp(app_pending_jobs{service="checkout"})
```

Một số phần tử có thể có tuổi 5–30 giây, trong khi một phần tử khác 170 giây. Đây là tín hiệu có thể cần điều tra sự khác biệt scrape interval, exporter mất dữ liệu hoặc timestamp do exporter công bố.

Nếu một instance không xuất hiện, kiểm tra đồng thời:

```promql
up{job="checkout"}
```

và thông tin **Status → Targets** cùng source discovery. `up` tự nó là metric trạng thái scrape do Prometheus tạo; tuổi timestamp của `up` không nhất thiết giống tuổi các metric nghiệp vụ nếu exporter gắn timestamp riêng.

## 9. Exporter timestamp và `honor_timestamps`

Thông thường, khi exporter không cung cấp timestamp riêng, Prometheus gắn thời điểm thu thập phù hợp trong quá trình scrape. Nhưng một định dạng exposition có thể chứa timestamp do nguồn cung cấp; cách Prometheus xử lý chịu ảnh hưởng của tùy chọn `honor_timestamps` và cơ chế ingest.

Ví dụ exporter phục hồi từ cache và liên tục trả mẫu có timestamp **cũ 10 phút**. HTTP scrape vẫn có thể thành công, trong khi instant selector ở thời điểm hiện tại **không tìm được mẫu đủ mới**. Kết quả có thể là:

- `up=1` vì việc lấy endpoint thành công.
- Metric nghiệp vụ thiếu trong instant query vì timestamp mẫu không nằm trong lookback.
- Một range query lịch sử vẫn có thể tìm thấy mẫu cũ nếu còn được ingest.

Trường hợp này khác với HTTP timeout và khác với target bị relabeling loại bỏ. Bật `honor_timestamps: false` để Prometheus không dùng timestamp do exporter cung cấp có thể là một lựa chọn **chỉ khi phù hợp ngữ nghĩa số đo**; không tùy tiện thay timestamp sự kiện cũ bằng thời điểm scrape rồi coi dữ liệu đó là trạng thái hiện tại.

Không dùng cùng một timestamp lặp đi lặp lại cho mẫu có giá trị thay đổi nếu điều đó vi phạm ràng buộc ingest của TSDB. Cần xem log lỗi và metric nội bộ khi xuất hiện duplicate timestamp hoặc out-of-order sample.

## 10. `offset`, `@` và lookback: thay **mốc thời gian được dùng để chọn mẫu**

Một selector có `offset` lấy dữ liệu ở một mốc quá khứ so với thời điểm đánh giá:

```promql
queue_depth{job="queue-exporter"} offset 1h
```

Nếu query được đánh giá tại 13:00:00, selector tương ứng tìm mẫu quanh **12:00:00**, vẫn có quy tắc chọn mẫu hợp lệ trong khoảng lookback **tính từ mốc đã được dịch**. `offset 1h` **không** có nghĩa “cho phép kéo dài giá trị cuối trong 1 giờ”.

Một cách dùng phổ biến:

```promql
sum(rate(http_requests_total{job="checkout"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m] offset 1h))
```

Biểu thức so tốc độ request gần hiện tại với tốc độ cách đó 1 giờ. Cửa sổ `[5m]` và `offset 1h` mang hai nghĩa khác nhau: **độ dài range** và **độ lùi thời điểm đánh giá của selector**.

### 10.1. `@` ấn định thời điểm cho selector

```promql
queue_depth{job="queue-exporter"} @ 1609746000
```

`1609746000` là một Unix timestamp **minh họa**. Selector được đánh giá tại thời điểm cố định này, dù toàn biểu thức đang được truy vấn từ mốc khác. Cách dùng đặc biệt của `@ start()` hoặc `@ end()` giúp cố định mốc vào đầu/cuối range query:

```promql
queue_depth{job="queue-exporter"} @ end()
```

Khi nghiên cứu query-time semantics, hãy ghi chú rõ **mốc thời gian nào được dùng cho selector**. Một dashboard range query có nhiều step nhưng selector bị cố định bằng `@ end()` có thể trả cùng giá trị nguồn tại mọi step, khiến người xem tưởng dữ liệu không thay đổi.

## 11. Cấu hình lookback và giới hạn cần cân nhắc

Thông số Prometheus mặc định:

```text
--query.lookback-delta=5m
```

Đây là **flag của tiến trình Prometheus**, không phải trường con trong `global:` của `prometheus.yml`. Không đặt như sau:

```yaml
# Không hợp lệ: đây KHÔNG phải tùy chọn global trong prometheus.yml.
global:
  query.lookback-delta: 10m
```

Một số API phiên bản mới hỗ trợ tham số `lookback_delta` riêng trên query request:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=queue_depth{job="queue-exporter"}' \
  --data-urlencode 'lookback_delta=10m'
```

Lệnh minh họa yêu cầu lookback 10 phút **cho truy vấn đó**, nếu phiên bản server đang chạy hỗ trợ tham số. Cần đối chiếu tài liệu API đúng phiên bản và quyền cấu hình hệ thống.

**Không tăng lookback một cách máy móc** để chữa dashboard rỗng:

- Với scrape interval quá lớn, giải pháp có thể là **scrape thường xuyên hơn** hoặc xây pipeline phù hợp với nguồn chậm.
- Với target bị loại khỏi discovery, tăng lookback không tạo ra target mới.
- Với staleness marker, tăng lookback không khiến instant selector bỏ qua marker để hồi sinh giá trị cũ.
- Với exporter liên tục trả timestamp quá cũ, tăng lookback có thể che sự thật rằng dữ liệu không còn hiện hành.
- Lookback dài có thể tăng lượng dữ liệu cần tra cứu, làm thay đổi kết quả cảnh báo và làm người xem đánh đồng giá trị cũ với trạng thái hiện tại.

Chỉ điều chỉnh sau khi đã đo được nguyên nhân và mô tả rõ ý nghĩa “giá trị còn mới” đối với từng nhóm metric.

## 12. Những tình huống vận hành hay gây nhầm lẫn

| Hiện tượng | Cách giải thích có thể đúng | Cách phân biệt |
| --- | --- | --- |
| Graph có các đoạn phẳng giữa hai scrape | Nhiều step chọn cùng một mẫu gốc | So sánh `time()` với `timestamp(metric)` |
| Instant query biến mất sau một vài phút | Mẫu cuối quá lookback, không có marker | Xem thời điểm mẫu cuối và khoảng trễ |
| Metric biến mất ngay sau một scrape lỗi | Staleness marker | Kiểm tra `up`, scrape error, timeline |
| `up=0` còn metric nghiệp vụ không hiện | Scrape thất bại, business series đã stale | Xem Status → Targets và log exporter |
| Không còn `up=0` của replica đã xóa | Target rời discovery/scrape pool | So sánh active targets với số replica mong muốn |
| `last_over_time(metric[1h])` vẫn có dữ liệu nhưng instant metric rỗng | Range function đọc mẫu lịch sử, instant selector không coi mẫu đó là hiện tại | Kiểm tra `timestamp(metric)` khi có mặt và raw range |
| Scrape `up=1` nhưng metric khác rỗng | Exporter timestamp cũ, meter chưa xuất hoặc metric relabel drop | Xem body `/metrics`, timestamps, config và series |
| Alert chỉ firing rồi tự hết khi nguồn mất | Biểu thức trở thành vector rỗng thay vì tiếp tục trả mẫu thỏa điều kiện | Thiết kế alert riêng cho no-data/scrape và `absent_over_time` phù hợp |
| `rate(...[1m])` trống, instant metric vẫn hiện | Chỉ có một mẫu trong range, không đủ tính rate cho counter float | Tăng cửa sổ có đủ mẫu, kiểm tra scrape interval |
| Grafana có mốc hiện tại nhưng bảng TSDB hiển thị sample timestamp cũ | Timestamp kết quả là step đánh giá | Truy vấn `timestamp(metric)` để biết mẫu gốc |

### 12.1. Đừng dùng `or vector(0)` để che mất target

Một mẫu thường gặp:

```promql
sum(rate(http_requests_total{job="checkout"}[5m])) or vector(0)
```

Biểu thức có thể hữu ích khi **có định nghĩa rõ ràng rằng không có series tương đương với lưu lượng 0** trong một biểu đồ tổng hợp. Nhưng nếu toàn bộ target bị loại khỏi discovery, nó vẫn có thể tạo giá trị **0 trông bình thường**, che lỗi dữ liệu. Đừng dùng thủ thuật này mặc định cho các SLI/cảnh báo sức khỏe hoặc cho tỷ lệ lỗi, nơi “không biết” và “không có lỗi” là hai trạng thái khác nhau.

### 12.2. Query-time lựa chọn mẫu không sửa được nhãn bị trộn nguồn

Nếu hai instance ứng dụng bị scrape qua một load balancer chung rồi cùng mang nhãn `instance="checkout-lb"`, instant selector chỉ thấy một series bị trộn. Lookback không thể biết mẫu thuộc backend nào. Muốn khắc phục cần scrape **từng instance** và giữ nhãn định danh; sau đó dùng `sum by (...)` ở tầng PromQL để tổng hợp có chủ đích.

## 13. Quy trình 7 bước điều tra một metric mất hoặc chậm

Giả sử Grafana không còn hiển thị `app_pending_jobs` trong một vài phút. Hãy làm theo thứ tự:

1. **Xác định thời điểm đánh giá:** bảng instant tại thời điểm hiện tại hay range query quá khứ? Kiểm tra múi giờ, `start/end/step`, `offset` và `@` nếu có.
2. **Truy vấn selector raw:** chạy `app_pending_jobs{job="queue-exporter"}`, đối chiếu kết quả hiện tại và mốc ngay trước lúc mất dữ liệu.
3. **Kiểm tra tuổi mẫu:** chạy `time() - timestamp(app_pending_jobs{job="queue-exporter"})`. Nếu không có series, dùng một truy vấn range như `last_over_time(...[15m])` để xác định mẫu lịch sử gần đây nhất.
4. **Kiểm tra scrape:** xem `up{job="queue-exporter"}`, `scrape_duration_seconds` và thông báo lỗi ở **Status → Targets**.
5. **Kiểm tra discovery:** nếu thiếu target, xem service discovery và target relabeling, đối chiếu với số instance mong đợi. Không xem `up=0` và vắng mặt `up` là một hiện tượng.
6. **Kiểm tra exposition/ingest:** truy cập endpoint từ mạng phù hợp; xem metric còn được exporter công bố hay không, có timestamp tự gắn, metric relabeling hoặc lỗi duplicate/out-of-order không.
7. **Quyết định cách sửa:** khôi phục target/exporter, điều chỉnh scrape cadence, sửa timestamps/labels, hoặc điều chỉnh query/range nếu thực sự sai yêu cầu. Chỉ thay `--query.lookback-delta` khi có bằng chứng và lý do rõ.

### 13.1. Bộ truy vấn chẩn đoán

```promql
# Trạng thái các target
up{job="queue-exporter"}
```

```promql
# Series nghiệp vụ hiện hành
app_pending_jobs{job="queue-exporter"}
```

```promql
# Tuổi mẫu của những series đang hiện diện, đơn vị giây
time() - timestamp(app_pending_jobs{job="queue-exporter"})
```

```promql
# Giá trị mới nhất trong 15 phút, có thể là dữ liệu lịch sử đã stale
last_over_time(app_pending_jobs{job="queue-exporter"}[15m])
```

```promql
# Có từng thấy mẫu trong 15 phút không?
present_over_time(app_pending_jobs{job="queue-exporter"}[15m])
```

```promql
# Không còn mẫu cho selector trong toàn bộ 15 phút
absent_over_time(app_pending_jobs{job="queue-exporter"}[15m])
```

Nếu giao diện PromQL không chấp nhận các dòng chú thích, chỉ dán **phần biểu thức**, bỏ dòng bắt đầu bằng `#` trong các ví dụ.

## 14. Bài thực hành: tính bằng tay rồi kiểm chứng trên Prometheus

### 14.1. Bài A — chọn mẫu mới nhất

Giả sử lookback 5 phút, không có stale marker:

```text
queue_depth{queue="urgent"}
11:50:00 -> 3
11:51:00 -> 5
11:52:30 -> 8
11:54:00 -> 6
```

Hãy dự đoán kết quả instant selector tại:

1. 11:51:30
2. 11:53:00
3. 11:55:00
4. 12:00:00

**Đáp án:**

| Thời điểm query | Mẫu được chọn | Kết quả |
| --- | --- | --- |
| 11:51:30 | 11:51:00 | **5** |
| 11:53:00 | 11:52:30 | **8** |
| 11:55:00 | 11:54:00 | **6** |
| 12:00:00 | Mẫu 11:54 đã quá 5 phút | **Không có phần tử** |

Không có bước nội suy. Một instant query tại 11:53:00 không lấy trung bình từ 11:52:30 và 11:54:00.

### 14.2. Bài B — stale marker thắng lookback

Giả sử:

```text
12:00:00  connection_pool_active 10
12:01:00  connection_pool_active 12
12:01:30  stale marker
12:02:00  query instant
```

**Câu hỏi:** Query tại 12:02:00 có trả 12 không? Vì sao?

**Đáp án:** **Không.** Mẫu 12:01:00 mới cách 1 phút, nhưng marker 12:01:30 cho biết series không còn được coi là hiện tại. Lookback không quay lại mẫu cũ sau marker.

**Câu hỏi mở rộng:** `last_over_time(connection_pool_active[5m])` tại 12:02:00 có thể trả 12 không?

**Đáp án:** **Có thể có**, vì hàm làm việc với các mẫu thực trong range 5 phút và có thể lấy mẫu 12:01:00; điều đó không chứng minh giá trị 12 đang hiện hành.

### 14.3. Bài C — range query với bước nhỏ hơn scrape

Giả sử scrape:

```text
12:00:00 -> 100
12:00:30 -> 110
12:01:00 -> 125
```

Range query đánh giá instant selector ở các step 12:00:00, 12:00:15, 12:00:30, 12:00:45, 12:01:00.

**Đáp án theo thứ tự:** 100, 100, 110, 110, 125. Có năm điểm kết quả query dù TSDB gốc chỉ có ba mẫu; không có hai mẫu mới được sinh từ exporter tại 12:00:15 và 12:00:45.

### 14.4. Bài D — so sánh instant, last_over_time và rate

Giả sử một counter có mẫu:

```text
12:00:00 -> 100
12:01:00 -> 120
Sau đó không có mẫu hay marker stale.
```

Tại 12:08:00 với lookback 5 phút:

1. `http_requests_total`: **không có phần tử**, vì mẫu mới nhất đã cách 7 phút.
2. `last_over_time(http_requests_total[10m])`: có thể trả **120**, vì mẫu 12:01 nằm trong 10 phút.
3. `rate(http_requests_total[5m])`: **không đủ mẫu**, vì range 12:03–12:08 không chứa hai mẫu.
4. `absent_over_time(http_requests_total[5m])`: có thể trả **1** cho trạng thái vắng mặt trong range, theo nhãn do selector/func tạo.

**Giải thích:** ba biểu thức đầu đọc những kiểu và cửa sổ khác nhau; không thể chỉ đổi `metric` thành `last_over_time(metric[10m])` rồi coi là khôi phục được trạng thái hiện tại.

### 14.5. Bài E — thiết kế cảnh báo khi mất metric

Một dashboard hiển thị:

```promql
app_pending_jobs{job="queue-exporter"}
```

Team muốn cảnh báo khi **không có bất kỳ mẫu `app_pending_jobs` nào trong 10 phút**, không phải khi giá trị gauge bằng 0.

Biểu thức phù hợp cho **toàn selector**:

```promql
absent_over_time(app_pending_jobs{job="queue-exporter"}[10m])
```

Nhưng nếu job có nhiều instance, biểu thức có thể không báo khi **chỉ một instance** biến mất. Khi muốn giám sát theo từng instance, cần một tập target/replica mong đợi và quy tắc đối chiếu phù hợp. Không thể suy đầy đủ danh sách instance đáng lẽ tồn tại chỉ từ một tập series đã bị mất.

## 15. Tóm tắt cần nhớ

| Câu hỏi | Câu trả lời |
| --- | --- |
| Instant selector chọn mẫu nào? | **Mẫu mới nhất không muộn hơn thời điểm đánh giá**, đủ gần theo lookback và không bị staleness loại |
| Lookback mặc định? | **5 phút**, có thể điều chỉnh bằng flag và ở API tương ứng |
| Lookback có phải retention? | **Không**: lookback quyết định mẫu hiện hành; retention giữ lịch sử |
| Query range có tính khác instant query? | **Không** về ngữ nghĩa PromQL: nó lặp đánh giá tại nhiều `step` |
| `step` nhỏ có sinh thêm mẫu scrape? | **Không**; nhiều step có thể chọn cùng mẫu TSDB |
| Có nội suy giữa hai lần scrape không? | **Không đối với instant selector thông thường** |
| Stale marker ảnh hưởng gì? | Có thể làm series **biến mất trước khi hết lookback** |
| `up=0` và vắng mặt `up` giống nhau? | **Không**: scrape thất bại khác target không còn trong dữ liệu/discovery |
| `last_over_time(metric[10m])` có giống `metric`? | **Không**: hàm có thể lấy mẫu cũ 10 phút dù instant selector đã rỗng |
| Làm sao xem tuổi mẫu đang được chọn? | `time() - timestamp(metric)`, nhưng không bắt được series đã biến mất |

**Thông điệp cốt lõi:** Prometheus không cần có mẫu đúng vào từng giây người dùng truy vấn. Instant selector dùng **mẫu mới nhất trong quá khứ còn hợp lệ** để lấp khoảng cách giữa nhịp thu thập và nhịp đánh giá. Tuy nhiên, lookback chỉ là giới hạn tìm mẫu: **staleness marker**, việc mất target và timestamp từ exporter quyết định liệu dữ liệu đó còn mang nghĩa “hiện tại” hay không. Muốn debug chính xác, phải xem **thời điểm query, timestamp gốc, lịch scrape, marker stale và kiểu selector** thay vì chỉ tăng thời gian lookback.

### Tài liệu tham khảo chính thức

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector selectors, lookback, staleness, `offset`, `@` và query-time semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `time`, `start/end/step` và `lookback_delta`.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `timestamp()`, `time()`, `last_over_time()`, `present_over_time()`, `absent_over_time()`, `rate()`.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ý nghĩa nhãn `job`/`instance` và metric `up`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, service discovery và target relabeling.
