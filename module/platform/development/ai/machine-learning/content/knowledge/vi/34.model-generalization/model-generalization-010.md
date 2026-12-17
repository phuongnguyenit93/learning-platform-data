# Phân biệt nội suy trong phân phối với ngoại suy sang điều kiện mới

Một mô hình có thể dự đoán tốt trên các mẫu mới được lấy từ cùng môi trường đã quan sát, nhưng thất bại khi dữ liệu đến từ một khu vực, thời điểm hoặc điều kiện khác. Hai khả năng này cần được phân biệt khi đánh giá khả năng khái quát hóa.

**Nội suy (interpolation)** là dự đoán ở vùng mà dữ liệu huấn luyện đã cung cấp thông tin bao phủ. **Ngoại suy (extrapolation)** là dự đoán ngoài miền giá trị hoặc cấu trúc đã quan sát, nơi mô hình phải dựa nhiều hơn vào giả định về cách quan hệ tiếp tục. **Khái quát hóa trong phân phối (in-distribution generalization)** thường được đánh giá trên mẫu mới có phân phối gần với train. **Khái quát hóa ngoài phân phối (out-of-distribution generalization, OOD)** đánh giá khả năng hoạt động khi phân phối hoặc điều kiện sinh dữ liệu thay đổi.

Các khái niệm có liên hệ nhưng không đồng nhất. Ngoại suy theo một biến liên tục là một trường hợp có thể gặp của OOD, còn OOD cũng có thể xảy ra khi từng đặc trưng vẫn nằm trong khoảng cũ nhưng quan hệ giữa chúng hoặc quan hệ với nhãn đã thay đổi.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này giải thích miền dữ liệu và support, phân biệt interpolation với extrapolation, trình bày các dạng distribution shift, cách thiết kế phép chia train/test phù hợp, giới hạn của các họ mô hình và quy trình đánh giá khả năng dự đoán dưới điều kiện mới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích nội suy và ngoại suy bằng miền giá trị của đặc trưng.
2. Phân biệt in-distribution generalization với OOD generalization.
3. Nhận diện extrapolation, covariate shift, label shift và concept drift.
4. Giải thích vì sao test ngẫu nhiên có thể đánh giá quá lạc quan khi triển khai ở điều kiện mới.
5. Thiết kế split theo thời gian, nhóm, khu vực hoặc miền để kiểm tra năng lực cần đo.
6. Phân tích ảnh hưởng của giả định mô hình đến dự đoán ngoài vùng train.
7. Dùng domain knowledge, dữ liệu bao phủ, uncertainty và OOD diagnostics đúng cách.
8. Báo cáo riêng hiệu quả trong phân phối và dưới các điều kiện thay đổi.

## 1. Miền dữ liệu và vùng được quan sát

### 1.1. Tập train chỉ bao phủ một phần thế giới

Giả sử mô hình dự đoán giá nhà dựa trên diện tích. Dữ liệu train có diện tích từ 30 đến 180 mét vuông. Khi dự đoán một căn nhà 100 mét vuông, mô hình đang làm việc trong khoảng đã được quan sát. Khi dự đoán căn nhà 400 mét vuông, mô hình phải tiếp tục quan hệ ra ngoài khoảng train.

Trong ví dụ một chiều, gọi miền giá trị train đã quan sát là:

\[
\mathcal{X}_{train}=[30,180].
\]

Giá trị \(x=100\) nằm trong miền quan sát; \(x=400\) nằm ngoài miền đó. Đây là minh họa đơn giản cho nội suy và ngoại suy.

### 1.2. Miền quan sát không chỉ là min và max

Với nhiều đặc trưng, chỉ kiểm tra từng cột nằm trong khoảng train là chưa đủ. Một điểm có thể nằm trong min–max của từng đặc trưng nhưng vẫn là một tổ hợp rất hiếm hoặc chưa từng xuất hiện.

Ví dụ, train có:

- Nhà nhỏ ở trung tâm thành phố.
- Nhà lớn ở ngoại ô.

Một căn nhà rất lớn ở trung tâm có thể có diện tích và khoảng cách đến trung tâm đều nằm trong khoảng min–max của train, nhưng tổ hợp đó chưa được quan sát.

Trong không gian nhiều chiều, miền hỗ trợ của dữ liệu (*data support*) phụ thuộc vào phân phối chung của các đặc trưng, không chỉ khoảng riêng của từng cột. Có thể hình dung miền quan sát là vùng có mật độ dữ liệu đáng kể, thay vì một hình hộp tạo bởi các giá trị cực tiểu và cực đại.

### 1.3. Support và mật độ dữ liệu

Gọi \(P_X(x)\) là phân phối của đặc trưng đầu vào. Những vùng có nhiều dữ liệu train cung cấp bằng chứng thực nghiệm mạnh hơn về quan hệ giữa \(X\) và \(Y\). Những vùng ít hoặc không có dữ liệu buộc mô hình dựa nhiều vào giả định đã học từ nơi khác.

Trong thực tế, không thể xác định chính xác support của một phân phối liên tục từ một mẫu hữu hạn. Các khái niệm như khoảng min–max, convex hull, nearest-neighbor distance, density estimation hoặc OOD score chỉ là phép xấp xỉ với giới hạn riêng.

## 2. Nội suy và ngoại suy

### 2.1. Nội suy (interpolation)

Nội suy là dự đoán tại vị trí nằm trong vùng được dữ liệu quan sát bao phủ. Mô hình có thể sử dụng các quan sát lân cận, cấu trúc quan hệ đã học hoặc mẫu tương tự để ước lượng.

Ví dụ:

- Dự đoán giá nhà 100 mét vuông khi train có nhiều căn nhà quanh diện tích này.
- Dự đoán nhiệt độ trong khoảng mùa và khu vực đã có dữ liệu đại diện.
- Dự đoán thời gian giao hàng cho tuyến có đặc điểm gần với các tuyến trong train.

Nội suy vẫn có thể sai nếu dữ liệu nhiễu, nhãn không nhất quán, mô hình underfit hoặc các biến quan trọng bị thiếu. Nằm trong khoảng train không đồng nghĩa với có đủ mẫu lân cận hoặc có bảo đảm chính xác.

### 2.2. Ngoại suy (extrapolation)

Ngoại suy là dự đoán ở ngoài miền giá trị hoặc cấu trúc đã quan sát. Mô hình phải giả định quy luật đã học tiếp tục đúng ở vùng mới.

Ví dụ:

- Dự đoán giá nhà diện tích 400 mét vuông khi train chỉ có nhà đến 180 mét vuông.
- Dự báo nhu cầu trong đợt nắng nóng vượt xa mọi mức nhiệt độ có trong lịch sử.
- Ước lượng tải hệ thống ở quy mô người dùng lớn hơn nhiều so với dữ liệu vận hành.

Ngoại suy không nhất thiết luôn sai. Một mô hình có giả định cấu trúc đúng, như quan hệ tuyến tính trong một miền hợp lệ, có thể ngoại suy tốt. Tuy nhiên, bằng chứng từ dữ liệu train yếu hơn, nên cần nêu rõ giả định và kiểm tra bằng kiến thức miền hoặc dữ liệu mới.

### 2.3. Ví dụ với hàm tuyến tính

Giả sử dữ liệu được tạo bởi:

\[
y=2x+3+\epsilon.
\]

Nếu train chỉ quan sát \(x\) từ 0 đến 10, một mô hình tuyến tính học đúng hệ số có thể dự đoán hợp lý tại \(x=12\), nếu quan hệ thực sự tiếp tục tuyến tính.

Nhưng nếu quy luật thật đổi tại \(x=10\), chẳng hạn:

\[
y=
\begin{cases}
2x+3,&x\leq10,\\
23+0.2(x-10),&x>10,
\end{cases}
\]

thì việc kéo dài đường thẳng cũ sẽ tạo sai số có hệ thống. Train không cung cấp bằng chứng về điểm gãy; mô hình chỉ có thể suy luận dựa trên giả định của nó.

### 2.4. Nội suy không phải là “mọi điểm nằm giữa min và max”

Một mẫu nằm giữa min và max của từng cột vẫn có thể là ngoại suy theo cấu trúc kết hợp. Ví dụ train có các cặp \((x_1,x_2)\) tập trung quanh đường \(x_2\approx x_1\), nhưng test có \(x_2\approx -x_1\). Mỗi giá trị riêng lẻ có thể nằm trong khoảng train, trong khi quan hệ chung rất khác.

Vì vậy, khi đánh giá nhiều đặc trưng, hãy kiểm tra cả:

- Khoảng giá trị từng đặc trưng.
- Tổ hợp đặc trưng và tương quan giữa chúng.
- Mật độ vùng lân cận.
- Nhóm, thời gian hoặc miền sinh dữ liệu.

## 3. Khái quát hóa trong phân phối và ngoài phân phối

### 3.1. In-distribution generalization

Khái quát hóa trong phân phối đo hiệu quả trên dữ liệu mới được lấy từ phân phối gần với train:

\[
(X_{test},Y_{test})\sim P_{train}(X,Y).
\]

Trong thực tế, test thường chỉ là mẫu độc lập được lấy từ cùng quy trình thu thập, chứ không thể chứng minh hai phân phối hoàn toàn giống nhau. Random holdout hoặc IID cross-validation thường nhắm đến câu hỏi này.

Ví dụ: dữ liệu huấn luyện và test đều là giao dịch từ cùng hệ thống, cùng giai đoạn, cùng chính sách ghi nhận và cùng tập khách hàng mục tiêu; các dòng được tách độc lập đúng cách.

### 3.2. Out-of-distribution generalization

OOD generalization đo hiệu quả khi dữ liệu kiểm tra đến từ phân phối hoặc điều kiện khác:

\[
(X_{test},Y_{test})\sim P_{new}(X,Y),
\qquad P_{new}\neq P_{train}.
\]

Thay đổi có thể đến từ:

- Thời gian: hành vi hoặc quy trình thay đổi theo tháng/năm.
- Địa lý: triển khai ở tỉnh, quốc gia hoặc khu vực mới.
- Thiết bị: cảm biến hoặc camera khác.
- Nhóm người dùng: khách hàng mới có đặc điểm khác.
- Chính sách: giá, khuyến mãi hoặc quy trình vận hành đổi.
- Môi trường: thời tiết, ánh sáng hoặc tải hệ thống khác.

OOD không phải một phân phối duy nhất. Cần mô tả điều kiện mới cụ thể để kết quả có thể diễn giải.

### 3.3. Hai trục cần đánh giá riêng

Một mô hình có thể nội suy tốt trong phân phối hiện tại nhưng ngoại suy kém. Nó cũng có thể dự đoán tốt trong một khoảng feature quen thuộc nhưng thất bại khi quan hệ feature–target thay đổi.

Do đó, nên thiết kế ít nhất hai phép đánh giá nếu cả hai năng lực đều quan trọng:

1. Test IID để ước lượng hiệu quả trên dữ liệu mới từ quy trình hiện tại.
2. Test theo miền hoặc điều kiện giữ riêng để đo độ bền khi triển khai sang bối cảnh khác.

Không gộp hai kết quả thành một số duy nhất nếu điều đó che mất sự khác biệt.

## 4. Các dạng distribution shift

### 4.1. Covariate shift

Covariate shift xảy ra khi phân phối đầu vào thay đổi nhưng quan hệ có điều kiện giữa target và input được giả định giữ nguyên:

\[
P_{train}(X)\neq P_{new}(X),
\qquad
P_{train}(Y\mid X)=P_{new}(Y\mid X).
\]

Ví dụ, hệ thống được triển khai ở khu vực mới có nhiều nhà lớn hơn, nhưng với cùng đặc điểm nhà và vị trí, quan hệ giữa đặc trưng và giá vẫn gần như giữ nguyên.

Nếu giả định này hợp lý, có thể cân nhắc importance weighting, lấy mẫu đại diện hoặc thu thập thêm dữ liệu từ vùng input mới. Tuy nhiên, nếu vùng mới nằm ngoài support train, trọng số có thể rất lớn hoặc không thể ước lượng ổn định.

### 4.2. Label shift

Label shift xảy ra khi phân phối nhãn thay đổi nhưng phân phối input có điều kiện theo nhãn được giả định giữ nguyên:

\[
P_{train}(Y)\neq P_{new}(Y),
\qquad
P_{train}(X\mid Y)=P_{new}(X\mid Y).
\]

Ví dụ, tỷ lệ giao dịch gian lận tăng trong một giai đoạn, trong khi mẫu đặc trưng của giao dịch gian lận và hợp lệ tương đối ổn định. Ngưỡng phân loại hoặc xác suất dự đoán có thể cần hiệu chỉnh theo tỷ lệ lớp mới.

### 4.3. Concept shift hoặc concept drift

Concept shift xảy ra khi quan hệ giữa input và target thay đổi:

\[
P_{train}(Y\mid X)\neq P_{new}(Y\mid X).
\]

Ví dụ, cùng một mức giá khuyến mãi có thể tạo phản ứng khác nhau sau khi hành vi khách hàng hoặc đối thủ thay đổi. Một mô hình học từ dữ liệu cũ có thể không còn phù hợp dù các giá trị feature vẫn nằm trong khoảng cũ.

Trong dữ liệu theo thời gian, sự thay đổi này thường được gọi là concept drift. Drift có thể từ từ, đột ngột hoặc lặp lại theo mùa.

### 4.4. Extrapolation và distribution shift không đồng nhất

| Tình huống | Đặc điểm | Ví dụ |
| --- | --- | --- |
| Nội suy trong phân phối | Mẫu mới nằm trong vùng train có mật độ đại diện | Giá nhà ở khu diện tích phổ biến |
| Ngoại suy theo feature | Một hoặc nhiều feature vượt miền đã quan sát | Diện tích nhà lớn hơn mọi mẫu train |
| Covariate shift | Phân phối X đổi, quan hệ Y theo X được giả định giữ | Khách hàng mới có phân phối tuổi khác |
| Label shift | Tỷ lệ lớp đổi, phân phối X theo Y được giả định giữ | Tỷ lệ gian lận tăng |
| Concept shift | Quan hệ X–Y đổi | Cùng tín hiệu nhưng hành vi mua thay đổi |
| Shift kết hợp | Nhiều thay đổi xảy ra cùng lúc | Triển khai quốc gia mới với chính sách và người dùng khác |

Một trường hợp OOD có thể đồng thời chứa extrapolation và concept shift. Chẩn đoán đúng loại thay đổi giúp chọn cách xử lý phù hợp.

## 5. Vì sao random split có thể che giấu ngoại suy?

### 5.1. Train và test cùng phủ toàn bộ miền

Nếu dữ liệu được thu thập trong nhiều năm rồi chia ngẫu nhiên từng dòng, cả train và test có thể chứa mẫu từ mọi năm. Test khi đó đo khả năng dự đoán một mẫu khác trong cùng hỗn hợp thời gian, không đo khả năng dự đoán năm tương lai chưa xuất hiện trong train.

Ví dụ:

~~~text
Chia ngẫu nhiên:
2019: train / test xen kẽ
2020: train / test xen kẽ
2021: train / test xen kẽ
2022: train / test xen kẽ

Chia theo thời gian:
2019 -------- 2020 -------- 2021 -------- 2022
|                 TRAIN              | VALID | TEST |
~~~

Nếu mục tiêu production là dự đoán tương lai, split theo thời gian gần với câu hỏi thực tế hơn.

### 5.2. Group leakage

Nếu nhiều dòng của cùng khách hàng, bệnh nhân, thiết bị hoặc cửa hàng xuất hiện trong cả train và test, mô hình có thể khai thác dấu hiệu riêng của nhóm đã thấy.

Nếu mục tiêu là triển khai cho nhóm mới, hãy giữ toàn bộ group ID trong một tập duy nhất. Nếu mục tiêu là dự đoán tương lai của nhóm đã biết, hãy giữ lịch sử quá khứ của nhóm trong train và các quan sát tương lai trong test theo đúng mốc thời gian.

### 5.3. Chọn split theo câu hỏi triển khai

| Câu hỏi cần trả lời | Cách chia phù hợp |
| --- | --- |
| Mẫu mới từ cùng quy trình hiện tại | Random holdout hoặc stratified split nếu IID |
| Khách hàng/thiết bị mới | Group holdout |
| Giai đoạn tương lai | Time-based split hoặc rolling-origin |
| Khu vực mới | Leave-one-region-out hoặc domain holdout |
| Thiết bị hoặc bệnh viện mới | Leave-one-device/site-out |
| Feature vượt ngoài khoảng train | Range-based holdout hoặc test ngoại suy được thiết kế trước |

Không có split tốt nhất chung cho mọi bài toán. Split phải mô phỏng loại thay đổi mà hệ thống sẽ gặp.

## 6. Hành vi ngoại suy của các họ mô hình

### 6.1. Linear Regression

Hồi quy tuyến tính giả định quan hệ có dạng:

\[
\hat y=\beta_0+\beta_1x_1+\cdots+\beta_px_p.
\]

Vì hàm dự đoán tiếp tục theo công thức tuyến tính, mô hình có thể ngoại suy ra ngoài miền train. Đây là lợi thế nếu giả định tuyến tính đúng, nhưng cũng là rủi ro nếu quan hệ thật đổi độ dốc, bão hòa hoặc có ngưỡng.

Việc mô hình có thể tạo giá trị ngoài miền train không chứng minh dự đoán đó đáng tin.

### 6.2. Polynomial Regression

Polynomial Regression mở rộng đặc trưng thành các lũy thừa:

\[
\hat y=\beta_0+\beta_1x+\beta_2x^2+\cdots+\beta_dx^d.
\]

Đa thức bậc cao có thể khớp dữ liệu train rất tốt nhưng dao động mạnh ngoài khoảng quan sát. Ngoại suy nhạy với bậc đa thức, chuẩn hóa và vị trí các điểm train.

### 6.3. Decision Tree và Random Forest

Decision tree chia không gian đặc trưng thành các vùng và thường dự đoán một giá trị hằng trong mỗi lá. Khi feature vượt giá trị lớn nhất trong train, mẫu có thể đi vào lá biên và nhận dự đoán gần như hằng số.

Random Forest trung bình nhiều cây nên giảm phương sai trong nhiều tình huống, nhưng không tự tạo ra xu hướng tiếp tục vượt khỏi miền train. Nếu tất cả cây chỉ có lá biên, dự đoán xa có thể vẫn bị chặn ở các giá trị đã học.

### 6.4. Gradient Boosting

Gradient boosting dựa trên cây thường học tốt quan hệ phi tuyến và tương tác trong vùng dữ liệu được bao phủ. Tuy nhiên, cây không có cơ chế ngoại suy tuyến tính tự nhiên; dự đoán ở ngoài miền train thường được tạo bởi các lá biên.

Có thể kết hợp boosting với một thành phần trend hoặc mô hình nền có khả năng ngoại suy, nhưng phải đánh giá toàn bộ tổ hợp trên các giai đoạn ngoài train.

### 6.5. k-Nearest Neighbors và kernel methods

k-NN dựa trên các điểm train gần nhất. Khi mẫu mới nằm xa toàn bộ dữ liệu train, hàng xóm gần nhất vẫn có thể rất xa. Mô hình có thể trả về trung bình nhãn của các điểm không thực sự tương tự.

Kernel methods cũng phụ thuộc vào khoảng cách và kernel giữa mẫu mới với dữ liệu train. Ngoài miền hỗ trợ, dự đoán thường phụ thuộc mạnh vào lựa chọn kernel, bandwidth và giả định trơn.

### 6.6. Neural Networks

Neural network có thể học hàm phi tuyến linh hoạt trong miền dữ liệu được huấn luyện. Nhưng khả năng khớp phức tạp không tự bảo đảm ngoại suy tốt. Ngoài miền train, đầu ra phụ thuộc vào kiến trúc, activation, regularization, feature representation và dữ liệu.

Không nên kết luận một họ mô hình luôn nội suy hoặc ngoại suy tốt hơn chỉ từ tên thuật toán. Cần xem dạng hàm, biểu diễn đặc trưng, miền train và cách kiểm tra ngoài miền.

## 7. Dữ liệu và đặc trưng cho điều kiện mới

### 7.1. Mở rộng coverage có chủ đích

Nếu biết hệ thống sẽ gặp điều kiện mới, hãy thu thập dữ liệu ở những vùng đó trước khi triển khai khi có thể:

- Bao phủ dải giá trị rộng hơn.
- Thu thập nhiều nhóm người dùng hoặc khu vực.
- Ghi nhận cả tình huống bình thường và hiếm nhưng quan trọng.
- Bao phủ các tổ hợp feature có ý nghĩa, không chỉ từng cột riêng.
- Ghi lại điều kiện thu thập và phiên bản thiết bị/chính sách.

Thêm nhiều dữ liệu từ vùng cũ không nhất thiết giúp ngoại suy sang vùng hoàn toàn mới.

### 7.2. Domain knowledge và biến đổi đặc trưng

Kiến thức miền có thể cung cấp cấu trúc hợp lý hơn:

- Dùng tỷ lệ, mật độ hoặc đại lượng vật lý thay vì chỉ giá trị thô.
- Áp dụng log transform khi quan hệ có tính nhân hoặc phân phối lệch, nếu miền giá trị cho phép.
- Mã hóa chu kỳ bằng sin/cos cho giờ, ngày hoặc tháng.
- Đưa giới hạn vật lý vào feature hoặc mô hình.
- Dùng biến tương đối so với baseline khi mức tuyệt đối thay đổi theo quy mô.

Feature engineering không tự giải quyết distribution shift. Một đặc trưng tốt phải có ý nghĩa ổn định trong cả miền train và miền triển khai.

### 7.3. Data augmentation và domain randomization

Augmentation tạo các biến thể dữ liệu từ mẫu đã có, ví dụ thay đổi độ sáng ảnh, thêm nhiễu cảm biến hoặc crop. Domain randomization mô phỏng nhiều điều kiện môi trường để policy hoặc mô hình học được hành vi bền hơn.

Hai phương pháp này hữu ích khi các biến đổi mô phỏng phản ánh những thay đổi có thể xảy ra thật. Nếu augmentation tạo ra dữ liệu không hợp lý hoặc bỏ qua cơ chế quan trọng, mô hình có thể học robustness giả.

### 7.4. Invariant features và cơ chế ổn định

Một số đặc trưng phản ánh cơ chế ổn định hơn các proxy bề mặt. Ví dụ, trong bài toán vận chuyển, thời gian dự kiến có thể phụ thuộc vào khoảng cách, loại đường và mật độ giao thông; chỉ dùng ID tuyến có thể khiến mô hình ghi nhớ tuyến đã thấy.

Có thể tìm đặc trưng có ý nghĩa qua nhiều miền, nhưng cần kiểm tra trên các miền giữ riêng. Không thể chứng minh một đặc trưng bất biến chỉ vì nó có tương quan cao trên train.

## 8. Uncertainty và phát hiện OOD

### 8.1. Dự đoán ngoài miền cần đi kèm cảnh báo

Khi mẫu mới khác đáng kể dữ liệu train, hệ thống nên có cách nhận biết mức độ thiếu bằng chứng. Một số phương pháp:

- Khoảng cách đến các điểm train gần nhất.
- Density estimation hoặc likelihood score.
- Mahalanobis distance trong không gian đặc trưng phù hợp.
- Ensemble disagreement.
- Predictive uncertainty của mô hình Bayesian hoặc approximation.
- Bộ phân loại in-distribution/OOD được huấn luyện với dữ liệu đại diện.

Không phương pháp nào phát hiện được mọi dạng OOD. Một mẫu có thể có từng feature nằm trong khoảng train nhưng vẫn có quan hệ joint bất thường; một mẫu khác có thể nằm ngoài min–max nhưng vẫn tuân theo quy luật vật lý đã biết.

### 8.2. Uncertainty không đồng nghĩa với OOD detection

Mô hình có thể tự tin sai khi gặp dữ liệu ngoài phân phối. Ngược lại, một dự đoán có uncertainty cao chưa chắc là OOD; có thể đó chỉ là vùng dữ liệu khó hoặc nhãn vốn nhiễu.

Hãy đánh giá riêng:

- Chất lượng dự đoán.
- Calibration của xác suất hoặc khoảng dự báo.
- Khả năng phân biệt mẫu OOD và in-distribution.
- Tỷ lệ từ chối nhầm và bỏ sót OOD.

### 8.3. Abstention và fallback

Khi phát hiện mẫu nằm ngoài vùng tin cậy, hệ thống có thể:

- Yêu cầu con người xem xét.
- Chuyển sang mô hình hoặc quy tắc an toàn hơn.
- Thu thập thêm dữ liệu trước khi đưa ra quyết định.
- Trả về khoảng bất định rộng hoặc trạng thái chưa đủ thông tin.
- Giới hạn hành động trong phạm vi đã xác thực.

Ngưỡng từ chối phải được chọn dựa trên chi phí của dự đoán sai và chi phí chuyển giao cho người xử lý.

## 9. Ví dụ Python: kiểm tra split nội suy và ngoại suy

Ví dụ tạo dữ liệu theo một quan hệ tuyến tính có nhiễu. Ta so sánh một phép chia ngẫu nhiên trong toàn bộ miền với phép chia giữ riêng phần miền feature lớn hơn. Đây là minh họa cách thiết kế thí nghiệm; dữ liệu giả lập không đại diện cho mọi bài toán thực tế.

### 9.1. Tạo dữ liệu

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
x = np.linspace(0, 10, 500)
y = 3.0 + 2.0 * x + rng.normal(0, 1.0, size=len(x))

data = pd.DataFrame({"x": x, "y": y})
~~~

### 9.2. Random split đo chủ yếu nội suy

~~~python
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

X = data[["x"]]
target = data["y"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    target,
    test_size=0.2,
    random_state=7,
)

random_model = LinearRegression()
random_model.fit(X_train, y_train)
random_pred = random_model.predict(X_test)

random_mae = mean_absolute_error(y_test, random_pred)
print("Random-split MAE:", random_mae)
~~~

Train và test đều chứa các giá trị x rải khắp khoảng 0 đến 10. Phép chia này chủ yếu đo nội suy trong miền đã được train bao phủ.

### 9.3. Holdout phần miền lớn để kiểm tra ngoại suy

~~~python
train_mask = data["x"] <= 8
test_mask = data["x"] > 8

X_train_range = data.loc[train_mask, ["x"]]
y_train_range = data.loc[train_mask, "y"]
X_test_range = data.loc[test_mask, ["x"]]
y_test_range = data.loc[test_mask, "y"]

extrapolation_model = LinearRegression()
extrapolation_model.fit(X_train_range, y_train_range)
extrapolation_pred = extrapolation_model.predict(X_test_range)

extrapolation_mae = mean_absolute_error(
    y_test_range,
    extrapolation_pred,
)
print("Extrapolation MAE:", extrapolation_mae)
~~~

Trong dữ liệu tổng hợp này, quan hệ thật vẫn tuyến tính ở toàn bộ khoảng nên Linear Regression có cơ hội ngoại suy tốt. Nếu quan hệ thật đổi ngoài \(x=8\), sai số có thể tăng mạnh. Để kiểm tra giả định đó, có thể tạo một kịch bản thứ hai với slope hoặc noise thay đổi ở vùng test.

### 9.4. So sánh với mô hình cây

~~~python
from sklearn.ensemble import HistGradientBoostingRegressor

tree_model = HistGradientBoostingRegressor(
    max_iter=200,
    max_leaf_nodes=15,
    random_state=7,
)
tree_model.fit(X_train_range, y_train_range)
tree_pred = tree_model.predict(X_test_range)

tree_mae = mean_absolute_error(y_test_range, tree_pred)
print("Tree-model extrapolation MAE:", tree_mae)
~~~

Mô hình cây thường không tiếp tục xu hướng tuyến tính ra ngoài miền train như hồi quy tuyến tính. Kết quả thực tế phụ thuộc dữ liệu và cấu hình, vì vậy cần xem cả đồ thị dự đoán theo x và metric.

### 9.5. Vẽ miền train và vùng test

~~~python
import matplotlib.pyplot as plt

grid = np.linspace(0, 10, 300).reshape(-1, 1)

plt.scatter(
    X_train_range["x"],
    y_train_range,
    s=12,
    label="Train",
)
plt.scatter(
    X_test_range["x"],
    y_test_range,
    s=12,
    label="Extrapolation test",
)
plt.plot(
    grid[:, 0],
    extrapolation_model.predict(grid),
    label="Linear regression",
)
plt.plot(
    grid[:, 0],
    tree_model.predict(grid),
    label="Gradient boosting",
)
plt.axvline(8, linestyle="--", label="Train boundary")
plt.xlabel("x")
plt.ylabel("y")
plt.legend()
plt.show()
~~~

Đường dự đoán giúp nhìn thấy cách mỗi mô hình tiếp tục hàm đã học ngoài biên train. Đồ thị không thay thế đánh giá trên dữ liệu mới, nhưng giúp phát hiện hành vi ngoại suy bất thường.

## 10. Quy trình đánh giá khả năng khái quát hóa sang điều kiện mới

~~~mermaid
flowchart TD
    A["Mô tả điều kiện triển khai"] --> B["Xác định thay đổi về feature, nhóm, thời gian hoặc cơ chế"]
    B --> C["Thiết kế test IID và test miền mới riêng"]
    C --> D["Kiểm tra support và coverage của train"]
    D --> E["Huấn luyện baseline và mô hình ứng viên"]
    E --> F["Đánh giá riêng từng miền và từng horizon"]
    F --> G["Phân tích lỗi, uncertainty và OOD"]
    G --> H{"Có đủ bằng chứng triển khai?"}
    H -->|Không| I["Thu thập dữ liệu, thêm ràng buộc hoặc fallback"]
    I --> E
    H -->|Có| J["Triển khai có giám sát và theo dõi drift"]
~~~

Checklist:

1. Mục tiêu triển khai là dự đoán mẫu mới cùng phân phối hay điều kiện mới?
2. Feature test có nằm trong vùng train được bao phủ không?
3. Các tổ hợp feature có tương tự dữ liệu train không?
4. Có nhóm, thời gian, khu vực hoặc thiết bị cần giữ riêng không?
5. Random split có đang trộn tương lai hoặc cùng một group qua các tập không?
6. Có test extrapolation được thiết kế riêng theo miền giá trị không?
7. Giả định mô hình có hợp lý ngoài vùng train không?
8. Metric có được báo riêng cho từng miền và nhóm quan trọng không?
9. Có cơ chế phát hiện OOD, abstention hoặc fallback không?
10. Có kế hoạch thu thập dữ liệu mới và theo dõi drift sau triển khai không?

## 11. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Nội suy hay ngoại suy?

Một mô hình dự đoán giá căn hộ. Train có diện tích từ 25 đến 150 mét vuông. Xét ba căn:

- A: 80 mét vuông, ở khu vực có nhiều mẫu tương tự.
- B: 145 mét vuông, gần biên trên và rất ít mẫu lân cận.
- C: 240 mét vuông.

a. Căn nào là nội suy rõ nhất?

b. Căn nào là ngoại suy theo diện tích?

c. Vì sao B dù nằm trong min–max vẫn cần thận trọng?

### Bài 2 — Nhận diện distribution shift

Một mô hình phát hiện gian lận được huấn luyện khi tỷ lệ gian lận là 1%. Sau một chiến dịch mới, tỷ lệ tăng lên 5%, nhưng mẫu feature của từng giao dịch gian lận và hợp lệ được giả định giữ nguyên.

a. Đây gần với loại shift nào?

b. Điều gì có thể xảy ra với precision nếu giữ nguyên threshold?

c. Nêu một bước đánh giá hoặc hiệu chỉnh cần thực hiện.

### Bài 3 — Random split hay time split?

Một mô hình dự báo nhu cầu được huấn luyện trên dữ liệu 5 năm. Production cần dự báo năm kế tiếp, khi chính sách giá và hành vi có thể thay đổi.

a. Vì sao random split có thể đánh giá quá lạc quan?

b. Nên thiết kế test như thế nào?

c. Nếu muốn mô phỏng nhiều mốc triển khai, nên dùng phương pháp nào?

### Bài 4 — Mẫu nằm trong min–max nhưng vẫn OOD

Train chủ yếu có hai nhóm điểm: \(x_1\) thấp đi cùng \(x_2\) thấp, và \(x_1\) cao đi cùng \(x_2\) cao. Test có \(x_1\) thấp nhưng \(x_2\) cao; từng giá trị riêng lẻ đều nằm trong min–max train.

a. Vì sao test vẫn có thể OOD?

b. Chỉ kiểm tra min–max từng cột có đủ không?

c. Nêu hai cách kiểm tra tổ hợp feature bất thường.

### Bài 5 — Khả năng ngoại suy của mô hình

Một Linear Regression và một Decision Tree được fit trên x từ 0 đến 10. Cần dự đoán tại x=20.

a. Mô hình nào có dạng dự đoán tiếp tục tuyến tính tự nhiên hơn?

b. Vì sao dự đoán của cây có thể gần như hằng ở vùng ngoài train?

c. Vì sao không thể kết luận Linear Regression luôn chính xác hơn?

### Bài 6 — OOD và uncertainty

Một hệ thống nhận một mẫu có OOD score cao nhưng mô hình dự đoán với xác suất 0,99.

a. Có nên mặc định dự đoán đó đáng tin không?

b. Vì sao confidence cao không loại trừ OOD?

c. Nêu hai cách xử lý an toàn.

### Gợi ý tự đối chiếu

**Bài 1.** a. A là nội suy rõ nhất vì có nhiều mẫu tương tự trong vùng train. b. C ngoại suy theo diện tích vì 240 vượt 150. c. B ở gần biên và ít mẫu lân cận nên support yếu dù chưa vượt min–max.

**Bài 2.** a. Label shift, vì tỷ lệ \(P(Y)\) thay đổi trong khi \(P(X\mid Y)\) được giả định giữ. b. Precision có thể giảm do số dự đoán dương giả tăng tương đối khi tỷ lệ lớp dương thay đổi. c. Đo lại confusion matrix và calibration trên dữ liệu mới; cân nhắc hiệu chỉnh prior hoặc threshold theo validation đại diện.

**Bài 3.** a. Random split trộn mẫu từ mọi năm vào train và test, không mô phỏng năm tương lai. b. Train trên các năm đầu, validation ở giai đoạn kế tiếp, test trên năm mới nhất được giữ riêng. c. Rolling-origin backtesting.

**Bài 4.** a. Tổ hợp \((x_1,x_2)\) hiếm hoặc không có trong phân phối chung train. b. Không; min–max bỏ qua quan hệ giữa các feature. c. Nearest-neighbor distance, density estimation, Mahalanobis distance hoặc kiểm tra scatter/joint distribution.

**Bài 5.** a. Linear Regression nếu quan hệ thật tiếp tục tuyến tính. b. Cây chia không gian thành lá; điểm ngoài miền có thể rơi vào lá biên với dự đoán hằng. c. Nếu quan hệ thật đổi sau x=10, đường tuyến tính cũ có thể sai nghiêm trọng; cần dữ liệu hoặc giả định miền.

**Bài 6.** a. Không. OOD score cao cho thấy mẫu khác vùng dữ liệu đã biết dù xác suất dự đoán cao. b. Mô hình có thể tự tin sai khi gặp tổ hợp hoặc cơ chế chưa học. c. Chuyển cho người xem xét, dùng fallback đã xác thực, thu thập thêm dữ liệu hoặc giới hạn hành động.

## Tổng kết

Nội suy là dự đoán trong vùng dữ liệu có bằng chứng bao phủ; ngoại suy là dự đoán ngoài miền hoặc cấu trúc đã quan sát và phụ thuộc nhiều hơn vào giả định mô hình. Khái quát hóa trong phân phối thường được đo bằng test IID, còn OOD generalization cần giữ riêng thời gian, nhóm, khu vực, thiết bị hoặc điều kiện mới. Distribution shift có thể thay đổi phân phối input, tỷ lệ nhãn hoặc quan hệ giữa input và target; vì vậy OOD không chỉ là feature vượt min–max. Các họ mô hình có hành vi ngoại suy khác nhau, nhưng không có thuật toán nào được bảo đảm tốt ngoài miền train. Cần thiết kế test phản ánh điều kiện triển khai, kiểm tra support và uncertainty, thu thập dữ liệu bao phủ, dùng fallback khi thiếu bằng chứng và theo dõi drift sau triển khai.
