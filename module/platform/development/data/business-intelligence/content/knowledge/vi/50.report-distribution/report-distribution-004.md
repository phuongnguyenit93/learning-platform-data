# Kiểm soát xuất Excel, PDF, hình ảnh và chia sẻ liên kết

## 1. Vì sao phân phối báo cáo cần được kiểm soát?

Một báo cáo đã tính đúng vẫn có thể gây rủi ro khi được xuất hoặc chia sẻ sai cách. File Excel có thể chứa dữ liệu chi tiết mà người nhận không cần; PDF có thể giữ bộ lọc cũ hoặc thiếu trang; ảnh chụp có thể cắt mất đơn vị và thời điểm cập nhật; liên kết dashboard có thể cấp quyền rộng hơn dự định.

Phân phối báo cáo là bước cuối của quy trình BI. Người tạo cần chọn đúng hình thức, xác nhận người nhận, kiểm tra nội dung được xuất và bảo đảm quyền truy cập tiếp tục được quản lý sau khi chia sẻ.

Trong **BUSINESS_INTELLIGENCE**, báo cáo phục vụ quyết định kinh doanh thường được dùng bởi nhiều nhóm với nhu cầu và quyền hạn khác nhau. Bài học thuộc chương **Phân phối báo cáo**, tập trung kiểm soát xuất Excel, PDF, hình ảnh và chia sẻ liên kết, đồng thời bảo vệ dữ liệu và duy trì tính nhất quán của số liệu đã phát hành.

Sau bài học, người học có thể:

1. Chọn định dạng phù hợp với mục đích sử dụng.
2. Phân biệt dữ liệu tổng hợp, dữ liệu chi tiết và bản chụp tĩnh.
3. Kiểm tra bộ lọc, kỳ báo cáo, thời điểm cập nhật và tổng kiểm soát trước khi xuất.
4. Phát hiện thông tin nhạy cảm trong Excel, PDF và hình ảnh.
5. Thiết lập quyền chia sẻ theo nguyên tắc quyền tối thiểu.
6. Phân biệt chia sẻ liên kết có xác thực với công khai trên Internet.
7. Quản lý tên file, phiên bản, nơi lưu trữ và thời hạn truy cập.
8. Ghi nhận người nhận, thời điểm phát hành và lịch sử thu hồi quyền.

## 2. Chọn hình thức phân phối theo nhu cầu

Không có một định dạng phù hợp cho mọi người nhận. Hãy xác định người dùng cần xem số liệu, tự phân tích, trình bày trong cuộc họp hay truy cập dashboard đang được cập nhật.

| Hình thức | Phù hợp khi | Điểm cần kiểm soát |
| --- | --- | --- |
| Liên kết dashboard | Người nhận cần xem số liệu mới nhất và tương tác bộ lọc | Đăng nhập, quyền xem, RLS, license và trạng thái refresh |
| Excel | Người nhận cần phân tích tiếp, pivot hoặc làm việc ngoại tuyến | Dữ liệu chi tiết, công thức, kết nối, sheet ẩn và phiên bản |
| PDF | Cần tài liệu cố định để đọc, lưu hồ sơ hoặc trình bày | Bộ lọc, trang, bố cục, thời điểm chụp và khả năng đọc |
| Hình ảnh PNG/JPEG | Cần chèn một biểu đồ vào slide hoặc thông báo | Độ phân giải, nhãn, đơn vị, chú thích và ngữ cảnh |
| Bản phân phối định kỳ | Người nhận cần báo cáo theo lịch | Danh sách nhận, lịch chạy, xử lý lỗi và lưu vết |

Một liên kết dashboard thường phù hợp hơn khi người nhận cần tương tác hoặc xem dữ liệu vừa cập nhật. PDF hoặc hình ảnh phù hợp khi cần một bản chụp có thể xem lại đúng như lúc phát hành. Excel chỉ nên được dùng khi người nhận có nhu cầu phân tích hoặc xử lý dữ liệu bằng bảng tính.

## 3. Xác định người nhận, mục đích và mức độ nhạy cảm

### 3.1. Xác định đối tượng nhận

Trước khi xuất, trả lời:

- Ai sẽ nhận báo cáo: cá nhân, nhóm nội bộ, đối tác hay khách hàng?
- Người nhận cần xem tổng hợp hay cần dữ liệu từng giao dịch?
- Họ có cần lọc, drill-through hoặc tải dữ liệu tiếp không?
- Họ được phép xem vùng, khách hàng hoặc đơn vị kinh doanh nào?
- File có được chuyển tiếp, tải xuống hoặc lưu trên thiết bị cá nhân không?

### 3.2. Phân loại dữ liệu

Ví dụ phân loại đơn giản:

| Mức dữ liệu | Ví dụ | Cách phân phối gợi ý |
| --- | --- | --- |
| Công khai | Chỉ số đã được phê duyệt để công bố | Kênh công khai theo quy trình truyền thông |
| Nội bộ | Tổng doanh thu theo tháng, kế hoạch đã duyệt | Tài khoản công ty hoặc nhóm nội bộ |
| Nhạy cảm | Doanh thu theo khách hàng, chiết khấu, biên lợi nhuận | Nhóm được chỉ định, quyền giới hạn và lưu vết |
| Hạn chế cao | Thông tin cá nhân, dữ liệu lương, thông tin hợp đồng | Chỉ người có thẩm quyền; hạn chế xuất file và chuyển tiếp |

Phân loại phải theo chính sách dữ liệu của tổ chức. Nếu chưa rõ mức phân loại hoặc người nhận có được phép xem hay không, cần xác nhận với chủ sở hữu dữ liệu trước khi phát hành.

### 3.3. Quyền xem và quyền xuất là hai việc khác nhau

Một người có thể được phép xem dashboard nhưng không được phép tải dữ liệu chi tiết. Ngược lại, một người có thể được cấp file Excel cụ thể nhưng không có quyền truy cập toàn bộ model nguồn.

Hãy kiểm tra riêng:

- Quyền mở báo cáo hoặc workbook.
- Quyền xem model, data source hoặc dataset.
- Quyền xem dữ liệu theo hàng (row-level security, user filter hoặc access filter).
- Quyền export dữ liệu tổng hợp.
- Quyền export dữ liệu chi tiết hoặc underlying data.
- Quyền tải workbook, tạo bản sao hoặc chia sẻ lại.

Không coi việc ẩn cột, ẩn sheet hoặc ẩn visual là biện pháp bảo mật. Nếu dữ liệu không được phép phát hành, phải loại khỏi nội dung xuất hoặc chặn bằng quyền và chính sách ở lớp dữ liệu.

## 4. Kiểm tra báo cáo trước khi xuất

### 4.1. Chốt kỳ và thời điểm dữ liệu

Trước khi tạo file hoặc ảnh, xác nhận:

- Kỳ bắt đầu và kết thúc.
- Múi giờ dùng để xác định kỳ.
- Thời điểm dữ liệu mới nhất (as-of time).
- Trạng thái refresh của nguồn, model và dataset.
- Bộ lọc đang áp dụng, gồm cả bộ lọc ẩn hoặc bộ lọc cấp trang.
- Phiên bản báo cáo và định nghĩa KPI.

Một PDF không tự cập nhật khi dữ liệu nguồn thay đổi. Một file Excel tải xuống cũng chỉ phản ánh dữ liệu tại thời điểm xuất, trừ khi workbook còn kết nối tới nguồn và được refresh theo quyền, cấu hình tương ứng.

### 4.2. Kiểm tra bộ lọc và ngữ cảnh

Đối chiếu bộ lọc đang chọn với yêu cầu người nhận. Đặc biệt chú ý:

- Tháng hoặc ngày được chọn.
- Vùng, kênh, đơn vị kinh doanh.
- Trạng thái giao dịch.
- Bộ lọc tương tác từ biểu đồ khác.
- Drill-down hoặc drill-through đang làm thay đổi phạm vi.
- Bộ lọc người dùng hoặc bảo mật theo hàng.

Nếu ảnh hoặc PDF chỉ chụp một vùng, cần thể hiện rõ bộ lọc và kỳ để người xem không hiểu nhầm là toàn bộ dữ liệu.

### 4.3. Kiểm tra tổng kiểm soát

Ví dụ báo cáo bán hàng:

| Chỉ tiêu | Kết quả kiểm soát |
| --- | ---: |
| Tổng giá trị tất cả trạng thái | 4.500 |
| Doanh thu đơn hoàn tất | 4.000 |
| Số đơn hoàn tất | 5 |
| Giá trị đơn huỷ | 500 |

Trước khi xuất, so sánh các số này với báo cáo chuẩn hoặc truy vấn nguồn. Kiểm tra đơn vị tiền, cách làm tròn, dấu phân cách hàng nghìn và việc có bao gồm thuế, phí hoặc đơn huỷ hay không.

## 5. Xuất Excel có kiểm soát

### 5.1. Chọn dữ liệu tổng hợp hay dữ liệu chi tiết

Excel có thể chứa:

- Bảng tổng hợp theo tháng, vùng hoặc kênh.
- Dữ liệu chi tiết từng giao dịch.
- PivotTable hoặc bảng phân tích đã định dạng.
- Workbook có kết nối tới dataset hoặc nguồn bên ngoài.

Chọn đúng mức dữ liệu cần thiết. Nếu người nhận chỉ cần doanh thu theo vùng, không xuất thêm mã khách hàng, email, số điện thoại hoặc ghi chú giao dịch.

### 5.2. Kiểm tra workbook sau khi xuất

Trước khi gửi file:

1. Mở file bằng ứng dụng phù hợp và kiểm tra không bị lỗi định dạng.
2. Kiểm tra tên sheet, tiêu đề, đơn vị, kỳ và thời điểm dữ liệu.
3. Kiểm tra tổng dòng, tổng tiền và số lượng thực thể.
4. Kiểm tra cột ẩn, hàng ẩn, sheet ẩn và vùng in.
5. Kiểm tra comment, note, named range và công thức không cần thiết.
6. Kiểm tra external links, query connections, Pivot cache và dữ liệu còn lưu trong workbook.
7. Kiểm tra có thông tin nhạy cảm hoặc dữ liệu ngoài phạm vi người nhận.
8. Nếu workbook có công thức, kiểm tra giá trị tính toán và nguồn tham chiếu.
9. Kiểm tra giới hạn số dòng của nền tảng export; đối chiếu số dòng thực tế với phạm vi cần phát hành để phát hiện dữ liệu bị cắt.

Xóa hoặc loại bỏ dữ liệu nhạy cảm khỏi bản xuất trước khi gửi. Ẩn cột hoặc đặt sheet ở trạng thái hidden không bảo đảm người nhận không thể khôi phục dữ liệu.

### 5.3. Dữ liệu tĩnh và workbook kết nối

| Loại file | Đặc điểm | Rủi ro cần lưu ý |
| --- | --- | --- |
| Export values | Giá trị tại thời điểm xuất | Dễ lỗi thời; không tự cập nhật |
| Workbook có công thức | Có thể tính lại trên dữ liệu đã xuất | Công thức có thể tham chiếu vùng sai hoặc dữ liệu ẩn |
| Workbook có query/connection | Có thể refresh từ nguồn | Người mở cần quyền và kết nối; refresh có thể đổi kết quả |
| Analyze in Excel / kết nối semantic model | Phân tích trên model được cấp quyền | Phụ thuộc quyền model, chính sách export và license |

Không mặc định file Excel là bản chụp cố định. Nếu workbook có kết nối, ghi rõ người nhận có thể refresh hay không và dữ liệu được truy cập theo quyền nào.

## 6. Xuất PDF để phát hành bản chụp

PDF phù hợp với báo cáo cần giữ bố cục ổn định, nhưng người nhận không thể dùng PDF như một dashboard tương tác.

### 6.1. Kiểm tra bố cục

- Chọn đúng trang hoặc tab cần phát hành.
- Kiểm tra khổ giấy, hướng ngang/dọc và tỷ lệ thu phóng.
- Tránh cắt mất tiêu đề, chú giải, nhãn trục hoặc tổng số.
- Kiểm tra bảng nhiều cột có bị thu nhỏ quá mức hay ngắt trang không hợp lý.
- Đảm bảo font tiếng Việt hiển thị đúng.
- Kiểm tra số trang, tiêu đề đầu trang và chân trang nếu có.
- Không để visual trống, lỗi tải hoặc trạng thái filter không mong muốn.

### 6.2. Đưa ngữ cảnh vào tài liệu

Một PDF quản trị nên cho biết:

- Tên báo cáo và chủ sở hữu.
- Kỳ báo cáo và múi giờ.
- Thời điểm dữ liệu được cập nhật.
- Bộ lọc quan trọng.
- Đơn vị đo và định nghĩa ngắn của KPI.
- Trạng thái dữ liệu: sơ bộ, đã đối soát hay đã khóa sổ.

Nếu báo cáo có nhiều trang, kiểm tra thứ tự và đảm bảo người đọc hiểu trang nào là tổng quan, trang nào là phân tích chi tiết.

### 6.3. PDF là ảnh chụp theo thời điểm

PDF đã gửi không tự thay đổi khi dashboard được refresh. Nếu phát hành lại sau khi số liệu thay đổi, cần tăng phiên bản hoặc ghi rõ thời điểm phát hành lại, kỳ bị điều chỉnh và lý do.

## 7. Xuất hình ảnh cho slide và thông báo

Hình ảnh phù hợp khi chỉ cần truyền đạt một biểu đồ hoặc một KPI. Nó không phù hợp để thay thế bảng dữ liệu hoặc dashboard tương tác.

Trước khi xuất ảnh:

- Chọn visual có thông điệp rõ.
- Giữ tiêu đề, đơn vị, chú giải và nguồn dữ liệu.
- Hiển thị kỳ và bộ lọc có ảnh hưởng đến kết quả.
- Chọn độ phân giải đủ cho màn hình hoặc slide.
- Kiểm tra chữ, nhãn và màu có thể đọc được khi thu nhỏ.
- Không cắt trục hoặc bỏ chú thích khiến biểu đồ gây hiểu nhầm.
- Kiểm tra ảnh không chứa dữ liệu hoặc bộ lọc nhạy cảm.

Không dùng ảnh chụp màn hình có thanh công cụ, thông báo cá nhân hoặc thông tin đăng nhập. Nếu cần hình minh họa cho tài liệu chính thức, dùng chức năng export phù hợp của nền tảng hoặc tạo ảnh từ visual đã được kiểm duyệt.

## 8. Chia sẻ liên kết báo cáo an toàn

### 8.1. Liên kết báo cáo và liên kết file

| Loại liên kết | Mở tới đâu? | Cách quản lý |
| --- | --- | --- |
| Link dashboard | Báo cáo đang lưu trên nền tảng BI | Quyền truy cập workspace/project/model |
| Link workbook | Workbook hoặc file lưu trên hệ thống tài liệu | Quyền file/thư mục và chính sách chia sẻ |
| Link export | File PDF/XLSX/ảnh đã tạo | Quyền truy cập file, thời hạn và phiên bản |
| Link công khai | Nội dung có thể truy cập không cần xác thực theo cấu hình công khai | Chỉ dùng khi đã được phê duyệt công bố |

Link dashboard thường phản ánh dữ liệu mới nhất theo trạng thái refresh và quyền của người mở. Link file export phản ánh bản chụp đã tạo, không tự cập nhật theo dashboard.

### 8.2. Nguyên tắc quyền tối thiểu

1. Chia sẻ cho nhóm hoặc tài khoản cụ thể thay vì cấp rộng cho toàn tổ chức nếu không cần.
2. Chỉ cấp quyền xem khi người nhận không cần chỉnh sửa hoặc quản trị.
3. Kiểm tra quyền của workspace, project, folder, model và file liên quan.
4. Xác nhận RLS, user attribute, data policy hoặc filter bảo mật được áp dụng cho đúng người.
5. Kiểm tra người nhận thực tế bằng tài khoản thử nghiệm có vai trò tương đương.
6. Đặt ngày hết hạn hoặc rà soát quyền định kỳ nếu nền tảng hỗ trợ.
7. Thu hồi quyền khi người nhận đổi vai trò hoặc không còn nhu cầu.

### 8.3. Không nhầm chia sẻ có xác thực với công khai

Một nút “Share” hoặc “Copy link” không nhất thiết tạo link công khai; hành vi phụ thuộc nền tảng và lựa chọn chia sẻ. Ngược lại, chức năng publish to web hoặc public link có thể làm nội dung truy cập được bởi người không đăng nhập.

Chỉ phát hành liên kết công khai khi nội dung đã được phân loại là công khai và chủ sở hữu dữ liệu phê duyệt. Không dùng link công khai để giải quyết tạm thời việc người nhận thiếu tài khoản hoặc thiếu quyền.

## 9. Kiểm soát trên Power BI, Tableau, Looker và Excel

Tên chức năng và lựa chọn export có thể khác theo phiên bản, license, cấu hình tenant và quyền của người dùng. Hãy kiểm tra cấu hình thực tế trước khi hướng dẫn người nhận.

| Nền tảng | Hình thức thường gặp | Kiểm soát cần xác minh |
| --- | --- | --- |
| Power BI | Export data, Excel, PDF, PowerPoint, chia sẻ report/app/link | Tenant export settings, workspace/report permissions, RLS, sensitivity label và khả năng chia sẻ ngoài tổ chức |
| Tableau | Download crosstab/full data, PDF, image, workbook hoặc view link | Site/project permissions, quyền Download Summary/Full Data, user filters và quyền workbook/data source |
| Looker | Download CSV, Excel, PDF, PNG và chia sẻ link Explore/Look | Model access, permissions, access filters, user attributes và quyền download |
| Excel / Microsoft 365 | Lưu workbook, chia sẻ link OneDrive/SharePoint, export PDF | Quyền file/thư mục, người có link, quyền tải xuống, lịch sử phiên bản và kết nối dữ liệu |

### 9.1. Power BI

- Phân biệt export dữ liệu từ visual với chia sẻ report hoặc app.
- Kiểm tra người dùng có quyền export summarized data hay underlying data.
- Kiểm tra RLS trong đúng ngữ cảnh người nhận và các thiết lập export của tenant.
- PDF hoặc PowerPoint là bản chụp tại thời điểm xuất; ghi rõ kỳ và thời điểm dữ liệu.
- Không coi hidden field hoặc hidden page là ranh giới bảo mật.

### 9.2. Tableau

- Phân biệt tải crosstab, summary data, full data, image, PDF và workbook.
- Kiểm tra quyền download tương ứng ở project/workbook/view và data source.
- Xác minh user filter hoặc cơ chế bảo mật dữ liệu được áp dụng trong kết quả tải.
- Nếu workbook có dữ liệu nhúng, xem xét nội dung có thể được truy cập khi tải workbook.

### 9.3. Looker

- Phân biệt tải kết quả Explore/Look với chia sẻ URL của Explore hoặc dashboard.
- Kiểm tra quyền model, Explore, folder và download.
- Xác minh access filter và user attribute theo danh tính người nhận.
- Nếu dùng lịch gửi báo cáo, kiểm tra danh sách người nhận, định dạng, điều kiện chạy và trạng thái giao.

### 9.4. Excel và Microsoft 365

- Chia sẻ workbook từ vị trí quản lý như SharePoint hoặc OneDrive theo nhóm người nhận cụ thể.
- Kiểm tra quyền file và quyền thư mục cha; quyền thư mục có thể ảnh hưởng quyền kế thừa.
- Phân biệt người được xem với người được sửa hoặc tải bản sao.
- Kiểm tra lịch sử phiên bản và khả năng thu hồi link.
- Nếu workbook kết nối nguồn dữ liệu, xác minh người nhận có quyền refresh và quyền đó có phù hợp không.

## 10. Đặt tên file, lưu trữ và quản lý phiên bản

### 10.1. Quy tắc đặt tên

Tên file nên cho biết báo cáo, kỳ, thời điểm dữ liệu và phiên bản. Ví dụ:

```text
sales-performance_2026-04_asof-2026-05-01T0630+07_v01.xlsx
sales-performance_2026-04_asof-2026-05-01T0630+07_v01.pdf
```

Tránh tên chung như `final.xlsx`, `final-new.xlsx` hoặc `latest-final2.pdf`. Không đưa thông tin cá nhân, dữ liệu nhạy cảm hoặc bí mật kinh doanh vào tên file.

### 10.2. Lưu trữ theo chính sách

- Lưu file ở kho tài liệu được tổ chức quản lý, không để rải rác trên thiết bị cá nhân.
- Áp dụng quyền thư mục và nhãn phân loại dữ liệu nếu có.
- Mã hóa hoặc bảo vệ file theo chính sách bảo mật được phê duyệt.
- Quy định thời gian lưu giữ, xóa và lưu trữ dài hạn.
- Không gửi mật khẩu file trong cùng email hoặc cùng kênh với file được bảo vệ.
- Không tạo nhiều bản sao không kiểm soát.

### 10.3. Ghi nhận thông tin phát hành

Với báo cáo quan trọng, lưu manifest hoặc nhật ký phát hành gồm:

| Trường | Ví dụ |
| --- | --- |
| report_id | SALES-MONTHLY |
| reporting_period | 2026-04 |
| timezone | Asia/Ho_Chi_Minh |
| as_of_time | 2026-05-01 06:30 +07 |
| filters | region = All; status = completed |
| source_run_id | RUN-20260501-0530 |
| format | PDF |
| classification | Internal |
| recipient_group | Sales Leadership |
| version | v01 |
| owner | BI Reporting Team |

Manifest giúp tái lập bối cảnh phát hành và điều tra khi người nhận phát hiện số liệu khác với dashboard hiện tại.

## 11. Theo dõi, thu hồi và xử lý sự cố phân phối

### 11.1. Theo dõi quyền truy cập

Định kỳ rà soát:

- Ai đang có quyền mở dashboard và workbook?
- Có link chia sẻ rộng hoặc link công khai nào còn hoạt động?
- Người nhận có còn thuộc nhóm được phép xem không?
- File export có được lưu ở vị trí đúng không?
- Có lượt tải hoặc chia sẻ bất thường cần điều tra không?

Sử dụng audit log hoặc lịch sử hoạt động của nền tảng nếu tổ chức có bật và cấp quyền truy cập.

### 11.2. Thu hồi khi có sai sót

Nếu phát hiện chia sẻ nhầm:

1. Thu hồi link hoặc quyền truy cập có thể kiểm soát ngay.
2. Dừng lịch phân phối tiếp theo nếu còn đang chạy.
3. Xác định file, phiên bản, người nhận và phạm vi dữ liệu đã chia sẻ.
4. Thông báo cho chủ sở hữu dữ liệu và bộ phận phụ trách theo quy trình nội bộ.
5. Tạo bản đúng, kiểm tra lại quyền và phát hành lại nếu được phép.
6. Ghi nhận nguyên nhân và biện pháp ngăn tái diễn.

Thu hồi quyền trên link không xóa được bản file người nhận đã tải xuống. Vì vậy cần đánh giá cả bản sao đã được phát hành và thực hiện xử lý theo quy trình của tổ chức.

## 12. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Người nhận thấy số khác dashboard | File export được tạo ở thời điểm khác hoặc bộ lọc khác | So as-of time, filter và source run |
| Excel có dữ liệu nhạy cảm ngoài dự kiến | Export underlying data hoặc workbook chứa cột/hidden sheet | Kiểm tra toàn bộ workbook và quyền export |
| PDF thiếu biểu đồ hoặc cắt bảng | Thiết lập trang, vùng in hoặc kích thước visual | Mở toàn bộ trang PDF trước khi gửi |
| Ảnh biểu đồ gây hiểu nhầm | Thiếu đơn vị, kỳ, filter hoặc trục bị cắt | Kiểm tra chú thích và ngữ cảnh |
| Người nhận mở link bị từ chối | Thiếu quyền workspace, model, file hoặc license | Kiểm tra quyền từng lớp bằng tài khoản người nhận |
| Người không thuộc nhóm vẫn mở được link | Cấp link quá rộng hoặc publish công khai | Kiểm tra loại link, danh sách quyền và audit log |
| Workbook refresh ra số khác | Nguồn đã thay đổi hoặc kết nối refresh theo quyền khác | Kiểm tra connection, credentials và thời điểm refresh |
| Không thu hồi được file đã gửi | Người nhận đã tải bản sao riêng | Xác định phạm vi bản sao và xử lý theo quy trình sự cố |
| Báo cáo định kỳ không được gửi | Lịch lỗi, người nhận sai hoặc quyền hết hạn | Kiểm tra lịch chạy, log giao và danh sách nhận |

## 13. Checklist trước khi phát hành

### Nội dung và số liệu

- [ ] Đúng báo cáo, đúng kỳ và đúng múi giờ.
- [ ] Refresh đã hoàn tất; as-of time được ghi rõ.
- [ ] Bộ lọc, trạng thái và phạm vi người dùng đúng yêu cầu.
- [ ] KPI, tổng dòng, tổng tiền và đơn vị đã được đối chiếu.
- [ ] Bản xuất không chứa dữ liệu ngoài mục đích hoặc ngoài quyền người nhận.

### Định dạng

- [ ] Excel mở được; sheet, công thức, kết nối và dữ liệu ẩn đã được kiểm tra.
- [ ] PDF đủ trang, không cắt nội dung và hiển thị tiếng Việt đúng.
- [ ] Hình ảnh rõ, đủ nhãn, đơn vị, kỳ và ngữ cảnh.
- [ ] Tên file, phiên bản và thời điểm phát hành chính xác.

### Quyền và phân phối

- [ ] Người nhận đã được xác định và có quyền phù hợp.
- [ ] Quyền xem, quyền export và quyền chia sẻ lại đã được kiểm tra riêng.
- [ ] Không có link công khai nếu chưa được phê duyệt.
- [ ] File được lưu ở vị trí được quản lý.
- [ ] Có cách theo dõi, hết hạn hoặc thu hồi quyền khi cần.

## 14. Bài thực hành: phát hành báo cáo bán hàng cho hai nhóm người nhận

**Tình huống:** nhóm BI chuẩn bị báo cáo tháng 04/2026. Ban lãnh đạo cần PDF tổng hợp doanh thu theo vùng; nhóm phân tích bán hàng cần Excel để tự phân tích theo tháng, vùng và kênh. Bảng nguồn còn có order_id, customer_id, email và internal_note. Dashboard trực tiếp có RLS theo vùng; file PDF tổng hợp không cần dữ liệu khách hàng.

Số kiểm soát của báo cáo:

| Chỉ tiêu | Giá trị |
| --- | ---: |
| Tổng giá trị tất cả trạng thái | 4.500 |
| Doanh thu đơn hoàn tất | 4.000 |
| Giá trị đơn huỷ | 500 |
| Số đơn hoàn tất | 5 |

**Yêu cầu:**

1. Chọn định dạng phù hợp cho ban lãnh đạo và nhóm phân tích.
2. Xác định các cột cần có trong Excel và các cột cần loại khỏi bản phát hành.
3. Liệt kê kỳ, bộ lọc, múi giờ, as-of time và tổng kiểm soát phải xác minh.
4. Mô tả cách kiểm tra workbook sau khi xuất, gồm sheet ẩn và kết nối dữ liệu.
5. Đề xuất bố cục PDF để người đọc hiểu kỳ và trạng thái số liệu.
6. Xác định quyền cần kiểm tra trước khi chia sẻ dashboard có RLS.
7. Giải thích vì sao không dùng link công khai để cấp quyền tạm cho người ngoài nhóm.
8. Đề xuất tên file, nơi lưu, phiên bản và manifest phát hành.
9. Mô tả cách thu hồi link nếu gửi nhầm người nhận.

### 14.1. Phần tự đối chiếu

- Ban lãnh đạo nhận PDF tổng hợp; nhóm phân tích nhận Excel có các trường đúng nhu cầu.
- Email, customer_id và internal_note không được đưa vào bản tổng hợp nếu không có mục đích và quyền rõ ràng.
- Tổng tất cả trạng thái 4.500 = doanh thu completed 4.000 + giá trị cancelled 500.
- PDF phải có kỳ, thời điểm dữ liệu, đơn vị và bộ lọc.
- Excel phải được kiểm tra cả sheet ẩn, công thức, connection và dữ liệu chi tiết.
- Dashboard link phải xác thực đúng người dùng và áp dụng đúng RLS; quyền export cần được kiểm tra riêng.
- Link công khai chỉ được dùng cho dữ liệu đã phê duyệt công bố.
- Nếu thu hồi link, cần nhớ file người nhận đã tải xuống có thể vẫn tồn tại.

**Ghi nhớ:** Chọn định dạng theo mục đích, kiểm tra dữ liệu trước khi xuất và kiểm soát quyền ở cả báo cáo lẫn file. Excel, PDF và hình ảnh là bản sao có thể tồn tại ngoài hệ thống BI; liên kết dashboard phụ thuộc quyền truy cập và trạng thái dữ liệu hiện tại. Mỗi lần phát hành cần có ngữ cảnh, phiên bản, người nhận và dấu vết để có thể kiểm tra hoặc thu hồi.
