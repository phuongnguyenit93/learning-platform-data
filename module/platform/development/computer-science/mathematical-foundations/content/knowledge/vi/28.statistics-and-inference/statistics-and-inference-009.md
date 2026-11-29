# Sai lầm loại I, sai lầm loại II và lực kiểm định

Một thử nghiệm tính năng có thể kết luận có cải thiện khi thực tế không có. Nó cũng có thể bỏ lỡ một cải thiện thật vì dữ liệu quá ít hoặc quá biến động. Hai rủi ro này được mô tả bằng **sai lầm loại I**, **sai lầm loại II** và **lực kiểm định**.

Các khái niệm đó đánh giá một quy tắc quyết định trên những mẫu có thể thu được dưới mô hình. Chúng không nói xác suất giả thuyết đúng sau khi nhìn dữ liệu, và không biến một kết quả kiểm định riêng lẻ thành một kết luận chắc chắn.

Bài học xây dựng các định nghĩa, tính lực kiểm định trong một mô hình đơn giản và giải thích cách thiết kế thí nghiệm để phát hiện một tác động có ý nghĩa thực tế.

## 1. Kiểm định là một quy tắc quyết định dựa trên mẫu

Giả sử dữ liệu có phân phối phụ thuộc tham số \(\theta\). Hai giả thuyết chia không gian tham số thành các phần:

\[
H_0:\theta\in\Theta_0,
\qquad
H_1:\theta\in\Theta_1,
\]

với \(\Theta_0\cap\Theta_1=\varnothing\).

Một kiểm định quy định trước cách dùng mẫu để chọn một trong hai hành động:

- Bác bỏ \(H_0\).
- Không bác bỏ \(H_0\).

Với kiểm định không ngẫu nhiên hóa, có thể biểu diễn bằng:

\[
\varphi(X_1,\ldots,X_n)=
\begin{cases}
1,&\text{bác bỏ }H_0,\\
0,&\text{không bác bỏ }H_0.
\end{cases}
\]

**Miền bác bỏ** là tập các mẫu khiến \(\varphi=1\). Kết quả quyết định thay đổi giữa các mẫu ngay cả khi tham số thật không thay đổi.

### Ví dụ về cải thiện hiệu năng

Đặt \(\theta\) là mức cải thiện trung bình, đo theo quy ước số dương nghĩa là tốt hơn. Có thể xét:

\[
H_0:\theta\le0,
\qquad
H_1:\theta>0.
\]

Đây là kiểm định một phía cho cải thiện. Nếu quan tâm mọi thay đổi, gồm cả tốt lên và xấu đi, câu hỏi khác là:

\[
H_0:\theta=0,
\qquad
H_1:\theta\ne0.
\]

Cần xác định câu hỏi, chiều kiểm định và quy tắc ra quyết định trước khi dùng dữ liệu để lựa chọn kết luận thuận lợi.

## 2. Bốn trường hợp của quyết định và thực tế

| Tham số thật thuộc | Bác bỏ \(H_0\) | Không bác bỏ \(H_0\) |
|---|---|---|
| \(\Theta_0\): \(H_0\) đúng | Sai lầm loại I | Quyết định đúng đối với \(H_0\) |
| \(\Theta_1\): \(H_1\) đúng | Phát hiện đúng | Sai lầm loại II |

**Sai lầm loại I** xảy ra khi bác bỏ \(H_0\) trong khi \(H_0\) thực sự đúng. “Giả thuyết không” là tên gọi của \(H_0\), không phải một khẳng định rằng giả thuyết ấy sai.

**Sai lầm loại II** xảy ra khi không bác bỏ \(H_0\) dù tham số thật thuộc giả thuyết đối \(H_1\).

Trong ví dụ cải thiện:

- Loại I: tuyên bố có cải thiện khi \(\theta\le0\).
- Loại II: chưa phát hiện được cải thiện dù \(\theta>0\).

Tên “loại I” và “loại II” không tự xác định lỗi nào nghiêm trọng hơn. Hậu quả phụ thuộc ứng dụng và cách đặt giả thuyết. Nếu kiểm định được dùng để phát hiện suy giảm thay vì cải thiện, ý nghĩa vận hành của hai lỗi cũng đổi theo.

### 2.1. Một kết quả cụ thể không cho biết chắc có sai lầm hay không

Sau khi quan sát dữ liệu, ta biết quyết định nhưng thường không biết tham số thật. Vì vậy không thể chỉ nhìn một lần bác bỏ rồi xác định đó là phát hiện đúng hay sai lầm loại I.

Xác suất sai lầm được định nghĩa qua phân phối của các mẫu có thể xuất hiện. Nó đánh giá quy tắc, chứ không gắn một nhãn chắc chắn cho thực tế chưa biết của từng lần thử nghiệm.

## 3. Sai lầm loại I và mức ý nghĩa

Với một giá trị thật \(\theta\in\Theta_0\), xác suất sai lầm loại I là:

\[
P_\theta(\varphi=1).
\]

Một kiểm định có **mức** \(\alpha\) nếu:

\[
\boxed{
\sup_{\theta\in\Theta_0}P_\theta(\varphi=1)\le\alpha.
}
\]

Nghĩa là xác suất bác bỏ sai được kiểm soát không vượt \(\alpha\) cho mọi tham số thuộc \(H_0\), dưới những giả thiết của mô hình.

Nếu \(H_0\) chỉ có một giá trị tham số, điều kiện đơn giản thành:

\[
P_{\theta_0}(\text{bác bỏ }H_0)\le\alpha.
\]

Giá trị lớn nhất thực tế ở vế trái thường được gọi là kích thước của kiểm định. Một kiểm định mức 5% có thể có xác suất sai lầm loại I thấp hơn 5%, đặc biệt trong bài toán rời rạc mà không thể chọn ngưỡng đạt chính xác mọi mức mong muốn.

### 3.1. Diễn giải đúng mức 5%

Nếu áp dụng lặp lại quy tắc kiểm định hợp lệ trong những tình huống mà \(H_0\) đúng, mức 5% kiểm soát xác suất bác bỏ trong từng tình huống theo mô hình.

Nó không nói:

- Trong mọi nhóm đúng 100 thử nghiệm sẽ có đúng 5 sai lầm.
- Một kết quả đã bác bỏ có xác suất 5% là kết luận sai.
- Xác suất \(H_0\) đúng sau quan sát bằng 5%.
- Mọi quy trình xem dữ liệu nhiều lần rồi dừng khi thuận lợi vẫn giữ mức 5%.

Bảo đảm chỉ áp dụng cho toàn bộ quy tắc đã được phân tích, gồm thiết kế lấy mẫu, giả thiết phân phối, ngưỡng và cách quyết định.

## 4. Sai lầm loại II phụ thuộc tác động thật

Với \(\theta\in\Theta_1\), xác suất sai lầm loại II là:

\[
\boxed{\beta(\theta)=P_\theta(\varphi=0).}
\]

Đây thường là một **hàm của tham số**, không phải một con số duy nhất cho toàn bộ giả thuyết đối.

Ví dụ, kiểm định cải thiện có thể khó phát hiện mức tăng \(0{,}1\) đơn vị nhưng dễ phát hiện mức tăng 10 đơn vị. Nếu báo “xác suất loại II là 20%”, cần nói rõ đang xét tác động thật nào và các tham số khác như độ biến động, cỡ mẫu.

### 4.1. Lực kiểm định

Hàm lực kiểm định được định nghĩa bởi:

\[
\boxed{\pi(\theta)=P_\theta(\varphi=1).}
\]

Khi \(\theta\in\Theta_1\):

\[
\boxed{\pi(\theta)=1-\beta(\theta).}
\]

Lực kiểm định 80% tại một tác động cụ thể nghĩa là: nếu tác động đó thực sự tồn tại và các giả thiết đúng, quy tắc sẽ bác bỏ \(H_0\) với xác suất 80% qua các mẫu được lấy theo thiết kế.

Nó không phải xác suất tác động tồn tại, cũng không phải xác suất kết luận của một thí nghiệm đã quan sát là đúng.

### 4.2. Cùng một hàm, khác ý nghĩa theo vùng tham số

Hàm \(\pi(\theta)\) được định nghĩa trên cả không gian tham số:

- Trong \(\Theta_0\), nó là xác suất bác bỏ sai và bị chặn bởi mức kiểm định.
- Trong \(\Theta_1\), nó là xác suất phát hiện đúng, tức lực tại tác động đó.

Ta mong \(\pi\) nhỏ trên vùng không và lớn ở những tác động đối cần phát hiện. Không có yêu cầu rằng nó phải nhảy ngay từ 5% lên 80% khi tham số chỉ thay đổi một lượng vô cùng nhỏ qua ranh giới giả thuyết.

## 5. Mối đánh đổi khi thay mức ý nghĩa

Giữ nguyên dữ liệu, cỡ mẫu và cách xếp mức bằng chứng. Nếu thu hẹp miền bác bỏ để giảm \(\alpha\), thông thường lực kiểm định tại các tác động đối sẽ giảm: ít mẫu hơn dẫn tới bác bỏ, gồm cả những mẫu được tạo khi tác động thật tồn tại.

Ngược lại, nới rộng miền bác bỏ thường tăng lực nhưng làm tăng rủi ro loại I.

Đây là đánh đổi cho một thiết kế và họ quy tắc cố định. Không phải một định luật rằng không bao giờ giảm được cả hai lỗi. Có thể cải thiện cả hai bằng:

- Tăng lượng thông tin độc lập trong dữ liệu.
- Giảm sai số đo hoặc biến động không liên quan.
- Dùng thiết kế và phương pháp phân tích phù hợp hơn.

Mức ý nghĩa phải gắn với hậu quả quyết định. Không có một giá trị \(\alpha\) duy nhất tự động phù hợp cho mọi tình huống.

## 6. Ví dụ tính lực: trung bình chuẩn với độ lệch chuẩn đã biết

Xét mô hình minh họa:

\[
X_1,\ldots,X_n\text{ độc lập cùng }\mathcal N(\theta,\sigma^2),
\]

trong đó \(\sigma>0\) đã biết. Mỗi \(X_i\) là một phép đo mức cải thiện theo một đơn vị độc lập, tính bằng mili giây; số dương nghĩa là giảm được thời gian.

Trong mô hình này:

\[
\overline X\sim\mathcal N\left(\theta,\frac{\sigma^2}{n}\right).
\]

Xét:

\[
H_0:\theta\le0,
\qquad H_1:\theta>0.
\]

Gọi \(\Phi\) là CDF chuẩn tắc, \(z_q=\Phi^{-1}(q)\). Quy tắc mức \(\alpha\) bác bỏ khi:

\[
\boxed{
\overline X>z_{1-\alpha}\frac\sigma{\sqrt n}.
}
\]

Tại \(\theta=0\), xác suất vượt ngưỡng đúng bằng \(\alpha\). Với \(\theta<0\), phân phối dịch sang trái nên xác suất vượt ngưỡng nhỏ hơn. Vì thế quy tắc kiểm soát mức cho toàn bộ \(H_0\), không chỉ tại ranh giới.

### 6.1. Suy ra hàm lực

Nếu tác động thật là \(\theta=\delta>0\), thì:

\[
\begin{aligned}
\pi(\delta)
&=P_\delta\left(\overline X>z_{1-\alpha}\frac\sigma{\sqrt n}\right)\\
&=1-\Phi\left(z_{1-\alpha}-\frac{\delta\sqrt n}{\sigma}\right).
\end{aligned}
\]

Do đó:

\[
\boxed{
\pi(\delta)=\Phi\left(\frac{\delta\sqrt n}{\sigma}-z_{1-\alpha}\right),
}
\]

\[
\boxed{
\beta(\delta)=\Phi\left(z_{1-\alpha}-\frac{\delta\sqrt n}{\sigma}\right).
}
\]

Tỷ số \(\delta\sqrt n/\sigma\) đo tác động so với sai số chuẩn. Nó giải thích đồng thời vai trò của tác động, cỡ mẫu và độ biến động.

Công thức là chính xác dưới mô hình chuẩn với \(\sigma\) đã biết. Nếu thay \(\sigma\) bằng độ lệch chuẩn mẫu hoặc chỉ dựa vào xấp xỉ giới hạn trung tâm, phải dùng phương pháp và điều kiện tương ứng; không coi công thức trên là tự động chính xác.

## 7. Cùng một kiểm định, các tác động có lực khác nhau

Chọn:

\[
\alpha=0{,}05,\qquad n=25,\qquad\sigma=10\text{ ms}.
\]

Sai số chuẩn bằng 2 ms. Vì \(z_{0{,}95}\approx1{,}64485\), quy tắc bác bỏ là:

\[
\overline X>1{,}64485\times2\approx3{,}2897\text{ ms}.
\]

Hàm lực:

\[
\pi(\delta)=\Phi(\delta/2-1{,}64485).
\]

| Tác động thật \(\delta\) | Xác suất bác bỏ gần đúng | Diễn giải |
|---:|---:|---|
| 0 ms | 5,0% | Loại I tại ranh giới \(H_0\) |
| 2 ms | 25,9% | Khó phát hiện cải thiện nhỏ với thiết kế này |
| 5 ms | 80,4% | Lực khoảng 80% tại tác động 5 ms |
| 10 ms | 99,96% | Gần như luôn phát hiện tác động lớn theo mô hình |

Vì lực tại 5 ms khoảng 80,4%, xác suất loại II tại đúng tác động đó khoảng 19,6%. Cùng một thiết kế có xác suất loại II khoảng 74,1% tại tác động 2 ms.

Không thể gắn một con số 20% cho mọi tác động thuộc \(H_1\).

### 7.1. Tăng cỡ mẫu

Nếu tăng lên \(n=100\), giữ \(\alpha=0{,}05\), \(\sigma=10\), sai số chuẩn giảm còn 1 ms. Lực tại tác động 2 ms trở thành:

\[
\pi(2)=\Phi(2-1{,}64485)\approx0{,}639.
\]

Nó tăng từ khoảng 25,9% lên 63,9%, dù vẫn chưa đạt 80%. Lượng dữ liệu cần thiết phụ thuộc tác động mà thiết kế muốn phát hiện, không chỉ một nhãn “mẫu lớn”.

## 8. Lập kế hoạch cỡ mẫu từ tác động mục tiêu

Trong mô hình kiểm định một phía ở trên, muốn lực ít nhất \(1-\beta_0\) tại tác động mục tiêu \(\delta_*>0\), cần:

\[
\Phi\left(\frac{\delta_*\sqrt n}{\sigma}-z_{1-\alpha}\right)
\ge1-\beta_0.
\]

Vì \(\Phi\) tăng:

\[
\frac{\delta_*\sqrt n}{\sigma}
\ge z_{1-\alpha}+z_{1-\beta_0}.
\]

Với các mức thiết kế thông dụng có tổng phân vị dương:

\[
\boxed{
n\ge\left(
\frac{\sigma(z_{1-\alpha}+z_{1-\beta_0})}{\delta_*}
\right)^2.
}
\]

Làm tròn lên để có số mẫu nguyên.

Ví dụ, \(\sigma=10\) ms, \(\alpha=0{,}05\), lực mục tiêu 80%, \(\delta_*=5\) ms:

\[
n\ge\left(\frac{10(1{,}64485+0{,}84162)}5\right)^2
\approx24{,}73.
\]

Chọn \(n=25\) đáp ứng mục tiêu trong mô hình.

### 8.1. Tác động nhỏ nhất đáng phát hiện

Tác động mục tiêu nên có ý nghĩa với quyết định: mức giảm độ trễ, tăng tỷ lệ hoàn thành hoặc giảm chi phí nào đủ đáng để triển khai?

Không chọn tác động mục tiêu chỉ vì nó làm cỡ mẫu vừa với dữ liệu sẵn có. Nếu tác động quan trọng nhỏ hơn nhiều so với mức thiết kế phát hiện được, thử nghiệm có thể thường xuyên bỏ lỡ điều cần quan tâm.

Theo công thức, giảm tác động mục tiêu một nửa làm cỡ mẫu tăng bốn lần khi các yếu tố khác giữ nguyên. Giảm độ lệch chuẩn một nửa làm cỡ mẫu cần thiết giảm còn một phần tư.

Các công thức cho hai nhóm độc lập, dữ liệu ghép cặp, tỷ lệ nhị phân hoặc phân nhóm theo cụm có cấu trúc khác. Phải tính cỡ mẫu theo đúng đơn vị độc lập và thiết kế được dùng.

## 9. Kiểm định một phía và hai phía có mục tiêu khác nhau

Với mô hình chuẩn đã biết \(\sigma\), kiểm định hai phía:

\[
H_0:\theta=0,
\qquad H_1:\theta\ne0
\]

bác bỏ khi:

\[
\left|\frac{\overline X}{\sigma/\sqrt n}\right|>z_{1-\alpha/2}.
\]

Mức \(\alpha\) được chia cho hai đuôi. Với \(\delta>0\), lực là:

\[
\begin{aligned}
\pi(\delta)
={}&1-\Phi\left(z_{1-\alpha/2}-\frac{\delta\sqrt n}{\sigma}\right)\\
&+\Phi\left(-z_{1-\alpha/2}-\frac{\delta\sqrt n}{\sigma}\right).
\end{aligned}
\]

Kiểm định hai phía có khả năng phát hiện thay đổi theo cả hai hướng. Kiểm định một phía phân bổ miền bác bỏ vào một hướng đã định trước.

Không chọn hướng một phía sau khi thấy dấu tác động rồi dùng ngưỡng một phía như thể hướng đã được xác định trước. Cách lựa chọn đó là một quy tắc khác và có thể làm tăng xác suất loại I.

Nếu cần phát hiện cả suy giảm lẫn cải thiện để quyết định về tính năng, câu hỏi hai phía hoặc một thiết kế nhiều tiêu chí cần được lên kế hoạch rõ ràng. Không chỉ chọn loại kiểm định có lực lớn hơn trên kết quả đang nhìn thấy.

## 10. Không bác bỏ không chứng minh không có tác động

Một kết quả không bác bỏ có thể xuất hiện vì:

- Tác động thật bằng 0 hoặc thuộc vùng không.
- Tác động tồn tại nhưng nhỏ so với độ biến động và cỡ mẫu.
- Thiết kế ít thông tin hơn dự kiến vì mất dữ liệu hoặc phụ thuộc.

Nếu lực ở tác động đáng quan tâm chỉ là 25%, việc không phát hiện là kết quả rất thường gặp ngay cả khi tác động đó thật sự có mặt.

Cần xem đồng thời ước lượng độ lớn tác động và khoảng bất định phù hợp. Một khoảng rộng chứa cả tác động có lợi lớn lẫn bất lợi lớn cho thấy dữ liệu chưa phân biệt được các khả năng đó.

### 10.1. Muốn chứng minh tương đương phải đặt câu hỏi tương đương

Nếu mục tiêu là “khác biệt đủ nhỏ để coi hai phương án tương đương”, cần xác định biên thực tế \(\Delta>0\), rồi dùng phương pháp kiểm định tương đương hoặc khoảng tin cậy thích hợp.

Không bác bỏ giả thuyết “khác biệt bằng 0” không tương đương với việc chứng minh:

\[
-\Delta<\theta<\Delta.
\]

Hai câu hỏi đảo vai trò bằng chứng và có cấu trúc giả thuyết khác nhau.

## 11. Ý nghĩa thống kê khác ý nghĩa thực tế

Khi cỡ mẫu rất lớn, một tác động rất nhỏ có thể dễ bị phát hiện và cho kết quả có ý nghĩa thống kê. Điều đó không bảo đảm tác động đủ đáng để thay đổi sản phẩm hoặc hệ thống.

Ngược lại, một tác động có giá trị thực tế có thể chưa đạt ngưỡng bác bỏ trong mẫu nhỏ.

Một báo cáo hữu ích cần phân biệt:

| Đại lượng | Câu hỏi |
|---|---|
| Quyết định kiểm định | Dữ liệu có vượt ngưỡng bằng chứng đã đặt không? |
| Ước lượng tác động | Khác biệt được ước lượng lớn bao nhiêu, theo đơn vị nào? |
| Khoảng bất định | Những mức tác động nào còn phù hợp với dữ liệu và phương pháp? |
| Lực thiết kế | Nếu một tác động mục tiêu là thật, khả năng phát hiện của kế hoạch là bao nhiêu? |
| Hậu quả vận hành | Mức tác động nào đủ quan trọng cho quyết định? |

Không dùng riêng việc vượt ngưỡng ý nghĩa để thay thế toàn bộ đánh giá tác động và chi phí quyết định.

## 12. Mức ý nghĩa không phải xác suất một kết luận đã bác bỏ là sai

Xác suất loại I có dạng:

\[
P(\text{bác bỏ}\mid H_0\text{ đúng theo mô hình}).
\]

Một câu hỏi khác là:

\[
P(H_0\text{ đúng}\mid\text{bác bỏ}).
\]

Không được đổi chiều điều kiện. Trong khuôn khổ tần suất cơ sở, tham số không được gán xác suất sau quan sát chỉ từ mức ý nghĩa. Muốn hỏi xác suất về trạng thái giả thuyết qua một tập tình huống, cần thêm mô hình cho các trạng thái đó.

### Ví dụ minh họa vai trò tỷ lệ nền

Xét một mô hình gồm nhiều bài kiểm định có thể so sánh, trong đó 1% trường hợp thật sự có tác động thuộc loại đối đang xét, 99% thuộc \(H_0\). Giả sử xác suất bác bỏ trong nhóm không là 5%, lực trong nhóm có tác động là 80%.

Trên quy mô 10.000 trường hợp theo các tỷ lệ mô hình:

| Trạng thái | Bác bỏ | Không bác bỏ | Tổng |
|---|---:|---:|---:|
| Thuộc \(H_0\) | 495 | 9.405 | 9.900 |
| Có tác động đối | 80 | 20 | 100 |

Đây là bảng số lượng kỳ vọng theo mô hình, không phải bảo đảm một lần thực hiện cho đúng từng số.

Trong số 575 lần bác bỏ kỳ vọng, có 80 phát hiện đúng. Tỷ lệ có tác động khi đã bác bỏ theo mô hình pha trộn là:

\[
\frac{0{,}80\times0{,}01}
{0{,}80\times0{,}01+0{,}05\times0{,}99}
=\frac{80}{575}
\approx13{,}9\%.
\]

Ví dụ không nói mọi lĩnh vực có tỷ lệ nền 1%. Nó chỉ cho thấy mức ý nghĩa và lực chưa đủ để xác định xác suất đảo điều kiện nếu chưa biết cơ cấu các trường hợp.

## 13. Xem dữ liệu nhiều lần và thử nhiều giả thuyết

### 13.1. Nhiều kiểm định tạo thêm cơ hội bác bỏ sai

Nếu thực hiện \(m\) kiểm định độc lập, mọi \(H_0\) đều đúng và mỗi kiểm định có xác suất loại I đúng bằng \(\alpha\), xác suất có ít nhất một bác bỏ sai là:

\[
1-(1-\alpha)^m.
\]

Với \(m=20,\alpha=0{,}05\), giá trị khoảng 64,2%.

Công thức tích trên dùng độc lập. Nếu không biết cấu trúc phụ thuộc, vẫn có cận hợp:

\[
P(\text{ít nhất một bác bỏ sai})\le m\alpha,
\]

kết hợp với cận 1.

Một cách kiểm soát đơn giản cho họ \(m\) kiểm định cố định là dùng mức \(\alpha/m\) cho mỗi kiểm định. Cận hợp khi đó kiểm soát xác suất có ít nhất một sai lầm loại I trong họ không vượt \(\alpha\), khi các kiểm định thành phần hợp lệ. Đổi lại, ngưỡng chặt hơn có thể làm giảm lực nếu không tăng thông tin dữ liệu.

### 13.2. Xem tiến độ rồi dừng khi có ý nghĩa

Nếu kiểm định được thiết kế cho cỡ mẫu cố định, liên tục xem kết quả rồi dừng ngay khi vượt ngưỡng có thể làm xác suất bác bỏ sai cao hơn mức đã công bố.

Các lần xem không độc lập, nên không tự áp dụng công thức \(1-(1-\alpha)^m\) cho chúng. Phải phân tích toàn bộ quy tắc dừng hoặc dùng một phương pháp tuần tự có bảo đảm phù hợp.

Điểm cốt lõi: mức và lực là thuộc tính của **quy trình quyết định đầy đủ**, không phải chỉ một công thức tính thống kê ở thời điểm cuối cùng.

## 14. Tính lực để lập kế hoạch, không để đổi nghĩa kết quả đã có

Lực thiết kế được tính dưới một tác động giả định, độ biến động và kế hoạch lấy mẫu. Nó giúp xác định thử nghiệm có cơ hội hợp lý để phát hiện điều đáng quan tâm hay không.

Sau khi quan sát dữ liệu, việc lấy đúng tác động ước lượng rồi gọi kết quả là “lực quan sát” thường không cung cấp bằng chứng độc lập để xác nhận một kết quả không có ý nghĩa. Tác động ước lượng cũng biến động theo mẫu, và con số đó không biến thành xác suất \(H_0\) đúng.

Để diễn giải một thử nghiệm đã xong, nên báo cáo tác động ước lượng, khoảng bất định và các giới hạn thiết kế. Nếu tính lực theo nhiều kịch bản cho nghiên cứu tiếp theo, ghi rõ từng tác động giả định thay vì trình bày một giá trị duy nhất như sự thật đã biết.

Khi độ biến động hoặc tỷ lệ nền chưa rõ, phân tích độ nhạy theo các giá trị hợp lý giúp thấy kế hoạch thay đổi ra sao. Một con số cỡ mẫu chính xác nhiều chữ số không khắc phục được tham số đầu vào thiếu chắc chắn.

## 15. Quy trình thiết kế và kiểm tra

1. Xác định tham số, đơn vị phân tích và phạm vi tổng thể.
2. Viết \(H_0,H_1\), gồm chiều và biên thực tế nếu có.
3. Chọn mức loại I dựa trên hậu quả quyết định.
4. Chọn tác động mục tiêu và lực mong muốn tại tác động đó.
5. Mô hình hóa độ biến động, phụ thuộc, mất dữ liệu và đơn vị thông tin độc lập.
6. Tính cỡ mẫu hoặc lực theo đúng kiểm định, ghi rõ công thức chính xác hay xấp xỉ.
7. Đưa số lần xem dữ liệu, quy tắc dừng và số giả thuyết vào kế hoạch.
8. Khi báo cáo, giữ riêng quyết định kiểm định, độ lớn tác động và giới hạn suy luận.

Nếu cần mô phỏng để tính lực cho một thiết kế phức tạp, phải sinh dữ liệu dưới từng giá trị tham số đối cụ thể, chạy đúng quy trình quyết định rồi đếm tỷ lệ bác bỏ. Mô phỏng kiểm tra mô hình đã lập trình; nó không tự xác nhận mô hình phù hợp dữ liệu thật, và tỷ lệ mô phỏng cũng có sai số do số lần lặp hữu hạn.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Loại I là xác suất giả thuyết không đúng | Nó là bác bỏ khi \(H_0\) thực sự đúng |
| \(\alpha=5\%\) nghĩa là kết luận đã bác bỏ có 5% khả năng sai | Không đổi chiều điều kiện; cần thêm mô hình để hỏi xác suất về giả thuyết |
| \(\beta\) là một hằng số cho mọi tác động | Báo lực hoặc loại II tại tác động và thiết kế cụ thể |
| Lực 80% nghĩa là 80% dữ liệu cho thấy tác động | Nó là xác suất quy tắc bác bỏ qua các mẫu khi tác động giả định là thật |
| Không bác bỏ chứng minh không có tác động | Có thể kiểm định thiếu lực; xét ước lượng và khoảng bất định |
| Giảm \(\alpha\) không ảnh hưởng lực | Với cùng thiết kế và miền bác bỏ lồng nhau, lực thường giảm |
| Nhiều dòng log luôn tăng lực theo công thức độc lập | Cần xem đơn vị độc lập, cụm và bản ghi lặp |
| Chọn kiểm định một phía sau khi thấy chiều dữ liệu | Phải tính cả quy tắc lựa chọn; xác định chiều từ câu hỏi trước |
| Có ý nghĩa thống kê đồng nghĩa tác động đáng triển khai | Xem độ lớn, đơn vị và ngưỡng thực tế |
| Kiểm tra nhiều chỉ số hoặc dừng sớm vẫn giữ nguyên mức mỗi lần | Phải kiểm soát quy trình nhiều quyết định và cách dừng |

## 17. Bài tập tự kiểm tra

### Bài 1: phân loại sai lầm

Một kiểm định xét \(H_0\): không có cải thiện, \(H_1\): có cải thiện. Nếu cải thiện thật tồn tại nhưng kiểm định không bác bỏ, đó là loại sai lầm nào?

**Gợi ý lời giải:** Loại II. Xác suất của nó phụ thuộc mức cải thiện thật và thiết kế.

### Bài 2: lực và xác suất bỏ lỡ

Một thiết kế có lực 90% tại tác động 4 ms. Xác suất loại II tại đúng tác động đó là bao nhiêu? Có suy ra xác suất tác động 4 ms tồn tại là 90% không?

**Gợi ý lời giải:** Loại II bằng 10%. Không; lực là xác suất bác bỏ khi đã giả định tác động đó tồn tại.

### Bài 3: tính lực chuẩn một phía

Trong mô hình chuẩn đã biết \(\sigma=8\), lấy \(n=16\), kiểm định một phía mức 5%. Viết lực tại \(\delta=4\).

**Gợi ý lời giải:** Sai số chuẩn bằng 2. Lực là \(\Phi(4/2-1{,}64485)=\Phi(0{,}35515)\approx0{,}639\).

### Bài 4: tác động mục tiêu giảm một nửa

Trong công thức cỡ mẫu của kiểm định chuẩn một phía đã biết phương sai, giữ mức ý nghĩa, lực và độ lệch chuẩn. Nếu muốn phát hiện tác động nhỏ bằng một nửa, cỡ mẫu tính theo công thức đổi ra sao?

**Gợi ý lời giải:** Tăng bốn lần, vì cỡ mẫu tỷ lệ nghịch với bình phương tác động mục tiêu.

### Bài 5: nhiều kiểm định

Có 10 kiểm định đã định trước. Muốn dùng cận hợp để kiểm soát xác suất có ít nhất một bác bỏ sai không vượt 5%, có thể chọn mức mỗi kiểm định là bao nhiêu?

**Gợi ý lời giải:** Dùng mức \(0{,}05/10=0{,}005\) cho mỗi kiểm định. Lập luận cận hợp không cần độc lập giữa các kiểm định.

### Bài 6: không bác bỏ và tương đương

Một thử nghiệm không bác bỏ giả thuyết khác biệt bằng 0. Có thể kết luận khác biệt thực tế nằm trong \([-1,1]\) đơn vị không?

**Gợi ý lời giải:** Chưa. Cần phương pháp suy luận cho biên tương đương đã xác định; một kết quả không bác bỏ có thể đi kèm khoảng bất định rất rộng.

## 18. Những điều cần nắm vững

Loại I là bác bỏ khi \(H_0\) đúng; loại II là không bác bỏ khi tác động thuộc \(H_1\). Lực là xác suất phát hiện dưới một tác động đối cụ thể, bằng \(1-\beta\) tại tác động đó.

Thiết kế tốt gắn mức ý nghĩa, lực, tác động mục tiêu và cỡ mẫu với đúng mô hình dữ liệu. Khi diễn giải kết quả, phải phân biệt khả năng sai của quy trình với xác suất về giả thuyết, và phân biệt việc chưa phát hiện với bằng chứng cho một khác biệt đủ nhỏ.
