# Đánh giá theo cùng ngân sách gán nhãn và bộ test cố định

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với học bán giám sát (semi-supervised learning), mục tiêu là tận dụng một tập dữ liệu nhỏ có nhãn cùng một tập dữ liệu lớn chưa có nhãn. Muốn biết phần dữ liệu chưa gán nhãn có thực sự giúp ích hay không, ta phải thiết kế phép đánh giá công bằng.

Nếu mỗi phương pháp được cấp số nhãn khác nhau, hoặc được đánh giá trên các bộ test khác nhau, chênh lệch kết quả có thể đến từ dữ liệu chứ không phải thuật toán. Bài học này xây dựng một giao thức so sánh trong đó ngân sách gán nhãn được kiểm soát, các phương pháp dùng chung mẫu có nhãn ở từng mức ngân sách và mọi kết quả cuối cùng được đo trên cùng một bộ test cố định.

Sau bài học, bạn có thể:

1. Phân biệt tập train có nhãn, train chưa nhãn, validation và test.
2. Định nghĩa ngân sách gán nhãn và tính chi phí nhãn một cách nhất quán.
3. Thiết kế các mức ngân sách dùng cùng tập test và các tập nhãn lồng nhau.
4. So sánh supervised baseline với self-training và các phương pháp bán giám sát.
5. Chọn metric phù hợp khi dữ liệu mất cân bằng.
6. Báo cáo label-efficiency curve, độ biến thiên qua nhiều seed và số pseudo-label.
7. Tránh rò rỉ nhãn test, dữ liệu test và thông tin từ validation.

## 1. Vì sao cần giao thức đánh giá công bằng?

### 1.1. Học bán giám sát giải quyết bài toán nào?

Trong nhiều bài toán, dữ liệu đầu vào có thể thu thập tự động nhưng nhãn cần chuyên gia hoặc người gán nhãn. Ví dụ:

- Hàng triệu ảnh sản phẩm nhưng chỉ một phần nhỏ được phân loại.
- Nhật ký giao dịch nhiều nhưng chỉ một số trường hợp được xác minh gian lận.
- Văn bản lớn nhưng chỉ một phần được gán chủ đề hoặc cảm xúc.
- Dữ liệu cảm biến liên tục nhưng nhãn sự cố rất tốn công xác nhận.

Ta có:

- \(L=\{(x_i,y_i)\}_{i=1}^{n_L}\): tập có nhãn.
- \(U=\{x_j\}_{j=1}^{n_U}\): tập chưa có nhãn.
- \(V\): tập validation có nhãn.
- \(T\): tập test có nhãn.

Học bán giám sát dùng L và U để huấn luyện, trong khi nhãn validation dùng để lựa chọn cấu hình và nhãn test dùng để đánh giá cuối cùng.

### 1.2. Ngân sách nhãn ảnh hưởng trực tiếp kết quả

Giả sử phương pháp A dùng 100 nhãn và đạt F1=0,90, còn phương pháp B dùng 1.000 nhãn và đạt F1=0,93. Không thể kết luận B hiệu quả hơn về khả năng tận dụng dữ liệu nếu chi phí gán nhãn khác nhau gấp mười lần.

Ngược lại, nếu hai phương pháp cùng dùng 100 nhãn ban đầu, cùng tập chưa nhãn và cùng bộ test, chênh lệch kết quả phản ánh rõ hơn lợi ích của thuật toán và cách khai thác U.

### 1.3. Bộ test cố định có vai trò gì?

Bộ test cố định bảo đảm mọi phương pháp được đánh giá trên cùng đối tượng và cùng phân phối kiểm tra. Nếu thay test giữa các phương pháp, một phương pháp có thể gặp mẫu dễ hơn hoặc tỷ lệ lớp khác hơn.

Test phải được tách trước khi chọn nhãn huấn luyện, tiền xử lý, điều chỉnh ngưỡng và chọn mô hình. Nhãn test được giữ kín trong suốt quá trình phát triển.

## 2. Phân chia dữ liệu và quyền sử dụng

### 2.1. Bốn phần dữ liệu

| Phần dữ liệu | Nội dung | Được dùng để làm gì? |
|---|---|---|
| Labeled train (L) | Mẫu train có nhãn | Fit mô hình và tính loss có giám sát |
| Unlabeled train (U) | Mẫu train chưa có nhãn | Học cấu trúc dữ liệu, tạo pseudo-label hoặc consistency loss |
| Validation (V) | Mẫu có nhãn, cố định | Chọn siêu tham số, ngưỡng và checkpoint |
| Test (T) | Mẫu có nhãn, cố định và giữ kín | Đánh giá cuối cùng sau khi chốt phương pháp |

L và U phải đến từ phần train đã tách khỏi validation và test. Không lấy test rồi xóa cột nhãn để biến nó thành U trong giao thức inductive thông thường.

### 2.2. Inductive và transductive

Trong thiết lập **inductive**, mô hình chỉ được huấn luyện bằng L và U thuộc train; sau đó dự đoán các mẫu mới trong validation/test.

Trong thiết lập **transductive**, phương pháp có thể được phép nhìn thấy đặc trưng chưa nhãn của chính các mẫu test để khai thác cấu trúc dữ liệu, nhưng không được nhìn nhãn test. Đây là một giao thức khác và phải công bố rõ.

Không trộn hai thiết lập trong cùng một bảng kết quả. Nếu một phương pháp dùng đặc trưng test còn phương pháp khác không dùng, phép so sánh phải ghi rõ lợi thế thông tin đó.

### 2.3. Chia theo cấu trúc dữ liệu

Không phải lúc nào random split cũng phù hợp:

- Ảnh gần trùng hoặc nhiều ảnh từ cùng một người: chia theo người hoặc nhóm nguồn.
- Văn bản của cùng một khách hàng: cân nhắc giữ khách hàng trong cùng một split.
- Dữ liệu theo thời gian: train ở giai đoạn trước, validation và test ở giai đoạn sau.
- Dữ liệu từ nhiều bệnh viện/thiết bị: cân nhắc split theo cơ sở nếu mục tiêu là tổng quát hóa sang nơi mới.

Mục tiêu triển khai quyết định cách chia. Sau khi chốt, dùng đúng các split đó cho mọi phương pháp và mọi mức ngân sách.

## 3. Định nghĩa ngân sách gán nhãn

### 3.1. Ngân sách theo số mẫu

Cách đơn giản nhất là giới hạn số mẫu được con người gán nhãn:

\[
B=n_L.
\]

Ví dụ B=20, 50, 100, 250, 500. Mỗi phương pháp tại một mức B được cấp cùng số lượng nhãn huấn luyện.

### 3.2. Ngân sách theo chi phí

Trong thực tế, nhãn có thể có chi phí khác nhau. Gán nhãn một ảnh thông thường có thể nhanh, còn xác minh một hồ sơ chuyên môn có thể mất nhiều phút. Khi đó:

\[
B_{\text{cost}}=\sum_{i\in L} c_i,
\]

trong đó \(c_i\) là chi phí hoặc thời gian gán nhãn mẫu i.

Nếu dùng ngân sách chi phí, cần thống nhất cách đo và cùng quy tắc tính giữa các phương pháp. Không so sánh một phương pháp theo số mẫu với phương pháp khác theo thời gian mà không quy đổi.

### 3.3. Phân biệt nhãn thủ công và pseudo-label

Pseudo-label là nhãn do mô hình tự dự đoán cho mẫu chưa nhãn. Chúng không tiêu tốn một lượt gán nhãn thủ công, nhưng vẫn có chi phí tính toán và có nguy cơ sai.

Vì vậy, báo cáo ít nhất hai loại số lượng:

- **Human-labeled count/cost:** số nhãn hoặc chi phí con người đã dùng.
- **Pseudo-labeled count:** số mẫu U được gán nhãn tự động và đưa vào huấn luyện.

Không cộng pseudo-label vào ngân sách nhãn thủ công rồi kết luận mô hình dùng nhiều nhãn hơn. Cũng không được giấu số pseudo-label vì chúng cho biết thuật toán đã khai thác U đến mức nào.

### 3.4. Chi phí validation và test

Nhãn validation và test là chi phí đánh giá chung. Trong benchmark, có thể xem chúng là phần tài nguyên cố định, dùng giống nhau cho mọi phương pháp và không tính vào ngân sách huấn luyện B.

Nếu triển khai thực tế với ngân sách gán nhãn tổng thể, phải báo cáo riêng:

- Chi phí gán nhãn train.
- Chi phí validation dùng chung.
- Chi phí tạo bộ test chuẩn dùng chung.

Như vậy người đọc phân biệt được ngân sách huấn luyện với chi phí đánh giá toàn hệ thống.

## 4. Tạo các mức ngân sách công bằng

### 4.1. Cùng tập nhãn ở cùng một mức B

Ở mức B=100, tất cả phương pháp phải nhận đúng cùng 100 mẫu và nhãn tương ứng. Nếu supervised baseline dùng một nhóm 100 mẫu còn self-training dùng một nhóm khác, kết quả có thể chênh do độ khó của mẫu được chọn.

Quy tắc này đặc biệt quan trọng khi lớp hiếm hoặc có nhiều nhóm dữ liệu khác nhau.

### 4.2. Tập nhãn lồng nhau

Để vẽ label-efficiency curve, nên tạo các tập nhãn lồng nhau:

\[
L_{20}\subset L_{50}\subset L_{100}\subset L_{250}.
\]

Khi tăng ngân sách, chỉ thêm mẫu mới vào tập nhãn cũ. Cách này giúp giảm biến động do mỗi ngân sách dùng một tập mẫu hoàn toàn khác.

Nếu dùng stratified sampling, phải giữ tỷ lệ lớp phù hợp và lưu lại chỉ số mẫu được chọn. Với dữ liệu nhiều nhóm, có thể phân tầng theo lớp và nhóm quan trọng.

### 4.3. Lặp lại với nhiều seed

Một tập nhãn nhỏ có thể vô tình chứa nhiều mẫu dễ hoặc khó. Lặp lại việc lấy mẫu nhãn với nhiều seed giúp đo độ nhạy:

- Giữ nguyên test.
- Giữ nguyên validation.
- Giữ nguyên train pool và U.
- Với mỗi seed, chọn một tập nhãn theo cùng quy tắc.
- Cấp đúng tập nhãn đó cho mọi phương pháp.

Báo cáo trung bình và độ lệch chuẩn hoặc khoảng tin cậy. Không chọn seed có kết quả đẹp nhất để đại diện.

### 4.4. Ngân sách tăng dần và nested sampling

Với mỗi seed, tạo một thứ tự lấy mẫu có phân tầng. B=20 lấy 20 mẫu đầu; B=50 lấy 50 mẫu đầu; B=100 lấy 100 mẫu đầu. Các mức nhỏ vì vậy là tập con của mức lớn.

Điều này cho phép so sánh phương pháp tại cùng ngân sách và xem mức tăng hiệu năng khi bổ sung nhãn.

## 5. Các phương pháp cần so sánh

### 5.1. Supervised baseline

Huấn luyện mô hình chỉ bằng L. Đây là mốc bắt buộc để biết việc dùng U có tạo thêm lợi ích không.

Ví dụ: Logistic Regression, SVM, Random Forest hoặc mạng neural được fit bằng đúng tập L.

### 5.2. Self-training

Quy trình self-training:

1. Fit mô hình ban đầu trên L.
2. Dự đoán nhãn hoặc xác suất cho U.
3. Chọn pseudo-label theo ngưỡng tin cậy.
4. Thêm các mẫu được chọn vào tập huấn luyện.
5. Fit lại và lặp cho đến khi đạt số vòng hoặc điều kiện dừng.

Self-training có thể tăng độ phủ dữ liệu, nhưng pseudo-label sai có thể được củng cố qua các vòng. Cần báo cáo ngưỡng, số vòng, số pseudo-label và phân bố lớp được chọn.

### 5.3. Co-training

Co-training dùng hai góc nhìn (views) đủ bổ sung cho nhau. Hai mô hình học từ các view khác nhau và trao đổi những dự đoán tin cậy trên U.

Phương pháp này cần giả định hai view mang thông tin bổ sung và đủ điều kiện độc lập có điều kiện ở mức phù hợp. Nếu hai view gần như giống nhau hoặc cùng mắc lỗi, việc trao đổi nhãn có thể không giúp ích.

### 5.4. Consistency regularization

Consistency methods yêu cầu dự đoán ổn định khi áp dụng biến đổi hợp lý lên cùng một mẫu chưa nhãn. Ví dụ một ảnh sau khi crop nhẹ hoặc thay đổi màu nhỏ vẫn nên giữ lớp.

Các phương pháp như Mean Teacher hoặc FixMatch dùng biến đổi yếu/mạnh và mục tiêu consistency hoặc pseudo-label. Cần công bố cấu hình augmentation, ngưỡng và số bước huấn luyện vì chúng ảnh hưởng mạnh đến kết quả.

### 5.5. Graph-based methods

Graph-based semi-supervised learning xây dựng đồ thị mẫu, nối các điểm tương tự rồi lan truyền thông tin nhãn qua cấu trúc lân cận. Phương pháp dựa trên giả định mẫu gần nhau trong không gian biểu diễn thường có nhãn giống nhau.

Độ đo tương tự, số láng giềng và cách chuẩn hóa đồ thị phải được cố định hoặc chọn trên validation. Không được dùng nhãn test để điều chỉnh đồ thị.

### 5.6. Fully supervised reference

Nếu có thể, huấn luyện thêm một mô hình dùng toàn bộ nhãn train như mốc tham khảo về hiệu năng khi nguồn nhãn không còn là nút thắt. Đây là upper reference, không phải phép so sánh cùng ngân sách với các phương pháp bán giám sát.

## 6. Kiểm soát các yếu tố ảnh hưởng đến công bằng

### 6.1. Cùng tập dữ liệu và tiền xử lý

Mọi phương pháp phải dùng cùng phiên bản dữ liệu, cùng định nghĩa mẫu và cùng split. Tiền xử lý học tham số từ dữ liệu phải được fit trong phạm vi được phép.

Với phép chuẩn hóa, imputation hoặc chọn đặc trưng:

- Không fit trên validation/test.
- Nếu dùng U để fit phép biến đổi không giám sát, phải ghi rõ.
- Để so sánh thuật toán thuần túy, có thể dùng cùng preprocessing fit trên L cho mọi phương pháp.
- Nếu mục tiêu là so sánh pipeline hoàn chỉnh, cho phép SSL dùng U trong preprocessing nhưng phải giữ điều kiện đó nhất quán giữa các phương pháp SSL.

### 6.2. Cùng ngân sách tuning

Một phương pháp không nên được thử hàng trăm cấu hình trong khi baseline chỉ dùng tham số mặc định. Cần quy định trước:

- Không gian siêu tham số.
- Số lần thử hoặc ngân sách tính toán.
- Quy tắc chọn theo validation.
- Số epoch, early stopping và lịch learning rate.

Ngân sách nhãn và ngân sách tính toán là hai khía cạnh khác nhau. Hãy báo cáo cả hai nếu chênh lệch đáng kể.

### 6.3. Cùng điều kiện dừng

Với phương pháp lặp như self-training, cần ghi rõ số vòng tối đa, điều kiện dừng và cách xử lý khi không có pseudo-label đạt ngưỡng.

Với mô hình neural, cần dùng cùng quy tắc early stopping dựa trên validation và không chọn checkpoint bằng test.

### 6.4. Kiểm soát mất cân bằng lớp

Nếu lớp hiếm, stratified labeled subset giúp tránh trường hợp một ngân sách nhỏ không có mẫu lớp hiếm. Tuy nhiên, phân bố thực tế của U và test cần được giữ nguyên theo mục tiêu triển khai.

Không cân bằng lại test để làm metric đẹp hơn. Nếu dùng class weights hoặc threshold tuning, chỉ chọn chúng bằng train/validation và dùng cùng quy tắc công bố.

## 7. Chọn metric và báo cáo kết quả

### 7.1. Không chỉ dùng accuracy

Với dữ liệu mất cân bằng, accuracy cao có thể chỉ phản ánh mô hình đoán lớp đa số. Nên chọn metric theo mục tiêu:

- **Balanced accuracy:** trung bình recall của các lớp.
- **Macro-F1:** tính F1 từng lớp rồi lấy trung bình, mỗi lớp có trọng số ngang nhau.
- **Precision/Recall theo lớp:** cho biết loại sai lầm cụ thể.
- **PR-AUC / Average Precision:** hữu ích khi lớp dương hiếm và cần đánh giá xếp hạng.
- **ROC-AUC:** đo khả năng xếp hạng trên nhiều ngưỡng, nhưng có thể trông lạc quan khi lớp dương rất hiếm.

Chọn metric chính trước khi xem kết quả test. Metric phụ giúp hiểu hành vi nhưng không nên thay metric chính sau khi biết phương pháp nào thắng.

### 7.2. Bảng kết quả theo ngân sách

Một bảng benchmark nên có dạng:

| Ngân sách nhãn B | Supervised baseline | Self-training | Consistency method |
|---:|---:|---:|---:|
| 20 | mean ± std | mean ± std | mean ± std |
| 50 | mean ± std | mean ± std | mean ± std |
| 100 | mean ± std | mean ± std | mean ± std |
| 250 | mean ± std | mean ± std | mean ± std |

Mỗi ô là metric chính trên cùng test, được tổng hợp qua các seed. Ghi rõ số lần chạy và định nghĩa độ lệch chuẩn hoặc khoảng tin cậy.

### 7.3. Label-efficiency curve

Vẽ hiệu năng theo ngân sách nhãn:

\[
Score=f(B).
\]

Trục ngang là số nhãn hoặc chi phí nhãn; trục dọc là metric chính. Một phương pháp bán giám sát hữu ích khi đạt hiệu năng cao hơn với cùng B, hoặc đạt một ngưỡng chất lượng với ít nhãn hơn.

Có thể báo cáo:

- Mức cải thiện so với supervised baseline tại từng B.
- Ngân sách nhỏ nhất để đạt một ngưỡng chất lượng đã định.
- Diện tích dưới đường cong trong miền ngân sách được khảo sát.
- Độ ổn định qua seed và nhóm dữ liệu.

Không ngoại suy đường cong ra ngoài các ngân sách đã thử nếu chưa có bằng chứng.

### 7.4. So sánh theo cặp trên cùng test

Vì các mô hình dự đoán cùng một tập test, nên phân tích chênh lệch theo từng mẫu hoặc bootstrap theo mẫu test để ước lượng độ bất định của chênh lệch metric. Khi nhiều seed tạo ra nhiều mô hình, báo cáo cả biến động do lấy tập nhãn và biến động do mẫu test.

Không coi các lần chạy trên cùng test là các bộ test độc lập. Khi kiểm định nhiều phương pháp hoặc nhiều ngân sách, cần lưu ý vấn đề so sánh nhiều lần.

## 8. Theo dõi pseudo-label

### 8.1. Số lượng và tỷ lệ được chọn

Tại mỗi vòng self-training, ghi:

- Số mẫu U ban đầu.
- Số mẫu được gán pseudo-label.
- Tỷ lệ U được chọn.
- Số vòng huấn luyện.
- Phân bố pseudo-label theo lớp.

Một mô hình chọn rất nhiều pseudo-label không đồng nghĩa nó chọn đúng. Độ phủ cao có thể đi kèm lỗi nhãn lớn.

### 8.2. Confidence threshold

Ngưỡng tin cậy cao thường giảm số pseudo-label nhưng có thể tăng độ chính xác của các nhãn được chọn. Ngưỡng thấp tăng độ phủ nhưng dễ đưa nhiễu vào train.

Chọn ngưỡng trên validation hoặc theo quy tắc đã định trước. Không dùng nhãn test để tìm ngưỡng pseudo-label.

### 8.3. Class-wise threshold

Nếu xác suất mô hình lệch về lớp đa số, một ngưỡng chung có thể khiến pseudo-label của lớp hiếm rất ít. Có thể cân nhắc ngưỡng theo lớp, nhưng phải chọn bằng validation và báo cáo số lượng được chọn ở từng lớp.

Không ép số pseudo-label mỗi lớp bằng nhau nếu điều đó mâu thuẫn phân phối thực tế hoặc giả định bài toán. Có thể dùng prior adjustment hoặc calibration khi có cơ sở.

### 8.4. Chất lượng pseudo-label trong benchmark

Trong benchmark có nhãn thật ẩn cho U, sau khi khóa toàn bộ quyết định có thể thực hiện phân tích phụ để ước lượng precision của pseudo-label. Phân tích này chỉ nhằm giải thích hành vi, không được đưa nhãn thật của U trở lại quá trình huấn luyện hoặc chọn siêu tham số.

Trong triển khai thực tế, nhãn thật của U không có sẵn; khi đó chỉ báo cáo số lượng, confidence, phân bố lớp và kiểm tra thủ công một mẫu được phép.

## 9. Quy trình benchmark đề xuất

### 9.1. Trước khi chạy

1. Chốt phiên bản dữ liệu và định nghĩa đơn vị mẫu.
2. Tách train pool, validation và test theo mục tiêu tổng quát hóa.
3. Khóa bộ test và lưu chỉ số mẫu.
4. Chọn metric chính, metric phụ và ngân sách nhãn.
5. Định nghĩa cách lấy mẫu nhãn có phân tầng và các seed.
6. Chốt phương pháp, không gian tuning và ngân sách tính toán.

### 9.2. Với mỗi seed và ngân sách

1. Tạo tập nhãn \(L_B\) từ train pool.
2. Định nghĩa U là phần còn lại của train pool chưa được gán nhãn.
3. Cung cấp đúng \(L_B\), U và validation cho mọi phương pháp theo giao thức.
4. Fit supervised baseline trên \(L_B\).
5. Fit các phương pháp bán giám sát trên cùng \(L_B\) và U.
6. Chọn cấu hình bằng validation.
7. Ghi số pseudo-label, thời gian, số vòng và cấu hình.

### 9.3. Sau khi hoàn tất

1. Đóng băng cấu hình đã chọn.
2. Chạy dự đoán trên cùng bộ test cố định.
3. Tính metric đã định trước.
4. Tổng hợp theo seed và ngân sách.
5. Vẽ label-efficiency curve.
6. Phân tích lỗi theo lớp và nhóm dữ liệu.
7. Ghi rõ giới hạn, giao thức inductive/transductive và chi phí.

Test chỉ nên được mở cho đánh giá sau khi các quyết định đã chốt. Nếu thay đổi mô hình dựa trên kết quả test, bộ test đó đã trở thành một phần của quá trình phát triển; cần một test mới để đánh giá không thiên lệch.

## 10. Thực hành Python với scikit-learn

### 10.1. Tạo split cố định

Ví dụ dùng dữ liệu phân loại nhị phân mất cân bằng. Ta chia train pool, validation và test một lần; mọi phương pháp sau đó dùng chung các split:

```python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split

X, y = make_classification(
    n_samples=3000,
    n_features=20,
    n_informative=8,
    n_redundant=4,
    weights=[0.85, 0.15],
    flip_y=0.02,
    class_sep=1.0,
    random_state=11,
)

# Test được tách một lần và giữ cố định.
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=21,
)

# Validation cũng cố định, chỉ dùng để chọn cấu hình.
X_train_pool, X_val, y_train_pool, y_val = train_test_split(
    X_dev,
    y_dev,
    test_size=0.20,
    stratify=y_dev,
    random_state=22,
)
```

Trong benchmark thật, cần lưu chỉ số mẫu và phiên bản split để các nhóm nghiên cứu có thể tái lập chính xác. Nếu dữ liệu có nhóm hoặc thời gian, thay random split bằng group/time split phù hợp.

### 10.2. Lấy cùng tập nhãn cho hai phương pháp

Ở ví dụ này, ngân sách là 60 nhãn. Ta lấy mẫu có phân tầng một lần; phần còn lại của train pool chỉ cung cấp đặc trưng chưa nhãn:

```python
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

label_idx, unlabeled_idx = train_test_split(
    np.arange(len(y_train_pool)),
    train_size=60,
    stratify=y_train_pool,
    random_state=23,
)

X_labeled = X_train_pool[label_idx]
y_labeled = y_train_pool[label_idx]
X_unlabeled = X_train_pool[unlabeled_idx]

# Fit scaler chỉ trên L để hai phương pháp dùng cùng phép biến đổi.
scaler = StandardScaler()
X_labeled_scaled = scaler.fit_transform(X_labeled)
X_unlabeled_scaled = scaler.transform(X_unlabeled)
X_val_scaled = scaler.transform(X_val)
X_test_scaled = scaler.transform(X_test)
```

Không sử dụng nhãn của phần unlabeled_idx trong huấn luyện. Trong thực tế, nên tách riêng đối tượng chứa nhãn thật để tránh vô tình truyền vào pipeline bán giám sát.

### 10.3. Fit supervised baseline và self-training

Hai mô hình dùng cùng 60 mẫu có nhãn. Self-training được phép khai thác đặc trưng của U và tự tạo pseudo-label:

```python
from sklearn.linear_model import LogisticRegression
from sklearn.semi_supervised import SelfTrainingClassifier
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    f1_score,
)

supervised = LogisticRegression(max_iter=2000)
supervised.fit(X_labeled_scaled, y_labeled)

self_training = SelfTrainingClassifier(
    estimator=LogisticRegression(max_iter=2000),
    criterion="threshold",
    threshold=0.85,
    max_iter=10,
)
self_training.fit(
    X_labeled_scaled,
    y_labeled,
    X_unlabeled=X_unlabeled_scaled,
)

def evaluate(model, X_eval, y_eval):
    probability = model.predict_proba(X_eval)[:, 1]
    prediction = model.predict(X_eval)
    return {
        "macro_f1": f1_score(
            y_eval, prediction, average="macro"
        ),
        "balanced_accuracy": balanced_accuracy_score(
            y_eval, prediction
        ),
        "average_precision": average_precision_score(
            y_eval, probability
        ),
    }

supervised_val = evaluate(supervised, X_val_scaled, y_val)
self_training_val = evaluate(self_training, X_val_scaled, y_val)

print("Supervised validation:", supervised_val)
print("Self-training validation:", self_training_val)
print(
    "Pseudo-labeled samples:",
    int(np.sum(self_training.labeled_iter_ > 0)),
)
```

Ngưỡng 0,85 chỉ là cấu hình minh họa. Trong thực nghiệm, có thể chọn threshold bằng validation nhưng phải dùng cùng quy tắc tuning đã công bố. Thuộc tính labeled_iter_ lớn hơn 0 đếm các mẫu được gán pseudo-label sau vòng khởi tạo; các nhãn ban đầu có iteration bằng 0.

### 10.4. Chốt cấu hình rồi đánh giá trên test cố định

Sau khi đã chọn siêu tham số và ngưỡng bằng validation, khóa cấu hình của từng phương pháp. Sau đó đánh giá tất cả phương pháp đã chốt trên cùng test:

```python
test_results = {
    "Supervised": evaluate(
        supervised, X_test_scaled, y_test
    ),
    "Self-training": evaluate(
        self_training, X_test_scaled, y_test
    ),
}

for method, metrics in test_results.items():
    print(method, metrics)
```

Không chọn mô hình hoặc ngưỡng dựa trên các kết quả test vừa in. Nếu đã chạy test nhiều lần trong quá trình phát triển rồi điều chỉnh phương pháp theo kết quả đó, bộ test đã trở thành một phần của quá trình phát triển; cần một test mới để đánh giá không thiên lệch.

## 11. Mở rộng thành label-efficiency curve

### 11.1. Các mức ngân sách

Thử nhiều mức B, ví dụ 20, 40, 60, 100, 200. Với mỗi seed, tạo một thứ tự lấy mẫu có phân tầng rồi lấy các prefix để các tập nhãn lồng nhau.

Pseudo-code:

```python
budgets = [20, 40, 60, 100, 200]
seeds = [3, 7, 11, 19, 23]

for seed in seeds:
    # Tạo một thứ tự phân tầng trên train pool.
    # Mỗi B lấy B chỉ số đầu; cùng tập đó cấp cho mọi phương pháp.
    for budget in budgets:
        labeled_indices = make_nested_stratified_indices(
            y_train_pool,
            budget=budget,
            seed=seed,
        )
        # U là phần còn lại của train pool.
        # Fit baseline và SSL, chọn cấu hình bằng validation.
        # Lưu metric trên test cố định sau khi khóa cấu hình.
        pass
```

make_nested_stratified_indices là hàm giả định cần tự triển khai theo quy tắc lấy mẫu phân tầng; đoạn trên mô tả cấu trúc vòng lặp, không phải hàm có sẵn trong scikit-learn. Mỗi seed phải dùng cùng chỉ số nhãn cho mọi phương pháp tại cùng B.

### 11.2. Tổng hợp nhiều seed

Với metric \(M_{b,s}\) tại ngân sách b và seed s:

\[
\bar M_b=\frac{1}{S}\sum_{s=1}^{S}M_{b,s},
\]

\[
SD_b=\sqrt{\frac{1}{S-1}\sum_{s=1}^{S}(M_{b,s}-\bar M_b)^2}.
\]

Báo cáo mean ± SD giúp thấy cả hiệu năng trung bình lẫn độ nhạy với cách chọn nhãn. Nếu có đủ lần chạy, có thể báo cáo khoảng tin cậy; cần nêu cách tính và đơn vị lấy mẫu.

### 11.3. Mức cải thiện so với baseline

Tại ngân sách b:

\[
\Delta M_b=M_b^{SSL}-M_b^{Supervised}.
\]

Với metric càng lớn càng tốt, \(\Delta M_b>0\) biểu thị SSL tốt hơn baseline. Nếu metric là loss hoặc error thì chiều diễn giải đảo lại.

Một kết quả tốt nên thể hiện cải thiện nhất quán qua nhiều seed hoặc ở các mức ngân sách quan trọng, thay vì chỉ thắng tại một điểm ngẫu nhiên.

### 11.4. AULC

Area Under the Label-efficiency Curve (AULC) tóm tắt hiệu năng trên miền ngân sách đã khảo sát. Có thể xấp xỉ diện tích bằng quy tắc hình thang sau khi xác định rõ trục ngân sách:

\[
AULC\approx\sum_{i=1}^{K-1}
\frac{M(B_i)+M(B_{i+1})}{2}(B_{i+1}-B_i).
\]

Nếu muốn so sánh các miền ngân sách khác nhau, cần chuẩn hóa trục hoặc chỉ so sánh trên cùng miền. AULC không thay thế bảng kết quả ở từng ngân sách vì hai đường cong có thể giao nhau.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Mỗi phương pháp dùng tập nhãn khác nhau | Khác biệt do độ khó mẫu, không chỉ do thuật toán | Cùng chỉ số mẫu tại mỗi B |
| Thay test theo từng phương pháp | So sánh trên các bài kiểm tra khác nhau | Khóa một test cố định |
| Dùng nhãn test để chọn threshold | Test trở thành dữ liệu tuning | Chọn bằng validation |
| Đưa test features vào U mà không công bố | Trộn inductive và transductive | Tách và ghi rõ giao thức |
| Chỉ báo cáo một ngân sách | Không thấy hiệu quả tiết kiệm nhãn | Vẽ label-efficiency curve |
| Chỉ chạy một seed | Kết quả phụ thuộc may rủi của mẫu nhãn | Lặp nhiều seed |
| Chỉ dùng accuracy khi mất cân bằng | Che giấu lỗi ở lớp hiếm | Macro-F1, balanced accuracy, PR-AUC |
| Không báo pseudo-label count | Không biết SSL khai thác U đến đâu | Báo số lượng và phân bố lớp |
| Tính pseudo-label là nhãn thủ công | Sai lệch định nghĩa ngân sách | Báo riêng hai loại nhãn |
| Baseline không được tuning tương đương | So sánh thiếu công bằng | Cùng ngân sách tuning và validation |
| Fit preprocessing trên test | Leakage | Fit trong phạm vi train được phép |
| Chọn seed đẹp nhất | Báo cáo lạc quan | Tổng hợp tất cả seed đã định trước |

## 13. Bài tập tự luyện

**Bài 1 — Ngân sách nhãn.** Hai phương pháp đều dùng 50 nhãn train, nhưng phương pháp A dùng thêm 500 pseudo-label còn B không dùng. Có thể nói A đã dùng 550 nhãn thủ công không? Cần báo cáo những con số nào?

**Bài 2 — Tập nhãn chung.** Vì sao ở B=100, supervised baseline và self-training phải nhận đúng cùng 100 mẫu có nhãn?

**Bài 3 — Bộ test cố định.** Một nhóm dùng test A cho supervised và test B cho SSL. Vì sao chênh lệch metric không còn là so sánh đáng tin?

**Bài 4 — Validation và test.** Vai trò của validation khác test như thế nào? Khi nào được xem kết quả test?

**Bài 5 — Nested subsets.** Giải thích vì sao \(L_{20}\subset L_{50}\subset L_{100}\) hữu ích khi vẽ label-efficiency curve.

**Bài 6 — Mất cân bằng.** Vì sao macro-F1 hoặc balanced accuracy có thể phù hợp hơn accuracy khi lớp dương chỉ chiếm 2%?

**Bài 7 — Pseudo-label.** Ngưỡng confidence quá thấp có thể gây vấn đề gì? Ngưỡng quá cao có thể gây vấn đề gì?

**Bài 8 — Transductive.** Một phương pháp dùng đặc trưng không nhãn của test nhưng không dùng nhãn test. Có được so trực tiếp với phương pháp inductive không? Cần công bố điều gì?

**Bài 9 — Nhiều seed.** Nếu SSL chỉ thắng supervised ở một seed trong mười seed, bạn sẽ báo cáo và diễn giải thế nào?

**Bài 10 — Thiết kế benchmark.** Hãy nêu quy trình tối thiểu để so sánh supervised baseline và self-training tại các ngân sách 20, 50 và 100 nhãn với một bộ test cố định.

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Không. A dùng 50 nhãn thủ công và 500 pseudo-label tự động. Báo riêng human-labeled count/cost, pseudo-labeled count và chi phí tính toán.
2. Để loại trừ khác biệt do độ khó hoặc phân bố của mẫu được gán nhãn; khi đó khác biệt chủ yếu đến từ cách học và khai thác U.
3. Hai test có thể khác độ khó, tỷ lệ lớp và nhóm mẫu. Dùng cùng một test cố định để so sánh trực tiếp.
4. Validation dùng chọn siêu tham số, threshold và checkpoint; test dùng đánh giá cuối sau khi khóa quyết định. Không dùng test để điều chỉnh.
5. Các mức ngân sách tăng dần chỉ bổ sung nhãn mới, giảm biến động do thay tập mẫu hoàn toàn khác nhau và giúp quan sát hiệu quả của mỗi nhãn bổ sung.
6. Accuracy có thể cao chỉ nhờ đoán lớp đa số. Macro-F1 và balanced accuracy cho các lớp trọng số ngang nhau hơn; PR-AUC hữu ích để xem chất lượng xếp hạng lớp hiếm.
7. Ngưỡng thấp có thể nhận nhiều pseudo-label sai; ngưỡng cao có thể bỏ sót phần lớn U hoặc chỉ chọn lớp đa số. Chọn trên validation và báo coverage theo lớp.
8. Chỉ so sánh nếu mục tiêu benchmark cho phép transductive. Phải công bố rằng test features đã được dùng trong huấn luyện không giám sát và không dùng nhãn test.
9. Báo mean, SD hoặc khoảng tin cậy qua cả mười seed, cùng chênh lệch so với baseline; không chỉ chọn seed thắng. Có thể phân tích độ nhạy theo seed.
10. Khóa train pool, validation và test; tạo tập nhãn lồng nhau 20/50/100; mỗi mức dùng cùng chỉ số nhãn cho hai phương pháp; giữ U là phần còn lại của train pool; chọn cấu hình trên validation; chạy cả hai trên test cố định; lặp nhiều seed và báo metric cùng pseudo-label count.

</details>

## 14. Tổng kết

Đánh giá học bán giám sát cần kiểm soát lượng nhãn con người cung cấp và giữ bộ test giống nhau giữa các phương pháp. Ở mỗi ngân sách, mọi phương pháp phải nhận cùng mẫu có nhãn; các mức ngân sách nên dùng tập lồng nhau và được lặp qua nhiều seed. Nhãn validation/test là chi phí đánh giá chung, cần được phân biệt với ngân sách nhãn huấn luyện.

Supervised baseline là mốc bắt buộc; self-training, co-training, consistency methods và graph-based methods có thể khai thác U theo những giả định khác nhau. Pseudo-label không phải nhãn thủ công, nhưng số lượng, độ phủ và phân bố lớp của chúng cần được báo cáo. Với dữ liệu mất cân bằng, hãy chọn metric như macro-F1, balanced accuracy hoặc PR-AUC theo mục tiêu.

Một benchmark đáng tin cậy khóa split và test trước khi thử nghiệm, chọn cấu hình bằng validation, cấp cùng ngân sách tuning, lặp nhiều seed và trình bày label-efficiency curve. Chỉ mở test sau khi quyết định đã chốt; công bố rõ thiết lập inductive hay transductive, ngân sách nhãn, số pseudo-label và chi phí tính toán để người đọc đánh giá đúng lợi ích của học bán giám sát.
