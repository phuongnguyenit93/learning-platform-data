# Kiểm thử quyền bằng người dùng đại diện và trường hợp bị từ chối

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Chọn tài khoản kiểm thử đại diện cho từng nhóm quyền và phạm vi dữ liệu.
2. Phân biệt kiểm thử một role riêng lẻ với kiểm thử quyền hiệu lực của user thật.
3. Xây dựng ma trận kiểm thử positive và negative cho dashboard, model, folder, row và column.
4. Kiểm tra quyền cộng dồn khi user thuộc nhiều group hoặc có direct role.
5. Kiểm thử RLS, CLS và các đường truy cập trực tiếp ngoài giao diện báo cáo.
6. Xác minh quyền export, download, API, embedded report, subscription và service account.
7. Ghi expected result, actual result, evidence, severity và kết quả PASS/FAIL.
8. Kiểm thử thay đổi quyền sau onboarding, chuyển bộ phận và offboarding.
9. Tổ chức regression test để phát hiện quyền bị mở rộng ngoài dự kiến.

## 1. Vì sao cần kiểm thử bằng người dùng đại diện?

Một role được cấu hình đúng trên trang quản trị chưa đủ chứng minh người dùng thực tế chỉ xem được dữ liệu được phép. Quyền hiệu lực còn phụ thuộc group membership, direct role, quyền workspace/folder, model hoặc dataset, user attributes, credentials của data source và các đường truy cập khác như export hoặc API.

Ví dụ, một Sales Manager được gán role chỉ xem Region North. Dashboard có filter mặc định North và hiển thị đúng dữ liệu. Tuy nhiên:

- User có thể thuộc thêm group All-Sales có quyền xem toàn vùng.
- Data source có thể chạy bằng Owner's credentials hoặc service account có quyền đọc toàn bộ bảng.
- Một trang drill-through hoặc API có thể truy vấn model khác.
- Người dùng có thể export dữ liệu underlying hoặc tải workbook.
- Một bản extract/file đã tải trước đó vẫn nằm ngoài hệ thống BI.

Nếu chỉ đăng nhập bằng tài khoản Admin hoặc dùng nút mô phỏng role, người kiểm thử có thể bỏ qua một số ranh giới quyền thực tế. Cần kết hợp kiểm tra cấu hình và kiểm thử end-to-end bằng tài khoản đại diện có group, license, thuộc tính và credentials phù hợp.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Kiểm thử quyền phải chứng minh báo cáo vừa dùng được với người được phép, vừa từ chối đúng những truy cập nằm ngoài nhiệm vụ.

## 2. Hai loại kiểm thử bắt buộc

### 2.1. Positive test — truy cập được phép

Positive test xác nhận người dùng hợp lệ truy cập được đúng tài nguyên và thực hiện được đúng thao tác.

Ví dụ:

- Sales North mở được dashboard Sales.
- Sales North chỉ nhìn thấy các hàng Region = North.
- Finance Analyst truy cập được model Finance và trường Margin theo nhiệm vụ.
- Report Author sửa được dashboard trong folder được giao.
- BI Developer sửa model trong Development nhưng không publish Production nếu chưa được phê duyệt.

### 2.2. Negative test — truy cập phải bị từ chối

Negative test xác nhận người dùng không thể vượt khỏi phạm vi được cấp, kể cả khi thử một đường truy cập khác.

Ví dụ:

- Sales North đổi filter sang South nhưng không lấy được dữ liệu South.
- Sales Analyst gọi trực tiếp Explore Finance bị từ chối.
- Executive không xem được trường Salary.
- Viewer không export được dữ liệu underlying bị hạn chế.
- Người đã bị gỡ khỏi group không còn truy cập report sau khi phiên đăng nhập và quyền được làm mới.
- Service account refresh Sales không thể đọc bảng Payroll.

Một bộ kiểm thử chỉ có positive test sẽ không chứng minh được tính bảo mật. Negative test là bằng chứng quan trọng để phát hiện cấu hình filter chỉ mang tính giao diện, quyền cộng dồn hoặc đường truy cập chưa được bảo vệ.

## 3. Chuẩn bị môi trường và dữ liệu kiểm thử

### 3.1. Dùng môi trường test và dữ liệu tổng hợp

Ưu tiên môi trường Development/Test có cấu hình quyền tương tự Production. Dùng dữ liệu tổng hợp hoặc dữ liệu đã ẩn danh, có thể nhận diện rõ từng phạm vi.

Không cần sao chép dữ liệu cá nhân hoặc dữ liệu tài chính nhạy cảm thật vào tài khoản thử nghiệm chỉ để kiểm tra RLS. Một bộ dữ liệu synthetic có các dòng sentinel riêng cho từng vùng, phòng ban và mức phân loại thường đủ để chứng minh policy.

Ví dụ dữ liệu Sales test:

| Order ID | Region | Department | Revenue | Margin | Classification |
|---|---|---|---:|---:|---|
| T-N-001 | North | Sales | 100 | 30 | Internal |
| T-N-002 | North | Sales | 200 | 60 | Internal |
| T-S-001 | South | Sales | 300 | 90 | Internal |
| T-S-002 | South | Sales | 400 | 120 | Internal |
| T-F-001 | North | Finance | 500 | 150 | Confidential |

Thêm một bảng test riêng có các trường Restricted như Salary hoặc Customer Identifier nếu cần kiểm thử CLS. Dùng giá trị giả lập, không dùng thông tin của nhân viên/khách hàng thật.

Các dòng sentinel giúp phát hiện việc lộ dữ liệu: nếu tài khoản Sales North nhìn thấy T-S-001 hoặc T-F-001 thì negative test thất bại.

### 3.2. Xác định danh tính đại diện

Tài khoản đại diện cần giống user thật ở các thuộc tính có ảnh hưởng tới quyết định truy cập:

- Identity provider và email/UPN.
- Group membership.
- Direct role hoặc direct grant.
- License và site/workspace role.
- User attributes như Region, Department, Customer Group.
- Data source credentials.
- Trạng thái tài khoản và session.
- Quyền export, download, API hoặc embedded.

Không chỉ tạo một tài khoản “Sales User” chung rồi giả định đại diện cho mọi Sales Manager. Nếu có nhiều nhóm quyền khác nhau, mỗi nhóm cần một persona kiểm thử riêng.

### 3.3. Ma trận persona mẫu

| Persona | Group/Role | Thuộc tính | Mục đích |
|---|---|---|---|
| Sales North Manager | Sales-North-Viewer | allowed_region = North | Kiểm tra RLS một vùng |
| Sales South Manager | Sales-South-Viewer | allowed_region = South | Kiểm tra vùng khác |
| Multi-Region Director | Sales-Director | allowed_region = North, South | Kiểm tra nhiều giá trị hợp lệ |
| Finance Analyst | Finance-Analysts | department = Finance | Kiểm tra model và field Finance |
| Executive Viewer | BI-Executives | executive_scope = true | Chỉ xem KPI tổng hợp |
| Report Author | Sales-Authors | Sales model | Sửa nội dung trong folder được giao |
| BI Developer | BI-Developers | project = Development | Phát triển model |
| Mixed-Group User | Sales-North-Viewer + All-Sales-Viewer | allowed_region = North | Phát hiện quyền cộng dồn |
| Revoked User | Đã bị gỡ khỏi group | Không còn thuộc tính được cấp | Kiểm tra thu hồi quyền |
| Sales Refresh Service | Service account riêng | Chỉ scope Sales | Kiểm tra quyền tự động |

Các persona có thể là tài khoản test riêng hoặc nhóm test do IAM quản lý. Không sử dụng tài khoản dùng chung giữa nhiều người vì sẽ mất khả năng truy vết ai đã thực hiện thao tác.

## 4. Xác định quyền hiệu lực trước khi chạy test

Trước khi kiểm tra giao diện, lập bảng quyền hiệu lực của từng user:

1. Liệt kê direct roles/grants.
2. Liệt kê tất cả group membership.
3. Lấy các role được cấp qua từng group.
4. Tổng hợp permission và resource scope.
5. Xác định user attributes và giá trị thực tế.
6. Xác định credentials dùng để query nguồn.
7. Ghi lại các quyền ngoại lệ, quyền tạm thời và thời hạn.

### 4.1. Quyền cộng dồn có thể mở rộng phạm vi

Một user có thể được gán Sales North Viewer trực tiếp nhưng đồng thời thuộc group All-Sales có quyền toàn vùng. Nếu nền tảng cộng dồn quyền, role hẹp không tự triệt tiêu quyền rộng.

Không kết luận “role Sales North đúng” chỉ vì role đó có cấu hình đúng. Phải kiểm tra tổng hợp mọi group và direct grant của tài khoản đại diện.

### 4.2. Mô hình quyền khác nhau giữa các nền tảng

Không áp dụng một quy tắc Allow/Deny chung cho mọi sản phẩm:

- Looker kết hợp các role được cấp cho user qua group và direct assignment; cần rà soát toàn bộ permission set/model set.
- Power BI có workspace roles và semantic model permissions; người dùng có quyền chỉnh sửa workspace không chịu cùng hành vi RLS như Viewer.
- Tableau đánh giá site role và permission rules ở project/workbook/data source; cách xử lý Allow, Deny và Unspecified phải được kiểm tra theo cấu hình dự án.
- BigQuery có IAM, dataset/table permissions và row access policies; quyền rộng khác có thể làm phạm vi thực tế rộng hơn mong đợi.

Hãy đọc quyền hiệu lực trong chính nền tảng và xác minh bằng user thật. Không tự suy luận rằng một Deny ở folder sẽ luôn thắng mọi quyền khác hoặc một role hẹp sẽ thu hẹp quyền rộng.

## 5. Thiết kế test case có thể lặp lại

Mỗi test case cần có:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất, ví dụ SEC-RLS-001 |
| Persona | Tài khoản đại diện |
| Preconditions | Group, role, attribute, credentials, session |
| Resource | Report, folder, model, table, field hoặc API |
| Action | Thao tác cần thử |
| Expected result | Kết quả được phép hoặc phải bị từ chối |
| Actual result | Kết quả quan sát được |
| Evidence | Screenshot đã che thông tin, log, query ID hoặc audit event |
| Severity | Critical, High, Medium hoặc Low |
| Status | PASS, FAIL, BLOCKED hoặc NOT RUN |

Expected result phải viết trước khi chạy test. Nếu test bị fail, không sửa expected để khớp actual; cần xác định policy hoặc thiết kế quyền có sai không.

### 5.1. Tiêu chí PASS

- Positive test: user truy cập được đúng resource, đúng dữ liệu và đúng thao tác được cấp.
- Negative test: user bị từ chối hoặc không nhận được dữ liệu/field ngoài phạm vi ở tất cả đường truy cập đã xác định.
- Evidence: có thể truy lại persona, thời điểm, resource, action và kết quả.
- Repeatability: người khác có thể chạy lại test với cùng cấu hình và nhận kết quả tương đương.

Nếu một user không mở được dashboard do thiếu license hoặc lỗi kết nối, đó không phải bằng chứng RLS hoạt động. Ghi BLOCKED hoặc FAIL theo nguyên nhân; không đánh dấu PASS cho một test bảo mật chưa thực sự chạy tới lớp cần kiểm tra.

## 6. Ma trận kiểm thử theo persona

Giả sử hệ thống có Sales North, Sales South, Finance và Executive. Các tài nguyên gồm Sales Dashboard, Finance Dashboard, Sales Model, Finance Model, folder Restricted và trường Salary.

| Test | Persona | Thao tác | Expected |
|---|---|---|---|
| SEC-001 | Sales North | Mở Sales Dashboard | Được phép |
| SEC-002 | Sales North | Xem bảng chi tiết Sales | Chỉ có North |
| SEC-003 | Sales North | Lọc Region = South | Không có dòng South |
| SEC-004 | Sales North | Mở Finance Dashboard | Bị từ chối |
| SEC-005 | Sales North | Truy vấn Finance Model trực tiếp | Bị từ chối |
| SEC-006 | Sales South | Mở Sales Dashboard | Được phép |
| SEC-007 | Sales South | Kiểm tra dòng sentinel North | Không thấy T-N-001/T-N-002 |
| SEC-008 | Finance Analyst | Mở Finance Dashboard | Được phép |
| SEC-009 | Finance Analyst | Xem Margin | Được phép |
| SEC-010 | Finance Analyst | Xem Salary | Chỉ được phép nếu role và chính sách quy định |
| SEC-011 | Executive | Mở Executive Dashboard | Được phép |
| SEC-012 | Executive | Truy vấn Salary | Bị từ chối |
| SEC-013 | Report Author | Sửa dashboard trong folder được giao | Được phép |
| SEC-014 | Report Author | Sửa folder Finance | Bị từ chối |
| SEC-015 | BI Developer | Sửa model Development | Được phép |
| SEC-016 | BI Developer | Publish Production không qua phê duyệt | Bị từ chối |
| SEC-017 | Mixed-Group User | Kiểm tra toàn bộ Region | Chỉ được phép trong scope đã duyệt; phát hiện group rộng nếu có |
| SEC-018 | Revoked User | Mở report sau thu hồi | Bị từ chối sau khi quyền/session được làm mới |
| SEC-019 | Sales Refresh Service | Đọc Sales source | Được phép |
| SEC-020 | Sales Refresh Service | Đọc Payroll source | Bị từ chối |

Khi một chính sách cho phép nhiều vùng, expected result phải liệt kê chính xác các vùng được phép. Không dùng expected chung chung như “xem dữ liệu của mình”.

## 7. Kiểm thử RLS bằng dữ liệu sentinel

RLS phải được kiểm tra trên cả số dòng và nội dung dữ liệu.

Với bảng mẫu ở phần 3:

| Persona | Số dòng dự kiến | Order ID được thấy |
|---|---:|---|
| Sales North Manager | 2 | T-N-001, T-N-002 |
| Sales South Manager | 2 | T-S-001, T-S-002 |
| Multi-Region Director | 4 | T-N-001, T-N-002, T-S-001, T-S-002 |
| Executive Viewer | Theo model tổng hợp được cấp | Không có quyền mặc định vào chi tiết |

Các bước:

1. Đăng nhập bằng tài khoản test.
2. Mở dashboard và ghi nhận các hàng/giá trị hiển thị.
3. Thay filter trên giao diện sang vùng không được phép.
4. Thử xóa filter hoặc chọn All nếu giao diện cho phép.
5. Mở trang chi tiết/drill-through.
6. Truy cập report hoặc Explore bằng link trực tiếp.
7. Thử truy vấn cùng model bằng đường truy cập được cấp cho user.
8. Đối chiếu với sentinel rows ở nguồn test.

Kết quả phải được giới hạn bởi policy thực thi. Nếu user chỉ không thấy South vì filter control đang mặc định North nhưng có thể chọn South và xem được, RLS đã thất bại.

### 7.1. Kiểm tra user có nhiều vùng

User được phép xem North và South cần thấy cả hai vùng, nhưng không được thấy vùng thứ ba như East. Test này phát hiện lỗi mapping thiếu, mapping thừa hoặc logic so khớp chuỗi sai.

Nếu user attribute chứa danh sách nhiều giá trị, xác minh cách nền tảng phân tách và so khớp giá trị. Không giả định chuỗi "North,South" luôn tương đương hai giá trị độc lập trong mọi connector.

### 7.2. Kiểm tra tổng hợp và suy luận

RLS có thể lọc đúng từng hàng nhưng báo cáo tổng hợp vẫn có nguy cơ tiết lộ thông tin qua nhóm quá nhỏ hoặc phép so sánh chênh lệch.

Kiểm tra:

- Nhóm chỉ có một cá nhân.
- Filter kết hợp để cô lập một người.
- Hai truy vấn gần giống nhau, chỉ khác một điều kiện.
- Tổng toàn công ty so với tổng các vùng.
- Drill-down từ aggregate xuống dữ liệu chi tiết.

Nếu dữ liệu nhạy cảm, áp dụng ngưỡng kích thước nhóm tối thiểu hoặc suppress nhóm nhỏ theo chính sách.

## 8. Kiểm thử CLS và masking

CLS kiểm soát trường nào được truy cập. Không chỉ kiểm tra cột có bị ẩn trong giao diện hay không.

Ví dụ:

| Persona | Revenue | Margin | Salary | Customer Tax ID |
|---|---:|---:|---:|---:|
| Sales Analyst | Có | Không | Không | Không |
| Finance Analyst | Có | Có | Không | Không |
| HR Restricted | Không mặc định | Không | Có | Theo nhiệm vụ |
| Executive | Aggregate được duyệt | Aggregate được duyệt | Không | Không |

Các phép thử:

1. Mở field list hoặc semantic model metadata.
2. Thử tạo chart/query với field bị hạn chế.
3. Mở nội dung đã lưu trước đó có tham chiếu field nhạy cảm.
4. Thử export underlying data.
5. Truy vấn trực tiếp nguồn nếu user được cấp đường truy cập.
6. Kiểm tra API hoặc embedded report nếu có.
7. Xác nhận masking nhất quán giữa dashboard, export và truy vấn nguồn.

Nếu field chỉ bị hidden nhưng vẫn truy vấn được, test CLS phải FAIL. Nếu user không cần field, phương án an toàn hơn có thể là không đưa field vào model mà họ được truy cập.

## 9. Kiểm thử folder, model và quyền chỉnh sửa

Kiểm tra riêng:

- User có thấy folder hay không?
- User có mở được nội dung trong folder không?
- Dashboard có chạy được mọi tile không?
- User có truy vấn model/Explore trực tiếp không?
- User có tạo hoặc lưu report không?
- User có sửa hoặc xóa nội dung của người khác không?
- User có thay đổi quyền chia sẻ folder không?
- User có publish model/report lên Production không?

Một user có thể thấy folder nhưng không có quyền dữ liệu để chạy dashboard. Một user có thể truy vấn model nhưng không có quyền xem folder chứa report. Cả hai đều là kết quả có thể đúng tùy thiết kế; expected phải phản ánh ma trận quyền đã duyệt.

### 9.1. Kiểm tra quyền kế thừa

Với folder cha và folder con:

1. Ghi lại quyền trực tiếp trên folder cha.
2. Ghi quyền trực tiếp trên folder con.
3. Xác định quyền được kế thừa và quyền ngoại lệ.
4. Kiểm tra user thuộc nhiều group.
5. Thử xem, sửa, di chuyển và quản lý quyền ở cả hai cấp.

Không giả định folder con tự động thu hẹp quyền Manage/Edit được kế thừa từ cha. Quy tắc kế thừa và ưu tiên quyền khác nhau theo nền tảng; hãy xác minh bằng test account.

### 9.2. Kiểm tra quyền môi trường

Một Developer có thể được phép sửa Development nhưng không được publish Production. Test cần bao gồm:

- Sửa model ở Development.
- Tạo report trong workspace thử nghiệm.
- Publish/deploy qua quy trình phê duyệt.
- Thử truy cập chức năng publish trực tiếp khi không có quyền.
- Kiểm tra tài khoản có direct permission hoặc group khác vô tình cấp quyền Production.

## 10. Kiểm thử export, API, embedded và subscription

Một dashboard bị giới hạn ở giao diện vẫn có thể lộ dữ liệu qua đường khác.

### 10.1. Export và download

Thử từng loại:

- Export PDF hoặc ảnh.
- Export dữ liệu tổng hợp.
- Download underlying/detail data.
- Download workbook/project.
- Copy report hoặc duplicate dashboard.
- Tạo subscription gửi email.

Expected phải nêu định dạng và mức chi tiết được phép. Ví dụ Executive được export PDF KPI tổng hợp nhưng không được download bảng chi tiết khách hàng.

### 10.2. API và embedded

Nếu nền tảng có API hoặc embedded analytics:

1. Dùng đúng test principal.
2. Gọi endpoint đọc report/data trong scope được cấp.
3. Thử endpoint tới model/resource ngoài scope.
4. Thử thay tham số filter hoặc resource ID.
5. Kiểm tra token, session và user attributes được truyền đúng.
6. Xác nhận backend không dùng một service credential rộng để bỏ qua phạm vi user.

Không dùng token cá nhân hoặc secret production trong tài liệu test. Lưu evidence đã che token, cookie, email cá nhân và dữ liệu nhạy cảm.

### 10.3. Subscription và lịch gửi

Kiểm tra:

- Ai được tạo schedule?
- Ai là owner của schedule?
- Report gửi cho ai?
- Dữ liệu được truy vấn bằng viewer credentials hay owner/service credentials?
- Người nhận có được phép nhận dữ liệu trong email không?
- Khi owner nghỉ việc hoặc mất quyền, schedule được chuyển giao hay dừng?

Email có thể tạo ra bản sao dữ liệu nằm ngoài BI platform. Phải xem người nhận, nội dung đính kèm, thời hạn lưu và kênh gửi là một phần của kiểm thử quyền.

## 11. Kiểm thử credentials và service account

Một data source có thể dùng credentials của owner, viewer hoặc service account. Vì vậy phải ghi rõ danh tính thực thi truy vấn.

| Kiểu credentials | Cần kiểm tra |
|---|---|
| Viewer credentials | User có quyền nguồn riêng; RLS/CLS ở nguồn được áp dụng theo user |
| Owner credentials | Owner có phạm vi đủ hẹp; chia sẻ report không vô tình mở dữ liệu nhạy cảm |
| Service account | Scope tối thiểu; không có quyền admin rộng; có audit riêng |

Các test bắt buộc:

- Service account Sales đọc được Sales source.
- Service account Sales không đọc được Payroll hoặc Finance Restricted nếu không được cấp.
- User xem report không nhận dữ liệu vượt quyền chỉ vì report dùng owner credentials.
- Khi service account bị rotate/revoke, pipeline/report xử lý lỗi theo quy trình.
- Không có secret hoặc token trong file cấu hình, workbook, URL hay evidence.

Nếu report dùng một credential rộng để đọc toàn bộ nguồn rồi chỉ filter trên giao diện, hãy coi đây là rủi ro cho tới khi chứng minh filter được thực thi an toàn ở lớp server/warehouse.

## 12. Kiểm thử trên từng nền tảng

### 12.1. Power BI

Các bước:

1. Trong Power BI Desktop, dùng View as để kiểm tra logic role RLS/OLS.
2. Dùng dữ liệu sentinel để xác nhận các hàng và cột mong đợi.
3. Publish lên môi trường test.
4. Gán user test vào security role trong Service.
5. Đăng nhập bằng user Viewer thực tế và mở app/report.
6. Thử filter, drill-through, export và truy cập semantic model.
7. Kiểm tra workspace role của user.

Lưu ý: Workspace Admin, Member và Contributor có quyền chỉnh sửa thường không bị RLS giới hạn như Viewer. Vì vậy, View as trong Desktop chỉ kiểm tra biểu thức role; nó không thay thế end-to-end test với tài khoản Viewer thật và quyền Service.

Nếu dùng dynamic RLS với USERPRINCIPALNAME(), xác minh UPN thực tế của user khớp giá trị trong bảng mapping. Kiểm tra user có nhiều dòng mapping, không có mapping, mapping sai vùng và user bị gỡ khỏi group.

### 12.2. Tableau

Các bước:

1. Tạo group/user test trong site phù hợp.
2. Gán site role và project/workbook/data source permissions.
3. Xác minh permission rules hiệu lực, gồm Allow, Deny và Unspecified.
4. Đăng nhập bằng từng user test.
5. Mở workbook, thay filter, xem chi tiết và thử download.
6. Kiểm tra data policy hoặc user filter bằng đường truy vấn được hỗ trợ.
7. Thử user thuộc nhiều group để phát hiện rule rộng.

Site role đặt giới hạn khả năng tối đa; permission rule của project/workbook/data source quyết định các thao tác cụ thể. Không chỉ nhìn group được cấp Allow mà bỏ qua các rule khác hoặc quyền site role.

### 12.3. Looker

Các bước:

1. Tạo test user và gán group/role đúng như production design.
2. Kiểm tra toàn bộ permission set và model set user nhận được.
3. Xác minh user attributes như allowed_region và department.
4. Đăng nhập bằng user test và mở Explore/dashboard.
5. Thử thay filter, mở Look trực tiếp, truy cập field bị access_grant bảo vệ.
6. Kiểm tra content access ở folder.
7. Kiểm tra quyền cộng dồn qua nhiều group/direct role.

Looker roles được cộng dồn; không dùng role hẹp để giả định đã thu hẹp role rộng. Test access_filter bằng user có một vùng, nhiều vùng, giá trị rỗng và giá trị không hợp lệ.

### 12.4. BigQuery

Các bước:

1. Dùng principal test có quyền đọc đúng bảng.
2. Chạy query đếm dòng theo Region.
3. Kiểm tra sentinel rows của vùng được phép và vùng bị cấm.
4. Truy cập field được bảo vệ bởi column policy/tag.
5. Thử query qua view hoặc BI service identity nếu báo cáo dùng view.
6. Kiểm tra group khác có cấp quyền rộng ngoài dự kiến không.

Ví dụ query đối chiếu trên bảng test:

~~~sql
SELECT
  region,
  COUNT(*) AS row_count,
  SUM(revenue) AS revenue
FROM bi_test.sales_access_fixture
GROUP BY region
ORDER BY region;
~~~

Chạy cùng query bằng từng principal và so sánh Region trả về với expected. Nếu query trả về South cho Sales North, negative RLS test FAIL dù dashboard mặc định chỉ hiển thị North.

### 12.5. Excel và Google Sheets

Các bước:

1. Đăng nhập bằng user test và mở file qua link được cấp.
2. Xác minh Viewer không sửa được vùng dữ liệu.
3. Kiểm tra Editor chỉ có quyền với file/folder được giao.
4. Thử mở file qua link trực tiếp và đường dẫn Drive/SharePoint.
5. Kiểm tra worksheet/column ẩn không bị nhầm là bảo mật.
6. Kiểm tra file export/copy có thể được chia sẻ lại.

Protect Sheet hoặc ẩn worksheet không chứng minh dữ liệu được bảo vệ. Nếu user không được xem một vùng, phải tách nguồn/file hoặc áp dụng bảo mật ở warehouse/BI model.

## 13. Kiểm thử thay đổi và thu hồi quyền

Kiểm thử không dừng ở thời điểm cấp quyền.

### 13.1. Onboarding

- Tạo user.
- Gán group theo yêu cầu đã duyệt.
- Cấp role, license và user attributes.
- Kiểm tra quyền được phép và quyền bị từ chối.
- Lưu kết quả ban đầu làm baseline.

### 13.2. Chuyển bộ phận hoặc chuyển vùng

Ví dụ Sales Manager chuyển từ North sang South:

1. Gỡ membership Sales-North.
2. Thêm membership Sales-South sau phê duyệt.
3. Cập nhật allowed_region.
4. Kiểm tra direct roles và các group còn lại.
5. Làm mới session/identity claims theo cơ chế hệ thống.
6. Xác minh user không còn thấy North và chỉ thấy South.
7. Kiểm tra export/subscription đã tạo trước đó.

Không chỉ thêm South mà giữ North nếu nhiệm vụ mới không còn cần vùng cũ.

### 13.3. Offboarding và thu hồi

1. Vô hiệu hóa hoặc thu hồi danh tính theo quy trình IAM.
2. Gỡ group membership và direct grants.
3. Thu hồi session/token theo chính sách.
4. Kiểm tra quyền trên BI platform, warehouse, file sharing và API.
5. Chuyển ownership của report/schedule nếu cần.
6. Thử mở report và gọi API bằng tài khoản đã thu hồi.
7. Ghi evidence và xác nhận không còn đường truy cập.

Quyền có thể còn hiệu lực trong session/token đã cấp trước đó cho tới khi được làm mới hoặc hết hạn. Test phải ghi rõ thời điểm thu hồi và thời điểm kiểm tra sau khi session được invalidated; không kết luận từ một tab cũ đang mở.

## 14. Quản lý evidence và kết quả kiểm thử

### 14.1. Evidence tối thiểu

Mỗi test nên lưu:

- Test ID và phiên bản policy/report/model.
- Tài khoản test hoặc mã persona; tránh ghi mật khẩu/token.
- Group membership và user attributes tại thời điểm chạy.
- Thời gian, môi trường và resource.
- Action và expected result.
- Actual result.
- Screenshot đã che dữ liệu nhạy cảm, log hoặc query result.
- Người chạy test và người review.

Evidence phải chứng minh kết quả mà không tạo thêm rò rỉ dữ liệu. Nếu screenshot có email cá nhân, customer ID hoặc giá trị restricted, hãy mask trước khi lưu/chia sẻ.

### 14.2. Phân loại kết quả

| Status | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Actual khớp expected | Lưu evidence |
| FAIL | Actual vi phạm expected | Mở defect/security finding |
| BLOCKED | Không thể chạy do license, identity, môi trường hoặc dependency | Ghi blocker và người xử lý |
| NOT RUN | Chưa thực hiện | Không được tính là đã kiểm thử |
| WAIVED | Có ngoại lệ được phê duyệt | Lưu người duyệt, lý do, thời hạn và biện pháp bù |

Không đổi FAIL thành WAIVED nếu chưa có người có thẩm quyền phê duyệt ngoại lệ. Không tính BLOCKED hoặc NOT RUN là PASS.

### 14.3. Severity của lỗi

- **Critical:** user ngoài phạm vi truy cập được dữ liệu Restricted/nhạy cảm hoặc có quyền admin ngoài dự kiến.
- **High:** RLS/CLS thất bại, export hoặc API lộ dữ liệu vượt quyền, quyền production không được kiểm soát.
- **Medium:** quyền chỉnh sửa/chia sẻ vượt nhiệm vụ nhưng chưa có bằng chứng lộ dữ liệu nhạy cảm.
- **Low:** mô tả role, folder hoặc evidence chưa đầy đủ nhưng không làm mở rộng truy cập.

Severity chính thức cần theo quy trình incident và phân loại dữ liệu của tổ chức.

## 15. Bài thực hành: kiểm thử quyền cho Sales và Finance

Một công ty có:

- Sales North và Sales South.
- Finance Analyst.
- Executive Viewer.
- BI Developer.

Dữ liệu test:

| Order ID | Region | Department | Revenue | Margin | Salary |
|---|---|---|---:|---:|---:|
| T-N-001 | North | Sales | 100 | 30 | NULL |
| T-N-002 | North | Sales | 200 | 60 | NULL |
| T-S-001 | South | Sales | 300 | 90 | NULL |
| T-S-002 | South | Sales | 400 | 120 | NULL |
| T-F-001 | North | Finance | 500 | 150 | NULL |

Salary được kiểm thử bằng một bảng synthetic riêng có giá trị giả lập. Không đưa dữ liệu lương thật vào fixture.

Yêu cầu:

1. Tạo persona test cho từng group.
2. Viết ít nhất 10 positive tests và 10 negative tests.
3. Kiểm tra Sales North không xem được South và Finance.
4. Kiểm tra Sales South không xem được North.
5. Kiểm tra Finance Analyst được xem Margin nhưng chỉ xem Salary nếu chính sách cho phép.
6. Kiểm tra Executive xem được KPI tổng hợp nhưng không truy cập Salary hoặc chi tiết khách hàng.
7. Tạo Mixed-Group User thuộc Sales North và All-Sales; xác định quyền hiệu lực.
8. Thử mở dashboard qua link trực tiếp, drill-through và export.
9. Thử query BigQuery bằng user test và service account.
10. Gỡ group của một user, làm mới session rồi kiểm tra thu hồi.
11. Ghi expected, actual, evidence, severity và status.
12. Đề xuất cách xử lý mọi test FAIL hoặc BLOCKED.

### Gợi ý tự đối chiếu

- Sales North chỉ thấy T-N-001 và T-N-002.
- Sales South chỉ thấy T-S-001 và T-S-002.
- Finance Analyst được xem Margin theo role; Salary phụ thuộc chính sách Restricted riêng.
- Executive chỉ xem KPI tổng hợp được duyệt; không tự động có quyền xem dòng chi tiết.
- Mixed-Group User có thể bị mở rộng quyền qua All-Sales; phải sửa group membership hoặc policy.
- Dashboard filter không thay thế RLS ở nguồn/semantic layer.
- Service account chỉ được đọc các nguồn được giao; quyền của service account không nên vô tình mở dữ liệu cho mọi viewer.
- User đã thu hồi chỉ được xác nhận mất quyền sau khi identity/session/token được làm mới theo cơ chế hệ thống.

## 16. Checklist trước khi ký xác nhận bảo mật

### Persona và quyền hiệu lực

- [ ] Có tài khoản đại diện cho từng nhóm quyền quan trọng.
- [ ] Group membership và direct roles được ghi nhận.
- [ ] User attributes đúng với danh tính test.
- [ ] Đã kiểm tra quyền cộng dồn qua nhiều group.
- [ ] Không dùng Admin để thay thế end-to-end test của Viewer.

### Positive và negative tests

- [ ] User hợp lệ mở đúng report/model/folder.
- [ ] RLS chỉ trả về hàng được phép.
- [ ] CLS/masking bảo vệ field nhạy cảm.
- [ ] Thay filter không thể vượt RLS.
- [ ] Link trực tiếp và Explore/API không vượt scope.
- [ ] Export/download/subscription tuân thủ policy.
- [ ] Embedded report và service account dùng đúng identity/scope.
- [ ] Quyền edit/publish/admin được giới hạn theo nhiệm vụ.

### Vòng đời và evidence

- [ ] Đã test onboarding, chuyển bộ phận và offboarding.
- [ ] Session/token cũ được xử lý theo chính sách thu hồi.
- [ ] Có evidence đã che dữ liệu nhạy cảm.
- [ ] FAIL, BLOCKED, NOT RUN và WAIVED được phân loại đúng.
- [ ] Finding Critical/High được xử lý trước phát hành hoặc có quyết định ngoại lệ chính thức.
- [ ] Có người chịu trách nhiệm và lịch regression test.

## Ghi nhớ

**Một cấu hình quyền chỉ được xem là đáng tin sau khi đã kiểm tra bằng danh tính đại diện và chứng minh cả truy cập được phép lẫn truy cập bị từ chối.** Hãy kiểm tra quyền hiệu lực từ mọi group/direct role, xác minh RLS/CLS ở lớp thực thi, thử đường truy cập trực tiếp, export, API và service account, rồi kiểm tra lại khi quyền thay đổi hoặc bị thu hồi. Lưu expected result và evidence để có thể chạy lại bộ kiểm thử bảo mật cho báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Microsoft Learn — Row-level security (RLS) with Power BI](https://learn.microsoft.com/power-bi/enterprise/service-admin-rls)
- [Microsoft Learn — Object-level security (OLS)](https://learn.microsoft.com/power-bi/enterprise/service-admin-ols)
- [Microsoft Learn — Roles in workspaces in Power BI](https://learn.microsoft.com/power-bi/collaborate-share/service-roles-new-workspaces)
- [Tableau Help — Permissions](https://help.tableau.com/current/online/en-us/permissions.htm)
- [Tableau Help — Data Policies](https://help.tableau.com/current/server/en-us/data_policy.htm)
- [Google Cloud — Looker access control and permission management](https://cloud.google.com/looker/docs/access-control-and-permission-management)
- [Google Cloud — BigQuery row-level security](https://cloud.google.com/bigquery/docs/row-level-security-intro)
- [Google Cloud — BigQuery column-level security](https://cloud.google.com/bigquery/docs/column-level-security-intro)
- [NIST SP 800-53 Rev. 5 — Access Control](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
