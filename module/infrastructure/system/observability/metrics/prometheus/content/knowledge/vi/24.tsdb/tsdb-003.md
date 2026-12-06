# Khôi phục WAL sau khi tiến trình khởi động lại

## Mục tiêu bài học

Prometheus lưu time series vào TSDB cục bộ. Những sample mới nhất chưa được ghi hoàn chỉnh thành block lịch sử cần một cơ chế để **phục hồi sau khi tiến trình ngừng đột ngột**. Cơ chế chính là **Write-Ahead Log (WAL)**: ghi các record cần thiết trước khi coi quá trình cập nhật dữ liệu hoàn tất, sau đó dùng chúng để tái dựng phần dữ liệu gần đây khi khởi động lại.

Trong bài này, ta sẽ quan sát quá trình từ **scrape → TSDB head → WAL/checkpoint → restart → replay → ready**, phân biệt điều gì được bảo vệ, điều gì vẫn có nguy cơ mất và cách kiểm tra mà không can thiệp phá hủy storage.

Bài thuộc chương **TSDB** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, phục vụ mục tiêu vận hành Prometheus từ scrape, discovery/relabeling đến PromQL, rules, lưu trữ, Grafana và xử lý performance/cardinality.

Sau bài học, bạn có thể:

1. Giải thích vì sao **TSDB head** cần WAL dù Prometheus đã có các blocks trên đĩa.
2. Nhận dạng `wal/`, `checkpoint.*`, `chunks_head/` và những thư mục block được đặt theo ULID.
3. Mô tả WAL replay sau restart, bao gồm phục hồi series identity, sample và những records khác theo định dạng/phiên bản.
4. Phân biệt **healthy**, **ready**, hoàn tất replay và **scrape đã hoạt động**.
5. Đọc `GET /api/v1/status/walreplay`, các dòng log startup và các self-metrics liên quan.
6. Đo/điều tra startup chậm do WAL, disk I/O, cardinality, lỗi filesystem hoặc phiên bản không tương thích.
7. Phân biệt restart an toàn, crash, persistent-volume loss, corrupt WAL và remote-write backlog.
8. Kiểm tra sự liên tục của counter/series trước và sau restart, tránh kết luận sai từ `rate()`, staleness và query lookback.
9. Áp dụng quy trình phục hồi an toàn: **dừng thao tác thay đổi, giữ nguyên bằng chứng, sao lưu/restore có kiểm soát và không xóa WAL tùy tiện**.
10. Thực hiện các bài tập, checklist readiness và kiểm chứng dữ liệu.

**Luận điểm trung tâm:** WAL giúp Prometheus **tái dựng TSDB head sau restart**, nhưng không phải cơ chế backup hoặc bảo đảm “không bao giờ mất sample” trong mọi sự cố phần cứng, filesystem, cấu hình storage hay thao tác con người.

## 1. Vì sao TSDB head cần cơ chế khôi phục?

### 1.1. Dòng đời dữ liệu từ scrape đến block

Một ứng dụng xuất:

~~~text
http_requests_total{job="checkout",instance="app-1:8080",code="200"} 12000
http_requests_total{job="checkout",instance="app-1:8080",code="500"} 80
~~~

Prometheus scrape các sample theo `scrape_interval`, xác định time series bằng **tên metric và toàn bộ tập labels**, sau đó chèn sample vào TSDB.

Dữ liệu mới được giữ trong **head** để phục vụ query gần thời gian thực. Một số phần có thể đã nằm trong các chunk memory-mapped trên đĩa, nhưng head chưa giống một block lịch sử hoàn chỉnh (index/chunks/metadata đã finalize). Prometheus định kỳ tạo persisted blocks và compaction chúng.

Nếu chỉ dựa vào RAM, process crash sẽ làm mất các sample chưa thành block. Vì vậy TSDB ghi các bản ghi cần thiết vào **WAL** để có thể phát lại khi mở database.

~~~mermaid
flowchart LR
  A["Application / Exporter"] --> B["Prometheus scrape"]
  B --> C["TSDB append"]
  C --> D["TSDB head<br/>active series/chunks"]
  C --> E["WAL segments<br/>write-ahead records"]
  D --> F["Periodic block cut / compaction"]
  F --> G["Persisted TSDB blocks"]
  E --> H["Startup WAL replay"]
  H --> I["Reconstructed head"]
  I --> J["Ready, query, scrape"]
~~~

Sơ đồ ở mức khái niệm; thứ tự thực tế còn có load snapshot/checkpoint, memory-mapped head chunks và các thao tác khởi tạo khác. **WAL replay không tạo lại mọi dữ liệu đã thành persisted blocks từ đầu.**

### 1.2. Phân biệt head, WAL và block

| Thành phần | Nội dung/vai trò | Khi restart |
|---|---|---|
| **TSDB head** | Time series và những sample gần đây, có cấu trúc in-memory và on-disk hỗ trợ | Cần phục hồi trạng thái để query và ingest tiếp |
| **WAL** | Các records phục vụ durability/replay cho dữ liệu chưa hoàn chỉnh thành block | Đọc/phát lại những phần còn cần thiết |
| **Checkpoint** | Trạng thái rút gọn từ phần WAL cũ khi checkpoint/truncation | Là điểm khởi đầu thích hợp khi replay, thay vì phát lại toàn bộ lịch sử |
| **`chunks_head/`** | Các head chunks trên đĩa có thể memory-map | Được load/phục hồi kết hợp với metadata/WAL theo implementation |
| **Persisted TSDB blocks** | Blocks chứa index, chunks và metadata của khoảng đã được đóng | Mở như dữ liệu lịch sử; không phải mọi block đều được “replay như WAL” |
| **Remote storage** | Backend ngoài cục bộ qua remote write/read hoặc cơ chế khác | Có quy trình độ bền/phục hồi riêng, không thay thế trực tiếp WAL local |

**Không nhầm:** `wal/` là nơi chứa **nhật ký phục hồi**, không phải “một thư mục block nén” và không phải database lịch sử duy nhất. Một file WAL chưa thành block có thể được biểu diễn lớn hơn dữ liệu đã compact.

### 1.3. Ví dụ mất điện giữa hai lần compaction

Giả sử:

- 09:00–10:00: ứng dụng đang gửi samples; có dữ liệu nằm trong head.
- 10:05: host bị mất điện đột ngột.
- 10:10: host khởi động, volume TSDB cũ vẫn còn nguyên.
- Prometheus mở database, xử lý checkpoint/head chunks và phát lại phần WAL cần thiết.
- Khi TSDB sẵn sàng, những sample đã được ghi đủ bền có thể xuất hiện lại trong query và việc scrape tiếp tục.

**Điều kiện:** Volume đúng đã được mount, WAL/chunks không bị hỏng nặng, version tương thích, filesystem đảm bảo ngữ nghĩa lưu trữ cần thiết và record đã được ghi bền. Những samples vẫn ở network queue, exporter hoặc chưa hoàn tất append/sync có thể không phục hồi được.

Nếu **persistent volume mất hẳn**, WAL cũng mất theo; restart trên volume trống không thể phát lại dữ liệu cũ. Khi đó cần backup/restore hoặc remote backend, không phải “đợi replay lâu hơn”.

## 2. Bố cục storage: nhận diện WAL trên đĩa

### 2.1. Một ví dụ thư mục dữ liệu

~~~text
/prometheus-data/
├── 01J...BLOCK_A/
│   ├── chunks/
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01J...BLOCK_B/
│   ├── chunks/
│   ├── index
│   └── meta.json
├── chunks_head/
│   └── 000001
├── wal/
│   ├── 000000052
│   ├── 000000053
│   ├── 000000054
│   └── checkpoint.00000051/
│       └── 00000000
└── lock
~~~

Đây là **sơ đồ minh họa**, không phải danh sách bắt buộc ở mọi phiên bản hay mọi thời điểm. Một Prometheus mới cài có thể chưa có persisted block, checkpoint hoặc `chunks_head` cụ thể; tên lock/segment và số lượng files có thể khác.

Theo tài liệu lưu trữ Prometheus hiện hành:

- WAL nằm trong thư mục `wal` của TSDB path.
- WAL thường chia thành **segments 128 MB**.
- Prometheus giữ **ít nhất ba WAL files** và ở hệ thống ingest lớn có thể giữ nhiều hơn nhằm bảo toàn khoảng dữ liệu WAL cần thiết.
- Dữ liệu được tổ chức thành các persisted blocks cơ sở khoảng **2 giờ**, sau đó có thể compaction thành blocks lớn hơn.
- WAL records thô có thể chiếm **nhiều dung lượng hơn** so với blocks đã nén.

Các giá trị trên là mô tả mặc định/thiết kế thường gặp, **không phải hợp đồng cố định về dung lượng mỗi hệ thống** hay lời khuyên tự thay đổi số segments.

### 2.2. Series records và sample records

Một sample như:

~~~text
http_requests_total{job="checkout",instance="app-1:8080"} 12345 @T
~~~

không thể được tái dựng chỉ từ con số 12345: nó cần định danh **series và label set**. WAL format hỗ trợ các record liên quan series metadata và samples, đồng thời có những record khác theo phiên bản/tính năng (ví dụ exemplars, histograms và các kiểu record mới).

Khái niệm replay:

1. Khôi phục mối liên hệ giữa series reference và label identity.
2. Áp dụng những samples và records còn cần cho head.
3. Tôn trọng thứ tự/kiểm tra hợp lệ, phạm vi đã checkpoint/compacted và trạng thái dữ liệu trên đĩa.
4. Xây lại khả năng query/append của head khi hoàn tất.

Không cần decode WAL bằng tay trong quy trình vận hành thông thường. Một segment là **định dạng nhị phân**, không phải CSV hay text; lệnh `cat wal/000000054` không cho nội dung có ý nghĩa và có thể làm terminal lẫn lộn.

### 2.3. Checkpoint không phải “backup TSDB hoàn chỉnh”

Khi Prometheus tạo checkpoint để dọn các segments cũ không còn cần, dữ liệu cần cho replay được lưu ở trạng thái phù hợp trong `checkpoint.*`, rồi các segments tương ứng có thể được cắt giảm.

**Checkpoint không có nghĩa**:

- Toàn bộ dữ liệu retention đã được bảo vệ riêng.
- Có thể xóa mọi WAL segment sau checkpoint.
- Có thể sao chép một checkpoint đơn độc để dựng lại một TSDB mới với đầy đủ lịch sử.
- Có thể tự đổi tên checkpoint hoặc đánh lại số WAL segments để “bỏ qua đoạn hỏng”.

Prometheus cần phối hợp **checkpoint + WAL còn lại + head chunks + persisted blocks**, theo định dạng và phiên bản TSDB đang chạy. Thao tác xóa/di chuyển bất kỳ thành phần nào mà không hiểu phụ thuộc có thể làm mất dữ liệu hoặc khiến server không khởi động.

## 3. Quá trình khởi động lại và WAL replay

### 3.1. Các pha khái niệm

~~~mermaid
flowchart TD
  A["Process starts with TSDB path"] --> B{"Storage path usable?<br/>lock / permissions / disk"}
  B -- "No" --> E["Startup error; preserve evidence"]
  B -- "Yes" --> C["Open persisted blocks & metadata"]
  C --> D["Load head snapshot / m-mapped chunks<br/>if present and supported"]
  D --> F["Read checkpoint if applicable"]
  F --> G["Replay needed WAL segments / records"]
  G --> H{"Replay successful?"}
  H -- "No" --> E
  H -- "Yes" --> I["Initialize ingestion, rules & web services"]
  I --> J["Ready; continue scrape & queries"]
~~~

Đây là luồng giúp học, không khẳng định chính xác thứ tự mọi goroutine hoặc log line của mọi phiên bản. Một số bước có thể hoán đổi/có điều kiện theo implementation.

### 3.2. Mở TSDB cùng đường dẫn dữ liệu

Prometheus thường nhận data path qua cấu hình/flag khởi động liên quan `storage.tsdb.path`. Nếu lần chạy mới dùng **đường dẫn hoặc volume khác**, server có thể khởi động với TSDB rỗng mà không báo WAL corrupted.

Luôn xác minh ba yếu tố:

- Tiến trình đang chạy ở **mode server TSDB** hay mode khác (ví dụ Agent có semantics WAL/retention khác)?
- Data directory thực trỏ tới **persistent volume cũ** hay vùng dữ liệu mới?
- UID/GID, owner và quyền truy cập đã được giữ sau restart/rollout chưa?

“Process ready nhưng không thấy lịch sử” không nhất thiết là WAL replay không hoạt động; có thể đã mount sai volume.

### 3.3. Đọc checkpoint và những WAL segments còn cần

Trước replay, Prometheus cần tìm ra trạng thái head đã được giữ trên đĩa và điểm bắt đầu phát WAL phù hợp. Nếu có checkpoint hợp lệ, nó có thể rút ngắn công việc so với quét toàn bộ những segments cũ.

Trong log, có thể thấy các thông điệp kiểu:

~~~text
Replaying on-disk memory mappable chunks if any
On-disk memory mappable chunks replay completed
Replaying WAL, this may take a while
WAL checkpoint loaded
WAL segment loaded
WAL replay completed
~~~

**Không giả định mọi dòng đều luôn xuất hiện** hoặc có thứ tự identical trên mọi release. Có hệ thống không có checkpoint; các thời lượng có thể rất ngắn và một số thông điệp thay đổi giữa phiên bản.

### 3.4. Tái dựng head và trở về phục vụ

Sau khi replay và khởi tạo các subsystem cần thiết hoàn tất, tiến trình có thể đạt readiness và tiếp tục scrape. Tại thời điểm đó:

- Các samples đã phục hồi có thể được truy vấn trong khoảng thời gian còn nằm trong TSDB.
- Raw counter đã phục hồi **không nhất thiết tăng liên tục về mặt giá trị** nếu exporter cũng restart/reset counter.
- Một số time series có thể stale/absent trong khoảng Prometheus downtime.
- Rate/alerting rules cần thêm dữ liệu mới nếu cửa sổ thiếu đủ samples.
- Remote write có thể cần đồng bộ lại queue, có trạng thái backlog riêng.

**Replay hoàn tất không đồng nghĩa tất cả targets, dashboard và alerts đã trở về bình thường.** Phải kiểm tra các tầng tiếp theo.

## 4. Quan sát WAL replay bằng HTTP API

### 4.1. Endpoint sử dụng ngay cả khi chưa ready

Prometheus cung cấp:

~~~text
GET /api/v1/status/walreplay
~~~

Đây là endpoint **đọc trạng thái**, không kích hoạt replay. Theo tài liệu Prometheus, endpoint được cung cấp **trước khi server được đánh dấu ready**, nhằm theo dõi tiến độ WAL replay trong lúc startup.

Ví dụ một request ở lab:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay
~~~

Response mang envelope thường gặp:

~~~json
{
  "status": "success",
  "data": {
    "state": "in progress"
  }
}
~~~

JSON trên chỉ là ví dụ **rút gọn**, không tuyên bố đó là đầy đủ các trường mà server trả. Tài liệu chính thức mô tả thêm số segments đã đọc, tổng số cần replay và tiến độ; nhưng **tên các trường trong phần mô tả và JSON ví dụ của tài liệu không hoàn toàn thống nhất** (có bản dùng `read/total/progress` trong mô tả nhưng ví dụ hiển thị `min/max/current`). Vì vậy, khi viết script cần xem response thực và version cụ thể trước khi phân tích giá trị số.

### 4.2. Các trạng thái chính

| `data.state` | Ý nghĩa | Diễn giải vận hành |
|---|---|---|
| `waiting` | WAL replay chưa bắt đầu | Có thể đang ở pha khởi động khác |
| `in progress` | Đang thực hiện WAL replay | Chưa coi TSDB đã phục hồi xong |
| `done` | WAL replay đã kết thúc | Vẫn cần xác nhận readiness và đường scrape/query |
| Field/endpoint thiếu | Chưa hỗ trợ, khác schema, proxy lỗi hoặc process chưa mở endpoint | Kiểm tra HTTP status, build version và logs |

Không dựa vào một lần đọc `waiting` rồi kết luận replay bị kẹt. Cần xem **thời gian trôi qua, log startup và thay đổi của các chỉ số tiến độ**.

### 4.3. Đọc có chọn lọc với curl và jq

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq -r '.data.state // "unknown"'
~~~

Để tìm hiểu schema thực tế trong một lab có quyền:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq '.data'
~~~

Nếu cần lấy giá trị phần trăm chỉ **khi schema có field đó**:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq '.data | {state, progress: (.progress // null)}'
~~~

Output `progress=null` không chứng minh replay đạt 0%; nó có thể chỉ nói rằng server không xuất field `progress`. **Không tự tính `current/max` thành phần trăm** nếu chưa biết chính xác semantics của fields và version.

### 4.4. PowerShell 5.1

~~~powershell
$base = 'http://127.0.0.1:9090'
$wal = Invoke-RestMethod -Uri "$base/api/v1/status/walreplay" -Method Get
$wal.status
$wal.data.state
$wal.data
~~~

Có thể kiểm tra phiên bản:

~~~powershell
$build = Invoke-RestMethod -Uri "$base/api/v1/status/buildinfo" -Method Get
$build.data.version
$build.data.revision
~~~

Trên Windows PowerShell, `curl` có thể là alias của `Invoke-WebRequest`; sử dụng `Invoke-RestMethod` hoặc `curl.exe` theo môi trường thật. Trong production, xử lý riêng lỗi kết nối, lỗi HTTP 4xx/5xx và JSON không hợp lệ.

### 4.5. Endpoint không thay thế Prometheus logs

Thông tin replay API cho biết **trạng thái hiện tại**, nhưng log có thể cho biết:

- Đang mở block nào hoặc replay checkpoint nào.
- Segment nào được xử lý cuối cùng.
- Thời gian của từng pha mmap chunks/checkpoint/WAL.
- Có checksum/CRC/corruption hoặc lỗi đọc đĩa không.
- Có phải tiến trình restart lặp lại hay không.
- Lỗi permission, không đủ disk, I/O timeout.

Khi API unavailable nhưng process bắt đầu chạy, logs và sự kiện orchestrator có thể là nguồn chính để xác định startup thất bại tại đâu.

## 5. Healthy, ready và “khôi phục xong” là ba khái niệm khác nhau

### 5.1. Hai management endpoints

~~~bash
curl -i http://127.0.0.1:9090/-/healthy
curl -i http://127.0.0.1:9090/-/ready
~~~

- `/-/healthy`: endpoint liveness/health của HTTP server; một response HTTP 200 chủ yếu nói Prometheus có thể trả lời health check.
- `/-/ready`: endpoint readiness; HTTP 200 cho biết Prometheus đã được đánh dấu ready để phục vụ truy vấn.
- `/api/v1/status/walreplay`: thông tin về WAL replay khi startup, kể cả khi ready chưa đạt.

**Quan trọng:** Không đồng nhất “healthy=200” với “WAL replay đã hoàn thành” hay “mọi target đều up”.

### 5.2. Một timeline điển hình

| Mốc minh họa | Health | Ready | WAL state | Giải thích |
|---|---|---|---|---|
| 10:00:00 | Có thể chưa truy cập được | Chưa truy cập được | Chưa truy cập được | Process còn khởi tạo listener |
| 10:00:05 | 200 | 503 | `waiting`/`in progress` | HTTP sống nhưng TSDB chưa query-ready |
| 10:01:40 | 200 | 503 | `done` | Replay xong nhưng còn startup phases khác |
| 10:01:45 | 200 | 200 | `done` | Tiến trình ready; bắt đầu kiểm tra ingestion |
| 10:02:30 | 200 | 200 | `done` | Chỉ lúc này mới có thể kiểm tra các scrape cycles sau phục hồi |

Các trạng thái và thời gian trên là **kịch bản giả định**; không có bảo đảm mọi release sẽ có khoảng giữa `done` và `ready`. Hãy quan sát process thực.

### 5.3. Những phép kiểm tra sau readiness

Không chỉ dừng ở `/-/ready`. Chạy:

~~~promql
up{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

Ở lần đầu sau restart:

- `up` có thể chưa có sample mới nếu scrape chưa đến kỳ.
- `rate(...[5m])` có thể rỗng do ít hơn hai sample trong cửa sổ, hoặc phản ánh một cửa sổ có khoảng downtime.
- `prometheus_tsdb_head_series` cần self-scrape Prometheus để xuất hiện qua PromQL; nếu self-scrape chưa cấu hình, metric này không tự có trong query result.
- Alerting/recording rules có thể chưa có đủ dữ liệu để xác nhận tất cả phụ thuộc đã phục hồi.

Đừng dùng một panel PromQL rỗng ngay sau ready để kết luận WAL replay đã mất hết dữ liệu; cần kiểm tra raw counter và timestamp tại khoảng trước/sau restart.

### 5.4. Kubernetes probes và rollout

Trong Kubernetes, readiness probe nên phản ánh khả năng phục vụ thực tế, còn liveness/startup probes phải tránh **kill liên tục một process đang replay hợp lệ**. Nếu server bị kill trước khi hoàn tất WAL replay, vòng lặp restart có thể kéo dài sự cố.

Lưu ý:

- Dùng startup probe hoặc cấu hình ngưỡng thích hợp để cho phép thời gian khởi động tăng khi TSDB lớn.
- Không dùng liveness probe quá gắt khi một restart hợp lệ cần thời gian replay dài.
- Readiness có thể dùng `/-/ready`; liveness dùng `/-/healthy` hoặc cấu hình theo khuyến nghị của chart/operator hiện hành.
- Cấu hình phải được kiểm chứng với lượng WAL/cardinality thật, không dựa trên thời gian lab bé.
- Đặt probe trên đúng port/path và xét reverse proxy nếu có.

Đây là nguyên tắc Kubernetes chung; ngưỡng `failureThreshold` và `periodSeconds` cần đo cho mỗi hệ thống, không có bộ số cố định đúng cho tất cả.

## 6. Đọc log khởi động để xác định pha chậm

### 6.1. Dòng log mẫu và ý nghĩa

~~~text
Replaying on-disk memory mappable chunks if any
On-disk memory mappable chunks replay completed
Replaying WAL, this may take a while
WAL checkpoint loaded
WAL segment loaded
WAL replay completed
TSDB started
Server is ready to receive web requests.
~~~

Các thông điệp trên xuất hiện ở nhiều bản Prometheus nhưng **nội dung, thứ tự, field JSON/logfmt và độ chi tiết có thể khác**. Chúng là dấu mốc điều tra, không phải machine-readable API ổn định.

| Log marker | Điều nên xác minh |
|---|---|
| `Replaying on-disk memory mappable chunks` | Có `chunks_head` cần được load không; duration thế nào |
| `WAL checkpoint loaded` | Có checkpoint hợp lệ và được nhận diện không |
| `WAL segment loaded` | Segment index/max, tiến độ và lỗi đọc |
| `WAL replay completed` | Tổng duration, breakdown theo pha nếu có |
| `TSDB started` | Storage đã được mở theo đường dẫn mong đợi chưa |
| `Server is ready...` | Chỉ báo startup đã vượt readiness của HTTP server |
| `Corruption / repair / error` | Đã có recovery lỗi, mất dữ liệu tiềm ẩn hoặc cần can thiệp |

### 6.2. Xem log theo môi trường

**Systemd:**

~~~bash
journalctl -u prometheus --since '2026-12-06 09:00:00' --no-pager
~~~

**Docker:**

~~~bash
docker logs --since 30m prometheus
~~~

**Kubernetes:**

~~~bash
kubectl logs -n observability deploy/prometheus --since=30m
~~~

Các tên `prometheus`, namespace `observability` và deployment là **ví dụ**. Với StatefulSet/pod HA thực, chọn chính xác pod/container cần xem. Nếu container vừa restart, có thể cần `kubectl logs --previous` cho container tương ứng; chỉ có log hiện tại đôi khi làm mất dấu lỗi startup trước.

Những lệnh trên chỉ **đọc log**; không khẳng định đã được chạy trong workspace hoặc trên cluster thực.

### 6.3. Phân tích thời gian theo pha

Giả sử:

~~~text
checkpoint_replay_duration = 1.2s
mmap_chunk_replay_duration = 4.0s
wal_replay_duration = 43.0s
total_replay_duration = 48.3s
~~~

Đây là số giả định, không phải benchmark. Nếu phần **WAL replay** chiếm phần lớn, điều tra số lượng records/series, storage I/O và CPU. Nếu mmap chunks chậm, điều tra disk read/corruption và số chunks. Nếu các pha replay nhanh nhưng readiness trễ lâu, cần xem **pha khởi tạo khác** như remote storage/rule manager/config loading.

Không suy ra nguyên nhân bằng cách so “43 giây quá chậm” nếu không có baseline theo dung lượng dữ liệu, phần cứng, cloud volume và số targets.

## 7. Các metrics để theo dõi recovery và sức khỏe TSDB

### 7.1. Self-metrics của Prometheus

Prometheus tự xuất metrics qua endpoint `/metrics`. Trong **Prometheus server mode** trên các phiên bản có hỗ trợ, những tên sau rất hữu ích:

| Metric | Loại/diễn giải chính | Cách dùng |
|---|---|---|
| `prometheus_tsdb_data_replay_duration_seconds` | Gauge thời lượng phục hồi dữ liệu trên disk của lần mở TSDB | So với các lần khởi động trước |
| `prometheus_tsdb_wal_corruptions_total` | Counter số corruption WAL mà server phát hiện | Xem có dấu hiệu corruption sau startup không |
| `prometheus_tsdb_mmap_chunk_corruptions_total` | Counter corruption của memory-mapped head chunks | Phân biệt lỗi chunk và WAL |
| `prometheus_tsdb_head_series` | Gauge series trong head | Đánh giá áp lực cardinality sau recovery |
| `prometheus_tsdb_head_chunks` | Gauge số chunks trong head | Xem quy mô dữ liệu head |
| `prometheus_tsdb_checkpoint_creations_failed_total` | Counter checkpoint creation failure | Đánh giá rủi ro truncation/checkpoint không khỏe |
| `prometheus_tsdb_head_truncations_failed_total` | Counter lỗi head truncation | Tìm lỗi cleanup/compaction |
| `prometheus_tsdb_wal_truncate_duration_seconds` | Summary về thời gian truncation WAL | Xem chi phí checkpoint/truncate trong vận hành |

Các tên được đối chiếu với instrumentation TSDB của Prometheus nhưng **cần kiểm tra tên thực trên phiên bản đang chạy** vì những metric bổ sung, loại và labels có thể thay đổi. Agent mode dùng các metrics với tiền tố riêng trong một số trường hợp.

### 7.2. Truy vấn sau khi ready

~~~promql
prometheus_tsdb_data_replay_duration_seconds
~~~

Ví dụ kết quả `{instance="prometheus-0:9090"} 48.3` nghĩa là self-metric mới nhất báo tổng replay khoảng **48,3 giây**. Không phải tốc độ WAL hay tốc độ scrape.

~~~promql
prometheus_tsdb_wal_corruptions_total
~~~

Đây là **counter**, không phải boolean health. Giá trị 0 trong một process hiện tại không chứng minh không có corruption ở đời process trước nếu metrics bị reset sau restart.

Để xem có lỗi checkpoint trong 24 giờ:

~~~promql
increase(prometheus_tsdb_checkpoint_creations_failed_total[24h])
~~~

Không thể dựa vào `increase` trên một counter mà **bản thân process đã ngừng scrape** trong thời gian khởi động để suy ra đầy đủ những gì đã xảy ra trước/giữa các restart. Cần ghép logs và metrics từ hệ thống giám sát bên ngoài.

### 7.3. Self-scrape chưa thể quan sát đầy đủ trong lúc replay

Nếu Prometheus tự scrape `localhost:9090/metrics`:

- Trong lúc replay, endpoint HTTP có thể đã mở nhưng Prometheus **chưa thực hiện scrape** vì chưa ready.
- Một external monitoring Prometheus khác có thể thu một số self-metrics nếu endpoint được phép truy cập và network sẵn sàng.
- Các metrics mới tính xong sau replay chỉ có ý nghĩa khi server đã xuất chúng.
- Nếu WAL replay khiến process bị restart loop, query self-metric trên chính TSDB process đó có thể không bao giờ có sample mới để cảnh báo.

Vì vậy, để giám sát **startup kéo dài**, ưu tiên orchestration status, readiness, logs, external synthetic check và HTTP WAL status endpoint từ bên ngoài.

### 7.4. Alerting sau khi process sẵn sàng

Một rule tham khảo cho một Prometheus giám sát **các Prometheus khác**:

~~~yaml
groups:
  - name: prometheus-storage-health
    rules:
      - alert: PrometheusWALCorruptionObserved
        expr: prometheus_tsdb_wal_corruptions_total > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus {{ $labels.instance }} đã ghi nhận WAL corruption"
~~~

Ngưỡng và cách route chỉ minh họa. Cần phân biệt alert **được đánh giá ở server giám sát độc lập** hay trên chính process lỗi. Nếu trên chính Prometheus đang replay, alert không thể phát trong khoảng chưa ready.

Một dashboard nên có các panels: replay duration, WAL corruption count, head series/chunks, process start time, disk usage, I/O latency, duration của scrape/compaction, và trạng thái health/ready từ hệ thống bên ngoài.

## 8. Vì sao WAL replay có thể kéo dài?

WAL replay phải đọc các records cần thiết và tái dựng dữ liệu/định danh trong head. Thời gian không chỉ phụ thuộc tổng MB của thư mục `wal`.

### 8.1. Những yếu tố phổ biến

| Yếu tố | Tác động có thể xảy ra | Cách kiểm tra |
|---|---|---|
| Số series/cardinality rất lớn | Tốn nhiều CPU/RAM để tái dựng labels/index/head | `head series`, TSDB stats trước restart, dashboard cardinality |
| Ingest rate rất cao | Nhiều samples/records cần replay | Sample ingestion metrics và kích thước WAL |
| Đĩa có IOPS/throughput thấp | Đọc segments/checkpoint/chunks chậm | Disk read latency, `iostat`, cloud volume metrics |
| Memory không đủ hoặc GC áp lực | Replay chậm, OOM kill hoặc restart loop | Container memory limit, kernel events, process RSS/heap |
| Checkpoint/snapshot lớn hoặc lỗi | Load state chậm hoặc phải replay nhiều hơn | Logs checkpoint, fallback behavior theo version |
| `chunks_head` có nhiều dữ liệu | Load mmap chunks và metadata tốn thời gian | Logs mmap replay duration và disk I/O |
| WAL corruption hoặc I/O error | Có thể dừng/repair gây mất dữ liệu | Lỗi cụ thể trong logs và metrics corruption |
| Persistent volume bị mount sai | Không có WAL cũ, server có thể lên rỗng | Data path/volume identity, directory metadata |
| Nhiều instance tranh cùng data path | Lock/file permission conflict hoặc corruption risk | Process identity, mount, lock errors |
| Feature flags/định dạng mới | Bản cũ không đọc được record mới khi downgrade | Buildinfo, flags, release notes/compatibility |
| Probe khởi động quá gắt | Container bị kill khi đang replay hợp lệ | Restart count, startup/liveness probe thresholds |

### 8.2. Cardinality và replay duration có quan hệ nhưng không tuyến tính

Nếu hai hệ thống đều có 10 GB WAL nhưng một hệ thống có vài nghìn series và hệ thống kia có hàng triệu series thay đổi nhanh, chi phí dựng lại **series identity, labels, postings/head state** có thể rất khác.

Không lấy “WAL 1 GB = X giây” từ một môi trường rồi áp dụng mọi nơi. Thời gian replay phụ thuộc hardware, cache, compression, record types, checkpoint, disk I/O, phiên bản và GC.

### 8.3. Kiểm tra tài nguyên ở Linux/Kubernetes (chỉ đọc)

Các lệnh minh họa, **không** được thực thi trong workspace người đọc bởi bài này:

~~~bash
# Xem dung lượng đĩa và TSDB path
df -h /prometheus-data
du -sh /prometheus-data/wal /prometheus-data/chunks_head

# Thống kê dung lượng WAL segments
find /prometheus-data/wal -maxdepth 1 -type f -printf '%f %s bytes\n'

# Xem sử dụng bộ nhớ/disk I/O tổng quan
free -h
iostat -xz 1 3
~~~

`iostat` có thể chưa cài và `find -printf` thuộc GNU find; trên macOS/BusyBox cần thay cú pháp tương ứng. Đường dẫn `/prometheus-data` chỉ là ví dụ; xác minh `storage.tsdb.path` của process thực trước khi đọc.

**Trong Kubernetes:**

~~~bash
kubectl get pods -n observability
kubectl describe pod -n observability prometheus-0
kubectl logs -n observability prometheus-0 --since=30m
kubectl get pvc -n observability
~~~

Các tên namespace/pod là giả định. Với retention/storage dựa trên StatefulSet, cần kiểm tra PV/PVC đang **Bound** vào đúng pod và container không bị OOMKilled hoặc CrashLoopBackOff.

### 8.4. Tránh khắc phục sai

- **Không** xóa `wal/*` vì “thư mục quá lớn”.
- **Không** xóa `chunks_head/*` để “replay nhanh”.
- **Không** gắn cùng một TSDB directory cho hai Prometheus processes ghi đồng thời.
- **Không** ép khởi động bằng cách vô hiệu hóa locking khi chưa hiểu topology.
- **Không** thay version/downgrade tùy tiện với volume đã chứa record type mới.
- **Không** tăng liveness aggressiveness vì nghĩ process phải ready trong 10 giây.
- **Không** coi tăng `scrape_interval` là cách chữa ngay một WAL đang corrupted; đó là thay đổi ingest load cho tương lai.

Nếu startup chậm nhưng WAL progress đang tiến triển và storage còn đủ tài nguyên, trước tiên cần đánh giá **độ lệch so baseline và giới hạn startup**, không can thiệp phá hủy.

## 9. WAL corruption: phân biệt phục hồi tự động với mất dữ liệu

### 9.1. Những biểu hiện phải ghi nhận

Log có thể cho thấy checksum, corrupted record, unexpected EOF, invalid record type, unknown series ref hoặc failed to open segment. Một số tình huống có thể được Prometheus **tự repair** hoặc bỏ phần hỏng để tiếp tục; những tình huống khác khiến process không thể khởi động.

Không suy ra mọi log `EOF` đều là corruption nghiêm trọng: WAL có thể có phần page cuối chưa được điền đầy sau crash, và implementation có cách xử lý record cuối/torn writes theo định dạng. Cần đọc **thông điệp lỗi cụ thể** và kết quả replay.

### 9.2. Các loại sự cố khác nhau

| Sự cố | Có thể quan sát | Hệ quả khả dĩ |
|---|---|---|
| Restart bình thường, WAL hợp lệ | Replay completes, ready | Phục hồi các records hợp lệ, tiếp tục ingest |
| Mất điện giữa một lần ghi | Record cuối có thể chưa được bền | Có nguy cơ mất một số samples chưa commit/sync |
| Corruption WAL được phát hiện | Log repair/truncate/corrupt | Có nguy cơ mất records sau vị trí lỗi |
| Corruption head chunks | Lỗi mmap chunk, fallback replay nếu WAL còn đủ | Có thể phục hồi một phần hoặc cần xử lý sâu |
| Corruption persisted block | Lỗi index/chunks/meta | Ảnh hưởng khoảng block đó, WAL không tự khôi phục toàn bộ block cũ |
| Data directory bị xóa/thay volume | TSDB mới rỗng | WAL cũ không tồn tại để replay |
| Filesystem không phù hợp | Lỗi durability/locking/ordering | Có thể corruption không phục hồi |
| Downgrade sau khi bật WAL record mới | Unknown/new record format | Có thể không tương thích, cần quay lại phiên bản đọc được |

**WAL không phải backup:** Khi cả disk hoặc volume biến mất, bản WAL nằm trên disk đó cũng biến mất.

### 9.3. Một câu cảnh báo từ tài liệu Prometheus

Tài liệu storage chính thức cho phép biện pháp cuối cùng như **loại bỏ file block hoặc WAL bị corrupt** khi không còn backup, nhưng nhấn mạnh việc đó **làm mất dữ liệu trong khoảng thời gian mà các files bao phủ**.

Vì thế, đây là **biện pháp cuối cùng với quyết định có chủ quyền**, không phải bước gợi ý đầu tiên trong runbook. Trình tự an toàn phải ưu tiên bảo toàn chứng cứ và backup trước.

### 9.4. Dấu hiệu đã mất dữ liệu không phải luôn nhìn từ up

Sau recovery:

~~~promql
up{job="checkout"}
~~~

có thể trả `1` vì scrape mới thành công. Nhưng điều đó **không chứng minh dữ liệu 10 phút trước crash đã được phục hồi**. Kiểm tra query_range ở mốc lịch sử cụ thể và so với external evidence nếu có.

Một số raw samples sẽ không tồn tại nếu exporter chưa gửi thành công, Prometheus chưa hoàn thành append hoặc WAL bị mất/corruption. Những khoảng trống này phải được ghi nhận minh bạch thay vì tự điền zero.

## 10. Runbook xử lý WAL replay gặp sự cố: ưu tiên không mất thêm dữ liệu

### 10.1. Giai đoạn A — Quan sát và phân loại, chưa thay đổi storage

1. Ghi **Prometheus instance**, UTC timestamp, version/revision và dữ liệu đang phục vụ.
2. Kiểm tra `/-/healthy`, `/-/ready` và `/api/v1/status/walreplay` nếu endpoint truy cập được.
3. Đọc logs startup; xác định điểm cuối cùng đã tới: mount, mmap chunks, checkpoint, WAL segment, TSDB started, ready.
4. Kiểm tra process restart count, OOMKilled, signal, disk I/O, free space, PVC mount.
5. Kiểm tra đúng `storage.tsdb.path` và ownership của volume.
6. Thu trạng thái fs/disk để tránh ghi tiếp vào volume đang gặp lỗi vật lý.
7. Không xóa, đổi tên, cắt file WAL/checkpoint/chunks trong lúc đang điều tra.

**Tiêu chí phân loại:** Đang replay hợp lệ nhưng chậm; bị kill bởi probes; không mở được volume; corrupt WAL; corrupt block; sai version/record format; hay không có volume cũ.

### 10.2. Giai đoạn B — Bảo toàn dữ liệu trước thao tác phá hủy

Khi nghi corruption hoặc storage I/O nghiêm trọng:

- Chuyển sự cố cho người chịu trách nhiệm storage/Prometheus.
- Lập kế hoạch dừng process **có kiểm soát** nếu việc dừng giúp ổn định dữ liệu và policy cho phép.
- Ưu tiên **snapshot/backup nhất quán** theo runbook. Backup một data directory đang bị ghi thay đổi mà không dùng snapshot hỗ trợ có thể không nhất quán.
- Giữ lại logs, buildinfo, flags và mapping PV/PVC (tránh lộ secret).
- Xác định **RPO**: khoảng dữ liệu có thể mất; **RTO**: thời gian tối đa cần hồi phục.
- Chọn restore từ backup đã kiểm chứng hoặc biện pháp repair phù hợp với version/loại corruption.

**Không đưa lệnh `rm -rf wal`, `truncate WAL` hoặc `delete chunks_head` thành một bước tự động trong bài**. Việc xóa file có thể gây mất dữ liệu không phục hồi được.

### 10.3. Giai đoạn C — Phục hồi có quyết định và kiểm chứng

Sau khi được phê duyệt và có backup/rollback:

1. Chọn nguồn dữ liệu restore tương thích với Prometheus version và filesystem.
2. Phục hồi vào **data directory/volume phù hợp**, đảm bảo ownership, permissions và không có hai writers.
3. Khởi động process đúng version hỗ trợ định dạng TSDB/WAL hiện có.
4. Quan sát trạng thái WAL replay và logs.
5. Chỉ công nhận thành công khi `/-/ready` đạt và không có lỗi corruption nghiêm trọng.
6. Kiểm tra dữ liệu trước/sau T sự cố, không chỉ một query hiện tại.
7. Kiểm tra targets, rules, remote write và dashboards.
8. Ghi rõ khoảng dữ liệu bị mất, mức độ khôi phục và những thay đổi đã thực hiện.

Nếu buộc phải sử dụng cơ chế repair phá hủy làm giải pháp cuối, phải có quyết định của người có quyền và **nêu rõ mức dữ liệu có thể mất** cho các consumer; không trình bày đó là khôi phục nguyên vẹn.

### 10.4. Giai đoạn D — Ngăn tái diễn

- Chọn local filesystem/volume có bảo đảm POSIX phù hợp, **không** dùng NFS/EFS cho local TSDB theo cảnh báo của tài liệu Prometheus.
- Đặt disk capacity và headroom phù hợp với compaction; giám sát WAL/blocks/FS metrics.
- Giảm nhãn không giới hạn như request_id, user_id, raw URL, session_id.
- Đặt Kubernetes startup probes phù hợp thực tế.
- Kiểm soát upgrade/downgrade version và các feature flags thay đổi record format.
- Kiểm tra backup/restore định kỳ, không chỉ giả định snapshot tồn tại là đủ.
- Dùng external monitoring để phát hiện startup stuck ngay cả khi Prometheus self-scrape chưa hoạt động.

## 11. Kiểm tra dữ liệu trước và sau restart

### 11.1. Chọn timestamp sự cố làm mốc chuẩn

Giả sử Prometheus ngừng ở 10:05 và ready lại ở 10:10 (UTC). Các câu hỏi cần trả lời:

- Có raw samples trước 10:05 được phục hồi từ WAL không?
- Có khoảng trống **10:05–10:10** vì Prometheus không scrape?
- Exporter có restart và reset counter cùng lúc không?
- Có persisted blocks lịch sử trước 10:00 không?
- Query trực tiếp trên raw series khác query đã recording trước restart như thế nào?

Nên kiểm tra cùng **source/datasource và một khoảng thời gian rõ ràng**. Không nhìn một panel Grafana theo thời gian tương đối rồi kết luận toàn bộ dữ liệu đã còn hoặc mất.

### 11.2. Query raw counter quanh mốc restart

~~~promql
http_requests_total{job="checkout",instance="app-1:8080"}
~~~

Sử dụng `/api/v1/query_range` để đọc điểm quanh khoảng cần kiểm tra:

~~~bash
curl -G -fsS http://127.0.0.1:9090/api/v1/query_range \
  --data-urlencode 'query=http_requests_total{job="checkout",instance="app-1:8080"}' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:20:00Z' \
  --data-urlencode 'step=15s'
~~~

Các mốc ISO 8601 là ví dụ **UTC**; 03:05 UTC tương ứng 10:05 tại Việt Nam (UTC+7). Không nhất thiết source thật có samples ở mốc đó. `step=15s` là độ phân giải đánh giá truy vấn, **không phải** bằng chứng Prometheus scrape thành công mỗi 15 giây.

### 11.3. Instant selector có thể “giữ” một sample cũ

Nếu query:

~~~promql
http_requests_total{job="checkout"}
~~~

ở thời điểm gần restart, Prometheus có thể chọn sample gần nhất trong lookback (thường 5 phút nếu không cấu hình khác), trừ khi bị staleness marker hoặc các điều kiện khác.

Vì vậy, việc **thấy series ở T=10:07** không chứng minh đã có scrape mới lúc 10:07. Kiểm tra timestamp thực của sample được chọn:

~~~promql
timestamp(http_requests_total{job="checkout"})
~~~

Ở đây `timestamp()` trả timestamp theo **giây Unix**, khác với các timestamp milliseconds của TSDB status `minTime/maxTime`.

Để đếm số raw samples trong cửa sổ:

~~~promql
count_over_time(http_requests_total{job="checkout"}[10m])
~~~

`count_over_time` đếm **số sample trong range**, **không** đếm HTTP requests. Nó giúp phát hiện khoảng scrape gián đoạn, nhưng một series có thể vắng mặt vì relabeling, exporter hoặc target discovery chứ không chỉ do WAL.

### 11.4. Rate sau downtime và counter reset

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

Sau một khoảng downtime, `rate()` có thể:

- Rỗng vì không đủ hai samples trong cửa sổ.
- Thấp hoặc biến động do ít samples/ngoại suy theo quy tắc rate.
- Nhìn thấy counter reset nếu exporter thực sự reset và có đủ samples để nhận diện.
- Có giá trị khác kỳ vọng nếu một số samples tại cuối quá trình bị mất.

**Không tự cộng series cũ và mới** khi nhãn `instance` đổi sau deploy. Một identity mới là time series khác; thay labels có thể làm mất khả năng theo dõi continuity theo instance dù WAL đã replay đúng.

Để xem counter resets trên khoảng 30 phút:

~~~promql
resets(http_requests_total{job="checkout"}[30m])
~~~

`resets()` phát hiện reset trên các samples thấy được; nó không tự biết có bao nhiêu events xảy ra khi Prometheus không scrape.

### 11.5. Counter của exporter không phải counter nội bộ Prometheus

Một tình huống quan trọng:

- Prometheus crash lúc 10:05.
- Exporter vẫn hoạt động liên tục và counter ứng dụng **tiếp tục tăng** trong 5 phút.
- Prometheus phục hồi WAL lúc 10:10 và scrape một sample mới lớn hơn trước crash.

Counter raw series có thể **nhảy lên** theo số request xảy ra trong downtime. `rate()` qua cửa sổ có hai samples trước/sau gap có thể ước lượng tốc độ trung bình, nhưng **không cho biết chính xác phân bố request theo từng giây** trong gap.

Nếu exporter cũng restart và reset counter, không thể tái tạo chính xác số requests bị mất khỏi mẫu giữa hai lần scrape chỉ bằng WAL. WAL chỉ bảo vệ những records Prometheus đã ghi, không ghi lại requests mà Prometheus chưa từng quan sát.

### 11.6. Đối chiếu với log/remote source có chủ đích

Nếu cần xác minh mức mất dữ liệu:

- Đối chiếu raw series với **logs ứng dụng** hoặc ingress metrics trong khoảng T.
- So với một Prometheus HA replica độc lập nếu topology có và labels/dedup hợp lệ.
- Dùng remote storage **nếu nó đã nhận dữ liệu trước sự cố**.
- So độ dài gap với downtime thực, scrape interval và thời điểm ready.
- Phân biệt data **đã gửi nhưng mất local** với data **chưa bao giờ được scrape**.

Không tự fill các khoảng thiếu bằng zero rồi tuyên bố replay “phục hồi nguyên vẹn”; điều đó làm mất bằng chứng outage.

## 12. Local WAL replay và remote write là hai vấn đề khác nhau

### 12.1. Remote write đọc WAL qua hàng đợi riêng

Trong mô hình Prometheus remote write, mỗi destination có hàng đợi/shards đọc các records từ WAL và gửi samples tới remote endpoint.

~~~mermaid
flowchart LR
  A["Prometheus ingest"] --> B["Local TSDB + WAL"]
  B --> C["Local WAL replay<br/>after process restart"]
  B --> D["Remote-write WAL reader"]
  D --> E["Sharded in-memory queues"]
  E --> F["Remote storage endpoint"]
~~~

**Local replay** nhằm tái dựng TSDB head. **Remote write** nhằm chuyển samples tới backend khác. Cả hai dựa trên WAL theo những cách khác nhau; trạng thái ready của TSDB local không chứng minh remote endpoint đã nhận mọi sample.

### 12.2. Hệ quả khi remote endpoint bị lỗi lâu

Tài liệu remote-write tuning của Prometheus mô tả việc remote writer đọc từ WAL và retry khi destination lỗi. Nếu destination không phục hồi trước khi WAL chứa dữ liệu chưa gửi bị cắt/truncate theo cơ chế retention (tài liệu nêu khoảng **2 giờ** trong điều kiện thông thường), có thể **mất dữ liệu phía remote** cho khoảng chưa được gửi.

Điều này có thể xảy ra ngay cả khi:

- Local Prometheus có đủ raw samples để query.
- Local WAL replay sau restart đã hoàn tất.
- HTTP `/-/ready` trả 200.

**Không coi “WAL có ít nhất 2 giờ raw” là SLA bảo đảm remote write luôn có thể retry 2 giờ chính xác**. Kích thước thực của queue, backpressure, WAL retention/truncation và phiên bản backend ảnh hưởng kết quả.

### 12.3. Chẩn đoán remote write sau replay

~~~promql
prometheus_remote_storage_samples_pending
~~~

Nếu metric hiện diện, nó gợi ý lượng samples còn chờ gửi tới remote; cần xem từng destination labels, retry/backoff, network và queue configuration.

Một số bản Prometheus cung cấp metrics như:

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

Tên và labels cần xác minh trong phiên bản triển khai. Nếu remote queue backlog tăng, hãy điều tra destination/network và capacity, không xóa WAL để “giải phóng backlog”.

### 12.4. Phân biệt các tình huống

| Quan sát | Local TSDB | Remote backend | Hướng điều tra |
|---|---|---|---|
| WAL replay xong, local query có data, remote query thiếu | Có dữ liệu phục hồi | Thiếu dữ liệu tương ứng | Queue/remote write backlog, WAL truncation |
| Local query thiếu vì volume mới | Local TSDB trống | Remote có thể còn data đã gửi | Volume mount/restore, remote source |
| Local query ổn, remote query thấy duplicated samples | Có thể không liên quan replay | HA dedup/external labels/receive semantics | Remote backend và topology |
| Replay chậm, remote writer chưa gửi mới | TSDB đang khởi động | Remote data đến muộn | Readiness, queue startup, network |
| Exporter down cùng lúc | Không có sample mới để append | Cũng không có samples mới để gửi | Scrape/discovery/exporter, không phải WAL |

## 13. Agent mode và feature flags: tránh suy sai định dạng WAL

### 13.1. Prometheus Agent không phải server-mode TSDB đầy đủ

Prometheus có **Agent mode** phục vụ scrape và remote write với local storage/WAL tối ưu cho forwarding. Nó **không có cùng khả năng query TSDB đầy đủ** như server mode. Agent còn có flags storage, retention và WAL behavior riêng.

Vì vậy, khi tài liệu này nói tới:

~~~text
/prometheus-data/wal
chunks_head/
persisted TSDB blocks
/api/v1/status/walreplay
~~~

thì trọng tâm là **Prometheus server mode với local TSDB**. Đừng tự áp toàn bộ bố cục, metrics tên `prometheus_tsdb_*` và retention policy này cho Agent mode mà không đọc docs Agent và phiên bản thực.

### 13.2. WAL format có thể phát triển qua các phiên bản

Một số tính năng thử nghiệm có thể đưa **kiểu WAL record mới** vào dữ liệu trên disk. Ví dụ tài liệu Prometheus về start timestamp storage nêu rằng feature này giới thiệu record type mới và có giới hạn replay ở những bản Prometheus cũ.

Trước upgrade hoặc rollback:

- Chụp `/api/v1/status/buildinfo` và startup flags/`--enable-feature`.
- Đọc release notes về TSDB format và tính năng experimental.
- Kiểm thử khả năng phục hồi dữ liệu trên **bản sao volume** trong staging.
- Có kế hoạch rollback tương thích: đôi khi **downgrade binary là không đủ** nếu volume đã chứa record types mới.
- Không thay đổi feature flags cùng lúc với đổi storage backend mà không có thử nghiệm.

Một WAL bị báo “unsupported record” **không nhất thiết là corruption vật lý**; có thể là bất tương thích phiên bản/feature flag.

### 13.3. File system và single-writer

Prometheus local storage không phải hệ thống phân tán multi-writer. Tài liệu chính thức nhấn mạnh local TSDB cần filesystem có ngữ nghĩa POSIX phù hợp; NFS và một số filesystem mạng không được hỗ trợ cho local storage vì rủi ro corruption.

Hai instances **không được cùng mở data directory để ghi**. HA nên dùng mỗi replica một storage độc lập; deduplication và retention dài hạn được xử lý ở tầng phù hợp.

Không bỏ qua lock bằng cờ no-lock để ép hai process cùng ghi vào một WAL directory; hành động đó có thể gây hỏng dữ liệu.

## 14. Lab an toàn: quan sát replay trên dữ liệu thử

### 14.1. Điều kiện trước khi thực hành

Thực hiện trên **Prometheus lab riêng**, có persistent volume thử nghiệm, không phải hệ thống production. Người học cần:

- Prometheus server và exporter/test app có metrics có thể query.
- Quyền đọc logs và truy cập `/-/ready`, `status/walreplay`.
- Một thư mục dữ liệu tồn tại qua container restart.
- Một bản sao/snapshot thử nghiệm nếu muốn thực hiện mô phỏng crash.
- Đủ dung lượng và khả năng xóa **toàn bộ môi trường lab** sau bài mà không tác động workload thật.

**Bài này không yêu cầu cố ý gây corruption**. Restart có kiểm soát đã đủ để học theo dõi readiness/replay; crash/kill -9 chỉ nên mô phỏng trong môi trường cô lập, có hiểu biết và disposable data.

### 14.2. Trước restart: đo baseline

Chạy trong môi trường thử nghiệm có Prometheus ở localhost:9090:

~~~bash
BASE='http://127.0.0.1:9090'

curl -fsS "$BASE/api/v1/status/buildinfo"
curl -fsS "$BASE/api/v1/status/runtimeinfo"
curl -fsS "$BASE/api/v1/status/tsdb" | jq '.data.headStats'
curl -fsS "$BASE/api/v1/status/walreplay" | jq '.data'
~~~

Đọc dữ liệu gốc:

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
up
~~~

Ghi lại `startTime`, `numSeries`, raw counter samples và timestamp UTC. Đảm bảo không có công việc cần dữ liệu lab liên tục trong khi thực hành.

### 14.3. Restart chỉ trong môi trường lab do bạn sở hữu

Nếu lab dùng Docker Compose với service có tên `prometheus`:

~~~bash
docker compose restart prometheus
~~~

Đây là **một hành động thực sự có tác động**: nó làm gián đoạn Prometheus trong lab. **Không chạy trên production hoặc workspace chung khi chưa được cho phép.** Bài Markdown không tự chạy lệnh này.

Trong một terminal khác hoặc sau khi container bắt đầu khởi động:

~~~bash
docker compose logs --since=5m prometheus
~~~

Quan sát những dấu mốc `Replaying WAL`, `WAL replay completed` và `Server is ready`. Với lab nhỏ, WAL replay có thể hoàn tất **quá nhanh để API polling bắt được `in progress`**, vì vậy logs là bằng chứng quan trọng.

### 14.4. Sau restart: kiểm chứng

~~~bash
curl -i "$BASE/-/healthy"
curl -i "$BASE/-/ready"
curl -fsS "$BASE/api/v1/status/walreplay" | jq '.data'
curl -fsS "$BASE/api/v1/status/runtimeinfo" \
  | jq '.data | {startTime, serverTime, reloadConfigSuccess}'
~~~

Đọc lại PromQL raw counter ở khoảng trước/sau restart. Cần xác nhận:

1. `startTime` đã thay đổi đúng với restart lab.
2. API replay báo `done` hoặc logs ghi replay hoàn tất.
3. `/-/ready` đạt 200.
4. Dữ liệu trước restart vẫn truy vấn được trong retention.
5. `up` và self-metrics có samples mới sau các scrape cycles.
6. Không có log corruption, disk I/O error hoặc unexpected data path.
7. Dữ liệu giữa lúc process ngừng **không bị diễn giải nhầm là 0**.

### 14.5. Tránh kỳ vọng sai trong lab nhỏ

Nếu WAL replay quá nhanh:

- Không cần tạo hàng triệu series chỉ để làm chậm server.
- Có thể đọc log thay vì cố dùng vòng `curl` dày đặc.
- Không nhân đôi số targets hoặc đưa random labels vào metrics để tăng WAL nhằm “test performance”; điều đó tạo cardinality xấu và có thể làm lab cạn RAM/đĩa.
- Nếu cần benchmark replay thật, dùng dataset và môi trường performance riêng được thiết kế có capacity/rollback.

## 15. Bảng chẩn đoán: startup, WAL và dữ liệu sau phục hồi

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra phù hợp |
|---|---|---|
| HTTP health=200 nhưng ready=503 | Đang replay WAL hoặc khởi tạo subsystem khác | `status/walreplay`, startup logs, readiness |
| `status/walreplay.state="in progress"` rất lâu | Dữ liệu WAL lớn, I/O chậm, CPU/GC, corruption | Theo dõi progress, log segment, disk latency/RAM |
| Replay state=`waiting` lâu | Process ở pha khác hoặc chưa bắt đầu replay | Logs từ đầu, TSDB open/lock/filesystem |
| API WAL 404 | URL prefix/proxy hoặc server/version không hỗ trợ | `status/buildinfo`, tài liệu API của version |
| Endpoint unavailable trước ready | HTTP listener/proxy chưa chạy hoặc process crash | Logs, process/container state |
| WAL replay xong nhưng ready vẫn 503 | Khởi tạo config/web/rules/remote storage còn lỗi | Logs sau marker replay, config validation |
| Pod bị restart nhiều lần khi replay | Startup/liveness probe kill sớm hoặc OOM | `kubectl describe pod`, probe thresholds, OOM events |
| Log “no space left on device” | Disk đầy, compaction/head/WAL thiếu chỗ | Disk free, inode, volume metrics |
| Log “permission denied” | Volume owner/permissions đổi sau rollout | UID/GID, mount mode, storage path |
| Log lock conflict | Hai process/cấp quyền khác cùng storage path | Process writers, data directory và lock |
| Ready nhưng TSDB trống | Mount nhầm volume hoặc thay `storage.tsdb.path` | Flags/config, PV/PVC, persisted blocks |
| Ready, raw dữ liệu lịch sử còn, `rate()` rỗng | Không đủ samples sau downtime, label mới hoặc staleness | Query raw, `count_over_time`, lookback |
| `up=1` nhưng pre-crash data mất | Scrape hiện tại thành công không chứng minh history | Query_range quanh T, block/WAL logs, backup |
| Counter thấp đi sau restart | Exporter restart/reset; không nhất thiết WAL mất dữ liệu | Raw timestamp và `resets()` |
| Mmap chunk corruption logged | `chunks_head` hỏng, có thể cần fallback từ WAL | Logs, metrics chunk corruption, WAL availability |
| WAL corrupted/repair warning | Record bị hỏng/torn write hoặc filesystem lỗi | Backup evidence, xác định segment/range bị ảnh hưởng |
| Process không thể mở TSDB sau downgrade | WAL record type/TSDB format không tương thích | Build version, feature flags, release notes |
| Memory spike trong replay | Nhiều active series/chunks, GC hoặc process bị giới hạn | RSS, memory limits, cardinality/head stats |
| WAL chiếm nhiều disk | Ingest cao, checkpoint/truncate chưa hoàn tất | Logs checkpoint/truncation, disk space, rate |
| Remote query có gap nhưng local có data | Remote write backlog/retention mismatch | Remote queue metrics, receiver, WAL truncation |
| Khác số `headStats.numSeries` trước/sau | Head life cycle, stale series, restart, ingestion | So same instance/time, head self-metrics |
| Giám sát self-metric không thấy startup chậm | Self-scrape không hoạt động trước ready | External readiness/logs/API WAL |
| Alert im lặng sau restart | Recording/alerting rules chưa đủ samples, no-data | Rules state, raw data, evaluation health |
| NFS hoặc filesystem mạng local TSDB | Không đáp ứng guarantee storage | Chuyển sang filesystem được hỗ trợ theo runbook |
| Thử xóa WAL “để startup nhanh” | Hành động phá hủy dữ liệu chưa thành block | **Không thực hiện**; backup/restore/repair có quyền |

### 15.1. Quy trình 10 bước cho người trực vận hành

1. Xác định **đúng Prometheus process** và data path (kể cả PVC/namespace).
2. Ghi UTC time, version, restart count, `/-/healthy` và `/-/ready`.
3. Đọc `/api/v1/status/walreplay`; kiểm tra schema theo version.
4. Xem logs từ đầu startup đến dòng cuối, xác định pha chậm/hỏng.
5. Kiểm tra disk free, inode, I/O, permissions, lock và memory/OOM.
6. Kiểm tra WAL đang **tiến triển** hay chỉ cùng một segment bị lặp lỗi.
7. Nếu có corruption, **không chỉnh sửa WAL**: bảo toàn evidence, backup, escalate.
8. Khi ready, kiểm tra `up`, raw time series, counter resets và khoảng lịch sử quanh T.
9. Kiểm tra recording/alerting rules và remote write đã hoạt động chưa.
10. Lưu kết quả phục hồi/RPO/RTO và action items ngăn tái diễn.

## 16. Những hiểu lầm thường gặp

### 16.1. “WAL giống hệ thống backup nên luôn khôi phục được mọi thứ”

Sai. WAL nằm trên **cùng local storage**, giúp khôi phục những records phục vụ TSDB head sau crash. Nếu disk/volume biến mất hoặc hỏng không phục hồi, WAL mất theo. Backup/snapshot có kiểm chứng, cùng cơ chế remote durability/HA, là bài toán riêng.

### 16.2. “Có đủ ba WAL segments thì chắc chắn giữ đúng hai giờ dữ liệu”

Không chính xác. Tài liệu mô tả **ít nhất ba segments** và quy tắc lưu trữ đủ lượng WAL raw cần thiết để hỗ trợ head/truncation. Số files phụ thuộc ingest rate và vòng đời TSDB; đây không phải phép đo trực tiếp thời lượng samples còn trong TSDB hay bảo đảm data remote write.

### 16.3. “WAL replay xong thì không thể thiếu data”

Không đúng. Sample có thể **chưa từng được scrape** khi downtime, chưa được ghi bền trước crash, bị mất vì volume corruption, hoặc thuộc một TSDB path khác. Replay không sinh dữ liệu chưa được ghi.

### 16.4. “Head series count giảm sau restart nghĩa là WAL lỗi”

Không tất yếu. Sau restart và compaction, số series trong head có thể thay đổi vì head window, stale series, target discovery, feature flags, rules hoặc data path. Cần nhìn raw samples/labels và logs, không dùng một tổng count làm bằng chứng mất dữ liệu.

### 16.5. “up=1 sau restart chứng minh tất cả lịch sử đã còn”

`up=1` chỉ nói **một scrape cụ thể thành công**. Nó không đảm bảo dữ liệu trước crash, remote write hay các alerts đã phục hồi.

### 16.6. “Readiness chưa đạt thì cứ restart process thêm”

Restart lặp lại có thể làm WAL replay **bắt đầu lại từ đầu**, gây startup storm, tăng I/O và trì hoãn phục hồi. Khi replay vẫn tiến triển, cần phân biệt thời gian khởi động hợp lệ với deadlock/corruption; không can thiệp chỉ vì một ngưỡng probe đặt quá thấp.

### 16.7. “Checkpoint.* là điểm restore độc lập”

Checkpoint được dùng để giảm replay work và phối hợp với segments/head chunks/blocks còn lại. Sao chép một `checkpoint.*` đơn lẻ không tái tạo được TSDB đầy đủ.

### 16.8. “Remote write đọc WAL nên backend remote chắc chắn không mất sample”

Remote writer có queue/backpressure và phụ thuộc receiver/network. Khi backlog quá lâu so với vòng đời WAL, dữ liệu chưa gửi có thể mất khỏi đường remote ngay cả khi local query vẫn có data.

### 16.9. “Đổi Prometheus xuống phiên bản cũ chỉ là rollback binary”

Các tính năng TSDB/WAL mới có thể ghi record types không tương thích bản cũ. Rollback phải xét **data format + feature flags + volume snapshot**, không chỉ image tag.

### 16.10. “WAL corruption có thể sửa bằng xóa thư mục wal”

Đây là cách **có thể phá hủy dữ liệu** mà Prometheus docs chỉ coi như phương án cuối khi không còn backup. Runbook production phải bảo vệ storage trước, dùng restore/repair có quyền, đo khoảng mất dữ liệu và không tự động hóa thao tác xóa.

## 17. Bài tập thực hành có đáp án

### Bài A — Vì sao phải có WAL?

Một sample vừa được scrape nhưng chưa thuộc persisted block. Process mất điện. TSDB dùng gì để cố gắng khôi phục sample đó?

**Đáp án:** Dựa vào các WAL records đã được ghi đủ bền và trạng thái head/checkpoint/chunks hỗ trợ. Nếu sample chưa được ghi bền hoặc volume mất, không bảo đảm phục hồi.

### Bài B — Phân biệt WAL và persisted block

Một block có `index`, `chunks/` và `meta.json`. Nó có phải một WAL segment không?

**Đáp án:** Không. Đây là persisted TSDB block. WAL gồm các binary records trong `wal/` để tái dựng dữ liệu head chưa thành block. Cả hai có vai trò khác nhau.

### Bài C — Ý nghĩa của ba WAL files

Bạn thấy `wal/00000012`, `00000013` và `00000014`. Có thể suy tổng lượng data luôn là 384 MB và đúng 2 giờ không?

**Đáp án:** Không. Segments có kích thước/độ đầy khác nhau; số files còn bị ảnh hưởng bởi ingest rate và checkpoint. Ba files không cho biết chính xác duration hay số samples.

### Bài D — Checkpoint có thể thay backup không?

TSDB có `wal/checkpoint.00000010`. Có thể copy riêng checkpoint rồi xóa mọi WAL segments và blocks không?

**Đáp án:** Không. Checkpoint phục vụ replay kết hợp các thành phần storage khác; không phải bản sao đầy đủ của retention. Hành động xóa phá vỡ khả năng phục hồi.

### Bài E — Health và readiness

`/-/healthy` trả 200, `/-/ready` trả 503, `status/walreplay.state="in progress"`. Có thể tuyên bố Prometheus sẵn sàng query không?

**Đáp án:** Không. HTTP liveness hoạt động nhưng TSDB chưa được đánh dấu query-ready. Theo dõi replay, logs và readiness.

### Bài F — WAL replay API không có progress field

`status/walreplay` trả `state="in progress"` nhưng không có field `progress`. Có phải tiến độ là 0%?

**Đáp án:** Không. Schema fields có thể khác phiên bản, tài liệu mô tả và JSON ví dụ không thống nhất tên số liệu. Không tự suy 0; kiểm tra response thực và logs.

### Bài G — Probe giết process trước khi replay xong

Process cần 90 giây replay nhưng liveness probe fail sau 20 giây và kubelet restart container. Điều gì có thể xảy ra?

**Đáp án:** Restart loop, mỗi lần bắt đầu lại recovery. Cần startup/liveness thresholds phù hợp với baseline replay và external monitoring, không giảm số WAL bằng xóa thủ công.

### Bài H — `rate()` rỗng ngay sau ready

Prometheus vừa ready, `http_requests_total` có một sample mới trong `[5m]` nhưng `rate()` rỗng. Đây có phải bằng chứng WAL replay lỗi không?

**Đáp án:** Không. `rate()` cần đủ raw samples trong cửa sổ để ước lượng; có thể hiện chỉ một sample hoặc series đổi labels. Query raw, `count_over_time` và kiểm tra thời gian scrape.

### Bài I — Exporter cũng restart

Prometheus và exporter restart cùng lúc. Counter ứng dụng mới bắt đầu từ 0. Giá trị counter giảm có đồng nghĩa WAL đã mất data?

**Đáp án:** Không. Đây có thể là **counter reset ở exporter**. `resets()` và raw timestamps giúp nhận biết; WAL phục hồi dữ liệu mà Prometheus đã ghi trước crash, không ngăn exporter reset.

### Bài J — Local có data, remote thiếu

Sau restart, local raw query có đầy đủ series nhưng remote backend thiếu một khoảng; remote write destination từng down 3 giờ. Nên điều tra gì?

**Đáp án:** Queue/backpressure/remote-write WAL reading và cơ chế truncation, receiver logs và `prometheus_remote_storage_samples_pending`. Local WAL replay thành công **không bảo đảm** remote đã nhận những samples bị backlog quá lâu.

### Bài K — Data path bị mount nhầm

Sau redeploy, `/-/ready` trả 200 nhanh nhưng query lịch sử rỗng. WAL trong volume cũ vẫn tồn tại. Có thể do điều gì?

**Đáp án:** Pod đang mount volume mới hoặc `storage.tsdb.path` đổi nên khởi động với TSDB rỗng; phải xác minh volume identity/path trước khi kết luận replay lỗi.

### Bài L — Corruption được báo nhưng process ready

Logs có cảnh báo WAL repair, sau đó server ready. Có thể kết luận tất cả samples được khôi phục nguyên vẹn không?

**Đáp án:** Không. Repair/truncation có thể bỏ các records bị hỏng hoặc sau điểm hỏng; cần kiểm tra mốc thời gian, corruption metrics và data completeness. Ghi rõ RPO, không che gaps.

### Bài M — Downgrade binary

Một feature experimental đã ghi record type mới vào WAL. Server cũ không hiểu record type này khi downgrade. Biện pháp đúng là gì?

**Đáp án:** Kiểm tra release notes/feature flags và quay lại phiên bản tương thích hoặc restore volume snapshot phù hợp theo runbook; không xóa unknown WAL records để ép bản cũ chạy.

### Bài N — Hai Prometheus ghi chung volume

Hai replica HA dùng cùng `storage.tsdb.path` trên một NFS share. Có an toàn vì cùng lưu metrics không?

**Đáp án:** Không. Local TSDB cần filesystem hỗ trợ và mỗi process một **single-writer data directory**. NFS không được khuyến nghị/hỗ trợ cho local Prometheus storage trong tài liệu; dùng volume riêng cho mỗi replica, xử lý HA ở tầng khác.

### Bài O — Chọn thông tin quan trọng nhất sau replay

Sau `state="done"`, liệt kê bốn kiểm tra cần làm trước khi xác nhận incident kết thúc.

**Đáp án:** Ít nhất kiểm tra `/-/ready`; raw series ở khoảng trước/sau T; scrape/targets `up` và metrics mới; recording/alert rules và remote write nếu dùng. Cần đối chiếu logs corruption/repair nếu có.

### Bài P — Đếm requests từ count_over_time?

`count_over_time(http_requests_total[5m])` trả 20. Có đúng service nhận 20 HTTP requests không?

**Đáp án:** Không. Hàm đếm **20 samples của counter** trong range, thường tương ứng số scrape thành công; muốn ước lượng số requests dùng `increase(http_requests_total[5m])` khi đủ samples và counter hợp lệ.

### Bài Q — Vòng replay nào cũng tăng đều?

Log cho WAL segment 55 rồi 56 rồi lâu không có log mới; có thể kết luận deadlock không?

**Đáp án:** Chưa thể. Một segment/pha có thể xử lý lâu; cần kiểm tra I/O, CPU/GC, logs/errors và readiness/WAL status qua thời gian. Không xem việc thiếu log trong vài giây là bằng chứng chắc chắn bị kẹt.

## 18. Checklist vận hành WAL recovery

### 18.1. Trước khi restart có kế hoạch

- [ ] Xác định Prometheus ở **server mode**, TSDB path và persistent volume chính xác.
- [ ] Có backup/snapshot đã kiểm chứng theo RPO/RTO.
- [ ] Ghi build version/revision và những feature flags ảnh hưởng format WAL.
- [ ] Kiểm tra disk free, inode, I/O latency, PVC status và filesystem phù hợp.
- [ ] Mỗi instance có **data directory riêng**, không có nhiều process cùng ghi.
- [ ] Startup, liveness và readiness probes phù hợp baseline replay thực.
- [ ] Có bằng chứng trước restart về `head_series`, ingest rate, WAL size và lỗi storage.
- [ ] Có external monitoring vì self-scrape có thể chưa chạy khi replay.
- [ ] Biết dashboard, recording/alert rules nào cần dữ liệu liên tục.
- [ ] Có kế hoạch rollback tương thích nếu đổi binary hoặc tính năng TSDB/WAL.

### 18.2. Trong lúc khởi động

- [ ] Biết process HTTP listener đã hoạt động hay chưa.
- [ ] Phân biệt `/-/healthy` và `/-/ready`.
- [ ] Đọc `/api/v1/status/walreplay` khi server hỗ trợ.
- [ ] Không hardcode tên fields progress chưa được xác minh theo phiên bản.
- [ ] Đọc logs từ mmap chunks/checkpoint/WAL đến `TSDB started` và ready.
- [ ] Đo thời gian mỗi pha so baseline phần cứng và dataset.
- [ ] Nếu process restart loop, kiểm tra probe, OOM, disk và quyền trước khi kết luận WAL lỗi.
- [ ] Nếu replay vẫn tiến triển, không restart cưỡng bức chỉ vì startup chậm.
- [ ] Nếu thấy corruption, **bảo toàn chứng cứ; không xóa WAL/chunks/checkpoint**.
- [ ] Khi WAL endpoint không truy cập được, kiểm tra build, proxy và logs thay vì suy “không có WAL”.

### 18.3. Sau khi replay hoàn tất

- [ ] `/-/ready` HTTP 200, logs không còn startup errors nghiêm trọng.
- [ ] Process dùng đúng volume và `storage.tsdb.path` trước restart.
- [ ] Xem `prometheus_tsdb_data_replay_duration_seconds` nếu metric có trên server thực.
- [ ] Kiểm tra cảnh báo corruption/repair và ước lượng khoảng dữ liệu có nguy cơ mất.
- [ ] Query raw series quanh UTC timestamp trước/during/sau restart.
- [ ] Không coi `up=1` hiện tại là bằng chứng đầy đủ cho lịch sử.
- [ ] Đảm bảo đủ samples trước khi diễn giải `rate()/increase()`.
- [ ] Kiểm tra exporter counter reset và các label identity có thay đổi không.
- [ ] Xác nhận scrape targets và samples mới đã phục hồi.
- [ ] Kiểm tra recording/alert rules, Grafana và remote write riêng.
- [ ] Đọc remote-write queue backlog nếu sử dụng backend ngoài.
- [ ] Ghi dữ liệu nào được khôi phục, dữ liệu nào thiếu và RPO thực tế.

### 18.4. Khi replay không thể hoàn thành

- [ ] Ghi instance, UTC time, version, volume ID, logs và pha lỗi cuối.
- [ ] Kiểm tra disk health, permissions, lock, supported filesystem.
- [ ] Có người phụ trách quyết định các bước thay đổi storage.
- [ ] Tạo snapshot/backup nhất quán trước mọi thao tác repair/restore.
- [ ] Không xóa WAL, checkpoint, head chunks hoặc blocks giữa lúc chẩn đoán.
- [ ] Không ép downgrade với volume chứa WAL record types mới.
- [ ] Chỉ coi xóa corrupted files là **phương án cuối có mất dữ liệu**.
- [ ] Khi restore, thử trên bản sao volume trước nếu khả thi.
- [ ] Ghi downtime, data gap, impact SLO/alerts và mức phục hồi.
- [ ] Sau sự cố, cải tiến capacity, cardinality, probes và backup drills.

**Điểm cần nhớ:** WAL bảo vệ dữ liệu gần đây của TSDB head khi process restart/crash, nhưng **không thay backup**. Replay cần phối hợp checkpoint, segments, head chunks và blocks đúng theo storage/phiên bản. Khi startup chậm, xem `walreplay`, readiness, logs và I/O. Khi nghi corruption, **không làm mất thêm dữ liệu**; khôi phục chỉ thực sự hoàn tất sau khi kiểm chứng lịch sử, scrape mới, rules và remote write.

## 19. Tài liệu tham khảo

1. [Prometheus — Storage: TSDB head, WAL segments, blocks, backup và corruption](https://prometheus.io/docs/prometheus/latest/storage/)
2. [Prometheus — HTTP API: WAL Replay Stats và TSDB Status](https://prometheus.io/docs/prometheus/latest/querying/api/)
3. [Prometheus — Management API: health và readiness](https://prometheus.io/docs/prometheus/latest/management_api/)
4. [Prometheus — Querying basics: range selectors, lookback và staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
5. [Prometheus — Query functions: rate, increase, resets, timestamp và count_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
6. [Prometheus — Data model: time series và nhãn định danh](https://prometheus.io/docs/concepts/data_model/)
7. [Prometheus — Configuration: scrape, TSDB và các tham số](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
8. [Prometheus — Binary command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
9. [Prometheus — Feature flags và tương thích định dạng lưu trữ](https://prometheus.io/docs/prometheus/latest/feature_flags/)
10. [Prometheus — Remote write tuning: WAL reader, backlog và lưu dữ liệu](https://prometheus.io/docs/practices/remote_write/)
11. [Prometheus — TSDB WAL disk format (tài liệu dự án)](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/wal.md)
12. [Prometheus — TSDB head instrumentation (mã nguồn dự án)](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go)
13. [Prometheus — Recording rules: evaluation và kết quả lưu](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
14. [Prometheus — Alerting rules: trạng thái và khoảng for](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)

**Ghi chú phiên bản:** Các ví dụ tập trung vào **Prometheus server mode với local TSDB**, dựa trên tài liệu Prometheus hiện hành tại ngày 06/12/2026. Định dạng WAL, self-metrics và trường trong HTTP API có thể thay đổi theo bản phát hành và feature flags. Trước khi thao tác trên hạ tầng thật, hãy kiểm tra **build version, logs, API response và release notes tương ứng**; các câu lệnh trong bài chỉ là hướng dẫn học tập, không phải thao tác đã chạy trên hệ thống production.
