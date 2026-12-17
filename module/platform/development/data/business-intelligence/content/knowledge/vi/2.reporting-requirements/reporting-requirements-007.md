# Viết đặc tả báo cáo cùng tiêu chí chấp nhận có thể kiểm tra

> **Chương:** Nhu cầu báo cáo  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh, từ thống nhất chỉ số và mô hình dữ liệu đến thiết kế, kiểm tra và cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

Một yêu cầu như “Làm dashboard doanh thu theo cửa hàng, cập nhật nhanh, nhìn dễ hiểu” chưa đủ để triển khai. Hai người có thể hiểu “doanh thu” theo hai công thức khác nhau; “theo ngày” có thể là ngày đặt hàng hoặc ngày giao thành công; “nhanh” có thể là tải trong 3 giây hoặc chỉ cần có số liệu trước cuộc họp sáng. **Đặc tả báo cáo** biến những mong đợi mơ hồ thành quy tắc thống nhất mà nghiệp vụ, BI, kỹ thuật và kiểm thử đều có thể đọc và xác minh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **nhu cầu kinh doanh**, **yêu cầu báo cáo**, **đặc tả triển khai** và **tiêu chí chấp nhận**.
2. Thu thập đủ thông tin về người dùng, quyết định, KPI, chiều phân tích, nguồn dữ liệu, quyền truy cập, tần suất cập nhật và điều kiện vận hành.
3. Viết đặc tả không mơ hồ: có tên trường, công thức, kỳ thời gian, bộ lọc, trường hợp ngoại lệ và trách nhiệm phê duyệt.
4. Chuyển mỗi yêu cầu quan trọng thành tiêu chí chấp nhận **có thể kiểm tra, có dữ liệu đầu vào và kết quả mong đợi**.
5. Đối soát số liệu, xác minh quyền truy cập và quản lý thay đổi trước khi nghiệm thu báo cáo.

## 2. Từ nhu cầu kinh doanh đến tiêu chí chấp nhận

Một chuỗi làm việc có thể truy vết:

~~~text
Quyết định cần hỗ trợ
       ↓
Câu hỏi kinh doanh và người sử dụng
       ↓
Yêu cầu chức năng + quy tắc dữ liệu + yêu cầu chất lượng
       ↓
Đặc tả báo cáo được các bên thống nhất
       ↓
Tiêu chí chấp nhận và bộ dữ liệu kiểm tra
       ↓
Thiết kế → Xây dựng → Đối soát → Nghiệm thu
~~~

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Nhu cầu kinh doanh** | Tại sao cần báo cáo? Quyết định nào được cải thiện? | Quản lý muốn phát hiện cửa hàng giảm doanh thu để điều chỉnh nhân sự và khuyến mại. |
| **Yêu cầu báo cáo** | Người dùng cần xem và thao tác gì? | Xem doanh thu thuần của từng cửa hàng theo tháng, lọc theo cửa hàng được cấp quyền. |
| **Đặc tả** | Hệ thống phải tính, hiển thị và vận hành cụ thể ra sao? | Doanh thu thuần = tổng tiền hàng của đơn hoàn tất trừ giảm giá và hoàn tiền; tháng tính theo thời gian hoàn tất ở múi giờ Việt Nam. |
| **Tiêu chí chấp nhận** | Bằng chứng nào chứng minh yêu cầu đã đạt? | Với bộ dữ liệu thử nghiệm đã chốt, tháng 11/2026 phải cho tổng doanh thu thuần 1.980.000 VND và đúng giá trị từng cửa hàng. |
| **Kịch bản kiểm thử** | Thực hiện thao tác và so sánh kết quả như thế nào? | Nạp sáu dòng mẫu, chọn tháng 11/2026, đọc ô tổng và bảng phân nhóm, so với đáp án độc lập. |

**Khác biệt quan trọng:** “Có biểu đồ cột” là mô tả một thành phần giao diện. “Khi chọn tháng 11 và cửa hàng A, biểu đồ chỉ hiển thị số liệu của A với tổng khớp bảng chi tiết” là một hành vi có thể nghiệm thu.

## 3. Khai thác yêu cầu trước khi viết tài liệu

Không nên bắt đầu bằng việc chọn loại biểu đồ. Hãy hỏi chủ sở hữu nhu cầu và người sử dụng:

| Nhóm câu hỏi | Điều cần chốt | Hậu quả nếu bỏ qua |
|---|---|---|
| **Mục đích** | Quyết định nào, ai ra quyết định, dùng báo cáo khi nào? | Nhiều biểu đồ nhưng không phục vụ hành động nào. |
| **Đối tượng** | Ai xem, ai chỉnh sửa, ai phê duyệt, ai có thể xuất dữ liệu? | Thiếu quyền hoặc cấp quyền vượt nhu cầu. |
| **Chỉ số** | Tên KPI, công thức, đơn vị, quy tắc làm tròn, điều kiện loại trừ? | Cùng “doanh thu” nhưng tổng khác nhau. |
| **Chiều phân tích** | Phân nhóm theo cửa hàng, khu vực, ngày, sản phẩm hay chiến dịch? | Dữ liệu không có mức chi tiết cần thiết. |
| **Thời gian** | Ngày phát sinh/hoàn tất/thanh toán? Múi giờ? Kỳ so sánh? | Lệch kết quả ở đầu/cuối kỳ. |
| **Nguồn và hạt dữ liệu** | Hệ thống nguồn, khóa duy nhất, mỗi dòng biểu diễn gì, cách nối dữ liệu? | Nhân đôi đơn hàng khi nối với dòng sản phẩm. |
| **Tương tác** | Bộ lọc mặc định, thứ tự sắp xếp, drill-down, tìm kiếm, xuất file? | Người dùng không thực hiện được cách phân tích đã mong đợi. |
| **Chất lượng** | Khi nào làm mới, dữ liệu trễ bao lâu được chấp nhận, kiểm tra sai lệch thế nào? | Dashboard có số liệu cũ mà người dùng không biết. |
| **Bảo mật** | Quyền theo vai trò/cửa hàng, thông tin cá nhân nào phải ẩn? | Người dùng xem hoặc tải dữ liệu ngoài phạm vi. |
| **Giới hạn và ưu tiên** | Phần nào nằm trong phiên bản đầu, phần nào chưa làm, khi nào nghiệm thu? | Phạm vi tăng không kiểm soát và khó xác nhận hoàn thành. |

**Đầu ra của buổi làm rõ** nên gồm các quyết định đã thống nhất, câu hỏi còn mở, người chịu trách nhiệm trả lời và hạn chốt. Ví dụ: “Cách xử lý hoàn tiền sau khi đã chốt tháng — chủ sở hữu KPI xác nhận trước khi phát triển”. Không tự suy đoán một quy tắc nghiệp vụ chỉ vì công cụ có thể tính được.

### 3.1. Phân loại yêu cầu để tránh thiếu sót

- **Yêu cầu chức năng (FR):** báo cáo hiển thị gì, lọc ra sao, người dùng có thể thao tác gì.
- **Quy tắc nghiệp vụ/dữ liệu (BR/DR):** định nghĩa KPI, trạng thái đơn được tính, hạt dữ liệu, quy tắc đối soát và xử lý dữ liệu lỗi.
- **Yêu cầu phi chức năng (NFR):** hiệu năng, quyền truy cập, độ mới dữ liệu, khả năng sử dụng, giám sát và hỗ trợ vận hành.
- **Điều kiện chấp nhận (AC):** kết quả kiểm tra được cho từng hành vi hoặc ràng buộc quan trọng; liên kết ngược tới FR, BR/DR hoặc NFR.

Mỗi yêu cầu nên có **mã định danh ổn định** (ví dụ FR-01, DR-02, AC-03), mức ưu tiên và người sở hữu. Mã này giúp theo dõi khi sửa yêu cầu mà không cần tìm lại theo câu chữ.

## 4. Cấu trúc một bản đặc tả báo cáo có thể bàn giao

Một tài liệu thực tế nên có ít nhất các phần sau:

| Phần | Nội dung tối thiểu |
|---|---|
| 1. Thông tin tài liệu | Mã báo cáo, tên, phiên bản, ngày cập nhật, trạng thái, người yêu cầu, người phụ trách BI và người phê duyệt nghiệp vụ. |
| 2. Bài toán và phạm vi | Quyết định được hỗ trợ, đối tượng sử dụng, tần suất sử dụng, nội dung bao gồm/không bao gồm. |
| 3. Định nghĩa chỉ số | Mã KPI, công thức, đơn vị, hạt, bộ lọc áp dụng, trường hợp ngoại lệ và chủ sở hữu công thức. |
| 4. Nguồn và chuyển đổi dữ liệu | Nguồn, bảng/trường, khóa, quan hệ, lịch sử, thời gian hiệu lực, xử lý null và quy tắc chất lượng. |
| 5. Giao diện và tương tác | Trang, bảng/biểu đồ, cột, bộ lọc, giá trị mặc định, sắp xếp, định dạng, trạng thái rỗng và thông báo lỗi. |
| 6. Quyền và vận hành | Nhóm người dùng, quyền xem/xuất/sửa, lịch cập nhật, cảnh báo chậm dữ liệu, hiệu năng và khả năng truy cập. |
| 7. Tiêu chí chấp nhận | Mã AC, điều kiện đầu vào, hành động, kết quả chính xác mong đợi, cách và nơi kiểm tra. |
| 8. Phê duyệt và thay đổi | Các quyết định mở, người duyệt, lịch sử phiên bản và cách xử lý yêu cầu thay đổi. |

**Giữ yêu cầu độc lập với sản phẩm khi có thể.** Ví dụ “Chỉ người quản lý cửa hàng được xem đơn của cửa hàng mình” là yêu cầu nghiệp vụ. Row-level security trong Power BI, quyền truy cập dữ liệu trong Looker, bộ lọc quyền trên server hoặc một giải pháp tương đương là lựa chọn triển khai để đạt yêu cầu đó. Công nghệ được chọn phải đáp ứng yêu cầu; không nên để khả năng mặc định của công cụ thay thế quyết định nghiệp vụ.

## 5. Ví dụ đặc tả hoàn chỉnh: Doanh thu thuần theo cửa hàng

Các dữ kiện dưới đây là **bài toán minh họa độc lập**, dùng để thực hành cách viết và kiểm tra đặc tả; không phải số liệu thật hay quy tắc ghi nhận doanh thu mặc định của mọi doanh nghiệp.

### 5.1. Thông tin và phạm vi

| Thuộc tính | Đặc tả mẫu |
|---|---|
| **Mã / tên** | RPT-SALES-01 / Doanh thu thuần theo cửa hàng |
| **Phiên bản** | 1.0 — bản dự thảo để nghiệp vụ xác nhận |
| **Mục đích** | Trưởng bộ phận kinh doanh nhận biết cửa hàng có doanh thu thấp trong tháng để rà soát hoạt động. |
| **Người dùng** | Quản lý cửa hàng và quản lý kinh doanh toàn khu vực. |
| **Chủ sở hữu KPI** | Bộ phận tài chính phối hợp với kinh doanh, phê duyệt công thức trước khi công bố chính thức. |
| **Đội thực hiện** | BI và kỹ thuật dữ liệu. |
| **Trong phạm vi** | Tổng doanh thu thuần, số đơn hợp lệ, bảng theo cửa hàng, bộ lọc tháng/cửa hàng, xuất CSV theo quyền. |
| **Ngoài phạm vi phiên bản 1** | Lợi nhuận, chi phí vận hành, phân tích sản phẩm, dự báo, chỉnh sửa đơn, phân tích tới danh tính khách hàng. |
| **Chu kỳ xem** | Hằng ngày để xem diễn biến tháng; đối chiếu các tháng đã kết thúc khi họp định kỳ. |

Việc nêu rõ **ngoài phạm vi** ngăn một bản “báo cáo doanh thu” bị hiểu thành yêu cầu xây luôn hệ thống dự báo hoặc báo cáo lợi nhuận.

### 5.2. Quy tắc dữ liệu và KPI

| Mã | Quy tắc cụ thể |
|---|---|
| **DR-01 — Nguồn** | Bảng logic `fact_order` từ hệ thống đơn hàng, một dòng cho một `order_id` duy nhất tại thời điểm làm mới; số tiền tính bằng VND. |
| **DR-02 — Trạng thái** | Chỉ tính các đơn có `status = COMPLETED`. Đơn `CANCELLED` không đóng góp doanh thu hoặc số đơn hợp lệ. |
| **DR-03 — Kỳ báo cáo** | Xác định theo `completed_at_utc` của đơn, chuyển sang `Asia/Ho_Chi_Minh`; lọc theo khoảng **[00:00 ngày đầu tháng, 00:00 ngày đầu tháng sau)**. |
| **DR-04 — Doanh thu thuần** | `net_revenue_vnd = SUM(gross_vnd - discount_vnd - refund_vnd)` trên các đơn hợp lệ. Cả ba thành phần là giá trị tiền **chưa gồm VAT**, theo quy ước phân tích của ví dụ. |
| **DR-05 — Số đơn hợp lệ** | `completed_orders = COUNT(DISTINCT order_id)` trên đơn hợp lệ. Khóa trùng trong nguồn phải bị phát hiện và xử lý trước phát hành; `DISTINCT` không thay thế kiểm tra chất lượng khóa. |
| **DR-06 — Hoàn tiền** | `refund_vnd` là tổng hoàn tiền liên quan tới đơn tại thời điểm snapshot. Nếu hoàn tiền được ghi nhận sau kỳ báo cáo, kỳ cũ có thể thay đổi khi làm mới; báo cáo phải thể hiện thời điểm snapshot để đối chiếu. |
| **DR-07 — Chất lượng** | `order_id`, `store_id`, `completed_at_utc`, `status` và các trường tiền cần hợp lệ với đơn được tính; dữ liệu thiếu, không hợp lệ hoặc khóa trùng phải được báo lỗi kiểm tra dữ liệu, không tự đổi null thành 0. |
| **DR-08 — Mức phân tích** | Số liệu tổng hợp theo **một cửa hàng trong một tháng**; mỗi đơn thuộc đúng một cửa hàng theo dữ liệu nguồn đã xác nhận. |
| **DR-09 — Đối soát** | Tổng doanh thu từ các dòng cửa hàng phải đúng bằng tổng KPI của cùng phạm vi lọc và snapshot; bản chính thức cần đối chiếu với tổng độc lập từ dữ liệu nguồn đã làm sạch. |

Ở DR-03, hai mốc thời gian phải được chuyển sang UTC trước khi so với trường UTC. Ví dụ **tháng 11/2026 theo giờ Việt Nam** tương ứng khoảng từ **2026-10-31 17:00:00 UTC** (bao gồm) đến **2026-11-30 17:00:00 UTC** (không bao gồm). Dùng hàm lấy “tháng UTC” sẽ cho kết quả sai với đơn nằm gần ranh giới.

Ở DR-06, nhóm nghiệp vụ phải chấp thuận chính sách điều chỉnh số liệu lịch sử. Nếu doanh nghiệp yêu cầu “khóa sổ không thay đổi”, đặc tả phải bổ sung phiên bản số liệu đã chốt hoặc quy tắc bút toán điều chỉnh. Đây là **quyết định còn phải chốt theo nghiệp vụ thực tế**, không thể suy ra từ công thức SUM.

### 5.3. Yêu cầu giao diện và tương tác

| Mã | Yêu cầu |
|---|---|
| **FR-01** | Có bộ chọn **một tháng dương lịch**; mặc định là tháng gần nhất đã kết thúc theo giờ Việt Nam. |
| **FR-02** | Hiển thị thẻ tổng **Doanh thu thuần (VND)** và **Số đơn hợp lệ** trong tháng được chọn. |
| **FR-03** | Có bảng `Mã cửa hàng | Số đơn hợp lệ | Tiền hàng | Giảm giá | Hoàn tiền | Doanh thu thuần`, thêm dòng tổng của các cửa hàng thuộc phạm vi lọc; mặc định sắp xếp các dòng cửa hàng theo doanh thu thuần giảm dần. |
| **FR-04** | Có bộ lọc cửa hàng, chỉ liệt kê cửa hàng người dùng được phép xem; thay đổi bộ lọc phải cập nhật đồng thời các thẻ KPI và bảng. |
| **FR-05** | Các giá trị VND trình bày với dấu phân tách hàng nghìn và không có chữ số thập phân; dấu âm được giữ nếu dữ liệu hợp lệ cho giá trị âm. |
| **FR-06** | Hiển thị `Dữ liệu cập nhật lúc ...` có ngày, giờ và múi giờ Việt Nam. Khi không có đơn hợp lệ, hiển thị số 0 và thông báo `Không có đơn hợp lệ trong kỳ`, không hiện lỗi kỹ thuật. |
| **FR-07** | Người được cấp quyền xuất chỉ có thể tải CSV chứa hàng tiêu đề và các dòng **theo cửa hàng** đang được phép xem trong đúng phạm vi lọc; không xuất riêng dòng tổng và không có dữ liệu định danh khách hàng. |

Có thể minh họa bố cục:

~~~text
DOANH THU THUẦN THEO CỬA HÀNG
Tháng: [11/2026 v]   Cửa hàng: [Tất cả được phép v]
Dữ liệu cập nhật lúc: [ngày giờ, Asia/Ho_Chi_Minh]

+------------------------+----------------------+
| Doanh thu thuần (VND)  | Số đơn hợp lệ        |
| 1.980.000              | 3                    |
+------------------------+----------------------+

Mã CH    Đơn    Tiền hàng   Giảm giá   Hoàn tiền   Thuần
CH-BAC     2     1.700.000   170.000          0   1.530.000
CH-NAM     1       500.000         0     50.000     450.000
TỔNG       3     2.200.000   170.000     50.000   1.980.000
~~~

Đây là phác thảo bố cục, **không phải** ảnh chụp của một công cụ cụ thể. Excel có thể dùng PivotTable/Power Query, Power BI hoặc Tableau có thể dùng thẻ KPI và bảng, Looker có thể dùng Explore/dashboard; cùng một đặc tả đầu vào vẫn dùng được khi đổi công cụ.

### 5.4. Quyền truy cập và yêu cầu vận hành

| Mã | Yêu cầu |
|---|---|
| **NFR-01 — Quyền** | Quản lý cửa hàng chỉ xem dữ liệu cửa hàng được gán; quản lý khu vực xem những cửa hàng trong phạm vi được gán. Quyền phải được thực thi tại tầng truy vấn/dữ liệu và trên chức năng xuất, không chỉ ẩn lựa chọn trong bộ lọc. |
| **NFR-02 — Làm mới** | Dữ liệu dự kiến làm mới lúc **07:00 hằng ngày theo giờ Việt Nam**. Hiển thị lần làm mới thành công cuối cùng; nếu quá **26 giờ** kể từ lần thành công đó, xuất hiện cảnh báo `Dữ liệu cập nhật chậm`. |
| **NFR-03 — Hiệu năng** | Trong môi trường kiểm thử có cấu hình tương đương môi trường triển khai, với dữ liệu thử 1 triệu đơn và 20 người dùng đồng thời, ít nhất **95% lượt tải trang** hoàn tất trong **5 giây**, tính từ lúc gửi yêu cầu đến khi thẻ KPI và bảng hiển thị xong. |
| **NFR-04 — Khả dụng** | Có thể dùng bàn phím để chọn tháng, chọn cửa hàng và xuất CSV; tiêu đề, đơn vị, trạng thái cảnh báo đọc được bằng văn bản. |
| **NFR-05 — Lỗi dữ liệu** | Nếu kiểm tra DR-07 không đạt, không âm thầm công bố kết quả như dữ liệu hợp lệ; ghi nhận sự cố và hiển thị trạng thái phù hợp theo quy trình phát hành. |

Các mục tiêu như 26 giờ hoặc 5 giây ở đây là **ngưỡng giả định của ví dụ**, phải được người sử dụng và đội vận hành xác nhận theo nhu cầu thực tế. Một yêu cầu “báo cáo phải nhanh” không có ngưỡng, dữ liệu tải thử và cách đo sẽ không kiểm thử khách quan được.

## 6. Bộ dữ liệu mẫu để viết đáp án kiểm tra

Để các bên có cùng kết quả mong đợi, dùng bộ dữ liệu **giả lập** sau. Mỗi dòng là một đơn duy nhất; tất cả tiền tệ là **VND**, chưa VAT. Các thời điểm trong bảng đã chuyển sang **Asia/Ho_Chi_Minh** từ trường UTC. Snapshot số liệu cố định tại **2026-12-02 07:00 (+07:00)**.

| order_id | completed_at (giờ VN) | store_id | status | gross_vnd | discount_vnd | refund_vnd |
|---|---|---|---|---:|---:|---:|
| O-101 | 2026-11-02 10:15 | CH-BAC | COMPLETED | 1.000.000 | 100.000 | 0 |
| O-102 | 2026-11-02 15:00 | CH-NAM | COMPLETED | 500.000 | 0 | 50.000 |
| O-103 | 2026-11-03 09:00 | CH-BAC | CANCELLED | 300.000 | 0 | 0 |
| O-104 | 2026-11-03 10:00 | CH-BAC | COMPLETED | 700.000 | 70.000 | 0 |
| O-105 | 2026-10-31 23:59 | CH-BAC | COMPLETED | 200.000 | 0 | 0 |
| O-106 | 2026-12-01 00:00 | CH-NAM | COMPLETED | 400.000 | 0 | 0 |

Chọn tháng **11/2026**, tất cả cửa hàng được cấp quyền:

- Đơn được tính: **O-101, O-102, O-104**. O-103 bị hủy; O-105 và O-106 nằm ngoài tháng 11 theo giờ Việt Nam.
- Tiền hàng hợp lệ: **1.000.000 + 500.000 + 700.000 = 2.200.000 VND**.
- Tổng giảm giá: **100.000 + 0 + 70.000 = 170.000 VND**.
- Tổng hoàn tiền: **0 + 50.000 + 0 = 50.000 VND**.
- **Doanh thu thuần: 2.200.000 − 170.000 − 50.000 = 1.980.000 VND**.
- **Số đơn hợp lệ: 3**; theo cửa hàng, **CH-BAC = 1.530.000 VND, 2 đơn** và **CH-NAM = 450.000 VND, 1 đơn**.

Những con số này được **tính độc lập từ bảng đầu vào** và lưu cùng kịch bản kiểm thử. Nếu kết quả mong đợi được lấy trực tiếp từ dashboard đang cần kiểm tra, phép đối chiếu sẽ mất ý nghĩa.

### 6.1. Truy vấn đối chiếu minh họa

Giả sử dữ liệu nguồn lưu thời gian UTC và đã có bước loại bỏ lỗi dữ liệu theo DR-07, truy vấn SQL dạng khái niệm như sau:

~~~sql
-- :start_utc và :end_utc được suy ra từ ranh giới tháng
-- theo Asia/Ho_Chi_Minh, ví dụ tháng 11/2026:
-- start = 2026-10-31 17:00:00 UTC
-- end   = 2026-11-30 17:00:00 UTC
SELECT
    store_id,
    COUNT(DISTINCT order_id) AS completed_orders,
    SUM(gross_vnd) AS gross_vnd,
    SUM(discount_vnd) AS discount_vnd,
    SUM(refund_vnd) AS refund_vnd,
    SUM(gross_vnd - discount_vnd - refund_vnd) AS net_revenue_vnd
FROM fact_order
WHERE status = 'COMPLETED'
  AND completed_at_utc >= :start_utc
  AND completed_at_utc < :end_utc
GROUP BY store_id;
~~~

Truy vấn chỉ minh họa **logic KPI**. Khi triển khai thật phải thêm điều kiện phân quyền theo người dùng, truy cập đúng snapshot và kiểm tra tính hợp lệ nguồn. Không coi truy vấn thiếu bộ lọc quyền như lệnh được phép chạy trực tiếp cho tất cả người dùng.

## 7. Viết tiêu chí chấp nhận có thể kiểm tra

Một tiêu chí tốt nêu rõ **điều kiện ban đầu**, **hành động** và **kết quả quan sát được**, thường theo mẫu:

> **Given** (Cho trước) dữ liệu, vai trò, trạng thái và thời gian cụ thể; **When** (Khi) người dùng thực hiện thao tác; **Then** (Thì) hệ thống trả về kết quả đo hoặc quan sát được.

Tiêu chí nên có năm thuộc tính:

1. **Rõ ràng:** từ ngữ không phụ thuộc diễn giải cá nhân; định nghĩa nguồn, đơn vị và kỳ thời gian.
2. **Có thể kiểm tra:** kết quả là số, chuỗi, trạng thái, phạm vi dữ liệu hoặc ngưỡng đo cụ thể.
3. **Có dữ liệu thử:** biết trạng thái ban đầu, tài khoản/quyền và đầu vào để lặp lại phép thử.
4. **Liên kết yêu cầu:** chỉ ra FR/DR/NFR tương ứng, tránh nghiệm thu một hành vi không ai yêu cầu.
5. **Độc lập ở mức hợp lý:** mỗi tiêu chí xác minh một mục tiêu rõ; lỗi có thể định vị được.

### 7.1. Danh sách AC cho báo cáo ví dụ

| AC | Liên kết | Điều kiện và thao tác kiểm thử | Kết quả mong đợi |
|---|---|---|---|
| **AC-01** | FR-01, DR-03 | Giả lập ngày hiện tại là 15/12/2026 theo giờ VN, mở báo cáo lần đầu. | Bộ lọc tháng mặc định là **11/2026**. |
| **AC-02** | DR-02, DR-03, DR-05 | Nạp sáu dòng mẫu, chọn 11/2026 với vai trò được xem cả hai cửa hàng. | Chỉ **O-101, O-102, O-104** đóng góp; số đơn bằng **3**; O-103/O-105/O-106 không được tính. |
| **AC-03** | DR-04, FR-02, FR-03, FR-05 | Dùng cùng dữ liệu, cùng bộ lọc và snapshot. | KPI doanh thu thuần hiển thị **1.980.000 VND**; dòng tổng của bảng có tiền hàng **2.200.000**, giảm giá **170.000**, hoàn tiền **50.000**. |
| **AC-04** | DR-08, DR-09, FR-03 | Xem bảng theo cửa hàng trong tháng 11/2026. | **CH-BAC: 2 đơn, 1.530.000 VND; CH-NAM: 1 đơn, 450.000 VND**; tổng hai dòng khớp KPI; thứ tự giảm dần là BAC trước NAM. |
| **AC-05** | FR-04, NFR-01 | Đăng nhập tài khoản thử `QL_BAC` chỉ có quyền CH-BAC; cố chọn/truy vấn CH-NAM qua bộ lọc hoặc URL. | Chỉ hiện số liệu CH-BAC; truy vấn ngoài quyền bị từ chối hoặc trả tập rỗng, không lộ dữ liệu CH-NAM. |
| **AC-06** | FR-07, NFR-01 | Với `QL_BAC`, xuất CSV khi đang xem tháng 11/2026. | CSV chỉ chứa dòng tổng hợp CH-BAC tương ứng bộ lọc; không chứa CH-NAM, email, số điện thoại hay thông tin khách hàng. |
| **AC-07** | FR-06, NFR-02 | Giả lập lần tải thành công cuối là 01/12/2026 07:00 +07:00; đồng hồ hệ thống là 03/12/2026 10:00 +07:00. | Hiển thị đúng thời điểm cập nhật cuối và cảnh báo **“Dữ liệu cập nhật chậm”**, vì đã quá 26 giờ. |
| **AC-08** | FR-06 | Chọn tháng không có đơn COMPLETED thuộc quyền xem. | KPI về **0**, bảng không có dòng và hiển thị **“Không có đơn hợp lệ trong kỳ”**; không nhầm với lỗi tải dữ liệu. |
| **AC-09** | DR-07, NFR-05 | Nạp dữ liệu có hai dòng trùng `order_id`, hoặc một đơn COMPLETED có `gross_vnd = NULL`. | Kiểm tra chất lượng **không đạt**; báo lỗi được ghi nhận và không công bố tổng như kết quả hợp lệ. |
| **AC-10** | NFR-03 | Chạy kiểm thử tải trang trong môi trường đã nêu, với **1 triệu đơn**, **20 người dùng đồng thời**, ghi thời gian từ yêu cầu tới khi thẻ KPI và bảng sẵn sàng. | **Ít nhất 95% lượt tải ≤ 5 giây**; kết quả phép đo và cấu hình kiểm thử được lưu lại. |
| **AC-11** | NFR-04 | Chỉ dùng bàn phím để chuyển bộ lọc, chọn tháng/cửa hàng và kích hoạt xuất CSV; kiểm tra nội dung mô tả của nhãn và cảnh báo. | Hoàn thành các thao tác và đọc được thông tin cần thiết mà không cần chuột hay dựa riêng vào màu sắc. |

Ở AC-10, xác định rõ **tập lượt đo**, cách khởi tạo tải, số lần chạy và cách tính tỷ lệ đạt trước khi kiểm thử thực tế. Ví dụ, chạy 100 lượt đã ghi nhận trong điều kiện đã thống nhất thì phải có **ít nhất 95 lượt hoàn thành trong 5 giây**. Nếu môi trường kiểm thử khác cấu hình triển khai, phải ghi sai khác và đánh giá lại mức độ đại diện.

### 7.2. Viết dưới dạng Given / When / Then

~~~gherkin
Feature: Báo cáo doanh thu thuần theo cửa hàng

Scenario: Quản lý toàn khu vực xem tổng tháng 11/2026
  Given dữ liệu đã nạp đúng sáu đơn trong bảng mẫu
    And snapshot là "2026-12-02 07:00 +07:00"
    And người dùng được phép xem CH-BAC và CH-NAM
  When người dùng chọn tháng "11/2026"
    And bộ lọc cửa hàng là "Tất cả được phép"
  Then số đơn hợp lệ phải bằng 3
    And doanh thu thuần phải bằng 1980000 VND
    And bảng phải có CH-BAC là 1530000 VND
    And bảng phải có CH-NAM là 450000 VND

Scenario: Quản lý một cửa hàng không xem được cửa hàng khác
  Given tài khoản QL_BAC chỉ được phép xem CH-BAC
    And dữ liệu và snapshot giống kịch bản trên
  When người dùng mở báo cáo tháng "11/2026"
  Then chỉ có CH-BAC trong phạm vi kết quả
    And doanh thu thuần phải bằng 1530000 VND
  When người dùng yêu cầu dữ liệu CH-NAM trực tiếp
  Then hệ thống không trả dữ liệu CH-NAM
~~~

Gherkin là cách viết dễ đọc chung giữa nghiệp vụ và kỹ thuật, **không bắt buộc** phải dùng công cụ tự động hóa. Các bước vẫn có thể được thực hiện thủ công nếu giữ nguyên đầu vào, kết quả mong đợi và bằng chứng.

### 7.3. Thế nào là tiêu chí chưa đạt chất lượng?

| Viết mơ hồ | Viết có thể kiểm tra |
|---|---|
| “Dữ liệu phải chính xác.” | “Tổng KPI bằng tổng doanh thu thuần của ba đơn hợp lệ trong bộ mẫu: 1.980.000 VND.” |
| “Dashboard tải nhanh.” | “Ít nhất 95% lượt tải hoàn tất ≤ 5 giây trong bài thử 1 triệu đơn và 20 người dùng đồng thời.” |
| “Báo cáo cập nhật thường xuyên.” | “Làm mới dự kiến 07:00 mỗi ngày theo giờ VN; cảnh báo nếu quá 26 giờ kể từ lần thành công cuối.” |
| “Người dùng chỉ xem đúng dữ liệu.” | “Tài khoản QL_BAC không thể truy xuất hoặc xuất dữ liệu CH-NAM, kể cả khi gọi trực tiếp truy vấn.” |
| “Dễ sử dụng.” | “Có thể dùng bàn phím chọn tháng, chọn cửa hàng và xuất CSV; cảnh báo có nội dung văn bản.” |
| “Có thể lọc theo tháng.” | “Chọn 11/2026 áp dụng cùng khoảng thời gian [01/11, 01/12) theo giờ VN cho thẻ KPI, bảng và CSV.” |

## 8. Đối soát kết quả: không chỉ nhìn giao diện

Một báo cáo chỉ được nghiệm thu khi **tính đúng, phạm vi đúng và hành vi đúng**.

**Bước 1 — Kiểm tra đầu vào.** Khẳng định số bản ghi, khóa duy nhất, định dạng và các lỗi chất lượng trước khi tổng hợp. Nếu dữ liệu nguồn có một đơn xuất hiện ba lần do nối bảng sản phẩm, tổng doanh thu có thể bị nhân ba trong khi biểu đồ vẫn trông hợp lý.

**Bước 2 — Tính đáp án độc lập.** Dùng dữ liệu mẫu nhỏ đã kiểm soát, tính bằng tay, SQL đối chiếu hoặc Excel độc lập. Không sao chép trực tiếp kết quả từ cùng mô hình công thức đang kiểm tra.

**Bước 3 — Kiểm tra phép lọc và tổng hợp.** Xác minh cả KPI tổng, các nhóm chi tiết, ranh giới thời gian, trạng thái bị loại trừ và quyền người dùng. Tổng sau lọc phải là tổng của các dòng thực sự thuộc phạm vi.

**Bước 4 — Kiểm tra cập nhật và ngoại lệ.** Khi lần tải mới thất bại, có thông báo; khi không có đơn hợp lệ, là trạng thái rỗng hợp lệ; khi dữ liệu lỗi, không được hiển thị như số liệu đã xác minh.

**Bước 5 — Lưu bằng chứng.** Với từng AC, lưu phiên bản dữ liệu, tài khoản/quyền thử, thời điểm, kết quả thực tế, kết quả mong đợi, trạng thái **PASS/FAIL/BLOCKED**, liên kết lỗi và người xác nhận.

Mẫu nhật ký nghiệm thu:

| AC | Dữ liệu / vai trò | Mong đợi | Thực tế | Kết quả | Bằng chứng |
|---|---|---|---|---|---|
| AC-03 | Snapshot 02/12/2026; quản lý khu vực | 1.980.000 VND | 1.980.000 VND | PASS | Kết quả truy vấn đối chiếu + ảnh KPI |
| AC-05 | QL_BAC | Không xem CH-NAM | Trả dữ liệu CH-NAM | FAIL | Nhật ký yêu cầu, ảnh kết quả và mã lỗi |
| AC-10 | 1 triệu đơn; 20 người dùng | ≥95% lượt ≤5 giây | Chưa chạy | BLOCKED | Chưa chuẩn bị đủ môi trường kiểm thử |

**Bảng chỉ là ví dụ cách ghi log.** Dòng AC-05 là lỗi mô phỏng, không phải nhận định rằng một hệ thống thật đang rò rỉ dữ liệu. Một báo cáo có lỗi quyền truy cập chưa đủ điều kiện nghiệm thu dù các số liệu tổng đều đúng.

## 9. Quản lý thay đổi và ký duyệt

Đặc tả phải có người ra quyết định. Phân định trách nhiệm tối thiểu:

- **Người sở hữu nghiệp vụ:** xác nhận mục đích, phạm vi và thứ tự ưu tiên.
- **Chủ sở hữu KPI:** phê duyệt công thức, kỳ thời gian, trường hợp ngoại lệ và mức chênh lệch đối soát được chấp nhận (nếu có).
- **BI/kỹ thuật dữ liệu:** đánh giá nguồn, hạt dữ liệu, khả năng triển khai và lịch cập nhật; triển khai theo tài liệu đã chốt.
- **Người phụ trách quyền truy cập:** xác nhận vai trò, phạm vi dữ liệu và xuất file.
- **Người kiểm thử / người dùng đại diện:** chạy kịch bản, ghi bằng chứng và xác nhận các tiêu chí quan trọng đạt.

Quy trình gợi ý:

1. Ghi đặc tả nháp, đánh số mã yêu cầu; ghi rõ giả định và vấn đề chưa có quyết định.
2. Cho nghiệp vụ, chủ sở hữu KPI, BI và quản trị quyền rà soát; giải quyết các điểm mâu thuẫn.
3. Chốt **phiên bản cơ sở** và AC; xây dựng trên phiên bản đó.
4. Kiểm tra có truy vết từ yêu cầu tới AC và bằng chứng; sửa lỗi, kiểm thử lại phần bị tác động.
5. Phê duyệt phát hành sau khi các AC bắt buộc đạt và không còn vấn đề nghiêm trọng chưa xử lý.
6. Khi thay đổi công thức hoặc nguồn, tăng phiên bản; ghi lý do, tác động, người phê duyệt và những kịch bản phải chạy lại.

Ví dụ, nếu tài chính đổi định nghĩa doanh thu thuần từ **theo ngày hoàn tất đơn** sang **theo ngày ghi nhận kế toán**, đây là thay đổi nghiệp vụ quan trọng. Cần cập nhật DR-03/DR-04, dữ liệu mẫu, đáp án AC-02/AC-03, cách hiển thị thời gian và tài liệu phát hành; không chỉ sửa một measure trong Power BI.

## 10. Các lỗi thường gặp khi viết đặc tả

| Lỗi | Cách khắc phục |
|---|---|
| Chỉ có ảnh giao diện, không có định nghĩa KPI | Bổ sung công thức, đơn vị, nguồn, trạng thái và kỳ thời gian. |
| Ghi “tháng này” nhưng không định nghĩa múi giờ, ngày áp dụng | Dùng ranh giới thời gian bao gồm/không bao gồm và quy tắc mặc định rõ ràng. |
| Lẫn hạt đơn hàng với hạt dòng sản phẩm | Nêu rõ khóa, quan hệ và mức hạt trước khi nối hoặc tổng hợp. |
| Không nói cách xử lý null, bản ghi trùng, hoàn tiền muộn | Chốt quy tắc chất lượng, lịch sử dữ liệu và ảnh hưởng tới KPI. |
| Chỉ kiểm tra bằng mắt vài biểu đồ | Dùng bộ dữ liệu mẫu nhỏ có kết quả tính độc lập và kiểm tra trường hợp biên. |
| Phân quyền chỉ bằng cách ẩn bộ lọc | Kiểm tra quyền ở tầng truy vấn và cả đường xuất dữ liệu. |
| Gộp nhiều ý vào một AC “hệ thống hoạt động tốt” | Chia thành AC riêng cho tính đúng, tương tác, quyền, cập nhật và hiệu năng. |
| Không rõ ai duyệt thay đổi | Ghi chủ sở hữu KPI, người duyệt nghiệp vụ, phiên bản và lịch sử quyết định. |
| Định nghĩa nghiệm thu sau khi hoàn tất dashboard | Thống nhất AC trước khi phát triển để cả đội biết tiêu chuẩn hoàn thành. |

## 11. Thực hành: hoàn thiện đặc tả khi yêu cầu thay đổi

**Bối cảnh:** Báo cáo RPT-SALES-01 đã có yêu cầu và dữ liệu mẫu ở trên. Quản lý vùng đề nghị bổ sung bộ lọc **“chỉ xem CH-BAC”**. Đồng thời, tài chính phát hiện hệ thống có thể ghi hoàn tiền muộn sang tháng tiếp theo; họ muốn các con số tháng trước không thay đổi sau khi đã phê duyệt chốt sổ.

**Nhiệm vụ:**

1. Viết ít nhất một yêu cầu chức năng và một AC cho bộ lọc CH-BAC, dùng bộ mẫu để nêu chính xác số đơn và doanh thu mong đợi.
2. Chỉ ra quy tắc nào ở phần DR phải được thảo luận lại khi tài chính yêu cầu khóa số liệu tháng đã chốt.
3. Đề xuất ít nhất hai cách xử lý quy tắc hoàn tiền muộn (ví dụ khóa snapshot sau chốt sổ hoặc ghi bút toán điều chỉnh ở kỳ sau); nêu người cần phê duyệt và ảnh hưởng tới khả năng đối chiếu.
4. Viết một AC kiểm tra quyền: tài khoản không thuộc CH-BAC có được chọn hoặc tải dữ liệu CH-BAC không?
5. Liệt kê bằng chứng cần có trước khi ký nghiệm thu thay đổi này.

### Gợi ý tự đối chiếu

- Với bộ lọc CH-BAC và tháng 11/2026, kết quả đúng là **2 đơn và 1.530.000 VND**, gồm O-101 và O-104. AC phải nêu đầu vào, thao tác, kết quả mong đợi và người dùng có quyền thích hợp.
- DR-06 cần sửa hoặc bổ sung về **thời điểm khóa snapshot**, hiệu lực điều chỉnh và quy tắc đối soát với hệ thống kế toán; có thể phải xem lại DR-04 nếu định nghĩa KPI được điều chỉnh.
- Khóa snapshot giữ báo cáo lịch sử ổn định nhưng cần nơi lưu phiên bản; ghi điều chỉnh kỳ sau giữ nguyên tháng cũ nhưng thay đổi cách giải thích xu hướng theo tháng. **Không tự chọn một phương án** thay cho tài chính và chủ sở hữu KPI.
- Quyền phải kiểm soát từ dữ liệu nguồn phục vụ báo cáo đến xuất file; chọn đường dẫn trực tiếp hoặc sửa tham số bộ lọc không được vượt phạm vi được cấp.
- Cần kịch bản thử bổ sung, kết quả đối chiếu độc lập, bằng chứng kiểm tra quyền và dấu xác nhận của các chủ sở hữu liên quan.

## 12. Checklist tự đánh giá trước khi bàn giao

Đọc lại bản đặc tả và trả lời **có/không** cho từng câu:

- [ ] Người đọc hiểu **quyết định nào** được báo cáo hỗ trợ và ai sử dụng?
- [ ] Phạm vi phiên bản đầu và những việc chưa làm đã rõ?
- [ ] Mỗi KPI có **công thức, đơn vị, nguồn, kỳ thời gian, điều kiện lọc** và người phê duyệt?
- [ ] Mức hạt dữ liệu, khóa nối và cách xử lý trùng/null đã rõ?
- [ ] Bộ lọc, trạng thái mặc định, tổng hợp, xuất file và trường hợp rỗng đã mô tả?
- [ ] Quyền xem, sửa, xuất và phạm vi cửa hàng/dữ liệu nhạy cảm đã được quy định?
- [ ] Lịch cập nhật, điều kiện cảnh báo và mục tiêu hiệu năng có ngưỡng kiểm tra?
- [ ] Mỗi yêu cầu quan trọng có AC với **dữ liệu thử và kết quả mong đợi**?
- [ ] Có phép đối soát độc lập, trường hợp biên và bằng chứng kiểm thử?
- [ ] Có phiên bản, danh sách điểm còn mở và người đủ thẩm quyền ký duyệt?

Một bản đặc tả tốt không nhất thiết dài. Nó cần **đủ chính xác để những người triển khai độc lập tạo ra cùng một cách hiểu và để người nghiệm thu xác nhận được đúng/sai**. Khi nhu cầu, số liệu và điều kiện chấp nhận được ghi rõ, công việc xây bảng tính và dashboard trở thành quá trình thực hiện và kiểm chứng một quyết định đã thống nhất.
