# Đường đọc dữ liệu trong bộ nhớ và tệp Parquet

> **Chương:** Bộ máy InfluxDB 3  
> **Phạm vi:** Theo dõi cách một truy vấn InfluxDB 3 lấy dữ liệu mới từ queryable buffer, lấy dữ liệu lịch sử từ tệp Parquet, tận dụng in-memory file cache và kết hợp các nguồn dữ liệu trong cùng kết quả. Bài tập trung vào Parquet storage engine của InfluxDB 3 Core và các cụm Enterprise vẫn dùng Parquet engine.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt write buffer, WAL, queryable buffer, Parquet files, in-memory file cache và query execution memory.
2. Mô tả đường đi của dữ liệu từ khi được ghi đến khi có thể được truy vấn ở vùng dữ liệu mới và vùng dữ liệu đã persist.
3. Giải thích vì sao một query có thể đọc đồng thời dữ liệu gần đây và dữ liệu lịch sử.
4. Phân biệt cache hit với dữ liệu gốc trong object storage; hiểu cache có thể bị eviction mà không làm mất dữ liệu.
5. Hiểu vai trò của Parquet trong lưu trữ dạng cột, projection và pruning.
6. Đọc các mốc mặc định về WAL flush, queryable buffer và Parquet persistence mà không coi chúng là cam kết độ trễ.
7. Nhận biết tên cấu hình cache trước và sau InfluxDB 3.11.
8. Phân biệt Parquet engine của Core với upgraded storage engine của Enterprise từ 3.11 trở lên.
9. Chẩn đoán query chậm bằng time range, số file, cache budget, object-store latency và memory pressure.

## 2. Bức tranh tổng thể của đường đọc

InfluxDB 3 không buộc mọi truy vấn phải đọc một loại storage duy nhất. Dữ liệu mới ghi có thể nằm trong vùng WAL/queryable buffer; dữ liệu cũ hơn được chuyển thành Parquet files; một phần các file Parquet gần đây có thể đã được cache trong bộ nhớ. Query engine chọn và đọc những nguồn cần thiết theo khoảng thời gian, bảng và điều kiện truy vấn.

~~~mermaid
flowchart TD
    A["Write request"] --> B["Validate + write buffer (RAM)"]
    B --> C["WAL flush / object store"]
    C --> D["Queryable buffer"]
    D --> E["Query đọc dữ liệu mới"]
    D --> F["Parquet persistence"]
    F --> G["Parquet files trong object storage"]
    G --> H["In-memory file cache"]
    H --> I["Query đọc file đã cache"]
    G --> J["Query đọc file từ object storage"]
    E --> K["Query engine kết hợp nguồn"]
    I --> K
    J --> K
    K --> L["Filter / aggregate / result"]
~~~

Sơ đồ thể hiện các lớp chính của đường dữ liệu trong Parquet engine. Đường đi thực tế, thời điểm file được persist và cách query phân phối công việc còn phụ thuộc cấu hình, tải ingest, trạng thái cache và phiên bản sản phẩm.

### 2.1. Sáu khái niệm cần phân biệt

| Thành phần | Nằm ở đâu | Vai trò | Có phải dữ liệu gốc bền vững? |
|---|---|---|---|
| **Write buffer** | RAM | Nhận và gom các write đã validate trước khi flush WAL | Chưa thể coi riêng buffer này là bản lưu bền vững |
| **WAL** | Object storage hoặc storage được cấu hình | Write-ahead log để phục hồi và bảo đảm durability | Có; WAL tail vẫn bền vững dù chưa chuyển sang Parquet |
| **Queryable buffer** | Vùng dữ liệu gần đây được giữ sẵn cho query | Cung cấp dữ liệu mới cho truy vấn | Dựa trên dữ liệu WAL đã persist; không phải cache kết quả truy vấn |
| **Parquet files** | Object storage hoặc local object-store backend | Lưu dữ liệu đã persist cho truy vấn lịch sử | Có; đây là lớp lưu trữ lâu dài của Parquet engine |
| **In-memory file cache** | RAM | Giữ các file dữ liệu gần đây đã đọc để giảm truy cập object storage | Không; cache có thể bị eviction và được nạp lại |
| **Query execution memory** | RAM, theo memory pool | Dùng cho scan, batch, sort, aggregate, join và xử lý truy vấn | Không; đây là bộ nhớ làm việc tạm thời |

Không gọi tất cả các thành phần trên là “cache”. WAL là lớp durability; queryable buffer là nguồn query cho dữ liệu mới; file cache là bản cache của file đã persist; execution memory là bộ nhớ tạm trong lúc chạy query.

## 3. Dữ liệu mới trở nên queryable như thế nào?

### 3.1. Write buffer chỉ là chặng tiếp nhận ban đầu

Khi InfluxDB nhận một write request, server xác thực dữ liệu và đặt dữ liệu hợp lệ vào write buffer trong bộ nhớ. Bước này giúp gom các điểm ghi trước khi ghi WAL.

Write buffer không đồng nghĩa queryable buffer. Đây là hai giai đoạn khác nhau:

- Write buffer: dữ liệu mới vừa được nhận và đang chờ flush.
- Queryable buffer: dữ liệu đã qua WAL persistence và được đưa vào vùng sẵn sàng phục vụ truy vấn gần đây.

### 3.2. WAL flush tạo ranh giới durability

Theo tài liệu InfluxDB 3 Core hiện hành, WAL được flush theo chu kỳ mặc định **1 giây**. WAL được ghi vào object store; khi `no_sync=false` (mặc định), server chờ WAL persistence trước khi gửi response xác nhận write.

Nếu `no_sync=true`, server có thể trả response mà không đợi persistence hoàn tất. Vì vậy, ứng dụng không nên diễn giải mọi response thành bằng chứng rằng dữ liệu đã qua WAL flush.

WAL tail là phần dữ liệu mới nhất trong WAL chưa được persist xa hơn WAL. WAL tail vẫn bền vững; “chưa persist thành Parquet” không có nghĩa dữ liệu chưa được ghi bền vững.

### 3.3. Queryable buffer phục vụ dữ liệu gần đây

Sau khi WAL persistence hoàn tất, dữ liệu được đưa vào queryable buffer để query engine có thể đọc. Tài liệu Core mô tả mặc định server giữ tối đa **900 WAL files, tương đương khoảng 15 phút dữ liệu**, trong buffer này.

Giá trị 15 phút là mô tả cấu hình mặc định, không phải cam kết mọi điểm ghi đều xuất hiện trong query đúng sau 15 phút hoặc mọi workload có cùng hot window. Tốc độ ingest, kích thước WAL, cấu hình flush/snapshot và tải máy ảnh hưởng thời gian thực tế.

### 3.4. WAL vẫn có thể được truy vấn sau restart

WAL là lớp durability, không phải cache thuần RAM. Tài liệu InfluxDB 3 mô tả các điểm trong WAL có thể truy vấn và tồn tại qua system reboot. Khi process khởi động lại, WAL được replay/flush theo cơ chế phục hồi trước khi server tiếp nhận writes mới.

Điều này giúp phân biệt hai tình huống:

- File cache bị eviction: query có thể đọc lại file Parquet từ object storage.
- Process restart: dữ liệu đã được persist trong WAL không biến mất chỉ vì vùng RAM đã được giải phóng.

## 4. Parquet persistence chuyển dữ liệu gần đây sang lớp lưu trữ dài hạn

Trong Parquet engine, InfluxDB định kỳ chuyển dữ liệu cũ hơn từ queryable buffer thành Parquet files.

Tài liệu Core hiện hành mô tả:

- Parquet persistence chạy theo chu kỳ mặc định **10 phút**.
- Dữ liệu cũ nhất trong queryable buffer được ghi thành Parquet files vào object store.
- Khoảng dữ liệu mới nhất, được tài liệu mô tả là khoảng **5 phút**, tiếp tục ở vùng bộ nhớ/queryable buffer.
- Việc chuyển đổi sang Parquet sử dụng query execution memory pool được cấu hình qua `--exec-mem-pool-size`.

Các mốc 10 phút và 5 phút là defaults/behavior được tài liệu mô tả cho Parquet engine. Chúng không tạo thành SLA về thời gian dữ liệu xuất hiện ở query hoặc thời điểm chính xác một point được chuyển thành Parquet.

### 4.1. WAL tail và Parquet là hai trạng thái khác nhau

| Trạng thái | Ý nghĩa |
|---|---|
| Có trong WAL/queryable buffer | Dữ liệu đã được WAL persist và có thể được query |
| Đã thành Parquet | Dữ liệu đã được chuyển sang định dạng file phân tích dài hạn |
| Parquet file đã được cache | Query có thể đọc file gần đây từ RAM thay vì tải lại từ object store |

Một point có thể đã bền vững trong WAL nhưng chưa được đưa vào Parquet. Khi persistence hoàn tất, dữ liệu xuất hiện trong Parquet files và phần WAL tương ứng được quản lý theo lifecycle/snapshot của engine.

### 4.2. Vì sao không ghi Parquet cho từng point?

Ghi mỗi point thành một file riêng sẽ tạo quá nhiều file nhỏ và tăng overhead metadata, object-store requests và query planning. InfluxDB gom dữ liệu trước khi persist để tạo các file phù hợp hơn cho workload phân tích.

Parquet là định dạng cột:

- Query có thể chỉ đọc các cột cần thiết thay vì toàn bộ record.
- Dữ liệu cột có thể được nén hiệu quả.
- Metadata/statistics của file và row groups có thể giúp loại bỏ phần dữ liệu không thể thỏa điều kiện.
- Các file có thể được compaction để cải thiện layout và giảm overhead đọc nhiều file nhỏ.

## 5. Query đọc cả dữ liệu mới và dữ liệu lịch sử

Giả sử cảm biến gửi nhiệt độ liên tục. Một query yêu cầu dữ liệu từ 20 phút trước đến hiện tại có thể cần:

1. Đọc phần mới nhất từ queryable buffer.
2. Đọc phần đã persist từ Parquet files.
3. Đọc file từ in-memory file cache nếu file đó đang được cache.
4. Tải file từ object storage nếu chưa có cache hit.
5. Hợp nhất các kết quả và áp dụng filter/aggregate theo truy vấn.

~~~mermaid
flowchart TD
    A["Query: time range + table + filters"] --> B["Resolve required time/data ranges"]
    B --> C["Recent queryable buffer"]
    B --> D["Persisted Parquet data"]
    D --> E{"File cache hit?"}
    E -->|Yes| F["Read cached file"]
    E -->|No| G["Fetch from object storage"]
    C --> H["Merge/coordinate read results"]
    F --> H
    G --> H
    H --> I["Apply remaining query operators"]
    I --> J["Return rows"]
~~~

Đây là mô hình khái niệm. Không phải query nào cũng chạm cả ba nguồn. Query chỉ yêu cầu dữ liệu rất mới có thể chủ yếu đọc queryable buffer; query lịch sử có thể chủ yếu đọc Parquet; query ở ranh giới giữa hai vùng có thể cần cả hai.

### 5.1. Không tự ghép WAL và Parquet ở tầng ứng dụng

Ứng dụng chỉ nên gửi một query cho khoảng thời gian cần thiết. Engine quản lý các nguồn nội bộ và xử lý vùng dữ liệu overlap theo quy tắc của storage engine.

Không tự query queryable buffer và Parquet rồi nối kết quả bằng `UNION ALL` chỉ vì nghĩ dữ liệu được chia hai nơi. Làm vậy có thể trả duplicate, bỏ sót hoặc tạo khác biệt khi persistence đang diễn ra.

### 5.2. Ranh giới hot/cold thay đổi theo thời gian

Ranh giới giữa dữ liệu gần đây và dữ liệu đã persist dịch chuyển khi WAL flush, snapshot và Parquet persistence chạy. Vì vậy:

- Không gắn cứng “15 phút gần nhất luôn ở RAM”.
- Không giả định mọi dữ liệu cũ đều phải tải từ object storage; file gần đây có thể đã ở file cache.
- Không giả định một query chạy lặp lại luôn có cùng cache hit ratio.
- Khi đo latency, ghi nhận query time range và trạng thái cache nếu có thể.

## 6. In-memory file cache: tăng tốc đọc Parquet

Sau khi dữ liệu đã thành Parquet, InfluxDB có thể cache các file gần đây trong RAM. Query đọc file đã cache có thể tránh việc tải lại file từ object storage, giảm latency và I/O mạng.

File cache có ba đặc điểm:

1. **Có giới hạn dung lượng:** cache dùng một memory budget; khi đầy, engine cần prune/evict entries theo cơ chế của nó.
2. **Có giới hạn độ mới:** chỉ các file có timestamp nằm trong recency window mới được cache khi query truy cập, theo cấu hình.
3. **Không phải nguồn dữ liệu duy nhất:** file Parquet gốc vẫn nằm ở object store; cache mất hoặc bị xóa không làm mất file gốc.

### 6.1. File cache khác queryable buffer

| Tiêu chí | Queryable buffer | In-memory file cache |
|---|---|---|
| Dữ liệu | WAL-backed recent data | File dữ liệu đã persist |
| Mục đích | Làm dữ liệu mới sẵn sàng cho query | Tránh tải lại Parquet file từ object store |
| Vòng đời | Liên quan WAL/snapshot/persistence | Liên quan cache budget, recency và eviction |
| Mất cache | Không phải khái niệm chính của buffer | File gốc vẫn có thể được đọc từ object store |
| Tác động chính | Độ mới và khả năng truy vấn dữ liệu mới | Latency/I/O khi query dữ liệu đã persist |

### 6.2. File cache khác query execution memory

`--exec-mem-pool-size` cấp ngân sách cho các hoạt động xử lý query và các thao tác như chuyển đổi dữ liệu sang Parquet. File cache là ngân sách cho dữ liệu file được giữ trong RAM. Hai loại bộ nhớ phục vụ hai mục đích khác nhau.

Một query có thể:

- Có cache hit nhưng vẫn cần nhiều execution memory để join/sort/aggregate.
- Có cache miss nhưng vẫn chạy nhanh nếu file nhỏ hoặc object store có latency thấp.
- Có cache hit nhưng vẫn chậm vì query yêu cầu nhiều cột, nhiều group hoặc nhiều phép biến đổi.

Không tăng file cache để giải quyết mọi lỗi thiếu execution memory; cũng không tăng execution memory chỉ vì object-store reads bị chậm.

## 7. Object storage là nơi chứa Parquet files

InfluxDB 3 Core có thể dùng object storage hoặc local disk thông qua object-store backend được hỗ trợ. Các lựa chọn object storage được tài liệu hóa gồm:

- Amazon S3.
- MinIO qua S3-compatible API.
- Google Cloud Storage.
- Azure Blob Storage.

Trong mô hình cloud, query cold-cache có thể phải đọc file từ object store. Hiệu năng khi đó chịu ảnh hưởng của:

- Latency và throughput của object storage.
- Network path, TLS và connection reuse.
- Kích thước file và số lượng file cần mở.
- Số cột cần đọc và khả năng pruning.
- Số query đồng thời cùng truy cập file/cache.

Core yêu cầu object store có semantics nhất quán phù hợp, bao gồm strong read-after-write, strong list-after-write và conditional PUT cho catalog operations. Backend không đáp ứng các yêu cầu này có thể gây trạng thái catalog hoặc node không nhất quán; không chọn object storage chỉ dựa trên việc nó có API tương tự S3.

## 8. Cấu hình file cache trong InfluxDB 3 Core

Tên option đã thay đổi trong InfluxDB 3.11. Với Core hiện hành:

| Option hiện hành | Ý nghĩa | Default trong tài liệu Core |
|---|---|---|
| `--file-cache-size` | Ngân sách tổng cho in-memory data file cache | `20%` RAM khả dụng |
| `--file-cache-recency` | Cửa sổ tuổi dữ liệu được phép cache khi file được truy cập | `5h` |
| `--disable-file-cache` | Tắt data file cache | `false` (cache bật) |

Trước InfluxDB 3.11, các tên cũ gồm:

| Tên trước 3.11 | Tên từ 3.11 |
|---|---|
| `--parquet-mem-cache-size` | `--file-cache-size` |
| `--parquet-mem-cache-query-path-duration` | `--file-cache-recency` |
| `--disable-parquet-mem-cache` | `--disable-file-cache` |

Các tên cũ được giữ dưới dạng deprecated aliases trong tài liệu hiện hành; server có thể phát cảnh báo deprecation khi dùng. Khi triển khai cấu hình mới, ưu tiên tên hiện hành.

### 8.1. Ví dụ cấu hình

Ví dụ Core với ngân sách cache 4 GB và recency window 12 giờ:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --file-cache-size 4GB \
  --file-cache-recency 12h
~~~

Đây là ví dụ minh họa. Giá trị phù hợp phụ thuộc RAM, dung lượng dữ liệu nóng, concurrency và phần bộ nhớ phải dành cho query execution, WAL/write buffer, hệ điều hành và các dịch vụ khác.

Từ 3.11, size options yêu cầu unit rõ ràng như `4GB`, `512MB` hoặc phần trăm khi option cho phép. Không dùng số trần vì các option cũ từng có cách hiểu khác nhau về bytes/megabytes.

### 8.2. Chọn recency window

Nếu dashboard thường truy vấn 2 giờ gần nhất, recency window 5 giờ có thể giữ các file lịch sử gần đây trong cache khi được truy cập. Nếu workload thường xuyên đọc dữ liệu 2 ngày tuổi, recency window 5 giờ sẽ không cache các file đó theo chính sách tuổi dữ liệu.

Recency không phải TTL của dữ liệu và cũng không phải retention. Nó chỉ quyết định file nào đủ mới để được cache khi query truy cập.

### 8.3. Chọn cache size

- Cache quá nhỏ: working set nóng liên tục bị eviction, query phải tải lại file.
- Cache quá lớn: chiếm RAM có thể cần cho query execution, OS page cache và write path.
- Cache lớn không bảo đảm hit nếu truy vấn đọc các khoảng thời gian ngẫu nhiên hoặc file nằm ngoài recency window.
- Cache bật mặc định; chỉ tắt khi có lý do vận hành rõ ràng, ví dụ node ingest chuyên dụng cần dành RAM cho ingest.

## 9. Phân biệt Core, Enterprise Parquet engine và upgraded storage engine

Đây là ranh giới phiên bản quan trọng khi đọc tài liệu về Parquet.

| Sản phẩm / cấu hình | Storage path | Có dùng đường đọc Parquet trong bài này không? |
|---|---|---|
| InfluxDB 3 Core | Luôn dùng Parquet storage engine | Có |
| InfluxDB 3 Enterprise, cluster Parquet engine chưa upgrade | WAL/queryable buffer + Parquet files + file cache | Có |
| InfluxDB 3 Enterprise, upgraded storage engine | WAL → snapshots → Gen0/`.pt` files → compaction/run sets | Không áp dụng nguyên xi |

Từ InfluxDB 3 Enterprise **3.11 trở lên**, upgraded storage engine là mặc định cho cluster mới. Các cluster bắt đầu từ 3.10 trở xuống vẫn ở Parquet engine cho tới khi thực hiện storage engine upgrade.

Upgraded storage engine dùng định dạng file `.pt`, tổ chức theo column families và cơ chế compaction riêng. Dữ liệu mới được buffer trong WAL, flush thành snapshots và hợp nhất vào Gen0 files; sau đó compactor tổ chức các run sets theo storage model mới. Đây không phải quy trình “ghi Parquet mỗi 10 phút” của Parquet engine.

Khi upgrade cluster Parquet cũ, InfluxDB Enterprise có thể chạy hybrid query mode trong quá trình chuyển đổi: query đọc cả dữ liệu từ storage layer cũ và mới. Nếu cùng series key và timestamp có xung đột, dữ liệu ở upgraded storage layer được ưu tiên theo tài liệu upgrade.

Không áp dụng mốc Parquet persistence 10 phút, file cache recency mặc định của Core hoặc các chi tiết Parquet scan cho mọi Enterprise cluster. Trước khi chẩn đoán, xác định cluster đang dùng Parquet engine, upgraded storage engine hay đang trong hybrid migration.

## 10. Đường đọc Parquet và hiệu năng query

### 10.1. Projection: chỉ đọc cột cần thiết

Parquet là định dạng columnar. Query chọn ít cột sẽ giảm lượng dữ liệu cần đọc/giải mã so với `SELECT *` trên table rộng.

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm';
~~~

Nếu dashboard chỉ cần thời gian, device và nhiệt độ, không kéo thêm mọi field khác.

### 10.2. Time range và predicate pruning

Giới hạn `time` giúp query chỉ xét các file/row groups có thể chứa dữ liệu trong khoảng cần đọc. Điều kiện tag/field phù hợp cũng có thể giúp loại bớt dữ liệu. Mức độ pruning phụ thuộc file metadata, predicate, query plan và phiên bản.

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND time < now()
  AND site = 'hcm'
  AND device_id = 's17';
~~~

Truy vấn có time range cụ thể và chọn đúng series thường tránh đọc nhiều dữ liệu lịch sử không cần thiết.

### 10.3. Nhiều file nhỏ làm tăng overhead

Ngay cả khi bytes cần đọc không lớn, query có thể chậm nếu phải mở rất nhiều file. Mỗi file có overhead metadata, request và lập kế hoạch scan. Compaction giúp hợp nhất các file theo storage policy; với Enterprise Parquet engine, tình trạng compaction backlog có thể ảnh hưởng số file mà query phải đọc.

Không tự xóa Parquet files để giảm file count. File lifecycle và compaction thuộc trách nhiệm storage engine; xóa thủ công có thể làm mất dữ liệu hoặc phá vỡ metadata.

### 10.4. Cache hit không thay thế pruning

Cache giúp đọc file nhanh hơn khi file đã có trong RAM. Nhưng nếu query vẫn chọn hàng trăm file, hàng trăm cột hoặc một khoảng thời gian quá rộng, cache không loại bỏ chi phí xử lý.

Thứ tự tối ưu nên là:

1. Thu hẹp time range.
2. Chọn table và filter series/tag cần thiết.
3. Chỉ projection các cột cần dùng.
4. Chọn aggregate/window phù hợp để giảm dữ liệu trung gian.
5. Sau đó đánh giá cache size/recency theo working set.

## 11. Đọc các dấu hiệu vận hành của read path

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp |
|---|---|---|
| Query mới nhất chậm dù range ngắn | WAL/queryable buffer backlog, ingest pressure hoặc query execution contention | Đối chiếu write rate, WAL flush, buffer size và query concurrency |
| Query lịch sử lần đầu chậm, lần sau nhanh hơn | Cold file cache, object-store latency | So sánh cache warm/cold và latency object storage |
| Query vẫn chậm khi cache warm | Scan quá nhiều file/cột, aggregate/sort nặng hoặc execution memory thiếu | Xem EXPLAIN/ANALYZE, projection, time filter và memory metrics |
| RAM tăng khi query nhiều | File cache, query execution memory, buffers hoặc concurrency | Tách từng ngân sách memory; không quy mọi RAM cho file cache |
| File cache thường xuyên prune/evict | Cache budget nhỏ so với working set hoặc recency window không phù hợp | Đo tập file nóng và tăng budget có kiểm soát |
| Nhiều file Parquet nhỏ | Persistence/compaction chưa theo kịp hoặc workload tạo nhiều file | Xem compaction status và storage metrics |
| Query có dữ liệu mới nhưng chưa thấy điểm vừa ghi | Write chưa qua WAL/query availability, `no_sync` hoặc ingest lag | Kiểm tra response mode, WAL flush và query range |

### 11.1. Đo cache theo workload thay vì đoán

Chọn một tập truy vấn đại diện:

- Dashboard refresh nhanh trên 5–15 phút gần nhất.
- Báo cáo theo giờ/ngày.
- Truy vấn điều tra dữ liệu cũ.
- Truy vấn đọc nhiều field hoặc nhiều thiết bị.

Đo latency nhiều lần trong điều kiện tương đương. So sánh lần đọc đầu với các lần đọc tiếp theo, đồng thời ghi nhận object-store latency, bytes scanned, query memory và concurrency. Không kết luận cache hiệu quả chỉ từ một query chạy nhanh.

### 11.2. Phân biệt query file cache và Last Value Cache

InfluxDB 3 còn có các cache chuyên biệt như Last Value Cache (LVC) cho truy vấn giá trị gần nhất của các field/series đã cấu hình. LVC không phải Parquet file cache:

- File cache giữ file dữ liệu để query scan.
- LVC giữ một số giá trị mới nhất theo cấu hình key/field/count.
- Query cần last-value pattern và cache phù hợp mới tận dụng được LVC.

Không mặc định mọi SELECT gần đây đều đọc LVC hoặc file cache. Xác định loại query và cache cụ thể trước khi tuning.

## 12. Thực hành: đọc cùng một khoảng thời gian qua nhiều lớp

### Bước 1 — Ghi dữ liệu mẫu

~~~text
factory_metrics,site=hcm,device=s17 temperature_c=28.6 1796032800000000000
factory_metrics,site=hcm,device=s17 temperature_c=28.9 1796032860000000000
factory_metrics,site=hcm,device=s17 temperature_c=29.2 1796032920000000000
~~~

Các timestamp trên chỉ minh họa cách tạo dữ liệu; khi thực hành, dùng timestamp thuộc time range bạn sẽ query.

### Bước 2 — Query vùng gần đây

~~~sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '5 minutes'
  AND site = 'hcm'
  AND device = 's17'
ORDER BY time;
~~~

Quan sát thời điểm write, thời điểm WAL flush và thời điểm điểm đo xuất hiện trong query. Không coi response khi `no_sync=true` là bằng chứng WAL persistence đã hoàn tất.

### Bước 3 — Query khoảng đã persist

~~~sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '2 hours'
  AND site = 'hcm'
ORDER BY time;
~~~

Ví dụ này minh họa việc đọc một khoảng thời gian rộng hơn, trong đó phần dữ liệu cũ hơn có thể nằm trong Parquet files còn phần mới hơn nằm trong queryable buffer. Khi cần time-binning/aggregation, dùng đúng hàm và cú pháp trong SQL reference của phiên bản InfluxDB 3 đang chạy; mục tiêu ở đây là quan sát query có thể cần cả recent buffer lẫn persisted files.

### Bước 4 — So sánh cache lạnh và cache ấm

1. Chọn một time range lịch sử có dữ liệu Parquet.
2. Chạy query lần đầu, ghi latency.
3. Chạy lại cùng query, cùng projection và cùng filter.
4. Lặp nhiều lần, ghi median/p95.
5. Nếu có metrics cache, đối chiếu cache hit/miss và object-store bytes/requests.

Lưu ý: cache warm không được bảo đảm chỉ vì query chạy lần thứ hai. File có thể nằm ngoài recency window, bị eviction hoặc cache budget không đủ.

### Bước 5 — Thay đổi một cấu hình trong staging

Thử tăng `--file-cache-size` hoặc `--file-cache-recency` trên môi trường kiểm thử, mỗi lần chỉ thay một tham số. So sánh:

- Query latency với workload nóng.
- Memory sử dụng và execution memory pressure.
- Object-store reads.
- Cache prune/eviction.
- Các query lịch sử ít được truy cập.

Không thay cấu hình production chỉ dựa trên kết quả của một query mẫu.

## 13. Câu hỏi thường gặp

### Dữ liệu có trong WAL nhưng chưa có trong Parquet thì query được không?

Có. Sau WAL persistence, dữ liệu được đưa vào queryable buffer và có thể được truy vấn trước khi Parquet persistence hoàn tất.

### WAL tail có nghĩa dữ liệu chưa bền vững không?

Không. WAL tail là dữ liệu chưa được persist xa hơn WAL; bản thân WAL đã là lớp durable theo tài liệu InfluxDB 3.

### File cache bị xóa có làm mất dữ liệu không?

Không. File cache chỉ là bản cache trong RAM. Parquet file gốc vẫn nằm ở object storage/local object-store backend và có thể được đọc lại.

### Query lịch sử có luôn đọc object storage không?

Không. Nếu file Parquet phù hợp đang ở in-memory file cache và nằm trong recency policy, query có thể đọc từ cache. Nếu cache miss, engine đọc file từ object store.

### Có nên tăng file cache càng lớn càng tốt?

Không. Cache cạnh tranh RAM với write path, query execution memory và hệ điều hành. Cần đo working set, memory pressure và workload trước khi tăng.

### Core và Enterprise có cùng Parquet read path không?

Core luôn dùng Parquet storage engine. Enterprise có Parquet engine cho cluster chưa upgrade, nhưng từ 3.11, cluster mới mặc định dùng upgraded storage engine; cluster cũ cần được upgrade chủ động. Xác định engine trước khi áp dụng hướng dẫn.

## 14. Checklist vận hành

- [ ] Đã xác định đúng sản phẩm: Core hay Enterprise.
- [ ] Với Enterprise, đã xác định Parquet engine, upgraded storage engine hay hybrid migration.
- [ ] Đã phân biệt write buffer, WAL, queryable buffer, Parquet files, file cache và execution memory.
- [ ] Đã kiểm tra WAL flush interval và write acknowledgement mode.
- [ ] Đã hiểu mốc mặc định queryable buffer/persistence chỉ là defaults, không phải SLA.
- [ ] Đã kiểm tra object-store latency và semantics.
- [ ] Query có time range, table, tags và projection phù hợp.
- [ ] Đã đánh giá số file và tình trạng compaction.
- [ ] Đã xác định cache size/recency theo working set và RAM khả dụng.
- [ ] Đang dùng option names đúng phiên bản; tên trước 3.11 đã được nhận diện là deprecated aliases.
- [ ] Đã tách file cache khỏi Last Value Cache và query execution memory.
- [ ] Đã benchmark cold/warm cache với dữ liệu gần production.
- [ ] Không xóa thủ công WAL/Parquet files hoặc thay đổi storage lifecycle ngoài công cụ quản trị được hỗ trợ.

## 15. Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core internals — data durability and read availability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
2. [InfluxDB 3 Enterprise internals — WAL, queryable buffer and Parquet persistence](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/).
3. [InfluxDB 3 Core storage engine — Parquet engine support](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/).
4. [InfluxDB 3 Core configuration options — file cache, recency and cache size](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
5. [InfluxDB 3 Core performance tuning — memory and file cache](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/).
6. [Configure object storage for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/object-storage/).
7. [InfluxDB 3 Enterprise storage engine — upgrade and .pt file format](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/).
8. [InfluxDB 3 Enterprise storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/).
9. [InfluxDB 3 Core Last Value Cache](https://docs.influxdata.com/influxdb3/core/api/cache-last-value/).
10. [InfluxDB 3 Core glossary — WAL and WAL tail](https://docs.influxdata.com/influxdb3/core/reference/glossary/).

**Điểm chốt:** Trong Parquet engine, query có thể đọc dữ liệu mới từ queryable buffer và dữ liệu đã persist từ Parquet files; file cache chỉ tăng tốc đọc những file gần đây, không thay thế WAL hay object storage. Muốn hiểu đúng độ mới và hiệu năng, hãy tách riêng write buffer, WAL, queryable buffer, Parquet, file cache và query execution memory; đồng thời xác định đúng storage engine và phiên bản trước khi áp dụng cấu hình.
