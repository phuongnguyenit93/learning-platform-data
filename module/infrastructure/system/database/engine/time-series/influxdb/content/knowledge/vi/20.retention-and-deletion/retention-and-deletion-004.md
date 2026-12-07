# Database retention trong InfluxDB 3 và giới hạn thay đổi cấu hình

> **Chương:** Lưu giữ và xóa  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB; thực hành thu thập, lưu giữ và vận hành.

## 1. Database retention là gì?

Retention period xác định tuổi tối đa của dữ liệu được giữ trong database. InfluxDB xác định tuổi của một point dựa trên timestamp của point đó so với thời điểm hiện tại, không dựa trên lúc Telegraf gửi dữ liệu hay lúc server nhận write.

Ví dụ database có retention 30 ngày:

- Point có timestamp cách hiện tại 10 ngày: còn trong thời hạn.
- Point có timestamp cách hiện tại 31 ngày: đã hết hạn.
- Một point được gửi hôm nay nhưng mang timestamp của 45 ngày trước: đã nằm ngoài thời hạn ngay khi được ghi.

Retention là chính sách vòng đời dữ liệu ở cấp database (hoặc table trong Enterprise). Nó khác với điều kiện `WHERE time >= ...` của một câu query:

- `WHERE` chỉ giới hạn những hàng được trả về trong lần query đó.
- Retention xác định mốc dữ liệu không còn được phép xuất hiện trong query, kể cả khi query không đặt time filter.
- Retention enforcement service tiếp tục xử lý dữ liệu hết hạn để thu hồi storage theo cơ chế của sản phẩm.

```mermaid
flowchart TD
    A["Point được ghi với timestamp"] --> B["So timestamp với now - retention_period"]
    B --> C{"Point còn trong thời hạn?"}
    C -->|"Có"| D["Có thể truy vấn"]
    C -->|"Không"| E["Bị lọc khỏi query"]
    E --> F["Retention enforcement service"]
    F --> G["Xóa file đã hết hạn hoặc rewrite file hỗn hợp"]
```

**Điểm quan trọng:** hết hạn về mặt truy vấn xảy ra trước khi dữ liệu được xóa vật lý. Không dùng việc object vẫn tồn tại trong bucket để kết luận point còn queryable; cũng không coi point đã biến mất khỏi query là bằng chứng mọi byte đã được thu hồi.

## 2. Retention trong các thế hệ InfluxDB

Tên gọi và phạm vi cấu hình thay đổi qua các thế hệ:

| Thế hệ | Đơn vị cấu hình | Cách hiểu |
| --- | --- | --- |
| InfluxDB 1.x | Retention Policy (RP) trong database | RP mô tả thời gian lưu giữ, đồng thời gắn với shard-group duration và replication factor trong cluster |
| InfluxDB 2.x / Cloud TSM | Bucket retention | Mỗi bucket có thời hạn lưu giữ; bucket cũng là đơn vị tổ chức dữ liệu |
| InfluxDB 3 Core | Database retention period | Database chứa nhiều table; retention được đặt ở cấp database |
| InfluxDB 3 Enterprise | Database và table retention | Database đặt mặc định; table có thể override bằng thời hạn riêng |
| InfluxDB 3 Cloud | Database và table retention | Database retention có thể cập nhật; table-specific retention override database |
| InfluxDB Cloud Serverless | Bucket retention | Tiếp tục dùng bucket API/CLI; bucket tương đương database trong mô hình v3 |

Trong InfluxDB 3, retention policy không còn là thành phần của mô hình dữ liệu như InfluxDB 1.x. Khi dùng InfluxQL compatibility, DBRP mapping vẫn có thể xuất hiện để ánh xạ database/retention policy cho truy vấn tương thích; điều đó không có nghĩa retention policy cũ lại trở thành cơ chế lưu giữ vật lý của database v3. <sup>[1], [2], [3]</sup>

### 2.1. Khác biệt nguy hiểm của giá trị 0

Không mang ý nghĩa của InfluxDB 1.x/2.x sang InfluxDB 3:

- InfluxDB 1.x/2.x: retention duration `0d` thường biểu thị lưu giữ vô hạn.
- InfluxDB 3 Core/Enterprise: `0d` hoặc `0h` đánh dấu mọi dữ liệu hết hạn ngay tại thời điểm query; đây không phải cách diễn đạt lưu giữ vô hạn.
- InfluxDB 3: dùng `none` để biểu thị retention vô hạn.

Nếu migrate cấu hình từ v1/v2, phải đổi `0d` thành `none` khi muốn giữ dữ liệu vô hạn. Giữ nguyên literal `0d` có thể khiến dữ liệu không còn xuất hiện trong query. <sup>[1], [2]</sup>

## 3. Duration format và giới hạn thời gian

Trong tài liệu retention chuyên biệt của InfluxDB 3 Core và Enterprise, các đơn vị được hỗ trợ là:

| Đơn vị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `h` | Giờ | `24h` |
| `d` | Ngày | `90d` |
| `w` | Tuần (7 ngày) | `4w` |
| `mo` | Tháng (30 ngày) | `1mo` |
| `y` | Năm (365 ngày) | `1y` |
| `none` | Vô hạn | `none` |

Các giá trị có thể kết hợp, ví dụ `30d12h` hoặc `2w3d`. Thời lượng không được âm và không chứa khoảng trắng. Tháng và năm ở đây là đơn vị quy ước 30 ngày và 365 ngày, không phải lịch tháng/năm dân sự.

### 3.1. Minimum và zero-duration

- Minimum retention period thực tế: `1h`.
- `0d`/`0h`: mọi point bị xem là hết hạn tại query time.
- `none`: dữ liệu không tự hết hạn theo retention.
- `m` (phút) và `s` (giây) không được liệt kê là đơn vị retention trong tài liệu chuyên biệt Core/Enterprise hiện hành; không dùng ví dụ duration từ API schema chung để suy ra mọi đơn vị đều được hỗ trợ.

Một số trang API hoặc ví dụ tạo database có thể hiển thị literal `30m`. Khi có khác biệt giữa ví dụ API và trang retention chuyên biệt, hãy kiểm tra hành vi của đúng bản server đang triển khai; để cấu hình tương thích Core/Enterprise, dùng các đơn vị được trang retention chuyên biệt liệt kê. <sup>[1], [2]</sup>

### 3.2. Retention dựa trên timestamp

Giả sử thời điểm hiện tại là 2026-12-07 và retention là 30 ngày. Mốc cutoff gần đúng là 2026-11-07:

| Timestamp của point | Trạng thái |
| --- | --- |
| 2026-12-01 | Còn trong thời hạn |
| 2026-11-20 | Còn trong thời hạn |
| 2026-11-06 | Hết hạn |
| 2026-10-01 | Hết hạn |

Đây là ví dụ minh họa theo ngày; khi tính chính xác, server dùng timestamp và thời điểm thực tế, không làm tròn theo ngày lịch.

Vì retention dựa trên timestamp, đồng hồ máy gửi và quy tắc timestamp rất quan trọng. Nếu Telegraf hoặc ứng dụng ghi sai đơn vị epoch (giây thay vì nanosecond), point có thể rơi vào một mốc thời gian không mong muốn và bị lọc ngay. Luôn xác nhận timestamp precision, timezone và đồng bộ thời gian trước khi bật retention ngắn.

## 4. Giới hạn cấu hình trong InfluxDB 3 Core

InfluxDB 3 Core chỉ hỗ trợ database-level retention. Retention period được đặt khi tạo database và **không thể đổi sang một thời hạn hữu hạn khác sau khi database đã tồn tại**. Lệnh `influxdb3 update database` không hỗ trợ cập nhật retention period trong Core. <sup>[1], [4]</sup>

### 4.1. Tạo database với retention

Ví dụ tạo database giữ dữ liệu 30 ngày:

```bash
influxdb3 create database --retention-period 30d metrics
```

Tạo database không tự đặt retention (dữ liệu mặc định không hết hạn) hoặc chỉ rõ vô hạn:

```bash
influxdb3 create database --retention-period none archive
```

Có thể đặt qua HTTP API khi tạo database:

```bash
curl --request POST "http://localhost:8181/api/v3/configure/database" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "metrics",
    "retention_period": "30d"
  }'
```

### 4.2. Nếu cần đổi retention sau khi tạo database

Trong Core, quy trình được tài liệu hóa là tạo database mới với retention mong muốn rồi migrate dữ liệu:

1. Xác định retention mới và dung lượng cần di chuyển.
2. Tạo database đích với `--retention-period` mới.
3. Export/read dữ liệu còn queryable từ database cũ.
4. Ghi vào database mới, giữ nguyên timestamp, tags và field types.
5. Kiểm tra row counts, time range và các truy vấn quan trọng.
6. Chuyển ứng dụng/Telegraf sang database mới.
7. Chỉ xóa database cũ sau khi xác minh migration và backup.

Việc migrate không khôi phục được dữ liệu đã hết hạn và không còn queryable trong database nguồn. Hãy kiểm tra thời hạn nguồn trước khi lên kế hoạch.

### 4.3. Một giới hạn cần xác minh theo bản Core

Tài liệu retention Core mô tả period là immutable sau khi tạo; tài liệu API database cũng liệt kê endpoint DELETE `/api/v3/configure/database/retention_period` để bỏ period và đặt về vô hạn. Đây là thao tác bỏ retention, không phải đổi từ 30 ngày sang 90 ngày. Vì tài liệu chuyên biệt mô tả retention là immutable, hãy xác minh endpoint trên đúng bản Core trước khi dựa vào nó trong quy trình vận hành; không coi Core có khả năng cập nhật retention hữu hạn như Enterprise. <sup>[1], [5]</sup>

## 5. InfluxDB 3 Enterprise: database retention và table override

Enterprise hỗ trợ:

- Database retention: giá trị mặc định cho các table trong database.
- Table retention: giá trị riêng ghi đè database retention cho table đó.
- Cập nhật database retention sau khi database được tạo.

Ví dụ:

```bash
# Database mặc định giữ 90 ngày
influxdb3 create database --retention-period 90d telemetry

# Table metrics chỉ giữ 7 ngày
influxdb3 create table \
  --tags host,region \
  --retention-period 7d \
  --database telemetry \
  metrics
```

Table `metrics` hết hạn sau 7 ngày; các table khác trong `telemetry` dùng 90 ngày.

### 5.1. Table retention có ưu tiên cao hơn database retention

| Database retention | Table retention | Thời hạn áp dụng |
| --- | --- | --- |
| 90d | Không đặt | 90d |
| 90d | 7d | 7d |
| 30d | 1y | 1y |
| none | 14d | 14d |

Table retention override database retention cho chính table đó. Việc tăng database retention không tự kéo dài table đã có retention riêng.

### 5.2. Cập nhật database retention trên Enterprise

Enterprise hỗ trợ thay đổi database retention sau khi tạo:

```bash
# Tăng database retention lên 180 ngày
influxdb3 update database --retention-period 180d telemetry

# Bỏ giới hạn database-level (vô hạn)
influxdb3 update database --retention-period none telemetry
```

HTTP API dùng PATCH trên database cụ thể:

```bash
curl --request PATCH \
  "http://localhost:8181/api/v3/configure/database/telemetry" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"retention_period": "180d"}'
```

### 5.3. Giới hạn thay đổi table retention

Trang Data retention chuyên biệt của Enterprise nêu table retention chỉ được đặt khi tạo table và không hỗ trợ cập nhật sau khi tạo. Trong khi đó API reference có endpoint riêng cho set/clear table retention; khả năng này có thể phụ thuộc phiên bản hoặc thay đổi tài liệu/API. Với hệ thống production, kiểm tra đúng phiên bản server và API spec đi kèm trước khi thiết kế workflow thay đổi table retention. Nếu cần hành vi tương thích chắc chắn theo hướng dẫn retention, xem table retention là cấu hình cần chốt lúc tạo table. <sup>[2], [6]</sup>

### 5.4. Tăng retention không phục hồi dữ liệu đã bị xóa

Nếu database được đổi từ 30 ngày lên 90 ngày, dữ liệu 45 ngày tuổi chỉ có thể xuất hiện lại nếu point và file chứa nó vẫn còn được giữ trong storage. Nếu dữ liệu đã bị retention enforcement xóa vật lý, tăng period không tái tạo được point. Cần restore từ backup hoặc nạp lại từ nguồn lưu trữ độc lập nếu muốn khôi phục.

Ngược lại, khi giảm từ 90 ngày xuống 30 ngày, point cũ hơn cutoff mới bị lọc khỏi query ngay; việc xóa file vật lý diễn ra sau đó theo retention enforcement và compaction. Vì vậy, thay đổi retention là một thay đổi hành vi dữ liệu có thể ảnh hưởng dashboard, alert và báo cáo ngay lập tức.

## 6. InfluxDB 3 Cloud và Cloud Serverless

Không nên gộp mọi dịch vụ Cloud thành một bộ giới hạn:

| Sản phẩm | Đơn vị | Khả năng cấu hình |
| --- | --- | --- |
| InfluxDB 3 Cloud | Database | Có thể thay đổi database retention; table-specific retention có thể override database |
| InfluxDB Cloud Serverless | Bucket | Có thể cập nhật bucket retention qua UI, CLI hoặc API v2-compatible |

### 6.1. Cloud Serverless có thời gian lưu file vật lý riêng

Cloud Serverless lọc dữ liệu hết hạn khỏi query khi vượt retention. Parquet file chỉ chứa dữ liệu hết hạn được xóa theo quy trình dịch vụ; file hết hạn được giữ ít nhất **100 ngày** cho disaster recovery trước khi xóa vĩnh viễn. Đây là chính sách vật lý riêng của Cloud Serverless, không phải lý do để tăng retention period trong query và không áp dụng mặc định cho Core/Enterprise self-managed. <sup>[7]</sup>

Cloud Serverless hiện vô hiệu hóa endpoint `/api/v2/delete` cho tổ chức; không thể xóa row data trực tiếp khỏi bucket bằng endpoint đó. Nếu cần ngừng truy vấn dữ liệu cũ, dùng retention hoặc bộ lọc timestamp/tag; xóa bucket là thao tác xóa cả bucket và dữ liệu. <sup>[8]</sup>

## 7. Retention enforcement và thời điểm xóa vật lý

Retention có hai giai đoạn:

1. **Query-time enforcement:** point vượt cutoff bị lọc khỏi kết quả ngay cả khi file vẫn còn trong object storage.
2. **Physical deletion:** retention enforcement service và compaction xử lý file hết hạn để thu hồi dung lượng.

Trong Enterprise, retention enforcement service:

- Xác định dữ liệu có timestamp vượt retention.
- Xóa vĩnh viễn Parquet file chỉ chứa dữ liệu hết hạn.
- Với file chứa cả dữ liệu còn hạn và hết hạn, có thể compact/rewrite để loại phần hết hạn.

Thời gian xóa vật lý phụ thuộc lịch retention enforcement, compaction strategy và tỷ lệ dữ liệu hết hạn trong file. Không cam kết rằng đúng thời điểm cutoff là toàn bộ byte được xóa khỏi object storage. <sup>[2]</sup>

### 7.1. Các cấu hình liên quan

Core và Enterprise có các tùy chọn server:

| Tùy chọn | Mặc định | Vai trò |
| --- | --- | --- |
| `--retention-check-interval` | `30m` | Khoảng thời gian kiểm tra/enforce retention |
| `--delete-grace-period` | `24h` | Khoảng chờ trước khi xóa vĩnh viễn |

Các tùy chọn này điều khiển lịch thực thi và grace period, không thay đổi giá trị retention của database. Ví dụ đặt `--retention-check-interval 1h` không có nghĩa database giữ dữ liệu 1 giờ; nó chỉ thay đổi tần suất kiểm tra. <sup>[9], [10]</sup>

Tùy chọn `--hard-delete-default-duration` hiện được đánh dấu deprecated/no effect trong tài liệu config hiện hành; không dùng nó để thiết kế thời hạn hard delete mới. <sup>[9], [10]</sup>

## 8. Retention khác với xóa row, xóa table và xóa database

Các thao tác có phạm vi và hậu quả khác nhau:

| Cơ chế | Phạm vi | Tác động |
| --- | --- | --- |
| Database retention | Mọi table dùng database default | Tự động hết hạn theo timestamp |
| Table retention | Một table trong Enterprise | Override database retention |
| Delete rows | Một tập row theo time range/tag predicate; Enterprise upgraded engine | Xóa có chọn lọc, bất đồng bộ |
| Delete table | Một table | Table và dữ liệu của table bị xóa |
| Delete database | Toàn database | Database và dữ liệu bị xóa |

### 8.1. Row-level deletion là tính năng Enterprise riêng

`influxdb3 delete rows` là tính năng Enterprise yêu cầu upgraded storage engine, mặc định trên cluster mới từ 3.11+. Cluster cũ khởi tạo từ 3.10 trở về trước cần nâng cấp storage engine trước. Lệnh yêu cầu phạm vi thời gian và có thể lọc bằng tag equality kết hợp `AND`; không hỗ trợ predicate trên field, `OR`, `NOT` hoặc `IN`.

Row delete là bất đồng bộ: delete request được ghi nhận, sau đó compactor áp dụng khi rewrite run sets. Mặc định có thể chờ tới 24 giờ trước khi delete được áp dụng; dữ liệu vẫn có thể query được trong lúc chờ. Vì vậy, không dùng row delete để thay thế retention và không kỳ vọng command trả về là row đã biến mất ngay. <sup>[11]</sup>

### 8.2. Core: xóa table hoặc database

Core có thể xóa table hoặc database. Mặc định delete là soft delete: đối tượng được lên lịch xóa và không còn queryable. Có thể dùng hard-delete schedule hoặc yêu cầu hard delete ngay theo API/CLI hỗ trợ. Xóa database là thao tác destructive và không thể khôi phục nếu không có backup. <sup>[5], [12]</sup>

Enterprise cũng có API delete database; tham số như `data_only` có thể giữ lại schema và tài nguyên database trong khi xóa dữ liệu. Luôn đọc API của đúng sản phẩm trước khi dùng vì hành vi soft/hard delete và tùy chọn hỗ trợ khác nhau. <sup>[13]</sup>

## 9. Thiết kế retention theo loại dữ liệu

Một database duy nhất với một retention có thể không phù hợp cho mọi loại dữ liệu. Hãy xác định mục tiêu trước khi chọn cấu hình:

| Dữ liệu | Ví dụ retention minh họa | Lý do |
| --- | --- | --- |
| Metrics hạ tầng chi tiết | 7–30 ngày | Khối lượng lớn, hữu ích cho điều tra ngắn hạn |
| Metrics đã downsample/rollup | 90–365 ngày | Phục vụ phân tích xu hướng dài hạn |
| Sự kiện audit | Theo chính sách tuân thủ, có thể dài hơn | Cần truy vết và bằng chứng |
| Debug/trace tạm thời | 1–7 ngày | Dung lượng cao, giá trị ngắn hạn |
| Dữ liệu cảm biến thiết bị | Theo yêu cầu nghiệp vụ và vòng đời thiết bị | Có thể cần lịch sử dài để phân tích lỗi |

Các khoảng trên chỉ là ví dụ thiết kế, không phải khuyến nghị pháp lý hay mặc định sản phẩm. Thời hạn thực tế phải dựa trên SLO, yêu cầu kiểm toán, chính sách dữ liệu cá nhân, chi phí và khả năng phục hồi.

### 9.1. Khi dùng Core

Vì Core chỉ có database-level retention, nếu metrics chi tiết cần 30 ngày còn audit cần 1 năm, có thể tách thành hai database với thời hạn khác nhau. Điều này làm rõ ownership và chính sách, nhưng cần quản lý write routing, query cross-database và migration.

### 9.2. Khi dùng Enterprise

Enterprise có thể giữ chung database nhưng đặt table retention riêng khi tạo table. Ví dụ:

- Database mặc định 90 ngày.
- Table `cpu_metrics` override 30 ngày.
- Table `audit_events` override 1 năm.

Đây là cách giảm số database khi các table có cùng quyền truy cập và lifecycle, nhưng phải chốt retention table khi thiết kế schema.

## 10. Lỗi vận hành thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dữ liệu cũ không query được dù object còn trong bucket | Point đã vượt retention và bị lọc ở query time | Kiểm tra database/table retention và timestamp cutoff |
| Point mới ingest nhưng đã hết hạn | Timestamp của point quá cũ hoặc sai precision | Kiểm tra clock, timezone, epoch unit và timestamp precision |
| Core không đổi được 30d thành 90d | Retention Core immutable sau create | Tạo database mới, migrate dữ liệu còn queryable rồi chuyển writer |
| Table có thời hạn khác database | Table retention override database trong Enterprise | Kiểm tra cấu hình table và precedence |
| Tăng database retention nhưng table vẫn hết hạn sớm | Table đã có retention ngắn hơn | Kiểm tra table override; thay đổi table retention phụ thuộc version/API |
| Storage không giảm ngay khi point hết hạn | Physical deletion chạy bất đồng bộ qua retention service/compaction | Theo dõi enforcement interval, grace period và compaction |
| Dùng 0d để lưu vô hạn nhưng dữ liệu biến mất | Nhầm semantics v1/v2 với v3 | Dùng `none` cho infinite retention |
| Query vẫn thấy row sau delete rows | Row deletion Enterprise bất đồng bộ, compactor chưa apply | Theo dõi delete request và compaction; xác minh sau khi áp dụng |
| Dùng row delete trong Core | Row-level delete là tính năng Enterprise upgraded engine | Dùng retention hoặc thao tác xóa table/database được hỗ trợ |
| Backup không chứa dữ liệu đã hết hạn | Retention cutoff đã loại dữ liệu khỏi query/backup path | Lập kế hoạch backup trước khi cutoff; backup không thay thế retention |

## 11. Quy trình thay đổi retention an toàn

1. Xác minh sản phẩm (Core, Enterprise, Cloud hay Cloud Serverless), phiên bản và loại database/bucket.
2. Ghi nhận retention hiện tại ở database và table; xác định table override.
3. Kiểm tra timestamp của dữ liệu cũ nhất và mới nhất, đặc biệt dữ liệu đến trễ.
4. Ước tính dung lượng, tốc độ ingest và ảnh hưởng đến chi phí/khả năng điều tra.
5. Kiểm tra backup và thử restore; không coi retention là backup.
6. Với Core, nếu cần một finite period khác, chuẩn bị database mới và kế hoạch migration.
7. Với Enterprise/Cloud, thay đổi database retention qua UI/CLI/API được hỗ trợ; kiểm tra tác động lên các table không có override.
8. Theo dõi query kết quả tại cutoff và tiến trình thu hồi storage.
9. Lưu change record: người thay đổi, thời điểm, giá trị cũ/mới, lý do và kiểm tra sau thay đổi.

## 12. Bài tập tự kiểm tra có đáp án

**Câu 1.** Database retention dựa vào thời điểm server nhận write hay timestamp của point?  
**Đáp án:** Timestamp của point, so với thời điểm hiện tại.

**Câu 2.** Vì sao point hết hạn có thể vẫn tồn tại trong object storage?  
**Đáp án:** Query-time enforcement lọc point ngay; retention enforcement/compaction thu hồi file vật lý sau đó.

**Câu 3.** InfluxDB 3 Core có đổi database retention 30d thành 90d sau khi tạo không?  
**Đáp án:** Không theo workflow được tài liệu hóa. Tạo database mới với retention mới rồi migrate dữ liệu còn queryable.

**Câu 4.** InfluxDB 3 Enterprise có thể đặt retention khác nhau cho từng table không?  
**Đáp án:** Có. Table retention override database retention của table đó.

**Câu 5.** Trong InfluxDB 3, `0d` có nghĩa lưu giữ vô hạn không?  
**Đáp án:** Không. Nó đánh dấu mọi point hết hạn ngay tại query time. Dùng `none` cho vô hạn.

**Câu 6.** Retention period tối thiểu thực tế theo tài liệu Core/Enterprise là bao lâu?  
**Đáp án:** Một giờ (`1h`).

**Câu 7.** `--retention-check-interval 1h` có nghĩa dữ liệu chỉ được giữ một giờ không?  
**Đáp án:** Không. Nó thay đổi tần suất kiểm tra retention; thời hạn dữ liệu do retention period của database/table quyết định.

**Câu 8.** Có thể dùng `influxdb3 delete rows` trên Core không?  
**Đáp án:** Không. Đây là tính năng Enterprise yêu cầu upgraded storage engine.

**Câu 9.** Vì sao không nên dùng retention làm backup?  
**Đáp án:** Retention tự loại dữ liệu theo thời hạn; nó không tạo bản sao khôi phục độc lập và có thể làm dữ liệu hết hạn không còn queryable.

**Câu 10.** Nếu Cloud Serverless giữ file hết hạn ít nhất 100 ngày, điều đó có nghĩa query vẫn trả dữ liệu trong 100 ngày không?  
**Đáp án:** Không. Dữ liệu đã hết hạn bị lọc khỏi query; khoảng 100 ngày là thời gian giữ file vật lý cho disaster recovery trước khi xóa vĩnh viễn.

## 13. Checklist trước khi cấu hình retention

- [ ] Xác minh đúng sản phẩm và phiên bản: Core, Enterprise, Cloud hay Cloud Serverless.
- [ ] Xác định đơn vị là database hay bucket; trong Enterprise/Cloud kiểm tra thêm table override.
- [ ] Tính retention dựa trên timestamp của point, không dựa trên ingestion time.
- [ ] Dùng đơn vị duration được tài liệu sản phẩm hỗ trợ; tối thiểu thực tế 1h.
- [ ] Dùng `none` cho vô hạn; không dùng `0d` theo thói quen v1/v2.
- [ ] Hiểu Core không hỗ trợ đổi finite retention sau khi tạo database.
- [ ] Với Enterprise, kiểm tra database update và table retention precedence/giới hạn cập nhật.
- [ ] Tách retention khỏi retention-check interval và delete grace period.
- [ ] Phân biệt hết hạn ở query time với xóa vật lý.
- [ ] Không nhầm retention với row delete, table delete hoặc database delete.
- [ ] Có backup và thử restore trước thay đổi có thể loại bỏ dữ liệu.
- [ ] Kiểm tra Telegraf/application timestamp precision và dữ liệu đến trễ.
- [ ] Theo dõi enforcement và storage sau khi thay đổi.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): database retention, duration format, zero/none và giới hạn immutable.
2. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/): database/table retention, precedence, update và thời điểm xóa vật lý.
3. [InfluxDB 3 Cloud — Manage databases](https://docs.influxdata.com/influxdb3/cloud/admin/databases/): database retention và table-specific retention trong Cloud.
4. [InfluxDB 3 Core — influxdb3 update database](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/update/database/): Core không hỗ trợ cập nhật database retention sau khi tạo.
5. [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/): create/list/delete database và API remove retention period.
6. [InfluxDB 3 Enterprise — Table API](https://docs.influxdata.com/influxdb3/enterprise/api/table/): API quản lý table và table retention.
7. [InfluxDB Cloud Serverless — Data retention](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/internals/data-retention/): query-time expiration và thời gian giữ Parquet file cho disaster recovery.
8. [InfluxDB Cloud Serverless — Delete data](https://docs.influxdata.com/influxdb3/cloud-serverless/write-data/delete-data/): giới hạn xóa row qua API v2-compatible.
9. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): retention-check interval, delete grace period và tùy chọn deprecated.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): cấu hình enforcement và grace period.
11. [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/): row-level deletion, yêu cầu upgraded engine, predicate và asynchronous compaction.
12. [InfluxDB 3 Core — Delete a database](https://docs.influxdata.com/influxdb3/core/admin/databases/delete/): soft/hard delete database và cảnh báo không thể khôi phục.
13. [InfluxDB 3 Enterprise — Database API](https://docs.influxdata.com/influxdb3/enterprise/api/database/): database retention và data-only/database deletion.

**Ghi nhớ:** Retention xác định point nào còn queryable dựa trên timestamp. Core chỉ đặt finite retention khi tạo database; Enterprise/Cloud có khả năng cập nhật database retention và Enterprise hỗ trợ table override. Dữ liệu hết hạn bị lọc trước khi file vật lý được xóa. Trong InfluxDB 3, dùng `none` cho vô hạn; `0d` có nghĩa hết hạn ngay. Luôn tách retention khỏi row deletion, soft/hard delete và backup.
