# Cardinality trong InfluxDB 3 và chi phí thực tế của schema, dữ liệu, truy vấn

> **Chương:** Thiết kế schema  
> **Phạm vi:** InfluxDB cho metrics, cảm biến và sự kiện: thiết kế tags, fields, timestamp và bảng để vận hành ổn định, đồng thời hiểu chi phí thực tế của ingestion, lưu trữ, truy vấn và dịch vụ Cloud.  
> **Lưu ý phiên bản:** Bài tập trung vào **InfluxDB 3 Core/Enterprise**, có đối chiếu InfluxDB 1/2 dùng TSM và một số sản phẩm Cloud. Các giới hạn và đơn giá phụ thuộc **sản phẩm, phiên bản, gói dịch vụ và thời điểm**; luôn xác nhận tài liệu đích trước khi triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tag-value cardinality**, **series cardinality**, số **point/row**, số **table**, số **column** và số **file Parquet**; tránh gộp các chỉ số vào một khái niệm “dữ liệu nhiều”.
2. Giải thích vì sao tag có nhiều giá trị từng gây áp lực tài nguyên trên InfluxDB 1/2 (TSM), và vì sao **InfluxDB 3 cho phép high-cardinality tags** nhưng không có nghĩa mọi schema có chi phí bằng nhau.
3. Thiết kế measurement/table, tags và fields phù hợp truy vấn; tránh **wide schema**, **sparse schema**, primary key quá phức tạp và tạo table/field key động.
4. Ước lượng điểm ghi/ngày, lưu lượng line protocol, dữ liệu lưu, chi phí object storage, số truy vấn dashboard và lượng dữ liệu trả về.
5. Truy vấn SQL trên InfluxDB 3 để quan sát tổ hợp tags, số row, số thiết bị đang hoạt động; không nhầm một query đếm tag value với tổng series toàn hệ thống.
6. Đề xuất phương án vận hành: batching, retention, chuẩn hóa timestamp, Telegraf, downsampling và theo dõi ngân sách theo workload thực tế.

**Thông điệp xuyên suốt:** Trong InfluxDB 3, câu hỏi hữu ích không còn chỉ là “có bao nhiêu series?”, mà là **“dữ liệu được tổ chức ra sao, mỗi giây ghi bao nhiêu, giữ bao lâu, và những truy vấn nào phải đọc bao nhiêu dữ liệu?”**

## 2. Cardinality thực sự là gì?

Giả sử một nhà máy có 10.000 cảm biến; mỗi cảm biến phát nhiệt độ và độ ẩm mỗi 30 giây. Một point InfluxDB 3 có thể là:

~~~text
sensor_metrics,region=vn,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000
~~~

| Đại lượng | Ví dụ | Cách hiểu |
|---|---|---|
| **Tag key** | `region`, `site`, `device_id` | Tên chiều mô tả nguồn/nhóm |
| **Tag value cardinality** | `COUNT(DISTINCT device_id) = 10.000` | Số giá trị phân biệt của **một tag** trong phạm vi đo |
| **Tag-set cardinality** | 10.000 tổ hợp `(region, site, device_id)` | Số bộ tags thực sự xuất hiện; nếu mỗi thiết bị chỉ thuộc một site thì không cần nhân thêm số site |
| **Series cardinality** | Phụ thuộc định nghĩa theo engine/tài liệu | Số chuỗi logic phân biệt bởi table/measurement và tổ hợp tags; TSM còn có cách đếm theo field key trong một số công cụ/tài liệu |
| **Point/row count** | 28,8 triệu row/ngày | Số quan sát theo thời gian, tăng theo tần suất lấy mẫu |
| **Field count** | 2 field keys (`temperature_c`, `humidity_pct`) | Số loại số đo/cột, không phải số **giá trị** field |
| **Table count** | 1 table `sensor_metrics` | Số nhóm dữ liệu độc lập |
| **File count** | Thay đổi khi ghi, flush, compact | Số đối tượng Parquet/WAL/metadata, không suy trực tiếp từ số series |

### 2.1. Series, tag set và primary key

Trên **InfluxDB 3**, mỗi row trong table có **primary key logic** gồm `timestamp + tag set`. Các field values là payload gắn với điểm; thêm một field khác trong cùng point không tự tạo một tag set mới. Tài liệu InfluxDB 3 dùng mô hình database → table → tags/fields/time, với measurement line protocol trở thành table khi truy vấn.

~~~text
table: sensor_metrics
time:  2025-01-01T00:00:00Z
tags:  region=vn, site=hcm, device_id=s17
fields:
  temperature_c=28.6
  humidity_pct=61.5
~~~

Đây là **một row chứa hai field values**. Nếu gửi hai điểm có cùng table, tag set và timestamp nhưng mỗi điểm chỉ có một field, engine có thể hợp nhất field sets; đường xử lý này phát sinh chi phí bổ sung và **không có bảo đảm upsert “lần ghi sau thắng” khi cả hai ghi cùng một field** trên InfluxDB 3.

**Cẩn thận với thuật ngữ v1/v2:** Tài liệu InfluxDB 1/2 có chỗ dùng “series key” cho measurement + tag set, có chỗ thống kê “series cardinality” theo thêm field key hoặc phạm vi bucket/database. Khi so số liệu từ TSM sang v3, phải ghi rõ **định nghĩa và phạm vi đếm**; không so hai con số từ hai công cụ mà không chuẩn hóa mẫu số.

### 2.2. Đừng lấy tích số giá trị tags một cách máy móc

Giả sử:

- 2 khu vực (`region`), 20 nhà máy (`site`), 10.000 thiết bị (`device_id`).
- Mỗi `device_id` chỉ thuộc **một** nhà máy và một khu vực.

Số tag sets thực tế chỉ khoảng **10.000**, không phải `2 × 20 × 10.000 = 400.000`. Tích số cardinality riêng lẻ chỉ là **ước lượng trần trong trường hợp các chiều độc lập và mọi tổ hợp có thật**.

Nếu thêm tag `mode` với ba trạng thái và mỗi thiết bị xuất hiện đủ cả ba theo thời gian, tag-set cardinality có thể gần **30.000**. Nếu `mode` là trạng thái biến đổi liên tục và thường chỉ dùng để cảnh báo, xem xét lưu nó thành field string/boolean để tránh đưa trạng thái vào danh tính point. Trên v3, lựa chọn này chủ yếu dựa vào **truy vấn, khóa và chi phí thực** hơn là cấm dùng high-cardinality tags.

## 3. Điểm khác lớn giữa InfluxDB 1/2 và InfluxDB 3

| Vấn đề | InfluxDB 1.x / OSS 2.x (TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|
| Cấu trúc truy cập dữ liệu | Index dựa nhiều vào measurement/tag/series | Engine cột dùng Arrow, DataFusion, Parquet và object storage |
| High-cardinality tags | Có thể làm tăng index/RAM và giảm tốc độ ghi/đọc | **Được thiết kế để hỗ trợ rất nhiều tag values/series**; không có giới hạn cardinality kiểu TSM |
| Tâm điểm thiết kế | Giảm explosion của series và index, chọn tags được truy vấn | Thiết kế table/cột/tổ hợp tags phù hợp queries, tránh wide/sparse, kiểm soát dữ liệu và số file |
| Khóa point | Measurement + tag set + timestamp, cách lưu/truy vấn theo field | Table + tag set + timestamp; tags là các cột thuộc primary key logic |
| Ngôn ngữ truy vấn thường gặp | v1 InfluxQL; v2 Flux, InfluxQL qua compatibility | SQL và InfluxQL; **không có Flux native** |
| Dữ liệu lịch sử | Khả năng phụ thuộc TSM/shards và tài nguyên | Core tối ưu truy vấn cửa sổ ngắn; Enterprise/Cloud có cơ chế phục vụ lịch sử dài hơn |

Theo [schema best practices của InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/), engine được thiết kế cho lượng tag values/series rất lớn và tag-value cardinality không còn là nguyên nhân chính làm suy giảm hiệu năng như ở TSM. Tuyên bố đó **không** có nghĩa:

- Một table có thể có vô hạn **cột**, vô hạn **tables** hoặc không cần RAM.
- Gửi 1 tỷ point/ngày có chi phí tương đương 1 triệu point/ngày.
- 100 tags trên mỗi point có cùng chi phí sort/ghi và độ phức tạp primary key như 3 tags.
- Mọi truy vấn `SELECT *` quét toàn bộ lịch sử đều nhanh.
- Tự vận hành Core, Enterprise và mọi gói Cloud có chung quota/API/giá.

**Cách hiểu đúng:** Số lượng **giá trị phân biệt của một tag** không còn là hạn chế kiến trúc kiểu TSM, nhưng **tổng bytes, tần suất ingest, số cột, độ thưa, file objects, phạm vi truy vấn, RAM/CPU và hóa đơn Cloud** vẫn rất thật.

## 4. Chọn tags và fields theo công việc truy vấn

### 4.1. Schema gọn cho cảm biến

~~~text
sensor_metrics,region=vn,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5,battery_mv=3300i 1735689600000000000
sensor_metrics,region=vn,site=hcm,device_id=s18 temperature_c=29.3,humidity_pct=58.7,battery_mv=3295i 1735689600000000000
~~~

- `region`, `site` và `device_id` làm **tags** vì thường lọc/nhóm theo các chiều này.
- `temperature_c` và `humidity_pct` làm **fields float** vì là giá trị đo; `battery_mv` là integer vì đơn vị millivolt phù hợp.
- Timestamp là instant UTC, dùng `ns` trong ví dụ. Với dữ liệu chỉ đo từng 30 giây, có thể chọn precision thô hơn nếu API/client hỗ trợ; giữ đúng đơn vị ở mỗi request.
- Mỗi thiết bị giữ **cùng tập tags và fields** để row có cấu trúc đồng nhất và dễ truy vấn.

Số `device_id` có thể rất lớn mà vẫn là tag hợp lý trên v3, nếu nhu cầu chính là “xem thời gian thực của thiết bị s17” hoặc “so nhóm thiết bị theo site”. **Không có quy tắc máy móc “UUID thì buộc là field”** cho InfluxDB 3; hãy dựa trên mục đích định danh và query.

### 4.2. Nếu thêm `request_id` hoặc `event_id`?

~~~text
service_events,service=orders,region=apac,request_id=9f8c2d status_code=500i,duration_ms=783.2 1735689600000000000
~~~

Ở v3, `request_id` có high cardinality **không tự động là lỗi schema**. Nhưng thử đặt câu hỏi:

1. Có thực sự cần lọc events theo request_id **trong InfluxDB**? Nếu cần, tag có thể giúp viết truy vấn theo thuộc tính riêng.
2. Cần lưu nguyên thông tin từng request bao lâu? Event logs với payload rất dài, số request quá lớn có thể hợp hơn ở log store/trace store; chỉ tổng hợp metrics vào InfluxDB.
3. `request_id` có làm primary key dài và dữ liệu khó nén không? Đã đo khi ingest và scan chưa?
4. Nếu chỉ cần xem số request lỗi theo service/site, có thể bỏ ID khỏi time-series metrics và giữ ID trong hệ thống sự kiện chuyên biệt.

**Quyết định đúng phụ thuộc query workload**, không dựa vào công thức “tag ít distinct thì tốt, tag nhiều distinct thì xấu” của một đời engine khác.

### 4.3. Tránh mã hóa dữ liệu vào tên bảng hoặc tên cột

Thiết kế không nên dùng:

~~~text
# KHÔNG khuyến nghị: mỗi thiết bị mở một table/measurement
sensor_s17,site=hcm temperature_c=28.6
sensor_s18,site=hcm temperature_c=29.3

# KHÔNG khuyến nghị: mỗi giá trị hoặc mỗi thiết bị biến thành field key
sensor_metrics,site=hcm temperature_s17=28.6,temperature_s18=29.3
~~~

Những cách này biến **số lượng thiết bị/giá trị** thành **số table hoặc cột**, gây schema rộng, file quản trị nhiều, phải tạo query động hoặc chạm giới hạn column/table của sản phẩm. Thay vào đó:

~~~text
# Một table cho cùng loại quan sát; device_id là tag value
sensor_metrics,site=hcm,device_id=s17 temperature_c=28.6
sensor_metrics,site=hcm,device_id=s18 temperature_c=29.3
~~~

### 4.4. Tránh tag nhồi nhiều thông tin

~~~text
# Khó lọc, phải dùng LIKE hoặc regex
sensor_metrics,identity=vn-hcm-s17 temperature_c=28.6

# Dễ lọc theo site hoặc device
sensor_metrics,region=vn,site=hcm,device_id=s17 temperature_c=28.6
~~~

Tag gộp nhiều chiều làm query như `WHERE identity LIKE '%-hcm-%'` khó tối ưu. Tag tách chiều cho phép lọc chính xác theo `site='hcm'` và `device_id='s17'`. Vẫn nên tránh tạo quá nhiều tag keys chỉ vì có thể tách: mỗi key thêm độ rộng primary key/schema.

## 5. InfluxDB 3 chịu chi phí từ cấu trúc schema như thế nào?

### 5.1. Primary key dài vì quá nhiều tags

Tài liệu InfluxData nêu primary key cho row v3 chứa timestamp + tag set. Khi một table có nhiều tags, việc sắp xếp theo nhiều thành phần khóa phức tạp hơn. Điều này có thể tăng tài nguyên sort/ingest, kể cả khi mỗi tag chỉ có vài giá trị.

Hai nguồn có cùng 10.000 thiết bị, cùng 30 triệu row/ngày:

| Thiết kế | Số tag keys | Nhận xét |
|---|---:|---|
| `site, device_id` | 2 | Khóa gọn, hỗ trợ hai truy vấn phổ biến |
| `site, device_id, firmware, sensor_model` | 4 | Hợp lý nếu thường lọc/nhóm theo model và firmware |
| 40 thuộc tính cấu hình thiết bị đều là tag | 40 | Khóa và row rộng; hầu hết thông tin có thể thuộc metadata thiết bị |

Không tồn tại ngưỡng “5 tags luôn tốt, 6 tags luôn xấu”. Hãy đo độ trễ ghi, CPU, RAM và kích thước đối tượng dữ liệu cho **chính** workload.

### 5.2. Thứ tự tag lần ghi đầu tiên

Theo tài liệu hiện hành cho **InfluxDB 3 Core/Enterprise**, **lần ghi đầu vào một table** quyết định thứ tự cột vật lý, ảnh hưởng cách lọc/truy vấn sau này. Các tags thường dùng trong `WHERE` nên được đưa trước những tag ít truy vấn hơn.

Ví dụ nếu người dùng hầu hết hỏi theo site rồi device:

~~~text
sensor_metrics,site=hcm,device_id=s17,firmware=v4 temperature_c=28.6
~~~

Nên chủ động **kiểm thử serializer đầu vào**: client/agent có thể chuẩn hóa hoặc sắp xếp thứ tự tag, vì vậy không nên chỉ nhìn thứ tự bạn viết trong tài liệu để chắc chắn layout lưu trữ. Sau khi table đã có schema, việc sửa thứ tự trên các dòng ghi tiếp theo **không đảm bảo** thay đổi thứ tự vật lý đã định.

### 5.3. Wide schema: số cột lớn

~~~text
# Không nên biến 1.000 metric names khác nhau thành 1.000 field keys
# của một table duy nhất chỉ vì mọi metric đều thuộc "server_metrics".
server_metrics,host=web01 cpu_pct=70.2,memory_pct=81.6,...
~~~

Trong InfluxDB 3, một table có số cột được tính từ **`time + tag keys + field keys`**. Cột nhiều gây:

- Tăng overhead ghi/persist và metadata.
- Khóa phức tạp nếu đa số cột là tags.
- Query đọc `SELECT *` phải xử lý và trả về nhiều cột.
- Nhiều cột hiếm khi có giá trị tạo **sparse schema** và tiêu tốn tài nguyên.

Tài liệu [Core database/table/column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) nêu mức **500 cột/table**, bao gồm cột `time`, ở bản Core được tài liệu hóa tại thời điểm biên soạn. Đây là **hard limit của sản phẩm/phiên bản được dẫn**, không phải chỉ tiêu “nên cố dùng đến 499 tags/fields”. Một schema khỏe mạnh thường nhỏ hơn nhiều.

### 5.4. Sparse schema: nhiều ô trống (NULL)

Giả sử data feed cảm biến nhiệt độ và feed ứng dụng đơn hàng được nhét vào cùng table `telemetry`:

| time | device_id | site | temperature_c | humidity_pct | order_id | order_total |
|---|---|---|---:|---:|---|---:|
| 10:00:00 | s17 | hcm | 28.6 | 61.5 | NULL | NULL |
| 10:00:01 | NULL | NULL | NULL | NULL | o987 | 58.2 |
| 10:00:30 | s17 | hcm | 28.9 | 61.3 | NULL | NULL |

Phần lớn cột **không áp dụng** cho nhiều rows. Điều này gây khó quản trị và xử lý cột NULL, chưa kể queries khác miền nghiệp vụ. Nên tách thành `sensor_metrics` và `order_events` với schema đồng nhất.

**Một nguồn khác gây sparse:** cùng một cảm biến gửi nhiệt độ lúc `10:00:00` rồi độ ẩm lúc `10:00:01` thay vì gửi chung các đại lượng cùng thời điểm đo. Hai timestamps khác nhau tạo hai rows với mỗi row thiếu một field. Nếu chúng thực sự được đo cùng instant, gộp các fields **vào một point với cùng timestamp** trước ingest. Nếu chúng được đo ở hai instant khác nhau, **không được bịa cùng timestamp** chỉ để làm bảng đẹp; chấp nhận thưa hoặc tổ chức khác theo nghiệp vụ.

### 5.5. Nhiều table: chia đúng mức

Tách các nhóm dữ liệu độc lập thành table riêng có thể giúp query engine biết chính xác file Parquet nào liên quan; **nhưng** mỗi table còn làm tăng số file và những lần ghi object storage (`PUT`) khi persist. Với backend object storage tính phí theo operation, việc tạo table theo từng device có thể làm phát sinh tiền và chi phí metadata lớn.

**Cân bằng hợp lý:**

- Một table cho nhóm metrics có cấu trúc tương đồng, ví dụ `sensor_metrics`, `gateway_metrics`, `host_metrics`.
- Table riêng cho kiểu event khác hẳn metrics, ví dụ `alarm_events`.
- Không tạo hàng nghìn tables theo `device_id`, `user_id` hoặc `request_id`.
- Đánh giá kích thước Parquet files, số `PUT/GET/LIST` và thời gian query sau khi split.

## 6. Sản phẩm v3 nào có giới hạn schema?

**Không có một bộ hạn mức cho toàn bộ “InfluxDB 3”.** Ví dụ các mức được tài liệu chính thức công bố (xác minh theo phiên bản và gói khi chạy):

| Sản phẩm | Databases / Buckets | Tables | Columns |
|---|---|---|---|
| **InfluxDB 3 Core** | Tối đa **5 databases** | Tối đa **2.000 tables trên tất cả databases** | Tối đa **500 columns/table**, kể cả `time` |
| **InfluxDB Cloud Serverless** | Số bucket tùy plan/quota | **500 tables/database** theo storage-level limit | **200 columns/table** |
| **InfluxDB 3 Enterprise / Cloud Dedicated / 3 Cloud** | Theo edition, license, cấu hình, quota cụ thể | Theo tài liệu của chính sản phẩm | Theo tài liệu của chính sản phẩm |

Nguồn: [Core limits](https://docs.influxdata.com/influxdb3/core/admin/databases/), [Cloud Serverless limits](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).

**Không nhầm:** “InfluxDB 3 supports infinite tag-value cardinality” là đặc tính **cardinality của tags/series**, không có nghĩa có thể thêm vô hạn cột/tables; cũng không phải bảo đảm hiệu năng không phụ thuộc vào khối lượng ingest/query.

Một schema **180 field keys + 21 tag keys + time = 202 cột** có thể nằm dưới giới hạn Core 500 nhưng **vượt** giới hạn 200 của Cloud Serverless. Khi chuẩn bị chuyển Cloud, cần kiểm tra schema với quota đích trước khi chuyển cả dữ liệu.

## 7. Chi phí ghi: point rate và payload mới là biến lớn

Với hệ thống IoT, số point/ngày được ước lượng bằng:

\[
\text{points/day}
= N_{\text{device}}\times
\frac{86400}{\text{sampling interval (seconds)}}
\times \text{points per sample}.
\]

Nếu có **10.000 thiết bị**, mỗi thiết bị gửi **một point chứa hai fields** mỗi **30 giây**:

| Chỉ số | Phép tính | Giá trị |
|---|---|---:|
| Số sample/thiết bị/ngày | `86.400 / 30` | 2.880 |
| Tổng point/ngày | `10.000 × 2.880` | **28.800.000** |
| Field observations/ngày | `28,8 triệu × 2` | **57.600.000** |
| Tổng point/30 ngày | `28,8 triệu × 30` | **864.000.000** |
| Ước lượng payload thô nếu 160 byte/point | `28,8 triệu × 160 B` | **4,608 GB/ngày** |
| Payload thô tương đương trong 30 ngày | `4,608 × 30` | **138,24 GB/30 ngày** |

**160 B/point chỉ là giả định minh họa**, không phải hệ số của InfluxDB. Hãy lấy mẫu line protocol thực tế (gồm measurement, tags, fields, timestamp, newline), đo số byte trung bình **trước nén** và tính lại. Kích thước trên mạng với gzip, dung lượng Parquet sau nén và dung lượng object storage thực tế **không bằng nhau**; chưa thể dự báo hóa đơn từ payload thô nếu thiếu hệ số đo thực tế, bản sao, WAL và metadata.

### 7.1. Ba thay đổi cùng một số thiết bị

| Thay đổi | Cardinality | Points/ngày | Tác động điển hình |
|---|---|---|---|
| 10.000 thiết bị, lấy mẫu mỗi 30s | ~10.000 tag sets nếu tags ổn định | 28,8 triệu | Mốc so sánh |
| Vẫn 10.000 thiết bị, lấy mẫu mỗi 5s | ~10.000 tag sets | **172,8 triệu** | Gấp 6 lượng ghi, không tăng tương ứng số tag sets |
| Vẫn 10.000 thiết bị, 30s, 6 fields/point | ~10.000 tag sets | **28,8 triệu** | Số rows tương tự nhưng payload, cột, khối lượng tính toán tăng |
| Mỗi điểm đặt một `event_id` tag mới và 30s | Có thể tới 28,8 triệu tag sets/ngày | 28,8 triệu | Cardinality tăng mạnh; chi phí vẫn cần đo theo payload, sorting, query và khả năng nén |

Vì thế, **nhiều series chưa chắc đắt hơn một workload ít series nhưng ghi nhanh gấp 100 lần**. Trong thực tế cần đo **cả hai**.

### 7.2. Ghi theo batch và tránh overhead request

Tài liệu InfluxDB 3 Core khuyến nghị batch write, với điểm tham khảo **10.000 dòng line protocol hoặc 10 MB mỗi batch, chạm ngưỡng nào trước**. Đây là điểm xuất phát để benchmark, không phải cam kết tối ưu cho mọi mạng và mọi cấu hình. Có thể giảm HTTP overhead, nhưng phải cân bằng kích thước batch, latency, retry/backpressure và tính hợp lệ schema.

~~~text
# Một HTTP request có thể chứa nhiều dòng line protocol,
# mỗi dòng cách nhau bởi newline.
sensor_metrics,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5
sensor_metrics,site=hcm,device_id=s18 temperature_c=28.9,humidity_pct=62.1
sensor_metrics,site=hn,device_id=s19 temperature_c=27.8,humidity_pct=65.0
~~~

Các tối ưu thêm: gzip để giảm truyền tải, precision thời gian **thô nhất vẫn đủ yêu cầu**, đồng bộ NTP, chuẩn hóa field types để giảm rejected writes, kiểm soát duplicate/replay. Với dữ liệu gửi lại, phải bảo toàn **event timestamp**; không gắn `now()` cho lịch sử chỉ để giảm xung đột.

## 8. Chi phí lưu trữ: retention, Parquet, WAL, object store

InfluxDB 3 dùng cơ chế lưu cột/Parquet và bộ nhớ đệm phục vụ dữ liệu mới, cùng WAL và các tệp metadata. Dung lượng thực phụ thuộc phân phối kiểu dữ liệu, độ lặp của tags, độ nén, partition/file layout, số tables và tần suất snapshot/compaction.

### 8.1. Một bảng ước lượng có giả định rõ ràng

Giả sử workload trên có payload thô **4,608 GB/ngày**. Để minh họa **chỉ số khả dĩ**, giả định trên hệ thống thử nghiệm tỷ lệ **dung lượng Parquet/payload thô = 0,20** (20%) và bỏ qua WAL/metadata/backup:

| Retention | Payload thô tương đương | Dung lượng Parquet ước tính với hệ số 0,20 |
|---|---:|---:|
| 7 ngày | 32,256 GB | **6,4512 GB** |
| 30 ngày | 138,24 GB | **27,648 GB** |
| 90 ngày | 414,72 GB | **82,944 GB** |

**Đây là mô hình toán học minh họa, không phải tỷ lệ nén được InfluxData cam kết.** Dữ liệu có strings ngẫu nhiên, ID dài hoặc schema rất thưa có thể có tỷ lệ hoàn toàn khác. Cần đo **dung lượng thật sau một chu kỳ lưu/compaction** và cộng thêm WAL, catalog, cache, backup, replication/HA và số bản sao môi trường test.

### 8.2. Retention khác giới hạn truy vấn

Retention quy định **dữ liệu được giữ trong bao lâu**. Nó không đảm bảo một query có thể quét toàn bộ khoảng đó.

**InfluxDB 3 Core** được thiết kế ưu tiên truy vấn các khoảng thời gian ngắn; tài liệu query hiện hành mô tả khoảng tương đương **xấp xỉ 72 giờ** theo giới hạn file/query mặc định, kể cả cho dữ liệu cũ. Dữ liệu có thể lưu 30 hoặc 365 ngày nhưng query quá dài có thể vượt giới hạn. **InfluxDB 3 Enterprise** và các tầng được thiết kế cho lịch sử dài có cơ chế khác; phải kiểm tra loại dịch vụ, cấu hình và plan.

Nếu cần báo cáo tháng/quý, có thể:

1. Chọn edition phù hợp cho truy vấn lịch sử.
2. Tạo pipeline **downsample/rollup** ở thời gian thích hợp (5 phút, 1 giờ, ngày), quản lý lại retention của raw/aggregates.
3. Đảm bảo rollup giữ đủ thành phần thống kê: ví dụ tính trung bình hợp nhất theo **SUM và COUNT**, không cộng trung bình ngày đơn giản khi số mẫu không đều.

### 8.3. Chi phí nhiều table trên object storage

Ví dụ 1.000 thiết bị → 1.000 table riêng; mỗi table được flush thành các file nhỏ. Một lần persist có thể tạo nhiều `PUT` đối tượng, tăng overhead request, metadata, listing và file count. Chuyển sang **một table cùng schema với tag `device_id`** thường giảm số table và đơn giản hóa query; mức lợi thực tế phụ thuộc file layout và cách workload phân mảnh.

Đối với object storage, phân tích ít nhất **dung lượng GB-tháng**, **PUT/GET/LIST operations**, **dữ liệu đọc/egress**, **data lifecycle**, **backup và replication**. Đừng chỉ nhìn bảng giá “$/GB” rồi kết luận chi phí lưu trữ.

## 9. Chi phí truy vấn: query count, lượng quét và data out

Một truy vấn:

~~~sql
SELECT temperature_c
FROM sensor_metrics
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC
LIMIT 100;
~~~

thường có phạm vi hẹp hơn:

~~~sql
SELECT *
FROM sensor_metrics
WHERE time >= now() - INTERVAL '90 days';
~~~

**Vì sao?** Query đầu lọc **time + tags** cụ thể, chỉ đọc cột cần thiết, trả kết quả giới hạn. Query sau bao phủ nhiều partitions/files, chọn mọi cột và có thể trả số lượng rows lớn; trên Core còn có thể vượt khoảng truy vấn/file limit.

### 9.1. Những thành phần tạo chi phí truy vấn

| Thành phần | Cơ chế ảnh hưởng |
|---|---|
| Cửa sổ thời gian | Thời gian càng dài, khả năng đọc càng nhiều partitions/Parquet files |
| Filter tags | Chọn đúng dữ liệu, tránh đọc không liên quan; hiệu quả thực tùy layout/pruning |
| Số cột được chọn | `SELECT *` có thể làm tăng bytes xử lý và trả về |
| Số dòng trả về | Tăng network/data out, thời gian render và chi phí truyền |
| Aggregate/window/join | Tăng tính toán, memory và có thể yêu cầu sort |
| Số lần chạy | Dashboard refresh, alerts, export/API clients cùng tạo workload |
| Cache | Có thể giảm đọc lại dữ liệu, nhưng không bảo đảm mọi tầng query được miễn tính phí |

Trong **Cloud Serverless usage-based**, tài liệu pricing tính theo các vector **Data In (MB), Storage (GB-hour), Query count và Data Out (GB)**. **Data Out là lượng kết quả trả về**, không được đồng nhất với toàn bộ số byte query engine đã quét trong nội bộ. Dù byte quét không được liệt kê thành pricing vector riêng trong bảng đó, nó vẫn ảnh hưởng độ trễ/tài nguyên/giới hạn query. **Các sản phẩm Cloud khác có mô hình tính giá khác nhau**.

### 9.2. Dashboard có thể tạo rất nhiều query

Giả sử một dashboard có **10 panels**, được **20 người** xem liên tục **8 giờ mỗi ngày**, mỗi panel chạy **một query mỗi 60 giây**:

\[
Q_{\text{day}}
= 10\times20\times\frac{8\times3600}{60}
= \mathbf{96.000\ queries/day}.
\]

30 ngày tương đương **2.880.000 query operations** nếu không có cache, chia sẻ kết quả, pause khi không xem, batching hoặc cơ chế tối ưu khác. Đây chỉ là **ước lượng số lần gửi query**, không khẳng định tất cả sẽ bị tính tiền như vậy trên mọi dịch vụ.

Để kiểm soát:

- Đặt chu kỳ refresh theo yêu cầu thực (5 giây, 30 giây, 1 phút, 5 phút…) và giới hạn dashboard không có người xem.
- Truy vấn đúng khoảng thời gian, giới hạn row và số cột; dùng tổng hợp phía server thay vì trả toàn bộ raw points để vẽ.
- Dùng rollups/materialization thích hợp cho dashboard lịch sử dài.
- Đo `p50/p95/p99` latency, data out, số file/partitions đọc và số truy vấn theo nhóm người dùng/ứng dụng.
- Rà soát cả **alert queries, scheduled jobs, BI reports, API exports**, không chỉ dashboards.

## 10. Một mô hình ngân sách để quyết định schema

Không nên đưa một con số giá Cloud cố định vào tài liệu kiến trúc rồi dùng cho mọi region/plan. Hãy lập mô hình **tham số**, gắn số từ bill/rate card có hiệu lực:

| Biến | Cách đo | Đơn vị |
|---|---|---|
| `D_in` | Tổng normalized line protocol không nén/đơn vị đo theo hợp đồng | MB/tháng |
| `S_hour` | Tích phân dung lượng lưu theo thời gian (dung lượng bình quân × giờ) | GB-hour/tháng |
| `N_q` | Số query operations hợp lệ theo billing | Queries/tháng |
| `D_out` | Tổng byte kết quả trả về qua API | GB/tháng |
| `P_put` | Số PUT/list/object operations, nếu tự quản lý object store | Operations/tháng |
| `C_compute` | VM/CPU/RAM/IO và nhân công vận hành nếu tự quản lý | Theo hạ tầng |

Với **Cloud Serverless usage-based**, mô hình chi phí sơ bộ:

\[
C_{\text{monthly}}
\approx D_{\text{in}}\cdot r_{\text{in}}
+ S_{\text{hour}}\cdot r_{\text{storage}}
+ N_q\cdot r_q
+ D_{\text{out}}\cdot r_{\text{out}}.
\]

Ở đây `r_*` là đơn giá theo **plan/region/hợp đồng hiện hành**, chưa tính credit/chiết khấu/thuế và các khoản ngoài mô hình. Không suy giá Cloud Serverless để tính cho Enterprise, Cloud Dedicated hoặc InfluxDB 3 Cloud.

Với **Core tự vận hành**, dù không trả license Core, tổng chi phí vẫn có **vCPU, RAM, SSD, object storage, băng thông, sao lưu, vận hành, alerting và thời gian xử lý sự cố**. Tự chạy một node không tự có HA/SLA như một dịch vụ managed.

### 10.1. Hai schema cần so bằng số liệu gì?

Giả sử so hai phương án:

- **A:** Một table `sensor_metrics`, 3 tags, 3 fields, 30 giây/point.
- **B:** Nhiều tables theo từng loại sensor/model, mỗi table có 2 tags, 3 fields, cũng 30 giây/point.

Giữ **cùng dữ liệu, cùng retention, cùng query set và cùng hạ tầng**; đo:

| Phép đo | A | B |
|---|---|---|
| Points/s được chấp nhận | Ghi từ benchmark | Ghi từ benchmark |
| Bytes line protocol/day | Đo | Đo |
| Bytes Parquet/WAL + số file | Đo | Đo |
| `PUT/GET` object operations | Đo | Đo |
| Query p50/p95/p99 latency | Đo cùng time range | Đo cùng time range |
| CPU/RSS/IO khi ingest và query | Đo | Đo |
| Số rows/columns scanned và data out | Đo nếu tool/plan cho phép | Đo |
| Query count theo workload dashboard | Đo | Đo |
| Schema evolution và quản trị | Đánh giá | Đánh giá |

**Kết luận lựa chọn chỉ có giá trị sau benchmark** trên dữ liệu gần sản xuất. Một phương án nhanh cho truy vấn theo device có thể tốn hơn cho báo cáo theo site; hãy cân bằng tỷ trọng truy vấn thật.

## 11. Lab: đo tag cardinality và row count bằng SQL InfluxDB 3 Core

> **Môi trường:** Một instance **InfluxDB 3 Core** đang chạy trên `http://127.0.0.1:8181`; CLI `influxdb3` và token quản trị hợp lệ đã được cấu hình, ví dụ biến môi trường `INFLUXDB3_AUTH_TOKEN`. Không chạy trên database production. Query dùng **SQL**, không dùng Flux. Nếu dùng Enterprise/Cloud, điều chỉnh host, token và workflow tạo database theo tài liệu đúng sản phẩm.

### Bước 1 — Tạo database lab

~~~bash
influxdb3 create database cardinality_lab
~~~

### Bước 2 — Ghi bốn điểm có timestamp hiện tại

Không truyền timestamp để server gắn thời gian nhận cho lab, nên câu query `now() - INTERVAL '1 hour'` có thể nhìn thấy chúng ngay sau khi ghi:

~~~bash
influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hcm,device_id=s17,model=m1 temperature_c=28.6,humidity_pct=61.5'

influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hcm,device_id=s18,model=m1 temperature_c=29.3,humidity_pct=60.2'

influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hn,device_id=s19,model=m2 temperature_c=26.9,humidity_pct=65.4'

influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hcm,device_id=s17,model=m1 temperature_c=28.9,humidity_pct=61.0'
~~~

**Kỳ vọng:** 4 rows, 3 giá trị `device_id`, 2 giá trị `site`, 3 tổ hợp `(site,device_id,model)` trong toàn bộ dữ liệu lab.

### Bước 3 — Đếm rows và tag values trong 1 giờ

~~~bash
influxdb3 query --database cardinality_lab \
  "SELECT
     COUNT(*) AS rows_1h,
     COUNT(DISTINCT device_id) AS devices_1h,
     COUNT(DISTINCT site) AS sites_1h
   FROM sensor_metrics
   WHERE time >= now() - INTERVAL '1 hour'"
~~~

Kết quả mong đợi nếu chỉ có bốn points lab: `rows_1h = 4`, `devices_1h = 3` và `sites_1h = 2`. **Điều này không tự động bằng số series của toàn database**; query chỉ tính những rows và tags xuất hiện trong **một table và khung giờ**.

### Bước 4 — Đếm tổ hợp tags thực sự có dữ liệu

~~~bash
influxdb3 query --database cardinality_lab \
  "SELECT COUNT(*) AS tag_combinations_1h
   FROM (
     SELECT DISTINCT site, device_id, model
     FROM sensor_metrics
     WHERE time >= now() - INTERVAL '1 hour'
   ) AS active_tags"
~~~

Kết quả kỳ vọng là **3**. Đây là **số tổ hợp tag values xuất hiện trong cửa sổ 1 giờ**; không phải truy vấn metadata cardinality toàn đời của series. Trên dữ liệu lớn, `DISTINCT` cũng phải đọc dữ liệu, dùng time filter và tránh chạy query này theo refresh nhanh trên dashboard.

### Bước 5 — Câu query phục vụ dashboard thực tế

~~~bash
influxdb3 query --database cardinality_lab \
  "SELECT time, device_id, temperature_c, humidity_pct
   FROM sensor_metrics
   WHERE time >= now() - INTERVAL '1 hour'
     AND site = 'hcm'
     AND device_id = 's17'
   ORDER BY time DESC
   LIMIT 100"
~~~

Đây là query có mục đích rõ. Trên môi trường production, luôn đặt khung thời gian và chỉ chọn field cần thiết.

### Bước 6 — Quan sát anti-pattern trên giấy

So sánh với thiết kế sau, **không ghi vào lab**:

~~~text
# Table tạo theo device ID: dễ bùng số table và Parquet objects
sensor_s17,site=hcm temperature_c=28.6
sensor_s18,site=hcm temperature_c=29.3

# Cột được tạo theo từng số đo / từng timestamp: schema bùng rộng
sensor_metrics,site=hcm temperature_202501010000=28.6
sensor_metrics,site=hcm temperature_202501010030=28.9
~~~

Chọn field key `temperature_c` ổn định và để thời điểm ở **timestamp**, device ở **tag**. Nếu cần dữ liệu cho hàng triệu thiết bị, tăng lượng tag values bằng thiết bị thực tế còn hợp lý hơn tăng **số lượng table/column theo thiết bị**.

## 12. Telegraf và schema metrics đầu vào

Một pipeline phổ biến là **Telegraf → InfluxDB 3 Core/Enterprise → SQL/Grafana/alerting**. Telegraf giúp thu thập CPU, memory, MQTT/HTTP và sensor metrics, nhưng cấu hình input có thể làm schema phình ra nếu không quản lý tags và metric names.

Ví dụ tối giản cho **Telegraf có plugin `outputs.influxdb_v3`**, gửi CPU host metrics sang database lab v3:

~~~toml
[agent]
  interval = "30s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldinclude = ["usage_user", "usage_system", "usage_idle"]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  database = "cardinality_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Lưu token thật trong environment/secret store; không commit. `fieldinclude` giúp giới hạn các field không cần thiết và giảm payload; **không dùng để thay thế đo workload**. Dữ liệu từ `inputs.cpu` có measurement `cpu`, khác với `sensor_metrics` của lab.

**Lưu ý Prometheus qua Telegraf:** tài liệu InfluxDB 3 cảnh báo cách biểu diễn Prometheus `metric_version = 2` có thể gom rất nhiều metric names thành fields trong một table, tạo schema **wide/sparse**. Với workload Prometheus thích hợp, InfluxData khuyến nghị `metric_version = 1`. Đây là quyết định của **input parser/metric format**, cần thử chính xác plugin/phiên bản trước khi áp dụng; không phải chỉ đổi tên output.

Các kiểm tra vận hành Telegraf cần bổ sung:

1. Tags nào thực sự cần cho truy vấn (`host`, `region`, `site`, `device_id`)? Tag hay field nào vô tình chứa UUID sinh mới ở **mỗi lần thu thập**?
2. Có field keys sinh động theo timestamp, port, process ID hoặc tên metric không?
3. Có nguồn dữ liệu khác nhau gửi vào cùng table nhưng field sets lệch hẳn nhau không?
4. Số points/s, payload bytes/s và điểm ghi lỗi có được theo dõi không?
5. Khi dữ liệu trễ do buffer/retry, timestamp gốc và precision có được bảo toàn không?

## 13. Hiệu năng query và vận hành production

### 13.1. Checklist trước khi duyệt schema

| Kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Query-first | 5 truy vấn quan trọng nhất lọc bằng gì: time, site, device, region? |
| Keys | Có field/table names động, tags trùng fields hay embedded metadata trong một string? |
| Tags | Tags thật sự mô tả nguồn/nhóm? Số tags/point có hợp lý cho primary key? |
| Fields | Kiểu value nhất quán và đầy đủ đơn vị? Có fields thưa không cần thiết? |
| Workload ingest | Points/s bình thường và peak? Bytes/point, batch size, rejection rate? |
| Retention | Raw giữ bao lâu? Có rollups/aggregates khi cần lịch sử dài? |
| Engine/edition | Core, Enterprise hay Serverless? Hạn mức database/table/column/query nào áp dụng? |
| Storage | Parquet + WAL + metadata + backup; PUT/GET/egress và năng lực phục hồi? |
| Query | p95 latency, file count, bytes read, query count, data out? |
| Ngân sách | Chi phí theo plan/region, chủ sở hữu cảnh báo vượt ngưỡng và dự báo tăng trưởng? |

### 13.2. Công thức tăng trưởng cần theo dõi

Đặt `N_0` là số thiết bị ngày đầu, `g` là tỷ lệ tăng số thiết bị mỗi tháng và mỗi thiết bị lấy mẫu với chu kỳ cố định:

\[
N_m = N_0 (1+g)^m
\]

\[
\text{points/month}_m
\approx N_m \times \frac{86400}{\Delta t}
\times \text{days in month}
\times \text{points/sample}.
\]

Nếu 10.000 thiết bị tăng 10%/tháng và giữ chu kỳ 30 giây, sau 12 tháng số thiết bị là khoảng **31.384** (10.000 × 1,1^12), số point/ngày gần gấp **3,14 lần**, ngay cả khi **mỗi thiết bị chỉ có một tag set**. Đây thường là biến ngân sách quan trọng hơn việc tag `site` có thêm một vài giá trị.

### 13.3. Cảnh báo đúng thứ cần cảnh báo

- **Ingest:** HTTP rejected writes, `429`/throttling, schema conflict, points dropped, WAL latency, disk space.
- **Query:** p95/p99 latency, OOM, timeout, file/partition/query limits; theo dõi panels phát sinh quá nhiều truy vấn.
- **Storage:** dung lượng Parquet/WAL, số file nhỏ, compaction/retention, object-store requests/latency, backfill.
- **Schema:** số table, số cột/table, tag keys mới phát sinh, số combinations mới tăng đột biến, số field trống.
- **Chi phí:** Data In, Storage GB-hours, Query count, Data Out, egress và license/VM/backup theo đúng sản phẩm.

Một tag value cardinality tăng bất thường có thể là dấu hiệu bug (mỗi mẫu tạo `request_id` mới) hoặc chỉ là tăng thiết bị thật. **Cần quy chiếu với số điểm, payload và ý nghĩa nghiệp vụ** trước khi coi đó là sự cố hiệu năng.

## 14. Tình huống thực tế và bài tập tự đánh giá

### Tình huống A — 1 triệu thiết bị IoT, mỗi thiết bị một `device_id` tag

“1 triệu tag values có phải không được dùng InfluxDB 3?”

**Không có lệnh cấm như vậy.** InfluxDB 3 hỗ trợ cardinality rất cao. Cần đánh giá **1 triệu × tần suất lấy mẫu × bytes mỗi point**, retention, query workload, index/sort và edition phù hợp. Nếu 1 triệu thiết bị gửi mỗi 5 giây, số points/day khổng lồ có thể là vấn đề lớn hơn con số tag values. Tạo table theo từng thiết bị còn dễ chạm table limits hơn.

### Tình huống B — Dashboard chủ yếu xem theo `site`, ít khi xem theo `device_id`

“Có nên gộp site và device vào một tag `identity`?”

**Không nên chỉ để giảm số tag keys.** `identity=vn-hcm-s17` làm truy vấn theo site khó hơn, thường phải dùng LIKE/regex; nên giữ `site` và `device_id` độc lập. Đánh giá thứ tự tag trên lần ghi đầu tiên và kiểm chứng hiệu năng.

### Tình huống C — Một table 300 columns, chuyển từ Core sang Cloud Serverless

“Cùng engine v3 có nghĩa di chuyển trực tiếp được?”

**Không.** Cloud Serverless có column limit riêng; schema 300 columns có thể ghi trong Core với mức 500 nhưng vượt mức 200 trên Serverless theo tài liệu được dẫn. Cần chia table hợp lý, chuẩn hóa fields và kiểm tra quotas cùng backfill trước khi chuyển.

### Tình huống D — 50 dashboard panels refresh liên tục

“Thêm cache hay giảm tag cardinality sẽ tiết kiệm chi phí hơn?”

**Chưa đủ dữ liệu để kết luận.** Ước tính query count từ panel × viewer × cadence, đo data out và latency. Giảm refresh/giới hạn SELECT/rollup có thể tác động trực tiếp vào query count và bytes; giảm một tag không dùng trong query chưa chắc giải quyết được vấn đề.

### Bài tập 1 — Tính point volume

Có 5.000 cảm biến, mỗi 15 giây một point chứa 4 fields. Hỏi points/day và field observations/day?

**Đáp án:**

~~~text
samples_per_day_per_device = 86400 / 15 = 5760
points_per_day = 5000 * 5760 = 28,800,000
field_observations_per_day = 28,800,000 * 4 = 115,200,000
~~~

Không tự suy ra cardinality = 115,2 triệu: nếu mỗi device có một tag set cố định, chỉ có khoảng 5.000 tag sets trong table.

### Bài tập 2 — So schema

Phương án X có 10.000 devices là 10.000 tables; phương án Y có một `sensor_metrics` table với tag `device_id`. Khi nào X nên bị loại?

**Đáp án gợi ý:** Trên Core có table limit tổng 2.000 nên X vượt giới hạn này. Ngay cả edition có limit cao hơn, số file/PUT và quản trị nhiều tables có thể bất lợi. Y phù hợp khi tất cả devices cùng schema; nếu khác loại sensor hoàn toàn, phân chia theo **loại dữ liệu** thay vì theo từng ID.

### Bài tập 3 — Lý giải con số cardinality sai

Có 1.000 devices thuộc 20 sites, mỗi device chỉ ở một site. Một người tính 20 × 1.000 = 20.000 series. Điều gì sai?

**Đáp án:** Hai tag không độc lập. Cần đếm **tổ hợp thực sự** `(site, device_id)`; có thể chỉ là **1.000**, không phải 20.000. Hãy dùng `SELECT DISTINCT site, device_id` trong phạm vi dữ liệu cần đo.

### Bài tập 4 — Chọn biến tối ưu

Workload có 10 tags, mỗi tag ít giá trị nhưng table chứa 450 cột phần lớn NULL; query `SELECT *` mất nhiều giây. Có phải “cardinality quá cao”?

**Đáp án:** Chưa chắc. Đây là dấu hiệu **wide/sparse schema** và query đọc quá nhiều cột. Nên tách các loại số đo vào tables đồng nhất, chỉ chọn các cột cần thiết, đo latency/file layout trước và sau; giảm tag value cardinality có thể không thay đổi nguyên nhân.

## 15. Kết luận và nguồn tham khảo

**Sáu nguyên tắc nên giữ khi thiết kế InfluxDB 3:**

1. **Đếm đúng thứ đang đếm:** tag value, tag set, series, row, field, table và Parquet file là các đại lượng khác nhau.
2. **High-cardinality tags không còn là vấn đề index mặc định của TSM**, nhưng bytes, tần suất ingest, primary key, schema width/sparsity, query và quota vẫn là giới hạn thực.
3. **Thiết kế theo truy vấn:** time range + tags có nghĩa, chỉ chọn cột cần thiết; không nhét ID vào tên table/field.
4. **Giữ schema đồng nhất:** ít field/tag keys không cần thiết, type đúng, gộp các đại lượng cùng timestamp khi nghiệp vụ cho phép.
5. **Ước lượng chi phí bằng số đo:** points/s, bytes/day, retention, Parquet/WAL/object operations, query count và data out.
6. **Phân biệt edition:** Core, Enterprise và từng Cloud service có giới hạn, API và mô hình thanh toán khác nhau.

### Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Core — Schema design, cardinality, primary key, tag order, wide/sparse schemas](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
2. [InfluxDB 3 Core — Tối ưu batch writes, gzip, timestamp precision và schema conflicts](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
3. [InfluxDB 3 Core — Hạn mức database/table/column và tradeoff số table với object-store PUT](https://docs.influxdata.com/influxdb3/core/admin/databases/).
4. [InfluxDB 3 Core — Query SQL/InfluxQL và giới hạn khoảng truy vấn](https://docs.influxdata.com/influxdb3/core/get-started/query/).
5. [InfluxDB 3 Core — Cấu hình và query file limit](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
6. [InfluxDB 3 Enterprise — Schema design](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/).
7. [InfluxDB Cloud Serverless — Limits & quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
8. [InfluxDB Cloud Serverless — Pricing vectors](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/pricing-plans/).
9. [InfluxDB OSS v2 — Data elements, series keys](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/) và [High-cardinality/TSM](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
10. [Telegraf — Configuration, inputs, outputs và xử lý metrics](https://docs.influxdata.com/telegraf/v1/configuration/).

**Điểm chốt:** Không tối ưu InfluxDB 3 chỉ bằng cách “giảm số series”. Một schema tiết kiệm là schema có **cấu trúc gọn, các point đúng nghĩa, tốc độ ghi phù hợp, retention có chủ đích và queries thật sự cần thiết** — được xác nhận bằng benchmark và số liệu vận hành của hệ thống đang dùng.
