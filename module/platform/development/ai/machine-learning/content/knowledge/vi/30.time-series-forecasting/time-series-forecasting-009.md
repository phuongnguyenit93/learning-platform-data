# Xử lý thiếu dữ liệu, ngoại lệ và thay đổi chế độ theo thời gian

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với chuỗi thời gian, chất lượng mô hình phụ thuộc nhiều vào cách xử lý khoảng trống, giá trị bất thường và những thay đổi trong quá trình sinh dữ liệu.

Một giá trị bị thiếu có thể là lỗi cảm biến, nhưng cũng có thể là thời điểm không phát sinh giao dịch. Một giá trị cực lớn có thể là lỗi nhập liệu, nhưng cũng có thể là sự kiện thật cần dự báo. Một chuỗi đột ngột đổi mức có thể là ngoại lệ đơn lẻ, hoặc là dấu hiệu hệ thống đã bước sang chế độ vận hành mới. Xử lý nhầm các trường hợp này có thể làm mất tín hiệu hoặc khiến mô hình học sai.

Bài học này xây dựng quy trình phân biệt ba hiện tượng, chọn cách xử lý theo ngữ cảnh và đánh giá mô hình theo thời gian mà không dùng thông tin tương lai.

Sau bài học, bạn có thể:

1. Phân biệt missing value, khoảng trống thời gian và số 0 có ý nghĩa.
2. Nhận diện cơ chế thiếu dữ liệu và chọn cách điền hoặc giữ thiếu phù hợp.
3. Phân biệt lỗi dữ liệu với ngoại lệ thật; dùng IQR, MAD và rolling statistics để gắn cờ.
4. Quyết định khi nào sửa, loại, giới hạn hoặc giữ giá trị bất thường.
5. Nhận biết level shift, trend change, seasonality change và variance change.
6. Theo dõi thay đổi chế độ bằng rolling diagnostics và phần dư mô hình.
7. Xây dựng pipeline xử lý dữ liệu chuỗi và kiểm tra leakage theo forecast origin.

## 1. Ba hiện tượng cần phân biệt

### 1.1. Giá trị thiếu (missing value)

Một giá trị thiếu có nghĩa là ta không có quan sát tại vị trí được kỳ vọng. Ví dụ cảm biến được lên lịch ghi mỗi giờ nhưng một timestamp không có bản ghi.

Ký hiệu \(y_t\) là giá trị tại thời điểm t. Khi không quan sát được, ta có thể biểu diễn:

\[
y_t=\text{NA}.
\]

NA không đồng nghĩa với 0. Nếu số giao dịch trong một giờ bằng 0, đó có thể là quan sát hợp lệ; nếu không có bản ghi vì hệ thống mất kết nối, đó là missing.

### 1.2. Ngoại lệ (outlier)

Outlier là một quan sát khác biệt đáng kể so với cấu trúc dữ liệu hoặc bối cảnh so sánh. Nó có thể là:

- Lỗi đo lường, nhập liệu hoặc truyền dữ liệu.
- Giá trị hợp lệ nhưng hiếm, ví dụ nhu cầu tăng đột biến trong ngày lễ.
- Một sự kiện mới, ví dụ sự cố máy móc hoặc thay đổi hành vi.

Điểm cực trị không tự động là lỗi. Trước khi thay thế hoặc xóa, cần kiểm tra nguồn dữ liệu, thời điểm, thiết bị, nghiệp vụ và các biến liên quan.

### 1.3. Thay đổi chế độ (regime change)

Regime change là thay đổi có tính kéo dài trong cơ chế sinh dữ liệu, chẳng hạn:

- Mức trung bình tăng sau khi thay đổi giá.
- Xu hướng tăng chuyển thành giảm.
- Mùa vụ hoặc biên độ mùa vụ thay đổi.
- Phương sai tăng sau khi thiết bị xuống cấp.
- Quan hệ giữa target và biến ngoại sinh thay đổi.

Một regime change có thể làm nhiều điểm liên tiếp trông như outlier nếu so với lịch sử cũ. Nếu thay tất cả các điểm đó bằng giá trị cũ, ta sẽ xóa mất thông tin về chế độ mới.

### 1.4. Bảng phân biệt nhanh

| Hiện tượng | Dấu hiệu thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| Missing | Không có giá trị ở thời điểm dự kiến | Không đo được, không phát sinh hay bị mất bản ghi? |
| Outlier | Giá trị đơn lẻ hoặc nhóm nhỏ khác thường | Lỗi dữ liệu, sự kiện thật hay tín hiệu mới? |
| Regime change | Mẫu thay đổi kéo dài | Quá trình nền đã đổi hay chỉ là nhiễu tạm thời? |

Ba hiện tượng có thể xuất hiện cùng lúc. Ví dụ cảm biến mất kết nối trong lúc máy chuyển chế độ; khi kết nối lại, mức đo mới cao hơn trước. Cần phân tích cả khoảng thiếu lẫn sự thay đổi sau đó.

## 2. Cơ chế thiếu dữ liệu trong chuỗi thời gian

### 2.1. Missing hoàn toàn ngẫu nhiên (MCAR)

MCAR (Missing Completely At Random) xảy ra khi xác suất thiếu không phụ thuộc vào giá trị quan sát hoặc biến đã biết. Ví dụ một số bản ghi bị mất do lỗi truyền tải ngẫu nhiên, không liên quan đến nhiệt độ hay trạng thái thiết bị.

Nếu MCAR và tỷ lệ thiếu nhỏ, việc bỏ một số hàng có thể ít gây thiên lệch, nhưng vẫn làm giảm số mẫu và có thể phá vỡ khoảng cách thời gian giữa các quan sát.

### 2.2. Missing ngẫu nhiên có điều kiện (MAR)

MAR (Missing At Random) nghĩa là xác suất thiếu có thể phụ thuộc vào các biến đã quan sát được. Ví dụ thiết bị ở một khu vực có kết nối yếu thường mất dữ liệu hơn, trong khi khu vực đã biết và các biến ngữ cảnh khác có thể giải thích phần nào việc thiếu.

Khi có các biến giải thích phù hợp, có thể dùng mô hình hoặc phân tích phân tầng để xử lý. Cần kiểm tra xem các biến đó có sẵn tại thời điểm dự báo hay không.

### 2.3. Missing không ngẫu nhiên (MNAR)

MNAR (Missing Not At Random) xảy ra khi xác suất thiếu phụ thuộc vào chính giá trị chưa quan sát hoặc cơ chế chưa được đo. Ví dụ cảm biến quá tải nên ngừng ghi đúng lúc nhiệt độ vượt ngưỡng; hoặc khách hàng có giao dịch lớn thường chọn kênh không ghi nhận đầy đủ.

Trong trường hợp này, chỉ nội suy hoặc dùng mô hình trên các giá trị quan sát có thể tạo thiên lệch. Cần điều tra quy trình thu thập, thêm cờ trạng thái hoặc nguồn dữ liệu khác, và ghi rõ giả định.

### 2.4. Thiếu theo đoạn và thiếu theo chu kỳ

Trong chuỗi thời gian, missing thường có cấu trúc:

- Một vài timestamp rời rạc bị mất.
- Mất liên tiếp nhiều giờ hoặc nhiều ngày.
- Chỉ thiếu vào cuối tuần hoặc ca đêm.
- Một cảm biến hoặc nhóm thực thể mất dữ liệu thường xuyên hơn.
- Dữ liệu bị ngắt sau một mốc triển khai.

Tỷ lệ missing tổng thể có thể che giấu các đoạn thiếu quan trọng. Nên xem tỷ lệ theo thời gian, entity, giờ trong ngày và trạng thái hệ thống.

## 3. Kiểm tra tần suất và khoảng trống thời gian

### 3.1. Chuẩn hóa chỉ số thời gian

Trước khi tính missing, hãy:

1. Chuyển timestamp về kiểu thời gian nhất quán.
2. Xác định múi giờ và cách xử lý daylight saving nếu có.
3. Sắp xếp theo entity và timestamp.
4. Xử lý bản ghi trùng theo quy tắc nghiệp vụ.
5. Xác định tần suất dự kiến: phút, giờ, ngày, tuần hoặc tháng.
6. Tạo lưới thời gian dự kiến để nhìn thấy timestamp bị thiếu.

Không được suy ra tần suất chỉ từ hai timestamp đầu. Hãy kiểm tra lịch thu thập và phân phối khoảng cách thời gian thực tế.

### 3.2. Reindex hoặc resample

Với chuỗi dự kiến đều nhịp, có thể tạo index đầy đủ bằng phương thức asfreq của pandas. Phương thức này đặt lại lưới thời gian và tạo NA ở vị trí không có bản ghi. Resample nhóm các quan sát trong từng khoảng rồi áp dụng phép tổng hợp như sum, mean hoặc last.

Chọn đúng phép tổng hợp:

- Lượng bán/giao dịch: thường dùng tổng.
- Nhiệt độ hoặc áp suất: có thể dùng mean, median, min/max tùy mục tiêu.
- Trạng thái thiết bị: có thể dùng giá trị cuối cùng hoặc thời lượng ở từng trạng thái.
- Giá tại thời điểm đóng cửa: dùng giá trị cuối theo quy tắc thị trường.

### 3.3. Phân biệt không có sự kiện với không có dữ liệu

Với dữ liệu sự kiện, một giờ không có giao dịch có thể là số 0 hợp lệ. Nhưng nếu hệ thống ghi log bị dừng trong giờ đó, số 0 sẽ gây hiểu sai.

Hãy giữ thêm thông tin về khả năng quan sát:

- observed: có bản ghi đo được.
- system_online: hệ thống có hoạt động.
- event_count: số sự kiện thực sự xảy ra.
- missing_reason: nguyên nhân thiếu nếu có.

Không nên biến mọi timestamp vắng mặt thành zero trước khi hiểu cách dữ liệu được thu thập.

### 3.4. Đo lường missing

Tỷ lệ thiếu:

\[
missing\_rate=\frac{\text{số vị trí thiếu}}{\text{tổng số vị trí kỳ vọng}}.
\]

Ngoài tỷ lệ tổng, hãy đo:

- Độ dài đoạn thiếu liên tiếp lớn nhất.
- Số đoạn thiếu.
- Tỷ lệ thiếu theo entity hoặc giai đoạn.
- Tỷ lệ thiếu theo giờ/ngày/ca vận hành.

Một chuỗi thiếu 2% rải rác có thể dễ xử lý hơn chuỗi thiếu 2% nhưng tập trung thành một tuần liên tục.

## 4. Chiến lược xử lý missing

### 4.1. Giữ nguyên missing

Không phải lúc nào cũng cần điền. Có thể:

- Loại mẫu huấn luyện có target bị thiếu nếu không có nhãn đáng tin cậy.
- Dùng mô hình hỗ trợ missing ở feature nếu cách xử lý được kiểm soát.
- Thêm cờ missing để mô hình học rằng việc thiếu có thông tin.
- Chỉ đánh giá trên các thời điểm có target thực sự quan sát được.

Không nên tự tạo nhãn target bằng nội suy rồi coi như ground truth khi tính MAE/RMSE.

### 4.2. Forward fill

Forward fill dùng giá trị quan sát gần nhất trong quá khứ:

\[
\tilde y_t=y_{t-1}
\]

cho vị trí bị thiếu, hoặc tiếp tục dùng giá trị đã điền gần nhất.

Phù hợp hơn với biến trạng thái có tính giữ nguyên cho đến khi có sự kiện mới, ví dụ trạng thái bật/tắt hoặc mức tồn kho đã biết nếu không có giao dịch thay đổi. Không phù hợp mặc định cho nhiệt độ, tốc độ hoặc doanh thu liên tục vì nó tạo đoạn phẳng giả.

Nên giới hạn số bước fill liên tiếp. Nếu mất dữ liệu quá lâu, giữ NA hoặc gắn cờ thay vì kéo dài một giá trị cũ vô hạn.

### 4.3. Interpolation tuyến tính hoặc theo thời gian

Nội suy tuyến tính giữa hai điểm quan sát:

\[
\tilde y_t=y_a+\frac{t-a}{b-a}(y_b-y_a),
\qquad a<t<b.
\]

Nội suy theo thời gian sử dụng khoảng cách timestamp thật, hữu ích khi khoảng cách giữa các quan sát không đồng đều. Phương pháp này có thể phù hợp với khoảng trống ngắn của đại lượng biến đổi tương đối liên tục.

Tuy nhiên, nội suy trong một khoảng thường cần cả điểm trước và điểm sau. Đây là cách xử lý hai phía (two-sided). Nó phù hợp cho phân tích lịch sử offline khi cả hai đầu đã quan sát; không phù hợp để giả lập dự báo trực tuyến tại thời điểm nằm giữa khoảng thiếu, vì điểm tương lai khi đó chưa có.

### 4.4. Seasonal imputation

Nếu chuỗi có mùa vụ ổn định, có thể dùng giá trị ở cùng vị trí chu kỳ trước:

\[
\tilde y_t=y_{t-m},
\]

trong đó m là chu kỳ, ví dụ 24 cho cùng giờ ngày trước trên chuỗi theo giờ.

Cách này có thể tốt hơn forward fill khi dữ liệu có mùa vụ rõ. Nhưng nếu chế độ đã thay đổi hoặc mùa vụ không ổn định, giá trị chu kỳ trước có thể sai lệch.

### 4.5. Rolling median hoặc mô hình dự báo

Với khoảng trống ngắn, có thể dùng median/mean của cửa sổ quá khứ, hoặc dự báo bằng mô hình đã fit trên train. Mô hình phức tạp hơn có thể dùng các biến liên quan, nhưng phải kiểm tra:

- Có đủ dữ liệu quan sát để huấn luyện không?
- Các biến giải thích có sẵn tại thời điểm cần điền không?
- Mô hình có được fit chỉ trên dữ liệu quá khứ không?
- Độ bất định của giá trị điền có được lưu lại không?

Giá trị điền là ước lượng, không phải phép đo thật. Hãy giữ cờ missing và tránh làm người dùng nhầm dữ liệu tổng hợp với dữ liệu quan sát.

### 4.6. Kalman filtering và smoothing

Trong mô hình không gian trạng thái, Kalman filter ước lượng trạng thái tại t bằng các quan sát đến t. Đây là cách một phía (causal/online) phù hợp khi hệ thống cần cập nhật theo thời gian.

Kalman smoother có thể dùng cả quan sát trước và sau để ước lượng trạng thái quá khứ; phù hợp phân tích offline nhưng có thể dùng thông tin tương lai. Cần phân biệt filter và smoother khi đánh giá một hệ thống dự báo trực tuyến.

### 4.7. Cờ missing và cơ chế thiếu

Có thể thêm:

\[
is\_missing_t=
\begin{cases}
1 & \text{nếu } y_t \text{ bị thiếu}\\
0 & \text{nếu quan sát được}
\end{cases}
\]

Cờ này giúp mô hình nhận biết quá trình thu thập dữ liệu. Nhưng nếu missing liên quan trực tiếp đến target hoặc trạng thái hệ thống, chỉ thêm cờ không giải quyết được thiên lệch MNAR; vẫn cần điều tra nguyên nhân.

## 5. Nhận diện ngoại lệ trong chuỗi

### 5.1. Ngoại lệ toàn cục và ngoại lệ theo ngữ cảnh

Một giá trị có thể là cực trị toàn cục nhưng bình thường trong một ngữ cảnh. Ví dụ doanh thu ngày lễ cao hơn nhiều ngày thường nhưng lặp lại mỗi năm. Ngược lại, một giá trị không lớn trên toàn bộ dữ liệu vẫn có thể bất thường so với cùng giờ, cùng thứ hoặc cùng thiết bị.

Vì vậy, nên so sánh theo bối cảnh:

- Cùng giờ/ngày trong tuần/mùa.
- Cùng entity hoặc loại thiết bị.
- Cùng chế độ vận hành.
- So với phần dư của mô hình đã tính xu hướng và mùa vụ.

### 5.2. Z-score cổ điển

Z-score:

\[
z_t=\frac{y_t-\mu}{\sigma}.
\]

Nếu phân phối gần chuẩn và ổn định, \(|z_t|\) lớn có thể gợi ý ngoại lệ. Nhưng mean và standard deviation nhạy với chính các giá trị cực trị; xu hướng hoặc mùa vụ cũng làm z-score toàn cục gắn cờ sai.

Không nên áp dụng ngưỡng z-score cố định cho chuỗi có trend hoặc seasonality mạnh trước khi xử lý cấu trúc đó.

### 5.3. IQR

Khoảng tứ phân vị:

\[
IQR=Q_3-Q_1.
\]

Quy tắc thường dùng:

\[
y_t<Q_1-1.5IQR
\quad\text{hoặc}\quad
y_t>Q_3+1.5IQR.
\]

IQR ít nhạy với cực trị hơn mean/std. Tuy nhiên, nếu áp dụng trên toàn chuỗi có mùa vụ, các mùa khác nhau có thể bị trộn; nên cân nhắc nhóm theo ngữ cảnh hoặc dùng cửa sổ trượt.

### 5.4. Median Absolute Deviation (MAD)

MAD là trung vị độ lệch tuyệt đối so với median:

\[
MAD=\operatorname{median}(|y_i-\operatorname{median}(y)|).
\]

Robust z-score:

\[
z_t^{robust}
=\frac{0.6745(y_t-\operatorname{median}(y))}{MAD}.
\]

MAD ít nhạy với một số cực trị hơn standard deviation. Hệ số 0,6745 hiệu chỉnh để robust z-score có thang gần với z-score khi dữ liệu chuẩn. Nếu MAD bằng 0, phép chia không xác định; cần dùng ngưỡng tuyệt đối, cửa sổ khác hoặc quy tắc riêng.

### 5.5. Rolling median và rolling MAD

Với chuỗi thay đổi theo thời gian, có thể tính median/MAD trên cửa sổ quá khứ thay vì một thống kê toàn cục. Khi phát hiện trực tuyến tại t, dùng cửa sổ kết thúc ở t-1:

\[
center_t=\operatorname{median}(y_{t-w},\ldots,y_{t-1}).
\]

Sau đó so sánh \(y_t\) với center và MAD của cửa sổ. Cách này thích ứng cục bộ nhưng có thể gắn cờ nhiều điểm liên tiếp khi có regime shift. Một cụm cảnh báo kéo dài cần được xem như khả năng thay đổi chế độ, không chỉ là nhiều lỗi riêng lẻ.

### 5.6. Ngoại lệ trên phần dư

Nếu chuỗi có xu hướng và mùa vụ, có thể fit mô hình nền rồi phát hiện ngoại lệ trên residual:

\[
e_t=y_t-\hat y_t.
\]

Residual đã loại bớt cấu trúc được mô hình giải thích. Một điểm residual lớn có thể là sự kiện bất thường hoặc dấu hiệu mô hình thiếu thành phần. Với phân rã STL robust, thành phần residual có thể hỗ trợ gắn cờ điểm lệch khỏi trend/seasonal pattern.

Không được dùng mô hình fit trên toàn bộ chuỗi để tuyên bố hiệu năng phát hiện trực tuyến trong quá khứ; đánh giá phải mô phỏng thông tin có sẵn tại từng thời điểm.

## 6. Xác minh và xử lý ngoại lệ

### 6.1. Xác minh trước khi thay đổi

Với mỗi điểm bị gắn cờ, kiểm tra:

1. Đơn vị đo và giới hạn vật lý.
2. Log thiết bị, trạng thái kết nối và lần hiệu chuẩn.
3. Bản ghi gốc và bước biến đổi dữ liệu.
4. Các biến liên quan cùng thời điểm.
5. Lịch vận hành, sự kiện, ngày lễ hoặc chiến dịch.
6. Các điểm lân cận trước và sau.

Một điểm bị gắn cờ chỉ là ứng viên điều tra. Không xóa chỉ vì thuật toán đánh dấu.

### 6.2. Sửa lỗi đã xác nhận

Nếu có nguồn đáng tin cậy xác nhận lỗi, có thể sửa từ nguồn gốc hoặc thay bằng missing để xử lý theo chính sách missing. Cần lưu:

- Giá trị gốc.
- Giá trị đã sửa hoặc trạng thái thay thế.
- Lý do và nguồn xác nhận.
- Thời điểm và quy tắc sửa.

Không nên âm thầm ghi đè dữ liệu gốc vì sẽ mất khả năng kiểm toán.

### 6.3. Giữ ngoại lệ thật

Nếu điểm cực trị là sự kiện thật, hãy giữ nó nếu mục tiêu dự báo cần phản ánh sự kiện đó. Có thể bổ sung:

- Cờ sự kiện hoặc loại sự kiện.
- Biến ngoại sinh như ngày lễ, chiến dịch, thời tiết.
- Đặc trưng khoảng cách tới sự kiện.
- Mô hình robust hoặc phân phối sai số phù hợp hơn.

Nếu sự kiện hiếm nhưng có ý nghĩa, việc xóa nó có thể làm mô hình đánh giá thấp rủi ro trong tương lai.

### 6.4. Winsorization và clipping

Winsorization giới hạn các giá trị vượt ngưỡng về một phân vị hoặc giới hạn đã chọn. Ví dụ, giá trị cao hơn ngưỡng trên được thay bằng chính ngưỡng trên.

Phương pháp này giảm ảnh hưởng của cực trị nhưng làm thay đổi dữ liệu. Ngưỡng phải được xác định từ train hoặc quy tắc nghiệp vụ đã biết trước, sau đó áp dụng nhất quán cho validation/test. Không tính phân vị từ toàn bộ chuỗi rồi dùng để biến đổi train.

Không clipping các sự kiện thật chỉ để metric đẹp hơn. Nếu cực trị là target cần dự báo, clipping có thể khiến mô hình không học được chính sự kiện quan trọng.

### 6.5. Robust scaling và robust loss

RobustScaler dùng median và IQR để scale đặc trưng, giảm ảnh hưởng của các giá trị cực trị so với StandardScaler. Robust loss như Huber loss làm giảm trọng số tương đối của sai số rất lớn trong một số bài toán hồi quy.

Các phương pháp robust không thay thế xác minh dữ liệu. Chúng thay đổi mức ảnh hưởng của quan sát, nhưng không cho biết quan sát đó là lỗi hay tín hiệu thực.

## 7. Nhận diện thay đổi chế độ

### 7.1. Các dạng thay đổi

- **Level shift:** mức trung bình đột ngột chuyển sang cao/thấp hơn.
- **Trend change:** độ dốc hoặc hướng xu hướng thay đổi.
- **Seasonality change:** chu kỳ, pha hoặc biên độ mùa vụ thay đổi.
- **Variance change:** mức dao động tăng hoặc giảm.
- **Relationship change:** quan hệ giữa target và biến ngoại sinh thay đổi.

Ví dụ, một cửa hàng mở rộng diện tích có thể tạo level shift; chiến dịch kéo dài có thể làm trend đổi; thiết bị cũ có thể tạo variance change; chính sách giá mới có thể thay đổi quan hệ giữa giá và nhu cầu.

### 7.2. Rolling statistics

Theo dõi rolling mean và rolling variance để phát hiện thay đổi:

\[
\bar y_t^{(w)}=\frac{1}{w}\sum_{i=0}^{w-1}y_{t-i}.
\]

Nếu rolling mean lệch bền vững khỏi mức nền, có thể có level shift. Nếu rolling standard deviation tăng kéo dài, có thể có variance shift.

Rolling statistics có độ trễ và phụ thuộc window size. Cửa sổ ngắn phản ứng nhanh nhưng nhạy với nhiễu; cửa sổ dài ổn định hơn nhưng phát hiện chậm.

### 7.3. CUSUM

CUSUM tích lũy sai lệch theo một hướng để phát hiện thay đổi nhỏ nhưng kéo dài. Một dạng đơn giản:

\[
S_t=\max(0,S_{t-1}+e_t-k),
\]

trong đó \(e_t\) là sai lệch so với mức tham chiếu và k là allowance để bỏ qua dao động nhỏ. Khi \(S_t\) vượt ngưỡng h, hệ thống phát cảnh báo tăng mức.

Có thể xây dựng CUSUM hai phía để phát hiện cả tăng và giảm. k và h phải được hiệu chỉnh trên giai đoạn nền; ngưỡng quá thấp tạo nhiều cảnh báo giả, quá cao làm phát hiện muộn.

### 7.4. Change-point detection

Change-point detection tìm các mốc mà tham số thống kê hoặc cấu trúc chuỗi thay đổi. Có thể tìm thay đổi về mean, variance, slope hoặc phân phối.

Một số phương pháp phân đoạn tối ưu hóa tổng chi phí trong các đoạn, ví dụ PELT; một số phương pháp trực tuyến cập nhật bằng chứng khi dữ liệu mới đến. Phát hiện offline có thể dùng cả chuỗi để tìm mốc, còn hệ thống online chỉ được dùng dữ liệu đã đến.

Không phải mọi mốc thống kê đều là thay đổi nghiệp vụ. Cần đối chiếu với log triển khai, lịch bảo trì, chính sách và sự kiện bên ngoài.

### 7.5. Theo dõi phần dư và drift

Nếu mô hình dự báo tốt trên giai đoạn đầu nhưng residual tăng có hệ thống ở giai đoạn sau, có thể xảy ra:

- Regime change.
- Covariate drift: phân phối feature thay đổi.
- Concept drift: quan hệ giữa feature và target thay đổi.
- Lỗi pipeline hoặc thay đổi định nghĩa dữ liệu.

Theo dõi MAE/RMSE theo cửa sổ thời gian, trung bình residual, phân phối residual và hiệu năng theo entity. Không chỉ theo dõi metric tổng vì nó có thể che giấu một nhóm bị suy giảm mạnh.

## 8. Xử lý sau khi phát hiện regime change

### 8.1. Kiểm tra nguyên nhân

Khi có cảnh báo, hãy xác minh mốc thay đổi bằng:

- Log triển khai phần mềm, thiết bị và quy trình.
- Thay đổi chính sách, giá hoặc chiến dịch.
- Thay đổi nguồn dữ liệu, đơn vị hoặc cách tổng hợp.
- Sự kiện bên ngoài như thời tiết, ngày lễ hoặc biến động thị trường.

Nếu thay đổi đến từ lỗi pipeline, sửa pipeline trước khi huấn luyện lại.

### 8.2. Cửa sổ huấn luyện trượt

Dùng chỉ dữ liệu gần đây để huấn luyện lại có thể giúp mô hình thích nghi với chế độ mới. Nhưng cửa sổ quá ngắn làm giảm dữ liệu và có thể bỏ mất mùa vụ dài. Chọn độ dài theo chu kỳ, tốc độ drift và validation.

### 8.3. Trọng số giảm dần theo thời gian

Có thể giảm trọng số các quan sát cũ để mô hình chú ý hơn đến dữ liệu gần hiện tại. Cách này hữu ích khi thay đổi từ từ, nhưng không giải quyết hoàn toàn thay đổi đột ngột hoặc dữ liệu cũ chứa mùa vụ cần thiết.

### 8.4. Biến chỉ báo chế độ hoặc mô hình riêng

Nếu có mốc can thiệp đã biết, có thể thêm biến chỉ báo trước/sau can thiệp hoặc mô hình hóa mức thay đổi. Nếu các chế độ khác nhau rõ và có đủ dữ liệu, có thể huấn luyện mô hình riêng cho từng chế độ hoặc dùng mô hình trạng thái ẩn.

Không tạo nhãn regime từ thông tin tương lai rồi dùng như feature cho dự báo quá khứ. Nhãn chế độ chỉ được dùng nếu có thể xác định tại forecast origin hoặc được ước lượng bằng quy trình online.

### 8.5. Giữ lịch sử và so sánh mô hình

Không xóa dữ liệu cũ chỉ vì chế độ đã đổi. Lịch sử có thể hữu ích nếu chế độ cũ quay lại, ví dụ mùa vụ năm hoặc chu kỳ kinh doanh. Có thể so sánh:

- Fit toàn bộ lịch sử.
- Fit cửa sổ gần đây.
- Fit có trọng số thời gian.
- Fit có biến chỉ báo can thiệp.

Chọn bằng backtesting theo thời gian, không chọn chỉ vì mô hình mới khớp tốt đoạn vừa thay đổi.

## 9. Ví dụ Python: kiểm tra missing và gắn cờ outlier

### 9.1. Tạo chuỗi cảm biến có khoảng trống và spike

Ví dụ mô phỏng chuỗi nhiệt độ theo giờ. Ta thêm một số giá trị thiếu và spike để minh họa quy trình; trong dữ liệu thật, nguyên nhân phải được xác minh từ nguồn.

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(17)
index = pd.date_range(
    "2026-01-01",
    periods=24 * 30,
    freq="h",
)
t = np.arange(len(index))

values = (
    22
    + 3 * np.sin(2 * np.pi * t / 24)
    + 0.015 * t
    + rng.normal(0, 0.35, len(t))
)
sensor = pd.Series(values, index=index, name="temperature")

# Giả lập một số spike để minh họa phát hiện ứng viên.
spike_positions = rng.choice(
    np.arange(48, len(sensor) - 48),
    size=5,
    replace=False,
)
sensor.iloc[spike_positions] += rng.choice(
    [-10, 10], size=len(spike_positions)
)

# Giả lập các timestamp bị mất hẳn khỏi bản ghi.
available_positions = np.setdiff1d(
    np.arange(len(sensor)),
    spike_positions,
)
missing_positions = rng.choice(
    available_positions,
    size=18,
    replace=False,
)
missing_timestamps = sensor.index[missing_positions]
sensor = sensor.drop(index=missing_timestamps).asfreq("h")
missing_rate = sensor.isna().mean()
print("Missing rate:", round(missing_rate, 4))
```

### 9.2. Tính robust score từ cửa sổ quá khứ

Ta dùng rolling median và rolling MAD chỉ từ các quan sát trước thời điểm hiện tại. Điều này phù hợp hơn với cảnh báo online so với thống kê tính trên toàn bộ chuỗi:

```python
past = sensor.shift(1)
window = 24

rolling_median = past.rolling(
    window=window,
    min_periods=12,
).median()

rolling_mad = past.rolling(
    window=window,
    min_periods=12,
).apply(
    lambda values: np.median(
        np.abs(values - np.median(values))
    ),
    raw=True,
)

scale = (rolling_mad * 1.4826).replace(0, np.nan)
robust_score = (sensor - rolling_median) / scale
outlier_flag = robust_score.abs() > 4.5

review = pd.DataFrame({
    "value": sensor,
    "rolling_median": rolling_median,
    "robust_score": robust_score,
    "outlier_candidate": outlier_flag,
})

print(review.loc[review["outlier_candidate"]].head(10))
```

Hệ số 1,4826 là nghịch đảo xấp xỉ của 0,6745 trong robust z-score. Ngưỡng 4,5 chỉ là ví dụ, không phải quy tắc phổ quát. Khi rolling MAD bằng 0, score trở thành NA; cần xử lý trường hợp này theo độ phân giải cảm biến hoặc ngưỡng nghiệp vụ.

Nếu nhiều điểm liên tiếp bị gắn cờ, hãy kiểm tra regime shift trước khi thay chúng bằng missing. Một thay đổi mức kéo dài có thể là chế độ mới, không phải một loạt spike độc lập.

### 9.3. Tạo hai phiên bản điền thiếu cho hai mục đích

Nội suy theo thời gian dùng cả hai phía của khoảng trống và phù hợp cho phân tích offline khi cả hai đầu đã có. Forward fill chỉ dùng giá trị trước đó và có thể phù hợp với biến trạng thái:

```python
# Chỉ mask các spike đã được xác minh là lỗi đo.
confirmed_bad = outlier_flag  # Trong ví dụ, giả định đã được xác minh.
clean_with_gaps = sensor.mask(confirmed_bad)

# Offline: nội suy khoảng trống ngắn, có cả điểm trước và sau.
offline_interpolated = clean_with_gaps.interpolate(
    method="time",
    limit=2,
    limit_area="inside",
)

# Online: chỉ dùng quá khứ; chỉ phù hợp nếu biến có tính giữ trạng thái.
online_filled = clean_with_gaps.ffill(limit=2)

quality = pd.DataFrame({
    "raw": sensor,
    "offline_interpolated": offline_interpolated,
    "online_forward_filled": online_filled,
    "was_missing": sensor.isna(),
    "was_flagged": confirmed_bad,
})
```

Trong dữ liệu thật, không gán confirmed_bad bằng outlier_flag nếu chưa kiểm tra. Cờ thuật toán chỉ tạo danh sách cần xem xét. Với nhiệt độ liên tục, forward fill có thể tạo đoạn phẳng không thực tế; chỉ dùng nếu phù hợp với đặc tính biến và độ dài gap.

## 10. Ví dụ theo dõi thay đổi chế độ

### 10.1. Rolling mean và rolling standard deviation

Một cách đơn giản để quan sát thay đổi là so sánh thống kê cửa sổ gần đây với mức nền. Trong ứng dụng online, baseline nên được ước lượng từ giai đoạn tham chiếu đã xác nhận:

```python
reference = clean_with_gaps.iloc[:24 * 14]
monitor = clean_with_gaps.iloc[24 * 14:]

baseline_mean = reference.mean()
baseline_std = reference.std()

rolling_mean = monitor.rolling(
    window=24,
    min_periods=18,
).mean()
rolling_std = monitor.rolling(
    window=24,
    min_periods=18,
).std()

mean_shift_score = (
    rolling_mean - baseline_mean
) / baseline_std

variance_ratio = rolling_std / baseline_std

monitoring = pd.DataFrame({
    "rolling_mean": rolling_mean,
    "mean_shift_score": mean_shift_score,
    "rolling_std": rolling_std,
    "variance_ratio": variance_ratio,
})
print(monitoring.tail())
```

Đây là tín hiệu giám sát mô tả, chưa phải kiểm định change point hoàn chỉnh. Ngưỡng cần được hiệu chỉnh trên dữ liệu nền, xét mùa vụ và tỷ lệ cảnh báo giả. Nếu baseline có mùa vụ ngày, nên so sánh theo cùng giờ hoặc loại thành phần mùa vụ trước.

### 10.2. CUSUM hai phía ở mức khái niệm

Đặt \(e_t\) là sai lệch so với mức nền đã chuẩn hóa. Có thể theo dõi hai tổng tích lũy:

\[
S_t^+=\max(0,S_{t-1}^+ + e_t-k),
\]

\[
S_t^-=\max(0,S_{t-1}^- - e_t-k).
\]

Nếu \(S_t^+\) vượt h, có tín hiệu dịch chuyển tăng; nếu \(S_t^-\) vượt h, có tín hiệu dịch chuyển giảm. Tham số k và h cần hiệu chỉnh theo mức nhiễu và chi phí cảnh báo.

CUSUM tích lũy bằng chứng qua nhiều bước nên có thể phát hiện thay đổi nhỏ kéo dài mà một ngưỡng đơn điểm bỏ qua.

## 11. Đưa xử lý dữ liệu vào quy trình học máy

### 11.1. Tách dữ liệu theo thời gian trước khi fit preprocessing

Khi mục tiêu là dự báo tương lai:

\[
Train \prec Validation \prec Test.
\]

Các ngưỡng outlier, median/IQR để scale, mô hình imputation và các tham số học từ dữ liệu phải được xác định trên train hoặc dữ liệu quá khứ tại forecast origin. Sau đó mới áp dụng cho validation/test.

Nếu dùng toàn bộ chuỗi để tính median, MAD, quantile hoặc điểm change point rồi biến đổi train, thông tin tương lai có thể lọt vào quá trình huấn luyện.

### 11.2. Xử lý target và feature khác nhau

- Feature bị thiếu: có thể impute bằng phương pháp phù hợp, thêm missing indicator và fit imputer trên train.
- Target bị thiếu: thường không dùng mẫu đó để tính loss hoặc metric; không tự tạo nhãn rồi coi là quan sát thật.
- Target outlier đã xác nhận là lỗi: sửa từ nguồn hoặc loại mẫu theo chính sách được ghi lại.
- Target outlier là sự kiện thật: giữ lại, gắn cờ hoặc mô hình hóa sự kiện.

Không dùng cùng một quy tắc cho mọi cột. Missing ở biến thời tiết, trạng thái thiết bị và doanh thu có ý nghĩa khác nhau.

### 11.3. Pipeline theo từng entity

Với dữ liệu nhiều cửa hàng hoặc cảm biến, mọi thao tác thời gian như shift, rolling, interpolation và phát hiện regime cần nhóm theo entity. Không để dữ liệu của entity này điền vào khoảng thiếu của entity khác.

Nếu mục tiêu là dự báo cho entity mới, phải giữ entity đó trong test. Nếu mục tiêu là dự báo tương lai cho entity đã biết, chia theo thời gian trong từng entity.

### 11.4. Backtesting và phân tích sai số

Dùng rolling-origin evaluation để mô phỏng quá trình:

1. Fit trên dữ liệu quá khứ.
2. Xử lý missing/outlier bằng quy tắc chỉ dùng thông tin đã biết.
3. Dự báo giai đoạn kế tiếp.
4. Đo MAE/RMSE và tỷ lệ cảnh báo dữ liệu lỗi.
5. Mở rộng hoặc trượt cửa sổ train rồi lặp lại.

Theo dõi riêng hiệu năng trước/sau change point, theo entity và theo độ dài gap. Một mô hình có metric tổng tốt nhưng thất bại sau regime change có thể không phù hợp triển khai.

### 11.5. Lưu dấu vết chất lượng dữ liệu

Nên lưu cùng dữ liệu đã xử lý:

- Giá trị gốc và giá trị sau xử lý.
- Cờ missing, cờ outlier, cờ imputed.
- Phương pháp và tham số đã dùng.
- Thời điểm fit ngưỡng/imputer.
- Mốc regime được phát hiện và mức tin cậy.
- Lý do chuyên gia xác nhận hoặc loại cảnh báo.

Việc này giúp kiểm toán, tái lập kết quả và phát hiện khi quy trình xử lý thay đổi.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Coi missing là zero | Tạo mức thấp giả | Xác định zero có ý nghĩa hay không |
| Nội suy mọi khoảng trống | Làm mượt mất biến động hoặc dùng tương lai | Chọn theo loại biến, độ dài gap và forecast origin |
| Forward fill vô hạn | Kéo dài trạng thái cũ qua đoạn mất dữ liệu dài | Đặt limit và giữ cờ missing |
| Xóa mọi outlier | Mất sự kiện thật hoặc regime mới | Xác minh trước khi sửa/xóa |
| Dùng z-score toàn cục cho chuỗi mùa vụ | Gắn cờ sai theo mùa | So sánh theo ngữ cảnh hoặc residual |
| Dùng ngưỡng tính trên cả test | Leakage | Fit ngưỡng trên train/quá khứ |
| Coi nhiều spike liên tiếp là lỗi độc lập | Xóa mất level shift | Kiểm tra change point |
| Điền target rồi đánh giá như thật | Metric sai lệch | Chỉ đánh giá target quan sát được |
| Trộn entity khi rolling | Dùng lịch sử của đối tượng khác | Group theo entity |
| Dùng nhãn regime tương lai cho feature quá khứ | Leakage | Chỉ dùng regime biết được tại forecast origin |
| Chỉ theo dõi metric tổng | Che giấu drift theo nhóm/giai đoạn | Báo cáo theo thời gian và entity |

## 13. Bài tập tự luyện

**Bài 1 — Missing hay zero?** Một cửa hàng không có giao dịch trong một giờ. Nêu hai trường hợp khiến giá trị zero hợp lệ và một trường hợp khiến dữ liệu thực sự bị thiếu.

**Bài 2 — Cơ chế missing.** Cảm biến thường ngừng ghi khi nhiệt độ vượt ngưỡng cao. Cơ chế này gần với MCAR, MAR hay MNAR? Giải thích.

**Bài 3 — Forward fill.** Nêu một loại biến phù hợp hơn với forward fill và một loại biến không nên mặc định dùng forward fill.

**Bài 4 — Interpolation.** Vì sao nội suy tuyến tính giữa hai điểm không phù hợp để mô phỏng dự báo online tại thời điểm nằm giữa khoảng thiếu?

**Bài 5 — Robust z-score.** Median=20, MAD=2 và giá trị quan sát là 29. Tính robust z-score theo công thức 0,6745 và giải thích kết quả.

**Bài 6 — Ngưỡng outlier.** Một cảm biến tạo ra 8 điểm liên tiếp vượt ngưỡng rolling MAD sau một lần nâng cấp firmware. Vì sao cần kiểm tra regime change trước khi mask các điểm này?

**Bài 7 — Xử lý ngoại lệ.** Một spike được xác minh là nhiệt độ thật khi thiết bị quá tải. Nêu hai cách giữ thông tin sự kiện trong pipeline.

**Bài 8 — Leakage.** Một nhóm tính phân vị 99% trên toàn bộ chuỗi rồi clipping train và test. Sai ở đâu?

**Bài 9 — Regime change.** Sau khi thay đổi giá, doanh thu giảm về một mức thấp mới trong nhiều tuần. Nêu cách phân biệt level shift với outlier đơn lẻ.

**Bài 10 — Quy trình.** Đề xuất các bước từ phát hiện missing đến đánh giá mô hình khi dữ liệu có nhiều entity và có thể thay đổi chế độ.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Zero hợp lệ khi cửa hàng hoạt động nhưng không có giao dịch, hoặc khi số lượng sự kiện thực sự bằng 0. Nếu hệ thống/POS mất kết nối và không ghi nhận giao dịch, bản ghi là missing.
2. Gần với MNAR vì xác suất thiếu phụ thuộc vào giá trị nhiệt độ chưa quan sát được tại thời điểm cảm biến ngừng ghi.
3. Forward fill có thể phù hợp với trạng thái bật/tắt hoặc trạng thái cấu hình giữ nguyên đến khi có sự kiện mới; không nên mặc định cho nhiệt độ hoặc doanh thu liên tục.
4. Nội suy cần điểm sau khoảng thiếu, nhưng điểm đó chưa tồn tại ở forecast origin online. Dùng nó sẽ đưa thông tin tương lai vào quá khứ.
5. \(z^{robust}=0{,}6745(29-20)/2\approx3{,}035\). Điểm cao hơn median khoảng ba đơn vị robust-scale; có thể cần xem xét nhưng chưa đủ để kết luận lỗi.
6. Một cụm điểm liên tiếp có thể là mức vận hành mới sau firmware. Mask chúng sẽ xóa tín hiệu thay đổi; cần kiểm tra log và phân phối trước/sau nâng cấp.
7. Giữ giá trị thật và thêm cờ quá tải/sự kiện; hoặc thêm biến ngữ cảnh như trạng thái máy, đồng thời dùng robust loss/đánh giá riêng các sự kiện.
8. Phân vị test đã tham gia quyết định ngưỡng áp dụng cho train. Ngưỡng phải fit trên train rồi áp dụng sang test.
9. Outlier đơn lẻ thường trở về mức nền sau một hoặc vài bước; level shift là thay đổi kéo dài, rolling mean và phần dư có thể tiếp tục lệch. Cần đối chiếu mốc thay đổi giá.
10. Chuẩn hóa timestamp và entity; tạo lưới thời gian; đo missing theo đoạn/nhóm; xác minh zero và missing; chọn imputation theo loại biến và thời điểm; gắn cờ outlier; kiểm tra regime shift; fit preprocessing trên train; backtest theo thời gian và báo cáo sai số theo entity/giai đoạn.

</details>

## 14. Tổng kết

Missing, outlier và regime change là ba hiện tượng khác nhau dù đôi khi xuất hiện cùng nhau. Missing cần được hiểu theo cơ chế MCAR/MAR/MNAR và nguyên nhân thu thập; outlier cần được xác minh là lỗi hay sự kiện thật; regime change là thay đổi kéo dài trong mức, xu hướng, mùa vụ, phương sai hoặc quan hệ giữa các biến.

Forward fill phù hợp hơn với biến trạng thái; interpolation hai phía thường dành cho phân tích offline; seasonal imputation và mô hình trạng thái có thể hữu ích khi có cấu trúc phù hợp. Với outlier, IQR, MAD, rolling robust score và residual diagnostics tạo ứng viên để xem xét, không tự quyết định xóa dữ liệu. Với regime change, rolling statistics, CUSUM, change-point detection và theo dõi residual giúp phát hiện sự thay đổi cần điều tra.

Trong pipeline học máy, hãy tách train/validation/test theo thời gian, fit ngưỡng và bộ điền trên dữ liệu quá khứ, giữ cờ chất lượng và phân biệt target với feature. Đánh giá theo horizon, entity và giai đoạn giúp nhận ra mô hình có còn đáng tin sau khi dữ liệu thay đổi hay không.
