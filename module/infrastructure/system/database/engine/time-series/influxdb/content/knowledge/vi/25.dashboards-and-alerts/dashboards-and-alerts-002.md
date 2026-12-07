# Dashboard trong InfluxDB 2.x và InfluxDB 3 Explorer

> **Chương:** Dashboard và cảnh báo. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này hướng dẫn xây dashboard để theo dõi metrics, cảm biến và sự kiện trong hai giao diện có mô hình khác nhau: InfluxDB UI của 2.x và InfluxDB 3 Explorer. Trọng tâm là tạo dashboard/cell, viết query phù hợp, dùng biến và time control, chọn visualization, kiểm soát refresh, chia sẻ và bảo trì dashboard theo đúng khả năng của từng thế hệ.

Dashboard tốt giúp người vận hành trả lời nhanh các câu hỏi: hệ thống có đang khỏe không, chỉ số nào thay đổi, thay đổi bắt đầu khi nào, thiết bị hoặc khu vực nào bị ảnh hưởng và dữ liệu có đủ mới để tin cậy hay không. Một trang có nhiều biểu đồ nhưng không có ngữ cảnh, đơn vị, khoảng thời gian và cách lọc rõ ràng sẽ khó dùng khi sự cố xảy ra. Vì vậy cần thiết kế từ câu hỏi vận hành, sau đó mới chọn query, chart và cách bố trí.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích dashboard, cell và query trong InfluxDB UI 2.x và InfluxDB 3 Explorer.
2. Tạo dashboard, thêm cell, chỉnh visualization và quản lý dashboard trong InfluxDB 2.x.
3. Dùng Flux dashboard variables như v.timeRangeStart, v.timeRangeStop, v.windowPeriod và custom variable.
4. Chọn time range, timezone, refresh và presentation mode phù hợp.
5. Dùng InfluxDB 3 Explorer để tạo dashboard từ SQL/InfluxQL query và Data Explorer.
6. Chọn chart theo hình dạng dữ liệu và ánh xạ cột Time, Value, Series, State.
7. Dùng time control, interval macro, cell time override và compare trong Explorer.
8. Chia sẻ dashboard đúng cách, xuất/nhập JSON, khôi phục version và quản lý dashboard bị xóa.
9. Thiết kế dashboard có hiệu năng tốt, tránh query quá rộng và refresh quá dày.
10. Phân biệt visualization threshold/annotation với một alert rule thực sự.

## 2. Dashboard, cell và query

### 2.1. Dashboard là lớp trình bày cho dữ liệu chuỗi thời gian

Một dashboard là trang tổng hợp nhiều thành phần trực quan. Trong InfluxDB 2.x, mỗi thành phần dữ liệu được lưu dưới dạng dashboard cell. Trong InfluxDB 3 Explorer, dashboard cũng là một lưới cell; mỗi cell chạy query và hiển thị kết quả dưới dạng chart hoặc table.

Một cell thường gồm:
- Query: xác định bucket/database, measurement/table, field/column, tag filter và time range.
- Visualization: quyết định cách biểu diễn kết quả.
- Tên và mô tả: cho người xem biết metric và mục đích của cell.
- Time behavior: cell dùng khoảng thời gian toàn dashboard hay khoảng riêng.
- Layout: vị trí và kích thước cell trên trang.

Dashboard không tự tạo dữ liệu. Nếu Telegraf hoặc ứng dụng chưa ghi metric, query không trả điểm; nếu schema hoặc tag/field không thống nhất, các cell có thể trả kết quả rỗng hoặc tách series ngoài dự kiến.

### 2.2. Phân biệt dashboard với alert rule

Chart threshold, màu cảnh báo, gauge range hoặc annotation giúp người xem nhận biết bất thường trên dashboard. Chúng không tự thay thế cơ chế kiểm tra định kỳ và gửi notification.

Nếu cần thông báo khi CPU vượt ngưỡng hoặc sensor ngừng gửi dữ liệu, cấu hình check/alert và notification riêng trong chức năng Monitor & Alert hoặc hệ thống cảnh báo tích hợp. Dashboard nên hiển thị metric, trạng thái và bối cảnh giúp người nhận alert điều tra. Không giả định một đường ngưỡng màu đỏ trên chart sẽ tự gửi email, webhook hay PagerDuty.

### 2.3. Chọn giao diện đúng với server

| Nền tảng | Giao diện | Query chính | Mô hình dashboard |
| --- | --- | --- | --- |
| InfluxDB OSS/Cloud 2.x (TSM) | InfluxDB UI | Flux; InfluxQL qua compatibility API | Dashboard cells, Flux variables và time selector |
| InfluxDB 3 Core | InfluxDB 3 Explorer | SQL hoặc InfluxQL | Dashboard cells, Data Explorer, time/interval macros |
| InfluxDB 3 Enterprise | InfluxDB 3 Explorer | SQL hoặc InfluxQL | Như Core; khả năng cài Explorer phụ thuộc phiên bản server |
| Grafana với InfluxDB | Grafana | Tùy datasource và phiên bản | Dashboard/panel của Grafana, có thể trao đổi JSON với Explorer |

Không lấy query Flux và biến v.* của InfluxDB 2.x rồi dán nguyên vào Explorer 3. InfluxDB 3 Explorer truy vấn bằng SQL hoặc InfluxQL; Flux không phải query language của InfluxDB 3 Core.

## 3. Thiết kế dashboard trước khi tạo

### 3.1. Bắt đầu từ người xem và câu hỏi

Dashboard cho SRE trực ca khác dashboard cho quản lý nhà máy. Trước khi tạo cell, xác định:
- Ai sẽ mở dashboard: người trực vận hành, developer, data analyst hay quản lý.
- Họ cần phát hiện điều gì trong vài giây đầu.
- Chỉ số nào là quan trọng và đơn vị của nó.
- Có cần so sánh theo host, site, sensor, region hoặc service không.
- Khoảng thời gian nào phù hợp: 15 phút, 6 giờ, 24 giờ, 7 ngày hay 30 ngày.
- Dữ liệu cần raw để debug hay aggregate để xem xu hướng.
- Tần suất refresh có cần realtime hay chỉ cập nhật mỗi vài phút.

Không đưa mọi measurement vào cùng một dashboard chỉ vì chúng có trong bucket. Mỗi dashboard nên có mục tiêu dễ diễn đạt bằng một câu, ví dụ: “Theo dõi sức khỏe API và độ trễ request trong 24 giờ gần nhất”.

### 3.2. Bố cục theo thứ tự điều tra

Một bố cục vận hành có thể chia thành ba tầng:

1. **Tình trạng tổng quát:** Single Stat, Gauge hoặc table nhỏ cho trạng thái hiện tại, request rate, error rate, latency p95 và số sensor đang online.
2. **Xu hướng:** Line/Area chart thể hiện thay đổi theo thời gian, so sánh các host hoặc site.
3. **Khoanh vùng:** Ranking, table, Heatmap hoặc State timeline giúp xác định thiết bị, endpoint hay khu vực đang bất thường.

Đặt biểu đồ quan trọng nhất ở vị trí dễ thấy. Dùng tên cell nói rõ metric, dimension và đơn vị, chẳng hạn “CPU usage — % theo host”, thay vì “Chart 1”.

### 3.3. Chọn khoảng thời gian và độ phân giải

| Mục đích | Time range tham khảo | Độ phân giải tham khảo |
| --- | --- | --- |
| Điều tra spike vừa xảy ra | 15–30 phút | Raw hoặc 10–30 giây |
| Trực ca | 6 giờ | 1 phút |
| Báo cáo trong ngày | 24 giờ | 5 phút |
| Xu hướng tuần | 7 ngày | 15 phút hoặc 1 giờ |
| So sánh dài hạn | 30–90 ngày | 1 giờ hoặc 1 ngày |

Đây là gợi ý thiết kế, không phải giới hạn bắt buộc. Nếu sensor gửi mỗi 10 phút thì không cần query cửa sổ 1 giây. Nếu cần phát hiện spike kéo dài 5 giây, không nên chỉ hiển thị mean mỗi 15 phút; hãy giữ thêm max/min hoặc tạo dashboard debug có raw points.

### 3.4. Thống nhất schema và đơn vị

Một dashboard nhiều cell sẽ khó đọc nếu cùng một đại lượng có nhiều tên field hoặc đơn vị khác nhau. Thống nhất:
- Tên measurement/table cho cùng loại metric.
- Field key và kiểu dữ liệu.
- Tag key dùng để phân nhóm, ví dụ host, site, sensor_id.
- Đơn vị: %, ms, °C, requests/s, bytes.
- Quy ước timestamp và timezone.
- Tên series/legend có thể nhận biết được.

Nếu có nhiều host, dùng tag host để tách series. Không đưa UUID/request ID thay đổi liên tục vào tag chỉ để tạo legend; cardinality cao sẽ làm query và visualization khó kiểm soát.

## 4. Tạo dashboard trong InfluxDB 2.x

### 4.1. Tạo dashboard mới

Trong InfluxDB UI 2.x:

1. Mở giao diện InfluxDB và chọn **Dashboards** ở thanh điều hướng.
2. Chọn **Create Dashboard** rồi **New Dashboard**.
3. Đặt tên dashboard có ý nghĩa, ví dụ Production API Overview.
4. Mở dashboard vừa tạo.
5. Dùng **Add Cell** để tạo visualization mới.

Tên menu có thể thay đổi nhẹ giữa các bản UI, nhưng mô hình chính vẫn là dashboard chứa cells. Có thể import dashboard JSON có sẵn hoặc clone một dashboard để tạo biến thể theo môi trường.

### 4.2. Tạo cell từ Data Explorer

1. Trong dashboard, chọn **Add Cell** để mở Data Explorer.
2. Chọn bucket nguồn.
3. Chọn measurement, field và tag filter bằng Query Builder hoặc chuyển sang Script Editor để viết Flux.
4. Chọn time range bao phủ dữ liệu cần xem.
5. Chọn visualization phù hợp.
6. Chạy query và kiểm tra kết quả.
7. Đặt tên cell rồi lưu về dashboard.

Query Builder hữu ích khi khám phá schema hoặc dựng query cơ bản. Script Editor phù hợp khi cần aggregateWindow(), nhiều filter, biến, phép tính hoặc logic Flux phức tạp.

### 4.3. Ví dụ Flux cho cell CPU

Giả sử bucket telemetry có measurement cpu, field usage_user và tag host. Cell dưới đây dùng các biến thời gian của dashboard và custom variable host:

~~~flux
from(bucket: v.bucket)
    |> range(
        start: v.timeRangeStart,
        stop: v.timeRangeStop,
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.host == v.host
    )
    |> aggregateWindow(
        every: v.windowPeriod,
        fn: mean,
        createEmpty: false,
    )
    |> yield(name: "cpu_mean")
~~~

v.bucket, v.host là custom dashboard variables do người dùng tạo. v.timeRangeStart, v.timeRangeStop lấy từ time range selector. v.windowPeriod là độ rộng cửa sổ được tính theo khoảng truy vấn và kích thước cell, giúp chart không cần trả một điểm cho mọi mẫu raw khi người xem zoom ra khoảng dài.

### 4.4. Lưu và kiểm tra cell

Sau khi chạy query:
- Kiểm tra đúng measurement và field.
- Kiểm tra tag filter có tạo đúng số series.
- Kiểm tra timestamp nằm trong time range.
- Kiểm tra đơn vị và legend.
- Kiểm tra trường hợp query không có dữ liệu.
- Lưu cell và quay về dashboard.

Không chỉ nhìn chart có đường là coi như đúng. Một chart có thể vẽ được nhưng sai đơn vị, sai timezone, lấy nhầm field hoặc tổng hợp sai ý nghĩa metric.

## 5. Dashboard variables trong InfluxDB 2.x

### 5.1. Biến có sẵn

InfluxDB UI 2.x cung cấp một số dashboard variables trong record v:

| Biến | Ý nghĩa | Thường dùng ở đâu |
| --- | --- | --- |
| v.timeRangeStart | Bắt đầu khoảng thời gian đang chọn | range(start: ...) |
| v.timeRangeStop | Kết thúc khoảng thời gian đang chọn | range(stop: ...) |
| v.windowPeriod | Độ rộng cửa sổ aggregate phù hợp với time range | aggregateWindow(every: ...) |

Các biến này cho phép một query cell thay đổi theo time selector mà không phải sửa tay từng mốc thời gian. v.windowPeriod thường tăng khi người dùng chọn khoảng thời gian rộng hơn, giúp điều chỉnh mật độ điểm trên biểu đồ.

### 5.2. Tạo custom variable

Custom variable cho phép người xem đổi site, host, measurement hoặc bucket bằng dropdown. InfluxDB 2.x hỗ trợ các loại variable:
- **Map:** danh sách cặp key/value, phù hợp khi cần hiển thị tên dễ đọc nhưng query dùng ID kỹ thuật.
- **Query:** lấy danh sách giá trị từ kết quả Flux.
- **CSV:** danh sách giá trị tĩnh, phù hợp khi không cần query database.

Biến được tham chiếu qua dot notation như v.host. Dashboard variables có scope theo organization.

### 5.3. Ví dụ query variable lấy danh sách host

Một query variable chỉ lấy giá trị từ cột _value và chỉ dùng table đầu tiên của output stream. Vì vậy, cần đổi cột tag sang _value và gộp thành một table trước khi tạo danh sách:

~~~flux
from(bucket: "telemetry")
    |> range(start: -30d)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> keep(columns: ["host"])
    |> group()
    |> distinct(column: "host")
    |> rename(columns: {host: "_value"})
    |> sort(columns: ["_value"])
~~~

Tạo custom variable tên host có type Query và dùng query trên để populate dropdown. Sau đó cell có thể filter:

~~~flux
|> filter(fn: (r) => r.host == v.host)
~~~

Nếu query variable trả nhiều table, UI chỉ dùng table đầu tiên. Dùng group() để đưa danh sách vào một table. Không tham chiếu predefined dashboard variables trong query dùng để populate custom variable.

### 5.4. Chia sẻ URL có variable

Khi chọn giá trị variable trên dashboard, UI thêm giá trị vào URL theo dạng vars[variable_name]. Điều này giúp mở lại dashboard với lựa chọn host/site đã chọn. URL giữ lựa chọn hiển thị; quyền truy cập dữ liệu vẫn phụ thuộc xác thực và quyền của organization/token.

## 6. Điều khiển dashboard 2.x

### 6.1. Time range và timezone

Dùng time range selector để chọn khoảng nhanh hoặc custom range. Dashboard 2.x hỗ trợ chọn timezone Local hoặc UTC; custom time range sử dụng timezone đang chọn.

Với hệ thống nhiều khu vực, UTC giúp tránh nhầm khi so sánh log/metric giữa các region. Với người trực tại một site cụ thể, Local có thể dễ đọc hơn. Điều quan trọng là ghi rõ timezone trong quy trình vận hành và không trộn timestamp local không có offset với UTC.

### 6.2. Refresh dashboard

Có thể refresh toàn bộ dashboard hoặc refresh riêng một cell. Chọn refresh interval theo tốc độ ingest và nhu cầu quan sát:
- Metrics hạ tầng cập nhật mỗi 10 giây có thể cần refresh 10–30 giây nếu query nhẹ.
- Báo cáo xu hướng theo phút có thể chỉ cần refresh mỗi phút hoặc vài phút.
- Dashboard lịch sử ít thay đổi có thể refresh thủ công.

Refresh quá dày làm tăng số query đồng thời, CPU và IO. Nếu dashboard có nhiều cell và mỗi cell quét nhiều series, một interval ngắn có thể tạo tải lớn hơn dự kiến.

### 6.3. Notes và presentation mode

Dashboard 2.x hỗ trợ note cell viết bằng Markdown. Note có thể giải thích ngưỡng bình thường, deployment vừa diễn ra, tên owner hoặc cách xử lý khi query không có dữ liệu. Có thể bật chế độ chỉ hiển thị note khi query không trả dữ liệu để giúp người xem hiểu trạng thái rỗng.

Presentation mode hiển thị dashboard toàn màn hình, phù hợp màn hình NOC hoặc màn hình giám sát chuyên dụng. Có thể đổi dark/light mode theo môi trường hiển thị.

## 7. Quản lý dashboard 2.x

### 7.1. Clone, import và export

Dashboard có thể được clone để tạo bản riêng cho staging, production hoặc từng team. UI hỗ trợ import dashboard từ file JSON hoặc dán JSON vào hộp thoại import. Export dashboard để backup hoặc chuyển sang môi trường khác.

Khi import dashboard, kiểm tra lại:
- Bucket hoặc DBRP mapping của môi trường đích.
- Variable có tồn tại trong organization hay chưa.
- Token của người dùng có quyền đọc bucket hay không.
- Query có sử dụng measurement/field/tag tương ứng.
- Time range và visualization có phù hợp dữ liệu mới không.

JSON dashboard không tự bảo đảm quyền truy cập dữ liệu. Người mở dashboard cần quyền phù hợp với organization và bucket.

### 7.2. ID và URL

Dashboard có ID riêng; ID thường xuất hiện trong URL khi mở dashboard. Dùng ID để nhận diện dashboard khi quản lý hoặc gọi API/CLI tương ứng. Không coi URL là bản backup duy nhất; hãy export JSON và lưu trong quy trình quản lý cấu hình nếu dashboard là tài sản vận hành quan trọng.

## 8. InfluxDB 3 Explorer là gì?

### 8.1. Vai trò của Explorer

InfluxDB 3 Explorer là ứng dụng web để query, visualize và quản lý dữ liệu trong InfluxDB 3 Core và Enterprise. Explorer có Data Explorer để viết SQL/InfluxQL, xem schema, chạy query và lưu kết quả thành dashboard cell.

Explorer không phải InfluxDB 2.x UI đổi tên. Khác biệt quan trọng:
- InfluxDB 2.x dùng Flux dashboard queries và v.* dashboard variables.
- InfluxDB 3 Explorer dùng SQL hoặc InfluxQL.
- Explorer có dashboard time control và SQL macros như $__interval và $__dateBin(column).
- Dashboard trong Explorer thuộc về người tạo; chia sẻ cho user khác bằng export/import.
- Cách cài Explorer phụ thuộc phiên bản server và Explorer.

### 8.2. Cài đặt phụ thuộc server version

Theo tài liệu Explorer hiện hành:
- InfluxDB 3 Enterprise v3.11 trở lên tích hợp Explorer như thành phần WebAssembly (WASM), không cần container riêng.
- InfluxDB 3 Core dùng Explorer dưới dạng standalone Docker container.
- InfluxDB 3 Enterprise trước v3.11 cũng cần standalone Docker; Docker vẫn là lựa chọn ở Enterprise mới hơn.

Kiểm tra phiên bản server và hướng dẫn cài Explorer tương ứng trước khi tìm giao diện. Không mặc định mọi bản InfluxDB 3 đều có cùng đường dẫn UI hoặc cùng cách triển khai Explorer.

### 8.3. Query language

Trong Data Explorer, chọn SQL hoặc InfluxQL. Có thể duyệt database/table/column trong schema panel, viết query, chọn time range và chạy. Flux không phải query language được hỗ trợ trong InfluxDB 3 Core.

## 9. Tạo dashboard và cell trong InfluxDB 3 Explorer

### 9.1. Tạo dashboard

1. Mở Dashboards trong Explorer.
2. Chọn Create New.
3. Nhập Dashboard Title.
4. Chọn Create Dashboard.
5. Tạo cell đầu tiên hoặc import dashboard JSON có sẵn.

Dashboard là lưới cell, mỗi cell chạy query và hiển thị chart hoặc table.

### 9.2. Thêm cell từ Data Explorer

1. Trong dashboard, chọn Create cell.
2. Explorer mở Data Explorer với trạng thái đang thêm cell vào dashboard.
3. Chọn database và viết SQL hoặc InfluxQL.
4. Chọn time range rồi chạy query.
5. Chọn visualization type và chart options.
6. Đặt tên cell.
7. Chọn Save to dashboard.

Có thể lưu một tab Data Explorer đã tạo sẵn vào dashboard bằng Save to Dashboard. Để sửa cell, mở menu cell và chọn Open in Data Explorer; sau khi sửa query, lưu lại vào cell.

### 9.3. Ví dụ SQL cho cell CPU theo host

Ví dụ dưới đây dùng macro $__dateBin(time) để gom dữ liệu theo interval mà dashboard đang chọn:

~~~sql
SELECT
    $__dateBin(time) AS time,
    host,
    avg(usage_user) AS cpu
FROM cpu
GROUP BY 1, host
ORDER BY 1
~~~

Chọn time range trên dashboard trước khi dùng macro. Explorer tính interval theo khoảng thời gian và cho phép người dùng chọn một interval cố định nếu muốn. Câu query trả một cột thời gian, một cột dimension host và một giá trị số cpu, phù hợp với line chart nhiều series.

Nếu cần một bảng raw, có thể query các cột time/host/value trực tiếp và chọn Table visualization. Nếu cần top host, dùng aggregate theo host rồi sort/limit theo SQL phù hợp.

### 9.4. Sửa layout

Dashboard mở ở view mode để tránh kéo cell nhầm. Chọn Edit layout để kéo cell, thay đổi kích thước, thêm row và nhóm cell theo mục tiêu. Chọn Save để lưu hoặc Cancel để bỏ thay đổi. Có thể đặt title/description cho dashboard và cell để người vận hành hiểu nội dung mà không phải mở query.

## 10. Visualization trong InfluxDB 3 Explorer

### 10.1. Explorer ánh xạ cột vào vai trò

Explorer xác định vai trò cột:
- **Time:** trục thời gian.
- **Value:** cột số được vẽ.
- **Series:** cột tag/text dùng tách các đường hoặc nhóm dữ liệu.
- **Ignored:** cột không cần đưa vào chart.

Nếu query trả về tên cột không rõ, hãy alias rõ ràng trong SQL và kiểm tra phần Data/Chart options. Ví dụ avg(usage_user) AS cpu_percent dễ đọc hơn tên expression mặc định.

### 10.2. Chọn chart theo câu hỏi

| Visualization | Dùng khi | Dữ liệu cần |
| --- | --- | --- |
| Table | Kiểm tra giá trị, debug hoặc xuất dữ liệu | Bất kỳ result set |
| Line | Xem xu hướng theo thời gian | Cột time và numeric |
| Area | So sánh xu hướng với vùng tô | Cột time và numeric |
| Bar | So sánh nhóm/category | Cột numeric |
| Single Stat | Hiển thị một giá trị hiện tại hoặc tổng hợp | Cột numeric |
| Gauge | Hiển thị một giá trị theo thang đo/ngưỡng | Cột numeric |
| Pie | Tỷ trọng giữa các nhóm | Numeric và ít nhất hai slice dương |
| Scatter | Quan hệ giữa hai đại lượng | Hai cột numeric |
| Ranking | Xếp hạng series theo giá trị | Numeric |
| Histogram | Phân phối giá trị | Numeric |
| Heatmap | Mật độ/giá trị theo time bucket và series | Time và numeric |
| Candlestick | Open/high/low/close theo bucket | OHLC hoặc một value column |
| State timeline | Trạng thái theo thời gian, ví dụ ok/warning/down | Time và state |

Histogram, Heatmap, Candlestick và State timeline có trong Explorer v1.12+. Kiểm tra Explorer version trước khi hướng dẫn người dùng tìm các loại chart mới này.

### 10.3. Tùy chỉnh chart

Chart options cho phép cấu hình:
- Column roles.
- Unit và định dạng giá trị.
- Threshold và màu theo ngưỡng.
- Trục X/Y, trục Y thứ hai khi chart hỗ trợ.
- Legend, màu series và per-series override.
- Zoom, tải chart PNG và sao chép chart options giữa các cell.

Threshold trong chart chỉ là cách trình bày giá trị. Muốn có notification, phải cấu hình alert/check riêng.

### 10.4. Giới hạn hiển thị kết quả lớn

Để chart mượt, Explorer v1.12+ tự downsample một số chart khi kết quả vượt 1.500 dòng mỗi series hoặc 50.000 dòng tổng cộng. Các chart Line, Bar, Area, Scatter, Single Stat, Gauge, Pie và Ranking được chia time range thành bucket và giữ giá trị cao nhất/thấp nhất để bảo toàn peak.

Histogram, Heatmap, Candlestick và State timeline vẽ tối đa 50.000 dòng và không downsample theo cơ chế trên. Với kết quả lớn hơn, một số chart đề xuất query group theo time.

Downsampling ở lớp visualization không thay thế query tối ưu hoặc retention/downsampling ở database. Nếu query đọc hàng tỷ raw points, chart vẫn có thể tốn thời gian trước khi Explorer vẽ kết quả. Hãy filter time range, chọn cột cần thiết và aggregate phù hợp ngay trong SQL/InfluxQL.

## 11. Time range, refresh và cell time trong Explorer

### 11.1. Dashboard time control

Dashboard và Data Explorer dùng chung time control. Có thể chọn quick range hoặc nhập:
- Offset từ hiện tại: now-6h.
- Mốc làm tròn: now-1d/d (đầu ngày hôm qua).
- Duration: 13h.
- Absolute time: một ngày/giờ cụ thể.

Timezone Local hoặc UTC áp dụng cho Explorer. Có thể kéo trên chart để zoom vào khoảng nhỏ hơn và double-click để zoom out.

Với InfluxDB 3 Core, tài liệu hiện hành giới hạn time range tối đa 72 giờ. Khi làm việc với Core, không thiết kế dashboard yêu cầu một query vượt giới hạn này; chia khoảng export hoặc dùng lớp tổng hợp phù hợp. Không mặc định giới hạn 72 giờ áp dụng giống nhau cho mọi Enterprise/Cloud deployment.

### 11.2. Link tới một view

URL của dashboard có thể giữ time range, timezone, refresh, interval và comparison. Copy link mặc định ghi time range tuyệt đối; bật Keep relative to link nếu muốn link mở lại khoảng tương đối như 6 giờ gần nhất. Set as default lưu range, refresh và interval làm lựa chọn mặc định khi mở dashboard.

Một link view không đồng nghĩa chia sẻ dashboard cho người dùng khác. Dashboard Explorer thuộc về user tạo nó (hoặc browser trong server không có sign-in); link chỉ mở dashboard cho user đó. Muốn gửi bản dashboard cho người khác, export file và để họ import.

### 11.3. Auto-refresh

Chọn Refresh để chạy lại query của các cell. Có thể chọn interval cố định hoặc Auto để phù hợp time range. Explorer tạm dừng auto-refresh ở tab ẩn và chỉ query các cell đang hiển thị để giảm tải.

Khi một người khác cập nhật dashboard, refresh không tự tải cấu hình dashboard mới; cần reload trang. Đây là điểm khác với việc chỉ rerun query trong cell.

### 11.4. Cell có time range riêng

Mặc định cell Follow dashboard và dùng time range toàn dashboard. Có thể đổi thành:
- **Relative range:** cell có khoảng riêng kết thúc ở hiện tại, ví dụ 24 giờ gần nhất.
- **Shift by:** dịch cửa sổ dashboard về quá khứ, ví dụ lùi một ngày.
- **Ignore dashboard time:** query chạy theo time filter riêng đã viết.

Ví dụ dashboard hiển thị 6 giờ hiện tại nhưng một cell dùng Shift by 1d để so sánh cùng khung giờ của ngày hôm trước. Đặt mô tả hoặc tên cell rõ để người xem biết hai chart không cùng time range.

### 11.5. Compare và interval

Compare cho phép đối chiếu Previous period, Previous day, Previous week hoặc custom shift. Chart time-series vẽ chuỗi kỳ trước phía sau kỳ hiện tại; Single Stat có thể thể hiện thay đổi. Compare yêu cầu một time range cụ thể, không dùng chế độ Default và không được lưu/export cùng dashboard.

Interval là độ rộng bucket aggregate mà chart dùng. Explorer tự chọn theo time range; người dùng có thể pin interval cụ thể. Trong SQL query, dùng:
- $__interval: giá trị interval đang chọn.
- $__dateBin(column): biểu thức gom cột thời gian theo interval dashboard.

Ví dụ:

~~~sql
SELECT
    $__dateBin(time) AS time,
    host,
    avg(usage_user) AS cpu
FROM cpu
GROUP BY 1, host
ORDER BY 1
~~~

Các macro này cần dashboard time range. Nếu query cell tự có time filter, chọn cell time behavior phù hợp để dashboard và query không mâu thuẫn.

## 12. Sắp xếp, tìm kiếm, chia sẻ và khôi phục Explorer dashboard

### 12.1. Tổ chức cell và annotation

Explorer v1.12+ hỗ trợ rows để nhóm cell, shared cursor để đọc nhiều chart tại cùng mốc thời gian, màu series nhất quán và annotations để đánh dấu sự kiện. Annotation có thể ghi chú deployment, restart, thay đổi cấu hình hoặc bảo trì; nó cung cấp ngữ cảnh khi xem metric biến động.

Search cells, series, queries cho phép tìm theo tên cell, nội dung query, series và đơn vị. Có thể mở cell toàn màn hình, tải PNG/CSV hoặc in dashboard.

### 12.2. Export và import

Explorer export dashboard dưới dạng Grafana dashboard JSON. File có thể dùng để:
- Backup dashboard.
- Chuyển dashboard sang Explorer instance khác.
- Trao đổi với Grafana.
- Import dashboard Grafana vào Explorer.

Khi export để dùng ở instance khác, bật tùy chọn Share with another instance để khi import có thể map database sang database ở môi trường đích. Supported queries, chart types, options, time range, auto-refresh, rows, shared cursor và cell time có thể được giữ; một số thiết lập không biểu diễn được trong Grafana sẽ được liệt kê.

Sau import, kiểm tra query và database mapping. Không giả định mọi panel Grafana đều chuyển nguyên vẹn; panel không nhận diện được query target hoặc loại chart không hỗ trợ có thể bị bỏ qua hoặc đổi sang Line chart.

### 12.3. Version history và recently deleted

Explorer v1.12+ lưu version khi dashboard thay đổi và giữ 50 phiên bản gần nhất. Vào dashboard menu > Version history để xem hoặc restore phiên bản trước. Restore tạo một version mới, vì vậy có thể undo.

Dashboard đã xóa nằm trong Recently deleted 30 ngày; có thể khôi phục từ trang Dashboards. Đây là cơ chế phục hồi trong Explorer, không thay thế backup/export định kỳ.

## 13. So sánh InfluxDB 2.x UI và InfluxDB 3 Explorer

| Khả năng | InfluxDB 2.x UI | InfluxDB 3 Explorer |
| --- | --- | --- |
| Query language chính | Flux | SQL hoặc InfluxQL |
| Cấu trúc dashboard | Dashboard + cells | Dashboard dạng grid + cells |
| Query editor | Query Builder và Script Editor/Data Explorer | Data Explorer SQL/InfluxQL |
| Biến dashboard | v.timeRangeStart, v.timeRangeStop, v.windowPeriod, custom Map/Query/CSV | Dashboard time control và SQL macros |
| Time range | Selector, custom range, Local/UTC | Một time control chung với Data Explorer, Local/UTC |
| Refresh | Manual, refresh dashboard hoặc cell | Manual/auto; pause ở tab ẩn, chỉ query cell đang hiện |
| Cell time riêng | Dùng Flux query/variable tự thiết kế | Follow, Relative, Shift by, Ignore dashboard time |
| So sánh kỳ | Có thể dựng bằng Flux query | Compare previous period/day/week/custom shift trong Explorer v1.12+ |
| Chart | Các visualization của InfluxDB 2.x UI | 13 loại chart; bốn loại mới ở Explorer v1.12+ |
| Chia sẻ | Export/import JSON, clone; URL có thể mang variable | Dashboard user-owned; export/import để chia sẻ với user/instance khác |
| Version history | Quản lý theo tính năng UI/server tương ứng | Giữ 50 version; restore deleted trong 30 ngày ở v1.12+ |
| Cài giao diện | Đi kèm InfluxDB 2.x UI | Enterprise v3.11+ tích hợp WASM; Core dùng Docker standalone |

Sự khác nhau quan trọng nhất khi chuyển dashboard từ 2.x sang 3 Explorer là query và biến. Cần chuyển Flux sang SQL/InfluxQL, thay v.* bằng time control/interval macros hoặc literal/filter phù hợp, rồi kiểm tra chart column roles và database mapping.

## 14. Bài lab: xây dashboard theo dõi sensor và CPU

### 14.1. Dữ liệu mẫu và câu hỏi

Giả sử hệ thống có:
- Measurement/table temperature, field value, tags site và sensor_id.
- Measurement/table cpu, field usage_user, tag host.

Dashboard cần trả lời:
1. Nhiệt độ hiện tại của site được chọn là bao nhiêu?
2. Nhiệt độ thay đổi ra sao trong 24 giờ?
3. Sensor nào có giá trị cao nhất?
4. CPU theo host có spike hay không?
5. Dữ liệu mới nhất cách hiện tại bao lâu?

### 14.2. Thực hành trên InfluxDB 2.x

1. Tạo dashboard Plant and Host Overview.
2. Tạo custom variable bucket và site.
3. Tạo cell Single Stat cho giá trị nhiệt độ mới nhất.
4. Tạo cell Line chart cho nhiệt độ theo thời gian.
5. Tạo cell Table hoặc Ranking cho sensor/site.
6. Tạo cell Line chart CPU theo host.
7. Dùng v.timeRangeStart, v.timeRangeStop và v.windowPeriod.
8. Chọn timezone UTC hoặc Local theo quy trình vận hành.
9. Chọn refresh interval phù hợp cadence ingest.
10. Thêm note mô tả đơn vị, ngưỡng và owner.
11. Kiểm tra dashboard với site không có dữ liệu và time range quá cũ.

### 14.3. Thực hành trên InfluxDB 3 Explorer

1. Kết nối Explorer với InfluxDB 3 Core hoặc Enterprise.
2. Mở Data Explorer, chọn database có bảng temperature và cpu.
3. Chạy SQL/InfluxQL query cho nhiệt độ, chọn Line hoặc Single Stat.
4. Chạy query CPU với $__dateBin(time) để aggregate theo interval dashboard.
5. Chọn chart type và chart options, đặt unit/threshold/legend.
6. Lưu mỗi query thành một dashboard cell.
7. Dùng Edit layout để sắp xếp cell thành các hàng.
8. Đặt time range 24 giờ và chọn auto-refresh.
9. Tạo một cell Shift by 1d để so sánh cùng kỳ hôm trước.
10. Export dashboard JSON, import vào instance thử nghiệm và kiểm tra database mapping.

### 14.4. Tiêu chí nghiệm thu

- [ ] Dashboard có title và mô tả rõ mục tiêu.
- [ ] Mỗi cell có tên, đơn vị và visualization phù hợp.
- [ ] Time range và timezone được thống nhất.
- [ ] Query lọc đúng site/host/sensor.
- [ ] Dữ liệu rỗng được giải thích, không hiển thị như số 0 nếu chưa có quy tắc.
- [ ] Refresh interval không gây tải quá mức.
- [ ] Chart dài hạn có aggregate/downsample phù hợp.
- [ ] Import/export không làm mất query hoặc mapping.
- [ ] Dashboard không được nhầm với alert rule.
- [ ] Người nhận dashboard có quyền truy cập dữ liệu cần thiết.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Cell không có dữ liệu | Sai bucket/database, measurement/table, field hoặc time range | Kiểm tra query trong Data Explorer và xác nhận dữ liệu tồn tại |
| Biểu đồ chỉ có một đường dù nhiều host | Query/grouping không giữ dimension host hoặc chart không nhận series column | Giữ tag/column host và kiểm tra role Series |
| Dashboard 2.x không đổi khi chọn host | Query không dùng v.host hoặc custom variable sai tên | Kiểm tra variable name và reference trong Flux |
| Query variable dropdown chỉ có một phần host | Query variable có nhiều table, UI chỉ lấy table đầu | Dùng group() và trả danh sách trong _value |
| Chart 2.x thay đổi mật độ điểm khi zoom | v.windowPeriod điều chỉnh window theo range | Đây là hành vi mong đợi; kiểm tra aggregate và chọn độ phân giải phù hợp |
| Explorer báo không thể vẽ chart | Query không trả cột time/numeric/state cần thiết hoặc role cột sai | Chọn chart tương thích, alias cột và chỉnh Data/Chart options |
| Explorer 3 không chạy Flux | InfluxDB 3 Explorer dùng SQL/InfluxQL | Viết lại query bằng SQL hoặc InfluxQL |
| Dashboard link không mở cho đồng nghiệp | Dashboard Explorer thuộc user tạo | Export dashboard và để người khác import |
| Import dashboard có cell rỗng | Database mapping hoặc schema ở môi trường đích khác | Chọn đúng database và sửa table/column trong query |
| Chart lớn bị downsample | Explorer v1.12+ tự downsample một số loại chart khi vượt ngưỡng | Aggregate ở query hoặc dùng table/export nếu cần xem chi tiết |
| Explorer auto-refresh không chạy ở tab ẩn | Explorer tạm dừng refresh tab hidden | Đưa tab ra foreground hoặc refresh thủ công khi cần |
| Core query bị giới hạn time range | InfluxDB 3 Core giới hạn tối đa 72 giờ theo docs hiện hành | Chia query thành các khoảng nhỏ hoặc dùng dữ liệu aggregate |
| Restore dashboard nhưng version không giống ban đầu | Restore được lưu thành một version mới | Kiểm tra Version history và chọn đúng snapshot cần phục hồi |
| Threshold đổi màu nhưng không có notification | Threshold là cấu hình visualization | Tạo check/alert và notification riêng |

## 16. Bài tập tự kiểm tra

### Bài 1 — Cell là gì?

Dashboard InfluxDB 2.x gồm những thành phần trực quan nào?

**Đáp án:** Dashboard chứa một hoặc nhiều dashboard cells. Mỗi cell chạy query và biểu diễn kết quả bằng visualization.

### Bài 2 — Biến thời gian

Trong Flux dashboard query, biến nào lấy start và stop từ time range selector?

**Đáp án:** v.timeRangeStart và v.timeRangeStop.

### Bài 3 — Độ rộng aggregate

Vì sao dashboard 2.x dùng v.windowPeriod thay vì luôn đặt every: 1s?

**Đáp án:** v.windowPeriod thay đổi theo khoảng truy vấn và kích thước cell, giúp giảm mật độ điểm khi zoom ra khoảng dài.

### Bài 4 — Query variable

Query variable 2.x chỉ dùng cột nào và table nào của output stream?

**Đáp án:** Chỉ dùng cột _value và table đầu tiên. Cần rename() sang _value và group() thành một table nếu cần.

### Bài 5 — Loại variable

Khi danh sách site là tĩnh, không cần truy vấn InfluxDB, chọn loại variable nào?

**Đáp án:** CSV variable. Nếu cần ánh xạ tên dễ đọc sang ID kỹ thuật, có thể dùng Map variable.

### Bài 6 — Explorer query language

Có thể chạy Flux trực tiếp trong InfluxDB 3 Explorer không?

**Đáp án:** Không. Explorer dùng SQL hoặc InfluxQL; Flux không được hỗ trợ trong InfluxDB 3 Core.

### Bài 7 — Time interval Explorer

Macro nào trong Explorer dùng để gom time column theo interval dashboard?

**Đáp án:** $__dateBin(column). $__interval cung cấp giá trị interval hiện hành. Các macro cần dashboard time range.

### Bài 8 — Cell time override

Dashboard đang hiển thị 6 giờ gần nhất, một cell cần xem cùng khoảng thời gian ngày hôm trước. Dùng setting nào?

**Đáp án:** Cell settings > Shift by 1d.

### Bài 9 — Chia sẻ dashboard Explorer

Vì sao chỉ gửi Copy link có thể không đủ để đồng nghiệp mở dashboard?

**Đáp án:** Dashboard Explorer thuộc user tạo; link view không cấp bản sao dashboard cho user khác. Export dashboard rồi để người nhận import.

### Bài 10 — Dashboard và alert

Gauge chuyển đỏ khi vượt ngưỡng có tự gửi webhook không?

**Đáp án:** Không. Màu/threshold là visualization. Cần check/alert và notification riêng để gửi thông báo.

## 17. Checklist trước khi đưa dashboard vào vận hành

- [ ] Dashboard có mục tiêu và đối tượng người xem rõ ràng.
- [ ] KPI quan trọng nằm ở vị trí dễ thấy.
- [ ] Cell có tên, mô tả, đơn vị và legend dễ hiểu.
- [ ] Query dùng time range phù hợp và filter sớm.
- [ ] Raw points chỉ dùng khi cần điều tra chi tiết.
- [ ] Dashboard 2.x dùng variables đúng tên và đúng scope organization.
- [ ] Query variable trả _value trong một table.
- [ ] Explorer 3 dùng SQL/InfluxQL, không dùng Flux.
- [ ] Timezone được thống nhất và ghi rõ.
- [ ] Refresh interval cân bằng giữa freshness và tải query.
- [ ] Chart large-result/downsampling đã được hiểu đúng.
- [ ] Cell riêng time range được ghi chú để tránh so sánh sai.
- [ ] Export/backup dashboard được thực hiện trước thay đổi lớn.
- [ ] Người nhận dashboard có quyền dữ liệu.
- [ ] Alert notification được cấu hình riêng nếu nghiệp vụ cần thông báo.
- [ ] Đã thử nghiệm query rỗng, time range dài và sensor/host mất kết nối.

## 18. Ghi nhớ

- Dashboard là tập hợp cells; mỗi cell có query, visualization, tên và time behavior.
- InfluxDB 2.x UI sử dụng Flux dashboard queries và v.* variables.
- v.timeRangeStart, v.timeRangeStop và v.windowPeriod giúp query theo time selector và độ phân giải phù hợp.
- Custom variable 2.x có Map, Query và CSV; query variable dùng _value từ table đầu tiên.
- InfluxDB 3 Explorer sử dụng SQL hoặc InfluxQL, có Data Explorer và dashboard cells; không dùng Flux.
- Explorer v1.12+ có time/interval control, auto-refresh, cell time override, compare, chart types, version history và import/export.
- Explorer dashboard thuộc user tạo; export/import là cách chia sẻ bản dashboard cho user khác.
- Enterprise v3.11+ tích hợp Explorer; Core dùng standalone Docker.
- Chart threshold và annotation giúp giải thích dữ liệu nhưng không thay thế alert rule/notification.
- Tối ưu dashboard bằng time range, filter, aggregate, refresh hợp lý và query result vừa đủ.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v2 — Get started visualizing data: dashboard, cells và variables](https://docs.influxdata.com/influxdb/v2/get-started/visualize/)
2. [InfluxDB OSS v2 — Create a dashboard: create, import, clone, cells và notes](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/create-dashboard/)
3. [InfluxDB OSS v2 — Control a dashboard: timezone, refresh, time range và presentation mode](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/control-dashboard/)
4. [InfluxDB OSS v2 — Use and manage dashboard variables](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/)
5. [InfluxDB OSS v2 — Dashboard variable types: Map, Query và CSV](https://docs.influxdata.com/influxdb/v2/visualize-data/variables/variable-types/)
6. [InfluxDB 3 Explorer — Build dashboards: cells, layout, share, manage](https://docs.influxdata.com/influxdb3/explorer/dashboards/)
7. [InfluxDB 3 Explorer — Install Explorer: Core và Enterprise version requirements](https://docs.influxdata.com/influxdb3/explorer/install/)
8. [InfluxDB 3 Explorer — Query data in Data Explorer: SQL và InfluxQL](https://docs.influxdata.com/influxdb3/explorer/data-explorer/)
9. [InfluxDB 3 Explorer — Visualize data: chart types, column roles và large results](https://docs.influxdata.com/influxdb3/explorer/visualize-data/)
10. [InfluxDB 3 Explorer — Chart options: units, thresholds, axes, colors và legends](https://docs.influxdata.com/influxdb3/explorer/visualize-data/chart-options/)
11. [InfluxDB 3 Explorer — Set dashboard time and refresh](https://docs.influxdata.com/influxdb3/explorer/dashboards/time-and-refresh/)
12. [InfluxDB 3 Explorer — Import and export dashboards/Grafana JSON](https://docs.influxdata.com/influxdb3/explorer/dashboards/grafana/)
13. [InfluxDB 3 Explorer — Restore dashboard versions and deleted dashboards](https://docs.influxdata.com/influxdb3/explorer/dashboards/versions/)
14. [InfluxDB OSS v2 — Use annotations in dashboards](https://docs.influxdata.com/influxdb/v2/visualize-data/annotations/)

*Nội dung phân biệt InfluxDB OSS/Cloud 2.x UI và InfluxDB 3 Explorer. Các tính năng mới như Heatmap, Candlestick, State timeline, version history và tích hợp Explorer phụ thuộc Explorer version; đối chiếu release thực tế trước khi vận hành. Bài tập trung vào dashboard và visualization; cấu hình alert/check/notification là một phần riêng. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
