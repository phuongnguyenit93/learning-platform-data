# Gửi lại, áp lực ngược và giới hạn phục hồi khi bên nhận gián đoạn

## 1. Bối cảnh: Prometheus vẫn scrape nhưng remote storage thiếu dữ liệu

Giả sử Prometheus ở cụm Kubernetes production thu thập HTTP metrics của dịch vụ `checkout` mỗi 15 giây, lưu dữ liệu cục bộ để trực ca và dùng `remote_write` gửi time series tới kho metrics dài hạn. Bên nhận gặp sự cố, trả HTTP 503 trong hơn một giờ rồi hồi phục.

Trong thời gian gián đoạn, bạn thấy:

- PromQL/Grafana truy vấn **Prometheus local** vẫn trả `up`, request rate và p95 latency.
- Dashboard truy vấn **backend remote** bị trễ hoặc có khoảng trống.
- Một số metrics của remote write báo retry tăng, sample queue có xu hướng đầy.
- Sau khi receiver hồi phục, remote write tiếp tục có độ trễ do **backlog chưa xả hết**.
- Nếu gián đoạn kéo dài, dữ liệu đã rời khỏi vùng WAL mà sender có thể đọc lại sẽ **không tự được gửi bù**, dù TSDB local vẫn có dữ liệu lịch sử trong persisted blocks.

Bài này thuộc chương **Lưu trữ từ xa** của module **OBSERVABILITY_METRICS_PROMETHEUS**, liên hệ toàn bộ lộ trình scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, performance và cardinality. Trọng tâm là giải thích ba cơ chế: **retry**, **backpressure** và **giới hạn khôi phục khi receiver gián đoạn**.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Mô tả luồng mẫu qua local TSDB/WAL tới remote write shards/queues.
2. Phân biệt lỗi HTTP tạm thời cần retry, lỗi không retry, và 429 tùy chính sách.
3. Giải thích tại sao queue đầy làm việc đọc WAL bị chặn mà local scrape vẫn có thể tiếp tục.
4. Hiểu WAL **không** phải hàng đợi bền vững vô hạn; nhận diện giới hạn khoảng hai giờ.
5. Chọn các tham số `capacity`, `min_shards`, `max_shards`, `max_samples_per_send`, `batch_send_deadline`, `min_backoff`, `max_backoff`, `retry_on_http_429` và `sample_age_limit` có cơ sở.
6. Theo dõi pending, retry, failed, dropped, sent timestamps, sharding và write throughput.
7. Ước tính backlog, thời gian catch-up và thời điểm có nguy cơ mất dữ liệu.
8. Viết runbook xử lý receiver outage không tự xóa WAL hoặc làm mất dữ liệu.
9. Phân biệt khôi phục remote write với backfill thủ công hoặc buffer chuyên dụng của các sender khác.

## 2. Đường đi của samples và phạm vi ảnh hưởng

~~~mermaid
flowchart LR
    A["Ứng dụng / Exporter<br/>/metrics"] -->|"Scrape"| P["Prometheus<br/>Local TSDB / Head"]
    P --> W["WAL"]
    W --> R["Remote-write reader"]
    R --> Q1["Shard 1<br/>Memory queue"]
    R --> Q2["Shard 2<br/>Memory queue"]
    R --> QN["Shard N<br/>Memory queue"]
    Q1 -->|"Batched HTTP POST"| B["Remote receiver"]
    Q2 -->|"Batched HTTP POST"| B
    QN -->|"Batched HTTP POST"| B
    B --> L["Long-term storage"]
    P --> G["Local PromQL / Alerts / Grafana"]
~~~

Đây là sơ đồ **ngữ nghĩa**, không mô phỏng chi tiết mọi cache/checkpoint. Các nguyên tắc:

- Prometheus **scrape và ingest local** trước khi sender đưa dữ liệu ra remote receiver.
- WAL là nguồn đọc của pipeline remote write thường dùng.
- **Mỗi remote_write destination** có queue manager, có thể dùng nhiều shards để gửi song song.
- Các shard queue là **bộ đệm hữu hạn trong memory**, không phải kho lưu dài hạn.
- Một sender gặp sự cố có thể tụt lại phía sau ngay khi local Prometheus vẫn healthy.
- Receiver trả HTTP 2xx không nhất thiết có nghĩa mọi frontend của backend đã có thể query ngay nếu hệ thống đó có độ trễ index/ingestion riêng.

### 2.1. Tách ba trạng thái chất lượng dữ liệu

| Lớp | Câu hỏi | Cách quan sát |
| --- | --- | --- |
| Scrape / local TSDB | Prometheus có nhận samples không? | `up`, target health, TSDB ingest |
| Remote write transport | Samples có được gửi/ACK không? | Retries, failures, queue lag, sent timestamps |
| Remote data availability | Backend remote có truy vấn đủ lịch sử không? | Query backend remote, ingestion/read SLO, so với local |

Nếu chỉ nhìn một panel Grafana trống, không thể kết luận lỗi nằm ở scrape, remote write hay receiver query layer.

### 2.2. Mỗi endpoint có hàng đợi riêng

Ví dụ:

~~~yaml
remote_write:
  - name: primary
    url: https://primary-metrics.example.com/api/v1/push

  - name: archive
    url: https://archive-metrics.example.com/api/v1/push
~~~

Các hostname là ví dụ. Khi `archive` bị down, queue của `primary` có thể vẫn gửi khỏe. Phải lọc metrics theo **remote name/endpoint label thực tế**, không gộp tất cả queue rồi cho rằng cả hai đều đã hồi phục.

Nếu dùng nhiều replicas Prometheus, mỗi instance có WAL và backlog riêng. Để xử lý sự cố từng replica, không cộng các timestamps hoặc dùng trung bình khiến mất tín hiệu của replica xấu nhất.

## 3. Backpressure: khi receiver xử lý chậm hơn nguồn dữ liệu

### 3.1. Khi mọi thứ khỏe

Giả sử:

~~~text
Tốc độ vào remote write: 8.000 samples/giây
Năng lực gửi bền vững:  10.000 samples/giây
~~~

Các shards có thể gửi đủ nhanh và backlog không tăng dài hạn. `samples_pending` dao động là bình thường do batching; không cần pending=0 ở mọi mốc scrape.

### 3.2. Khi receiver chỉ nhận được 5.000 samples/giây

~~~text
Tốc độ vào:   8.000 samples/s
Tốc độ gửi:   5.000 samples/s
Backlog tăng: 3.000 samples/s
10 phút:      3.000 × 600 = 1.800.000 samples (ước tính)
~~~

Đây là **ước lượng logic** theo rate, không phải khẳng định Prometheus hiển thị `samples_pending=1.800.000`. Bộ đệm các shard có capacity hữu hạn; phần lớn backlog có thể còn ở WAL **chưa được đọc vào queue**.

### 3.3. Shard đầy sẽ chặn đọc WAL

Theo tài liệu Prometheus Remote Write Tuning:

1. Reader lấy samples từ WAL và phân phối vào các shard queues.
2. Một shard gửi chậm, bị retry hoặc không thể đẩy batch tới receiver.
3. Queue shard đó đầy tới `capacity`.
4. Reader **không thể tiếp tục đọc WAL đưa samples vào các shards** như trước.
5. Local ingestion có thể tiếp tục ghi vào WAL nếu Prometheus/đĩa còn khỏe.
6. Khoảng cách giữa mẫu mới nhất trong local storage và mẫu cuối cùng gửi remote tăng.

Đây là **backpressure trên pipeline remote write**, không phải cơ chế tự động làm chậm scrape có kiểm soát. Một shard nghẽn có thể gây hiệu ứng **head-of-line blocking** tới các shards khác.

### 3.4. Ba vùng backlog khác nhau

| Vùng | Nơi lưu | Điều quan trọng |
| --- | --- | --- |
| Pending in shards | Hàng đợi memory | `prometheus_remote_storage_samples_pending` nhìn thấy phần này |
| WAL chưa đọc | WAL segments của local Prometheus | **Không được phản ánh đầy đủ** chỉ bằng `samples_pending` |
| Receiver-side ingest | Hàng đợi/ingester của backend remote | Sender có thể đã ACK trong khi query còn trễ do semantics backend |

Nếu pending đứng ở 100.000 samples trong lúc receiver down, điều đó có thể nghĩa hàng đợi **đã đầy**, không có nghĩa backlog đã ngừng tăng. Phải quan sát thêm timestamp lag và tiến độ WAL reader.

### 3.5. Tăng shards không luôn cứu được

Tăng `max_shards` chỉ có cơ hội hữu ích nếu bottleneck nằm ở **sender concurrency** và receiver vẫn còn capacity. Nó có thể làm tình trạng tệ hơn nếu:

- Receiver đang sát CPU, quota hoặc I/O.
- Gateway trả nhiều `429`.
- Network/TLS/DNS đã cắt toàn bộ kết nối.
- Memory của Prometheus đang cạn.
- Một shard thường xuyên blocked, còn reader bị chặn chung.

Chọn tuning sau khi xác minh giới hạn thực sự, không chỉ từ việc pending tăng.

## 4. Retry: lỗi nào được gửi lại và lỗi nào không?

### 4.1. Ma trận kết quả HTTP

| Kết quả | Hành vi sender thường gặp | Ý nghĩa vận hành |
| --- | --- | --- |
| HTTP `2xx` | Thành công, không retry | Kiểm tra receiver đã xử lý đúng theo contract |
| HTTP `5xx` | Retry với backoff | Lỗi tạm thời phía receiver/gateway |
| Timeout/network failure | Thường retry như lỗi tạm thời | Kiểm tra DNS, TLS, network và timeout |
| HTTP `429` | Có thể retry **nếu cấu hình hỗ trợ/bật** | Receiver đang rate-limit, backlog có nguy cơ tăng |
| HTTP `400/401/403/404/413` | Thường không retry cùng request | Sửa payload, auth, URL, quyền hoặc kích thước batch |
| Drop bởi `write_relabel_configs` | Không gửi theo chính sách | Filtering có chủ đích, không phải receiver outage |
| Drop bởi `sample_age_limit` | Không gửi sample quá tuổi | Mất dữ liệu theo chính sách giới hạn tuổi |

Remote Write 1.0 specification yêu cầu retry **5xx** với backoff; **4xx khác 429 không retry**; 429 là tùy chọn. Tài liệu Prometheus có `retry_on_http_429` mặc định `false` và đánh dấu **experimental**. Không nói 429 chắc chắn sẽ được retry nếu chưa kiểm tra version/config.

### 4.2. HTTP 5xx không có nghĩa retry vô hạn

Một lỗi 503 ngắn thường được retry; nếu receiver hồi phục trước khi WAL mất phần chưa gửi và không có failure khác, backlog có thể được gửi bù. Nhưng nếu down quá lâu, reader không còn các segments cũ thì một phần sample **không thể được tự gửi lại từ WAL**.

Phân biệt **retry một batch hiện có** và **khả năng replay toàn bộ lịch sử**. Prometheus không tự chuyển sang scan mọi persisted block để bổ sung dữ liệu remote đã thiếu.

### 4.3. Lỗi 4xx là lỗi cần sửa đúng nguyên nhân

Ví dụ:

- `400`: payload/schema/labels không hợp lệ.
- `401`: token hoặc Basic Auth sai/hết hạn.
- `403`: chính sách tenant/quyền không cho ghi.
- `404`: remote write URL path sai.
- `413`: batch/request body vượt giới hạn gateway.
- `429`: receiver rate-limited, xét chính sách retry.

Tăng shard count khi đang 401/403 chỉ tạo nhiều request thất bại hơn. Với 413, kiểm tra limit receiver/proxy và cân nhắc giảm `max_samples_per_send`.

### 4.4. Retry 429: bảo toàn dữ liệu hay giải tỏa áp lực?

Có hai tradeoff:

- **Không retry:** có thể bỏ qua batches bị 429 để luồng gửi tiến lên, nhưng remote mất các mẫu ấy.
- **Retry:** có cơ hội gửi đủ nếu rate-limit chỉ tạm thời, nhưng queue bị giữ lâu, backlog tăng và có thể chạm giới hạn WAL.

Đừng bật `retry_on_http_429` chỉ vì “retry an toàn”. Cần thỏa thuận quota/throughput bền vững với backend nhận và xác định mức mất dữ liệu chấp nhận được.

### 4.5. Backoff lũy thừa

Giả sử:

~~~yaml
queue_config:
  min_backoff: 100ms
  max_backoff: 5s
~~~

Một dãy minh họa cho các lần thử thất bại liên tiếp:

~~~text
100ms → 200ms → 400ms → 800ms → 1.6s → 3.2s → 5s → 5s ...
~~~

Đây là mô hình giải thích; implementation có thể dùng scheduling/jitter. Backoff giảm retry storm, không thể khiến receiver xử lý nhanh hơn.

### 4.6. Duplicate attempts và ordering

Nếu receiver đã ghi một batch nhưng kết nối đứt trước khi client đọc ACK, sender có thể retry. Receiver cần xử lý **duplicate timestamps/series** phù hợp; đồng thời Prometheus remote write giữ thứ tự samples **trong từng series** dù nhiều series khác nhau có thể gửi song song giữa shards.

Lỗi out-of-order, duplicate sample khác giá trị hoặc schema incompatible cần được điều tra bằng logs hai phía. Không giả định mọi HTTP error đều có nghĩa zero samples đã được receiver ghi.

## 5. Giới hạn phục hồi: WAL không là buffer vô hạn

### 5.1. Mốc khoảng hai giờ được Prometheus công bố

Tài liệu **Remote Write Tuning** của Prometheus nêu: nếu remote endpoint down **hơn hai giờ**, WAL sẽ được compact/truncate và những mẫu chưa gửi có thể bị mất khỏi khả năng tự phát lại.

Cần hiểu đây là **giới hạn thiết kế của cơ chế WAL-based remote write thông thường**, không phải bảo đảm độ bền đúng 120 phút:

- Mẫu có thể mất **sớm hơn** do 4xx không retry, `sample_age_limit`, filtering hoặc sự cố disk.
- Mức độ mất phụ thuộc thời điểm WAL checkpoint/truncation, độ trễ trước outage, samples/s và version.
- Một outage dưới hai giờ vẫn cần **thời gian catch-up** sau khi receiver sống lại.
- Đừng lấy hai giờ làm threshold alert duy nhất: phải cảnh báo **sớm hơn nhiều** để còn khoảng khắc phục.

### 5.2. Local TSDB có data không đồng nghĩa remote tự backfill

Các samples cũ có thể vẫn nằm trong TSDB blocks cục bộ với retention 15 ngày, trong khi WAL segments dùng để remote write phát lại đã bị dọn.

~~~text
Prometheus local:
  WAL: vùng dữ liệu cũ đã bị truncate
  TSDB blocks: vẫn giữ lịch sử có thể query
  remote-write reader: không tự quét blocks cũ

Remote backend:
  thiếu một đoạn dữ liệu trong lịch sử
~~~

Việc chuyển lại dữ liệu từ local blocks sang remote receiver cần **một quy trình backfill riêng**, có hỗ trợ của backend/sender, kiểm tra thứ tự timestamps, nhãn, tenant và duplicate handling. Chỉ restart Prometheus hoặc tăng retention không tự bảo đảm bù lỗ remote.

### 5.3. `capacity` không mở rộng retention WAL

`queue_config.capacity` là dung lượng **hàng đợi trong memory mỗi shard**. Nó có thể chịu burst ngắn nhưng khi receiver không có throughput, queue cuối cùng vẫn đầy. Tăng capacity không giữ WAL vô hạn và có thể làm Prometheus OOM.

Nếu mục tiêu RPO cho remote là dưới vài phút ngay cả khi receiver down nhiều ngày, cần kiến trúc **durable buffering, replication hoặc sender có chính sách lưu WAL riêng** được kiểm chứng — không chỉ chỉnh một tham số queue.

### 5.4. Prometheus Agent cũng có giới hạn riêng

Prometheus Agent Mode chuyên scrape/forward dữ liệu, bỏ các chức năng truy vấn/alerting của server mode và dùng WAL tối ưu. Tài liệu Agent Mode hiện hành cũng mô tả buffer remote khoảng **hai giờ**, tương tự server mode.

Không tự suy rằng agent có durable spool một tuần. Với Grafana Alloy/OTel Collector/managed agent, phải đọc **chính sách cụ thể của thành phần gửi**, tránh áp mốc của Prometheus server sang sản phẩm khác.

### 5.5. Nguy cơ mất trước thời điểm WAL cleanup

- `write_relabel_configs` loại series có chủ đích trước remote.
- `sample_age_limit` loại samples quá tuổi.
- HTTP 4xx không retry có thể tạo thất thoát ngay.
- Receiver 429 mặc định có thể không retry theo cấu hình.
- Storage/host lỗi, WAL corruption, disk-full hoặc thao tác xóa WAL thủ công có thể gây mất mẫu.

Do vậy phải theo dõi **drop/failure metrics** ngoài queue lag.

## 6. Toán học backlog và thời gian đuổi kịp

Ký hiệu:

~~~text
R_in  = tốc độ samples mới cần gửi remote (samples/s)
R_out = tốc độ gửi thành công khi receiver khỏe (samples/s)
B     = lượng samples chưa được receiver nhận
~~~

Khi receiver down hoàn toàn T giây:

~~~text
B ≈ R_in × T
~~~

Khi receiver phục hồi và `R_out > R_in`:

~~~text
T_catch_up ≈ B / (R_out - R_in)
~~~

Nếu `R_out <= R_in`, backlog **không giảm về 0** trong tình trạng ấy.

### 6.1. Ví dụ: 30 phút outage, cần một giờ catch-up

~~~text
R_in = 8.000 samples/s
Outage = 1.800s
B ≈ 8.000 × 1.800 = 14.400.000 samples

R_out sau hồi phục = 12.000 samples/s
Throughput dư = 12.000 - 8.000 = 4.000 samples/s

T_catch_up ≈ 14.400.000 / 4.000
           = 3.600s = 60 phút
~~~

Đây là ước lượng bỏ qua retry overhead, histograms, metadata, biến động traffic, receiver quotas và WAL expiry. **Receiver đã trở lại không có nghĩa dashboard remote đã gần real-time**.

### 6.2. Ví dụ: Receiver vẫn không theo kịp

~~~text
R_in = 8.000 samples/s
R_out = 7.000 samples/s
Backlog tăng tiếp = 1.000 samples/s
Trong một giờ: thêm 3.600.000 samples
~~~

Khi capacity bền vững của receiver thấp hơn tốc độ ingest, tăng shards có thể làm số 429/5xx tăng chứ không cải thiện. Cần tăng capacity backend, giảm dữ liệu không thiết yếu tại **source/target/metric stage**, điều chỉnh quotas hoặc thiết kế storage topology.

### 6.3. Queue pending chỉ phản ánh một phần backlog

Ví dụ:

~~~text
10 shards × capacity 10.000 = 100.000 slots trong memory
Các queues đã đầy = 100.000 samples_pending
WAL chưa đọc = 5.000.000 samples nữa
~~~

`samples_pending≈100.000` có thể đứng yên trong lúc WAL backlog tiếp tục tăng. **Không lấy pending làm tổng số samples chưa tới remote** khi reader bị block; cần timestamp lag và WAL progress.


## 7. Tuning queue_config: không phải cứ tăng buffer là hết mất dữ liệu

Một cấu hình minh họa:

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.com/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 50
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
      sample_age_limit: 0s
~~~

Địa chỉ là placeholder, chưa có authentication, TLS/tenant settings và không dùng nguyên xi trong production. Các giá trị gần với defaults tài liệu Prometheus hiện hành; hãy đối chiếu schema **đúng phiên bản triển khai**.

| Tham số | Vai trò | Điều không giải quyết |
| --- | --- | --- |
| `capacity` | Số samples đệm mỗi shard queue | Không kéo dài WAL retention |
| `min_shards` | Số shards tối thiểu/khởi tạo | Không tăng ingest quota của receiver |
| `max_shards` | Trần concurrency sender | Không sửa receiver quá tải |
| `max_samples_per_send` | Kích thước batch theo số samples | Không tăng thời gian được retry |
| `batch_send_deadline` | Gửi batch trước khi đầy sau thời gian chờ | Không phải recovery timeout |
| `min_backoff/max_backoff` | Chờ retry khi gặp lỗi recoverable | Không thay đổi khả năng lưu WAL |
| `retry_on_http_429` | Retry 429 khi bật và được hỗ trợ | Không retry mọi 4xx |
| `sample_age_limit` | Bỏ samples quá tuổi theo chính sách | Không tăng retention local TSDB |

### 7.1. capacity và bộ nhớ

Tài liệu Remote Write Tuning khuyến nghị xem xét `capacity` khoảng **3–10 lần `max_samples_per_send`**. Với batch size 2.000, capacity 10.000 tương đương năm batch-size slots mỗi shard.

Tăng capacity giúp chịu bursts nhỏ, nhưng tăng RAM, có thể gây OOM và làm resharding chậm hơn. Trong outage dài, khi receiver không nhận dữ liệu, queue vẫn sẽ đầy và WAL reader bị block.

### 7.2. min_shards và max_shards

Prometheus tự ước tính số shards cần thiết từ tốc độ samples mới, lượng tồn và thời gian gửi. Khi `shards_desired` tiến gần `max_shards`, hãy kiểm tra receiver có thật sự còn headroom không.

- Sender thiếu concurrency, receiver khỏe: tăng shards **có thể** cải thiện throughput.
- Receiver 429/5xx, CPU/quota đã đầy: tăng shards thường **làm tệ hơn**.
- RAM của Prometheus thiếu: cần cân nhắc giảm `max_shards`, capacity hoặc số series.

### 7.3. max_samples_per_send

Batch lớn có thể giảm HTTP overhead nhưng tăng request size, latency, retry cost và nguy cơ 413. Batch nhỏ giảm payload/request nhưng tăng số request. Tuning dựa vào throughput, duration histogram, 429/5xx, CPU receiver và network, không theo một số cố định cho mọi backend.

### 7.4. batch_send_deadline

Nếu queue chưa đủ mẫu cho một batch đầy, deadline cho phép gửi sớm. Với lưu lượng ít, deadline ngắn giảm latency nhưng tăng số requests; deadline dài giảm overhead nhưng tăng trễ ingestion. Nó **không** phải thời lượng WAL giữ data và không tương đương `remote_timeout`.

### 7.5. Backoff

Ví dụ:

~~~yaml
queue_config:
  min_backoff: 100ms
  max_backoff: 5s
~~~

Chuỗi minh họa khi liên tục gặp recoverable errors:

~~~text
100ms → 200ms → 400ms → 800ms → 1.6s → 3.2s → 5s → 5s ...
~~~

Implementation có thể dùng jitter/scheduling; không cam kết chính xác từng mốc. Backoff giảm retry storm, nhưng nếu quá dài có thể tăng lag khi receiver đã khôi phục.

### 7.6. retry_on_http_429 và sample_age_limit

`retry_on_http_429` mặc định `false` và được tài liệu Prometheus ghi là experimental. Bật khi receiver 429 do rate limit tạm thời, có capacity để catch-up và RPO ưu tiên bảo toàn samples; nếu quota bền vững thấp hơn tốc độ vào, retry chỉ làm backlog tăng.

`sample_age_limit: 0s` mặc định không áp đặt ngưỡng tuổi mẫu bằng tham số này. Nếu đặt `30m`, các samples quá 30 phút có thể bị drop; đây là **mất dữ liệu có chủ đích để tránh gửi data quá cũ**, không phải tăng WAL retention.

### 7.7. RAM estimate

Tài liệu Prometheus mô tả buffer memory thường tăng theo:

~~~text
number_of_shards × (capacity + max_samples_per_send)
~~~

Với 20 shards, capacity 10.000, batch 2.000, số slots/buffer units ước lượng là 240.000, **không phải 240.000 bytes**. RAM còn do labels cache, native histograms, exemplars, protocol encoding, resharding và Go heap/GC. Series churn cao có thể khiến cache mapping WAL references → labels phình ra.

## 8. Quan sát retry, backlog, gửi thành công và thất thoát

Prometheus tự xuất remote storage metrics; tên/labels có thể thay đổi theo phiên bản. Trước khi tạo alert, **kiểm tra endpoint `/metrics` của bản Prometheus đang chạy**, nhất là khi dùng vendor build, remote write v2 hoặc collector khác.

### 8.1. Bảng metrics cốt lõi

| Metric | Kiểu | Mục đích |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge | Samples hiện đang chờ trong shard queues |
| `prometheus_remote_storage_samples_total` | Counter | Samples float gửi thành công |
| `prometheus_remote_storage_samples_retried_total` | Counter | Samples phải retry do recoverable failures |
| `prometheus_remote_storage_samples_failed_total` | Counter | Samples lỗi không phục hồi |
| `prometheus_remote_storage_samples_dropped_total` | Counter | Samples bị drop trước khi gửi, có thể có `reason` |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Timestamp mới nhất đã gửi thành công ở queue |
| `prometheus_remote_storage_queue_highest_timestamp_seconds` | Gauge | Timestamp mới nhất đã enqueue |
| `prometheus_remote_storage_highest_timestamp_in_seconds` | Gauge | Timestamp mới nhất sender ghi nhận từ input, tùy version |
| `prometheus_remote_storage_shards` | Gauge | Shards hiện chạy |
| `prometheus_remote_storage_shards_desired` | Gauge | Shards muốn chạy theo ước tính tải |
| `prometheus_remote_storage_shards_max` | Gauge | Trần concurrency |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Histogram | Thời lượng gửi batch |
| `prometheus_remote_storage_enqueue_retries_total` | Counter | Lượt enqueue phải chờ/tiếp tục do queue full |

Một số nguồn cũ dùng tên retry dạng `retried_samples_total` hoặc `samples_retries_total`. **Không coi vector rỗng là 0 lỗi** nếu metric name sai hoặc không tồn tại.

### 8.2. Pending theo endpoint

~~~promql
prometheus_remote_storage_samples_pending
~~~

Nếu metric có label `remote_name`:

~~~promql
sum by(remote_name) (
  prometheus_remote_storage_samples_pending
)
~~~

Đừng `sum` qua tất cả replicas/endpoints rồi đánh mất queue đang gặp sự cố. Quan trọng: pending chỉ đếm **phần đã enqueue trong memory**. Khi queue đầy và WAL reader ngừng đọc, hàng triệu samples có thể tồn tại **sau vị trí reader trong WAL** mà pending không tăng nữa.

### 8.3. Retry và nonrecoverable failures

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
~~~

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_failed_total[5m])
)
~~~

Đơn vị là samples/s, **không phải requests/s**. Một batch retry có thể làm counter tăng theo số samples trong batch. `failed_total` tăng là dấu hiệu ưu tiên cao vì đó là những lỗi không retry, dù receiver vẫn trả 2xx cho những request khác.

### 8.4. Dropped samples và nhãn reason

~~~promql
sum by(remote_name, reason) (
  increase(prometheus_remote_storage_samples_dropped_total[1h])
)
~~~

Các reasons có thể bao gồm relabeling, sample quá tuổi hoặc unknown series reference, tùy bản triển khai. Cần phân biệt **drop theo policy có chủ đích** với **mất dữ liệu ngoài ý muốn**. Những sample types khác như histograms/exemplars có counters riêng; không chỉ dựa vào float metric nếu đang gửi native histograms.

### 8.5. Tốc độ gửi thành công

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_total[5m])
)
~~~

Đây là tốc độ samples float được sender xác nhận đã gửi, không đồng nghĩa toàn bộ metric families đã thành công nếu dùng histograms/exemplars. Theo dõi thêm compressed bytes egress, receiver ingest rate và TSDB append rate khi đánh giá throughput end-to-end.

### 8.6. Lag so với thời gian hiện tại

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Kết quả là số giây từ timestamp sample mới nhất đã được gửi đến evaluation time hiện tại. Nhưng nếu không có samples mới vì hệ thống không có traffic, giá trị cũng tăng; không tự kết luận remote down. Kiểm tra incoming samples, timestamp khởi tạo bằng 0, scrape health và clock skew.

### 8.7. Chênh lệch enqueue → sent

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Đây là khoảng cách timestamp giữa enqueued và sent trong cùng queue. **Nó có thể đánh giá thấp backlog** khi reader đã bị block và không enqueue thêm dù WAL writer vẫn tiến.

Nếu phiên bản có `prometheus_remote_storage_highest_timestamp_in_seconds` cho newest input timestamp, so sánh nó với highest sent timestamp. Lưu ý metrics này có thể khác labels với queue metrics; phải kiểm tra vector matching, không dùng phép trừ mặc định rồi diễn giải kết quả rỗng là lag bằng 0.

### 8.8. WAL segment progress

Một số bản Prometheus có:

~~~promql
prometheus_wal_watcher_current_segment
~~~

và:

~~~promql
prometheus_tsdb_wal_segment_current
~~~

Nếu WAL writer tiến sang nhiều segments mới trong khi remote WAL watcher kẹt ở một segment cũ, đó là dấu hiệu reader tụt lại. **Số segments không bằng thời lượng** vì tốc độ sinh segment phụ thuộc ingest. Cần xem timestamps, logs/checkpoints và phiên bản để xác nhận nguy cơ mất replay.

### 8.9. Mỗi metric cần đúng bộ labels

Ví dụ có hai Prometheus replicas cùng remote write tới receiver, mỗi replica có `remote_name="primary"`. Không sum/avg timestamp hai replicas rồi coi chúng là một nguồn.

Nên giữ các nhãn phân biệt replica/cluster để phát hiện một replica mất data mà replica còn lại khỏe. Với counters, `rate()` theo từng series rồi aggregation phù hợp; đừng cộng raw counters từ nhiều replicas mà không xem reset/dedup.

## 9. Xây alert trước khi WAL hết khả năng phục hồi

### 9.1. Alert về lag (mẫu cần hiệu chỉnh)

~~~yaml
groups:
  - name: remote-write-health
    rules:
      - alert: PrometheusRemoteWriteLagHigh
        expr: |
          (
            time() -
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 900
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Remote write chưa gửi sample mới quá 15 phút"
          description: "Kiểm tra input samples, receiver và WAL reader."
~~~

**Không triển khai nguyên xi** nếu metric source có thể ngừng phát mẫu: khi đó lag tăng dù remote không lỗi. Cần guard incoming rate >0 và timestamps đã khởi tạo, cùng nhãn endpoint/replica đúng. Đây là mẫu giải thích, không phải SLO production hoàn chỉnh.

### 9.2. Cảnh báo nonrecoverable failures

~~~yaml
- alert: RemoteWriteNonRecoverableFailure
  expr: increase(prometheus_remote_storage_samples_failed_total[5m]) > 0
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Remote write có samples không được retry"
~~~

Theo dõi cả `samples_dropped_total` với reason và histograms/exemplars counters nếu dùng remote write v2/native histograms.

### 9.3. Thang mức cảnh báo ví dụ

| Mức | Tín hiệu | Phản ứng |
| --- | --- | --- |
| Warning sớm | Lag > 5 phút, retry rate tăng | Kiểm tra network/receiver |
| High | Lag > 15 phút, pending cao | SRE đánh giá capacity, queue stall |
| Critical | Lag > 45–60 phút, không tiến | Ưu tiên incident trước giới hạn WAL |
| Data-loss risk | Lag gần ngưỡng WAL của sender | Chuẩn bị đối soát/backfill |
| Confirmed loss | Failed/dropped tăng hoặc remote query có gap sau catch-up | Báo cáo khoảng thiếu và khắc phục |

Ngưỡng không phải defaults của Prometheus; xác định theo RPO/SLO, ingest rate, thời gian ứng cứu và buffer margin thực tế. Không chờ đúng 120 phút mới page người trực.

### 9.4. Đặt local/remote metrics cạnh nhau

~~~promql
sum by(job) (up)
~~~

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

Lấy metrics của **đúng Prometheus local sender**. Nếu chỉ xem dashboard lấy data từ remote backend đang down, bản thân dashboard remote write health có thể **mất dữ liệu đúng lúc cần**; nên có đường giám sát độc lập/local cho pipeline remote.

## 10. Troubleshooting theo nhóm lỗi receiver

| Triệu chứng | Giả thuyết | Bước kiểm tra |
| --- | --- | --- |
| HTTP 503/502 tăng | Upstream receiver/ingester down hoặc gateway fail | Backend readiness, logs, CPU/disk/network |
| HTTP 429 tăng | Ingest quota/throttling | Tenant quota, nguồn gửi, batch/requests rate |
| HTTP 401 | Token/Basic Auth sai hoặc hết hạn | Credential, rotation, auth headers |
| HTTP 403 | Thiếu quyền hoặc tenant policy | IAM/ACL, namespace/tenant |
| HTTP 404 | Wrong remote write path | Base URL và endpoint của receiver |
| HTTP 400 | Payload/schema/labels không hợp lệ | Message type, receiver support, logs |
| HTTP 413 | Batch/body quá lớn | Gateway/receiver limits, batch size |
| Timeout/connection reset | Network/receiver chậm hoặc thất thường | DNS, TLS, proxy, timeout, receiver saturation |
| Pending đầy và retry tăng | Sender bị backpressure | Kiểm tra sent throughput, WAL progress |
| Pending thấp nhưng lag lớn | Reader blocked/stalled hoặc không có incoming | Theo dõi input timestamps và WAL watcher |
| Shards desired sát max | Sender muốn concurrency cao hơn | Kiểm tra receiver capacity trước khi tăng max |
| Local vẫn có metrics, remote thiếu | Receiver outage / WAL loss / remote filtering | Đối soát time ranges, dropped/failed counters |
| Remote ACK 2xx nhưng chưa query được | Receiver indexing/query delay hoặc retention/tenant mismatch | Backend ingest/query SLO và tenant |
| WAL cũ bị truncate | Outage quá dài | Xác nhận mất replay, lên kế hoạch backfill riêng |

### 10.1. 5xx và receiver capacity

Kiểm tra receiver logs, readiness, ingester CPU/memory/disk, object storage, gateway và network. Nếu receiver quá tải, tăng sender shards có thể làm 5xx nặng thêm. Khi receiver hồi phục, đo sent rate so với incoming rate; receiver trả 2xx **không đồng nghĩa backlog đã hết**.

### 10.2. 429 và quotas

Xác định quota ingest rate/burst, tenant, số Prometheus replicas đang gửi và actual sample rate. Nếu quota chỉ 7.000 samples/s trong khi sender cần 8.000, bật retry 429 không chữa được bài toán. Cần nâng quota/scale receiver hoặc giảm series/samples từ nguồn/target/metric filtering theo mục tiêu.

### 10.3. 400/413 và protocol

Các lỗi do message type/batch size cần đối chiếu **Remote Write 1.0 hoặc 2.0**:

- 1.0 thường dùng `prometheus.WriteRequest`.
- 2.0 dùng `io.prometheus.write.v2.Request` và thêm metadata/histogram semantics.
- Sender và receiver phải hỗ trợ cùng protocol version/schema.
- Không chuyển loại message chỉ vì một query Grafana không có dữ liệu.

HTTP 413 có thể giảm bằng batch size nhỏ hơn, nhưng xem thêm byte limits, compression/proxy và receiver policy. Remote write là **HTTP POST protobuf nén**, không phải GET JSON như `/api/v1/query`.

### 10.4. DNS, TLS và credential

Đối chiếu URL/port/path từ **runtime Prometheus**, DNS, NetworkPolicy, mTLS/CA, token, proxy headers và firewall. Tránh ghi credential vào incident logs hoặc dashboard labels.

Khi dùng `curl GET` tới remote write path, HTTP 405 có thể chỉ có nghĩa server từ chối GET; nó **không** xác nhận POST remote write đã hỏng. Cần kiểm tra logs/health thích hợp của receiver và metrics sender.



## 11. Runbook: receiver gián đoạn, backlog tăng

### Giai đoạn A — Phát hiện và khoanh phạm vi

Khi alert remote write lag hoặc failures xuất hiện:

1. Xác định **Prometheus instance/cluster** nào gặp sự cố.
2. Xác định **remote_write endpoint/tenant** nào bị ảnh hưởng.
3. Ghi thời điểm phát hiện, thời gian samples mới nhất **local**, timestamp mới nhất **remote sent**.
4. Kiểm tra local scrape/TSDB có còn healthy không.
5. Thu thập HTTP status/timeout, remote queue metrics và logs **không chứa credential**.
6. Phân biệt receiver down hoàn toàn, chỉ rate-limit hoặc cấu hình auth bị lỗi.

Ví dụ mẫu biên bản:

~~~text
Incident: remote write lag
Sender: prometheus-prod-a
Remote endpoint: primary
Start of impact: 2026-12-01 10:00 UTC (ví dụ)
Local scrape: healthy; TSDB append tiếp tục
Remote response: HTTP 503
Last sent timestamp: 2026-12-01 09:59:45 UTC
Pending trend: increasing/at capacity
WAL reader progress: falling behind
Owner: platform-oncall
~~~

Các mốc trên là **dữ liệu minh họa**, không phải thông tin hệ thống thật.

### Giai đoạn B — Giữ local ingestion khỏe

Đừng làm gián đoạn scrape/local TSDB chỉ vì receiver không thể nhận:

- Kiểm tra disk free space, WAL/checkpoints, memory, CPU.
- Theo dõi `up` và TSDB append rate để phát hiện tác động phụ.
- Nếu process gần OOM, xem remote queue memory, series churn và số shards.
- Không xóa WAL, `chunks_head` hoặc ULID blocks thủ công để “nhường chỗ” cho queue.
- Đừng tắt những target/metrics thuộc SLO chỉ để làm backlog có vẻ giảm.

Nếu phải giảm tải trong tình trạng tài nguyên nguy cấp, ưu tiên **loại metric families không cần thiết từ nguồn** hoặc thay chính sách ingest có phê duyệt. Ghi rõ rằng filtering thay đổi tập dữ liệu gửi đi; nó không khôi phục backlog đã mất.

### Giai đoạn C — Khôi phục receiver hoặc kết nối

Ưu tiên theo loại lỗi:

| Dấu hiệu | Hành động ưu tiên |
| --- | --- |
| 503 vì backend down | Khôi phục ingester/gateway/storage, kiểm tra dependencies |
| 429 vì quotas | Cấp thêm ingest capacity/điều chỉnh quotas, tránh retry storm |
| 401/403 | Sửa token, tenant, ACL hoặc auth proxy ngay |
| DNS/TLS | Khôi phục tuyến mạng, CA chain, certificate và SNI |
| 413 | Điều chỉnh batch size/body limits có kiểm soát |
| 400 unsupported protocol | Chọn message type đúng receiver hỗ trợ |
| Network partition | Kiểm tra policy/firewall/routing, không đổi labels một cách tùy tiện |

Xem logs receiver để biết request được ACK ở lớp nào. Không chuyển traffic sang endpoint khác hoặc tenant khác khi chưa kiểm chứng authentication, deduplication và retention của đích mới.

### Giai đoạn D — Quan sát quá trình catch-up

Khi receiver trả 2xx trở lại:

1. Kiểm tra `rate(prometheus_remote_storage_samples_total[5m])` tăng.
2. Kiểm tra retry/failure rates có giảm về baseline không.
3. Kiểm tra timestamp lag giảm thay vì tăng.
4. Kiểm tra WAL reader tiến về segments mới.
5. Đo `R_out - R_in` để ước lượng thời gian còn lại.
6. Kiểm tra receiver ingest health, query delay và out-of-order rejections.
7. Không tuyên bố incident resolved khi pending thấp nhưng remote chưa bắt kịp hoặc còn missing series.

**Điều kiện catch-up:** sustained successful throughput phải **lớn hơn** lưu lượng mẫu mới trong một thời gian đủ dài. Nếu chỉ bằng nhau, queue có thể ngừng tăng nhưng backlog cũ không giảm.

### Giai đoạn E — Đối soát và xác định mất dữ liệu

Khi lag về ngưỡng bình thường:

- Query một vài metric SLI quan trọng từ **Prometheus local** và **remote backend** trên cùng khoảng thời gian.
- Đối chiếu label selectors, external labels, HA replica labels và tenant.
- Kiểm tra những khoảng trống do `samples_failed_total`, `samples_dropped_total` hoặc WAL expiry.
- Xem remote receiver ingestion errors/out-of-order/duplicate counters nếu có.
- Đánh dấu rõ khoảng dữ liệu không thể khôi phục qua WAL.
- Quyết định có cần backfill, chấp nhận gap hoặc ghi nhận RPO violation.

Ví dụ truy vấn đối soát:

~~~promql
sum by(service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Truy vấn cùng biểu thức với cùng evaluation times và cùng nhãn ở hai hệ thống. Nếu local còn metric nhưng remote mất một đoạn, kiểm tra thêm write relabel, receiver retention, HA dedup và remote query consistency trước khi kết luận chỉ do WAL.

### Giai đoạn F — Khôi phục RPO/SLO và phòng tái diễn

Sau khi đã xác định nguyên nhân:

1. Điều chỉnh receiver capacity/quotas hoặc remote queue tuning có đo lường.
2. Đặt alert lag sớm hơn giới hạn WAL.
3. Kiểm thử receiver failover/load balancer nếu thiết kế yêu cầu.
4. Điều chỉnh ingest rate/cardinality nếu vượt ingest budget.
5. Thiết kế durable buffering/backfill nếu business RPO cần outage dài hơn giới hạn WAL.
6. Lập báo cáo sự cố với thời gian, độ trễ lớn nhất, lượng samples đã mất, tác động lên dashboards/alerts và các quyết định thay đổi.

Không dùng câu “Prometheus đã retry nên không mất mẫu” làm kết luận nếu chưa so sánh remote data availability thực.

## 12. Backfill: khi receiver đã mất cửa sổ WAL

### 12.1. Replay mặc định khác với backfill

| Cơ chế | Nguồn dữ liệu | Tự động? | Giới hạn |
| --- | --- | --- | --- |
| Remote write retry | Batch/queue/WAL còn đọc được | Có theo chính sách lỗi | WAL, queue và sample age |
| Local TSDB retention | Blocks trên đĩa | Local Prometheus tự quản lý | Không tự gửi lại toàn bộ blocks đã lưu |
| Backfill lịch sử | Snapshot/TSDB blocks/export hoặc pipeline backend hỗ trợ | **Không mặc định** | Phải kiểm tra receiver schema/limits |
| Object storage long-term | Dữ liệu đã được ingest/compact tới remote | Theo backend | Không khôi phục samples chưa từng tới backend |
| Durable spool chuyên dụng | Hàng đợi bền vững riêng của sender/collector | Phụ thuộc sản phẩm | RPO/disk/retention riêng |

Một câu hỏi vận hành quan trọng: **Dữ liệu local còn và hệ thống remote cho phép nhập lịch sử bằng phương pháp nào?** Không có một API/command universal để mọi remote_write receiver nhận lại một tuần samples.

### 12.2. Trước khi backfill phải xác minh

- Backend hỗ trợ insert out-of-order/historical samples trong khoảng nào?
- Có hỗ trợ import blocks hoặc backfill tooling riêng không?
- Có conflict/duplicate handling cho samples đã nhận một phần không?
- Có external labels/tenant/cluster/replica labels cần giữ nguyên không?
- Có native histograms, exemplars, metadata và timestamps đặc biệt không?
- Receiver có quota/batch/body limits cho historical ingest không?
- Backfill có gây alert storms, billing tăng hoặc ảnh hưởng query correctness không?
- Local data còn trong TSDB hay đã bị retention xóa?
- Có backup/snapshot nhất quán và cách kiểm tra sau import không?

Nếu không xác minh, backfill có thể tạo **series trùng, dữ liệu out-of-order hoặc double counting** thay vì phục hồi chính xác.

### 12.3. Không xóa WAL rồi restart để “đọc lại”

Xóa WAL có thể khiến local mất samples Head chưa persist, và **không giúp remote write đọc lại blocks cũ**. Tương tự, giảm retention local không xóa remote gap đã phát sinh.

Không sao chép raw TSDB files sang thư mục backend từ xa trừ khi nhà cung cấp hỗ trợ rõ ràng format/import procedure.

### 12.4. Khi business cần giữ được nhiều ngày outage

Nếu yêu cầu bảo toàn tất cả samples kể cả receiver down 24–72 giờ, nên đánh giá một kiến trúc có khả năng:

- Durable queue/spool trên đĩa với retention và disk sizing riêng.
- Nhiều receivers/regions hoặc failover đã test.
- WAL/collector được thiết kế với RPO tương ứng, không chỉ Prometheus server mặc định.
- Remote ingestion quotas đủ để catch-up nhanh sau khôi phục.
- Replay/backfill và deduplication được nhà cung cấp hỗ trợ.
- Giám sát end-to-end receipt và báo cáo gaps.

Mỗi thành phần thêm vào cũng cần monitor capacity, write failures và checkpoint progression. Không hứa zero data loss khi chưa chứng minh kiến trúc.

## 13. Mô phỏng an toàn trước production

Không cần và không nên cố gây outage production để học. Trong một **môi trường lab cô lập**, có thể triển khai Prometheus, một receiver tương thích và một exporter tạo lượng mẫu hữu hạn.

### 13.1. Thiết lập bài lab

Ví dụ cấu hình sender, chỉ dùng trên môi trường được phép:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: demo
    static_configs:
      - targets: [demo-exporter:9100]

remote_write:
  - name: demo-remote
    url: http://demo-receiver:9009/api/v1/push
    remote_timeout: 5s
    queue_config:
      capacity: 4000
      max_samples_per_send: 1000
      min_shards: 1
      max_shards: 5
      min_backoff: 100ms
      max_backoff: 3s
~~~

Địa chỉ/port là ví dụ. Receiver cụ thể có thể dùng path khác, cần kiểm tra docs. Trong lab mới có thể cho receiver trả 503 hoặc tạm thời ngắt đường mạng để quan sát ảnh hưởng; **không thực hiện ở production**.

### 13.2. Quan sát theo timeline

| Bước | Điều kỳ vọng | Metric cần theo dõi |
| --- | --- | --- |
| Receiver khỏe | Sent rate gần ingest rate, lag thấp | samples_total, highest_sent timestamp |
| Receiver bắt đầu 503 | Retry tăng, sent rate giảm | retried, pending, HTTP logs |
| Queue gần đầy | Pending đạt giới hạn, WAL reader chậm | pending, WAL watcher |
| Receiver hồi phục | Retries giảm, sent rate vượt incoming | sent rate, lag |
| Backlog xả xong | Lag về baseline | highest_sent, queue progress |
| Outage quá dài | Có thể mất khả năng replay phần WAL cũ | dropped/failed, remote query gaps |

**Quan sát cần tính điều kiện:** pending có thể khác hình minh họa theo số series, batch size, shard rebalancing và phiên bản. Không ép một ngưỡng queue cố định rồi cho rằng mọi deployment phải khớp.

### 13.3. Thí nghiệm so sánh capacity và batch size

Chạy hai lần lab độc lập với cùng exporter/load, thay từng tham số:

- Lần A: `capacity=4000`, `max_samples_per_send=1000`.
- Lần B: `capacity=8000`, `max_samples_per_send=1000`.

So sánh pending peaks, RSS, thời gian catch-up và WAL reader stall. Nếu B có pending nhiều hơn nhưng không tăng throughput sau hồi phục, capacity lớn chỉ cho thêm memory buffering, không giải quyết receiver bottleneck.

Sau đó giữ capacity cố định, đổi batch size và quan sát duration/413/429; phải điều chỉnh với receiver constraints.

### 13.4. Kiểm thử receiver không retry 4xx

Trong lab, mô phỏng URL path sai (404) hoặc credential sai (401). Quan sát:

- Counters nonrecoverable failures tăng.
- Retry behavior khác với lỗi 503.
- Một số samples không tới remote dù local vẫn đủ.
- Sửa cấu hình không bảo đảm sender tự gửi lại những batches đã được coi là permanent failures.

Dùng lỗi giả ở lab là đủ; không cần làm hỏng production receiver.

## 14. Các sai lầm vận hành thường gặp

| Sai lầm | Vì sao sai | Cách đúng |
| --- | --- | --- |
| “Prometheus giữ 15 ngày local nên remote tự backfill 15 ngày” | Remote writer đọc WAL, không tự scan blocks cũ | Dùng quy trình backfill riêng nếu backend hỗ trợ |
| “Receiver trả 2xx nghĩa là remote query đầy đủ ngay” | Có thể có ingest/index/query lag | Đối soát theo backend SLO |
| “Pending không tăng nữa nghĩa backlog không tăng” | Queue có thể đầy và reader đã block | Xem timestamp lag/WAL progress |
| “Tăng max_shards sẽ cứu receiver 429” | Có thể làm receiver quá tải hơn | Sizing receiver quota và concurrency |
| “capacity lớn sẽ giúp chịu outage nhiều ngày” | Memory queues hữu hạn, WAL vẫn truncate | Kiến trúc buffer/replication phù hợp |
| “Retry mọi 4xx là an toàn” | 401/400/413 cần sửa, retry vô ích | Phân loại lỗi theo HTTP status |
| “429 luôn retry” | Mặc định có thể không retry | Kiểm tra `retry_on_http_429` |
| “5xx retry thì không thể mất mẫu” | Outage dài vượt giới hạn WAL | Đặt alert trước WAL expiry |
| “Local up=1 nghĩa remote khỏe” | Local scrape độc lập remote | Monitor sender và receiver riêng |
| “Samples_total tăng là mọi metric type đã gửi” | Histograms/exemplars counters khác | Kiểm tra type-specific metrics |
| “sample_age_limit cứu đầy đủ lịch sử” | Nó có thể chủ động drop samples cũ | Dùng khi chấp nhận dữ liệu mất |
| “Tắt remote_write ngay để giảm backlog” | Có thể làm mất tiến độ, sai chiến lược | Lập kế hoạch thay đổi/restart có kiểm soát |
| “Xóa WAL khi disk-full sẽ đẩy dữ liệu remote nhanh hơn” | Mất dữ liệu và không tạo replay | Giữ WAL, sửa root cause/disk |
| “Chỉ nhìn retries, bỏ qua failed/dropped” | 4xx và policy drops có thể mất samples mà retry không tăng | Theo dõi đủ counters |
| “Đổi protocol v2 luôn nhanh hơn” | Receiver có thể không hỗ trợ | Test compatibility, metadata/ACK semantics |
| “Dùng cron curl POST JSON tới remote write” | Protocol không phải JSON | Dùng sender/tool hỗ trợ remote write đúng schema |
| “Tổng timestamp lag của replicas sẽ cho backlog chính xác” | Mốc thời gian không phải count, có thể khác labels/clock | Theo dõi từng instance/endpoint |
| “Alert lag tại 120 phút là đủ” | Không còn margin ứng cứu/catch-up | Cảnh báo sớm theo SLO |
| “Thay no-data thành 0 trong Grafana” | Che mất dữ liệu thực | Phân biệt missing và zero |
| “Rollback filter tự khôi phục lịch sử đã bị drop” | Samples cũ không tự backfill | Đối soát gaps và recovery riêng |

## 15. Bài tập tự đánh giá có đáp án

### Bài 1 — Đường đi của sample

Một sample mới từ `checkout` được gửi remote qua những thành phần chính nào?

**Đáp án:** Scrape → local TSDB/WAL → remote-write WAL reader → shard queue → HTTP batch POST → receiver. PromQL/Grafana local vẫn có thể dùng TSDB khi receiver down.

### Bài 2 — Shard queue đầy

Một shard đầy trong khi các shards khác còn chỗ. Reader có thể tiếp tục đọc vô hạn từ WAL vào mọi shard không?

**Đáp án:** Không. Tài liệu Prometheus mô tả khi một shard queue full, việc đọc WAL/phân phối vào shards có thể bị block.

### Bài 3 — HTTP 503

Receiver trả HTTP 503 trong 10 phút. Sender thường làm gì?

**Đáp án:** Retry request với backoff vì đây là lỗi 5xx recoverable. Vẫn cần theo dõi backlog và WAL availability.

### Bài 4 — HTTP 401

Receiver trả 401 do token hết hạn. Tăng `max_shards` có ích không?

**Đáp án:** Không. Đây thường là nonrecoverable 4xx, cần sửa auth/credential; tăng shards chỉ phát thêm requests bị từ chối.

### Bài 5 — HTTP 429

Prometheus mặc định có retry 429 không?

**Đáp án:** Theo config reference được kiểm tra, `retry_on_http_429` mặc định **false** và là tùy chọn experimental; cần xem version/config trước khi kết luận.

### Bài 6 — Dung lượng WAL

Local Prometheus giữ TSDB 15 ngày. Remote receiver down ba giờ rồi phục hồi. Có bảo đảm tự gửi lại ba giờ samples từ blocks không?

**Đáp án:** Không. WAL-based remote write thường có giới hạn replay khoảng hai giờ; persisted blocks local không được tự scan để backfill.

### Bài 7 — Backlog sau outage

Nguồn có 8.000 samples/s, receiver down 30 phút. Backlog lý tưởng tích lũy bao nhiêu?

**Đáp án:** `8.000 × 1.800 = 14.400.000 samples`.

### Bài 8 — Catch-up time

Sau khi receiver hồi phục, throughput gửi thành công 12.000/s và nguồn tiếp tục tạo 8.000/s. Backlog 14,4 triệu sẽ cần bao lâu?

**Đáp án:** Throughput dư 4.000/s; cần `14.400.000/4.000 = 3.600s = 60 phút`, giả sử không mất WAL và rates ổn định.

### Bài 9 — Không đủ capacity

Nguồn 8.000/s, receiver bền vững 7.000/s. Backlog sẽ giảm không?

**Đáp án:** Không. Backlog tăng khoảng 1.000/s, tương đương 3,6 triệu samples mỗi giờ nếu điều kiện giữ nguyên.

### Bài 10 — Pending và WAL

`samples_pending` đứng ở 100.000 trong lúc receiver down, có nghĩa backlog không tăng thêm?

**Đáp án:** Không. Queue có thể đã đầy và reader bị block; WAL chưa đọc vẫn tiếp tục tích lũy samples.

### Bài 11 — capacity

Bạn tăng capacity từ 10.000 lên 100.000. WAL retention tăng mười lần?

**Đáp án:** Không. Capacity là memory buffer mỗi shard, tăng RAM và burst tolerance chứ không thay cơ chế WAL checkpoint/truncation.

### Bài 12 — max_shards

Shards desired chạm max nhưng receiver đang liên tục trả 429 vì hết quota. Hành động tốt hơn là gì?

**Đáp án:** Xác minh/nâng quota hoặc giảm ingest rate; tăng concurrency dễ làm throttling trầm trọng hơn.

### Bài 13 — sample_age_limit

Đặt `sample_age_limit: 30m` khi backlog nhiều giờ có thể gây hậu quả gì?

**Đáp án:** Sender có thể chủ động bỏ samples quá 30 phút để tiến tới hiện tại; remote mất lịch sử. Không dùng nếu RPO yêu cầu giữ dữ liệu đó.

### Bài 14 — Vì sao retry không đủ?

Bạn thấy `samples_retried_total` tăng, nhưng không thấy `samples_failed_total`. Có thể khẳng định dữ liệu không bị mất không?

**Đáp án:** Không. Có thể mất do WAL expiry, sample_age_limit, filtering, hoặc dữ liệu chưa tới receiver; cần xem dropped counters, timestamps và remote query gaps.

### Bài 15 — Local và remote lệch

Local `up{job="checkout"}=1`, remote query không có `up` trong 20 phút. Có thể kết luận scrape lỗi không?

**Đáp án:** Không. Có thể remote write backlog/receiver down, nhãn/tenant/retention khác hoặc write relabel filtering.

### Bài 16 — Batch size

Receiver trả 413 với batches lớn. Có thể giảm trường nào?

**Đáp án:** Xem `max_samples_per_send`, body limits, compression và receiver settings. Chỉ giảm batch khi đã xác minh đúng nguyên nhân.

### Bài 17 — Timestamp lag

`time() - queue_highest_sent_timestamp_seconds` liên tục tăng nhưng không có incoming samples. Có chắc receiver down?

**Đáp án:** Không. Khi không có samples mới, sent timestamp cũng đứng yên; cần guard theo incoming rate và điều kiện time series có hoạt động.

### Bài 18 — Cảnh báo trước giới hạn WAL

Vì sao alert đầu tiên khi lag đúng 120 phút là quá muộn?

**Đáp án:** WAL có thể đã truncate vùng cũ, chưa có thời gian ứng cứu và còn cần catch-up. Cần threshold sớm có buffer margin phù hợp RPO.

### Bài 19 — Remote Write 2.0

Có nên đổi `protobuf_message` sang v2 chỉ vì muốn giảm retries?

**Đáp án:** Không. Sender/receiver phải hỗ trợ đúng protocol; sai schema có thể tạo HTTP 400 permanent failures. Cần interoperability tests.

### Bài 20 — Backfill

WAL đã truncate nhưng local TSDB blocks còn. Chạy restart Prometheus có tự phát lại các blocks đó không?

**Đáp án:** Không. Cần pipeline/import/backfill được backend hỗ trợ, với kiểm tra duplicate/out-of-order/tenant labels.

### Bài 21 — Kiểm thử không gây sự cố

Bạn muốn học cách phản ứng với 503. Có cần ngắt receiver production không?

**Đáp án:** Không. Dùng receiver và sender cô lập trong lab, quan sát queue/retry/lag rồi khôi phục.

### Bài 22 — Failures khác retries

Hai metrics `samples_retried_total` và `samples_failed_total` khác nhau thế nào?

**Đáp án:** Retried ghi samples trong những lần gửi lỗi recoverable được thử lại; failed ghi samples lỗi nonrecoverable. Cần xem cả dropped counters và receiver-side ingest nếu muốn xác nhận mức mất dữ liệu.

## 16. Checklist vận hành remote write khi receiver gián đoạn

- [ ] Biết chính xác sender Prometheus, receiver và remote endpoint name/tenant.
- [ ] Phân biệt local scrape/TSDB availability với remote data availability.
- [ ] Hiểu mỗi `remote_write` endpoint có queue manager/shards riêng.
- [ ] Biết pipeline WAL reader → shard queue → batch POST.
- [ ] Hiểu queue full có thể block WAL reader trên pipeline.
- [ ] Không lấy pending memory queue làm tổng WAL backlog.
- [ ] Hiểu 5xx thường retry với backoff; 4xx khác 429 thường không retry.
- [ ] Kiểm tra policy `retry_on_http_429` và quotas của receiver.
- [ ] Không tăng shards khi receiver đang quá tải mà chưa có đo lường.
- [ ] Tính RAM budget trước khi tăng capacity/shards/batch size.
- [ ] Phân biệt `batch_send_deadline` với `remote_timeout` và WAL retention.
- [ ] Hiểu `sample_age_limit` có thể chủ động loại mẫu quá cũ.
- [ ] Cảnh báo sớm hơn đáng kể giới hạn khoảng hai giờ của WAL-based remote write thường.
- [ ] Không giả định local TSDB 15 ngày sẽ được remote tự backfill.
- [ ] Đo `samples_pending`, sent rate, retries, failed và dropped samples.
- [ ] Kiểm tra nhãn endpoint/replica khi tổng hợp metrics.
- [ ] Kiểm tra type-specific counters cho histograms/exemplars nếu có.
- [ ] Đo highest sent timestamp và kiểm tra trường hợp không có incoming samples.
- [ ] Đối chiếu newest enqueued timestamp và WAL reader progress.
- [ ] Tính backlog và thời gian catch-up từ throughput dư thực.
- [ ] Biết `R_out <= R_in` thì backlog không thể tự hết.
- [ ] Theo dõi receiver query/ingest health ngoài metrics sender.
- [ ] Phân loại DNS/TLS/auth/429/5xx/400/413 thay vì retry bừa.
- [ ] Có runbook bảo vệ local TSDB và disk/WAL trong outage.
- [ ] Không xóa WAL/chunks/blocks để chữa remote backlog.
- [ ] Chỉ đổi protocol 1.0/2.0 khi receiver hỗ trợ và đã test.
- [ ] Sau receiver recovery, chờ catch-up được xác minh trước khi đóng incident.
- [ ] Đối soát time ranges và metric labels giữa local/remote.
- [ ] Xác định dữ liệu remote mất thật và không mặc định backfill.
- [ ] Với nhu cầu outage nhiều ngày, thiết kế durable buffering/failover phù hợp.
- [ ] Test recovery ở lab và xem khả năng retry/backpressure của backend thật.
- [ ] Ghi rõ RPO, owner, escalation, rollback và tác động tới Grafana/alerts.


**Điểm cốt lõi:** Prometheus remote write **gửi từ WAL qua shard queues với retry/backoff**, nhưng khi receiver không theo kịp, một shard đầy có thể chặn WAL reader, khiến backlog tích lũy ngoài memory queue. Sender có thể thử lại các lỗi tạm thời, nhưng **WAL-based replay không kéo dài vô hạn**; outage kéo dài có thể tạo khoảng dữ liệu không tự gửi bù dù local TSDB vẫn có lịch sử. Một kế hoạch vận hành an toàn phải đo **lag, pending, retry, failed, dropped, WAL progress và receiver capacity**, đồng thời xác định rõ khi nào cần backfill hay cải thiện kiến trúc buffering.

## Tài liệu tham khảo

- [Prometheus — Remote write tuning: WAL, shard queues, backpressure, giới hạn 2 giờ và các tham số](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration: remote_write, queue_config, sample_age_limit, retry_on_http_429](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)
- [Prometheus — Storage: WAL segments, Head, TSDB blocks và retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write 1.0 specification: retries, ordering, HTTP status](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification: HTTP 429, 5xx, backoff và protocol](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — Agent mode: giới hạn WAL buffer riêng](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Remote write implementation metrics: queue manager](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Grafana Labs — How to troubleshoot remote write issues in Prometheus](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/)
- [Prometheus — promtool: kiểm tra cấu hình](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
