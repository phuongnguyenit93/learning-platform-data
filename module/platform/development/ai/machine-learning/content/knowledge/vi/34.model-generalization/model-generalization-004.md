# Ảnh hưởng của số lượng mẫu, nhiễu nhãn và số chiều đặc trưng

## 1. Vì sao ba yếu tố này quyết định khả năng khái quát hóa?

Một mô hình học máy không chỉ cần dự đoán tốt trên dữ liệu đã dùng để huấn luyện. Mô hình còn phải hoạt động tốt trên những mẫu mới đến từ môi trường mà ta quan tâm. Khả năng làm được điều đó gọi là **khả năng khái quát hóa** (*generalization*).

Ba yếu tố thường ảnh hưởng mạnh đến khả năng này:

1. **Số lượng mẫu:** mô hình có bao nhiêu ví dụ đủ đại diện để học quy luật?
2. **Nhiễu nhãn:** nhãn hoặc giá trị mục tiêu có phản ánh đúng hiện tượng cần dự đoán không?
3. **Số chiều đặc trưng:** dữ liệu được mô tả bằng bao nhiêu biến, và bao nhiêu biến thực sự mang thông tin hữu ích?

Ba yếu tố không hoạt động độc lập. Khi số chiều tăng, thường cần nhiều dữ liệu hơn để ước lượng quan hệ ổn định. Khi nhãn nhiễu, thêm dữ liệu có thể giúp giảm dao động ngẫu nhiên, nhưng không tự sửa được sai lệch có hệ thống trong cách gán nhãn. Khi có quá nhiều đặc trưng không liên quan, mô hình có thể học các tương quan ngẫu nhiên, đặc biệt nếu số mẫu ít.

Trong mô-đun **AI_MACHINE_LEARNING**, việc đánh giá các yếu tố này giúp người học phân tích sai số và khả năng khái quát hóa sau khi chuẩn bị dữ liệu, xây dựng đặc trưng và huấn luyện mô hình. Cần xem cả quy mô dữ liệu, chất lượng nhãn và độ phức tạp của biểu diễn trước khi kết luận mô hình đang thiếu dữ liệu hay đang quá khớp.

Sau bài học, bạn có thể:

- Phân biệt hiệu năng trên train với hiệu năng trên dữ liệu mới.
- Giải thích ảnh hưởng của số lượng mẫu và learning curve.
- Phân biệt số mẫu ghi nhận với số mẫu độc lập và hiệu quả.
- Nhận diện nhiễu nhãn ngẫu nhiên, nhiễu phụ thuộc lớp và sai lệch gán nhãn.
- Giải thích vì sao nhãn sai đặt giới hạn cho chất lượng học.
- Phân tích ảnh hưởng của số chiều, đặc trưng dư thừa và đặc trưng không liên quan.
- Hiểu hiện tượng thưa dữ liệu và curse of dimensionality.
- Chẩn đoán tương tác giữa số mẫu, nhiễu nhãn và số chiều.
- Chọn biện pháp thu thập dữ liệu, làm sạch nhãn, regularization và chọn đặc trưng.
- Thiết kế thí nghiệm để đo đóng góp của từng yếu tố mà không rò rỉ dữ liệu.

## 2. Khả năng khái quát hóa và các nguồn sai số

### 2.1. Training error và generalization error

Giả sử dữ liệu được sinh từ một phân phối thực tế \(P(X,Y)\). Mục tiêu lý tưởng là tối thiểu hóa rủi ro kỳ vọng:

\[
R(f)=\mathbb{E}_{(X,Y)\sim P}
\left[\ell(f(X),Y)\right].
\]

Ta không biết toàn bộ phân phối \(P\), nên dùng tập huấn luyện gồm \(n\) mẫu để ước lượng:

\[
\hat R_n(f)=
\frac{1}{n}\sum_{i=1}^{n}
\ell(f(x_i),y_i).
\]

\(\hat R_n\) là empirical risk hay training loss. Rủi ro trên phân phối dữ liệu mới là generalization risk. Chênh lệch giữa hai đại lượng thường được gọi là generalization gap:

\[
Gap=R(f)-\hat R_n(f).
\]

Trong thực tế, ta ước lượng hiệu năng ngoài mẫu bằng validation hoặc test set. Kết quả này chỉ đáng tin nếu cách chia dữ liệu phản ánh tình huống sử dụng và không để thông tin test tham gia vào quá trình lựa chọn mô hình.

### 2.2. Bias, variance và noise

Với hồi quy và squared error, sai số dự báo thường được phân tích thành ba thành phần trực giác:

- **Bias:** sai lệch do mô hình quá đơn giản hoặc giả định không phù hợp.
- **Variance:** độ nhạy của mô hình với tập huấn luyện cụ thể.
- **Irreducible noise:** biến động vốn có trong dữ liệu mà các đặc trưng hiện tại không giải thích được.

Mô hình quá đơn giản có thể underfit: sai số train và validation đều cao. Mô hình quá linh hoạt có thể overfit: sai số train thấp nhưng validation cao.

Nhiều mẫu đại diện hơn thường giúp giảm variance. Regularization và giảm độ phức tạp có thể giảm variance nhưng đôi khi làm bias tăng. Nhiễu nhãn làm bài toán khó hơn vì mục tiêu huấn luyện không còn hoàn toàn trùng với hiện tượng cần học.

### 2.3. Cần xác định đúng đơn vị đánh giá

Một tập dữ liệu có thể gồm nhiều bản ghi nhưng không phải tất cả đều độc lập:

- Nhiều ảnh gần giống nhau của cùng một người.
- Nhiều giao dịch của cùng một khách hàng.
- Nhiều cửa sổ chồng lấn lấy từ cùng một chuỗi cảm biến.
- Nhiều lần đo của cùng một thiết bị trong một ca vận hành.

Nếu chia ngẫu nhiên các bản ghi, những mẫu gần như trùng nhau có thể xuất hiện ở cả train và test. Kết quả test khi đó phản ánh khả năng nhận diện bản ghi quen thuộc hơn là khả năng khái quát sang cá thể hoặc giai đoạn mới.

Cần xác định mục tiêu là dự báo mẫu mới của đối tượng đã biết, đối tượng hoàn toàn mới hay giai đoạn tương lai. Đơn vị chia dữ liệu phải phù hợp với mục tiêu đó.

## 3. Ảnh hưởng của số lượng mẫu

### 3.1. Vì sao thêm mẫu thường giúp ích?

Mỗi mẫu cung cấp thông tin về quan hệ giữa đặc trưng và mục tiêu. Khi có nhiều mẫu đại diện hơn:

- Ước lượng tham số thường ít dao động hơn.
- Mô hình có cơ hội quan sát nhiều trường hợp hiếm.
- Các mẫu ngoại lệ ngẫu nhiên ít chi phối trung bình hơn.
- Tập huấn luyện có thể bao phủ tốt hơn các vùng của không gian đặc trưng.
- Việc tách train, validation và test có thể đáng tin hơn.

Tuy nhiên, lợi ích này phụ thuộc vào chất lượng và tính đại diện của dữ liệu. Một triệu bản ghi trùng lặp hoặc lệch về một nhóm không tương đương một triệu ví dụ độc lập, đa dạng.

### 3.2. Learning curve

Learning curve mô tả hiệu năng khi thay đổi số mẫu huấn luyện. Ta huấn luyện cùng một quy trình trên các tập con có kích thước tăng dần, rồi đo training score và validation score.

Một learning curve thường có ba vùng:

1. **Ít dữ liệu:** kết quả dao động mạnh; mô hình có thể học không ổn định.
2. **Dữ liệu tăng:** validation score thường cải thiện rõ.
3. **Lợi ích giảm dần:** đường validation bắt đầu phẳng; thêm dữ liệu vẫn có thể giúp nhưng cần nhiều mẫu hơn để tạo thay đổi nhỏ.

Learning curve có thể giúp phân biệt một số tình huống:

| Quan sát | Diễn giải có thể có | Hướng xử lý |
| --- | --- | --- |
| Train và validation đều kém | Underfit, feature yếu hoặc nhãn quá nhiễu | Cải thiện biểu diễn, mô hình hoặc nhãn |
| Train tốt, validation kém | Overfit hoặc phân phối train/test khác nhau | Regularization, giảm độ phức tạp, kiểm tra split |
| Khoảng cách train-validation lớn và vẫn lớn | Variance cao hoặc thiếu dữ liệu đại diện | Thêm dữ liệu, regularization, giảm feature |
| Hai đường gần nhau nhưng đều kém | Bias cao, thiếu thông tin hoặc noise floor lớn | Xem lại feature, mục tiêu và chất lượng nhãn |
| Validation tiếp tục cải thiện khi tăng mẫu | Dữ liệu bổ sung có thể còn giá trị | Cân nhắc thu thập thêm mẫu |

Đường learning curve không tự chỉ ra nguyên nhân duy nhất. Ví dụ, validation kém có thể do phân phối test khác train chứ không chỉ do overfit.

### 3.3. Quy luật giảm sai số không phải tuyến tính

Trong nhiều bài toán, tăng số mẫu từ 100 lên 200 có thể cải thiện nhiều hơn tăng từ 10.000 lên 10.100. Đây là lợi ích giảm dần.

Với một số ước lượng thống kê dưới giả định độc lập và điều kiện phù hợp, sai số chuẩn giảm gần theo:

\[
SE\propto\frac{1}{\sqrt{n}}.
\]

Đây là trực giác hữu ích, không phải công thức dự báo chính xác cho mọi mô hình học máy. Mức cải thiện thực tế còn phụ thuộc độ phức tạp mô hình, chất lượng nhãn, phân phối dữ liệu và cách lấy mẫu.

### 3.4. Số mẫu cần thiết phụ thuộc độ phức tạp

Một mô hình có nhiều bậc tự do hoặc khả năng biểu diễn rất linh hoạt thường cần nhiều dữ liệu hơn để tránh học nhiễu. Tuy nhiên, số tham số không phải thước đo đầy đủ của độ phức tạp hiệu dụng.

Các yếu tố khác gồm:

- Regularization.
- Cấu trúc mô hình và giả định inductive bias.
- Mức độ tương quan giữa đặc trưng.
- Mức độ tách biệt giữa các lớp.
- Độ nhiễu của mục tiêu.
- Mức độ bao phủ các trường hợp trong dữ liệu.

Vì vậy, không có quy tắc đơn giản kiểu “mỗi feature cần đúng 10 mẫu” áp dụng cho mọi bài toán.

### 3.5. Số mẫu hiệu quả

Khi dữ liệu có tương quan, số mẫu ghi nhận \(n\) có thể lớn hơn nhiều số mẫu độc lập hiệu quả.

Ví dụ, 10.000 cửa sổ cảm biến chồng lấn lấy từ cùng một máy trong một ngày có thể chứa ít thông tin mới hơn 10.000 cửa sổ từ nhiều máy và nhiều điều kiện vận hành.

Với chuỗi thời gian, cần chú ý:

- Tự tương quan theo thời gian.
- Cửa sổ chồng lấn.
- Các lần đo lặp trên cùng cá thể.
- Nhiều bản ghi từ cùng một phiên hoặc nhóm.
- Drift khiến dữ liệu cũ không còn đại diện.

Có thể dùng split theo thời gian, group split hoặc cluster-aware evaluation tùy mục tiêu.

### 3.6. Mất cân bằng lớp và số lượng mẫu

Tổng số mẫu lớn không bảo đảm lớp hiếm có đủ ví dụ. Ví dụ, dữ liệu phát hiện gian lận có 1.000.000 giao dịch nhưng chỉ 100 giao dịch gian lận. Mô hình có thể đạt accuracy cao bằng cách dự đoán tất cả là không gian lận.

Cần xem:

- Số mẫu mỗi lớp.
- Recall và precision theo lớp.
- Macro-F1 hoặc balanced accuracy.
- Số cá thể độc lập trong mỗi lớp.
- Độ bao phủ của các trường hợp hiếm.

Thu thập thêm dữ liệu lớp hiếm có thể hữu ích hơn thu thập thêm nhiều mẫu của lớp đã dư thừa.

## 4. Ảnh hưởng của nhiễu nhãn

### 4.1. Nhiễu nhãn là gì?

Nhãn là giá trị mục tiêu mà mô hình được yêu cầu dự đoán. Nhiễu nhãn xảy ra khi nhãn quan sát không phản ánh chính xác nhãn thật hoặc định nghĩa mục tiêu.

Ký hiệu:

- \(Y\): nhãn thật hoặc trạng thái mục tiêu theo định nghĩa.
- \(\tilde Y\): nhãn quan sát được trong dữ liệu.

Với hồi quy, nhiễu mục tiêu thường được mô tả bằng:

\[
\tilde Y=Y+\varepsilon.
\]

Nếu \(\mathbb{E}[\varepsilon\mid X]=0\), kỳ vọng có điều kiện của target quan sát vẫn bằng kỳ vọng có điều kiện của target thật. Nếu thêm giả định \(\varepsilon\) độc lập có điều kiện với \(Y\) khi biết \(X\), phương sai của nhiễu được cộng vào phương sai target quan sát. Nếu sai số đo có thiên lệch, tức \(\mathbb{E}[\varepsilon\mid X]\neq0\), mục tiêu quan sát có thể bị dịch có hệ thống.

Nhiễu nhãn có thể xuất hiện khi:

- Người gán nhãn đọc nhầm hoặc bỏ sót chi tiết.
- Tiêu chí gán nhãn mơ hồ.
- Thiết bị đo hoặc hệ thống ghi nhận sai.
- Nhãn được tạo tự động bằng rule không hoàn hảo.
- Dữ liệu được hợp nhất từ nhiều nguồn có định nghĩa khác nhau.
- Trạng thái thực sự thay đổi theo thời gian nhưng nhãn được ghi nhận trễ.

### 4.2. Nhiễu ngẫu nhiên và sai lệch có hệ thống

**Nhiễu ngẫu nhiên:** một tỷ lệ mẫu bị gán nhãn sai tương đối ngẫu nhiên. Nếu có đủ mẫu và giả định phù hợp, mô hình có thể học xu hướng chung, nhưng vẫn chịu một mức bất định và giới hạn hiệu năng.

**Sai lệch có hệ thống:** một số nhóm luôn bị gán nhãn sai theo cùng một hướng. Ví dụ, quy trình gán nhãn đánh dấu một nhóm giao dịch hợp lệ là gian lận thường xuyên hơn do tiêu chí không phù hợp.

Thêm nhiều dữ liệu mang cùng sai lệch có thể làm mô hình học sai lệch đó ổn định hơn. Vì vậy, tăng số lượng mẫu không thay thế được kiểm tra chất lượng nhãn.

### 4.3. Nhiễu nhãn đối xứng

Trong phân loại nhị phân, mô hình đơn giản về nhiễu đối xứng giả định mỗi nhãn bị lật với xác suất \(\eta\), không phụ thuộc lớp hoặc đặc trưng:

\[
P(\tilde Y\neq Y)=\eta.
\]

Nếu \(\eta=0.1\), khoảng 10% nhãn bị đảo trong mô hình lý tưởng này.

Trong phân loại nhị phân, nếu \(\eta=0.5\), nhãn quan sát không còn thông tin về nhãn thật theo giả định lật độc lập này; nếu \(\eta>0.5\), nhãn có xu hướng bị đảo ngược. Phân tích thông thường về nhiễu đối xứng có ích nhất khi \(\eta<0.5\).

Đây là giả định đơn giản để phân tích. Dữ liệu thực thường có xác suất gán sai khác nhau theo lớp, nhóm, người gán nhãn hoặc độ khó của mẫu.

### 4.4. Nhiễu phụ thuộc lớp và phụ thuộc mẫu

Nhiễu phụ thuộc lớp xảy ra khi:

\[
P(\tilde Y=j\mid Y=i)
\]

thay đổi theo lớp thật \(i\) và lớp quan sát \(j\).

Có thể biểu diễn bằng ma trận chuyển nhãn:

\[
T_{ij}=P(\tilde Y=j\mid Y=i).
\]

Mỗi hàng của ma trận \(T\) là một phân phối xác suất nên có tổng bằng 1.

Nhiễu phụ thuộc mẫu (*instance-dependent noise*) còn phức tạp hơn: xác suất gán sai thay đổi theo đặc trưng \(X\). Những mẫu mờ, thiếu thông tin hoặc nằm gần ranh giới lớp thường dễ bị gán sai hơn.

Trong những trường hợp này, một tỷ lệ noise duy nhất không mô tả đầy đủ vấn đề.

### 4.5. Nhiễu nhãn tạo ra giới hạn hiệu năng

Nếu nhãn huấn luyện không nhất quán, mô hình có thể học một ranh giới quyết định dao động hoặc lệch. Ngay cả khi mô hình ghi nhớ được tập train, điều đó không chứng minh đã học đúng khái niệm.

Một số biểu hiện:

- Training loss giảm nhưng validation performance không cải thiện.
- Mô hình rất tự tin với các ví dụ bị gán nhãn sai.
- Kết quả thay đổi mạnh khi thay một phần nhỏ dữ liệu.
- Các annotator bất đồng nhiều ở cùng một nhóm mẫu.
- Lỗi tập trung tại vùng ranh giới hoặc nhóm khó phân loại.

Cần phân biệt nhiễu nhãn với irreducible noise của đặc trưng: một mẫu có thể thật sự mơ hồ ngay cả khi người gán nhãn tuân thủ quy trình hoàn hảo.

### 4.6. Nhãn validation và test cũng có thể nhiễu

Nếu chỉ làm sạch nhãn train mà giữ validation/test không đáng tin, việc chọn mô hình vẫn có thể sai. Ngược lại, nếu sửa test sau khi xem kết quả dự đoán, ta có nguy cơ điều chỉnh test theo mô hình.

Một quy trình phù hợp là:

- Định nghĩa tiêu chí gán nhãn trước khi huấn luyện.
- Lấy mẫu kiểm tra nhãn theo quy trình độc lập.
- Dùng nhiều annotator hoặc chuyên gia phân xử với các trường hợp quan trọng.
- Giữ một bộ đánh giá có nhãn chất lượng cao, được kiểm soát truy cập.
- Ghi nhận mức độ bất đồng hoặc nhãn không chắc chắn thay vì ép mọi trường hợp vào một nhãn giả chắc chắn.

## 5. Đo lường và xử lý nhiễu nhãn

### 5.1. Kiểm tra độ đồng thuận giữa người gán nhãn

Nếu có nhiều người gán nhãn, có thể xem:

- Tỷ lệ đồng thuận trực tiếp.
- Cohen's kappa cho hai annotator trong bối cảnh phù hợp.
- Fleiss' kappa cho nhiều annotator trong bối cảnh phù hợp.
- Confusion matrix giữa các annotator.
- Mức độ bất đồng theo lớp hoặc nhóm mẫu.

Các chỉ số hiệu chỉnh theo đồng thuận ngẫu nhiên có giả định riêng. Không nên xem một con số kappa là bằng chứng tuyệt đối về chất lượng nhãn; cần xem cả định nghĩa lớp và phân bố nhãn.

### 5.2. Lấy mẫu kiểm tra nhãn

Không nhất thiết phải kiểm tra lại toàn bộ dữ liệu ngay lập tức. Có thể lấy mẫu có chiến lược:

- Mẫu ngẫu nhiên để ước lượng tỷ lệ lỗi chung.
- Mẫu mô hình có độ tự tin thấp.
- Mẫu mà các mô hình khác nhau dự đoán khác nhau.
- Mẫu thuộc lớp hiếm.
- Mẫu có đặc trưng bất thường hoặc nằm gần ranh giới.
- Mẫu từ nguồn dữ liệu hoặc annotator có tỷ lệ bất đồng cao.

Nếu lấy mẫu ưu tiên theo độ khó, kết quả kiểm tra không đại diện cho tỷ lệ lỗi toàn bộ. Cần ghi lại cơ chế lấy mẫu khi báo cáo.

### 5.3. Quy trình làm sạch nhãn

1. Xác định nhãn nào đáng nghi và lý do.
2. Đối chiếu với nguồn dữ liệu gốc hoặc bằng chứng độc lập.
3. Dùng tiêu chí gán nhãn được tài liệu hóa.
4. Yêu cầu chuyên gia phân xử trường hợp bất đồng.
5. Giữ lại lịch sử thay đổi nhãn và người thực hiện.
6. Huấn luyện lại và so sánh trên bộ đánh giá độc lập.

Không nên tự động sửa nhãn chỉ vì mô hình dự đoán khác nhãn hiện tại. Mô hình cũng có thể sai, đặc biệt với trường hợp hiếm.

### 5.4. Biện pháp mô hình hóa

Tùy bối cảnh có thể thử:

- Robust loss hoặc thuật toán robust với nhãn nhiễu.
- Sample weighting khi có căn cứ về độ tin cậy.
- Label smoothing trong một số mô hình phân loại để tránh xác suất quá cực đoan.
- Semi-supervised learning hoặc phương pháp học với nhãn không chắc chắn.
- Mô hình hóa ma trận nhiễu khi giả định và dữ liệu hỗ trợ việc ước lượng.
- Loại bỏ hoặc gắn cờ các mẫu không thể xác minh, nếu phù hợp với mục tiêu.

Các kỹ thuật này không tự biến nhãn sai thành nhãn đúng. Cần kiểm chứng bằng dữ liệu đánh giá có chất lượng cao và tránh dùng dự đoán của chính mô hình làm bằng chứng duy nhất.

## 6. Ảnh hưởng của số chiều đặc trưng

### 6.1. Số chiều là gì?

Nếu mỗi mẫu được biểu diễn bằng vector:

\[
x=(x_1,x_2,\ldots,x_d),
\]

thì \(d\) là số chiều đặc trưng.

Ví dụ:

- Một bảng khách hàng có 20 biến đầu vào: \(d=20\).
- Một vector cảm biến gồm 100 giá trị đo: \(d=100\).
- Một ảnh RGB kích thước \(64\times64\) có \(64\times64\times3=12.288\) giá trị đầu vào trước khi trích xuất đặc trưng.

Số chiều lớn không mặc định là xấu. Nếu mỗi chiều mang thông tin hữu ích và có đủ dữ liệu, biểu diễn giàu thông tin có thể cải thiện dự báo. Vấn đề xuất hiện khi số chiều tăng nhanh hơn lượng thông tin và khả năng kiểm soát độ phức tạp của mô hình.

### 6.2. Curse of dimensionality

Khi số chiều tăng, không gian đặc trưng có thể tăng rất nhanh về thể tích. Với dữ liệu phân bố trong một vùng, các mẫu trở nên thưa hơn nếu số lượng mẫu không tăng tương ứng.

Hệ quả có thể gồm:

- Cần nhiều mẫu hơn để bao phủ không gian.
- Láng giềng gần nhất có thể vẫn khá xa trong không gian nhiều chiều.
- Khoảng cách giữa các điểm có thể trở nên kém phân biệt.
- Ước lượng mật độ và quan hệ cục bộ khó hơn.
- Mô hình có nhiều cơ hội tìm thấy tương quan ngẫu nhiên.

Đây là nhóm hiện tượng thường gọi là **curse of dimensionality**. Tác động cụ thể phụ thuộc hình học dữ liệu, phân phối và thuật toán; không phải mọi mô hình đều chịu ảnh hưởng giống nhau.

### 6.3. Đặc trưng không liên quan

Một feature không liên quan đến target có thể thêm nhiễu vào quá trình học.

Ví dụ, dự báo nhu cầu cửa hàng có thể dùng:

- Lịch sử bán hàng.
- Giá và khuyến mãi.
- Ngày trong tuần.
- Một mã định danh ngẫu nhiên không có ý nghĩa dự báo.

Mã định danh ngẫu nhiên có thể tình cờ tương quan với target trong tập train. Mô hình linh hoạt có thể khai thác tương quan đó nhưng thất bại trên dữ liệu mới.

Đặc trưng không liên quan còn làm tăng chi phí lưu trữ, xử lý, chuẩn hóa và giải thích.

### 6.4. Đặc trưng dư thừa và đa cộng tuyến

Hai feature có thể mang thông tin gần giống nhau:

- Doanh thu ngày và tổng doanh thu tuần.
- Nhiệt độ Celsius và Fahrenheit.
- Một biến gốc cùng nhiều biến biến đổi tuyến tính của nó.

Đặc trưng dư thừa không nhất thiết làm mọi mô hình kém đi, nhưng có thể:

- Làm hệ số hồi quy khó ổn định.
- Tăng số chiều mà không tăng nhiều thông tin.
- Làm feature importance khó diễn giải.
- Tăng chi phí tính toán.
- Khiến việc chọn feature trở nên nhạy với mẫu train.

Với mô hình tuyến tính, đa cộng tuyến làm phương sai của hệ số tăng và diễn giải hệ số riêng lẻ khó hơn. Regularization hoặc loại bớt biến tương quan có thể giúp ổn định.

### 6.5. Tỷ lệ số mẫu trên số chiều

Tỷ lệ \(n/d\) là một chỉ báo thô để bắt đầu xem xét:

- \(n\) nhỏ so với \(d\): nguy cơ ước lượng không ổn định hoặc overfit có thể cao.
- \(n\) lớn hơn nhiều so với \(d\): thường thuận lợi hơn cho mô hình đơn giản, nhưng vẫn cần dữ liệu đại diện và nhãn đáng tin.
- \(d\) rất lớn nhưng dữ liệu có cấu trúc thưa hoặc nhiều feature không liên quan: regularization và lựa chọn biểu diễn có thể quan trọng.

Không có ngưỡng \(n/d\) chung cho mọi thuật toán. Một mô hình tuyến tính regularized trong không gian cao chiều có thể hoạt động tốt nếu tín hiệu thưa và điều kiện phù hợp; một mô hình phi tuyến vẫn có thể overfit khi \(n/d\) lớn nếu dữ liệu lệch hoặc label noise cao.

## 7. Biện pháp kiểm soát số chiều

### 7.1. Feature selection

Feature selection chọn một tập con đặc trưng:

- **Filter methods:** xếp hạng theo tương quan, kiểm định thống kê hoặc mutual information.
- **Wrapper methods:** đánh giá các tập con bằng hiệu năng mô hình, ví dụ recursive feature elimination.
- **Embedded methods:** lựa chọn trong quá trình huấn luyện, ví dụ L1 regularization hoặc feature importance của một số mô hình cây.

Ưu điểm là giữ lại feature gốc, dễ giải thích hơn trong nhiều ứng dụng. Hạn chế là lựa chọn có thể không ổn định khi feature tương quan hoặc số mẫu nhỏ.

### 7.2. Dimensionality reduction

Giảm chiều biến đổi dữ liệu sang không gian có ít tọa độ hơn.

Ví dụ:

- PCA tìm các hướng phương sai lớn nhất trong dữ liệu.
- Truncated SVD phù hợp với một số ma trận thưa.
- Autoencoder học biểu diễn nén bằng mạng neural.

Giảm chiều có thể làm dữ liệu gọn hơn nhưng không bảo đảm giữ thông tin dự báo. PCA tối đa hóa phương sai của \(X\), không trực tiếp tối đa hóa khả năng dự đoán \(Y\).

Mọi phép biến đổi cần được fit trên training data trong từng fold, sau đó mới áp dụng lên validation/test.

### 7.3. Regularization

Regularization giới hạn độ lớn hoặc độ phức tạp của mô hình.

**Ridge (L2):**

\[
\mathcal{J}(\beta)
=
\mathcal{L}(\beta)+\lambda\sum_j\beta_j^2.
\]

Ridge co hệ số về gần 0 nhưng thường không đưa chúng về đúng 0. Nó hữu ích khi nhiều feature có đóng góp nhỏ và tương quan.

**Lasso (L1):**

\[
\mathcal{J}(\beta)
=
\mathcal{L}(\beta)+\lambda\sum_j|\beta_j|.
\]

Lasso có thể đưa một số hệ số về 0, tạo lựa chọn đặc trưng. Khi nhiều feature tương quan mạnh, feature được giữ lại có thể thay đổi giữa các mẫu train.

Elastic Net kết hợp L1 và L2, có thể phù hợp khi muốn sparsity nhưng vẫn ổn định hơn trong nhóm feature tương quan.

### 7.4. Giới hạn độ phức tạp mô hình

Ngoài số chiều đầu vào, có thể kiểm soát độ phức tạp bằng:

- Giới hạn độ sâu cây.
- Tăng regularization.
- Early stopping.
- Giảm số hidden units hoặc layers khi dữ liệu nhỏ.
- Dropout trong một số mạng neural.
- Giảm số tương tác hoặc bậc đa thức.
- Chọn mô hình có giả định phù hợp hơn với dữ liệu.

Không nên giảm chiều chỉ để đạt một con số nhỏ. Mục tiêu là giữ thông tin hữu ích và cải thiện hiệu năng ngoài mẫu.

## 8. Tương tác giữa số lượng mẫu, nhiễu nhãn và số chiều

### 8.1. Nhiều mẫu nhưng nhãn sai

Nếu nhãn nhiễu ngẫu nhiên, thêm mẫu có thể giúp mô hình ước lượng xu hướng chung ổn định hơn. Tuy nhiên, nhãn sai vẫn tạo giới hạn và có thể làm giảm chất lượng dự báo.

Nếu nhãn sai có hệ thống, thêm nhiều mẫu từ cùng quy trình gán nhãn có thể làm sai lệch được học chắc chắn hơn. Cần cải thiện quy trình gán nhãn hoặc mô hình hóa nguồn nhiễu.

### 8.2. Nhiều chiều nhưng ít mẫu

Khi số chiều lớn và số mẫu ít:

- Mô hình có thể tìm thấy tương quan ngẫu nhiên.
- Hệ số có thể dao động mạnh giữa các lần chia train.
- Feature selection có thể không ổn định.
- Khoảng cách trong không gian đặc trưng có thể kém hữu ích.

Hướng xử lý gồm regularization, feature selection dựa trên train, giảm chiều và thu thập thêm mẫu đại diện.

### 8.3. Nhiều mẫu nhưng feature không đại diện

Thêm mẫu từ cùng một nhóm hoặc cùng một giai đoạn không nhất thiết giúp mô hình áp dụng cho nhóm hoặc giai đoạn khác.

Ví dụ, một mô hình dự báo lỗi máy được huấn luyện trên hàng triệu bản ghi từ một loại máy trong điều kiện bình thường có thể vẫn kém khi gặp loại máy khác hoặc điều kiện tải mới.

Cần cải thiện coverage của dữ liệu theo cá thể, điều kiện và thời gian.

### 8.4. Nhiễu nhãn trong không gian nhiều chiều

Khi số chiều lớn, mô hình có thể tìm thấy các tổ hợp feature giải thích cả những nhãn sai. Mô hình càng linh hoạt, nguy cơ ghi nhớ noise càng cao.

Có thể cần kết hợp:

- Kiểm tra chất lượng nhãn.
- Regularization.
- Giới hạn feature.
- Tăng dữ liệu đại diện.
- Validation và test độc lập.
- Kiểm tra độ ổn định qua nhiều lần chia dữ liệu.

### 8.5. Bảng chẩn đoán kết hợp

| Số mẫu | Nhiễu nhãn | Số chiều | Rủi ro nổi bật | Hướng ưu tiên |
| --- | --- | --- | --- | --- |
| Ít | Thấp | Thấp | Ước lượng chưa ổn định | Thu thập thêm mẫu đại diện |
| Ít | Cao | Cao | Overfit vào noise, ranh giới không ổn định | Kiểm tra nhãn, giảm chiều, regularization |
| Nhiều | Cao | Thấp | Học quy luật gán nhãn sai | Cải thiện nhãn và quy trình đo |
| Nhiều | Thấp | Cao | Feature dư thừa, chi phí và variance | Feature selection, regularization |
| Nhiều | Thấp | Hợp lý | Có thể học tốt hơn | Kiểm chứng bằng validation ngoài mẫu |
| Ít | Thấp | Cao | Không gian thưa, nhiều tham số | Giảm độ phức tạp và chọn feature |

Bảng này là hướng chẩn đoán ban đầu, không phải quy tắc tự động. Cần xem thêm phân phối dữ liệu, thuật toán và mục tiêu sử dụng.

## 9. Phân tích lỗi để biết nên thu thập gì tiếp theo

### 9.1. Không chỉ hỏi “cần thêm bao nhiêu mẫu?”

Hãy hỏi mẫu nào đang thiếu:

- Lớp hiếm có quá ít ví dụ không?
- Có thiếu cá thể, thiết bị hoặc khu vực mới không?
- Có thiếu mùa vụ hoặc điều kiện vận hành khác không?
- Có thiếu các trường hợp gần ranh giới quyết định không?
- Có nhóm nào có tỷ lệ nhãn sai cao không?

Thu thập đúng nhóm thiếu có thể giá trị hơn tăng đều số mẫu ở mọi nhóm.

### 9.2. Error analysis theo nhóm

Tách metric theo:

- Lớp hoặc nhóm mục tiêu.
- Nguồn dữ liệu.
- Người gán nhãn.
- Thời gian.
- Thiết bị hoặc cá thể.
- Mức độ đầy đủ của feature.
- Vùng giá trị dự báo.

Nếu lỗi tập trung ở một annotator hoặc một nguồn, cần kiểm tra quy trình dữ liệu. Nếu lỗi tập trung ở một nhóm chưa được đại diện, cần lấy thêm mẫu nhóm đó.

### 9.3. Độ ổn định qua nhiều lần chia dữ liệu

Chạy validation qua nhiều seed hoặc fold phù hợp để xem:

- Metric có dao động mạnh không?
- Feature được chọn có ổn định không?
- Hệ số hoặc tầm quan trọng feature có đổi nhiều không?
- Nhóm lỗi có lặp lại không?

Nếu hiệu năng thay đổi lớn theo split, mô hình có thể đang dựa vào một số mẫu hoặc nhóm nhỏ.

## 10. Thiết kế thí nghiệm có kiểm soát

### 10.1. Thay đổi một yếu tố tại một thời điểm

Để hiểu tác động của từng yếu tố, có thể thiết kế:

- Cùng mô hình và feature, thay số lượng mẫu.
- Cùng dữ liệu, so sánh nhãn gốc và nhãn đã được kiểm tra.
- Cùng số mẫu, thay số feature hoặc phương pháp giảm chiều.
- So sánh kết hợp: nhiều mức số mẫu với nhiều mức feature.

Giữ các yếu tố khác càng nhất quán càng tốt. Khi các yếu tố tương tác, thí nghiệm factorial hoặc ablation theo nhóm có thể cho thấy tác động kết hợp.

### 10.2. Không dùng test để chọn feature

Feature selection, scaling, PCA, ngưỡng loại ngoại lai và các bước preprocessing đều có thể học thông tin từ dữ liệu.

Quy trình đúng:

1. Chia train/validation/test trước.
2. Fit preprocessing và feature selection trên train.
3. Dùng validation để chọn siêu tham số.
4. Khóa quy trình.
5. Đánh giá trên test cuối cùng.

Với dữ liệu nhóm hoặc chuỗi thời gian, cách chia phải giữ nhóm hoặc thứ tự thời gian theo mục tiêu.

### 10.3. So sánh công bằng

Khi so sánh hai cấu hình:

- Dùng cùng split hoặc cùng các fold.
- Dùng cùng metric chính.
- Dùng cùng ngân sách tuning nếu có thể.
- Báo cáo độ dao động, không chỉ một kết quả.
- Ghi rõ số mẫu, số feature và tỷ lệ nhiễu nhãn.
- Không chọn cấu hình chỉ vì một lần chạy may mắn.

## 11. Ví dụ Python: ảnh hưởng của số mẫu và số chiều

Ví dụ sau tạo dữ liệu phân loại tổng hợp với 100 đặc trưng, trong đó chỉ 10 đặc trưng mang tín hiệu trực tiếp, 10 đặc trưng dư thừa và phần còn lại là nhiễu. Nhãn huấn luyện được lật ngẫu nhiên ở một tỷ lệ nhất định; nhãn test giữ nguyên để mô phỏng một bộ đánh giá đáng tin cậy.

Ví dụ dùng Logistic Regression có regularization, so sánh số lượng mẫu huấn luyện và số đặc trưng được chọn. Đây là thí nghiệm minh họa, không phải kết luận rằng một cấu hình luôn tốt nhất.

~~~python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Tạo dữ liệu: 10 feature informative, 10 redundant, còn lại noise.
X, y_clean = make_classification(
    n_samples=4000,
    n_features=100,
    n_informative=10,
    n_redundant=10,
    n_repeated=0,
    n_classes=2,
    class_sep=1.0,
    flip_y=0.0,
    random_state=7,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y_clean,
    test_size=0.25,
    stratify=y_clean,
    random_state=11,
)

# Chỉ làm nhiễu nhãn train; test vẫn dùng nhãn sạch.
rng = np.random.default_rng(19)
noise_rate = 0.15
flip_mask = rng.random(len(y_train)) < noise_rate

y_train_noisy = y_train.copy()
y_train_noisy[flip_mask] = 1 - y_train_noisy[flip_mask]

# Thí nghiệm 1: thay số lượng mẫu, giữ số feature ở 100.
sample_sizes = [100, 250, 500, 1000, 2000]
sample_order = rng.permutation(len(X_train))

for sample_size in sample_sizes:
    # Các tập con lồng nhau để so sánh tác động của số lượng mẫu.
    indices = sample_order[:sample_size]

    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=0.1, max_iter=2000),
    )

    model.fit(X_train[indices], y_train_noisy[indices])
    prediction = model.predict(X_test)

    score = accuracy_score(y_test, prediction)
    print("samples =", sample_size, "test accuracy =", round(score, 4))

# Thí nghiệm 2: thay số feature được giữ lại, giữ tập train cố định.
feature_counts = [10, 20, 50, 100]

for feature_count in feature_counts:
    model = make_pipeline(
        SelectKBest(score_func=f_classif, k=feature_count),
        StandardScaler(),
        LogisticRegression(C=0.1, max_iter=2000),
    )

    model.fit(X_train, y_train_noisy)
    prediction = model.predict(X_test)

    score = accuracy_score(y_test, prediction)
    print("features =", feature_count, "test accuracy =", round(score, 4))
~~~

### 11.1. Cách đọc thí nghiệm

- Thí nghiệm thứ nhất thay số mẫu huấn luyện, giữ nguyên không gian 100 feature.
- Thí nghiệm thứ hai thay số feature được chọn, giữ nguyên tập train.
- SelectKBest được đặt bên trong pipeline nên chỉ fit trên dữ liệu train.
- StandardScaler cũng được fit bên trong pipeline.
- Nhãn test sạch trong mô phỏng, giúp đo khả năng dự đoán khái niệm gốc thay vì khả năng khớp với nhãn đã bị lật.
- Nhãn train có 15% mẫu bị lật ngẫu nhiên; tỷ lệ thực tế trong một lần chạy có thể dao động quanh mức này.

### 11.2. Giới hạn của thí nghiệm

- Dữ liệu tổng hợp không phản ánh mọi cấu trúc của dữ liệu thực.
- Nhiễu được tạo theo cơ chế đối xứng và độc lập với feature.
- Test sạch là giả định của thí nghiệm; trong thực tế cần bộ đánh giá được kiểm tra nhãn.
- Chỉ dùng một split để giữ ví dụ ngắn; nghiên cứu thực tế nên dùng nhiều fold hoặc nhiều seed phù hợp.
- Feature selection theo ANOVA không thể phát hiện mọi quan hệ phi tuyến hoặc tương tác.
- Không nên diễn giải một lần chạy thành quy luật phổ quát.

## 12. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Cho rằng cứ thêm bản ghi là tăng thông tin | Bản ghi có thể trùng lặp hoặc tương quan | Xem số nhóm/cá thể độc lập và độ bao phủ |
| Chỉ nhìn tổng số mẫu | Lớp hiếm có thể vẫn thiếu dữ liệu | Báo cáo số mẫu theo lớp và nhóm |
| Cho rằng thêm dữ liệu sẽ sửa nhãn sai | Sai lệch gán nhãn có thể được học chắc hơn | Kiểm tra quy trình nhãn và nguồn dữ liệu |
| Xem mọi disagreement là lỗi annotator | Mẫu có thể thực sự mơ hồ | Định nghĩa tiêu chí và ghi nhận bất định |
| Tăng số feature mà không kiểm chứng | Tăng cơ hội học tương quan ngẫu nhiên | Ablation, feature selection và regularization |
| Xem PCA là cách giữ feature dự báo tốt nhất | PCA tối đa hóa phương sai X, không tối ưu trực tiếp cho Y | Đánh giá bằng validation |
| Chọn feature trên toàn bộ dữ liệu | Leakage từ validation/test | Fit selection trong pipeline trên train |
| Chia ngẫu nhiên các cửa sổ cùng chuỗi | Train và test có thể gần trùng nhau | Split theo thời gian, nhóm hoặc cá thể |
| Dùng accuracy cho dữ liệu mất cân bằng | Có thể che giấu lớp hiếm bị bỏ sót | Xem precision, recall, macro-F1, balanced accuracy |
| Dựa vào một learning curve duy nhất | Có thể bị ảnh hưởng bởi split cụ thể | Lặp lại qua fold hoặc seed phù hợp |
| Coi số tham số là độ phức tạp duy nhất | Regularization và cấu trúc mô hình cũng quan trọng | Xem effective capacity và hiệu năng ngoài mẫu |
| Dùng test để chọn số mẫu hoặc số feature | Test bị biến thành validation | Chọn bằng validation, giữ test cuối cùng |

## 13. Quy trình thực hành đề xuất

1. **Xác định mục tiêu khái quát hóa:** dự báo cho mẫu mới, cá thể mới hay giai đoạn tương lai.
2. **Xác định đơn vị mẫu độc lập:** bản ghi, phiên, cá thể, thiết bị hoặc nhóm.
3. **Đánh giá số lượng mẫu:** xem số mẫu tổng và số mẫu theo lớp/nhóm.
4. **Kiểm tra chất lượng nhãn:** lấy mẫu kiểm tra, đo bất đồng và rà định nghĩa.
5. **Khảo sát số chiều:** phân biệt feature hữu ích, dư thừa, không liên quan và feature bị rò rỉ.
6. **Tạo baseline:** dùng mô hình đơn giản và metric phù hợp.
7. **Vẽ learning curve:** tăng dần số mẫu và quan sát train/validation.
8. **Thử regularization:** điều chỉnh mức phạt để kiểm soát độ phức tạp.
9. **Thử feature selection hoặc giảm chiều:** fit hoàn toàn trong train của mỗi fold.
10. **Thực hiện ablation:** so sánh nhóm feature và nguồn dữ liệu.
11. **Phân tích lỗi theo nhóm:** lớp hiếm, nguồn, thời gian, annotator và vùng đặc trưng.
12. **Thiết kế thu thập bổ sung:** ưu tiên nhóm thiếu thông tin hoặc nhãn chưa đáng tin.
13. **Validation lặp lại:** dùng split phù hợp với mục tiêu triển khai.
14. **Đánh giá test cuối:** chỉ sau khi khóa toàn bộ quy trình.
15. **Theo dõi sau triển khai:** giám sát drift, chất lượng nhãn và phân phối feature.

## 14. Bài tập tự luyện

### Bài 1 — Learning curve

Một mô hình có kết quả:

| Số mẫu train | Train accuracy | Validation accuracy |
| ---: | ---: | ---: |
| 100 | 0,99 | 0,70 |
| 500 | 0,97 | 0,78 |
| 2.000 | 0,93 | 0,84 |
| 8.000 | 0,90 | 0,86 |

1. Khoảng cách train-validation thay đổi thế nào?
2. Dữ liệu tăng có giúp ích không?
3. Có nên tiếp tục thu thập dữ liệu không, và cần kiểm tra thêm điều gì?

### Bài 2 — Nhiễu nhãn

Một bộ dữ liệu phân loại có khoảng 12% nhãn bị lật ngẫu nhiên.

1. Vì sao training accuracy có thể vẫn cao nếu mô hình đủ phức tạp?
2. Vì sao validation có nhãn sạch hữu ích?
3. Nêu hai biện pháp kiểm tra hoặc giảm tác động của nhiễu nhãn.

### Bài 3 — Số chiều đặc trưng

Một bài toán có 300 mẫu và 500 đặc trưng, trong đó chỉ khoảng 15 đặc trưng mang tín hiệu.

1. Rủi ro nào xuất hiện khi huấn luyện mô hình quá linh hoạt?
2. Nêu hai cách giảm độ phức tạp.
3. Vì sao cần fit feature selection chỉ trên train?

### Bài 4 — Số mẫu hiệu quả

Có 50.000 cửa sổ thời gian được tạo bằng cách trượt cửa sổ chồng lấn trên 5 thiết bị.

1. Vì sao 50.000 cửa sổ không đồng nghĩa 50.000 mẫu độc lập?
2. Nếu mục tiêu là dự báo trên thiết bị mới, nên chia dữ liệu như thế nào?
3. Cần báo cáo thêm thông tin nào ngoài tổng số cửa sổ?

### Bài 5 — Chọn bước tiếp theo

Một mô hình có train score cao, validation score thấp. Nhãn được kiểm tra và tương đối đáng tin, nhưng có 1.000 đặc trưng trên 800 mẫu.

1. Giả thuyết nào nên được kiểm tra trước?
2. Nêu hai thí nghiệm có thể dùng để đánh giá tác động số chiều.
3. Khi nào việc thu thập thêm dữ liệu có thể hữu ích hơn giảm feature?

### Đáp án tự đối chiếu

**Bài 1:** Khoảng cách train-validation giảm từ 0,29 xuống 0,04. Validation tăng khi có thêm dữ liệu, cho thấy dữ liệu đang giúp mô hình khái quát tốt hơn. Có thể tiếp tục thu thập nếu chi phí hợp lý, nhưng nên xem learning curve có bắt đầu phẳng không, dữ liệu mới có đại diện không và metric theo nhóm có cải thiện không.

**Bài 2:** Mô hình linh hoạt có thể ghi nhớ cả nhãn sai nên training accuracy có thể cao trên tập đã bị nhiễu hoặc được đo trên nhãn đó. Validation sạch giúp đánh giá gần hơn mục tiêu thật. Có thể lấy mẫu audit nhãn, đo đồng thuận annotator, dùng robust loss hoặc regularization; không tự sửa nhãn chỉ dựa vào dự đoán mô hình.

**Bài 3:** Nguy cơ overfit và chọn tương quan ngẫu nhiên cao. Có thể dùng L1/Ridge, SelectKBest hoặc PCA trong pipeline. Fit selection chỉ trên train để không dùng phân phối hoặc nhãn validation/test trong bước chọn feature.

**Bài 4:** Các cửa sổ chồng lấn có nhiều quan sát chung và đến từ cùng thiết bị nên tương quan cao. Nếu mục tiêu là thiết bị mới, chia theo device ID để toàn bộ dữ liệu của một số thiết bị chỉ xuất hiện ở test. Báo cáo số thiết bị, khoảng thời gian, số cửa sổ mỗi thiết bị và mức chồng lấn.

**Bài 5:** Cần kiểm tra overfit do số chiều cao so với số mẫu, đồng thời kiểm tra split có đại diện không. Có thể so sánh learning curve theo số mẫu và ablation theo số feature, hoặc thử Ridge/Lasso. Thêm dữ liệu hữu ích khi feature hiện tại có tín hiệu nhưng ước lượng chưa ổn định; giảm feature hữu ích khi phần lớn feature dư thừa hoặc không liên quan.

## 15. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Generalization** | Khả năng hoạt động trên dữ liệu mới từ phân phối mục tiêu. |
| **Generalization gap** | Chênh lệch giữa rủi ro ngoài mẫu và training risk. |
| **Learning curve** | Đồ thị hiệu năng theo số lượng mẫu huấn luyện. |
| **Effective sample size** | Lượng thông tin tương đương số mẫu độc lập, có xét tương quan. |
| **Label noise** | Nhãn quan sát khác nhãn mục tiêu đúng hoặc đáng tin. |
| **Symmetric label noise** | Nhãn bị lật với xác suất tương tự giữa các lớp theo giả định đơn giản. |
| **Class-conditional noise** | Xác suất chuyển nhãn phụ thuộc lớp thật. |
| **Instance-dependent noise** | Xác suất gán sai phụ thuộc đặc trưng của mẫu. |
| **Curse of dimensionality** | Không gian tăng nhanh khiến dữ liệu thưa và ước lượng khó hơn. |
| **Irrelevant feature** | Đặc trưng không mang thông tin dự báo hữu ích. |
| **Redundant feature** | Đặc trưng lặp lại hoặc tương quan mạnh với feature khác. |
| **Feature selection** | Chọn một tập con đặc trưng gốc. |
| **Dimensionality reduction** | Biến đổi dữ liệu sang biểu diễn có ít chiều hơn. |
| **Regularization** | Giới hạn độ phức tạp hiệu dụng của mô hình. |
| **Ablation** | So sánh mô hình khi bỏ hoặc thêm một nhóm dữ liệu/đặc trưng. |

**Kết luận:** Số lượng mẫu quyết định lượng bằng chứng mô hình có thể học, nhiễu nhãn quyết định độ tin cậy của mục tiêu huấn luyện, còn số chiều ảnh hưởng đến độ thưa và độ phức tạp của biểu diễn. Tăng dữ liệu thường giúp giảm variance khi mẫu mới đại diện và nhãn đủ tin cậy; làm sạch nhãn xử lý sai lệch mà tăng số lượng không thể sửa; giảm chiều và regularization giúp hạn chế việc học tương quan ngẫu nhiên. Cần phân tích learning curve, chất lượng nhãn, cấu trúc nhóm và hiệu năng ngoài mẫu để chọn đúng bước cải thiện tiếp theo.
