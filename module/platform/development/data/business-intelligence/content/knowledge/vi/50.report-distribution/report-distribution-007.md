# Quản lý phiên bản được phát hành và thông báo thay đổi

Một nhóm BI phát hành dashboard doanh thu cho Ban điều hành và các giám đốc vùng. Sau khi báo cáo được sử dụng, nhóm phát triển bổ sung chỉ số doanh thu thuần, đổi cách tính đơn hoàn tiền và sắp xếp lại trang tổng quan. Nếu ghi đè dashboard hiện tại mà không lưu phiên bản, người dùng không biết con số đã thay đổi từ khi nào, nhóm tài chính không thể tái lập kết quả của kỳ trước và các liên kết hoặc lịch gửi có thể tiếp tục dùng nội dung cũ. Nếu chỉ gửi thông báo “dashboard đã cập nhật”, người nhận cũng không biết thay đổi nào ảnh hưởng đến công việc của họ.

Trong chương **Phân phối báo cáo** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn quản lý phiên bản báo cáo sau khi phát hành và thông báo thay đổi có kiểm soát. Người học sẽ phân biệt phiên bản định nghĩa báo cáo với lần refresh dữ liệu, xây dựng quy ước version, phân loại thay đổi, lưu release notes, phát hành qua môi trường phát triển/kiểm thử/sản xuất, đánh giá tương thích, lập kế hoạch rollback và thông báo đúng nhóm người nhận. Bài học cũng trình bày cách duy trì lịch sử và dấu vết phát hành trong Excel, Power BI, Tableau và Looker.

> **Nguyên tắc:** Mỗi bản phát hành phải trả lời được bốn câu hỏi: phiên bản nào đang chạy, thay đổi gì so với bản trước, ai bị ảnh hưởng và có thể quay lại trạng thái ổn định nào nếu phát sinh lỗi. Refresh dữ liệu thường xuyên không đồng nghĩa với phát hành phiên bản báo cáo mới.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt phiên bản báo cáo, phiên bản semantic model và snapshot dữ liệu.
2. Thiết kế quy ước version dễ đọc và có thể truy vết.
3. Phân loại thay đổi thành breaking, feature và fix.
4. Xác định ảnh hưởng tới KPI, bộ lọc, quyền, export, lịch gửi và nội dung nhúng.
5. Viết release notes cho người dùng nghiệp vụ và changelog kỹ thuật cho nhóm BI.
6. Quản lý bản phát triển, kiểm thử và sản xuất.
7. Kiểm tra tính tương thích ngược và phụ thuộc của báo cáo.
8. Phát hành theo từng bước và xác nhận phiên bản đang hoạt động.
9. Lập kế hoạch rollback và bảo toàn dữ liệu lịch sử.
10. Thông báo thay đổi đúng người nhận, đúng thời điểm và theo mức ảnh hưởng.

## 2. Phân biệt các loại phiên bản

Một dashboard có thể không thay đổi định nghĩa nhưng dữ liệu bên dưới vẫn được cập nhật mỗi ngày. Vì vậy cần quản lý riêng các khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Report version | Phiên bản bố cục, biểu đồ, filter, mô tả và logic báo cáo | Sales Dashboard 2.1.0 |
| Semantic model version | Phiên bản mô hình, measure, relationship và định nghĩa field | Sales Model 3.2.0 |
| Data snapshot/as-of | Mốc dữ liệu được nạp hoặc chốt | Data as of 31/03/2025 23:59 ICT |
| Refresh run | Một lần làm mới dữ liệu hoặc extract | Refresh hoàn tất lúc 02:15 |
| Release | Gói thay đổi được kiểm tra và đưa vào sử dụng | Release BI-2025-04-02 |

Không tăng report version chỉ vì dataset refresh thành công. Ngược lại, thay đổi công thức KPI, quyền truy cập hoặc bộ lọc mặc định có thể cần một phiên bản phát hành mới dù dữ liệu không đổi.

### 2.1. Vì sao phải quản lý riêng report và data snapshot?

Giả sử Sales Dashboard phiên bản 2.1.0 được refresh mỗi ngày:

- Ngày 01/04: doanh thu tháng 3 là 4,2 tỷ VND.
- Ngày 02/04: nguồn ghi nhận thêm một khoản hoàn tiền, doanh thu điều chỉnh còn 4,15 tỷ VND.
- Định nghĩa và bố cục dashboard không đổi.

Report version vẫn là 2.1.0, nhưng snapshot và refresh run đã khác. Nếu thay công thức Net Sales để trừ thêm phí hoàn hàng, đó là thay đổi logic và cần quản lý như một release của report/semantic model.

### 2.2. Các thành phần cần có mã định danh

Với báo cáo quan trọng, ghi nhận:

- Report ID hoặc URL ổn định.
- Tên và owner.
- Report version.
- Semantic model/dataset version nếu được quản lý riêng.
- Release ID.
- Snapshot/watermark dữ liệu.
- Thời điểm phát hành và môi trường.
- Người phê duyệt.

## 3. Quy ước đánh số phiên bản

Một quy ước đơn giản là MAJOR.MINOR.PATCH. Đây là chính sách quản trị được đề xuất cho nhóm BI; không phải mọi nền tảng BI đều tự động hỗ trợ hoặc bắt buộc dùng định dạng này.

| Thành phần | Khi tăng | Ví dụ |
|---|---|---|
| MAJOR | Thay đổi phá vỡ tương thích hoặc làm thay đổi ý nghĩa KPI đã công bố | 2.4.3 → 3.0.0 |
| MINOR | Thêm tính năng hoặc chỉ số mới mà vẫn giữ hành vi cũ | 2.4.3 → 2.5.0 |
| PATCH | Sửa lỗi không đổi hợp đồng sử dụng hoặc định nghĩa KPI | 2.4.3 → 2.4.4 |

### 3.1. Ví dụ thay đổi

**PATCH — 2.4.3 → 2.4.4**

- Sửa lỗi nhãn tháng hiển thị sai.
- Sửa căn lề bảng.
- Sửa lỗi tooltip nhưng không đổi số liệu.

**MINOR — 2.4.3 → 2.5.0**

- Thêm biểu đồ doanh thu theo kênh Online/Store.
- Thêm filter nhóm sản phẩm.
- Thêm measure số đơn hoàn tất, giữ nguyên các measure hiện có.

**MAJOR — 2.4.3 → 3.0.0**

- Đổi định nghĩa Net Sales từ Gross − Discount sang Gross − Discount − Refund.
- Đổi trường ngày mặc định từ Order Date sang Payment Date.
- Xóa field đang được workbook hoặc dashboard khác sử dụng.
- Thay đổi quyền khiến một nhóm người dùng không còn truy cập được nội dung trước đây.

Nếu một thay đổi nhỏ về giao diện gây thay đổi hành vi người dùng hoặc làm hỏng link/automation, hãy đánh giá mức ảnh hưởng thực tế thay vì chỉ dựa vào kích thước code change.

### 3.2. Không tái sử dụng số phiên bản

Một version đã phát hành không được gán lại cho nội dung khác. Nếu bản 2.5.0 đã được publish rồi phải sửa lỗi, phát hành 2.5.1 hoặc 2.6.0 theo tính chất thay đổi. Không âm thầm ghi đè nội dung nhưng vẫn giữ cùng version.

### 3.3. Version của file và version nghiệp vụ

Tên file có thể chứa ngày hoặc release ID, ví dụ:

SalesDashboard_2.5.0_2025-04-02.pbix

Tên file là nhãn tiện quản lý; cần ghi cùng version trong release registry hoặc phần mô tả của báo cáo. Không dựa duy nhất vào tên file vì người dùng có thể đổi tên hoặc tạo bản sao.

## 4. Phân loại thay đổi và đánh giá ảnh hưởng

Trước khi phát hành, ghi rõ loại thay đổi và thành phần bị ảnh hưởng.

### 4.1. Nhóm thay đổi

| Nhóm | Ví dụ | Câu hỏi đánh giá |
|---|---|---|
| KPI/logic | Sửa công thức doanh thu, tỷ lệ chuyển đổi | Có thay đổi kết quả lịch sử hoặc mục tiêu không? |
| Data model | Đổi relationship, grain, join hoặc nguồn | Có ảnh hưởng measure và báo cáo phụ thuộc không? |
| Schema | Đổi tên/xóa field, đổi kiểu dữ liệu | Có làm hỏng query, workbook hoặc API không? |
| Filter | Đổi filter mặc định, date range hoặc RLS | Ai sẽ nhìn thấy tập dữ liệu khác trước? |
| Permission | Đổi group, role, access grant hoặc export | Ai được thêm/bớt quyền? |
| UX/layout | Đổi trang, chart, tên tab, thứ tự field | Người dùng có cần hướng dẫn lại không? |
| Schedule | Đổi giờ refresh hoặc subscription | Người nhận có bị thay đổi thời điểm nhận? |
| Connector | Đổi credentials, gateway hoặc data source | Có cần xác thực hoặc cấu hình lại? |

### 4.2. Breaking change

Một thay đổi có thể phá vỡ tương thích nếu:

- Xóa hoặc đổi tên field được dùng bởi report khác.
- Đổi kiểu dữ liệu của field.
- Đổi định nghĩa KPI mà không giữ measure cũ.
- Đổi grain hoặc quan hệ join.
- Thay filter mặc định khiến số liệu lịch sử không còn so sánh trực tiếp.
- Thu hẹp quyền làm người dùng hoặc automation không còn truy cập.
- Đổi URL, report ID, API contract hoặc đường dẫn file đang được nhúng.

Breaking change cần có kế hoạch chuyển đổi, thông báo trước, thời hạn chuyển và hướng dẫn cho người dùng bị ảnh hưởng.

### 4.3. Thay đổi không phá vỡ tương thích

Thêm biểu đồ mới, thêm trường tùy chọn hoặc sửa nhãn thường có thể phát hành dạng MINOR/PATCH nếu không làm đổi định nghĩa, quyền hoặc hành vi đang được sử dụng. Tuy nhiên vẫn phải kiểm tra các phụ thuộc và layout trên thiết bị của người nhận.

## 5. Lưu changelog và release notes

Changelog phục vụ nhóm kỹ thuật; release notes phục vụ người dùng nghiệp vụ. Hai nội dung có thể dùng chung một nguồn nhưng cần diễn đạt theo người đọc.

### 5.1. Mẫu changelog kỹ thuật

| Trường | Nội dung |
|---|---|
| Release ID | BI-SALES-2025-04 |
| Report | Sales Dashboard |
| Version | 2.5.0 |
| Environment | Production |
| Release date | 02/04/2025 09:00 ICT |
| Owner | BI Reporting Team |
| Approver | Sales Operations Owner |
| Data model | Sales Model 3.2.0 |
| Change type | MINOR |
| Dependencies | Orders dataset, Date dimension, RLS groups |
| Validation | KPI reconciliation, RLS, filter and export tests |
| Rollback target | Sales Dashboard 2.4.3 |

### 5.2. Mẫu release notes cho người dùng

Release notes nên trả lời:

- Bản mới là phiên bản nào?
- Phát hành lúc nào?
- Điều gì thay đổi?
- Người dùng được lợi gì?
- Có việc nào họ cần làm?
- Thay đổi có ảnh hưởng số liệu lịch sử, filter, quyền hoặc lịch gửi không?
- Liên hệ ai khi gặp vấn đề?

Ví dụ:

**Sales Dashboard 2.5.0 — Phát hành ngày 02/04/2025**

- Bổ sung biểu đồ doanh thu theo kênh Online/Store.
- Thêm filter nhóm sản phẩm.
- Giữ nguyên định nghĩa Net Sales và các KPI hiện có.
- Không cần thay đổi link truy cập.
- Dashboard đã được kiểm tra số liệu theo tháng và quyền theo vùng.

### 5.3. Mô tả tác động bằng ngôn ngữ nghiệp vụ

Không chỉ ghi “refactor DAX” hoặc “update model”. Hãy giải thích người dùng sẽ thấy gì khác. Ví dụ:

- Kỹ thuật: thay relationship từ Ship Date sang Order Date.
- Nghiệp vụ: báo cáo doanh thu tháng nay phân nhóm theo ngày đặt hàng; số liệu có thể khác các bản trước vốn dùng ngày giao hàng.

Nếu thay đổi làm số liệu lịch sử khác đi, nêu rõ kỳ bị ảnh hưởng và có cần tính lại báo cáo đã gửi hay không.

## 6. Quản lý môi trường phát triển, kiểm thử và sản xuất

Tách môi trường giúp phát hiện lỗi trước khi người dùng nhận bản mới.

### 6.1. Ba môi trường

| Môi trường | Mục đích | Ai sử dụng |
|---|---|---|
| Development | Xây dựng và thử thay đổi | BI Developer |
| Test/UAT | Kiểm tra logic, số liệu, quyền và nghiệp vụ | BI QA, Data Owner, Business Owner |
| Production | Báo cáo đang được sử dụng chính thức | Người dùng được cấp quyền |

Không sửa trực tiếp production nếu tổ chức có quy trình promotion qua môi trường. Nếu nền tảng không hỗ trợ môi trường tách biệt hoàn chỉnh, dùng project/workspace hoặc bản sao kiểm thử được kiểm soát và ghi rõ hạn chế.

### 6.2. Quy trình promotion

1. Tạo thay đổi trong Development.
2. Ghi version dự kiến và loại thay đổi.
3. Kiểm tra syntax, dependency và kết nối.
4. Chạy test dữ liệu, KPI và filter.
5. Thử quyền bằng tài khoản đại diện.
6. Business Owner xác nhận nội dung và tác động.
7. Đưa bản đã duyệt sang Test/UAT.
8. Kiểm tra link, schedule, export, embed và subscription.
9. Phê duyệt release.
10. Promotion sang Production.
11. Xác minh version production và chạy smoke test.
12. Gửi release notes và cập nhật registry.

### 6.3. Kiểm soát khác biệt môi trường

Trước khi promotion, so sánh:

- Data source và schema.
- Credentials, gateway và service account.
- Parameter hoặc environment variables.
- User/group/role và RLS.
- URL, folder, workspace hoặc project.
- Schedule, subscription và destination.
- Field ID, report ID hoặc content ID.

Không sao chép credentials hoặc secret vào tài liệu release notes. Cấu hình bí mật cần được quản lý bằng cơ chế bảo mật của nền tảng.

## 7. Kiểm thử trước khi phát hành

### 7.1. Kiểm tra định nghĩa và số liệu

- KPI có cùng công thức đã phê duyệt không?
- Số liệu tổng và theo kỳ có đối soát với baseline không?
- Có thay đổi grain, relationship hoặc join không?
- Có phát sinh duplicate, missing rows hoặc NULL mới không?
- Có thay đổi date range hoặc timezone không?

### 7.2. Kiểm tra trải nghiệm

- Tên báo cáo, tiêu đề, chú giải và định dạng số có đúng không?
- Filter mặc định có hợp lý không?
- Drill-down, cross-filter và bookmark có hoạt động không?
- Dashboard có hiển thị tốt trên kích thước màn hình mục tiêu không?
- Link cũ có còn hoạt động không?

### 7.3. Kiểm tra quyền và phân phối

- Nhóm người dùng cũ có còn quyền đúng không?
- Người dùng không được phép có bị chặn không?
- RLS/OLS, access_filter và access_grant có còn hiệu lực không?
- Export và download có đúng chính sách không?
- Schedule, subscription, email và embed có hoạt động không?

### 7.4. Kiểm tra hiệu năng

- Thời gian mở dashboard.
- Thời gian chạy truy vấn quan trọng.
- Refresh duration và trạng thái gateway.
- Kích thước file hoặc extract.
- Giới hạn concurrency hoặc quota theo nền tảng.

Ghi kết quả test, người chạy và snapshot. Không phát hành chỉ vì báo cáo mở được; cần xác nhận số liệu và quyền.

## 8. Phát hành trong Excel và Microsoft 365

Excel thường được quản lý qua workbook lưu trên SharePoint hoặc OneDrive for Business. Cần phân biệt lịch sử file với version nghiệp vụ của báo cáo.

### 8.1. Version History

SharePoint/OneDrive có thể giữ lịch sử phiên bản của file theo cấu hình thư viện. Người quản lý có thể xem ai sửa, thời điểm sửa và khôi phục bản trước trong phạm vi chính sách lưu trữ.

Quy trình:

1. Lưu workbook chính thức ở thư viện được quản lý.
2. Bật/chọn chính sách version history phù hợp với tổ chức.
3. Ghi version nghiệp vụ trong release registry hoặc phần About của workbook.
4. Lưu bản kiểm thử trước khi thay workbook production.
5. Sau khi phát hành, kiểm tra link và quyền.
6. Khi rollback, khôi phục bản file phù hợp và xác minh kết nối dữ liệu.

Version History của file không tự ghi nhận ý nghĩa thay đổi KPI. Vẫn cần changelog/release notes riêng.

### 8.2. Phát hành workbook

- Dùng tên file ổn định hoặc đường dẫn ổn định khi người dùng đã bookmark.
- Cân nhắc lưu bản phát hành theo thư mục/version riêng nếu cần giữ bản chụp kiểm toán.
- Kiểm tra named range, Power Query, PivotTable, external links và data connections.
- Kiểm tra macro/VBA và chữ ký số nếu workbook có macro theo chính sách tổ chức.
- Kiểm tra quyền View/Edit và link chia sẻ sau khi thay file.

### 8.3. Rollback

Nếu bản mới lỗi:

1. Tạm dừng phân phối file mới hoặc thông báo bản đang có sự cố.
2. Xác định bản Version History hoặc bản release đã lưu trước đó.
3. Khôi phục theo quy trình được phê duyệt.
4. Kiểm tra công thức, query, data source và quyền.
5. Xác nhận link mà người dùng đang sử dụng trỏ tới bản đúng.
6. Ghi sự cố và phát hành thông báo cập nhật.

Không xóa lịch sử file để thay bằng một bản cũ mà không ghi nhận sự kiện rollback.

## 9. Phát hành trong Power BI

Power BI có thể quản lý nội dung bằng workspace, App, deployment pipeline và source control tùy kiến trúc sử dụng.

### 9.1. Quản lý phiên bản nguồn

Với dự án hỗ trợ Power BI Project (.pbip), nhóm có thể lưu source files trong Git để theo dõi thay đổi, review và phối hợp. Nếu dùng file .pbix, lưu bản phát hành và release notes ở kho được quản lý; không xem tên file là nguồn duy nhất của lịch sử.

### 9.2. Deployment Pipeline

Khi tenant và license/capacity hỗ trợ, deployment pipeline có thể giúp promotion giữa Development, Test và Production. Trước và sau khi deploy:

- Kiểm tra mapping data source và parameters.
- Kiểm tra credentials và gateway.
- Kiểm tra semantic model refresh.
- Kiểm tra App audiences và quyền chia sẻ.
- Kiểm tra RLS/OLS bằng user thực tế.
- Kiểm tra report links, subscriptions và export.

Không giả định deployment tự động chuyển mọi thiết lập ngoài nội dung report/model; xác minh các thiết lập môi trường sau mỗi lần promotion.

### 9.3. Cập nhật App và thông báo

Sau khi cập nhật report trong workspace:

1. Kiểm tra report và semantic model ở workspace.
2. Xác nhận audience và quyền.
3. Cập nhật/publish App theo quy trình của tổ chức.
4. Mở App bằng tài khoản người dùng đại diện.
5. Xác nhận phiên bản và ngày cập nhật hiển thị.
6. Gửi release notes cho các audience bị ảnh hưởng.

### 9.4. Rollback

Rollback có thể cần khôi phục source PBIP/PBIX, redeploy phiên bản ổn định trước và khôi phục cấu hình liên quan. Trước khi rollback semantic model, kiểm tra report phụ thuộc, refresh, credentials, RLS và thay đổi schema. Nếu dữ liệu đã được nạp theo schema mới, khôi phục report cũ có thể vẫn cần xử lý tương thích dữ liệu.

## 10. Phát hành trong Tableau

Tableau Cloud/Server có thể lưu workbook, view và published data source; cách promotion tùy việc tổ chức dùng project, content migration, revision history hoặc source control ngoài nền tảng.

### 10.1. Quản lý revision

Nếu Revision History được bật và hỗ trợ cho nội dung đó, có thể xem hoặc khôi phục revision trước. Với quy trình release chính thức, vẫn nên lưu:

- Bản workbook/data source đã publish.
- Tên project và site.
- Version nghiệp vụ.
- Release notes.
- Owner và approver.
- Extract refresh schedule.

### 10.2. Promotion giữa project/môi trường

1. Publish bản thử nghiệm vào project Test.
2. Kiểm tra published data source và connection.
3. Thử filter, parameter, permissions và row-level restriction.
4. Kiểm tra subscription và embedded view.
5. Phê duyệt nội dung.
6. Publish hoặc chuyển bản đã duyệt vào project Production theo quy trình quản trị.
7. Xác minh URL, quyền và subscription sau phát hành.

### 10.3. Rollback

Khôi phục revision trước hoặc publish lại bản workbook đã lưu. Kiểm tra data source, credentials, extract, permission rules và URL sau khi khôi phục. Không giả định khôi phục workbook cũng tự khôi phục phiên bản published data source hoặc mọi cấu hình liên quan.

## 11. Phát hành trong Looker

Looker quản lý LookML bằng Git integration và quy trình phát triển/deploy. Cần phân biệt commit trong nhánh phát triển với phiên bản đã deploy cho người dùng.

### 11.1. Branch, commit và deploy

Quy trình thường gặp:

1. Tạo branch cho thay đổi.
2. Sửa LookML trong Development Mode.
3. Chạy LookML validation và kiểm tra nội dung.
4. Chạy truy vấn thử cho Explore/measure bị ảnh hưởng.
5. Mở pull request hoặc review theo quy trình Git của nhóm.
6. Merge thay đổi đã duyệt.
7. Deploy phiên bản vào Production.
8. Kiểm tra Explore, dashboard, schedules và quyền sau deploy.

Một commit đã tồn tại trong Git chưa có nghĩa người dùng production đã thấy thay đổi. Ghi commit ID hoặc tag cùng release ID để truy vết.

### 11.2. Content validation

Sau thay đổi LookML, kiểm tra:

- Explore và field có còn hợp lệ không?
- Look/dashboard có dùng field bị đổi hoặc xóa không?
- Query có lỗi do join, relationship hoặc access grant không?
- User attributes và access filters có hoạt động đúng không?
- Scheduled deliveries có chạy và gửi đúng người không?

### 11.3. Rollback

Rollback có thể dùng revert commit hoặc deploy lại commit ổn định trước theo quy trình Git. Sau khi revert, chạy lại validation và kiểm tra nội dung phụ thuộc. Nếu thay đổi đã ảnh hưởng dữ liệu hoặc user attributes, cần có bước khôi phục tương ứng ngoài LookML.

## 12. Quản lý tương thích và phụ thuộc

Một báo cáo thường được dùng bởi nhiều thành phần:

- Dashboard khác.
- Workbook hoặc report khác.
- API hoặc embedded application.
- Email schedule/subscription.
- Export tự động.
- Quy trình họp và báo cáo quản trị.
- Người dùng đã lưu link hoặc bookmark.

### 12.1. Lập danh sách phụ thuộc

Trước khi xóa hoặc đổi field:

1. Tìm các report/Explore/workbook dùng field đó bằng công cụ lineage hoặc dependency của nền tảng.
2. Kiểm tra query, calculated field, relationship và filter.
3. Kiểm tra lịch gửi, subscription, API và embed.
4. Xác định owner của từng consumer.
5. Thông báo và thống nhất thời hạn chuyển đổi.

Nếu nền tảng không cung cấp lineage đầy đủ, dùng registry do nhóm BI duy trì và xác nhận với owner.

### 12.2. Deprecation trước khi xóa

Với field hoặc KPI sắp ngừng:

- Đánh dấu Deprecated trong mô tả và tài liệu.
- Cung cấp field thay thế.
- Nêu version sẽ ngừng hỗ trợ và ngày dự kiến.
- Cho người dùng thời gian chuyển đổi.
- Theo dõi mức sử dụng nếu nền tảng hỗ trợ.
- Chỉ xóa sau khi owner phụ thuộc xác nhận.

### 12.3. Giữ lại định nghĩa cũ khi cần so sánh

Nếu định nghĩa KPI thay đổi, có thể cần giữ measure cũ với tên rõ ràng, ví dụ Net Sales (Legacy) trong giai đoạn chuyển tiếp. Không đổi công thức dưới cùng một tên rồi để người dùng tưởng số liệu lịch sử có cùng định nghĩa.

## 13. Thông báo thay đổi cho người nhận

Không phải mọi thay đổi kỹ thuật đều cần gửi email toàn công ty. Chọn người nhận theo tác động.

### 13.1. Nhóm thông báo

| Mức | Loại thay đổi | Người cần biết |
|---|---|---|
| Thấp | Sửa lỗi chính tả, căn lề, tooltip | Owner và nhóm người dùng thường xuyên nếu giao diện thay đổi đáng kể |
| Trung bình | Thêm chart, filter hoặc dimension | Người dùng dashboard và nhóm phân tích liên quan |
| Cao | Đổi KPI, date logic, quyền, export hoặc schema | Tất cả owner và người dùng bị ảnh hưởng; có phê duyệt |
| Khẩn cấp | Dữ liệu sai, lộ dữ liệu, report không truy cập được | Người dùng chịu ảnh hưởng, owner, vận hành và nhóm xử lý sự cố |

### 13.2. Thời điểm thông báo

- Thay đổi lớn: thông báo trước khi phát hành, nêu thời gian và hành động cần làm.
- Thay đổi nhỏ: có thể thông báo cùng lúc phát hành.
- Sự cố: thông báo ngay khi đã xác định phạm vi ảnh hưởng; cập nhật khi có tiến triển.
- Ngừng hỗ trợ: thông báo trước theo thời hạn đã thỏa thuận.

### 13.3. Kênh thông báo

- Banner hoặc thông báo trong dashboard.
- Email theo nhóm người dùng.
- Kênh nội bộ hoặc trang release notes.
- Thông báo trong App/portal.
- Ticket hoặc change request cho owner kỹ thuật.

Không gửi dữ liệu nhạy cảm trong phần nội dung email nếu chỉ cần gửi link có xác thực.

### 13.4. Nội dung tối thiểu

Một thông báo thay đổi nên có:

- Tên báo cáo và version mới.
- Thời điểm có hiệu lực và múi giờ.
- Tóm tắt thay đổi bằng ngôn ngữ nghiệp vụ.
- Chỉ số, trang, filter hoặc quyền bị ảnh hưởng.
- Có thay đổi kết quả lịch sử hay không.
- Hành động người dùng cần thực hiện.
- Link release notes hoặc hướng dẫn.
- Owner và kênh hỗ trợ.

### 13.5. Mẫu thông báo

**Tiêu đề:** Sales Dashboard 3.0.0 — Thay đổi định nghĩa doanh thu thuần từ ngày 02/04

**Nội dung:**

Từ 09:00 ngày 02/04/2025 (ICT), Sales Dashboard chuyển sang phiên bản 3.0.0. Chỉ số Net Sales hiện trừ cả Discount và Refund đã ghi nhận trong kỳ. Vì vậy, số liệu của các kỳ trước có thể khác phiên bản 2.x.

Các trang doanh thu theo tháng và khu vực chịu ảnh hưởng. Link truy cập và nhóm quyền hiện tại được giữ nguyên. Người dùng không cần thao tác chuyển đổi. Vui lòng sử dụng số liệu từ phiên bản 3.0.0 cho các báo cáo mới và tham khảo release notes để biết cách đối chiếu với bản cũ.

Liên hệ BI Reporting Owner nếu cần đối soát hoặc tái lập báo cáo lịch sử.

## 14. Rollback và xử lý sự cố phát hành

Rollback là đưa báo cáo về phiên bản ổn định trước đó hoặc vô hiệu hóa thay đổi gây lỗi. Đây là một phần của kế hoạch phát hành, không phải giải pháp ứng biến sau khi sự cố xảy ra.

### 14.1. Khi nào cần rollback?

- KPI hiển thị sai vượt ngưỡng đã phê duyệt.
- Người dùng bị cấp nhầm quyền hoặc mất quyền ngoài dự kiến.
- Dashboard không mở được hoặc query lỗi nghiêm trọng.
- Refresh, subscription hoặc export thất bại trên diện rộng.
- Thay đổi làm hỏng nội dung phụ thuộc.
- Dữ liệu nhạy cảm xuất hiện với nhóm không được phép.

Với sự cố quyền hoặc lộ dữ liệu, ưu tiên khóa đường truy cập và xử lý theo quy trình incident của tổ chức; không chờ hoàn tất rollback giao diện.

### 14.2. Chuẩn bị rollback trước release

- Lưu bản release ổn định trước.
- Ghi version, commit, file hoặc revision cần khôi phục.
- Lưu cấu hình kết nối và mapping môi trường theo cách an toàn.
- Ghi danh sách report, model và schedule phụ thuộc.
- Xác định người có quyền rollback.
- Xác định tiêu chí quyết định rollback.
- Chuẩn bị thông báo cho người dùng.

### 14.3. Quy trình rollback

1. Ghi nhận incident và phạm vi ảnh hưởng.
2. Dừng phân phối hoặc tắt chức năng lỗi nếu có thể.
3. Thông báo trạng thái cho owner và người dùng bị ảnh hưởng.
4. Chọn phiên bản ổn định đã được xác minh.
5. Khôi phục report/model/configuration liên quan.
6. Chạy smoke test: mở report, truy vấn KPI, quyền, filter và lịch.
7. Xác nhận dữ liệu và quyền trở lại trạng thái mong đợi.
8. Gửi thông báo hoàn tất rollback.
9. Ghi nguyên nhân gốc, thời gian gián đoạn và hành động phòng ngừa.

### 14.4. Không phải mọi thứ đều có thể rollback cùng nhau

Khôi phục dashboard không tự khôi phục dữ liệu nguồn, snapshot, email đã gửi hoặc file người dùng đã tải. Nếu một release đã gửi PDF hoặc CSV, cần xử lý riêng bản đã phân phối: xác định người nhận, thông báo sai lệch và cung cấp bản thay thế khi cần.

## 15. Release registry và ví dụ vòng đời phiên bản

### 15.1. Registry tối thiểu

| Release ID | Report | Version | Loại | Ngày phát hành | Trạng thái | Rollback target |
|---|---|---|---|---|---|---|
| BI-SALES-001 | Sales Dashboard | 2.4.3 | PATCH | 20/03/2025 | Superseded | 2.4.2 |
| BI-SALES-002 | Sales Dashboard | 2.5.0 | MINOR | 02/04/2025 | Active | 2.4.3 |
| BI-SALES-003 | Sales Dashboard | 3.0.0 | MAJOR | 15/05/2025 | Planned | 2.5.0 |

Registry cần có link tới release notes, source commit/file, approver, test evidence và dependency list. Không lưu mật khẩu, access token hoặc secret trong registry.

### 15.2. Ví dụ vòng đời

1. 20/03: phát hành 2.4.3, sửa lỗi định dạng tháng.
2. 02/04: phát hành 2.5.0, thêm biểu đồ kênh bán.
3. 10/04: phát hiện filter Channel làm ảnh hưởng KPI tổng quan; phát hành 2.5.1 để sửa.
4. 15/05: dự kiến 3.0.0 đổi định nghĩa Net Sales; thông báo trước, giữ measure legacy trong thời gian chuyển tiếp.

Mỗi release có test evidence và người phê duyệt. Nếu 2.5.1 lỗi, rollback về 2.5.0; không đổi nội dung của 2.5.0 sau khi đã phát hành.

## 16. Bài thực hành có đáp án

Một dashboard Sales Performance đang chạy phiên bản 2.4.3. Nhóm BI đề xuất:

- Thêm biểu đồ doanh thu theo kênh bán.
- Sửa lỗi nhãn tháng.
- Đổi Net Sales từ Gross − Discount sang Gross − Discount − Refund.
- Đổi filter ngày mặc định từ Order Date sang Payment Date.
- Thêm quyền tải dữ liệu chi tiết cho một nhóm quản lý.

Dashboard được dùng bởi Ban điều hành, quản lý vùng và Finance. Một số báo cáo tháng trước đã được xuất PDF gửi email.

### Yêu cầu

1. Phân loại từng thay đổi thành PATCH, MINOR hoặc MAJOR theo quy ước bài học.
2. Thay đổi nào cần thông báo trước và phê duyệt nghiệp vụ?
3. Cần kiểm tra những phụ thuộc nào trước khi phát hành?
4. Có thể phát hành tất cả thay đổi trong cùng một release không? Nêu điều kiện.
5. Nếu bản mới làm sai KPI, cần rollback những gì?
6. PDF đã gửi trước đó có tự thay đổi khi dashboard rollback không?

### Đáp án tự đối chiếu

**1. Phân loại:**

- Thêm biểu đồ theo kênh: MINOR nếu giữ nguyên KPI và hành vi cũ.
- Sửa nhãn tháng: PATCH nếu chỉ sửa hiển thị.
- Đổi công thức Net Sales: MAJOR vì thay đổi ý nghĩa KPI.
- Đổi ngày mặc định: MAJOR nếu làm thay đổi kỳ và khả năng so sánh kết quả.
- Thêm quyền tải dữ liệu chi tiết: đánh giá như thay đổi quyền có ảnh hưởng cao; thường cần phê duyệt và có thể phát hành trong một release riêng để dễ kiểm soát.

**2. Thông báo trước:** Đổi KPI, trường ngày mặc định và quyền tải dữ liệu. Cần owner nghiệp vụ, owner dữ liệu và chủ sở hữu quyền phê duyệt.

**3. Phụ thuộc:** Dashboard khác, workbook Excel, semantic model, báo cáo tháng, API/embed, filter, schedule, subscription, RLS và export.

**4. Cùng release:** Có thể nếu các thay đổi được kiểm thử cùng nhau, có owner/approver, test evidence và kế hoạch rollback rõ. Với thay đổi KPI và quyền có rủi ro cao, nên cân nhắc tách release để giảm phạm vi sự cố.

**5. Rollback:** Khôi phục report/model/configuration ổn định trước, kiểm tra KPI, filter, quyền và lịch gửi; dừng phân phối bản lỗi và gửi thông báo cho người dùng.

**6. PDF cũ:** Không. File đã gửi là bản tĩnh; cần xác định người nhận, thông báo nếu số liệu không còn đúng và cung cấp bản thay thế khi cần.

## 17. Checklist trước và sau phát hành

### Trước phát hành

- [ ] Có Report ID, version, Release ID và owner.
- [ ] Phân loại thay đổi PATCH/MINOR/MAJOR.
- [ ] Đánh giá ảnh hưởng tới KPI, model, schema, filter, quyền và schedule.
- [ ] Kiểm tra dependency và consumer.
- [ ] Có release notes và changelog.
- [ ] Đã kiểm tra số liệu, quyền, hiệu năng và trải nghiệm.
- [ ] Đã thử ở môi trường Test/UAT.
- [ ] Có Business Owner/BI Owner phê duyệt.
- [ ] Có rollback target và người chịu trách nhiệm.
- [ ] Đã chuẩn bị thông báo theo nhóm bị ảnh hưởng.

### Sau phát hành

- [ ] Xác minh version production và thời điểm phát hành.
- [ ] Smoke test report, KPI, filter và quyền.
- [ ] Kiểm tra refresh, subscription, export và embed.
- [ ] Xác nhận link và lịch gửi còn hoạt động.
- [ ] Gửi release notes đúng nhóm.
- [ ] Cập nhật release registry.
- [ ] Theo dõi lỗi và phản hồi người dùng.
- [ ] Thu hồi hoặc thay thế nội dung cũ theo kế hoạch.
- [ ] Lưu bằng chứng phát hành và kết quả kiểm thử.

**Kết luận:** Quản lý phiên bản báo cáo là quản lý cả định nghĩa, nội dung, quyền, phụ thuộc và lịch sử phát hành. Hãy tách version báo cáo khỏi snapshot dữ liệu, phân loại thay đổi theo mức ảnh hưởng, ghi release notes dễ hiểu, kiểm thử trước khi promotion và chuẩn bị rollback. Thông báo đúng nhóm người nhận giúp họ hiểu thay đổi, biết hành động cần làm và tiếp tục sử dụng số liệu một cách nhất quán.
