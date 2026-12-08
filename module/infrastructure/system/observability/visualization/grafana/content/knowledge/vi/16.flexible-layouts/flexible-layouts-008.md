# Kiểm tra bố cục trên màn hình lớn, nhỏ và chế độ trình chiếu

> **Chương:** Bố cục linh hoạt  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi học tập:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Dashboard Grafana có thể rất dễ đọc khi người thiết kế mở trên màn hình 27 inch, nhưng trở nên khó dùng khi kỹ sư trực ca xem trên laptop, màn hình chia sẻ trong cuộc họp sự cố hoặc điện thoại. Các biểu đồ bị hẹp, tiêu đề bị cắt, legend chiếm hết không gian, bảng phải cuộn ngang hoặc nút điều hướng không còn dễ chạm. Ngược lại, một dashboard thiết kế riêng cho laptop có thể để lại nhiều khoảng trống và chữ quá nhỏ khi chiếu lên màn hình lớn.

Vì vậy, **hoàn thành dashboard không chỉ là chạy query đúng**. Cần kiểm tra **bố cục, mức độ dễ đọc, khả năng tương tác và tải truy vấn** trong những điều kiện hiển thị thực tế. Bài học hướng dẫn xây dựng một **ma trận kiểm thử giao diện** và một quy trình nghiệm thu cho dashboard Grafana trên màn hình lớn, màn hình nhỏ và chế độ trình chiếu/TV/kiosk.

**Kết quả mong đợi:** Người học xác định được mục đích từng màn hình; nhận ra lỗi bố cục theo kích thước viewport; dùng grid/layout, rows hoặc tabs phù hợp với phiên bản Grafana; thiết kế panel có tiêu đề, unit, legend, links và variables đọc được; kiểm tra chế độ toàn màn hình, kiosk và playlist; phát hiện ảnh hưởng của kích thước panel lên độ phân giải query; bàn giao dashboard cùng bằng chứng kiểm thử.

## 1. Bốn bối cảnh sử dụng có yêu cầu khác nhau

Không có một bố cục tối ưu cho mọi điều kiện. Hãy bắt đầu từ **người xem cần làm gì**, không phải chọn kích thước panel theo cảm giác.

| Bối cảnh | Người sử dụng | Câu hỏi cần trả lời | Ưu tiên thiết kế |
|---|---|---|---|
| **Màn hình vận hành lớn** | Nhóm SRE/NOC theo dõi nhiều service | “Hệ thống nào đang bất thường?” | Tổng quan, tín hiệu quan trọng nổi bật, xem được từ xa |
| **Laptop/desktop** | Kỹ sư điều tra incident | “Biểu đồ nào thay đổi và vì sao?” | Nhiều panel nhưng còn đọc được legend, tooltip, links |
| **Tablet/điện thoại** | Người trực xem nhanh lúc di chuyển | “Có cảnh báo gì cần phản ứng?” | Ưu tiên vài chỉ số chính, cuộn dọc, tương tác chạm |
| **Trình chiếu/phòng họp** | Người thuyết trình và người xem từ xa | “Bằng chứng nào giải thích diễn biến?” | Chữ lớn, thứ tự kể chuyện, thời gian và nguồn rõ |

### Phân biệt ba câu hỏi kiểm thử

1. **Nhìn thấy được không?** Các thành phần có bị cắt, tràn, chồng, hoặc ngoài màn hình không?
2. **Hiểu đúng được không?** Tên chỉ số, đơn vị, khoảng thời gian, dữ liệu thiếu và màu cảnh báo có rõ không?
3. **Dùng được không?** Người xem có đổi biến, đọc tooltip, click data link và chuyển sang Explore/logs/traces được không?

Một dashboard chỉ **không bị vỡ giao diện** chưa chắc đáp ứng cả ba. Nếu ô p95 hiện “0.8” nhưng thiếu đơn vị, người xem có thể tưởng 0,8 ms thay vì 0,8 s; đó là lỗi **khả năng hiểu**, không phải lỗi render.

## 2. Chọn bố cục dựa trên mức ưu tiên thông tin

Một dashboard vận hành nên có thứ bậc rõ ràng:

1. **Nhóm KPI đầu trang:** trạng thái dịch vụ, requests/s, error ratio, p95 latency, dữ liệu có đang cập nhật không.
2. **Xu hướng:** Time series của traffic, 5xx và latency để biết biến động khi nào.
3. **Phân tách theo đối tượng:** breakdown theo service, instance, route hoặc cluster.
4. **Bằng chứng điều tra:** logs, traces, bảng top lỗi, links sang Explore/Tempo.
5. **Thông tin thứ cấp:** version, owner, ghi chú, bảng chi tiết nhiều cột và các panel dùng ít thường xuyên.

~~~mermaid
flowchart TD
    A["Bắt đầu: incident cần phát hiện nhanh"] --> B["Hàng KPI: Traffic / Errors / Latency / Freshness"]
    B --> C["Xu hướng: Time series và mốc thay đổi"]
    C --> D["Khoanh vùng: service, route, cluster"]
    D --> E["Bằng chứng: Logs, traces, data links"]
    E --> F["Kết luận và hành động tiếp theo"]
~~~

Thứ tự này cũng là **thứ tự đọc khi màn hình nhỏ chỉ còn cuộn dọc**. Nếu phần quan trọng nhất nằm ở cuối dashboard, điện thoại và màn hình trình chiếu sẽ khiến người xem mất nhiều thao tác mới tới được câu trả lời.

### Dashboard tổng quan và dashboard điều tra không nhất thiết giống nhau

Dashboard **Overview** dành cho NOC nên có ít yếu tố tương tác, các panel rõ ràng và một số đường liên kết ổn định. Dashboard **Investigation** có thể chứa nhiều variables, bảng/logs chi tiết, histogram và các panel nhiều đường hơn.

Đừng ép mọi bảng log hoặc mọi trace vào màn hình TV chỉ vì chúng tồn tại trên dashboard điều tra. Một lựa chọn tốt là từ overview có **data link** dẫn tới dashboard chi tiết, mang theo service và time range; khi trình chiếu, overview trở thành điểm dẫn chuyện còn dữ liệu chi tiết mở theo yêu cầu.

## 3. Hiểu khả năng và giới hạn của layout Grafana

Grafana có các cơ chế bố cục thay đổi theo phiên bản. **Classic grid layout** phổ biến sắp panels trên lưới 24 cột; các phiên bản mới có thể cung cấp những layout động như **Auto grid**, **Rows** và **Tabs**, với tính năng, tùy chọn và trạng thái hỗ trợ tùy phiên bản.

| Cơ chế | Cách vận hành tổng quát | Điểm cần kiểm tra |
|---|---|---|
| **Classic grid** | Panel có vị trí/kích thước trên lưới, thường qua `gridPos` | Kích thước panel, thứ tự đọc khi viewport hẹp, khoảng trống |
| **Auto grid** (nếu có) | Tự bố trí panel theo cài đặt bố cục | Số cột, kích cỡ tối thiểu và hành vi khi thu hẹp |
| **Rows** | Gom nhóm panel, có thể thu gọn/mở rộng | Panel quan trọng có bị giấu trong row đang đóng không? |
| **Tabs** (nếu có) | Chia các nhóm panel thành thẻ | Người xem TV có biết tab nào đang được chọn không? |
| **Repeated panels/rows** | Sinh thêm panel/row theo giá trị variable | Chiều dài dashboard, số query và cách xếp khi chọn All |
| **Full screen / kiosk** | Thay cách hiển thị điều hướng Grafana | Không tự thay đổi chất lượng nội dung panel |

**Lưu ý phiên bản:** Tên menu, loại layout mặc định và mức hỗ trợ responsive có thể khác giữa Grafana Cloud, self-managed và các release. Không giả định rằng **mọi dashboard tự động đổi thành một cột tối ưu trên điện thoại**, hoặc mọi phiên bản đều có Tabs/Auto grid. Hãy thử chính phiên bản đang dùng.

### Grid 24 cột: đơn vị bố cục khác pixel màn hình

Trong các dashboard dùng classic grid, ví dụ:

| Chiều rộng `w` | Số panel có thể xếp trên một hàng 24 cột | Trường hợp thường dùng |
|---:|---:|---|
| 24 | 1 | Biểu đồ quan trọng cần xem rộng |
| 12 | 2 | Hai Time series cần so sánh |
| 8 | 3 | Ba panel cùng nhóm |
| 6 | 4 | Bốn KPI/Stat đơn giản |

`w=6` nghĩa là **6 đơn vị của lưới**, không phải 6 pixel hay cố định 25% bề rộng của mọi thiết bị theo cùng một cách render. Panel còn có `h` (chiều cao trong đơn vị lưới), `x`, `y`. Trong những dashboard truyền thống, mỗi hàng lưới có quy đổi pixel theo hệ thống layout; kiểm tra dashboard thật thay vì suy từ `h` ra chiều cao tuyệt đối trên mọi phiên bản.

Một panel Time series cao nhưng quá hẹp có thể không đủ chỗ cho trục Y, legend và tooltip. Một panel Stat đơn giản lại có thể hoạt động tốt ở bề ngang nhỏ, nếu giá trị và label không bị cắt.

## 4. Thiết kế một bố cục mẫu cho dashboard checkout

Giả sử dashboard theo dõi dịch vụ checkout, có các signals từ Prometheus, Loki và Tempo. Bố cục mẫu cho **màn hình laptop/desktop**:

~~~text
┌───────────────┬───────────────┬───────────────┬───────────────┐
│ Requests/s    │ HTTP 5xx      │ Latency p95   │ Data freshness│
├───────────────────────────────┬───────────────────────────────┤
│ Traffic by service            │ HTTP 5xx ratio by service     │
├───────────────────────────────┴───────────────────────────────┤
│ p95 latency over time                                         │
├───────────────────────────────┬───────────────────────────────┤
│ Top failing routes            │ Recent relevant log entries   │
└───────────────────────────────┴───────────────────────────────┘
~~~

Hàng đầu chứa 4 Stats đơn giản; hai panel Time series bên dưới mỗi panel nửa bề ngang; p95 latency có toàn chiều ngang vì trục, legend và chi tiết có thể cần rộng; bảng/logs để dưới cùng. Đây là **minh họa**, không buộc mọi tổ chức dùng đúng bốn KPI.

### Bố cục thu gọn trên điện thoại

~~~text
┌────────────────────────┐
│ Checkout overview      │
│ Environment / Service  │
├────────────────────────┤
│ HTTP 5xx               │
├────────────────────────┤
│ Latency p95            │
├────────────────────────┤
│ Requests/s             │
├────────────────────────┤
│ Data freshness         │
├────────────────────────┤
│ Traffic trend          │
├────────────────────────┤
│ Error ratio trend      │
├────────────────────────┤
│ Link: investigate logs │
└────────────────────────┘
~~~

Đây là **đích thiết kế về mức ưu tiên**, không khẳng định Grafana tự xếp mọi panel theo đúng sơ đồ này trên điện thoại. Nếu phiên bản/layout không hỗ trợ điều chỉnh thứ tự hiển thị theo viewport, có thể cần **dashboard mobile/quick view riêng** hoặc chỉnh lại thứ tự trong lưới gốc để màn hình hẹp vẫn ưu tiên đúng panel.

### Kiểm tra nội dung trước mỹ thuật

Với KPI `HTTP 5xx ratio`:

- Tên cần thể hiện là tỷ lệ lỗi, không phải số lỗi tuyệt đối.
- Nếu PromQL trả tỷ số `0.024`, unit là **Percent (0.0–1.0)** để hiển thị khoảng 2,4%.
- Threshold màu phải dựa vào quy định/SLO thật, không tự dùng màu đỏ để kết luận service lỗi.
- Khi query không trả series, phải phân biệt **No data** và tỷ lệ 0%.

Nếu bốn KPI phía trên đã sai unit/semantics, việc xếp chúng thành hàng đẹp chỉ làm người xem dễ tiếp nhận **thông tin sai** hơn.

## 5. Lập ma trận viewport trước khi kiểm thử

Thử nghiệm nên bao phủ cả **kích thước viewport** và **hoàn cảnh sử dụng**. Kích thước trình duyệt không nhất thiết bằng độ phân giải thiết bị: thanh công cụ, mức zoom, scaling hệ điều hành và ứng dụng chia sẻ màn hình đều làm giảm vùng hiển thị thực.

| Tình huống thử | Viewport mục tiêu minh họa | Cách dùng | Cần quan sát |
|---|---|---|---|
| Desktop rộng | khoảng **1920 × 1080** | Mở dashboard trong trình duyệt | Bố cục, khoảng trắng, Time series, nhiều KPI |
| Laptop phổ thông | khoảng **1366 × 768** | Điều tra và chuyển tabs | Trục, legend, số panel còn đọc được |
| Tablet ngang/dọc | khoảng **1024 × 768** hoặc **768 × 1024** | Chạm và cuộn | Biến, table, tooltip, panel tự xếp |
| Điện thoại | khoảng **390 × 844** | Xem nhanh trạng thái | Cuộn dọc, số, đường link, thao tác chạm |
| TV/phòng họp | khoảng **1920 × 1080** hoặc độ phân giải thực | Đọc từ xa, ít tương tác | Cỡ chữ, trạng thái, mốc thời gian, kiosk |
| Trình chiếu bị thu hẹp | Vùng hiển thị sau khi chia sẻ/presenter view | Thuyết trình | Ẩn menu, nội dung không bị che, bối cảnh |

**Đây là bộ kích thước kiểm thử gợi ý**, không phải breakpoint chính thức của Grafana. Với màn hình tổ chức đang dùng, đo vùng nhìn thực sau khi bật display scaling, trình duyệt và công cụ họp.

### Các biến thể nên thử thêm

1. Mức zoom trình duyệt **100%** và **125% hoặc 150%** để đánh giá người dùng cần chữ lớn.
2. Chế độ **light** và **dark** (nếu người dùng được phép đổi theme).
3. Dashboard trong trạng thái **không đăng nhập/thiếu quyền** nếu đó là trường hợp được hỗ trợ hợp pháp trong môi trường.
4. Variable chọn **một service**, **nhiều service**, và **All** nếu dashboard cho phép.
5. Time range ngắn **15 phút** so với **24 giờ**; những biểu đồ có thể đổi mật độ điểm dữ liệu và legend.
6. Khi **có sự cố**, nhiều cảnh báo cùng xuất hiện; khi **ít dữ liệu**, có panel No data.

Không yêu cầu phải giả lập mọi thiết bị vật lý, nhưng ít nhất cần có **màn hình lớn, laptop, màn hình hẹp và trường hợp trình chiếu** để chứng minh bố cục không chỉ được thiết kế cho một viewport.

## 6. Kiểm tra trên màn hình lớn và TV

Màn hình lớn không tự đồng nghĩa thông tin dễ đọc. Một TV cách người xem vài mét có thể cho diện tích pixel rộng nhưng **góc nhìn chữ rất nhỏ**.

### Kịch bản nghiệm thu màn hình lớn

1. Mở dashboard Overview trên màn hình thực hoặc độ phân giải mô phỏng tương ứng.
2. Đứng tại khoảng cách mà người trực ca thường xem. Đọc tiêu đề `HTTP 5xx`, `p95 latency`, unit, service name và trạng thái dữ liệu.
3. Kiểm tra các KPI quan trọng có nằm **trong vùng nhìn đầu tiên**, không cần cuộn.
4. Xem Time series: trục Y có unit, trục X có mốc thời gian rõ, đường biểu diễn và threshold phân biệt được.
5. Xem bảng: tên cột có bị tràn; có cột nào quá hẹp để xác định service hay incident không?
6. Nếu có nhiều dịch vụ, legend có quá dài và đẩy vùng vẽ xuống nhỏ không?
7. Kiểm tra bảng màu trên độ sáng thực của TV; người xem có phân biệt các service và trạng thái mà không chỉ dựa vào màu không?
8. Kiểm tra refresh và timestamp. Không để dữ liệu **hết cập nhật** mà trông như thời gian thực.

### Những lỗi chỉ dễ thấy ở TV

| Lỗi | Nguyên nhân phổ biến | Cách xử lý |
|---|---|---|
| Chữ vẫn nhỏ dù panel to | Nhiều KPI/series chen trong một khung | Giảm nội dung, tách panel, sử dụng Stat có tên rõ |
| Quá nhiều biểu đồ khiến không biết nhìn đâu | Chưa phân cấp thông tin | Nhóm headline metrics, chuyển chi tiết sang dashboard khác |
| Legend gần như không đọc được từ xa | Tên series dài, quá nhiều giá trị | Dùng legend ngắn, lọc/top N và link điều tra |
| Màu cảnh báo thiếu tương phản | Palette hợp laptop nhưng không hợp TV | Kiểm tra trực tiếp, thêm nhãn/trạng thái/đường nét |
| Màn hình cuộn dài | Quá nhiều hàng/repeated panels | Thiết kế overview ngắn hơn, cân nhắc playlist có chủ đích |
| Không biết đang xem production hay staging | Biến Environment bị ẩn hoặc ở ngoài vùng nhìn | Hiển thị scope rõ ở dashboard title/panel description |

TV nên ưu tiên **tổng quan hoạt động**. Những thao tác cần đọc log JSON dài, kéo thanh cuộn bảng hoặc kiểm tra trace waterfall thường nên thực hiện tại workstation của kỹ sư, không ép người xem TV phải làm.

## 7. Kiểm tra trên laptop và màn hình nhỏ

Laptop thường là nơi kỹ sư **thực sự điều tra**. Dù rộng hơn điện thoại, không gian bị giới hạn bởi thanh công cụ, trình duyệt, chat incident và tài liệu đang mở cạnh nhau.

### Kiểm thử panel Time series

Ở viewport khoảng 1366 × 768:

- Tiêu đề có hiển thị toàn bộ ý nghĩa chỉ số không? `Latency p95` khác với `Latency`.
- Trục Y có đơn vị đúng? Seconds, milliseconds, requests/s, percent?
- Trục X có mốc thời gian nhận diện được, không chồng chữ?
- Tooltip có hiển thị series và giá trị mà không che gần hết đường biểu diễn?
- Legend theo service có chiếm hơn nửa panel không?
- Một panel quá hẹp có khiến Grafana giảm số mốc/điểm hiển thị hoặc ẩn bớt phần trang trí không?

Trong biểu đồ có nhiều service, **độ rộng panel** quyết định khả năng đọc cả đường và legend. Một biểu đồ lỗi theo từng route có thể cần **w=24** thay vì w=12 trong classic grid. Tăng chiều cao không thay thế được độ rộng khi tên route dài.

### Kiểm thử Table

1. Cột định danh `service`, mức lỗi và p95 phải hiện trước khi cuộn ngang.
2. Số không bị cắt phần dấu trừ, đơn vị, phần trăm hoặc chữ số thập phân.
3. Cột `message` dài có wrap/truncate phù hợp; vẫn có cách mở toàn bộ log khi điều tra.
4. Sort theo cột số vẫn đúng **numeric**, không sort theo chuỗi `"10%"`, `"2%"`.
5. Nếu có data link tới Tempo hoặc runbook, link phải dễ click ngay cả khi cell hẹp.
6. Có cột Time hoặc thông tin timestamp khi hiển thị log/event, tránh nhầm dữ liệu cũ với sự cố hiện tại.

Với bảng rất rộng, **horizontal scroll có thể chấp nhận ở dashboard điều tra**, nhưng một bảng overview phải cho người xem đọc các cột quan trọng trước khi cuộn. Không cần cố nhét mọi metadata và trace ID vào một hàng có độ rộng cố định.

## 8. Kiểm tra trên tablet và điện thoại

Màn hình nhỏ là phép thử quan trọng cho **thứ tự panel**, **tính ưu tiên** và **khả năng tương tác không dùng chuột**.

### Checklist thao tác chạm

| Thành phần | Phải kiểm thử | Giải pháp khi thất bại |
|---|---|---|
| **Variables** | Có mở được dropdown Environment/Cluster/Service không? | Giảm số biến trên overview; dùng dashboard quick view |
| **Time picker** | Có đổi khoảng thời gian và nhận biết range đã chọn? | Đặt thời gian mặc định phù hợp, link drill-down rõ |
| **Stat** | Giá trị, đơn vị và tên không cắt? | Giảm nội dung, tránh title dài, tăng khoảng trống |
| **Time series** | Có xem được legend/tooltip và nhận biết đường? | Ít series hơn, nhấn series chính, mở chi tiết ở trang khác |
| **Table** | Có đọc được cột quan trọng mà không bị cuộn ngang quá mức? | Ẩn cột thứ yếu, tách bảng chi tiết |
| **Data link** | Chạm được, đích đúng service/time range? | Dùng link rõ và thử trên thiết bị chạm |
| **Drilldown** | Mở Explore/logs/traces có bị mất ngữ cảnh? | Truyền biến và time range, kiểm tra data source |

**Không thiết kế tương tác chỉ dựa vào hover.** Trên điện thoại không có thao tác hover chuột như desktop. Nếu một thông điệp quan trọng chỉ xuất hiện khi rê vào điểm dữ liệu, phải có cách khác để người sử dụng chạm/xem chi tiết hoặc đọc trong panel/bảng.

### Khi dashboard trở thành một cột

Trên một số layout/phiên bản, panels có thể xếp dọc trên viewport hẹp. Khi đó phải kiểm tra:

1. Thứ tự xếp có đúng **KPI → xu hướng → bằng chứng** không?
2. Có panel nhỏ nhưng cao bất thường làm người xem phải cuộn qua nhiều màn hình?
3. Một row bị thu gọn có giấu mất KPI cảnh báo quan trọng?
4. Repeated panels với All có tạo hàng chục panel nối tiếp, khiến dashboard khó đến cuối?
5. Bảng/histogram hoặc Node graph có còn dùng được trên vùng quá hẹp không?

Nếu bản Grafana không xếp lại theo yêu cầu, tạo **dashboard quick view** riêng, ít panel, tập trung trạng thái và link sang dashboard đầy đủ là giải pháp thực dụng. Nó **không thay thế** việc kiểm thử chính dashboard gốc trên thiết bị nhỏ.

## 9. Kiểm tra chế độ Full screen, Kiosk và trình chiếu

Ba hình thức dễ bị nhầm:

| Hình thức | Mục tiêu | Giới hạn |
|---|---|---|
| **Browser full screen** | Trình duyệt chiếm toàn màn hình, ít viền hệ điều hành | Grafana vẫn có thể hiện menu và thanh công cụ |
| **Grafana kiosk/TV mode** | Ẩn một phần chrome/navigation của Grafana để tập trung vào dashboard | Không thay đổi query, permission hoặc chất lượng panel |
| **View panel / panel full screen** | Phóng một panel khi cần trình bày chi tiết | Mất bối cảnh của những panel khác nếu người xem không được dẫn dắt |
| **Playlist** | Luân phiên nhiều dashboard theo lịch phát | Không thay thế phân tích một dashboard, có rủi ro bỏ lỡ trang đang chiếu |

Tùy phiên bản Grafana, có tùy chọn **Kiosk mode** trong giao diện hoặc tham số URL như `?kiosk`, `?kiosk=tv`. **Hãy kiểm tra trong chính bản Grafana sử dụng**, vì vị trí lệnh, tham số và cách ẩn thanh điều hướng có thể khác nhau. URL kiosk chỉ là chế độ hiển thị, **không cấp quyền truy cập mới**.

### Quy trình chuẩn bị trước khi trình chiếu

1. Xác định khán giả cần xem **tổng quan vận hành** hay **bằng chứng của một sự cố**.
2. Chọn dashboard thích hợp và xác nhận data source, service, environment, cluster, time range.
3. Nếu thuyết trình về incident đã qua, chọn **absolute time range** để tránh dữ liệu di chuyển theo thời gian thực.
4. Nếu làm TV theo dõi hiện tại, chọn **relative time range** hợp lý và auto-refresh phù hợp với scrape interval/backend.
5. Mở dashboard ở chế độ thông thường để kiểm tra tiêu đề, legend, ngưỡng và dữ liệu; sau đó bật full screen/kiosk nếu có.
6. Kiểm tra lại trên màn hình **được chiếu thực tế**, không chỉ trên laptop của người trình bày.
7. Xem tiêu đề/service/environment/time range có còn hiện hoặc được ghi rõ sau khi ẩn menu không.
8. Thử chuyển panel/playlist hoặc về chế độ thông thường; ghi cách thao tác cho người trực vận hành.
9. Đảm bảo không có thông tin nhạy cảm vô tình lộ trên màn hình công cộng khi chiếu.

**Lưu ý riêng cho chia sẻ màn hình:** Cửa sổ ứng dụng họp, thanh người tham dự hoặc lớp phủ presenter có thể che góc trên/phải, nơi Grafana đặt time picker, refresh hoặc variables. Nên thử ở chế độ share thật và kiểm tra vùng bị che.

### Playlist không phải tự động đảm bảo mọi dashboard được xem đủ

Ví dụ playlist có 3 dashboard, mỗi dashboard xuất hiện trong 30 giây. Một biểu đồ phức tạp với log table dài sẽ không đủ thời gian cho người xem tự tìm dữ kiện; người vận hành nên dùng **dashboard summary** cho playlist, và có cơ chế mở dashboard chi tiết khi cần.

Không tự đặt tốc độ playlist hoặc auto-refresh dựa trên ý tưởng “càng nhanh càng tốt”: cần tính tới latency truy vấn, tải backend, khả năng đọc và yêu cầu vận hành. Các cách tạo playlist và thiết lập thời lượng thay đổi theo phiên bản; kiểm tra menu thực tế.

## 10. Độ phân giải panel có thể thay đổi cả dữ liệu hiển thị

Đây là một bẫy đặc biệt trong Grafana: cùng một biểu thức nhưng panel rộng/hẹp khác nhau có thể làm **độ phân giải query** thay đổi, đặc biệt với Prometheus.

### Ba thứ thời gian không đồng nghĩa

| Khái niệm | Ý nghĩa | Có thể đổi khi resize? |
|---|---|---|
| **Scrape interval** | Khoảng Prometheus thu thập mẫu từ target | **Không** chỉ vì resize |
| **Query step / `$__interval`** | Khoảng các thời điểm đánh giá/độ phân giải do Grafana lựa chọn theo range và giới hạn điểm | **Có thể** |
| **`$__rate_interval`** | Cửa sổ tính `rate()` được Grafana chọn dựa trên `$__interval` và scrape interval cấu hình | **Có thể** |

Ví dụ panel traffic:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="staging",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
~~~

Với Prometheus, Grafana thường tính:

~~~text
$__rate_interval =
  max($__interval + scrape_interval, 4 * scrape_interval)
~~~

Ở một panel rộng, hệ thống có thể đánh giá nhiều điểm hơn. Khi panel thu hẹp, `$__interval` có thể lớn hơn, khiến step và cả cửa sổ rate thay đổi. Đường biểu diễn có thể **mượt hơn** và những đợt lỗi ngắn trở nên khó nhận ra.

Điều này **không phải do màn hình nhỏ tự thay đổi dữ liệu trong Prometheus**; đó là hệ quả của việc Grafana yêu cầu dữ liệu ở **độ phân giải khác** để phù hợp số điểm vẽ.

### Cách kiểm chứng

1. Chọn cùng data source, labels và **time range** trên desktop và màn hình hẹp.
2. Mở **Inspect → Query** hoặc Query inspector trong phiên bản được dùng.
3. Ghi range selector thực sau khi nội suy (ví dụ `[1m]`) và step/interval nếu inspector có.
4. So sánh các query đã gửi: có thực sự giống nhau không hay thay đổi `step`, `maxDataPoints`, `$__interval`?
5. Xác nhận mức khác biệt là điều chỉnh độ phân giải chứ không phải thay service, environment hoặc dữ liệu bị missing.
6. Nếu dashboard dùng để phân tích peak ngắn, mở Time series chi tiết hoặc đặt một **cửa sổ đo cố định** khi định nghĩa chỉ số yêu cầu, đồng thời kiểm tra khả năng hiển thị.

**Không ép Max data points cực cao chỉ để tạo đường dày.** Một panel TV xem vài ngày có thể gây tải lớn nếu bắt Prometheus trả số điểm quá nhiều; tăng điểm vẽ không làm tăng mật độ mẫu được scrape thật.

## 11. Biến dashboard và bố cục trên những màn hình khác nhau

Một dashboard có chuỗi variables `environment → cluster → service` có thể hoạt động tốt khi đủ chỗ, nhưng ở màn hình hẹp các dropdown chiếm nhiều dòng; trong kiosk chúng có thể bị ẩn hoặc khó truy cập.

### Quy tắc bố trí variable

- Đặt những bộ lọc **thực sự quyết định phạm vi** ở nơi người sử dụng nhận biết được: Environment, Cluster, Service, Time range.
- Chỉ mở **Multi-value/All** khi người xem có thể xử lý lượng series tạo ra; trong phòng chiếu, `Service=All` có thể khiến cả trăm đường xuất hiện.
- Dùng nhãn ngắn, rõ: `Environment`, `Cluster`, `Service` thay vì tên kỹ thuật dài.
- Kiểm tra dropdown khi chỉ có một giá trị, khi có nhiều lựa chọn, và khi lựa chọn cũ không còn hợp lệ.
- Nếu dùng playlist/kiosk không tương tác, chọn sẵn giá trị đúng và **hiển thị phạm vi trong title/description** để người xem không nhầm staging với production.
- Nếu dùng URL để mở dashboard với variables, kiểm tra các tham số `var-environment`, `var-cluster`, `var-service` theo cơ chế Grafana thực tế; link không tự đảm bảo current value luôn hợp lệ.

### Ví dụ danh sách kiểm tra tình huống chọn phạm vi

| Trạng thái biến | Kiểm thử cần làm | Lỗi cần phát hiện |
|---|---|---|
| Một service | Thử trên điện thoại và TV | Đọc rõ service, panel không No data bất thường |
| Hai services | Thử legend, tooltip | Hai series có tên và màu dễ phân biệt |
| All services | Thử hiệu năng và chiều cao legend | Panel quá đông, query quá nặng |
| Đổi cluster | Xem variable Service cập nhật | Giữ nhầm service ở cụm cũ |
| Link từ dashboard overview | Mở đích và đối chiếu time range | Mất environment/cluster khi điều tra |

Biến dashboard **không phải cơ chế bảo mật**. Nếu người xem không được phép truy vấn production, quyền hạn phải được thực thi tại Grafana/data source/backend, không dựa vào ẩn ô chọn trong layout hay kiosk.

## 12. Trình bày log, trace và hình trực quan chuyên biệt

Không phải mọi visualization có thể thu nhỏ an toàn theo cùng cách.

| Visualization | Tốt trên màn hình lớn/laptop | Điều cần xử lý trên màn hình nhỏ/trình chiếu |
|---|---|---|
| **Stat/Gauge** | Tóm tắt nhanh chỉ số | Giá trị và tên phải đủ lớn; đừng bỏ unit |
| **Time series** | Xu hướng theo thời gian, nhiều series | Cắt giảm series, điều chỉnh legend, xem step/query |
| **Table** | Số liệu theo service/route, log fields | Ẩn cột thứ cấp, link sang bảng chi tiết |
| **Logs** | Đọc log lines, fields và trace ID | Tránh nhồi log dài vào TV; dùng số lượng/tóm tắt và link |
| **Trace waterfall** | Xem từng span và dependency | Phù hợp màn hình điều tra rộng hơn TV; mở từ data link |
| **Heatmap/Histogram** | Hiểu phân bố latency, duration | Giữ trục, bucket width và legend rõ; xem binning có thay không |
| **Node graph** | Topology service và mối liên hệ | Đồ thị dày dễ thành búi dây; giới hạn scope, mở detail riêng |
| **Canvas/Geomap** (nếu sử dụng) | Ngữ cảnh trực quan chuyên biệt | Phải kiểm tra tọa độ, chữ, thao tác zoom và click ở từng viewport |

**Canvas** là một **visualization trong Grafana** để sắp đặt phần tử trên panel, không đồng nghĩa với dashboard layout tự thích nghi. Một sơ đồ Canvas bố trí đẹp ở màn hình lớn có thể bị hẹp/khó chạm ở điện thoại. Không giả định các thành phần Canvas tự reflow giống bảng hoặc Auto grid.

### Khi điều tra một lỗi trên thiết bị nhỏ

Thay vì cố đọc mọi chi tiết, quy trình gợi ý:

1. Mở overview, xác nhận Environment/Service và thời gian sự cố.
2. Đọc Stat và Time series p95/5xx để xem mức độ.
3. Chạm **Investigate** hoặc data link tới dashboard chi tiết.
4. Nếu cần, mở Logs Drilldown để tìm log có `trace_id`.
5. Mở Tempo trace khi có ID hợp lệ và đủ quyền; nếu màn hình quá nhỏ, chuyển workstation để đọc waterfall chính xác.

**Link điều tra nên mang đúng ngữ cảnh**, nhưng không tự đảm bảo traces tồn tại: Tempo có sampling, retention và yêu cầu instrumentation riêng.

## 13. Kiểm thử hiệu năng khi đổi bố cục

Số panel nhìn thấy, cách nhóm Rows/Tabs hoặc việc bật Repeated panels có thể ảnh hưởng trải nghiệm tải dashboard. Tuy nhiên **việc một panel bị ẩn hoặc nằm trong row thu gọn không luôn đảm bảo backend sẽ không nhận query**; hành vi có thể phụ thuộc layout, plugin, phiên bản và trạng thái dashboard.

### Kiểm thử có đối chứng

1. Ghi cấu hình ban đầu: số panels, time range, variables, auto-refresh, loại layout và kích thước viewport.
2. Mở dashboard trong một trạng thái đo được, dùng **Query inspector** của những panel đại diện và công cụ đo request/latency phù hợp được tổ chức cho phép.
3. So sánh 1920×1080 với 390×844: query step, số data points, thời gian hiển thị, số series.
4. Thử chọn `service=All` thay vì một service để đo chi phí do cardinality.
5. Nếu dashboard có repeated panels, đếm số panel sinh ra khi biến thay đổi.
6. Nếu dùng Tabs/Rows, kiểm tra liệu panels đang ẩn **thực sự được truy vấn hay không** trong phiên bản đang chạy; đừng coi ẩn UI là tối ưu backend.
7. Đo cả **thời gian đọc hiểu**: dù tải nhanh, dashboard có thể vô dụng nếu người xem cần cuộn qua 30 panel.

### Phân biệt ba loại vấn đề

| Biểu hiện | Có thể do | Hành động đúng |
|---|---|---|
| Dashboard tải lâu ở mọi viewport | Query/data source đắt, nhiều panels/series | Tối ưu queries, filter, số panels và refresh |
| Chỉ chậm khi chọn All | Cardinality, repeated panels, query mở rộng | Giới hạn phạm vi và số series; phân cấp dashboards |
| Dashboard nhanh nhưng điện thoại khó xem | Bố cục và kích thước chữ/legend | Chỉnh layout/nội dung; không cần đổi PromQL tùy tiện |
| Đường Time series trên mobile mượt hơn | Step, max data points/rate window đổi | Đọc Query inspector, so cùng định nghĩa đo |
| TV hiện dữ liệu cũ | Auto-refresh tắt/lỗi, query hoặc ingestion trễ | Kiểm tra timestamp, refresh và scrape/pipeline |

**Không quy mọi lỗi performance cho Grafana frontend.** Prometheus, Loki, Tempo, trình duyệt, mạng, dashboard variables và transformations đều có thể góp phần. Đo có kiểm soát rồi mới tối ưu.

## 14. Bố cục trong dashboard JSON và provisioning

Với classic grid, cấu hình vị trí của mỗi panel thường nằm trong `gridPos` của dashboard JSON. Ví dụ **hai panel Time series** cùng hàng:

~~~json
{
  "panels": [
    {
      "id": 10,
      "type": "timeseries",
      "title": "HTTP requests/s by service",
      "gridPos": {"x": 0, "y": 8, "w": 12, "h": 9}
    },
    {
      "id": 11,
      "type": "timeseries",
      "title": "HTTP 5xx ratio by service",
      "gridPos": {"x": 12, "y": 8, "w": 12, "h": 9}
    }
  ]
}
~~~

Đây là **đoạn minh họa phần panel positioning**, không phải dashboard JSON có thể import đầy đủ: còn thiếu queries, fieldConfig, data source, dashboard metadata và cấu trúc của đúng phiên bản. Nó cho thấy `x=0,w=12` và `x=12,w=12` tạo hai panel trên hàng 24 cột ở classic grid.

### Vì sao phải kiểm tra export từ phiên bản thật?

- **Classic grid** và các layout mới có thể dùng mô hình JSON/dashboard schema khác nhau.
- `gridPos` thể hiện vị trí trong layout, không định nghĩa **responsive breakpoints theo CSS**.
- Copy/paste hoặc chuyển sang Auto grid/Rows/Tabs có thể làm thay đổi cách bố trí và lưu trạng thái trong cấu hình.
- Khi dashboard được quản lý qua **provisioning, Git hoặc IaC**, bản cấu hình trong hệ quản lý mới là nơi thay đổi cần được lưu; sửa trực tiếp trên UI có thể không tồn tại sau lần đồng bộ.
- Một dashboard cũ được migrate qua phiên bản Grafana mới cần kiểm thử lại thứ tự panels, layout, legend và data links.

**Không chỉnh sửa JSON bằng cách đoán thuộc tính của phiên bản khác.** Mở panel bằng UI, lưu, export từ chính môi trường đích rồi review diff trong phạm vi quyền hạn. Không làm thay đổi queries, permissions hay UID của dashboard chỉ để sửa bố cục nếu không cần thiết.

## 15. Quy trình nghiệm thu đầy đủ cho ba nhóm màn hình

Đây là quy trình có thể đưa vào checklist review dashboard trước khi sử dụng trong phòng trực.

### Pha A — Chốt tiêu chí đo trước khi mở trình duyệt

1. Xác định nhóm người xem: NOC/TV, SRE/laptop, on-call/mobile hoặc phòng họp.
2. Liệt kê **3–5 câu hỏi quan trọng** mà dashboard phải trả lời: service nào lỗi, lỗi bắt đầu khi nào, mức độ ra sao, đi tiếp vào đâu.
3. Chọn data sources và metric names thật trong môi trường; mô tả đơn vị của KPI.
4. Xác định Environment, Cluster, Service và time range cố định cho phép thử.
5. Chọn một trường hợp **dữ liệu bình thường**, một trường hợp **có bất thường**, một trường hợp **No data** nếu lab có đủ dữ liệu.

### Pha B — Kiểm thử desktop và laptop

6. Mở desktop 1920×1080, kiểm tra vùng đầu dashboard và bảng/biểu đồ; ghi panel bị lãng phí không gian.
7. Mở laptop 1366×768; kiểm tra tiêu đề, legend, time axis, tooltip và bảng.
8. Đổi service và time range; đảm bảo query đúng scope, không có panel biến mất vì variable sai.
9. Mở link từ panel lỗi sang Logs/Tempo/Explore; xác minh service/time range, quyền, dữ liệu đích.
10. Thử cả legend ngắn/dài và chế độ có nhiều series; kiểm tra đường nào quan trọng nhất vẫn đọc được.

### Pha C — Kiểm thử tablet và mobile

11. Thử tablet 768 px chiều ngang và điện thoại khoảng 390 px; nếu có thiết bị thật, kiểm tra bằng touch.
12. Ghi thứ tự đọc dọc của panels, số lần cuộn để tới KPI chính, cột bảng bị cắt và link khó chạm.
13. Thử mở variable dropdown, time picker, tooltip và link điều tra.
14. Thử tăng zoom/chữ để phát hiện nhãn bị chồng hoặc nút không còn truy cập được.
15. Nếu dashboard phức tạp không thể sử dụng trên điện thoại, đề xuất **quick-view dashboard** và kiểm tra link quay lại trang đầy đủ.

### Pha D — Kiểm thử trình chiếu/TV

16. Bật full screen/kiosk qua cơ chế của Grafana/thiết bị đang dùng, kiểm tra lại môi trường, thời gian và service đang hiển thị.
17. Kiểm tra người xem ở khoảng cách dự kiến có đọc được KPI, trạng thái và nhãn trục không.
18. Nếu dùng playlist, xác nhận thời lượng chuyển và việc chuyển đúng các dashboard trong danh sách.
19. Thử mode trình chiếu với time range **cố định** cho incident đã qua; với NOC live mode, thử auto-refresh và nhận diện dữ liệu cũ.
20. Nếu share screen, xác nhận không lộ secrets, không bị che bởi lớp phủ và có cách thoát kiosk để điều tra.

### Pha E — Kiểm tra tính đúng và bàn giao

21. Dùng Inspect/Query inspector để so query và resolution ở viewport khác nhau khi cần.
22. Xác nhận đổi layout không làm thay **định nghĩa metric, aggregation, unit, threshold, variable hay link**.
23. Ghi lại lỗi, nguyên nhân, sửa đổi và ảnh trước/sau theo cùng service/time range.
24. Nếu quản lý bằng Git/provisioning, cập nhật cấu hình ở nguồn được phép, import và thử lại trên môi trường đích.
25. Nhờ một người khác thực hiện **kịch bản đọc dashboard** mà không được giải thích trước: họ có xác định đúng service, sự cố và nơi drill-down không?

## 16. Bảng nghiệm thu có thể dùng lại

| Kiểm tra | Desktop/TV | Laptop | Mobile/tablet | Điều kiện PASS |
|---|---|---|---|---|
| **Thứ tự thông tin** | KPI trước chi tiết | KPI và xu hướng dễ tới | KPI xuất hiện sớm khi cuộn | Người xem tìm đúng chỉ số ưu tiên |
| **Tên và đơn vị** | Đọc được từ xa | Không bị cắt | Không bị mất khi panel hẹp | Không nhầm percent, seconds, RPS |
| **Time range / timezone** | Rõ sau kiosk | Dễ chỉnh | Dễ xác nhận | Dữ liệu cùng khoảng với câu hỏi |
| **Variables** | Scope hiển thị rõ | Có thể đổi và đọc | Dropdown dùng được hoặc có quick view | Không trộn staging/prod hay cluster |
| **Time series** | Trục/legend rõ | Tooltip/line dễ đọc | Xu hướng cốt lõi nhìn được | Query và unit đúng |
| **Table/logs** | Không quá chi tiết | Cột quan trọng thấy được | Có thể drill-down thay vì đọc full table | Không cắt thông tin cốt lõi |
| **Liên kết điều tra** | Có lối đi tới chi tiết | Click được | Chạm được | Sang đúng dashboard/Explore/Tempo |
| **No data / freshness** | Có dấu hiệu rõ | Phân biệt null/zero/error | Không hiểu nhầm là healthy | Không che thiếu telemetry |
| **Hiệu năng** | Auto-refresh chấp nhận được | Truy vấn phản hồi phù hợp | Không sinh quá nhiều panels | Đã đo chi phí và tính đúng |
| **Quyền/bảo mật** | Không lộ thông tin công khai | Quyền đúng | Link không vượt quyền | Kiosk chỉ là hiển thị |
| **Provisioning** | Bản đã triển khai đúng | Cấu hình được lưu | Sau reload vẫn ổn | Bố cục không mất khi đồng bộ |

### Mẫu biên bản kiểm thử

~~~text
Dashboard: Checkout overview
Phiên bản Grafana: [ghi giá trị đang chạy]
Data sources: Prometheus / Loki / Tempo (nếu sử dụng)
Environment / Cluster / Service: staging / stg-a / checkout
Time range: 2026-12-08 09:00–10:00, Asia/Ho_Chi_Minh (ví dụ)

Viewport / mode: Desktop 1920x1080; Laptop 1366x768;
                 Mobile 390x844; TV kiosk 1920x1080

Test 01: KPI đầu trang đọc được? PASS / FAIL
Test 02: Unit / threshold đúng? PASS / FAIL
Test 03: Không tràn / chồng / cắt nhãn? PASS / FAIL
Test 04: Variables và time range chính xác? PASS / FAIL
Test 05: Data link mở đúng môi trường? PASS / FAIL
Test 06: No data phân biệt được với zero? PASS / FAIL
Test 07: Hiệu năng chấp nhận được? PASS / FAIL
Test 08: Kiosk / TV giữ rõ ngữ cảnh? PASS / FAIL

Vấn đề phát hiện: [mô tả]
Cách khắc phục: [cấu hình cụ thể]
Người kiểm thử / lần kiểm thử: [ghi trong quy trình nội bộ]
~~~

Thời gian trong mẫu **chỉ minh họa**, không phải log sự cố thật. Khi bàn giao, dùng timezone và time range của chính hệ thống, tránh gửi ảnh có thông tin nhạy cảm hoặc mã truy cập nếu chúng không phục vụ kiểm thử.

## 17. Những lỗi bố cục hay gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| 4 Stats vừa trên desktop nhưng chồng chữ trên điện thoại | Width/height không hợp viewport hoặc font auto-size chưa đủ | Giảm nội dung, đổi thứ tự, tạo quick view |
| Legend đẩy Time series thành vùng vẽ rất nhỏ | Quá nhiều series/tên dài | Lọc service, rút gọn legend, dùng link drill-down |
| Bảng phải cuộn ngang mới thấy cột Service | Thứ tự cột/width chưa ưu tiên định danh | Organize fields, đưa Service và rủi ro lên trước |
| TV có nhiều khoảng trống vô nghĩa | Panel size không theo mức ưu tiên | Nới biểu đồ quan trọng, giảm panel trùng lặp |
| Kiosk khiến người xem không thấy đang chọn production | Phạm vi chỉ hiển thị trong control bị ẩn | Hiện phạm vi trong title/description |
| Đổi kích thước làm đường Rate mượt bất thường | `$__interval`/`$__rate_interval` thay đổi | So query/step, kiểm tra cửa sổ tính |
| Thời gian và nhãn trục bị cắt trên màn hình nhỏ | Panel quá hẹp hoặc layout không reflow như mong muốn | Cho panel rộng hơn, giảm chi tiết hoặc tách |
| Node graph không thể đọc trên điện thoại | Quá nhiều nodes/edges | Lọc topology hoặc mở trang chi tiết |
| Tooltip chỉ hoạt động bằng hover | Thiếu khả năng thao tác chạm | Thử touch, cung cấp liên kết/chi tiết thay thế |
| TV tự refresh nhưng nội dung vẫn cũ | Ingestion/data source lỗi hoặc request thất bại | Xem freshness, nguồn telemetry, query |
| Playlist chạy nhưng slide quan trọng biến mất quá nhanh | Interval chuyển quá ngắn | Kéo dài thời lượng hoặc tạo summary dashboard |
| Nhân bản panel theo All làm trang quá dài | Repeated panels nhiều, query rộng | Giới hạn phạm vi, thay thiết kế, đo tải |
| Kiosk bị hiểu nhầm thành chế độ công khai | Quyền data source chưa được kiểm soát | Cấu hình quyền ở Grafana/backend |
| Đổi layout rồi cấu hình bị mất sau reload | Dashboard được provisioning | Sửa ở nguồn quản lý, triển khai và readback |
| Link từ mobile sang Tempo sai service | URL/variable mapping hoặc time range sai | Kiểm tra tham số và dữ liệu đích |

**Trình tự chẩn đoán:** xác nhận viewport/mode → xem scope/time range → kiểm tra render và khả năng tương tác → xem query/series nếu nội dung khác → đo hiệu năng → xác nhận nguồn provisioning và quyền.

## 18. Bài thực hành: nghiệm thu Dashboard Checkout Overview

**Bối cảnh:** Đội vận hành có dashboard Grafana theo dõi checkout qua Prometheus; có thể mở Logs trên Loki và traces trên Tempo nếu nguồn đã được cấu hình. Người học phải chứng minh dashboard dùng được trên laptop, điện thoại và TV/phòng họp, chứ không chỉ có ảnh đẹp trên màn hình thiết kế.

### Phần A — Tạo mẫu có ý nghĩa

1. Tạo hoặc chọn dashboard lab `Checkout overview`; ghi phiên bản Grafana và loại layout.
2. Chuẩn bị các chỉ số requests/s, error ratio, p95 latency và freshness từ metrics có thật. Nếu thiếu một metric, ghi rõ giới hạn dữ liệu.
3. Đặt các panel quan trọng lên trước, sau đó Time series và bảng log/route liên quan.
4. Với Prometheus, giữ cùng labels service/environment và xem đơn vị sau aggregation; không thay time range vô tình khi so bố cục.
5. Tạo ít nhất một **Data link** sang dashboard chi tiết/Explore hoặc logs/traces hợp lệ theo nguồn lab.

### Phần B — Thử và ghi bằng chứng

6. Mở desktop 1920×1080. Ghi các panel bị lãng phí chỗ hoặc khó đọc.
7. Mở laptop 1366×768. Kiểm tra title, legend, axes, tooltip và cột bảng.
8. Mở viewport hẹp khoảng 390×844. Ghi thứ tự panel, số lần cuộn tới KPI chính, khả năng chạm variable/link và lỗi tràn.
9. Thử theme sáng/tối và zoom 125% nếu điều kiện cho phép.
10. Thử một service và All/multi-value; kiểm tra chiều cao legend và số series.
11. Dùng Query inspector so cùng metric/time range ở hai viewport; ghi nhận step/cửa sổ rate nếu có khác.
12. Ghi lại ít nhất **hai lỗi quan sát được hoặc hai rủi ro cần kiểm tra**, sau đó sửa layout và thử lại.

### Phần C — Trình chiếu

13. Mở dashboard ở browser full screen; nếu Grafana có kiosk mode, bật chế độ đó và so sự khác biệt.
14. Kiểm tra Environment, Service và time range còn nhận biết được ngay cả khi menu ẩn.
15. Dùng một absolute time range kể lại incident minh họa; đối chiếu với live relative range nếu cần giám sát NOC.
16. Nếu có playlist, thử ít nhất hai dashboard và kiểm tra thời gian chuyển đủ đọc thông tin cốt lõi.
17. Kiểm tra link điều tra và có thể thoát kiosk/trở lại dashboard khi người xem hỏi chi tiết.

### Phần D — Nghiệm thu

18. Điền bảng PASS/FAIL ở phần 16 cho ít nhất desktop/laptop, mobile và TV/kiosk.
19. So sánh trước/sau: bố cục, số series, loading, sự chính xác của unit/query/threshold.
20. Nếu dashboard được quản lý qua provisioning, ghi cấu hình cần thay ở nguồn quản lý và kiểm tra lại sau đồng bộ trong môi trường được phép.
21. Viết một đoạn giải thích vì sao thiết kế vẫn giúp người xem **từ phát hiện tín hiệu tới điều tra logs/traces**, không chỉ dừng ở việc nhìn KPI.

### Tiêu chí hoàn thành

| Đầu ra | PASS khi |
|---|---|
| Ma trận kiểm thử | Có ít nhất 3 nhóm viewport và chế độ trình chiếu |
| Bố cục hợp mục tiêu | KPI ưu tiên rõ, không bị giấu khi viewport hẹp |
| Dữ liệu đọc được | Tên, unit, ngưỡng, time range, scope chính xác |
| Khả năng tương tác | Variables, tooltip, table và links kiểm tra được |
| Chế độ kiosk/TV | Người xem nhận biết scope, độ mới và thoát mode |
| Query consistency | Không nhầm khác biệt step/resolution với nguồn dữ liệu đổi |
| Tính an toàn | Không lộ secrets; kiosk không được dùng thay phân quyền |
| Hiệu năng | Có phép đo/quan sát độ trễ và cardinality theo điều kiện thực |
| Bảo trì | Bố cục giữ đúng sau reload/provisioning |
| Bằng chứng cải thiện | Có lỗi, sửa cụ thể, kết quả kiểm tra lại |

### Câu hỏi tự đánh giá

1. Vì sao một dashboard đẹp trên màn hình 27 inch vẫn có thể không dùng được trên laptop?
2. `gridPos.w=12` trong classic grid có nghĩa gì? Vì sao không phải 12 pixel?
3. Vì sao không thể mặc định mọi dashboard Grafana đều tự responsive thành một cột đúng thứ tự?
4. Sự khác biệt giữa browser full screen, Grafana kiosk mode và panel full screen là gì?
5. Một TV hiển thị `0.024` ở panel Error ratio nhưng không có unit. Rủi ro diễn giải là gì?
6. Khi người xem không có chuột, những tương tác nào dựa trên hover cần kiểm thử?
7. Nếu thu hẹp panel làm đường `rate()` trông mượt hơn, nên kiểm tra những thông số nào?
8. Tại sao ẩn panel trong row/tab không đủ bằng chứng rằng backend sẽ không chạy query?
9. Chọn All Service có thể tác động tới bố cục và hiệu năng theo hai cách nào?
10. Khi kiosk ẩn các dropdown, làm sao người xem biết đang xem staging hay production?
11. Vì sao một dashboard trình chiếu incident đã qua thường nên dùng absolute time range?
12. Một Data link mở Tempo trên mobile có tự bảo đảm trace tồn tại và người xem có quyền không?
13. Vì sao bảng logs đầy đủ thường không phù hợp để chiếu TV ở khoảng cách xa?
14. Khi chỉnh layout của dashboard provisioning, cần làm gì để sửa đổi không bị mất?
15. Bằng chứng nào chứng minh dashboard đã được nghiệm thu chứ không chỉ chụp ảnh ở một kích thước?

## 19. Checklist áp dụng khi bàn giao dashboard

1. **Xác định thiết bị và người dùng:** NOC/TV, kỹ sư/laptop, trực ca/mobile hay cuộc họp.
2. **Ưu tiên câu hỏi vận hành:** KPI trước, xu hướng tiếp theo, bằng chứng và links sau.
3. **Hiểu layout thực tế:** classic grid, rows/tabs/auto-grid theo phiên bản; không đoán khả năng reflow.
4. **Thử nhiều viewport:** desktop, laptop, màn hình hẹp, tăng zoom và nơi trình chiếu thực tế.
5. **Đọc được ngữ nghĩa:** tên, đơn vị, ngưỡng, time range, environment và trạng thái dữ liệu.
6. **Có tương tác trên thiết bị phù hợp:** variables, tooltip, bảng, touch và links.
7. **Không lẫn No data với 0:** thiếu telemetry phải hiện đúng trạng thái, kể cả khi panel nhỏ.
8. **Giữ ngữ cảnh xuyên tín hiệu:** Prometheus metrics, Loki logs và Tempo traces có scope/time range phù hợp.
9. **Kiểm tra query resolution:** resize có thể làm đổi step và `$__rate_interval`; cần biết điều này khi so biểu đồ.
10. **Đo tải thực:** repeated panels, All/multi-value, refresh và hidden panels có thể làm chi phí tăng.
11. **Kiểm thử full screen, kiosk và playlist:** tập trung vào nội dung, không coi mode là phân quyền.
12. **Không tiết lộ dữ liệu nhạy cảm trên TV:** bảo vệ truy cập và thông tin được chia sẻ.
13. **Giữ bản cấu hình chuẩn:** nếu có provisioning/Git, cập nhật nguồn quản lý và kiểm tra sau triển khai.
14. **Ghi bằng chứng PASS/FAIL:** có trước/sau, sửa đổi cụ thể, phép thử lại và những giới hạn đã xác nhận.

**Ghi nhớ:** Bố cục linh hoạt là **khả năng dashboard giữ được tính đúng, khả năng đọc và khả năng điều tra trong nhiều hoàn cảnh**, không chỉ là việc panel tự co giãn. Hãy nghiệm thu trên những kích thước màn hình và chế độ trình chiếu thật mà đội vận hành sử dụng; khi một thiết bị quá hẹp cho tất cả chi tiết, ưu tiên summary rõ ràng và liên kết sang dashboard điều tra thay vì ép mọi thứ vào cùng một khung.

### Tài liệu tham khảo chính thức

- [Grafana — Dashboards: Build dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/).
- [Grafana — Dashboard layouts](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/dashboard-layouts/).
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Playlists](https://grafana.com/docs/grafana/latest/dashboards/create-manage-playlists/).
