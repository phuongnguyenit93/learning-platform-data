# Cỡ mẫu, kích thước hiệu ứng và ý nghĩa thực tế

Hai thuật toán có thể khác nhau một lượng rất nhỏ nhưng cho kết quả kiểm định có ý nghĩa thống kê khi được đo trên một mẫu rất lớn. Ngược lại, một cải thiện đáng kể về thời gian xử lý có thể chưa được phát hiện rõ trong một thí nghiệm ít lượt chạy hoặc có biến động lớn.

Vì vậy, đánh giá kết quả thực nghiệm cần tách ba câu hỏi: **hiệu ứng lớn đến đâu, được ước lượng chính xác đến đâu, và có đủ giá trị thực tế hay không?** Cỡ mẫu ảnh hưởng độ chính xác và khả năng phát hiện hiệu ứng; nó không tự xác định mức cải thiện nào là đáng quan tâm.

## 1. Xác định đại lượng cần so sánh

Giả sử hai thuật toán được chạy trên cùng các đầu vào. Với đầu vào i, đặt:

\[
D_i=T_{\text{cũ},i}-T_{\text{mới},i}.
\]

Hiệu dương nghĩa là thuật toán mới nhanh hơn trên đầu vào đó. Tham số mục tiêu là:

\[
\Delta=\mathbb E[D_i].
\]

Nếu các đầu vào được lấy theo một phân bố đã định, \(\Delta\) là cải thiện trung bình theo phân bố ấy. Nó không tự mô tả mức cải thiện trên mọi đầu vào, cũng không phải chênh lệch giữa các thời gian trường hợp xấu nhất.

Từ n cặp quan sát, ước lượng:

\[
\widehat\Delta=\bar D_n=\frac1n\sum_{i=1}^{n}D_i.
\]

Trước khi bàn về cỡ mẫu, cần thống nhất:

- Đơn vị độc lập là đầu vào, lượt chạy hay một nhóm lượt chạy?
- Đại lượng cần tối ưu là trung bình, phân vị, xác suất lỗi hay thông lượng?
- Hướng hiệu được định nghĩa thế nào?
- Các đối tượng quan sát có đại diện cho phạm vi ứng dụng cần nghiên cứu không?

Một cỡ mẫu lớn cho sai đại lượng mục tiêu không giải quyết đúng câu hỏi ban đầu.

## 2. Kích thước hiệu ứng: độ lớn của khác biệt

**Kích thước hiệu ứng** là một đại lượng mô tả độ lớn tác động hoặc khác biệt đang quan tâm. Nó có thể giữ đơn vị gốc hoặc được chuẩn hóa.

### 2.1. Hiệu ứng theo đơn vị gốc

Ví dụ:

| Bài toán | Đại lượng hiệu ứng |
|---|---|
| So sánh thời gian trung bình | Chênh lệch 5 ms |
| So sánh xác suất lỗi | Giảm 0.002, tức 0.2 điểm phần trăm |
| So sánh bộ nhớ sử dụng | Giảm 20 MiB |
| So sánh phân vị thời gian | Chênh lệch phân vị thứ 99 |

Đơn vị gốc thường giúp đánh giá ý nghĩa ứng dụng. Một mức giảm 5 ms có thể quan trọng với một hệ thống cần phản hồi rất nhanh nhưng ít tác động với một công việc chạy hàng giờ.

Với xác suất, cần phân biệt thay đổi tuyệt đối và tương đối. Giảm từ 0.02 xuống 0.01 là:

- Giảm tuyệt đối 0.01, tức 1 điểm phần trăm.
- Giảm tương đối 50% so với mức ban đầu.

Hai cách diễn đạt cùng mô tả một thay đổi nhưng dùng mẫu số khác nhau. Chỉ ghi “giảm 1%” có thể gây hiểu nhầm về đại lượng đã được tính.

### 2.2. Hiệu ứng chuẩn hóa

Với các hiệu ghép cặp D có độ lệch chuẩn \(\sigma_D>0\), một hiệu ứng chuẩn hóa là:

\[
\boxed{d=\frac{\Delta}{\sigma_D}.}
\]

Nó đo cải thiện trung bình theo đơn vị biến động giữa các hiệu. Đây là một quy ước cho dữ liệu ghép cặp. Trong bài toán hai mẫu độc lập, có thể dùng một độ lệch chuẩn chuẩn hóa khác, chẳng hạn độ lệch chuẩn chung theo một mô hình phương sai bằng nhau. Phải nói rõ mẫu số đang dùng.

Hai hiệu ứng có cùng số ms nhưng độ biến động khác nhau sẽ có d khác nhau. Ngược lại, cùng một d có thể tương ứng những thay đổi đơn vị gốc rất khác nhau.

Hiệu ứng chuẩn hóa hữu ích khi so sánh độ lớn tương đối với biến động, nhưng không tự cho biết lợi ích vận hành. Những nhãn định tính như nhỏ, vừa, lớn cần được diễn giải theo bối cảnh; chúng không thay thế một ngưỡng có ý nghĩa của bài toán.

## 3. Cỡ mẫu tác động qua sai số chuẩn

Giả sử các \(D_i\) độc lập, cùng phân phối, có phương sai hữu hạn \(\sigma_D^2\). Khi đó:

\[
\mathbb E[\bar D_n]=\Delta,
\]

\[
\boxed{\operatorname{SE}(\bar D_n)=\frac{\sigma_D}{\sqrt n}.}
\]

Tăng n làm trung bình lấy mẫu bớt biến động trong mô hình đó. Độ lệch chuẩn \(\sigma_D\) của một hiệu riêng lẻ không bị chia nhỏ; chỉ độ lệch chuẩn của thống kê trung bình giảm.

Nếu chưa biết \(\sigma_D\), có thể ước lượng SE bằng \(s_D/\sqrt n\) theo thiết kế phù hợp. Sai số chuẩn ước lượng vẫn thay đổi theo mẫu.

Quan hệ căn bậc hai dẫn đến:

| Muốn SE thay đổi | Hệ số cần thay đổi n, nếu \(\sigma_D\) giữ nguyên |
|---|---:|
| Giảm một nửa | Tăng 4 lần |
| Giảm còn một phần ba | Tăng 9 lần |
| Giảm còn một phần mười | Tăng 100 lần |

Tăng dữ liệu mang lại độ chính xác tốt hơn nhưng hiệu quả không tăng tuyến tính theo n.

Điều kiện độc lập cần được giữ rõ. Với các lượt phụ thuộc:

\[
\operatorname{Var}(\bar D_n)
=\frac1{n^2}\left(
\sum_i\operatorname{Var}(D_i)
+2\sum_{i<j}\operatorname{Cov}(D_i,D_j)
\right).
\]

Số dòng dữ liệu không tự bảo đảm SE giảm theo \(1/\sqrt n\).

## 4. Kích thước hiệu ứng khác ý nghĩa thống kê

Một thống kê chuẩn hóa cho giả thuyết \(H_0:\Delta=0\), khi \(\sigma_D\) đã biết, là:

\[
Z=\frac{\bar D_n}{\sigma_D/\sqrt n}.
\]

Tại một giá trị quan sát:

\[
\boxed{z_{\text{obs}}=\frac{\widehat\Delta}{\sigma_D}\sqrt n.}
\]

Cùng một chênh lệch và mức biến động, tăng n làm độ lớn thống kê tăng. Vì vậy, một hiệu ứng nhỏ có thể được phân biệt với 0 khi n đủ lớn.

### 4.1. Ví dụ hiệu ứng rất nhỏ nhưng được đo chính xác

Giả sử các hiệu ghép cặp độc lập, cùng phân phối chuẩn, với \(\sigma_D=10\) ms đã biết. Quan sát n bằng 10000 và:

\[
\widehat\Delta=0.25\text{ ms}.
\]

Khi đó:

\[
\operatorname{SE}=\frac{10}{100}=0.1\text{ ms},
\qquad z_{\text{obs}}=2.5.
\]

Kiểm định hai phía cho \(H_0:\Delta=0\) có p-value khoảng 0.0124, nhỏ hơn 0.05. Khoảng tin cậy chuẩn 95% tương ứng là:

\[
0.25\pm1.96\cdot0.1=[0.054,0.446]\text{ ms}.
\]

Giả sử trước khi đo, bài toán đã xác định cần cải thiện ít nhất 2 ms mới đáng triển khai. Kết quả trên cho bằng chứng khác 0 trong mô hình, nhưng mức cải thiện ước lượng rất nhỏ so với ngưỡng 2 ms; cả khoảng đã tính cũng nằm dưới ngưỡng đó.

Không có mâu thuẫn: kiểm định khác 0 và đánh giá mức cải thiện đủ giá trị là hai câu hỏi khác nhau.

### 4.2. Ví dụ hiệu ứng có thể quan trọng nhưng dữ liệu chưa đủ chính xác

Vẫn dùng mô hình chuẩn với \(\sigma_D=10\) ms, nhưng n bằng 25 và quan sát:

\[
\widehat\Delta=3\text{ ms}.
\]

Ta có SE bằng 2 ms và thống kê Z bằng 1.5. p-value hai phía khoảng 0.1336, nên không bác bỏ ở mức 0.05. Khoảng tin cậy 95% là:

\[
3\pm1.96\cdot2=[-0.92,6.92]\text{ ms}.
\]

Khoảng này gồm cả 0 và những cải thiện vượt 2 ms. Kết quả chưa đủ chính xác để phân biệt giữa nhiều mức tác động khác nhau. Không bác bỏ khác biệt bằng 0 không chứng minh hiệu ứng bằng 0 hoặc không đáng quan tâm.

## 5. Đặt ngưỡng ý nghĩa thực tế trước khi tính cỡ mẫu

Gọi \(\delta_* >0\) là mức cải thiện nhỏ nhất đáng quan tâm theo đơn vị gốc. Nó có thể dựa trên:

- Yêu cầu độ trễ hoặc tài nguyên của hệ thống.
- Chi phí thay đổi, triển khai và bảo trì.
- Tác động tích lũy ở quy mô sử dụng đã xác định.
- Những đánh đổi với độ chính xác, bộ nhớ hoặc độ tin cậy.

Ngưỡng này không được suy ra chỉ từ p-value. Nó thuộc câu hỏi ứng dụng.

Cần phân biệt hai mục tiêu thiết kế:

1. **Phát hiện một hiệu ứng có độ lớn \(\delta_*\):** ví dụ kiểm định \(H_0:\Delta\le0\) với công suất mong muốn khi \(\Delta=\delta_*\).
2. **Chứng minh hiệu ứng vượt ngưỡng \(\delta_*\):** kiểm định \(H_0:\Delta\le\delta_*\) so với \(H_1:\Delta>\delta_*\).

Hai mục tiêu có giả thuyết không khác nhau. Cỡ mẫu đủ để phát hiện một hiệu ứng 2 ms so với 0 chưa tự đủ để có bằng chứng hiệu ứng lớn hơn 2 ms.

Nếu muốn chứng minh vượt ngưỡng 2 ms, thiết kế công suất cần chọn một giá trị đối cụ thể lớn hơn 2 ms. Độ khó phụ thuộc khoảng cách từ giá trị đối ấy đến ngưỡng 2 ms.

## 6. Công suất: khả năng phát hiện một hiệu ứng cụ thể

Một kiểm định có mức ý nghĩa \(\alpha\) giới hạn nguy cơ bác bỏ sai trong phía giả thuyết không. Với một giá trị đối cụ thể \(\Delta_1\), **công suất** là:

\[
\boxed{\pi(\Delta_1)=P_{\Delta_1}(\text{bác bỏ }H_0).}
\]

Ký hiệu \(\beta(\Delta_1)=1-\pi(\Delta_1)\) là xác suất không bác bỏ tại hiệu ứng đó.

Công suất phụ thuộc:

- Cỡ mẫu và thiết kế lấy mẫu.
- Độ biến động của đại lượng được so sánh.
- Hiệu ứng thật đang giả định.
- Mức ý nghĩa và hướng kiểm định.
- Quy tắc kiểm định cụ thể.

Không có một công suất duy nhất cho toàn bộ giả thuyết đối nếu chưa nói hiệu ứng nào. Một kiểm định có thể phát hiện tốt hiệu ứng lớn nhưng phát hiện kém hiệu ứng nhỏ.

Công suất không phải xác suất giả thuyết đối đúng sau khi xem dữ liệu. Nó là xác suất một quy tắc đưa ra bác bỏ khi một mô hình đối đã được giữ cố định.

## 7. Suy ra cỡ mẫu trong một mô hình chuẩn đơn giản

Giả sử các \(D_i\) độc lập, cùng phân phối:

\[
D_i\sim\mathcal N(\Delta,\sigma_D^2),
\]

với \(\sigma_D>0\) đã biết. Xét kiểm định một phía:

\[
H_0:\Delta\le\Delta_0,
\qquad H_1:\Delta>\Delta_0.
\]

Chọn thống kê:

\[
Z=\frac{\bar D_n-\Delta_0}{\sigma_D/\sqrt n},
\]

và bác bỏ khi \(Z>z_{1-\alpha}\), với \(z_q=\Phi^{-1}(q)\) là phân vị chuẩn tắc.

Giả sử muốn công suất ít nhất \(1-\beta\) khi:

\[
\Delta_1=\Delta_0+\delta,\qquad\delta>0.
\]

Dưới giá trị này, Z có phân phối chuẩn với phương sai 1 và trung bình \(\delta\sqrt n/\sigma_D\). Vì vậy:

\[
\begin{aligned}
\pi(\Delta_1)
&=1-\Phi\left(z_{1-\alpha}
-\frac{\delta\sqrt n}{\sigma_D}\right)\\
&=\Phi\left(\frac{\delta\sqrt n}{\sigma_D}-z_{1-\alpha}\right).
\end{aligned}
\]

Với các mức thông thường làm tổng phân vị bên dưới dương, yêu cầu công suất cho:

\[
\frac{\delta\sqrt n}{\sigma_D}
\ge z_{1-\alpha}+z_{1-\beta}.
\]

Do đó:

\[
\boxed{
n\ge\left(
\frac{(z_{1-\alpha}+z_{1-\beta})\sigma_D}{\delta}
\right)^2.
}
\]

Lấy số nguyên bằng cách làm tròn lên. Công thức này đến từ kiểm định chuẩn một phía đã nêu; nó không phải công thức cỡ mẫu dùng cho mọi bài toán.

### 7.1. Ví dụ thiết kế phát hiện cải thiện

Chọn \(\Delta_0=0\), muốn phát hiện cải thiện \(\delta=5\) ms với công suất 80%, mức một phía 0.05, và giả sử \(\sigma_D=20\) ms đã biết.

Dùng:

\[
z_{0.95}\approx1.645,
\qquad z_{0.8}\approx0.842.
\]

Cỡ mẫu theo công thức xấp xỉ số là:

\[
n\ge\left(\frac{(1.645+0.842)20}{5}\right)^2
\approx98.96.
\]

Chọn n bằng 99 cặp theo mô hình này. Đó là số **cặp đầu vào**, mỗi cặp cần cả phép đo thuật toán cũ và mới.

Kết luận công suất đúng với giá trị đối 5 ms và giả định phương sai đã cho. Nó không bảo đảm thí nghiệm thực tế sẽ bác bỏ hoặc hiệu ứng thật bằng 5 ms.

### 7.2. Các đánh đổi theo bình phương

Từ công thức:

\[
n\propto\frac{\sigma_D^2}{\delta^2}
\]

khi mức ý nghĩa và công suất mục tiêu giữ nguyên.

- Muốn phát hiện hiệu ứng nhỏ bằng một nửa, cần khoảng bốn lần số cặp.
- Nếu độ lệch chuẩn tăng gấp đôi, cần khoảng bốn lần số cặp.
- Giảm mức ý nghĩa hoặc tăng công suất mục tiêu thường làm cỡ mẫu yêu cầu tăng.

Độ khó được điều khiển bởi khoảng cách giữa giá trị đối dùng để thiết kế và biên giả thuyết không, so với độ biến động của quan sát.

## 8. Khi thay mô hình, công thức cỡ mẫu cũng thay đổi

### 8.1. Kiểm định hai phía

Với kiểm định hai phía mức \(\alpha\) trong mô hình chuẩn trên, một công thức thiết kế thường dùng là:

\[
n\approx\left(
\frac{(z_{1-\alpha/2}+z_{1-\beta})\sigma_D}{\delta}
\right)^2.
\]

Đây là một xấp xỉ quen thuộc cho công suất hai phía; công suất chính xác còn bao gồm cả hai miền đuôi. Thay phân vị một phía bằng hai phía làm yêu cầu cỡ mẫu lớn hơn trong những thiết kế thông thường cùng hiệu ứng và công suất mục tiêu.

Với các con số 20 ms, 5 ms, mức hai phía 0.05 và công suất 80%, công thức cho khoảng 126 cặp. Không được chọn hướng một phía chỉ để giảm n sau khi đã xem hướng chênh lệch của dữ liệu.

### 8.2. Hai nhóm độc lập

Nếu hai nhóm độc lập, mỗi nhóm có m quan sát và cùng phương sai \(\sigma^2\), thì:

\[
\operatorname{SE}(\bar X-\bar Y)=\sigma\sqrt{\frac2m}.
\]

Công thức thiết kế hai phía tương ứng thường có dạng xấp xỉ:

\[
m\approx\frac{2\sigma^2(z_{1-\alpha/2}+z_{1-\beta})^2}{\delta^2}.
\]

m là cỡ mẫu **mỗi nhóm**; tổng số quan sát là 2m. Nó khác công thức cho m cặp và dùng phương sai quan sát khác phương sai của hiệu ghép cặp.

Ghép cặp có thể giảm biến động khi độ khó đầu vào làm cả hai phép đo cùng tăng hoặc giảm:

\[
\sigma_D^2=\sigma_{\text{cũ}}^2+\sigma_{\text{mới}}^2
-2\operatorname{Cov}(T_{\text{cũ}},T_{\text{mới}}).
\]

Cần giữ đúng cặp quan sát và kiểm soát các tác động của thứ tự chạy. Không thể giả định một mức giảm phương sai nếu thiết kế không tạo ra quan hệ đó.

### 8.3. Phương sai chưa biết và đại lượng khác trung bình

Nếu phương sai chưa biết, phép kiểm định và thiết kế thường cần hiệu chỉnh hoặc dùng phân phối t, phương pháp số hay mô phỏng theo mô hình đã nêu. Ước lượng độ biến động từ một mẫu thăm dò nhỏ có thể thiếu ổn định; nên xét nhiều giả định hợp lý thay vì coi một con số là chắc chắn.

Nếu mục tiêu là tỉ lệ, phân vị hoặc một thống kê khác, công thức sai số chuẩn và công suất có thể khác hẳn. Một thiết kế đủ chính xác cho trung bình chưa tự đủ để ước lượng phân vị thứ 99 hoặc một xác suất lỗi rất nhỏ.

## 9. Chọn cỡ mẫu theo độ chính xác ước lượng

Không phải mọi thí nghiệm đều đặt mục tiêu bác bỏ một giả thuyết. Ta có thể muốn một khoảng ước lượng đủ hẹp.

Trong mô hình chuẩn với \(\sigma_D\) đã biết, khoảng tin cậy hai phía mức \(1-\alpha\) cho \(\Delta\) có nửa độ rộng:

\[
h=z_{1-\alpha/2}\frac{\sigma_D}{\sqrt n}.
\]

Muốn nửa độ rộng không vượt \(h_0>0\):

\[
\boxed{n\ge\left(\frac{z_{1-\alpha/2}\sigma_D}{h_0}\right)^2.}
\]

Ví dụ, \(\sigma_D=20\) ms, khoảng 95% cần nửa độ rộng không quá 2 ms:

\[
n\ge\left(\frac{1.96\cdot20}{2}\right)^2=384.16.
\]

Chọn n bằng 385 cặp theo các con số làm tròn này.

Thiết kế theo độ rộng và thiết kế theo công suất trả lời hai mục tiêu khác nhau. Một bên xác định mức chính xác mong muốn của ước lượng; bên kia xác định khả năng bác bỏ một giả thuyết tại hiệu ứng được giả định.

Các khoảng chỉ có ý nghĩa bao phủ theo mô hình và thiết kế đã dùng. Một khoảng hẹp không tự khắc phục thiên lệch đo lường hay chọn mẫu sai.

## 10. Đọc kết quả cùng ngưỡng thực tế

Giả sử cải thiện dương là tốt và ngưỡng đáng quan tâm là \(\delta_*>0\). Khi báo cáo một khoảng ước lượng, có thể xem vị trí của nó so với cả 0 và \(\delta_*\):

| Vị trí minh họa của khoảng | Điều cần chú ý |
|---|---|
| Toàn bộ nằm trên \(\delta_*\) | Dữ liệu hỗ trợ một cải thiện vượt ngưỡng theo phương pháp khoảng đã dùng |
| Trên 0 nhưng dưới \(\delta_*\) | Có thể phân biệt với 0 nhưng mức cải thiện còn nhỏ so với ngưỡng |
| Chứa 0 và cả những giá trị vượt \(\delta_*\) | Chưa phân biệt được không cải thiện với cải thiện đủ lớn |
| Hẹp quanh 0 và nằm trong vùng dung sai đã định | Có thể phù hợp với mục tiêu đánh giá tính tương đương, cần đúng thủ tục suy luận |

Bảng là cách đọc mức tác động, không thay thế định nghĩa của khoảng tin cậy hoặc một kiểm định tương đương.

Nên báo cùng nhau:

- Định nghĩa hiệu ứng và hướng hiệu.
- Giá trị ước lượng theo đơn vị gốc.
- Khoảng hoặc mức sai số theo phương pháp cụ thể.
- Ngưỡng có ý nghĩa thực tế và lý do chọn.
- Cỡ mẫu, đơn vị độc lập và thiết kế ghép cặp hay độc lập.

Chỉ báo một p-value có thể làm mất thông tin về độ lớn, độ chính xác và giá trị ứng dụng của tác động.

## 11. Dữ liệu lớn không loại bỏ mọi nguồn sai lệch

### 11.1. Phụ thuộc và lặp giả

Nếu 10000 yêu cầu trong cùng một lượt đều chịu một tác động chung, chúng không nhất thiết tương đương 10000 lượt độc lập. Một mô hình:

\[
D_i=\Delta+Z+\varepsilon_i,
\]

với nhiễu chung Z và nhiễu riêng độc lập, cho:

\[
\operatorname{Var}(\bar D_n)=\operatorname{Var}(Z)
+\frac{\operatorname{Var}(\varepsilon_i)}n.
\]

Tăng n trong cùng nhóm không loại bỏ phần nhiễu chung. Dùng công thức độc lập có thể tạo sai số chuẩn quá nhỏ và một cảm giác chính xác không có cơ sở.

### 11.2. Thiên lệch đo lường và chọn mẫu

Nếu công cụ đo lệch một lượng cố định, thu thêm dữ liệu không tự làm lượng lệch biến mất. Nếu chỉ chọn các lượt thuận lợi, trung bình có thể được ước lượng rất chính xác cho nhóm đó nhưng không đại diện tổng thể mục tiêu.

Cỡ mẫu giải quyết dao động lấy mẫu trong một mô hình, không thay thế thiết kế đúng và chất lượng quan sát.

### 11.3. Nhiều phép kiểm định và quy tắc dừng

Nếu thử nhiều chỉ tiêu rồi chỉ chọn kết quả có ý nghĩa, hoặc liên tục tăng mẫu cho tới khi p-value vượt qua ngưỡng mong muốn, quy trình không còn là kiểm định cỡ mẫu cố định dùng trong công thức ban đầu.

Các thiết kế nhiều phép kiểm định hoặc thu mẫu tuần tự cần kiểm soát sai lầm theo toàn quy trình. Không nên giữ nguyên bảo đảm của một kiểm định đơn lẻ sau khi thay đổi cách lựa chọn và dừng theo dữ liệu.

Việc thí nghiệm kết thúc vì đủ độ chính xác, vì đạt số quan sát hay theo một quy tắc tuần tự là một phần của thiết kế cần được nêu rõ.

## 12. Lập kế hoạch trước khi thu dữ liệu

Một quy trình phù hợp gồm:

1. **Chọn mục tiêu:** tác động nào, trên nhóm đầu vào nào, theo đơn vị nào?
2. **Đặt mức đáng quan tâm:** \(\delta_*\) hoặc dung sai theo nhu cầu thực tế.
3. **Xác định thiết kế:** ghép cặp, hai nhóm độc lập, theo nhóm hoặc theo thời gian.
4. **Ước lượng mức biến động:** dùng cơ sở phù hợp và xét sự không chắc chắn của con số này.
5. **Chọn tiêu chí:** công suất tại hiệu ứng cụ thể hoặc độ rộng khoảng ước lượng.
6. **Tính cỡ mẫu theo mô hình:** ghi rõ chính xác hay xấp xỉ, số mỗi nhóm hay số cặp.
7. **Nêu quy tắc thu mẫu và dừng:** xác định cách xử lý quan sát thiếu hoặc lượt đo không hợp lệ.
8. **Báo cáo tác động và độ chính xác:** diễn giải cùng ngưỡng thực tế thay vì chỉ kết luận có ý nghĩa hay không.

Nếu có những lượt đo thiếu, số đối tượng cần thu ban đầu có thể lớn hơn số hoàn chỉnh cần phân tích. Tuy nhiên, thu thêm số lượng không tự sửa sai lệch nếu dữ liệu thiếu liên quan chính đại lượng đang nghiên cứu. Cơ chế thiếu cũng cần được hiểu trong mô hình.

Phân tích độ nhạy theo vài mức hiệu ứng và độ biến động thường giúp thấy kế hoạch phụ thuộc vào giả định nào. Nếu hiệu ứng thật nhỏ hơn mức thiết kế, công suất thực tế có thể thấp hơn mục tiêu.

Không nên dùng hiệu ứng quan sát từ chính dữ liệu rồi tính lại một con số công suất để coi đó là bằng chứng độc lập bổ sung cho kết quả đã thấy. Khoảng ước lượng và phân tích thiết kế theo những hiệu ứng có ý nghĩa đã xác định sẽ cho thông tin rõ hơn về điều còn chưa biết.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi p-value nhỏ nghĩa là tác động lớn | Mức bằng chứng còn phụ thuộc SE và n | Báo kích thước hiệu ứng theo đơn vị gốc |
| Coi không bác bỏ nghĩa là không có lợi ích | Mẫu có thể chưa đủ chính xác | Xem khoảng và công suất tại mức tác động quan tâm |
| Chọn ngưỡng thực tế từ kết quả thuận lợi | Thay đổi câu hỏi sau quan sát | Xác định tiêu chí ứng dụng trước khi diễn giải |
| Coi phát hiện khác 0 là chứng minh vượt \(\delta_*\) | Hai giả thuyết không khác nhau | Đặt đúng ngưỡng trong giả thuyết cần kiểm tra |
| Tăng n gấp đôi để giảm SE một nửa | Quan hệ theo căn n | Cần khoảng bốn lần n nếu các điều kiện giữ nguyên |
| Dùng số quan sát làm số đơn vị độc lập | Có thể có nhiễu chung hoặc lặp giả | Phản ánh cấu trúc nhóm và hiệp phương sai |
| Dùng một công thức cỡ mẫu cho mọi thống kê | SE và công suất phụ thuộc mô hình | Xác định đúng trung bình, tỉ lệ hay phân vị |
| Nhầm số cặp với tổng số phép đo | Sai quy mô thu thập | Ghi rõ n là số cặp, mỗi nhóm hay tổng |
| Coi công suất là xác suất giả thuyết đối đúng | Đảo điều kiện xác suất | Hiểu nó là xác suất bác bỏ tại hiệu ứng đã giả định |
| Thu mẫu đến khi có ý nghĩa nhưng dùng bảo đảm cỡ mẫu cố định | Quy tắc dừng đã thay đổi | Thiết kế và hiệu chỉnh đúng thủ tục tuần tự |

## 14. Bài tập tự kiểm tra

### Bài 1: Thay đổi cỡ mẫu

SD của một hiệu ghép cặp là 12 ms. Với 36 cặp độc lập, SE trung bình là bao nhiêu? Cần bao nhiêu cặp để SE bằng 1 ms trong cùng mô hình?

**Lời giải:** SE bằng \(12/\sqrt{36}=2\) ms. Muốn SE bằng 1 cần \(n=12^2=144\) cặp, gấp bốn lần.

### Bài 2: Hiệu ứng thô và chuẩn hóa

Cải thiện trung bình \(\Delta=3\) ms, SD của hiệu bằng 15 ms. Tính d. Chỉ từ d có thể kết luận cải thiện có giá trị thực tế không?

**Lời giải:** \(d=3/15=0.2\). Không thể kết luận giá trị thực tế nếu chưa biết yêu cầu, chi phí và ngưỡng quan tâm theo bài toán.

### Bài 3: Điểm phần trăm và phần trăm tương đối

Xác suất lỗi giảm từ 0.04 xuống 0.03. Mức giảm tuyệt đối và tương đối là bao nhiêu?

**Lời giải:** Giảm tuyệt đối 0.01, tức 1 điểm phần trăm. Giảm tương đối \((0.04-0.03)/0.04=25\%\).

### Bài 4: Đọc khoảng cùng ngưỡng thực tế

Một cải thiện được ước lượng có khoảng từ 0.1 đến 0.5 ms, trong khi mức đáng quan tâm đã đặt là 2 ms. Có nên coi việc khoảng không chứa 0 là đủ chứng minh đạt mục tiêu 2 ms không?

**Lời giải:** Không. Khoảng nằm trên 0 nhưng toàn bộ vẫn dưới 2 ms. Câu hỏi khác 0 không đồng nhất với câu hỏi vượt mức cải thiện cần thiết.

### Bài 5: Thiết kế để chứng minh vượt ngưỡng

Muốn kiểm tra \(H_0:\Delta\le2\) ms và thiết kế công suất tại \(\Delta_1=5\) ms. Khoảng cách \(\delta\) trong công thức cỡ mẫu một phía là 5 hay 3 ms?

**Lời giải:** Là \(5-2=3\) ms. Công suất phụ thuộc khoảng cách từ giá trị đối đến biên giả thuyết không.

### Bài 6: Nhiều quan sát cùng trạng thái

Một triệu phép đo dùng chung một tác động ngẫu nhiên Z với phương sai dương. Có thể bỏ Z vì số dòng rất lớn rồi dùng ngay công thức SE độc lập không?

**Lời giải:** Không. Phần phương sai chung có thể còn nguyên trong trung bình khi số dòng tăng. Cần mô hình các nhóm độc lập và ảnh hưởng của Z trước khi tính SE hoặc cỡ mẫu.

## 15. Các điểm cần ghi nhớ

Kích thước hiệu ứng mô tả độ lớn khác biệt; cỡ mẫu ảnh hưởng độ chính xác và công suất; ý nghĩa thực tế phụ thuộc mục tiêu ứng dụng. Một kết quả có ý nghĩa thống kê có thể có tác động nhỏ, còn một kết quả chưa có ý nghĩa có thể vẫn chưa loại trừ tác động đáng quan tâm.

Trong mô hình trung bình độc lập có phương sai hữu hạn, SE giảm theo căn n. Cỡ mẫu để phát hiện một khoảng cách hiệu ứng thường tăng theo bình phương độ biến động và nghịch đảo bình phương khoảng cách đó. Công thức cụ thể phải gắn với giả thuyết, thiết kế và phân phối tham chiếu đã chọn.

Đánh giá thực nghiệm cần báo cả hiệu ứng theo đơn vị gốc, độ chính xác và ngưỡng ứng dụng. Tăng số quan sát không thay thế việc chọn đúng tổng thể, xử lý phụ thuộc và giữ đúng quy tắc thu mẫu của bài toán.