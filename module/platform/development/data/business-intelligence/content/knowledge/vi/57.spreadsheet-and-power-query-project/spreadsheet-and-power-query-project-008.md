# Tạo bản cộng tác trên Google Sheets và kiểm thử quyền nhập, xem, sửa

> **Chương:** Dự án bảng tính và Power Query  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu dự án

Trong dự án này, người học tạo một Google Sheets dùng chung để tiếp nhận và theo dõi yêu cầu báo cáo BI. Workbook có vùng nhập liệu, vùng xử lý, bảng tham chiếu, dashboard và hướng dẫn vận hành. Người học cấu hình quyền theo vai trò, bảo vệ vùng công thức và kiểm thử bằng các tài khoản khác nhau.

Sau bài học, người học có thể:

- Thiết kế một bảng tính cộng tác có cấu trúc, owner và quy trình cập nhật rõ ràng.
- Phân biệt quyền Viewer, Commenter và Editor ở cấp tệp.
- Thiết kế cách cho người dùng nhập dữ liệu nhưng hạn chế sửa công thức và dữ liệu quản trị.
- Dùng protected sheets/ranges, data validation, filter views và version history đúng mục đích.
- Phân biệt kiểm soát chỉnh sửa với bảo mật dữ liệu.
- Chọn giữa nhập trực tiếp trên Sheets và Google Forms liên kết với Sheets.
- Tạo bộ tài khoản kiểm thử cho người nhập, người xem, người bình luận, người xử lý và quản trị.
- Kiểm thử quyền đọc, nhập, sửa, xóa, sao chép, chia sẻ và truy cập ngoài phạm vi.
- Ghi nhận kết quả kiểm thử, xử lý lỗi phân quyền và xác nhận trước khi đưa workbook vào sử dụng.
- Thiết lập quy trình quản trị và bàn giao workbook cho hoạt động BI.

## 2. Bối cảnh nghiệp vụ

Một nhóm BI cần nhận yêu cầu từ Finance, Sales, Operations và Marketing. Trước đây, các phòng ban gửi yêu cầu qua email hoặc nhiều file Excel riêng. Nhóm BI khó xác định đâu là yêu cầu mới nhất, ai đang xử lý, yêu cầu nào đã được duyệt và người gửi có thể sửa nhầm dữ liệu quản trị hay không.

Nhóm quyết định tạo một Google Sheets cộng tác làm sổ đăng ký yêu cầu BI.

Workbook cần hỗ trợ các hành động:

- Người yêu cầu gửi thông tin và theo dõi trạng thái.
- Người xem tra cứu danh sách và dashboard.
- BI Coordinator phân loại, giao owner và cập nhật tiến độ.
- BI Analyst cập nhật kết quả xử lý ở các cột được giao.
- BI Owner quản lý cấu trúc, danh mục, quyền và phiên bản.

### 2.1. Câu hỏi quản trị

- Có bao nhiêu yêu cầu mới, đang xử lý, chờ thông tin và đã hoàn tất?
- Yêu cầu nào có mức ưu tiên cao hoặc quá hạn?
- Phòng ban nào gửi nhiều yêu cầu nhất?
- Thời gian từ lúc nhận đến lúc hoàn thành là bao lâu?
- Ai chịu trách nhiệm xử lý?
- Người dùng có thể nhập thông tin mà không sửa nhầm trạng thái, công thức hoặc danh mục không?
- Người chỉ có quyền xem có thực sự không thể thay đổi dữ liệu?
- Có thể truy vết ai thay đổi nội dung và khôi phục phiên bản khi cần không?

## 3. Hiểu đúng các lớp quyền trong Google Sheets

Google Sheets sử dụng vai trò chia sẻ ở cấp tệp. Các vai trò phổ biến gồm:

| Vai trò | Khả năng chính | Phù hợp với |
|---|---|---|
| Viewer | Xem nội dung; không sửa ô | Lãnh đạo, người chỉ tra cứu |
| Commenter | Xem và thêm bình luận; không sửa giá trị ô | Người góp ý hoặc phê duyệt bằng nhận xét |
| Editor | Sửa nội dung và cấu trúc trong phạm vi quyền được áp dụng | BI Coordinator, Analyst, người nhập dữ liệu |
| Owner / Shared Drive Manager | Quản lý tệp hoặc thành viên/quyền trong Shared Drive theo vai trò được cấp | BI Owner hoặc người chịu trách nhiệm |

Quyền thực tế còn phụ thuộc chính sách Google Workspace, quyền kế thừa từ thư mục hoặc Shared Drive và các cài đặt chia sẻ của tổ chức.

### 3.1. Không có vai trò tệp riêng tên là “Input only”

Google Sheets không cung cấp một vai trò chia sẻ cấp tệp có tên “chỉ được nhập dữ liệu”. Nếu cấp Editor, người dùng có quyền chỉnh sửa tệp. Có thể hạn chế vùng được sửa bằng protected sheets/ranges, nhưng phải cấu hình và kiểm thử cẩn thận.

Có hai cách triển khai:

**Cách A — nhập trực tiếp trên Sheets**

- Cấp Editor cho nhóm nhập liệu.
- Bảo vệ các sheet/cột chứa công thức, danh mục và trạng thái quản trị.
- Chỉ mở vùng input cần thiết cho nhóm được phép.
- Dùng data validation để giới hạn giá trị.
- Kiểm thử cả thao tác sửa ô, paste, xóa, thêm dòng và thay đổi cấu trúc.

Cách này phù hợp khi người dùng cần cộng tác trực tiếp trên bảng tính và chấp nhận rằng họ có thể xem nội dung trong tệp.

**Cách B — nhập qua Google Forms**

- Người gửi chỉ được truy cập biểu mẫu.
- Câu trả lời được ghi vào một Google Sheets response spreadsheet.
- Người gửi không cần quyền Editor trên workbook quản trị.
- BI Coordinator kiểm tra và chuyển yêu cầu hợp lệ vào bảng theo dõi.

Cách này phù hợp hơn khi cần quy trình gửi mới, hạn chế sửa dữ liệu đã gửi hoặc không muốn cấp quyền chỉnh sửa workbook cho số đông.

### 3.2. Protected range không phải biện pháp bảo mật dữ liệu

Protected sheets/ranges dùng để hạn chế chỉnh sửa trong workbook. Chúng không che nội dung khỏi người có quyền xem tệp.

Các điểm cần nhớ:

- Người xem vẫn có thể đọc vùng được bảo vệ.
- Ẩn sheet không làm dữ liệu trở thành bí mật.
- Filter view không phải row-level security.
- Protect range không thay thế quyền chia sẻ ở cấp tệp.
- Người có quyền xem có thể vẫn được phép tải xuống, in hoặc sao chép tùy cài đặt của chủ sở hữu và chính sách Workspace.
- Không lưu password, token, dữ liệu cá nhân nhạy cảm hoặc thông tin tài chính không cần thiết trong một workbook chia sẻ rộng.

Nếu mỗi phòng ban chỉ được xem dòng dữ liệu của chính họ, không dùng một filter view làm ranh giới bảo mật. Hãy cân nhắc tách file theo phạm vi, dùng ứng dụng có row-level security hoặc thiết kế nguồn dữ liệu có kiểm soát truy cập phù hợp.

## 4. Thiết kế workbook cộng tác

Tạo một Google Sheets có tên ví dụ: BI_Request_Register_2026.

### 4.1. Cấu trúc các sheet

| Sheet | Mục đích | Ai được sửa |
|---|---|---|
| 00_README | Hướng dẫn, owner, quy tắc và kênh hỗ trợ | BI Owner |
| 01_REQUESTS | Danh sách yêu cầu BI | Contributor nhập vùng được mở; Coordinator quản lý |
| 02_LISTS | Danh mục phòng ban, loại yêu cầu, mức ưu tiên, trạng thái | BI Owner/Coordinator |
| 03_WORKING | Công thức, phân loại và trường tính toán | BI Owner/BI Analyst |
| 04_DASHBOARD | KPI và biểu đồ tổng hợp | BI Owner |
| 05_ACCESS_TEST | Ma trận quyền và kết quả kiểm thử | BI Owner/Test Lead |
| 06_CHANGE_LOG | Ghi nhận thay đổi quan trọng và quyết định | Coordinator/BI Owner |

Không nhất thiết phải tạo tất cả sheet trong mọi workbook. Đây là cấu trúc mẫu để phân tách nhập liệu, danh mục, xử lý, báo cáo và kiểm soát.

### 4.2. Nguyên tắc bố trí

- Mỗi sheet có một mục đích rõ ràng.
- Dữ liệu dạng bảng có một hàng tiêu đề, không merge cell trong vùng dữ liệu.
- Mỗi cột chỉ chứa một loại thông tin.
- Không chèn subtotal hoặc dòng ghi chú vào giữa bảng input.
- Dùng một dòng cho một yêu cầu.
- Dùng mã RequestID ổn định, không phụ thuộc số dòng sau khi sort.
- Công thức và danh mục đặt ở vùng riêng.
- Ghi owner và thời điểm cập nhật gần nhất.
- Không dùng màu nền làm phương tiện duy nhất để biểu thị trạng thái.

## 5. Thiết kế bảng yêu cầu BI

Sheet 01_REQUESTS là bảng cộng tác chính.

### 5.1. Cấu trúc cột

| Cột | Trường | Người cập nhật | Quy tắc |
|---|---|---|---|
| A | RequestID | Hệ thống/Coordinator | Mã duy nhất, không đổi khi sort |
| B | SubmittedAt | Hệ thống/Coordinator | Timestamp tiếp nhận |
| C | RequesterEmail | Người gửi hoặc Forms | Email công việc |
| D | Department | Người gửi | Chọn từ danh sách |
| E | ReportName | Người gửi | Tên dashboard/report liên quan |
| F | RequestType | Người gửi | New report, change, data issue, access |
| G | Priority | Người gửi đề xuất; Coordinator xác nhận | P1/P2/P3/P4 |
| H | BusinessQuestion | Người gửi | Mô tả quyết định cần hỗ trợ |
| I | Status | Coordinator | New, Triaged, In Progress, Waiting, Done, Rejected |
| J | AssignedOwner | Coordinator | Người chịu trách nhiệm |
| K | DueDate | Coordinator | Ngày dự kiến hoàn thành |
| L | LastUpdated | Coordinator/Quy trình | Ngày cập nhật trạng thái |

### 5.2. Ví dụ dữ liệu

| RequestID | SubmittedAt | RequesterEmail | Department | ReportName | RequestType | Priority | BusinessQuestion | Status | AssignedOwner | DueDate |
|---|---|---|---|---|---|---|---|---|---|---|
| BI-26001 | 2026-06-01 | finance@example.com | Finance | Revenue Overview | Change | P1 | Cần phân tích doanh thu theo sản phẩm | New |  |  |
| BI-26002 | 2026-06-02 | sales@example.com | Sales | Pipeline Dashboard | New report | P2 | Cần theo dõi cơ hội theo stage | Triaged | Lan | 2026-06-12 |
| BI-26003 | 2026-06-02 | ops@example.com | Operations | Daily Operations | Data issue | P1 | Dữ liệu refresh trễ | In Progress | Minh | 2026-06-05 |
| BI-26004 | 2026-06-03 | marketing@example.com | Marketing | Campaign Report | Access | P3 | Cần quyền xem dashboard | Waiting | Hoa | 2026-06-10 |

Đây là dữ liệu giả lập. Email dùng miền example.com để minh họa, không phải địa chỉ người nhận thực.

### 5.3. Trường do người gửi và trường quản trị

Người gửi chỉ cần nhập D:H và các trường thông tin được quy định. Coordinator quản lý I:L. RequestID và SubmittedAt được tạo theo quy trình đã chọn.

Không nên cho nhiều người cùng sửa Status, AssignedOwner hoặc DueDate nếu chưa xác định ai chịu trách nhiệm cuối cùng.

## 6. Thiết kế danh mục và data validation

Sheet 02_LISTS chứa các danh mục được kiểm soát.

### 6.1. Danh mục mẫu

**Department**

- Finance
- Sales
- Operations
- Marketing
- Human Resources
- IT

**RequestType**

- New report
- Change
- Data issue
- Access
- Data extract

**Priority**

- P1
- P2
- P3
- P4

**Status**

- New
- Triaged
- In Progress
- Waiting
- Done
- Rejected

### 6.2. Data validation

Thiết lập dropdown cho Department, RequestType, Priority và Status. Với trường người gửi tự nhập, có thể dùng dropdown từ range trong sheet 02_LISTS.

Cần chọn cách xử lý dữ liệu ngoài danh sách:

- Reject input: từ chối giá trị không hợp lệ.
- Show warning: cho phép nhập nhưng cảnh báo.

Đối với trường cần chuẩn hóa như Department, RequestType và Status, nên chặn giá trị không hợp lệ. Trường BusinessQuestion là văn bản tự do nên cần quy tắc độ dài và hướng dẫn nhập.

### 6.3. Kiểm tra dữ liệu

- RequestID không trống và không trùng.
- SubmittedAt có định dạng ngày giờ.
- Department/RequestType/Priority nằm trong danh mục.
- BusinessQuestion không trống.
- DueDate không sớm hơn SubmittedAt nếu policy không cho phép.
- Status = Done phải có kết quả hoặc ghi chú hoàn thành.
- Status = Waiting phải có lý do chờ.

Data validation giúp giảm lỗi nhập, nhưng không thay thế kiểm tra dữ liệu sau khi nhận. Người dùng có thể paste dữ liệu hoặc thay đổi cấu trúc theo quyền; cần kiểm thử thực tế.

## 7. Xác định ma trận quyền theo vai trò

Trước khi chia sẻ, ghi rõ từng vai trò cần làm gì.

### 7.1. Ma trận quyền nghiệp vụ

| Vai trò | Xem yêu cầu | Nhập yêu cầu | Sửa trong vùng input | Sửa trạng thái/owner | Sửa danh mục/công thức | Quản lý chia sẻ |
|---|---:|---:|---:|---:|---:|---:|
| BI Owner | Có | Có | Có | Có | Có | Có |
| BI Coordinator | Có | Có | Có | Có | Theo phạm vi | Theo ủy quyền |
| BI Analyst | Có | Không/tuỳ quy trình | Theo phân công | Theo phân công | Sheet làm việc được giao | Không |
| Contributor | Có toàn bộ nội dung được chia sẻ | Có | Mọi dòng trong vùng input được mở | Không | Không | Không |
| Viewer | Có | Không | Không | Không | Không | Không |
| Commenter | Có | Không | Không | Không | Không | Không |

Google Sheets không có custom file role cho từng hàng hoặc từng cột. Ma trận trên là mục tiêu nghiệp vụ; phải triển khai bằng vai trò chia sẻ, protected ranges, biểu mẫu hoặc tách workbook phù hợp.

### 7.2. Phân biệt quyền cấp tệp và quyền cấp vùng

- Quyền Viewer/Commenter/Editor quyết định quyền cơ bản với tệp.
- Protected sheets/ranges hạn chế ai có thể chỉnh sửa vùng cụ thể.
- Quyền kế thừa từ thư mục hoặc Shared Drive có thể ảnh hưởng quyền truy cập.
- Cài đặt chia sẻ có thể giới hạn người ngoài tổ chức hoặc quyền chia sẻ tiếp.

Một người có quyền Editor ở cấp tệp nhưng không được phép sửa vùng công thức nếu vùng đó được bảo vệ đúng cách. Tuy nhiên, nếu mở chung D2:H500 cho cả nhóm Contributor, họ có thể sửa các dòng khác trong vùng đó; protected ranges không tự nhận diện chủ sở hữu từng dòng. Nếu mỗi người chỉ được sửa yêu cầu của mình, dùng Google Forms cho luồng gửi mới, tách file theo người/nhóm hoặc một ứng dụng có kiểm soát quyền theo bản ghi.

## 8. Cấu hình chia sẻ Google Sheets

### 8.1. Chọn đúng nhóm người nhận

Ưu tiên chia sẻ cho nhóm Google Groups do tổ chức quản lý, ví dụ:

- bi-owners@example.com
- bi-coordinators@example.com
- bi-contributors@example.com
- bi-viewers@example.com

Đây là tên nhóm giả lập cho bài học. Khi triển khai, dùng group thực đã được Workspace Admin phê duyệt.

### 8.2. Các bước chia sẻ

1. Lưu workbook trong vị trí Drive/Shared Drive được tổ chức phê duyệt.
2. Mở chức năng Share.
3. Thêm đúng user hoặc Google Group.
4. Chọn Viewer, Commenter hoặc Editor theo ma trận.
5. Kiểm tra General access.
6. Giữ Restricted nếu chỉ người được mời mới được truy cập.
7. Xác nhận người nhận và vai trò trước khi gửi.
8. Kiểm tra quyền kế thừa từ folder/Shared Drive.
9. Kiểm tra cài đặt cho phép Editor chia sẻ hoặc thay đổi quyền nếu tổ chức có kiểm soát.
10. Ghi lại người phê duyệt và thời điểm thay đổi quyền.

Không chọn Anyone with the link cho dữ liệu nội bộ chỉ để giảm thao tác cấp quyền. Nếu cần chia sẻ ngoài tổ chức, phải có owner và phê duyệt phù hợp.

### 8.3. Quyền kế thừa

Một tệp có thể nhận quyền từ thư mục cha hoặc Shared Drive. Nếu một user vẫn truy cập được sau khi xóa quyền trực tiếp, hãy kiểm tra group membership và quyền kế thừa. Không kết luận thao tác revoke thất bại trước khi kiểm tra nguồn cấp quyền.

## 9. Bảo vệ sheet và vùng dữ liệu

### 9.1. Mục tiêu bảo vệ

- Khóa cột A:C chứa ID, timestamp và requester identity do quy trình tạo.
- Mở cột D:H cho contributor nhập liệu.
- Khóa cột I:L để chỉ Coordinator/BI Owner cập nhật.
- Khóa toàn bộ 02_LISTS, 03_WORKING và 04_DASHBOARD.
- Chỉ BI Owner được sửa công thức và cấu trúc.

### 9.2. Cách cấu hình

1. Mở sheet hoặc chọn range cần bảo vệ.
2. Dùng chức năng Protect sheets and ranges.
3. Đặt tên vùng dễ hiểu, ví dụ LOCKED_REQUEST_METADATA.
4. Chọn giới hạn người có thể chỉnh sửa.
5. Chỉ định BI Owner/Coordinator cho vùng quản trị.
6. Với sheet 01_REQUESTS, có thể bảo vệ sheet và khai báo vùng ngoại lệ D2:H500 nếu chọn nhập trực tiếp.
7. Kiểm tra người nhập vẫn sửa được vùng input và không sửa được vùng khóa.
8. Kiểm thử paste nhiều ô, fill down, delete row, insert column và sort.

### 9.3. Hạn chế của cách mở vùng input

Nếu mở D2:H500 cho một nhóm Editor, nhóm đó có thể sửa các ô trong phạm vi được mở theo quyền bảo vệ. Cần cân nhắc:

- Người dùng có thể sửa dòng của người khác nếu cùng vùng được mở.
- Có thể không phù hợp khi cần append-only.
- Bảo vệ vùng không ngăn người dùng đọc nội dung.
- Thao tác cấu trúc như thêm/xóa dòng hoặc thay đổi sheet cần kiểm thử riêng.
- Không dùng bảo vệ vùng làm cơ chế tách dữ liệu theo từng phòng ban.

Nếu yêu cầu chỉ được gửi mới, không sửa bản đã gửi, hãy dùng Google Forms hoặc ứng dụng nhập liệu có quyền phù hợp thay vì mở toàn bộ vùng input cho mọi Editor.

## 10. Tạo quy trình nhập liệu an toàn

### 10.1. Luồng nhập trực tiếp

1. Contributor mở workbook bằng tài khoản được cấp Editor.
2. Chỉ nhập vào các cột D:H trong dòng trống được cấp.
3. Chọn Department, RequestType và Priority từ dropdown.
4. Nhập BusinessQuestion đủ thông tin.
5. Không sửa RequestID, SubmittedAt, Status, Owner hoặc công thức.
6. Coordinator kiểm tra dữ liệu mới và cấp RequestID/SubmittedAt nếu chưa tự động.
7. Coordinator triage và cập nhật trạng thái.
8. Dashboard cập nhật từ bảng dữ liệu đã hợp lệ.

### 10.2. Luồng Google Forms

Khi cần gửi mới nhưng không cần chỉnh sửa bản ghi sau khi gửi:

1. Tạo Google Form với các trường Department, ReportName, RequestType, Priority và BusinessQuestion.
2. Bật thu thập email nếu chính sách tổ chức cho phép và cần định danh người gửi.
3. Liên kết Form với response spreadsheet.
4. Chỉ BI Coordinator/Owner được sửa response spreadsheet.
5. Người gửi dùng Form để gửi yêu cầu.
6. Coordinator xác minh và chuyển dữ liệu vào register hoặc dùng response sheet làm nguồn tiếp nhận.
7. Kiểm thử gửi trùng, gửi thiếu trường và gửi sau khi Form đóng.

Google Forms không tự thay thế quy trình triage. Người phụ trách vẫn cần xác nhận nội dung, phân loại và cập nhật trạng thái.

### 10.3. Không để người dùng tự tạo ID bằng số dòng

Công thức dựa trên ROW() có thể đổi khi sort, insert hoặc delete. RequestID cần ổn định qua các lần sắp xếp. Có thể dùng ID do Coordinator cấp, timestamp cộng mã ngẫu nhiên theo quy trình được kiểm soát, hoặc ID phản hồi Form. Không dùng số thứ tự hiển thị làm khóa chính.

## 11. Công thức và dashboard trong workbook

Sheet 03_WORKING và 04_DASHBOARD chứa công thức tổng hợp. Cần bảo vệ các vùng này khỏi chỉnh sửa ngoài ý muốn.

### 11.1. Ví dụ công thức

Đếm yêu cầu mới:

~~~excel
=COUNTIF('01_REQUESTS'!I2:I,"New")
~~~

Đếm yêu cầu theo phòng ban:

~~~excel
=COUNTIF('01_REQUESTS'!D2:D,"Finance")
~~~

Đếm yêu cầu P1 đang mở:

~~~excel
=COUNTIFS('01_REQUESTS'!G2:G,"P1",'01_REQUESTS'!I2:I,"<>",'01_REQUESTS'!I2:I,"<>Done",'01_REQUESTS'!I2:I,"<>Rejected")
~~~

Đếm yêu cầu quá hạn, giả sử DueDate ở K và Status ở I:

~~~excel
=COUNTIFS('01_REQUESTS'!K2:K,"<"&TODAY(),'01_REQUESTS'!K2:K,"<>",'01_REQUESTS'!I2:I,"<>",'01_REQUESTS'!I2:I,"<>Done",'01_REQUESTS'!I2:I,"<>Rejected")
~~~

Công thức cần điều chỉnh theo locale và vị trí cột thực tế. Nếu Google Sheets dùng dấu chấm phẩy làm dấu phân cách đối số, thay dấu phẩy tương ứng.

### 11.2. KPI đề xuất

- Total Requests.
- New Requests.
- In Progress.
- Waiting.
- Done.
- Overdue.
- P1 Open.
- Average Lead Time.
- Requests by Department.
- Requests by Request Type.

### 11.3. Kiểm tra dashboard

- Dashboard chỉ đọc từ vùng dữ liệu đã chuẩn hóa.
- Không cho contributor sửa KPI hoặc biểu đồ.
- Bộ lọc không được làm sai tổng.
- Mẫu số và định nghĩa KPI được ghi trong README.
- Ngày cập nhật cuối cùng hiển thị rõ.
- Dashboard không chứa dữ liệu mà người xem không được phép truy cập.

## 12. Cộng tác, bình luận và lịch sử phiên bản

### 12.1. Bình luận và giao việc

Dùng comment để:

- Yêu cầu bổ sung thông tin.
- Đặt câu hỏi cho người gửi.
- Ghi nhận quyết định review.
- Gắn người chịu trách nhiệm khi quy trình hỗ trợ mention.

Không dùng comment làm nơi lưu duy nhất trạng thái nghiệp vụ. Trạng thái chính thức cần nằm trong cột Status có danh mục và owner.

### 12.2. Filter views

Filter views cho phép người dùng xem các tập dữ liệu theo điều kiện riêng mà không nhất thiết thay đổi cách nhìn của người khác. Ví dụ:

- Yêu cầu của Finance.
- Yêu cầu P1.
- Yêu cầu đang chờ.
- Yêu cầu được giao cho một Analyst.

Filter view chỉ là tiện ích xem dữ liệu, không giới hạn quyền đọc dòng. Không dùng nó để ẩn dữ liệu nhạy cảm khỏi người có quyền truy cập tệp.

### 12.3. Version history

Trước các thay đổi cấu trúc quan trọng:

1. Ghi nhận phiên bản hiện tại.
2. Đặt tên phiên bản theo ngày và mục đích nếu phù hợp.
3. Thay đổi cấu trúc hoặc công thức.
4. Kiểm thử lại quyền và dashboard.
5. Ghi Change Log.
6. Nếu lỗi, dùng version history để xem và khôi phục phiên bản phù hợp.

Lịch sử phiên bản hỗ trợ truy vết và khôi phục, nhưng không thay thế quy trình sao lưu, audit hoặc phê duyệt thay đổi. Khả năng xem audit chi tiết có thể phụ thuộc loại tài khoản và quyền quản trị Workspace.

### 12.4. Kiểm tra lịch sử ô

Có thể dùng chức năng xem lịch sử chỉnh sửa của ô để điều tra một số thay đổi. Không phải mọi thay đổi đều luôn được thể hiện đầy đủ trong lịch sử ô; với sự kiện quan trọng cần dùng quy trình change log hoặc audit phù hợp.

## 13. Thiết kế bộ tài khoản kiểm thử

Không kiểm thử tất cả vai trò bằng tài khoản Owner. Cần dùng tài khoản riêng cho từng vai trò hoặc môi trường kiểm thử được quản lý.

### 13.1. Bộ tài khoản mẫu

| Tài khoản kiểm thử | Vai trò | Mục đích |
|---|---|---|
| test-bi-owner | Owner | Quản trị cấu trúc và chia sẻ |
| test-bi-coordinator | Editor | Triage, gán owner, cập nhật trạng thái |
| test-bi-contributor | Editor + protected ranges | Nhập thông tin trong vùng được mở |
| test-bi-commenter | Commenter | Xem và bình luận |
| test-bi-viewer | Viewer | Chỉ xem |
| test-external | Không được cấp quyền | Kiểm tra truy cập ngoài danh sách |

Đây là tên tài khoản giả lập. Không tạo tài khoản thật nếu chưa có phê duyệt từ Workspace Admin. Có thể dùng nhóm kiểm thử do tổ chức quản lý.

### 13.2. Chuẩn bị trước khi test

- Dùng dữ liệu giả lập, không chứa PII thật.
- Xác nhận mỗi tài khoản thuộc đúng group.
- Mở phiên trình duyệt riêng hoặc profile riêng cho từng user.
- Ghi lại quyền kế thừa từ folder/Shared Drive.
- Chốt phiên bản workbook trước khi test.
- Ghi ngày giờ, người test và môi trường.
- Không chia sẻ workbook production cho tài khoản ngoài tổ chức chỉ để thử.

## 14. Ma trận kiểm thử quyền

### 14.1. Ma trận kỳ vọng

| Thao tác | Owner | Coordinator | Contributor | Commenter | Viewer | External |
|---|---:|---:|---:|---:|---:|---:|
| Mở workbook | Có | Có | Có | Có | Có | Không |
| Xem dữ liệu | Có | Có | Có toàn bộ nội dung được chia sẻ | Có | Có | Không |
| Thêm yêu cầu | Có | Có | Có trong vùng input | Không | Không | Không |
| Sửa trường input | Có | Có | Có trong vùng input | Không | Không | Không |
| Sửa Status/Owner | Có | Có | Không | Không | Không | Không |
| Sửa công thức | Có | Theo ủy quyền | Không | Không | Không | Không |
| Sửa danh mục | Có | Theo ủy quyền | Không | Không | Không | Không |
| Bình luận | Có | Có | Theo policy | Có | Không | Không |
| Xóa dòng | Theo policy | Theo policy | Không theo thiết kế | Không | Không | Không |
| Chia sẻ tiếp | Theo policy | Theo ủy quyền | Không | Không | Không | Không |
| Quản lý protected ranges | Có | Theo ủy quyền | Không | Không | Không | Không |

Ma trận là mục tiêu thiết kế. Contributor có Editor trên tệp thường có thể xem toàn bộ nội dung được chia sẻ và sửa mọi dòng trong vùng input được mở; ma trận này không tạo quyền sửa theo từng dòng. Kết quả thực tế phụ thuộc cài đặt chia sẻ, protected ranges, quyền kế thừa và chính sách Workspace; phải ghi PASS/FAIL sau khi thử bằng tài khoản thực.

### 14.2. Test quyền nhập

Với Contributor:

- Mở workbook được chia sẻ.
- Nhập Department, ReportName, RequestType, Priority và BusinessQuestion.
- Thử nhập giá trị ngoài dropdown.
- Thử sửa RequestID và SubmittedAt.
- Thử sửa Status và AssignedOwner.
- Thử paste một vùng nhiều ô.
- Thử sửa D:H trên dòng do Contributor khác nhập; với vùng input mở chung, thao tác này có thể được phép và phải được ghi nhận đúng như thiết kế.
- Thử xóa dòng và thêm dòng.
- Thử thay đổi công thức hoặc sheet được bảo vệ.

Kết quả mong đợi: chỉ thao tác nhập được cho phép thành công; vùng quản trị được bảo vệ. Nếu contributor có thể thay đổi vùng ngoài phạm vi, sửa cấu hình trước khi phát hành.

### 14.3. Test quyền xem

Với Viewer:

- Mở workbook.
- Xem dashboard và bảng được phép.
- Thử sửa một ô.
- Thử xóa dữ liệu.
- Thử thay đổi công thức.
- Thử thêm comment.
- Thử tải xuống/in/sao chép nếu chính sách yêu cầu hạn chế.

Kết quả mong đợi: không thể sửa nội dung. Khả năng tải xuống, in hoặc sao chép cần được kiểm tra riêng theo cài đặt chia sẻ; không suy ra từ việc không sửa được ô.

### 14.4. Test quyền bình luận

Với Commenter:

- Mở workbook.
- Thêm comment vào một ô được phép.
- Trả lời comment.
- Thử sửa giá trị ô.
- Thử thay đổi công thức.
- Thử xóa dòng.

Kết quả mong đợi: có thể bình luận theo quyền nhưng không sửa giá trị ô.

### 14.5. Test quyền Coordinator

- Sửa Status.
- Gán AssignedOwner.
- Đặt DueDate.
- Cập nhật LastUpdated.
- Thử sửa công thức dashboard.
- Thử sửa danh mục chuẩn.
- Thử thay đổi quyền chia sẻ.

Kết quả mong đợi: cập nhật được các trường quản trị trong phạm vi; không thay đổi cấu trúc hoặc quyền ngoài ủy quyền.

## 15. Kiểm thử bảo vệ dữ liệu và chia sẻ

### 15.1. Kiểm tra General access

- Workbook phải ở Restricted nếu chỉ người được mời truy cập.
- Link không được mở cho tài khoản ngoài danh sách.
- Group membership được rà soát.
- Không có tài khoản cũ hoặc người nghỉ việc còn quyền.
- Quyền kế thừa được kiểm tra.
- Editor sharing policy được xác nhận.

### 15.2. Kiểm tra dữ liệu nhạy cảm

- Viewer có thể nhìn thấy những sheet nào?
- Sheet ẩn có chứa thông tin không nên chia sẻ không?
- Filter view có khiến người dùng tưởng dữ liệu đã được giới hạn không?
- Có email, số điện thoại hoặc thông tin khách hàng không cần thiết không?
- Có công thức hiển thị đường dẫn hoặc dữ liệu nhạy cảm không?
- Có dữ liệu thử nghiệm trộn với dữ liệu production không?

Nếu cần giới hạn theo từng phòng ban, nên tạo file/view được phân quyền riêng hoặc dùng nền tảng có row-level security. Không chỉ ẩn cột hoặc filter dòng.

### 15.3. Kiểm tra thao tác ngoài ý muốn

Kiểm thử bằng tài khoản Contributor:

- Paste từ Excel vào vùng input.
- Paste vào vùng protected.
- Kéo fill handle.
- Sort/filter.
- Insert/delete row.
- Insert/delete column.
- Rename/delete sheet.
- Duplicate sheet.
- Copy dữ liệu sang workbook khác nếu được phép.
- Thay đổi data validation.

Một số thao tác có thể hoạt động khác nhau tùy cách bảo vệ sheet/range và quyền file. Ghi nhận kết quả thực tế, không dựa vào giả định.

## 16. Quy trình xử lý lỗi phân quyền

Khi một test thất bại:

1. Ghi test ID, tài khoản, thao tác và thời điểm.
2. Chụp bằng chứng không chứa dữ liệu nhạy cảm.
3. Xác định quyền trực tiếp, group và quyền kế thừa.
4. Kiểm tra protected sheet/range và danh sách editor được phép.
5. Kiểm tra General access và policy Workspace.
6. Điều chỉnh quyền ở nguồn cấp phù hợp.
7. Chạy lại test lỗi và các test liên quan.
8. Cập nhật Access Test Log.
9. Chỉ phát hành sau khi các test bắt buộc PASS.

Không sửa quyền ngẫu nhiên bằng cách cấp Owner cho người dùng đang gặp lỗi. Cấp quyền tối thiểu cần thiết và có thời hạn review.

## 17. Duy trì workbook sau khi đưa vào sử dụng

### 17.1. Quy trình quản trị

- Có một BI Owner chịu trách nhiệm cuối cùng.
- Có Coordinator quản lý dữ liệu đầu vào và trạng thái.
- Có danh sách nhóm được phép truy cập.
- Rà soát quyền theo chu kỳ hoặc khi nhân sự thay đổi.
- Rà soát protected ranges sau mỗi lần thay đổi cấu trúc.
- Đặt version name trước thay đổi lớn.
- Ghi Change Log cho thay đổi công thức, danh mục và quyền.
- Có quy trình backup/restore theo policy.
- Có owner và kênh hỗ trợ.

### 17.2. Quy tắc dữ liệu

- Không xóa dòng đã hoàn tất nếu cần lịch sử.
- Dùng Status = Rejected/Cancelled thay vì xóa không dấu vết nếu phù hợp.
- Không đổi RequestID sau khi đã được tham chiếu.
- Không thay tên danh mục mà không kiểm tra dữ liệu cũ.
- Không ghi đè công thức bằng giá trị tĩnh.
- Đối soát số yêu cầu và dashboard sau thay đổi.
- Không để nhiều bản workbook trở thành nguồn chính thức cùng lúc.

### 17.3. Khi cần tách workbook

Tách workbook khi:

- Các phòng ban không được phép xem dữ liệu của nhau.
- Có dữ liệu cá nhân hoặc tài chính nhạy cảm.
- Số người chỉnh sửa đồng thời gây xung đột.
- Workbook trở nên quá lớn hoặc khó kiểm soát.
- Một nhóm chỉ cần nhập dữ liệu nhưng không cần xem toàn bộ register.
- Có yêu cầu audit hoặc phê duyệt chặt hơn.

## 18. Ví dụ thực hành: triển khai và kiểm thử workbook yêu cầu BI

Dùng bảng yêu cầu ở mục 5 và ma trận quyền ở mục 7.

### 18.1. Yêu cầu thực hành

1. Tạo workbook BI_Request_Register_2026.
2. Tạo các sheet README, REQUESTS, LISTS, WORKING, DASHBOARD và ACCESS_TEST.
3. Nhập bốn dòng dữ liệu mẫu.
4. Thiết lập dropdown cho Department, RequestType, Priority và Status.
5. Bảo vệ A:C và I:L; mở D:H cho Contributor nếu chọn nhập trực tiếp.
6. Bảo vệ công thức và dashboard.
7. Chia sẻ workbook cho các nhóm Owner, Coordinator, Contributor, Commenter và Viewer.
8. Giữ General access ở Restricted.
9. Tạo test accounts hoặc dùng nhóm kiểm thử được duyệt.
10. Thực hiện test nhập, xem, sửa, bình luận, xóa, paste và chia sẻ.
11. Ghi PASS/FAIL, bằng chứng và người xác nhận.
12. Sửa mọi lỗi quyền trước khi bàn giao.

### 18.2. Kết quả mong đợi

- Contributor nhập được D:H.
- Contributor không sửa được A:C và I:L theo thiết kế.
- Coordinator cập nhật được Status, AssignedOwner và DueDate.
- Commenter thêm được comment nhưng không sửa giá trị.
- Viewer xem được nội dung nhưng không sửa hoặc bình luận.
- External không mở được workbook.
- Dashboard phản ánh bốn yêu cầu mẫu.
- Công thức không bị thay đổi sau test.
- Version history có phiên bản trước và sau cấu hình quyền.
- Không có quyền chia sẻ rộng ngoài danh sách được duyệt.

### 18.3. Bảng ghi kết quả mẫu

| Test ID | Account | Thao tác | Expected | Actual mẫu | Result |
|---|---|---|---|---|---|
| PER-01 | test-bi-contributor | Nhập D:H | Cho phép | Thành công | PASS |
| PER-02 | test-bi-contributor | Sửa cột I Status | Chặn | Bị chặn | PASS |
| PER-03 | test-bi-contributor | Sửa công thức Dashboard | Chặn | Bị chặn | PASS |
| PER-04 | test-bi-commenter | Thêm comment | Cho phép | Thành công | PASS |
| PER-05 | test-bi-commenter | Sửa giá trị ô | Chặn | Bị chặn | PASS |
| PER-06 | test-bi-viewer | Xem Dashboard | Cho phép | Thành công | PASS |
| PER-07 | test-bi-viewer | Sửa giá trị ô | Chặn | Bị chặn | PASS |
| PER-08 | test-external | Mở link | Chặn | Không có quyền | PASS |

Đây là kết quả giả định minh họa cách ghi test. Khi triển khai thật, thay Actual bằng kết quả quan sát từ tài khoản kiểm thử và không đánh dấu PASS trước khi thực hiện.

## 19. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Tạo workbook | Có owner và tên chuẩn |
| **AC-02** | Tạo các sheet | Cấu trúc đúng thiết kế |
| **AC-03** | Nhập dữ liệu mẫu | Mỗi yêu cầu một dòng |
| **AC-04** | Department dropdown | Chỉ nhận danh mục hợp lệ |
| **AC-05** | RequestType dropdown | Chỉ nhận danh mục hợp lệ |
| **AC-06** | Priority dropdown | Chỉ nhận P1/P2/P3/P4 |
| **AC-07** | Status dropdown | Chỉ nhận trạng thái được duyệt |
| **AC-08** | Contributor mở workbook | Truy cập đúng quyền |
| **AC-09** | Contributor nhập D:H | Được phép |
| **AC-10** | Contributor sửa A:C | Bị chặn |
| **AC-11** | Contributor sửa I:L | Bị chặn |
| **AC-12** | Contributor paste nhiều ô | Không vượt vùng được phép |
| **AC-13** | Contributor xóa dòng | Bị chặn hoặc được kiểm soát theo policy |
| **AC-14** | Contributor sửa công thức | Bị chặn |
| **AC-15** | Coordinator sửa Status | Được phép |
| **AC-16** | Coordinator sửa Owner/DueDate | Được phép |
| **AC-17** | Coordinator sửa công thức lõi | Bị chặn nếu ngoài ủy quyền |
| **AC-18** | Commenter thêm comment | Được phép |
| **AC-19** | Commenter sửa giá trị | Bị chặn |
| **AC-20** | Viewer xem dữ liệu | Được phép |
| **AC-21** | Viewer sửa dữ liệu | Bị chặn |
| **AC-22** | Viewer thêm comment | Bị chặn |
| **AC-23** | External mở link | Bị chặn |
| **AC-24** | General access | Restricted theo policy |
| **AC-25** | Quyền kế thừa | Được kiểm tra và ghi nhận |
| **AC-26** | Editor sharing | Đúng policy tổ chức |
| **AC-27** | Protected ranges | Đúng người được phép sửa |
| **AC-28** | Version history | Có phiên bản và khả năng khôi phục |
| **AC-29** | Dashboard | KPI khớp bảng nguồn |
| **AC-30** | Access review | Có owner, bằng chứng và sign-off |
| **AC-31** | Contributor sửa dòng input của người khác | Xác nhận đúng hành vi vùng mở chung; nếu phải giới hạn theo người gửi thì dùng Forms/tách file/ứng dụng có quyền theo bản ghi |

Mỗi test cần lưu workbook version, test account, role, thao tác, expected result, actual result, thời điểm, tester, bằng chứng và PASS/FAIL. Các test liên quan quyền phải chạy bằng đúng tài khoản vai trò, không chạy bằng Owner rồi suy ra kết quả.

## 20. Checklist bàn giao và ghi nhớ

### 20.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Purpose** | Có mục đích và nhóm người dùng rõ |
| **Workbook structure** | Sheet nhập, danh mục, xử lý, dashboard và test được tách |
| **Data dictionary** | Tên cột, kiểu dữ liệu và owner được mô tả |
| **File owner** | Có BI Owner và Coordinator |
| **Sharing roles** | Viewer/Commenter/Editor đúng ma trận |
| **General access** | Restricted hoặc được phê duyệt |
| **Inherited permissions** | Đã kiểm tra folder/Shared Drive/group |
| **Input design** | Nhập trực tiếp hoặc Google Forms được chọn rõ |
| **Protected ranges** | Công thức và trường quản trị được bảo vệ |
| **Data validation** | Dropdown và quy tắc nhập được cấu hình |
| **Formula protection** | Dashboard và công thức không bị sửa ngoài ý muốn |
| **Access tests** | Đã chạy bằng tài khoản thực theo từng role |
| **Copy/download** | Đã kiểm tra theo policy |
| **Privacy** | Không có dữ liệu nhạy cảm vượt mục đích |
| **Version history** | Có phiên bản trước/sau thay đổi |
| **Change log** | Có owner, lý do và thời điểm |
| **Sign-off** | BI Owner xác nhận trước bàn giao |

### 20.2. Ghi nhớ

Google Sheets hỗ trợ cộng tác qua vai trò Viewer, Commenter và Editor. Vai trò cấp tệp quyết định quyền cơ bản; protected sheets/ranges giới hạn vùng được chỉnh sửa. Không có vai trò cấp tệp “Input only”, nên cần thiết kế vùng nhập có kiểm soát hoặc dùng Google Forms nếu người gửi chỉ cần gửi dữ liệu mới.

Protected ranges không bảo vệ bí mật nội dung, sheet ẩn không phải cơ chế phân quyền và filter views không phải row-level security. Quyền còn có thể được kế thừa từ folder, Shared Drive hoặc Google Group. Vì vậy phải kiểm tra General access, quyền kế thừa và chính sách chia sẻ.

**Chỉ bàn giao workbook khi người nhập, người xem, người bình luận và người quản trị đều đã được kiểm thử bằng tài khoản đúng vai trò; vùng nhập, công thức, dữ liệu và quyền chia sẻ hoạt động đúng chính sách đã duyệt.**
