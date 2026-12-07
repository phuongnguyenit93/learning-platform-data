# Tối ưu kích thước lô, nén và số kết nối ghi

> **Chương:** Tối ưu hiệu năng  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Tối ưu đường ghi time-series bằng cách chọn batch size và flush interval, nén payload, giới hạn số request/kết nối đồng thời và cân bằng tải phía server. Bài phân biệt InfluxDB 1.x/2.x dùng TSM với InfluxDB 3 Core/Enterprise, đồng thời dùng Telegraf làm ví dụ triển khai.

## 1. Vì sao batch, compression và connection concurrency phải được tune cùng nhau?

Đường ghi time-series có thể bị giới hạn ở nhiều nơi: producer tạo điểm, serialize line protocol, mạng, HTTP connection, parser, WAL, cache/buffer, disk hoặc object storage. Tăng batch size có thể giảm số HTTP request nhưng làm tăng bộ nhớ và thời gian chờ flush. Bật gzip giảm byte truyền qua mạng nhưng dùng CPU để nén/giải nén. Tăng số request đồng thời có thể tận dụng CPU/IO tốt hơn, nhưng cũng có thể làm server quá tải hoặc tăng contention.

Ba núm điều chỉnh có quan hệ với nhau:

- **Batch size:** số line protocol lines/points trong một request.
- **Compression:** số byte truyền qua mạng sau khi nén payload.
- **Write concurrency:** số request ghi đang được gửi/đang xử lý cùng lúc; connection pool là tài nguyên hỗ trợ giữ kết nối để tái sử dụng.

Mục tiêu không phải đẩy cả ba giá trị lên tối đa. Cần tìm điểm cân bằng đạt throughput mục tiêu, latency chấp nhận được, bộ nhớ có giới hạn và không làm mất dữ liệu.

### 1.1. Mô hình đường ghi

~~~text
Input / Application / Telegraf
          |
          v
  Collect + Serialize
          |
          v
    Bounded Buffer
          |
          v
     Batch Builder
          |
          v
   Gzip / HTTP Client
     |  |  |  |
     +--+--+--+---- Concurrent write requests
          |
          v
      InfluxDB API
          |
          v
   Parse -> WAL/Cache -> Storage
~~~

Nếu producer tạo dữ liệu nhanh hơn tốc độ server có thể ghi bền vững, buffer sẽ tăng. Tăng batch/concurrency chỉ trì hoãn điểm nghẽn nếu disk, WAL hoặc object store vẫn không theo kịp.

## 2. Các ngưỡng batch theo thế hệ InfluxDB

Tài liệu InfluxData đưa ra các mức khởi đầu khác nhau theo phiên bản:

| Phiên bản/engine | Batch khuyến nghị trong tài liệu | Cách áp dụng |
| --- | --- | --- |
| InfluxDB 1.x OSS (TSM) | 5.000–10.000 points mỗi batch | Bắt đầu ở khoảng 5.000, tăng/giảm theo payload và workload |
| InfluxDB 2.x OSS/Cloud TSM | 5.000 line protocol lines | Bắt đầu ở 5.000 lines/request |
| InfluxDB 3 Core | 10.000 lines hoặc 10 MB, ngưỡng nào tới trước | Giới hạn đồng thời theo cả số dòng và byte |
| InfluxDB 3 Enterprise | 10.000 lines hoặc 10 MB, ngưỡng nào tới trước | Cùng nguyên tắc, benchmark trên edition/engine thực tế |

Đây là điểm bắt đầu, không phải giới hạn bắt buộc hay lời hứa hiệu năng. Một batch 5.000 dòng nhỏ có thể chỉ vài trăm KB; batch 5.000 dòng chứa field string lớn có thể nặng hàng chục MB. Đối với InfluxDB 3, ngưỡng 10 MB giúp tránh batch quá lớn dù số dòng chưa chạm 10.000.

## 3. Hiểu batch size, flush interval và request size

### 3.1. Batch size là số điểm, không phải số series

Batch là nhiều dòng line protocol được gửi trong cùng request, mỗi dòng đại diện một point. Các dòng có thể thuộc nhiều measurement/table, series, tag set và timestamp khác nhau. Không cần gom tất cả vào cùng measurement mới được batch.

Ví dụ:

~~~text
cpu,host=server-01,region=west usage=0.72 1735689600000000000
cpu,host=server-02,region=west usage=0.64 1735689600000000000
memory,host=server-01,region=west used_percent=71.2 1735689600000000000
temperature,site=plant-a,device=pump-07 value=38.4 1735689600000000000
~~~

Bốn dòng trên là một batch có bốn points, dù có ba measurement và nhiều tag set.

### 3.2. Batch nhỏ và batch lớn

| Batch nhỏ | Batch lớn |
| --- | --- |
| Latency chờ gom thấp | Ít request hơn cho cùng số points |
| Tốn nhiều HTTP/header/connection overhead hơn | Hiệu quả network và parser tốt hơn tới một mức |
| Hữu ích khi dữ liệu thưa hoặc yêu cầu phản hồi nhanh | Hữu ích khi ingest liên tục, throughput cao |
| Ít bộ nhớ cho mỗi request | Tốn bộ nhớ phía producer, proxy và server |
| Có thể làm CPU/network overhead tăng | Có thể tăng tail latency và dễ vượt request-size limit |

Nếu dữ liệu đến không đều, chỉ đặt batch size lớn có thể làm điểm cũ chờ lâu. Kết hợp flush interval để giới hạn thời gian chờ tối đa.

### 3.3. Flush interval

Flush interval là khoảng thời gian tối đa giữa các lần gửi batch khi batch chưa đầy. Request thường được gửi khi đạt batch size hoặc tới flush interval, điều kiện nào đến trước.

- Flush interval ngắn: giảm thời gian chờ nhưng tạo nhiều batch nhỏ hơn.
- Flush interval dài: tăng cơ hội gom batch lớn nhưng tăng ingest latency và lượng dữ liệu nằm trong buffer.
- Nếu flush interval lớn hơn nhiều so với SLA hiển thị dashboard, người dùng có thể thấy dữ liệu chậm dù server ghi nhanh.

### 3.4. Tính thời gian lấp đầy batch

Nếu producer tạo đều R points/giây và batch size là B, thời gian gom đầy batch xấp xỉ:

\[
T_{fill} = \frac{B}{R}
\]

Ví dụ 2.000 points/giây và batch size 5.000 thì mất khoảng 2,5 giây để đầy batch. Nếu flush interval là 1 giây, mỗi request thường chỉ chứa khoảng 2.000 points, không phải 5.000. Tính toán này giúp tránh đặt batch size lớn nhưng flush quá ngắn khiến batch hiếm khi đầy.

### 3.5. Giới hạn theo byte

Đặt thêm giới hạn payload byte để tránh một batch có ít dòng nhưng mỗi dòng quá lớn. Có thể ước tính:

\[
Payload_{raw} \approx \sum_{i=1}^{N} bytes(line_i) + (N-1)
\]

Phần N-1 là ký tự newline phân tách các dòng. Kích thước gzip thường nhỏ hơn payload raw, nhưng giới hạn request ở reverse proxy/load balancer có thể áp dụng cho compressed hoặc uncompressed body tùy vị trí giải nén.

## 4. Compression: phân biệt nén truyền tải và nén lưu trữ

Hai cơ chế compression thường bị nhầm:

1. **Nén truyền tải (wire compression):** client nén HTTP request body, thường bằng gzip; server giải nén trước khi parse line protocol.
2. **Nén lưu trữ (storage compression):** storage engine mã hóa/compact dữ liệu thành định dạng lưu trữ riêng. Đây là công việc nội bộ của InfluxDB, không được bật/tắt bằng header gzip của HTTP request.

Gzip giảm băng thông và số byte truyền. Nó không thay thế compression của TSM, Parquet hoặc storage engine InfluxDB 3.

### 4.1. Gzip có lợi khi nào?

Gzip thường hữu ích khi:

- Payload line protocol có nhiều tag key, field key và chuỗi lặp lại.
- Mạng giữa Telegraf/client và server là bottleneck.
- Nhiều agent cùng truyền dữ liệu qua đường WAN hoặc link có băng thông hạn chế.
- CPU phía client/server còn dư so với network.

Gzip có thể không có lợi khi payload nhỏ, CPU client yếu, dữ liệu gần như ngẫu nhiên hoặc server đã bị CPU-bound. Khi đó thời gian nén/giải nén có thể lớn hơn phần thời gian mạng tiết kiệm được.

Tài liệu InfluxData ghi nhận benchmark có thể đạt mức tăng tốc tới 5 lần khi nén trong một số workload. Đây là kết quả benchmark cụ thể, không phải hệ số đảm bảo cho mọi hệ thống.

### 4.2. Header HTTP phải khớp với payload

Nếu gửi body đã gzip, đặt:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
~~~

Nếu body chưa nén, dùng Content-Encoding: identity hoặc bỏ header theo API/client. Gửi body gzip mà thiếu header sẽ khiến server parse bytes nén như line protocol; khai báo gzip cho body chưa nén cũng gây lỗi.

### 4.3. Nén payload bằng curl

Ví dụ cho InfluxDB 2.x /api/v2/write:

~~~bash
cat batch.lp | gzip > batch.lp.gz

curl --request POST \
  "https://influx.example.internal/api/v2/write?org=operations&bucket=telemetry&precision=ms" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Content-Encoding: gzip" \
  --data-binary @batch.lp.gz
~~~

Ví dụ InfluxDB 3 Core /api/v3/write_lp:

~~~bash
gzip -c batch.lp > batch.lp.gz

curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=millisecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Content-Encoding: gzip" \
  --data-binary @batch.lp.gz
~~~

Đường dẫn và tên precision khác nhau giữa các endpoint. InfluxDB 3 có /api/v3/write_lp, /api/v2/write và /write tương thích v2/v1; khi dùng API tương thích, kiểm tra tham số bucket/db và precision của endpoint đó. Với workload mới trên InfluxDB 3, tài liệu khuyến nghị dùng /api/v3/write_lp.

### 4.4. Gzip trong Telegraf

Telegraf outputs.influxdb_v2 có tùy chọn content_encoding; cấu hình gzip để nén request. Tài liệu Telegraf hiện hành cho biết output plugin v2 dùng HTTP và có thể cấu hình gzip.

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telemetry"
  content_encoding = "gzip"
~~~

Telegraf outputs.influxdb_v3 được giới thiệu từ Telegraf 1.38.0 cho InfluxDB 3 Core/Enterprise và mặc định cấu hình content_encoding = "gzip" trong plugin reference hiện hành:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telemetry"
  content_encoding = "gzip"
~~~

Kiểm tra version Telegraf và plugin reference đúng bản cài trước khi sao chép option. Không giả định Telegraf cũ có outputs.influxdb_v3.

## 5. Nén lưu trữ trong TSM và InfluxDB 3

### 5.1. InfluxDB 1.x/2.x TSM

InfluxDB 1.x và 2.x OSS/Cloud TSM dùng WAL, cache và TSM files. TSM files lưu series data theo định dạng columnar và nén các block timestamp/value. Storage engine chọn encoder theo kiểu và hình dạng dữ liệu:

- Timestamp dùng delta encoding, scaling và run-length/Simple8b khi phù hợp.
- Float dùng biến thể Gorilla XOR encoding.
- Integer dùng ZigZag/Simple8b hoặc run-length khi giá trị lặp.
- Boolean có thể bit-pack.
- String dùng Snappy block compression.

Compaction sắp xếp và gộp dữ liệu để tạo các TSM files tối ưu hơn cho đọc và compression. Người vận hành không tự đặt gzip cho TSM; cần tạo workload có timestamp đều, kiểu dữ liệu ổn định và ít giá trị ngẫu nhiên hơn để engine tận dụng encoding.

### 5.2. InfluxDB 3 Core

InfluxDB 3 Core sử dụng Parquet storage engine. WAL nhận write trước; dữ liệu được queryable theo durability model của Core rồi được persist thành Parquet files trong object storage/local object store theo lịch engine. Gzip của HTTP chỉ nén request trên đường truyền; nó không chọn codec Parquet hay thay đổi quy trình persistence.

### 5.3. InfluxDB 3 Enterprise và storage engine

InfluxDB 3 Enterprise hỗ trợ storage engine nâng cấp ngoài Parquet engine. Tài liệu storage engine hiện hành mô tả định dạng .pt với compression theo kiểu dữ liệu, như delta-delta/RLE cho timestamp, Gorilla cho float và dictionary encoding cho string cardinality thấp. Engine và version quyết định cách lưu; không lấy thông số nội bộ này áp dụng cho Core.

### 5.4. Precision ảnh hưởng compression

Nếu sensor đo mỗi giây nhưng client gửi timestamp nanosecond, độ chính xác thừa không tạo thêm thông tin. Với TSM, timestamp delta có thể lớn hơn và khó tận dụng encoding hơn. Dùng precision thô nhất vẫn bảo toàn thời điểm nghiệp vụ, ví dụ s hoặc ms, thay vì luôn mặc định ns.

Trên InfluxDB 3 Core/Enterprise, timestamp lưu nội bộ ở nanosecond; API vẫn nhận precision phù hợp để chuyển đổi. InfluxDB 3 Core có auto-detect precision theo magnitude ở một số write API, nhưng production nên truyền precision rõ ràng nếu dữ liệu nguồn có thể mơ hồ.

## 6. Số kết nối ghi và request đồng thời

### 6.1. Phân biệt connection pool và concurrency

- **Connection pool:** giữ các kết nối keep-alive rảnh để tái sử dụng, giảm TCP/TLS handshake.
- **Concurrent writes:** số request ghi đang được gửi song song.
- **Agent count:** số process/Telegraf instances độc lập đang ghi.
- **Server IO threads:** số thread server dùng để nhận HTTP request/parse line protocol trong InfluxDB 3 Enterprise.

Tăng max_idle_conn chỉ tăng số kết nối nhàn rỗi được giữ lại; nó không tự động làm client gửi nhiều request đồng thời. Tương tự, thêm URL trong Telegraf output không có nghĩa mọi URL nhận cùng một batch song song; plugin có thể chọn một URL cho mỗi flush interval và failover theo cấu hình.

### 6.2. Tăng concurrency có lợi khi nào?

Tăng request đồng thời có thể cải thiện throughput khi:

- Client chỉ gửi một request trong khi server còn CPU/IO.
- Một request batch đang chờ network round-trip dài.
- Có nhiều Telegraf agents/producer độc lập và server có đủ IO threads.
- Disk/WAL/object store còn khả năng hấp thụ thêm writes.

Tăng concurrency có thể làm hiệu năng xấu đi khi:

- Server CPU hoặc IO đã bão hòa.
- Batch đã đủ lớn để saturate throughput.
- Nhiều request cùng cập nhật các series/partition gây contention.
- Memory buffer, WAL queue hoặc network queue tăng nhanh hơn tốc độ flush.
- Retry đồng loạt tạo retry storm sau outage.

Bắt đầu với số request đồng thời nhỏ, đo throughput và p95/p99 latency, sau đó tăng từng nấc. Dừng tăng khi throughput không tăng nhưng latency, queue depth hoặc error rate tăng.

### 6.3. Thứ tự ghi có thể thay đổi

Khi nhiều request được gửi song song, thứ tự các batch hoàn tất có thể khác thứ tự producer tạo ra. Telegraf outputs.influxdb_v2 có concurrent_writes, mặc định 1 (gửi tuần tự). Tài liệu plugin cảnh báo khi đặt từ 2 trở lên, thứ tự gửi metric không còn được đảm bảo.

Nếu ứng dụng cần thứ tự nghiệp vụ, không dựa vào thứ tự HTTP request. Gắn timestamp nguồn chính xác, sequence number/version ở dữ liệu nếu cần đối soát và thiết kế consumer theo semantics phù hợp.

## 7. Cấu hình Telegraf: batch, buffer và concurrency

### 7.1. Batch/flush/buffer ở cấp agent

Telegraf dùng metric_batch_size và flush_interval để quyết định số metrics mỗi output gửi và thời điểm flush. Mỗi output plugin có buffer riêng; metric_buffer_limit giới hạn số metrics đợi ghi thành công cho output đó.

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  flush_jitter = "1s"
  metric_batch_size = 5000
  metric_buffer_limit = 20000
~~~

metric_buffer_limit nên là bội số của batch size và đủ để hấp thụ outage ngắn theo tốc độ ingest. Không tăng buffer vô hạn: buffer memory lớn có thể gây áp lực RAM. Tài liệu Telegraf hiện hành có buffer_strategy = "memory" mặc định; khi buffer đầy, metrics cũ nhất bị drop. buffer_strategy = "disk" lưu buffer từng output vào WAL trên disk để chịu restart/outage lâu hơn, nhưng cần giám sát dung lượng thư mục buffer.

### 7.2. Cấu hình Telegraf cho InfluxDB 2.x

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telemetry"
  content_encoding = "gzip"
  timeout = "10s"
  concurrent_writes = 1
~~~

Giữ concurrent_writes = 1 làm baseline nếu thứ tự gửi quan trọng hoặc chưa có benchmark. Chỉ tăng lên 2, 4... khi server có dư tài nguyên và đo được throughput tăng. Khi tăng, kiểm tra ordering assumptions, idempotency và retry.

### 7.3. Cấu hình Telegraf cho InfluxDB 3.x

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3.internal:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telemetry"
  content_encoding = "gzip"
  timeout = "10s"
  max_idle_conn = 16
  max_idle_conn_per_host = 8
~~~

Các tùy chọn max_idle_conn và max_idle_conn_per_host quản lý idle HTTP keep-alive connections; không được diễn giải là số write request đồng thời. Plugin v3 reference hiện hành không phơi bày concurrent_writes giống plugin v2. Muốn tăng throughput, benchmark số Telegraf agents/output workers và server IO thread allocation; không thêm option không được plugin hỗ trợ.

### 7.4. Nhiều URL không phải fan-out

Telegraf output plugin có thể nhận nhiều URL cho cluster. Tài liệu plugin v2/v3 ghi mỗi interval chỉ chọn một URL để ghi; nếu endpoint lỗi, plugin thử endpoint khác. Không cấu hình danh sách URL rồi giả định mỗi URL nhận một phần batch. Với cluster, dùng endpoint/load balancer được khuyến nghị hoặc cơ chế routing đúng topology.

## 8. Số IO threads phía InfluxDB 3 Enterprise

InfluxDB 3 Enterprise dùng IO runtime để phục vụ HTTP request, parse line protocol và file operations. Số IO threads ảnh hưởng khả năng xử lý nhiều writer cùng lúc; DataFusion threads xử lý query và một số công việc snapshot/compaction tùy storage engine.

### 8.1. Khác biệt Parquet engine và upgraded storage engine

Từ InfluxDB 3.11, upgraded storage engine là mặc định cho cluster mới. Tài liệu Enterprise hiện hành lưu ý:

- Cluster Parquet engine (khởi tạo trên 3.10 trở về trước và chưa chạy storage engine upgrade): default IO thread thường là 2 trên node có hơn 3 cores; nhiều concurrent writers có thể bị nghẽn ở đây.
- Cluster dùng upgraded storage engine: IO và DataFusion runtimes mặc định theo số licensed cores; nếu cấu hình thread count cao hơn license, server cap và cảnh báo lúc startup. Tài liệu khuyên để hai tham số mặc định, không giữ lại cấu hình thấp cũ từ Parquet engine.
- At-home license có giới hạn 1 IO thread và 1 DataFusion thread.

### 8.2. Ví dụ cho cluster Parquet engine

Ví dụ node 32 cores dành nhiều tài nguyên cho ingest:

~~~bash
influxdb3 --num-io-threads=12 serve \
  --num-datafusion-threads=20 \
  --node-id=node0 \
  --cluster-id=cluster0 \
  --object-store=file \
  --data-dir=~/.influxdb3
~~~

Đây là ví dụ cho Parquet-engine cluster; không sao chép cấu hình này vào cluster đã nâng cấp engine hoặc cluster mới 3.11+ nếu không có số liệu chứng minh cần override. Với upgraded engine, xóa cấu hình thread cũ và để server tự phân bổ theo licensed cores.

### 8.3. WAL flush interval

--wal-flush-interval kiểm soát chu kỳ flush buffer vào WAL file. Mặc định hiện hành là 1 giây; tài liệu khuyến nghị 100 ms cho local disk trong bối cảnh cần điều chỉnh latency. Interval ngắn giảm thời gian chờ xác nhận WAL nhưng tăng tần suất I/O và có thể tạo nhiều file nhỏ; interval dài gom được nhiều dữ liệu hơn nhưng tăng latency.

Chỉ thay đổi sau khi đo write latency, WAL file count, disk IOPS và durability requirements. Không hạ interval để che một client gửi batch quá nhỏ.

### 8.4. WAL buffer limit và HTTP 429

Trên InfluxDB 3 Enterprise 3.12+, --wal-max-buffered-writes được enforce. Khi số write requests đang chờ WAL flush chạm giới hạn, server trả HTTP 429 với thông báo buffer đầy cho tới khi flush giải phóng chỗ. Đây là backpressure; client nên retry có backoff và jitter, không tăng concurrency liên tục.

## 9. Cấu hình và khác biệt InfluxDB 1.x/2.x

### 9.1. InfluxDB 1.x

InfluxDB 1.x /write nhận nhiều dòng line protocol phân tách bằng newline. Tài liệu API khuyến nghị batch 5.000–10.000 points và dùng precision thô nhất có thể. Telegraf outputs.influxdb hỗ trợ content_encoding = "gzip"; mặc định identity ở cấu hình plugin phổ biến.

### 9.2. InfluxDB 2.x

InfluxDB 2.x /api/v2/write nhận nhiều dòng line protocol trong một HTTP POST. Tài liệu tối ưu ghi khuyến nghị 5.000 lines mỗi batch, sort tag key theo thứ tự từ điển, chọn timestamp precision thô nhất và gzip request body.

Telegraf outputs.influxdb_v2 dùng gzip khi cấu hình content_encoding = "gzip"; plugin có concurrent_writes với mặc định tuần tự là 1. Các phiên bản client/Telegraf khác nhau có thể có default khác; xác minh plugin reference của bản cài.

### 9.3. InfluxDB 3 Core và Enterprise

InfluxDB 3 hỗ trợ nhiều write endpoints:

| Endpoint | Tương thích | Database parameter | Precision |
| --- | --- | --- | --- |
| /api/v3/write_lp | V3 API | db | second, millisecond, microsecond, nanosecond, auto |
| /api/v2/write | V2 API | bucket (tên database) | s, ms, us, ns |
| /write | V1 API | db | s, ms, u, ns và các đơn vị v1 hỗ trợ |

Với workload mới, dùng /api/v3/write_lp và client library phù hợp. Endpoint tương thích hữu ích cho migration; không giả định mọi option của v1/v2 đều có semantics giống trên v3.

## 10. Chuẩn hóa payload để giảm byte và tăng tốc

### 10.1. Sort tag keys trong TSM

InfluxDB 1.x/2.x TSM khuyến nghị sắp xếp tag keys theo thứ tự từ điển trước khi serialize line protocol. Các client chính thức thường thực hiện phần tối ưu này. Nếu tự tạo line protocol, kiểm tra serializer có sort tag keys không.

Với InfluxDB 3 Core/Enterprise, cần phân biệt quy tắc trên với thứ tự cột vật lý: lần ghi đầu tiên vào một table quyết định column order. Tài liệu InfluxDB 3 khuyến nghị đặt các tag được dùng thường xuyên trong WHERE/join lên trước theo query priority; thứ tự này không thể đổi sau khi table đã được tạo. Vì vậy, hãy thiết kế tag order trước lần ingest đầu tiên của table.

### 10.2. Chọn timestamp precision phù hợp

Chọn precision thô nhất vẫn giữ được thời điểm sự kiện:

| Tần suất/độ chính xác nguồn | Precision thường cân nhắc |
| --- | --- |
| Sample theo giây | s |
| Sample theo mili giây | ms |
| Đo theo microsecond | us |
| Nguồn thực sự cần nanosecond | ns |

Không chuyển millisecond sang nanosecond chỉ để có số lớn hơn. Gửi precision sai làm điểm dữ liệu lệch thời gian; điều đó vừa ảnh hưởng compression vừa khiến query time range sai.

### 10.3. Giữ kiểu field ổn định

Field type conflict có thể làm batch bị từ chối hoặc partial write. Chuẩn hóa type trước khi gửi: counter integer không lúc là float, lúc là string; boolean không lúc là string. Dữ liệu được serialize gọn và ổn định giúp giảm lỗi retry và giảm chi phí xử lý.

### 10.4. Loại dữ liệu không cần thiết trước khi ghi

Không gửi field/tag không có giá trị phân tích. Telegraf processors/filters có thể bỏ metric, tag hoặc field không cần thiết. Điều này giảm payload, batch size theo byte, số series và storage footprint. Tránh tạo tag có cardinality rất cao chỉ vì muốn nhúng event ID duy nhất.

## 11. Backpressure, retry và độ bền dữ liệu

### 11.1. Buffer của Telegraf

Mỗi output có buffer riêng. Khi write thất bại, batch được giữ lại và retry ở flush tiếp theo. Nếu buffer đầy:

- buffer_strategy = memory mặc định: Telegraf drop metrics cũ nhất để nhận metrics mới; dữ liệu trong RAM mất khi process dừng.
- buffer_strategy = disk: output buffer được ghi vào WAL trên disk; Telegraf đọc lại sau restart và gửi dữ liệu tồn đọng trước dữ liệu mới. Cần giám sát dung lượng thư mục vì disk buffer có thể tăng đến khi đầy filesystem.

Không dùng batch size lớn thay cho buffer bền vững. Batch quyết định kích thước request; buffer quyết định lượng dữ liệu có thể chờ khi destination lỗi.

### 11.2. Retry 429 và 5xx

InfluxDB 3 Enterprise có thể trả 429 khi WAL buffer đầy; proxy cũng có thể trả 429/503 khi giới hạn request. Client cần retry có exponential backoff và jitter, tôn trọng Retry-After nếu endpoint cung cấp. Không retry 401/403 hoặc lỗi schema/line protocol theo vòng lặp vô hạn.

### 11.3. Không dùng no_sync như núm throughput mặc định

InfluxDB 3 /api/v3/write_lp có no_sync để server trả response trước khi WAL persistence được đồng bộ hoàn tất. Telegraf v3 plugin có sync = false tương ứng. Cách này giảm perceived latency nhưng làm yếu durability guarantee và có thể che một số lỗi write. Chỉ cân nhắc khi nguồn có thể replay và yêu cầu latency quan trọng hơn bảo đảm dữ liệu; không dùng cho telemetry không thể tái tạo hoặc dữ liệu tài chính/điều khiển quan trọng.

## 12. Đo lường trước khi tuning

Thiết lập baseline trước khi đổi cấu hình. Tối thiểu ghi lại:

| Nhóm | Chỉ số |
| --- | --- |
| Producer | Points/s, bytes/s, batch lines, raw/compressed bytes |
| Client | Request/s, concurrent writes, connection reuse, retry, timeout |
| Latency | p50/p95/p99 write latency, thời gian chờ batch |
| Server | CPU từng core, memory, HTTP request latency, write errors |
| Storage | WAL flush latency, disk IOPS/await, WAL/file count, object-store latency |
| Delivery | Telegraf buffer depth, dropped metrics, disk buffer size |

Không chỉ nhìn tổng CPU. InfluxDB 3 Enterprise có thể dùng ít IO threads trong khi các core còn lại nhàn rỗi; hoặc disk/object store đã nghẽn dù CPU còn thấp.

## 13. Quy trình benchmark có kiểm soát

### 13.1. Chuẩn bị workload đại diện

Tạo bộ line protocol có:

- Số measurement/table và tag cardinality giống thực tế.
- Field types, string length và timestamp distribution tương đương production.
- Tốc độ points/s và số producer gần với giờ cao điểm.
- Cùng phiên bản InfluxDB, Telegraf/client, disk/object store và network.

### 13.2. Ma trận thử nghiệm

Thử từng nhóm cấu hình, giữ các yếu tố khác cố định:

| Lượt | Batch size | Flush interval | Gzip | Concurrent writes |
| --- | ---: | ---: | --- | ---: |
| A — Baseline | 1.000 | 1s | Off | 1 |
| B — Batch | 5.000 | 1s | Off | 1 |
| C — Gzip | 5.000 | 1s | On | 1 |
| D — Concurrency | 5.000 | 1s | On | 2 |
| E — Concurrency | 5.000 | 1s | On | 4 |
| F — Byte bound | 10.000 hoặc 10 MB | 1–2s | On | Giữ mức tốt nhất |

Các mức trên là ví dụ cho benchmark, không phải cấu hình khuyến nghị cho mọi server. Với InfluxDB 3, thử cả giới hạn 10.000 lines/10 MB; với TSM 2.x, bắt đầu ở 5.000 lines.

### 13.3. Cách đọc kết quả

- Throughput tăng, latency ổn định, CPU/network còn headroom: cấu hình có thể hữu ích.
- Throughput đứng yên, latency tăng: đã chạm bottleneck; không tăng concurrency thêm.
- Gzip giảm bytes mạnh nhưng CPU tăng cao: cân nhắc batch nhỏ hơn, compression ở producer mạnh hơn hoặc bỏ gzip trên mạng LAN đủ nhanh.
- Batch lớn tăng throughput nhưng p99 tăng: giảm batch size hoặc flush interval để đáp ứng SLA.
- Telegraf buffer tăng liên tục: tốc độ output thấp hơn tốc độ input; phải xử lý bottleneck hoặc giảm ingest rate.

### 13.4. Một biến mỗi lần

Đổi batch size, compression và concurrency cùng lúc sẽ khó biết yếu tố nào tạo cải thiện. Mỗi lượt chỉ thay một biến, chạy đủ lâu để vượt qua warm-up/compaction và lặp lại ít nhất vài lần. Ghi lại config, seed data và kết quả để có thể tái lập.

## 14. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| CPU client cao sau khi bật gzip | Nén payload tốn CPU | So sánh CPU/bytes saved, thử batch nhỏ hơn hoặc identity |
| Server CPU cao nhưng network thấp | Gzip decode/parse hoặc nhiều request nhỏ | Kiểm tra batch size, parser/IO thread |
| HTTP 413 | Request body vượt giới hạn proxy/server | Giới hạn theo byte, giảm batch size, kiểm tra proxy body limit |
| HTTP 429 ở InfluxDB 3 Enterprise | WAL buffer đầy hoặc server đang backpressure | Giảm concurrency, retry backoff, kiểm tra flush/WAL |
| Write timeout khi tăng concurrency | Server/network/storage quá tải hoặc timeout thấp | Đo p95/p99, CPU/IO, WAL và tăng từng nấc |
| Nhiều request nhưng points/s thấp | Batch quá nhỏ hoặc producer serialize chậm | Tăng batch hợp lý, profile serializer |
| Telegraf buffer tăng và drop | Destination không theo kịp | Giảm input rate, tăng throughput có kiểm soát, disk buffer |
| Dữ liệu tới không đúng thứ tự | Concurrent writes hoàn tất khác thứ tự | Giữ timestamp nguồn, không phụ thuộc request ordering |
| Gzip request bị parse lỗi | Thiếu/sai Content-Encoding | Đối chiếu header và body thực tế |
| Disk/object store chậm | WAL/compaction/persistence bottleneck | Đo IOPS/latency và storage throughput |

## 15. Bài lab: tối ưu pipeline ghi telemetry

Lab dùng InfluxDB và Telegraf trong môi trường thử nghiệm; không thay đổi batch/concurrency trực tiếp trên production.

### Bước 1 — Chuẩn bị dữ liệu

Tạo file telemetry.lp gồm tối thiểu 50.000 dòng line protocol với nhiều host/site/device và field types thực tế. Ghi rõ số dòng, số byte raw và phân bố kích thước dòng.

### Bước 2 — Baseline

Gửi bằng một request hoặc Telegraf với batch size 1.000, flush interval 1 giây, gzip off và concurrency 1. Ghi points/s, request/s, p95/p99 latency, CPU, network bytes và errors.

### Bước 3 — Tăng batch

Đổi batch size lên 5.000, giữ các tham số khác. Với InfluxDB 3, thử thêm ngưỡng 10.000 lines hoặc 10 MB. So sánh throughput và latency.

### Bước 4 — Bật gzip

Bật Content-Encoding: gzip hoặc content_encoding = gzip. Ghi raw/compressed bytes, CPU client/server và write latency. Xác nhận server nhận đủ số points.

### Bước 5 — Tăng concurrency

Với Telegraf outputs.influxdb_v2, thử concurrent_writes 2 rồi 4. Kiểm tra thứ tự metrics và lỗi. Nếu dùng plugin v3, điều chỉnh worker/agent hoặc HTTP connection pool theo option được hỗ trợ; không thêm concurrent_writes nếu plugin version không có option này.

### Bước 6 — Thử tải nhiều producer

Chạy 2, 4 và 8 Telegraf agents với batch đã chọn. Theo dõi server IO threads, CPU per-core, WAL flush, disk/object-store latency và buffer.

### Bước 7 — Kiểm tra backpressure

Giới hạn server hoặc ngắt mạng trong lab để tạo write failure. Quan sát Telegraf memory/disk buffer, retry và drop behavior. Phục hồi server rồi xác nhận backlog được gửi hết.

### Bước 8 — Báo cáo

Lập bảng so sánh mỗi lượt: batch lines/bytes, flush interval, gzip, concurrency, points/s, p95/p99, CPU, bytes/s, retry, drops và kết luận cấu hình phù hợp.

## 16. Checklist triển khai production

- [ ] Xác định đúng thế hệ/edition: InfluxDB 1.x/2.x TSM hay InfluxDB 3 Core/Enterprise.
- [ ] Dùng batch lines phù hợp version; có giới hạn payload byte.
- [ ] Flush interval đáp ứng latency SLA và không tạo quá nhiều batch nhỏ.
- [ ] Gzip được bật khi tiết kiệm network lớn hơn chi phí CPU.
- [ ] Content-Encoding khớp với body thực tế.
- [ ] Chọn timestamp precision thô nhất vẫn đúng nghiệp vụ.
- [ ] Với TSM, serializer sort tag keys; field types ổn định.
- [ ] Connection pool không bị nhầm với concurrent request count.
- [ ] Telegraf v2 concurrent_writes chỉ tăng sau benchmark và hiểu ordering caveat.
- [ ] Telegraf v3 chỉ dùng option được plugin version hỗ trợ; max_idle_conn là idle pool.
- [ ] Nhiều URL được hiểu là chọn/failover theo interval, không mặc định fan-out.
- [ ] Server IO thread tuning phù hợp storage engine/version/license.
- [ ] Không áp dụng ví dụ Parquet-engine thread flags vào upgraded storage engine 3.11+ nếu không cần.
- [ ] Có backoff/jitter khi gặp 429/5xx; không tạo retry storm.
- [ ] Buffer có giới hạn và chính sách memory/disk rõ ràng.
- [ ] Theo dõi points/s, request/s, p95/p99, CPU, IO, WAL, network và dropped metrics.
- [ ] Benchmark dùng workload đại diện, đổi một biến mỗi lượt và lưu kết quả.
- [ ] Có kế hoạch rollback cấu hình khi throughput/latency xấu đi.

## 17. Tài liệu chính thức để kiểm chứng

1. [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/): batch 5.000–10.000 points, line protocol và timestamp precision.
2. [InfluxDB OSS 1.x — Write data guide](https://docs.influxdata.com/influxdb/v1/guides/write_data/): nhiều points mỗi request và gzip compression.
3. [InfluxDB OSS 1.x — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, TSM, encoders, compression và compaction.
4. [InfluxDB OSS 2.x — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/): batch 5.000 lines, sort tags, precision và gzip.
5. [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): WAL, cache, TSM và TSI.
6. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): batch 10.000 lines/10 MB, gzip và precision.
7. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/): v1/v2/v3 endpoints, precision và gzip header.
8. [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/): Parquet storage engine.
9. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): IO/DataFusion threads, WAL flush và phân bổ tài nguyên.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): IO threads, WAL buffer, flush interval và giới hạn resource.
11. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): upgraded engine, .pt format và type-specific compression.
12. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/): gzip, concurrent_writes và HTTP/2 settings.
13. [Telegraf — InfluxDB v3 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/): gzip, idle connection pool, timeout và sync.
14. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): metric_batch_size, flush_interval, metric_buffer_limit và delivery.
15. [Telegraf — Data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): batching, retry, memory/disk buffer strategy.

**Ghi nhớ:** Batch giảm overhead mỗi request; gzip giảm byte truyền nhưng dùng CPU; concurrency tăng khả năng tận dụng IO nhưng có thể làm tăng latency, queue và đảo thứ tự hoàn tất. InfluxDB 1.x/2.x TSM thường bắt đầu với khoảng 5.000 lines; InfluxDB 3 khuyến nghị 10.000 lines hoặc 10 MB. Đo batch, compression và concurrency trên đúng engine/version với dữ liệu thực tế trước khi triển khai.
