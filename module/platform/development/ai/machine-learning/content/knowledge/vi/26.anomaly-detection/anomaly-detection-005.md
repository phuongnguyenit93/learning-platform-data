# One-Class SVM và mô hình hóa vùng dữ liệu bình thường

## 1. Vì sao cần One-Class SVM?

Một nền tảng thanh toán muốn phát hiện giao dịch có hành vi khác thường. Trong thực tế, dữ liệu giao dịch bình thường rất nhiều, còn gian lận đã xác nhận thường ít, xuất hiện muộn hoặc chưa có nhãn. Nếu huấn luyện một bộ phân loại nhị phân thông thường, nhóm phát triển có thể thiếu đủ mẫu gian lận để mô hình học ranh giới giữa hai lớp.

**One-Class Support Vector Machine (One-Class SVM)** là một phương pháp phát hiện bất thường dựa trên ý tưởng Support Vector Machine. Thay vì học ranh giới phân biệt hai lớp đã có nhãn, mô hình học một vùng trong không gian đặc trưng bao phủ phần lớn dữ liệu được xem là bình thường. Quan sát mới nằm ngoài vùng đó được gắn cờ là bất thường.

Ý tưởng cốt lõi:

1. Thu thập các quan sát đại diện cho trạng thái bình thường.
2. Biểu diễn và chuẩn hóa đặc trưng để khoảng cách có ý nghĩa.
3. Chọn kernel để mô hình hóa hình dạng vùng bình thường.
4. Học biên quyết định quanh vùng dữ liệu.
5. Tính điểm quyết định cho quan sát mới.
6. Gắn cờ những điểm nằm ngoài biên hoặc có điểm bất thường đủ cao.
7. Chọn tham số và ngưỡng dựa trên validation, chi phí sai lầm và quy trình rà soát.

One-Class SVM đặc biệt hữu ích khi có nhiều dữ liệu bình thường nhưng ít nhãn bất thường. Tuy nhiên, mô hình không biết một điểm ngoài vùng bình thường là gian lận, lỗi hệ thống hay một hành vi mới hợp lệ. Nó chỉ cho biết điểm đó khác với vùng dữ liệu đã học theo biểu diễn và kernel đã chọn.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách One-Class SVM mô hình hóa vùng bình thường, điều khiển biên bằng tham số nu, kernel và cách đánh giá cảnh báo bất thường.

Sau bài học, người học có thể:

1. Giải thích nguyên lý One-Class SVM và vùng dữ liệu bình thường.
2. Phân biệt novelty detection với outlier detection.
3. Diễn giải hàm mục tiêu, slack variables, support vectors và tham số nu.
4. Chọn linear kernel hoặc RBF kernel và hiểu vai trò của gamma.
5. Chuẩn hóa đặc trưng và xây dựng tập huấn luyện chủ yếu gồm mẫu bình thường.
6. Đọc score_samples, decision_function và predict đúng chiều dấu.
7. Chọn ngưỡng cảnh báo bằng validation và metric phù hợp với lớp bất thường hiếm.
8. Huấn luyện, tuning và đánh giá One-Class SVM bằng scikit-learn.
9. Nhận biết giới hạn với dữ liệu lớn, nhiễu, drift và nhiều kiểu bình thường khác nhau.

## 2. Anomaly detection và bài toán một lớp

### 2.1. Anomaly là gì?

Anomaly (điểm bất thường) là quan sát có đặc điểm khác đáng kể so với phần lớn hoặc với mô hình hành vi bình thường đã xác định.

Ví dụ:

- Giao dịch có giá trị và tần suất khác thường.
- Thiết bị đột ngột tiêu thụ điện vượt xa hành vi thường ngày.
- Máy chủ có lưu lượng hoặc tỷ lệ lỗi khác với trạng thái vận hành ổn định.
- Tài khoản đăng nhập từ vị trí, thiết bị hoặc thời điểm khác thường.
- Sản phẩm có tỷ lệ hoàn hàng khác biệt so với nhóm tương đồng.

Một điểm bất thường không nhất thiết là lỗi hoặc gian lận. Nó có thể là một sự kiện hợp lệ hiếm gặp, một thay đổi vận hành hoặc dữ liệu bị ghi sai. Mô hình phát hiện bất thường thường tạo cảnh báo để điều tra, không tự kết luận nguyên nhân.

### 2.2. Phân biệt classification và one-class learning

| Phân loại có giám sát | One-Class SVM |
| --- | --- |
| Học từ các nhãn như normal/anomaly | Chủ yếu học từ dữ liệu đại diện cho normal |
| Tối ưu ranh giới giữa các lớp | Học vùng bao phủ dữ liệu bình thường |
| Cần nhãn cho các lớp | Có thể huấn luyện khi thiếu nhãn anomaly |
| Đầu ra thường là nhãn lớp hoặc xác suất nếu estimator hỗ trợ | Đầu ra là nhãn inlier/outlier và điểm quyết định |
| Đánh giá bằng nhãn thật | Cần validation có nhãn, rà soát chuyên gia hoặc kiểm tra stability khi thiếu nhãn |

One-Class SVM không phải bộ phân loại hai lớp chỉ vì đầu ra có hai giá trị +1 và −1. Hai giá trị này biểu thị inlier và outlier theo vùng đã học, không phải nhãn nguyên nhân của bất thường.

### 2.3. Hai cách đặt bài toán

**Novelty detection (phát hiện hành vi mới):**

- Tập huấn luyện được làm sạch và chủ yếu chứa quan sát bình thường.
- Mô hình học vùng bình thường.
- Khi có dữ liệu mới, điểm nằm ngoài vùng được xem là novelty cần kiểm tra.
- Đây là cách sử dụng phù hợp khi có thể xây dựng tập normal đáng tin cậy.

**Outlier detection (phát hiện ngoại lệ trong dữ liệu):**

- Tập dữ liệu huấn luyện có thể chứa cả một tỷ lệ outlier.
- Mục tiêu là tìm những quan sát lệch khỏi phần lớn dữ liệu.
- Các outlier trong train có thể ảnh hưởng tới vùng được học.
- Cần chọn tham số và diễn giải kết quả cẩn thận khi dữ liệu train đã bị nhiễm bất thường.

Trong thực tế, ranh giới giữa hai cách gọi phụ thuộc quy trình dữ liệu. Điều quan trọng là biết tập fit có sạch hay đã chứa anomaly và đánh giá theo đúng tình huống triển khai.

## 3. Trực giác hình học: học vùng bình thường

### 3.1. Bao quanh phần dữ liệu tập trung

Hãy tưởng tượng các quan sát bình thường nằm thành một đám mây trong không gian hai chiều. One-Class SVM tìm một biên quyết định sao cho phần lớn quan sát huấn luyện nằm phía trong.

Một điểm mới ở giữa đám mây có thể được xem là bình thường. Điểm nằm xa vùng đã học có thể bị xem là bất thường.

Với kernel phi tuyến như RBF, biên có thể uốn cong để bao quanh cấu trúc phức tạp hơn một hình cầu hoặc một nửa không gian tuyến tính đơn giản.

### 3.2. Không phải mọi vùng xa đều là bất thường thật

Nếu dữ liệu bình thường có nhiều chế độ hoạt động, ví dụ máy chủ có một chế độ ngày và một chế độ ban đêm, vùng bình thường có thể gồm nhiều cụm. Một mô hình học không đủ linh hoạt có thể gắn cờ một chế độ hợp lệ là anomaly.

Ngược lại, nếu kernel quá linh hoạt, biên có thể ôm sát từng quan sát và chấp nhận cả nhiễu trong train. Vì vậy, kernel và tham số phải phản ánh cấu trúc bình thường mong muốn.

### 3.3. One-Class SVM trong không gian đặc trưng

Với ánh xạ đặc trưng φ(x), One-Class SVM tìm một siêu phẳng trong không gian đặc trưng để tách phần dữ liệu khỏi gốc tọa độ theo một tiêu chí tối ưu. Kernel cho phép làm việc với không gian đặc trưng có thể rất lớn mà không cần tạo trực tiếp mọi chiều.

Điểm mới được đánh giá theo phía của siêu phẳng. Với cách quy ước trong scikit-learn:

- decision_function dương: điểm nằm phía inlier.
- decision_function âm: điểm nằm phía outlier.
- decision_function gần 0: điểm gần biên.

## 4. Hàm mục tiêu của One-Class SVM

### 4.1. Dữ liệu và ánh xạ

Cho n quan sát dùng để học vùng bình thường:

**X = {x₁, x₂, …, xₙ}**.

Ánh xạ mỗi điểm vào không gian đặc trưng:

**φ(xᵢ)**.

One-Class SVM tìm vector w, ngưỡng ρ và slack variable ξᵢ sao cho phần lớn điểm nằm về phía được xem là bình thường.

### 4.2. Bài toán tối ưu

Một dạng chuẩn của one-class SVM:

**minimize  ½||w||² + (1/(νn))Σᵢξᵢ − ρ**

với ràng buộc:

**wᵀφ(xᵢ) ≥ ρ − ξᵢ**

**ξᵢ ≥ 0**.

Trong đó:

- **w:** vector xác định hướng của siêu phẳng trong không gian đặc trưng.
- **ρ:** ngưỡng xác định biên quyết định.
- **ξᵢ:** slack variable cho phép một số quan sát vi phạm ràng buộc.
- **ν (nu):** tham số điều khiển trade-off giữa độ chặt của vùng và số vi phạm.
- **½||w||²:** regularization kiểm soát độ phức tạp hình học.

Mô hình không yêu cầu mọi điểm train phải nằm hoàn toàn bên trong vùng bình thường. Slack variables cho phép một phần quan sát bị xem là ngoại lệ.

### 4.3. Hàm quyết định

Hàm quyết định trong không gian đặc trưng:

**f(x) = wᵀφ(x) − ρ**.

- f(x) ≥ 0: điểm ở phía inlier theo biên đã học.
- f(x) < 0: điểm ở phía outlier.

Với kernel, có thể biểu diễn:

**f(x) = Σᵢ αᵢK(xᵢ,x) − ρ**.

Trong đó αᵢ là hệ số đối ngẫu và K(xᵢ,x) là kernel giữa mẫu huấn luyện và điểm cần chấm điểm.

Các mẫu có hệ số đối ngẫu khác 0 là support vectors; chúng góp phần xác định biên.

### 4.4. Support vectors

Support vectors là những quan sát có vai trò trong việc xác định ranh giới. Các điểm nằm sâu bên trong vùng bình thường có thể không trực tiếp ảnh hưởng đến biên. Những điểm gần biên hoặc vi phạm biên thường có vai trò quan trọng hơn.

Số support vectors phụ thuộc:

- nu.
- Kernel và gamma.
- Scale, số chiều và phân phối feature.
- Số lượng và cấu trúc dữ liệu bình thường.
- Mức nhiễu và sự chồng lấn giữa các chế độ.

Nhiều support vectors có thể làm mô hình lớn và dự đoán chậm hơn. Số lượng support vectors không phải metric chất lượng độc lập.

## 5. Tham số nu có ý nghĩa gì?

### 5.1. Hai vai trò lý thuyết của nu

Trong one-class SVM chuẩn, ν có hai tính chất quan trọng:

1. Là cận trên của tỷ lệ lỗi huấn luyện, tức tỷ lệ mẫu train nằm ngoài vùng theo nghiệm tối ưu.
2. Là cận dưới của tỷ lệ support vectors.

Ví dụ nu = 0,05 đặt cận trên lý thuyết 5% cho tỷ lệ lỗi huấn luyện và cận dưới 5% cho tỷ lệ support vectors trong thiết lập chuẩn.

### 5.2. Nu không phải contamination được biết chính xác

Không nên diễn giải nu = 0,05 thành “chắc chắn đúng 5% dữ liệu là bất thường”.

Nu là tham số của bài toán tối ưu. Nó ảnh hưởng đến biên và trade-off giữa độ phức tạp với các điểm bị loại. Tỷ lệ anomaly thật trong dữ liệu triển khai có thể khác, thay đổi theo thời gian hoặc phụ thuộc ngưỡng cảnh báo.

Nếu tập train đã được làm sạch tốt, nu nhỏ có thể là điểm bắt đầu. Nếu dữ liệu train có nhiễu/outlier, có thể thử nhiều nu và đánh giá trên validation. Không chọn nu chỉ bằng tỷ lệ anomaly dự kiến nếu không kiểm tra dữ liệu.

### 5.3. Khi nu tăng

Khi nu tăng:

- Mô hình cho phép cận trên tỷ lệ training errors lớn hơn.
- Ràng buộc cận dưới tỷ lệ support vectors cũng tăng.
- Biên và số điểm bị gắn cờ có thể thay đổi.
- Mô hình có thể đánh dấu nhiều điểm train là outlier hơn, tùy dữ liệu và kernel.

Không nên nói nu tăng luôn làm biên rộng hơn hoặc số outlier tương lai tăng đúng một tỷ lệ cố định. Tác động thực tế phụ thuộc dữ liệu và kernel; cần quan sát validation scores.

### 5.4. Chọn nu

Có thể thử một dải giá trị, ví dụ:

- 0,01
- 0,03
- 0,05
- 0,10
- 0,15

Đây chỉ là grid minh họa. Miền phù hợp phụ thuộc mức nhiễu, kích thước dữ liệu và mục tiêu vận hành.

Nếu có nhãn validation:

- Dùng ROC-AUC hoặc Average Precision để đánh giá ranking anomaly score.
- Chọn threshold theo chi phí false positive/false negative.
- Đánh giá tỷ lệ cảnh báo và số lượng cảnh báo cần xử lý.

Nếu không có nhãn anomaly:

- Đánh giá trên tập normal holdout để xem tỷ lệ false alarm.
- Rà soát thủ công một mẫu cảnh báo.
- So sánh độ ổn định qua seed và thời gian.
- Kiểm tra cảnh báo có tập trung vào lỗi dữ liệu hoặc nhóm nghiệp vụ hợp lệ không.

## 6. Kernel: mô hình hóa hình dạng vùng bình thường

### 6.1. Linear kernel

Linear kernel:

**K(x,x′) = xᵀx′**.

Biên trong không gian đầu vào là tuyến tính. Có thể phù hợp khi vùng bình thường có cấu trúc gần tuyến tính hoặc số chiều lớn và muốn mô hình đơn giản hơn.

Ưu điểm là thường dễ tính hơn kernel phi tuyến. Hạn chế là khó bao quanh cấu trúc bình thường có hình dạng cong hoặc nhiều vùng phức tạp.

### 6.2. RBF kernel

RBF kernel:

**K(x,x′) = exp(−γ||x−x′||²)**.

RBF đo mức tương đồng theo khoảng cách Euclidean. Điểm gần nhau có kernel gần 1; điểm xa nhau có kernel tiến gần 0.

Đây là kernel phổ biến cho One-Class SVM vì có thể tạo biên phi tuyến.

### 6.3. Vai trò của gamma

Gamma điều khiển phạm vi ảnh hưởng của một điểm trong RBF:

- **Gamma nhỏ:** ảnh hưởng trải rộng, biên thường trơn hơn và ít uốn lượn cục bộ.
- **Gamma lớn:** ảnh hưởng cục bộ, biên có thể phức tạp và bám sát dữ liệu hơn.

Rủi ro:

- Gamma quá nhỏ: mô hình không đủ linh hoạt, có thể đánh dấu nhầm một chế độ bình thường khác là anomaly.
- Gamma quá lớn: mô hình có thể ôm quá sát các điểm train, chấp nhận cả vùng nhiễu và kém tổng quát hóa.

Gamma tương tác với nu. Nên tuning chúng cùng nhau trên validation.

### 6.4. gamma='scale' và gamma='auto'

Trong scikit-learn, với RBF/SVC-family, các lựa chọn thường gặp:

- gamma='scale': xấp xỉ 1 / (n_features × X.var()).
- gamma='auto': 1 / n_features.

Giá trị scale phụ thuộc dữ liệu đầu vào sau preprocessing. Nếu dùng StandardScaler, scale được tính trên dữ liệu đã chuẩn hóa và gamma có ý nghĩa khác so với dữ liệu thô.

### 6.5. Polynomial và sigmoid kernel

One-Class SVM cũng có thể dùng các kernel khác tùy estimator:

- Polynomial: mô hình hóa tương tác theo bậc.
- Sigmoid: dựa trên hàm tanh của tích vô hướng và tham số kernel.

Các kernel này cần tuning thêm tham số như degree, coef0 và gamma. Không nên thử nhiều kernel chỉ để tăng số cấu hình; cần có giả thuyết về hình dạng vùng bình thường và đánh giá công bằng.

## 7. Vì sao cần chuẩn hóa đặc trưng?

### 7.1. Khoảng cách ảnh hưởng trực tiếp tới kernel

RBF phụ thuộc vào:

**||x−x′||² = Σⱼ(xⱼ−x′ⱼ)²**.

Nếu một feature có giá trị hàng triệu còn feature khác từ 0 đến 1, feature lớn có thể chi phối khoảng cách. Kernel khi đó gần như chỉ phản ánh feature lớn.

Ví dụ:

- Số tiền giao dịch: 0 đến 100.000.000.
- Số lần giao dịch: 0 đến 100.
- Tỷ lệ giao dịch ban đêm: 0 đến 1.

Không scale có thể khiến số tiền quyết định gần như toàn bộ vùng bình thường.

### 7.2. StandardScaler

StandardScaler biến đổi:

**zⱼ = (xⱼ−μⱼ)/σⱼ**.

Mỗi feature có mean gần 0 và độ lệch chuẩn gần 1 trên dữ liệu fit. Đây là lựa chọn phổ biến cho RBF One-Class SVM.

### 7.3. RobustScaler

Nếu numeric features có outlier mạnh, RobustScaler dùng median và interquartile range. Cách này giảm ảnh hưởng của một số giá trị cực trị tới phép scale.

Tuy vậy, RobustScaler không tự loại bỏ outlier và không sửa dữ liệu sai. Cần xác minh những điểm cực trị có phải lỗi hay là hành vi bất thường thực sự cần phát hiện.

### 7.4. Missing values và categorical features

One-Class SVM không nên nhận NaN chưa được xử lý. Có thể:

- Impute numeric bằng median.
- Mã hóa category bằng OneHotEncoder.
- Thêm cờ missing khi trạng thái thiếu mang ý nghĩa.
- Dùng ColumnTransformer và Pipeline để fit các bước chỉ trên train.

One-Hot có thể làm số chiều tăng đáng kể. Cần cân nhắc category hiếm, nhóm OTHER/unknown và cách giữ schema nhất quán khi inference.

### 7.5. Không fit scaler trên dữ liệu validation/test

Scaler học mean và scale từ dữ liệu dùng để fit. Nếu fit scaler trên toàn bộ dữ liệu trước khi tách, validation/test đã tham gia preprocessing. Đây là data leakage.

Đặt scaler và imputer trong Pipeline cùng One-Class SVM để mỗi fold chỉ học thống kê từ phần train.

## 8. Novelty detection: huấn luyện trên dữ liệu bình thường

### 8.1. Xây dựng tập normal

Một quy trình novelty detection đáng tin cậy cần định nghĩa rõ “bình thường”:

- Chỉ lấy dữ liệu từ hệ thống hoạt động ổn định.
- Loại hoặc điều tra các sự cố đã biết.
- Chốt thời điểm dữ liệu để tránh dùng thông tin tương lai.
- Đảm bảo có đủ các chế độ bình thường quan trọng: ngày/đêm, mùa vụ, nhóm thiết bị hoặc nhóm khách hàng.
- Không để một nhóm bình thường lớn che lấp nhóm nhỏ nhưng hợp lệ.

Nếu tập train thiếu một chế độ bình thường, mô hình có thể xem chế độ đó là bất thường khi triển khai.

### 8.2. Train normal, validation có cả hai loại

Một thiết kế hữu ích khi có nhãn validation:

- Train: chỉ chứa mẫu normal.
- Validation: có normal và anomaly đã xác minh.
- Test: giữ độc lập, chỉ dùng đánh giá cuối.

Mô hình học vùng normal từ train. Validation được dùng để chọn nu, gamma và threshold. Test không tham gia lựa chọn.

Nếu nhãn anomaly chưa đầy đủ, kết quả validation có thể bỏ sót anomaly chưa phát hiện. Cần kết hợp review chuyên gia và giám sát sau triển khai.

### 8.3. Khi train bị nhiễm anomaly

Nếu tập train chứa một số anomaly, One-Class SVM có thể bị ảnh hưởng bởi các điểm đó. Tham số nu cho phép một tỷ lệ training errors trong tối ưu nhưng không bảo đảm phát hiện đúng các anomaly đã biết.

Có thể cân nhắc:
- Làm sạch dữ liệu bằng quy trình nghiệp vụ.
- Dùng nu như một tham số regularization có kiểm soát.
- Lặp lại huấn luyện sau khi xác minh nhãn.
- So sánh với Isolation Forest hoặc phương pháp robust khác.

Không tự động loại tất cả điểm bị One-Class SVM đánh dấu trong train rồi huấn luyện lại nhiều lần mà không có tiêu chí độc lập; vòng lặp đó có thể tự củng cố sai lầm ban đầu.

## 9. Đọc đầu ra trong scikit-learn

### 9.1. predict

OneClassSVM.predict trả về:

- +1: inlier (được xem là bình thường).
- −1: outlier (được xem là bất thường).

Ví dụ:

~~~python
predictions = model.predict(X_new)
is_anomaly = predictions == -1
~~~

Không nhầm +1/−1 với nhãn nghiệp vụ như “gian lận” hoặc “hợp lệ”. Đây chỉ là kết quả tương đối với vùng bình thường mà mô hình học được.

### 9.2. decision_function

decision_function trả về điểm có dấu so với biên quyết định:

- Điểm dương: phía inlier.
- Điểm âm: phía outlier.
- Gần 0: gần biên.

Giá trị càng thấp thì điểm càng nằm về phía bất thường theo cách chấm điểm này.

### 9.3. score_samples

score_samples trả về điểm thô của hàm quyết định trước khi trừ offset theo quy ước estimator. Điểm cao hơn thường thể hiện quan sát phù hợp hơn với vùng đã học; điểm thấp hơn đáng nghi hơn.

Trong scikit-learn, decision_function liên hệ với score_samples qua offset_:

**decision_function(X) = score_samples(X) − offset_**.

Không so sánh score_samples thô giữa các mô hình được fit với kernel, gamma, nu hoặc preprocessing khác nhau như thể chúng có cùng thang đo.

### 9.4. Tạo anomaly score

Một quy ước dễ dùng là:

**anomaly_score(x) = −decision_function(x)**.

Theo quy ước này:

- Score cao: đáng nghi hơn.
- Score thấp hoặc âm: gần vùng normal hơn.
- Score bằng 0: nằm trên biên mặc định.

Có thể dùng anomaly score để xếp hạng và ưu tiên điều tra. Đây không phải xác suất anomaly.

### 9.5. Không có predict_proba mặc định

OneClassSVM không cung cấp xác suất anomaly đã hiệu chuẩn theo cách của bộ phân loại xác suất. decision_function và score_samples là điểm số hình học/kernel.

Nếu nghiệp vụ cần xác suất, phải xây dựng thêm quy trình hiệu chuẩn trên dữ liệu validation có nhãn đại diện và kiểm tra calibration độc lập. Không tự diễn giải score = 0,8 thành 80% khả năng bất thường.

## 10. Chọn ngưỡng cảnh báo

### 10.1. Biên mặc định

Mặc định, OneClassSVM dùng biên quyết định bằng 0:

- decision_function < 0: outlier.
- decision_function ≥ 0: inlier.

Đây là ngưỡng gắn với nghiệm của mô hình, không nhất thiết là ngưỡng tối ưu cho quy trình vận hành.

### 10.2. Ngưỡng theo anomaly score

Nếu định nghĩa anomaly_score = −decision_function, ngưỡng t cho cảnh báo:

**cảnh báo nếu anomaly_score ≥ t**.

Tương đương:

**decision_function ≤ −t**.

Ngưỡng lớn hơn thường giảm số cảnh báo và có thể tăng precision; ngưỡng nhỏ hơn thường tăng recall nhưng cũng tăng false positives. Quan hệ cụ thể phụ thuộc phân phối score.

### 10.3. Chọn theo chi phí

Giả sử:
- False negative: bỏ sót giao dịch gian lận, chi phí cao.
- False positive: kiểm tra nhầm giao dịch hợp lệ, tốn thời gian nhân viên.

Có thể chọn ngưỡng trên validation bằng cách tối thiểu hóa chi phí:

**Cost(t) = C_FN × FN(t) + C_FP × FP(t)**.

Trong đó C_FN và C_FP là chi phí ước lượng của mỗi loại sai lầm. Nếu cần giới hạn năng lực xử lý, có thể chọn ngưỡng sao cho số cảnh báo/ngày không vượt ngân sách và kiểm tra recall tương ứng.

Ngưỡng cần được chọn trên validation, sau đó đánh giá một lần trên test độc lập.

### 10.4. Threshold theo phân khúc

Nếu hành vi bình thường khác nhau rõ rệt giữa nhóm thiết bị, khu vực hoặc mùa vụ, một ngưỡng chung có thể tạo nhiều false positives ở một nhóm.

Có thể:
- Bổ sung feature thể hiện chế độ vận hành.
- Huấn luyện mô hình riêng cho các nhóm có đủ dữ liệu.
- Đánh giá threshold theo nhóm.
- Kiểm tra fairness và mức cảnh báo chênh lệch giữa nhóm.

Không chia quá nhiều mô hình nhỏ nếu dữ liệu mỗi nhóm không đủ để học vùng normal ổn định.

## 11. Đánh giá One-Class SVM

### 11.1. Khi có nhãn anomaly

Nếu validation/test có nhãn đáng tin cậy, dùng:

- **ROC-AUC:** đo khả năng xếp hạng anomaly cao hơn normal trên nhiều ngưỡng.
- **PR-AUC / Average Precision:** hữu ích khi anomaly rất hiếm.
- **Precision:** trong các cảnh báo, tỷ lệ thực sự là anomaly.
- **Recall:** tỷ lệ anomaly thật được phát hiện.
- **F1:** cân bằng precision và recall tại một ngưỡng.
- **False positive rate:** tỷ lệ normal bị gắn cờ.
- **Confusion matrix:** số TP, FP, TN, FN tại threshold.

Với anomaly hiếm, accuracy có thể rất cao ngay cả khi mô hình không phát hiện được anomaly. Nên xem PR-AUC và số lượng cảnh báo thực tế.

### 11.2. Khi thiếu nhãn anomaly

Không thể tính ROC-AUC/PR-AUC đáng tin nếu không có nhãn anomaly. Có thể:

- Dùng tập normal holdout đã kiểm tra để ước lượng false alarm rate.
- Rà soát thủ công các cảnh báo có score cao nhất.
- Lấy mẫu ngẫu nhiên cả điểm bị gắn cờ và không bị gắn cờ để tìm anomaly bị bỏ sót.
- Kiểm tra stability qua thời gian và random seed.
- Đối chiếu với sự kiện vận hành, ticket, log sự cố hoặc phản hồi chuyên gia.
- Theo dõi tỷ lệ cảnh báo theo nhóm và theo thời gian.

Không dùng silhouette hoặc inertia để thay thế đánh giá anomaly detection; các chỉ số đó dành cho mục tiêu phân cụm khác.

### 11.3. Đánh giá theo thời gian

Dữ liệu bất thường thường thay đổi theo thời gian. Nên giữ một giai đoạn tương lai làm test, thay vì chia ngẫu nhiên nếu dữ liệu có phụ thuộc thời gian.

Ví dụ:
- Train trên các ngày đã xác nhận hệ thống ổn định.
- Validation trên giai đoạn sau có một số sự cố đã gắn nhãn.
- Test trên giai đoạn tương lai hơn, chưa dùng chọn tham số.

Nếu có sự kiện trùng lặp hoặc cửa sổ feature chồng lấn, cần gap phù hợp giữa các giai đoạn để tránh leakage.

### 11.4. Phân tích false positives và false negatives

Kiểm tra:
- False positive có tập trung ở giờ cao điểm hoặc nhóm thiết bị mới không?
- False negative có xảy ra với anomaly có mức độ nhẹ nhưng lặp lại không?
- Điểm bị gắn cờ có do missing, sai đơn vị hoặc lỗi ETL không?
- Mô hình có bỏ sót một chế độ normal nhỏ không?
- Threshold có tạo quá nhiều cảnh báo cho đội vận hành không?

Mỗi cảnh báo cần có thông tin hỗ trợ điều tra như feature nổi bật, thời điểm, nguồn dữ liệu và score; không chỉ lưu nhãn outlier.

## 12. Python: huấn luyện One-Class SVM với RBF

Ví dụ dưới đây tạo dữ liệu normal giả lập và một số anomaly riêng cho validation/test. Mô hình chỉ fit trên dữ liệu normal của train.

~~~python
import numpy as np

from sklearn.datasets import make_blobs
from sklearn.svm import OneClassSVM
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
)

rng = np.random.default_rng(42)

# Dữ liệu huấn luyện chỉ gồm quan sát bình thường.
X_train_normal, _ = make_blobs(
    n_samples=1000,
    centers=[(0, 0)],
    cluster_std=0.8,
    n_features=2,
    random_state=42,
)

# Validation gồm normal và anomaly.
X_val_normal, _ = make_blobs(
    n_samples=250,
    centers=[(0, 0)],
    cluster_std=0.8,
    n_features=2,
    random_state=7,
)

X_val_anomaly = rng.uniform(
    low=-5,
    high=5,
    size=(50, 2),
)

X_val = np.vstack([X_val_normal, X_val_anomaly])
y_val = np.concatenate([
    np.zeros(len(X_val_normal), dtype=int),
    np.ones(len(X_val_anomaly), dtype=int),
])

pipeline = Pipeline(
    steps=[
        ("scaler", StandardScaler()),
        (
            "ocsvm",
            OneClassSVM(
                kernel="rbf",
                nu=0.05,
                gamma="scale",
            ),
        ),
    ]
)

pipeline.fit(X_train_normal)

# decision_function cao: bình thường hơn.
decision_scores = pipeline.decision_function(X_val)

# Đổi dấu để anomaly score cao tương ứng bất thường hơn.
anomaly_scores = -decision_scores

print("ROC-AUC:", roc_auc_score(y_val, anomaly_scores))
print("Average Precision:", average_precision_score(y_val, anomaly_scores))

# Ngưỡng mặc định tương ứng decision_function = 0.
predicted_anomaly = (decision_scores < 0).astype(int)

print(confusion_matrix(y_val, predicted_anomaly))
print(classification_report(y_val, predicted_anomaly, zero_division=0))
~~~

### 12.1. Đọc kết quả

- StandardScaler được fit chỉ trên X_train_normal.
- OneClassSVM chỉ học vùng normal.
- Validation chứa cả normal và anomaly để đánh giá khả năng xếp hạng.
- decision_function cao nghĩa là điểm phù hợp vùng normal hơn.
- anomaly_scores = -decision_scores đảo chiều để điểm cao là bất thường hơn.
- ROC-AUC và Average Precision đánh giá ranking, không phụ thuộc một threshold cố định.
- Threshold mặc định dùng decision_function < 0 để gắn cờ anomaly.

Dữ liệu giả lập có anomaly phân bố đều ở vùng rộng nên tương đối dễ phân biệt. Trong dữ liệu thực, anomaly có thể nằm gần vùng normal, và metric thường thấp hơn đáng kể.

## 13. Tuning nu và gamma bằng validation

### 13.1. Vì sao cần tuning cùng nhau?

nu và gamma cùng ảnh hưởng biên:

- nu điều khiển cận lỗi huấn luyện và cận dưới tỷ lệ support vectors.
- gamma điều khiển độ cục bộ của RBF kernel.
- Scaling ảnh hưởng khoảng cách, do đó ảnh hưởng gamma hiệu dụng.

Chỉ thay nu mà giữ gamma không phù hợp có thể không tìm được vùng bình thường tốt.

### 13.2. ParameterGrid với nhãn validation

Với novelty detection, có thể fit từng cấu hình trên X_train_normal và đánh giá anomaly score trên validation có nhãn.

~~~python
from sklearn.model_selection import ParameterGrid
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

param_grid = {
    "ocsvm__nu": [0.01, 0.03, 0.05, 0.1],
    "ocsvm__gamma": ["scale", 0.01, 0.1, 1.0],
}

results = []

for params in ParameterGrid(param_grid):
    candidate = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("ocsvm", OneClassSVM(kernel="rbf")),
        ]
    )

    candidate.set_params(**params)
    candidate.fit(X_train_normal)

    scores = -candidate.decision_function(X_val)

    results.append({
        "params": params,
        "roc_auc": roc_auc_score(y_val, scores),
        "average_precision": average_precision_score(y_val, scores),
    })

results = sorted(
    results,
    key=lambda row: row["average_precision"],
    reverse=True,
)

for row in results:
    print(row)
~~~

Ví dụ ưu tiên Average Precision vì anomaly hiếm. Nếu chi phí false negative/false positive khác nhau, metric và threshold cần phản ánh yêu cầu nghiệp vụ.

### 13.3. Chọn threshold riêng

Sau khi chọn cấu hình bằng validation, có thể xem precision/recall theo một dải threshold trên anomaly score. Chọn threshold dựa trên chi phí hoặc năng lực xử lý cảnh báo.

Không chọn cấu hình và threshold trên cùng một tập rồi báo chính kết quả đó như đánh giá cuối. Cần test độc lập hoặc nested evaluation nếu đã thử nhiều cấu hình.

### 13.4. Vì sao không dùng GridSearchCV mặc định một cách máy móc?

One-Class SVM là estimator không giám sát và không có nhãn normal/anomaly trong fit theo cách phân loại thông thường. GridSearchCV cần một scorer phù hợp với mục tiêu. Nếu dùng mặc định, điểm có thể không phản ánh khả năng phát hiện anomaly.

Có thể dùng custom scorer dựa trên nhãn validation và anomaly score, hoặc viết vòng lặp ParameterGrid như ví dụ. Trong novelty detection, fit trên normal-only training data và đánh giá trên validation có nhãn thường dễ kiểm soát hơn.

## 14. Lưu ý về cross-validation và dữ liệu nhóm/thời gian

### 14.1. Không chia ngẫu nhiên khi có phụ thuộc thời gian

Nếu dữ liệu có xu hướng hoặc mùa vụ, random split có thể đưa mẫu tương lai vào train và mẫu quá khứ vào validation. Khi đó đánh giá không mô phỏng tình huống triển khai.

Dùng train/validation theo thời gian:
- Train trên giai đoạn trước.
- Validation trên giai đoạn sau.
- Test trên giai đoạn muộn hơn nữa.

### 14.2. Dữ liệu theo khách hàng hoặc thiết bị

Nếu nhiều bản ghi thuộc cùng một thiết bị, tài khoản hoặc khách hàng, nên cân nhắc GroupKFold hoặc chia nhóm độc lập. Nếu cùng một đối tượng xuất hiện trong train và validation, mô hình có thể học đặc điểm riêng của đối tượng và làm điểm đánh giá lạc quan.

### 14.3. Preprocessing trong từng fold

Imputer, encoder, scaler và mọi bước chọn feature phải fit trên phần train của fold. Nếu dùng Pipeline, các bước này được fit cùng estimator theo từng fold.

Nếu huấn luyện chỉ trên normal, cần bảo đảm từng training fold cũng chỉ chứa normal. Validation fold có thể gồm cả hai lớp để đánh giá anomaly score nếu có nhãn. Thiết kế split cần được viết rõ thay vì áp dụng StratifiedKFold một cách máy móc lên toàn bộ dữ liệu.

## 15. Ưu điểm và giới hạn của One-Class SVM

### 15.1. Ưu điểm

- Có thể huấn luyện khi thiếu nhãn anomaly.
- Tập trung mô hình hóa vùng dữ liệu bình thường.
- RBF kernel biểu diễn được biên phi tuyến.
- Có anomaly score để xếp hạng và ưu tiên điều tra.
- Có thể dùng trong nhiều lĩnh vực như giao dịch, giám sát thiết bị và an ninh hệ thống.

### 15.2. Giới hạn

- Nhạy với scaling, gamma, nu và chất lượng dữ liệu normal.
- Nhạy với nhiễu/outlier trong tập train.
- Không tự giải thích nguyên nhân anomaly.
- Không tạo xác suất anomaly đã hiệu chuẩn.
- Kernel SVM có thể tốn thời gian và bộ nhớ khi số mẫu lớn.
- Dữ liệu nhiều chế độ normal có thể cần feature hoặc mô hình hóa riêng.
- Dữ liệu drift có thể làm vùng normal cũ không còn phù hợp.

### 15.3. Khi dữ liệu rất lớn

Kernel One-Class SVM thường không phải lựa chọn dễ mở rộng nhất khi số mẫu tăng rất lớn, do chi phí tối ưu và lưu support vectors.

Có thể cân nhắc:
- SGDOneClassSVM với kernel approximation nếu phù hợp.
- Isolation Forest.
- Local Outlier Factor theo đúng chế độ novelty/outlier.
- Mô hình dựa trên mật độ hoặc reconstruction.
- Phân tầng dữ liệu hoặc học trên mẫu đại diện nếu có căn cứ.

Không có thuật toán thay thế tốt nhất cho mọi bài toán. Cần benchmark trên dữ liệu thực với cùng quy trình đánh giá.

## 16. Phân tích lỗi và giám sát sau triển khai

### 16.1. False positives

Một điểm normal bị gắn cờ có thể do:

- Hành vi hợp lệ nhưng hiếm.
- Mùa vụ hoặc chế độ hoạt động mới.
- Thiếu feature mô tả ngữ cảnh.
- Lỗi đo lường hoặc ETL.
- Mô hình quá chặt hoặc gamma quá lớn.

Nên rà soát theo nhóm và thời gian để phân biệt false alarm với thay đổi thật.

### 16.2. False negatives

Một anomaly không bị phát hiện có thể do:

- Nó nằm gần vùng normal.
- Feature không thể hiện dấu hiệu bất thường.
- Mô hình được train với normal không đại diện.
- Gamma quá nhỏ hoặc biên quá rộng.
- Threshold được đặt quá cao.

Cần bổ sung feature hoặc dữ liệu, kiểm tra threshold và so sánh mô hình khác.

### 16.3. Giám sát drift

Theo dõi:

- Phân phối anomaly score theo ngày/tuần.
- Tỷ lệ điểm bị gắn cờ.
- Score theo nhóm thiết bị/khu vực/kênh.
- Tỷ lệ cảnh báo được chuyên gia xác nhận.
- Tỷ lệ false alarm trên tập normal kiểm tra.
- Phân phối feature đầu vào và missing rate.
- Thay đổi số support vectors sau khi huấn luyện lại.

Nếu tỷ lệ cảnh báo tăng đột ngột, nguyên nhân có thể là drift thật, lỗi pipeline, thay đổi đơn vị hoặc threshold không còn phù hợp. Không tự động nới ngưỡng chỉ để giảm số cảnh báo mà không xác minh nguyên nhân.

### 16.4. Cập nhật vùng normal

Khi hành vi bình thường thay đổi, cần tạo tập normal mới đã xác minh và huấn luyện lại có kiểm soát. Tránh đưa mọi cảnh báo chưa được kiểm tra vào tập normal mới, vì điều đó có thể làm mô hình dần chấp nhận anomaly.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Train bằng dữ liệu lẫn nhiều anomaly mà không kiểm tra | Vùng normal bị kéo lệch | Xây dựng tập normal có kiểm soát hoặc đánh giá mức nhiễm |
| Nghĩ nu chính xác là tỷ lệ anomaly | Đặt tham số sai và diễn giải sai | Hiểu nu là cận lỗi train và cận dưới support vector |
| Không scale feature trước RBF | Một feature lớn chi phối khoảng cách | Dùng scaler trong Pipeline |
| Gamma quá lớn | Biên có thể ôm sát dữ liệu train | Tuning gamma và đánh giá validation |
| Gamma quá nhỏ | Biên không đủ linh hoạt | Thử dải gamma có căn cứ |
| Đọc nhầm dấu decision_function | Coi normal là anomaly hoặc ngược lại | Điểm dương là inlier, âm là outlier |
| Xem anomaly score là xác suất | Đưa ra kết luận xác suất không có cơ sở | Xem score là ranking; calibration cần dữ liệu riêng |
| Chọn threshold bằng test | Test bị dùng trong lựa chọn | Chọn trên validation, đánh giá test độc lập |
| Dùng accuracy với anomaly hiếm | Che giấu recall rất thấp | Xem PR-AUC, recall, precision và số cảnh báo |
| Dùng random split cho chuỗi thời gian | Leakage và đánh giá lạc quan | Chia theo thời gian |
| Fit scaler trên toàn bộ dữ liệu | Validation/test ảnh hưởng preprocessing | Pipeline và fit theo train fold |
| Coi mọi outlier là gian lận | Tạo kết luận nghiệp vụ sai | Dùng cảnh báo để điều tra nguyên nhân |
| Không kiểm tra nhóm normal nhỏ | Nhóm hợp lệ bị gắn cờ hàng loạt | Bổ sung feature/chế độ hoặc mô hình riêng |
| Bỏ qua drift | Vùng normal cũ không còn phù hợp | Theo dõi score, tỷ lệ cảnh báo và dữ liệu đầu vào |
| Dùng kernel SVM cho dữ liệu cực lớn mà không benchmark | Tốn tài nguyên và chậm | Cân nhắc phương pháp mở rộng hơn |

## 18. Quy trình thực hành One-Class SVM

1. **Định nghĩa anomaly:** xác định hành vi nào cần gắn cờ và hành động sau cảnh báo.
2. **Chọn đơn vị quan sát:** giao dịch, thiết bị, tài khoản, phiên hoặc cửa sổ thời gian.
3. **Xây dựng tập normal:** chọn giai đoạn ổn định và xác minh dữ liệu.
4. **Thiết kế feature:** thời lượng, tần suất, tỷ lệ, biến động, ngữ cảnh thời gian và nhóm.
5. **Xử lý dữ liệu:** missing, category, outlier và scale trong Pipeline.
6. **Chọn kernel:** bắt đầu với RBF nếu nghi ngờ biên phi tuyến; thử linear làm baseline.
7. **Tuning nu và gamma:** dùng validation có nhãn nếu có; nếu không, kết hợp normal holdout và review.
8. **Chọn threshold:** theo chi phí và năng lực xử lý cảnh báo.
9. **Đánh giá độc lập:** ROC-AUC/PR-AUC, precision, recall, false alarm và test theo thời gian.
10. **Phân tích cảnh báo:** false positives, false negatives và nhóm bị ảnh hưởng.
11. **Đánh giá vận hành:** thời gian fit, inference, số support vectors và bộ nhớ.
12. **Lưu artifact:** imputer, scaler, One-Class SVM, schema, nu, gamma và threshold.
13. **Triển khai:** dùng cùng pipeline cho dữ liệu mới, lưu score và thông tin điều tra.
14. **Giám sát drift:** phân phối score, tỷ lệ cảnh báo và tỷ lệ xác nhận.
15. **Huấn luyện lại:** chỉ dùng dữ liệu normal đã được xác minh và quy trình version hóa.

## 19. Bài tập tự luyện

### Bài 1 — Phân biệt novelty và outlier detection

Một nhóm có 50.000 bản ghi hoạt động bình thường đã được kiểm tra và một luồng dữ liệu mới mỗi ngày.

1. Đây gần với novelty detection hay outlier detection?
2. Tập nào nên dùng để fit One-Class SVM?
3. Vì sao không nên đưa tất cả cảnh báo chưa xác minh vào tập normal mới?

### Bài 2 — Diễn giải nu

Một One-Class SVM dùng nu = 0,05.

1. Nu có ý nghĩa gì đối với tỷ lệ training errors?
2. Nu có ý nghĩa gì đối với tỷ lệ support vectors?
3. Vì sao không thể kết luận chính xác 5% dữ liệu triển khai sẽ là anomaly?

### Bài 3 — Chọn kernel và gamma

Một tập dữ liệu bình thường có hai vùng hoạt động hợp lệ tạo thành hai cụm tách biệt.

1. Linear kernel có thể gặp khó khăn gì?
2. RBF kernel có thể giúp thế nào?
3. Nếu gamma quá lớn, rủi ro là gì?
4. Vì sao cần scale trước RBF?

### Bài 4 — Đọc score

Một One-Class SVM trả về decision_function:

**[0,8; 0,1; −0,2; −1,4]**.

1. Quan sát nào được xem là outlier theo biên mặc định?
2. Quan sát nào gần biên nhất?
3. Nếu anomaly_score = −decision_function, điểm nào có anomaly score cao nhất?
4. Vì sao score không phải xác suất anomaly?

### Bài 5 — Chọn metric

Một hệ thống phát hiện lỗi thiết bị có 0,5% mẫu bất thường và validation có nhãn đã xác minh.

1. Vì sao accuracy không đủ?
2. Nên xem ROC-AUC hay PR-AUC, hoặc cả hai?
3. Nếu đội vận hành chỉ xử lý được 100 cảnh báo/ngày, threshold cần được chọn theo ràng buộc nào?
4. Vì sao cần báo số false positives tuyệt đối?

### Bài 6 — Phát hiện leakage

Một nhóm fit StandardScaler trên toàn bộ dữ liệu, sau đó fit One-Class SVM trên phần normal và đánh giá trên validation.

1. Bước nào gây leakage?
2. Vì sao scaler vẫn cần fit riêng trên train normal?
3. Cách sửa bằng Pipeline như thế nào?

### Bài 7 — Phân tích cảnh báo sai

Sau triển khai, 70% cảnh báo đến từ thiết bị mới vừa được nâng cấp firmware. Điều này có thể cho thấy điều gì?

1. Nêu ít nhất hai giả thuyết.
2. Cần kiểm tra những dữ liệu nào?
3. Vì sao không nên tự động nâng threshold ngay lập tức?
4. Nếu hành vi mới là bình thường, quy trình cập nhật vùng normal nên ra sao?

---

## 20. Đáp án tự đối chiếu

**Bài 1.**

1. Đây là **novelty detection**, vì có tập normal đã xác minh và muốn phát hiện hành vi mới trong luồng dữ liệu sau.
2. Fit trên 50.000 bản ghi normal đã kiểm tra; dùng validation/test theo thời gian để đánh giá.
3. Cảnh báo chưa xác minh có thể là anomaly thật. Đưa chúng vào normal sẽ làm vùng học bị nhiễm và dần chấp nhận hành vi bất thường.

**Bài 2.**

1. Trong thiết lập one-class SVM chuẩn, nu là cận trên của tỷ lệ lỗi huấn luyện, tức tỷ lệ mẫu train nằm ngoài vùng theo nghiệm tối ưu.
2. Nu là cận dưới của tỷ lệ support vectors.
3. Nu là tham số tối ưu hóa chứ không phải nhãn contamination đã biết. Tỷ lệ anomaly thực tế và phân phối dữ liệu triển khai có thể khác.

**Bài 3.**

1. Linear kernel chỉ tạo biên tuyến tính trong không gian đầu vào, có thể khó bao quanh hai vùng normal tách biệt.
2. RBF tạo biên phi tuyến, có thể mô hình hóa vùng bình thường gồm nhiều cấu trúc cục bộ.
3. Gamma quá lớn tạo biên quá cục bộ, có thể ôm sát điểm train và học nhiễu.
4. RBF dùng khoảng cách Euclidean; feature có scale lớn sẽ chi phối khoảng cách nếu không chuẩn hóa.

**Bài 4.**

1. Điểm thứ ba −0,2 và thứ tư −1,4 là outlier vì decision_function âm.
2. Điểm 0,1 gần biên nhất trong bốn điểm.
3. Anomaly score cao nhất là 1,4, tương ứng decision_function −1,4.
4. Đây là điểm số hình học/kernel theo mô hình, không được hiệu chuẩn thành xác suất. Muốn có xác suất cần quy trình calibration riêng trên dữ liệu có nhãn phù hợp.

**Bài 5.**

1. Với 0,5% anomaly, mô hình dự đoán mọi điểm normal đã có thể đạt accuracy khoảng 99,5% nhưng recall bằng 0.
2. Xem cả ROC-AUC và PR-AUC; PR-AUC thường hữu ích hơn khi anomaly rất hiếm vì tập trung vào precision/recall của lớp dương.
3. Chọn threshold trên validation để số cảnh báo dự kiến phù hợp năng lực xử lý 100/ngày, đồng thời xem recall và chi phí bỏ sót.
4. Một tỷ lệ false positive nhỏ vẫn có thể tạo hàng nghìn cảnh báo nếu lưu lượng lớn; số lượng tuyệt đối quyết định tải điều tra.

**Bài 6.**

1. StandardScaler được fit trên toàn bộ dữ liệu, gồm validation, trước khi chia.
2. Mean và scale của validation đã ảnh hưởng phép biến đổi. Điều này làm đánh giá không còn độc lập dù scaler không dùng nhãn.
3. Đặt StandardScaler và OneClassSVM trong Pipeline; fit Pipeline trên X_train_normal, transform/score validation bằng pipeline đã fit.

**Bài 7.**

1. Có thể firmware tạo hành vi kỹ thuật mới nhưng hợp lệ; hoặc firmware gây lỗi thực sự; cũng có thể pipeline đổi đơn vị/schema hay feature distribution.
2. Kiểm tra phiên bản firmware, thời điểm nâng cấp, phân phối feature, missing, score, log lỗi, xác nhận kỹ thuật và tỷ lệ cảnh báo trước/sau nâng cấp.
3. Nâng threshold có thể che giấu lỗi thật và làm giảm recall. Cần xác định nguyên nhân trước.
4. Xác minh hành vi mới là normal, bổ sung dữ liệu đại diện vào tập normal có version, huấn luyện lại và đánh giá trên giai đoạn độc lập trước khi triển khai.

## 21. Ghi nhớ

- **One-Class SVM** học một vùng trong không gian đặc trưng để mô tả dữ liệu bình thường, rồi gắn cờ điểm nằm ngoài biên.
- **Novelty detection** thường fit trên normal đã xác minh; **outlier detection** có thể fit trên dữ liệu đã chứa một tỷ lệ ngoại lệ.
- **nu** là cận trên tỷ lệ lỗi train và cận dưới tỷ lệ support vectors trong thiết lập chuẩn; không phải tỷ lệ anomaly thực tế được bảo đảm.
- **RBF kernel** mô hình hóa biên phi tuyến; **gamma** điều khiển mức độ cục bộ của ảnh hưởng kernel.
- Scale feature là quan trọng vì RBF dựa trên khoảng cách; đặt imputer/scaler trong Pipeline.
- Trong scikit-learn, predict trả +1 cho inlier và −1 cho outlier; decision_function dương là normal, âm là anomaly.
- Anomaly score có thể định nghĩa là âm decision_function để điểm cao nghĩa là đáng nghi hơn; score không phải xác suất.
- Chọn nu, gamma và threshold bằng validation; dùng PR-AUC, recall, precision và số cảnh báo khi anomaly hiếm.
- Kiểm tra false positives, false negatives, dữ liệu theo thời gian và drift; không tự động xem mọi outlier là gian lận.
- Kernel One-Class SVM có thể tốn tài nguyên khi số mẫu lớn; benchmark với phương pháp thay thế khi cần.

One-Class SVM hữu ích khi có thể mô tả đáng tin cậy vùng hành vi bình thường và muốn tìm những quan sát lệch khỏi vùng đó. Chất lượng phát hiện phụ thuộc vào **độ đại diện của tập normal, cách scale feature, lựa chọn nu/gamma và ngưỡng cảnh báo được đánh giá trên dữ liệu phù hợp**.
