# Kiểm thử tải ghi, truy vấn đồng thời và giới hạn tài nguyên

> **Chương:** Kiểm thử hệ thống  
> **Học phần:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế và chạy benchmark có kiểm soát cho InfluxDB: đo thông lượng ghi, độ trễ truy vấn khi nhiều client hoạt động đồng thời, khả năng chịu tải hỗn hợp và cách hệ thống phản ứng khi chạm giới hạn CPU, RAM, I/O, kết nối hoặc concurrency. Bài phân biệt InfluxDB 1.x/2.x dùng TSM với InfluxDB 3 Core/Enterprise.

## 1. Mục tiêu và ranh giới của bài kiểm thử

Kiểm thử tải trả lời các câu hỏi vận hành cụ thể:

- Hệ thống nhận được bao nhiêu point mỗi giây trong một khoảng thời gian ổn định?
- Khi tăng số writer, throughput còn tăng hay đã bão hòa?
- Query dashboard có giữ được latency mục tiêu khi ingest đang chạy không?
- Bao nhiêu query đồng thời có thể chạy trước khi queue, timeout hoặc lỗi xuất hiện?
- CPU, RAM, disk, network và object storage trở thành nút thắt ở mức tải nào?
- Khi giới hạn tài nguyên thấp hơn năng lực máy, InfluxDB queue, backpressure hay từ chối request ra sao?
- Sau burst, compaction/WAL backlog có trở về baseline trong thời gian chấp nhận được không?

Một benchmark tốt mô phỏng workload thực tế và có thể lặp lại. Kết quả chỉ có ý nghĩa khi ghi rõ version, edition, storage engine, cấu hình, phần cứng, dataset, client concurrency và thời gian chạy.

Không dùng một con số points/second đơn lẻ để kết luận hệ thống đủ nhanh. Throughput cao nhưng p99 latency, error rate hoặc backlog tăng liên tục vẫn có thể là dấu hiệu hệ thống không đáp ứng SLA. Một máy có throughput thấp hơn nhưng latency ổn định, còn headroom và phục hồi nhanh có thể phù hợp workload production hơn.

## 2. Chỉ số cần đo

### 2.1. Chỉ số phía ghi

| Chỉ số | Cách hiểu | Ý nghĩa |
| --- | --- | --- |
| Accepted points/s | Số point hợp lệ được server xác nhận / thời gian thực | Thông lượng ghi thực tế |
| Bytes/s | Số byte line protocol gửi hoặc được chấp nhận / giây | Băng thông và chi phí payload |
| Write latency p50/p95/p99 | Phân vị thời gian từ lúc client gửi đến lúc nhận response | Độ trễ điển hình và tail latency |
| Request rate | Số HTTP write request / giây | Phân biệt nhiều request nhỏ với batch lớn |
| Error/retry rate | Request lỗi hoặc phải retry / tổng request | Độ ổn định khi tăng tải |
| WAL/cache/backlog | Dữ liệu chờ flush, snapshot hoặc compaction | Khả năng persist theo thời gian |

Đếm point được xác nhận dựa trên số line hợp lệ trong batch và response thành công. Không tính một request timeout là thành công chỉ vì client đã gửi body. Nếu client retry, phải xử lý khả năng gửi lặp và timestamp trùng để tránh đếm sai.

### 2.2. Chỉ số phía truy vấn

- Query throughput: số query hoàn tất thành công mỗi giây.
- Query latency p50/p95/p99: thời gian từ khi client gửi query đến khi đọc xong response.
- Concurrent in-flight queries: số query đang thực thi đồng thời.
- Queue wait/admission delay: thời gian chờ slot nếu server giới hạn concurrency.
- Result rows/bytes: kích thước kết quả; một query trả 10 dòng không tương đương query trả hàng triệu dòng.
- Timeout, cancellation, rejected query và HTTP status.

Phân biệt thời gian server xử lý với thời gian client quan sát. Client latency bao gồm DNS, TCP/TLS, proxy, serialization, network và thời gian tải toàn bộ response.

### 2.3. Chỉ số tài nguyên

| Nhóm | Chỉ số cần theo dõi |
| --- | --- |
| CPU | Tổng CPU, CPU theo core/thread, iowait, throttling do cgroup |
| Memory | RSS, heap, query memory pool, page cache, swap, OOM |
| Disk | Read/write IOPS, throughput, latency, queue depth, dung lượng và inode |
| Network | Bytes/s, packets/s, retransmit, connection count, NIC saturation |
| Storage backend | Object-store request latency, error, throttling, retry và connection pool |
| Engine | WAL size/count, cache, compaction queue/active/failed, snapshot và file count |
| Container/orchestrator | CPU/memory limit, restart, throttling, OOMKilled, pod/node pressure |

Luôn ghi tài nguyên ở cả phía InfluxDB và load generator. Client hết CPU hoặc network trước server sẽ làm benchmark đánh giá thấp năng lực database.

## 3. Xác định workload cần mô phỏng

### 3.1. Mô hình dữ liệu đại diện

Ví dụ workload metrics máy chủ:

~~~text
cpu,host=server-001,region=ap-southeast-1 usage_user=12.5,usage_system=4.1 1735689600000000000
memory,host=server-001,region=ap-southeast-1 used_percent=71.2,available_bytes=4294967296i 1735689600000000000
disk,host=server-001,device=sda used_percent=63.4 1735689600000000000
~~~

Thiết kế dataset nên thể hiện:

- Số host/device/sensor tương tự môi trường thật.
- Số measurement/table và field trên mỗi point.
- Tần suất gửi của từng loại metrics.
- Tag cardinality và phân bố tag values.
- Timestamp tăng đều, có thể có dữ liệu đến trễ nếu ứng dụng thực tế có.
- Kích thước line protocol trung bình và phân bố batch.
- Khoảng thời gian dữ liệu lưu trữ, tỷ lệ dữ liệu mới/cũ và retention.

Không tạo tag ngẫu nhiên cho từng point trong workload bình thường. Tag có cardinality rất cao là một kịch bản stress riêng; cần tách riêng để biết tác động của schema/cardinality thay vì nhầm với throughput ghi cơ bản.

### 3.2. Tạo dữ liệu có thể lặp lại

- Dùng seed cố định cho bộ sinh dữ liệu.
- Dùng cùng dataset, tag distribution và query set giữa các lần chạy.
- Dùng timestamp duy nhất khi muốn đo ingest point mới. Gửi lại cùng measurement, tag set và timestamp có thể ghi đè/ghép field của point hiện hữu, khiến số point vật lý không tăng như kỳ vọng.
- Tách database/bucket dành riêng cho benchmark.
- Ghi lại số point dự kiến, số line gửi, số request thành công và số record đọc lại.
- Sinh query trước hoặc tách chi phí tạo query khỏi thời gian đo database.

`influxdb-comparisons` của InfluxData là bộ công cụ tham khảo để tạo dataset, bulk load, tạo query và chạy query benchmark. Công cụ dùng seed để tạo dữ liệu/query lặp lại và cho phép thay đổi worker parallelism. Đây là benchmark harness có lịch sử phát triển riêng; pin phiên bản/commit, kiểm tra adapter API và xác minh kết quả trước khi dùng để so sánh sản phẩm hiện hành.

### 3.3. Cardinality là một biến thử nghiệm riêng

| Profile | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Cardinality thấp | 100 host, 3 region, 5 service | Đường cơ sở |
| Cardinality dự kiến | Số host, device và service gần production | Capacity planning |
| Cardinality cao | Thêm tag ID gần duy nhất theo sensor/request | Đánh giá rủi ro schema |

Giữ số point, batch size và writer concurrency tương đương khi so sánh các profile. Nếu tăng đồng thời cardinality, point rate và số writer, sẽ khó xác định biến nào gây suy giảm.

## 4. Các loại bài test cần có

| Loại test | Tải chính | Câu hỏi cần trả lời |
| --- | --- | --- |
| Write-only | Writer ghi line protocol | Ingest throughput tối đa ổn định là bao nhiêu? |
| Read-only | Query với concurrency tăng dần | Query latency và throughput thay đổi thế nào? |
| Mixed workload | Writer và reader cùng chạy | Dashboard có bị ingest làm chậm không? |
| Burst | Tăng tải nhanh trong thời gian ngắn | Queue/backpressure phản ứng và phục hồi ra sao? |
| Soak | Tải ổn định trong nhiều giờ | Có memory leak, backlog, disk growth hoặc latency drift không? |
| Resource constrained | Giới hạn CPU/RAM/I/O | Hệ thống suy giảm có kiểm soát hay lỗi đột ngột? |
| Recovery | Ngừng tải rồi quan sát | WAL/compaction/query queue có trở về baseline không? |

Không thay thế soak test bằng một bài chạy vài giây. Cache nóng và buffer trống có thể làm kết quả ngắn hạn tốt hơn khả năng vận hành lâu dài.

## 5. Ma trận thử nghiệm và ramp-up

### 5.1. Tăng writer concurrency

Chạy lần lượt 1, 2, 4, 8, 16 writer; nếu hệ thống vẫn còn headroom, tiếp tục tăng theo bội số. Giữ nguyên batch size, dataset profile và thời gian chạy giữa các lượt.

Theo dõi:

- Throughput có tăng gần tương ứng với số writer không?
- Từ mức nào throughput bắt đầu phẳng?
- p95/p99 write latency tăng nhanh ở mức nào?
- Có xuất hiện 429, 413, 5xx, timeout hoặc retry storm không?
- CPU, disk I/O, network hay object store chạm giới hạn trước?

### 5.2. Tăng query concurrency

Chạy lần lượt 1, 2, 4, 8, 16, 32 query client. Dùng cùng query mix và cùng tập dữ liệu. Ghi riêng số query đang chạy, query chờ và query bị từ chối.

Không đồng nhất số client với số query đồng thời: một client có thể gửi tuần tự nhiều query, hoặc tạo nhiều request song song. Công cụ benchmark phải điều khiển concurrency thực sự.

### 5.3. Mixed workload

Khi đã biết đường cơ sở write-only và read-only, chạy kết hợp:

- 70% ingest capacity đã đo + 30% query workload.
- 50% ingest + 50% query.
- Ingest theo peak dự kiến trong khi query dashboard chạy đều.

Các tỷ lệ trên là điểm khởi đầu minh họa, không phải tỷ lệ chuẩn cho mọi hệ thống. Hãy thay bằng tỷ lệ dự báo của ứng dụng và SLO thực tế.

### 5.4. Ramp-up và thời gian đo

Một kịch bản tham khảo:

1. Warm-up 2–5 phút để client, connection pool và cache ổn định.
2. Tăng concurrency theo từng bậc, giữ mỗi bậc 5–10 phút.
3. Đo steady state 10–15 phút ở mức tải mục tiêu.
4. Lặp lại ít nhất ba lần với cùng cấu hình.
5. Chạy soak 1–4 giờ hoặc lâu hơn nếu cần đánh giá backlog/retention/compaction.
6. Sau khi ngừng tải, quan sát thời gian phục hồi.

Đây là khung thời gian lập kế hoạch, không phải giới hạn của InfluxDB. Kéo dài thời gian nếu workload có chu kỳ flush/compaction dài hoặc cần kiểm chứng giờ cao điểm.

## 6. Chuẩn bị môi trường và điều kiện so sánh

Trước khi benchmark, ghi lại:

- InfluxDB version đầy đủ, OSS/Core/Enterprise edition và storage engine.
- CPU, RAM, disk type, filesystem, IOPS/throughput, NIC và OS.
- Docker/Kubernetes CPU/memory requests/limits, storage class và node placement.
- Object-store provider, region, bucket, endpoint, quota và network path nếu dùng remote storage.
- Cấu hình WAL, compaction, query concurrency, memory pool, thread pool và cache.
- Client host, số worker, SDK version, batch size, retry/backoff và TLS/proxy.
- Dataset size, point count, cardinality, time span, seed và retention.

Giữ cùng hardware, dataset, storage backend, TLS, compression, query semantics và client resources khi so sánh cấu hình. Nếu thay nhiều biến cùng lúc, kết quả không cho biết biến nào tạo ra khác biệt.

Tách benchmark khỏi production. Dùng database/bucket, token, host và quota riêng. Đặt giới hạn tải và tiêu chí dừng trước khi chạy; không làm đầy disk hoặc object store production để tìm giới hạn.

## 7. Công cụ benchmark và cách chọn

### 7.1. InfluxDB 1.x: inch và influxdb-comparisons

InfluxDB 1.x có công cụ inch để thử hiệu năng, thay đổi batch size, tag values và số concurrent write streams nhằm xem ingest thay đổi theo cardinality và parallelism.

`influxdb-comparisons` cung cấp data generator, bulk loader, query generator và query benchmarker. Với adapter InfluxDB, cài các chương trình cần thiết theo hướng dẫn repository và xem trợ giúp trước khi chạy:

~~~bash
go install github.com/influxdata/influxdb-comparisons/cmd/bulk_data_gen@latest
go install github.com/influxdata/influxdb-comparisons/cmd/bulk_load_influx@latest
go install github.com/influxdata/influxdb-comparisons/cmd/bulk_query_gen@latest
go install github.com/influxdata/influxdb-comparisons/cmd/query_benchmarker_influxdb@latest
~~~

Ví dụ pipeline được repository mô tả:

~~~bash
bulk_data_gen | bulk_load_influx -urls http://localhost:8086
bulk_query_gen -query-type "1-host-1-hr" \
  | query_benchmarker_influxdb -urls http://localhost:8086
~~~

Các lệnh trên minh họa cách ghép generator và loader/benchmarker. Xác minh flags, dataset format, authentication và API compatibility của phiên bản tool đang pin; không chạy bulk load trên database có dữ liệu cần giữ.

### 7.2. InfluxDB 2.x

Có thể dùng influxdb-comparisons nếu adapter tương thích với server/client đang thử, hoặc dùng client SDK/Telegraf để tạo workload thực tế. InfluxDB 2.x cung cấp GET /metrics ở Prometheus exposition format; dùng endpoint này để theo dõi tài nguyên và workload trong lúc chạy.

Query concurrency, queue và memory của Flux cần được ghi lại cùng workload. Đừng so sánh Flux query với InfluxQL compatibility query như thể chúng là cùng một execution path.

### 7.3. InfluxDB 3 Core và Enterprise

Dùng load generator qua HTTP write API /api/v3/write_lp, client SDK tương thích hoặc bộ công cụ nội bộ đã được xác minh. Query SQL qua /api/v3/query_sql; nếu workload cần InfluxQL, dùng endpoint tương ứng và ghi rõ ngôn ngữ.

Theo dõi CPU theo thread, memory pool, disk I/O, object-store latency và query concurrency. InfluxDB 3 có các giới hạn thread và query riêng; Enterprise còn chịu licensed core count và cấu hình node mode.

### 7.4. Telegraf trong benchmark

Telegraf phù hợp khi muốn đo toàn bộ đường đi thu thập metrics: input plugin → processor/aggregator → output plugin → InfluxDB. Tuy nhiên, nếu mục tiêu là đo riêng database, Telegraf có thể trở thành nút thắt ở phía client. Khi đó, đo riêng throughput của generator và benchmark HTTP/SDK trực tiếp, rồi chạy thêm bài end-to-end với Telegraf.

## 8. Kiểm tra write throughput bằng HTTP API

Trước tiên tạo database/bucket thử nghiệm, token có quyền tối thiểu và file line protocol với timestamp duy nhất. Ghi batch qua --data-binary để giữ nguyên newline.

### 8.1. InfluxDB 1.x

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=loadtest&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
~~~

### 8.2. InfluxDB 2.x

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

### 8.3. InfluxDB 3 Core/Enterprise

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=loadtest&precision=ns" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

Endpoint, port, database/bucket và auth phải khớp phiên bản. Các ví dụ chỉ là một request đơn; để đo concurrency, load generator phải gửi nhiều batch với timestamp mới, điều khiển số worker và ghi latency từng request.

InfluxDB 1.x write API khuyến nghị batch khoảng 5.000–10.000 points trong tài liệu write endpoint. Xem đây là điểm khởi đầu cho benchmark v1, không phải batch size tối ưu phổ quát. Với v2/v3, thử nhiều batch size theo payload thực tế và request-size limit.

### 8.4. Ma trận batch size

| Batch | Mục đích |
| ---: | --- |
| 100 points | Overhead khi request nhỏ |
| 500 points | Batch nhỏ |
| 1.000 points | Batch trung bình |
| 5.000 points | Batch lớn |
| 10.000 points | Kiểm tra hiệu quả batch lớn |

Giữ tổng point count và writer concurrency cố định khi so sánh batch. Batch lớn giảm HTTP overhead nhưng tăng request memory, latency mỗi request và nguy cơ vượt request-size limit.

## 9. Thiết kế query workload

Một bộ query benchmark nên bao gồm các dạng có ý nghĩa với dashboard và phân tích:

| Loại query | Ví dụ nghiệp vụ | Tài nguyên dễ chịu tác động |
| --- | --- | --- |
| Last value | Giá trị mới nhất của một sensor/host | Index/cache và latency đọc |
| Narrow time range | 5–15 phút của một host | Filter theo time và tag |
| Dashboard aggregate | Trung bình/max theo phút của nhiều host | Scan, group/aggregate và CPU |
| Wide time range | 7–30 ngày theo region/service | I/O, memory và dữ liệu lịch sử |
| High-cardinality filter | Chọn một số ID trong tập tag lớn | Index/filter selectivity |
| Large result | Trả nhiều series/rows | Serialization, network và client memory |
| Concurrent dashboard | Nhiều query tương tự chạy đồng thời | Query slots, queue và cache contention |

Không dùng duy nhất một query SELECT * toàn bộ database. Bộ test nên có tỷ lệ query giống production, gồm cả query nhẹ, query tổng hợp và query nặng.

### 9.1. Ví dụ query theo thế hệ

InfluxDB 1.x InfluxQL:

~~~sql
SELECT mean(usage_user)
FROM cpu
WHERE time > now() - 15m
GROUP BY time(1m), host
~~~

InfluxDB 2.x Flux:

~~~flux
from(bucket: "loadtest")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_user")
  |> aggregateWindow(every: 1m, fn: mean)
~~~

InfluxDB 3 SQL:

~~~sql
SELECT host, AVG(usage_user)
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY host
~~~

Các ví dụ là query profile đơn giản để xây dựng bộ test. Điều chỉnh table/measurement, field, time column và ngữ nghĩa group theo schema thực tế. Giữ query tương đương về time range, filter và lượng kết quả khi so sánh version hoặc cấu hình.

### 9.2. Kiểm tra tính đúng đắn của kết quả

Benchmark chỉ hợp lệ khi query trả dữ liệu đúng. Lưu expected row count/aggregate cho một tập nhỏ; lấy mẫu kết quả của từng profile và so sánh giữa các lần chạy. Query sai do field name, timestamp precision hoặc filter khác nhau có thể chạy nhanh nhưng không đo cùng một công việc.

## 10. Giới hạn concurrency và tài nguyên theo phiên bản

Không giả định mọi thế hệ InfluxDB dùng cùng một giới hạn. Ghi lại giá trị effective config, không chỉ giá trị trong file cấu hình.

### 10.1. InfluxDB 1.x

Trong section [coordinator]:

- max-concurrent-queries mặc định 0 (không giới hạn).
- query-timeout mặc định 0s (không giới hạn thời gian).
- write-timeout mặc định 10s.

Section [data] có max-concurrent-compactions; mặc định 0 khiến engine dùng khoảng 50% CPU cores tại runtime cho full/level compactions. Tham số này không điều khiển cache snapshot.

Khi benchmark, nếu query concurrency không giới hạn, load generator có thể tạo quá nhiều query và làm máy cạn RAM/CPU. Đặt giới hạn phù hợp với SLO và quan sát queue/timeout; không dùng 0 đồng nghĩa an toàn.

### 10.2. InfluxDB 2.x

| Tùy chọn | Ý nghĩa | Mặc định |
| --- | --- | --- |
| query-concurrency | Số Flux query được phép thực thi đồng thời | 0 (không giới hạn) |
| query-queue-size | Số query được phép chờ trước khi từ chối request mới | 0 (không giới hạn) |
| query-memory-bytes | Ngân sách memory cho mỗi query | Phụ thuộc cấu hình |
| query-max-memory-bytes | Giới hạn memory query theo controller | Phụ thuộc cấu hình |
| query-timeout | Thời gian query tối đa | 0s (không giới hạn) |

Tên cấu hình có thể được truyền qua influxd flag, environment variable hoặc config file. Xác minh đúng cấu hình của bản v2 đang chạy trước khi benchmark. InfluxDB 2.x cũng cung cấp /metrics để theo dõi query controller và storage workload.

### 10.3. InfluxDB 3 Core

Các tùy chọn liên quan:

- --max-concurrent-queries: giới hạn số query chạy đồng thời; query vượt giới hạn chờ slot.
- --num-io-threads: thread pool phục vụ HTTP request, line protocol parsing và I/O.
- --num-datafusion-threads: thread pool xử lý query, aggregation và snapshot.
- --exec-mem-pool-size: memory pool cho query/data operations; mặc định hiện hành là 20% RAM.
- --wal-flush-interval: ảnh hưởng write latency và throughput; mặc định 1s.
- --max-http-request-size: giới hạn kích thước HTTP request; mặc định hiện hành 10 MB.

Từ InfluxDB 3.12, --max-concurrent-queries có default hữu hạn max(50, 4 × P), với P là query parallelism hiệu dụng. Query vượt giới hạn được xếp hàng thay vì luôn chạy ngay. Giá trị explicit quá thấp có thể serialize workload và tạo startup warning.

Không giảm thread count hoặc memory pool chỉ để làm một bài test dễ đạt; phải mô phỏng đúng CPU/RAM limit của deployment mục tiêu. Thay từng tham số và đo cả query lẫn snapshot/ingest vì DataFusion threads còn tham gia xử lý snapshot và Parquet.

### 10.4. InfluxDB 3 Enterprise

Enterprise có giới hạn concurrency và thread allocation chịu ảnh hưởng licensed core count, storage engine và node mode. Với upgraded storage engine, thread defaults khác Parquet engine; không copy tuning thread của Parquet engine sang cluster đã upgrade mà không kiểm tra.

Enterprise cung cấp API runtime để đọc/thay/reset query concurrency limit tại /api/v3/configure/query_concurrency_limit bằng GET/PUT/DELETE. Khi PUT, giá trị phải là số nguyên dương; 0 không hợp lệ và giá trị dưới 16 cần query parameter force=true. Chỉ dùng endpoint này trong môi trường benchmark được kiểm soát, có token quyền phù hợp; ghi lại giá trị trước và sau test, sau đó DELETE để reset về cấu hình startup nếu đã thay đổi.

### 10.5. Phân biệt giới hạn với năng lực phần cứng

Khi đạt query concurrency cap, query có thể chờ queue dù CPU còn dư. Khi CPU/RAM/I/O bão hòa, latency có thể tăng dù concurrency cap chưa chạm. Khi client hoặc proxy giới hạn connection, server có thể vẫn còn capacity. Hãy kiểm tra cả:

1. Config limit.
2. Số request đang chạy và đang chờ.
3. CPU/RAM/disk/network/object store.
4. Client-side concurrency và connection pool.
5. HTTP response, retry và timeout.

## 11. Quan sát tài nguyên trong lúc chạy

### 11.1. Linux host

~~~bash
top -H
free -h
iostat -xz 1
vmstat 1
pidstat -dur 1
~~~

Quan sát CPU theo thread để nhận biết một runtime bị nghẽn trong khi core khác rảnh. Dùng iostat để phân biệt disk throughput cao với disk latency cao. Kiểm tra swap/OOM và giới hạn cgroup nếu process chạy trong container.

### 11.2. Docker và Kubernetes

~~~bash
docker stats influxdb
docker inspect influxdb --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}'
~~~

~~~bash
kubectl top pod -n telemetry
kubectl top node
kubectl describe pod influxdb-0 -n telemetry
~~~

Ghi CPU throttling, memory limit, OOMKilled, pod restart, node pressure và PVC latency. kubectl top là ảnh chụp tài nguyên; dùng Prometheus/container metrics nếu cần chuỗi thời gian chi tiết.

### 11.3. InfluxDB 1.x

Nếu _internal monitor service được bật, đo write points/s và engine statistics. Ví dụ truy vấn tốc độ write:

~~~sql
SELECT derivative(pointReq, 1s)
FROM "write"
WHERE time > now() - 5m
~~~

Đối chiếu với client request rate, write latency và log. Không chỉ dựa vào một metric nội bộ nếu monitor service bị tắt hoặc retention của _internal không đủ.

### 11.4. InfluxDB 2.x

GET /metrics trả Prometheus exposition format. Thu thập trước, trong và sau test; so sánh delta của counter, queue, memory và storage metrics. Nếu query concurrency hoặc query queue đang giới hạn, ghi cả số query chạy/chờ/từ chối.

~~~bash
curl -sS http://localhost:8086/metrics > metrics-before.txt
# Run the benchmark workload
curl -sS http://localhost:8086/metrics > metrics-after.txt
~~~

Trong production benchmark, để Prometheus scrape liên tục thay vì chỉ chụp hai lần; hai file trên chỉ minh họa phép so sánh snapshot.

### 11.5. InfluxDB 3 Core/Enterprise

Theo dõi:

- CPU theo thread/process, RSS, query execution memory pool và swap.
- Write points/s, query latency và object-store latency nếu dùng cloud storage.
- WAL flush/snapshot, file/cache behavior và backlog.
- Query concurrency và queue admission theo version.

Với Enterprise, system tables như system.threads có thể giúp quan sát CPU/thread theo node. Dùng SQL/API phù hợp với edition và quyền token; không giả định system table giống nhau giữa Core và Enterprise.

## 12. Xác định điểm bão hòa và nút thắt

| Quan sát | Khả năng nút thắt | Bước xác minh |
| --- | --- | --- |
| Throughput phẳng, CPU gần đầy | CPU parsing, query hoặc compaction | CPU theo thread, giảm một workload component |
| Throughput phẳng, disk await cao | Storage I/O | IOPS, latency, queue depth, filesystem |
| Write latency tăng, WAL/backlog tăng | Flush/snapshot/compaction chậm | WAL metrics/log và storage path/provider |
| Query p99 tăng, memory pool chạm ngưỡng | Query memory hoặc query quá rộng | Giảm time range/result, kiểm tra query plan và memory |
| CPU còn dư nhưng query chờ | Query concurrency cap/queue | Effective config, in-flight query và queue wait |
| Server còn dư nhưng client timeout | Client, proxy, network hoặc connection pool | Đo latency từng hop và client CPU |
| Cloud object-store latency tăng | Provider/network/connection limit | Request latency, 429/5xx, retry và quota |
| Error tăng khi batch lớn | Request-size limit, memory hoặc timeout | Payload bytes, HTTP 413, request timeout |
| Error tăng khi writer tăng | Write queue, rate limit hoặc storage saturation | Response code, retry/backoff và WAL flush |

Điểm bão hòa thường thể hiện throughput không còn tăng đáng kể trong khi latency/error/backlog tăng nhanh. Không cần ép máy tới crash để xác định saturation.

## 13. Đánh giá giới hạn tài nguyên có kiểm soát

Thực hiện các lượt test riêng:

1. **CPU limit:** giới hạn CPU ở mức mục tiêu, giữ RAM/storage không đổi; quan sát throughput, p99 và throttling.
2. **Memory limit:** đặt giới hạn RAM phù hợp container/VM; theo dõi query memory, page cache, swap và OOM. Không cố gây OOM trên môi trường dùng chung.
3. **Disk throughput:** dùng volume có IOPS/throughput tương ứng production; không tạo tải I/O phá hoại trên thiết bị dùng chung.
4. **Network:** giới hạn băng thông/latency trong network namespace hoặc môi trường test riêng; không sửa QoS production để thử.
5. **Object-store quota/concurrency:** dùng bucket riêng và quota thử nghiệm; theo dõi throttling/retry.
6. **Query concurrency:** tăng dần tới cap, đo queue wait và rejected query.
7. **Write request/batch size:** thay đổi batch hoặc số writer từng lượt để tìm điểm tối ưu.

Giới hạn tài nguyên phải được đặt bằng container/cgroup, VM hoặc hạ tầng test có kiểm soát. Không dùng lệnh làm đầy filesystem, gây OOM hoặc làm nghẽn NIC trên host đang phục vụ production.

## 14. Tiêu chí đạt và tiêu chí dừng

### 14.1. Định nghĩa pass trước khi chạy

Một profile chỉ đạt khi đồng thời:

- Throughput sustained đạt hoặc vượt nhu cầu dự kiến.
- p95/p99 write/query latency nằm trong SLO đã thống nhất.
- Error/retry rate không vượt ngưỡng chấp nhận.
- Không có mất dữ liệu; query validation và point count đúng.
- CPU/RAM/disk/network còn headroom phù hợp.
- WAL/compaction/object-store backlog không tăng vô hạn và có thể phục hồi.
- Không có OOM, crash, restart loop hoặc corruption.

Không có một ngưỡng CPU, RAM hay p99 latency đúng cho mọi hệ thống. Đặt SLO dựa trên ứng dụng, phần cứng, retention, data model và mục tiêu vận hành.

### 14.2. Guardrail dừng test

Trước khi chạy, thống nhất điều kiện dừng, ví dụ:

- Disk free xuống dưới reserve đã đặt hoặc PVC sắp chạm quota.
- Memory vượt giới hạn an toàn hoặc bắt đầu swap/OOM.
- Error rate/timeout vượt ngưỡng trong một số cửa sổ liên tiếp.
- p99 latency vượt SLO trong thời gian quy định.
- Object store báo throttling/quota hoặc phát sinh chi phí vượt ngân sách.
- InfluxDB restart, crash, mất readiness hoặc WAL/compaction backlog tăng không kiểm soát.

Khi chạm guardrail, giảm/ngừng load generator trước, quan sát hệ thống hồi phục, lưu log/metrics rồi mới điều tra. Không restart database ngay nếu chưa ghi nhận bằng chứng.

## 15. Tính toán capacity sơ bộ

### 15.1. Tính ingest rate từ nguồn dữ liệu

Ví dụ:

- 2.000 host.
- Mỗi host gửi 6 measurement mỗi 10 giây.
- Mỗi measurement tương ứng một point.

Số point mỗi giây:

~~~text
points_per_second = hosts × measurements_per_interval / interval_seconds
                  = 2000 × 6 / 10
                  = 1200 points/s
~~~

Nếu mỗi host gửi 20 measurement mỗi giây thì 2.000 × 20 = 40.000 points/s. Đây là tải trung bình. Tính thêm peak multiplier, retry burst, late data, schema/cardinality và tăng trưởng host/device.

### 15.2. Ước tính dung lượng

~~~text
daily_ingested_bytes = accepted_bytes_per_second × 86400
estimated_retained_bytes = daily_ingested_bytes × retention_days
~~~

Không lấy kích thước line protocol làm dung lượng đĩa cuối cùng. Compression, index, TSM/Parquet layout, WAL, compaction và metadata làm dung lượng khác nhau. Đo disk/object-store growth trên dataset đại diện sau khi engine đã ổn định/compaction hoàn tất, rồi dùng tỷ lệ thực đo để lập capacity plan.

### 15.3. Ước tính concurrency

~~~text
in_flight_requests ≈ arrival_rate_per_second × average_response_time_seconds
~~~

Ví dụ 200 request/s với thời gian response trung bình 0,1 giây cần khoảng 20 request đang in-flight ở trạng thái ổn định. Đây chỉ là ước lượng; tail latency, queueing, batch size và request mix vẫn phải đo thực tế.

## 16. Bài lab: benchmark tải ghi và truy vấn đồng thời

Lab dùng một InfluxDB instance thử nghiệm, database/bucket riêng và dataset tổng hợp. Không chạy trên production.

### Bước 1 — Ghi baseline

Ghi version/edition, engine, CPU/RAM, disk/object store, cấu hình concurrency và resource limits. Chụp metrics ban đầu.

### Bước 2 — Tạo dataset

Tạo line protocol có measurement cpu, memory, disk; tag host, region; field số và timestamp duy nhất. Dùng seed cố định và lưu point count, bytes, cardinality.

### Bước 3 — Chạy write-only

Chạy một writer với batch 1.000 points trong thời gian warm-up và đo. Lặp lại với 2, 4, 8 writer; giữ batch và dataset profile cố định. Ghi throughput, p50/p95/p99, errors, CPU, RAM và I/O.

### Bước 4 — Chạy query-only

Chạy query hẹp theo host/time range, query aggregate theo phút và query nhiều host. Tăng concurrency 1, 2, 4, 8, 16; ghi latency, queue và error.

### Bước 5 — Chạy mixed workload

Chạy writer ở một mức ổn định đã đo cùng các query dashboard. So sánh p95/p99 và throughput với hai bài write-only/read-only.

### Bước 6 — Thử giới hạn

Trong môi trường test, đặt một resource limit hoặc query concurrency cap thấp hơn cấu hình baseline. Lặp lại workload và ghi cách hệ thống queue, throttle, timeout hoặc reject.

### Bước 7 — Kiểm tra recovery

Ngừng generator, theo dõi WAL/compaction/query queue và disk/object-store activity. Chạy query xác minh dữ liệu và ghi thời gian backlog trở về baseline.

### Bước 8 — Lặp lại và báo cáo

Lặp lại mỗi profile ít nhất ba lần. Báo cáo cấu hình, dataset, seed, concurrency, batch size, duration, throughput, p50/p95/p99, errors, resource peak, backlog và kết luận bottleneck.

## 17. Mẫu báo cáo benchmark

| Trường | Giá trị cần ghi |
| --- | --- |
| Run ID | Mã lượt chạy |
| InfluxDB version/edition | Ví dụ OSS 2.x, Core 3.x, Enterprise 3.x |
| Storage engine | TSM, Parquet engine hoặc upgraded storage engine |
| Hardware | CPU, RAM, disk, network |
| Storage backend | Local filesystem, PVC, S3/GCS/Azure |
| Dataset | Point count, bytes, cardinality, time span, seed |
| Workload | Write-only, read-only, mixed, burst, soak |
| Client | Tool/SDK version, host count, writer/query concurrency |
| Batch size | Points/request và bytes/request |
| Resource limits | CPU, memory, query cap, queue, thread pool |
| Throughput | Points/s, bytes/s, queries/s |
| Latency | p50, p95, p99 và timeout |
| Errors | HTTP status, retry, rejected request |
| Resource peak | CPU, RSS, I/O, network, object-store latency |
| Recovery | Thời gian backlog/queue trở về baseline |
| Kết luận | SLO đạt/không đạt, bottleneck, next action |

## 18. Checklist trước khi công bố kết quả

- [ ] Test chạy trên môi trường được phép, không gây tải ngoài phạm vi.
- [ ] Đã ghi version, edition, engine, hardware và storage backend.
- [ ] Dataset, seed, point count, cardinality và time range được cố định.
- [ ] Timestamp duy nhất khi đo ingest dữ liệu mới.
- [ ] Batch size và writer concurrency được thay từng biến.
- [ ] Write-only, read-only, mixed và recovery được đo riêng.
- [ ] Query workload đại diện dashboard/analytics thực tế.
- [ ] Có p50/p95/p99, throughput, error rate và retry rate.
- [ ] Có CPU, memory, disk, network và object-store metrics.
- [ ] Đã ghi query concurrency, queue, memory và thread limits theo version.
- [ ] Có kiểm tra tính đúng đắn của dữ liệu/query result.
- [ ] Có warm-up, steady-state window, lặp lại và soak khi cần.
- [ ] Có guardrail và điều kiện dừng được thống nhất trước.
- [ ] Không đánh đồng số client với số request/query đồng thời.
- [ ] Không suy ra dung lượng production từ line protocol bytes mà thiếu đo compression/index.
- [ ] Kết quả gồm bottleneck, headroom, SLO và điều kiện tái lập.

## 19. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 1 OSS — Performance metrics commands](https://docs.influxdata.com/influxdb/v1/administration/monitor/performance-metrics-commands/): points/s, internal monitoring và metrics endpoint.
2. [InfluxDB 1 OSS — Configuration options](https://docs.influxdata.com/influxdb/v1/administration/config/): query concurrency, timeout, write timeout và compaction limits.
3. [InfluxDB 1 OSS — Write API](https://docs.influxdata.com/influxdb/v1/api/write/): batch write, precision và response codes.
4. [InfluxDB 1 OSS — inch tool](https://docs.influxdata.com/influxdb/v1/tools/): thử batch size, tag values và concurrent write streams.
5. [InfluxDB OSS 2.x — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): query concurrency, queue và memory limits.
6. [InfluxDB OSS 2.x — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/): workload/resource metrics qua Prometheus endpoint.
7. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/): baseline CPU/RAM/I/O, write/query performance và resource tuning.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): max concurrent queries, thread pools, memory pool và request limits.
9. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): licensed cores, node modes, query concurrency và thread allocation.
10. [InfluxDB 3 Enterprise — Query concurrency API](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): đọc/thay/reset query concurrency limit runtime.
11. [InfluxDB Comparisons](https://github.com/influxdata/influxdb-comparisons): data generation, bulk load, query generation, concurrency và result validation.

**Ghi nhớ:** Benchmark phải mô phỏng đúng dữ liệu và query thực tế, tăng writer/query concurrency theo từng bậc, đo cả throughput lẫn p95/p99 và tài nguyên. Giới hạn mặc định khác nhau giữa InfluxDB 1.x, 2.x và 3.x; luôn ghi effective configuration, xác định điểm bão hòa, giữ guardrail an toàn và xác minh dữ liệu sau test.
