# Calibration, Brier score và chất lượng xác suất dự đoán

## 1. Vì sao xác suất dự đoán cần được hiệu chỉnh?

Trong bài toán phân loại, mô hình thường trả về xác suất thay vì chỉ một nhãn. Ví dụ, một hệ thống phát hiện gian lận có thể dự đoán một giao dịch có xác suất gian lận là 0,8. Con số này không chỉ thể hiện mức độ tự tin của mô hình; nếu được diễn giải đúng, trong một nhóm lớn các giao dịch có dự báo gần 0,8, khoảng 80% trường hợp thực sự phải là gian lận.

Khả năng xác suất dự đoán phản ánh đúng tần suất xảy ra trong thực tế được gọi là **calibration** hay hiệu chỉnh xác suất.

Một mô hình có thể:

- Xếp hạng đúng phần lớn trường hợp rủi ro cao hơn trường hợp rủi ro thấp, nhưng xác suất 0,8 chỉ ứng với tỷ lệ xảy ra 0,55.
- Có xác suất được hiệu chỉnh tốt nhưng dự đoán gần như cùng một tỷ lệ cho mọi mẫu, nên không phân biệt được trường hợp nào rủi ro hơn.
- Có accuracy cao tại một ngưỡng phân loại nhưng xác suất dự đoán chưa đáng tin để tính chi phí kỳ vọng hoặc quyết định theo mức rủi ro.

Vì vậy, đánh giá xác suất cần xem cả calibration và khả năng phân biệt (*discrimination*). Brier score là một proper scoring rule thường dùng để đánh giá chất lượng xác suất. Tuy nhiên, một con số Brier đơn lẻ không cho biết mô hình kém vì hiệu chỉnh, vì khả năng phân biệt hay vì tỷ lệ nền của bài toán.

Trong mô-đun **AI_MACHINE_LEARNING**, calibration và Brier score bổ sung cho quá trình đánh giá mô hình: thay vì chỉ hỏi mô hình đoán đúng bao nhiêu nhãn, ta còn hỏi xác suất mà mô hình đưa ra có thể được dùng để ra quyết định hay không.

Sau bài học, bạn có thể:

- Định nghĩa calibration cho xác suất phân loại.
- Phân biệt calibration với discrimination, accuracy và threshold selection.
- Đọc và xây dựng reliability diagram.
- Tính Brier score cho phân loại nhị phân và đa lớp.
- Hiểu decomposition của Brier score thành reliability, resolution và uncertainty.
- So sánh Brier score với log loss và các chỉ số calibration khác.
- Hiệu chỉnh mô hình bằng Platt scaling, isotonic regression và temperature scaling.
- Tránh leakage khi huấn luyện calibrator.
- Đánh giá tác động của mất cân bằng lớp, thay đổi prevalence và drift.
- Dùng scikit-learn để so sánh xác suất trước và sau hiệu chỉnh.

## 2. Xác suất dự đoán và calibration

### 2.1. Xác suất dự đoán là gì?

Với phân loại nhị phân, đặt:

\[
Y\in\{0,1\}.
\]

Mô hình dự đoán:

\[
\hat p(x)=P(Y=1\mid X=x).
\]

Trong đó:

- \(Y=1\): sự kiện quan tâm xảy ra, chẳng hạn giao dịch gian lận.
- \(Y=0\): sự kiện không xảy ra.
- \(\hat p(x)\): xác suất mô hình dự đoán sự kiện xảy ra với mẫu có đặc trưng \(x\).

Một dự đoán \(\hat p=0,8\) có ý nghĩa xác suất nếu trong dài hạn, những trường hợp nhận dự báo quanh 0,8 có tần suất dương tính xấp xỉ 80%.

### 2.2. Định nghĩa calibration

Một mô hình được hiệu chỉnh hoàn hảo theo nghĩa tổng thể nếu:

\[
\boxed{
P(Y=1\mid \hat p(X)=p)=p
}
\]

với các giá trị \(p\) có xác suất xuất hiện.

Trong dữ liệu hữu hạn, rất hiếm khi có nhiều mẫu mang chính xác cùng một xác suất. Vì vậy, ta thường gom các dự báo vào những khoảng (*bins*) và so sánh:

- Xác suất dự đoán trung bình trong bin.
- Tỷ lệ dương tính thực tế trong bin.

Ví dụ:

| Khoảng xác suất dự đoán | Xác suất trung bình | Tỷ lệ dương tính thực tế |
| --- | ---: | ---: |
| 0,0–0,2 | 0,12 | 0,10 |
| 0,2–0,4 | 0,31 | 0,28 |
| 0,4–0,6 | 0,51 | 0,50 |
| 0,6–0,8 | 0,71 | 0,62 |
| 0,8–1,0 | 0,89 | 0,73 |

Mô hình trong ví dụ này có xu hướng dự đoán quá cao ở các bin xác suất lớn. Ví dụ, nhóm có xác suất trung bình 0,89 chỉ có tỷ lệ dương tính thực tế 0,73.

### 2.3. Calibration-in-the-large

Calibration-in-the-large kiểm tra xem mô hình có dự đoán xác suất trung bình phù hợp với tỷ lệ sự kiện thực tế hay không.

Một so sánh đơn giản là:

\[
\overline p=\frac{1}{n}\sum_{i=1}^{n}\hat p_i,
\qquad
\overline y=\frac{1}{n}\sum_{i=1}^{n}y_i.
\]

Nếu \(\overline p\) lớn hơn \(\overline y\), mô hình dự đoán tổng thể quá cao. Nếu nhỏ hơn, mô hình dự đoán tổng thể quá thấp.

Hai giá trị trung bình bằng nhau chưa chứng minh calibration tốt ở mọi vùng xác suất. Mô hình có thể dự đoán quá cao ở nhóm này và quá thấp ở nhóm khác, khiến sai lệch tổng thể triệt tiêu nhau.

### 2.4. Calibration intercept và slope

Một cách đánh giá chi tiết hơn dùng hồi quy logistic trên logit của xác suất dự đoán:

\[
logit(p)=\log\frac{p}{1-p}.
\]

Mô hình kiểm tra calibration có dạng:

\[
\boxed{
logit(P(Y=1))
=
a+b\cdot logit(\hat p)
}
\]

Lý tưởng:

\[
a=0,\qquad b=1.
\]

Diễn giải thường dùng:

- Intercept \(a\) khác 0 gợi ý sai lệch tổng thể về mức xác suất.
- Slope \(b<1\) thường cho thấy dự báo quá cực đoan: xác suất cao quá cao và xác suất thấp quá thấp.
- Slope \(b>1\) thường cho thấy dự báo chưa đủ phân tán hoặc quá dè dặt.

Khi báo cáo calibration-in-the-large, một quy ước phổ biến là fit intercept với slope cố định bằng 1. Khi báo cáo calibration slope, fit cả intercept và slope. Cần ghi rõ phương pháp vì hai đại lượng không hoàn toàn giống nhau.

Các hệ số này là phép chẩn đoán trên tập đánh giá; không nên dùng test để liên tục hiệu chỉnh mô hình rồi vẫn báo cáo test như một đánh giá độc lập.

## 3. Calibration khác gì discrimination?

### 3.1. Discrimination là khả năng xếp hạng

Discrimination đo khả năng mô hình cho xác suất cao hơn đối với mẫu dương tính so với mẫu âm tính.

Các metric thường dùng:

- ROC-AUC.
- PR-AUC hoặc average precision.
- C-index trong một số bài toán thời gian đến sự kiện.

Một mô hình có discrimination tốt có thể xếp hạng mẫu rủi ro cao lên trước. Nhưng thứ hạng tốt không đảm bảo con số xác suất là chính xác.

### 3.2. Ví dụ mô hình xếp hạng tốt nhưng chưa calibrated

Giả sử mô hình A dự đoán:

| Mẫu | Nhãn thật | Xác suất mô hình A |
| --- | ---: | ---: |
| 1 | 1 | 0,95 |
| 2 | 1 | 0,85 |
| 3 | 0 | 0,70 |
| 4 | 0 | 0,60 |

Mô hình xếp hai mẫu dương tính cao hơn hai mẫu âm tính, nên có khả năng phân biệt tốt trên ví dụ này. Tuy nhiên, các xác suất có thể đang quá cao so với tần suất thực tế.

Nếu biến đổi xác suất bằng một hàm đơn điệu tăng, thứ hạng có thể được giữ nguyên nhưng độ lớn xác suất thay đổi. Calibration có thể được cải thiện mà ROC-AUC gần như không đổi.

### 3.3. Mô hình calibrated nhưng discrimination kém

Một mô hình đơn giản luôn dự đoán tỷ lệ dương tính của quần thể:

\[
\hat p(x)=\pi=P(Y=1).
\]

Nếu tỷ lệ nền ổn định, mô hình này có thể calibrated tổng thể. Nhưng vì mọi mẫu nhận cùng một xác suất, mô hình không phân biệt được mẫu rủi ro cao và thấp. ROC-AUC của dự báo hằng thường là 0,5 trong trường hợp có cả hai lớp.

Do đó:

- Calibration tốt không đồng nghĩa mô hình có ích để xếp hạng.
- Discrimination tốt không đồng nghĩa xác suất có thể dùng trực tiếp để tính rủi ro.
- Cần đánh giá cả hai nếu quyết định phụ thuộc vào thứ tự và độ lớn xác suất.

### 3.4. Accuracy và threshold không đo calibration

Accuracy cần chọn một ngưỡng, thường là 0,5:

\[
\hat y=\mathbb{1}(\hat p\geq0,5).
\]

Hai mô hình có thể tạo ra cùng nhãn dự đoán ở ngưỡng 0,5 nhưng xác suất rất khác nhau. Ví dụ 0,51 và 0,99 đều chuyển thành nhãn dương tính, nhưng mức độ tin cậy rất khác.

Nếu quyết định dựa trên chi phí kỳ vọng, xác suất cần đáng tin ngay cả khi nhãn cuối cùng không thay đổi.

Threshold selection là bước quyết định hành động từ xác suất và chi phí. Calibration là đánh giá hoặc hiệu chỉnh chính xác của xác suất. Hai việc có liên quan nhưng không thay thế nhau.

## 4. Reliability diagram

### 4.1. Cách xây dựng

Reliability diagram, còn gọi là calibration plot, chia xác suất dự đoán thành các bin.

Với bin \(B_k\):

\[
conf_k=
\frac{1}{|B_k|}
\sum_{i\in B_k}\hat p_i
\]

và:

\[
freq_k=
\frac{1}{|B_k|}
\sum_{i\in B_k}y_i.
\]

Trên biểu đồ:

- Trục hoành: xác suất dự đoán trung bình \(conf_k\).
- Trục tung: tỷ lệ sự kiện quan sát \(freq_k\).
- Đường chéo \(y=x\): calibration lý tưởng.

Điểm nằm trên đường chéo nghĩa là tần suất thực tế cao hơn xác suất dự đoán, mô hình đang dự đoán thấp ở vùng đó. Điểm nằm dưới đường chéo nghĩa là mô hình đang dự đoán cao.

### 4.2. Chọn cách chia bin

Hai chiến lược thường gặp:

**Equal-width bins:** mỗi bin có cùng độ rộng xác suất, ví dụ 0,0–0,1; 0,1–0,2; ...

- Dễ diễn giải.
- Một số bin có thể rất ít mẫu nếu dự báo tập trung ở một vùng.
- Các bin trống hoặc quá ít mẫu làm biểu đồ không ổn định.

**Equal-frequency bins:** mỗi bin có số mẫu gần tương đương.

- Mỗi điểm trên biểu đồ thường có lượng dữ liệu tương tự.
- Độ rộng xác suất giữa các bin có thể khác nhau.
- Dễ bỏ qua cấu trúc ở vùng xác suất hiếm nếu số bin ít.

Không có số bin tối ưu cho mọi dữ liệu. Nên báo cáo số mẫu trong mỗi bin và thử kiểm tra độ nhạy với cách chia khác nhau.

### 4.3. Đường cong có độ bất định

Một bin chứa 10 mẫu có tỷ lệ dương tính 0,8 không đáng tin như bin chứa 10.000 mẫu có cùng tỷ lệ. Có thể bổ sung:

- Số lượng mẫu mỗi bin.
- Khoảng tin cậy cho tỷ lệ dương tính.
- Bootstrap theo đơn vị lấy mẫu độc lập.
- Biểu đồ phân bố xác suất dự đoán (*histogram*).

Với dữ liệu nhóm hoặc chuỗi thời gian, bootstrap và chia tập cần giữ cấu trúc nhóm/thời gian. Bootstrap từng hàng độc lập có thể đánh giá thấp độ bất định nếu các mẫu tương quan.

### 4.4. Reliability diagram không phải bằng chứng hoàn hảo

Biểu đồ phụ thuộc vào cách chia bin. Một mô hình có thể trông calibrated với 5 bin nhưng bộc lộ sai lệch khi dùng 20 bin. Ngược lại, quá nhiều bin tạo ra các điểm rất nhiễu.

Nên xem reliability diagram cùng với Brier score, log loss, calibration intercept/slope và quy mô mẫu.

## 5. Brier score

### 5.1. Công thức nhị phân

Với nhãn nhị phân \(y_i\in\{0,1\}\) và xác suất dự đoán \(p_i\), Brier score là:

\[
\boxed{
BS=
\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)^2
}
\]

Brier score càng thấp càng tốt:

- \(BS=0\): mọi xác suất đều dự đoán hoàn hảo.
- Giá trị lớn hơn: xác suất càng xa kết quả quan sát.
- Với định nghĩa nhị phân ở trên, Brier score nằm trong khoảng 0 đến 1.

Một dự báo 0,9 cho sự kiện xảy ra có loss:

\[
(0,9-1)^2=0,01.
\]

Một dự báo 0,9 cho sự kiện không xảy ra có loss:

\[
(0,9-0)^2=0,81.
\]

Brier score phạt mạnh việc đưa xác suất cao cho một sự kiện không xảy ra.

### 5.2. Ví dụ tính tay

Giả sử:

\[
y=[1,0,1,0]
\]

và:

\[
p=[0,8,\ 0,3,\ 0,6,\ 0,2].
\]

Bình phương sai số:

\[
[(0,8-1)^2,\ (0,3-0)^2,\ (0,6-1)^2,\ (0,2-0)^2]
\]

\[
=[0,04,\ 0,09,\ 0,16,\ 0,04].
\]

Do đó:

\[
BS=\frac{0,04+0,09+0,16+0,04}{4}
=0,0825.
\]

Đây là Brier score của bốn dự báo trong ví dụ.

### 5.3. Brier score là proper scoring rule

Một scoring rule là proper nếu kỳ vọng điểm số được tối ưu khi người dự báo đưa ra phân phối xác suất thật mà họ tin tưởng.

Brier score là strictly proper scoring rule cho xác suất nhị phân: nếu xác suất thật là \(p\), kỳ vọng squared error được tối thiểu hóa khi dự báo đúng \(p\).

Điều này tạo động lực để mô hình báo xác suất trung thực thay vì chỉ tối ưu nhãn sau threshold.

### 5.4. Brier score không chỉ đo calibration

Brier score phản ánh nhiều khía cạnh của dự báo xác suất, gồm calibration và khả năng phân biệt các tình huống có nguy cơ khác nhau. Một mô hình có Brier score tốt hơn chưa chắc chỉ vì calibration tốt hơn.

Tỷ lệ sự kiện nền cũng ảnh hưởng đến giá trị Brier. Vì vậy, khi so sánh mô hình giữa các quần thể có prevalence khác nhau, cần thận trọng.

### 5.5. Brier score và baseline

Một baseline đơn giản là luôn dự đoán tỷ lệ dương tính trong training data:

\[
p_{ref}=\overline y_{train}.
\]

Có thể tính Brier score của mô hình và baseline trên cùng test set. Một Brier skill score có dạng:

\[
\boxed{
BSS=1-\frac{BS_{model}}{BS_{reference}}
}
\]

- BSS lớn hơn 0: mô hình tốt hơn reference theo Brier score.
- BSS bằng 0: ngang reference.
- BSS nhỏ hơn 0: kém hơn reference.

Reference phải được định nghĩa rõ. Dùng tỷ lệ prevalence của test để tạo baseline có thể dùng trong mô tả hậu nghiệm, nhưng nếu mục tiêu là mô phỏng dự báo thực tế, baseline nên chỉ dùng thông tin có sẵn trước thời điểm test, chẳng hạn prevalence của train.

## 6. Decomposition của Brier score

### 6.1. Ba thành phần

Trong dạng phân rã cổ điển cho các nhóm dự báo hoặc bins, Brier score có thể được viết:

\[
\boxed{
BS=Reliability-Resolution+Uncertainty
}
\]

Trong đó:

- **Reliability:** mức sai lệch giữa xác suất dự đoán trung bình và tần suất thực tế trong từng nhóm. Càng thấp càng tốt.
- **Resolution:** khả năng tạo ra các nhóm có tần suất sự kiện khác nhau so với tỷ lệ nền. Càng cao càng tốt.
- **Uncertainty:** bất định nền của sự kiện, phụ thuộc prevalence của tập đánh giá.

Với \(K\) nhóm, đặt:

- \(n_k\): số mẫu trong nhóm \(k\).
- \(\bar p_k\): xác suất dự đoán trung bình của nhóm.
- \(\bar y_k\): tỷ lệ sự kiện quan sát của nhóm.
- \(\bar y\): tỷ lệ sự kiện toàn bộ.

Ta có:

\[
Reliability=
\sum_{k=1}^{K}
\frac{n_k}{n}(\bar p_k-\bar y_k)^2
\]

\[
Resolution=
\sum_{k=1}^{K}
\frac{n_k}{n}(\bar y_k-\bar y)^2
\]

\[
Uncertainty=\bar y(1-\bar y).
\]

Với cách nhóm dự báo này, decomposition cho biết Brier score bị ảnh hưởng bởi cả sai lệch calibration, khả năng phân tách nhóm và tỷ lệ nền.

### 6.2. Diễn giải

Một mô hình tốt thường có:

- Reliability thấp: xác suất trung bình trong nhóm gần tần suất thực tế.
- Resolution cao: các nhóm dự báo có tần suất sự kiện khác nhau rõ ràng so với prevalence.
- Uncertainty là đặc điểm của tập dữ liệu, không phải thứ mô hình có thể tự giảm bằng cách thay đổi dự báo.

Mô hình luôn dự đoán prevalence có thể có reliability tốt nhưng resolution bằng hoặc gần 0. Nó không tạo ra nhóm rủi ro khác nhau.

### 6.3. Decomposition theo bins là xấp xỉ khi xác suất liên tục

Công thức trên là phân rã chính xác cho các dự báo đã được gom thành những mức xác suất rời rạc. Nếu ta gom các xác suất liên tục thành bins rồi thay mọi dự báo trong bin bằng xác suất trung bình của bin, decomposition áp dụng cho dự báo đã gom đó; nó chỉ xấp xỉ Brier score của các xác suất ban đầu và không thể hiện đầy đủ độ phân tán xác suất bên trong từng bin.

Vì vậy, cần nêu rõ cách chia bin và không xem các thành phần ước lượng từ ít mẫu là chân lý chính xác.

## 7. Brier score và log loss

### 7.1. Log loss nhị phân

Log loss:

\[
\boxed{
LL=
-\frac{1}{n}\sum_{i=1}^{n}
\left[
y_i\log p_i+(1-y_i)\log(1-p_i)
\right]
}
\]

Log loss cũng là strictly proper scoring rule. Nó phạt rất nặng dự báo tự tin nhưng sai. Khi \(p\) tiến gần 0 hoặc 1 mà nhãn ngược lại, loss tăng mạnh.

### 7.2. So sánh

| Đặc điểm | Brier score | Log loss |
| --- | --- | --- |
| Công thức | Bình phương sai số xác suất | Negative log likelihood |
| Proper scoring rule | Có | Có |
| Phạt dự báo tự tin sai | Có, nhưng hữu hạn | Rất mạnh khi xác suất tiến sát 0 hoặc 1 |
| Dễ diễn giải | Bình phương sai số xác suất trung bình | Độ bất ngờ theo log |
| Khoảng giá trị | 0–1 trong nhị phân | Từ 0 đến không giới hạn |
| Thành phần calibration/discrimination | Có thể phân rã theo dạng reliability-resolution-uncertainty | Không có decomposition cổ điển tương tự đơn giản |

Nên báo cáo cả hai khi dự báo xác suất quan trọng. Nếu mô hình có một số dự báo cực đoan sai, log loss có thể bộc lộ vấn đề rõ hơn.

### 7.3. ECE và MCE

Expected Calibration Error (ECE) thường được tính từ các bins:

\[
ECE=
\sum_{k=1}^{K}
\frac{n_k}{n}
|\bar p_k-\bar y_k|.
\]

Maximum Calibration Error (MCE) lấy sai lệch lớn nhất giữa các bins:

\[
MCE=\max_k|\bar p_k-\bar y_k|.
\]

Các chỉ số này dễ diễn giải nhưng phụ thuộc mạnh vào cách chia bin và không phải proper scoring rules. Một mô hình có thể tối ưu ECE theo một cách chia bin nhưng không cải thiện chất lượng xác suất tổng thể. Nên dùng chúng như chỉ số bổ sung, không thay thế Brier score hoặc log loss.

## 8. Calibration cho phân loại đa lớp

### 8.1. Xác suất nhiều lớp

Với \(C\) lớp, mô hình dự đoán vector:

\[
\mathbf p_i=(p_{i1},p_{i2},\ldots,p_{iC})
\]

thỏa mãn:

\[
p_{ic}\geq0,\qquad \sum_{c=1}^{C}p_{ic}=1.
\]

Nhãn thật được biểu diễn one-hot:

\[
y_{ic}=
\begin{cases}
1,&\text{mẫu }i\text{ thuộc lớp }c,\\
0,&\text{ngược lại}.
\end{cases}
\]

### 8.2. Multiclass Brier score

Một quy ước phổ biến là:

\[
\boxed{
BS_{multi}
=
\frac{1}{n}
\sum_{i=1}^{n}
\sum_{c=1}^{C}(p_{ic}-y_{ic})^2
}
\]

Với quy ước tổng trên lớp như trên, giá trị tối đa có thể đến 2. Một số tài liệu chia thêm cho số lớp hoặc hệ số 2, nên cần ghi rõ convention khi so sánh.

### 8.3. Top-label calibration

Top-label calibration chỉ xét lớp có xác suất cao nhất:

\[
\hat c_i=\arg\max_c p_{ic},
\qquad
conf_i=\max_c p_{ic}.
\]

Một mô hình top-label calibrated nếu trong các mẫu có confidence khoảng 0,8, tỷ lệ dự đoán lớp đúng xấp xỉ 80%.

Điều này hữu ích khi giao diện chỉ hiển thị nhãn dự đoán và confidence. Nhưng nó không bảo đảm từng xác suất lớp \(p_{ic}\) được hiệu chỉnh tốt.

### 8.4. Classwise calibration và full-vector calibration

- **Classwise calibration:** với từng lớp \(c\), xác suất \(p_{ic}\) cần phù hợp với tần suất mẫu thuộc lớp \(c\).
- **Top-label calibration:** chỉ kiểm tra confidence của lớp được dự đoán cao nhất.
- **Full-vector calibration:** kiểm tra cấu trúc xác suất chung của toàn bộ vector.

Một mô hình có top-label calibration tốt vẫn có thể phân bổ xác suất giữa các lớp còn lại không chính xác. Cần chọn phép đánh giá theo cách xác suất được dùng trong ứng dụng.

## 9. Các phương pháp hiệu chỉnh xác suất

### 9.1. Hiệu chỉnh sau khi huấn luyện

Calibration thường được thực hiện sau khi mô hình phân loại cơ sở đã được huấn luyện:

1. Huấn luyện classifier.
2. Tạo dự báo trên dữ liệu calibration độc lập hoặc dự báo out-of-fold.
3. Fit một hàm ánh xạ từ score/probability sang xác suất đã hiệu chỉnh.
4. Đánh giá trên test chưa được dùng để fit classifier, calibrator hay chọn phương pháp.

Không được fit calibrator trên chính dự báo in-sample của mô hình đã ghi nhớ train rồi kỳ vọng kết quả đại diện cho dữ liệu mới.

### 9.2. Platt scaling / sigmoid calibration

Platt scaling fit một hàm sigmoid trên score của mô hình:

\[
\boxed{
p_{cal}(s)=\frac{1}{1+\exp(As+B)}
}
\]

Dấu của \(A\) và \(B\) phụ thuộc quy ước score. Tham số được học bằng logistic loss trên tập calibration.

Ưu điểm:

- Chỉ cần ít tham số.
- Tương đối ổn định khi dữ liệu calibration vừa hoặc nhỏ.
- Ánh xạ đơn điệu theo score nếu hệ số có hướng phù hợp.
- Thường giữ thứ hạng dự báo.

Hạn chế:

- Giả định quan hệ hiệu chỉnh có dạng sigmoid.
- Không linh hoạt bằng phương pháp phi tham số nếu đường calibration rất cong.

### 9.3. Isotonic regression

Isotonic regression học một hàm không giảm từ score hoặc xác suất ban đầu sang xác suất quan sát.

Ưu điểm:

- Linh hoạt, không yêu cầu dạng sigmoid.
- Có thể hiệu chỉnh những quan hệ phi tuyến đơn điệu.

Hạn chế:

- Cần nhiều dữ liệu calibration hơn.
- Có thể overfit khi tập calibration nhỏ.
- Có thể tạo nhiều xác suất bằng nhau, khiến một số mẫu trước đó có thứ hạng khác nhau trở thành ties.

Isotonic thường đáng thử khi có đủ dữ liệu calibration và biểu đồ reliability cho thấy sai lệch phi tuyến.

### 9.4. Temperature scaling

Temperature scaling thường áp dụng cho logits \(\mathbf z\) của mô hình phân loại đa lớp:

\[
\boxed{
p_c=
\frac{\exp(z_c/T)}
{\sum_j\exp(z_j/T)}
}
\]

Trong đó \(T>0\) là temperature được học trên tập calibration.

- \(T>1\): phân phối mềm hơn, xác suất bớt cực đoan.
- \(T<1\): phân phối sắc hơn, xác suất cực đoan hơn.
- \(T=1\): giữ nguyên softmax ban đầu.

Vì cùng chia logits cho một số dương, thứ tự logits trong một mẫu không đổi. Do đó lớp có xác suất cao nhất thường được giữ nguyên, trong khi độ tự tin được điều chỉnh.

Temperature scaling đơn giản và hiệu quả trong nhiều mạng neural, nhưng một temperature duy nhất không sửa được mọi sai lệch theo từng lớp hoặc từng vùng đặc trưng.

### 9.5. Chọn phương pháp nào?

| Tình huống | Phương pháp có thể thử |
| --- | --- |
| Tập calibration vừa hoặc nhỏ, muốn ánh xạ đơn giản | Sigmoid/Platt |
| Có nhiều dữ liệu calibration, sai lệch đơn điệu phi tuyến | Isotonic |
| Mô hình neural đa lớp có logits | Temperature scaling |
| Sai lệch khác nhau mạnh theo lớp | Cân nhắc phương pháp đa lớp/classwise và đánh giá riêng từng lớp |

Không có phương pháp nào luôn thắng. Chọn bằng validation hoặc calibration protocol riêng, sau đó đánh giá cuối cùng trên test độc lập.

## 10. Calibration, mất cân bằng lớp và thay đổi prevalence

### 10.1. Tỷ lệ nền ảnh hưởng xác suất

Giả sử chỉ 1% giao dịch trong môi trường triển khai là gian lận. Một mô hình được huấn luyện trên tập cân bằng 50% gian lận và 50% hợp lệ có thể học score hữu ích nhưng xác suất đầu ra không phản ánh prevalence 1% nếu không điều chỉnh phù hợp.

Một số cách lấy mẫu, oversampling, undersampling hoặc class weighting làm thay đổi phân phối nhãn mà mô hình nhìn thấy trong huấn luyện.

### 10.2. Calibration phải phản ánh môi trường sử dụng

Nếu xác suất sẽ được dùng để ra quyết định trên một quần thể có prevalence cụ thể, tập calibration nên đại diện cho quần thể đó hoặc có cơ chế hiệu chỉnh prior rõ ràng.

Cần lưu ý:

- Calibration trên tập cân bằng có thể không chuyển trực tiếp sang môi trường có prevalence thấp.
- Class weighting có thể thay đổi cách diễn giải xác suất.
- Khi prevalence thay đổi theo thời gian, calibration có thể suy giảm.
- Một bộ calibration cũ không đảm bảo phù hợp mãi với môi trường mới.

### 10.3. Prior probability shift

Trong trường hợp phân phối đặc trưng có điều kiện theo lớp giữ nguyên nhưng prior class thay đổi (*label shift*), có thể điều chỉnh odds theo tỷ lệ prior mới và prior lúc huấn luyện:

\[
Odds_{new}
=
Odds_{old}
\cdot
\frac{\pi_{new}/(1-\pi_{new})}
{\pi_{old}/(1-\pi_{old})}.
\]

Công thức này dựa trên giả định label shift. Nếu \(P(X\mid Y)\) cũng thay đổi, phép hiệu chỉnh prior đơn giản có thể sai.

Không nên dùng công thức này chỉ vì prevalence quan sát được thay đổi; trước hết cần kiểm tra giả định và dữ liệu.

## 11. Quy trình đánh giá và hiệu chỉnh không leakage

### 11.1. Ba vai trò dữ liệu

Một quy trình rõ ràng có thể dùng:

- **Train:** huấn luyện classifier.
- **Calibration/validation:** fit calibrator và chọn phương pháp hiệu chỉnh.
- **Test:** đánh giá cuối cùng sau khi đã khóa classifier, calibrator và quy trình.

Nếu dữ liệu hạn chế, có thể dùng cross-validation để tạo dự báo out-of-fold cho calibration. Từng mẫu dùng để fit calibrator phải có dự báo từ mô hình không được huấn luyện trên chính mẫu đó.

### 11.2. Trình tự thực hiện

1. Chia dữ liệu theo mục tiêu triển khai: ngẫu nhiên có phân tầng, theo nhóm hoặc theo thời gian.
2. Huấn luyện mô hình cơ sở trên train.
3. Tạo score/probability out-of-fold hoặc dùng tập calibration độc lập.
4. Fit sigmoid, isotonic hoặc temperature scaling trên calibration data.
5. Giữ nguyên test cho đánh giá cuối.
6. So sánh Brier score, log loss, ROC-AUC/PR-AUC và reliability diagram.
7. Kiểm tra calibration theo nhóm và lớp.
8. Nếu chọn lại phương pháp, chỉ dùng validation; không điều chỉnh theo test.

### 11.3. Cross-validation calibration

Cross-validation giúp sử dụng dữ liệu hiệu quả hơn khi không có tập calibration lớn. Trong scikit-learn, CalibratedClassifierCV có thể huấn luyện estimator qua các fold và học ánh xạ calibration từ các dự báo held-out.

Cần kiểm tra cách chia fold:

- Với dữ liệu IID, có thể dùng stratified folds.
- Với nhiều bản ghi của cùng cá thể, cần group-aware split.
- Với chuỗi thời gian, cần split theo thời gian và tránh để tương lai lọt vào train của fold trước.
- Với dữ liệu phụ thuộc theo phiên, không để các bản ghi của cùng phiên xuất hiện đồng thời ở train và calibration fold nếu điều đó gây leakage.

### 11.4. Calibration set cần đủ mẫu dương tính

Nếu sự kiện hiếm, một tập calibration có 100 mẫu tổng nhưng chỉ có một dương tính không đủ để ước lượng đường calibration ổn định.

Cần theo dõi:

- Số dương tính và âm tính.
- Số mẫu mỗi bin.
- Số mẫu theo nhóm quan trọng.
- Khoảng tin cậy của tỷ lệ thực tế.
- Mức độ ổn định qua nhiều lần chia dữ liệu.

Không nên chọn isotonic chỉ vì nó linh hoạt nếu dữ liệu calibration quá ít.

## 12. Ví dụ Python với scikit-learn

Ví dụ sau tạo một bộ phân loại nhị phân, fit calibration bằng cross-validation trên train và so sánh xác suất trước/sau hiệu chỉnh trên test. Test không tham gia fit classifier hoặc calibrator.

~~~python
import numpy as np
import matplotlib.pyplot as plt

from sklearn.calibration import (
    CalibratedClassifierCV,
    calibration_curve,
)
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    brier_score_loss,
    log_loss,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

# Tạo dữ liệu nhị phân có mất cân bằng lớp vừa phải.
X, y = make_classification(
    n_samples=6000,
    n_features=20,
    n_informative=8,
    n_redundant=5,
    weights=[0.8, 0.2],
    class_sep=0.8,
    random_state=17,
)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    stratify=y,
    random_state=23,
)

base_model = RandomForestClassifier(
    n_estimators=300,
    min_samples_leaf=5,
    random_state=31,
)

# Xác suất gốc.
base_model.fit(X_train, y_train)
p_raw = base_model.predict_proba(X_test)[:, 1]

# Sigmoid calibration: CV chỉ dùng phần train.
calibrated_model = CalibratedClassifierCV(
    estimator=RandomForestClassifier(
        n_estimators=300,
        min_samples_leaf=5,
        random_state=31,
    ),
    method="sigmoid",
    cv=5,
    ensemble=False,
)
calibrated_model.fit(X_train, y_train)
p_cal = calibrated_model.predict_proba(X_test)[:, 1]

def report_scores(name, probabilities):
    print(
        name,
        "Brier =", round(
            brier_score_loss(y_test, probabilities), 4
        ),
        "Log loss =", round(
            log_loss(y_test, probabilities), 4
        ),
        "ROC-AUC =", round(
            roc_auc_score(y_test, probabilities), 4
        ),
    )

report_scores("Raw", p_raw)
report_scores("Calibrated", p_cal)

# Reliability diagrams trên cùng test set.
for name, probabilities in [
    ("Raw", p_raw),
    ("Calibrated", p_cal),
]:
    observed, predicted = calibration_curve(
        y_test,
        probabilities,
        n_bins=10,
        strategy="quantile",
    )
    plt.plot(predicted, observed, marker="o", label=name)

plt.plot([0, 1], [0, 1], linestyle="--", label="Perfect calibration")
plt.xlabel("Mean predicted probability")
plt.ylabel("Observed positive fraction")
plt.legend()
plt.tight_layout()
plt.show()
~~~

### 12.1. Cách đọc kết quả

- Brier score thấp hơn cho thấy squared error của xác suất tốt hơn trên test.
- Log loss thấp hơn cho thấy dự báo xác suất tốt hơn theo log scoring rule.
- ROC-AUC gần như không đổi sau sigmoid calibration là điều có thể xảy ra vì ánh xạ sigmoid đơn điệu thường giữ thứ hạng.
- Reliability diagram gần đường chéo hơn gợi ý calibration tốt hơn.
- Không kết luận chỉ từ một metric; cần xem cả discrimination và calibration.

### 12.2. Thử isotonic

Có thể đổi:

~~~python
method="sigmoid"
~~~

thành:

~~~python
method="isotonic"
~~~

trong CalibratedClassifierCV. Isotonic linh hoạt hơn nhưng cần nhiều dữ liệu calibration. Hãy so sánh trên cùng validation protocol và giữ test độc lập.

### 12.3. Lưu ý phiên bản thư viện

Ví dụ dùng tham số estimator của CalibratedClassifierCV trong scikit-learn hiện đại. Một số phiên bản cũ dùng tên base_estimator. Hãy đối chiếu API của phiên bản đang cài trước khi chạy.

Với ensemble=False, cross-validation tạo dự báo out-of-fold để fit calibrator, sau đó estimator cơ sở được fit lại trên toàn bộ training data. Điều này giúp so sánh với base_model đã fit trên cùng training data mà không dùng dự báo in-sample để fit calibrator.

Ví dụ minh họa dùng dữ liệu IID. Với dữ liệu theo nhóm hoặc thời gian, thay cách chia ngẫu nhiên bằng split phù hợp; không dùng cross-validation ngẫu nhiên nếu nó cho phép thông tin tương lai hoặc cùng cá thể lọt qua các fold.

## 13. Đánh giá calibration theo nhóm và theo thời gian

### 13.1. Calibration tổng thể có thể che giấu sai lệch nhóm

Một mô hình có thể calibrated trên toàn bộ test nhưng dự đoán quá cao cho nhóm A và quá thấp cho nhóm B.

Nên đánh giá riêng theo:

- Nhóm tuổi hoặc khu vực nếu phù hợp và được phép sử dụng.
- Nguồn dữ liệu.
- Thiết bị hoặc phiên.
- Nhóm khách hàng.
- Lớp mục tiêu.
- Khoảng thời gian.

Khi chia nhỏ, số mẫu giảm và khoảng tin cậy rộng hơn. Cần báo cáo số lượng và độ bất định cùng metric.

### 13.2. Calibration drift

Sau triển khai, phân phối dữ liệu và tỷ lệ sự kiện có thể thay đổi. Khi đó xác suất từng calibrated trong quá khứ có thể trở nên sai lệch.

Dấu hiệu:

- Prevalence thay đổi.
- Brier score hoặc log loss tăng.
- Reliability diagram lệch khỏi đường chéo.
- Calibration intercept thay đổi.
- Một số nhóm có sai lệch tăng nhanh.

Nên giám sát theo cửa sổ thời gian và chỉ hiệu chỉnh lại bằng nhãn đã được xác nhận. Không fit lại calibrator từ nhãn chưa hoàn tất hoặc dự đoán tự sinh.

### 13.3. Calibration và quyết định nghiệp vụ

Nếu chi phí false positive là \(C_{FP}\), false negative là \(C_{FN}\), xác suất calibrated giúp tính chi phí kỳ vọng của hành động.

Ví dụ, nếu hành động can thiệp có chi phí \(C_A\), còn không can thiệp có tổn thất kỳ vọng \(pC_{FN}\), có thể chọn hành động dựa trên so sánh chi phí. Ngưỡng quyết định phải xuất phát từ chi phí và ràng buộc, không mặc định luôn là 0,5.

Calibration tốt làm xác suất hữu ích hơn cho quyết định theo chi phí, nhưng vẫn cần kiểm tra tác động của hành động và các ràng buộc vận hành.

## 14. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng accuracy để đánh giá xác suất | Accuracy bỏ qua độ lớn xác suất | Báo cáo Brier, log loss và calibration plot |
| Đồng nhất calibration với ROC-AUC | Một metric đo xác suất, metric kia đo xếp hạng | Đánh giá cả hai |
| Cho rằng Brier thấp đồng nghĩa calibration tốt | Brier còn phản ánh resolution và uncertainty | Xem decomposition và reliability diagram |
| Dùng cùng dữ liệu để fit classifier và calibrator | Dự báo in-sample quá lạc quan | Dùng calibration set hoặc out-of-fold predictions |
| Fit calibrator trên test | Làm test mất tính độc lập | Chọn phương pháp bằng validation |
| Dùng isotonic khi quá ít mẫu | Dễ overfit | Thử sigmoid và xem số mẫu dương tính |
| Dùng calibration set cân bằng cho môi trường lệch lớp | Xác suất có thể không khớp prevalence triển khai | Dùng dữ liệu đại diện hoặc hiệu chỉnh prior có giả định rõ |
| Chỉ xem calibration tổng thể | Có thể che giấu sai lệch theo nhóm | Đánh giá theo nhóm và theo thời gian |
| Dùng quá nhiều bins | Mỗi bin ít mẫu, biểu đồ nhiễu | Xem số mẫu/bin, thử equal-width và quantile bins |
| Xem ECE là proper scoring rule | ECE phụ thuộc cách chia bin | Dùng như chỉ số bổ sung |
| Nhầm xác suất 0,8 với confidence không cần kiểm chứng | Confidence chưa chắc calibrated | So sánh tần suất thực tế trong nhóm dự báo |
| Không theo dõi drift | Calibration có thể suy giảm sau triển khai | Giám sát Brier, log loss và reliability theo thời gian |

## 15. Quy trình thực hành đề xuất

1. **Xác định sự kiện:** định nghĩa rõ nhãn dương tính và thời điểm nhãn được xác nhận.
2. **Xác định cách dùng xác suất:** xếp hạng, tính chi phí kỳ vọng hay chọn hành động theo ngưỡng.
3. **Chia dữ liệu:** giữ train, calibration/validation và test theo nhóm hoặc thời gian phù hợp.
4. **Huấn luyện classifier:** fit mô hình cơ sở chỉ trên train.
5. **Đánh giá ban đầu:** tính Brier, log loss, ROC-AUC/PR-AUC và vẽ reliability diagram.
6. **Chẩn đoán:** xem calibration-in-the-large, slope, bins và nhóm có sai lệch.
7. **Chọn calibrator:** thử sigmoid, isotonic hoặc temperature scaling phù hợp.
8. **Fit calibrator:** dùng calibration set độc lập hoặc dự báo out-of-fold.
9. **So sánh trên validation:** đánh giá calibration và discrimination cùng lúc.
10. **Kiểm tra prevalence:** bảo đảm calibration data phản ánh môi trường sử dụng.
11. **Khóa quy trình:** cố định classifier, calibrator và threshold trước khi test.
12. **Đánh giá test:** báo cáo Brier, log loss, AUC, reliability diagram và số mẫu/bin.
13. **Đánh giá nhóm:** xem sai lệch theo lớp, nguồn, cá thể và thời gian.
14. **Triển khai:** lưu phiên bản classifier, calibrator và định nghĩa preprocessing.
15. **Giám sát:** theo dõi calibration drift và chỉ cập nhật khi có nhãn đáng tin cậy.

## 16. Bài tập tự luyện

### Bài 1 — Đọc calibration

Một reliability diagram cho thấy bin có xác suất dự đoán trung bình 0,8 nhưng tỷ lệ dương tính thực tế là 0,6.

1. Mô hình đang dự đoán cao hay thấp ở vùng này?
2. Nếu có 500 mẫu trong bin, số dương tính quan sát được xấp xỉ bao nhiêu?
3. Vì sao cần xem số mẫu và khoảng tin cậy?

### Bài 2 — Tính Brier score

Cho:

\[
y=[1,0,1,0]
\]

và:

\[
p=[0,8,\ 0,3,\ 0,6,\ 0,2].
\]

1. Tính squared error cho từng mẫu.
2. Tính Brier score.
3. Nếu dự báo thứ ba tăng từ 0,6 lên 0,9, loss của mẫu đó thay đổi thế nào?

### Bài 3 — Calibration và discrimination

Một mô hình A có ROC-AUC 0,9 nhưng Brier score 0,18. Mô hình B có ROC-AUC 0,82 nhưng Brier score 0,12.

1. Mô hình nào xếp hạng tốt hơn?
2. Mô hình nào có Brier score tốt hơn?
3. Có thể kết luận B calibrated tốt hơn chỉ từ hai con số này không?

### Bài 4 — Chọn phương pháp hiệu chỉnh

Một mô hình neural đa lớp có logits và 50.000 mẫu calibration.

1. Temperature scaling hoạt động trên đại lượng nào?
2. Temperature lớn hơn 1 tác động ra sao đến xác suất softmax?
3. Vì sao top-label calibration không bảo đảm mọi xác suất lớp đều calibrated?

### Bài 5 — Tránh leakage

Một nhóm huấn luyện Random Forest trên train, sau đó fit isotonic calibrator trên xác suất dự đoán của chính train, rồi báo cáo Brier score trên cùng train.

1. Vì sao kết quả này không đại diện cho dữ liệu mới?
2. Nêu hai cách tạo dữ liệu hợp lệ để fit calibrator.
3. Test nên được dùng ở bước nào?

### Đáp án tự đối chiếu

**Bài 1:** Mô hình dự đoán cao vì xác suất trung bình 0,8 lớn hơn tỷ lệ thực tế 0,6. Với 500 mẫu, số dương tính quan sát xấp xỉ 300. Cần xem số mẫu và khoảng tin cậy vì tỷ lệ 0,6 từ một nhóm nhỏ có thể dao động mạnh.

**Bài 2:** Squared errors là 0,04; 0,09; 0,16; 0,04. Brier score bằng 0,0825. Nếu dự báo thứ ba tăng lên 0,9 trong khi nhãn thật là 1, loss của mẫu đó giảm từ 0,16 xuống 0,01.

**Bài 3:** A xếp hạng tốt hơn theo ROC-AUC. B có Brier score thấp hơn. Không thể kết luận B calibrated tốt hơn chỉ từ Brier vì Brier còn phản ánh resolution và prevalence; cần reliability diagram và các phép đo calibration riêng.

**Bài 4:** Temperature scaling chia logits cho T trước softmax. T lớn hơn 1 làm phân phối mềm hơn và giảm độ cực đoan của xác suất. Top-label chỉ kiểm tra confidence của lớp đứng đầu, không kiểm tra phân bổ xác suất giữa tất cả lớp.

**Bài 5:** Dự báo train là in-sample nên có thể quá lạc quan; calibrator học trên những dự báo đó không mô phỏng dữ liệu mới. Có thể dùng tập calibration độc lập hoặc dự báo out-of-fold. Test chỉ dùng đánh giá cuối sau khi đã khóa classifier, calibrator và phương pháp.

## 17. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Calibration** | Xác suất dự đoán phù hợp với tần suất sự kiện quan sát. |
| **Discrimination** | Khả năng xếp hạng mẫu dương tính cao hơn mẫu âm tính. |
| **Reliability diagram** | So sánh xác suất trung bình với tần suất thực tế theo bins. |
| **Calibration-in-the-large** | So sánh mức xác suất trung bình với prevalence quan sát. |
| **Calibration slope** | Đánh giá dự báo quá cực đoan hay quá dè dặt. |
| **Brier score** | Trung bình squared error của xác suất nhị phân. |
| **Proper scoring rule** | Điểm số có kỳ vọng tối ưu khi báo xác suất thật. |
| **Reliability** | Thành phần sai lệch giữa dự báo và tần suất thực tế. |
| **Resolution** | Khả năng tạo các nhóm có tần suất sự kiện khác nhau. |
| **Uncertainty** | Bất định nền do prevalence của sự kiện. |
| **Log loss** | Proper scoring rule phạt mạnh xác suất tự tin nhưng sai. |
| **ECE** | Sai lệch calibration trung bình theo bins; phụ thuộc cách chia. |
| **Platt scaling** | Hiệu chỉnh bằng hàm sigmoid trên score. |
| **Isotonic regression** | Hiệu chỉnh đơn điệu phi tham số. |
| **Temperature scaling** | Chia logits cho temperature trước softmax. |
| **Prior shift** | Thay đổi tỷ lệ lớp nền có thể làm xác suất mất calibration. |
| **Calibration drift** | Calibration suy giảm khi phân phối dữ liệu hoặc prevalence thay đổi. |

**Kết luận:** Calibration cho biết xác suất dự đoán có phản ánh đúng tần suất sự kiện hay không; discrimination cho biết mô hình có xếp hạng rủi ro tốt hay không. Brier score là proper scoring rule hữu ích nhưng chịu ảnh hưởng của reliability, resolution và uncertainty, vì vậy cần kết hợp reliability diagram, log loss và AUC. Có thể hiệu chỉnh bằng sigmoid, isotonic hoặc temperature scaling, nhưng phải fit calibrator bằng dữ liệu độc lập hoặc dự báo out-of-fold, giữ test tách biệt và giám sát thay đổi prevalence sau triển khai.
