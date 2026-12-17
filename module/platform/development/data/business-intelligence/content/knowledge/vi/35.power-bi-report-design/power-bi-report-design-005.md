# Cấu hình tương tác lọc chéo và tô sáng giữa các biểu đồ

> **Chương:** Thiết kế báo cáo Power BI  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cross-filtering và cross-highlighting trong báo cáo Power BI.
- Phân biệt tương tác giữa visual với filter context do slicer, filter pane và relationship tạo ra.
- Cấu hình **Edit interactions** cho từng cặp visual nguồn và visual đích.
- Chọn đúng hành vi Filter, Highlight hoặc None theo câu hỏi phân tích.
- Nhận biết những loại visual chỉ hỗ trợ lọc hoặc không hỗ trợ tô sáng.
- Thiết kế tương tác nhất quán giữa biểu đồ doanh thu, sản phẩm, khu vực, kênh và thời gian.
- Hiểu ảnh hưởng của relationship, hướng truyền filter và DAX measure đến kết quả tương tác.
- Kiểm soát chọn một điểm, chọn nhiều điểm, xóa lựa chọn và tương tác với slicer.
- Xử lý lỗi khi visual không phản hồi hoặc hiển thị số liệu không như mong đợi.
- Kiểm thử trải nghiệm tương tác trước khi phát hành báo cáo.

## 2. Bài toán: từ biểu đồ tổng quan đến phân tích nguyên nhân

Một dashboard kinh doanh có bốn biểu đồ:

1. Doanh thu theo khu vực.
2. Doanh thu theo nhóm sản phẩm.
3. Doanh thu theo tháng.
4. Doanh thu theo kênh bán hàng.

Người quản lý chọn khu vực Miền Bắc trên biểu đồ khu vực và muốn xem phần doanh thu Miền Bắc đóng góp vào từng nhóm sản phẩm. Người dùng khác muốn chỉ xem dữ liệu Miền Bắc trên tất cả biểu đồ để tập trung phân tích.

Hai yêu cầu này cần hai kiểu phản hồi khác nhau:

- **Highlight:** giữ tổng thể của biểu đồ đích và tô sáng phần đóng góp của khu vực đang chọn.
- **Filter:** lọc biểu đồ đích xuống dữ liệu của khu vực đang chọn.

Nếu biểu đồ đích không cần phản hồi với lựa chọn đó, có thể đặt **None**.

### 2.1. Dữ liệu mẫu

Giả sử FactSales có các dòng tổng hợp sau:

| Region | Category | Net Sales (triệu VND) |
|---|---|---:|
| Miền Bắc | Điện tử | 120 |
| Miền Bắc | Phụ kiện | 30 |
| Miền Nam | Điện tử | 90 |
| Miền Nam | Phụ kiện | 60 |
| **Tổng** | | **300** |

Từ dữ liệu này:

- Tổng Miền Bắc = 150 triệu VND.
- Tổng Miền Nam = 150 triệu VND.
- Điện tử = 210 triệu VND.
- Phụ kiện = 90 triệu VND.
- Tổng toàn bộ = 300 triệu VND.

Khi chọn Miền Bắc ở biểu đồ doanh thu theo khu vực:

- Biểu đồ nhóm sản phẩm với **Highlight** vẫn có tổng Điện tử 210 và Phụ kiện 90; phần đóng góp của Miền Bắc được tô sáng lần lượt là 120 và 30.
- Biểu đồ nhóm sản phẩm với **Filter** chỉ còn Điện tử 120 và Phụ kiện 30.
- Biểu đồ đặt **None** vẫn giữ số liệu toàn bộ khu vực.

Đây là khác biệt về cách trình bày ngữ cảnh lọc. Không thay đổi dữ liệu nguồn hay định nghĩa doanh thu.

## 3. Phân biệt Filter, Highlight và None

Power BI cho phép điều khiển cách một visual nguồn tác động đến một visual đích. Tên và lựa chọn khả dụng có thể khác nhau tùy loại visual và khả năng hỗ trợ tương tác.

### 3.1. Filter — lọc visual đích

Khi người dùng chọn một điểm dữ liệu ở visual nguồn, Power BI truyền lựa chọn đó thành điều kiện lọc cho visual đích.

Ví dụ:

- Chọn Miền Bắc trên biểu đồ khu vực.
- Biểu đồ nhóm sản phẩm chỉ hiển thị doanh thu thuộc Miền Bắc.
- Các giá trị còn lại của visual đích được tính lại theo tập dữ liệu đã lọc.

Dùng Filter khi người dùng cần tập trung vào tập con dữ liệu, chẳng hạn chỉ xem doanh thu của một khu vực, một nhóm sản phẩm hoặc một kênh.

### 3.2. Highlight — tô sáng phần đóng góp

Highlight giữ lại bối cảnh tổng thể trên visual đích và làm nổi bật phần dữ liệu tương ứng với lựa chọn ở visual nguồn. Phần còn lại thường được làm mờ hoặc thể hiện bằng vùng màu nền tùy visual.

Ví dụ:

- Tổng doanh thu Điện tử vẫn là 210.
- Phần Miền Bắc đóng góp 120 được tô sáng.
- Phần còn lại 90 thuộc các khu vực khác vẫn hiện để người xem so sánh.

Highlight phù hợp khi muốn trả lời câu hỏi “phần đang chọn đóng góp bao nhiêu vào tổng thể?” hoặc “lựa chọn này nằm ở đâu trong phân bố chung?”.

Không phải mọi loại visual đều hỗ trợ Highlight. Nếu Power BI không cung cấp lựa chọn này cho một cặp visual, hãy chọn Filter hoặc None theo mục tiêu báo cáo.

### 3.3. None — không tương tác

Khi chọn None, visual đích không phản hồi với lựa chọn từ visual nguồn đó.

Ví dụ:

- Người dùng chọn một khu vực trên biểu đồ doanh thu.
- Một biểu đồ hướng dẫn cách đọc KPI vẫn giữ nguyên nội dung.
- Biểu đồ hướng dẫn không bị lọc hoặc tô sáng.

Dùng None để bảo vệ ngữ cảnh tham chiếu hoặc giữ một visual ổn định khi người dùng chọn các điểm dữ liệu khác.

### 3.4. Bảng chọn hành vi

| Hành vi | Visual đích hiển thị | Câu hỏi phù hợp |
|---|---|---|
| **Filter** | Chỉ dữ liệu thuộc lựa chọn | “Chỉ xem phần đang chọn” |
| **Highlight** | Tổng thể và phần đóng góp được tô sáng | “Phần đang chọn đóng góp thế nào vào tổng?” |
| **None** | Không thay đổi theo visual nguồn | “Giữ biểu đồ này làm mốc tham chiếu” |

Không nên bật cùng một kiểu tương tác cho mọi cặp visual theo thói quen. Hãy xác định câu hỏi người dùng cần trả lời trước khi chọn hành vi.

## 4. Cấu hình Edit interactions trong Power BI Desktop

**Edit interactions** cho phép thiết lập hành vi của từng visual nguồn đối với từng visual đích trên cùng trang báo cáo.

### 4.1. Các bước cấu hình

1. Mở báo cáo ở Power BI Desktop.
2. Chọn visual nguồn, ví dụ biểu đồ doanh thu theo khu vực.
3. Trên ribbon **Format**, chọn **Edit interactions**.
4. Các biểu tượng tương tác xuất hiện trên những visual còn lại trong trang.
5. Tại từng visual đích, chọn biểu tượng Filter, Highlight hoặc None nếu lựa chọn đó được hỗ trợ.
6. Lặp lại với các visual đích khác theo ma trận tương tác đã thiết kế.
7. Chọn lại **Edit interactions** để kết thúc chế độ chỉnh sửa.
8. Chạy thử bằng cách chọn từng điểm dữ liệu trong visual nguồn.

Khi đang ở chế độ Edit interactions, phải xác định đúng visual nguồn đang được chọn. Các biểu tượng hiện trên visual khác là lựa chọn hành vi của visual đích đối với nguồn đó.

### 4.2. Cấu hình ví dụ

Với trang tổng quan doanh thu:

| Visual nguồn | Visual đích | Hành vi |
|---|---|---|
| Doanh thu theo khu vực | Doanh thu theo nhóm sản phẩm | Highlight |
| Doanh thu theo khu vực | Doanh thu theo tháng | Filter |
| Doanh thu theo khu vực | Doanh thu theo kênh | Filter |
| Doanh thu theo nhóm sản phẩm | Doanh thu theo khu vực | Filter |
| Doanh thu theo nhóm sản phẩm | Doanh thu theo tháng | Highlight |
| Doanh thu theo nhóm sản phẩm | Chú giải hướng dẫn KPI | None |

Cấu hình trên là ví dụ định hướng. Ma trận thực tế cần dựa trên mục tiêu của từng trang và khả năng tương tác của các visual cụ thể.

### 4.3. Cấu hình là theo cặp visual

Tương tác không tự động đối xứng.

Ví dụ:

- Chọn khu vực có thể Highlight biểu đồ sản phẩm.
- Chọn sản phẩm có thể Filter biểu đồ khu vực.

Đây là hai cấu hình riêng. Sau khi cấu hình visual A tác động đến visual B, hãy chọn visual B và cấu hình hành vi của nó đối với visual A nếu cần.

Tương tác cũng được cấu hình riêng theo từng visual nguồn và từng visual đích. Thay đổi hành vi cho một nguồn không có nghĩa mọi nguồn khác sẽ dùng cùng hành vi.

## 5. Lựa chọn tương tác phù hợp với từng loại visual

Khả năng Filter và Highlight phụ thuộc vào loại visual nguồn, loại visual đích và dữ liệu mà chúng chia sẻ. Không nên giả định tất cả visual đều có đủ ba lựa chọn.

### 5.1. Biểu đồ cột, thanh, đường và tròn

Với biểu đồ có điểm dữ liệu phân loại:

- Chọn một cột hoặc một nhóm trên biểu đồ nguồn có thể lọc hoặc tô sáng visual đích.
- Chọn một lát của biểu đồ tròn có thể truyền lựa chọn danh mục.
- Chọn một điểm dữ liệu trên biểu đồ đường có thể truyền danh mục hoặc thời điểm, tùy cấu trúc visual.
- Highlight chỉ khả dụng khi cặp visual hỗ trợ biểu diễn phần đóng góp.

Khi không có tùy chọn Highlight, đừng cố tái tạo bằng cách chồng nhiều visual nếu không có lý do rõ ràng. Filter có thể trả lời câu hỏi tốt hơn và đơn giản hơn.

### 5.2. Card, bảng và matrix

Card thường thể hiện một giá trị tổng hợp. Khi nhận filter, card tính lại measure theo filter context mới. Card không phải lúc nào cũng có cách thể hiện vùng được highlight như biểu đồ có nhiều điểm dữ liệu.

Table và matrix thường phản hồi bằng cách lọc dòng hoặc nhóm. Khả năng Highlight phụ thuộc loại visual và cấu trúc dữ liệu; hãy dùng các lựa chọn thực tế Power BI hiển thị trong Edit interactions.

### 5.3. Slicer

Slicer là bộ điều khiển lọc. Slicer thường truyền filter đến các visual khác; không dùng Highlight như cách tô sáng phần đóng góp từ một slicer.

Ví dụ:

- Slicer Year lọc toàn bộ biểu đồ theo năm.
- Slicer Region lọc theo khu vực.
- Người dùng có thể chọn nhiều giá trị nếu slicer cho phép.
- Một visual có thể được đặt None để không chịu tác động của một slicer cụ thể.

Slicer có thể được cấu hình trong Edit interactions giống các visual nguồn khác. Cần kiểm tra tương tác của từng slicer nếu trang có nhiều slicer.

## 6. Cách người dùng chọn và xóa điểm dữ liệu

Tương tác chỉ có ý nghĩa khi người dùng hiểu cách chọn và cách quay về trạng thái tổng quan.

### 6.1. Chọn một điểm dữ liệu

Nhấp vào một cột, lát, điểm hoặc mục chú giải sẽ chọn phần dữ liệu tương ứng. Các visual đích phản hồi theo hành vi Filter, Highlight hoặc None đã cấu hình.

Ví dụ, chọn Miền Bắc trên biểu đồ khu vực sẽ truyền lựa chọn Miền Bắc đến những visual đích được phép phản hồi.

### 6.2. Chọn nhiều điểm

Ở nhiều visual, người dùng có thể giữ Ctrl khi nhấp để chọn thêm điểm dữ liệu. Khi chọn nhiều điểm, filter context truyền đến visual đích là tổ hợp các lựa chọn được hỗ trợ bởi visual nguồn.

Ví dụ:

- Chọn Miền Bắc và Miền Nam để xem hai khu vực cùng lúc.
- Chọn hai nhóm sản phẩm để so sánh đóng góp.
- Chọn nhiều mục trong legend nếu visual hỗ trợ chọn nhiều.

Hành vi chọn nhiều điểm có thể khác nhau theo visual và thiết lập chọn dữ liệu. Hãy kiểm thử trên đúng loại biểu đồ được phát hành.

### 6.3. Xóa lựa chọn

Người dùng có thể nhấp vào vùng trống phù hợp của visual nguồn hoặc dùng thao tác xóa lựa chọn/clear selection nếu giao diện cung cấp. Khi lựa chọn được xóa, các visual đích quay lại trạng thái theo filter context còn lại của trang.

Đừng nhầm xóa lựa chọn trên biểu đồ với xóa bộ lọc của slicer. Hai nguồn filter khác nhau có thể cùng đang áp dụng lên báo cáo.

### 6.4. Giải thích trạng thái đang lọc

Với dashboard có nhiều tương tác, nên cho người dùng biết ngữ cảnh hiện tại:

- Hiển thị tiêu đề động hoặc nhãn lựa chọn hiện tại.
- Giữ slicer quan trọng ở vị trí dễ nhìn.
- Có nút Clear filters hoặc Reset page nếu quy trình báo cáo cần.
- Ghi rõ biểu đồ đang thể hiện tổng thể hay phần được chọn.

Tránh làm người dùng tưởng số liệu toàn công ty khi một lựa chọn visual vẫn đang được giữ.


## 7. Vai trò của relationship trong tương tác giữa các visual

Edit interactions quyết định visual đích phản hồi thế nào. Relationship quyết định filter có thể truyền từ bảng chứa trường đang chọn đến bảng chứa dữ liệu mà visual đích sử dụng hay không.

### 7.1. Mô hình star schema dùng dimension chung

Ví dụ model:

~~~mermaid
flowchart TD
    R["DimRegion"] --> S["FactSales"]
    P["DimProduct"] --> S
    D["DimDate"] --> S
    C["DimChannel"] --> S
    S --> V1["Visual: Sales by Region"]
    S --> V2["Visual: Sales by Category"]
    S --> V3["Visual: Sales by Month"]
    S --> V4["Visual: Sales by Channel"]
~~~

Các dimension dùng chung lọc FactSales. Khi người dùng chọn một Region trên visual nguồn, lựa chọn đó được truyền đến measure doanh thu của visual đích thông qua model.

Measure nền:

~~~dax
Net Sales =
SUM ( FactSales[NetSales] )
~~~

Nếu Region và Product đều có relationship hợp lệ đến FactSales, measure này có thể tính doanh thu theo khu vực, theo sản phẩm hoặc theo giao điểm của hai chiều lọc.

### 7.2. Khi visual không phản hồi

Kiểm tra lần lượt:

- Trường đang chọn thuộc bảng nào?
- Visual đích sử dụng measure từ fact nào?
- Các bảng có relationship phù hợp không?
- Relationship có active không?
- Cardinality có đúng với grain dữ liệu không?
- Khóa dimension có duy nhất và cùng kiểu dữ liệu không?
- Có đường truyền filter nào bị giới hạn hoặc mơ hồ không?

Nếu hai visual dùng các bảng fact không có dimension chung hoặc bridge phù hợp, chọn một điểm trên visual nguồn có thể không lọc được visual đích như mong muốn. Cần thiết kế lại model hoặc chủ động dùng một cơ chế điều hướng khác.

### 7.3. Cross-filter direction không phải Edit interactions

Hai khái niệm cần phân biệt:

| Khái niệm | Phạm vi | Vai trò |
|---|---|---|
| Relationship cross-filter direction | Model | Quy định chiều filter truyền qua relationship |
| Edit interactions | Trang báo cáo | Quy định visual nguồn tác động đến visual đích bằng Filter, Highlight hay None |

Không bật relationship Both chỉ để ép biểu đồ tương tác. Bidirectional filtering có thể tạo đường lọc mơ hồ, ảnh hưởng kết quả measure và hiệu năng. Hãy thiết kế star schema với chiều lọc đơn là mặc định; chỉ dùng Both khi có lý do mô hình hóa và đã kiểm thử.

### 7.4. RLS và tương tác visual

Row-Level Security giới hạn những dòng người dùng được phép xem. Edit interactions không thể mở rộng quyền truy cập hoặc vượt qua RLS. Nếu một visual không có dữ liệu cho người dùng, hãy kiểm tra vai trò bảo mật và phạm vi dữ liệu trước khi kết luận tương tác bị lỗi.

## 8. Measure DAX và filter context khi tương tác

Visual tương tác thường khiến measure được đánh giá lại trong filter context mới. Measure nên được viết theo định nghĩa KPI và để relationship truyền filter tự nhiên.

### 8.1. Measure phản hồi theo lựa chọn

~~~dax
Net Sales =
SUM ( FactSales[NetSales] )

Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )

Average Order Value =
DIVIDE ( [Net Sales], [Order Count] )
~~~

Khi chọn Miền Bắc trên biểu đồ nguồn:

- `[Net Sales]` tính doanh thu Miền Bắc.
- `[Order Count]` đếm đơn hàng trong phạm vi Miền Bắc.
- `[Average Order Value]` tính lại theo doanh thu và số đơn của Miền Bắc.

Measure không cần viết riêng cho từng khu vực nếu model và relationship đã truyền filter đúng.

### 8.2. Measure cố ý bỏ qua một bộ lọc

Có trường hợp muốn giữ một KPI làm mốc toàn công ty, không thay đổi khi chọn khu vực:

~~~dax
Net Sales All Regions =
CALCULATE (
    [Net Sales],
    REMOVEFILTERS ( DimRegion )
)
~~~

Measure này bỏ filter từ DimRegion trong phép tính. Do đó, dù visual nhận lựa chọn Miền Bắc, KPI có thể vẫn hiển thị tổng tất cả khu vực.

Đây là hành vi có chủ đích nếu card dùng làm mốc tham chiếu. Nhưng nếu người dùng mong card phản hồi theo khu vực, việc dùng `REMOVEFILTERS` sẽ làm kết quả có vẻ như tương tác không hoạt động.

Các hàm như `ALL`, `REMOVEFILTERS` và một số cách dùng `ALLSELECTED` có thể thay đổi cách measure phản hồi với lựa chọn. Khi kiểm thử tương tác, đọc cả measure gốc lẫn các hàm điều khiển filter context.

### 8.3. Calculated column không tính lại theo lựa chọn

Calculated column được tính khi model refresh hoặc tính toán lại và lưu giá trị trên từng dòng. Slicer hay click vào biểu đồ không tính lại calculated column.

Measure được đánh giá khi visual truy vấn dữ liệu, vì vậy thường là lựa chọn phù hợp cho KPI cần thay đổi theo tương tác.

Không chuyển một phép tính động thành calculated column chỉ để biểu đồ hiển thị được. Hãy xác định phép tính cần thuộc tính cố định theo dòng hay kết quả tổng hợp theo filter context.

### 8.4. Filter của visual và filter của trang cùng tồn tại

Khi người dùng chọn một điểm dữ liệu, filter do tương tác được kết hợp với các điều kiện đang có như:

- Report-level filter.
- Page-level filter.
- Visual-level filter.
- Slicer selection.
- Filter từ relationship.
- Các filter được measure tạo qua CALCULATE.

Nếu trang đang lọc Year = 2025 và người dùng chọn Miền Bắc, visual đích thường tính trong giao của hai điều kiện đó. Không nên kiểm tra tương tác bằng cách chỉ nhìn một filter riêng lẻ.

## 9. Phân biệt tương tác với slicer đồng bộ, drillthrough và bookmark

Các tính năng này có thể cùng xuất hiện trên dashboard nhưng giải quyết nhu cầu khác nhau.

| Tính năng | Mục đích | Phạm vi |
|---|---|---|
| Edit interactions | Chọn Filter, Highlight hoặc None giữa các visual | Các visual trên cùng trang |
| Slicer | Lọc dữ liệu theo trường do người dùng chọn | Trang hiện tại hoặc nhiều trang nếu đồng bộ |
| Sync slicers | Đồng bộ trạng thái slicer giữa các trang | Những trang được cấu hình đồng bộ |
| Drillthrough | Mở trang chi tiết với ngữ cảnh của điểm dữ liệu được chọn | Chuyển đến trang drillthrough |
| Tooltip page | Hiển thị thông tin bổ sung khi trỏ vào điểm dữ liệu | Popup/tooltip |
| Bookmark | Lưu trạng thái trang, bộ lọc hoặc hiển thị theo cấu hình bookmark | Trạng thái báo cáo được lưu |

### 9.1. Khi nào dùng Edit interactions?

Dùng khi người dùng muốn chọn một điểm dữ liệu và quan sát các biểu đồ khác trên cùng trang thay đổi ngay.

Ví dụ: chọn một khu vực và xem doanh thu theo sản phẩm, tháng, kênh.

### 9.2. Khi nào dùng drillthrough?

Dùng khi người dùng cần đi từ tổng quan đến một trang chi tiết riêng, chẳng hạn từ khu vực Miền Bắc đến danh sách cửa hàng hoặc đơn hàng thuộc khu vực đó.

Drillthrough chuyển ngữ cảnh sang trang đích. Nó không phải là cách thay thế Filter/Highlight trên các biểu đồ cùng trang.

### 9.3. Khi nào dùng Sync slicers?

Dùng khi bộ lọc thời gian hoặc khu vực cần giữ nhất quán khi chuyển giữa trang Tổng quan, Sản phẩm và Tài chính. Sync slicers có thiết lập riêng trong Power BI; nó không tự đồng bộ mọi lựa chọn click trên biểu đồ.

### 9.4. Khi nào dùng bookmark?

Bookmark có thể lưu trạng thái dữ liệu hoặc trạng thái hiển thị tùy cấu hình. Nếu bookmark lưu Data state, việc áp dụng bookmark có thể khôi phục lại lựa chọn filter/slicer đã lưu. Hãy kiểm tra thứ tự tương tác khi thiết kế nút Reset hoặc nút chuyển chế độ xem.

## 10. Nguyên tắc thiết kế trải nghiệm tương tác

Một dashboard tốt cần giúp người dùng hiểu lựa chọn đang tác động đến đâu và vì sao số liệu thay đổi.

### 10.1. Lập ma trận tương tác trước khi cấu hình

Trước khi mở Edit interactions, lập ma trận:

| Nguồn | Đích | Hành vi | Lý do |
|---|---|---|---|
| Region chart | Product chart | Highlight | Xem đóng góp của khu vực trong từng nhóm |
| Region chart | Monthly trend | Filter | Xem xu hướng riêng của khu vực |
| Region chart | Company total card | None | Giữ tổng công ty làm mốc |
| Product chart | Region chart | Filter | Tìm khu vực bán nhóm sản phẩm đã chọn |
| Channel slicer | Các chart doanh thu | Filter | Giới hạn báo cáo theo kênh |
| Date slicer | Các chart doanh thu | Filter | Giới hạn thời gian phân tích |

Ma trận cần nêu rõ vì sao chọn hành vi. Nếu không thể giải thích lý do, hãy xem lại liệu visual đích có thật sự cần tương tác với nguồn đó không.

### 10.2. Giữ KPI tổng thể làm mốc khi cần

Một số trang có thể duy trì card Tổng doanh thu toàn công ty, trong khi các biểu đồ còn lại phản hồi theo lựa chọn. Có hai cách:

- Đặt tương tác từ các visual nguồn đến card là None.
- Dùng measure có chủ đích loại bỏ filter của chiều cần giữ tổng thể.

Chọn một cách dễ hiểu và kiểm thử được. Nếu dùng measure bỏ filter, ghi rõ card thể hiện toàn công ty để người xem không tưởng rằng nó đang phản hồi theo lựa chọn.

### 10.3. Tiêu đề động và trạng thái lựa chọn

Có thể dùng measure tiêu đề để phản ánh lựa chọn:

~~~dax
Selected Region Title =
VAR RegionName =
    SELECTEDVALUE ( DimRegion[RegionName] )
RETURN
    IF (
        ISBLANK ( RegionName ),
        "Doanh thu theo nhóm sản phẩm",
        "Doanh thu theo nhóm sản phẩm - " & RegionName
    )
~~~

Nếu người dùng chọn nhiều khu vực, `SELECTEDVALUE` trả BLANK; tiêu đề mẫu sẽ quay về tên mặc định. Trong báo cáo thật, có thể bổ sung nhãn “Nhiều khu vực” hoặc dùng `CONCATENATEX` nếu cần liệt kê lựa chọn.

Measure tiêu đề này phù hợp nhất khi visual đích nhận lựa chọn dưới dạng Filter. Với Highlight, visual đích giữ bối cảnh tổng thể và biểu diễn riêng phần được tô sáng; không mặc định rằng measure tiêu đề sẽ nhận cùng filter context như một visual bị Filter. Nếu cần hiển thị rõ khu vực đang chọn trong chế độ Highlight, hãy kiểm thử riêng trên visual thực tế hoặc đặt một card trạng thái có tương tác Filter.

### 10.4. Tránh quá nhiều tương tác

Nếu mọi biểu đồ đều tác động đến mọi biểu đồ, người dùng khó hiểu tại sao kết quả thay đổi. Hãy:

- Chỉ bật các tương tác phục vụ một câu hỏi phân tích.
- Dùng None cho visual hướng dẫn, chú giải hoặc KPI cần giữ mốc.
- Hạn chế biểu đồ có quá nhiều danh mục khiến việc chọn điểm khó chính xác.
- Đặt nhãn và tiêu đề rõ ràng.
- Kiểm tra trải nghiệm trên màn hình nhỏ và khi có nhiều slicer.
- Cung cấp cách xóa lựa chọn hoặc đặt lại trang.
## 11. Hiệu năng và khả năng tiếp cận

Tương tác làm Power BI truy vấn lại các visual có liên quan. Một trang có nhiều visual, nhiều lựa chọn lọc và measure phức tạp có thể phản hồi chậm.

### 11.1. Kiểm soát số lượng truy vấn

- Chỉ giữ visual cần thiết cho câu hỏi kinh doanh.
- Hạn chế biểu đồ có hàng trăm hoặc hàng nghìn danh mục có thể chọn.
- Tối ưu measure và relationship trước khi thêm nhiều tương tác.
- Tránh dùng bidirectional relationship chỉ để làm biểu đồ phản hồi.
- Kiểm tra DirectQuery hoặc composite model vì độ trễ nguồn có thể ảnh hưởng thời gian phản hồi.
- Dùng Performance Analyzer trong Power BI Desktop để ghi nhận thời gian cập nhật visual và xác định visual chậm.

Khi một click khiến nhiều visual chạy lại, hãy kiểm tra cả số lượng visual bị tác động và chi phí truy vấn của từng visual.

### 11.2. Thiết kế dễ hiểu và dễ sử dụng

- Không dùng màu sắc làm tín hiệu duy nhất cho phần Highlight; bổ sung chú giải, nhãn hoặc tooltip.
- Giữ độ tương phản đủ rõ giữa phần được tô sáng và phần còn lại.
- Dùng tiêu đề mô tả rõ phạm vi, ví dụ “Doanh thu theo nhóm sản phẩm — Miền Bắc”.
- Đặt slicer và nút xóa bộ lọc ở vị trí dễ tìm.
- Viết alt text cho visual quan trọng để mô tả mục đích và thông tin chính.
- Kiểm tra báo cáo ở độ phân giải khác nhau để bảo đảm biểu tượng tương tác và chú giải không bị che.

Highlight phải làm nổi bật phần đóng góp mà vẫn giữ phần còn lại đủ dễ đọc để so sánh.

## 12. Xử lý sự cố tương tác

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Chọn điểm nhưng visual đích không đổi | Tương tác đang là None | Chọn visual nguồn, bật Edit interactions và kiểm tra biểu tượng tại visual đích |
| Không có lựa chọn Highlight | Cặp visual không hỗ trợ Highlight | Dùng Filter hoặc thiết kế visual đích khác phù hợp |
| Visual đích lọc sai phạm vi | Trường nguồn không có relationship đúng đến fact | Kiểm tra model, khóa và cardinality |
| Card không thay đổi theo khu vực | Measure dùng REMOVEFILTERS hoặc ALL trên Region | Đọc measure và xác định có chủ ý bỏ filter không |
| Slicer thay đổi nhưng một biểu đồ đứng yên | Slicer tương tác với biểu đồ đang là None | Chọn slicer, Edit interactions và kiểm tra biểu đồ đích |
| Chọn một khu vực nhưng số liệu toàn trang vẫn đổi ngoài dự kiến | Nhiều visual nguồn hoặc slicer cùng áp dụng filter | Xóa từng lựa chọn và kiểm tra từng nguồn một |
| Chọn nhiều điểm cho kết quả khác dự kiến | Cách chọn nhiều điểm hoặc logic của visual nguồn | Thử Ctrl+click và kiểm tra trạng thái selection |
| Visual không hiển thị tháng không có dữ liệu | Trục lấy từ fact hoặc chưa bật Show items with no data | Dùng Date dimension làm trục và kiểm tra Date table |
| Highlight có nhưng không thấy rõ | Màu hoặc độ tương phản không đủ | Điều chỉnh theme, màu và chú giải |
| Visual phản hồi chậm | Nhiều truy vấn, measure nặng hoặc DirectQuery chậm | Dùng Performance Analyzer và tối ưu model/measure |

### 12.1. Quy trình khoanh vùng

Khi tương tác không đúng, kiểm tra theo thứ tự:

1. Xóa mọi lựa chọn và slicer tạm thời để bắt đầu từ trạng thái sạch.
2. Chọn đúng một visual nguồn.
3. Kiểm tra Edit interactions cho visual đích.
4. Xác nhận visual nguồn và visual đích có trường/dimension liên quan.
5. Thử một measure đơn giản như tổng doanh thu.
6. Kiểm tra relationship active, cardinality và hướng lọc.
7. Đọc DAX measure để tìm hàm xóa hoặc thay đổi filter context.
8. Thử lại từng filter nguồn một.
9. Dùng Performance Analyzer nếu kết quả đúng nhưng phản hồi chậm.

Thay đổi từng yếu tố một để biết chính xác lớp nào gây ra vấn đề.

## 13. Bài tập thực hành độc lập

Một doanh nghiệp bán lẻ muốn tạo trang tổng quan doanh thu với các visual:

- Biểu đồ cột doanh thu theo Region.
- Biểu đồ thanh doanh thu theo Category.
- Biểu đồ đường doanh thu theo Month.
- Biểu đồ tròn doanh thu theo Channel.
- Card Net Sales toàn công ty.
- Slicer Year và Channel.

Model có DimRegion, DimProduct, DimDate, DimChannel và FactSales. Các dimension có relationship một-nhiều phù hợp đến FactSales.

### 13.1. Dữ liệu mẫu

| Region | Category | Net Sales (triệu VND) |
|---|---|---:|
| Miền Bắc | Điện tử | 120 |
| Miền Bắc | Phụ kiện | 30 |
| Miền Nam | Điện tử | 90 |
| Miền Nam | Phụ kiện | 60 |
| **Tổng** | | **300** |

### 13.2. Yêu cầu

1. Tạo measure Net Sales bằng SUM trên FactSales.
2. Cấu hình chọn Miền Bắc trên biểu đồ Region để Highlight biểu đồ Category.
3. Cấu hình biểu đồ Region để Filter biểu đồ Month.
4. Đặt tương tác từ biểu đồ Region đến card Net Sales toàn công ty là None.
5. Cấu hình biểu đồ Category để Filter biểu đồ Region.
6. Cấu hình slicer Year và Channel để Filter các biểu đồ doanh thu.
7. Kiểm tra lựa chọn một khu vực và lựa chọn nhiều khu vực.
8. Xóa lựa chọn trên biểu đồ và xác nhận các visual quay lại tổng thể.
9. Tạo tiêu đề động cho biểu đồ Category theo Region được chọn.
10. Tạo một measure Net Sales All Regions và giải thích vì sao measure này không thay đổi theo Region.
11. Kiểm tra một visual không hỗ trợ Highlight và chọn hành vi thay thế.
12. Ghi lại ma trận tương tác nguồn–đích và giải thích lý do từng lựa chọn.

### 13.3. Kết quả tự đối chiếu

Khi chọn Miền Bắc:

- Net Sales của Miền Bắc = 150 triệu VND.
- Phần Điện tử được tô sáng = 120 triệu VND.
- Phần Phụ kiện được tô sáng = 30 triệu VND.
- Tổng toàn bộ trên biểu đồ Category vẫn là Điện tử 210 và Phụ kiện 90 nếu dùng Highlight.
- Nếu dùng Filter, biểu đồ Category chỉ còn Điện tử 120 và Phụ kiện 30.
- Card đặt None vẫn giữ Net Sales toàn công ty = 300 triệu VND.

Nếu dùng measure loại bỏ filter Region, measure đó cũng có thể giữ tổng 300 triệu VND ngay cả khi visual nhận filter. Hãy phân biệt hành vi do Edit interactions với hành vi do DAX measure.


## 14. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Chọn visual nguồn trên trang | Chế độ Edit interactions hiển thị các tùy chọn trên visual đích |
| **AC-02** | Cấu hình Filter từ Region đến Category | Category chỉ hiển thị dữ liệu của Region được chọn |
| **AC-03** | Cấu hình Highlight từ Region đến Category | Tổng thể Category vẫn hiện và phần Region được chọn được tô sáng |
| **AC-04** | Cấu hình None từ Region đến card tổng công ty | Card không đổi theo lựa chọn Region |
| **AC-05** | Chọn Miền Bắc | Net Sales của Miền Bắc bằng 150 triệu VND |
| **AC-06** | Highlight Miền Bắc theo Category | Điện tử được tô sáng 120; Phụ kiện 30 |
| **AC-07** | Filter Miền Bắc theo Category | Điện tử 120; Phụ kiện 30 là giá trị hiển thị |
| **AC-08** | Bỏ chọn điểm dữ liệu | Visual đích quay về ngữ cảnh còn lại |
| **AC-09** | Chọn nhiều Region bằng Ctrl+click | Visual đích nhận đúng tập lựa chọn |
| **AC-10** | Chọn một Category để tác động Region | Hành vi đúng theo cấu hình riêng của nguồn Category |
| **AC-11** | Slicer Year thay đổi | Visual được cấu hình Filter cập nhật theo năm |
| **AC-12** | Slicer Channel thay đổi | Visual được cấu hình Filter cập nhật theo kênh |
| **AC-13** | Một visual đích không hỗ trợ Highlight | Chọn Filter hoặc None phù hợp |
| **AC-14** | Hai visual dùng dimension chung | Filter truyền qua relationship đúng |
| **AC-15** | Hai visual không có đường relationship | Phát hiện model không truyền filter như mong muốn |
| **AC-16** | Relationship inactive | Xác định measure cần USERELATIONSHIP hoặc đổi thiết kế |
| **AC-17** | Measure dùng REMOVEFILTERS(Region) | Kết quả bỏ filter Region theo định nghĩa |
| **AC-18** | Measure doanh thu nền | Kết quả phản hồi theo filter context |
| **AC-19** | Calculated column được dùng trong visual | Không kỳ vọng giá trị tính lại khi click |
| **AC-20** | Card giữ tổng toàn công ty | Tiêu đề/nhãn giải thích rõ card không phản hồi theo Region |
| **AC-21** | RLS được bật | Tương tác không làm lộ dữ liệu ngoài phạm vi người dùng |
| **AC-22** | Visual có nhiều danh mục | Chọn điểm và đọc chú giải vẫn rõ ràng |
| **AC-23** | Trang có nhiều visual tương tác | Thời gian phản hồi đạt yêu cầu và không có truy vấn bất thường |
| **AC-24** | Reset page hoặc clear selection | Báo cáo trở lại trạng thái mặc định đã thiết kế |

Mỗi ca kiểm thử nên lưu:

- Phiên bản PBIX hoặc semantic model.
- Trang và visual nguồn/đích.
- Hành vi Filter, Highlight hoặc None.
- Bộ lọc và lựa chọn đang áp dụng.
- Kết quả mong đợi và kết quả thực tế.
- Ảnh chụp hoặc bằng chứng kiểm thử khi cần.
- Trạng thái PASS/FAIL và người xác nhận.

Kiểm tra cả người dùng có quyền đầy đủ và người dùng chịu RLS. Không chỉ kiểm tra một lần ở trạng thái mặc định; cần thử lựa chọn một điểm, nhiều điểm, xóa lựa chọn và kết hợp slicer.

## 15. Checklist trước khi phát hành và ghi nhớ

### 15.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Câu hỏi phân tích** | Mỗi tương tác phục vụ một mục tiêu rõ |
| **Interaction matrix** | Đã xác định nguồn, đích và hành vi |
| **Edit interactions** | Đã cấu hình từng cặp visual cần thiết |
| **Filter** | Dùng khi cần giới hạn dữ liệu của visual đích |
| **Highlight** | Dùng khi cần thấy phần đóng góp trong tổng thể |
| **None** | Dùng khi visual cần giữ ngữ cảnh tham chiếu |
| **Visual support** | Đã kiểm tra loại visual có hỗ trợ hành vi đã chọn |
| **Relationship** | Dimension và fact có relationship đúng, không mơ hồ |
| **DAX measure** | Không vô tình xóa filter cần nhận từ tương tác |
| **Slicer** | Đã kiểm tra tương tác của từng slicer |
| **Selection** | Đã thử một điểm, nhiều điểm và clear selection |
| **State visibility** | Người dùng hiểu bộ lọc và lựa chọn hiện tại |
| **Performance** | Visual phản hồi trong thời gian chấp nhận được |
| **Accessibility** | Highlight không chỉ dựa vào màu, có chú giải và alt text |
| **Security** | RLS vẫn giới hạn dữ liệu theo người dùng |
| **Acceptance tests** | Các ca quan trọng đạt PASS |

### 15.2. Ghi nhớ

Edit interactions cấu hình cách một visual nguồn tác động đến từng visual đích trên cùng trang: Filter giới hạn dữ liệu, Highlight giữ tổng thể và tô sáng phần đóng góp, None giữ visual đích không phản hồi với nguồn đó. Các lựa chọn khả dụng tùy thuộc loại visual.

Relationship trong model quyết định filter có thể truyền qua các bảng hay không; Edit interactions quyết định visual đích phản hồi theo cách nào. Measure được đánh giá lại theo filter context, nhưng các hàm như REMOVEFILTERS hoặc ALL có thể chủ động loại bỏ một phần filter. Calculated column không tính lại theo mỗi lần click.

Hãy lập ma trận nguồn–đích trước khi cấu hình, kiểm thử lựa chọn đơn/nhiều điểm, slicer, xóa lựa chọn, RLS và hiệu năng. Một dashboard tốt phải giúp người dùng nhìn thấy phần dữ liệu đang chọn, hiểu tác động của lựa chọn và quay lại trạng thái tổng quan dễ dàng.

**Chỉ phát hành tương tác khi người dùng có thể dự đoán visual nào thay đổi, thay đổi theo cách nào và vì sao.**


