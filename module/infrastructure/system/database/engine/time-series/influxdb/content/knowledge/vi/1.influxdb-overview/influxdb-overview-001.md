# InfluxDB là gì và bài toán lưu trữ dữ liệu theo thời gian

> **Phạm vi bài học:** Tổng quan InfluxDB trong nhóm *database engine / time-series*. Bài học giải thích vì sao cần cơ sở dữ liệu chuỗi thời gian, cách biểu diễn dữ liệu bằng measurement/table, tags, fields và timestamp, cách lựa chọn giữa InfluxDB 1.x, 2.x, 3.x, cùng một bài thực hành nhỏ về ghi, truy vấn và thu thập metrics. Các bước cấu hình có ghi rõ phiên bản để tránh dùng nhầm cú pháp.
>
> **Mục tiêu:** Sau bài này, bạn có thể (1) xác định dữ liệu nào phù hợp với InfluxDB; (2) đọc và thiết kế một dòng line protocol; (3) lý giải các truy vấn theo khoảng thời gian và phép gộp cửa sổ; (4) phân biệt InfluxQL, Flux, SQL theo phiên bản; (5) phác thảo một pipeline Telegraf → InfluxDB → dashboard/cảnh báo có chính sách lưu giữ dữ liệu.

## 1. Tình huống: Dữ liệu đến liên tục và câu hỏi luôn có yếu tố thời gian

Giả sử một nhà máy có **1.000 cảm biến**, mỗi cảm biến gửi nhiệt độ và độ ẩm mỗi **10 giây**. Trong một ngày:

```text
1.000 cảm biến × (86.400 giây / 10 giây) = 8.640.000 điểm đo/ngày
30 ngày ≈ 259.200.000 điểm đo (chưa tính dữ liệu khác)
```

Người vận hành không chỉ muốn biết nhiệt độ *hiện tại*. Họ còn hỏi:

- Trong **15 phút gần nhất**, nhiệt độ trung bình của từng khu vực là bao nhiêu?
- Cảm biến nào liên tục vượt **30°C trong 5 phút**, thay vì chỉ có một lần tăng vọt?
- Tuần này có bao nhiêu lần mất dữ liệu, và lúc nào hệ thống bắt đầu bất thường?
- Sau 30 ngày, có cần giữ từng điểm 10 giây, hay chỉ cần trung bình/phần trăm vị mỗi giờ?

Một hệ thống giám sát máy chủ cũng gặp bài toán tương tự với CPU, bộ nhớ, latency, số request/giây, số lỗi/phút; ứng dụng IoT thì có nhiệt độ, áp suất, điện năng, GPS; một hệ thống sự kiện có thể cần đếm sự kiện theo khoảng thời gian. Điểm chung là **dữ liệu có timestamp và phần lớn câu hỏi đều giới hạn bởi khoảng thời gian**.

**Time-series database (TSDB)** là cơ sở dữ liệu được thiết kế cho các chuỗi quan sát mang dấu thời gian, thường được thêm liên tục và đọc bằng các phép như lọc khoảng thời gian, lấy điểm gần nhất, thống kê theo nhóm, gộp theo cửa sổ thời gian (*windowing/downsampling*). InfluxDB là một hệ TSDB tập trung vào mô hình và truy vấn loại dữ liệu này.

TSDB không tự động phù hợp với mọi dữ liệu. Với hồ sơ khách hàng, giao dịch cần ràng buộc nhiều bảng và cập nhật nhiều bản ghi liên quan theo giao dịch ACID, cơ sở dữ liệu quan hệ thường là lựa chọn tự nhiên hơn. Với log văn bản dài cần tìm kiếm toàn văn, công cụ chuyên xử lý log có thể tốt hơn. InfluxDB hữu ích khi **thời điểm quan sát và phân tích thay đổi theo thời gian là trung tâm của bài toán**.

### 1.1. Dấu hiệu nên cân nhắc InfluxDB

| Đặc trưng workload | Ví dụ | Lợi ích kỳ vọng |
| --- | --- | --- |
| Ghi liên tục từ nhiều nguồn | Telegraf thu CPU của hàng trăm máy | Nhận và lưu chuỗi điểm đo theo thời gian |
| Truy vấn theo cửa sổ gần đây | CPU trung bình mỗi 1 phút trong 2 giờ | Lọc và gộp điểm theo timestamp |
| Theo dõi giá trị cuối hoặc xu hướng | Nhiệt độ hiện tại, tốc độ tăng trong 10 phút | Truy xuất quan sát mới, phân tích xu hướng |
| Dữ liệu cũ giảm giá trị chi tiết | Giữ dữ liệu thô 7 ngày, thống kê giờ 1 năm | Thiết kế retention và pipeline tổng hợp |
| Dữ liệu có nhiều nguồn đo ổn định | `device_id`, `site`, `rack` | Phân nhóm theo thuộc tính của nguồn |

Ngược lại, hãy đặt câu hỏi kỹ nếu workload có nhiều phép sửa/xóa dữ liệu lịch sử, cần join nghiệp vụ phức tạp hoặc phải truy xuất nội dung phi cấu trúc bằng tìm kiếm toàn văn. Có thể kết hợp InfluxDB với PostgreSQL, kho dữ liệu hoặc hệ thống log thay vì buộc một công nghệ xử lý mọi loại dữ liệu.

## 2. Mô hình dữ liệu: Một điểm đo gồm những gì?

Về mặt khái niệm, một điểm (point) có:

1. **Measurement** (InfluxDB 1.x/2.x), tương ứng với **table** trong InfluxDB 3 Core: nhóm các quan sát cùng loại, như `sensor_reading` hoặc `cpu`.
2. **Tag set:** các cặp *khóa = giá trị chuỗi* mô tả nguồn/ngữ cảnh, như `device_id=s01`, `site=plant_a`.
3. **Field set:** các giá trị được đo hoặc thuộc tính của quan sát, như `temperature_c=23.5`, `humidity_pct=61.2`; ít nhất một field có giá trị.
4. **Timestamp:** thời điểm xảy ra quan sát; InfluxDB lưu thời gian ở độ chính xác cao, biểu diễn theo Unix time và thường hiển thị UTC.

Một cách ghi dữ liệu phổ biến của InfluxDB là **line protocol**:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

Ví dụ một điểm đo của cảm biến (timestamp 1.704.067.200.000.000.000 nanosecond = `2024-01-01T00:00:00Z`):

```text
sensor_reading,device_id=s01,site=plant_a temperature_c=23.5,humidity_pct=61.2,battery_pct=92i,ok=true 1704067200000000000
```

| Phần | Giá trị trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| Measurement/table | `sensor_reading` | Loại dữ liệu |
| Tags | `device_id=s01`, `site=plant_a` | Cảm biến nào, ở đâu |
| Fields | `temperature_c=23.5`, `humidity_pct=61.2` | Giá trị đo kiểu float |
| Field kiểu integer | `battery_pct=92i` | Số nguyên cần hậu tố `i` |
| Field kiểu boolean | `ok=true` | Trạng thái phép đo |
| Timestamp | `1704067200000000000` | Số nano-giây từ Unix epoch, theo UTC |

**Lưu ý về cú pháp:**

- Dấu **phẩy** nối các tag hoặc field; dấu **cách** phân tách measurement/tags, fields và timestamp. Trong line protocol, khoảng trắng có ý nghĩa cú pháp.
- Tag values luôn là **chuỗi**; field values có thể là float, integer, unsigned integer (tùy thế hệ), string hoặc boolean. Field string phải đặt trong dấu nháy kép, ví dụ `status="healthy"`. `count=10` là float, còn `count=10i` là integer.
- Nếu không truyền timestamp, hệ thống sử dụng thời điểm nhận/ghi dữ liệu. Với IoT gửi trễ, nên gửi **thời điểm quan sát** thay vì lấy mặc định thời điểm máy chủ nhận.
- Nếu gửi timestamp theo giây/mili-giây thì phải chỉ rõ `precision` cho API v1/v2; API v3 native có thể tự suy luận độ chính xác nhưng trong hệ thống thật vẫn nên chỉ rõ để tránh nhập nhằng.
- Tên/tag có dấu cách, dấu phẩy hoặc dấu bằng phải được escape theo quy tắc line protocol. Đặt quy ước tên đơn giản dạng `snake_case` để giảm lỗi.
- Dùng NTP để đồng bộ đồng hồ giữa máy gửi và máy nhận. Mốc UTC không có nghĩa là phải hiển thị UTC trên dashboard; frontend có thể chuyển sang múi giờ người dùng.

### 2.1. Chọn tags hay fields?

Hỏi: “Giá trị này **dùng để định danh/lọc/nhóm nguồn quan sát** hay là **đại lượng được đo**?”

| Thuộc tính | Nên là | Giải thích |
| --- | --- | --- |
| `device_id`, `site`, `machine` | Tag | Xác định và lọc nguồn đo |
| `temperature_c`, `pressure_bar` | Field | Giá trị số cần tính min, max, trung bình |
| `voltage_v`, `battery_pct` | Field | Đại lượng thay đổi theo thời gian |
| `status="running"` | Field hoặc tag tùy truy vấn | Field nếu coi như trạng thái đo; tag nếu là chiều phân nhóm ổn định và phù hợp mô hình |
| Nội dung log dài/JSON lớn | Thường không làm tag | Không phù hợp làm chiều lọc thời gian |

Trong **InfluxDB 1.x/2.x**, số lượng tổ hợp series nhiều (thường do tag có giá trị duy nhất như `request_id`, `trace_id` tăng không giới hạn) có thể làm tốn bộ nhớ, chi phí index và giảm hiệu năng. Vì thế cần kiểm soát **series cardinality**: số tổ hợp định danh chuỗi theo mô hình phiên bản.

Trong **InfluxDB 3 Core**, storage engine mới có khả năng xử lý tag có cardinality lớn tốt hơn đáng kể so với engine cũ. Không nên áp dụng máy móc quy tắc “tag có cardinality cao luôn bị cấm” từ 1.x/2.x cho 3.x; tuy vậy, schema quá rộng, lượng dữ liệu lớn và truy vấn quét quá nhiều dòng vẫn tốn tài nguyên. Đặc biệt, mỗi table có giới hạn số cột và tag key/field key trong cùng table phải khác tên.

### 2.2. Khi nào hai điểm đo bị coi là trùng?

Xét hai lần ghi cùng `measurement/table + tag set + timestamp`:

```text
sensor_reading,device_id=s01 temperature_c=23.5 1704067200000000000
sensor_reading,device_id=s01 temperature_c=24.0 1704067200000000000
```

Đây là **cùng danh tính điểm**, không phải hai lần đo khác nhau. Ở InfluxDB 1.x/2.x, các field được hợp nhất và khi trùng field key thì giá trị ghi mới có thể thay thế giá trị cũ. **InfluxDB 3 Core không bảo đảm lần ghi cuối thắng khi field trùng**; đừng thiết kế nghiệp vụ dựa vào “overwrite tại đúng timestamp”. Với sự kiện/trạng thái thay đổi, tạo quan sát mới có timestamp riêng, theo hướng *append-only*.

### 2.3. Phân biệt point, series, sampling và window

- **Point:** một quan sát tại một timestamp; một point có thể mang nhiều fields.
- **Series:** chuỗi các quan sát thuộc cùng một định danh chiều dữ liệu. Cách định nghĩa và index chi tiết thay đổi giữa engine InfluxDB; không đồng nhất series với “một dòng” hay “một field” cho mọi phiên bản.
- **Sampling interval:** khoảng cách giữa những lần thu thập (ví dụ 10 giây). Chu kỳ quá ngắn làm tăng khối lượng dữ liệu và chi phí.
- **Aggregation window:** khoảng thời gian để gom các quan sát (ví dụ trung bình mỗi 5 phút). Nó ảnh hưởng độ phân giải câu trả lời, **không tự thay đổi chu kỳ lấy mẫu của thiết bị**.
- **Retention:** thời gian giữ dữ liệu trước khi hết hạn; **không đồng nghĩa** với việc tự động tạo dữ liệu tổng hợp.

## 3. Tại sao workload theo thời gian khác workload giao dịch?

Hãy so sánh hai câu hỏi:

- Giao dịch: “Cập nhật địa chỉ khách hàng và bảo đảm các bảng liên quan nhất quán.”
- Chuỗi thời gian: “Trong từng khoảng 5 phút của 24 giờ qua, nhiệt độ trung bình và đỉnh cao nhất của từng dây chuyền là bao nhiêu?”

Bài toán chuỗi thời gian thường có những đặc trưng sau.

**Thứ nhất, lượng ghi lớn và có quy luật.** Nhiều điểm đến từ cảm biến và agent, chủ yếu là *append*. Tối ưu đường ghi, batch và nén mang lại lợi ích thực tế.

**Thứ hai, thời gian là điều kiện lọc chính.** Một dashboard thực tế cần trả lời theo `[t_start, t_end)`. Nếu chỉ nhìn một máy tại một thời điểm mà thiếu time range, số bản ghi phải quét có thể tăng rất nhanh.

**Thứ ba, dữ liệu cần nhiều độ phân giải.** Dữ liệu thô cho điều tra gần đây; giá trị trung bình/phân vị theo phút, giờ, ngày để nhìn xu hướng dài hạn. Ví dụ, một giá trị trung bình theo giờ có thể che giấu một đỉnh nhiệt độ kéo dài 30 giây. Vì vậy cùng một hệ thống có thể lưu đồng thời **trung bình, max và count**, thay vì chỉ một giá trị mean.

**Thứ tư, “thiếu dữ liệu” có nghĩa nghiệp vụ.** Không có điểm đo trong 5 phút có thể là cảm biến mất nguồn, mạng lỗi hoặc pipeline thu thập bị gián đoạn. Không tự nội suy `0` rồi coi đó là nhiệt độ thực tế bằng 0°C.

**Thứ năm, dữ liệu đến muộn và lệch đồng hồ.** Một gateway IoT có thể offline rồi gửi bù; timestamp nhận và timestamp quan sát khác nhau. Khi thiết kế cảnh báo, cần xác định yêu cầu xử lý dữ liệu đến trễ, quy tắc khử trùng lặp và thời điểm đánh giá.

### 3.1. Luồng xử lý điển hình

```mermaid
flowchart LR
    A["Nguồn: server / sensor / ứng dụng"] --> B["Collector: Telegraf / SDK / gateway"]
    B --> C["Ghi: line protocol + API"]
    C --> D["InfluxDB: ghi, lưu, truy vấn theo time"]
    D --> E["Dashboard / báo cáo"]
    D --> F["Đánh giá ngưỡng và cảnh báo"]
    D --> G["Tổng hợp, lưu giữ, xuất dữ liệu"]
```

Ví dụ ứng dụng: **cảm biến độ lạnh kho hàng**. Gateway gửi `sensor_reading` với `site` và `device_id` là tags, `temperature_c` là field. Dashboard hiển thị điểm gần nhất, đồ thị 24 giờ và số lần vượt 8°C. Bộ phận vận hành giữ dữ liệu chi tiết 30 ngày để điều tra; bản tổng hợp theo giờ có thể giữ lâu hơn ở nơi lưu trữ phù hợp. Một ngưỡng vượt 8°C trong 5 phút phải được đánh giá trên **cửa sổ và số điểm thực có**, tránh cảnh báo bởi một điểm lỗi đơn lẻ.

## 4. InfluxDB 1.x, 2.x, 3.x: cùng mục tiêu, khác cơ chế

Không có một cú pháp CLI/query dùng nguyên xi cho mọi thế hệ. Khi đọc tài liệu, **chọn chính xác phiên bản và hình thức triển khai** (OSS, Core, Enterprise hoặc dịch vụ Cloud) trước khi làm theo ví dụ.

| Nội dung | InfluxDB 1.x (OSS/Enterprise) | InfluxDB 2.x OSS | InfluxDB 3 Core / Enterprise |
| --- | --- | --- | --- |
| Tổ chức dữ liệu | Database → retention policy → measurement | Organization → bucket → measurement | Database → table |
| Định dạng ghi thông dụng | Line protocol, API `/write` | Line protocol, API `/api/v2/write` | Line protocol, API native `/api/v3/write_lp`; có API tương thích v1/v2 |
| Ngôn ngữ truy vấn trọng tâm | **InfluxQL** | **Flux**; một số môi trường hỗ trợ InfluxQL qua DBRP mapping | **SQL** và **InfluxQL**; **không hỗ trợ Flux** |
| Engine lưu trữ | TSM (cùng cơ chế WAL/shards) | TSM (OSS 2.x) | Kiến trúc mới sử dụng Parquet, Arrow/DataFusion, WAL; không nên coi là TSM |
| Cách đặt thời gian lưu | Retention policy | Bucket retention period | Database retention period (cần phân biệt Core/Enterprise) |
| Bộ sưu tập metrics thông dụng | Telegraf `outputs.influxdb` | Telegraf `outputs.influxdb_v2` | Telegraf `outputs.influxdb_v3` (Telegraf ≥ 1.38), hoặc output tương thích |
| Cảnh báo/tổng hợp | Thường kết hợp Kapacitor/CQ | Checks, notification rules, Flux tasks | Processing Engine plugins/triggers hoặc hệ cảnh báo ngoài |

Một số điểm cần tránh nhầm:

1. **Bucket của 2.x không giống một lệnh `CREATE DATABASE` của 1.x.** Bucket đóng vai trò container chứa dữ liệu và retention trong 2.x. “Database” của 3 Core là đơn vị đích ghi của API v3.
2. **SQL của 3 Core không phải Flux.** Cú pháp `from(bucket:) |> ...` chạy với Flux ở 2.x; InfluxDB 3 Core không hỗ trợ Flux.
3. **Các API tương thích không có nghĩa tính năng hoàn toàn đồng nhất.** Ví dụ, InfluxDB 3 Core cho phép dùng API ghi v2 bằng tham số `bucket` nhưng tham số đó thực chất chỉ tên *database 3 Core*.
4. **Quy tắc hiệu năng phụ thuộc engine.** Giới hạn high-cardinality tag ở TSM không thể áp lên Parquet engine theo cùng một công thức.
5. **Lưu giữ và giới hạn truy vấn là hai khái niệm khác nhau.** Theo tài liệu hiện hành, InfluxDB 3 **Core** giới hạn khoảng thời gian của mỗi truy vấn vào cỡ **72 giờ** (có thể là một đoạn lịch sử, không chỉ dữ liệu mới nhất). Giới hạn này không có nghĩa dữ liệu tự hết hạn sau 72 giờ. Kiểm tra chính sách/phiên bản triển khai khi cần truy vấn dải dài.

### 4.1. Vài truy vấn tương đương, nhưng ngôn ngữ khác nhau

Giả sử có `sensor_reading`, tag `site=plant_a` và field `temperature_c`.

**InfluxQL — dùng trên InfluxDB 1.x** (hoặc môi trường cung cấp khả năng tương thích InfluxQL):

```sql
SELECT MEAN("temperature_c") AS "mean_temp"
FROM "sensor_reading"
WHERE "site" = 'plant_a' AND time >= now() - 1h
GROUP BY time(5m)
```

- `MEAN` gộp các điểm trong mỗi cửa sổ 5 phút.
- `WHERE time >= ...` giới hạn khoảng thời gian, tránh quét dữ liệu không cần thiết.
- Trong 2.x nếu muốn dùng InfluxQL, cần cấu hình **DBRP mapping** cho bucket theo yêu cầu của môi trường.

**Flux — dùng trên InfluxDB 2.x OSS** (giả sử bucket `iot_raw` đã được tạo):

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r._field == "temperature_c" and
    r.site == "plant_a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "mean_temp_5m")
```

Ở mô hình kết quả Flux, `_measurement` và `_field` xác định measurement/field, `_time` là thời gian và `_value` là giá trị được chọn. `aggregateWindow` tạo giá trị tổng hợp theo cửa sổ; mặc định dấu thời gian của kết quả có thể là điểm cuối cửa sổ.

**SQL — dùng trên InfluxDB 3 Core/Enterprise** (giả sử database có table `sensor_reading`):

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS mean_temp,
  MAX(temperature_c) AS max_temp,
  COUNT(*) AS point_count
FROM sensor_reading
WHERE site = 'plant_a'
  AND time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY window_start;
```

Ở 3 Core, table có cột `time` và cột của từng tag/field. `DATE_BIN` làm tròn thời gian về đầu cửa sổ, rồi `AVG`, `MAX`, `COUNT` tổng hợp từng nhóm. Có thể truy vấn bằng `influxdb3 query`, API `/api/v3/query_sql` hoặc client hỗ trợ.

**Chọn công cụ theo bản triển khai thực tế, không theo tên “InfluxDB” chung chung.** Một dòng Flux chạy được trên OSS 2.x không thể đưa nguyên văn sang InfluxDB 3 Core.

## 5. Bài thực hành tối thiểu: Ghi và đọc dữ liệu trên InfluxDB 3 Core

Phần này sử dụng **InfluxDB 3 Core** và CLI `influxdb3`, chạy sau khi bạn đã cài và khởi động server, có **admin token**. Theo mặc định của Core, server nội bộ thường ở `http://127.0.0.1:8181`. Đừng dùng URL này cho dịch vụ chạy trên máy khác; dùng URL thực tế của bạn.

**Bước 1 — Thiết lập kết nối và token.** Ví dụ lệnh dưới đây dùng shell bash/zsh; thay token bằng giá trị của bản cài. Trong môi trường thật, nạp token từ secret manager thay vì ghi vào script hoặc commit vào Git.

```bash
export INFLUXDB3_HOST_URL="http://127.0.0.1:8181"
export INFLUXDB3_AUTH_TOKEN="YOUR_ADMIN_TOKEN"
```

**Bước 2 — Tạo database có hạn lưu 30 ngày.**

```bash
influxdb3 create database --retention-period 30d iot_lab
```

Đây là cú pháp **InfluxDB 3 Core**, không dùng `influx bucket create` của 2.x. Với **3 Core**, retention period được đặt khi tạo database và **không chỉnh sửa trực tiếp sau đó**; muốn đổi phải tạo database mới rồi chuyển dữ liệu. Với Enterprise, khả năng quản lý retention khác Core.

**Bước 3 — Ghi ba quan sát hiện thời.** Các lệnh bên dưới cố tình **không gửi timestamp** để server gắn thời điểm ghi. Cách này phù hợp demo ngay trên hệ thống vừa cài; trong sản xuất, thiết bị thường nên gửi thời điểm đo thật.

```bash
influxdb3 write --database iot_lab \
  'sensor_reading,device_id=s01,site=plant_a temperature_c=23.5,humidity_pct=61.2'
influxdb3 write --database iot_lab \
  'sensor_reading,device_id=s02,site=plant_a temperature_c=29.1,humidity_pct=58.8'
influxdb3 write --database iot_lab \
  'sensor_reading,device_id=s03,site=plant_b temperature_c=25.0,humidity_pct=56.4'
```

Các điểm có các tag `device_id`, `site`; các field `temperature_c` và `humidity_pct`. Trong InfluxDB 3 Core, table `sensor_reading` được tạo theo dữ liệu ghi vào (schema implicit mặc định).

**Bước 4 — Lấy các điểm trong 1 giờ gần nhất:**

```bash
influxdb3 query --database iot_lab \
  "SELECT time, device_id, site, temperature_c
   FROM sensor_reading
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"
```

Đối chiếu: bạn kỳ vọng thấy ba `device_id` với nhiệt độ tương ứng (nếu lệnh ghi thành công và dữ liệu chưa quá hạn). Thứ tự các dòng có cùng timestamp không được suy đoán chỉ dựa vào tag.

**Bước 5 — Tính trung bình theo khu vực:**

```bash
influxdb3 query --database iot_lab \
  "SELECT site, COUNT(*) AS observations,
          AVG(temperature_c) AS avg_temp
   FROM sensor_reading
   WHERE time >= now() - INTERVAL '1 hour'
   GROUP BY site
   ORDER BY site"
```

Với đúng ba điểm ở bước 3 và không có điểm cũ nào trong database `iot_lab`, kết quả có:
- `plant_a`: hai điểm, nhiệt độ trung bình **26,3°C** = (23,5 + 29,1) / 2.
- `plant_b`: một điểm, nhiệt độ trung bình **25,0°C**.

Nếu kết quả khác, kiểm tra xem Telegraf hoặc ứng dụng khác đang ghi thêm điểm vào database không.

### 5.1. Nếu triển khai InfluxDB 2.x thì làm khác ở đâu?

Ví dụ dưới đây **chỉ cho InfluxDB 2.x OSS**, giả định instance ở `http://localhost:8086`; đã tạo organization `factory`, bucket `iot_raw`, cấp API token có quyền ghi và export biến `INFLUX_TOKEN`. Tạo bucket 30 ngày bằng CLI đã cấu hình quyền truy cập:

```bash
influx bucket create --name iot_raw --org factory --retention 720h
```

Ghi một điểm hiện thời bằng API v2 (không có timestamp thì lấy thời gian nhận):

```bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=factory&bucket=iot_raw" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_reading,device_id=s01,site=plant_a temperature_c=23.5,humidity_pct=61.2'
```

Truy vấn bằng **Flux** như mục 4.1 với `from(bucket: "iot_raw")`. Không dùng `influxdb3 query`/`SQL` của 3 Core để truy vấn trực tiếp một server 2.x OSS.

### 5.2. Nếu duy trì InfluxDB 1.x thì làm khác ở đâu?

Ví dụ **chỉ dành cho InfluxDB 1.x**, thực hiện trong giao diện `influx` hoặc công cụ hỗ trợ InfluxQL, với quyền quản trị tương ứng:

```sql
CREATE DATABASE iot_lab;
CREATE RETENTION POLICY "thirty_days" ON "iot_lab"
DURATION 30d REPLICATION 1 DEFAULT;
```

Ghi bằng endpoint `/write?db=iot_lab` (thêm thông tin xác thực tùy cấu hình). Truy vấn bằng **InfluxQL** như mục 4.1. Đây không phải cú pháp tạo database/bucket cho 2.x hay 3 Core.

## 6. Thu thập metrics bằng Telegraf

Gọi API trực tiếp phù hợp ứng dụng tự viết, nhưng với CPU, RAM, disk, MQTT, thiết bị và hàng trăm nguồn metrics, một agent như **Telegraf** giúp gom và chuyển dữ liệu bằng cấu hình:

- **Input plugin:** đọc nguồn metrics (ví dụ `inputs.cpu`, `inputs.mem`, `inputs.mqtt_consumer`).
- **Processor/aggregator** (tùy chọn): lọc, thêm tag, chuyển đổi hoặc tổng hợp.
- **Output plugin:** ghi tới nơi nhận (InfluxDB hoặc hệ thống khác).

Ví dụ **Telegraf từ phiên bản 1.38 trở lên → InfluxDB 3 Core**. Tạo/điều chỉnh file `telegraf.conf`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "iot_lab"
```

Khi chạy Telegraf, biến môi trường `INFLUXDB3_AUTH_TOKEN` phải có giá trị hợp lệ; cú pháp nội suy token ở đây do **Telegraf** xử lý. Đã có database `iot_lab` ở mục 5. Dùng `telegraf --config telegraf.conf --test` để kiểm tra việc thu thập mẫu (chế độ test không gửi dữ liệu đến output), rồi chạy `telegraf --config telegraf.conf` để thu và gửi metrics liên tục. Sau một vài chu kỳ, truy vấn table `cpu`, chẳng hạn:

```bash
influxdb3 query --database iot_lab \
  "SELECT time, cpu, usage_user, usage_system
   FROM cpu
   WHERE time >= now() - INTERVAL '10 minutes'
   ORDER BY time DESC
   LIMIT 10"
```

Tên cột đầu ra phụ thuộc plugin input và tùy chọn cấu hình; với `inputs.cpu` thông dụng, các field `usage_user`/`usage_system` và tag `cpu` thể hiện số liệu/nguồn CPU.

**Đúng output plugin theo phiên bản:**

| Đích ghi | Telegraf output | Lưu ý |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | Dùng API tương thích 1.x |
| InfluxDB 2.x OSS | `[[outputs.influxdb_v2]]` | Cấu hình `urls`, `token`, `organization`, `bucket` |
| InfluxDB 3 Core, Telegraf ≥ 1.38 | `[[outputs.influxdb_v3]]` | Cấu hình `urls`, `token`, `database` |
| InfluxDB 3 Core, Telegraf cũ hơn | `[[outputs.influxdb_v2]]` hoặc `[[outputs.influxdb]]` | Sử dụng endpoint tương thích; `bucket` của output v2 là tên **database 3 Core**, `organization=""` |

Với sản xuất, cần chọn `interval` và `flush_interval` theo độ trễ yêu cầu, kích thước batch và tài nguyên. Tránh gửi secret trong log; đặt timeout, bộ đệm và retry có giới hạn phù hợp. Mất mạng kéo dài cần chiến lược hàng đợi/buffer ngoài nếu không chấp nhận mất metrics.

## 7. Retention, tổng hợp và cảnh báo: Từ bản ghi thành giá trị vận hành

### 7.1. Chính sách lưu giữ dữ liệu

Giả sử mỗi cảm biến gửi 1 điểm/10 giây, có 1.000 cảm biến:

| Tập dữ liệu | Độ phân giải | Thời gian giữ đề xuất để minh họa | Mục đích |
| --- | --- | --- | --- |
| `iot_raw` | Một điểm/10 giây | 7–30 ngày | Điều tra bất thường gần đây |
| `iot_5m` | Avg, max, count mỗi 5 phút | 90 ngày | Dashboard và phân tích theo ca |
| `iot_hourly` | Avg, max, count mỗi giờ | 1–3 năm | Xu hướng, báo cáo dài hạn |

Các khoảng này là **ví dụ để thiết kế**, không phải cấu hình mặc định hay mức tối ưu cho mọi hệ thống. Phải xác định nhu cầu truy vấn, nghĩa vụ lưu trữ, chi phí, độ phân giải và cách phục hồi dữ liệu khi quyết định.

- **InfluxDB 1.x:** dùng *retention policy*; có thể dùng *continuous query* (CQ) hoặc pipeline ngoài để tạo bảng tổng hợp.
- **InfluxDB 2.x:** retention thuộc *bucket*; có thể dùng *Flux task* để tổng hợp định kỳ và ghi sang bucket khác.
- **InfluxDB 3 Core:** retention thuộc *database*; khi tạo bằng `--retention-period 30d` thì dữ liệu hết hạn theo chính sách. Ở **Core**, retention không thể đổi trực tiếp sau tạo database. Dùng *Processing Engine plugin/trigger* hoặc quy trình ngoài để tổng hợp; không giả định có Flux tasks.
- **Các phiên bản Enterprise/Cloud:** tính năng và giới hạn có thể khác OSS/Core; cần tra đúng tài liệu của bản triển khai.

Một phép truy vấn `AVG` trên dữ liệu thô **chỉ trả kết quả tổng hợp tại thời điểm truy vấn**, không tự lưu kết quả thành một series mới. Muốn giữ dữ liệu tổng hợp lâu dài, phải thiết kế tác vụ ghi output, nơi lưu, lịch và chính sách retention cho output.

### 7.2. Cảnh báo tốt cần chú ý khoảng thời gian và dữ liệu thiếu

Ví dụ điều kiện “nhiệt độ trên 30°C” còn mơ hồ. Có ít nhất ba diễn giải:

1. **Một điểm bất kỳ** > 30°C: phản ứng nhanh nhưng dễ báo sai vì nhiễu.
2. **Giá trị trung bình 5 phút** > 30°C: lọc nhiễu nhưng che giấu đỉnh ngắn.
3. **Mọi hoặc phần lớn điểm trong 5 phút** > 30°C: gần nghĩa “liên tục”, nhưng cần kiểm tra số mẫu tối thiểu.

Để triển khai an toàn, định nghĩa thêm chu kỳ đánh giá, mức độ, thời gian chờ, hysteresis (ví dụ báo ở 30°C, hết báo khi dưới 28°C), cách xử lý dữ liệu muộn và **no-data**. Nếu gateway mất mạng, “không có điểm” phải phát hiện riêng thay vì suy luận nhiệt độ an toàn.

**Phân biệt cơ chế theo phiên bản:** 2.x OSS có *check → notification rule → endpoint*; 3 Core có *Processing Engine plugins/triggers* hoặc có thể đưa dữ liệu ra hệ thống cảnh báo như Grafana/ứng dụng riêng. InfluxDB 1.x thường kết hợp Kapacitor hoặc hệ cảnh báo ngoài. Bản thân câu SQL tính `AVG` không tự gửi cảnh báo; phải có thành phần chạy điều kiện và chuyển thông báo.

### 7.3. Tối ưu vận hành theo nguyên nhân

| Triệu chứng | Điều cần kiểm tra | Cách tiếp cận |
| --- | --- | --- |
| Truy vấn dashboard chậm | Query quét thời gian quá dài, quá nhiều nguồn, nhiều cột | Thu hẹp time range, lọc tag, chỉ chọn cột cần dùng, dùng dữ liệu tổng hợp |
| Ingestion bị chậm/thiếu điểm | Burst writes, batch, timeout, kết nối, queue, lỗi 4xx/5xx | Theo dõi log và throughput, kiểm tra retry/buffer, cân đối interval |
| Chi phí lưu trữ tăng | Tần suất lấy mẫu, retention dài, fields không dùng | Đo lượng điểm/ngày, thiết kế retention, downsampling |
| Giá trị bất thường trong quá khứ | Sai precision, đồng hồ thiết bị lệch, time zone, dữ liệu gửi bù | Kiểm tra timestamp dưới dạng UTC và precision theo API |
| Schema khó truy vấn | Tags/fields đặt không nhất quán, tên cột xung đột, nhiều cột | Chuẩn hóa naming và kiểu field ngay từ đầu |
| Hệ thống cũ thiếu bộ nhớ do series | Cardinality tag cao trong TSM 1.x/2.x | Kiểm tra số tổ hợp tag, giảm tag giá trị duy nhất khi không cần |
| Dữ liệu ghi đè khó đoán trên 3 Core | Ghi trùng table+tags+time | Dùng timestamp khác cho sự kiện khác; tránh giả định last-write-wins |

Đối với InfluxDB 3 Core, dữ liệu đi qua **write-ahead log (WAL)**, bộ đệm phục vụ truy vấn và các tệp **Parquet** lâu dài. Khi rà soát tính bền vững, phải hiểu chính sách đồng bộ WAL và backup của deployment. Tùy chọn ghi bất đồng bộ giảm thời gian phản hồi có thể đánh đổi bảo đảm bền vững; không bật chỉ vì benchmark nhanh hơn. Các cơ chế chi tiết của InfluxDB 1.x/2.x dựa trên TSM khác với 3.x.

## 8. Những lỗi khái niệm hay gặp

**“InfluxDB là một hệ SQL y hệt PostgreSQL.”** — Không đúng. InfluxDB 3 hỗ trợ SQL cho workload time series, nhưng mô hình, storage, tính năng giao dịch và thao tác update không giống một RDBMS đa dụng.

**“Tag và field khác nhau chỉ ở cách viết.”** — Không đúng. Tag mô tả chiều dữ liệu; field mang giá trị quan sát. Chọn sai làm query bất tiện và, nhất là trong TSM 1.x/2.x, có thể ảnh hưởng hiệu năng.

**“Timestamp không quan trọng vì server sẽ tự gắn.”** — Chỉ tạm chấp nhận cho demo/metrics ngay lúc ghi. Với cảm biến mất mạng và gửi bù, phải bảo tồn thời gian đo.

**“Có retention 30 ngày nghĩa là tự có dữ liệu trung bình 5 phút sau 30 ngày.”** — Không đúng. Retention xóa dữ liệu quá hạn; tổng hợp cần một bước khác.

**“Có thể dùng Flux trên mọi phiên bản.”** — Không đúng. Flux gắn với 2.x và một số sản phẩm tương ứng; InfluxDB 3 Core dùng SQL/InfluxQL.

**“API v2 trên server 3 Core chứng tỏ server đó là InfluxDB 2.x.”** — Không đúng. Endpoint tương thích có thể tồn tại trên engine khác.

**“Ghi lại cùng timestamp để sửa field luôn giữ được giá trị mới.”** — Không đúng với InfluxDB 3 Core; ghi trùng field có thể cho kết quả không xác định.

## 9. Bài tập tự kiểm tra

**Bài 1 — Thiết kế schema.** Bạn cần lưu tiêu thụ điện mỗi phút cho 200 đồng hồ ở ba tòa nhà. Hãy đề xuất measurement/table, tags, fields, timestamp. Gợi ý: `power_usage`; tags `meter_id`, `building`; fields `power_kw`, `energy_kwh`; timestamp là thời điểm lấy mẫu. Nêu rõ `energy_kwh` là chỉ số tích lũy hay mức tiêu thụ trong kỳ trước khi quyết định lấy trung bình hay hiệu số.

**Bài 2 — Kiểm tra thể tích dữ liệu.** Nếu 200 đồng hồ gửi một điểm mỗi 60 giây, trong 7 ngày có bao nhiêu điểm? Đáp án: `200 × 60 × 24 × 7 = 2.016.000` điểm (chưa tính điểm gửi lại hoặc thiếu).

**Bài 3 — Phân tích lỗi precision.** Thiết bị gửi `1704067200` (giây) vào API v2 nhưng quên `precision=s`. Nếu endpoint mặc định diễn giải nanosecond, mốc thời gian bị đưa về gần Unix epoch, dẫn tới truy vấn “1 giờ qua” không thấy dữ liệu. Trên API v3 native có auto-detection nhưng vẫn nên truyền precision rõ.

**Bài 4 — Định nghĩa alert.** Mục tiêu là báo khi nhiệt độ kho > 8°C liên tục trong 5 phút. Viết ít nhất ba điều kiện kiểm tra: cửa sổ 5 phút, đủ số mẫu so với cadence kỳ vọng, và cách xử lý khi không có điểm. Thảo luận trade-off giữa `MAX`, `AVG` và đếm tỉ lệ điểm vượt ngưỡng.

**Bài 5 — Chọn truy vấn đúng phiên bản.** Với InfluxDB 2.x OSS hãy bắt đầu từ `from(bucket:...)` trong Flux; với InfluxDB 3 Core dùng `SELECT ... FROM ... WHERE time ...` bằng SQL; với 1.x dùng InfluxQL. Giải thích vì sao sao chép câu lệnh giữa các bản có thể thất bại dù tên field không đổi.

## 10. Tóm lược kiến thức cốt lõi

InfluxDB giải quyết nhóm bài toán **ghi liên tục và truy vấn theo thời gian** cho metrics, dữ liệu cảm biến và chuỗi sự kiện có cấu trúc. Thiết kế tốt bắt đầu từ **câu hỏi muốn trả lời**, tần suất lấy mẫu, cách phân loại **tags/fields** và timestamp thực. Mọi truy vấn vận hành nên nêu rõ **time range**; aggregation giúp nhìn xu hướng nhưng cần giữ các thống kê thích hợp để không che mất đỉnh bất thường. Retention giảm chi phí lưu giữ, còn downsampling và cảnh báo phải được tổ chức thành luồng xử lý rõ ràng.

Khi triển khai thật, yếu tố quyết định đầu tiên là **đang dùng InfluxDB 1.x, 2.x hay 3 Core/Enterprise**. Từ đó mới chọn đúng mô hình database/bucket/table, ngôn ngữ InfluxQL/Flux/SQL, endpoint ghi, output Telegraf và chính sách retention. Mục tiêu học ở bài tổng quan là nắm khái niệm và lựa chọn công cụ đúng; các bài sau có thể đi sâu vào schema design, query optimization, retention policy, Telegraf và cảnh báo.

## Tài liệu tham khảo chính thức

Các liên kết dưới đây gắn với phiên bản cụ thể; nên đối chiếu lại bản đang chạy khi cấu hình hệ thống thật.

1. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — point, tag/field/time, trường hợp ghi trùng.
2. [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — schema, cardinality, tag/field.
3. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/write-data/) — API v3, v1/v2 compatibility và precision.
4. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) và [SQL time functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — SQL, InfluxQL, `DATE_BIN` và phạm vi query.
5. [InfluxDB 3 Core — Create database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — retention và giới hạn của Core.
6. [InfluxDB 3 Core — Telegraf configuration](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) — output v3/v2/v1 và phiên bản Telegraf.
7. [InfluxDB 2.x OSS — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/flux/) và [Buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — mô hình và cú pháp 2.x.
8. [InfluxDB 2.x OSS — Monitoring and alerting](https://docs.influxdata.com/influxdb/v2/monitor-alert/) — checks và notification rules.
9. [InfluxDB 1.x OSS — Line protocol](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) và [Retention policies](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — nền tảng 1.x.
