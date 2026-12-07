# Tối ưu Parquet, cache và object storage trong InfluxDB 3

> **Chương:** Tối ưu hiệu năng  
> **Phạm vi:** Tối ưu đường đọc/ghi và chi phí lưu trữ của InfluxDB 3 bằng cách hiểu Parquet file layout, chu kỳ persist/compaction, cache dữ liệu và yêu cầu của object storage. Bài phân biệt InfluxDB 3 Core, Enterprise dùng Parquet engine và Enterprise dùng storage engine nâng cấp; không áp dụng một bộ tham số cho mọi engine.
>
> **Kết quả cần đạt:** Giải thích được đường đi từ write buffer/WAL đến Parquet; nhận biết số lượng và kích thước file ảnh hưởng truy vấn; chọn file cache, Last Value Cache (LVC) và Distinct Value Cache (DVC) theo workload; cấu hình S3/GCS/Azure/MinIO đúng yêu cầu nhất quán; đo cache hit, file reads và object-store latency; và thay đổi tham số có kiểm soát.

## 1. Xác định đúng sản phẩm và storage engine trước khi tuning

InfluxDB 3 có nhiều hình thức triển khai và không phải hình thức nào cũng dùng cùng storage engine hoặc cho phép quản trị object store.

| Sản phẩm/engine | Cách lưu trữ liên quan đến bài | Quyền tuning thường gặp |
| --- | --- | --- |
| InfluxDB 3 Core | Luôn dùng Parquet storage engine; Parquet files được lưu trong object store hoặc filesystem | Có thể cấu hình object store, file cache, query file limit, gen1 duration và các cache LVC/DVC |
| InfluxDB 3 Enterprise, Parquet engine | Dùng Parquet files và compactor để hợp nhất các generation | Có thêm các tùy chọn compaction, cache và node mode của Enterprise |
| InfluxDB 3 Enterprise, upgraded storage engine | Dùng định dạng file .pt, không còn là Parquet engine thông thường | Có snapshot, Gen0, L1-L4 compaction và file-cache knobs riêng |
| InfluxDB 3 Cloud/Cloud Dedicated | Hạ tầng storage được InfluxData quản lý | Người dùng chỉ điều chỉnh những tùy chọn sản phẩm công bố; không tự thay bucket, compactor hay cấu hình nội bộ |

### 1.1. Khác biệt quan trọng từ InfluxDB 3.11

InfluxDB 3 Core luôn dùng Parquet engine. InfluxDB 3 Enterprise có thêm upgraded storage engine:

- Cluster Enterprise mới tạo từ dòng 3.11 trở lên mặc định dùng upgraded storage engine.
- Cluster Enterprise đã chạy 3.10 hoặc cũ hơn tiếp tục dùng Parquet engine cho đến khi quản trị viên chủ động chạy quy trình upgrade.
- Khi upgrade, dữ liệu Parquet hiện có được chuyển đổi sang định dạng .pt; trong giai đoạn chuyển tiếp, query có thể đọc kết hợp dữ liệu từ hai storage layer.
- Sau khi cluster đã chuyển hẳn, các tham số chỉ dành cho Parquet engine có thể không còn tác dụng.

Vì vậy, trước khi sửa cấu hình, xác nhận:
1. Sản phẩm là Core, Enterprise hay dịch vụ Cloud.
2. Version server thực tế.
3. Enterprise cluster đang ở Parquet hay upgraded storage engine.
4. Node đang chạy mode nào: all-in-one, ingest, query hay compact.
5. Tên option được hỗ trợ trong chính version đó.

Với Enterprise, dùng lệnh **influxdb3 serve --help-all** và storage engine configuration reference để xác nhận option. Không copy một file cấu hình từ cluster cũ sang cluster mới mà không kiểm tra engine.

### 1.2. Tên cache option đổi ở 3.11

| Trước 3.11 | Từ 3.11 | Ý nghĩa |
| --- | --- | --- |
| --parquet-mem-cache-size | --file-cache-size | Ngân sách cache dữ liệu file trong RAM |
| --parquet-mem-cache-query-path-duration | --file-cache-recency | Cửa sổ tuổi dữ liệu được cache |
| --disable-parquet-mem-cache | --disable-file-cache | Tắt data file cache |
| --disable-data-file-cache | --disable-file-cache | Tên cũ khác của tùy chọn tắt cache |

Các tên cũ có thể còn được chấp nhận như alias deprecated trong một số version; server có thể ghi cảnh báo khi khởi động. Với upgraded storage engine, các option --pt-* cũ không còn tương thích; một số option cũ gây lỗi startup hoặc bị bỏ qua. Dùng tên mới theo tài liệu của version đang chạy.

---

## 2. Hiểu đường đi dữ liệu và vai trò của Parquet

InfluxDB 3 Core xử lý write qua nhiều giai đoạn. Mỗi giai đoạn cân bằng giữa độ bền dữ liệu, độ trễ write, tốc độ query và chi phí I/O.

~~~text
Client / Telegraf
       |
       v
Validate + in-memory write buffer
       |
       v
WAL (Write-Ahead Log) in object storage
       |
       v
Queryable buffer (recent data)
       |
       v
Parquet files in object storage
       |
       v
In-memory data-file cache
       |
       v
SQL / InfluxQL query
~~~

### 2.1. Write buffer và WAL

Khi nhận write request, InfluxDB xác thực dữ liệu rồi đưa vào write buffer trong bộ nhớ.

Theo mặc định:
- Write buffer được flush xuống WAL mỗi giây.
- Khi no_sync=false (mặc định), server xác nhận write sau khi WAL persistence hoàn tất.
- no_sync=true có thể trả response trước khi persistence hoàn tất; không dùng chế độ này nếu ứng dụng cần xác nhận durability theo mặc định.

Giảm WAL flush interval có thể giảm thời gian chờ cho dữ liệu được ghi bền vững, nhưng làm tăng số lần ghi object và I/O. Tăng interval có thể gom dữ liệu thành đợt lớn hơn, nhưng kéo dài thời gian dữ liệu nằm trong write buffer trước khi flush.

Không thay đổi WAL interval chỉ vì muốn dashboard thấy dữ liệu nhanh hơn. Queryable buffer đã cho phép đọc dữ liệu mới sau khi WAL persistence; cần xác định đúng phần nào đang gây latency.

### 2.2. Queryable buffer

Sau khi WAL persistence hoàn tất, dữ liệu được chuyển vào queryable buffer để query có thể đọc dữ liệu gần thời gian thực.

Tài liệu InfluxDB 3 Core nêu mặc định giữ tối đa khoảng 900 WAL files, tương ứng khoảng 15 phút dữ liệu, trong buffer. Buffer lớn hơn có thể cải thiện khả năng query dữ liệu mới nhưng tiêu thụ thêm bộ nhớ.

Nếu truy vấn dashboard thường xuyên chỉ đọc dữ liệu mới nhất, queryable buffer và cache có thể phục vụ phần lớn workload mà không cần scan toàn bộ dữ liệu lịch sử.

### 2.3. Persist thành Parquet

Theo mặc định, InfluxDB 3 Core persist dữ liệu cũ nhất trong queryable buffer thành Parquet files trong object storage khoảng mỗi 10 phút. Phần dữ liệu mới nhất, khoảng 5 phút, tiếp tục ở trong memory buffer theo mô tả của tài liệu durability.

Parquet là định dạng columnar:
- Dữ liệu được lưu theo cột thay vì phải đọc toàn bộ record.
- Query chỉ chọn một số field có thể tránh đọc các cột không cần thiết.
- Compression và encoding giảm dung lượng lưu trữ và I/O.
- Timestamp và metadata file giúp engine loại bỏ phần dữ liệu không thuộc time range hoặc predicate.

Persist thường xuyên hơn có thể giảm lượng dữ liệu còn trong WAL/queryable buffer và rút ngắn thời gian trước khi có Parquet file, nhưng tăng object-store operations. Persist ít thường xuyên hơn có thể tạo batch lớn hơn, nhưng kéo dài thời gian dữ liệu ở buffer và có thể tăng áp lực bộ nhớ.

### 2.4. Parquet cache

Sau khi file Parquet được persist, InfluxDB 3 Core có thể giữ file gần đây trong memory cache. Query đọc lại dữ liệu đó có thể tránh một lần truy cập object store.

Cache không phải bản sao bền vững của database. Object store vẫn là nơi lưu dữ liệu lâu dài; cache chỉ là lớp tăng tốc.

### 2.5. Parquet file nhỏ và nhiều

Một workload có write nhỏ, liên tục và nhiều table/partition có thể tạo ra nhiều file nhỏ. Điều này làm tăng:
- Số lần object-store GET/HEAD.
- Metadata và file-index work.
- Chi phí mở/đọc file.
- Bộ nhớ dành cho file metadata và query planning.
- Thời gian merge nhiều file khi có compaction.

Ngược lại, file quá lớn cũng không luôn tốt: query đọc một phần nhỏ của file có thể phải mở hoặc xử lý lượng dữ liệu lớn hơn cần thiết, đồng thời tăng bộ nhớ và thời gian I/O.

Mục tiêu là file layout phù hợp với kích thước truy vấn, time range, tần suất ingest và khả năng compaction.

---

## 3. Gen1 duration, query-file-limit và compaction

### 3.1. Gen1 duration trong Parquet engine

Trong InfluxDB 3 Core, --gen1-duration xác định khoảng thời gian dùng để sắp xếp dữ liệu Parquet generation 1. Các giá trị duration được tài liệu hóa gồm 1m, 5m và 10m; mặc định là 10m.

Ví dụ:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --gen1-duration 10m
~~~

gen1-duration không phải retention duration và không phải query window. Nó quyết định cách phân chia file theo thời gian ở generation 1.

Khoảng nhỏ hơn:
- Tạo các file time slice nhỏ hơn.
- Có thể giúp query rất hẹp đọc ít dữ liệu hơn.
- Làm tăng số lượng file và object-store requests cho query dài.
- Có thể làm tăng metadata/compaction overhead.

Khoảng lớn hơn:
- Có thể giảm số file cho cùng một time range.
- Có thể làm query ngắn phải tiếp cận file chứa nhiều dữ liệu ngoài khoảng cần thiết.
- Tăng lượng dữ liệu liên quan tới mỗi file và ảnh hưởng cache working set.

Không chỉnh gen1-duration chỉ để giải quyết một query chậm. Trước hết đo số file query thực sự đọc và xác định time range của workload.

### 3.2. Query file limit

InfluxDB 3 Core có --query-file-limit, giới hạn số Parquet files mà một query được phép truy cập. Default được tài liệu hóa là 432.

Với gen1-duration=10m, 432 file tương ứng tối đa khoảng 72 giờ trong trường hợp đơn giản. Thời lượng thực tế có thể thấp hơn tùy cách dữ liệu được ingest và phân chia file.

Ví dụ cấu hình:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --query-file-limit 432
~~~

Tăng query-file-limit cho phép query đọc nhiều file hơn, nhưng có các trade-off:
- Query có thể chậm hơn vì phải mở/đọc nhiều file.
- Tăng memory usage và query planning work.
- Có thể làm process bị OOM.
- Nếu dùng object storage, có thể tạo nhiều GET requests, tài liệu cảnh báo có thể lên tới hai GET cho mỗi file.

Khuyến nghị giữ default nếu chưa có bằng chứng rõ ràng. Nếu query cần đọc lịch sử dài, ưu tiên chia time range thành các truy vấn nhỏ hoặc dùng Enterprise compaction thay vì chỉ nâng giới hạn.

### 3.3. Enterprise Parquet compaction

Trong Enterprise Parquet engine, compactor có thể hợp nhất các Gen1 files thành các generation lớn hơn. Mục tiêu:
- Giảm số file phải mở khi query time range dài.
- Giảm metadata và object-store request overhead.
- Tổ chức lại dữ liệu để scan hiệu quả hơn.
- Hạn chế tình trạng file nhỏ tích tụ theo tốc độ ingest.

Compaction là hoạt động nền; nó cần CPU, memory, object-store bandwidth và I/O. Nếu ingest nhanh hơn tốc độ compaction, backlog có thể tăng và query lịch sử có thể bị ảnh hưởng.

Khi kiểm tra compaction:
- Theo dõi số lượng file từng generation.
- Theo dõi thời gian và throughput compaction.
- Kiểm tra object-store latency.
- Kiểm tra compactor CPU/memory và concurrency.
- Không tăng concurrency hoặc budget vượt khả năng RAM/object store.

Không áp dụng cấu hình compaction của Enterprise cho Core như thể Core có cùng compactor controls. Core và Enterprise có các khả năng quản lý storage khác nhau.

### 3.4. Upgraded storage engine của Enterprise không phải Parquet tuning

Enterprise upgraded storage engine dùng định dạng .pt và mô hình snapshot/Gen0/L1-L4 khác với Parquet engine.

Các option như:
- --snapshot-size
- --snapshot-duration
- --gen0-max-file-size
- --compactor-input-size-budget
- --l1-target-file-size đến --l4-target-file-size

thuộc upgraded storage engine và không phải tham số chỉnh kích thước Parquet Gen1. Nếu cluster Enterprise đang chạy upgraded engine, hãy dùng storage engine configuration reference thay vì sao chép gen1-duration hoặc Parquet compaction settings.

Với cluster Enterprise mới từ 3.11+, upgraded engine là mặc định. Cluster cũ vẫn có thể dùng Parquet cho đến khi được nâng cấp có chủ đích. Không chạy --upgrade-pacha-tree chỉ như một thao tác tuning thông thường; đây là quy trình migration storage engine cần backup, staging test và kế hoạch vận hành.

---

## 4. File cache: cache file Parquet trong RAM

### 4.1. File cache giải quyết vấn đề gì?

File cache giữ các data files thường xuyên được truy cập trong bộ nhớ để query không phải tải lại từ object store mỗi lần.

Phù hợp với:
- Dashboard tự refresh cùng time range.
- Truy vấn lặp lại trên các giờ/ngày gần đây.
- Nhiều người dùng xem cùng dữ liệu nóng.
- Workload có working set nhỏ hơn tổng dung lượng lịch sử.

Không nhất thiết phù hợp với:
- Query chủ yếu đọc dữ liệu lịch sử xa và ngẫu nhiên.
- Ingest-only node không phục vụ query.
- Working set lớn hơn nhiều so với RAM có thể cấp cho cache.
- Workload mà object store đã đủ nhanh và cache không tạo hit đáng kể.

### 4.2. file-cache-size

Trong InfluxDB 3 Core, --file-cache-size đặt tổng ngân sách memory cho data file cache. Có thể dùng dung lượng tuyệt đối hoặc phần trăm RAM; ví dụ 4gb hoặc 20%. Default Core được tài liệu hóa là 20%.

Ví dụ:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --file-cache-size 4GB
~~~

Tên trước 3.11 là --parquet-mem-cache-size.

Tăng cache size có thể giúp khi:
- Cache miss cao.
- Query lặp lại cùng file.
- Working set gần đây lớn hơn cache hiện tại.
- Object store latency là bottleneck.

Tăng cache size có thể gây:
- Ít RAM hơn cho execution memory pool.
- Ít RAM hơn cho queryable buffer và OS page cache.
- OOM hoặc swap nếu tổng memory budget vượt khả năng node.
- Hiệu quả thấp nếu query không lặp lại hoặc đọc dữ liệu ngẫu nhiên.

Không đặt cache ở mức cao nhất có thể. Đặt ngân sách cho toàn bộ memory consumers, sau đó benchmark.

### 4.3. file-cache-recency

--file-cache-recency xác định cửa sổ tuổi của dữ liệu được đưa vào file cache khi query truy cập. Trong InfluxDB 3 Core, default là 5h.

Ví dụ:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --file-cache-size 4GB \
  --file-cache-recency 24h
~~~

Tên trước 3.11 là --parquet-mem-cache-query-path-duration.

Cửa sổ dài hơn:
- Cho phép cache file cũ hơn.
- Có ích nếu dashboard thường đọc lại 24 giờ hoặc vài ngày gần đây.
- Có thể đẩy file nóng khác ra khỏi cache nếu ngân sách RAM không đổi.

Cửa sổ ngắn hơn:
- Tập trung RAM vào dữ liệu mới.
- Hợp với dashboard realtime và recent metrics.
- Không giúp nhiều cho truy vấn lịch sử xa.

Chọn recency theo phân phối query thực tế, không chỉ theo retention period. Nếu dữ liệu giữ một năm nhưng dashboard chỉ đọc 6 giờ gần đây, không cần cache toàn bộ một năm.

### 4.4. Tắt file cache trên ingest-only node

Nếu node chỉ ingest và không phục vụ query, file cache có thể chiếm RAM mà không tạo lợi ích. Trong InfluxDB 3 Enterprise node mode ingest, tài liệu hướng dẫn đặt --file-cache-size 0b hoặc --disable-file-cache.

Ví dụ:

~~~bash
influxdb3 serve \
  --node-id ingest01 \
  --mode ingest \
  --object-store s3 \
  --bucket telemetry-prod \
  --disable-file-cache
~~~

Tùy chọn này phải được đặt rõ ràng; không giả định --mode ingest tự động tắt cache trong mọi version.

---

## 5. Table index cache, Last Value Cache và Distinct Value Cache

File cache không phải cache duy nhất. InfluxDB 3 có các cache chuyên biệt phục vụ metadata và truy vấn dạng đặc thù.

| Cache | Nội dung | Workload được tăng tốc | Chi phí chính |
| --- | --- | --- | --- |
| File/data cache | Parquet data files trong RAM | Query lặp lại cùng file/time range | RAM theo working set |
| Table index cache | Metadata/index của table | Tìm table/index và xử lý query | RAM và concurrency |
| Last Value Cache (LVC) | N giá trị gần nhất theo series | Dashboard latest value, trạng thái hiện tại | Cardinality × số value |
| Distinct Value Cache (DVC) | Tổ hợp giá trị distinct của các cột | Dropdown filter, danh sách host/site/device | Số tổ hợp distinct và max age |

### 5.1. Table index cache

InfluxDB 3 Core có:
- --table-index-cache-max-entries, default 1000.
- --table-index-cache-concurrency-limit, default 8.

Các option này giới hạn số entry và concurrency của table index cache. Chỉ tăng khi có bằng chứng metadata/index lookup đang là bottleneck và số lượng table/schema thực tế yêu cầu thêm capacity.

Không nhầm table index cache với file cache. Tăng table-index entries không làm Parquet file được cache nhiều hơn.

### 5.2. Last Value Cache (LVC)

LVC lưu N giá trị mới nhất của một số field, được phân nhóm theo các key columns (thường là tag). Nó phù hợp với:
- Bảng trạng thái thiết bị.
- Dashboard hiển thị giá trị hiện tại.
- Truy vấn last known value cho mỗi host/sensor.
- Ứng dụng cần lấy vài điểm gần nhất thay vì scan time range dài.

Ví dụ schema home:
- Tags: room, wall.
- Fields: temp, hum, co.

Tạo LVC:

~~~bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 5 \
  --ttl 30mins \
  homeLastCache
~~~

Trong ví dụ:
- Mỗi tổ hợp room,wall là một series key của cache.
- Lưu tối đa 5 giá trị gần nhất.
- Cache chỉ giữ field temp, hum, co.
- TTL giới hạn tuổi dữ liệu cache.

Query LVC bằng SQL:

~~~sql
SELECT *
FROM last_cache('home', 'homeLastCache')
ORDER BY time DESC
~~~

InfluxQL không hỗ trợ hàm last_cache(). Sử dụng SQL để đọc LVC.

### 5.3. Tính memory footprint của LVC

Số row cần lưu xấp xỉ:

~~~text
key_column_cardinality × count = number_of_rows
~~~

Ví dụ:
- 500 host.
- 4 loại CPU hoặc interface.
- 10 giá trị gần nhất.

Ước lượng row count: 500 × 4 × 10 = 20.000 rows.

Nếu thêm tag request_id có hàng triệu giá trị, cardinality có thể tăng đột biến và cache trở nên tốn RAM. Chỉ dùng các key columns cần thiết cho truy vấn.

Khi tạo LVC:
- Chỉ chọn tags quan trọng để định danh series.
- Tránh nhiều key columns cardinality cao.
- Chọn count vừa đủ cho dashboard.
- Chọn TTL phù hợp với độ mới cần thiết.
- Cân nhắc value columns cố định hay tự động theo schema.

Nếu chỉ định --value-columns, các field mới tạo sau này sẽ không tự được thêm vào cache. Nếu bỏ qua option đó, các cột không phải key columns có thể được cache, bao gồm cột mới.

LVC là in-memory cache. Khi server dừng, cache bị flush; sau restart có thể có khoảng thời gian một số giá trị chưa có sẵn trong cache cho đến khi dữ liệu được nạp lại/ghi mới. Không dùng LVC làm nguồn dữ liệu bền vững hoặc thay thế Parquet.

### 5.4. Distinct Value Cache (DVC)

DVC giữ các tổ hợp giá trị distinct của một hoặc nhiều cột. Thường dùng cho tag columns như:
- host
- site
- device_type
- region

Ví dụ dashboard có dropdown chọn site, city và device. Thay vì quét toàn bộ table để tìm các giá trị distinct mỗi lần, có thể tạo DVC.

~~~bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --columns site,device_type \
  --max-cardinality 10000 \
  --max-age 24h \
  sensorFilters
~~~

Tham số:
- --columns: cột cần cache distinct, thường là tags nhưng có thể là string fields.
- --max-cardinality: giới hạn số tổ hợp distinct.
- --max-age: tuổi tối đa của giá trị cache.
- Tên cache là duy nhất trong table.

Query DVC bằng SQL:

~~~sql
SELECT *
FROM distinct_cache('sensor_readings', 'sensorFilters')
~~~

InfluxQL không hỗ trợ hàm distinct_cache().

### 5.5. Cardinality và giới hạn DVC

DVC lưu tổ hợp giá trị. Nếu chọn ba cột có cardinality lần lượt 100, 500 và 200, số tổ hợp lý thuyết có thể lên tới:

~~~text
100 × 500 × 200 = 10,000,000 combinations
~~~

Số tổ hợp thực tế có thể thấp hơn vì không phải mọi giá trị xuất hiện cùng nhau, nhưng cần dự trù theo dữ liệu thật.

Tăng max-cardinality:
- Có thể giữ nhiều giá trị hơn.
- Tăng memory footprint.
- Có thể làm truy vấn DVC nặng hơn.

Chỉ cache cột thực sự dùng trong filter. Không đưa field có giá trị gần như duy nhất cho từng event vào DVC nếu dashboard không cần.

### 5.6. Quản lý và kiểm tra cache

Xem danh sách LVC:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches
~~~

Xem danh sách DVC:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
~~~

Xóa cache không còn cần thiết:

~~~bash
influxdb3 delete last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  homeLastCache
~~~

~~~bash
influxdb3 delete distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  sensorFilters
~~~

Cache cần được quản lý như một resource:
- Có owner và mục đích.
- Có giới hạn cardinality/count.
- Có ngày review.
- Có query benchmark trước/sau.
- Xóa cache không còn được workload sử dụng.

---

## 6. Chọn object storage đúng yêu cầu

InfluxDB 3 dùng object storage để lưu Parquet files và, trong Core, object store còn là nguồn sự thật cho catalog state. Core hỗ trợ:
- file: local filesystem.
- s3: Amazon S3 và dịch vụ tương thích S3.
- google: Google Cloud Storage.
- azure: Azure Blob Storage.
- memory: không có persistence thực tế.
- memory-throttled: mô phỏng một phần độ trễ/throughput của cloud object store, không dùng làm nơi lưu bền vững.

### 6.1. Chọn storage theo môi trường

| Môi trường | Lựa chọn | Ghi chú |
| --- | --- | --- |
| Local development | file | Dữ liệu nằm trong data-dir |
| Unit/performance experiment không cần persistence | memory hoặc memory-throttled | Dữ liệu không được lưu bền vững |
| Production self-managed trên AWS | S3 | Tài liệu InfluxData dùng S3 làm reference object storage |
| Production trên GCP | GCS | Dùng service account và bucket |
| Production trên Azure | Azure Blob Storage | Dùng storage account và container/bucket theo hướng dẫn |
| S3-compatible storage | MinIO | Phải đáp ứng semantics nhất quán của object store |

Không dùng memory cho production cần durability. Không coi filesystem local là object storage phân tán hoặc thay thế HA.

### 6.2. Object store cần những consistency semantics nào?

InfluxDB 3 Core yêu cầu object store có ít nhất:

1. **Strong read-after-write consistency:** GET ngay sau PUT thành công phải trả object mới.
2. **Strong list-after-write consistency:** LIST ngay sau PUT thành công phải thấy key mới.
3. **Conditional PUT / PUT-if-not-exists:** nhiều request tạo cùng key phải được serialize; chỉ một request thành công, request còn lại nhận AlreadyExists.

Các semantics này quan trọng vì catalog write path dùng conditional PUT để tuần tự hóa catalog log writes, và các node cần thấy ngay write do node khác tạo.

Nếu backend không đáp ứng:
- Catalog có thể split-brain.
- Node startup có thể đọc trạng thái cũ.
- Có thể xuất hiện cảnh báo node state không mong muốn.
- Hành vi cluster không còn đáng tin cậy.

Không chọn object store chỉ dựa trên thông số throughput. Phải kiểm tra consistency contract và cách nhà cung cấp triển khai.

### 6.3. Amazon S3

S3 là reference object storage implementation mà InfluxDB 3 Core được xây dựng và kiểm thử cùng.

Cấu hình ví dụ dùng environment variables:

~~~bash
export INFLUXDB3_NODE_ID=node0
export INFLUXDB3_OBJECT_STORE=s3
export INFLUXDB3_BUCKET=influxdb3-prod
export AWS_DEFAULT_REGION=ap-southeast-1
export AWS_ACCESS_KEY_ID="$INFLUXDB3_S3_ACCESS_KEY"
export AWS_SECRET_ACCESS_KEY="$INFLUXDB3_S3_SECRET_KEY"

influxdb3 serve
~~~

Đây là ví dụ về cách truyền cấu hình. Trong production:
- Ưu tiên IAM role/temporary credentials hoặc credentials provider được hỗ trợ.
- Không commit access key/secret vào shell script.
- Giới hạn quyền IAM ở bucket/prefix cần thiết.
- Bật encryption at rest theo chính sách tổ chức.
- Dùng HTTPS.
- Theo dõi request latency, throttling, retry và lỗi authorization.
- Đặt lifecycle policy phù hợp với yêu cầu retention/backup; không tự xóa object mà InfluxDB còn tham chiếu.

### 6.4. Google Cloud Storage và Azure Blob Storage

Với GCS:
- Chỉ định --object-store google.
- Chỉ định bucket.
- Cấu hình service account theo hướng dẫn chính thức.
- Bảo đảm quyền đọc/ghi/list/delete cần thiết cho lifecycle của engine.

Với Azure:
- Chỉ định --object-store azure.
- Cấu hình storage account và access credentials.
- Bảo đảm endpoint và quyền container phù hợp.

Không trộn tham số credentials của S3 vào cấu hình GCS/Azure. Dùng tài liệu riêng cho provider và xác minh quyền thực tế bằng một instance thử nghiệm trước khi đưa dữ liệu production vào.

### 6.5. MinIO và S3-compatible storage

InfluxDB 3 Core kết nối MinIO qua S3-compatible API. MinIO deployment cần đáp ứng các consistency semantics giống object store mà Core yêu cầu.

Tài liệu InfluxData khuyến nghị:
- Dùng locally attached storage.
- Dùng filesystem có semantics POSIX mạnh như XFS.
- Tránh NFS-backed storage.
- Tránh topology nhiều MinIO instances cùng chia sẻ một backing volume nếu topology đó có thể vi phạm consistency semantics.

Không giả định mọi dịch vụ S3-compatible đều tương thích hoàn toàn. Kiểm thử conditional PUT, read-after-write và list-after-write trước khi triển khai.

### 6.6. Xác nhận object store sau khi cấu hình

Sau khi khởi động:
1. Xem log influxdb3 serve để xác nhận kết nối và catalog initialization thành công.
2. Kiểm tra bucket/prefix đã được tạo đúng.
3. Ghi một lượng dữ liệu test.
4. Query dữ liệu ngay sau write.
5. Restart node trong môi trường test và xác nhận catalog/data vẫn đọc được.
6. Theo dõi lỗi GET/PUT/LIST và request latency.
7. Xác nhận credential không xuất hiện trong log.

Không tự xóa hoặc sửa object trong bucket để dọn rác. Dữ liệu file có thể đang được catalog tham chiếu.

---

## 7. Tuning object store connection và request

InfluxDB 3 Core có các tham số network/object-store:

| Option | Mục đích | Default được tài liệu hóa |
| --- | --- | --- |
| --object-store-connection-limit | Giới hạn số kết nối tới network object store | 16 |
| --object-store-request-timeout | Timeout HTTP request tới object store | 30s |
| --object-store-max-retries | Số lần retry tối đa | Kiểm tra config reference của version |
| --object-store-retry-timeout | Tổng thời gian cho retry | Kiểm tra config reference của version |
| --object-store-http2-only | Ép dùng HTTP/2 | Tắt nếu không cấu hình |
| --object-store-tls-ca | CA PEM cho TLS tới object store | Không cấu hình nếu dùng CA công khai |

### 7.1. Connection limit

Tăng connection limit có thể giúp khi:
- Nhiều query đồng thời đọc nhiều Parquet files.
- Compaction và query cùng truy cập object store.
- Object store và network còn capacity.

Tăng connection limit có thể gây:
- Tăng request concurrency vượt quota.
- Throttling hoặc 503 từ provider.
- Tăng memory và socket usage.
- Làm object store contention nặng hơn.

Không đặt connection limit lớn chỉ vì giá trị mặc định có vẻ thấp. Kiểm tra latency, request queue, throttling và số query song song trước.

### 7.2. Request timeout và retry

Timeout quá ngắn làm request bình thường bị retry; timeout quá dài khiến query/write giữ tài nguyên khi object store đang lỗi.

Retry có thể cải thiện độ bền trước lỗi mạng tạm thời, nhưng retry quá nhiều làm tăng:
- Tổng thời gian request.
- Số request lặp.
- Áp lực lên provider khi đang throttling.
- Thời gian phục hồi backlog.

Chọn timeout/retry dựa trên latency distribution và retryable error của provider. Không retry vô hạn lỗi credential, bucket không tồn tại hoặc policy deny.

### 7.3. TLS và CA riêng

Nếu object store dùng private CA, cấu hình CA PEM bằng --object-store-tls-ca hoặc environment variable tương ứng. Không bật --object-store-tls-allow-insecure trong production; option này tắt certificate verification và chỉ nên dùng trong thử nghiệm.

### 7.4. Credentials và secret handling

Không truyền access key trực tiếp trong command history hoặc systemd unit file có quyền đọc rộng.

Ưu tiên:
- IAM role hoặc workload identity.
- Temporary credentials.
- Secret manager.
- File credentials có permission hạn chế.
- Rotation và audit định kỳ.

Đảm bảo service account chỉ có quyền cần thiết trên bucket/prefix, nhưng đủ quyền cho hoạt động tạo, đọc, list và quản lý file của engine.

---

## 8. Tối ưu query để giảm Parquet reads

Cache và object store chỉ giải quyết một phần hiệu năng. Query pattern quyết định engine phải mở bao nhiêu file và đọc bao nhiêu cột.

### 8.1. Luôn giới hạn time range

Ví dụ query không nên dùng cho dashboard thông thường:

~~~sql
SELECT *
FROM cpu
ORDER BY time DESC
LIMIT 100
~~~

Query này không có time predicate; engine có thể phải xem xét nhiều dữ liệu/file hơn cần thiết.

Ví dụ giới hạn time range và cột:

~~~sql
SELECT
  time,
  host,
  usage_user,
  usage_system
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
  AND host = 'app-01'
ORDER BY time DESC
LIMIT 1000
~~~

Time predicate giúp loại bỏ file/partition nằm ngoài khoảng cần đọc. Tag predicate giúp giảm số series/row. Chỉ chọn cột cần thiết giúp tận dụng columnar layout.

### 8.2. Tránh SELECT *

Parquet lưu dữ liệu theo cột. SELECT * buộc query lấy tất cả cột trong kết quả, kể cả khi dashboard chỉ cần một vài field.

Nên:
- Chọn rõ time, tag và field cần hiển thị.
- Không kéo payload/debug fields vào dashboard nếu không dùng.
- Chỉ truy vấn các field cần cho phép tính.
- Tách query tổng hợp khỏi query chi tiết khi mục tiêu khác nhau.

### 8.3. Filter sớm và có chọn lọc

Ưu tiên:
- Database/table cụ thể.
- Time range hẹp nhất đáp ứng yêu cầu.
- Tag predicates có độ chọn lọc tốt.
- Field predicates sau khi đã giới hạn time range.
- Aggregation theo cửa sổ phù hợp.

Ví dụ:

~~~sql
SELECT
  date_bin(INTERVAL '1 minute', time) AS minute,
  host,
  AVG(usage_user) AS avg_cpu
FROM cpu
WHERE time >= now() - INTERVAL '6 hours'
  AND host IN ('app-01', 'app-02')
GROUP BY 1, host
ORDER BY minute
~~~

Đây là query minh họa cho dashboard 6 giờ. Nếu dashboard chỉ hiển thị 15 phút gần nhất, giảm time range tương ứng.

### 8.4. Tránh query quá dài trong một request

Nếu một API cần xuất nhiều tháng dữ liệu:
- Chia theo ngày/tuần/tháng.
- Giới hạn concurrency của export jobs.
- Ghi output từng chunk.
- Retry chunk thất bại thay vì chạy lại toàn bộ export.
- Không tăng query-file-limit trước khi kiểm tra compaction và file layout.

Query nhỏ hơn có thể giảm peak memory và số object files mở cùng lúc.

### 8.5. Dùng cache chuyên biệt cho query lặp

- Dashboard latest state: cân nhắc LVC.
- Dropdown filter: cân nhắc DVC.
- Time-range query lặp: file cache.
- Query schema/metadata lặp: table index cache.

Không tạo cache cho mọi table theo mặc định. Tạo cache dựa trên query workload và đo trước/sau.

---

## 9. Đo hiệu năng và xác định bottleneck

Trước khi thay cấu hình, ghi baseline cho ít nhất một chu kỳ tải đại diện.

### 9.1. Các chỉ số nên theo dõi

| Nhóm | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Write | Points/second, write latency, rejected writes | Xác định ingest có bị nghẽn |
| WAL | Số file, flush latency, backlog | Kiểm tra write buffer/WAL persistence |
| Parquet | File count, file size distribution, gen1 age | Xác định file nhỏ hoặc compaction backlog |
| Query | P50/P95/P99 latency, timeout, rows read/returned | Xác định query scan quá nhiều |
| File cache | Hit/miss, eviction, memory usage | Đánh giá working set có vừa cache không |
| Object store | GET/PUT/LIST latency, 429/5xx, retry | Xác định storage/network bottleneck |
| Host | CPU per core, RAM, swap, disk I/O wait | Phát hiện thiếu tài nguyên hoặc thread imbalance |

Không dùng một cache hit rate đơn lẻ làm mục tiêu tối ưu. Query có thể vẫn chậm dù hit rate cao nếu đọc quá nhiều row; ngược lại query hiếm khi lặp có thể có hit rate thấp nhưng vẫn đáp ứng SLA.

### 9.2. Xem system tables

Trong các version hỗ trợ system tables, có thể kiểm tra file metadata và cache inventory bằng SQL:

~~~sql
SELECT *
FROM system.parquet_files
LIMIT 50
~~~

Xem các cache đã tạo:

~~~sql
SELECT *
FROM system.last_caches
~~~

~~~sql
SELECT *
FROM system.distinct_caches
~~~

Các system tables giúp quan sát trạng thái hiện tại. Đối chiếu với server logs và metrics bên ngoài khi cần lịch sử dài hạn.

### 9.3. Query telemetry

Trong InfluxDB 3 Enterprise, query telemetry endpoint cung cấp thông tin thực thi chi tiết, gồm:
- query_id
- execution_time_us
- Per-chunk statistics
- cache_stats
- file_stats

Ví dụ:

~~~bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

Dùng query_id để liên kết telemetry với query vừa chạy. Kiểm tra cache hit rates và file-level reads để xác định query có đọc quá nhiều file hay cache không hiệu quả.

Endpoint và fields có thể thay đổi theo version/edition; kiểm tra tài liệu API của server thực tế.

### 9.4. Đọc rows read so với rows returned

Với upgraded storage engine của Enterprise, tài liệu performance tuning đưa ra mốc tham khảo:
- Rows read/returned dưới 100:1 là tốt.
- Trên 1000:1 là dấu hiệu nên xem lại predicates.

Đây là hướng dẫn cho upgraded storage engine, không phải ngưỡng SLA chung cho mọi Core/Parquet workload. Dù vậy, tỷ lệ quá cao thường gợi ý query scan nhiều dữ liệu không cần thiết.

### 9.5. Benchmark có kiểm soát

Mỗi lần tuning:
1. Ghi lại version, storage engine và cấu hình hiện tại.
2. Chọn một tập query đại diện.
3. Đo baseline ở cùng thời gian dữ liệu và mức concurrency.
4. Thay một tham số.
5. Chạy lại cùng workload.
6. So sánh latency, memory, object requests, hit rate và write throughput.
7. Giữ thay đổi chỉ khi cải thiện chỉ số mục tiêu mà không làm xấu các chỉ số khác.

Không đổi đồng thời file-cache-size, query-file-limit, gen1-duration và object-store connection limit; nếu hiệu năng thay đổi sẽ khó xác định nguyên nhân.

---

## 10. Ví dụ cấu hình theo workload

Các giá trị dưới đây là ví dụ khởi đầu cho InfluxDB 3 Core Parquet engine, không phải sizing production áp dụng cho mọi máy.

### 10.1. Workload dashboard realtime

Đặc điểm:
- Dashboard liên tục đọc 15 phút đến 6 giờ gần nhất.
- Query lặp lại.
- Cần latency thấp.
- Có thể dùng LVC cho latest value và DVC cho dropdown.

Ví dụ:

~~~bash
influxdb3 serve \
  --node-id dashboard-node \
  --object-store s3 \
  --bucket telemetry-prod \
  --file-cache-size 4GB \
  --file-cache-recency 6h \
  --object-store-connection-limit 16
~~~

Chiến lược:
- Cache recent file trong cửa sổ gần với dashboard time range.
- Dùng LVC cho giá trị mới nhất nếu query thực sự cần last-N per series.
- Dùng DVC cho danh sách host/site/device.
- Không để dashboard chạy query toàn bộ lịch sử mỗi lần refresh.

### 10.2. Workload phân tích lịch sử

Đặc điểm:
- Query time range dài.
- Nhiều field và aggregation.
- Ít query lặp lại chính xác.
- Có thể cần Enterprise Parquet compaction.

Chiến lược:
- Chọn time range và cột cụ thể.
- Kiểm tra query-file-limit và số file thực tế.
- Dùng Enterprise Parquet compaction nếu có và phù hợp.
- Đừng tăng file cache quá mức nếu working set lịch sử quá lớn.
- Với Core, chia query dài thành time windows nếu chạm file limit.

### 10.3. Workload ingest-heavy

Đặc điểm:
- Telegraf agents gửi đồng thời.
- Query chủ yếu đọc dữ liệu mới.
- Object store nhận nhiều WAL/Parquet writes.

Chiến lược:
- Theo dõi write throughput, WAL flush và object-store latency.
- Đảm bảo query execution memory pool đủ cho Parquet persistence.
- Trên node không phục vụ query, tránh cấp file cache không cần thiết.
- Kiểm tra object-store throttling và retry.
- Không giảm WAL flush interval nếu chưa đo chi phí I/O và write latency.

### 10.4. Workload mixed

Đặc điểm:
- Có ingest liên tục.
- Dashboard realtime.
- Truy vấn lịch sử định kỳ.

Chiến lược:
- Bắt đầu với file cache mặc định.
- Xác định recent working set và query distribution.
- Dùng LVC/DVC cho query pattern lặp có tính đặc thù.
- Giới hạn query concurrency và export jobs.
- Benchmark cả peak ingest lẫn peak dashboard traffic.

---

## 11. Bài thực hành: Tối ưu dashboard sensor với Parquet và cache

Giả sử hệ thống có:
- 2.000 sensor.
- Mỗi sensor gửi nhiệt độ/độ ẩm mỗi 10 giây.
- Dashboard hiển thị giá trị hiện tại theo sensor.
- Dropdown lọc theo site và device_type.
- Dashboard thường xem 6 giờ gần nhất.
- InfluxDB 3 Core dùng S3 làm object store.

### Bước 1 — Xác nhận dữ liệu và schema

Ví dụ Line Protocol:

~~~text
sensor_readings,site=warehouse-a,device_type=temperature,device_id=sensor-001 temp=27.4,humidity=62.1 1796630400000000000
~~~

Đảm bảo:
- site, device_type, device_id là tag columns.
- temp, humidity là numeric fields.
- Timestamp được gửi đúng precision.
- Không đưa request ID hoặc giá trị thay đổi liên tục vào tag nếu không cần cho filter.

### Bước 2 — Cấu hình file cache

Bắt đầu với 4GB và 6 giờ recency trong môi trường benchmark:

~~~bash
influxdb3 serve \
  --node-id sensor-node \
  --object-store s3 \
  --bucket sensor-prod \
  --file-cache-size 4GB \
  --file-cache-recency 6h
~~~

Đo query latency và memory. Nếu dashboard working set lớn hơn, tăng từng bước; nếu query ít lặp, giảm cache để dành RAM cho execution memory.

### Bước 3 — Tạo LVC cho latest values

~~~bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --key-columns device_id \
  --value-columns temp,humidity \
  --count 1 \
  --ttl 5mins \
  sensorLatest
~~~

Query:

~~~sql
SELECT *
FROM last_cache('sensor_readings', 'sensorLatest')
~~~

Đối chiếu kết quả với query trực tiếp trên time series. Nếu cache thiếu series do thiết bị lâu không gửi, kiểm tra TTL và semantics của cache.

### Bước 4 — Tạo DVC cho dropdown

~~~bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --columns site,device_type \
  --max-cardinality 1000 \
  --max-age 24h \
  sensorFilters
~~~

Query:

~~~sql
SELECT *
FROM distinct_cache('sensor_readings', 'sensorFilters')
~~~

### Bước 5 — Viết query dashboard có time predicate

~~~sql
SELECT
  time,
  device_id,
  temp,
  humidity
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND site = 'warehouse-a'
ORDER BY time DESC
LIMIT 5000
~~~

Không dùng SELECT * nếu chỉ cần hai field. Đo query telemetry nếu version/edition hỗ trợ.

### Bước 6 — Đo trước và sau

Ghi lại:
- P50/P95 query latency.
- Số file Parquet được đọc.
- File cache hit/miss.
- Object-store GET latency và request count.
- RAM sử dụng.
- LVC/DVC memory footprint.
- Query rows read/returned.

Nếu LVC/DVC làm query nhanh hơn nhưng RAM tăng quá nhiều, giảm key columns/count/max-cardinality hoặc xóa cache không cần thiết.

### Bước 7 — Kiểm thử sau restart

Restart trong môi trường test:
- Kiểm tra file cache được làm nóng lại qua query.
- Kiểm tra LVC/DVC có dữ liệu sau quá trình load/rebuild.
- Xác nhận dashboard không phụ thuộc cache như nguồn dữ liệu duy nhất.
- So sánh kết quả cache với dữ liệu Parquet/object store.

### Tiêu chí hoàn thành

- [ ] Phân biệt Core Parquet engine với Enterprise upgraded .pt engine.
- [ ] Hiểu write buffer, WAL, queryable buffer và Parquet persistence.
- [ ] Biết ý nghĩa của gen1-duration và query-file-limit.
- [ ] Phân biệt file cache, table index cache, LVC và DVC.
- [ ] Tính được LVC cardinality × count.
- [ ] Chọn DVC columns và max-cardinality phù hợp.
- [ ] Biết LVC/DVC dùng SQL cache functions.
- [ ] Chọn object store đáp ứng consistency semantics.
- [ ] Cấu hình credentials bằng secret/environment, không hard-code.
- [ ] Biết giới hạn tuning object-store connections/retries.
- [ ] Dùng time predicates và explicit column selection.
- [ ] Đọc system.parquet_files và cache inventories khi được hỗ trợ.
- [ ] Đo query telemetry và benchmark trước/sau.
- [ ] Không áp dụng Parquet flags vào Enterprise upgraded storage engine.

---

## 12. Sự cố thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Query dashboard chậm dù dữ liệu mới | File cache chưa warm hoặc query không giới hạn time range | Thêm time predicate, đo cache hit/miss |
| Query lịch sử bị query-file-limit | Quá nhiều Parquet files trong time range | Chia query theo time windows; đánh giá Enterprise compaction |
| Tăng query-file-limit làm OOM | Query mở quá nhiều file và dùng nhiều memory | Trả limit về mức hợp lý, chia nhỏ query |
| File cache hit thấp | Cache quá nhỏ, recency quá ngắn hoặc truy cập ngẫu nhiên | Đo working set rồi chỉnh size/recency từng bước |
| File cache tăng nhưng latency không đổi | Bottleneck nằm ở query scan, DataFusion hoặc object store | Xem file_stats và query execution profile |
| DVC dùng quá nhiều RAM | Chọn nhiều cột cardinality cao hoặc max-cardinality lớn | Giảm columns và max-cardinality |
| LVC không đáp ứng latest query | Key columns không khớp series hoặc count/TTL quá thấp | Thiết kế lại key columns, count và TTL |
| Sau restart cache thiếu dữ liệu | In-memory cache đang warm/reload hoặc cache chỉ nhận write mới trong giai đoạn phục hồi | Query dữ liệu gốc và chờ cache warm; không dùng cache làm nguồn bền vững |
| Object store trả 429/503 | Request concurrency/quota hoặc provider throttling | Kiểm tra connection limit, retry và provider metrics |
| Catalog/node state bất thường | Object store không đáp ứng strong consistency/conditional PUT | Xác minh backend semantics, không dùng topology không được hỗ trợ |
| MinIO mất ổn định | NFS/shared backing volume vi phạm consistency assumptions | Dùng locally attached POSIX-strong filesystem theo khuyến nghị |
| Enterprise flags không có tác dụng | Cluster đang dùng upgraded engine thay vì Parquet | Xác nhận storage engine và dùng đúng config reference |
| Cache budget gây query failure trên upgraded Enterprise | Cache hard limit không đủ cho file và concurrent queries | Tăng budget có tính đến RAM hoặc giảm concurrency/working set |
| Compaction backlog tăng | Compactor budget hoặc object-store latency không đáp ứng ingest | Theo dõi file count, compactor và object-store metrics |

---

## 13. Checklist production

### Engine và version

- [ ] Đã xác nhận Core hay Enterprise.
- [ ] Đã xác nhận Parquet engine hay upgraded .pt engine.
- [ ] Đã xác nhận version và tên option đúng.
- [ ] Không trộn Parquet compaction options với upgraded storage engine options.
- [ ] Có staging benchmark trước thay đổi lớn.

### Parquet và query

- [ ] Time range query được giới hạn rõ.
- [ ] Chỉ chọn các cột cần thiết.
- [ ] Query-file-limit không bị tăng chỉ để né query scan dài.
- [ ] Theo dõi số lượng file và file size distribution.
- [ ] Enterprise compaction không bị backlog kéo dài.
- [ ] Export/backfill được chia thành các window hợp lý.

### Cache

- [ ] File cache size nằm trong memory budget tổng.
- [ ] File-cache-recency phản ánh recent working set.
- [ ] Ingest-only node không giữ cache không cần thiết.
- [ ] LVC chỉ cache field và key columns cần thiết.
- [ ] LVC count/TTL phù hợp query.
- [ ] DVC columns/max-cardinality/max-age được giới hạn.
- [ ] Có theo dõi memory và cache hit/miss.
- [ ] Cache không bị dùng làm nguồn dữ liệu bền vững.

### Object storage

- [ ] Provider đáp ứng strong read-after-write.
- [ ] Provider đáp ứng strong list-after-write.
- [ ] Provider hỗ trợ conditional PUT semantics.
- [ ] Bucket/prefix và IAM permissions được giới hạn.
- [ ] Credentials không hard-code.
- [ ] TLS và CA được cấu hình đúng.
- [ ] Connection limit, timeout và retry dựa trên metrics.
- [ ] Không tự sửa/xóa file mà catalog còn tham chiếu.
- [ ] MinIO không dùng NFS/shared backing topology không được khuyến nghị.

### Monitoring và thay đổi cấu hình

- [ ] Có baseline write throughput và query latency.
- [ ] Có object-store latency/request metrics.
- [ ] Có cache/file read telemetry khi version hỗ trợ.
- [ ] Có cảnh báo OOM, swap, WAL/file backlog và object-store errors.
- [ ] Mỗi lần chỉ thay một nhóm tham số.
- [ ] Có ghi lại cấu hình trước/sau và kết quả benchmark.
- [ ] Có kế hoạch rollback hoặc khôi phục cấu hình đã biết tốt.

**Ghi nhớ:** Parquet, cache và object storage là ba phần liên quan nhưng giải quyết ba vấn đề khác nhau. Parquet quyết định cách dữ liệu được tổ chức và đọc; cache giữ working set nóng để giảm object-store reads; object store cung cấp nơi lưu bền vững và semantics nhất quán cho catalog/data. Luôn xác nhận storage engine và version trước khi chỉnh tham số, đo bottleneck bằng query/file/cache telemetry, rồi thay từng option có kiểm chứng.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Data durability and write path](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — write buffer, WAL, queryable buffer, Parquet persistence và in-memory file cache.
2. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — object store, gen1-duration, query-file-limit, file cache và các cache options.
3. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — S3/GCS/Azure/MinIO và consistency requirements.
4. [InfluxDB 3 Core — Use Amazon S3](https://docs.influxdata.com/influxdb3/core/object-storage/s3/) — S3 reference implementation và yêu cầu object store.
5. [InfluxDB 3 Core — Use MinIO](https://docs.influxdata.com/influxdb3/core/object-storage/minio/) — S3-compatible API, locally attached storage và các topology cần tránh.
6. [InfluxDB 3 Core — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/) — key columns, value count, TTL, memory và query last_cache().
7. [InfluxDB 3 Core — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/) — columns, max-cardinality, max-age và query distinct_cache().
8. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/) — khác biệt Parquet engine và upgraded .pt engine, upgrade/migration.
9. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — file cache, snapshot, Gen0, compactor và L1-L4 options.
10. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — baseline, query/cache metrics, object-store latency và tuning workflow.
11. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — system tables, query telemetry, cache_stats và file_stats.
12. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — mốc storage engine upgraded mặc định từ 3.11+ và thay đổi version.
13. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — DATE_BIN, time windows và date functions.
