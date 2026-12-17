# Thiết kế điều khiển bộ lọc và kiểm tra phạm vi tác động giữa các biểu đồ

Một dashboard bán hàng có KPI doanh thu, biểu đồ doanh thu theo tháng, biểu đồ theo khu vực và bảng chi tiết giao dịch. Người xem muốn chọn khu vực HCM để mọi biểu đồ liên quan cùng thay đổi. Tuy nhiên, ở phần phân tích kênh bán, họ chỉ muốn lọc biểu đồ cơ cấu Online/Store và bảng giao dịch của nhóm đó mà không làm thay đổi KPI tổng quan. Nếu đặt control mà không hiểu phạm vi tác động, một lựa chọn có thể lọc quá nhiều biểu đồ, hoặc một số biểu đồ không thay đổi vì dùng nguồn dữ liệu khác.

Trong chương **Data Studio (Looker Studio)** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn thiết kế filter controls và kiểm tra chúng tác động tới các thành phần trong báo cáo như thế nào. Người học sẽ phân biệt control tương tác với filter property cố định, chọn đúng loại control cho dimension hoặc khoảng ngày, hiểu phạm vi mặc định theo trang, giới hạn phạm vi bằng cách nhóm control với biểu đồ, xử lý nhiều data source dựa trên Field ID và bật cross-filtering để người xem lọc trực tiếp bằng cách chọn điểm dữ liệu trên biểu đồ. Bài học cũng hướng dẫn kiểm tra bộ lọc đang hoạt động, đặt lại trạng thái và đối chiếu số liệu trước/sau khi lọc.

> **Nguyên tắc:** Trước khi thêm một control, hãy xác định ba điều: trường nào điều khiển dữ liệu, biểu đồ nào phải chịu tác động và biểu đồ nào phải giữ nguyên. Sau đó kiểm thử bằng một giá trị có kết quả đã tính trước.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt filter control, filter property và parameter control.
2. Chọn dropdown, list, input box, advanced filter, slider, checkbox hoặc date range control phù hợp.
3. Thiết lập control và xác định trường dữ liệu mà control sử dụng.
4. Giải thích phạm vi mặc định của control trên cùng một trang.
5. Giới hạn phạm vi control bằng cách nhóm control với các biểu đồ liên quan.
6. Kiểm tra khả năng lọc giữa nhiều data source thông qua Field ID.
7. Cấu hình Date Range Dimension cho từng biểu đồ.
8. Bật và sử dụng chart cross-filtering.
9. Phân biệt cross-filtering với drill-down và filter property cố định.
10. Kiểm thử tác động, reset filter và đối chiếu số liệu trước khi bàn giao báo cáo.

## 2. Tình huống và dữ liệu mẫu

Một cửa hàng có năm giao dịch trong hai tháng. Mỗi dòng là một đơn hàng:

| Order ID | Order Date | Region | Channel | Net Sales (VND) |
|---|---|---|---|---:|
| O001 | 05/01/2025 | HCM | Online | 100.000 |
| O002 | 18/01/2025 | HCM | Store | 50.000 |
| O003 | 04/02/2025 | Hanoi | Online | 80.000 |
| O004 | 12/02/2025 | Danang | Store | 70.000 |
| O005 | 20/02/2025 | HCM | Online | 40.000 |

Tổng doanh thu toàn bộ dữ liệu:

\[
100.000 + 50.000 + 80.000 + 70.000 + 40.000
= 340.000\ \text{VND}
\]

Các tổng đối chiếu:

| Chiều phân tích | Giá trị | Doanh thu |
|---|---|---:|
| Region | HCM | 190.000 |
| Region | Hanoi | 80.000 |
| Region | Danang | 70.000 |
| Channel | Online | 220.000 |
| Channel | Store | 120.000 |
| Tháng | 01/2025 | 150.000 |
| Tháng | 02/2025 | 190.000 |

Dashboard dự kiến có:

- KPI tổng doanh thu.
- Biểu đồ doanh thu theo tháng.
- Biểu đồ doanh thu theo khu vực.
- Biểu đồ cơ cấu kênh bán.
- Bảng chi tiết đơn hàng.
- Control Khu vực và Khoảng ngày dùng chung cho phần tổng quan.
- Control Kênh bán chỉ tác động tới biểu đồ cơ cấu kênh và bảng chi tiết trong một nhóm riêng.

Các số liệu này là baseline để kiểm tra dashboard sau khi thêm control.

## 3. Phân biệt các loại bộ lọc và control

### 3.1. Filter control

Filter control là thành phần tương tác để người xem chọn giá trị và lọc dữ liệu hiển thị. Người xem có thể thay đổi lựa chọn trong lúc sử dụng báo cáo mà không cần sửa cấu hình chart.

Ví dụ:

- Dropdown Region để chọn HCM, Hanoi hoặc Danang.
- List Channel để chọn Online hoặc Store.
- Date range control để chọn tháng hoặc khoảng ngày.
- Slider để chọn ngưỡng số lượng hoặc doanh thu khi trường dữ liệu phù hợp.

### 3.2. Filter property

Filter property là điều kiện lọc do người biên tập cấu hình sẵn trên chart, control, group, page hoặc report. Người xem không sửa trực tiếp định nghĩa filter đã lưu, dù có thể có quick filter tạm thời nếu báo cáo bật tính năng tương ứng.

Ví dụ:

- Chart doanh thu chỉ hiển thị đơn Completed.
- Page tổng quan loại bỏ giao dịch test.
- Report chỉ lấy dữ liệu từ năm 2024 trở đi.

Filter property dùng để định nghĩa phạm vi báo cáo; filter control dùng để cho người xem thay đổi lựa chọn trong phạm vi đã thiết kế.

### 3.3. Parameter control

Parameter control nhận giá trị đầu vào cho một parameter. Giá trị đó có thể được dùng trong calculated field hoặc truyền vào truy vấn của một số connector hỗ trợ, ví dụ BigQuery và community connector.

Ví dụ:

- Người xem nhập mục tiêu doanh thu 500 triệu.
- Calculated field so sánh doanh thu thực tế với mục tiêu nhập.
- Người xem chọn kịch bản tăng trưởng 5%, 10% hoặc 15%.

Parameter control không tự động giống filter dimension. Nó chỉ lọc dữ liệu nếu biểu thức hoặc truy vấn sử dụng parameter để tạo điều kiện lọc.

## 4. Chọn loại control phù hợp

| Loại control | Dùng khi | Ví dụ |
|---|---|---|
| Drop-down list | Danh sách giá trị vừa hoặc dài, cần tiết kiệm diện tích | Region, Product Category |
| Fixed-size list | Muốn các lựa chọn hiển thị trực tiếp | Channel: Online/Store |
| Input box | Người xem nhập giá trị hoặc chuỗi cần tìm | Mã khách hàng, tên chiến dịch |
| Advanced filter | Cần điều kiện so sánh hoặc biểu thức | Doanh thu lớn hơn một ngưỡng |
| Slider | Lọc khoảng giá trị số | Quantity, Net Sales |
| Checkbox | Trường Boolean hoặc parameter Boolean | Chỉ đơn ưu tiên |
| Date range control | Chọn khoảng thời gian báo cáo | Tháng này, quý trước, khoảng tùy chọn |
| Data control | Cho phép người xem đổi dataset trong loại nguồn hỗ trợ | Chọn tài khoản/dataset |
| Dimension control | Cho phép đổi dimension được hiển thị trong chart | Xem doanh thu theo Region hoặc Channel |
| Preset filter/button | Chọn nhanh một trạng thái đã định nghĩa | Doanh thu hôm nay, đơn hoàn tất |

Chọn control theo cách người xem ra quyết định. Nếu có ba khu vực, fixed-size list có thể dễ nhìn. Nếu có hàng trăm sản phẩm, dropdown hoặc input box thường phù hợp hơn.

## 5. Tạo filter control cho báo cáo

### 5.1. Tạo dropdown Region

1. Mở báo cáo ở chế độ Edit.
2. Chọn Add a control trên thanh công cụ.
3. Chọn Drop-down list.
4. Đặt control tại vùng đầu trang gần tiêu đề và các KPI.
5. Trong phần thiết lập dữ liệu, chọn data source chứa giao dịch.
6. Chọn dimension Region làm Control field.
7. Đặt nhãn dễ hiểu, ví dụ **Khu vực**.
8. Kiểm tra danh sách giá trị HCM, Hanoi và Danang.
9. Chọn giá trị mặc định hoặc trạng thái ban đầu phù hợp với nhu cầu.
10. Chuyển sang View và thử từng giá trị.

Control lọc theo Field ID của dimension trong data source, không dựa riêng vào tên hiển thị trên màn hình. Nếu đổi tên nhãn từ Region thành Khu vực, điều đó không làm thay đổi Field ID.

Control được áp dụng ở cấp data source. Trường dùng để lọc không nhất thiết phải được hiển thị thành một cột trong chart, nhưng phải có trong Data panel của chart. Field bị ẩn ở data source không được control dùng để lọc.

### 5.2. Tạo control Channel

1. Thêm Drop-down list hoặc Fixed-size list.
2. Chọn dimension Channel.
3. Đặt nhãn **Kênh bán**.
4. Kiểm tra hai giá trị Online và Store.
5. Thử từng lựa chọn và đối chiếu doanh thu với baseline.

### 5.3. Tạo Date range control

1. Chọn Add a control → Date range control.
2. Đặt control ở đầu trang.
3. Trong phần thuộc tính, chọn Default date range hoặc để Auto date range.
4. Kiểm tra từng chart có Date Range Dimension phù hợp.
5. Chuyển sang View và thử một khoảng ngày tùy chọn.

Date range control chỉ tác động tới chart có nguồn dữ liệu chứa trường ngày. Nếu chart có nhiều trường ngày, ví dụ Order Date và Ship Date, cần chọn rõ Date Range Dimension trong Setup của chart.

Nếu muốn một chart giữ khoảng ngày riêng, có thể đặt Date range property riêng cho chart để ghi đè lựa chọn từ control. Một cách khác là group Date range control với chart cần nhận tác động; các chart ngoài group không bị control đó điều khiển.

### 5.4. Phân biệt date control với filter ngày cố định

- Date range control cho người xem chọn khoảng ngày.
- Filter property có thể giới hạn dữ liệu vào một khoảng cố định hoặc điều kiện nghiệp vụ.
- Date Range Dimension xác định trường ngày mà từng chart dùng để phản hồi control.

Ví dụ cùng một control tháng 1:

- Biểu đồ doanh thu dùng Order Date.
- Biểu đồ giao hàng dùng Ship Date.

Hai chart có thể cùng phản hồi khoảng ngày được chọn nhưng mỗi chart lọc theo trường ngày riêng đã cấu hình.

## 6. Phạm vi tác động mặc định của control

Theo mặc định, control cố gắng tác động tới nhiều chart nhất có thể trên cùng trang.

### 6.1. Control tác động tới chart dùng chung nguồn

Nếu báo cáo chỉ có một data source, filter control thường áp dụng cho các chart dùng nguồn đó mà không cần cấu hình bổ sung.

Ví dụ control Region có thể lọc:

- KPI doanh thu.
- Biểu đồ doanh thu theo tháng.
- Biểu đồ doanh thu theo Channel.
- Bảng chi tiết đơn hàng.

Control không nhất thiết phải lọc riêng một chart chỉ vì dimension Region không xuất hiện trong phần hiển thị của chart; trường lọc phải có trong data source của chart.

### 6.2. Control cũng có thể tác động tới control khác

Ví dụ:

- Chọn Region = HCM.
- Dropdown Channel chỉ còn các kênh có giao dịch tại HCM.

Đây là hành vi lọc liên kết (cascading controls). Khi thiết kế, cần kiểm tra danh sách lựa chọn của control phụ có thay đổi theo control chính đúng như mong muốn không.

### 6.3. Người xem không làm thay đổi lựa chọn của người khác

Lựa chọn control là trạng thái tương tác của người xem trong phiên xem báo cáo. Việc một người chọn HCM không tự động đổi lựa chọn của người xem khác. Khi chia sẻ báo cáo kèm cấu hình filter, kiểm tra cơ chế chia sẻ link và trạng thái được lưu theo thiết lập báo cáo.

## 7. Giới hạn control chỉ tác động tới một nhóm chart

Nếu một control chỉ nên ảnh hưởng tới một số biểu đồ, hãy nhóm control với đúng các biểu đồ đó.

### 7.1. Ví dụ nhóm Channel

Dashboard có hai khu vực:

**Nhóm Tổng quan**

- KPI Tổng doanh thu.
- Biểu đồ doanh thu theo tháng.
- Biểu đồ doanh thu theo Region.
- Control Region.
- Date range control.

**Nhóm Phân tích kênh**

- Control Channel.
- Biểu đồ cơ cấu Online/Store.
- Bảng chi tiết đơn hàng theo Channel.

Khi Channel được đặt trong cùng group với biểu đồ cơ cấu kênh và bảng chi tiết, control chỉ tác động tới các thành phần trong group đó. KPI và biểu đồ tổng quan nằm ngoài group không bị lọc theo Channel.

### 7.2. Thao tác Group

1. Chuyển báo cáo sang Edit.
2. Giữ Ctrl (Windows) hoặc Command (Mac) và chọn control cùng các chart cần chịu tác động.
3. Chọn Arrange → Group, hoặc nhấp chuột phải và chọn Group.
4. Kiểm tra các thành phần nằm trong cùng group.
5. Chuyển sang View.
6. Chọn Channel = Online.
7. Xác nhận biểu đồ cơ cấu kênh và bảng chi tiết thay đổi, còn KPI tổng quan không đổi.

### 7.3. Nhóm không thay thế kiểm tra data source

Group giới hạn phạm vi control theo thành phần. Nó không làm cho các chart dùng data source không tương thích tự động hiểu cùng một trường. Vẫn phải kiểm tra Field ID và Date Range Dimension của từng chart.

## 8. Bộ lọc và nhiều data source: Field ID

Control lọc theo Field ID nội bộ của data source, không chỉ theo display name.

### 8.1. Cùng tên hiển thị nhưng khác Field ID

Giả sử báo cáo có:

| Data source | Display name | Field ID |
|---|---|---|
| Google Sheets | Region | region |
| BigQuery | Region | sales_region |

Hai trường cùng hiển thị là Region nhưng Field ID khác nhau. Control từ nguồn Google Sheets có thể không lọc chart BigQuery.

### 8.2. Khi nào control lọc được qua nhiều nguồn?

- Một data source: control có thể lọc các chart dùng nguồn đó.
- Nhiều nguồn từ connector schema cố định: Field ID có thể trùng tự động.
- Nhiều nguồn schema linh hoạt hoặc khác loại connector: cần kiểm tra Field ID; có thể phải thống nhất ID ở cấp report.

### 8.3. Thống nhất Field ID

Với các data source linh hoạt như Google Sheets và BigQuery:

1. Mở Resource → Manage field names and IDs.
2. Chọn Add field override.
3. Chọn field cần chuẩn hóa.
4. Đặt New ID giống nhau cho các field cùng ý nghĩa.
5. Bảo đảm các field dùng chung ID có cùng kiểu dữ liệu.
6. Kiểm tra các chart đang dùng field sau khi đổi ID.
7. Chạy lại kiểm thử control trên tất cả chart.

Thay đổi Field ID có thể làm hỏng chart đang dùng field đó; cần mở lại chart lỗi và chọn lại field. Không đổi ID hàng loạt trên báo cáo production mà chưa kiểm tra bản sao hoặc có phương án khôi phục.

### 8.4. Khác data source không có nghĩa cùng định nghĩa

Hai field cùng tên Region chỉ nên dùng chung Field ID nếu chúng có cùng ý nghĩa, cùng miền giá trị và cùng cách chuẩn hóa. Không ép chung ID nếu một nguồn là khu vực bán hàng, nguồn kia là vùng giao hàng hoặc vùng quảng cáo.

## 9. Filter property và thứ tự kế thừa

Ngoài control tương tác, Data Studio cho phép gắn filter property vào nhiều cấp thành phần.

Thứ tự kế thừa:

1. Report level.
2. Page level.
3. Group level.
4. Chart/control level.

Filter ở cấp cao hơn có thể áp dụng cho thành phần con nếu field dùng trong filter tồn tại trong data source của thành phần con. Nếu field không có, thành phần đó không kế thừa filter. Có thể tắt kế thừa trong phần Filter của Setup panel khi có lý do rõ ràng.

### 9.1. Include và Exclude

- Include chỉ giữ các bản ghi thỏa điều kiện.
- Exclude loại các bản ghi thỏa điều kiện.
- Nhiều điều kiện có thể kết hợp AND hoặc OR theo cấu hình.
- Nhiều filter property trên cùng một thành phần được kết hợp theo AND.

Ví dụ:

- Report-level filter: chỉ lấy đơn Completed.
- Page-level filter: chỉ lấy năm 2025.
- Group-level filter: chỉ lấy Channel Online.
- Chart-level filter: chỉ lấy Region HCM.

Khi tất cả cùng áp dụng, chart chỉ hiển thị các bản ghi thỏa tất cả điều kiện có hiệu lực.

### 9.2. Phân biệt filter inheritance với phạm vi control

Filter property có thứ tự kế thừa report → page → group → chart/control. Filter control có hành vi tương tác riêng: mặc định tác động tới các chart tương thích trên trang và có thể giới hạn bằng group. Không nên dùng sơ đồ kế thừa của filter property để suy luận rằng mọi control đều được lưu như một filter cố định.

### 9.3. Report-level filter và data source

Report-level filter property chỉ áp dụng cho các thành phần dùng default data source. Nếu report có chart dùng data source khác, có thể cần filter ở cấp chart hoặc cấu hình riêng cho nguồn đó.

## 10. Bật cross-filtering từ biểu đồ

Cross-filtering cho phép người xem chọn điểm dữ liệu trong một chart và dùng lựa chọn đó làm filter cho các chart khác.

### 10.1. Ví dụ

Biểu đồ doanh thu theo Region có ba cột:

- HCM: 190.000 VND.
- Hanoi: 80.000 VND.
- Danang: 70.000 VND.

Khi bật cross-filtering, người xem nhấp cột HCM. Các chart tương thích sẽ lọc theo Region = HCM, tương tự như chọn HCM trong dropdown Region.

### 10.2. Bật cross-filtering

1. Chuyển báo cáo sang Edit.
2. Chọn chart muốn dùng như filter.
3. Trong Data properties panel, cuộn xuống Chart interactions.
4. Bật Cross-filtering.
5. Lặp lại cho từng chart cần có khả năng phát filter.
6. Chuyển sang View và thử chọn một hoặc nhiều giá trị dimension.

Cross-filtering được bật mặc định với phần lớn loại connector, nhưng một số connector liên quan quảng cáo có thể tắt để cải thiện hiệu năng. Hãy kiểm tra trực tiếp chart thay vì giả định trạng thái mặc định.

### 10.3. Cách tương tác

- Nhấp một hoặc nhiều giá trị dimension trong chart.
- Trên time series, line chart hoặc area chart, kéo chọn một vùng thời gian.
- Lựa chọn được hiển thị trong filter bar cùng các filter tương tác khác.
- Cross-filtering có thể được giới hạn theo group giống filter control.

### 10.4. Đặt lại cross-filter

Người xem có thể:

- Nhấp chuột phải chart và chọn Reset Action.
- Bỏ chọn dimension đã chọn.
- Nhấp vào vùng viền của chart đang phát filter.
- Xóa hoặc reset filter bar.

### 10.5. Giới hạn

- Scorecard và bullet chart không hỗ trợ khởi tạo cross-filter.
- Không thể cross-filter theo nhóm Others.
- Cross-filtering chịu cùng giới hạn lọc giữa nhiều data source như các control khác.

Nếu một chart không lọc được chart khác, kiểm tra loại biểu đồ, trạng thái Cross-filtering, group scope và Field ID trước khi kết luận connector bị lỗi.

## 11. Kiểm tra phạm vi tác động giữa các biểu đồ

Kiểm thử có hệ thống giúp phát hiện control lọc thiếu, lọc quá rộng hoặc không tương thích.

### 11.1. Lập bảng phạm vi mong đợi

Với dashboard mẫu:

| Thành phần | Region control | Date range | Channel control | Cross-filter Region chart |
|---|---|---|---|---|
| KPI tổng doanh thu | Có | Có | Không | Có |
| Doanh thu theo tháng | Có | Có | Không | Có |
| Doanh thu theo Region | Có | Có | Không | Là chart phát filter |
| Cơ cấu Channel | Có | Có | Có | Có |
| Bảng chi tiết trong group Channel | Có | Có | Có | Có |

Bảng này là hợp đồng tương tác của dashboard. Nếu thiết kế yêu cầu Channel chỉ lọc hai chart trong group, cột Channel control phải là Không đối với các thành phần ngoài group.

### 11.2. Kiểm thử từng control

1. Ghi nhận số liệu khi chưa chọn filter.
2. Chọn Region = HCM.
3. Đối chiếu KPI 190.000 VND và ba đơn.
4. Xác nhận các chart ngoài phạm vi dự kiến không thay đổi.
5. Chọn Date range chỉ gồm tháng 1/2025.
6. Đối chiếu doanh thu 150.000 VND.
7. Trong group Channel, chọn Online.
8. Đối chiếu doanh thu Online trong toàn kỳ là 220.000 VND nếu không có filter Region/Date khác.
9. Reset các filter trước khi bắt đầu ca kế tiếp.

### 11.3. Kiểm thử tổ hợp

Chọn Region = HCM, Date range = tháng 2/2025 và Channel = Online trong group Channel:

- KPI tổng quan theo Region và Date: 40.000 VND vì chỉ có O005 trong HCM tháng 2.
- Biểu đồ cơ cấu Channel trong group: 40.000 VND Online trong phạm vi HCM tháng 2.
- Nếu Channel control chỉ nằm trong group, chart tổng quan bên ngoài group không bị lọc thêm bởi Channel.

Kiểm tra riêng trạng thái từng filter để tránh nhầm một lựa chọn còn sót từ ca trước.

### 11.4. Dùng Applied filters panel

Trong View mode, mở Applied filters panel để xem các filter đang ảnh hưởng trang hoặc thành phần. Có thể chọn trang hoặc component cụ thể trong danh sách. Với filter có biểu tượng crosshair, chọn biểu tượng đó để làm nổi bật các thành phần chịu tác động.

Đây là cách hữu ích để xác minh control hoặc filter property đang tác động tới chart nào thay vì chỉ suy đoán từ bố cục.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Control đặt ngoài group và không giới hạn phạm vi | Nhiều chart trên trang bị lọc ngoài ý muốn | Group control với đúng chart |
| Chỉ đổi display name mà Field ID khác | Chart từ data source khác không nhận filter | Kiểm tra và thống nhất Field ID khi cùng ý nghĩa |
| Dùng chung Field ID cho hai khái niệm khác nhau | Bộ lọc có thể tác động sai dữ liệu | Chỉ thống nhất ID khi cùng định nghĩa và kiểu dữ liệu |
| Chart không có trường lọc trong data source | Control không tác động tới chart đó | Kiểm tra data source và field khả dụng |
| Date Range Dimension không đúng | Một số chart phản hồi theo ngày khác | Chọn đúng trường ngày trong Setup của từng chart |
| Nhầm filter property với control | Người xem không thể thay đổi filter đã lưu | Dùng control cho tương tác, filter property cho điều kiện cố định |
| Nhầm parameter với filter dimension | Giá trị nhập không lọc dữ liệu như mong đợi | Kiểm tra calculated field hoặc truy vấn có dùng parameter |
| Cross-filtering chưa bật | Nhấp chart không lọc chart khác | Bật Cross-filtering trong Chart interactions |
| Dùng scorecard làm chart phát cross-filter | Không thể khởi tạo filter bằng scorecard | Dùng chart được hỗ trợ như bar, line, table hoặc pie |
| Filter phụ bị thu hẹp ngoài dự kiến | Control khác đang lọc control đó | Kiểm tra cascading controls và Applied filters |
| Bộ lọc còn sót từ lần thử trước | Số liệu kiểm tra sai | Reset control, cross-filter và filter bar |
| Filter bị vô hiệu sau khi đổi field type | Chart/control báo lỗi hoặc filter không còn hiệu lực | Kiểm tra lại dimension/metric và cấu hình filter |
| Bộ lọc văn bản phân biệt chữ hoa/thường ở connector này nhưng không phân biệt ở connector khác | Một số giá trị không khớp như người xem dự đoán | Thử trên connector thực tế và ghi rõ quy tắc chuẩn hóa giá trị |
| Dùng control như cơ chế bảo mật | Người xem vẫn có thể truy cập dữ liệu qua nguồn/đường khác | Quản lý quyền truy cập và credentials ở data source |

## 13. Bài thực hành có đáp án

Một dashboard dùng dữ liệu ở phần 2 và có các thành phần:

- KPI Tổng doanh thu.
- Biểu đồ doanh thu theo Region.
- Biểu đồ doanh thu theo tháng.
- Biểu đồ cơ cấu Channel.
- Bảng chi tiết Order ID.
- Dropdown Region.
- Date range control.
- Dropdown Channel được nhóm cùng biểu đồ cơ cấu Channel và bảng chi tiết.

### Yêu cầu

1. Khi chưa chọn control nào, tổng doanh thu là bao nhiêu?
2. Khi chọn Region = HCM, KPI tổng doanh thu là bao nhiêu?
3. Khi chọn Date range chỉ gồm tháng 1/2025, tổng doanh thu là bao nhiêu?
4. Khi chọn Channel = Online trên group riêng, những thành phần nào phải thay đổi?
5. Khi chọn đồng thời Region = HCM và tháng 2/2025, doanh thu là bao nhiêu?
6. Nếu biểu đồ từ BigQuery không phản hồi control Region từ Google Sheets dù cả hai đều hiển thị tên Region, cần kiểm tra gì?
7. Nếu nhấp cột HCM mà chart khác không lọc, hãy nêu bốn điểm cần kiểm tra.
8. Vì sao control Region không phải là cơ chế bảo mật dữ liệu?

### Đáp án tự đối chiếu

**1. Tổng doanh thu:** 340.000 VND.

**2. Region = HCM:** O001, O002 và O005; doanh thu = 100.000 + 50.000 + 40.000 = **190.000 VND**.

**3. Tháng 1/2025:** O001 và O002; doanh thu = 100.000 + 50.000 = **150.000 VND**.

**4. Channel = Online:** Biểu đồ cơ cấu Channel và bảng chi tiết trong group thay đổi. KPI tổng quan và biểu đồ tổng quan ngoài group giữ nguyên theo Region/Date filter đang có.

**5. HCM và tháng 2/2025:** Chỉ O005 thỏa điều kiện; doanh thu = **40.000 VND**.

**6. Khác data source:** Kiểm tra Field ID, không chỉ display name. Nếu cùng ý nghĩa và kiểu dữ liệu, có thể thống nhất ID bằng Resource → Manage field names and IDs.

**7. Cross-filtering:** Kiểm tra Cross-filtering đã bật trên chart phát filter; chart có loại hỗ trợ; hai chart có data source/Field ID tương thích; group scope có bao gồm chart nhận filter.

**8. Không phải bảo mật:** Control chỉ thay đổi dữ liệu hiển thị theo tương tác của người xem. Quyền truy cập thật phải được bảo vệ ở data source, credentials và hệ thống nguồn.

## 14. Checklist trước khi bàn giao dashboard

- [ ] Mỗi control có mục đích và trường điều khiển rõ ràng.
- [ ] Loại control phù hợp với số lượng và kiểu giá trị.
- [ ] Control được đặt ở vị trí dễ hiểu và có nhãn rõ.
- [ ] Đã xác định chart nào phải chịu tác động và chart nào phải giữ nguyên.
- [ ] Control dùng chung data source hoặc Field ID tương thích.
- [ ] Các field có cùng Field ID thật sự cùng ý nghĩa và cùng kiểu dữ liệu.
- [ ] Date Range Dimension được cấu hình đúng cho từng chart.
- [ ] Control cần giới hạn phạm vi đã được group với đúng chart.
- [ ] Filter property được phân biệt với filter control.
- [ ] Đã kiểm tra filter inheritance report/page/group/chart.
- [ ] Cross-filtering được bật cho đúng chart phát filter.
- [ ] Đã kiểm tra giới hạn của scorecard, bullet chart và Others.
- [ ] Đã kiểm thử filter đơn và tổ hợp filter.
- [ ] Đã đối chiếu số liệu trước/sau với baseline.
- [ ] Đã thử Applied filters panel để xem phạm vi thực tế.
- [ ] Đã kiểm tra reset control, cross-filter và filter bar.
- [ ] Không dùng filter control thay cho bảo mật dữ liệu.

## 15. Tài liệu tham khảo

- [Google Data Studio — About controls](https://docs.cloud.google.com/data-studio/about-controls)
- [Google Data Studio — Apply controls to specific charts](https://docs.cloud.google.com/data-studio/apply-controls-to-specific-charts)
- [Google Data Studio — Date range control](https://docs.cloud.google.com/data-studio/date-range-control)
- [Google Data Studio — Filter across data sources](https://docs.cloud.google.com/data-studio/use-controls-across-data-sources)
- [Google Data Studio — Chart cross-filtering](https://docs.cloud.google.com/data-studio/chart-cross-filtering)
- [Google Data Studio — About filter properties](https://docs.cloud.google.com/data-studio/about-filter-properties)

**Kết luận:** Control giúp người xem tương tác với dữ liệu; group xác định phạm vi chart chịu tác động; Field ID quyết định control có thể lọc qua nhiều data source hay không; cross-filtering biến biểu đồ thành một bộ lọc trực quan. Hãy thiết kế phạm vi mong đợi trước, kiểm thử bằng số liệu đã biết, xem Applied filters panel và xác nhận các chart ngoài phạm vi vẫn giữ nguyên trước khi bàn giao dashboard.
