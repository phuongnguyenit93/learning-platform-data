# Tương quan, hồi quy và giới hạn suy luận nhân quả

Khi quan sát dữ liệu, ta thường thấy hai đại lượng thay đổi cùng nhau. Thời gian phản hồi có thể tăng khi tải máy chủ tăng; số giờ học có thể đi cùng điểm kiểm tra cao hơn; số lỗi có thể tăng khi độ phức tạp của hệ thống tăng. **Tương quan** mô tả mức độ hai đại lượng biến thiên cùng nhau, còn **hồi quy** mô hình hóa mối liên hệ để giải thích hoặc dự đoán một đại lượng từ các đại lượng khác.

Tuy nhiên, một mối liên hệ thống kê không tự động cho biết điều gì sẽ xảy ra nếu ta chủ động thay đổi một biến. Một biến thứ ba có thể tác động lên cả hai, chiều tác động có thể ngược với điều ta nghĩ, hoặc cách chọn dữ liệu có thể tạo ra mối liên hệ giả. **Suy luận nhân quả** cần một thiết kế nghiên cứu và các giả thiết bổ sung để trả lời câu hỏi “X có gây ra thay đổi ở Y không?”.

Bài học xây dựng các khái niệm hiệp phương sai, hệ số tương quan Pearson và hồi quy tuyến tính; giải thích cách đọc hệ số, phần dư và độ phù hợp; phân tích yếu tố gây nhiễu, nghịch nhân quả và nghịch lý Simpson; rồi trình bày các nguyên tắc và giới hạn khi diễn giải quan hệ nhân quả.

## 1. Dữ liệu, biến và câu hỏi nghiên cứu

Giả sử ta thu thập \(n\) quan sát. Với mỗi quan sát \(i\), ta ghi:

\[
(x_i,y_i),\quad i=1,\ldots,n
\]

Trong đó:

- \(X\) là biến giải thích hoặc biến dự báo.
- \(Y\) là biến kết quả cần mô tả hoặc dự đoán.
- \(x_i,y_i\) là các giá trị được quan sát ở mẫu thứ \(i\).

Ví dụ trong khoa học máy tính:

- \(X\): số yêu cầu đồng thời; \(Y\): độ trễ phản hồi.
- \(X\): kích thước đầu vào; \(Y\): thời gian chạy thuật toán.
- \(X\): tỷ lệ cache hit; \(Y\): thông lượng hệ thống.
- \(X\): số lần triển khai mỗi ngày; \(Y\): số lỗi được phát hiện.

Trước khi tính toán, cần xác định rõ câu hỏi:

1. Ta muốn mô tả hai biến có liên hệ tuyến tính hay không?
2. Ta muốn dự đoán \(Y\) từ \(X\)?
3. Ta muốn ước lượng tác động của việc can thiệp vào \(X\) lên \(Y\)?

Ba câu hỏi này có liên quan nhưng không giống nhau. Tương quan trả lời câu hỏi mô tả; hồi quy có thể hỗ trợ mô tả và dự đoán; suy luận nhân quả đòi hỏi điều kiện mạnh hơn.

## 2. Hiệp phương sai

**Hiệp phương sai** (covariance) đo xu hướng hai biến lệch khỏi giá trị trung bình theo cùng chiều hay ngược chiều.

Với hai biến ngẫu nhiên có kỳ vọng hữu hạn và tích kỳ vọng phù hợp:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[(X-E[X])(Y-E[Y])]
}
\]

Ký hiệu \(\mu_X=E[X]\), \(\mu_Y=E[Y]\). Ta cũng có:

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y]
\]

Với dữ liệu mẫu, hiệp phương sai mẫu thường được tính:

\[
\boxed{
s_{XY}=\frac{1}{n-1}
\sum_{i=1}^{n}(x_i-\bar x)(y_i-\bar y)
}
\]

trong đó:

\[
\bar x=\frac1n\sum_{i=1}^{n}x_i,\qquad
\bar y=\frac1n\sum_{i=1}^{n}y_i
\]

### Diễn giải dấu

- Hiệp phương sai dương: các giá trị lớn hơn trung bình của \(X\) thường đi cùng các giá trị lớn hơn trung bình của \(Y\).
- Hiệp phương sai âm: giá trị lớn hơn trung bình của \(X\) thường đi cùng giá trị nhỏ hơn trung bình của \(Y\).
- Hiệp phương sai gần 0: không thấy xu hướng biến thiên tuyến tính cùng chiều rõ rệt theo thước đo này.

Hiệp phương sai phụ thuộc đơn vị đo. Nếu đổi \(X\) từ giây sang mili giây, giá trị hiệp phương sai thay đổi theo hệ số 1000. Vì vậy, độ lớn của hiệp phương sai khó so sánh giữa các cặp biến có đơn vị khác nhau.

## 3. Hệ số tương quan Pearson

Để chuẩn hóa hiệp phương sai, ta chia cho độ lệch chuẩn của từng biến. Hệ số tương quan tổng thể Pearson là:

\[
\boxed{
\rho_{XY}=
\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y}
}
\]

với \(\sigma_X,\sigma_Y\) là độ lệch chuẩn của \(X,Y\), cả hai phải khác 0.

Hệ số tương quan mẫu Pearson:

\[
\boxed{
r=
\frac{\sum_{i=1}^{n}(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_{i=1}^{n}(x_i-\bar x)^2
\sum_{i=1}^{n}(y_i-\bar y)^2}}
}
\]

Hệ số \(r\) luôn nằm trong đoạn:

\[
-1\le r\le1
\]

### Diễn giải giá trị

| Giá trị tương quan | Diễn giải về quan hệ tuyến tính |
|---|---|
| \(r=1\) | Tương quan tuyến tính dương hoàn hảo |
| \(0<r<1\) | Xu hướng tuyến tính dương |
| \(r=0\) | Không có tương quan tuyến tính trong mẫu |
| \(-1<r<0\) | Xu hướng tuyến tính âm |
| \(r=-1\) | Tương quan tuyến tính âm hoàn hảo |

Không có ngưỡng phổ quát để gọi một hệ số là “yếu”, “vừa” hay “mạnh”. Cách diễn giải phụ thuộc lĩnh vực, độ nhiễu, phạm vi dữ liệu và mục tiêu nghiên cứu.

### Tương quan không đo mọi dạng quan hệ

Pearson đo mức độ liên hệ **tuyến tính**. Hai biến có thể liên hệ phi tuyến rất rõ nhưng \(r\) gần 0.

Ví dụ, nếu \(Y=X^2\) và \(X\) phân bố đối xứng quanh 0, mối liên hệ là xác định nhưng tương quan Pearson có thể bằng 0. Vì vậy cần xem biểu đồ phân tán, không chỉ nhìn một con số.

### Tương quan nhạy với ngoại lệ

Một vài điểm dữ liệu cực đoan có thể làm hệ số Pearson thay đổi đáng kể. Nên kiểm tra biểu đồ, nguồn gốc ngoại lệ và ảnh hưởng của chúng trước khi diễn giải.

## 4. Ví dụ tính tương quan

Giả sử ta ghi số giờ luyện tập và điểm bài kiểm tra của bốn người:

| Người | Giờ luyện tập \(x_i\) | Điểm \(y_i\) |
|---|---:|---:|
| A | 1 | 52 |
| B | 2 | 57 |
| C | 3 | 66 |
| D | 4 | 65 |

Trung bình:

\[
\bar x=\frac{1+2+3+4}{4}=2.5
\]

\[
\bar y=\frac{52+57+66+65}{4}=60
\]

Tổng tích độ lệch:

\[
\begin{aligned}
S_{XY}
&=\sum_i(x_i-\bar x)(y_i-\bar y)\\
&=(-1.5)(-8)+(-0.5)(-3)\\
&\quad +(0.5)(6)+(1.5)(5)\\
&=12+1.5+3+7.5\\
&=24
\end{aligned}
\]

Tổng bình phương độ lệch:

\[
S_{XX}=(-1.5)^2+(-0.5)^2+(0.5)^2+(1.5)^2=5
\]

\[
S_{YY}=(-8)^2+(-3)^2+6^2+5^2=134
\]

Do đó:

\[
r=\frac{24}{\sqrt{5\cdot134}}
\approx\boxed{0.927}
\]

Trong mẫu nhỏ này, giờ luyện tập và điểm có tương quan tuyến tính dương khá cao. Kết quả chỉ mô tả các quan sát; nó chưa chứng minh việc tăng giờ luyện tập chắc chắn gây ra mức tăng điểm tương ứng.

## 5. Một số giới hạn của hệ số tương quan

Khi diễn giải Pearson, cần nhớ:

- **Không có hướng nhân quả:** \(r\) không cho biết \(X\) gây ra \(Y\), \(Y\) gây ra \(X\), hay một biến khác tác động lên cả hai.
- **Không phát hiện đầy đủ phi tuyến:** \(r=0\) không có nghĩa hai biến độc lập.
- **Phụ thuộc phạm vi dữ liệu:** giới hạn mẫu vào một khoảng hẹp có thể làm tương quan yếu đi hoặc thay đổi.
- **Nhạy với ngoại lệ:** một vài quan sát có thể chi phối hệ số.
- **Không mô tả quan hệ có điều kiện:** tương quan gộp có thể khác tương quan trong từng nhóm.
- **Không đo mức thay đổi theo đơn vị:** hệ số chuẩn hóa không trực tiếp cho biết \(Y\) thay đổi bao nhiêu đơn vị khi \(X\) tăng một đơn vị.

Nếu dữ liệu có thứ tự nhưng quan hệ không tuyến tính hoặc có ngoại lệ, tương quan thứ hạng Spearman có thể phù hợp hơn. Spearman tính tương quan trên thứ hạng của các giá trị, đo xu hướng đơn điệu thay vì chỉ tuyến tính.

## 6. Hồi quy tuyến tính đơn

**Hồi quy tuyến tính** mô hình hóa giá trị trung bình có điều kiện của \(Y\) theo \(X\). Mô hình tuyến tính đơn thường viết:

\[
\boxed{Y_i=\beta_0+\beta_1X_i+\varepsilon_i}
\]

Trong đó:

- \(\beta_0\): hệ số chặn (intercept).
- \(\beta_1\): hệ số góc (slope).
- \(\varepsilon_i\): sai số hoặc phần biến thiên chưa được mô hình giải thích.

Mô hình cho giá trị dự đoán:

\[
\widehat y_i=\widehat\beta_0+\widehat\beta_1x_i
\]

Hệ số \(\widehat\beta_1\) cho biết mức thay đổi dự đoán của \(Y\) khi \(X\) tăng một đơn vị, theo đường hồi quy đã khớp.

### Ước lượng bình phương tối thiểu

Phương pháp bình phương tối thiểu thông thường (ordinary least squares, OLS) chọn đường thẳng làm nhỏ nhất tổng bình phương phần dư:

\[
\operatorname{SSE}(\beta_0,\beta_1)
=\sum_{i=1}^{n}
(y_i-\beta_0-\beta_1x_i)^2
\]

Nghiệm OLS:

\[
\boxed{
\widehat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}
=\frac{S_{XY}}{S_{XX}}
}
\]

\[
\boxed{\widehat\beta_0=\bar y-\widehat\beta_1\bar x}
\]

Đường hồi quy OLS có hệ số chặn đi qua điểm \((\bar x,\bar y)\).

### Liên hệ giữa tương quan và hệ số góc

Hệ số góc có thể viết:

\[
\widehat\beta_1=r\frac{s_Y}{s_X}
\]

Do đó dấu của hệ số góc trùng dấu tương quan Pearson trong hồi quy đơn có hệ số chặn, nếu cả hai biến có độ lệch chuẩn dương.

Tuy nhiên, \(r\) không bằng hệ số góc nói chung. \(r\) không có đơn vị, còn \(\widehat\beta_1\) có đơn vị “đơn vị \(Y\) trên một đơn vị \(X\)”.

## 7. Ví dụ khớp đường hồi quy

Sử dụng dữ liệu giờ luyện tập và điểm ở phần 4:

\[
\bar x=2.5,\quad \bar y=60,\quad
S_{XY}=24,\quad S_{XX}=5
\]

Hệ số góc:

\[
\widehat\beta_1=\frac{24}{5}=4.8
\]

Hệ số chặn:

\[
\widehat\beta_0=60-4.8(2.5)=48
\]

Đường hồi quy là:

\[
\boxed{\widehat y=48+4.8x}
\]

Diễn giải trong phạm vi dữ liệu: mô hình dự đoán điểm tăng trung bình 4.8 điểm cho mỗi giờ luyện tập tăng thêm một giờ. Đây là mô tả của đường hồi quy, chưa phải kết luận nhân quả.

Ví dụ, với \(x=3.5\) giờ:

\[
\widehat y=48+4.8(3.5)=64.8
\]

Dự đoán 64.8 là giá trị trung bình có điều kiện theo mô hình, không phải lời hứa điểm của một cá nhân cụ thể.

## 8. Phần dư và chẩn đoán mô hình

Phần dư (residual) của quan sát \(i\) là:

\[
\boxed{e_i=y_i-\widehat y_i}
\]

Phần dư cho biết quan sát thực tế cao hoặc thấp hơn giá trị mô hình dự đoán bao nhiêu.

Ta cần xem phần dư để kiểm tra liệu đường thẳng có mô tả dữ liệu hợp lý hay không.

### Các biểu đồ chẩn đoán thường dùng

1. **Phần dư theo giá trị dự đoán:** tìm dạng cong, hình phễu hoặc cụm có cấu trúc.
2. **Phần dư theo \(X\):** kiểm tra quan hệ phi tuyến còn sót lại.
3. **Biểu đồ Q–Q:** đánh giá mức độ gần chuẩn của phần dư khi cần suy luận mẫu nhỏ theo mô hình chuẩn.
4. **Phần dư theo thứ tự thời gian:** phát hiện tự tương quan hoặc thay đổi theo thời gian.
5. **Điểm ảnh hưởng:** xác định quan sát có thể làm thay đổi mạnh hệ số hồi quy.

### Một số giả thiết quan trọng

- **Dạng hàm phù hợp:** kỳ vọng có điều kiện \(E[Y\mid X]\) được mô hình hóa đủ tốt bằng dạng tuyến tính đang dùng.
- **Ngoại sinh:** \(E[\varepsilon\mid X]=0\) là điều kiện quan trọng để OLS có diễn giải không chệch theo mô hình.
- **Độc lập hoặc cấu trúc phụ thuộc được mô hình hóa:** cần cho nhiều công thức sai số chuẩn và kiểm định thông thường.
- **Phương sai có điều kiện không đổi:** \(\operatorname{Var}(\varepsilon\mid X)=\sigma^2\) hỗ trợ công thức sai số chuẩn cổ điển.
- **Không có đa cộng tuyến hoàn hảo:** trong hồi quy nhiều biến, các biến giải thích không được là tổ hợp tuyến tính hoàn hảo của nhau.

Phần dư chuẩn không phải điều kiện để OLS luôn tính được hệ số. Tính chuẩn thường được dùng để biện minh các suy luận chính xác trong mẫu nhỏ; với mẫu lớn, nhiều kết quả có thể dựa trên xấp xỉ tiệm cận nếu các điều kiện khác phù hợp.

## 9. Độ phù hợp và hệ số xác định \(R^2\)

Với hồi quy có hệ số chặn, tổng bình phương sai số:

\[
SSE=\sum_i(y_i-\widehat y_i)^2
\]

Tổng bình phương toàn phần:

\[
SST=\sum_i(y_i-\bar y)^2
\]

Hệ số xác định:

\[
\boxed{R^2=1-\frac{SSE}{SST}}
\]

Trong hồi quy tuyến tính đơn có hệ số chặn:

\[
\boxed{R^2=r^2}
\]

\(R^2\) mô tả tỷ lệ biến thiên của \(Y\) quanh trung bình được giải thích bởi mô hình trong mẫu theo cách phân rã bình phương này.

Ví dụ ở phần 4 có \(r\approx0.927\), nên:

\[
R^2\approx0.927^2\approx0.859
\]

Khoảng 85.9% biến thiên điểm số trong mẫu được mô hình tuyến tính đơn mô tả. Điều đó không có nghĩa 85.9% điểm số được “gây ra” bởi số giờ luyện tập.

### Giới hạn của \(R^2\)

- \(R^2\) cao không chứng minh mô hình đúng hoặc có quan hệ nhân quả.
- \(R^2\) thấp không nhất thiết làm mô hình vô dụng; một quan hệ nhỏ vẫn có thể quan trọng.
- Thêm biến giải thích thường không làm \(R^2\) giảm, kể cả khi biến mới không có giá trị thực chất.
- \(R^2\) trong mẫu không bảo đảm dự đoán tốt trên dữ liệu mới.
- So sánh \(R^2\) giữa các mô hình có biến kết quả hoặc tập dữ liệu khác nhau thường không có ý nghĩa trực tiếp.

Nên kết hợp \(R^2\) với phân tích phần dư, sai số dự đoán ngoài mẫu và mục tiêu nghiên cứu.

## 10. Hồi quy nhiều biến

Khi có nhiều yếu tố liên quan đến \(Y\), ta có thể dùng hồi quy tuyến tính nhiều biến:

\[
\boxed{
Y_i=\beta_0+\beta_1X_{i1}
+\beta_2X_{i2}+\cdots+\beta_pX_{ip}
+\varepsilon_i
}
\]

Hệ số \(\beta_j\) mô tả thay đổi trong giá trị dự đoán của \(Y\) khi \(X_j\) tăng một đơn vị và giữ các biến giải thích còn lại cố định.

Ví dụ, khi phân tích độ trễ máy chủ, ta có thể đưa vào:

- \(X_1\): số yêu cầu đồng thời.
- \(X_2\): kích thước payload.
- \(X_3\): tỷ lệ cache hit.
- \(X_4\): số lõi CPU đang được cấp.

Hồi quy nhiều biến có thể giúp điều chỉnh một số khác biệt quan sát được. Tuy nhiên, “giữ các biến khác cố định” là diễn giải mô hình; nó chỉ có ý nghĩa nhân quả nếu các giả thiết nhận dạng nhân quả phù hợp được đáp ứng.

### Đa cộng tuyến

Đa cộng tuyến xảy ra khi các biến giải thích có quan hệ tuyến tính mạnh. Hậu quả có thể là:

- Sai số chuẩn của hệ số lớn.
- Hệ số thay đổi mạnh khi thêm hoặc bỏ một biến.
- Khó tách riêng đóng góp của từng biến.

Đa cộng tuyến không nhất thiết làm mô hình mất khả năng dự đoán, nhưng làm diễn giải riêng lẻ các hệ số khó hơn.

### Điều chỉnh không đúng biến

Không phải cứ đưa càng nhiều biến vào hồi quy là càng giảm sai lệch. Nếu điều chỉnh một biến trung gian hoặc biến va chạm (collider) theo cấu trúc nhân quả, ta có thể tạo ra sai lệch mới. Việc chọn biến cần dựa trên câu hỏi và mô hình nhân quả, không chỉ dựa trên tương quan với \(Y\).

## 11. Tương quan không hàm ý nhân quả

Nếu \(X\) và \(Y\) tương quan, có nhiều cách giải thích:

1. \(X\) gây ra thay đổi ở \(Y\).
2. \(Y\) gây ra thay đổi ở \(X\).
3. Một biến thứ ba \(Z\) gây ảnh hưởng lên cả \(X\) và \(Y\).
4. Mối liên hệ xuất hiện do chọn mẫu, sai số đo hoặc ngẫu nhiên.
5. Quan hệ thật là phi tuyến hoặc thay đổi theo nhóm, khiến hệ số tương quan gộp gây hiểu nhầm.

Vì vậy, câu “\(X\) tương quan với \(Y\)” chỉ là phát biểu về mối liên hệ trong dữ liệu, không phải lời giải thích nguyên nhân.

### Ví dụ: tải máy chủ và độ trễ

Giả sử dữ liệu cho thấy số yêu cầu đồng thời \(X\) tăng thì độ trễ \(Y\) cũng tăng. Ta có thể nghĩ tăng số yêu cầu gây tăng độ trễ. Nhưng còn có thể:

- Một đợt chiến dịch làm tăng cả số yêu cầu và độ phức tạp truy vấn.
- Một tác vụ nền làm tăng tải CPU và đồng thời gây độ trễ.
- Máy chủ tự động mở rộng tài nguyên khi tải tăng, làm thay đổi quan hệ quan sát được.

Muốn kết luận tác động của số yêu cầu lên độ trễ, cần thiết kế đo hoặc phân tích kiểm soát được các yếu tố liên quan và xác định rõ cơ chế nhân quả.

## 12. Yếu tố gây nhiễu (confounding)

Một biến \(Z\) là **yếu tố gây nhiễu** nếu nó liên quan đến biến giải thích \(X\), tác động đến kết quả \(Y\), và không nằm trên đường tác động mà ta muốn đo theo cách định nghĩa câu hỏi nhân quả.

Sơ đồ đơn giản:

~~~text
       Z
      / \
     v   v
     X -> Y
~~~

Nếu bỏ qua \(Z\), mối liên hệ giữa \(X\) và \(Y\) có thể trộn lẫn tác động của \(X\) với ảnh hưởng của \(Z\).

### Ví dụ

Ta quan sát số giờ học \(X\) và điểm thi \(Y\). Năng lực nền tảng \(Z\) có thể:

- Ảnh hưởng đến số giờ một người cần để học.
- Ảnh hưởng đến kết quả bài thi.

Nếu không đo hoặc không xử lý \(Z\), hệ số giữa giờ học và điểm có thể không phản ánh đúng tác động của việc tăng thời gian học.

### Điều chỉnh yếu tố gây nhiễu

Nếu các yếu tố gây nhiễu được đo đầy đủ và mô hình phù hợp, ta có thể phân tầng hoặc điều chỉnh hồi quy. Nhưng điều chỉnh chỉ có hiệu lực dưới những giả thiết như không còn gây nhiễu chưa đo lường sau khi điều kiện hóa trên các biến đã chọn.

Không thể khẳng định “đã đưa vài biến vào hồi quy nên đã loại bỏ mọi yếu tố gây nhiễu”. Những biến không được đo, đo sai hoặc mô hình hóa sai vẫn có thể gây sai lệch.

## 13. Nghịch nhân quả và thiên lệch chọn mẫu

### Nghịch nhân quả

Nghịch nhân quả (reverse causality) xảy ra khi ta diễn giải \(X\) gây ra \(Y\), trong khi chiều tác động có thể ngược lại hoặc hai chiều.

Ví dụ, một nhóm có nhiều lỗi có thể tăng tần suất triển khai để sửa lỗi nhanh hơn; khi đó dữ liệu có thể cho thấy tần suất triển khai cao đi cùng số lỗi cao. Không thể kết luận triển khai thường xuyên làm tăng lỗi nếu chưa xác định thứ tự thời gian và cơ chế.

### Thiên lệch chọn mẫu

Thiên lệch chọn mẫu xảy ra khi cách đưa quan sát vào dữ liệu làm mẫu không còn đại diện cho quần thể hoặc tạo ra mối liên hệ không tồn tại trong quần thể.

Ví dụ, nếu chỉ phân tích những máy chủ đang hoạt động trong giờ cao điểm, ta có thể bỏ sót các máy chủ đã bị loại khỏi hệ thống do quá tải. Mối liên hệ giữa cấu hình và độ trễ trong mẫu còn lại có thể khác quan hệ trong toàn bộ hệ thống.

### Dữ liệu thiếu

Nếu xác suất thiếu dữ liệu phụ thuộc vào biến kết quả hoặc yếu tố liên quan, chỉ phân tích các hàng đầy đủ có thể gây sai lệch. Cần tìm hiểu cơ chế thiếu dữ liệu và chọn phương pháp xử lý phù hợp.

## 14. Nghịch lý Simpson

**Nghịch lý Simpson** xảy ra khi một xu hướng xuất hiện trong từng nhóm dữ liệu nhưng biến mất hoặc đảo chiều khi gộp các nhóm, thường do tỷ trọng nhóm khác nhau.

Ví dụ, một phương pháp xử lý có thể nhanh hơn phương pháp khác trong từng loại tác vụ riêng, nhưng lại có thời gian trung bình chậm hơn khi gộp toàn bộ vì phương pháp đó được dùng nhiều hơn cho các tác vụ vốn khó và chậm.

Điều này không phải lỗi số học. Trung bình tổng thể là trung bình có trọng số theo tỷ lệ từng nhóm; nếu tỷ trọng thay đổi, xu hướng gộp có thể đổi chiều.

### Cách phát hiện

1. Xác định các nhóm có ý nghĩa về mặt cơ chế hoặc thiết kế.
2. Tính mối liên hệ trong từng nhóm.
3. So sánh với mối liên hệ trên dữ liệu gộp.
4. Kiểm tra tỷ trọng của từng nhóm ở mỗi mức \(X\).
5. Giải thích xem nhóm đó là yếu tố gây nhiễu, biến trung gian hay chỉ là biến phân tầng mô tả.

Không phải mọi phân tầng đều nên được điều chỉnh. Vai trò nhân quả của biến phân nhóm cần được xác định trước khi diễn giải kết quả.

## 15. Suy luận nhân quả bằng kết quả tiềm năng

Một cách hình thức hóa câu hỏi nhân quả là **khung kết quả tiềm năng** (potential outcomes).

Với mỗi đơn vị \(i\), định nghĩa:

- \(Y_i(1)\): kết quả nếu đơn vị nhận can thiệp.
- \(Y_i(0)\): kết quả nếu đơn vị không nhận can thiệp.

Hiệu ứng nhân quả cá thể:

\[
\tau_i=Y_i(1)-Y_i(0)
\]

Hiệu ứng trung bình của can thiệp trong quần thể:

\[
\boxed{
\operatorname{ATE}=E[Y(1)-Y(0)]
}
\]

Vấn đề cơ bản là với cùng một đơn vị trong cùng thời điểm, ta chỉ quan sát được một trong hai kết quả tiềm năng. Kết quả còn lại là phản thực (counterfactual).

Do không thể quan sát đồng thời cả hai trạng thái cho cùng một đơn vị, suy luận nhân quả cần dùng nhóm so sánh và các giả thiết để ước lượng kết quả phản thực.

### Tương quan quan sát và hiệu ứng can thiệp

Chênh lệch:

\[
E[Y\mid X=1]-E[Y\mid X=0]
\]

không tự động bằng:

\[
E[Y(1)-Y(0)]
\]

Hai biểu thức chỉ trùng nhau dưới những điều kiện nhận dạng phù hợp. Nếu nhóm nhận can thiệp khác nhóm không nhận can thiệp về các yếu tố ảnh hưởng đến kết quả, chênh lệch quan sát có thể bị gây nhiễu.

## 16. Thí nghiệm ngẫu nhiên có đối chứng

Thiết kế ngẫu nhiên (randomized controlled experiment) phân bổ đơn vị vào nhóm can thiệp và nhóm đối chứng bằng cơ chế ngẫu nhiên.

Nếu phân bổ được thực hiện đúng, việc nhận can thiệp độc lập với các kết quả tiềm năng theo thiết kế. Khi đó, chênh lệch trung bình giữa hai nhóm có thể ước lượng hiệu ứng nhân quả trung bình, với các điều kiện bổ sung về tuân thủ, mất mẫu và cách đo kết quả.

### Ví dụ A/B testing

Một trang web muốn kiểm tra giao diện mới có làm tăng tỷ lệ hoàn tất đăng ký không:

1. Xác định đơn vị ngẫu nhiên hóa, chẳng hạn người dùng.
2. Phân ngẫu nhiên người dùng vào giao diện A hoặc B.
3. Định nghĩa trước kết quả, chẳng hạn có hoàn tất đăng ký trong phiên hay không.
4. Chạy thử nghiệm đủ lâu để quan sát chu kỳ hành vi phù hợp.
5. So sánh tỷ lệ kết quả giữa hai nhóm và tính độ bất định.

Nếu việc phân bổ, đo lường và phân tích được thực hiện đúng, khác biệt giữa hai nhóm có cơ sở nhân quả mạnh hơn tương quan quan sát thông thường.

### Các rủi ro trong thử nghiệm

- Người dùng thuộc cả hai nhóm do chia nhóm không ổn định.
- Người dùng trong nhóm này ảnh hưởng hành vi người dùng nhóm kia.
- Một nhóm bị mất dữ liệu nhiều hơn.
- Thử nghiệm dừng sớm sau khi thấy kết quả thuận lợi.
- Chọn nhiều chỉ số nhưng chỉ báo cáo chỉ số có ý nghĩa.
- Thay đổi hệ thống khác diễn ra đồng thời với thử nghiệm.

Ngẫu nhiên hóa không tự động sửa được lỗi đo lường, vi phạm giao thức hoặc vấn đề ngoại suy sang quần thể khác.

## 17. Nghiên cứu quan sát và các giả thiết nhận dạng

Trong nhiều tình huống, ta không thể phân bổ can thiệp ngẫu nhiên. Khi đó dữ liệu quan sát có thể được phân tích bằng hồi quy, phân tầng, ghép cặp hoặc các thiết kế bán thực nghiệm.

Một giả thiết quan trọng là **khả năng trao đổi có điều kiện** (conditional exchangeability): sau khi điều kiện hóa trên tập biến gây nhiễu \(Z\), việc nhận can thiệp không còn liên quan đến kết quả tiềm năng:

\[
Y(1),Y(0)\ \perp\ X\mid Z
\]

Để diễn giải nhân quả từ dữ liệu quan sát, thường cần thêm:

- **Nhất quán (consistency):** kết quả quan sát tương ứng với kết quả tiềm năng của can thiệp thực sự nhận.
- **Tính dương (positivity):** trong mọi nhóm \(Z\) liên quan, mỗi mức can thiệp cần có xác suất xuất hiện dương.
- **Không gây nhiễu chưa đo lường:** tập \(Z\) phải đủ để kiểm soát các nguyên nhân chung quan trọng của can thiệp và kết quả.
- **Đo lường và mô hình phù hợp:** biến được đo đủ chính xác, mô hình phân tích phản ánh đúng cấu trúc cần thiết.

Các giả thiết này không thể được chứng minh chỉ bằng việc một mô hình hồi quy có hệ số đẹp hoặc giá trị \(p\) nhỏ. Cần dựa vào hiểu biết lĩnh vực, thiết kế thu thập dữ liệu và phân tích độ nhạy.

## 18. Một số thiết kế bán thực nghiệm

Khi không thể ngẫu nhiên hóa, một số thiết kế tìm cách tạo ra nhóm so sánh đáng tin cậy hơn.

### Biến công cụ (instrumental variables)

Biến công cụ \(Z\) ảnh hưởng đến việc nhận can thiệp \(X\), nhưng không tác động trực tiếp đến kết quả \(Y\) và không liên quan đến các yếu tố gây nhiễu theo những điều kiện của thiết kế. Nếu các giả thiết về tính liên quan, độc lập và loại trừ được đáp ứng, biến công cụ có thể giúp nhận dạng một hiệu ứng nhân quả cho một nhóm đối tượng nhất định.

Tìm được biến có tương quan với \(X\) là chưa đủ; điều kiện loại trừ và độc lập thường khó kiểm chứng trực tiếp.

### Hồi quy gián đoạn (regression discontinuity)

Nếu việc nhận can thiệp được quyết định bởi một ngưỡng của biến chạy \(R\), ta có thể so sánh các đơn vị ngay hai phía ngưỡng. Khi các yếu tố khác thay đổi liên tục quanh ngưỡng và không bị thao túng, bước nhảy của kết quả tại ngưỡng có thể ước lượng hiệu ứng cục bộ.

Kết quả thường có hiệu lực gần ngưỡng, không nhất thiết đại diện cho mọi đơn vị.

### Sai khác trong sai khác (difference-in-differences)

Thiết kế này so sánh thay đổi theo thời gian ở nhóm được can thiệp với thay đổi ở nhóm đối chứng:

\[
\widehat\tau_{\text{DiD}}
=(\bar Y_{T,\text{sau}}-\bar Y_{T,\text{trước}})
-(\bar Y_{C,\text{sau}}-\bar Y_{C,\text{trước}})
\]

Giả thiết cốt lõi thường là xu hướng song song: nếu không có can thiệp, kết quả trung bình của hai nhóm sẽ thay đổi theo xu hướng tương tự. Cần kiểm tra thời điểm can thiệp, các cú sốc đồng thời và thay đổi thành phần nhóm.

Mỗi thiết kế có giả thiết riêng. Không có phương pháp nào tự động biến dữ liệu quan sát thành bằng chứng nhân quả nếu các giả thiết thiết kế bị vi phạm.

## 19. Giá trị p, khoảng tin cậy và ý nghĩa thực tiễn

Trong hồi quy và phân tích tương quan, ta thường thấy giá trị \(p\), khoảng tin cậy và kiểm định giả thuyết.

### Giá trị p

Giá trị \(p\) là xác suất, giả sử giả thuyết không và mô hình kiểm định đúng, thu được thống kê kiểm định ít nhất cực đoan như giá trị quan sát được.

Giá trị \(p\) không phải:

- Xác suất giả thuyết không đúng.
- Xác suất kết quả là do ngẫu nhiên theo nghĩa thông thường.
- Độ lớn của hiệu ứng.
- Bằng chứng tự động cho quan hệ nhân quả.

### Khoảng tin cậy

Khoảng tin cậy biểu diễn một tập giá trị tương thích với dữ liệu theo thủ tục suy luận đã chọn. Khoảng hẹp thường cho thấy ước lượng chính xác hơn trong khuôn khổ mô hình; khoảng rộng cho thấy còn nhiều bất định.

Khoảng tin cậy cho hệ số hồi quy chỉ có diễn giải nhân quả nếu mô hình và thiết kế hỗ trợ diễn giải đó. Nếu không, nó là khoảng bất định cho một tham số liên hệ thống kê.

### Ý nghĩa thống kê và ý nghĩa thực tiễn

Với mẫu rất lớn, một hiệu ứng nhỏ có thể có giá trị \(p\) rất thấp nhưng ít quan trọng về mặt vận hành. Ngược lại, hiệu ứng có ý nghĩa thực tiễn có thể chưa đạt ngưỡng thống kê khi mẫu nhỏ.

Nên báo cáo:

- Ước lượng hiệu ứng hoặc hệ số.
- Khoảng tin cậy.
- Kích thước mẫu và cách lấy mẫu.
- Đơn vị đo và mức thay đổi có ý nghĩa thực tế.
- Giả thiết, giới hạn và phân tích độ nhạy.

## 20. Dự đoán khác với giải thích nhân quả

Một mô hình có thể dự đoán \(Y\) rất tốt từ \(X\) mà không cho biết việc can thiệp vào \(X\) sẽ thay đổi \(Y\) ra sao.

Ví dụ, một hệ thống dự đoán rủi ro hỏng có thể dùng nhiệt độ, tiếng ồn và lịch sử bảo trì. Các biến này hữu ích cho dự đoán, nhưng không phải mọi biến dự báo đều là nguyên nhân có thể can thiệp.

Ngược lại, một biến có tác động nhân quả có thể không giúp dự đoán nhiều nếu biến thiên của nó nhỏ hoặc bị đo nhiễu.

Do đó:

- **Dự đoán:** mô hình có dự báo chính xác trên dữ liệu mới không?
- **Giải thích liên hệ:** biến nào đi cùng với biến kết quả?
- **Nhân quả:** điều gì sẽ thay đổi nếu ta chủ động can thiệp?

Ba mục tiêu cần tiêu chí đánh giá và thiết kế khác nhau.

## 21. Quy trình phân tích tương quan, hồi quy và nhân quả

Một quy trình thực hành có thể gồm:

1. **Đặt câu hỏi:** mô tả, dự đoán hay ước lượng tác động nhân quả?
2. **Định nghĩa biến:** xác định đơn vị đo, thời điểm đo và quần thể mục tiêu.
3. **Khám phá dữ liệu:** xem phân phối, dữ liệu thiếu, ngoại lệ và biểu đồ phân tán.
4. **Tính liên hệ:** dùng hiệp phương sai, Pearson hoặc Spearman tùy cấu trúc quan hệ.
5. **Khớp hồi quy:** xác định biến giải thích, dạng hàm và cách ước lượng.
6. **Chẩn đoán:** xem phần dư, phương sai thay đổi, phụ thuộc, điểm ảnh hưởng và khả năng dự đoán ngoài mẫu.
7. **Lập mô hình nhân quả:** xác định biến gây nhiễu, biến trung gian, biến va chạm và chiều thời gian.
8. **Chọn thiết kế:** ưu tiên ngẫu nhiên hóa khi khả thi; nếu dùng dữ liệu quan sát, nêu rõ giả thiết nhận dạng.
9. **Đánh giá độ bất định:** báo cáo hệ số, khoảng tin cậy, giá trị \(p\) đúng ngữ cảnh và kích thước hiệu ứng.
10. **Kiểm tra độ nhạy:** xem kết luận thay đổi ra sao khi đổi đặc tả, tập biến điều chỉnh hoặc cách xử lý dữ liệu.
11. **Giới hạn kết luận:** phân biệt điều dữ liệu cho thấy với điều chỉ đúng dưới giả thiết.

## 22. Những lỗi thường gặp

- **Đồng nhất tương quan với nhân quả:** hai biến cùng thay đổi không chứng minh biến này gây ra biến kia.
- **Diễn giải \(r=0\) là không có quan hệ:** có thể vẫn tồn tại quan hệ phi tuyến.
- **Dùng hệ số tương quan thay cho hệ số hồi quy:** hai đại lượng có thang đo và ý nghĩa khác nhau.
- **Diễn giải hệ số hồi quy ngoài phạm vi dữ liệu:** ngoại suy xa miền quan sát có thể không hợp lý.
- **Xem \(R^2\) cao là mô hình nhân quả tốt:** độ phù hợp trong mẫu không chứng minh cơ chế.
- **Bỏ qua biến gây nhiễu:** hệ số có thể phản ánh tác động của biến thứ ba.
- **Bỏ qua nghịch nhân quả:** kết quả có thể tác động ngược lên biến giải thích.
- **Chỉ phân tích dữ liệu đã chọn:** cơ chế chọn mẫu có thể tạo ra liên hệ giả.
- **Điều chỉnh mọi biến có sẵn:** điều chỉnh biến trung gian hoặc collider có thể gây sai lệch.
- **Coi giá trị \(p\) là xác suất giả thuyết đúng:** giá trị \(p\) được tính dưới giả thuyết và mô hình đã chọn.
- **Bỏ qua đơn vị đo:** hệ số góc phụ thuộc cách đo \(X,Y\), còn tương quan Pearson không phụ thuộc đổi đơn vị tuyến tính dương.
- **Chỉ nhìn kết quả gộp:** xu hướng trong từng nhóm có thể khác xu hướng tổng thể do nghịch lý Simpson.
- **Khẳng định đã loại bỏ mọi gây nhiễu sau hồi quy:** dữ liệu không đo được vẫn có thể gây sai lệch.

## 23. Tự kiểm tra

**Bài 1.** Hệ số tương quan Pearson \(r=-0.8\) cho biết điều gì?

Trong mẫu có mối liên hệ tuyến tính âm khá mạnh: \(X\) lớn thường đi cùng \(Y\) nhỏ. Nó không tự chứng minh \(X\) gây ra sự giảm của \(Y\).

**Bài 2.** Nếu \(r=0\), hai biến có nhất thiết độc lập không?

Không. \(r=0\) chỉ nói không có tương quan tuyến tính. Chúng có thể có quan hệ phi tuyến; chỉ trong một số họ phân phối đặc biệt, chẳng hạn phân phối chuẩn hai chiều, không tương quan mới suy ra độc lập.

**Bài 3.** Trong hồi quy đơn, hệ số góc OLS được tính thế nào?

\[
\widehat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}
\]

Nó biểu diễn thay đổi dự đoán của \(Y\) khi \(X\) tăng một đơn vị.

**Bài 4.** \(R^2=0.9\) có nghĩa 90% kết quả được gây ra bởi \(X\) không?

Không. Trong hồi quy có hệ số chặn, \(R^2\) mô tả tỷ lệ biến thiên của \(Y\) trong mẫu được mô hình giải thích theo phân rã bình phương. Nó không đo tỷ lệ nhân quả.

**Bài 5.** Một biến \(Z\) ảnh hưởng cả \(X\) và \(Y\). Nếu bỏ \(Z\), hệ số liên hệ \(X,Y\) có thể gặp vấn đề gì?

Có thể bị gây nhiễu do tác động của \(Z\) bị trộn vào mối liên hệ quan sát giữa \(X\) và \(Y\).

**Bài 6.** Vì sao thử nghiệm A/B ngẫu nhiên có cơ sở nhân quả mạnh hơn so sánh người tự chọn hai phiên bản?

Ngẫu nhiên hóa làm cho việc nhận phiên bản độc lập với các kết quả tiềm năng theo thiết kế, giúp hai nhóm có khả năng so sánh tốt hơn. Người tự chọn có thể khác nhau từ trước về nhiều yếu tố gây nhiễu.

**Bài 7.** Một mô hình dự đoán độ trễ rất tốt có chứng minh rằng thay đổi một biến đầu vào sẽ làm độ trễ thay đổi tương ứng không?

Không. Khả năng dự đoán không đủ để nhận dạng tác động can thiệp; cần thiết kế và giả thiết nhân quả.

**Bài 8.** Nghịch lý Simpson nhắc ta kiểm tra điều gì?

Cần so sánh mối liên hệ trong các nhóm có ý nghĩa với mối liên hệ gộp, đồng thời xem tỷ trọng nhóm và vai trò nhân quả của biến phân tầng.

Tương quan và hồi quy là công cụ quan trọng để mô tả, dự đoán và định lượng mối liên hệ trong dữ liệu. Nhưng suy luận nhân quả đòi hỏi xác định rõ can thiệp, nhóm so sánh, yếu tố gây nhiễu và các giả thiết nhận dạng. Một kết luận tốt cần phân biệt điều được quan sát, điều được mô hình hóa và điều chỉ có thể khẳng định khi thiết kế nghiên cứu hỗ trợ giả thiết nhân quả.