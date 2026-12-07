# Hạn chế dữ liệu quét và kiểm tra khả năng đẩy phép tính xuống bộ máy

> **Chương:** Flux nâng cao (2.x)  
> **Phạm vi:** Giảm lượng dữ liệu InfluxDB phải đọc, giữ các thao tác có thể pushdown ở đầu pipeline Flux, nhận biết điểm chuyển từ storage execution sang xử lý trong bộ nhớ, và đo lường để xác minh tối ưu trên đúng phiên bản InfluxDB 2.x đang chạy.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu được scan, dữ liệu được đưa lên query engine, dữ liệu trung gian và dữ liệu trả về client.
2. Giải thích pushdown là gì và vì sao thứ tự phép toán trong Flux ảnh hưởng lượng dữ liệu truyền từ storage.
3. Giới hạn dữ liệu sớm bằng bucket, time range, measurement, field và tag filters.
4. Viết predicate có giá trị tĩnh để giữ cơ hội pushdown; tránh phép tính hoặc nối chuỗi inline làm filter mất khả năng pushdown.
5. Nhận biết các hàm nặng như map(), reduce(), join(), union() và pivot() nên chạy sau khi dữ liệu đã được thu hẹp hoặc aggregate.
6. Chọn đúng pushdown pattern theo phiên bản InfluxDB/Cloud TSM, không áp dụng một danh sách hàm chung cho mọi release.
7. Dùng Flux profiler khi được hỗ trợ, query logs và benchmark có kiểm soát để so sánh query trước/sau.
8. Phân biệt query trả ít hàng với query thực sự scan ít dữ liệu.

## 2. Vì sao cần hạn chế dữ liệu quét?

Một query có thể chỉ trả về 100 hàng nhưng phải đọc hàng triệu point trước khi lọc, pivot hoặc chọn top 100. Số hàng cuối cùng không thể hiện toàn bộ chi phí.

Ví dụ, bucket sensor_lab lưu một point mỗi giây cho 2.000 cảm biến trong 90 ngày. Nếu query quét toàn bộ khoảng thời gian rồi mới lọc một thiết bị, hệ thống phải đọc lượng dữ liệu lớn hơn nhiều so với nhu cầu của dashboard chỉ cần 15 phút gần nhất.

Phân biệt bốn đại lượng:

| Đại lượng | Ý nghĩa | Điều cần tối ưu |
|---|---|---|
| Series/cardinality được chạm tới | Số series hoặc index entries liên quan đến query | Giới hạn measurement và tag dimensions phù hợp |
| Values/bytes scanned | Lượng dữ liệu storage thực sự phải đọc | Giới hạn time range, field và series ngay tại nguồn |
| Dữ liệu trung gian | Rows/tables Flux giữ và biến đổi trong query engine | Pushdown aggregate/filter, tránh hàm nặng trên tập lớn |
| Rows/bytes trả về | Kết quả gửi cho client | Chọn cột, độ phân giải và giới hạn kết quả phù hợp |

Các đại lượng có liên quan nhưng không thay thế nhau. Ví dụ limit(n: 100) có thể làm kết quả trả về nhỏ, nhưng nếu đặt sau một phép map() đã buộc query đọc và xử lý hàng triệu dòng thì chi phí scan vẫn cao.

## 3. Pushdown là gì?

Pushdown là khả năng chuyển một phép lọc hoặc biến đổi xuống tầng data source/storage để xử lý gần nơi dữ liệu được lưu. Khi thao tác được pushdown, storage có thể loại bớt series, blocks hoặc values trước khi chuyển phần kết quả cần thiết lên Flux query engine.

Nếu pipeline gặp một function không được pushdown, Flux có thể phải kéo dữ liệu từ storage lên bộ nhớ để thực hiện function đó. Các bước tiếp theo thường chạy trên dữ liệu trong memory thay vì tiếp tục được thực hiện ở storage tier.

~~~mermaid
flowchart TD
    A["from(bucket)"] --> B["range + filter tĩnh"]
    B --> C["Storage thực hiện lọc/đọc dữ liệu phù hợp"]
    C --> D["Trả phần dữ liệu cần thiết lên Flux"]
    D --> E{"Gặp operator không pushdown?"}
    E -->|Không| F["Tiếp tục pipeline có thể pushdown"]
    E -->|Có| G["Flux xử lý trong memory"]
    G --> H["map / reduce / join / pivot / custom logic"]
    F --> I["Kết quả"]
    H --> I
~~~

Pushdown không phải một từ khóa để bật/tắt. Nó là quyết định của query planner dựa trên function, tổ hợp function, predicate, data source và phiên bản triển khai.

### 3.1. Pushdown không đồng nghĩa mọi phép toán đều chạy ở storage

- Một số function có thể pushdown độc lập.
- Một số function chỉ pushdown khi đứng trong một tổ hợp cụ thể.
- Một function có thể pushdown ở release này nhưng không ở release khác.
- Một predicate filter() có thể pushdown khi giá trị điều kiện tĩnh, nhưng mất khả năng đó khi predicate thực hiện phép tính inline.
- Sau khi dữ liệu đã chuyển lên Flux memory, một function sau đó không tự động đưa dữ liệu quay lại storage.

Vì vậy, hãy xem pushdown là một đặc tính phải kiểm tra trên query thực tế và đúng phiên bản, không phải điều có thể suy ra chỉ từ tên hàm.

## 4. Thứ tự cơ bản để giảm dữ liệu từ nguồn

Với InfluxDB 2.x, một pipeline thường nên bắt đầu bằng:

1. from() chọn bucket đúng.
2. range() giới hạn time range sớm nhất có thể.
3. filter() lọc measurement, field và tag cần thiết.
4. group() nếu cần đổi cách nhóm series và tổ hợp đó được hỗ trợ pushdown.
5. Aggregate/selector có pushdown pattern phù hợp.
6. Sau đó mới dùng các phép biến đổi cần xử lý trong Flux memory.

Ví dụ query có phạm vi rõ:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm" and
        r.device == "s17"
    )
~~~

Query giới hạn:

- Bucket chỉ chứa dữ liệu của môi trường cảm biến cần đọc.
- Thời gian còn 15 phút.
- Chỉ lấy measurement factory_sensor.
- Chỉ lấy field temperature_c.
- Chỉ lấy site hcm và device s17.

Nếu dashboard thực sự chỉ cần 15 phút gần nhất, không dùng range(start: -90d) rồi trông chờ limit() cắt kết quả cuối cùng.

### 4.1. Giới hạn thời gian trước mọi phép biến đổi

range() thêm _start và _stop vào group key, đồng thời xác định khoảng thời gian storage cần truy vấn. Time range càng rộng, càng nhiều shard/blocks/points có thể được xét.

| Nhu cầu | Ví dụ time range | Ghi chú |
|---|---|---|
| Trạng thái vận hành trực tiếp | -5m, -15m | Chọn theo chu kỳ gửi dữ liệu và độ trễ |
| Dashboard theo ca | Khoảng ca cụ thể | Dùng start/stop tuyệt đối để tái lập kết quả |
| Báo cáo ngày | Một ngày nghiệp vụ | Xác định timezone và biên ngày rõ |
| Điều tra sự cố | Khoảng trước/sau incident | Chỉ mở rộng khi cần đối chiếu |
| Phân tích dài hạn | Nhiều tuần/tháng | Cân nhắc downsample hoặc bucket dữ liệu tổng hợp |

Time range nhỏ hơn không tự động làm query tốt nếu query vẫn chạm hàng nghìn series không cần thiết. Cần phối hợp time range với measurement, field và tag filters.

### 4.2. Chọn measurement, field và tags có chủ đích

| Điều kiện | Ví dụ | Tác động mong muốn |
|---|---|---|
| Measurement | r._measurement == "factory_sensor" | Loại các nhóm dữ liệu không liên quan |
| Field key | r._field == "temperature_c" | Chỉ lấy loại phép đo cần thiết |
| Tag site | r.site == "hcm" | Thu hẹp các series theo địa điểm |
| Tag device | r.device == "s17" | Thu hẹp về thiết bị cần phân tích |

Tag values thường hữu ích cho việc chọn series qua index. Nhưng một tag có cardinality quá cao vẫn làm index lớn và tăng chi phí quản lý series. Chọn tag theo các chiều truy vấn thực sự cần, chẳng hạn site, device class, host hoặc interface.

Điều kiện trên _value khác với điều kiện trên tag: _value là giá trị đo, không phải định danh series. Một ngưỡng như r._value > 80.0 có thể phải đánh giá trên các giá trị đã đọc; đừng giả định nó loại được series tại index. Hãy đo bằng profiler và benchmark của phiên bản đang chạy.

## 5. Filter có giá trị tĩnh và filter có phép tính inline

Tài liệu InfluxData lưu ý filter() chỉ giữ khả năng pushdown khi các giá trị tham số của predicate là tĩnh theo cách planner hỗ trợ. Phép nối chuỗi hoặc tính toán trực tiếp bên trong predicate có thể khiến filter không pushdown được.

### 5.1. Ví dụ predicate có phép tính inline

~~~flux
regionPrefix = "h"
regionSuffix = "cm"

from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r.site == regionPrefix + regionSuffix
    )
~~~

Phép nối chuỗi nằm bên trong predicate. Điều này có thể ngăn filter() được pushdown, khiến dữ liệu sau range() được chuyển lên Flux memory trước khi lọc theo site.

### 5.2. Tính giá trị trước predicate

~~~flux
region = "h" + "cm"

from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r.site == region
    )
~~~

Ở đây phép nối chuỗi được tính trước; predicate chỉ so sánh tag với giá trị đã có. Đây là dạng được tài liệu tối ưu Flux khuyến nghị để giữ cơ hội pushdown.

### 5.3. Predicate tĩnh không phải bảo đảm tuyệt đối

Ngay cả khi giá trị điều kiện tĩnh, không phải mọi biểu thức đều được mọi release hỗ trợ pushdown. Các yếu tố cần xác minh:

- Loại cột được lọc: measurement, field key, tag hay field value.
- Phép so sánh: bằng, khác, regex hoặc tổ hợp AND/OR.
- Giá trị điều kiện là literal/biến tĩnh hay được tính trong predicate.
- Phiên bản InfluxDB/Cloud TSM và tổ hợp function xung quanh.
- Query planner thực tế có đưa filter xuống storage hay không.

Ưu tiên phép so sánh đơn giản với tag/measurement/field key. Nếu cần regex, contains(), function tự viết hoặc điều kiện nhiều nhánh, hãy kiểm tra lại bằng profiler thay vì mặc định nó tương đương filter tĩnh.

## 6. Giữ pushdown pattern ở đầu pipeline

Tài liệu tối ưu InfluxDB OSS v2 minh họa các function và tổ hợp có thể pushdown, đồng thời khuyến nghị đặt chúng ở đầu query. Ví dụ:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
    |> filter(fn: (r) => r._value > 80.0)
    |> top(n: 10)
~~~

Ý đồ:

- Các thao tác nguồn, time range, filter và group được đặt trước.
- aggregateWindow() giảm số point xuống một kết quả mỗi window/series.
- Filter ngưỡng và top() chạy trên tập đã được aggregate, nhỏ hơn nhiều so với dữ liệu thô.

Tổ hợp from() |> range() |> filter() |> group() |> aggregateWindow() được InfluxData ghi nhận là một pushdown pattern cho các triển khai hỗ trợ. Tuy nhiên, function cụ thể, createEmpty, group key và release có thể ảnh hưởng kết quả planner. Đừng coi đoạn code trên là bảo đảm mọi operator đều chạy trong storage; hãy kiểm tra thực tế.

### 6.1. Vì sao không đặt map() trước filter()?

Ví dụ kém hiệu quả:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> map(fn: (r) => ({r with selected_site: r.site == "hcm"}))
    |> filter(fn: (r) => r.selected_site)
    |> aggregateWindow(every: 1h, fn: mean)
~~~

map() phải đọc và tạo record mới cho các hàng trước khi filter() có thể loại site không cần thiết. map() là một function nặng và không thuộc nhóm pushdown thông dụng.

Viết lại:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> filter(fn: (r) => r.site == "hcm")
    |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
    |> map(fn: (r) => ({r with quality_band: "hourly"}))
~~~

Filter được thực hiện sớm; map() chỉ xử lý kết quả đã downsample. Nếu chỉ cần gán một giá trị cố định vào cột, xem xét set() thay vì map().

## 7. Chọn set(), map() và reduce() theo lượng dữ liệu

### 7.1. set() cho giá trị cố định

Khi cần gán một giá trị tĩnh cho tất cả rows, set() thường hiệu quả hơn map():

~~~flux
data
    |> set(key: "environment", value: "production")
~~~

Thay vì:

~~~flux
data
    |> map(fn: (r) => ({r with environment: "production"}))
~~~

set() biểu đạt rõ đây là giá trị cố định. map() phù hợp khi giá trị mới được tính từ dữ liệu từng row, ví dụ chuyển đổi đơn vị hoặc tạo cột dựa trên field hiện có.

### 7.2. map() chỉ sau khi thu hẹp

map() tạo record đầu ra cho từng hàng. Nếu input là hàng triệu points, phép biến đổi có thể tiêu thụ CPU và memory lớn. Hãy đặt sau:

- range() đủ hẹp.
- filter() measurement/tag/field.
- Aggregate hoặc selector phù hợp.
- Các thao tác giảm group/table nếu nghiệp vụ cho phép.

### 7.3. reduce() cho logic tùy biến thật sự cần thiết

reduce() chạy accumulator trên các rows của từng table. Nó hữu ích cho aggregate tùy biến, nhưng thường tốn công hơn aggregate built-in như mean(), sum(), min() hoặc max().

Nếu cần mean, sum hoặc count, dùng built-in function. Chỉ dùng reduce() khi không thể biểu diễn yêu cầu bằng aggregate/selector có sẵn và đã benchmark trên dữ liệu gần production.

## 8. Join, union và pivot: chỉ xử lý sau khi đã thu nhỏ

Các phép biến đổi sau thường cần nhiều memory/CPU:

| Function | Chi phí có thể phát sinh | Cách giảm dữ liệu đầu vào |
|---|---|---|
| join() | Ghép nhiều streams theo key; cần giữ và so khớp dữ liệu hai phía | Lọc từng nhánh và aggregate trước khi join |
| union() | Kết hợp nhiều streams/tables | Chỉ union các tập dữ liệu cần thiết |
| pivot() | Đổi nhiều rows thành columns; có thể tăng số cột và memory | Lọc field/tag/time trước khi pivot |
| map() | Tạo record mới cho mỗi row | Dùng set() cho giá trị tĩnh; map sau aggregate |
| reduce() | Duyệt rows và giữ accumulator | Ưu tiên built-in aggregate |

Ví dụ hai nhánh join:

~~~flux
temperature =
    from(bucket: "sensor_lab")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "factory_sensor" and
            r._field == "temperature_c" and
            r.site == "hcm"
        )
        |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)

humidity =
    from(bucket: "sensor_lab")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "factory_sensor" and
            r._field == "humidity_pct" and
            r.site == "hcm"
        )
        |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)

join(
    tables: {temperature: temperature, humidity: humidity},
    on: ["_time", "site", "device"],
    method: "inner",
)
~~~

Hai nhánh được lọc và downsample trước khi join, giúp join ít rows hơn so với ghép toàn bộ dữ liệu thô. Cần bảo đảm group key, timestamp và các cột join tương thích; nếu hai nhánh có window boundaries khác nhau, join có thể không ghép được các điểm mong muốn.

## 9. aggregateWindow() và createEmpty

Khi mục tiêu là downsample theo thời gian, aggregateWindow() có thể giảm mạnh số rows phải xử lý ở các bước sau. Trong nhiều dashboard/task chỉ cần windows có dữ liệu, đặt createEmpty: false để tránh tạo các empty windows không cần thiết.

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -7d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(
        every: 10m,
        fn: mean,
        createEmpty: false,
    )
~~~

Chọn every theo mục đích sử dụng. Window quá nhỏ tạo nhiều kết quả và nhiều nhóm window; window quá lớn làm mất biến động ngắn hạn. Nếu nghiệp vụ cần thể hiện khoảng mất dữ liệu, hãy giữ semantics missing-data một cách có chủ đích; không đổi createEmpty chỉ vì benchmark nhanh hơn.

## 10. Group key và cardinality

Group key quyết định dữ liệu được chia thành bao nhiêu tables và aggregate được tính riêng theo những chiều nào. Giữ quá nhiều tag trong group key có thể tạo nhiều bảng nhỏ; bỏ tag cần thiết có thể gộp các thiết bị khác nhau vào một aggregate sai nghiệp vụ.

Ví dụ:

~~~flux
// Một kết quả cho mỗi device
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

~~~flux
// Một kết quả gộp cho mỗi site
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Hai query có thể đọc cùng time range nhưng số groups và số output rows khác nhau. Khi tối ưu:

- Giữ các chiều bắt buộc cho báo cáo.
- Bỏ các tag không cần thiết khỏi group key sau khi xác định rõ ý nghĩa.
- Tránh tag có giá trị gần như duy nhất cho mỗi event nếu không cần truy vấn theo chiều đó.
- Đừng nhầm giảm số group với giảm scan bytes; profiler cần xác minh cả hai.

## 11. Độ dài window và độ phân giải kết quả

Window duration quá ngắn làm tăng số windows và số lần tính toán ranh giới. Với time range lớn, điều này có thể tạo nhiều table/output rows dù mỗi window chỉ có vài points.

| Time range | Window | Số khoảng xấp xỉ |
|---|---|---:|
| 24 giờ | 1 phút | 1.440 |
| 24 giờ | 5 phút | 288 |
| 24 giờ | 1 giờ | 24 |
| 30 ngày | 1 phút | 43.200 |
| 30 ngày | 15 phút | 2.880 |
| 30 ngày | 1 giờ | 720 |

Đây là số khoảng thời gian trên mỗi group, không phải số rows thực tế. Tổng số kết quả còn phụ thuộc số series/groups và windows có dữ liệu.

Chọn window theo độ phân giải mà consumer cần. Dashboard tổng quan không nhất thiết cần dữ liệu từng giây; báo cáo theo tháng không nên kéo raw points từng giây nếu dữ liệu đã được downsample phù hợp.

## 12. Pushdown matrix phụ thuộc phiên bản

Tài liệu InfluxDB OSS v2 hiện hành liệt kê các function và tổ hợp có thể pushdown, ví dụ range(), filter(), group(), first(), last(), mean(), sum(), min(), max(), count(), window() và một số tổ hợp giữa chúng. Tài liệu cũng nêu rõ hỗ trợ thay đổi giữa InfluxDB 2.10 và InfluxDB Cloud TSM; một số tổ hợp chỉ có trên một sản phẩm/release nhất định.

Các ví dụ tổ hợp trong tài liệu gồm:

- group() |> count()
- group() |> first()
- group() |> last()
- group() |> max()
- group() |> min()
- group() |> sum()
- sort() |> limit()
- window() |> count()
- window() |> first()
- window() |> last()
- window() |> max()
- window() |> min()
- window() |> sum()

Danh sách trên là ví dụ từ tài liệu, không phải lời hứa rằng mọi tổ hợp đều chạy storage-side trên mọi phiên bản. Đặc biệt:

1. Kiểm tra đúng bản InfluxDB OSS/Cloud đang chạy.
2. Kiểm tra Flux version đi kèm release đó.
3. Đối chiếu pushdown matrix mới nhất của sản phẩm.
4. Chạy profiler/benchmark với query thực tế.
5. Lưu kết quả baseline để phát hiện thay đổi sau khi nâng cấp.

### 12.1. Lưu ý về aggregateWindow()

InfluxData đã bổ sung các pushdown pattern cho aggregateWindow(), bao gồm trường hợp có group() trước aggregateWindow() ở những triển khai hỗ trợ. Một số phép aggregate còn được thực thi bằng native implementation để giảm chi phí xử lý trong Flux.

Tuy nhiên, hỗ trợ phụ thuộc release, function aggregate, group key và options. createEmpty: false thường là lựa chọn hiệu quả khi không cần empty windows. Không dựa vào một bài blog hoặc một kết quả benchmark cũ để kết luận mọi hàm aggregateWindow() đều pushdown trên server đang chạy.

## 13. Đo hiệu năng: profiler và các chỉ số cần đọc

Cách tốt nhất để kiểm tra query có giảm scan hay không là đo. Khi phiên bản/triển khai hỗ trợ Flux profiler, có thể bật query và operator profilers:

~~~flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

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

Profiler bổ sung kết quả profiling vào output của query. Các trường có thể gặp:

| Profiler | Trường | Ý nghĩa |
|---|---|---|
| Query | TotalDuration | Tổng thời gian thực thi |
| Query | CompileDuration | Thời gian compile Flux |
| Query | QueueDuration | Thời gian chờ trong queue |
| Query | PlanDuration | Thời gian lập kế hoạch |
| Query | ExecuteDuration | Thời gian thực thi |
| Query | MaxAllocated | Bộ nhớ cấp phát tối đa |
| Query | TotalAllocated | Tổng byte đã cấp phát trong query |
| Query | influxdb/scanned-values | Số value storage đã scan |
| Query | influxdb/scanned-bytes | Số byte storage đã scan |
| Query | flux/query-plan | Thông tin query plan nếu được cung cấp |
| Operator | Type, Label | Loại và tên operation |
| Operator | Count | Số lần operation chạy |
| Operator | MinDuration, MaxDuration | Thời gian nhỏ nhất/lớn nhất |
| Operator | DurationSum, MeanDuration | Tổng và trung bình thời gian |

Các thao tác được thực hiện ở storage tier có thể xuất hiện như một operation gộp trong operator profile. Điều này giúp nhận biết phần storage execution và phần Flux operators, nhưng không phải mọi release đều xuất mọi trường giống nhau.

### 13.1. Xác minh profiler có được hỗ trợ không

Tài liệu tối ưu Flux OSS v2 hướng dẫn dùng profiler, trong khi trang tham chiếu profiler có bảng hỗ trợ theo sản phẩm/phiên bản riêng. Vì vậy, không giả định import profiler có mặt ở mọi bản v2 hoặc mọi dịch vụ Cloud.

- Thử trên môi trường cùng version trước.
- Nếu import không được hỗ trợ, không đánh dấu query là lỗi pushdown; dùng phương pháp benchmark/metrics khác.
- Không nhầm query AST với runtime execution plan. AST mô tả cấu trúc cú pháp/semantic của script, không chứng minh storage đã thực thi operator nào.
- Ghi lại phiên bản server và Flux khi lưu kết quả profiling.

## 14. Benchmark trước và sau tối ưu

Một benchmark có ích phải giữ nguyên ý nghĩa kết quả và thay đổi từng yếu tố để biết tác động.

### 14.1. Quy trình

1. Chọn một time range cố định và một tập series đại diện.
2. Lưu query gốc, kết quả và thời gian chạy.
3. Đếm rows/bytes trả về và, nếu có, scanned values/bytes.
4. Chỉ thay một yếu tố: time range, static filter, thứ tự operator, group hoặc aggregate.
5. Chạy lại trên cùng dữ liệu và cùng server.
6. Lặp nhiều lần; so sánh median và p95 thay vì chọn một lần chạy nhanh nhất.
7. So sánh cả số rows trả về, scan bytes, memory allocation và latency.
8. Kiểm tra hai query cho cùng kết quả nghiệp vụ.

### 14.2. Ví dụ bảng benchmark

| Phiên bản query | Scanned bytes | Rows trả về | Max memory | Median latency | Nhận xét |
|---|---:|---:|---:|---:|---|
| Query gốc | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Baseline |
| Thêm range hẹp | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Kiểm tra giảm scan theo thời gian |
| Thêm tag/field filter tĩnh | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Kiểm tra series/field pruning |
| Đặt aggregate trước map/join | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Ghi số đo thực tế | Kiểm tra giảm dữ liệu trung gian |

Không điền số liệu minh họa như thể là kết quả thực nghiệm. Ghi đúng số đo từ môi trường, version và dataset đã chạy.

### 14.3. Kiểm soát yếu tố gây nhiễu

- Cache nóng/lạnh có thể làm latency thay đổi đáng kể.
- Query queue và concurrency ảnh hưởng thời gian chờ.
- Background compaction, ingest và retention có thể làm kết quả khác nhau.
- Payload trả về lớn có thể khiến network/client dominate dù scan nhanh.
- Query có thể compile/plan khác nhau giữa lần đầu và các lần sau.

Khi có thể, chạy benchmark trong môi trường ổn định và ghi rõ trạng thái cache/load. Đừng so sánh hai query chạy trên server hoặc time ranges khác nhau rồi kết luận pushdown đã cải thiện.

## 15. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| Dùng limit(n: 10) là scan tối đa 10 point | Limit có thể chỉ giới hạn output sau khi nhiều dữ liệu đã được đọc/xử lý |
| filter() lúc nào cũng pushdown | Predicate và giá trị điều kiện phải phù hợp với planner và version |
| Có range() là query đã tối ưu | Time range có thể vẫn quá rộng và query còn chạm quá nhiều series |
| Filter _value tương đương filter tag | _value là giá trị đo; không mặc định giúp loại series từ index |
| map() trước filter không ảnh hưởng | map() có thể khiến dữ liệu được kéo vào memory trước khi filter |
| Tất cả function trong danh sách pushdown đều hỗ trợ trên mọi v2 | Matrix thay đổi theo release và data source |
| Query trả 20 hàng nghĩa là chỉ đọc 20 hàng | Có thể đã scan hàng triệu values rồi mới aggregate/limit |
| Query profiler có trên mọi deployment | Phải kiểm tra hỗ trợ theo version/product |
| AST là physical execution plan | AST mô tả cấu trúc script, không phải bằng chứng runtime pushdown |

## 16. Bài thực hành

### Bài 1 — Thu hẹp time range

Một query dashboard dùng range(start: -90d) nhưng biểu đồ chỉ hiển thị 30 phút. Viết lại query để đọc đúng phạm vi cần thiết.

**Đáp án:** Dùng range(start: -30m) nếu biểu đồ thực sự chỉ cần 30 phút gần nhất; kiểm tra refresh interval và độ trễ ingest để chọn khoảng đủ dữ liệu.

### Bài 2 — Sửa filter inline

Predicate hiện tại là:

~~~flux
|> filter(fn: (r) => r.site == v.regionPrefix + v.regionSuffix)
~~~

Hãy sửa để giữ cơ hội pushdown.

**Đáp án:**

~~~flux
region = v.regionPrefix + v.regionSuffix

from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == region)
~~~

### Bài 3 — Đặt map ở đúng vị trí

Một query map() để gán nhãn cho tất cả raw points rồi mới filter site. Nên đổi thứ tự thế nào?

**Đáp án:** Đưa filter measurement/tag/time lên trước; aggregate nếu nghiệp vụ cho phép; chỉ map kết quả đã thu hẹp. Nếu chỉ gán giá trị tĩnh, cân nhắc set().

### Bài 4 — Đánh giá limit

Một query trả 10 hàng sau pivot() và top(). Điều đó có chứng minh query chỉ scan 10 point không?

**Đáp án:** Không. pivot() và top() có thể đã xử lý tập dữ liệu lớn. Cần đo scanned values/bytes và đặt source filters/aggregate sớm.

### Bài 5 — Chọn group và aggregate

Dashboard cần trung bình 5 phút theo site và device. Query có thể dùng pattern nào?

**Đáp án:** from() |> range() |> filter() |> group(columns: ["site", "device"]) |> aggregateWindow(every: 5m, fn: mean, createEmpty: false), rồi xác minh pattern này được pushdown ở phiên bản đang chạy.

### Bài 6 — Đọc profiler

Sau khi tối ưu, rows trả về không đổi, scanned bytes giảm mạnh, MaxAllocated và median latency đều giảm. Kết luận hợp lý là gì?

**Đáp án:** Query đã giảm lượng dữ liệu storage phải đọc và giảm chi phí xử lý trong query engine, trong khi kết quả giữ nguyên. Vẫn cần kiểm tra cùng dataset/time range và benchmark nhiều lần.

### Bài 7 — Profiler không import được

import profiler báo package không được hỗ trợ trên deployment. Có nên kết luận query không có pushdown?

**Đáp án:** Không. Profiler availability là vấn đề riêng. Dùng benchmark có kiểm soát, query logs/metrics có sẵn và thử trên release hỗ trợ profiler nếu cần; không suy luận pushdown chỉ từ việc package không import được.

## 17. Checklist triển khai

- [ ] Bucket và time range đúng với nhu cầu thực tế.
- [ ] Measurement, field key và tag filters được đặt sớm.
- [ ] Predicate không thực hiện nối chuỗi/toán tử động inline nếu có thể tính giá trị trước.
- [ ] Điều kiện _value được phân biệt với điều kiện chọn series qua tag.
- [ ] Các pushdown candidates đứng trước map, reduce, join, union, pivot và custom functions.
- [ ] group() giữ đúng dimensions nghiệp vụ và pattern được hỗ trợ ở version hiện tại.
- [ ] Aggregate/window resolution không quá nhỏ so với mục đích.
- [ ] createEmpty được chọn theo semantics missing-data.
- [ ] Pushdown matrix đã đối chiếu đúng InfluxDB product/version.
- [ ] Đã đo scanned values/bytes nếu profiler hỗ trợ.
- [ ] Đã so sánh memory, execution time, output size và kết quả nghiệp vụ.
- [ ] Có baseline để kiểm tra lại sau upgrade hoặc thay đổi schema.

## 18. Tài liệu tham khảo chính thức

1. [Optimize Flux queries — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
2. [Flux profiler package and query/operator statistics](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/profiler/).
3. [Flux filter() function](https://docs.influxdata.com/flux/v0/stdlib/universe/filter/).
4. [Flux query basics: source, range, filters and transformations](https://docs.influxdata.com/flux/v0/get-started/query-basics/).
5. [Flux aggregateWindow() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/).
6. [InfluxDB API v2 — query and query AST endpoints](https://docs.influxdata.com/influxdb/v2/api/query/).
7. [InfluxData — Optimizations to aggregateWindow()](https://www.influxdata.com/blog/tldr-influxdb-tech-tips-optimizations-to-aggregatewindow/).
8. [InfluxData — How InfluxDB Cloud and Flux optimize storage-side aggregations](https://www.influxdata.com/blog/how-we-made-influxdb-cloud-and-flux-faster/).
9. [Flux function types and categories](https://docs.influxdata.com/flux/v0/function-types/).

**Điểm chốt:** Giảm scan bằng cách giới hạn nguồn và thời gian trước, lọc measurement/field/tag với predicate phù hợp, rồi dùng các pushdown pattern được hỗ trợ để aggregate trước khi chạy logic nặng. Xác minh bằng scanned values/bytes, memory và execution time trên đúng phiên bản; số hàng cuối cùng nhỏ không đủ chứng minh query đã đọc ít dữ liệu.
