# Đặt hành vi khi bỏ lựa chọn và xử lý trạng thái không có dữ liệu

## 1. Vì sao cần định nghĩa hành vi khi bỏ lựa chọn?

Trong dashboard Tableau, người xem thường chọn một mark trên biểu đồ để lọc các worksheet khác. Ví dụ, họ nhấp Region = North trên biểu đồ doanh thu; các KPI, bảng sản phẩm và biểu đồ xu hướng cùng chuyển sang phạm vi North. Sau khi đọc xong, họ bỏ chọn mark đó. Dashboard cần có một hành vi rõ ràng: quay lại toàn bộ dữ liệu, giữ nguyên bộ lọc hiện tại hay chủ động hiển thị trạng thái trống.

Nếu không thiết kế trước, người xem có thể tưởng dữ liệu bị mất, dashboard lỗi hoặc bộ lọc không hoạt động. Việc bàn giao dashboard vì vậy phải mô tả cả trạng thái bình thường, trạng thái đang chọn, hành vi khi bỏ chọn và trạng thái không có dữ liệu.

Trong chương **Bàn giao dashboard Tableau** của module **BUSINESS_INTELLIGENCE**, bài này hướng dẫn cấu hình Filter Action, chọn hành vi khi clear selection, phân biệt không có dữ liệu với doanh thu bằng 0 hoặc NULL, thiết kế empty state và lập checklist kiểm thử trước khi bàn giao.

Sau bài học, bạn có thể:

- Mô tả vòng đời của một lựa chọn trên dashboard.
- Cấu hình Filter Action với source sheet, target sheet và field mapping.
- Chọn đúng một trong ba hành vi khi bỏ lựa chọn: Show all values, Exclude all values hoặc Keep filtered values.
- Phân biệt clear selection với xóa filter card, Exclude mark và reset toàn dashboard.
- Nhận diện no data, zero, NULL, data unavailable và dữ liệu bị giới hạn bởi quyền.
- Thiết kế thông báo không có dữ liệu có hướng dẫn hành động.
- Kiểm thử hành vi trên các trạng thái chọn một, chọn nhiều, bỏ chọn và không có kết quả.

## 2. Tình huống dashboard bán hàng

Dashboard mẫu có bốn worksheet:

| Worksheet | Vai trò | Nội dung |
|---|---|---|
| Region Sales | Nguồn tương tác | Doanh thu theo khu vực |
| KPI Summary | Đích lọc | Doanh thu, đơn hàng, biên lợi nhuận |
| Product Detail | Đích lọc | Doanh thu theo sản phẩm |
| Monthly Trend | Đích lọc | Doanh thu theo tháng |

Dữ liệu minh họa:

| Region | Product | Sales (nghìn VND) |
|---|---|---:|
| North | A | 400 |
| North | B | 300 |
| South | C | 200 |
| South | D | 80 |
| Central | E | 20 |
| **Tổng** | | **1.000** |

Nếu người xem chọn North, dashboard truyền Region = North đến ba worksheet đích. Tổng doanh thu ở phạm vi North là 700 nghìn VND. Khi người xem bỏ lựa chọn North, dashboard phải thực hiện đúng hành vi đã được thống nhất.

### 2.1. Mô tả trạng thái người dùng

| Trạng thái | Điều người xem vừa làm | Điều dashboard cần quyết định |
|---|---|---|
| Default | Mở dashboard, chưa chọn mark | Hiển thị phạm vi mặc định |
| Selected | Chọn một vùng | Lọc các worksheet đích theo vùng |
| Multi-selected | Chọn nhiều vùng | Lọc theo tập vùng đã chọn |
| Cleared | Bỏ chọn mark nguồn | Khôi phục, giữ hoặc làm trống kết quả theo cấu hình |
| No match | Bộ lọc hợp lệ nhưng không có dòng phù hợp | Hiển thị empty state rõ nghĩa |
| Reset | Chủ động đặt lại bộ lọc | Trở về trạng thái mặc định được công bố |

Clear selection và Reset là hai thao tác khác nhau. Clear selection xử lý lựa chọn đang điều khiển một action; Reset là hành động đưa nhiều bộ lọc hoặc trạng thái dashboard về điểm bắt đầu đã định nghĩa.

## 3. Tạo Filter Action trong Tableau

Ví dụ cần dùng Region Sales làm nguồn và KPI Summary, Product Detail, Monthly Trend làm đích.

1. Mở dashboard trong Tableau Desktop.
2. Chọn **Dashboard → Actions**.
3. Chọn **Add Action → Filter**.
4. Đặt tên dễ hiểu, ví dụ **FA_Region_to_Dashboard**.
5. Trong Source Sheets, chọn Region Sales.
6. Trong Target Sheets, chọn KPI Summary, Product Detail và Monthly Trend.
7. Chọn Run action on = **Select** để action chạy khi người xem chọn mark.
8. Trong Target Filters, chọn All Fields nếu các trường ghép tương ứng và cùng ý nghĩa; nếu không, chọn Selected Fields và ánh xạ rõ Region nguồn sang Region đích.
9. Chọn hành vi trong phần **Clearing the selection will**.
10. Lưu action và thử chọn/bỏ chọn một mark.

### 3.1. Chọn source và target đúng

Source sheet là worksheet nhận thao tác của người dùng. Target sheet là các worksheet nhận bộ lọc từ action. Không chọn một worksheet làm target nếu nó không nên thay đổi theo lựa chọn đó.

Ví dụ:

| Source field | Target field | Ý nghĩa |
|---|---|---|
| Region Sales.Region | KPI Summary.Region | Lọc KPI theo vùng |
| Region Sales.Region | Product Detail.Region | Lọc bảng sản phẩm theo vùng |
| Region Sales.Region | Monthly Trend.Region | Lọc xu hướng theo vùng |

Nếu tên trường giống nhau nhưng ý nghĩa hoặc cấp dữ liệu khác nhau, không nên dùng All Fields một cách máy móc. Dùng Selected Fields để ánh xạ đúng cặp trường.

### 3.2. Chọn Run action on

| Tùy chọn | Khi nào chạy | Phù hợp khi |
|---|---|---|
| Select | Người dùng nhấp chọn mark | Hành động lọc có chủ đích, dễ dự đoán |
| Hover | Con trỏ đi qua mark | Khám phá nhanh, không cần nhấp |
| Menu | Người dùng chọn action từ menu mark | Muốn người dùng chủ động gọi hành động |

Với dashboard quản trị, Select thường là lựa chọn dễ bàn giao nhất vì người xem chủ động tạo và bỏ lựa chọn. Hover có thể khiến dashboard thay đổi liên tục khi rê chuột; chỉ dùng khi đó là trải nghiệm mong muốn và đã kiểm thử kỹ.

## 4. Ba hành vi khi bỏ lựa chọn

Trong Filter Action, Tableau cung cấp ba lựa chọn ở phần **Clearing the selection will**. Đây là quyết định quan trọng nhất của bài học.

| Lựa chọn | Hành vi khi bỏ chọn mark nguồn | Khi phù hợp |
|---|---|---|
| Show all values | Xóa bộ lọc do action tạo và hiển thị lại toàn bộ giá trị trong phạm vi các filter khác | Dashboard tổng quan cần quay về trạng thái rộng sau khi bỏ chọn |
| Exclude all values | Không còn giá trị nào được truyền tới target; worksheet đích trống | Cần yêu cầu người dùng phải chọn một mark trước khi xem chi tiết |
| Keep filtered values | Giữ bộ lọc từ lựa chọn trước đó dù người dùng đã bỏ chọn mark nguồn | Muốn giữ kết quả đang xem trong khi bỏ highlight/lựa chọn ở source |

Ba lựa chọn không có lựa chọn nào luôn đúng. Phải chọn theo mục đích của dashboard và mô tả rõ trong tài liệu bàn giao.

## 5. Show all values — quay lại toàn bộ dữ liệu

Đây là hành vi thường phù hợp với dashboard tổng quan. Khi người xem chọn North, các worksheet đích chỉ hiển thị North. Khi họ bỏ chọn North, action filter được gỡ và các worksheet đích hiển thị lại mọi vùng trong phạm vi các filter khác.

Với dữ liệu mẫu:

| Trạng thái | KPI Sales | Product Detail |
|---|---:|---|
| Chưa chọn vùng | 1.000 | A, B, C, D, E |
| Chọn North | 700 | A, B |
| Bỏ chọn North | 1.000 | A, B, C, D, E |

### 5.1. Khi nên dùng

- Dashboard bắt đầu bằng toàn cảnh và người xem chọn vùng để đi sâu.
- Bỏ lựa chọn được hiểu là kết thúc lần khám phá hiện tại.
- Các worksheet đích luôn cần hiển thị một bức tranh tổng hợp khi không có lựa chọn cụ thể.
- Người dùng không cần giữ kết quả cũ sau khi bỏ mark.

### 5.2. Điểm cần kiểm tra

Show all values chỉ gỡ bộ lọc của action tương ứng. Các filter khác như Date, Channel, Category, data source filter, context filter và RLS vẫn có thể giới hạn dữ liệu. Vì vậy, “Show all values” không có nghĩa là bỏ mọi filter trên dashboard.

Tên nút hoặc hướng dẫn nên nói rõ phạm vi: “Bỏ chọn vùng để xem tất cả vùng” thay vì “Xóa toàn bộ bộ lọc”.

## 6. Exclude all values — làm trống worksheet đích

Với Exclude all values, khi người dùng bỏ lựa chọn ở source, action truyền một tập giá trị rỗng tới target. Các worksheet đích không còn mark phù hợp để hiển thị.

Với dữ liệu mẫu:

| Trạng thái | KPI Sales | Product Detail |
|---|---:|---|
| Chưa chọn vùng | 1.000 | A, B, C, D, E |
| Chọn North | 700 | A, B |
| Bỏ chọn North | Không có mark | Trống |

### 6.1. Khi nên dùng

- Worksheet đích chỉ có ý nghĩa khi người xem chọn một đối tượng nguồn.
- Cần tránh hiển thị bảng chi tiết quá rộng trước khi có lựa chọn.
- Dashboard có quy trình “chọn vùng trước, xem chi tiết sau”.
- Người xem cần nhận biết rõ rằng chưa có đối tượng được chọn.

### 6.2. Rủi ro khi không có empty state

Nếu target trống hoàn toàn, người xem có thể nghĩ dữ liệu lỗi hoặc refresh thất bại. Khi dùng Exclude all values, nên có một vùng hướng dẫn độc lập:

**Chưa có khu vực được chọn.** Hãy chọn một vùng trên biểu đồ để xem KPI và chi tiết tương ứng.

Vùng hướng dẫn cần tiếp tục hiển thị khi target worksheet không có mark. Không đặt thông báo đó bên trong chính worksheet bị làm trống bởi action filter nếu không có cơ chế giữ lại mark trạng thái.

## 7. Keep filtered values — giữ kết quả sau khi bỏ chọn

Keep filtered values giữ lại bộ lọc do lựa chọn gần nhất tạo ra. Người dùng có thể bỏ trạng thái chọn/highlight ở source nhưng target vẫn giữ phạm vi dữ liệu đã lọc.

Với dữ liệu mẫu:

| Trạng thái | KPI Sales | Product Detail |
|---|---:|---|
| Chưa chọn vùng | 1.000 | A, B, C, D, E |
| Chọn North | 700 | A, B |
| Bỏ chọn North | 700 | A, B |

### 7.1. Khi nên dùng

- Người xem cần giữ kết quả trong khi chuyển sự chú ý sang worksheet khác.
- Việc bỏ highlight không có nghĩa là bỏ ngữ cảnh phân tích.
- Dashboard dùng lựa chọn nguồn như một cách đặt phạm vi làm việc tạm thời.
- Có nút hoặc cách rõ ràng để xóa bộ lọc đang được giữ lại.

### 7.2. Rủi ro và cách giảm nhầm lẫn

Người xem có thể tưởng dashboard không phản hồi khi họ bỏ chọn nhưng dữ liệu vẫn giữ nguyên. Để giảm nhầm lẫn:

- Hiển thị nhãn trạng thái, ví dụ **Đang lọc: North**.
- Giữ tên vùng đã chọn trong tiêu đề hoặc subtitle của target.
- Cung cấp nút “Xóa lựa chọn đang giữ” hoặc nút Reset phù hợp.
- Mô tả trong tooltip/hướng dẫn rằng bỏ highlight không xóa action filter.

Không dùng Keep filtered values nếu người dùng kỳ vọng bỏ chọn sẽ quay về toàn cảnh.

## 8. So sánh ba lựa chọn trên cùng một luồng

~~~mermaid
flowchart TD
    A["Dashboard mặc định: tất cả vùng"] --> B["Chọn Region = North"]
    B --> C["Target chỉ còn North"]
    C --> D{"Bỏ lựa chọn ở source"}
    D --> E["Show all values"]
    D --> F["Exclude all values"]
    D --> G["Keep filtered values"]
    E --> H["Target trở lại tất cả vùng"]
    F --> I["Target không có mark"]
    G --> J["Target tiếp tục lọc North"]
~~~

| Câu hỏi bàn giao | Show all values | Exclude all values | Keep filtered values |
|---|---|---|---|
| Bỏ chọn xong target có dữ liệu? | Có, tất cả giá trị trong phạm vi filter còn lại | Không có mark phù hợp | Có, giữ kết quả đã lọc |
| Có cần thông báo riêng? | Thường không, nhưng nên hiển thị filter hiện hành | Có, cần empty state | Nên có nhãn filter đang được giữ |
| Có cần nút reset? | Có thể cần cho các filter khác | Nên có nếu target cần quay lại mặc định | Nên có để bỏ filter đang giữ |
| Rủi ro chính | Người dùng tưởng mọi filter đã bị xóa | Trang trống bị hiểu là lỗi | Người dùng không biết filter vẫn còn |

## 9. Clear selection khác gì các thao tác khác?

Các thao tác sau thường bị gọi chung là “xóa bộ lọc” nhưng không giống nhau:

| Thao tác | Tác động |
|---|---|
| Clear selection của Filter Action | Áp dụng một trong ba quy tắc Show all/Exclude all/Keep filtered values cho action đó |
| Xóa lựa chọn mark | Bỏ mark đang chọn trong worksheet nguồn |
| Xóa filter card | Xóa hoặc bỏ lựa chọn trên một filter card cụ thể |
| Exclude mark | Loại giá trị/mark được chọn khỏi phạm vi view theo thao tác Exclude |
| Clear Highlight | Bỏ nhấn mạnh trực quan; không nhất thiết xóa filter action |
| Reset dashboard / Revert | Trở lại trạng thái đã lưu hoặc trạng thái mặc định theo cơ chế được thiết kế |

Khi hướng dẫn người dùng, dùng đúng tên thao tác. “Bỏ chọn mark” không đồng nghĩa “xóa mọi bộ lọc”.

## 10. Phân loại trạng thái không có dữ liệu

Một worksheet trống có thể xuất phát từ nhiều nguyên nhân. Không nên hiển thị cùng một thông báo cho mọi trường hợp.

| Trạng thái | Ý nghĩa | Cách diễn đạt phù hợp |
|---|---|---|
| No selection | Người dùng chưa chọn đối tượng, trong khi thiết kế yêu cầu phải chọn | Chưa có lựa chọn. Hãy chọn một vùng để xem chi tiết. |
| No matching records | Các filter hợp lệ nhưng không có dòng dữ liệu khớp | Không có giao dịch phù hợp với bộ lọc hiện tại. |
| Zero value | Có bản ghi, phép tính hợp lệ và tổng bằng 0 | Có dữ liệu; giá trị trong kỳ bằng 0. |
| NULL / missing measure | Bản ghi tồn tại nhưng chỉ tiêu chưa có giá trị | Chưa có giá trị doanh thu cho phạm vi này. |
| Data unavailable | Nguồn chưa tải, refresh lỗi hoặc kết nối không sẵn sàng | Dữ liệu hiện chưa khả dụng. Kiểm tra thời điểm cập nhật hoặc liên hệ hỗ trợ. |
| Restricted by access | Người dùng không có bản ghi trong phạm vi RLS/quyền được cấp | Không có dữ liệu trong phạm vi truy cập của bạn. |

Phân biệt những trạng thái này giúp người dùng biết nên chọn lại bộ lọc, chờ dữ liệu, kiểm tra nghiệp vụ hay liên hệ quản trị viên.

## 11. Phân biệt 0, NULL và không có mark

Ba trường hợp này có ý nghĩa khác nhau:

- **0:** có bản ghi hoặc phép tính hợp lệ, kết quả số học bằng 0.
- **NULL:** giá trị không có, không xác định hoặc chưa được ghi nhận.
- **Không có mark:** không có dòng dữ liệu nào để Tableau tạo mark trong view sau các filter/action hiện hành.

Ví dụ calculated field để phân loại khi mark tồn tại:

~~~tableau
IF ISNULL(SUM([Sales])) THEN
    "Chưa có giá trị"
ELSEIF SUM([Sales]) = 0 THEN
    "Có dữ liệu, doanh thu bằng 0"
ELSE
    "Có dữ liệu"
END
~~~

Phép tính này chỉ được đánh giá ở nơi Tableau có mark/ngữ cảnh để tính. Nếu filter action loại hết dữ liệu và worksheet không còn mark, calculated field không tự tạo ra một dòng “Không có dữ liệu”. Đây là giới hạn quan trọng khi thiết kế empty state tự động.

### 11.1. Khi nào dùng ZN hoặc IFNULL?

Với một dimension member vẫn tồn tại trong domain nhưng không có giao dịch, có thể dùng:

~~~tableau
ZN(SUM([Sales]))
~~~

hoặc:

~~~tableau
IFNULL(SUM([Sales]), 0)
~~~

Các biểu thức này thay NULL của measure bằng 0. Chúng không tự tạo mark nếu không có dimension member hoặc toàn bộ domain đã bị filter loại bỏ. Chỉ chuyển NULL thành 0 khi nghiệp vụ xác nhận “không có giao dịch” được hiểu là doanh thu bằng 0; không dùng để che lỗi tải dữ liệu hoặc giá trị chưa được cập nhật.

### 11.2. Giữ domain khi cần hiển thị giá trị bằng 0

Nếu cần hiển thị tất cả vùng hoặc tất cả tháng, kể cả vùng/tháng không có giao dịch:

1. Dùng dimension chuẩn có đầy đủ Region hoặc Date.
2. Bảo đảm model/relationship cho phép giữ dimension member dù fact không có dòng khớp.
3. Dùng Show Empty Rows/Columns hoặc cơ chế domain completion phù hợp với view.
4. Dùng ZN/IFNULL cho measure nếu quy tắc nghiệp vụ coi không có giao dịch là 0.
5. Kiểm tra lại filter trên dimension và fact; filter fact có thể loại mark rỗng khỏi view.

Đây là cách thể hiện “có danh mục nhưng chưa phát sinh giao dịch”. Nó khác với trường hợp người dùng lọc một tập không có bất kỳ dòng nào và cả view không còn mark.

## 12. Thiết kế empty state có hướng dẫn

Khi target sheet bị làm trống bởi Exclude all values hoặc không có bản ghi phù hợp, dashboard nên giải thích:

1. **Điều gì đang xảy ra:** chưa chọn vùng, hoặc không có giao dịch phù hợp.
2. **Phạm vi hiện tại:** kỳ, vùng, kênh và các filter đang áp dụng nếu xác định được.
3. **Hành động tiếp theo:** chọn một vùng, mở rộng kỳ, xóa filter hoặc quay lại Tổng quan.
4. **Nơi nhận hỗ trợ:** chủ sở hữu dashboard hoặc kênh hỗ trợ nếu nghi ngờ lỗi dữ liệu.

Ví dụ thông báo:

~~~text
CHƯA CÓ KHU VỰC ĐƯỢC CHỌN
Chọn một vùng trên biểu đồ Region Sales để xem KPI,
sản phẩm và xu hướng tương ứng.

[Quay lại Tổng quan]
~~~

Ví dụ khi filter hợp lệ nhưng không có dòng:

~~~text
KHÔNG CÓ GIAO DỊCH PHÙ HỢP
Không tìm thấy dữ liệu cho kỳ và bộ lọc hiện tại.
Hãy mở rộng khoảng thời gian hoặc xóa một bộ lọc.
~~~

Tránh thông báo chung chung như “No data” nếu có thể cho biết nguyên nhân và hành động kế tiếp.

### 12.1. Đặt thông báo ở vùng không bị action làm trống

Nếu worksheet đích bị Exclude all values, đặt hướng dẫn ở một Text object hoặc container độc lập không nhận Filter Action. Không đặt thông báo trong chính worksheet target đã bị lọc thành rỗng.

Nếu cần tự động ẩn/hiện vùng thông báo, có thể thiết kế một status worksheet hoặc vùng có Dynamic Zone Visibility. Cần một nguồn trạng thái/parameter/scaffold vẫn tồn tại khi fact không có mark; kiểm tra rằng filter action không lọc mất chính vùng điều khiển trạng thái.

Không giả định một calculated field trên fact sẽ hiển thị được thông báo khi fact đã bị lọc hết. Khi không còn mark, Tableau không có mark để vẽ văn bản từ phép tính đó.

### 12.2. Trạng thái không có dữ liệu tự động

Để tạo empty state tự động, cần thiết kế ngay từ data model và interaction:

- Một domain/scaffold hoặc bảng điều khiển trạng thái có thể tồn tại độc lập với tập fact đang bị lọc.
- Một cách truyền lựa chọn tới trạng thái, chẳng hạn parameter action hoặc cấu trúc tính toán phù hợp.
- Một Boolean/parameter điều khiển vùng thông báo nếu dùng Dynamic Zone Visibility.
- Một đường quay lại trạng thái có dữ liệu.

Với dashboard đơn giản, text hướng dẫn luôn hiển thị có thể đáng tin cậy hơn một cơ chế động phức tạp. Chỉ triển khai trạng thái tự động khi đã kiểm thử các trường hợp không có dòng, NULL và quyền truy cập.

## 13. Thiết kế hành vi cho từng kiểu dashboard

| Kiểu dashboard | Clear selection gợi ý | Xử lý no data |
|---|---|---|
| Executive overview | Show all values | Quay lại toàn cảnh; giữ thông tin filter khác và thời điểm cập nhật |
| Phân tích theo vùng | Show all values hoặc Keep filtered values tùy quy trình | Hiển thị vùng/kỳ hiện hành và cách bỏ filter |
| Chi tiết theo lựa chọn | Exclude all values | Hiển thị hướng dẫn chọn mark nguồn |
| Dashboard khám phá | Keep filtered values nếu cần giữ ngữ cảnh | Hiển thị nhãn filter đang được giữ và nút reset |
| Báo cáo giám sát vận hành | Show all values | Phân biệt không có sự kiện với nguồn dữ liệu chưa cập nhật |

Không sao chép cùng một cấu hình cho mọi dashboard. Hãy xác định hành vi mong đợi từ người dùng và nhiệm vụ họ cần hoàn thành.

## 14. Ma trận kiểm thử trước khi bàn giao

Dùng dashboard Region Sales và ba worksheet đích trong mục 2:

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| T01 — Default | Mở dashboard, chưa chọn vùng | KPI Sales = 1.000; đủ 5 sản phẩm |
| T02 — Select North | Chọn North | KPI Sales = 700; Product Detail có A và B |
| T03 — Show all | Bỏ chọn North với Show all values | KPI Sales trở lại 1.000; đủ 5 sản phẩm |
| T04 — Exclude all | Bỏ chọn North với Exclude all values | Worksheet đích không có mark; hướng dẫn độc lập vẫn hiển thị |
| T05 — Keep filtered | Bỏ chọn North với Keep filtered values | Target vẫn Sales = 700; trạng thái đang lọc North được nhận biết |
| T06 — Multi-select | Chọn North và South | Target có Sales = 980 |
| T07 — Clear multi-select | Bỏ toàn bộ lựa chọn | Kết quả đúng với clear behavior đã cấu hình |
| T08 — Other filter | Chọn North rồi lọc Date/Channel | Clear action không xóa filter Date/Channel |
| T09 — No matching records | Chọn phạm vi không có giao dịch | Hiển thị thông báo không có bản ghi phù hợp |
| T10 — Zero measure | Tạo nhóm có bản ghi nhưng tổng Sales = 0 | Hiển thị 0, không gắn nhãn không có dữ liệu |
| T11 — NULL measure | Có bản ghi nhưng Sales NULL | Hiển thị trạng thái thiếu giá trị theo quy tắc |
| T12 — Access scope | Dùng tài khoản có RLS giới hạn | Thông báo không tiết lộ dữ liệu ngoài phạm vi quyền |
| T13 — Reset | Nhấn nút reset đã bàn giao | Trở về trạng thái mặc định được mô tả |
| T14 — Reopen | Đóng/mở lại dashboard | Hành vi trạng thái lưu và filter mặc định đúng mong đợi |

Với T06, North + South có doanh thu 700 + 280 = 980. Các kết quả phải được đối chiếu với cùng một tập dữ liệu và cùng filter ngoài action.

## 15. Bản mô tả bàn giao và checklist

Trước khi giao dashboard cho nhóm sử dụng, ghi rõ từng action:

| Thuộc tính | Giá trị mẫu |
|---|---|
| Action name | FA_Region_to_Dashboard |
| Action type | Filter |
| Source sheet | Region Sales |
| Target sheets | KPI Summary, Product Detail, Monthly Trend |
| Run action on | Select |
| Field mapping | Region → Region |
| Clearing selection | Show all values |
| Default state | Tất cả vùng trong phạm vi filter khác |
| No-data behavior | Hiển thị hướng dẫn chọn vùng hoặc mở rộng filter |
| Owner | Chủ sở hữu dashboard |

Checklist:

- [ ] Đã ghi rõ source sheet và target sheets.
- [ ] Đã kiểm tra field mapping và grain của trường truyền.
- [ ] Đã chọn Run action on phù hợp: Select, Hover hoặc Menu.
- [ ] Đã chọn và ghi lại Show all values, Exclude all values hoặc Keep filtered values.
- [ ] Đã kiểm tra bỏ một lựa chọn và bỏ nhiều lựa chọn.
- [ ] Đã phân biệt clear selection với xóa filter card và reset dashboard.
- [ ] Đã xác nhận filter khác vẫn hoạt động sau khi clear action.
- [ ] Đã phân biệt zero, NULL, no matching records và data unavailable.
- [ ] Đã đặt empty-state message ở vùng không bị action làm trống.
- [ ] Đã kiểm tra RLS và tránh tiết lộ dữ liệu ngoài phạm vi quyền.
- [ ] Đã kiểm tra nút reset, trạng thái lưu và hành vi khi mở lại dashboard.
- [ ] Đã bàn giao mô tả hành vi, người sở hữu và kênh hỗ trợ.

Hành vi khi bỏ lựa chọn là một phần của hợp đồng tương tác giữa dashboard và người dùng. Show all values đưa target về toàn bộ dữ liệu trong các filter còn lại; Exclude all values làm target trống; Keep filtered values giữ phạm vi đã chọn. Khi không có dữ liệu, cần phân biệt chưa chọn, không có bản ghi, giá trị bằng 0, NULL, lỗi nguồn và giới hạn quyền. Thiết kế empty state ở vùng vẫn tồn tại khi target trống, mô tả rõ hành động tiếp theo và kiểm thử từng trạng thái trước khi bàn giao.
