# Ghi song song, theo dõi sai lệch và xác định mốc chuyển luồng

> **Chương:** Di chuyển phiên bản. **Phạm vi:** thiết kế giai đoạn chạy đồng thời giữa hệ thống InfluxDB hiện tại và hệ thống đích; theo dõi từng đường ghi, đo sai lệch dữ liệu và truy vấn, thử nghiệm đọc bóng, rồi xác định thời điểm chuyển luồng có thể kiểm soát và quay lui được. Ví dụ tập trung vào chuyển từ InfluxDB 1.x/2.x sang InfluxDB 3, nhưng nguyên tắc áp dụng cho các lần thay đổi phiên bản hoặc endpoint khác.

Dual-write không phải một nút bấm migration. Trong giai đoạn chạy song song, hai database có thể nhận cùng một sự kiện nhưng có buffer, retry, schema, timestamp precision và cách xử lý lỗi khác nhau. Một bên có thể ghi thành công trong khi bên kia từ chối; query có thể trả kết quả khác dù cả hai đều nhận write; hoặc một output có thể tích lũy backlog mà dashboard vẫn đang hoạt động bình thường.

Mục tiêu của giai đoạn này là chứng minh ba điều trước khi chuyển luồng:

1. **Coverage:** mọi sự kiện cần bảo vệ đều tới được cả hai đích, hoặc được ghi nhận rõ ràng ở hàng đợi để gửi bù.
2. **Parity:** dữ liệu và kết quả truy vấn ở đích mới khớp với nguồn theo quy tắc so sánh đã định nghĩa.
3. **Recoverability:** nếu phát hiện lỗi sau khi chuyển đọc/ghi, đội vận hành có thể quay về nguồn mà không tạo khoảng mất dữ liệu không kiểm soát.

Không coi HTTP 2xx ở một đầu là bằng chứng cả hai đầu đã commit. Không coi tổng point count bằng nhau là bằng chứng toàn bộ dữ liệu giống nhau. Mốc cutover chỉ được chọn khi số liệu đo được, backlog đã xử lý và các điều kiện rollback đã rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dual-write, backfill, shadow read, canary read và cutover.
2. Chọn nơi fan-out dữ liệu: ứng dụng, message broker, Telegraf hoặc pipeline trung gian.
3. Thiết kế idempotency và xử lý retry khi một đích thành công, đích còn lại thất bại.
4. Căn chỉnh schema, tag/field, timestamp precision và retention giữa các thế hệ InfluxDB.
5. Hiểu khác biệt write API v1/v2 compatibility và v3 native API.
6. Tạo drift checks theo thời gian, measurement/table, tag dimensions và aggregate.
7. Chuyển query Flux sang SQL/InfluxQL và xác minh semantics.
8. Đặt ngưỡng cảnh báo cho write errors, buffer backlog, lag và data mismatch.
9. Thực hiện shadow read, canary và chuyển endpoint theo từng bước.
10. Xác định điều kiện dừng, rollback và thời điểm tắt dual-write.

## 2. Thuật ngữ và vai trò trong migration

| Khái niệm | Ý nghĩa | Dùng để làm gì |
|---|---|---|
| Backfill | Nạp dữ liệu lịch sử trước một mốc xác định vào đích mới | Đưa target về gần trạng thái source |
| Dual-write | Một sự kiện mới được gửi tới cả source và target | Giữ hai bên tiếp tục nhận dữ liệu mới |
| Shadow read | Chạy query ở target nhưng không dùng kết quả phục vụ người dùng | Kiểm tra query parity và hiệu năng |
| Canary read | Chuyển một nhóm người dùng/ứng dụng nhỏ đọc từ target | Xác nhận hành vi trong tải thật có giới hạn |
| Cutover | Chuyển vai trò chính của read/write sang target | Hoàn tất thay đổi endpoint |
| Drift | Khác biệt về dữ liệu, schema, timestamp, query result hoặc độ trễ giữa hai bên | Phát hiện migration chưa đạt parity |
| Watermark/checkpoint | Mốc xác định dữ liệu đã được snapshot, xử lý hoặc xác nhận | Nối backfill với stream mới và phát hiện khoảng trống |
| Rollback | Đưa traffic trở lại source hoặc một trạng thái đã xác minh | Khôi phục dịch vụ khi target chưa đạt tiêu chí |

Backfill và dual-write giải quyết hai khoảng thời gian khác nhau. Backfill đưa dữ liệu cũ sang target; dual-write giữ dữ liệu mới đồng bộ trong lúc backfill và kiểm thử diễn ra. Shadow read kiểm tra truy vấn; canary read kiểm tra hành vi thực tế; cutover thay đổi nơi phục vụ chính.

## 3. Xác định nguồn sự thật và thiết kế đường fan-out

Trước khi bật dual-write, chỉ định rõ:

- **System of record:** nơi được xem là nguồn dữ liệu có thẩm quyền trong từng giai đoạn.
- **Event identity:** cách xác định một sự kiện duy nhất, chẳng hạn event ID từ ứng dụng hoặc tổ hợp khóa nghiệp vụ.
- **Event time:** thời điểm sự kiện xảy ra, khác với thời điểm database nhận write.
- **Checkpoint:** offset từ message broker, sequence number hoặc watermark có thể tái tạo.
- **Retry owner:** thành phần chịu trách nhiệm retry và theo dõi kết quả của từng đích.
- **Cutover owner:** người có quyền quyết định chuyển luồng dựa trên số liệu đã thống nhất.

Có ba cách fan-out thường gặp:

| Cách fan-out | Phù hợp khi | Rủi ro cần kiểm soát |
|---|---|---|
| Ứng dụng ghi trực tiếp hai database | Số ứng dụng ít, có thể sửa client và theo dõi từng write | Một request thành công một phần; phải tự quản lý retry và idempotency |
| Message broker/event stream phát tới hai consumer | Hệ thống đã có Kafka hoặc queue bền vững, cần replay và checkpoint | Cần quản lý offset, retention, consumer lag và thứ tự sự kiện |
| Telegraf có nhiều output | Dữ liệu được thu thập/chuẩn hóa qua Telegraf | Mỗi output có buffer độc lập; không có transaction chung giữa hai database |

Ưu tiên một nguồn sự kiện bền vững có thể replay nếu ứng dụng cần đảm bảo không mất event. Nếu dùng dual-write trực tiếp, không gửi một request tới source, chờ response rồi mới gửi target mà không lưu trạng thái từng đích: tiến trình có thể crash giữa hai request và không biết phải gửi bù ở đâu.

## 4. Dual-write bằng Telegraf

Telegraf cho phép khai báo nhiều output plugin trong cùng một agent, kể cả nhiều instance của cùng một plugin. Mỗi output nhận metric đi qua filter của chính nó và gửi độc lập tới đích. Đây là cách đơn giản để gửi cùng telemetry tới InfluxDB 2.x và InfluxDB 3 trong giai đoạn thử nghiệm.

Ví dụ agent ghi đồng thời vào bucket của InfluxDB 2.x và database của InfluxDB 3:

```toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  metric_batch_size = 5000
  metric_buffer_limit = 100000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffers"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  alias = "source-v2"
  urls = ["https://influx-v2.example.net:8086"]
  token = "$INFLUX_V2_TOKEN"
  organization = "operations"
  bucket = "telemetry"

[[outputs.influxdb_v3]]
  alias = "target-v3"
  urls = ["https://influx-v3.example.net:8181"]
  token = "$INFLUX_V3_TOKEN"
  database = "telemetry"
```

Đối với nguồn InfluxDB 1.x, có thể dùng output `outputs.influxdb` với database/retention policy và credentials phù hợp. Với đích v3, dùng `outputs.influxdb_v3` cho workload mới; khi giữ client cũ, endpoint compatibility v1/v2 có thể giúp chuyển đổi từng bước.

### 4.1 Buffer và lỗi của từng output

Mỗi output có buffer riêng. Khi một destination không truy cập được, batch của output đó được giữ lại và retry ở lần flush tiếp theo. Mặc định buffer nằm trong memory; nếu đầy, Telegraf bỏ metric cũ nhất để nhận metric mới. Nếu Telegraf dừng, memory buffer bị mất.

Có thể dùng `buffer_strategy = "disk"` để mỗi output ghi buffer vào write-ahead log trong `buffer_directory`. Sau restart, Telegraf gửi các entry còn tồn tại trước khi gửi metric mới. Tuy nhiên, dung lượng disk buffer không được giới hạn tự động; cần giám sát dung lượng thư mục, inode, tốc độ tăng và cảnh báo trước khi disk đầy.

Một output có thể tiếp tục ghi source trong khi output target đang retry, hoặc ngược lại. Điều đó giúp hệ thống còn hoạt động khi một đích lỗi, nhưng cũng tạo drift tạm thời. Theo dõi riêng:

- Output alias và destination health.
- Batch write success/failure và retry.
- Buffer size/oldest buffered metric age.
- Disk usage của `buffer_directory`.
- Số metric bị drop/rejected nếu plugin có báo cáo.
- Thời gian target bắt kịp sau outage.

Telegraf không cung cấp transaction commit chung giữa hai output. Disk buffer cũng không thay thế message broker hoặc event ledger khi cần chứng minh từng sự kiện đã được hai đích xác nhận. Nếu nguồn dữ liệu là queue, đánh giá thêm cơ chế tracking/acknowledgment của input để tránh ack event trước khi output bền vững.

### 4.2 Dùng filter có chủ đích

Mặc định, mỗi output nhận tất cả metric qua filter của nó. Nếu một output dùng `namepass`, `namedrop`, `tagpass`, `tagdrop`, `fieldinclude` hoặc `tagexclude`, hai đích có thể nhận các tập dữ liệu khác nhau. Đây có thể là chủ đích trong canary, nhưng phải ghi rõ trong migration manifest. Khi kiểm tra parity, không so hai output có filter khác nhau rồi kết luận database làm mất dữ liệu.

Trong giai đoạn đầu, nên giữ cùng pipeline processors, aggregators và metric filters cho cả hai output. Nếu cần chuyển đổi schema cho target, thực hiện trong pipeline có version và kiểm thử riêng; không đổi processor giữa lúc đo drift nếu không ghi nhận lại baseline.

## 5. Dual-write ở tầng ứng dụng: outbox và trạng thái từng đích

Nếu ứng dụng ghi trực tiếp hai database, cần lưu trạng thái giao hàng theo từng destination. Một request có thể thành công ở source nhưng thất bại ở target. Retry toàn bộ request có thể ghi lặp source; bỏ qua retry có thể làm target thiếu dữ liệu.

Mẫu transactional outbox:

1. Trong transaction nghiệp vụ, lưu event vào bảng outbox cùng event ID và payload.
2. Worker đọc outbox và gửi event tới source, target hoặc cả hai.
3. Ghi trạng thái thành công riêng cho từng destination.
4. Chỉ đánh dấu event hoàn tất khi đạt chính sách xác nhận đã định nghĩa.
5. Retry destination thất bại theo backoff; lưu số lần thử, lỗi cuối và thời điểm thành công.
6. Có dead-letter path và công cụ replay có audit.

Ví dụ trạng thái:

| event_id | source_status | target_status | next_action |
|---|---|---|---|
| evt-1001 | delivered | delivered | Complete |
| evt-1002 | delivered | retrying | Retry target |
| evt-1003 | retrying | delivered | Retry source |
| evt-1004 | failed | failed | Dead-letter/review |

Outbox không làm hai database thành một transaction phân tán. Nó tạo nhật ký bền vững để có thể retry và đối soát. Với message broker, áp dụng cùng nguyên tắc bằng consumer group riêng, offset/checkpoint riêng cho mỗi đích và retention đủ dài để replay khi một consumer tụt lại.

### 5.1 Idempotency và retry

Mỗi event cần một định danh ổn định ở tầng ứng dụng hoặc event stream. Không dùng timestamp đơn lẻ làm event ID: nhiều sự kiện có thể cùng timestamp, và precision có thể bị chuyển đổi khi đổi API.

Trong InfluxDB, point identity dựa trên measurement/table, tag set và timestamp. InfluxDB 1.x/2.x và InfluxDB 3 không có cùng hành vi khi ghi lại point trùng. Với InfluxDB 3, duplicate point hợp nhất field set; nếu hai write đặt cùng field với giá trị khác nhau, không thể dựa vào thứ tự gửi để bảo đảm last-write-wins. Vì vậy, retry phải gửi lại payload bất biến; không dùng overwrite cùng timestamp để sửa giá trị mới nhất. Nếu cần audit từng event, giữ event ID trong nguồn ledger hoặc thiết kế append-only có khóa/thời gian riêng phù hợp, không tự ý thêm UUID tag cho mọi point nếu điều đó làm tăng cardinality quá mức.


## 6. Căn chỉnh schema và write semantics giữa các thế hệ

Dual-write chỉ có ý nghĩa khi hai đích diễn giải cùng payload theo cùng quy ước. Trước khi gửi dữ liệu, lập schema contract gồm measurement/table, tag keys, field keys, field types, timestamp source, precision, retention và quy tắc xử lý late data.

### 6.1 Ánh xạ khái niệm

| InfluxDB 1.x/2.x | InfluxDB 3 | Điều cần xác minh |
|---|---|---|
| Database + retention policy (v1) | Database | Cách ánh xạ retention và tên namespace |
| Bucket (v2) | Database | Bucket ID/name, retention và database đích |
| Measurement | Table | Tên/case, ký tự đặc biệt và schema |
| Tag | Tag column | Tag keys, kiểu string, thứ tự/primary key |
| Field | Field column | Kiểu số/string/boolean và null behavior |
| Timestamp | `time` column | Event time, UTC và precision |

InfluxDB 3 dùng database/table/column model. Bucket v2 tương ứng database v3; measurement v1/v2 tương ứng table v3. Tuy nhiên, ánh xạ tên không có nghĩa mọi semantics cũ đều giống nhau. Retention, query API, schema evolution và duplicate handling cần kiểm tra riêng.

### 6.2 Tag và field trong InfluxDB 3

Tag columns của một table InfluxDB 3 là bất biến sau khi table được tạo. Một tag key mới không thể được thêm vào table hiện hữu theo cách như schema cũ. Tag key và field key cũng không được trùng tên trong cùng table.

Do đó:

- Xác định đầy đủ tag keys trước khi bắt đầu dual-write.
- Tạo table bằng một payload/schema có thứ tự tag key nhất quán.
- Không để Telegraf hoặc ứng dụng gửi lúc `site` là tag, lúc khác lại là field.
- Kiểm tra field types thống nhất: integer, unsigned integer, float, string hoặc boolean.
- Dùng tên tag/field riêng biệt; không đổi từ field `status` sang tag `status` trong cùng table.
- Nếu cần schema mới, đánh giá tạo table/database mới hoặc migration schema theo khả năng của đúng product/version.

Ví dụ schema contract:

| Table | Tags | Fields | Timestamp |
|---|---|---|---|
| `env_sensor` | `site`, `device_id`, `firmware` | `temperature_c: float`, `humidity_pct: float`, `battery_mv: integer` | UTC nanosecond |
| `machine_state` | `plant`, `machine_id` | `state: string`, `rpm: float`, `alarm: boolean` | UTC nanosecond |

### 6.3 Timestamp precision và event time

Chọn một precision chung cho payload và ghi rõ trong cả hai output. InfluxDB 1.x/v2-compatible endpoints yêu cầu precision tường minh hoặc dùng default theo API; v3 native `/api/v3/write_lp` mặc định có thể auto-detect theo magnitude. Trong dual-write, không dựa vào auto-detect vì timestamp nhỏ hoặc dữ liệu test có thể bị hiểu thành seconds/milliseconds/microseconds khác dự định.

Các nguyên tắc:

- Giữ event time gốc; không thay bằng thời điểm Telegraf flush hoặc database nhận request.
- Chuẩn hóa timezone về UTC.
- Chọn precision đủ cho thiết bị và nguồn dữ liệu; không tự tăng precision nếu nguồn chỉ có milliseconds.
- Kiểm tra min/max timestamp sau write để phát hiện sai bậc độ lớn.
- Dùng cùng time window và boundary khi đối soát.
- Định nghĩa late-arriving data và thời gian chờ trước khi chốt drift.

Ví dụ timestamp millisecond phải được gửi với `precision=ms` cho API v1/v2-compatible; v3 native có thể dùng `precision=millisecond`. Dù v3 lưu timestamp nội bộ ở nanosecond, điều đó không có nghĩa payload millisecond tự biến thành dữ liệu có độ chính xác nanosecond.

### 6.4 Write endpoint và partial success

InfluxDB 3 cung cấp ba endpoint line protocol:

| Endpoint | Mục đích | Batch có một dòng lỗi |
|---|---|---|
| `/write` | Tương thích client v1 | Reject toàn batch |
| `/api/v2/write` | Tương thích client v2/Telegraf `outputs.influxdb_v2` | Reject toàn batch |
| `/api/v3/write_lp` | Native v3 write API | Mặc định chấp nhận dòng hợp lệ và trả lỗi cho dòng bị reject (`accept_partial=true`) |

Với native v3 API, có thể đặt `accept_partial=false` để reject toàn bộ batch. Mặc định partial write tạo tình huống HTTP 400 nhưng một phần point đã được ghi. Không coi 400 luôn có nghĩa batch chưa ghi gì; phải đọc error body và đếm accepted/rejected lines.

Ngược lại, v1/v2 compatibility endpoints của v3 là all-or-nothing. Nếu một dòng sai, toàn batch bị reject và `accept_partial` không có tác dụng. Chọn API và policy nhất quán; log status, rejected line, batch ID và retry. Tránh retry mù một batch partial vì các dòng đã accepted có thể được gửi lại.

**Phân biệt product đích:** InfluxDB 3 Core, Enterprise và Cloud single-tenant có native v3 write API; InfluxDB Cloud Serverless dùng v1/v2 compatibility endpoints và không cung cấp native `/api/v3/write_lp`. Trước khi cấu hình output plugin hoặc client, xác minh API surface của đúng product/edition; không suy luận từ nhãn “InfluxDB 3”.

## 7. Backfill và checkpoint: nối dữ liệu lịch sử với dữ liệu mới

Dual-write không tự chuyển lịch sử. Trước cutover, target phải có cả dữ liệu cũ cần truy vấn lẫn dữ liệu mới phát sinh trong thời gian migration. Thiết kế checkpoint để không tạo khoảng trống giữa backfill và live stream.

### 7.1 Ưu tiên checkpoint có thể replay

Tốt nhất, dùng offset/sequence của message broker hoặc event log làm checkpoint. Quy trình tổng quát:

1. Xác định checkpoint `C` tại một thời điểm nhất quán.
2. Tạo snapshot/export source đại diện cho dữ liệu đã commit tới `C`.
3. Bắt đầu hoặc xác nhận consumer dual-write đã xử lý mọi event sau `C` tới cả hai đích.
4. Import snapshot vào target theo batch có giới hạn.
5. Replay từ checkpoint `C` theo đúng thứ tự hoặc quy tắc ordering của nguồn.
6. Dùng event ID để phát hiện bản ghi trùng và lưu kết quả replay.
7. Chờ consumer lag về 0 hoặc dưới ngưỡng được duyệt trước khi kiểm tra drift.

Snapshot và stream phải có quan hệ checkpoint rõ ràng. Nếu snapshot đã bao gồm event `C` nhưng consumer replay cũng gửi `C`, cần quy tắc dedupe. Nếu snapshot kết thúc trước `C` nhưng replay bắt đầu sau `C`, có thể mất dữ liệu ở khoảng giữa. Ghi rõ inclusive/exclusive của offset hoặc sequence.

### 7.2 Khi chỉ có timestamp watermark

Nếu nguồn không có log offset, có thể dùng timestamp watermark, nhưng phải tính tới late-arriving data và clock skew. Một sensor có thể gửi hôm nay một sample mang event time của hôm qua; chỉ lọc `time > T0` sẽ bỏ sót sample đến muộn.

Một phương án thực tế:

- Chọn cửa sổ overlap đủ lớn theo độ trễ ingest quan sát được.
- Export snapshot với ranh giới thời gian cố định.
- Dual-write liên tục trong lúc backfill.
- Đối soát event/point identity trong vùng overlap.
- Chỉ chốt watermark khi cửa sổ late-data đã qua và source không còn backlog chưa xử lý.

Không coi timestamp là sequence number. Nếu cần đảm bảo không mất event, hãy bổ sung durable event log hoặc tạm dừng ingest ngắn để chốt snapshot/checkpoint đồng nhất.

### 7.3 Tránh backfill làm nghẽn live writes

Backfill có thể tạo tải lớn hơn ingest bình thường. Chạy theo partition thời gian hoặc measurement/table, giới hạn batch/concurrency và theo dõi target write latency, WAL, compaction, CPU, object storage và query SLO. Nếu live writes bị chậm, giảm tốc độ backfill hoặc pause; không để job lịch sử làm trễ telemetry mới.

Tách metrics của backfill khỏi metrics của live dual-write. Ghi lại partition đã hoàn tất, số point đọc, số point ghi, rejected count, retry và checksum. Có thể chạy lại một partition chỉ khi retry policy và duplicate semantics đã được kiểm tra.

## 8. Theo dõi drift: đo cả completeness và correctness

Drift có nhiều dạng. Phải phân biệt **delivery lag** (đích chưa nhận kịp), **data loss** (đích không có record cần có), **schema drift** (cấu trúc khác nhau), **semantic drift** (query trả nghĩa khác nhau) và **performance drift** (đích mới chậm hoặc lỗi hơn).

### 8.1 Bộ kiểm tra theo từng chiều

| Chiều kiểm tra | Cách đo | Lỗi có thể phát hiện |
|---|---|---|
| Delivery | Buffer age, queue lag, last successful write | Một output tụt lại |
| Completeness | Count theo table/measurement và time window | Thiếu point hoặc thiếu cả partition |
| Distribution | Count theo site/device/firmware/tag | Mất dữ liệu ở một nhóm cụ thể |
| Time coverage | Min/max timestamp, count theo bucket | Precision sai, gap, late data |
| Values | Min/max/mean/sum và checksum theo partition | Field bị đổi kiểu/đổi giá trị |
| Schema | Table/measurement, tag keys, field keys/types | Tag bị chuyển field hoặc cột bị reject |
| Query parity | Row count, group keys, aggregate và null behavior | Query dịch sai semantics |
| Performance | Write p95/p99, query p95/p99, errors | Target chưa đủ capacity |

Không chỉ so tổng count. Nếu một device mất 100 point nhưng device khác bị duplicate 100 point, tổng vẫn bằng nhau. Luôn chia theo time window và các dimensions có ý nghĩa nghiệp vụ.

### 8.2 Định nghĩa drift metric

Với mỗi partition (ví dụ measurement/table + site + cửa sổ 5 phút), ghi:

- `source_count`, `target_count`.
- `source_min_time`, `target_min_time`.
- `source_max_time`, `target_max_time`.
- Aggregate theo field: count, min, max, sum, mean.
- Số tag values và field columns quan sát được.
- Số write rejected, retry và backlog.
- Thời điểm kiểm tra và trạng thái watermark.

Sai lệch count tuyệt đối:

\[
\Delta count = |target\_count - source\_count|
\]

Tỷ lệ sai lệch:

\[
drift\_ratio =
\frac{|target\_count - source\_count|}
{\max(source\_count, 1)}
\]

Đặt ngưỡng riêng cho dữ liệu chính xác và dữ liệu có thể đến muộn. Với dữ liệu đã qua late-arrival window, thường yêu cầu count bằng nhau; với cửa sổ đang mở, cho phép lag có giới hạn và ghi rõ thời gian chờ.

### 8.3 So sánh giá trị số

Đối với aggregate float, dùng tolerance tuyệt đối và tương đối thay vì so chuỗi hiển thị:

\[
|target - source| \leq absolute\_tol +
relative\_tol \times |source|
\]

Tolerance phải dựa trên độ chính xác nguồn, kiểu dữ liệu và yêu cầu nghiệp vụ. Không nới tolerance chỉ để làm test pass.

## 9. Query parity khi chuyển từ InfluxQL/Flux sang SQL

Một phần drift không đến từ dữ liệu mà đến từ query đã đổi semantics. Cùng một dashboard có thể dùng range khác, fill policy khác, timezone khác hoặc aggregate khác sau khi chuyển ngôn ngữ. Trước khi so hiệu năng, phải chứng minh hai query đang hỏi cùng một câu hỏi.

### 9.1 Ví dụ so sánh aggregate theo site

Giả sử cần so số sample và nhiệt độ trung bình của table/measurement `env_sensor` trong một giờ UTC. Dùng cùng start/stop cố định, start inclusive và stop exclusive.

**Nguồn InfluxDB 2.x — Flux:**

```flux
from(bucket: "telemetry")
  |> range(
      start: 2026-12-01T00:00:00Z,
      stop: 2026-12-01T01:00:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> group(columns: ["site"])
  |> mean()
```

Chạy thêm query `count()` trên cùng pipeline nếu cần kiểm tra số sample. Khi chuyển sang InfluxDB 3, Flux không được hỗ trợ; phải chuyển pipeline sang SQL hoặc InfluxQL và xác minh lại kết quả.

**Nguồn InfluxDB 1.x — InfluxQL:**

```sql
SELECT
  COUNT("temperature_c") AS "sample_count",
  MEAN("temperature_c") AS "mean_temperature_c"
FROM "env_sensor"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z'
GROUP BY "site"
```

**Đích InfluxDB 3 — SQL:**

```sql
SELECT
  site,
  COUNT(temperature_c) AS sample_count,
  AVG(temperature_c) AS mean_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
GROUP BY site
ORDER BY site
```

Các query trên minh họa cùng phép tổng hợp theo site. Với nguồn Flux, query `mean()` và query `count()` cần được chạy riêng hoặc kết hợp thành pipeline có cùng grouping. Khi so kết quả, canonicalize thứ tự group key trước khi so sánh; không giả định database trả row theo cùng thứ tự nếu không có `ORDER BY`.

### 9.2 So sánh time-window aggregates

Flux `aggregateWindow`, InfluxQL `GROUP BY time()` và SQL `date_bin()` có tham số và quy tắc fill khác nhau. Khi so bucket:

- Dùng cùng độ dài interval và cùng origin/offset.
- Dùng cùng start/stop, timezone và boundary.
- Đặt rõ `createEmpty` trong Flux, `fill()` trong InfluxQL và gap-fill behavior trong SQL.
- So timestamp bắt đầu bucket, không chỉ so số bucket.
- Không so query có `fill(0)` với query bỏ bucket rỗng.

Ví dụ SQL v3 gom theo cửa sổ 5 phút:

```sql
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  COUNT(temperature_c) AS sample_count,
  AVG(temperature_c) AS mean_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
GROUP BY 1, site
ORDER BY window_start, site
```

Nếu nguồn dùng `GROUP BY time(5m)` hoặc `aggregateWindow(every: 5m)`, kiểm tra bucket boundaries bằng một dataset nhỏ có điểm ngay trước, đúng tại và ngay sau ranh giới. Một khác biệt lệch một bucket có thể làm dashboard trông như dữ liệu bị mất dù tổng count cả giờ vẫn bằng nhau.

### 9.3 Những khác biệt truy vấn cần kiểm tra

- **Flux:** không được hỗ trợ trong InfluxDB 3; phải chuyển sang SQL hoặc InfluxQL. Không coi compatibility write API là compatibility cho Flux.
- **InfluxQL:** có API `/query` tương thích v1, nhưng một số tính năng InfluxQL của engine v3 vẫn đang được triển khai lại; kiểm tra feature support của phiên bản đích.
- **SQL:** là query language chính của InfluxDB 3; hỗ trợ joins, unions, window functions và các tính năng SQL của DataFusion, nhưng không tự động giống mọi pipeline Flux.
- **Fill/null:** phân biệt bucket không có row với row có field null; xác minh `fill`, `createEmpty`, `date_bin_gapfill`, `locf` hoặc `interpolate`.
- **Time semantics:** cố định UTC, range boundary, offset và cách xử lý late data.
- **Type/cast:** xác minh integer/float/string/boolean, null và phép cast sau migration.
- **Ordering:** chỉ yêu cầu row order khi query có `ORDER BY`; nếu không, canonicalize trước khi so.

Lưu lại query ID, query text, parameters, language, expected row count và tolerance trong migration test suite. Sau mỗi thay đổi query, chạy lại correctness suite trước khi đưa kết quả latency vào báo cáo.

## 10. Shadow read và canary read

### 10.1 Shadow read: đọc target nhưng không phục vụ người dùng

Trong shadow read, ứng dụng hoặc query gateway gửi một bản query tới source để phục vụ người dùng và một bản query tương đương tới target để so sánh. Kết quả target được lưu để phân tích, không trả về cho người dùng trong giai đoạn đầu.

Để shadow read có ý nghĩa:

- Dùng cùng tham số time range, filters, grouping, timezone và query variables.
- Dùng cùng data snapshot hoặc ghi rõ source/target lag tại thời điểm chạy.
- So row count, group keys, bucket timestamps, aggregates, null/fill behavior.
- Ghi latency, error rate, timeout và bytes returned của cả hai query.
- Không gửi hai lần cùng một query làm tăng tải production ngoài capacity đã dự phòng.
- Ẩn hoặc hash dữ liệu nhạy cảm trong query logs; không ghi token vào log.

Nếu target chưa có đủ historical backfill hoặc còn lag, shadow query sẽ trả ít dữ liệu hơn. Khi đó cần phân biệt query mismatch do dữ liệu chưa bắt kịp với mismatch do chuyển ngôn ngữ sai. Chỉ so các time window đã qua late-arrival window và có watermark xác nhận.

### 10.2 Canary read: chuyển nhóm nhỏ sang target

Sau khi shadow read đạt tiêu chí, chuyển một nhóm nhỏ người dùng, dashboard hoặc ứng dụng sang target. Chọn nhóm có thể quan sát riêng và có phương án chuyển lại nhanh. Có thể bắt đầu với một dashboard nội bộ, một tenant hoặc một nhóm service ít quan trọng.

Theo dõi:

- Query success/error và timeout.
- p50/p95/p99 latency.
- Số row, aggregate và kết quả nghiệp vụ.
- Tỷ lệ retry và connection errors.
- Ảnh hưởng tới target khi concurrency tăng.
- Feedback từ người dùng canary và log ứng dụng.

Tăng dần tỷ lệ canary chỉ khi các chỉ số nằm trong ngưỡng đã định. Không tăng traffic chỉ dựa vào việc một vài query mẫu chạy thành công.

### 10.3 Tránh làm sai số đo

Shadow/canary có thể làm tăng query load trên target. Nếu target chậm vì shadow traffic vượt khả năng, không thể kết luận hiệu năng production sẽ như vậy; ngược lại, nếu chỉ chạy một query tuần tự, không thể kết luận target đủ tải. Ghi rõ số lượng query shadow, concurrency và tỷ lệ traffic trong từng giai đoạn.

## 11. Xác định cutover gate và chuyển luồng

Cutover là quyết định dựa trên bằng chứng, không dựa trên lịch dự kiến. Trước khi chuyển luồng, thống nhất gate và người có quyền phê duyệt.

### 11.1 Các gate bắt buộc

| Gate | Điều kiện cần đạt | Bằng chứng |
|---|---|---|
| Data coverage | Backfill hoàn tất tới checkpoint; live stream không có gap | Manifest, watermark, partition report |
| Delivery | Hai output/consumer không có backlog vượt ngưỡng | Buffer age, queue lag, retry |
| Write correctness | Không có rejected line chưa xử lý; schema/type ổn định | API response, error log, accepted/rejected count |
| Drift | Count/time coverage/aggregate đạt tolerance | Drift dashboard và query results |
| Query parity | Query critical đã chuyển và so khớp semantics | Query suite, shadow read report |
| Performance | Target đạt SLO dưới concurrency dự kiến | p95/p99, throughput, resource |
| Operations | Backup, alerting, runbook và on-call sẵn sàng | Restore drill, alert test, owner |
| Rollback | Source còn đủ dữ liệu hoặc có replay plan để quay lại | Tested rollback procedure |

Ngưỡng cụ thể do hệ thống đặt. Ví dụ, dữ liệu đã ổn định có thể yêu cầu count mismatch bằng 0; cửa sổ còn late data có thể cho phép lag dưới một chu kỳ ingest. Không dùng một ngưỡng chung cho mọi measurement hoặc mọi loại event.

### 11.2 Trình tự cutover khuyến nghị

1. **Freeze migration config:** đóng băng schema contract, query suite, endpoint và token policy.
2. **Drain backlog:** chờ Telegraf output buffer, broker lag và outbox pending giảm về 0 hoặc ngưỡng đã duyệt.
3. **Chốt watermark cuối:** ghi checkpoint và xác minh target đã xử lý tới mốc đó.
4. **Chạy final drift:** so count, timestamp coverage, aggregates và query suite trên các partition đã ổn định.
5. **Switch reads:** chuyển read gateway/ứng dụng canary sang target, sau đó tăng tỷ lệ theo từng bước.
6. **Switch primary writes:** khi target ổn định, đổi primary write endpoint sang target. Nếu còn cần rollback nhanh, giữ dual-write tới source trong cửa sổ rollback đã định.
7. **Observe:** theo dõi write/query SLO, drift, error và backlog trong thời gian quan sát.
8. **Stop legacy writes:** chỉ tắt output source khi rollback window kết thúc và đã có kế hoạch replay dữ liệu target-only nếu phải quay lại.
9. **Archive:** lưu manifest, metrics, drift reports, query versions và thời điểm cutover.

Không tắt source write ngay khi chuyển read. Nếu target phát sinh dữ liệu mới mà source không còn nhận, rollback đọc về source sẽ thiếu dữ liệu sau mốc dừng dual-write. Muốn rollback sau thời điểm đó phải có reverse replication hoặc replay target-only events về source; nếu không có, rollback chỉ khôi phục traffic cũ chứ không bảo đảm dữ liệu mới.

## 12. Rollback: quay lại có kiểm soát

### 12.1 Trigger rollback

Định nghĩa trigger trước cutover. Ví dụ:

- Target write error/rejected rate vượt ngưỡng hoặc có batch partial chưa được đối soát.
- Buffer age/consumer lag vượt RPO hoặc tiếp tục tăng.
- Drift count hoặc aggregate vượt tolerance sau late-arrival window.
- Query critical trả thiếu group/bucket hoặc khác kết quả nghiệp vụ.
- Query p95/p99, timeout hoặc error rate vượt SLO.
- Target gặp schema rejection, Catalog/storage issue hoặc capacity pressure.
- Telegraf buffer disk gần đầy hoặc agent drop metrics.
- Alerting, backup hoặc runbook không hoạt động như đã kiểm thử.

Không rollback chỉ vì một spike ngắn đã nằm trong ngưỡng cảnh báo; dùng cửa sổ đánh giá và điều kiện severity đã định trước. Nhưng lỗi mất dữ liệu, sai timestamp hoặc schema rejection diện rộng cần dừng rollout ngay.

### 12.2 Rollback khi vẫn dual-write

Nếu source vẫn nhận mọi live writes:

1. Dừng tăng canary và chuyển read traffic về source.
2. Giữ source là primary; không xóa target hoặc buffer.
3. Xác định lỗi ở target và lưu error/batch IDs.
4. Retry hoặc replay target sau khi sửa lỗi.
5. Đối soát source và target tới watermark mới.
6. Ghi lại thời điểm rollback và dữ liệu cần backfill lại.

Đây là trạng thái rollback đơn giản nhất vì source vẫn có dữ liệu mới.

### 12.3 Rollback sau khi đã chuyển target-only writes

Nếu source đã ngừng nhận live writes, không thể chỉ đổi URL về source rồi tuyên bố rollback hoàn tất. Source có thể thiếu mọi event kể từ lúc dừng dual-write.

Cần một trong các cách:

- Replay event log/outbox từ checkpoint cuối cùng mà source đã nhận.
- Reverse-write từ target về source bằng job có kiểm soát và kiểm tra duplicate/type semantics.
- Khôi phục source từ snapshot rồi replay phần event mới.
- Nếu không thể replay, phải ghi rõ khoảng dữ liệu bị mất và xin quyết định theo quy trình incident/business continuity.

Không giả định export từ InfluxDB 3 rồi import ngược về TSM luôn giữ nguyên schema và semantics. Kiểm tra data types, tags/fields, retention, timestamp precision, duplicate point behavior và query dependencies trước khi dùng reverse migration.

### 12.4 Bảo vệ dữ liệu trong thời gian rollback

Giữ source read-only hoặc write-enabled theo chính sách rõ ràng; tránh để hai hệ thống cùng được xem là primary và nhận các lệnh update không có thứ tự. Với InfluxDB 3, duplicate overwrite cùng point identity không bảo đảm last-write-wins. Nếu nghiệp vụ cần trạng thái mới nhất, dùng append-only event hoặc nguồn trạng thái có version/sequence riêng thay vì ghi đè timestamp cũ.





## 13. Dashboard và cảnh báo cho giai đoạn dual-write

Một dashboard migration nên hiển thị source và target cạnh nhau, có filter theo measurement/table, destination, environment và time window.

| Nhóm metric | Theo dõi | Cảnh báo khi |
|---|---|---|
| Write delivery | Requests, accepted/rejected batches, retry count theo destination | Error/reject tăng hoặc không có success trong chu kỳ dự kiến |
| Telegraf | Buffer size/age, dropped metrics, disk buffer usage, output health | Buffer age tăng liên tục, buffer đầy hoặc disk gần đầy |
| Broker/outbox | Consumer lag, pending events, oldest event age, dead-letter count | Lag vượt RPO hoặc dead-letter tăng |
| Backfill | Partition completed, read/write count, retry, throughput | Partition treo, checksum mismatch hoặc live write bị ảnh hưởng |
| Drift | Count delta, drift ratio, min/max time, aggregate delta | Vượt tolerance sau late-arrival window |
| Query | Shadow query success, latency p95/p99, row count mismatch | Query critical lỗi hoặc chậm hơn SLO |
| Capacity | CPU, memory, disk/WAL, object storage, connections | Saturation hoặc backlog không giảm |
| Cutover | Current read/write destination, canary percentage, watermark | Endpoint lệch cấu hình hoặc traffic tăng ngoài kế hoạch |

Mọi alert cần chứa destination, query/measurement, time window, watermark, batch ID hoặc event offset liên quan. Một cảnh báo chỉ ghi “InfluxDB write failed” không đủ để người trực xác định cần retry source hay target.

### 13.1 Báo cáo drift có thể audit

Mỗi lần đối soát nên lưu:

- Migration run ID và source/target version.
- Start/stop UTC và watermark/checkpoint.
- Query ID, language và query text/version.
- Partition key và dimensions đã so.
- Source count, target count, absolute delta và ratio.
- Aggregate source/target, tolerance và pass/fail.
- Accepted/rejected writes, retries và backlog.
- Người chạy, thời điểm chạy và kết quả.

Không chỉ lưu dashboard screenshot. Lưu kết quả dạng bảng/JSON/CSV có thể so lại sau này và liên kết tới raw logs.

## 14. Ví dụ kế hoạch chuyển từ InfluxDB 2.x sang InfluxDB 3

Giả sử Telegraf đang ghi metrics thiết bị vào bucket `telemetry` của InfluxDB 2.x. Đích là database `telemetry` trên InfluxDB 3. Ứng dụng có dashboard dùng Flux, và source nhận late data tối đa khoảng 10 phút.

### Giai đoạn A — chuẩn bị

1. Lập schema contract cho `env_sensor`, `site`, `device_id`, `firmware`, các field và timestamp precision.
2. Chọn database đích, token riêng và API endpoint v3.
3. Chuyển query Flux critical sang SQL hoặc InfluxQL; chạy unit/correctness tests.
4. Tạo Telegraf config có hai outputs; bật disk buffer và giám sát thư mục buffer.
5. Tạo dashboard hiển thị output health, buffer age, write errors và drift.
6. Chọn watermark/checkpoint. Nếu không có event offset, dùng snapshot/export có ranh giới rõ và cửa sổ overlap lớn hơn late-arrival window.

### Giai đoạn B — backfill và dual-write

1. Bật output target và xác nhận cả source lẫn target đều nhận cùng metric.
2. Ghi migration start time, output alias và version config.
3. Export dữ liệu lịch sử tới watermark; import theo partition và giới hạn tốc độ.
4. Tiếp tục dual-write live metrics; không pause ingest nếu không cần thiết.
5. Đối soát partition đã backfill và vùng overlap; kiểm tra rejected lines và buffer age.
6. Chạy drift checks theo site/device và các time window đã ổn định.

### Giai đoạn C — shadow/canary

1. Shadow các dashboard query trên target.
2. So row count, bucket timestamp, mean/count và null/fill behavior.
3. Chuyển một dashboard nội bộ sang target; theo dõi p95/p99 và feedback.
4. Tăng dần nhóm canary khi mọi gate pass.
5. Chạy burst/soak test và thử một lần target outage để xác minh Telegraf buffer/retry.

### Giai đoạn D — cutover và đóng migration

1. Chờ buffer/consumer lag về 0 hoặc ngưỡng được duyệt.
2. Chốt final watermark và chạy full drift report.
3. Chuyển read traffic chính sang target.
4. Chuyển primary writes sang target nhưng giữ dual-write về source trong rollback window.
5. Sau khi rollback window kết thúc, xác nhận target ổn định và ngừng source output.
6. Giữ source read-only theo retention plan; lưu backup, manifest, query suite và drift report.
7. Thu hồi token cũ sau khi xác nhận không còn client dùng endpoint source.

### 14.1 Migration manifest mẫu

```yaml
migration:
  id: influx-v2-to-v3-telemetry-2026-12
  source:
    product: influxdb-oss
    version: "2.x"
    bucket: telemetry
  target:
    product: influxdb-3
    version: "3.x"
    database: telemetry

write:
  mode: dual
  source_output: source-v2
  target_output: target-v3
  timestamp_precision: ns
  target_api: /api/v3/write_lp
  accept_partial: false
  durability: synchronous

checkpoint:
  type: event_offset
  value: "partition-0:offset-918273"
  late_arrival_window: 10m

validation:
  group_by: [table, site, device_id, time_window]
  count_mismatch_tolerance: 0
  aggregate_tolerance:
    absolute: 0.0001
    relative: 0.00001
  shadow_queries: 18
  canary_percent: 5

cutover:
  read_switch_approved: false
  write_switch_approved: false
  rollback_window: 24h
```

Manifest chỉ là ví dụ cấu trúc. Giá trị `accept_partial`, precision, durability, tolerance và checkpoint phải được chọn theo API, workload và SLO thực tế. Không đưa token/password vào manifest; lưu secret reference ở hệ thống quản lý secrets.

## 15. Sai lầm thường gặp trong dual-write và cutover

1. **Coi dual-write là transaction nguyên tử.** Hai output độc lập có thể có kết quả thành công/thất bại khác nhau; phải theo dõi trạng thái từng đích.
2. **Chỉ kiểm tra tổng point count.** Mất ở một device có thể bị bù bởi duplicate ở device khác; phân vùng theo dimensions và time window.
3. **Dùng timestamp làm event ID.** Nhiều event có thể cùng timestamp; dùng event identity hoặc checkpoint từ nguồn phát.
4. **Retry mù khi v3 partial write trả HTTP 400.** Một phần batch có thể đã được ghi; parse error body và chỉ retry phần bị reject.
5. **Dựa vào overwrite để cập nhật giá trị mới nhất trong v3.** Duplicate cùng point identity không bảo đảm last-write-wins; dùng append-only hoặc versioned event.
6. **Để schema v3 hình thành ngẫu nhiên từ write đầu tiên.** Tag columns bất biến; chốt tag keys và tên cột trước khi dual-write.
7. **Đổi tag thành field giữa chừng.** Tag/field cùng tên trong một table gây column conflict; tạo schema mới có kế hoạch.
8. **Bỏ qua timestamp precision.** Millisecond bị hiểu thành nanosecond hoặc ngược lại sẽ tạo time range sai.
9. **So Flux trực tiếp với target v3.** Flux không được hỗ trợ trên InfluxDB 3; cần rewrite sang SQL/InfluxQL và test semantics.
10. **So query trên cửa sổ còn late data.** Đợi watermark/late-arrival window hoặc phân loại mismatch là tạm thời.
11. **Không tính backlog khi tắt output cũ.** Buffer còn metric chưa gửi có thể mất khi dừng agent hoặc xóa config.
12. **Chuyển read và stop source write cùng lúc.** Không còn nguồn mới để rollback nếu target có vấn đề; giữ dual-write trong rollback window hoặc chuẩn bị replay.
13. **Không có reverse/replay plan.** Sau target-only writes, đổi URL về source không khôi phục các event source chưa nhận.
14. **Để backfill tranh tài nguyên với live writes.** Target bị overload, buffer tăng và drift lan rộng; giới hạn tốc độ backfill.
15. **Không pin query/config/version.** Kết quả drift không thể tái lập nếu schema, Telegraf hoặc query đổi giữa các lần đo.

## 16. Checklist trước khi chuyển luồng

- [ ] Đã xác định system of record và owner của cutover.
- [ ] Đã xác định source/target product, edition, version và API endpoint.
- [ ] Đã chốt schema contract: database/bucket, measurement/table, tags, fields và types.
- [ ] Đã chốt timestamp source, timezone, precision và late-arrival window.
- [ ] Đã kiểm tra tag immutability và tag/field name collision trên InfluxDB 3.
- [ ] Đã chọn fan-out path: application outbox, broker hoặc Telegraf.
- [ ] Đã kiểm tra mỗi destination có buffer, retry và error accounting riêng.
- [ ] Telegraf disk buffer đã được cấu hình và giám sát nếu cần.
- [ ] Đã kiểm tra không có metric filters khác nhau ngoài chủ đích.
- [ ] Đã có event ID hoặc checkpoint có thể replay.
- [ ] Đã định nghĩa backfill snapshot và watermark không có gap.
- [ ] Đã định nghĩa overlap/late-data handling.
- [ ] Backfill có rate limit và không làm ảnh hưởng live writes.
- [ ] Đã thống nhất xử lý partial write và all-or-nothing theo API.
- [ ] Đã thống nhất retry/idempotency và không dựa vào v3 last-write-wins.
- [ ] Đã viết query suite tương đương cho Flux/InfluxQL/SQL.
- [ ] Đã cố định query time range, timezone, fill và bucket boundary.
- [ ] Đã có drift checks theo table, time window và tag dimensions.
- [ ] Đã có tolerance cho aggregate float được phê duyệt.
- [ ] Đã có dashboard theo dõi buffer, lag, reject, drift và latency.
- [ ] Shadow read đã đạt query parity trên cửa sổ dữ liệu ổn định.
- [ ] Canary read đạt SLO và có feedback chấp nhận được.
- [ ] Cutover gates và ngưỡng rollback đã được ghi rõ.
- [ ] Đã kiểm tra rollback khi còn dual-write và sau target-only writes.
- [ ] Source vẫn được giữ trong rollback window hoặc có reverse/replay plan.
- [ ] Backup, restore, secrets, alerting và on-call runbook đã sẵn sàng.
- [ ] Đã có người phê duyệt read switch và write switch.
- [ ] Đã lưu migration manifest, watermark, drift report và raw evidence.
- [ ] Chỉ tắt legacy output khi backlog bằng 0/ngưỡng duyệt và rollback window kết thúc.

## 17. Kết luận

Ghi song song là giai đoạn kiểm chứng, không phải bằng chứng tự động rằng hai InfluxDB tương đương. Cần chọn fan-out path có thể quan sát và replay; theo dõi buffer/consumer của từng đích; chốt schema, timestamp và write API; backfill lịch sử theo checkpoint; đo drift theo partition và dimensions; chuyển query Flux/InfluxQL sang SQL/InfluxQL với semantics đã kiểm tra; sau đó mới shadow read, canary và cutover.

Khác biệt giữa các thế hệ cần được tính trực tiếp vào quy trình. InfluxDB 3 có v1/v2 compatibility write endpoints nhưng không hỗ trợ Flux; native v3 write API có partial-write behavior khác với v1/v2 compatibility endpoints. Tag columns của table v3 là bất biến, và duplicate overwrite cùng field không bảo đảm last-write-wins. Nếu không kiểm soát các khác biệt này, retry hoặc schema drift có thể tạo dữ liệu sai mà tổng count vẫn có vẻ hợp lý.

Chỉ chuyển luồng khi target đã bắt kịp checkpoint, drift nằm trong ngưỡng, query critical đạt parity, performance đạt SLO và rollback có đường dữ liệu rõ ràng. Giữ source nhận writes trong rollback window nếu cần quay lại nhanh; sau khi chuyển target-only, phải có reverse replication hoặc replay plan. Lưu manifest và raw evidence để quyết định cutover có thể kiểm tra lại được.

### Tài liệu tham khảo chính thức

- [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/).
- [Telegraf — The data pipeline, buffering and delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
- [InfluxDB 3 Core — Migrate from InfluxDB v1 or v2](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/).
- [InfluxDB 3 Enterprise — Migrate from InfluxDB v1 or v2](https://docs.influxdata.com/influxdb3/enterprise/get-started/migrate-from-influxdb-v1-v2/).
- [InfluxDB 3 Core — Compatibility APIs and client libraries](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Query data with SQL and InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/).
- [InfluxDB 3 Core — SQL date_bin time windows](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 — Which product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [Flux — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/).
