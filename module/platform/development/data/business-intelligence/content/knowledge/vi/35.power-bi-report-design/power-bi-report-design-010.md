# Kiểm thử bố cục trên thiết bị nhỏ và thứ tự duyệt bằng bàn phím

## 1. Vì sao phải kiểm thử trên màn hình nhỏ và bằng bàn phím?

Một báo cáo Power BI có thể trông rõ ràng trên màn hình máy tính nhưng khó sử dụng trên điện thoại. Visual quá nhỏ, nhãn bị cắt, slicer chiếm nhiều chỗ hoặc người xem phải cuộn ngang để đọc dữ liệu. Người dùng bàn phím cũng có thể gặp khó khăn nếu thứ tự Tab nhảy không hợp lý, focus không nhìn thấy hoặc một visual không thể thao tác mà không dùng chuột.

Thiết kế báo cáo cần đáp ứng hai cách sử dụng:

- **Màn hình nhỏ:** người xem cần đọc nhanh chỉ số, lọc dữ liệu và đi tới phần phân tích quan trọng trên không gian hẹp.
- **Bàn phím và công nghệ hỗ trợ:** người xem cần di chuyển qua các điều khiển theo thứ tự có nghĩa, nhận biết focus và thao tác được với visual mà không phụ thuộc chuột.

Trong Power BI, có hai công việc liên quan nhưng khác nhau:

1. Tạo **mobile layout** (bố cục điện thoại) để sắp xếp lại visual theo màn hình dọc.
2. Thiết lập và kiểm thử **tab order** (thứ tự duyệt bằng phím Tab) để bàn phím và trình đọc màn hình đi qua các thành phần theo trình tự hợp lý.

Một trang mobile layout tốt không tự động bảo đảm thứ tự bàn phím tốt. Ngược lại, tab order đúng cũng không làm một báo cáo desktop tự trở nên dễ đọc trên điện thoại. Cần kiểm tra cả hai.

Bài thuộc chương **Thiết kế báo cáo Power BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của mobile layout trong Power BI.
2. Phân biệt phone layout với thuộc tính responsive của từng visual.
3. Sắp xếp visual theo thứ tự đọc phù hợp với màn hình điện thoại.
4. Ưu tiên KPI, xu hướng, bộ lọc và chi tiết theo nhu cầu người xem.
5. Thiết lập tab order trong Selection pane.
6. Phân biệt thứ tự hiển thị trên canvas với thứ tự focus bằng bàn phím.
7. Kiểm tra thao tác bằng Tab, Shift+Tab, Enter, Space và phím mũi tên.
8. Bổ sung tiêu đề, alt text và nhãn có ý nghĩa cho visual.
9. Kiểm thử trên Power BI Desktop, Service và ứng dụng di động.
10. Lập checklist nghiệm thu bố cục nhỏ và khả năng truy cập.

## 2. Phân biệt mobile layout và responsive visual

Power BI có thể trình bày báo cáo trên điện thoại theo bố cục được thiết kế riêng. Trong Power BI Desktop, người tạo báo cáo có thể chuyển sang chế độ **Mobile layout** để sắp xếp visual trên canvas điện thoại.

Mobile layout cho phép:

- Chọn những visual cần đưa lên trang điện thoại.
- Sắp xếp lại vị trí theo chiều dọc.
- Thay đổi kích thước visual để phù hợp màn hình hẹp.
- Đưa KPI quan trọng lên trước.
- Giữ một luồng đọc từ trên xuống dưới.

Bố cục điện thoại được thiết kế riêng cho việc xem trên thiết bị di động; nó không buộc trang desktop phải có cùng cách sắp xếp.

### 2.1. Phone layout khác với responsive setting

Thuộc tính **Responsive** trong một số visual cho phép visual thích nghi với kích thước vùng chứa, ví dụ thay đổi cách hiển thị hoặc ẩn bớt thành phần khi không gian nhỏ.

Phone layout là một bố cục trang riêng cho ứng dụng Power BI Mobile ở chế độ điện thoại. Nó cho phép tác giả chọn và sắp xếp lại visual theo một cột dọc.

| Nội dung | Mobile/phone layout | Responsive visual |
|---|---|---|
| Phạm vi | Bố cục của trang báo cáo trên điện thoại. | Cách một visual thích nghi với vùng hiển thị. |
| Mục tiêu | Tạo luồng nội dung phù hợp màn hình nhỏ. | Giữ visual có thể đọc khi kích thước thay đổi. |
| Tác động tới desktop layout | Không thay thế bố cục desktop. | Có thể ảnh hưởng cách visual hiển thị ở các kích thước khác nhau. |
| Công việc của tác giả | Chọn, sắp xếp và thay đổi kích thước visual trên phone canvas. | Bật và kiểm tra responsive trên visual được hỗ trợ. |

Không phải mọi loại visual hoặc mọi tính năng đều phản ứng giống nhau khi thu nhỏ. Hãy kiểm tra visual thực tế trong ứng dụng đích thay vì chỉ dựa vào việc bật Responsive.

## 3. Xác định nội dung cần có trên điện thoại

Không nên cố đưa nguyên trang desktop lên màn hình điện thoại. Hãy bắt đầu bằng câu hỏi: người quản lý cần làm gì khi mở báo cáo trên điện thoại?

Ví dụ trang Sales Overview có các phần:

- Doanh thu thuần.
- Tỷ lệ đạt mục tiêu.
- Số đơn hàng.
- Xu hướng doanh thu theo tháng.
- Doanh thu theo cửa hàng.
- Matrix theo ngành hàng và danh mục con.
- Bảng giao dịch chi tiết.

Trên màn hình nhỏ, không nhất thiết tất cả phần này cần cùng mức ưu tiên.

Một thứ tự đọc có thể là:

1. Tên trang và kỳ báo cáo.
2. Bộ lọc quan trọng như thời gian và khu vực.
3. KPI chính: doanh thu và tỷ lệ đạt mục tiêu.
4. Xu hướng doanh thu.
5. So sánh cửa hàng hoặc ngành hàng.
6. Liên kết/drill through tới trang chi tiết nếu cần.

Matrix nhiều cột và bảng giao dịch dài thường phù hợp hơn với trang chi tiết riêng. Nếu vẫn đưa lên điện thoại, hãy kiểm tra khả năng cuộn, đọc nhãn và chọn dòng.

### 3.1. Phân biệt nội dung điều hành và nội dung tra cứu

| Nhu cầu trên điện thoại | Cách tổ chức gợi ý |
|---|---|
| Xem nhanh doanh thu và trạng thái mục tiêu | Card/KPI ở đầu trang. |
| Nhận biết doanh thu đang tăng hay giảm | Line chart đơn giản. |
| So sánh một vài cửa hàng | Bar chart với nhãn dễ đọc. |
| Lọc kỳ và khu vực | Slicer ít lựa chọn, dễ thao tác. |
| Tra cứu giao dịch cụ thể | Drill through sang trang chi tiết. |
| Đọc Matrix nhiều cấp | Rút gọn cột, giữ cấp quan trọng hoặc mở trang riêng. |

Không xóa thông tin quan trọng chỉ để trang trông gọn. Nếu nội dung không phù hợp màn hình nhỏ, đưa người dùng tới trang chi tiết hoặc drill through với nhãn rõ ràng.

## 4. Tạo phone layout trong Power BI Desktop

Các bước cơ bản:

1. Mở báo cáo trong Power BI Desktop.
2. Chọn trang cần tối ưu cho điện thoại.
3. Mở tab **View**.
4. Chọn **Mobile layout** để chuyển sang canvas điện thoại.
5. Trong danh sách visual, chọn visual cần đưa vào bố cục điện thoại.
6. Kéo visual vào phone canvas.
7. Sắp xếp thứ tự từ trên xuống dưới.
8. Điều chỉnh chiều cao và chiều rộng để nhãn, số liệu và thao tác đủ rõ.
9. Lưu báo cáo.
10. Mở báo cáo trong Power BI Service hoặc ứng dụng Power BI Mobile để kiểm tra kết quả thực tế.

Tùy phiên bản Power BI Desktop, tên và vị trí một số điều khiển có thể thay đổi nhẹ. Hãy xác nhận đang chỉnh đúng trang và đúng canvas Mobile layout trước khi di chuyển visual.

### 4.1. Chọn visual có ích cho điện thoại

Không đưa mọi visual từ desktop vào phone layout. Với từng visual, hãy hỏi:

- Người xem có cần thông tin này khi đang di chuyển không?
- Visual có đọc được ở chiều rộng điện thoại không?
- Có thể thay bằng Card hoặc biểu đồ đơn giản hơn không?
- Có thể mở chi tiết qua drill through thay vì hiển thị toàn bộ không?
- Bộ lọc có đủ lớn và dễ chọn bằng cảm ứng không?

Nếu visual không giúp người dùng đưa ra quyết định trên điện thoại, hãy cân nhắc để nó ở trang desktop hoặc trang chi tiết.

### 4.2. Thứ tự dọc và chiều cao

Một trang điện thoại thường có luồng dọc:

~~~text
┌─────────────────────────────┐
│ Sales Overview              │
│ Kỳ báo cáo / Khu vực        │
├─────────────────────────────┤
│ Net Sales                   │
│ 150.000.000 VND             │
├─────────────────────────────┤
│ Sales Attainment            │
│ 103,45%                     │
├─────────────────────────────┤
│ Net Sales Trend             │
│ [Line chart]                │
├─────────────────────────────┤
│ Sales by Store              │
│ [Bar chart]                 │
├─────────────────────────────┤
│ Xem phân tích chi tiết      │
└─────────────────────────────┘
~~~

Đây là sơ đồ minh họa, không phải kích thước chuẩn bắt buộc. Tùy thiết bị và lượng nội dung, người xem có thể cuộn dọc để tiếp tục đọc.

Đặt KPI quan trọng trước, xu hướng và phân tích sau. Tránh đặt visual phụ ở đầu trang chỉ vì nó nằm ở góc trên bên trái của desktop.

## 5. Nguyên tắc thiết kế visual trên màn hình nhỏ

### 5.1. Giữ một cột nội dung dễ quét

Màn hình điện thoại hẹp. Một cột nội dung thường dễ đọc hơn nhiều cột cạnh nhau.

- Đặt các Card theo thứ tự ưu tiên.
- Hạn chế visual có nhiều chuỗi.
- Dùng bar chart cho số nhóm vừa phải.
- Rút ngắn nhãn nhưng vẫn giữ nghĩa.
- Đặt đơn vị ở tiêu đề hoặc nhãn rõ ràng.
- Hạn chế legend dài phải cuộn ngang.

Nếu có nhiều KPI, chọn những KPI cần theo dõi tức thời. Phần còn lại có thể đặt ở trang desktop hoặc trang phân tích.

### 5.2. Kiểm soát chữ và số

Trên điện thoại, người xem thường đọc nhanh. Vì vậy:

- Tiêu đề visual phải ngắn và mô tả đúng chỉ số.
- Không dùng quá nhiều chữ viết tắt nội bộ.
- Định dạng số nhất quán.
- Không hiển thị quá nhiều chữ số thập phân.
- Không rút gọn số mà bỏ đơn vị.
- Đảm bảo chú giải và nhãn trục không bị cắt.

Ví dụ, tiêu đề “Doanh thu thuần theo tháng (triệu VND)” rõ hơn tiêu đề “Sales Trend” nếu người dùng báo cáo chủ yếu là người Việt và cần hiểu ngay đơn vị.

### 5.3. Tránh phụ thuộc vào hover

Điện thoại chủ yếu dùng cảm ứng; người dùng không có con trỏ chuột như desktop. Không đặt thông tin thiết yếu chỉ xuất hiện khi hover.

Nếu tooltip chứa thông tin quan trọng:

- Đưa một phần thông tin chính vào visual hoặc Card.
- Dùng nhãn rõ để người xem hiểu có thể chọn điểm dữ liệu.
- Kiểm tra cách mở tooltip trong ứng dụng di động.
- Không giả định thao tác hover trên desktop sẽ tương đương thao tác chạm trên điện thoại.

### 5.4. Thiết kế cho thao tác chạm

Slicer, nút và vùng chọn cần đủ lớn để người dùng chạm chính xác.

- Tránh đặt nhiều nút nhỏ sát nhau.
- Không đặt slicer dài làm chiếm hết màn hình đầu.
- Ưu tiên dropdown khi danh sách lựa chọn dài.
- Dùng nút xóa bộ lọc hoặc hướng dẫn quay lại khi người dùng có thể đi sâu nhiều cấp.
- Để khoảng trống đủ phân biệt các điều khiển.

Nếu một visual cần thao tác chạm chính xác vào điểm dữ liệu rất nhỏ, hãy thử trên thiết bị thật và cân nhắc một visual thay thế dễ chọn hơn.

## 6. Slicer và bộ lọc trên điện thoại

Slicer trên trang mobile cần hỗ trợ lựa chọn nhanh.

Ví dụ các slicer thường gặp:

- Kỳ báo cáo.
- Khu vực.
- Cửa hàng.
- Ngành hàng.

Không nhất thiết đưa tất cả slicer lên đầu trang. Chỉ giữ bộ lọc quan trọng cho quyết định trên điện thoại; các bộ lọc ít dùng có thể để trong filter pane hoặc trang phân tích chuyên sâu.

### 6.1. Chọn kiểu slicer phù hợp

| Loại lựa chọn | Kiểu slicer gợi ý | Lưu ý |
|---|---|---|
| Một tháng hoặc một kỳ | Dropdown hoặc danh sách ngắn | Hiển thị rõ kỳ đang chọn. |
| Khu vực ít lựa chọn | List hoặc dropdown | Không để danh sách quá dài chiếm màn hình. |
| Nhiều cửa hàng | Dropdown có tìm kiếm nếu phù hợp | Người dùng cần tìm nhanh. |
| Nhiều ngành hàng | Dropdown hoặc list | Kiểm tra vùng chạm và nhãn. |

Kiểu slicer khả dụng và hành vi có thể khác theo phiên bản, loại trường và ứng dụng. Hãy kiểm tra thao tác chọn, xóa và chọn nhiều giá trị trên điện thoại.

### 6.2. Trạng thái bộ lọc phải dễ nhận biết

Người dùng cần biết dashboard đang hiển thị:

- Tất cả cửa hàng hay một cửa hàng?
- Tháng hiện tại hay một khoảng ngày tùy chọn?
- Tất cả ngành hàng hay một ngành hàng?
- Có bộ lọc ẩn từ trang hoặc báo cáo không?

Có thể dùng tiêu đề động hoặc nhãn kỳ/khu vực để nêu phạm vi. Không để một Card doanh thu xuất hiện mà không có dấu hiệu cho biết nó đang bị lọc.

## 7. Kiểm tra responsive của từng visual

Phone layout và Responsive là hai lớp kiểm tra khác nhau. Sau khi sắp xếp visual trên phone canvas, kiểm tra từng visual được hỗ trợ:

1. Chọn visual trên desktop layout.
2. Mở Format pane.
3. Tìm phần General hoặc Properties.
4. Kiểm tra thuộc tính Responsive nếu visual hỗ trợ.
5. Thử thay đổi kích thước visual.
6. Quan sát nhãn, legend, data labels và nội dung có còn đọc được không.
7. Kiểm tra lại trên phone layout và ứng dụng di động.

Responsive có thể làm thay đổi thành phần hiển thị bên trong visual khi không gian giảm. Nó không tự quyết định visual nào quan trọng hoặc thứ tự đọc của toàn trang.

### 7.1. Không nhầm responsive với mobile layout

Ví dụ một line chart được bật Responsive có thể ẩn bớt nhãn hoặc điều chỉnh cách hiển thị khi visual nhỏ. Nhưng nó vẫn có thể nằm ở vị trí cuối trang desktop hoặc có kích thước không phù hợp trong phone layout.

Vì vậy cần kiểm tra:

- Bố cục trang: phone layout.
- Nội dung bên trong visual: responsive.
- Khả năng thao tác: cảm ứng.
- Khả năng truy cập: tab order, focus và screen reader.

## 8. Tab order là gì?

**Tab order** là thứ tự các thành phần tương tác được nhận focus khi người dùng nhấn phím Tab.

Ví dụ trang Sales Overview có:

1. Slicer kỳ báo cáo.
2. Slicer khu vực.
3. Card doanh thu.
4. Card tỷ lệ đạt mục tiêu.
5. Line chart xu hướng.
6. Bar chart theo cửa hàng.
7. Matrix theo ngành hàng.

Một thứ tự bàn phím hợp lý có thể là:

**Kỳ báo cáo → Khu vực → Doanh thu → Tỷ lệ đạt mục tiêu → Xu hướng → Cửa hàng → Matrix**

Người dùng có thể đi từ bộ lọc tới KPI, sau đó đến các phần phân tích theo đúng trình tự đọc.

Thứ tự Tab không nên được để mặc định mà không kiểm tra. Nó có thể không trùng với thứ tự mà người dùng nhìn thấy trên canvas, đặc biệt khi trang có nhiều visual, nút, hình ảnh và nhóm đối tượng.

### 8.1. Tab order khác vị trí trên canvas

Vị trí visual quyết định cách trang được bố trí về mặt thị giác. Tab order quyết định thứ tự focus bằng bàn phím.

Hai thứ tự nên thống nhất về logic:

- Visual ở phần đầu trang thường được duyệt trước.
- Slicer cần dùng để hiểu KPI nên xuất hiện trước hoặc gần KPI.
- Biểu đồ tổng quan được duyệt trước biểu đồ chi tiết.
- Nút điều hướng hoặc drill through nên có vị trí dễ dự đoán.
- Hình trang trí không nên chen vào luồng focus nếu không có chức năng.

Không nên dựa vào tọa độ trái/phải/trên/dưới để suy đoán tab order. Hãy kiểm tra bằng bàn phím.

## 9. Thiết lập tab order trong Selection pane

Trong Power BI Desktop, Selection pane cho phép quản lý đối tượng trên trang và thứ tự duyệt bằng bàn phím.

Quy trình:

1. Mở trang báo cáo cần kiểm tra.
2. Chọn tab **View**.
3. Mở **Selection pane**.
4. Chuyển sang chế độ **Tab order** trong Selection pane nếu giao diện phiên bản đang dùng cung cấp lựa chọn này.
5. Xem danh sách visual và các thành phần tương tác.
6. Sắp xếp thứ tự theo luồng đọc hợp lý.
7. Loại khỏi tab order các đối tượng trang trí không cần focus nếu công cụ cho phép.
8. Lưu báo cáo.
9. Kiểm tra bằng cách nhấn Tab và Shift+Tab trên trang báo cáo.

Các tên điều khiển có thể thay đổi nhẹ giữa các phiên bản Power BI Desktop. Mục tiêu là chỉnh danh sách Tab order trong Selection pane, không chỉ sắp xếp lại thứ tự layer hiển thị.

### 9.1. Ví dụ thứ tự Tab cho trang Sales Overview

| Thứ tự | Thành phần | Vai trò |
|---:|---|---|
| 1 | Slicer kỳ báo cáo | Chọn khoảng thời gian. |
| 2 | Slicer khu vực | Giới hạn vùng phân tích. |
| 3 | Card Net Sales | Đọc doanh thu hiện tại. |
| 4 | Card Sales Attainment | Đọc mức đạt mục tiêu. |
| 5 | Line chart Net Sales Trend | Xem xu hướng. |
| 6 | Bar chart Sales by Store | So sánh cửa hàng. |
| 7 | Matrix Category/Subcategory | Xem phân tích chi tiết. |
| 8 | Nút mở trang giao dịch | Đi tới trang tra cứu. |

Đây là thứ tự mẫu. Nếu trang có nút điều hướng hoặc bộ lọc bổ sung, hãy sắp xếp theo nhiệm vụ thực tế của người dùng.

### 9.2. Đưa thành phần trang trí ra khỏi luồng focus

Một shape dùng làm nền, đường kẻ hoặc hình trang trí thường không cần người dùng bàn phím dừng tại đó. Nếu Selection pane cho phép bỏ đối tượng khỏi tab order, hãy dùng tùy chọn đó.

Không loại một đối tượng khỏi tab order nếu nó có chức năng tương tác như nút, điều khiển hoặc liên kết. Mọi thành phần mà người dùng cần thao tác phải có thể nhận focus và có tên/ý nghĩa rõ ràng.

### 9.3. Đặt tên và alt text có ý nghĩa

Trong Selection pane, tên đối tượng dễ hiểu giúp tác giả quản lý báo cáo. Với người dùng trình đọc màn hình, cần cấu hình title và alt text của visual:

- Tiêu đề nêu rõ nội dung, ví dụ “Doanh thu thuần theo tháng”.
- Alt text mô tả mục đích và thông tin chính của visual.
- Không dùng tên nội bộ như “Chart 12” làm mô tả người dùng.
- Không lặp lại nguyên văn tiêu đề mà không bổ sung ngữ cảnh nếu visual cần giải thích thêm.
- Không đưa toàn bộ số liệu dài vào alt text; người dùng có thể cần truy cập dữ liệu qua Table/Matrix hoặc nội dung thay thế.

## 10. Điều hướng báo cáo bằng bàn phím

Kiểm thử bằng bàn phím trên Power BI Desktop hoặc Power BI Service trong trình duyệt. Không dùng chuột trong lượt kiểm thử này.

Các phím thường dùng:

| Phím | Mục đích kiểm tra |
|---|---|
| Tab | Chuyển focus tới thành phần kế tiếp. |
| Shift+Tab | Quay lại thành phần trước đó. |
| Enter | Kích hoạt hoặc đi vào tương tác với thành phần đang focus, tùy visual. |
| Space | Chọn hoặc bật/tắt một số điều khiển như checkbox hoặc lựa chọn. |
| Phím mũi tên | Di chuyển trong các lựa chọn hoặc điểm dữ liệu của visual đang tương tác, tùy loại visual. |
| Esc | Thoát một số chế độ tương tác hoặc đóng trạng thái đang mở, tùy thành phần. |

Không phải mọi visual đều hỗ trợ cùng một bộ phím. Hãy kiểm tra hướng dẫn bàn phím của visual cụ thể và xác nhận người dùng có thể hoàn thành tác vụ mà không cần chuột.

### 10.1. Kiểm tra focus nhìn thấy được

Khi nhấn Tab:

- Có viền hoặc dấu hiệu focus rõ trên thành phần hiện tại.
- Focus không bị che bởi visual khác.
- Không nhảy tới đối tượng trang trí không cần thiết.
- Không bỏ qua slicer hoặc nút quan trọng.
- Không đi theo thứ tự khó hiểu như từ Matrix xuống slicer ở đầu trang.
- Khi nhấn Shift+Tab, focus quay lại đúng thành phần trước đó.

Nếu người dùng không nhìn thấy focus đang ở đâu, họ có thể thao tác nhầm hoặc mất phương hướng.

### 10.2. Kiểm tra thao tác với slicer

Thử:

1. Nhấn Tab đến slicer.
2. Quan sát focus có hiển thị không.
3. Nhấn Enter hoặc Space để mở/chọn tùy loại slicer.
4. Dùng phím mũi tên hoặc phím được visual hỗ trợ để di chuyển lựa chọn.
5. Xác nhận lựa chọn bằng phím phù hợp.
6. Kiểm tra KPI và biểu đồ thay đổi đúng.
7. Dùng bàn phím để xóa hoặc khôi phục lựa chọn nếu có chức năng đó.

Không giả định tất cả dropdown, list và date slicer có cách thao tác giống nhau. Kiểm tra từng loại được dùng trong báo cáo.

### 10.3. Kiểm tra Table và Matrix

Khi focus vào Table hoặc Matrix:

- Có thể đi vào visual bằng bàn phím.
- Có thể di chuyển giữa các ô theo hướng dẫn của visual.
- Tiêu đề cột và giá trị có thể được hiểu trong ngữ cảnh.
- Subtotal và Grand Total không gây nhầm lẫn.
- Người dùng có cách nhận biết hàng/cột hiện tại.
- Không yêu cầu thao tác kéo chuột để đọc phần dữ liệu thiết yếu.

Nếu Matrix quá rộng, hãy cân nhắc rút gọn số cột, tạo trang chi tiết hoặc cung cấp một Table thay thế phù hợp.

## 11. Screen reader và nội dung thay thế

Tab order giúp xác định thứ tự focus; trình đọc màn hình còn cần thông tin có ý nghĩa để mô tả thành phần.

Kiểm tra:

- Visual có tiêu đề mô tả rõ ràng không?
- Alt text có giải thích mục đích visual không?
- Slicer có tên dễ hiểu không?
- Nút có nhãn hành động cụ thể không?
- Màu sắc có phải cách duy nhất thể hiện trạng thái không?
- Dữ liệu có thể hiểu được khi không nhìn màu hoặc vị trí không?

Ví dụ:

- Không tốt: “Chart 3”.
- Tốt hơn: “Doanh thu thuần theo tháng, từ tháng 1 đến tháng 4 năm 2026”.
- Không tốt: “Button”.
- Tốt hơn: “Mở chi tiết giao dịch của cửa hàng đang chọn”.

### 11.1. Không dùng màu làm tín hiệu duy nhất

Nếu màu xanh biểu thị đạt mục tiêu và màu đỏ biểu thị chưa đạt, cần có nhãn, biểu tượng hoặc giá trị giải thích đi kèm.

Ví dụ:

- “Đạt mục tiêu – 103,45%”.
- “Chưa đạt – 87,20%”.

Điều này giúp người dùng hiểu thông tin khi dùng screen reader, in trắng đen hoặc không phân biệt được một số màu.

### 11.2. Tránh tiêu đề và alt text chung chung

Alt text không nên chỉ nói “biểu đồ cột” mà cần nêu visual đang truyền đạt gì. Tuy nhiên, không nên biến alt text thành một đoạn báo cáo dài chứa mọi con số. Hãy dùng tiêu đề/alt text để định hướng, rồi cung cấp dữ liệu có cấu trúc qua visual hoặc bảng thay thế.

## 12. Kiểm thử riêng trên ứng dụng Power BI Mobile

Sau khi tạo phone layout, mở báo cáo trên ứng dụng Power BI Mobile và kiểm tra bằng thiết bị thật hoặc môi trường thử nghiệm phù hợp.

Kiểm tra:

- Trang có mở đúng phone layout không?
- KPI đầu trang có đọc được không?
- Có cần cuộn dọc để tới nội dung tiếp theo không?
- Không có vùng nội dung thiết yếu bị cắt hoặc nằm ngoài màn hình.
- Slicer có dễ chạm và chọn không?
- Tooltip và thao tác chọn điểm dữ liệu có hoạt động phù hợp không?
- Drill through có mở đúng trang không?
- Bộ lọc có được giữ hoặc xóa theo mong đợi khi chuyển trang không?
- Chữ, số, legend và nhãn trục có đủ rõ trên thiết bị thật không?

### 12.1. Kiểm tra nhiều kích thước và hướng màn hình

Không chỉ thử trên một điện thoại. Nếu người dùng có nhiều loại thiết bị, hãy kiểm tra ít nhất:

- Điện thoại màn hình nhỏ.
- Điện thoại màn hình lớn.
- Máy tính bảng nếu nằm trong phạm vi sử dụng.
- Portrait (dọc) và landscape (ngang) khi ứng dụng/thiết bị hỗ trợ.

Phone layout được thiết kế chủ yếu cho cách xem điện thoại theo chiều dọc. Không giả định cùng một bố cục sẽ tối ưu khi xoay ngang hoặc mở trên máy tính bảng.

### 12.2. Kiểm thử với accessibility trên thiết bị

Trên thiết bị di động, kiểm tra thêm:

- VoiceOver trên iOS hoặc TalkBack trên Android nếu đó là nền tảng người dùng sử dụng.
- Tên và mô tả thành phần có được đọc rõ không.
- Trình tự đọc có theo luồng nội dung hợp lý không.
- Nút, slicer và thao tác điều hướng có thể dùng bằng công nghệ hỗ trợ không.

Tab order trong Power BI Desktop/Service và thao tác đọc trên ứng dụng di động cần được kiểm tra ở đúng môi trường. Không suy luận rằng một lượt test bằng Tab trên desktop đã chứng minh trải nghiệm VoiceOver/TalkBack tốt.

## 13. Quy trình kiểm thử từ đầu đến cuối

Dùng quy trình sau cho mỗi trang cần hỗ trợ thiết bị nhỏ và bàn phím:

1. **Xác định tác vụ:** người dùng cần xem KPI nào, lọc gì và đi tới chi tiết nào.
2. **Chọn nội dung mobile:** chỉ giữ visual cần thiết trên điện thoại.
3. **Tạo phone layout:** sắp xếp visual theo một luồng dọc.
4. **Kiểm tra responsive:** xác minh visual hỗ trợ thay đổi kích thước.
5. **Rà soát nội dung:** tiêu đề, đơn vị, nhãn, legend và trạng thái bộ lọc.
6. **Thiết lập tab order:** sắp xếp focus theo trình tự sử dụng.
7. **Kiểm tra keyboard-only:** dùng Tab, Shift+Tab, Enter, Space, phím mũi tên và Esc phù hợp.
8. **Kiểm tra screen reader:** xác minh title, alt text và nhãn điều khiển.
9. **Kiểm tra mobile app:** thử cuộn, chạm, slicer, tooltip và drill through.
10. **Đối soát số liệu:** xác nhận KPI và filter trả đúng kết quả.
11. **Ghi nhận lỗi:** mô tả thiết bị, trang, visual, bước tái hiện và kết quả mong đợi.
12. **Kiểm tra lại sau sửa:** chạy lại đúng ca đã thất bại và các tương tác liên quan.

### 13.1. Mẫu ghi nhận lỗi

| Trường | Ví dụ |
|---|---|
| Report page | Sales Overview |
| Environment | Power BI Mobile, Android phone |
| View | Portrait |
| Visual | Sales by Store |
| Action | Chọn cửa hàng DN |
| Expected | KPI và xu hướng lọc theo DN |
| Actual | Nhãn cửa hàng bị cắt, khó chạm |
| Severity | Medium |
| Reproduction | Mở trang, cuộn tới biểu đồ, chạm DN |
| Resolution | Tăng chiều cao visual, rút ngắn nhãn, kiểm tra lại |

Một lỗi tab order có thể ghi:

| Trường | Ví dụ |
|---|---|
| Environment | Power BI Service trên trình duyệt |
| Action | Nhấn Tab từ đầu trang |
| Expected | Kỳ báo cáo → Khu vực → KPI → Biểu đồ |
| Actual | Focus đi vào hình trang trí trước slicer |
| Resolution | Điều chỉnh Tab order trong Selection pane |

## 14. Ví dụ nghiệm thu trang Sales Overview

Một trang báo cáo có:

- Slicer kỳ báo cáo.
- Slicer khu vực.
- Card Net Sales.
- Card Sales Attainment.
- Line chart Net Sales Trend.
- Bar chart Sales by Store.
- Matrix Category/Subcategory.
- Nút mở trang chi tiết giao dịch.

Bố cục desktop có thể đặt hai Card cạnh nhau, line chart và bar chart ở hàng tiếp theo, Matrix ở cuối trang.

Bố cục điện thoại nên chuyển thành:

1. Slicer kỳ báo cáo.
2. Slicer khu vực.
3. Card Net Sales.
4. Card Sales Attainment.
5. Line chart Net Sales Trend.
6. Bar chart Sales by Store.
7. Nút mở trang chi tiết.

Matrix có thể được đặt ở trang phân tích riêng nếu có nhiều cột hoặc nhiều cấp cần cuộn ngang.

### 14.1. Thứ tự Tab đề xuất

| Thứ tự | Thành phần | Kiểm tra |
|---:|---|---|
| 1 | Slicer kỳ báo cáo | Có focus, mở và chọn được bằng bàn phím. |
| 2 | Slicer khu vực | Có focus, chọn được và cập nhật visual. |
| 3 | Card Net Sales | Có tên/tiêu đề dễ hiểu, số và đơn vị rõ. |
| 4 | Card Sales Attainment | Có nhãn đạt/chưa đạt, không chỉ dựa vào màu. |
| 5 | Line chart | Có title/alt text, thao tác dữ liệu bằng phím phù hợp. |
| 6 | Bar chart | Nhãn cửa hàng dễ hiểu, có thể điều hướng. |
| 7 | Nút mở chi tiết | Tên nút nêu rõ hành động. |

Nếu có một shape làm nền hoặc đường kẻ, không nên để người dùng phải dừng focus tại đó. Nếu có một nút xóa bộ lọc, nút đó phải có mặt trong tab order và có nhãn hành động rõ.

### 14.2. Điều kiện đạt

Trang chỉ được nghiệm thu khi:

- Phone layout hiển thị được KPI và visual trọng tâm.
- Người xem không phải cuộn ngang để đọc nội dung chính.
- Slicer có thể thao tác bằng cảm ứng.
- Thứ tự Tab đi theo luồng nghiệp vụ.
- Focus nhìn thấy rõ.
- Nút và slicer có thể sử dụng bằng bàn phím.
- Title và alt text có ý nghĩa.
- Dữ liệu và filter vẫn chính xác.
- Trình đọc màn hình có thể nhận biết thành phần quan trọng.
- Các lỗi đã ghi nhận được sửa và kiểm tra lại.

## 15. Lỗi thường gặp khi tối ưu mobile và tab order

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Trang desktop bị thu nhỏ khó đọc trên điện thoại | Chưa tạo phone layout phù hợp. | Tạo Mobile layout và sắp xếp lại visual. |
| Phone layout có quá nhiều visual | Cố đưa toàn bộ desktop content lên điện thoại. | Ưu tiên KPI và phân tích chính; chuyển chi tiết sang trang riêng. |
| Nhãn bị cắt | Visual quá thấp hoặc quá hẹp. | Tăng kích thước, rút gọn nhãn có kiểm soát hoặc chọn visual khác. |
| Visual vẫn khó đọc khi thu nhỏ | Responsive chưa bật hoặc visual không hỗ trợ cách thích nghi mong muốn. | Kiểm tra Responsive và thử visual thay thế. |
| Người dùng phải chạm chính xác vào điểm quá nhỏ | Vùng tương tác chật hoặc visual quá dày. | Tăng kích thước, giảm số thành phần hoặc dùng list/bar dễ chọn hơn. |
| Tab nhảy qua shape trang trí | Đối tượng trang trí còn trong tab order. | Loại khỏi tab order nếu Selection pane hỗ trợ. |
| Tab bỏ qua slicer quan trọng | Tab order chưa được sắp xếp hoặc visual không được đưa vào luồng focus. | Kiểm tra Selection pane và trạng thái tab order. |
| Focus không nhìn thấy | Focus indicator khó nhận ra hoặc bị che. | Kiểm tra visual, nền, viền và môi trường hiển thị. |
| Thứ tự Tab khác luồng đọc | Tab order không khớp trình tự nội dung. | Sắp xếp lại theo nhiệm vụ người dùng. |
| Screen reader đọc “Chart 1” | Thiếu tiêu đề hoặc alt text hữu ích. | Đặt title và alt text mô tả mục đích. |
| Chỉ dùng đỏ/xanh để báo trạng thái | Không có nhãn hoặc biểu tượng thay thế. | Bổ sung text, icon hoặc giá trị. |
| Tooltip không thể truy cập trên điện thoại | Nội dung quan trọng chỉ dựa vào hover. | Đưa thông tin chính vào visual hoặc trang chi tiết. |
| Slicer khó sử dụng trên điện thoại | Danh sách dài, vùng chạm nhỏ hoặc nhiều bộ lọc. | Chọn dropdown/tìm kiếm khi phù hợp và giảm bộ lọc ít dùng. |
| Mobile app khác với Desktop preview | Chưa thử trên thiết bị và ứng dụng thực tế. | Kiểm tra trên Power BI Mobile ở các kích thước mục tiêu. |
| Tab test đạt nhưng VoiceOver/TalkBack chưa đạt | Chưa kiểm tra screen reader trên nền tảng đích. | Thử công nghệ hỗ trợ trên thiết bị thực tế. |

## 16. Bài tập độc lập: nghiệm thu mobile layout và keyboard order

Một doanh nghiệp có trang Sales Overview với các thành phần:

- Slicer kỳ báo cáo.
- Slicer khu vực.
- Card Net Sales.
- Card Sales Attainment.
- Line chart Net Sales Trend.
- Bar chart Sales by Store.
- Matrix Category/Subcategory.
- Nút mở trang chi tiết giao dịch.
- Một shape làm nền trang.

Người dùng phản ánh:

1. Trên điện thoại, trang desktop bị thu nhỏ và nhãn biểu đồ khó đọc.
2. Slicer khu vực nằm dưới nhiều visual nên khó tìm.
3. Khi nhấn Tab, focus đi vào shape trang trí trước slicer.
4. Nút mở chi tiết không có tên mô tả.
5. Card đạt mục tiêu chỉ đổi màu xanh/đỏ, không có nhãn trạng thái.

### 16.1. Yêu cầu

1. Đề xuất thứ tự visual trên phone layout.
2. Xác định visual nào nên chuyển sang trang chi tiết.
3. Đề xuất tab order cho trang Sales Overview.
4. Nêu cách xử lý shape trang trí.
5. Nêu cách đặt tên và alt text cho line chart, bar chart và nút drill through.
6. Liệt kê phím cần dùng để kiểm tra keyboard-only.
7. Nêu cách kiểm tra slicer trên điện thoại.
8. Nêu cách kiểm tra screen reader trên thiết bị di động.
9. Đưa ra ít nhất năm điều kiện nghiệm thu.

### 16.2. Đáp án tự đối chiếu

**Phone layout gợi ý:**

1. Slicer kỳ báo cáo.
2. Slicer khu vực.
3. Card Net Sales.
4. Card Sales Attainment.
5. Line chart Net Sales Trend.
6. Bar chart Sales by Store.
7. Nút mở trang chi tiết.

Matrix Category/Subcategory nên chuyển sang trang phân tích riêng nếu có nhiều cấp hoặc nhiều cột khó đọc trên điện thoại. Nếu Matrix ngắn và vẫn dễ thao tác, có thể giữ nhưng phải kiểm tra thực tế.

**Tab order gợi ý:**

Kỳ báo cáo → Khu vực → Net Sales → Sales Attainment → Net Sales Trend → Sales by Store → Nút mở chi tiết.

Shape trang trí nên được loại khỏi tab order nếu có tùy chọn tương ứng. Không loại nút hoặc slicer có chức năng.

**Tên và alt text:**

- Line chart: “Xu hướng doanh thu thuần theo tháng”.
- Bar chart: “Doanh thu thuần theo cửa hàng, sắp xếp từ cao xuống thấp”.
- Nút: “Mở chi tiết giao dịch của phạm vi đang chọn”.

Card Sales Attainment cần có nhãn như “Đạt mục tiêu – 103,45%” hoặc “Chưa đạt – 87,20%”, không chỉ dùng màu.

**Keyboard-only:**

- Tab và Shift+Tab để di chuyển focus.
- Enter/Space để mở hoặc chọn điều khiển phù hợp.
- Phím mũi tên để di chuyển trong visual khi được hỗ trợ.
- Esc để thoát một số chế độ tương tác.
- Quan sát focus indicator ở mọi bước.

**Kiểm tra mobile:**

- Mở trong Power BI Mobile.
- Thử portrait và landscape nếu có trong phạm vi hỗ trợ.
- Cuộn dọc từ đầu đến cuối.
- Chạm từng slicer, chọn và xóa bộ lọc.
- Kiểm tra nhãn, số liệu, tooltip, drill through.
- Đối chiếu KPI sau khi lọc.

**Screen reader:**

Thử VoiceOver hoặc TalkBack theo thiết bị mục tiêu. Kiểm tra tên trang, tên visual, alt text, slicer, nút và trình tự đọc. Không coi kết quả Tab trên desktop là bằng chứng thay thế.

**Điều kiện nghiệm thu:**

- Phone layout ưu tiên đúng nội dung điều hành.
- Nhãn và đơn vị không bị cắt.
- Không phải cuộn ngang để đọc nội dung chính.
- Slicer dễ thao tác bằng cảm ứng.
- Tab order đi theo luồng nghiệp vụ.
- Focus nhìn thấy rõ.
- Shape trang trí không chiếm lượt focus.
- Nút và visual có tên/alt text phù hợp.
- Trạng thái KPI có text, không chỉ có màu.
- Số liệu và filter đúng trên thiết bị đích.

## 17. Checklist trước khi phát hành

- [ ] Đã xác định các tác vụ người dùng cần thực hiện trên điện thoại.
- [ ] Đã chọn nội dung ưu tiên cho mobile layout.
- [ ] Đã tạo và lưu phone layout cho trang cần hỗ trợ.
- [ ] Visual được sắp xếp theo một luồng đọc dọc.
- [ ] KPI chính xuất hiện trước phần phân tích phụ.
- [ ] Matrix hoặc bảng quá rộng đã được rút gọn hoặc chuyển sang trang chi tiết.
- [ ] Tiêu đề, nhãn, đơn vị và legend dễ đọc trên màn hình nhỏ.
- [ ] Không có thông tin thiết yếu chỉ xuất hiện khi hover.
- [ ] Slicer và nút có vùng chạm đủ dễ sử dụng.
- [ ] Đã kiểm tra Responsive cho visual được hỗ trợ.
- [ ] Đã mở Selection pane và kiểm tra Tab order.
- [ ] Tab order theo trình tự tác vụ, không chỉ theo vị trí tạo visual.
- [ ] Đối tượng trang trí không chiếm focus nếu không cần thiết.
- [ ] Nút và slicer quan trọng có thể nhận focus.
- [ ] Đã kiểm tra Tab và Shift+Tab từ đầu đến cuối trang.
- [ ] Đã kiểm tra Enter, Space và phím mũi tên theo loại visual.
- [ ] Focus indicator nhìn thấy rõ và không bị che.
- [ ] Title và alt text mô tả đúng nội dung visual.
- [ ] Trạng thái không chỉ được thể hiện bằng màu sắc.
- [ ] Đã kiểm tra screen reader trên môi trường mục tiêu.
- [ ] Đã mở báo cáo trong Power BI Mobile trên thiết bị thật hoặc môi trường thử nghiệm.
- [ ] Đã kiểm tra portrait, landscape và kích thước màn hình phù hợp.
- [ ] Đã kiểm tra slicer, cuộn dọc, tooltip và drill through.
- [ ] Đã đối soát số liệu sau các tương tác.
- [ ] Đã ghi nhận, sửa và kiểm thử lại các lỗi truy cập.

## 18. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi thiết kế và kiểm thử báo cáo:

1. [Create phone layouts for Power BI reports](https://learn.microsoft.com/power-bi/create-reports/desktop-create-phone-report) — tạo và sắp xếp bố cục điện thoại trong Power BI Desktop.
2. [Power BI accessibility overview](https://learn.microsoft.com/power-bi/create-reports/desktop-accessibility-overview) — nguyên tắc và tính năng hỗ trợ truy cập.
3. [Keyboard shortcuts in Power BI](https://learn.microsoft.com/power-bi/create-reports/desktop-accessibility-keyboard-shortcuts) — thao tác và điều hướng bằng bàn phím.
4. [Set the tab order of report visuals](https://learn.microsoft.com/power-bi/create-reports/desktop-accessibility-creating-reports) — sắp xếp thứ tự duyệt các visual.
5. [Create reports in Power BI Mobile](https://learn.microsoft.com/power-bi/consumer/mobile/mobile-reports-in-power-bi) — cách báo cáo được sử dụng trên ứng dụng di động.
6. [Responsive visuals in Power BI](https://learn.microsoft.com/power-bi/create-reports/power-bi-visualization-responsive) — điều chỉnh visual theo kích thước vùng hiển thị.
7. [Add alt text to visuals](https://learn.microsoft.com/power-bi/create-reports/desktop-visual-alt-text) — mô tả visual cho công nghệ hỗ trợ.

**Ghi nhớ:** Mobile layout giải quyết cách sắp xếp nội dung trên điện thoại; Responsive giúp một số visual thích nghi với kích thước; Tab order quyết định trình tự focus bằng bàn phím. Hãy kiểm thử ba lớp này riêng biệt rồi kiểm tra lại trong Power BI Mobile và với công nghệ hỗ trợ thực tế. Một báo cáo chỉ sẵn sàng khi người xem có thể đọc nội dung, tìm đúng điều khiển, di chuyển theo trình tự hợp lý và hoàn thành tác vụ bằng phương thức truy cập mà họ sử dụng.
