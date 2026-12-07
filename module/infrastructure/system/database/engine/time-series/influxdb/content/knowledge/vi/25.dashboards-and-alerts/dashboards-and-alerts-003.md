# Biến dashboard, bộ lọc tag và khoảng thời gian động

> **Chương:** Dashboard và cảnh báo  
> **Phạm vi:** InfluxDB OSS 2.x và InfluxDB Cloud (TSM), sử dụng dashboard UI và Flux. Bài tập trung vào custom dashboard variables, Query/Map/CSV variable, lọc tag theo lựa chọn người dùng và ba biến thời gian dựng sẵn. Các cú pháp của Chronograf/InfluxDB 1.x, Grafana và InfluxDB 3 được phân biệt riêng để tránh dùng nhầm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích dashboard variable thay đổi phần nào của Flux query và vì sao nên dùng biến thay cho sửa query thủ công.
2. Phân biệt custom variables với các biến dựng sẵn `v.timeRangeStart`, `v.timeRangeStop` và `v.windowPeriod`.
3. Tạo Query variable lấy giá trị tag từ bucket bằng `schema.tagValues()` hoặc `schema.measurementTagValues()`.
4. Tạo Map variable để hiển thị nhãn dễ hiểu nhưng dùng ID hoặc giá trị kỹ thuật trong query.
5. Tạo CSV variable cho danh sách tĩnh không cần truy vấn dữ liệu.
6. Tham chiếu biến trong Flux bằng `v.variableName` hoặc `v["variableName"]`.
7. Kết hợp bộ lọc tag, measurement, field và khoảng thời gian trong cùng một dashboard cell.
8. Dùng `v.windowPeriod` để tự điều chỉnh độ mịn của dữ liệu theo time range và kích thước cell.
9. Tổ chức dashboard nhiều cell dùng chung một bộ lọc, chia sẻ URL có biến và chọn múi giờ phù hợp.
10. Chẩn đoán biến rỗng, query không đổi khi đổi lựa chọn, dữ liệu bị cắt theo thời gian và dashboard chạy chậm.
11. Phân biệt cú pháp dashboard variable của InfluxDB 2.x với Chronograf, Grafana và InfluxDB 3.

## 2. Dashboard variable giải quyết vấn đề gì?

Một dashboard thường có nhiều cell cùng hiển thị dữ liệu từ một nhóm thiết bị, khu vực hoặc loại metric. Nếu mỗi cell hard-code tag value riêng, người vận hành phải sửa nhiều query khi muốn chuyển từ nhà máy A sang nhà máy B hoặc từ cảm biến này sang cảm biến khác.

Dashboard variable cho phép thay đổi một phần query thông qua dropdown ở dashboard. Query cell tham chiếu giá trị đã chọn; khi người dùng đổi lựa chọn, các cell dùng biến đó được chạy lại với context mới.

Ví dụ một dashboard giám sát nhiệt độ có thể dùng chung các biến:

| Biến | Vai trò | Giá trị ví dụ |
|---|---|---|
| `v.site` | Chọn nhà máy | `plant-a` |
| `v.sensorId` | Chọn cảm biến | `s-017` |
| `v.timeRangeStart` | Bắt đầu khoảng truy vấn | thời điểm do time picker đặt |
| `v.timeRangeStop` | Kết thúc khoảng truy vấn | thời điểm do time picker đặt |
| `v.windowPeriod` | Khoảng gom điểm cho biểu đồ | tự tính theo khoảng thời gian và chiều rộng cell |

Các cell có thể cùng dùng `v.site`, nhưng mỗi cell lọc measurement hoặc field khác nhau. Người vận hành chỉ cần đổi site một lần để cả dashboard chuyển sang site mới.

### 2.1. Biến dashboard không phải tag hoặc field

Tag và field là dữ liệu được ghi trong InfluxDB. Dashboard variable là tham số giao diện được cung cấp cho query.

- Tag `site` có thể chứa `plant-a`, `plant-b`.
- Dashboard variable `site` giữ lựa chọn hiện tại của người dùng, ví dụ `plant-a`.
- Flux filter so sánh cột tag `r.site` với giá trị biến `v.site`.

Tạo variable không tự tạo tag, không ghi dữ liệu và không thay đổi schema trong bucket.

### 2.2. Phạm vi phiên bản

Các cú pháp `v.variableName`, `v.timeRangeStart`, `v.timeRangeStop` và `v.windowPeriod` trong bài là dashboard variables của InfluxDB OSS 2.x UI và InfluxDB Cloud (TSM). Không mặc định những biến này hoạt động trong mọi sản phẩm InfluxData hoặc mọi công cụ dashboard.

## 3. Cách InfluxDB 2.x đưa biến vào Flux query

InfluxDB UI lưu các predefined variables và custom variables trong một record `v` gắn với dashboard. Flux cell query tham chiếu chúng bằng dot notation hoặc bracket notation.

Ví dụ:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.site)
~~~

Khi người dùng chọn `plant-a`, `v.site` cung cấp giá trị đó cho query. Khi đổi sang `plant-b`, cùng một query được chạy lại với lựa chọn mới.

### 3.1. Dot notation và bracket notation

Hai cách sau đều tham chiếu một custom variable:

~~~flux
v.site
~~~

~~~flux
v["site"]
~~~

Dot notation ngắn và dễ đọc. Bracket notation hữu ích khi tên biến cần truy cập qua biểu thức hoặc khi muốn giữ cách viết nhất quán với record key có ký tự đặc biệt.

Tên variable phải bắt đầu bằng chữ cái hoặc dấu gạch dưới. Không đặt tên trùng các từ khóa Flux như `and`, `import`, `not`, `return`, `option`, `test`, `empty`, `in`, `or`, `package` hoặc `builtin`. Tên biến phải duy nhất trong phạm vi quản lý của organization.

### 3.2. Biến được dùng trong dashboard cell query

Khi mở Script Editor, tab Variables nằm cạnh tab Functions. Chọn biến trong tab này để chèn đúng tham chiếu vào query và xem giá trị hiện được chọn.

Trong dashboard, các dropdown biến hiển thị ở phần điều khiển phía trên. Thay đổi một lựa chọn sẽ ảnh hưởng đến những cell có query tham chiếu biến đó.

### 3.3. Biến không tự lọc query

Khai báo biến `site` không làm query tự thêm điều kiện site. Query phải tham chiếu biến rõ ràng:

~~~flux
|> filter(fn: (r) => r.site == v.site)
~~~

Nếu cell không dùng `v.site`, đổi dropdown site sẽ không thay đổi kết quả cell đó. Đây là nguyên nhân thường gặp khi một dashboard chỉ cập nhật một số biểu đồ sau khi đổi bộ lọc.

## 4. Ba loại custom variable

InfluxDB 2.x hỗ trợ ba loại custom dashboard variable: Query, Map và CSV. Chọn loại theo nguồn giá trị cần cung cấp.

| Loại | Nguồn giá trị | Dùng khi |
|---|---|---|
| Query | Kết quả Flux query, lấy từ cột `_value` | Tag values, measurements hoặc danh sách được sinh từ dữ liệu |
| Map | Các cặp key/value định nghĩa trong CSV | Hiển thị nhãn thân thiện nhưng query cần ID hoặc giá trị kỹ thuật |
| CSV | Danh sách tĩnh dạng CSV | Môi trường, nhóm thiết bị hoặc trạng thái có tập lựa chọn cố định |

Các loại này chỉ khác cách tạo danh sách lựa chọn. Cách tham chiếu trong dashboard cell vẫn là `v.variableName`.

## 5. Query variable: lấy tag values từ bucket

Query variable phù hợp nhất khi danh sách lựa chọn được sinh từ dữ liệu đang có trong InfluxDB. Ví dụ danh sách nhà máy, phòng, host hoặc sensor ID.

### 5.1. Tạo biến site bằng schema.tagValues()

Giả sử bucket `factory-raw` chứa measurement `sensor_reading` với tag `site`. Tạo Query variable tên `site` bằng Flux:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: -30d,
)
~~~

`schema.tagValues()` trả về các giá trị duy nhất của tag trong bucket. Kết quả là một bảng với cột `_value`; Query variable sử dụng cột này để tạo danh sách dropdown.

Các tham số quan trọng:

- `bucket`: bucket cần tra cứu.
- `tag`: tag key cần lấy values.
- `predicate`: tùy chọn lọc metadata, ví dụ giới hạn theo measurement.
- `start`: thời điểm sớm nhất được xét; mặc định của hàm là `-30d`.
- `stop`: thời điểm kết thúc; mặc định là `now()` và không bao gồm đúng thời điểm stop.

### 5.2. Lấy tag values trong một measurement cụ thể

Nếu tag key được dùng ở nhiều measurement, `schema.measurementTagValues()` giới hạn truy vấn trong measurement:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory-raw",
    measurement: "sensor_reading",
    tag: "sensor_id",
    start: -30d,
)
~~~

Hàm này trả danh sách tag values cho measurement chỉ định, cũng dưới dạng một cột `_value`. Dùng nó để tạo variable `sensorId`.

Các hàm trong package `schema` lấy metadata từ ngữ cảnh InfluxDB và không chạy trong Flux REPL độc lập. Khi thử chúng, chạy trong Data Explorer/InfluxDB query context thay vì coi lỗi trong REPL là bằng chứng bucket không có tag.

### 5.3. Chọn khoảng lịch sử cho danh sách biến

Schema functions mặc định tìm trong 30 ngày gần nhất. Điều này có nghĩa một sensor đã ngừng gửi dữ liệu hơn 30 ngày có thể không xuất hiện trong dropdown nếu không thay `start`.

Chọn khoảng thời gian theo nghiệp vụ:

~~~flux
// Chỉ liệt kê tag values đã xuất hiện trong 90 ngày gần nhất.
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: -90d,
)
~~~

Hoặc quét từ Unix epoch nếu cần mọi giá trị còn có thể tìm trong bucket:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: time(v: 0),
)
~~~

Truy vấn toàn bộ lịch sử có thể tốn công hơn bucket lớn. Chỉ dùng khi cần danh sách inventory lịch sử; nếu danh sách lựa chọn cần phản ánh thiết bị đang hoạt động, khoảng thời gian ngắn hơn thường phù hợp.

### 5.4. Query variable phải trả về cột _value

Query variable chỉ đọc các giá trị trong cột `_value`. Nếu query tạo cột tên khác, đổi tên hoặc map cột đó thành `_value`.

Ví dụ lấy tên bucket:

~~~flux
buckets()
    |> rename(columns: {name: "_value"})
    |> keep(columns: ["_value"])
~~~

Nếu query trả nhiều Flux tables, variable chỉ dùng table đầu tiên. Dùng `group()` để gộp các bảng thành một table trước khi trả kết quả nếu logic query yêu cầu:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -30d)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> keep(columns: ["site"])
    |> distinct(column: "site")
    |> rename(columns: {site: "_value"})
    |> group()
~~~

Không dùng predefined dashboard variables trong Query variable definition. Query variable được tính để xây danh sách lựa chọn; tài liệu InfluxDB yêu cầu không tham chiếu các predefined dashboard variables trong chính truy vấn tạo biến.

## 6. Map variable: nhãn dễ hiểu và giá trị kỹ thuật

Map variable dùng danh sách cặp key/value theo định dạng CSV. Key hiển thị trong dropdown; value được sử dụng khi query xử lý biến.

Ví dụ muốn hiển thị tên khu vực thân thiện nhưng filter theo mã site:

~~~csv
Nhà máy phía Bắc,plant-north
Nhà máy phía Nam,plant-south
Trung tâm dữ liệu,dc-central
~~~

Tạo variable tên `siteCode`. Người dùng chọn `Nhà máy phía Bắc`, còn query nhận giá trị map tương ứng `plant-north`.

Flux cell:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.siteCode)
~~~

Map variable phù hợp khi:

- Tag chứa mã ID dài hoặc khó nhớ.
- Tên hiển thị cho người vận hành cần dùng ngôn ngữ nghiệp vụ.
- Cần ánh xạ tên môi trường sang giá trị cấu hình nội bộ.
- Tập lựa chọn nhỏ, thay đổi có kiểm soát.

Map variable không truy vấn bucket để tự cập nhật key/value. Khi inventory thay đổi, người quản trị phải cập nhật danh sách map.

## 7. CSV variable: danh sách tĩnh

CSV variable dùng danh sách CSV làm nguồn lựa chọn. Ví dụ dashboard chỉ có hai môi trường:

~~~csv
development,staging,production
~~~

Hoặc mỗi giá trị trên một dòng:

~~~text
development
staging
production
~~~

Trong query:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r.environment == v.environment)
~~~

CSV variable hữu ích khi danh sách không được lưu trong InfluxDB, chẳng hạn:

- Môi trường deployment.
- Nhóm dịch vụ do đội vận hành định nghĩa.
- Chế độ hiển thị cố định.
- Tập giá trị nhỏ dùng trong một dashboard.

Nếu danh sách lấy từ tag values thay đổi thường xuyên, ưu tiên Query variable để tránh phải cập nhật thủ công.

## 8. Tạo và quản lý biến trong UI

Có hai luồng phổ biến để tạo biến:

### 8.1. Tạo Query variable từ Data Explorer

1. Mở Data Explorer trong InfluxDB UI.
2. Dùng Query Builder hoặc Script Editor để tạo Flux query trả về danh sách cần chọn.
3. Chọn Table visualization hoặc View Raw Data để xem rõ cột `_value`.
4. Chọn Save As ở góc trên.
5. Chọn Variable.
6. Nhập tên biến, ví dụ `site`.
7. Chọn Create.

Đây là cách thuận tiện khi query variable đã được thử và trả kết quả đúng.

### 8.2. Tạo biến trong Settings

1. Mở Settings trong navigation.
2. Chọn tab Variables.
3. Nhập tên biến.
4. Chọn loại Query, Map hoặc CSV.
5. Nhập Flux query, cặp map hoặc danh sách CSV tương ứng.
6. Chọn Create.

Tên biến phải duy nhất và tuân theo quy tắc đặt tên của Flux. Không dùng từ khóa dành riêng của Flux làm tên biến.

### 8.3. Xem, cập nhật, export và import

- Xem biến trong Settings > Variables hoặc trong tab Variables của Script Editor.
- Chọn một biến để cập nhật tên, loại và nội dung.
- Export biến thành JSON để chuyển cấu hình giữa môi trường.
- Import JSON khi tạo biến ở một organization khác hoặc phục hồi cấu hình.

Variables được scope theo organization. Khi chuyển dashboard sang organization khác, xác minh biến đã tồn tại trong organization đích; không giả định biến tự được tạo chỉ vì query cell tham chiếu cùng tên.

### 8.4. Gắn giá trị biến vào URL dashboard

Khi một biến được áp dụng, InfluxDB UI thêm tham số dạng:

~~~text
&vars[site]=plant-a
~~~

URL có thể được chia sẻ để người khác mở dashboard với lựa chọn đã đặt. Kiểm tra quyền truy cập dashboard và dữ liệu trước khi chia sẻ. Không đặt token hoặc secret vào variable hay URL.

## 9. Ba predefined dashboard variables điều khiển thời gian

InfluxDB UI cung cấp ba biến dựng sẵn cho dashboard cell:

| Biến | Nguồn giá trị | Dùng cho |
|---|---|---|
| **v.timeRangeStart** | Time Range selector | Tham số **start** của **range()** |
| **v.timeRangeStop** | Time Range selector, mặc định là **now** | Tham số **stop** của **range()** |
| **v.windowPeriod** | Tính từ thời lượng query và chiều rộng cell | **every** hoặc **period** của các hàm window/aggregate |

Ba biến này được UI điều khiển. Không cần tạo custom variable có tên tương tự và không hard-code chúng thành chuỗi thời gian trong query cell.

### 9.1. v.timeRangeStart

**v.timeRangeStart** là cận bắt đầu của khoảng thời gian do time picker chọn. Dùng nó trong **range(start: ...)** để query thay đổi khi người dùng chọn Past 15m, Past 24h hoặc Custom Time Range.

### 9.2. v.timeRangeStop

**v.timeRangeStop** là cận kết thúc. Mặc định là thời điểm hiện tại; khi người dùng chọn khoảng tuyệt đối, biến này phản ánh mốc kết thúc đã chọn.

Trong Flux, stop của **range()** là cận trên không bao gồm điểm có timestamp đúng bằng stop. Luôn truyền cả start và stop để query tuân theo đầy đủ khoảng thời gian dashboard.

### 9.3. v.windowPeriod

**v.windowPeriod** là khoảng cửa sổ dùng để gom dữ liệu. UI tính giá trị dựa trên thời lượng query và chiều rộng pixel của cell. Khi người dùng mở rộng time range, window thường lớn hơn để biểu đồ không cố vẽ quá nhiều điểm.

Dùng biến này trong **aggregateWindow()**:

~~~flux
|> aggregateWindow(
    every: v.windowPeriod,
    fn: mean,
    createEmpty: false,
)
~~~

Không dùng **v.windowPeriod** thay cho **range()**. Nó điều khiển độ phân giải tổng hợp, còn timeRangeStart/Stop giới hạn dữ liệu đầu vào.

## 10. Bộ lọc tag động trong Flux

Giả sử dữ liệu được ghi theo schema:

~~~text
sensor_reading,site=plant-a,sensor_id=s-017 temperature_c=28.4,humidity_pct=62.1 1796630400000
~~~

Trong đó:

- **site** và **sensor_id** là tags.
- **temperature_c** và **humidity_pct** là fields.
- **_measurement** là **sensor_reading**.
- **_time** là timestamp.

### 10.1. Query một tag

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.site)
    |> filter(fn: (r) => r._field == "temperature_c")
~~~

Đổi lựa chọn **site** sẽ đổi tag value dùng trong filter. Measurement và field vẫn cố định.

### 10.2. Kết hợp nhiều tag filters

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site and
        r.sensor_id == v.sensorId
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "temperature_mean")
~~~

Query này có thể dùng hai Query variables **site** và **sensorId**. Các điều kiện trong một predicate được kết hợp bằng **and**; nếu muốn lấy một trong hai tag value cố định, dùng **or** theo logic truy vấn.

### 10.3. Bracket notation khi tham chiếu cột

Flux cho phép truy cập cột bằng dot notation hoặc bracket notation:

~~~flux
|> filter(fn: (r) => r.site == v.site)
~~~

~~~flux
|> filter(fn: (r) => r["site"] == v["site"])
~~~

Bracket notation có ích khi query được sinh từ công cụ hoặc khi tên cột được biểu diễn dưới dạng chuỗi. Với tên tag đơn giản, dot notation thường dễ đọc hơn.

### 10.4. Lọc field cũng có thể động

Field key là cột **_field**, không phải tag. Có thể tạo Query/CSV variable **field** rồi dùng:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == v.site)
    |> filter(fn: (r) => r._field == v.field)
    |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
~~~

Chỉ dùng danh sách field có kiểu dữ liệu tương thích với phép aggregate đã chọn. Ví dụ **mean** phù hợp với numeric fields; không dùng cùng một biến field để trộn số đo float với trạng thái string hoặc boolean rồi áp dụng mean.

## 11. Xây một dashboard sensor có nhiều cell dùng chung biến

Ví dụ dashboard nhà máy có các cell:

| Cell | Measurement | Field | Variables |
|---|---|---|---|
| Nhiệt độ trung bình | sensor_reading | temperature_c | site, sensorId, time range |
| Độ ẩm trung bình | sensor_reading | humidity_pct | site, sensorId, time range |
| Điện áp pin | sensor_status | battery_v | site, sensorId, time range |
| Số cảm biến hoạt động | sensor_status | online | site, time range |

Các cell dùng cùng **v.site** và **v.timeRangeStart/Stop**, nhưng chọn measurement/field tương ứng. Khi đổi site, người vận hành xem được toàn bộ trạng thái của nhà máy mới mà không phải mở từng cell để sửa query.

### 11.1. Query cell nhiệt độ

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "temperature_mean")
~~~

### 11.2. Query cell độ ẩm

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "humidity_pct" and
        r.site == v.site
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "humidity_mean")
~~~

### 11.3. Query cell theo một sensor

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site and
        r.sensor_id == v.sensorId
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "sensor_temperature")
~~~

Nếu variable **sensorId** không thuộc site đã chọn, query có thể trả về rỗng. Đây là kết quả hợp lệ của bộ lọc; cần chọn sensor tồn tại trong site đó hoặc thiết kế danh sách sensor phù hợp với cách vận hành.

## 12. Khoảng thời gian động và độ phân giải biểu đồ

### 12.1. Luôn gắn range với time picker

Không hard-code **-1h** trong dashboard cell nếu người dùng cần điều khiển khoảng thời gian từ dashboard:

~~~flux
// Khoảng cố định: không thay đổi theo time picker.
from(bucket: "factory-raw")
    |> range(start: -1h)
~~~

~~~flux
// Khoảng động: tuân theo time picker của dashboard.
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
~~~

Dùng khoảng cố định có thể hữu ích cho một cell chuyên biệt, nhưng nó sẽ không phản ánh đúng mọi lựa chọn time range của người dùng.

### 12.2. Tự điều chỉnh số điểm bằng v.windowPeriod

Nếu query trả tất cả raw points trong một khoảng nhiều ngày, một cell có chiều rộng vài trăm pixel có thể nhận quá nhiều điểm để hiển thị rõ. Dùng aggregateWindow với window period do UI tính:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
~~~

Khi người dùng chọn một giờ, window có thể nhỏ; khi chọn ba mươi ngày, window tự lớn hơn. Điều này giúp cân bằng độ chi tiết và lượng dữ liệu gửi về visualization.

### 12.3. Chọn hàm aggregate theo ý nghĩa metric

| Metric | Hàm thường dùng | Ý nghĩa |
|---|---|---|
| Nhiệt độ, độ ẩm | mean | Giá trị trung bình trong mỗi window |
| CPU peak hoặc nhiệt độ tối đa | max | Giá trị cao nhất trong window |
| Điện áp thấp nhất | min | Giá trị thấp nhất trong window |
| Counter tăng dần | last hoặc difference/increase theo logic counter | Trạng thái cuối hoặc mức tăng |
| Số event trong window | count | Số điểm/event quan sát được |

Không dùng mean cho mọi field chỉ vì đó là lựa chọn mặc định dễ nhớ. Chọn aggregate theo ý nghĩa nghiệp vụ và kiểm tra kết quả bằng raw data.

### 12.4. createEmpty

**createEmpty: false** làm cho các window không có điểm dữ liệu không được tạo ra trong kết quả aggregate. Điều này thường giúp biểu đồ gọn hơn khi sensor gửi không đều.

Nếu cần biểu diễn khoảng mất dữ liệu như một khoảng trống trên timeline, không thay khoảng trống bằng số 0 nếu số 0 không có ý nghĩa vật lý. Hãy chọn visualization và cách xử lý empty windows sao cho người xem phân biệt được zero thật với không có dữ liệu.

## 13. Bộ lọc tag và hiệu năng query

### 13.1. Giới hạn dữ liệu sớm

Một query dashboard nên có:

1. **from()** trỏ đúng bucket.
2. **range()** giới hạn thời gian theo time picker.
3. Filter measurement.
4. Filter field.
5. Filter tag theo biến.
6. Aggregate nếu visualization không cần raw points.

Ví dụ:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r.site == v.site)
    |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
~~~

Khoảng thời gian càng rộng và số series càng lớn, query càng phải xử lý nhiều dữ liệu. Không dùng toàn bộ lịch sử mặc định cho một dashboard overview nếu người xem thường chỉ cần vài giờ hoặc vài ngày.

### 13.2. Chọn tag phù hợp để lọc

Các tag thường phù hợp làm dropdown:

- **site**, **building**, **room**, **line**.
- **host**, **cluster**, **namespace**.
- **sensor_id** khi inventory có giới hạn và người dùng cần drill down.
- **device_type** hoặc **sensor_model** với số lượng giá trị vừa phải.

Không tạo variable từ tag có hàng triệu giá trị như UUID của từng event hoặc request. Dropdown quá lớn khó sử dụng và truy vấn metadata cũng tốn kém.

### 13.3. Dùng measurementTagValues để giảm danh sách

Nếu cùng tag key tồn tại ở nhiều measurement, dùng **schema.measurementTagValues()** thay vì liệt kê toàn bộ tag values trong bucket. Ví dụ chỉ lấy sensor ID trong **sensor_reading**:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory-raw",
    measurement: "sensor_reading",
    tag: "sensor_id",
    start: -30d,
)
~~~

Điều này làm danh sách variable gắn với measurement cụ thể, giảm giá trị không liên quan.

### 13.4. Tránh tag cardinality không kiểm soát

Dashboard variable không gây cardinality tăng. Cardinality tăng do schema ghi dữ liệu, đặc biệt khi đưa giá trị gần như duy nhất cho mỗi point vào tag.

Nếu cần lọc theo một thuộc tính có quá nhiều giá trị:

- Xem xét có thực sự cần dropdown liệt kê toàn bộ hay không.
- Chia dashboard theo nhóm inventory.
- Dùng một tag cấp cao hơn để giới hạn phạm vi.
- Không thêm tag UUID mới cho mỗi reading chỉ để có thể lọc từng record.

## 14. Bộ lọc nhiều điều kiện và logic lựa chọn

Có thể kết hợp một biến với điều kiện cố định:

~~~flux
|> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r._field == "temperature_c" and
    r.site == v.site and
    r.sensor_type == "thermocouple"
)
~~~

Hoặc kết hợp nhiều biến:

~~~flux
|> filter(fn: (r) =>
    r.site == v.site and
    r.building == v.building and
    r.sensor_id == v.sensorId
)
~~~

Khi nhiều variable cùng có dropdown, hãy ghi rõ quan hệ lựa chọn. Ví dụ **sensorId** có thể tồn tại ở nhiều site; nếu người dùng chọn sensor thuộc site khác, kết quả sẽ rỗng. Dashboard cần hiển thị tiêu đề/note rõ ràng để người vận hành biết các filter đang áp dụng.

### 14.1. Không giả định variable tự tạo quan hệ phụ thuộc

Query variable được tính từ query riêng. Không giả định chọn **site** sẽ tự động làm dropdown **sensorId** đổi theo nếu cấu hình variable không có logic lọc tương ứng. Với danh sách cần phụ thuộc theo site, thiết kế truy vấn và variable theo các khả năng được UI/server hỗ trợ ở đúng release; kiểm tra trực tiếp kết quả danh sách trước khi đưa vào dashboard.

### 14.2. Không nhầm giá trị hiển thị với giá trị query

Với Map variable, người dùng nhìn thấy key nhưng query dùng value. Khi debug, xem giá trị variable thực tế trong Script Editor/Variables tab, đặc biệt khi key là nhãn tiếng Việt còn value là mã site.

## 15. Điều khiển time range, timezone và refresh trên dashboard

Time picker và dashboard refresh là hai điều khiển khác nhau:

- Time picker thay đổi khoảng dữ liệu được query thông qua **v.timeRangeStart** và **v.timeRangeStop**.
- Refresh chạy lại các cell theo khoảng thời gian và variable hiện tại.

### 15.1. Chọn khoảng thời gian

Người dùng có thể chọn khoảng thời gian tương đối từ dropdown hoặc chọn Custom Time Range. Custom range cho phép nhập thời điểm bắt đầu và kết thúc với độ chính xác tới nanosecond.

Khi query cell dùng cả hai predefined time variables, kết quả bám theo khoảng được chọn. Nếu chỉ dùng **range(start: v.timeRangeStart)**, Flux mặc định stop là now; vì vậy một khoảng tuyệt đối có stop ở quá khứ có thể không được tôn trọng như mong đợi. Với dashboard cell, truyền cả start và stop.

### 15.2. Chọn timezone

Dashboard UI cho phép chọn Local hoặc UTC. Timezone điều khiển cách hiển thị/nhập thời gian trên dashboard và custom time range; dữ liệu timestamp vẫn cần được hiểu theo instant thời gian thống nhất.

Với đội vận hành ở nhiều múi giờ:

- Chọn UTC cho dashboard dùng chung giữa nhiều khu vực.
- Chọn Local cho màn hình theo dõi tại một site nếu người xem cần đối chiếu giờ địa phương.
- Ghi rõ timezone trong dashboard note hoặc tên cell nếu dùng khoảng tuyệt đối.
- Không tự cộng/trừ offset vào timestamp trong Flux chỉ vì người xem đổi timezone hiển thị.

### 15.3. Refresh thủ công và tự động

InfluxDB OSS 2.x UI có thao tác refresh toàn bộ dashboard hoặc refresh riêng một cell. Tài liệu InfluxDB Cloud (TSM) còn mô tả Set Auto Refresh với refresh interval và inactivity timeout; tùy deployment/UI release, các lựa chọn tự động có thể khác nhau.

Auto refresh chạy lại query theo chu kỳ cấu hình; nó không tự thay đổi ý nghĩa của tag filter. Chọn refresh interval theo tần suất dữ liệu mới và khả năng chịu tải của InfluxDB. Ví dụ dashboard sensor gửi dữ liệu mỗi 10 giây không nhất thiết phải query mỗi giây. Nếu nhiều màn hình kiosk cùng refresh quá thường xuyên, tổng query load có thể tăng đáng kể.

### 15.4. Presentation mode

Presentation mode hiển thị dashboard toàn màn hình, ẩn navigation và phù hợp với màn hình giám sát cố định. Trước khi bật, đặt đúng time range, timezone, variables và refresh behavior mà deployment hỗ trợ để người xem không phải thao tác thường xuyên.

## 16. Chia sẻ dashboard và quản lý cấu hình biến

### 16.1. Chia sẻ link có biến

Khi áp dụng một variable, URL có thể chứa query parameter dạng:

~~~text
?orgID=...&vars[site]=plant-a
~~~

Khi gửi link cho người khác, xác minh:

- Người nhận có quyền truy cập InfluxDB organization và dashboard.
- Variable value còn hợp lệ.
- Bucket được query vẫn tồn tại.
- Khoảng thời gian đang chọn phù hợp với mục đích xem.

URL có variable chỉ chia sẻ lựa chọn giao diện; nó không cấp quyền truy cập bucket và không thay thế token.

### 16.2. Export/import để chuyển môi trường

Có thể export variable thành JSON từ Settings > Variables, rồi import vào organization đích. Sau khi import:

1. Kiểm tra tên biến có trùng không.
2. Kiểm tra bucket/measurement/tag trong Query variable có tồn tại ở môi trường mới.
3. Kiểm tra các Map variable có value đúng với mã site ở môi trường đích.
4. Mở dashboard cell và xác minh mọi tham chiếu variable vẫn hợp lệ.

Không chỉ import variable mà quên chuyển dashboard cell query; query vẫn phải tham chiếu đúng tên biến.

### 16.3. Quy ước đặt tên

Dùng tên ngắn, ổn định và có ý nghĩa:

| Tên biến | Mục đích |
|---|---|
| site | Nhà máy/khu vực |
| building | Tòa nhà |
| sensorId | ID cảm biến |
| host | Máy chủ |
| environment | Môi trường deployment |
| measurement | Measurement nếu dashboard cần chọn động |
| field | Field key nếu các lựa chọn có kiểu tương thích |

Tránh đặt tên biến quá chung như value, data hoặc x khi dashboard có nhiều filter. Tên rõ giúp đọc query và xử lý lỗi nhanh hơn.

## 17. Phân biệt cú pháp giữa InfluxDB UI, Chronograf và Grafana

Các công cụ có cách nội suy template khác nhau. Không sao chép nguyên query từ công cụ này sang công cụ khác mà không đổi syntax.

| Công cụ/phiên bản | Cú pháp biến | Ghi chú |
|---|---|---|
| InfluxDB OSS 2.x UI / Cloud TSM | **v.site**, **v.timeRangeStart**, **v.windowPeriod** | Dashboard variables được đưa vào Flux v record |
| Chronograf với InfluxQL | **:host:** hoặc cú pháp template tương ứng | Template variables của Chronograf |
| Chronograf với Flux | **dashboardTime**, **upperDashboardTime**, **autoInterval** | Khác predefined variables của InfluxDB 2.x; Chronograf không hỗ trợ custom template variables trong Flux query |
| Grafana | **$site**, **${site}** và Grafana time macros | Syntax do Grafana/data source quản lý |
| InfluxDB 3 Explorer | Theo tài liệu Explorer của release đang chạy | Không giả định v2 dashboard v.* có cùng hành vi |

### 17.1. Chronograf và InfluxDB 1.x

Chronograf dùng các template variables riêng. Với Flux dashboard cell trong Chronograf:

- **dashboardTime** là cận dưới của time range.
- **upperDashboardTime** là cận trên khi dùng absolute time range.
- **autoInterval** điều khiển window interval theo refresh/time range.

Chronograf khuyến nghị truyền cả dashboardTime và upperDashboardTime vào range() để tôn trọng upper bound đã chọn. Chronograf không hỗ trợ custom template variables trong Flux query; điều này khác InfluxDB 2.x UI.

Ví dụ Flux trong Chronograf:

~~~flux
from(bucket: "telegraf/autogen")
    |> range(start: dashboardTime, stop: upperDashboardTime)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> aggregateWindow(every: autoInterval, fn: mean)
~~~

### 17.2. Chạy Flux query ngoài dashboard

Các biến **v.site** và **v.timeRangeStart** được cung cấp bởi dashboard UI. Khi chạy cùng query trong CLI hoặc API, không có dashboard context tự động.

Để kiểm thử ngoài UI, thay bằng giá trị cụ thể hoặc khai báo biến Flux trong script:

~~~flux
site = "plant-a"
startTime = -1h
stopTime = now()

from(bucket: "factory-raw")
    |> range(start: startTime, stop: stopTime)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == site)
~~~

Nếu query chỉ chạy trong dashboard nhưng lỗi khi gọi qua API, kiểm tra xem query có tham chiếu v.* mà caller ngoài UI chưa thay thế hay không.

## 18. Bảo mật và giới hạn của dashboard variable

Dashboard variable là công cụ lọc/điều khiển query, không phải cơ chế phân quyền dữ liệu.

- Không dùng dropdown site để thay thế bucket authorization.
- Không cho rằng ẩn một variable sẽ ngăn người dùng query tag value khác.
- Token/API authorization vẫn quyết định người dùng được đọc bucket nào.
- Không đặt API token, password, secret key hoặc thông tin nhạy cảm trong CSV/Map variable.
- Không chia sẻ URL chứa thông tin nội bộ không nên công khai.

Nếu người dùng phải chỉ được xem một nhóm site nhất định, thực thi giới hạn ở lớp authorization, tổ chức bucket/organization và identity của người dùng. Dashboard filter chỉ giúp chọn phạm vi trong những dữ liệu mà query identity đã có quyền đọc.

## 19. Chẩn đoán lỗi dashboard variables

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Dropdown không có lựa chọn | Query variable không trả _value, sai bucket/tag hoặc time range mặc định quá ngắn | Xem query trong Data Explorer; kiểm tra bucket/tag và start |
| Chỉ thấy một phần tag values | Query variable trả nhiều tables, UI chỉ dùng table đầu tiên | Thêm group() hoặc dùng schema function trả một table |
| Đổi site nhưng biểu đồ không đổi | Cell query không tham chiếu v.site | Kiểm tra filter predicate của từng cell |
| Query trả rỗng sau khi chọn sensor | sensorId không tồn tại trong site/time range đang chọn | Chọn sensor hợp lệ; kiểm tra danh sách variable |
| Custom absolute time range vẫn có dữ liệu ngoài khoảng | Query không truyền v.timeRangeStop | Dùng range(start: v.timeRangeStart, stop: v.timeRangeStop) |
| Biểu đồ có quá nhiều điểm | Không aggregate hoặc window cố định quá nhỏ | Dùng aggregateWindow(every: v.windowPeriod, ...) |
| Biểu đồ quá thô khi xem 5 phút | Window được hard-code quá lớn | Dùng v.windowPeriod hoặc giảm window theo nhu cầu |
| Biến hoạt động ở organization này nhưng không có ở organization khác | Variables scope theo organization | Tạo/import biến vào organization đích |
| Variable name gây lỗi Flux | Tên trùng reserved keyword hoặc không đúng quy tắc | Đổi tên bắt đầu bằng chữ hoặc dấu gạch dưới hợp lệ, tránh từ khóa Flux |
| Map variable hiển thị đúng nhưng filter không có dữ liệu | Key/value mapping sai hoặc query so sánh nhầm label với mã | Kiểm tra value được map và tag value thật |
| Query chạy ở UI nhưng lỗi qua CLI/API | v.* không được cung cấp ngoài dashboard context | Thay bằng literal hoặc khai báo biến Flux |
| Dashboard chạy chậm khi mở dropdown | Variable query quét bucket rộng hoặc tag có cardinality cao | Thu hẹp measurement, tag, start/stop và số lựa chọn |

### 19.1. Quy trình debug theo thứ tự

1. Mở Data Explorer và chạy Query variable riêng.
2. Xác nhận kết quả có cột _value và có đúng các giá trị cần chọn.
3. Nếu query trả nhiều tables, kiểm tra group key và thêm group() khi phù hợp.
4. Mở dashboard Script Editor, xác nhận đúng tên biến trong tab Variables.
5. Chạy cell query với một literal tag value để xác nhận schema.
6. Thay literal bằng v.variableName.
7. Kiểm tra cả v.timeRangeStart và v.timeRangeStop.
8. Kiểm tra aggregate window và số điểm kết quả.
9. Xác minh quyền truy cập bucket riêng biệt với variable filter.

## 20. Bài thực hành: dashboard nhiệt độ theo site và sensor

### Bước 1 — Chuẩn bị dữ liệu

Bucket factory-raw có measurement sensor_reading và các cột:

| Loại | Tên | Ví dụ |
|---|---|---|
| Tag | site | plant-a |
| Tag | sensor_id | s-017 |
| Field | temperature_c | 28.4 |
| Field | humidity_pct | 62.1 |
| Timestamp | _time | thời điểm sensor đo |

### Bước 2 — Tạo Query variable site

Trong Settings > Variables tạo Query variable tên site:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory-raw",
    tag: "site",
    predicate: (r) => r._measurement == "sensor_reading",
    start: -30d,
)
~~~

### Bước 3 — Tạo Query variable sensorId

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory-raw",
    measurement: "sensor_reading",
    tag: "sensor_id",
    start: -30d,
)
~~~

Variable này liệt kê sensor IDs trong measurement. Nếu dashboard có nhiều site, người dùng cần chọn sensor tương ứng với site; query sẽ trả rỗng khi hai lựa chọn không khớp.

### Bước 4 — Tạo dashboard cell

Thêm cell tên Nhiệt độ trung bình và dùng Flux:

~~~flux
from(bucket: "factory-raw")
    |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
    |> filter(fn: (r) =>
        r._measurement == "sensor_reading" and
        r._field == "temperature_c" and
        r.site == v.site and
        r.sensor_id == v.sensorId
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "temperature_mean")
~~~

### Bước 5 — Thêm cell độ ẩm

Sao chép cell hoặc tạo cell mới, đổi _field sang humidity_pct, đổi tên cell thành Độ ẩm trung bình. Giữ nguyên hai variable site/sensorId và predefined time variables để dashboard có hành vi đồng nhất.

### Bước 6 — Kiểm tra time picker

- Chọn Past 15m và xác nhận cell dùng khoảng ngắn.
- Chọn Past 24h và quan sát window period tăng.
- Chọn Custom Time Range có stop ở quá khứ; xác nhận query không trả dữ liệu sau stop.
- Đổi timezone Local/UTC và kiểm tra cách hiển thị thời gian.

### Bước 7 — Chia sẻ trạng thái

Chọn plant-a và s-017, sau đó sao chép URL dashboard. Mở bằng user có quyền truy cập và xác nhận variable selection được giữ lại. Kiểm tra quyền bucket độc lập; URL không cấp quyền dữ liệu.

## 21. Câu hỏi tự đánh giá

1. Dashboard variable trong InfluxDB 2.x được tham chiếu trong Flux bằng gì?  
   **Đáp án:** Record v, ví dụ v.site hoặc v["site"].

2. Query variable lấy dữ liệu từ cột nào?  
   **Đáp án:** Cột _value.

3. Nếu Query variable trả nhiều Flux tables thì UI dùng gì?  
   **Đáp án:** Chỉ dùng table đầu tiên; dùng group() khi cần gom kết quả vào một table.

4. Ba predefined dashboard variables là gì?  
   **Đáp án:** v.timeRangeStart, v.timeRangeStop và v.windowPeriod.

5. v.windowPeriod điều khiển điều gì?  
   **Đáp án:** Khoảng window cho aggregate/windowing, tự tính theo thời lượng query và chiều rộng cell.

6. Khi nào dùng Map variable?  
   **Đáp án:** Khi cần hiển thị key dễ hiểu nhưng dùng value kỹ thuật trong query.

7. schema.tagValues() mặc định truy vấn khoảng lịch sử nào?  
   **Đáp án:** 30 ngày gần nhất nếu không chỉ định start.

8. Vì sao cần truyền cả start và stop vào range?  
   **Đáp án:** Để query tôn trọng cả hai cận của time picker, đặc biệt custom absolute range.

9. Dashboard variable có phải cơ chế phân quyền tag/site không?  
   **Đáp án:** Không. Authorization/token mới kiểm soát quyền đọc bucket.

10. Vì sao query dùng v.site chạy ở dashboard nhưng lỗi khi chạy CLI?  
    **Đáp án:** CLI không tự có dashboard context; cần thay bằng literal hoặc khai báo biến Flux.

## 22. Checklist trước khi đưa dashboard vào vận hành

- [ ] Đã xác định dashboard đang chạy trên InfluxDB OSS 2.x hoặc Cloud TSM.
- [ ] Đã phân biệt cú pháp v2 UI với Chronograf, Grafana và InfluxDB 3.
- [ ] Tên biến hợp lệ, duy nhất và không trùng từ khóa Flux.
- [ ] Query variable trả cột _value.
- [ ] Query variable có kết quả trong khoảng start/stop phù hợp.
- [ ] Nếu query variable trả nhiều tables, đã xử lý group key phù hợp.
- [ ] Tag variable được giới hạn theo measurement nếu cần.
- [ ] Query cell tham chiếu rõ ràng mọi variable cần lọc.
- [ ] Query dùng cả v.timeRangeStart và v.timeRangeStop.
- [ ] Query aggregate dùng v.windowPeriod khi cần giảm mật độ điểm.
- [ ] Field variable chỉ chọn fields tương thích với aggregate.
- [ ] Danh sách dropdown không quá lớn và cardinality được kiểm soát.
- [ ] Map variable key/value đã được kiểm tra với tag values thực tế.
- [ ] Variables đã tồn tại trong đúng organization.
- [ ] Dashboard timezone và refresh interval phù hợp người vận hành.
- [ ] URL chia sẻ không chứa token hoặc secret.
- [ ] Authorization bucket được cấu hình độc lập với dashboard filters.
- [ ] Đã thử đổi variables, time range, timezone và refresh.
- [ ] Đã kiểm tra query latency và số điểm trả về trong khoảng lớn.

## 23. Tài liệu tham khảo chính thức

1. [Use and manage dashboard variables — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/).
2. [Dashboard variable types — Query, Map and CSV](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/variable-types/).
3. [Create a dashboard variable](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/create-variable/).
4. [Common variable queries](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/common-variables/).
5. [Control an InfluxDB dashboard](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/control-dashboard/).
6. [Control an InfluxDB Cloud (TSM) dashboard](https://docs.influxdata.com/influxdb/cloud/visualize-data/dashboards/control-dashboard/).
7. [Get started visualizing data with the InfluxDB UI](https://docs.influxdata.com/influxdb/v2/get-started/visualize/).
8. [schema.tagValues() function](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/tagvalues/).
9. [schema.measurementTagValues() function](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/measurementtagvalues/).
10. [Filter fields and tags with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/).
11. [Use Flux in Chronograf dashboards](https://docs.influxdata.com/influxdb/v1/flux/guides/flux-in-dashboards/).
12. [Chronograf dashboard template variables](https://docs.influxdata.com/chronograf/v1/guides/dashboard-template-variables/).

**Điểm chốt:** Dashboard variable giúp tái sử dụng Flux query với lựa chọn tag và khoảng thời gian thay đổi theo người vận hành. Với InfluxDB 2.x UI, dùng Query/Map/CSV để tạo danh sách lựa chọn, v.timeRangeStart/v.timeRangeStop để giới hạn thời gian và v.windowPeriod để điều chỉnh độ phân giải. Giữ tag cardinality trong tầm kiểm soát, kiểm tra query variable trả _value, và luôn xem dashboard filters là công cụ tương tác chứ không phải cơ chế phân quyền dữ liệu.

