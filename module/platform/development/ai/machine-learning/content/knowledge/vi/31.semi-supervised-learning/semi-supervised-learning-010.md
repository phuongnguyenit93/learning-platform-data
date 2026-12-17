# Phân tích điều kiện dữ liệu không phù hợp với giả định bán giám sát

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích các giả định thường gặp của học bán giám sát (semi-supervised learning, SSL).
2. Phân biệt dữ liệu chưa gán nhãn có ích với dữ liệu chưa gán nhãn có thể làm mô hình lệch.
3. Nhận diện khác biệt giữa tập có nhãn và tập chưa nhãn, gồm covariate shift, label shift và concept shift.
4. Phân tích khi giả định cluster, manifold, smoothness hoặc low-density separation không phù hợp.
5. Phát hiện các rủi ro do nhãn bị chọn lọc, mất cân bằng lớp, label noise, lớp mới và out-of-distribution.
6. Kiểm tra độ phù hợp của dữ liệu trước khi dùng pseudo-labeling, consistency regularization hoặc graph-based SSL.
7. Thiết kế validation đại diện, kiểm tra pseudo-label và tiêu chí dừng SSL.
8. Chọn phương án thay thế như supervised learning, active learning, domain adaptation hoặc thu thập thêm nhãn khi giả định SSL không được đáp ứng.

Bài thuộc chương **Học bán giám sát** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm của bài này là đánh giá xem dữ liệu hiện có có phù hợp với những giả định mà phương pháp bán giám sát dựa vào hay không. Số lượng dữ liệu chưa gán nhãn lớn không tự động làm SSL tốt hơn; nếu dữ liệu đó lệch miền, chứa lớp chưa biết hoặc có cấu trúc không phù hợp, việc sử dụng nó có thể làm giảm chất lượng mô hình.

## 1. Vì sao phải kiểm tra giả định trước khi dùng SSL?

Giả sử một nền tảng học trực tuyến có 5.000 bài đăng được nhân viên gán nhãn thành ba loại: câu hỏi kỹ thuật, quảng cáo và nội dung vi phạm. Ngoài ra, nền tảng có 200.000 bài đăng chưa được xem xét. Nhóm phát triển muốn tận dụng dữ liệu chưa nhãn để cải thiện bộ phân loại.

SSL có thể hữu ích nếu các bài đăng chưa nhãn:

- Đến từ môi trường và giai đoạn vận hành tương tự dữ liệu có nhãn.
- Chứa những lớp mà mô hình cần phân biệt.
- Có cấu trúc đặc trưng phản ánh ranh giới lớp.
- Có đủ đại diện cho các nhóm hiếm nhưng quan trọng.
- Không bị chi phối bởi lỗi thu thập, bot hoặc nguồn dữ liệu khác.

Nhưng nếu 200.000 bài đăng chủ yếu là nội dung mới từ một chiến dịch quảng cáo, trong khi dữ liệu có nhãn đến từ các tháng trước, mô hình có thể học cấu trúc của chiến dịch thay vì quy tắc phân loại mong muốn. Nếu một lớp vi phạm mới xuất hiện mà không có nhãn, pseudo-labeling có thể gán nhầm chúng thành lớp quen thuộc và củng cố sai lầm qua nhiều vòng.

Vì vậy, câu hỏi đầu tiên không phải là có bao nhiêu dữ liệu chưa nhãn, mà là **dữ liệu chưa nhãn có mang thông tin phù hợp với bài toán và phân phối triển khai hay không**.

## 2. Thiết lập học bán giám sát

Trong thiết lập cơ bản:

- Tập có nhãn: \(D_L=\{(x_i,y_i)\}_{i=1}^{n_L}\).
- Tập chưa nhãn: \(D_U=\{u_j\}_{j=1}^{n_U}\).
- \(x\) và \(u\) là các mẫu đầu vào; \(y\) là nhãn thuộc tập lớp đã định nghĩa.

Thông thường \(n_U\) lớn hơn nhiều \(n_L\). Mô hình học từ nhãn trong \(D_L\) và dùng cấu trúc của \(D_U\) theo một cơ chế cụ thể.

Các họ phương pháp phổ biến:

| Họ phương pháp | Cách tận dụng dữ liệu chưa nhãn | Giả định quan trọng |
|---|---|---|
| Self-training / pseudo-labeling | Dự đoán nhãn giả cho mẫu chưa nhãn rồi đưa một phần vào train | Dự đoán đủ tin cậy; lỗi giả không lan rộng |
| Consistency regularization | Khuyến khích dự đoán ổn định khi đầu vào biến đổi hợp lý | Biến đổi giữ nguyên ngữ nghĩa và nhãn |
| Graph-based SSL | Truyền thông tin nhãn qua các nút gần nhau trong đồ thị | Hàng xóm trong đồ thị thường cùng lớp |
| Generative / representation-based | Học cấu trúc hoặc biểu diễn từ dữ liệu chưa nhãn rồi kết hợp nhãn | Cấu trúc học được liên quan đến mục tiêu |
| Entropy minimization | Khuyến khích dự đoán ít mơ hồ trên dữ liệu chưa nhãn | Ranh giới lớp nằm ở vùng mật độ thấp |

Không phải mọi thuật toán SSL đều cần chính xác cùng một giả định. Cần xác định thuật toán đang dùng dựa vào giả định nào và kiểm tra đúng giả định đó.

## 3. Các giả định nền tảng thường gặp

### 3.1. Giả định phân phối tương thích

Dữ liệu có nhãn và chưa nhãn cần có quan hệ với cùng bài toán mục tiêu. Một giả định đơn giản là:

\[
P_L(X,Y)\approx P_U(X,Y)\approx P_{deploy}(X,Y).
\]

Trong thực tế, phân phối không cần giống hệt nhau. Nhưng khác biệt phải được hiểu và có cách xử lý. Nếu tập chưa nhãn đến từ nguồn, thời điểm hoặc nhóm người dùng khác hẳn, thông tin của nó có thể không giúp ích cho mô hình cần triển khai.

### 3.2. Cluster assumption

Các điểm nằm trong cùng một vùng cụm hoặc vùng mật độ cao có xu hướng thuộc cùng một lớp. Ranh giới phân loại nên đi qua vùng có ít điểm hơn.

Giả định này không phù hợp nếu một cụm chứa nhiều lớp, hoặc các lớp có hình dạng xen kẽ.

### 3.3. Manifold assumption

Dữ liệu thực tế có thể nằm gần một cấu trúc có số chiều nội tại thấp hơn nhiều so với số chiều biểu diễn. Các điểm gần nhau trên manifold thường có nhãn giống nhau.

Giả định này có thể sai nếu khoảng cách trong không gian feature không phản ánh ngữ nghĩa hoặc dữ liệu có nhiều yếu tố gây nhiễu.

### 3.4. Smoothness assumption

Những điểm gần nhau trong không gian đầu vào có xu hướng có dự đoán hoặc nhãn tương tự. Đây là cơ sở cho consistency regularization và nhiều phương pháp lan truyền nhãn.

Nếu một thay đổi nhỏ của feature làm đổi nhãn thật, hoặc metric không phản ánh độ giống nhau có ý nghĩa, giả định smoothness sẽ yếu.

### 3.5. Assumption về nhãn được quan sát

Nhiều phân tích đơn giản ngầm giả định tập có nhãn là mẫu đại diện hoặc gần ngẫu nhiên từ quần thể. Nếu chỉ những mẫu dễ, phổ biến hoặc score cao mới được gán nhãn, tập có nhãn bị selection bias. Khi đó, phân phối nhãn quan sát không còn đại diện cho các mẫu chưa nhãn.

## 4. Phân biệt các loại khác biệt phân phối

Ký hiệu \(P_L\) cho dữ liệu có nhãn và \(P_U\) cho dữ liệu chưa nhãn. Có nhiều cách phân phối có thể khác nhau.

### 4.1. Covariate shift

Phân phối đầu vào khác nhau nhưng quan hệ nhãn theo đầu vào được giả định ổn định:

\[
P_L(X)\ne P_U(X),\qquad
P_L(Y\mid X)\approx P_U(Y\mid X).
\]

Ví dụ dữ liệu có nhãn chủ yếu là bài đăng từ desktop, trong khi dữ liệu chưa nhãn chủ yếu đến từ ứng dụng di động với định dạng và cách viết khác.

Covariate shift không luôn làm SSL thất bại, nhưng cần kiểm tra mức độ overlap. Nếu vùng đầu vào trong \(D_U\) nằm ngoài vùng được đại diện trong \(D_L\), mô hình phải ngoại suy.

### 4.2. Label shift / prior shift

Tỷ lệ các lớp thay đổi:

\[
P_L(Y)\ne P_U(Y),
\]

trong khi một số thiết lập label shift giả định \(P(X\mid Y)\) tương đối ổn định.

Ví dụ dữ liệu có nhãn có 30% quảng cáo, nhưng dữ liệu triển khai chỉ có 2% quảng cáo. Một pseudo-labeler có thể tạo số lượng pseudo-label theo prior mà nó đã học, làm tỷ lệ lớp sai lệch.

### 4.3. Concept shift

Quan hệ giữa đầu vào và nhãn thay đổi:

\[
P_L(Y\mid X)\ne P_U(Y\mid X).
\]

Ví dụ cùng một cụm từ từng được dùng chủ yếu trong quảng cáo, nhưng sau thay đổi sản phẩm, nó trở thành thuật ngữ hợp lệ trong câu hỏi kỹ thuật.

Đây là tình huống nguy hiểm vì mô hình có thể rất tự tin nhưng quy tắc cũ không còn đúng.

### 4.4. Source/domain shift

Hai tập được thu từ nguồn khác nhau: quốc gia, thiết bị, tổ chức, cảm biến, phiên bản ứng dụng hoặc quy trình ghi nhận. Domain shift có thể tạo khác biệt ở feature, tỷ lệ lớp hoặc cả quan hệ nhãn.

### 4.5. Selection bias trong tập có nhãn

Giả sử nhân viên chỉ gán nhãn các trường hợp do hệ thống cũ đánh dấu. Khi đó:

- Mẫu có nhãn tập trung ở vùng score cao.
- Mẫu bình thường ít được kiểm tra.
- Lớp hiếm mà mô hình cũ không phát hiện có thể vắng mặt.

Tập có nhãn lúc này không đại diện cho \(P(X,Y)\) của dữ liệu triển khai. Bổ sung nhiều dữ liệu chưa nhãn không tự sửa được thiên lệch này.

## 5. Khi nào dữ liệu chưa nhãn không có ích?

### 5.1. Dữ liệu chưa nhãn nằm ngoài miền mục tiêu

Ví dụ hệ thống cần phân loại văn bản tiếng Việt nhưng tập chưa nhãn chủ yếu là mã nguồn, log kỹ thuật hoặc văn bản ngoại ngữ. Các điểm này có thể tạo cấu trúc rất rõ nhưng không giúp mô hình phân loại văn bản mục tiêu.

### 5.2. Dữ liệu có quá nhiều bản ghi trùng lặp

Một tập 1 triệu mẫu nhưng 70% là bản sao hoặc biến thể gần như giống nhau không tương đương với 1 triệu quan sát độc lập. Pseudo-labeling trên dữ liệu trùng có thể khuếch đại một lỗi dự đoán thành nhiều bản sao.

### 5.3. Dữ liệu chưa nhãn chủ yếu là nhiễu

Ví dụ lỗi OCR, log hỏng, văn bản rỗng, ảnh lỗi giải mã hoặc dữ liệu bot. Mô hình có thể dành năng lực biểu diễn để học pattern của lỗi thay vì tín hiệu mục tiêu.

### 5.4. Dữ liệu chưa nhãn chứa lớp chưa biết

Nếu lớp mới không nằm trong ontology hiện tại, mô hình closed-set vẫn phải chọn một lớp đã biết. Pseudo-labeling có thể ép các mẫu mới vào lớp gần nhất và làm hỏng ranh giới.

### 5.5. Dữ liệu chưa nhãn không phản ánh mục tiêu

Một biểu diễn có thể nhóm dữ liệu theo chủ đề, phong cách viết hoặc thiết bị. Nhưng mục tiêu cần dự đoán là vi phạm chính sách. Nếu các yếu tố này không liên hệ ổn định với nhãn, cấu trúc không nhãn học được có thể gây nhiễu.

## 6. Cluster assumption có thể không đúng

Cluster assumption thường được minh họa bằng hai đám điểm tách biệt, mỗi cụm thuộc một lớp. Dữ liệu thực tế phức tạp hơn.

### 6.1. Một cụm chứa nhiều lớp

Ví dụ các bài đăng cùng chủ đề lập trình có thể gồm câu hỏi hợp lệ, quảng cáo công cụ và nội dung vi phạm. Chúng gần nhau về từ vựng nhưng khác nhãn.

Nếu label propagation gán nhãn theo cụm, nhãn có thể lan qua ranh giới ngữ nghĩa.

### 6.2. Một lớp có nhiều cụm

Một lớp có thể xuất hiện dưới nhiều phong cách, nguồn hoặc nhóm người dùng. Ví dụ nội dung quảng cáo có dạng bài viết, ảnh, video và bình luận ngắn. Một thuật toán giả định mỗi lớp tương ứng một cụm có thể bỏ sót cấu trúc này.

### 6.3. Các lớp xen kẽ

Hai lớp có thể đan xen trong không gian feature. Một ranh giới phân loại tốt vẫn có thể chạy qua vùng mật độ cao. Ép ranh giới vào vùng mật độ thấp khi đó làm sai nhãn.

### 6.4. Cụm phản ánh nguồn thay vì lớp

Embedding có thể nhóm theo thiết bị, ngôn ngữ hoặc nguồn dữ liệu. Nếu các lớp phân bố trong từng nhóm nguồn, cấu trúc cụm không tương đương cấu trúc nhãn.

**Cách kiểm tra:** trên một tập audit nhỏ có nhãn đại diện, kiểm tra tỷ lệ lớp trong từng vùng lân cận/cụm và xem cụm có bị chi phối bởi source metadata hay không. Không dùng nhãn test để chọn mô hình; audit set phải được tách riêng và chỉ dùng theo mục đích chẩn đoán đã định.

## 7. Manifold và smoothness có thể không phù hợp

### 7.1. Metric không phản ánh ngữ nghĩa

Hai văn bản có thể khác nhiều token nhưng cùng ý nghĩa. Ngược lại, hai văn bản có nhiều từ giống nhau nhưng ý nghĩa khác do phủ định hoặc ngữ cảnh. Euclidean distance trên vector thô có thể không phải thước đo lân cận thích hợp.

### 7.2. Feature rời rạc hoặc hỗn hợp

One-hot, categorical, count, timestamp và embedding có thang đo khác nhau. Nếu ghép chúng rồi dùng Euclidean không cân nhắc, một vài chiều có thể chi phối khoảng cách.

### 7.3. Dữ liệu nhiều chiều

Trong không gian nhiều chiều, khoảng cách gần nhất và xa nhất có thể trở nên ít phân biệt. Graph k-nearest neighbors khi đó dễ chứa hàng xóm không thực sự liên quan.

### 7.4. Nhãn thay đổi đột ngột

Một feature thay đổi nhỏ có thể làm nhãn đổi nhanh, ví dụ ngưỡng an toàn, điều kiện eligibility hoặc logic chính sách. Smoothness giả định lân cận dự đoán giống nhau không còn đúng gần ranh giới đó.

### 7.5. Augmentation không giữ nhãn

Consistency training thường tạo hai phiên bản biến đổi của cùng một mẫu rồi yêu cầu dự đoán gần nhau. Nếu augmentation xóa mất dấu hiệu quyết định nhãn, ép consistency có thể làm mô hình bỏ qua tín hiệu quan trọng.

Ví dụ:

- Xóa từ phủ định trong văn bản.
- Crop ảnh làm mất vật thể nhỏ nhưng quyết định lớp.
- Thay đổi âm lượng hoặc cắt đoạn âm thanh làm mất tín hiệu cảnh báo.
- Thay đổi đơn vị hoặc chuẩn hóa sai một feature có ngưỡng nghiệp vụ.

Augmentation phải phù hợp với ngữ nghĩa và mục tiêu, không chỉ tạo biến đổi mạnh.

## 8. Nhãn bị chọn lọc và missing-not-at-random

Tập có nhãn thường không được lấy ngẫu nhiên. Người gán nhãn có thể ưu tiên:

- Mẫu mà mô hình cũ không chắc chắn.
- Mẫu bị khiếu nại.
- Mẫu phổ biến hoặc dễ xử lý.
- Mẫu từ một khu vực/khách hàng cụ thể.
- Mẫu có rủi ro cao.

Đây là selection mechanism cần được mô tả. Nếu xác suất một mẫu được gán nhãn phụ thuộc vào đặc trưng hoặc nhãn thật, việc xem \(D_L\) như một mẫu đại diện có thể sai.

### 8.1. Phân biệt missing hoàn toàn ngẫu nhiên và missing có điều kiện

- MCAR: khả năng thiếu nhãn không phụ thuộc feature hay nhãn.
- MAR: thiếu nhãn có thể giải thích bằng các biến quan sát được.
- MNAR: thiếu nhãn còn phụ thuộc thông tin chưa quan sát, có thể gồm chính nhãn thật.

Trong thực tế, nhãn do con người gán thường không MCAR. Cần lưu nguồn, lý do và quy trình chọn mẫu.

### 8.2. Cách giảm selection bias

- Lấy mẫu ngẫu nhiên một phần dữ liệu chưa nhãn để gán nhãn audit.
- Lấy mẫu theo phân khúc, nhưng lưu xác suất lấy mẫu.
- Bảo đảm các lớp hiếm và nguồn ít gặp có cơ hội được kiểm tra.
- Dùng active learning nhưng vẫn giữ một tập random audit độc lập.
- Không đánh giá chỉ trên các mẫu mà mô hình trước đã chọn.

Nếu dùng trọng số inverse probability để hiệu chỉnh, cần ước lượng xác suất chọn nhãn đáng tin và kiểm tra các vùng có xác suất gần 0. Không thể khôi phục thông tin ở một nhóm hoàn toàn không được lấy mẫu chỉ bằng reweighting.

## 9. Mất cân bằng lớp và prior không khớp

SSL có thể làm mất cân bằng nặng hơn nếu pseudo-labeler ưu tiên lớp phổ biến.

Ví dụ tập có nhãn có 5% lớp hiếm. Mô hình ban đầu ít nhận diện lớp này nên chỉ tạo pseudo-label cho một vài mẫu hiếm, trong khi tạo hàng nghìn pseudo-label cho lớp phổ biến. Sau mỗi vòng, decision boundary dịch theo lớp phổ biến.

### 9.1. Dấu hiệu cảnh báo

- Tỷ lệ pseudo-label lệch mạnh so với ước lượng prior đáng tin.
- Recall của lớp hiếm giảm dù accuracy tổng tăng.
- Confidence cao tập trung ở một hoặc hai lớp.
- Một số lớp không nhận được pseudo-label trong nhiều vòng.
- Mô hình dự đoán gần như toàn bộ mẫu chưa nhãn thành lớp phổ biến.

Không lấy phân phối pseudo-label làm bằng chứng độc lập về phân phối lớp thật; nó được tạo bởi chính mô hình đang được kiểm tra.

### 9.2. Cách xử lý

- Báo precision/recall theo từng lớp, macro-F1 và confusion matrix.
- Kiểm tra class prior bằng nhãn audit đại diện khi có thể.
- Dùng threshold pseudo-label theo lớp nếu đã có validation đủ tin cậy.
- Giới hạn số pseudo-label mỗi lớp hoặc dùng class-balanced sampling có kiểm chứng.
- Tăng nhãn cho lớp hiếm bằng active learning.
- Cân nhắc supervised baseline hoặc phương pháp xử lý prior shift.

Không áp dụng class balancing theo một tỷ lệ mong muốn mà không có cơ sở. Tỷ lệ lớp thực tế có thể rất lệch và thay đổi theo thời gian.

## 10. Label noise và sự mơ hồ của ontology

SSL không tự sửa được định nghĩa nhãn không nhất quán. Nếu người gán nhãn bất đồng hoặc rubric mơ hồ, pseudo-label có thể làm khuếch đại quy tắc sai.

### 10.1. Các nguồn label noise

- Hướng dẫn gán nhãn không rõ.
- Các lớp chồng lấn về định nghĩa.
- Người gán nhãn khác nhau dùng tiêu chuẩn khác nhau.
- Nhãn lỗi do giao diện hoặc mapping.
- Một mẫu cần nhiều nhãn nhưng bị ép thành một nhãn.
- Nhãn thay đổi theo chính sách nhưng dữ liệu lịch sử không được cập nhật.

### 10.2. Kiểm tra trước khi SSL

- Đo inter-annotator agreement trên mẫu được gán nhãn độc lập.
- Kiểm tra confusion giữa các lớp gần nghĩa.
- Xem lại mẫu bất đồng và trường hợp biên.
- Xác định có cần multi-label, hierarchical label hoặc trạng thái uncertain không.
- Giữ audit set có adjudication nếu quyết định nhãn quan trọng.

### 10.3. Pseudo-label không phải nhãn vàng

Confidence cao không chứng minh dự đoán đúng. Mô hình có thể tự tin sai do calibration kém, domain shift hoặc lớp mới. Pseudo-label nên được xem là nhãn tạm thời, có nguồn gốc và version, có thể loại bỏ khi kiểm tra phát hiện sai.

## 11. Lớp mới, open-set và out-of-distribution

Nhiều bộ phân loại được thiết kế theo closed-set: mỗi mẫu thuộc một trong các lớp đã biết. Nhưng dữ liệu chưa nhãn có thể chứa:

- Lớp mới chưa có trong taxonomy.
- Nguồn dữ liệu mới.
- Mẫu hỏng hoặc không có ý nghĩa.
- Trường hợp không thuộc phạm vi sản phẩm.

Nếu buộc mô hình gán một lớp đã biết, pseudo-labeling sẽ biến unknown thành known sai cách.

### 11.1. Dấu hiệu OOD

- Khoảng cách embedding tới tập train lớn.
- Confidence thấp hoặc entropy cao.
- Nhiều mô hình/ensemble bất đồng.
- Source discriminator phân biệt mạnh nguồn dữ liệu.
- Tỷ lệ feature ngoài miền hoặc schema mới tăng.

Không một tín hiệu đơn lẻ nào chứng minh OOD. Neural network có thể tự tin trên dữ liệu ngoài phân phối; confidence cao không phải bộ phát hiện OOD đáng tin nếu chưa kiểm tra.

### 11.2. Cách xử lý

- Thêm trạng thái unknown/review thay vì ép nhãn.
- Tách OOD detection khỏi phân loại closed-set.
- Lấy mẫu các nhóm lạ để gán nhãn và cập nhật taxonomy.
- Không đưa pseudo-label OOD vào train cho tới khi xác định lớp.
- Theo dõi nguồn và thời điểm xuất hiện lớp mới.

## 12. Drift theo thời gian và domain

Giả định dữ liệu có nhãn và chưa nhãn tương thích có thể đúng tại thời điểm thu thập nhưng sai vài tháng sau.

Các nguyên nhân:

- Mùa vụ hoặc chiến dịch.
- Thay đổi sản phẩm hoặc quy trình.
- Phiên bản cảm biến/ứng dụng mới.
- Người dùng hoặc thị trường mới.
- Quy tắc nhãn thay đổi.
- Đối thủ hoặc tác nhân thay đổi hành vi.

### 12.1. Phân biệt drift đầu vào và drift khái niệm

Data/covariate drift là thay đổi \(P(X)\). Concept drift là thay đổi \(P(Y\mid X)\). Một thay đổi \(P(X)\) không tự chứng minh concept đã đổi; ngược lại, concept có thể thay đổi dù phân phối feature tổng thể trông khá ổn định.

### 12.2. Kiểm tra theo cửa sổ thời gian

So sánh:

- Reference window: giai đoạn đã xác minh và được xem là phù hợp.
- Current window: dữ liệu đang triển khai.
- Cùng ngày trong tuần/mùa vụ khi có seasonality.
- Từng nguồn hoặc phân khúc.

Không dùng dữ liệu tương lai để tạo feature hoặc threshold cho đánh giá lịch sử.

### 12.3. Phản ứng với drift

1. Kiểm tra schema, missing, duplicate và logging.
2. Xác định nguồn/feature/nhóm thời gian thay đổi.
3. Lấy mẫu dữ liệu mới để gán nhãn audit.
4. Đánh giá riêng các lớp và nhóm OOD.
5. Chọn sửa dữ liệu, domain adaptation, active learning hoặc retraining.
6. So sánh mô hình mới với supervised baseline trên test thời gian chưa dùng.

Drift detector chỉ báo có thay đổi, không tự quyết định thay đổi đó là xấu hay phải retrain.

## 13. Điều kiện dữ liệu không phù hợp với từng họ SSL

| Phương pháp | Điều kiện rủi ro | Dấu hiệu | Hành động |
|---|---|---|---|
| Self-training | Mô hình ban đầu sai có hệ thống hoặc thiếu lớp hiếm | Pseudo-label sai lặp lại, class collapse | Dừng vòng lặp, tăng nhãn/audit, sửa baseline |
| Confidence thresholding | Confidence không calibration hoặc khác miền | Nhóm confidence cao có precision thấp | Calibration trên validation đại diện; threshold theo lớp có kiểm chứng |
| Consistency regularization | Augmentation đổi ngữ nghĩa | Dự đoán ổn định nhưng sai trên biến thể hợp lệ | Thiết kế lại augmentation và kiểm tra semantic invariance |
| Entropy minimization | Lớp chồng lấn hoặc ranh giới nằm trong vùng mật độ cao | Confidence tăng nhưng lỗi biên tăng | Không ép entropy thấp; dùng supervised/active learning |
| Label propagation | Graph có cạnh nối khác lớp hoặc cụm phản ánh nguồn | Nhãn lan qua vùng khác lớp | Đổi metric/graph, kiểm tra edge purity hoặc không dùng graph |
| Generative/representation SSL | Feature học được không liên quan nhãn mục tiêu | Biểu diễn nhóm theo source/style | Thêm feature có ý nghĩa, domain-specific validation |

## 14. Chẩn đoán dữ liệu trước khi huấn luyện SSL

Không có một phép kiểm tra duy nhất kết luận dữ liệu phù hợp. Nên kết hợp nhiều lớp bằng chứng.

### 14.1. Kiểm tra schema và chất lượng

- Tỷ lệ missing, null, giá trị bất thường.
- Kiểu dữ liệu và đơn vị.
- Duplicate và near-duplicate.
- Tỷ lệ lỗi parse/OCR/decoding.
- Thời gian, nguồn và phiên bản pipeline.
- Feature chỉ có sau thời điểm dự đoán.

### 14.2. So sánh tập có nhãn và chưa nhãn

Với feature số, xem histogram, quantile, KS hoặc PSI. Với feature categorical, xem tỷ lệ từng nhóm và category mới. Kiểm tra theo nguồn, thời gian và phân khúc.

Các kiểm định thống kê có thể phát hiện khác biệt rất nhỏ khi cỡ mẫu lớn. Cần xem effect size, overlap và ý nghĩa nghiệp vụ, không chỉ p-value.

### 14.3. Source discriminator

Tạo nhãn phụ:

- 1 nếu mẫu đến từ tập chưa nhãn.
- 0 nếu mẫu đến từ tập có nhãn.

Huấn luyện một classifier phân biệt hai nguồn. Nếu classifier có AUC cao trên validation tách riêng, hai tập có thể dễ phân biệt theo feature.

Đây là phép chẩn đoán, không phải bằng chứng chắc chắn về concept shift. Nếu source discriminator học được khác biệt về logging nhưng khác biệt đó không ảnh hưởng target, rủi ro có thể thấp hơn. Nếu nó học được nội dung, ngôn ngữ, thiết bị hoặc nhóm người dùng khác, cần điều tra thêm.

### 14.4. Kiểm tra coverage của nhãn

- Tập có nhãn có đại diện mọi lớp không?
- Có nguồn hoặc nhóm nào chưa từng được gán nhãn?
- Mẫu khó, mẫu biên có được xem xét không?
- Lớp hiếm có đủ ví dụ đa dạng không?
- Nhãn có được xác minh độc lập không?

### 14.5. Kiểm tra cấu trúc lân cận

Trên một audit set có nhãn:

- Tính tỷ lệ hàng xóm cùng lớp theo k.
- Kiểm tra purity của vùng lân cận.
- Kiểm tra đồ thị có nối qua các nguồn khác nhau không.
- Đánh giá purity theo từng lớp, không chỉ trung bình.

Không dùng nhãn test để xây graph hoặc chọn tham số rồi báo kết quả trên chính test đó. Dùng audit/validation riêng.

### 14.6. Kiểm tra calibration và pseudo-label

Trên validation có nhãn đại diện, phân nhóm dự đoán theo confidence và tính precision thực tế. Kiểm tra theo lớp, nguồn và thời gian. Nếu confidence 0,95 không tương ứng precision gần mức đó, không dùng 0,95 làm bảo đảm pseudo-label.

## 15. Thiết kế validation đúng cho SSL

### 15.1. Tách tập trước khi tạo pseudo-label

Giữ một validation/test có nhãn và không dùng chúng để tạo pseudo-label hoặc cập nhật mô hình. Với bài toán transductive, một số thiết lập cho phép dùng feature không nhãn của tập đích; nếu làm vậy phải ghi rõ giả định và vẫn không sử dụng nhãn test trong huấn luyện.

### 15.2. Validation đại diện triển khai

Tập validation nên phản ánh:

- Nguồn dữ liệu.
- Tỷ lệ lớp.
- Thời gian.
- Thiết bị/khu vực/nhóm người dùng.
- Các trường hợp khó và lớp hiếm.

Nếu validation chỉ gồm mẫu dễ, SSL có thể trông tốt hơn thực tế.

### 15.3. So sánh với supervised baseline

Huấn luyện ít nhất:

1. Supervised model chỉ dùng \(D_L\).
2. SSL model dùng \(D_L+D_U\).
3. Nếu có thể, một baseline dùng thêm dữ liệu nhãn được chọn chủ động.

Giữ cùng validation/test, preprocessing và quy tắc tuning công bằng. SSL chỉ có giá trị nếu cải thiện ổn định trên mục tiêu chính mà không làm hỏng lớp hoặc nhóm quan trọng.

### 15.4. Label budget curve

Thử nhiều mức số nhãn, ví dụ 5%, 10%, 25%, 50% của ngân sách nhãn. So sánh supervised và SSL ở mỗi mức. Điều này cho biết SSL có tiết kiệm nhãn thật hay chỉ cải thiện khi đã có đủ nhãn.

### 15.5. Đánh giá theo lớp và theo miền

Báo macro-F1, per-class precision/recall, confusion matrix, calibration và metric theo source/time/segment. Accuracy tổng có thể tăng trong khi lớp hiếm giảm mạnh.

## 16. Kiểm soát pseudo-label và tránh confirmation bias

Pseudo-labeling có vòng lặp:

1. Fit mô hình từ nhãn thật.
2. Dự đoán dữ liệu chưa nhãn.
3. Chọn dự đoán đạt tiêu chí.
4. Thêm pseudo-label vào train.
5. Huấn luyện lại.

Nếu mô hình sai tự tin, vòng lặp có thể củng cố sai lầm. Đây là confirmation bias.

### 16.1. Chỉ dùng pseudo-label sau khi kiểm tra

- Precision pseudo-label trên audit set.
- Precision theo từng lớp và nguồn.
- Số lượng pseudo-label mỗi lớp.
- Tỷ lệ mẫu bị bỏ qua do confidence thấp.
- Mức bất đồng giữa các seed/ensemble.
- Hiệu năng trên test độc lập qua từng vòng.

### 16.2. Không chọn threshold chỉ theo confidence

Threshold cao có thể giảm số lỗi nhưng cũng làm pseudo-label chỉ còn mẫu dễ và phổ biến. Threshold thấp tăng coverage nhưng có thể thêm nhiều nhãn sai. Cần đo trade-off theo lớp.

### 16.3. Giới hạn tốc độ mở rộng

Có thể thêm pseudo-label theo batch nhỏ, theo lớp và theo vòng. Nếu một vòng làm precision giảm, class distribution lệch mạnh hoặc validation xấu đi, dừng và quay lại mô hình tốt nhất đã lưu.

### 16.4. Lưu provenance

Mỗi pseudo-label nên lưu:

- Model/checkpoint version.
- Confidence hoặc score.
- Threshold và quy tắc chọn.
- Thời điểm tạo.
- Source/domain.
- Vòng pseudo-label.
- Trạng thái audit hoặc override.

Không ghi pseudo-label đè lên nhãn người gán. Giữ nhãn thật, pseudo-label và nhãn chưa xác minh thành các trường riêng.

## 17. Các lựa chọn khi giả định SSL không được đáp ứng

| Tình huống | Phương án nên xem xét |
|---|---|
| Tập có nhãn không đại diện | Lấy mẫu audit ngẫu nhiên/phân tầng; sửa quy trình gán nhãn |
| Nhãn quá ít ở lớp quan trọng | Active learning, expert labeling, class-specific data collection |
| Dữ liệu chưa nhãn khác domain | Domain adaptation, domain-specific validation hoặc loại nguồn không phù hợp |
| Có lớp chưa biết | Open-set recognition, OOD detection, unknown/review queue |
| Nhãn không nhất quán | Sửa ontology, adjudication và quality control |
| Cụm không phản ánh lớp | Supervised discriminative model; không ép cluster assumption |
| Augmentation đổi nhãn | Thiết kế augmentation bảo toàn ngữ nghĩa hoặc bỏ consistency loss |
| Concept drift | Thu thập nhãn mới, cập nhật target và retrain có kiểm định |
| Dữ liệu chưa nhãn nhiều nhiễu | Data cleaning, deduplication, filtering và kiểm tra nguồn |
| SSL không cải thiện baseline | Dùng supervised model đơn giản và đầu tư ngân sách nhãn |

### 17.1. Active learning không giống SSL

Active learning chọn những mẫu cần con người gán nhãn tiếp theo, ví dụ mẫu không chắc chắn hoặc có giá trị thông tin cao. SSL tận dụng mẫu chưa nhãn mà không cần nhãn người cho tất cả mẫu.

Hai cách có thể kết hợp: SSL khai thác cấu trúc dữ liệu, active learning bổ sung nhãn cho vùng mơ hồ hoặc lớp hiếm. Tuy nhiên, vẫn cần random audit để không chỉ lấy nhãn ở vùng mà mô hình hiện tại cho là khó.

### 17.2. Khi nào nên dừng SSL?

Dừng hoặc quay lại supervised baseline khi:

- Validation/test không cải thiện hoặc giảm ổn định qua nhiều seed.
- Precision pseudo-label thấp ở lớp quan trọng.
- Một lớp bị collapse hoặc biến mất khỏi pseudo-label.
- Dữ liệu chưa nhãn chủ yếu OOD hoặc source shift không xử lý được.
- Augmentation làm thay đổi ngữ nghĩa.
- Nhãn có chất lượng thấp đến mức mô hình không học được target nhất quán.
- Chi phí kiểm soát và rủi ro vượt lợi ích so với gán nhãn thêm.

## 18. Ví dụ Python: so sánh phân phối có nhãn và chưa nhãn

Ví dụ sau dùng feature số đã được chuẩn hóa/tiền xử lý phù hợp. Mục tiêu là chẩn đoán liệu hai nguồn có dễ phân biệt hay không. Nó không xác nhận concept shift và không thay thế việc kiểm tra theo feature hoặc phân khúc.

~~~python
import numpy as np

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# X_labeled: feature của tập có nhãn.
# X_unlabeled: feature của tập chưa nhãn.
# Cả hai có cùng cột, thứ tự cột và cách biểu diễn.
X_source = np.vstack([X_labeled, X_unlabeled])
y_source = np.concatenate([
    np.zeros(len(X_labeled), dtype=int),
    np.ones(len(X_unlabeled), dtype=int),
])

X_train, X_valid, y_train, y_valid = train_test_split(
    X_source,
    y_source,
    test_size=0.25,
    random_state=42,
    stratify=y_source,
)

source_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(max_iter=1000, class_weight="balanced"),
)
source_model.fit(X_train, y_train)

source_probability = source_model.predict_proba(X_valid)[:, 1]
source_auc = roc_auc_score(y_valid, source_probability)

print("Labeled-vs-unlabeled source AUC:", source_auc)
~~~

Diễn giải:

- AUC gần 0,5: classifier này khó phân biệt hai nguồn theo feature được cung cấp; không chứng minh hai phân phối hoàn toàn giống nhau.
- AUC cao: có khác biệt mà classifier học được; cần xem feature nào tạo khác biệt và nó có liên quan tới target không.
- Kết quả phụ thuộc cách split, độ đại diện và sức mạnh classifier. Một classifier quá yếu có thể không phát hiện shift phi tuyến.
- Không dùng source label này làm nhãn mục tiêu của mô hình chính.
- Nếu có nhiều bản ghi của cùng user, tài liệu hoặc thiết bị, hãy cân nhắc group split hoặc split theo thời gian để bản sao/gần bản sao không xuất hiện ở cả train và validation của source classifier.

## 19. Ví dụ Python: kiểm tra feature số bằng KS

Kolmogorov–Smirnov có thể so sánh hai phân phối liên tục theo từng feature. Đoạn mã dưới đây minh họa kiểm tra và hiệu chỉnh p-value cho nhiều phép thử bằng Benjamini–Hochberg.

~~~python
import pandas as pd
from scipy.stats import ks_2samp
from statsmodels.stats.multitest import multipletests

rows = []

for column in numeric_columns:
    left = X_labeled[column].dropna()
    right = X_unlabeled[column].dropna()

    if len(left) < 2 or len(right) < 2:
        continue

    statistic, p_value = ks_2samp(left, right)
    rows.append({
        "feature": column,
        "ks_statistic": statistic,
        "p_value": p_value,
    })

drift_report = pd.DataFrame(rows)

if not drift_report.empty:
    reject, adjusted_p, _, _ = multipletests(
        drift_report["p_value"],
        alpha=0.05,
        method="fdr_bh",
    )
    drift_report["adjusted_p_value"] = adjusted_p
    drift_report["flag"] = reject
    drift_report = drift_report.sort_values(
        ["adjusted_p_value", "ks_statistic"],
        ascending=[True, False],
    )

print(drift_report.head(20))
~~~

KS phát hiện khác biệt phân phối một chiều. Nó không phát hiện đầy đủ tương quan nhiều chiều và p-value có thể rất nhỏ khi số mẫu lớn dù effect size nhỏ. Hãy xem KS statistic, histogram/quantile, missing rate và ý nghĩa nghiệp vụ cùng nhau.

## 20. Ví dụ Python: audit pseudo-label theo lớp

Nếu có một tập audit được con người gán nhãn độc lập và đại diện, có thể ước lượng precision của pseudo-label được chọn. Không dùng test cuối để điều chỉnh threshold.

~~~python
import numpy as np
import pandas as pd

# audit_y: nhãn người gán trên audit set độc lập.
# pseudo_probability: xác suất dự đoán theo từng lớp trên audit set.
# class_names: tên lớp theo đúng thứ tự cột xác suất.
confidence = pseudo_probability.max(axis=1)
predicted_class = pseudo_probability.argmax(axis=1)
threshold = 0.95
selected = confidence >= threshold

audit = pd.DataFrame({
    "true_label": audit_y,
    "pseudo_label": predicted_class,
    "confidence": confidence,
    "selected": selected,
})

if selected.any():
    overall_precision = np.mean(
        audit.loc[selected, "true_label"].to_numpy()
        == audit.loc[selected, "pseudo_label"].to_numpy()
    )
    print("Selected pseudo-label precision:", overall_precision)

for class_id, class_name in enumerate(class_names):
    class_selected = selected & (predicted_class == class_id)
    if class_selected.sum() == 0:
        print(class_name, "no selected examples")
        continue

    class_precision = np.mean(
        audit.loc[class_selected, "true_label"].to_numpy() == class_id
    )
    print(
        class_name,
        "count=", int(class_selected.sum()),
        "precision=", float(class_precision),
    )
~~~

Audit set phải được lấy mẫu sao cho có thể diễn giải kết quả. Nếu audit chỉ gồm các mẫu score cao do chính mô hình chọn, precision ước lượng sẽ không đại diện cho toàn bộ dữ liệu chưa nhãn. Với sampling phân tầng không đồng đều, cần lưu xác suất chọn mẫu và dùng trọng số khi ước lượng metric tổng thể.

## 21. Quy trình quyết định có nên dùng SSL

Một quy trình thực hành:

1. Xác định target, ontology, thời điểm dự đoán và phân phối triển khai.
2. Kiểm tra chất lượng và nguồn của dữ liệu có nhãn/chưa nhãn.
3. Xem xét cơ chế chọn mẫu và độ bao phủ nhãn theo lớp/segment.
4. Đo khác biệt phân phối giữa các nguồn, thời gian và nhóm.
5. Kiểm tra cluster/manifold/neighbor assumptions trên audit set phù hợp.
6. Xác định lớp mới, OOD, class imbalance và label noise.
7. Huấn luyện supervised baseline trên tập có nhãn.
8. Chạy SSL ở quy mô thử nghiệm, lưu pseudo-label và provenance.
9. Đánh giá pseudo-label theo lớp và nguồn trên audit set.
10. So sánh SSL với baseline trên validation/test độc lập.
11. Mở rộng từng bước nếu hiệu quả ổn định; dừng nếu có dấu hiệu confirmation bias.
12. Theo dõi drift và lấy nhãn mới sau triển khai.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng dữ liệu chưa nhãn càng nhiều càng tốt | Thêm nguồn lệch/nhiễu làm mô hình giảm chất lượng | Kiểm tra nguồn, overlap và chất lượng trước |
| Xem tập có nhãn là mẫu ngẫu nhiên | Bỏ qua selection bias | Lưu cơ chế lấy mẫu và tạo audit set |
| Giả định một cụm tương ứng một lớp | Nhãn lan qua cụm nhiều lớp | Kiểm tra neighborhood purity theo lớp |
| Ép entropy thấp trên mọi mẫu | Mô hình tự tin sai ở vùng mơ hồ/OOD | Giữ unknown, kiểm tra density và calibration |
| Tin confidence cao là nhãn đúng | Confirmation bias | Audit pseudo-label theo lớp/nguồn |
| Gộp lớp mới vào lớp gần nhất | Làm nhiễm nhãn đã biết | Open-set/OOD queue và mở rộng ontology |
| Không kiểm tra class imbalance | Lớp phổ biến lấn át pseudo-label | Macro metrics, per-class threshold và sampling |
| Dùng augmentation không giữ nhãn | Consistency loss làm mất tín hiệu | Kiểm tra semantic invariance |
| Dùng test để tạo pseudo-label | Leakage và đánh giá lạc quan | Giữ test độc lập; ghi rõ transductive protocol |
| Dùng một phép drift test duy nhất | Bỏ sót shift nhiều chiều hoặc hiểu nhầm p-value | Kết hợp effect size, source classifier và audit |
| Retrain khi thấy drift mà không điều tra | Học cả lỗi pipeline hoặc lớp mới chưa hiểu | Kiểm tra dữ liệu, nguồn và nhãn trước |
| Không lưu provenance pseudo-label | Không truy nguyên được vòng tạo nhãn | Lưu model, confidence, threshold, thời điểm và source |

## 23. Bài tập thực hành

### Bài tập 1 — Dữ liệu chưa nhãn khác nguồn

Tập có nhãn gồm bài đăng tiếng Việt từ web trong sáu tháng. Tập chưa nhãn mới thu thập chủ yếu từ ứng dụng di động trong tuần gần đây; tỷ lệ emoji, viết tắt và nội dung rất ngắn cao hơn.

1. Những loại shift nào có thể xảy ra?
2. Vì sao source classifier AUC cao chưa đủ để kết luận SSL không dùng được?
3. Thiết kế audit và validation để quyết định có nên sử dụng dữ liệu mới.

### Bài tập 2 — Cluster không trùng lớp

Embedding tạo thành hai cụm rõ. Khi kiểm tra một tập audit, mỗi cụm đều chứa cả câu hỏi hợp lệ và quảng cáo; trong khi một lớp câu hỏi trải trên cả hai cụm.

1. Giả định nào bị nghi ngờ?
2. Vì sao label propagation có thể gây lỗi?
3. Nêu một cách kiểm tra và một phương án thay thế.

### Bài tập 3 — Pseudo-label mất cân bằng

Sau vòng pseudo-label đầu tiên, mô hình thêm 8.000 mẫu lớp A, 1.200 mẫu lớp B và chỉ 15 mẫu lớp C. Lớp C là lớp hiếm nhưng quan trọng.

1. Vì sao accuracy tổng có thể vẫn tăng?
2. Cần xem những metric và báo cáo nào?
3. Đề xuất cách xử lý trước khi chạy vòng tiếp theo.

### Bài tập 4 — Lớp mới xuất hiện

Một nhóm dữ liệu chưa nhãn chứa nội dung thuộc một dạng vi phạm mới chưa có trong ba lớp hiện tại. Mô hình dự đoán 92% là lớp quảng cáo.

1. Vì sao confidence 92% không đủ để chấp nhận pseudo-label?
2. Cần tạo trạng thái hoặc quy trình nào?
3. Khi nào nên mở rộng ontology?

### Bài tập 5 — Consistency và augmentation

Một mô hình phân loại nội dung độc hại dùng augmentation xóa ngẫu nhiên từ. Có trường hợp từ phủ định hoặc cụm từ quyết định mức độ vi phạm bị xóa.

1. Giả định nào của consistency regularization bị vi phạm?
2. Nêu cách sửa augmentation.
3. Thiết kế kiểm tra để xác nhận biến đổi bảo toàn nhãn.

## 24. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Có thể có covariate/source shift do thiết bị, định dạng và thời điểm; cũng có thể có label/prior shift hoặc concept shift nếu cách dùng ngôn ngữ thay đổi. Source AUC cao chỉ cho thấy hai nguồn phân biệt được theo feature, không chứng minh quan hệ nhãn khác nhau. Cần lấy mẫu audit ngẫu nhiên/phân tầng từ nguồn mới, gán nhãn theo cùng rubric, kiểm tra per-class precision/recall và đánh giá trên validation phản ánh triển khai. Nếu khác biệt chỉ ở feature không ảnh hưởng target, dữ liệu mới vẫn có thể hữu ích sau xử lý phù hợp.

### Đáp án Bài tập 2

Cluster assumption bị nghi ngờ vì mỗi cụm chứa nhiều lớp và một lớp trải qua nhiều cụm. Label propagation có thể lan nhãn quảng cáo sang câu hỏi hoặc ngược lại. Kiểm tra neighbor purity theo lớp và nguồn trên audit set; có thể dùng supervised discriminative model, feature ngữ nghĩa tốt hơn hoặc active learning thay vì ép graph smoothness.

### Đáp án Bài tập 3

Accuracy tổng có thể tăng vì lớp A chiếm đa số pseudo-label và mô hình tối ưu tốt lớp phổ biến. Cần xem precision/recall từng lớp, macro-F1, confusion matrix, số pseudo-label theo lớp, confidence calibration và kết quả trên audit set. Tạm dừng mở rộng; lấy nhãn bổ sung cho C, kiểm tra nguyên nhân thiếu coverage, dùng threshold/sampling theo lớp có kiểm chứng và đánh giá lại trước vòng tiếp theo.

### Đáp án Bài tập 4

Mô hình closed-set buộc chọn một trong ba lớp; confidence có thể cao dù mẫu thuộc lớp mới. Đưa mẫu vào unknown/review queue, kiểm tra OOD và lấy nhãn chuyên gia. Mở rộng ontology khi lớp mới có định nghĩa ổn định, đủ ví dụ và quy tắc gán nhãn nhất quán; sau đó cập nhật train/validation/test theo phiên bản nhãn mới.

### Đáp án Bài tập 5

Giả định augmentation bảo toàn ngữ nghĩa/nhãn bị vi phạm. Dùng augmentation có ràng buộc theo ngôn ngữ, tránh xóa token phủ định/từ khóa quan trọng hoặc dùng span masking chỉ ở vùng không quyết định nhãn. Lấy mẫu biến thể và yêu cầu người gán nhãn đánh giá tương đương; đo tỷ lệ đổi nhãn, kiểm tra theo lớp và dùng stress test trước khi bật consistency loss.

## 25. Checklist trước khi áp dụng học bán giám sát

- [ ] Đã định nghĩa target, ontology và phân phối triển khai.
- [ ] Đã xác định nguồn, thời điểm và cơ chế lấy mẫu của cả dữ liệu có nhãn/chưa nhãn.
- [ ] Đã kiểm tra schema, missing, duplicate, nhiễu và dữ liệu ngoài miền.
- [ ] Đã đo khác biệt phân phối theo feature, source, time và segment.
- [ ] Đã kiểm tra coverage của nhãn theo lớp và nhóm.
- [ ] Đã đánh giá selection bias và giữ một audit set đại diện.
- [ ] Đã kiểm tra cluster/manifold/smoothness assumptions theo mục tiêu.
- [ ] Đã kiểm tra class imbalance, label noise và lớp mới/OOD.
- [ ] Đã xác nhận augmentation giữ ngữ nghĩa.
- [ ] Đã huấn luyện supervised baseline.
- [ ] Đã giữ validation/test độc lập khỏi pseudo-label training.
- [ ] Đã đo pseudo-label precision/coverage theo lớp và nguồn.
- [ ] Đã lưu provenance và version của pseudo-label.
- [ ] Đã so sánh macro và per-class metrics trên dữ liệu đại diện.
- [ ] Đã đặt tiêu chí dừng và rollback khi confirmation bias xuất hiện.
- [ ] Đã cân nhắc active learning, domain adaptation hoặc thu thập nhãn bổ sung.
- [ ] Đã có kế hoạch theo dõi drift sau triển khai.

**Học bán giám sát chỉ có lợi khi cấu trúc của dữ liệu chưa nhãn hỗ trợ đúng mục tiêu phân loại.** Trước khi mở rộng pseudo-label hoặc áp dụng consistency loss, hãy kiểm tra phân phối, cơ chế chọn nhãn, cấu trúc lân cận, lớp hiếm, label noise và dữ liệu ngoài miền. Nếu các giả định không được đáp ứng, lựa chọn đúng có thể là sửa dữ liệu, lấy thêm nhãn, dùng active learning hoặc quay lại supervised baseline thay vì tiếp tục đưa thêm dữ liệu chưa nhãn vào mô hình.
