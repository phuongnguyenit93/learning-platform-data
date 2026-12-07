# Thu thập tại biên và sao chép dữ liệu theo tính năng từng sản phẩm

> **Chương:** Triển khai và mở rộng. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích cách thu thập telemetry ở nhà máy, gateway, chi nhánh hoặc thiết bị biên; giữ dữ liệu cục bộ khi đường truyền gián đoạn; và chuyển dữ liệu tới hệ thống trung tâm theo khả năng thực tế của từng thế hệ InfluxDB. Trọng tâm là phân biệt Telegraf store-and-forward, replication stream của InfluxDB OSS 2.x, clustering của InfluxDB Enterprise 1.x và Edge Data Replication (EDR) của InfluxDB 3 Enterprise.

Không có một cơ chế replication chung cho mọi phiên bản InfluxDB. Một cấu hình đúng cho InfluxDB OSS 2.x có thể không tồn tại trong InfluxDB 3 Core; EDR của InfluxDB 3 Enterprise cũng không phải replication stream của v2. Trước khi thiết kế topology, phải xác định sản phẩm, edition, storage engine, phiên bản và đích nhận dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của edge collector, edge database, regional relay và central database.
2. Chọn dữ liệu cần thu thập, lọc, tổng hợp và lưu tại biên.
3. Cấu hình Telegraf để thu thập metric và gửi tới InfluxDB cục bộ.
4. Phân biệt buffer trong RAM, disk-backed buffer, dual-write và database replication.
5. Tính dung lượng buffer theo tốc độ ingest và thời gian mất kết nối.
6. Triển khai Edge Data Replication (EDR) bằng replication stream của InfluxDB OSS 2.x.
7. Hiểu giới hạn của replication stream v2: chỉ replicate write, queue hữu hạn và không đồng bộ delete/restore.
8. Phân biệt replication factor và hinted handoff trong InfluxDB Enterprise 1.x với replication giữa các site.
9. Sử dụng Telegraf 1.38+ để ghi vào InfluxDB 3 Core/Enterprise.
10. Hiểu EDR 1.0.0 của InfluxDB 3 Enterprise: topology, delivery guarantee, WAL retention, historic fill và giám sát.
11. Nhận biết những trường hợp không được hỗ trợ, đặc biệt InfluxDB 3 Core và các dịch vụ Cloud khác nhau.
12. Thiết kế bảo mật, capacity, rollout, recovery và nghiệm thu replication.

## 2. Mô hình triển khai tại biên

### 2.1. Edge là gì?

Edge là vị trí gần nguồn sinh dữ liệu: máy công nghiệp, cảm biến, PLC, gateway, server tại chi nhánh, trạm viễn thông hoặc thiết bị IoT. Một triển khai edge có thể gồm:

- **Nguồn dữ liệu:** PLC, sensor, ứng dụng, hệ điều hành, thiết bị mạng.
- **Collector:** Telegraf hoặc agent khác lấy dữ liệu từ nguồn.
- **Local processing:** lọc, đổi tên, chuẩn hóa tag, tổng hợp hoặc loại dữ liệu nhiễu.
- **Local store:** InfluxDB chạy tại edge nếu cần query tại chỗ và lưu dữ liệu độc lập.
- **Forwarder/replicator:** chuyển dữ liệu tới regional hoặc central.
- **Central platform:** lưu trữ dài hạn, phân tích đa site, dashboard, alert và báo cáo.

Một số hệ thống chỉ cần Telegraf ghi thẳng lên cloud. Một số khác cần database cục bộ vì kết nối WAN không ổn định, ứng dụng tại nhà máy vẫn phải query khi mất mạng, hoặc chính sách dữ liệu yêu cầu lưu tại site.

### 2.2. Kiến trúc điển hình

~~~mermaid
flowchart LR
    A["Sensor / PLC / Host"] --> B["Telegraf tại edge"]
    B --> C["Lọc / chuẩn hóa / aggregate"]
    C --> D["InfluxDB cục bộ"]
    D --> E["Buffer / Replication agent"]
    E --> F["Regional relay"]
    F --> G["InfluxDB trung tâm"]
    G --> H["Dashboard / Alert / Analytics"]
~~~

Không phải sản phẩm nào cũng cần đủ các tầng. Với vài site và traffic thấp, edge có thể gửi trực tiếp tới central. Với hàng trăm site, regional relay giúp gom kết nối, giảm số luồng WAN và chia nhỏ phạm vi vận hành.

### 2.3. Phân biệt các cơ chế chuyển dữ liệu

| Cơ chế | Thành phần giữ dữ liệu chờ | Phạm vi | Đặc tính |
| --- | --- | --- | --- |
| Telegraf memory buffer | RAM của agent | Từng output | Retry khi lỗi; mất buffer khi process dừng hoặc buffer đầy |
| Telegraf disk buffer | WAL trên disk của agent | Từng output | Có thể phục hồi pending batch sau restart; cần giám sát dung lượng disk |
| Telegraf dual-write | Buffer độc lập của từng output | Nhiều đích | Cùng metric được gửi tới nhiều nơi; trạng thái từng đích có thể lệch |
| InfluxDB v2 replication stream | Queue của replication service | Bucket local tới bucket remote | Replicate write operations; queue có giới hạn |
| InfluxDB Enterprise v1 clustering | Shard replica và hinted handoff | Các data node trong cùng cluster | HA/scale-out trong cluster; không phải edge-to-cloud replication |
| InfluxDB 3 Enterprise EDR | WAL, snapshot, compacted files và state journal | Edge, regional, central | At-least-once, eventual consistency, có historic/gap fill |

Telegraf buffer là hàng đợi đầu ra của agent; nó không thay thế backup hoặc database replication. Replication stream v2 và EDR v3 đọc dữ liệu đã được InfluxDB nhận vào storage, có trạng thái và cơ chế phục hồi riêng.

## 3. Quyết định dữ liệu nào nên giữ tại edge

### 3.1. Phân loại theo mục đích

| Nhóm dữ liệu | Ví dụ | Chính sách thường dùng |
| --- | --- | --- |
| Raw high-resolution | Nhiệt độ mỗi giây, vibration waveform, power readings | Lưu cục bộ ngắn hạn; replicate chọn lọc hoặc theo thời gian |
| Operational metrics | CPU, memory, disk, process health | Giữ local để vận hành; replicate lên regional/central |
| Event/alarm | Machine state change, fault code, safety event | Ưu tiên độ tin cậy và thứ tự; không downsample tùy tiện |
| Aggregated metrics | Mean/min/max mỗi phút, số event mỗi giờ | Dùng cho dashboard dài hạn và giảm băng thông |
| Debug/diagnostic | Log chi tiết, trace, payload lớn | Có thể giữ local ngắn hạn hoặc gửi qua hệ thống chuyên dụng |

Đừng mặc định mọi raw data đều phải được gửi qua WAN. Có thể lưu raw tại edge, tạo bucket/table aggregate, rồi replicate dữ liệu đã downsample. Nhưng nếu cần forensic hoặc tính toán lại, phải xác định rõ raw data giữ bao lâu và cách truy cập khi cần.

### 3.2. Giữ nguyên ý nghĩa thời gian

Timestamp phải phản ánh thời điểm đo/event theo quy ước đã chọn. Đồng bộ clock ở gateway bằng NTP hoặc nguồn thời gian đáng tin cậy. Không thay timestamp thành thời điểm gửi lên central chỉ để dễ sắp xếp; hãy giữ event time và theo dõi ingest delay riêng nếu cần.

### 3.3. Thiết kế tag có kiểm soát

Dùng tag ổn định như site, plant, line, device_id, sensor_type, region. Tránh request_id, UUID ngẫu nhiên, URL có ID hoặc payload động làm tag. Cardinality cao làm tăng chi phí index/query ở TSM và làm schema phức tạp ở các engine khác.

Dùng tên tag/field thống nhất ở mọi edge. Nếu site A gửi device còn site B gửi sensor_id, dashboard trung tâm sẽ cần logic riêng và dễ sai khi tổng hợp.

### 3.4. Lọc và aggregate tại edge

Ví dụ:
- Loại metric debug không cần thiết.
- Chuẩn hóa tên tag và đơn vị đo.
- Aggregate vibration thành min/max/RMS theo chu kỳ nếu nghiệp vụ cho phép.
- Giữ alarm/event gốc ở độ phân giải cao.
- Tạo bucket/table riêng cho raw và downsampled để áp dụng retention và replication scope khác nhau.

Không aggregate trước khi xác định yêu cầu nghiệp vụ. Mean mỗi phút không thể thay thế maximum nếu cần phát hiện spike trong một giây.

## 4. Thu thập tại biên bằng Telegraf

### 4.1. Pipeline Telegraf

Telegraf là agent plugin-driven, có input, processor, aggregator và output:

1. Input plugin thu thập metric từ CPU, disk, service, database, MQTT, SNMP hoặc nguồn khác.
2. Processor chuẩn hóa, đổi tag, lọc hoặc biến đổi metric.
3. Aggregator tạo thống kê theo cửa sổ.
4. Output ghi metric tới InfluxDB hoặc message queue.

Mỗi output có buffer riêng. Telegraf gửi batch khi đủ metric_batch_size hoặc đến flush_interval. Khi output không thể kết nối, batch được giữ lại để retry. Nếu buffer đầy, metric cũ có thể bị loại để nhường chỗ cho dữ liệu mới. <https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/>

### 4.2. Cấu hình Telegraf ghi vào InfluxDB OSS 2.x tại edge

Ví dụ collector CPU và memory, ghi vào bucket cục bộ edge_raw:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 5000
  metric_buffer_limit = 100000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
  buffer_disk_sync = true

[global_tags]
  site = "plant-01"
  environment = "production"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v2]]
  alias = "edge-local"
  urls = ["http://127.0.0.1:8086"]
  token = "$EDGE_INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "edge_raw"
~~~

Lưu ý:
- buffer_strategy = disk dùng disk-backed buffer cho các output; thư mục phải có quyền ghi và đủ dung lượng.
- buffer_disk_sync = true ưu tiên độ bền dữ liệu hơn hiệu năng ghi. Tắt sync có thể làm mất phần buffer mới nhất khi mất điện.
- Disk buffer không phải một volume có quota tự động an toàn; giám sát filesystem và đặt giới hạn dung lượng ở tầng hệ điều hành.
- metric_buffer_limit và metric_batch_size phải được tune theo lưu lượng và output; tăng quá cao làm tăng RAM/độ trễ.
- Token nên lấy từ secret store hoặc biến môi trường được bảo vệ; không commit token thật vào file cấu hình.

### 4.3. Cấu hình Telegraf ghi trực tiếp vào InfluxDB 3 Core

Telegraf 1.38.0 trở lên có output plugin influxdb_v3 để dùng native write API của InfluxDB 3 Core:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3-edge:8181"]
  token = "$INFLUXDB3_TOKEN"
  database = "telemetry"
~~~

Nếu chưa thể nâng Telegraf lên 1.38, các phiên bản Telegraf cũ hơn từ 1.9.2 có thể dùng các output v1/v2 compatibility APIs của InfluxDB 3 Core theo tài liệu tương ứng. Chọn output plugin đúng với API và phiên bản đích. <https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/>

### 4.4. Telegraf dual-write tới local và central

Có thể cấu hình nhiều output để cùng nhận metric:

~~~toml
[[outputs.influxdb_v2]]
  alias = "local"
  urls = ["http://127.0.0.1:8086"]
  token = "$LOCAL_TOKEN"
  organization = "plant-ops"
  bucket = "edge_raw"

[[outputs.influxdb_v2]]
  alias = "central"
  urls = ["https://influx-central.example.net"]
  token = "$CENTRAL_TOKEN"
  organization = "global-ops"
  bucket = "plant_ingest"
~~~

Mỗi output nhận metric độc lập theo filter và có buffer riêng. Nếu central mất kết nối, local vẫn có thể ghi thành công; nếu local lỗi, output central vẫn có thể tiếp tục. Vì vậy hai nơi có thể tạm thời khác nhau. Dual-write không tự đồng bộ lịch sử khi một output bị thiếu dữ liệu lâu, và không replicate delete/restore giữa hai database. <https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/>

Dùng dual-write khi cần fan-out đơn giản và chấp nhận vận hành hai luồng độc lập. Nếu cần replay/backfill, theo dõi backlog theo bucket hoặc đảm bảo dữ liệu qua outage dài, chọn replication stream, EDR hoặc message broker có durability phù hợp.

## 5. Sizing buffer và băng thông

### 5.1. Dung lượng buffer cơ bản

Ước lượng dung lượng dữ liệu phải giữ trong một outage:

\[
BufferBytes = IngestBytesPerSecond \times OutageSeconds
\]

Thêm headroom cho burst, metadata, retry và sai số đo:

\[
ProvisionedBuffer \ge BufferBytes \times SafetyFactor
\]

Ví dụ:
- Edge ingest trung bình 250 KB/s.
- WAN có thể mất kết nối 6 giờ.
- Safety factor là 1,3.

\[
250 \times 21{,}600 = 5{,}400{,}000\ KB
\]

Tương đương khoảng 5,4 GB dữ liệu thô theo đơn vị decimal. Với hệ số 1,3, nên dự trù ít nhất khoảng 7,02 GB cho buffer, chưa tính log, hệ điều hành và phần dung lượng cần trống để thiết bị hoạt động.

Đo bằng byte thực tế sau serialization/compression nếu có; không lấy số point/s rồi giả định kích thước point cố định mà chưa benchmark.

### 5.2. Tính khả năng catch-up sau khi mạng trở lại

Giả sử:
- Nguồn tiếp tục ingest 250 KB/s.
- Link replication truyền được 600 KB/s.
- Backlog tích lũy là 5,4 GB.

Thông lượng ròng để xóa backlog:

\[
CatchupRate = LinkRate - CurrentIngestRate
\]

\[
600 - 250 = 350\ KB/s
\]

Thời gian drain xấp xỉ:

\[
DrainTime = \frac{5{,}400{,}000\ KB}{350\ KB/s}
\approx 15{,}429\ s \approx 4.29\ giờ
\]

Nếu link throughput không lớn hơn tốc độ ingest hiện tại, backlog sẽ không bao giờ giảm. Phải tăng băng thông, giảm lượng dữ liệu replicate, aggregate tại edge hoặc tạo cửa sổ catch-up có kiểm soát.

### 5.3. Phân biệt ba giới hạn dung lượng

- **Telegraf disk buffer:** pending metrics ở output agent; cần giám sát dung lượng filesystem. Disk strategy hiện hành không tự đặt quota cho buffer directory.
- **InfluxDB OSS v2 replication queue:** queue có maxQueueSizeBytes và maxAgeSeconds; đây là queue của replication service, không phải retention của bucket.
- **InfluxDB 3 Enterprise EDR:** dựa vào WAL retention, snapshot và compacted files; cần sizing WAL theo outage window và dung lượng object store.

Không cộng hoặc thay thế các giới hạn này cho nhau. Chúng nằm ở các tầng khác nhau và có hành vi khi đầy khác nhau.

## 6. InfluxDB 1.x: OSS và Enterprise

### 6.1. InfluxDB 1 OSS tại edge

InfluxDB 1 OSS có thể chạy tại edge để lưu local metrics và nhận write từ Telegraf bằng outputs.influxdb. OSS 1.x không cung cấp replication stream bucket-level tương đương EDR của InfluxDB OSS 2.x. Muốn chuyển dữ liệu sang central, thường dùng:
- Telegraf output gửi trực tiếp tới central.
- Message broker hoặc pipeline trung gian.
- Export/backup và quy trình import có kiểm soát.
- Ứng dụng đọc dữ liệu local rồi forward sang đích.

Ví dụ Telegraf output cho InfluxDB 1.x:

~~~toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "telemetry"
  retention_policy = "autogen"
  timeout = "5s"
~~~

Nếu muốn ghi local và central, có thể khai báo hai output instance với URL/database khác nhau. Mỗi output có buffer/retry riêng; đó là dual-write của agent, không phải replication stream do InfluxDB 1 OSS quản lý.

Nếu WAN gián đoạn, Telegraf có thể giữ pending batch trong buffer theo cấu hình; đây không phải database-level replication và không tự replay mọi lịch sử đã nằm trong local database.

### 6.2. InfluxDB Enterprise 1.x: cluster replication

InfluxDB Enterprise 1.x có cluster gồm:
- Meta nodes duy trì metadata và quorum qua Raft.
- Data nodes lưu shard và replicate shard theo replication factor.
- Hinted handoff giữ write tạm thời trên disk khi data node replica không khả dụng.
- Anti-entropy có thể kiểm tra/sửa một số trường hợp consistency theo cấu hình.

Replication factor là số bản sao shard trong cùng cluster. Nó tăng khả năng chịu lỗi và hỗ trợ phân phối query/write trong cluster; không có nghĩa một database edge ở site A tự động replicate sang cluster độc lập ở site B qua WAN. <https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/>

### 6.3. Hinted handoff và write consistency

Trong Enterprise 1.x, hinted handoff là durable disk-based queue cho các replica tạm thời không thể nhận write. Khi node trở lại, queue được drain và dữ liệu được gửi lại. Các mức consistency như any, one, quorum, all xác định điều kiện trả success cho write; một số trường hợp client nhận failure nhưng write vẫn có thể được persist sau khi hinted handoff drain.

Vì vậy:
- Replication factor và write consistency là hai cấu hình khác nhau.
- Hinted handoff không phải backup.
- Queue có giới hạn dung lượng và tuổi; phải theo dõi và sizing.
- Node phục hồi có thể nhận burst write khi drain backlog.
- Đây là cơ chế nội bộ cluster, không thay thế thiết kế edge-to-central.

### 6.4. Khi cần nhiều site độc lập trên InfluxDB 1.x

Nếu mỗi nhà máy chạy InfluxDB 1 OSS/Enterprise độc lập, hãy coi mỗi site là một producer. Có thể dùng Telegraf, Kapacitor/custom service hoặc message broker để chuyển dữ liệu tới central. Đặt quy tắc ownership, replay, duplicate handling, schema compatibility và retention riêng. Không cấu hình RF trong cluster rồi kỳ vọng nó hoạt động như geo-replication giữa các cluster.

## 7. InfluxDB OSS 2.x: Edge Data Replication bằng replication streams

### 7.1. Cách hoạt động

InfluxDB OSS 2.x có Edge Data Replication (EDR) thông qua remote connection và replication stream:
1. Edge OSS tạo remote connection chứa URL, organization và token có quyền write vào bucket đích.
2. Edge OSS tạo replication stream từ một local bucket tới remote bucket.
3. Khi local bucket nhận write, replication service chuyển write tới remote.
4. CLI/API cho phép xem queue size, max queue size và status code.

Đích có thể là InfluxDB Cloud powered by TSM, InfluxDB OSS hoặc InfluxDB Enterprise v1 theo tài liệu EDR v2. Không đồng nhất tính năng này với EDR 1.0.0 của InfluxDB 3 Enterprise. <https://docs.influxdata.com/influxdb/v2/write-data/replication/>

### 7.2. Tạo remote connection

Ví dụ chạy trên InfluxDB OSS 2.x ở edge:

~~~bash
influx remote create \
  --name factory-cloud \
  --remote-url https://us-west-2-1.aws.cloud2.influxdata.com \
  --remote-api-token "$REMOTE_WRITE_TOKEN" \
  --remote-org-id "$REMOTE_ORG_ID"
~~~

Remote token phải có quyền write vào bucket đích. Lưu token trong secret manager hoặc biến môi trường được bảo vệ; không lưu token thật trong shell history, script commit hoặc tài liệu vận hành.

Liệt kê remote:

~~~bash
influx remote list
~~~

### 7.3. Tạo replication stream

~~~bash
influx replication create \
  --name plant-01-to-central \
  --remote-id "$REMOTE_ID" \
  --local-bucket-id "$LOCAL_BUCKET_ID" \
  --remote-bucket plant-01-raw
~~~

Sau khi tạo, replication stream chuyển các write mới từ local bucket được chọn tới remote bucket. Xem trạng thái:

~~~bash
influx replication list
~~~

Có thể kiểm tra queue size, maximum queue size và latest status code. Ngoài ra, endpoint /metrics của InfluxDB OSS có replication service metrics, gồm tổng point đang queued và chi tiết lỗi write. <https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/>

### 7.4. Giới hạn quan trọng của EDR v2

Replication stream v2 chỉ replicate write operations:
- Write được replicate.
- Delete không được replicate.
- Restore không được replicate.
- Thay đổi metadata hoặc thao tác khác không tự động đồng bộ như một bản sao toàn bộ instance.

Nếu xóa một khoảng dữ liệu ở nguồn, đừng giả định remote bucket cũng bị xóa. Nếu restore bucket nguồn, đừng giả định remote được đưa về cùng trạng thái. Phải có quy trình đồng bộ/cleanup riêng nếu cần tính nhất quán giữa hai nơi.

### 7.5. Queue có giới hạn

Các tham số API replication stream gồm:
- maxAgeSeconds: tuổi tối đa của data trong queue; mặc định tài liệu là 604800 giây (7 ngày).
- maxQueueSizeBytes: kích thước queue tối đa; mặc định 67.108.860 bytes, xấp xỉ 64 MiB.
- dropNonRetryableData: điều khiển xử lý dữ liệu gặp lỗi không retry được.

Đây là giới hạn queue của replication stream, không phải thời gian retention của bucket. Với ingest cao, 64 MiB có thể chỉ đủ cho vài phút mất mạng. Hãy tính queue theo byte/giây và outage dự kiến, tăng giới hạn nếu sản phẩm/phiên bản cho phép và theo dõi queue thực tế.

Write request lớn được chia thành batch tối đa khoảng 500 kB, thường khoảng 250–500 dòng line protocol. Một request có thể có batch thành công và batch khác thất bại; kiểm tra trạng thái và số liệu thay vì chỉ xem HTTP request đầu tiên. <https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/>

### 7.6. Không có backfill tự động cho lịch sử trước khi tạo stream

Replication stream tập trung vào incoming writes của bucket. Nếu cần đưa lịch sử cũ đã có trong local bucket lên remote, thực hiện quy trình backfill riêng, ví dụ:
- Export/import theo time range.
- Dùng Flux task tạo bucket downsampled rồi replicate bucket đó.
- Dùng công cụ copy dữ liệu đã được kiểm chứng.

Nếu replicate dữ liệu đã downsample, hãy tạo bucket riêng và chỉ cấu hình stream cho bucket đã xử lý. Điều này giúp giảm WAN traffic nhưng phải giữ raw data local đủ lâu nếu cần backfill hoặc điều tra. <https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/>

### 7.7. Phạm vi dịch vụ Cloud

Tài liệu EDR v2 nằm trong phần InfluxDB Cloud powered by TSM. Cloud TSM có thể là đích nhận dữ liệu từ OSS, nhưng không cấu hình remote/replication stream từ phía Cloud TSM. Không suy rộng hướng dẫn này sang InfluxDB Cloud Serverless hoặc các dịch vụ InfluxDB 3; đó là các sản phẩm/storage engine khác nhau.

## 8. InfluxDB 3 Core: thu thập tại biên và giới hạn replication

### 8.1. Ghi dữ liệu bằng Telegraf

InfluxDB 3 Core hỗ trợ Telegraf. Với output plugin native influxdb_v3, dùng Telegraf 1.38 trở lên. Telegraf cũ hơn có thể dùng các compatibility API nếu phiên bản và cấu hình hỗ trợ. <https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/>

### 8.2. Không có EDR 3 Enterprise trong Core

EDR 1.0.0 là tính năng thương mại của InfluxDB 3 Enterprise, không khả dụng với InfluxDB 3 Core làm nguồn hoặc đích. Core cũng không phải đích được hỗ trợ của EDR 3 Enterprise. Vì vậy không sao chép cấu hình influxdb3-edr từ Enterprise rồi áp dụng lên Core.

Nếu triển khai Core tại edge, các lựa chọn gồm:
- Telegraf dual-write tới local và remote Core, chấp nhận hai output độc lập.
- Telegraf disk buffer để giữ pending output khi WAN mất kết nối.
- Message broker có persistent queue ở giữa nếu cần backlog dài, replay và kiểm soát consumer.
- Batch export/import hoặc pipeline riêng cho lịch sử.

Những cách này là kiến trúc ingest/forward bên ngoài Core; chúng không tạo ra native database replication giữa hai Core instance.

### 8.3. Kiểm tra trước khi chọn Core ở edge

- Thời gian WAN có thể mất kết nối dài nhất.
- Dung lượng local disk cho Telegraf buffer hoặc broker.
- Có cần query local trong khi mất mạng không.
- Có cần backfill toàn bộ lịch sử sau khi khôi phục không.
- Cách theo dõi queue, retry, dropped metrics và dữ liệu đến muộn.
- Cách xử lý delete, correction và replay.
- Dữ liệu nào được phép rời khỏi site.

Nếu yêu cầu là durable replication giữa các InfluxDB 3 instance qua kết nối chập chờn, hãy đánh giá InfluxDB 3 Enterprise EDR thay vì coi Core + Telegraf dual-write là cùng một tính năng.

## 9. InfluxDB 3 Enterprise: Edge Data Replication (EDR) 1.0.0

### 9.1. Sản phẩm và kiến trúc

EDR 1.0.0 là agent chạy riêng bên cạnh InfluxDB 3 Enterprise. Agent đọc object store của storage engine đã nâng cấp, sau đó đẩy dữ liệu tới EDR agent ở đích. InfluxDB server binary không bị thay đổi.

Điều kiện:
- InfluxDB 3 Enterprise chạy upgraded storage engine trên mọi node tham gia.
- Cluster mới từ 3.11+ dùng upgraded storage engine mặc định theo tài liệu hiện hành; cluster cũ cần làm theo upgrade guide.
- Cài influxdb3-edr binary trên node nguồn/đích.
- Có token store riêng cho auth token và write token.
- WAL retention đủ cho thời gian mất kết nối dự kiến.

EDR là tính năng thương mại của InfluxDB 3 Enterprise. Nó không có trong InfluxDB 3 Core và không dùng Parquet-based storage engine cũ. <https://docs.influxdata.com/influxdb3/enterprise/edr/> <https://docs.influxdata.com/influxdb3/enterprise/edr/reference/limitations/>

### 9.2. Đích được hỗ trợ

Theo tài liệu EDR 1.0.0 hiện hành:
- Nguồn luôn là InfluxDB 3 Enterprise.
- Đích có thể là InfluxDB 3 Enterprise.
- Đích có thể là InfluxDB 3 Cloud.
- Đích có thể là AWS Timestream for InfluxDB 3.

Các đích không được hỗ trợ gồm InfluxDB 3 Core, InfluxDB Cloud Serverless, InfluxDB Cloud Dedicated và InfluxDB Clustered. Không suy rộng từ tên InfluxDB 3 rằng mọi edition đều có thể tham gia EDR. <https://docs.influxdata.com/influxdb3/enterprise/edr/>

### 9.3. Delivery guarantee và topology

EDR cung cấp:
- At-least-once delivery.
- Eventual consistency ở đích.
- Thứ tự WAL-file được giữ theo từng ingest node; pipeline mặc định xử lý tuần tự.
- Source chủ động push tới destination.
- Wire format mặc định là line protocol qua HTTP; agent-to-agent có thể dùng PT binary nén zstd, tài liệu nêu nhỏ hơn khoảng 2,5 lần.
- Topology dạng cây: edge → regional relay → central hub.

EDR không phải synchronous replication, conflict resolution system, backup tool hoặc transformation layer. Nó chuyển dữ liệu trong phạm vi database/table đã cấu hình; dữ liệu tới đích có độ trễ và có thể lặp do at-least-once. <https://docs.influxdata.com/influxdb3/enterprise/edr/>

### 9.4. Topology edge → regional → central

~~~mermaid
flowchart TB
    E1["Enterprise Edge 01"] --> R["Enterprise Regional"]
    E2["Enterprise Edge 02"] --> R
    E3["Enterprise Edge 03"] --> R
    R --> C["Enterprise Central"]
    C --> A["Central Analytics"]
~~~

Một node có downstream là upstream/source; node có upstreams là downstream/sink; node có cả hai là regional relay. Mỗi hop có scope, credentials, schedule và health độc lập. Tài liệu khuyến nghị topology thực tế thường có 2–3 tầng dù mô hình không giới hạn chiều sâu về mặt kiến trúc.

### 9.5. Token store

Token được lưu thành file riêng trong token store; file YAML chỉ tham chiếu tên file, không chứa secret thô.

Ví dụ tạo token store:

~~~bash
mkdir -p /etc/edr/secrets

openssl rand -hex 32 > /etc/edr/secrets/edge-auth-token

cp /path/to/regional-write-token \
  /etc/edr/secrets/regional-write-token
~~~

auth_token giúp đích xác minh danh tính upstream. write_token được agent ở đích dùng để ghi dữ liệu vào InfluxDB cục bộ. Phân quyền write theo database/table và bảo vệ token store bằng file permission, secret manager hoặc cơ chế phù hợp với môi trường.

### 9.6. Cấu hình edge source

Ví dụ file /etc/edr/edge-config.yaml:

~~~yaml
name: "plant-01-edge"

downstream:
  name: "regional-01"
  address: "http://regional-edr.internal:9090"
  auth_token: "edge-auth-token"
  scope:
    type: databases
    names: [telemetry]
  historic_fill:
    mode: none
  comms:
    interval_secs: 10
    degraded_after: 3
    unhealthy_after: 6
  retry:
    initial_backoff_secs: 1
    max_backoff_secs: 30
    multiplier: 2
~~~

historic_fill là bắt buộc trong mỗi downstream entry. mode: none nghĩa là chỉ replicate dữ liệu mới sau khi agent khởi động, không backfill dữ liệu đã có trước đó. Các mode full hoặc since dùng khi cần lịch sử, nhưng yêu cầu workload thỏa điều kiện idempotent writes theo tài liệu cấu hình.

### 9.7. Cấu hình regional receiver

Ví dụ file /etc/edr/regional-config.yaml:

~~~yaml
name: "regional-01"

upstreams:
  - name: "plant-01-edge"
    auth_token: "edge-auth-token"
    write_token: "regional-write-token"

downstream:
  name: "central-01"
  address: "http://central-edr.internal:9090"
  auth_token: "regional-auth-token"
  scope:
    type: databases
    names: [telemetry]
  historic_fill:
    mode: none
  comms:
    interval_secs: 10
  retry:
    initial_backoff_secs: 1
    max_backoff_secs: 30
    multiplier: 2
~~~

Regional node cần thêm upstream entry và token để xác minh từng edge. Khi chuyển tiếp lên central, nó dùng một downstream entry riêng. Tên upstream trong cấu hình đích phải khớp name của source.

### 9.8. Chạy agent

Ví dụ chạy agent ở edge:

~~~bash
influxdb3-edr \
  --config /etc/edr/edge-config.yaml \
  --data-dir /var/lib/influxdb3 \
  --token-store /etc/edr/secrets \
  --listen 0.0.0.0:9090 \
  --state-location /var/lib/edr/state \
  --poll-interval-ms 1000
~~~

Ở destination, cần trỏ data-dir tới object store của instance InfluxDB đích và thiết lập write endpoint phù hợp, ví dụ:

~~~bash
EDR_WRITE_ENDPOINT="http://127.0.0.1:8181" \
influxdb3-edr \
  --config /etc/edr/regional-config.yaml \
  --data-dir /var/lib/influxdb3 \
  --token-store /etc/edr/secrets \
  --listen 0.0.0.0:9190 \
  --state-location /var/lib/edr/state
~~~

Mỗi agent phải có data-dir, listen và state-location riêng. Không dùng chung state location giữa các agent hoặc giữa hai instance khác nhau. Hãy theo đúng hướng dẫn cài đặt và service manager của bản EDR đang triển khai. <https://docs.influxdata.com/influxdb3/enterprise/edr/get-started/>

### 9.9. Historic fill: none, full và since

- none: chỉ replicate live writes sau khi agent khởi động.
- full: backfill toàn bộ dữ liệu lịch sử trong scope trước/đồng thời với live replication.
- since: backfill dữ liệu có data timestamp từ mốc được chọn.

Hai mốc thời gian trong EDR không giống nhau:
- **Data timestamp:** thời điểm sự kiện xảy ra; có thể ghi lùi hoặc ghi tương lai.
- **Ingest time:** thời điểm InfluxDB nhận write; tăng đơn điệu trong một node.

Historic fill dùng data timestamp làm filter, còn ranh giới live replication được xác định trong WAL-ID/ingest-time space. Vì vậy đừng dùng event time để suy đoán chính xác WAL cursor.

full và since yêu cầu idempotent_writes: true. Chỉ bật khi workload append-only: không có producer nào ghi lại cùng series key + timestamp với field values khác. Nếu workload có correction/upsert, giữ mặc định idempotent_writes: false, concurrent_sends: 1, historic_fill: none để giữ strict ordering. <https://docs.influxdata.com/influxdb3/enterprise/edr/reference/config-file/>

### 9.10. Overwrite, ordering và idempotency

InfluxDB giải quyết cùng point key theo last-write-wins khi write đến theo thứ tự. Nếu bật nhiều concurrent sends hoặc historic fill không phù hợp, một write cũ có thể tới sau write mới và ghi đè giá trị mới hơn. Điều này có thể làm count đúng nhưng giá trị đích sai.

Quy tắc:
- Có overwrite/correction: giữ concurrent_sends: 1 và không tự khai báo idempotent.
- Append-only: có thể xác nhận idempotent_writes: true, sau đó mới cân nhắc concurrent_sends > 1, historic fill hoặc priorities.
- Mỗi series (database, table, tag set) nên có đúng một upstream sở hữu khi nhiều nguồn cùng ghi vào downstream; ownership không được tự enforce ở mọi topology.
- Không dùng EDR làm conflict resolution giữa hai writer độc lập.

### 9.11. WAL retention và thời gian mất kết nối

EDR đọc WAL cho live replication. Nếu dữ liệu đã vượt WAL retention, agent dùng historic/gap fill từ compacted files. Đây vẫn là đường phục hồi, nhưng chậm hơn và có thể gửi nhiều byte hơn so với đọc WAL chính xác.

Tài liệu EDR 1.0.0 nêu mặc định wal-snapshots-to-keep là 5, tương ứng xấp xỉ 1–2 phút retention; điều này thường quá ngắn cho WAN edge. Cần sizing WAL retention lớn hơn outage dài nhất dự kiến cộng safety margin.

Bảng tham khảo theo snapshot interval khoảng 10–20 giây:

| wal-snapshots-to-keep | Retention xấp xỉ |
| ---: | --- |
| 5 (default) | 1–2 phút |
| 100 | 17–33 phút |
| 1.000 | 3–6 giờ |
| 10.000 | 28–56 giờ |
| 100.000 | 12–23 ngày |

Ví dụ nguồn ingest 1 MB/s cần khoảng 86 GB WAL cho 24 giờ retention. Đây là phép sizing gần đúng; cần đo workload, object store, snapshot interval và các node thực tế. <https://docs.influxdata.com/influxdb3/enterprise/edr/size-wal-retention/>

Không giảm WAL retention chỉ vì thấy backlog đang nhỏ. Chọn retention dựa trên outage dài nhất, thời gian phát hiện, thời gian sửa mạng, thời gian khởi động lại agent và margin vận hành.

## 10. Theo dõi replication và phát hiện backlog

### 10.1. Telegraf

Theo dõi:
- Agent heartbeat.
- Output buffer occupancy và disk usage.
- Write errors, retry, flush duration.
- Dropped metrics.
- Khoảng cách giữa event time và ingest time.

Khi Telegraf dùng disk buffer, theo dõi thư mục buffer và filesystem free space. Disk-backed buffer có thể tồn tại qua restart, nhưng nếu filesystem đầy thì agent và cả hệ điều hành có thể bị ảnh hưởng.

### 10.2. InfluxDB OSS 2.x replication stream

Theo dõi:
- influx replication list.
- Queue size và max queue size.
- Latest status code.
- /metrics của InfluxDB OSS.
- Lỗi /api/v2/write, số request và số point đang queued.

Nếu queue tăng liên tục, link throughput thấp hơn ingest hoặc remote write đang lỗi. Nếu queue chạm max size/age, đánh giá giới hạn queue và chính sách drop/retry của stream; đừng mặc định backlog được giữ vô hạn.

### 10.3. InfluxDB 3 Enterprise EDR

Mỗi agent có embedded UI tại /ui trên observability listener (mặc định loopback 127.0.0.1:9091). Các endpoint quan trọng:

| Endpoint | Mục đích |
| --- | --- |
| GET /metrics | Prometheus metrics |
| GET /edr/v1/metrics_json | Queue, lag, retry, gap và cursor |
| GET /edr/v1/status | Trạng thái channel/connection |
| GET /edr/v1/node_info | Node identity và health |
| GET /edr/v1/events | SSE state changes |
| GET /health | Liveness |

Một số chỉ số đáng chú ý:
- pending_bytes: dữ liệu đang chờ gửi.
- in_flight_sends: batch đang truyền.
- priority_queue_depth: độ sâu queue theo tier.
- consecutive_send_failures: lỗi liên tiếp.
- gaps_pending: khoảng dữ liệu cần gap fill.
- historic_fill_active: trạng thái backfill.
- cursor_wal_id: cursor WAL.
- edr_owed_work: lượng việc còn nợ ở destination; bằng 0 tại thời điểm quan sát nghĩa là không còn work pending lúc đó, nhưng write mới có thể tạo backlog ngay sau đó.

Nếu có schema conflict hoặc authentication failure, EDR có thể halt replication thay vì bỏ qua batch lỗi và tiếp tục gửi dữ liệu sau nó. Điều này giữ downstream stale-but-consistent thay vì live nhưng thiếu dữ liệu âm thầm. Sửa schema/token để agent tự tiếp tục; không cố bật chế độ skip lỗi kéo dài. <https://docs.influxdata.com/influxdb3/enterprise/edr/monitor/>

## 11. Bảo mật và kết nối mạng

### 11.1. Token và quyền

- Dùng token riêng cho từng edge hoặc từng upstream.
- Chỉ cấp quyền write vào database/bucket đích cần thiết.
- Token xác thực agent-to-agent khác với token của ứng dụng query InfluxDB.
- Lưu token trong secret store/token store, không commit vào Git.
- Có quy trình rotation và thu hồi token khi thiết bị bị mất hoặc thay thế.

### 11.2. TLS và firewall

- Dùng HTTPS/TLS trên đường truyền qua mạng công cộng hoặc mạng không tin cậy.
- Kiểm tra CA/certificate và hostname; không tắt verify TLS như một giải pháp lâu dài.
- Chỉ mở port replication giữa các node cần giao tiếp.
- EDR có listener replication và observability listener riêng; observability mặc định bind loopback, chỉ expose ra ngoài khi có kiểm soát.
- Giới hạn truy cập UI/metrics bằng network policy, firewall hoặc reverse proxy.

### 11.3. Lưu dữ liệu nhạy cảm

Không phải mọi metric đều vô hại. Tag có thể chứa hostname, IP, tenant hoặc thông tin vị trí. Xác định dữ liệu nào được phép rời khỏi site và chọn replication scope theo allowlist. Với InfluxDB 3 EDR, scope.type: databases hoặc scope.type: tables có thể giới hạn dữ liệu; nếu yêu cầu compliance, dùng allowlist fail-closed thay vì replicate toàn instance rồi loại trừ vài database.

## 12. Lựa chọn kiến trúc theo phiên bản

| Sản phẩm | Thu thập tại edge | Replication/forwarding phù hợp | Điều không được giả định |
| --- | --- | --- | --- |
| InfluxDB 1 OSS | Telegraf outputs.influxdb; local DB | Telegraf, broker hoặc pipeline bên ngoài | Không có native EDR bucket-level |
| InfluxDB 1 Enterprise | Telegraf tới cluster | RF + Hinted Handoff trong cùng cluster; external pipeline giữa site | RF không phải geo-replication |
| InfluxDB OSS 2.x | Telegraf tới local bucket | influx remote + influx replication tới OSS/Cloud TSM/Enterprise v1 | Chỉ replicate writes; queue hữu hạn; không sync delete/restore |
| InfluxDB 3 Core | Telegraf outputs.influxdb_v3 (>=1.38) | Dual-write, disk buffer, broker hoặc custom pipeline | Core không phải EDR source/destination |
| InfluxDB 3 Enterprise | Telegraf tới local Enterprise | EDR 1.0.0 sidecar, tree topology | Cần upgraded storage engine; không phải backup/synchronous replication |

### 12.1. Chọn nhanh theo yêu cầu

- Cần collector nhẹ, chỉ gửi metric lên một đích: Telegraf output.
- Cần tiếp tục thu thập trong outage ngắn: Telegraf memory/disk buffer, sizing theo thời gian outage.
- Cần local query và replicate bucket writes từ OSS 2.x: InfluxDB OSS 2 EDR.
- Cần HA/scale-out trong một cluster InfluxDB 1 Enterprise: RF và hinted handoff.
- Cần edge-to-regional-to-central bền vững trên InfluxDB 3 Enterprise qua WAN chập chờn: EDR 1.0.0.
- Cần InfluxDB 3 Core tại edge: thiết kế Telegraf/broker/dual-write; không dùng EDR Enterprise.
- Cần đồng bộ delete, schema change hoặc correction giữa các hệ độc lập: thiết kế quy trình riêng; đừng coi write replication là đồng bộ toàn bộ lifecycle.

## 13. Rollout và cutover an toàn

### 13.1. Chuẩn bị

1. Chốt product/edition/version và storage engine ở mọi node.
2. Chọn nguồn dữ liệu và replication scope.
3. Xác định RPO, outage window, maximum backlog và retention.
4. Chuẩn hóa measurement/table, tag, field và timestamp.
5. Tạo token và network policy.
6. Sizing disk buffer, replication queue hoặc WAL retention.
7. Tạo dashboard theo dõi lag, queue, error và drop.
8. Xác định cách backfill dữ liệu đã có trước khi stream bắt đầu.

### 13.2. Chạy thử một site

- Bắt đầu với một edge không quan trọng.
- Ghi một metric có tag site/device rõ.
- Ngắt mạng có kiểm soát trong thời gian ngắn.
- Tiếp tục ghi ở edge.
- Khôi phục mạng và theo dõi backlog drain.
- So sánh số point, time range và aggregate giữa edge và central.
- Kiểm tra duplicate, ordering và dữ liệu đến muộn.
- Xác minh alert khi queue tăng hoặc replication halt.

### 13.3. Mở rộng fleet

Sau pilot:
- Chia nhóm rollout theo region hoặc site.
- Giới hạn số agent/stream mới trong mỗi đợt.
- Kiểm tra WAN bandwidth và central write capacity.
- Dùng regional relay khi số kết nối trực tiếp quá lớn.
- Dùng configuration management để phân phối Telegraf/EDR config có version.
- Giữ khả năng rollback cấu hình mà không xóa state hoặc buffer còn pending.

Không nâng cấp hàng loạt edge agent cùng lúc nếu không biết tải catch-up sẽ dồn vào central như thế nào.

## 14. Bài lab: thu thập tại edge và replicate bằng InfluxDB OSS 2.x

### 14.1. Mục tiêu

Mô phỏng một site có:
- Telegraf thu thập CPU và memory.
- InfluxDB OSS 2.x local nhận metric vào bucket edge_raw.
- Replication stream chuyển write tới bucket plant_01 ở remote.
- WAN gián đoạn ngắn rồi phục hồi.
- Kiểm tra queue và dữ liệu tại đích.

### 14.2. Tạo bucket local và remote

Tạo bucket edge_raw trên OSS 2.x local và bucket plant_01 trên remote. Ghi lại:
- Local organization ID.
- Local bucket ID.
- Remote organization ID.
- Remote bucket name hoặc ID.
- Token local để quản trị replication.
- Remote token có quyền write vào bucket đích.

### 14.3. Cấu hình Telegraf

Dùng ví dụ ở mục 4.2, thay site bằng site lab. Xác nhận Telegraf ghi được local trước khi tạo replication. Query một khoảng 5 phút để thấy metric.

### 14.4. Tạo remote và stream

~~~bash
influx remote create \
  --name lab-central \
  --remote-url "$REMOTE_URL" \
  --remote-api-token "$REMOTE_WRITE_TOKEN" \
  --remote-org-id "$REMOTE_ORG_ID"

influx remote list

influx replication create \
  --name lab-edge-to-central \
  --remote-id "$REMOTE_ID" \
  --local-bucket-id "$LOCAL_BUCKET_ID" \
  --remote-bucket plant_01

influx replication list
~~~

Đợi status hợp lệ và queue giảm. Query remote bucket để xác nhận dữ liệu.

### 14.5. Mô phỏng outage

1. Chặn outbound connection từ edge tới remote trong thời gian ngắn.
2. Tiếp tục cho Telegraf ghi vào local bucket.
3. Quan sát replication queue tăng.
4. Mở lại kết nối.
5. Quan sát queue drain và status code.
6. So sánh count theo time range giữa local và remote.
7. Kiểm tra /metrics và ghi lại thời gian catch-up.

Không kéo dài outage vượt queue capacity của lab nếu chưa sizing. Lab này không chứng minh queue vô hạn hoặc đảm bảo replicate delete/restore.

### 14.6. Tiêu chí nghiệm thu

- [ ] Telegraf ghi local thành công.
- [ ] Remote connection dùng token có quyền write.
- [ ] Replication stream trỏ đúng local bucket và remote bucket.
- [ ] Queue tăng khi WAN mất.
- [ ] Queue giảm sau khi WAN phục hồi.
- [ ] Dữ liệu mới xuất hiện tại remote.
- [ ] Count/time range/measurement/tag khớp theo phạm vi thử.
- [ ] Không có write error kéo dài hoặc queue drop không được giải thích.

## 15. Bài lab: EDR 1.0.0 trên InfluxDB 3 Enterprise

### 15.1. Mục tiêu

Dùng hai instance InfluxDB 3 Enterprise trên upgraded storage engine:
- Instance A là edge/source.
- Instance B là regional/destination.
- Mỗi instance có data directory và port riêng.
- Mỗi bên chạy một influxdb3-edr agent với state location riêng.

### 15.2. Cấu hình live-only

Tạo token store theo mục 9.5. Cấu hình source với historic_fill.mode: none, destination với upstream entry có auth token và write token. Chạy agent và ghi một point vào source. Query destination để xác nhận point xuất hiện.

### 15.3. Kiểm tra outage recovery

1. Dừng agent ở destination.
2. Tiếp tục ghi point vào source.
3. Khởi động lại agent destination.
4. Theo dõi pending_bytes, edr_owed_work, health và lag.
5. Chờ backlog drain.
6. Query destination và so sánh với source.

EDR cung cấp at-least-once delivery; hãy kiểm tra dữ liệu theo series key/timestamp và field values, không chỉ dựa vào số row tổng.

### 15.4. Backfill

Nếu cần dữ liệu lịch sử, thử historic_fill: full trong lab append-only và chỉ sau khi xác nhận không có writer nào sửa lại point cũ. Đặt idempotent_writes: true theo đúng cam kết workload. Không bật concurrent sends/priority cho workload có overwrite chưa được chứng minh an toàn.

## 16. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Telegraf mất metric khi restart | Buffer chỉ ở memory | Dùng disk strategy và giám sát buffer directory |
| Disk edge đầy | Disk buffer không có quota nội tại | Sizing buffer, đặt filesystem quota/alert và chính sách drop |
| Local có data, central không có | Output/remote/stream sai hoặc token thiếu quyền | Kiểm tra từng output, remote connection và status |
| Dual-write lệch giữa hai nơi | Hai output có buffer và retry độc lập | So sánh theo cutoff, kiểm tra từng đích và có backfill |
| OSS 2 queue tăng liên tục | Link throughput thấp hơn ingest hoặc remote lỗi | Kiểm tra queue, network, remote status và tăng capacity |
| OSS 2 dữ liệu xóa vẫn còn ở remote | Delete không được replicate | Có quy trình delete/cleanup riêng |
| OSS 2 thiếu lịch sử cũ | Stream chỉ chuyển incoming writes | Chạy backfill/export-import riêng |
| OSS 1 OSS không có EDR command | Tính năng không thuộc OSS 1 | Dùng Telegraf/broker hoặc đánh giá phiên bản sản phẩm hỗ trợ |
| Enterprise 1 hinted handoff tăng | Data node replica không khả dụng | Khôi phục node, kiểm tra queue age/size và headroom drain |
| EDR 3 agent không khởi động | Engine cũ, thiếu historic_fill, sai token store | Kiểm tra upgraded storage engine, config schema và token files |
| EDR 3 không gửi dữ liệu cũ | historic_fill.mode: none | Cấu hình backfill phù hợp workload và idempotency |
| EDR 3 replication halt | Schema conflict, auth failure hoặc batch bị từ chối | Sửa schema/token/compatibility; không bỏ qua batch lỗi |
| EDR 3 backlog không giảm | WAL/history fill chậm, link không đủ băng thông | Tăng throughput, kiểm tra priority, WAL retention và backlog |
| EDR 3 overwrite sai giá trị | Bật concurrency/historic fill cho workload có sửa point | Trở lại strict order; xác minh idempotency |
| Query remote có dữ liệu nhưng thiếu tag/field | Schema không đồng nhất hoặc filter scope | So sánh schema, replication scope và sample points |
| Core không nhận cấu hình EDR | Core không hỗ trợ EDR source/destination | Dùng Telegraf/broker/dual-write hoặc Enterprise EDR |

## 17. Checklist triển khai production

### Product và topology

- [ ] Xác định chính xác InfluxDB version, edition và storage engine.
- [ ] Phân biệt InfluxDB 2 EDR với InfluxDB 3 Enterprise EDR.
- [ ] Không dùng InfluxDB 3 Core làm EDR source/destination.
- [ ] Xác định local, regional và central roles.
- [ ] Có ownership rõ cho mỗi series/database/table.

### Collection và data model

- [ ] Telegraf input/output được kiểm tra theo phiên bản.
- [ ] Timestamp và clock synchronization được xác minh.
- [ ] Tag/field/schema đồng nhất giữa các site.
- [ ] Raw, aggregate và event được phân loại.
- [ ] Không loại dữ liệu cần thiết cho forensic hoặc compliance.

### Buffer và capacity

- [ ] Tính ingest bytes/s và outage window.
- [ ] Dự trù buffer với safety factor.
- [ ] Disk buffer có cảnh báo free space và quota.
- [ ] Replication queue v2 có max age/max size phù hợp.
- [ ] EDR v3 WAL retention vượt outage dài nhất cộng margin.
- [ ] Link capacity lớn hơn ingest rate để backlog có thể drain.
- [ ] Central có đủ write capacity trong catch-up burst.

### Reliability và recovery

- [ ] Có quy trình backfill lịch sử.
- [ ] Hiểu write-only behavior của EDR v2.
- [ ] Hiểu at-least-once và ordering của EDR v3.
- [ ] Idempotent writes chỉ bật khi workload append-only.
- [ ] Có test mất mạng, restart agent và phục hồi backlog.
- [ ] Có test schema conflict, auth failure và endpoint outage.
- [ ] Không nhầm replication với backup.

### Security và operations

- [ ] Token riêng theo site/upstream/destination.
- [ ] Secret được bảo vệ và có quy trình rotation.
- [ ] TLS và firewall chỉ mở các port cần thiết.
- [ ] EDR observability listener được bảo vệ.
- [ ] Có dashboard lag, queue, retry, dropped metrics và halt state.
- [ ] Có runbook xử lý backlog, queue full, schema mismatch và credential expiry.
- [ ] Có kế hoạch rollout/rollback và version pinning.

## 18. Bài tập tự kiểm tra

### Bài 1 — Telegraf buffer

Telegraf disk buffer và InfluxDB replication khác nhau ở đâu?

**Đáp án:** Telegraf disk buffer giữ metric chưa ghi thành công ở output agent; InfluxDB replication chuyển write từ bucket/database đã nhận vào storage sang đích theo tính năng sản phẩm.

### Bài 2 — Dual-write

Vì sao hai output Telegraf có thể lệch dữ liệu trong lúc WAN mất?

**Đáp án:** Mỗi output có buffer/retry riêng. Output local có thể thành công trong khi output remote đang queue hoặc lỗi.

### Bài 3 — InfluxDB 1 Enterprise

Replication factor của Enterprise 1.x có phải geo-replication giữa hai cluster độc lập không?

**Đáp án:** Không. RF nhân bản shard giữa data nodes trong cùng cluster; hinted handoff xử lý node outage trong cluster.

### Bài 4 — InfluxDB 2 EDR

Replication stream v2 có replicate delete operation không?

**Đáp án:** Không. Chỉ write operations được replicate; delete và restore không được đồng bộ tự động.

### Bài 5 — Queue age

maxAgeSeconds mặc định 604800 giây tương đương bao lâu?

**Đáp án:** 7 ngày. Đây là giới hạn tuổi queue, không phải retention bucket.

### Bài 6 — InfluxDB 3 Core

InfluxDB 3 Core có thể là nguồn hoặc đích của EDR 1.0.0 không?

**Đáp án:** Không. EDR 1.0.0 yêu cầu nguồn InfluxDB 3 Enterprise và Core không nằm trong danh sách đích được hỗ trợ.

### Bài 7 — Telegraf v3 output

Phiên bản Telegraf tối thiểu để dùng outputs.influxdb_v3 theo tài liệu Core là bao nhiêu?

**Đáp án:** Telegraf 1.38 trở lên.

### Bài 8 — EDR delivery

EDR 3 Enterprise cung cấp at-most-once hay at-least-once?

**Đáp án:** At-least-once. Vì vậy cần hiểu khả năng gửi lại và giữ ordering phù hợp workload.

### Bài 9 — Historic fill

Vì sao historic_fill: full cần idempotent_writes: true?

**Đáp án:** Backfill có thể gửi lại point và chồng lấn với live replication. Cần đảm bảo cùng series key/timestamp không bị ghi với field values khác làm thay đổi kết quả khi thứ tự đến khác nhau.

### Bài 10 — WAL retention

Nếu edge ingest 1 MB/s và cần giữ WAL khoảng 24 giờ, dung lượng tham khảo là bao nhiêu?

**Đáp án:** Khoảng 86 GB, trước safety margin và overhead.

### Bài 11 — Catch-up

Link truyền 500 KB/s trong khi source tiếp tục ingest 500 KB/s. Backlog có giảm không?

**Đáp án:** Không. Throughput ròng bằng 0; link phải lớn hơn tốc độ ingest hoặc cần giảm lượng dữ liệu.

### Bài 12 — EDR halt

EDR 3 halt do schema conflict có nên bỏ qua batch lỗi để gửi các batch tiếp theo không?

**Đáp án:** Không. Sửa schema ở downstream để agent tiếp tục theo thứ tự; bỏ qua batch có thể làm downstream thiếu dữ liệu nhưng vẫn có vẻ đang chạy.

## 19. Ghi nhớ

- Edge collection là thu thập gần nguồn; replication là chuyển dữ liệu giữa các storage instance; Telegraf buffer là hàng đợi output.
- Telegraf disk buffer có thể phục hồi pending metrics sau restart, nhưng phải theo dõi disk và không được coi là backup.
- Telegraf dual-write có buffer độc lập theo output; hai đích có thể tạm thời khác nhau.
- InfluxDB 1 Enterprise RF/hinted handoff phục vụ cluster replication, không phải edge-to-cloud replication.
- InfluxDB OSS 2.x có replication streams theo bucket, chỉ replicate writes và queue có giới hạn.
- InfluxDB 3 Core hỗ trợ Telegraf native output từ Telegraf 1.38, nhưng không tham gia EDR 3 Enterprise.
- InfluxDB 3 Enterprise EDR là sidecar agent, at-least-once, eventual consistency và hỗ trợ topology edge-regional-central.
- EDR 3 cần upgraded storage engine, WAL retention phù hợp và đúng loại sản phẩm ở source/destination.
- Historic fill, concurrent sends và priorities chỉ bật khi workload đáp ứng idempotent write assumptions.
- Replication không thay thế backup, không tự xử lý conflict, delete hoặc transformation.
- Luôn sizing queue/WAL theo outage window và link throughput, sau đó diễn tập outage/catch-up trước production.

## Tài liệu tham khảo chính thức

1. [Telegraf — The data pipeline, buffering and delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/)
2. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/)
3. [Telegraf — Agent settings, buffer strategy and disk buffer](https://docs.influxdata.com/telegraf/v1/configuration/agent/)
4. [InfluxDB 3 Core — Use Telegraf to write data; influxdb_v3 requires Telegraf 1.38+](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/)
5. [InfluxDB OSS v2 — Edge Data Replication](https://docs.influxdata.com/influxdb/v2/write-data/replication/)
6. [InfluxDB Cloud TSM — Replicate data from InfluxDB OSS; CLI/API and queue limits](https://docs.influxdata.com/influxdb/cloud/write-data/replication/replicate-data/)
7. [InfluxDB Enterprise v1 — Clustering, replication factor, consistency and hinted handoff](https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/)
8. [InfluxDB 3 Enterprise — Edge Data Replication overview and supported products](https://docs.influxdata.com/influxdb3/enterprise/edr/)
9. [InfluxDB 3 Enterprise — Get started with EDR](https://docs.influxdata.com/influxdb3/enterprise/edr/get-started/)
10. [InfluxDB 3 Enterprise — Replicate to InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/edr/replicate/to-enterprise/)
11. [InfluxDB 3 Enterprise — EDR architecture](https://docs.influxdata.com/influxdb3/enterprise/edr/reference/architecture/)
12. [InfluxDB 3 Enterprise — EDR configuration file reference and idempotency requirements](https://docs.influxdata.com/influxdb3/enterprise/edr/reference/config-file/)
13. [InfluxDB 3 Enterprise — Size WAL retention](https://docs.influxdata.com/influxdb3/enterprise/edr/size-wal-retention/)
14. [InfluxDB 3 Enterprise — Monitor EDR and diagnose halted replication](https://docs.influxdata.com/influxdb3/enterprise/edr/monitor/)
15. [InfluxDB 3 Enterprise — EDR limitations](https://docs.influxdata.com/influxdb3/enterprise/edr/reference/limitations/)

*Các tên sản phẩm và khả năng replication trong bài được gắn với tài liệu sản phẩm/phiên bản tương ứng tại thời điểm biên soạn. EDR v2 (InfluxDB OSS 2.x replication streams) và EDR 1.0.0 của InfluxDB 3 Enterprise là hai cơ chế khác nhau. Giới hạn queue, WAL retention, supported destinations và yêu cầu storage engine có thể thay đổi theo release; luôn kiểm tra release notes và tài liệu đúng phiên bản đang triển khai. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
