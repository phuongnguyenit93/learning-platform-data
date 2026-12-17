# Xuất bản và kiểm tra liên kết tới đúng mô hình ngữ nghĩa

## 1. Mục tiêu của việc xuất bản đúng mô hình

Một báo cáo Power BI có thể hiển thị đúng trong Power BI Desktop nhưng khi đưa lên Power BI Service lại liên kết tới sai mô hình ngữ nghĩa, dùng nhầm bản dữ liệu cũ hoặc không có quyền truy cập mô hình nguồn. Khi đó người xem có thể thấy số liệu khác với bản đã kiểm tra, không refresh được hoặc không dùng được các measure và bảng mong đợi.

**Mô hình ngữ nghĩa (semantic model)** là lớp dữ liệu phục vụ báo cáo trong Power BI. Nó chứa bảng, quan hệ, measure, vai trò bảo mật và thông tin kết nối nguồn. Báo cáo (report) sử dụng mô hình ngữ nghĩa để truy vấn dữ liệu và hiển thị visual.

Trong **BUSINESS_INTELLIGENCE**, hệ thống báo cáo phải chuẩn hóa chỉ số, kiểm tra số liệu và tổ chức cập nhật để hỗ trợ quyết định kinh doanh. Bài học thuộc chương **Power BI Service và phân quyền**, tập trung xuất bản báo cáo vào đúng workspace, xác minh báo cáo đang dùng đúng semantic model và kiểm tra quyền, thông tin xác thực cùng trạng thái refresh.

Sau bài học, người học có thể:

1. Phân biệt report, semantic model và file PBIX.
2. Phân biệt PBIX có mô hình dữ liệu riêng với thin report kết nối mô hình đã có.
3. Chọn đúng workspace khi publish từ Power BI Desktop.
4. Kiểm tra report và semantic model sau khi xuất bản.
5. Dùng Lineage view để xác minh quan hệ phụ thuộc giữa report và model.
6. Đối chiếu một chỉ số kiểm soát để phát hiện kết nối nhầm model.
7. Hiểu Read permission, Build permission và workspace roles ở mức cần thiết cho công việc.
8. Kiểm tra credentials, gateway và refresh history sau khi publish.

## 2. Phân biệt PBIX, report và semantic model

Ba thành phần thường đi cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Chứa gì | Vai trò |
| --- | --- | --- |
| PBIX | File làm việc Power BI Desktop; có thể chứa report và mô hình dữ liệu hoặc kết nối tới model từ xa | Dùng để phát triển và xuất bản |
| Report | Trang, visual, slicer, bookmark và cách trình bày dữ liệu | Giúp người dùng phân tích |
| Semantic model | Bảng, quan hệ, measure, metadata và cấu hình bảo mật | Cung cấp dữ liệu và logic tính toán cho report |

Trong Power BI Service, report và semantic model là các mục riêng trong workspace. Tên của chúng có thể giống tên file PBIX, nhưng không nên dựa vào tên file để kết luận report đang kết nối đúng model.

### 2.1. PBIX có mô hình dữ liệu riêng (Import hoặc DirectQuery)

Khi PBIX chứa mô hình dữ liệu riêng và được publish, Power BI thường tạo hoặc cập nhật hai mục trong workspace:

- Một semantic model tương ứng với mô hình trong PBIX.
- Một report sử dụng semantic model đó.

Với Import, dữ liệu được nạp vào semantic model và cần refresh theo lịch hoặc thao tác thủ công để cập nhật. Với DirectQuery, truy vấn được gửi tới nguồn dữ liệu khi report cần dữ liệu; cấu hình kết nối và quyền truy cập nguồn vẫn rất quan trọng.

### 2.2. Thin report kết nối semantic model có sẵn

Thin report là report được tạo trong Power BI Desktop bằng cách kết nối tới một semantic model đã có trong Power BI Service. Report dùng bảng và measure của model nguồn, còn phần trình bày được phát triển trong PBIX.

Khi publish thin report, workspace nhận report mới; semantic model nguồn vẫn là model đã có. Report cần giữ liên kết tới đúng model đã chọn lúc kết nối.

| Trường hợp | Kết quả publish thường thấy |
| --- | --- |
| PBIX có mô hình dữ liệu riêng | Report và semantic model được tạo/cập nhật |
| PBIX là thin report kết nối model có sẵn | Report được publish và dùng model nguồn đã kết nối |

Nếu thêm local model vào kết nối tới semantic model từ xa để tạo composite model, cấu trúc publish có thể phức tạp hơn thin report thuần. Bài này tập trung vào hai trường hợp cơ bản ở trên.

## 3. Chuẩn bị mô hình mẫu trước khi publish

Tình huống: nhóm BI chuẩn bị báo cáo bán hàng cho workspace dùng chung `BI - Shared`. Semantic model chuẩn cần dùng có tên `SalesCore`. Mục tiêu là publish report và xác minh report sử dụng đúng model này.

Tạo bảng FactSales trong Power BI Desktop:

```csv
OrderID,OrderDate,RegionCode,ChannelCode,NetSalesVND
ORD-001,2026-01-03,BAC,WEB,450000
ORD-002,2026-01-04,NAM,STORE,700000
ORD-003,2026-01-05,BAC,WEB,0
ORD-004,2026-01-06,TRUNG,WEB,520000
ORD-005,2026-01-07,BAC,STORE,300000
ORD-006,2026-01-08,NAM,WEB,620000
```

Mỗi dòng là một giao dịch. `NetSalesVND` là doanh thu thuần VND; giá trị 0 ở ORD-003 là hợp lệ.

### 3.1. Tạo measure kiểm soát

Tạo measure:

```dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
```

```dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
```

Kết quả kiểm soát của bộ dữ liệu:

| Phạm vi | Doanh thu |
| --- | ---: |
| Tất cả giao dịch | **2.590.000 VND** |
| BAC | 750.000 VND |
| NAM | 1.320.000 VND |
| TRUNG | 520.000 VND |
| WEB | 1.590.000 VND |
| STORE | 1.000.000 VND |

`Order Count` phải bằng 6. Dùng các giá trị này làm dấu kiểm tra sau khi publish và sau khi refresh.

### 3.2. Kiểm tra model trong Desktop

Trước khi publish:

1. Kiểm tra tên bảng và cột được dùng trong report.
2. Xác nhận kiểu dữ liệu ngày, mã và doanh thu.
3. Kiểm tra quan hệ giữa dimension và fact nếu mô hình có dimension riêng.
4. Đặt tên measure rõ nghĩa, định dạng tiền tệ và đơn vị.
5. Thử Card `[Net Sales]` và Card `[Order Count]`; kết quả phải lần lượt là 2.590.000 VND và 6.
6. Lưu PBIX vào thư mục dự án có quản lý phiên bản.

Nếu PBIX đang kết nối một semantic model có sẵn, xác minh tên model và workspace nguồn trước khi tiếp tục. Không tạo một model mới có tên gần giống chỉ để làm report chạy được.

## 4. Publish PBIX có mô hình dữ liệu riêng

### 4.1. Chọn đúng workspace

Trong Power BI Desktop:

1. Lưu PBIX.
2. Chọn **Home → Publish** (hoặc **File → Publish → Publish to Power BI** tùy phiên bản).
3. Đăng nhập đúng tài khoản tổ chức nếu được yêu cầu.
4. Trong danh sách đích, chọn workspace `BI - Shared` đã được nhóm thống nhất.
5. Xác nhận publish và chờ quá trình tải hoàn tất.
6. Khi Power BI thông báo thành công, chọn mở report trong Power BI Service nếu có nút tương ứng.

Không chọn My workspace nếu nội dung thuộc quy trình báo cáo dùng chung của nhóm. Workspace đích quyết định nơi lưu report và semantic model được publish.

### 4.2. Kiểm tra kết quả publish

Mở workspace `BI - Shared` trong Power BI Service. Với PBIX có mô hình dữ liệu riêng, kiểm tra danh sách nội dung:

- Có report bán hàng vừa publish.
- Có semantic model tương ứng.
- Tên report và tên model đúng quy ước nhóm.
- Ngày cập nhật hoặc thông tin mục vừa tạo phù hợp với lần publish.

Nếu chỉ thấy report mà không thấy semantic model mới, hãy xác minh PBIX có phải thin report kết nối model hiện có hay không. Đây có thể là kết quả đúng với thin report.

### 4.3. Khi publish yêu cầu thay thế nội dung hiện có

Nếu workspace đã có report hoặc semantic model trùng tên, Power BI có thể yêu cầu xác nhận cập nhật/thay thế nội dung. Trước khi xác nhận:

1. Kiểm tra workspace và tên semantic model đích.
2. Xác nhận đó đúng là model mà report hiện tại cần cập nhật.
3. Kiểm tra các report khác có thể đang phụ thuộc model này.
4. Xác nhận thay đổi schema, measure hoặc quan hệ có thể ảnh hưởng downstream.
5. Chỉ thay thế khi đã có quyền và quy trình phát hành cho phép.

Không chọn Replace chỉ vì tên model giống nhau. Hai model cùng tên ở hai workspace khác nhau vẫn là hai đối tượng khác nhau.

## 5. Publish thin report và giữ liên kết tới model có sẵn

### 5.1. Kết nối tới semantic model trong Desktop

Để tạo thin report:

1. Mở Power BI Desktop.
2. Chọn **Home → Get data → Power BI semantic models** (tên mục có thể hiển thị là Power BI datasets ở phiên bản cũ).
3. Chọn đúng workspace chứa model.
4. Chọn semantic model `SalesCore`.
5. Kết nối và kiểm tra danh sách bảng, measure xuất hiện trong Fields/Data pane.
6. Tạo report bằng các trường và measure của model nguồn.

Nếu có nhiều model tên gần giống, kiểm tra workspace và người sở hữu model; không chọn chỉ dựa trên tên hiển thị.

### 5.2. Publish thin report

1. Lưu PBIX của report.
2. Chọn **Home → Publish**.
3. Chọn workspace đích, ví dụ `BI - Shared` hoặc workspace report được chỉ định.
4. Chờ publish hoàn tất.
5. Mở report trong Service và kiểm tra nó xuất hiện trong workspace đích.

Với thin report thuần, semantic model nguồn không được tạo lại từ PBIX này. Report tiếp tục truy vấn model đã chọn trong bước kết nối. Nếu publish report sang workspace khác với workspace chứa model, cần đảm bảo người dùng và report có quyền truy cập phù hợp tới semantic model nguồn.

## 6. Xác minh liên kết bằng Lineage view

Lineage view trong Power BI Service giúp xem các mục nội dung có quan hệ phụ thuộc. Đây là bước trực quan để kiểm tra report đang sử dụng semantic model nào.

### 6.1. Mở Lineage view

1. Mở workspace chứa report trong Power BI Service.
2. Chọn **Lineage view** trong workspace view.
3. Tìm node report vừa publish.
4. Theo dõi đường liên kết upstream từ report tới semantic model.
5. Chọn node semantic model để xác nhận tên và workspace của model nguồn.
6. Nếu có nguồn dữ liệu phía sau model, xem tiếp các dependency được hiển thị.

Đối với thin report, lineage cần thể hiện report phụ thuộc semantic model có sẵn. Đối với PBIX có model riêng, report thường nối tới semantic model được publish cùng lần.

### 6.2. Những gì cần ghi nhận

| Hạng mục | Bằng chứng cần kiểm tra |
| --- | --- |
| Report | Đúng tên report vừa publish |
| Semantic model | Đúng tên model dự kiến |
| Workspace của model | Đúng workspace nguồn, đặc biệt khi report và model ở hai workspace khác nhau |
| Quan hệ phụ thuộc | Có đường nối từ report tới model cần dùng |
| Nguồn dữ liệu | Đúng nguồn hoặc gateway/connection được nhóm phê duyệt |

Lineage view xác nhận dependency trong Service, nhưng không thay thế kiểm tra số liệu. Một report có thể nối đúng model nhưng measure hoặc filter của report vẫn sai.

### 6.3. Khi có nhiều model tên gần giống

Nếu workspace có `SalesCore`, `SalesCore-Test` và `SalesCore-Legacy`, cần xác nhận chính xác:

- Tên semantic model đầy đủ.
- Workspace chứa model.
- Owner hoặc nhóm chịu trách nhiệm.
- Thông tin refresh gần nhất.
- Các bảng và measure dự kiến có trong model.

Ghi lại workspace cùng tên model trong biên bản phát hành. Không chỉ ghi “đã nối SalesCore” nếu có nhiều bản cùng tên ở những workspace khác nhau.

## 7. Kiểm tra report đang dùng đúng model

Lineage là một bằng chứng quan trọng, nhưng nên kết hợp kiểm tra model và số liệu:

1. Mở report trong Service.
2. Kiểm tra visual dùng các measure dự kiến, ví dụ `[Net Sales]` và `[Order Count]`.
3. So kết quả Card với số kiểm soát trước publish: 2.590.000 VND và 6 giao dịch khi không có filter.
4. Chọn vùng BAC; doanh thu phải là 750.000 VND.
5. Chọn kênh WEB; doanh thu phải là 1.590.000 VND.
6. Xóa các filter thử nghiệm và xác nhận tổng quay về 2.590.000 VND.
7. Quay lại Lineage view để xác nhận node semantic model không phải model thử nghiệm hoặc bản cũ.

Nếu report có các measure khác tên nhưng cùng ý nghĩa, hãy đối chiếu định nghĩa KPI và tên measure trong model thay vì chỉ so tên visual.

### 7.1. Tạo trang kiểm tra phát hành

Có thể tạo một trang ẩn hoặc trang kiểm soát dành cho nhóm phát triển với:

- Card `[Net Sales]`.
- Card `[Order Count]`.
- Bảng theo RegionCode và doanh thu.
- Bảng theo ChannelCode và doanh thu.
- Nhãn phiên bản model hoặc ngày dữ liệu được xác nhận nếu tổ chức có quy ước.

Trang kiểm tra giúp phát hiện report nối nhầm model, dùng sai filter mặc định hoặc dữ liệu chưa refresh. Nếu ẩn trang, cần có hướng dẫn nội bộ để người chịu trách nhiệm biết cách mở lại khi kiểm tra.

## 8. Quyền truy cập cần có

### 8.1. Workspace roles

Workspace role xác định người dùng có thể làm gì trong workspace:

| Vai trò | Mục đích tổng quát |
| --- | --- |
| Admin | Quản trị workspace, quyền truy cập và nội dung |
| Member | Cộng tác và quản lý nội dung ở phạm vi rộng |
| Contributor | Tạo và chỉnh sửa nội dung trong workspace theo quyền được cấp |
| Viewer | Xem nội dung được chia sẻ trong workspace |

Người cần publish nội dung vào workspace thường phải có vai trò Contributor, Member hoặc Admin. Viewer là vai trò xem; không dùng Viewer để kỳ vọng publish hoặc chỉnh sửa report.

Chỉ cấp vai trò phù hợp với nhiệm vụ. Không cấp Admin chỉ để người dùng có thể xem report hoặc refresh dữ liệu.

### 8.2. Read permission và Build permission trên semantic model

- **Read:** cho phép người dùng truy cập/đọc semantic model theo quyền được cấp, phục vụ xem report.
- **Build:** cho phép tạo nội dung mới dựa trên semantic model, ví dụ tạo report khác hoặc dùng Analyze in Excel trong phạm vi được hỗ trợ.

Người chỉ cần xem report thường không cần Build. Người tạo thin report từ model dùng chung cần quyền Build trên model nguồn, ngoài quyền cần thiết để publish report vào workspace đích.

Build không đồng nghĩa quyền chỉnh sửa định nghĩa semantic model hoặc quyền quản trị workspace. Cấp quyền theo nguyên tắc tối thiểu cần thiết.

### 8.3. Khi report và semantic model ở hai workspace

Một thin report có thể nằm trong workspace báo cáo, trong khi semantic model nằm ở workspace dữ liệu dùng chung. Khi đó:

1. Người phát triển cần quyền truy cập và Build trên semantic model nguồn để tạo report.
2. Report cần được publish vào workspace đích mà người phát triển có quyền publish.
3. Người xem report cần được cấp quyền xem report và quyền cần thiết trên semantic model nguồn theo cách chia sẻ của tổ chức.
4. Kiểm thử bằng tài khoản người xem thực tế để xác nhận report không chỉ chạy với quyền của người phát triển.

## 9. Credentials, gateway và refresh sau khi publish

Đường liên kết report → semantic model có thể đúng nhưng dữ liệu vẫn không cập nhật nếu model thiếu credentials hoặc gateway.

### 9.1. Kiểm tra thông tin kết nối

Trong workspace, mở phần cài đặt của semantic model:

1. Xác định các data source được model sử dụng.
2. Kiểm tra credentials đã được cấu hình và còn hiệu lực.
3. Với nguồn tại chỗ cần gateway, xác nhận gateway phù hợp đang online và mapping đúng nguồn.
4. Với nguồn cloud, kiểm tra phương thức xác thực và quyền truy cập.
5. Xác nhận owner hoặc nhóm vận hành chịu trách nhiệm khi credentials hết hạn.

Tên menu cài đặt có thể thay đổi theo phiên bản Power BI Service và quyền người dùng.

### 9.2. Kiểm tra refresh history

Với semantic model Import:

1. Mở semantic model trong workspace.
2. Mở Refresh history.
3. Kiểm tra lần refresh gần nhất có trạng thái thành công.
4. Nếu thất bại, đọc thông báo lỗi, thời điểm và nguồn liên quan.
5. Sau khi sửa credentials/gateway hoặc nguồn, chạy refresh lại theo quy trình.

Với DirectQuery, dữ liệu được truy vấn từ nguồn khi report chạy; không có chu kỳ nạp dữ liệu Import giống cách trên. Tuy vậy vẫn cần kiểm tra credentials, gateway, quyền nguồn và độ sẵn sàng của hệ thống.

Refresh thành công chỉ chứng minh thao tác cập nhật model đã hoàn tất; nó không tự chứng minh report đang liên kết đúng semantic model. Cần kết hợp Lineage view và đối chiếu KPI.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Report hiển thị dữ liệu khác Desktop | Publish nhầm workspace/model hoặc filter mặc định khác | Kiểm tra workspace, lineage và filter state |
| Có report nhưng không thấy model mới | PBIX là thin report hoặc model nằm ở workspace khác | Kiểm tra loại PBIX và lineage dependency |
| Report không có bảng/measure mong đợi | Thin report kết nối nhầm model | Xác minh model nguồn trong Lineage view và kết nối Desktop |
| Publish bị từ chối | Không có quyền publish vào workspace | Kiểm tra workspace role và tài khoản đang đăng nhập |
| Người xem mở report nhưng gặp lỗi quyền | Thiếu Read permission hoặc quyền truy cập model nguồn | Kiểm tra quyền report và semantic model |
| Không tạo được report mới từ model | Thiếu Build permission | Kiểm tra quyền Build trên semantic model |
| Refresh thất bại sau publish | Credentials hết hạn, gateway offline hoặc nguồn thay đổi | Mở refresh history và cài đặt data source |
| Nhiều model trùng tên | Chọn nhầm workspace hoặc bản thử nghiệm | Đối chiếu tên đầy đủ, workspace và lineage |
| Thay model gây ảnh hưởng report khác | Overwrite semantic model đang có downstream dependency | Kiểm tra lineage trước khi xác nhận Replace |
| Desktop đúng nhưng Service khác | RLS, filter state hoặc quyền người dùng khác | Thử bằng danh tính/role người xem và kiểm tra filter |

### 10.1. Quy trình điều tra report nối nhầm model

1. Ghi lại tên report và workspace hiện tại.
2. Mở Lineage view, xác định semantic model upstream.
3. So tên và workspace của model với model đã được phê duyệt.
4. Nếu là thin report, mở PBIX nguồn và kiểm tra semantic model được chọn trong kết nối.
5. Kết nối lại đúng model, kiểm tra các trường và measure được sử dụng.
6. Publish lại report vào workspace đích sau khi xác nhận quyền.
7. Mở Lineage view lần nữa và chạy các phép đối chiếu KPI.

Không sửa số liệu bằng cách thêm filter hoặc measure bù trừ để che giấu việc kết nối sai model.

## 11. Bài thực hành: publish và xác minh SalesCore

**Tình huống:** nhóm BI có mô hình bán hàng chuẩn `SalesCore` trong workspace `BI - Shared`. Bạn cần tạo report bán hàng và bảo đảm report dùng đúng semantic model. Bộ dữ liệu mẫu ở phần 3 có sáu giao dịch, tổng doanh thu 2.590.000 VND.

**Yêu cầu:**

1. Tạo PBIX có bảng FactSales, measure `[Net Sales]` và `[Order Count]`; xác nhận tổng 2.590.000 VND và 6 giao dịch.
2. Publish PBIX có mô hình riêng vào workspace được chỉ định; ghi lại report và semantic model được tạo.
3. Tạo một thin report kết nối tới `SalesCore` bằng **Get data → Power BI semantic models**.
4. Publish thin report và xác nhận semantic model nguồn vẫn là `SalesCore`.
5. Mở Lineage view và ghi tên workspace/model mà report phụ thuộc.
6. Đối chiếu tổng doanh thu, số giao dịch, doanh thu BAC và doanh thu WEB.
7. Kiểm tra quyền Read và Build của tài khoản phát triển; giải thích vai trò workspace cần thiết để publish.
8. Kiểm tra credentials và refresh history nếu model dùng Import; nêu điểm kiểm tra tương ứng nếu model dùng DirectQuery.
9. Giả lập trường hợp có hai model tên gần giống ở hai workspace và mô tả cách xác định đúng model.

### 11.1. Phần tự đối chiếu

- PBIX có model riêng thường publish cả report và semantic model.
- Thin report thuần publish report và tiếp tục dùng semantic model nguồn đã chọn.
- Lineage view phải thể hiện đúng report → semantic model dự kiến.
- Tổng doanh thu toàn bộ: **2.590.000 VND**.
- Order Count: **6**.
- BAC: **750.000 VND**.
- WEB: **1.590.000 VND**.
- Người publish cần quyền workspace phù hợp; người tạo thin report cần Build trên semantic model nguồn.
- Refresh history, credentials và gateway kiểm tra khả năng cập nhật dữ liệu; Lineage view kiểm tra dependency. Cần cả hai loại bằng chứng khi nghiệm thu.

**Ghi nhớ:** Publish thành công chưa đủ để kết luận report dùng đúng dữ liệu. Phân biệt PBIX có model riêng với thin report, chọn đúng workspace, kiểm tra đường phụ thuộc trong Lineage view, đối chiếu KPI và xác nhận quyền cùng trạng thái refresh. Tên report hoặc tên file giống nhau không thay thế việc xác minh semantic model nguồn.
