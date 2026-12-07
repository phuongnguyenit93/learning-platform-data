# Ước lượng số điểm mỗi giây, số field, cardinality và dung lượng

> **Chương:** Tối ưu hiệu năng. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này xây dựng phương pháp định lượng để dự báo tải ghi, số field, series cardinality, RAM và dung lượng lưu trữ cho InfluxDB. Ví dụ chính xét InfluxDB 1.x/2.x dùng TSM; phần riêng mô tả InfluxDB 3 Core dùng Parquet để tránh áp dụng nguyên xi các quy tắc sizing của TSM sang thế hệ storage engine mới.

Sizing InfluxDB không thể chỉ dựa trên số thiết bị hoặc số dòng ghi mỗi ngày. Hai hệ thống cùng ghi 100.000 point/giây có thể có nhu cầu tài nguyên rất khác nhau: một hệ thống có vài nghìn tag set ổn định và hai field số; hệ thống kia sinh tag `request_id` mới cho từng request, có nhiều field động và truy vấn nhiều chiều. Cần tính riêng tốc độ point, tốc độ field value, số tổ hợp tag, số field key, thời gian lưu giữ và số byte thực tế sau khi engine nén dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt point/second, field values/second, request/second và series cardinality.
2. Ước lượng tốc độ ghi từ số thiết bị, measurement, chu kỳ lấy mẫu và số field.
3. Tính cardinality từ các tổ hợp tag thực tế và nhận biết tag có nguy cơ bùng nổ.
4. Phân biệt số tag key, số tag value, số tag set, số field key và số field trong mỗi point.
5. Ước lượng số point theo ngày và tổng point trong retention period.
6. Đo bytes/point sau nén bằng dữ liệu đại diện thay vì dùng một hằng số chung.
7. Dự báo dung lượng data, index, WAL, compaction và bản sao/backup.
8. Hiểu tác động của cardinality đối với index inmem và TSI trong InfluxDB 1.x/2.x TSM.
9. Phân biệt mô hình sizing TSM với Parquet/columnar của InfluxDB 3 Core.
10. Dùng InfluxQL, Flux và SQL phù hợp phiên bản để kiểm tra schema/cardinality.
11. Xây dựng bài benchmark có tải bình thường, tải đỉnh và kịch bản backfill.
12. Chọn giới hạn ingest, retention, batch size và headroom có căn cứ.

## 2. Phân biệt các đơn vị tải

### 2.1. Point là gì?

Trong line protocol, một point gồm measurement, tag set, field set và timestamp. Ví dụ:

~~~text
temperature,site=plant-01,sensor_id=s-0001 value=24.7,quality=0.98 1735689600000000000
~~~

Dòng trên là **một point** có hai tag (`site`, `sensor_id`) và hai field (`value`, `quality`). Một dòng line protocol không đồng nghĩa với một field value; một point có thể mang nhiều field.

Các thuật ngữ cần tách biệt:

| Đại lượng | Định nghĩa | Dùng để sizing |
| --- | --- | --- |
| Point | Một measurement + tag set + field set + timestamp | Số bản ghi logic |
| Points/second (PPS) | Số point ingest mỗi giây | Tốc độ point của workload |
| Field values/second (FPS) | Tổng số giá trị field được ghi mỗi giây | Khối lượng field write; đặc biệt quan trọng khi đối chiếu benchmark TSM |
| Field key count | Số tên field khác nhau trong schema | Độ rộng schema và index/column metadata |
| Fields per point | Số field trung bình có trong mỗi point | Số field value và dung lượng trên mỗi point |
| Series cardinality | Số tổ hợp series duy nhất theo định nghĩa của engine/phiên bản | Áp lực index và metadata |
| Write requests/second | Số HTTP/API request ghi mỗi giây | Overhead mạng, HTTP và xử lý batch |

Không so sánh trực tiếp PPS của ứng dụng với chỉ số `field writes per second` trong tài liệu sizing. Nếu một point có 8 field, một point/giây tạo ra 8 field value/giây. Cần ghi rõ benchmark đang đếm line, point hay field value.

### 2.2. Một field có nhiều giá trị khác nhau không tạo nhiều field key

Giả sử measurement `cpu` có field keys `usage_user`, `usage_system`, `usage_idle`. Mỗi key có thể nhận hàng tỷ giá trị theo thời gian, nhưng số field key vẫn là 3.

Phân biệt:
- **Field key count:** số tên field khác nhau.
- **Field value count:** số giá trị field đã ghi.
- **Field value cardinality:** số giá trị khác nhau của một field; đây không phải chỉ số series cardinality trong mô hình TSM.

Không tạo field key động từ giá trị metric, ví dụ `cpu_42`, `cpu_43`, `cpu_44` cho từng host. Hãy giữ một field `usage` và đặt host vào tag nếu host là dimension truy vấn phù hợp.

### 2.3. Series cardinality và field key trong TSM

Trong mô hình schema InfluxDB, một series thường được nhận diện bởi measurement và tag set. Tài liệu và các thế hệ engine có thể mô tả series key nội bộ với field key bổ sung. Với TSM, khóa dữ liệu của field được tổ chức theo measurement, tag set và field key.

Vì vậy, khi sizing:
- Theo dõi số measurement/tag-set combination (logical series cardinality).
- Theo dõi riêng số field key và số field value/giây.
- Khi cần ước lượng số khóa field-series nội bộ của TSM, có thể ước lượng thêm theo số field key hiện diện trên mỗi tag set.
- Khi so sánh kết quả giữa InfluxQL, Flux và dashboard quản trị, xác nhận cùng định nghĩa, cùng database/bucket và cùng phạm vi thời gian.

Không lấy số field value khác nhau làm series cardinality. Một field `temperature` có thể có hàng tỷ giá trị số nhưng không vì thế tạo hàng tỷ series.

## 3. Ước lượng points per second

### 3.1. Công thức theo nguồn dữ liệu

Với mỗi nhóm nguồn `i`, đặt:
- `D_i`: số thiết bị hoặc nguồn đang hoạt động.
- `M_i`: số measurement/luồng đo độc lập mà mỗi thiết bị ghi.
- `T_i`: chu kỳ lấy mẫu tính bằng giây.
- `A_i`: tỷ lệ thiết bị thực sự phát mẫu trong khoảng đó (0 đến 1).

Ước lượng:

\[
PPS_i = \frac{D_i \times M_i \times A_i}{T_i}
\]

Tổng tốc độ point:

\[
PPS_{total} = \sum_i PPS_i
\]

Công thức giả định mỗi thiết bị ghi một point cho mỗi measurement trong mỗi chu kỳ. Nếu mỗi chu kỳ tạo nhiều event hoặc nhiều point, nhân thêm số point trung bình mỗi chu kỳ. Nếu event đến không đều, lấy số line/point quan sát được chia cho khoảng thời gian đo và bổ sung hệ số peak.

### 3.2. Ví dụ đơn giản

Một fleet có 2.000 máy chủ:
- Measurement `cpu`: mỗi máy ghi một point mỗi 10 giây.
- Measurement `memory`: mỗi máy ghi một point mỗi 15 giây.
- Measurement `disk`: mỗi máy ghi hai point mỗi 60 giây (mỗi volume là một point).

Tính từng nhóm:

\[
PPS_{cpu} = 2000/10 = 200
\]

\[
PPS_{memory} = 2000/15 \approx 133.33
\]

\[
PPS_{disk} = 2000 \times 2/60 \approx 66.67
\]

Tổng khoảng 400 point/giây. Đây là tốc độ trung bình theo lịch lấy mẫu; khi Telegraf reconnect hoặc nhiều agent flush cùng lúc, tải có thể dồn thành burst lớn hơn.

### 3.3. Từ PPS sang số point/ngày

Với tốc độ ổn định:

\[
Points_{day} = PPS_{avg} \times 86{,}400
\]

\[
Points_{retention} = PPS_{avg} \times 86{,}400 \times Days
\]

Ví dụ 400 PPS tương đương:
- 34.560.000 point/ngày.
- 1.036.800.000 point trong 30 ngày.
- 12.441.600.000 point trong 360 ngày.

Nếu ingest có chu kỳ cao điểm, hãy tính riêng `PPS_avg`, `PPS_peak` và `PPS_backfill`. Dung lượng retention phụ thuộc tổng số point thực sự ghi; năng lực CPU, WAL và mạng phải chịu được tải đỉnh và các đợt replay.

### 3.4. Không quên event và retry

Metrics định kỳ thường có chu kỳ cố định; event như login, giao dịch, lỗi hoặc trạng thái máy có thể tăng đột biến. Để dự báo:
- Đo PPS theo từng phút và từng giây trong giờ cao điểm.
- Tách dữ liệu bình thường khỏi replay/backfill.
- Tính thêm retry do timeout hoặc client reconnect.
- Kiểm tra liệu retry có gửi trùng point (cùng measurement, tag set, timestamp) hay không.
- Không giả định trung bình ngày đại diện cho tải đỉnh.

## 4. Tính field values per second và tác động của số field

### 4.1. Công thức field values/second

Với nhóm point `i`, gọi `F_i` là số field trung bình có trong mỗi point:

\[
FPS_i = PPS_i \times F_i
\]

\[
FPS_{total} = \sum_i (PPS_i \times F_i)
\]

Nếu một point luôn chứa 4 field thì 1.000 PPS tạo 4.000 field values/second. Nếu một phần point thiếu field, dùng số field trung bình đo thực tế, không dùng số field key tối đa của measurement.

### 4.2. Ví dụ

Một collector ghi 600 point/giây:
- 70% point có 4 field.
- 30% point có 2 field.

Số field trung bình:

\[
F_{avg} = 0.7 \times 4 + 0.3 \times 2 = 3.4
\]

Số field values/second:

\[
FPS = 600 \times 3.4 = 2040
\]

Nếu thêm 5 field vào mọi point, PPS không đổi nhưng FPS, dữ liệu cần nén và khối lượng công việc ingest tăng lên.

### 4.3. Số field key và schema width

Số field key tăng khi:
- Thêm metric mới vào cùng measurement/table.
- Tên field được tạo động theo tên metric hoặc thiết bị.
- Nhiều producer ghi các bộ field không thống nhất vào cùng measurement/table.
- Một integration chuyển mỗi metric thành một column thay vì dùng một schema ổn định.

Trong TSM, field values được lưu theo từng field series và có timestamp. Trong InfluxDB 3 Core, field keys là columns của table; nhiều cột làm schema rộng hơn. Một table có hàng trăm field key không tự động tốt hơn nhiều table có schema tập trung, dễ query và ít cột rỗng.

### 4.4. Field values không phải dimension lọc được index như tag trong TSM

Trong InfluxDB 1.x/2.x TSM, tag được index, còn field value không được index theo cách tương tự. Query filter theo field value thường phải quét các point trong time range đã chọn. Vì vậy:
- Dùng tag cho metadata ổn định và dimension thường dùng để filter/group.
- Dùng field cho số đo, trạng thái hoặc giá trị quan sát.
- Không chuyển mọi field thành tag chỉ để query nhanh; điều này có thể làm cardinality tăng mạnh.
- Không đặt ID có giá trị thay đổi liên tục vào tag nếu nó tạo một series gần như cho mỗi event.

Cần cân bằng giữa khả năng lọc, cardinality và ý nghĩa dữ liệu; không có quy tắc “tag càng nhiều càng tốt” hoặc “field càng ít càng tốt”.
## 5. Ước lượng series cardinality từ tag set

### 5.1. Định nghĩa theo tổ hợp tag

Với một measurement, mỗi tổ hợp tag key/value tạo một tag set. Series cardinality được tính từ số tag set duy nhất được quan sát, cộng trên các measurement trong phạm vi database/bucket.

Nếu các tag dimension độc lập, có thể dùng tích số lượng giá trị riêng biệt làm ước lượng thô:

\[
C_m \approx \prod_{k=1}^{n} V_{m,k}
\]

Trong đó:
- `C_m`: cardinality ước lượng của measurement `m`.
- `V_{m,k}`: số giá trị phân biệt của tag key `k` trong measurement đó.

Tổng theo measurement:

\[
C_{total} \approx \sum_m C_m
\]

Đây là ước lượng upper bound khi mọi tổ hợp đều xuất hiện. Nếu tag phụ thuộc nhau hoặc không phải tổ hợp nào cũng tồn tại, phép nhân sẽ phóng đại cardinality. Tốt nhất là đo distinct tag set thực tế hoặc dùng lệnh cardinality của đúng phiên bản.

### 5.2. Ví dụ tổ hợp độc lập

Measurement `cpu` có:
- `region`: 4 giá trị.
- `environment`: 3 giá trị.
- `host`: 500 giá trị.
- `cpu`: 8 giá trị (`cpu0` đến `cpu7`).

Upper bound:

\[
4 \times 3 \times 500 \times 8 = 48{,}000
\]

Nếu chỉ có 300 host ở production và 200 host ở staging, nhưng mỗi host chỉ thuộc một region/environment, số tổ hợp thực tế có thể gần 4.000 thay vì 48.000. Phải tính theo các tag set thực sự xuất hiện, không nhân máy móc mọi giá trị tag.

### 5.3. Số tag key không phải cardinality

Một measurement có 10 tag key nhưng mỗi tag chỉ có một giá trị và mọi point cùng tag set thì vẫn có thể chỉ có một series. Ngược lại, một tag key `request_id` có hàng triệu giá trị khác nhau có thể tạo hàng triệu tag set.

Các tag có nguy cơ cardinality cao:
- `request_id`, `trace_id`, `span_id`.
- Email, username, session ID.
- UUID/event ID sinh mới cho mỗi sự kiện.
- URL đầy đủ có query string hoặc đường dẫn động.
- Giá trị timestamp, random number hoặc nội dung log đưa vào tag.

Các tag thường có cardinality thấp/trung bình:
- `environment`, `region`, `site`, `rack`.
- `service`, `measurement subtype`, `status_class`.
- `host`, `device_id` nếu số lượng thiết bị được kiểm soát.

Đánh giá dựa trên số giá trị và tổ hợp tag thực tế, không dựa trên tên tag.

### 5.4. Tag phụ thuộc nhau

Ví dụ:
- `device_id` xác định duy nhất một thiết bị.
- Mỗi `device_id` chỉ thuộc một `site`.
- `site` có thể suy ra từ `device_id` trong registry.

Nhân số site với số device sẽ phóng đại số tag set vì không phải device nào cũng kết hợp với mọi site. Trong mô hình này, `site` có thể hữu ích cho filter và vẫn không làm cardinality tăng theo tích độc lập; tuy nhiên mỗi tag key bổ sung vẫn có chi phí lưu trữ/primary key riêng.

### 5.5. Cardinality thay đổi theo thời gian

Một tag như `host` có thể tăng từ 500 lên 5.000 khi fleet mở rộng. Tag `request_id` có thể tăng gần tuyến tính với tổng request. Vì vậy cần theo dõi:
- Cardinality hiện tại.
- Tốc độ tăng cardinality mỗi ngày/tuần.
- Số giá trị mới trên từng tag key.
- Measurement nào tạo nhiều series mới nhất.
- Cardinality sau khi retention xóa dữ liệu (đối với TSM, xóa point và thu hồi series index không phải lúc nào cũng đồng thời hoặc tức thời).

Đừng chỉ đo cardinality một lần lúc go-live. Schema có thể tăng trưởng nhanh hơn PPS nếu ứng dụng liên tục sinh dimension mới.

## 6. Thiết kế tag và field để kiểm soát chi phí

### 6.1. Chọn tag cho metadata dùng để lọc

Ví dụ line protocol phù hợp cho metric nhiệt độ:

~~~text
temperature,site=plant-01,sensor_id=s-0001,sensor_type=thermocouple value=24.7,quality=0.98 1735689600000000000
~~~

`site`, `sensor_id`, `sensor_type` là metadata. `value`, `quality` là các phép đo. Nếu query thường lọc theo site hoặc sensor, các tag này giúp thu hẹp dữ liệu.

### 6.2. Không dùng tag cho mọi thuộc tính

Nếu thêm tag `request_id` cho từng request:
- Số tag value có thể gần bằng tổng request.
- Mỗi request có thể tạo một tag set mới.
- TSM phải duy trì index cho nhiều series mới.
- Truy vấn metadata và khởi động/recovery có thể nặng hơn.

Nếu cần điều tra request cụ thể, cân nhắc log/tracing store chuyên dụng. Có thể lưu một ID tham chiếu ở field nếu chấp nhận truy vấn scan theo time range; không dùng field làm giải pháp mặc định nếu cần filter ID ở tốc độ cao.

### 6.3. Không tạo field key động

Tránh kiểu schema:

~~~text
sensor,site=plant-01 sensor_0001=24.7,sensor_0002=24.9,sensor_0003=25.1
~~~

Nếu danh sách sensor thay đổi liên tục, field key sẽ tăng và schema trở nên rộng. Thường nên dùng measurement/table ổn định, tag `sensor_id` và field `value`:

~~~text
sensor_temperature,site=plant-01,sensor_id=s-0001 value=24.7
sensor_temperature,site=plant-01,sensor_id=s-0002 value=24.9
sensor_temperature,site=plant-01,sensor_id=s-0003 value=25.1
~~~

Mỗi dòng là một point; số series tăng theo số sensor, nhưng field schema chỉ còn `value`. Với TSM, cần tính cardinality của tag set; với InfluxDB 3, schema table và primary key có các trade-off riêng.

### 6.4. Tránh sparse schema

Nếu nhiều producer ghi field key khác nhau vào cùng một measurement/table, nhiều row sẽ thiếu phần lớn cột. Trong InfluxDB 3 Core, điều này tạo nhiều giá trị null và tăng công việc xử lý schema rộng/thưa. Hãy chuẩn hóa tên tag/field, kiểu dữ liệu và cấu trúc point giữa các producer.

Nếu hai nhóm dữ liệu có schema khác hẳn nhau, cân nhắc measurement/table riêng thay vì hợp nhất chỉ để giảm số measurement. Tách table cũng có chi phí vận hành và metadata, vì vậy hãy chọn theo query workload và giới hạn của engine.

## 7. Từ cardinality đến RAM và index trong TSM

### 7.1. Vì sao cardinality ảnh hưởng RAM?

InfluxDB 1.x/2.x TSM duy trì index để ánh xạ measurement, tag và field tới series key. Khi số series tăng:
- Index cần lưu nhiều metadata hơn.
- Query phải xử lý nhiều series key hơn.
- Tag filter/group có thể tạo tập kết quả lớn hơn.
- Startup, index load/rebuild và metadata query có thể tốn thêm tài nguyên.
- Các thao tác delete/drop series trên lượng series lớn có thể tạo tải compaction đáng kể.

Cardinality cao không chỉ ảnh hưởng truy vấn; nó có thể làm tiến trình thiếu RAM hoặc OOM.

### 7.2. Inmem index và TSI trong InfluxDB 1.x

InfluxDB 1.x OSS có hai kiểu shard index được cấu hình trong `[data]`:

| Index | Đặc điểm | Tác động sizing |
| --- | --- | --- |
| `inmem` | Index nằm trong RAM và được tái tạo khi khởi động | Cardinality trực tiếp gây áp lực heap/RAM |
| `tsi1` | Time Series Index dựa trên disk | Chuyển phần lớn index sang disk, giảm áp lực RAM nhưng vẫn cần cache, I/O và tài nguyên truy vấn |

Ví dụ cấu hình cho shard mới:

~~~toml
[data]
  index-version = "tsi1"
~~~

`index-version` mặc định là `inmem`; giá trị `tsi1` bật index dựa trên disk cho các shard mới. Thay đổi cấu hình không đồng nghĩa toàn bộ shard/index cũ được tự động chuyển đổi. Cần lập kế hoạch migration và kiểm tra đúng hướng dẫn của release đang chạy.

TSI không làm cardinality trở nên miễn phí. Disk index lớn hơn, cache và tập series truy vấn vẫn dùng RAM; nhiều series vẫn làm metadata/query phức tạp hơn.

### 7.3. Các ngưỡng inmem cần biết

Trong cấu hình InfluxDB 1.x OSS, các giới hạn inmem phổ biến gồm:
- `max-series-per-database`: mặc định 1.000.000 series/database.
- `max-values-per-tag`: mặc định 100.000 giá trị/tag key.

Nếu vượt giới hạn, write tạo series/tag value mới có thể bị từ chối hoặc trả partial write. Đây là giới hạn của cấu hình index inmem, không phải ngưỡng dung lượng ổ đĩa hay một định luật áp dụng cho mọi phiên bản/index.

Không đặt các giới hạn thành `0` (unlimited) chỉ để bỏ lỗi. Trước hết xác định tag nào làm cardinality tăng, đánh giá RAM/TSI và kiểm tra schema có hợp lý không.

### 7.4. Tham khảo hardware sizing của InfluxDB 1 OSS

Tài liệu InfluxData đưa ra các dải tham khảo cho workload OSS, không phải SLA hay cấu hình bảo đảm cho mọi ứng dụng:

| CPU | RAM | IOPS tham khảo | Writes/s trong hướng dẫn | Unique series tham khảo |
| --- | --- | --- | --- | --- |
| 2–4 cores | 2–4 GB | 500 | dưới 5.000 | dưới 100.000 |
| 4–6 cores | 8–32 GB | 500–1.000 | dưới 250.000 | dưới 1.000.000 |
| 8+ cores | 32 GB+ | 1.000+ | trên 250.000 | trên 1.000.000 |

Tài liệu cũng lưu ý workload query khác nhau rất nhiều. Query đơn giản trong vài phút/giờ khác query nhiều aggregation, regex và time range nhiều tháng. Bảng sizing ghi `writes/s`, trong khi phần hướng dẫn single-node dùng ngưỡng `field writes/second`; không tự coi hai nhãn này là PPS tương đương. Tài liệu khuyến nghị xem xét Enterprise khi nhu cầu vượt khoảng 750.000 field writes/giây, 100 moderate queries/giây hoặc 10 triệu series cardinality trên single-node OSS. Các con số này là chỉ dẫn benchmark cho InfluxDB 1 OSS, không được dùng làm giới hạn cứng hoặc áp dụng trực tiếp cho InfluxDB 2 Cloud/3.

## 8. Ước lượng dung lượng lưu trữ cho TSM

### 8.1. Không lấy số byte của line protocol làm dung lượng đĩa

Line protocol là dữ liệu đầu vào dạng text. TSM lưu dữ liệu theo định dạng nén và column-oriented; các giá trị cùng series được sắp xếp theo thời gian, compaction tổ chức lại block để tối ưu nén và scan.

Vì vậy:
- Kích thước payload HTTP không bằng kích thước TSM sau compaction.
- Kích thước JSON/CSV export không phải hệ số nén ổ đĩa.
- Compression ratio phụ thuộc timestamp, kiểu field, số tag, độ lặp và phân bố dữ liệu.
- Không có một số byte/point cố định đúng cho mọi schema.

Tài liệu InfluxDB 1 OSS ghi chú database/measurement/tag key/field key/tag value được lưu một lần dưới dạng string; field values và timestamp được lưu cho từng point. Giá trị không phải string cần khoảng 3 byte theo ước lượng của tài liệu, còn string có kích thước biến đổi theo compression. Con số 3 byte không phải tổng dung lượng của một point.

### 8.2. Công thức dung lượng dữ liệu retained

Đo `Bpp` (bytes per point) bằng dữ liệu đại diện đã được ghi và compaction ổn định:

\[
Bpp = \frac{\text{TSM data bytes sau compaction}}{\text{số point đã ghi}}
\]

Sau đó:

\[
D_{data} = PPS_{avg} \times 86{,}400 \times RetentionDays \times Bpp
\]

`D_data` là dung lượng data ước lượng, chưa bao gồm index, WAL, compaction workspace, backup và bản sao cluster.

Nếu có nhiều measurement với schema khác nhau, đo `Bpp` riêng từng nhóm rồi cộng lại. Nếu PPS thay đổi theo ngày, dùng tổng point dự báo theo lịch ingest thay vì nhân một PPS trung bình không đại diện.

### 8.3. Đo Bpp bằng thử nghiệm

Một quy trình thực tế:

1. Tạo database/retention policy thử nghiệm cùng kiểu với production.
2. Dùng dữ liệu có cùng measurement, tag, field, kiểu dữ liệu và timestamp precision.
3. Ghi đủ lâu để TSM snapshot và compaction diễn ra; không đo ngay sau một batch đầu tiên.
4. Ghi nhận số point thực sự được chấp nhận.
5. Đo kích thước thư mục data/TSM sau khi compaction ổn định.
6. Tách index và WAL ra khi tính `Bpp`; không cộng nhầm thư mục backup.
7. Chạy lại với schema có string field, nhiều tag và tag cardinality cao để biết độ nhạy.
8. Lấy nhiều lần đo và dùng giá trị bảo thủ phù hợp với phân bố thực tế.

Ví dụ, một bộ dữ liệu mẫu 10 triệu point sau compaction chiếm 240 MB TSM data:

\[
Bpp = 240{,}000{,}000 / 10{,}000{,}000 = 24\ bytes/point
\]

Đây là kết quả benchmark của schema mẫu, không phải hệ số nén được InfluxData cam kết.

### 8.4. Dung lượng cấp phát phải gồm cả overhead

Một mô hình capacity planning:

\[
D_{provisioned} \approx
\frac{R \times (D_{data} + D_{index}) + D_{WAL} + D_{compaction} + D_{backup}}{U}
\]

Trong đó:
- `R`: số bản sao dữ liệu cần lưu trên các data node (nếu triển khai cluster).
- `D_index`: dung lượng index/TSI đo được trên một bản sao dữ liệu.
- `D_WAL`: không gian cần cho WAL theo peak ingest và thời gian flush/recovery.
- `D_compaction`: không gian làm việc/temporary files quan sát trong compaction.
- `D_backup`: dung lượng backup nếu lưu trên cùng hệ thống storage.
- `U`: tỷ lệ sử dụng ổ đĩa mục tiêu, ví dụ 0,7 để giữ khoảng trống vận hành.

Backup thường cần volume hoặc object storage riêng; nếu đặt cùng filesystem thì phải cộng vào capacity. `U = 0,7` chỉ là ví dụ chính sách headroom, không phải default của InfluxDB. Không nhân thêm hệ số dự phòng nếu các thành phần đã được tính vào công thức; tránh double-count.

### 8.5. Disk IOPS và WAL

Dung lượng GB không đủ để đánh giá storage. InfluxDB TSM cần SSD và IOPS phù hợp cho WAL, snapshot, compaction và query. Tài liệu InfluxDB 1 OSS đề xuất tối thiểu 1.000 IOPS cho recovery/availability và 2.000 IOPS để recovery cluster data node nhanh hơn. Đây là hướng dẫn cho môi trường 1 OSS/Enterprise trong tài liệu sizing; benchmark trên loại volume thực tế vẫn cần thiết.

## 9. Ví dụ sizing tổng hợp: fleet 5.000 cảm biến

### 9.1. Tốc độ ghi

Giả sử 5.000 cảm biến cùng phát ba nhóm dữ liệu:

| Measurement | Chu kỳ | Field mỗi point | PPS | Field values/s |
| --- | ---: | ---: | ---: | ---: |
| `temperature` | 10 giây | 2 | 500 | 1.000 |
| `pressure` | 60 giây | 3 | 83,33 | 250 |
| `machine_state` | 5 giây | 1 | 1.000 | 1.000 |
| **Tổng** | — | — | **1.583,33** | **2.250** |

Tổng điểm mỗi ngày:

\[
1{,}583.33 \times 86{,}400 \approx 136{,}800{,}000
\]

Tổng field values mỗi ngày:

\[
2{,}250 \times 86{,}400 = 194{,}400{,}000
\]

Retention 30 ngày:

\[
136.8\ million \times 30 = 4.104\ billion\ points
\]

### 9.2. Cardinality dự kiến

Giả sử mỗi measurement có một tag set riêng cho từng sensor và các tag `site`, `sensor_id`, `sensor_type` đều nhất quán. Nếu mỗi measurement có 5.000 tag set thực tế:
- `temperature`: khoảng 5.000 logical series.
- `pressure`: khoảng 5.000 logical series.
- `machine_state`: khoảng 5.000 logical series.
- Tổng khoảng 15.000 logical series.

Nếu tính field-series key nội bộ theo field key:
- `temperature`: 5.000 × 2 = 10.000.
- `pressure`: 5.000 × 3 = 15.000.
- `machine_state`: 5.000 × 1 = 5.000.
- Tổng ước lượng 30.000 field-series key.

Nếu thêm tag `request_id` duy nhất cho từng event, số tag set có thể tăng theo tốc độ event thay vì số cảm biến. Đó là thay đổi schema rất lớn dù PPS ban đầu không đổi.

### 9.3. Dung lượng mẫu

Giả sử benchmark sau compaction của đúng schema trên đo được `24 bytes/point`. Dung lượng data 30 ngày:

\[
4.104 \times 10^9 \times 24
= 98.496 \times 10^9\ bytes
\]

Tương đương khoảng 98,5 GB (xấp xỉ 91,7 GiB) cho TSM data theo kết quả benchmark giả định. Nếu mục tiêu sử dụng filesystem tối đa 70%:

\[
98.5 / 0.7 \approx 140.7\ GB
\]

Con số 140,7 GB vẫn chưa bao gồm index, WAL peak, compaction workspace, backup và bản sao cluster. Cần đo các phần đó rồi bổ sung vào kế hoạch volume. Nếu `Bpp` thực tế là 40 bytes thay vì 24, dung lượng data tăng theo tỷ lệ 40/24; đừng giữ nguyên dự toán khi schema hoặc field type thay đổi.

## 10. Đo cardinality trên InfluxDB 1.x và 2.x

### 10.1. InfluxDB 1.x InfluxQL

Dùng các lệnh estimated cardinality để kiểm tra trước:

~~~sql
SHOW SERIES CARDINALITY ON "telemetry";

SHOW TAG VALUES CARDINALITY
ON "telemetry"
WITH KEY = "host";

SHOW TAG VALUES CARDINALITY
ON "telemetry"
WITH KEY = "request_id";

SHOW FIELD KEY CARDINALITY ON "telemetry";
~~~

Các lệnh `SHOW ... CARDINALITY` có dạng estimated và exact. Estimated dùng sketches và là lựa chọn an toàn mặc định cho cardinality lớn. Exact đếm trực tiếp từ TSM và có thể tốn tài nguyên đáng kể; không chạy thường xuyên trên production khi chưa đánh giá tác động.

Ví dụ exact:

~~~sql
SHOW SERIES EXACT CARDINALITY ON "telemetry";

SHOW TAG VALUES EXACT CARDINALITY
ON "telemetry"
WITH KEY = "request_id";
~~~

Khi thêm các clause lọc/nhóm/giới hạn, một số truy vấn cardinality có thể chuyển sang exact count. Không giả định truy vấn có `LIMIT` luôn nhẹ. `SHOW SERIES` liệt kê series, không phải cách tốt để poll định kỳ trên database có nhiều series.

### 10.2. Kiểm tra schema và số tag value

~~~sql
SHOW MEASUREMENTS ON "telemetry";

SHOW TAG KEYS ON "telemetry" FROM "cpu";

SHOW TAG VALUES
ON "telemetry"
FROM "cpu"
WITH KEY = "host"
LIMIT 20;

SHOW FIELD KEYS ON "telemetry" FROM "cpu";
~~~

Các lệnh này giúp xác định tag/field nào tồn tại và xem mẫu giá trị. `LIMIT 20` trong truy vấn tag values chỉ giới hạn kết quả hiển thị; không thay thế lệnh cardinality để ước lượng tổng số giá trị.

### 10.3. InfluxDB 2.x Flux

Với InfluxDB OSS 2.x dùng TSM và Flux, có thể dùng `influxdb.cardinality()`:

~~~flux
import "influxdata/influxdb"

influxdb.cardinality(
    bucket: "telemetry",
    start: time(v: 0)
)
~~~

Hàm này tính cardinality trên dữ liệu trong time range được truyền vào; nó khác `SHOW SERIES CARDINALITY` ở chỗ bị giới hạn thời gian và các điều kiện predicate. Chọn `start` đủ sớm nếu mục tiêu là bao phủ toàn bộ dữ liệu còn trong bucket. Một truy vấn `start: -24h` chỉ mô tả cardinality của dữ liệu trong 24 giờ đó, không phải toàn bộ bucket.

### 10.4. InfluxDB 3 Core: đo theo schema columnar

InfluxDB 3 Core không dùng mô hình TSM in-memory series index như 1.x/2.x. Tài liệu Core mô tả hỗ trợ tag cardinality rất lớn; do đó không nên bê nguyên ngưỡng RAM/cardinality của TSM sang Core.

Với Core, hãy kiểm tra:
- Số table trong toàn hệ thống.
- Số tag và field column trong mỗi table.
- Số distinct value của các tag quan trọng.
- Độ rộng và mức độ sparse của table.
- Kích thước Parquet, WAL/object storage và số object PUT.
- Query plan, filter thường dùng và số cột phải đọc.

Ví dụ đếm số sensor khác nhau trong một table bằng SQL:

~~~sql
SELECT COUNT(DISTINCT sensor_id) AS unique_sensors
FROM temperature;
~~~

Nếu cần số tổ hợp tag như `(site, sensor_id)`, có thể tạo tập `SELECT DISTINCT site, sensor_id` rồi đếm số row của tập đó theo cú pháp SQL mà phiên bản DataFusion/server hỗ trợ. Đây là phép đo schema-specific, không phải thay thế hoàn toàn cho định nghĩa series cardinality của TSM.

## 11. Khác biệt sizing giữa TSM 1.x/2.x và InfluxDB 3 Core

| Chủ đề | InfluxDB 1.x/2.x OSS TSM | InfluxDB 3 Core |
| --- | --- | --- |
| Storage engine | WAL, cache, TSM files và compaction | WAL, queryable buffer, Parquet và cache |
| Index | Inmem hoặc TSI trong 1.x; TSI/series index trong TSM | Columnar engine, không dùng TSM inmem series index |
| Cardinality | Số series/tag set ảnh hưởng index, RAM và metadata | Hỗ trợ tag cardinality rất lớn; vẫn cần tránh wide schema và quá nhiều tag column |
| Field | Field value không được index như tag trong TSM | Field là column trong table; schema rộng/sparse làm tăng công việc |
| Tag | Tag được index, hữu ích cho filter/group; tag bùng nổ có thể tạo nhiều series | Tag là một phần primary key cùng timestamp; quá nhiều tag làm primary key phức tạp |
| Dung lượng | Đo TSM sau compaction, cộng index/WAL/compaction | Đo Parquet/object storage, WAL, cache và chi phí object store |
| Giới hạn schema | Phụ thuộc cấu hình và phiên bản TSM | Core giới hạn 500 columns/table và 2.000 tables tổng cộng |
| Write batching | Batch giảm HTTP overhead; tune theo client và workload | Tài liệu Core gợi ý 10.000 line protocol lines hoặc 10 MB, ngưỡng nào tới trước |

### 11.1. InfluxDB 3 Core vẫn có giới hạn schema

Theo tài liệu Core hiện hành:
- Tối đa 500 columns mỗi table, gồm một time column và tối đa 499 tag/field columns.
- Tối đa 2.000 tables trên tất cả databases.
- Wide schema làm tăng resource khi persist, làm sorting/query kém hiệu quả.
- Nhiều table có thể giúp query tập trung hơn nhưng cũng làm tăng số PUT request khi persist Parquet vào object storage.

Do đó, “tag cardinality rất lớn” không có nghĩa “cứ tạo bao nhiêu tag key/column cũng được”. Cần phân biệt số lượng giá trị khác nhau của tag với số lượng tag column và số table.

### 11.2. InfluxDB 3 Enterprise

InfluxDB 3 Enterprise có thể cung cấp storage engine nâng cấp như lựa chọn thay thế cho storage engine Parquet mặc định của Core. Không mặc định mọi hành vi storage, giới hạn hay sizing của Core đều giống Enterprise. Hãy đối chiếu edition, release và cấu hình storage thực tế trước khi lập capacity plan.

## 12. Batch, timestamp precision và Telegraf

### 12.1. Batch giảm overhead request

Nếu gửi một HTTP request cho mỗi point, overhead network, HTTP parsing và authentication sẽ tăng nhanh. Hãy gom nhiều dòng line protocol vào một request. Với InfluxDB 3 Core, tài liệu hiện hành gợi ý batch tối ưu khoảng 10.000 dòng line protocol hoặc 10 MB, tùy ngưỡng nào đạt trước. Với TSM/Telegraf, cần benchmark batch size và flush interval theo workload; không áp dụng cứng thông số Core cho mọi phiên bản.

Ví dụ cấu hình output Telegraf cho InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "$INFLUX_TOKEN"
  organization = "ops"
  bucket = "telemetry"
  metric_batch_size = 5000
  flush_interval = "10s"
  content_encoding = "gzip"
~~~

`metric_batch_size` giới hạn số metric trong batch; `flush_interval` quyết định nhịp flush khi chưa đủ batch. Nếu batch quá lớn, độ trễ ghi và bộ nhớ phía agent tăng; nếu quá nhỏ, số request và overhead tăng. Hãy đo cả PPS, request/s, write latency và retry rate.

### 12.2. Dùng timestamp precision đủ dùng

Nếu sensor chỉ lấy mẫu mỗi giây, không cần gửi timestamp nanosecond chỉ vì API hỗ trợ. Timestamp precision càng thô mà vẫn đúng với độ phân giải nguồn có thể giúp giảm kích thước/chi phí xử lý timestamp. Không làm tròn thời gian nếu điều đó khiến nhiều event độc lập va vào cùng timestamp và cùng tag set, gây ghi đè/merge ngoài ý muốn.

Đồng bộ đồng hồ host bằng NTP. Clock lệch giữa agent và server làm dữ liệu sai thứ tự thời gian và ảnh hưởng query theo time range.

### 12.3. Compression và pre-processing

- Dùng gzip khi client/Telegraf/server hỗ trợ.
- Gửi batch thay vì một request/point.
- Chuẩn hóa kiểu dữ liệu field; cùng field key không nên lúc string, lúc float.
- Loại dữ liệu không cần thiết trước khi ghi.
- Tránh ghi trùng point nếu có thể.
- Với InfluxDB 3 Core, sắp xếp tag theo query priority trong lần ghi đầu tiên vào table vì thứ tự cột vật lý được xác định từ lần ghi đầu và không thể đổi sau đó.
- Với TSM, sắp xếp tag key nhất quán theo quy tắc line protocol và chọn timestamp precision phù hợp để cải thiện compression.

## 13. Capacity test và các chỉ số phải theo dõi

### 13.1. Thiết kế benchmark có đại diện

Một benchmark hữu ích cần giống production ở:
- Số measurement/table.
- Số tag key, số giá trị tag và phân bố tag set.
- Số field key, số field/point và kiểu dữ liệu.
- Timestamp precision và cadence ingest.
- Retention period và shard/table distribution.
- Batch size, flush interval, gzip, retry.
- Tỷ lệ query đồng thời và loại query thường dùng.
- Tải burst, backfill và delete/retention workload.

Không benchmark chỉ với một measurement, một tag và một field rồi ngoại suy sang schema production có hàng nghìn tag value.

### 13.2. Chạy benchmark theo từng giai đoạn

1. **Baseline:** đo ingest và query khi database còn nhỏ.
2. **Steady state:** chạy đủ lâu để WAL/cache/TSM compaction hoặc Parquet persistence diễn ra.
3. **Peak:** tăng nguồn ghi đồng thời và quan sát p95/p99 write latency.
4. **Cardinality growth:** tăng dần số tag set và tag values.
5. **Field growth:** tăng số field key và số field/point.
6. **Query mix:** chạy dashboard query, aggregation và metadata query đồng thời với ingest.
7. **Recovery/backfill:** restart node hoặc replay dữ liệu trong môi trường kiểm thử và đo thời gian hồi phục.
8. **Retention:** quan sát xóa dữ liệu hết hạn và tác động tới compaction/storage.

Ghi lại cấu hình CPU/RAM/IOPS, version, index type, storage class, batch size và dữ liệu mẫu để có thể lặp lại.

### 13.3. Chỉ số vận hành

| Nhóm | Chỉ số |
| --- | --- |
| Ingest | Points/s, field values/s, write requests/s, accepted/rejected points |
| Latency | Write p50/p95/p99, queue/batch wait, query p95/p99 |
| Cardinality | Series cardinality, tag-value cardinality, số series mới mỗi giờ/ngày |
| Memory | RSS/heap, index/cache, OOM/restart |
| Disk | Data bytes, index bytes, WAL bytes, free space, IOPS, latency, compaction throughput |
| Query | Query/s, timeout, active queries, scan range, series/table touched |
| Agent | Telegraf buffer, dropped metrics, retry, flush duration |
| InfluxDB 3 | Parquet bytes, object count/PUT rate/cost, WAL/queryable buffer, table/column count |

Không chỉ nhìn CPU trung bình. Một hệ thống có thể CPU thấp nhưng bị giới hạn bởi disk latency, RAM index, compaction hoặc query concurrency.
## 14. Các triệu chứng sizing và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| RAM tăng theo thời gian | Cardinality/tag set tăng hoặc index/cache lớn | Đo cardinality theo measurement và tag key; xem tag có giá trị động |
| Write mới bị từ chối khi thêm host/device | Vượt `max-series-per-database` hoặc `max-values-per-tag` của inmem | Kiểm tra error và cấu hình index; không mở unlimited trước khi đánh giá |
| PPS thấp nhưng field write cao | Mỗi point có quá nhiều field | Đo FPS và field/point, chuẩn hóa schema |
| Query metadata ngày càng chậm | Nhiều series/tag values và metadata | Dùng estimated cardinality, giảm tag explosion, cân nhắc TSI |
| Disk đầy dù retention ngắn | Bpp lớn, index/WAL/compaction hoặc backup cùng volume | Đo từng thư mục; tính lại Bpp và headroom |
| Write latency tăng khi compaction chạy | I/O contention hoặc throughput storage không đủ | Đo IOPS/latency, xem tách WAL/data và compaction |
| Telegraf buffer tăng | Output chậm, batch/flush chưa hợp lý, network hoặc retry | Kiểm tra write latency, batch size, flush interval và network |
| InfluxDB 3 Core nhiều object PUT | Quá nhiều table hoặc persistence fragmentation | Xem table count và schema segmentation |
| InfluxDB 3 Core write/query tốn RAM | Wide/sparse schema hoặc nhiều column/tag | Giảm số tag/field column, chuẩn hóa schema |
| Dự toán dung lượng lệch lớn | Dùng raw line protocol bytes hoặc hệ số nén chung | Benchmark dữ liệu representative sau compaction/persistence |
## 15. Bài lab: sizing một fleet cảm biến

### 15.1. Đề bài

Một nhà máy có:
- 5.000 cảm biến nhiệt độ, gửi mỗi 10 giây, 2 field/point.
- 5.000 cảm biến áp suất, gửi mỗi 60 giây, 3 field/point.
- 5.000 máy, gửi trạng thái mỗi 5 giây, 1 field/point.
- Retention raw 30 ngày.
- Tag keys gồm `site`, `sensor_id`, `sensor_type`.
- Mỗi sensor chỉ thuộc một site và một sensor type.

### 15.2. Tính PPS và FPS

Tính PPS từng nhóm:
- Temperature: 5.000/10 = 500 PPS.
- Pressure: 5.000/60 ≈ 83,33 PPS.
- Machine state: 5.000/5 = 1.000 PPS.

Tổng 1.583,33 PPS.

Tính FPS:
- Temperature: 500 × 2 = 1.000 field values/s.
- Pressure: 83,33 × 3 ≈ 250 field values/s.
- Machine state: 1.000 × 1 = 1.000 field values/s.

Tổng khoảng 2.250 field values/s.

### 15.3. Tính point và cardinality

- Point/ngày: khoảng 136,8 triệu.
- Point/30 ngày: khoảng 4,104 tỷ.
- Logical series: 5.000 cho mỗi measurement nếu mỗi sensor tạo một tag set.
- Tổng logical series: khoảng 15.000.
- TSM field-series key ước lượng: 30.000 nếu mọi field key xuất hiện trên mọi tag set tương ứng.

Kiểm tra giả định tag phụ thuộc: site và sensor type không tạo phép nhân độc lập nếu mỗi sensor chỉ thuộc một site/type.

### 15.4. Đo Bpp và dự toán storage

1. Ghi dữ liệu mẫu có đủ ba measurement và đúng tag/field.
2. Chờ TSM compaction hoặc Parquet persistence ổn định.
3. Đo data bytes và số point được chấp nhận.
4. Tính Bpp.
5. Nhân với 4,104 tỷ point để có raw retained data estimate.
6. Cộng index/WAL/compaction/backup/replica phù hợp phiên bản.
7. Giữ free-space headroom và kiểm tra tăng trưởng mỗi tháng.

Nếu benchmark đo được 24 bytes/point, data 30 ngày khoảng 98,5 GB trước các overhead khác. Đây là ví dụ tính toán; số thực tế phải lấy từ dữ liệu đại diện.

### 15.5. Tiêu chí nghiệm thu

- [ ] PPS được tính riêng từng nguồn và tổng.
- [ ] FPS được tính từ số field/point.
- [ ] Point/day và point/retention được tính đúng.
- [ ] Cardinality được tính theo tag set thực tế.
- [ ] Đã nhận diện tag có giá trị gần duy nhất cho mỗi event.
- [ ] Đã đếm field key và đánh giá schema width.
- [ ] Bpp được đo sau compaction/persistence, không lấy từ payload HTTP.
- [ ] Dung lượng có index, WAL, compaction và backup.
- [ ] Đã xác định storage engine và index type theo phiên bản.
- [ ] Đã benchmark peak ingest, query mix và backfill.
## 16. Bài tập tự kiểm tra

### Bài 1 — PPS và FPS

Một workload ghi 800 point/giây, trung bình 5 field/point. FPS là bao nhiêu?

**Đáp án:** 800 × 5 = 4.000 field values/giây.

### Bài 2 — Point mỗi ngày

Một nguồn ghi 250 point/giây. Trong một ngày có bao nhiêu point?

**Đáp án:** 250 × 86.400 = 21.600.000 point/ngày.

### Bài 3 — Cardinality theo tag set

Measurement có 10 site, mỗi site có 100 sensor; mỗi sensor chỉ thuộc một site. Cardinality ước lượng là bao nhiêu?

**Đáp án:** Khoảng 1.000 tag set thực tế, không phải 10 × 1.000. Phải xét tổ hợp site/sensor có tồn tại; sensor đã gắn với một site duy nhất.

### Bài 4 — Tag nguy hiểm

Vì sao `request_id` thường không phù hợp làm tag trong TSM?

**Đáp án:** Mỗi request tạo giá trị mới, có thể sinh gần một series/tag set mới cho mỗi request và làm index/cardinality tăng nhanh.

### Bài 5 — Số field

Tăng từ 2 lên 6 field/point có làm PPS tăng không?

**Đáp án:** Không nếu số point và chu kỳ giữ nguyên. Nhưng FPS tăng gấp 3 và dữ liệu lưu trữ/ingest work tăng.

### Bài 6 — Bpp

10 triệu point sau compaction chiếm 300 MB TSM data. Bpp xấp xỉ bao nhiêu?

**Đáp án:** 300.000.000 / 10.000.000 = 30 bytes/point (theo đơn vị byte decimal).

### Bài 7 — Exact cardinality

Vì sao không nên chạy `SHOW SERIES EXACT CARDINALITY` liên tục trên database lớn?

**Đáp án:** Exact count đọc dữ liệu TSM và tốn tài nguyên; estimated cardinality dùng sketches phù hợp hơn để theo dõi định kỳ.

### Bài 8 — TSI

TSI có làm cardinality không còn ảnh hưởng đến hiệu năng không?

**Đáp án:** Không. TSI chuyển index sang disk và giảm áp lực RAM so với inmem, nhưng index, cache, I/O và truy vấn nhiều series vẫn tốn tài nguyên.

### Bài 9 — InfluxDB 3 Core

Có thể dùng ngưỡng 1 triệu series của InfluxDB 1.x inmem làm giới hạn chung cho InfluxDB 3 Core không?

**Đáp án:** Không. Core dùng storage engine Parquet/columnar và không có cùng giới hạn inmem series index. Cần kiểm tra table/column, wide/sparse schema và tài nguyên thực tế.

### Bài 10 — Batch size Core

Tài liệu InfluxDB 3 Core gợi ý batch write bao nhiêu?

**Đáp án:** Khoảng 10.000 line protocol lines hoặc 10 MB, tùy ngưỡng nào đạt trước; cần benchmark workload cụ thể.

### Bài 11 — Storage provision

Vì sao không thể lấy `PPS × retention × bytes trong HTTP payload` để chốt ổ đĩa TSM?

**Đáp án:** Payload chưa được nén và không bao gồm/không phản ánh chính xác index, WAL, compaction và storage encoding. Cần đo bytes/point sau compaction bằng schema representative.

### Bài 12 — InfluxDB 3 schema width

InfluxDB 3 Core có tối đa bao nhiêu columns mỗi table theo tài liệu hiện hành?

**Đáp án:** 500 columns tổng cộng, gồm time column và tối đa 499 tag/field columns.
## 17. Checklist sizing trước production

- [ ] Ghi rõ version, edition và storage engine.
- [ ] Tách point/s, field values/s và write requests/s.
- [ ] Tính PPS trung bình, peak, burst và backfill.
- [ ] Đếm field/point, field key và tag value.
- [ ] Ước lượng distinct tag-set combinations theo measurement.
- [ ] Tìm tag có ID ngẫu nhiên hoặc giá trị gần unique.
- [ ] Đo cardinality bằng công cụ đúng phiên bản.
- [ ] Xác định inmem hay TSI cho TSM 1.x.
- [ ] Đo Bpp sau compaction/persistence.
- [ ] Tính retention points và dung lượng theo schema group.
- [ ] Cộng index, WAL, compaction, backup và replication.
- [ ] Đảm bảo SSD/IOPS, RAM và free-space headroom.
- [ ] Benchmark query đồng thời với ingest và backfill.
- [ ] Kiểm tra batch size, flush interval, gzip và retry của Telegraf.
- [ ] Với Core, kiểm tra table count, 500-column limit và Parquet/object storage cost.

## 18. Ghi nhớ

- PPS đếm point; FPS đếm field value. Một point có thể chứa nhiều field.
- Field key count, field value count và series cardinality là ba đại lượng khác nhau.
- Cardinality tăng theo tổ hợp tag set thực tế, không đơn thuần theo số tag key.
- Trong TSM, cardinality ảnh hưởng index, RAM và metadata; TSI giảm áp lực RAM nhưng không loại bỏ chi phí.
- Tính point/day và point/retention từ PPS; đo bytes/point sau compaction bằng schema đại diện.
- Dung lượng còn cần index, WAL, compaction, backup, replication và headroom.
- InfluxDB 1.x/2.x OSS TSM khác storage Parquet của InfluxDB 3 Core.
- Core hỗ trợ tag cardinality rất lớn nhưng vẫn cần schema hẹp, đồng nhất; giới hạn 500 columns/table và 2.000 tables tổng.
- Batch, timestamp precision, gzip, NTP và pre-processing tác động tới ingest.
- Hardware sizing là hướng dẫn benchmark, không phải cam kết hiệu năng. Đo đúng workload trước khi chốt capacity.
## Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Hardware sizing: CPU, RAM, IOPS, writes/s, series và storage](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/)
2. [InfluxDB 1 OSS — InfluxQL cardinality commands: estimated và exact](https://docs.influxdata.com/influxdb/v1/query_language/spec/)
3. [InfluxDB 1 OSS — Configure InfluxDB: inmem, TSI, series limits, WAL và TSM](https://docs.influxdata.com/influxdb/v1/administration/config/)
4. [InfluxDB 1 OSS — Line protocol và performance tips](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
5. [InfluxDB OSS v2 — Storage engine: WAL, cache, TSM, TSI và compaction](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/)
6. [InfluxDB OSS v2 — FAQ: series cardinality và memory](https://docs.influxdata.com/influxdb/v2/reference/faq/)
7. [Flux — influxdb.cardinality()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/cardinality/)
8. [InfluxDB 3 Core — Schema design: tags, fields, wide/sparse schemas](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
9. [InfluxDB 3 Core — Database, table và column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/)
10. [InfluxDB 3 Core — Storage engine và Parquet durability](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/)
11. [InfluxDB 3 Core — Optimize writes: batch, tag order, precision và gzip](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/)

*Hardware sizing và giới hạn inmem trong bài áp dụng cho InfluxDB 1 OSS; không phải mặc định cho mọi bản managed hoặc InfluxDB 3. Các giới hạn 500 columns/table, 2.000 tables và batch 10.000 lines/10 MB là tài liệu InfluxDB 3 Core hiện hành. Bpp trong ví dụ là số đo benchmark giả định, không phải hệ số nén cố định. Bài chưa qua Content QA chuyên môn STEP 6 NEW.*
