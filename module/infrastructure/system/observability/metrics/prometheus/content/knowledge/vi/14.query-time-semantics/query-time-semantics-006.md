# Dấu hiệu dữ liệu không còn hiện hành khi đích mất hoặc ngừng xuất metric

## 1. Vấn đề: thấy một đường biểu đồ không có nghĩa dữ liệu còn mới

Trong chương **Thời gian truy vấn** của module **OBSERVABILITY_METRICS_PROMETHEUS**, một sự cố dễ làm người vận hành hiểu nhầm là một exporter đã ngừng xuất metric hoặc target bị loại khỏi service discovery, nhưng Grafana vẫn còn thấy đường dữ liệu cũ trong khoảng thời gian đã chọn. Ngược lại, sau một lần scrape lỗi, truy vấn tức thời có thể đột ngột trả **No data** cho metric nghiệp vụ dù dữ liệu trước đó vẫn nằm trong TSDB.

Trong Prometheus cần phân biệt ít nhất bốn sự kiện:

1. **Scrape thất bại**: target vẫn được quản lý nhưng endpoint không trả scrape hợp lệ, Prometheus tạo `up=0`.
2. **Metric bị lược khỏi scrape thành công**: exporter vẫn trả HTTP/metrics hợp lệ, `up=1` nhưng một series nghiệp vụ trước đây không còn được xuất.
3. **Target biến mất khỏi discovery hoặc bị relabeling loại**: Prometheus ngừng quản lý target; sau khi thông tin staleness được xử lý, series `up` của target đó cũng không còn hiện hành.
4. **Không có sample mới hoặc explicit timestamp bất thường**: truy vấn phải dựa vào quy tắc lookback, timestamp và cách staleness được theo dõi, không chỉ dựa vào trạng thái HTTP.

**Thông điệp trọng tâm:** Prometheus lưu **lịch sử mẫu** và cung cấp **giá trị hiện hành tại thời điểm truy vấn** theo hai cơ chế khác nhau. Một series còn truy vấn được trong **range vector** chưa chắc xuất hiện trong **instant vector**. Một giá trị 0 cũng không tương đương với sự vắng mặt.

Sau bài này, bạn có thể:

- Giải thích **evaluation timestamp**, **lookback delta**, **stale marker** và quan hệ của chúng với instant/range queries.
- Nhận diện khác biệt giữa `up=0`, `up` vắng mặt, metric nghiệp vụ vắng mặt và sample đã cũ.
- Sử dụng `timestamp()`, `time()`, `absent()`, `absent_over_time()`, `present_over_time()`, `last_over_time()`, `count_over_time()` và `offset` đúng ngữ nghĩa.
- Triển khai lab Docker Compose tái hiện lần lượt: scrape bình thường, chỉ metric bị bỏ, HTTP 503 và gỡ target khỏi file SD.
- Thiết kế alerting rules theo nguồn inventory kỳ vọng, phân biệt mất telemetry với giá trị 0, và đọc đồ thị Grafana không bị lịch sử đánh lừa.

## 2. Các loại dữ liệu và thời điểm trong PromQL

Prometheus tổ chức dữ liệu thành các **time series** theo metric name và bộ nhãn; mỗi mẫu có timestamp và giá trị. Với PromQL, cần hiểu hai kiểu lựa chọn thường dùng:

| Kiểu lựa chọn | Ví dụ | Nó lấy gì? |
| --- | --- | --- |
| **Instant vector selector** | `demo_processed_total{job="demo"}` | Giá trị phù hợp được chọn **tại một thời điểm đánh giá**, dựa trên sample gần nhất và quy tắc lookback/staleness |
| **Range vector selector** | `demo_processed_total{job="demo"}[5m]` | Các mẫu thực nằm trong **cửa sổ 5 phút** kết thúc ở thời điểm đánh giá |

Hai kiểu này dẫn tới kết quả khác nhau khi metric không còn được xuất. Ví dụ, nếu một counter từng có mẫu cách đây 45 giây rồi đã được đánh dấu stale, một instant selector ở thời điểm hiện tại có thể **trả vector rỗng**, trong khi `count_over_time(metric[5m])` vẫn thấy các mẫu đã được thu trước đó.

### Instant query so với range query HTTP API

- `/api/v1/query` đánh giá một biểu thức tại **một thời điểm** (mặc định là thời điểm server xử lý nếu không truyền `time`).
- `/api/v1/query_range` đánh giá biểu thức tại nhiều timestamp cách đều bởi `step` trong khoảng `start` đến `end`.
- **Range query API không có nghĩa mọi selector bên trong là range vector**. Mỗi điểm trên đồ thị là một lần đánh giá PromQL độc lập tại timestamp tương ứng.
- `step=30s` chỉ là khoảng cách giữa các lần **đánh giá query**; nó **không tạo thêm scrape samples** và không thay `scrape_interval`.

Ví dụ, nếu datasource Grafana vẽ query:

```promql
up{job="checkout"}
```

trong 6 giờ, nó không hỏi Prometheus “up hiện tại rồi nhân rộng 6 giờ”. Nó hỏi giá trị `up` ở nhiều điểm thời gian trong 6 giờ. Do đó đồ thị có thể cho thấy các đoạn lịch sử `up=1` mặc dù target **hiện tại đã bị gỡ**.

### Ba mốc thời gian thường bị trộn

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Scrape time** | Thời điểm một mẫu được lấy/ghi, khi exporter không gửi explicit timestamp | 10:00:15 |
| **Evaluation time** | Thời điểm PromQL tính một kết quả | 10:00:22 |
| **Dashboard visible range** | Khoảng thời gian và độ phân giải mà Grafana yêu cầu | 09:00–10:00, step 30s |

Muốn biết một dòng biểu đồ có đang mô tả **hiện trạng**, đừng chỉ nhìn trục Y. Hãy xem **thời điểm mẫu mới nhất**, trạng thái target và kết quả instant query tại thời điểm hiện tại.

## 3. Mô hình vòng đời của một target và các series nó xuất

```mermaid
flowchart TD
    A["Inventory / service discovery"] --> B{"Target được giữ<br/>sau relabel?"}
    B -->|Không| C["Không có active target<br/>không scrape"]
    B -->|Có| D["Active target"]
    D --> E{"Scrape thành công?"}
    E -->|Không| F["up = 0<br/>các metric cũ có thể stale"]
    E -->|Có| G["up = 1"]
    G --> H{"Exporter còn phát metric M?"}
    H -->|Có| I["Series M có sample mới"]
    H -->|Không| J["Series M cũ được đánh dấu stale<br/>theo quy tắc Prometheus"]
    C --> K["Target/series cũ được xử lý staleness<br/>có thể có độ trễ khi target bị gỡ"]
    F --> L["Instant query và range query<br/>có thể có kết quả khác nhau"]
    I --> L
    J --> L
    K --> L
```

Điểm quan trọng nhất là **`up` thuộc lớp scrape**, còn metrics như `http_requests_total`, `jvm_memory_used_bytes`, `node_cpu_seconds_total` thuộc lớp exporter/ứng dụng. Khi target scrape thành công nhưng bỏ metric M, trạng thái `up=1` không thay đổi chỉ vì M thiếu.

### Bốn câu hỏi cho mỗi sự cố

1. **Target có trong inventory kỳ vọng không?** Nếu không, việc biến mất có thể hợp lệ do scale down.
2. **Target có được discovery và giữ sau target relabeling không?** Nếu không, sẽ không có `up=0` mới cho target đã bị loại.
3. **Nếu active, scrape thành công không?** Xem `up`, `health` và `lastError`.
4. **Nếu `up=1`, metric mong đợi có còn xuất và được ingest không?** So raw `/metrics`, `metric_relabel_configs` và PromQL.

Không sửa TSDB retention hoặc tăng `scrape_timeout` khi chưa biết sự cố nằm ở tầng nào.

## 4. Lookback delta: vì sao PromQL có thể lấy sample cũ?

Một instant vector selector không bắt buộc phải tìm thấy **mẫu đúng bằng timestamp đánh giá**. Scrapes của nhiều targets không thể trùng nhau tuyệt đối; để có một giá trị cho mỗi series tại thời điểm đánh giá, Prometheus thường tìm **mẫu gần nhất ở hoặc trước thời điểm đó** và phải nằm trong **khoảng lookback**.

Mặc định, khoảng lookback thường là **5 phút**; server có thể điều chỉnh bằng `--query.lookback-delta` và một số HTTP API hỗ trợ tham số `lookback_delta` cho từng query. Khi truy vấn dữ liệu lịch sử/downsampled, cơ chế lưu trữ hoặc remote backend cũng có thể áp dụng semantics riêng cần kiểm chứng.

Ví dụ không có stale marker:

```text
scrape_interval = 15s, lookback_delta = 5m

10:00:00  metric M = 40
10:00:15  metric M = 42
10:00:30  metric M = 44
10:00:37  instant query M
          -> có thể chọn sample M=44 tại 10:00:30
```

Đây **không** phải interpolation tuyến tính giữa các mẫu. Với một metric Gauge, Prometheus không tự tính “giữa 44 và 46 phải là 45”. Giá trị được chọn là mẫu gần nhất đủ điều kiện.

### Chỗ dễ nhầm: lookback không bảo đảm dữ liệu được giữ “còn hiện hành” đủ 5 phút

Nếu một stale marker đã được ghi sau mẫu 44, instant selector sẽ **không** quay lại lấy mẫu 44 trước stale marker chỉ vì nó vẫn trong 5 phút. **Staleness cắt đứt tính hiện hành** của chuỗi; lookback là giới hạn cho việc chọn mẫu khi chưa gặp sự kiện stale phù hợp.

```text
10:00:30  M=44
10:00:45  M được đánh dấu stale
10:00:50  instant query M -> không có M

10:00:50  last_over_time(M[5m]) -> vẫn có thể thấy 44
```

Do đó, tăng `--query.lookback-delta` không phải giải pháp đúng cho một metric đã bị staleness đánh dấu hoặc một exporter đã thôi phát dữ liệu. Nó còn có thể khiến dữ liệu cũ không có marker bị coi là hiện hành lâu hơn dự tính.

## 5. Staleness marker là gì?

**Staleness** là cách Prometheus biểu thị rằng một series từng hiện diện nhưng **không còn là tín hiệu hiện hành**. Với kiểu scrape thông thường không gắn explicit timestamp, Prometheus ghi một marker đặc biệt trong TSDB khi nhận biết series không còn được xuất hoặc target không còn khả dụng theo cơ chế quản lý của nó.

Marker staleness thường được mô tả là một **giá trị NaN đặc biệt** ở tầng lưu trữ, **không phải** một mẫu Gauge nghiệp vụ có giá trị NaN được hiển thị như dữ liệu bình thường. Các instant vector selectors không trả về series từ trước marker đó tại thời điểm đánh giá sau marker nếu không có mẫu mới hơn. Các range vector functions xử lý dữ liệu mẫu thông thường trong cửa sổ và bỏ qua marker staleness theo semantics tương ứng.

### Một timeline minh họa

```text
Metric M, không có timestamp do exporter tự chỉ định

10:00:00  M=11
10:00:15  M=13
10:00:30  M=14
10:00:45  [stale marker]
10:01:00  [không có M mới]
10:01:15  [không có M mới]

Instant selector M tại 10:00:40 -> M=14 (trước marker)
Instant selector M tại 10:01:00 -> không có M
Range selector M[2m] tại 10:01:00 -> còn mẫu 11,13,14 trong range
```

Timeline chỉ minh họa điều kiện, **không** nói Prometheus luôn ghi marker đúng một thời điểm cho mọi nguyên nhân. Trường hợp target biến mất khỏi service discovery thường có hành vi đánh dấu stale **trễ hơn** so với một lần scrape có kết quả thất bại hoặc thiếu metric.

### Những ngoại lệ cần biết

- Nếu Prometheus **khởi động lại giữa lúc đang chờ ghi delayed staleness markers** cho target bị remove, nó có thể không ghi những marker đã lên lịch; lúc ấy logic lookback giúp tránh dùng dữ liệu cũ vô thời hạn.
- Một số đường ingest hoặc exporter **đặt explicit timestamps** có semantics staleness khác. Tùy cấu hình `honor_timestamps` và `track_timestamps_staleness`, Prometheus có thể không đánh stale theo đúng cách của mẫu scrape mặc định.
- Remote storage, downsampling và hệ thống query tập trung có thể hiển thị sự vắng mặt khác nhau; phải xác nhận Prometheus/query engine thực tế.
- Stale marker **không đồng nghĩa dữ liệu lịch sử bị xóa**. TSDB vẫn giữ các mẫu trước đó đến khi hết retention và các quy tắc lưu trữ áp dụng.

Không dùng “đợi chính xác 5 phút” như một runbook chung cho mọi nguồn metrics.

## 6. Scrape thất bại: `up=0` nhưng metric ứng dụng không còn giá trị hiện hành

Giả sử `demo-exporter:8000` vẫn là target active, nhưng tại lần scrape tiếp theo nó trả HTTP 503 hoặc timeout.

```text
10:00:00   scrape OK     up=1, demo_processed_total=100
10:00:15   scrape OK     up=1, demo_processed_total=110
10:00:30   scrape FAIL   up=0, metric nghiệp vụ không nhận mẫu mới
10:00:45   scrape FAIL   up=0, metric nghiệp vụ không nhận mẫu mới
```

Với scrape thông thường, Prometheus đánh dấu những metric nghiệp vụ trước đó không còn hiện hành khi scrape thất bại, nhưng `up` là series nội bộ vẫn có mẫu mới với giá trị **0** cho target đang active.

Kiểm tra:

```promql
# Có một series up với giá trị 0 khi target active nhưng scrape lỗi.
up{job="demo-time"}
```

```promql
# Chỉ giữ series đang DOWN.
up{job="demo-time"} == 0
```

```promql
# Metric nghiệp vụ: có thể trả vector rỗng sau stale marker.
demo_processed_total{job="demo-time"}
```

```promql
# Mẫu lịch sử vẫn còn trong cửa sổ, nếu chưa hết 2 phút.
count_over_time(demo_processed_total{job="demo-time"}[2m])
```

**Kết luận:** `up=0` là tín hiệu **scrape failure**, không phải số mẫu nghiệp vụ bằng 0. Và việc `count_over_time` còn thấy mẫu cũ không chứng minh exporter hiện tại đang hoạt động.

Nếu `up{job="demo-time"} == 0` trả vector rỗng, có thể target đang UP **hoặc** hoàn toàn không còn `up` hiện hành. Hỏi raw `up` và kiểm tra Targets/discovery trước khi kết luận.

## 7. Scrape thành công nhưng exporter ngừng phát một metric

Đây là tình huống nguy hiểm hơn vì health check đơn giản thường không phát hiện.

```text
10:00:00  /metrics có demo_processed_total=100 và demo_active_jobs=3
10:00:15  /metrics có demo_processed_total=110 và demo_active_jobs=4
10:00:30  /metrics CHỈ có demo_active_jobs=5
           scrape OK, up=1
           demo_processed_total bị coi là stale
10:00:45  /metrics CHỈ có demo_active_jobs=4
           scrape OK, up=1
```

Tại 10:00:40:

```promql
up{job="demo-time"}
```

có thể trả **1** vì scrape thành công, trong khi:

```promql
demo_processed_total{job="demo-time"}
```

trả vector rỗng do series này không được exporter xuất trong lần scrape thành công mới nhất.

**Những nguyên nhân thực tế:**

- Một thư viện chỉ tạo series sau sự kiện đầu tiên, rồi series không còn được phát khi đối tượng con bị xóa.
- Application nâng version và đổi tên metric/label, hoặc giảm mức instrumentation.
- Recording/alerting rule downstream phụ thuộc vào metric cũ.
- `metric_relabel_configs` được sửa, loại metric trước TSDB; trong trường hợp này exporter có thể vẫn trả nó ở `/metrics`.
- Exporter trả response thành công nhưng logic bên trong bỏ qua một metric family do lỗi/timeout nội bộ.

**Không** lấy `up=1` để khẳng định metric nghiệp vụ đã đầy đủ. Cần thêm một **metric presence contract** cho các họ metric bắt buộc, ví dụ `jvm_memory_used_bytes` của một ứng dụng Java hoặc request/error counter đã được instrument đúng.

### Metric không có series vì chưa từng được khởi tạo

Nếu exporter chưa bao giờ phát `demo_processed_total{result="failure"}`, Prometheus không có sample lịch sử cho series đó để “đánh dấu stale”. Với Counter gắn nhãn sự kiện, việc không có series lỗi có thể đơn giản là chưa có sự kiện lỗi.

Khi thiết kế SLO, hãy khởi tạo các tổ hợp label quan trọng nếu thư viện cho phép, hoặc viết biểu thức đánh giá sự vắng mặt theo **schema và phạm vi** đã thống nhất. Không mặc định vector rỗng luôn có nghĩa 0 lỗi.

## 8. Target rời discovery: vì sao `up` không tự trở thành 0?

Khi một target được xóa khỏi `static_configs`, file SD, Kubernetes endpoints hoặc bị `relabel_configs` loại, Prometheus **không còn lịch scrape** cho nó. Vì thế, nó không liên tục tạo `up=0` như khi target active nhưng endpoint thất bại.

```text
10:00:00  target active, scrape OK -> up=1
10:00:15  target active, scrape OK -> up=1
10:00:22  target bị gỡ khỏi discovery
10:00:30  target không được scrape tiếp
...       stale marker cho series target cũ được xử lý sau một khoảng trễ
...       instant up không còn series target cũ
```

Prometheus có thể trì hoãn việc đánh dấu stale đối với target bị remove nhằm xử lý khả năng target xuất hiện lại nhanh trong một vòng discovery/scrape tiếp theo. Khoảng trễ phụ thuộc lịch scrape và điều kiện vận hành; mô tả thường gặp là xấp xỉ **hai scrape intervals**, nhưng đây không phải SLA thời gian chính xác. Khi marker chưa xuất hiện, instant query có thể **tạm thời còn chọn mẫu `up=1` cũ** nếu nó ở trong lookback.

Sau khi staleness được áp dụng:

```promql
up{job="demo-time"}
```

**không còn series** cho target đã bị gỡ. Điều này khác hoàn toàn:

```promql
up{job="demo-time"} == 0
```

vốn chỉ chọn các series `up` hiện diện có giá trị bằng 0.

### Tác động của rollout/autoscaling

Trong Kubernetes, Pod A biến mất và Pod B xuất hiện với IP/instance mới. Có thể thấy trong đồ thị:

- Các series của Pod A kết thúc.
- Series của Pod B bắt đầu theo labels mới.
- Trong thời gian rollout, cả hai Pods có thể cùng được scrape một lúc.
- Một dashboard lọc `instance="pod-A:port"` sẽ báo No data sau khi Pod A bị xóa, dù service còn hoạt động qua Pod B.

Muốn giám sát **dịch vụ**, cần aggregate qua nhãn ổn định và đồng thời kiểm tra **expected replicas**. Muốn giám sát **từng Pod**, phải dùng labels định danh Pod phù hợp và xem quá trình thay thế là một sự kiện vòng đời.

## 9. Ma trận chẩn đoán: năm trạng thái có kết quả PromQL khác nhau

| Tình huống | Target active? | `up` instant | Metric nghiệp vụ instant | Range query trên metric cũ | Ưu tiên kiểm tra |
| --- | --- | --- | --- | --- | --- |
| Scrape bình thường, metric còn | Có | 1 | Có | Có | Semantics/đơn vị/nội dung |
| Scrape lỗi HTTP/DNS/timeout | Có | 0 sau scrape lỗi | Có thể không còn sau stale | Có thể còn mẫu cũ | `lastError`, exporter, mạng |
| Scrape OK nhưng bỏ metric M | Có | 1 | M có thể stale/biến mất | Có thể còn mẫu M cũ | Exposition và metric relabel |
| Target bị gỡ/drop | Không | Cuối cùng không còn series | Cuối cùng không còn series | Có thể còn lịch sử | Inventory, SD, target relabel |
| Query selector sai labels | Có thể có | Có thể vẫn 1 nếu hỏi raw | Vector rỗng dù metric thật còn | Phụ thuộc selector | Bỏ bộ lọc, so nhãn thô |

Đừng diễn giải các cột theo nghĩa mọi trạng thái chuyển đổi **ngay lập tức**. Staleness, scrape interval, rule evaluation, query step và explicit timestamp có thể tạo giai đoạn chuyển tiếp. Ma trận mô tả hành vi tiêu biểu sau khi pipeline đã quan sát và xử lý thay đổi.

### Ba câu lệnh đầu tiên trong một incident

```promql
# 1. Target vẫn active và scrape được không?
up{job="demo-time"}
```

```promql
# 2. Metric nghiệp vụ có series hiện hành không?
demo_processed_total{job="demo-time"}
```

```promql
# 3. Metric từng có mẫu trong 5 phút qua không?
count_over_time(demo_processed_total{job="demo-time"}[5m])
```

Nếu câu 2 rỗng nhưng câu 3 còn kết quả, đó là bằng chứng **đã có mẫu lịch sử trong cửa sổ nhưng hiện tại không chọn được**. Nó chưa đủ để xác định nguyên nhân; cần so `up`, target discovery, exposition, metric relabeling và timestamps.

## 10. `timestamp()` và `time()`: đo độ tuổi mẫu hiện hành

PromQL cung cấp:

- `timestamp(v)`: trả timestamp Unix (giây) của mẫu được **instant vector selector** lựa chọn.
- `time()`: trả timestamp Unix (giây) của **thời điểm đánh giá query**, không nhất thiết bằng thời gian thực lúc bạn nhìn màn hình khi đang xem historical query.

Nếu một series hiện hành chưa stale, ta có thể tính:

```promql
time() - timestamp(
  demo_processed_total{job="demo-time"}
)
```

Kết quả tính bằng **giây**, ví dụ 7.5 nghĩa là mẫu được chọn được ghi khoảng 7,5 giây trước evaluation time. Trong scrape thông thường không explicit timestamp, con số này thường dao động theo lịch scrape, query step và độ trễ ingestion.

### Đừng dùng độ tuổi này một cách sai ngữ nghĩa

1. Khi metric đã stale hoặc bị loại khỏi instant selection, `timestamp(metric)` cũng trả **vector rỗng**. Không có series để trả “age=9999”. Muốn cảnh báo mất hoàn toàn metric, kết hợp kiểm tra **presence/absence**.
2. Trong **range query**, `time()` là timestamp của **từng điểm đánh giá**, không phải “giây hiện tại của trình duyệt”.
3. Nếu exporter gửi **explicit timestamps** và Prometheus tôn trọng chúng, age có thể lớn dù scrape vừa thành công; xem nguồn timestamp.
4. Khi query dùng `offset` hoặc `@`, timestamp của sample được chọn và evaluation timestamp được tham chiếu khác nhau; cần hiểu độ lệch có chủ đích trước khi coi là dữ liệu stale.
5. Nếu bạn viết `timestamp(last_over_time(metric[1h]))`, timestamp trả ra thường là timestamp của **kết quả hàm được đánh giá tại thời điểm hiện tại**, **không** phải timestamp gốc của sample cũ. Nó không phải cách tin cậy để tính “thời điểm mẫu cuối cùng trong cửa sổ”. Các hàm chuyên biệt như `ts_of_last_over_time` có thể bị ràng buộc bởi feature flag; không giả định luôn được bật.

### Alert độ tuổi mẫu trên series **còn được chọn**

Ví dụ điều tra (ngưỡng 90 giây là **minh họa**, không phải SLO cố định):

```promql
(time() - timestamp(
  demo_processed_total{job="demo-time"}
)) > 90
```

Với scrape bình thường mỗi 15 giây, age > 90s rất đáng xem xét, nhưng khi stale marker đã khiến series biến mất, expression này **không phát hiện** được. Muốn alert đầy đủ, thiết kế **age cho series đang hiện diện** và **absence cho series bắt buộc** như hai quy tắc khác nhau.

## 11. Range vector functions có thể đọc dữ liệu cũ sau staleness

Khi quan sát sự gián đoạn, những hàm sau hữu ích:

| Hàm | Trả về gì? | Không chứng minh |
| --- | --- | --- |
| `count_over_time(M[5m])` | Số samples của từng series trong cửa sổ | M vẫn được exporter xuất hiện tại thời điểm hiện tại |
| `last_over_time(M[5m])` | Giá trị mẫu cuối trong cửa sổ | Giá trị ấy còn hiện hành |
| `present_over_time(M[5m])` | 1 cho mỗi series có ít nhất một sample trong cửa sổ | Target đang UP |
| `max_over_time(M[5m])` | Giá trị lớn nhất của float samples trong cửa sổ | Có sample mới trong scrape gần nhất |
| `rate(C[5m])` | Tốc độ trung bình từ Counter samples đủ điều kiện trong cửa sổ | Counter đang tiếp tục được cập nhật ở hiện tại |

Các range vector selectors lấy các mẫu trong cửa sổ và **không kéo mẫu trước cửa sổ vào bằng instant lookback**. Chúng có thể trả dữ liệu sau khi instant selector đã không còn series bởi stale marker, bởi samples cũ vẫn nằm trong range.

### So sánh trên cùng một metric

```promql
# Giá trị hiện hành theo staleness/lookback.
demo_processed_total{job="demo-time"}
```

```promql
# Giá trị cuối đã thấy trong 5 phút, kể cả khi series hiện tại stale.
last_over_time(demo_processed_total{job="demo-time"}[5m])
```

```promql
# Số samples đã từng nằm trong 5 phút vừa qua.
count_over_time(demo_processed_total{job="demo-time"}[5m])
```

```promql
# Series nào từng có ít nhất một sample trong 5 phút?
present_over_time(demo_processed_total{job="demo-time"}[5m])
```

Nếu exporter ngừng phát M ở 10:00:30, lúc 10:01 các biểu thức range vẫn có thể cho kết quả. Sau khi mọi mẫu cũ rời khỏi cửa sổ 5 phút, chúng cũng trở nên rỗng.

### Chú ý về nhãn và giá trị 1

`present_over_time` trả giá trị **1 theo từng series có mẫu**, không phải số lượng targets. Nếu một exporter phát 100 series khác nhãn cho cùng metric family, query có thể trả 100 phần tử. Đếm số targets cần chọn khóa định danh phù hợp (`job`, `instance`) và tránh đếm nhầm các tổ hợp histogram buckets/HTTP routes.

### Counter tăng chậm và `rate`

Một Counter tăng đều nhưng bị bỏ khỏi exporter tại 10:00:30 vẫn có thể đủ hai mẫu trong `[5m]` để `rate` trả một giá trị vài phút sau đó. Đây không phải bằng chứng counter **đang tăng ở hiện tại**; nó chỉ phản ánh biến thiên của những mẫu còn trong range. Không dùng `rate(...) > 0` như một availability check.

## 12. `absent()`, `absent_over_time()` và cái bẫy “một target còn thì tất cả đều ổn”

### `absent(v)`: không có series hiện hành

`absent` trả một instant vector có giá trị **1** nếu **toàn bộ đầu vào** là vector rỗng; nếu đầu vào có ít nhất một phần tử, nó trả vector rỗng:

```promql
absent(demo_processed_total{job="demo-time"})
```

Trong lab một target, khi metric không còn trong instant query, `absent` có thể trả 1. Nhưng nếu job chứa 10 targets và **chỉ một target còn** phát metric, `absent(metric{job="..."})` sẽ không báo thiếu 9 targets còn lại.

**Nguyên tắc:** `absent` là một phép kiểm tra “không còn phần tử nào khớp selector”, **không phải kiểm kê từng target expected**.

### `absent_over_time(v[W])`: không có sample trong cả cửa sổ

```promql
absent_over_time(
  demo_processed_total{job="demo-time"}[2m]
)
```

Biểu thức trả 1 khi trong **toàn bộ cửa sổ hai phút** không có sample phù hợp. Ngay sau khi exporter bỏ metric, `absent(metric)` có thể đã trả 1, trong khi `absent_over_time(metric[2m])` **chưa** trả 1 vì mẫu trước đó vẫn nằm trong range.

Các hàm này giải quyết hai câu hỏi khác:

| Câu hỏi | Công cụ phù hợp |
| --- | --- |
| “Hiện tại có series metric nào phù hợp không?” | `metric{...}` hoặc `absent(metric{...})` |
| “Trong 10 phút qua đã có bất kỳ sample nào chưa?” | `present_over_time(metric[10m])` |
| “Trong 10 phút không có sample nào?” | `absent_over_time(metric[10m])` |
| “Mỗi series hiện đang bao nhiêu giây tuổi?” | `time() - timestamp(metric)`, chỉ với series còn được chọn |
| “Target có scrape thất bại?” | `up == 0` khi target active |
| “Một target **đáng lẽ tồn tại** đã biến mất?” | So với expected inventory, `unless`/matching phù hợp |

### Không nhầm `for` trong alerting rule với cửa sổ range

Alert:

```yaml
- alert: DemoNoMetricForTenMinutes
  expr: absent_over_time(demo_processed_total{job="demo-time"}[10m])
  for: 2m
```

Trong điều kiện liên tục thiếu dữ liệu, biểu thức bắt đầu trả 1 sau khi cửa sổ 10 phút không còn mẫu, rồi `for: 2m` yêu cầu điều kiện đúng liên tục thêm hai phút đánh giá trước khi firing. **Độ trễ cảnh báo không đơn giản chỉ bằng 2 phút**. Nó chịu ảnh hưởng của sample cuối, evaluation interval và lịch đánh giá.

Ngược lại:

```yaml
- alert: DemoMetricNotCurrent
  expr: absent(demo_processed_total{job="demo-time"})
  for: 2m
```

có thể bắt đầu pending ngay sau khi series biến mất khỏi instant selection; hai alerts có thời điểm firing và câu hỏi vận hành **khác nhau**.

### Điều kiện nhãn và series cardinality

Khi dùng `absent` với regex hoặc biến đổi aggregate, các nhãn trả ra có thể được Prometheus suy từ matcher bằng giá trị cụ thể; không thiết kế Alertmanager routing dựa trên một nhãn **không chắc xuất hiện**. Nếu cần cảnh báo theo từng `service`/`instance`, nên có một series expected độc lập hoặc một inventory metric có nhãn canonical.

## 13. Lab: một exporter có ba chế độ và file SD để mô phỏng bốn nguyên nhân

Lab dùng Docker Compose chạy:

1. **Prometheus**: scrape chính nó và một exporter được cấu hình qua file SD.
2. **Demo exporter**: có endpoint `/metrics` và endpoint điều khiển **chỉ dành cho lab** `/mode?state=...`.
3. **File discovery**: mô tả một target; khi thay thành `[]`, target biến mất khỏi discovery mà không cần sửa `prometheus.yml`.

Ba chế độ exporter:

| Mode | Hành vi của `/metrics` | Kỳ vọng từ Prometheus |
| --- | --- | --- |
| `normal` | Trả `demo_active_jobs` và `demo_processed_total` | `up=1`, cả hai metrics có mẫu mới |
| `omit` | Chỉ trả `demo_active_jobs`, **không** trả `demo_processed_total` | `up=1`, Counter cũ trở nên stale |
| `fail` | Trả HTTP 503 | `up=0`, các metrics nghiệp vụ không có mẫu mới |

**Giới hạn:** mode control **không có xác thực**, chỉ dùng lab trên host tin cậy, Docker port bind loopback; không đưa vào production. Một mạng Compose khác hoặc container cùng network có thể truy cập HTTP service nếu được cho phép, nên các thao tác vẫn phải thuộc môi trường thử nghiệm có kiểm soát.

### 13.1. Cây thư mục

Với terminal POSIX trên Linux/macOS:

```bash
mkdir -p prometheus-staleness-lab/config
mkdir -p prometheus-staleness-lab/targets
mkdir -p prometheus-staleness-lab/exporter
cd prometheus-staleness-lab
```

Sau khi tạo đầy đủ:

```text
prometheus-staleness-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── targets/
│   └── demo.json
└── exporter/
    └── exporter.py
```

Nếu dùng PowerShell, tạo cấu trúc thư mục tương đương, điều chỉnh cú pháp shell và kiểm tra quyền chia sẻ file của Docker Desktop. Trong lab này không cần sửa bất kỳ file nào của module học.

### 13.2. Exporter Python tối giản

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic
from urllib.parse import parse_qs, urlparse

STARTED = monotonic()
MODE = "normal"
ALLOWED = {"normal", "omit", "fail"}


class Handler(BaseHTTPRequestHandler):
    def send_text(self, status: int, body: str, content_type: str):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        global MODE
        parsed = urlparse(self.path)

        # Chỉ phục vụ chuyển mode trong một lab cô lập.
        if parsed.path == "/mode":
            values = parse_qs(parsed.query).get("state", [])
            candidate = values[0] if len(values) == 1 else ""
            if candidate not in ALLOWED:
                self.send_text(
                    400, "Use state=normal|omit|fail\n", "text/plain"
                )
                return
            MODE = candidate
            self.send_text(200, f"mode={MODE}\n", "text/plain")
            return

        if parsed.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        if MODE == "fail":
            self.send_error(503, "Simulated scrape failure")
            return

        elapsed = monotonic() - STARTED
        lines = [
            "# HELP demo_active_jobs Number of active demo jobs.",
            "# TYPE demo_active_jobs gauge",
            "demo_active_jobs 3",
        ]

        if MODE == "normal":
            lines += [
                "# HELP demo_processed_total Processed demo items.",
                "# TYPE demo_processed_total counter",
                f"demo_processed_total {int(elapsed * 2)}",
            ]

        payload = "\n".join(lines) + "\n"
        self.send_text(
            200,
            payload,
            "text/plain; version=0.0.4; charset=utf-8",
        )


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Hai metric không mang explicit timestamps, vì bài tập dùng semantics scrape thông thường. `demo_active_jobs` là Gauge cố định 3 khi response thành công; `demo_processed_total` là Counter giả lập tăng theo thời gian uptime của exporter. Khi mode `omit`, exporter **không xuất cả HELP/TYPE lẫn sample** của Counter, mô phỏng metric family bị bỏ khỏi response.

**Đừng suy rằng mode `omit` làm ứng dụng dừng:** server vẫn hoạt động và trả endpoint thành công. Khi mode `fail`, HTTP 503 thể hiện scrape thất bại chứ không phải metrics rỗng hợp lệ.

### 13.3. Cấu hình chính của Prometheus

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-time
    metrics_path: /metrics
    scrape_interval: 5s
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/*.json
        refresh_interval: 5s
```

Job `demo-time` tách việc xác định **nơi scrape** khỏi `prometheus.yml`. Thay đổi file trong `/etc/prometheus/file_sd/*.json` được file SD theo dõi và không yêu cầu reload cấu hình chính, miễn file vẫn nằm trong pattern đã khai báo.

Scrape interval 5 giây chỉ phù hợp lab có một exporter nhẹ; **không sao chép tự động** vào một hệ thống hàng nghìn targets. Sampling dày làm tăng số samples/giây, tải exporter và chi phí TSDB.

### 13.4. Tạo file target discovery

Tạo `targets/demo.json`:

```json
[
  {
    "targets": ["demo-exporter:8000"],
    "labels": {
      "service": "demo",
      "env": "lab"
    }
  }
]
```

Tên `demo-exporter` là tên service Docker Compose trên cùng network. Port 8000 là port bên trong exporter container, không phải `localhost` của Prometheus.

### 13.5. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro
    ports:
      # Lab-only: mode API trên loopback của host.
      - "127.0.0.1:8000:8000"

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./targets:/etc/prometheus/file_sd:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

`prom/prometheus:v3.5.0` và `python:3.12-alpine` chỉ là **ví dụ pin tag cho lab**, không phải tuyên bố đây là bản mới nhất hoặc luôn được hỗ trợ. Với production cần xác minh image, release notes, security fixes và cân nhắc pin digest.

Hai bind mounts config và targets chỉ đọc từ trong Prometheus; host vẫn có thể thay file SD để mô phỏng target removal. Named volume `prometheus-data` giúp giữ lịch sử TSDB khi container được tạo lại, nhưng **không thay thế backup**.

### 13.6. Khởi động và xác minh

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Từ host lab:

```bash
curl -fsS 'http://127.0.0.1:8000/metrics'
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Mở `http://127.0.0.1:9090` và xác minh job `demo-time` trong trang Targets. Nếu exporter vừa khởi động nhưng chưa ready khi Prometheus chạy, `depends_on` không bảo đảm readiness; cần đọc log và chờ scrape thành công.

## 14. Thí nghiệm 1: khi tất cả metrics đều hiện hành

Đặt mode bình thường:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=normal'
```

Sau một vài lần scrape thành công, chạy **từng PromQL expression riêng**:

```promql
up{job="demo-time"}
```

```promql
demo_active_jobs{job="demo-time"}
```

```promql
demo_processed_total{job="demo-time"}
```

```promql
time() - timestamp(demo_processed_total{job="demo-time"})
```

```promql
count_over_time(demo_processed_total{job="demo-time"}[1m])
```

**Kỳ vọng:**

- `up=1` cho một target.
- Gauge `demo_active_jobs=3` và Counter `demo_processed_total` có mẫu mới.
- Sample age tính theo giây tương đối nhỏ khi hệ thống đang scrape đều; không khẳng định luôn nhỏ hơn đúng 5 giây do scheduler/ingestion/query timing.
- `count_over_time(...[1m])` tăng tới mức gần số lần scrape trong một phút; con số chính xác phụ thuộc thời điểm bắt đầu quan sát và ranh giới cửa sổ.

Đây là trạng thái **cơ sở** cần ghi lại trước khi giả lập mất dữ liệu. Nếu `up=1` nhưng hai metric không có, kiểm tra chính response HTTP, không chuyển thẳng sang bài về stale.

### So raw metric với series trong TSDB

```bash
curl -fsS 'http://127.0.0.1:8000/metrics'
```

Trong Prometheus, metrics có thêm nhãn target như `job="demo-time"`, `instance="demo-exporter:8000"`, `service="demo"` và `env="lab"`. Khi dùng `unless on(job,instance)` ở phần cảnh báo, hai nhãn này là khóa định danh target trong lab.

## 15. Thí nghiệm 2: exporter ngừng phát một metric nhưng scrape vẫn UP

Chuyển exporter sang mode `omit`:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=omit'
curl -fsS 'http://127.0.0.1:8000/metrics'
```

Response hiện **chỉ còn** `demo_active_jobs`. Khi Prometheus thực hiện một lần scrape thành công tiếp theo:

```promql
up{job="demo-time"}
```

```promql
demo_active_jobs{job="demo-time"}
```

```promql
demo_processed_total{job="demo-time"}
```

Kỳ vọng sau khi staleness được cập nhật: `up=1`, Gauge vẫn 3, nhưng Counter trả **vector rỗng**.

Truy vấn đối chiếu lịch sử:

```promql
last_over_time(demo_processed_total{job="demo-time"}[2m])
```

```promql
count_over_time(demo_processed_total{job="demo-time"}[2m])
```

```promql
absent(demo_processed_total{job="demo-time"})
```

```promql
absent_over_time(demo_processed_total{job="demo-time"}[2m])
```

**Dự đoán sau khi vừa chuyển mode:**

| Biểu thức | Hành vi mong đợi |
| --- | --- |
| `up` | 1 vì response HTTP metrics vẫn hợp lệ |
| `demo_active_jobs` | 3, tiếp tục được scrape |
| `demo_processed_total` instant | Rỗng sau khi bị đánh stale |
| `last_over_time(...[2m])` | Còn giá trị sample cũ khi chưa hết cửa sổ |
| `absent(demo_processed_total)` | Có thể trả 1 sau khi series không còn hiện hành |
| `absent_over_time(...[2m])` | Chưa trả 1 khi cửa sổ vẫn còn sample lịch sử |

Muốn thấy `absent_over_time` chuyển từ rỗng sang 1, cần duy trì mode `omit` đến khi **mọi mẫu cũ đã rời cửa sổ** hai phút. Không nhầm độ trễ này với `--query.lookback-delta`.

**Bài học:** HTTP 200 và `up=1` không chứng minh “telemetry hoàn chỉnh”. Việc metric M biến mất cần một alert riêng nếu M là phần bắt buộc của hợp đồng quan sát.

## 16. Thí nghiệm 3: scrape thất bại nhưng target vẫn active

Trước hết khôi phục `normal` để có mẫu mới:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=normal'
```

Sau một vài lần scrape thành công, chuyển sang `fail`:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=fail'
```

Exporter vẫn trả thành công cho endpoint `/mode`, nhưng `/metrics` nay trả HTTP 503. Sau lần scrape lỗi:

```promql
up{job="demo-time"}
```

```promql
up{job="demo-time"} == 0
```

```promql
demo_processed_total{job="demo-time"}
```

```promql
last_over_time(demo_processed_total{job="demo-time"}[2m])
```

Kỳ vọng:

- Target **vẫn nằm trong activeTargets**; trạng thái scrape là DOWN, `up=0`.
- `lastError` ở `/api/v1/targets` hoặc Targets UI cho biết lỗi kiểu HTTP 503.
- Metric nghiệp vụ không có mẫu mới; sau marker, instant selector có thể rỗng.
- Range selector vẫn có thể trả mẫu đã lưu trước lỗi.

Kiểm tra bằng API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

**Điểm khác thí nghiệm 2:** cả hai có thể khiến metric M instant rỗng, nhưng trong thí nghiệm 3, `up=0`. Đây là cách tách **metric bị bỏ khỏi scrape thành công** khỏi **scrape failure**.

## 17. Thí nghiệm 4: xóa target khỏi discovery

Đặt exporter về `normal`, xác minh `up=1`, rồi **không thay đổi exporter nữa**:

```bash
curl -fsS 'http://127.0.0.1:8000/mode?state=normal'
```

Thay nội dung **duy nhất** của `targets/demo.json` trên host thành một mảng JSON rỗng:

```json
[]
```

Từ shell Linux/macOS, nếu muốn ghi nhanh trong **thư mục lab**:

```bash
printf '[]\n' > targets/demo.json
```

Trong automation production, đừng ghi trực tiếp tệp discovery đang đọc bằng truncate; sử dụng temp file được validate rồi **atomic replace** trên cùng filesystem để giảm nguy cơ partial JSON. Lệnh `printf` ở đây chỉ minh họa thao tác đơn giản trong lab.

Prometheus vẫn đang chạy, exporter vẫn trả metrics, nhưng file SD **không còn target** của job `demo-time`. Không gửi SIGHUP, không restart Prometheus; file discovery được cập nhật độc lập.

Quan sát qua API và query:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

```promql
up{job="demo-time"}
```

```promql
up{job="demo-time"} == 0
```

```promql
absent(up{job="demo-time"})
```

```promql
last_over_time(up{job="demo-time"}[5m])
```

**Kỳ vọng theo thứ tự:**

1. File SD nhận nội dung mới và target rời activeTargets.
2. Có thể còn một khoảng ngắn khi instant `up` trả mẫu cũ do delayed staleness.
3. Sau khi marker được áp dụng, `up{job="demo-time"}` **rỗng**.
4. `up == 0` **không** biểu diễn việc bị gỡ vì không còn target active để scrape.
5. `absent(up{job="demo-time"})` có thể trả 1 khi toàn bộ `up` của job không còn hiện hành.
6. `last_over_time(up[5m])` vẫn có thể hiển thị `up=1` từ **quá khứ**, nên không dùng như “trạng thái hiện tại”.

**Lưu ý về độ trễ:** chỉ so kết quả sau khi hệ thống đã hội tụ. Nếu truy vấn ngay trong vài giây đầu và vẫn thấy `up=1` cũ, đó có thể là tác động của delayed stale markers, không tự chứng minh file SD chưa được cập nhật.

### Trường hợp target bị relabeling loại

Một target có thể được source SD phát ra nhưng bị `relabel_configs` `keep/drop` loại trước scrape. Từ góc nhìn series `up`, sau khi target rời active pool nó cũng không tiếp tục phát `up=0`. Muốn tìm nguyên nhân, xem `discoveredLabels` và `droppedTargets` trong API (nếu được giữ để báo cáo), không chỉ nhìn PromQL.

## 18. Phục hồi và quan sát các series trở lại

Để khôi phục, ghi lại nội dung `targets/demo.json` ban đầu:

```json
[
  {
    "targets": ["demo-exporter:8000"],
    "labels": {
      "service": "demo",
      "env": "lab"
    }
  }
]
```

Sau một chu kỳ discovery/scrape, Prometheus tiếp tục ingest mẫu từ target và metric M sẽ có dữ liệu mới nếu exporter ở mode `normal`.

```promql
up{job="demo-time"}
```

```promql
demo_processed_total{job="demo-time"}
```

```promql
rate(demo_processed_total{job="demo-time"}[1m])
```

Nếu `rate` chưa có kết quả ngay khi target quay lại, đợi có **ít nhất hai mẫu Counter** trong cửa sổ. Không điều chỉnh lookback hoặc giả tạo samples để dashboard có đường ngay lập tức.

### Khi series có cùng tập nhãn quay lại

Prometheus có thể tiếp tục nhận các mẫu mới dưới **cùng danh tính metric+labels** sau một khoảng stale. Historical range query có thể cho thấy hai đoạn dữ liệu tách nhau. Với Counter, nếu process/exporter đã khởi động lại khiến Counter reset, `rate` có thể xử lý resets trong cửa sổ đủ mẫu; tuy nhiên, không tự suy rằng quá trình tăng trong khoảng không được scrape đã được quan sát. Không có scrape thì **không có dữ liệu thực cho các thời điểm bị bỏ lỡ**.

### Dọn lab có kiểm soát

Khi đã xong:

```bash
docker compose down
```

Lệnh này thường không xóa named volume `prometheus-data`. Tránh `docker compose down --volumes` nếu bạn muốn giữ lịch sử lab để xem lại. Việc xóa volume/dữ liệu production phải tuân thủ chính sách backup riêng.

## 19. `offset`, `@` và query range: xem quá khứ không phải kiểm tra hiện tại

PromQL cho phép chủ động chọn một mốc đánh giá khác:

```promql
# Chọn giá trị tương ứng thời điểm 5 phút trước evaluation time.
demo_processed_total{job="demo-time"} offset 5m
```

```promql
# Tính rate trên cửa sổ 2 phút, được lùi lại 10 phút.
rate(demo_processed_total{job="demo-time"}[2m] offset 10m)
```

`offset` được đặt ngay sau **selector/range selector**, không phải sau một kết quả aggregation:

```promql
# Hợp lệ: offset áp vào selector.
sum(demo_processed_total{job="demo-time"} offset 5m)
```

```promql
# Sai cú pháp trong PromQL thông thường: offset không áp sau sum.
sum(demo_processed_total{job="demo-time"}) offset 5m
```

**Câu lệnh thứ hai chỉ là ví dụ SAI để người học nhận diện, không chạy trong recording rule.**

### `offset` không điền bù dữ liệu mất

Nếu query hiện tại không thấy metric nhưng `metric offset 5m` còn trả kết quả, điều đó chỉ chứng minh **ở thời điểm cách đây 5 phút metric có thể được chọn**. Nó không có nghĩa mẫu đã được khôi phục hay exporter đang hoạt động.

Ngược lại, nếu offset trỏ vào thời điểm **sau stale marker** nhưng trước khi metric trở lại, query vẫn có thể rỗng. `offset` không “đọc giá trị cũ gần nhất bất kể staleness”; nó di chuyển mốc lựa chọn rồi vẫn áp dụng các quy tắc selection tại mốc đó.

### Modifier `@` cố định thời điểm lựa chọn

Trong range query, bạn có thể cố định selector tại mốc đầu khoảng truy vấn:

```promql
demo_processed_total{job="demo-time"} @ start()
```

hoặc cuối khoảng:

```promql
demo_processed_total{job="demo-time"} @ end()
```

Ở đây `start()` và `end()` dùng trong ngữ cảnh `@` là các mốc của range query; với instant query, chúng tương ứng evaluation time. Modifier `@` không làm thay đổi trạng thái **hiện tại** của target; nó giúp khảo sát dữ liệu tại thời điểm đã cố định.

### Sự khác biệt giữa ba khoảng thời gian

| Tham số | Điều khiển | Không điều khiển |
| --- | --- | --- |
| `scrape_interval: 15s` | Bao lâu Prometheus cố thu một sample mới từ target | Khoảng step biểu đồ Grafana |
| `query_range step=30s` | Bao lâu PromQL được đánh giá một lần trên đồ thị | Tạo thêm sample thật trong TSDB |
| `metric[5m]` | Độ rộng cửa sổ range vector trước mỗi evaluation time | Lookback của instant selector dùng riêng |
| `--query.lookback-delta` | Giới hạn lùi tìm sample cho instant selectors | Giữ một series sau stale marker |
| `offset 5m` | Dịch mốc thời gian của selector so với evaluation time | Khôi phục sample không từng được thu |

Ví dụ query range từ API (thay các mốc ISO theo thời gian thực hành nếu cần):

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="demo-time"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T02:10:00Z' \
  --data-urlencode 'step=15s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Đây là **mốc minh họa**, không nhất thiết trùng thời gian lab bạn chạy hoặc còn trong TSDB retention. Nếu không có dữ liệu trong khoảng chỉ định, phản hồi rỗng không chứng minh Prometheus hiện tại bị lỗi.

## 20. Explicit timestamps và các nguồn dữ liệu có ngoại lệ staleness

Với exporter thông thường, Prometheus gắn timestamp scrape cho samples nếu exporter không chỉ định timestamp riêng. Tuy nhiên, exposition có thể mang **explicit timestamp**, ví dụ:

```text
# Giá trị 42 tại thời điểm epoch tính theo milliseconds
demo_external_batch_total 42 1735689600000
```

Đoạn trên chỉ là **minh họa định dạng**. Một timestamp cố định trong quá khứ không thích hợp cho exporter của lab vì có thể nằm ngoài cửa sổ chấp nhận dữ liệu hoặc đã quá cũ so với hiện tại.

Trong `scrape_configs`, các tùy chọn đáng chú ý theo phiên bản Prometheus là:

```yaml
scrape_configs:
  - job_name: external-batch-example
    honor_timestamps: true
    # track_timestamps_staleness: false
    static_configs:
      - targets: ["batch-exporter:9200"]
```

**Đây là cấu hình ví dụ độc lập**; target `batch-exporter:9200` không có trong Compose lab và sẽ DOWN nếu bạn copy mà không chạy exporter đó. Không ghép mù quáng vào cấu hình đã có.

- `honor_timestamps` quyết định Prometheus có tôn trọng timestamp do exporter xuất hay không. Khi bị vô hiệu, scrape timestamp có thể được dùng thay.
- `track_timestamps_staleness` điều khiển việc theo dõi staleness đối với series có explicit timestamps trong các phiên bản hỗ trợ. Tài liệu cấu hình hiện hành mô tả mặc định `false`; phải xác minh theo phiên bản server bạn vận hành.
- Một pipeline có explicit timestamps có thể có **mẫu cuối rất cũ mặc dù HTTP scrape vẫn thành công**. Khi đó, `up=1` không chứng minh metric ứng dụng có timestamp hiện hành.
- Nếu nguồn liên tục phát lại **cùng timestamp** hoặc có timestamp lệch, Prometheus có thể không ingest các samples mới như bạn tưởng; cần kiểm tra `/targets`, log, timestamp ở raw exposition và TSDB.

**Không áp dụng máy móc** timeline stale của scrape thông thường lên explicit-timestamped metrics, OpenMetrics, remote-write hoặc recording rules với behavior riêng. Trong hệ thống có dữ liệu trễ/batch, thiết kế “độ tươi” phải dựa trên một **event timestamp** hoặc heartbeat được định nghĩa rõ ràng, không chỉ `time() - timestamp(...)` nếu metric đã biến mất.

### Gợi ý một metric heartbeat có ngữ nghĩa rõ ràng

Một exporter nghiệp vụ có thể công bố:

```text
# HELP batch_last_success_unixtime_seconds Unix time of last successful batch.
# TYPE batch_last_success_unixtime_seconds gauge
batch_last_success_unixtime_seconds 1735689600
```

Đây là **giá trị Gauge biểu diễn thời điểm thành công của batch**, không phải explicit timestamp của sample. Khi metrics vẫn được scrape đều, truy vấn:

```promql
time() - batch_last_success_unixtime_seconds{job="batch"}
```

cho **độ tuổi của sự kiện thành công gần nhất**, một câu hỏi khác với `time() - timestamp(batch_last_success_unixtime_seconds)` là độ tuổi của **mẫu scrape**. Cần có thêm alert `up`/metric presence khi exporter ngừng hoạt động, vì không có series thì phép trừ cũng không tự trả 9999.

## 21. Alerting rules: phân biệt DOWN, thiếu metric và mất target kỳ vọng

Một bộ alert hoàn chỉnh cần **ít nhất ba góc quan sát**: scrape health, metric contract và expected inventory. Các ví dụ sau là **lab rules**; trước production cần xác định severity, thời gian chịu lỗi, bản mô tả/tuyến Alertmanager và dữ liệu kỳ vọng.

### 21.1. Target còn active nhưng scrape lỗi

```yaml
groups:
  - name: query-time-health
    interval: 15s
    rules:
      - alert: DemoScrapeDown
        expr: up{job="demo-time"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter đang được discovery nhưng scrape lỗi"
          description: "Kiểm tra lastError, HTTP, DNS, TLS và exporter logs."
```

Tại mode `fail`, alert này có thể pending rồi firing. Khi target rời discovery, `up` biến mất sau staleness nên **rule này không tiếp tục đại diện tình huống “target đã bị gỡ”**.

### 21.2. Metric bắt buộc thiếu dù scrape thành công

```yaml
groups:
  - name: query-time-telemetry
    interval: 15s
    rules:
      - alert: DemoMetricMissingWhileUp
        expr: |
          (up{job="demo-time"} == 1)
          unless on (job, instance)
          demo_processed_total{job="demo-time"}
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter UP nhưng không còn demo_processed_total"
```

Ý nghĩa:

1. Vế trái chỉ chọn **target đang UP**.
2. `unless on(job,instance)` giữ target UP mà **không có** series `demo_processed_total` phù hợp.
3. Nếu target DOWN (`up=0`), vế trái rỗng và rule không firing; sự cố này thuộc alert `DemoScrapeDown`.
4. Nếu target rời discovery và không còn `up`, vế trái cũng rỗng; cần thêm alert expected target.

**Giả định bắt buộc:** job `demo-time` chỉ scrape những exporters **được yêu cầu phải xuất `demo_processed_total`**, và bộ nhãn `job`/`instance` là khóa ổn định khớp giữa hai metric. Nếu metric Counter chỉ xuất khi đã có sự kiện đầu tiên, phải **khởi tạo Counter từ đầu** hoặc định nghĩa cách kiểm tra phù hợp trước khi bật alert.

### 21.3. Không còn target active trong một job bắt buộc tồn tại

```yaml
groups:
  - name: query-time-inventory-lab
    interval: 15s
    rules:
      - alert: DemoJobNoActiveTargets
        expr: absent(up{job="demo-time"})
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Job demo-time không còn series up hiện hành"
          description: "Kiểm tra file SD, target relabeling và inventory."
```

Điều kiện này **chỉ phù hợp với lab hoặc một job được quy định luôn có ít nhất một target**. Với autoscaling về 0 là hợp lệ, alert sẽ gây báo động giả. Nếu một job có 10 targets mà một target biến mất, `absent(up{job="..."})` không thấy vì vẫn có 9 targets khác.

### 21.4. Theo dõi từng target dựa trên nguồn kỳ vọng

Với production, một inventory exporter riêng có thể phát:

```text
# Đây là metric DO TỔ CHỨC TỰ XUẤT, không có sẵn trong Prometheus.
expected_scrape_target{job="demo-time",instance="demo-exporter:8000"} 1
```

Khi expected metric có nhãn đồng nhất với `up`:

```promql
(expected_scrape_target{job="demo-time"} == 1)
unless on (job, instance)
up{job="demo-time"}
```

Biểu thức này chọn các targets được **kỳ vọng** nhưng không còn series `up` hiện hành. Nó **không** đánh dấu target `up=0` là mất khỏi discovery, vì `up=0` vẫn tồn tại và khớp theo `on(job,instance)`. Kết hợp với `up == 0` cho hai nguyên nhân khác nhau.

**Bẫy:** expected inventory cũng có thể bị lỗi hoặc chậm cập nhật. Cần quản lý vòng đời của desired targets trong rollout, có grace period và canonical mapping labels. Trên Kubernetes, Pod UID/IP đổi sẽ tạo identity khác nếu inventory và scrape pipeline không đồng bộ.

### 21.5. Alert không có mẫu trong cửa sổ

```yaml
groups:
  - name: query-time-sample-window
    interval: 30s
    rules:
      - alert: DemoNoProcessedSamplesTenMinutes
        expr: |
          absent_over_time(
            demo_processed_total{job="demo-time"}[10m]
          )
        for: 1m
        labels:
          severity: info
        annotations:
          summary: "Không có bất kỳ sample demo_processed_total trong 10 phút"
```

Rule này yêu cầu **cả job** không có samples trong 10 phút; nếu một instance vẫn phát metric, nó sẽ không firing. Khác với alert metric missing while UP theo từng target.

### 21.6. Cách nạp rule vào lab

Nếu muốn thực thi các rules trên, thêm đường dẫn `rule_files` vào `config/prometheus.yml` và mount thư mục rule tương ứng; ví dụ:

```yaml
# Đặt ở cấp gốc của prometheus.yml:
rule_files:
  - /etc/prometheus/rules/*.yml
```

Đây chỉ là **một fragment**, không phải file cấu hình hoàn chỉnh. Khi bổ sung rules:

1. Tạo rule file trong một thư mục riêng của lab.
2. Mount read-only vào `/etc/prometheus/rules` bên trong container.
3. Chạy `promtool check config` và `promtool check rules` với đúng mounts.
4. Reload hoặc restart Prometheus theo quy trình được phép; **thay file SD không nạp thêm rule mới**.
5. Xác minh `/api/v1/rules`, rule evaluation failures và trạng thái pending/firing.

Trong production, Prometheus chỉ gửi thông báo khi Alertmanager được cấu hình kết nối và routing phù hợp. Không nhầm rule đang firing với việc thông báo đã được gửi đến người trực.

## 22. Grafana và recording rules: vì sao một đường vẫn kéo dài khi metric đã mất?

Dashboard hiển thị thông tin theo **time range** và thường có xử lý kết nối/gap/last value. Điều này tạo ít nhất ba tình huống khác nhau:

1. **Đường vẫn hiển thị ở phần quá khứ**: bình thường; TSDB giữ lịch sử cho đến retention.
2. **Một panel/transform “last value” còn hiện số cũ**: đó có thể là mẫu cuối của một range query, **không** phải xác minh freshness hiện tại.
3. **Dòng đồ thị được nối qua gap**: tùy cấu hình Grafana, khoảng không có sample có thể được nối trực quan; mắt thường có thể nghĩ dịch vụ không gián đoạn.

### Chọn đúng panels

| Panel | PromQL đề xuất | Ý nghĩa cần hiển thị |
| --- | --- | --- |
| Scrape health hiện tại | `up{job="demo-time"}` | 1/0, và **No data** nếu target không còn series |
| Metric đang hiện hành | `demo_processed_total{job="demo-time"}` | Counter raw; dùng thêm rate khi đủ mẫu |
| Độ tuổi sample hiện hành | `time() - timestamp(demo_processed_total{job="demo-time"})` | Giây; **không có series nếu đã stale** |
| Có sample trong 5 phút? | `present_over_time(demo_processed_total{job="demo-time"}[5m])` | Sự hiện diện **trong cửa sổ**, không phải freshness hiện tại |
| Mẫu cuối trong 5 phút | `last_over_time(demo_processed_total{job="demo-time"}[5m])` | Giá trị **lịch sử** có thể còn sau stale |
| Mất hoàn toàn metric family | `absent(demo_processed_total{job="demo-time"})` | 1 khi không còn phần tử nào |
| Số target hiện có trong job | `count(up{job="demo-time"}) or vector(0)` | Đếm series `up`, không phải số workload kỳ vọng |

`count(up) or vector(0)` chỉ hợp lý để biến “không có series `up`” thành số **0 target đang hiện diện**. Không sử dụng `or vector(0)` cho một biểu đồ request latency/error rate và gọi 0 là bình thường khi exporter mất dữ liệu.

### Cẩn thận với Grafana reducers

Nếu một Stat panel dùng `Last not null` trên range query, nó có thể hiển thị **giá trị cuối cùng trong khung giờ đang xem** dù series đã stale ở gần thời điểm hiện tại. Muốn đo trạng thái hiện tại:

- Dùng **instant query** đúng mốc thời gian nếu panel hỗ trợ.
- Thêm panel `up` và expected target count.
- Hiển thị **No data** tường minh, không dùng màu xanh để đại diện null.
- Có thể thêm tuổi mẫu với `timestamp()` cho những series đang hiện diện, và alert riêng khi series **vắng mặt**.
- Đánh dấu thời điểm deployment/scrape failure để người dùng không đọc nhầm chỗ đứt khúc.

### Recording rule cũng chịu semantics staleness

Giả sử recording rule:

```yaml
groups:
  - name: demo-derived
    interval: 30s
    rules:
      - record: demo:processed:rate5m
        expr: rate(demo_processed_total{job="demo-time"}[5m])
```

Sau khi raw Counter mất, `rate(...[5m])` **có thể còn trả giá trị** chừng nào đủ samples cũ còn trong range. Recording rule tiếp tục ghi các mẫu được tính từ cửa sổ đó ở những lần đánh giá còn kết quả. Vì vậy, **derived metric có thể trông còn sống lâu hơn raw instant metric**.

Nếu mục tiêu là recording metric chỉ hiện khi target và raw metric thật sự hiện hành, cần thiết kế gate phù hợp:

```promql
rate(demo_processed_total{job="demo-time"}[5m])
and on (job, instance)
demo_processed_total{job="demo-time"}
```

Vế phải yêu cầu có raw instant series cùng `job,instance` tại thời điểm đánh giá. Đây là **gợi ý thiết kế** phải kiểm thử với labels thật, đặc biệt khi Counter có nhiều series theo `route`/`status` hoặc khi hai vế không có nhãn tương thích. Nó không thay thế logic expected target hoặc xử lý explicit timestamps.

### Đừng biến No data thành một số 0 trong SLO

Ví dụ error ratio:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Nếu denominator metric bị mất và query rỗng, không được coi SLO error ratio bằng 0% — đó có thể là **mất telemetry**. Cần kiểm tra scrape health, metric presence, traffic volume và xử lý trạng thái unknown theo quy trình SLO.

## 23. Runbook: điều tra dữ liệu cũ, metric mất hoặc target biến mất

| Triệu chứng | Nguyên nhân đáng xem | Lệnh/query nên kiểm tra | Kết luận chưa được phép rút ra |
| --- | --- | --- | --- |
| `up=0` | HTTP/DNS/TLS/timeout, exporter crash | Targets `lastError` và logs | “Metric bằng 0” |
| `up=1` nhưng raw M rỗng | Exporter ngừng phát M, relabel drop, selector sai | `/metrics`, raw M và metric relabel | “Ứng dụng không có hoạt động” |
| `up` rỗng nhưng job trước có target | Discovery trống, relabel drop, stale sau removal | `/api/v1/targets?state=any`, inventory | “Mọi target đều UP” |
| Instant M rỗng, `last_over_time(M[5m])` có giá trị | Series có lịch sử nhưng không hiện hành | Timeline scrape, stale marker, thời điểm sample | “Exporter vẫn phát metric” |
| `absent(M)` trả 1 nhưng `absent_over_time(M[5m])` rỗng | M vừa biến mất; samples vẫn trong cửa sổ | So cửa sổ và thời điểm sample cuối | “PromQL mâu thuẫn” |
| `rate(C[5m])` còn sau khi C instant mất | Mẫu lịch sử còn đủ cho rate | Raw C, sample count, range length | “Counter vẫn tăng ở hiện tại” |
| Grafana Stat xanh khi target đã xóa | Reducer last non-null/đồ thị lịch sử | Query mode, value timestamp, `up` | “Service hiện đang khỏe” |
| PromQL age không còn series | Series đã stale hoặc selector không khớp | `absent(M)`, raw metric, expected inventory | “Age bằng 0” |
| Sau restart, trạng thái stale đến chậm | Marker bị bỏ lỡ hoặc lookback fallback | Prometheus restart timeline, lookback delta | “TSDB mất toàn bộ dữ liệu” |
| Exporter trả timestamp rất cũ | Explicit timestamp hoặc exporter clock/logic sai | Raw exposition, `honor_timestamps` | “Scrape lỗi” chỉ từ tuổi mẫu |
| Range query Graph có đoạn nối qua gap | Step/reducer/line connect nulls | Grafana settings, raw API | “Không có gián đoạn” |
| Query theo `job` cũ rỗng sau deploy | Job/instance/nhãn đã đổi | `up` raw, `/status/config`, labels | “Prometheus chưa scrape gì” |
| Metrics xuất hiện trở lại sau fail | Target khôi phục, series nhận mẫu mới | `up`, raw M, Counter reset | “Mẫu bị bỏ lỡ đã được bù” |
| Alert `up==0` không firing khi target mất | Không còn series `up` sau stale | Expected inventory, `absent(up)` | “Alert rule không hoạt động” |

### Quy trình thực hiện theo thứ tự

**Bước 1 — Chốt thời điểm:** thời điểm deployment, scrape failure hoặc controller thay inventory; timezone hiển thị và các dấu thời gian trong logs có thống nhất không?

**Bước 2 — Kiểm tra target:** `/api/v1/targets?state=any` để phân biệt active/dropped; hỏi xem mục tiêu còn là expected target không.

**Bước 3 — Đọc `up` thô:** `up{job="..."}` có series 1, series 0, hay vector rỗng? Đừng bắt đầu bằng `up==0` rồi diễn giải vector rỗng thành “khỏe”.

**Bước 4 — Đọc metric thô:** bỏ dần các label filters để loại trừ selector sai; so raw HTTP `/metrics` và mẫu sau metric relabeling.

**Bước 5 — So instant với range:** raw M, `last_over_time(M[5m])`, `count_over_time(M[5m])`, `absent(M)` và `absent_over_time(M[5m])`.

**Bước 6 — Phân tích timestamp:** chỉ dùng `time() - timestamp(M)` khi M còn được chọn; nếu nguồn có explicit timestamps, xem `honor_timestamps` và `track_timestamps_staleness`.

**Bước 7 — Truy vết query-time:** Grafana đang hỏi instant hay range? Query step, lookback delta, `offset`, `@` và dashboard reducers có làm kết quả trông cũ nhưng vẫn xuất hiện không?

**Bước 8 — Kiểm tra rules:** recording rules còn tính từ samples cũ? Alert `for`/`absent_over_time` có độ trễ đúng policy? Alertmanager có định tuyến và gửi được không?

**Bước 9 — Khôi phục đúng tầng:** sửa exporter nếu metric bị bỏ; sửa kết nối khi `up=0`; sửa discovery/relabeling nếu target mất; sửa selectors/query khi nhãn đổi; không xóa TSDB/WAL khi chưa có bằng chứng.

**Bước 10 — Viết regression test:** lưu một case cho metric presence, target expected count, timestamp freshness và Grafana No data nếu sự cố có nguy cơ tái diễn.

## 24. Bài tập thực hành có đáp án gợi ý

### Bài 1 — Chọn mẫu tại evaluation timestamp

Một metric có mẫu `M=10` lúc 10:00:00, `M=12` lúc 10:00:15, `M=14` lúc 10:00:30. Không có stale marker. Instant query lúc 10:00:35 trong lookback lấy giá trị nào?

**Đáp án:** giá trị **14** ở mốc 10:00:30, vì đó là mẫu gần nhất đủ điều kiện, không phải nội suy thành 15. Nếu lookback được cấu hình quá nhỏ để chứa mẫu, kết quả có thể khác.

### Bài 2 — Lookback 5 phút và stale marker

`M=100` lúc 10:00:00, marker stale lúc 10:00:15, query tức thời lúc 10:00:20. Có được chọn lại 100 vì nó chỉ cách 20 giây không?

**Đáp án:** **không**. Marker cho biết series không còn hiện hành; instant selector sau marker không hồi lại mẫu trước marker chỉ vì mẫu vẫn trong lookback.

### Bài 3 — Instant M rỗng, range M còn dữ liệu

Lúc 10:01, `M` instant rỗng nhưng `last_over_time(M[5m]) = 100`. Có mâu thuẫn?

**Đáp án:** không. Instant selector chịu staleness; range function còn đọc mẫu lịch sử trong cửa sổ. Đây không phải chứng minh exporter hiện đang phát M.

### Bài 4 — Scrape error hay metric lược bỏ?

Tình huống A: `up=0`, metric M instant rỗng. Tình huống B: `up=1`, metric M instant rỗng. Phân biệt nguyên nhân.

**Đáp án:** A nghi scrape failure, kiểm tra `lastError`/network/HTTP; B nghi exporter không xuất M, metric relabel/drop, nhãn/selector hoặc instrumentation. Cả hai đều có thể còn samples M trong range gần đây.

### Bài 5 — Tại sao `up==0` không phát hiện target bị xóa?

Sau file SD chuyển thành `[]`, `up{job="demo-time"}` không còn. Có thể thay `up==0` thành `up!=1` để phát hiện hoàn toàn không?

**Đáp án:** không. Hai phép so sánh đều cần một series `up` hiện diện. Khi target đã bị remove và `up` stale, phải dùng expected inventory hoặc `absent(up{job="demo-time"})` nếu job được bảo đảm luôn có ít nhất một target.

### Bài 6 — Độ trễ của `absent_over_time`

Metric M đã ngừng xuất và stale, nhưng sample cuối nằm cách evaluation time 40 giây. `absent(M)` có thể bằng 1, còn `absent_over_time(M[5m])` trả gì?

**Đáp án:** `absent_over_time` trả **vector rỗng**, vì còn sample trong cửa sổ 5 phút. Sau khi không còn bất kỳ sample nào trong cả cửa sổ, nó mới có thể trả 1.

### Bài 7 — `time() - timestamp()` khi series stale

M đã stale. `time() - timestamp(M)` có trả 300 giây, 0 giây hay vector rỗng?

**Đáp án:** thường là **vector rỗng** vì `timestamp(M)` trên instant selector không còn series; không có giá trị để tính tuổi. Cần alert absence riêng.

### Bài 8 — Tại sao `timestamp(last_over_time(M[1h]))` không đúng mục tiêu?

Người vận hành dùng biểu thức trên để tìm timestamp sample gốc cuối cùng trước khi M mất. Vấn đề ở đâu?

**Đáp án:** `last_over_time` sinh kết quả instant vector ở **evaluation timestamp**; `timestamp()` của kết quả không đảm bảo trả timestamp gốc của sample trong range. Muốn lấy timestamp của mẫu cuối theo chức năng chuyên biệt cần xem hỗ trợ `ts_of_last_over_time`/feature flag của phiên bản hoặc dùng cách phân tích API/series phù hợp.

### Bài 9 — Recording rule rate có thể còn sống bao lâu?

Raw Counter C đã stale, nhưng recording rule tính `rate(C[5m])` vẫn có output. Có phải dữ liệu Counter vừa được exporter cập nhật?

**Đáp án:** không. `rate` có thể tính từ các mẫu lịch sử còn trong cửa sổ, miễn đủ mẫu. Cần raw instant C và `up`/metric presence để biết exporter còn cung cấp C không.

### Bài 10 — Grafana last non-null

Một Stat panel hiển thị `Last not null = 850`, còn instant query raw Counter ở thời điểm hiện tại rỗng. Panel có sai?

**Đáp án:** không nhất thiết sai về tính toán range, nhưng **sai nếu được gắn nhãn “giá trị hiện tại”**. Cần chỉ rõ mốc thời gian, dùng instant query, panel freshness/no-data hoặc đổi reducer và nhãn hiển thị.

### Bài 11 — “Không có lỗi” khác “không có metrics”

Trong một giờ, không có series `http_requests_total{status="500"}`. Có thể kết luận tỉ lệ lỗi 0%?

**Đáp án:** chưa đủ. Có thể exporter chưa khởi tạo series lỗi, mất toàn bộ HTTP metrics hoặc selector sai. Kiểm tra request denominator, `up`, instrument contract và các nhãn. Chỉ tính 0% khi có bằng chứng hợp lệ về requests và số lỗi bằng 0.

### Bài 12 — Explicit timestamp

Exporter trả HTTP 200 đều mỗi 15 giây nhưng luôn xuất sample có timestamp của ba giờ trước. `up=1` có nghĩa metric nghiệp vụ đang được cập nhật ở hiện tại?

**Đáp án:** không. `up` cho thấy scrape thành công; timestamp sample có thể cũ do exporter logic hoặc `honor_timestamps`. Cần kiểm tra raw timestamp, tính tuổi và cấu hình ingestion; không dùng `up` đơn độc làm chứng nhận freshness.

### Bài 13 — Trùng lặp trong target inventory

Sau rollout, hai targets khác labels cùng scrape một exporter. `sum(rate(requests_total[5m]))` tăng gấp đôi dù traffic thực không đổi. Đây có liên quan query-time staleness không?

**Đáp án:** có thể đồng thời xảy ra trong rollout nhưng **nguyên nhân double count là duplicate scrape/series**, không phải lookback delta. Đối chiếu scrape URLs và nhãn cuối, tránh cộng hai bản sao không chủ đích; xử lý discovery và quy tắc tổng hợp đúng.

### Bài 14 — Thời gian cảnh báo

Rule `absent_over_time(M[10m])` kèm `for: 2m`. M ngừng xuất. Vì sao alert thường không firing sau đúng 2 phút?

**Đáp án:** phải chờ cửa sổ 10 phút **không còn mẫu M**, rồi điều kiện vắng mặt tiếp tục đúng đủ `for: 2m` theo các chu kỳ evaluation. Độ trễ còn chịu ảnh hưởng thời điểm sample cuối và lịch đánh giá.

### Bài 15 — Chọn đúng ba alerts

Một service checkout phải có hai exporters và mỗi exporter luôn phát `checkout_requests_total`. Đề xuất ba loại alert.

**Đáp án:** (1) `up == 0` cho active target scrape lỗi; (2) `(up == 1) unless on(job,instance) checkout_requests_total` cho metric bắt buộc bị bỏ khi scrape vẫn thành công; (3) expected inventory `unless on(job,instance) up` hoặc expected target count để tìm exporter mất khỏi discovery. Có thể thêm rule age khi metric còn tồn tại và policy xác định giới hạn độ trễ.

## 25. Tổng kết: checklist trước khi tuyên bố dữ liệu còn hiện hành

Trước khi tin một Grafana panel, PromQL query hoặc alert đang mô tả **hiện tại**:

- [ ] Đã xác định rõ thời điểm đánh giá `/api/v1/query` hay từng `step` của `query_range`.
- [ ] Đã phân biệt **instant selector** với **range selector** và các hàm `_over_time`.
- [ ] Hiểu lookback mặc định thường 5 phút nhưng **không kéo dài tuổi thọ series qua stale marker**.
- [ ] Biết rằng scrape thất bại có thể tạo `up=0`, còn target rời discovery thì cuối cùng **không còn `up`**.
- [ ] Biết rằng exporter có thể bỏ metric M trong một scrape **thành công**, khiến `up=1` nhưng M stale.
- [ ] Đã so `M` instant, `last_over_time(M[W])`, `count_over_time(M[W])` và `absent(M)` khi điều tra.
- [ ] Không diễn giải `last_over_time` hoặc `present_over_time` là bằng chứng metric **đang được xuất**.
- [ ] Chỉ dùng `time() - timestamp(M)` để đo tuổi mẫu **còn được instant selector chọn**.
- [ ] Không dùng `timestamp(last_over_time(M[W]))` để khẳng định timestamp gốc của mẫu cuối.
- [ ] Đã xét ngoại lệ explicit timestamps, `honor_timestamps` và `track_timestamps_staleness` theo phiên bản.
- [ ] Có alert riêng cho **scrape DOWN**, **metric bắt buộc thiếu dù UP** và **expected target bị mất**.
- [ ] Với nhiều instances, `absent(metric{job="..."})` không được dùng như phép kiểm tra thiếu từng instance.
- [ ] Dashboard không hiển thị `Last not null` của một mẫu cũ dưới nhãn “current”.
- [ ] Không dùng `or vector(0)` để che lỗi telemetry trong request latency, error ratio hoặc availability.
- [ ] Đã kiểm tra relabeling, service discovery, nhãn `job/instance` và metric exposition trước khi sửa TSDB.
- [ ] Biết rằng Counter `rate` có thể tiếp tục có kết quả từ mẫu lịch sử sau khi raw metric stale.
- [ ] Nếu đã khắc phục, đã xác nhận **samples mới thực sự được ingest** và các khoảng thời gian thiếu vẫn được ghi nhận.
- [ ] Đã đánh giá tác động đến recording/alerting rules, Grafana, retention, cardinality và runbook vận hành.

### Tài liệu tham khảo theo phiên bản Prometheus đang dùng

- **Prometheus — Querying basics, selectors, staleness, lookback và @/offset:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Query functions, absent/absent_over_time/last_over_time/timestamp:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — HTTP API, query và query_range:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus — Configuration, honor_timestamps và track_timestamps_staleness:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus — Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus — Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus — Understanding metric types:** https://prometheus.io/docs/concepts/metric_types/

**Kết luận:** Prometheus không coi “từng có sample” là “đang có giá trị hiện hành”. **Lookback** giúp chọn mẫu gần nhất khi scrape và thời điểm query lệch nhau; **staleness** khiến một series ngừng hiện diện trong instant queries khi nó không còn được xuất hoặc target không còn hoạt động theo quy tắc ingestion. **Range queries vẫn đọc được lịch sử**, nên `last_over_time` và đôi khi cả `rate` có thể còn kết quả sau khi raw metric đã stale. Muốn vận hành đúng pipeline **discovery → scrape → TSDB → PromQL → rules → Grafana**, phải kiểm tra đồng thời **trạng thái target, sự hiện diện metric, độ tuổi mẫu và inventory kỳ vọng**. Đây là cách tránh nhầm dữ liệu cũ với dữ liệu mới, tránh báo cáo 0 giả và phát hiện kịp thời những điểm mù telemetry.
