# Lựa chọn kết nối trực tiếp hoặc extract theo độ mới và tải tại nguồn

## Mục tiêu bài học

Khi xây dựng báo cáo bằng Tableau, người thiết kế thường phải chọn giữa kết nối trực tiếp đến nguồn dữ liệu (Live connection) và tạo bản trích xuất dữ liệu (Extract). Hai cách này ảnh hưởng trực tiếp đến độ mới của dữ liệu, thời gian phản hồi của workbook, tải truy vấn trên hệ thống nguồn và quy trình vận hành.

Live cho phép Tableau gửi truy vấn đến nguồn khi người dùng phân tích. Extract tạo một bản dữ liệu được tối ưu cho phân tích, thường lưu dưới định dạng Hyper, để workbook đọc từ bản trích xuất cho đến lần refresh tiếp theo. Extract có thể làm dashboard phản hồi nhanh và giảm truy vấn tương tác lên nguồn, nhưng dữ liệu chỉ mới bằng lần refresh thành công gần nhất và quá trình refresh vẫn tạo tải lên nguồn.

Bài học này hướng dẫn **lựa chọn kết nối trực tiếp hoặc extract theo độ mới và tải tại nguồn**. Trọng tâm là xác định yêu cầu freshness, đo tải và độ trễ, hiểu cơ chế refresh, bảo mật dữ liệu và kiểm thử hai phương án trên cùng một kịch bản.

Sau bài học, bạn có thể:

- Phân biệt Live connection và Extract trong Tableau.
- Mô tả luồng truy vấn và luồng refresh của từng phương án.
- Chuyển yêu cầu độ mới dữ liệu thành một SLA có thể kiểm tra.
- Đánh giá tải truy vấn và khả năng đáp ứng của nguồn.
- Hiểu vai trò của Hyper, full refresh và incremental refresh.
- Nhận diện rủi ro khi dữ liệu nguồn được sửa, xóa hoặc đến muộn.
- Chọn Live, Extract hoặc kết hợp theo từng use case.
- Cấu hình và kiểm thử connection trên Tableau Desktop, Server hoặc Cloud.
- Hiểu vai trò của Tableau Bridge khi Tableau Cloud cần truy cập nguồn riêng.
- Đo thời gian truy vấn, thời gian hiển thị và tải nguồn trước khi quyết định.
- Thiết kế lịch refresh, giám sát freshness và xử lý lỗi.
- Bảo vệ credentials và dữ liệu trong extract.

Bài thuộc chương **Tableau và mô hình dữ liệu** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Công ty có kho dữ liệu bán hàng trên SQL Server. Dashboard vận hành cần cập nhật gần thời gian thực; báo cáo quản trị cần phản hồi nhanh cho nhiều người dùng; báo cáo lịch sử chỉ cần cập nhật mỗi ngày. Các số liệu độ trễ và thời gian trong bài là giả định để minh họa cách ra quyết định.

## 1. Hai cách kết nối trong Tableau

### 1.1. Live connection

Với Live connection, Tableau duy trì kết nối logic đến nguồn dữ liệu. Khi người dùng mở view, thay đổi filter, chọn mark hoặc drill-down, Tableau tạo truy vấn phù hợp và gửi đến nguồn. Nguồn xử lý truy vấn rồi trả kết quả để Tableau dựng visual.

Đặc điểm:

- Dữ liệu được truy vấn từ nguồn thay vì sao chép toàn bộ vào extract.
- Thay đổi đã commit ở nguồn có thể được phản ánh trong truy vấn tiếp theo, tùy cache, replica và cấu hình nguồn.
- Hiệu năng phụ thuộc vào database, mạng, connector, cấu trúc truy vấn và tải đồng thời.
- Nhiều người dùng tương tác có thể tạo thêm workload lên hệ thống nguồn.
- Cần duy trì khả năng kết nối trong thời gian người dùng sử dụng workbook.

Live không đồng nghĩa với realtime tuyệt đối. Nếu nguồn cập nhật trễ, truy vấn đi qua replica, hoặc Tableau/nguồn sử dụng cache, người dùng có thể không nhìn thấy thay đổi ngay lập tức.

### 1.2. Extract

Extract là bản dữ liệu được Tableau tạo từ nguồn để phục vụ phân tích. Extract hiện đại thường dùng định dạng Hyper, được tối ưu cho truy vấn phân tích.

Đặc điểm:

- Workbook đọc dữ liệu từ extract đã tạo.
- Truy vấn tương tác thông thường không phải gửi lại cùng truy vấn đến database nguồn.
- Dashboard thường có độ phản hồi ổn định hơn khi nguồn chậm hoặc nhiều người dùng.
- Dữ liệu phản ánh trạng thái tại lần refresh extract thành công gần nhất.
- Cần thiết kế full refresh hoặc incremental refresh, lịch chạy và giám sát.
- Extract là một bản sao dữ liệu, do đó cần quản lý quyền truy cập, lưu trữ và chính sách dữ liệu.

Extract giảm tải truy vấn tương tác lên nguồn, nhưng refresh extract vẫn phải đọc dữ liệu nguồn. Một full refresh lớn có thể tạo tải cao trong khoảng thời gian ngắn.

### 1.3. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TD
    U[Người dùng Tableau] --> V[Workbook / View]
    V --> L{Chế độ kết nối}
    L -->|Live| Q[Truy vấn nguồn theo tương tác]
    Q --> DB[(Database nguồn)]
    DB --> R[Kết quả truy vấn]
    R --> V
    L -->|Extract| H[(Extract Hyper)]
    H --> V
    DB --> F[Quy trình refresh]
    F --> H
~~~

Ở nhánh Live, tương tác có thể tạo truy vấn mới hoặc được phục vụ một phần bởi cache. Ở nhánh Extract, người dùng truy vấn bản extract; nguồn được truy cập khi extract refresh chạy.

### 1.4. Live và Extract là lựa chọn ở lớp kết nối dữ liệu

Đây không phải lựa chọn về loại biểu đồ hoặc cách thiết kế dashboard. Cùng một workbook có thể dùng cùng cách trực quan hóa nhưng thời gian phản hồi và độ mới thay đổi tùy connection mode.

Một số workbook có thể kết hợp nhiều nguồn hoặc nhiều kiểu kết nối. Khi đó phải đánh giá từng nguồn, cách kết hợp và tác động đến truy vấn; không giả định toàn workbook chỉ có một đặc tính hiệu năng.

## 2. Chuyển yêu cầu độ mới thành SLA

### 2.1. Hỏi dữ liệu được phép cũ bao lâu

Trước khi chọn Live hay Extract, xác định người dùng cần dữ liệu mới đến mức nào:

- Gần thời gian thực: chấp nhận trễ vài phút hay phải phản ánh gần như ngay sau khi giao dịch ghi nhận?
- Theo giờ: dữ liệu cần cập nhật mỗi 15, 30 hay 60 phút?
- Theo ngày: có thể chờ ETL hoàn tất qua đêm không?
- Theo kỳ đóng sổ: chỉ cần dữ liệu sau khi kế toán xác nhận hoàn tất?

Không dùng cụm từ “cập nhật thường xuyên” mà không có con số và thời điểm kiểm tra.

### 2.2. Định nghĩa freshness

Có thể định nghĩa độ trễ dữ liệu:

**Freshness lag = thời điểm hiện tại - thời điểm dữ liệu mới nhất đã được xác nhận trong báo cáo.**

Cần phân biệt:

- Thời điểm giao dịch phát sinh ở hệ thống nguồn.
- Thời điểm giao dịch được ghi vào database hoặc replica.
- Thời điểm extract refresh bắt đầu.
- Thời điểm refresh hoàn tất và extract mới được công bố.
- Thời điểm người dùng truy cập và nhìn thấy dữ liệu.

Một refresh thành công không đảm bảo dữ liệu mới nếu pipeline upstream chưa nạp batch mới.

### 2.3. Ước lượng độ trễ của Extract

Giả sử:

- Dữ liệu vào kho chậm tối đa 3 phút sau giao dịch.
- Extract được lên lịch mỗi 30 phút.
- Mỗi lần refresh mất khoảng 4 phút.
- Refresh không bị lỗi và bắt đầu theo lịch.

Độ trễ tối đa đơn giản có thể ước lượng xấp xỉ:

**3 phút upstream + 30 phút chờ lịch + 4 phút refresh = 37 phút.**

Đây là ước lượng theo giả định, không phải SLA được đảm bảo. Nếu refresh bị xếp hàng, nguồn chậm hoặc thất bại, độ trễ thực tế sẽ dài hơn.

### 2.4. Độ mới của Live

Live thường loại bỏ độ trễ do lịch refresh extract, nhưng vẫn chịu ảnh hưởng bởi:

- Thời gian ETL hoặc replication ở nguồn.
- Transaction chưa commit.
- Cache ở Tableau hoặc database.
- Kết nối đến read replica.
- Thời gian truy vấn và truyền kết quả.
- Chính sách cache và refresh của nền tảng.

Nếu yêu cầu là dữ liệu mới trong vòng 5 phút, phải kiểm tra toàn bộ chuỗi từ giao dịch đến view, không chỉ chọn Live.

## 3. Đánh giá tải lên nguồn dữ liệu

### 3.1. Workload của Live

Mỗi thao tác người dùng có thể làm Tableau gửi truy vấn đến nguồn. Một dashboard nhiều worksheet, filter và action có thể tạo nhiều truy vấn trong một lần mở hoặc tương tác.

Tải nguồn phụ thuộc vào:

- Số người dùng đồng thời.
- Số worksheet được tải.
- Số truy vấn cho mỗi thao tác.
- Độ phức tạp join và calculation.
- Lượng dữ liệu được đọc.
- Tốc độ database và mạng.
- Cache và khả năng tái sử dụng kết quả.

Live có thể phù hợp nếu database được thiết kế cho workload phân tích và có đủ năng lực phục vụ truy vấn tương tác.

### 3.2. Workload của Extract

Extract chuyển phần lớn truy vấn phân tích sang Hyper, nhưng nguồn vẫn phải phục vụ các lần tạo hoặc refresh extract.

Các yếu tố tạo tải:

- Full refresh phải đọc lại phạm vi dữ liệu lớn.
- Incremental refresh phải truy xuất phần dữ liệu mới theo chiến lược đã chọn.
- Nhiều extract refresh có thể chạy đồng thời.
- Query refresh có thể cạnh tranh tài nguyên với ETL và hệ thống giao dịch.
- Extract lớn có thể tốn thời gian xử lý, lưu trữ và truyền lên Server/Cloud.

Extract giúp phân tách workload tương tác khỏi nguồn, nhưng không xóa workload nguồn. Nó chuyển workload sang thời điểm refresh.

### 3.3. Phân biệt tải liên tục và tải theo đợt

| Đặc điểm | Live | Extract |
|---|---|---|
| Tải nguồn khi người dùng tương tác | Có thể tăng theo số truy vấn | Thường thấp hơn sau khi extract đã sẵn sàng |
| Tải nguồn khi cập nhật dữ liệu | Theo truy vấn và thay đổi nguồn | Tăng trong các lần refresh |
| Tính chất tải | Phân tán theo tương tác | Theo lịch hoặc theo đợt |
| Rủi ro chính | Nhiều người dùng làm nguồn quá tải | Refresh nặng, chậm hoặc lỗi |
| Nơi phục vụ truy vấn phân tích | Nguồn dữ liệu | Extract Hyper |

### 3.4. Không chỉ nhìn CPU trung bình

Một database có CPU trung bình thấp vẫn có thể gặp đỉnh tải khi nhiều người mở dashboard cùng lúc. Theo dõi thêm:

- CPU, memory và I/O.
- Query latency và p95.
- Số truy vấn đồng thời.
- Locking hoặc blocking.
- Kết nối database.
- Thời gian refresh ETL.
- Thời điểm refresh extract trùng với workload khác.

Đánh giá tải ở giờ cao điểm và các khoảng có batch ETL.

## 4. Ma trận quyết định Live hay Extract

### 4.1. Khi nên ưu tiên Live

Live thường phù hợp khi:

- Người dùng cần dữ liệu mới ngay sau khi nguồn cập nhật.
- Database có năng lực phục vụ truy vấn tương tác.
- Số người dùng và số truy vấn đồng thời nằm trong khả năng nguồn.
- Nguồn hỗ trợ truy vấn hiệu quả và connector phù hợp.
- Chính sách bảo mật yêu cầu dữ liệu được quản lý tại nguồn.
- Có đội vận hành theo dõi database và kết nối.

Ví dụ: dashboard theo dõi trạng thái đơn hàng cần cập nhật liên tục và database vận hành có read replica chuyên phục vụ phân tích.

### 4.2. Khi nên ưu tiên Extract

Extract thường phù hợp khi:

- Dữ liệu chỉ cần cập nhật theo lịch.
- Nguồn không đủ năng lực phục vụ nhiều truy vấn tương tác.
- Workbook có nhiều phép phân tích lặp lại trên tập dữ liệu lớn.
- Cần trải nghiệm ổn định cho nhiều người dùng.
- Người dùng cần phân tích khi kết nối nguồn không ổn định, trong giới hạn khả năng của môi trường.
- Có thể kiểm soát thời gian refresh và độ trễ chấp nhận được.

Ví dụ: báo cáo doanh thu quản trị cập nhật mỗi giờ hoặc mỗi ngày, còn người dùng thường xuyên lọc và drill-down trên lịch sử nhiều năm.

### 4.3. Bảng lựa chọn theo tình huống

| Tình huống | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| Theo dõi giao dịch gần realtime, nguồn khỏe | Live | Cần dữ liệu mới và nguồn chịu được truy vấn |
| Dashboard quản trị cập nhật mỗi giờ | Extract | Có thể chấp nhận lịch refresh, giảm tải tương tác |
| Phân tích lịch sử nhiều năm, nhiều người dùng | Extract | Hyper phục vụ truy vấn phân tích lặp lại |
| Nguồn SQL đang quá tải giờ cao điểm | Extract hoặc tối ưu nguồn trước | Chuyển truy vấn tương tác khỏi database |
| Dữ liệu cần được xác nhận sau ETL ban đêm | Extract | Refresh sau khi batch hoàn tất |
| Dữ liệu thay đổi liên tục và không chấp nhận trễ lịch | Live | Tránh chờ chu kỳ extract |
| Nguồn riêng tư cho Tableau Cloud | Live hoặc Extract qua Bridge | Cần thành phần kết nối mạng riêng phù hợp |

Đây là lựa chọn ban đầu. Phải kiểm thử bằng workload và dữ liệu thật trước khi chốt.

## 5. Hiểu Extract và Hyper

### 5.1. Extract là snapshot phân tích

Extract chứa dữ liệu được lấy từ nguồn tại thời điểm tạo hoặc refresh. Nó có thể lưu toàn bộ dữ liệu cần phân tích hoặc một phạm vi được lọc/giới hạn theo thiết kế.

Khi người dùng mở workbook dùng extract, Tableau truy vấn bản dữ liệu này thay vì gửi truy vấn tương tác tương ứng về database nguồn.

### 5.2. Hyper

Hyper là công nghệ lưu trữ và truy vấn dữ liệu của Tableau được dùng cho extract. Extract Hyper được thiết kế để hỗ trợ truy vấn phân tích, tổng hợp và lọc.

Không nên hiểu Hyper là bản sao nguyên trạng của database nguồn. Extract có thể chỉ chứa một tập con cột, dòng hoặc phạm vi dữ liệu được chọn.

### 5.3. Kích thước extract

Kích thước extract phụ thuộc:

- Số dòng và số cột.
- Kiểu dữ liệu.
- Cardinality.
- Mức độ lặp lại và khả năng nén.
- Calculation hoặc dữ liệu được vật chất hóa.
- Phạm vi thời gian và filter dùng khi tạo extract.

Giảm cột và dòng không cần thiết có thể giảm dung lượng, thời gian refresh và chi phí lưu trữ. Tuy nhiên, không loại bỏ dữ liệu cần cho phân tích hoặc kiểm soát nghiệp vụ.

### 5.4. Extract không thay thế data warehouse

Extract phù hợp cho phân tích và phân phối dữ liệu đến Tableau. Nó không tự thay thế các quy trình quản trị dữ liệu, lịch sử nguồn, kiểm soát chất lượng hoặc mô hình kho dữ liệu doanh nghiệp.

Nên giữ logic dữ liệu dùng chung và các quy tắc nghiệp vụ quan trọng ở tầng dữ liệu được quản trị khi có thể, thay vì tạo nhiều extract có định nghĩa KPI khác nhau.

## 6. Full refresh và Incremental refresh

### 6.1. Full refresh

Full refresh xây dựng lại extract từ dữ liệu nguồn theo phạm vi đã cấu hình.

Phù hợp khi:

- Dữ liệu lịch sử có thể bị sửa hoặc xóa.
- Cần đồng bộ lại toàn bộ phạm vi.
- Quy tắc biến đổi hoặc cấu trúc dữ liệu thay đổi.
- Dung lượng và thời gian refresh cho phép.

Nhược điểm là có thể đọc lượng dữ liệu lớn, mất nhiều thời gian và tạo tải đáng kể lên nguồn.

### 6.2. Incremental refresh

Incremental refresh chỉ thêm dữ liệu mới dựa trên trường được chọn làm mốc tăng dần, ví dụ TransactionID tăng liên tục hoặc CreatedAt.

Phù hợp khi:

- Dữ liệu chủ yếu append-only.
- Trường incremental có thứ tự và quy tắc rõ.
- Dữ liệu mới có thể nhận diện chính xác.
- Không cần cập nhật lại thường xuyên các bản ghi cũ.

### 6.3. Rủi ro của incremental refresh

Incremental refresh đơn giản không tự bảo đảm đồng bộ mọi thay đổi lịch sử. Có thể bỏ sót:

- Bản ghi đến muộn có giá trị incremental thấp hơn mốc đã xử lý.
- Bản ghi cũ được sửa.
- Bản ghi bị xóa ở nguồn.
- Bản ghi mới có cùng timestamp với mốc cuối nếu chiến lược chọn mốc không đủ phân biệt.
- Dữ liệu được nạp lại với khóa trùng.

Nếu nguồn có cập nhật và xóa, cần full refresh định kỳ hoặc thiết kế quy trình thay thế partition/phạm vi dữ liệu được hỗ trợ. Đừng chọn incremental chỉ vì nó nhanh hơn.

### 6.4. Chọn trường incremental

Trường phù hợp nên:

- Có kiểu dữ liệu được hỗ trợ.
- Có giá trị ổn định.
- Phản ánh thứ tự dữ liệu mới.
- Ít bị sửa sau khi ghi.
- Không có quá nhiều giá trị trùng tại ranh giới.
- Được kiểm tra với dữ liệu đến muộn.

Nếu dùng timestamp có nhiều dòng trùng nhau, cần kiểm thử ranh giới để xác nhận các dòng cùng thời điểm không bị bỏ sót. Một khóa tăng dần duy nhất có thể phù hợp hơn nếu nguồn bảo đảm tính đơn điệu.

### 6.5. Ví dụ chiến lược refresh

| Đặc điểm nguồn | Chiến lược gợi ý |
|---|---|
| Chỉ thêm giao dịch mới, không sửa lịch sử | Incremental |
| Có điều chỉnh giao dịch trong 30 ngày gần nhất | Incremental kèm cửa sổ xử lý lại nếu nền tảng/quy trình hỗ trợ |
| Thường xuyên sửa hoặc xóa dữ liệu cũ | Full refresh hoặc quy trình đồng bộ thay đổi |
| Bảng nhỏ | Full refresh có thể đơn giản và đủ nhanh |
| Dữ liệu lịch sử rất lớn, append-only | Incremental sau khi kiểm thử ranh giới |

## 7. Tạo và kiểm tra Live connection trong Tableau Desktop

### 7.1. Kết nối nguồn

1. Mở Tableau Desktop.
2. Chọn connector tương ứng, ví dụ Microsoft SQL Server.
3. Nhập server, database và phương thức xác thực.
4. Kết nối và chọn bảng hoặc view cần dùng.
5. Kiểm tra kiểu dữ liệu và quan hệ/join.
6. Chọn Live trong tùy chọn connection nếu nguồn và connector hỗ trợ.
7. Tạo worksheet và dashboard thử nghiệm.

Tên tùy chọn có thể khác theo connector và phiên bản Tableau. Một số nguồn hoặc connector có giới hạn riêng về Live và Extract.

### 7.2. Kiểm tra truy vấn

Tạo một view đơn giản trước:

- Tổng doanh thu theo tháng.
- Số đơn theo khu vực.
- Filter theo ngày.
- Drill-down theo sản phẩm.

Kiểm tra thời gian phản hồi và tải trên database. Sau đó mới thử dashboard có nhiều worksheet và tương tác.

### 7.3. Xác nhận dữ liệu mới

Ghi một giao dịch thử đã được commit vào nguồn được phép kiểm thử. Mở lại hoặc refresh view theo cách phù hợp, xác nhận giao dịch xuất hiện. Kiểm tra cache và replica nếu dữ liệu chưa xuất hiện ngay.

Không tạo hoặc sửa giao dịch trên hệ thống production chỉ để kiểm thử khi chưa được phê duyệt.

## 8. Tạo Extract trong Tableau Desktop

### 8.1. Chuyển sang Extract

1. Mở trang Data Source.
2. Chọn Extract thay cho Live.
3. Xem lại các tùy chọn lọc dữ liệu nếu cần.
4. Chọn Create Extract hoặc thao tác tương ứng.
5. Chờ Tableau đọc dữ liệu và tạo extract.
6. Lưu workbook hoặc extract theo quy trình dự án.

Khi tạo extract, nguồn vẫn phải hoạt động và tài khoản kết nối phải có quyền đọc dữ liệu.

### 8.2. Lọc dữ liệu trước khi tạo extract

Có thể giảm extract bằng cách:

- Chỉ lấy cột cần dùng.
- Giới hạn phạm vi thời gian theo yêu cầu.
- Loại bỏ dòng không liên quan theo quy tắc nghiệp vụ.
- Dùng bảng/view đã tổng hợp nếu dashboard không cần grain chi tiết.

Không filter mất dữ liệu cần cho drill-down, đối soát hoặc phân quyền theo người dùng.

### 8.3. Kiểm tra kết quả extract

Sau khi tạo:

- Đối chiếu số dòng.
- Đối chiếu tổng doanh thu và số đơn.
- Kiểm tra min/max ngày.
- Kiểm tra giá trị null.
- Kiểm tra các nhóm sản phẩm/khu vực.
- Kiểm tra workbook có đang dùng đúng extract hay vẫn còn nguồn Live ở một nhánh khác.

### 8.4. Refresh thủ công

Trong Tableau Desktop, dùng lệnh refresh extract phù hợp để cập nhật lại dữ liệu. Sau khi refresh, kiểm tra lại số dòng và các chỉ tiêu kiểm soát.

Refresh trên Desktop là thao tác của người phát triển. Khi publish workbook hoặc data source lên Tableau Server/Cloud, cần cấu hình refresh task và credentials tương ứng nếu muốn tự động hóa.

## 9. Publish và refresh Extract trên Tableau Server hoặc Tableau Cloud

### 9.1. Publish workbook hoặc data source

Khi publish:

- Xác định extract được nhúng trong workbook hay publish thành data source riêng.
- Chọn project và quyền truy cập phù hợp.
- Xác định credentials được nhúng/lưu hay yêu cầu người dùng xác thực theo chính sách.
- Xác nhận dữ liệu trong extract có được phép lưu trên nền tảng Tableau hay không.
- Kiểm tra người dùng có quyền xem workbook và data source.

Một published data source có thể được nhiều workbook sử dụng, giúp thống nhất định nghĩa và giảm việc tạo nhiều bản extract riêng.

### 9.2. Lên lịch refresh

Với extract đã publish, cấu hình refresh task trên Tableau Server hoặc Tableau Cloud:

- Chọn full hay incremental nếu được hỗ trợ cho nguồn và extract.
- Chọn tần suất.
- Chọn thời gian sau khi ETL hoàn tất.
- Xác định owner và credentials.
- Kiểm tra lịch chạy không xung đột với batch nguồn.
- Cấu hình thông báo lỗi theo quy trình vận hành.

Khả năng refresh và lịch có thể khác nhau theo connector, phiên bản, quyền và nền tảng triển khai.

### 9.3. Refresh thành công và freshness là hai kiểm tra khác nhau

Refresh task báo Success chỉ chứng minh tác vụ hoàn tất theo nền tảng. Vẫn cần kiểm tra dữ liệu mới nhất có đúng batch hay không.

Nên có trường kiểm soát như:

- SourceBatchDate.
- MaxTransactionDate.
- LastSuccessfulLoadTime.
- ExtractRefreshTime.

Hiển thị thời điểm dữ liệu trong dashboard hoặc trang thông tin nếu người dùng cần biết dữ liệu mới đến đâu.

## 10. Tableau Server, Tableau Cloud và Tableau Bridge

### 10.1. Tableau Server trong mạng nội bộ

Nếu Tableau Server được triển khai trong mạng có thể truy cập trực tiếp database, Server có thể kết nối đến nguồn theo cấu hình mạng và credentials. Cần bảo đảm các node Tableau Server có đường truy cập và driver phù hợp.

### 10.2. Tableau Cloud và nguồn riêng tư

Tableau Cloud là dịch vụ cloud. Nếu nguồn nằm trong mạng riêng và không thể truy cập trực tiếp từ cloud, có thể cần Tableau Bridge để tạo kết nối giữa Tableau Cloud và nguồn dữ liệu riêng tư.

Bridge có thể hỗ trợ các kịch bản truy vấn Live hoặc refresh extract tùy connector, nguồn và cấu hình được hỗ trợ.

### 10.3. Vận hành Bridge

Khi dùng Bridge:

- Cài trên máy luôn hoạt động và có đường mạng đến nguồn.
- Dùng tài khoản và credentials được quản lý.
- Cấu hình pool/client theo kiến trúc Tableau Cloud.
- Theo dõi trạng thái client và job.
- Cập nhật phiên bản và driver.
- Kiểm tra khả năng truy cập nguồn từ đúng máy chạy Bridge.
- Không xem Bridge là thành phần tự thay thế database hoặc ETL.

Bridge là công nghệ của Tableau. Không nhầm với On-premises data gateway của Power BI.

## 11. Credentials, bảo mật và quyền dữ liệu

### 11.1. Live không tự động dùng danh tính từng người xem

Live connection không mặc nhiên có nghĩa mỗi truy vấn dùng tài khoản đăng nhập riêng của người xem. Cách xác thực phụ thuộc connector, Tableau Server/Cloud, cấu hình credentials, SSO và khả năng chuyển tiếp danh tính.

Nếu workbook dùng saved credentials chung, truy vấn nguồn có thể chạy bằng danh tính đã lưu. Nếu cần row-level security theo từng người, phải thiết kế và kiểm thử cơ chế bảo mật tương ứng.

### 11.2. Extract là bản sao dữ liệu

Extract có thể chứa dữ liệu được sao chép khỏi hệ thống nguồn và lưu trên máy phát triển hoặc Tableau Server/Cloud. Vì vậy:

- Chỉ đưa các cột và dòng được phép vào extract.
- Hạn chế tải dữ liệu nhạy cảm nếu không cần.
- Cấp quyền project, workbook và data source theo nhóm.
- Bảo vệ file extract trong quá trình lưu và truyền.
- Xem xét retention và xóa dữ liệu theo chính sách.
- Kiểm tra RLS/user filters sau khi publish.

Ẩn một trường trong worksheet không phải là cơ chế bảo mật. Người dùng có quyền truy cập underlying data hoặc download data có thể tiếp cận dữ liệu ngoài phần đang hiển thị nếu quyền không được thiết kế đúng.

### 11.3. Quản lý credentials

- Dùng tài khoản kỹ thuật có owner và quyền tối thiểu.
- Không ghi password, token hoặc secret vào workbook, tài liệu hoặc repository.
- Xác định người chịu trách nhiệm khi credentials hết hạn.
- Kiểm thử refresh sau khi xoay vòng secret.
- Thu hồi quyền khi người phụ trách thay đổi.
- Dùng SSO hoặc cơ chế xác thực hiện đại khi connector và môi trường hỗ trợ.

### 11.4. Kiểm thử bảo mật cho cả hai mode

Với Live:

- Kiểm tra identity thực tế dùng để truy cập nguồn.
- Kiểm tra quyền database và row-level security.
- Kiểm tra SSO/delegation nếu cần.

Với Extract:

- Kiểm tra quyền tải/download underlying data.
- Kiểm tra user filters hoặc cơ chế RLS.
- Kiểm tra quyền truy cập extract/published data source.
- Kiểm tra dữ liệu nhạy cảm không bị sao chép ngoài phạm vi.

## 12. Đo hiệu năng để so sánh Live và Extract

### 12.1. Dùng cùng workbook và kịch bản

Để so sánh công bằng:

1. Dùng cùng cấu trúc worksheet và dashboard.
2. Dùng cùng filter, khoảng thời gian và thao tác.
3. Dùng cùng tập dữ liệu logic.
4. Đo nhiều lần.
5. Ghi rõ trạng thái cache.
6. Theo dõi tải nguồn trong cùng khoảng đo.

Không so sánh một dashboard Live có 5 năm dữ liệu với một extract chỉ có 6 tháng dữ liệu.

### 12.2. Performance Recording trong Tableau

Trong Tableau Desktop, có thể bắt đầu Performance Recording từ menu Help, mục Settings and Performance. Thao tác thường gồm Start Performance Recording, thực hiện kịch bản, rồi Stop Performance Recording.

Workbook ghi nhận hiệu năng có thể cho thấy các sự kiện như:

- Query execution.
- Compiling query.
- Connecting to data.
- Layout computations.
- Rendering.
- Extract generation.

Tên sự kiện và cách trình bày phụ thuộc phiên bản và loại nguồn. Dùng kết quả để xác định thời gian nằm ở truy vấn hay phần dựng view.

### 12.3. Đo tải nguồn đồng thời

Performance Recording không thay thế giám sát database. Cần phối hợp DBA để ghi nhận:

- Query duration.
- CPU và I/O.
- Số truy vấn đồng thời.
- Blocking.
- Kết nối.
- Thời gian chạy ETL hoặc extract refresh.

Nếu Live nhanh ở một người nhưng chậm khi 50 người dùng đồng thời, phép đo đơn lẻ chưa phản ánh tải production.

### 12.4. Bảng đo mẫu

| Chỉ tiêu | Live | Extract |
|---|---:|---:|
| P95 thời gian mở dashboard | 7,8 giây | 1,6 giây |
| P95 thao tác filter | 3,2 giây | 0,8 giây |
| Tải truy vấn tương tác lên SQL | Cao | Thấp |
| Lịch refresh | Không có lịch extract | Mỗi 30 phút |
| Độ trễ dữ liệu mục tiêu | Dưới 5 phút | Khoảng 37 phút tối đa theo giả định |
| Tải nguồn lúc refresh | Không có extract refresh | Tăng theo batch refresh |

Các số liệu chỉ minh họa. Không dùng chúng làm benchmark hoặc cam kết hiệu năng.

## 13. Ví dụ quyết định cho ba dashboard

### 13.1. Dashboard vận hành

Yêu cầu: nhân viên cần theo dõi trạng thái đơn hàng trong vòng 5 phút sau khi giao dịch được ghi nhận. Database có read replica riêng, được tối ưu truy vấn và có capacity dự phòng.

Lựa chọn ban đầu: Live.

Điều kiện nghiệm thu:

- P95 thao tác nằm trong SLA.
- Nguồn chịu được số người dùng đồng thời.
- Cache không làm dữ liệu cũ hơn SLA.
- Quyền người dùng và SSO/RLS được kiểm tra.
- Có giám sát nguồn và đường kết nối.

Nếu nguồn không đáp ứng, cần tối ưu read replica hoặc thiết kế một tầng phục vụ truy vấn phù hợp; không thể chỉ bật Live là đạt realtime.

### 13.2. Dashboard quản trị

Yêu cầu: ban lãnh đạo xem doanh thu và lợi nhuận mỗi giờ. Dữ liệu upstream hoàn tất trong vài phút, dashboard có nhiều người dùng và nhiều phép phân tích.

Lựa chọn ban đầu: Extract refresh mỗi 30 phút hoặc theo SLA đã thống nhất.

Điều kiện nghiệm thu:

- Refresh hoàn tất trước giờ người dùng cần xem.
- Độ trễ thực tế nằm trong SLA.
- Refresh không cạnh tranh với batch ETL quan trọng.
- Dữ liệu được đối soát sau refresh.
- Người dùng biết thời điểm snapshot mới nhất.

### 13.3. Dashboard phân tích lịch sử

Yêu cầu: phân tích doanh số nhiều năm theo sản phẩm, khách hàng và khu vực; dữ liệu chỉ cần cập nhật mỗi ngày.

Lựa chọn ban đầu: Extract, có thể incremental nếu nguồn append-only và kiểm soát tốt dữ liệu đến muộn.

Điều kiện nghiệm thu:

- Extract chứa đủ lịch sử cần phân tích.
- Incremental không bỏ sót giao dịch đến muộn.
- Full refresh có kế hoạch định kỳ nếu lịch sử có điều chỉnh.
- Kích thước extract và thời gian refresh trong giới hạn vận hành.

## 14. Các lỗi thường gặp khi lựa chọn và vận hành

### 14.1. Chọn Live chỉ vì muốn dữ liệu mới

Live không khắc phục độ trễ ETL, replication hoặc cache. Xác định điểm dữ liệu mới nhất ở nguồn và kiểm tra toàn chuỗi.

### 14.2. Chọn Extract rồi không lập lịch refresh

Extract có thể tiếp tục hiển thị dữ liệu cũ nếu refresh không chạy hoặc credentials hết hạn. Cần owner, lịch, cảnh báo và kiểm tra freshness.

### 14.3. Cho rằng Extract không tạo tải lên nguồn

Full refresh có thể quét lượng dữ liệu lớn. Chọn khung giờ phù hợp, incremental khi đúng điều kiện và theo dõi database.

### 14.4. Dùng incremental cho nguồn thường xuyên sửa lịch sử

Incremental chỉ thêm dữ liệu mới theo mốc được chọn có thể bỏ qua bản ghi cũ được sửa hoặc xóa. Dùng full refresh hoặc chiến lược đồng bộ thay đổi phù hợp.

### 14.5. Chọn timestamp không ổn định làm incremental key

Timestamp có thể trùng hoặc bản ghi đến muộn. Kiểm tra các dòng ở ranh giới và chọn khóa phù hợp với thứ tự nạp.

### 14.6. Đo Live và Extract bằng hai bộ dữ liệu khác nhau

Kết quả hiệu năng và số liệu không thể so sánh. Dùng cùng phạm vi, cùng filter và cùng định nghĩa KPI.

### 14.7. Chỉ đo thời gian mở dashboard

Cần đo thêm filter, drill-down, tooltip và tải đồng thời. Một dashboard mở nhanh nhưng tương tác chậm vẫn có trải nghiệm kém.

### 14.8. Bỏ qua bảo mật extract

Extract là bản sao dữ liệu. Phải kiểm tra quyền truy cập, download underlying data, user filters và retention.

### 14.9. Nhầm Tableau Bridge với gateway của nền tảng khác

Bridge là thành phần của Tableau Cloud cho kết nối nguồn riêng tư theo kịch bản hỗ trợ. Cần cấu hình và giám sát theo kiến trúc Tableau.

### 14.10. Không hiển thị thời điểm dữ liệu

Người dùng không thể biết dữ liệu mới đến đâu nếu dashboard không có dấu thời gian refresh hoặc batch. Bổ sung thông tin freshness dễ hiểu.

## 15. Quy trình ra quyết định và nghiệm thu

1. **Xác định use case:** dashboard vận hành, quản trị hay phân tích lịch sử.
2. **Chốt freshness SLA:** dữ liệu được phép trễ bao lâu và đo từ thời điểm nào.
3. **Đánh giá nguồn:** query latency, concurrency, CPU, I/O, ETL và khả năng mở rộng.
4. **Ước lượng tải Live:** số người dùng, worksheet và truy vấn tương tác.
5. **Ước lượng tải Extract:** kích thước, full/incremental refresh và khung giờ.
6. **Đánh giá bảo mật:** credentials, SSO, RLS, download và lưu trữ bản sao.
7. **Tạo prototype:** cùng workbook và tập dữ liệu cho hai phương án nếu cần.
8. **Đo hiệu năng:** thời gian mở, filter, drill-down và tải nguồn.
9. **Kiểm tra độ mới:** đối chiếu timestamp/batch ở nguồn với dashboard.
10. **Kiểm tra tính đúng:** tổng dòng, doanh thu, số đơn và các KPI.
11. **Chốt phương án:** chọn mode đáp ứng đồng thời freshness, tải và bảo mật.
12. **Vận hành:** gán owner, lịch, cảnh báo, refresh và quy trình xử lý lỗi.

## 16. Bài tập thực hành

Dùng ba tình huống:

- A: dashboard đơn hàng cần dữ liệu mới trong 5 phút; nguồn có read replica riêng.
- B: dashboard quản trị cần cập nhật mỗi giờ; có 200 người dùng và nhiều phép phân tích.
- C: dashboard lịch sử nhiều năm; dữ liệu chủ yếu append-only, chỉ cần cập nhật mỗi ngày.

### Bài 1 — Chọn mode

Chọn Live hoặc Extract cho A, B và C. Giải thích theo freshness và tải nguồn.

### Bài 2 — Ước lượng freshness

Một extract refresh mỗi 30 phút, upstream trễ tối đa 3 phút, refresh mất 4 phút. Ước lượng độ trễ tối đa theo giả định lịch chạy bình thường. Nêu các yếu tố có thể làm trễ hơn.

### Bài 3 — Đánh giá tải nguồn

Nguồn SQL có CPU cao khi 80 người dùng mở dashboard Live. Đề xuất các bước điều tra và khi nào nên thử Extract.

### Bài 4 — Chọn incremental hay full refresh

Nguồn bán hàng chỉ thêm giao dịch mới nhưng đôi khi điều chỉnh giao dịch của 7 ngày trước. Đề xuất chiến lược refresh và giải thích rủi ro nếu chỉ dùng incremental append.

### Bài 5 — Kiểm thử công bằng

Thiết kế phép đo so sánh Live và Extract cho cùng một dashboard, gồm các thao tác, số lần đo, trạng thái cache và chỉ tiêu theo dõi nguồn.

### Bài 6 — Tableau Cloud và nguồn riêng tư

Tableau Cloud cần đọc SQL Server trong mạng riêng. Thành phần nào có thể tạo cầu nối? Nêu các điều kiện vận hành cần kiểm tra.

### Bài 7 — Bảo mật

Nêu rủi ro khi publish extract chứa thông tin khách hàng và các kiểm soát cần có. Giải thích vì sao ẩn field trên worksheet không phải bảo mật dữ liệu.

### Bài 8 — Quyết định cuối cùng

Đưa ra ma trận lựa chọn gồm freshness, query latency, tải nguồn, concurrency, refresh cost, security và ownership. Nêu điều kiện nghiệm thu cho phương án được chọn.

## 17. Gợi ý tự đối chiếu

### Bài 1

- A: ưu tiên Live nếu read replica thực sự đáp ứng SLA 5 phút và tải đồng thời. Cần kiểm tra cache và độ trễ upstream.
- B: ưu tiên Extract theo lịch nếu SLA mỗi giờ cho phép. Refresh cần hoàn tất trước thời điểm người dùng cần dữ liệu.
- C: ưu tiên Extract; incremental có thể phù hợp nếu append-only được xác nhận và có kiểm soát dữ liệu đến muộn.

### Bài 2

Ước lượng theo giả định:

3 phút upstream + 30 phút chờ lịch + 4 phút refresh = khoảng 37 phút. Có thể trễ hơn nếu job xếp hàng, database chậm, refresh lỗi, retry hoặc batch upstream chưa hoàn tất.

### Bài 3

Kiểm tra truy vấn thực tế, execution plan, index, số truy vấn đồng thời, blocking, CPU/I/O và số worksheet. Đo p95 khi tải cao. Thử Extract nếu dữ liệu có thể cũ theo SLA và refresh có thể chạy ngoài giờ cao điểm. Không chuyển mode trước khi đối soát dữ liệu và bảo mật.

### Bài 4

Incremental append đơn thuần có thể bỏ qua các giao dịch cũ được điều chỉnh. Có thể thiết kế cửa sổ xử lý lại 7 ngày nếu nền tảng/quy trình hỗ trợ, hoặc full refresh theo lịch định kỳ. Kiểm thử giao dịch đến muộn, cập nhật, xóa và ranh giới incremental.

### Bài 5

Dùng cùng workbook, dữ liệu, filter và thao tác. Đo mở dashboard, filter, drill-down và tooltip. Lặp lại nhiều lần, ghi cold/warm cache, median/p95. Đồng thời theo dõi query latency, CPU/I/O và concurrency của nguồn. Kiểm tra số liệu trước khi so sánh hiệu năng.

### Bài 6

Dùng Tableau Bridge khi Tableau Cloud cần truy cập nguồn riêng tư trong mạng nội bộ theo connector được hỗ trợ. Máy Bridge phải luôn hoạt động, có DNS/mạng/driver/credentials phù hợp, được giám sát và cập nhật.

### Bài 7

Extract có thể sao chép dữ liệu nhạy cảm ra khỏi nguồn. Cần giới hạn cột/dòng, quyền project/workbook/data source, quyền download, user filters/RLS, retention và credentials. Ẩn field chỉ thay đổi cách hiển thị; không bảo đảm người có quyền truy cập underlying data không lấy được dữ liệu đó.

### Bài 8

Chọn mode chỉ sau khi so sánh SLA độ mới, p95 query, tải database, số người dùng đồng thời, chi phí refresh, rủi ro dữ liệu sao chép và khả năng vận hành. Ghi owner, lịch, cảnh báo, thời điểm dữ liệu và quy trình xử lý lỗi. Nghiệm thu bằng cùng kịch bản và đối soát KPI.

## Ghi nhớ để áp dụng

Live truy vấn nguồn khi người dùng phân tích nên có thể phản ánh thay đổi mới nhanh hơn, nhưng workload tương tác được chuyển về database và phụ thuộc vào mạng, connector, cache cùng năng lực nguồn. Extract lưu bản dữ liệu Hyper để phục vụ phân tích nhanh và ổn định hơn, nhưng độ mới phụ thuộc lần refresh thành công và refresh vẫn tạo tải lên nguồn.

Quyết định không dựa trên cảm giác rằng một mode luôn nhanh hơn. Hãy xác định **freshness SLA, query latency, concurrency, tải nguồn, chi phí refresh và yêu cầu bảo mật**, sau đó đo hai phương án trên cùng dữ liệu và kịch bản. Nếu dùng incremental, xác nhận nguồn append-only hoặc có chiến lược xử lý cập nhật/xóa/đến muộn. Nếu dùng Tableau Cloud với nguồn riêng tư, kiểm tra Tableau Bridge và quy trình vận hành.

Trước khi phát hành, hãy xác nhận: **dữ liệu mới đến thời điểm nào? nguồn chịu được bao nhiêu truy vấn đồng thời? extract refresh có hoàn tất đúng SLA không? bản extract có chứa dữ liệu nhạy cảm không? số liệu Live và Extract có đối soát không? ai chịu trách nhiệm khi connection hoặc refresh thất bại?**
