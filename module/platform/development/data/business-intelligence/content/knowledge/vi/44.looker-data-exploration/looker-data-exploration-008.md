# Lưu truy vấn thành Look và tạo dashboard có bộ lọc liên kết

Trong Looker, người phân tích thường bắt đầu bằng một truy vấn trong Explore: chọn dimension, measure, filter, cách sắp xếp và kiểu biểu đồ. Khi truy vấn đã được kiểm tra, có thể lưu thành **Look** để tái sử dụng. Look lưu lại truy vấn và cách trình bày của nó; người dùng có thể mở lại, chỉnh sửa hoặc đưa nội dung vào dashboard.

Dashboard có thể chứa nhiều tile từ các Explore khác nhau. Một dashboard filter có thể tác động đến một hoặc nhiều tile nếu được ánh xạ đúng trường. Ngoài ra, Looker còn hỗ trợ **linked filters**: khi người dùng chọn một giá trị ở filter cha, danh sách lựa chọn của filter con được thu hẹp theo giá trị cha. Hai cơ chế này liên quan nhưng giải quyết hai việc khác nhau.

Bài này hướng dẫn quy trình từ Explore đến Look, đưa Look vào dashboard, chọn giữa query tile và Look-linked tile, tạo dashboard filter, ánh xạ filter tới từng tile và liên kết các filter theo quan hệ cha–con. Ví dụ xuyên suốt là dashboard bán hàng với các filter Năm, Khu vực, Thành phố, Nhóm sản phẩm và Sản phẩm.

Trong module **BUSINESS_INTELLIGENCE**, quy trình này giúp nhóm phân tích biến truy vấn đã kiểm chứng thành nội dung có thể tái sử dụng, đồng thời giúp người xem tự thu hẹp phạm vi báo cáo mà vẫn giữ các chỉ số nhất quán.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây dựng và chạy truy vấn bán hàng trong Explore.
2. Lưu truy vấn thành Look với tiêu đề, mô tả và thư mục phù hợp.
3. Hiểu Look lưu những thành phần nào của truy vấn.
4. Phân biệt query tile và Look-linked tile.
5. Đưa Look vào dashboard có sẵn hoặc tạo dashboard mới.
6. Chọn các filter của Look/Explore khi tạo dashboard.
7. Tạo dashboard filter và chọn loại control phù hợp.
8. Áp dụng filter tới đúng tile bằng Tiles To Update.
9. Ánh xạ một filter sang trường tương ứng trong tile dùng Explore khác.
10. Tạo linked filters theo quan hệ cha–con.
11. Phân biệt dashboard filter, linked filter và cross-filter.
12. Kiểm tra filter, quyền truy cập, số liệu và hiệu năng trước khi chia sẻ dashboard.

## 1. Hiểu ba đối tượng: Explore, Look và Dashboard

### 1.1. Explore là nơi tạo truy vấn

Explore là giao diện truy vấn dựa trên model và Explore đã được định nghĩa trong LookML. Người dùng chọn các trường có sẵn thay vì tự viết toàn bộ SQL.

Một truy vấn Explore thường gồm:

- **Dimensions:** trường dùng để phân nhóm hoặc mô tả dữ liệu, ví dụ Order Date, Region, City và Category.
- **Measures:** chỉ số tổng hợp, ví dụ Total Sales, Order Count và Units Sold.
- **Filters:** điều kiện giới hạn dữ liệu, ví dụ Order Date trong năm 2026 hoặc Region bằng Miền Nam.
- **Sort:** thứ tự sắp xếp kết quả.
- **Visualization:** cách biểu diễn như table, bar chart, line chart hoặc single value.

Explore phù hợp để thử nghiệm câu hỏi phân tích, kiểm tra số liệu và điều chỉnh truy vấn trước khi lưu.

### 1.2. Look là truy vấn đã lưu

Look là nội dung được lưu từ một truy vấn Explore. Look giữ lại những thành phần quan trọng của truy vấn như:

- Các dimension và measure đã chọn.
- Các filter trong truy vấn.
- Thứ tự sắp xếp được lưu cùng truy vấn.
- Cấu hình visualization.
- Tên và mô tả do người tạo cung cấp.

Look giúp người dùng mở lại một phân tích đã được chuẩn bị và dùng nó làm nguồn cho dashboard hoặc các tác vụ khác.

Look không phải bản sao tĩnh của dữ liệu. Khi Look chạy, Looker thực thi truy vấn dựa trên dữ liệu và quyền hiện tại. Kết quả có thể thay đổi khi dữ liệu nguồn thay đổi hoặc khi filter được áp dụng.

### 1.3. Dashboard là nơi ghép nhiều tile

Dashboard tập hợp các tile để người xem theo dõi nhiều góc nhìn trên cùng một trang. Một dashboard có thể chứa:

- Query tile tạo trực tiếp trong dashboard.
- Query tile được thêm từ Look hoặc Explore.
- Look-linked tile tham chiếu tới một Look.
- Text tile để ghi chú hoặc giải thích.
- Các loại tile mở rộng được cấu hình trong hệ thống.

Dashboard filter có thể tác động tới nhiều tile. Dashboard cũng có thể chứa tile từ nhiều Explore, nhưng người thiết kế phải kiểm tra ánh xạ trường filter cho từng tile.

### 1.4. Quan hệ giữa ba đối tượng

~~~text
LookML Model
    |
    v
  Explore
    |
    | Chọn fields, filters, sort, visualization
    v
  Query
    |
    | Save as a Look
    v
   Look
    |
    +--------------------------+
    |                          |
    v                          v
Look-linked tile          Query tile
    |                          |
    +------------+-------------+
                 |
                 v
             Dashboard
                 |
       Dashboard filters
                 |
        +--------+--------+
        |                 |
        v                 v
    Tile A             Tile B
        |
        v
  Linked filters
  Parent -> Child
~~~

Explore là nơi tạo truy vấn. Look lưu truy vấn để tái sử dụng. Dashboard tổ chức các tile và điều khiển cách người xem lọc dữ liệu.

## 2. Chuẩn bị truy vấn trong Explore

### 2.1. Tình huống bán hàng

Một doanh nghiệp muốn tạo dashboard theo dõi doanh thu theo thời gian, khu vực và nhóm sản phẩm.

Explore Sales cung cấp các trường:

| Trường | Loại | Ý nghĩa |
|---|---|---|
| Order Date | Dimension/Date | Ngày đặt hàng |
| Region | Dimension/String | Khu vực kinh doanh |
| City | Dimension/String | Thành phố |
| Category | Dimension/String | Nhóm sản phẩm |
| Product Name | Dimension/String | Tên sản phẩm |
| Order ID | Dimension | Mã đơn hàng |
| Order Status | Dimension/String | Trạng thái đơn hàng |
| Total Sales | Measure | Doanh thu thuần |
| Order Count | Measure | Số đơn duy nhất |
| Units Sold | Measure | Tổng số lượng |

Giả sử dữ liệu có grain một dòng cho mỗi dòng hàng. Một Order ID có thể xuất hiện nhiều lần, vì vậy Order Count phải là số đơn duy nhất theo định nghĩa của model.

Dữ liệu minh họa cho các filter cha–con:

| Region | City | Category | Product Name |
|---|---|---|---|
| Miền Bắc | Hà Nội | Thiết bị | Laptop |
| Miền Bắc | Hải Phòng | Phụ kiện | Chuột |
| Miền Nam | Thành phố Hồ Chí Minh | Thiết bị | Màn hình |
| Miền Nam | Cần Thơ | Phụ kiện | Chuột |
| Miền Trung | Đà Nẵng | Văn phòng phẩm | Giấy |
| Miền Trung | Huế | Thiết bị | Máy in |

Khi chọn Region = Miền Nam, filter City chỉ nên gợi ý Thành phố Hồ Chí Minh và Cần Thơ. Khi chọn Category = Thiết bị, filter Product Name chỉ nên gợi ý Laptop, Màn hình và Máy in trong phạm vi dữ liệu thực tế.

### 2.2. Chọn dimension và measure

Trong Explore Sales:

1. Mở Explore được cấp quyền.
2. Mở nhóm view chứa trường ngày và đơn hàng.
3. Chọn Order Date Month.
4. Chọn Region.
5. Chọn Category.
6. Chọn Total Sales.
7. Chọn Order Count nếu cần theo dõi số đơn.
8. Chọn Units Sold nếu cần theo dõi số lượng.

Chọn đủ trường để trả lời câu hỏi. Không thêm quá nhiều dimension làm kết quả bị chia thành các nhóm nhỏ không cần thiết.

### 2.3. Thêm filter cho truy vấn

Ví dụ, tạo truy vấn doanh thu theo tháng trong năm 2026:

- Order Date Year = 2026.
- Order Status = Completed nếu định nghĩa doanh thu chỉ tính đơn hoàn tất.
- Có thể để Region và Category chưa lọc để Look hiển thị toàn bộ các nhóm.

Kiểm tra filter đang dùng đúng field và đúng kiểu dữ liệu. Filter ở Explore trở thành điều kiện của truy vấn được lưu cùng Look.

### 2.4. Chọn kiểu biểu đồ và kiểm tra kết quả

Nếu mục tiêu là theo dõi xu hướng, chọn line chart với:

- Trục thời gian: Order Date Month.
- Measure: Total Sales.
- Series hoặc phân nhóm: Region nếu cần so sánh khu vực.

Nếu mục tiêu là so sánh cơ cấu, có thể dùng bar chart với Category và Total Sales.

Sau khi cấu hình:

1. Chọn Run.
2. Kiểm tra tổng doanh thu.
3. Kiểm tra số dòng và cấp độ nhóm.
4. Kiểm tra filter đã được áp dụng.
5. Mở visualization preview.
6. Đảm bảo tiêu đề, đơn vị và nhãn dễ hiểu.

### 2.5. Kiểm tra sort trước khi lưu

Look lưu thứ tự sắp xếp được thiết lập trong truy vấn. Tuy nhiên, thao tác sort tạm thời ở Visualization pane của một số trải nghiệm Explore là thao tác phía trình duyệt và có thể không được lưu cùng Look hoặc dashboard tile.

Nếu cần thứ tự ổn định, hãy cấu hình sort trong Data pane hoặc thiết lập sort phù hợp trong truy vấn, sau đó chạy lại và kiểm tra trước khi lưu.

## 3. Lưu truy vấn thành Look

### 3.1. Các bước lưu từ Explore mới

Khi truy vấn đã chạy và được kiểm tra:

1. Trong Explore, chọn **Save or share**.
2. Chọn **Save as a Look**.
3. Nhập Title rõ nghĩa.
4. Nhập Description mô tả câu hỏi và phạm vi dữ liệu.
5. Chọn Folder được phép lưu.
6. Chọn **Save** để lưu và quay lại Explore, hoặc **Save & View Look** để lưu rồi mở Look.

Tên menu có thể khác trong trải nghiệm Explore cổ điển. Với classic Explore, mở menu Explore actions, chọn Save rồi chọn As a Look.

### 3.2. Đặt tên Look

Tên nên thể hiện chỉ số, chiều phân tích và kỳ dữ liệu khi cần.

Ví dụ:

- Sales by Region and Month.
- Net Sales by Category.
- Order Count by City.
- Monthly Sales Trend 2026.

Tránh các tên như Look 1, Test hoặc New Report vì người dùng khác khó hiểu nội dung.

### 3.3. Viết Description

Description nên nêu:

- Câu hỏi phân tích mà Look trả lời.
- Measure chính và cách hiểu.
- Grain của kết quả.
- Filter cố định được lưu trong truy vấn.
- Owner hoặc nhóm phụ trách nếu tổ chức có quy ước này.

Ví dụ:

> Doanh thu thuần theo tháng, khu vực và nhóm sản phẩm. Truy vấn mặc định giới hạn đơn hoàn tất trong năm 2026. Dashboard filter Region và Category có thể tiếp tục thu hẹp kết quả.

### 3.4. Chọn Folder

Lưu Look vào thư mục phù hợp với nhóm nội dung và quyền truy cập.

Trước khi lưu:
- Xác nhận folder là nơi nhóm sử dụng có thể truy cập.
- Kiểm tra quyền tạo hoặc lưu nội dung.
- Tránh lưu nội dung dùng chung vào thư mục cá nhân nếu dashboard cần liên kết tới Look đó.
- Dùng tên folder có cấu trúc để người khác tìm được.

### 3.5. Những gì được lưu và những gì cần kiểm tra lại

| Thành phần | Khi lưu Look |
|---|---|
| Fields đã chọn | Được lưu cùng truy vấn |
| Query filters | Được lưu cùng truy vấn |
| Sort của truy vấn | Được lưu nếu là sort thuộc truy vấn |
| Visualization | Được lưu |
| Title và Description | Được lưu |
| Kết quả dữ liệu tại thời điểm lưu | Không phải ảnh chụp tĩnh cố định |
| Sort tạm thời ở Visualization pane | Có thể không được lưu |

Sau khi lưu, mở Look và kiểm tra lại. Không chỉ dựa vào thông báo Save thành công.

### 3.6. Chỉnh sửa Look sau khi lưu

Để chỉnh sửa:

1. Mở Look từ folder.
2. Chọn Edit.
3. Thêm hoặc bỏ field, filter hay thay đổi visualization.
4. Chọn Run để xem kết quả mới.
5. Đối soát lại số liệu.
6. Chọn Save để lưu thay đổi.

Nếu Look được dùng làm nguồn cho Look-linked tile, thay đổi Look có thể ảnh hưởng các tile liên kết. Vì vậy, cần đánh giá tác động trước khi lưu thay đổi dùng chung.

## 4. Đưa Look vào Dashboard

### 4.1. Tạo dashboard mới từ Look hoặc Explore

Có thể tạo dashboard trực tiếp từ một Look hoặc Explore:

1. Mở Look hoặc Explore.
2. Từ Explore mới, mở Save or Share và chọn Save to new dashboard.
3. Với Look hoặc classic Explore, mở Explore actions, chọn Save rồi chọn As new dashboard.
4. Nhập tên dashboard.
5. Chọn folder lưu dashboard.
6. Trong tab Filters, quyết định có dùng filter của Look hoặc Explore làm dashboard filters hay không.
7. Chọn Save.

Khi tạo dashboard theo luồng này, truy vấn từ Look hoặc Explore được lưu thành query tile. Custom filters không chuyển thành dashboard filters theo cách này; chúng vẫn là filter của tile.

### 4.2. Thêm Look thành query tile vào dashboard có sẵn

Query tile là truy vấn độc lập thuộc dashboard.

Để thêm query tile từ Look:

1. Mở Look.
2. Mở menu Explore actions.
3. Chọn Save.
4. Chọn To an existing dashboard.
5. Chọn folder chứa dashboard.
6. Chọn dashboard đích.
7. Chọn Save to Dashboard.

Tile được tạo từ truy vấn của Look tại thời điểm thêm, nhưng sau đó không còn liên kết với Look gốc.

### 4.3. Thêm Look-linked tile vào dashboard

Look-linked tile giữ liên kết với Look gốc.

Để thêm:

1. Đảm bảo Look và dashboard nằm trong cùng folder.
2. Nếu khác folder, sao chép Look vào folder của dashboard trước.
3. Mở Look và chọn Save → To an existing dashboard.
4. Chọn folder và dashboard đích.
5. Chọn **Add Look to Dashboard**.

Tile được liên kết với Look. Khi Look thay đổi, các tile liên kết sẽ phản ánh thay đổi đó khi dashboard được làm mới. Nếu chỉnh sửa tile, Look nguồn và các tile khác liên kết với Look cũng có thể bị ảnh hưởng. Nếu xóa Look, tile liên kết có thể báo lỗi vì không còn nội dung nguồn.

### 4.4. Query tile và Look-linked tile khác nhau thế nào?

| Tiêu chí | Query tile | Look-linked tile |
|---|---|---|
| Truy vấn thuộc về | Dashboard | Look nguồn |
| Cách thêm từ Look | Save to Dashboard | Add Look to Dashboard |
| Look thay đổi | Tile không tự đổi theo Look | Tile phản ánh thay đổi của Look |
| Xóa Look nguồn | Tile vẫn tồn tại | Tile liên kết bị lỗi |
| Vị trí folder | Theo dashboard | Look và dashboard phải cùng folder |
| Phù hợp | Dashboard cần truy vấn độc lập | Dùng chung một truy vấn ở nhiều dashboard |

Chọn query tile khi muốn dashboard sở hữu truy vấn riêng. Chọn Look-linked tile khi muốn tạo, thử nghiệm và duy trì truy vấn ở một Look rồi dùng lại trong nhiều dashboard.

### 4.5. Kiểm tra tile sau khi thêm

Sau khi thêm tile:

- Đổi tên tile nếu tên Look chưa phù hợp với dashboard.
- Kiểm tra visualization và tiêu đề.
- Kiểm tra filter cố định của query.
- Kiểm tra tile có nhận dashboard filter hay không.
- Kiểm tra tile có chạy đúng sau khi refresh.
- Kiểm tra người xem có quyền truy cập Look hoặc nội dung cần thiết.

Không xóa Look nguồn của Look-linked tile khi dashboard vẫn cần nó.

## 5. Tạo Dashboard Filter

### 5.1. Dashboard filter dùng để làm gì?

Dashboard filter cho phép người xem tạm thời thu hẹp dữ liệu trên một hoặc nhiều tile. Ví dụ:

- Year = 2026.
- Region = Miền Nam.
- Category = Thiết bị.
- Order Date = khoảng thời gian được chọn.

Người xem thay đổi giá trị filter khi mở dashboard mà không làm thay đổi giá trị filter của người xem khác. Muốn thay đổi cấu hình filter dùng chung, người chỉnh sửa phải có quyền chỉnh sửa dashboard.

### 5.2. Điều kiện trước khi tạo filter

Dashboard cần có ít nhất một query tile hoặc Look-linked tile.

Người tạo filter cần:
- Có quyền chỉnh sửa dashboard.
- Có quyền truy cập model và Explore chứa field cần lọc.
- Biết tile nào cần nhận filter.
- Biết field tương ứng trong từng Explore.

### 5.3. Các bước tạo filter

1. Mở dashboard.
2. Chọn Edit dashboard.
3. Chọn Filters trên thanh công cụ.
4. Chọn Add Filter.
5. Trong Filter by, tìm field cần lọc từ Explore của các tile.
6. Chọn field và chọn Add.
7. Cấu hình filter trong tab Settings.
8. Mở tab Tiles To Update để chọn tile nhận filter.
9. Kiểm tra Field to Filter cho từng tile.
10. Chọn Add hoặc Update để lưu cấu hình filter.
11. Chọn Save trên dashboard để lưu toàn bộ thay đổi.

### 5.4. Cấu hình Settings

Các thiết lập thường dùng:

| Thiết lập | Ý nghĩa |
|---|---|
| Title | Tên filter hiển thị trên dashboard |
| Control | Kiểu điều khiển, ví dụ dropdown, radio, checkbox |
| Display | Cách hiển thị inline hoặc popover nếu control hỗ trợ |
| Values | Danh sách giá trị được phép chọn hoặc giá trị gợi ý |
| Default Value | Giá trị mặc định |
| Require a filter value | Bắt buộc người xem chọn giá trị trước khi chạy |
| Additional options | Các tùy chọn bổ sung như liên kết filter |

Tên và loại control có thể phụ thuộc kiểu dữ liệu LookML của field.

Mỗi filter trên cùng dashboard cần có Title duy nhất. Không tạo hai filter có cùng tên rồi cố phân biệt bằng dấu cách cuối tên.

### 5.5. Chọn control phù hợp

| Kiểu dữ liệu/câu hỏi | Control gợi ý |
|---|---|
| Chọn một Region | Dropdown hoặc radio |
| Chọn nhiều Category | Tag list hoặc checkbox |
| Chọn một ngày | Single day hoặc date control phù hợp |
| Chọn khoảng ngày | Date range |
| Lọc giá trị số | Range slider hoặc advanced |
| Lọc theo điều kiện phức tạp | Advanced |

Chọn control theo số lượng giá trị và cách người dùng thao tác. Một danh sách hàng trăm sản phẩm thường không phù hợp với một hàng radio buttons.

### 5.6. Require a filter value

Có thể yêu cầu người xem chọn giá trị trước khi dashboard chạy. Điều này hữu ích khi truy vấn không có giới hạn có thể quá nặng.

Tuy nhiên, required filter không phải cơ chế bảo mật. Nếu cần giới hạn dữ liệu mà người dùng được phép xem, hãy dùng cơ chế kiểm soát truy cập dữ liệu như access_filter trong LookML và quyền ở nguồn.

## 6. Ánh xạ Dashboard Filter tới các Tile

### 6.1. Tiles To Update

Tab Tiles To Update xác định tile nào sẽ nhận filter.

Looker thường tự áp dụng filter cho tile được tạo từ cùng Explore và dùng field tương ứng. Người thiết kế vẫn cần kiểm tra danh sách tile vì dashboard có thể có:
- Tile từ nhiều Explore.
- Tile từ Look-linked Look khác.
- Tile dùng field cùng ý nghĩa nhưng tên khác.
- Tile không nên nhận một filter nhất định.

### 6.2. Field to Filter

Với mỗi tile, Field to Filter cho phép chọn field thực sự chịu tác động của dashboard filter.

Ví dụ dashboard có:
- Tile Sales Trend từ Explore Sales.
- Tile Sales by Category từ Explore Sales.
- Tile Customer Sales từ Explore Customer Orders.

Filter Region có thể:
- Áp vào field Region của Sales Trend.
- Áp vào field Region của Sales by Category.
- Ánh xạ sang Customer Region trong Customer Orders nếu field đó biểu diễn cùng khái niệm nghiệp vụ và có giá trị tương ứng.

Không chỉ chọn field vì tên giống nhau. Kiểm tra ý nghĩa, kiểu dữ liệu, miền giá trị và quan hệ trong model.

### 6.3. Bảng ánh xạ mẫu

| Dashboard filter | Tile | Explore | Field to Filter |
|---|---|---|---|
| Region | Sales Trend | Sales | Region |
| Region | Sales by Category | Sales | Region |
| Region | Customer Sales | Customer Orders | Customer Region |
| Category | Sales Trend | Sales | Category |
| Category | Sales by Category | Sales | Category |
| Category | Customer Sales | Customer Orders | Purchased Category |

Trong ví dụ, các trường ánh xạ phải cùng thể hiện khái niệm mà người dùng chọn. Nếu một tile không có field tương đương, có thể tắt filter cho tile đó thay vì ép ánh xạ sai.

### 6.4. Khi tile dùng Explore khác

Một dashboard filter có thể lấy field từ Explore của tile này và được ánh xạ sang field tương ứng trong tile khác.

Quy trình:
1. Mở cấu hình filter.
2. Chọn Tiles To Update.
3. Bật tile cần nhận filter.
4. Trong Field to Filter, chọn field tương đương của tile đó.
5. Lưu cấu hình.
6. Thử các giá trị đại diện.
7. Đối chiếu kết quả của tile với truy vấn độc lập trong Explore.

Nếu các field không có cùng ý nghĩa hoặc kiểu giá trị, không nên ánh xạ chỉ để tất cả tile cùng thay đổi.

### 6.5. Tile mới thêm sau khi tạo filter

Tile mới từ cùng Explore với dashboard filter thường được áp dụng filter tự động. Tuy nhiên, vẫn cần kiểm tra Tiles To Update sau khi thêm tile.

Với tile từ Explore khác, kiểm tra và ánh xạ field thủ công nếu muốn filter tác động.

### 6.6. Merged Results tile

Nếu dashboard filter áp dụng cho tile dùng merged results, thay đổi cấu trúc merge như đổi thứ tự query hoặc thêm/bớt query có thể làm filter bị tắt trên tile đó. Sau khi sửa merge, mở lại Tiles To Update và áp dụng filter lại nếu cần.

## 7. Tạo Linked Filters theo quan hệ Cha–Con

### 7.1. Linked filter là gì?

Linked filters là các dashboard filter có quan hệ phụ thuộc. Giá trị được chọn trong filter cha làm thu hẹp danh sách lựa chọn của filter con.

Ví dụ:
- Chọn Region = Miền Nam.
- Filter City chỉ còn các thành phố thuộc Miền Nam.
- Chọn Category = Thiết bị.
- Filter Product Name chỉ còn sản phẩm thuộc nhóm Thiết bị.

Linked filters thay đổi **các lựa chọn có thể chọn** trong filter con. Đây không phải cùng chức năng với Tiles To Update, vốn xác định tile nào nhận giá trị filter.

### 7.2. Phân biệt hai cơ chế liên kết

| Cơ chế | Câu hỏi được trả lời | Kết quả |
|---|---|---|
| Tiles To Update / Field to Filter | Filter này tác động đến tile nào và field nào? | Tile nhận điều kiện lọc |
| Linked filters | Khi filter cha thay đổi, filter con nên hiển thị lựa chọn nào? | Danh sách giá trị của filter con được thu hẹp |

Một dashboard có thể dùng đồng thời cả hai cơ chế.

Ví dụ, Region filter vừa tác động đến Sales Trend và Sales by Region, vừa làm danh sách City chỉ còn các thành phố trong Region đang chọn.

### 7.3. Điều kiện kiểu dữ liệu

Trong cấu hình linked filters:
- Filter cha có thể là bất kỳ filter nào.
- Filter con cần dùng field kiểu string hoặc zipcode.
- Nếu dashboard chỉ có một filter, tùy chọn liên kết chưa khả dụng.
- Linked filters không tác động đến gợi ý của field đã khai báo suggest_dimension.

Vì vậy, kiểm tra kiểu dữ liệu của field con trong LookML trước khi thiết kế phụ thuộc.

### 7.4. Tạo Region → City

Giả sử dashboard đã có hai filter:
- Region.
- City.

Cấu hình:

1. Mở dashboard ở chế độ Edit.
2. Mở menu của filter Region.
3. Chọn Edit.
4. Mở Additional options.
5. Bật Select filters to update when this filter changes.
6. Chọn filter City trong danh sách.
7. Chọn Update.
8. Lưu dashboard.

Khi người xem chọn Region, các giá trị gợi ý của City được thu hẹp theo Region đó.

### 7.5. Tạo Category → Product

Tạo filter Category và Product Name, sau đó:

1. Mở cấu hình filter Category.
2. Mở Additional options.
3. Bật Select filters to update when this filter changes.
4. Chọn Product Name.
5. Chọn Update.
6. Lưu dashboard.

Khi chọn Category, danh sách Product Name được thu hẹp theo nhóm sản phẩm đã chọn.

### 7.6. Cây phụ thuộc filter

~~~text
Region
  |
  +--> City
        |
        +--> Store (nếu mô hình và kiểu field hỗ trợ)

Category
  |
  +--> Product Name
~~~

Cây phụ thuộc nên ngắn và dễ hiểu. Không tạo vòng phụ thuộc giữa các filter vì người dùng sẽ khó dự đoán thứ tự lựa chọn và kết quả.

### 7.7. Kiểm tra khi đổi filter cha

Thử lần lượt:
1. Để Region ở Any value.
2. Mở City và ghi nhận danh sách.
3. Chọn Region = Miền Nam.
4. Mở City và xác nhận chỉ còn thành phố thuộc Miền Nam.
5. Đổi Region = Miền Bắc.
6. Xác nhận City cập nhật theo Region mới.
7. Xóa giá trị Region.
8. Xác nhận City trở về tập lựa chọn phù hợp với phạm vi không giới hạn.

Nếu danh sách City không đổi, kiểm tra:
- Filter City có phải child đã được liên kết?
- Field City có kiểu string hoặc zipcode?
- Region và City có quan hệ dữ liệu trong Explore?
- Field có suggest_dimension làm thay đổi hành vi gợi ý không?
- Người dùng có đang xem giá trị cũ do query hoặc cache không?

## 8. Bộ lọc liên kết trong Dashboard mẫu

### 8.1. Cấu trúc dashboard

Dashboard Sales Overview gồm:

- Tile 1: Net Sales KPI.
- Tile 2: Order Count KPI.
- Tile 3: Sales Trend by Month.
- Tile 4: Sales by Region.
- Tile 5: Sales by Category.
- Tile 6: Order Detail.

Các filter:
- Year.
- Region.
- City.
- Category.
- Product Name.

### 8.2. Ánh xạ filter tới tile

| Filter | Net Sales | Order Count | Sales Trend | Sales by Region | Sales by Category | Order Detail |
|---|---|---|---|---|---|---|
| Year | Có | Có | Có | Có | Có | Có |
| Region | Có | Có | Có | Có | Có | Có |
| City | Có | Có | Có | Có | Có | Có |
| Category | Có | Có | Có | Có | Có | Có |
| Product Name | Có | Có | Có | Có | Có | Có |

Bảng này là thiết kế mục tiêu. Trong Looker, người tạo phải bật từng tile và chọn Field to Filter phù hợp; không giả định mọi tile tự động nhận mọi filter.

### 8.3. Quan hệ filter cha–con

| Filter cha | Filter con | Mục đích |
|---|---|---|
| Region | City | Chỉ hiển thị thành phố thuộc khu vực đã chọn |
| Category | Product Name | Chỉ hiển thị sản phẩm thuộc nhóm đã chọn |

Year không nhất thiết phải là filter cha của Region. Chỉ tạo quan hệ phụ thuộc khi danh sách giá trị thực sự cần thu hẹp theo filter khác.

### 8.4. Luồng người dùng

Ví dụ quản lý khu vực muốn xem thiết bị tại Miền Nam:

1. Chọn Year = 2026.
2. Chọn Region = Miền Nam.
3. City chỉ còn các thành phố thuộc Miền Nam.
4. Chọn City = Thành phố Hồ Chí Minh.
5. Chọn Category = Thiết bị.
6. Product Name chỉ còn sản phẩm thuộc Thiết bị.
7. Chọn một sản phẩm nếu cần.
8. Quan sát KPI, xu hướng, khu vực và bảng chi tiết.
9. Xóa một filter để mở rộng phạm vi phân tích.

Các tile phải cùng phản ánh phạm vi filter theo thiết kế và có thể đối soát với truy vấn Explore tương ứng.

## 9. Filter precedence và các trường hợp dễ nhầm

### 9.1. Các cấp filter

Một tile có thể nhận nhiều loại filter. Khi nhiều filter tác động lên cùng field, Looker có thứ tự ưu tiên:

1. Cross-filter từ thao tác chọn mark trên dashboard.
2. Visualization-level filter gắn trực tiếp trên tile.
3. Dashboard-level filter.
4. Query-level filter nằm trong truy vấn gốc của Look hoặc Explore.

Filter ở cấp cao hơn có thể ghi đè filter ở cấp thấp hơn trên cùng field theo quy tắc của Looker.

### 9.2. Custom expression và điều kiện OR

Dashboard filter không phải lúc nào cũng ghi đè filter trong query.

Nếu query filter sử dụng custom expression hoặc nhóm điều kiện phức tạp có OR, filter cấp dashboard có thể không ghi đè được field liên quan. Khi đó cả điều kiện query và dashboard đều được áp dụng.

Khi kết quả không như mong đợi:
- Mở tile và xem filter của query gốc.
- Kiểm tra có custom expression không.
- Kiểm tra nhóm OR.
- Kiểm tra field mà dashboard filter đang ánh xạ.
- Thử truy vấn trực tiếp trong Explore với cùng điều kiện.

### 9.3. Filter cấp tile và dashboard filter

Visualization-level filter chỉ tác động đến tile chứa nó. Dashboard filter có thể tác động tới nhiều tile được chọn.

Không nhầm filter được đặt ngay trong tile với filter trên thanh filter của dashboard.

### 9.4. Linked filter không phải cross-filter

Linked filter thay đổi danh sách lựa chọn của filter con. Cross-filter được tạo khi người xem tương tác với mark trên tile có bật cross-filtering.

Ví dụ:
- Chọn Region trong filter bar rồi City được thu hẹp: linked filter.
- Chọn một cột Region trên biểu đồ và các tile khác thay đổi: cross-filter.

Hai tính năng có thể cùng tồn tại nhưng cần được kiểm thử riêng.

## 10. Quyền, chia sẻ và vận hành

### 10.1. Quyền lưu Look

Người dùng cần quyền phù hợp để lưu nội dung vào folder. Không thể lưu Look vào folder mà người dùng không có quyền truy cập.

Nếu Look được dùng cho dashboard chung, lưu ở vị trí có quyền phù hợp với người nhận và người duy trì.

### 10.2. Quyền tạo và chỉnh sửa dashboard

Để tạo dashboard hoặc thay đổi filter dùng chung, người dùng cần quyền chỉnh sửa nội dung và truy cập model tương ứng.

Người xem có thể thay đổi giá trị filter tạm thời khi xem dashboard; thao tác này không thay đổi filter của người xem khác.

### 10.3. Filter không thay thế bảo mật

Dashboard filter chỉ giới hạn kết quả theo lựa chọn phân tích. Không dùng filter bắt buộc hoặc ẩn filter để thay thế kiểm soát truy cập dữ liệu.

Nếu mỗi người dùng chỉ được xem một tập dữ liệu, cấu hình quyền và access_filter ở lớp LookML/model phù hợp.

### 10.4. Chia sẻ Look và Dashboard

Trước khi chia sẻ:
- Xác nhận quyền folder.
- Xác nhận người xem có quyền model.
- Kiểm tra Look-linked tile còn Look nguồn.
- Kiểm tra tile không báo lỗi.
- Kiểm tra filter mặc định không để lộ phạm vi dữ liệu ngoài dự kiến.
- Kiểm tra người dùng có thể xem và tương tác đúng quyền.

### 10.5. Hiệu năng dashboard

Mỗi tile có thể phát sinh truy vấn hoặc cần tài nguyên để hiển thị. Dashboard có quá nhiều tile, query phức tạp và filter gợi ý có thể làm thời gian tải tăng.

Cân nhắc:
- Chỉ giữ tile phục vụ câu hỏi kinh doanh.
- Giảm số chart trùng lặp.
- Giới hạn dữ liệu chi tiết mặc định.
- Kiểm tra query của Look trước khi thêm vào nhiều dashboard.
- Tránh tạo quá nhiều filter phụ thuộc nếu không cần.
- Tách dashboard theo nhiệm vụ khi trang quá nặng.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Lưu Look nhưng quên chạy kiểm tra | Lưu truy vấn sai hoặc không có kết quả như mong đợi | Run và đối soát trước khi Save |
| Đặt tên Look chung chung | Khó tìm và tái sử dụng | Dùng tên theo chỉ số và chiều phân tích |
| Không ghi Description | Người khác không hiểu phạm vi query | Mô tả grain, measure và filter cố định |
| Lưu Look vào folder cá nhân | Dashboard chung không truy cập được | Chọn folder dùng chung có quyền phù hợp |
| Nhầm query tile với Look-linked tile | Sửa Look nhưng tile không cập nhật hoặc tile bị lỗi khi xóa Look | Chọn đúng loại tile theo vòng đời mong muốn |
| Look và dashboard khác folder khi tạo Look-linked tile | Không thể tạo liên kết | Đưa Look và dashboard về cùng folder |
| Tạo dashboard từ Look rồi nghĩ tile luôn linked | Hiểu sai quan hệ tile và Look | Kiểm tra loại tile; tạo từ Look khi tạo dashboard thường thành query tile |
| Tạo dashboard filter nhưng không chọn tile | Một số biểu đồ không thay đổi | Kiểm tra Tiles To Update |
| Field to Filter ánh xạ sai | Tile lọc sai hoặc không có kết quả | Chọn dimension tương ứng về ngữ nghĩa |
| Filter Region không tác động tile từ Explore khác | Dashboard không đồng bộ | Ánh xạ Region sang field tương đương của tile |
| Nhầm Tiles To Update với linked filters | Filter không hoạt động như mong muốn | Tách phạm vi tile và phụ thuộc danh sách giá trị |
| Chọn child filter kiểu số | Không tạo được linked filter như mong muốn | Dùng child field kiểu string hoặc zipcode |
| Không kiểm tra quan hệ Region–City | City không thu hẹp đúng | Xác nhận dimension và dữ liệu liên quan |
| Đổi tên hoặc xóa field sau khi tạo filter | Filter có thể không còn hoạt động | Cập nhật filter và kiểm tra lại field |
| Dashboard filter không ghi đè query filter | Kết quả vẫn bị giới hạn | Kiểm tra custom expression và nhóm OR |
| Filter bắt buộc bị để trống | Dashboard không chạy | Cấu hình default hoặc hướng dẫn người xem chọn giá trị |
| Dùng required filter làm bảo mật | Người dùng có thể vẫn truy cập dữ liệu ngoài phạm vi | Dùng access_filter và quyền dữ liệu |
| Xóa Look nguồn của Look-linked tile | Tile báo lỗi | Giữ Look nguồn hoặc chuyển sang query tile có chủ đích |
| Dashboard quá nhiều tile | Thời gian tải lâu | Giảm số tile và độ phức tạp truy vấn |

## 12. Tình huống thực hành: Dashboard Sales Overview

Một nhóm BI đã có Explore Sales với các field:

- Order Date.
- Region.
- City.
- Category.
- Product Name.
- Total Sales.
- Order Count.

Nhóm cần tạo Look doanh thu theo tháng, lưu vào folder Sales Analytics, rồi tạo dashboard có các filter Year, Region, City, Category và Product Name.

Yêu cầu dashboard:
- Net Sales KPI phản ánh đúng phạm vi filter.
- Sales Trend theo tháng.
- Sales by Region.
- Sales by Category.
- Order Detail.
- Region là filter cha của City.
- Category là filter cha của Product Name.
- Dashboard filter tác động tới đúng tile.
- Người xem có thể thay đổi giá trị filter mà không ảnh hưởng người dùng khác.

### 12.1. Tạo Look

1. Mở Explore Sales.
2. Chọn Order Date Month, Region, Category và Total Sales.
3. Filter Order Date Year = 2026.
4. Chọn Run.
5. Đối soát tổng doanh thu.
6. Chọn Save or share → Save as a Look.
7. Đặt tên Sales by Region and Category 2026.
8. Viết Description.
9. Chọn folder Sales Analytics.
10. Chọn Save & View Look.

### 12.2. Tạo dashboard và thêm Look

1. Tạo dashboard Sales Overview trong folder phù hợp.
2. Mở dashboard ở chế độ Edit.
3. Thêm Look dưới dạng query tile hoặc Look-linked tile theo mục đích.
4. Nếu dùng Look-linked tile, xác nhận Look và dashboard ở cùng folder.
5. Thêm các tile KPI và chi tiết từ Explore.
6. Sắp xếp và đặt tiêu đề tile.
7. Lưu dashboard.

### 12.3. Tạo dashboard filters

Tạo các filter:
- Year.
- Region.
- City.
- Category.
- Product Name.

Trong Tiles To Update:
- Bật các tile cần nhận filter.
- Kiểm tra Field to Filter cho từng tile.
- Ánh xạ trường tương đương khi tile đến từ Explore khác.
- Tắt filter cho tile không cần bị tác động.

### 12.4. Liên kết filter cha–con

- Region → City.
- Category → Product Name.

Mở cấu hình filter cha, bật Select filters to update when this filter changes và chọn filter con tương ứng.

### 12.5. Kiểm thử

Thực hiện:
1. Year = 2026.
2. Region = Miền Nam.
3. Xác nhận City chỉ còn giá trị thuộc Miền Nam.
4. Chọn City = Thành phố Hồ Chí Minh.
5. Category = Thiết bị.
6. Xác nhận Product Name chỉ còn sản phẩm thuộc Thiết bị.
7. Kiểm tra Net Sales, Sales Trend và Sales by Region.
8. Xóa filter Region và kiểm tra City được mở rộng.
9. Đối soát tổng trong Explore.
10. Mở dashboard bằng tài khoản người xem để kiểm tra quyền và giá trị filter tạm thời.

## 13. Bài tập thực hành

Dùng tình huống Sales Overview ở mục 12.

**Câu 1.** Phân biệt Explore, Look và Dashboard.

**Câu 2.** Nêu các thành phần của truy vấn được lưu trong Look.

**Câu 3.** Mô tả các bước Save as a Look từ Explore.

**Câu 4.** Phân biệt query tile và Look-linked tile. Trường hợp nào chọn từng loại?

**Câu 5.** Vì sao Look và dashboard phải cùng folder khi tạo Look-linked tile?

**Câu 6.** Mô tả các bước tạo dashboard filter Region và áp dụng tới các tile.

**Câu 7.** Nếu dashboard có tile từ Explore Sales và Explore Customer Orders, làm thế nào để Region filter tác động đến cả hai?

**Câu 8.** Phân biệt Tiles To Update với linked filters.

**Câu 9.** Thiết lập Region là filter cha của City. Nêu điều kiện kiểu dữ liệu của filter con.

**Câu 10.** Thiết lập Category là filter cha của Product Name.

**Câu 11.** Vì sao required filter không phải cơ chế bảo mật?

**Câu 12.** Nêu cách điều tra khi dashboard filter không ghi đè filter của query.

**Câu 13.** Khi Look nguồn bị xóa, query tile và Look-linked tile có hành vi khác nhau thế nào?

**Câu 14.** Nêu các bước kiểm tra số liệu, quyền và hiệu năng trước khi chia sẻ dashboard.

### Gợi ý tự đối chiếu

1. Explore dùng để tạo truy vấn; Look lưu truy vấn đã cấu hình; Dashboard tập hợp các tile và filter.
2. Fields, query filters, sort thuộc truy vấn, visualization settings, title và description.
3. Save or share → Save as a Look → nhập Title/Description → chọn Folder → Save hoặc Save & View Look.
4. Query tile là truy vấn độc lập của dashboard; Look-linked tile giữ liên kết với Look và nhận thay đổi từ Look.
5. Looker yêu cầu Look và dashboard cùng folder để tạo Look-linked tile.
6. Edit dashboard → Filters → Add Filter → chọn Region → Settings → Tiles To Update → chọn tile và Field to Filter → Add/Update → Save.
7. Trong Tiles To Update, bật cả hai tile và ánh xạ Region sang Region hoặc Customer Region tương ứng về ngữ nghĩa.
8. Tiles To Update xác định tile và field nhận điều kiện lọc; linked filters thu hẹp danh sách giá trị của filter con theo filter cha.
9. Child filter dùng field kiểu string hoặc zipcode; parent có thể là bất kỳ filter nào.
10. Mở cấu hình Category, Additional options, bật Select filters to update when this filter changes và chọn Product Name.
11. Required filter chỉ bắt buộc người xem chọn giá trị; dùng access_filter và quyền dữ liệu để kiểm soát người dùng được xem gì.
12. Kiểm tra custom expression, nhóm OR, field mapping và các cấp filter.
13. Query tile vẫn tồn tại vì truy vấn thuộc dashboard; Look-linked tile có thể báo lỗi vì nguồn Look đã bị xóa.
14. Run và đối soát Look, kiểm tra tile/filter, test parent-child, quyền folder/model, thời gian tải và kết quả bằng tài khoản người xem.

### Checklist nghiệm thu Look và Dashboard có bộ lọc liên kết

- [ ] Explore dùng đúng model và field.
- [ ] Truy vấn đã Run và đối soát trước khi lưu.
- [ ] Look có Title và Description rõ.
- [ ] Look được lưu vào folder phù hợp.
- [ ] Sort và visualization đã được kiểm tra sau khi lưu.
- [ ] Đã chọn đúng query tile hoặc Look-linked tile.
- [ ] Nếu dùng Look-linked tile, Look và dashboard ở cùng folder.
- [ ] Dashboard có đúng các tile theo mục tiêu.
- [ ] Dashboard filter có Title duy nhất.
- [ ] Control phù hợp với kiểu dữ liệu và số lượng giá trị.
- [ ] Tiles To Update đã chọn đúng tile.
- [ ] Field to Filter đã ánh xạ đúng cho tile từ Explore khác.
- [ ] Filter cha Region đã liên kết với City.
- [ ] Filter cha Category đã liên kết với Product Name.
- [ ] Child field có kiểu string hoặc zipcode.
- [ ] Đã thử đổi filter cha và kiểm tra danh sách filter con.
- [ ] Đã kiểm tra filter khi xóa giá trị cha.
- [ ] Đã phân biệt dashboard filter, linked filter và cross-filter.
- [ ] Đã kiểm tra custom expression và nhóm OR nếu có.
- [ ] Required filter không bị dùng thay cho bảo mật.
- [ ] Look nguồn của Look-linked tile không bị xóa ngoài ý muốn.
- [ ] Đã kiểm tra quyền folder, model và dashboard.
- [ ] KPI và tổng dữ liệu khớp truy vấn Explore.
- [ ] Đã kiểm tra thời gian tải và số lượng tile.
- [ ] Đã thử dashboard bằng tài khoản người xem.

## 14. Tài liệu tham khảo chính thức

- [Google Cloud — Saving and editing Looks](https://docs.cloud.google.com/looker/docs/saving-and-editing-looks): lưu truy vấn Explore thành Look, chỉnh sửa query và quản lý nội dung.
- [Google Cloud — Creating user-defined dashboards](https://docs.cloud.google.com/looker/docs/creating-user-defined-dashboards): tạo dashboard từ Look/Explore, thêm query tile và Look-linked tile.
- [Google Cloud — Adding and editing user-defined dashboard filters](https://docs.cloud.google.com/looker/docs/filters-user-defined-dashboards): cấu hình dashboard filter, Tiles To Update, Field to Filter và linked filters.
- [Google Cloud — Viewing dashboards](https://docs.cloud.google.com/looker/docs/viewing-dashboards): cách người xem tương tác với dashboard filter và tile.
- [Google Cloud — Considerations when building performant Looker dashboards](https://docs.cloud.google.com/looker/docs/best-practices/looker-dashboards): các lưu ý về số lượng tile và hiệu năng dashboard.

**Ghi nhớ:** Lưu truy vấn Explore thành Look để tái sử dụng. Khi đưa Look vào dashboard, hãy phân biệt query tile độc lập với Look-linked tile có liên kết vòng đời tới Look. Dashboard filter dùng Tiles To Update và Field to Filter để xác định tile nhận điều kiện lọc. Linked filters dùng quan hệ cha–con để thu hẹp lựa chọn của filter con. Luôn kiểm tra cả ánh xạ tile, phụ thuộc filter, quyền truy cập và kết quả số liệu trước khi chia sẻ dashboard.
