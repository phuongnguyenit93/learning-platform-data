# Biến đổi tuyến tính và thay đổi thang đo

Đổi thời gian từ mili giây sang giây không tạo ra một cơ chế ngẫu nhiên mới. Nó đổi cách biểu diễn cùng một đại lượng. Thêm một chi phí cố định cũng không làm độ dao động giữa các lần chạy tăng lên, trong khi nhân mọi chi phí với một hệ số sẽ làm độ dao động thay đổi theo hệ số đó.

Những tình huống này được mô hình hóa bằng:

\[
Y=aX+b,
\]

với \(a,b\) là các hằng số. Bài học nghiên cứu tác động của phép biến đổi lên giá trị, phân bố, kỳ vọng, phương sai và đơn vị đo.

Trong chương **Biến ngẫu nhiên**, đây là cầu nối giữa đại số hàm và phân tích xác suất: cùng một mô hình có thể được dịch chuyển, co giãn, phản chiếu hoặc chuẩn hóa mà vẫn giữ được quan hệ chính xác giữa các câu hỏi xác suất.

## 1. Định nghĩa và thuật ngữ

Cho biến ngẫu nhiên thực \(X\) trên không gian mẫu \(\Omega\). Với \(a,b\in\mathbb R\) cố định, định nghĩa:

\[
Y(\omega)=aX(\omega)+b.
\]

Đây là một biến ngẫu nhiên mới, được tính từ cùng kết quả sơ cấp \(\omega\).

Trong cách dùng phổ biến, \(aX+b\) thường được gọi là biến đổi tuyến tính. Về thuật ngữ đại số chính xác, khi \(b\ne0\) đó là một **biến đổi affine**; ánh xạ tuyến tính thuần túy là trường hợp \(b=0\).

Hai hệ số đóng vai trò khác nhau:

- \(a\): thay đổi thang đo, có thể đổi cả hướng thứ tự.
- \(b\): dịch chuyển toàn bộ giá trị cùng một lượng.

| Hệ số | Tác động |
|---|---|
| \(a=1,b>0\) | Dịch các giá trị sang phải |
| \(a=1,b<0\) | Dịch các giá trị sang trái |
| \(a>1,b=0\) | Giãn khoảng cách giữa các giá trị |
| \(0<a<1,b=0\) | Co khoảng cách giữa các giá trị |
| \(a<0\) | Đảo chiều thứ tự, đồng thời đổi thang theo \(|a|\) |
| \(a=0\) | Mọi kết quả đều cho cùng giá trị \(b\) |

Điểm quan trọng là \(a,b\) phải là hằng số trong mô hình đang phân tích. Nếu chúng cũng là biến ngẫu nhiên, các công thức đơn giản phía sau có thể không áp dụng trực tiếp.

## 2. Giá trị và tập giá trị sau biến đổi

Nếu \(X\) nhận các giá trị trong tập \(S\), thì \(Y\) nhận các giá trị trong:

\[
aS+b=\{ax+b:x\in S\}.
\]

Nếu \(X\in[\ell,u]\):

- Với \(a>0\), \(Y\in[a\ell+b,au+b]\).
- Với \(a<0\), \(Y\in[au+b,a\ell+b]\).
- Với \(a=0\), \(Y=b\).

Khi nhân với số âm, hai đầu khoảng phải đổi thứ tự.

### Ví dụ một phân bố rời rạc

Giả sử:

| \(x\) | 0 | 1 | 2 |
|---|---:|---:|---:|
| \(P(X=x)\) | \(1/4\) | \(1/2\) | \(1/4\) |

Đặt \(Y=2X+3\). Khi đó:

| Giá trị ban đầu \(x\) | Giá trị mới \(y=2x+3\) | Xác suất |
|---:|---:|---:|
| 0 | 3 | \(1/4\) |
| 1 | 5 | \(1/2\) |
| 2 | 7 | \(1/4\) |

Các khối xác suất chỉ chuyển vị trí; chúng không bị nhân với 2. Tổng xác suất vẫn bằng 1.

Nếu đặt \(W=-X\), các giá trị thành \(0,-1,-2\), với xác suất tương ứng giữ nguyên. Thứ tự trên đường số bị phản chiếu.

## 3. Kỳ vọng: dịch chuyển và đổi thang trực tiếp

Giả sử \(\mathbb E[|X|]<\infty\), đặt \(\mu=\mathbb E[X]\). Tính tuyến tính của kỳ vọng cho:

\[
\boxed{\mathbb E[aX+b]=a\mathbb E[X]+b=a\mu+b.}
\]

Trong mô hình rời rạc:

\[
\begin{aligned}
\mathbb E[Y]
&=\sum_x(ax+b)P(X=x)\\
&=a\sum_xxP(X=x)+b\sum_xP(X=x)\\
&=a\mathbb E[X]+b.
\end{aligned}
\]

Không cần giả thiết độc lập nào: \(a,b\) là hằng số, còn \(Y\) được tính trực tiếp từ \(X\).

Trong ví dụ \(X\in\{0,1,2\}\):

\[
\mathbb E[X]=0\cdot\frac14+1\cdot\frac12+2\cdot\frac14=1.
\]

Với \(Y=2X+3\):

\[
\mathbb E[Y]=2\cdot1+3=5.
\]

Kỳ vọng không nhất thiết là một giá trị mà biến luôn hoặc thường nhận đúng. Công thức nói về vị trí trung bình theo trọng số xác suất.

## 4. Phương sai và độ lệch chuẩn

Giả sử \(X\) có moment bậc hai hữu hạn. Đặt:

\[
\sigma^2=\operatorname{Var}(X)
=\mathbb E[(X-\mu)^2].
\]

Ta có:

\[
Y-\mathbb E[Y]
=aX+b-(a\mu+b)=a(X-\mu).
\]

Vì vậy:

\[
\begin{aligned}
\operatorname{Var}(Y)
&=\mathbb E[a^2(X-\mu)^2]\\
&=a^2\operatorname{Var}(X).
\end{aligned}
\]

Tức là:

\[
\boxed{\operatorname{Var}(aX+b)=a^2\sigma^2.}
\]

Độ lệch chuẩn là căn không âm của phương sai:

\[
\boxed{\operatorname{SD}(aX+b)=|a|\sigma.}
\]

### 4.1. Vì sao cộng hằng số không đổi độ dao động?

Cộng \(b\) dịch cả giá trị lẫn trung bình cùng một lượng. Khoảng cách từ mỗi giá trị tới trung bình không đổi:

\[
(X+b)-(\mu+b)=X-\mu.
\]

Do đó:

\[
\operatorname{Var}(X+b)=\operatorname{Var}(X).
\]

### 4.2. Vì sao phương sai nhân với bình phương hệ số?

Nhân \(X\) với \(a\) làm độ lệch khỏi trung bình nhân với \(a\). Phương sai đo bình phương độ lệch, nên nhân với \(a^2\), không phải \(a\).

Hệ số âm không thể tạo phương sai âm. Nó đảo hướng độ lệch nhưng không thay đổi dấu của bình phương.

### 4.3. Tiếp tục ví dụ

Với phân bố ở trên:

\[
\operatorname{Var}(X)
=(0-1)^2\frac14+(1-1)^2\frac12+(2-1)^2\frac14
=\frac12.
\]

Với \(Y=2X+3\):

\[
\operatorname{Var}(Y)=4\cdot\frac12=2,
\qquad
\operatorname{SD}(Y)=\sqrt2.
\]

Với \(W=-X\), phương sai vẫn bằng \(1/2\), dù trung bình đổi thành -1.

## 5. Hàm phân phối tích lũy: xét riêng dấu của hệ số

Đặt:

\[
F_X(t)=P(X\le t),
\qquad
F_Y(y)=P(Y\le y).
\]

### 5.1. Trường hợp \(a>0\)

Vì chia cho số dương giữ nguyên chiều bất đẳng thức:

\[
\begin{aligned}
F_Y(y)
&=P(aX+b\le y)\\
&=P\left(X\le\frac{y-b}{a}\right).
\end{aligned}
\]

Suy ra:

\[
\boxed{F_Y(y)=F_X\left(\frac{y-b}{a}\right),\qquad a>0.}
\]

Ví dụ, \(Y=2X+3\):

\[
P(Y\le5)=P(X\le1)=\frac34.
\]

### 5.2. Trường hợp \(a<0\)

Chia cho số âm đảo chiều bất đẳng thức:

\[
F_Y(y)=P\left(X\ge\frac{y-b}{a}\right).
\]

Đặt \(t=(y-b)/a\). Với ký hiệu giới hạn trái:

\[
F_X(t^-)=P(X<t),
\]

ta nhận được:

\[
\boxed{
F_Y(y)=1-F_X\left(\left(\frac{y-b}{a}\right)^-\right),
\qquad a<0.
}
\]

Giới hạn trái là cần thiết nếu \(X\) có xác suất dương tại \(t\).

Ví dụ \(W=-X\), xét \(y=-1\):

\[
P(W\le-1)=P(X\ge1)=\frac34.
\]

Công thức đúng cho:

\[
1-F_X(1^-)=1-\frac14=\frac34.
\]

Nếu viết nhầm \(1-F_X(1)\), ta sẽ được \(1/4\), vì đã bỏ mất khối xác suất tại \(X=1\).

Nếu CDF liên tục tại \(t\), giới hạn trái bằng giá trị hàm, nên có thể viết \(1-F_X(t)\) tại điểm đó.

### 5.3. Trường hợp \(a=0\)

Khi đó \(Y=b\) chắc chắn:

\[
\boxed{
F_Y(y)=
\begin{cases}
0,&y<b,\\
1,&y\ge b.
\end{cases}
}
\]

Không dùng các công thức có chia cho \(a\). Đây là một phân bố suy biến, tập trung toàn bộ xác suất tại một điểm.

## 6. Hàm khối xác suất và mật độ thay đổi khác nhau

### 6.1. Biến rời rạc

Nếu \(a\ne0\), ánh xạ \(x\mapsto ax+b\) là một-một. Với mọi \(y\):

\[
\boxed{
P(Y=y)=P\left(X=\frac{y-b}{a}\right).
}
\]

Nếu giá trị phía phải không thuộc những giá trị có xác suất dương của \(X\), xác suất bằng 0.

Không có hệ số \(1/|a|\) trong công thức khối xác suất. Một khối xác suất được chuyển nguyên vẹn từ \(x\) sang \(ax+b\).

### 6.2. Biến có mật độ

Nếu \(X\) có mật độ \(f_X\) và \(a\ne0\), thì \(Y\) có mật độ:

\[
\boxed{
f_Y(y)=\frac1{|a|}f_X\left(\frac{y-b}{a}\right).
}
\]

Hệ số \(1/|a|\) bù cho việc khoảng giá trị bị co hoặc giãn. Xác suất trên khoảng phải giữ nguyên sau khi đổi biến.

Ví dụ, \(X\) đều trên \([0,1]\), đặt \(Y=2X+3\). Khi đó \(Y\) đều trên \([3,5]\):

\[
f_Y(y)=\frac12\quad\text{với }3<y<5.
\]

Khoảng mới dài gấp hai nên chiều cao mật độ giảm một nửa. Diện tích vẫn là:

\[
2\cdot\frac12=1.
\]

Nếu \(Y=5-2X\), miền giá trị vẫn là \([3,5]\), và mật độ vẫn \(1/2\). Hệ số âm chỉ đảo chiều ánh xạ trong ví dụ đều này.

Khi \(a=0\), \(Y\) tập trung tại \(b\) và không có mật độ thông thường trên đường số. Không áp dụng công thức chia cho \(|a|\).

## 7. Đổi đơn vị: giá trị số thay đổi, đại lượng vật lý được giữ lại

Giả sử thời gian \(T\) tính bằng mili giây có:

\[
\mathbb E[T]=250\text{ ms},
\qquad
\operatorname{SD}(T)=40\text{ ms}.
\]

Viết thời gian theo giây:

\[
S=\frac{T}{1000}.
\]

Khi đó:

\[
\mathbb E[S]=0{,}25\text{ s},
\]

\[
\operatorname{SD}(S)=0{,}04\text{ s},
\]

\[
\operatorname{Var}(S)=0{,}0016\text{ s}^2.
\]

Phương sai ban đầu là \(1600\text{ ms}^2\), và hệ số đổi phương sai là \(1/1000^2\).

### 7.1. So sánh xác suất bằng ngưỡng cùng đơn vị

Sự kiện thời gian vượt 300 ms chính là sự kiện vượt 0,3 s:

\[
P(T>300)=P(S>0{,}3).
\]

Đổi đơn vị không làm xác suất của cùng sự kiện vật lý thay đổi. Nếu đổi biến nhưng quên đổi ngưỡng, ta đang hỏi một câu khác.

### 7.2. Đơn vị của từng đại lượng

| Đại lượng | Nếu \(X\) có đơn vị mili giây |
|---|---|
| \(X\), \(\mathbb E[X]\) | Mili giây |
| \(\operatorname{SD}(X)\) | Mili giây |
| \(\operatorname{Var}(X)\) | Bình phương mili giây |
| \((X-\mu)/\sigma\) | Không có đơn vị |

Trong \(aX+b\), các đơn vị phải tương thích: \(a\) có thể là hệ số chuyển đơn vị, còn \(b\) phải có đơn vị của giá trị đầu ra để phép cộng có nghĩa.

## 8. Chuẩn hóa về trung bình 0 và phương sai 1

Giả sử \(X\) có trung bình hữu hạn \(\mu\) và phương sai hữu hạn dương \(\sigma^2>0\). Định nghĩa điểm chuẩn hóa:

\[
\boxed{Z=\frac{X-\mu}{\sigma}.}
\]

Áp dụng các công thức trên:

\[
\mathbb E[Z]=0,
\qquad
\operatorname{Var}(Z)=1.
\]

Giá trị \(Z=2\) nghĩa là giá trị gốc cao hơn trung bình hai độ lệch chuẩn. Giá trị \(Z=-1\) nghĩa là thấp hơn trung bình một độ lệch chuẩn.

### 8.1. Chuẩn hóa không tự tạo phân bố chuẩn

Nếu \(X\) nhận 0 hoặc 1 với xác suất bằng nhau, thì:

\[
\mu=\frac12,
\qquad
\sigma=\frac12.
\]

Biến chuẩn hóa là:

\[
Z=2X-1,
\]

chỉ nhận \(-1\) và 1, mỗi giá trị xác suất \(1/2\). Nó có trung bình 0 và phương sai 1 nhưng không có phân bố chuẩn liên tục.

Do đó, không thể dùng các tỷ lệ quen thuộc của phân bố chuẩn chỉ vì dữ liệu đã được đổi sang điểm chuẩn hóa. Cần thêm giả thiết về phân bố.

### 8.2. Phương sai bằng 0

Nếu \(\sigma=0\), \(X=\mu\) với xác suất 1. Công thức chuẩn hóa chia cho 0 nên không xác định.

Không nên thay mẫu số bằng một số tùy ý rồi tuyên bố đã có biến trung bình 0, phương sai 1. Đó sẽ là một phép biến đổi khác và không thể tạo độ biến thiên từ một đại lượng hằng.

### 8.3. Chuẩn hóa bằng thông số ước lượng

Nếu thay \(\mu,\sigma\) bằng những số ước lượng từ dữ liệu, phép biến đổi có thể rất hữu ích nhưng không bảo đảm trung bình và phương sai của quần thể thật sự trở thành đúng 0 và 1.

Nếu các thông số được coi là hằng số sau khi đã ước lượng, các công thức áp dụng theo những hằng số đó. Nếu nghiên cứu cả sự ngẫu nhiên của tập dữ liệu dùng để ước lượng, hệ số biến đổi cũng có thể là ngẫu nhiên và cần mô hình rộng hơn.

## 9. Đưa về một khoảng và giới hạn của phép đổi thang

Nếu biết \(X\in[\ell,u]\) và \(u>\ell\), phép đổi thang:

\[
Y=\frac{X-\ell}{u-\ell}
\]

đưa giá trị vào \([0,1]\).

Nó bảo toàn thứ tự vì hệ số \(1/(u-\ell)>0\). Tuy nhiên, \(Y\) không tự trở thành phân bố đều trên \([0,1]\). Hình dạng xác suất vẫn là hình dạng cũ được dịch và đổi thang.

Nếu \(\ell,u\) chỉ là giá trị nhỏ nhất và lớn nhất trong một tập dữ liệu đã quan sát, những giá trị tương lai có thể nằm ngoài khoảng đó. Khi ấy kết quả biến đổi có thể nhỏ hơn 0 hoặc lớn hơn 1.

Cắt các giá trị về \([0,1]\) bằng `min` hoặc `max` là một phép biến đổi bổ sung, không còn chỉ là affine. Nó có thể gom nhiều giá trị khác nhau về cùng một biên và làm thay đổi phân bố theo cách khác.

## 10. Thứ tự, phân vị và hệ số âm

Với \(a>0\), thứ tự các giá trị được giữ nguyên. Nếu phân vị được định nghĩa bằng nghịch đảo tổng quát:

\[
Q_X(p)=\inf\{x:F_X(x)\ge p\},\qquad 0<p<1,
\]

thì:

\[
\boxed{Q_Y(p)=aQ_X(p)+b,\qquad a>0.}
\]

Ví dụ, nếu phân vị 90% của thời gian là 300 ms, đổi sang giây cho phân vị tương ứng bằng 0,3 s.

Với \(a<0\), thứ tự bị đảo. Các đuôi trên và dưới đổi vai trò, nhưng công thức phân vị cần cẩn thận ở bước nhảy.

Ví dụ, \(X\) nhận 0 và 1, mỗi giá trị xác suất \(1/2\), còn \(Y=-X\). Theo định nghĩa phân vị ở trên:

\[
Q_X(0{,}5)=0,
\qquad
Q_Y(0{,}5)=-1.
\]

Do đó, lấy máy móc \(-Q_X(1-0{,}5)=0\) sẽ sai trong ví dụ rời rạc này. Khi hệ số âm và phân bố có khối xác suất, có thể quay lại CDF với đúng giới hạn trái để xác định phân vị.

## 11. Quan hệ với các biến khác

Giả sử \(X,W\) có moment bậc hai hữu hạn, và \(a,b,c,d\) là các hằng số. Khi đó:

\[
\boxed{
\operatorname{Cov}(aX+b,cW+d)=ac\operatorname{Cov}(X,W).
}
\]

Các hằng số dịch chuyển không ảnh hưởng hiệp phương sai. Nếu các phương sai dương và \(a,c\ne0\), hệ số tương quan thỏa:

\[
\operatorname{Corr}(aX+b,cW+d)
=\operatorname{sign}(ac)\operatorname{Corr}(X,W).
\]

Đổi đơn vị bằng hệ số dương không làm đổi tương quan. Nhân đúng một biến với hệ số âm đảo dấu tương quan.

### 11.1. Độc lập được bảo toàn qua biến đổi riêng

Nếu \(X,W\) độc lập, thì \(aX+b\) và \(cW+d\) độc lập, vì chúng là các hàm riêng của hai biến độc lập.

Nếu \(a,c\ne0\), các phép biến đổi có nghịch đảo, nên chiều ngược lại cũng đúng: tính độc lập không bị che mất chỉ bởi đổi đơn vị và dịch chuyển khả nghịch.

Nếu hệ số bằng 0, một biến trở thành hằng và thông tin bị mất. Khi đó không thể dùng độc lập của đầu ra để suy ngược độc lập của hai biến ban đầu.

### 11.2. Tổng nhiều biến là một bài toán rộng hơn

Với:

\[
S=aX+cW+b,
\]

kỳ vọng vẫn tuyến tính:

\[
\mathbb E[S]=a\mathbb E[X]+c\mathbb E[W]+b.
\]

Nhưng phương sai là:

\[
\operatorname{Var}(S)
=a^2\operatorname{Var}(X)+c^2\operatorname{Var}(W)
+2ac\operatorname{Cov}(X,W).
\]

Không bỏ hạng hiệp phương sai nếu chưa có lý do. Công thức đơn giản cho \(aX+b\) không cho phép coi một phần ngẫu nhiên khác như hằng số.

## 12. Phân biệt biến đổi affine với phi tuyến

Công thức kỳ vọng:

\[
\mathbb E[aX+b]=a\mathbb E[X]+b
\]

đúng nhờ tính tuyến tính. Không thể thay \(aX+b\) bằng một hàm bất kỳ rồi giữ nguyên dạng.

Ví dụ, \(X\) nhận 0 và 2, mỗi giá trị xác suất \(1/2\), đặt:

\[
Y=\min(X,1).
\]

Khi đó:

\[
\mathbb E[Y]=\frac12,
\]

nhưng:

\[
\min(\mathbb E[X],1)=\min(1,1)=1.
\]

Tương tự, \(\mathbb E[X^2]\) thường khác \((\mathbb E[X])^2\). Các phép lấy logarit, bình phương, làm tròn hoặc cắt ngưỡng cần cách phân tích phân bố riêng.

## 13. Quy trình phân tích một phép đổi thang

Một lời giải rõ ràng nên làm theo trình tự:

1. Ghi \(Y=aX+b\), nêu giá trị và đơn vị của \(a,b\).
2. Xét \(a>0\), \(a<0\) hay \(a=0\) trước khi biến đổi bất đẳng thức.
3. Chuyển tập giá trị hoặc ngưỡng cần hỏi về thang của \(X\).
4. Kiểm tra điều kiện tồn tại của kỳ vọng và phương sai nếu dùng chúng.
5. Dùng công thức phù hợp cho khối xác suất, mật độ hoặc CDF.
6. Đối chiếu đơn vị: phương sai dùng bình phương đơn vị, độ lệch chuẩn dùng đơn vị gốc.

Các trường hợp kiểm tra nhanh:

- \(a=1,b=0\) phải trả lại phân bố ban đầu.
- Chỉ cộng \(b\) phải giữ phương sai.
- \(a=-1,b=0\) phải giữ phương sai nhưng đảo trung bình.
- \(a=0\) phải cho biến hằng tại \(b\).
- Đổi đơn vị và đổi ngưỡng tương ứng phải giữ xác suất cùng một sự kiện.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Viết \(\operatorname{Var}(aX+b)=a\operatorname{Var}(X)+b\) | Công thức đúng là \(a^2\operatorname{Var}(X)\). |
| Viết độ lệch chuẩn bằng \(a\sigma\) khi \(a<0\) | Độ lệch chuẩn không âm, phải dùng \(|a|\sigma\). |
| Không đảo chiều bất đẳng thức khi chia cho số âm | Đây là bước quyết định công thức CDF và xác suất ngưỡng. |
| Dùng \(1-F_X(t)\) cho \(P(X\ge t)\) trong mọi phân bố | Cần \(1-F_X(t^-)\) nếu có khối xác suất tại \(t\). |
| Nhân khối xác suất rời rạc với \(1/|a|\) | Hệ số đó thuộc công thức mật độ, không thuộc công thức xác suất điểm rời rạc. |
| Chuẩn hóa về trung bình 0, phương sai 1 rồi coi là phân bố chuẩn | Hình dạng phân bố không tự trở thành chuẩn. |
| Coi chi phí cộng thêm ngẫu nhiên là \(b\) cố định | Phần ngẫu nhiên cần biến riêng và có thể có hiệp phương sai. |
| Đổi đơn vị của biến nhưng giữ nguyên giá trị số của ngưỡng | Hai biểu thức khi đó có thể mô tả hai sự kiện khác nhau. |
| Đổi thang về \([0,1]\) rồi cho rằng xác suất đều | Miền giá trị và phân bố xác suất là hai thông tin khác nhau. |

## 15. Bài tập tự kiểm tra

### Bài 1: Kỳ vọng và phương sai

Cho \(\mathbb E[X]=4\), \(\operatorname{Var}(X)=9\). Đặt \(Y=2X-5\). Tính trung bình, phương sai và độ lệch chuẩn của \(Y\).

**Gợi ý đối chiếu:** \(\mathbb E[Y]=3\), \(\operatorname{Var}(Y)=36\), độ lệch chuẩn bằng 6.

### Bài 2: Hệ số âm

Vẫn với \(X\) ở Bài 1, đặt \(W=10-3X\).

**Gợi ý đối chiếu:** Trung bình bằng -2, phương sai bằng 81, độ lệch chuẩn bằng 9. Dấu âm không làm phương sai âm.

### Bài 3: Xác suất với phản chiếu

Cho \(P(X=0)=1/4\), \(P(X=1)=1/2\), \(P(X=2)=1/4\), và \(Y=4-2X\). Tính \(P(Y\le2)\).

**Gợi ý đối chiếu:** \(4-2X\le2\) tương đương \(X\ge1\), nên xác suất bằng \(3/4\).

### Bài 4: Đổi đơn vị phương sai

Thời gian theo mili giây có phương sai \(2500\text{ ms}^2\). Đổi sang giây thì phương sai và độ lệch chuẩn bằng bao nhiêu?

**Gợi ý đối chiếu:** Phương sai \(2500/1000^2=0{,}0025\text{ s}^2\), độ lệch chuẩn \(0{,}05\text{ s}\).

### Bài 5: Chuẩn hóa không phải chuẩn

Một biến nhận -2 và 2, mỗi giá trị xác suất bằng nhau. Sau khi chia cho độ lệch chuẩn của nó, biến mới có phân bố gì?

**Gợi ý đối chiếu:** Trung bình ban đầu bằng 0, độ lệch chuẩn bằng 2. Biến mới nhận -1 và 1, mỗi giá trị xác suất \(1/2\); nó không có phân bố chuẩn liên tục.

### Bài 6: Biến hằng

Cho một biến \(X\) bất kỳ và \(Y=0X+7\). CDF, kỳ vọng và phương sai của \(Y\) là gì?

**Gợi ý đối chiếu:** CDF bằng 0 khi \(y<7\), bằng 1 khi \(y\ge7\). Kỳ vọng bằng 7, phương sai bằng 0. Kết luận này trực tiếp từ việc \(Y\) hằng, không cần giả sử \(X\) có kỳ vọng hữu hạn.

## 16. Những điều cần nắm vững

Biến đổi \(Y=aX+b\) chuyển vị trí và thang đo của các giá trị. Khi các moment hữu hạn phù hợp tồn tại, kỳ vọng thành \(a\mu+b\), phương sai thành \(a^2\sigma^2\), và độ lệch chuẩn thành \(|a|\sigma\).

Dấu của \(a\) quyết định cách chuyển các ngưỡng xác suất. Hệ số âm đảo chiều bất đẳng thức, còn khối xác suất tại biên yêu cầu dùng giới hạn trái của CDF. Với phân bố rời rạc, xác suất điểm được chuyển nguyên vẹn; với mật độ, cần hệ số \(1/|a|\).

Đổi đơn vị và chuẩn hóa giúp so sánh đại lượng trên thang phù hợp, nhưng không tự đổi hình dạng phân bố thành đều hoặc chuẩn. Giữ rõ đơn vị, giả thiết moment và tính cố định của hệ số là điều kiện để vận dụng các công thức đúng trong mô hình toán học và chương trình thực tế.