# Phân tích feature importance và thiên lệch theo số lượng giá trị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích feature importance dựa trên mức giảm impurity trong cây quyết định.
2. Tính và diễn giải Mean Decrease in Impurity (MDI) ở một nút, một cây và một rừng cây.
3. Giải thích vì sao đặc trưng có nhiều giá trị phân biệt (high cardinality) thường được ưu tiên trong split-based importance.
4. Phân biệt importance nội tại của cây với permutation importance, drop-column importance và các phương pháp giải thích như SHAP.
5. Nhận diện ảnh hưởng của đặc trưng tương quan, biến định danh, mã danh mục, one-hot encoding và nhóm danh mục hiếm.
6. Thiết kế thí nghiệm kiểm tra thiên lệch bằng dữ liệu có tín hiệu và đặc trưng nhiễu.
7. Sử dụng scikit-learn để đo, tổng hợp và so sánh importance trên dữ liệu đánh giá độc lập.
8. Đưa ra quyết định giữ, gộp, biến đổi hoặc loại đặc trưng dựa trên bằng chứng thay vì chỉ nhìn thứ hạng importance.

Bài thuộc chương **Cây quyết định** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Cây quyết định có thể cung cấp một thước đo importance thuận tiện từ các lần chia nút. Tuy nhiên, thước đo này có thiên lệch đáng kể: những đặc trưng có nhiều giá trị khác nhau thường có nhiều cơ hội tạo ra split làm giảm impurity trên mẫu huấn luyện.

## 1. Vì sao cần phân tích feature importance?

Giả sử một nền tảng học trực tuyến xây dựng cây quyết định để dự đoán học viên có tiếp tục học trong tuần tới hay không. Bộ dữ liệu có các đặc trưng:

- **study_minutes_7d:** tổng số phút học trong 7 ngày trước cutoff.
- **active_days_7d:** số ngày có hoạt động.
- **completed_lessons_7d:** số bài học đã hoàn thành.
- **device_type:** loại thiết bị.
- **campaign_code:** mã chiến dịch giới thiệu học viên.
- **student_id:** mã định danh học viên.

Sau khi huấn luyện, mô hình báo student_id hoặc campaign_code có importance rất cao. Có thể kết luận chúng là những tín hiệu quan trọng nhất không?

Chưa thể. student_id có nhiều giá trị phân biệt. Cây có thể tìm thấy một ngưỡng hoặc một nhóm ID giúp chia dữ liệu huấn luyện thành các phần có nhãn khác nhau do ngẫu nhiên. Khi số lượng giá trị ứng viên tăng, số cách thử split cũng tăng; một vài split có thể giảm impurity tốt trên train dù không khái quát hóa sang học viên mới.

Feature importance là công cụ để đặt câu hỏi và điều tra mô hình. Nó không tự chứng minh:

- Đặc trưng có quan hệ nhân quả với nhãn.
- Đặc trưng sẽ hữu ích trên dữ liệu tương lai.
- Thứ hạng importance phản ánh chính xác mức đóng góp duy nhất của từng biến.
- Một đặc trưng có importance thấp là hoàn toàn vô dụng.

## 2. Cây quyết định chọn split như thế nào?

Ở mỗi nút, cây tìm một phép chia dữ liệu thành các nhánh sao cho các nhóm con “thuần” hơn theo tiêu chí đã chọn.

Với phân loại, các tiêu chí phổ biến là:

### 2.1. Gini impurity

\[
Gini(t)=1-\sum_{k=1}^{K}p_{k|t}^{2},
\]

trong đó \(p_{k|t}\) là tỷ lệ mẫu lớp \(k\) tại nút \(t\).

- Gini bằng 0 khi nút chỉ chứa một lớp.
- Gini tăng khi các lớp trộn lẫn hơn.

### 2.2. Entropy

\[
H(t)=-\sum_{k=1}^{K}p_{k|t}\log_2 p_{k|t}.
\]

Entropy bằng 0 khi nút thuần lớp. Với cùng phân phối lớp, entropy đo mức bất định theo log xác suất.

### 2.3. Regression impurity

Trong cây hồi quy, tiêu chí thường dựa trên phương sai hoặc sai số bình phương trong các nút con. Split tốt làm giảm độ phân tán của giá trị mục tiêu trong từng nhóm.

### 2.4. Mức giảm impurity của một split

Giả sử nút cha \(t\) có \(N_t\) mẫu, được chia thành nút trái \(L\) và nút phải \(R\). Với dữ liệu không dùng sample weight, mức giảm impurity có trọng số:

\[
\Delta I(t)=
\frac{N_t}{N}
\left[
I(t)
-\frac{N_L}{N_t}I(L)
-\frac{N_R}{N_t}I(R)
\right],
\]

trong đó \(N\) là số mẫu ở gốc cây và \(I\) là Gini, entropy hoặc tiêu chí impurity tương ứng.

Một split tốt tạo ra các nút con thuần hơn, khiến phần trong ngoặc dương và lớn. Hệ số \(N_t/N\) làm split ở nút có nhiều mẫu đóng góp nhiều hơn split ở nút sâu chỉ chứa ít mẫu.

## 3. Mean Decrease in Impurity (MDI)

**Mean Decrease in Impurity (MDI)** cộng mức giảm impurity có trọng số của tất cả nút dùng một đặc trưng để chia.

Với đặc trưng \(j\):

\[
MDI_j=\sum_{t:\,v(t)=j}\Delta I(t),
\]

trong đó \(v(t)\) là đặc trưng được dùng tại nút \(t\).

Sau đó, các giá trị thường được chuẩn hóa để tổng importance của các đặc trưng bằng 1:

\[
FI_j=\frac{MDI_j}{\sum_r MDI_r}.
\]

Nếu cây không có split nào làm giảm impurity, tổng bằng 0 và không có thứ hạng importance hữu ích.

### 3.1. Diễn giải

Nếu một cây có:

| Đặc trưng | MDI chuẩn hóa |
|---|---:|
| study_minutes_7d | 0,48 |
| active_days_7d | 0,27 |
| completed_lessons_7d | 0,18 |
| device_type | 0,07 |

thì trong cấu trúc cây đã huấn luyện, 48% tổng mức giảm impurity được quy cho các split dùng study_minutes_7d.

Không nên diễn giải thành “48% nguyên nhân ngừng học đến từ số phút học” hoặc “tăng một phút học làm rủi ro giảm 48%”. MDI là phân bổ mức giảm impurity của mô hình, không phải hệ số tác động hay phần trăm nguyên nhân.

### 3.2. MDI trong Random Forest

Với Random Forest, mỗi cây có thể chọn split khác nhau trên bootstrap sample và tập đặc trưng ứng viên. Importance của rừng thường là trung bình importance của các cây, sau đó chuẩn hóa.

Trong scikit-learn, thuộc tính **feature_importances_** của cây và rừng dựa trên mức giảm impurity. Đây là cách tính nhanh, nhưng mang theo các thiên lệch của tiêu chí split.

## 4. Vì sao high cardinality tạo thiên lệch?

**Cardinality** của một đặc trưng là số giá trị phân biệt mà đặc trưng đó có thể nhận trong dữ liệu.

Ví dụ:

- device_type có thể có 3 giá trị.
- course_level có thể có 4 giá trị.
- campaign_code có thể có hàng trăm mã.
- student_id có thể gần như duy nhất cho mỗi học viên.
- Một đặc trưng liên tục có thể có hàng nghìn giá trị khác nhau.

### 4.1. Nhiều giá trị tạo nhiều cơ hội thử split

Với một đặc trưng liên tục có \(m\) giá trị phân biệt được sắp xếp, cây thường có thể thử các ngưỡng giữa các giá trị liền kề. Khi \(m\) lớn, số ngưỡng ứng viên có thể lớn.

Với biến phân loại, số cách chia danh mục thành các nhóm có thể tăng rất nhanh theo số lượng danh mục. Chi tiết cách duyệt split phụ thuộc thuật toán và cách mã hóa.

Khi thử nhiều cách chia, xác suất tìm thấy một split có mức giảm impurity cao do trùng hợp ngẫu nhiên cũng tăng. Đây là một dạng **selection bias**: thuật toán chọn kết quả tốt nhất trong nhiều ứng viên, nên biến có nhiều ứng viên được hưởng lợi.

### 4.2. Đặc trưng nhiễu có cardinality cao

Giả sử random_score được tạo độc lập với nhãn:

- Một biến nhị phân nhiễu chỉ có thể tạo một cách chia cơ bản.
- Một biến liên tục nhiễu có hàng trăm hoặc hàng nghìn ngưỡng ứng viên.

Ngay cả khi cả hai không chứa thông tin dự đoán thật, biến liên tục có nhiều ngưỡng hơn có cơ hội tìm được split trông có vẻ tốt trên train. Nếu cây dùng split đó, MDI sẽ cộng mức giảm impurity vào importance của biến.

Trên dữ liệu độc lập, split ngẫu nhiên này thường không tái hiện được, nên permutation importance trên tập đánh giá có thể gần 0.

### 4.3. Thiên lệch không đồng nghĩa mọi biến nhiều giá trị đều xấu

Một đặc trưng liên tục như số phút học có thể thực sự hữu ích và có nhiều giá trị. Vấn đề là MDI có xu hướng ưu tiên biến có nhiều cơ hội chia, kể cả khi một phần lợi ích quan sát được chỉ do nhiễu.

Không nên loại mọi biến cardinality cao. Cần kiểm tra xem tín hiệu có lặp lại trên validation/test và có ý nghĩa nghiệp vụ hay không.

### 4.4. ID và mã gần duy nhất

ID thường không mang khoảng cách hoặc thứ tự có ý nghĩa. Nếu đưa ID vào cây, nó có thể tạo các nhóm nhỏ hoặc split ghi nhớ mẫu huấn luyện.

Trước khi dùng một trường cardinality cao, hãy hỏi:

- Đây là định danh hay một thuộc tính đo lường?
- Giá trị có sẵn tại thời điểm dự đoán không?
- Có thể mã hóa nhãn hoặc quy trình thu thập không?
- Giá trị mới ở production có xuất hiện không?
- Có thể chứng minh lợi ích trên đối tượng hoặc thời gian chưa thấy không?

## 5. Ví dụ minh họa thiên lệch bằng dữ liệu nhiễu

Ta tạo một nhãn phụ thuộc vào signal, còn hai biến binary_noise và continuous_noise hoàn toàn ngẫu nhiên. Biến nhiễu liên tục có nhiều giá trị phân biệt hơn biến nhị phân. Sau đó chia dữ liệu thành train/test, fit Random Forest trên train, lấy MDI từ mô hình và đo permutation importance trên test. Mã thực hành đầy đủ nằm ở mục 15.

Kỳ vọng khi đọc kết quả:

- signal phải có đóng góp dự đoán rõ ràng vì nhãn được tạo từ tín hiệu này.
- Hai biến nhiễu có thể nhận MDI dương do cây tìm được split có vẻ hữu ích trong train.
- continuous_noise có nhiều ngưỡng hơn nên có thêm cơ hội tìm split ngẫu nhiên.
- Permutation importance trên test của các biến nhiễu thường gần 0 nếu mô hình không khái quát hóa tín hiệu ngẫu nhiên.

Kết quả số cụ thể phụ thuộc seed, phiên bản thư viện và cấu hình cây. Đây là thí nghiệm để quan sát hiện tượng, không phải định luật rằng mọi lần chạy đều cho đúng một thứ hạng.

## 6. Các yếu tố khác làm MDI khó diễn giải

Cardinality là một nguồn thiên lệch quan trọng, nhưng không phải nguồn duy nhất.

### 6.1. Đặc trưng tương quan

Nếu study_minutes_7d và active_days_7d cùng đo mức độ tham gia, cây có thể chọn một biến ở nút trên rồi dùng biến còn lại ít hơn.

Kết quả:

- Importance có thể tập trung vào một biến dù cả hai đều mang thông tin.
- Khi đổi seed hoặc mẫu bootstrap, cây có thể chọn biến thay thế và thứ hạng đổi.
- MDI riêng lẻ có thể đánh giá thấp biến tương quan không được chọn.

### 6.2. Đặc trưng có nhiều giá trị nhưng số mẫu mỗi giá trị ít

Một mã chiến dịch có hàng trăm danh mục, nhưng phần lớn chỉ xuất hiện một vài lần. Cây có thể tạo split dựa trên các nhóm nhỏ, dễ học nhiễu và khó khái quát hóa.

### 6.3. Độ sâu và kích thước lá

Cây sâu có nhiều cơ hội tạo split và ghi nhớ những nhóm nhỏ. Các tham số như max_depth, min_samples_leaf, min_samples_split và pruning ảnh hưởng cấu trúc cây và importance.

Giới hạn độ sâu hoặc tăng số mẫu tối thiểu ở lá có thể giảm overfit, nhưng không bảo đảm loại bỏ hoàn toàn cardinality bias.

### 6.4. Mất cân bằng lớp và sample weight

Impurity phụ thuộc phân bố lớp trong nút. Khi lớp hiếm, một split có thể thay đổi mạnh thành phần lớp ở một nhánh nhỏ. class_weight hoặc sample_weight thay đổi trọng số hiệu dụng của mẫu và do đó thay đổi impurity decrease.

Khi so sánh importance, cần ghi lại tiêu chí split, class weight, sample weight và cách lấy mẫu.

## 7. Cách đọc feature_importances_ đúng cách

Khi dùng feature_importances_, hãy kiểm tra:

1. Mô hình được fit trên tập nào?
2. Dùng criterion nào (Gini, entropy, squared error...)?
3. Cây sâu đến đâu và kích thước lá nhỏ nhất là bao nhiêu?
4. Có biến cardinality cao, ID hoặc mã thời gian nào không?
5. Có các biến tương quan hoặc nhiều cột one-hot cùng một trường gốc không?
6. Importance có ổn định qua seed/fold không?
7. Kết quả có được xác nhận bằng dữ liệu held-out không?

Không nên chỉ xuất bảng top-10 MDI rồi kết luận top-10 là những yếu tố quan trọng nhất trong thế giới thực.

## 8. Permutation importance: đo mức phụ thuộc trên dữ liệu đánh giá

Permutation importance đo mức giảm hiệu năng khi xáo trộn giá trị của một đặc trưng.

Với score \(S\) mà giá trị càng cao càng tốt:

\[
PI_j=S_{\text{baseline}}-
S_{\text{permuted }j}.
\]

Quy trình:

1. Fit mô hình trên train.
2. Đo score baseline trên validation hoặc test.
3. Xáo trộn cột \(j\) trên tập đánh giá, giữ nguyên các cột khác.
4. Đo lại score.
5. Lặp nhiều lần và báo trung bình cùng độ dao động.

Nếu xáo trộn làm score giảm mạnh, mô hình phụ thuộc vào thông tin của cột đó trên tập đánh giá.

### 8.1. Vì sao permutation ít bị cardinality bias hơn MDI?

Permutation importance không đếm số ngưỡng hoặc số split mà một biến có thể tạo ra. Nó hỏi một câu khác: nếu phá vỡ quan hệ giữa cột này và nhãn trên dữ liệu đánh giá, hiệu năng thay đổi bao nhiêu?

Do đó, nó ít bị thiên lệch trực tiếp theo số lượng giá trị phân biệt như MDI. Nhưng kết quả vẫn có thể sai lệch nếu:

- Tính trên train thay vì dữ liệu held-out.
- Tập đánh giá quá nhỏ hoặc không đại diện.
- Có leakage trong đặc trưng.
- Các biến tương quan có thể thay thế nhau.
- Phép hoán vị tạo ra tổ hợp dữ liệu phi thực tế.

### 8.2. Diễn giải dấu

- PI dương lớn: xáo trộn làm score giảm, mô hình phụ thuộc vào đặc trưng.
- PI gần 0: xáo trộn ít ảnh hưởng đến score trong tập đang xét.
- PI âm: score sau xáo trộn tốt hơn; có thể do nhiễu lấy mẫu, biến gây hại, hoặc sai số ngẫu nhiên.

Với metric dạng loss, cần chú ý quy ước dấu. Trong scikit-learn, scorer thường được chọn theo hướng score càng cao càng tốt, ví dụ neg_log_loss.

## 9. Permutation importance với đặc trưng tương quan

Permutation riêng lẻ có thể đánh giá thấp hai đặc trưng tương quan:

- Mô hình học được hai biến có thông tin gần giống nhau.
- Khi xáo trộn biến thứ nhất, biến thứ hai vẫn giữ tín hiệu.
- Score giảm ít nên importance riêng của biến thứ nhất thấp.
- Khi xáo trộn biến thứ hai, biến thứ nhất vẫn thay thế tương tự.

### 9.1. Permutation theo nhóm

Nếu nhiều cột cùng đại diện một khái niệm, có thể xáo trộn chúng cùng một hoán vị hàng để giữ quan hệ nội bộ trong nhóm, rồi đo score:

- Nhóm hành vi học: số phút, số ngày hoạt động, số bài hoàn thành.
- Nhóm nội dung: chủ đề, cấp độ, thời lượng.
- Nhóm mã chiến dịch: các cột được tạo từ cùng nguồn chiến dịch.

Đây là phép đo giá trị của cả nhóm trong mô hình hiện tại. Nó không phân bổ công bằng importance cho từng thành viên trong nhóm.

### 9.2. Conditional permutation

Trong một số bài toán, xáo trộn độc lập phá vỡ quan hệ tự nhiên giữa các đặc trưng. Conditional permutation cố gắng hoán vị một biến trong điều kiện các biến liên quan để tạo dữ liệu hợp lý hơn.

Phương pháp này phức tạp hơn, phụ thuộc mô hình điều kiện và cách lấy mẫu. Nó không phải phép thay thế tự động cho permutation thông thường; cần mô tả rõ cách thực hiện và giả định.

## 10. Drop-column importance

Drop-column đo mức thay đổi hiệu năng khi bỏ một đặc trưng rồi **huấn luyện lại** mô hình.

Với score càng cao càng tốt:

\[
\Delta_j=S_{\text{full}}-
S_{\text{without }j}.
\]

Ưu điểm:

- Đo giá trị bổ sung của đặc trưng trong quy trình fit lại.
- Cho phép các biến còn lại thích nghi khi một biến bị loại.
- Hữu ích khi permutation riêng lẻ bị ảnh hưởng bởi biến tương quan.

Hạn chế:

- Tốn thời gian vì phải fit lại mô hình nhiều lần.
- Kết quả phụ thuộc split, tuning và ngân sách tìm siêu tham số.
- Nếu bỏ một cột làm thay đổi đáng kể pipeline, cần giữ quy trình so sánh nhất quán.

Nên dùng cùng các fold và cùng ngân sách tuning cho mô hình đầy đủ và mô hình rút gọn. Không dùng test cuối để lặp đi lặp lại quá trình lựa chọn đặc trưng.

## 11. SHAP và phương pháp giải thích mô hình cây

SHAP phân bổ phần đóng góp của các đặc trưng vào dự đoán theo khái niệm Shapley value.

Có thể xem:

- **Local explanation:** đặc trưng nào đẩy một dự đoán cụ thể lên hoặc xuống.
- **Global summary:** trung bình độ lớn tuyệt đối của đóng góp qua nhiều mẫu.
- **Dependence plot:** quan hệ giữa giá trị đặc trưng và đóng góp dự đoán.

Với mô hình cây, TreeSHAP có thể tính hiệu quả cho nhiều loại cây.

Tuy nhiên:

- SHAP giải thích dự đoán của mô hình, không chứng minh quan hệ nhân quả.
- Đặc trưng tương quan làm việc phân bổ đóng góp phụ thuộc vào cách định nghĩa nền và giả định về phụ thuộc.
- Giá trị SHAP có thể phân bổ tín hiệu chung giữa các biến tương quan.
- SHAP không tự động loại bỏ mọi thiên lệch do dữ liệu, cách mã hóa hoặc quá trình huấn luyện.

Không xem SHAP là “đáp án đúng tuyệt đối” để thay MDI. Hãy dùng nó như một góc nhìn bổ sung, đối chiếu với permutation, ablation và kiến thức nghiệp vụ.

## 12. Cardinality và biến phân loại

Biến phân loại nhiều danh mục cần được xử lý cẩn thận.

### 12.1. Ordinal encoding

Giả sử các danh mục bronze, silver, gold có thứ tự nghiệp vụ thật. Ordinal encoding có thể hợp lý nếu thứ tự và ý nghĩa được xác định.

Nhưng nếu campaign_A, campaign_B, campaign_C chỉ là tên mã, gán số 1, 2, 3 tạo thứ tự giả. Cây sẽ chia theo ngưỡng số, ví dụ code <= 2, và coi nhóm mã theo thứ tự đó là có ý nghĩa.

### 12.2. One-hot encoding

One-hot tạo một cột nhị phân cho mỗi danh mục. Cách này tránh áp đặt thứ tự giả, nhưng một biến gốc có hàng trăm danh mục sẽ tạo hàng trăm cột.

Khi đọc importance:

- Không xem từng dummy column như một đặc trưng nghiệp vụ độc lập.
- Có thể cộng importance của các dummy cùng nguồn để có tổng importance theo biến gốc.
- Việc cộng này giúp gom nhóm nhưng **không xóa hết cardinality bias**: biến có nhiều dummy vẫn có nhiều cơ hội tham gia split.
- Permutation trên cột gốc trong pipeline có thể đo tác động của toàn bộ biến phân loại cùng lúc.

### 12.3. Rare category và nhóm danh mục hiếm

Danh mục xuất hiện rất ít mẫu thường làm split thiếu ổn định. Có thể:

- Gộp danh mục hiếm thành nhóm OTHER theo ngưỡng được xác định từ train.
- Dùng encoder hỗ trợ nhóm category ít gặp nếu phiên bản thư viện cho phép.
- Giữ chính sách xử lý category chưa từng thấy ở inference.
- Theo dõi tỷ lệ unknown và phân phối category sau triển khai.

Ngưỡng gộp phải được fit bên trong từng fold train. Nếu tính tần suất trên toàn bộ train + validation/test trước khi chia, sẽ rò rỉ thông tin về phân phối tập đánh giá.

### 12.4. Target encoding

Target encoding thay danh mục bằng thống kê liên quan đến nhãn, ví dụ tỷ lệ lớp dương của từng category. Với category hiếm, thống kê dễ cực đoan và overfit.

Nếu dùng:

- Tính encoding out-of-fold cho các dòng train.
- Dùng smoothing hoặc shrinkage về prior chung.
- Fit mapping chỉ trên train của mỗi fold.
- Category mới dùng fallback đã định nghĩa.
- Không tính target mean trên chính nhãn của dòng đang được encode.

Target encoding có thể giúp mô hình xử lý danh mục cardinality cao, nhưng cần chống leakage nghiêm ngặt. Nó không phải cách tự động làm importance công bằng.

## 13. Giảm cardinality bias trong thiết kế mô hình

Không có một tham số đơn lẻ loại bỏ hoàn toàn thiên lệch. Có thể kết hợp nhiều biện pháp:

### 13.1. Loại định danh không có ý nghĩa dự đoán

Loại student_id, transaction ID hoặc mã cấp phát nếu chúng chỉ định danh và không có quy tắc tổng quát hóa hợp lệ. Nếu một ID chứa thông tin nghiệp vụ thực, cần tạo đặc trưng có ý nghĩa rõ thay vì dùng trực tiếp mã thô.

### 13.2. Kiểm soát độ phức tạp cây

Các tham số thường cân nhắc:

- max_depth: giới hạn độ sâu.
- min_samples_split: số mẫu tối thiểu để tiếp tục chia nút.
- min_samples_leaf: số mẫu tối thiểu ở lá.
- max_leaf_nodes: giới hạn số lá.
- max_features: giới hạn số đặc trưng được xem xét ở mỗi split.
- ccp_alpha: pruning theo độ phức tạp.

Các giới hạn này giảm khả năng cây ghi nhớ nhiễu, nhưng không biến MDI thành thước đo không thiên lệch. Cần chọn bằng validation.

### 13.3. Gộp hoặc mã hóa lại danh mục

Gộp category hiếm theo logic nghiệp vụ hoặc tần suất train có thể giảm số split ứng viên và tăng độ ổn định. Cần tránh gộp các danh mục khác biệt quan trọng chỉ để giảm cardinality.

### 13.4. Dùng importance trên held-out

Báo cáo permutation importance trên validation/test đại diện bên cạnh MDI. Nếu MDI cao nhưng permutation gần 0, đó là dấu hiệu cần điều tra khả năng overfit, leakage hoặc cardinality bias.

### 13.5. Dùng phương pháp split ít thiên lệch hơn khi phù hợp

Một số phương pháp cây như conditional inference trees tách bước chọn biến và chọn điểm chia nhằm giảm thiên lệch chọn biến do số split ứng viên. Việc dùng chúng phụ thuộc thư viện và yêu cầu dự án; không mặc định chúng thay thế được kiểm định trên dữ liệu ngoài train.

## 14. Quy trình phân tích importance có hệ thống

Một quy trình thực tế:

1. **Xác định mục tiêu:** nhãn, cutoff, đơn vị mẫu, metric chính và bối cảnh sử dụng.
2. **Kiểm kê đặc trưng:** kiểu dữ liệu, số giá trị phân biệt, tỷ lệ unique, tỷ lệ hiếm, vai trò ID và thời điểm khả dụng.
3. **Chia dữ liệu đúng cách:** group/time split khi nhiều dòng thuộc cùng thực thể hoặc mục tiêu dự đoán tương lai.
4. **Fit cây baseline:** ghi lại criterion, depth, leaf size, class weight và seed.
5. **Đọc MDI:** xem tổng thể và kiểm tra các biến cardinality cao đứng đầu.
6. **Đo permutation:** dùng validation đại diện và lặp nhiều lần.
7. **Phân tích nhóm tương quan:** permutation theo nhóm hoặc drop-column khi cần.
8. **Kiểm tra ý nghĩa:** xem định nghĩa, leakage, proxy và tính sẵn có tại cutoff.
9. **Lặp qua fold/seed/thời gian:** kiểm tra độ ổn định của thứ hạng và hiệu năng.
10. **Ghi quyết định:** giữ, gộp, biến đổi, loại hoặc cần thêm dữ liệu; nêu bằng chứng.

Nếu đã dùng validation nhiều lần để chọn đặc trưng, cần giữ một test set cuối cùng chưa được dùng cho lựa chọn để ước lượng hiệu năng tổng quát hóa.

## 15. Thực hành Python: so sánh MDI và permutation

Đoạn mã sau tạo một tín hiệu có ích và hai biến nhiễu. Nó minh họa vì sao không nên dựa duy nhất vào feature_importances_.

~~~python
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(42)
n_samples = 4000

signal = rng.normal(size=n_samples)
binary_noise = rng.integers(0, 2, size=n_samples)
continuous_noise = rng.normal(size=n_samples)
label_noise = rng.normal(scale=0.8, size=n_samples)

y = ((signal + label_noise) > 0).astype(int)

X = pd.DataFrame({
    "signal": signal,
    "binary_noise": binary_noise,
    "continuous_noise": continuous_noise,
})

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.3,
    stratify=y,
    random_state=42,
)

forest = RandomForestClassifier(
    n_estimators=300,
    min_samples_leaf=5,
    random_state=42,
    n_jobs=-1,
)
forest.fit(X_train, y_train)

mdi = pd.Series(
    forest.feature_importances_,
    index=X.columns,
    name="mdi",
)

permutation = permutation_importance(
    forest,
    X_test,
    y_test,
    scoring="roc_auc",
    n_repeats=30,
    random_state=42,
    n_jobs=-1,
)

comparison = pd.DataFrame({
    "mdi": mdi,
    "permutation_mean": permutation.importances_mean,
    "permutation_std": permutation.importances_std,
}).sort_values("mdi", ascending=False)

print("Unique values:")
print(X.nunique())
print(comparison)
~~~

Đọc kết quả theo hướng:

- signal có quan hệ được thiết kế với nhãn nên cần thể hiện đóng góp dự đoán.
- Hai biến nhiễu có thể nhận MDI dương do cây tìm được split có vẻ hữu ích trong train.
- continuous_noise có nhiều ngưỡng hơn nên có thêm cơ hội tìm split ngẫu nhiên.
- Permutation importance trên test của biến nhiễu thường gần 0 nếu mô hình không khái quát hóa tín hiệu ngẫu nhiên.

Kết quả số phụ thuộc seed, phiên bản thư viện và cấu hình. Không nên chấm bài bằng một con số importance cố định.

## 16. Thực hành Python: gộp importance của one-hot và permutation cột gốc

Khi dùng one-hot encoding, một biến phân loại tạo ra nhiều cột. Đoạn mã sau cộng MDI của các dummy cùng biến gốc, sau đó đo permutation trên cột gốc của DataFrame validation.

Giả sử X_train/y_train và X_valid/y_valid đã được chia theo thời gian hoặc nhóm phù hợp với bài toán, và các DataFrame vẫn chứa các cột gốc trước biến đổi.

~~~python
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

numeric_columns = [
    "study_minutes_7d",
    "active_days_7d",
]
categorical_columns = [
    "device_type",
    "campaign_code",
]

preprocessor = ColumnTransformer([
    ("num", "passthrough", numeric_columns),
    ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_columns),
])

pipeline = Pipeline([
    ("preprocess", preprocessor),
    ("forest", RandomForestClassifier(
        n_estimators=300,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=-1,
    )),
])

pipeline.fit(X_train, y_train)

mdi_values = pipeline.named_steps["forest"].feature_importances_
mdi_by_source = {
    name: float(mdi_values[index])
    for index, name in enumerate(numeric_columns)
}

encoder = pipeline.named_steps["preprocess"].named_transformers_["cat"]
offset = len(numeric_columns)

for column, categories in zip(categorical_columns, encoder.categories_):
    width = len(categories)
    mdi_by_source[column] = float(mdi_values[offset:offset + width].sum())
    offset += width

permutation = permutation_importance(
    pipeline,
    X_valid,
    y_valid,
    scoring="roc_auc",
    n_repeats=30,
    random_state=42,
    n_jobs=-1,
)

comparison = pd.DataFrame({
    "mdi_grouped": pd.Series(mdi_by_source),
    "permutation_mean": pd.Series(
        permutation.importances_mean,
        index=X_valid.columns,
    ),
    "permutation_std": pd.Series(
        permutation.importances_std,
        index=X_valid.columns,
    ),
}).sort_values("permutation_mean", ascending=False)

print(comparison)
~~~

Đoạn cộng MDI giả định encoder không dùng drop và không gộp category bằng min_frequency/max_categories, để số cột đầu ra khớp số phần tử trong encoder.categories_. Nếu thay cấu hình encoder, cần xây dựng ánh xạ cột đầu ra chính xác thay vì dùng phép cộng offset này.

Permutation ở đây nhận DataFrame gốc nên khi xáo trộn campaign_code, toàn bộ giá trị danh mục của biến được xáo trộn cùng nhau trước khi đi qua encoder. Đây là cách thuận tiện để đánh giá biến gốc như một nhóm.

Lưu ý: cộng các dummy giúp báo cáo theo biến gốc, nhưng tổng MDI vẫn có thể bị ảnh hưởng bởi số danh mục. Hãy đối chiếu với permutation trên held-out.

## 17. Bảng diễn giải kết quả và hướng điều tra

| MDI | Permutation trên held-out | Cách diễn giải cần kiểm tra |
|---|---|---|
Cao | Cao | Mô hình dùng đặc trưng và thông tin có ích trên tập đánh giá; vẫn cần kiểm tra leakage/ý nghĩa |
Cao | Gần 0 | Có thể là cardinality bias, overfit, leakage đã không lặp lại hoặc tín hiệu trùng với biến khác |
Thấp | Cao | Có thể biến bị biến tương quan thay thế trong split-based importance; xem grouped permutation/drop-column |
Thấp | Thấp | Chưa thấy đóng góp trong mô hình và tập đánh giá hiện tại; xem mục tiêu, nhóm con và chất lượng dữ liệu |
Dao động mạnh qua fold | Dao động mạnh qua fold | Tín hiệu hoặc cấu trúc mẫu chưa ổn định; cần thêm dữ liệu hay kiểm tra drift |

Các hàng trên là gợi ý điều tra, không phải quy tắc tự động để giữ hoặc loại cột. Cần xem metric tổng thể, độ bất định, cỡ mẫu và mục tiêu triển khai.

## 18. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
Xem MDI là mức độ quan trọng thật của biến | MDI phản ánh split của mô hình đã fit | Đối chiếu held-out permutation và ý nghĩa nghiệp vụ |
Ưu tiên biến nhiều giá trị chỉ vì đứng đầu MDI | Nhiều ngưỡng tạo nhiều cơ hội split ngẫu nhiên | Kiểm tra cardinality và khả năng khái quát hóa |
Dùng ID làm đặc trưng | Cây có thể ghi nhớ mẫu train | Loại ID hoặc tạo đặc trưng có ý nghĩa |
Xếp hạng từng dummy độc lập | Một biến gốc bị phân tán qua nhiều cột | Tổng hợp theo nguồn và permutation cột gốc |
Cộng dummy rồi kết luận bias đã hết | Tổng MDI vẫn có thể tăng theo số danh mục | Đối chiếu permutation và ablation |
Permutation trên train | Đánh giá lại dữ liệu đã fit | Dùng validation/test độc lập |
Bỏ qua biến tương quan | Importance riêng lẻ có thể thấp | Permutation theo nhóm hoặc drop-column |
Gộp category trước khi chia tập | Rò rỉ phân phối validation/test | Fit grouping trong từng fold train |
Target encoding trên toàn bộ train | Nhãn của chính mẫu lọt vào encoding | Out-of-fold encoding và smoothing |
Chỉ giới hạn depth rồi tin MDI | Giảm overfit nhưng không loại hết bias | Đánh giá lại trên held-out |
Diễn giải importance như nhân quả | Nhầm lẫn dự đoán với tác động | Dùng thiết kế nghiên cứu nhân quả khi cần |

## 19. Bài tập thực hành

### Bài tập 1 — Nhận diện cardinality bias

Một cây quyết định được huấn luyện với bốn đặc trưng:

| Đặc trưng | Số giá trị phân biệt |
|---|---:|
| study_minutes_7d | 850 |
| device_type | 3 |
| campaign_code | 120 |
| student_id | 4.000 |

MDI xếp student_id đứng đầu, sau đó campaign_code. Hai biến này không có định nghĩa nghiệp vụ giải thích được.

1. Nêu cơ chế khiến hai biến có thể nhận MDI cao.
2. Vì sao chưa thể kết luận chúng có giá trị dự đoán?
3. Đề xuất ba phép kiểm tra trước khi quyết định.

### Bài tập 2 — Đọc hai loại importance

Một mô hình có kết quả:

| Đặc trưng | MDI | Permutation ROC-AUC drop |
|---|---:|---:|
| study_minutes_7d | 0,42 | 0,11 |
| campaign_code | 0,31 | 0,002 |
| active_days_7d | 0,12 | 0,08 |

1. Đặc trưng nào có dấu hiệu cardinality bias hoặc overfit?
2. Vì sao campaign_code cần được điều tra?
3. Có thể kết luận active_days_7d không quan trọng chỉ vì MDI thấp không?

### Bài tập 3 — One-hot encoding

Biến course_topic có 80 danh mục và được one-hot thành 80 cột. Một số dummy có MDI cao, nhiều dummy có MDI bằng 0.

1. Vì sao không nên đọc 80 dummy như 80 khái niệm nghiệp vụ riêng?
2. Cách tổng hợp MDI theo biến gốc là gì?
3. Vì sao cần permutation trên cột course_topic gốc?

### Bài tập 4 — Đặc trưng tương quan

study_minutes_7d và active_days_7d tương quan mạnh. MDI tập trung gần hết vào biến thứ nhất. Permutation riêng lẻ của mỗi biến đều giảm ROC-AUC rất ít, nhưng permutation cả nhóm làm ROC-AUC giảm rõ.

1. Giải thích kết quả.
2. Đề xuất cách báo cáo đóng góp của nhóm.
3. Vì sao không nên loại cả hai theo permutation riêng lẻ?

### Bài tập 5 — Thiết kế quy trình đánh giá

Bạn cần đánh giá một cây dự đoán nguy cơ ngừng hoạt động. Mỗi học viên có nhiều snapshot theo tuần; dữ liệu chứa student_id, campaign_code, số phút học và nhãn của tuần tiếp theo.

1. Nên chia train/test theo dòng ngẫu nhiên hay theo thời gian/nhóm? Giải thích theo mục tiêu.
2. Nêu cách ngăn leakage từ snapshot tương lai.
3. Thiết kế phép so sánh MDI, permutation và drop-column.
4. Nêu các chỉ số cần báo cáo ngoài feature importance.

## 20. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

student_id có gần như một giá trị riêng cho mỗi mẫu, còn campaign_code có nhiều danh mục. Cây có thể thử nhiều ngưỡng/nhóm và tìm được split làm giảm impurity trên train do ngẫu nhiên. MDI cao không chứng minh khả năng dự đoán cho ID hoặc chiến dịch mới.

Có thể:

- Kiểm tra định nghĩa và thời điểm khả dụng, loại ID định danh nếu không có ý nghĩa.
- So sánh MDI với permutation trên test hoặc validation độc lập.
- Group split theo học viên hoặc time split nếu mục tiêu là dự đoán tương lai.
- Thử mô hình bỏ các trường này và đo drop-column trên cùng fold.
- Kiểm tra độ ổn định qua seed/fold.

### Đáp án Bài tập 2

campaign_code có MDI cao nhưng permutation gần 0, là dấu hiệu mô hình dùng các split có vẻ hữu ích trên train nhưng không cải thiện score trên dữ liệu đánh giá. Cardinality cao, category hiếm hoặc leakage theo quy trình là các giả thuyết cần kiểm tra. active_days_7d có MDI thấp nhưng permutation drop 0,08, cho thấy biến vẫn hữu ích trên held-out; có thể biến tương quan khác đã nhận phần lớn MDI.

### Đáp án Bài tập 3

80 dummy là các mức của cùng một trường nghiệp vụ, không phải 80 khái niệm độc lập. Có thể cộng MDI của toàn bộ dummy để tạo tổng importance cho course_topic. Tuy nhiên, tổng này vẫn chịu ảnh hưởng cardinality. Permutation trên cột gốc làm xáo trộn toàn bộ category của trường và đo tác động tổng thể của biến trong pipeline.

### Đáp án Bài tập 4

Hai biến thay thế thông tin cho nhau. Cây chọn một biến trong các split nên MDI tập trung vào biến đó; permutation riêng lẻ vẫn còn biến kia giữ tín hiệu; permutation nhóm phá hủy thông tin chung nên score giảm. Báo cáo cả MDI từng biến, permutation riêng và permutation nhóm, cùng phân tích tương quan. Không loại cả hai khi nhóm có đóng góp rõ.

### Đáp án Bài tập 5

Nếu mục tiêu là dự đoán tuần tương lai cho học viên hiện hữu, dùng time split theo cutoff và bảo đảm nhãn đã trưởng thành. Nếu mục tiêu là dự đoán cho học viên chưa từng thấy, dùng group split theo student ID. Không trộn snapshot tương lai vào train khi đánh giá một cutoff sớm hơn; mọi tổng hợp đặc trưng chỉ dùng sự kiện sẵn có trước cutoff.

Fit cây trên train; báo MDI; đo permutation trên validation/test giữ lại; bỏ từng biến hoặc nhóm rồi fit lại với cùng split và ngân sách tuning để đo drop-column. Báo thêm ROC-AUC/PR-AUC, precision, recall, F1 hoặc balanced accuracy, confusion matrix, calibration nếu dùng xác suất, độ ổn định qua fold và latency/chi phí vận hành.

## 21. Checklist trước khi diễn giải feature importance

- [ ] Đã xác định mục tiêu, nhãn, cutoff và cách chia dữ liệu.
- [ ] Đã kiểm tra cardinality, tỷ lệ unique, category hiếm và các trường ID.
- [ ] Đã ghi lại criterion, depth, min_samples_leaf, class weight và cấu hình cây.
- [ ] Đã hiểu MDI là mức giảm impurity trong mô hình, không phải quan hệ nhân quả.
- [ ] Đã kiểm tra MDI qua fold/seed hoặc thời gian.
- [ ] Đã đo permutation importance trên dữ liệu held-out.
- [ ] Đã phân tích biến tương quan bằng permutation nhóm hoặc drop-column khi cần.
- [ ] Đã tổng hợp dummy theo biến gốc và không mặc định cardinality bias đã hết.
- [ ] Đã kiểm tra leakage, target encoding và category hiếm.
- [ ] Đã đánh giá metric dự đoán tổng thể và theo nhóm.
- [ ] Đã ghi rõ giới hạn và bằng chứng cho quyết định giữ/gộp/loại đặc trưng.

**MDI hữu ích để hiểu cây đã giảm impurity ở đâu, nhưng có xu hướng ưu tiên đặc trưng có nhiều giá trị hoặc nhiều điểm chia ứng viên.** Vì vậy, hãy xem MDI như một chẩn đoán nội tại, kiểm tra cardinality và cấu trúc cây, rồi đối chiếu bằng permutation trên dữ liệu held-out, phân tích nhóm tương quan và drop-column khi cần. Chỉ kết luận về giá trị của đặc trưng sau khi kiểm tra tính hợp lệ theo thời điểm, khả năng khái quát hóa và ý nghĩa nghiệp vụ.
