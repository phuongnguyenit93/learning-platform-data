# Chuỗi ngừng được cập nhật và cơ chế đánh dấu dữ liệu không còn hiện hành

Giả sử một exporter vừa trả về `memory_usage_bytes{job="api",instance="api:8080"} 524288000`. Vài phút sau, exporter không còn xuất metric đó. Trên dashboard, đường biểu diễn có thể biến mất; tuy nhiên **giá trị cuối cùng không mặc nhiên trở thành `0`**, và các mẫu cũ vẫn có thể nằm trong TSDB để truy vấn lịch sử. Prometheus phải phân biệt **một mẫu gần nhất còn được dùng khi truy vấn** với **một chuỗi đã ngừng cập nhật**.

Trong chương **Mô hình dữ liệu** của module **OBSERVABILITY_METRICS_PROMETHEUS**, cơ chế này được gọi là **staleness** (dữ liệu không còn hiện hành). Hiểu staleness là điều kiện tiên quyết để thiết kế nhãn, scrape, service discovery, relabeling, truy vấn PromQL, recording/alerting rules và dashboard Grafana đúng nghĩa. Bài học tập trung vào câu hỏi: **Khi chuỗi ngừng có mẫu mới, Prometheus biết điều đó bằng cách nào và PromQL sẽ trả về gì?**

Sau khi học, bạn có thể:

- Phân biệt **series không còn được xuất**, **scrape thất bại**, **target bị gỡ khỏi discovery**, **giá trị bằng 0** và **không có dữ liệu**.
- Giải thích **staleness marker**, **lookback delta** và sự khác nhau giữa instant vector và range vector.
- Viết PromQL phát hiện **target lỗi scrape**, **toàn bộ target biến mất** và **metric bắt buộc không còn được xuất**.
- Chẩn đoán hiện tượng biểu đồ biến mất hoặc cảnh báo tự giải quyết khi nguồn metrics ngừng cập nhật.

## 1. Chuỗi thời gian có danh tính, mẫu và thời điểm

Trong Prometheus, một **time series** được xác định bằng tên metric và toàn bộ cặp **nhãn = giá trị nhãn**. Mỗi mẫu gắn với một timestamp; các mẫu cùng danh tính tạo nên lịch sử của chuỗi:

```text
process_resident_memory_bytes{job="api",instance="api-1:8080"}
   10:00:00 -> 100000000
   10:00:15 -> 103000000
   10:00:30 -> 105000000
   10:00:45 -> ...
```

Metric trên là một **gauge**. Khi có mẫu mới giá trị `0`, điều đó nghĩa là exporter thực sự đã báo giá trị bằng không. Khi không có mẫu mới, **không thể suy ra rằng giá trị đang bằng 0, vẫn giữ nguyên hay đang tăng**.

Một thay đổi nhãn tạo ra một chuỗi mới, ví dụ thay `instance="api-1:8080"` bằng `instance="api-2:8080"`, hoặc đổi nhãn `pod` sau khi triển khai lại. Chuỗi cũ có thể ngừng được cập nhật trong khi chuỗi mới xuất hiện. Nếu không hiểu cơ chế đánh dấu cũ/mới, việc tổng hợp theo `job` có thể tạm thời đếm cả hai.

**Staleness không phải retention.** Đánh dấu một chuỗi không còn hiện hành chỉ ảnh hưởng đến cách chọn mẫu khi truy vấn; những mẫu lịch sử hợp lệ không bị xóa ngay. Việc giữ hoặc xóa dữ liệu cũ phụ thuộc chính sách lưu trữ TSDB, retention và kiến trúc lưu trữ liên quan.

## 2. Bốn nguyên nhân thường gặp khiến chuỗi ngừng cập nhật

| Tình huống | Dấu hiệu | Điều Prometheus quan sát được | Điều cần hiểu |
|---|---|---|---|
| **Exporter còn hoạt động nhưng bỏ một metric** | HTTP scrape thành công, nhưng `/metrics` không còn chứa series cụ thể | Scrape thành công, `up=1`; series cũ không xuất hiện trong kết quả scrape | Series cụ thể được đánh dấu stale; không đồng nghĩa cả target lỗi |
| **Scrape thất bại** | Timeout, lỗi kết nối hoặc scrape không hợp lệ | `up=0` đối với target vẫn được scrape; các series lấy từ lần scrape thành công trước không còn được cập nhật | Prometheus phân biệt thất bại thu thập với giá trị ứng dụng bằng 0 |
| **Target biến mất khỏi service discovery** | Pod/instance bị xóa, target bị loại bởi target relabeling | Target không còn thuộc tập được scrape | Series liên quan (kể cả `up` cũ) sẽ được đánh dấu stale sau khi Prometheus nhận ra việc gỡ target; không nhất thiết có mẫu `up=0` mới |
| **Recording rule không còn trả về một nhãn/series** | Kết quả biểu thức của một group không còn phần tử đó | Lần evaluation không tạo mẫu mới cho series recording rule trước đó | Series đầu ra của rule cũng có vòng đời và cơ chế staleness |

Ngoài ra, exporter có thể gửi **timestamp tường minh** cho mẫu; trường hợp này có ngoại lệ quan trọng được trình bày ở phần 6.

Những khái niệm cần tách bạch:

- **Target**: endpoint dự kiến để Prometheus scrape, chẳng hạn `api-1:8080`.
- **Scrape**: một lần Prometheus đọc endpoint đó.
- **Series**: một tổ hợp tên metric và nhãn; một scrape có thể chứa hàng trăm hoặc hàng nghìn series.
- **Sample**: một điểm dữ liệu của series.
- **Stale**: series đã được phát hiện không còn có mẫu hiện hành; không phải một giá trị nghiệp vụ mới.

## 3. Staleness marker: mốc kết thúc hiệu lực của mẫu gần nhất

Prometheus sử dụng một **giá trị NaN đặc biệt dành riêng** làm *staleness marker* trong TSDB. Marker thuộc cơ chế nội bộ của hệ thống; nó **không phải** giá trị `NaN` thông thường do phép toán tạo ra, cũng không phải số `0` hay một metric mới tên `stale`.

Khi một **instant vector selector** gặp marker là mẫu mới nhất tại hoặc trước thời điểm truy vấn, selector **loại chuỗi đó khỏi kết quả**, ngay cả khi vẫn có mẫu bình thường mới được ghi chỉ vài giây trước. Khi một mẫu hợp lệ mới cho cùng danh tính series được ghi sau marker, chuỗi có thể xuất hiện lại.

Ví dụ một metric `worker_queue_depth` được lấy mẫu 15 giây một lần:

```text
Thời gian        Sự kiện của worker_queue_depth{instance="api-1:8080"}
10:00:00         mẫu 7
10:00:15         mẫu 9
10:00:30         stale marker (metric biến mất khỏi lần scrape thành công)
10:00:45         không có mẫu mới
10:01:00         mẫu 4 (metric xuất hiện trở lại)
```

| Truy vấn | Kết quả minh họa | Giải thích |
|---|---|---|
| Instant `worker_queue_depth` tại 10:00:20 | 9 | Lấy mẫu mới nhất hợp lệ trước thời điểm đánh giá |
| Instant `worker_queue_depth` tại 10:00:40 | Không có series | Đã đi qua stale marker lúc 10:00:30 |
| Instant `worker_queue_depth` tại 10:00:50 | Không có series | Chưa có mẫu hợp lệ mới |
| Instant `worker_queue_depth` tại 10:01:05 | 4 | Series đã xuất hiện lại với mẫu mới |

**Lưu ý:** Dòng thời gian trên minh họa trường hợp metric mất trong một lần **scrape thành công**. Khi **target bị gỡ khỏi service discovery**, marker thường được ghi **trễ** để tránh đánh dấu nhầm target tạm thời biến mất rồi xuất hiện ngay. Vì vậy không được dựa vào một mốc chờ cố định cho mọi kiểu mất target.

~~~mermaid
sequenceDiagram
    participant E as Exporter
    participant P as Prometheus
    participant Q as PromQL / Grafana
    P->>E: Scrape 10:00:15
    E-->>P: worker_queue_depth = 9
    P->>P: Ghi sample = 9
    Q->>P: Instant query 10:00:20
    P-->>Q: worker_queue_depth = 9
    P->>E: Scrape 10:00:30
    E-->>P: Thành công, thiếu metric worker_queue_depth
    P->>P: Ghi staleness marker cho series đã mất
    Q->>P: Instant query 10:00:40
    P-->>Q: Empty vector (không có series)
    P->>E: Scrape 10:01:00
    E-->>P: worker_queue_depth = 4
    Q->>P: Instant query 10:01:05
    P-->>Q: worker_queue_depth = 4
~~~

### Khi Prometheus không ghi được marker

Nếu Prometheus restart hoặc gặp lỗi trước khi ghi một marker **đang được lên lịch trì hoãn** (chẳng hạn khi target vừa bị gỡ khỏi discovery), marker đó có thể không tồn tại. Khi ấy, PromQL dùng **lookback delta** để quyết định một mẫu đã quá cũ hay chưa. Vì vậy, trong một số tình huống lỗi/restart, chuỗi cũ vẫn có thể được chọn tạm thời dù target không còn.

## 4. Lookback delta: mẫu gần nhất còn được xem là đủ mới?

Khi đánh giá một **instant vector selector** tại thời điểm `T`, PromQL tìm mẫu mới nhất tại hoặc trước `T` trong một khoảng nhìn lùi gọi là **lookback delta**. Mặc định là **5 phút**. Có thể thay đổi bằng cờ Prometheus `--query.lookback-delta` hoặc tham số API `lookback_delta` cho truy vấn riêng.

Tuy nhiên, điều kiện `mẫu còn nằm trong 5 phút` **chưa đủ** nếu đã có **staleness marker** nằm sau mẫu đó. Marker khiến selector không trả về chuỗi. Nếu **không có marker**, mẫu cuối vẫn có thể được sử dụng cho đến khi quá lookback delta.

| Bối cảnh lúc truy vấn `T` | Instant selector trả về gì? |
|---|---|
| Mẫu hợp lệ mới nhất nằm trong lookback, không có stale marker sau nó | Giá trị mẫu đó |
| Mẫu hợp lệ mới nhất ở ngoài lookback | Không có series |
| Có stale marker sau mẫu hợp lệ cuối cùng và trước hoặc tại `T` | Không có series, dù mẫu thường còn rất mới |
| Sau marker có mẫu hợp lệ mới, vẫn trong lookback | Mẫu mới |

Lookback không phải cơ chế điền giá trị vào TSDB. Đây là **quy tắc chọn mẫu ở lúc truy vấn**; Prometheus không ghi thêm các bản sao của giá trị cuối cho từng bước trên đồ thị.

### Instant query khác range query ở điểm nào?

Khi sử dụng Grafana hoặc endpoint `/api/v1/query_range`, một biểu thức dạng instant vector (ví dụ `worker_queue_depth`) được **đánh giá nhiều lần** tại các timestamp `start, start+step, ... end`. Mỗi bước áp dụng cơ chế chọn mẫu và staleness như một instant query độc lập.

Trong khi đó, **range vector selector** như `worker_queue_depth[2m]` trả về **các mẫu lịch sử trong cửa sổ 2 phút**, chứ không hỏi giá trị hiện hành tại một thời điểm. Marker stale **không trở thành mẫu dữ liệu thông thường trong range vector**; các mẫu hợp lệ đã ghi trước marker vẫn nằm trong cửa sổ cho đến khi chúng trôi ra ngoài.

Với chuỗi ví dụ phần 3, tại thời điểm 10:00:45:

~~~promql
# Instant selector: không còn series sau stale marker.
worker_queue_depth{instance="api-1:8080"}

# Cửa sổ 1 phút vẫn chứa hai mẫu lịch sử 7 và 9.
worker_queue_depth{instance="api-1:8080"}[1m]

# Có thể trả về 9 dù instant selector ở trên đã trống.
last_over_time(worker_queue_depth{instance="api-1:8080"}[1m])
~~~

Ở đây, `last_over_time(...[1m])` trả về **mẫu lịch sử gần nhất trong cửa sổ**, **không** chứng minh series vẫn đang được thu thập. Tương tự, `rate(counter[5m])` có thể tiếp tục trả về tốc độ trong một thời gian ngắn sau khi counter ngừng cập nhật, miễn còn đủ mẫu trong cửa sổ để tính. Khi các mẫu cũ lần lượt ra khỏi cửa sổ, biểu thức sẽ không còn trả về kết quả.

**Phân biệt ba khoảng thời gian thường bị nhầm:**

| Tham số | Vai trò |
|---|---|
| `scrape_interval: 15s` | Tần suất lấy mẫu từ target; không phải thời gian stale mặc định |
| `--query.lookback-delta=5m` | Giới hạn tìm mẫu cho instant vector selector (mặc định 5 phút) |
| `[5m]` trong `rate(metric[5m])` | Cửa sổ các mẫu lịch sử phục vụ hàm trên range vector; không tự định nghĩa thời gian phát hiện target chết |
| `step=30s` trong `query_range` | Khoảng cách giữa các lần đánh giá biểu thức để dựng chuỗi điểm trên biểu đồ |
| `for: 2m` trong alerting rule | Thời gian điều kiện phải còn đúng liên tục qua các lần đánh giá để chuyển từ pending sang firing |

Đổi `step` Grafana không sửa chất lượng scrape; đổi lookback delta không chữa một exporter ngừng xuất metric. Chọn lookback quá dài có thể khiến **mẫu cũ bị hiểu nhầm là hiện hành trong các trường hợp không có stale marker**.

## 5. Thiếu dữ liệu, lỗi scrape và giá trị 0: đọc đúng PromQL

Ba truy vấn dưới đây nhìn giống nhau về mặt vận hành nhưng **không thay thế nhau**:

~~~promql
# 1. Target còn được scrape nhưng lần scrape thất bại.
up{job="api"} == 0

# 2. Không tìm thấy BẤT KỲ series up hiện hành nào của job api.
absent(up{job="api"})

# 3. Không có bất kỳ mẫu up nào của job api trong 10 phút.
absent_over_time(up{job="api"}[10m])
~~~

Khi một target vẫn được biết đến nhưng scrape thất bại, Prometheus tạo `up{...}=0`, vì vậy truy vấn 1 có kết quả; truy vấn `absent(up{job="api"})` **không** báo rằng job biến mất do vẫn có series `up`. Ngược lại, khi **tất cả** target của job bị gỡ khỏi discovery và các series `up` cũ không còn được xem là hiện hành, truy vấn 2 có thể trả về giá trị `1`.

Truy vấn 3 có nghĩa là **trong toàn bộ 10 phút vừa qua không còn mẫu `up` nào**, bao gồm cả mẫu `up=0`. Đây là phép kiểm tra không có **lịch sử mẫu** trong cửa sổ, khác với kiểm tra không có **series hiện hành**. Nếu còn dù chỉ một target gửi `up` trong cửa sổ, `absent_over_time` trả về vector rỗng.

### Quan sát một metric biến mất khi target vẫn khỏe

Giả sử dịch vụ `api` phải luôn xuất:

```text
api_build_info{job="api",instance="api-1:8080",version="1.2.3"} 1
```

Bạn muốn xác định target vẫn scrape được nhưng **không xuất metric `api_build_info` trong 2 phút gần đây**:

~~~promql
(up{job="api"} == 1)
unless on (job, instance)
present_over_time(api_build_info{job="api"}[2m])
~~~

`present_over_time(...[2m])` trả về `1` cho mỗi series **có ít nhất một mẫu** trong cửa sổ 2 phút. Toán tử `unless on(job, instance)` giữ lại những target **`up=1`** mà không tìm thấy metric tương ứng theo `job,instance` trong cửa sổ. Kỹ thuật này cho phép kiểm tra từng target mà không cần liệt kê cứng toàn bộ `instance`, nhưng **không thể phát hiện target đã biến mất hẳn khỏi discovery**, vì khi đó không còn `up=1` làm vế trái.

Trong ví dụ, `api_build_info` có nhãn `version` nên cần matching theo đúng nhãn chung `job`, `instance`. Nếu metric có nhãn khác, hãy điều chỉnh `on(...)` cho khớp mô hình nhãn thực tế; không nên so khớp mù toàn bộ nhãn khi chúng có độ chi tiết khác nhau.

### Một bẫy lớn khi tạo alert từ phép so sánh

~~~promql
up{job="api"} == 0
~~~

Phép so sánh **không dùng `bool`** lọc các phần tử không thỏa điều kiện và giữ giá trị gốc của phần tử thỏa; do đó target lỗi vẫn có thể xuất hiện với **giá trị mẫu `0`**, nhưng alerting rule vẫn kích hoạt bởi vì **vector có phần tử**. Đừng cho rằng alert cần giá trị `1` mới firing.

Ngược lại, không nên tùy tiện thay thành `up == bool 0` trong một alerting rule: phép so sánh `bool` có thể trả về cả phần tử `0` cho target khỏe, và **một phần tử có giá trị 0 vẫn là phần tử hiện diện** đối với cơ chế đánh giá alert.

### Phát hiện sự mới cũ bằng timestamp

~~~promql
# Tuổi của sample được instant selector chọn, tính bằng giây.
time() - timestamp(process_resident_memory_bytes{job="api"})
~~~

Biểu thức này giúp quan sát độ tuổi mẫu **còn được selector trả về**. Nếu series đã stale và không còn hiện diện trong instant vector, biểu thức cũng **không có phần tử**; nó không phải một cơ chế tự động đếm số giây kể từ khi mọi series biến mất. Với exporter có timestamp tường minh, `timestamp()` cũng phản ánh timestamp của mẫu được chọn, nên cần đọc kết quả theo cách exporter gắn thời gian.

## 6. Ngoại lệ: exporter tự gắn timestamp cho metric

Thông thường, Prometheus gắn timestamp tương ứng thời điểm scrape. Tuy nhiên, một số exporter gửi mẫu với timestamp tường minh trong exposition, ví dụ:

```text
temperature_celsius{sensor="room-1"} 24.5 1783483200000
```

Giá trị timestamp trong ví dụ là **mili giây Unix**, chỉ để minh họa định dạng. Với `honor_timestamps: true` (mặc định), Prometheus có thể sử dụng timestamp do nguồn cung cấp. Những series kiểu này có **quy tắc staleness đặc biệt**: theo cấu hình mặc định, khi metric ngừng được xuất, mẫu cuối có thể tiếp tục được chọn cho tới khi vượt thời gian lookback (mặc định 5 phút), thay vì có marker được ghi ngay như trường hợp thông thường.

Tham số `track_timestamps_staleness` trong `scrape_config` thay đổi hành vi đó:

~~~yaml
scrape_configs:
  - job_name: sensor-exporter
    scrape_interval: 15s
    static_configs:
      - targets: ["sensor-exporter:9100"]
    honor_timestamps: true
    track_timestamps_staleness: true
~~~

Khi `track_timestamps_staleness: true`, Prometheus **theo dõi sự biến mất của metric có timestamp tường minh** và ghi marker khi metric không còn trong scrape hoặc target không hoạt động. Mặc định tham số này là `false`. Đây là lựa chọn cần cân nhắc cùng cách exporter tạo dữ liệu, nguy cơ mẫu đến muộn và đặc tính hệ thống nhận dữ liệu, thay vì bật/tắt tùy ý để làm đường Grafana trông liền mạch.

Khi chẩn đoán, kiểm tra đồng thời `honor_timestamps`, `track_timestamps_staleness`, mẫu có timestamp tường minh hay không, nhịp scrape và timestamp thực tế. Một series có thể trông như “đứng yên” vì nguồn tiếp tục gửi timestamp cũ, hoặc vì instant selector chưa hết lookback; hai trường hợp đó cần điều tra khác nhau.

## 7. Thiết kế alert theo nguyên nhân mất dữ liệu

Sau đây là ví dụ độc lập về **ba dạng lỗi**, phù hợp cho môi trường thử nghiệm có job `api`:

~~~yaml
groups:
  - name: api-data-freshness
    interval: 30s
    rules:
      - alert: ApiScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Target API scrape thất bại liên tục"

      - alert: ApiJobMissing
        expr: absent(up{job="api"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Không còn target API hiện hành trong Prometheus"

      - alert: ApiBuildInfoMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          present_over_time(api_build_info{job="api"}[2m])
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Target scrape được nhưng thiếu api_build_info"
~~~

Các alert có phạm vi khác nhau:

1. `ApiScrapeFailed`: phát hiện **từng target còn nằm trong danh sách scrape nhưng scrape lỗi**.
2. `ApiJobMissing`: phát hiện **không còn bất kỳ series `up` hiện hành nào của toàn job** sau khi Prometheus nhận diện staleness.
3. `ApiBuildInfoMissing`: phát hiện **một target vẫn khỏe nhưng thiếu metric bắt buộc đủ lâu**.

Chúng không thay thế một nguồn dữ liệu về **số replica phải tồn tại**. Nếu cần biết job lẽ ra có ba replica nhưng chỉ còn hai, hãy so số target thực tế với kỳ vọng từ Kubernetes, inventory hoặc nguồn kiểm soát có độ tin cậy; chỉ dựa vào `absent(up{job="api"})` sẽ không phát hiện tình huống còn một vài replica.

Nếu một alert dựa trên metric biến mất, biểu thức có thể không còn phần tử khi series stale, khiến alert chuyển từ *pending* về không active hoặc từ *firing* về resolved (tùy cấu hình). Điều này **không nhất thiết có nghĩa hệ thống đã phục hồi**. Khi cần tránh alert kết thúc chỉ vì mất dữ liệu, hãy thiết kế **alert riêng cho missing/scrape failure**. Prometheus cũng hỗ trợ `keep_firing_for` để giữ trạng thái firing thêm một khoảng thời gian sau khi điều kiện không còn khớp, nhưng tính năng đó không thay thế việc quan sát nguồn dữ liệu.

Để kiểm tra cú pháp và tính hợp lệ của file rules trong môi trường có Prometheus, có thể dùng `promtool check rules <duong-dan-rule.yml>`. Việc rule hợp lệ **không** chứng minh target/metric giả định tồn tại hoặc alert đã gửi được notification.

## 8. Ảnh hưởng tới recording rules và dashboard Grafana

Một **recording rule** tính trước kết quả PromQL và ghi chúng như series mới:

~~~yaml
groups:
  - name: api-recording
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="api"}[5m]))
~~~

Nếu counter `http_requests_total` ngừng cập nhật, query `rate(...[5m])` **có thể vẫn tính được từ các mẫu lịch sử còn trong 5 phút**. Sau khi không còn đủ mẫu, biểu thức không trả về series đó; kết quả recording rule có thể được đánh dấu stale. Cần xác định rõ bạn đang thấy **dữ liệu raw đang được scrape** hay **dữ liệu tổng hợp còn hiệu lực nhờ cửa sổ lịch sử**.

Trong Grafana:

- Panel sử dụng `metric` (instant selector tại mỗi bước) có thể bị đứt đường khi Prometheus coi series stale.
- Panel sử dụng `last_over_time(metric[10m])` có thể tiếp tục hiển thị **giá trị cũ**, ngay cả khi metric hiện không còn tồn tại.
- Panel sử dụng `rate(metric[5m])` có thể giảm số lượng điểm trả về sau khi các mẫu lịch sử rời cửa sổ.
- Tùy chọn nối các điểm rỗng hoặc hiển thị `null` thành `0` tại phía dashboard **chỉ đổi cách trình bày**, không làm exporter hoạt động lại và có thể che giấu gián đoạn thu thập.
- Nhãn động như `pod`, `instance`, `container` có thể khiến chuỗi cũ biến mất và chuỗi mới xuất hiện. Nên kiểm tra bộ lọc nhãn, cách group và vòng đời deployment trước khi kết luận metrics bị hỏng.

Nếu một panel “No data”, bắt đầu từ truy vấn đúng PromQL và đúng time range trong Prometheus. Sau đó kiểm tra data source, biến dashboard, step/resolution và tùy chọn hiển thị trong Grafana. Không nên tự động tăng lookback delta để lấp khoảng trống vì có nguy cơ hiển thị số liệu quá cũ như hiện hành.

## 9. Quy trình chẩn đoán thực tế

| Hiện tượng | Truy vấn / nơi kiểm tra | Nguyên nhân cần xác minh |
|---|---|---|
| Target vẫn có trong **Status → Targets** nhưng bị Down | `up{job="api"} == 0`; scrape logs, endpoint, network, TLS, timeout | Scrape thất bại; series ứng dụng cũ có thể stale |
| Mọi target của job biến mất | `absent(up{job="api"})`; Service Discovery, `relabel_configs` | Target đã bị gỡ/lọc; marker có thể được ghi trễ |
| Target Up nhưng một metric trống | `up{job="api"} == 1`; xem `/metrics`, `metric_relabel_configs` | Metric bị bỏ khỏi exporter hoặc bị lọc trước khi ingest |
| Instant query trống nhưng `last_over_time(metric[5m])` có giá trị | Đối chiếu hai biểu thức tại cùng thời điểm | Series có thể đã stale nhưng mẫu cũ vẫn còn trong cửa sổ |
| Tỷ lệ lỗi ngừng báo dù ứng dụng chưa khỏe | Trang **Status → Rules / Alerts**, metric gốc và `up` | Alert biểu thức hết mẫu, không phải bằng chứng phục hồi |
| Đường biểu đồ bị “đóng băng” một đoạn | Đối chiếu timestamp metric, lookback, cấu hình exporter | Thiếu marker, mẫu có timestamp tường minh hoặc cấu hình nối `null` |
| Dữ liệu nhân đôi sau deploy | Danh sách nhãn `pod`, `instance`, target discovery, số series | Cả series cũ và mới tạm thời được chọn; thay nhãn làm đổi danh tính |
| Sau restart, series cũ xuất hiện tạm thời | Tình trạng restart, target vừa bị gỡ và query lookback | Delayed marker bị mất, rơi về lookback fallback |

### Khi nào cần thay đổi cấu hình?

- Nếu **scrape hỏng**, sửa endpoint, service discovery, xác thực, mạng hoặc khoảng scrape/timeout phù hợp.
- Nếu **metric không còn được xuất**, sửa instrumentation, vòng đời exporter hoặc cấu hình `metric_relabel_configs`.
- Nếu **target bị gỡ ngoài ý muốn**, kiểm tra discovery và target relabeling.
- Nếu **dashboard làm mất/ẩn gap**, sửa query và cài đặt panel để thể hiện rõ **không có dữ liệu**.
- Nếu **alert tự resolved khi metric mất**, bổ sung rule giám sát chất lượng thu thập hoặc sự vắng mặt của metric.

## 10. Thực hành kiểm chứng staleness từng bước

Giả sử có một exporter thử nghiệm phục vụ `/metrics` và Prometheus scrape mỗi 15 giây. Cấu hình minh họa:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: demo-staleness
    static_configs:
      - targets: ["demo-exporter:8080"]
~~~

Exporter có hai metric: `demo_requests_total` và `demo_queue_depth`. Tên host và metric chỉ dành cho môi trường thử nghiệm; hãy bảo đảm exporter thực sự cung cấp chúng trước khi chạy các query.

1. **Đo trạng thái bình thường.** Giữ endpoint phản hồi HTTP 200 cùng hai metric; trong Prometheus chạy `up{job="demo-staleness"}` và `demo_queue_depth{job="demo-staleness"}`. Xác nhận cả hai có kết quả.
2. **Bỏ một metric nhưng giữ scrape thành công.** Thay phản hồi `/metrics` để bỏ `demo_queue_depth`, vẫn giữ `demo_requests_total`. Chờ lần scrape kế tiếp; `up` dự kiến tiếp tục bằng `1`, trong khi instant selector `demo_queue_depth` không còn phần tử sau khi series được đánh dấu stale.
3. **So sánh hai kiểu truy vấn.** Trước khi mẫu cũ trôi ra ngoài cửa sổ, so `demo_queue_depth` với `last_over_time(demo_queue_depth[5m])`. Truy vấn thứ hai vẫn có thể lấy được mẫu hợp lệ đã ghi trước khi metric biến mất.
4. **Làm lỗi scrape.** Khiến endpoint timeout hoặc trả phản hồi lỗi; kiểm tra `up{job="demo-staleness"} == 0` với target vẫn được Prometheus biết đến. Chú ý: `up=0` là trạng thái thu thập, không phải giá trị của `demo_queue_depth`.
5. **Gỡ target khỏi danh sách scrape.** Trong môi trường thử nghiệm riêng, loại target khỏi cấu hình hoặc discovery và tải lại cấu hình hợp lệ. Theo dõi trang Targets, `up` và `absent(up{job="demo-staleness"})`. Nhận xét sự khác biệt giữa **target scrape lỗi** và **target không còn được khám phá**; không giả định marker được ghi lập tức.
6. **Khôi phục và đối chiếu.** Đưa target cùng metric trở lại. Xác nhận instant query có mẫu mới, đồng thời mẫu lịch sử vẫn truy vấn được trong phạm vi retention.

Nếu công cụ thử nghiệm hỗ trợ, hãy so kết quả `/api/v1/query` tại một thời điểm cụ thể với `/api/v1/query_range` trên cùng khoảng thời gian. Với `query_range`, thay `step` rồi kiểm tra: **số điểm đánh giá trên đồ thị** có thể thay đổi, nhưng **những mẫu được exporter thật sự xuất** không thay đổi vì thao tác này.

### Câu hỏi tự kiểm tra

1. **Vì sao một giá trị vừa scrape cách đây 15 giây vẫn không xuất hiện trong instant query?** Vì đã có stale marker mới hơn mẫu đó.
2. **Vì sao `last_over_time(metric[5m])` trả về dữ liệu khi `metric` trống?** Vì range selector vẫn có thể đọc các mẫu lịch sử trong cửa sổ, trong khi instant selector loại chuỗi stale.
3. **`up == 0` có phát hiện pod đã bị xóa khỏi discovery không?** Không bảo đảm: pod bị gỡ có thể khiến `up` cũ trở thành stale và biến mất mà không có mẫu `up=0` mới.
4. **Staleness marker có xóa toàn bộ mẫu cũ khỏi TSDB không?** Không; nó đánh dấu ranh giới về hiệu lực khi truy vấn.
5. **Có nên thay metric thiếu bằng số 0 trên dashboard không?** Không mặc định: `0` là một giá trị có nghĩa, còn “không có dữ liệu” là trạng thái quan sát khác.
6. **Khi exporter gửi timestamp tường minh, staleness có luôn như metric thông thường không?** Không; cần xem `honor_timestamps` và `track_timestamps_staleness`.

## 11. Tài liệu tham khảo

- [Prometheus – Querying basics: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): lựa chọn sample, lookback delta, chuỗi stale.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_config`, `honor_timestamps`, `track_timestamps_staleness`.
- [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `present_over_time`, `last_over_time`, `timestamp`.
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for` và ý nghĩa kết quả biểu thức trong rule.

Khi chuỗi ngừng cập nhật, hãy bắt đầu từ **nguồn dữ liệu có còn gửi sample hay không**, rồi xem **Prometheus có ghi marker hay không**, cuối cùng mới quyết định **loại truy vấn nào đang hiển thị dữ liệu lịch sử hoặc dữ liệu hiện hành**. Ba câu hỏi này giúp phân biệt lỗi của exporter, target discovery, TSDB/PromQL và dashboard, tránh diễn giải “không có số liệu” thành “giá trị bằng 0”.
