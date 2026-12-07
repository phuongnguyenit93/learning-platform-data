# Tạo và kiểm tra database, retention policy trong InfluxDB 1.x

> **Chương:** Quản trị tài nguyên  
> **Phiên bản áp dụng:** **InfluxDB 1.x OSS** với InfluxQL và API HTTP v1. Các lệnh về database và retention policy cũng có trong **InfluxDB Enterprise 1.x**, nhưng replication của Enterprise có ý nghĩa riêng. Bài học **không** dùng cú pháp bucket của InfluxDB 2.x hay database API của InfluxDB 3.x.
>
> **Bối cảnh:** Nguồn dữ liệu đến liên tục từ metrics máy chủ, cảm biến và sự kiện có timestamp; người vận hành cần biết dữ liệu nằm ở đâu, giữ được bao lâu, cách đặt chính sách lưu giữ mặc định và cách kiểm tra cấu hình/ghi/đọc trước khi cấp cho dashboard hoặc Telegraf.

## 1. Vì sao tạo database thôi chưa đủ?

Giả sử hệ thống thu thập nhiệt độ từ 500 cảm biến, mỗi cảm biến gửi một điểm mỗi 10 giây:

```text
500 cảm biến × (86.400 giây/ngày ÷ 10 giây) = 4.320.000 điểm/ngày
30 ngày = 129.600.000 điểm (nếu không thiếu/gửi lặp)
```

Dữ liệu thô 10 giây hữu ích để tìm lỗi cảm biến trong vài ngày gần đây. Nhưng nếu chỉ cần xu hướng hàng năm, đội vận hành có thể giữ **bản tổng hợp** theo 5 phút hoặc 1 giờ lâu hơn. Vấn đề là phải kiểm soát **vòng đời dữ liệu**: dữ liệu thô giữ 30 ngày, dữ liệu tổng hợp có thể giữ 1 năm, và không để dữ liệu cũ chất đống vô hạn.

Trong InfluxDB 1.x, **retention policy (RP)** quy định thời gian lưu dữ liệu thuộc RP đó. Mỗi database có thể chứa nhiều RP; mỗi RP chứa những measurement và các điểm đo thuộc phạm vi của nó.

```mermaid
flowchart TB
    DB["Database: factory_lab"] --> RP1["RP: raw_30d (mặc định)"]
    DB --> RP2["RP: hourly_365d"]
    DB --> RPA["RP: autogen (nếu được tạo sẵn)"]
    RP1 --> M1["Measurement: sensor"]
    RP1 --> M2["Measurement: cpu"]
    RP2 --> M3["Measurement: sensor_5m"]
    M1 --> P["Points: tags + fields + timestamp"]
```

**Các khái niệm cần phân biệt:**

| Thuật ngữ | Nghĩa trong InfluxDB 1.x | Ví dụ |
| --- | --- | --- |
| **Database** | Không gian tên logic của dữ liệu và các RP | `factory_lab` |
| **Retention policy** | Chế độ giữ và xóa dữ liệu theo thời gian, kèm cấu hình shard group | `raw_30d` |
| **Measurement** | Nhóm các quan sát cùng loại trong RP | `sensor`, `cpu` |
| **Point** | Measurement + tags + timestamp với một hay nhiều fields | Nhiệt độ của `device_id=s01` lúc T |
| **Default RP** | RP được sử dụng khi lệnh ghi/query không chỉ rõ RP | `raw_30d` |
| **Shard group** | Nhóm shard quản lý các điểm thuộc một khoảng thời gian trong RP | Một shard group kéo dài 1 ngày |

**Mục tiêu:** Sau bài này, bạn có thể tạo database và RP đúng cú pháp 1.x, kiểm tra cấu hình hiện hành, ghi/đọc một điểm có chỉ định RP, giải thích `autogen` và `DEFAULT`, đọc kết quả `SHOW SHARDS` và phát hiện những lỗi retention thường gặp.

---

## 2. Phạm vi và yêu cầu trước khi thực hành

Các ví dụ giả định:

- InfluxDB **1.x OSS** đang chạy trên máy thực hành ở `http://127.0.0.1:8086`.
- Có CLI `influx` **thuộc InfluxDB 1.x** (InfluxQL shell) hoặc công cụ gửi HTTP đến API v1.
- Có quyền thực hiện thao tác tạo/sửa database và RP. Nếu server bật xác thực, thường cần **admin user** đối với lệnh quản trị.
- Database thử nghiệm tên **`factory_lab`** chưa tồn tại. Chỉ chạy các lệnh thay đổi schema trên **môi trường lab/instance được phép**.

Các câu lệnh trong bài là **ví dụ cho người học chạy trên InfluxDB**, không phải thao tác đã thực thi trên một server thật. Nếu đang vận hành production, kiểm tra tên database và chính sách backup trước khi chạy.

### 2.1. Xác nhận đây thực sự là InfluxDB 1.x

Trên máy đã cài CLI, gọi:

```bash
influx -version
```

Lệnh này báo **phiên bản CLI**; nó không tự chứng minh server mà CLI kết nối cũng chạy cùng phiên bản. Mở shell:

```bash
influx -host localhost -port 8086 -precision rfc3339
```

Dòng chào kết nối thường hiển thị **server version** và **shell version**. Nếu cần kiểm tra qua HTTP:

```bash
curl -i 'http://127.0.0.1:8086/ping'
```

Khi endpoint có thể truy cập, phản hồi thành công thường là **HTTP 204**, header `X-Influxdb-Version` cho biết phiên bản server. Với máy chủ yêu cầu TLS, dùng URL `https://...` và xác thực/CA thích hợp.

**Phân biệt trước khi tiếp tục:**

| Thế hệ/sản phẩm | Đối tượng lưu giữ | Công cụ/quy trình |
| --- | --- | --- |
| **InfluxDB 1.x** | Database + retention policy | `CREATE DATABASE`, `CREATE RETENTION POLICY`, `SHOW RETENTION POLICIES` bằng **InfluxQL** |
| **InfluxDB 2.x OSS** | Organization + bucket (gắn retention) | `influx bucket create/list`, API v2 |
| **InfluxDB 3 Core/Enterprise** | Database/table với cơ chế retention theo edition | `influxdb3`, API v3; **không** có ngữ nghĩa RP TSM của 1.x |

Ở InfluxDB 1.x, sử dụng **InfluxQL**; mặc định CLI `influx` là shell 1.x. Không đem các lệnh `influx bucket ...` từ 2.x hoặc `influxdb3 create database ...` từ 3.x vào bài thực hành này.

---

## 3. Tạo database cơ bản và kiểm tra `autogen`

### 3.1. Tạo database bằng InfluxQL

Trong shell 1.x (dấu `>` dưới đây chỉ là prompt, không nhập vào câu lệnh):

```sql
CREATE DATABASE "factory_lab";
```

Sau đó:

```sql
SHOW DATABASES;
```

Kết quả dự kiến có tên `factory_lab`, bên cạnh các database khác nếu instance đã có. Lệnh `SHOW DATABASES` là lệnh **xem metadata**; tạo database thành công thường trả kết quả rỗng (không có một bảng dữ liệu).

**Kiểm tra ngay retention policy:**

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

Với cấu hình 1.x mặc định (`[meta].retention-autocreate = true`), khi `CREATE DATABASE` không đi kèm cấu hình RP, InfluxDB tự tạo một RP tên **`autogen`**:

| name | duration | shardGroupDuration | replicaN | default |
| --- | --- | --- | ---: | --- |
| `autogen` | `0s` (biểu diễn **INF**) | `168h0m0s` (7 ngày) | 1 | `true` |

`autogen` thường có **retention vô hạn**. Đừng đọc `duration=0s` trong bảng metadata thành “xóa ngay lập tức”: trong output này `0s` là cách hiển thị **không giới hạn thời gian giữ**.

**Ngoại lệ:** Có thể tắt tự tạo RP qua cấu hình `[meta] retention-autocreate=false`. Khi đó database có thể chưa có RP mặc định; cần tạo và gán RP trước khi ghi. Vì vậy **luôn dựa vào kết quả `SHOW RETENTION POLICIES`**, không đoán database mới chắc chắn có `autogen`.

### 3.2. Đường tắt: Tạo database với RP hữu hạn ngay từ đầu

Nếu muốn **database mới được cấu hình retention 30 ngày ngay khi tạo**, dùng cú pháp InfluxQL:

```sql
CREATE DATABASE "factory_one_step_lab"
WITH DURATION 30d REPLICATION 1 SHARD DURATION 1d NAME "raw_30d";
```

Xác minh:

```sql
SHOW RETENTION POLICIES ON "factory_one_step_lab";
```

Lệnh `WITH` định nghĩa RP **`raw_30d`** và đặt nó làm **DEFAULT** cho database mới. Đây là một lựa chọn **thay thế** phần tạo DB trước rồi thêm RP ở mục 4. Hai hướng dùng **hai tên database khác nhau** để tránh lỗi `database already exists`; không cần chạy cả hai để tạo cùng một lab.

**Lưu ý về tính lặp:** Nếu database đã tồn tại, `CREATE DATABASE` trên 1.x thường không báo lỗi và cũng không tự thay cấu hình RP như bạn mong muốn. Luôn `SHOW RETENTION POLICIES` sau lệnh để kiểm tra kết quả thật.

---

## 4. Tạo retention policy 30 ngày và đặt mặc định

Phần tiếp theo sử dụng database **`factory_lab`** được tạo ở mục 3.1.

### 4.1. Cú pháp `CREATE RETENTION POLICY`

```sql
CREATE RETENTION POLICY "<rp_name>"
ON "<database_name>"
DURATION <duration>
REPLICATION <n>
[SHARD DURATION <duration>]
[DEFAULT];
```

Các dấu ngoặc vuông `[...]` biểu diễn **phần tùy chọn trong cú pháp mô tả**; khi chạy thực tế không nhập chúng. Một số bản 1.x mới có thêm `PAST LIMIT` và `FUTURE LIMIT`, nhưng không dùng ở ví dụ cốt lõi vì khả năng hỗ trợ phụ thuộc phiên bản nhỏ.

| Tham số | Ý nghĩa | Quy tắc chính |
| --- | --- | --- |
| `DURATION` | Thời gian giữ dữ liệu thuộc RP | Có thể dùng `1h`, `7d`, `4w`, `INF`; nhỏ nhất **1 giờ** |
| `REPLICATION` | Hệ số sao chép trong cluster Enterprise | OSS đơn node **không có hiệu lực replication**, chọn `1` |
| `SHARD DURATION` | Khoảng thời gian của một shard group | Mặc định theo độ dài RP; tối thiểu hiệu lực thường là **1 giờ** |
| `DEFAULT` | Đặt RP làm đích ghi/đọc mặc định của database | Chỉ nên có **một RP mặc định** tại một thời điểm |

Một bản InfluxDB OSS 1.x không có chức năng clustering tự động chỉ vì khai báo `REPLICATION 2`; replication thực tế thuộc sản phẩm Enterprise cluster, cần số data nodes và cấu hình phù hợp. **Với OSS, dùng `REPLICATION 1`** trong bài.

### 4.2. Lệnh cụ thể cho dữ liệu cảm biến thô

```sql
CREATE RETENTION POLICY "raw_30d"
ON "factory_lab"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;
```

Ý nghĩa:

- Giữ dữ liệu RP `raw_30d` theo chính sách **30 ngày**.
- Mỗi shard group được thiết kế cho khoảng thời gian **1 ngày**.
- Dữ liệu ghi vào database `factory_lab` mà **không chỉ rõ `rp`** sẽ dùng `raw_30d`.
- RP `autogen` đã tồn tại **không tự bị xóa** và **không tự chuyển dữ liệu** sang `raw_30d`.

**Đọc lại trạng thái:**

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

Ví dụ output có dạng:

```text
name      duration    shardGroupDuration  replicaN  default
----      --------    ------------------  --------  -------
autogen   0s          168h0m0s           1         false
raw_30d   720h0m0s    24h0m0s            1         true
```

Đây là **ví dụ kết quả**, không phải output được thực thi trực tiếp. Một tháng 30 ngày tương đương 720 giờ; 1 ngày tương đương 24 giờ. Nếu RP mặc định không phải `raw_30d`, hãy kiểm tra có chạy đúng database và câu lệnh kết thúc thành công không.

### 4.3. Vì sao dùng RP hữu hạn mặc định?

Nếu để `autogen` là RP mặc định, Telegraf hoặc SDK chỉ khai báo database có thể vô tình ghi vào RP **vô hạn**. Với workload liên tục nhiều triệu điểm/ngày, điều này làm tăng dung lượng và thời gian vận hành.

Tuy nhiên, việc đặt RP mới làm mặc định **không sửa điểm đã lưu trong RP cũ**. Muốn chuyển lịch sử từ `autogen` sang `raw_30d`, cần kế hoạch truy xuất/ghi dữ liệu có kiểm soát; việc di chuyển như vậy không phải công việc của `ALTER ... DEFAULT`.

### 4.4. Tạo thêm RP cho dữ liệu tổng hợp

Ví dụ giữ số liệu thống kê 5 phút trong **365 ngày**:

```sql
CREATE RETENTION POLICY "summary_365d"
ON "factory_lab"
DURATION 365d
REPLICATION 1
SHARD DURATION 7d;
```

**Không có `DEFAULT`** để giữ `raw_30d` làm RP mặc định. Kiểm tra lại:

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

Trong một database giờ có ít nhất hai RP phục vụ hai độ phân giải:

| RP | Dữ liệu dự kiến | Retention | DEFAULT |
| --- | --- | --- | --- |
| `raw_30d` | Số đo thực mỗi 10 giây | 30 ngày | true |
| `summary_365d` | Trung bình, max, count mỗi 5 phút | 365 ngày | false |
| `autogen` (nếu có) | Chỉ dữ liệu đã ghi nhầm/cần quản lý riêng | INF | false |

**Quan trọng:** Tạo `summary_365d` **không tự tạo** dữ liệu tổng hợp. Cần dùng continuous query, tác vụ bên ngoài hoặc luồng tính toán rồi ghi rõ vào RP đích. Retention chỉ điều khiển **thời gian giữ**, không giảm mật độ dữ liệu.

---

## 5. Ghi một điểm và xác minh nó nằm đúng retention policy

### 5.1. Viết line protocol cho dữ liệu mới

Một điểm đo có measurement `sensor`, tags `device_id`/`site`, field nhiệt độ và phần trăm pin:

```text
sensor,device_id=s01,site=hcm temperature_c=27.5,battery_pct=80i
```

Lệnh này **không có timestamp**, nên server gán thời gian ghi. Đây là cách thuận tiện cho **bài lab hiện tại** vì query `now() - 1h` sẽ thấy dữ liệu ngay. Trong hệ thống sensor sản xuất, nên gửi timestamp của lúc quan sát để không làm sai thời điểm khi gateway offline rồi gửi bù.

**Ghi qua HTTP API v1, nêu rõ cả database và RP:**

```bash
curl --request POST \
  'http://127.0.0.1:8086/write?db=factory_lab&rp=raw_30d' \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=27.5,battery_pct=80i'
```

Ở InfluxDB 1.x, write endpoint là **`POST /write`**; `db` bắt buộc, `rp` tùy chọn. Một lần ghi thành công thường trả **HTTP 204 No Content**. Ví dụ lab giả định server chưa bật auth; nếu đã bật, thêm cơ chế xác thực đúng cấu hình, dùng TLS ở môi trường thật.

**Ghi cùng điểm vào RP khác sẽ có phạm vi lưu trữ khác**; không có chuyện InfluxDB tự copy point sang các RP khác:

```text
POST /write?db=factory_lab&rp=raw_30d     -> data ở RP raw_30d
POST /write?db=factory_lab&rp=autogen     -> data ở RP autogen
POST /write?db=factory_lab               -> data ở DEFAULT RP hiện hành
```

Đặt tên RP trong URL đặc biệt quan trọng khi nhiều collector có cấu hình khác nhau.

### 5.2. Truy vấn xác minh bằng InfluxQL

Trong `influx` shell:

```sql
USE "factory_lab";
```

Query đúng RP:

```sql
SELECT "temperature_c", "battery_pct"
FROM "raw_30d"."sensor"
WHERE "device_id" = 's01'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 10;
```

Bạn kỳ vọng thấy ít nhất một quan sát có `temperature_c = 27.5` và `battery_pct = 80` nếu đã ghi thành công, retention còn hiệu lực và không có tác vụ khác làm thay đổi dữ liệu. Có thể đặt `-precision rfc3339` trong lệnh khởi động shell để hiển thị timestamp dễ đọc.

**Một query không ghi rõ RP** sẽ tìm trong RP mặc định:

```sql
SELECT "temperature_c"
FROM "sensor"
WHERE time >= now() - 1h
LIMIT 10;
```

Nếu query này rỗng mà query `FROM "raw_30d"."sensor"` có dữ liệu, hãy kiểm tra RP mặc định trong `SHOW RETENTION POLICIES`. Ngược lại, nếu point được ghi trước khi đổi DEFAULT, dữ liệu có thể đang ở `autogen`:

```sql
SELECT "temperature_c"
FROM "autogen"."sensor"
WHERE time >= now() - 1h
LIMIT 10;
```

**Có thể ghi đủ định danh** khi không muốn phụ thuộc lệnh `USE`:

```sql
SELECT "temperature_c"
FROM "factory_lab"."raw_30d"."sensor"
WHERE time >= now() - 1h
LIMIT 10;
```

Đó là thứ tự **database.retention_policy.measurement** trong InfluxQL 1.x. Không đảo RP thành field hay tên bucket.

### 5.3. Ghi qua CLI 1.x thay vì curl

Sau khi đã `USE "factory_lab"`:

```text
> INSERT sensor,device_id=s02,site=hcm temperature_c=28.1,battery_pct=78i
> SELECT * FROM "raw_30d"."sensor" WHERE time >= now() - 1h LIMIT 10
```

`INSERT` ghi theo **RP mặc định** khi không chỉ rõ RP. Cú pháp ở đây là lệnh interactive của **shell 1.x**, không phải lệnh `influx write` của CLI 2.x. Các thao tác ghi từ HTTP/công cụ thu thập nên luôn xác định rõ database, RP và độ chính xác thời gian.

### 5.4. Kiểm tra qua HTTP query API

Nếu không cài CLI trên máy chạy script, dùng `GET /query` (đọc dữ liệu):

```bash
curl --get 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=factory_lab' \
  --data-urlencode 'q=SHOW RETENTION POLICIES ON "factory_lab"'
```

Truy vấn điểm:

```bash
curl --get 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=factory_lab' \
  --data-urlencode 'q=SELECT "temperature_c" FROM "raw_30d"."sensor" WHERE time >= now() - 1h LIMIT 5'
```

API trả JSON chứa `results` và thường có `series`/`columns`/`values` khi có dữ liệu. Với câu `CREATE`/`ALTER`, dùng **POST /query** có tham số `q` trong request, quyền admin hợp lệ và đọc kỹ JSON lỗi. Kiểm tra kết quả query trước khi dựa vào phản hồi HTTP 200.

---

## 6. Thay đổi retention policy bằng `ALTER` và đọc lại kết quả

Cấu hình retention có thể thay đổi do chi phí lưu trữ hoặc nhu cầu phân tích. Ví dụ chỉ cần **14 ngày** thay vì 30 ngày cho dữ liệu thô:

```sql
ALTER RETENTION POLICY "raw_30d"
ON "factory_lab"
DURATION 14d;
```

Sau đó:

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

Kỳ vọng RP `raw_30d` có `duration` tương đương **336 giờ**. Câu `ALTER` **không đổi tên RP**, **không chuyển dữ liệu giữa các RP** và **không tổng hợp dữ liệu**.

**Đây là thay đổi có hệ quả dữ liệu:** hạ retention từ 30d xuống 14d sẽ khiến các shard group cũ có thể bị xóa khi quá hạn. Trước khi chạy trên production, xác nhận chính sách lưu trữ, kiểm tra backup và dashboard cần lịch sử bao lâu. Nếu dữ liệu đã bị retention loại bỏ thì tăng `DURATION` trở lại không khôi phục được dữ liệu đó.

### 6.1. Đổi RP mặc định riêng

Có thể đặt một RP có sẵn làm mặc định:

```sql
ALTER RETENTION POLICY "raw_30d"
ON "factory_lab"
DEFAULT;
```

Nên kiểm tra ngay cột `default`. Thay DEFAULT ảnh hưởng **ghi/query tương lai mà không chỉ định RP**, không tự tái phân bổ các point cũ.

### 6.2. Chỉnh `SHARD DURATION` khi thật sự cần

Ví dụ:

```sql
ALTER RETENTION POLICY "raw_30d"
ON "factory_lab"
SHARD DURATION 1d;
```

Thông số này quyết định độ dài thời gian của shard group **được tạo theo cấu hình mới**; nó không phải lệnh chia nhỏ/tái tổ chức ngay tất cả shard group đã tồn tại. Không nên thay `SHARD DURATION` liên tục để thử nghiệm trong production: cần xem số shard, mẫu query, chi phí metadata và hiệu quả retention.

### 6.3. Lệnh xóa chỉ dùng khi đã có phê duyệt và backup

Tài liệu 1.x có:

```sql
-- CHỈ MINH HỌA CÚ PHÁP; KHÔNG CHẠY TRÊN DỮ LIỆU CẦN GIỮ
DROP RETENTION POLICY "raw_30d" ON "factory_lab";
DROP DATABASE "factory_lab";
```

`DROP RETENTION POLICY` xóa dữ liệu và measurements nằm trong RP đó. `DROP DATABASE` xóa database cùng RP, measurements, series và dữ liệu liên quan. **Cả hai đều mang tính phá hủy**; trong bài học chỉ cần hiểu cú pháp và rủi ro, **không chạy** sau khi đã tạo dữ liệu demo để tránh xóa nhầm.

Đừng nhầm `ALTER ... DEFAULT` là xóa RP cũ: RP cũ vẫn tồn tại cho tới khi nó được quản trị/xóa riêng.

---

## 7. Retention được thực thi theo shard group, không xóa ngay từng point

Một hiểu nhầm thường gặp: “DURATION 30d nghĩa là đúng khoảnh khắc điểm tròn 30 ngày tuổi, InfluxDB xóa ngay điểm đó.” InfluxDB 1.x TSM vận hành **retention ở cấp shard group**.

### 7.1. Shard group là gì?

Mỗi retention policy chứa các **shard groups**. Mỗi shard group bao phủ một khoảng thời gian liên tục; các point có timestamp trong khoảng đó nằm trong shard liên quan. Khi kiểm tra hết hạn, InfluxDB có thể loại bỏ **cả shard group** nếu khoảng thời gian của nó đã hết hạn theo RP.

```mermaid
flowchart LR
  A["RP: 30 ngày"] --> B["SG1: Ngày 01"]
  A --> C["SG2: Ngày 02"]
  A --> D["SG3: Ngày 03"]
  B --> E["Xóa cả shard group khi đủ điều kiện"]
  C --> F["Giữ cho tới khi hết cả khoảng"]
  D --> F
```

Bởi vậy một point có thể tồn tại **lâu hơn mốc DURATION danh nghĩa** một khoảng liên quan đến ranh giới shard group. Đây là lý do không nên kỳ vọng `SELECT ...` và số byte ổ đĩa thay đổi ngay sau khi sửa retention.

### 7.2. Mặc định shard group duration theo RP

Nếu không chỉ định `SHARD DURATION` khi tạo RP, InfluxDB 1.x chọn theo `DURATION`:

| Retention `DURATION` | Shard group duration mặc định |
| --- | --- |
| Nhỏ hơn **2 ngày** | **1 giờ** |
| Từ **2 ngày** đến **6 tháng** | **1 ngày** |
| Lớn hơn **6 tháng**, gồm RP vô hạn | **7 ngày** |

Ví dụ: `raw_30d` mặc định có shard group 1 ngày ngay cả khi không ghi `SHARD DURATION 1d`. `summary_365d` mặc định là 7 ngày. Bảng này là **quy tắc mặc định của InfluxDB 1.x**, không phải kết quả benchmark tối ưu cho mọi workload.

### 7.3. Retention enforcement không chạy từng mili-giây

Theo cấu hình OSS 1.x thông dụng:

```toml
[retention]
  enabled = true
  check-interval = "30m"
```

Dịch vụ kiểm tra retention theo chu kỳ (mặc định thường **30 phút**). Nếu `enabled=false` hoặc scheduler chưa đến chu kỳ tiếp theo, dữ liệu cũ có thể vẫn xuất hiện. Ngoài ra shard group chỉ bị loại khi **toàn bộ khoảng shard** đã hết hạn, nên không được cam kết “xóa đúng giây”.

Trường hợp doanh nghiệp cần xóa dữ liệu theo một deadline pháp lý hoặc SLA rất chặt, phải đo độ trễ thực tế, cấu hình phù hợp và bổ sung quy trình quản trị được kiểm soát. RP là **cơ chế lưu giữ tự động của TSDB**, không tự thay thế toàn bộ chính sách quản lý dữ liệu.

### 7.4. Xem shard group thực tế

Trong shell 1.x:

```sql
SHOW SHARDS;
```

Kết quả thường chứa các cột như `id`, `database`, `retention_policy`, `shard_group`, `start_time`, `end_time`, `expiry_time` và `owners` (cột có thể khác theo phiên bản). Xem các dòng thuộc `database=factory_lab`, `retention_policy=raw_30d` để hiểu shard nào đang chứa dữ liệu theo khoảng thời gian nào.

**Chú ý:** Sau khi chỉ tạo database/RP nhưng **chưa ghi điểm**, có thể chưa xuất hiện shard nào cho RP đó. `SHOW RETENTION POLICIES` kiểm tra **cấu hình RP**; `SHOW SHARDS` kiểm tra **shard groups đã được tạo**. Hai lệnh trả lời hai câu hỏi khác nhau.

### 7.5. Cân đối shard group duration

| Shard group ngắn | Shard group dài |
| --- | --- |
| Có thể giải phóng dữ liệu cũ ở độ hạt thời gian nhỏ hơn | Giảm số shard groups cần quản lý |
| Tăng số lượng shard groups/metadata nếu quá nhỏ | Ít linh hoạt hơn khi xóa theo retention |
| Hữu ích cho dữ liệu thời gian ngắn hoặc truy vấn metadata ngắn | Hữu ích cho dataset dài hạn và nhiều điểm |
| Có thể tăng overhead khi query qua nhiều shard | Có thể tăng lượng dữ liệu phải giữ sau ranh giới retention |

**Không chọn shard duration chỉ dựa trên thời gian giữ.** Xét khối lượng ghi, số series, kích thước shard, truy vấn phổ biến, backup và tốc độ hết hạn. Mặc định 1.x thường đủ tốt cho lab; việc tối ưu riêng cần đo đạc trên hệ thống cụ thể.

---

## 8. Cơ chế lưu lâu dữ liệu tổng hợp

### 8.1. Retention không tự downsample

Giả sử:

```text
Nguồn sensor mỗi 10s
    -> "raw_30d"."sensor"     : giữ chi tiết 30 ngày
    -> tổng hợp 5 phút
    -> "summary_365d"."sensor_5m": giữ thống kê 365 ngày
```

Tạo RP `summary_365d` **không làm tự xuất hiện** measurement `sensor_5m`. Cần một tác vụ chủ động đọc, gộp và ghi.

Ví dụ **truy vấn tổng hợp** (chỉ đọc và hiển thị kết quả):

```sql
SELECT
  MEAN("temperature_c") AS "mean_temperature_c",
  MAX("temperature_c") AS "max_temperature_c",
  COUNT("temperature_c") AS "samples"
FROM "raw_30d"."sensor"
WHERE time >= now() - 1h
GROUP BY time(5m), "device_id", "site";
```

Khi query không có điểm nào trong một cửa sổ, InfluxQL có thể trả dòng có giá trị null tùy cú pháp và truy vấn; đừng coi null bằng 0.

### 8.2. Minh họa `SELECT INTO` cho dữ liệu tổng hợp

Trong database `factory_lab`, có thể viết một lệnh chuyển kết quả của khoảng thời gian đã chọn sang measurement trong RP khác:

```sql
SELECT
  MEAN("temperature_c") AS "mean_temperature_c",
  MAX("temperature_c") AS "max_temperature_c"
INTO "summary_365d"."sensor_5m"
FROM "raw_30d"."sensor"
WHERE time >= now() - 1h
GROUP BY time(5m), "device_id", "site";
```

Đây là lệnh **ghi dữ liệu** (khác câu `SELECT` ở mục 8.1); chỉ chạy khi muốn tạo dữ liệu tổng hợp thật. Sau đó kiểm tra:

```sql
SELECT *
FROM "summary_365d"."sensor_5m"
WHERE time >= now() - 1h
LIMIT 20;
```

Tác vụ này chỉ tổng hợp **khoảng 1 giờ** trong ví dụ; nó **không tạo lịch chạy tự động**. Để chạy lặp, InfluxDB 1.x hỗ trợ **continuous queries** hoặc công cụ bên ngoài. Cần cấu hình/giám sát riêng, vì dữ liệu gửi muộn, chạy lại cùng cửa sổ và tag grouping có thể ảnh hưởng độ chính xác của kết quả.

### 8.3. Vì sao không giữ chỉ mỗi trung bình?

Với cảm biến nhiệt độ, giá trị trung bình 5 phút có thể che giấu một đỉnh quá nhiệt kéo dài 20 giây. Hãy cân nhắc lưu **mean + max + min + count** theo cửa sổ tùy nghiệp vụ. Với metrics counter, phép tổng hợp có thể cần `SUM`/`DIFFERENCE` hoặc rate phù hợp thay vì mean trực tiếp.

Không có chính sách RP nào thay thế việc quyết định **độ phân giải** và **thống kê** để phục vụ dashboard và cảnh báo.

---

## 9. Quyền truy cập và vận hành an toàn

### 9.1. Quyền thực hiện các lệnh quản trị

Khi bật authentication trên InfluxDB 1.x, **admin user** có quyền đối với các thao tác như `CREATE DATABASE`, `ALTER/DROP RETENTION POLICY` và các lệnh quản trị quan trọng. Tài khoản collector thường chỉ nên có quyền **WRITE** vào database cần thiết; tài khoản dashboard chỉ nên có quyền **READ**.

Cách tổ chức này giúp tránh việc cấu hình Telegraf hoặc ứng dụng vô tình được cấp quyền xóa/sửa database. Các quyền và hình thức xác thực khác nhau giữa OSS và Enterprise; tham chiếu hướng dẫn auth đúng phiên bản.

### 9.2. Gọi API quản trị qua HTTP

Ví dụ mô tả cú pháp **POST /query** với biểu mẫu URL-encoded cho database thử nghiệm:

```bash
curl --request POST \
  'http://127.0.0.1:8086/query' \
  --data-urlencode 'q=CREATE DATABASE "factory_api_lab"'
```

Xác minh lại bằng GET:

```bash
curl --get 'http://127.0.0.1:8086/query' \
  --data-urlencode 'q=SHOW DATABASES'
```

Đây là endpoint **InfluxDB 1.x `/query`**. Khi bật auth, cần cung cấp credentials hợp lệ; trong production dùng HTTPS, không ghi mật khẩu vào URL, shell history hoặc file source công khai. HTTP status 200 chưa đủ kết luận thành công của mọi câu truy vấn; xem trường `error` trong JSON `results` nếu có.

### 9.3. Backup không thay thế retention, retention không thay backup

- RP loại dữ liệu cũ theo thời gian; nó **không đảm bảo** dữ liệu cần phục hồi đã được sao lưu.
- Backup lưu dữ liệu ở thời điểm nhất định và có vòng đời riêng; một bản backup cũ có thể chứa dữ liệu mà RP hiện tại đã xóa. Chính sách backup phải tuân theo quy định lưu trữ/quyền riêng tư của tổ chức.
- Trước khi giảm `DURATION`, xóa RP/DB hoặc điều chỉnh shard duration lớn, xác minh có backup **phục hồi được**, người phụ trách và quy trình kiểm thử restore.
- Không nên lấy bản sao filesystem đang chạy tùy tiện thay cho quy trình backup hỗ trợ của bản 1.x.

### 9.4. Theo dõi chỉ số vận hành sau khi thiết lập RP

| Tín hiệu | Điều cần kiểm tra |
| --- | --- |
| Dung lượng ổ đĩa tăng liên tục | Collector có ghi nhầm vào `autogen` vô hạn không; số points, tags, retention thực tế |
| Dữ liệu biến mất quá sớm | `DURATION` đúng chưa; timestamp của điểm; DB/RP và timezone |
| Dữ liệu cũ vẫn còn sau khi giảm retention | Chu kỳ enforcement và ranh giới shard group; có ghi vào RP khác không |
| Lệnh ghi 204 nhưng query không thấy | Query sai DB/RP, time range, precision hoặc RP mặc định |
| Nhiều shard groups nhỏ | `SHARD DURATION` quá ngắn, ingestion/query pattern, cấu hình RP |
| Bộ nhớ tăng/slow query | Cardinality tag cao, query không có time range hoặc truy vấn quá nhiều series |
| Telegraf bị lỗi ghi | URL `/write`, `db`, `rp`, auth, line protocol, field type và log |
| Truy vấn tổng hợp rỗng | Measurement gốc chưa có dữ liệu, time range không trùng, `SELECT INTO` chưa chạy |

---

## 10. Bộ lỗi thường gặp và cách điều tra có thứ tự

### 10.1. `SHOW RETENTION POLICIES` có `autogen` và `raw_30d` nhưng query trống

**Khả năng:** Ghi vào `raw_30d` nhưng query mặc định đang đọc `autogen`, hoặc ngược lại. Hãy gọi:

```sql
SHOW RETENTION POLICIES ON "factory_lab";

SELECT * FROM "raw_30d"."sensor"
WHERE time >= now() - 1h LIMIT 5;

SELECT * FROM "autogen"."sensor"
WHERE time >= now() - 1h LIMIT 5;
```

Sau đó kiểm tra cấu hình collector dùng `rp` nào. Việc **đổi DEFAULT** có thể khiến điểm sau cutover nằm ở RP mới, còn điểm cũ vẫn ở RP trước.

### 10.2. Dữ liệu quá cũ vẫn có thể thấy

**Khả năng:** Retention enforcement chưa chạy, shard group chưa đủ điều kiện xóa, RP vô hạn vẫn chứa điểm, hoặc RP có `DURATION` dài hơn bạn tưởng. Kiểm tra:

```sql
SHOW RETENTION POLICIES ON "factory_lab";
SHOW SHARDS;
```

Đọc cột `end_time`/`expiry_time` và chính sách `[retention]` của instance. Không xóa shard thủ công như phản ứng đầu tiên với lệch retention; điều đó có thể làm mất cả một khoảng dữ liệu.

### 10.3. Database đã tồn tại nhưng cấu hình không đổi

`CREATE DATABASE "factory_lab" WITH DURATION ...` khi database đã có **không** phải phép sửa RP. Nếu database đã tồn tại, dùng `SHOW RETENTION POLICIES` rồi **CREATE/ALTER RETENTION POLICY** phù hợp. Không lặp `CREATE DATABASE` nhiều lần và suy rằng retention đã được cập nhật.

### 10.4. Lỗi `database not found` hoặc `retention policy not found`

Kiểm tra **tên chính xác**, dấu nháy, instance/host và RP có tồn tại trong database đó không. InfluxQL tên có phân biệt chữ hoa/chữ thường khi đặt trong nháy theo quy ước bạn ghi. Trong HTTP write, `db=...` là database; `rp=...` là RP **cùng database**. Không dùng `bucket` (InfluxDB 2.x) làm tham số cho endpoint v1.

### 10.5. Ghi thành công nhưng query theo `now()` rỗng

Dữ liệu gửi bằng timestamp lịch sử hoặc precision sai. API v1 có `precision=s` khi gửi Unix seconds, `precision=ms` khi gửi milliseconds, `precision=u` khi gửi microseconds và `precision=n` khi gửi nanoseconds (mặc định). Nếu gửi `1704067200` (giây, 2024-01-01T00:00:00Z) nhưng server hiểu nanoseconds, điểm rơi gần năm 1970, nằm ngoài query gần đây/retention. **Time range phải khớp timestamp nguồn**.

### 10.6. `REPLICATION 2` trên một node không có bản sao thứ hai

InfluxDB **OSS 1.x** chỉ có một data node, replication factor không mang ý nghĩa tạo cluster. Với **Enterprise 1.x**, replication factor có ý nghĩa theo số data nodes và topology; phải tra riêng hướng dẫn Enterprise. Không dùng chỉ số `replicaN` trên OSS để kết luận đang có hai bản sao lưu dự phòng.

### 10.7. Đã tạo `summary_365d` nhưng không có dữ liệu

RP là **nơi lưu** và chính sách thời hạn, không phải bộ máy tổng hợp. Phải có `SELECT INTO`/continuous query/pipeline phù hợp tạo measurement tổng hợp. Đồng thời, những lần ghi vào RP `raw_30d` không tự đi qua `summary_365d`.

---

## 11. Bài thực hành hoàn chỉnh: Tạo → ghi → đọc → kiểm tra

Thực hiện tuần tự trên **một InfluxDB 1.x OSS lab mới**, với database `factory_lab` chưa tồn tại:

### Bước 1 — Kiểm tra kết nối

```bash
influx -host localhost -port 8086 -precision rfc3339
```

Đối chiếu server version trong banner, xác minh không nối nhầm vào server 2.x/3.x.

### Bước 2 — Tạo database và kiểm tra RP mặc định

```sql
CREATE DATABASE "factory_lab";
SHOW DATABASES;
SHOW RETENTION POLICIES ON "factory_lab";
```

Kỳ vọng có `factory_lab`; với cấu hình `retention-autocreate` mặc định, RP `autogen` tồn tại và đang `default=true`.

### Bước 3 — Tạo RP dữ liệu thô 30 ngày, đặt DEFAULT

```sql
CREATE RETENTION POLICY "raw_30d"
ON "factory_lab"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;

SHOW RETENTION POLICIES ON "factory_lab";
```

**Tiêu chí PASS:** `raw_30d` có duration ~720h, shard duration ~24h, `replicaN=1` và `default=true`; `autogen` (nếu có) có `default=false`.

### Bước 4 — Tạo RP dữ liệu tổng hợp

```sql
CREATE RETENTION POLICY "summary_365d"
ON "factory_lab"
DURATION 365d
REPLICATION 1
SHARD DURATION 7d;

SHOW RETENTION POLICIES ON "factory_lab";
```

**Tiêu chí PASS:** `summary_365d` có duration 365 ngày, `default=false`, và `raw_30d` vẫn là default.

### Bước 5 — Ghi điểm thử hiện tại

Chạy từ terminal bash/zsh bên ngoài shell InfluxQL:

```bash
curl --request POST \
  'http://127.0.0.1:8086/write?db=factory_lab&rp=raw_30d' \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=27.5,battery_pct=80i'
```

**Tiêu chí PASS:** Server trả HTTP 204 (có thể kiểm tra bằng `curl -i`). Nếu trả lỗi, kiểm tra body, quyền ghi, kiểu field và tên RP.

### Bước 6 — Đọc point và xem shard groups

Quay lại InfluxQL shell:

```sql
USE "factory_lab";

SELECT *
FROM "raw_30d"."sensor"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 10;

SHOW SHARDS;
```

**Tiêu chí PASS:** Có point `s01` ở RP `raw_30d` với nhiệt độ 27.5, pin 80; `SHOW SHARDS` có shard group tương ứng với khoảng chứa timestamp của point. Lưu ý một query đọc toàn bộ dữ liệu nếu bỏ time range có thể rất tốn tài nguyên.

### Bước 7 — Kiểm tra RP mặc định

```sql
SELECT *
FROM "sensor"
WHERE time >= now() - 1h
LIMIT 10;

SHOW RETENTION POLICIES ON "factory_lab";
```

Nếu RP DEFAULT là `raw_30d`, query `FROM "sensor"` đọc được các points vừa ghi. Nếu không, sửa cấu hình bằng `ALTER ... DEFAULT` hoặc chỉ rõ RP trong mọi collector/query theo chính sách của nhóm.

### Bước 8 — Ghi lại biên bản kiểm tra

| Check | Mong đợi | PASS/FAIL (người học tự điền) |
| --- | --- | --- |
| Server version | InfluxDB 1.x | |
| `SHOW DATABASES` | Có `factory_lab` | |
| `raw_30d` | 30 ngày, shard 1 ngày, DEFAULT | |
| `summary_365d` | 365 ngày, không phải DEFAULT | |
| HTTP write | 204 No Content | |
| InfluxQL query | Có point `s01` mới | |
| `SHOW SHARDS` | Có shard tương ứng sau ghi | |
| Retention semantics | Hiểu xóa theo shard group/chu kỳ | |

**Không cần dùng `DROP` để kết thúc bài thực hành.** Nếu cần thu hồi lab, người quản trị quyết định sau khi xác nhận dữ liệu trong database thử nghiệm không còn giá trị, đã có phê duyệt xóa và backup cần thiết.

---

## 12. Câu hỏi kiểm tra hiểu sâu

**Câu 1.** Tạo `CREATE DATABASE "metrics"` mà không dùng `WITH`, RP nào thường xuất hiện?  
**Đáp án:** RP `autogen` mặc định với **retention vô hạn**, nếu `retention-autocreate=true`. Phải xác minh bằng `SHOW RETENTION POLICIES` vì cấu hình có thể tắt tự tạo.

**Câu 2.** `CREATE RETENTION POLICY "short_7d" ON "metrics" DURATION 7d REPLICATION 1` có đổi mặc định không?  
**Đáp án:** **Không**, vì thiếu `DEFAULT`. Cần khai báo `DEFAULT` lúc tạo hoặc `ALTER RETENTION POLICY "short_7d" ON "metrics" DEFAULT`.

**Câu 3.** Đặt `raw_30d` làm DEFAULT có chuyển dữ liệu từ `autogen` sang đó không?  
**Đáp án:** **Không**. Chỉ thay RP mà các câu ghi/query **không chỉ rõ RP** sẽ sử dụng từ đó.

**Câu 4.** `DURATION 30d` và `SHARD DURATION 1d` có nghĩa dữ liệu đúng 30 ngày sẽ bị xóa ngay ở thời điểm tròn 30 ngày?  
**Đáp án:** **Không**. Retention được thực thi theo chu kỳ và loại **cả shard group** khi đủ điều kiện; có thể giữ lâu hơn ngưỡng danh nghĩa một khoảng liên quan đến ranh giới shard.

**Câu 5.** Lệnh `SHOW SHARDS` không có dòng nào cho database vừa tạo có phải lỗi?  
**Đáp án:** Chưa chắc. Tạo database/RP chỉ tạo metadata; shard group có thể chưa được tạo nếu chưa có điểm ghi.

**Câu 6.** Có `summary_365d` thì liệu InfluxDB tự nén mỗi 10 giây thành một trung bình 5 phút?  
**Đáp án:** **Không**. Cần tác vụ tổng hợp và ghi vào RP đó, ví dụ `SELECT INTO` hoặc continuous query được thiết kế riêng.

**Câu 7.** Vì sao không dùng `REPLICATION 2` để có HA trên InfluxDB OSS 1.x?  
**Đáp án:** OSS 1.x không có multi-data-node replication; `REPLICATION` không tạo thêm node hay bản sao. HA/redundancy thực tế phải thiết kế bằng giải pháp tương ứng, chẳng hạn Enterprise cluster hoặc chiến lược backup/phục hồi phù hợp.

**Câu 8.** Một query `SELECT * FROM "sensor" WHERE time >= now() - 1h` trả rỗng dù đã ghi thành công qua `?rp=summary_365d`. Nguyên nhân?  
**Đáp án:** Query không chỉ rõ RP sẽ dùng RP **DEFAULT**, có thể là `raw_30d`. Hãy query `FROM "summary_365d"."sensor"` hoặc sửa query/API theo đúng đích, không sửa dữ liệu gốc tùy tiện.

---

## 13. Checklist dùng cho vận hành thật

- [ ] Đã xác nhận **server InfluxDB 1.x OSS hay Enterprise**, không dùng nhầm API/CLI bản 2/3?
- [ ] Đã có quyền admin thích hợp để `CREATE/ALTER`, và token/tài khoản ghi có quyền tối thiểu?
- [ ] Database đặt tên có ý nghĩa, không đụng database production khi thực hành?
- [ ] `SHOW DATABASES` cho thấy database đúng host/instance?
- [ ] `SHOW RETENTION POLICIES` xác nhận tên RP, `duration`, `shardGroupDuration`, `replicaN`, `default`?
- [ ] RP mặc định có retention hữu hạn theo yêu cầu, không vô tình dùng `autogen` INF?
- [ ] Collector/Telegraf có cấu hình đúng `database` và `retention_policy` hoặc HTTP `db/rp`?
- [ ] Ghi một point và đọc lại qua InfluxQL đã PASS, timestamp và precision chính xác?
- [ ] Đã xem `SHOW SHARDS` để hiểu shard thực tế?
- [ ] Hiểu retention xóa theo **shard group** và kiểm tra chu kỳ, không chờ xóa từng point ngay?
- [ ] Nếu giữ dữ liệu tổng hợp lâu hơn, đã thiết kế **job tổng hợp** (RP riêng không tự có dữ liệu)?
- [ ] Trước khi giảm retention hoặc xóa RP/DB, đã đánh giá nhu cầu lịch sử và backup/restore?

**Ghi nhớ:** Trong InfluxDB 1.x, database là phạm vi logic, **retention policy** điều khiển thời gian giữ và tổ chức shard, còn measurement chứa các time series được ghi thực tế. Tạo được RP chỉ là bước đầu; kiểm tra `SHOW RETENTION POLICIES`, ghi/đọc đúng RP và hiểu cơ chế xóa theo shard group mới làm cấu hình đủ tin cậy cho metrics, sensor và event workloads.

## Tài liệu tham khảo chính thức

Các nguồn sau nói về **InfluxDB 1.x**, được dùng để xác nhận cú pháp và ngữ nghĩa. Hãy tra đúng phiên bản nhỏ và mô hình OSS/Enterprise của server trước khi áp dụng lên hệ thống thật.

1. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `CREATE DATABASE`, `CREATE/ALTER/DROP RETENTION POLICY` và tác động của `DEFAULT`.
2. [InfluxDB 1 OSS — Explore your schema using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SHOW DATABASES`, `SHOW RETENTION POLICIES` và `SHOW SHARDS`.
3. [InfluxDB 1 OSS — Schema and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/) — mô hình series/shard group và lựa chọn shard duration.
4. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — cơ chế giữ/xóa shards và hiệu ứng khi sửa retention.
5. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — `retention-autocreate`, `retention.enabled`, `check-interval`.
6. [InfluxDB 1 OSS — Using the influx CLI](https://docs.influxdata.com/influxdb/v1/tools/shell/) — `-execute`, `USE`, `INSERT`, `-precision`.
7. [InfluxDB 1 OSS — HTTP write endpoint](https://docs.influxdata.com/influxdb/v1/api/write/) — `POST /write`, `db`, `rp`, `precision`.
8. [InfluxDB 1 OSS — Query data with InfluxQL via HTTP](https://docs.influxdata.com/influxdb/v1/guides/querying_data/) — `GET/POST /query`.
9. [InfluxDB 1 OSS — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/query_language/authentication_and_authorization/) — quyền admin và quyền đọc/ghi.
10. [InfluxDB 1 Enterprise — Manage database using InfluxQL](https://docs.influxdata.com/enterprise_influxdb/v1/query_language/manage-database/) — khác biệt replication giữa OSS và Enterprise.
