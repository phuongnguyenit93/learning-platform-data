# Phân tích giới hạn của đặc trưng khi miền dữ liệu thay đổi

Trong mô-đun **AI_MACHINE_LEARNING**, đặc trưng được xây dựng để biểu diễn thông tin có ích cho việc tìm kiếm, suy luận hoặc dự đoán. Một đặc trưng có thể rất hữu ích trong dữ liệu huấn luyện nhưng mất tác dụng khi mô hình được đưa sang khu vực, thiết bị, nhóm khách hàng hoặc thời kỳ khác. Nguyên nhân có thể nằm ở cách dữ liệu được thu thập, ý nghĩa của trường dữ liệu, tỷ lệ các nhóm, quan hệ giữa đặc trưng và nhãn, hoặc chính phạm vi mà mô hình cần phục vụ.

Bài thuộc chương **Đặc trưng theo miền**, tập trung vào việc phân tích giới hạn của đặc trưng khi miền dữ liệu thay đổi. Người học sẽ phân biệt các dạng *domain shift*, kiểm tra mức độ đại diện và khả năng chuyển giao của đặc trưng, thiết kế phép đánh giá theo miền, rồi lựa chọn cách xử lý phù hợp. Mục tiêu là xác định rõ **đặc trưng còn đáng tin trong điều kiện nào, giới hạn ở đâu và cần kiểm chứng lại khi nào**.

Các tình huống và số liệu trong bài là giả định để minh họa phương pháp.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Định nghĩa miền nguồn (*source domain*) và miền đích (*target domain*) trong một bài toán học máy.
2. Phân biệt thay đổi phân phối đặc trưng, thay đổi tỷ lệ lớp, thay đổi quan hệ giữa đặc trưng và nhãn, cùng thay đổi do đo lường hoặc định nghĩa dữ liệu.
3. Giải thích vì sao một đặc trưng có tương quan cao với nhãn ở miền nguồn có thể không còn hữu ích ở miền đích.
4. Kiểm tra phạm vi giá trị, độ phủ, mức chồng lấp và khả năng phân biệt hai miền bằng dữ liệu.
5. Thiết kế validation/test phản ánh miền triển khai, thời gian, nhóm thực thể hoặc nguồn thu thập.
6. Chọn cách xử lý như sửa hợp đồng dữ liệu, chuẩn hóa đo lường, thu thập nhãn mới, hiệu chỉnh, tái trọng số hoặc thích nghi miền theo đúng giả định.
7. Xây dựng quy trình giám sát drift và đánh giá lại đặc trưng sau khi triển khai.

## 2. Miền dữ liệu là gì?

Một **miền dữ liệu** là bối cảnh trong đó dữ liệu được tạo ra và được sử dụng. Miền có thể được xác định bởi một hoặc nhiều yếu tố:

- Thời gian: quý trước và quý hiện tại, trước và sau một chiến dịch;
- Địa lý: thành phố, vùng khí hậu, quốc gia;
- Thiết bị hoặc hệ thống: cảm biến, camera, phiên bản firmware, ứng dụng;
- Quy trình nghiệp vụ: cách kiểm tra, phê duyệt, thanh toán hoặc ghi nhận sự kiện;
- Nhóm đối tượng: khách hàng mới, khách hàng lâu năm, bệnh viện hoặc nhà máy;
- Nguồn thu thập: đối tác, kênh bán hàng, hệ thống log hoặc bộ dữ liệu công khai.

Ký hiệu:

- \(P_s(X,Y)\): phân phối dữ liệu ở miền nguồn, nơi mô hình được học;
- \(P_t(X,Y)\): phân phối dữ liệu ở miền đích, nơi mô hình dự kiến được sử dụng;
- \(X\): vectơ đặc trưng;
- \(Y\): nhãn hoặc kết quả cần dự đoán.

Ví dụ, mô hình dự đoán lỗi thiết bị được huấn luyện từ cảm biến ở nhà máy A và dự kiến triển khai ở nhà máy B. Nhà máy B là miền đích. Dù hai nhà máy cùng loại máy, chúng có thể khác về nhiệt độ môi trường, hiệu chuẩn cảm biến, tốc độ vận hành, lịch bảo trì và cách gán nhãn lỗi.

**Domain shift** xảy ra khi một hoặc nhiều thành phần của phân phối dữ liệu ở miền đích khác miền nguồn. Quan sát thấy phân phối \(X\) thay đổi chưa đủ chứng minh mô hình đã giảm hiệu quả. Cần kiểm tra cả nhãn, quan hệ dự đoán và mục tiêu triển khai.

### 2.1. Đặc trưng không chỉ là một cột số

Một đặc trưng có ý nghĩa đầy đủ khi biết:

- Định nghĩa nghiệp vụ;
- Đơn vị đo và hệ quy chiếu;
- Nguồn, thiết bị hoặc quy trình tạo ra;
- Thời điểm và cửa sổ tính toán;
- Quy tắc làm sạch, chuẩn hóa, gộp nhóm;
- Điều kiện mà đặc trưng có thể quan sát được.

Ví dụ, trường `temperature` có thể mang đơn vị Celsius ở nguồn A và Fahrenheit ở nguồn B. Hai cột cùng tên nhưng khác đơn vị không phải cùng một đặc trưng theo nghĩa toán học cho đến khi được chuyển về một quy ước thống nhất.

Tương tự, `monthly_spend` có thể là tổng chi tiêu trong 30 ngày gần nhất ở hệ thống này nhưng là tổng theo tháng dương lịch ở hệ thống khác. Nếu không làm rõ cửa sổ tính toán, việc so sánh phân phối hoặc dùng chung mô hình sẽ gây hiểu nhầm.

## 3. Các dạng thay đổi phân phối thường gặp

### 3.1. Covariate shift – thay đổi phân phối đặc trưng

Trong covariate shift:

\[
P_s(X)\ne P_t(X),
\qquad
P_s(Y\mid X)=P_t(Y\mid X).
\]

Phân phối đặc trưng thay đổi, nhưng quan hệ có điều kiện giữa nhãn và đặc trưng được giả định giữ nguyên.

Ví dụ, mô hình dự đoán nhu cầu giao hàng được huấn luyện trên các ngày thường. Sang mùa cao điểm, số đơn và quãng đường giao tăng, nên phân phối `order_count` và `distance` thay đổi. Nếu quan hệ giữa những đặc trưng này và nhu cầu mục tiêu vẫn giữ nguyên, đây có thể được xem là covariate shift.

Trong điều kiện thích hợp, có thể điều chỉnh bằng trọng số:

\[
w(x)=\frac{p_t(x)}{p_s(x)}.
\]

Các mẫu miền nguồn có đặc trưng giống miền đích được tăng trọng số khi tính mục tiêu huấn luyện. Cách này cần có **độ chồng lấp** giữa hai miền và ước lượng tỷ số mật độ đáng tin cậy. Nếu miền đích chứa vùng đặc trưng chưa từng có ở miền nguồn, không thể khôi phục thông tin chỉ bằng tái trọng số.

### 3.2. Label shift – thay đổi tỷ lệ lớp

Trong label shift:

\[
P_s(Y)\ne P_t(Y),
\qquad
P_s(X\mid Y)=P_t(X\mid Y).
\]

Tỷ lệ các lớp thay đổi, còn phân phối đặc trưng trong từng lớp được giả định giữ nguyên.

Ví dụ, tỷ lệ giao dịch gian lận ở miền nguồn là 1%, nhưng ở một chiến dịch mới tăng lên 4%. Nếu hình dạng đặc trưng của giao dịch gian lận và hợp lệ trong từng lớp không đổi, đây có thể là label shift.

Hệ quả là xác suất dự đoán sau cùng có thể cần hiệu chỉnh theo tỷ lệ lớp mới. Một mô hình có ranking tốt vẫn có thể đưa ra xác suất tuyệt đối không còn calibration ở miền đích.

Với nhãn rời rạc và giả định label shift, posterior có thể được điều chỉnh theo:

\[
P_t(Y=y\mid X=x)
\propto
P_s(Y=y\mid X=x)
\frac{P_t(Y=y)}{P_s(Y=y)}.
\]

Công thức cần xác suất miền nguồn phù hợp và tỷ lệ lớp miền đích được ước lượng đáng tin cậy. Nếu \(P(X\mid Y)\) cũng thay đổi, điều chỉnh prior đơn thuần không đủ.

### 3.3. Concept shift – thay đổi quan hệ giữa đặc trưng và nhãn

Trong concept shift:

\[
P_s(Y\mid X)\ne P_t(Y\mid X).
\]

Cùng một vectơ đặc trưng có thể dẫn đến kết quả khác ở miền đích. Đây là thay đổi quan trọng vì mô hình học quan hệ dự đoán từ miền nguồn có thể không còn đúng.

Ví dụ, một mô hình dự đoán khách hàng rời bỏ dựa vào số lần đăng nhập. Sau khi ứng dụng đổi thiết kế, người dùng có thể ít đăng nhập hơn nhưng vẫn sử dụng dịch vụ qua thông báo và tích hợp nền. Mối liên hệ giữa số lần đăng nhập và rời bỏ đã thay đổi.

Concept shift thường đòi hỏi nhãn mới để kiểm chứng. Chỉ nhìn \(P(X)\) không thể xác định chắc chắn \(P(Y\mid X)\) có thay đổi hay không.

### 3.4. Measurement shift – thay đổi cách đo hoặc ghi nhận

Một biến thể thực tế khác là thay đổi quy trình đo lường:

- Cảm biến mới có độ lệch hoặc độ nhạy khác;
- Đơn vị đo hoặc firmware thay đổi;
- Camera thay đổi độ phân giải, ánh sáng hoặc cân bằng màu;
- Hệ thống nguồn đổi quy tắc làm tròn, mã hóa hoặc chuẩn hóa;
- Quy trình gán nhãn hoặc ngưỡng xác nhận sự kiện thay đổi.

Ví dụ, cảm biến nhiệt độ cũ ghi theo Celsius, cảm biến mới ghi theo Fahrenheit nhưng trường dữ liệu vẫn mang tên `temperature`. Mô hình có thể nhận giá trị cao hơn nhiều và dự đoán sai, dù nhiệt độ vật lý không đổi.

Đây không nhất thiết là thay đổi của hiện tượng thực tế. Trước khi retrain, cần kiểm tra hợp đồng dữ liệu, đơn vị, hiệu chuẩn và lịch sử phiên bản nguồn.

### 3.5. Selection shift và thay đổi quần thể được quan sát

Dữ liệu thu thập có thể chỉ gồm những trường hợp được chọn qua một quy trình. Ví dụ, mô hình y tế chỉ có dữ liệu của bệnh nhân đã được chuyển tới bệnh viện tuyến cuối. Khi triển khai ở phòng khám cộng đồng, quần thể đầu vào khác đáng kể.

Nếu xác suất một đối tượng xuất hiện trong dữ liệu phụ thuộc vào đặc trưng hoặc nhãn, mẫu quan sát có thể không đại diện cho quần thể cần dự đoán. Một đặc trưng có vẻ rất hữu ích trong mẫu đã chọn có thể không còn như vậy ở quần thể triển khai.

Cần mô tả **quần thể mục tiêu** và quy trình chọn mẫu trước khi kết luận mô hình có thể chuyển giao.

### 3.6. Phân biệt các dạng shift

| Dạng thay đổi | Thành phần thay đổi | Thành phần được giả định giữ nguyên | Câu hỏi kiểm tra |
|---|---|---|---|
| Covariate shift | \(P(X)\) | \(P(Y\mid X)\) | Đặc trưng có đổi phân phối nhưng quan hệ dự đoán còn giữ không? |
| Label shift | \(P(Y)\) | \(P(X\mid Y)\) | Tỷ lệ lớp có đổi trong khi hình dạng đặc trưng theo lớp còn tương tự không? |
| Concept shift | \(P(Y\mid X)\) | Không có giả định chung đơn giản | Cùng đặc trưng, xác suất nhãn có thay đổi không? |
| Measurement shift | Cách đo/biểu diễn \(X\) | Có thể hiện tượng thực tế không đổi | Đơn vị, thiết bị, schema và quy trình ghi nhận có đổi không? |
| Selection shift | Cơ chế chọn mẫu | Tùy mô hình | Quần thể được quan sát có còn đại diện cho quần thể triển khai không? |

Các dạng thay đổi có thể cùng xảy ra. Không nên ép mọi khác biệt vào một nhãn duy nhất nếu dữ liệu chưa đủ để xác định.

## 4. Vì sao đặc trưng theo miền có thể mất tác dụng?

Một đặc trưng hữu ích ở miền nguồn có thể dựa trên quy luật ổn định, nhưng cũng có thể chỉ phản ánh tương quan tình cờ trong một giai đoạn.

### 4.1. Tương quan giả (spurious correlation)

Giả sử trong dữ liệu nguồn, sản phẩm lỗi thường được chụp ở dây chuyền số 2. Mô hình học rằng `line_id = 2` là dấu hiệu mạnh của lỗi. Nhưng nguyên nhân thật có thể là dây chuyền số 2 sử dụng camera khác, tạo ảnh có màu nền khác. Khi chuyển sang nhà máy mới, số dây chuyền và camera không còn liên hệ với lỗi; đặc trưng `line_id` mất giá trị.

Mô hình đã học một dấu hiệu dễ nhận biết nhưng không ổn định. Muốn đánh giá, cần kiểm tra feature importance theo miền, kiểm tra điều kiện và thử nghiệm trên nguồn độc lập. Feature importance cao không chứng minh quan hệ nhân quả.

### 4.2. Đặc trưng proxy cho quy trình cũ

Một trường dữ liệu có thể là đại diện gián tiếp cho một quy trình nghiệp vụ. Ví dụ, `days_since_last_login` từng phản ánh mức độ tương tác vì mọi khách hàng đều dùng ứng dụng. Sau khi có kênh web và API, đặc trưng này không còn bao quát hành vi.

Khi một kênh mới xuất hiện, mô hình cần đặc trưng thể hiện hành vi trên các kênh tương đương, hoặc cần xác định lại định nghĩa của “hoạt động”. Không nên chỉ thêm một cột `new_channel` mà không xem xét lại ý nghĩa nhãn và cửa sổ quan sát.

### 4.3. Đặc trưng phụ thuộc thang đo và thiết bị

Các đặc trưng như `sensor_mean`, `vibration_rms`, `image_brightness` hoặc `signal_peak` phụ thuộc thiết bị và cách tiền xử lý. Thay cảm biến, firmware, tốc độ lấy mẫu hoặc thuật toán lọc có thể làm phân phối thay đổi.

Chuẩn hóa z-score theo miền nguồn:

\[
z_s=\frac{x-\mu_s}{\sigma_s}
\]

không tự bảo đảm biểu diễn tương đương ở miền đích. Nếu \(\mu_t,\sigma_t\) khác do hiệu chuẩn, việc dùng thống kê nguồn có thể tạo lệch; dùng thống kê đích cũng có thể che giấu thay đổi thật của quá trình. Cần phân biệt biến động do thiết bị với biến động có ý nghĩa nghiệp vụ trước khi chuẩn hóa lại.

### 4.4. Đặc trưng bị ảnh hưởng bởi chính sách vận hành

Trong các hệ thống có hành động can thiệp, dữ liệu quan sát có thể chịu ảnh hưởng từ quyết định trước đó. Ví dụ, mô hình phát hiện gian lận chặn một giao dịch; vì giao dịch bị chặn, tổn thất không xảy ra. Nếu dùng tổn thất quan sát sau can thiệp làm nhãn trực tiếp, ta có thể kết luận sai rằng giao dịch được cảnh báo không có rủi ro.

Đặc trưng, nhãn và hành động có thể tạo thành vòng phản hồi. Cần lưu chính sách can thiệp, thời điểm hành động và nguồn xác nhận nhãn; nếu cần ước lượng hiệu quả của hành động, phải thiết kế phương pháp đánh giá phù hợp thay vì chỉ học tương quan từ dữ liệu đã bị tác động.

### 4.5. Đặc trưng không còn sẵn có đúng thời điểm

Một đặc trưng có thể tồn tại trong kho dữ liệu nhưng không còn sẵn có khi dự đoán ở miền đích. Ví dụ, một đối tác mới gửi dữ liệu chậm 24 giờ, trong khi mô hình cần dự đoán ngay khi giao dịch phát sinh.

Khi đó, vấn đề không chỉ là phân phối thay đổi mà là **khả dụng đặc trưng**. Cần xác định lại thời điểm dự đoán, cửa sổ dữ liệu, độ trễ cập nhật và phương án khi đặc trưng vắng mặt.

## 5. Giới hạn của từng nhóm đặc trưng

### 5.1. Đặc trưng định danh và danh mục

Các cột như `region`, `device_type`, `product_category`, `merchant_id` có thể mang thông tin hữu ích nhưng nhạy với thay đổi taxonomy.

Rủi ro thường gặp:

- Danh mục mới chưa có trong train;
- Một danh mục bị tách thành nhiều danh mục nhỏ;
- Nhiều giá trị cũ được gộp lại;
- Mã định danh được tái sử dụng;
- Ý nghĩa mã thay đổi giữa các hệ thống;
- Tỷ lệ từng nhóm đổi mạnh.

Cần lưu vocabulary, phiên bản taxonomy, chính sách unknown/rare và theo dõi tỷ lệ danh mục mới. Không coi `merchant_id` hay `customer_id` là đặc trưng ổn định nếu mục tiêu là dự đoán cho thực thể mới.

### 5.2. Đặc trưng thời gian và cửa sổ tổng hợp

Các đặc trưng `count_last_7d`, `spend_last_30d`, `days_since_event` phụ thuộc:

- Múi giờ;
- Mốc cắt cửa sổ;
- Quy tắc loại ngày nghỉ;
- Độ trễ cập nhật;
- Mức độ đầy đủ của lịch sử;
- Thời điểm dữ liệu được chốt.

Nếu miền nguồn tính “30 ngày” theo tháng dương lịch còn miền đích dùng 30 ngày trượt, hai đặc trưng cùng tên không tương đương. Khi chuyển miền, phải giữ lại định nghĩa và tái tạo đúng cách tính, không chỉ khớp tên cột.

### 5.3. Đặc trưng văn bản

Đặc trưng văn bản có thể thay đổi do:

- Ngôn ngữ, phương ngữ, từ lóng;
- Chính sách viết nội dung;
- Mẫu câu, template, chữ viết tắt;
- Vocabulary mới;
- Quy trình tiền xử lý hoặc tokenizer;
- Nguồn nội dung và nhóm người viết.

Một từ khóa từng liên quan tới nhãn có thể trở nên phổ biến ở mọi lớp sau khi chính sách nội dung thay đổi. Cần kiểm tra vocabulary drift, tỷ lệ token ngoài từ điển, độ dài văn bản và hiệu quả theo nguồn/ngôn ngữ.

### 5.4. Đặc trưng ảnh và tín hiệu

Ảnh có thể thay đổi theo camera, ống kính, ánh sáng, góc chụp, độ phân giải, quy trình nén và hậu kỳ. Tín hiệu cảm biến có thể đổi theo tần số lấy mẫu, bộ lọc, vị trí lắp và hiệu chuẩn.

Nếu mô hình học nền ảnh hoặc đặc tính thiết bị thay vì dấu hiệu của đối tượng, hiệu quả có thể giảm khi đổi nguồn. Cần đánh giá trên thiết bị/site chưa xuất hiện trong train nếu đó là mục tiêu triển khai, và ghi rõ pipeline xử lý ảnh/tín hiệu.

### 5.5. Đặc trưng tổng hợp và proxy

Đặc trưng tổng hợp như tỷ lệ, điểm rủi ro, số lần tương tác hoặc thống kê lịch sử có thể phụ thuộc vào nhiều cột nguồn. Nếu một cột đầu vào bị đổi định nghĩa, đặc trưng tổng hợp cũng đổi theo.

Với mỗi đặc trưng tổng hợp, lưu công thức, cửa sổ, phiên bản nguồn và thời điểm khả dụng. Khi thay đổi một thành phần, cần kiểm tra lại toàn bộ đặc trưng dẫn xuất và mô hình phụ thuộc.

## 6. Độ chồng lấp và giới hạn ngoại suy

Một mô hình chỉ học được quy luật từ những vùng mà dữ liệu huấn luyện cung cấp thông tin. Nếu miền đích nằm ngoài phạm vi đó, mô hình phải **ngoại suy**.

Gọi \(S_s\) và \(S_t\) là miền hỗ trợ (support) của phân phối đặc trưng nguồn và đích. Nếu có vùng \(x\) mà:

\[
p_t(x)>0,\qquad p_s(x)=0,
\]

thì miền nguồn không có dữ liệu để cho biết nhãn ở vùng đó. Tái trọng số covariate shift cũng không thể tạo thông tin mới tại vùng không có độ phủ.

Ví dụ, mô hình dự báo tiêu thụ điện được huấn luyện trên nhiệt độ ngoài trời từ 15 đến 38 °C. Nếu miền đích thường xuyên có nhiệt độ 45 °C, mô hình đang hoạt động ngoài vùng dữ liệu đã quan sát. Một đường hồi quy có thể vẫn trả ra con số, nhưng độ tin cậy của kết quả không được bảo đảm.

### 6.1. Kiểm tra miền giá trị và vùng hiếm

Với mỗi đặc trưng, kiểm tra:

- Min/max và phân vị;
- Tỷ lệ ngoài khoảng train;
- Mức độ tập trung ở biên;
- Tỷ lệ missing, zero, sentinel và giá trị bất thường;
- Tổ hợp đặc trưng hiếm hoặc chưa từng xuất hiện;
- Khoảng cách tới các mẫu train hoặc vùng dữ liệu đã học.

Kiểm tra từng cột riêng lẻ chưa đủ. Hai đặc trưng có thể đều nằm trong min/max của train nhưng tổ hợp của chúng lại nằm ở vùng chưa có mẫu. Ví dụ nhiệt độ và độ ẩm riêng rẽ đều phổ biến, nhưng cặp nhiệt độ rất cao cùng độ ẩm rất cao chưa từng xuất hiện trong train.

### 6.2. Vì sao trọng số rất lớn là dấu hiệu nguy hiểm?

Trong covariate shift, trọng số:

\[
w(x)=\frac{p_t(x)}{p_s(x)}
\]

có thể rất lớn khi một vùng đích hiếm trong nguồn. Một số ít mẫu nguồn khi đó chi phối mục tiêu đã tái trọng số, làm phương sai ước lượng tăng mạnh.

Cần kiểm tra phân phối trọng số, tỷ lệ trọng số bị cắt, effective sample size và vùng mà trọng số lớn tập trung. Cắt trọng số có thể giảm phương sai nhưng tạo thêm thiên lệch; phải báo cáo cách chọn ngưỡng và kiểm tra độ nhạy.

## 7. Chẩn đoán đặc trưng thay đổi giữa hai miền

Không nên dựa vào một biểu đồ hoặc một chỉ số duy nhất. Cần kết hợp kiểm tra hợp đồng dữ liệu, thống kê từng đặc trưng, cấu trúc nhiều chiều và nhãn khi có.

### 7.1. Kiểm tra schema và ngữ nghĩa trước

Trước khi so sánh phân phối, xác nhận:

1. Tên và kiểu cột có khớp không?
2. Đơn vị, hệ tọa độ, múi giờ và cách làm tròn có giống nhau không?
3. Giá trị missing và sentinel có cùng quy ước không?
4. Cửa sổ thời gian và thời điểm chốt đặc trưng có giống nhau không?
5. Taxonomy và quy tắc mã hóa danh mục có cùng phiên bản không?
6. Đặc trưng có sẵn tại thời điểm dự đoán ở cả hai miền không?

Nếu schema hoặc ý nghĩa đã khác, cần sửa mapping/contract trước khi dùng thống kê drift để kết luận.

### 7.2. So sánh phân phối đơn biến

| Chỉ số/phương pháp | Dùng cho | Diễn giải và giới hạn |
|---|---|---|
| Histogram/quantile | Số và danh mục | Dễ quan sát nhưng phụ thuộc cách chia bins và quy mô mẫu |
| Mean, median, std, missing rate | Số | Tóm tắt nhanh; có thể bỏ sót thay đổi hình dạng hoặc đuôi |
| KS statistic | Phân phối liên tục | So sánh CDF; nhạy với cỡ mẫu và không cho biết ý nghĩa nghiệp vụ |
| Wasserstein distance | Phân phối có thứ tự/số | Đo khoảng cách vận chuyển theo đơn vị biến; cần chuẩn hóa khi so nhiều thang đo |
| PSI | Phân phối theo bins | Thường dùng theo dõi drift; kết quả phụ thuộc bins và quy ước smoothing |
| Chi-square / Jensen–Shannon | Danh mục hoặc phân phối rời rạc | Cần xử lý danh mục hiếm và số đếm nhỏ cẩn thận |

Các ngưỡng như PSI 0,1 hoặc 0,25 đôi khi được dùng như quy tắc tham khảo trong một số quy trình, nhưng **không phải chuẩn phổ quát**. Mức drift có ý nghĩa còn phụ thuộc cỡ mẫu, biến, rủi ro và metric mục tiêu. Không nên tự động retrain chỉ vì một chỉ số vượt ngưỡng.

### 7.3. Kiểm tra nhiều đặc trưng cùng lúc

Hai miền có thể có phân phối từng đặc trưng gần nhau nhưng quan hệ giữa các đặc trưng khác nhau. Có thể cân nhắc:

- So sánh tương quan/covariance theo miền;
- Kiểm tra các cặp hoặc tổ hợp đặc trưng quan trọng;
- Maximum Mean Discrepancy (MMD);
- Phân loại miền bằng một domain classifier;
- So sánh embedding hoặc khoảng cách trong không gian đặc trưng.

Mỗi phép kiểm tra có giả định và giới hạn riêng. Domain classifier có thể phân biệt miền nhờ một biến vô hại như ID nguồn, hoặc nhờ thay đổi thật sự quan trọng. Cần xem đặc trưng nào đóng góp và đối chiếu nghiệp vụ.

### 7.4. Domain classifier

Gắn nhãn miền nguồn là 0 và miền đích là 1, sau đó huấn luyện một mô hình phân biệt hai miền từ \(X\). Nếu mô hình phân biệt tốt trên dữ liệu đánh giá độc lập, hai miền có khác biệt mà các đặc trưng đầu vào cho phép nhận ra.

- ROC-AUC gần 0,5: mô hình thử nghiệm khó phân biệt hai miền hơn mức ngẫu nhiên.
- ROC-AUC cao hơn đáng kể 0,5: có dấu hiệu hai miền khác nhau trong không gian đặc trưng mà bộ phân loại sử dụng.

AUC gần 0,5 **không chứng minh** hai miền giống nhau hoặc \(P(Y\mid X)\) không đổi. Domain classifier chỉ phát hiện những khác biệt mà kiến trúc, dữ liệu và phép đánh giá của nó có khả năng nhận biết. Phải chia fold phù hợp với nhóm/thời gian để tránh mô hình phân biệt dựa vào bản ghi liên quan.

## 8. Đánh giá đặc trưng có còn dự đoán tốt không?

Thay đổi phân phối \(X\) là tín hiệu để điều tra, nhưng hiệu quả mô hình được xác định bởi kết quả dự đoán so với nhãn và mục tiêu nghiệp vụ.

### 8.1. Đánh giá theo miền có nhãn

Khi có nhãn miền đích đã được xác nhận, báo cáo riêng:

- Số mẫu và số thực thể độc lập;
- Prevalence của nhãn;
- Confusion matrix và metric theo mục tiêu;
- Calibration và chất lượng xác suất;
- Sai số theo phân đoạn và nhóm rủi ro;
- Khoảng tin cậy hoặc khoảng bất định phù hợp.

Nếu chỉ số tổng thể giảm, phân tích xem thay đổi đến từ prevalence, covariate, concept, measurement hay nhãn. Không nên so sánh accuracy đơn lẻ khi tỷ lệ lớp giữa hai miền khác nhau.

### 8.2. Kiểm tra tính ổn định của đặc trưng

Có thể so sánh:

- Dấu và độ lớn hệ số mô hình theo từng miền;
- Feature importance theo miền;
- Hiệu quả khi loại một đặc trưng hoặc nhóm đặc trưng;
- Hiệu quả khi chỉ dùng đặc trưng có định nghĩa ổn định;
- Hiệu quả trên các tổ hợp miền hoặc giai đoạn.

Tuy nhiên, hệ số và feature importance có thể đổi do tương quan giữa các đặc trưng, regularization, phân phối đầu vào hoặc cách mô hình chia nhánh. Chúng là công cụ chẩn đoán, không phải bằng chứng độc lập rằng một đặc trưng có quan hệ nhân quả.

### 8.3. Holdout theo miền

Nếu có nhiều miền, có thể dùng chiến lược *leave-one-domain-out*:

1. Chọn một hoặc nhiều miền để làm test;
2. Huấn luyện trên các miền còn lại;
3. Đánh giá trên miền bị giữ lại;
4. Lặp lại để mỗi miền lần lượt làm test;
5. Báo cáo kết quả từng miền và phân phối hiệu quả giữa các miền.

Cách này giúp kiểm tra khả năng chuyển giao. Nếu miền triển khai là một giai đoạn tương lai, cần thêm temporal split; nếu là một khách hàng/thiết bị mới, cần group holdout. Không được chia ngẫu nhiên bản ghi qua các miền rồi kết luận đã kiểm tra domain generalization.

## 9. Chiến lược xử lý khi miền dữ liệu thay đổi

Không có một giải pháp chung cho mọi dạng shift. Trước tiên cần xác định nguyên nhân, sau đó chọn hành động phù hợp với giả định và dữ liệu có sẵn.

| Tình huống | Hướng xử lý có thể cân nhắc | Điều kiện/giới hạn |
|---|---|---|
| Đơn vị, schema hoặc mapping thay đổi | Sửa hợp đồng dữ liệu, chuyển đổi về quy ước chuẩn | Cần xác nhận ý nghĩa và nguồn; không học bù lỗi mapping bằng mô hình |
| Covariate shift và có overlap | Importance weighting, chọn mẫu đại diện, thu thập thêm dữ liệu miền đích | Quan hệ \(P(Y\mid X)\) phải ổn định; trọng số cần đủ tin cậy |
| Label shift | Ước lượng prior đích và hiệu chỉnh posterior | Cần giả định \(P(X\mid Y)\) ổn định và ma trận phân biệt lớp đủ thông tin |
| Concept shift | Thu thập nhãn mới, cập nhật mô hình, kiểm tra quy trình nghiệp vụ | Không thể giải quyết chỉ bằng thống kê \(X\) không nhãn |
| Measurement shift | Hiệu chuẩn, chuẩn hóa đơn vị, kiểm tra thiết bị và pipeline đo | Chỉ biến đổi khi hiểu quan hệ giữa hai hệ đo |
| Danh mục mới/rare category | Cập nhật taxonomy, bucket unknown, huấn luyện với ví dụ mới | Phải kiểm tra tác động đến schema và mô hình |
| Miền đích chưa có nhãn | Theo dõi drift, đánh giá độ phủ, lấy mẫu gán nhãn ưu tiên | Không thể xác nhận hiệu quả dự đoán chỉ từ drift đầu vào |

### 9.1. Chuẩn hóa hoặc hiệu chuẩn lại

Nếu thay đổi chủ yếu đến từ thang đo hoặc thiết bị, có thể chuẩn hóa đơn vị, hiệu chuẩn cảm biến hoặc tái tạo đặc trưng theo cùng định nghĩa. Nếu thay đổi đến từ tỷ lệ lớp, có thể cân nhắc hiệu chỉnh xác suất khi các giả định label shift phù hợp.

Không nên tự động chuẩn hóa mỗi batch về mean 0, variance 1. Việc này có thể loại bỏ tín hiệu thật như mức nhiệt tăng bất thường, đồng thời làm các mẫu giữa thời điểm không còn so sánh được.

### 9.2. Importance weighting dưới covariate shift

Khi giả định \(P_s(Y\mid X)=P_t(Y\mid X)\) và miền đích nằm trong vùng hỗ trợ của nguồn, có thể tối ưu rủi ro đích bằng:

\[
R_t(f)
=E_{(X,Y)\sim P_t}[L(f(X),Y)]
=E_{(X,Y)\sim P_s}[w(X)L(f(X),Y)],
\]

với \(w(x)=p_t(x)/p_s(x)\).

Trong thực tế, tỷ số mật độ thường khó ước lượng trực tiếp ở không gian nhiều chiều. Domain classifier có thể được dùng để ước lượng tỷ số dưới các điều kiện lấy mẫu và hiệu chỉnh phù hợp, nhưng phải kiểm tra calibration của xác suất miền, overlap và độ lớn trọng số.

Nếu trọng số cực đoan, effective sample size rất thấp hoặc có vùng target không có nguồn, kết quả tái trọng số không đáng tin. Thu thập dữ liệu miền đích có nhãn hoặc thu hẹp phạm vi triển khai có thể là lựa chọn phù hợp hơn.

### 9.3. Domain adaptation và domain generalization

- **Domain adaptation:** sử dụng một phần thông tin từ miền đích (có thể là dữ liệu không nhãn hoặc có nhãn) để điều chỉnh mô hình.
- **Domain generalization:** học từ nhiều miền nguồn để tăng khả năng hoạt động trên miền mới chưa được dùng khi huấn luyện.

Các cách tiếp cận gồm học biểu diễn ít phụ thuộc miền, huấn luyện trên nhiều nguồn, data augmentation theo biến thiên hợp lý hoặc tối ưu mục tiêu robust. Những phương pháp này có thể cải thiện khả năng chuyển giao nhưng không bảo đảm bất biến trong mọi miền. Nếu nhãn hoặc quan hệ mục tiêu thay đổi, ép biểu diễn bất biến có thể xóa cả tín hiệu dự đoán quan trọng.

### 9.4. Thu thập nhãn đích có chủ đích

Nếu nhãn đích đắt, có thể lấy mẫu để gán nhãn theo:

- Nhóm đặc trưng nằm ngoài vùng nguồn;
- Mẫu mà các mô hình bất đồng;
- Nhóm rủi ro cao hoặc hậu quả sai lầm lớn;
- Danh mục mới và nguồn dữ liệu mới;
- Các giai đoạn có drift mạnh.

Active learning hoặc sampling theo rủi ro có thể giúp sử dụng ngân sách nhãn hiệu quả, nhưng mẫu được chọn có thể không đại diện cho toàn miền đích. Khi đánh giá metric tổng thể, cần lưu xác suất chọn mẫu hoặc dùng thiết kế đánh giá độc lập phù hợp.

## 10. Thiết kế đặc trưng bền vững hơn khi chuyển miền

Không có đặc trưng nào bảo đảm bền vững tuyệt đối, nhưng có thể giảm phụ thuộc vào chi tiết riêng của nguồn.

### 10.1. Ưu tiên định nghĩa có ý nghĩa nghiệp vụ

Ví dụ, thay vì dùng mã cảm biến riêng, có thể dùng đại lượng vật lý đã được hiệu chuẩn và có đơn vị thống nhất. Thay vì dùng tên chiến dịch, có thể mô tả đặc điểm hành vi thực sự liên quan tới mục tiêu. Tuy nhiên, đặc trưng có ý nghĩa nghiệp vụ vẫn cần kiểm chứng ở miền mới.

### 10.2. Giữ nguồn gốc và metadata

Lưu metadata về thiết bị, site, phiên bản nguồn và thời điểm có thể giúp chẩn đoán drift. Nhưng metadata cũng có thể trở thành proxy của nhãn hoặc tạo shortcut. Cần quyết định liệu mô hình có được phép dùng nó, và việc sử dụng có phù hợp với phạm vi triển khai hay không.

### 10.3. Phân biệt đặc trưng chuẩn hóa và đặc trưng gốc

Nên giữ khả năng truy nguyên từ đặc trưng dẫn xuất về dữ liệu gốc:

- Giá trị gốc và đơn vị;
- Quy tắc chuyển đổi;
- Thống kê fit từ train;
- Cửa sổ tổng hợp;
- Phiên bản code và schema.

Điều này giúp xác định liệu drift xuất phát từ hiện tượng thực, thiết bị, mapping hay code tiền xử lý.

### 10.4. Tránh shortcut và proxy thiếu ổn định

Kiểm tra xem mô hình có dựa quá nhiều vào:

- ID hoặc mã nguồn;
- Dấu hiệu hậu xử lý;
- Trường chỉ xuất hiện sau nhãn;
- Tên file, thư mục hoặc timestamp;
- Nền ảnh, watermark, template;
- Quy trình ghi nhận đặc thù một địa điểm.

Có thể thử loại bỏ hoặc làm nhiễu một nhóm đặc trưng để đo mức phụ thuộc, nhưng phải đánh giá trên validation phù hợp và hiểu rằng một feature ablation không chứng minh được quan hệ nhân quả.

### 10.5. Thiết kế feature có kiểm tra theo miền

Với mỗi đặc trưng quan trọng, lập bảng:

| Câu hỏi | Nội dung cần xác nhận |
|---|---|
| Ý nghĩa | Đặc trưng đại diện cho hiện tượng hoặc hành vi nào? |
| Nguồn | Hệ thống, thiết bị, quy trình nào tạo ra? |
| Đơn vị/schema | Có thống nhất giữa các miền không? |
| Thời điểm | Có sẵn tại thời điểm dự đoán không? |
| Độ phủ | Miền đích có nằm trong vùng dữ liệu đã học không? |
| Quan hệ với nhãn | Có bằng chứng quan hệ dự đoán giữ ổn định không? |
| Rủi ro proxy | Có thể chỉ phản ánh nguồn, chính sách hoặc quy trình cũ không? |
| Giám sát | Chỉ số nào báo hiệu đặc trưng không còn đáng tin? |

## 11. Ví dụ Python: phát hiện khác biệt miền bằng domain classifier

Đoạn mã sau dùng các đặc trưng số để thử phân biệt bản ghi nguồn và bản ghi đích. Nó không cần nhãn nghiệp vụ \(Y\); nhãn trong ví dụ chỉ cho biết mẫu đến từ miền nào.

```python
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# source_df va target_df co cung dinh nghia va don vi cho cac cot nay.
feature_cols = ["temperature", "vibration_rms", "load_ratio"]

source_x = source_df[feature_cols].copy()
target_x = target_df[feature_cols].copy()

X_domain = pd.concat([source_x, target_x], ignore_index=True)
domain_label = np.concatenate([
    np.zeros(len(source_x), dtype=int),
    np.ones(len(target_x), dtype=int),
])

domain_model = make_pipeline(
    SimpleImputer(strategy="median", add_indicator=True),
    StandardScaler(),
    LogisticRegression(max_iter=1000),
)

# CV phai phu hop voi group/time neu cac dong co lien he voi nhau.
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
target_probability = cross_val_predict(
    domain_model,
    X_domain,
    domain_label,
    cv=cv,
    method="predict_proba",
)[:, 1]

domain_auc = roc_auc_score(domain_label, target_probability)
print("Domain classifier ROC-AUC:", domain_auc)
```

Cách diễn giải:

- AUC gần 0,5 cho thấy mô hình thử nghiệm khó phân biệt hai miền từ ba đặc trưng này.
- AUC cao cho thấy có khác biệt mà mô hình phân biệt miền có thể khai thác.
- Kết quả không chứng minh nhãn hoặc hiệu quả dự đoán đã thay đổi; cần đánh giá thêm khi có nhãn miền đích.
- Nếu các dòng thuộc cùng thiết bị, khách hàng hoặc chuỗi thời gian, `StratifiedKFold` ngẫu nhiên có thể làm rò rỉ cấu trúc. Cần dùng group-aware hoặc time-aware split phù hợp.
- Ví dụ chỉ xét đặc trưng số. Với danh mục, cần xử lý schema và encoder trong pipeline tương ứng; không được mã hóa bằng thứ tự số tùy tiện.

Có thể xem thêm hệ số domain classifier để tìm đặc trưng góp phần phân biệt miền, nhưng hệ số phụ thuộc scale và tương quan giữa các biến. Hãy dùng chúng để đặt câu hỏi kiểm tra dữ liệu, không xem là bằng chứng trực tiếp về nguyên nhân.

## 12. Quy trình đánh giá giới hạn đặc trưng khi chuyển miền

Một quy trình thực tế có thể đi theo các bước sau:

### Bước 1 – Định nghĩa miền nguồn và đích

Ghi rõ nguồn, thời gian, nhóm, thiết bị, quần thể và kịch bản triển khai. Không chỉ ghi “train ở A, test ở B”; cần biết vì sao A và B đại diện cho những điều kiện khác nhau.

### Bước 2 – Khóa định nghĩa đặc trưng và nhãn

Tạo feature dictionary gồm ý nghĩa, đơn vị, thời điểm khả dụng, cửa sổ tính toán, quy tắc missing và phiên bản. Kiểm tra nhãn có cùng định nghĩa và độ trễ ở hai miền hay không.

### Bước 3 – Kiểm tra chất lượng và schema

Đối chiếu kiểu dữ liệu, giá trị hợp lệ, đơn vị, mã danh mục, missing, duplicate, thời gian và nguồn. Sửa lỗi mapping trước khi diễn giải drift.

### Bước 4 – Đánh giá độ phủ và overlap

So sánh miền giá trị, phân vị, tổ hợp đặc trưng, vùng hiếm và domain classifier. Xác định những mẫu đích nằm ngoài support nguồn hoặc có trọng số quá lớn.

### Bước 5 – Chọn thiết kế validation/test phản ánh chuyển miền

Giữ riêng một hoặc nhiều miền, site, thiết bị hoặc thời kỳ để đánh giá. Nếu mục tiêu là chuyển sang miền mới, không để bản ghi liên quan từ miền đích lọt vào train.

### Bước 6 – Đánh giá khi có nhãn đích

Báo cáo metric tổng thể, theo miền, theo nhóm, calibration và khoảng bất định. Phân tích lỗi, không chỉ so sánh một chỉ số trung bình.

### Bước 7 – Xác định loại shift và chọn can thiệp

- Measurement/schema issue: sửa dữ liệu hoặc hiệu chuẩn;
- Covariate shift: kiểm tra overlap, có thể tái trọng số;
- Label shift: kiểm tra prior và điều chỉnh xác suất khi giả định phù hợp;
- Concept shift: cần nhãn mới và cập nhật quan hệ mô hình;
- Chưa rõ nguyên nhân: ưu tiên lấy mẫu, gán nhãn và phân tích độ nhạy.

### Bước 8 – Triển khai có giám sát

Theo dõi feature drift, unknown rate, missing, support violations, hiệu quả khi nhãn về, calibration, tỷ lệ cảnh báo và chi phí sai sót. Đặt điều kiện kích hoạt điều tra, fallback hoặc dừng mô hình theo mức rủi ro.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Feature drift đồng nghĩa model drift.” | \(P(X)\) thay đổi là tín hiệu; chất lượng dự đoán còn phụ thuộc \(P(Y\mid X)\), nhãn và mục tiêu. |
| “AUC của domain classifier cao nghĩa là mô hình chính chắc chắn kém.” | Nó cho thấy hai miền phân biệt được; cần nhãn và metric mục tiêu để kết luận hiệu quả. |
| “Chuẩn hóa lại trên miền đích sẽ sửa được mọi shift.” | Chuẩn hóa không sửa concept shift, nhãn sai, support thiếu hoặc khác biệt ý nghĩa. |
| “Importance weighting xử lý được mọi khác biệt.” | Nó dựa trên covariate shift và overlap; không giải quyết vùng target không có nguồn hoặc quan hệ nhãn thay đổi. |
| “Đặc trưng có feature importance cao là nguyên nhân thật.” | Importance phản ánh đóng góp dự đoán trong dữ liệu/mô hình cụ thể, không tự chứng minh quan hệ nhân quả. |
| “Loại hết đặc trưng đặc thù miền sẽ tạo mô hình bất biến.” | Có thể loại cả tín hiệu quan trọng; cần kiểm tra theo miền và mục tiêu. |
| “Dữ liệu đích không nhãn đủ để xác nhận mô hình hoạt động tốt.” | Dữ liệu không nhãn giúp kiểm tra một số dạng drift, nhưng không xác nhận metric dự đoán. |
| “Thấy một miền mới là phải retrain ngay.” | Trước hết cần xác minh schema, mức độ rủi ro, overlap và kết quả khi nhãn được xác nhận. |

## 14. Bài tập tự luyện

### Bài 1 – Phân loại dạng domain shift

Một mô hình dự đoán lỗi sản phẩm được huấn luyện tại nhà máy A. Khi triển khai ở nhà máy B:

- Nhiệt độ trung bình cao hơn;
- Tỷ lệ sản phẩm lỗi tăng từ 2% lên 5%;
- Một loại cảm biến mới có thang đo khác;
- Với cùng các đặc trưng sau khi hiệu chuẩn, quan hệ giữa rung động và lỗi có vẻ thay đổi.

1. Chỉ ra các dạng shift có thể hiện diện.
2. Phân biệt thay đổi môi trường thực với measurement shift.
3. Nêu dữ liệu cần thu thập để kiểm tra concept shift.
4. Vì sao không thể chỉ dựa vào histogram để kết luận mô hình còn tốt?

### Bài 2 – Giới hạn của importance weighting

Giả sử miền nguồn không có mẫu nào với `load_ratio` lớn hơn 0,9, nhưng miền đích có 15% mẫu trong vùng 0,95–1,0.

1. Điều kiện overlap có được đáp ứng đầy đủ không?
2. Vì sao trọng số \(p_t(x)/p_s(x)\) có thể không xác định hoặc rất lớn?
3. Nêu hai lựa chọn thực tế ngoài việc chỉ tăng trọng số.
4. Nếu cắt trọng số, cần báo cáo và kiểm tra điều gì?

### Bài 3 – Đặc trưng proxy

Trong dữ liệu nguồn, các ảnh lỗi thường có watermark của một camera cụ thể. Mô hình đạt accuracy 98% trên test ngẫu nhiên cùng nguồn. Khi chuyển sang camera mới, accuracy giảm mạnh.

1. Đặc trưng nào có thể là shortcut?
2. Vì sao random split cùng nguồn không phát hiện được vấn đề?
3. Thiết kế lại validation/test thế nào?
4. Nêu cách tạo dữ liệu hoặc đặc trưng để kiểm tra mô hình có dựa vào dấu hiệu lỗi thật không.

### Bài 4 – Chẩn đoán bằng domain classifier

Bạn huấn luyện domain classifier và nhận ROC-AUC = 0,91 trên dữ liệu nguồn/đích không nhãn.

1. Kết quả này cho biết điều gì và không cho biết điều gì?
2. Làm sao xác định đặc trưng nào góp phần phân biệt miền?
3. Vì sao cần kiểm tra group/time leakage trong phép cross-validation?
4. Đề xuất thứ tự các bước tiếp theo trước khi retrain.

### Bài 5 – Thiết kế giám sát sau triển khai

Một mô hình dự đoán rời bỏ dịch vụ dùng số lần đăng nhập 7 ngày, số ticket hỗ trợ và loại thiết bị. Sau khi ứng dụng đổi thiết kế, người dùng ít đăng nhập hơn nhưng chuyển sang sử dụng qua API.

1. Phân tích giới hạn của `login_count_7d`.
2. Đề xuất đặc trưng bổ sung hoặc thay thế để đo hoạt động đa kênh.
3. Những metric drift và metric dự đoán nào cần theo dõi?
4. Khi nhãn rời bỏ có độ trễ 30 ngày, thiết kế cách đánh giá và ngưỡng cảnh báo thế nào?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Nhiệt độ có thể là covariate shift nếu quan hệ nhãn có điều kiện không đổi; tỷ lệ lỗi tăng là dấu hiệu label shift nhưng chưa đủ xác nhận giả định \(P(X\mid Y)\) ổn định; cảm biến mới là measurement shift; quan hệ rung động–lỗi thay đổi là dấu hiệu concept shift. Cần dữ liệu song song từ hai cảm biến, mẫu lỗi đã xác nhận, hiệu chuẩn và đánh giá theo cùng quy trình. Histogram chỉ mô tả phân phối đặc trưng, không kiểm tra trực tiếp quan hệ với nhãn.

**Bài 2.** Vùng 0,95–1,0 không có support nguồn nên overlap không đầy đủ. \(p_s(x)\) bằng 0 hoặc rất nhỏ khiến tỷ số không xác định hoặc cực lớn. Có thể thu thập dữ liệu có nhãn ở vùng tải cao, giới hạn phạm vi triển khai hoặc dùng thiết kế thí nghiệm/đánh giá an toàn. Nếu cắt trọng số, báo cáo ngưỡng cắt, tỷ lệ mẫu bị cắt, effective sample size và độ nhạy kết quả.

**Bài 3.** Watermark/camera ID có thể là shortcut. Random split cùng nguồn đưa watermark vào cả train/test nên test vẫn dễ. Cần holdout theo camera/site, đồng thời kiểm soát nhóm sản phẩm và thời gian. Có thể thu thập ảnh cùng sản phẩm ở nhiều camera, chuẩn hóa điều kiện chụp, che watermark trong thí nghiệm ablation và kiểm tra lỗi trên ảnh mới.

**Bài 4.** AUC 0,91 cho thấy domain classifier phân biệt khá tốt nguồn và đích từ các đặc trưng đã cung cấp; nó không chứng minh mô hình dự đoán nhãn đã giảm chính xác bao nhiêu. Có thể kiểm tra hệ số, permutation importance hoặc ablation, rồi đối chiếu schema và nghiệp vụ. CV ngẫu nhiên trên bản ghi liên quan có thể làm AUC lạc quan. Trước retrain: xác minh đơn vị/schema, kiểm tra support, thu thập nhãn đích, đánh giá metric theo miền và xác định loại shift.

**Bài 5.** `login_count_7d` không còn đo đầy đủ hoạt động sau khi kênh API phổ biến. Có thể tạo số phiên/hoạt động trên app, web, API; số hành động thành công; tần suất sử dụng tính trên các kênh với cửa sổ nhất quán. Theo dõi phân phối và missing của từng đặc trưng, unknown channel, domain drift, calibration, recall/precision và chi phí. Chỉ đánh giá mẫu có nhãn 30 ngày đã trưởng thành; dùng temporal holdout, lưu thời điểm nhãn sẵn sàng và cảnh báo sớm dựa trên drift nhưng không coi drift là bằng chứng hiệu quả đã giảm.

</details>

## 15. Mẫu đặc tả giới hạn đặc trưng theo miền

| Thành phần | Nội dung cần ghi |
|---|---|
| Miền nguồn | Nguồn dữ liệu, thời gian, nhóm, thiết bị và quần thể dùng huấn luyện |
| Miền đích | Kịch bản triển khai, quần thể, thời điểm và nguồn dự kiến |
| Định nghĩa nhãn | Cửa sổ nhãn, nguồn xác nhận, độ trễ và phiên bản |
| Định nghĩa đặc trưng | Ý nghĩa, đơn vị, cửa sổ, thời điểm khả dụng và công thức |
| Loại shift nghi ngờ | Covariate, label, concept, measurement, selection hoặc kết hợp |
| Độ phủ/overlap | Miền giá trị, vùng hiếm, support và trọng số cực đoan |
| Kiểm tra phân phối | Thống kê đơn biến, kiểm tra nhiều chiều, domain classifier |
| Đánh giá có nhãn | Metric, calibration, khoảng bất định và kết quả theo miền |
| Chiến lược xử lý | Sửa schema, hiệu chuẩn, tái trọng số, thích nghi, retrain hoặc giới hạn triển khai |
| Giám sát | Chỉ số drift, độ trễ nhãn, điều kiện cảnh báo và người chịu trách nhiệm |
| Phiên bản | Dataset, feature code, taxonomy, mô hình và quy tắc đánh giá |

**Nguyên tắc cốt lõi:** Đặc trưng chỉ có giá trị trong một phạm vi dữ liệu và giả định nhất định. Khi miền thay đổi, hãy kiểm tra lại ý nghĩa, cách đo, thời điểm khả dụng, độ phủ và quan hệ với nhãn. Phân biệt đúng dạng shift giúp chọn đúng cách xử lý: sửa schema khi lỗi đo lường, kiểm tra overlap trước khi tái trọng số, thu thập nhãn khi quan hệ dự đoán thay đổi, và đánh giá trên miền triển khai trước khi tin vào khả năng chuyển giao của mô hình.
