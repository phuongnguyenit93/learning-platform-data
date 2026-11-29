# Giá trị p, mức ý nghĩa và giới hạn kết luận

Một thử nghiệm cho giá trị p bằng 0,02 thường được tóm tắt là “có ý nghĩa thống kê”. Nhưng con số đó không nói xác suất giả thuyết không đúng bằng 2%, không đo độ lớn cải thiện và không bảo đảm thay đổi đáng triển khai.

**Giá trị p** đánh giá mức độ cực đoan của dữ liệu theo một mô hình giả thuyết đã nêu. **Mức ý nghĩa** là một ngưỡng được dùng trong quy tắc ra quyết định để kiểm soát sai lầm loại I. Hiểu cả hai cần giữ rõ giả thuyết, phép thử, quy tắc chọn dữ liệu và câu hỏi thực tế.

Trong chương **Thống kê và suy luận**, bài học này xây dựng các khái niệm từ mô hình xác suất, tính một ví dụ nhị thức chính xác và phân tích những kết luận được phép rút ra. Các ví dụ về hiệu năng và phát hiện lỗi giúp kết nối công thức với việc đánh giá bằng chứng trong khoa học máy tính.

## 1. Kiểm định bắt đầu từ một câu hỏi có thể mô hình hóa

Giả sử có tham số \(\theta\) mô tả cơ chế tạo dữ liệu. Một phép kiểm định nêu:

- **Giả thuyết không** \(H_0\): tập các giá trị tham số hoặc mô hình được dùng làm mốc.
- **Giả thuyết đối** \(H_1\): những khả năng khác mà phép kiểm định quan tâm.

Ví dụ, muốn kiểm tra xác suất thành công của một bộ chọn có lớn hơn một nửa không:

\[
H_0:p\le0{,}5,
\qquad
H_1:p>0{,}5.
\]

Hoặc muốn tìm bất kỳ độ lệch nào khỏi một nửa:

\[
H_0:p=0{,}5,
\qquad
H_1:p\ne0{,}5.
\]

Đây là hai câu hỏi khác nhau. Chúng dẫn đến cách xác định kết quả cực đoan khác nhau và có thể cho giá trị p khác nhau từ cùng dữ liệu.

### 1.1. Phân biệt tham số với tỷ lệ quan sát

Nếu quan sát \(K\) thành công trong \(n\) phép thử, tỷ lệ mẫu là \(\widehat p=K/n\). Giả thuyết nói về tham số \(p\), không phải yêu cầu tỷ lệ mẫu phải bằng chính xác 0,5.

Ngay cả khi \(p=0{,}5\), một mẫu ngẫu nhiên vẫn có thể cho tỷ lệ 0,6 hoặc 0,9. Kiểm định xét mức độ phù hợp của dao động quan sát với mô hình, thay vì coi mọi sai khác mẫu là bằng chứng quyết định.

### 1.2. Cần nêu cả cơ chế dữ liệu

Giả thuyết “\(p=0{,}5\)” chưa tự xác định phân bố số đếm. Để có mô hình nhị thức, còn cần số phép thử cố định, độc lập và cùng xác suất.

Nếu các kết quả là bản sao từ cùng một trạng thái, phân bố số đếm sẽ khác dù xác suất riêng lẻ vẫn bằng một nửa. Tính đúng của giá trị p phụ thuộc các giả thiết phụ trợ này.

## 2. Thống kê kiểm định và ý nghĩa của “cực đoan”

Một **thống kê kiểm định** là một hàm số của mẫu:

\[
T=T(X_1,\ldots,X_n).
\]

Nó tóm tắt dữ liệu theo hướng liên quan câu hỏi. Chẳng hạn:

- Số thành công \(K\) khi tìm xác suất lớn hơn một ngưỡng.
- Độ lệch tuyệt đối \(|K-n/2|\) khi kiểm tra tính cân bằng.
- Chênh lệch trung bình đã chuẩn hóa khi so sánh hiệu năng.

Nếu giá trị lớn của \(T\) là bằng chứng chống \(H_0\), “ít nhất cực đoan như dữ liệu” có nghĩa:

\[
T\ge t_{\mathrm{obs}},
\]

với \(t_{\mathrm{obs}}\) là giá trị tính từ mẫu đã quan sát.

Cách sắp thứ tự mức cực đoan phải thuộc định nghĩa phép kiểm định. Nó không phải một tính chất tự có của một tập dữ liệu, và không nên được chọn lại chỉ sau khi thấy hướng kết quả thuận lợi.

## 3. Định nghĩa giá trị p

### 3.1. Giả thuyết không xác định một phân bố cụ thể

Nếu \(H_0\) xác định phân bố của thống kê, và giá trị lớn của \(T\) chống \(H_0\), một giá trị p là:

\[
\boxed{p_{\mathrm{value}}=P_{H_0}(T\ge t_{\mathrm{obs}}).}
\]

Nó là xác suất, **giả sử mô hình \(H_0\) và các giả thiết dùng để tính là đúng**, nhận thống kê ít nhất cực đoan như đã quan sát.

Dùng ký hiệu \(p_{\mathrm{value}}\) để phân biệt với tham số xác suất thành công \(p\).

Hai điểm quan trọng:

1. Xác suất được tính theo mô hình không, không phải theo một phân bố tùy ý của giả thuyết.
2. Thường tính cả những kết quả cực đoan hơn, không chỉ xác suất của đúng mẫu hoặc đúng thống kê đã thấy.

Với dữ liệu liên tục, xác suất nhận đúng một giá trị riêng lẻ có thể bằng 0 dưới mọi giả thuyết hợp lệ. Vì vậy “xác suất của đúng dữ liệu đã thấy” không phải định nghĩa hữu ích của giá trị p.

### 3.2. Giả thuyết không gồm nhiều giá trị tham số

Nếu \(H_0\) là một tập \(\Theta_0\), không có một phân bố duy nhất để dùng tùy tiện. Một cách xây giá trị p hợp lệ là:

\[
\boxed{p_{\mathrm{value}}=\sup_{\theta\in\Theta_0}P_\theta(T\ge t_{\mathrm{obs}}).}
\]

Ta lấy xác suất đuôi lớn nhất trong các mô hình không, để quy tắc không vô tình vượt mức sai lầm cho một giá trị vẫn thuộc \(H_0\).

Đây là một cách xây dựng, không phải công thức duy nhất cho mọi phép kiểm định có tham số phụ. Có thể dùng những thống kê có phân bố không phụ thuộc tham số phụ hoặc các phương pháp hiệu chỉnh khác, nhưng cần chứng minh tính hợp lệ tương ứng.

Trong kiểm định nhị thức một phía \(H_0:p\le0{,}5\), thống kê là số thành công \(K\). Xác suất \(P_p(K\ge k)\) tăng theo \(p\), nên giá trị lớn nhất dưới \(H_0\) đạt tại biên \(p=0{,}5\).

## 4. Ví dụ nhị thức chính xác: 9 thành công trong 10 lần

Thực hiện đúng 10 phép thử độc lập cùng xác suất thành công \(p\). Quan sát 9 thành công.

Muốn kiểm tra:

\[
H_0:p\le0{,}5,
\qquad H_1:p>0{,}5.
\]

Dưới giá trị biên \(p=0{,}5\):

\[
K\sim\operatorname{Bin}(10,0{,}5).
\]

Những kết quả ít nhất cực đoan như \(K=9\) theo hướng lớn hơn là \(K=9\) hoặc \(K=10\). Vì vậy:

\[
\begin{aligned}
p_{\mathrm{value}}
&=P_{0{,}5}(K\ge9)\\
&=\binom{10}{9}\left(\frac12\right)^{10}
+\binom{10}{10}\left(\frac12\right)^{10}\\
&=\frac{11}{1024}\\
&\approx0{,}01074.
\end{aligned}
\]

### 4.1. Đọc kết quả đúng

Dưới mô hình không ở biên, xác suất có ít nhất 9 thành công trong 10 lần vào khoảng 1,074%. Với \(p<0{,}5\), xác suất này còn nhỏ hơn.

Kết quả cho thấy dữ liệu khá cực đoan theo những mô hình đang thuộc \(H_0\). Nó **không** có nghĩa:

- Xác suất \(H_0\) đúng bằng 1,074%.
- Xác suất bộ chọn thực sự tốt hơn là 98,926%.
- Một kết quả kiểm định nhỏ có cùng mức độ cải thiện trong mọi bài toán.

### 4.2. Nếu câu hỏi ban đầu là hai phía

Nếu kiểm tra \(H_0:p=0{,}5\) chống \(H_1:p\ne0{,}5\), dùng thống kê:

\[
T=|K-5|.
\]

Quan sát 9 cho \(T=4\). Những kết quả ít nhất cực đoan là:

\[
K\in\{0,1,9,10\}.
\]

Do đối xứng:

\[
p_{\mathrm{value},2\text{ phía}}
=\frac{22}{1024}\approx0{,}02148.
\]

Ở ví dụ đối xứng này, giá trị hai phía bằng hai lần đuôi một phía. Trong mô hình rời rạc hoặc bất đối xứng khác, có nhiều cách định nghĩa phép thử hai phía. Không nhân đôi một đuôi máy móc mà bỏ qua định nghĩa và phân bố của thống kê.

## 5. Mức ý nghĩa là thuộc tính của quy tắc quyết định

Chọn trước \(\alpha\in(0,1)\), chẳng hạn 0,05. Quy tắc thường dùng là:

\[
\boxed{\text{Bác bỏ }H_0\text{ nếu }p_{\mathrm{value}}\le\alpha.}
\]

Mức ý nghĩa hướng đến kiểm soát **sai lầm loại I**: bác bỏ một giả thuyết không khi giả thuyết đó đúng trong mô hình.

Một quy tắc kiểm định có mức \(\alpha\) nếu:

\[
\boxed{\sup_{\theta\in\Theta_0}P_\theta(\text{bác bỏ }H_0)\le\alpha.}
\]

Đây là xác suất của **quy tắc qua các mẫu lặp lại**, không phải xác suất kết luận hiện tại sai sau khi đã thấy dữ liệu.

### 5.1. Giá trị p hợp lệ và tính không vượt mức

Trước khi quan sát, giá trị p là một hàm ngẫu nhiên của mẫu. Một tính chất mong muốn là:

\[
P_\theta(p_{\mathrm{value}}\le u)\le u,
\qquad \theta\in\Theta_0,quad 0\le u\le1.
\]

Khi tính chất này đúng, quy tắc ngưỡng \(\alpha\) kiểm soát sai lầm loại I như đã nêu.

Với một số kiểm định liên tục chính xác, giá trị p có phân phối đều trên \([0,1]\) dưới mô hình không. Với dữ liệu rời rạc, thường chỉ có tính chất không vượt mức; không mặc định giá trị p luôn đều.

### 5.2. Quy tắc rời rạc có thể bảo thủ

Trong ví dụ nhị thức 10 lần:

\[
P_{0{,}5}(K\ge8)=\frac{56}{1024}\approx0{,}05469>0{,}05,
\]

nhưng:

\[
P_{0{,}5}(K\ge9)=\frac{11}{1024}\approx0{,}01074.
\]

Nếu dùng quy tắc một phía \(p_{\mathrm{value}}\le0{,}05\), vùng bác bỏ là \(K\ge9\). Sai lầm loại I lớn nhất chỉ khoảng 1,074%, thấp hơn 5%, do các giá trị số đếm không cho phép cắt đúng mọi mức liên tục.

Một mức danh nghĩa 5% không có nghĩa mọi kiểm định đều báo nhầm đúng 5% trong mọi cấu hình.

## 6. Sai lầm loại II và lực kiểm định

Có hai kiểu quyết định và hai tình huống của giả thuyết:

| Thực tế trong mô hình | Bác bỏ \(H_0\) | Không bác bỏ \(H_0\) |
|---|---|---|
| \(H_0\) đúng | Sai lầm loại I | Quyết định không bác bỏ đúng |
| Một giá trị thuộc \(H_1\) đúng | Phát hiện theo phép thử | Sai lầm loại II |

Với một tham số cụ thể \(\theta\in H_1\), **lực kiểm định** là:

\[
\boxed{\pi(\theta)=P_\theta(\text{bác bỏ }H_0).}
\]

Xác suất sai lầm loại II tại tham số đó là \(1-\pi(\theta)\). Nó thường phụ thuộc độ lớn hiệu ứng, cỡ mẫu và độ dao động, chứ không phải một số duy nhất cho toàn bộ \(H_1\).

### 6.1. Giảm mức ý nghĩa có đánh đổi

Với cùng dữ liệu thiết kế và những quy tắc ngưỡng lồng nhau, giảm \(\alpha\) làm vùng bác bỏ nhỏ lại. Điều đó giảm khả năng báo nhầm nhưng cũng có thể làm giảm khả năng phát hiện những hiệu ứng thật.

Không có một giá trị \(\alpha\) mặc định giải quyết mọi chi phí sai lầm. Nó nên phù hợp mục tiêu và được xác định trước khi dùng kết quả để quyết định.

### 6.2. Không bác bỏ chưa xác nhận giả thuyết không

Giá trị p lớn có thể xuất hiện vì:

- Dữ liệu tương thích với \(H_0\).
- Mẫu quá nhỏ hoặc quá biến động để phát hiện mức khác biệt đang quan tâm.
- Thống kê được chọn ít nhạy với kiểu khác biệt thật.
- Giả thuyết đối không phù hợp hướng biến đổi cần phát hiện.

Nếu muốn kết luận hai phương án gần tương đương trong một dung sai, cần thiết kế phân tích tương đương hoặc một khoảng đủ hẹp so với dung sai. Không dùng “không đạt ý nghĩa” như bằng chứng rằng chênh lệch chính xác bằng 0.

## 7. Vì sao giá trị p không là xác suất giả thuyết đúng?

Giá trị p có điều kiện theo \(H_0\):

\[
P(\text{dữ liệu ít nhất cực đoan}\mid H_0).
\]

Một xác suất giả thuyết sau dữ liệu, nếu được mô hình hóa theo Bayesian, có hướng điều kiện khác:

\[
P(H_0\mid\text{dữ liệu}).
\]

Chuyển giữa hai hướng cần thông tin về xác suất nền của các giả thuyết và phân bố bằng chứng dưới các khả năng khác. Không thể lấy \(1-p_{\mathrm{value}}\) làm xác suất \(H_1\).

### 7.1. Ví dụ tỷ lệ phát hiện sai phụ thuộc xác suất nền

Xét một mô hình giả định gồm 10.000 bài kiểm tra độc lập về những trường hợp khác nhau:

- Chỉ 1% trường hợp thật sự có hiệu ứng.
- Khi có hiệu ứng thuộc loại mô hình hóa, kiểm định phát hiện với xác suất 80%.
- Khi không có hiệu ứng, xác suất bác bỏ bằng 5%.

Các tỷ lệ có thể biểu diễn bằng số đếm kỳ vọng:

| Trường hợp | Số trường hợp kỳ vọng | Số kết quả bác bỏ kỳ vọng |
|---|---:|---:|
| Có hiệu ứng | 100 | 80 |
| Không có hiệu ứng | 9.900 | 495 |

Nếu chọn ngẫu nhiên một trường hợp trong mô hình rồi biết kết quả là bác bỏ, xác suất thật sự có hiệu ứng là:

\[
\frac{0{,}01\cdot0{,}8}{0{,}01\cdot0{,}8+0{,}99\cdot0{,}05}
=\frac{80}{575}\approx13{,}91\%.
\]

Đây là phép tính Bayes trong một mô hình riêng có xác suất nền và lực kiểm định đã nêu. Nó không là một cách chuyển đổi phổ quát từ giá trị p cụ thể sang xác suất giả thuyết.

Ví dụ làm rõ rằng mức báo nhầm 5% **trong nhóm trường hợp H0 là đúng** khác với tỷ lệ kết luận sai **trong nhóm kết quả đã bác bỏ**. Hai nhóm tham chiếu khác nhau.

## 8. Ý nghĩa thống kê không đo độ lớn hoặc giá trị thực tế

Giá trị p phụ thuộc cả mức chênh lệch quan sát và độ chính xác của ước lượng. Một hiệu ứng rất nhỏ vẫn có thể cho giá trị p nhỏ nếu sai số chuẩn rất nhỏ.

Giả sử dưới một mô hình xấp xỉ chuẩn, chênh lệch thời gian ước lượng là 0,2 ms và sai số chuẩn là 0,05 ms. Với giả thuyết không chênh lệch:

\[
z=\frac{0{,}2}{0{,}05}=4.
\]

Giá trị p hai phía chuẩn khoảng:

\[
2(1-\Phi(4))\approx6{,}33\cdot10^{-5}.
\]

Bằng chứng chống chênh lệch đúng bằng 0 khá mạnh trong mô hình đó. Tuy nhiên, nếu yêu cầu thực tế là giảm ít nhất 5 ms mới có ích, mức 0,2 ms không tự đáp ứng mục tiêu chỉ vì giá trị p nhỏ.

Ngược lại, một ước lượng cải thiện lớn nhưng sai số chuẩn lớn có thể không đạt ngưỡng ý nghĩa. Điều đó có thể cho thấy cần dữ liệu chính xác hơn, thay vì hiệu ứng chắc chắn không tồn tại.

### Cần báo cáo thêm gì?

Nên trình bày cùng nhau:

- Ước lượng độ lớn hiệu ứng và đơn vị.
- Khoảng tin cậy phù hợp.
- Cỡ mẫu, thiết kế và phương pháp kiểm định.
- Giá trị p và giả thuyết được kiểm tra.
- Ngưỡng cải thiện hoặc khác biệt có ý nghĩa thực tế.

Một số duy nhất không thể trả lời đồng thời mức bằng chứng, độ lớn tác động và quyết định triển khai.

## 9. Một phía và hai phía phải theo câu hỏi đã định

Kiểm định một phía tập trung vào một hướng, chẳng hạn “phương án mới nhanh hơn”. Kiểm định hai phía tìm khác biệt theo cả hai hướng.

Nếu sau khi thấy dữ liệu mới chọn hướng thuận lợi và báo giá trị p một phía như thể hướng đã được xác định trước, quy tắc thực tế đã thay đổi. Độ bao phủ sai lầm của quy trình có thể không còn như mức đã công bố.

Tương tự, nhìn nhiều thống kê rồi chỉ chọn thống kê có giá trị p thấp nhất không tương đương một kiểm định đơn đã định trước.

Phân tích thăm dò vẫn hữu ích để phát hiện câu hỏi mới. Cần mô tả nó là thăm dò, hoặc đánh giá trên dữ liệu mới hay dùng một phương pháp đã tính đến bước lựa chọn.

## 10. Nhiều phép kiểm định và xem dữ liệu nhiều lần

### 10.1. Nhiều cơ hội báo nhầm

Giả sử có 20 kiểm định độc lập, tất cả \(H_0\) đều đúng và mỗi phép có xác suất bác bỏ đúng 0,05. Xác suất có ít nhất một lần bác bỏ là:

\[
1-0{,}95^{20}\approx0{,}6415.
\]

Đây là 64,15%, không phải 5%. Công thức có giả thiết độc lập và mức báo nhầm chính xác đã nêu.

Không cần độc lập để có cận hợp:

\[
P(\text{có ít nhất một báo nhầm})
\le\sum_{j=1}^{m}P(\text{báo nhầm ở phép }j).
\]

Muốn kiểm soát xác suất có ít nhất một báo nhầm ở mức \(\alpha\), một cách đủ là dùng ngưỡng \(\alpha/m\) cho mỗi phép trong \(m\) phép đã xác định. Đây là hiệu chỉnh Bonferroni, với điều kiện từng giá trị p vẫn hợp lệ trong thiết kế thực.

Các phương pháp kiểm soát tỷ lệ phát hiện sai có mục tiêu khác kiểm soát khả năng có bất kỳ sai lầm nào. Cần xác định tiêu chí trước khi chọn hiệu chỉnh, thay vì xem mọi khái niệm “tỷ lệ sai” là cùng một thứ.

### 10.2. Dừng khi kết quả vừa đạt ngưỡng

Một giá trị p hợp lệ cho cỡ mẫu cố định không tự có cùng bảo đảm nếu ta liên tục tính lại rồi dừng ngay khi \(p_{\mathrm{value}}\le0{,}05\).

Quy tắc ra quyết định thực tế lúc này dùng toàn bộ lịch sử xem xét. Cần một kế hoạch phân tích theo nhóm, hiệu chỉnh các lần xem hoặc một phương pháp tuần tự phù hợp với quy tắc dừng.

Không phải mọi phương pháp đều bị ảnh hưởng như nhau bởi mọi quy tắc dừng. Điểm cần giữ là bảo đảm phải được chứng minh cho quy trình thực sự đã dùng, thay vì cho một thí nghiệm cố định khác.

### 10.3. Thử nhiều cách làm sạch dữ liệu

Thay đổi cửa sổ thời gian, loại ngoại lệ, chọn nhóm người dùng hoặc chọn biến kết quả sau khi xem những giá trị p cũng tạo cơ hội lựa chọn thuận lợi.

Mỗi bước có thể có lý do hợp lý, nhưng việc báo cáo cần phản ánh toàn bộ quá trình. Chỉ đưa ra phương án cuối với một giá trị p đơn có thể đánh giá thấp mức tìm kiếm đã diễn ra.

## 11. Giá trị p nhỏ đặt vấn đề cho cả mô hình

Một phép kiểm định tính xác suất theo tập hợp giả thiết gồm \(H_0\), cơ chế lấy mẫu và phân bố của thống kê. Kết quả cực đoan gợi ý dữ liệu không dễ giải thích bằng toàn bộ tập giả thiết đó.

Nguyên nhân có thể là:

- Tham số thật khác với \(H_0\).
- Các quan sát phụ thuộc trong khi công thức giả định độc lập.
- Phương sai hoặc phân bố dùng để chuẩn hóa không phù hợp.
- Dữ liệu đã bị chọn, chặn hoặc thiếu theo cơ chế chưa mô hình hóa.
- Có lỗi đo lường, đơn vị hoặc ghép cặp.

Ví dụ, thời gian của nhiều yêu cầu cùng một phiên có thể tăng cùng nhau. Nếu coi từng hàng là độc lập, sai số chuẩn có thể quá nhỏ và giá trị p quá thấp. Thêm nhiều bản ghi trong cùng trạng thái chung không nhất thiết thêm cùng lượng thông tin độc lập.

Vì vậy, một kết luận khoa học cần xem cả thiết kế, dữ liệu và giả thiết. Giá trị p không tự chỉ ra duy nhất giả thuyết nào sai hoặc cơ chế nhân quả nào đúng.

## 12. Quan hệ với khoảng tin cậy

Với một khoảng và phép kiểm định được xây tương ứng bằng phép đảo kiểm định:

\[
\theta_0\text{ nằm ngoài khoảng mức }1-\alpha
\]

tương ứng với việc bác bỏ giả thuyết điểm \(\theta=\theta_0\) ở mức \(\alpha\), theo cùng mô hình, số phía và quy tắc biên.

Khoảng bổ sung thông tin giá trị p không cung cấp trực tiếp: những độ lớn tham số còn phù hợp theo quy trình khoảng đang dùng.

Ví dụ, hai nghiên cứu có cùng giá trị p có thể có các ước lượng và khoảng rất khác nhau về đơn vị, độ lớn và mức hữu ích. Báo cáo khoảng giúp đánh giá liệu dữ liệu phân biệt được một cải thiện đáng quan tâm với một cải thiện rất nhỏ hay không.

Không suy rằng mọi giá trị trong khoảng có cùng xác suất, cũng không suy giá trị nằm trong khoảng đã được chứng minh đúng. Khoảng tin cậy và giá trị p đều cần được diễn giải theo phương pháp đã tạo ra chúng.

## 13. Cách tính và trình bày có thể kiểm tra

Một quy trình hợp lý gồm:

1. Xác định tham số, \(H_0\), \(H_1\) và hướng của câu hỏi.
2. Nêu thiết kế lấy mẫu, quy tắc dừng và mọi bước chọn dữ liệu quan trọng.
3. Chọn thống kê và phân bố tham chiếu, ghi rõ chính xác, mô phỏng hay xấp xỉ.
4. Tính xác suất những kết quả ít nhất cực đoan như đã quan sát.
5. So với mức ý nghĩa hoặc cách kiểm soát nhiều phép thử đã được xác định.
6. Báo cáo độ lớn hiệu ứng, khoảng tin cậy và giá trị p với độ chính xác phù hợp.
7. Viết kết luận trong phạm vi giả thiết và mục tiêu thực tế.

Với ví dụ nhị thức một phía, câu có thể viết:

> Trong 10 phép thử độc lập đã định trước, quan sát 9 thành công. Kiểm định nhị thức một phía cho giả thuyết xác suất thành công không vượt 0,5 có giá trị p khoảng 0,01074. Theo ngưỡng 0,05, quy tắc bác bỏ giả thuyết không; dữ liệu cung cấp bằng chứng theo hướng xác suất lớn hơn 0,5 trong mô hình này.

Câu đó không gán xác suất cho sự đúng sai của giả thuyết, không nói mức thành công thật bằng tỷ lệ mẫu 0,9 và không bỏ giả thiết độc lập.

### 13.1. Độ chính xác số và mô phỏng

Không báo giá trị p là 0 chỉ vì công cụ làm tròn hiển thị thành 0,000. Nếu phép tính chỉ cho biết nhỏ hơn độ phân giải, nên báo một ngưỡng phù hợp.

Nếu dùng mô phỏng hoặc hoán vị để ước lượng giá trị p, số lượt mô phỏng tạo thêm sai số Monte Carlo và giới hạn độ phân giải. Không có kết quả mô phỏng cực đoan không tự chứng minh xác suất thật bằng 0.

Một phép hoán vị cũng cần tính trao đổi được hoặc một thiết kế ngẫu nhiên hóa phù hợp dưới \(H_0\). Trộn nhãn tùy ý trong mọi dữ liệu không tự tạo một kiểm định hợp lệ.

### 13.2. Không tạo ranh giới khoa học tuyệt đối tại 0,05

Giá trị 0,049 và 0,051 nằm hai phía của một ngưỡng quyết định, nhưng chúng không thể hiện một thay đổi đột ngột về cơ chế hoặc độ lớn hiệu ứng. Nên giữ giá trị p cụ thể và thông tin ước lượng thay vì chỉ ghi một nhãn đạt hoặc không đạt.

Ngưỡng hữu ích để định nghĩa hành động đã lập kế hoạch; nó không thay thế lập luận về bằng chứng, độ không chắc chắn và tác động thực tế.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Giá trị p là xác suất \(H_0\) đúng | Nó được tính có điều kiện theo mô hình \(H_0\), không là xác suất hậu nghiệm của giả thuyết. |
| \(1-p_{\mathrm{value}}\) là xác suất \(H_1\) đúng | Đảo hướng điều kiện cần mô hình khác và thông tin bổ sung. |
| Giá trị p là xác suất của đúng mẫu quan sát | Thường tính cả vùng kết quả ít nhất cực đoan theo thống kê đã định. |
| \(\alpha=0{,}05\) nghĩa kết luận hiện tại có 5% khả năng sai | Nó kiểm soát bác bỏ dưới \(H_0\) qua các mẫu, không phải sai số hậu nghiệm của kết luận. |
| Không bác bỏ là chấp nhận chắc chắn \(H_0\) | Có thể thiếu lực kiểm định hoặc dữ liệu chưa đủ chính xác. |
| Giá trị p nhỏ nghĩa hiệu ứng lớn | Nó còn phụ thuộc cỡ mẫu và độ biến động. |
| Không đạt ý nghĩa nghĩa hiệu ứng không có ích | Một hiệu ứng quan trọng có thể chưa được ước lượng đủ chính xác. |
| Hai phía luôn bằng hai lần một phía | Cần định nghĩa vùng cực đoan và xét phân bố; ví dụ rời rạc có nhiều quy ước. |
| Kiểm tra nhiều lần ở 5% vẫn chỉ có tổng nguy cơ 5% | Cần bảo đảm cho toàn bộ họ kiểm định hoặc quy tắc tuần tự. |
| Phần mềm trả một số thì kiểm định đúng | Tính hợp lệ còn phụ thuộc mô hình, thiết kế, tham số và cơ chế chọn dữ liệu. |

## 15. Bài tập tự kiểm tra

### Bài 1: Đọc giá trị p

Một kiểm định cho giá trị p bằng 0,03. Có thể kết luận xác suất giả thuyết không đúng bằng 3% không?

**Gợi ý đối chiếu:** Không. 0,03 là xác suất của vùng kết quả ít nhất cực đoan theo mô hình không và thống kê đã chọn, không phải xác suất của giả thuyết sau dữ liệu.

### Bài 2: Ngưỡng quyết định

Mức ý nghĩa đã định là 0,01, còn giá trị p là 0,02. Theo quy tắc \(p_{\mathrm{value}}\le\alpha\), quyết định là gì? Có chứng minh \(H_0\) đúng không?

**Gợi ý đối chiếu:** Không bác bỏ \(H_0\). Quyết định đó không chứng minh H0 là đúng, cũng không khẳng định hiệu ứng bằng 0.

### Bài 3: Đuôi nhị thức

Thực hiện 10 phép thử Bernoulli độc lập và quan sát 10 thành công. Kiểm tra một phía \(H_0:p\le0{,}5\). Giá trị p chính xác là bao nhiêu?

**Gợi ý đối chiếu:** Chỉ \(K=10\) ít nhất cực đoan, nên giá trị p là \(1/1024\), khoảng 0,0009766.

### Bài 4: Sai lầm loại I và lực

Một quy tắc có xác suất bác bỏ 0,05 khi \(H_0\) đúng và xác suất bác bỏ 0,8 ở một giá trị cụ thể thuộc \(H_1\). Hai con số đo gì?

**Gợi ý đối chiếu:** Số đầu là xác suất sai lầm loại I tại mô hình không đang xét. Số sau là lực kiểm định tại giá trị đối cụ thể; sai lầm loại II ở đó bằng 0,2.

### Bài 5: Nhiều kiểm định

Có 50 giả thuyết cần kiểm soát xác suất ít nhất một báo nhầm không quá 0,05. Theo Bonferroni, ngưỡng mỗi phép có thể chọn là bao nhiêu?

**Gợi ý đối chiếu:** \(0{,}05/50=0{,}001\), với điều kiện mỗi giá trị p hợp lệ trong thiết kế thực. Không cần độc lập giữa các phép để dùng cận hợp này.

### Bài 6: Độ lớn thực tế

Một khác biệt ước lượng là 0,01 ms, khoảng tin cậy hẹp quanh giá trị đó và giá trị p rất nhỏ. Có thể chỉ từ giá trị p mà kết luận đáng triển khai không?

**Gợi ý đối chiếu:** Không. Cần so độ lớn và độ không chắc chắn với mục tiêu hiệu năng, chi phí và ngưỡng cải thiện có ý nghĩa thực tế.

### Bài 7: Quy tắc dừng

Một thử nghiệm dự kiến 1000 mẫu nhưng được xem sau từng mẫu và dừng ngay khi giá trị p cố định xuống dưới 0,05. Có thể mặc nhiên giữ bảo đảm sai lầm loại I 5% của phép kiểm định ở cỡ mẫu cố định không?

**Gợi ý đối chiếu:** Không. Cần phân tích đúng quy tắc theo dõi và dừng, hoặc dùng phương pháp tuần tự có bảo đảm tương ứng.

## 16. Những điều cần nắm vững

Giá trị p là xác suất của vùng kết quả ít nhất cực đoan theo mô hình giả thuyết không và cách sắp mức cực đoan đã chọn. Nó không là xác suất giả thuyết đúng, không đo độ lớn hiệu ứng và không tự đưa ra quyết định thực tế.

Mức ý nghĩa kiểm soát sai lầm loại I của quy trình qua những mẫu lặp lại. Không bác bỏ chưa chứng minh không có khác biệt; bác bỏ cũng chưa chỉ ra duy nhất nguyên nhân hoặc chứng minh mức cải thiện có ích. Lực kiểm định và xác suất nền làm rõ thêm những giới hạn này.

Một kết luận có thể đánh giá cần đi cùng thiết kế, giả thiết, quy tắc chọn dữ liệu, số phép kiểm định, ước lượng hiệu ứng và khoảng tin cậy. Giữ rõ các thành phần đó giúp dùng giá trị p như một phần của lập luận thống kê có điều kiện, thay vì một nhãn chắc chắn cho sự đúng sai của một ý tưởng.