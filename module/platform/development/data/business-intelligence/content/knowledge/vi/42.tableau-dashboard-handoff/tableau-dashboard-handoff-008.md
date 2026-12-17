# Tạo lịch cập nhật extract và đối chiếu dữ liệu sau khi xuất bản

Một nhóm BI vừa xuất bản dashboard Tableau lên Tableau Cloud hoặc Tableau Server. Workbook mở được và biểu đồ hiển thị đúng trên máy tác giả, nhưng người dùng cần dữ liệu mới mỗi sáng. Nếu extract không được làm mới sau khi hệ thống nguồn hoàn tất ETL, dashboard có thể tiếp tục hiển thị số liệu của ngày hôm trước. Ngược lại, nếu refresh chạy trước ETL, extract có thể được cập nhật thành công nhưng vẫn thiếu giao dịch mới. Vì vậy, bàn giao dashboard phải bao gồm lịch refresh, thông tin kết nối, người chịu trách nhiệm và quy trình đối chiếu sau mỗi lần cập nhật.

Trong chương **Bàn giao dashboard Tableau** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn thiết lập lịch cập nhật extract cho nội dung đã publish và xác nhận dữ liệu trong extract khớp với nguồn. Người học sẽ phân biệt live connection với extract, chọn full refresh hoặc incremental refresh, cấu hình lịch trên Tableau Cloud/Server, xử lý nguồn dữ liệu nội bộ qua Tableau Bridge, quản lý credentials và quyền, theo dõi lịch sử refresh, rồi đối chiếu số dòng, tổng tiền, khóa giao dịch và mốc dữ liệu mới nhất. Bài học cũng trình bày cách xử lý giao dịch đến trễ, điều chỉnh lịch sử và lỗi refresh trước khi bàn giao cho người dùng.

> **Nguyên tắc:** Refresh thành công chỉ xác nhận tác vụ đã hoàn tất. Chỉ đối soát dữ liệu theo cùng phạm vi, cùng mốc thời gian và cùng quy tắc nghiệp vụ mới xác nhận extract đã sẵn sàng cho báo cáo.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt live connection và extract trong Tableau.
2. Xác định asset cần lập lịch refresh sau khi publish.
3. Chọn full refresh hoặc incremental refresh theo đặc điểm dữ liệu.
4. Lập lịch refresh sau khi pipeline nguồn hoàn tất.
5. Cấu hình credentials và đường kết nối qua Tableau Server hoặc Tableau Bridge.
6. Kiểm tra quyền sở hữu, quyền refresh và quyền sử dụng Bridge.
7. Theo dõi trạng thái, lịch sử và thông báo lỗi refresh.
8. Đối chiếu số dòng, tổng doanh thu và dữ liệu theo kỳ giữa nguồn với extract.
9. Phát hiện giao dịch đến trễ, trùng khóa, thiếu dữ liệu và điều chỉnh lịch sử.
10. Chuẩn bị biên bản bàn giao và quy trình vận hành định kỳ.

## 2. Hiểu asset được publish và loại kết nối

Trước khi tạo lịch, cần xác định workbook đang dùng loại kết nối nào và extract nằm ở đâu.

### 2.1. Live connection và extract

| Tiêu chí | Live connection | Extract |
|---|---|---|
| Dữ liệu hiển thị | Truy vấn nguồn khi người dùng tương tác | Đọc dữ liệu đã lưu trong extract |
| Độ mới | Phụ thuộc nguồn và thời điểm truy vấn | Phụ thuộc lần refresh extract gần nhất |
| Lịch refresh extract | Không áp dụng cho kết nối live thuần | Cần cấu hình refresh task |
| Tải lên nguồn | Phát sinh truy vấn khi người dùng sử dụng | Tải chủ yếu trong lúc refresh và truy vấn extract |
| Khi nguồn không truy cập được | Có thể không hiển thị dữ liệu | Người dùng có thể tiếp tục xem extract hiện có, nhưng dữ liệu sẽ cũ |

Một workbook có thể chứa nhiều data source với kiểu kết nối khác nhau. Không giả định chỉ vì workbook có extract thì tất cả visual đều dùng extract đó. Kiểm tra từng data source và các kết nối trong workbook.

### 2.2. Published data source và embedded data source

- **Published data source:** data source được publish thành asset riêng, có thể dùng chung cho nhiều workbook và quản lý refresh tập trung.
- **Embedded data source:** data source nằm trong workbook. Refresh task thường gắn với workbook hoặc extract được publish cùng workbook tùy cách xuất bản.

Khi nhiều dashboard dùng chung dữ liệu, published data source giúp quản lý credentials, refresh và định nghĩa dữ liệu ở một nơi. Khi bàn giao, phải ghi rõ asset nào là chủ thể refresh để tránh lập lịch trùng cho cùng một nguồn.

### 2.3. Xác định đúng phạm vi refresh

Trước khi thao tác, ghi lại:

- Tên site và project.
- Tên workbook.
- Tên published data source nếu có.
- Bảng hoặc logical table có extract.
- Loại kết nối: live, extract hay kết hợp.
- Người sở hữu asset.
- Nguồn dữ liệu và môi trường.
- Bộ lọc extract/data source có giới hạn dữ liệu hay không.

## 3. Chuẩn bị trước khi publish

Lịch refresh chỉ hoạt động ổn định khi nguồn, credentials và phạm vi dữ liệu đã được kiểm tra.

### 3.1. Kiểm tra dữ liệu nguồn

- Pipeline ETL/ELT đã hoàn tất và dữ liệu đã commit.
- Bảng nguồn có khóa giao dịch ổn định.
- Cột ngày nghiệp vụ và cột thời điểm nạp được phân biệt.
- Kiểu dữ liệu ngày, số và tiền tệ đúng.
- Không có thay đổi schema ngoài dự kiến.
- Các bảng dimension và fact đã cập nhật cùng một mốc dữ liệu.
- Có cách xác định watermark hoặc thời điểm dữ liệu mới nhất.

### 3.2. Kiểm tra truy cập nguồn

Tài khoản dùng để refresh phải đọc được các bảng, view hoặc file cần thiết. Với nguồn cơ sở dữ liệu, kiểm tra:

1. Server/host và database chính xác.
2. Tài khoản kết nối còn hiệu lực.
3. Quyền SELECT trên đúng schema/table/view.
4. Quyền truy cập các view phụ thuộc và stored procedure nếu connector sử dụng.
5. Chính sách mạng, firewall và TLS.
6. Cấu hình OAuth/token nếu dùng xác thực liên kết.

Đăng nhập được bằng tài khoản cá nhân trên máy tác giả không chứng minh tài khoản hoặc dịch vụ chạy refresh trên Tableau Cloud/Server cũng có quyền tương tự.

### 3.3. Chuẩn bị lịch pipeline

Lịch refresh extract phải chạy sau khi nguồn đã sẵn sàng. Ví dụ:

| Công việc | Thời điểm minh họa |
|---|---|
| ETL nạp giao dịch | 01:00–02:00 |
| Kiểm tra chất lượng và commit dữ liệu | 02:00–02:15 |
| Tableau extract refresh | 02:30 |
| Đối soát sau refresh | 02:45 |
| Người dùng nhận báo cáo | Từ 03:00 |

Thời điểm trên chỉ là ví dụ. Nếu ETL có thời gian chạy biến động, dùng tín hiệu hoàn tất hoặc dependency của orchestrator nếu nền tảng hỗ trợ; tránh chỉ chọn một giờ cố định quá sát thời điểm ETL thường kết thúc.

## 4. Publish workbook và data source

### 4.1. Quy trình publish cơ bản

1. Kiểm tra workbook trên Tableau Desktop.
2. Xác nhận data source, extract/live mode và filter.
3. Chọn Server → Publish Workbook hoặc Publish Data Source theo asset cần triển khai.
4. Chọn đúng Tableau Cloud site hoặc Tableau Server.
5. Chọn project đích.
6. Đặt tên asset theo quy ước của tổ chức.
7. Xác định có nhúng credentials hay yêu cầu người dùng xác thực.
8. Kiểm tra quyền người dùng và nhóm.
9. Publish.
10. Mở asset trên trình duyệt và xác nhận workbook tải được.

### 4.2. Chọn nơi quản lý extract

Nếu publish một published data source:

- Các workbook có thể kết nối tới cùng data source.
- Lịch refresh được quản lý ở asset data source.
- Thay đổi dữ liệu được dùng chung cho các workbook kết nối tới asset đó sau khi refresh.

Nếu extract nằm trong workbook:

- Kiểm tra refresh task được tạo cho workbook/extract sau khi publish.
- Không lập thêm lịch cho một published data source khác nếu workbook không sử dụng asset đó.
- Khi thay workbook bằng phiên bản mới, xác nhận lịch và thông tin kết nối vẫn đúng.

### 4.3. Kiểm tra ngay sau publish

- Mở workbook bằng đúng URL/site.
- Kiểm tra tất cả sheet và dashboard.
- Thử filter, parameter, action và navigation.
- Kiểm tra data source không báo lỗi credentials.
- Xác nhận người dùng mục tiêu có quyền View.
- Ghi lại thời điểm publish và phiên bản workbook.

## 5. Cấu hình credentials và đường kết nối

Tableau Cloud/Server phải truy cập được nguồn dữ liệu khi refresh. Cách cấu hình phụ thuộc nguồn đặt trong mạng nội bộ hay có thể truy cập trực tiếp.

### 5.1. Credentials

Tùy connector và chính sách site, credentials có thể được nhúng khi publish, lưu trong phần kết nối của asset hoặc yêu cầu xác thực lại.

Kiểm tra:

- Tài khoản kết nối đúng môi trường production.
- Mật khẩu, token hoặc OAuth grant còn hiệu lực.
- Chủ sở hữu asset có quyền quản lý credentials.
- Credentials không phụ thuộc tài khoản cá nhân sắp bị khóa hoặc nghỉ việc.
- Có quy trình luân chuyển secret và cập nhật credentials.

Không ghi mật khẩu hoặc token vào biên bản bàn giao. Chỉ ghi loại xác thực, người/nhóm chịu trách nhiệm và nơi quản lý secret theo quy định nội bộ.

### 5.2. Tableau Server kết nối nguồn nội bộ

Với Tableau Server tự quản lý, máy chủ cần phân giải tên host, kết nối được tới database và có quyền truy cập mạng cần thiết. Quản trị viên cần xác nhận:

- Tableau Server node thực hiện refresh có đường mạng tới nguồn.
- Firewall cho phép cổng cần thiết.
- Driver/connector tương thích được cài đặt trên node phù hợp.
- Tài khoản dịch vụ có quyền cần thiết.
- Các node/backgrounder có cấu hình nhất quán nếu refresh có thể chạy trên nhiều node.

### 5.3. Tableau Cloud và Tableau Bridge

Nếu Tableau Cloud cần truy cập nguồn nằm trong mạng riêng mà Cloud không thể kết nối trực tiếp, có thể dùng Tableau Bridge theo kiến trúc được tổ chức hỗ trợ.

Quy trình kiểm tra:

1. Xác định nguồn dữ liệu có cần Bridge không.
2. Xác nhận Bridge client được cài trên máy/host được quản trị.
3. Bridge client đang online và đăng nhập đúng site.
4. Client có thể kết nối tới nguồn từ mạng nội bộ.
5. Data source được gán đúng Bridge client hoặc pool theo cấu hình.
6. Tài khoản có quyền sử dụng Bridge và refresh asset.
7. Kiểm tra trạng thái client và tác vụ refresh sau khi publish.

Bridge client không nên chạy trên máy cá nhân không được quản trị nếu refresh là quy trình sản xuất. Máy host cần hoạt động ổn định, không bị sleep/shutdown và có người chịu trách nhiệm cập nhật, giám sát.

### 5.4. Kiểm tra quyền vận hành

| Vai trò | Trách nhiệm |
|---|---|
| Site Administrator | Quản lý site, người dùng, quyền và cấu hình site theo phạm vi được giao |
| Project Leader/Project Owner | Quản lý nội dung và quyền trong project theo cấu hình |
| Workbook/Data Source Owner | Quản lý asset, credentials và refresh task theo quyền |
| Bridge Administrator | Quản lý Bridge client/pool và kết nối nguồn nội bộ |
| Data Owner/DBA | Cấp quyền nguồn và xác nhận dữ liệu chuẩn |
| BI Developer | Thiết lập refresh, kiểm tra dashboard và đối soát |
| Business Owner | Xác nhận KPI và kết quả nghiệp vụ sau publish |

Không cấp quyền quản trị site hoặc project rộng hơn nhu cầu. Người chỉ xem dashboard không cần quyền sửa workbook hoặc quản lý credentials.

## 6. Chọn full refresh hay incremental refresh

Chọn kiểu refresh theo cách dữ liệu thay đổi, không chỉ theo số dòng.

### 6.1. Full refresh

Full refresh đọc lại phạm vi dữ liệu được định nghĩa trong extract và xây dựng lại extract từ nguồn.

Phù hợp khi:

- Dữ liệu không quá lớn.
- Bảng có thể sửa hoặc xóa bản ghi lịch sử.
- Cần bảo đảm extract phản ánh đầy đủ trạng thái hiện tại của nguồn.
- Chạy theo ngày/tuần vẫn đáp ứng cửa sổ vận hành.

Ưu điểm là đơn giản hơn khi dữ liệu lịch sử có thể thay đổi. Nhược điểm là thời gian refresh và tải nguồn có thể tăng khi dữ liệu lớn.

### 6.2. Incremental refresh

Incremental refresh bổ sung phần dữ liệu mới theo trường được chọn để nhận diện bản ghi mới, tùy cấu hình và khả năng của phiên bản Tableau/connector.

Phù hợp khi:

- Dữ liệu tăng chủ yếu theo kiểu append-only.
- Có cột tăng dần hoặc mốc nạp mới đáng tin cậy.
- Khối lượng lịch sử lớn và full refresh quá tốn thời gian.
- Quy trình có thể chấp nhận kiểm tra và xử lý riêng các thay đổi lịch sử.

Ví dụ trường có thể dùng làm khóa tăng dần:

- IngestedAt: thời điểm dòng được nạp vào kho.
- SourceCreatedAt: thời điểm bản ghi được tạo ở hệ thống nguồn.
- SequenceID: mã tăng dần nếu nguồn bảo đảm tính đơn điệu.

Không chọn OrderDate làm khóa incremental một cách máy móc nếu giao dịch có thể được nhập trễ với ngày nghiệp vụ cũ hơn giá trị lớn nhất đã nạp.

### 6.3. Giới hạn với giao dịch đến trễ và điều chỉnh hồi tố

Giả sử extract đã nạp đến OrderDate = 31/03/2025. Ngày 02/04/2025, nguồn mới nhận một giao dịch có OrderDate = 30/03/2025.

Nếu incremental refresh chỉ lấy các OrderDate lớn hơn mốc lớn nhất đã nạp, giao dịch này có thể không được thêm vào extract vì ngày nghiệp vụ của nó nằm trong lịch sử.

Tương tự, nếu một đơn cũ được sửa doanh thu hoặc bị xóa ở nguồn, thao tác incremental append thông thường không tự cập nhật bản ghi đã tồn tại trong extract.

Giải pháp có thể gồm:

- Dùng IngestedAt tăng dần để nhận giao dịch đến trễ mới được nạp vào kho, nếu quy trình append-only và trường này đáng tin cậy.
- Lập lịch full refresh định kỳ để đồng bộ các sửa đổi/xóa lịch sử.
- Tạm thời chạy full refresh hoặc tái tạo extract khi có đợt điều chỉnh lớn.
- Thiết kế nguồn có change log/CDC và quy trình thay thế partition/kỳ bị ảnh hưởng nếu nền tảng hỗ trợ.
- Dùng bảng điều chỉnh riêng và kết hợp trong mô hình nếu phù hợp với kiến trúc dữ liệu.

Không giả định incremental refresh là cơ chế upsert mọi bản ghi cũ.

### 6.4. Ma trận lựa chọn

| Đặc điểm nguồn | Lựa chọn tham khảo |
|---|---|
| Bảng nhỏ, có sửa/xóa lịch sử | Full refresh |
| Fact lớn, append-only, khóa tăng dần đáng tin cậy | Incremental refresh |
| Có giao dịch đến trễ nhưng append-only | Cân nhắc IngestedAt và đối soát theo OrderDate |
| Có điều chỉnh hồi tố thường xuyên | Full refresh theo chu kỳ hoặc quy trình xử lý lịch sử riêng |
| Có cả dữ liệu mới và sửa đổi lịch sử | Incremental thường xuyên kết hợp full refresh/đối soát định kỳ |

## 7. Tạo lịch refresh trên Tableau Cloud hoặc Tableau Server

Tên mục và vị trí điều khiển có thể khác theo phiên bản, loại asset và quyền. Nguyên tắc chung là tạo refresh task cho đúng published data source hoặc workbook có extract.

### 7.1. Xác định asset và quyền

1. Đăng nhập site.
2. Mở project chứa published data source hoặc workbook.
3. Mở menu tác vụ của asset.
4. Tìm tùy chọn Refresh Extracts hoặc lịch refresh tương ứng.
5. Xác nhận tài khoản hiện tại có quyền tạo/sửa lịch.

Nếu không thấy tùy chọn, kiểm tra asset có thực sự dùng extract không, quyền của người dùng và cấu hình site/server.

### 7.2. Chọn tần suất

Các lựa chọn thường được tổ chức theo nhu cầu:

- Hàng ngày sau ETL.
- Nhiều lần trong ngày khi nghiệp vụ cần dữ liệu cập nhật thường xuyên.
- Hàng tuần cho dashboard quản trị không cần cập nhật mỗi ngày.
- Theo yêu cầu (on demand) khi người quản trị chủ động chạy.

Không chọn tần suất cao hơn nhu cầu nghiệp vụ hoặc năng lực nguồn. Refresh nhiều lần có thể cạnh tranh tài nguyên với ETL và các tác vụ khác.

### 7.3. Chọn giờ và múi giờ

Khi tạo lịch:

1. Chọn ngày chạy hoặc tần suất.
2. Chọn giờ sau khi pipeline nguồn hoàn tất.
3. Kiểm tra múi giờ của site/server và lịch hiển thị.
4. Xem xét giờ mùa hè nếu môi trường hoặc nguồn ở quốc gia có daylight saving.
5. Ghi giờ chạy theo múi giờ rõ ràng trong tài liệu bàn giao.

Ví dụ ghi “02:30 Asia/Ho_Chi_Minh” rõ hơn ghi “02:30” vì người quản trị có thể làm việc ở múi giờ khác.

### 7.4. Chọn full hoặc incremental

Nếu asset và connector hỗ trợ incremental refresh:

1. Chọn cột nhận diện dòng mới.
2. Xác nhận kiểu dữ liệu và tính tăng dần.
3. Chạy thử và đối chiếu số dòng mới được thêm.
4. Kiểm tra giao dịch đến trễ.
5. Lên lịch full refresh định kỳ nếu dữ liệu lịch sử có thể thay đổi.

Nếu không chắc incremental refresh có phù hợp, bắt đầu bằng full refresh trên dữ liệu thử hoặc khung thời gian ít tải để có baseline đúng.

### 7.5. Lưu lịch và chạy thử

- Lưu lịch refresh.
- Chạy Refresh Now nếu cần kiểm tra ngay.
- Theo dõi task đến trạng thái hoàn tất.
- Mở workbook sau refresh.
- Chạy đối soát theo phần 9 trước khi thông báo dashboard đã sẵn sàng.

## 8. Theo dõi lịch sử refresh và xử lý lỗi

### 8.1. Các thông tin cần kiểm tra

Trong phần lịch sử refresh hoặc task status của site/server, ghi nhận:

- Asset và tên task.
- Thời điểm bắt đầu/kết thúc.
- Trạng thái thành công/thất bại.
- Thời lượng chạy.
- Thông báo lỗi.
- Số dòng hoặc thông tin tiến trình nếu nền tảng hiển thị.
- Người sở hữu hoặc tài khoản thực thi.

Lưu lại ít nhất các lần chạy gần nhất đủ để nhận ra xu hướng thời gian và lỗi lặp lại.

### 8.2. Lỗi thường gặp

| Lỗi | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Authentication failed | Mật khẩu/token hết hạn hoặc credentials không được lưu đúng | Cập nhật credentials bằng tài khoản có quyền |
| Cannot connect to database | Host, port, DNS, firewall hoặc mạng | Kiểm tra kết nối từ máy thực hiện refresh |
| Bridge unavailable | Bridge client offline, sai site hoặc mất kết nối nguồn | Khởi động/khôi phục client và kiểm tra pool |
| Missing driver | Driver không có trên node chạy refresh | Cài driver tương thích theo quy trình quản trị |
| Schema changed | Cột bị đổi tên, xóa hoặc thay kiểu | Đồng bộ schema và cập nhật workbook/data source |
| Timeout | Truy vấn nặng, nguồn bận hoặc mạng chậm | Kiểm tra query, index, tải nguồn và thời gian chờ |
| Refresh queued lâu | Tài nguyên hoặc lịch chạy đồng thời quá nhiều | Giãn lịch và kiểm tra năng lực Backgrounder/Bridge |
| Refresh succeeded nhưng thiếu dữ liệu | Lịch chạy trước ETL, filter sai hoặc incremental bỏ sót lịch sử | Đối soát watermark và chạy lại đúng phạm vi |
| Extract tăng dữ liệu trùng | Incremental key không duy nhất hoặc pipeline nạp lặp | Kiểm tra khóa, logic nguồn và tái tạo extract nếu cần |

### 8.3. Quy trình xử lý refresh thất bại

1. Xác định asset và lần refresh thất bại.
2. Ghi lại thông báo lỗi đầy đủ và thời điểm.
3. Xác định lỗi ở credentials, mạng, Bridge, driver, schema hay truy vấn.
4. Chỉ sửa cấu hình liên quan sau khi xác định nguyên nhân.
5. Chạy lại refresh trong khung thời gian được phép.
6. Kiểm tra trạng thái thành công.
7. Đối soát dữ liệu trước khi thông báo người dùng.
8. Ghi nguyên nhân, cách khắc phục và người xử lý vào nhật ký vận hành.

Không thông báo “đã cập nhật” chỉ dựa trên email hoặc trạng thái success nếu chưa kiểm tra mốc dữ liệu và số liệu.

## 9. Đối chiếu dữ liệu nguồn với extract sau khi publish

Đối soát phải dùng cùng một snapshot dữ liệu. Nếu nguồn tiếp tục nhận giao dịch trong khi extract đang refresh, số dòng và tổng tiền có thể khác dù extract không lỗi.

### 9.1. Chốt phạm vi đối soát

Trước khi so sánh, xác nhận:

- Cùng database/schema và bảng hoặc view nguồn.
- Cùng khoảng thời gian nghiệp vụ.
- Cùng trạng thái giao dịch được tính.
- Cùng điều kiện loại trừ đơn hủy/hoàn tiền.
- Cùng múi giờ.
- Cùng data source filter và extract filter.
- Cùng mốc dữ liệu hoặc watermark ETL.

Ghi rõ thời điểm chốt dữ liệu của nguồn và thời điểm refresh hoàn tất của extract.

### 9.2. Đối chiếu số dòng và tổng doanh thu

Ví dụ kiểm tra bảng FactSales theo tháng. Nguồn và extract được chốt cùng snapshot, chỉ gồm đơn Completed và mỗi Order ID có đúng một dòng trong phạm vi KPI:

| Kỳ | Nguồn: số dòng | Extract: số dòng | Nguồn: doanh thu | Extract: doanh thu |
|---|---:|---:|---:|---:|
| 01/2025 | 120 | 120 | 15.000.000 | 15.000.000 |
| 02/2025 | 135 | 135 | 17.500.000 | 17.500.000 |
| 03/2025 | 140 | 139 | 18.200.000 | 18.150.000 |
| **Tổng** | **395** | **394** | **50.700.000** | **50.650.000** |

Kết quả cho thấy extract thiếu một dòng và thiếu 50.000 VND trong tháng 3. Không nên chỉ so sánh tổng toàn kỳ vì một tháng thừa và một tháng thiếu có thể bù trừ nhau; cần đối chiếu theo kỳ và chiều nghiệp vụ.

Giả sử FactSales có một dòng cho mỗi Order ID thuộc phạm vi KPI và chỉ các đơn Completed được tính. Có thể tạo baseline ở SQL Server:

~~~sql
SELECT
    DATEFROMPARTS(YEAR(OrderDate), MONTH(OrderDate), 1) AS OrderMonth,
    COUNT(*) AS RowCount,
    COUNT(DISTINCT OrderID) AS DistinctOrders,
    SUM(NetSales) AS NetSales,
    MIN(OrderDate) AS FirstOrderDate,
    MAX(OrderDate) AS LastOrderDate,
    MAX(IngestedAt) AS LastIngestedAt
FROM dbo.FactSales
WHERE OrderDate >= '2025-01-01'
  AND OrderDate < '2025-04-01'
  AND OrderStatus = 'Completed'
GROUP BY DATEFROMPARTS(YEAR(OrderDate), MONTH(OrderDate), 1)
ORDER BY OrderMonth;
~~~

Trong Tableau, dùng các phép tổng hợp tương ứng trên extract:

~~~tableau
COUNTD([Order ID])
~~~

~~~tableau
SUM([Net Sales])
~~~

~~~tableau
MIN([Order Date])
~~~

~~~tableau
MAX([Order Date])
~~~

Nếu bảng nguồn có nhiều dòng cho một Order ID, COUNT(*) và COUNTD(OrderID) sẽ khác nhau. Khi đó phải thống nhất đang đối chiếu số dòng fact hay số đơn duy nhất; không so COUNT(*) ở nguồn với COUNTD ở Tableau rồi coi hai số bắt buộc bằng nhau.

### 9.3. Truy tìm giao dịch chênh lệch

Kiểm tra khóa giao dịch:

| Order ID | Order Date | Ingested At | Net Sales | Trạng thái |
|---|---|---|---:|---|
| O-0395 | 30/03/2025 | 02/04/2025 | 50.000 | Có ở nguồn, thiếu trong extract |

Giao dịch được nạp vào nguồn ngày 02/04 nhưng ngày nghiệp vụ là 30/03. Nếu incremental refresh dùng Order Date và chỉ lấy giá trị lớn hơn ngày lớn nhất đã nạp, dòng này có thể bị bỏ sót.

### 9.4. Xử lý chênh lệch

Với ví dụ trên:

1. Xác nhận O-0395 tồn tại trong nguồn và thuộc phạm vi KPI.
2. Kiểm tra cột dùng làm incremental key.
3. Nếu phù hợp với mô hình append-only, cân nhắc dùng Ingested At để nhận dòng mới đến muộn.
4. Chạy full refresh hoặc tái tạo extract để nạp bù dòng đang thiếu.
5. Chạy lại đối soát theo tháng.

Sau khi khắc phục:

| Kỳ | Nguồn: số dòng | Extract: số dòng | Nguồn: doanh thu | Extract: doanh thu |
|---|---:|---:|---:|---:|
| 01/2025 | 120 | 120 | 15.000.000 | 15.000.000 |
| 02/2025 | 135 | 135 | 17.500.000 | 17.500.000 |
| 03/2025 | 140 | 140 | 18.200.000 | 18.200.000 |
| **Tổng** | **395** | **395** | **50.700.000** | **50.700.000** |

### 9.5. Các phép kiểm tra bổ sung

Ngoài số dòng và tổng doanh thu, nên kiểm tra:

- COUNTD(Order ID) để xác nhận số giao dịch duy nhất.
- Số khóa trùng trong extract.
- Số dòng có Order Date, Customer ID hoặc Net Sales bị NULL.
- MIN(Order Date) và MAX(Order Date).
- MAX(Ingested At) hoặc watermark ETL.
- Tổng doanh thu theo Branch, Channel và Product Category.
- Số đơn theo trạng thái Completed, Cancelled, Refunded.
- Một tập Order ID mẫu có cả giao dịch mới và giao dịch cũ.

Đối với tiền tệ, thống nhất đơn vị, precision và quy tắc làm tròn. So sánh số chưa làm tròn nếu có thể; nếu cần tolerance, ghi rõ ngưỡng và lý do.

### 9.6. Đối soát bằng worksheet kiểm tra

Có thể tạo một worksheet kiểm tra trong workbook:

1. Đặt Order Month lên Rows.
2. Đặt COUNTD(Order ID) vào Text.
3. Đặt SUM(Net Sales) vào Text hoặc Tooltip.
4. Thêm Branch và Channel để kiểm tra chi tiết khi cần.
5. Giữ worksheet kiểm tra trong project quản trị hoặc ẩn khỏi dashboard người dùng theo quy trình.
6. Đối chiếu với truy vấn nguồn chạy trên cùng snapshot.

Worksheet chỉ là một cách xem kết quả extract. Nếu cần kiểm tra chính xác từng khóa, dùng truy vấn nguồn hoặc công cụ quản trị dữ liệu để xuất danh sách khóa so sánh.

## 10. Kiểm tra dashboard sau refresh

Đối soát bảng nguồn chưa đủ; cần xác nhận các visual trình bày đúng dữ liệu sau khi refresh.

### 10.1. Kiểm tra KPI và filter

- Tổng doanh thu trên KPI khớp với tổng đã đối soát.
- Số đơn và số khách hàng duy nhất khớp.
- Bộ lọc ngày không vô tình loại kỳ mới nhất.
- Filter action, parameter và drill-down vẫn hoạt động.
- Tooltip và nhãn kỳ hiển thị đúng.
- Không xuất hiện lỗi truy vấn hoặc visual trống ngoài dự kiến.

### 10.2. Kiểm tra độ mới dữ liệu

Nên cung cấp hai chỉ báo thời điểm:

- Data as of: watermark từ pipeline nguồn.
- Extract refreshed at: thời điểm tác vụ refresh hoàn tất lấy từ lịch sử refresh hoặc metadata được ghi nhận.

Không dùng NOW() trong calculated field như bằng chứng extract vừa refresh. Với extract, NOW() có thể được đánh giá ở thời điểm truy vấn/render, không nhất thiết là thời điểm dữ liệu được nạp.

Hai mốc này có ý nghĩa khác nhau: nguồn có thể mới đến 02:00 nhưng extract refresh hoàn tất 02:20. Ghi cả hai giúp người dùng hiểu dữ liệu đang phản ánh đến thời điểm nào và khi nào bản sao được cập nhật.

### 10.3. Kiểm tra quyền xem

Đăng nhập bằng tài khoản hoặc role đại diện cho người dùng mục tiêu:

- Có mở được workbook không?
- Có truy cập được published data source không?
- Filter bảo mật/RLS có giới hạn đúng dữ liệu không?
- Người dùng có thấy sheet quản trị hoặc thông tin không thuộc phạm vi không?
- Export/download được cho phép đúng chính sách không?

Không chỉ kiểm tra bằng tài khoản Owner/Admin vì quyền rộng có thể che giấu lỗi phân quyền của người dùng cuối.

## 11. Bàn giao lịch refresh cho đội vận hành

Một lịch refresh có thể chạy nhiều tháng sau khi tác giả workbook rời dự án. Vì vậy, bàn giao phải nêu rõ người chịu trách nhiệm và cách khôi phục.

### 11.1. Thông tin cần ghi trong biên bản

| Trường | Nội dung cần bàn giao |
|---|---|
| Site/Project | Site và project chứa asset |
| Workbook | Tên, URL và phiên bản publish |
| Published data source | Tên asset và workbook sử dụng |
| Connection type | Live, extract hoặc composite |
| Refresh mode | Full hoặc incremental |
| Incremental key | Tên cột và quy tắc chọn |
| Schedule | Tần suất, giờ và múi giờ |
| Upstream dependency | Pipeline phải hoàn tất trước refresh |
| Credentials | Loại xác thực và người quản lý secret |
| Bridge | Client/pool, host và người chịu trách nhiệm nếu dùng |
| Owner | Người/nhóm sở hữu asset |
| Failure notification | Người nhận cảnh báo và kênh xử lý |
| Reconciliation | KPI, khóa và tolerance cần đối soát |
| Recovery | Cách chạy lại, full refresh hoặc nạp bù |

Không ghi mật khẩu, token hoặc secret trực tiếp vào tài liệu bàn giao.

### 11.2. Phân công trách nhiệm

- BI developer: duy trì workbook, data source, định nghĩa KPI và tài liệu.
- Tableau administrator: quản lý site, project, schedule, permissions và năng lực nền tảng.
- DBA/Data engineer: bảo đảm nguồn, ETL, credentials và chất lượng dữ liệu.
- Business owner: xác nhận KPI, phạm vi và sai lệch có thể chấp nhận.
- Support/Operations: theo dõi refresh, tiếp nhận cảnh báo và chạy quy trình khôi phục được phê duyệt.

### 11.3. Lịch kiểm tra định kỳ

| Tần suất | Công việc |
|---|---|
| Mỗi lần refresh | Kiểm tra trạng thái và watermark |
| Hàng ngày | Đối chiếu số dòng/tổng tiền kỳ mới nhất và theo dõi lỗi |
| Hàng tuần | Kiểm tra thời gian chạy, dung lượng và xu hướng chênh lệch |
| Hàng tháng | Kiểm tra giao dịch hồi tố, khóa trùng, schema và quyền |
| Khi đổi nguồn/schema | Chạy lại toàn bộ bộ kiểm tra và publish phiên bản đã xác minh |

## 12. Lỗi thường gặp khi lập lịch và đối soát

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lập lịch trước khi ETL hoàn tất | Extract thành công nhưng thiếu dữ liệu mới. | Đặt refresh sau ETL hoặc dùng dependency hoàn tất. |
| Chọn sai asset để refresh | Workbook vẫn dùng extract cũ hoặc task trùng. | Xác định workbook dùng published hay embedded data source. |
| Credentials phụ thuộc tài khoản cá nhân | Refresh ngừng khi mật khẩu/tài khoản thay đổi. | Dùng tài khoản dịch vụ theo chính sách và có owner dự phòng. |
| Bridge client offline | Tableau Cloud không truy cập được nguồn nội bộ. | Quản trị host/client/pool và cảnh báo trạng thái. |
| Chọn incremental key là ngày nghiệp vụ | Giao dịch nhập trễ có ngày cũ bị bỏ sót. | Cân nhắc IngestedAt hoặc full refresh/nạp bù. |
| Nghĩ incremental append cập nhật bản ghi cũ | Điều chỉnh doanh thu hoặc xóa lịch sử không phản ánh trong extract. | Full refresh hoặc quy trình xử lý thay đổi lịch sử. |
| Chỉ so tổng toàn kỳ | Thiếu ở một tháng có thể bị bù bởi thừa ở tháng khác. | Đối chiếu theo tháng và chiều nghiệp vụ. |
| Chỉ xem trạng thái Success | Extract có thể thiếu dòng nhưng tác vụ vẫn thành công. | Đối soát count, sum, key và watermark. |
| So sánh hai snapshot khác thời điểm | Chênh lệch giả do nguồn tiếp tục nhận dữ liệu. | Chốt cùng as-of timestamp hoặc watermark. |
| Không kiểm tra filter | Extract và nguồn có phạm vi khác nhau. | Ghi và áp dụng cùng điều kiện lọc. |
| Chỉ kiểm tra bằng Owner | Người dùng cuối có thể thiếu quyền hoặc thấy sai phạm vi. | Thử bằng role đại diện. |
| Dùng NOW() làm thời điểm extract | Hiển thị thời điểm render thay vì thời điểm nạp dữ liệu. | Dùng refresh history hoặc watermark riêng. |

## 13. Bài thực hành có đáp án

Một dashboard doanh thu được publish lên Tableau Cloud. Data source dùng extract từ SQL Server. Pipeline nạp dữ liệu hoàn tất khoảng 02:15 mỗi ngày; người dùng cần báo cáo mới trước 03:00. FactSales có một dòng cho mỗi Order ID và ví dụ chỉ tính đơn Completed.

Nhóm BI đã publish asset và có bảng đối soát cùng snapshot:

| Kỳ | Nguồn: số dòng | Extract: số dòng | Nguồn: doanh thu | Extract: doanh thu |
|---|---:|---:|---:|---:|
| 01/2025 | 120 | 120 | 15.000.000 | 15.000.000 |
| 02/2025 | 135 | 135 | 17.500.000 | 17.500.000 |
| 03/2025 | 140 | 139 | 18.200.000 | 18.150.000 |
| **Tổng** | **395** | **394** | **50.700.000** | **50.650.000** |

Nguồn có giao dịch O-0395:

| Order ID | Order Date | Ingested At | Net Sales |
|---|---|---|---:|
| O-0395 | 30/03/2025 | 02/04/2025 | 50.000 |

Extract incremental hiện dùng Order Date làm trường xác định dòng mới và đã nạp tới 31/03/2025.

### Yêu cầu

1. Nên đặt lịch refresh lúc nào để tránh chạy trước ETL?
2. Vì sao extract có thể thiếu O-0395 dù refresh task thành công?
3. Chênh lệch số dòng và doanh thu trong tháng 3 là bao nhiêu?
4. Nêu một cách khắc phục ngay và một cách cải thiện incremental key nếu nguồn phù hợp.
5. Sau khi khắc phục, tổng số dòng và doanh thu extract phải bằng bao nhiêu?
6. Kể ít nhất bốn phép kiểm tra khác ngoài tổng doanh thu toàn kỳ.
7. Nếu nguồn nằm trong mạng riêng và Tableau Cloud không thể truy cập trực tiếp, cần kiểm tra thành phần nào?
8. Vì sao không dùng NOW() trong workbook làm bằng chứng thời điểm extract được refresh?

### Đáp án tự đối chiếu

**1. Lịch refresh:** Pipeline hoàn tất khoảng 02:15, vì vậy có thể đặt lịch 02:30 hoặc muộn hơn sau khi đã có thời gian cho bước kiểm tra/commit. Nếu ETL biến động, nên dùng dependency hoặc tín hiệu hoàn tất khi có thể.

**2. Lý do thiếu O-0395:** Order Date là 30/03/2025, nhỏ hơn hoặc bằng mốc lớn nhất 31/03/2025 đã nạp. Incremental refresh chỉ tìm dòng mới theo giá trị tăng dần của Order Date nên không nhận giao dịch đến trễ này.

**3. Chênh lệch tháng 3:**

- Số dòng: 140 - 139 = **1 dòng thiếu**.
- Doanh thu: 18.200.000 - 18.150.000 = **50.000 VND thiếu**.

**4. Khắc phục:**

- Ngay lúc này: chạy full refresh hoặc tái tạo extract để nạp lại toàn bộ phạm vi.
- Về lâu dài: nếu nguồn append-only và Ingested At tăng dần đáng tin cậy, cân nhắc dùng Ingested At làm incremental key; vẫn cần quy trình xử lý bản ghi lịch sử bị sửa/xóa.

**5. Kết quả sau khắc phục:**

- Số dòng: **395**.
- Doanh thu: **50.700.000 VND**.

**6. Kiểm tra bổ sung:** COUNTD(Order ID), khóa trùng, NULL ở các cột quan trọng, MIN/MAX Order Date, MAX Ingested At, tổng theo Branch/Channel và một tập Order ID mẫu.

**7. Nguồn nội bộ:** Kiểm tra Tableau Bridge client/pool, trạng thái online, đăng nhập site, quyền dùng Bridge và khả năng kết nối tới SQL Server.

**8. NOW():** NOW() phản ánh thời điểm biểu thức được đánh giá/render, không chứng minh thời điểm extract được nạp. Dùng refresh history hoặc metadata/watermark được ghi nhận riêng.

## 14. Checklist bàn giao extract refresh

- [ ] Xác định đúng workbook và published data source cần refresh.
- [ ] Phân biệt live connection, extract và composite connection.
- [ ] Xác nhận extract filters/data source filters đúng phạm vi.
- [ ] Nguồn đã hoàn tất ETL trước thời điểm refresh.
- [ ] Credentials và quyền đọc nguồn còn hiệu lực.
- [ ] Driver, mạng và firewall sẵn sàng.
- [ ] Tableau Bridge client/pool hoạt động nếu nguồn nằm trong mạng riêng.
- [ ] Chọn full hoặc incremental theo cách dữ liệu thay đổi.
- [ ] Incremental key có tính tăng dần và phù hợp với giao dịch đến trễ.
- [ ] Có quy trình full refresh/nạp bù khi lịch sử bị sửa hoặc xóa.
- [ ] Lịch ghi rõ tần suất, giờ và múi giờ.
- [ ] Có người sở hữu asset và người nhận cảnh báo.
- [ ] Refresh task đã chạy thử và có lịch sử trạng thái.
- [ ] Đối soát trên cùng snapshot theo tháng và chiều nghiệp vụ.
- [ ] Kiểm tra row count, COUNTD key, tổng tiền, NULL, duplicate và watermark.
- [ ] Đã kiểm tra dashboard bằng tài khoản/role người dùng cuối.
- [ ] Có biên bản bàn giao, quy trình xử lý lỗi và lịch kiểm tra định kỳ.

**Kết luận:** Lịch extract refresh phải chạy sau khi nguồn hoàn tất nạp và kiểm tra dữ liệu. Chọn full refresh khi lịch sử có thể thay đổi; chỉ dùng incremental khi có khóa nhận diện dòng mới phù hợp và có phương án cho giao dịch đến trễ hoặc điều chỉnh hồi tố. Sau khi publish, hãy đối chiếu số dòng, tổng tiền, khóa giao dịch, phạm vi thời gian và watermark trên cùng snapshot. Dashboard chỉ nên được bàn giao khi cả refresh task, dữ liệu và quyền người dùng đều đã được xác nhận.
