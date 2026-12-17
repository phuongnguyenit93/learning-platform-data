# Ước lượng nguồn lực và chia giai đoạn khi chưa có đủ dữ liệu

Trong **DATA_ANALYTICS**, người phân tích cần chuyển câu hỏi kinh doanh thành kế hoạch sử dụng dữ liệu, khám phá bằng Python hoặc R, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đề xuất hành động có căn cứ. Tuy nhiên, ở thời điểm lập kế hoạch, dữ liệu thường chưa được bàn giao đầy đủ: chưa rõ có những bảng nào, trường định danh có nối được hay không, lịch sử đủ dài không, hoặc quyền truy cập mất bao lâu.

Vì vậy, một kế hoạch phân tích tốt cần **ước lượng khối lượng công việc theo thông tin đã biết**, **phân biệt phần chưa chắc chắn**, và **chia công việc thành các giai đoạn có điều kiện tiếp tục hoặc dừng**. Mục tiêu không phải đưa ra một ngày hoàn thành chính xác giả tạo, mà là giúp các bên thống nhất cần làm gì trước, tốn bao nhiêu nguồn lực trong từng kịch bản và khi nào phải cập nhật ước lượng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại dữ liệu và phụ thuộc thành **đã xác nhận**, **chưa kiểm chứng** và **đang thiếu**, đồng thời nhận diện tác động đến kế hoạch.
2. Ước lượng giờ công theo gói việc, vai trò và kịch bản; phân biệt **effort** (giờ công), **duration** (thời gian lịch) và **cost** (chi phí).
3. Thiết kế các giai đoạn phân tích theo **đầu ra và điểm quyết định** (*go/no-go gate*) khi dữ liệu chưa đầy đủ.
4. Xác định phần việc khả thi với dữ liệu hiện có, các điều kiện cần trước khi phân khúc, kiểm định, làm A/B hay dự báo.
5. Ghi nhận giả định, rủi ro, dự phòng và quy tắc cập nhật phạm vi khi phát hiện vấn đề dữ liệu.

## 2. Vì sao thiếu dữ liệu khiến ước lượng khó?

Một yêu cầu như “Hãy dự báo tỷ lệ đặt thuê thành công tháng tới và cho biết cần thay đổi kênh marketing nào” có thể che giấu nhiều công việc khác nhau:

- **Định nghĩa chỉ số:** “thành công” là tạo yêu cầu, xác nhận đặt chỗ hay hoàn tất thuê? Đơn vị là phiên, người dùng hay đơn?
- **Khả năng truy cập:** dữ liệu traffic, đơn hàng, chi phí quảng cáo có sẵn ở cùng hệ thống hay phải xin quyền?
- **Độ tin cậy:** các hệ thống có khóa định danh ổn định, múi giờ và quy tắc cập nhật thống nhất không?
- **Độ dài lịch sử:** vài tuần dữ liệu hiếm khi đủ để đánh giá mùa vụ hoặc dự báo theo năm.
- **Khả năng đánh giá tác động:** dữ liệu quan sát cho biết mối liên hệ, nhưng chưa thể kết luận việc chuyển ngân sách sang kênh khác sẽ làm tăng chuyển đổi.
- **Năng lực triển khai:** cần người sở hữu dữ liệu, kỹ sư dữ liệu, người phân tích, người am hiểu nghiệp vụ và người phê duyệt.

Nếu cộng giờ “làm dashboard + chạy mô hình” ngay từ đầu, ta có thể bỏ sót thời gian làm sạch và đối soát dữ liệu, hoặc hứa một kết quả không thể kiểm chứng. **Sự không chắc chắn của đầu vào phải được thể hiện trong kế hoạch**, thay vì bị ẩn sau một con số duy nhất.

### Ba trạng thái thông tin cần ghi riêng

| Trạng thái | Ý nghĩa | Ví dụ | Tác động đến kế hoạch |
| --- | --- | --- | --- |
| **Đã xác nhận** | Có bằng chứng hoặc đã thử đọc mẫu dữ liệu | Có bảng đơn đã xác nhận, cập nhật hàng ngày, có chủ sở hữu | Có thể ước lượng các bước chuẩn hóa và tổng hợp từ bảng này |
| **Chưa kiểm chứng** | Có tuyên bố hoặc tài liệu, nhưng chưa được xác minh | Sự kiện phiên truy cập được cho là giữ đủ 12 tháng | Cần một tác vụ kiểm tra kèm tiêu chí đạt |
| **Đang thiếu** | Chưa có dữ liệu, quyền hoặc cách ghép cần thiết | Chưa được cấp quyền xem chi phí chiến dịch | Ghi rõ người phụ trách, phụ thuộc và phương án nếu không nhận được |

Đừng chuyển mục “chưa kiểm chứng” thành “đã xác nhận” chỉ vì một bên liên quan nói rằng dữ liệu “chắc có”. Cũng đừng mặc định “không tìm thấy bảng” đồng nghĩa “sự kiện không tồn tại”: cần người phụ trách dữ liệu xác minh phạm vi tìm kiếm.

## 3. Bắt đầu từ quyết định kinh doanh và mức dữ liệu tối thiểu

Trước khi ước lượng, viết bản mô tả ngắn:

> **Quyết định:** ai cần lựa chọn điều gì, vào lúc nào?  
> **Câu hỏi phân tích:** dữ liệu phải trả lời điều gì để lựa chọn?  
> **Chỉ số:** tử số, mẫu số, đơn vị, cửa sổ thời gian và phạm vi đối tượng là gì?  
> **Bằng chứng tối thiểu:** nếu chỉ có một số bảng/biến, vẫn có thể đưa ra kết quả hữu ích nào?  
> **Điều kiện tăng phạm vi:** cần xác nhận thêm điều gì mới làm phân khúc, kiểm định hay dự báo được?

Hãy xác định **bộ dữ liệu tối thiểu khả dụng cho câu hỏi** (*minimum viable dataset*) gồm các trường thật sự cần; chưa có nghĩa đây là bộ dữ liệu đủ cho mọi phân tích. Ví dụ:

| Mục đích | Dữ liệu tối thiểu cần thiết | Kết quả khả thi khi đủ điều kiện |
| --- | --- | --- |
| Mô tả tỷ lệ đặt thuê theo tháng | Số lượt đủ điều kiện, số lượt thành công, định nghĩa nhất quán | Tỷ lệ và biến động theo thời gian |
| Phân khúc theo kênh | Các lượt và kết quả có kênh được gán đáng tin | Phân rã mức thay đổi theo kênh |
| Phân tích phễu | Sự kiện từng bước, khóa phiên/người dùng, timestamp, quy tắc khử trùng | Xác định bước rơi mạnh và chất lượng tracking |
| Kiểm định giả thuyết | Dữ liệu đơn vị quan sát, quy tắc chọn mẫu, khả năng đánh giá phụ thuộc | Ước lượng hiệu ứng và độ bất định dưới giả định phù hợp |
| Phân tích A/B | Phân bổ ngẫu nhiên, sự kiện exposure, outcome, tiêu chí loại và cửa sổ theo dõi | Ước lượng tác động của can thiệp **được thử nghiệm** |
| Dự báo | Lịch sử đủ dài, timestamp, biến có sẵn tại thời điểm dự đoán, tập kiểm tra tương lai | Dự báo có baseline và đánh giá ngoài mẫu |

Một bảng tổng hợp tháng có thể đủ cho báo cáo mô tả đơn giản, nhưng không đủ để kết luận nguyên nhân hành vi người dùng hoặc tạo mô hình dự đoán ở cấp cá nhân. **Giới hạn phương pháp phải đi cùng giới hạn dữ liệu.**

## 4. Tình huống xuyên suốt: tỷ lệ đặt thuê giảm, sự kiện chưa đầy đủ

Giả sử đội sản phẩm của một nền tảng đặt thuê phát hiện tổng số phiên tăng nhưng tỷ lệ phiên có đặt thuê hoàn tất có thể đang giảm. Người phụ trách muốn biết “điểm rơi trong hành trình đặt thuê và kênh nào cần ưu tiên” để quyết định có nên thử cải tiến trải nghiệm đặt chỗ.

**Các dữ kiện giả định ở thời điểm lập kế hoạch:**

- Đã xác nhận có **bảng đặt thuê hoàn tất theo ngày**, có người sở hữu và quyền đọc.
- Có thông tin rằng hệ thống sự kiện ghi nhận truy cập, xem chi tiết, bắt đầu đặt và thanh toán, nhưng **chưa thử đối soát khóa phiên với đơn đặt thuê**.
- Dữ liệu phân bổ chiến dịch/chi phí quảng cáo **chưa được cấp quyền**.
- Hai nhóm thống nhất rằng chưa thể khẳng định nguyên nhân hoặc lượng hóa giá trị cải tiến cho đến khi định nghĩa mẫu số và chất lượng dữ liệu được kiểm chứng.
- Bên ra quyết định muốn có **đề xuất bước tiếp theo**, có thể là “sửa tracking trước”, thay vì nhất thiết phải nhận mô hình dự báo.

**Problem statement ở mức có thể lập kế hoạch:**

> Cần xác minh liệu tỷ lệ phiên đủ điều kiện có đặt thuê hoàn tất đã giảm trong hai giai đoạn so sánh hay không, xác định nhóm và bước hành trình liên quan đến biến động nếu sự kiện đủ tin cậy, và đề xuất ưu tiên phân tích/kiểm chứng tiếp theo. Kế hoạch gồm kiểm kê và đối soát dữ liệu trước; chỉ mở rộng sang phân tích nguyên nhân, thử nghiệm hoặc dự báo khi điều kiện đo lường và lịch sử cho phép.

Vì chưa có dữ liệu phiên đáng tin, **không tự điền tỷ lệ giảm hoặc gán nguyên nhân**. Số giờ và đơn giá ở các phần sau chỉ là **ví dụ giả định về lập kế hoạch nguồn lực**, không phải báo giá hay đo lường của một dự án thực.

## 5. Chia giai đoạn theo đầu ra và cổng quyết định

Một kế hoạch thích ứng có thể gồm năm giai đoạn. Từng giai đoạn phải có **đầu ra kiểm tra được**, **chủ sở hữu** và **điều kiện chuyển tiếp**.

| Giai đoạn | Mục đích và công việc | Đầu ra bàn giao | Cổng quyết định |
| --- | --- | --- | --- |
| **0. Đóng khung bài toán** | Chốt câu hỏi, KPI, đơn vị, phạm vi, bên phê duyệt và mục tiêu ra quyết định | Bản đặc tả bài toán, danh mục dữ liệu cần, tiêu chí thành công | Có thống nhất về quyết định và cách tính KPI? |
| **1. Kiểm kê và kiểm tra khả thi dữ liệu** | Xin quyền, lấy mẫu, kiểm tra định danh, timestamp, thiếu/trùng, thay đổi tracking | Bản đồ nguồn dữ liệu, bảng chất lượng, danh sách phụ thuộc | Có đủ dữ liệu để tính được ít nhất chỉ số mô tả đáng tin? |
| **2. Phân tích mô tả và phân rã** | Chuẩn hóa, tính KPI, EDA, phân đoạn nhóm, so sánh kỳ và phân rã biến động | Báo cáo baseline, phân khúc, giới hạn suy luận | Chỉ số có ổn định, câu hỏi nào còn cần nghiên cứu sâu? |
| **3. Kiểm tra giả thuyết / thiết kế đánh giá** | Ưu tiên giả thuyết; kiểm định phù hợp, phân tích độ nhạy, thiết kế A/B hoặc baseline dự báo khi đủ dữ liệu | Bằng chứng và bất định, kế hoạch thử nghiệm hoặc đánh giá ngoài mẫu | Có đủ căn cứ cho can thiệp hoặc cần dữ liệu khác? |
| **4. Khuyến nghị và bàn giao** | So sánh phương án, tác động/chi phí giả định, dashboard hoặc quy trình giám sát | Memo quyết định, kế hoạch tiếp tục, chủ sở hữu đo kết quả | Người ra quyết định chấp thuận hành động, hoãn hay dừng? |

**Cổng quyết định không nhất thiết là “đạt hay thất bại” toàn bộ dự án.** Sau giai đoạn 1, nếu chỉ có bảng đơn tin cậy nhưng thiếu phiên truy cập, có thể bàn giao phân tích **số lượng đơn** với phạm vi được ghi rõ, đồng thời mở một nhiệm vụ sửa tracking. Không được đổi tên số lượng đơn thành tỷ lệ chuyển đổi.

### Ví dụ tiêu chí kiểm tra dữ liệu ở cổng 1

Các ngưỡng sau **chỉ minh họa**, cần chốt cùng người sở hữu nghiệp vụ trước khi xem kết quả:

- Tỷ lệ bản ghi có khóa để nối phiên với kết quả **ít nhất 95%** trong các nhóm cần phân tích.
- Chênh lệch số đơn hợp lệ sau tổng hợp so với nguồn đối soát **không vượt 1%** với quy tắc loại trừ được ghi rõ.
- Hai giai đoạn so sánh dùng cùng định nghĩa sự kiện và có cửa sổ ghi nhận đủ; nếu tracking đổi, phải cô lập hoặc chuẩn hóa phần đổi.
- Tỷ lệ thiếu theo kênh/thiết bị được công bố; một nhóm có mức thiếu lệch lớn có thể khiến việc phân tích nhóm đó **không khả thi**, dù chất lượng toàn cục đạt ngưỡng.

Đạt ngưỡng kỹ thuật không tự động đảm bảo dữ liệu đại diện hoặc đủ cho suy luận nhân quả. Các câu hỏi này cần đánh giá riêng.

## 6. Ước lượng nguồn lực bằng gói việc và vai trò

### 6.1. Các đơn vị phải phân biệt

- **Effort (giờ công/ngày công):** tổng thời gian người thực hiện dành cho công việc; 8 giờ công không đồng nghĩa hoàn tất trong một ngày lịch nếu người đó chỉ có 2 giờ rảnh.
- **Duration (thời gian lịch):** khoảng từ bắt đầu tới hoàn thành, gồm thời gian chờ quyền truy cập, phê duyệt, các tác vụ phụ thuộc và lịch họp.
- **Capacity (năng lực khả dụng):** số giờ thực có thể dành cho dự án trong mỗi tuần, sau khi trừ hoạt động vận hành, họp và nghỉ.
- **Cost (chi phí):** giờ công × đơn giá quy đổi thích hợp, cộng chi phí công cụ/dữ liệu và dự phòng đã được xác định. Đơn giá có thể gồm chi phí nhân sự toàn phần; phải nêu phương pháp tính.

Cách làm có thể kiểm tra: chia mỗi giai đoạn thành **gói việc** (work package), gán người chịu trách nhiệm, ước lượng giờ công thấp/cơ sở/cao và ghi giả định. Dùng số liệu từ các dự án tương tự nếu có; nếu chưa có, áp dụng đánh giá chuyên gia rồi kiểm chứng qua giai đoạn thăm dò.

### 6.2. Bảng ước lượng mẫu

Giả định dự án có bốn vai trò:

- **BA** (*Business Analyst*): làm rõ câu hỏi, KPI, quyết định và phối hợp nghiệp vụ.
- **DA** (*Data Analyst*): lấy và làm sạch dữ liệu trong phạm vi quyền được cấp, EDA, phân khúc và báo cáo.
- **DE** (*Data Engineer*): hỗ trợ truy cập, ghép nguồn, đối soát pipeline và chất lượng sự kiện.
- **DS** (*Data Scientist/Experiment Analyst*): hỗ trợ kiểm định, độ bất định và thiết kế đánh giá khi cần; **không bắt buộc** phải xây mô hình máy học.

Giờ công cơ sở minh họa:

| Giai đoạn | BA | DA | DE | DS | Tổng giờ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0. Đóng khung | 8 | 4 | 2 | 0 | **14** |
| 1. Kiểm kê dữ liệu | 2 | 8 | 12 | 0 | **22** |
| 2. Mô tả và phân rã | 6 | 18 | 8 | 0 | **32** |
| 3. Giả thuyết/đánh giá | 2 | 12 | 0 | 10 | **24** |
| 4. Khuyến nghị/bàn giao | 2 | 2 | 6 | 2 | **12** |
| **Tổng** | **20** | **44** | **28** | **12** | **104** |

Đây là **104 giờ công**, không phải 104 giờ lịch và cũng chưa phải cam kết triển khai tất cả năm giai đoạn. Giai đoạn 3 chỉ được thực hiện với phương pháp mà dữ liệu cho phép; nếu không đạt cổng 1 hoặc 2 thì cần thay phạm vi và ước lượng lại.

### 6.3. Khoảng thấp – cơ sở – cao

Khi chưa có lịch sử ước lượng đáng tin, trình bày **khoảng kịch bản** thay vì gọi chúng là khoảng tin cậy:

| Giai đoạn | Thấp (giờ) | Cơ sở (giờ) | Cao (giờ) | Yếu tố gây chênh lệch |
| --- | ---: | ---: | ---: | --- |
| 0. Đóng khung | 10 | 14 | 18 | Số bên cần chốt cách tính KPI |
| 1. Kiểm kê dữ liệu | 16 | 22 | 32 | Quyền, tài liệu trường dữ liệu, độ lệch nguồn |
| 2. Mô tả và phân rã | 24 | 32 | 48 | Mức thiếu/trùng, số nhóm cần phân tích |
| 3. Giả thuyết/đánh giá | 12 | 24 | 44 | Sức mạnh dữ liệu, yêu cầu kiểm định/thiết kế thử |
| 4. Khuyến nghị/bàn giao | 8 | 12 | 20 | Số vòng phản hồi và yêu cầu vận hành |
| **Tổng** | **70** | **104** | **162** | **Phạm vi và điều kiện dữ liệu đã nêu** |

Các giá trị thấp/cao là **giả định kế hoạch**, không phải phần trăm phân vị P10/P90 hoặc mức bảo đảm xác suất hoàn thành. Để suy ra phân phối xác suất, cần dữ liệu lịch sử và mô hình bất định có căn cứ.

Không lấy một con số “trung bình” của các điều kiện mâu thuẫn: ví dụ nếu thiếu hẳn định danh phiên, phạm vi phân tích phễu có thể phải hủy; thêm 10 giờ vào kịch bản cao **không giải quyết** sự bất khả thi.

## 7. Tính chi phí và dự phòng, tránh tính hai lần

Giả định đơn giá chi phí nguồn lực **quy đổi cho ví dụ**, tính bằng VND/giờ:

| Vai trò | Giờ cơ sở | Đơn giá giả định | Chi phí cơ sở |
| --- | ---: | ---: | ---: |
| BA | 20 | 500.000 | 10.000.000 |
| DA | 44 | 450.000 | 19.800.000 |
| DE | 28 | 550.000 | 15.400.000 |
| DS | 12 | 650.000 | 7.800.000 |
| **Tổng** | **104** | — | **53.000.000** |

Công thức:

\[
C_{\text{nhân sự}} = \sum_{r} h_r \times p_r
\]

với \(h_r\) là giờ công của vai trò \(r\), \(p_r\) là đơn giá quy đổi cho vai trò đó.

Giả sử nhóm chọn một **khoản dự phòng lập kế hoạch 20% của chi phí cơ sở** vì chất lượng dữ liệu chưa được xác nhận:

\[
C_{\text{dự phòng}} = 53\,000\,000\times 20\% = 10\,600\,000\text{ VND}
\]

\[
C_{\text{kế hoạch}} = 53\,000\,000 + 10\,600\,000
= 63\,600\,000\text{ VND}.
\]

Tương đương về giờ công nếu giữ **cùng cơ cấu vai trò**, dự phòng 20% là 20,8 giờ, cho khoảng 124,8 giờ ở mức kế hoạch. Nhưng nếu phát sinh chủ yếu ở DE, phải tính lại chi phí theo **đơn giá DE**, không quy đổi máy móc theo mức trung bình.

**Tránh cộng dự phòng hai lần:** nếu đã nhân 1,20 vào giờ công rồi tính chi phí theo giờ đó, không nhân thêm 1,20 lần nữa lên tổng chi phí trừ khi đó là **khoản dự phòng riêng**, có tên, lý do và chủ sở hữu được phê duyệt. Phí dịch vụ dữ liệu, hạ tầng, công cụ hoặc thuế (nếu có) cần được liệt kê riêng, không được âm thầm coi là đã nằm trong đơn giá.

Dự phòng 20% chỉ là **giả định để minh họa cách tính**, không phải ngưỡng chuẩn cho mọi dự án. Nếu rủi ro là không có quyền truy cập hoặc thiếu vĩnh viễn một trường khóa, cần phương án giảm phạm vi, đổi nguồn dữ liệu hoặc dừng chứ không chỉ tăng dự phòng.

### Khi nào báo giá và xin duyệt lại?

Cần cập nhật ước lượng khi:

1. Phát hiện dữ liệu không nối được như giả định, phải xây luồng đồng bộ hoặc sửa tracking.
2. Bổ sung đối tượng/kênh/thị trường, thay định nghĩa KPI hoặc chuyển từ mô tả sang dự báo/đánh giá nhân quả.
3. Người sở hữu dữ liệu thay đổi quyền hoặc thời điểm bàn giao.
4. Chênh lệch giờ công đã sử dụng vượt mức cảnh báo được đồng thuận, ví dụ **20% so với ngân sách gói việc**, mà chưa rõ nguyên nhân.
5. Thời hạn ra quyết định thay đổi hoặc nguồn lực chủ chốt không còn khả dụng.

Mỗi thay đổi phải đi cùng **tác động tới đầu ra, công sức, chi phí, tiến độ và chất lượng bằng chứng** để người phê duyệt chọn giữ phạm vi, điều chỉnh hay tạm dừng.

## 8. Lập lịch theo năng lực và phụ thuộc

Giờ công không thể cộng rồi chia đều cho số người để suy ra ngày hoàn thành. Một giai đoạn có thể phải chờ giai đoạn trước, và hai người không thể cùng xử lý một việc đòi hỏi quyền của một tài khoản duy nhất.

Ví dụ giả định năng lực khả dụng trong mỗi tuần:

| Vai trò | Giờ khả dụng/tuần cho dự án | Tổng giờ cơ sở | Mốc tối thiểu theo riêng năng lực* |
| --- | ---: | ---: | ---: |
| BA | 10 | 20 | 2,0 tuần |
| DA | 24 | 44 | ≈ 1,83 tuần |
| DE | 16 | 28 | 1,75 tuần |
| DS | 8 | 12 | 1,5 tuần |

\* Đây chỉ là phép chia **giờ công/năng lực**, không phải thời gian dự án. Chưa xét thứ tự công việc, phê duyệt, thời gian chờ cấp quyền hay chồng chéo lịch. Riêng DA cần ít nhất khoảng 1,83 tuần năng lực để hoàn tất 44 giờ của mình, nhưng có thể phải chia thành nhiều đợt theo tiến độ dữ liệu.

Một lịch mục tiêu **mang tính minh họa** có thể là:

- **Tuần 1:** hoàn thành giai đoạn 0; khởi động yêu cầu quyền và kiểm kê giai đoạn 1.
- **Tuần 2:** hoàn tất kiểm kê/đối soát cơ bản, tổ chức cổng 1; bắt đầu giai đoạn 2 nếu đạt.
- **Tuần 3:** hoàn thành baseline và phân rã; cổng 2 quyết định nghiên cứu giả thuyết nào.
- **Tuần 4–5:** nghiên cứu/thiết kế đánh giá tương ứng với dữ liệu thực có; bàn giao khuyến nghị.
- **Tuần 6 (chỉ khi cần):** xử lý phản hồi, sai lệch đối soát hoặc hoàn tất bàn giao còn phụ thuộc; không coi tuần này là bảo đảm giải quyết mọi lỗi.

Lịch này chỉ có ý nghĩa **nếu quyền truy cập đúng hạn và năng lực bảng trên thực sự được dành cho dự án**. Nếu chờ quyền thêm 2 tuần, thời gian lịch có thể tăng 2 tuần mà giờ công không tăng tương ứng. Ngược lại, phải sửa pipeline có thể tăng cả giờ công lẫn thời gian lịch.

Nên theo dõi đồng thời:

- **Giờ đã dùng** và **giờ còn lại đã ước lượng**, theo từng gói việc.
- **Ngày cần dữ liệu**, **ngày cam kết của người sở hữu** và **thời gian chờ thực tế**.
- **Tác vụ chặn đường găng** (*critical path*), người phụ trách, phương án thay thế.
- **Ngày tổ chức cổng quyết định**, không chỉ hạn nộp dashboard.

## 9. Phương án khi dữ liệu không tới như kỳ vọng

Không phải dự án nào cũng đi đúng giai đoạn 0 → 4. Cần dự kiến các nhánh từ sớm:

| Tình huống phát hiện | Điều có thể kết luận | Hành động hợp lý |
| --- | --- | --- |
| **A. Khóa phiên/đơn và dữ liệu sự kiện đạt tiêu chí** | Có cơ sở tính KPI và phân tích phễu/nhóm trong phạm vi xác nhận | Tiếp tục giai đoạn 2, dùng ước lượng cơ sở như mốc theo dõi |
| **B. Số đơn đáng tin nhưng sự kiện phiên không đối soát được** | Chỉ mô tả số lượng đơn và một số chiều có dữ liệu; chưa tính đáng tin tỷ lệ phiên chuyển đổi | Bàn giao phát hiện mô tả, lập hạng mục sửa/đối soát tracking; **ước lượng lại trước khi nhận giai đoạn phễu** |
| **C. Không được cấp dữ liệu chiến dịch/chi phí** | Có thể mô tả hành vi nếu các nguồn khác đủ; chưa thể tính hiệu quả kinh tế theo kênh | Tách phần chi phí thành phụ thuộc có chủ sở hữu; dùng kịch bản với nhãn giả định, không khẳng định ROI |
| **D. Lịch sử quá ngắn hoặc tracking thay đổi** | Có thể ghi nhận trạng thái hiện tại; bằng chứng cho mùa vụ/dự báo yếu | Lùi hoặc loại bỏ mô hình dự báo; thu thập dữ liệu ổn định và chọn mốc đánh giá lại |
| **E. Không có cơ sở nhận diện tác động nhân quả** | Chỉ mô tả mối liên hệ và giả thuyết | Đề xuất thí nghiệm hoặc thiết kế nhân quả khác; không hứa can thiệp sẽ làm KPI tăng |

Có thể quản lý rủi ro trong bảng gọn:

| Rủi ro | Xác suất/tác động (định tính) | Dấu hiệu sớm | Chủ sở hữu | Phản ứng |
| --- | --- | --- | --- | --- |
| Quyền dữ liệu chậm | Trung bình / Cao (giả định) | Yêu cầu quyền chưa được duyệt trước cổng 1 | Chủ dữ liệu | Chốt lịch cấp quyền; chuyển sang phần việc độc lập |
| Ghép phiên với đơn sai | Chưa biết / Cao | Tỷ lệ ID khớp thấp, chênh lệch tổng lớn | DE + DA | Đối soát mẫu; tách gói sửa dữ liệu, duyệt lại phạm vi |
| KPI thay đổi định nghĩa | Trung bình / Cao (giả định) | Các bộ phận dùng tử số/mẫu số khác nhau | BA + người phê duyệt | Khóa đặc tả KPI và quy tắc phiên bản |
| Lịch sử không đủ | Chưa biết / Trung bình | Thiếu kỳ so sánh hoặc mùa cao điểm | DA/DS | Giới hạn câu hỏi; thu thập bổ sung trước khi dự báo |

Các mức rủi ro chỉ là **nhãn minh họa**, cần được đánh giá với người sở hữu tại dự án thực. Nếu chưa có cơ sở, ghi “chưa biết” thay vì chế ra xác suất phần trăm.

## 10. Theo dõi ước lượng bằng Python

Đoạn mã pandas sau tái tạo đúng **bảng giờ công và đơn giá giả định** ở trên; dùng để kiểm tra tính nhất quán của phép cộng, không tự đánh giá tính khả thi của dữ liệu.

~~~python
import pandas as pd

work = pd.DataFrame([
    {"stage": "0. Scope",      "BA": 8, "DA": 4,  "DE": 2,  "DS": 0},
    {"stage": "1. Audit",      "BA": 2, "DA": 8,  "DE": 12, "DS": 0},
    {"stage": "2. EDA",        "BA": 6, "DA": 18, "DE": 8,  "DS": 0},
    {"stage": "3. Evaluate",   "BA": 2, "DA": 12, "DE": 0,  "DS": 10},
    {"stage": "4. Hand-off",   "BA": 2, "DA": 2,  "DE": 6,  "DS": 2},
])

roles = ["BA", "DA", "DE", "DS"]
rates_vnd_per_hour = pd.Series({
    "BA": 500_000,
    "DA": 450_000,
    "DE": 550_000,
    "DS": 650_000,
})
work["total_hours"] = work[roles].sum(axis=1)
hours_by_role = work[roles].sum()
base_hours = hours_by_role.sum()
base_cost = (hours_by_role * rates_vnd_per_hour).sum()

reserve_fraction = 0.20        # Một khoản dự phòng minh họa, tính đúng một lần
cost_plan = base_cost * (1 + reserve_fraction)
hours_equivalent = base_hours * (1 + reserve_fraction)

assert int(base_hours) == 104
assert int(base_cost) == 53_000_000
print(work[["stage", "total_hours"]].to_string(index=False))
print(f"Gio cong co so: {base_hours:.0f}")               # 104
print(f"Chi phi co so: {base_cost:,.0f} VND")            # 53,000,000
print(f"Chi phi ke hoach: {cost_plan:,.0f} VND")         # 63,600,000
print(f"Gio cong tuong duong: {hours_equivalent:.1f}")  # 124.8
~~~

Trong một kế hoạch vận hành thực, có thể mở rộng bảng với các cột **owner, phụ thuộc, trạng thái dữ liệu, giờ thực tế, giờ còn lại, ngày cần có dữ liệu và điều kiện cổng**. Khi thông tin mới xuất hiện, cập nhật từng dòng gói việc; giữ lại bản ước lượng cũ để thấy điều gì gây chênh lệch.

## 11. Bản kế hoạch một trang để báo cáo người ra quyết định

Một đề xuất ngắn, có thể phê duyệt được nên cung cấp đủ các mục dưới đây:

| Mục | Nội dung cần có cho tình huống minh họa |
| --- | --- |
| **Câu hỏi và quyết định** | Xác minh biến động chuyển đổi; ưu tiên tracking, thay đổi trải nghiệm hay nghiên cứu thêm |
| **Dữ liệu đã xác nhận** | Bảng đơn hoàn tất theo ngày và chủ sở hữu |
| **Dữ liệu chưa kiểm chứng/đang thiếu** | Sự kiện phiên và khóa nối; quyền chi phí chiến dịch |
| **Phạm vi đợt đầu** | Chốt KPI, đánh giá dữ liệu, tính baseline khi đủ điều kiện |
| **Đầu ra giai đoạn 1** | Báo cáo chất lượng, quyết định có thể phân tích phễu/nhóm hay không |
| **Nguồn lực cơ sở** | BA 20h, DA 44h, DE 28h, DS 12h; tổng 104h cho toàn bộ các giai đoạn **nếu được duyệt tiếp** |
| **Kinh phí giả định** | 53,0 triệu VND cơ sở; 63,6 triệu VND gồm một khoản dự phòng 20%, chưa tính mục chi ngoài nhân sự |
| **Lịch mục tiêu giả định** | 4–6 tuần khi quyền và năng lực đúng hẹn; kiểm tra lại tại từng cổng |
| **Điều kiện dừng/đổi phạm vi** | Không thể tái lập KPI, khóa nối sai, dữ liệu quan trọng không được cấp, thiếu lịch sử để dự báo |
| **Người phê duyệt** | Chủ sở hữu quyết định xác nhận phạm vi, kinh phí từng giai đoạn và chọn nhánh sau cổng 1 |

**Không nên xin cam kết triển khai toàn bộ các bước như thể mọi đầu vào đã chắc chắn.** Có thể phê duyệt riêng giai đoạn 0–1 trước, với mức giờ cơ sở **14 + 22 = 36 giờ**. Sau cổng 1, nếu đủ điều kiện thì phê duyệt tiếp các phần còn lại; nếu không, dùng đầu ra kiểm kê để xác định công việc sửa dữ liệu và ước lượng lại. Cách này giảm nguy cơ chi tiêu cho một phương pháp mà dữ liệu không hỗ trợ.

### Checklist trước buổi phê duyệt

- [ ] Có câu hỏi kinh doanh và quyết định cụ thể, đã thống nhất đơn vị KPI.
- [ ] Nêu rõ dữ liệu **đã có**, **chưa kiểm chứng**, **chưa có**, cùng chủ sở hữu và hạn xác nhận.
- [ ] Mỗi giai đoạn có đầu ra, người chịu trách nhiệm và điều kiện tiếp tục/dừng.
- [ ] Giờ công, năng lực tuần, thời gian chờ và chi phí được ghi **riêng**.
- [ ] Dự phòng có căn cứ và không được tính hai lần.
- [ ] Có phương án nếu không thể phân tích phễu, kiểm định hoặc dự báo.
- [ ] Quy tắc cập nhật ước lượng và người phê duyệt thay đổi đã được thống nhất.

## 12. Tự thực hành

**Bài 1 — Chọn bước đi:** Nhóm kinh doanh muốn dự báo nhu cầu đặt thuê ba tháng tới, nhưng chỉ có hai tuần lịch sử giao dịch và chưa có dữ liệu kỳ lễ. Hãy xác định bước khả thi ngay, bước phải hoãn và điều kiện cần trước khi dự báo.

**Bài 2 — Tính nguồn lực:** Với bảng giờ công cơ sở, nếu phê duyệt riêng giai đoạn 0 và 1, cần bao nhiêu giờ theo vai trò và tổng giờ? Có thể quy đổi tổng giờ thành thời gian lịch chính xác không?

**Bài 3 — Ước lượng thay đổi:** Trong giai đoạn 1 phát hiện phải sửa pipeline ghép sự kiện, ước tính thêm **16 giờ DE** ngoài phạm vi cơ sở. Nếu vẫn áp dụng đơn giá DE giả định 550.000 VND/giờ thì chi phí **tăng thêm trước dự phòng** bao nhiêu? Cần làm gì trước khi đưa công việc mới vào kế hoạch?

**Bài 4 — Nhận diện kết luận vượt dữ liệu:** Một báo cáo tìm thấy kênh A có tỷ lệ đặt thuê cao hơn kênh B và khuyến nghị chuyển toàn bộ ngân sách sang A. Hãy nêu tối thiểu ba thông tin/bằng chứng còn thiếu để xem quyết định này có hợp lý không.

### Đáp án gợi ý

- **Bài 1:** Có thể kiểm kê và mô tả hai tuần hiện có, kiểm tra chất lượng và ghi nhận nhu cầu dữ liệu. Cần thu thập lịch sử đủ dài để đánh giá xu hướng/mùa vụ, chọn mô hình cơ sở, đánh giá theo thời gian trước khi trình bày dự báo có độ tin cậy; chưa có cơ sở hứa dự báo ba tháng tốt.
- **Bài 2:** BA 10 giờ, DA 12 giờ, DE 14 giờ, DS 0 giờ; **tổng 36 giờ công**. Không suy ra ngày lịch nếu chưa biết năng lực và phụ thuộc của các vai trò.
- **Bài 3:** \(16\times550\,000=8\,800\,000\) VND trước dự phòng. Cần mô tả lỗi, kiểm tra phạm vi sửa, cập nhật giờ/chi phí/lịch, xin người có quyền chấp thuận thay đổi trước khi mở rộng.
- **Bài 4:** Cần chi phí để có mỗi lượt/kết quả, quy mô mẫu và độ bất định, cơ cấu người dùng/kênh, khả năng mở rộng lưu lượng, tác động nhân quả của phân bổ ngân sách, các chỉ số lợi nhuận và rủi ro liên quan.

## Ghi nhớ

**Ước lượng khi chưa có đủ dữ liệu là quản lý mức độ không chắc chắn theo từng quyết định.** Hãy bắt đầu bằng việc xác định câu hỏi và bằng chứng tối thiểu, ước lượng theo gói việc và vai trò, lập lịch theo năng lực và phụ thuộc, rồi dùng các cổng khả thi để quyết định có tiếp tục, giảm phạm vi hay bổ sung dữ liệu.

Đối với DATA_ANALYTICS, bản kế hoạch tốt không chỉ cho biết **“mất bao lâu và bao nhiêu tiền”**, mà còn chỉ rõ **“với dữ liệu nào ta có thể kết luận điều gì, và khi điều kiện không đạt thì phải làm gì tiếp theo”**.
