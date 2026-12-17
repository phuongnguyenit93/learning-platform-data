# Đặt lịch làm mới và đọc lịch sử lỗi khi dữ liệu chậm cập nhật

Một báo cáo Power BI có thể hiển thị số liệu cũ dù trang report vẫn mở được và semantic model vẫn tồn tại. Nguyên nhân có thể nằm ở dữ liệu nguồn chưa hoàn tất, lịch refresh chưa chạy, thông tin xác thực hết hạn, gateway mất kết nối, truy vấn bị timeout hoặc người dùng đang mở nhầm semantic model.

Để vận hành ổn định, cần phân biệt ba thời điểm:

1. **Source ready:** dữ liệu mới đã được ghi nhận và pipeline nguồn hoàn tất.
2. **Model refreshed:** semantic model đã đọc và nạp dữ liệu thành công.
3. **Report reflects data:** report truy vấn đúng semantic model và hiển thị kết quả mới theo ngữ cảnh hiện tại.

Scheduled refresh chỉ giải quyết bước cập nhật semantic model theo lịch. Nó không tự bảo đảm pipeline nguồn đã xong, gateway luôn hoạt động hoặc mọi report đều đang dùng đúng model.

Bài này hướng dẫn cấu hình lịch refresh trong Power BI Service, kiểm tra credentials và gateway, đọc Refresh history, phân loại lỗi và thiết kế quy trình khôi phục. Ta cũng phân biệt Import, DirectQuery, Live connection và incremental refresh để chọn đúng cách cập nhật theo kiến trúc dữ liệu.

Trong module **BUSINESS_INTELLIGENCE**, tổ chức cập nhật báo cáo là một phần của hệ thống báo cáo phục vụ quyết định kinh doanh. Lịch refresh phải gắn với SLA dữ liệu, người chịu trách nhiệm, thông báo lỗi và quy trình đối soát sau khi khôi phục.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt refresh dữ liệu nguồn, refresh semantic model và cập nhật visual.
2. Xác định loại storage mode có cần scheduled refresh hay không.
3. Chuẩn bị credentials, gateway và quyền truy cập trước khi lập lịch.
4. Cấu hình scheduled refresh trong Power BI Service.
5. Sắp xếp lịch theo thời điểm hoàn tất ETL và SLA báo cáo.
6. Đọc Refresh history để tìm trạng thái, thời gian và chi tiết lỗi.
7. Phân loại lỗi credentials, gateway, network, schema, query, timeout và capacity.
8. Khôi phục refresh có kiểm soát và đối soát dữ liệu sau khi thành công.
9. Hiểu incremental refresh và tác động của query folding.
10. Thiết kế thông báo, giám sát và trách nhiệm vận hành.
11. Viết runbook cho tình huống báo cáo không cập nhật đúng hạn.

## 1. Hiểu đúng quy trình làm mới dữ liệu

### 1.1. Ba lớp cập nhật

Một luồng báo cáo điển hình:

~~~text
Nguồn dữ liệu
    |
    v
ETL / Dataflow / Warehouse
    |
    v
Power BI semantic model
    |
    v
Report visuals
    |
    v
Người dùng ra quyết định
~~~

Mỗi lớp có lịch và trạng thái riêng:

| Lớp | Việc cần hoàn tất | Bằng chứng kiểm tra |
|---|---|---|
| Nguồn | Giao dịch được ghi nhận, batch ETL hoàn tất | Batch status, watermark, source timestamp |
| Semantic model | Refresh đọc nguồn và nạp model thành công | Refresh history, thời gian bắt đầu/kết thúc |
| Report | Report dùng đúng model và truy vấn dữ liệu mới | Kiểm tra KPI, filter context, model được kết nối |

Nếu ETL kết thúc lúc 06:30 nhưng semantic model refresh lúc 06:00, refresh có thể thành công mà vẫn nạp dữ liệu cũ. Đây là lỗi thứ tự phụ thuộc, không phải lỗi Power BI.

### 1.2. Định nghĩa SLA freshness

Không dùng câu chung chung “báo cáo phải cập nhật thường xuyên”. Hãy ghi rõ:

- Dữ liệu nguồn phải hoàn tất trước mấy giờ?
- Báo cáo phải phản ánh dữ liệu đến thời điểm nào?
- Độ trễ tối đa cho phép là bao lâu?
- Ai nhận thông báo nếu refresh lỗi?
- Sau bao lâu phải khôi phục hoặc thông báo cho người dùng?

Ví dụ SLA:

| Mốc | Thời gian mục tiêu |
|---|---|
| Batch bán hàng hoàn tất | 05:30 |
| Semantic model refresh bắt đầu | 06:00 |
| Refresh hoàn tất | Trước 06:30 |
| Dashboard sẵn sàng | 07:00 |
| Báo lỗi cho owner | Ngay khi refresh thất bại |
| Xử lý hoặc thông báo sự cố | Trước 07:15 |

Các mốc này là ví dụ vận hành, không phải giới hạn mặc định của Power BI.

### 1.3. Phân biệt refresh thành công với dữ liệu mới

Trạng thái Succeeded chỉ cho biết thao tác refresh hoàn tất theo cơ chế của Power BI. Nó không tự chứng minh:

- ETL đã nạp đủ giao dịch.
- Watermark của nguồn đã tiến đến ngày cần báo cáo.
- Các bảng upstream đều là batch mới nhất.
- Không có bản ghi bị loại bởi filter hoặc Power Query.
- Report đang truy vấn đúng semantic model.

Vì vậy, cần có chỉ số kiểm tra độ mới như LastLoadTimestamp, BatchID hoặc ngày giao dịch lớn nhất đã nạp.

## 2. Xác định chế độ kết nối trước khi lập lịch

### 2.1. Import

Với Import, dữ liệu được sao chép vào semantic model. Scheduled refresh hoặc Refresh now nạp dữ liệu mới từ nguồn vào model.

Cần cấu hình:
- Data source credentials.
- Gateway nếu nguồn yêu cầu.
- Lịch refresh.
- Chính sách incremental refresh nếu có.
- Thông báo khi refresh thất bại.

Import là trường hợp điển hình cần quản lý lịch refresh.

### 2.2. DirectQuery

DirectQuery truy vấn nguồn khi người dùng tương tác với report. Scheduled refresh không nạp lại toàn bộ fact data theo cách Import.

Tuy vậy, dashboard vẫn có thể hiển thị dữ liệu cũ nếu:
- Pipeline nguồn chưa hoàn tất.
- Query cache hoặc cơ chế cache liên quan chưa cập nhật.
- Visual chưa gửi truy vấn mới.
- Nguồn hoặc gateway không truy cập được.

Nếu semantic model là composite model có cả bảng Import và DirectQuery, phần Import vẫn cần refresh theo lịch.

### 2.3. Live connection

Report dùng semantic model hoặc Analysis Services đã tồn tại. Việc cập nhật dữ liệu phụ thuộc model đích và người quản trị model đó.

Nhóm report author không tự lập lịch refresh dữ liệu cho model chủ nếu không sở hữu quyền và trách nhiệm vận hành. Hãy xác định đúng owner của semantic model đích.

### 2.4. Direct Lake

Direct Lake dùng dữ liệu trong OneLake qua nền tảng Microsoft Fabric. Cơ chế cập nhật phụ thuộc pipeline đưa dữ liệu vào OneLake, framing/metadata và cấu hình của semantic model.

Không áp dụng máy móc lịch Import cho Direct Lake. Cần kiểm tra loại Direct Lake đang dùng, cách cập nhật dữ liệu và hướng dẫn vận hành của Fabric trong môi trường triển khai.

### 2.5. Bảng quyết định nhanh

| Kiến trúc | Việc cần quản lý |
|---|---|
| Import | Scheduled refresh, credentials, gateway, incremental refresh |
| DirectQuery | Nguồn dữ liệu, ETL, gateway/network, cache và query performance |
| Live connection | Lịch và trạng thái của semantic model/Analysis Services đích |
| Composite | Refresh các bảng Import và vận hành nguồn DirectQuery |
| Direct Lake | Pipeline OneLake, Fabric capacity, metadata/framing theo kiến trúc |

Trước khi điều tra “lịch refresh không chạy”, hãy xác định model có thực sự dùng Import hay không.

## 3. Chuẩn bị trước khi bật Scheduled refresh

### 3.1. Kiểm tra quyền trong Power BI Service

Người cấu hình cần quyền phù hợp trên workspace và semantic model. Tùy tổ chức, thao tác có thể yêu cầu vai trò workspace, quyền quản lý model hoặc quyền quản lý kết nối.

Xác định:
- Ai là semantic model owner?
- Ai được phép chỉnh sửa credentials?
- Ai quản lý gateway hoặc cloud connection?
- Ai nhận thông báo lỗi?
- Ai có quyền Refresh now và thay đổi lịch?

Không dùng tài khoản cá nhân của nhân viên sắp nghỉ việc làm điểm phụ thuộc duy nhất cho một báo cáo quan trọng.

### 3.2. Kiểm tra nguồn dữ liệu

Ghi nhận đầy đủ:
- Loại nguồn: SQL Server, PostgreSQL, Excel, SharePoint, API, warehouse...
- Server/database hoặc site/path.
- Phương thức xác thực.
- Tài khoản có quyền đọc.
- Yêu cầu VPN, firewall, private network hoặc proxy.
- Tên bảng/view và schema mà Power Query sử dụng.

Nếu đường dẫn file thay đổi hoặc bảng nguồn bị đổi tên, refresh có thể thất bại dù credentials vẫn hợp lệ.

### 3.3. Credentials

Trong Power BI Service, mở phần Settings của semantic model và kiểm tra Data source credentials hoặc khu vực quản lý kết nối tương ứng.

Kiểm tra:
- Phương thức xác thực đúng với nguồn.
- Tài khoản chưa bị khóa hoặc hết hạn.
- OAuth token còn hiệu lực.
- Tài khoản có quyền SELECT/read trên bảng cần thiết.
- Các nguồn trong cùng model đều đã được cấu hình.

Credentials được lưu cho kết nối trong Service. Việc người dùng có quyền xem report không đồng nghĩa credentials nguồn đã hợp lệ.

### 3.4. Gateway cho nguồn on-premises

Nếu semantic model truy cập nguồn trong mạng nội bộ, cần gateway phù hợp.

Với báo cáo tổ chức, thường dùng On-premises data gateway ở Standard mode và được quản trị tập trung. Personal mode phù hợp một số trường hợp cá nhân, không nên mặc định dùng cho luồng vận hành chung của nhóm.

Kiểm tra:
- Gateway đã cài trên máy chủ luôn hoạt động.
- Gateway đang Online trong Service.
- Máy chủ gateway có thể truy cập nguồn.
- Phiên bản gateway được duy trì và cập nhật.
- Data source được khai báo trên gateway.
- Server/database hoặc đường dẫn khớp với nguồn trong model.
- Credentials của data source gateway hợp lệ.
- Người quản trị đã cấp quyền sử dụng connection cho semantic model owner.

Nếu dùng gateway cluster, xác định các node thành viên và trạng thái từng node theo quy trình quản trị.

### 3.5. Cloud connection và nguồn đám mây

Nguồn cloud như SharePoint Online, OneDrive, Azure SQL hoặc dịch vụ SaaS có thể dùng cloud connection và credentials riêng. Không phải nguồn cloud nào cũng cần on-premises gateway.

Hãy kiểm tra loại kết nối mà Power BI Service yêu cầu cho từng nguồn. Một semantic model kết hợp nguồn cloud và on-premises có thể cần nhiều connection khác nhau.

### 3.6. Kiểm tra privacy level và Power Query

Power Query có thể kết hợp nhiều nguồn dữ liệu. Privacy level và cơ chế Formula Firewall có thể ảnh hưởng việc kết hợp nguồn.

Kiểm tra:
- Privacy level được đặt theo chính sách.
- Query không phụ thuộc vào đường dẫn local chỉ tồn tại trên máy tác giả.
- Các bước biến đổi được hỗ trợ trong môi trường Service.
- Query folding còn hoạt động khi cần.
- Kiểu dữ liệu và tên cột không bị thay đổi ở nguồn.

Không hạ privacy level hoặc tắt kiểm soát bảo mật chỉ để làm refresh chạy qua. Hãy xác định nguồn và quy tắc kết hợp đúng trước.

## 4. Cấu hình Scheduled refresh trong Power BI Service

### 4.1. Mở đúng semantic model

Trong Power BI Service:

1. Mở workspace chứa báo cáo.
2. Xác định semantic model mà report đang sử dụng.
3. Mở menu Settings của semantic model.
4. Kiểm tra credentials và gateway trước.
5. Mở phần Refresh hoặc Schedule refresh tùy giao diện.

Tên và vị trí menu có thể thay đổi theo phiên bản Power BI Service. Hãy thao tác trên semantic model, không nhầm với file report hoặc một model trùng tên ở workspace khác.

### 4.2. Bật lịch refresh

Trong phần Schedule refresh:

1. Bật Keep your data up to date hoặc công tắc lập lịch tương ứng.
2. Chọn tần suất được cung cấp, thường là Daily hoặc Weekly.
3. Chọn múi giờ phù hợp với lịch vận hành.
4. Chọn các khung giờ refresh.
5. Cấu hình thông báo khi refresh thất bại.
6. Lưu hoặc Apply thay đổi.
7. Kiểm tra lịch đã hiển thị đúng sau khi lưu.

Các lựa chọn về tần suất và số lần chạy phụ thuộc loại license, capacity, tenant setting và trạng thái workspace. Kiểm tra giới hạn hiện hành của môi trường; không giả định mọi workspace có cùng số lượt refresh.

### 4.3. Chọn múi giờ

Múi giờ phải khớp với lịch vận hành của nhóm và thời điểm ETL hoàn tất.

Ví dụ:
- ETL chạy theo giờ Việt Nam.
- Nhóm BI cần dashboard trước 07:00 giờ Việt Nam.
- Lịch refresh phải được cấu hình theo múi giờ tương ứng trong Service.

Khi nhân sự làm việc ở nhiều quốc gia hoặc lịch ETL chạy theo UTC, ghi rõ múi giờ trong runbook. Đừng so sánh timestamp từ các hệ thống khác nhau khi chưa chuẩn hóa múi giờ.

### 4.4. Chọn thời điểm refresh

Không xếp lịch refresh đúng lúc ETL đang ghi dữ liệu.

Ví dụ:
- 05:00: warehouse bắt đầu tổng hợp.
- 05:30: batch xác nhận hoàn tất.
- 06:00: Power BI refresh.
- 06:30: kiểm tra số liệu.
- 07:00: dashboard sẵn sàng.

Nếu ETL có thời gian chạy biến động, hãy dùng orchestration hoặc cơ chế phụ thuộc để kích hoạt refresh sau khi batch hoàn tất thay vì chỉ dựa vào một giờ cố định.

### 4.5. Thông báo khi refresh thất bại

Bật tùy chọn gửi thông báo lỗi cho semantic model owner hoặc người chịu trách nhiệm theo cấu hình được cung cấp.

Đảm bảo:
- Owner là người đang làm việc và có thể xử lý.
- Có nhóm dự phòng hoặc mailbox vận hành nếu cần.
- Email cảnh báo có người nhận thực tế.
- Có quy trình escalations khi lỗi ảnh hưởng SLA.

Thông báo lỗi là tín hiệu cần điều tra, không phải bằng chứng nguyên nhân đã được xác định.

## 5. Chạy Refresh now và kiểm tra kết quả

### 5.1. Khi nào dùng Refresh now?

Refresh now phù hợp khi:
- Vừa sửa credentials hoặc gateway.
- Cần xác minh sau khi ETL hoàn tất.
- Cần cập nhật khẩn cấp theo yêu cầu nghiệp vụ.
- Muốn kiểm tra model sau thay đổi Power Query hoặc schema.

Không dùng Refresh now liên tục để thử vận may khi chưa sửa nguyên nhân lỗi. Các lần chạy lặp có thể làm tăng tải nguồn và capacity.

### 5.2. Cách chạy

Trong workspace:
1. Tìm đúng semantic model.
2. Mở menu Refresh.
3. Chọn Refresh now.
4. Theo dõi trạng thái trong Refresh history.
5. Chờ thao tác hoàn tất trước khi kết luận.

Tên thao tác có thể thay đổi theo giao diện. Nếu có nhiều model cùng tên, kiểm tra workspace và report lineage trước khi chạy.

### 5.3. Đối soát sau refresh

Không dừng ở trạng thái Succeeded. Kiểm tra:
- LastLoadTimestamp hoặc BatchID.
- Ngày giao dịch lớn nhất.
- Số dòng mới nạp.
- Tổng doanh thu hoặc số đơn.
- Một số khóa và dimension quan trọng.
- Một báo cáo hoặc visual đại diện.

Ví dụ, batch nguồn có BatchID **SALES_20261215_0530**. Sau refresh, model phải thể hiện cùng BatchID hoặc watermark tương ứng. Nếu refresh thành công nhưng model vẫn có BatchID hôm trước, cần điều tra nguồn, filter hoặc pipeline upstream.

## 6. Đọc Refresh history

### 6.1. Mở lịch sử refresh

Trong Power BI Service:

1. Mở workspace.
2. Tìm semantic model.
3. Mở menu Refresh hoặc Settings.
4. Chọn Refresh history.
5. Chọn lần chạy cần kiểm tra.
6. Mở Details hoặc thông tin lỗi nếu có.

Giao diện và nhãn có thể thay đổi theo phiên bản Service. Tìm khu vực hiển thị lịch sử chạy của semantic model.

### 6.2. Các thông tin cần đọc

| Thông tin | Ý nghĩa |
|---|---|
| Status | Succeeded, Failed hoặc trạng thái đang xử lý |
| Refresh type | Scheduled, On-demand hoặc loại chạy được ghi nhận |
| Start time | Thời điểm bắt đầu |
| End time | Thời điểm kết thúc nếu đã hoàn tất |
| Duration | Thời gian thực hiện |
| Details | Thông tin bổ sung hoặc thông báo lỗi |
| Error message | Mô tả nguyên nhân được hệ thống ghi nhận |

Một số loại model hoặc giao diện có thể hiển thị trường khác nhau. Ghi lại thông tin có sẵn cùng thời điểm kiểm tra.

### 6.3. Đọc chuỗi lịch sử thay vì một lần chạy

Một lần Failed chưa đủ để kết luận lỗi thường trực. Hãy xem:
- Lỗi xuất hiện lần đầu khi nào?
- Các lần trước có thành công không?
- Thời gian refresh tăng dần hay đột ngột?
- Lỗi chỉ xảy ra ở một nguồn hay toàn bộ model?
- Có thay đổi credentials, gateway, schema hoặc pipeline cùng thời điểm không?
- Có refresh khác chạy đồng thời không?

Ví dụ:
- Các lần trước mất 8 phút, lần gần nhất mất 55 phút rồi timeout: nghi vấn tải nguồn hoặc truy vấn thay đổi.
- Tất cả lần chạy sau khi đổi mật khẩu đều Failed: nghi vấn credentials.
- Gateway Offline đúng thời điểm lịch chạy: nghi vấn hạ tầng gateway.
- Refresh Succeeded nhưng watermark không đổi: nghi vấn ETL hoặc filter dữ liệu.

### 6.4. Ghi lại bằng chứng

Khi mở ticket hoặc chuyển cho DBA/IT, ghi:
- Workspace và semantic model.
- Thời điểm refresh cùng múi giờ.
- Refresh type và status.
- Duration.
- Toàn bộ error message hoặc mã lỗi.
- Gateway/connection liên quan.
- BatchID hoặc watermark nguồn.
- Thay đổi gần nhất trước khi lỗi.

Không chỉ gửi ảnh chụp dòng Failed mà thiếu tên model, thời gian và chi tiết lỗi.

## 7. Phân loại lỗi thường gặp

### 7.1. Credentials hoặc token hết hạn

Dấu hiệu:
- Authentication failed.
- Invalid credentials.
- OAuth token expired.
- Không truy cập được nguồn dù gateway Online.

Cách xử lý:
1. Xác định đúng data source trong semantic model.
2. Kiểm tra phương thức xác thực.
3. Cập nhật credentials hoặc đăng nhập lại theo chính sách.
4. Xác nhận tài khoản có quyền đọc nguồn.
5. Chạy Refresh now.
6. Đối soát dữ liệu sau khi thành công.

Không chia sẻ mật khẩu hoặc token trong ticket, chat hay log không được bảo vệ.

### 7.2. Gateway Offline hoặc không có mapping

Dấu hiệu:
- Gateway unreachable.
- No gateway available.
- Data source not configured.
- Không tìm thấy gateway phù hợp.

Cách xử lý:
1. Kiểm tra trạng thái gateway trong Manage connections and gateways.
2. Xác nhận máy chủ gateway đang chạy.
3. Kiểm tra network từ gateway đến nguồn.
4. Kiểm tra data source mapping.
5. Đối chiếu server/database hoặc path với thông tin trong model.
6. Kiểm tra quyền người dùng đối với gateway connection.
7. Chạy lại refresh sau khi khôi phục.

Nếu gateway cluster có nhiều node, kiểm tra node nào đang hoạt động và log gateway theo quy trình quản trị.

### 7.3. Network, firewall hoặc nguồn không khả dụng

Dấu hiệu:
- Timeout kết nối.
- Server not found.
- Connection refused.
- API hoặc file endpoint không phản hồi.

Cách xử lý:
- Kiểm tra nguồn có hoạt động không.
- Kiểm tra DNS, firewall, VPN, proxy và route.
- Thử kết nối từ máy gateway nếu là nguồn on-premises.
- Xác minh API endpoint, quyền truy cập và rate limit.
- Phối hợp DBA hoặc quản trị mạng nếu cần.

Không kết luận gateway hỏng chỉ từ một lỗi timeout; nguồn hoặc mạng có thể là nguyên nhân.

### 7.4. Schema thay đổi

Dấu hiệu:
- Column not found.
- Table not found.
- Data source schema mismatch.
- Power Query step tham chiếu tên cột cũ.

Cách xử lý:
1. So sánh schema hiện tại với schema lúc refresh thành công gần nhất.
2. Xác định cột/bảng bị đổi tên, xóa hoặc đổi kiểu.
3. Sửa query theo schema mới đã được phê duyệt.
4. Kiểm tra bước Changed Type, Renamed Columns, Removed Columns và Merge.
5. Refresh trong môi trường kiểm thử trước khi cập nhật production.
6. Đối soát số dòng và KPI.

Không tự thêm cột giả hoặc bỏ bước biến đổi chỉ để refresh chạy thành công nếu điều đó làm thay đổi định nghĩa chỉ số.

### 7.5. Lỗi dữ liệu hoặc Power Query

Dấu hiệu:
- DataFormat.Error.
- Cannot convert value.
- Expression.Error.
- Giá trị null hoặc chuỗi không hợp lệ.
- Lỗi tại bước Merge, Expand hoặc Changed Type.

Cách xử lý:
- Mở PBIX hoặc môi trường authoring để xác định query và Applied Step lỗi.
- Tìm dòng dữ liệu gây lỗi.
- Xác nhận kiểu dữ liệu ở nguồn.
- Quy định cách xử lý null, lỗi và giá trị ngoại lệ.
- Không dùng Replace Errors thành 0 một cách máy móc.
- Kiểm tra lại các KPI bị ảnh hưởng.

### 7.6. Timeout hoặc truy vấn quá chậm

Dấu hiệu:
- Refresh kéo dài bất thường.
- Query timeout.
- Nguồn bị quá tải.
- Một bảng cụ thể mất thời gian lâu hơn trước.

Cách xử lý:
- Xác định query/bảng chậm.
- Kiểm tra query folding và execution plan.
- Đẩy lọc sớm về nguồn khi phù hợp.
- Giảm cột và dòng không cần thiết.
- Tối ưu view, index hoặc partition cùng DBA.
- Đánh giá incremental refresh.
- Tránh nhiều model refresh cùng lúc gây tranh chấp tài nguyên.

### 7.7. Capacity hoặc giới hạn tài nguyên

Dấu hiệu:
- Resource governing.
- Memory/resource limit exceeded.
- Refresh bị throttling hoặc bị từ chối.
- Nhiều workload cùng chạy vào giờ cao điểm.

Cách xử lý:
1. Kiểm tra capacity health và thông tin quản trị.
2. Xem các refresh hoặc workload đồng thời.
3. Giảm tải hoặc giãn lịch.
4. Tối ưu model và query.
5. Đánh giá dung lượng, license và capacity phù hợp.
6. Phối hợp capacity admin nếu lỗi vượt quyền xử lý của BI owner.

Giới hạn refresh và tài nguyên phụ thuộc license, capacity, tenant setting và loại model. Không dùng một con số cố định làm quy tắc cho mọi workspace.

### 7.8. Refresh thành công nhưng report vẫn cũ

Đây là tình huống cần phân biệt với Failed.

Kiểm tra:
- Model có nạp BatchID mới không?
- ETL có hoàn tất trước refresh không?
- Report có kết nối đúng semantic model không?
- Có model trùng tên trong workspace khác không?
- Report có dùng composite model hoặc local model riêng không?
- Filter hoặc RLS có loại dữ liệu mới không?
- Visual đang ở trang hoặc filter context nào?
- Nguồn DirectQuery có trả dữ liệu mới không?

Refresh history Succeeded chỉ là một bằng chứng ở lớp model. Hãy kiểm tra cả watermark và report lineage.

## 8. Quy trình xử lý khi dữ liệu chậm cập nhật

### 8.1. Bước 1 — Xác nhận phạm vi

Ghi nhận:
- Report nào bị cũ?
- Một visual hay toàn bộ report?
- Một người dùng hay tất cả?
- Một workspace/model hay nhiều model?
- Dữ liệu chậm từ thời điểm nào?

Nếu chỉ một người dùng gặp vấn đề, kiểm tra filter, RLS và quyền trước khi kết luận refresh lỗi.

### 8.2. Bước 2 — Kiểm tra nguồn

Xác nhận:
- Batch ETL gần nhất hoàn tất chưa?
- Watermark đã tiến chưa?
- Bảng nguồn có dữ liệu mới chưa?
- Có thay đổi schema hoặc quyền truy cập không?

Nếu nguồn chưa có dữ liệu mới, không chạy refresh lặp lại. Xử lý pipeline nguồn trước.

### 8.3. Bước 3 — Kiểm tra Refresh history

Mở lần chạy gần nhất:
- Succeeded hay Failed?
- Có đúng khung giờ dự kiến không?
- Duration có bất thường không?
- Error details nói gì?
- Có nhiều lần chạy chồng nhau không?

### 8.4. Bước 4 — Kiểm tra connection

Kiểm:
- Credentials.
- Gateway status.
- Data source mapping.
- Network/firewall.
- Quyền đọc.
- Privacy level và query compatibility.

### 8.5. Bước 5 — Sửa nguyên nhân rồi chạy lại

Chỉ chạy Refresh now sau khi:
- Nguồn đã sẵn sàng.
- Credentials hoặc gateway đã sửa.
- Schema hoặc query đã được khôi phục.
- Capacity có đủ tài nguyên.
- Người chịu trách nhiệm đã xác nhận thời điểm chạy.

Không chạy đồng thời nhiều lần chỉ để thử lại.

### 8.6. Bước 6 — Đối soát và thông báo

Sau khi Succeeded:
- Kiểm tra LastLoadTimestamp/BatchID.
- So sánh số dòng hoặc tổng KPI với nguồn.
- Kiểm tra report dùng đúng model.
- Kiểm tra RLS với vai trò đại diện.
- Ghi thời điểm khôi phục và thông báo cho người dùng theo quy trình.

Không thông báo “đã cập nhật” chỉ dựa vào trạng thái Succeeded nếu chưa xác nhận dữ liệu mới.

## 9. Incremental refresh và lịch cập nhật dữ liệu lớn

### 9.1. Incremental refresh là gì?

Incremental refresh chia dữ liệu Import thành các partition theo thời gian. Sau lần nạp đầu, chính sách có thể chỉ refresh một cửa sổ dữ liệu gần đây và giữ lại các partition lịch sử trong khoảng lưu trữ đã cấu hình.

Ví dụ:
- Lưu dữ liệu 5 năm.
- Refresh 10 ngày gần nhất.
- Mỗi ngày chạy một lần sau khi ETL hoàn tất.

Các khoảng thời gian là ví dụ; chọn theo chính sách lưu trữ và độ trễ điều chỉnh dữ liệu của nguồn.

### 9.2. RangeStart và RangeEnd

Với Power BI incremental refresh, thường tạo hai Power Query DateTime parameters:
- RangeStart.
- RangeEnd.

Filter trên cột ngày dùng khoảng nửa mở:

~~~powerquery
[DateColumn] >= RangeStart and [DateColumn] < RangeEnd
~~~

Điều kiện này giúp các partition liền kề không bị chồng lấn ở biên.

Cần:
- Tên tham số đúng theo yêu cầu sản phẩm.
- Kiểu DateTime.
- Filter có thể query fold khi nguồn hỗ trợ.
- Cột ngày phù hợp với grain và chính sách refresh.
- Kiểm tra trong Power Query và sau khi publish.

### 9.3. Cửa sổ refresh phải bao phủ độ trễ dữ liệu

Nếu nguồn có thể cập nhật giao dịch trễ trong 7 ngày, refresh chỉ 1 ngày gần nhất có thể bỏ sót các điều chỉnh cũ.

Hãy chọn refresh window đủ rộng để bao phủ:
- Độ trễ ingestion.
- Giao dịch backdated.
- Điều chỉnh và hoàn/hủy.
- Quy trình chốt kỳ.
- Thời gian xử lý lỗi và chạy lại.

Nếu có thay đổi lịch sử ngoài cửa sổ refresh, cần quy trình xử lý partition hoặc refresh lịch sử phù hợp.

### 9.4. Incremental refresh không loại bỏ mọi rủi ro

Nó không tự bảo đảm:
- Query folding hoạt động.
- Dữ liệu lịch sử luôn chính xác.
- Các partition cũ được cập nhật khi nguồn sửa dữ liệu cũ.
- Refresh luôn nhanh hơn với mọi nguồn.
- Lịch refresh không bị giới hạn bởi capacity.

Hãy kiểm tra partition policy, query folding, refresh history và kết quả đối soát.

## 10. Phối hợp refresh với pipeline upstream

### 10.1. Chuỗi phụ thuộc

Nếu kiến trúc có Dataflow, Lakehouse, Warehouse hoặc ETL riêng, cần xác định thứ tự:

~~~text
Load source
    |
    v
Transform / Dataflow
    |
    v
Warehouse / Lakehouse ready
    |
    v
Power BI semantic model refresh
    |
    v
Data validation
    |
    v
Report available
~~~

Một lịch độc lập cho từng lớp có thể chạy sai thứ tự. Ví dụ model refresh lúc 06:00 trong khi Dataflow chỉ hoàn tất 06:20.

### 10.2. Dùng orchestration khi cần

Với pipeline có thời gian hoàn tất biến động:
- Dùng công cụ orchestration để chờ upstream success.
- Kích hoạt refresh semantic model sau khi dependency hoàn tất.
- Ghi BatchID hoặc watermark dùng chung.
- Theo dõi trạng thái từng bước.
- Có timeout và thông báo khi upstream không hoàn tất.

Power BI REST API hoặc công cụ orchestration có thể được dùng để kích hoạt refresh theo quyền và cấu hình của tổ chức. Cần kiểm soát danh tính dịch vụ và quyền gọi API.

### 10.3. Tránh refresh đồng loạt

Nếu nhiều semantic model cùng đọc một warehouse:
- Xếp lịch theo nhóm.
- Tránh giờ cao điểm giao dịch.
- Theo dõi query concurrency.
- Phân tán workload.
- Đo thời gian thực tế sau khi thay đổi lịch.

Giãn lịch có thể cải thiện độ ổn định mà không cần tăng capacity ngay lập tức.

## 11. Thông báo và giám sát vận hành

### 11.1. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| BI owner | Lịch refresh, kiểm tra history và đối soát KPI |
| Data engineer | ETL, batch, watermark và chất lượng nguồn |
| Gateway admin | Gateway service, cluster và kết nối mạng |
| DBA | Quyền đọc, schema, query performance |
| Capacity admin | Tài nguyên và throttling |
| Report owner | Xác nhận report dùng đúng semantic model và trải nghiệm người dùng |

Một lỗi có thể cần nhiều vai trò phối hợp. Ghi rõ người tiếp nhận đầu tiên và người có quyền khắc phục.

### 11.2. Theo dõi chỉ số vận hành

Nên theo dõi:
- Refresh success rate.
- Số lần Failed theo tuần.
- Duration p50/p95.
- Độ trễ từ source ready đến model refreshed.
- Thời điểm dữ liệu mới nhất.
- Số lần refresh trễ SLA.
- Số lần retry hoặc chạy thủ công.
- Số model phụ thuộc cùng gateway/warehouse.

Đừng chỉ đo tỷ lệ thành công. Một model refresh thành công nhưng chậm 4 giờ vẫn có thể vi phạm SLA.

### 11.3. Runbook tối thiểu

Mỗi semantic model quan trọng nên có:
- Tên workspace và model.
- Owner và người dự phòng.
- Nguồn dữ liệu và gateway/connection.
- Múi giờ và lịch refresh.
- SLA freshness.
- Batch/watermark kiểm tra.
- Các lỗi phổ biến và hướng xử lý.
- Người cần liên hệ khi lỗi vượt quyền.
- Quy trình đối soát và thông báo sau khôi phục.

### 11.4. Thông báo người dùng

Nếu báo cáo chậm:
- Nêu rõ kỳ dữ liệu mới nhất đang có.
- Cho biết thời điểm dự kiến cập nhật lại nếu đã xác nhận.
- Không đưa thông tin nội bộ nhạy cảm như token, server credential hoặc chi tiết bảo mật.
- Sau khi khôi phục, xác nhận dữ liệu đã đối soát.

## 12. Tình huống thực hành: dashboard doanh thu chưa có dữ liệu ngày mới

Một công ty có pipeline bán hàng và semantic model Sales Overview.

Thông tin:
- Batch ETL bắt đầu lúc 04:45.
- Batch hoàn tất lúc 06:20.
- Scheduled refresh được đặt lúc 06:00.
- Refresh history hiển thị Succeeded lúc 06:08.
- LastLoadTimestamp trong semantic model vẫn là 05:00 ngày trước.
- Report được mở lúc 06:40 và doanh thu ngày mới chưa xuất hiện.

Phân tích:

1. Refresh chạy trước khi ETL hoàn tất.
2. Semantic model đã đọc snapshot nguồn cũ và hoàn tất thành công.
3. Refresh history không thể chứng minh dữ liệu mới đã được nạp.
4. Cần đổi lịch sang sau 06:20 với khoảng đệm phù hợp hoặc kích hoạt refresh theo sự kiện batch success.
5. Sau khi chạy lại, kiểm tra LastLoadTimestamp và tổng doanh thu ngày mới.
6. Chỉ thông báo dashboard cập nhật sau khi đối soát.

Ví dụ lịch điều chỉnh:
- 06:20: ETL hoàn tất.
- 06:30: semantic model refresh bắt đầu.
- 07:00: đối soát.
- 07:15: dashboard sẵn sàng.

Nếu ETL có thể kéo dài hơn 06:30, nên dùng orchestration thay vì chỉ dịch lịch cố định.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Đặt refresh trước khi ETL hoàn tất | Refresh Succeeded nhưng dữ liệu cũ | Chờ batch success hoặc dùng orchestration |
| Chỉ xem trạng thái Succeeded | Không phát hiện watermark chưa đổi | Đối soát timestamp/BatchID và KPI |
| Quên cập nhật credentials | Refresh Failed do authentication | Cập nhật credentials và kiểm quyền nguồn |
| Gateway offline | Không kết nối được nguồn nội bộ | Khôi phục gateway service và network |
| Sai data source mapping | Model trỏ sai server/database/path | Đối chiếu connection với model |
| Đổi tên cột nguồn | Power Query step thất bại | Sửa schema/query có kiểm soát |
| API bị rate limit | Refresh chậm hoặc thất bại | Giãn lịch, xử lý retry theo chính sách nguồn |
| Nhiều model refresh đồng thời | Warehouse hoặc capacity quá tải | Phân tán lịch và tối ưu query |
| Dùng TODAY() làm watermark thay cho batch thực tế | Báo cáo tưởng đã mới dù nguồn chưa hoàn tất | Dùng timestamp/batch được quản trị |
| Incremental window quá ngắn | Bỏ sót giao dịch điều chỉnh trễ | Mở rộng refresh window theo độ trễ nguồn |
| Query folding bị mất | Refresh đọc dữ liệu quá lớn | Kiểm tra Applied Steps và query folding |
| Coi DirectQuery cần Import refresh | Lập lịch sai mục tiêu | Kiểm tra storage mode và nguồn |
| Coi DirectQuery luôn real-time | Bỏ qua ETL, cache và nguồn | Kiểm tra toàn bộ đường dữ liệu |
| Không có owner nhận cảnh báo | Lỗi kéo dài không ai xử lý | Gán owner và người dự phòng |
| Chạy Refresh now liên tục | Tăng tải và khó tìm nguyên nhân | Sửa nguyên nhân rồi chạy lại có kiểm soát |
| Không kiểm report lineage | Người dùng xem nhầm model | Xác minh report đang kết nối đúng semantic model |

## 14. Bài tập thực hành

Một công ty có dashboard doanh thu cập nhật mỗi ngày. Dữ liệu nguồn được ETL vào warehouse, sau đó semantic model Import refresh và report hiển thị KPI.

**Câu 1.** Phân biệt source ready, model refreshed và report reflects data. Nêu bằng chứng cần kiểm tra cho từng mốc.

**Câu 2.** Thiết kế SLA cho dashboard cần sẵn sàng trước 07:00. Xác định thời điểm ETL, refresh, đối soát và thông báo lỗi.

**Câu 3.** Mô tả các bước cấu hình Scheduled refresh trong Power BI Service.

**Câu 4.** Nêu các thông tin cần chuẩn bị về credentials, gateway và cloud connection.

**Câu 5.** Đọc một Refresh history có trạng thái Failed. Ghi lại những thông tin cần gửi cho DBA hoặc gateway admin.

**Câu 6.** Refresh Succeeded nhưng LastLoadTimestamp không đổi. Liệt kê các nguyên nhân cần kiểm tra.

**Câu 7.** Phân biệt refresh cho Import, DirectQuery, Live connection và Direct Lake.

**Câu 8.** Giải thích incremental refresh, RangeStart, RangeEnd và query folding.

**Câu 9.** Nguồn có thể điều chỉnh giao dịch trong 7 ngày gần nhất. Cần cân nhắc refresh window như thế nào?

**Câu 10.** Một gateway Online nhưng refresh vẫn lỗi. Nêu các bước kiểm tra tiếp theo.

**Câu 11.** Dashboard có nhiều semantic model dùng chung warehouse. Đề xuất cách xếp lịch để giảm tranh chấp tài nguyên.

**Câu 12.** Viết runbook tối thiểu cho semantic model doanh thu, gồm owner, lịch, SLA, watermark, lỗi và đối soát.

**Câu 13.** Trong tình huống mục 12, vì sao refresh lúc 06:00 thành công nhưng dữ liệu ngày mới chưa xuất hiện? Đề xuất cách khôi phục.

### Gợi ý tự đối chiếu

1. Source ready là batch nguồn hoàn tất; model refreshed là semantic model nạp thành công; report reflects data là report truy vấn đúng model và hiển thị số mới. Kiểm batch status, Refresh history và KPI/watermark.
2. Đặt ETL hoàn tất trước refresh, có khoảng đệm, thời gian đối soát và người nhận cảnh báo; ví dụ ETL 05:30, refresh 06:00, đối soát trước 06:30, report sẵn sàng 07:00.
3. Workspace → semantic model → Settings → credentials/gateway → Schedule refresh → bật lịch, chọn tần suất, múi giờ, giờ chạy và thông báo → lưu → kiểm tra lịch.
4. Nguồn, phương thức auth, tài khoản đọc, token, gateway host/status, mapping server/database/path, quyền connection, network và privacy level.
5. Workspace/model, refresh type, start/end, duration, error message, gateway, nguồn, thời điểm và thay đổi gần nhất.
6. ETL chưa hoàn tất, watermark cũ, sai model, query/filter loại dữ liệu, composite model, DirectQuery cache hoặc report lineage.
7. Import cần refresh dữ liệu model; DirectQuery truy vấn nguồn khi tương tác; Live connection phụ thuộc model đích; Direct Lake phụ thuộc OneLake/Fabric pipeline và framing.
8. Incremental refresh chia dữ liệu thành partition; RangeStart/RangeEnd giới hạn cửa sổ; query folding giúp đẩy filter về nguồn khi hỗ trợ.
9. Cửa sổ refresh phải bao phủ ít nhất độ trễ điều chỉnh theo chính sách; kiểm thử giao dịch backdated và cập nhật ngoài cửa sổ.
10. Kiểm mapping, credentials, quyền data source, server/database, network từ gateway, privacy và query.
11. Phân tán lịch, tránh giờ cao điểm, theo dõi concurrency và duration, nhóm model theo dependency.
12. Ghi model/workspace, owner/dự phòng, nguồn, gateway, lịch/múi giờ, SLA, BatchID, refresh history, lỗi và quy trình đối soát.
13. ETL xong lúc 06:20, sau refresh 06:00 nên model nạp snapshot cũ. Chuyển refresh sau batch success hoặc orchestration, sau đó kiểm watermark và KPI.

### Checklist nghiệm thu lịch refresh và quy trình xử lý lỗi

- [ ] Đã xác định storage mode của semantic model.
- [ ] Đã phân biệt source ready, model refreshed và report reflects data.
- [ ] Có SLA freshness với thời điểm cụ thể và múi giờ rõ.
- [ ] ETL/upstream hoàn tất trước khi model refresh.
- [ ] Credentials của mọi nguồn đã hợp lệ.
- [ ] Gateway Online và mapping đúng nếu nguồn cần gateway.
- [ ] Cloud connection được cấu hình đúng nếu dùng nguồn cloud.
- [ ] Privacy level và Power Query steps phù hợp môi trường Service.
- [ ] Scheduled refresh có tần suất, múi giờ và khung giờ đúng.
- [ ] Số lần refresh nằm trong giới hạn license/capacity hiện hành.
- [ ] Có owner và người dự phòng nhận cảnh báo.
- [ ] Refresh now đã được kiểm thử sau cấu hình.
- [ ] Refresh history được kiểm tra cả status, duration và error details.
- [ ] Có BatchID/LastLoadTimestamp để chứng minh dữ liệu mới.
- [ ] Có quy trình phân loại lỗi credentials, gateway, network, schema, query và capacity.
- [ ] Incremental refresh có RangeStart/RangeEnd, policy và query folding được kiểm tra.
- [ ] Lịch refresh không chạy trước upstream hoặc đồng loạt gây quá tải.
- [ ] Đã kiểm tra report lineage và semantic model đích.
- [ ] KPI được đối soát sau khi refresh thành công.
- [ ] Có runbook, ticket/escalation và quy trình thông báo người dùng.

**Ghi nhớ:** Lịch refresh chỉ hữu ích khi nguồn đã sẵn sàng, credentials và gateway hoạt động, semantic model được cập nhật đúng giờ và report đang dùng đúng model. Refresh history giúp xác định lần chạy nào thành công hoặc thất bại; watermark và đối soát KPI mới xác nhận dữ liệu thực sự đã mới. Sửa nguyên nhân trước khi chạy lại và ghi rõ owner, SLA, múi giờ cùng quy trình khôi phục.
