# Phương sai, độ lệch chuẩn và phép biến đổi tuyến tính

Hai hệ thống có thể cùng thời gian phản hồi trung bình 10 ms nhưng hoạt động rất khác nhau. Một hệ thống gần như luôn trả về quanh 10 ms; hệ thống kia luân phiên giữa phản hồi rất nhanh và rất chậm. Kỳ vọng giống nhau chưa mô tả mức dao động quanh kỳ vọng.

**Phương sai** đo trung bình bình phương độ lệch khỏi kỳ vọng. **Độ lệch chuẩn** là căn bậc hai của phương sai, giúp diễn đạt độ phân tán theo cùng đơn vị với đại lượng gốc.

Bài học xây dựng hai khái niệm, chứng minh quy tắc đổi thang và dịch chuyển, đồng thời giải thích vì sao phương sai của tổng còn phụ thuộc vào quan hệ giữa các thành phần.

## 1. Từ độ lệch có dấu đến bình phương độ lệch

Giả sử biến ngẫu nhiên \(X\) có kỳ vọng \(\mu=\mathbb E[X]\). Độ lệch của một kết quả khỏi trung bình là:

\[
X-\mu.
\]

Nếu chỉ lấy trung bình độ lệch có dấu, ta luôn nhận:

\[
\mathbb E[X-\mu]=\mathbb E[X]-\mu=0.
\]

Độ lệch dương và âm triệt tiêu nhau, nên kết quả này không cho biết độ phân tán.

Bình phương khắc phục sự triệt tiêu đó: mọi độ lệch đều trở thành không âm và độ lệch lớn được nhấn mạnh hơn.

Trong bài, ta giả sử các biến được dùng trong công thức phương sai hữu hạn có mômen bậc hai hữu hạn:

\[
\mathbb E[X^2]<\infty.
\]

Điều kiện này bảo đảm kỳ vọng tồn tại hữu hạn và phương sai hữu hạn. Nếu điều kiện không thỏa, cần xem riêng sự tồn tại của kỳ vọng và phương sai, thay vì tự áp dụng mọi phép biến đổi đại số.

## 2. Định nghĩa phương sai và độ lệch chuẩn

Phương sai của \(X\) là:

\[
\boxed{\operatorname{Var}(X)=\mathbb E[(X-\mathbb E[X])^2].}
\]

Độ lệch chuẩn là:

\[
\boxed{\sigma_X=\sqrt{\operatorname{Var}(X)}.}
\]

Với biến rời rạc:

\[
\operatorname{Var}(X)
=\sum_x(x-\mu)^2P(X=x).
\]

Với biến có mật độ \(f_X\):

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f_X(x)\,dx,
\]

khi tích phân hữu hạn.

Hai công thức đều là trung bình bình phương độ lệch, với trọng số được xác định bởi phân phối. Không tự coi mọi giá trị của \(X\) có trọng số bằng nhau.

### 2.1. Tính không âm

Vì \((X-\mu)^2\ge0\):

\[
\operatorname{Var}(X)\ge0,
\qquad\sigma_X\ge0.
\]

Một kết quả phương sai âm là dấu hiệu tính sai hoặc sai số số học; nó không thể là phương sai chính xác của một biến có mômen bậc hai hữu hạn.

### 2.2. Khi nào phương sai bằng 0?

\[
\operatorname{Var}(X)=0
\quad\Longleftrightarrow\quad
P(X=\mu)=1.
\]

Nghĩa là biến bằng một hằng số với xác suất 1. Trong mô hình tổng quát, vẫn có thể có các kết quả thuộc tập xác suất bằng không mà biến nhận giá trị khác; kết luận chính xác là “gần chắc chắn”.

Trong một không gian mẫu hữu hạn mà mọi kết quả có xác suất dương, phương sai bằng 0 buộc mọi kết quả đều cho cùng giá trị.

## 3. Ví dụ hai phân phối có cùng trung bình

Xét hai biến thời gian, tính bằng mili giây:

- \(X\) nhận 9 và 11, mỗi giá trị xác suất \(1/2\).
- \(Y\) nhận 0 và 20, mỗi giá trị xác suất \(1/2\).

Cả hai có kỳ vọng:

\[
\mathbb E[X]=\mathbb E[Y]=10.
\]

Nhưng:

\[
\operatorname{Var}(X)
=\frac12(9-10)^2+\frac12(11-10)^2=1,
\]

\[
\operatorname{Var}(Y)
=\frac12(0-10)^2+\frac12(20-10)^2=100.
\]

Do đó:

| Đại lượng | \(X\) | \(Y\) |
|---|---:|---:|
| Trung bình | 10 ms | 10 ms |
| Phương sai | 1 ms² | 100 ms² |
| Độ lệch chuẩn | 1 ms | 10 ms |

Biến \(Y\) dao động rộng hơn quanh cùng một trung bình.

Độ lệch chuẩn không phải giá trị lớn nhất của độ lệch, cũng không phải trung bình trị tuyệt đối độ lệch. Nó được định nghĩa bằng bình phương rồi mới lấy căn, nên nhạy hơn với những độ lệch lớn.

## 4. Công thức mômen: phương sai bằng mômen bậc hai trừ bình phương kỳ vọng

Khai triển:

\[
(X-\mu)^2=X^2-2\mu X+\mu^2.
\]

Dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\operatorname{Var}(X)
&=\mathbb E[X^2]-2\mu\mathbb E[X]+\mu^2\\
&=\mathbb E[X^2]-2\mu^2+\mu^2.
\end{aligned}
\]

Vì vậy:

\[
\boxed{\operatorname{Var}(X)=\mathbb E[X^2]-(\mathbb E[X])^2.}
\]

Đừng nhầm:

\[
\mathbb E[X^2]
\qquad\text{và}\qquad
(\mathbb E[X])^2.
\]

Chúng bằng nhau chỉ khi phương sai bằng 0, trong điều kiện mômen hữu hạn đang xét.

### Ví dụ Bernoulli

Nếu \(X\sim\operatorname{Bernoulli}(p)\), thì \(X^2=X\). Do đó:

\[
\mathbb E[X^2]=\mathbb E[X]=p,
\]

\[
\boxed{\operatorname{Var}(X)=p-p^2=p(1-p).}
\]

Phương sai lớn nhất bằng \(1/4\) tại \(p=1/2\), và bằng 0 tại \(p=0,1\).

## 5. Dịch chuyển không làm đổi độ phân tán

Cho \(Y=X+b\), với \(b\) là hằng số. Kỳ vọng mới là:

\[
\mathbb E[Y]=\mu+b.
\]

Độ lệch mới:

\[
Y-\mathbb E[Y]
=(X+b)-(\mu+b)
=X-\mu.
\]

Do đó:

\[
\boxed{\operatorname{Var}(X+b)=\operatorname{Var}(X).}
\]

Độ lệch chuẩn cũng giữ nguyên.

Ví dụ, nếu mọi lần xử lý được cộng thêm một chi phí cố định 3 ms, trung bình tăng 3 ms nhưng khoảng cách của từng kết quả tới trung bình không đổi.

Điều này chỉ đúng khi phần cộng là hằng số. Một chi phí khởi động biến động ngẫu nhiên có thể làm thay đổi phương sai và còn có thể phụ thuộc vào chi phí ban đầu.

## 6. Đổi thang làm phương sai đổi theo bình phương hệ số

Cho \(Y=aX\), với \(a\) là hằng số thực. Khi đó:

\[
\mathbb E[Y]=a\mu,
\]

\[
Y-\mathbb E[Y]=a(X-\mu).
\]

Bình phương và lấy kỳ vọng:

\[
\operatorname{Var}(aX)
=\mathbb E[a^2(X-\mu)^2]
=a^2\operatorname{Var}(X).
\]

Vậy:

\[
\boxed{\operatorname{Var}(aX)=a^2\operatorname{Var}(X),}
\]

\[
\boxed{\sigma_{aX}=|a|\sigma_X.}
\]

Giá trị tuyệt đối rất quan trọng khi \(a<0\): đổi dấu phản chiếu phân phối, nhưng không tạo một độ lệch chuẩn âm.

### 6.1. Biến đổi tổng quát \(aX+b\)

Kết hợp đổi thang và dịch chuyển:

\[
\boxed{\mathbb E[aX+b]=a\mathbb E[X]+b,}
\]

\[
\boxed{\operatorname{Var}(aX+b)=a^2\operatorname{Var}(X),}
\]

\[
\boxed{\sigma_{aX+b}=|a|\sigma_X.}
\]

Về thuật ngữ, \(aX+b\) thường được gọi là biến đổi affine; khi \(b=0\) mới là tuyến tính theo nghĩa đại số chặt chẽ. Trong các bài toán đổi đơn vị và hiệu chỉnh số đo, cả hai dạng thường được xét cùng nhau.

Nếu \(a=0\), biến đầu ra bằng hằng số \(b\), nên phương sai và độ lệch chuẩn đều bằng 0.

### 6.2. Ví dụ hệ số âm

Biết \(\mathbb E[X]=10\), \(\operatorname{Var}(X)=9\). Đặt:

\[
Y=20-2X.
\]

Khi đó:

\[
\mathbb E[Y]=20-2\times10=0,
\]

\[
\operatorname{Var}(Y)=(-2)^2\times9=36,
\qquad\sigma_Y=6.
\]

Hằng số 20 làm đổi vị trí trung tâm, còn hệ số \(-2\) làm khoảng cách tới trung tâm tăng gấp đôi và đảo chiều trục giá trị.

## 7. Đơn vị của phương sai và độ lệch chuẩn

Nếu \(X\) có đơn vị giây, thì:

- \(\mathbb E[X]\) có đơn vị giây.
- \(\operatorname{Var}(X)\) có đơn vị giây bình phương.
- \(\sigma_X\) có đơn vị giây.

Ví dụ, một thời gian có trung bình \(0{,}2\) giây và độ lệch chuẩn \(0{,}03\) giây. Đổi sang mili giây:

\[
Y=1000X.
\]

Suy ra:

\[
\mathbb E[Y]=200\text{ ms},
\qquad\sigma_Y=30\text{ ms},
\]

\[
\operatorname{Var}(Y)
=1000^2\times0{,}03^2
=900\text{ ms}^2.
\]

Không nhân phương sai chỉ với 1.000. Nó phải đổi theo bình phương hệ số, vì đơn vị cũng được bình phương.

Cũng không so sánh trực tiếp phương sai theo giây bình phương với phương sai theo mili giây bình phương như thể chúng cùng đơn vị. Hai giá trị số rất khác có thể mô tả chính xác cùng mức dao động vật lý.

## 8. Chuẩn hóa không đồng nghĩa biến thành phân phối chuẩn

Nếu \(\sigma_X>0\), đặt:

\[
Z=\frac{X-\mu}{\sigma_X}.
\]

Áp dụng công thức affine:

\[
\mathbb E[Z]=0,
\qquad\operatorname{Var}(Z)=1.
\]

Biến \(Z\) không có đơn vị và đo độ lệch theo số đơn vị độ lệch chuẩn.

Tuy nhiên, trung bình 0 và phương sai 1 không đủ để kết luận:

\[
Z\sim\mathcal N(0,1).
\]

Ví dụ, nếu \(X\) nhận \(-1,1\) đều, nó đã có trung bình 0 và phương sai 1, nhưng vẫn chỉ nhận hai giá trị. Nó không phải biến có mật độ chuẩn.

Nếu ban đầu \(X\) có phân phối chuẩn không suy biến, phép chuẩn hóa cho chuẩn tắc. Với phân phối khác, chuẩn hóa giữ lại hình dạng phân phối theo phép đổi thang và dịch chuyển, không tự tạo hình dạng chuông.

Khi \(\sigma_X=0\), công thức chuẩn hóa không được định nghĩa vì chia cho 0. Trường hợp đó phải xử lý như một biến hằng gần chắc chắn.

## 9. Phương sai của tổng cần hiệp phương sai

Cho \(X,Y\) có mômen bậc hai hữu hạn. Đặt:

\[
\mu_X=\mathbb E[X],
\qquad\mu_Y=\mathbb E[Y].
\]

Hiệp phương sai được định nghĩa bởi:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[(X-\mu_X)(Y-\mu_Y)].
\]

Tương đương:

\[
\operatorname{Cov}(X,Y)
=\mathbb E[XY]-\mathbb E[X]\mathbb E[Y].
\]

Khai triển bình phương độ lệch của tổng cho:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

Tổng quát:

\[
\boxed{
\operatorname{Var}(aX+bY+c)
=a^2\operatorname{Var}(X)
+b^2\operatorname{Var}(Y)
+2ab\operatorname{Cov}(X,Y).
}
\]

Đặc biệt:

\[
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
\]

Không được suy ra phương sai tuyến tính từ tính tuyến tính của kỳ vọng. Phép bình phương tạo thêm tích chéo, chính là nguồn gốc của số hạng hiệp phương sai.

## 10. Các kiểu phụ thuộc tạo độ biến động khác nhau

### 10.1. Hai biến độc lập

Nếu \(X,Y\) độc lập và có mômen bậc hai hữu hạn:

\[
\operatorname{Cov}(X,Y)=0.
\]

Vì vậy:

\[
\operatorname{Var}(X+Y)=\operatorname{Var}(X)+\operatorname{Var}(Y).
\]

Độ lệch chuẩn của tổng là:

\[
\boxed{\sigma_{X+Y}=\sqrt{\sigma_X^2+\sigma_Y^2},}
\]

không phải \(\sigma_X+\sigma_Y\) nói chung.

Nếu hai thành phần độc lập có độ lệch chuẩn 3 ms và 4 ms, tổng có độ lệch chuẩn 5 ms, thay vì 7 ms.

### 10.2. Cùng biến động hoàn toàn

Nếu \(Y=X\):

\[
\operatorname{Var}(X+Y)
=\operatorname{Var}(2X)=4\operatorname{Var}(X).
\]

Cộng hai phương sai riêng chỉ cho \(2\operatorname{Var}(X)\), thiếu một nửa kết quả. Hiệp phương sai lúc này bằng \(\operatorname{Var}(X)\).

### 10.3. Triệt tiêu hoàn toàn

Nếu \(Y=-X\), tổng bằng 0, nên phương sai tổng bằng 0. Hiệp phương sai âm bù đúng hai phương sai riêng.

Ba trường hợp cho thấy biết phương sai của từng biến chưa đủ để biết phương sai tổng. Quan hệ giữa các biến quyết định chúng khuếch đại hay giảm bớt độ dao động của nhau.

## 11. Không tương quan chưa chắc độc lập

Hiệp phương sai bằng 0 là đủ để cộng phương sai của hai biến, nhưng không chứng minh độc lập.

Cho \(X\) nhận \(-1,0,1\) đều, đặt \(Y=X^2\). Ta có:

\[
\mathbb E[X]=0,
\qquad\mathbb E[Y]=\frac23,
\]

\[
\mathbb E[XY]=\mathbb E[X^3]=0.
\]

Vì vậy:

\[
\operatorname{Cov}(X,Y)=0.
\]

Nhưng biết \(X\) là biết chính xác \(Y\). Chẳng hạn, nếu \(Y=0\), ta biết chắc \(X=0\); trong khi xác suất biên của \(X=0\) chỉ bằng \(1/3\). Hai biến không độc lập.

Hiệp phương sai đo một khía cạnh của quan hệ tuyến tính giữa độ lệch. Nó không phát hiện mọi dạng phụ thuộc phi tuyến.

Khi cả hai độ lệch chuẩn dương, hệ số tương quan là:

\[
\rho_{X,Y}
=\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y},
\]

và nằm trong \([-1,1]\). Nếu một độ lệch chuẩn bằng 0, tỷ số này không được định nghĩa theo công thức trên.

## 12. Tổng nhiều biến và trung bình mẫu

Với \(X_1,\ldots,X_n\) có mômen bậc hai hữu hạn:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j).
}
\]

Nếu các biến độc lập, mọi hiệp phương sai giữa hai biến khác nhau bằng 0. Độc lập từng đôi đã đủ cho bước cộng phương sai này; không cần dùng một khẳng định mạnh hơn chỉ để loại bỏ các số hạng chéo.

### 12.1. Trung bình các biến độc lập cùng phương sai

Đặt:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i,
\]

với mỗi biến có kỳ vọng \(\mu\), phương sai \(\sigma^2\), và các cặp không tương quan. Khi đó:

\[
\mathbb E[\overline X_n]=\mu,
\]

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}\,n\sigma^2
=\frac{\sigma^2}{n}.
\]

Độ lệch chuẩn của trung bình là:

\[
\boxed{\sigma_{\overline X_n}=\frac\sigma{\sqrt n}.}
\]

Muốn độ lệch chuẩn của trung bình giảm một nửa trong mô hình này, cần tăng số quan sát lên bốn lần.

### 12.2. Một nguồn dao động chung không biến mất khi lấy trung bình

Giả sử:

\[
X_i=Z+\varepsilon_i,
\]

trong đó \(Z\) là thành phần chung cho cả lô, còn các \(\varepsilon_i\) độc lập với nhau và với \(Z\). Cho:

\[
\operatorname{Var}(Z)=\tau^2,
\qquad\operatorname{Var}(\varepsilon_i)=\sigma^2.
\]

Khi đó:

\[
\overline X_n=Z+\frac1n\sum_i\varepsilon_i,
\]

nên:

\[
\boxed{\operatorname{Var}(\overline X_n)=\tau^2+\frac{\sigma^2}{n}.}
\]

Tăng số quan sát làm giảm phần dao động riêng, nhưng không làm mất thành phần chung \(\tau^2\).

Trong dữ liệu phần mềm, nhiều yêu cầu cùng một đợt có thể chịu chung trạng thái máy chủ. Coi chúng như các quan sát độc lập có thể đánh giá quá thấp độ biến động của trung bình.

## 13. Phương sai không mô tả toàn bộ phân phối

Hai phân phối có cùng trung bình và phương sai vẫn có thể có xác suất đuôi hoặc hình dạng khác nhau.

Không được tự diễn giải một độ lệch chuẩn thành một tỷ lệ bao phủ cố định. Những quy tắc về khoảng một, hai hoặc ba độ lệch chuẩn thường được nêu cho phân phối chuẩn; không tự áp dụng đúng các tỷ lệ đó cho mọi biến ngẫu nhiên.

Một kết quả tổng quát có thể dùng là bất đẳng thức Chebyshev: nếu phương sai hữu hạn, với mọi \(r>0\):

\[
P(|X-\mu|\ge r)
\le\frac{\operatorname{Var}(X)}{r^2}.
\]

Nếu \(\sigma_X>0\), đặt \(r=k\sigma_X\):

\[
P(|X-\mu|\ge k\sigma_X)\le\frac1{k^2}.
\]

Đây là cận, không phải xác suất chính xác. Nó cho một kết luận áp dụng rộng mà không cần giả sử phân phối chuẩn, nhưng có thể khá lỏng.

Trong phân tích hiệu năng, nên giữ rõ câu hỏi cần trả lời: trung bình, độ phân tán, xác suất vượt hạn và trường hợp xấu nhất là những đại lượng khác nhau.

## 14. Phương sai phân phối và phương sai từ dữ liệu

Nếu \(x_1,\ldots,x_n\) là một tập dữ liệu cố định, \(n\ge1\), đặt:

\[
\overline x=\frac1n\sum_{i=1}^{n}x_i.
\]

Nếu phép thử là chọn đều một bản ghi trong tập này, phương sai của giá trị được chọn đúng bằng:

\[
v=\frac1n\sum_{i=1}^{n}(x_i-\overline x)^2.
\]

Nếu dữ liệu được xem là mẫu từ một phân phối chưa biết, thường dùng thống kê:

\[
s^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\overline x)^2,
\qquad n\ge2,
\]

để ước lượng phương sai quần thể. Với mẫu độc lập cùng phân phối và phương sai hữu hạn, \(s^2\) là ước lượng không chệch của phương sai đó.

Hai mẫu số trả lời hai cách đặt vấn đề khác nhau. Không thay \(n\) bằng \(n-1\) trong định nghĩa phương sai của một phân phối chỉ vì thấy công thức thống kê mẫu.

Một tập quan sát có mọi giá trị bằng nhau có phương sai thực nghiệm bằng 0. Nó chưa chứng minh quá trình sinh dữ liệu có phương sai lý thuyết bằng 0; mẫu hữu hạn có thể chưa phản ánh hết khả năng.

## 15. Tính phương sai trên máy tính: công thức đúng vẫn có thể thiếu ổn định

Đẳng thức:

\[
\operatorname{Var}(X)=\mathbb E[X^2]-(\mathbb E[X])^2
\]

thuận tiện khi suy luận. Nhưng với dữ liệu có giá trị rất lớn và độ phân tán nhỏ, hai số ở vế phải có thể gần nhau. Trừ hai số gần nhau trong số học dấu phẩy động có thể làm mất độ chính xác.

Ví dụ, các số quanh \(10^{12}\) chỉ lệch nhau vài đơn vị có bình phương rất lớn, trong khi phương sai nhỏ. Tính trung bình bình phương rồi trừ bình phương trung bình dễ gặp sai số hơn cách tính dựa trên độ lệch.

Một cách cập nhật trực tuyến là duy trì số mẫu, trung bình và tổng bình phương độ lệch đã hiệu chỉnh:

```python
def running_variance(values):
    count = 0
    mean = 0.0
    m2 = 0.0

    for value in values:
        count += 1
        delta = value - mean
        mean += delta / count
        delta_after_update = value - mean
        m2 += delta * delta_after_update

    if count == 0:
        raise ValueError("Cần ít nhất một giá trị")

    population_variance = m2 / count
    sample_variance = m2 / (count - 1) if count >= 2 else None
    return mean, population_variance, sample_variance


print(running_variance([9.0, 11.0]))
# (10.0, 1.0, 2.0)
```

Đoạn mã giả sử các giá trị số đầu vào hữu hạn. Nó dùng \(O(n)\) thời gian và \(O(1)\) bộ nhớ phụ, không cần giữ toàn bộ dữ liệu.

Trong số học chính xác, `m2` bằng tổng bình phương độ lệch quanh trung bình hiện tại. Dấu phẩy động vẫn có sai số; mục đích của cách cập nhật là tránh trực tiếp trừ hai mômen lớn gần bằng nhau.

Kết quả 1 ở ví dụ là phương sai của mô hình chọn đều một trong hai bản ghi. Kết quả 2 là thống kê phương sai mẫu dùng mẫu số \(n-1\), không phải một sự mâu thuẫn số học.

## 16. Quy trình giải và kiểm tra

1. Xác định biến, đơn vị và kỳ vọng; kiểm tra điều kiện mômen cần dùng.
2. Chọn định nghĩa bình phương độ lệch hoặc công thức mômen.
3. Nếu đổi dạng \(aX+b\), cập nhật trung bình, phương sai và độ lệch chuẩn theo ba quy tắc khác nhau.
4. Nếu cộng nhiều biến, viết cả các số hạng hiệp phương sai trước khi rút gọn.
5. Phân biệt tham số phân phối với thống kê của một mẫu dữ liệu.
6. Kiểm tra phương sai không âm, đơn vị được bình phương và trường hợp biến hằng cho phương sai 0.
7. Khi tính số, xem nguy cơ mất độ chính xác nếu các giá trị lớn nhưng độ lệch nhỏ.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Trung bình độ lệch có dấu đo được độ phân tán | Đại lượng đó luôn bằng 0; dùng bình phương độ lệch |
| Phương sai và độ lệch chuẩn có cùng đơn vị | Phương sai có đơn vị bình phương, độ lệch chuẩn có đơn vị gốc |
| Nhân biến với \(a\) làm phương sai nhân \(a\) | Phương sai nhân \(a^2\), độ lệch chuẩn nhân \(|a|\) |
| Cộng hằng số làm phương sai tăng theo | Dịch chuyển không đổi khoảng cách tới kỳ vọng mới |
| Phương sai tổng luôn là tổng phương sai | Giữ hiệp phương sai trừ khi đã biết các số hạng chéo bằng 0 |
| Độ lệch chuẩn tổng độc lập là tổng độ lệch chuẩn | Lấy căn của tổng các phương sai |
| Hiệp phương sai bằng 0 nghĩa là độc lập | Phụ thuộc phi tuyến vẫn có thể tồn tại |
| Chuẩn hóa làm mọi biến thành chuẩn tắc | Chuẩn hóa chỉ bảo đảm trung bình 0 và phương sai 1 |
| Dữ liệu mẫu có phương sai 0 nên quá trình không dao động | Phân biệt tập quan sát với phân phối sinh dữ liệu |
| Dùng mẫu số \(n-1\) cho mọi phép tính phương sai | Xác định đang tính phương sai phân phối hay ước lượng từ mẫu |

## 18. Bài tập tự kiểm tra

### Bài 1: tính trực tiếp

Biến \(X\) nhận 1, 3, 5 với xác suất lần lượt \(1/4,1/2,1/4\). Tìm kỳ vọng, phương sai và độ lệch chuẩn.

**Gợi ý lời giải:** Kỳ vọng bằng 3. Phương sai bằng \((1/4)4+(1/2)0+(1/4)4=2\). Độ lệch chuẩn bằng \(\sqrt2\).

### Bài 2: đổi thang và dịch chuyển

Biết \(\mathbb E[X]=4\), \(\operatorname{Var}(X)=9\), đặt \(Y=-3X+10\). Tìm trung bình và độ lệch chuẩn của \(Y\).

**Gợi ý lời giải:** Trung bình bằng \(-2\), phương sai bằng 81, độ lệch chuẩn bằng 9.

### Bài 3: đơn vị

Một thời gian có độ lệch chuẩn 0,02 giây. Đổi sang mili giây, độ lệch chuẩn và phương sai bằng bao nhiêu?

**Gợi ý lời giải:** Độ lệch chuẩn bằng 20 ms, phương sai bằng 400 ms².

### Bài 4: hai thành phần độc lập

Hai chi phí độc lập có phương sai 4 và 9. Phương sai và độ lệch chuẩn của tổng bằng bao nhiêu?

**Gợi ý lời giải:** Phương sai bằng 13, độ lệch chuẩn bằng \(\sqrt{13}\), không phải \(2+3=5\).

### Bài 5: có hiệp phương sai

Cho \(\operatorname{Var}(X)=4\), \(\operatorname{Var}(Y)=9\), \(\operatorname{Cov}(X,Y)=3\). Tính phương sai tổng và hiệu.

**Gợi ý lời giải:** Phương sai tổng bằng \(4+9+6=19\), phương sai hiệu bằng \(4+9-6=7\).

### Bài 6: chuẩn hóa

Biến \(X\) có kỳ vọng 100 và độ lệch chuẩn 5. Đặt \(Z=(X-100)/5\). Có thể suy ra những gì về phân phối của \(Z\)?

**Gợi ý lời giải:** Biết trung bình 0 và phương sai 1. Chưa thể kết luận chuẩn tắc nếu chưa có thêm giả thiết về dạng phân phối của \(X\).

## 19. Những điều cần nắm vững

Phương sai là kỳ vọng bình phương độ lệch khỏi trung bình; độ lệch chuẩn là căn phương sai và có cùng đơn vị với biến gốc. Biến đổi \(aX+b\) làm trung bình đổi thành \(a\mu+b\), phương sai thành \(a^2\sigma^2\), độ lệch chuẩn thành \(|a|\sigma\).

Khi cộng các biến ngẫu nhiên, phương sai còn phụ thuộc hiệp phương sai. Giữ rõ điều kiện độc lập hoặc không tương quan, phân biệt thống kê mẫu với tham số mô hình và kiểm tra đơn vị sẽ giúp các kết luận về độ biến động đúng với đại lượng đang phân tích.
