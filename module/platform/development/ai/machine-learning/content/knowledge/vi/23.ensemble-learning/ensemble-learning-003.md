# Random Forest với lấy mẫu dữ liệu và đặc trưng

Một cây quyết định có thể học được các quy tắc phi tuyến và tương tác giữa đặc trưng, nhưng một cây đơn lẻ thường nhạy với thay đổi nhỏ trong dữ liệu huấn luyện. Random Forest giảm sự phụ thuộc vào một cây bằng cách xây dựng nhiều cây trên các mẫu dữ liệu và tập đặc trưng được lấy ngẫu nhiên, sau đó kết hợp dự đoán của chúng.

Hai cơ chế ngẫu nhiên là nền tảng của Random Forest:

- **Lấy mẫu dữ liệu (bootstrap sampling):** mỗi cây được huấn luyện trên một mẫu bootstrap lấy có hoàn lại từ tập train.
- **Lấy mẫu đặc trưng (random feature subsampling):** tại mỗi nút cần chia, cây chỉ xem xét một tập con ngẫu nhiên của các đặc trưng.

Sự đa dạng giữa các cây giúp giảm tương quan giữa lỗi của chúng. Khi tổng hợp dự đoán, rừng cây thường ổn định hơn một cây riêng lẻ và có thể đạt hiệu năng tốt trên dữ liệu dạng bảng.

Bài học thuộc chương **Mô hình tổ hợp** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào cách Random Forest sử dụng lấy mẫu dữ liệu và đặc trưng, cách các cây kết hợp dự đoán, cùng những tham số cần đánh giá.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích bagging và bootstrap sampling trong Random Forest.
2. Phân biệt lấy mẫu quan sát với lấy mẫu đặc trưng.
3. Giải thích vì sao Random Forest lấy ngẫu nhiên đặc trưng tại từng nút chia.
4. Mô tả cách kết hợp dự đoán cho phân loại và hồi quy.
5. Hiểu mối quan hệ giữa số cây, độ sâu, số đặc trưng thử ở mỗi split và độ đa dạng của rừng.
6. Diễn giải out-of-bag (OOB) estimate và giới hạn của nó.
7. Tuning Random Forest bằng cross-validation và pipeline phù hợp.
8. Đánh giá feature importance, tránh diễn giải sai do bias của impurity importance và tương quan đặc trưng.
9. Nhận diện leakage, mất cân bằng lớp, chi phí tính toán và các giới hạn khi triển khai.

## 2. Từ một cây quyết định đến Random Forest

Decision Tree chia không gian đặc trưng thành các vùng bằng những quy tắc dạng:

\[
x_j\le t.
\]

Ở mỗi nút, thuật toán chọn đặc trưng và ngưỡng chia nhằm giảm impurity hoặc tối ưu tiêu chí tương ứng. Cây có thể biểu diễn tương tác và quan hệ phi tuyến mà không cần chuẩn hóa tuyến tính các biến.

### 2.1. Điểm mạnh và điểm yếu của một cây

**Điểm mạnh**

- Dễ hình dung đường đi từ đặc trưng đến dự đoán.
- Có thể mô hình hóa quan hệ phi tuyến và tương tác.
- Ít yêu cầu scaling.
- Hỗ trợ cả phân loại và hồi quy.

**Điểm yếu**

- Cây sâu có thể overfit.
- Thay đổi dữ liệu nhỏ có thể làm cấu trúc cây thay đổi đáng kể.
- Một cây đơn lẻ có thể có variance cao.
- Quy tắc chia tham lam ở từng nút không đảm bảo tìm cấu trúc tối ưu toàn cục.

### 2.2. Ý tưởng của ensemble

Ensemble kết hợp nhiều mô hình thành một mô hình tổng hợp. Nếu các mô hình thành phần mắc lỗi khác nhau, kết hợp có thể cải thiện dự đoán.

Random Forest là một dạng **bagging ensemble** dùng nhiều cây quyết định:

1. Tạo các mẫu bootstrap từ train.
2. Huấn luyện một cây trên mỗi mẫu.
3. Tại mỗi nút, chỉ xét một tập con đặc trưng ngẫu nhiên.
4. Kết hợp kết quả từ các cây.

Random Forest vẫn dùng cây quyết định làm learner cơ sở; ngẫu nhiên hóa dữ liệu và đặc trưng làm các cây khác nhau hơn.

## 3. Bootstrap sampling: lấy mẫu dữ liệu có hoàn lại

Bootstrap sampling tạo một mẫu mới bằng cách rút ngẫu nhiên các quan sát từ tập train **có hoàn lại**. Một quan sát có thể được chọn nhiều lần; một số quan sát có thể không được chọn.

### 3.1. Ví dụ

Giả sử tập train có 6 quan sát:

\[
D=\{A,B,C,D,E,F\}.
\]

Một mẫu bootstrap kích thước 6 có thể là:

\[
D_1=\{A,B,B,D,E,F\}.
\]

Quan sát B xuất hiện hai lần, còn C không xuất hiện. Một cây khác có thể nhận:

\[
D_2=\{A,A,C,D,D,F\}.
\]

Hai cây nhìn thấy các tập dữ liệu có trọng số/tần suất khác nhau, vì vậy có thể học ra các cấu trúc chia khác nhau.

### 3.2. Xác suất một quan sát không được chọn

Giả sử có \(n\) quan sát và lấy bootstrap \(n\) lần có hoàn lại. Xác suất một quan sát cụ thể không được chọn ở một lần rút là:

\[
1-\frac1n.
\]

Sau \(n\) lần rút độc lập:

\[
P(\text{không được chọn})=
\left(1-\frac1n\right)^n.
\]

Khi \(n\) lớn:

\[
\left(1-\frac1n\right)^n
\longrightarrow e^{-1}\approx0{,}368.
\]

Vì vậy, mỗi cây thường không nhìn thấy khoảng 36,8% quan sát train riêng lẻ khi dùng bootstrap kích thước n. Đây là các quan sát **out-of-bag** của cây đó.

### 3.3. Số quan sát duy nhất trong mẫu bootstrap

Với bootstrap kích thước \(n\), số quan sát duy nhất kỳ vọng xấp xỉ:

\[
n\left(1-e^{-1}\right)\approx0{,}632n.
\]

Điều này giải thích vì sao một mẫu bootstrap có n dòng nhưng chỉ khoảng 63,2% số quan sát gốc xuất hiện ít nhất một lần. Một số quan sát xuất hiện lặp lại.

### 3.4. Bootstrap khác random split

| Cách lấy mẫu | Có hoàn lại? | Một quan sát có thể lặp? | Vai trò thường gặp |
| --- | --- | --- | --- |
| Random split | Không áp dụng theo nghĩa bootstrap | Không trong một tập con | Tạo train/validation/test. |
| Subsampling | Không | Không | Tạo các mẫu con không lặp. |
| Bootstrap | Có | Có | Tạo các tập huấn luyện khác nhau cho bagging. |

Bootstrap không phải cách chia train/test. Trong Random Forest, bootstrap được tạo **bên trong tập train**; test độc lập vẫn phải được giữ riêng để đánh giá cuối.

### 3.5. Bootstrap kích thước khác n

Một số triển khai cho phép đặt max_samples để mỗi cây lấy số quan sát nhỏ hơn hoặc bằng n. Khi kích thước mẫu bootstrap là \(m\), xác suất một quan sát không xuất hiện là:

\[
P(\text{OOB})=\left(1-\frac1n\right)^m.
\]

Nếu \(m<n\), tỷ lệ OOB trung bình tăng, còn mỗi cây học từ ít lượt rút hơn. max_samples là siêu tham số có thể ảnh hưởng đến bias, variance và độ đa dạng của cây; cần chọn bằng đánh giá trên train.

## 4. Lấy mẫu đặc trưng (Random Feature Subsampling)

Nếu mọi cây đều được phép xem xét tất cả đặc trưng tại mọi nút, các cây có thể thường xuyên chọn cùng một đặc trưng mạnh và trở nên tương tự nhau. Random Forest giảm hiện tượng này bằng cách lấy một tập con đặc trưng ngẫu nhiên ở mỗi lần tìm split.

### 4.1. Lấy mẫu tại từng nút chia

Giả sử dữ liệu có 8 đặc trưng:

\[
F=\{f_1,f_2,\ldots,f_8\}.
\]

Nếu mỗi nút chỉ xem xét \(m=3\) đặc trưng, một nút có thể nhận:

\[
F_1=\{f_1,f_4,f_7\},
\]

còn nút khác trong cùng cây hoặc cây khác có thể nhận:

\[
F_2=\{f_2,f_3,f_8\}.
\]

Trong tập con được chọn, thuật toán tìm đặc trưng và ngưỡng chia tốt nhất theo tiêu chí của cây. Một đặc trưng mạnh có thể không được xem xét ở một nút cụ thể, tạo cơ hội cho các đặc trưng khác tham gia.

**Lưu ý:** trong Random Forest kiểu scikit-learn, max_features điều khiển số đặc trưng được xem xét khi tìm split ở mỗi nút. Nó không có nghĩa mỗi cây chỉ được dùng một tập đặc trưng cố định từ đầu đến cuối.

### 4.2. Hai dạng ngẫu nhiên hóa phối hợp

| Cơ chế | Ngẫu nhiên hóa | Mục đích |
| --- | --- | --- |
| Bootstrap sampling | Quan sát/dòng dữ liệu | Làm thay đổi mẫu huấn luyện của từng cây. |
| Feature subsampling | Đặc trưng tại mỗi nút | Làm giảm khả năng các cây luôn chọn cùng đặc trưng mạnh. |

Hai cơ chế tạo ra các cây khác nhau theo hai nguồn: dữ liệu quan sát và tập lựa chọn split. Sự khác nhau này giúp giảm tương quan giữa dự đoán của các cây.

### 4.3. max_features lớn và nhỏ

- **max_features lớn:** mỗi nút có nhiều lựa chọn, cây đơn lẻ có thể mạnh hơn nhưng các cây dễ giống nhau hơn.
- **max_features nhỏ:** cây có ít lựa chọn tại mỗi nút, cây có thể đa dạng hơn nhưng từng cây có thể yếu hơn.

Mục tiêu không phải làm từng cây mạnh nhất. Random Forest cần cân bằng chất lượng từng cây và mức tương quan giữa chúng.

Trong scikit-learn, cần kiểm tra giá trị mặc định theo estimator và phiên bản. RandomForestRegressor hiện thường dùng max_features=1.0, nghĩa là mỗi split có thể xem toàn bộ đặc trưng; nếu muốn thử random feature subsampling rõ rệt, hãy đặt một tỷ lệ nhỏ hơn 1 hoặc một quy tắc như sqrt. RandomForestClassifier thường dùng sqrt làm mặc định. Không nên suy luận rằng mọi cấu hình Random Forest đều tự động dùng cùng một tỷ lệ đặc trưng.

### 4.4. Phân biệt Bagging, Random Forest và Extra Trees

| Phương pháp | Lấy mẫu quan sát | Ngẫu nhiên hóa đặc trưng | Ngẫu nhiên hóa ngưỡng chia |
| --- | --- | --- | --- |
| Bagging với cây | Thường bootstrap | Thường xét toàn bộ đặc trưng ở mỗi split | Cây tìm split tốt nhất trong tập ứng viên. |
| Random Forest | Thường bootstrap | Lấy tập con ở mỗi split | Tìm split tốt nhất trong tập con. |
| Extra Trees | Tùy cấu hình, thường không bootstrap theo mặc định của estimator | Lấy tập con đặc trưng | Thử ngưỡng ngẫu nhiên rồi chọn split tốt nhất trong số ứng viên. |

Điểm đặc trưng của Random Forest là random feature subsampling kết hợp với bagging. Extra Trees đưa thêm ngẫu nhiên vào ngưỡng chia; đây là một thuật toán khác, dù cùng thuộc họ ensemble cây.

### 4.5. Ví dụ về đặc trưng mạnh

Giả sử dự đoán khách hàng có rời bỏ dịch vụ hay không. Đặc trưng days_since_last_login rất mạnh; support_tickets và usage_drop cũng có tín hiệu.

Nếu mọi cây luôn xét tất cả biến, days_since_last_login có thể được chọn ở các nút gốc của rất nhiều cây. Khi lấy mẫu đặc trưng, một số nút không có biến đó trong tập ứng viên, buộc cây tìm các quy tắc khác từ support_tickets, usage_drop hoặc đặc trưng khác. Các cây có thể bổ sung thông tin cho nhau khi tổng hợp.

Điều này không có nghĩa phải loại bỏ đặc trưng mạnh. Nó chỉ tạo đa dạng trong cách cây sử dụng dữ liệu.

## 5. Kết hợp dự đoán của các cây

Sau khi huấn luyện nhiều cây, Random Forest kết hợp kết quả của chúng. Cách tổng hợp phụ thuộc bài toán là phân loại hay hồi quy.

### 5.1. Phân loại: bỏ phiếu và xác suất trung bình

Với phân loại, cách hiểu trực quan là **majority voting**: mỗi cây bỏ một phiếu cho lớp dự đoán, lớp có nhiều phiếu nhất được chọn.

\[
\hat y(x)=\operatorname{mode}
\{\hat y_1(x),\hat y_2(x),\ldots,\hat y_B(x)\},
\]

trong đó \(B\) là số cây.

Trong triển khai scikit-learn, xác suất lớp của RandomForestClassifier được tính bằng cách lấy trung bình xác suất lớp do từng cây đưa ra; nhãn cuối được chọn theo lớp có xác suất trung bình lớn nhất. Vì xác suất mỗi cây ở lá được tính từ tỷ lệ lớp tại lá, cách tổng hợp này có thể khác với việc chỉ đếm nhãn cứng của từng cây.

\[
\hat P(Y=c\mid x)=
\frac1B\sum_{b=1}^{B}\hat P_b(Y=c\mid x).
\]

### 5.2. Hồi quy: trung bình dự đoán

Với RandomForestRegressor, dự đoán là trung bình dự đoán của các cây:

\[
\boxed{
\hat y(x)=\frac1B\sum_{b=1}^{B}\hat y_b(x)
}.
\]

Ví dụ 5 cây dự đoán lần lượt 12, 14, 13, 18 và 13:

\[
\hat y=\frac{12+14+13+18+13}{5}=14.
\]

Trung bình giúp giảm dao động do từng cây tạo ra, nhưng cũng có thể làm mượt các giá trị cực đoan.

### 5.3. Vì sao kết hợp có thể giảm variance?

Giả sử mỗi cây có phương sai dự đoán \(\sigma^2\) và tương quan cặp đôi trung bình giữa các cây là \(\rho\). Với trung bình \(B\) cây, phương sai có dạng trực quan:

\[
\operatorname{Var}(\bar f)=
\rho\sigma^2+
\frac{1-\rho}{B}\sigma^2.
\]

Khi \(B\) tăng, thành phần thứ hai giảm. Nhưng nếu \(\rho\) cao, thành phần \(\rho\sigma^2\) vẫn còn. Vì vậy, tăng số cây giúp giảm nhiễu của phép trung bình, còn random feature subsampling và bootstrap góp phần giảm tương quan giữa các cây.

Đây là mô hình giải thích đơn giản với giả định phương sai tương tự và tương quan cặp đôi đồng nhất; rừng thực tế có cấu trúc phức tạp hơn.

### 5.4. Thêm cây có luôn làm mô hình tốt hơn?

Thêm cây thường làm dự đoán ổn định hơn và giảm dao động của kết quả do lấy mẫu ngẫu nhiên. Tuy nhiên:

- Điểm validation không nhất thiết tăng đáng kể sau một số lượng cây nhất định.
- Thời gian huấn luyện, bộ nhớ mô hình và thời gian suy luận tăng.
- Nhiều cây không sửa được leakage, nhãn sai hoặc đặc trưng không phù hợp.
- Số cây lớn không khắc phục bias do cây quá hạn chế hoặc đặc trưng thiếu thông tin.

Nên theo dõi đường learning curve theo số cây và chọn mức đủ ổn định so với chi phí vận hành.

## 6. Out-of-Bag (OOB) estimate

Khi một cây được huấn luyện bằng bootstrap, một số quan sát train không xuất hiện trong mẫu bootstrap của cây đó. Những quan sát này có thể dùng để đánh giá cây mà không cần tạo validation riêng cho từng cây.

### 6.1. Dự đoán OOB

Với một quan sát \(x_i\), chỉ những cây mà \(x_i\) không xuất hiện trong mẫu bootstrap mới được dùng để tạo OOB prediction cho \(x_i\).

- Phân loại: kết hợp xác suất hoặc phiếu từ các cây OOB.
- Hồi quy: lấy trung bình dự đoán từ các cây OOB.

Lặp lại cho các quan sát train, ta có OOB estimate của hiệu năng.

### 6.2. Tỷ lệ OOB trung bình

Khi mỗi cây lấy bootstrap kích thước n từ n quan sát, một quan sát bị bỏ qua với xác suất xấp xỉ:

\[
e^{-1}\approx36{,}8\%.
\]

Vì vậy, khi có đủ cây, mỗi quan sát thường nhận OOB prediction từ một phần đáng kể số cây. Số cây OOB thực tế cho từng quan sát có thể khác nhau.

### 6.3. OOB trong scikit-learn

Với RandomForestClassifier hoặc RandomForestRegressor, có thể bật OOB scoring khi bootstrap được sử dụng. Trong scikit-learn, cần đặt oob_score=True; OOB estimate được cung cấp qua thuộc tính oob_score_ sau fit. Hành vi chi tiết của metric có thể phụ thuộc estimator và phiên bản thư viện.

### 6.4. OOB có thay thế test độc lập không?

OOB hữu ích để theo dõi tổng quát hóa trong quá trình phát triển và có thể tiết kiệm một phần dữ liệu so với holdout. Tuy nhiên, nó không tự động thay thế một test độc lập trong mọi tình huống:

- Nếu dùng OOB để chọn nhiều siêu tham số rồi báo lại cùng OOB score, kết quả có thể lạc quan do tuning.
- OOB không xử lý đúng cấu trúc thời gian/nhóm nếu bootstrap ngẫu nhiên từng dòng phá vỡ cấu trúc đó.
- Với dữ liệu có bản ghi trùng hoặc phụ thuộc mạnh, OOB theo dòng có thể đánh giá quá dễ.
- OOB chỉ có ý nghĩa khi mỗi quan sát nhận đủ số dự đoán OOB; ít cây có thể làm ước lượng nhiễu.

Nếu mục tiêu là dự báo tương lai, người dùng mới hoặc vùng mới, cần thiết kế đánh giá theo đúng mục tiêu. Không dựa vào OOB ngẫu nhiên để thay thế time/group/spatial split.

## 7. Các siêu tham số quan trọng

Random Forest có nhiều siêu tham số. Không cần tuning tất cả cùng lúc; nên bắt đầu từ các tham số ảnh hưởng trực tiếp đến độ phức tạp, mức ngẫu nhiên và chi phí.

| Tham số | Ý nghĩa | Tác động thường gặp |
| --- | --- | --- |
| n_estimators | Số cây trong rừng | Tăng cây thường làm dự đoán ổn định hơn nhưng tốn thời gian/bộ nhớ. |
| max_features | Số hoặc tỷ lệ đặc trưng được thử ở mỗi split | Nhỏ hơn thường tăng đa dạng, có thể làm từng cây yếu hơn. |
| max_depth | Độ sâu tối đa của cây | Giới hạn độ phức tạp và giảm overfit trong một số dữ liệu. |
| min_samples_split | Số mẫu tối thiểu để một nút được phép chia | Tăng giá trị làm cây khó chia sâu. |
| min_samples_leaf | Số mẫu tối thiểu ở một lá | Tăng giá trị làm dự đoán mượt hơn, hạn chế lá quá nhỏ. |
| max_leaf_nodes | Số lá tối đa | Giới hạn số vùng dự đoán. |
| bootstrap | Có lấy mẫu bootstrap cho mỗi cây hay không | Bật để dùng bagging và tạo OOB nếu đủ điều kiện. |
| max_samples | Số mẫu bootstrap mỗi cây | Điều khiển lượng dữ liệu mỗi cây nhìn thấy; chỉ áp dụng khi bootstrap bật. |
| criterion | Tiêu chí đánh giá split | Ảnh hưởng cách cây chọn ngưỡng chia. |
| class_weight | Trọng số lớp trong bài toán phân loại | Điều chỉnh ảnh hưởng của lớp, không tạo thêm dữ liệu. |
| random_state | Seed cho các bước ngẫu nhiên | Hỗ trợ tái lập trong cùng dữ liệu, phiên bản và cấu hình. |

### 7.1. Số cây: n_estimators

Khi tăng số cây:

- Trung bình dự đoán thường ít dao động hơn giữa các lần chạy.
- Chi phí huấn luyện và lưu mô hình tăng gần theo số cây.
- Điểm OOB hoặc CV thường tiến tới vùng ổn định, nhưng không đảm bảo tăng đơn điệu.

Có thể thử 100, 300, 500 hoặc nhiều hơn tùy quy mô dữ liệu và yêu cầu độ trễ. Đây là các mốc minh họa, không phải mặc định tối ưu.

### 7.2. max_features

max_features là một trong các tham số quan trọng nhất để điều chỉnh tương quan giữa cây:

- Giá trị nhỏ tạo nhiều khác biệt giữa các cây nhưng có thể giảm chất lượng từng split.
- Giá trị lớn cho từng cây nhiều lựa chọn hơn nhưng có thể làm các cây tương tự nhau.
- Với dữ liệu có nhiều đặc trưng nhiễu, giá trị nhỏ hơn đôi khi giảm cơ hội một biến nhiễu chi phối split.

API có thể nhận số nguyên, tỷ lệ hoặc các quy tắc như sqrt/log2 tùy estimator và phiên bản. Cần đọc tài liệu phiên bản đang sử dụng và tuning trong CV.

### 7.3. Độ phức tạp cây

Các tham số max_depth, min_samples_split, min_samples_leaf và max_leaf_nodes kiểm soát mức độ chia:

- Cây quá sâu và lá quá nhỏ có thể ghi nhớ nhiễu.
- Cây quá nông có thể không học đủ quan hệ phi tuyến.
- min_samples_leaf lớn thường làm dự đoán bớt biến động ở vùng ít dữ liệu.

Random Forest có thể ít overfit hơn cây đơn lẻ, nhưng không có nghĩa cây sâu không gây vấn đề. Cần kiểm tra hiệu năng train so với validation và sai số theo nhóm.

### 7.4. Bootstrap và max_samples

bootstrap=True tạo mẫu có hoàn lại cho từng cây. Nếu bootstrap=False, mỗi cây dùng toàn bộ tập train (nhưng vẫn có ngẫu nhiên hóa đặc trưng ở các split trong Random Forest). Khi bootstrap=False, OOB estimate không khả dụng theo cơ chế thông thường.

max_samples điều khiển số quan sát được rút cho mỗi cây khi bootstrap=True. Giá trị thấp hơn có thể tăng đa dạng giữa các cây nhưng cũng làm mỗi cây học từ ít dữ liệu hơn.

### 7.5. random_state và reproducibility

Đặt random_state cố định giúp tái lập quy trình ngẫu nhiên trong cùng dữ liệu, phiên bản thư viện và cấu hình. Nếu đổi dữ liệu, thứ tự dòng, phiên bản thư viện hoặc môi trường tính toán, kết quả có thể khác.

Khi đánh giá độ nhạy, có thể chạy nhiều seed trên train/CV và báo phân bố metric. Không chọn seed có điểm tốt nhất rồi coi đó là hiệu năng đại diện.

### 7.6. n_jobs và chi phí tính toán

Các cây có thể được huấn luyện song song. n_jobs điều khiển mức song song của estimator trong scikit-learn:

- n_jobs=-1 thường yêu cầu dùng tất cả lõi CPU khả dụng.
- Mức song song lớn có thể tăng sử dụng RAM.
- Nếu cross-validation cũng song song, đặt song song ở cả GridSearchCV và estimator có thể gây oversubscription.

Chọn một tầng song song phù hợp tài nguyên máy; đo thời gian thực tế thay vì chỉ dựa vào số lõi.

## 8. Python với scikit-learn: Random Forest phân loại

Ví dụ dưới đây giả định X_train và X_test là DataFrame chỉ gồm đặc trưng số; y_train và y_test là nhãn phân loại. Ta đặt imputation trong Pipeline để mỗi fold chỉ học giá trị điền thiếu từ phần train của fold.

~~~python
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline


pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("model", RandomForestClassifier(
        n_estimators=300,
        bootstrap=True,
        random_state=42,
        n_jobs=-1,
    )),
])

param_grid = {
    "model__max_features": ["sqrt", 0.5],
    "model__max_depth": [None, 8, 16],
    "model__min_samples_leaf": [1, 2, 5],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="f1_macro",
    cv=cv,
    refit=True,
    n_jobs=1,
)

search.fit(X_train, y_train)
best_model = search.best_estimator_

test_prediction = best_model.predict(X_test)

print("Best parameters:", search.best_params_)
print("Best mean CV macro-F1:", search.best_score_)
print(classification_report(y_test, test_prediction))
print(confusion_matrix(y_test, test_prediction))
~~~

### 8.1. Đọc kết quả

- n_estimators=300 tạo 300 cây.
- bootstrap=True bật lấy mẫu dữ liệu có hoàn lại.
- max_features được thử theo hai cấu hình.
- max_depth và min_samples_leaf giới hạn độ phức tạp.
- SimpleImputer được fit trong từng fold nhờ Pipeline.
- StratifiedKFold giữ tỷ lệ lớp gần tương tự giữa các fold.
- GridSearchCV chọn cấu hình theo macro F1; test chỉ được dùng sau khi chốt.

Ví dụ dùng n_jobs=-1 cho forest và n_jobs=1 cho GridSearchCV để tránh lồng hai tầng song song. Có thể thay đổi theo tài nguyên hệ thống.

### 8.2. OOB scoring

Nếu muốn theo dõi OOB estimate, có thể tạo một estimator riêng:

~~~python
oob_forest = RandomForestClassifier(
    n_estimators=500,
    bootstrap=True,
    oob_score=True,
    max_features="sqrt",
    random_state=42,
    n_jobs=-1,
)

oob_forest.fit(X_train, y_train)
print("OOB score:", oob_forest.oob_score_)
~~~

Đoạn này giả định X_train đã được xử lý missing theo quy tắc phù hợp và không có bước tiền xử lý cần fit mà bị thực hiện trước toàn bộ dữ liệu. Nếu cần imputation/encoding, nên đặt trong quy trình phù hợp; OOB của forest chỉ đánh giá phần cây và dữ liệu mà estimator xem là OOB, không tự động biến các bước tiền xử lý đã fit trên toàn train thành OOB-safe. Với pipeline phức tạp, CV thường dễ diễn giải hơn.

## 9. Python với scikit-learn: Random Forest hồi quy

RandomForestRegressor dùng cùng hai cơ chế lấy mẫu dữ liệu và đặc trưng. Khác biệt chính là cách chia nút và cách kết hợp dự đoán: mỗi cây trả về một giá trị liên tục, rừng lấy trung bình các giá trị đó.

~~~python
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import Pipeline


regression_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("model", RandomForestRegressor(
        n_estimators=300,
        bootstrap=True,
        random_state=42,
        n_jobs=-1,
    )),
])

regression_grid = {
    "model__max_features": [1.0, 0.7],
    "model__max_depth": [None, 8, 16],
    "model__min_samples_leaf": [1, 2, 5],
}

regression_cv = KFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

regression_search = GridSearchCV(
    regression_pipeline,
    param_grid=regression_grid,
    scoring="neg_root_mean_squared_error",
    cv=regression_cv,
    refit=True,
    n_jobs=1,
)

regression_search.fit(X_train, y_train)
regression_model = regression_search.best_estimator_
prediction = regression_model.predict(X_test)

rmse = mean_squared_error(y_test, prediction) ** 0.5
mae = mean_absolute_error(y_test, prediction)
r2 = r2_score(y_test, prediction)

print("Best parameters:", regression_search.best_params_)
print("CV RMSE:", -regression_search.best_score_)
print("Test RMSE:", rmse)
print("Test MAE:", mae)
print("Test R2:", r2)
~~~

Trong ví dụ hồi quy, KFold chỉ phù hợp nếu các quan sát độc lập và cùng phân phối theo cách chia ngẫu nhiên. Dữ liệu theo thời gian, khách hàng hoặc nhóm cần splitter phản ánh mục tiêu triển khai.

## 10. Đặc trưng phân loại và dữ liệu hỗn hợp

Random Forest làm việc tốt với nhiều đặc trưng số và không yêu cầu chuẩn hóa theo cách KNN hoặc SVM thường cần. Tuy nhiên, dữ liệu phân loại vẫn cần được biểu diễn phù hợp với estimator.

### 10.1. One-hot encoding

Với biến như khu vực gồm Bắc, Trung, Nam, không nên mã hóa tùy tiện thành 1, 2, 3 rồi để cây hiểu đó là thứ tự số học. Có thể dùng OneHotEncoder trong ColumnTransformer:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


numeric_features = ["age", "monthly_usage", "days_inactive"]
categorical_features = ["region", "plan_type"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("num", numeric_pipeline, numeric_features),
    ("cat", categorical_pipeline, categorical_features),
])

mixed_data_model = Pipeline([
    ("preprocess", preprocessor),
    ("forest", RandomForestClassifier(
        n_estimators=300,
        max_features="sqrt",
        random_state=42,
        n_jobs=-1,
    )),
])

mixed_data_model.fit(X_train, y_train)
~~~

Các tên cột trong ví dụ cần khớp DataFrame thực tế. Nếu dữ liệu có category mới ở validation/test, handle_unknown="ignore" giúp encoder không lỗi; cần theo dõi tỷ lệ category chưa thấy vì chúng có thể làm giảm chất lượng dự báo.

### 10.2. Đặc trưng nhiều mức và one-hot

Biến phân loại có hàng nghìn giá trị có thể tạo ma trận one-hot rất rộng. Cần cân nhắc:

- Gộp category hiếm theo quy tắc chỉ học từ train.
- Dùng đặc trưng tổng hợp có ý nghĩa nghiệp vụ.
- Xem xét mô hình hỗ trợ categorical trực tiếp nếu phù hợp hệ sinh thái.
- Kiểm tra thời gian, bộ nhớ và độ ổn định của các split.

Không target encode toàn bộ dữ liệu trước CV. Target encoding phải được thực hiện out-of-fold trong train để tránh nhãn của chính quan sát rò vào feature.

### 10.3. Scaling có cần thiết không?

Cây quyết định chia theo ngưỡng của từng đặc trưng, vì vậy biến đổi tuyến tính đơn điệu như scaling thường không làm thay đổi thứ tự quan sát và không phải yêu cầu bắt buộc của Random Forest.

Tuy nhiên, các phép biến đổi phi tuyến, làm tròn, clipping hoặc mã hóa có thể thay đổi cấu trúc chia. Chỉ thực hiện khi có căn cứ và đưa bước học từ dữ liệu vào Pipeline.

### 10.4. Missing values

Khả năng xử lý missing trực tiếp phụ thuộc estimator và phiên bản thư viện. Để pipeline ổn định và dễ tái lập, có thể dùng imputation trong train fold như ví dụ. Nếu dùng hỗ trợ missing native của phiên bản cụ thể, phải kiểm tra hành vi khi fit/predict và lưu phiên bản.

Không điền missing bằng 0 một cách máy móc nếu 0 là giá trị hợp lệ; có thể thêm missing indicator khi việc thiếu mang thông tin.

## 11. Feature importance và diễn giải Random Forest

Random Forest thường cung cấp feature importance, nhưng cần hiểu cách tính trước khi dùng để giải thích mô hình.

### 11.1. Mean Decrease in Impurity (MDI)

Trong các cây, mỗi lần một đặc trưng được dùng để chia, ta ghi nhận mức giảm impurity có trọng số theo số mẫu đi qua nút. Sau đó cộng qua các nút và trung bình qua cây để tạo importance.

Với phân loại, impurity thường có thể là Gini hoặc entropy. Với hồi quy, tiêu chí có thể dựa trên giảm squared error hoặc tiêu chí được estimator hỗ trợ.

MDI dễ lấy từ thuộc tính feature_importances_ nhưng có các giới hạn:

- Có thể ưu tiên đặc trưng liên tục hoặc đặc trưng có nhiều giá trị phân biệt.
- Đặc trưng tương quan có thể chia sẻ hoặc thay thế importance của nhau.
- Importance là đóng góp vào cấu trúc chia theo tiêu chí, không phải tác động nhân quả.
- Giá trị chuẩn hóa thành tổng 1 không có nghĩa mỗi biến giải thích đúng tỷ lệ phương sai tương ứng.

### 11.2. Permutation importance

Permutation importance đo mức suy giảm điểm số khi xáo trộn một đặc trưng trên tập đánh giá:

\[
I_j=S(X,y)-S(X_{\pi(j)},y),
\]

trong đó \(S\) là metric cao hơn thì tốt hơn, còn \(X_{\pi(j)}\) là dữ liệu với cột j bị hoán vị.

Nếu xáo trộn đặc trưng làm score giảm mạnh, mô hình phụ thuộc vào đặc trưng đó trong đánh giá đã chọn. Có thể tính trên validation hoặc test độc lập sau khi mô hình đã được chốt.

### 11.3. Tính permutation importance

~~~python
from sklearn.inspection import permutation_importance
import pandas as pd


result = permutation_importance(
    best_model,
    X_test,
    y_test,
    scoring="f1_macro",
    n_repeats=20,
    random_state=42,
    n_jobs=-1,
)

importance_table = (
    pd.DataFrame({
        "feature": X_test.columns,
        "importance_mean": result.importances_mean,
        "importance_std": result.importances_std,
    })
    .sort_values("importance_mean", ascending=False)
    .reset_index(drop=True)
)

print(importance_table)
~~~

Đoạn code giả định best_model nhận trực tiếp DataFrame có các cột như X_test. Nếu pipeline có ColumnTransformer và mã hóa category, permutation importance ở mức cột đầu vào vẫn có thể đánh giá ảnh hưởng của từng cột gốc.

### 11.4. Đặc trưng tương quan

Nếu hai đặc trưng mang thông tin gần giống nhau, mô hình có thể thay thế một biến bằng biến kia. Khi hoán vị riêng một biến, biến còn lại vẫn cung cấp thông tin nên permutation importance riêng lẻ có thể thấp dù cả nhóm quan trọng.

Có thể:

- Báo tương quan và nhóm đặc trưng.
- Hoán vị cả nhóm cùng lúc để xem mức suy giảm.
- So sánh mô hình khi bỏ cả nhóm.
- Kết hợp hiểu biết miền với phân tích sai số.

Không diễn giải importance như xác suất biến có ảnh hưởng nhân quả. Nó mô tả mức phụ thuộc của mô hình vào feature trong dữ liệu và metric đánh giá cụ thể.

## 12. Đánh giá Random Forest đúng mục tiêu

Random Forest có thể đạt điểm cao trên một cách chia dữ liệu nhưng hoạt động kém khi triển khai ở môi trường khác. Cách chia tập phải phản ánh loại quan sát mà mô hình sẽ dự đoán trong thực tế.

### 12.1. Train, validation và test

Một quy trình cơ bản:

1. Tách test độc lập trước khi tuning.
2. Dùng cross-validation trên train để chọn siêu tham số.
3. Fit lại pipeline với cấu hình đã chọn trên toàn bộ train.
4. Đánh giá test một lần.
5. Báo metric tổng thể, metric theo nhóm và giới hạn của thiết kế.

Không dùng test để chọn max_features, max_depth, số cây, ngưỡng phân loại hoặc feature importance rồi vẫn báo điểm test như đánh giá độc lập.

### 12.2. Phân loại: chọn metric theo chi phí sai lầm

Random Forest Classifier có thể cung cấp nhãn và xác suất trung bình của các cây. Tùy bài toán, có thể đánh giá:

- Accuracy khi các lớp tương đối cân bằng và chi phí sai tương tự.
- Balanced accuracy hoặc macro F1 khi cần chú ý các lớp.
- Precision/recall theo lớp khi false positive và false negative có chi phí khác nhau.
- ROC AUC hoặc Average Precision khi đánh giá khả năng xếp hạng.
- Calibration nếu xác suất được dùng để ra quyết định.

Không chọn scoring chỉ vì đó là metric quen thuộc. Ví dụ cảnh báo gian lận có thể cần recall cao, nhưng một hệ thống duyệt tự động có thể cần precision cao để tránh chặn nhầm.

### 12.3. Hồi quy: xem sai số và phần đuôi

Với Random Forest Regressor, có thể báo:

- MAE để mô tả sai số tuyệt đối điển hình.
- RMSE để phạt mạnh sai số lớn.
- \(R^2\) để so với baseline trung bình.
- Phân vị sai số hoặc metric theo nhóm khi lỗi lớn tập trung ở một số trường hợp.

Random Forest hồi quy lấy trung bình dự đoán các cây và thường khó ngoại suy xa ngoài miền mục tiêu đã thấy. Nếu mục tiêu test nằm ngoài phạm vi train, dự đoán có thể bị giới hạn gần các giá trị lá trong rừng.

### 12.4. Mất cân bằng lớp

Trong dữ liệu phân loại mất cân bằng:

- Dùng stratified split/CV nếu giả định độc lập phù hợp.
- Xem class_weight nếu cần tăng ảnh hưởng của lớp hiếm.
- Có thể thử resampling trong fold train.
- Theo dõi precision, recall, F1 và confusion matrix theo lớp.
- Chọn threshold trên validation theo chi phí nghiệp vụ.

class_weight điều chỉnh trọng số mẫu trong tiêu chí học cây; nó không tự tạo thêm dữ liệu và không bảo đảm xác suất đầu ra được hiệu chuẩn theo tỷ lệ triển khai.

### 12.5. Dữ liệu theo nhóm hoặc thực thể

Nếu một khách hàng, thiết bị hoặc bệnh nhân có nhiều dòng, random split theo dòng có thể để cùng thực thể xuất hiện ở cả train và test. Mô hình có thể học đặc điểm riêng của thực thể và đạt điểm lạc quan.

Nếu mục tiêu là thực thể mới, chia theo group. Nếu mục tiêu là dự đoán kỳ tiếp theo cho thực thể đã biết, cần split theo thời gian và chỉ dùng lịch sử có trước thời điểm dự đoán.

### 12.6. Dữ liệu theo thời gian

Với dự báo tương lai:

- Train nằm trước validation/test theo thời gian.
- Feature phải được tính từ thông tin có sẵn tại prediction time.
- Không để các cửa sổ thời gian chồng lấn làm lộ mục tiêu tương lai.
- Theo dõi drift và hiệu năng theo từng giai đoạn.

Bootstrap ngẫu nhiên từng dòng trong Random Forest không thay thế thiết kế time split. OOB score cũng không tự động đánh giá khả năng dự báo tương lai.

### 12.7. Dữ liệu không gian

Nếu mục tiêu là dự báo ở vùng địa lý mới, random split từng điểm có thể để các điểm gần nhau ở cả train và test. Cân nhắc spatial block split, holdout theo khu vực hoặc buffer để đo ngoại suy không gian.

## 13. Giới hạn và lưu ý khi sử dụng

### 13.1. Random Forest không ngoại suy tốt trong mọi bài toán

Trong hồi quy, dự đoán rừng là trung bình giá trị ở các lá. Vì vậy, dự đoán thường nằm trong phạm vi giá trị mục tiêu mà các lá đã quan sát (hoặc trong miền tổ hợp của các giá trị lá). Nếu cần ngoại suy xu hướng tuyến tính ra ngoài miền dữ liệu, mô hình tuyến tính hoặc phương pháp khác có thể phù hợp hơn.

### 13.2. Rừng lớn có thể tốn bộ nhớ

Mỗi cây lưu nhiều nút, ngưỡng chia và thông tin lá. Khi số mẫu, số đặc trưng, độ sâu và số cây tăng, mô hình có thể chiếm nhiều RAM và thời gian tải. Cần đo:

- Thời gian huấn luyện.
- Kích thước artifact lưu trữ.
- Độ trễ suy luận theo batch và từng bản ghi.
- RAM khi nạp mô hình và khi chạy song song.

### 13.3. Dữ liệu sparse và số chiều rất lớn

Random Forest có thể xử lý một số dạng dữ liệu sparse, nhưng hàng nghìn hoặc hàng trăm nghìn đặc trưng one-hot/từ vựng có thể làm cây lớn và tốn tài nguyên. Với văn bản bag-of-words, Linear SVM hoặc Naive Bayes thường là baseline đáng thử trước.

### 13.4. Ngoại lệ và mất cân bằng không tự biến mất

Cây ít nhạy với scale và một số ngoại lệ so với mô hình dựa trên khoảng cách, nhưng ngoại lệ vẫn có thể tạo split riêng và làm cây phức tạp. Mất cân bằng lớp cũng không tự được giải quyết chỉ nhờ ensemble.

### 13.5. Feature importance không phải lời giải thích nhân quả

MDI và permutation importance mô tả hành vi mô hình trên dữ liệu đánh giá cụ thể. Chúng không trả lời biến nào gây ra kết quả, cũng không đảm bảo thứ hạng ổn định khi đổi tập dữ liệu hoặc nhóm đặc trưng.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm bootstrap với train/test split | Đánh giá mô hình trên dữ liệu đã tham gia huấn luyện theo cách không đúng. | Bootstrap bên trong train; giữ test độc lập. |
| Nghĩ mỗi cây chỉ dùng một tập đặc trưng cố định | Hiểu sai cơ chế random feature subsampling. | max_features được áp dụng ở từng nút tìm split. |
| Tăng max_features mà cho rằng rừng luôn tốt hơn | Cây có thể tương quan cao hơn. | Tuning max_features cùng các tham số khác. |
| Tăng số cây vô hạn | Tăng thời gian và bộ nhớ với lợi ích giảm dần. | Theo dõi đường OOB/CV và chi phí. |
| Cho rằng OOB thay thế mọi kiểu test | Không đánh giá đúng time/group/spatial generalization. | Thiết kế holdout theo mục tiêu triển khai. |
| Dùng OOB sau khi tiền xử lý đã fit trên toàn train | OOB không còn độc lập với bước tiền xử lý. | Fit preprocessing trong quy trình đánh giá phù hợp; dùng CV khi cần. |
| Dùng impurity importance như thước đo không thiên lệch | Đặc trưng liên tục/nhiều mức có thể được ưu tiên. | Bổ sung permutation importance trên dữ liệu đánh giá. |
| Diễn giải feature importance là nhân quả | Kết luận vượt quá bằng chứng. | Chỉ mô tả mức đóng góp/phụ thuộc của mô hình. |
| Hoán vị riêng từng biến tương quan | Importance từng biến có thể thấp dù nhóm quan trọng. | Kiểm tra theo nhóm hoặc loại cả nhóm. |
| Random split dữ liệu cùng khách hàng/thời gian | Leakage và điểm đánh giá lạc quan. | Group/time split. |
| Dùng accuracy cho lớp hiếm | Che việc bỏ sót lớp thiểu số. | Macro F1, balanced accuracy và metric theo lớp. |
| Mã hóa category bằng số nguyên tùy tiện | Tạo thứ tự giả trong các ngưỡng chia. | One-hot hoặc cách mã hóa có ý nghĩa. |
| Fit encoder/target encoder trước CV | Thông tin validation có thể lọt vào feature. | Đặt encoder trong Pipeline; target encoding out-of-fold. |
| Bỏ qua độ trễ và kích thước mô hình | Mô hình tốt offline nhưng không đáp ứng triển khai. | Đo latency, RAM, artifact và throughput. |

## 15. Checklist trước khi triển khai Random Forest

**Dữ liệu và lấy mẫu**

- [ ] Đơn vị quan sát, khóa thực thể và thời điểm dự báo đã rõ.
- [ ] Biết bootstrap có bật hay không và kích thước mẫu mỗi cây.
- [ ] Hiểu max_features lấy mẫu ở từng nút chia.
- [ ] Dữ liệu phân loại, missing và giá trị ngoài miền được xử lý trong pipeline.
- [ ] Không để thông tin tương lai hoặc nhãn rò vào đặc trưng.

**Mô hình**

- [ ] Có baseline Decision Tree hoặc mô hình đơn giản để so sánh.
- [ ] Số cây đủ ổn định so với chi phí.
- [ ] max_features, max_depth và min_samples_leaf được đánh giá.
- [ ] OOB chỉ được dùng khi bootstrap phù hợp.
- [ ] class_weight/resampling được xem xét nếu lớp mất cân bằng.

**Đánh giá và giải thích**

- [ ] Split phù hợp dữ liệu độc lập, nhóm, thời gian hoặc không gian.
- [ ] Metric phản ánh chi phí sai lầm và được báo theo nhóm/lớp.
- [ ] Test độc lập khỏi tuning.
- [ ] OOB không bị diễn giải như test cho mọi mục tiêu.
- [ ] Feature importance có kiểm tra bias và tương quan.
- [ ] Không diễn giải importance như tác động nhân quả.

**Vận hành**

- [ ] Đã đo thời gian huấn luyện, suy luận, RAM và kích thước mô hình.
- [ ] random_state, phiên bản thư viện và cấu hình được lưu.
- [ ] Có kế hoạch theo dõi drift và retraining.

## 16. Bài tập thực hành

Các số liệu trong bài tập là **giả định để luyện tập**, không phải kết quả từ một hệ thống thực tế.

### Bài A — Bootstrap sampling

Tập train có 5 quan sát A, B, C, D, E. Một mẫu bootstrap kích thước 5 được rút ra là:

\[
\{A,B,B,D,E\}.
\]

1. Quan sát nào không được chọn?
2. Quan sát nào được chọn lặp?
3. Vì sao đây vẫn là mẫu kích thước 5 nhưng chỉ có 4 quan sát duy nhất?

### Bài B — Xác suất OOB

Một Random Forest lấy bootstrap kích thước \(n\) từ tập có \(n\) quan sát.

1. Viết công thức xác suất một quan sát không được chọn.
2. Giá trị xấp xỉ khi n lớn là bao nhiêu?
3. Tỷ lệ quan sát duy nhất kỳ vọng trong mẫu bootstrap xấp xỉ bao nhiêu?

### Bài C — Lấy mẫu đặc trưng

Một bộ dữ liệu có 16 đặc trưng. Ở mỗi nút, thuật toán chỉ xét 4 đặc trưng được lấy ngẫu nhiên.

1. max_features đang điều khiển điều gì?
2. Một cây có thể dùng các tập con đặc trưng khác nhau ở các nút khác nhau không?
3. Nếu tăng số đặc trưng thử ở mỗi split lên 16, điều gì có thể xảy ra với độ tương quan giữa các cây?

### Bài D — Kết hợp dự đoán hồi quy

Năm cây dự đoán một giá trị lần lượt là 12, 14, 13, 18, 13.

1. Tính dự đoán của Random Forest Regressor.
2. Nếu một cây dự đoán 100 do một ngoại lệ ở lá, trung bình có thể bị ảnh hưởng thế nào?
3. Vì sao tăng số cây có thể làm dự đoán ổn định hơn?

### Bài E — OOB và test

Một nhóm bật OOB scoring, dùng OOB score để thử 100 cấu hình rồi báo chính OOB score cao nhất làm hiệu năng cuối.

1. Điểm số có thể lạc quan vì lý do gì?
2. OOB có thay thế được time split nếu mục tiêu là dự báo tháng tới không?
3. Đề xuất cách đánh giá cuối phù hợp.

### Bài F — Chọn siêu tham số

Một mô hình có các cấu hình:

| Cấu hình | max_features | max_depth | min_samples_leaf | CV macro F1 |
| --- | ---: | ---: | ---: | ---: |
| A | 1,0 | Không giới hạn | 1 | 0,88 |
| B | 0,5 | 12 | 3 | 0,87 |
| C | 0,3 | 6 | 8 | 0,81 |

1. Cấu hình nào có CV macro F1 cao nhất?
2. Vì sao B vẫn có thể đáng cân nhắc?
3. Cần làm gì trước khi công bố hiệu năng cuối?

### Bài G — Feature importance

Một mô hình có impurity importance:

| Đặc trưng | MDI importance |
| --- | ---: |
| customer_id | 0,40 |
| monthly_usage | 0,30 |
| days_inactive | 0,20 |
| region | 0,10 |

1. Có nên kết luận customer_id là nguyên nhân chính gây churn không?
2. Vì sao ID có nhiều giá trị có thể được ưu tiên?
3. Nêu hai kiểm tra bổ sung trước khi diễn giải.

### Bài H — Leakage theo thực thể

Mỗi thiết bị có 100 bản ghi cảm biến. Nhóm nghiên cứu chia ngẫu nhiên theo dòng và đạt accuracy 99%, nhưng khi triển khai trên thiết bị mới, accuracy giảm mạnh.

1. Giải thích rủi ro trong cách chia dữ liệu.
2. Đề xuất splitter phù hợp.
3. OOB có tự giải quyết vấn đề này không?

### Bài I — Dữ liệu phân loại

Một biến region gồm Bắc, Trung, Nam được mã hóa lần lượt thành 1, 2, 3 rồi đưa vào Random Forest.

1. Cây có thể tạo ngưỡng chia giữa các mã này như thế nào?
2. Vì sao mã số có thể áp đặt thứ tự không có ý nghĩa?
3. Đề xuất cách biểu diễn khác.

### Bài J — Phân biệt hai cơ chế ngẫu nhiên

Hãy mô tả sự khác nhau giữa bootstrap sampling và random feature subsampling, đồng thời nêu vai trò của mỗi cơ chế trong việc làm đa dạng các cây.

## 17. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. C không được chọn.
2. B được chọn hai lần.
3. Bootstrap rút có hoàn lại nên một lượt có thể chọn trùng quan sát; kích thước mẫu đếm cả số lần xuất hiện, không phải số ID duy nhất.

**Bài B.**

1. \(P(\text{OOB})=(1-1/n)^n\).
2. Khi n lớn, giá trị tiến tới \(e^{-1}\approx0{,}368\), tức khoảng 36,8%.
3. Số quan sát duy nhất kỳ vọng khoảng \(n(1-e^{-1})\approx0{,}632n\), tức 63,2%.

**Bài C.**

1. Số đặc trưng ứng viên được xét khi tìm split tại mỗi nút.
2. Có. Tập con được lấy lại ở các nút, không phải một tập cố định cho toàn cây.
3. Các cây có thể xét những đặc trưng giống nhau và trở nên tương quan hơn; đổi lại mỗi nút có nhiều lựa chọn split hơn.

**Bài D.**

1. \((12+14+13+18+13)/5=14\).
2. Giá trị 100 kéo trung bình lên đáng kể; Random Forest hồi quy dùng trung bình nên vẫn nhạy với dự đoán cây cực đoan.
3. Trung bình nhiều cây làm giảm thành phần variance do ngẫu nhiên giữa các cây, nhất là khi các cây không tương quan hoàn toàn.

**Bài E.**

1. Chọn cấu hình tốt nhất trong 100 lần thử trên cùng OOB estimate làm quá trình tuning thích nghi với OOB; điểm tốt nhất có thể lạc quan.
2. Không. Bootstrap ngẫu nhiên từng dòng không mô phỏng đúng dự báo tương lai.
3. Chốt quy trình bằng train/CV phù hợp, giữ giai đoạn tương lai làm test và chỉ đánh giá sau khi khóa cấu hình.

**Bài F.**

1. A có CV macro F1 cao nhất là 0,88.
2. B chỉ thấp hơn 0,01 nhưng cây bị giới hạn hơn; nếu độ biến thiên CV nhỏ hơn, mô hình gọn hơn hoặc chi phí vận hành thấp hơn, B có thể là lựa chọn hợp lý. Cần có dữ liệu về các yếu tố đó trước khi kết luận.
3. Chốt cấu hình, fit lại trên train và đánh giá test độc lập; báo cả độ bất định và metric theo lớp.

**Bài G.**

1. Không. Importance là mức giảm impurity do mô hình sử dụng feature, không phải tác động nhân quả.
2. ID có nhiều giá trị phân biệt có thể tạo nhiều ngưỡng chia và được MDI ưu tiên.
3. Kiểm tra permutation importance trên validation/test; kiểm tra leakage và ý nghĩa của ID; xem hiệu năng khi bỏ ID hoặc dùng group split.

**Bài H.**

1. Bản ghi của cùng thiết bị xuất hiện ở cả train/test, khiến mô hình học dấu hiệu riêng của thiết bị và đánh giá quá dễ.
2. Dùng GroupKFold hoặc GroupShuffleSplit theo device_id nếu mục tiêu là thiết bị mới.
3. Không. OOB theo dòng vẫn có thể có các bản ghi khác của cùng thiết bị trong bootstrap; nó không thay thế group split.

**Bài I.**

1. Cây có thể chia region <= 1,5 để tách mã 1 khỏi mã 2 và 3.
2. Mã 1, 2, 3 không nhất thiết có quan hệ thứ tự hay khoảng cách. Cách mã hóa tạo ra cấu trúc số học giả.
3. One-hot encoding trong Pipeline hoặc cách mã hóa categorical có ý nghĩa.

**Bài J.**

- Bootstrap sampling lấy mẫu các dòng có hoàn lại cho từng cây, tạo khác biệt về dữ liệu huấn luyện.
- Random feature subsampling lấy một tập con đặc trưng ở mỗi nút, làm khác biệt các lựa chọn split và giảm xu hướng mọi cây đều chọn cùng đặc trưng mạnh.

## 18. Ghi nhớ

- **Random Forest** kết hợp nhiều cây quyết định; mỗi cây được học trên một mẫu bootstrap và chỉ xem xét một tập con đặc trưng ở mỗi nút chia.
- **Bootstrap sampling** lấy mẫu có hoàn lại. Với bootstrap kích thước n từ n quan sát, mỗi cây bỏ qua khoảng 36,8% quan sát và có khoảng 63,2% quan sát duy nhất trong mẫu.
- **Random feature subsampling** áp dụng ở từng nút tìm split, không phải một tập đặc trưng cố định cho cả cây. max_features điều chỉnh mức ngẫu nhiên này.
- Phân loại kết hợp xác suất lớp từ các cây; hồi quy lấy trung bình dự đoán. Nhiều cây có thể giảm variance, nhất là khi các cây ít tương quan.
- **OOB estimate** dùng các cây không nhìn thấy từng quan sát trong bootstrap. OOB hữu ích nhưng không thay thế mọi thiết kế test, đặc biệt với dữ liệu thời gian, nhóm hoặc không gian.
- n_estimators, max_features, max_depth, min_samples_leaf, bootstrap và max_samples điều khiển chất lượng, độ đa dạng và chi phí; cần chọn bằng đánh giá phù hợp.
- MDI importance có thể thiên lệch với đặc trưng nhiều giá trị; permutation importance cung cấp góc nhìn khác nhưng cũng bị ảnh hưởng bởi tương quan.
- Random Forest ít yêu cầu scaling nhưng vẫn cần xử lý missing, categorical, leakage và mất cân bằng theo quy trình.
- Cần đo hiệu năng theo nhóm, độ trễ, bộ nhớ và mục tiêu tổng quát hóa; không suy luận nhân quả từ feature importance.
- Trong module **AI_MACHINE_LEARNING**, Random Forest là một mô hình tổ hợp hữu ích để so sánh với cây đơn, mô hình tuyến tính và các phương pháp khác; lựa chọn cuối cần dựa trên đánh giá ngoài mẫu và giới hạn triển khai.
