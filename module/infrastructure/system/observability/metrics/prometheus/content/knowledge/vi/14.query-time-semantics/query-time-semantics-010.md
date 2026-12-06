# Dữ liệu đến muộn, sai đồng hồ và khoảng trống ảnh hưởng đến kết quả

## 1. Vấn đề vận hành: “không thấy số liệu” có nhiều nguyên nhân

Prometheus thu thập metrics theo mô hình **pull**: server định kỳ scrape endpoint của ứng dụng/exporter, ghi samples vào TSDB, sau đó PromQL tính kết quả tại thời điểm người dùng yêu cầu hoặc tại các bước của biểu đồ. Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, ta còn dùng các kết quả ấy cho recording rules, alerting rules và Grafana.

Một biểu đồ đột nhiên rỗng không nhất thiết nghĩa là **giá trị đo bằng 0**. Có thể:

1. **Sample đến muộn:** dữ liệu tồn tại ở nguồn nhưng chưa tới nơi truy vấn hoặc được ghi với timestamp cũ.
2. **Sai đồng hồ:** exporter, client hoặc hệ thống trung gian gán timestamp lệch so với thời gian của Prometheus.
3. **Khoảng trống:** một hoặc nhiều lần scrape thất bại, target bị gỡ, metric không còn xuất hoặc rule evaluation bị bỏ lỡ.
4. **Chọn nhầm thời gian:** biểu đồ hỏi tại những mốc không có dữ liệu phù hợp, cửa sổ `rate()` quá ngắn hoặc selector đã stale.
5. **Dữ liệu bị từ chối khi ingest:** sample out-of-order, quá cũ, quá xa tương lai hoặc trùng timestamp với giá trị xung đột, tùy cơ chế/phiên bản TSDB.

Không thể giải quyết tất cả các trường hợp bằng `or vector(0)`, kéo dài `[5m]` vô hạn hay đặt “null as zero” trên Grafana. Những cách này có thể làm hệ thống **trông khỏe mạnh trong khi mất khả năng quan sát**.

### Mục tiêu

Sau bài này, người học có thể phân biệt các loại thời gian, tính độ mới của mẫu, giải thích staleness/lookback, tìm nguyên nhân chỗ trống trên Graph, nhận biết sự cố ingest hoặc đồng hồ lệch, và thiết kế PromQL/rules không che lỗi thu thập.

## 2. Năm mốc thời gian cần phân biệt

| Khái niệm | Ai quyết định? | Ví dụ | Tác động |
| --- | --- | --- | --- |
| **Event time** | Ứng dụng/hệ thống nghiệp vụ | Job hoàn thành lúc 10:00:05 | Mô tả **khi nào sự kiện xảy ra**, không tự là timestamp của sample |
| **Exposure time** | Ứng dụng/exporter | `/metrics` trả response lúc 10:00:20 | Thời điểm giá trị được công bố qua HTTP |
| **Sample timestamp** | Thường Prometheus scrape; đôi khi do exporter chỉ định | Sample lưu tại 10:00:20 | Quyết định dữ liệu nằm ở đâu trên trục thời gian TSDB |
| **Ingestion/availability time** | Prometheus/receiver/backend | Dữ liệu có thể truy vấn lúc 10:00:23 | Cho biết dữ liệu đã đến nơi truy vấn hay chưa |
| **Evaluation time** | HTTP `time`, `start/end/step`, hoặc lịch rule | PromQL đánh giá lúc 10:00:30 | Quyết định selector chọn mẫu nào và `time()` trả gì |

Các mốc **không bắt buộc trùng nhau**. Ví dụ batch kết thúc lúc 10:00:05, exporter công bố gauge `batch_last_success_timestamp_seconds=...` tại scrape 10:00:20, và người dùng hỏi lúc 10:00:30. **Giá trị metric** là thời điểm nghiệp vụ 10:00:05; **sample timestamp** có thể là 10:00:20; **evaluation time** là 10:00:30.

```mermaid
flowchart LR
    EV["Sự kiện nghiệp vụ<br/>10:00:05"] --> EX["Exporter tạo response<br/>10:00:20"]
    EX --> SCR["Prometheus scrape / parse<br/>10:00:20"]
    SCR --> ING["TSDB chấp nhận sample<br/>10:00:21"]
    ING --> Q["PromQL đánh giá<br/>10:00:30"]
    CLK["Đồng hồ exporter<br/>có thể lệch"] -. "Nếu exporter gắn timestamp" .-> SCR
    U["time() / timestamp()"] --> Q
```

**Câu hỏi quan trọng:** “đến muộn” là *HTTP scrape bị trễ*, *sample được gắn timestamp cũ*, hay *remote backend mới nhận được sample sau thời gian dài*? Ba tình huống cần ba cách chẩn đoán khác nhau.

## 3. Ví dụ thực tế: event timestamp khác sample timestamp

Giả sử một batch job lần đầu hoàn thành lúc **10:00:05 UTC**. Exporter công bố:

```text
# HELP batch_runs_total Number of completed batch runs
# TYPE batch_runs_total counter
batch_runs_total{result="success"} 1

# HELP batch_last_success_timestamp_seconds Unix time of last success
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds 1765015205
```

Hai dòng metric trên **không có trường timestamp của sample** ở cuối. Khi Prometheus scrape thành công tại 10:00:20, sample thường mang timestamp của lần scrape. Giá trị `1765015205` là **một con số Gauge có ý nghĩa thời gian nghiệp vụ**, không phải chỉ dẫn TSDB hãy ghi sample vào timestamp đó.

PromQL:

```promql
# Thời điểm đánh giá, đơn vị Unix giây
time()

# Timestamp của sample được selector chọn, đơn vị Unix giây
timestamp(batch_last_success_timestamp_seconds{job="batch"})

# Tuổi của sự kiện nghiệp vụ theo thời điểm đánh giá
time() - batch_last_success_timestamp_seconds{job="batch"}

# Độ cũ của sample đang được dùng, không phải tuổi sự kiện
time() - timestamp(batch_last_success_timestamp_seconds{job="batch"})
```

**Hai phép trừ cuối không tương đương.** Một event có thể đã xảy ra từ 8 giờ trước nhưng sample gauge mô tả nó vẫn được exporter công bố mới mỗi 15 giây. Khi đó **event age ≈ 8 giờ**, còn **sample age ≈ vài giây**.

> Các Unix timestamp trong bài là ví dụ minh họa; đối chiếu từng số cụ thể với đồng hồ UTC nếu dùng để chạy lab. Không lấy một con số epoch bất kỳ rồi diễn giải như giờ địa phương.

## 4. Sample timestamp được gán ở đâu?

Trong mô hình scrape thông thường, exporter chỉ xuất metric name, labels và value; **Prometheus tự gắn sample timestamp**. Đa số instrumentation cho các Counter/Gauge hiện trạng không cần exporter tự gắn timestamp để nói “giá trị đến từ lúc nào”.

Tuy nhiên, định dạng exposition có thể mang **explicit sample timestamp**. Ví dụ định dạng Prometheus text truyền thống:

```text
# Mẫu một giá trị với timestamp explicit, đơn vị mili-giây.
example_temperature_celsius{sensor="rack-1"} 28.5 1765015205000
```

Khi nguồn tự gắn timestamp, không nên giả định nó được Prometheus thay bằng thời điểm scrape. Hành vi phụ thuộc `honor_timestamps` của job.

### Cấu hình `honor_timestamps`

```yaml
scrape_configs:
  - job_name: sensors
    scrape_interval: 15s
    honor_timestamps: true
    static_configs:
      - targets: ["sensor-exporter:9105"]
```

Theo cấu hình Prometheus hiện hành:

- `honor_timestamps: true` (**mặc định**) cho phép sử dụng timestamp có trong scraped samples.
- `honor_timestamps: false` làm Prometheus **bỏ qua timestamp explicit** và dùng thời điểm scrape.
- Nếu exporter không cung cấp explicit timestamp, `honor_timestamps` không biến giá trị Gauge “thời điểm sự kiện” thành timestamp của sample.

Đổi `honor_timestamps` có thể làm thay đổi **ý nghĩa thời gian** của các dữ liệu mới. Không dùng nó để “sửa” một hệ thống chưa phân biệt event timestamp với sample timestamp; trước hết phải biết bên xuất metrics cố ý gắn thời gian vì mục đích gì.

### Đừng nhầm với `honor_labels`

`honor_labels` giải quyết **xung đột nhãn** giữa exporter và target labels, không giải quyết sai đồng hồ. Tên hai field giống nhau nhưng nội dung khác hẳn.

## 5. Dữ liệu đến muộn: ba đường đi thường gặp

### A. Scrape chậm hoặc gián đoạn

Prometheus lịch scrape mỗi 15 giây, nhưng exporter chỉ hoàn tất phản hồi sau 8 giây hoặc timeout. Có thể có samples thưa hơn dự kiến và tăng thời gian scrape. Quan sát:

```promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
```

`up=1` là HTTP scrape thành công, không có nghĩa dữ liệu nghiệp vụ **mới xảy ra đúng lúc scrape**. Nếu `up=0`, lần scrape thất bại và các series nghiệp vụ của target có thể stale.

### B. Exporter báo một giá trị mới nhưng gắn timestamp cũ

Exporter scrape lúc 10:00:30 nhưng sample có explicit timestamp 09:58:00. Nếu chấp nhận, nó có thể không xuất hiện trong instant query ở 10:00:30 do mẫu quá cũ hoặc đã có sample mới hơn cho cùng series. Nó cũng có thể bị từ chối vì out-of-order hoặc điều kiện TSDB khác.

**Đừng sửa bằng cách ép PromQL tự coi sample cũ là mới.** Điều tra code exporter, nguồn dữ liệu, múi giờ, NTP, timestamp unit và lý do cần explicit timestamps.

### C. Dữ liệu đến remote receiver muộn

Prometheus A đã scrape và lưu local, nhưng remote write queue gặp nghẽn, mất mạng hoặc backend chậm ingest. Khi đó:

- **Local Prometheus A** vẫn có thể query dữ liệu mới.
- **Backend remote** có thể trả đồ thị thiếu đoạn cuối hoặc nhận samples muộn.
- `up` trên Prometheus A có thể bằng 1; scrape **không** phải nguyên nhân.

Xem log và metrics của remote write sender/receiver, queue backlog và lag; so sánh **cùng series, cùng timestamp** ở hai nơi. Không dùng `--query.lookback-delta` trên local Prometheus để sửa việc remote backend chưa ingest.

### Phân biệt “đến muộn” với “mất luôn”

Dữ liệu bị chậm nhưng vẫn còn trong hàng đợi có thể tới muộn sau đó. Dữ liệu **bị từ chối ingest hoặc bị drop** có thể không bao giờ xuất hiện nếu nguồn không retry/replay. Khi điều tra, đối chiếu logs, số samples phát sinh/nhận/lưu, chứ không suy ra từ một biểu đồ rỗng.

## 6. Sai đồng hồ: exporter nhanh/chậm so với Prometheus

Môi trường nhiều node/cluster có nhiều đồng hồ vật lý. Nếu NTP/chrony bị lỗi, VM pause/resume, máy sửa thời gian thủ công hoặc đơn vị timestamp sai, samples với timestamp explicit có thể lệch so với đồng hồ server.

| Tình trạng | Dấu hiệu có thể thấy | Cách suy luận |
| --- | --- | --- |
| Đồng hồ exporter **nhanh** | Sample explicit ở tương lai, `time() - timestamp(metric)` âm hoặc bị ingest từ chối | Kiểm tra đồng hồ và timestamp của nguồn |
| Đồng hồ exporter **chậm** | Sample explicit quá cũ, instant query thiếu hoặc chỉ thấy giá trị cũ | Kiểm tra NTP và sample freshness |
| Lẫn **giây/mili-giây** | Timestamp xa quá khứ hoặc tương lai nhiều bậc | Kiểm tra format exposition/API |
| Sai **timezone khi nhập thời gian** | Graph lệch vài giờ dù sample hợp lệ | Dùng UTC RFC3339 hoặc offset rõ ràng |
| Đồng hồ Prometheus sai | `time()`/evaluation time và metadata thời gian đều lệch | Kiểm tra NTP trên Prometheus host và các replica |

### Chẩn đoán với metric thời gian host

Node Exporter trên Linux thường xuất Gauge:

```promql
node_time_seconds{job="node"}
```

So sánh timestamp **của sample** với giá trị đồng hồ host được exporter đo:

```promql
timestamp(node_time_seconds{job="node"})
-
node_time_seconds{job="node"}
```

Giá trị dương có thể chỉ host exporter **chậm hơn** timestamp scrape; âm có thể chỉ host **nhanh hơn**. Đây là **ước lượng**, còn sai số do thời điểm collector lấy số, scrape timestamp, mạng và xử lý. Không sử dụng một mẫu như phép đo NTP chính xác tuyệt đối.

Để kiểm tra bằng hệ điều hành, đo NTP/chrony trên cả Prometheus và exporter:

```bash
date -u
timedatectl status
chronyc tracking
```

`chronyc` chỉ có nếu hệ thống cài chrony; hệ thống dùng `systemd-timesyncd` hoặc dịch vụ khác cần công cụ tương ứng. Trên Kubernetes, container thường dùng đồng hồ của node nền tảng, vì vậy phải kiểm tra **node host** chứ không chỉ múi giờ hiển thị trong container.

### Đơn vị thời gian: một lỗi nhỏ, hậu quả lớn

| Nơi dùng | Đơn vị thường gặp |
| --- | --- |
| Giá trị metric `*_timestamp_seconds` | Unix **giây** |
| `time()`, `timestamp(v)` trong PromQL | Unix **giây** |
| `time` của HTTP API | RFC3339 hoặc Unix **giây** |
| Timestamp của Prometheus text exposition truyền thống | Unix **mili-giây** |
| Nhiều JSON/JavaScript API ngoài Prometheus | Có thể dùng **mili-giây**, cần kiểm tra contract |

Không lấy `Date.now()` từ JavaScript (mili-giây) đưa thẳng vào `time() - my_last_event_timestamp_seconds` mà không chia 1.000 khi tạo giá trị metric.

## 7. Out-of-order, too-old, duplicate và future samples

Mỗi sample có danh tính **metric name + toàn bộ labels** và một timestamp. Với cùng series, TSDB cần quản lý thứ tự thời gian nhất quán.

Ví dụ một receiver thấy:

```text
Đã ingest:
  api_requests_total{instance="a"} @ 10:00:30 = 150

Đến sau:
  api_requests_total{instance="a"} @ 10:00:10 = 148
```

Sample thứ hai mang timestamp **cũ hơn sample đã ghi**. Với cấu hình TSDB thông thường không cho dữ liệu out-of-order, sample có thể bị từ chối. Nếu cùng timestamp nhưng **khác value**, cũng có thể bị từ chối vì xung đột; không tự động “chọn số mới nhất”.

Các loại lỗi ingest cần phân biệt:

| Loại | Ví dụ | Hành động điều tra |
| --- | --- | --- |
| Out-of-order | Timestamp của sample mới đến trước timestamp cuối của series | Kiểm tra explicit timestamps, nhiều writer, queue/replay |
| Duplicate timestamp / conflicting sample | Cùng timestamp, cùng series, value khác | Kiểm tra hai exporter gắn cùng labels hoặc nguồn gửi trùng |
| Too old/out of bounds | Timestamp nằm ngoài giới hạn có thể ingest vào TSDB | Kiểm tra backfill, retention/block và cấu hình |
| Too far in the future | Timestamp vượt giới hạn thời gian của receiver | Kiểm tra đơn vị, clock skew, logic event time |

**Không nhất thiết lỗi ingestion làm `up=0`.** Một endpoint có thể phản hồi HTTP hợp lệ nhưng một số samples bị từ chối trong quá trình append; cần xem log và metrics ingest/TSDB tương ứng. Tương tự, một phần dữ liệu bị từ chối không có nghĩa toàn bộ scrape thành công về mặt nghiệp vụ.

### Cấu hình chấp nhận sample out-of-order — chỉ khi có nhu cầu

Với phiên bản Prometheus hỗ trợ, một cấu hình runtime TSDB có thể cho phép ingest samples muộn trong cửa sổ:

```yaml
storage:
  tsdb:
    out_of_order_time_window: 30m
```

Theo tài liệu hiện hành, mặc định cửa sổ này là **`0s`**. Khi đặt giá trị dương, một sample out-of-order/out-of-bounds có thể được nhận nếu timestamp còn nằm trong **cửa sổ so với `TSDB.MaxTime`** theo quy tắc TSDB, không phải mọi sample quá khứ đều được chấp nhận.

**Đây không phải cấu hình nên bật tùy tiện cho mọi scrape job.** Chấp nhận dữ liệu đến muộn có chi phí lưu trữ/compaction và rủi ro vận hành; nó không sửa timestamp sai đơn vị, hai nguồn khác nhau bị gộp labels, dữ liệu tương lai hoặc tất cả trường hợp duplicate. Trước tiên nên sửa nguồn timestamp, ổn định đường ingest và kiểm tra phiên bản, rồi mới cân nhắc cửa sổ đủ hẹp có cơ sở đo đạc.

## 8. Lookback: vì sao instant query có thể dùng sample cũ?

Instant selector chọn sample phù hợp **tại hoặc trước thời điểm đánh giá**, trong **lookback period** và chưa stale. Trên Prometheus thông thường, lookback mặc định là **5 phút**; có thể cấu hình bằng `--query.lookback-delta` hoặc tham số `lookback_delta` của HTTP query.

Ví dụ:

```text
Các sample của metric gauge:
  10:00:00  backlog=12
  10:00:15  backlog=10
  10:00:30  backlog=9

Không còn sample mới; giả định chưa có stale marker.

Instant query tại 10:03:00:
  backlog có thể vẫn trả 9 vì sample 10:00:30 còn trong lookback.

Instant query tại 10:07:00:
  backlog thông thường trả rỗng vì sample cuối quá cũ.
```

**Quan trọng:** ví dụ giả định **không có stale marker**. Với scrape job thông thường, Prometheus đánh dấu series stale khi target/metric biến mất, nên instant query có thể trả rỗng **sớm hơn mốc hết lookback**. Không kết luận từ “lookback 5 phút” rằng exporter down vẫn luôn có dữ liệu cũ trong đúng năm phút.

### Phân biệt query timestamp và sample timestamp

```promql
# Timestamp mà PromQL đang đánh giá, scalar
time()

# Timestamp của sample được selector dùng, instant vector
timestamp(node_memory_MemAvailable_bytes{job="node"})

# Độ cũ của sample tại evaluation time
time() - timestamp(node_memory_MemAvailable_bytes{job="node"})
```

Nếu instant selector vẫn có sample, biểu thức cuối cho khoảng cách theo giây. Nhưng nếu metric đã stale/vắng mặt, **biểu thức cũng rỗng**, không tự tạo một giá trị “độ cũ vô hạn”. Cần cảnh báo riêng cho `up` và thiếu target/series.

## 9. Staleness: series ngừng tồn tại khác giá trị 0

Khi một scrape thành công **không còn trả metric đã từng có**, hoặc target/rule ngừng trả series, Prometheus có cơ chế đánh dấu **stale**. Với target bị xóa khỏi service discovery, các series của target đó cũng sẽ hết hiệu lực; thời điểm marker được ghi có thể phụ thuộc tình huống và phiên bản.

| Tình huống | Giá trị `up` | Metric ứng dụng |
| --- | --- | --- |
| Target còn, scrape thành công, Counter ở 0 | `up=1` | Có series Counter bằng 0 nếu được công bố |
| Target còn, scrape thất bại | `up=0` | Không có sample nghiệp vụ mới; có thể stale |
| Target bị loại khỏi discovery | `up` có thể không còn trong instant query | Các series cũ trở nên stale |
| Metric chỉ xuất sau sự kiện đầu | `up=1` | Metric vắng mặt dù scrape thành công |
| Exporter gắn timestamp explicit | `up` vẫn phản ánh scrape | Cách marker/giữ mẫu cũ phụ thuộc cấu hình staleness |

Stale marker là cơ chế nội bộ để PromQL biết không nên coi một sample trước đó là giá trị hiện tại. **Các range selectors thông thường bỏ qua stale markers** khi lấy samples; điều đó tạo ra một bẫy: biểu thức `rate(metric[5m])` vẫn có thể dùng **những mẫu lịch sử còn trong cửa sổ** một thời gian ngắn ngay cả khi instant selector `metric` không còn trả series.

### Exporter có explicit timestamps: hành vi khác

Prometheus hiện có tùy chọn:

```yaml
scrape_configs:
  - job_name: legacy-explicit-timestamps
    honor_timestamps: true
    track_timestamps_staleness: true
    static_configs:
      - targets: ["legacy-exporter:9200"]
```

Theo tài liệu cấu hình:

- `track_timestamps_staleness` mặc định **`false`**.
- Khi đặt `true`, Prometheus theo dõi staleness cho các samples có explicit timestamps; khi metric biến mất hoặc target down, stale marker được ghi theo hành vi được hỗ trợ.
- Nếu giữ mặc định `false`, exporter tự gắn timestamps có thể có hành vi giữ giá trị cũ theo lookback khác với metric scrape thông thường.

Không bật tùy chọn này chỉ để “làm trống Graph nhanh hơn” mà chưa xác định chính xác contract của exporter, phiên bản server và cách samples explicit được gửi.

## 10. Khoảng trống dữ liệu trên Graph: nguyên nhân và hình dạng

| Hình dạng/triệu chứng | Nguyên nhân có thể | Kiểm tra ban đầu |
| --- | --- | --- |
| Đường phẳng kéo dài rồi biến mất | Selector giữ sample cũ đến lookback; không có stale marker trước đó | `time()-timestamp(metric)`, config timestamp |
| Đường đứt ngay sau target down | Staleness hoặc không có sample tại mốc query | `up`, Targets, logs |
| Chỉ vài điểm rời rạc | Scrape thưa, query step và range không phù hợp | `scrape_interval`, `step`, `count_over_time` |
| Biểu đồ Counter đột ngột giảm | Process restart hoặc hai nguồn trùng labels; không nhất thiết missing | `resets()`, `process_start_time_seconds`, target identity |
| CPU/RAM bằng 0 bất thường | Dashboard ép null thành 0 hoặc metric là 0 thật | Query Table, xem raw series và Graph |
| Một replica mất nhưng aggregate còn số | `sum` gộp các replica còn sống | `up` từng instance, so sánh số target |
| Local Prometheus có, remote backend thiếu | Remote write/receiver ingest trễ | Queue/lag, kết nối backend |
| Dữ liệu bị dịch nhiều giờ | Sai timezone hoặc explicit timestamp | RFC3339 UTC, `timestamp(metric)`, NTP |

### Vì sao `sum(...)` có thể che một replica mất?

Giả sử hai replica cùng phục vụ requests; một replica biến mất. Biểu thức:

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

có thể vẫn trả một số từ replica còn lại, hoặc thậm chí tạm thời từ samples cũ còn nằm trong range. Không có gì trong biểu thức tự chứng minh đủ số replica. Cần giám sát **target availability** và **số lượng target kỳ vọng** độc lập với throughput tổng.

## 11. Cửa sổ `rate()` và `increase()` nhạy thế nào với missing scrapes?

Giả sử Counter tăng đều, Prometheus dự định scrape 15 giây/lần:

| Thời điểm | Giá trị Counter kỳ vọng | Sample thực tế có? |
| --- | ---: | --- |
| 10:00:00 | 100 | Có |
| 10:00:15 | 115 | Có |
| 10:00:30 | 130 | **Không** (scrape lỗi) |
| 10:00:45 | 145 | Có |
| 10:01:00 | 160 | Có |

Ở query 10:01:00:

```promql
rate(http_requests_total{job="api"}[1m])
increase(http_requests_total{job="api"}[1m])
count_over_time(http_requests_total{job="api"}[1m])
```

Range selector `[1m]` tại 10:01:00 lấy samples có timestamp trong **`(10:00:00, 10:01:00]`**, nên raw samples thường là 10:00:15, 10:00:45 và 10:01:00. Mẫu đúng 10:00:00 **không được chọn** bởi range selector thường.

`rate()`:

- Nhận **range vector** và trả tốc độ trung bình **đơn vị/giây**.
- Xử lý counter reset theo samples quan sát được.
- Có **ngoại suy** về ranh giới cửa sổ theo thuật toán của Prometheus; vì vậy kết quả không nhất thiết bằng phép chia hiệu hai số cuối cho đúng 60 giây.
- Với **một sample hợp lệ** trong cửa sổ, thường không có đủ dữ liệu để tính rate cho series đó.

`increase()` cũng xét counter reset và ngoại suy trên cửa sổ; với Counter chỉ tăng nguyên đơn vị, **kết quả có thể là số thập phân**. Không dùng `increase()` để đếm “chính xác từng request” nếu nguồn đã mất samples/không phủ cửa sổ đầy đủ.

### Một scrape bị mất không nhất thiết xóa toàn bộ xu hướng

Nếu đủ samples trước và sau khoảng trống, `rate()` vẫn có thể trả giá trị, nhưng **độ tin cậy suy luận về biến động ngắn hạn giảm**. Một spike xảy ra và chấm dứt giữa hai samples có thể không được nhìn thấy đầy đủ.

Nếu toàn bộ cửa sổ chỉ còn một sample hoặc không có sample, kết quả có thể rỗng; **đừng bịa rate=0**.

### Khoảng lấy mẫu và khoảng đánh giá là hai thứ khác nhau

`scrape_interval=15s` không bắt buộc `query_range.step=15s`. Nếu Grafana dùng step 1 phút, Prometheus vẫn lấy raw samples mỗi 15 giây nhưng chỉ tính PromQL mỗi 1 phút. Bước quá lớn có thể bỏ qua một dao động 20 giây trong biểu đồ, dù TSDB vẫn còn samples gốc.

## 12. Hàm dùng để điều tra thiếu mẫu

| PromQL | Đầu ra | Ý nghĩa / giới hạn |
| --- | --- | --- |
| `up{job="api"}` | Instant vector | Scrape status hiện được theo dõi; 0 khác vắng mặt |
| `timestamp(metric)` | Instant vector | Timestamp sample được chọn; rỗng nếu series stale/absent |
| `time()-timestamp(metric)` | Instant vector | Độ mới của sample còn được chọn |
| `count_over_time(metric[5m])` | Instant vector | Số raw samples trong cửa sổ cho **mỗi series** |
| `present_over_time(metric[5m])` | Instant vector | 1 nếu series có sample trong cửa sổ; **không bảo đảm đang live** |
| `absent(metric)` | Instant vector / rỗng | 1 nếu selector **không có phần tử nào** tại mốc đánh giá |
| `absent_over_time(metric[10m])` | Instant vector / rỗng | 1 nếu **không có sample nào** trong cả cửa sổ |
| `changes(metric[10m])` | Instant vector | Đếm lần giá trị thay đổi; không đếm số lần scrape lỗi |
| `resets(counter[30m])` | Instant vector | Đếm các reset quan sát được của Counter |
| `avg_over_time(up[15m])` | Instant vector | Tỉ lệ samples scrape có `up=1` trong cửa sổ, không phải SLA availability tuyệt đối |

### Đếm số sample mỗi replica

```promql
count_over_time(up{job="api"}[5m])
```

Một target có 21 samples `up` trong 5 phút còn target khác chỉ có 17 có thể phản ánh lịch scrape, thời điểm bắt đầu/kết thúc hoặc thiếu dữ liệu. **Số samples không tự nói bao nhiêu lần scrape thành công**: `up=0` vẫn là một sample của metric `up`.

Đếm số lần scrape thành công được **quan sát** trong cửa sổ:

```promql
sum_over_time(up{job="api"}[5m])
```

Điều này cộng các giá trị 0/1 đã ghi nhận, không cho biết số lần *lẽ ra* phải scrape nếu toàn bộ job hoặc Prometheus bị gián đoạn. Cần đối chiếu số lần kỳ vọng và số target.

### Kiểm tra freshness của một metric được yêu cầu

```promql
time() - timestamp(api_requests_total{job="api"})
```

Biểu thức trả độ cũ theo **từng series đã hiện diện**; nếu cả metric biến mất, kết quả **rỗng**, nên alert so sánh `> 60` có thể **không firing**. Kết hợp một phép kiểm tra thiếu metric, ví dụ `absent(...)` (toàn job) hoặc join với `up` theo target.

## 13. Tách ba tình huống: scrape lỗi, metric vắng mặt và target biến mất

Một pipeline muốn cảnh báo đúng không thể chỉ dựa vào một biểu thức duy nhất.

### A. Target được theo dõi nhưng scrape thất bại

```promql
up{job="api"} == 0
```

### B. Target scrape được nhưng thiếu metric bắt buộc

Giả sử contract yêu cầu **mỗi instance** luôn xuất ít nhất một series `api_requests_total`:

```promql
(up{job="api"} == 1)
unless on (job, instance)
api_requests_total{job="api"}
```

Đây là kiểm tra **có tồn tại metric** theo mỗi target, không kiểm tra từng cặp `route,status` cụ thể. Chỉ áp dụng nếu nghiệp vụ thật sự yêu cầu metric luôn được pre-initialize; nếu Counter chỉ tạo sau request đầu tiên, mất series chưa chắc là lỗi.

### C. Không còn target `up` nào cho job

```promql
absent(up{job="api"})
```

Hàm `absent` trả 1 nếu **toàn bộ selector rỗng**; nếu một trong mười replica còn hiện diện, nó không phát hiện chín replica đã mất. Với số replica tối thiểu cố định, có thể kiểm tra:

```promql
(count(up{job="api"}) or vector(0)) < 3
```

Ví dụ này yêu cầu ít nhất ba targets đang được **theo dõi**, bất kể đang UP hay DOWN. Chỉ dùng ngưỡng cố định nếu hệ thống thật có hợp đồng replica tương ứng; với autoscaling, nên lấy desired replicas từ orchestrator.

## 14. Rule evaluation có thể “đến trước dữ liệu” không?

Có. Recording/alerting rules được đánh giá theo chu kỳ. Nếu scrape hoàn tất ngay **sau** thời điểm rule chạy, hoặc samples đến từ receiver/collector theo batch, rule có thể đánh giá **khi dữ liệu mới chưa hiện diện**.

```text
10:00:00  Rule evaluation bắt đầu
10:00:02  Scrape mới hoàn tất và sample được ingest

Rule tại 10:00:00 chưa nhìn thấy sample được ingest lúc 10:00:02.
```

Hệ quả:

- Recording rule có thể không tạo sample đúng kỳ hoặc trả kết quả dựa trên samples cũ hơn.
- Alerting rule có thể chậm phát hiện, chuyển trạng thái không như kỳ vọng, hoặc không có đầu ra ở một kỳ.
- Đường biểu đồ dựa vào recording rule có thể có **khoảng trống**, dù metric nguồn có dữ liệu sau đó.

### `query_offset` cho rule group

Prometheus hỗ trợ dịch **thời điểm đánh giá rule** về quá khứ để dành thời gian cho dữ liệu đến:

```yaml
groups:
  - name: delayed-stream-data
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:processed_events:rate5m
        expr: |
          sum by (job) (
            rate(processed_events_total{job="stream"}[5m])
          )
```

`query_offset: 1m` có nghĩa rule được đánh giá ở **thời gian quá khứ một phút**, giúp dữ liệu batch muộn có thêm cơ hội đến trước mốc được truy vấn. Có thể đặt mặc định `global.rule_query_offset` trong các phiên bản hỗ trợ.

**Đánh đổi:** kết quả rule **kém thời gian thực hơn**; alert có thể phát hiện sự cố trễ hơn. Không áp dụng offset lớn cho các cảnh báo “target hiện đang down” nếu cần phản hồi nhanh. Thiết kế **nhóm rule riêng** cho nguồn ingest chậm, nhóm alert scrape availability riêng, rồi kiểm tra trạng thái thực tế.

`query_offset` không biến samples bị từ chối ingest thành hợp lệ, không sửa sai đồng hồ, và không làm dữ liệu remote receiver đang mất kết nối xuất hiện thần kỳ.

### Rule group chạy quá chậm cũng tạo gap

Nếu một rule evaluation kéo dài qua thời điểm đáng lẽ chạy lần tiếp theo, Prometheus có thể bỏ qua iteration. Self-metric:

```promql
rule_group_iterations_missed_total
```

cho phép quan sát số lần rule group bị missed. Tên nhãn cụ thể phụ thuộc phiên bản và nhóm rule. Điều tra tải CPU/query, cardinality, `evaluation_interval` và log trước khi chỉ kéo dài interval.

## 15. Alerting: tránh báo sai khi thiếu dữ liệu hoặc độ trễ lớn

Ví dụ một API có job `api`, cần ba loại cảnh báo riêng:

```yaml
groups:
  - name: api-observability-health
    interval: 30s
    rules:
      - alert: ApiScrapeDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Scrape thất bại: {{ $labels.instance }}"

      - alert: ApiNoDiscoveredTargets
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không có target nào của job api"

      - alert: ApiRequiredMetricMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          api_requests_total{job="api"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Thiếu Counter bắt buộc trên {{ $labels.instance }}"
```

Các alerts này chỉ chạy khi **Prometheus và rule evaluation còn hoạt động**. Với trường hợp Prometheus ngừng hoạt động hoàn toàn, phải có hệ thống giám sát ngoài hoặc mô hình HA phù hợp.

### Cảnh báo dữ liệu sự kiện nghiệp vụ đến muộn

Giả sử pipeline cập nhật gauge thời điểm xử lý thành công cuối:

```promql
(time() - pipeline_last_success_timestamp_seconds{job="batch"}) > 900
```

Biểu thức phát hiện **lần thành công cuối đã cách hơn 15 phút**. Nó không kiểm tra scrape freshness. Nếu pipeline chưa từng thành công và gauge **không tồn tại**, biểu thức rỗng. Cần có một hợp đồng riêng cho trường hợp “chưa từng thành công”, ví dụ Counter khởi tạo `pipeline_runs_total{result="success"}=0` và điều kiện theo thời gian khởi động/lịch chạy.

**Đừng gán timestamp 0 cho mọi pipeline chưa chạy** rồi nhận “đã quá hạn từ năm 1970”; dùng biểu diễn rõ trạng thái chưa từng có sự kiện.

### `for` và khoảng trống

Một alert có `for: 5m` cần biểu thức trả điều kiện phù hợp **qua các kỳ đánh giá**. Nếu thiếu mẫu làm biểu thức **rỗng** giữa chừng, trạng thái pending có thể bị gián đoạn/reset; đừng mặc định `for` luôn tính thời gian theo đồng hồ thực kể cả khi expression không trả series.

Nếu cần tránh rung chuông do khoảng trống ngắn sau khi alert firing, `keep_firing_for` (ở phiên bản hỗ trợ) là một lựa chọn có kiểm soát; nó **không thay thế** kiểm tra thiếu dữ liệu và có thể giữ alert khi điều kiện đã hết. Đánh giá kỹ chính sách cảnh báo trước khi bật.

## 16. Grafana và Prometheus UI: chọn thời gian để không tự tạo gap

### Instant query khác range query

- `/api/v1/query` đánh giá một biểu thức **ở một mốc thời gian**.
- `/api/v1/query_range` đánh giá biểu thức ở nhiều mốc `start + n × step`.
- `step` là độ phân giải **kết quả query**, không phải `scrape_interval` hay khoảng dữ liệu gốc.
- `metric[5m]` là **range selector của PromQL**, không đồng nghĩa HTTP `query_range`.

Với một biểu thức:

```promql
rate(api_requests_total{job="api"}[5m])
```

instant query tính tốc độ tại một mốc; range query tính lại ở nhiều mốc để vẽ đồ thị.

### Nếu bước hiển thị lớn hơn khoảng mất dữ liệu

Một gap 20 giây có thể khó nhìn thấy trên biểu đồ 7 ngày với `step=10m`. Điều này không có nghĩa TSDB chưa từng có gap; người vận hành có thể:

1. Thu hẹp time range quanh thời điểm sự cố.
2. Giảm `step` để tăng số bước đánh giá.
3. Dùng raw metric `up` hoặc các phép `min_over_time(up[...])` có cửa sổ phù hợp để tìm thất bại ngắn.
4. Kiểm tra target logs và scrape timestamps nếu đồ thị vẫn mơ hồ.

**Cẩn thận:** `min_over_time(up[10m])` có thể trả 0 nếu có ít nhất một mẫu `up=0` trong cửa sổ, nhưng nếu target biến mất hoàn toàn và không có sample nào, nó **rỗng**, không phải 0.

### Đừng điền null thành zero vô điều kiện

| Metric | Khi mất dữ liệu nên hiển thị | Khi có giá trị 0 thật |
| --- | --- | --- |
| Request rate | `No data`/gap, kèm `up` | Khi Counter hợp lệ và rate thực sự bằng 0 |
| CPU usage | `No data`/gap | Khi Gauge/đại lượng tính được thật sự về 0 |
| Queue length | `No data` nếu chưa đo được queue | 0 nếu queue đã được đo và trống |
| Last success timestamp | Chưa từng có sự kiện hoặc metric bị thiếu | 0 **không** phải timestamp “chưa chạy” |
| `up` | Thiếu target hoặc không có series | 0 nếu target vẫn tồn tại nhưng scrape thất bại |

Các phép “connect nulls”, “null as zero”, “last non-null” trong Grafana có thể giúp trình bày ở một số nghiệp vụ, nhưng phải được **ghi chú rõ ý nghĩa**. Không dùng chúng để che cảnh báo về scrape, staleness hoặc đồng hồ lệch.

## 17. Quy trình điều tra có thể lặp lại

```mermaid
flowchart TD
    A["Grafana / PromQL rỗng hoặc lệch thời gian"] --> B{"Target vẫn hiện trong Targets?"}
    B -->|Không| C["Kiểm tra discovery, relabeling,<br/>số replica kỳ vọng"]
    B -->|Có| D{"up == 1?"}
    D -->|Không| E["Scrape lỗi: DNS, TLS, auth,<br/>timeout, exporter, network"]
    D -->|Có| F{"Metric có trong /metrics?"}
    F -->|Không| G["Kiểm tra instrumentation,<br/>label và điều kiện khởi tạo"]
    F -->|Có| H["So sánh timestamp(metric),<br/>time(), explicit timestamp"]
    H --> I{"Sample timestamp hợp lý?"}
    I -->|Không| J["Kiểm tra NTP, unit, exporter,<br/>out-of-order/too-old logs"]
    I -->|Có| K["Kiểm tra range/step/lookback,<br/>staleness, remote lag và rule delay"]
```

### Các bước thực tế

**Bước 1 — Xác định phạm vi lỗi.** Một instance, toàn job, chỉ một metric hay mọi metrics? Local Prometheus hay chỉ backend remote/Grafana?

**Bước 2 — Kiểm tra target.**

```promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
```

Mở **Status → Targets**, ghi lại `lastScrape` và `lastError`; ở môi trường container/Kubernetes, kiểm tra DNS và port từ **nơi Prometheus chạy**, không chỉ laptop.

**Bước 3 — Kiểm tra timestamp.**

```promql
time() - timestamp(api_requests_total{job="api"})
```

So sánh với:

```promql
time() - timestamp(up{job="api"})
```

Nếu `up` mới nhưng metric nghiệp vụ cũ, nghi ngờ exporter gắn explicit timestamp, instrumentation không cập nhật, hoặc metric không còn được xuất. Nếu cả hai đều rỗng, có thể thiếu target hoặc selector sai.

**Bước 4 — Kiểm tra dãy mẫu.**

```promql
count_over_time(api_requests_total{job="api"}[15m])
present_over_time(api_requests_total{job="api"}[15m])
resets(api_requests_total{job="api"}[15m])
```

Kiểm tra Prometheus UI ở **Table** và **Graph**, chú ý khoảng thời gian và nhãn. `present_over_time=1` chỉ có nghĩa từng có sample trong 15 phút, không đủ để kết luận endpoint đang live.

**Bước 5 — Kiểm tra luồng ingest.** Xem Prometheus logs/receiver logs, lỗi duplicate/out-of-order/too-old/future, số samples scrape được so với samples vào TSDB, và metrics hàng đợi remote write nếu có.

**Bước 6 — Kiểm tra đồng hồ và nơi đặt timestamp.** So sánh NTP, source time, timestamp field trong exposition, các đơn vị giây/mili-giây, `honor_timestamps` và `track_timestamps_staleness`.

**Bước 7 — Kiểm tra query/rules.** Đối chiếu `time`, `start/end/step`, `lookback_delta`, `offset`, `rule_query_offset` và số lần rule evaluation missed. Thay đổi một yếu tố mỗi lần, ghi lại before/after.

**Bước 8 — Khôi phục và theo dõi.** Sửa nguồn timestamp/mạng, xem sau nhiều chu kỳ scrape và rule evaluation, xác nhận cảnh báo thiếu dữ liệu đã clear theo logic; tránh đánh dấu “đã sửa” chỉ vì dashboard hết rỗng.

## 18. Lab đọc dữ liệu giả định: vì sao đồ thị có thể đánh lừa?

Giả sử ứng dụng có Counter `orders_processed_total{instance="worker-1"}`. Prometheus scrape 15 giây/lần và query tại 10:01:00.

```text
10:00:00  100  (scrape thành công)
10:00:15  105  (scrape thành công)
10:00:30   --  (scrape timeout)
10:00:45   --  (scrape timeout)
10:01:00  130  (scrape thành công)
```

### Câu hỏi A: `up` có gì?

Nếu target vẫn được discovery theo dõi, `up` thường có sample `1,1,0,0,1` cho các lần scrape tương ứng. Vì vậy Graph `up` có thể hiển thị hai điểm 0 dù Counter không xuất samples ở hai lượt lỗi.

### Câu hỏi B: `rate(counter[30s])` tại 10:01:00 có dữ liệu không?

Khoảng `(10:00:30, 10:01:00]` chỉ có sample Counter lúc 10:01:00; **không đủ hai samples**. Kết quả `rate()` thường rỗng dù Counter tại 10:01:00 có giá trị 130.

### Câu hỏi C: `rate(counter[2m])` có thể có dữ liệu không?

Có, nếu cửa sổ còn chứa đủ các samples 10:00:00, 10:00:15 và 10:01:00, đồng thời các mẫu hợp lệ. `rate` có thể ước tính tốc độ qua khoảng trống bằng ngoại suy; độ tin cậy với biến động ngắn hạn giảm.

### Câu hỏi D: Có thể khẳng định trong hai lượt scrape lỗi không có đơn hàng nào được xử lý?

**Không.** Counter tăng từ 105 lên 130 khi exporter trở lại, nhưng không biết chính xác bao nhiêu event rơi vào từng khoảng 15 giây bị mất. Missing scrape không đồng nghĩa traffic=0.

### Câu hỏi E: Mọi sample đều có cùng timestamp nguồn không?

Nếu exporter không gắn explicit timestamp, mỗi sample có timestamp của scrape tương ứng. Nếu exporter **tự đặt timestamp của sự kiện nghiệp vụ** cho Counter mỗi lần, có thể tạo hàng loạt vấn đề out-of-order/staleness; cần tách **timestamp sự kiện** thành Gauge có ý nghĩa riêng.

## 19. Bài tập tình huống có đáp án

### Bài 1 — Độ tuổi sample và độ tuổi sự kiện

**Đề:** Worker xử lý cuối lúc 09:00; exporter vẫn scrape thành công và công bố `job_last_success_timestamp_seconds=09:00` lúc 10:00. Hai giá trị `time()-timestamp(metric)` và `time()-metric` gần bằng bao nhiêu?

**Đáp án:** Độ tuổi **sample** gần vài giây/không đáng kể nếu scrape mới; độ tuổi **sự kiện** khoảng 1 giờ. Không coi timestamp Gauge là sample timestamp.

### Bài 2 — Vì sao `up=1` mà metric rỗng?

**Đề:** Exporter trả HTTP 200 và `up=1`, nhưng Counter bắt buộc không xuất hiện.

**Đáp án:** Metric có thể chưa được khởi tạo, bị lọc trước ingest, đổi tên/nhãn hoặc có explicit timestamp gây lệch thời gian/từ chối ingest. Đọc `/metrics`, kiểm tra timestamp và metric relabeling, không chỉ nhìn `up`.

### Bài 3 — Đồng hồ nhanh 10 phút

**Đề:** Exporter gắn explicit sample timestamp nhanh hơn đồng hồ Prometheus 10 phút.

**Đáp án:** Query tại “hiện tại” có thể không thấy sample tương lai; receiver có thể từ chối nếu vượt giới hạn ingest. Kiểm tra NTP và đơn vị timestamp, sửa nguồn. Không tăng `lookback_delta` vì nó chỉ tìm về quá khứ.

### Bài 4 — Scrape thất bại và query range

**Đề:** Trong khoảng `[5m]` có hai samples trước khi target down, còn instant selector metric hiện tại rỗng. `rate(metric[5m])` có bắt buộc rỗng không?

**Đáp án:** Không nhất thiết. Range selectors thông thường bỏ qua stale markers và vẫn có thể lấy hai samples lịch sử, để `rate()` tính tốc độ theo cửa sổ. Đó không chứng minh target đang phục vụ lúc query.

### Bài 5 — Clock drift hay timezone?

**Đề:** Grafana thể hiện dữ liệu lệch đúng 7 giờ, nhưng `time()-timestamp(up)` chỉ vài giây.

**Đáp án:** Nhiều khả năng là vấn đề hiển thị timezone/định dạng thời gian hơn là mất scrape; kiểm tra UTC RFC3339, timezone của dashboard và cách đổi Unix timestamp. Nếu metric **giá trị** là timestamp sai múi giờ, cần kiểm tra exporter nữa.

### Bài 6 — Remote backend không có đoạn cuối

**Đề:** Local Prometheus có samples đến 10:00, remote backend chỉ có đến 09:55. `up=1` tại local.

**Đáp án:** Kiểm tra remote write queue/lag, receiver ingest, retry và lỗi mạng/quota. Chưa đủ cơ sở nói lỗi ở exporter; local scrape dường như vẫn hoạt động.

### Bài 7 — Out-of-order window có giải quyết mọi vấn đề không?

**Đề:** Bật `out_of_order_time_window: 30m` rồi kỳ vọng nhận được mọi sample ghi nhầm timestamp năm trước.

**Đáp án:** Không. Cửa sổ có giới hạn tương đối so với thời gian TSDB; mẫu rất cũ có thể bị từ chối. Đồng hồ và timestamp sai đơn vị phải sửa ở nguồn.

### Bài 8 — Recording rule bị chậm

**Đề:** Rule chạy 10:00:00; metric thường được ingest 10:00:07 sau scrape. Rule hay lấy dữ liệu chưa mới.

**Đáp án:** Xem chu kỳ scrape/evaluation và độ trễ thực; cân nhắc `query_offset` cho nhóm rules chịu ingest chậm, ví dụ offset trên 7 giây có dự phòng, đồng thời chấp nhận độ trễ hiển thị/alert. Không áp dụng bừa cho alert cần phát hiện downtime ngay.

### Bài 9 — Alert missing metric nhưng selector rỗng

**Đề:** Rule `time()-timestamp(api_requests_total)>60` không firing khi metric biến mất.

**Đáp án:** Vì cả vế trái trở thành vector rỗng. Kết hợp `absent(...)` hoặc `up unless metric` theo target để phát hiện thiếu metric, cùng cảnh báo scrape.

### Bài 10 — Tăng `step` có “sửa” khoảng trống không?

**Đề:** Đồ thị 7 ngày bị thiếu vài đoạn 1 phút. Tăng `step` lên 1 giờ làm Graph trông liền mạch.

**Đáp án:** Không. Có thể chỉ làm mất độ phân giải nên không nhìn thấy gap. Kiểm tra raw samples và `up` với time range hẹp; không dùng step lớn để kết luận hệ thống không từng gián đoạn.

## 20. Checklist vận hành khi gặp sai lệch thời gian

1. Đã phân biệt **event time, sample timestamp, ingestion time và evaluation time**?
2. Counter/Gauge nghiệp vụ có đang **gắn explicit sample timestamp** khi không cần không?
3. `honor_timestamps` và `track_timestamps_staleness` có đúng với contract exporter/phiên bản?
4. Đồng hồ Prometheus, exporter, receiver và các node đã đồng bộ NTP chưa?
5. Có nhầm **Unix giây với mili-giây** hoặc UTC với timezone địa phương?
6. Khi sample quá cũ/tương lai, đã kiểm tra logs **out-of-order/too-old/future/duplicate**?
7. Có hiểu cửa sổ out-of-order TSDB **không phải** một cơ chế sửa mọi timestamp sai?
8. `up=0`, target biến mất, metric vắng mặt và sample Gauge bằng 0 đã được phân biệt?
9. Đã kiểm tra **sample freshness** bằng `timestamp(metric)` và thời điểm query bằng `time()`?
10. Cửa sổ `rate()` có đủ samples sau lần scrape bị lỡ? `step` có phù hợp mục tiêu vẽ?
11. Dữ liệu có mặt ở local Prometheus nhưng **chưa đến remote backend** không?
12. Có cảnh báo riêng cho scrape failure, missing target và metric bắt buộc?
13. Có quy định metric nào bắt buộc khởi tạo từ startup, metric nào chỉ xuất sau sự kiện?
14. Đã kiểm tra rule `query_offset`, thời gian đánh giá, missed iterations và đánh đổi độ trễ alert?
15. Grafana có vô tình “null as zero”, nối gap hoặc lấy last non-null thành tình trạng hiện tại không?
16. Có giảm time range/step để điều tra **đúng đoạn sự cố**, thay vì chỉ xem biểu đồ tổng hợp rộng?
17. Nếu thay timestamp/relabeling, đã đánh giá khả năng **series identity, staleness và retention** bị ảnh hưởng?
18. Đã sửa ở **nguồn sai** (đồng hồ, code, scrape, receiver) thay vì chỉ che triệu chứng bằng PromQL?

**Tổng kết:** Kết quả PromQL không chỉ phụ thuộc giá trị metric mà còn phụ thuộc **khi nào sample được gắn timestamp, lúc nào nó được ingest và mốc truy vấn đang hỏi**. Dữ liệu đến muộn, sai đồng hồ hoặc khoảng trống scrape có thể tạo series rỗng, biểu đồ bị đứt, `rate()` không ổn định và cảnh báo bỏ sót sự cố. Muốn vận hành Prometheus tin cậy, phải kiểm tra đồng thời **đường scrape/ingest**, **danh tính và timestamp của series**, **lookback/staleness**, và **quy tắc đánh giá thời gian** của PromQL, Grafana và Alertmanager.

### Tài liệu chính thức tham khảo

- [Prometheus – Querying basics: timestamps, lookback và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Querying functions: time, timestamp, rate, absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Configuration: honor_timestamps, track_timestamps_staleness và TSDB](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Recording rules: query_offset và missed evaluations](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules: for và keep_firing_for](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – HTTP API: instant và range queries](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Storage và WAL](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus – Instrumentation: timestamps, not time since](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Sử dụng Prometheus làm OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)
