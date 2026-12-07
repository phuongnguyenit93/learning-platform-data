# Kiểm tra giới hạn database, bucket, table và cột trước khi mở rộng

> **Chương:** Quản trị tài nguyên  
> **Đối tượng:** Người thiết kế hoặc vận hành InfluxDB cho metrics, cảm biến và sự kiện theo thời gian.  
> **Phạm vi:** So sánh cách kiểm tra và tính ngân sách tài nguyên trên InfluxDB 1.x, 2.x OSS / Cloud TSM, InfluxDB 3 Core, Enterprise, 3 Cloud, Cloud Serverless, Cloud Dedicated và Clustered. Các giới hạn được đối chiếu với tài liệu InfluxData tháng 12/2026; luôn xác nhận **sản phẩm, phiên bản, engine thực tế, plan và cấu hình đang chạy** trước khi áp dụng số liệu.

## 1. Tình huống: Pipeline tăng quy mô nhưng ghi dữ liệu đột nhiên thất bại

Một hệ thống giám sát có 12 nhà máy, mỗi nhà máy thêm hàng trăm cảm biến qua Telegraf. Nhóm phát triển muốn:

- Thêm measurement mới cho từng loại cảm biến.
- Thêm khoảng 60 thuộc tính mới cho một loại thiết bị.
- Tạo database/bucket riêng cho môi trường và thời hạn lưu giữ.
- Tiếp tục ghi metrics và chạy dashboard/cảnh báo khi mở rộng.

Nhóm thử nghiệm thành công với ít thiết bị, nhưng khi triển khai đầy đủ thì có request ghi bị từ chối vì **vượt số cột**, **vượt số table**, hoặc **chạm quota ingest**. Một vấn đề khác xảy ra trên bản TSM 1.x/2.x: tuy không chạm “số cột/table” như InfluxDB 3, **series cardinality** tăng quá nhanh do tag `event_id` hoặc `request_id` chứa giá trị gần như duy nhất.

Điểm mấu chốt: **không tồn tại một giới hạn “số database/bucket/table/cột của InfluxDB” dùng cho tất cả sản phẩm**. Mỗi thế hệ có cách tổ chức dữ liệu, giới hạn schema, quota dịch vụ và công cụ kiểm tra khác nhau.

### Mục tiêu sau bài

Bạn có thể:

1. Xác định đúng **đơn vị giới hạn**: toàn instance, toàn cluster, mỗi database/bucket, hay mỗi table.
2. Phân biệt **ngưỡng cứng**, **giới hạn cấu hình**, **khuyến nghị hiệu năng** và **quota plan**.
3. Đếm database/bucket, measurement/table và cột hiện tại bằng công cụ phù hợp với phiên bản.
4. Dự toán **ngân sách cột** khi bổ sung tags/fields và **ngân sách table** khi thêm loại metrics.
5. Lập kế hoạch mở rộng có headroom, kiểm soát lỗi ghi, kiểm thử và đường lui.
6. Nhận diện trường hợp **nâng limit cấu hình không có hiệu lực**, đặc biệt với InfluxDB 3 Enterprise đã nâng storage engine.

---

## 2. Hiểu đúng phạm vi: Database, bucket, table, cột, series

### 2.1. Bảng thuật ngữ theo thế hệ

| Khái niệm vận hành | InfluxDB 1.x | InfluxDB 2.x OSS / Cloud TSM | InfluxDB 3.x |
| --- | --- | --- | --- |
| Đơn vị lưu logic | **Database + retention policy** | **Organization + bucket** | **Database** (Cloud Serverless gọi là bucket ở giao diện/API) |
| Nhóm dữ liệu đo | **Measurement** | **Measurement** | **Table**, tương ứng measurement |
| Thuộc tính đo/định danh | Fields và tags | Fields và tags | **Cột** cho time, fields và tags |
| Ngôn ngữ tra schema phổ biến | **InfluxQL** | **Flux**, API quản lý bucket | **SQL** / `information_schema`; CLI/API quản trị theo sản phẩm |
| Chỉ số quan trọng khác | **Series cardinality**, số giá trị mỗi tag | **Series cardinality**, số active buckets | Số database/table/cột, quota ingest/query, tài nguyên lưu trữ |

Trong InfluxDB 3, **một table không phải một dòng dữ liệu**. Table có schema gồm các cột: một cột `time`, nhiều cột tag và nhiều cột field. Mỗi điểm đo có thể chỉ chứa **một tập con** các cột đó, nhưng các cột đã từng được khai báo/thêm vẫn tính vào tổng schema.

Ví dụ:

```text
device_metrics,device_id=s01,site=hcm temperature_c=26.2,battery_pct=85i
device_metrics,device_id=s02,site=hcm temperature_c=27.0,humidity_pct=62.5
```

Table `device_metrics` có các cột phân biệt:

```text
time
device_id          (tag)
site               (tag)
temperature_c      (field)
battery_pct        (field)
humidity_pct       (field)
-----------------------------
6 cột tất cả
```

**Cột vắng mặt ở một dòng không được trừ khỏi số cột đã khai báo của table.** Với giới hạn 500 cột/table, số tên cột tối đa tổng cộng là 500, trong đó `time` đã chiếm một. Vì vậy số cột tags + fields tối đa là **499** trong cấu hình có ngưỡng 500.

### 2.2. Phân biệt bốn loại ràng buộc

| Loại | Ví dụ | Diễn giải |
| --- | --- | --- |
| **Giới hạn cứng** | InfluxDB 3 Core: tối đa 5 databases | Vượt mức bị từ chối; tăng RAM không tự tăng limit |
| **Giới hạn có thể cấu hình** | Cloud Dedicated: table/column limit của database | Cần thay cấu hình bằng công cụ quản trị phù hợp |
| **Khuyến nghị hiệu năng** | InfluxDB 2 OSS khoảng 20 buckets đang hoạt động | Không phải lúc nào cũng là hard cap; hiệu năng có thể suy giảm |
| **Quota plan / rate** | Cloud Serverless Free: 2 buckets; giới hạn MB/5 phút | Phụ thuộc gói, có thể trả lỗi throttling ngay khi schema còn dư |

**Số đo thực tế** phải được so với **giới hạn áp dụng cho cùng một phạm vi**. Ví dụ “còn dư 100 tables trong database A” không có nghĩa InfluxDB 3 Core còn dư 100 tables toàn instance nếu các database khác đã dùng hết.

---

## 3. Ma trận giới hạn theo sản phẩm

Đây là bảng tra **khởi đầu**, không thay thế việc kiểm tra đúng tài liệu phiên bản đang chạy.

| Sản phẩm | Database / bucket | Tables / measurements | Cột mỗi table | Đặc điểm quan trọng |
| --- | --- | --- | --- | --- |
| **InfluxDB 1.x OSS** | Không áp dụng quota 5/100 database của 3.x | Không dùng giới hạn 2.000/10.000 tables của 3.x | Không có mô hình đếm cột kiểu 3.x | Tập trung kiểm tra cardinality, tài nguyên và cấu hình index; xem mục 4 |
| **InfluxDB 2.x OSS** | Khoảng **20 buckets đang được ghi/truy vấn đồng thời** là ngưỡng khuyến nghị về hiệu năng (tùy workload) | Measurement/series ảnh hưởng RAM, index, hiệu năng | Không áp ngưỡng cột 200/500 kiểu 3.x | Phân biệt active buckets với tổng số bucket được tạo |
| **InfluxDB Cloud (TSM)** | Quota buckets theo gói (Free thường **2**, Usage-Based khác) | Cardinality và ingestion theo gói | TSM, không áp ngưỡng cột 3.x | Kiểm tra bảng quota của chính plan/organization |
| **InfluxDB 3 Core** | Tối đa **5 databases** | Tối đa **2.000 tables trên toàn bộ databases** | **500**, gồm `time` | Giới hạn schema của Core; không tính 2.000 riêng cho từng DB |
| **InfluxDB 3 Enterprise — Parquet engine cũ** | Mặc định **100 databases** | Mặc định **10.000 tables trên toàn bộ databases** | Mặc định **500**, gồm `time` | Các ngưỡng `num-*` có thể cấu hình trên engine Parquet cũ |
| **InfluxDB 3 Enterprise — upgraded engine** | Không áp dụng quota database `num-database-limit` cũ | Không áp dụng quota table `num-table-limit` cũ | Cơ chế mới, có `--max-total-columns` **toàn instance** | Xem chính xác loại engine và cấu hình; không áp dụng máy móc “100 / 10.000 / 500” |
| **InfluxDB 3 Cloud** | Theo tài liệu Cloud: **100 databases** | **10.000 tables trên toàn bộ databases** | **500**, gồm `time` | Managed Enterprise; kiểm tra quota/edition của dịch vụ |
| **InfluxDB Cloud Serverless** | Gói Free: **2 buckets**; Usage-Based: quota bucket khác | **500 tables mỗi namespace (org+bucket)** | **200** gồm `time` | Quota plan và giới hạn storage là hai lớp khác nhau |
| **InfluxDB Cloud Dedicated** | Tạo database theo cluster/management API | Mặc định **500 tables/database**, có thể nâng | Mặc định **250**, cấu hình tối đa **1.000** | Nâng column limit của DB chỉ tác động **table tạo mới** |
| **InfluxDB Clustered** | Tạo database trong cluster | Mặc định **500 tables/database**, có thể nâng | Mặc định **250**, cấu hình tối đa **1.000** | Giống nhóm Dedicated; phải tính chi phí partition/compaction |

**Ghi chú về InfluxDB 3 Enterprise mới:** Tài liệu cấu hình hiện hành phân biệt **Parquet engine** của cluster cũ và **upgraded storage engine** (mặc định cho cluster mới). Với upgraded engine, các cờ `--num-database-limit`, `--num-table-limit`, `--num-total-columns-per-table-limit` có thể được chấp nhận nhưng **không còn hiệu lực**; server cảnh báo lúc khởi động. Cơ chế mới có `--max-total-columns`, mặc định **10.000.000 cột trên toàn instance**, không đồng nghĩa “10 triệu cột trong một table”. Xác định engine đang dùng trước khi lập capacity plan; giá trị cấu hình cụ thể có thể thay đổi theo release/licensing.

**Ghi chú về Cloud Serverless:** Giới hạn **500 tables** là cho **một namespace (organization + bucket)**; 200 cột tính `time` và các tag/field columns. Gói Free có 2 buckets là **quota gói**, không phải một “giới hạn engine của mọi tài khoản”. Usage-Based có quy tắc quota khác nhưng vẫn chịu giới hạn lưu trữ áp dụng cho namespace.

**Ghi chú về 2.x OSS:** Tài liệu hiện hành nêu **khoảng 20 buckets hoạt động**; đây là cảnh báo về hiệu năng khi workload đọc/ghi đồng thời, **không phải cú pháp `CREATE BUCKET` tự động lỗi tại bucket thứ 21 trong mọi cấu hình**. Cần benchmark ở workload thực tế.

---

## 4. InfluxDB 1.x: Kiểm tra tài nguyên thay vì áp nhầm giới hạn cột

InfluxDB 1.x OSS dùng **TSM**, database → retention policy → measurement. Không sử dụng `information_schema.columns` hoặc giới hạn table 500 cột của engine 3. Với 1.x, nguy cơ mở rộng nổi bật là **số series**, **giá trị tag duy nhất**, index, shards, RAM và ổ đĩa.

### 4.1. Kiểm kê bằng InfluxQL (chỉ đọc)

Trong `influx` shell **phiên bản 1.x**:

```sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "factory";
SHOW MEASUREMENTS ON "factory";
SHOW FIELD KEYS ON "factory" FROM "sensor";
SHOW TAG KEYS ON "factory" FROM "sensor";
SHOW SERIES CARDINALITY ON "factory";
```

Ý nghĩa:

- `SHOW DATABASES` đếm những database hiện có.
- `SHOW RETENTION POLICIES` biết từng RP và thời hạn lưu.
- `SHOW MEASUREMENTS` cho tên measurement, không đồng nghĩa số series.
- `SHOW FIELD KEYS` cho tên/type của field keys; tên field có thể từng khác kiểu giữa các shards.
- `SHOW TAG KEYS` cho chiều định danh thường dùng để lọc.
- `SHOW SERIES CARDINALITY` ước lượng số series trong database; đây là chỉ số quan trọng cho RAM/index.

**Không chạy `SHOW SERIES EXACT CARDINALITY` trên production lớn chỉ để thỏa mãn một báo cáo tức thời**. Đếm exact có thể tốn CPU/IO, nên ưu tiên ước lượng và chọn thời điểm phù hợp nếu cần exact.

### 4.2. Giới hạn index có thể cấu hình trong 1.x

Với index `inmem`, tài liệu cấu hình InfluxDB 1.x nêu các giá trị mặc định:

```toml
[data]
  # Ví dụ minh họa giá trị mặc định của inmem-index trên InfluxDB 1.x:
  max-series-per-database = 1000000
  max-values-per-tag = 100000
```

- `max-series-per-database` mặc định **1.000.000**: vượt có thể từ chối điểm tạo series mới.
- `max-values-per-tag` mặc định **100.000**: vượt có thể từ chối ghi tạo tag value mới.
- `0` ở các lựa chọn này nghĩa là “không đặt giới hạn cấu hình”, **không có nghĩa tài nguyên vật lý vô hạn**.
- Các tùy chọn trên gắn với index `inmem` và cấu hình engine cụ thể; với `tsi1`/Enterprise phải tra đúng tài liệu, không copy số vào mọi deployment.

**Không đề xuất tăng số lên vô hạn để chữa một schema sai.** Ví dụ tag `request_id` nhận hàng triệu UUID khác nhau có thể làm cardinality tăng cực nhanh. Thường nên giữ `service`, `route`, `host` làm tags kiểm soát được và đưa request ID vào log/sự kiện phù hợp.

### 4.3. Bài toán cardinality minh họa

Giả sử measurement `http_requests` có tags:

```text
service: 5 giá trị
region:  4 giá trị
host:    200 giá trị
route:   30 giá trị
```

Tích số chiều **lớn nhất theo mô hình Cartesian** là:

```text
5 × 4 × 200 × 30 = 120.000 tổ hợp tag
```

Đây là **trần lý thuyết nếu mọi tổ hợp đều tồn tại**, không phải kết quả đo thật. Nếu thêm `request_id` với 1 triệu giá trị độc lập, cardinality có thể bùng nổ. Hãy đo bằng `SHOW SERIES CARDINALITY` và thống kê thực tế trước khi dự báo RAM.

---

## 5. InfluxDB 2.x OSS và Cloud TSM: Bucket là đơn vị quan trọng

InfluxDB 2.x dùng **organization → bucket → measurement**. Mỗi bucket thường gắn một retention period; số bucket **đang hoạt động** ảnh hưởng hiệu năng của instance OSS.

### 5.1. Liệt kê buckets bằng CLI 2.x

```bash
# Yêu cầu CLI influx 2.x đã có cấu hình host/token phù hợp
influx bucket list --org factory
```

Câu lệnh hiển thị các bucket mà token có quyền thấy. Nếu dùng Cloud, bảo đảm CLI trỏ đúng **org/region/host**, không ngầm tính hệ thống khác hoặc thiếu bucket do quyền.

Có thể xem qua API v2:

```text
GET /api/v2/buckets?orgID=<ORG_ID>
Authorization: Token <READ_TOKEN>
```

Với nhiều trang kết quả, phải theo **pagination/limit/offset** mà API hỗ trợ trước khi kết luận số bucket. Không đếm chỉ một trang API rồi coi như toàn tổ chức.

### 5.2. Khám phá measurement và field keys bằng Flux

InfluxDB 2.x OSS / Cloud TSM hỗ trợ package `influxdata/influxdb/schema`:

```flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "metrics_raw")
```

Và:

```flux
import "influxdata/influxdb/schema"

schema.measurementFieldKeys(
  bucket: "metrics_raw",
  measurement: "cpu"
)
```

Lưu ý: Các hàm schema của Flux thường **mặc định xét 30 ngày gần đây**. Measurement chỉ có dữ liệu rất cũ hoặc đã hết retention có thể không nằm trong kết quả. Đây là công cụ khám phá dữ liệu **trong phạm vi thời gian**, không phải luôn là catalog vĩnh viễn của tất cả tên từng tồn tại. Nếu cần kiểm kê lịch sử, truyền `start`/`stop` phù hợp với bản và dữ liệu còn lưu.

### 5.3. Dự toán trước khi chia thêm buckets

Một bucket mới có ích khi cần:

- **Retention khác**: dữ liệu thô 7 ngày, tổng hợp 1 năm.
- Quyền ghi/đọc tách biệt theo ứng dụng hoặc nhóm.
- Lộ trình backup, quản trị hoặc di chuyển riêng.
- Phân vùng workload theo chính sách cụ thể.

Tuy nhiên **mỗi thiết bị một bucket** thường là thiết kế gây khó quản lý. Với 1.000 thiết bị cùng loại, một bucket `sensor_raw` và tags `device_id`/`site` có thể phù hợp hơn, trong khi vẫn cần kiểm soát cardinality.

Cloud TSM có **quota theo plan** về bucket, data-in, cardinality, retention và query. Không lấy mốc **20 active buckets** của OSS để suy ra Cloud Free có thể tạo 20 buckets.

---

## 6. InfluxDB 3 Core: 5 databases, 2.000 tables toàn instance, 500 cột/table

Đây là sản phẩm dễ tính ngân sách nhất khi đã hiểu đơn vị:

| Ngưỡng Core theo tài liệu | Phạm vi | Ví dụ |
| --- | --- | --- |
| **5 databases** | Toàn server Core | Database thứ 6 vượt giới hạn |
| **2.000 tables** | **Tổng tất cả** databases | DB A 1.600 tables + DB B 450 tables = 2.050 vượt |
| **500 cột/table** | Từng table, **bao gồm `time`** | 1 time + 160 tags + 340 fields = 501 vượt |

Một table ít rows vẫn có thể vượt giới hạn **cột** nếu schema quá rộng. Ngược lại một table có rất nhiều **rows** không tự làm tăng số cột; số cột là **tập hợp tên tag keys/field keys khác nhau đã khai báo**.

### 6.1. Kiểm tra databases bằng CLI Core

Các lệnh sau chỉ **đọc**, giả sử đã cấu hình biến `INFLUXDB3_HOST_URL` và `INFLUXDB3_AUTH_TOKEN` cho instance Core:

```bash
influxdb3 show databases
```

Muốn query các tables trong database `metrics_raw`:

```bash
influxdb3 query --database metrics_raw "SHOW TABLES"
```

**Đừng đếm lẫn bảng metadata hệ thống.** SQL `SHOW TABLES` hoặc `information_schema.tables` có thể liệt kê cả các schema `system` và `information_schema`. Tables ghi dữ liệu người dùng thường nằm ở `table_schema='iox'`.

### 6.2. Đếm tables và columns bằng SQL

Với database `metrics_raw`:

```sql
-- Tổng table của người dùng trong database đang query
SELECT COUNT(*) AS user_table_count
FROM information_schema.tables
WHERE table_schema = 'iox'
  AND table_type = 'BASE TABLE';
```

```sql
-- Mỗi table có bao nhiêu cột (kể cả time)
SELECT
  table_name,
  COUNT(*) AS column_count
FROM information_schema.columns
WHERE table_schema = 'iox'
GROUP BY table_name
ORDER BY column_count DESC, table_name;
```

```sql
-- Kiểm tra kiểu của các cột table cụ thể
SELECT
  column_name,
  data_type,
  is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'device_metrics'
ORDER BY column_name;
```

Các câu `SELECT` trên **chỉ đọc metadata**, không thay đổi dữ liệu. Với Core, để có **tổng table toàn instance**, thực hiện truy vấn cho **từng database** hiện có rồi cộng các `user_table_count`. Chạy ở một database duy nhất không đủ để so với giới hạn **2.000 toàn server**.

**Lệnh ngắn để xem schema trực tiếp:**

```sql
SHOW TABLES;
SHOW COLUMNS IN device_metrics;
```

`SHOW COLUMNS` và `information_schema.columns` tương thích với SQL InfluxDB 3; **không dùng** câu SQL metadata này để truy vấn InfluxDB OSS 2.x bằng Flux.

### 6.3. Cách chạy truy vấn kiểm kê qua CLI

```bash
influxdb3 query --database metrics_raw \
  "SELECT table_name, COUNT(*) AS column_count
   FROM information_schema.columns
   WHERE table_schema = 'iox'
   GROUP BY table_name
   ORDER BY column_count DESC, table_name"
```

Nếu API HTTP native v3 được mở (Core), có thể gửi SQL qua `/api/v3/query_sql?db=metrics_raw&q=...`. Không mặc định đường HTTP này tồn tại trên Cloud Serverless/Dedicated/Clustered, nơi SQL thường dùng **Flight+gRPC**.

### 6.4. Tính ngân sách cột trước khi mở rộng

Giả sử table `device_metrics` hiện có:

```text
time:                       1 cột
tag keys:                  12 cột
field keys:               459 cột
-------------------------------
Tổng:                    472 cột
Giới hạn Core:           500 cột
Còn lại:                  28 cột
```

Đội phát triển định thêm **45 tên field mới**. Dự báo:

```text
472 + 45 = 517 > 500
```

Đây là thay đổi **không hợp lệ với Core**. Chỉ riêng phép ghi làm phát sinh cột vượt ngưỡng có thể bị từ chối, kể cả điểm có timestamp mới và chỉ vài giá trị. Không giải quyết được bằng thêm RAM hoặc dùng batch nhỏ.

Các lựa chọn:

- Giảm số fields dư thừa hoặc chuyển những thuộc tính **không phải time-series metrics** sang kho metadata/sự kiện phù hợp.
- Tách thành **table khác theo ý nghĩa dữ liệu** khi có nhóm field khác nhau và truy vấn/retention thực sự độc lập; table mới tiêu thụ **ngân sách table toàn server**.
- Nếu workload chính đáng cần hàng nghìn cột, đánh giá edition/engine khác, chi phí query và kiểm thử thay vì cố dồn vào một table Core.
- Chuẩn hóa tên field để tránh `temperature`, `temp`, `temperature_c` bị coi thành ba cột khác nhau.

---

## 7. InfluxDB 3 Enterprise và 3 Cloud: Cẩn thận phiên bản storage engine

### 7.1. Enterprise với engine Parquet cũ

Tài liệu quản trị của InfluxDB 3 Enterprise ghi các ngưỡng **mặc định** khi sử dụng engine Parquet:

| Giới hạn | Mặc định | Cách cấu hình (nếu engine hỗ trợ) |
| --- | ---: | --- |
| Database | 100 | `--num-database-limit` |
| Tổng tables trên tất cả DB | 10.000 | `--num-table-limit` |
| Cột trên mỗi table, gồm time | 500 | `--num-total-columns-per-table-limit` |

Các biến môi trường cấu hình tương ứng có tiền tố `INFLUXDB3_` và phiên bản cũ có alias. Kiểm tra bằng `influxdb3 serve --help-all` hoặc hướng dẫn cho **đúng phiên bản đang chạy**; không tùy tiện sửa cấu hình production.

### 7.2. Enterprise với upgraded storage engine

Các bản Enterprise mới có **upgraded storage engine**, và cluster được tạo mới mặc định dùng engine đó. Với engine này:

1. Những giới hạn `num-database-limit`, `num-table-limit`, `num-total-columns-per-table-limit` của Parquet engine **không áp dụng**.
2. Cờ cũ nếu khai báo có thể bị **bỏ qua** và gây cảnh báo lúc khởi động.
3. Có tùy chọn mới `--max-total-columns`, mặc định **10.000.000** cột **trên toàn instance**, không phải 10 triệu cột mỗi table.
4. Vẫn phải tính sức chứa thực tế: RAM/CPU, catalog, throughput ingest, compaction và hiệu năng query. “Không có cap database/table tương đương” không đồng nghĩa “tạo vô hạn mà không tốn tài nguyên”.

**Hành động trước khi mở rộng Enterprise:** Lấy thông tin phiên bản, xác nhận engine từ log/cấu hình chính thức, đọc release notes. Không suy từ một tài liệu cũ có bảng “100/10.000/500” rằng những cờ đó còn kiểm soát deployment upgraded engine.

### 7.3. InfluxDB 3 Cloud

Tài liệu quản trị **InfluxDB 3 Cloud** công bố các giới hạn **100 databases**, **10.000 tables trên toàn bộ databases**, **500 cột/table**. Đây là dòng dịch vụ managed riêng, không dùng cùng bảng quota với **Cloud Serverless** hay **Cloud Dedicated**. Khi lập capacity plan phải xem thêm **quota dịch vụ, agreement** và công cụ quản trị mà tài khoản được cung cấp.

---

## 8. Cloud Serverless: Hai lớp giới hạn cần tính độc lập

Trong **InfluxDB Cloud Serverless**, hệ thống quản lý **bucket**; engine 3 bên dưới biểu diễn measurement thành table và tags/fields/time thành columns.

### 8.1. Giới hạn lưu trữ theo namespace

| Đơn vị | Giới hạn công bố |
| --- | --- |
| Tables/measurements mỗi namespace = organization + bucket | **500** |
| Columns mỗi table, bao gồm `time` | **200** |
| Số tag/field columns có thể có trong một table 200 cột | Tối đa **199** sau khi trừ `time` |

Ví dụ: một bucket `sensor_raw` có 475 measurements; nếu thêm 40 measurements mới, tổng sẽ là **515**, vượt giới hạn 500. Một measurement đã có 185 cột muốn bổ sung 20 tên field mới sẽ thành **205**, vượt giới hạn 200.

### 8.2. Quota theo gói và rate limit

Tài liệu Cloud Serverless công bố:

| Gói | Buckets | Write data-in | Hạn giữ dữ liệu tiêu biểu |
| --- | --- | --- | --- |
| Free | **2 buckets** (không kể một số bucket hệ thống) | **5 MB / 5 phút** | **30 ngày** |
| Usage-Based | Giới hạn tài nguyên theo gói; có thể tạo nhiều buckets | **300 MB / 5 phút** | Tùy chính sách gói/bucket |

Đây là ngưỡng được công bố tại thời điểm biên soạn, **không bảo đảm giống hệt một hợp đồng cá nhân hoặc tương lai**. Ngoài quota write, còn có ngưỡng read/query, số partitions/files được xử lý và các giới hạn request. API có thể trả **429 Too Many Requests** khi vượt quota rate, dù table chỉ có vài cột.

**Đừng nhầm lỗi 429 với lỗi schema.** Việc tách measurement hoặc xóa một cột không tự chữa rate limit; cần giảm lượng ghi, batch hợp lý, tổng hợp trước khi ghi, điều chỉnh plan/quota hoặc cân đối kiến trúc.

### 8.3. Đường kiểm tra

- UI Cloud Serverless: xem **Buckets**, Usage/billing/quota và lỗi hiển thị.
- `influx bucket list` hoặc API `/api/v2/buckets` theo quyền được cấp: đếm buckets trong organization.
- Dùng **Flight SQL**/client tương thích để truy vấn `information_schema.tables` và `information_schema.columns` trong từng bucket/database tương ứng.
- Từ log ingest, phát hiện lỗi kiểu `couldn't create columns in table ... limit is 200` hoặc `couldn't create new table ... limit is 500`.

Nếu gần giới hạn cấu trúc storage, tham khảo hỗ trợ InfluxData khi cần mức cao hơn; quota plan chỉnh được không đồng nghĩa giới hạn table/cột ở engine cũng tự nâng.

---

## 9. Cloud Dedicated và Clustered: Table/column limit theo database

Hai sản phẩm này đều có:

| Giới hạn | Giá trị mặc định | Phạm vi & điều kiện |
| --- | --- | --- |
| Table/measurement | **500** | **Mỗi database**, có thể nâng |
| Column | **250** | **Mỗi table**, gồm `time` |
| Mức cấu hình columns cao nhất theo tài liệu | **1.000** | Theo cấu hình database/sản phẩm |
| Tag + field columns khi dùng mặc định 250 | **249** | Đã trừ `time` |

Cần phân biệt với **3 Core**: Core có **2.000 tables trên toàn instance**, còn Dedicated/Clustered mặc định **500 tables mỗi database**, với đường cấu hình nâng riêng.

### 9.1. Kiểm tra và đặt limit bằng công cụ quản trị

Sản phẩm Dedicated/Clustered sử dụng **`influxctl`**:

```bash
# Liệt kê databases mà tài khoản quản trị được phép xem
influxctl database list
```

Ví dụ khi **tạo database mới**, có thể chỉ định table/column limit:

```bash
influxctl database create \
  --retention-period 30d \
  --max-tables 500 \
  --max-columns 250 \
  sensor_raw
```

Đây là lệnh **minh họa có thay đổi tài nguyên**, chỉ chạy trong môi trường lab hoặc sau khi thay đổi được xét duyệt. Cấu hình `--max-tables`/`--max-columns` thuộc **đường quản trị của Dedicated/Clustered**; không dùng trên Core.

**Cảnh báo quan trọng khi cập nhật column limit:** Trong Dedicated/Clustered, cập nhật **column limit của database** áp dụng cho **những table tạo mới**, **không tự tăng ngưỡng của các table hiện có**. Nếu table cũ đang có 249/250 cột, chỉ chạy một lệnh nâng `--max-columns` ở database **không đảm bảo** table đó có thể thêm các cột mới. Xem khả năng cập nhật table riêng hoặc chiến lược table mới theo tài liệu và sự hỗ trợ của bản triển khai.

### 9.2. Tại sao nâng ngưỡng chưa chắc giúp hệ thống?

- Nhiều tables có thể tạo thêm partitions/Parquet files, object storage PUTs, metadata và công việc compactor.
- Table có hàng trăm cột mà rất nhiều NULL có thể làm schema khó đọc và tăng chi phí query.
- Một measurement riêng cho mỗi thiết bị biến 10.000 thiết bị thành 10.000 tables; thường hiệu quả hơn nếu **các thiết bị cùng loại** ghi vào một measurement với `device_id` làm tag, khi cardinality và query phù hợp.
- Ngay cả khi nâng max columns lên 1.000, schema rộng có thể cần xét lại **phân nhóm loại phép đo**, tần suất lấy mẫu và mô hình alert.

---

## 10. Phương pháp đo hiện trạng và dự báo tăng trưởng

### 10.1. Tạo một phiếu kiểm kê cho mỗi deployment

| Nhóm số liệu | Nội dung cần đo | Vì sao |
| --- | --- | --- |
| Identity | Product, edition, version, engine, plan | Chọn đúng nguồn limit |
| Database/bucket | Số hiện tại, số dự kiến, tỷ lệ tăng/tháng | Dự báo namespace và retention |
| Table/measurement | Số hiện tại theo từng DB/bucket; tổng nếu limit ở cấp instance | Tránh áp nhầm phạm vi |
| Columns | Top 10 tables nhiều cột; tag/field keys mới dự kiến | Tìm table sát ngưỡng |
| Series cardinality | Tổng series, tag-value distribution (TSM) | Phát hiện chi phí index/RAM |
| Tốc độ ghi | Điểm/s, bytes/5 phút, burst rate, retry | Tránh quota ingest |
| Tốc độ đọc | Query latency, time range, partitions/files | Tránh quota query và latency |
| Dung lượng/retention | Raw, downsample, dữ liệu bị xóa | Kế hoạch lưu trữ |
| Lỗi | 4xx/429/5xx, partial writes, field conflict, schema limit | Theo dõi trước và sau mở rộng |

Đừng dự báo “số field trong JSON” mà quên các fields tạo ra bởi **agent, processor, firmware version**. Ví dụ Telegraf bổ sung tag `host` hoặc `site` cũng làm tăng schema columns trong InfluxDB 3.

### 10.2. Công thức headroom cơ bản

Với cùng phạm vi giới hạn:

```text
headroom = limit - current_usage
projected_usage = current_usage + additions - verified_removals
utilization_pct = 100 × projected_usage / limit
```

Nếu có 1.840/2.000 tables trên **toàn Core instance**, thêm 190 tables:

```text
headroom hiện tại = 2.000 - 1.840 = 160
projected_usage = 1.840 + 190 = 2.030  -> vượt 30 tables
```

Không nên chỉ tạo thêm database rồi chia 190 tables vào DB mới; **Core tính 2.000 tables toàn server**, việc chia database không tăng headroom tổng.

### 10.3. Đặt ngưỡng cảnh báo nội bộ trước hard limit

Một công thức gợi ý, **không phải giới hạn chính thức của InfluxDB**:

| Mức sử dụng | Hành động gợi ý |
| --- | --- |
| 70% | Rà soát tốc độ tăng và schema mới |
| 80% | Yêu cầu dự báo trong chu kỳ triển khai kế tiếp |
| 90% | Chặn các mở rộng chưa được đánh giá; lên phương án chia workload/đổi product |
| 100% | Khả năng ghi tạo schema mới có thể bị từ chối |

Ngưỡng dự báo phải tính **burst**, rollout firmware không đồng bộ và thời gian phản ứng. Nếu dự kiến tăng 100 cột mỗi lần deploy, ngưỡng “90%” cho table 500 cột có thể đã quá muộn.

---

## 11. Một ví dụ capacity planning từ số liệu thiết bị

Hệ thống IoT dự kiến sau 6 tháng:

- **8.000 thiết bị** ở 12 địa điểm.
- **8 dòng thiết bị**, mỗi dòng có 12 loại measurement.
- Một measurement chung cho từng loại metrics theo dòng thiết bị.
- Mỗi measurement có **5 tags** và **40 fields**.
- Sau nâng cấp firmware, dự kiến bổ sung **25 fields** mỗi measurement.
- Cứ 10 giây mỗi thiết bị gửi một point.

### 11.1. Dự toán table và cột

```text
Số tables = 8 dòng × 12 measurement/dòng = 96 tables
Cột mỗi table hiện tại = 1 time + 5 tags + 40 fields = 46
Cột mỗi table dự kiến = 1 + 5 + 40 + 25 = 71
```

96 tables và 71 cột/table nằm dưới các mức bảng schema nêu ở trên, **nếu đây là các tables thực sự của cùng nhóm**. Nếu không gian có tables khác, phải cộng thêm chúng vào **đúng phạm vi limit**.

### 11.2. Dự toán điểm ghi và dung lượng

```text
8.000 thiết bị × (86.400 / 10) = 69.120.000 điểm/ngày
30 ngày = 2.073.600.000 điểm (theo giả định đầy đủ)
```

**Không được kết luận** vì chỉ có 96 tables nên mọi sản phẩm sẽ xử lý tốt 69 triệu points/ngày. Write throughput, dung lượng, batch, compression, shard/partition, index, CPU và RAM vẫn là giới hạn thực tế.

Nếu 8.000 thiết bị đều ghi 12 measurements mỗi 10 giây, phép tính phải **nhân thêm 12**; công thức trên giả định **mỗi thiết bị một point trong mỗi chu kỳ tổng cộng**. Khi capacity planning, quy định rõ cadence **theo point** và **theo measurement** để tránh thiếu dự toán.

### 11.3. Thử phương án “mỗi thiết bị là một table”

Nếu thay schema thành một table cho mỗi thiết bị và từng loại metrics, số table có thể thành:

```text
8.000 thiết bị × 12 measurement = 96.000 tables
```

Con số này vượt giới hạn table của **3 Core** và vượt nhiều giới hạn mặc định khác; đồng thời tăng chi phí metadata/compaction. Thiết kế với **measurement theo loại phép đo** + tag `device_id` thường phù hợp hơn, miễn là query và engine cho phép cardinality thực tế.

---

## 12. Quy trình mở rộng an toàn

```mermaid
flowchart TD
    A["Xác nhận sản phẩm + edition + engine + plan"] --> B["Đếm DB/bucket, table, columns & cardinality"]
    B --> C["Dự báo tăng trưởng theo đúng phạm vi giới hạn"]
    C --> D{"Còn headroom và đáp ứng hiệu năng?"}
    D -->|Có| E["Thử schema mới trên staging"]
    D -->|Không| F["Thiết kế lại tags/fields/tables hoặc đổi cấu hình/edition phù hợp"]
    F --> E
    E --> G["Benchmark ingest/query, kiểm tra errors/quotas"]
    G --> H{"Đạt tiêu chí?"}
    H -->|Chưa| F
    H -->|Có| I["Triển khai tăng dần, quan sát, có rollback"]
```

Các bước vận hành:

1. **Định danh chính xác hệ thống.** Lưu version và trạng thái engine (đặc biệt 3 Enterprise upgraded/Parquet).
2. **Kiểm kê hiện trạng.** Liệt kê tất cả namespaces và đếm bảng/cột trong từng namespace. Với Core phải cộng table trên mọi database.
3. **Ước lượng worst-case.** Dùng số tag keys, field keys **phân biệt** và measurement mới, không chỉ số điểm mẫu.
4. **Rà soát mô hình.** Chọn đúng tags/fields; tránh thêm một tag/cột cho mỗi biến thể giá trị hoặc tên attribute ngẫu nhiên.
5. **Thử trên staging với dữ liệu đại diện.** Dùng cả trường hợp field tùy chọn, firmware cũ/mới, high-cardinality tags và batch lớn.
6. **Đánh giá rate + query.** Đo ingest, latency, kích thước Parquet/TSM, memory/index và quota; không chỉ kiểm tra một lệnh `SHOW TABLES`.
7. **Triển khai theo pha.** Mở dần nguồn dữ liệu, theo dõi log 4xx/429/5xx, partial writes và dashboards/alerts.
8. **Có đường lui.** Giữ data contract cũ trong thời gian chuyển đổi; version field/table nếu cần. Đừng xóa dữ liệu lịch sử để “giải phóng cột” mà chưa có kế hoạch và quyền phù hợp.

### 12.1. Các lỗi có thể gặp

| Triệu chứng | Phân loại | Bước xác minh |
| --- | --- | --- |
| `limit is 200` khi thêm field trong Cloud Serverless | **Column storage cap** | Đếm toàn bộ cột của table, gồm time |
| `couldn't create new table ... limit is 500` | **Table cap namespace** | Đếm measurements trong bucket bị ảnh hưởng |
| InfluxDB 3 Core báo vượt số database | **Database hard cap** | `influxdb3 show databases`, xác định 5 |
| Core báo vượt số cột dù một point có 4 fields | **Cột tích lũy của schema** | `information_schema.columns`, xem các field keys đã tồn tại |
| Cloud Serverless trả **429** | **Quota tốc độ** | Usage/plan, Retry-After, data-in theo 5 phút |
| InfluxDB 2 OSS chậm khi tăng buckets | **Cảnh báo hiệu năng** | Số active buckets, tài nguyên thực tế, benchmark |
| InfluxDB 1.x báo `max series per database exceeded` | **Cardinality/index** | `SHOW SERIES CARDINALITY` và cấu hình index |
| Enterprise thay `--num-table-limit` nhưng không tác dụng | **Sai engine/option** | Kiểm tra upgraded engine và startup warnings |
| Dedicated tăng max columns DB nhưng table cũ vẫn lỗi | **Giới hạn table cũ không tự tăng** | Kiểm tra thời điểm tạo table và admin config |

### 12.2. Phân biệt nâng limit và sửa schema

Hãy tự hỏi:

- **Điểm nào làm schema tăng?** Nếu mỗi firmware thêm một field `value_<sensor_serial>`, số cột tăng theo thiết bị: lỗi thiết kế tên field. Hãy dùng tag `sensor_id` + field `value` để cột ổn định, đồng thời đánh giá cardinality theo engine.
- **Nhiều tables có giúp query không?** Phân tách loại dữ liệu khác nhau có thể hợp lý; mỗi thiết bị một table thường làm quản trị phức tạp.
- **Có nên nâng limit cột lên 1.000?** Chỉ sau khi chứng minh cột đại diện cho các thuộc tính có ý nghĩa ổn định, đo tác động query và đối chiếu quota đúng product.
- **Có cần giữ mọi field mãi?** Với table hiện có, bỏ field khỏi payload mới không đồng nghĩa xóa cột khỏi schema. Xóa/drop/recreate có thể gây mất dữ liệu, không tự thực hiện để né giới hạn.

---

## 13. Bài tập kiểm tra hiểu biết

### Bài 1 — Đếm đúng cột

Một table trên InfluxDB 3 Core có `time`, 18 tag keys, 476 field keys. Muốn thêm 7 field keys mới.

**Đáp án:** Hiện tại `1 + 18 + 476 = 495` cột. Sau mở rộng `495 + 7 = 502`, **vượt ngưỡng 500**. Chỉ còn 5 cột trong giới hạn. Việc mỗi điểm chỉ gửi vài fields không làm thay đổi phép đếm cột của table.

### Bài 2 — Tính limit table toàn instance

Core có database A 1.400 tables, B 350 tables, C 200 tables. Nhóm muốn tạo thêm 90 tables ở D (database D chưa tồn tại).

**Đáp án:** Tables đang dùng = `1.950`, headroom = `2.000 - 1.950 = 50`. Thêm 90 sẽ thành **2.040**, vượt 40. Tạo database D có thể còn trong hạn 5 databases, nhưng **không giải quyết** số table toàn instance.

### Bài 3 — Phân biệt quota plan và schema

Cloud Serverless Free có một bucket với 20 tables, mỗi table 30 cột, nhưng ingest trả 429 sau một đợt gửi dữ liệu lớn.

**Đáp án:** Không phải do cap 500 tables hay 200 cột/table; nhiều khả năng là **vượt quota tốc độ data-in** theo gói. Kiểm tra Usage, lỗi 429 và `Retry-After` rồi thiết kế batch/rate phù hợp.

### Bài 4 — Nâng column limit có tác dụng lên table cũ không?

Trong Cloud Dedicated, table `sensor` được tạo khi database đặt `--max-columns 250`. Sau đó admin nâng mức của database lên 500.

**Đáp án:** Theo tài liệu Dedicated, cập nhật column limit ở database **áp dụng cho table mới**, **không tự mở limit của table đã có**. Phải xem cách quản trị table đang tồn tại của sản phẩm hoặc dùng chiến lược table mới có kiểm chứng.

### Bài 5 — Enterprise nâng storage engine

Một cluster Enterprise upgraded engine có `--num-table-limit 10000` trong manifest, nhưng sau restart log nói option bị bỏ qua.

**Đáp án:** Đó là tùy chọn của **Parquet engine cũ**; upgraded engine không áp dụng giới hạn table tương đương. Đọc storage engine config, quan sát catalog và dùng ngưỡng tài nguyên/thực nghiệm phù hợp. Không đánh dấu cluster là “không tuân thủ limit” chỉ vì số table vượt 10.000 của engine cũ.

### Bài 6 — Thiết kế measurement cho 1.000 cảm biến

Bạn dự kiến đặt `measurement=sensor_<device_id>`, tạo 1.000 measurements, và mỗi measurement có 20 fields. So với một measurement `sensor` có tag `device_id`, phương án nào phù hợp?

**Đáp án:** Thường ưu tiên measurement chung `sensor` và `device_id` làm tag nếu cùng loại phép đo/cadence/query. Phương án này giảm số tables, nhưng phải đánh giá tag cardinality và tính ổn định của danh tính thiết bị, đặc biệt với 1.x/2.x TSM. Không có quy tắc mọi loại dữ liệu đều phải dồn vào một measurement.

---

## 14. Checklist triển khai

- [ ] Xác nhận **tên sản phẩm**, version, edition, engine và cloud plan.
- [ ] Xác nhận **đơn vị áp dụng limit**: toàn instance, mỗi database, mỗi bucket/namespace, hay mỗi table.
- [ ] Phân biệt **hard limit**, **giới hạn có thể cấu hình**, **khuyến nghị hiệu năng** và **quota tốc độ**.
- [ ] Có số lượng database/bucket hiện tại; với API phân trang đã lấy đủ các trang.
- [ ] Có số tables trong **mọi databases** nếu sản phẩm giới hạn toàn instance.
- [ ] Có số cột/table, **bao gồm time và tất cả tag/field keys phân biệt**.
- [ ] Với TSM 1.x/2.x, đã đo **series cardinality** và tag values thay vì áp ngưỡng cột của 3.x.
- [ ] Với Enterprise, đã xác minh **upgraded engine** hay **Parquet engine cũ**.
- [ ] Với Dedicated/Clustered, đã xác minh limit table hiện có trước khi chỉ tăng giới hạn ở database.
- [ ] Đã tính headroom cho rollout và ước lượng tốc độ tăng schema theo firmware/Telegraf.
- [ ] Đã kiểm thử ingest/query trên staging với dữ liệu thực và các field tùy chọn.
- [ ] Đã chuẩn bị quan sát lỗi 400/413/429/5xx, partial writes, latency và backlog.
- [ ] Đã có cách rollout theo pha và rollback không làm mất dữ liệu lịch sử.

**Nguyên tắc:** Mở rộng InfluxDB là đồng thời quản lý **schema, quota, cardinality và throughput**. Một table còn trống nhiều hàng vẫn có thể hết ngân sách cột; một instance còn nhiều cột vẫn có thể hết ngân sách table hoặc quota write; một deployment TSM không có limit “500 cột” vẫn có thể gặp sự cố vì series quá nhiều. Luôn đo đúng **đơn vị của sản phẩm thật** trước khi tăng quy mô.

## Tài liệu tham khảo chính thức

Những tài liệu dưới đây phân biệt rõ engine và product. Trước mỗi lần nâng phiên bản, đối chiếu lại vì giới hạn có thể thay đổi.

1. [InfluxDB 3 Core — Manage databases; database, table, column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) — 5 databases, 2.000 tables toàn instance, 500 cột/table.
2. [InfluxDB 3 Core — List databases](https://docs.influxdata.com/influxdb3/core/admin/databases/list/) — `influxdb3 show databases`.
3. [InfluxDB 3 Core — Explore your schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/) — `SHOW TABLES`, `SHOW COLUMNS` và `information_schema`.
4. [InfluxDB 3 Enterprise — Manage databases](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/) — ngưỡng catalog ở phần tài liệu database.
5. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — **Parquet engine vs upgraded engine**, cảnh báo cờ `num-*` không còn hiệu lực.
6. [InfluxDB 3 Enterprise — Storage engine config](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — `--max-total-columns` trên upgraded engine.
7. [InfluxDB 3 Cloud — Manage databases](https://docs.influxdata.com/influxdb3/cloud/admin/databases/) — 100 databases, 10.000 tables, 500 cột/table theo sản phẩm.
8. [Cloud Serverless — Limits and quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/) — 500 tables/namespace, 200 cột/table và quota Free/Usage-Based.
9. [Cloud Dedicated — Manage databases](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/databases/) — 500 tables, 250 cột mặc định, tới 1.000 cột; thay đổi limit cho table mới.
10. [Clustered — Manage databases](https://docs.influxdata.com/influxdb3/clustered/admin/databases/) — `influxctl`, cấu hình bảng/cột ở database.
11. [InfluxDB 2 OSS — Create bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) — khoảng 20 active buckets là khuyến nghị hiệu năng.
12. [InfluxDB 2 OSS — Explore schema with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/explore-schema/) — `schema.measurements` và `schema.measurementFieldKeys`.
13. [InfluxDB Cloud (TSM) — Account limits](https://docs.influxdata.com/influxdb/cloud/account-management/limits/) — quota theo plan/bucket/cardinality/ingest.
14. [InfluxDB 1 OSS — Explore schema](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SHOW DATABASES`, `SHOW MEASUREMENTS`, `SHOW SERIES CARDINALITY`.
15. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — `max-series-per-database`, `max-values-per-tag` đối với inmem index.
