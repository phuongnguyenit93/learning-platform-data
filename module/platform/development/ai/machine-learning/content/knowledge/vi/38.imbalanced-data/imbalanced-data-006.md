# SMOTE cùng điều kiện và giới hạn khi tạo mẫu tổng hợp

Trong học máy, dữ liệu mất cân bằng xuất hiện khi một số lớp có nhiều mẫu hơn hẳn các lớp còn lại. Ví dụ, trong phát hiện gian lận, phần lớn giao dịch là bình thường và chỉ một tỷ lệ nhỏ là gian lận. Mô hình có thể thiên về lớp đông, bỏ sót lớp hiếm hoặc học ranh giới quyết định kém ổn định vì có ít ví dụ của lớp cần quan tâm.

**SMOTE (Synthetic Minority Over-sampling Technique)** là kỹ thuật tăng mẫu lớp thiểu số bằng cách tạo điểm tổng hợp thông qua nội suy giữa một mẫu thiểu số và một trong các láng giềng thiểu số gần nó. SMOTE có thể giúp mô hình nhìn thấy nhiều vị trí hơn trong vùng đặc trưng của lớp thiểu số, nhưng không tạo ra quan sát độc lập mới hay bổ sung tri thức mà dữ liệu gốc chưa chứa. Nếu các láng giềng không đại diện, có nhiễu, nằm ở vùng chồng lấn hoặc phép nội suy vi phạm ràng buộc miền, mẫu tổng hợp có thể làm mô hình học sai.

Bài thuộc chương **Dữ liệu mất cân bằng**, tập trung vào điều kiện và giới hạn khi dùng SMOTE để tạo mẫu tổng hợp. Người học sẽ hiểu cơ chế nội suy, điều kiện hình học và dữ liệu, cách chọn `k_neighbors` và `sampling_strategy`, xử lý đặc trưng categorical, nhận diện tình huống SMOTE gây hại, đặt resampling đúng vị trí trong pipeline và đánh giá trên phân phối tự nhiên.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vì sao accuracy có thể gây hiểu lầm trên dữ liệu mất cân bằng.
2. Mô tả cách SMOTE tạo điểm mới từ các láng giềng cùng lớp thiểu số.
3. Nêu các giả định ngầm về khoảng cách, hình học cục bộ và tính liên tục của đặc trưng.
4. Xác định khi nào SMOTE có thể phù hợp và khi nào không nên dùng.
5. Chọn `k_neighbors`, `sampling_strategy` và số lượng mẫu tổng hợp có cơ sở.
6. Phân biệt SMOTE với random oversampling, class weighting và các biến thể phổ biến.
7. Xử lý dữ liệu hỗn hợp categorical/continuous bằng phương pháp phù hợp.
8. Tránh leakage bằng cách resample bên trong từng training fold.
9. Giữ validation/test phản ánh prevalence mục tiêu khi đánh giá.
10. So sánh SMOTE với baseline bằng metric phù hợp và phân tích sai số theo nhóm.

## 2. Bài toán mất cân bằng và mục tiêu của resampling

Giả sử tập dữ liệu có \(N\) mẫu, trong đó lớp thiểu số có \(N_{min}\) mẫu và lớp đa số có \(N_{maj}\) mẫu, với:

\[
N_{min}\ll N_{maj}.
\]

Tỷ lệ lớp thiểu số (minority prevalence) là:

\[
\pi_{min}=\frac{N_{min}}{N}.
\]

Mất cân bằng không tự động có nghĩa mô hình sẽ kém. Vấn đề xuất hiện khi mục tiêu, chi phí sai lầm, đặc trưng và cách học khiến mô hình không nhận diện tốt lớp quan trọng.

### 2.1. Vì sao accuracy có thể đánh lừa?

Nếu 99% giao dịch là bình thường, bộ phân loại luôn dự đoán bình thường đạt accuracy 99% nhưng recall của lớp gian lận bằng 0.

Vì vậy, cần xem precision, recall, F1, PR-AUC, confusion matrix và chi phí nghiệp vụ. Với positive class hiếm, precision-recall thường cung cấp thông tin hữu ích hơn một mình accuracy.

### 2.2. Mục tiêu của oversampling

Oversampling tăng số mẫu lớp thiểu số trong tập huấn luyện để thuật toán có thêm tín hiệu khi fit. Các cách thường gặp:

- **Random oversampling:** lấy lại mẫu thiểu số hiện có, có thể lặp một mẫu nhiều lần;
- **SMOTE:** tạo điểm tổng hợp bằng nội suy giữa các mẫu thiểu số lân cận;
- **ADASYN:** phân bổ nhiều mẫu tổng hợp hơn ở vùng mà thuật toán xem là khó;
- **Borderline-SMOTE:** tập trung vào một số mẫu gần ranh giới lớp.

Các phương pháp có cách tạo dữ liệu khác nhau và có thể tạo ra những rủi ro khác nhau. Không phương pháp nào bảo đảm cải thiện tổng quát hóa.

### 2.3. Resampling thay đổi phân phối huấn luyện

Khi tăng số mẫu thiểu số, tỷ lệ lớp trong tập train sau resampling khác tỷ lệ trong quần thể thực tế. Điều này có thể giúp thuật toán học ranh giới phân loại, nhưng xác suất dự đoán sau huấn luyện có thể không còn calibration với prevalence triển khai.

Do đó, resampling là một lựa chọn trong quá trình fit. Không nên áp dụng nó vào validation/test nếu mục tiêu là ước lượng hiệu quả trên phân phối tự nhiên.

## 3. Cơ chế tạo mẫu của SMOTE

SMOTE chọn một mẫu thuộc lớp thiểu số, tìm các láng giềng gần nhất cũng thuộc lớp thiểu số, sau đó nội suy giữa mẫu gốc và một láng giềng được chọn.

Giả sử \(x_i\) là một mẫu thiểu số và \(x_{nn}\) là một láng giềng thiểu số của nó. Mẫu tổng hợp được tạo theo:

\[
x_{new}=x_i+\lambda(x_{nn}-x_i),
\]

trong đó:

\[
\lambda\sim U(0,1).
\]

Khi \(\lambda=0\), điểm mới trùng với \(x_i\); khi \(\lambda=1\), điểm mới trùng với \(x_{nn}\). Với giá trị nằm giữa 0 và 1, điểm mới nằm trên đoạn thẳng nối hai mẫu.

### 3.1. Ví dụ hai chiều

Giả sử hai mẫu thiểu số có tọa độ:

\[
x_i=(2,4),\qquad x_{nn}=(6,8).
\]

Nếu \(\lambda=0.25\):

\[
x_{new}
=(2,4)+0.25(4,4)
=(3,5).
\]

Điểm tổng hợp nằm giữa hai mẫu gốc. Nó không phải quan sát thật được thu thập từ một đối tượng mới; nó là điểm do thuật toán tạo ra theo giả định nội suy.

### 3.2. Quy trình của thuật toán

Ở mức khái quát, SMOTE thực hiện:

1. Xác định lớp cần tăng mẫu;
2. Với mỗi mẫu lớp đó, tìm \(k\) láng giềng gần nhất trong cùng lớp;
3. Chọn một láng giềng;
4. Sinh một hệ số nội suy ngẫu nhiên;
5. Tạo điểm trên đoạn nối hai mẫu;
6. Lặp đến khi đạt số lượng tổng hợp mong muốn.

SMOTE chuẩn không dùng nhãn của lớp đa số để quyết định điểm mới có nằm trong vùng an toàn hay không. Đây là một lý do điểm tổng hợp có thể xuất hiện trong vùng chồng lấn hoặc vùng thực chất thuộc lớp đa số.

### 3.3. Minh họa trực giác hình học

```mermaid
flowchart LR
    A["Mẫu thiểu số x_i"] --> C["Chọn láng giềng thiểu số x_nn"]
    B["Các láng giềng cùng lớp"] --> C
    C --> D["Lấy lambda trong [0, 1]"]
    D --> E["Nội suy trên đoạn nối hai điểm"]
    E --> F["Mẫu tổng hợp x_new"]
```

Các điểm tổng hợp thường nằm giữa những điểm thiểu số lân cận. Nếu cấu trúc lớp thiểu số có nhiều cụm tách biệt hoặc ranh giới phức tạp, nội suy cục bộ không bảo đảm điểm mới thuộc vùng hợp lệ.

## 4. Các điều kiện và giả định ngầm của SMOTE

SMOTE đơn giản và hữu ích trong một số bài toán, nhưng hiệu quả phụ thuộc vào dữ liệu và metric khoảng cách.

### 4.1. Đặc trưng số có ý nghĩa nội suy

SMOTE chuẩn phù hợp nhất khi các đặc trưng là số và phép nội suy có ý nghĩa trong miền dữ liệu. Ví dụ, nội suy giữa hai giá trị đo nhiệt độ hoặc cường độ tín hiệu có thể hợp lý nếu khoảng giữa chúng là trạng thái có thể xảy ra.

Ngược lại, nội suy trực tiếp trên mã zip, mã sản phẩm, ID khách hàng hoặc biến categorical được mã hóa số thường không có ý nghĩa. Giá trị 0.37 của một mã category không đại diện cho một category thực.

### 4.2. Khoảng cách phản ánh độ giống nhau

SMOTE dựa trên nearest neighbors. Nếu khoảng cách Euclidean không phản ánh đúng độ tương tự, láng giềng được chọn có thể không phải những mẫu tương tự về mặt nghiệp vụ.

Ví dụ, một đặc trưng có thang đo hàng nghìn có thể chi phối khoảng cách so với đặc trưng trong khoảng 0–1. Cần scaling hoặc dùng metric phù hợp, và mọi bước học tham số khoảng cách phải fit trên train fold.

### 4.3. Hình học cục bộ đủ trơn và có ý nghĩa

SMOTE giả định nội suy giữa các láng giềng cùng lớp tạo ra điểm vẫn có khả năng thuộc lớp đó. Điều này hợp lý hơn khi vùng thiểu số liên tục, có mật độ đủ và không có khoảng trống lớn giữa các cụm.

Nếu hai điểm cùng nhãn nhưng thuộc hai cụm rất xa, đoạn nối có thể đi qua vùng không có mẫu thiểu số hoặc qua vùng lớp đa số. Mẫu tổng hợp khi đó không đại diện cho một vùng thực.

### 4.4. Các láng giềng không bị nhiễu nhãn

Một mẫu bị gán nhãn sai có thể trở thành điểm neo tạo ra nhiều mẫu tổng hợp sai. Nếu một cụm thiểu số chứa nhiều outlier hoặc nhãn mơ hồ, SMOTE có thể khuếch đại nhiễu thay vì tăng tín hiệu.

Trước resampling, cần kiểm tra chất lượng nhãn, điểm bất thường và các trường hợp nằm sát ranh giới.

### 4.5. Số mẫu đủ để tìm láng giềng

Với `k_neighbors=k`, mỗi mẫu thiểu số cần có đủ láng giềng trong tập train. Nếu lớp chỉ có một mẫu hoặc ít mẫu hơn yêu cầu, SMOTE không thể thực hiện theo cấu hình đó.

Điều kiện tối thiểu thực tế thường là:

\[
N_{min,train}\geq k+1.
\]

Nếu số mẫu rất ít, giảm k chỉ giúp thuật toán chạy; nó không tạo thêm thông tin độc lập và có thể làm điểm tổng hợp phụ thuộc vào một vài quan sát.


## 5. Chọn láng giềng và tham số SMOTE

SMOTE có ít tham số hơn nhiều mô hình học máy, nhưng các lựa chọn của nó ảnh hưởng trực tiếp đến vùng dữ liệu tổng hợp.

### 5.1. `k_neighbors`

`k_neighbors` xác định số láng giềng thiểu số được xét cho mỗi điểm neo. Giá trị mặc định thường là 5 trong imbalanced-learn.

- **k nhỏ:** láng giềng cục bộ hơn, nhưng điểm tổng hợp phụ thuộc vào ít mẫu; có thể nhạy với nhiễu hoặc outlier;
- **k lớn:** vùng lân cận rộng hơn, nhưng có thể nối các cụm thiểu số khác nhau hoặc vượt qua vùng ranh giới;
- **k quá lớn:** không hợp lệ nếu số mẫu thiểu số trong training fold không đủ.

Không có giá trị k tối ưu phổ quát. Nên thử một số giá trị nhỏ hợp lý bằng cross-validation bên trong training data và xem cả metric lẫn độ ổn định.

### 5.2. `sampling_strategy`

`sampling_strategy` quy định lớp nào được tăng và số lượng mục tiêu sau resampling.

Trong phân loại nhị phân, giá trị float thường biểu diễn tỷ lệ:

\[
\alpha_{os}
=
\frac{N_{minority,after}}
{N_{majority,after}}.
\]

Ví dụ, nếu có 100 mẫu thiểu số và 900 mẫu đa số, đặt tỷ lệ mục tiêu 0.5 sẽ tạo thêm mẫu thiểu số để đạt 450 mẫu, giữ nguyên 900 mẫu đa số. Đây không phải tỷ lệ positive trong quần thể triển khai; đó là tỷ lệ trong tập train sau oversampling.

Có thể dùng dictionary để chỉ định số lượng mục tiêu theo từng lớp. Với bài toán nhiều lớp, cần kiểm tra cú pháp và quy tắc của phiên bản thư viện; float ratio thường chỉ được hỗ trợ cho bài toán nhị phân.

### 5.3. Không nhất thiết cân bằng 1:1

Cân bằng hoàn toàn có thể làm mô hình thay đổi mạnh và tăng false positive. Mục tiêu không phải làm số mẫu các lớp bằng nhau bằng mọi giá.

Nên thử nhiều tỷ lệ hợp lý, chẳng hạn tăng từ 1:9 lên 1:4 hoặc 1:2, rồi đánh giá precision, recall, PR-AUC, calibration và chi phí vận hành trên validation có prevalence tự nhiên.

### 5.4. `random_state` và khả năng tái lập

SMOTE chọn láng giềng và hệ số nội suy ngẫu nhiên. Cố định `random_state` giúp tái lập một lần chạy cụ thể. Tuy nhiên, không nên chọn seed chỉ vì nó tạo ra test score cao nhất.

Nếu kết quả nhạy với seed, hãy đánh giá nhiều seed trong development/CV và báo độ biến động. Seed không khắc phục được thiếu dữ liệu hoặc giả định hình học sai.

### 5.5. Kiểm tra tham số theo từng fold

Trong cross-validation, số mẫu thiểu số ở mỗi training fold ít hơn toàn bộ development set. Cần bảo đảm `k_neighbors` hợp lệ trong fold nhỏ nhất, không chỉ trong dữ liệu trước khi chia.

Nếu một số fold không có đủ lớp hiếm, giảm số fold hoặc thiết kế lại split. Không tạo dữ liệu tổng hợp trước khi chia để “bảo đảm” mỗi fold có đủ mẫu; cách đó gây leakage.

## 6. Scaling và metric khoảng cách

Nearest neighbors phụ thuộc thang đo và biểu diễn đặc trưng. Vì vậy, scaling thường là bước quan trọng khi dùng SMOTE trên dữ liệu số.

### 6.1. Vì sao cần scaling?

Giả sử một mẫu có:

- Thu nhập trong khoảng 0–100.000;
- Tuổi trong khoảng 18–90;
- Tỷ lệ giao dịch bất thường trong khoảng 0–1.

Khoảng cách Euclidean có thể bị thu nhập chi phối vì thang đo lớn hơn. Một láng giềng gần theo thu nhập nhưng rất khác về tỷ lệ bất thường có thể được chọn.

StandardScaler hoặc RobustScaler có thể giúp các chiều có thang đo tương đương hơn, nhưng lựa chọn phải dựa trên phân phối và ý nghĩa dữ liệu.

### 6.2. Scaling phải được fit trong training fold

Không fit scaler trên toàn bộ dữ liệu trước khi chia train/validation/test. Pipeline phải fit scaler trên training fold rồi dùng cùng phép biến đổi cho fold validation. SMOTE chạy sau scaling trong chính fold train.

Khi đánh giá test, scaler đã fit trên development train được dùng để transform test; không resample test.

### 6.3. Chuẩn hóa không làm khoảng cách tự nhiên đúng hơn

Scaling chỉ thay đổi thang đo. Nếu đặc trưng có tương quan mạnh, metric Euclidean có thể vẫn không phản ánh đúng cấu trúc. Có thể cân nhắc metric khác hoặc giảm chiều, nhưng mọi bước học từ dữ liệu đều phải fit bên trong fold.

### 6.4. Dữ liệu sparse và high-dimensional

Với văn bản biểu diễn bằng TF-IDF hoặc one-hot có hàng nghìn chiều thưa, nội suy tuyến tính có thể tạo vector dày và khó diễn giải. SMOTE chuẩn thường không phải lựa chọn mặc định cho văn bản sparse.

Có thể thử class weighting, random oversampling, mô hình tuyến tính phù hợp hoặc phương pháp lấy mẫu dành cho cấu trúc dữ liệu đó. Cần so sánh thực nghiệm trên validation thay vì mặc định SMOTE tốt hơn.

## 7. Dữ liệu categorical và dữ liệu hỗn hợp

SMOTE chuẩn nội suy theo từng chiều số. Nếu áp dụng trực tiếp lên category đã mã hóa ordinal, giá trị tổng hợp có thể không hợp lệ.

### 7.1. Vì sao ordinal encoding có thể gây sai?

Giả sử category phương thức thanh toán được mã hóa:

- 0 = tiền mặt;
- 1 = thẻ;
- 2 = ví điện tử.

Nội suy trực tiếp giữa 0 và 2 có thể tạo 0.6. Giá trị này không phải một phương thức thanh toán có nghĩa. Làm tròn thành 1 cũng không bảo đảm điểm mới hợp lệ vì các đặc trưng khác vẫn được nội suy độc lập.

### 7.2. One-hot encoding cũng cần cẩn trọng

Nếu one-hot vector `[1,0,0]` được nội suy với `[0,0,1]`, có thể sinh `[0.4,0,0.6]`. Vector này không còn là một category hợp lệ theo one-hot semantics.

Vì vậy, không nên dùng SMOTE chuẩn một cách máy móc trên các biến categorical chỉ vì đã chuyển chúng thành số.

### 7.3. SMOTENC cho dữ liệu hỗn hợp

`SMOTENC` được thiết kế cho dữ liệu có cả đặc trưng liên tục và categorical. Người dùng cần khai báo cột categorical; thuật toán xử lý chúng theo cơ chế riêng thay vì nội suy số học như biến liên tục.

Các cột categorical thường được mã hóa theo dạng mà sampler có thể nhận diện, nhưng phải khai báo đúng chỉ số/tên cột và bảo đảm pipeline giữ đúng thứ tự. Scaling các cột liên tục trước khi tìm láng giềng có thể cần thiết.

### 7.4. SMOTEN cho dữ liệu toàn categorical

`SMOTEN` là biến thể được thiết kế cho trường hợp toàn bộ đặc trưng là categorical. Nó sử dụng cách đo khoảng cách dành cho category thay vì nội suy số liên tục.

SMOTENC/SMOTEN không bảo đảm mọi mẫu tổng hợp đều hợp lệ về mặt nghiệp vụ. Cần kiểm tra ràng buộc giữa các trường và phân phối category sau khi resampling.

### 7.5. Ví dụ ràng buộc miền

Một bản ghi khoản vay có thể có:

- Tuổi nguyên dương;
- Số người phụ thuộc nguyên không âm;
- Thu nhập không âm;
- Tỷ lệ nợ trên thu nhập trong miền hợp lệ;
- Loại hợp đồng thuộc danh mục xác định;
- Ngày bắt đầu không sau ngày kết thúc.

Nội suy độc lập từng chiều có thể vi phạm các ràng buộc này. Sau khi tạo mẫu, cần kiểm tra tính hợp lệ theo miền và cân nhắc cách biểu diễn hoặc phương pháp lấy mẫu khác nếu ràng buộc phức tạp.


## 8. Những giới hạn và trường hợp SMOTE có thể gây hại

SMOTE không phải phép biến đổi trung tính. Nó thay đổi hình học và phân phối mẫu trong tập huấn luyện, nên có thể làm tăng lỗi nếu giả định nội suy không phù hợp.

### 8.1. Vùng chồng lấn giữa các lớp

Nếu các mẫu thiểu số nằm gần hoặc xen kẽ với lớp đa số, nội suy giữa hai điểm thiểu số có thể tạo mẫu ở vùng mà lớp đa số chiếm ưu thế. Mô hình có thể học ranh giới kém chính xác hoặc tạo thêm false positive.

Nên kiểm tra nearest neighbors có bao nhiêu láng giềng đa số, xem phân bố score và confusion matrix theo vùng. SMOTE chuẩn chỉ xét láng giềng trong lớp thiểu số khi tạo mẫu; nó không biết đoạn nội suy có đi qua vùng đa số hay không.

### 8.2. Outlier và nhãn nhiễu

Một outlier thiểu số có thể có các láng giềng rất xa hoặc không đại diện. Nếu SMOTE tạo nhiều điểm từ outlier này, nó có thể kéo giãn vùng thiểu số và khuếch đại lỗi nhãn.

Cần audit các mẫu có khoảng cách láng giềng lớn, nhãn bất thường và những điểm mà mô hình nhiều lần dự đoán sai. Không xóa outlier chỉ dựa trên khoảng cách; xác minh đó là lỗi hay trường hợp hiếm hợp lệ.

### 8.3. Nhiều cụm thiểu số tách biệt

Một lớp có thể gồm nhiều phân nhóm khác nhau. Nếu k quá lớn hoặc metric khoảng cách không phù hợp, láng giềng có thể đến từ cụm khác. Đoạn nối giữa hai cụm tạo ra các điểm nằm trong khoảng trống không có dữ liệu thật.

Có thể phân tích cụm và mật độ trước khi chọn SMOTE, giảm k nếu hợp lý hoặc cân nhắc phương pháp tôn trọng cấu trúc cụm. Tuy nhiên, giảm k không tự giải quyết mọi trường hợp hai cụm tách biệt.

### 8.4. Không gian nhiều chiều

Trong không gian nhiều chiều, khái niệm gần nhất có thể kém phân biệt; khoảng cách giữa các điểm có xu hướng trở nên tương tự hơn. Một láng giềng gần nhất theo metric đã chọn chưa chắc thực sự tương tự về ngữ nghĩa.

Với dữ liệu rất nhiều chiều hoặc sparse, SMOTE có thể tạo điểm khó diễn giải. Cân nhắc giảm chiều, feature selection hoặc mô hình có regularization; các bước đó phải được fit bên trong từng fold.

### 8.5. Ràng buộc miền và cấu trúc phụ thuộc

Nội suy độc lập theo từng feature có thể tạo bản ghi vi phạm:

- Quan hệ tổng bằng 1 của tỷ trọng;
- Quan hệ giữa tử số và mẫu số;
- Giá trị nguyên hoặc nhị phân;
- Thứ tự thời gian;
- Ràng buộc logic giữa các cột;
- Cấu trúc chuỗi, ảnh hoặc tín hiệu có tính liên tục riêng.

Nếu dữ liệu có cấu trúc phức tạp, cần một phép sinh mẫu bảo toàn cấu trúc hoặc không dùng SMOTE.

### 8.6. Dữ liệu quá ít

Khi lớp thiểu số chỉ có vài quan sát, điểm tổng hợp chủ yếu là các biến thể nội suy từ những mẫu đó. Chúng không thể đại diện cho biến thiên của quần thể chưa quan sát.

Trong trường hợp này, ưu tiên thu thập thêm dữ liệu, audit nhãn, dùng class weighting hoặc mô hình đơn giản có regularization. Giảm k để SMOTE chạy được không biến vài mẫu thành một tập dữ liệu giàu thông tin.

### 8.7. SMOTE có thể giảm precision

Sau oversampling, mô hình có thể học ranh giới ưu tiên lớp thiểu số hơn, tăng recall nhưng đồng thời tăng false positive. Đây có thể là đánh đổi mong muốn nếu bỏ sót rất đắt, nhưng phải đo bằng metric và chi phí thực tế.

Không đánh giá SMOTE chỉ qua recall hoặc accuracy. Xem precision, PR-AUC, confusion matrix, số cảnh báo và năng lực xử lý ở threshold triển khai.

## 9. Các biến thể và phương pháp liên quan

Một số biến thể thay đổi cách chọn điểm neo hoặc xử lý vùng khó. Chúng vẫn dựa trên giả định dữ liệu và cần được đánh giá bằng cùng một quy trình.

### 9.1. Borderline-SMOTE

Borderline-SMOTE tập trung tạo mẫu quanh các điểm thiểu số gần ranh giới, dựa trên thành phần láng giềng thuộc các lớp khác nhau. Cách này có thể giúp mô hình học vùng ranh giới, nhưng cũng có nguy cơ tăng mẫu tại vùng chồng lấn hoặc nơi nhãn nhiễu.

### 9.2. ADASYN

ADASYN phân bổ nhiều mẫu tổng hợp hơn cho các điểm thiểu số được xem là khó phân loại. Nếu điểm khó là outlier hoặc nhãn sai, thuật toán có thể khuếch đại vấn đề. Cần kiểm tra chất lượng nhãn và so sánh với SMOTE chuẩn.

### 9.3. KMeans-SMOTE

KMeans-SMOTE dùng clustering để phân bổ việc sinh mẫu theo các cụm, nhằm tránh tạo mẫu quá nhiều ở vùng không phù hợp. Kết quả vẫn phụ thuộc số cụm, metric và chất lượng clustering; không bảo đảm các mẫu tổng hợp đều hợp lệ.

### 9.4. SMOTE kết hợp làm sạch

Một số phương pháp kết hợp SMOTE với kỹ thuật loại bỏ mẫu gần ranh giới hoặc nhiễu, chẳng hạn SMOTE-Tomek hoặc SMOTE-ENN. Các bước làm sạch có thể loại bỏ cả mẫu hợp lệ, vì vậy cần kiểm tra số lượng và phân bố mẫu bị loại.

### 9.5. Khi nào chọn phương pháp đơn giản hơn?

Random oversampling lặp lại mẫu gốc, không tạo điểm nằm giữa các quan sát. Nó có thể là baseline hữu ích khi feature space có cấu trúc không phù hợp cho nội suy.

Class weighting thay đổi mức phạt trong hàm loss mà không tạo dữ liệu. Đây thường là baseline cần so sánh trước khi thêm sampler. Không có phương pháp nào luôn tốt nhất; lựa chọn dựa trên validation và mục tiêu triển khai.

## 10. SMOTE và xác suất dự đoán

SMOTE thay đổi tỷ lệ lớp trong tập huấn luyện. Vì vậy, xác suất dự đoán từ mô hình sau resampling không nhất thiết là xác suất đã calibration theo prevalence thực tế.

### 10.1. Prior trong train khác prior triển khai

Giả sử prevalence thật của lớp positive là 1%, nhưng tập train sau SMOTE có tỷ lệ 1:1. Mô hình được fit trên phân phối đã thay đổi. Nếu dùng trực tiếp xác suất đó như rủi ro thực tế, có thể đánh giá quá cao xác suất positive.

### 10.2. Calibration trên dữ liệu có prevalence phù hợp

Nếu xác suất được dùng để ra quyết định hoặc định lượng rủi ro, hãy kiểm tra calibration trên validation độc lập có phân phối gần với quần thể triển khai. Có thể dùng calibration method, nhưng fit calibrator trên validation/calibration data phù hợp và không dùng test labels để điều chỉnh.

### 10.3. Điều chỉnh prior không phải lúc nào cũng đủ

Có công thức hiệu chỉnh posterior dưới giả định label shift, tức phân phối đặc trưng có điều kiện theo lớp giữ nguyên và chỉ prior thay đổi. Nhưng giả định đó có thể không đúng nếu SMOTE làm thay đổi phân phối đặc trưng trong lớp thiểu số hoặc dữ liệu triển khai có concept drift.

Vì vậy, không tự động hiệu chỉnh xác suất bằng một tỷ lệ prevalence rồi coi là đúng. Hãy kiểm tra calibration thực nghiệm trên dữ liệu đại diện.


## 11. Đặt SMOTE đúng vị trí trong pipeline

Quy tắc quan trọng nhất khi dùng SMOTE là chỉ tạo mẫu trên training data của từng lần fit. Không resample toàn bộ dữ liệu rồi mới chia train/test hoặc cross-validation.

### 11.1. Vì sao resample trước khi chia gây leakage?

Nếu chạy SMOTE trên toàn bộ dữ liệu trước khi chia:

- Các điểm tổng hợp có thể được tạo từ láng giềng mà sau đó nằm trong test;
- Mẫu train và test có thể trở nên phụ thuộc vì cùng dùng các điểm gốc;
- Test không còn phản ánh dữ liệu tự nhiên;
- Metric có thể lạc quan do cấu trúc nhân tạo được chia sang cả hai phía.

Đây là leakage ngay cả khi nhãn test không được đưa trực tiếp vào estimator cuối cùng.

### 11.2. Dùng pipeline của imbalanced-learn

`imblearn.pipeline.Pipeline` cho phép đặt sampler giữa preprocessing và estimator. Trong mỗi lần gọi `fit`, sampler chỉ chạy trên dữ liệu train được truyền vào pipeline. Khi `predict` hoặc `predict_proba`, sampler không tạo mẫu mới; pipeline chỉ biến đổi dữ liệu rồi dự đoán.

Một cấu trúc điển hình:

1. Imputer nếu cần;
2. Scaler cho đặc trưng số;
3. SMOTE;
4. Classifier.

Nếu có categorical features, dùng encoder và sampler phù hợp như SMOTENC; không áp dụng SMOTE chuẩn trên mã category.

### 11.3. Cross-validation an toàn

Khi `GridSearchCV` nhận một imbalanced-learn Pipeline, mỗi fold sẽ fit scaler và SMOTE trên training fold của riêng nó. Scoring được tính trên validation fold nguyên bản, không resample.

Điều này giúp validation metric phản ánh phân phối gốc của fold. Cần bảo đảm splitter phù hợp với dữ liệu: stratified cho phân loại độc lập, group-aware cho entity và time-aware cho dự báo tương lai.

### 11.4. Test set phải giữ nguyên

Tách test trước khi fit preprocessing hoặc sampler. Sau khi chọn cấu hình bằng development CV, đánh giá trên test gốc với prevalence tự nhiên. Không dùng SMOTE để tăng mẫu test.

Nếu test được lấy mẫu phân tầng để có đủ positive, phải ghi lại xác suất lấy mẫu và dùng phương pháp ước lượng phù hợp khi báo metric tổng thể.

## 12. Thiết kế thí nghiệm so sánh SMOTE

SMOTE nên được xem là một ứng viên trong số nhiều cách xử lý mất cân bằng. Một thí nghiệm có cơ sở nên so sánh ít nhất với baseline không resampling và một phương án khác phù hợp.

### 12.1. Baseline nên có

Có thể so sánh:

- Mô hình không resampling;
- Mô hình dùng `class_weight="balanced"` hoặc cost-sensitive learning;
- Random oversampling;
- SMOTE với một số tỷ lệ và k hợp lý;
- Một biến thể khác nếu có lý do rõ ràng.

Dùng cùng split, cùng feature, cùng metric và cùng quy trình tuning. Nếu SMOTE được tuning nhiều cấu hình, baseline cũng cần được đánh giá công bằng.

### 12.2. Metric cần theo dõi

Tùy bài toán, nên xem:

- Recall của lớp thiểu số;
- Precision của lớp thiểu số;
- F1 hoặc F-beta nếu có ưu tiên recall/precision rõ;
- PR-AUC hoặc average precision;
- ROC-AUC như metric bổ sung;
- Confusion matrix và số false positive/false negative;
- Calibration nếu dùng xác suất;
- Chi phí nghiệp vụ hoặc workload ở threshold triển khai.

Không chỉ tối ưu recall. Nếu recall tăng nhưng số false positive vượt năng lực xử lý, giải pháp có thể không hữu ích.

### 12.3. Giữ prevalence tự nhiên ở validation/test

Validation dùng để chọn sampler, tỷ lệ và threshold nên phản ánh phân phối triển khai hoặc có trọng số phù hợp. Test cuối cũng nên giữ prevalence mục tiêu.

Nếu resample validation, precision, calibration và metric tổng có thể không đại diện cho vận hành thực tế. Dữ liệu validation/test có thể được phân tầng vì mục đích lấy mẫu, nhưng phải điều chỉnh cách ước lượng và ghi rõ thiết kế.

### 12.4. Độ ổn định qua seed và split

SMOTE có thành phần ngẫu nhiên. Đánh giá trên nhiều seed hoặc repeated CV trong development có thể cho biết kết quả có phụ thuộc mạnh vào cách sinh mẫu hay không.

Không chọn seed tốt nhất theo test. Báo cáo trung bình, độ biến động và kết quả theo fold phù hợp, đồng thời nhớ rằng các fold không độc lập hoàn toàn.

### 12.5. Kiểm tra chất lượng mẫu tổng hợp

Có thể kiểm tra:

- Giá trị nằm ngoài miền hợp lệ;
- Tỷ lệ vi phạm ràng buộc giữa các feature;
- Khoảng cách đến mẫu thật gần nhất;
- Phân phối feature trước/sau resampling;
- Tỷ lệ mẫu nằm trong vùng chồng lấn;
- Các cụm thiểu số bị nối không hợp lý;
- Nhãn và nguồn gốc của điểm neo tạo mẫu.

Kiểm tra phân phối đơn biến là chưa đủ. Một mẫu có từng feature nằm trong miền nhưng tổ hợp feature lại không thể xảy ra trong nghiệp vụ.

### 12.6. Không coi số mẫu tổng hợp là cỡ mẫu thực

Nếu SMOTE tăng 100 mẫu gốc thành 900 điểm trong train, điều đó không tương đương có 900 quan sát độc lập. Các điểm mới phụ thuộc vào các mẫu gốc và quy tắc nội suy.

Không dùng số điểm tổng hợp để tuyên bố đã tăng kích thước mẫu thống kê hoặc giảm bất định như thể đã thu thập thêm đối tượng thật.


## 13. Ví dụ Python: so sánh baseline với SMOTE bằng imbalanced-learn

Ví dụ sau tạo dữ liệu nhị phân mất cân bằng, giữ test set riêng và dùng GridSearchCV trên development train. Search so sánh hai nhóm cấu hình: không resampling (có thể dùng class weight) và SMOTE với một số tỷ lệ/k khác nhau.

```python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
)
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    train_test_split,
)
from sklearn.preprocessing import StandardScaler

from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline

X, y = make_classification(
    n_samples=5000,
    n_features=16,
    n_informative=7,
    n_redundant=3,
    weights=[0.94, 0.06],
    class_sep=0.9,
    random_state=42,
)

# Giữ test lockbox trước mọi bước fit/resampling.
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=17,
)

pipeline = Pipeline([
    ("scaler", StandardScaler()),
    ("sampler", "passthrough"),
    ("classifier", LogisticRegression(max_iter=2000)),
])

parameter_grid = [
    {
        "sampler": ["passthrough"],
        "classifier__C": [0.1, 1.0, 10.0],
        "classifier__class_weight": [None, "balanced"],
    },
    {
        "sampler": [SMOTE(random_state=42)],
        "sampler__sampling_strategy": [0.25, 0.5, 0.75],
        "sampler__k_neighbors": [3, 5],
        "classifier__C": [0.1, 1.0, 10.0],
        "classifier__class_weight": [None],
    },
]

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=23,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=parameter_grid,
    scoring="average_precision",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)

best_model = search.best_estimator_
test_scores = best_model.predict_proba(X_test)[:, 1]
test_predictions = best_model.predict(X_test)

print("Best parameters:", search.best_params_)
print(
    "Best development CV average precision:",
    search.best_score_,
)
print(
    "Final test average precision:",
    average_precision_score(y_test, test_scores),
)
print("Final test confusion matrix:")
print(confusion_matrix(y_test, test_predictions))
print(classification_report(
    y_test,
    test_predictions,
    zero_division=0,
))
```

### 13.1. Đọc quy trình

- Test được tách trước khi fit scaler hoặc tạo mẫu tổng hợp;
- Scaler và sampler nằm trong imbalanced-learn Pipeline;
- Mỗi training fold tự fit scaler và SMOTE;
- Validation fold trong CV giữ phân phối gốc;
- Grid search so sánh class weighting với các cấu hình SMOTE;
- Test chỉ đánh giá cấu hình đã chọn.

`sampling_strategy` dạng float trong ví dụ dùng cho phân loại nhị phân. Với bài toán nhiều lớp, hãy dùng chiến lược được thư viện hỗ trợ như dictionary và kiểm tra số mẫu của từng lớp.

Ví dụ dùng `predict()` với threshold mặc định của estimator. Nếu nghiệp vụ cần threshold khác, chọn threshold trên validation hoặc out-of-fold predictions trong development; không điều chỉnh threshold sau khi xem test.

### 13.2. Lưu ý về phiên bản và khả năng tương thích

Cài đặt imbalanced-learn và scikit-learn có thể có yêu cầu tương thích phiên bản. Khi chạy trong môi trường thực, kiểm tra tài liệu của phiên bản đã cài và ghi lại version trong manifest. Không đổi sampler hoặc cách chia dữ liệu chỉ để làm cho code chạy mà không đánh giá tác động.

## 14. Ví dụ với SMOTENC cho dữ liệu hỗn hợp

Giả sử dữ liệu có hai cột liên tục và hai cột categorical đã được mã hóa thành category code. Cần khai báo chính xác vị trí categorical cho SMOTENC. Ví dụ ngắn dưới đây minh họa cách gọi trên training fold; trong thí nghiệm thật, đặt sampler trong imbalanced-learn Pipeline để nó chỉ fit trên train của từng fold.

```python
from imblearn.over_sampling import SMOTENC

# Thứ tự cột ví dụ:
# 0: age_scaled, 1: income_scaled,
# 2: payment_type_code, 3: region_code
categorical_indices = [2, 3]

smote_nc = SMOTENC(
    categorical_features=categorical_indices,
    sampling_strategy=0.5,
    k_neighbors=3,
    random_state=42,
)

X_train_resampled, y_train_resampled = smote_nc.fit_resample(
    X_train_mixed,
    y_train,
)
```

Đoạn code giả định `X_train_mixed` đã được chuẩn bị với hai cột liên tục được scaling và hai cột category được mã hóa phù hợp. Các category code không được xem như đại lượng liên tục trong bước tạo mẫu. Trong pipeline đầy đủ, imputer, encoder và scaler phải được fit bên trong fold; giữ đúng thứ tự cột để `categorical_indices` không bị lệch.

Nếu tất cả feature đều categorical, cân nhắc SMOTEN. Nếu có ràng buộc phức tạp giữa các trường, cần kiểm tra các bản ghi sau resampling hoặc chọn cách xử lý khác.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Resample trước khi chia train/test | Leakage giữa mẫu gốc và mẫu tổng hợp | Chỉ resample trong training fold |
| Dùng SMOTE chuẩn trên mã category | Sinh giá trị category không hợp lệ | Dùng SMOTENC/SMOTEN hoặc cách khác |
| Không scale đặc trưng có thang đo khác nhau | Nearest neighbors bị chiều lớn chi phối | Fit scaler trong pipeline trước SMOTE |
| Chọn k lớn khi lớp thiểu số có ít mẫu | Không đủ láng giềng hoặc nối các cụm xa | Kiểm tra support từng fold và giảm k hợp lý |
| Cân bằng lớp 1:1 theo mặc định | Có thể tăng false positive và lệch prior mạnh | Tuning sampling ratio theo validation |
| Tin rằng mẫu tổng hợp là quan sát độc lập | Đánh giá quá cao lượng thông tin | Xem SMOTE là biến đổi train, không tăng sample size thật |
| Bỏ qua outlier và nhãn sai | Khuếch đại nhiễu | Audit nhãn và điểm neo trước resampling |
| Nội suy qua vùng chồng lấn | Tạo mẫu ở vùng lớp đa số | Kiểm tra neighborhood và error analysis |
| Dùng SMOTE trên TF-IDF sparse mà không cân nhắc | Vector tổng hợp khó diễn giải, khoảng cách kém | So sánh class weight/random oversampling hoặc phương pháp phù hợp |
| Chọn cấu hình bằng test | Test bị dùng để model selection | Dùng CV/validation trong development |
| Resample validation/test | Metric không phản ánh prevalence mục tiêu | Giữ validation/test tự nhiên hoặc dùng sampling weights |
| Chỉ xem recall | Bỏ qua false positive và workload | Báo precision, PR-AUC, confusion matrix và chi phí |
| Chọn seed có điểm test cao | Adaptive overfitting | Đánh giá seed trong CV, khóa trước test |
| Dùng SMOTE khi có vài mẫu thiểu số | Nội suy lặp lại ít thông tin và không đại diện | Thu thập thêm dữ liệu, dùng regularization/cost-sensitive learning |
| Bỏ qua ràng buộc miền | Sinh bản ghi bất khả thi | Kiểm tra logic và miền giá trị sau resampling |

## 16. Quy trình quyết định có nên dùng SMOTE

Có thể đi theo trình tự:

1. **Xác định mục tiêu:** lớp nào cần cải thiện, chi phí FN/FP và metric chính là gì?
2. **Thiết lập baseline:** đánh giá mô hình không resampling và class weighting.
3. **Kiểm tra dữ liệu:** support theo fold, chất lượng nhãn, outlier, categorical features và ràng buộc miền.
4. **Kiểm tra hình học:** scaling, metric khoảng cách, cụm thiểu số và vùng chồng lấn.
5. **Chọn cấu hình ứng viên:** k, sampling ratio và loại sampler.
6. **Đặt trong pipeline:** scaler/encoder trước sampler, estimator sau sampler; mọi bước fit trong fold.
7. **Tuning trên development:** dùng stratified/group/time CV đúng với dữ liệu.
8. **Đánh giá validation tự nhiên:** so sánh precision, recall, PR-AUC, calibration và chi phí.
9. **Kiểm tra mẫu tổng hợp:** xem phân phối, ràng buộc và các trường hợp bất thường.
10. **Khóa cấu hình:** ghi model, sampler, seed, feature và threshold.
11. **Đánh giá test độc lập:** giữ prevalence mục tiêu và không resample test.
12. **Theo dõi sau triển khai:** kiểm tra drift, prevalence và chất lượng theo nhóm.

### 16.1. Khi nào nên tránh SMOTE?

Cân nhắc không dùng SMOTE chuẩn khi:

- Phần lớn feature là categorical hoặc ID;
- Dữ liệu rất sparse/high-dimensional;
- Lớp thiểu số có quá ít mẫu hoặc nhãn nhiễu;
- Các cụm thiểu số tách biệt và đoạn nội suy không có ý nghĩa;
- Vùng chồng lấn lớp lớn;
- Ràng buộc miền khiến mẫu nội suy thường bất hợp lệ;
- Dữ liệu có cấu trúc chuỗi, thời gian hoặc không gian cần bảo toàn;
- Class weighting hoặc random oversampling đã cho kết quả tốt và ổn định hơn.

### 16.2. Khi nào SMOTE đáng thử?

SMOTE đáng được đưa vào thử nghiệm khi:

- Feature chủ yếu là số và phép nội suy có ý nghĩa;
- Có đủ mẫu thiểu số để tìm láng giềng;
- Vùng thiểu số có cấu trúc cục bộ tương đối liên tục;
- Khoảng cách được thiết kế hợp lý;
- Mẫu tổng hợp có thể kiểm tra tính hợp lệ;
- Có pipeline chống leakage và validation/test đại diện.

Đây là điều kiện để thử nghiệm có cơ sở, không phải bảo đảm SMOTE sẽ thắng baseline.


## 17. Ví dụ tính số mẫu tổng hợp

Giả sử tập train có:

- 120 mẫu lớp thiểu số;
- 880 mẫu lớp đa số;
- Tổng cộng 1.000 mẫu.

Tỷ lệ minority/majority ban đầu:

\[
\frac{120}{880}\approx0.136.
\]

Nếu đặt `sampling_strategy=0.5` cho SMOTE nhị phân, số mẫu thiểu số mục tiêu sau resampling là:

\[
N_{min,after}=0.5\times880=440.
\]

Số mẫu tổng hợp cần tạo:

\[
N_{synthetic}=440-120=320.
\]

Tập train sau resampling có 440 mẫu thiểu số và 880 mẫu đa số. Tổng số mẫu là 1.320, nhưng chỉ có 1.000 mẫu gốc; 320 mẫu mới là điểm tổng hợp phụ thuộc vào dữ liệu gốc.

### 17.1. Điều gì xảy ra nếu một fold có ít mẫu hơn?

Nếu 120 mẫu thiểu số được chia thành 5 folds, mỗi training fold có khoảng 96 mẫu thiểu số khi phân tầng đều. Với `k_neighbors=5`, điều kiện số lượng láng giềng thường được đáp ứng.

Nếu lớp thiểu số chỉ có 4 mẫu trong một training fold, cấu hình `k_neighbors=5` không hợp lệ vì thuật toán cần 6 điểm để tìm 5 láng giềng khác ngoài chính mẫu đang xét. Giảm k có thể giúp thực thi, nhưng cần đánh giá xem dữ liệu có đủ để nội suy đáng tin hay không.

### 17.2. Diễn giải metric sau resampling

Giả sử recall tăng từ 0.55 lên 0.72 nhưng precision giảm từ 0.80 xuống 0.48. Đây chỉ là ví dụ minh họa đánh đổi, không phải kết quả được bảo đảm bởi SMOTE.

Nhóm cần tính số false positive tăng thêm, khả năng xử lý cảnh báo và chi phí bỏ sót giảm được. Nếu xác suất được dùng để xếp hạng rủi ro, cần kiểm tra calibration trên dữ liệu có prevalence phù hợp.

## 18. Bài tập tự luyện

### Bài 1 – Tính số mẫu SMOTE tạo ra

Một tập train có 150 mẫu lớp thiểu số và 850 mẫu lớp đa số. Nhóm đặt `sampling_strategy=0.4` cho SMOTE nhị phân.

1. Tỷ lệ thiểu số/đa số ban đầu là bao nhiêu?
2. Số mẫu thiểu số mục tiêu sau resampling là bao nhiêu?
3. Cần tạo thêm bao nhiêu mẫu tổng hợp?
4. Tổng số mẫu train sau resampling là bao nhiêu?
5. Vì sao số mẫu tổng hợp không được xem là quan sát độc lập?

### Bài 2 – Chọn k_neighbors

Một training fold có 7 mẫu thiểu số. Nhóm thử `k_neighbors` bằng 5, 6 và 7.

1. Giá trị nào hợp lệ theo yêu cầu số láng giềng?
2. Vì sao k=6 đã sát giới hạn?
3. Nếu giảm k xuống 2, điều đó có bảo đảm chất lượng mẫu tổng hợp không?
4. Cần xem thêm điều gì ngoài số lượng mẫu?

### Bài 3 – Dữ liệu categorical

Một bộ dữ liệu có các feature: tuổi, thu nhập, mã khu vực, loại hợp đồng và số người phụ thuộc. Mã khu vực và loại hợp đồng là categorical.

1. Vì sao SMOTE chuẩn có thể tạo giá trị vô nghĩa cho hai biến categorical?
2. Khi nào dùng SMOTENC?
3. Cần khai báo và kiểm tra điều gì trong pipeline?
4. Nếu toàn bộ feature là categorical, có thể cân nhắc phương pháp nào?
5. Nêu một ràng buộc miền có thể bị vi phạm dù dùng SMOTENC.

### Bài 4 – Leakage khi dùng SMOTE

Một nhóm chạy SMOTE trên toàn bộ dữ liệu rồi mới chia 80% train và 20% test. Test F1 tăng rõ rệt so với baseline.

1. Vì sao kết quả có thể lạc quan?
2. Điểm tổng hợp có thể phụ thuộc vào những mẫu nào?
3. Cách sửa pipeline và quy trình cross-validation?
4. Test có cần chạy SMOTE không?
5. Validation/test nên giữ phân phối nào?

### Bài 5 – Có nên dùng SMOTE?

Một bộ dữ liệu phát hiện gian lận có 0.5% positive. Feature gồm nhiều biến one-hot, một số ID và vài biến số liên tục. Nhãn positive có một tỷ lệ chưa chắc chắn vì quy trình xác nhận chậm. SMOTE làm recall tăng nhưng false positive tăng mạnh.

1. Những giả định nào của SMOTE chuẩn đang đáng nghi?
2. Cần làm gì với ID và categorical features?
3. Nên kiểm tra chất lượng nhãn như thế nào?
4. Đề xuất ít nhất hai baseline hoặc phương án thay thế.
5. Thiết kế đánh giá để quyết định có triển khai hay không.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Tỷ lệ ban đầu là \(150/850\approx0.176\). Số mẫu thiểu số mục tiêu là \(0.4\times850=340\). Cần tạo \(340-150=190\) mẫu tổng hợp. Tổng train sau resampling là \(850+340=1.190\). Các điểm tổng hợp được nội suy từ các mẫu gốc nên phụ thuộc vào chúng, không phải 190 quan sát độc lập mới.

**Bài 2.** Với 7 mẫu, số láng giềng tối đa theo điều kiện cơ bản là 6; k=5 và k=6 hợp lệ về số lượng, k=7 không hợp lệ. k=6 dùng gần như toàn bộ các điểm còn lại làm láng giềng nên tính cục bộ yếu. Giảm k xuống 2 không bảo đảm chất lượng vì còn phụ thuộc nhãn, khoảng cách, outlier, cụm và vùng chồng lấn. Cần xem cấu trúc lớp và độ ổn định qua folds.

**Bài 3.** Nội suy số trên mã category tạo giá trị trung gian không có nghĩa. SMOTENC phù hợp với dữ liệu có cả feature liên tục và categorical; cần khai báo đúng cột categorical, giữ đúng thứ tự sau preprocessing và đặt sampler trong pipeline. Với toàn categorical, cân nhắc SMOTEN. Ràng buộc như thu nhập không âm hoặc số người phụ thuộc nguyên không âm vẫn cần được kiểm tra.

**Bài 4.** Resample trước split khiến mẫu tổng hợp có thể được tạo từ láng giềng sau đó xuất hiện trong test; hai tập không còn độc lập và test prevalence bị thay đổi. Đặt scaler và SMOTE trong imbalanced-learn Pipeline để mỗi training fold tự fit sampler. Không chạy SMOTE trên validation/test; giữ phân phối tự nhiên hoặc dùng thiết kế lấy mẫu có trọng số rõ ràng.

**Bài 5.** SMOTE chuẩn đáng nghi vì dữ liệu có nhiều categorical/one-hot/ID, lớp cực hiếm, nhãn chưa chắc chắn và có nguy cơ chồng lấn. Loại ID định danh khỏi khoảng cách hoặc tạo feature có ý nghĩa; dùng SMOTENC nếu dữ liệu hỗn hợp phù hợp, SMOTEN nếu toàn categorical. Audit quy trình xác nhận nhãn và độ trễ label. So sánh baseline không resampling, class weighting, random oversampling và một sampler phù hợp. Dùng split theo thời gian nếu nhãn đến trễ, pipeline chống leakage, validation/test prevalence tự nhiên, PR-AUC/precision/recall, calibration, chi phí false positive và false negative, cùng khoảng bất định. Chỉ triển khai nếu cải thiện ổn định và workload nằm trong giới hạn.

</details>

## 19. Mẫu đặc tả thí nghiệm SMOTE

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Lớp cần cải thiện và chi phí FN/FP |
| Dữ liệu | Snapshot, nguồn, thời gian và đơn vị quan sát |
| Prevalence | Tỷ lệ từng lớp trong train, validation và test |
| Chất lượng nhãn | Quy tắc xác nhận, nhãn thiếu và nhãn chưa trưởng thành |
| Feature | Continuous/categorical/ID, scaling và ràng buộc miền |
| Split | Stratified/group/time, seed và quy tắc loại trừ |
| Baseline | Không resampling, class weight hoặc random oversampling |
| Sampler | SMOTE/SMOTENC/SMOTEN và phiên bản thư viện |
| Tham số | k_neighbors, sampling_strategy, random_state |
| Pipeline | Thứ tự imputer, encoder, scaler, sampler và estimator |
| CV | Splitter, số folds, metric chọn cấu hình và số seed |
| Kiểm tra mẫu | Khoảng cách, outlier, vùng chồng lấn và ràng buộc |
| Metric | Precision, recall, F1, PR-AUC, calibration và chi phí |
| Threshold | Cách chọn trên validation/OOF, không chọn trên test |
| Test | Prevalence mục tiêu, support và khoảng bất định |
| Kết quả | So sánh baseline, độ ổn định và lỗi theo slice |
| Quyết định | Dùng/không dùng SMOTE, giới hạn và điều kiện theo dõi |
| Tái lập | Data version, code, seed, model và sampler version |

**Nguyên tắc cốt lõi:** SMOTE tạo điểm tổng hợp bằng nội suy giữa các mẫu thiểu số lân cận. Phương pháp này có ích khi khoảng cách phản ánh đúng độ giống nhau, feature có ý nghĩa nội suy, vùng thiểu số đủ liên tục và số mẫu đủ để tìm láng giềng. Nó có thể gây hại khi dữ liệu có nhiễu, outlier, cụm tách biệt, vùng chồng lấn, categorical features hoặc ràng buộc miền không được bảo toàn. Luôn đặt sampler trong pipeline để chỉ resample training fold, so sánh với baseline, giữ validation/test theo prevalence mục tiêu và đánh giá cả precision, recall, PR-AUC, calibration lẫn chi phí vận hành. Mẫu tổng hợp làm thay đổi dữ liệu huấn luyện nhưng không thay thế việc thu thập thêm quan sát thật.
