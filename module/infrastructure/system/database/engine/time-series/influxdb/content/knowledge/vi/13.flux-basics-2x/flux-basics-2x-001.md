# Vai trò của Flux trong InfluxDB 2.x và ranh giới với InfluxDB 3

> **Chương:** Flux cơ bản (2.x)  
> **Phạm vi:** Xác định Flux nằm ở đâu trong InfluxDB 2.x, vì sao Flux là ngôn ngữ truy vấn và xử lý dữ liệu chính của thế hệ này, cách Flux tham gia vào query, task và monitoring, và những gì phải thay đổi khi chuyển sang InfluxDB 3.  
> **Thông điệp quan trọng:** Flux tiếp tục được hỗ trợ trong InfluxDB 1.x/2.x ở chế độ bảo trì. Flux **không được hỗ trợ chính thức trong InfluxDB 3**; các sản phẩm v3 dùng SQL và InfluxQL.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Flux là ngôn ngữ functional scripting dùng để truy vấn, biến đổi và phân tích dữ liệu; phân biệt Flux với line protocol, InfluxQL và storage engine.
2. Mô tả vai trò của Flux trong InfluxDB 2.x: Data Explorer, HTTP query API, CLI/client libraries, scheduled tasks và monitoring checks.
3. Hiểu dữ liệu Flux trả về dưới dạng stream of tables và vì sao group key ảnh hưởng đến kết quả của các phép biến đổi.
4. Nhận biết cách Flux làm việc với bucket, measurement, tags, fields và timestamp trong mô hình dữ liệu InfluxDB 2.x.
5. Chọn Flux hoặc InfluxQL trong môi trường 2.x theo mục đích và mức tương thích.
6. Giải thích trạng thái maintenance mode, phạm vi hỗ trợ và ranh giới với InfluxDB 3.
7. Lập danh mục Flux queries/tasks/checks cần chuyển đổi và kiểm chứng kết quả bằng SQL hoặc InfluxQL khi nâng cấp lên v3.

## 2. Flux là gì và giải quyết vấn đề nào?

Flux là ngôn ngữ lập trình dạng functional, hướng tới truy vấn, phân tích và xử lý dữ liệu chuỗi thời gian. Trong InfluxDB 2.x, Flux là ngôn ngữ chính để:

- Chọn dữ liệu từ bucket và giới hạn khoảng thời gian.
- Lọc theo measurement, field, tag hoặc điều kiện tùy biến.
- Nhóm dữ liệu theo thiết bị, khu vực, cảm biến hoặc các chiều khác.
- Tính trung bình, tổng, min/max, percentile và các thống kê theo cửa sổ thời gian.
- Đổi hình dạng dữ liệu bằng pivot, map, keep, drop, union và join.
- Tạo chuỗi xử lý có thể tái sử dụng bằng biến, function, package và tham số.
- Chạy script theo lịch để downsample, phát hiện bất thường hoặc tạo dữ liệu dẫn xuất.
- Tạo check để đánh giá trạng thái và cung cấp dữ liệu cho notification rules.

Flux không phải định dạng ghi dữ liệu. Producer/Telegraf vẫn gửi point bằng line protocol hoặc output/plugin tương ứng; Flux đọc và xử lý dữ liệu đã có trong bucket. Flux cũng không phải storage engine: việc lưu trữ, index và compaction thuộc InfluxDB engine.

### 2.1. Phân biệt bốn thành phần thường bị nhầm

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Line protocol** | Định dạng ghi point vào InfluxDB | factory_sensor,site=hcm temperature_c=28.6 1735689600000000000 |
| **Flux** | Ngôn ngữ truy vấn và biến đổi dữ liệu | from(bucket: "sensor_lab") |> range(start: -1h) |
| **InfluxQL** | Ngôn ngữ truy vấn kiểu SQL dành cho InfluxDB, hỗ trợ tương thích | SELECT MEAN(temperature_c) FROM factory_sensor |
| **Storage/query engine** | Lưu dữ liệu và thực thi truy vấn bên trong sản phẩm | TSM engine trong InfluxDB 2.x |

Flux là một lớp làm việc với dữ liệu. Nó không thay thế line protocol khi ingest và không biến InfluxDB 2.x thành một hệ quản trị SQL tổng quát.

## 3. Flux nằm ở đâu trong InfluxDB 2.x?

~~~mermaid
flowchart TD
    A["Telegraf / SDK / Producer"] --> B["Write API / Line protocol"]
    B --> C["Bucket trong InfluxDB 2.x"]
    C --> D["Flux query engine"]
    D --> E["Data Explorer / Script Editor"]
    D --> F["HTTP Query API / CLI / Client"]
    D --> G["Scheduled Tasks"]
    D --> H["Monitoring Checks"]
    G --> I["Bucket dữ liệu dẫn xuất"]
    H --> J["Statuses / Notification Rules"]
~~~

Flux tham gia vào nhiều điểm của vòng đời dữ liệu:

| Khu vực InfluxDB 2.x | Vai trò của Flux | Kết quả |
|---|---|---|
| Data Explorer | Query Builder tạo truy vấn và Script Editor chạy Flux script | Bảng hoặc biểu đồ để khám phá dữ liệu |
| HTTP query API | Nhận Flux script qua /api/v2/query | Kết quả dạng annotated CSV |
| CLI và client libraries | Chạy query trong automation hoặc ứng dụng | Tích hợp với pipeline phân tích |
| Tasks | Thực thi Flux script theo lịch | Downsample, transform hoặc tạo dữ liệu dẫn xuất |
| Checks | Đánh giá dữ liệu theo điều kiện và gán mức trạng thái | Status trong system bucket |
| Notification rules | Đọc trạng thái check và gửi thông báo | Email, endpoint hoặc kênh tích hợp đã cấu hình |

Flux là một phần quan trọng trong trải nghiệm InfluxDB 2.x vì nó liên kết truy vấn tương tác, tự động hóa xử lý và monitoring trên cùng một ngôn ngữ.

## 4. Vì sao Flux phù hợp với mô hình bucket của InfluxDB 2.x?

InfluxDB 2.x tổ chức dữ liệu trong **organization** và **bucket**. Bucket chứa các point có measurement, tag set, field set và timestamp. Flux dùng from() để chọn bucket, sau đó tạo một pipeline biến đổi kết quả.

Ví dụ dữ liệu cảm biến:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000
factory_sensor,site=hcm,device=s18 temperature_c=29.1,humidity_pct=60.8 1735689600000000000
factory_sensor,site=hn,device=s21 temperature_c=27.4,humidity_pct=63.2 1735689600000000000
~~~

Trong Flux, dữ liệu InfluxDB thường có các cột hệ thống:

| Cột | Ý nghĩa |
|---|---|
| _time | Timestamp của point |
| _measurement | Tên measurement |
| _field | Tên field đang được biểu diễn |
| _value | Giá trị của field |
| Các cột tag | Tag key như site, device, host |
| _start, _stop | Biên thời gian được dùng trong truy vấn |

Một point có nhiều fields thường xuất hiện thành nhiều hàng trong bảng Flux: mỗi hàng biểu diễn một field/value tại timestamp và tag set tương ứng. Vì vậy Flux thường xử lý dữ liệu ở dạng **long/table stream**, sau đó có thể dùng pivot() để đưa các field thành các cột riêng nếu ứng dụng cần dạng wide.

## 5. Mô hình thực thi: stream of tables

Flux không chỉ trả về một bảng phẳng. Kết quả của nguồn dữ liệu là một **stream of tables**:

- Stream là tập hợp không hoặc nhiều bảng.
- Mỗi table có các cột và hàng.
- Mỗi cột có kiểu dữ liệu xác định.
- Group key xác định các cột dùng để chia dữ liệu thành những bảng riêng.
- Mọi hàng trong cùng table có cùng giá trị ở các cột group key.

Ví dụ một bucket có dữ liệu từ ba thiết bị. Sau from() và range(), các bảng có thể được chia theo measurement, field và tag values. Khi chạy mean(), Flux tính trung bình riêng trong từng table. Nếu cần tính trung bình chung giữa các thiết bị, phải thay đổi grouping trước khi aggregate.

### 5.1. Pipeline và toán tử pipe-forward

Toán tử |> chuyển kết quả của bước trước làm input cho bước sau:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r.site == "hcm")
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Đọc từ trên xuống:

1. from() chọn bucket.
2. range() giới hạn dữ liệu trong một giờ gần nhất.
3. filter() giữ measurement cần phân tích.
4. filter() tiếp theo giữ field nhiệt độ.
5. filter() tiếp theo giữ site HCM.
6. aggregateWindow() tính trung bình theo từng cửa sổ năm phút.

Pipeline dễ đọc vì mỗi bước có một nhiệm vụ rõ. Có thể lưu một phần pipeline vào biến hoặc function để tái sử dụng.

### 5.2. Group key ảnh hưởng kết quả

Ví dụ muốn tính trung bình nhiệt độ theo site, không tách riêng từng device:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

group(columns: ["site"]) đặt lại cách chia table. Nếu bỏ bước này, các tag còn trong group key có thể khiến phép tính được thực hiện riêng theo device. Đây là nguyên nhân thường gặp khi một query cho nhiều kết quả hơn dự kiến.

## 6. Flux giải quyết các phép biến đổi vượt quá truy vấn chọn/lọc cơ bản

Flux phù hợp khi dữ liệu cần nhiều bước xử lý có thứ tự hoặc khi kết quả cần đổi hình dạng.

| Nhu cầu | Hàm/nhóm hàm thường dùng | Ý nghĩa |
|---|---|---|
| Chọn nguồn | from() | Đọc bucket |
| Giới hạn thời gian | range() | Bắt buộc nên có biên thời gian cho truy vấn InfluxDB |
| Lọc dữ liệu | filter() | Lọc measurement, field, tag, giá trị |
| Chọn cột | keep(), drop() | Giảm schema đầu ra |
| Đổi giá trị/cột | map() | Tính toán hoặc đổi record |
| Nhóm | group() | Đổi group key |
| Tổng hợp theo thời gian | aggregateWindow() | Downsample theo cửa sổ |
| Đổi long thành wide | pivot() | Field trở thành các cột |
| Ghép dữ liệu | join package, union() | Kết hợp streams theo điều kiện hoặc nối dòng |
| Sắp xếp/chọn điểm | sort(), last(), first() | Lấy kết quả theo thứ tự hoặc selector |

### 6.1. Đổi dữ liệu long thành wide với pivot

Một point có temperature_c và humidity_pct thường được biểu diễn thành hai hàng với _field và _value. Nếu muốn mỗi timestamp/device là một hàng có cả hai field:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        (r._field == "temperature_c" or r._field == "humidity_pct")
    )
    |> pivot(
        rowKey: ["_time", "site", "device"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
~~~

Sau pivot(), output có thể chứa cột temperature_c và humidity_pct thay cho cặp _field/_value. Cần chọn row key đủ để không gộp nhầm hai thiết bị hoặc hai thời điểm.

### 6.2. Ghép hai stream

Khi cần kết hợp hai phép đo theo thời gian hoặc theo tag, Flux có các hàm trong package join. Ví dụ có thể join stream nhiệt độ với stream độ ẩm theo _time và device.

Join cần chú ý:

- Hai stream phải có group key tương thích; đôi khi cần group() trước khi join.
- Cột trùng tên cần được xử lý để tránh mơ hồ.
- Inner join bỏ hàng không có cặp tương ứng; outer join giữ hàng thiếu đối tác bằng giá trị mặc định/null.
- Join trên dữ liệu có cardinality lớn hoặc time range rộng có thể tốn bộ nhớ và thời gian.

Không dùng join chỉ để trình bày dashboard nếu hai field đã có thể pivot() từ cùng một nguồn. Chọn phép biến đổi đơn giản nhất đáp ứng yêu cầu.

## 7. Flux được chạy ở đâu trong InfluxDB 2.x?

### 7.1. Data Explorer

Data Explorer có hai cách xây dựng truy vấn:

- **Query Builder:** chọn bucket, time range, measurement, tags và fields bằng giao diện.
- **Script Editor:** viết và chạy Flux trực tiếp; phù hợp khi cần function, biến, nhiều bước biến đổi hoặc package.

Query Builder hữu ích để khám phá nhanh. Khi logic phức tạp, lưu script trong version control và dùng CLI/API để có thể review, test và triển khai lặp lại.

### 7.2. HTTP Query API

InfluxDB 2.x nhận Flux qua endpoint POST /api/v2/query. Request thường có:

| Thành phần | Giá trị |
|---|---|
| Method | POST |
| Path | /api/v2/query?org=<ORG> hoặc dùng orgID |
| Authorization | Token <API_TOKEN> |
| Content-Type | application/vnd.flux |
| Accept | application/csv |
| Body | Flux script dạng text |

Ví dụ:

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/query?org=plant_lab' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary 'from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")'
~~~

Query API trả kết quả dạng **annotated CSV**. Các dòng annotation như #datatype, #group, #default mô tả kiểu cột, group key và giá trị mặc định. Đây không phải CSV thuần chỉ có một header row; client cần hiểu annotation nếu muốn giữ đúng kiểu và grouping.

### 7.3. CLI và client libraries

CLI có thể chạy Flux script trực tiếp:

~~~bash
influx query '
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
'
~~~

Client libraries có thể gửi Flux query, nhận annotated CSV và chuyển kết quả thành cấu trúc của ngôn ngữ ứng dụng. Khi triển khai production:

- Đặt token qua secret store/environment, không hard-code.
- Giới hạn time range và số cột cần trả về.
- Dùng timeout/cancellation để tránh truy vấn treo.
- Kiểm soát kích thước result; nén gzip khi kết quả đủ lớn và client hỗ trợ.
- Không xây dựng query bằng cách nối chuỗi input người dùng chưa kiểm soát.

## 8. Flux Tasks: tự động hóa xử lý dữ liệu trong InfluxDB 2.x

Tasks là một trong những ứng dụng quan trọng nhất của Flux trong InfluxDB 2.x. Task chạy script theo lịch để xử lý dữ liệu định kỳ, ví dụ:

- Downsample metrics thô thành dữ liệu 5 phút/1 giờ.
- Tạo measurement dẫn xuất cho dashboard.
- Phát hiện giá trị bất thường.
- Kiểm tra điều kiện và tạo trạng thái.
- Gửi dữ liệu hoặc notification tới dịch vụ khác.

Ví dụ task tính trung bình nhiệt độ mỗi 5 phút và ghi kết quả vào bucket khác:

~~~flux
option task = {
    name: "factory_temperature_rollup",
    every: 1h,
    offset: 5m,
}

from(bucket: "sensor_lab")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
    |> to(bucket: "sensor_rollups")
~~~

Task chạy mỗi giờ, truy vấn khoảng dữ liệu tương ứng và ghi các điểm tổng hợp vào bucket đích. offset có thể trì hoãn lịch chạy để dữ liệu đến trễ từ edge devices có thời gian hoàn tất.

### 8.1. Task không phải message queue

Task chạy theo lịch; nó không thay thế broker hoặc transaction log. Cần thiết kế:

- Cửa sổ dữ liệu task đọc có đủ overlap để xử lý dữ liệu đến trễ không?
- Chạy lại cùng cửa sổ có tạo point trùng hay ghi đè dữ liệu dẫn xuất không?
- Task có hoàn thành trước lần chạy kế tiếp không?
- Bucket đích có retention phù hợp không?
- Có theo dõi lỗi và lịch sử lần chạy không?

Nếu task không chạy hoặc chạy chậm, dữ liệu gốc trong bucket nguồn có thể vẫn tồn tại. Hãy kiểm tra task status/log và có kế hoạch replay cho các khoảng bị bỏ lỡ.

## 9. Flux trong monitoring checks và notifications

InfluxDB 2.x có mô hình monitoring gồm checks, notification rules và notification endpoints:

1. Check truy vấn dữ liệu và gán mức trạng thái như crit, warn, info, ok.
2. InfluxDB lưu kết quả check vào measurement statuses trong system bucket _monitoring.
3. Notification rule đọc statuses và quyết định có gửi thông báo hay không.
4. Notification endpoint xác định nơi gửi thông báo.

Flux cung cấp phần truy vấn/điều kiện cho check. Ví dụ minh họa một check đánh giá nhiệt độ mới nhất theo thiết bị:

~~~flux
import "influxdata/influxdb/monitor"

from(bucket: "sensor_lab")
    |> range(start: -5m)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device"])
    |> last()
    |> monitor.check(
        crit: (r) => r._value > 85.0,
        warn: (r) => r._value > 75.0,
        info: (r) => false,
        ok: (r) => r._value <= 75.0,
        messageFn: (r) => "Factory sensor temperature threshold check",
    )
~~~

Đây là phần query minh họa; khi tạo check trong UI/API cần chọn đúng loại check, organization, notification rule và endpoint. Nếu nguồn có giá trị null hoặc không có point trong cửa sổ năm phút, cần thiết kế riêng trạng thái stale/missing-data; không mặc định “không có hàng” nghĩa là OK.

## 10. Flux và InfluxQL trong InfluxDB 2.x

InfluxDB 2.x hỗ trợ Flux và có các API tương thích InfluxQL. Hai ngôn ngữ có vai trò khác nhau:

| Tiêu chí | Flux | InfluxQL |
|---|---|---|
| Phong cách | Functional pipeline/script | SQL-like statement |
| Nguồn dữ liệu | Bucket qua from() | Database/retention policy qua DBRP mapping trong 2.x |
| Biến đổi nhiều bước | Tự nhiên qua |> và functions | Chủ yếu qua SELECT, WHERE, GROUP BY, subqueries và functions |
| Join/pivot/logic | Có các package và table transformations | Hạn chế hơn, tùy phiên bản và compatibility surface |
| Automation trong 2.x | Dùng cho Tasks và nhiều monitoring workflows | Dùng chủ yếu cho query tương thích/đọc dữ liệu |
| Phù hợp | Pipeline biến đổi và xử lý phức tạp trong v2 | Tái sử dụng query/client v1 hoặc truy vấn SQL-like đơn giản |

### 10.1. Vì sao InfluxQL trong v2 cần DBRP?

InfluxDB 2.x lưu dữ liệu theo bucket, trong khi InfluxQL được thiết kế cho mô hình database + retention policy. DBRP mapping ánh xạ một cặp database/retention policy sang bucket tương ứng để API tương thích v1 có thể truy vấn.

Điều đó có nghĩa một ứng dụng InfluxQL cũ có thể cần cấu hình DBRP trước khi dùng trong v2. Không nhầm DBRP mapping với việc tạo thêm một bucket hay sao chép dữ liệu.

### 10.2. Chọn ngôn ngữ trong v2

- Dùng Flux khi cần pipeline biến đổi nhiều bước, pivot/join, task hoặc query logic dựa trên bucket.
- Dùng InfluxQL khi đang duy trì ứng dụng v1-compatible, query SELECT/GROUP BY đơn giản và đã có DBRP mapping.
- Đừng viết mới một hệ thống phụ thuộc Flux mà không ghi nhận kế hoạch vòng đời và khả năng chuyển đổi, vì Flux hiện ở maintenance mode.

## 11. Ranh giới với InfluxDB 3: Flux không còn là query language được hỗ trợ

InfluxDB 3 là thế hệ engine mới, có storage/query architecture khác với InfluxDB 2.x. Theo tài liệu InfluxData hiện hành:

- InfluxDB 3 hỗ trợ **SQL và InfluxQL**.
- **Flux không được hỗ trợ chính thức trên các sản phẩm InfluxDB 3**.
- InfluxDB Cloud Serverless có thể vẫn chạy được một số Flux behavior trong một số trường hợp, nhưng điều đó không được hỗ trợ chính thức hoặc tối ưu cho v3; không thiết kế production dựa trên khả năng tình cờ này.
- Nếu chuyển sang v3 và đang dùng Flux queries/tasks, phải chuyển đổi chúng sang SQL, InfluxQL hoặc một cơ chế xử lý khác.

| Khả năng | InfluxDB 2.x | InfluxDB 3 |
|---|---|---|
| Flux query | Được hỗ trợ | Không được hỗ trợ chính thức |
| Flux Tasks | Được hỗ trợ | Không mang trực tiếp sang v3 |
| InfluxQL | Có qua compatibility/DBRP mapping và theo giới hạn phiên bản | Được hỗ trợ |
| SQL | Không phải query language native của v2 | Query language chính, dựa trên engine SQL của v3 |
| Query model | Bucket và stream of tables trong Flux | Table/column và SQL/InfluxQL |
| Monitoring/automation | Flux scripts, tasks và checks của v2 | Dùng cơ chế được sản phẩm v3 cung cấp hoặc xử lý ngoài database |

### 11.1. Flux đang ở maintenance mode có nghĩa gì?

Flux **không bị tuyên bố End-of-Life**. InfluxData tiếp tục hỗ trợ Flux cho InfluxDB 1.x và 2.x trong thời gian tới, nhưng:

- Không phát triển tính năng Flux mới.
- Tiếp tục cung cấp security patches và xử lý các lỗi nghiêm trọng theo maintenance period.
- Trọng tâm phát triển sản phẩm mới của InfluxData nằm ở InfluxDB 3 và các ngôn ngữ SQL/InfluxQL.

Do đó, một hệ thống đang chạy InfluxDB 2.x với Flux không cần tự động dừng hoặc chuyển ngay. Tuy nhiên, phải hiểu đây là công nghệ đang được bảo trì và đưa chi phí chuyển đổi vào kế hoạch vòng đời.

### 11.2. Vì sao Flux không được đưa sang v3?

InfluxDB 3 là bản viết lại lớn của storage/query engine, tập trung vào hiệu năng ingest, nén, truy vấn và khả năng mở rộng. InfluxData chọn SQL native và tiếp tục InfluxQL do nhu cầu hệ sinh thái. Flux không được mang sang kiến trúc v3.

Vì vậy, không có một chế độ tương thích native để gửi nguyên Flux script tới InfluxDB 3 rồi mong query engine v3 thực thi như v2.

## 12. Chuyển đổi tư duy từ Flux sang SQL/InfluxQL

Khi chuyển v2 sang v3, không chỉ thay endpoint. Cần chuyển logic của query và cách dữ liệu được biểu diễn.

### 12.1. Cùng một bài toán: trung bình nhiệt độ mỗi 5 phút

Flux trong InfluxDB 2.x:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

SQL trong InfluxDB 3 (giả sử measurement được biểu diễn thành table và field temperature_c là cột):

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS time,
    site,
    device,
    avg(temperature_c) AS mean_temperature_c
FROM factory_sensor
WHERE
    time >= now() - INTERVAL '1 hour'
    AND site = 'hcm'
GROUP BY 1, site, device
ORDER BY 1, site, device;
~~~

InfluxQL trong InfluxDB 3:

~~~sql
SELECT
    MEAN("temperature_c")
FROM "factory_sensor"
WHERE
    time >= now() - 1h
    AND "site" = 'hcm'
GROUP BY time(5m), "device"
~~~

Hai truy vấn có cùng ý định nghiệp vụ, nhưng không phải phép thay thế cú pháp từng ký tự:

- Flux v2 lọc field qua _field và đọc giá trị ở _value.
- InfluxDB 3 dùng schema dạng cột; field temperature_c là cột trong table.
- aggregateWindow() được biểu diễn bằng date_bin() + aggregate + GROUP BY trong SQL hoặc GROUP BY time() trong InfluxQL.
- Cần kiểm tra lại group dimensions, window boundary, nulls và cách xử lý cửa sổ rỗng.

### 12.2. Bảng ánh xạ khái niệm

| Flux trong v2 | SQL trong v3 | InfluxQL trong v3 |
|---|---|---|
| from(bucket: ...) | FROM table | FROM measurement |
| range(start: ..., stop: ...) | WHERE time >= ... AND time < ... | WHERE time >= ... AND time < ... |
| filter(fn: ...) | WHERE | WHERE |
| group(columns: ...) | GROUP BY hoặc PARTITION BY tùy mục tiêu | GROUP BY tag/time |
| aggregateWindow(every: ..., fn: mean) | date_bin() + aggregate + GROUP BY | MEAN() + GROUP BY time() |
| map() | SELECT expressions / CASE / functions | SELECT expressions và functions được hỗ trợ |
| pivot() | Chọn field columns trực tiếp hoặc SQL reshape | Không có ánh xạ trực tiếp cho mọi trường hợp |
| join package | SQL JOIN | Hạn chế hơn, tùy InfluxQL feature support |
| last() | Selector/query có ordering và giới hạn phù hợp | LAST() |
| to(bucket: ...) | Ghi qua write API hoặc cơ chế xử lý phù hợp | INTO không phải lựa chọn chung cho v3; kiểm tra API ghi |

Bảng là hướng dẫn chuyển đổi ý nghĩa, không phải cam kết mọi hàm Flux đều có một hàm SQL/InfluxQL cùng tên.

## 13. Flux Tasks khi chuyển sang InfluxDB 3

Flux Task không thể mang nguyên script và lịch chạy sang InfluxDB 3. Cần phân loại mục đích task:

| Mục đích task v2 | Cách đánh giá khi chuyển sang v3 |
|---|---|
| Downsample dữ liệu thô | Đo khả năng truy vấn dữ liệu gốc trực tiếp; hiệu năng v3 có thể giảm nhu cầu lưu rollup, nhưng cần kiểm chứng chi phí và latency |
| Tạo measurement dẫn xuất | Viết lại bằng SQL/InfluxQL và write API hoặc xử lý ngoài database |
| Kiểm tra ngưỡng/cảnh báo | Dùng monitoring/alerting được hỗ trợ bởi sản phẩm v3 hoặc hệ thống alert bên ngoài |
| Join dữ liệu nhiều nguồn | Viết lại bằng SQL JOIN hoặc xử lý ở tầng ứng dụng |
| Gọi HTTP/service khác | Chuyển sang scheduler/job hoặc workflow service; không kỳ vọng Flux task chạy trên v3 |
| Tính toán phức tạp nhiều bước | Đánh giá SQL, Processing Engine nếu sản phẩm v3 được chọn có hỗ trợ, hoặc application pipeline |

Không nên giữ task chỉ vì nó đã tồn tại. Trước tiên xác định task tạo ra giá trị nào: dashboard nhanh hơn, giảm retention cost, alert, hay tích hợp hệ thống khác. Có task downsampling cũ mà v3 có thể truy vấn raw data đủ nhanh; task khác vẫn cần vì business logic hoặc downstream phụ thuộc.

## 14. Quy trình kiểm kê và migration Flux

Trước khi thay đổi engine, lập inventory theo từng nơi có thể chứa Flux:

1. Query trong Data Explorer và Script Editor.
2. Dashboard/visualization dùng Flux query.
3. Client applications gọi /api/v2/query.
4. CLI scripts và deployment repository.
5. Flux Tasks, task schedules và bucket đầu ra.
6. Monitoring checks, notification rules và endpoints.
7. Custom Flux functions/packages và các nguồn dữ liệu ngoài InfluxDB.

### 14.1. Phân loại mức độ quan trọng

| Nhóm | Câu hỏi |
|---|---|
| Interactive query | Người dùng có cần kết quả real-time hoặc biểu đồ hiện tại không? |
| Scheduled task | Nếu task ngừng chạy, dữ liệu dẫn xuất hoặc quy trình nào bị ảnh hưởng? |
| Alert/check | Có cảnh báo an toàn/SLO nào phụ thuộc query này không? |
| Application API | Ứng dụng nào phụ thuộc annotated CSV hoặc schema kết quả? |
| External integration | Flux có gọi HTTP/CSV/nguồn ngoài nào không? |
| Low-use/obsolete | Có thể loại bỏ query/task trước khi migration không? |

### 14.2. Chuyển đổi và kiểm chứng

- Lưu bản Flux gốc và kết quả mẫu trước khi chuyển đổi.
- Xác định bucket, measurement, field, tag và time range tương ứng với table/columns trong v3.
- Viết lại logic bằng SQL/InfluxQL hoặc xử lý ngoài database.
- So sánh cùng time range, timezone, filter và grouping.
- Kiểm tra count, min/max, mean, null, missing intervals và boundary của time windows.
- So sánh kết quả theo tag/device, không chỉ tổng số hàng.
- Kiểm tra dashboards, alerts và API consumers với schema mới.
- Chạy song song trong thời gian đánh giá nếu có thể, rồi mới chuyển consumer.
- Gỡ task/check cũ chỉ sau khi xác nhận không còn downstream phụ thuộc.

### 14.3. Những sai lệch thường gặp khi chuyển đổi

| Sai lệch | Nguyên nhân |
|---|---|
| Số hàng khác nhau | Flux group key khác SQL GROUP BY hoặc pivot làm thay đổi row shape |
| Trung bình khác | Khác null handling, filter field, duplicate points hoặc cửa sổ thời gian |
| Timestamp lệch | Khác origin/time zone/window boundary |
| Không có cột tag | Mapping tag/field giữa mô hình v2 và table v3 chưa đúng |
| Query trả dữ liệu quá nhiều | Thiếu time predicate hoặc bỏ filter tag/measurement |
| Task tạo dữ liệu lặp | Job chạy lại cùng cửa sổ nhưng logic write không idempotent |
| Alert không hoạt động | Check/notification workflow chưa được thay thế |

## 15. Thực hành: xác định ranh giới v2/v3

### Bước 1 — Chạy Flux trên InfluxDB 2.x

~~~bash
influx query '
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
'
~~~

Kết quả được trả về qua CLI. Quan sát _time, _measurement, _field, _value và các tag columns.

### Bước 2 — Gửi Flux qua HTTP API v2

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/query?org=plant_lab' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary 'from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")'
~~~

Quan sát annotated CSV và các annotation rows. Nếu ứng dụng parse CSV, không được bỏ qua #datatype/#group khi các metadata này quan trọng.

### Bước 3 — Chạy SQL tương đương trên InfluxDB 3

~~~bash
influxdb3 query --database sensor_lab \
  "SELECT time, site, device, temperature_c
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC
   LIMIT 100"
~~~

InfluxDB 3 Core/Enterprise/Cloud dùng SQL và InfluxQL cho truy vấn. Lệnh trên không nhận Flux script; cần viết SQL theo table/column schema của database v3.

### Bước 4 — Đối chiếu kết quả

So sánh cùng time range và điều kiện:

- Số điểm/row theo từng device.
- Min, max, mean của nhiệt độ.
- Timestamp đầu/cuối.
- Các tag columns có bị đổi tên hoặc đổi kiểu không.
- Dữ liệu thiếu và khoảng thời gian không có điểm.

Không coi hai query là tương đương chỉ vì cùng trả về một biểu đồ gần giống. Phải kiểm tra schema và quy tắc tổng hợp.

## 16. Câu hỏi thường gặp

### Flux có bị ngừng hỗ trợ không?

Không. Flux ở maintenance mode và vẫn được hỗ trợ cho InfluxDB 1.x/2.x trong thời gian tới. Không có phát triển tính năng mới; security patches và critical fixes tiếp tục theo maintenance policy.

### Có thể chạy Flux trong InfluxDB 3 không?

Flux không được hỗ trợ chính thức trên các sản phẩm InfluxDB 3. Một số behavior có thể còn hoạt động ở Cloud Serverless nhưng không được hỗ trợ hoặc tối ưu; không dùng điều đó làm nền tảng cho production.

### Có cần bỏ InfluxDB 2.x ngay vì Flux maintenance mode không?

Không. InfluxDB 2 OSS vẫn là lựa chọn phù hợp cho workload đang cần Flux. Chỉ nên đánh giá migration khi có nhu cầu cụ thể về v3 và sau khi kiểm kê các query/tasks/checks phụ thuộc Flux.

### InfluxDB 3 dùng ngôn ngữ nào?

SQL là ngôn ngữ chính; InfluxQL cũng được hỗ trợ cho truy vấn kiểu InfluxDB v1. Flux không được hỗ trợ chính thức.

### Có thể chuyển Flux Task thành SQL rồi chạy tự động trong v3 không?

Chuyển query logic sang SQL mới chỉ giải quyết phần truy vấn. Cần thiết kế thêm scheduler/job hoặc cơ chế processing phù hợp với sản phẩm v3 để thay thế lịch chạy, retry, state và notification của task cũ.

## 17. Tài liệu tham khảo chính thức

1. [Get started with Flux and InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/get-started/).
2. [Get started querying data with Flux](https://docs.influxdata.com/influxdb/v2/get-started/query/).
3. [Flux data model — streams, tables, columns, rows and group keys](https://docs.influxdata.com/flux/v0/get-started/data-model/).
4. [Execute Flux queries with the InfluxDB v2 API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/).
5. [Annotated CSV returned by Flux queries](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/).
6. [Get started with InfluxDB tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/).
7. [Monitor data and send alerts in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/monitor-alert/).
8. [Query with InfluxQL in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).
9. [The future of Flux — maintenance mode and InfluxDB 3 support](https://docs.influxdata.com/flux/v0/future-of-flux/).
10. [Which InfluxDB 3 should I use? — supported query languages and migration](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
11. [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/).
12. [Aggregate data with SQL in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/).
13. [InfluxDB 3 Core SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).

**Điểm chốt:** Flux là ngôn ngữ truy vấn và xử lý trung tâm của InfluxDB 2.x, nối Data Explorer, API, CLI, tasks và monitoring trên mô hình bucket. Flux vẫn được hỗ trợ trong v1/v2 nhưng đang ở maintenance mode. InfluxDB 3 sử dụng SQL và InfluxQL; không hỗ trợ Flux chính thức. Vì vậy, khi đánh giá nâng cấp, hãy kiểm kê toàn bộ query, task, check và consumer đang phụ thuộc Flux, rồi chuyển đổi và đối soát logic trước khi đổi engine.
