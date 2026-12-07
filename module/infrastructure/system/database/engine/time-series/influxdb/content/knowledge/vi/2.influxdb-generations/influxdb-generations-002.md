# InfluxDB 1.x: database, retention policy và InfluxQL

> **Phạm vi phiên bản:** Bài học dùng mô hình và cú pháp của **InfluxDB OSS 1.x**, với các ví dụ tương thích InfluxDB 1.8.x, CLI `influx` đời 1.x và HTTP API `/query`, `/write` trên cổng mặc định `8086`. InfluxDB 2.x tổ chức dữ liệu bằng *bucket* và có API/xác thực khác; InfluxDB 3.x có kiến trúc và khả năng truy vấn riêng. Không đem các lệnh tạo `organization`, `bucket` hoặc truy vấn Flux của 2.x áp thẳng vào lab 1.x này.

## 1. Mục tiêu và tình huống thực tế

Một hệ thống giám sát có hàng trăm máy chủ gửi mức sử dụng CPU mỗi 10 giây; hệ thống cảm biến gửi nhiệt độ mỗi phút; phần mềm còn phát sinh sự kiện vận hành có thời điểm xảy ra. Dữ liệu này được hỏi theo trục thời gian: “CPU máy `edge-01` trong 30 phút vừa qua thế nào?”, “đỉnh nhiệt độ theo từng thiết bị?”, “số liệu chi tiết cần giữ bao lâu, số liệu tổng hợp cần giữ bao lâu?”.

Sau bài học, bạn có thể:

1. Giải thích quan hệ **database → retention policy (RP) → measurement → point** trong InfluxDB 1.x, cũng như vai trò của **tag, field, timestamp**.
2. Tạo database, RP mặc định và RP không mặc định; biết dữ liệu được ghi/đọc ở đâu và khi nào hết hạn.
3. Ghi dữ liệu bằng line protocol; truy vấn bằng **InfluxQL** với `SELECT`, `WHERE`, `GROUP BY time()`, các hàm tổng hợp và lệnh `SHOW`.
4. Tạo lộ trình giữ dữ liệu thô ngắn hạn và dữ liệu tổng hợp dài hạn bằng **continuous query (CQ)**; biết cách kiểm tra các lỗi phổ biến.

### 1.1. Cấu trúc cần nhớ

```mermaid
flowchart TD
    A["InfluxDB OSS 1.x"] --> B["Database: sensor_lab"]
    B --> C["RP mặc định: raw_7d"]
    B --> D["RP: hourly_180d"]
    B --> E["RP: autogen (nếu được tạo)"]
    C --> F["Measurement: cpu / sensor"]
    D --> G["Measurement: cpu_hourly"]
    F --> H["Point = measurement + tags + fields + timestamp"]
    G --> I["Giá trị tổng hợp theo giờ"]
```

**Database** là không gian logic chứa dữ liệu chuỗi thời gian, người dùng, RP và continuous query. **Retention policy** thuộc một database, xác định thời gian lưu và cách phân chia dữ liệu thành các **shard group**. Một database có thể có nhiều RP, nhưng chỉ **một RP là mặc định** tại một thời điểm. **Measurement** tương tự tên loại phép đo, ví dụ `cpu` hoặc `temperature`; measurement cùng tên ở hai RP là hai tập dữ liệu riêng.

Vì vậy, khi nói “dữ liệu `cpu` của `sensor_lab`”, câu hỏi vẫn thiếu RP nếu database có nhiều chính sách lưu giữ. Cú pháp tham chiếu đầy đủ trong truy vấn là `"database"."retention_policy"."measurement"`.

## 2. Dữ liệu chuỗi thời gian được biểu diễn như thế nào?

Xét một dòng **line protocol** dùng để ghi một điểm đo:

```text
cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true 1700000000000000000
```

| Thành phần | Giá trị trong ví dụ | Ý nghĩa |
|---|---|---|
| Measurement | `cpu` | Loại số liệu cần lưu |
| Tag set | `host=edge-01`, `region=hcm` | Thuộc tính dạng chuỗi dùng để chọn/nhóm series, được lập chỉ mục trong InfluxDB 1.x |
| Field set | `usage_user=18.5`, `usage_idle=81.5`, `online=true` | Giá trị đo hoặc trạng thái; field value có kiểu float, integer, boolean hoặc string |
| Timestamp | `1700000000000000000` | Thời điểm UTC dưới dạng Unix nanoseconds nếu không chỉ định precision khác |

Trong line protocol có **một dấu cách** giữa measurement/tags và fields; nếu có timestamp, thêm một dấu cách trước timestamp. Dấu phẩy phân cách các tag hoặc các field; dấu bằng gắn key với value. Dòng trên là **ví dụ giải thích cấu trúc** dùng timestamp lịch sử, **không dùng để kiểm tra RP bảy ngày** ở phần lab bên dưới vì điểm đã quá hạn.

Các kiểu field quan trọng:

```text
sensor,device=thermo-01 temperature_c=28.4,count=12i,alarm=false,unit="celsius"
```

- `28.4` là **float**; `12i` là **integer 64-bit** vì có hậu tố `i`; `false` là boolean; `"celsius"` là chuỗi có dấu nháy kép.
- Tag value **luôn là chuỗi**, ngay cả khi trông giống số; không tính trung bình trên một tag. Những giá trị cần tính toán như `temperature_c` hoặc `usage_user` phải là **field**.
- Khi bỏ timestamp trong dòng ghi, InfluxDB gắn thời điểm nhận dữ liệu theo đồng hồ server. Khi truyền timestamp, `/write` mặc định hiểu **nanoseconds**; với giây hoặc mili giây phải dùng `precision=s` hoặc `precision=ms` tương ứng.
- Trong cùng một measurement và một shard, một field key cần giữ kiểu nhất quán; cố ghi float rồi integer vào cùng field có thể gặp `field type conflict`.

**Series và cardinality:** Về mặt tra cứu/chỉ mục, một tổ hợp measurement và bộ tag tạo nên một khóa chuỗi theo thời gian; tài liệu thuật ngữ InfluxDB 1.x còn mô tả các chuỗi field riêng bên trong tổ hợp này. Nhiều giá trị tag khác nhau tạo thêm chuỗi cần quản lý. Hãy dùng tag cho các chiều lọc thường xuyên có tập giá trị hữu hạn như `host`, `region`, `site`; tránh dùng mã request, UUID giao dịch, timestamp dạng chuỗi hay nội dung log thay đổi liên tục làm tag. Đưa dữ liệu có tính duy nhất cao vào field hoặc hệ thống lưu sự kiện thích hợp.

**Trùng điểm:** Với cùng measurement, cùng tập tag và cùng timestamp, khi ghi thêm điểm, InfluxDB hợp nhất các field; nếu một field key bị ghi lại, giá trị mới ghi đè giá trị cũ. Khi ingest, vì thế cần thống nhất quy tắc tạo timestamp và khóa tag để không ghi đè số liệu ngoài ý muốn.

**Với sự kiện vận hành**, có thể dùng một measurement riêng như `deployment`, giữ `service` và `environment` làm tag, còn mã bản phát hành và nội dung sự kiện làm field:

```text
deployment,service=checkout,environment=prod succeeded=true,release="v1.4.2"
```

Không tạo tag duy nhất cho mỗi sự kiện trừ khi đã tính toán tác động cardinality. Khi cần đếm số lần triển khai thành công trong một khoảng thời gian, có thể dùng `COUNT("succeeded")` kèm bộ lọc field `"succeeded" = true` và `GROUP BY time(1h), "service"`. Đây vẫn là InfluxQL trên field/tag/timestamp; bài toán lưu log chi tiết hoặc truy vấn văn bản tự do có thể cần kho dữ liệu khác.

## 3. Database và retention policy trong InfluxDB 1.x

### 3.1. Database, RP mặc định và `autogen`

Theo cấu hình InfluxDB OSS 1.x thường dùng, lệnh `CREATE DATABASE` tạo database cùng RP `autogen` với thời gian lưu **vô hạn** và đặt nó làm mặc định. Có thể tắt hành vi tự tạo RP trong cấu hình server; vì vậy luôn kiểm tra bằng `SHOW RETENTION POLICIES` thay vì giả định. Trên kết quả `SHOW`, `autogen` vô hạn thường hiện `duration = 0s`; `0s` trong trường hợp này biểu thị **không hết hạn**, không phải xóa ngay.

Khi có RP mặc định, thao tác ghi không chỉ rõ RP sẽ đi vào RP đó; truy vấn `FROM "cpu"` cũng đọc `cpu` ở RP mặc định. **Đổi RP mặc định không tự di chuyển dữ liệu đã ghi trước đó**: điểm nằm trong `autogen` vẫn ở `autogen` cho đến khi được xóa, chuyển hoặc hết hạn theo chính sách của chính nó.

### 3.2. Các thuộc tính của retention policy

| Thuộc tính | Vai trò | Lưu ý trong InfluxDB OSS 1.x |
|---|---|---|
| `DURATION` | Khoảng thời gian giữ dữ liệu tính theo timestamp của điểm | Tối thiểu 1 giờ; `INF` nghĩa là vô hạn; `7d`, `30d`, `26w` là các duration phổ biến |
| `REPLICATION` | Số bản sao dữ liệu mong muốn | OSS đơn nút không có nhân bản cluster; dùng `REPLICATION 1` cho ví dụ, không coi là cơ chế HA |
| `SHARD DURATION` | Khoảng thời gian được gộp vào mỗi shard group | Có thể để hệ thống chọn mặc định; shard group ảnh hưởng độ hạt khi xóa dữ liệu cũ |
| `DEFAULT` | Đặt RP này thành RP mặc định của database | Chỉ một RP là mặc định; ảnh hưởng ghi/đọc không nêu RP trong tương lai |

InfluxDB 1.x lưu dữ liệu theo **shard group** có khoảng thời gian xác định. Việc hết hạn RP được kiểm tra định kỳ và loại bỏ **cả shard group** đủ điều kiện, không xóa từng point chính xác vào giây hết hạn. Mặc định công việc kiểm tra retention thường chạy mỗi **30 phút** (có thể cấu hình); một point vừa vượt thời hạn có thể vẫn hiện tạm thời cho tới khi group chứa nó được xóa.

Với cấu hình tự chọn shard group thường gặp, RP dưới 2 ngày dùng shard group 1 giờ; khoảng 2 ngày đến 6 tháng dùng 1 ngày; lâu hơn dùng 7 ngày. Không giảm `SHARD DURATION` vô tội vạ vì quá nhiều shard cũng gây chi phí vận hành. Với dữ liệu vận hành thông thường, hãy bắt đầu bằng giá trị mặc định.

### 3.3. Mẫu lệnh quản trị

Trong **InfluxQL**, dấu nháy kép bao **identifier** (tên database, RP, measurement, field, tag); dấu nháy đơn bao **giá trị chuỗi trong điều kiện truy vấn**. Những lệnh dưới đây sẽ được thực hành ở mục 4:

```sql
CREATE DATABASE "sensor_lab";
SHOW DATABASES;

CREATE RETENTION POLICY "raw_7d"
  ON "sensor_lab" DURATION 7d REPLICATION 1 DEFAULT;

CREATE RETENTION POLICY "hourly_180d"
  ON "sensor_lab" DURATION 180d REPLICATION 1;

SHOW RETENTION POLICIES ON "sensor_lab";

-- Ví dụ quản trị độc lập, chỉ chạy nếu chủ đích thay thời hạn:
ALTER RETENTION POLICY "raw_7d" ON "sensor_lab" DURATION 14d;

-- Ví dụ đổi RP mặc định:
ALTER RETENTION POLICY "raw_7d" ON "sensor_lab" DEFAULT;
```

Lưu ý: Cú pháp `--` ở trên dùng để minh họa ý nghĩa khi **đọc** block; để chạy tương tác, nhập từng câu lệnh InfluxQL riêng, không dán dòng chú thích vào CLI nếu client đang dùng không hỗ trợ. Nếu chạy lệnh đổi `DURATION 14d`, RP lab sẽ không còn đúng tên `raw_7d` theo nghĩa thời hạn; **bỏ qua hai lệnh `ALTER` trong quy trình thực hành chính**. `DROP RETENTION POLICY` sẽ xóa dữ liệu trong RP đó, vì vậy chỉ dùng khi đã chủ động chấp nhận mất dữ liệu.

## 4. Lab: tạo database, ghi và đọc dữ liệu

**Điều kiện:** InfluxDB OSS 1.8.x đang chạy trên máy lab ở `http://localhost:8086`, có `influx` CLI 1.x và `curl`; ví dụ giả định server lab chưa có database `sensor_lab`. Trong môi trường có xác thực, cần cung cấp thông tin đăng nhập phù hợp cho CLI/API. Các ví dụ dưới đây dùng HTTP không xác thực **chỉ cho môi trường phát triển cục bộ**.

### 4.1. Tạo database và hai RP

Mở shell hệ điều hành:

```bash
influx -precision rfc3339
```

Sau đó nhập vào dấu nhắc `>` của **InfluxDB CLI**:

```sql
CREATE DATABASE "sensor_lab"
USE "sensor_lab"
SHOW RETENTION POLICIES ON "sensor_lab"

CREATE RETENTION POLICY "raw_7d" ON "sensor_lab" DURATION 7d REPLICATION 1 DEFAULT

CREATE RETENTION POLICY "hourly_180d" ON "sensor_lab" DURATION 180d REPLICATION 1

SHOW RETENTION POLICIES ON "sensor_lab"
```

Kết quả cần quan sát: `raw_7d` có `duration` 7 ngày và cột `default` là `true`; `hourly_180d` có thời hạn 180 ngày và `default` là `false`. `autogen` có thể vẫn tồn tại, nhưng sau khi đặt `raw_7d` làm mặc định thì `autogen` không còn là đích mặc định.

### 4.2. Ghi dữ liệu mới bằng CLI

Vẫn ở CLI đã `USE "sensor_lab"`, nhập các dòng sau. Cố ý **không cung cấp timestamp** để server tự ghi nhận thời điểm hiện tại: khi truy vấn trong giờ tiếp theo, dữ liệu vẫn nằm trong RP bảy ngày.

```sql
INSERT cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true
INSERT cpu,host=edge-01,region=hcm usage_user=28.0,usage_idle=72.0,online=true
INSERT cpu,host=edge-02,region=hcm usage_user=55.0,usage_idle=45.0,online=false
INSERT sensor,device=thermo-01,site=lab-a temperature_c=28.4,battery_pct=85.0
INSERT sensor,device=thermo-02,site=lab-a temperature_c=30.2,battery_pct=74.0
```

Vì `raw_7d` đang là mặc định, các điểm này được ghi vào `sensor_lab.raw_7d`. Để kiểm tra độc lập với cấu hình mặc định, hãy gọi từ **shell hệ điều hành**:

```bash
curl -i -XPOST 'http://localhost:8086/write?db=sensor_lab&rp=raw_7d' \
  --data-binary 'cpu,host=edge-03,region=hcm usage_user=39.5,usage_idle=60.5,online=true'
```

Phản hồi thành công cho API `/write` v1 thường có HTTP **204 No Content** (không có JSON trả dữ liệu). Trong request trên, `db` chọn database và `rp` chọn RP; bỏ `rp` sẽ dùng RP mặc định. `/write` yêu cầu database đã tồn tại. Ở API này, nếu timestamp được truyền dưới dạng số nguyên **giây**, cần thêm `&precision=s` trên URL; không có tham số `precision` thì mặc định đọc timestamp là nanoseconds.

### 4.3. Đọc dữ liệu và khám phá cấu trúc

Quay lại InfluxDB CLI:

Các truy vấn dài bên dưới được xuống dòng để dễ đọc. Khi nhập vào CLI tương tác 1.x, hãy ghép các dòng thuộc **cùng một câu lệnh** thành một dòng rồi nhấn Enter; mỗi lệnh `SHOW` có thể chạy riêng.

```sql
SHOW MEASUREMENTS
SHOW FIELD KEYS FROM "cpu"
SHOW TAG KEYS FROM "cpu"
SHOW TAG VALUES FROM "cpu" WITH KEY = "host"

SELECT "usage_user", "usage_idle"
  FROM "cpu"
  WHERE "host" = 'edge-01' AND time >= now() - 1h
  ORDER BY time DESC
  LIMIT 10
```

Các hàng `edge-01` vừa ghi sẽ xuất hiện với timestamp RFC3339 nhờ cờ `-precision rfc3339` của CLI. `SHOW FIELD KEYS` liệt kê các key kiểu field, còn `SHOW TAG KEYS` liệt kê các chiều tag; đây là cách tự xác minh mô hình dữ liệu trước khi viết truy vấn.

Có thể tham chiếu đầy đủ database/RP ngay cả khi database mặc định đã đổi:

```sql
SELECT "usage_user"
  FROM "sensor_lab"."raw_7d"."cpu"
  WHERE time >= now() - 1h
  ORDER BY time DESC LIMIT 10

SELECT * FROM "sensor_lab"."hourly_180d"."cpu_hourly"
  WHERE time >= now() - 1d
```

Lệnh thứ hai **chưa có dữ liệu ngay** vì đến mục 6 mới tạo measurement tổng hợp `cpu_hourly`. Kết quả rỗng trong trường hợp này là đúng, không phải lỗi truy vấn.

Nếu truy vấn qua HTTP API v1 thay vì CLI, dùng **`/query`**, không dùng endpoint Flux hay SQL:

```bash
curl -G 'http://localhost:8086/query' \
  --data-urlencode 'db=sensor_lab' \
  --data-urlencode 'q=SELECT "usage_user" FROM "raw_7d"."cpu" WHERE time >= now() - 1h LIMIT 5'
```

API trả JSON với các trường như `results`, `series`, `columns`, `values`. Truy vấn quản trị qua `/query` cũng dùng tham số `q`, chẳng hạn `SHOW DATABASES`.

## 5. InfluxQL: những câu hỏi có thể trả lời

**InfluxQL** là ngôn ngữ truy vấn dạng SQL-like dành cho InfluxDB 1.x, nhưng không phải SQL quan hệ hoàn chỉnh. Nó tập trung vào measurement, lựa chọn series theo tag, lọc thời gian và tổng hợp các field. InfluxQL không có `JOIN` giữa các measurement theo kiểu SQL thông thường; khi cần ghép sự kiện liên bảng, phải cân nhắc mô hình ghi dữ liệu hoặc xử lý bên ngoài.

### 5.1. Lọc theo thời gian, tag và field

```sql
-- Tag: giá trị chuỗi đặt trong nháy đơn.
SELECT "usage_user", "online" FROM "cpu"
  WHERE "region" = 'hcm' AND time >= now() - 30m

-- Tag có thể lọc bằng biểu thức chính quy.
SELECT "usage_user" FROM "cpu"
  WHERE "host" =~ /^edge-0[12]$/ AND time >= now() - 1h

-- Field số có thể so sánh giá trị.
SELECT "usage_user" FROM "cpu"
  WHERE "usage_user" >= 25 AND time >= now() - 1h
```

Ghi nhớ: điều kiện string/tag là `'hcm'`, không phải `"hcm"`; dấu nháy kép thường dùng cho *identifier*. Tag được index nên lọc theo tag có ích cho truy vấn có nhiều series, còn điều kiện trên field thường đòi hỏi quét dữ liệu trong tập series đã chọn. Luôn giới hạn **khoảng thời gian hợp lý** cho bảng điều khiển, cảnh báo và truy vấn thăm dò.

### 5.2. Tổng hợp trên field

```sql
SELECT MEAN("usage_user") AS "avg_user",
       MAX("usage_user") AS "peak_user",
       COUNT("usage_user") AS "samples"
  FROM "cpu"
  WHERE time >= now() - 1h

SELECT LAST("temperature_c") AS "latest_temp"
  FROM "sensor"
  WHERE time >= now() - 1h
  GROUP BY "device"
```

`MEAN`, `MAX`, `MIN`, `SUM`, `COUNT`, `LAST` và `PERCENTILE` là những hàm thường dùng. Đầu vào của hàm tổng hợp số là **field**, không phải tag. `COUNT` đếm số giá trị field không null trong vùng dữ liệu, không mặc nhiên là số host hay số measurement.

### 5.3. Chia nhóm theo khoảng thời gian

```sql
SELECT MEAN("usage_user") AS "avg_user"
  FROM "cpu"
  WHERE time >= now() - 1h
  GROUP BY time(5m), "host"
  fill(none)

SELECT MAX("temperature_c") AS "max_temp"
  FROM "sensor"
  WHERE time >= now() - 6h
  GROUP BY time(10m), "device"
  fill(null)
```

`GROUP BY time(5m)` chia thời gian thành các cửa sổ 5 phút dựa trên ranh giới thời gian cố định của InfluxDB, **không bắt đầu chính xác tại giá trị `now() - 1h`**. Timestamp của hàng tổng hợp thường là **đầu cửa sổ**, nên nó có thể sớm hơn mốc lọc ở `WHERE` dù các điểm được dùng đều nằm trong vùng lọc.

`fill(none)` bỏ qua cửa sổ không có dữ liệu; `fill(null)` trả cửa sổ với giá trị null (hành vi mặc định). `fill(previous)` có thể lấy giá trị của cửa sổ có dữ liệu trước trong phạm vi truy vấn, nhưng không tự đi tìm điểm nằm ngoài phạm vi. Tránh tự động `fill(0)` cho tỷ lệ CPU hay nhiệt độ: “không có dữ liệu” khác với “giá trị bằng 0”.

Khi phân tích số liệu theo host, `GROUP BY "host"` giữ các chuỗi riêng thay vì trộn dữ liệu của tất cả máy. Không thể `GROUP BY` một **field** theo cách tương tự; nếu cần phân nhóm theo đặc tính ổn định, hãy thiết kế nó thành tag từ lúc ingest.

### 5.4. Lệnh kiểm tra schema và mức độ phình series

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "sensor_lab"
SHOW MEASUREMENTS ON "sensor_lab"
SHOW SERIES ON "sensor_lab" FROM "cpu" LIMIT 10
SHOW SERIES CARDINALITY ON "sensor_lab"
SHOW SHARDS
```

`SHOW SERIES CARDINALITY` cung cấp ước lượng số series (có biến thể `EXACT` nếu cần đếm chính xác, tốn tài nguyên hơn). Cardinality tăng mạnh thường xuất phát từ tag có quá nhiều giá trị như `request_id`, `session_id`, `url` chứa tham số động. `SHOW SHARDS` giúp nhìn các shard group phục vụ việc truy dấu dữ liệu hết hạn; tránh dùng `DROP SHARD` trong lab vì thao tác đó hủy dữ liệu vật lý.

## 6. Kết hợp retention policy và continuous query để downsample

Giữ mọi điểm CPU thô mãi mãi gây tốn đĩa và làm các truy vấn phạm vi dài phải đọc nhiều điểm. Mẫu thiết kế thường gặp là:

| Cấp dữ liệu | Nơi lưu | Độ phân giải | Thời gian giữ | Mục đích |
|---|---|---|---|---|
| Thô | `sensor_lab.raw_7d.cpu` | Mỗi mẫu do agent ghi, ví dụ 10 giây | 7 ngày | Tìm nguyên nhân sự cố gần đây |
| Tổng hợp | `sensor_lab.hourly_180d.cpu_hourly` | Trung bình theo 1 giờ và host | 180 ngày | Xu hướng, năng lực vận hành, báo cáo |

RP **chỉ làm nhiệm vụ giữ/xóa theo thời gian**; nó không tự tạo dữ liệu tổng hợp. Trong InfluxDB 1.x, **CQ** là một câu InfluxQL được lên lịch chạy định kỳ để đọc measurement nguồn, tính toán và ghi sang measurement đích.

### 6.1. Tạo CQ: làm giàu dữ liệu dài hạn

Sau khi đã tạo hai RP ở mục 4, chạy trong CLI:

```sql
CREATE CONTINUOUS QUERY "cq_cpu_hourly" ON "sensor_lab"
RESAMPLE EVERY 10m FOR 2h
BEGIN
  SELECT MEAN("usage_user") AS "avg_usage_user"
  INTO "hourly_180d"."cpu_hourly"
  FROM "raw_7d"."cpu"
  GROUP BY time(1h), "host", "region"
END

SHOW CONTINUOUS QUERIES
```

Giải thích:

- `FROM "raw_7d"."cpu"` chỉ rõ measurement nguồn, không phụ thuộc RP mặc định; `INTO "hourly_180d"."cpu_hourly"` chỉ rõ RP và measurement đích.
- `GROUP BY time(1h), "host", "region"` tính riêng theo từng giờ và từng tổ hợp hai tag; nếu không nhóm theo tag, dữ liệu đích có thể mất ngữ cảnh host. Có thể dùng `GROUP BY time(1h), *` để giữ toàn bộ tag khi yêu cầu phù hợp.
- `RESAMPLE EVERY 10m FOR 2h` chạy lại mỗi 10 phút và xét cửa sổ nhìn lại 2 giờ, giúp cập nhật cửa sổ còn mở hoặc đến muộn trong phạm vi này. Kết quả của giờ hiện tại có thể còn **tạm thời** và thay đổi khi nhận thêm mẫu.
- CQ **không tự chạy ngược trên toàn bộ lịch sử**: các point cũ ngoài vùng nhìn lại không được backfill tự động. Khi cần đổi cấu hình CQ, thường phải xóa và tạo lại CQ (cẩn thận với lịch chạy).

**Kiểm tra:** Đừng chờ thấy điểm `cpu_hourly` ngay sau lệnh `CREATE CONTINUOUS QUERY`. CQ thực hiện theo lịch; hãy xem `SHOW CONTINUOUS QUERIES` và truy vấn measurement đích sau một lần chạy:

```sql
SELECT "avg_usage_user"
  FROM "hourly_180d"."cpu_hourly"
  WHERE time >= now() - 1d
  ORDER BY time DESC
  LIMIT 20
```

### 6.2. Backfill thủ công dữ liệu đã có

Khi dữ liệu thô đã tồn tại trong `raw_7d` nhưng mới tạo CQ, có thể chạy `SELECT ... INTO` trên **một khoảng thời gian giới hạn** để tạo dữ liệu tổng hợp ban đầu:

```sql
SELECT MEAN("usage_user") AS "avg_usage_user"
  INTO "hourly_180d"."cpu_hourly"
  FROM "raw_7d"."cpu"
  WHERE time >= now() - 2h AND time < now()
  GROUP BY time(1h), "host", "region"
```

Ở bài lab, đây là cách thấy kết quả tổng hợp **ngay** sau khi đã ghi điểm CPU, thay vì phụ thuộc lịch CQ. Dữ liệu đích thuộc RP `hourly_180d` nên chỉ đọc được khi chỉ rõ RP này (hoặc nếu chủ động chuyển mặc định). Với tập dữ liệu lớn, chia backfill thành các khoảng thời gian nhỏ; đảm bảo khoảng backfill còn nằm trong thời gian lưu của RP nguồn. Khi cùng series/timestamp được ghi lại bởi CQ, field kết quả mới có thể cập nhật field cũ.

### 6.3. Thu thập thực tế bằng Telegraf

Telegraf có plugin đầu ra **`outputs.influxdb`** dành cho InfluxDB v1.x. Một đoạn cấu hình `telegraf.conf` tối thiểu để thu thập CPU của máy cài agent (ví dụ trên bản Telegraf phù hợp) là:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "sensor_lab"
  retention_policy = "raw_7d"
```

Telegraf thu thập số liệu, thêm các tag như `host` và ghi vào measurement `cpu` của `raw_7d` theo cấu hình. Với InfluxDB có bật xác thực hoặc agent chạy trên máy khác, phải cấu hình URL, TLS và tài khoản có quyền ghi tương ứng. Đặt database và RP **rõ ràng** trong output giúp tránh nhầm lẫn khi người vận hành đổi RP mặc định. Đây là plugin v1.x; `outputs.influxdb_v2` thuộc giao diện v2.x, không hoán đổi nguyên xi.

**Cảnh báo:** InfluxQL/CQ tạo và truy vấn số liệu, **không phải một hệ thống gửi thông báo hoàn chỉnh**. Với InfluxDB 1.x, có thể dùng Kapacitor, Chronograf hoặc Grafana cùng cơ chế thông báo phù hợp để định kỳ kiểm tra kết quả truy vấn, ví dụ theo dõi `MEAN("usage_user")` trong 5 phút theo `host` và áp ngưỡng. Phải tách rõ *truy vấn đo lường* với *quy tắc, kênh cảnh báo và xử lý khi mất dữ liệu*.

## 7. Các lỗi dễ gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra hoặc sửa |
|---|---|---|
| `SELECT * FROM "cpu"` không thấy điểm vừa ghi | Ghi và đọc ở hai RP khác nhau; RP mặc định đã đổi | `SHOW RETENTION POLICIES`; đọc `FROM "raw_7d"."cpu"` hoặc `FROM "autogen"."cpu"` đúng nơi |
| HTTP `/write` báo lỗi hoặc không có dữ liệu | Sai `db`/`rp`, thiếu quyền ghi, sai line protocol | Kiểm tra HTTP status/body; xác nhận database/RP tồn tại; dùng một line đơn giản |
| Timestamp lệch nhiều năm | Truyền Unix giây nhưng server hiểu nanoseconds, hoặc đồng hồ máy sai | Với API v1 dùng `precision=s`/`ms` tương ứng; đồng bộ NTP |
| `WHERE "host" = "edge-01"` trả rỗng | Giá trị tag đặt nháy kép thay vì nháy đơn | Dùng `WHERE "host" = 'edge-01'` |
| `MEAN("host")` không hoạt động | `host` là tag chuỗi, không phải field số | Chọn `MEAN("usage_user")`, nhóm bằng `GROUP BY "host"` |
| `field type conflict` | Ghi hai kiểu dữ liệu vào cùng field trong cùng shard | Chuẩn hóa kiểu ở producer, ví dụ float nhất quán cho `temperature_c` |
| Đã hết `DURATION` nhưng còn thấy một số điểm | Enforcement định kỳ và xóa theo shard group | Kiểm tra `SHOW SHARDS` và cấu hình RP; không giả định TTL chính xác từng giây |
| CQ có tên nhưng measurement đích vẫn rỗng | Chưa tới lịch chạy, không có điểm nguồn trong cửa sổ hoặc đích/RP sai | `SHOW CONTINUOUS QUERIES`; truy vấn nguồn; thử backfill `SELECT ... INTO` |
| Điểm tổng hợp mất phân tách theo host | `INTO`/CQ không `GROUP BY` các tag cần bảo toàn | Dùng `GROUP BY time(...), "host"` hoặc `GROUP BY time(...), *` |
| Bộ nhớ và truy vấn schema tăng bất thường | Tag chứa nhiều giá trị duy nhất → cardinality cao | `SHOW SERIES CARDINALITY`; chuyển request ID/UUID khỏi tag |
| Không thấy dữ liệu từ lệnh `GROUP BY time()` | Khoảng `WHERE` không chứa điểm; dùng `fill(none)`, hoặc điểm có timestamp tương lai | Kiểm tra `SELECT *` với mốc UTC cụ thể, kiểm tra giới hạn thời gian |

Một checklist vận hành ngắn: kiểm tra mức sử dụng đĩa và dung lượng từng RP, tốc độ ingest, lỗi ghi/field-type, độ trễ của CQ, series cardinality, đồng hồ NTP, bản sao lưu và khả năng khôi phục. RP **không thay thế backup**. Khi cần điều tra dữ liệu lịch sử, phải cân nhắc rằng RP ngắn hạn đã xóa raw data thì CQ không thể tạo lại chi tiết đã mất.

## 8. Bài tập củng cố

### Bài tập 1 — Xác định nơi lưu dữ liệu

Database `sensor_lab` có RP `autogen` và `raw_7d`; `raw_7d` là mặc định. Bạn ghi `INSERT cpu,host=x usage_user=20.0` mà không nêu RP. Sau đó đổi RP mặc định về `autogen`. Hỏi điểm vừa ghi đã chuyển đi chưa? Muốn đọc lại điểm đó phải viết `FROM` thế nào?

**Đáp án:** Điểm vẫn ở `raw_7d`; dùng `FROM "raw_7d"."cpu"` (hoặc ba thành phần `"sensor_lab"."raw_7d"."cpu"`). Chỉ thao tác sau thời điểm đổi mặc định mới tự động chuyển đích ghi/đọc không chỉ RP.

### Bài tập 2 — Trung bình CPU theo máy trong 15 phút

Hãy viết InfluxQL lấy trung bình `usage_user` theo từng host, nhóm cửa sổ 5 phút, chỉ trên RP `raw_7d` trong 15 phút gần đây và bỏ cửa sổ không có mẫu.

**Gợi ý lời giải:**

```sql
SELECT MEAN("usage_user") AS "avg_user"
  FROM "raw_7d"."cpu"
  WHERE time >= now() - 15m
  GROUP BY time(5m), "host"
  fill(none)
```

### Bài tập 3 — Lưu số liệu thô 30 ngày

Viết lệnh tạo RP `raw_30d` trong `sensor_lab`, để nó **không** trở thành mặc định. Hãy dự đoán kết quả `SHOW RETENTION POLICIES` và lý do dữ liệu cũ không tự chảy vào RP mới.

**Gợi ý lời giải:**

```sql
CREATE RETENTION POLICY "raw_30d"
  ON "sensor_lab" DURATION 30d REPLICATION 1
```

RP `raw_30d` tồn tại với `default=false`; dữ liệu trong RP khác không tự di chuyển. Để đưa dữ liệu sang RP mới phải chọn cách chuyển có chủ đích như `SELECT ... INTO`, có chú ý giữ lại tag bằng `GROUP BY *` và chia khoảng thời gian.

### Bài tập 4 — Phát hiện yêu cầu thiết kế chưa hợp lý

Một nhóm đề xuất ghi `request_id` của mỗi HTTP request làm tag trên measurement `api_latency` và kỳ vọng giữ hàng tỷ request trong một RP. Điều gì đáng lo? Nếu muốn xem phân phối độ trễ theo endpoint, nên ưu tiên các trường nào làm tag/field?

**Gợi ý:** `request_id` gần như luôn duy nhất làm phình số series. Nên cân nhắc các tag có số giá trị kiểm soát được như `service`, `method`, `route_template` (ví dụ `/orders/:id`, không phải URL với ID thực); lưu `duration_ms`, `status_code` hoặc chi tiết yêu cầu làm field/ở kho log tùy truy vấn. Kiểm soát cả cardinality của `route_template`; không đặt đường dẫn tùy ý từ người dùng thành tag.

## 9. Ghi nhớ và tài liệu tham khảo

- Trong **InfluxDB 1.x**, `database` chứa nhiều `retention policy`; RP mặc định quyết định nơi các thao tác không chỉ RP sẽ ghi/đọc. `autogen` thường có thời gian lưu vô hạn, nhưng hãy kiểm tra cấu hình thật.
- `measurement` mô tả loại phép đo; `tag` phục vụ lọc/nhóm nhờ index; `field` chứa giá trị; `timestamp` quyết định trục thời gian và khả năng sống sót trước retention.
- **InfluxQL** phục vụ truy vấn dữ liệu dạng chuỗi thời gian và quản trị database/RP. Hãy dùng `WHERE time`, `GROUP BY time()` và `GROUP BY tag` phù hợp.
- **RP xóa dữ liệu cũ, CQ tạo dữ liệu tổng hợp**: đó là hai trách nhiệm khác nhau. Cần chỉ rõ RP nguồn/đích và cơ chế backfill khi thiết lập downsampling.

Nguồn chính thức để tra cứu chi tiết và kiểm tra thay đổi giữa các bản 1.x:

1. [InfluxDB 1 OSS — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — database, RP, measurement, tags, fields, point và series.
2. [InfluxDB 1 OSS — Manage your database](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `CREATE/ALTER RETENTION POLICY`, duration, replication và shard groups.
3. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) và [Write data](https://docs.influxdata.com/influxdb/v1/guides/write_data/) — cú pháp dữ liệu và HTTP `/write`.
4. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) và [Explore your schema](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SELECT`, `GROUP BY`, `fill` và `SHOW`.
5. [InfluxDB 1 OSS — Continuous queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/) và [Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/) — CQ, `INTO`, resampling và backfill.
6. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — phân biệt `outputs.influxdb` cho InfluxDB v1.x với các plugin output thế hệ sau.
