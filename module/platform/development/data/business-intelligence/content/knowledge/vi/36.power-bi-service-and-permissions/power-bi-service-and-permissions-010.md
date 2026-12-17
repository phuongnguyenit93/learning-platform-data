# Kiểm soát chia sẻ, xuất dữ liệu và đăng ký nhận báo cáo định kỳ

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Chọn cách chia sẻ report phù hợp giữa cấp quyền trực tiếp, chia sẻ link, Power BI app và chia sẻ với khách bên ngoài.
2. Phân biệt link chỉ dẫn tới nội dung với link thực sự cấp quyền truy cập.
3. Phân biệt xuất dữ liệu tổng hợp, dữ liệu nền và xuất toàn bộ trang báo cáo sang PDF/PowerPoint.
4. Cấu hình giới hạn export ở cấp report và nhận biết khi tenant setting của quản trị viên ghi đè.
5. Thiết lập email subscription theo người nhận, trang, thời gian, tần suất và nội dung đính kèm.
6. Kiểm soát rủi ro từ dữ liệu nhạy cảm, RLS, external recipients và quyền truy cập sau khi gửi email.
7. Kiểm thử quy trình chia sẻ, xuất và gửi định kỳ trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Ba hoạt động khác nhau trong Power BI Service

Một báo cáo kinh doanh thường được sử dụng theo ba cách:

- **Chia sẻ (Share):** cấp cho người hoặc nhóm quyền mở report, app hoặc nội dung liên quan.
- **Xuất dữ liệu (Export):** đưa dữ liệu của visual hoặc bản trình bày báo cáo ra tệp Excel, CSV, PDF hay PowerPoint.
- **Đăng ký nhận định kỳ (Subscribe):** gửi email theo lịch với ảnh chụp trang báo cáo, đường dẫn hoặc tệp đính kèm được hỗ trợ.

Ba hoạt động có thể cùng xuất hiện trong một quy trình nhưng kiểm soát khác nhau. Có quyền xem report không đồng nghĩa được xuất dữ liệu nền; được nhận email snapshot không tự động có quyền mở report; gửi một tệp đính kèm cũng không thu hồi được bản sao đã gửi.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Vì vậy, người làm BI cần quy định rõ ai được xem, ai được tải dữ liệu, ai nhận email và dữ liệu nào được phép rời khỏi Power BI.

## 2. Chọn cách chia sẻ phù hợp

### 2.1. Chia sẻ trực tiếp cho người hoặc nhóm cụ thể

Dùng direct access khi cần cấp quyền cho một người, một nhóm bảo mật hoặc một nhóm email được tổ chức quản lý. Người nhận được cấp quyền truy cập nội dung theo lựa chọn của người chia sẻ và quyền liên quan trên semantic model.

Phù hợp khi:

- Chỉ một số quản lý được xem báo cáo tài chính.
- Một nhóm phân tích cần truy cập report cụ thể.
- Cần thu hồi quyền của một cá nhân hoặc nhóm khi đổi nhiệm vụ.
- Cần kiểm soát rõ người nhận thay vì dùng link có phạm vi rộng.

### 2.2. Chia sẻ link

Power BI Service có thể cung cấp các loại link khác nhau. Tên lựa chọn có thể thay đổi theo giao diện tenant, nhưng ý nghĩa cần phân biệt:

| Loại link | Cấp quyền mới? | Dùng khi nào? |
|---|---|---|
| **People in your organization** | Có, cho người trong tổ chức đáp ứng chính sách | Chia sẻ nội bộ khi chấp nhận link được chuyển tiếp trong tổ chức |
| **Specific people** | Có, cho người hoặc nhóm được chỉ định | Chia sẻ có kiểm soát; có thể dùng với khách B2B đã được mời vào Microsoft Entra ID |
| **People with existing access** | Không | Chỉ gửi đường dẫn cho người đã có quyền truy cập |

Link **People with existing access** chỉ là đường dẫn. Nó không cấp Read hoặc Build cho người nhận. Nếu người nhận không có quyền, họ vẫn không mở được report.

Link **People in your organization** không dành cho khách hoặc guest user bên ngoài tenant. Link **Specific people** có thể dùng với khách B2B đã được tổ chức mời; người nhận phải đăng nhập đúng danh tính được cấp quyền.

Trong hộp thoại chia sẻ, kiểm tra riêng các tùy chọn:

- **Reshare:** cho phép người nhận chia sẻ tiếp.
- **Build:** cho phép người nhận tạo nội dung mới từ dữ liệu của semantic model liên quan.

Không bật Reshare hoặc Build theo mặc định nếu người nhận chỉ cần xem report.

### 2.3. Phân phối cho nhiều người bằng Power BI app

Khi một báo cáo đã được kiểm duyệt và cần phân phối ổn định cho phòng ban, dùng Power BI app và audience thường dễ quản lý hơn gửi nhiều link riêng lẻ.

Ví dụ:

- Audience Ban điều hành: báo cáo Tổng quan và Khu vực.
- Audience Kinh doanh: Tổng quan, Sản phẩm và Khu vực.
- Audience Phân tích: nội dung được phê duyệt cho nhóm analyst.

App giúp tổ chức nội dung và quyền xem theo audience. Nếu cần cho một nhóm tạo report từ semantic model, hãy xem xét Build riêng cho đúng nhóm và đúng mô hình. Không bật Build cho toàn bộ người dùng app chỉ vì một số analyst cần tự phân tích.

### 2.4. Chia sẻ với người ngoài tổ chức

Để chia sẻ report cho khách hàng hoặc đối tác bên ngoài:

1. Quản trị viên Power BI/Fabric phải cho phép external sharing trong tenant settings.
2. Người ngoài tổ chức cần được mời theo cơ chế Microsoft Entra B2B nếu dùng link Specific people.
3. Người nhận phải đăng nhập bằng đúng danh tính đã được cấp quyền.
4. Kiểm tra license/capacity của workspace và quyền truy cập semantic model.
5. Kiểm tra RLS/OLS bằng tài khoản guest đại diện trước khi gửi link.

Không dùng **Publish to web** cho dữ liệu nội bộ hoặc dữ liệu có kiểm soát truy cập. Publish to web tạo nội dung công khai trên Internet, không yêu cầu người xem đăng nhập và có thể làm lộ dữ liệu của semantic model. Chỉ sử dụng khi chủ dữ liệu và tổ chức đã xác nhận nội dung thực sự được phép công khai.

## 3. Kiểm soát quyền sau khi chia sẻ

### 3.1. Quyền report và quyền semantic model

Khi chia sẻ report, người nhận cần quyền phù hợp để đọc report và truy vấn semantic model nền. Tùy quyền của người chia sẻ và tùy chọn trong hộp thoại, người nhận có thể được cấp thêm Build hoặc Reshare.

Trước khi gửi link, xác định người nhận thuộc nhóm nào:

- Chỉ xem: Read/consume, không cần Build.
- Tạo report riêng: Read + Build trên semantic model.
- Chỉnh sửa report trong workspace: cần vai trò workspace hoặc quyền chỉnh sửa phù hợp.
- Chỉnh sửa semantic model: cần quyền Write và quyền làm việc tương ứng.

### 3.2. RLS và OLS vẫn cần được cấu hình ở semantic model

Ẩn visual, trang báo cáo, cột hoặc bảng trong giao diện không phải biện pháp bảo mật. Nếu người dùng có quyền truy vấn semantic model, họ có thể tiếp cận dữ liệu ngoài những gì tác giả đang hiển thị trong một visual, tùy quyền và chính sách.

- Dùng **RLS** để giới hạn hàng theo người dùng/nhóm.
- Dùng **OLS** để giới hạn bảng hoặc cột nhạy cảm.
- Kiểm thử bằng tài khoản người nhận thật hoặc tài khoản đại diện có cùng vai trò.

Không giả định bộ lọc đang đặt trên report là ranh giới bảo mật. Quyền dữ liệu phải được thực thi ở semantic model.

### 3.3. Quản lý và thu hồi quyền

Sau khi chia sẻ, vào Manage permissions để xem direct access, shareable links và quyền liên quan. Khi người nhận không còn cần truy cập:

1. Xóa direct access hoặc link không còn cần thiết.
2. Kiểm tra quyền trên semantic model có được cấp riêng hay kế thừa từ workspace/app không.
3. Xóa quyền Build/Reshare nếu không còn mục đích.
4. Kiểm tra nhóm bảo mật và guest account.
5. Kiểm tra subscription còn gửi cho người đó không; thu hồi quyền report không tự động xóa địa chỉ khỏi mọi subscription.

Không chỉ xóa email khỏi subscription rồi kết luận người dùng đã mất quyền xem report. Quyền truy cập và danh sách người nhận subscription là hai cấu hình riêng.

## 4. Xuất dữ liệu từ visual: Summarized và Underlying

Khi người dùng chọn dấu ba chấm (…) trên visual và chọn Export data, Power BI có thể cung cấp các kiểu xuất tùy theo visual, report settings, quyền và tenant policy.

### 4.1. Summarized data (dữ liệu tổng hợp)

Summarized data xuất dữ liệu tổng hợp mà visual đang dùng, ví dụ:

- Doanh thu theo khu vực.
- Số đơn theo tháng.
- Tỷ lệ chuyển đổi theo kênh.

Tệp phản ánh các trường và measure của visual trong filter context hiện tại. Nếu slicer đang chọn năm 2026 và khu vực North, dữ liệu xuất sẽ phản ánh phạm vi lọc đó.

Đây thường là lựa chọn phù hợp khi người dùng cần bảng số liệu phục vụ kiểm tra hoặc phân tích ở cùng mức tổng hợp với biểu đồ.

### 4.2. Underlying data (dữ liệu nền)

Underlying data có thể đưa ra mức chi tiết của các dòng dữ liệu được dùng để tạo visual, thay vì chỉ tổng hợp như biểu đồ đang hiển thị. Tùy mô hình và quyền, tệp có thể chứa thêm các cột liên quan từ semantic model.

Underlying data thường nhạy cảm hơn vì có thể làm lộ mức hạt chi tiết mà người xem không nhìn thấy trong visual. Tùy cấu hình, người dùng có thể cần Build permission để xuất dữ liệu chi tiết hơn.

Chỉ bật underlying export khi có nhu cầu nghiệp vụ rõ ràng, người nhận được phép xem mức dữ liệu đó và RLS/OLS đã được kiểm tra.

### 4.3. Data with current layout

Với một số visual như Matrix, Power BI có tùy chọn xuất theo bố cục hiện tại. Dữ liệu giữ cấu trúc hàng/cột gần với visual. Đây là khác biệt về cách trình bày tệp; cần xem kỹ loại visual và tùy chọn export có sẵn trong tenant.

### 4.4. Giới hạn số dòng tham khảo

Giới hạn thường gặp của export dữ liệu visual:

| Định dạng | Giới hạn tối đa được tài liệu Microsoft công bố |
|---|---:|
| CSV | 30.000 dòng |
| Excel .xlsx | 150.000 dòng |
| Excel .xlsx có live connection | Tối đa 500.000 dòng trong trường hợp được hỗ trợ |

Giới hạn thực tế có thể thấp hơn do loại visual, truy vấn, dung lượng tệp, DirectQuery hoặc số giao điểm trong Matrix. Với Matrix, giới hạn có thể tính theo số ô dữ liệu (data intersections), không chỉ số dòng.

Trong Power BI Desktop, export dữ liệu visual thường chỉ cung cấp CSV cho summarized data. Tùy chọn trên Power BI Service có thể rộng hơn. Luôn kiểm tra loại tệp và giới hạn thực tế của tenant.

## 5. Cấu hình export ở report và tenant

### 5.1. Cấu hình trong Power BI Desktop

Người thiết kế report có thể giới hạn loại dữ liệu người đọc được xuất:

- Cho phép summarized data.
- Cho phép summarized và underlying data.
- Không cho phép export data từ report.

Đường dẫn trong Power BI Desktop:

1. Mở file PBIX.
2. Chọn File → Options and settings → Options.
3. Trong Current file, chọn Report settings.
4. Tìm phần Export data.
5. Chọn mức cho phép phù hợp với yêu cầu bảo mật.
6. Lưu và publish lại report nếu thay đổi được thực hiện trong Desktop.

Trong Power BI Service, người có quyền chỉnh sửa report cũng có thể kiểm tra Report settings.

### 5.2. Tenant settings có thể ghi đè

Quản trị viên Power BI/Fabric có thể giới hạn export trên phạm vi tổ chức hoặc nhóm bảo mật. Nếu thiết lập tenant mâu thuẫn với lựa chọn ở report, tenant setting của quản trị viên có thể ghi đè.

Vì vậy, khi export bị tắt, kiểm tra theo thứ tự:

1. Visual có hỗ trợ export không?
2. Report settings có cho phép loại export đó không?
3. Tenant setting có chặn export không?
4. Người dùng có quyền xem dữ liệu hoặc Build cần thiết không?
5. RLS/OLS hoặc sensitivity label có giới hạn thao tác không?

Không yêu cầu tăng quyền người dùng trước khi xác định export bị chặn ở lớp nào.

### 5.3. Sensitivity labels và bảo vệ tệp xuất

Nếu report/semantic model có sensitivity label từ Microsoft Purview và nhãn có cấu hình bảo vệ, một số đường xuất được hỗ trợ có thể mang theo nhãn và cơ chế mã hóa sang tệp Excel, PowerPoint hoặc PDF.

Không phải mọi định dạng đều giữ được bảo vệ như nhau:

- CSV không hỗ trợ sensitivity label theo cách Excel/PDF/PPT được hỗ trợ.
- Nhãn và mã hóa có thể được áp dụng cho các đường xuất được hỗ trợ.
- Email subscription và ảnh preview trong email có thể không mang nhãn như tệp đính kèm.

Nếu dữ liệu nhạy cảm, ưu tiên đường xuất có bảo vệ, tắt preview image trong subscription khi cần và không gửi CSV qua email nếu chưa có biện pháp kiểm soát bổ sung.

## 6. Xuất toàn bộ report sang PDF hoặc PowerPoint

Export data của visual khác với export report:

| Hành động | Kết quả |
|---|---|
| Export data từ visual | Bảng dữ liệu tổng hợp hoặc chi tiết từ visual |
| Export report to PDF | Bản tĩnh của các trang report thành PDF |
| Export report to PowerPoint | Mỗi trang report được đưa vào slide, thường dưới dạng ảnh tĩnh |

PDF/PowerPoint thuận tiện cho họp, lưu trữ hoặc trình bày. Người nhận không tương tác với dữ liệu như khi mở report trực tiếp trong Power BI.

Khi export report, kiểm tra:

- Bộ lọc và slicer có ở trạng thái mong muốn.
- Trang ẩn hoặc tooltip có thể không được đưa vào tệp.
- Một số visual tùy chỉnh hoặc visual đặc biệt có thể không được hỗ trợ.
- Tệp xuất có thể chứa dữ liệu nhạy cảm; sensitivity label và mã hóa phải được xem xét.
- PowerPoint/PDF là bản chụp tại thời điểm export, không tự cập nhật khi semantic model refresh.

## 7. Đăng ký nhận báo cáo định kỳ (Email subscription)

Email subscription gửi email theo lịch cho người đăng ký. Email có thể gồm ảnh preview và đường dẫn mở report/dashboard; một số cấu hình report còn hỗ trợ đính kèm toàn bộ report dưới dạng PDF hoặc PowerPoint.

Subscription phù hợp khi người nhận cần được nhắc xem báo cáo định kỳ, ví dụ:

- Giám đốc nhận snapshot KPI vào sáng thứ Hai.
- Quản lý bán hàng nhận trang Khu vực sau khi dữ liệu refresh.
- Nhóm vận hành nhận báo cáo cuối tháng.

Subscription là email snapshot theo thời điểm gửi, không phải một bản report tương tác trực tiếp. Người nhận cần mở Power BI để lọc hoặc drill down, và phải có quyền truy cập nội dung nếu muốn mở đường dẫn.

### 7.1. Tạo subscription

Trong Power BI Service:

1. Mở report hoặc dashboard.
2. Chọn Subscribe trên thanh công cụ.
3. Chọn Create a subscription và đặt tên dễ hiểu.
4. Bật subscription.
5. Thêm người nhận hoặc địa chỉ email được phép.
6. Chọn trang report cần hiển thị trong preview; nếu tính năng và license hỗ trợ, có thể đính kèm toàn bộ report.
7. Chọn Start date và End date nếu cần.
8. Chọn tần suất, giờ gửi và múi giờ.
9. Thêm Subject và Message nếu cần.
10. Chọn các tùy chọn Permission to view, Link to report và Report page preview phù hợp.
11. Preview, lưu và kiểm thử bằng Run now.

Tên và vị trí nút có thể thay đổi theo loại nội dung và phiên bản Power BI Service.

### 7.2. Tần suất và thời điểm gửi

Các tần suất subscription thường có:

| Tần suất | Ý nghĩa |
|---|---|
| Hourly | Gửi theo giờ đã chọn và lặp lại mỗi giờ |
| Daily | Gửi theo ngày và thời điểm đã đặt |
| Weekly | Chọn các ngày trong tuần |
| Monthly | Chọn ngày trong tháng hoặc ngày cuối tháng |
| After data refresh | Gửi sau lần refresh theo lịch đầu tiên trong ngày, tối đa một lần mỗi ngày |

Với lựa chọn After data refresh, email được gửi sau lần refresh theo lịch đầu tiên của ngày đó; nó không có nghĩa gửi sau mọi lần refresh trong ngày. Power BI chuẩn hóa thời điểm kiểm tra refresh theo UTC. Cần kiểm tra múi giờ và lịch refresh thực tế khi nghiệm thu.

Subscription có Start date và End date. Mặc định có thể đặt ngày kết thúc sau một năm; khi hết hạn, subscription dừng cho tới khi được gia hạn/kích hoạt lại. Ngày hết hạn được xử lý theo UTC, nên cần đặt ngày kết thúc phù hợp để không dừng sớm hơn ngày người dùng dự kiến.

Power BI hỗ trợ tối đa **24 subscription cho mỗi report hoặc dashboard**. Nếu cần nhiều nhóm người nhận với tần suất khác nhau, hãy đặt tên subscription theo mục đích và rà soát danh sách để tránh tạo bản gửi trùng lặp.

### 7.3. Preview, link và quyền truy cập

Trong subscription có thể có các lựa chọn:

- **Permission to view the report/dashboard in Power BI:** cấp quyền xem cho người nhận chưa có quyền, nếu người tạo subscription có đủ quyền workspace như Contributor, Member hoặc Admin.
- **Link to report/dashboard:** thêm nút mở report trong Power BI.
- **Report page preview:** đưa ảnh preview của trang report vào email.

Nếu email có link, người nhận vẫn cần quyền truy cập report và semantic model. Gửi subscription không đồng nghĩa người nhận tự động có quyền xem, trừ khi tùy chọn cấp quyền được bật và người tạo có quyền thực hiện.

Nếu người nhận không cần hoặc không được phép mở report, không bật tùy chọn cấp quyền chỉ để email gửi được. Hãy xác định rõ họ có được nhận snapshot hay không và dữ liệu trong snapshot có được phép gửi qua email không.

### 7.4. Đính kèm report

Tùy nội dung, license và capacity, subscription của report có thể hỗ trợ đính kèm toàn bộ report ở định dạng PDF hoặc PowerPoint. Tài liệu Microsoft hiện hành nêu giới hạn tệp đính kèm toàn report không quá 50 trang và nhỏ hơn 25 MB.

Subscription dashboard không có tùy chọn đính kèm bản sao toàn dashboard như report. Nếu cần lưu bản trình bày dashboard, cần chọn phương thức export phù hợp và kiểm tra chính sách bảo vệ dữ liệu.

Không nhầm ảnh preview với tệp đính kèm toàn report. Ảnh preview chỉ là hình ảnh trong email; nó không cung cấp đầy đủ tương tác hoặc tất cả trang report.

## 8. Ai được tạo subscription và gửi cho người khác?

### 8.1. Tự đăng ký nhận

Để tạo subscription cho chính mình, người dùng cần quyền truy cập report/dashboard và điều kiện license/capacity phù hợp, thường là Pro hoặc PPU, hoặc quyền truy cập workspace trên capacity đủ điều kiện theo chính sách Power BI hiện hành. Quản trị viên cũng phải bật tính năng subscription trong tenant.

### 8.2. Đăng ký cho người khác

Để tạo subscription gửi cho người khác, người tạo thường cần:

- License Pro hoặc PPU.
- Vai trò Contributor, Member hoặc Admin trong workspace chứa report/dashboard.
- Quyền và chính sách tenant cho phép subscription.
- Người nhận và địa chỉ email phù hợp với giới hạn tổ chức.

Người dùng có vai trò Viewer có thể xem và tự đăng ký theo điều kiện, nhưng không mặc định có quyền tạo subscription cho người khác.

### 8.3. Người nhận bên ngoài tổ chức

Subscription tới external recipients có giới hạn riêng:

- Workspace phải nằm trên paid capacity không phải PPU.
- Trial capacity không hỗ trợ gửi subscription tới địa chỉ email bên ngoài.
- Workspace PPU không hỗ trợ external recipients.
- Tenant setting không thể ghi đè các giới hạn capacity này.

Khách B2B có thể có điều kiện sử dụng subscription riêng. Hãy kiểm tra tenant settings và tài liệu Microsoft hiện hành trước khi thiết kế lịch gửi cho đối tác ngoài tổ chức.

### 8.4. Nhóm email

Một số loại địa chỉ nhóm có thể dùng cho subscription tùy capacity và cấu hình:

- Distribution group và dynamic distribution group có thể được hỗ trợ.
- Mail-enabled security group có thể được hỗ trợ.
- Microsoft 365 group và security group thông thường không mặc định được hỗ trợ như email alias subscription.

Không giả định mọi nhóm trong Microsoft Entra ID đều có thể nhận subscription. Xác nhận loại nhóm có địa chỉ email nhận được và thử gửi trước khi triển khai rộng.

### 8.5. Quản lý, kiểm thử và tiếp quản subscription

- Người tạo subscription có thể xem và chỉnh sửa subscription của mình.
- Workspace Admin có thể xem các subscription trong workspace, chỉnh sửa và tiếp quản subscription do người khác tạo.
- Fabric administrator có thể quản lý một số tenant settings và xem audit/activity logs liên quan.
- **Run now** gửi email kiểm thử ngay nhưng không kích hoạt refresh semantic model.

Khi chủ subscription nghỉ việc hoặc chuyển nhóm, workspace Admin nên rà soát người nhận, lịch gửi và quyền sở hữu. Sau khi tiếp quản, cập nhật subscription theo người phụ trách mới và thông báo cho các bên liên quan.

## 9. Bảo vệ dữ liệu trong email subscription

Email là một kênh phân phối dữ liệu ra ngoài Power BI. Khi report có dữ liệu nhạy cảm, cần xem xét riêng nội dung email, ảnh preview, link và tệp đính kèm.

### 9.1. Preview image không mang sensitivity label như tệp đính kèm

Sensitivity label có thể được áp dụng lên tệp đính kèm được hỗ trợ, nhưng nhãn không áp dụng lên nội dung văn bản email và ảnh preview của subscription theo cùng cơ chế.

Nếu email preview có thể làm lộ số liệu nhạy cảm:

1. Tắt Report page preview.
2. Không gửi tệp đính kèm nếu người nhận không được phép giữ bản sao.
3. Chỉ gửi link tới report cho người đã được cấp quyền phù hợp.
4. Kiểm tra RLS/OLS bằng danh tính người nhận.
5. Dùng chính sách email và bảo vệ thông tin của tổ chức.

### 9.2. Tệp đính kèm có thể tồn tại ngoài Power BI

Sau khi gửi PDF, PowerPoint hoặc Excel, người nhận có thể lưu, tải xuống hoặc chuyển tiếp tệp theo quyền của họ và chính sách của tổ chức. Việc xóa quyền trên Power BI không thu hồi bản sao đã tải về hoặc đã gửi qua email.

Vì vậy:

- Chỉ đính kèm dữ liệu người nhận thực sự cần.
- Tránh export underlying data nếu chỉ cần KPI tổng hợp.
- Dùng sensitivity label và encryption cho đường xuất được hỗ trợ.
- Không gửi dữ liệu cá nhân/nhạy cảm qua email nhóm rộng nếu chưa được phê duyệt.
- Có thời hạn lưu trữ và quy trình xử lý email gửi nhầm.

## 10. Ma trận chọn phương thức chia sẻ và phân phối

| Nhu cầu | Phương thức phù hợp | Kiểm soát cần xác nhận |
|---|---|---|
| Một quản lý cần xem một report | Direct access hoặc Specific people link | Read, RLS, license |
| Cả phòng ban cần xem nội dung đã duyệt | Power BI app + audience | App access, audience, RLS, capacity |
| Analyst cần tự tạo report | Cấp Build trên semantic model | Build đúng nhóm, nơi lưu report, RLS |
| Người nhận chỉ cần số liệu tổng hợp | Export summarized data | Report/tenant export settings, filter context |
| Người nhận cần dòng chi tiết | Underlying data nếu được phê duyệt | Build, RLS/OLS, mức hạt, data classification |
| Lãnh đạo cần bản trình bày tĩnh | PDF/PowerPoint export hoặc subscription attachment | Bộ lọc tại thời điểm export, sensitivity label |
| Quản lý cần email snapshot hàng tuần | Subscription Weekly | Người nhận, múi giờ, preview, quyền mở link |
| Nhóm vận hành cần email sau refresh | Subscription After data refresh | Lịch refresh, UTC, chỉ gửi sau refresh đầu tiên trong ngày |
| Đối tác bên ngoài cần nhận report | B2B sharing/app hoặc subscription nếu đủ điều kiện | External sharing, B2B, paid non-PPU capacity, RLS |

## 11. Quy trình kiểm soát trước khi chia sẻ hoặc gửi định kỳ

1. **Phân loại dữ liệu:** công khai, nội bộ, mật, hạn chế hoặc dữ liệu cá nhân.
2. **Xác định người nhận:** cá nhân, nhóm nội bộ, audience hay guest B2B.
3. **Chọn phương thức:** direct access, link, app, export hay subscription.
4. **Cấp quyền tối thiểu:** Read, Build hoặc quyền cần thiết; không bật Reshare/Build nếu không có nhu cầu.
5. **Kiểm tra RLS/OLS:** thử bằng tài khoản đại diện của người nhận.
6. **Cấu hình export:** chọn summarized, underlying hoặc không cho export theo yêu cầu.
7. **Kiểm tra sensitivity label:** xác định đường xuất nào mang nhãn/bảo vệ và đường nào không.
8. **Cấu hình subscription:** người nhận, trang, tần suất, múi giờ, preview, link và attachment.
9. **Kiểm thử:** dùng Run now, mở link bằng tài khoản thử nghiệm và thử export.
10. **Ghi nhận và rà soát:** lưu chủ sở hữu, mục đích, người nhận, thời hạn và lịch kiểm tra quyền.

## 12. Bài thực hành: phát hành báo cáo doanh thu có kiểm soát

Nhóm BI có report `Sales Overview` trong Power BI Service, dựa trên semantic model `Sales Semantic Model`. Report chứa doanh thu theo vùng, danh mục và tháng. Dữ liệu có mức phân loại **Nội bộ**.

Các nhóm người nhận:

1. **Ban điều hành:** cần xem report trực tuyến và nhận snapshot vào 08:00 thứ Hai hàng tuần.
2. **Quản lý khu vực:** cần xem report theo vùng được phân quyền và tải số liệu tổng hợp theo vùng.
3. **Business Analysts:** cần tạo report mới từ semantic model và đôi khi cần xuất dữ liệu chi tiết đã được phê duyệt.
4. **Đối tác bên ngoài:** chỉ được nhận báo cáo tổng hợp đã phê duyệt, nếu chính sách tổ chức cho phép.

Yêu cầu nghiệp vụ:

- Report được chia sẻ nội bộ bằng app audience hoặc link Specific people phù hợp.
- Dữ liệu khu vực được giới hạn bằng RLS.
- Người xem thông thường chỉ được export summarized data.
- Underlying data chỉ được cấp cho analyst được phê duyệt.
- Subscription Ban điều hành gửi thứ Hai lúc 08:00 theo múi giờ đã thống nhất, có link mở report.
- Ảnh preview và tệp đính kèm phải được xem xét theo phân loại Nội bộ.
- Đối tác bên ngoài chỉ được nhận nếu external sharing và điều kiện capacity/license được xác nhận.

**Yêu cầu:**

1. Chọn cách chia sẻ cho từng nhóm.
2. Xác định nhóm nào cần Read, Build hoặc quyền khác.
3. Chọn export setting ở cấp report và xác định tenant setting nào cần quản trị viên kiểm tra.
4. Thiết kế subscription cho Ban điều hành, gồm người nhận, tần suất, giờ, múi giờ, preview và link.
5. Giải thích cách kiểm tra RLS cho Quản lý khu vực và Business Analysts.
6. Đánh giá rủi ro khi gửi CSV, Excel, PDF hoặc PowerPoint qua email.
7. Xác định điều kiện cần xác minh trước khi gửi cho đối tác bên ngoài.
8. Lập ca kiểm thử để chứng minh người xem chỉ export summarized data còn analyst được phép export underlying data.

### Gợi ý tự đối chiếu

- Ban điều hành: app audience hoặc quyền Read; subscription Weekly lúc 08:00 thứ Hai theo múi giờ được ghi rõ; thêm link report. Chỉ bật preview nếu dữ liệu được phép xuất hiện trong email.
- Quản lý khu vực: Read và RLS theo vùng; report export chỉ summarized data. Kiểm tra tài khoản đại diện từng vùng.
- Business Analysts: Read + Build trên semantic model; underlying export chỉ khi đã phê duyệt và report/tenant settings cho phép. Không cấp Write nếu họ không sửa semantic model.
- Report setting không thể mở rộng quyền vượt tenant setting; admin setting có thể ghi đè.
- CSV không mang sensitivity label như các đường xuất Excel/PDF/PPT được hỗ trợ. Không gửi CSV chứa dữ liệu nhạy cảm nếu chưa có biện pháp bảo vệ.
- Subscription email preview/text không được bảo vệ bằng sensitivity label theo cách attachment được bảo vệ; tắt preview khi cần.
- Đối tác: kiểm tra external sharing, B2B guest, license/capacity; subscription external chỉ được hỗ trợ trong paid capacity không phải PPU.
- Export underlying phải được thử bằng đúng tài khoản và xác nhận dữ liệu tuân theo RLS/OLS.

## 13. Checklist trước khi phát hành

### Chia sẻ và quyền

- [ ] Đã chọn đúng direct access, link hoặc app audience.
- [ ] Đã phân biệt link cấp quyền với link chỉ gửi đường dẫn cho người đã có quyền.
- [ ] Không cấp Build/Reshare nếu người nhận chỉ cần xem.
- [ ] External sharing và B2B được phê duyệt nếu có khách ngoài tổ chức.
- [ ] Không dùng Publish to web cho dữ liệu không được phép công khai.
- [ ] RLS/OLS đã được thử bằng tài khoản đại diện.

### Xuất dữ liệu

- [ ] Đã chọn summarized, underlying hoặc tắt export theo phân loại dữ liệu.
- [ ] Report setting và tenant setting đã được kiểm tra.
- [ ] Người dùng có quyền cần thiết cho kiểu export được phép.
- [ ] Đã kiểm tra giới hạn CSV/XLSX và mức chi tiết của tệp.
- [ ] Sensitivity label và encryption được xác nhận cho đường xuất được hỗ trợ.
- [ ] Không coi việc ẩn visual/cột là biện pháp bảo mật.

### Subscription

- [ ] Người nhận đúng và có quyền mở report nếu email có link.
- [ ] Tần suất, giờ và múi giờ đã được xác nhận.
- [ ] Đã kiểm tra ngày bắt đầu, ngày hết hạn và hành vi sau refresh.
- [ ] Preview image đã được đánh giá theo độ nhạy cảm dữ liệu.
- [ ] Tệp đính kèm đúng trang/đúng định dạng và trong giới hạn.
- [ ] Đã chạy Run now và kiểm tra email thực nhận.
- [ ] Subscription được rà soát khi người nhận đổi nhiệm vụ hoặc mất quyền truy cập.

## Ghi nhớ

**Chia sẻ quyết định ai được truy cập; export quyết định dữ liệu nào rời khỏi Power BI; subscription quyết định snapshot nào được gửi qua email và gửi cho ai.** Hãy cấp quyền tối thiểu, ưu tiên summarized data khi phù hợp, kiểm tra RLS/OLS và sensitivity labels, xác minh người nhận cùng múi giờ, rồi thử link, export và email thực tế trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Microsoft Learn — Share and collaborate on Power BI reports and dashboards](https://learn.microsoft.com/power-bi/collaborate-share/service-share-dashboards)
- [Microsoft Learn — Export data from a Power BI visualization](https://learn.microsoft.com/power-bi/visuals/power-bi-visualization-export-data)
- [Microsoft Learn — Change settings for Power BI reports](https://learn.microsoft.com/power-bi/create-reports/power-bi-report-settings)
- [Microsoft Learn — Email subscriptions for reports and dashboards in the Power BI service](https://learn.microsoft.com/power-bi/collaborate-share/end-user-subscribe)
- [Microsoft Learn — Sensitivity labels in Power BI](https://learn.microsoft.com/power-bi/enterprise/service-security-sensitivity-label-overview)
