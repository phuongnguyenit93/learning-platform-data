# Khoảng tin cậy và cách diễn giải đúng

Một mẫu cho trung bình thời gian xử lý bằng 120 ms chưa xác định được trung bình của toàn hệ thống. Nếu lấy một mẫu khác theo cùng quy trình, kết quả có thể thay đổi. **Khoảng tin cậy** dùng sự biến thiên của mẫu để tạo một khoảng ước lượng cho tham số đang quan tâm.

Con số 95% thường xuất hiện trong báo cáo, nhưng dễ bị hiểu thành xác suất tham số nằm trong khoảng đã tính, tỷ lệ dữ liệu được chứa trong khoảng hoặc khả năng một yêu cầu tương lai sẽ rơi vào đó. Những cách hiểu này mô tả các đối tượng khác nhau.

Trong chương **Thống kê và suy luận**, bài học này xây dựng định nghĩa theo tần suất, trình bày một số cách tạo khoảng và giải thích đúng ý nghĩa, giả thiết và giới hạn của kết quả. Các ví dụ hướng đến việc đánh giá hiệu năng và tỷ lệ lỗi trong hệ thống máy tính.

## 1. Tham số cố định, mẫu và khoảng là ngẫu nhiên

Giả sử cơ chế tạo dữ liệu có một tham số chưa biết \(\theta\), chẳng hạn:

- \(\mu\): thời gian xử lý trung bình của một nhóm yêu cầu.
- \(p\): xác suất một yêu cầu bị lỗi.
- \(\Delta\): chênh lệch trung bình giữa hai phương án.

Trong cách tiếp cận tần suất, \(\theta\) được xem là một giá trị cố định của mô hình. Ta chưa biết nó, nhưng không vì vậy mà tự gán cho nó một phân bố xác suất.

Mẫu:

\[
\mathbf X=(X_1,\ldots,X_n)
\]

là ngẫu nhiên trước khi quan sát. Một quy trình tính hai đầu mút:

\[
L(\mathbf X),\qquad U(\mathbf X)
\]

cũng tạo ra một **khoảng ngẫu nhiên**:

\[
C(\mathbf X)=[L(\mathbf X),U(\mathbf X)].
\]

Sau khi quan sát dữ liệu \(\mathbf x\), ta nhận một khoảng cụ thể \([L(\mathbf x),U(\mathbf x)]\). Sự ngẫu nhiên trong định nghĩa độ tin cậy nằm ở quá trình lấy mẫu và tạo khoảng.

## 2. Định nghĩa bằng độ bao phủ

Một quy trình khoảng có mức tin cậy \(1-\alpha\), với \(0<\alpha<1\), nếu dưới các giả thiết của mô hình:

\[
\boxed{P_\theta\bigl(L(\mathbf X)\le\theta\le U(\mathbf X)\bigr)\ge1-\alpha}
\]

cho mọi giá trị tham số được xét.

Ký hiệu \(P_\theta\) nhắc rằng phân bố dữ liệu phụ thuộc vào giá trị thật của tham số. Xác suất khoảng chứa đúng tham số gọi là **độ bao phủ**.

Một số quy trình có độ bao phủ đúng bằng \(1-\alpha\). Một số có độ bao phủ ít nhất mức đó và có thể bảo thủ. Các khoảng tiệm cận chỉ tiến tới mức mục tiêu khi cỡ mẫu tăng, dưới những điều kiện nhất định.

### 2.1. Diễn giải 95% theo các lần lấy mẫu lặp lại

Nếu lặp lại toàn bộ quy trình:

1. Lấy một mẫu mới theo cùng cơ chế.
2. Tính khoảng bằng cùng công thức.
3. Kiểm tra khoảng có chứa tham số thật hay không.

thì một quy trình có độ bao phủ 95% sẽ chứa tham số với xác suất 0,95 ở mỗi lần lặp trong mô hình. Qua nhiều lần lặp độc lập, tỷ lệ chứa tham số có xu hướng gần 95%.

Không bắt buộc đúng 95 trong mỗi nhóm 100 khoảng. Tỷ lệ thực hiện trong một số lần hữu hạn vẫn ngẫu nhiên.

### 2.2. Sau khi đã có một khoảng cụ thể

Trong diễn giải tần suất, câu nên dùng là:

> Khoảng này được tạo bởi một quy trình có mức bao phủ 95%, dưới các giả thiết đã nêu.

Con số 95% không được chuyển trực tiếp thành một xác suất hậu nghiệm của tham số trong khoảng đã quan sát. Muốn diễn giải tham số bằng một phân bố hậu nghiệm cần một mô hình Bayesian, bao gồm thông tin tiên nghiệm và cơ chế dữ liệu.

Hai cách tiếp cận có thể cho khoảng số giống nhau trong một số tình huống, nhưng cách xây dựng và ý nghĩa xác suất không tự động giống nhau.

## 3. Khoảng cho trung bình khi biết độ lệch chuẩn

Giả sử:

\[
X_1,\ldots,X_n\text{ độc lập và cùng có phân phối }N(\mu,\sigma^2),
\]

với \(\sigma>0\) đã biết. Trung bình mẫu có:

\[
\overline X\sim N\left(\mu,\frac{\sigma^2}{n}\right).
\]

Đặt \(z_q\) là phân vị mức \(q\) của chuẩn tắc. Ta có:

\[
P\left(-z_{1-\alpha/2}
\le\frac{\overline X-\mu}{\sigma/\sqrt n}
\le z_{1-\alpha/2}\right)=1-\alpha.
\]

Biến đổi bất đẳng thức theo \(\mu\) cho khoảng:

\[
\boxed{
\overline X\pm z_{1-\alpha/2}\frac\sigma{\sqrt n}.
}
\]

Dấu \(\pm\) biểu diễn hai đầu mút quanh \(\overline X\).

Với mức 95%, \(z_{0{,}975}\approx1{,}96\).

### 3.1. Ví dụ số

Giả sử mô hình chuẩn có độ lệch chuẩn đã biết là 20 ms. Mẫu độc lập gồm 100 yêu cầu cho trung bình 120 ms.

Sai số chuẩn của trung bình:

\[
\operatorname{SE}(\overline X)=\frac{20}{\sqrt{100}}=2\text{ ms}.
\]

Khoảng 95%:

\[
120\pm1{,}96\cdot2
=[116{,}08;123{,}92]\text{ ms}.
\]

Khoảng này ước lượng **trung bình quần thể** \(\mu\). Nó không khẳng định 95% yêu cầu có thời gian trong khoảng 116,08 đến 123,92 ms.

### 3.2. Khi phân bố không chuẩn

Nếu dữ liệu i.i.d. có phương sai hữu hạn, định lý giới hạn trung tâm có thể hỗ trợ một khoảng dạng chuẩn xấp xỉ khi cỡ mẫu đủ phù hợp.

Khi đó không còn cùng bảo đảm chính xác cho mọi \(n\) như trường hợp chuẩn đã biết \(\sigma\). Độ lệch, đuôi nặng, sự kiện hiếm và các ngoại lệ có thể ảnh hưởng độ bao phủ thực tế.

## 4. Trung bình với phương sai chưa biết: khoảng Student

Trong cùng mô hình i.i.d. chuẩn, nhưng \(\sigma\) chưa biết, đặt:

\[
S^2=\frac1{n-1}\sum_{i=1}^{n}(X_i-\overline X)^2,
\qquad n\ge2.
\]

Thống kê:

\[
T=\frac{\overline X-\mu}{S/\sqrt n}
\]

có phân phối Student với \(n-1\) bậc tự do. Vì vậy, khoảng hai phía mức \(1-\alpha\) là:

\[
\boxed{
\overline X\pm t_{n-1,1-\alpha/2}\frac S{\sqrt n}.
}
\]

Phân vị Student phản ánh việc phải ước lượng độ lệch chuẩn. Khi số bậc tự do lớn, phân phối Student tiến gần chuẩn tắc.

### 4.1. Ví dụ so sánh theo cặp

Chạy hai phương án trên cùng các đầu vào phù hợp. Với mỗi cặp, ghi:

\[
D_i=\text{thời gian phương án cũ}-\text{thời gian phương án mới}.
\]

Giá trị dương biểu thị phương án mới nhanh hơn trong cặp đó. Giả sử các chênh lệch giữa các cặp là i.i.d. chuẩn. Với:

\[
n=25,\qquad \overline d=12\text{ ms},\qquad s_D=20\text{ ms},
\]

và \(t_{24,0{,}975}\approx2{,}064\), khoảng 95% cho chênh lệch trung bình là:

\[
12\pm2{,}064\frac{20}{5}
\approx[3{,}74;20{,}26]\text{ ms}.
\]

Khoảng đánh giá mức cải thiện trung bình. Nó không nói mọi đầu vào đều nhanh hơn, cũng không cho tỷ lệ đầu vào được cải thiện.

Phân tích đúng biến chênh lệch giữ được thông tin ghép cặp. Không mặc nhiên coi hai cột là hai mẫu độc lập nếu chính thiết kế đã tạo cặp liên quan.

### 4.2. Ngoài mô hình chuẩn

Với dữ liệu i.i.d. có phương sai hữu hạn dương, khoảng dùng độ lệch chuẩn mẫu và phân vị gần chuẩn có thể có bao phủ tiệm cận. Nhưng phân phối Student chính xác của thống kê không tự giữ cho mọi phân bố gốc.

Không xem chữ “t” trong công thức như một cách tự động sửa mọi vấn đề lấy mẫu, phụ thuộc hoặc đuôi nặng.

## 5. Khoảng cho tỷ lệ: tại sao công thức đơn giản có thể thất bại?

Giả sử \(X_1,\ldots,X_n\) là các chỉ báo lỗi độc lập, cùng xác suất \(p\). Số lỗi:

\[
K=\sum_iX_i\sim\operatorname{Bin}(n,p),
\]

và tỷ lệ quan sát là:

\[
\widehat p=\frac Kn.
\]

Một khoảng xấp xỉ quen thuộc là:

\[
\widehat p\pm z_{1-\alpha/2}
\sqrt{\frac{\widehat p(1-\widehat p)}n}.
\]

Đây thường được gọi là khoảng Wald. Nó có thể có độ bao phủ kém khi cỡ mẫu nhỏ hoặc tỷ lệ gần 0 hay 1.

Nếu quan sát không có lỗi, \(\widehat p=0\), công thức cho khoảng \([0,0]\). Nhưng một xác suất lỗi dương nhỏ vẫn có thể tạo một mẫu không có lỗi. Khoảng suy biến đó không phải bằng chứng rằng hệ thống không thể lỗi.

### 5.1. Một phương án xấp xỉ: khoảng Wilson

Với \(z=z_{1-\alpha/2}\), đặt:

\[
c=\frac{\widehat p+z^2/(2n)}{1+z^2/n},
\]

\[
h=\frac z{1+z^2/n}
\sqrt{\frac{\widehat p(1-\widehat p)}n+\frac{z^2}{4n^2}}.
\]

Khoảng Wilson là \([c-h,c+h]\). Nó xuất phát từ việc đảo kiểm định điểm số nhị thức và thường xử lý các vùng gần biên tốt hơn Wald.

Đây vẫn không phải một lời bảo đảm rằng độ bao phủ hữu hạn luôn ít nhất mức danh nghĩa ở mọi \(p,n\). Với dữ liệu rời rạc, các phương pháp tạo khoảng có những đặc điểm bao phủ khác nhau cần được phân biệt.

### 5.2. Một khoảng bảo đảm từ Hoeffding

Trong cùng mô hình độc lập, Hoeffding cho:

\[
P(|\widehat p-p|\ge\varepsilon)\le2e^{-2n\varepsilon^2}.
\]

Chọn:

\[
\varepsilon_n=\sqrt{\frac{\log(2/\alpha)}{2n}}
\]

cho khoảng:

\[
\boxed{
[\max(0,\widehat p-\varepsilon_n),
\min(1,\widehat p+\varepsilon_n)].
}
\]

Quy trình này có độ bao phủ ít nhất \(1-\alpha\) trong mô hình, cho mọi \(p\in[0,1]\) và \(n\ge1\). Đổi lại, nó có thể rộng hơn những khoảng khai thác phân phối nhị thức cụ thể.

Ví dụ, với 30 lỗi trên 100 yêu cầu, \(\widehat p=0{,}3\). Ở mức 95%:

\[
\varepsilon_n\approx0{,}1358,
\]

nên khoảng Hoeffding xấp xỉ:

\[
[0{,}1642;0{,}4358].
\]

Đây là một ví dụ rõ về sự khác nhau giữa khoảng có bảo đảm hữu hạn và khoảng xấp xỉ có thể hẹp hơn.

## 6. Khoảng một phía và trường hợp không quan sát thấy lỗi

Đôi khi mục tiêu không cần hai phía. Nếu muốn kiểm soát tỷ lệ lỗi, một **cận trên tin cậy** có thể phù hợp:

\[
P_p(p\le U(\mathbf X))\ge1-\alpha.
\]

Không cần chia \(\alpha\) cho hai đuôi khi quy trình được thiết kế một phía ngay từ đầu.

### Ví dụ không có lỗi trong \(n\) lần

Trong mô hình nhị thức, xác suất không lỗi là:

\[
P_p(K=0)=(1-p)^n.
\]

Bằng cách đảo kiểm định nhị thức một phía, cận trên Clopper–Pearson khi quan sát \(K=0\) có dạng:

\[
\boxed{U=1-\alpha^{1/n}.}
\]

Đây là giá trị trong một quy trình cận trên nhị thức có bao phủ ít nhất \(1-\alpha\), không phải việc gán một phân bố hậu nghiệm cho \(p\).

Với \(n=100\), \(\alpha=0{,}05\):

\[
U=1-0{,}05^{1/100}\approx0{,}0295.
\]

Không thấy lỗi trong 100 phép thử độc lập không cho kết luận xác suất lỗi bằng 0. Theo quy trình một phía này, cận trên 95% vẫn khoảng 2,95%.

Cận một phía và khoảng hai phía là những quy trình khác nhau. Cần ghi rõ loại khoảng để so sánh đúng các kết quả.

## 7. Điều gì quyết định độ rộng khoảng?

Với nhiều khoảng cho trung bình, nửa độ rộng có dạng:

\[
\text{phân vị tới hạn}\times\text{sai số chuẩn}.
\]

Ba yếu tố chính là:

- **Mức tin cậy:** tăng mức bao phủ thường làm khoảng rộng hơn khi giữ cùng phương pháp và dữ liệu.
- **Độ dao động:** phương sai lớn làm sai số chuẩn lớn hơn.
- **Cỡ mẫu hiệu quả:** nhiều quan sát độc lập hơn thường làm khoảng hẹp hơn.

Trong mô hình quen thuộc, sai số chuẩn giảm theo \(1/\sqrt n\). Muốn nửa độ rộng giảm một nửa cần tăng số quan sát khoảng bốn lần, nếu mức biến động và những giả thiết khác giữ nguyên.

### 7.1. Chọn cỡ mẫu trước khi quan sát

Trong mô hình trung bình chuẩn với \(\sigma\) đã biết, muốn nửa độ rộng không vượt \(d>0\), cần:

\[
z_{1-\alpha/2}\frac\sigma{\sqrt n}\le d.
\]

Tức là:

\[
\boxed{n\ge\left(\frac{z_{1-\alpha/2}\sigma}{d}\right)^2.}
\]

Với \(\sigma\) chưa biết, một giá trị dùng để lập kế hoạch cần dựa vào thông tin hoặc giả thiết đã nêu. Không thể coi độ rộng tương lai được bảo đảm chính xác chỉ bằng cách thay một ước lượng chưa chắc chắn vào công thức.

### 7.2. Khoảng hẹp không tự bảo đảm đúng mục tiêu

Một mẫu rất lớn nhưng bị chọn thiên lệch có thể cho khoảng rất hẹp quanh một giá trị không đại diện cho quần thể cần nghiên cứu. Công thức kiểm soát biến thiên ngẫu nhiên theo mô hình, không tự sửa sai lệch chọn mẫu hoặc lỗi đo có hệ thống.

Chính xác hơn về số học không thay thế được việc xác định đúng đối tượng cần ước lượng.

## 8. Những khoảng nhìn giống nhau nhưng khác mục tiêu

| Loại khoảng hoặc ngưỡng | Đối tượng được mô tả |
|---|---|
| Khoảng tin cậy cho trung bình | Tham số trung bình \(\mu\) |
| Khoảng dự đoán | Một hoặc nhiều quan sát tương lai |
| Khoảng hoặc phân vị mô tả | Sự phân bố của dữ liệu hoặc biến quan sát |
| Khoảng tin cậy cho một phân vị | Tham số phân vị của quần thể |
| Khoảng hậu nghiệm Bayesian | Phân bố tham số sau dữ liệu và tiên nghiệm |

### 8.1. Khoảng trung bình không chứa 95% dữ liệu

Trong mô hình chuẩn, khi \(n\) tăng, khoảng tin cậy trung bình thu hẹp theo \(1/\sqrt n\). Nhưng độ dao động của từng quan sát vẫn có thang \(\sigma\).

Một khoảng ngày càng hẹp quanh \(\mu\) không thể được hiểu là chứa cố định 95% dữ liệu gốc có độ phân tán không đổi.

### 8.2. Ví dụ khoảng dự đoán khác công thức

Với mẫu i.i.d. chuẩn, phương sai chưa biết và một quan sát mới độc lập cùng phân bố, khoảng dự đoán hai phía có dạng:

\[
\overline X\pm t_{n-1,1-\alpha/2}S\sqrt{1+\frac1n}.
\]

Nó khác khoảng cho \(\mu\), có sai số chuẩn \(S/\sqrt n\), vì phải tính cả biến thiên của quan sát mới.

Công thức này cũng cần đúng mô hình; không áp cho mọi kiểu dữ liệu tương lai chỉ vì đã tính được một trung bình và độ lệch chuẩn.

## 9. Khoảng tin cậy và kiểm định giả thuyết

Với một phép kiểm định hai phía và một khoảng được xây bằng cách đảo đúng phép kiểm định đó, ta có quan hệ:

- Nếu giá trị giả thuyết \(\theta_0\) nằm ngoài khoảng mức \(1-\alpha\), kiểm định tương ứng bác bỏ ở mức \(\alpha\).
- Nếu \(\theta_0\) nằm trong khoảng, kiểm định tương ứng không bác bỏ ở mức đó.

Điều kiện “tương ứng” quan trọng: cùng mô hình, cùng phương pháp, cùng số phía và quy tắc xử lý. Không nên ghép tùy ý một khoảng và một kiểm định khác rồi kỳ vọng hai kết luận luôn trùng nhau.

### 9.1. Chứa 0 không chứng minh không có khác biệt

Nếu khoảng cho chênh lệch chứa 0, dữ liệu và phương pháp có thể chưa đủ chính xác để phân biệt một mức cải thiện nhỏ với 0. Khoảng vẫn có thể chứa cả những giá trị có ý nghĩa thực tế theo hai hướng.

Không bác bỏ một giá trị không đồng nghĩa chứng minh giá trị đó đúng.

### 9.2. Loại 0 chưa đủ kết luận có giá trị thực tế

Một khoảng rất hẹp có thể nằm hoàn toàn phía dương nhưng chỉ tương ứng cải thiện rất nhỏ. Nếu mục tiêu sản phẩm yêu cầu cải thiện ít nhất \(d\), câu hỏi cần xét cả vị trí của khoảng so với \(d\), không chỉ so với 0.

Khoảng nên được đọc cùng đơn vị, mức thay đổi có ý nghĩa và chi phí triển khai. Ý nghĩa thống kê và ý nghĩa thực tế là những câu hỏi khác nhau.

### 9.3. Chồng lấn hai khoảng không thay thế khoảng của hiệu

Hai khoảng riêng cho \(\mu_A\) và \(\mu_B\) có chồng nhau hay không chưa phải một phép kiểm định tổng quát cho \(\mu_A-\mu_B\).

Sai số chuẩn của hiệu phụ thuộc phương sai của từng ước lượng và quan hệ giữa chúng. Với thiết kế ghép cặp, hiệp phương sai có thể ảnh hưởng lớn. Cần xây khoảng cho đúng tham số chênh lệch đang hỏi.

## 10. Nhiều khoảng và việc kiểm tra lặp lại

### 10.1. 95% từng khoảng không có nghĩa 95% mọi khoảng cùng đúng

Nếu tạo \(m\) khoảng, mỗi khoảng có xác suất bỏ sót không quá \(\alpha\), cận hợp chỉ bảo đảm xác suất có ít nhất một khoảng bỏ sót không quá \(m\alpha\), chặn trên bởi 1.

Nếu các sự kiện bao phủ thật sự độc lập và mỗi khoảng có bao phủ đúng 95%, xác suất cả 20 khoảng cùng chứa tham số là:

\[
0{,}95^{20}\approx0{,}3585.
\]

Đây là một ví dụ có giả thiết độc lập, không phải công thức chung cho mọi nhóm khoảng.

Muốn bảo đảm đồng thời ít nhất \(1-\alpha\) cho \(m\) tham số, một cách đủ là xây từng khoảng ở mức \(1-\alpha/m\). Đây là nguyên lý Bonferroni và không cần độc lập giữa các khoảng, miễn cận bỏ sót từng khoảng hợp lệ.

### 10.2. Nhìn dữ liệu liên tục rồi dừng

Một khoảng đúng cho một cỡ mẫu cố định không tự đúng ở thời điểm được chọn vì khoảng vừa vượt qua một ngưỡng thuận lợi.

Nếu theo dõi một thử nghiệm mỗi ngày và dừng khi kết quả đạt mục tiêu, quy tắc dừng là một phần của quy trình thống kê. Có thể lập kế hoạch các lần phân tích hoặc dùng phương pháp có bảo đảm theo thời gian phù hợp, nhưng không giữ nguyên diễn giải cố định mà bỏ qua việc đã xem nhiều lần.

Không phải mọi quy tắc dừng đều làm hỏng mọi phương pháp; điều cần thiết là dùng một bảo đảm đã xét đúng quy tắc thực hiện.

## 11. Giả thiết lấy mẫu quyết định độ tin cậy của công thức

Một khoảng chỉ có mức bao phủ được phát biểu khi mô hình và cách lấy mẫu đáp ứng điều kiện của phương pháp.

Các tình huống cần chú ý:

- Nhiều yêu cầu thuộc cùng người dùng hoặc cùng phiên có thể phụ thuộc.
- Các đo đạc theo thời gian có thể cùng chịu tải hoặc trạng thái chung.
- Chỉ giữ lần chạy thành công làm dữ liệu khác với toàn bộ lần khởi chạy.
- Giá trị hết hạn có thể là thời gian bị chặn, không phải thời gian hoàn thành thật.
- Phân phối có thể thay đổi giữa giai đoạn thu thập và giai đoạn muốn áp dụng kết quả.

Nếu các hàng phụ thuộc, số hàng không tự bằng số thông tin độc lập. Dùng \(S/\sqrt n\) như thể có \(n\) quan sát i.i.d. có thể đánh giá thấp độ không chắc chắn.

Tùy thiết kế, cần phân tích theo cụm, ghép cặp, khối thời gian hoặc mô hình phụ thuộc khác. Không có một công thức khoảng duy nhất sửa mọi cơ chế.

Tương tự, bootstrap cần một cơ chế lấy mẫu lại phù hợp với thiết kế. Lấy lại từng hàng độc lập không tự xử lý được dữ liệu có cụm hoặc phụ thuộc theo thời gian.

## 12. Cách báo cáo một khoảng để người khác hiểu đúng

Một báo cáo có thể kiểm tra nên nêu:

1. **Tham số mục tiêu:** trung bình, tỷ lệ, chênh lệch hay phân vị nào, trên quần thể nào.
2. **Ước lượng điểm và đơn vị:** chẳng hạn chênh lệch trung bình 12 ms.
3. **Hai đầu mút hoặc cận một phía, cùng mức tin cậy.**
4. **Cỡ mẫu và thiết kế:** độc lập, ghép cặp, theo cụm hoặc quy tắc khác.
5. **Phương pháp:** Student, Wilson, khoảng nhị thức chính xác, cận Hoeffding hoặc phương pháp đã chọn.
6. **Tính chất bảo đảm:** chính xác theo mô hình, bảo thủ hay xấp xỉ tiệm cận.
7. **Giới hạn liên quan trực tiếp:** chẳng hạn chỉ mô tả nhóm đã lấy mẫu hoặc chưa xét thay đổi theo thời gian.

Ví dụ:

> Trên 25 cặp đầu vào, chênh lệch thời gian cũ trừ mới trung bình là 12 ms. Khoảng tin cậy Student hai phía 95% cho chênh lệch trung bình là khoảng 3,74–20,26 ms, dựa trên mô hình các chênh lệch giữa cặp độc lập và có phân phối chuẩn.

Câu này xác định rõ mục tiêu, đơn vị, thiết kế và giả thiết. Nó không biến khoảng cho trung bình thành một kết luận về mọi lần chạy.

## 13. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Sau khi quan sát, tham số có xác suất 95% nằm trong khoảng theo định nghĩa tần suất | 95% là mức bao phủ của quy trình lấy mẫu và tạo khoảng. |
| Khoảng trung bình chứa 95% quan sát | Nó ước lượng trung bình; khoảng dữ liệu hoặc dự đoán là đối tượng khác. |
| Khoảng 99% hẹp hơn vì đáng tin hơn | Với cùng phương pháp và dữ liệu, mức bao phủ cao hơn thường cần khoảng rộng hơn. |
| Không quan sát lỗi nên xác suất lỗi đúng bằng 0 | Một mẫu không lỗi vẫn tương thích với nhiều xác suất dương. |
| Khoảng rất hẹp nghĩa là không có sai lệch chọn mẫu | Công thức không tự sửa thiết kế hoặc đo lường sai. |
| Khoảng chứa 0 chứng minh không có hiệu ứng | Có thể chỉ là chưa đủ chính xác để phân biệt. |
| Hai khoảng chồng nhau nghĩa là không khác biệt | Cần khoảng hoặc kiểm định cho chính chênh lệch, với quan hệ phụ thuộc phù hợp. |
| Mỗi khoảng 95% thì cả nhóm cùng đúng 95% | Bao phủ đồng thời là một yêu cầu khác. |
| Cỡ mẫu được chọn sau nhiều lần xem không ảnh hưởng phương pháp | Phải xét bảo đảm phù hợp với quy tắc dừng và theo dõi. |
| Thay độ lệch chuẩn bằng sai số chuẩn để mô tả độ rộng dữ liệu | Sai số chuẩn đo độ dao động của ước lượng, không phải của từng quan sát. |

## 14. Bài tập tự kiểm tra

### Bài 1: Khoảng trung bình với độ lệch chuẩn đã biết

Trong mô hình i.i.d. chuẩn, \(\sigma=10\), \(n=100\), trung bình mẫu 50. Tính khoảng hai phía 95%.

**Gợi ý đối chiếu:** Sai số chuẩn bằng 1, nên khoảng xấp xỉ \([48{,}04;51{,}96]\). Trong mô hình này, phép dùng phân vị chuẩn tạo bao phủ đúng mức mục tiêu khi dùng phân vị chính xác.

### Bài 2: Hiểu ý nghĩa

Khoảng 95% cho trung bình thời gian là \([100;110]\) ms. Có thể nói 95% yêu cầu sẽ mất từ 100 đến 110 ms không?

**Gợi ý đối chiếu:** Không. Khoảng hướng đến tham số trung bình, không phải thời gian từng yêu cầu.

### Bài 3: Độ rộng và số mẫu

Giữ mức tin cậy, mô hình và độ dao động không đổi. Muốn nửa độ rộng khoảng giảm khoảng một nửa, cần tăng cỡ mẫu bao nhiêu lần theo thang \(1/\sqrt n\)?

**Gợi ý đối chiếu:** Khoảng bốn lần.

### Bài 4: Không có lỗi

Có 100 phép thử độc lập, cùng xác suất lỗi, và không thấy lỗi. Vì sao khoảng Wald \([0,0]\) không phải kết luận đáng tin rằng hệ thống không thể lỗi?

**Gợi ý đối chiếu:** Với \(p>0\), xác suất không lỗi \((1-p)^{100}\) vẫn có thể dương đáng kể. Cần một quy trình khoảng có tính chất bao phủ phù hợp ở biên.

### Bài 5: Tham số chênh lệch

Một khoảng cho mức cải thiện trung bình là \([-2;5]\) ms. Có đủ để chứng minh cải thiện đúng bằng 0 không?

**Gợi ý đối chiếu:** Không. Khoảng còn chứa nhiều giá trị dương và âm. Việc chứa 0 không phải chứng minh giả thuyết 0.

### Bài 6: Nhiều khoảng

Cần 10 khoảng đồng thời có xác suất bỏ sót ít nhất một tham số không quá 0,05. Theo Bonferroni, mỗi khoảng cần mức bao phủ ít nhất bao nhiêu?

**Gợi ý đối chiếu:** Mỗi khoảng dùng xác suất bỏ sót không quá \(0{,}05/10=0{,}005\), tức mức tin cậy ít nhất 99,5%.

### Bài 7: Lặp cùng một phép đo

Một phép đo được sao chép thành 100 hàng. Có được coi là \(n=100\) quan sát độc lập để thu hẹp khoảng theo \(1/\sqrt{100}\) không?

**Gợi ý đối chiếu:** Không. Các bản sao không thêm thông tin độc lập. Cần mô hình hóa đúng nguồn ngẫu nhiên thực sự.

## 15. Những điều cần nắm vững

Khoảng tin cậy là kết quả của một quy trình ngẫu nhiên tạo khoảng cho một tham số cố định. Mức 95% mô tả độ bao phủ qua các mẫu được lấy theo mô hình, không tự là xác suất hậu nghiệm của tham số trong khoảng đã tính.

Công thức phụ thuộc mục tiêu và giả thiết: khoảng chuẩn hoặc Student cho trung bình, các phương pháp nhị thức hoặc cận tập trung cho tỷ lệ, và cách phân tích phù hợp cho chênh lệch hoặc thiết kế ghép cặp. Chính xác hữu hạn, bảo thủ và xấp xỉ tiệm cận là những bảo đảm khác nhau.

Độ rộng phản ánh biến thiên và cỡ mẫu theo mô hình, nhưng không tự sửa chọn mẫu sai, phụ thuộc bị bỏ sót hoặc dữ liệu đã qua bước chọn. Báo cáo đúng tham số, đơn vị, thiết kế, phương pháp và cách diễn giải giúp khoảng tin cậy trở thành một kết luận có thể đánh giá, thay vì chỉ một cặp số kèm nhãn 95%.