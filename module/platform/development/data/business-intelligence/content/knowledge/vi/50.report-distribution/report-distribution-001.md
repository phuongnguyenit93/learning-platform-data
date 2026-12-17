# Xác định đối tượng nhận và phương thức truy cập báo cáo

Một doanh nghiệp có dashboard doanh thu dùng chung cho Ban điều hành, quản lý vùng, nhân viên bán hàng và đối tác phân phối. Ban điều hành cần xem tổng quan toàn công ty; quản lý vùng chỉ được xem khu vực mình phụ trách; nhân viên bán hàng cần xem các đơn thuộc phạm vi được giao; đối tác chỉ cần nhận báo cáo tổng hợp theo hợp đồng. Nếu gửi cùng một file Excel cho tất cả, doanh nghiệp có thể làm lộ dữ liệu chi tiết. Nếu chỉ cấp quyền mở dashboard mà không kiểm soát dữ liệu theo người dùng, người nhận vẫn có thể thấy số liệu ngoài phạm vi.

Trong chương **Phân phối báo cáo** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn xác định ai cần nhận báo cáo, họ cần xem dữ liệu đến mức nào và nên truy cập qua kênh nào. Người học sẽ phân loại người nhận theo vai trò, mục đích và độ nhạy cảm dữ liệu; phân biệt người nhận thông báo với người được cấp quyền; lựa chọn chia sẻ trực tiếp, ứng dụng BI, file xuất, email định kỳ hoặc nhúng báo cáo; thiết kế quyền theo Excel, Power BI, Tableau và Looker; rồi thiết lập lịch phân phối, theo dõi sử dụng, rà soát và thu hồi quyền.

> **Nguyên tắc:** Danh sách người nhận và danh sách người có quyền truy cập là hai việc liên quan nhưng khác nhau. Gửi một đường dẫn không tự cấp quyền hợp lệ; cấp quyền mở dashboard cũng không có nghĩa người dùng được xem mọi dòng dữ liệu hoặc tải mọi loại file.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Xác định nhóm người nhận dựa trên quyết định họ cần đưa ra.
2. Phân biệt người nhận, người xem, người chỉnh sửa và chủ sở hữu báo cáo.
3. Phân loại dữ liệu theo mức độ nhạy cảm trước khi phân phối.
4. Chọn giữa truy cập trực tiếp, ứng dụng BI, file tĩnh, email định kỳ và nhúng báo cáo.
5. Xác định quyền xem nội dung, quyền truy vấn dữ liệu và quyền xuất dữ liệu.
6. Thiết kế phạm vi truy cập theo vai trò, nhóm và đơn vị kinh doanh.
7. Áp dụng nguyên tắc quyền tối thiểu trên Excel, Power BI, Tableau và Looker.
8. Chọn lịch phân phối, múi giờ, thời điểm chốt dữ liệu và thông báo độ mới.
9. Kiểm tra quyền trước khi gửi báo cáo cho nội bộ hoặc đối tác.
10. Rà soát người dùng, ghi nhận truy cập và thu hồi quyền khi không còn nhu cầu.

## 2. Bắt đầu từ quyết định và nhu cầu của người nhận

Không nên bắt đầu bằng câu hỏi “gửi dashboard cho những ai?”. Hãy bắt đầu từ quyết định mà từng nhóm cần thực hiện.

### 2.1. Xác định câu hỏi nghiệp vụ

Ví dụ với báo cáo doanh thu:

- Ban điều hành: doanh thu toàn công ty có đạt kế hoạch không, vùng nào cần hỗ trợ?
- Giám đốc vùng: khu vực mình phụ trách có đạt chỉ tiêu không, nhóm sản phẩm nào đang giảm?
- Quản lý cửa hàng: cửa hàng nào có đơn bị hủy hoặc hoàn tiền bất thường?
- Nhân viên bán hàng: các đơn mình phụ trách đang ở trạng thái nào?
- Bộ phận tài chính: doanh thu thuần, chiết khấu, hoàn tiền và biên lợi nhuận có khớp số kế toán không?
- Đối tác phân phối: doanh số tổng hợp của các sản phẩm thuộc hợp đồng có đạt cam kết không?

Mỗi câu hỏi tạo ra một yêu cầu khác nhau về mức độ tổng hợp, chiều phân tích, độ mới và quyền thao tác.

### 2.2. Phân biệt người nhận và người có quyền

- **Người nhận thông báo:** nhận email, tin nhắn hoặc thông báo có báo cáo mới.
- **Người được cấp quyền:** có danh tính hợp lệ và được hệ thống cho phép mở nội dung hoặc dữ liệu.
- **Người xem:** chỉ đọc nội dung trong phạm vi được cấp.
- **Người phân tích:** có thể tương tác, lọc, tạo truy vấn hoặc khai thác semantic model theo quyền.
- **Người chỉnh sửa:** được sửa workbook, report, dashboard hoặc định nghĩa dữ liệu.
- **Chủ sở hữu:** chịu trách nhiệm về định nghĩa KPI, quyền truy cập, lịch phân phối và vòng đời báo cáo.

Một email gửi tới nhóm không thay thế việc cấp quyền cho từng thành viên của nhóm. Ngược lại, một người đã có quyền truy cập không nhất thiết cần nhận email mỗi lần báo cáo cập nhật.

### 2.3. Xác định mức chi tiết cần thiết

| Nhóm | Mức dữ liệu phù hợp | Câu hỏi cần trả lời |
|---|---|---|
| Ban điều hành | Tổng hợp theo công ty, vùng, tháng | Có đạt kế hoạch và xu hướng ra sao? |
| Giám đốc vùng | Theo vùng, cửa hàng, sản phẩm | Đơn vị nào cần can thiệp? |
| Quản lý cửa hàng | Theo cửa hàng, đơn hàng và trạng thái | Vấn đề vận hành nào cần xử lý? |
| Nhân viên bán hàng | Theo đơn được giao hoặc khách hàng thuộc phạm vi | Việc nào cần theo dõi tiếp? |
| Tài chính | Số liệu đối soát, điều chỉnh và biên lợi nhuận | Số báo cáo có khớp nghiệp vụ kế toán? |
| Đối tác | Chỉ số tổng hợp thuộc hợp đồng | Kết quả thực hiện cam kết ra sao? |

Không cấp dữ liệu chi tiết chỉ vì người nhận có thể muốn tải xuống. Hãy cung cấp mức chi tiết thấp nhất vẫn đủ để họ hoàn thành công việc.

## 3. Phân loại dữ liệu trước khi phân phối

Trước khi chọn kênh, xác định dữ liệu trong báo cáo thuộc mức nào theo chính sách tổ chức.

| Mức phân loại minh họa | Ví dụ | Cách phân phối phù hợp |
|---|---|---|
| Công khai | Chỉ số đã được phê duyệt công bố bên ngoài | Trang công khai đã qua phê duyệt |
| Nội bộ | KPI tổng hợp không chứa dữ liệu cá nhân/nhạy cảm | Ứng dụng BI hoặc không gian nội bộ có xác thực |
| Mật | Doanh thu theo khách hàng, hợp đồng, giá bán riêng | Nhóm người dùng xác định, kiểm soát tải xuống và nhật ký |
| Hạn chế cao | Lương, dữ liệu cá nhân, thông tin thanh toán hoặc bí mật kinh doanh | Chỉ người có nhiệm vụ cụ thể; phê duyệt và kiểm soát bổ sung |

Tên mức phân loại có thể khác giữa các doanh nghiệp. Dùng nhãn và quy trình được tổ chức phê duyệt.

### 3.1. Kiểm tra nội dung báo cáo

Trước khi phân phối, rà soát:

- Có tên, email, số điện thoại hoặc định danh cá nhân không?
- Có giá bán, chiết khấu, biên lợi nhuận hoặc điều khoản hợp đồng không?
- Có dữ liệu lương, tài khoản ngân hàng hoặc thông tin thanh toán không?
- Có trường dữ liệu nội bộ bị ẩn trong tab, worksheet hoặc tooltip không?
- Có thể suy ra thông tin nhạy cảm từ một nhóm dữ liệu nhỏ không?
- File xuất có chứa sheet ẩn, pivot cache, dữ liệu nguồn hoặc metadata không cần thiết không?

Ẩn một cột hoặc một sheet không phải là biện pháp bảo mật. Nếu người nhận không được phép truy cập dữ liệu, hãy loại dữ liệu khỏi artifact hoặc áp dụng cơ chế kiểm soát truy cập ở nền tảng.

### 3.2. Nguyên tắc giảm thiểu dữ liệu

Chỉ đưa vào báo cáo những trường cần thiết cho mục đích đã xác định. Ví dụ, đối tác phân phối có thể chỉ cần doanh thu tổng hợp theo tháng và mã sản phẩm trong hợp đồng; họ không cần tên khách hàng, địa chỉ giao hàng hoặc số điện thoại.

### 3.3. Phân loại cả phần xuất

PDF, CSV, Excel, ảnh chụp và email đính kèm đều có thể chứa dữ liệu nhạy cảm. Khi xuất báo cáo, mức phân loại phải theo dữ liệu bên trong, không theo định dạng file.

## 4. Lập ma trận người nhận và quyền truy cập

Ma trận người nhận giúp chuyển nhu cầu nghiệp vụ thành cấu hình quyền cụ thể.

### 4.1. Ma trận ví dụ

| Nhóm người dùng | Nội dung được xem | Phạm vi dữ liệu | Quyền thao tác | Kênh |
|---|---|---|---|---|
| Ban điều hành | Dashboard doanh thu toàn công ty | Toàn công ty, số liệu tổng hợp | View, tương tác filter | BI App/portal |
| Giám đốc vùng | Dashboard vùng | Region được giao | View, drill/filter | BI App/portal |
| Quản lý cửa hàng | Báo cáo vận hành cửa hàng | Store được giao | View, export nếu được duyệt | BI App |
| Nhân viên bán hàng | Danh sách đơn phụ trách | Assigned employee/customer scope | View, không sửa model | Ứng dụng nghiệp vụ |
| Tài chính | Báo cáo đối soát và biên lợi nhuận | Phạm vi tài chính được phê duyệt | View, Analyze/Export theo chính sách | Workspace/BI App |
| Đối tác | Báo cáo thực hiện hợp đồng | Sản phẩm, khu vực thuộc hợp đồng | View, không xem dữ liệu nội bộ khác | Portal có xác thực |

### 4.2. Ghi rõ quyền theo từng lớp

Với mỗi nhóm, cần xác định:

1. Có được đăng nhập nền tảng không?
2. Có được mở workspace, project, folder hoặc app không?
3. Có được xem report/dashboard nào?
4. Có được truy vấn model hoặc Explore không?
5. Dữ liệu bị giới hạn theo vùng, cửa hàng, khách hàng hay hợp đồng nào?
6. Có được xem field nhạy cảm không?
7. Có được tải xuống PDF, Excel, CSV hoặc workbook không?
8. Có được tạo bản sao, chia sẻ lại hoặc chỉnh sửa nội dung không?

Không gộp tất cả vào một quyền chung mang tên “Viewer”. Người xem có thể được phép xem dashboard nhưng không được tải dữ liệu chi tiết hoặc tạo truy vấn mới.

### 4.3. Gán quyền qua nhóm

Ưu tiên quản lý quyền qua group gắn với vai trò hoặc đơn vị tổ chức thay vì thêm từng cá nhân thủ công. Khi nhân sự chuyển vùng hoặc nghỉ việc, thay đổi thành viên nhóm sẽ dễ kiểm soát hơn.

Mỗi group cần có:

- Chủ sở hữu nghiệp vụ.
- Mục đích và đối tượng thành viên.
- Phạm vi dữ liệu được truy cập.
- Quy trình yêu cầu thêm/xóa thành viên.
- Chu kỳ rà soát.

## 5. Chọn phương thức truy cập và kênh phân phối

Phương thức truy cập trả lời cách người dùng lấy báo cáo; kênh phân phối trả lời cách họ biết báo cáo đã sẵn sàng.

| Phương thức | Phù hợp khi | Ưu điểm | Điểm cần kiểm soát |
|---|---|---|---|
| Truy cập trực tiếp qua BI App/portal | Người dùng cần xem thường xuyên và tương tác | Một nguồn dữ liệu, cập nhật tập trung | Identity, role, RLS, license |
| Link tới dashboard đã xác thực | Người dùng cần mở nhanh báo cáo | Dễ chia sẻ và quản lý phiên bản | Link không thay thế quyền |
| Email thông báo kèm link | Báo cáo mới hoặc có thay đổi quan trọng | Không phải gửi bản sao dữ liệu | Quyền người nhận và nội dung email |
| Email đính kèm PDF | Người nhận cần bản chụp cố định | Dễ đọc, phù hợp báo cáo định kỳ | File có thể bị chuyển tiếp hoặc lưu lâu |
| Excel/CSV tải xuống | Người dùng cần phân tích thêm | Linh hoạt cho công việc cá nhân | Dữ liệu rời khỏi nền tảng và mất RLS động |
| Nhúng trong ứng dụng | Người dùng làm việc trong hệ thống nghiệp vụ | Trải nghiệm liền mạch | SSO, token, tenant và quyền phía server |
| API/data feed | Hệ thống khác cần dữ liệu tự động | Tích hợp và tự động hóa | Service account, scope, secret và audit |
| Bản in | Họp hoặc quy trình cần hồ sơ giấy | Dễ sử dụng ngoại tuyến | Bảo quản, thu hồi và tiêu hủy bản in |

### 5.1. Chọn truy cập tương tác hay bản chụp

**Truy cập tương tác** phù hợp khi người dùng cần:

- Thay đổi bộ lọc hoặc khoảng thời gian.
- Drill-down theo vùng, sản phẩm hoặc cửa hàng.
- Xem dữ liệu mới sau mỗi lần refresh.
- Dùng cùng một định nghĩa KPI và một phiên bản báo cáo.

**Bản chụp tĩnh** phù hợp khi người nhận cần:

- Lưu hồ sơ tại một thời điểm chốt.
- Đưa vào tài liệu họp hoặc hồ sơ phê duyệt.
- Xem ngoại tuyến.
- Nhận bản tổng hợp mà không cần quyền truy cập nền tảng.

Bản chụp không tự cập nhật khi dữ liệu nguồn thay đổi. Ghi rõ kỳ báo cáo, thời điểm chốt và thời điểm xuất.

### 5.2. Email đính kèm hay link bảo mật?

Ưu tiên gửi link tới báo cáo có xác thực khi người nhận cần dữ liệu cập nhật hoặc có quyền khác nhau. Chỉ gửi file đính kèm khi mục đích yêu cầu bản chụp và chính sách cho phép.

Nếu gửi file:

- Xác nhận đúng người nhận và nhóm email.
- Chỉ đính kèm mức dữ liệu cần thiết.
- Dùng nhãn phân loại và chính sách bảo vệ file được tổ chức phê duyệt.
- Ghi rõ kỳ và thời điểm dữ liệu.
- Xác định thời hạn lưu và cách xử lý file sau khi hết nhu cầu.
- Không gửi mật khẩu của file cùng email chứa file.

### 5.3. Phân phối theo lịch hay theo sự kiện

- Hàng ngày: chỉ số vận hành cần hành động sớm.
- Hàng tuần: hiệu suất nhóm, vùng hoặc cửa hàng.
- Hàng tháng: báo cáo quản trị và đối soát.
- Theo sự kiện: vượt ngưỡng, dữ liệu hoàn tất, có phê duyệt hoặc có sự cố.
- Theo yêu cầu: người dùng chủ động mở dashboard hoặc chạy báo cáo.

Không gửi cùng một báo cáo quá thường xuyên nếu người nhận không cần hành động tương ứng. Lịch phân phối nên gắn với thời điểm dữ liệu hoàn tất, không chỉ với giờ người gửi thuận tiện.

## 6. Xác định lịch, thời điểm chốt và thông tin trên báo cáo

Một báo cáo được gửi đúng giờ nhưng dùng dữ liệu chưa hoàn tất vẫn có thể gây quyết định sai.

### 6.1. Xác định chuỗi thời gian

Ví dụ báo cáo doanh thu ngày:

| Công việc | Thời điểm minh họa |
|---|---|
| Hệ thống nguồn kết thúc giao dịch ngày | 23:59 |
| ETL/ELT nạp và kiểm tra dữ liệu | 00:15–01:00 |
| Dataset/Extract refresh | 01:15 |
| Đối soát KPI và kiểm tra lỗi | 01:30 |
| Phân phối thông báo dashboard | 02:00 |

Các mốc là ví dụ. Hãy đặt lịch sau khi dữ liệu đã nạp, refresh và kiểm tra thành công.

### 6.2. Ghi rõ mốc dữ liệu

Dashboard hoặc bản xuất nên thể hiện:

- Kỳ báo cáo.
- Data as of hoặc watermark nguồn.
- Thời điểm refresh dataset/extract.
- Múi giờ.
- Trạng thái kiểm định nếu báo cáo có quy trình phê duyệt.

Phân biệt “dữ liệu tính đến 31/03” với “dashboard được refresh lúc 02:00 ngày 01/04”. Đây là hai thông tin khác nhau.

### 6.3. Thông báo khi dữ liệu chưa sẵn sàng

Nếu refresh thất bại hoặc đối soát chưa đạt:

- Tạm dừng phân phối tự động nếu có thể.
- Thông báo trạng thái Pending/Delayed theo quy trình.
- Không thay file cũ bằng file mới chưa kiểm định.
- Ghi người xử lý và thời gian dự kiến cập nhật.
- Gửi thông báo hoàn tất khi dữ liệu đã được xác minh.

## 7. Thiết lập truy cập và phân phối trong Excel

Excel thường được phân phối dưới dạng workbook trên SharePoint/OneDrive, file đính kèm hoặc bản PDF. Chọn cách phù hợp với việc người nhận cần cộng tác hay chỉ xem.

### 7.1. Workbook dùng chung qua SharePoint hoặc OneDrive

1. Lưu workbook tại thư viện SharePoint hoặc OneDrive for Business do tổ chức quản lý.
2. Chọn Share/Manage Access.
3. Chia sẻ cho người dùng hoặc group được phê duyệt.
4. Chọn quyền Can view hoặc Can edit đúng nhu cầu.
5. Kiểm tra link sharing chỉ dành cho người phù hợp.
6. Xác nhận người nhận có thể mở workbook bằng tài khoản tổ chức.
7. Kiểm tra các kết nối dữ liệu, query refresh và nguồn liên kết.

Ưu tiên link cho người cụ thể hoặc group xác thực. Tránh link Anyone khi workbook có dữ liệu nội bộ, mật hoặc hạn chế cao.

### 7.2. View và Edit

- Can view: người nhận mở và đọc workbook theo quyền được cấp.
- Can edit: người nhận có thể thay đổi nội dung; chỉ cấp cho người chịu trách nhiệm bảo trì hoặc cộng tác.
- Quyền thư viện/site có thể ảnh hưởng tới quyền thực tế của file; cần kiểm tra quyền kế thừa.

Worksheet protection hoặc khóa cấu trúc workbook giúp hạn chế thao tác nhầm. Chúng không thay thế quyền truy cập file và không bảo vệ dữ liệu nhạy cảm khỏi người đã có thể đọc file.

### 7.3. Xuất PDF hoặc CSV

PDF phù hợp với bản chụp đã định dạng. CSV phù hợp với dữ liệu dạng bảng để nhập vào hệ thống khác. Excel workbook phù hợp khi người nhận cần công thức, PivotTable hoặc cấu trúc phân tích.

Trước khi xuất:

- Kiểm tra sheet ẩn, hàng/cột ẩn, named range và query connection.
- Loại dữ liệu không thuộc phạm vi người nhận.
- Kiểm tra công thức có tham chiếu workbook ngoài hoặc đường dẫn nội bộ không.
- Kiểm tra file có chứa cache PivotTable hoặc dữ liệu nguồn rộng hơn phần đang hiển thị.
- Xác nhận định dạng ngày, số và tiền tệ.

### 7.4. Cập nhật và thu hồi

Khi nhân sự chuyển vị trí hoặc nghỉ việc:

- Xóa quyền trực tiếp và quyền kế thừa qua group.
- Kiểm tra link chia sẻ cũ.
- Rà soát bản sao hoặc file đã tải theo chính sách tổ chức.
- Chuyển quyền sở hữu workbook sang nhóm/owner phù hợp.
- Kiểm tra lịch refresh và credentials không phụ thuộc tài khoản cá nhân.

## 8. Thiết lập truy cập và phân phối trong Power BI

Power BI có nhiều lớp phân phối: workspace, app, report sharing, semantic model và quyền dữ liệu. Không nên cấp workspace role cao chỉ để người dùng xem dashboard.

### 8.1. Workspace và App

- Workspace dùng cho nhóm tác giả, quản trị và cộng tác phát triển nội dung.
- Power BI App phù hợp để phân phối nội dung đã chọn cho người dùng nghiệp vụ.
- App audiences có thể trình bày các nội dung khác nhau cho từng nhóm người dùng.
- Người xem app không cần trở thành Member hoặc Contributor của workspace.

App audience quyết định nhóm người dùng nhìn thấy nội dung nào trong App; nó không thay thế RLS. Nếu hai audience cùng xem một report nhưng cần dữ liệu theo vùng khác nhau, vẫn phải cấu hình và kiểm thử RLS trên semantic model.

Quy trình tham khảo:

1. Publish report và semantic model vào workspace do nhóm BI quản lý.
2. Kiểm tra report, dataset/semantic model và quyền nguồn.
3. Tạo hoặc cập nhật App.
4. Tạo audience theo vai trò nghiệp vụ.
5. Thêm security group vào đúng audience.
6. Kiểm tra quyền truy cập semantic model và RLS.
7. Publish/update App và thử bằng tài khoản đại diện.

Nếu App được chia sẻ cho người ngoài tổ chức, kiểm tra license/capacity, tenant setting, danh tính khách và chính sách external sharing trước khi phát hành.

### 8.2. RLS và OLS

- Row-Level Security (RLS) giới hạn các hàng mà người dùng được xem.
- Object-Level Security (OLS), khi được hỗ trợ trong mô hình/cấu hình phù hợp, có thể giới hạn quyền truy cập bảng hoặc cột.
- Dynamic RLS thường dùng bảng ánh xạ người dùng với vùng, cửa hàng hoặc đơn vị.

Ví dụ bảng quyền:

| UserPrincipalName | Region |
|---|---|
| sales.hcm@example.com | HCM |
| sales.hn@example.com | Hanoi |
| manager@example.com | HCM |
| manager@example.com | Hanoi |

Kiểm thử bằng View as role và tài khoản thật. Cần nhớ RLS trong Power BI áp dụng cho người dùng có workspace role Viewer; Admin, Member và Contributor có quyền chỉnh sửa không bị RLS giới hạn theo cách người xem Viewer bị giới hạn. Vì vậy không thêm người dùng chỉ xem vào workspace role cao hơn nhu cầu.

### 8.3. Quyền semantic model

Build permission cho phép người dùng tạo nội dung mới dựa trên semantic model trong các trường hợp được cấp. Người chỉ xem report thường không cần Build. Cân nhắc quyền Read, Build, Reshare và quyền chia sẻ report theo đúng mục đích.

### 8.4. Export và Analyze in Excel

Kiểm tra riêng:

- Export summarized data.
- Export underlying data.
- Analyze in Excel/Build permission.
- Download .pbix.
- Reshare report hoặc semantic model.

Quyền xem report không có nghĩa người dùng cần tải toàn bộ dữ liệu chi tiết. Chỉ bật khả năng xuất khi có nhu cầu và đã đánh giá rủi ro.

### 8.5. Publish to web

Publish to web tạo khả năng xem nội dung công khai trên Internet. Không dùng tính năng này cho dữ liệu nội bộ, dữ liệu khách hàng hoặc báo cáo cần đăng nhập. Chỉ dùng cho nội dung đã được phê duyệt công bố công khai.

## 9. Thiết lập truy cập và phân phối trong Tableau

Tableau Cloud/Server phân phối workbook, view và data source thông qua site, project, group và permissions.

### 9.1. Site, Project và Group

- Site xác định môi trường và tập người dùng.
- Project tổ chức workbook, view và published data source.
- Group gom người dùng theo vai trò hoặc đơn vị.
- Permission rules xác định quyền View, Download, Web Edit, Save hoặc các hành động khác theo cấu hình.

Quy trình tham khảo:

1. Xác định site và project đích.
2. Tạo hoặc chọn group theo vai trò nghiệp vụ.
3. Publish workbook hoặc published data source vào project.
4. Gán permission rule cho group.
5. Kiểm tra quyền kế thừa từ project và nội dung.
6. Thử bằng user đại diện cho từng group.

### 9.2. Row-level security

Nếu người dùng chỉ được xem một vùng, cần áp dụng chính sách lọc theo danh tính hoặc bảng entitlement. Tùy kiến trúc, có thể dùng user filter, entitlement table hoặc cơ chế kiểm soát ở nguồn dữ liệu.

Không coi filter người xem tự chọn là row-level security. Người dùng có thể xóa filter tương tác nếu nó chỉ là một lựa chọn giao diện.

### 9.3. Quyền tải xuống và chỉnh sửa

Phân biệt:

- View: mở và tương tác với view.
- Download Summary Data/Crosstab: xuất dữ liệu tổng hợp hoặc bảng chéo theo quyền.
- Download Full Data: tải dữ liệu chi tiết nếu được cho phép.
- Download Workbook: tải workbook.
- Web Edit/Save: chỉnh sửa hoặc lưu nội dung trên server.

Người xem dashboard thông thường không cần quyền Download Workbook hoặc Web Edit.

### 9.4. Subscription

Tableau subscription có thể gửi ảnh chụp hoặc nội dung theo lịch. Trước khi đăng ký:

- Kiểm tra người nhận có quyền xem view.
- Kiểm tra lịch refresh và thời điểm subscription.
- Xác nhận email/nhóm nhận đúng.
- Đánh giá nội dung ảnh chụp có chứa thông tin nhạy cảm không.
- Kiểm tra subscription còn tồn tại khi người dùng chuyển vị trí.

Subscription là phương thức thông báo/phân phối; nó không thay thế quyền của workbook, view hoặc data source.

## 10. Thiết lập truy cập và phân phối trong Looker

Looker dùng role, permission set, model set, content access và các cơ chế bảo vệ dữ liệu trong LookML.

### 10.1. Role và Model Set

Role kết hợp permission set và model set. Người dùng chỉ được dùng các chức năng và model nằm trong quyền hiệu lực của họ. Kiểm tra cả role trực tiếp và role kế thừa từ group.

### 10.2. Folder và Content Access

Quyền folder quyết định người dùng có thể xem, quản lý hoặc chia sẻ Looks và dashboards trong folder. Dùng group và folder permission để phân phối nội dung theo đơn vị; tránh cấp quyền rộng ở thư mục gốc nếu chỉ cần một dashboard cụ thể.

### 10.3. User Attributes và access_filter

User attribute có thể giới hạn dữ liệu theo vùng, cửa hàng hoặc khách hàng. Ví dụ:

~~~lookml
explore: orders {
  access_filter: {
    field: orders.sales_region
    user_attribute: sales_region
  }
}
~~~

Người dùng chỉ nhận dữ liệu phù hợp với giá trị sales_region hiệu lực. Cần kiểm tra giá trị ở user, group và default. Nếu attribute được access_filter tham chiếu nhưng không có giá trị, truy vấn có thể báo lỗi; không coi đó là kết quả rỗng.

### 10.4. access_grant và field nhạy cảm

access_grant và required_access_grants có thể giới hạn Explore, view, join hoặc field. Ví dụ chỉ Finance được thấy gross_margin. Đây là kiểm soát cấu trúc/field, khác với access_filter vốn giới hạn hàng dữ liệu.

### 10.5. Scheduled Delivery và Embed

Looker hỗ trợ phân phối nội dung theo lịch qua các destination được quản trị viên cho phép, ví dụ email hoặc dịch vụ lưu trữ/tích hợp phù hợp. Trước khi dùng:

- Xác nhận destination được phép.
- Xác nhận người nhận có quyền truy cập nội dung.
- Kiểm tra lịch chạy sau khi dữ liệu sẵn sàng.
- Đánh giá định dạng, dữ liệu xuất và khả năng chuyển tiếp.
- Với nhúng, dùng cơ chế xác thực/SSO và quyền theo người dùng; không nhúng bằng một tài khoản rộng dùng chung.

## 11. Chọn phương thức theo nhóm người nhận

### 11.1. Bảng quyết định

| Nhu cầu | Phương thức ưu tiên | Điều kiện |
|---|---|---|
| Lãnh đạo xem KPI thường xuyên | BI App hoặc dashboard link có xác thực | Quyền xem toàn công ty được phê duyệt |
| Quản lý vùng cần drill-down | Dashboard tương tác có RLS | Danh tính và mapping vùng chính xác |
| Nhân viên cần danh sách công việc | Ứng dụng nghiệp vụ hoặc report có filter theo người dùng | Chỉ trả dữ liệu được giao |
| Tài chính cần đối soát định kỳ | Workspace/BI App và bản chụp đã chốt | Quyền xem chi tiết và lịch lưu trữ |
| Đối tác cần kết quả hợp đồng | Portal có xác thực hoặc file tổng hợp riêng | Phân tách tenant/hợp đồng |
| Cuộc họp cần hồ sơ cố định | PDF có kỳ và thời điểm chốt | Người nhận và nơi lưu được kiểm soát |
| Hệ thống khác cần dữ liệu | API hoặc data feed | Service identity, scope và audit |

### 11.2. Khi có người nhận bên ngoài

Trước khi chia sẻ cho đối tác:

1. Xác nhận hợp đồng và mục đích sử dụng.
2. Xác định dữ liệu nào được phép tiết lộ.
3. Dùng danh tính riêng cho đối tác hoặc cơ chế federation/SSO được phê duyệt.
4. Tách dữ liệu theo hợp đồng, khách hàng hoặc tenant.
5. Không dùng link công khai để thay thế đăng nhập.
6. Đặt thời hạn truy cập và owner chịu trách nhiệm.
7. Ghi nhận việc cấp, gia hạn và thu hồi quyền.

Nếu chỉ cần một bản tổng hợp, tạo artifact riêng đã giảm thiểu dữ liệu thay vì chia sẻ dashboard nội bộ rồi hy vọng người nhận chỉ xem đúng phần cần thiết.

## 12. Quy trình phân phối báo cáo từ đầu đến cuối

~~~mermaid
flowchart TD
    A[Chốt mục đích và KPI] --> B[Phân loại dữ liệu]
    B --> C[Xác định người nhận và mức chi tiết]
    C --> D[Chọn nền tảng và kênh truy cập]
    D --> E[Thiết lập quyền nội dung và dữ liệu]
    E --> F[Kiểm thử bằng tài khoản đại diện]
    F --> G{Quyền và số liệu đúng?}
    G -->|Không| H[Sửa quyền hoặc phạm vi dữ liệu]
    H --> F
    G -->|Có| I[Thiết lập lịch và thông báo]
    I --> J[Theo dõi, rà soát và thu hồi quyền]
~~~

### 12.1. Trước khi phân phối

- Xác nhận KPI, kỳ báo cáo và chủ sở hữu.
- Xác nhận báo cáo đã qua kiểm định số liệu.
- Phân loại dữ liệu và loại bỏ trường không cần thiết.
- Lập danh sách người nhận và group.
- Xác định quyền nội dung, quyền dữ liệu, quyền export và quyền edit.
- Cấu hình lịch sau khi dữ liệu sẵn sàng.

### 12.2. Kiểm thử trước khi gửi

Thử bằng ít nhất:

- Người dùng được phép xem toàn bộ phạm vi dự kiến.
- Người dùng chỉ được xem một phần dữ liệu.
- Người dùng không có quyền.
- Người dùng bên ngoài nếu báo cáo có đối tác.

Kiểm tra cả link, dashboard, filter, export, subscription và quyền truy cập trực tiếp vào model nếu có.

### 12.3. Sau khi phân phối

- Xác nhận người nhận mở được nội dung.
- Theo dõi lỗi subscription hoặc refresh.
- Xử lý yêu cầu cấp quyền qua quy trình.
- Ghi nhận thay đổi danh sách người nhận.
- Rà soát quyền theo chu kỳ.
- Thu hồi quyền khi hết mục đích hoặc hợp đồng.

## 13. Rà soát và thu hồi quyền

Quyền truy cập phải có vòng đời, không cấp một lần rồi để tồn tại vô thời hạn.

### 13.1. Sự kiện cần rà soát

- Nhân viên chuyển phòng ban, vùng hoặc cửa hàng.
- Nhân viên nghỉ việc hoặc tài khoản bị khóa.
- Đối tác kết thúc hợp đồng.
- Dashboard thay đổi mức độ nhạy cảm.
- Một group thay đổi thành viên hoặc owner.
- Báo cáo bị thay thế hoặc ngừng sử dụng.
- Người dùng yêu cầu quyền mới hoặc quyền export.

### 13.2. Chu kỳ rà soát

| Tần suất tham khảo | Công việc |
|---|---|
| Khi có thay đổi nhân sự | Cập nhật group, role và user attribute |
| Hàng tháng | Rà soát người nhận bên ngoài và lịch phân phối |
| Hàng quý | Chủ sở hữu nghiệp vụ xác nhận lại group và quyền |
| Khi đổi dữ liệu nhạy cảm | Đánh giá lại phân loại và quyền trước khi publish |
| Khi ngừng báo cáo | Tắt lịch, thu hồi link/quyền và lưu trữ theo chính sách |

Tần suất cụ thể theo chính sách bảo mật và mức rủi ro của tổ chức.

### 13.3. Checklist thu hồi

1. Xác nhận người dùng hoặc đối tác không còn nhu cầu.
2. Gỡ quyền trực tiếp.
3. Gỡ khỏi group cấp quyền.
4. Thu hồi link chia sẻ hoặc token/credential liên quan.
5. Hủy subscription và lịch gửi.
6. Chuyển ownership nếu người sở hữu rời tổ chức.
7. Kiểm tra quyền còn lại qua group khác.
8. Ghi thời điểm và người phê duyệt thu hồi.

Xóa một quyền trực tiếp chưa chắc thu hồi toàn bộ quyền nếu người dùng còn được cấp qua group hoặc workspace role khác.

## 14. Lỗi thường gặp khi phân phối báo cáo

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gửi link nhưng chưa cấp quyền | Người nhận không mở được báo cáo | Kiểm tra danh tính, group và quyền nội dung |
| Cấp quyền cho cả workspace để xem một dashboard | Người nhận thấy hoặc sửa nhiều nội dung hơn cần thiết | Dùng App, project, folder hoặc group có phạm vi hẹp |
| Dùng filter giao diện thay cho RLS | Người dùng có thể xóa filter và xem dữ liệu ngoài phạm vi | Áp dụng RLS hoặc entitlement ở model/nguồn |
| Gửi cùng một file cho mọi nhóm | Lộ dữ liệu chi tiết không cần thiết | Tạo phiên bản theo vai trò hoặc dùng dashboard có quyền dữ liệu |
| Cho phép Anyone/Public link | Dữ liệu có thể bị truy cập ngoài tổ chức | Dùng link có xác thực; chỉ công khai nội dung đã phê duyệt |
| Cấp quyền Edit cho người chỉ xem | Người dùng có thể sửa hoặc làm hỏng nội dung | Chỉ cấp View; tách author group |
| Cho phép export không giới hạn | Dữ liệu rời khỏi nền tảng và khó thu hồi | Tắt hoặc giới hạn export theo nhu cầu |
| Gửi file đính kèm thay vì link cập nhật | Bản cũ tiếp tục được lưu và chuyển tiếp | Ưu tiên link bảo mật; ghi kỳ và thời điểm cho bản chụp |
| Lịch gửi chạy trước refresh | Người nhận nhận số liệu cũ hoặc thiếu | Phụ thuộc lịch gửi vào refresh và kiểm định |
| Dùng tài khoản cá nhân làm owner | Lịch hoặc credentials hỏng khi tài khoản bị khóa | Chuyển ownership sang nhóm/tài khoản dịch vụ được quản trị |
| Không kiểm tra RLS bằng user thật | Admin thấy đúng nhưng nhân viên thấy sai phạm vi | Thử bằng tài khoản đại diện cho từng role |
| Không rà soát quyền kế thừa | User vẫn truy cập qua group khác | Kiểm tra toàn bộ group, role và quyền hiệu lực |
| Không thu hồi subscription | Người cũ tiếp tục nhận báo cáo | Rà soát danh sách nhận và hủy subscription |
| Nhúng báo cáo bằng identity rộng dùng chung | Người xem có thể nhận dữ liệu của tenant khác | Dùng SSO/identity theo người dùng và kiểm tra tenant scope |

## 15. Bài thực hành có đáp án

Một công ty phân phối báo cáo doanh thu cho bốn nhóm:

| Nhóm | Nhu cầu |
|---|---|
| Ban điều hành | Xem doanh thu toàn công ty theo tháng và vùng |
| Giám đốc vùng | Xem chi tiết cửa hàng trong vùng mình phụ trách |
| Nhân viên bán hàng | Xem đơn được giao cho cá nhân |
| Đối tác A | Xem doanh thu tổng hợp của sản phẩm thuộc hợp đồng A |

Báo cáo có các trường: Region, Store, Salesperson, Customer Name, Order ID, Net Sales, Discount và Gross Margin. Dashboard được xây dựng trong Power BI; dữ liệu nguồn cũng có một workbook Excel dùng cho đối soát.

Chính sách:

- Ban điều hành được xem tổng hợp toàn công ty.
- Giám đốc vùng chỉ xem vùng được gán.
- Nhân viên chỉ xem đơn thuộc phạm vi được giao.
- Đối tác A không được xem tên khách hàng, nhân viên, đơn hàng chi tiết hoặc biên lợi nhuận.
- Chỉ Finance và Ban điều hành được xem Gross Margin.

### Yêu cầu

1. Xác định phương thức truy cập phù hợp cho từng nhóm.
2. Nên phân phối dashboard cho Ban điều hành qua workspace hay App?
3. Cần áp dụng kiểm soát nào để Giám đốc vùng chỉ xem đúng vùng?
4. Nhân viên bán hàng cần quyền nào để xem đơn được giao?
5. Đối tác A nên nhận dashboard nội bộ hay báo cáo tổng hợp riêng?
6. Có nên bật Download underlying data cho tất cả người dùng không?
7. Nêu các bước kiểm thử trước khi gửi link.
8. Khi một giám đốc vùng chuyển sang vùng khác, cần rà soát những gì?

### Đáp án tự đối chiếu

**1. Phương thức:**

- Ban điều hành: Power BI App có audience riêng, xem tổng hợp toàn công ty.
- Giám đốc vùng: App hoặc report có RLS theo vùng.
- Nhân viên: ứng dụng nghiệp vụ hoặc report có RLS theo Salesperson/assignment.
- Đối tác A: portal xác thực hoặc bản tổng hợp riêng đã loại trường không thuộc hợp đồng.

**2. Ban điều hành:** Ưu tiên App. Workspace dành cho nhóm phát triển và quản trị nội dung; người xem không cần Member/Contributor.

**3. Giám đốc vùng:** Dynamic RLS dựa trên bảng ánh xạ danh tính với Region; kiểm thử bằng tài khoản Viewer thực tế.

**4. Nhân viên:** Cấp quyền xem report/app và giới hạn dữ liệu theo assignment; không cấp quyền sửa model hoặc workspace nếu không cần.

**5. Đối tác A:** Dùng portal có xác thực hoặc báo cáo riêng theo hợp đồng, chỉ chứa dữ liệu tổng hợp sản phẩm thuộc phạm vi A. Không chia sẻ dashboard nội bộ đầy đủ.

**6. Download underlying data:** Không bật cho tất cả. Chỉ cấp khi có nhu cầu được phê duyệt, dữ liệu phù hợp và kiểm soát lưu trữ.

**7. Kiểm thử:** Thử user toàn công ty, user vùng, user bán hàng, user không có quyền và đối tác; kiểm tra link, audience, RLS, field nhạy cảm, export, subscription và thời điểm dữ liệu.

**8. Chuyển vùng:** Cập nhật group/role hoặc mapping RLS, kiểm tra quyền kế thừa cũ, thử dữ liệu vùng mới và xác nhận vùng cũ không còn truy cập được.

## 16. Checklist trước khi phát hành báo cáo

- [ ] Xác định quyết định nghiệp vụ mà báo cáo hỗ trợ.
- [ ] Lập danh sách người nhận và chủ sở hữu nhóm.
- [ ] Phân biệt người nhận thông báo với người được cấp quyền.
- [ ] Phân loại dữ liệu và kiểm tra trường nhạy cảm.
- [ ] Xác định mức tổng hợp/chi tiết cần thiết cho từng nhóm.
- [ ] Chọn phương thức truy cập và kênh phân phối phù hợp.
- [ ] Xác nhận danh tính và group của người nhận.
- [ ] Cấu hình quyền nội dung, model, field và row-level access.
- [ ] Kiểm tra quyền export, download, edit và reshare.
- [ ] Thử bằng user đại diện, bao gồm user không có quyền.
- [ ] Kiểm tra dashboard, file xuất và email không chứa dữ liệu ngoài phạm vi.
- [ ] Chốt lịch sau refresh và kiểm định dữ liệu.
- [ ] Hiển thị kỳ báo cáo, watermark và timezone.
- [ ] Xác định owner, support contact và quy trình cấp quyền.
- [ ] Thiết lập chu kỳ rà soát và thu hồi quyền.
- [ ] Lưu bằng chứng phê duyệt và cấu hình phân phối.

**Kết luận:** Phân phối báo cáo bắt đầu từ nhu cầu quyết định của người nhận, sau đó mới chọn mức dữ liệu, phương thức truy cập và kênh thông báo. Dùng group và role để quản lý danh tính, quyền nội dung để kiểm soát dashboard, RLS/OLS hoặc cơ chế tương ứng để giới hạn dữ liệu, và quyền export riêng cho file tải xuống. Luôn thử bằng người dùng đại diện trước khi gửi; rà soát và thu hồi quyền khi vai trò hoặc mục đích truy cập thay đổi.
