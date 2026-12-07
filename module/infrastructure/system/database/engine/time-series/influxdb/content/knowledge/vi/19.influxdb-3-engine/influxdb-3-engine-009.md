# Giới hạn lưu giữ, phạm vi truy vấn và tài nguyên trong InfluxDB 3 Core

> **Chương:** Bộ máy InfluxDB 3  
> **Phạm vi:** Ba nhóm giới hạn vận hành của InfluxDB 3 Core: retention period ở cấp database, phạm vi thời gian của một truy vấn và ngân sách tài nguyên/cấu trúc mà Core áp dụng. Bài giải thích cơ chế phía sau giới hạn truy vấn khoảng 72 giờ, cách chia truy vấn lịch sử, cách lập kế hoạch retention và cách theo dõi CPU, RAM, cache, số truy vấn đồng thời cùng giới hạn database/table/column.
>
> **Kết quả cần đạt:** Phân biệt được dữ liệu còn được giữ với dữ liệu có thể đọc trong một truy vấn; cấu hình retention đúng khi tạo database; tránh hiểu nhầm 72 giờ là giới hạn ghi dữ liệu hoặc retention; xử lý lỗi vượt query-file limit; và điều chỉnh tài nguyên dựa trên số liệu đo thực tế.

## 1. Ba loại giới hạn không được nhầm lẫn

Khi vận hành InfluxDB 3 Core, câu hỏi “dữ liệu được lưu bao lâu?” không đồng nghĩa với “một truy vấn đọc được bao nhiêu lâu?” hoặc “server chịu được bao nhiêu truy vấn?”.

| Khái niệm | Nó giới hạn điều gì? | Cơ chế chính trong Core |
| --- | --- | --- |
| **Retention period** | Tuổi tối đa của điểm còn được phép truy vấn trong database | Cấu hình ở thời điểm tạo database; kiểm tra theo timestamp của point |
| **Query time range** | Số lượng dữ liệu lịch sử mà một câu query có thể quét | Số Parquet files mà query plan được phép đọc |
| **Resource limits** | Công việc đồng thời, bộ nhớ, CPU, cache và kích thước catalog | Các tham số influxdb3 serve cùng giới hạn database/table/column |
| **Physical cleanup** | Khi file đã hết hạn được xóa khỏi storage | Retention enforcement và delete grace period |

Ví dụ, một database có retention 30 ngày có thể vẫn chứa dữ liệu 30 ngày, nhưng một query đơn lẻ trong Core chỉ quét được khoảng 72 giờ theo mặc định. Muốn phân tích đủ 30 ngày, ứng dụng cần chia thành nhiều truy vấn có time range nhỏ hơn hoặc dùng nền tảng phù hợp với truy vấn lịch sử dài.

~~~mermaid
flowchart TD
    A["Point được ghi với timestamp"] --> B{"Timestamp còn trong retention?"}
    B -->|"Không"| C["Không còn queryable"]
    B -->|"Có"| D["Đi vào phạm vi dữ liệu có thể truy vấn"]
    D --> E{"Query có vượt query-file-limit?"}
    E -->|"Có"| F["Query lỗi / cần thu hẹp phạm vi"]
    E -->|"Không"| G["DataFusion thực thi query"]
    G --> H["Cần đủ CPU, RAM, cache và slot đồng thời"]
~~~

Trong InfluxDB 3 Core, retention được áp dụng ở cấp database. Giới hạn query-file lại phụ thuộc số file Parquet mà câu truy vấn phải truy cập. Hai giới hạn này độc lập với nhau.

---

## 2. Retention period trong InfluxDB 3 Core

### 2.1. Mặc định là không hết hạn

Nếu tạo database mà không chỉ định retention period, dữ liệu không tự hết hạn. Có thể đặt retention ngay khi tạo database bằng CLI:

~~~bash
influxdb3 create database --retention-period 30d telemetry_hot
~~~

Hoặc tạo database không hết hạn:

~~~bash
influxdb3 create database --retention-period none telemetry_archive
~~~

Với HTTP API, gửi POST tới /api/v3/configure/database:

~~~http
POST http://localhost:8181/api/v3/configure/database
Authorization: Bearer <ADMIN_TOKEN>
Content-Type: application/json

{
  "db": "telemetry_hot",
  "retention_period": "30d"
}
~~~

Nếu bỏ retention_period, database không hết hạn. Ví dụ trên đặt thời gian lưu giữ 30 ngày tính theo timestamp của từng point.

### 2.2. Đơn vị và ý nghĩa retention

| Giá trị | Ý nghĩa |
| --- | --- |
| 1h | 1 giờ; mức tối thiểu thực tế được tài liệu hóa |
| 24h | 24 giờ |
| 7d | 7 ngày |
| 4w | 28 ngày |
| 1mo | 30 ngày |
| 90d | 90 ngày |
| 1y | 365 ngày |
| none | Không hết hạn |

mo và y là đơn vị quy ước cố định trong retention: một tháng bằng 30 ngày và một năm bằng 365 ngày. Không dùng chúng như phép tính tháng lịch hoặc năm nhuận.

Tài liệu retention chi tiết liệt kê các đơn vị h, d, w, mo, y, đồng thời ghi phút và giây không được hỗ trợ; trang hướng dẫn tạo database có đoạn liệt kê thêm m. Để cấu hình ổn định giữa các release, nên dùng các đơn vị từ một giờ trở lên và kiểm tra lệnh trợ giúp của binary đang triển khai nếu cần đơn vị phút.

### 2.3. Giá trị 0 không có nghĩa là vô hạn

Đây là khác biệt quan trọng giữa Core và cách hiểu quen thuộc từ InfluxDB 1.x/2.x:

- Trong InfluxDB 3 Core, 0d hoặc 0h có nghĩa dữ liệu hết hạn ngay ở thời điểm kiểm tra truy vấn.
- Dùng none nếu muốn retention vô hạn.
- Không chuyển cấu hình 0d từ một hệ thống TSM cũ sang Core mà không kiểm tra ý nghĩa.

Một database tạo với retention bằng 0 có thể khiến mọi point không còn queryable. Không dùng giá trị này như một cách tắt retention.

### 2.4. Retention là bất biến sau khi tạo database

Trong InfluxDB 3 Core, retention period chỉ được đặt khi tạo database. Không thể cập nhật retention của database đã tồn tại.

Nếu database telemetry_hot đang có retention 30 ngày và nghiệp vụ muốn tăng lên 90 ngày, quy trình là:

1. Tạo database mới với retention 90 ngày.
2. Chuyển hoặc backfill dữ liệu cần giữ sang database mới.
3. Xác minh số điểm, time range, tag và field.
4. Chuyển writer/query sang database mới theo kế hoạch.
5. Chỉ xóa database cũ khi đã xác nhận dữ liệu và ứng dụng hoạt động đúng.

Ví dụ tạo database đích:

~~~bash
influxdb3 create database --retention-period 90d telemetry_90d
~~~

Không có lệnh alter database trong Core để thay retention period sau khi tạo. InfluxDB 3 Enterprise hỗ trợ cập nhật retention và retention ở cấp table; không áp dụng khả năng này cho Core.

### 2.5. Retention áp dụng theo timestamp của point

Tuổi của dữ liệu được tính từ timestamp gắn với point, không phải thời điểm client gửi request.

Ví dụ database có retention 30 ngày:

- Point có timestamp 20 ngày trước: vẫn nằm trong retention.
- Point có timestamp 45 ngày trước: đã ngoài retention.
- Một batch gửi lại dữ liệu 45 ngày trước không làm dữ liệu trở thành mới chỉ vì request vừa đến server.

Điều này đặc biệt quan trọng với gateway có buffer, thiết bị mất kết nối hoặc job backfill. Một point có timestamp cũ hơn retention có thể bị từ chối khi ghi; write response có thể báo 400 Bad Request và mô tả các point bị reject.

### 2.6. Hết hạn truy vấn và xóa vật lý là hai thời điểm khác nhau

Core lọc point hết hạn khỏi kết quả query ngay theo retention period. Tuy nhiên, file chứa point hết hạn có thể còn trong storage một khoảng thời gian trước khi được xóa hoặc viết lại hoàn toàn.

Các tham số lifecycle mặc định được tài liệu hóa:

| Tham số | Mặc định | Vai trò |
| --- | --- | --- |
| --retention-check-interval | 30m | Chu kỳ kiểm tra và thực thi retention |
| --delete-grace-period | 24h | Khoảng chờ trước khi xóa dữ liệu vĩnh viễn |

Vì vậy, không suy luận rằng dung lượng ổ đĩa hoặc object storage phải giảm đúng vào thời điểm point vừa hết hạn. Nếu mục tiêu là giải phóng dung lượng, cần quan sát quá trình cleanup và compaction; nếu mục tiêu là xóa dữ liệu theo yêu cầu tuân thủ, cần xác minh cả trạng thái query lẫn việc xóa vật lý theo quy trình quản trị dữ liệu.

---

## 3. Giới hạn phạm vi truy vấn khoảng 72 giờ

### 3.1. Core tối ưu cho truy vấn dữ liệu gần đây

Tài liệu InfluxDB 3 Core hiện mô tả phạm vi thời gian của một query bị giới hạn khoảng 72 giờ, áp dụng cho cả dữ liệu gần đây và dữ liệu lịch sử. Core hỗ trợ SQL và InfluxQL; Flux của InfluxDB 2.x không được hỗ trợ trong Core.

Điều quan trọng là giới hạn 72 giờ:

- Không phải retention period.
- Không có nghĩa chỉ được ghi dữ liệu trong 72 giờ gần nhất.
- Không có nghĩa timestamp lịch sử bị từ chối chỉ vì quá 72 giờ.
- Là giới hạn phạm vi mà một truy vấn đơn lẻ có thể đọc hiệu quả theo cấu hình file mặc định.

InfluxData đã nêu rõ Core cho phép ghi dữ liệu có timestamp lịch sử, nhưng phạm vi thời gian của một query vẫn bị giới hạn theo giờ do cách tổ chức và truy cập Parquet files.

### 3.2. Vì sao query-file-limit tạo ra giới hạn gần 72 giờ?

Core chia dữ liệu theo các khối thời gian và lưu dữ liệu đã snapshot thành Parquet files. Theo cấu hình mặc định:

- gen1-duration là 10m.
- Một file generation 1 được tổ chức theo table và block thời gian.
- query-file-limit mặc định là 432 Parquet files cho một query.
- 432 block × 10 phút tương đương 4.320 phút, tức 72 giờ.

~~~mermaid
flowchart LR
    A["Dữ liệu theo timestamp"] --> B["Các block 10 phút"]
    B --> C["Parquet files theo table / block"]
    C --> D["Query plan chọn các file cần đọc"]
    D --> E{"Số file <= 432?"}
    E -->|"Có"| F["Thực thi"]
    E -->|"Không"| G["Trả lỗi vượt query-file-limit"]
~~~

72 giờ là mức quy đổi gần đúng từ hai mặc định trên, không phải bảo đảm mọi query đều đọc được đủ 72 giờ. Một query có thể chạm giới hạn sớm hơn tùy số table/file cần truy cập, cách dữ liệu được ingest và số file thực tế trong các block thời gian.

### 3.3. query-file-limit là giới hạn file, không phải số giờ cứng

Tham số:

- CLI: --query-file-limit
- Environment variable: INFLUXDB3_QUERY_FILE_LIMIT
- Mặc định: 432

Nếu query cần truy cập nhiều Parquet files hơn giới hạn, Core trả lỗi thay vì tiếp tục quét không giới hạn.

Cũng có tham số gen1-duration:

- CLI: --gen1-duration
- Environment variable: INFLUXDB3_GEN1_DURATION
- Mặc định: 10m
- Giá trị hỗ trợ: 1m, 5m, 10m

Không nên tự đổi gen1-duration chỉ để cố mở rộng query range. Block ngắn hơn tạo nhiều file hơn trong cùng một khoảng thời gian; tác động thực tế cần được đo bằng workload và số table.

### 3.4. Vì sao đọc nhiều file làm query chậm và tốn RAM?

Khi query lập kế hoạch và thực thi, DataFusion cần đọc metadata và row groups từ những Parquet files liên quan. Nếu các file không nằm trong cache, Core còn phải truy cập object storage để lấy metadata và dữ liệu.

Số file tăng có thể dẫn tới:

- Nhiều metadata và row groups cần xử lý.
- Tăng mức sử dụng RAM trong query execution.
- Tăng số request GET đến object storage; tài liệu cấu hình cảnh báo có thể phát sinh tới hai GET cho mỗi file.
- Tăng thời gian lập kế hoạch và thực thi.
- Tăng nguy cơ cạn memory pool hoặc tiến trình bị hệ điều hành kết thúc do OOM.

Vì vậy, query-file-limit vừa là giới hạn triển khai vừa là cơ chế bảo vệ tài nguyên.

### 3.5. Có thể tăng query-file-limit không?

Có thể cấu hình giá trị cao hơn khi khởi động server. Tuy nhiên, tài liệu Core khuyến nghị giữ mặc định và thu hẹp time range trước.

Chỉ xem xét tăng giới hạn sau khi:

1. Đã xác định query cần đọc nhiều file vì lý do nghiệp vụ.
2. Đã đo RAM, CPU, thời gian query và độ trễ object storage.
3. Đã thử với dữ liệu và tải gần production.
4. Có đủ headroom để chịu metadata, row groups và cache.
5. Có giám sát OOM và phương án quay lại cấu hình trước.

Không tăng giới hạn chỉ để làm một dashboard hoặc báo cáo chạy được mà chưa đánh giá chi phí bộ nhớ và object storage. Enterprise có compactor để hợp nhất, sắp xếp lại Parquet files và hỗ trợ truy vấn lịch sử dài hơn; đây là khác biệt kiến trúc quan trọng giữa hai edition.

---

## 4. Cách truy vấn lịch sử dài hơn trong Core

### 4.1. Luôn giới hạn time range tường minh

Với SQL, sử dụng WHERE time để giới hạn khoảng:

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
ORDER BY time;
~~~

Với InfluxQL, duration syntax khác SQL:

~~~sql
SELECT MEAN("cpu_usage")
FROM "cpu"
WHERE time >= now() - 24h
GROUP BY time(5m);
~~~

Core hỗ trợ SQL và InfluxQL. Không đưa query Flux vào InfluxDB 3 Core vì Flux không được hỗ trợ trong sản phẩm này.

### 4.2. Chia lịch sử thành các đoạn liên tiếp

Nếu cần phân tích 30 ngày, không gửi một query duy nhất với phạm vi 30 ngày. Hãy chia thành các đoạn ngắn, ví dụ 24 giờ hoặc ngắn hơn nếu query chạm nhiều file.

Ví dụ hai đoạn liên tiếp:

~~~sql
-- Đoạn 1
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= TIMESTAMP '2026-11-01T00:00:00Z'
    AND time < TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY window_start, host;

-- Đoạn 2
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= TIMESTAMP '2026-11-02T00:00:00Z'
    AND time < TIMESTAMP '2026-11-03T00:00:00Z'
GROUP BY window_start, host;
~~~

Dùng khoảng nửa mở [start, stop):

- start được bao gồm.
- stop bị loại trừ.
- Điểm đúng nửa đêm ngày 2 chỉ thuộc đoạn 2.
- Hai đoạn liền nhau không đếm lại điểm tại ranh giới.

Nên bắt đầu với các đoạn 24 giờ thay vì cố dùng đủ 72 giờ. 72 giờ chỉ là mức gần đúng theo mặc định; số file thực tế có thể khiến query chạm giới hạn sớm hơn.

### 4.3. Gộp kết quả từng đoạn đúng theo phép tổng hợp

Khi chia query, không phải mọi aggregate đều có thể gộp bằng cách cộng hoặc lấy trung bình đơn giản.

| Kết quả từng đoạn | Cách kết hợp |
| --- | --- |
| SUM | Cộng các tổng của các đoạn không chồng lấn |
| COUNT | Cộng số đếm nếu mỗi điểm chỉ thuộc một đoạn |
| MIN / MAX | Lấy min/max của các kết quả đoạn |
| AVG | Giữ SUM và COUNT, sau đó tính tổng / tổng số mẫu |
| COUNT DISTINCT | Không cộng distinct count của các đoạn; phải hợp nhất tập định danh hoặc tính distinct trên phạm vi cần báo cáo |
| Percentile/quantile | Không lấy trung bình percentile của từng đoạn; cần tính lại từ dữ liệu phù hợp hoặc dùng phương pháp xấp xỉ có chủ đích |

Ví dụ, đoạn A có 100 mẫu trung bình 20 và đoạn B có 10 mẫu trung bình 80. Trung bình toàn bộ là (100×20 + 10×80) / 110 = 25.45, không phải (20+80)/2 = 50.

Với counter snapshot, không cộng các snapshot. Cần chuyển thành delta theo từng series, xử lý reset/rollover và xác định baseline ở ranh giới đoạn trước khi cộng lượng tăng.

### 4.4. Lưu ý cửa sổ tổng hợp tại ranh giới đoạn

Nếu một bin 5 phút cắt ngang ranh giới giữa hai query chunk, việc tính riêng từng chunk có thể tạo hai phần của cùng một bin. Có hai cách:

- Chọn chunk boundary trùng với bin boundary.
- Lấy thêm dữ liệu ở biên, tính lại bin bị cắt và chỉ giữ một kết quả cuối cùng cho bin đó.

Với tumbling window, tốt nhất đặt các mốc chunk theo bội số của interval tổng hợp. Với sliding window, cần overlap có chủ đích và phải tránh cộng các kết quả chồng lấn.

### 4.5. Query file limit lỗi: thứ tự xử lý

Khi query báo vượt số Parquet files:

1. Thu hẹp time range.
2. Chỉ truy vấn table/field cần thiết.
3. Bỏ SELECT * nếu không cần mọi cột.
4. Tách báo cáo lịch sử thành các chunk nhỏ.
5. Kiểm tra số table và độ dài gen1-duration.
6. Đo RAM và object storage request trước khi cân nhắc tăng query-file-limit.

Không lặp lại cùng một query quá rộng nhiều lần với kỳ vọng lần sau sẽ tự thành công. Nếu query plan vẫn phải đọc cùng số file, giới hạn vẫn còn.

---

## 5. Giới hạn database, table và column

Ngoài query-file limit, Core có các giới hạn cấu trúc catalog được tài liệu hóa:

| Tài nguyên | Giới hạn trong Core | Phạm vi |
| --- | ---: | --- |
| Database | 5 | Toàn bộ instance |
| Table | 2.000 | Tổng số table trên tất cả database |
| Column | 500 | Mỗi table, bao gồm cột time |

Mỗi table có một cột time, vì vậy tối đa còn 499 cột kết hợp giữa tag và field.

### 5.1. Hệ quả khi chia database

Vì Core tối đa 5 database, không nên tạo một database mới cho từng thiết bị, host hoặc tenant nhỏ. Database là đơn vị lưu trữ và retention; table là đơn vị schema/measurement bên trong database.

Khi cần nhiều retention period khác nhau, có thể cân nhắc tách database theo vòng đời dữ liệu, nhưng phải tính cả giới hạn 5 database và chi phí vận hành/migration.

### 5.2. Hệ quả khi tạo nhiều table

Giới hạn table là tổng của toàn instance, không phải 2.000 table cho mỗi database.

Nhiều table với tập tag/field tập trung có thể giúp query xác định file phù hợp tốt hơn. Tuy nhiên, khi dùng cloud object storage, nhiều table có thể làm tăng số PUT khi dữ liệu được persist thành Parquet, từ đó tăng chi phí và tải object storage.

Không tạo table riêng cho mỗi giá trị tag. Ví dụ, không nên tạo cpu_edge_01, cpu_edge_02, cpu_edge_03 nếu các host có cùng schema; hãy giữ một table cpu và dùng tag host.

### 5.3. Hệ quả của giới hạn 500 column

Nếu một table có quá nhiều tag key và field key, write có thể bị từ chối khi vượt 500 cột.

Một schema rộng cũng làm tăng chi phí metadata và có thể ảnh hưởng hiệu năng. Không biến mỗi thuộc tính tùy biến của sự kiện thành một field key mới nếu có thể chuẩn hóa mô hình dữ liệu tốt hơn.

Trước khi thêm cột mới ở quy mô lớn, kiểm tra schema hiện tại, số cột đã dùng và nguồn tạo ra tên field/tag động.

---

## 6. Ngân sách CPU, RAM và truy vấn đồng thời

### 6.1. Query execution memory pool

Tham số:

- Tên từ InfluxDB 3.11 trở đi: --exec-mem-pool-size
- Tên cũ trước 3.11: --exec-mem-pool-bytes
- Mặc định: 20% RAM khả dụng

Memory pool này được dùng cho query processing và các hoạt động quản lý dữ liệu nội bộ. Giá trị có thể khai báo bằng phần trăm hoặc kích thước có đơn vị, ví dụ 8gb.

Không đồng nghĩa toàn bộ RAM còn lại đều rảnh cho hệ điều hành. Core còn có cache, WAL, thread runtime, buffer và các tiến trình khác trên máy.

### 6.2. Data file cache

Tham số:

- Tên mới từ 3.11: --file-cache-size
- Tên cũ: --parquet-mem-cache-size
- Mặc định: 20% RAM khả dụng
- --file-cache-recency mặc định: 5h

File cache giữ các data files được truy cập thường xuyên trong bộ nhớ. file-cache-recency xác định độ gần đây của dữ liệu được đưa vào cache khi truy vấn; dữ liệu cũ hơn cửa sổ này có thể không được cache.

Hai tham số memory pool và file cache là hai ngân sách riêng. Không cộng chúng một cách máy móc rồi kết luận tiến trình chỉ dùng đúng 40% RAM; hãy quan sát tổng RSS, áp lực bộ nhớ và cache thực tế.

### 6.3. Thread allocation

DataFusion xử lý:

- Query execution.
- Aggregation và transformation.
- Snapshot, sort/dedupe.
- Tạo Parquet files.

Mặc định --num-datafusion-threads dùng tất cả CPU cores khả dụng. IO runtime cũng mặc định dùng parallelism khả dụng để xử lý HTTP request và parse Line Protocol.

Chỉ giảm số thread khi Core chia sẻ máy với workload khác hoặc khi số liệu CPU cho thấy cần giới hạn. Đừng đặt thread thấp tùy tiện vì có thể làm giảm cả throughput ghi lẫn tốc độ query/snapshot.

### 6.4. Giới hạn truy vấn đồng thời từ InfluxDB 3.12+

Tham số --max-concurrent-queries giới hạn số query chạy cùng lúc. Query vượt giới hạn được đưa vào hàng đợi chờ slot.

Theo cấu hình hiện hành, mặc định là:

max(50, 4 × P)

Trong đó P là effective query parallelism, bằng giá trị nhỏ hơn giữa số CPU cores và số --num-datafusion-threads.

Từ InfluxDB 3.12+, mặc định này là hữu hạn và có cơ chế queue. Các bản trước có hành vi mặc định khác; không áp dụng công thức hiện tại cho release cũ nếu chưa kiểm tra cấu hình thực tế.

Nếu đặt explicit limit thấp hơn max(16, P), server ghi cảnh báo khi khởi động. Giới hạn quá thấp có thể tuần tự hóa phần lớn truy vấn và chỉ phù hợp thử nghiệm.

### 6.5. Backpressure khi WAL buffer đầy trong 3.12+

InfluxDB 3.12+ thực thi giới hạn WAL buffer. Khi buffer đạt ngưỡng, write mới có thể nhận HTTP 429 Too Many Requests cùng thông báo buffer đầy và yêu cầu thử lại sau khi flush giải phóng chỗ.

Client ghi cần:

- Xử lý 429 như tín hiệu backpressure tạm thời.
- Tuân theo hướng dẫn retry của server.
- Dùng retry có giới hạn và backoff.
- Không gửi vòng lặp retry dồn dập làm tăng tải.
- Theo dõi tốc độ ghi, độ trễ flush và lượng dữ liệu chờ.

Đây là cơ chế bảo vệ tài nguyên trong quá trình ingest, khác với lỗi query-file-limit khi đọc dữ liệu.

---

## 7. Đọc các dấu hiệu quá tải và chọn cách xử lý

| Triệu chứng | Giới hạn có thể liên quan | Hành động đầu tiên |
| --- | --- | --- |
| Query lỗi vì quá nhiều Parquet files | query-file-limit | Thu hẹp time range, giảm số table/field |
| Query chạy lâu khi đọc dữ liệu cũ | File cache không chứa dữ liệu cũ; nhiều object-store reads | Chia nhỏ query, kiểm tra cache và latency storage |
| OOM hoặc memory pool exhausted | Query quá rộng, nhiều row groups, memory pool/cache cạnh tranh | Giảm phạm vi, giảm concurrency, đo memory |
| Query xếp hàng | max-concurrent-queries | Kiểm tra số query đồng thời và thời gian giữ slot |
| CPU bão hòa | Thread allocation hoặc query nặng | Theo dõi CPU từng core/thread và tối ưu query |
| Write trả 429 | WAL buffer đạt giới hạn | Backoff/retry, theo dõi flush và ingest burst |
| Write bị từ chối do schema | Quá 500 columns/table hoặc kiểu field không tương thích | Kiểm tra schema và dữ liệu gửi vào |
| Không tạo được database | Đã đạt giới hạn 5 database | Kiểm tra catalog và quy hoạch database |
| Query không thấy dữ liệu cũ | Retention đã hết hạn | Kiểm tra retention và timestamp của point |

### 7.1. Không tăng memory pool ngay khi thấy OOM

OOM có thể đến từ query quá rộng, quá nhiều Parquet files, cache, compaction/snapshot hoặc workload ghi cùng lúc. Tăng memory pool trong khi cache và các hoạt động khác cũng chiếm RAM có thể làm áp lực bộ nhớ lớn hơn.

Trình tự điều tra:

1. Xác định query nào gây lỗi và time range của nó.
2. Kiểm tra số table, field và file cần truy cập.
3. Thu hẹp query rồi đo lại.
4. Kiểm tra RAM toàn tiến trình, swapping và OOM log.
5. Xác định query concurrency và thời gian query giữ slot.
6. Chỉ điều chỉnh pool/cache/thread sau khi biết nút thắt.

### 7.2. Theo dõi CPU, RAM, IO và object storage

Performance guide của InfluxData khuyến nghị thiết lập baseline trước khi tuning:

- CPU usage từng core; tìm trường hợp một core 100% trong khi các core khác nhàn rỗi.
- Memory consumption và mức sử dụng query execution pool.
- OOM, swapping và garbage collection.
- Write throughput và query response time.
- Disk IO wait hoặc latency object storage.
- Request GET/PUT và chi phí object storage khi triển khai trên cloud.

Thay đổi một tham số mỗi lần và chạy lại workload gần production. Ghi lại cấu hình, kết quả và giới hạn trước/sau để có thể hoàn tác.

---

## 8. Quy tắc phiên bản khi cấu hình Core

Một số tên cấu hình đã đổi trong InfluxDB 3 Core 3.11.0. Tên cũ vẫn được hỗ trợ dưới dạng alias deprecated trong các release mới, nhưng server ghi cảnh báo khi sử dụng.

| Tên hiện hành từ 3.11 | Tên trước 3.11 |
| --- | --- |
| --exec-mem-pool-size | --exec-mem-pool-bytes |
| --file-cache-size | --parquet-mem-cache-size |
| --file-cache-recency | --parquet-mem-cache-query-path-duration |
| --force-snapshot-mem-size | --force-snapshot-mem-threshold |
| --wal-max-buffered-writes | --wal-max-write-buffer-size |

Không đưa tên mới vào cấu hình của server trước 3.11: CLI cũ có thể từ chối option không nhận diện, còn environment variable không nhận diện có thể bị bỏ qua.

Một số thay đổi đáng chú ý:

| Phiên bản | Hành vi cần nhớ |
| --- | --- |
| Trước 3.11 | Dùng tên cấu hình cũ cho memory pool/cache và các option đã đổi tên |
| 3.11+ | Tên cấu hình mới; alias cũ vẫn được nhận nhưng deprecated |
| 3.12+ | max-concurrent-queries có mặc định hữu hạn và query vượt giới hạn được queue; WAL buffer limit được thực thi |

Trước khi triển khai, kiểm tra influxdb3 serve --help-all và startup log của đúng binary thay vì sao chép cấu hình từ một máy chạy release khác.

---

## 9. Core và Enterprise khác nhau ở đâu?

| Năng lực | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- |
| Retention | Database-level, đặt khi tạo, không đổi sau đó | Có database/table-level retention và khả năng cập nhật |
| Query lịch sử dài | Query đơn bị giới hạn khoảng 72 giờ theo mặc định file limit | Compactor hợp nhất và sắp xếp lại Parquet files để hỗ trợ truy vấn dài hơn |
| Compaction lịch sử | Không có compactor Enterprise để hợp nhất generation 1 files | Có compactor và các generation file lớn hơn |
| Mục tiêu điển hình | Dữ liệu gần đây, ingest, monitoring, alerting và xử lý realtime | Phân tích lịch sử dài, workload production và nhu cầu quản trị nâng cao |

Nếu workload cần báo cáo liên tục nhiều tuần/tháng trong một query, retention table-level hoặc compaction lịch sử, hãy đánh giá Enterprise. Nếu giữ Core, thiết kế pipeline chia query, downsample và lưu aggregate theo nhu cầu.

---

## 10. Thực hành: Lập kế hoạch retention và query cho hệ telemetry

Giả sử hệ thống có ba loại dữ liệu:

- CPU và memory metrics: cần truy vấn realtime, giữ 30 ngày.
- Cảm biến môi trường: cần giữ 90 ngày.
- Log sự kiện audit: cần lưu lâu dài theo chính sách riêng.

### Bước 1 — Xác định retention theo nhu cầu

| Nhóm dữ liệu | Retention dự kiến | Lý do |
| --- | --- | --- |
| telemetry_hot | 30d | Dashboard và điều tra vận hành gần đây |
| sensor_archive | 90d | Phân tích xu hướng cảm biến |
| audit_events | none | Lưu vô hạn nếu chính sách yêu cầu |

Core chỉ cho tối đa 5 database trên toàn instance. Cần cân nhắc số database trước khi tách theo retention. Retention ở Core là cấp database, không phải mỗi table có một thời hạn riêng.

### Bước 2 — Tạo database

~~~bash
influxdb3 create database --retention-period 30d telemetry_hot
influxdb3 create database --retention-period 90d sensor_archive
influxdb3 create database --retention-period none audit_events
~~~

Các lệnh trên minh họa cấu hình tại thời điểm tạo. Nếu retention cần đổi sau này, phải tạo database mới và migrate.

### Bước 3 — Query dữ liệu nóng trong 24 giờ

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
ORDER BY time;
~~~

Đây là query có phạm vi nhỏ hơn mặc định khoảng 72 giờ, thường phù hợp hơn cho dashboard gần realtime.

### Bước 4 — Chia báo cáo 30 ngày thành các query 24 giờ

Tạo 30 cặp start/stop UTC liên tiếp. Mỗi cặp dùng khoảng [start, stop) và query từng đoạn riêng. Sau đó hợp nhất kết quả theo đúng phép tổng hợp:

- Cộng tổng request của các đoạn không chồng lấn.
- Với average, giữ tổng và số mẫu.
- Với distinct count, hợp nhất định danh trước khi đếm.
- Với counter, tính delta đúng qua ranh giới và reset.

Không mặc định một query 72 giờ luôn thành công chỉ vì phép quy đổi 432 × 10 phút bằng 72 giờ.

### Bước 5 — Mô phỏng lỗi query-file-limit

Nếu một query 60 giờ bị từ chối:

1. Chạy lại trên các đoạn 24 giờ.
2. Nếu vẫn lỗi, giảm còn 12 giờ hoặc 6 giờ.
3. Kiểm tra query có chạm nhiều table hay không.
4. Kiểm tra số file và object-store latency.
5. Chỉ sau đó mới đánh giá có nên tăng --query-file-limit.

### Bước 6 — Kiểm tra tài nguyên

Ghi nhận trước và sau mỗi thay đổi:

- CPU per core.
- RAM tiến trình và query memory pool.
- File cache hit/miss nếu có metric tương ứng.
- Query latency và số query đang chờ.
- Write throughput, WAL flush và số phản hồi 429.
- Object storage GET/PUT và latency.

Không chọn một cấu hình RAM/CPU chỉ dựa trên số liệu của máy khác; phải benchmark theo schema, cardinality, số table và kiểu truy vấn thực tế.

### Tiêu chí hoàn thành

- [ ] Phân biệt retention period với query time range.
- [ ] Biết retention mặc định, đơn vị và ý nghĩa none/0d.
- [ ] Hiểu retention Core không thể thay đổi sau khi tạo database.
- [ ] Giải thích được vì sao query range mặc định khoảng 72 giờ.
- [ ] Biết query-file-limit và gen1-duration ảnh hưởng đến phạm vi query.
- [ ] Chia được truy vấn lịch sử thành các chunk không chồng lấn.
- [ ] Biết cách kết hợp đúng SUM, COUNT, AVG và distinct count.
- [ ] Nắm giới hạn 5 database, 2.000 table và 500 column/table.
- [ ] Hiểu memory pool, file cache, DataFusion threads và query concurrency.
- [ ] Phân biệt thay đổi cấu hình ở 3.11+ và 3.12+.

---

## 11. Checklist vận hành production

### Retention

- [ ] Chọn retention theo yêu cầu nghiệp vụ, pháp lý và chi phí lưu trữ.
- [ ] Ghi rõ retention là database-level trong Core.
- [ ] Không dùng 0d với ý nghĩa vô hạn.
- [ ] Dùng none nếu dữ liệu không hết hạn.
- [ ] Lập kế hoạch migrate nếu muốn đổi retention.
- [ ] Phân biệt thời điểm query loại dữ liệu hết hạn với thời điểm file được xóa vật lý.
- [ ] Kiểm tra point đến muộn có timestamp nằm ngoài retention.

### Query scope

- [ ] Có time predicate rõ ràng.
- [ ] Giữ mỗi query trong phạm vi phù hợp với file limit.
- [ ] Ưu tiên chunk 24 giờ hoặc nhỏ hơn khi xử lý lịch sử dài.
- [ ] Dùng [start, stop) để các chunk không đếm trùng biên.
- [ ] Không cộng kết quả sliding window.
- [ ] Không lấy trung bình các average mà bỏ qua số mẫu.
- [ ] Không dùng Flux trong InfluxDB 3 Core.

### Tài nguyên

- [ ] Kiểm tra query-file-limit và gen1-duration.
- [ ] Theo dõi RAM, cache, CPU và object storage.
- [ ] Theo dõi query queue khi dùng Core 3.12+.
- [ ] Xử lý HTTP 429 do WAL buffer đầy bằng backoff/retry.
- [ ] Giữ catalog trong giới hạn database/table/column.
- [ ] Chỉ thay đổi một tham số mỗi lần và benchmark trước/sau.
- [ ] Xác nhận tên cấu hình đúng release 3.11/3.12 trở lên.

**Ghi nhớ:** Retention quyết định point còn queryable theo tuổi dữ liệu; query-file-limit quyết định một query có thể đọc bao nhiêu Parquet files; RAM, CPU, cache và concurrency quyết định workload đó có thể chạy ổn định hay không. Trong Core, retention được đặt khi tạo database và query lịch sử dài nên được chia thành các đoạn nhỏ. Đừng biến giới hạn gần 72 giờ thành một giả định về thời gian lưu trữ, cũng đừng tăng file limit trước khi hiểu chi phí RAM và object storage.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — retention mặc định, đơn vị, thời hạn tối thiểu, 0d, none và tính bất biến.
2. [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — cấu hình retention qua CLI/API và khác biệt schema mode.
3. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL, không hỗ trợ Flux và giới hạn query time range khoảng 72 giờ.
4. [InfluxData — Update on InfluxDB 3 Core’s 72-hour limitation](https://www.influxdata.com/blog/influxdb3-open-source-public-alpha-jan-27/) — lý do query-file limit tồn tại, block 10 phút, Parquet và tác động object storage.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — query-file-limit, gen1-duration, memory, cache, concurrency, thread và lifecycle defaults.
6. [InfluxDB 3 Core — Manage databases and resource limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) — tối đa 5 database, 2.000 table và 500 column mỗi table.
7. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/) — CPU, RAM, IO, cache, query và write tuning.
8. [InfluxDB 3 Core — Troubleshoot write issues](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — write response, rejected points, retention và write performance.
9. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — khác biệt về table-level retention và khả năng cập nhật retention.
10. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — đối chiếu thay đổi và tính năng theo release.
