# Đồng bộ slicer theo trang và kiểm tra trạng thái mặc định

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích cách Sync slicers chia sẻ lựa chọn giữa các trang báo cáo Power BI.
2. Phân biệt trạng thái **Sync** với trạng thái **Visible** của từng trang.
3. Thiết kế một bộ slicer dùng chung cho nhiều trang mà vẫn giữ trải nghiệm điều hướng nhất quán.
4. Thiết lập trạng thái mặc định cho lựa chọn đơn, nhiều lựa chọn và không lọc.
5. Kiểm tra ảnh hưởng của bookmark, page filter, report filter và persistent filters tới lựa chọn slicer.
6. Xây dựng ma trận kiểm thử trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Vì sao cần đồng bộ slicer?

Một báo cáo Power BI có thể có nhiều trang phục vụ các câu hỏi khác nhau:

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Bài học thuộc chương Thiết kế báo cáo Power BI, tập trung vào việc giữ cùng phạm vi lọc khi người dùng chuyển trang và làm rõ trạng thái mặc định của báo cáo.

- Trang Tổng quan: doanh thu, lợi nhuận và số đơn.
- Trang Sản phẩm: doanh thu theo danh mục và sản phẩm.
- Trang Khu vực: kết quả theo tỉnh/thành và cửa hàng.
- Trang Khách hàng: số khách, giá trị đơn và nhóm khách hàng.

Người quản lý có thể chọn năm 2026 và khu vực Miền Nam ở trang Tổng quan, sau đó chuyển sang trang Sản phẩm. Họ thường mong muốn trang mới tiếp tục hiển thị dữ liệu trong cùng phạm vi năm và khu vực.

Nếu mỗi trang có một slicer độc lập, người dùng phải chọn lại bộ lọc nhiều lần. Các trang có thể vô tình hiển thị những phạm vi khác nhau, làm người xem so sánh sai.

**Sync slicers** cho phép một slicer chia sẻ trạng thái lọc với các trang được chọn trong cùng báo cáo. Slicer có thể được hiển thị trên mọi trang được đồng bộ hoặc chỉ hiển thị trên một số trang, trong khi lựa chọn vẫn được áp dụng ở các trang còn lại.

## 2. Hiểu hai trạng thái Sync và Visible

Trong Power BI Desktop, mở **View → Sync slicers** để hiển thị ngăn Sync slicers. Chọn một slicer trên canvas để xem các tùy chọn theo từng trang.

| Trạng thái | Ý nghĩa | Tác động |
|---|---|---|
| **Sync** | Đồng bộ lựa chọn slicer với trang đó | Lựa chọn được chia sẻ và bộ lọc được áp dụng ở trang được đánh dấu |
| **Visible** | Hiển thị slicer trên trang đó | Người dùng nhìn thấy và thao tác slicer trên trang |

Hai trạng thái này độc lập:

- **Sync bật, Visible bật:** lựa chọn được chia sẻ và slicer hiển thị trên trang.
- **Sync bật, Visible tắt:** lựa chọn vẫn được áp dụng nhưng slicer bị ẩn trên trang.
- **Sync tắt:** slicer không chia sẻ trạng thái lựa chọn với trang đó.
- **Sync tắt, Visible bật:** slicer hiển thị nhưng có trạng thái riêng của trang đó.

Đây là điểm quan trọng khi thiết kế giao diện. Ví dụ, slicer Year có thể hiển thị ở trang Tổng quan nhưng ẩn ở trang Chi tiết; trang Chi tiết vẫn nhận bộ lọc năm đã chọn.

### 2.1. Sơ đồ trạng thái

~~~mermaid
flowchart TD
    A[Chọn slicer Year trên trang Tổng quan] --> B{Trang Chi tiết được Sync?}
    B -->|Có| C[Lựa chọn Year được áp dụng ở Chi tiết]
    B -->|Không| D[Chi tiết giữ trạng thái riêng]
    C --> E{Visible ở Chi tiết?}
    E -->|Có| F[Hiện slicer Year để người dùng thao tác]
    E -->|Không| G[Ẩn slicer nhưng bộ lọc vẫn có hiệu lực]
~~~

## 3. Chuẩn bị mô hình trước khi đồng bộ

Sync slicers chỉ chia sẻ lựa chọn của slicer. Nó không thay thế quan hệ dữ liệu hoặc thiết kế filter context.

Ví dụ mô hình bán hàng:

- Date: Date, Year, Month.
- Region: RegionKey, RegionName.
- Product: ProductKey, ProductName, Category.
- Sales: OrderDate, RegionKey, ProductKey, NetSales.

Các dimension Date, Region và Product lọc bảng fact Sales thông qua quan hệ một-nhiều, active và có hướng lọc phù hợp.

Nên lấy trường slicer từ dimension dùng chung:

- Year: Date[Year].
- Region: Region[RegionName].
- Category: Product[Category].

Nếu hai trang dùng hai cột khác nhau, chẳng hạn Sales[RegionName] ở trang này và Region[RegionName] ở trang khác, lựa chọn có thể không tương đương. Hãy chuẩn hóa dimension và dùng cùng trường mô hình cho các slicer cần đồng bộ.

## 4. Tạo slicer và đồng bộ qua các trang

Ví dụ cần đồng bộ Year và Region giữa ba trang Tổng quan, Sản phẩm và Khu vực.

### 4.1. Tạo slicer nguồn

1. Mở trang Tổng quan.
2. Thêm slicer visual.
3. Kéo Date[Year] vào Field.
4. Chọn kiểu hiển thị phù hợp, ví dụ Dropdown hoặc List.
5. Thêm slicer Region[RegionName] và cấu hình tương tự.
6. Đặt trạng thái mặc định ban đầu, ví dụ Year = 2026 và Region = All.

### 4.2. Mở Sync slicers pane

1. Chọn slicer Year trên canvas.
2. Chọn **View → Sync slicers** nếu ngăn này chưa mở.
3. Trong danh sách trang, bật Sync cho Tổng quan, Sản phẩm và Khu vực.
4. Bật Visible ở Tổng quan và tắt Visible ở hai trang còn lại nếu muốn slicer chỉ xuất hiện một lần.
5. Lặp lại cho slicer Region.
6. Chọn từng trang để xác nhận biểu tượng Sync và Visible đúng như thiết kế.

Tên trang trong Sync slicers pane lấy theo tên trang của báo cáo. Khi thêm hoặc đổi tên trang, kiểm tra lại danh sách và trạng thái của các slicer dùng chung.

### 4.3. Kiểm tra kết quả

1. Chọn Year = 2026 trên trang Tổng quan.
2. Chuyển sang trang Sản phẩm.
3. Xác nhận visual chỉ hiển thị dữ liệu năm 2026 dù slicer Year đang ẩn.
4. Chuyển sang trang Khu vực và kiểm tra tương tự.
5. Quay lại Tổng quan, đổi Year sang 2025.
6. Mở lại Sản phẩm và Khu vực để xác nhận lựa chọn mới được áp dụng.

Nếu slicer được Sync nhưng ẩn ở trang đích, người dùng có thể không nhìn thấy nguyên nhân dữ liệu bị giới hạn. Hãy thông báo trạng thái bộ lọc bằng subtitle, dynamic title hoặc một vùng mô tả bộ lọc đang áp dụng.

## 5. Đồng bộ nhiều slicer và tổ chức nhóm lọc

Một báo cáo thường có nhiều slicer:

| Slicer | Trường | Trang hiển thị | Trang đồng bộ |
|---|---|---|---|
| Năm | Date[Year] | Tổng quan | Tổng quan, Sản phẩm, Khu vực |
| Khu vực | Region[RegionName] | Tổng quan | Tổng quan, Sản phẩm, Khu vực |
| Danh mục | Product[Category] | Sản phẩm | Sản phẩm, Tổng quan |
| Cửa hàng | Store[StoreName] | Khu vực | Khu vực |

Mỗi slicer có cấu hình Sync riêng. Không giả định rằng đồng bộ Year sẽ tự động đồng bộ Region hoặc Category.

### 5.1. Slicer chỉ dùng ở một trang

Nếu một bộ lọc chỉ phục vụ phân tích chi tiết tại một trang, để Sync tắt ở các trang khác. Ví dụ Store chỉ dùng trên trang Khu vực, vì vậy không cần đưa lựa chọn Store sang trang Sản phẩm.

### 5.2. Đồng bộ slicer có cùng ý nghĩa

Để tránh lựa chọn khó hiểu:

- Dùng cùng một trường dimension cho slicer cần đồng bộ.
- Dùng cùng quy tắc đơn vị, định dạng và nhãn hiển thị.
- Tránh đồng bộ hai trường chỉ có tên giống nhau nhưng định nghĩa khác nhau.
- Kiểm tra các giá trị BLANK hoặc chưa phân loại có xuất hiện ở tất cả trang hay không.

Nếu hai slicer không đại diện cùng một khái niệm nghiệp vụ, hãy giữ chúng độc lập hoặc thiết kế lại dimension trước khi đồng bộ.

## 6. Thiết kế trạng thái mặc định

Trạng thái mặc định là lựa chọn và bộ lọc mà người dùng thấy khi mở báo cáo ở trạng thái ban đầu được tác giả lưu và phát hành.

Ví dụ mặc định:

- Year = năm gần nhất đã chốt dữ liệu.
- Region = All.
- Category = All.
- Trang mở đầu = Tổng quan.
- Slicer Year và Region đồng bộ sang các trang phân tích liên quan.

Trạng thái mặc định phải được xác định rõ trong yêu cầu báo cáo. Không tự chọn năm hiện tại nếu dữ liệu năm đó chưa đầy đủ hoặc chưa chốt.

### 6.1. Chọn một giá trị mặc định

Với slicer Year:

1. Chọn đúng một năm, ví dụ 2026.
2. Kiểm tra tùy chọn Single select nếu nghiệp vụ yêu cầu chỉ một năm.
3. Tắt Multi-select with CTRL nếu muốn ngăn chọn thêm giá trị bằng phím Ctrl.
4. Đồng bộ slicer Year với các trang cần dùng chung.
5. Lưu báo cáo khi trạng thái mặc định đã được xác nhận.

Các tùy chọn lựa chọn nằm trong Format visual → Slicer settings hoặc Selection, tùy phiên bản và loại slicer.

### 6.2. Mặc định All hoặc không lọc

Nếu người dùng cần xem toàn bộ danh mục hoặc khu vực:

- Xóa lựa chọn cụ thể bằng Clear selections/biểu tượng xóa bộ lọc của slicer.
- Nếu dùng tùy chọn Select all, kiểm tra kết quả trong báo cáo và xác định cách giao diện biểu diễn lựa chọn đó.
- Kiểm tra các page filter và report filter vẫn có thể giới hạn dữ liệu dù slicer đang không lọc.

Không đồng nhất “không lọc slicer” với “không có bất kỳ bộ lọc nào”. Page filter, report filter, visual filter, RLS hoặc bộ lọc từ slicer khác vẫn có thể tác động đến dữ liệu.

### 6.3. Mặc định nhiều giá trị

Nếu nghiệp vụ yêu cầu mặc định nhiều khu vực, chọn các khu vực được phê duyệt, sau đó kiểm tra:

- Slicer có cho phép multi-select.
- Lựa chọn có được Sync sang các trang liên quan.
- Tiêu đề hoặc mô tả có nói rõ phạm vi đang xem.
- Measure không giả định chỉ có một giá trị đang chọn.

Với các measure DAX dùng SELECTEDVALUE, trạng thái nhiều giá trị có thể trả alternateResult hoặc BLANK. Hãy kiểm tra hành vi này nếu báo cáo có tiêu đề động hoặc KPI phụ thuộc một lựa chọn duy nhất.

## 7. Clear selections và khôi phục mặc định

Hai thao tác có ý nghĩa khác nhau:

- **Clear selections trên một slicer:** bỏ lựa chọn của slicer đó trong phạm vi Sync group; các bộ lọc khác vẫn còn.
- **Reset to default trong Power BI Service:** khôi phục trạng thái mặc định được tác giả phát hành, gồm các trạng thái lọc và lựa chọn được lưu trong báo cáo, tùy cấu hình dịch vụ.

Ví dụ, người dùng đang chọn Year = 2026 và Region = North. Nếu xóa lựa chọn Region, Year vẫn có thể giữ 2026. Nếu Reset to default, báo cáo trở về trạng thái mặc định đã lưu, ví dụ Year = 2025 và Region = All.

Khi hướng dẫn người dùng, nêu rõ họ nên xóa một slicer hay khôi phục toàn bộ báo cáo. Không dùng một thao tác thay cho thao tác kia.

## 8. Bookmark có thể thay đổi lựa chọn slicer

Bookmark có thể lưu trạng thái dữ liệu, trạng thái hiển thị và trang báo cáo. Nếu bookmark lưu Data state, nó có thể ghi lại lựa chọn slicer và bộ lọc tại thời điểm tạo/cập nhật bookmark.

Đây là nguyên nhân thường gặp khiến người dùng chuyển trang bằng nút điều hướng rồi thấy slicer bị quay lại lựa chọn cũ.

### 8.1. Bookmark chỉ dùng để điều hướng

Nếu bookmark chỉ cần chuyển trang hoặc ẩn/hiện panel:

1. Mở View → Bookmarks.
2. Chọn bookmark cần chỉnh.
3. Mở menu bookmark và tắt tùy chọn **Data** nếu không muốn bookmark lưu trạng thái bộ lọc/slicer.
4. Giữ Display hoặc Current page theo mục đích điều hướng.
5. Cập nhật bookmark.
6. Thử thay đổi slicer, bấm nút điều hướng và xác nhận lựa chọn vẫn giữ nguyên.

### 8.2. Bookmark dùng để lưu preset

Nếu bookmark được thiết kế để tạo preset như “Toàn quốc”, “Miền Bắc” hoặc “Miền Nam”, Data state có thể được bật có chủ đích.

- Đặt lựa chọn slicer đúng trước khi tạo/cập nhật bookmark.
- Kiểm tra bookmark có áp dụng cho tất cả visual hay chỉ Selected visuals.
- Nếu chỉ muốn preset tác động tới một số slicer, chọn đúng visual và cập nhật bookmark theo phạm vi đó.
- Ghi rõ preset có thay đổi các slicer đồng bộ hay không.

Không dùng bookmark lưu Data state cho nút điều hướng thông thường nếu người dùng mong muốn giữ nguyên lựa chọn đang thao tác.

## 9. Persistent filters trong Power BI Service

Power BI Service có thể ghi nhớ thay đổi bộ lọc của từng người dùng giữa các phiên làm việc nếu persistent filters được bật và tổ chức cho phép.

Điều đó có nghĩa:

- Tác giả phát hành báo cáo với mặc định Year = 2026.
- Người dùng A đổi sang Year = 2025.
- Người dùng A có thể quay lại và tiếp tục thấy Year = 2025 do trạng thái lọc được lưu.
- Người dùng có thể dùng **Reset to default** để trở về trạng thái mặc định được phát hành.

Vì vậy, trạng thái người dùng thấy khi mở báo cáo có thể khác trạng thái tác giả vừa lưu trong Desktop. Khi kiểm thử phát hành:

1. Mở báo cáo trong Power BI Service bằng tài khoản kiểm thử.
2. Kiểm tra trạng thái slicer khi mở lần đầu.
3. Thay đổi lựa chọn và rời báo cáo.
4. Mở lại để xem persistent filters có khôi phục lựa chọn trước không.
5. Dùng Reset to default và xác nhận trạng thái được phát hành trở lại.

Nếu tổ chức yêu cầu mọi lần mở báo cáo đều bắt đầu từ cùng trạng thái, trao đổi với quản trị viên Power BI về thiết lập persistent filters và chính sách lưu bộ lọc của báo cáo. Không kết luận rằng mọi người dùng luôn thấy cùng một mặc định chỉ từ file PBIX.

## 10. Page filter, report filter và RLS

Slicer đồng bộ không phải lớp lọc duy nhất. Kết quả cuối cùng còn phụ thuộc:

- **Visual-level filter:** giới hạn một visual.
- **Page-level filter:** áp dụng cho các visual trên một trang.
- **Report-level filter:** áp dụng cho toàn báo cáo.
- **RLS:** giới hạn dữ liệu theo quyền người dùng ở mô hình ngữ nghĩa.
- **Các slicer khác:** kết hợp điều kiện trong filter context.

Các bộ lọc thường được kết hợp. Ví dụ slicer Region = North nhưng page filter trên trang Sản phẩm là Region = South có thể tạo giao rỗng. Slicer đồng bộ vẫn hoạt động; trang không có dữ liệu vì các điều kiện lọc mâu thuẫn.

Khi một trang hiển thị trống:

1. Kiểm tra slicer đang Sync và trạng thái lựa chọn.
2. Kiểm tra page filter và report filter.
3. Kiểm tra visual interaction và quan hệ giữa các bảng.
4. Kiểm tra RLS bằng đúng tài khoản người dùng.
5. Kiểm tra có giá trị nào không tồn tại trong dimension hoặc bị lọc hết không.

Không dùng Sync slicers để thay thế RLS. Ẩn slicer hoặc ẩn trang không phải biện pháp bảo mật dữ liệu.

## 11. Ma trận kiểm thử đồng bộ và trạng thái mặc định

Ví dụ cấu hình mong muốn:

| Trang | Year Sync | Year Visible | Region Sync | Region Visible |
|---|---|---|---|---|
| Tổng quan | Có | Có | Có | Có |
| Sản phẩm | Có | Không | Có | Không |
| Khu vực | Có | Không | Có | Có |
| Khách hàng | Có | Không | Không | Không |

Ma trận kiểm thử:

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| TC01 | Mở báo cáo ở trạng thái mặc định | Year và Region đúng giá trị mặc định đã công bố |
| TC02 | Đổi Year trên Tổng quan | Year thay đổi trên mọi trang được Sync |
| TC03 | Chuyển sang Sản phẩm | Slicer Year ẩn nhưng dữ liệu vẫn lọc theo Year đã chọn |
| TC04 | Đổi Region trên Khu vực | Region được cập nhật trên Tổng quan và Sản phẩm |
| TC05 | Xóa lựa chọn Region | Chỉ Region được xóa; Year vẫn giữ lựa chọn hiện tại |
| TC06 | Đổi Category trên Sản phẩm | Chỉ các trang được Sync Category nhận lựa chọn đó |
| TC07 | Chuyển trang bằng bookmark điều hướng | Slicer không bị đặt lại nếu bookmark Data đã tắt |
| TC08 | Chọn preset bookmark | Các lựa chọn được lưu trong Data state được áp dụng có chủ đích |
| TC09 | Mở lại báo cáo trong Service | Hành vi persistent filters đúng chính sách tổ chức |
| TC10 | Reset to default | Báo cáo trở về trạng thái mặc định đã phát hành |
| TC11 | Kiểm tra page filter mâu thuẫn | Phát hiện giao lọc rỗng và giải thích được nguyên nhân |
| TC12 | Kiểm tra bằng tài khoản có RLS | Người dùng chỉ thấy dữ liệu được phép truy cập |

## 12. Bài thực hành: đồng bộ bộ lọc cho báo cáo bán hàng

Một báo cáo Power BI có bốn trang:

- Tổng quan: KPI doanh thu, lợi nhuận và số đơn.
- Sản phẩm: doanh thu theo danh mục và sản phẩm.
- Khu vực: doanh thu theo vùng và cửa hàng.
- Khách hàng: số khách và giá trị đơn hàng.

Mô hình có Date, Region, Product, Store, Customer và Sales. Các dimension có quan hệ phù hợp với fact Sales. Nhóm BI thống nhất trạng thái mặc định:

- Year = 2026.
- Region = All.
- Category = All.
- Trang mở đầu = Tổng quan.

Quy tắc đồng bộ:

- Year: Sync trên cả bốn trang; Visible chỉ ở Tổng quan.
- Region: Sync trên Tổng quan, Sản phẩm và Khu vực; Visible ở Tổng quan và Khu vực.
- Category: Sync trên Tổng quan và Sản phẩm; Visible chỉ ở Sản phẩm.
- Store: chỉ dùng ở trang Khu vực; không Sync sang trang khác.

**Yêu cầu:**

1. Tạo các slicer từ trường dimension dùng chung.
2. Cấu hình Sync và Visible theo quy tắc trên.
3. Đặt trạng thái mặc định Year = 2026, Region = All và Category = All.
4. Kiểm tra khi đổi Year ở Tổng quan rồi chuyển qua Sản phẩm và Khách hàng.
5. Kiểm tra khi đổi Region ở Khu vực rồi quay về Tổng quan.
6. Tạo bookmark điều hướng và xác định có cần bật Data hay không.
7. Tạo một bookmark preset Region = North và giải thích khác biệt với bookmark điều hướng.
8. Kiểm tra Reset to default và persistent filters trong Power BI Service.
9. Kiểm tra trường hợp page filter mâu thuẫn với lựa chọn slicer.
10. Ghi lại kết quả kiểm thử cho từng trang.

### Gợi ý tự đối chiếu

- Year được Sync ở bốn trang nên lựa chọn 2026 hoặc năm khác được chia sẻ trên cả bốn trang; ba trang không hiển thị slicer vẫn nhận bộ lọc.
- Region được Sync ở ba trang: Tổng quan, Sản phẩm và Khu vực. Trang Khách hàng không nhận lựa chọn Region từ slicer này.
- Category được Sync giữa Tổng quan và Sản phẩm; slicer hiển thị ở Sản phẩm.
- Store là bộ lọc riêng của Khu vực.
- Bookmark chỉ điều hướng nên tắt Data; bookmark preset cần Data để lưu lựa chọn có chủ đích.
- Clear Region không được xóa lựa chọn Year.
- Reset to default trở về trạng thái phát hành; persistent filters có thể lưu trạng thái riêng của người dùng trước khi reset.
- Slicer ẩn vẫn có thể lọc trang nếu Sync đang bật.

## 13. Checklist trước khi phát hành

### Mô hình và cấu hình slicer

- [ ] Slicer dùng trường từ dimension đúng.
- [ ] Các slicer cần đồng bộ dùng cùng trường và cùng ý nghĩa nghiệp vụ.
- [ ] Đã kiểm tra cột Sync cho từng trang.
- [ ] Đã kiểm tra cột Visible độc lập với Sync.
- [ ] Slicer ẩn vẫn được kiểm tra tác động lọc ở trang đích.
- [ ] Lựa chọn đơn/nhiều lựa chọn và Select all được cấu hình đúng.

### Trạng thái mặc định và điều hướng

- [ ] Giá trị mặc định được chủ báo cáo xác nhận.
- [ ] Đã kiểm tra trạng thái All, một giá trị và nhiều giá trị.
- [ ] Clear selections chỉ xóa đúng slicer cần xóa.
- [ ] Bookmark điều hướng không vô tình ghi đè slicer.
- [ ] Bookmark preset lưu Data state đúng mục đích.
- [ ] Trang mở đầu và thứ tự điều hướng đã được xác nhận.

### Power BI Service và chất lượng dữ liệu

- [ ] Đã kiểm thử persistent filters trong Service.
- [ ] Reset to default khôi phục đúng trạng thái đã phát hành.
- [ ] Page filter và report filter không mâu thuẫn ngoài ý muốn.
- [ ] Đã kiểm tra RLS bằng tài khoản đại diện.
- [ ] Đã kiểm tra trang không có dữ liệu và giải thích được nguyên nhân.
- [ ] Kết quả trên các trang được đối soát trong cùng một phạm vi lọc.

## Ghi nhớ

**Sync chia sẻ lựa chọn; Visible quyết định slicer có xuất hiện trên trang hay không.** Một slicer được Sync nhưng ẩn vẫn có thể lọc dữ liệu của trang. Trạng thái mặc định còn chịu ảnh hưởng của bookmark, page/report filters và persistent filters trong Power BI Service. Hãy dùng trường dimension thống nhất, kiểm tra từng trang và từng đường điều hướng, rồi xác nhận Reset to default trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.
