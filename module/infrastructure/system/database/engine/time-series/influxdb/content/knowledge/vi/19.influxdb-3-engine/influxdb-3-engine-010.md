# Compaction, chỉ mục và truy vấn lịch sử trong Enterprise theo phiên bản

> **Chương:** Bộ máy InfluxDB 3. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học tập trung vào InfluxDB 3 Enterprise: compaction tổ chức dữ liệu theo các thế hệ, index giúp truy vấn bỏ qua file không liên quan, và query engine đọc dữ liệu lịch sử từ object storage/cache. Điểm quan trọng nhất là phải nhận diện đúng storage engine mà cluster đang chạy. Enterprise có hai đường lưu trữ cần phân biệt: Parquet engine cũ và upgraded storage engine dùng file `.pt`. Chúng có vòng đời compaction, index, cleanup, system tables và cách theo dõi khác nhau.

**Mốc tài liệu:** nội dung đối chiếu tài liệu InfluxDB 3 Enterprise hiện hành, trong đó release notes đã có 3.12.3. Tính năng và tên option có thể thay đổi theo minor/patch release; khi vận hành phải xác nhận `influxdb3 --version`, storage mode được ghi trong catalog và cấu hình hiệu lực của từng node.

## 1. Mục tiêu và phạm vi

Một cluster time-series có thể nhận dữ liệu liên tục nhưng vẫn phải phục vụ truy vấn trên nhiều tháng hoặc nhiều năm. Nếu mỗi lần query đều phải mở mọi file trong object storage, chi phí đọc và thời gian phản hồi sẽ tăng mạnh. InfluxDB 3 Enterprise giải quyết bài toán bằng cách:

- Ghi dữ liệu mới vào WAL và vùng dữ liệu có thể query.
- Định kỳ gom, sắp xếp, nén và tổ chức file qua compaction.
- Tạo index để xác định file hoặc run set nào có thể chứa dữ liệu cần tìm.
- Giữ file nóng trong cache để giảm lượt đọc object storage.
- Cung cấp các bảng `system.*`, metrics và query telemetry để quan sát compaction/index/query.

Sau bài này, người học có thể:

1. Nhận diện Parquet engine và upgraded storage engine theo phiên bản và trạng thái cluster.
2. Mô tả vòng đời Gen1, Gen2+ và file index trong Parquet engine.
3. Phân biệt custom file index với run-set index của upgraded storage engine.
4. Giải thích compaction theo thế hệ, time window, run set và mục tiêu của từng tầng.
5. Truy vấn dữ liệu lịch sử và hiểu cách time predicate, file index, cache và retention tác động đến query.
6. Kiểm tra trạng thái file/compaction bằng đúng system tables cho từng engine.
7. Hiểu Gen1 cleanup, hybrid query khi migration và các rủi ro tương thích khi nâng cấp.
8. Chẩn đoán compaction backlog, cache pressure, index quá lớn và query lịch sử chậm.

**Phạm vi:** bài nói về InfluxDB 3 Enterprise. InfluxDB 3 Core dùng Parquet engine và có giới hạn query time range khoảng 72 giờ; không áp dụng giới hạn Core này một cách máy móc cho Enterprise. Tài liệu Enterprise mô tả truy vấn theo time bounds nhưng không nêu cùng một giới hạn cố định 72 giờ. Khả năng truy vấn thực tế vẫn phụ thuộc retention, dữ liệu còn tồn tại, tài nguyên, object storage, cache và cấu hình cluster.

## 2. Vì sao compaction và index quan trọng với dữ liệu lịch sử?

### 2.1. Từ nhiều lần ghi nhỏ đến file có tổ chức

Telegraf, ứng dụng hoặc thiết bị có thể ghi point liên tục. Các đợt ghi nhỏ tạo ra nhiều file và nhiều đoạn dữ liệu theo thời gian. Nếu để nguyên:

- Query một ngày có thể phải mở quá nhiều file nhỏ.
- Query một sensor có thể đọc những file chứa sensor khác.
- Metadata file và index tăng, làm startup và planning tốn bộ nhớ.
- Object storage phát sinh nhiều request nhỏ.
- Backfill hoặc ghi đến muộn có thể tạo file chồng lấn với dữ liệu đã lưu.

Compaction hợp nhất các file đầu vào thành file lớn hơn, sắp xếp và tổ chức lại dữ liệu. Index lưu thông tin cần thiết để engine biết file nào có thể chứa giá trị cần truy vấn. Compaction và index vì vậy có quan hệ trực tiếp: compaction tạo ra các đơn vị lưu trữ phù hợp hơn, còn index giúp query tìm và bỏ qua các đơn vị đó.

### 2.2. Compaction không phải retention

Hai cơ chế có mục tiêu khác nhau:

| Cơ chế | Mục tiêu | Kết quả |
| --- | --- | --- |
| Compaction | Tổ chức, hợp nhất, sắp xếp và tối ưu file | Dữ liệu được chuyển sang generation/run set khác; số file và cách đọc thay đổi |
| Indexing | Giúp xác định file có thể chứa dữ liệu phù hợp | Query có thể bỏ qua file không liên quan |
| Retention | Ngừng phục vụ và xóa dữ liệu đã hết hạn | Dữ liệu quá thời hạn retention không còn được trả về |
| Cleanup | Thu hồi file cũ/orphan đã an toàn để xóa | Giảm dung lượng object storage |

Không dùng cleanup để thay retention, không dùng compaction để thay backup và không xóa file thủ công chỉ vì thấy một generation đã có bản compact mới.

### 2.3. Hai engine, hai mô hình nội bộ

InfluxDB 3 Enterprise hiện có hai storage engine:

1. **Legacy Parquet engine:** các đợt ghi được persist thành Parquet Gen1, sau đó compactor tạo các generation cao hơn. File index gắn với các generation đã compact.
2. **Upgraded storage engine:** ghi vào WAL, tạo snapshot và Gen0, sau đó compaction đưa dữ liệu vào các run set/file `.pt`; engine có run-set index và file cache riêng.

Hai engine vẫn dùng cùng mô hình database/table/time-series và cùng query languages SQL/InfluxQL, nhưng tên file, generation, system tables, compaction options và index lifecycle không giống nhau.

## 3. Xác định storage engine theo phiên bản

### 3.1. Quy tắc mặc định từ InfluxDB 3.11

| Cluster | Storage engine |
| --- | --- |
| Cluster mới tạo trên Enterprise 3.11+ | Upgraded storage engine mặc định |
| Cluster đã bắt đầu trên 3.10 hoặc cũ hơn, chưa migration | Tiếp tục dùng legacy Parquet engine |
| Cluster cũ đã chạy migration bằng `--upgrade-pacha-tree` | Upgraded storage engine; trong thời gian chuyển đổi có hybrid query |
| InfluxDB 3 Core | Parquet engine; không có upgraded storage engine của Enterprise |

Nâng binary lên 3.11+ không tự chuyển một cluster Parquet cũ. Storage mode được lưu trong catalog; mode đã lưu quyết định engine khi khởi động.

### 3.2. Xác nhận version trước khi đọc cấu hình

Chạy trên node:

~~~bash
influxdb3 --version
~~~

Ghi lại version của từng node, không chỉ node đang nhận query. Trong cluster, các node phải được nâng cấp theo quy trình tương thích. Một số option xuất hiện trong `--help-all` nhưng chỉ áp dụng cho Parquet engine; một số option khác chỉ áp dụng cho upgraded engine.

### 3.3. Nhận biết option thuộc engine nào

Tài liệu cấu hình phân loại rõ:

- Các option `compaction-*` và `gen1-*` là của Parquet engine, dành cho cluster bắt đầu trên 3.10 hoặc cũ hơn và chưa chạy storage engine upgrade.
- Các option snapshot, Gen0, file cache, compactor và run-set level mới thuộc upgraded storage engine.
- Các option dùng chung có thể đã đổi tên từ 3.11; prefix `pt-` cũ đã bị loại khỏi tên option mới.

Không sao chép nguyên cấu hình compactor từ một cluster khác nếu chưa xác định engine và version. Server có thể bỏ qua option không áp dụng và ghi cảnh báo khi khởi động.

## 4. Legacy Parquet engine: từ Gen1 đến các generation đã compact

### 4.1. Gen1 là dữ liệu mới được persist

Trong Parquet engine, dữ liệu được persist thành các file Parquet ban đầu, gọi là **Gen1**. `--gen1-duration` quyết định khoảng thời gian mà các file Gen1 được tổ chức theo; tài liệu hiện hành hỗ trợ `1m`, `5m` và `10m`, mặc định `10m`.

Gen1 là lớp file chưa được compactor hợp nhất vào các generation sau. Query vẫn có thể đọc dữ liệu Gen1, nhưng Gen1 chưa có file index như các generation đã compact. Vì vậy, một truy vấn lịch sử chạm nhiều Gen1 file có thể tốn nhiều lượt mở/đọc file hơn.

### 4.2. Gen2 và các generation tiếp theo

Compactor đọc các file đầu vào, sắp xếp/ghép chúng và ghi các generation tiếp theo. Theo tài liệu file index:

- Gen1: chưa compact, chưa có file index.
- Gen2 trở đi: dữ liệu đã compact và được index.

Index cho phép query engine xác định file có thể chứa giá trị theo `time` và các cột được index. Nếu predicate không thể khớp với file, engine có thể bỏ qua file đó.

### 4.3. Các tầng compaction của Parquet engine

Parquet engine sử dụng các tầng generation để gom dữ liệu qua các khoảng thời gian lớn dần. Những option thường gặp gồm:

| Option | Ý nghĩa |
| --- | --- |
| `--gen1-duration` | Độ dài cửa sổ file Gen1; hỗ trợ 1m, 5m, 10m |
| `--compaction-gen2-duration` | Độ dài tầng compaction đầu tiên (Gen2); mặc định 20m và không nên nhỏ hơn Gen1 duration |
| `--compaction-multipliers` | Các hệ số xác định độ dài những tầng compaction kế tiếp |
| `--compaction-check-interval` | Chu kỳ kiểm tra công việc compaction; mặc định 10s |
| `--compaction-cleanup-wait` | Thời gian chờ trước khi xóa file đã được đánh dấu cần xóa trong compaction; mặc định 1h |

`--compaction-multipliers` có default `3,4,6,5` trong tài liệu cấu hình hiện hành. Đây là cấu hình riêng của Parquet engine; không suy luận rằng các giá trị này là chính sách của upgraded storage engine.

### 4.4. Compaction không đồng nghĩa xóa Gen1

Trong legacy Parquet engine, compaction có thể đã hợp nhất dữ liệu Gen1 vào các generation cao hơn nhưng vẫn để file Gen1 trong object storage. Các file đó tiếp tục chiếm dung lượng cho tới khi chạy Gen1 cleanup.

Đây là hành vi có chủ đích để cleanup chỉ xóa những file đã được xác nhận an toàn. `--compaction-cleanup-wait` không điều khiển Gen1 cleanup; restart node cũng không tự xóa các Gen1 file cũ.

## 5. File index của Parquet engine

### 5.1. Index làm gì?

File index giúp query engine tìm nhanh vị trí vật lý của các file có thể chứa dữ liệu cần truy vấn. Nó không phải index TSI của InfluxDB 1.x và cũng không phải index từng giá trị field theo kiểu B-tree của một RDBMS.

Mặc định, Parquet engine index theo primary key của InfluxDB 3: cột `time` và các cột tag. Khi query có điều kiện trên những cột này, engine có thể dùng metadata index để bỏ qua file không có khả năng chứa giá trị phù hợp.

### 5.2. Custom file index

Nếu schema có nhiều tag nhưng ứng dụng chỉ truy vấn theo một vài chiều, có thể định nghĩa index tùy chỉnh ở cấp database hoặc table. File index hỗ trợ các cột kiểu string, gồm cả tag và field.

Ví dụ table `wind_data` có các cột `country`, `state_province`, `county`, `city`, `postal_code`, nhưng dashboard chủ yếu lọc theo `country` và `city`. Có thể tạo custom file index:

~~~bash
influxdb3 create file_index \
  --database example-db \
  --table wind_data \
  country,city
~~~

Lệnh minh họa dùng CLI và token/quyền phù hợp của môi trường. Chọn các cột dựa trên predicate thực tế, không chọn mọi cột chỉ vì có thể index.

Xóa custom index để quay về chiến lược mặc định:

~~~bash
influxdb3 delete file_index \
  --database example-db \
  --table wind_data
~~~

### 5.3. Đánh đổi khi index nhiều cột

Index thêm cột có thể cải thiện query chọn lọc, nhất là query một series hoặc một nhóm tag nhỏ. Nhưng index cũng có chi phí:

- Compaction phải xây dựng và ghi thêm metadata index.
- Index lớn hơn cần nhiều dung lượng object storage và bộ nhớ khi load.
- Startup/query node có thể tốn thêm thời gian để đọc index.
- Index trên cột ít được lọc có thể tốn chi phí nhưng không cải thiện query.

Chiến lược hợp lý là giữ `time` và các cột tag/string thực sự xuất hiện trong workload lọc. Hãy so sánh query telemetry trước/sau khi đổi chiến lược.

### 5.4. Generation chưa có index và predicate không được index

Gen1 không có file index, vì vậy query có thể phải kiểm tra nhiều Gen1 file hơn. Với Gen2+:

- Predicate trên cột được index có thể loại bỏ file không liên quan.
- Predicate trên cột không nằm trong file index có thể cần scan nhiều file hơn.
- Một table có thể có generation được index theo các bộ cột khác nhau sau khi custom index thay đổi.

Các release mới ghi nhận bộ cột đã index theo từng generation. Nếu query lọc trên cột chỉ có trong index của một số generation, engine phải scan những generation còn lại thay vì bỏ qua chúng. Đây là cơ chế bảo vệ tính đầy đủ của kết quả; không diễn giải việc thiếu index là bằng chứng dữ liệu không tồn tại.

### 5.5. Bỏ qua file index khi index quá lớn

Parquet engine có option `--compacted-data-skip-file-index`. Khi bật, node load dữ liệu compacted mà không materialize file index vào RAM. Query vẫn đúng, nhưng không thể prune xuống một tập file theo index và phải scan mọi file trong time range phù hợp; pruning theo generation/time vẫn còn.

Đây là phương án giảm memory footprint khi index quá lớn khiến node không khởi động được, đồng thời chấp nhận query chậm hơn. Không bật chỉ để chữa một query chậm khi chưa đo RAM và file access.

Từ 3.11.5, node chỉ chạy ingest tự bỏ qua index vì không thực hiện query pruning. Từ 3.12.1, chỉ node có query mode mới load file index của Parquet engine; node ingest/compact không cần load index cho query và log `compacted-data file index not loaded`.

## 6. Truy vấn lịch sử trên Parquet engine

### 6.1. Dữ liệu lịch sử được đọc qua time predicate

Enterprise hỗ trợ truy vấn SQL/InfluxQL với mốc thời gian tương đối hoặc tuyệt đối. Ví dụ truy vấn dữ liệu cũ trong một ngày:

~~~sql
SELECT
  time,
  host,
  usage_user,
  usage_system
FROM cpu
WHERE
  time >= '2025-04-01T00:00:00Z'
  AND time < '2025-04-02T00:00:00Z'
  AND host = 'api-01'
ORDER BY time;
~~~

Time predicate giúp chọn đúng cửa sổ/shard và giảm số file cần xét. Tag predicate như `host='api-01'` có thể tận dụng file index nếu cột được index. Luôn dùng khoảng thời gian rõ ràng cho truy vấn lịch sử; không query toàn table nếu chỉ cần một ngày.

### 6.2. Enterprise và giới hạn query 72 giờ của Core

Tài liệu InfluxDB 3 Core nêu giới hạn query time range khoảng 72 giờ, áp dụng cho dữ liệu mới lẫn dữ liệu lịch sử. Trang query của Enterprise mô tả time boundaries tuyệt đối/tương đối nhưng không công bố cùng giới hạn cố định này.

Vì vậy:

- Không dùng quy tắc 72 giờ của Core để kết luận Enterprise không thể truy vấn dữ liệu cũ hơn.
- Cũng không hiểu điều đó thành cam kết rằng một query nhiều năm luôn chạy nhanh hoặc không có giới hạn tài nguyên.
- Trên Enterprise, khả năng truy vấn phụ thuộc dữ liệu còn trong retention, index, object storage, cache, concurrency và tài nguyên query node.

### 6.3. Query đi qua Gen1 và compacted generations

Trên Parquet engine, query có thể cần đọc:

1. Dữ liệu mới trong WAL/queryable buffer.
2. Gen1 file chưa được compaction.
3. Các generation đã compact (Gen2 trở lên).

Với dữ liệu đã compact, file index giúp bỏ qua file không liên quan. Với Gen1, không có file index nên việc đọc có thể tốn nhiều I/O hơn. Khi compactor đã hợp nhất Gen1 vào generation cao hơn, query đọc các generation đã compact; Gen1 file cũ vẫn có thể còn trong object storage cho tới khi cleanup.

### 6.4. Cache và dữ liệu lịch sử lạnh

Parquet engine có in-memory file cache để giảm số lần đọc object storage. `--file-cache-recency` quyết định khoảng tuổi dữ liệu đủ điều kiện cache khi được query; mặc định tài liệu hiện hành là `3d`.

Nếu query thường xuyên truy cập dữ liệu 30 ngày trước, cache recency 3 ngày sẽ không giữ các file lịch sử đó theo cùng chính sách với dữ liệu gần đây. Hãy cân nhắc workload và bộ nhớ trước khi tăng recency. Cache không thay index: index giúp chọn file; cache giúp giảm chi phí đọc file đã chọn.

### 6.5. Query khi file index bị bỏ qua

Nếu bật `--compacted-data-skip-file-index`, time range vẫn giúp giới hạn phạm vi generation/file theo thời gian, nhưng query không thể dùng file index để prune theo các cột được index. Điều này có thể khiến một truy vấn một host đọc nhiều file hơn dù kết quả chỉ có vài dòng.

Nếu bật option này để node khởi động, cần đo lại latency và object-store bytes read cho các query lịch sử quan trọng. Cân nhắc tăng RAM hoặc tối ưu custom index trước khi coi scan toàn bộ là trạng thái vận hành bình thường.

## 7. Gen1 cleanup trên legacy Parquet engine

### 7.1. Khi nào cần cleanup?

Gen1 cleanup áp dụng cho cluster Enterprise dùng legacy Parquet engine. Compaction không tự xóa Gen1 Parquet file sau khi đã merge dữ liệu của chúng vào generation cao hơn. Các file Gen1 vẫn chiếm object storage cho đến khi cleanup endpoint xóa chúng.

Endpoint Gen1 cleanup có từ InfluxDB 3 Enterprise 3.9.0. Cluster đã dùng upgraded storage engine không cần quy trình này.

### 7.2. Cleanup chỉ xóa file đã được compact an toàn

Cleanup đọc snapshot của từng ingest node để xác định Gen1 file đã được compactor hợp nhất vào generation sau. Nó giữ lại:

- Gen1 file mà compactor chưa compact.
- File thuộc snapshot mới nhất compactor đã xử lý và các snapshot mới hơn.
- Snapshot được persist gần đây hơn `min_age`.

Query đọc dữ liệu từ các generation đã compact, nên xóa Gen1 file đủ điều kiện thu hồi dung lượng mà không làm thay đổi kết quả query. Không tự xóa Gen1 file hoặc snapshot trong object storage; chỉ endpoint mới có đủ metadata để xác định file an toàn.

### 7.3. Gọi endpoint và hiểu phản hồi

Gửi POST tới từng ingest node:

~~~bash
curl --request POST \
  "http://INGEST_NODE:8181/api/v3/configure/gen1_cleanup?min_age=24h" \
  --header "Authorization: Bearer ADMIN_TOKEN"
~~~

Các tham số:

| Tham số | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `min_age` | `24h` | Bỏ qua snapshot được persist gần đây hơn khoảng thời gian này; không phải retention |
| `batch_size` | `500` | Số snapshot tối đa xử lý trong một request |
| `concurrency` | `10` | Số lượt xóa file đồng thời tối đa |

Phản hồi `202 Accepted` chỉ xác nhận cleanup đã bắt đầu hoặc đang chạy; không xác nhận đã hoàn tất. Theo dõi log `Gen1 cleanup finished` hoặc `Gen1 cleanup: no eligible files found`. Với backlog lớn, gọi lại sau khi lượt trước hoàn tất; có thể lập lịch định kỳ.

### 7.4. Kiểm tra Gen1 và compacted generations

Trên Parquet engine:

- `system.parquet_files` liệt kê Gen1 file mà node đang theo dõi, gồm cả file đã compact nhưng chưa cleanup.
- `system.compacted_data` liệt kê compacted files/generations; query bảng này phải lọc theo `table_name`.

Ví dụ xem số file và dung lượng theo generation:

~~~sql
SELECT
  generation_level,
  COUNT(*) AS files,
  SUM(parquet_size_bytes) AS bytes,
  SUM(parquet_row_count) AS rows
FROM system.compacted_data
WHERE table_name = 'cpu'
GROUP BY generation_level
ORDER BY generation_level;
~~~

Chạy trong database chứa table cần kiểm tra. Đừng dùng `system.parquet_files` để kết luận tổng số file compacted; bảng đó chỉ mô tả Gen1.

## 8. Upgraded storage engine từ Enterprise 3.11+

### 8.1. File `.pt` và column families

Upgraded storage engine lưu dữ liệu trong file cột `.pt`, được tối ưu cho workload time-series. Dữ liệu trong file được sắp xếp theo:

1. Column family key.
2. Series key.
3. Timestamp.

Thứ tự này hỗ trợ truy vấn chọn lọc theo series/time và compaction. Kiểu dữ liệu dùng codec phù hợp: timestamp dùng delta-delta/RLE, float dùng Gorilla, chuỗi cardinality thấp dùng dictionary encoding và các kiểu khác dùng codec tương ứng.

Column family gom các field liên quan để query chỉ đọc nhóm field cần thiết. Ví dụ line protocol:

~~~text
metrics,host=sA cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=sA mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
metrics,host=sA disk::read_bytes=50000i,disk::write_bytes=32000i 1000000000
~~~

Ví dụ tạo ba column families `cpu`, `mem` và `disk`. Query chỉ lấy `mem::free` có thể đọc family `mem` mà bỏ qua block `cpu` và `disk`.

### 8.2. Đường đi từ WAL đến Gen0

Trên upgraded engine, dữ liệu mới đi qua các bước:

1. Ingest node xác thực point và ghi write buffer.
2. Write buffer được flush vào WAL theo chu kỳ.
3. Snapshot gom WAL entries và merge thành Gen0 files.
4. Compactor đưa Gen0 vào run set và thực hiện compaction.
5. Checkpoint công bố trạng thái bền vững để query nodes biết file nào thuộc dữ liệu có thể đọc.

WAL và snapshot giữ khả năng phục hồi/đọc dữ liệu mới; compaction tổ chức dữ liệu thành các run set tối ưu hơn. Không đồng nhất Gen0 với Gen1 của Parquet engine: đây là hai thuật ngữ thuộc hai storage engine khác nhau.

### 8.3. Time-disjoint two-level compaction

Từ 3.11, upgraded engine dùng time-disjoint two-level compaction làm layout mặc định cho cluster mới và các window/shard mới:

- Dữ liệu ingest mới đi vào hot-tail L1 run set.
- Nhiều L1 compaction job có thể chạy song song trên leading edge hoặc vùng thời gian đang ghi nhiều.
- Khi tải cao, các L1 run set có thể tạm thời chồng lấn time range; đây là trạng thái được thiết kế để query an toàn.
- Compactor chạy công việc nền ưu tiên cao để sắp xếp lại L1 về layout disjoint.

Các cluster bắt đầu trên 3.10 hoặc cũ hơn và chưa upgrade vẫn giữ legacy four-level L1-L4 layout, trong đó compaction từng tập trung vào một hot tail; các lần ghi leading edge phải chờ lượt compaction tuần tự. Checkpoint hiện hữu giữ layout đã ghi nhận cho đến khi được nâng cấp.

Tên option tuning L1-L4 vẫn tồn tại và được dùng trong cả hai layout, nhưng cách tổ chức công việc khác nhau. Đừng suy luận rằng có các option L1-L4 nghĩa là mọi cluster đang dùng legacy four-level layout.

### 8.4. Distributed compaction từ 3.12

InfluxDB 3 Enterprise 3.12 bổ sung distributed compaction ở trạng thái beta cho upgraded storage engine. Mặc định `--compactor-dispatch-target=local`: node giữ compactor lease chạy công việc. Có thể chọn:

| Giá trị | Hành vi |
| --- | --- |
| `local` | Chỉ primary/lease holder chạy compaction |
| `remote` | Chỉ các node `compact` khác chạy compaction |
| `all` | Primary và các node `compact` khác cùng nhận việc |

Để worker nhận việc, node `compact` phải quảng bá địa chỉ internode bằng `--internode-bind-addr` (và `--conn-info` nếu cần). Đặt cùng `--compactor-dispatch-target` trên tất cả compact nodes. Dùng các node có cấu hình tương đương; primary lập kế hoạch theo budget nhỏ nhất trong nhóm worker.

Distributed compaction là beta trong 3.12, chỉ áp dụng upgraded engine. Nâng lên 3.12 không tự bật phân tán; mặc định vẫn là `local`.

## 9. Index và truy vấn lịch sử trên upgraded engine

### 9.1. Không nhầm Parquet file index với run-set index

Legacy Parquet engine dùng file index gắn với các compacted generations; có thể cấu hình custom index cho cột string và có option bỏ qua file index khi thiếu RAM.

Upgraded engine có cấu trúc run set và run-set index riêng. Dữ liệu `.pt` được sắp xếp theo column family, series key và timestamp; query path dùng metadata/index của run set cùng time window để xác định phạm vi đọc. Đây không phải cùng lifecycle Gen1/Gen2 của Parquet engine.

Vì vậy, khi cluster đã upgraded:

- Không dùng trạng thái Gen1/Gen2 Parquet để mô tả mọi file `.pt`.
- Không coi `system.compacted_data` hay `system.parquet_files` là bảng giám sát chính cho run set.
- Dùng các bảng `system.pt_*` và query telemetry để quan sát engine mới.
- Không giả định custom file index của legacy Parquet được áp dụng giống hệt cho run-set index.

### 9.2. Truy vấn dữ liệu lịch sử

Query lịch sử vẫn dùng SQL/InfluxQL và time predicate:

~~~sql
SELECT
  time,
  host,
  "cpu::usage_user",
  "cpu::usage_system"
FROM metrics
WHERE
  time >= '2025-01-01T00:00:00Z'
  AND time < '2025-02-01T00:00:00Z'
  AND host = 'server-17'
ORDER BY time;
~~~

Storage engine quyết định cách tìm và đọc file; query language và data model vẫn quen thuộc. Query có time bounds rõ ràng giúp giới hạn time windows/run sets cần đọc. Predicate tag/series có tính chọn lọc giúp tận dụng thứ tự series key và index của engine.

### 9.3. Hybrid query trong thời gian migration

Khi cluster Parquet cũ chạy storage engine upgrade, hệ thống vào hybrid mode:

1. Phát hiện Parquet data hiện có.
2. Chuyển Parquet files qua pipeline conversion sang `.pt`.
3. Compaction tích hợp file đã convert vào storage mới.
4. Query hợp nhất kết quả từ legacy Parquet và upgraded storage trong thời gian chuyển đổi.

Nếu cùng series key và timestamp có bản ghi ở cả hai phía, dữ liệu upgraded được ưu tiên. Query tiếp tục hoạt động trong quá trình migration; đây không phải lý do để tự xóa Parquet source.

Mỗi ingest node trong upgrade roster phải hoàn thành migration. Ingest node đã retire nhưng vẫn nằm trong roster có thể giữ cluster ở trạng thái `upgrading`; cần xử lý node theo quy trình removal trước khi bắt đầu.

### 9.4. Export dữ liệu lịch sử

Trên upgraded engine, có thể export dữ liệu đã compact thành Parquet để phân tích bằng công cụ ngoài:

~~~bash
influxdb3 export databases
influxdb3 export tables --database mydb
influxdb3 export windows --database mydb --table cpu
influxdb3 export data \
  --database mydb \
  --table cpu \
  --window 2026-01-15,2026-01-16 \
  --output-dir ./export_output
~~~

Export chỉ hỗ trợ dữ liệu đã compact; dữ liệu chưa compact không có trong export path hiện hành. Đây là điểm khác với query, vốn có thể đọc dữ liệu mới từ WAL/snapshot buffer và dữ liệu compacted.

## 10. Nâng cấp từ Parquet sang upgraded storage engine

### 10.1. Khi nào cần migration?

Cluster mới trên Enterprise 3.11+ dùng upgraded engine mặc định. Cluster đã bắt đầu trên 3.10 hoặc cũ hơn tiếp tục dùng Parquet cho đến khi operator chủ động chạy storage engine upgrade.

Tài liệu nêu các workload có thể hưởng lợi:

- Cardinality cao hoặc table có schema rộng.
- Backfill thường xuyên trên nhiều time range.
- Query một series hoặc query chọn lọc cần latency thấp.
- Schema thưa, thường xuyên thêm cột động.
- Môi trường cần giới hạn tài nguyên compaction/persistence rõ ràng hơn.

Migration thay đổi storage format và cách compaction hoạt động. Không xem đây là thao tác đổi một option cache thông thường.

### 10.2. Chuẩn bị trước migration

Trước khi chạy trên production:

1. Xác nhận version của tất cả node và engine hiện tại.
2. Backup catalog và metadata cần thiết; với upgrade 3.12, backup toàn bộ catalog snapshot/log trước khi commit feature level mới.
3. Kiểm tra object storage, dung lượng trống, network và quyền truy cập.
4. Xác định các ingest node đã retire; chỉ loại khỏi roster sau khi compactor đã hấp thụ file Parquet của chúng.
5. Thử migration trên staging với dữ liệu và topology tương tự.
6. Dùng release mới nhất của nhánh 3.11.x hoặc 3.12.x theo hướng dẫn hiện hành.
7. Xóa các thread override cũ của Parquet engine trước migration. Trên upgraded engine, để `--num-io-threads` và `--num-datafusion-threads` unset để mỗi runtime dùng số core được cấp phép; nếu buộc phải set, đặt cả hai theo licensed core count.

Từ 3.11.8 và 3.12.2, migration xử lý tốt hơn ingest node đã removed khỏi roster sau khi file Parquet của node được convert hoặc hấp thụ. Các bản sớm hơn có thể giữ trạng thái `upgrading` nếu node đã removed vẫn nằm trong roster.

### 10.3. Khởi chạy storage engine upgrade

Với cluster đã bắt đầu trên 3.10 hoặc cũ hơn, dùng flag khi khởi động `influxdb3 serve`:

~~~bash
influxdb3 serve \
  --node-id host01 \
  --cluster-id cluster01 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --upgrade-pacha-tree
~~~

Có thể bật qua biến môi trường `INFLUXDB3_UPGRADE_PACHA_TREE=true`. Flag `--use-pacha-tree` và biến môi trường cũ vẫn được chấp nhận ở một số release nhưng đã deprecated; dùng tên mới theo tài liệu hiện hành.

### 10.4. Hybrid mode và xác minh hoàn tất

Khi migration chạy, cluster chuyển qua hybrid mode: query hợp nhất dữ liệu từ Parquet engine và upgraded storage. Sau khi các file chuyển đổi xong, engine tự chuyển sang upgraded mode. Mỗi ingest node trong roster phải báo hoàn tất.

Theo dõi:

- `system.upgrade_parquet_node`: trạng thái migration theo node.
- `system.upgrade_parquet`: tiến độ theo file.
- `status`, `last_progress_at`, `stalled_since`, `restarts` và các cột conversion/import nếu release hỗ trợ.

Từ 3.11.5, `stalled=true` trên row compactor báo migration không tiến triển. Từ 3.11.8 và 3.12.2, file Parquet thất bại mọi lần convert làm ingest row có `status='failed'` và `last_message` nêu file/lỗi; cần theo retry procedure chính thức.

### 10.5. Không xem downgrade là rollback dữ liệu đầy đủ

`influxdb3 downgrade-to-parquet` có thể chuyển catalog về Parquet mode, nhưng lệnh xóa toàn bộ file `.pt`, kể cả dữ liệu đã ghi sau khi upgrade. Chỉ dữ liệu đã tồn tại trước migration trong Parquet gốc được giữ lại.

Nếu phải downgrade:

1. Dừng tất cả node; lệnh kiểm tra node đang chạy và từ chối nếu còn active.
2. Chạy `--dry-run` để xem các file sẽ bị xóa.
3. Kiểm tra table có thể biểu diễn trong Parquet; table vượt giới hạn cột hoặc thiếu Parquet column IDs có thể chặn downgrade.
4. Chỉ chạy thực tế sau khi đã xác minh backup và chấp nhận mất dữ liệu `.pt` phát sinh sau migration.

Upgrade 3.12 cũng thêm catalog record mà 3.11.x không đọc được. Sau khi feature level mới được commit, rollback về 3.11.x cần khôi phục catalog backup trước upgrade; không chỉ thay binary là đủ.

## 11. Theo dõi compaction và index bằng system tables

### 11.1. Parquet engine: xem Gen1 và compacted generations

Trên legacy Parquet engine:

~~~sql
SELECT *
FROM system.parquet_files
LIMIT 20;
~~~

Bảng này mô tả Gen1 files mà node theo dõi; nó không liệt kê compacted generations. Để thống kê các generation đã compact, dùng `system.compacted_data` và luôn lọc `table_name`:

~~~sql
SELECT
  generation_level,
  COUNT(*) AS file_count,
  SUM(parquet_size_bytes) AS total_bytes,
  SUM(parquet_row_count) AS total_rows
FROM system.compacted_data
WHERE table_name = 'cpu'
GROUP BY generation_level
ORDER BY generation_level;
~~~

Kết hợp với log compactor để biết backlog tăng hay giảm. Một bảng chỉ cho biết file hiện có; log và telemetry mới cho biết tốc độ compaction và số plan thành công/thất bại.

### 11.2. Upgraded engine: WAL và Gen0

Các bảng chính:

Từ 3.12.1, sau khi restart, bảng **system.pt_ingest_files** liệt kê file thuộc snapshot manifest mới nhất của node cùng các snapshot được tạo từ lúc node khởi động. File trong manifest cũ hơn không còn xuất hiện trong bảng này; không diễn giải việc thiếu một dòng là file đã bị xóa khỏi object storage.

| System table | Nội dung cần theo dõi |
| --- | --- |
| `system.pt_ingest_wal` | WAL files, node, shard, time range, rows/bytes và `is_merged` |
| `system.pt_ingest_files` | Gen0 files, generation, min/max time, rows/bytes, Bloom filter |
| `system.pt_shards` | Time-window shard và trạng thái `is_active` |
| `system.pt_storage_snapshots` | Snapshot count, `gen0_file_count`, tổng dung lượng |
| `system.pt_storage_checkpoints` | Checkpoint bền vững, `is_latest`, số window được cover |

Ví dụ kiểm tra WAL chưa merge:

~~~sql
SELECT
  node_id,
  COUNT(*) AS wal_files,
  SUM(size_bytes) AS wal_bytes,
  SUM(row_count) AS rows_waiting,
  MIN(min_time) AS oldest_time,
  MAX(max_time) AS newest_time
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id
ORDER BY wal_bytes DESC;
~~~

WAL chưa merge tăng liên tục có thể cho thấy snapshot/merge/compaction đang theo không kịp ingest. Đọc thêm `shard_start_time` và `shard_duration_seconds` để xác định dữ liệu thuộc time window nào.

### 11.3. Upgraded engine: theo dõi compactor

| System table | Câu hỏi vận hành |
| --- | --- |
| `system.pt_compaction_active_jobs` | Job nào đang chạy? Bao nhiêu slice đã hoàn tất? |
| `system.pt_compaction_ingest_nodes` | Node ingest nào đang lag? `compaction_lag` và `seen_lag` ra sao? |
| `system.pt_compaction_nodes` | Các compact node đang ở trạng thái nào? |
| `system.pt_compaction_run_sets` | Còn công việc compaction nào đang chờ theo window/shard? |
| `system.pt_compaction_deferred_snapshots` | Snapshot nào không compact được? `error_message` nói gì? |
| `system.pt_compaction_files` | File đã compact ở level nào, size/row count bao nhiêu? |
| `system.pt_storage_run_set_indexes` | Run-set index lớn/cũ bất thường không? |

Ví dụ xem compaction backlog theo ingest node:

~~~sql
SELECT
  node_id,
  compaction_lag,
  seen_lag,
  deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes
ORDER BY compaction_lag DESC;
~~~

`deferred_snapshot_count` khác 0 nghĩa là snapshot bị hoãn và tích lũy; kiểm tra `system.pt_compaction_deferred_snapshots` cùng `error_message`. Nếu danh sách deferred snapshots tăng liên tục, compactor không chỉ đang bận mà có thể đang gặp lỗi lặp lại.

### 11.4. Query telemetry để hiểu chi phí đọc lịch sử

Endpoint `GET /api/v3/query_sql_telemetry` trả thống kê theo query như:

- `execution_time_us`: thời gian thực thi.
- `chunks`: thống kê từng chunk.
- `cache_stats`: hit rate theo loại cache.
- `file_stats`: thông tin file đã đọc.

Ví dụ:

~~~bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
~~~

Đối chiếu query latency với số file đọc, bytes tải từ object storage và cache hit/miss. Query trả ít dòng nhưng đọc nhiều file thường cho thấy predicate/index/time range chưa đủ chọn lọc hoặc file cache không phù hợp.

## 12. Cache và hiệu năng truy vấn lịch sử

### 12.1. File cache không thay thế object storage hoặc index

File cache giữ file đã đọc trong memory để query sau không phải tải lại từ object storage. Index trả lời câu hỏi “file nào có thể chứa dữ liệu cần tìm”; cache trả lời câu hỏi “file đã chọn có đang ở RAM hay phải tải từ storage”.

Ba thành phần phối hợp:

1. Time predicate và metadata/index thu hẹp cửa sổ/file cần đọc.
2. File cache giữ file gần đây hoặc thường xuyên dùng.
3. Query engine đọc/giải nén các column/series cần thiết và thực hiện SQL.

Nếu query có predicate không chọn lọc, cache lớn chỉ giúp lặp lại scan rộng nhanh hơn; nó không sửa được query plan hoặc index strategy chưa phù hợp.

### 12.2. File cache recency cho workload lịch sử

Option **--file-cache-recency** đặt cửa sổ tuổi dữ liệu được cache khi truy cập; default hiện hành là **3d**. Nếu workload thường xuyên truy vấn 30 ngày hoặc 90 ngày trước, file nằm ngoài cửa sổ recency có thể không được giữ trong cache theo chính sách mặc định.

Hãy chọn recency theo workload thực tế:

- Dashboard realtime thường ưu tiên vài giờ/ngày gần nhất.
- Báo cáo lịch sử lặp lại có thể cần cửa sổ cache dài hơn.
- Backfill hoặc truy vấn một lần trên dữ liệu rất cũ có thể không đáng chiếm cache nóng.

Tăng recency có thể tăng bộ nhớ bị chiếm bởi file lịch sử và làm giảm dung lượng dành cho file gần đây. Đo cache hit, file fetch và query latency trước khi thay đổi.

### 12.3. File cache là hard limit từ 3.11.6 trên upgraded engine

Từ v3.11.6, upgraded storage engine áp dụng **--file-cache-size** như một hard limit; ngân sách tính cả file được cache và file đang mở trong query/compaction. Khi query cần vượt ngân sách:

- Flight/gRPC client nhận RESOURCE_EXHAUSTED.
- Trước 3.12.1, HTTP CSV/JSON/JSONL có thể trả HTTP 200 rồi kết thúc response sớm.
- Từ 3.12.1, nếu lỗi xảy ra trước row đầu tiên, HTTP trả 429; nếu response đã bắt đầu, stream vẫn có thể kết thúc sớm.

Vì vậy client phải kiểm tra trạng thái và tính đầy đủ của response, không chỉ coi HTTP 200 là chắc chắn đã nhận đủ dữ liệu. Điều chỉnh file cache để đủ cho working set và số query đồng thời, đồng thời cân bằng với memory pool và replica buffer.

Trong 3.12.3+, default file-cache-size của upgraded engine phụ thuộc RAM node: 30% với node dưới 128 GiB, 40% từ 128 đến dưới 384 GiB, 50% từ 384 đến dưới 768 GiB và 60% từ 768 GiB trở lên. Trước 3.12.3, default được tài liệu ghi là 20%. Đây là default theo version, không phải khuyến nghị cố định cho mọi workload.

### 12.4. Cache preload từ 3.12.3

Từ 3.12.3, option **--file-cache-preload** điều khiển cách query node không chạy compaction nạp file mới:

- **recent**: preload dữ liệu gần đây lúc startup trước khi node nhận query, sau đó preload file mới theo từng compaction checkpoint.
- **skip-startup**: bỏ preload ban đầu để node phục vụ sớm hơn; query đầu có thể đọc trực tiếp từ object storage cho đến khi cache được lấp đầy. Các file mới của checkpoint vẫn được preload.

Skip-startup có thể giảm thời gian node sẵn sàng sau restart, nhưng query lịch sử/recent ngay sau startup có thể chậm hơn do cache chưa ấm. Chọn theo yêu cầu recovery time và latency.

### 12.5. Query concurrency và tài nguyên

Từ 3.12, **--max-concurrent-queries** có default hữu hạn: giá trị lớn hơn giữa 50 và 4 lần query parallelism của node. Query vượt giới hạn chờ slot thay vì cùng lúc chiếm tài nguyên không giới hạn.

Truy vấn lịch sử thường đọc nhiều file và có thể giữ file cache lâu hơn. Khi tăng concurrency:

- Cần tăng ngân sách file cache nếu nhiều query cùng mở file.
- Cần đủ DataFusion memory cho sort, aggregate và join.
- Cần theo dõi query queue, execute duration, max memory và file stats.
- Không tăng concurrency nếu compaction hoặc object storage đã là bottleneck.

## 13. Orphan cleanup và các dạng cleanup khác

### 13.1. Gen1 cleanup và orphan sweep không giống nhau

| Cơ chế | Engine | Mục tiêu |
| --- | --- | --- |
| Gen1 cleanup | Legacy Parquet | Xóa Gen1 file đã được compact vào generation sau |
| Orphan sweep | Upgraded storage engine | Tìm object trong output prefix không còn được checkpoint/published state tham chiếu |
| Retention | Cả Enterprise engines theo chính sách | Xóa dữ liệu hết hạn |
| Compaction cleanup cooldown | Theo file được compactor đánh dấu | Chờ trước khi xóa file cũ đã được thay thế |

Không dùng Gen1 cleanup cho upgraded engine và không dùng orphan sweep để xóa file Gen1 Parquet cũ.

### 13.2. Orphan sweep từ 3.12

Trên upgraded engine, primary compactor định kỳ rà object prefix để tìm file không được trạng thái đã publish tham chiếu. Tài liệu hiện hành mô tả chu kỳ mặc định 7 ngày; pass đầu bắt đầu vài phút sau khi compactor chạy lần đầu trên 3.12.

Các option quan trọng:

- **--compactor-sweep-mode dry-run**: chỉ ghi nhận candidate, không xóa.
- **--compactor-sweep-mode armed**: cho phép enqueue file orphan đã xác nhận để xóa.
- **--compactor-sweep-interval off**: tắt lịch sweep.
- **--compactor-sweep-grace**: file mới sửa trong khoảng grace không bị đưa vào candidate; default 24h và giá trị dưới 6h được nâng lên 6h.
- **--compactor-sweep-audit-retention**: thời gian giữ audit trail; default 7d.

Khi điều tra, dùng các lệnh read-only sau để kiểm tra pass và tính đầy đủ của object references:

~~~bash
influxdb3 debug sweep list
influxdb3 debug sweep report
influxdb3 debug verify-references
~~~

### 13.3. Không tự xóa object storage

File có thể chưa được nhìn thấy trong một system table nhưng vẫn được một snapshot/checkpoint hoặc reader đang hoạt động tham chiếu. Xóa trực tiếp file trong S3/GCS/Azure/local object store có thể làm query hoặc compaction báo Object not found. Dùng đúng cleanup mechanism của engine và giữ audit/backup theo chính sách.

## 14. Quy trình chẩn đoán compaction, index và query lịch sử

### 14.1. Query lịch sử chậm

1. Xác nhận storage engine và version.
2. Kiểm tra retention: dữ liệu còn trong thời hạn và chưa bị expire.
3. Xem time range có quá rộng không; giới hạn bằng khoảng [start, end) rõ ràng.
4. Chỉ chọn field/tag cần thiết thay vì SELECT *.
5. Với Parquet engine, kiểm tra query predicate có dùng file index không; Gen1 vốn không có index.
6. Với upgraded engine, xem run-set index và file-level query telemetry.
7. Kiểm tra cache recency, cache hit, object-store fetch và file cache budget.
8. So sánh cùng query sau khi cache ấm để tách cold-read cost khỏi query planning cost.

### 14.2. Compaction không theo kịp ingest

Trên upgraded engine:

- So sánh system.pt_ingest_wal và system.pt_ingest_files để xem WAL/Gen0 tích lũy.
- Kiểm tra system.pt_compaction_ingest_nodes.compaction_lag và deferred_snapshot_count.
- Đọc system.pt_compaction_deferred_snapshots.error_message.
- Xem active jobs, run sets và compactor input-size budget.
- Kiểm tra object storage latency, file cache và IO/DataFusion threads.

Trên Parquet engine:

- Kiểm tra Gen1 files tăng nhanh hơn tốc độ compaction.
- Đọc log compactor và số plan thành công/thất bại.
- Xem compaction-max-num-files-per-plan, Gen1 duration và compaction windows theo đúng version.
- Không tăng concurrency hoặc file plan limit nếu compactor đã bị giới hạn bởi memory/disk.

### 14.3. Node khởi động chậm hoặc thiếu RAM

Phân biệt nguyên nhân:

- Parquet engine có thể mất RAM khi load compacted file index; **--compacted-data-skip-file-index** giảm memory nhưng làm query chậm hơn.
- Upgraded engine có run-set indexes, file cache và memory budget khác; xem system.pt_storage_run_set_indexes, **--file-cache-size** và query/compaction budgets.
- Query node không cần tải index/cache giống ingest-only node; kiểm tra mode của node và hành vi theo release.
- Đừng mang thread overrides Parquet sang upgraded engine mà không rà soát; trên upgraded engine để IO/DataFusion thread options unset theo hướng dẫn.

### 14.4. Query trả thiếu dữ liệu sau khi thay đổi index hoặc migration

Kiểm tra theo thứ tự:

1. Query đúng database/table và time range chưa?
2. Dữ liệu đã hết retention chưa?
3. Cluster đang hybrid migration hay đã hoàn tất?
4. File index của Parquet generation có cover các cột predicate không? Generation không được index phải được scan, không được prune sai.
5. Upgraded engine có run-set index/file reference bị thiếu không?
6. Có log Object not found, deferred snapshot hoặc compaction failure không?
7. Dùng query telemetry để xem file nào được đọc và cache/index path nào được dùng.

Một số release cũ từng có lỗi khi thay đổi file-index columns hoặc xử lý IN/OR predicate trên cột không nằm trong index. Dùng patch release đã sửa và không hạ tầng index bằng thao tác xóa file thủ công.

## 15. Lab: quan sát hai engine và truy vấn dữ liệu lịch sử

Lab này chỉ đọc dữ liệu và system tables. Không chạy cleanup, migration, downgrade, xóa object hoặc thay đổi file index trên production. Dùng database thử nghiệm và token có quyền query phù hợp.

### Bước 1. Xác nhận version và storage engine

Chạy:

~~~bash
influxdb3 --version
~~~

Ghi lại:

- Version của từng node.
- Cluster bắt đầu từ 3.10 trở về trước hay được tạo mới trên 3.11+.
- Đã chạy storage engine upgrade hay chưa.
- Node đang có mode ingest, query, compact hay all.

Không suy ra engine chỉ từ version binary: cluster Parquet cũ vẫn có thể tiếp tục dùng Parquet sau khi binary được nâng lên 3.11+.

### Bước 2. Chạy query lịch sử có time bounds

Thay database/table/column bằng dữ liệu thử nghiệm:

~~~sql
SELECT
  time,
  host,
  usage_user
FROM cpu
WHERE
  time >= '2025-04-01T00:00:00Z'
  AND time < '2025-04-02T00:00:00Z'
  AND host = 'api-01'
ORDER BY time
LIMIT 100;
~~~

Ghi nhận thời gian thực thi, số dòng, time range và predicate đã dùng. Nếu table không có dữ liệu trong mốc ví dụ, thay bằng khoảng lịch sử đã biết có dữ liệu.

### Bước 3. Nếu cluster dùng legacy Parquet engine

Đọc Gen1 file metadata:

~~~sql
SELECT *
FROM system.parquet_files
LIMIT 20;
~~~

Đọc compacted generations:

~~~sql
SELECT
  generation_level,
  COUNT(*) AS files,
  SUM(parquet_size_bytes) AS bytes
FROM system.compacted_data
WHERE table_name = 'cpu'
GROUP BY generation_level
ORDER BY generation_level;
~~~

So sánh query có tag predicate với query chỉ có time predicate. Nếu file index cover tag đó, số file cần đọc có thể giảm. Gen1 vẫn chưa được index, vì vậy không kỳ vọng mọi file lịch sử đều có cùng hiệu quả pruning.

### Bước 4. Nếu cluster dùng upgraded storage engine

Đọc WAL chưa merge:

~~~sql
SELECT
  node_id,
  COUNT(*) AS wal_files,
  SUM(size_bytes) AS wal_bytes,
  SUM(row_count) AS rows_waiting
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id;
~~~

Đọc compaction lag:

~~~sql
SELECT
  node_id,
  compaction_lag,
  seen_lag,
  deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes;
~~~

Đọc run-set index metadata:

~~~sql
SELECT *
FROM system.pt_storage_run_set_indexes
LIMIT 20;
~~~

Xác định có WAL/Gen0 backlog, deferred snapshot hoặc run-set index lớn bất thường không. Đối chiếu cùng log compactor và query telemetry.

### Bước 5. Đọc query telemetry

~~~bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
~~~

Đối chiếu execution time, cache stats và file stats của query lịch sử ở bước 2. Nếu query trả ít hàng nhưng file stats cho thấy đọc nhiều file/bytes, kiểm tra index strategy, time bounds và cache recency.

### Bước 6. Tiêu chí hoàn thành

- Xác định được Parquet engine hay upgraded storage engine.
- Giải thích được Gen1 không có file index và Gen2+ có index trong Parquet engine.
- Phân biệt được Parquet file index với run-set index của upgraded engine.
- Viết được query lịch sử có time bounds và tag predicate.
- Đọc được system tables đúng engine.
- Giải thích được compaction lag, deferred snapshots và cache pressure.
- Phân biệt Gen1 cleanup với orphan sweep.

## 16. Checklist vận hành theo engine

### Legacy Parquet engine

- [ ] Xác nhận cluster chưa chạy storage engine upgrade.
- [ ] Theo dõi Gen1 file count/bytes và compacted generations riêng biệt.
- [ ] Nhớ Gen1 chưa được index; Gen2+ có file index.
- [ ] Custom file index chỉ chứa cột string có ích với query workload.
- [ ] Theo dõi dung lượng và thời gian load file index.
- [ ] Dùng system.compacted_data để xem compacted generations; lọc theo table_name.
- [ ] Dùng system.parquet_files để xem Gen1, không dùng nó để đếm toàn bộ compacted files.
- [ ] Chạy Gen1 cleanup endpoint theo lịch; không tự xóa object.
- [ ] Xác nhận cache recency và file index có phù hợp query lịch sử không.

### Upgraded storage engine

- [ ] Xác nhận cluster đã hoàn tất migration và mọi ingest node trong roster đều completed.
- [ ] Theo dõi WAL, Gen0, snapshots, checkpoints và compaction lag.
- [ ] Theo dõi deferred snapshots và error_message.
- [ ] Theo dõi run-set indexes và file-level query telemetry.
- [ ] Cân bằng file-cache-size, execution memory và replica buffer.
- [ ] Kiểm tra hard cache limit và xử lý HTTP 429/RESOURCE_EXHAUSTED hoặc response stream kết thúc sớm.
- [ ] Dùng đúng layout time-disjoint/legacy theo checkpoint và trạng thái cluster.
- [ ] Chỉ bật distributed compaction khi hiểu rõ beta status và đã cấu hình compact nodes.
- [ ] Dùng orphan sweep/verify references; không xóa object storage thủ công.

### Truy vấn lịch sử và thay đổi version

- [ ] Query có time bounds tuyệt đối/tương đối rõ ràng.
- [ ] Đã kiểm tra retention và timezone.
- [ ] Đã chọn đúng tag/field predicate để tận dụng index.
- [ ] Đã kiểm tra cache recency với tuổi dữ liệu cần truy vấn.
- [ ] Đã xem query telemetry thay vì chỉ nhìn latency đầu cuối.
- [ ] Backup catalog trước upgrade 3.12 nếu cần khả năng rollback về 3.11.x.
- [ ] Không dùng Parquet-only options trên upgraded engine.
- [ ] Không chạy downgrade nếu chưa hiểu rằng file .pt và dữ liệu ghi sau migration sẽ bị xóa.

## 17. Câu hỏi tự kiểm tra

1. **Tại sao cần compaction?** Để hợp nhất, sắp xếp và tổ chức file, giảm số file nhỏ và cải thiện đường đọc/query.
2. **Compaction có phải retention không?** Không; compaction tổ chức dữ liệu, retention loại dữ liệu hết hạn.
3. **Gen1 và Gen2 khác nhau thế nào trên Parquet engine?** Gen1 là dữ liệu chưa compact, chưa có file index; Gen2 trở đi đã compact và được index.
4. **Vì sao Gen1 vẫn chiếm object storage sau compaction?** Legacy Parquet engine không tự xóa Gen1 sau khi merge; cần Gen1 cleanup.
5. **File index mặc định index những cột nào?** Primary key gồm time và tag columns; custom file index có thể dùng string columns gồm tag và field.
6. **Custom file index có giống TSI không?** Không; đây là metadata giúp prune file Parquet, không phải TSI series index của InfluxDB 1.x.
7. **Enterprise có cùng giới hạn query 72 giờ của Core không?** Tài liệu Core nêu giới hạn đó; tài liệu Enterprise không công bố cùng giới hạn cố định. Retention, tài nguyên và object storage vẫn giới hạn khả năng thực tế.
8. **Gen1 cleanup có phải retention không?** Không; cleanup chỉ xóa Gen1 file đã được compact và đủ điều kiện an toàn.
9. **Upgraded storage engine mặc định từ version nào cho cluster mới?** Enterprise 3.11+.
10. **Cluster Parquet cũ tự chuyển engine khi nâng binary 3.11+ không?** Không; phải chủ động chạy storage engine upgrade.
11. **Gen0 là gì?** File được tạo từ snapshot/WAL trên upgraded storage engine, trước khi compactor đưa vào run set.
12. **Vì sao L1 run set có thể tạm thời overlap?** Layout time-disjoint cho phép overlap tạm thời dưới tải cao để ingest/compaction chạy song song; compactor sẽ reconcile lại.
13. **Distributed compaction xuất hiện từ version nào?** Enterprise 3.12, beta trên upgraded storage engine.
14. **Trong hybrid mode, query đọc từ đâu?** Từ cả legacy Parquet và upgraded storage; khi trùng series key/timestamp, dữ liệu upgraded được ưu tiên.
15. **Vì sao không downgrade như rollback bình thường?** Downgrade xóa toàn bộ file .pt, gồm dữ liệu được ghi sau upgrade; chỉ Parquet gốc trước upgrade còn lại.
16. **system.pt_compaction_deferred_snapshots cho biết gì?** Snapshot compaction thất bại/bị hoãn và error_message để chẩn đoán.
17. **File cache và index khác nhau thế nào?** Index chọn file cần đọc; cache giữ file đã đọc trong memory để tránh tải lại từ object storage.

## 18. Tài liệu tham khảo chính thức

- [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): khác biệt Parquet/upgraded engine, file .pt, column families, hybrid migration và downgrade.
- [InfluxDB 3 Enterprise — Data durability and compaction](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): WAL, queryable buffer, Parquet persistence và upgraded engine compaction.
- [InfluxDB 3 Enterprise — Manage file indexes](https://docs.influxdata.com/influxdb3/enterprise/admin/file-index/): primary-key indexing, custom file index, Gen1/Gen2 indexing lifecycle.
- [InfluxDB 3 Enterprise — Gen1 file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/gen1-file-cleanup/): endpoint cleanup, min_age, file eligibility và system.parquet_files/system.compacted_data.
- [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/): system.pt_ingest_wal, pt_ingest_files, compaction tables, run-set indexes, migration status và query telemetry.
- [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): snapshot, Gen0, file cache, compactor, L1-L4 tuning và distributed compaction.
- [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): thay đổi theo từng version, gồm storage engine upgrade, hard file-cache limit và distributed compaction beta.
- [InfluxDB 3 Enterprise — Upgrade guide](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): xác minh version, backup catalog và các bước trước/sau upgrade.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): giới hạn time range khoảng 72 giờ của Core để phân biệt với Enterprise.

**Kết quả cần nhớ:** luôn xác định storage engine trước khi đọc generation, index hay system tables. Trên Parquet engine, Gen1 chưa được index, Gen2+ được index và Gen1 cleanup thu hồi file cũ đã compact. Trên upgraded engine, dữ liệu đi từ WAL/snapshot/Gen0 qua run set và run-set index; layout time-disjoint cùng distributed compaction là các khác biệt quan trọng từ 3.11/3.12. Truy vấn lịch sử phụ thuộc time bounds, retention, index, cache và object storage; hãy dùng telemetry để xác định chi phí đọc thay vì suy đoán từ số hàng trả về.

