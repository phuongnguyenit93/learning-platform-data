# Tác động của cardinality, shard duration và dữ liệu sai thứ tự

> **Chương:** Bộ máy TSM (1.x/2.x). **Phạm vi:** hiểu cách số lượng series, thời lượng shard group và thứ tự timestamp tác động đến RAM, index, đường ghi WAL/cache, TSM compaction và truy vấn trong InfluxDB 1.x/2.x. Ví dụ dùng measurement **env_sensor**, tag **site**/**device_id**/**firmware**, field **temperature_c** và **humidity_pct**.

TSM được thiết kế để ghi dữ liệu time-series nhanh, sau đó tổ chức và nén dữ liệu thành các file tối ưu cho đọc. Hiệu năng của engine không chỉ phụ thuộc số point mỗi giây. Một workload có cùng số point nhưng tạo hàng triệu tổ hợp tag khác nhau, chia dữ liệu thành quá nhiều shard group hoặc thường xuyên ghi timestamp cũ có thể tiêu tốn RAM, tăng chi phí index và làm compaction phải xử lý nhiều công việc hơn.

Ba yếu tố trong bài liên hệ với nhau:

- **Series cardinality** quyết định quy mô index và số series mà truy vấn phải xét.
- **Shard group duration** quyết định dữ liệu được chia thành bao nhiêu đơn vị thời gian, ảnh hưởng quản lý retention, index theo shard và phạm vi backfill.
- **Out-of-order writes** làm dữ liệu mới được ghi vào vùng thời gian cũ, có thể chạm shard đã nguội và làm TSM files chứa các khoảng thời gian chồng lấn cần được hợp nhất.

Hiểu từng yếu tố giúp chọn schema, retention/shard duration và cách nạp dữ liệu phù hợp thay vì chỉ tăng RAM hoặc tăng số compaction thread khi hệ thống bắt đầu chậm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích series cardinality và cách measurement, tag set, field key tạo thành các series key.
2. Nhận biết tag có giá trị thay đổi liên tục và cách chúng làm cardinality tăng.
3. Phân biệt index in-memory và TSI trong các phiên bản InfluxDB 1.x; hiểu TSI trong InfluxDB 2.x.
4. Đo cardinality bằng InfluxQL, Flux hoặc công cụ inspect phù hợp.
5. Giải thích shard, shard group và shard group duration.
6. Đọc các giá trị shard duration mặc định theo retention period ở InfluxDB 1.x/2.x.
7. Phân tích trade-off giữa shard ngắn và shard dài.
8. Hiểu đường ghi WAL → cache → TSM và vai trò của compaction.
9. Giải thích vì sao ghi point có timestamp cũ không giống với ghi point theo thứ tự thời gian tăng dần.
10. Nhận biết ảnh hưởng của backfill vào shard cũ và cách lập kế hoạch nạp dữ liệu lịch sử.
11. Chẩn đoán các dấu hiệu high cardinality, shard quá nhỏ hoặc out-of-order write quá nhiều.
12. Đề xuất thay đổi schema và vận hành dựa trên số đo thực tế.

## 2. TSM engine lưu dữ liệu như thế nào?

InfluxDB 1.x và InfluxDB OSS 2.x sử dụng TSM (Time-Structured Merge Tree) làm định dạng lưu trữ time-series. TSM có tư tưởng gần với LSM tree: ưu tiên ghi bền vững nhanh, sau đó hợp nhất dữ liệu thành các file đọc hiệu quả hơn.

Đường ghi khái quát:

```text
Client / Telegraf
      |
      v
Line Protocol write
      |
      v
WAL (Write Ahead Log) ----> xác nhận ghi bền vững
      |
      v
In-memory cache
      |
      | snapshot / flush
      v
TSM level files
      |
      | background compaction
      v
TSM files đã hợp nhất, nén và tối ưu cho đọc
```

Các thành phần có vai trò khác nhau:

| Thành phần | Vai trò | Ảnh hưởng vận hành |
|---|---|---|
| WAL | Ghi log dữ liệu mới để có thể phục hồi sau sự cố | Ghi bền vững, dùng I/O tuần tự |
| Cache | Giữ bản dữ liệu mới trong RAM, có thể được query cùng TSM | Tốn RAM; có ngưỡng snapshot và backpressure |
| TSM files | File bất biến chứa series data đã nén, sắp theo key/time | Là dữ liệu lưu trữ chính trên đĩa |
| Compactor | Snapshot cache, hợp nhất TSM files, tối ưu block/index và compression | Dùng CPU, RAM và disk I/O |
| Index | Tra cứu measurement, tag và series key | Ảnh hưởng RAM, metadata query và tốc độ lọc |

Một point được xác nhận ghi sau khi WAL đã lưu theo cơ chế của engine và cache được cập nhật. Cache có thể được truy vấn cùng các TSM files. Khi dữ liệu được snapshot xuống TSM, WAL segment tương ứng mới có thể được giải phóng. Compaction tiếp tục hợp nhất các file nhỏ thành các file có tổ chức tốt hơn.

TSM không có nghĩa mọi dữ liệu phải được ghi theo thứ tự timestamp tăng dần. Engine vẫn có thể nhận timestamp cũ. Tuy nhiên, ghi cũ có thể làm một shard đã nguội hoạt động trở lại, khiến các block thời gian chồng lấn giữa cache/TSM files và tạo thêm công việc compaction.

## 3. Series cardinality là gì?

### 3.1 Series và series key

Một series là nhóm dữ liệu được nhận diện bởi measurement và tag set. Trong cách mô tả series key của InfluxDB 1.x/2.x, field key cũng tham gia định danh key lưu trữ:

```text
series key = measurement + complete tag set + field key
```

Ví dụ:

```text
env_sensor,site=hcm,device_id=s-01 temperature_c
env_sensor,site=hcm,device_id=s-01 humidity_pct
env_sensor,site=hcm,device_id=s-02 temperature_c
```

Hai field của cùng một point có thể có chung measurement và tag set nhưng là hai field key khác nhau trong series key. Tài liệu InfluxDB định nghĩa series cardinality bằng số tổ hợp duy nhất của database/bucket, measurement, tag set và field key. Khi đọc số cardinality từ một công cụ, hãy dùng đúng định nghĩa của công cụ đó; đừng nhầm số tag values với số series.

### 3.2 Cardinality tăng theo tổ hợp tag

Giả sử measurement **env_sensor** có:

- 8 site.
- 120 device_id trong mỗi site.
- 3 firmware version đang xuất hiện ở mỗi thiết bị.
- 2 field key: temperature_c và humidity_pct.

Số tổ hợp tiềm năng theo ví dụ đơn giản:

```text
8 site × 120 device_id × 3 firmware × 2 field keys
= 5,760 series keys
```

Đây là ước lượng trên giả định mọi tổ hợp đều tồn tại. Cardinality thực tế cần đếm tổ hợp được ghi. Các tag phụ thuộc nhau có thể làm phép nhân đơn giản ước lượng cao hơn thực tế: ví dụ mỗi device_id chỉ thuộc một site và một firmware tại một thời điểm, nên không phải mọi kết hợp site/device/firmware đều xuất hiện.

### 3.3 Tag có giá trị gần như duy nhất tạo cardinality cao

Một tag phù hợp thường có số giá trị hữu hạn và ổn định: site, region, environment, device type hoặc service name. Tag dễ gây cardinality cao gồm:

- request_id, trace_id, transaction_id.
- email hoặc user_id có hàng triệu giá trị.
- timestamp, UUID hoặc chuỗi ngẫu nhiên.
- log message hoặc URL có query string/ID động.
- container_id/process_id thay đổi liên tục trong môi trường có vòng đời ngắn.

Nếu mỗi request tạo một tag request_id riêng, mỗi request có thể tạo thêm một tổ hợp series mới. Dữ liệu vẫn ghi được trong một thời gian, nhưng index phải theo dõi các series đó và chi phí có thể tăng nhanh theo thời gian.

## 4. Vì sao high cardinality làm hệ thống chậm?

### 4.1 RAM và index

InfluxDB cần index measurement/tag/series để tìm dữ liệu theo điều kiện truy vấn. Khi số series tăng, metadata và cấu trúc index cũng tăng. Với index in-memory, RAM dành cho index có thể trở thành giới hạn chính; máy chủ có thể thiếu RAM hoặc bị OOM.

### 4.2 Chi phí ghi

Một write batch chứa nhiều tổ hợp tag mới buộc engine phải tạo series/index entries mới. Workload tạo series liên tục có thể làm index update và metadata management tốn CPU/RAM hơn workload ghi thêm point vào các series đã tồn tại.

### 4.3 Chi phí đọc

Truy vấn theo measurement rộng hoặc metadata query có thể phải xét nhiều series key. Cardinality lớn làm tăng công việc lập tập series phù hợp trước khi đọc các block dữ liệu. TSI giúp index quy mô lớn hơn nhưng không làm chi phí truy vấn biến mất: nếu query cần đọc hàng triệu series thì engine vẫn phải tìm và xử lý chúng.

### 4.4 Startup và quản trị

Index lớn cần thời gian và I/O để mở, phục hồi hoặc compact. Các thao tác xóa series/measurement cũng có thể tốn CPU và kích hoạt TSM compaction. Không nên xem DROP SERIES như cách dọn dẹp định kỳ rẻ tiền.

## 5. Thiết kế schema để kiểm soát cardinality

InfluxDB index measurement và tag; field values không được index. Vì vậy tag phù hợp với metadata thường dùng để lọc/nhóm, còn field phù hợp với số đo và giá trị thay đổi theo từng point.

### 5.1 Ví dụ schema nên dùng

```text
env_sensor,site=hcm,device_id=s-01,device_type=thermometer temperature_c=28.4,humidity_pct=65.2 1796647200000000000
env_sensor,site=hcm,device_id=s-02,device_type=thermometer temperature_c=29.0,humidity_pct=61.0 1796647200000000000
```

Các tag mô tả thiết bị và vị trí. Field giữ số đo. Cách này giúp lọc nhanh theo site/device mà không tạo một series mới cho mỗi giá trị nhiệt độ.

### 5.2 Ví dụ schema dễ gây nổ cardinality

```text
http_request,host=api-01,request_id=8f3a... duration_ms=42.1 1796647200000000000
http_request,host=api-01,request_id=91bd... duration_ms=31.8 1796647200000000001
```

Nếu request_id khác nhau ở hầu hết mọi point, tag này tạo ra số series tăng gần theo số request. Nếu request_id chỉ dùng để điều tra một giao dịch cụ thể, hãy cân nhắc lưu nó dưới dạng field string hoặc chuyển chi tiết giao dịch sang hệ thống log/tracing chuyên dụng. Field không được index như tag, nên truy vấn theo field có thể phải scan các point trong time range; cần chọn theo cách dữ liệu được truy vấn thực tế.

### 5.3 Chuẩn hóa giá trị động

Không ghi URL như **/users/12345/orders/98765** thành tag route. Chuẩn hóa thành **/users/:user_id/orders/:order_id** nếu mục đích là phân nhóm theo endpoint. Không ghi log message đầy đủ vào tag; giữ message trong field hoặc hệ thống log.

### 5.4 Không mã hóa thuộc tính vào measurement hoặc field key

Tránh tạo measurement như **cpu_host01**, **cpu_host02** hoặc field key như **temperature_device_s01** cho từng thiết bị. Dùng một measurement ổn định và tag riêng giúp query dễ hơn, giảm số measurement/key phát sinh và dễ quản lý schema.

## 6. Đo cardinality và tìm tag gây tăng

Không tối ưu bằng phỏng đoán. Đo cardinality tổng, sau đó tìm tag key có số giá trị duy nhất tăng nhanh.

### 6.1 InfluxQL: ước lượng và đếm chính xác

Trong InfluxDB 1.x và InfluxDB 2.x khi dùng InfluxQL, có thể dùng:

```sql
-- Ước lượng series cardinality cho database hiện tại
SHOW SERIES CARDINALITY;

-- Đếm chính xác; có thể tốn kém trên database cardinality cao
SHOW SERIES EXACT CARDINALITY ON telemetry;

-- Ước lượng số giá trị của từng tag key
SHOW TAG VALUES CARDINALITY;

-- Kiểm tra cardinality của một tag cụ thể
SHOW TAG VALUES CARDINALITY
WITH KEY = "request_id";
```

Lệnh ước lượng dùng sketch và thường phù hợp để giám sát. Lệnh exact đếm trực tiếp dữ liệu/index và có thể tốn tài nguyên khi cardinality lớn. Một số dạng lọc theo time trong SHOW CARDINALITY chỉ hoạt động khi TSI được bật; không giả định mọi điều kiện WHERE đều được hỗ trợ.

### 6.2 Flux trong InfluxDB 2.x

Flux cung cấp **influxdb.cardinality()** để đếm cardinality theo bucket và khoảng thời gian:

```flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "telemetry",
  start: -30d
)
```

Có thể lọc theo measurement bằng predicate:

```flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "telemetry",
  start: -30d,
  predicate: (r) => r._measurement == "env_sensor"
)
```

Hàm này có time bounds; kết quả phản ánh dữ liệu khớp điều kiện trong khoảng chọn. Nó không đồng nghĩa với tổng cardinality toàn bộ lịch sử bucket nếu start chỉ là 30 ngày.

### 6.3 Đếm tag values để tìm thủ phạm

Khi cardinality tổng tăng, dùng **schema.tagKeys()** và **schema.tagValues()** trong Flux để xác định tag có nhiều giá trị nhất. Trên dataset rất lớn, truy vấn đếm mọi tag có thể tốn tài nguyên hoặc timeout; chạy từng tag key và so sánh xu hướng theo thời gian.

### 6.4 Công cụ inspect của InfluxDB 2.x

**influxd inspect report-db** có thể báo cardinality theo bucket/measurement và thêm thống kê tag/field với tùy chọn chi tiết. Công cụ này đọc data directory; chạy trên đúng máy và đường dẫn dữ liệu, ưu tiên trong cửa sổ bảo trì nếu phân tích exact trên dataset lớn.

## 7. In-memory index và TSI theo phiên bản

TSM là định dạng dữ liệu; **inmem** và **TSI** là cách tổ chức index. Chuyển sang TSI không thay TSM thành một storage engine khác.

| Phiên bản | Index thường gặp | Ý nghĩa |
|---|---|---|
| InfluxDB 1.0–1.2 | In-memory index | Series metadata giữ trong RAM |
| InfluxDB 1.3–1.11 | Inmem hoặc TSI tùy cấu hình/phiên bản | TSI được giới thiệu ở 1.3; trong nhiều cấu hình 1.x, inmem vẫn là mặc định |
| InfluxDB 2.x OSS | TSI-based index | Index quản lý series trên đĩa và dùng page cache/in-memory structures |
| InfluxDB Enterprise 1.x | Có thể dùng TSI trên data nodes | Cần tuân thủ quy trình chuyển đổi cluster của phiên bản |

### 7.1 In-memory index

Index in-memory giữ metadata series trong RAM. Cách này có thể đủ cho database nhỏ, schema ổn định và số series thấp. Khi cardinality tăng, RAM dành cho index tăng theo; giới hạn thực tế phụ thuộc phần cứng và workload.

Trong cấu hình InfluxDB 1.x, hai giới hạn liên quan đến inmem là:

- **max-series-per-database**: mặc định 1.000.000 series mỗi database.
- **max-values-per-tag**: mặc định 100.000 giá trị cho mỗi tag key.

Các giới hạn này áp dụng cho in-memory index. Khi vượt ngưỡng, write tạo series/tag value mới có thể bị từ chối hoặc trả partial write. Không nên tăng vô hạn hoặc đặt về 0 chỉ để che vấn đề schema; cần xem cardinality và index type trước.

### 7.2 TSI — Time Series Index

TSI chuyển phần index sang cấu trúc file trên đĩa và dùng page cache của hệ điều hành để giữ phần nóng trong RAM. TSI gồm index theo shard, partition, LogFile và IndexFile; một SeriesFile lưu series key chung ở phạm vi database. Các file index được compact để giảm số lần merge khi đọc.

TSI giảm giới hạn do phải giữ toàn bộ series index trong RAM, nhưng không làm cardinality trở nên miễn phí. Nhiều series vẫn làm tăng metadata trên đĩa, page-cache pressure, chi phí truy vấn và công việc compaction index.

### 7.3 Chuyển đổi trong InfluxDB 1.x

Ở InfluxDB 1.x, TSI được bật qua cấu hình **index-version = "tsi1"** trong section **[data]**. Với shard đã tồn tại, chuyển đổi cần build lại index bằng công cụ **influx_inspect buildtsi** theo đúng hướng dẫn của phiên bản. Đây là thao tác quản trị trên data directory, cần backup, quyền file phù hợp và kế hoạch restart/maintenance. Không xóa thư mục index hoặc chạy buildtsi tùy tiện trên node đang phục vụ production.

InfluxDB 1.11.x khuyến nghị TSI cho phần lớn workload production/high-cardinality, trong khi inmem phù hợp dataset nhỏ hoặc môi trường tạm. Kiểm tra chính xác bản 1.x đang chạy trước khi áp dụng hướng dẫn chuyển index.

### 7.4 InfluxDB 2.x

InfluxDB OSS 2.x tiếp tục dùng TSM cho data files và TSI cho series index. Công cụ **influxd inspect** có thể kiểm tra hoặc rebuild TSI khi cần xử lý index hỏng/không đồng bộ. Không mang nguyên cấu hình **index-version** của 1.x sang 2.x; cách quản lý index và đường dẫn dữ liệu khác nhau.

## 8. Shard, shard group và shard duration

### 8.1 Shard group là vùng thời gian

InfluxDB chia dữ liệu theo thời gian. Một **shard group** thuộc database/retention policy ở InfluxDB 1.x hoặc bucket ở InfluxDB 2.x, và bao phủ một khoảng thời gian cố định. Một **shard** chứa các series trong vùng thời gian đó cùng một hoặc nhiều TSM files.

Trong InfluxDB OSS, một shard group thường chứa một shard. Trong InfluxDB Enterprise 1.x cluster, một shard group có thể chứa nhiều shard được phân phối trên các data node.

### 8.2 Shard group duration quyết định điều gì?

Shard group duration là độ dài thời gian mỗi shard group bao phủ. Nó quyết định tần suất tạo shard group mới và kích thước vùng dữ liệu được quản lý cùng nhau.

Ví dụ retention 30 ngày và shard group duration 1 ngày sẽ tạo xấp xỉ 30 vùng thời gian đang còn hiệu lực, cộng phần group liên quan đến biên retention tùy thời điểm enforcement. Nếu duration 7 ngày, số group ít hơn nhưng mỗi group bao phủ vùng thời gian rộng hơn.

### 8.3 Giá trị mặc định theo retention period

InfluxDB 1.x xác định default shard duration theo retention policy tại thời điểm tạo RP. InfluxDB 2.x chọn shard group duration theo retention period của bucket. Bảng mặc định được tài liệu hai thế hệ công bố:

| Retention period | Default shard group duration |
|---|---:|
| Nhỏ hơn 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Lớn hơn 6 tháng | 7 ngày |

Đây là default, không phải khuyến nghị bắt buộc cho mọi workload. Có thể cấu hình shard duration riêng theo RP/bucket, nhưng shard group duration phải phù hợp với retention period và giới hạn của phiên bản.

## 9. Shard ngắn và shard dài: trade-off

| Yếu tố | Shard duration ngắn | Shard duration dài |
|---|---|---|
| Số shard group | Nhiều hơn | Ít hơn |
| Metadata/index theo shard | Nhiều đơn vị cần quản lý hơn | Ít đơn vị hơn |
| Retention deletion | Granularity mịn hơn | Dữ liệu có thể được giữ lâu hơn một phần shard |
| Incremental backup | Có thể chia vùng nhỏ hơn | Mỗi vùng backup lớn hơn |
| Compression | Ít dữ liệu hơn mỗi group; có thể giảm hiệu quả tổng thể | Nhiều dữ liệu cùng vùng, có thể nén hiệu quả hơn |
| Query theo time range | Dễ loại bỏ nhiều group ngoài range | Ít group hơn nhưng group được chọn có thể lớn |
| Backfill lịch sử | Có thể phải mở nhiều group nhỏ | Ít group hơn nhưng mỗi group lớn hơn |

### 9.1 Shard ngắn có lợi khi nào?

Shard duration ngắn giúp retention enforcement và incremental backup thao tác trên vùng nhỏ hơn. Nó cũng hữu ích khi workload thường truy vấn schema/time range rất ngắn và cần giới hạn phạm vi shard. Đổi lại, quá nhiều shard group làm tăng metadata, file/index cần mở và overhead quản trị.

### 9.2 Shard dài có lợi khi nào?

Shard dài giảm số shard group và có thể cải thiện compression/query trong một số workload bằng cách giữ nhiều dữ liệu cùng một đơn vị logic. Với instance throughput cao hoặc retention dài, shard dài có thể giảm overhead. Đổi lại, retention deletion thô hơn và backfill vào vùng lịch sử có thể kích hoạt công việc trên các shard lớn hơn.

### 9.3 Retention xóa theo shard group

InfluxDB không xóa từng point chỉ vì timestamp point vừa vượt retention boundary; retention enforcement loại bỏ shard group khi điều kiện thời gian của group thỏa quy tắc xóa. Do đó dữ liệu có thể còn tồn tại lâu hơn retention period tối đa gần bằng phần shard group chưa đủ điều kiện xóa. Shard duration càng dài, độ hạt của retention càng thô.

### 9.4 Hướng dẫn chọn duration từ tài liệu 1.x

Tài liệu InfluxDB 1.x đưa ra một số gợi ý cho workload throughput cao/instance chạy lâu:

| RP duration | Shard group duration tham khảo |
|---|---:|
| Tối đa 1 ngày | 6 giờ |
| Trên 1 ngày đến 7 ngày | 1 ngày |
| Trên 7 ngày đến 3 tháng | 7 ngày |
| Trên 3 tháng | 30 ngày |
| Infinite | 52 tuần hoặc dài hơn |

Đây là điểm bắt đầu để benchmark, không thay thế đo thực tế. Tài liệu còn gợi ý shard group có thể dài khoảng gấp đôi time range của query thường dùng, chứa trên 100.000 points mỗi group và trên 1.000 points mỗi series. Không ép dữ liệu thưa vào shard dài chỉ để đạt số điểm này.

## 10. Cardinality và shard duration tương tác ra sao?

Cardinality và shard duration là hai trục khác nhau:

- Cardinality tăng số series/tag combinations mà index phải quản lý.
- Shard duration quyết định số vùng thời gian mà engine chia dữ liệu thành.

TSI duy trì index theo shard và một SeriesFile dùng chung trong database; in-memory index của InfluxDB 1.x được chia sẻ qua các shard. Vì vậy shard duration ngắn hơn không tự làm giảm cardinality của schema. Nó chỉ thay đổi cách cardinality phân bố qua nhiều shard/index và số đơn vị metadata cần quản lý.

Một bucket có 500.000 series và 365 shard group không trở thành workload cardinality thấp chỉ vì mỗi shard có ít điểm. Ngược lại, shard group rất dài không làm biến mất số series key. Cần tối ưu cả schema lẫn cấu trúc thời gian.

## 11. Dữ liệu sai thứ tự và timestamp cũ

### 11.1 Out-of-order là gì?

Một point được gọi là out-of-order theo góc nhìn ingest khi timestamp của nó cũ hơn các point đã nhận trước đó. Ví dụ agent đã gửi dữ liệu tới 10:20 nhưng sau đó gửi bù một mẫu có timestamp 10:03.

Điều này có thể xảy ra do:

- Telegraf hoặc ứng dụng buffer khi mất mạng rồi flush lại.
- Thiết bị offline và gửi dữ liệu lưu cục bộ.
- Backfill dữ liệu lịch sử.
- Nhiều producer gửi batch không đồng bộ.
- Đồng hồ thiết bị lệch hoặc timestamp được tạo sai ở client.

Out-of-order không đồng nghĩa dữ liệu sai. Timestamp event-time cũ có thể hoàn toàn đúng; vấn đề là đường ghi và storage engine phải xử lý point thuộc vùng thời gian đã được ghi/compaction trước đó.

### 11.2 TSM vẫn nhận point có timestamp cũ

TSM sắp xếp field values theo series key và timestamp trong các block/file. Point mới có timestamp cũ vẫn có thể được ghi qua WAL/cache. Nếu point cập nhật một khóa đã có trong TSM file, query engine có thể phải hợp nhất giá trị từ cache và các TSM files; trong InfluxDB 1.x, write mới hơn cho cùng point có thể được ưu tiên ở query time.

Không nên suy ra rằng TSM yêu cầu mọi write phải tăng timestamp nghiêm ngặt. Tuy nhiên, nhiều write rải rác vào các vùng cũ làm tăng khả năng TSM files có time ranges chồng lấn và khiến compaction phải hợp nhất thêm dữ liệu.

### 11.3 Ghi lại một point đã tồn tại

Trong InfluxDB 1.x/2.x, point identity dựa trên measurement, tag set và timestamp; field set của point được hợp nhất khi ghi trùng khóa. Field trùng tên được cập nhật theo giá trị ghi mới trong hành vi ghi của TSM engine. Nếu lần ghi sau bỏ một field cũ, đừng giả định field đó tự bị xóa.

Điều này quan trọng với backfill: cùng một timestamp nhưng đổi tag set sẽ tạo series khác; cùng measurement/tag set/timestamp và field key sẽ cập nhật giá trị point theo cơ chế merge. Hãy giữ timestamp và tag set ổn định nếu mục đích là sửa một point.

## 12. Out-of-order write tác động lên WAL, cache và compaction

### 12.1 Trong cùng shard đang nóng

Point cũ nhưng vẫn thuộc shard hiện đang mở có thể được ghi vào WAL/cache như write bình thường. Query đọc dữ liệu phải kết hợp cache với TSM files. Nếu timestamp nằm trong vùng đã có block TSM, các nguồn dữ liệu có thể chồng lấn thời gian; engine phải chọn đúng giá trị theo quy tắc precedence.

Một vài point đến muộn không nhất thiết gây sự cố. Tác động phụ thuộc số lượng, độ phân tán thời gian, số series bị chạm và tốc độ compaction.

### 12.2 Ghi vào shard đã nguội

Khi timestamp thuộc shard group cũ đã được compaction, InfluxDB phải ghi vào shard lịch sử. Tài liệu InfluxDB 2.x mô tả shard backfill được mở/uncompact trước khi ghi; sau khi backfill hoàn tất, shard được compact lại.

Nếu dữ liệu đến muộn liên tục, shard lịch sử có thể không có đủ thời gian trở lại trạng thái cold để full compaction hoàn tất. Engine phải duy trì thêm các file/index và xử lý các khoảng thời gian chồng lấn lâu hơn.

### 12.3 Chi phí đọc và ghi tăng

Out-of-order nhiều có thể dẫn đến:

- Nhiều TSM files chứa block cho cùng series với time ranges chồng lấn.
- Query phải kiểm tra nhiều index/file và hợp nhất block trước khi trả kết quả.
- Compaction cần đọc/ghi lại dữ liệu để tổ chức các block theo series/time.
- Disk I/O, CPU và compaction backlog tăng.
- Compression có thể kém hiệu quả hơn khi dữ liệu bị chia nhỏ qua nhiều file trước khi compaction hợp nhất.

Không phải mọi out-of-order point đều làm compression giảm hoặc query chậm rõ rệt. Đây là tác động có thể xuất hiện khi lượng late write đủ lớn hoặc liên tục; cần quan sát file count, compaction và latency trước khi kết luận.

## 13. Shard duration ảnh hưởng backfill như thế nào?

### 13.1 Backfill tạo nhiều shard group

InfluxDB 2.x pre-create shard cho vùng thời gian tương lai, không pre-create shard cho vùng lịch sử. Khi backfill một khoảng thời gian dài trong quá khứ, engine tạo các shard lịch sử cần thiết. Ghi đồng thời vào hàng trăm/hàng nghìn shard có thể làm throughput giảm và tăng memory pressure.

### 13.2 Shard duration ngắn

Với duration ngắn, một đợt backfill 90 ngày có thể chạm rất nhiều shard group. Mỗi group cần được mở và quản lý; compaction/index work cũng bị phân tán. Lợi ích retention mịn hơn có thể bị đánh đổi bằng chi phí backfill và quản trị.

### 13.3 Shard duration dài

Với duration dài, cùng một backfill chạm ít shard group hơn. Tuy nhiên, mỗi shard lịch sử có thể chứa nhiều series/points hơn, nên việc uncompact/recompact một shard lớn có thể kéo dài và dùng nhiều I/O. Không có quy tắc “càng dài càng nhanh” cho mọi workload.

### 13.4 Lưu ý retention khi ghi lịch sử

InfluxDB 2.x chỉ xóa cold shards. Nếu backfill dữ liệu có timestamp đã nằm ngoài retention period, shard lịch sử có thể tồn tại trong lúc còn đang được ghi; khi shard trở lại cold, retention enforcement mới có thể xóa shard group đủ điều kiện. Không dùng backfill ngoài retention như cách lưu trữ lâu dài.

## 14. Ví dụ kết hợp ba yếu tố

Giả sử hệ thống giám sát có:

- 15.000 host.
- Mỗi host có 8 loại metric.
- Tag **host** ổn định, tag **region** có 5 giá trị.
- Một tag **process_id** thay đổi theo từng lần khởi động.
- Telegraf gửi mỗi 10 giây, nhưng một số máy offline 2 giờ rồi gửi bù.

### 14.1 Cardinality

Nếu **process_id** là tag và mỗi host có nhiều process ID theo thời gian, mỗi lần process khởi động có thể tạo thêm tổ hợp series. Cardinality tăng theo lịch sử process, dù số host hiện tại không đổi.

Nếu **process_id** chỉ cần lưu để điều tra, chuyển nó thành field hoặc lưu chi tiết process trong hệ thống log/trace. Giữ **host**, **region** và **service** làm tag nếu chúng thường được dùng để filter/group.

### 14.2 Shard duration

Nếu retention là 30 ngày, default shard group duration là 1 ngày. Thay duration thành 1 giờ sẽ tạo nhiều group hơn, có thể hữu ích cho retention/backup mịn nhưng làm đợt backfill 2 giờ chạm nhiều group hơn. Duration 7 ngày giảm số group nhưng khiến retention granularity thô hơn và mỗi shard chứa nhiều dữ liệu hơn.

### 14.3 Out-of-order

Khi máy gửi bù dữ liệu 2 giờ cũ, point thuộc shard lịch sử. Nếu nhiều host cùng gửi bù, hàng loạt shard cũ được mở lại, tạo write/compaction pressure. Giới hạn tốc độ replay, chia batch theo thời gian và theo dõi compaction backlog sẽ giúp kiểm soát tải.

## 15. Chẩn đoán high cardinality, shard và out-of-order

| Triệu chứng | Khả năng liên quan | Kiểm tra |
|---|---|---|
| RAM tăng đều dù write rate ổn định | Cardinality/tag index tăng | Đo series cardinality và tag values |
| OOM hoặc write tạo series mới bị từ chối | Inmem index đạt giới hạn hoặc thiếu RAM | Kiểm tra index-version và max-series-per-database |
| SHOW SERIES/cardinality query rất chậm | Quá nhiều series hoặc exact count quá đắt | Thử estimated cardinality, giới hạn phạm vi/measurement |
| Nhiều shard group nhỏ | Shard duration quá ngắn so với retention/workload | Kiểm tra RP/bucket duration và số shard |
| Retention giữ dữ liệu lâu hơn mong đợi | Shard group duration thô | Xem thời gian đầu/cuối shard group và retention enforcement |
| Backfill làm write throughput giảm | Mở nhiều shard lịch sử, uncompact/recompact | Kiểm tra shard group bị chạm, compaction và write latency |
| TSM file count tăng, query chậm sau late writes | Overlap và compaction backlog | Theo dõi số file, compaction duration, shard coldness |
| CPU/disk I/O tăng trong nền | Compaction đang bắt kịp write | Đối chiếu ingest rate với compaction throughput |
| Tag key có số values tăng gần theo số point | Tag chứa ID/timestamp/log động | Đếm tag values và xem lại schema |
| Field filter chậm hơn tag filter | Field values không được index | Thu hẹp time range hoặc chuyển metadata truy vấn thành tag có cardinality kiểm soát |

## 16. Cách cải thiện theo thứ tự ưu tiên

### 16.1 Sửa schema trước

- Loại request_id, trace_id, UUID, timestamp và log message khỏi tag nếu chúng gần như duy nhất.
- Chuẩn hóa route/path để bỏ ID động.
- Giữ tag có tập giá trị ổn định, thường dùng để filter/group.
- Lưu số đo, counter và giá trị thay đổi theo point trong field.
- Tránh tạo measurement/field key mới từ giá trị động.

### 16.2 Chọn index phù hợp

Với InfluxDB 1.x, đánh giá TSI khi cardinality lớn hoặc inmem gây áp lực RAM. TSI không thay thế schema tốt; nó giảm giới hạn index in-memory nhưng vẫn cần CPU, disk và page cache.

Với InfluxDB 2.x, dùng TSI tooling và inspect khi nghi ngờ index không đồng bộ hoặc cần thống kê cardinality. Không thao tác thủ công vào thư mục index đang hoạt động.

### 16.3 Chọn shard duration theo workload

- Bắt đầu từ default theo retention period.
- Đo số shard group thực tế và kích thước dữ liệu mỗi group.
- Đối chiếu với time range của query thường dùng.
- Cân nhắc retention granularity và incremental backup.
- Benchmark trên bản sao dữ liệu trước khi đổi duration trong production.

### 16.4 Điều tiết out-of-order/backfill

- Giữ buffer ở agent/collector nhưng đặt giới hạn dung lượng và tuổi dữ liệu.
- Replay theo batch có kích thước phù hợp thay vì đẩy toàn bộ lịch sử cùng lúc.
- Chia backfill theo time range và giới hạn concurrency.
- Theo dõi write latency, số shard lịch sử đang mở và compaction backlog.
- Để shard có thời gian nguội sau đợt backfill để compaction hoàn tất.

### 16.5 Tuning compaction chỉ sau khi đo

InfluxDB 1.x có các setting như **max-concurrent-compactions**, **compact-throughput** và **compact-throughput-burst**. InfluxDB 2.x có nhóm setting **storage-*** như **storage-max-concurrent-compactions**, **storage-compact-throughput** và **storage-compact-throughput-burst**; tên/ý nghĩa có khác biệt theo phiên bản (ví dụ từ 2.10 có tách sustained và burst throughput). Không sao chép giá trị cấu hình giữa các thế hệ. Nếu compaction liên tục không theo kịp workload ổn định, hệ thống có thể thiếu CPU/IO capacity chứ không chỉ thiếu một tham số.

## 17. Các hiểu nhầm cần tránh

1. **TSI giải quyết mọi vấn đề cardinality:** sai. TSI giảm áp lực giữ index trong RAM nhưng không xóa chi phí index, query và compaction.
2. **Tăng shard duration làm cardinality giảm:** sai. Cardinality là thuộc tính schema; duration chỉ thay đổi cách chia vùng thời gian.
3. **Shard duration càng ngắn càng tốt:** sai. Shard quá ngắn làm tăng số group và overhead.
4. **Shard duration càng dài càng tốt:** sai. Retention deletion thô hơn và mỗi shard có thể rất lớn.
5. **TSM chỉ chấp nhận timestamp tăng dần:** sai. Engine có thể nhận write timestamp cũ; chi phí phát sinh tùy mức độ overlap/backfill.
6. **Một vài point muộn luôn gây compaction lớn:** sai. Tác động phụ thuộc shard state, số point, số series và tốc độ ghi.
7. **Field value được index như tag:** sai. Field values không được index; query theo field có thể phải scan các point trong time range.
8. **Xóa tag cardinality cao là thao tác rẻ:** sai. Delete/drop series có thể tốn CPU và kích hoạt compaction; cần lập kế hoạch.
9. **Đặt max-series-per-database = 0 là tối ưu:** sai. Bỏ giới hạn không làm giảm RAM cần thiết hoặc chi phí index.
10. **Backfill dữ liệu cũ không ảnh hưởng retention:** sai. Shard lịch sử vẫn chịu quy tắc retention và có thể bị xóa sau khi cold.

## 18. Bài tập tự kiểm tra

### Bài A — Tính cardinality tiềm năng

Một measurement có 10 site, 40 device mỗi site và 3 field key. Nếu mọi tổ hợp site/device tồn tại, số series key tiềm năng là bao nhiêu?

**Đáp án:** 10 × 40 × 3 = 1.200 series key theo định nghĩa có field key. Số series thực tế có thể thấp hơn nếu không phải mọi tổ hợp đều được ghi.

### Bài B — Tag hay field?

**request_id** thay đổi ở hầu hết mọi request. Có nên dùng làm tag?

**Đáp án:** Thường không. Tag đó tạo nhiều series mới. Nếu không cần lọc/index nhanh theo request_id, lưu dưới dạng field hoặc dùng hệ thống log/trace chuyên dụng.

### Bài C — Inmem hay TSI?

Một instance InfluxDB 1.11 có cardinality cao và RAM tăng do index. Nên đánh giá lựa chọn nào?

**Đáp án:** TSI là lựa chọn được tài liệu 1.11 khuyến nghị cho workload production/high-cardinality. Cần theo quy trình chuyển đổi/build index và backup; không chỉ đổi cấu hình rồi xóa thư mục index tùy tiện.

### Bài D — Chọn shard duration

Bucket có retention 90 ngày. Default shard group duration là bao lâu?

**Đáp án:** 1 ngày vì 90 ngày nhỏ hơn 6 tháng. Bảng default: dưới 2 ngày = 1 giờ; từ 2 ngày đến 6 tháng = 1 ngày; trên 6 tháng = 7 ngày.

### Bài E — Backfill

Một agent gửi bù dữ liệu 3 ngày trước. Vì sao write có thể chậm hơn bình thường?

**Đáp án:** Dữ liệu thuộc shard group lịch sử có thể đã được compaction. Engine cần mở/uncompact shard cũ, ghi dữ liệu rồi recompact; nếu nhiều shard bị chạm, chi phí I/O và metadata tăng.

### Bài F — Out-of-order

TSM đã có point tại timestamp 10:00. Một write mới cùng measurement/tag set/field key nhưng timestamp 09:55 đến sau. Điều gì xảy ra?

**Đáp án:** Point mới thuộc thời điểm 09:55 và có thể được ghi vào cache/WAL hoặc shard lịch sử tương ứng. Nó không tự biến thành point 10:00. Engine phải hợp nhất dữ liệu theo series/time khi query/compaction.

### Bài G — Retention

Vì sao shard duration dài có thể khiến dữ liệu cũ tồn tại lâu hơn retention period một phần?

**Đáp án:** Retention enforcement loại bỏ shard group theo vùng thời gian, không xóa riêng từng point. Group chỉ bị xóa khi thỏa điều kiện tuổi của cả group, nên độ hạt phụ thuộc shard duration.

## 19. Checklist vận hành TSM

- [ ] Đã đo cardinality theo bucket/database và measurement.
- [ ] Đã tìm tag key có số giá trị tăng nhanh.
- [ ] Không đưa request ID, trace ID, timestamp hoặc log message vào tag nếu gần như duy nhất.
- [ ] Đã tách tag metadata ổn định khỏi field value thay đổi liên tục.
- [ ] Đã xác định index đang dùng là inmem hay TSI.
- [ ] Đã kiểm tra giới hạn inmem nếu đang chạy InfluxDB 1.x.
- [ ] Đã chọn shard duration dựa trên retention, query range, backup và kích thước dữ liệu.
- [ ] Đã tính đến retention enforcement theo shard group.
- [ ] Đã đo số shard group và shard lịch sử bị chạm trong backfill.
- [ ] Đã giới hạn batch/concurrency khi replay dữ liệu cũ.
- [ ] Đã theo dõi WAL/cache pressure, TSM file count và compaction backlog.
- [ ] Đã phân biệt out-of-order hợp lệ với timestamp sai do clock skew.
- [ ] Đã benchmark thay đổi index/shard/compaction trên môi trường thử nghiệm.
- [ ] Không chỉnh config InfluxDB 1.x và 2.x theo cùng một tên setting khi chưa kiểm tra version.

## 20. Kết luận

Trong InfluxDB 1.x/2.x, TSM tổ chức dữ liệu theo series key và timestamp, còn index giúp tìm measurement/tag/series nhanh. Cardinality cao làm index lớn và tăng chi phí RAM, metadata, query; TSI giảm giới hạn RAM của index nhưng không loại bỏ chi phí của hàng triệu series. Shard group duration quyết định cách chia dữ liệu theo thời gian: shard ngắn giúp retention và backup mịn hơn nhưng tăng số group, còn shard dài giảm overhead và có thể cải thiện compression nhưng làm retention thô hơn. Dữ liệu sai thứ tự vẫn có thể được ghi, song ghi vào shard cũ hoặc tạo block thời gian chồng lấn có thể làm query và compaction tốn thêm tài nguyên. Cách vận hành bền vững là thiết kế tag có cardinality kiểm soát, chọn duration theo retention/query thực tế, đo index và shard, rồi điều tiết backfill để compaction có thể bắt kịp.

### Tài liệu chính thức

- [InfluxDB 1.x — In-memory indexing and the TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/).
- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
- [InfluxDB 1.x — Time Series Index (TSI) details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/).
- [InfluxDB 1.x — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB 1.11.x — Choose and enable an index type](https://docs.influxdata.com/influxdb/v1/administration/upgrading/).
- [InfluxDB 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/).
- [InfluxDB 2.x — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/).
- [InfluxDB 2.x — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
- [InfluxDB 2.x — Manage the TSI index](https://docs.influxdata.com/influxdb/v2/admin/internals/tsi/).
