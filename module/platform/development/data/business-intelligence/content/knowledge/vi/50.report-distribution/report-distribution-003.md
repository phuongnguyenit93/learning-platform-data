# Cấu hình đăng ký nhận, gửi theo lịch và cảnh báo theo ngưỡng

Trong **Business Intelligence (BI)**, báo cáo chỉ tạo ra giá trị khi đúng người nhận được đúng thông tin vào đúng thời điểm. Một dashboard có thể được thiết kế tốt nhưng người quản lý vẫn bỏ lỡ biến động nếu phải tự mở báo cáo mỗi ngày. Ngược lại, gửi quá nhiều email hoặc cảnh báo không có hành động rõ ràng sẽ khiến người nhận bỏ qua thông tin quan trọng.

Phân phối báo cáo cần ba cơ chế phối hợp:

- **Đăng ký nhận (subscription):** người dùng hoặc quản trị viên đăng ký nhận báo cáo định kỳ.
- **Gửi theo lịch (scheduled delivery):** hệ thống tự gửi báo cáo, đường dẫn hoặc ảnh chụp theo thời gian đã cấu hình.
- **Cảnh báo theo ngưỡng (threshold alert):** hệ thống thông báo khi một chỉ số vượt hoặc thấp hơn điều kiện đã định nghĩa.

Bài học thuộc chương **Phân phối báo cáo** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là cấu hình đăng ký nhận, gửi theo lịch và cảnh báo theo ngưỡng; xác định người nhận, thời điểm, kênh gửi, quyền truy cập, điều kiện kích hoạt và quy trình xử lý khi gửi thành công hoặc thất bại.

Sau bài học, bạn có thể:

- Phân biệt subscription, scheduled delivery và threshold alert.
- Xác định nhóm người nhận theo vai trò và nhu cầu quyết định.
- Chọn gửi liên kết, bản PDF, ảnh chụp hoặc tệp dữ liệu theo mức độ nhạy cảm.
- Lập lịch gửi sau khi dữ liệu đã nạp, kiểm tra và công bố.
- Thiết kế ngưỡng cảnh báo có ý nghĩa nghiệp vụ và giảm cảnh báo giả.
- Cấu hình hoặc lựa chọn cơ chế tương ứng trong Power BI, Tableau, Looker và Looker Studio.
- Kiểm soát quyền truy cập, bảo mật người nhận và dấu vết gửi.
- Theo dõi tỷ lệ gửi thành công, lỗi phân phối và phản hồi của người dùng.

## 1. Phân biệt ba cơ chế phân phối

Ba cơ chế thường được dùng cùng nhau nhưng có mục đích khác nhau:

| Cơ chế | Ai khởi tạo? | Khi nào gửi? | Nội dung thường nhận |
|---|---|---|---|
| **Subscription** | Người dùng tự đăng ký hoặc quản trị viên đăng ký thay. | Theo lịch đã chọn hoặc lịch do tổ chức quy định. | Email/link, ảnh chụp hoặc bản tóm tắt báo cáo. |
| **Scheduled delivery** | Chủ sở hữu báo cáo hoặc quản trị viên cấu hình. | Theo lịch cố định: giờ, ngày, tuần, tháng hoặc lịch tùy nền tảng. | Dashboard/report, PDF, CSV, Excel hoặc liên kết tùy công cụ. |
| **Threshold alert** | Chủ sở hữu chỉ số hoặc người dùng có quyền tạo cảnh báo. | Khi điều kiện dữ liệu thỏa mãn, có thể kiểm tra theo chu kỳ. | Thông báo về chỉ số, giá trị, thời điểm và liên kết để điều tra. |

### 1.1. Khi nào dùng subscription?

Dùng subscription khi người nhận cần một bản cập nhật định kỳ mà không phải tự mở báo cáo. Ví dụ:

- Quản lý bán hàng nhận báo cáo doanh thu mỗi ngày làm việc.
- Giám đốc tài chính nhận báo cáo tổng hợp mỗi tuần.
- Trưởng khu vực nhận dashboard đã lọc theo khu vực phụ trách.

Subscription phù hợp với nhu cầu theo dõi lặp lại, có lịch rõ ràng.

### 1.2. Khi nào dùng scheduled delivery?

Scheduled delivery phù hợp khi tổ chức cần bảo đảm một báo cáo được gửi cho một nhóm xác định, kể cả người nhận không tự đăng ký. Ví dụ:

- Báo cáo doanh thu ngày gửi nhóm quản lý trước cuộc họp sáng.
- Báo cáo công nợ gửi nhóm tài chính vào ngày làm việc đầu tháng.
- Báo cáo tồn kho gửi các trưởng kho sau khi batch dữ liệu hoàn tất.

Lịch gửi cần gắn với trạng thái dữ liệu sẵn sàng. Không nên gửi báo cáo chính thức chỉ vì đồng hồ đã đến giờ nếu pipeline chưa hoàn tất.

### 1.3. Khi nào dùng threshold alert?

Dùng cảnh báo khi người nhận cần biết một điều kiện bất thường xảy ra để hành động. Ví dụ:

- Doanh thu ngày giảm hơn 15% so với mức tham chiếu đã thống nhất.
- Tỷ lệ hủy đơn vượt 8%.
- Biên lợi nhuận gộp thấp hơn 12%.
- Tỷ lệ giao hàng đúng hạn giảm dưới 90%.

Một cảnh báo tốt cho biết chỉ số nào thay đổi, ngưỡng là bao nhiêu, phạm vi nào bị ảnh hưởng, dữ liệu được cập nhật lúc nào và ai cần xử lý.

## 2. Tình huống thực hành: phân phối báo cáo doanh thu ngày

Toàn bộ tên nhóm, lịch, ngưỡng và số liệu dưới đây là **giả định để học**.

Doanh nghiệp có dashboard **Daily Sales Performance** với các chỉ số:

- Net Sales: doanh thu thuần.
- Orders: số đơn hàng đã xác nhận.
- Cancellation Rate: tỷ lệ hủy đơn.
- Gross Margin: biên lợi nhuận gộp.

Dashboard cập nhật sau khi pipeline hoàn tất, kiểm tra dữ liệu và công bố trước 07:00 theo múi giờ Asia/Ho_Chi_Minh. Nhóm kinh doanh muốn nhận báo cáo lúc 07:15; nhóm điều hành muốn nhận bản tổng hợp vào thứ Hai; người phụ trách vận hành cần cảnh báo khi chỉ số vượt ngưỡng.

### 2.1. Nhóm người nhận

| Nhóm | Nhu cầu | Phân phối đề xuất |
|---|---|---|
| Giám đốc kinh doanh | Nắm tổng doanh thu và xu hướng toàn công ty. | Bản tổng hợp hằng ngày, báo cáo tuần. |
| Trưởng khu vực | Theo dõi kết quả khu vực mình phụ trách. | Subscription có bộ lọc/phân quyền theo khu vực. |
| Tài chính | Đối chiếu doanh thu, hoàn trả và biên lợi nhuận. | Báo cáo chi tiết theo lịch đã đối soát. |
| Vận hành | Phát hiện hủy đơn hoặc giao hàng trễ. | Cảnh báo theo ngưỡng và liên kết tới dashboard. |
| Ban điều hành | Theo dõi xu hướng và vấn đề trọng yếu. | Bản tóm tắt tuần, chỉ gửi cảnh báo mức nghiêm trọng. |

### 2.2. Lịch phân phối mẫu

| Báo cáo/cảnh báo | Người nhận | Lịch/điều kiện |
|---|---|---|
| Daily Sales Performance | Giám đốc kinh doanh, trưởng khu vực | 07:15 mỗi ngày làm việc, sau khi báo cáo Published |
| Weekly Sales Summary | Ban điều hành, tài chính | 08:00 thứ Hai |
| Cancellation Rate Alert | Vận hành, trưởng khu vực | Khi tỷ lệ vượt 8% trong phạm vi đủ dữ liệu |
| Gross Margin Alert | Tài chính, giám đốc kinh doanh | Khi biên lợi nhuận dưới 12% |
| Pipeline Delay Notice | BI Operations, Data Owner | Khi báo cáo chưa Published trước deadline |

Lịch trên chỉ minh họa cách phân công. Trước khi cấu hình thật, xác nhận người nhận, múi giờ, ngày nghỉ, thời điểm dữ liệu sẵn sàng và người thay thế khi chủ sở hữu vắng mặt.

## 3. Xác định người nhận và phạm vi nội dung

Không gửi cùng một bản báo cáo cho tất cả mọi người nếu nhu cầu và quyền dữ liệu khác nhau.

### 3.1. Lập ma trận người nhận

Mỗi nhóm người nhận cần có:

- Vai trò hoặc nhóm công việc.
- Báo cáo/KPI cần xem.
- Phạm vi tổ chức hoặc khu vực được phép xem.
- Tần suất và kênh nhận.
- Người quản lý danh sách.
- Người thay thế hoặc quy trình khi người nhận rời tổ chức.

Ví dụ:

| Nhóm nhận | Phạm vi dữ liệu | Nội dung |
|---|---|---|
| Sales Director | Toàn công ty | Tổng quan doanh thu và xu hướng |
| North Manager | North | Doanh thu, đơn hàng và hủy đơn North |
| South Manager | South | Doanh thu, đơn hàng và hủy đơn South |
| Finance | Toàn công ty, có chi tiết tài chính | Doanh thu, hoàn trả, chiết khấu, biên lợi nhuận |

### 3.2. Dùng phân quyền của nền tảng

Nếu báo cáo có Row-Level Security (RLS), user attributes hoặc quyền theo nhóm, hãy bảo đảm người nhận được xác thực bằng tài khoản của chính họ khi mở liên kết.

Không giả định rằng một bộ lọc Region trên dashboard là cơ chế bảo mật. Bộ lọc chỉ giới hạn nội dung hiển thị; nếu người dùng có thể xóa bộ lọc hoặc truy cập nguồn khác, dữ liệu vẫn có thể bị lộ.

Trước khi tạo subscription cho một nhóm, kiểm tra:

- Người nhận có tài khoản và quyền truy cập hợp lệ không?
- Phân quyền có được áp dụng khi mở link và khi export không?
- Báo cáo có chứa dữ liệu cá nhân, lương, giá vốn hoặc thông tin khách hàng nhạy cảm không?
- Tệp đính kèm có thể được chuyển tiếp ra ngoài tổ chức không?
- Danh sách email có còn đúng và được chủ sở hữu phê duyệt không?

### 3.3. Không gửi dữ liệu nhạy cảm vượt quyền

Nếu email đính kèm PDF/Excel chứa dữ liệu chi tiết, nội dung có thể được đọc bởi người không có quyền trên nền tảng sau khi tệp được chuyển tiếp. Với dữ liệu nhạy cảm, ưu tiên gửi liên kết yêu cầu đăng nhập và giữ kiểm soát quyền tại nền tảng.

Chỉ gửi tệp đính kèm khi chính sách tổ chức cho phép, người nhận đã được xác minh và nội dung đã được lọc đúng phạm vi. Không dùng một tài khoản dùng chung để né kiểm soát truy cập.

## 4. Chọn kênh và định dạng gửi

Kênh gửi nên phù hợp với hành động mà người nhận cần thực hiện.

| Kênh/định dạng | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|
| **Link tới dashboard** | Người nhận cần lọc, drill-down và xem dữ liệu mới nhất. | Quyền đăng nhập, quyền báo cáo, trạng thái dữ liệu. |
| **PDF hoặc ảnh chụp** | Cần bản tĩnh để đọc nhanh hoặc lưu hồ sơ. | Tệp có thể lỗi thời; kiểm soát người nhận và dữ liệu nhạy cảm. |
| **CSV/Excel** | Người nhận cần phân tích thêm hoặc đối soát chi tiết. | Có thể chứa dữ liệu thô, dễ sao chép/chuyển tiếp; cần kiểm soát cột và quyền. |
| **Email tóm tắt** | Chỉ cần KPI chính và liên kết điều tra. | Nội dung ngắn, có kỳ dữ liệu và thời điểm cập nhật. |
| **Chat/Collaboration tool** | Nhóm cần nhận cảnh báo và trao đổi xử lý. | Kênh phải được phê duyệt; tránh đăng dữ liệu nhạy cảm vào kênh rộng. |
| **Webhook/API** | Cần tích hợp cảnh báo vào hệ thống vận hành. | Xác thực, retry, chống gửi trùng và ghi log. |

### 4.1. Link hay tệp đính kèm?

Chọn link khi:

- Người nhận có quyền truy cập trên nền tảng.
- Báo cáo thay đổi thường xuyên.
- Cần bảo đảm người dùng xem phiên bản mới nhất.
- Dữ liệu nhạy cảm cần kiểm soát truy cập.

Chọn tệp đính kèm khi:

- Người nhận cần bản chụp tại một thời điểm cụ thể.
- Quy trình lưu trữ hoặc kiểm toán yêu cầu bản cố định.
- Chính sách bảo mật cho phép và phạm vi người nhận đã được kiểm tra.

Nếu gửi PDF tĩnh, ghi rõ kỳ báo cáo, thời điểm tạo và nhãn dữ liệu. Không để người đọc nhầm bản PDF cũ với dashboard hiện hành.

## 5. Lập lịch gửi sau khi dữ liệu sẵn sàng

Lịch gửi phải dựa trên chuỗi xử lý dữ liệu, không chỉ dựa vào giờ người dùng muốn nhận.

### 5.1. Chuỗi điều kiện trước khi gửi

Một báo cáo chính thức nên được gửi sau khi:

1. Các nguồn bắt buộc đã hoàn tất đến cutoff.
2. Batch đã được nạp và biến đổi thành công.
3. Kiểm tra chất lượng và đối soát trọng yếu đã PASS.
4. Semantic model, PDT hoặc cache cần thiết đã sẵn sàng.
5. Report Owner xác nhận trạng thái Published.
6. Lịch gửi đến thời điểm được cấu hình.

Nếu lịch gửi đặt lúc 07:15 nhưng pipeline chưa công bố lúc 07:00, hệ thống cần có quy tắc rõ: gửi thông báo trễ, chờ bản hoàn chỉnh trong cửa sổ cho phép hoặc bỏ lần gửi và thông báo lý do. Không gửi bản lỗi như báo cáo chính thức.

### 5.2. Tránh gửi trước khi refresh hoàn tất

Ví dụ:

| Mốc | Thời gian |
|---|---|
| Nguồn phát watermark | 00:30 |
| Warehouse hoàn tất | 02:30 |
| Kiểm tra dữ liệu PASS | 03:00 |
| Semantic model/cache sẵn sàng | 04:00 |
| Báo cáo Published | 04:20 |
| Gửi Daily Sales Performance | 07:15 |

Khoảng cách giữa Published và scheduled delivery tạo thời gian dự phòng nếu cần kiểm tra lại. Nếu báo cáo chưa Published, lịch gửi phải kiểm tra trạng thái thay vì chỉ gửi ảnh chụp cache cũ.

### 5.3. Chọn tần suất hợp lý

- **Trong ngày:** chỉ gửi khi người nhận cần hành động nhanh; tránh gửi quá dày.
- **Hằng ngày:** phù hợp với chỉ số vận hành có nhịp thay đổi rõ.
- **Hằng tuần:** phù hợp với xu hướng và họp quản trị.
- **Hằng tháng:** phù hợp với số liệu đã đối soát hoặc khóa sổ.
- **Theo sự kiện:** dùng cảnh báo khi điều kiện vượt ngưỡng, không thay thế báo cáo định kỳ.

Không đăng ký mọi KPI cho mọi người ở mọi tần suất. Tần suất cao làm tăng chi phí xử lý và khiến người nhận khó nhận ra tín hiệu quan trọng.

## 6. Cấu hình trên các nền tảng BI

Tên menu, loại nội dung gửi, lịch và khả năng cảnh báo thay đổi theo phiên bản, license, cấu hình tenant và quyền quản trị. Hãy dùng phần dưới như quy trình lựa chọn, sau đó đối chiếu với khả năng đang bật trong tổ chức.

### 6.1. Power BI

Trong Power BI Service, người có quyền phù hợp có thể tạo subscription cho report hoặc dashboard để nhận nội dung theo lịch được hỗ trợ.

Quy trình tổng quát:

1. Mở report hoặc dashboard đã được publish lên workspace.
2. Kiểm tra quyền của người tạo subscription và người nhận.
3. Mở chức năng **Subscribe** hoặc quản lý subscription của nội dung.
4. Chọn người nhận được phép, lịch, thời điểm và nội dung gửi.
5. Chọn trang hoặc chế độ xem nếu nền tảng hỗ trợ.
6. Lưu và thực hiện một lần gửi thử.
7. Xác nhận email/link đến đúng người và nội dung phản ánh kỳ dữ liệu mong muốn.

Power BI có cơ chế data alerts cho một số dashboard tile hỗ trợ cảnh báo theo giá trị. Không giả định mọi loại visual hoặc mọi report page đều hỗ trợ cùng một kiểu alert. Kiểm tra đúng loại tile, quyền, license và cách dữ liệu được cập nhật trước khi cam kết.

### 6.2. Tableau

Tableau Server/Cloud hỗ trợ subscription cho view/workbook theo lịch, tùy quyền và cấu hình site.

Quy trình tổng quát:

1. Mở view hoặc workbook đã publish.
2. Xác nhận người dùng có quyền xem và nội dung đã chạy thành công.
3. Tạo subscription, chọn lịch, người nhận và định dạng được hỗ trợ.
4. Kiểm tra timezone và trạng thái extract/live connection.
5. Gửi thử và xác nhận ảnh chụp hoặc liên kết hiển thị đúng.

Tableau có thể hỗ trợ data-driven alerts trên view/mark phù hợp khi điều kiện được đáp ứng. Cần kiểm tra kiểu dữ liệu, quyền, tần suất đánh giá và cách thông báo trong môi trường cụ thể. Nếu dữ liệu không có thay đổi, không nên tạo alert lặp lại chỉ để chứng minh hệ thống đang chạy.

### 6.3. Looker

Looker hỗ trợ lịch gửi nội dung như Look hoặc dashboard qua các destination được quản trị viên bật, chẳng hạn email hoặc nền tảng cộng tác/tệp được hỗ trợ trong instance.

Quy trình tổng quát:

1. Mở Look hoặc dashboard đã được xác nhận.
2. Chọn **Schedule** hoặc chức năng gửi theo lịch tương ứng.
3. Chọn người nhận/destination và quyền truy cập.
4. Chọn lịch, múi giờ, định dạng và bộ lọc nếu được hỗ trợ.
5. Cấu hình xử lý khi không có dữ liệu hoặc truy vấn thất bại.
6. Lưu lịch và kiểm tra lần gửi đầu.

Looker cũng có thể cung cấp cơ chế alert gắn với dashboard tile hoặc điều kiện dữ liệu trong các cấu hình được hỗ trợ. Quyền tạo, điều kiện, tần suất và destination phụ thuộc instance. Nếu không có tính năng phù hợp, dùng công cụ giám sát hoặc workflow đã được tổ chức phê duyệt thay vì giả định subscription định kỳ là threshold alert.

### 6.4. Looker Studio

Looker Studio hỗ trợ gửi báo cáo theo lịch qua email trong các cấu hình/phiên bản có tính năng tương ứng. Tùy loại tài khoản và gói dịch vụ, khả năng lịch gửi, quản lý người nhận và cảnh báo có thể khác nhau.

Quy trình tổng quát:

1. Mở báo cáo và kiểm tra quyền chia sẻ của nguồn dữ liệu.
2. Chọn chức năng gửi theo lịch nếu tài khoản hỗ trợ.
3. Chọn người nhận, tần suất, thời gian và trang cần gửi.
4. Kiểm tra thông tin kỳ dữ liệu và nguồn.
5. Gửi thử, xác nhận nội dung và quyền truy cập.

Không đồng nhất Looker Studio với Looker. Khả năng schedule, alert, quyền và destination của hai sản phẩm không giống nhau. Nếu Looker Studio không cung cấp threshold alert cần thiết trong môi trường hiện tại, tích hợp với nền tảng cảnh báo được phê duyệt hoặc xử lý điều kiện ở tầng dữ liệu/automation.

## 7. Thiết kế cảnh báo theo ngưỡng có ý nghĩa

Một cảnh báo chỉ hữu ích khi điều kiện phản ánh rủi ro hoặc cơ hội cần hành động. Không chọn ngưỡng tùy ý chỉ vì công cụ có ô nhập số.

### 7.1. Thành phần của một quy tắc cảnh báo

Mỗi quy tắc cần xác định:

- KPI và định nghĩa phiên bản nào được dùng.
- Phạm vi: toàn công ty, khu vực, kênh, sản phẩm hay nhóm khách hàng.
- Ngưỡng và hướng so sánh: lớn hơn, nhỏ hơn, tăng/giảm theo tỷ lệ.
- Cửa sổ thời gian và cách tổng hợp.
- Baseline hoặc giá trị tham chiếu.
- Điều kiện dữ liệu tối thiểu.
- Tần suất đánh giá và thời gian chống lặp.
- Người nhận chính, người nhận dự phòng và người xử lý.
- Mức độ nghiêm trọng và hành động tiếp theo.

### 7.2. Ngưỡng tuyệt đối và ngưỡng tương đối

| Kiểu ngưỡng | Ví dụ | Khi phù hợp |
|---|---|---|
| **Tuyệt đối** | Cancellation Rate > 8%. | Có giới hạn nghiệp vụ ổn định. |
| **Tương đối** | Net Sales giảm hơn 15% so với cùng thứ trong 4 tuần gần nhất. | Có tính mùa vụ/ngày trong tuần hoặc quy mô thay đổi. |
| **Khoảng mục tiêu** | Gross Margin nằm ngoài 12%–35%. | Chỉ số có cả cận dưới và cận trên. |
| **Điều kiện kết hợp** | Net Sales giảm trên 15% và Orders giảm trên 10%. | Muốn giảm cảnh báo do một KPI nhiễu. |
| **Ngưỡng chất lượng** | Số dòng thiếu Order ID > 0. | Phát hiện lỗi dữ liệu cần dừng công bố. |

### 7.3. Ví dụ quy tắc cảnh báo

| Alert ID | Điều kiện giả định | Người nhận | Hành động |
|---|---|---|---|
| A-01 | Cancellation Rate > 8% trong ngày, tối thiểu 100 đơn | Vận hành, trưởng khu vực | Kiểm tra lý do hủy và khu vực ảnh hưởng |
| A-02 | Gross Margin < 12% sau khi dữ liệu tài chính đã xác nhận | Tài chính, giám đốc kinh doanh | Kiểm tra giá vốn, chiết khấu và cơ cấu bán |
| A-03 | Net Sales giảm > 15% so với baseline cùng thứ trong 4 tuần, đủ dữ liệu | Giám đốc kinh doanh | Drill-down theo vùng/kênh/sản phẩm |
| A-04 | Pipeline chưa Published trước 07:00 | BI Operations, Data Owner | Điều tra nguồn, refresh và thông báo trễ |
| A-05 | Bản ghi thiếu khóa nghiệp vụ > 0 trong batch trọng yếu | Data Engineering, BI Owner | Cách ly batch, không công bố số chính thức |

Các ngưỡng trên là giả định minh họa. Metric Owner và nhóm vận hành phải phê duyệt ngưỡng, mẫu số tối thiểu và hành động trước khi bật cảnh báo.

## 8. Giảm cảnh báo giả và cảnh báo lặp

Nếu cảnh báo phát ra quá nhiều, người nhận sẽ mất niềm tin. Cần kiểm soát cả chất lượng dữ liệu và hành vi gửi.

### 8.1. Kiểm tra dữ liệu trước khi đánh giá ngưỡng

Không đánh giá KPI nếu:

- Batch chưa hoàn tất hoặc watermark chưa đạt.
- Số đơn quá ít để tỷ lệ có ý nghĩa.
- Mẫu số bằng 0 hoặc null.
- Dữ liệu thiếu một nguồn bắt buộc.
- Kỳ đang được đánh dấu Partial/Preliminary.
- KPI vừa thay đổi định nghĩa mà chưa cập nhật baseline.

Ví dụ: tỷ lệ hủy 50% từ 2 đơn không nên được xử lý giống tỷ lệ hủy 50% từ 2.000 đơn. Quy tắc A-01 yêu cầu tối thiểu 100 đơn để giảm cảnh báo do mẫu quá nhỏ.

### 8.2. Dùng baseline phù hợp

Không so sánh doanh thu thứ Hai với trung bình của tất cả ngày nếu mô hình bán hàng có mùa vụ theo thứ. Có thể so sánh với:

- Cùng thứ trong 4 tuần trước.
- Trung bình trượt 7 ngày, nếu không có mùa vụ ngày trong tuần rõ.
- Cùng kỳ năm trước khi dữ liệu có tính mùa vụ dài hạn.
- Mục tiêu kế hoạch đã được phê duyệt.

Baseline phải dùng cùng định nghĩa KPI, cùng múi giờ và cùng phạm vi dữ liệu.

### 8.3. Chống gửi lặp (deduplication/cooldown)

Một quy tắc cảnh báo nên có:

- **Cooldown:** khoảng thời gian tối thiểu giữa hai thông báo cùng điều kiện.
- **State change:** chỉ gửi khi chuyển từ bình thường sang vi phạm, hoặc khi mức độ nghiêm trọng tăng.
- **Recovery notice:** gửi một thông báo khi chỉ số trở lại vùng an toàn nếu người nhận cần biết.
- **Escalation:** nếu chưa được xử lý sau thời hạn, chuyển tới cấp phụ trách.

Ví dụ: A-01 chỉ gửi một cảnh báo cho mỗi Region trong 60 phút; nếu vẫn vi phạm, cập nhật trạng thái trên cảnh báo hiện có hoặc gửi lại theo chu kỳ đã thống nhất. Khi tỷ lệ giảm xuống dưới ngưỡng phục hồi, gửi thông báo đã hồi phục.

Không dùng cooldown quá dài nếu cảnh báo có thể báo hiệu sự cố nghiêm trọng. Mức cooldown cần phù hợp với thời gian người xử lý có thể phản ứng.

### 8.4. Dùng ngưỡng phục hồi có hysteresis

Nếu ngưỡng bật là Cancellation Rate > 8%, có thể đặt ngưỡng hồi phục là dưới 7,5%. Khoảng cách nhỏ này giúp tránh trạng thái bật/tắt liên tục khi giá trị dao động quanh 8%.

Chỉ dùng hysteresis khi người nhận hiểu hai ngưỡng và hệ thống hỗ trợ trạng thái cảnh báo. Nếu nền tảng chỉ hỗ trợ một điều kiện đơn giản, có thể cần xử lý ở tầng dữ liệu hoặc hệ thống alert riêng.

## 9. Cấu hình và kiểm thử một cảnh báo

Quy trình tổng quát, bất kể công cụ:

1. Chọn KPI đã được phê duyệt và xác định phiên bản.
2. Chọn phạm vi đánh giá, ví dụ từng Region theo ngày.
3. Xác định ngưỡng, baseline và điều kiện dữ liệu tối thiểu.
4. Chọn tần suất đánh giá phù hợp với thời gian cập nhật nguồn.
5. Chọn người nhận chính, dự phòng và người chịu trách nhiệm xử lý.
6. Đặt cooldown, quy tắc lặp và điều kiện hồi phục nếu được hỗ trợ.
7. Kiểm thử với dữ liệu bình thường, dữ liệu vượt ngưỡng và dữ liệu thiếu.
8. Kiểm tra liên kết mở đúng dashboard với phạm vi cần điều tra.
9. Ghi nhận lịch sử gửi và người xác nhận cảnh báo.

### 9.1. Ví dụ tính Cancellation Rate

Định nghĩa giả định:

```text
Cancellation Rate = Cancelled Orders / Confirmed Orders
```

Trong một ngày của North:

- Confirmed Orders = 200.
- Cancelled Orders = 20.
- Cancellation Rate = 20 / 200 = **10%**.

Vì 10% lớn hơn ngưỡng 8% và số đơn đạt điều kiện tối thiểu 100, cảnh báo A-01 được kích hoạt.

Nếu chỉ có 10 đơn và 1 đơn hủy, tỷ lệ cũng là 10% nhưng chưa đạt điều kiện mẫu tối thiểu. Không gửi A-01; có thể ghi nhận ở báo cáo giám sát mẫu nhỏ nếu tổ chức cần theo dõi.

### 9.2. Nội dung thông báo cảnh báo

Một cảnh báo nên bao gồm:

| Trường | Ví dụ |
|---|---|
| Tiêu đề | [HIGH] Cancellation Rate vượt ngưỡng – North |
| KPI | Cancellation Rate |
| Giá trị hiện tại | 10% |
| Ngưỡng | > 8% |
| Phạm vi | North, ngày 14/12/2026 |
| Cỡ mẫu | 200 confirmed orders |
| Data as of | 06:50, Asia/Ho_Chi_Minh |
| Trạng thái dữ liệu | Published/Validated |
| Hành động | Kiểm tra lý do hủy và kênh bán |
| Liên kết | Dashboard đã lọc North và ngày liên quan |
| Chủ sở hữu | Trưởng vận hành khu vực North |

Không gửi một email chỉ ghi “Alert triggered”. Người nhận phải biết cần mở gì và làm gì tiếp theo.

## 10. Theo dõi gửi thành công và xử lý lỗi phân phối

Lịch được lưu không có nghĩa email đã đến đúng người. Cần theo dõi cả thực thi, kết quả và phản hồi.

### 10.1. Chỉ số vận hành phân phối

| Chỉ số | Cách đo |
|---|---|
| Scheduled Delivery Success Rate | Số lần gửi thành công / tổng số lần gửi theo lịch. |
| On-Time Delivery Rate | Số lần gửi trước hoặc đúng giờ / tổng số lần gửi theo lịch. |
| Subscription Coverage | Số người nhận hợp lệ đã đăng ký / số người cần nhận theo danh sách được duyệt. |
| Alert Precision | Tỷ lệ cảnh báo được xác nhận là có hành động hoặc bất thường thực sự theo định nghĩa nội bộ. |
| Duplicate Alert Rate | Số cảnh báo trùng / tổng cảnh báo. |
| Bounce/Failure Rate | Số lần gửi bị trả lại hoặc thất bại / tổng lần gửi. |

Định nghĩa mẫu số và cách tính trước khi so sánh giữa các tháng. Một email được hệ thống chấp nhận gửi đi chưa chắc đã đến hộp thư người nhận; nếu nền tảng có log bounce/delivery, hãy phân biệt trạng thái accepted, delivered và bounced.

### 10.2. Các nguyên nhân gửi thất bại

- Người nhận không còn tồn tại hoặc địa chỉ email sai.
- Người nhận không có quyền truy cập báo cáo.
- Lịch gửi chạy trước khi query hoặc extract sẵn sàng.
- Nguồn dữ liệu hết hạn xác thực hoặc credential lỗi.
- Tệp vượt giới hạn kích thước hoặc định dạng không được hỗ trợ.
- Destination chưa được quản trị viên bật.
- Giới hạn gửi, quota hoặc chính sách email của tổ chức bị vượt.

### 10.3. Quy trình khắc phục

1. Ghi nhận subscription/alert ID, báo cáo, thời gian và người nhận.
2. Xác định lỗi thuộc quyền, nguồn dữ liệu, query, lịch hay destination.
3. Kiểm tra báo cáo có Published và dữ liệu có đúng kỳ không.
4. Sửa cấu hình hoặc danh sách người nhận có phê duyệt.
5. Gửi lại một lần có kiểm soát nếu nội dung vẫn còn giá trị.
6. Ghi kết quả retry và thông báo cho người dùng bị ảnh hưởng.
7. Nếu lỗi kéo dài, chuyển sang kênh dự phòng đã được phê duyệt.

Không tạo nhiều subscription trùng chỉ để thử gửi lại. Điều đó có thể khiến người nhận nhận nhiều bản giống nhau sau khi hệ thống phục hồi.

## 11. Bài tập thực hành

Một doanh nghiệp có dashboard Daily Sales Performance. Dữ kiện giả định:

- Dashboard được Published trước 07:00.
- Daily Sales gửi cho Giám đốc kinh doanh và trưởng khu vực lúc 07:15 mỗi ngày làm việc.
- Weekly Sales Summary gửi Ban điều hành lúc 08:00 thứ Hai.
- Cancellation Rate Alert bật khi tỷ lệ lớn hơn 8%, với ít nhất 100 đơn xác nhận trong phạm vi đánh giá.
- Gross Margin Alert bật khi biên lợi nhuận dưới 12%, sau khi dữ liệu tài chính đã xác nhận.

Ngày 14/12/2026, khu vực North có 200 đơn xác nhận và 20 đơn hủy. Báo cáo được Published lúc 06:50.

Tự giải trước khi xem đáp án:

1. Phân biệt subscription, scheduled delivery và threshold alert trong tình huống.
2. Xác định nhóm nhận Daily Sales và Weekly Sales.
3. Tính Cancellation Rate của North.
4. Xác định A-01 có kích hoạt hay không.
5. Nếu North chỉ có 10 đơn và 1 đơn hủy, cảnh báo A-01 có kích hoạt không?
6. Nêu các trường cần có trong thông báo A-01.
7. Giải thích vì sao nên gửi link có đăng nhập thay vì đính kèm tệp chi tiết khi dữ liệu nhạy cảm.
8. Nếu dashboard chưa Published lúc 07:15, đề xuất hành vi phân phối.
9. Nêu ba nguyên nhân khiến scheduled delivery thất bại.
10. Đề xuất cách giảm cảnh báo lặp khi tỷ lệ dao động quanh 8%.

### Đáp án tự đối chiếu

1. Subscription là đăng ký nhận định kỳ; scheduled delivery là lịch gửi do chủ sở hữu cấu hình; threshold alert là thông báo khi KPI thỏa điều kiện.
2. Daily Sales gửi Giám đốc kinh doanh và trưởng khu vực; Weekly Sales Summary gửi Ban điều hành.
3. Cancellation Rate = 20/200 = **10%**.
4. Có: 10% > 8% và 200 đơn đạt mức tối thiểu 100.
5. Không: dù tỷ lệ 10%, số đơn 10 chưa đạt điều kiện mẫu tối thiểu.
6. Có KPI, giá trị hiện tại, ngưỡng, phạm vi, thời điểm dữ liệu, cỡ mẫu, trạng thái dữ liệu, hành động, liên kết và chủ sở hữu.
7. Link yêu cầu đăng nhập giúp nền tảng tiếp tục áp dụng quyền; tệp đính kèm có thể bị chuyển tiếp và đọc ngoài phạm vi kiểm soát.
8. Không gửi bản chính thức từ dữ liệu cũ; đánh dấu Delayed, thông báo người nhận và gửi sau khi Published hoặc theo quy trình bản sơ bộ đã duyệt.
9. Email sai/bounce; người nhận thiếu quyền; query hoặc extract chưa sẵn sàng; credential lỗi; destination/quota bị giới hạn.
10. Dùng cooldown, chỉ gửi khi chuyển trạng thái, đặt ngưỡng hồi phục thấp hơn ngưỡng bật và gộp thông báo trùng.

## 12. Checklist trước khi bật phân phối

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Mục đích** | Phân biệt rõ báo cáo định kỳ và cảnh báo cần hành động. |
| **Người nhận** | Danh sách có chủ sở hữu, vai trò, quyền và người thay thế. |
| **Phạm vi** | Nội dung được lọc theo đúng quyền; filter không bị nhầm với bảo mật. |
| **Kênh gửi** | Chọn link, PDF, CSV/Excel, email, chat hoặc webhook theo chính sách. |
| **Lịch** | Có tần suất, múi giờ, ngày nghỉ và thời điểm dữ liệu sẵn sàng. |
| **Điều kiện gửi** | Báo cáo Published/Validated trước khi gửi bản chính thức. |
| **Subscription** | Người nhận hợp lệ, không tạo đăng ký trùng. |
| **Threshold** | KPI, ngưỡng, baseline, cỡ mẫu và phạm vi đã được phê duyệt. |
| **Chống nhiễu** | Có cooldown, deduplication, recovery và escalation phù hợp. |
| **Bảo mật** | Không gửi dữ liệu nhạy cảm vượt quyền hoặc ngoài kênh được duyệt. |
| **Kiểm thử** | Đã thử trường hợp bình thường, vượt ngưỡng, thiếu dữ liệu và gửi thất bại. |
| **Giám sát** | Theo dõi success, on-time, bounce, duplicate và alert precision. |
| **Khắc phục** | Có đầu mối, quy trình retry và kênh dự phòng. |
| **Bàn giao** | Có tài liệu người nhận, lịch, điều kiện alert và cách hủy đăng ký. |

**Ghi nhớ:** Subscription và scheduled delivery đưa báo cáo định kỳ đến người dùng; threshold alert thông báo khi có điều kiện cần hành động. Xác định đúng người nhận và quyền, chỉ gửi bản chính thức sau khi dữ liệu Published, chọn kênh phù hợp độ nhạy cảm, đặt ngưỡng có baseline và cỡ mẫu, đồng thời kiểm soát cảnh báo lặp. Theo dõi kết quả gửi và lưu dấu vết để biết ai nhận gì, vào lúc nào và cần làm gì tiếp theo.
