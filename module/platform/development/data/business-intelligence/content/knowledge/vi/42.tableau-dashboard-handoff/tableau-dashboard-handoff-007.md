# Xuất bản workbook, nguồn dùng chung và thiết lập quyền truy cập

> **Chương:** Bàn giao dashboard Tableau  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một workbook chạy đúng trên Tableau Desktop chưa có nghĩa là đã sẵn sàng cho người khác sử dụng. Khi xuất bản lên Tableau Server hoặc Tableau Cloud, nhóm BI còn phải quyết định nguồn dữ liệu được nhúng hay được chia sẻ riêng, cấu hình xác thực, lịch làm mới, project đích và quyền của từng nhóm người dùng.

Bài này hướng dẫn xuất bản một published data source dùng chung trước, sau đó xuất bản workbook tham chiếu nguồn đó. Bạn sẽ thiết lập quyền cho nhóm tác giả và người xem, kiểm tra quyền Connect trên nguồn dữ liệu, xác minh lịch refresh và bàn giao cho người dùng bằng tài khoản thử nghiệm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt workbook dùng embedded data source với workbook dùng published data source.
2. Chọn cấu trúc project để lưu nguồn dữ liệu và workbook.
3. Chuẩn bị workbook, extract, live connection và credentials trước khi publish.
4. Xuất bản published data source để nhiều workbook có thể tái sử dụng.
5. Xuất bản workbook tham chiếu đúng nguồn dữ liệu dùng chung.
6. Phân biệt site role với quyền trên project, workbook và data source.
7. Cấp quyền theo nhóm, theo nguyên tắc tối thiểu.
8. Hiểu quyền Connect, Download Data Source, View, Web Edit và Download Workbook.
9. Thiết lập lịch refresh cho extract và phân biệt Tableau Server, Tableau Cloud, Bridge.
10. Kiểm thử bằng tài khoản tác giả và người xem trước khi bàn giao.
11. Ghi lại chủ sở hữu, credentials, lịch refresh và quy trình xử lý lỗi.

## 2. Tình huống bàn giao

Nhóm BI xây dựng dashboard doanh thu bán hàng cho ba nhóm sử dụng:

- **BI Authors:** phát triển workbook và quản lý nguồn dữ liệu dùng chung.
- **Sales Managers:** xem dashboard, lọc theo khu vực và xuất báo cáo tóm tắt khi được phê duyệt.
- **Sales Viewers:** xem dashboard đã phát hành, không chỉnh sửa workbook và không tải toàn bộ dữ liệu nguồn.

Tài sản Tableau:

| Tài sản | Tên ví dụ | Mục đích |
|---|---|---|
| Project | `Sales Analytics` | Nơi lưu nội dung BI đã được phê duyệt |
| Published data source | `Sales Core` | Nguồn bán hàng dùng chung |
| Workbook | `Sales Performance` | Dashboard doanh thu |
| View | `Executive Overview` | Trang tổng quan cho người xem |

Luồng xuất bản:

~~~text
Nguồn nghiệp vụ
      |
      v
Project: Sales Analytics
      |
      +--> Published Data Sources / Sales Core
      |
      +--> Workbooks / Sales Performance
                    |
                    v
          App / người dùng được cấp quyền
~~~

Tách nguồn dữ liệu khỏi workbook giúp nhiều workbook dùng chung định nghĩa trường, calculated field và logic kết nối. Khi nguồn được cập nhật, các workbook tham chiếu có thể sử dụng cùng một định nghĩa thay vì mỗi workbook giữ một bản sao riêng.

## 3. Chọn embedded hay published data source

Tableau hỗ trợ hai cách phổ biến để workbook truy cập dữ liệu:

| Cách dùng | Đặc điểm | Khi phù hợp |
|---|---|---|
| Embedded data source | Kết nối và cấu hình nguồn nằm trong workbook | Workbook độc lập, thử nghiệm hoặc nguồn chỉ phục vụ một báo cáo |
| Published data source | Nguồn được xuất bản thành tài sản riêng trên Server/Cloud và workbook kết nối tới tài sản đó | Nhiều workbook cần dùng chung dữ liệu và định nghĩa |

**Embedded data source** thuận tiện khi workbook có vòng đời riêng. Người phát triển có thể publish workbook cùng extract hoặc cấu hình kết nối. Tuy nhiên, nếu nhiều workbook cần cùng một logic dữ liệu, mỗi workbook có thể dần có calculated field, filter và cấu hình refresh khác nhau.

**Published data source** phù hợp khi doanh nghiệp muốn quản lý tập trung:

- Kết nối tới database hoặc file nguồn.
- Extract hoặc live connection.
- Calculated fields dùng chung.
- Metadata, tên trường và mô tả nghiệp vụ.
- Credentials và lịch refresh theo chính sách.
- Quyền Connect cho các nhóm sử dụng.

Published data source không tự động làm mọi workbook đồng nhất. Workbook vẫn có thể chứa calculated field riêng, filter riêng và cách trình bày riêng. Hãy thống nhất chỉ số cốt lõi trong nguồn dùng chung hoặc tài liệu định nghĩa KPI.

Một file `.twbx` (packaged workbook) có thể đóng gói workbook cùng extract, file cục bộ, hình ảnh hoặc tài nguyên liên quan. File này hữu ích khi trao đổi hoặc lưu trữ, nhưng không thay thế published data source dùng chung trên Server/Cloud.

## 4. Chuẩn bị trước khi xuất bản

Trước khi publish, người phát triển cần hoàn tất:

1. Kiểm tra tên workbook, tên worksheet và tên dashboard dễ hiểu.
2. Xác nhận các KPI, đơn vị, bộ lọc mặc định và thời điểm dữ liệu.
3. Kiểm tra workbook không còn đường dẫn file cục bộ chỉ tồn tại trên máy tác giả.
4. Xác nhận nguồn dữ liệu có thể truy cập từ môi trường Server/Cloud.
5. Xác định dùng live connection hay extract.
6. Kiểm tra extract không chứa trường hoặc dòng dữ liệu không cần chia sẻ.
7. Kiểm tra calculated field và relationship/join.
8. Loại bỏ sheet thử nghiệm, dữ liệu mẫu và thông tin nhạy cảm không cần thiết.
9. Xác nhận tên project đích và người chịu trách nhiệm vận hành.
10. Chuẩn bị nhóm người dùng và ma trận quyền đã được chủ dữ liệu phê duyệt.

Nếu nguồn là Excel/CSV trên máy cá nhân, Tableau Server/Cloud không thể mặc nhiên đọc đường dẫn cục bộ đó sau khi publish. Chuyển nguồn sang vị trí được phép truy cập, publish extract hoặc thiết lập Bridge theo kiến trúc đã chọn.

## 5. Tạo cấu trúc project

Trên Tableau Server hoặc Tableau Cloud, project là nơi tổ chức workbook và data source. Một cấu trúc đơn giản:

~~~text
Sales Analytics
├── Published Data Sources
│   └── Sales Core
└── Workbooks
    └── Sales Performance
~~~

Trong ví dụ này, tạo hai project con:

- `Sales Analytics / Published Data Sources`
- `Sales Analytics / Workbooks`

Không cần tạo nhiều project chỉ để tạo cảm giác phân tầng. Chọn cấu trúc sao cho người dùng dễ tìm tài sản và quản trị viên dễ áp dụng quyền.

Trước khi publish, xác định:

- Project nào chứa published data source.
- Project nào chứa workbook.
- Ai là project leader hoặc content owner.
- Quyền được khóa theo project hay cho phép tùy chỉnh trên từng tài sản.

Project có thể dùng quyền **locked** để nội dung con kế thừa quy tắc từ project, hoặc **customizable** để chủ sở hữu/quản trị viên điều chỉnh quyền riêng cho từng workbook hay data source. Cấu hình locked giúp kiểm soát đồng nhất; customizable phù hợp khi từng nội dung có yêu cầu khác nhau.

## 6. Xuất bản published data source

Thực hiện trên Tableau Desktop:

1. Mở workbook có kết nối dữ liệu đã được kiểm tra.
2. Trong Data pane, chọn data source cần chia sẻ.
3. Mở menu của data source và chọn **Publish to Server** (tên menu có thể khác nhẹ theo phiên bản).
4. Đăng nhập đúng site Tableau Server/Cloud.
5. Chọn project đích `Sales Analytics / Published Data Sources`.
6. Đặt tên rõ ràng, ví dụ `Sales Core`.
7. Viết mô tả về grain, phạm vi dữ liệu, chủ sở hữu và thời điểm cập nhật.
8. Chọn kiểu kết nối và xác thực phù hợp.
9. Chọn publish extract hoặc live connection theo thiết kế.
10. Rà soát quyền truy cập trước khi hoàn tất.

Sau khi publish, mở data source trên Server/Cloud và kiểm tra:

- Tên và mô tả đúng.
- Kết nối không báo lỗi.
- Số dòng hoặc tổng kiểm soát khớp nguồn.
- Người dùng thuộc nhóm được phép có thể kết nối.
- Người dùng không được phép không thể tải hoặc truy cập ngoài chính sách.

Nếu publish một data source mới có cùng tên với nguồn đã tồn tại, xác nhận rõ thao tác tạo mới hay ghi đè. Không ghi đè nguồn dùng chung đang phục vụ workbook production nếu chưa kiểm tra tác động và được chủ sở hữu chấp thuận.

## 7. Chọn live connection hay extract

| Tiêu chí | Live connection | Extract |
|---|---|---|
| Dữ liệu | Truy vấn nguồn khi người dùng tương tác | Dữ liệu được lưu trong extract trên Tableau |
| Độ mới | Phụ thuộc khả năng truy vấn và cập nhật của nguồn | Phụ thuộc lần refresh gần nhất |
| Hiệu năng | Phụ thuộc database, mạng và truy vấn | Thường phản hồi nhanh với dữ liệu đã trích xuất |
| Vận hành | Cần nguồn luôn sẵn sàng và kết nối ổn định | Cần quản lý lịch refresh và trạng thái extract |
| Bảo mật | Cần kiểm tra xác thực và quyền ở nguồn | Cần kiểm soát dữ liệu đã sao chép vào extract và quyền tải |

Chọn live khi nguồn có khả năng phục vụ truy vấn ổn định, yêu cầu độ mới cao và kiến trúc xác thực đã được kiểm tra. Chọn extract khi cần hiệu năng dự đoán được, giảm tải truy vấn hoặc dữ liệu chỉ cần cập nhật theo lịch.

Extract không phải là bản sao lưu vô hại. Nó có thể chứa dữ liệu chi tiết được lấy từ nguồn. Trước khi publish, chỉ đưa vào extract những dòng và cột cần thiết; rà soát quyền Download Full Data và Download Data Source.

## 8. Cấu hình credentials và xác thực

Khi publish data source, Tableau có thể yêu cầu xác định cách người dùng hoặc Server/Cloud xác thực với nguồn:

- Embedded credentials nếu connector và chính sách tổ chức cho phép.
- Prompt user để từng người dùng đăng nhập bằng tài khoản của họ.
- OAuth hoặc phương thức xác thực được connector hỗ trợ.
- Service account được quản lý riêng cho tác vụ refresh hoặc truy vấn dùng chung.

Chọn phương thức theo yêu cầu bảo mật và khả năng connector. Không ghi mật khẩu vào calculated field, ghi chú workbook, tên file hoặc tài liệu bàn giao.

Nguyên tắc:

1. Ưu tiên tài khoản dịch vụ có quyền tối thiểu cho kết nối dùng chung.
2. Không dùng tài khoản cá nhân của tác giả làm danh tính vận hành dài hạn nếu có phương án service account được phê duyệt.
3. Xác định ai quản lý OAuth token, mật khẩu và chu kỳ xoay vòng credentials.
4. Kiểm tra người xem có cần tự xác thực với database hay truy vấn bằng credentials được quản lý tập trung.
5. Xác minh hành vi thực tế bằng một tài khoản người xem, không chỉ bằng tài khoản publisher.

Embedded credentials có thể cho phép nhiều người xem truy vấn nguồn bằng danh tính được lưu trên tài sản Tableau. Điều đó không đồng nghĩa mọi người được phép tải credentials hoặc dữ liệu thô. Quyền truy cập nội dung Tableau và quyền truy cập database là hai lớp cần được thiết kế riêng.

## 9. Xuất bản workbook tham chiếu nguồn dùng chung

Sau khi published data source `Sales Core` đã sẵn sàng:

1. Mở workbook `Sales Performance` trên Tableau Desktop.
2. Xác nhận workbook đang dùng published data source `Sales Core`, không còn trỏ về bản embedded hoặc file cục bộ ngoài dự kiến.
3. Chọn **Server → Publish Workbook**.
4. Đăng nhập đúng site.
5. Chọn project `Sales Analytics / Workbooks`.
6. Đặt tên workbook và mô tả ngắn gọn.
7. Chọn các sheet/dashboard cần publish.
8. Kiểm tra tùy chọn hiển thị sheet dưới dạng tab nếu người dùng cần điều hướng.
9. Kiểm tra data source connection, credentials và extract/live settings.
10. Rà soát quyền workbook và publish.

Sau khi publish, mở workbook trên trình duyệt:

- Dashboard tải được.
- Bộ lọc hoạt động đúng.
- Tổng số và KPI khớp bản Desktop.
- Không xuất hiện cảnh báo missing connection hoặc authentication.
- Workbook thực sự sử dụng `Sales Core`.
- Người xem mục tiêu mở được nội dung theo quyền được cấp.

Không dùng một workbook mới với data source nhúng riêng nếu yêu cầu bàn giao là nhiều workbook cùng dùng `Sales Core`. Kiểm tra tên và đường dẫn nguồn trong workbook đã publish để tránh vô tình tạo một bản sao không được quản trị.

## 10. Site role khác với content permissions

Site role quy định mức năng lực tối đa mà một người có thể có trên site. Quyền trên project, workbook và data source xác định người đó được làm gì với từng nội dung.

Các site role thường gặp:

| Site role | Vai trò tổng quát |
|---|---|
| Creator | Kết nối dữ liệu, tạo và publish nội dung theo quyền được cấp |
| Explorer (can publish) | Khám phá, chỉnh sửa và publish nội dung trong phạm vi quyền |
| Explorer | Tương tác và phân tích nội dung đã publish theo quyền |
| Viewer | Xem và tương tác với nội dung được chia sẻ |
| Unlicensed | Không có quyền tiêu thụ nội dung yêu cầu license |

Tên role và năng lực cụ thể có thể khác theo phiên bản, loại license, cấu hình site và tính năng được bật. Site role không tự cấp quyền trên mọi project; người dùng vẫn cần được cấp quyền nội dung phù hợp.

Một người có site role Creator nhưng không có quyền vào project vẫn không tự động xem được workbook trong project đó. Ngược lại, cấp quyền View trên workbook không biến người dùng Viewer thành tác giả có thể publish hoặc chỉnh sửa nội dung.

## 11. Quyền trên workbook và published data source

Quyền được gán qua project, nhóm hoặc người dùng. Tên capability có thể thay đổi theo loại nội dung và phiên bản Tableau; hãy kiểm tra đúng màn hình Permissions của tài sản.

### 11.1. Workbook

Các capability thường cần cân nhắc:

| Capability | Ý nghĩa | Dùng cho |
|---|---|---|
| View | Mở workbook và các view được phép | Người xem |
| Filter | Tương tác bộ lọc nếu capability này được quản lý riêng | Người xem cần lọc |
| Export Image/PDF | Xuất ảnh hoặc PDF của view | Người xem cần báo cáo tĩnh |
| Download Summary Data | Tải dữ liệu tóm tắt | Chỉ nhóm được duyệt |
| Download Full Data | Tải dữ liệu chi tiết | Chỉ khi có nhu cầu và phê duyệt |
| Download Workbook | Tải workbook để mở/chỉnh sửa theo khả năng được cấp | Tác giả hoặc nhóm được duyệt |
| Web Edit / Save | Chỉnh sửa và lưu nội dung trên web | Nhóm tác giả |
| Set Permissions | Thay đổi quyền nội dung | Quản trị viên/chủ thể được ủy quyền |

Người xem thông thường cần View và các capability tương tác cần thiết. Không bật Download Full Data, Download Workbook hoặc Web Edit theo mặc định.

### 11.2. Published data source

Các capability quan trọng:

| Capability | Ý nghĩa | Dùng cho |
|---|---|---|
| Connect | Dùng published data source trong workbook hoặc công cụ được hỗ trợ | Workbook và người dùng cần truy cập nguồn |
| Download Data Source | Tải bản data source về máy | Tác giả hoặc nhóm được phê duyệt |
| Save | Lưu thay đổi đối với data source theo quyền được cấp | Chủ sở hữu/nhóm quản lý |
| Set Permissions | Thay đổi quyền data source | Quản trị viên/chủ thể được ủy quyền |

Khi workbook tham chiếu published data source, người dùng cần quyền View trên workbook và quyền Connect phù hợp trên data source. Chỉ cấp Connect không có nghĩa người dùng được tải toàn bộ data source; Download Data Source là capability riêng.

## 12. Thiết kế ma trận quyền theo nhóm

Ví dụ ma trận tối thiểu cho `Sales Analytics`:

| Nhóm | Project / Workbook | Published data source | Mục tiêu |
|---|---|---|---|
| BI Authors | Publish, View, Web Edit/Save và quản lý nội dung theo phân công | Connect, Save và quản lý nguồn theo phân công | Phát triển và bảo trì |
| Sales Managers | View, Filter, Export PDF/Image nếu được duyệt | Connect | Xem và tương tác |
| Sales Viewers | View, Filter theo nhu cầu | Connect | Chỉ tiêu thụ dashboard |
| Người dùng không thuộc nhóm | Không có quyền | Không có quyền | Không truy cập |

Với Sales Managers và Sales Viewers, không cấp Download Data Source, Download Full Data, Download Workbook hoặc Web Edit nếu không có nhu cầu đã được phê duyệt.

BI Authors chỉ cần Download Data Source khi nhiệm vụ yêu cầu tải published source về Tableau Desktop để chỉnh sửa hoặc kiểm tra. Cấp capability này cho người duy trì nguồn được chỉ định; quyền Save/Overwrite và Set Permissions cũng chỉ giao cho chủ sở hữu hoặc người được ủy quyền.

Nếu người xem không cần tự tạo workbook từ nguồn dùng chung, không cấp quyền tải data source. Nếu người xem chỉ mở workbook đã publish, cấp đúng quyền để workbook truy vấn nguồn và tương tác theo thiết kế.

### 12.1. Cấp quyền qua group

Thực hiện:

1. Tạo hoặc xác nhận các nhóm BI Authors, Sales Managers, Sales Viewers trong hệ thống danh tính của tổ chức.
2. Thêm nhóm vào project permissions.
3. Gán capability cho từng nhóm theo ma trận.
4. Kiểm tra quyền hiệu lực trên workbook và data source.
5. Kiểm tra người dùng thuộc nhiều nhóm để phát hiện quyền cộng dồn ngoài dự kiến.
6. Hạn chế cấp quyền trực tiếp cho từng cá nhân vì khó duy trì khi nhân sự thay đổi.

Tableau có thể áp dụng quyền từ nhiều nhóm và quyền trực tiếp. Một cấu hình Allow ở nhóm này không đảm bảo người dùng có quyền nếu một rule khác áp dụng Deny. Tránh tạo rule mâu thuẫn; kiểm tra Effective Permissions bằng danh tính thử nghiệm.

## 13. Project permissions: Locked và Customizable

**Locked to project:** workbook và data source trong project kế thừa quyền từ project. Người quản lý kiểm soát tập trung; content owner không tùy ý thay đổi quyền riêng cho từng tài sản trong phạm vi bị khóa.

**Customizable:** nội dung có thể được cấp quyền riêng ngoài các rule ở project, tùy cấu hình và quyền quản trị. Cách này linh hoạt nhưng cần quy trình rà soát để tránh một workbook vô tình mở rộng quyền hơn phần còn lại.

Lựa chọn:

- Dùng Locked cho project có chuẩn bảo mật đồng nhất, ví dụ toàn bộ dashboard bán hàng chỉ cho phép xem.
- Dùng Customizable khi có workbook cần nhóm người xem khác nhau hoặc nguồn dữ liệu cần quyền Connect riêng.
- Không chuyển từ Locked sang Customizable chỉ để xử lý một lỗi truy cập trước khi hiểu rule đang kế thừa.
- Khi thay đổi cấu hình project, kiểm tra lại các tài sản con vì quyền hiệu lực có thể thay đổi hàng loạt.

Nếu cần một tài sản nhạy cảm, cân nhắc đặt nó trong project riêng có quyền chặt chẽ thay vì tạo nhiều ngoại lệ khó kiểm toán trong project rộng.

## 14. Thiết lập extract refresh và lịch cập nhật

Nếu published data source dùng extract, cần xác định:

- Full refresh hay incremental refresh.
- Tần suất cập nhật.
- Giờ chạy và múi giờ.
- Credentials được dùng khi refresh.
- Ai nhận thông báo khi refresh thất bại.
- Nguồn có sẵn sàng tại thời điểm chạy không.

Quy trình:

1. Publish data source dưới dạng extract.
2. Mở trang data source trên Tableau Server/Cloud.
3. Vào tab Extract Refreshes hoặc mục lịch refresh tương ứng.
4. Chọn schedule được quản trị viên cho phép.
5. Xác nhận authentication/credentials đã lưu hoặc cấu hình.
6. Chạy refresh thử.
7. Kiểm tra Last Refresh, trạng thái và thời điểm dữ liệu.
8. Đối chiếu một vài tổng kiểm soát sau refresh.

Incremental refresh chỉ phù hợp khi có trường xác định phần dữ liệu mới và dữ liệu cũ không cần sửa lại ngoài phạm vi incremental. Nếu giao dịch cũ có thể được cập nhật hoặc xóa, cần thiết kế cửa sổ refresh lại hoặc full refresh theo yêu cầu nguồn.

Không ghi “real-time” cho dashboard dùng extract chạy theo lịch mỗi ngày. Hãy hiển thị Last refreshed hoặc thời điểm dữ liệu gần nhất để người dùng hiểu độ mới.

## 15. Tableau Server, Tableau Cloud và Bridge

Khả năng refresh phụ thuộc nơi Tableau chạy và nơi đặt nguồn dữ liệu:

| Kiến trúc | Điều cần kiểm tra |
|---|---|
| Tableau Server + database nội bộ | Server có mạng và driver để truy cập database không? |
| Tableau Server + file dùng chung | Tài khoản chạy dịch vụ có quyền đọc đường dẫn file không? |
| Tableau Cloud + nguồn public/cloud | Cloud có thể truy cập trực tiếp theo connector và xác thực được hỗ trợ không? |
| Tableau Cloud + nguồn private/on-premises | Có cần Tableau Bridge để truy cập và refresh không? |

Tableau Cloud không tự truy cập được mọi database hoặc file nằm trong mạng riêng của doanh nghiệp. Tableau Bridge có thể đóng vai trò cầu nối cho nguồn private, hỗ trợ live query hoặc extract refresh theo cấu hình và loại connector.

Nếu dùng Bridge:

1. Chọn máy hoặc pool Bridge do tổ chức quản lý.
2. Xác nhận máy luôn hoạt động và có kết nối tới nguồn.
3. Cấu hình service account, driver và credentials cần thiết.
4. Đăng ký data source hoặc lịch refresh với Bridge theo hướng dẫn của quản trị viên.
5. Chạy thử và kiểm tra trạng thái.
6. Có người chịu trách nhiệm khi máy Bridge, mạng hoặc credentials gặp sự cố.

Không giả định việc publish extract lần đầu đồng nghĩa các lần refresh sau sẽ tự chạy. Kiểm tra riêng nguồn, credentials, Bridge và schedule.

## 16. Kiểm thử sau khi publish bằng tài khoản thực

Không chỉ kiểm tra bằng tài khoản Creator hoặc Site Admin vì tài khoản đó thường có quyền rộng hơn người xem.

Tạo hoặc sử dụng tài khoản thử nghiệm thuộc từng nhóm. Cấp site role phù hợp cho từng tài khoản trước khi thử, rồi xác nhận group membership và quyền project:

| Tài khoản thử | Thành viên nhóm | Kết quả mong đợi |
|---|---|---|
| `author.test` | BI Authors | Mở, chỉnh sửa hoặc publish theo quyền được cấp |
| `manager.test` | Sales Managers | Mở dashboard, dùng filter, export đúng capability |
| `viewer.test` | Sales Viewers | Mở và tương tác; không chỉnh sửa hoặc tải nguồn |
| `outside.test` | Không thuộc nhóm | Không thấy project/workbook/data source |

Với mỗi tài khoản:

1. Đăng nhập bằng phiên trình duyệt riêng hoặc profile riêng.
2. Mở đúng site và project.
3. Thử mở workbook từ project.
4. Kiểm tra dashboard, filter và tổng KPI.
5. Thử mở published data source trực tiếp nếu vai trò cho phép.
6. Thử các hành động bị giới hạn như Web Edit, Download Workbook, Download Data Source.
7. Ghi lại thao tác được phép và bị từ chối.

Đối với workbook dùng published data source, nếu workbook mở được nhưng báo không có quyền kết nối dữ liệu, kiểm tra Connect trên data source. Nếu người dùng mở được nguồn nhưng không mở được workbook, kiểm tra View trên workbook/project.

## 17. Kiểm tra dữ liệu, refresh và đường dẫn sau publish

Hoàn tất kiểm thử chức năng:

- Mở dashboard trong trình duyệt.
- So sánh tổng doanh thu và số dòng kiểm soát với Tableau Desktop.
- Thử các bộ lọc mặc định và bộ lọc người dùng.
- Kiểm tra tooltip, drill-down và navigation.
- Xác nhận workbook dùng đúng published data source.
- Kiểm tra Last Refresh và lịch refresh kế tiếp.
- Chạy refresh thử nếu dùng extract.
- Xác nhận không có đường dẫn file local bị sót.
- Kiểm tra export theo đúng quyền.

Nếu workbook mở được nhưng số liệu trống hoặc sai, lần lượt kiểm tra connection, credentials, extract refresh, filter context và quyền Connect. Không vội publish lại workbook trước khi biết lỗi nằm ở nguồn hay ở quyền.

## 18. Bàn giao vận hành và quản lý thay đổi

Ghi lại các thông tin sau trong tài liệu bàn giao nội bộ:

| Hạng mục | Nội dung cần bàn giao |
|---|---|
| Site và project | Tên site, project path và môi trường |
| Workbook | Tên, URL, owner và phiên bản phát hành |
| Published data source | Tên, URL, owner và các workbook phụ thuộc |
| Connection | Live/extract, loại nguồn và phương thức xác thực |
| Credentials | Chủ thể quản lý, nơi quản lý an toàn và quy trình xoay vòng |
| Refresh | Full/incremental, schedule, múi giờ, người nhận cảnh báo |
| Bridge | Máy/pool, người vận hành và quy trình xử lý sự cố nếu dùng |
| Permissions | Nhóm, site role, project rule và capability đặc biệt |
| Data quality | Tổng kiểm soát, thời điểm dữ liệu và cách đối soát |
| Support | Đầu mối nghiệp vụ, đầu mối BI và quản trị Tableau |

Khi thay đổi published data source:

1. Xác định workbook nào đang phụ thuộc vào nguồn.
2. Kiểm tra thay đổi schema, tên trường, calculated field và kiểu dữ liệu.
3. Thử trên môi trường QA hoặc bản sao được phê duyệt.
4. Thông báo người sở hữu workbook bị ảnh hưởng.
5. Publish/overwrite theo quy trình change management.
6. Kiểm tra tất cả workbook phụ thuộc sau thay đổi.

Không đổi tên hoặc xóa published data source đang được nhiều workbook dùng mà chưa kiểm kê dependency. Một thay đổi ở nguồn dùng chung có thể ảnh hưởng đồng thời nhiều dashboard.

## 19. Lỗi thường gặp khi publish và cấp quyền

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Workbook mở nhưng không hiện dữ liệu | Credentials không hợp lệ hoặc nguồn không truy cập được | Kiểm tra authentication, connection và log |
| Người xem mở workbook nhưng báo thiếu quyền nguồn | Thiếu Connect trên published data source | Cấp Connect cho nhóm tiêu thụ |
| Tác giả tải được nguồn nhưng người xem cũng tải được | Download Data Source được cấp quá rộng | Thu hồi capability không cần thiết |
| Dashboard chỉ chạy trên máy tác giả | Đường dẫn file cục bộ hoặc driver không có trên Server/Bridge | Chuyển nguồn sang vị trí được hỗ trợ |
| Extract không cập nhật | Chưa có schedule, credentials hết hạn hoặc Bridge offline | Kiểm tra Last Refresh, schedule và Bridge |
| Workbook dùng sai bản nguồn | Vẫn giữ embedded source hoặc tham chiếu data source khác | Kiểm tra connection trong workbook đã publish |
| Người xem chỉnh sửa được workbook | Có Web Edit/Save hoặc quyền workspace cao hơn cần thiết | Rà soát site role, group và effective permissions |
| Người dùng không thấy project | Chưa có quyền View hoặc site role/license không phù hợp | Kiểm tra project permission và site role |
| Quyền thay đổi bất ngờ sau publish | Project locked/customizable hoặc rule kế thừa khác dự kiến | Kiểm tra permission inheritance |
| Một nhóm được Allow nhưng người dùng vẫn bị từ chối | Có Deny từ rule khác hoặc người dùng không thuộc đúng group | Kiểm tra Effective Permissions và group membership |
| Workbook chậm sau publish | Live query nặng hoặc extract quá lớn | Đánh giá truy vấn, index, extract và lịch refresh |
| Refresh chạy bằng tài khoản cá nhân | Credentials gắn với người publish | Chuyển sang danh tính dịch vụ được phê duyệt và kiểm thử lại |

## 20. Tiêu chí chấp nhận có thể kiểm thử

Với data source `Sales Core` trong project `Sales Analytics / Published Data Sources` và workbook `Sales Performance` trong project `Sales Analytics / Workbooks`:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Publish Sales Core | Data source xuất hiện đúng project và tên |
| **AC-02** | Kiểm tra metadata nguồn | Mô tả, owner và phạm vi dữ liệu rõ ràng |
| **AC-03** | Kiểm tra kết nối | Live/extract hoạt động theo thiết kế |
| **AC-04** | Kiểm tra credentials | Xác thực bằng phương thức đã phê duyệt |
| **AC-05** | Publish Sales Performance | Workbook xuất hiện đúng project |
| **AC-06** | Kiểm tra workbook connection | Workbook tham chiếu published data source Sales Core |
| **AC-07** | Mở workbook bằng author.test | Mở và thực hiện đúng quyền tác giả |
| **AC-08** | Mở workbook bằng manager.test | Mở được và tương tác filter |
| **AC-09** | Mở workbook bằng viewer.test | Chỉ xem và tương tác theo quyền |
| **AC-10** | Mở project bằng outside.test | Không truy cập được nội dung |
| **AC-11** | Người xem truy vấn Sales Core | Connect được cấp và hoạt động |
| **AC-12** | viewer.test tải data source | Bị từ chối nếu Download Data Source không được cấp |
| **AC-13** | viewer.test Web Edit workbook | Bị từ chối nếu Web Edit không được cấp |
| **AC-14** | viewer.test tải full data/workbook | Bị từ chối nếu capability không được cấp |
| **AC-15** | Kiểm tra project permission | Locked/customizable đúng thiết kế |
| **AC-16** | Extract refresh thử | Thành công và Last Refresh được cập nhật |
| **AC-17** | Nguồn private trên Tableau Cloud | Bridge hoạt động nếu kiến trúc yêu cầu |
| **AC-18** | Đối chiếu KPI sau publish | Khớp kết quả đã duyệt từ Desktop/nguồn |
| **AC-19** | Kiểm tra owner và vận hành | Có người phụ trách credentials, refresh và lỗi |
| **AC-20** | Rà soát quyền hiệu lực | Không có quyền thừa ngoài ma trận đã phê duyệt |

## 21. Checklist trước khi bàn giao dashboard

- [ ] Đã quyết định workbook dùng embedded hay published data source?
- [ ] Nếu dùng nguồn chung, data source đã được publish trước workbook?
- [ ] Workbook đã tham chiếu đúng published data source?
- [ ] Project đích và cấu trúc thư mục đã thống nhất?
- [ ] Đã xác nhận live hay extract?
- [ ] Credentials và service account được quản lý an toàn?
- [ ] Extract refresh hoặc Bridge đã được kiểm thử?
- [ ] Đã kiểm tra Last Refresh và thời điểm dữ liệu?
- [ ] Site role của từng nhóm phù hợp?
- [ ] Project permissions locked/customizable đúng thiết kế?
- [ ] Người xem có View trên workbook và Connect trên data source?
- [ ] Download Data Source, Download Full Data, Download Workbook và Web Edit chỉ cấp khi cần?
- [ ] Đã kiểm tra quyền kế thừa và Effective Permissions?
- [ ] Đã thử bằng tài khoản author, manager, viewer và ngoài phạm vi?
- [ ] Dashboard và KPI khớp với bản kiểm tra?
- [ ] Đã ghi owner, URL, dependencies, refresh và đầu mối hỗ trợ?
- [ ] Đã có quy trình thay đổi nguồn dùng chung?

**Ghi nhớ:** Publish workbook chỉ đưa nội dung lên Server/Cloud; publish data source riêng mới tạo tài sản dữ liệu có thể tái sử dụng. Khi workbook dùng published data source, người xem cần quyền trên workbook và quyền Connect phù hợp trên nguồn. Site role, project permissions và capability của từng tài sản phải được rà soát cùng nhau. Trước khi bàn giao, kiểm thử bằng tài khoản thực và xác nhận credentials, refresh, quyền tải dữ liệu cùng chủ sở hữu vận hành.

**Tài liệu tham khảo chính thức:**

- [Publish Workbooks — Tableau](https://help.tableau.com/current/pro/desktop/en-us/publish_workbooks.htm)
- [Publish Data Sources — Tableau](https://help.tableau.com/current/pro/desktop/en-us/publish_datasources.htm)
- [Permissions — Tableau Server](https://help.tableau.com/current/server/en-us/permissions.htm)
- [Project Permissions — Tableau Server](https://help.tableau.com/current/server/en-us/permissions_projects.htm)
- [Site Roles — Tableau Server](https://help.tableau.com/current/server/en-us/users_site_roles.htm)
- [Refresh Extracts — Tableau](https://help.tableau.com/current/pro/desktop/en-us/extracting_refresh.htm)
- [Refresh Schedules — Tableau Server](https://help.tableau.com/current/server/en-us/refresh_schedules.htm)
- [Tableau Bridge — Tableau Cloud](https://help.tableau.com/current/online/en-us/to_bridge.htm)
