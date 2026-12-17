# Khởi tạo bias và đầu ra cho dữ liệu mất cân bằng

Trong một bài toán nhận dạng ảnh lỗi, 99% sản phẩm có thể bình thường và chỉ 1% có lỗi. Nếu tầng đầu ra nhị phân được khởi tạo với bias bằng 0 và trọng số rất nhỏ, xác suất ban đầu sau sigmoid thường xấp xỉ **50%**, khác xa tỷ lệ lớp lỗi. Model sẽ phải dành một phần các bước tối ưu đầu tiên để điều chỉnh mức dự đoán cơ sở. Trong nhiều trường hợp, có thể khởi tạo **bias đầu ra theo tỷ lệ nhãn trên tập huấn luyện** để bắt đầu từ một dự đoán có ý nghĩa hơn.

Bài thuộc chương **Kích hoạt và khởi tạo** của module **AI_DEEP_LEARNING**. Các nguyên tắc áp dụng khi thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm có kiểm soát.

**Ý chính:** Bias đầu ra đặt mức dự đoán cơ sở; loại activation và loss quyết định cách chuyển bias thành xác suất và gradient. Khởi tạo theo prior có thể giúp quá trình học ban đầu ổn định hơn trong một số bài toán mất cân bằng, nhưng **không tự giải quyết** thiếu mẫu lớp hiếm, sai nhãn, độ lệch phân phối, hiệu chuẩn xác suất hoặc lựa chọn ngưỡng quyết định.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tỷ lệ lớp, prior, logit, xác suất sigmoid/softmax và bias của tầng đầu ra.
2. Suy ra công thức \(b_0=\log(p/(1-p))\) cho phân loại nhị phân với sigmoid và binary cross-entropy.
3. Tính bias khởi tạo cho lớp hiếm và giải thích tác động của việc khởi tạo kernel đầu ra bằng 0 hay giá trị nhỏ ngẫu nhiên.
4. Khởi tạo vector bias cho phân loại nhiều lớp bằng log-prior và cho phân loại đa nhãn bằng từng log-odds riêng.
5. Xử lý lớp có 0 hoặc 100% nhãn quan sát bằng làm trơn có kiểm soát, đồng thời nêu đúng giới hạn của dữ liệu.
6. Phân biệt mục tiêu tối ưu có class weight, focal loss hoặc oversampling với mục tiêu ước lượng xác suất lớp thật.
7. Viết mã PyTorch và TensorFlow/Keras để thiết lập bias, ghép đúng đầu ra với loss, kiểm tra dự đoán ban đầu.
8. Thiết kế kiểm chứng thực nghiệm với baseline, gradient, metric lớp hiếm và calibration.

## 2. Hiểu đúng "mất cân bằng" trước khi khởi tạo

### 2.1. Tỷ lệ nhãn được tính trên đơn vị nào?

Với phân loại nhị phân, ký hiệu \(Y\in\{0,1\}\). Nếu tập huấn luyện có \(N_+\) mẫu dương, \(N_-\) mẫu âm và tất cả đều có nhãn hợp lệ:

\[
N=N_++N_-,\qquad
\widehat p_{\mathrm{train}}=\frac{N_+}{N}.
\]

Đây là **tỷ lệ dương quan sát được trong tập huấn luyện**, không đương nhiên là tỷ lệ thật ở môi trường triển khai.

Ví dụ 100 ảnh lỗi trên 10.000 ảnh có nhãn:

\[
\widehat p_{\mathrm{train}}=\frac{100}{10\,000}=0{,}01.
\]

Nếu dữ liệu đã được **oversampling**, lấy mẫu theo cảnh báo cũ hoặc chỉ chọn ca khó, tỷ lệ trong batch huấn luyện có thể khác tỷ lệ tại nguồn. Data card hoặc manifest cần ghi cả **phân phối gốc** lẫn **phân phối sau lấy mẫu**, cùng lý do thay đổi.

| Bài toán | Đơn vị để đếm prior phù hợp | Sai lầm thường gặp |
|---|---|---|
| Phân loại ảnh | Ảnh có nhãn hợp lệ | Coi nhiều crop của một ảnh là nhiều đối tượng độc lập |
| Phân loại sự kiện âm thanh | Clip/đoạn theo quy tắc nhãn | Dùng tỷ lệ phiên ghi âm thay cho tỷ lệ clip |
| Phân loại văn bản | Câu, tài liệu hoặc token theo đơn vị dự đoán | Lấy tỷ lệ tài liệu để khởi tạo head dự đoán token |
| Dự báo sự kiện theo thời gian | Thời điểm hoặc cửa sổ dự đoán hợp lệ | Đếm cửa sổ chồng lấn như quan sát độc lập |
| Phân loại nút đồ thị | Nút train có nhãn được phép dùng | Dùng nhãn nút test hoặc nút chưa quan sát |
| Phân đoạn ảnh | Pixel/voxel hợp lệ trong loss | Dùng tỷ lệ ảnh chứa vật thể thay cho tỷ lệ pixel dương |
| Phát hiện đối tượng | Candidate/anchor/điểm dự đoán theo cách định nghĩa nhãn | Dùng tỷ lệ ảnh có đối tượng làm prior cho mọi anchor |

Cần ghi rõ mẫu số. Với tác vụ nhiều nhãn có nhãn thiếu, mỗi nhãn có thể có **mẫu số riêng** gồm những ví dụ đã được xác nhận dương hoặc âm. Không xem nhãn chưa biết là âm một cách mặc định.

### 2.2. Mất cân bằng không chỉ là một tỷ lệ nhỏ

Tỷ lệ dương 1% có thể đi cùng các vấn đề khác:

- **Ít ví dụ độc lập:** 100 ảnh lỗi có thể đến từ vài vật thể hoặc một thiết bị, dù có nhiều crop.
- **Khác biệt nguồn:** lỗi chỉ được gắn nhãn ở một camera, điều kiện ánh sáng hoặc nhóm văn bản.
- **Nhãn không chắc chắn:** lớp âm có thể chứa các trường hợp dương bị bỏ sót.
- **Shift:** tỷ lệ nhãn giữa train và triển khai thay đổi.
- **Chi phí sai lệch:** bỏ sót lỗi có thể tốn kém hơn cảnh báo nhầm.

Khởi tạo bias chỉ xử lý **mức dự đoán ban đầu theo tỷ lệ nhãn đã chọn**. Các vấn đề về độ bao phủ dữ liệu, quy trình chia tập, hàm loss và metric vẫn phải được giải quyết riêng.

## 3. Logit, sigmoid, softmax và bias đầu ra

Với một nhánh phân loại nhị phân:

\[
z=w^\top h+b,\qquad p=\sigma(z)=\frac{1}{1+e^{-z}},
\]

trong đó \(h\) là biểu diễn do backbone tạo ra, \(w\) là kernel của tầng cuối, \(b\) là bias và \(z\) là **logit** chưa chuẩn hóa. Xác suất \(p\) là đầu ra sau sigmoid.

Nếu khởi tạo \(w=0\), mọi mẫu ban đầu đều có cùng logit \(z=b\); nếu \(w\) được khởi tạo ngẫu nhiên với độ lớn nhỏ, dự đoán của từng mẫu dao động quanh mức do bias thiết lập.

Quan hệ ngược của sigmoid:

\[
p=\frac{1}{1+e^{-b}}
\quad\Longleftrightarrow\quad
\frac{p}{1-p}=e^b
\quad\Longleftrightarrow\quad
\boxed{b=\operatorname{logit}(p)=\ln\frac{p}{1-p}}.
\]

Biểu thức \(p/(1-p)\) gọi là **odds**, còn \(\ln[p/(1-p)]\) là **log-odds**. Với lớp hiếm \(0<p<0{,}5\), bias logit là số âm.

### 3.1. Tại sao bias bằng 0 dẫn đến xác suất 0,5?

Nếu \(w=0\) và \(b=0\):

\[
z=0,\qquad \sigma(z)=\frac{1}{2}.
\]

Điều này không nói rằng mạng "tin hai lớp xuất hiện bằng nhau" sau khi học; đó chỉ là dự đoán **ban đầu của riêng tầng cuối** trong cấu hình này. Nếu kernel được khởi tạo không nhỏ hoặc đặc trưng \(h\) có độ lớn lớn, logit ban đầu có thể khác đáng kể 0 dù bias bằng 0.

### 3.2. Nên dùng logits trực tiếp khi tính loss

Với PyTorch:

- Một logit cho hai lớp → BCEWithLogitsLoss.
- \(K\) logits cho một trong \(K\) lớp → CrossEntropyLoss.
- \(K\) logits độc lập cho nhiều nhãn → BCEWithLogitsLoss áp trên từng nhãn.

Với TensorFlow/Keras, dùng BinaryCrossentropy(from_logits=True) hoặc SparseCategoricalCrossentropy(from_logits=True) khi Dense cuối **không** có sigmoid/softmax. Nếu tầng cuối đã áp activation để trả xác suất, phải chọn cấu hình loss nhận xác suất. Không cộng lẫn cả activation lẫn from_logits=True.

## 4. Suy diễn bias tối ưu cho bộ dự đoán hằng số

Giả sử mạng tạm thời không dùng đặc trưng đầu vào: \(w=0\) và mọi mẫu có xác suất dự đoán \(q=\sigma(b)\). Với một mẫu nhãn \(y\), binary cross-entropy là:

\[
\ell(q,y)=-y\ln q-(1-y)\ln(1-q).
\]

Trên \(N\) mẫu có \(N_+\) nhãn dương, loss trung bình:

\[
\begin{aligned}
L(b)
&=-\frac1N\sum_{i=1}^{N}
  \left[y_i\ln q+(1-y_i)\ln(1-q)\right]\\
&=-\widehat p\ln q-(1-\widehat p)\ln(1-q).
\end{aligned}
\]

Đạo hàm theo logit của BCE-sigmoid một mẫu là \(q-y_i\). Do đó:

\[
\boxed{
\frac{dL}{db}
=\frac1N\sum_i(q-y_i)=q-\widehat p
}.
\]

Điểm dừng có \(q=\widehat p\), tức là:

\[
\boxed{
b^*=\ln\frac{\widehat p}{1-\widehat p}
}.
\]

Có thể kiểm tra đạo hàm cấp hai:

\[
\frac{d^2L}{db^2}=q(1-q)>0
\quad\text{khi }0<q<1.
\]

Vì thế đây là cực tiểu của loss theo **bias của bộ dự đoán hằng số** nếu \(0<\widehat p<1\).

**Điều kiện quan trọng:** Kết luận trên giả định BCE không gán trọng số lớp, tính trung bình trên các nhãn hợp lệ và kernel cuối bằng 0. Nếu kernel cuối khác 0, dữ liệu đã lấy mẫu lại, có focal loss hoặc regularization trên bias, biểu thức trên không còn mô tả chính xác cực tiểu của toàn bộ mục tiêu.

### 4.1. Ý nghĩa của gradient bằng 0 ở thời điểm khởi tạo

Khi \(b=b^*\) và kernel cuối bằng 0, **gradient loss trung bình theo bias** bằng 0 trên chính phân phối dùng để tính \(\widehat p\). Nhưng điều đó **không có nghĩa toàn bộ gradient mạng bằng 0**: gradient theo kernel đầu ra có dạng

\[
\nabla_wL=\frac1N\sum_i(q-y_i)h_i,
\]

và có thể khác 0 nếu đặc trưng \(h_i\) liên quan đến nhãn.

Tuy nhiên, khi \(w=0\), gradient từ loss truyền về biểu diễn \(h\) qua chính tầng cuối có thể bằng 0 trong lần cập nhật đầu. Muốn backbone có tín hiệu ngay ở bước đầu, có thể khởi tạo **kernel đầu ra ngẫu nhiên nhỏ** và đặt riêng bias bằng log-odds prior. Lúc đó dự đoán chỉ xấp xỉ prior, không còn đồng nhất tuyệt đối.

### 4.2. Loss ban đầu theo prior

Loss tại bộ dự đoán hằng số tối ưu là entropy nhị phân:

\[
\boxed{
H(\widehat p)
=-\widehat p\ln\widehat p
-(1-\widehat p)\ln(1-\widehat p)
}.
\]

Với \(\widehat p=0{,}01\):

\[
b^*=\ln\frac{0{,}01}{0{,}99}\approx-4{,}59512,
\qquad H(0{,}01)\approx0{,}05600.
\]

Với \(b=0\), bộ dự đoán hằng số có \(q=0{,}5\) và:

\[
L(0)=\ln2\approx0{,}69315.
\]

Sự khác biệt lớn ở **loss ban đầu** không chứng minh mô hình có khả năng phân biệt lỗi tốt: mô hình dự đoán hằng số 1% vẫn chưa phân biệt bất kỳ ảnh nào. Đây là mốc để kiểm tra việc khởi tạo, không phải kết quả performance sau huấn luyện.

## 5. Các ví dụ số với lớp hiếm

| Tỷ lệ dương \(\widehat p\) | Bias \(\operatorname{logit}(\widehat p)\) | Xác suất lúc \(w=0\) |
|---:|---:|---:|
| 50% | \(0\) | 0,5 |
| 20% | \(-1{,}38629\) | 0,2 |
| 10% | \(-2{,}19722\) | 0,1 |
| 5% | \(-2{,}94444\) | 0,05 |
| 2% | \(-3{,}89182\) | 0,02 |
| 1% | \(-4{,}59512\) | 0,01 |
| 0,1% | \(-6{,}90675\) | 0,001 |
| 80% | \(1{,}38629\) | 0,8 |

Cách đọc: khi tỷ lệ dương tăng từ 1% lên 2%, bias tăng từ khoảng \(-4{,}595\) lên \(-3{,}892\). Bias được đo trên **thang log-odds**, nên không cộng tỷ lệ phần trăm trực tiếp vào bias.

### 5.1. Ví dụ ảnh lỗi: 100/10.000 ảnh

Dữ liệu train có 10.000 ảnh, trong đó 100 ảnh lỗi. Chọn nhãn \(y=1\) cho ảnh lỗi. Khi tầng cuối có một logit, đặt:

\[
b_0=\ln\frac{100}{9900}
\approx-4{,}59512.
\]

Nếu kernel cuối bằng 0, tất cả ảnh có dự đoán ban đầu:

\[
p_0=\sigma(b_0)=0{,}01.
\]

Nếu dùng ngưỡng quyết định 0,5, mô hình ban đầu dự đoán **tất cả ảnh là không lỗi**. Accuracy trên chính tập có tỷ lệ 1% sẽ đạt 99% nhưng **recall lớp lỗi là 0%**. Khởi tạo theo prior vì vậy không thay thế metric của lớp hiếm.

### 5.2. Ví dụ sự kiện âm thanh: 20/20.000 clip

Cho một sự kiện âm thanh xuất hiện trong 20 clip trên 20.000 clip train có nhãn hợp lệ:

\[
\widehat p=20/20\,000=0{,}001,\qquad
b_0=\ln\frac{0{,}001}{0{,}999}\approx-6{,}90675.
\]

Nếu nhiều clip đến từ cùng người nói hay cùng phiên thu âm, tỷ lệ clip vẫn là tỷ lệ đúng cho **loss trung bình theo clip**, nhưng số **nguồn độc lập** còn phải được báo cáo riêng để đánh giá độ tin cậy và khả năng khái quát.

## 6. Khởi tạo nhiều lớp loại trừ nhau bằng softmax

Khi mỗi mẫu chỉ có **một** trong \(K\) nhãn, tầng cuối tạo \(K\) logits:

\[
z_k=w_k^\top h+b_k,\qquad
q_k=\operatorname{softmax}(z)_k
=\frac{e^{z_k}}{\sum_{j=1}^{K}e^{z_j}}.
\]

Gọi \(\widehat p_k=N_k/N\) là tỷ lệ lớp \(k\) trong train, với \(\sum_k\widehat p_k=1\). Nếu các kernel cuối bằng 0, muốn xác suất ban đầu chính xác bằng prior:

\[
q_k=\widehat p_k.
\]

Một nghiệm đơn giản là:

\[
\boxed{b_k=\ln\widehat p_k}.
\]

Thật vậy:

\[
\frac{e^{b_k}}{\sum_j e^{b_j}}
=\frac{\widehat p_k}{\sum_j\widehat p_j}
=\widehat p_k.
\]

Cộng cùng hằng số \(c\) vào tất cả bias không làm thay đổi softmax:

\[
b_k=\ln\widehat p_k+c.
\]

Vì vậy **vector bias softmax không duy nhất**. Chọn \(c=0\) giúp dễ kiểm tra, nhưng một hệ tối ưu cũng có thể dùng biểu diễn khác có cùng xác suất.

### 6.1. Ví dụ ba lớp

Giả sử một tập phân loại ảnh gồm 10.000 mẫu có:

- Lớp A: 8.000 ảnh, \(\widehat p_A=0{,}8\).
- Lớp B: 1.500 ảnh, \(\widehat p_B=0{,}15\).
- Lớp C: 500 ảnh, \(\widehat p_C=0{,}05\).

Một lựa chọn là:

\[
b=
\begin{bmatrix}
\ln(0{,}8)\\
\ln(0{,}15)\\
\ln(0{,}05)
\end{bmatrix}
\approx
\begin{bmatrix}
-0{,}22314\\
-1{,}89712\\
-2{,}99573
\end{bmatrix}.
\]

Khi kernel cuối bằng 0:

\[
\operatorname{softmax}(b)
=\begin{bmatrix}0{,}8\\0{,}15\\0{,}05\end{bmatrix}.
\]

Nếu khởi tạo tất cả bias bằng 0, softmax ban đầu trả \(1/3\) cho mỗi lớp. Đặt bias log-prior có thể giảm giai đoạn đầu điều chỉnh phân phối cơ sở, nhưng model vẫn cần học các đặc trưng để phân biệt A, B và C.

### 6.2. Đạo hàm cross-entropy xác nhận công thức

Với cross-entropy của một mẫu và nhãn one-hot \(y_k\), gradient theo logit:

\[
\frac{\partial\ell}{\partial z_k}=q_k-y_k.
\]

Trung bình toàn train:

\[
\frac{\partial L}{\partial b_k}
=q_k-\widehat p_k.
\]

Vậy khi \(q_k=\widehat p_k\) cho mọi \(k\), gradient bias của bộ dự đoán hằng số bằng 0. Công thức chỉ áp dụng **softmax cross-entropy tiêu chuẩn** dưới những giả định đã nêu.

### 6.3. Khi có lớp chưa xuất hiện

Nếu \(N_k=0\) thì \(\ln\widehat p_k=-\infty\), không phù hợp để khởi tạo một bias hữu hạn. Có thể dùng làm trơn Dirichlet đơn giản:

\[
\widetilde p_k=\frac{N_k+\alpha}{N+K\alpha},
\qquad \alpha>0,
\]

rồi đặt \(b_k=\ln\widetilde p_k\). Giá trị \(\alpha\) phải được ghi nhận và kiểm tra nhạy cảm. Làm trơn chỉ giải quyết vấn đề **khởi tạo số học**; nếu lớp hoàn toàn vắng trong train, mô hình chưa có dữ liệu để học cách nhận ra lớp đó.

## 7. Phân loại đa nhãn cần bias độc lập cho từng nhãn

Trong phân loại đa nhãn, một clip âm thanh có thể đồng thời chứa giọng nói, còi xe và tiếng mưa; một văn bản có thể thuộc nhiều chủ đề. Các nhãn **không loại trừ nhau**.

Với \(K\) nhãn, mô hình thường có \(K\) logits và sigmoid riêng:

\[
q_k(x)=\sigma(z_k(x)).
\]

Với nhãn \(k\), chỉ xét các ví dụ mà nhãn đó được xác định. Nếu có \(N_k^{+}\) dương trên \(N_k^{\mathrm{valid}}\) ví dụ hợp lệ:

\[
\widehat p_k=\frac{N_k^+}{N_k^{\mathrm{valid}}},
\qquad
\boxed{b_k=\ln\frac{\widehat p_k}{1-\widehat p_k}}.
\]

Ví dụ ba nhãn có tỷ lệ \([0{,}005,\;0{,}10,\;0{,}40]\). Bias xấp xỉ:

\[
b\approx[-5{,}29330,\;-2{,}19722,\;-0{,}40547].
\]

Khi kernel cuối bằng 0, sigmoid từng logit trả đúng tỷ lệ riêng của nhãn đó. **Tổng ba xác suất không cần bằng 1**; không dùng softmax trong bài toán đa nhãn thông thường. Xác suất các nhãn có thể liên quan nhau, nhưng đầu ra sigmoid không tự mô hình hóa đầy đủ phân phối kết hợp giữa mọi tổ hợp nhãn.

### 7.1. Xử lý nhãn thiếu và mask

Nếu một nguồn dữ liệu chỉ có chú giải cho hai trong ba sự kiện âm thanh, nhãn chưa được đánh giá phải được đánh dấu **unknown** và loại khỏi phép đếm tỷ lệ lẫn loss tương ứng, trừ khi bài toán có một quy tắc nhãn khác được chứng minh hợp lệ.

Ví dụ, cho nhãn \(k\):

\[
N_k^{\mathrm{valid}}
=\sum_i\mathbf1[\text{label}_{ik}\text{ đã xác định}],
\]

\[
N_k^+
=\sum_i\mathbf1[\text{label}_{ik}=1\text{ và hợp lệ}].
\]

Trong loss phải dùng mask tương ứng. Nếu coi tất cả unknown là 0, prior sẽ bị thấp giả tạo và tầng cuối học cách phủ nhận sự kiện chưa từng được gán nhãn.

## 8. Trường hợp biên: prior bằng 0 hoặc 1

Công thức \(b=\ln[p/(1-p)]\) chỉ hữu hạn khi \(0<p<1\).

- Nếu \(p=0\), \(\operatorname{logit}(p)\to-\infty\).
- Nếu \(p=1\), \(\operatorname{logit}(p)\to+\infty\).

Trong thực tế, tỷ lệ quan sát bằng 0 không chứng minh xác suất ngoài thế giới bằng 0. Điều này đặc biệt quan trọng với sự kiện hiếm, dữ liệu có nhãn thiếu và các tập con nhỏ.

### 8.1. Cách 1: làm trơn theo số đếm

Với nhãn nhị phân, một lựa chọn làm trơn là:

\[
\boxed{
\widetilde p=\frac{N_++\alpha}{N+2\alpha}
},
\qquad \alpha>0.
\]

Nếu dùng \(\alpha=1\), \(N=10.000\), \(N_+=0\):

\[
\widetilde p=\frac1{10.002}\approx0{,}00009998,
\qquad
b=\ln\frac{1}{10.001}\approx-9{,}21044.
\]

Làm trơn tránh vô hạn và thể hiện mức tin tưởng có giới hạn vào số đếm. Đây không phải bằng chứng rằng tập có chứa nhãn dương bị bỏ sót.

### 8.2. Cách 2: chặn khoảng xác suất

Có thể đặt:

\[
\widetilde p=\min(1-\varepsilon,\max(\varepsilon,\widehat p)).
\]

Cách này đơn giản và giúp tránh log(0); tuy nhiên \(\varepsilon\) do người thực hiện chọn, nên cần ghi lại và xem ảnh hưởng tới loss/gradient đầu tiên. Không nên dùng một giá trị \(\varepsilon\) tùy tiện để che đi thực tế **không có mẫu của lớp mục tiêu**.

### 8.3. Giới hạn về tính đại diện

Nếu nhãn cực hiếm có vài mẫu từ cùng một nguồn, công thức tỷ lệ mẫu vẫn có thể tính được nhưng ước lượng prior dễ biến động. Data card nên nêu số dương tuyệt đối, mẫu số, đơn vị độc lập và khoảng tin cậy/độ bất định khi cần. Trong phân loại an toàn cao, cần cân nhắc bổ sung dữ liệu và đánh giá lớp hiếm trước khi kết luận khả năng triển khai.

## 9. Khởi tạo bias không đồng nghĩa khởi tạo toàn bộ mạng

Một mạng sâu có nhiều ma trận kernel và bias. Khởi tạo bias đầu ra theo prior chỉ là một quyết định dành cho **head dự đoán**.

### 9.1. Kernel ẩn, activation và dòng gradient

Các phương pháp thường gặp:

| Thành phần | Khởi tạo hay dùng | Ý nghĩa |
|---|---|---|
| Dense/Conv với ReLU | He/Kaiming cho kernel | Phù hợp với một số giả định về phương sai của ReLU |
| Dense với tanh/sigmoid | Xavier/Glorot cho kernel | Cân bằng phương sai theo giả định về fan-in/fan-out |
| Bias của hidden layer | Thường 0 hoặc theo thiết kế | Không suy từ tỷ lệ nhãn nếu không có lý do |
| Bias của output sigmoid | Log-odds prior | Đặt mức xác suất cơ sở của nhãn |
| Bias của output softmax | Log-prior mỗi lớp | Đặt phân phối cơ sở theo lớp |
| Kernel của output | 0 hoặc ngẫu nhiên nhỏ/tương thích kiến trúc | Quyết định mức độ lệch khỏi prior và gradient về backbone bước đầu |

Các khởi tạo He/Xavier có cơ sở về ổn định phương sai trong những điều kiện kiến trúc nhất định; chúng không phải bảo đảm tuyệt đối cho mọi residual network, Transformer hoặc GNN. Khi dùng head trên pretrained encoder, cần kiểm tra scale của embedding và logit để chọn mức khởi tạo kernel phù hợp.

### 9.2. Vì sao không luôn đặt kernel cuối bằng 0?

Nếu:

\[
z=Wh+b,\qquad W=0,
\]

thì gradient từ head về đặc trưng bằng:

\[
\frac{\partial L}{\partial h}=W^\top\frac{\partial L}{\partial z}=0
\]

ngay tại bước đầu. Điều này có thể hợp lý khi backbone đã đóng băng hoặc khi muốn dự đoán ban đầu khớp prior tuyệt đối. Nhưng nếu fine-tune toàn bộ backbone, một kernel ngẫu nhiên nhỏ có thể giúp gradient truyền về các tầng trước ngay trong bước cập nhật đầu tiên.

Không được suy rộng thành “mọi trọng số của mạng nên đặt bằng 0”: với các tầng ẩn có neuron tương đương, khởi tạo đối xứng bằng 0 có thể cản trở việc học các biểu diễn khác nhau.

### 9.3. Đầu ra hồi quy và dự đoán sự kiện

Với hồi quy tối ưu MSE và đầu ra tuyến tính \(a=w^\top h+b\), bias của **bộ dự đoán hằng số** tối ưu là trung bình nhãn train:

\[
b_0=\frac1N\sum_{i=1}^{N}y_i.
\]

Với MAE, một median của nhãn có thể tối ưu bộ dự đoán hằng số. Các kết quả này là **theo loss và đơn vị mục tiêu**, không được lấy log-odds nhãn phân loại rồi dùng cho đầu ra hồi quy.

Một mô hình dự báo nhu cầu có rất nhiều giá trị 0 có thể dùng hai head: head xác suất phát sinh sự kiện (sigmoid/logit bias theo tỷ lệ phát sinh) và head ước lượng độ lớn khi sự kiện xảy ra (khởi tạo theo loss/biến đổi mục tiêu của nhánh đó). Phải định nghĩa rõ mô hình phân phối và loss tổng trước khi đặt bias.

## 10. Class weight thay đổi nghiệm khởi tạo theo mục tiêu có trọng số

Một kỹ thuật đối phó mất cân bằng là gán trọng số cho lớp dương và âm. Điều này **thay đổi hàm loss** chứ không chỉ làm mô hình học nhanh hơn.

Giả sử trọng số dương \(w_+>0\), trọng số âm \(w_->0\). Với bộ dự đoán hằng số \(q=\sigma(b)\), BCE có trọng số trung bình trên tập:

\[
L_w(q)
=-w_+\widehat p\ln q
-w_-(1-\widehat p)\ln(1-q).
\]

Đạo hàm theo \(b\):

\[
\frac{dL_w}{db}
=w_+\widehat p(q-1)
+w_-(1-\widehat p)q.
\]

Cho bằng 0:

\[
\boxed{
q_w^*
=\frac{w_+\widehat p}
{w_+\widehat p+w_-(1-\widehat p)}
}.
\]

Từ đó:

\[
\boxed{
b_w^*
=\operatorname{logit}(\widehat p)+\ln\frac{w_+}{w_-}
}.
\]

**Điều kiện:** trọng số theo lớp không đổi, loss BCE chuẩn có trọng số, không có yếu tố phụ thuộc từng mẫu khác; phép chia toàn bộ loss cho một hằng số dương không đổi nghiệm tối ưu.

### 10.1. Ví dụ lớp dương chiếm 1%, trọng số dương bằng 9

Với \(\widehat p=0{,}01\), \(w_+=9\), \(w_-=1\):

\[
q_w^*
=\frac{9\cdot0{,}01}{9\cdot0{,}01+0{,}99}
=\frac{0{,}09}{1{,}08}
=\frac1{12}\approx0{,}08333.
\]

\[
b_w^*=\ln\frac{0{,}08333}{0{,}91667}
=\ln\frac1{11}\approx-2{,}39790.
\]

So sánh với bias theo **prior gốc** là \(-4{,}59512\). Bias khác nhau vì hai hàm mục tiêu khác nhau.

**Hệ quả:** Khi loss dùng class weight, output của mô hình không nhất thiết là xác suất hậu nghiệm chưa biến dạng của phân phối gốc. Nếu mục tiêu là quyết định theo chi phí, weighting có thể phù hợp. Nếu mục tiêu là **xác suất đáng tin**, cần kiểm tra calibration và cân nhắc điều chỉnh trên tập validation đại diện cho triển khai.

### 10.2. Trọng số cân bằng làm prior tối ưu khác đi

Nếu đặt \(w_+/w_-=(1-\widehat p)/\widehat p\), công thức trên cho \(q_w^*=0{,}5\), bias tối ưu của bộ dự đoán hằng số là 0. Đây là kết quả của **mục tiêu có trọng số cân bằng**, không chứng minh tỷ lệ dương thực tế đã thành 50%.

Khi thiết kế thí nghiệm, phải xác định bias muốn phản ánh:

1. Xác suất lớp trên **tập train nguyên bản**;
2. Xác suất trên **luồng batch sau sampling**;
3. Mức tối ưu của **hàm loss có trọng số**;
4. Một mức ưu tiên dự đoán theo mục tiêu ra quyết định.

Các lựa chọn phục vụ mục đích khác nhau. Không có quy tắc bắt buộc phải sử dụng cùng một công thức bias trong cả bốn tình huống.

## 11. Oversampling, focal loss và các objective khác

### 11.1. Oversampling và undersampling

Nếu tăng tần suất xuất hiện của lớp hiếm trong batch từ 1% lên 50%:

- **Tỷ lệ hiệu dụng của dữ liệu huấn luyện được lấy mẫu lại** gần 50%, nếu quá trình sampling có đúng tỷ lệ đó.
- Nếu muốn tối ưu BCE không trọng số **trên batch đã cân bằng**, bias hằng số 0 là nghiệm thích hợp cho phân phối batch đó.
- Nếu muốn mô hình dự đoán xác suất theo luồng triển khai 1%, phải xử lý chênh lệch prior và đánh giá/calibrate trên validation đúng phân phối mục tiêu.

Oversampling bằng cách lặp lại mẫu không tạo thêm thông tin độc lập. Nếu tập hiếm chỉ gồm một số ít đối tượng, mô hình có thể ghi nhớ những đối tượng đó; cần split theo nhóm và augment phù hợp với nhãn.

### 11.2. Focal loss

Focal loss cho nhị phân thường có dạng:

\[
\ell_{\mathrm{focal}}
=-\alpha_t(1-p_t)^\gamma\ln p_t,
\qquad \gamma\ge0,
\]

trong đó \(p_t=p\) khi \(y=1\), \(p_t=1-p\) khi \(y=0\); \(\alpha_t\) là hệ số trọng số theo lớp.

- Khi \(\gamma=0\), loss trở về dạng cross-entropy có trọng số lớp tương ứng.
- Khi \(\gamma>0\), hệ số \((1-p_t)^\gamma\) đổi trọng số phụ thuộc mức dễ/khó của dự đoán.
- Bias log-prior vẫn có thể dùng để **chọn mức dự đoán bắt đầu**, nhưng **không mặc nhiên là nghiệm cực tiểu chính xác của focal loss**.

Trong phát hiện đối tượng dày đặc, nhiều candidate là nền nên việc chọn xác suất dương ban đầu nhỏ (ví dụ 0,01) có thể giảm độ lớn các đóng góp loss của nền ở giai đoạn đầu. Giá trị cụ thể phải phù hợp với số candidate, cơ chế gán nhãn, cách chuẩn hóa loss và thiết kế detector, thay vì sao chép một hằng số cho mọi bộ dữ liệu.

### 11.3. Class-balanced loss và logit adjustment

Một số phương pháp điều chỉnh logit hoặc loss bằng log-prior trước, trong hoặc sau huấn luyện để đổi cách ưu tiên các lớp. Những cách này liên quan nhưng **không đồng nhất** với khởi tạo bias một lần tại thời điểm bắt đầu.

| Thao tác | Thời điểm | Mục đích |
|---|---|---|
| Bias initialization | Trước bước tối ưu đầu tiên | Đặt mức dự đoán ban đầu |
| Class weighting | Khi tính loss trong mọi batch | Thay đổi đóng góp gradient của từng lớp |
| Resampling | Khi chọn dữ liệu vào batch | Thay đổi phân phối mẫu được nhìn thấy |
| Focal loss | Khi tính loss | Giảm tương đối đóng góp của mẫu dễ theo thiết kế |
| Logit adjustment | Khi huấn luyện hoặc suy luận, tùy phương pháp | Điều chỉnh điểm dự đoán theo prior/thiết kế |
| Threshold selection | Khi chuyển xác suất thành quyết định | Tối ưu trade-off theo metric/chi phí |
| Calibration | Sau hoặc trong quy trình học, với dữ liệu đánh giá phù hợp | Kiểm tra và hiệu chỉnh xác suất dự đoán |

Khi báo cáo kết quả, cần chỉ rõ **đã thay đổi thành phần nào**. Chỉ ghi “đã xử lý mất cân bằng” sẽ khiến một thực nghiệm khó tái lập hoặc so sánh.

## 12. Ví dụ PyTorch: bias cho nhị phân

Đoạn mã dưới đây dựng một mạng nhỏ nhận 16 đặc trưng và phân loại hai lớp. Ví dụ minh họa kỹ thuật thiết lập bias; không tuyên bố hiệu năng trên dữ liệu thật.

~~~python
import math
import torch
from torch import nn

positive_count = 100
negative_count = 9900

p_train = positive_count / (positive_count + negative_count)
prior_logit = math.log(p_train / (1.0 - p_train))

model = nn.Sequential(
    nn.Linear(16, 32),
    nn.ReLU(),
    nn.Linear(32, 1),
)

head = model[-1]
with torch.no_grad():
    # Giữ dự đoán ban đầu đúng bằng p_train cho mọi mẫu.
    # Nếu cần gradient về backbone ngay bước đầu,
    # có thể dùng kernel ngẫu nhiên nhỏ thay vì zero.
    nn.init.zeros_(head.weight)
    head.bias.fill_(prior_logit)

x = torch.randn(8, 16)
logits = model(x).squeeze(-1)           # shape (8,)
initial_probs = torch.sigmoid(logits)  # shape (8,)

print(prior_logit)                      # xấp xỉ -4.59512
print(initial_probs)                    # mọi phần tử gần 0.01

# Minh họa một bước tối ưu; nhãn float có shape khớp logits.
targets = torch.tensor(
    [0., 0., 0., 0., 1., 0., 0., 0.]
)
criterion = nn.BCEWithLogitsLoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

optimizer.zero_grad(set_to_none=True)
loss = criterion(logits, targets)
loss.backward()
optimizer.step()

print("Initial-batch BCE:", float(loss.detach()))
~~~

Batch minh họa có **1/8 dương**, khác tỷ lệ 1% của toàn train; vì vậy gradient bias trên batch này nói chung khác 0 ngay cả khi gradient trên toàn tập dự đoán hằng số bằng 0. Điều đó hoàn toàn phù hợp với stochastic gradient descent.

Nếu kernel cuối được đặt 0, backward đầu tiên chưa đưa gradient qua kernel này về backbone; sau optimizer.step, kernel có thể khác 0 và những bước sau sẽ truyền tín hiệu ngược.

### 12.1. Kiểm tra bias và activation tách biệt

~~~python
with torch.no_grad():
    b = head.bias.detach().clone()
    print("bias:", b)
    print("prob_from_bias:", torch.sigmoid(b))
~~~

Hàm loss BCEWithLogitsLoss mong đợi **logits**, không phải xác suất sigmoid đã tính sẵn. Khi ghi log hoặc chọn ngưỡng, có thể chuyển logits sang xác suất bằng torch.sigmoid.

### 12.2. Nhiều lớp với CrossEntropyLoss

~~~python
import torch
from torch import nn

class_priors = torch.tensor([0.80, 0.15, 0.05])
head = nn.Linear(20, 3)

with torch.no_grad():
    nn.init.zeros_(head.weight)
    head.bias.copy_(torch.log(class_priors))

features = torch.zeros(4, 20)
logits = head(features)                 # shape (4, 3)
probs = torch.softmax(logits, dim=-1)

print(probs[0])                         # tensor([0.80, 0.15, 0.05])
# Trong vòng train: nn.CrossEntropyLoss()(logits, class_ids)
~~~

Ở đây class_ids phải là nhãn lớp nguyên trong khoảng 0–2 cho trường hợp chuẩn, còn CrossEntropyLoss nhận logits. Nếu dùng nhãn xác suất mềm, yêu cầu shape và loss có thể khác; phải kiểm tra đúng API đang sử dụng.

### 12.3. Đa nhãn với sigmoid độc lập

~~~python
label_priors = torch.tensor([0.005, 0.10, 0.40])
multi_head = nn.Linear(20, 3)

with torch.no_grad():
    nn.init.zeros_(multi_head.weight)
    multi_head.bias.copy_(torch.logit(label_priors))

multi_logits = multi_head(torch.zeros(2, 20))
multi_probs = torch.sigmoid(multi_logits)
print(multi_probs[0])  # xấp xỉ [0.005, 0.10, 0.40]

# Khi huấn luyện: BCEWithLogitsLoss trên targets shape (batch, 3).
# Nếu có nhãn thiếu, tính loss từng phần tử rồi áp valid-mask.
~~~

Đối với nhãn bị thiếu, không đưa giá trị sentinel như -1 vào BCE rồi mong loss tự bỏ qua; cần dùng mask tường minh, kiểm soát mẫu số và thống kê prior chỉ từ nhãn hợp lệ.

## 13. Ví dụ TensorFlow/Keras: khởi tạo Dense đầu ra

TensorFlow/Keras có thể thiết lập bias initializer ngay khi khai báo Dense. Ví dụ dưới đây dùng cùng prior 1%:

~~~python
import math
import tensorflow as tf

positive_count = 100
negative_count = 9900
p_train = positive_count / (positive_count + negative_count)
prior_logit = math.log(p_train / (1.0 - p_train))

model = tf.keras.Sequential(
    [
        tf.keras.Input(shape=(16,)),
        tf.keras.layers.Dense(32, activation="relu"),
        tf.keras.layers.Dense(
            1,
            activation=None,  # trả logits
            kernel_initializer="zeros",
            bias_initializer=tf.keras.initializers.Constant(prior_logit),
        ),
    ]
)

model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
    loss=tf.keras.losses.BinaryCrossentropy(from_logits=True),
)

x = tf.zeros((4, 16), dtype=tf.float32)
logits = model(x, training=False)
initial_probs = tf.sigmoid(logits)
tf.print("Bias =", prior_logit)
tf.print("Initial probabilities =", initial_probs)
# Các giá trị gần 0.01.
~~~

Nếu muốn khởi tạo kernel đầu ra ngẫu nhiên nhỏ để tín hiệu gradient đi về backbone từ bước đầu, có thể thay kernel_initializer thành một initializer ngẫu nhiên với độ lệch chuẩn nhỏ phù hợp kiến trúc. Cần đo logit thực tế trên một batch trước khi kết luận output đã xấp xỉ prior.

Với mô hình softmax nhiều lớp, truyền vector \([\ln p_1,\ldots,\ln p_K]\) vào một initializer tương thích shape bias của Dense(K), hoặc khởi tạo model rồi gán bias theo cơ chế weight assignment được Keras hỗ trợ. Khi xây model tùy biến, phải đảm bảo các layer đã được xây dựng và trọng số có shape mong đợi trước khi gán.

## 14. Kiểm tra khởi tạo bằng thống kê, không chỉ in một số

Một lần khởi tạo nên được kiểm tra ít nhất ở ba mức:

1. **Bias:** giá trị thực sự được gán đúng logit của prior.
2. **Đầu ra:** phân phối logits/xác suất trên một batch dữ liệu thực; mean và độ phân tán có phù hợp giả định kernel nhỏ không?
3. **Gradient:** loss và gradient của những lớp cần huấn luyện là hữu hạn; lớp hiếm vẫn tạo gradient đúng nhờ loss và sampling.

Ví dụ một tiêu chí kiểm tra trên mạng có kernel cuối bằng 0 và BCE không trọng số:

\[
\left|\frac1N\sum_i \sigma(z_i)-\widehat p_{\mathrm{train}}\right|
\approx0
\]

nếu toàn bộ mẫu dùng cùng một prior và chỉ có sai số số học.

Với kernel ngẫu nhiên, logit \(z_i=b+w^\top h_i\) thay đổi theo mẫu; trung bình \(\sigma(z_i)\) **không nhất thiết bằng** \(\sigma(b)\) vì sigmoid phi tuyến. Không nên ép một đẳng thức chính xác khi kernel khác 0.

### 14.1. Phân tích gradient khi lớp hiếm

Với BCE và logit \(z\):

\[
\frac{\partial \ell}{\partial z}=\sigma(z)-y.
\]

Nếu bắt đầu ở \(p=0{,}01\):

- Trên mẫu dương \(y=1\), gradient theo logit là \(-0{,}99\).
- Trên mẫu âm \(y=0\), gradient theo logit là \(0{,}01\).

Mẫu dương tạo gradient lớn về **độ lớn trên mỗi mẫu**, nhưng hiếm hơn 99 lần nên trung bình có thể cân bằng ở bộ dự đoán hằng số. Khi mạng bắt đầu phân biệt các mẫu qua đặc trưng, gradient theo kernel thay đổi theo \(h\) và mô hình có thể học những mẫu dương cụ thể.

Không nên suy luận rằng có một gradient hiếm lớn là đủ để model học tốt; mức độ đa dạng nhãn dương, chất lượng nhãn, hệ số loss và chiến lược lấy mẫu vẫn quan trọng.

### 14.2. Một bảng kiểm trước khi huấn luyện

| Kiểm tra | Kết quả mong đợi | Nguyên nhân nếu sai |
|---|---|---|
| Đếm positive/negative | Tổng bằng số nhãn hợp lệ trong train | Nhãn thiếu, lọc mẫu không đồng nhất |
| Bias nhị phân | Gần \(\ln[p/(1-p)]\) | Dùng phần trăm 1 thay cho tỷ lệ 0,01 |
| Sigmoid của bias | Gần \(p\) | Gán nhầm odds thay cho log-odds |
| Softmax của vector log-prior | Gần vector prior, tổng bằng 1 | Dùng bias mỗi lớp theo logit nhị phân trong softmax |
| Output tensor | Shape đúng với loss | Nhầm một logit và hai logits |
| Loss | Hữu hạn; phù hợp reduction | Cấu hình from_logits sai, log(0), weight bất thường |
| Gradient cần học | Không bị mất đường truyền ngoài chủ đích | Kernel cuối bằng 0, detach/freeze, lỗi graph |
| Validation/test | Không được dùng để tính prior khởi tạo | Rò rỉ dữ liệu và sai protocol |
| Baseline | Có loss và metric của bộ dự đoán hằng số | So sánh chỉ theo accuracy, thiếu metric lớp hiếm |

## 15. Đánh giá sau huấn luyện: bias chỉ là bước khởi đầu

Một mô hình có bias đúng prior ban đầu vẫn có thể:

- Dự đoán mọi mẫu là âm và đạt accuracy cao nhưng recall dương bằng 0.
- Có gradient ban đầu phù hợp nhưng học sai do annotation noise.
- Cho xác suất quá tự tin do loss trọng số, oversampling hoặc overfitting.
- Hoạt động tốt trên train nhưng kém ở camera, micro, ngôn ngữ hay đồ thị mới.
- Đánh giá sai vì split chứa các mẫu liên quan từ cùng đối tượng hoặc tương lai.

### 15.1. Metric cần thiết cho lớp hiếm

| Metric | Đo điều gì? | Lưu ý khi mất cân bằng |
|---|---|---|
| Precision | Tỷ lệ dự đoán dương là đúng | Nhạy với tỷ lệ dương và số cảnh báo sai |
| Recall / sensitivity | Tỷ lệ dương thật được phát hiện | Cần số dương tuyệt đối đủ để ước lượng tin cậy |
| F1 | Trung bình điều hòa precision và recall | Không mô tả mọi chi phí và ngưỡng |
| PR-AUC / Average Precision | Chất lượng xếp hạng lớp dương qua nhiều ngưỡng | Đường cơ sở liên quan tỷ lệ dương |
| ROC-AUC | Khả năng xếp hạng dương trên âm | Có thể trông cao dù số false positive tuyệt đối lớn |
| Log-loss | Chất lượng xác suất theo likelihood | Phạt dự đoán sai nhưng quá tự tin |
| Brier score | Bình phương sai số xác suất | Chịu ảnh hưởng prior; xem theo nhóm |
| Calibration curve | Mức phù hợp giữa xác suất dự đoán và tần suất quan sát | Nhóm xác suất hiếm cần đủ mẫu |

Nên báo cả confusion matrix và **số đếm tuyệt đối**. Chẳng hạn, nếu tập test có 10 ảnh lỗi, thay đổi một ảnh đúng thành sai làm recall thay đổi 10 điểm phần trăm; kết luận từ tỷ lệ đơn lẻ rất dễ biến động.

### 15.2. Ngưỡng quyết định phải xét chi phí

Với xác suất dự đoán đã được hiệu chuẩn theo môi trường triển khai \(p=P(Y=1\mid x)\), giả sử dự đoán đúng có chi phí 0, còn:

- \(C_{\mathrm{FP}}\): chi phí cảnh báo sai;
- \(C_{\mathrm{FN}}\): chi phí bỏ sót dương tính.

Chi phí kỳ vọng:

\[
R(+\mid x)=C_{\mathrm{FP}}(1-p),\qquad
R(-\mid x)=C_{\mathrm{FN}}p.
\]

Chọn dương khi:

\[
\boxed{p>\frac{C_{\mathrm{FP}}}{C_{\mathrm{FP}}+C_{\mathrm{FN}}}}.
\]

Ngưỡng 0,5 chỉ là trường hợp chi phí đối xứng trong mô hình này. Không nên điều chỉnh bias khởi tạo một cách tùy tiện để thay thế quy trình chọn ngưỡng/calibration cho ứng dụng thực tế.

### 15.3. Độ tin cậy của xác suất sau weighting

Với class weighting, mô hình tối ưu một objective đã tái trọng số. Nếu muốn dùng output như xác suất của dữ liệu gốc, cần đánh giá calibration trên một tập validation đại diện, xác minh cách hiệu chỉnh và kiểm tra lại trên test độc lập. Chỉ chia đầu ra sigmoid cho trọng số lớp hoặc tự trừ bias mà không xét giả định có thể cho kết quả sai.

## 16. Khi tỷ lệ nhãn thay đổi giữa train và triển khai

Một hệ thống kiểm tra ảnh có thể có tỷ lệ lỗi train 1% nhưng ở một nhà máy mới là 3%. Tỷ lệ dương khác khiến prior đổi; điều này **không có nghĩa** chỉ cần đổi bias và mọi mô hình sẽ tự thích nghi.

Nếu giả định **label shift** đúng:

\[
p_{\mathrm{new}}(x\mid y)=p_{\mathrm{train}}(x\mid y)
\]

và mô hình dự đoán xác suất hậu nghiệm trên train đã được hiệu chuẩn, thì với phân loại nhị phân:

\[
\frac{P_{\mathrm{new}}(Y=1\mid x)}
{P_{\mathrm{new}}(Y=0\mid x)}
=
\frac{P_{\mathrm{train}}(Y=1\mid x)}
{P_{\mathrm{train}}(Y=0\mid x)}
\cdot
\frac{\pi_{\mathrm{new}}/(1-\pi_{\mathrm{new}})}
{\pi_{\mathrm{train}}/(1-\pi_{\mathrm{train}})}.
\]

Dạng logit:

\[
\boxed{
z_{\mathrm{new}}(x)
=z_{\mathrm{train}}(x)
+\operatorname{logit}(\pi_{\mathrm{new}})
-\operatorname{logit}(\pi_{\mathrm{train}})
}.
\]

Đây là **hiệu chỉnh prior sau khi mô hình đã học** trong điều kiện giả định cụ thể, khác với **khởi tạo bias trước huấn luyện**. Nếu cả điều kiện camera, âm thanh, đặc trưng văn bản hoặc quan hệ giữa \(X\) và \(Y\) thay đổi, giả định label shift có thể sai; cần đo hiệu năng và calibration trên dữ liệu mới.

Với softmax nhiều lớp, nếu các điều kiện tương tự được thỏa:

\[
z_{\mathrm{new},k}(x)
=z_{\mathrm{train},k}(x)
+\ln\pi_{\mathrm{new},k}
-\ln\pi_{\mathrm{train},k},
\]

rồi áp softmax. Các prior phải dương hoặc có xử lý số học phù hợp, và phải kiểm tra lớp mới/vắng lớp trước khi dùng hiệu chỉnh này.

**Nguyên tắc dữ liệu:** Prior để khởi tạo model ở đầu quá trình huấn luyện phải tính từ **train** theo protocol. Không dùng nhãn validation/test để đặt tham số đầu vào quá trình huấn luyện, vì điều đó đưa thông tin tập đánh giá vào mô hình.

## 17. Ví dụ thực nghiệm có kiểm soát

Giả định một tập phân loại sự kiện theo cửa sổ thời gian có:

- Train: 12.000 cửa sổ có nhãn, trong đó **240 dương** và 11.760 âm.
- Validation: 2.000 cửa sổ, trong đó **40 dương** và 1.960 âm.
- Test: 2.000 cửa sổ, trong đó **40 dương** và 1.960 âm.
- Các cửa sổ đã được chia theo thời gian/nguồn phù hợp để tránh rò rỉ; số liệu chỉ dùng làm **tình huống minh họa**, không phải kết quả một thí nghiệm đã chạy.

Prior train:

\[
\widehat p_{\mathrm{train}}=240/12\,000=0{,}02,\qquad
b_0=\ln\frac{240}{11\,760}\approx-3{,}89182.
\]

Với BCE không trọng số và kernel cuối bằng 0:

\[
L_{\mathrm{prior}}=H(0{,}02)\approx0{,}09804,
\quad
L_{\mathrm{zero\ bias}}=\ln 2\approx0{,}69315.
\]

Hai thí nghiệm so sánh cùng kiến trúc, cùng seed, split, optimizer, learning rate, batch size, số bước và loss; chỉ đổi bias đầu ra.

| Run | Kernel head | Bias ban đầu | Dự đoán hằng số ban đầu | Nội dung so sánh |
|---|---|---|---|---|
| A | 0 | \(0\) | \(0{,}5\) | Baseline khởi tạo thông thường |
| B | 0 | \(-3{,}89182\) | \(0{,}02\) | Khởi tạo theo prior train |
| C | Ngẫu nhiên nhỏ | \(-3{,}89182\) | Xấp xỉ \(0{,}02\), phụ thuộc đặc trưng | Tác động của gradient tới backbone bước đầu |

Nên theo dõi: train/validation BCE theo **bước cập nhật**, bias sau mỗi giai đoạn, gradient norm của head/backbone, PR-AUC, precision/recall ở các ngưỡng đã định, calibration và độ biến thiên giữa nhiều seed.

**Chưa có kết quả đo**, do đó không thể khẳng định run B hay C hội tụ nhanh hơn, có PR-AUC cao hơn hoặc tổng quát tốt hơn. Giả thuyết hợp lý là B bắt đầu từ loss của bộ dự đoán hằng số thấp hơn A; các lợi ích dài hạn phải được kiểm chứng.

## 18. Sai lầm thường gặp

1. **Dùng \(p=1\) thay cho \(p=0{,}01\)** vì nhầm phần trăm với xác suất: logit sẽ vô hạn hoặc không hợp lệ.
2. **Dùng log-prior cho sigmoid nhị phân:** \(b=\ln p\) không đúng, trừ các trường hợp xấp xỉ rất hiếm; công thức chính xác là \(\ln[p/(1-p)]\).
3. **Dùng log-odds từng lớp cho softmax:** với phân loại nhiều lớp loại trừ nhau, công thức đơn giản là \(b_k=\ln p_k\) cộng một hằng số chung.
4. **Dùng softmax cho đa nhãn:** softmax buộc tổng xác suất bằng 1, trái với việc nhiều nhãn có thể cùng xuất hiện.
5. **Đếm nhãn thiếu như âm:** làm prior thấp giả tạo, đặc biệt với dữ liệu âm thanh hoặc văn bản chỉ chú giải một phần.
6. **Dùng prior của test:** tạo leakage vì hyperparameter/khởi tạo đã nhìn vào phân phối nhãn của tập đánh giá.
7. **Nhầm tỷ lệ được oversample với tỷ lệ thực tế:** có thể làm output và calibration khác mục tiêu triển khai.
8. **Giữ kernel head bằng 0 nhưng mong backbone nhận gradient ngay bước đầu:** gradient về embedding từ head bằng 0 trong bước đó.
9. **Thêm sigmoid/softmax trước loss nhận logits:** có thể làm loss và gradient không phản ánh mô hình mong muốn.
10. **Xem loss ban đầu thấp là mô hình tốt:** bộ dự đoán hằng số có thể đạt loss thấp trên tập lệch lớp mà recall lớp dương vẫn 0.
11. **Giả định class weighting chỉ giúp tốc độ:** weighting thay đổi nghiệm của objective và có thể ảnh hưởng hiệu chuẩn xác suất.
12. **Bỏ qua đơn vị loss:** prevalence trên pixel khác prevalence trên ảnh; prevalence trên anchor khác tỷ lệ ảnh có vật thể.
13. **Bỏ qua độ lệch nguồn:** cùng tỷ lệ nhãn không đảm bảo hai miền có \(p(x\mid y)\) giống nhau.
14. **Không kiểm tra bản khởi tạo đã được gán:** các API của layer/model tùy biến có thể xây trọng số muộn; cần đọc lại bias và forward một batch.

## 19. Bài tập tự luyện tập

### Bài 1 — Bias nhị phân

Một bộ dữ liệu phân loại ảnh có 50 ảnh dương và 4.950 ảnh âm trong train.

1. Tính prior dương.
2. Tính bias thích hợp cho head một logit sigmoid với BCE không trọng số.
3. Nếu kernel cuối bằng 0, xác suất ban đầu và dự đoán với ngưỡng 0,5 là gì?

### Bài 2 — Phân loại nhiều lớp

Một bộ dữ liệu văn bản gồm ba lớp loại trừ nhau có tỷ lệ \([0{,}70,\;0{,}20,\;0{,}10]\). Viết vector bias softmax sao cho khi kernel bằng 0, xác suất đầu ra khớp prior. Giải thích vì sao cộng cùng một số vào cả ba bias không đổi xác suất.

### Bài 3 — Multi-label

Một hệ thống nhận dạng âm thanh dự đoán độc lập ba sự kiện với tỷ lệ dương trên nhãn hợp lệ lần lượt là \([0{,}01,\;0{,}25,\;0{,}50]\). Tính bias khởi tạo từng logit và giải thích vì sao không dùng softmax.

### Bài 4 — Weighted BCE

Tập train có tỷ lệ dương 2%. Dùng weighted BCE với \(w_+=4\), \(w_-=1\).

1. Tính bias theo prior không trọng số.
2. Tính xác suất hằng số tối ưu cho weighted BCE.
3. Nêu lý do hai giá trị khác nhau và điều phải kiểm tra nếu muốn dùng output như xác suất thực tế.

### Bài 5 — Không có mẫu dương

Một tác vụ phát hiện lỗi cực hiếm có 0 nhãn dương trong 1.000 mẫu train. Vì sao không thể tính logit prior trực tiếp? Nếu dùng làm trơn \(\alpha=1\), hãy tính \(\widetilde p\) và bias tương ứng. Việc làm trơn có đủ để huấn luyện model nhận diện lỗi không?

### Bài 6 — Kiểm tra mục tiêu và unit

Một mô hình segmentation có 2.000 ảnh, trong đó 500 ảnh chứa vật thể mục tiêu. Nhưng trong tổng 2.000.000 pixel hợp lệ của các mask train, chỉ 1.000 pixel dương. Head dự đoán **mỗi pixel** bằng một logit sigmoid với BCE trung bình theo pixel.

1. Nên khởi tạo bias theo tỷ lệ \(500/2.000\) hay \(1.000/2.000.000\)?
2. Tính bias xấp xỉ.
3. Vì sao số pixel lớn không đồng nghĩa có nhiều đối tượng độc lập?

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1:** \(p=50/(50+4.950)=0{,}01\); \(b=\ln(0{,}01/0{,}99)\approx-4{,}59512\). Khi kernel bằng 0, mọi mẫu có xác suất 0,01; ngưỡng 0,5 cho tất cả dự đoán âm. Điều này không có nghĩa model đã học phân biệt nhãn.

**Bài 2:** Một vector bias là \(b=[\ln0{,}70,\ln0{,}20,\ln0{,}10]\approx[-0{,}35667,-1{,}60944,-2{,}30259]\). Softmax chia từng \(e^{b_k}\) cho cùng tổng, nên thêm một hằng số vào mọi logit làm cả tử và mẫu nhân cùng \(e^c\), xác suất không đổi.

**Bài 3:** \(b=[\ln(0{,}01/0{,}99),\ln(0{,}25/0{,}75),\ln(0{,}5/0{,}5)]\approx[-4{,}59512,-1{,}09861,0]\). Các nhãn có thể cùng đúng nên sigmoid độc lập cho mỗi head phù hợp hơn softmax.

**Bài 4:** Bias không trọng số \(b=\ln(0{,}02/0{,}98)\approx-3{,}89182\). Theo weighted BCE:

\[
q_w^*=\frac{4(0{,}02)}{4(0{,}02)+(0{,}98)}
=\frac{0{,}08}{1{,}06}
\approx0{,}07547.
\]

Bias của objective có trọng số xấp xỉ \(\operatorname{logit}(0{,}07547)\approx-2{,}50553\). Weighted BCE làm thay đổi cân bằng gradient của lớp dương/âm; cần kiểm tra calibration trên validation đại diện cho môi trường triển khai nếu output được dùng như xác suất.

**Bài 5:** Với \(p=0\), \(\ln[p/(1-p)]=-\infty\). Làm trơn \(\alpha=1\): \(\widetilde p=1/(1.000+2)=1/1002\approx0{,}000998\); odds \(=1/1001\), nên bias \(=\ln(1/1001)\approx-6{,}90875\). Làm trơn chỉ tạo giá trị hữu hạn, không bổ sung ví dụ dương hay thông tin nhận diện lớp lỗi.

**Bài 6:** Vì loss có đơn vị pixel, dùng \(p=1.000/2.000.000=0{,}0005\), không dùng tỷ lệ ảnh chứa vật thể 25%. Bias \(\ln(0{,}0005/0{,}9995)\approx-7{,}60040\). Pixel cạnh nhau tương quan mạnh và nhiều pixel có thể thuộc cùng một vật thể, nên 2 triệu pixel không đại diện cho 2 triệu nguồn dương độc lập.

</details>

## 20. Bảng công thức ghi nhớ và quy trình đề xuất

| Tình huống | Xác suất nền cần tính | Bias gợi ý khi output kernel bằng 0 | Loss thường đi kèm |
|---|---|---|---|
| Nhị phân một logit | \(p=N_+/N_{\mathrm{valid}}\) | \(\ln[p/(1-p)]\) | BCE with logits |
| \(K\) lớp loại trừ nhau | \(p_k=N_k/N\), tổng bằng 1 | \(b_k=\ln p_k+c\) | Softmax cross-entropy từ logits |
| \(K\) nhãn độc lập | \(p_k=N_k^+/N_k^{\mathrm{valid}}\) | \(b_k=\ln[p_k/(1-p_k)]\) | BCE với logits trên nhãn hợp lệ |
| Nhị phân với trọng số lớp | \(p,w_+,w_-\) | \(\ln[p/(1-p)]+\ln[w_+/w_-]\) nếu muốn cực tiểu hằng số của weighted BCE | Weighted BCE |
| Nhãn biên 0 hoặc 1 | \(\widetilde p=(N_++\alpha)/(N+2\alpha)\) | \(\ln[\widetilde p/(1-\widetilde p)]\) | Cần giải quyết thiếu dữ liệu |
| Hồi quy tuyến tính tối ưu MSE | Trung bình mục tiêu train | Trung bình nhãn train | MSE |

Một quy trình triển khai có thể kiểm chứng:

1. Xác định **bài toán, đơn vị nhãn và loss** trước khi tính tỷ lệ.
2. Đếm nhãn **hợp lệ trên train**, giữ lại số dương, số âm, số lớp, nhóm nguồn và phân phối sau sampling.
3. Chọn công thức bias tương ứng với **sigmoid nhị phân, softmax đa lớp hoặc sigmoid đa nhãn**; xử lý lớp có tỷ lệ biên.
4. Tạo head với shape đúng; quyết định kernel cuối bằng 0 hay ngẫu nhiên nhỏ theo mục tiêu truyền gradient tới backbone.
5. Xác nhận forward ban đầu và loss từ **logits**, kiểm tra bias sau khi model đã build.
6. Nếu có **class weight, oversampling hay focal loss**, ghi rõ objective và không mặc định xác suất đầu ra đã hiệu chuẩn theo phân phối gốc.
7. Huấn luyện cùng seed và split, so sánh baseline trên **loss theo bước, gradient norm, precision/recall, PR-AUC và calibration**.
8. Đánh giá trên test độc lập, phân tích theo nhóm/nguồn và ghi nhận thay đổi prior trước khi triển khai.

Khởi tạo bias theo phân phối nhãn là một thao tác nhỏ nhưng có cơ sở toán học rõ ràng: nó đặt **mức dự đoán đầu tiên** của head gần với mục tiêu thống kê đã lựa chọn. Trong **AI_DEEP_LEARNING**, cần kết hợp thao tác này với dữ liệu có chất lượng, loss phù hợp, kiểm soát gradient và đánh giá lớp hiếm để kết luận một kiến trúc hoặc cách tối ưu thực sự có ích.

