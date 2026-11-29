# Tích vô hướng, độ dài và góc

Hai vectơ có thể có cùng độ dài nhưng hướng khác nhau, hoặc cùng hướng nhưng quy mô rất khác. Muốn phân biệt những khía cạnh đó, ta cần một phép toán liên kết hai vectơ với một số: **tích vô hướng**.

Trong hình học Euclid, tích vô hướng đồng thời cho phép tính độ dài, góc, sự vuông góc và thành phần của một vectơ theo một hướng. Trong khoa học máy tính, những công thức đó xuất hiện khi tính khoảng cách, so sánh đặc trưng, cộng điểm có trọng số và xấp xỉ bằng phép chiếu.

Trong chương **Vectơ và không gian**, bài học này xây dựng phép toán từ tọa độ, chứng minh các bất đẳng thức nền tảng và làm rõ điều kiện áp dụng. Trọng tâm là giữ đúng không gian, hệ tọa độ, thang đo và các trường hợp vectơ không trước khi diễn giải kết quả hình học.

## 1. Tích vô hướng chuẩn trên \(\mathbb R^n\)

Với:

\[
\mathbf u=(u_1,\ldots,u_n),
\qquad
\mathbf v=(v_1,\ldots,v_n),
\]

tích vô hướng Euclid chuẩn được định nghĩa:

\[
\boxed{\mathbf u\cdot\mathbf v=\sum_{i=1}^{n}u_iv_i.}
\]

Kết quả là một số thực, không phải một vectơ.

Ví dụ:

\[
(2,-1,3)\cdot(4,2,0)
=2\cdot4+(-1)\cdot2+3\cdot0=6.
\]

Hai vectơ phải có cùng số thành phần và cùng quy ước về ý nghĩa, thứ tự, hệ tọa độ của các thành phần. Có cùng độ dài mảng chưa tự bảo đảm hai biểu diễn tương thích.

### 1.1. Phân biệt với nhân theo từng thành phần

Tích theo từng thành phần cho:

\[
(2,-1,3)\odot(4,2,0)=(8,-2,0).
\]

Đây là một vectơ. Tích vô hướng cộng các tích thành phần để được số 6.

Không có một phép “nhân hai vectơ” duy nhất phù hợp cho mọi ngữ cảnh. Cần nêu rõ đang dùng tích vô hướng, phép nhân từng thành phần hay một phép toán khác.

### 1.2. Cách viết bằng ma trận

Nếu các vectơ được viết theo cột:

\[
\mathbf u\cdot\mathbf v=\mathbf u^T\mathbf v.
\]

Tích \(\mathbf u^T\mathbf v\) có kích thước \(1\times1\). Ngược lại, \(\mathbf u\mathbf v^T\) là một ma trận \(n\times n\), gọi là tích ngoài. Thứ tự và phép chuyển vị làm thay đổi loại kết quả.

## 2. Các tính chất đại số

Với các vectơ thực và vô hướng \(a,b\):

### 2.1. Đối xứng

\[
\mathbf u\cdot\mathbf v=\mathbf v\cdot\mathbf u.
\]

### 2.2. Tuyến tính theo từng đối số

\[
(a\mathbf u+b\mathbf w)\cdot\mathbf v
=a(\mathbf u\cdot\mathbf v)+b(\mathbf w\cdot\mathbf v).
\]

Do đối xứng, tính chất tương tự đúng ở đối số còn lại. Ví dụ:

\[
\mathbf u\cdot(\mathbf v+\mathbf w)
=\mathbf u\cdot\mathbf v+\mathbf u\cdot\mathbf w.
\]

### 2.3. Dương xác định

\[
\mathbf v\cdot\mathbf v=\sum_iv_i^2\ge0,
\]

và:

\[
\boxed{\mathbf v\cdot\mathbf v=0\iff\mathbf v=\mathbf0.}
\]

Dấu bằng chỉ có khi mọi thành phần bằng 0.

Đối xứng, tính tuyến tính và tính dương xác định là những tính chất cốt lõi của một tích vô hướng trên không gian vectơ thực. Công thức tổng tích tọa độ là trường hợp chuẩn đang xét, không phải hình thức duy nhất có thể có của một tích vô hướng.

## 3. Độ dài Euclid và vectơ đơn vị

Độ dài, hay chuẩn Euclid, của \(\mathbf v\) là:

\[
\boxed{\|\mathbf v\|_2=\sqrt{\mathbf v\cdot\mathbf v}
=\sqrt{\sum_iv_i^2}.}
\]

Khi không gây nhầm, ta bỏ chỉ số 2 và viết \(\|\mathbf v\|\).

Ví dụ:

\[
\|(3,4)\|=\sqrt{9+16}=5.
\]

Các tính chất trực tiếp:

\[
\|\mathbf v\|\ge0,
\qquad
\|\mathbf v\|=0\iff\mathbf v=\mathbf0,
\]

\[
\boxed{\|a\mathbf v\|=|a|\|\mathbf v\|.}
\]

Hệ số âm không làm độ dài âm; nó đảo chiều của vectơ hình học.

### 3.1. Chuẩn hóa một vectơ khác 0

Nếu \(\mathbf v\ne\mathbf0\), đặt:

\[
\widehat{\mathbf v}=\frac{\mathbf v}{\|\mathbf v\|}.
\]

Khi đó \(\|\widehat{\mathbf v}\|=1\), và vectơ mới cùng hướng với \(\mathbf v\).

Với \((3,4)\), vectơ đơn vị là \((3/5,4/5)\).

Vectơ không không có hướng hình học xác định, và công thức chuẩn hóa chia cho 0. Cần một quy tắc xử lý riêng trong chương trình, thay vì tự gọi kết quả là vectơ đơn vị.

### 3.2. Độ dài Euclid là một lựa chọn hình học

Các chuẩn khác như \(\sum_i|v_i|\) hoặc \(\max_i|v_i|\) cũng có thể hữu ích, nhưng tạo hình học khác. Công thức góc trong bài gắn với tích vô hướng Euclid và chuẩn do nó sinh ra, không áp bằng cách thay tùy ý mọi chuẩn vào cùng phân số.

## 4. Bất đẳng thức Cauchy–Schwarz

Với mọi \(\mathbf u,\mathbf v\in\mathbb R^n\):

\[
\boxed{|\mathbf u\cdot\mathbf v|\le\|\mathbf u\|\|\mathbf v\|.}
\]

Đây là bất đẳng thức bảo đảm công thức cosine của góc nhận giá trị hợp lệ.

### Chứng minh bằng một độ dài bình phương

Nếu \(\mathbf v=0\), hai vế đều bằng 0. Nếu \(\mathbf v\ne0\), xét:

\[
\left\|\mathbf u-
\frac{\mathbf u\cdot\mathbf v}{\mathbf v\cdot\mathbf v}\mathbf v\right\|^2\ge0.
\]

Khai triển theo tính tuyến tính:

\[
\|\mathbf u\|^2-
\frac{(\mathbf u\cdot\mathbf v)^2}{\|\mathbf v\|^2}\ge0.
\]

Nhân với \(\|\mathbf v\|^2>0\):

\[
(\mathbf u\cdot\mathbf v)^2\le\|\mathbf u\|^2\|\mathbf v\|^2.
\]

Lấy căn không âm cho kết quả.

Đẳng thức xảy ra khi hai vectơ phụ thuộc tuyến tính, bao gồm trường hợp một vectơ bằng 0. Với hai vectơ khác 0, chúng cùng hoặc ngược hướng.

## 5. Góc giữa hai vectơ khác 0

Với \(\mathbf u,\mathbf v\ne\mathbf0\), định nghĩa góc \(\theta\in[0,\pi]\) bởi:

\[
\boxed{
\cos\theta=\frac{\mathbf u\cdot\mathbf v}
{\|\mathbf u\|\|\mathbf v\|}.
}
\]

Cauchy–Schwarz bảo đảm phân số nằm trong \([-1,1]\), nên:

\[
\theta=\arccos\left(
\frac{\mathbf u\cdot\mathbf v}{\|\mathbf u\|\|\mathbf v\|}
\right)
\]

được xác định.

Trong hai hoặc ba chiều với hệ tọa độ trực chuẩn, định nghĩa này khớp góc hình học quen thuộc. Trong nhiều chiều, nó mở rộng cùng quan hệ mà không cần vẽ toàn bộ không gian.

### 5.1. Dấu của tích vô hướng

Với hai vectơ khác 0:

| Tích vô hướng | Góc |
|---|---|
| \(\mathbf u\cdot\mathbf v>0\) | Góc nhọn, nhỏ hơn \(90^\circ\) |
| \(\mathbf u\cdot\mathbf v=0\) | Góc vuông |
| \(\mathbf u\cdot\mathbf v<0\) | Góc tù, lớn hơn \(90^\circ\) |

Nếu cosine bằng 1, hai vectơ cùng hướng. Nếu bằng -1, chúng ngược hướng.

### 5.2. Ví dụ góc \(45^\circ\)

Cho:

\[
\mathbf u=(1,0),\qquad\mathbf v=(1,1).
\]

Ta có:

\[
\mathbf u\cdot\mathbf v=1,
\quad\|\mathbf u\|=1,
\quad\|\mathbf v\|=\sqrt2.
\]

Vậy \(\cos\theta=1/\sqrt2\), nên \(\theta=\pi/4=45^\circ\).

Các hàm lượng giác trong chương trình thường dùng radian. Chuyển sang độ bằng cách nhân với \(180/\pi\) khi cần hiển thị hoặc diễn giải theo độ.

### 5.3. Vectơ không và góc

Tích vô hướng với vectơ không luôn bằng 0. Nhưng không được kết luận góc của nó với mọi vectơ là \(90^\circ\), vì công thức góc có mẫu số 0.

Sự vuông góc theo định nghĩa đại số có thể được mở rộng để nói vectơ không trực giao với mọi vectơ. Góc hình học vẫn chưa được xác định trong trường hợp đó.

## 6. Trực giao, định lý Pythagoras và độc lập

Hai vectơ gọi là **trực giao** nếu:

\[
\boxed{\mathbf u\cdot\mathbf v=0.}
\]

Khai triển bình phương độ dài tổng:

\[
\begin{aligned}
\|\mathbf u+\mathbf v\|^2
&=(\mathbf u+\mathbf v)\cdot(\mathbf u+\mathbf v)\\
&=\|\mathbf u\|^2+2\mathbf u\cdot\mathbf v+\|\mathbf v\|^2.
\end{aligned}
\]

Nếu trực giao, hạng giữa bằng 0:

\[
\boxed{\|\mathbf u+\mathbf v\|^2=\|\mathbf u\|^2+\|\mathbf v\|^2.}
\]

Đây là định lý Pythagoras dưới dạng vectơ.

Ví dụ:

\[
\mathbf u=(3,4),\qquad\mathbf v=(4,-3)
\]

có tích vô hướng \(12-12=0\). Cả hai có độ dài 5, nên tổng có bình phương độ dài 50.

### Một họ trực giao khác 0 độc lập tuyến tính

Giả sử \(\mathbf v_1,\ldots,\mathbf v_k\) đều khác 0 và từng đôi trực giao. Nếu:

\[
\sum_i a_i\mathbf v_i=\mathbf0,
\]

lấy tích vô hướng với \(\mathbf v_j\):

\[
a_j\|\mathbf v_j\|^2=0.
\]

Vì \(\|\mathbf v_j\|^2>0\), suy ra \(a_j=0\). Đúng với mọi \(j\), nên họ độc lập.

Điều kiện khác 0 không thể bỏ. Một họ có vectơ không có thể từng đôi trực giao nhưng vẫn phụ thuộc.

Chiều ngược lại cũng sai: các vectơ độc lập không bắt buộc vuông góc, như \((1,0)\) và \((1,1)\).

## 7. Khoảng cách, góc và bất đẳng thức tam giác

Khoảng cách Euclid giữa hai vectơ hoặc hai điểm trong cùng hệ tọa độ là:

\[
\boxed{d(\mathbf u,\mathbf v)=\|\mathbf u-\mathbf v\|.}
\]

Khai triển:

\[
\boxed{
\|\mathbf u-\mathbf v\|^2
=\|\mathbf u\|^2+\|\mathbf v\|^2-2\mathbf u\cdot\mathbf v.
}
\]

Với hai vectơ khác 0, thay tích vô hướng bằng công thức góc:

\[
\|\mathbf u-\mathbf v\|^2
=\|\mathbf u\|^2+\|\mathbf v\|^2
-2\|\mathbf u\|\|\mathbf v\|\cos\theta.
\]

Đây là dạng vectơ của định lý cosine.

### 7.1. Độ dài tổng không vượt tổng độ dài

Từ Cauchy–Schwarz:

\[
\begin{aligned}
\|\mathbf u+\mathbf v\|^2
&\le\|\mathbf u\|^2+2\|\mathbf u\|\|\mathbf v\|+\|\mathbf v\|^2\\
&=(\|\mathbf u\|+\|\mathbf v\|)^2.
\end{aligned}
\]

Lấy căn:

\[
\boxed{\|\mathbf u+\mathbf v\|\le\|\mathbf u\|+\|\mathbf v\|.}
\]

Với hai vectơ khác 0, đẳng thức xảy ra khi chúng cùng hướng, không phải chỉ khi chúng song song bất kỳ. Nếu ngược hướng, chúng triệt tiêu một phần hoặc toàn bộ.

### 7.2. Khoảng cách và hướng là hai thông tin khác nhau

Hai vectơ \((1,0)\) và \((100,0)\) cùng hướng nhưng cách nhau 99 đơn vị. Một phép so sánh chỉ theo góc xem chúng rất giống nhau, còn khoảng cách Euclid vẫn phân biệt mạnh quy mô.

Lựa chọn thước đo cần theo ý nghĩa của bài toán, không theo việc công thức nào ngắn hơn.

## 8. Phép chiếu lên một hướng

Cho \(\mathbf v\ne0\). Phần của \(\mathbf u\) nằm dọc theo đường sinh bởi \(\mathbf v\) là:

\[
\boxed{
\operatorname{proj}_{\mathbf v}(\mathbf u)
=\frac{\mathbf u\cdot\mathbf v}{\mathbf v\cdot\mathbf v}\mathbf v.
}
\]

Hệ số:

\[
a=\frac{\mathbf u\cdot\mathbf v}{\|\mathbf v\|^2}
\]

là hệ số nhân vectơ \(\mathbf v\), không phải luôn là độ dài hình học của phần chiếu.

Thành phần vô hướng có dấu theo hướng đơn vị \(\widehat{\mathbf v}\) là:

\[
\boxed{\mathbf u\cdot\widehat{\mathbf v}
=\frac{\mathbf u\cdot\mathbf v}{\|\mathbf v\|}.}
\]

Hai biểu thức khác mẫu số vì một cái trả hệ số theo vectơ có thể chưa dài 1, một cái trả thành phần theo hướng đơn vị.

### 8.1. Phần dư vuông góc

Đặt:

\[
\mathbf p=\operatorname{proj}_{\mathbf v}(\mathbf u),
\qquad
\mathbf r=\mathbf u-\mathbf p.
\]

Khi đó:

\[
\mathbf r\cdot\mathbf v
=\mathbf u\cdot\mathbf v
-\frac{\mathbf u\cdot\mathbf v}{\mathbf v\cdot\mathbf v}
(\mathbf v\cdot\mathbf v)=0.
\]

Vì vậy \(\mathbf u=\mathbf p+\mathbf r\) là tổng một phần dọc hướng và một phần trực giao với hướng đó.

### 8.2. Vì sao phép chiếu cho điểm gần nhất trên đường?

Với mọi \(t\in\mathbb R\):

\[
\mathbf u-t\mathbf v=\mathbf r+(a-t)\mathbf v.
\]

Hai phần bên phải trực giao, nên:

\[
\|\mathbf u-t\mathbf v\|^2
=\|\mathbf r\|^2+(a-t)^2\|\mathbf v\|^2.
\]

Giá trị nhỏ nhất đạt duy nhất khi \(t=a\). Phép chiếu không chỉ là một công thức phân rã: nó giải bài toán xấp xỉ \(\mathbf u\) bằng một bội của \(\mathbf v\) theo khoảng cách Euclid.

## 9. Ví dụ phép chiếu có hệ số không nguyên

Cho:

\[
\mathbf u=(3,4),\qquad\mathbf v=(1,2).
\]

Ta có:

\[
\mathbf u\cdot\mathbf v=11,
\qquad\mathbf v\cdot\mathbf v=5.
\]

Phép chiếu:

\[
\mathbf p=\frac{11}{5}(1,2)
=\left(\frac{11}{5},\frac{22}{5}\right).
\]

Phần dư:

\[
\mathbf r=(3,4)-\mathbf p
=\left(\frac45,-\frac25\right).
\]

Kiểm tra:

\[
\mathbf r\cdot\mathbf v=\frac45-\frac45=0.
\]

Bình phương độ dài:

\[
\|\mathbf p\|^2=\frac{121}{5},
\qquad\|\mathbf r\|^2=\frac45.
\]

Tổng bằng 25, đúng với \(\|\mathbf u\|^2=3^2+4^2\).

Khoảng cách từ \(\mathbf u\) tới đường \(\{t(1,2):t\in\mathbb R\}\) là \(\|\mathbf r\|=2/\sqrt5\), chứ không phải hệ số chiếu \(11/5\).

## 10. Cosine similarity và điều nó bỏ qua

Với hai vectơ khác 0, **độ tương tự cosine** là:

\[
\boxed{\operatorname{cosSim}(\mathbf u,\mathbf v)
=\frac{\mathbf u\cdot\mathbf v}{\|\mathbf u\|\|\mathbf v\|}.}
\]

Nó chính là cosine của góc, nên nằm trong \([-1,1]\).

Nhân một vectơ với hệ số dương không đổi cosine similarity. Vì thế, phép đo tập trung vào hướng tương đối thay vì độ lớn.

Với dữ liệu có mọi thành phần không âm, tích vô hướng không âm, nên cosine similarity nằm trong \([0,1]\). Đây là tính chất của miền dữ liệu đó, không phải miền giá trị chung cho mọi vectơ thực.

### 10.1. Trên các vectơ đã chuẩn hóa

Nếu \(\|\mathbf u\|=\|\mathbf v\|=1\):

\[
\boxed{\|\mathbf u-\mathbf v\|^2=2-2\operatorname{cosSim}(\mathbf u,\mathbf v).}
\]

Vì vậy, trên những vectơ đơn vị, xếp theo cosine lớn hơn tương đương xếp theo khoảng cách Euclid nhỏ hơn. Kết luận cần điều kiện chuẩn hóa, không áp trực tiếp cho mọi vectơ gốc có độ lớn khác nhau.

### 10.2. Một trừ cosine không tự là metric

Đại lượng \(1-\operatorname{cosSim}\) thường được dùng như một mức sai khác, nhưng không thỏa mọi tính chất khoảng cách metric.

Ví dụ, ba vectơ đơn vị có hướng \(0^\circ,45^\circ,90^\circ\). Sai khác giữa hai hướng ngoài là 1, còn tổng hai sai khác liền kề là:

\[
2\left(1-\frac1{\sqrt2}\right)\approx0{,}5858<1.
\]

Nó vi phạm bất đẳng thức tam giác. Không áp một thuật toán đòi hỏi metric chỉ dựa vào việc một biểu thức được gọi là “cosine distance”.

Độ tương tự cao cũng không tự là bằng chứng hai đối tượng có cùng ý nghĩa hoặc cùng quan hệ thực tế. Điều đó còn phụ thuộc cách các đối tượng được biểu diễn thành vectơ.

## 11. Tọa độ và cơ sở phải phù hợp với hình học

Tổng tích các tọa độ biểu diễn tích vô hướng Euclid của các vectơ hình học khi tọa độ dùng cơ sở **trực chuẩn**: các hướng cơ sở vuông góc và có độ dài 1.

Nếu đổi sang một cơ sở khác, không thể luôn giữ nguyên công thức tổng tích tọa độ mà vẫn tuyên bố đang đo cùng hình học gốc.

### 11.1. Ví dụ cơ sở không trực giao

Trong mặt phẳng chuẩn, chọn:

\[
\mathbf b_1=(1,0),\qquad\mathbf b_2=(1,1).
\]

Vectơ \(\mathbf u=\mathbf b_1\) và \(\mathbf v=\mathbf b_2\) có tọa độ theo cơ sở này:

\[
[\mathbf u]_B=(1,0),
\qquad[\mathbf v]_B=(0,1).
\]

Nhân các tọa độ mới rồi cộng cho 0. Nhưng trong hình học chuẩn:

\[
\mathbf u\cdot\mathbf v=(1,0)\cdot(1,1)=1,
\]

và góc thật là \(45^\circ\), không phải \(90^\circ\).

### 11.2. Ma trận Gram giữ lại quan hệ giữa các hướng cơ sở

Đặt:

\[
G_{ij}=\mathbf b_i\cdot\mathbf b_j.
\]

Nếu \(\mathbf c=[\mathbf u]_B\), \(\mathbf d=[\mathbf v]_B\), thì:

\[
\boxed{\mathbf u\cdot\mathbf v=\mathbf c^TG\mathbf d.}
\]

Trong ví dụ:

\[
G=\begin{pmatrix}1&1\\1&2\end{pmatrix}.
\]

Công thức cho đúng tích bằng 1. Với cơ sở trực chuẩn, \(G=I\), nên mới thu lại công thức tổng tích tọa độ.

Thay cơ sở khả nghịch giữ nguyên vectơ trừu tượng, nhưng biểu diễn của phép đo hình học cần được chuyển theo cơ sở. Nếu cố giữ tổng tích chuẩn trong tọa độ mới, ta có thể đang lựa chọn một hình học khác.

## 12. Tích có trọng số, đơn vị và ý nghĩa ứng dụng

### 12.1. Một tích vô hướng có trọng số

Với các trọng số \(w_i>0\), có thể định nghĩa:

\[
\langle\mathbf u,\mathbf v\rangle_w
=\sum_iw_iu_iv_i.
\]

Tích này vẫn đối xứng, tuyến tính và dương xác định. Nó sinh độ dài:

\[
\|\mathbf v\|_w=\sqrt{\sum_iw_iv_i^2}.
\]

Các trọng số làm một số hướng có ảnh hưởng lớn hơn trong phép đo. Cách chọn chúng là một quyết định mô hình, có thể liên quan đơn vị hoặc tầm quan trọng của các đặc trưng.

Nếu cho một trọng số bằng 0, có thể có vectơ khác 0 nhưng độ dài bằng 0. Khi đó không còn tích vô hướng dương xác định trên toàn \(\mathbb R^n\) theo tiêu chuẩn đang dùng.

### 12.2. Vectơ dữ liệu khác đơn vị

Một vectơ có thể chứa số yêu cầu, thời gian và lượng bộ nhớ. Tổng bình phương các giá trị số có thể được tính, nhưng không tự là một độ dài vật lý có ý nghĩa.

Đổi một thành phần từ giây sang mili giây làm số của nó tăng 1000 lần và bình phương tăng một triệu lần. Nếu giữ nguyên phép đo, trọng số tương đối giữa những đặc trưng đã thay đổi.

Chuẩn hóa hoặc chọn trọng số có thể giải quyết mục tiêu cụ thể, nhưng không có một phép đổi thang duy nhất luôn đúng. Cần nêu đại lượng nào muốn nhấn mạnh và cách diễn giải khoảng cách hoặc góc sau biến đổi.

### 12.3. Tích vô hướng cũng là một phép cộng điểm

Nếu \(\mathbf q\) là các số lượng tài nguyên và \(\mathbf c\) là đơn giá tương ứng, tổng chi phí có dạng:

\[
C=\mathbf c\cdot\mathbf q.
\]

Mỗi tích thành phần phải cho cùng đơn vị tiền để phép cộng có nghĩa. Đây là ứng dụng của công thức tổng tích, nhưng không cần diễn giải \(C\) là một góc hình học giữa “vectơ giá” và “vectơ lượng”.

Một phép toán đại số có thể phục vụ nhiều ngữ nghĩa. Chỉ dùng trực giác hình học khi mô hình đã xác định một hình học phù hợp.

## 13. Tính độ dài và góc ổn định trong chương trình

Tích vô hướng và độ dài trực tiếp đều cần \(O(n)\) phép tính với \(n\) thành phần. Nhưng số thực máy có thể gặp tràn số, mất độ chính xác khi cộng những số rất khác thang hoặc triệt tiêu giữa các hạng trái dấu.

### 13.1. Độ dài bằng cách đổi thang trước

Thay vì luôn tính \(\sqrt{\sum_iv_i^2}\) trực tiếp, đặt:

\[
m=\max_i|v_i|.
\]

Nếu \(m=0\), độ dài bằng 0. Nếu \(m>0\):

\[
\boxed{\|\mathbf v\|=m\sqrt{\sum_i(v_i/m)^2}.}
\]

Các thương có độ lớn không vượt 1, giúp tránh bình phương trực tiếp những thành phần quá lớn. Kết quả cuối vẫn có thể vượt miền biểu diễn của kiểu số nếu độ dài thật quá lớn.

### 13.2. Cosine không cần lấy tích hai độ dài quá lớn

Một cách tính theo mô hình số thực hữu hạn, với đầu vào hữu hạn, là chuẩn hóa từng vectơ sau khi đổi thang:

```text
function cosine(u, v):
    kiểm tra cùng số thành phần và các phần tử hữu hạn

    mu = max(abs(u[i]))
    mv = max(abs(v[i]))
    if mu == 0 or mv == 0:
        return UNDEFINED_FOR_ZERO_VECTOR

    su = sqrt(sum((u[i] / mu)^2))
    sv = sqrt(sum((v[i] / mv)^2))

    c = sum(((u[i] / mu) / su) * ((v[i] / mv) / sv))
    return c
```

Để tính góc, đưa \(c\) vào `arccos`. Do sai số làm tròn, kết quả rất sát biên có thể hơi vượt 1 hoặc -1. Sau khi đã xác minh các điều kiện đầu vào và sai khác chỉ là sai số số học nhỏ, có thể chặn về \([-1,1]\) trước khi gọi hàm.

Không dùng phép chặn để che một sai lệch lớn do đầu vào không hợp lệ, chuẩn hóa sai hoặc phép tính tràn. Chương trình cần phân biệt lỗi số học nhỏ với lỗi mô hình.

Một số bài chỉ cần so sánh góc, khi đó có thể so trực tiếp cosine thay vì tính `arccos` cho mọi cặp. Trên \([0,\pi]\), cosine giảm theo góc, nên giá trị cosine lớn hơn tương ứng góc nhỏ hơn.

## 14. Quy trình giải một bài toán tích vô hướng

Có thể làm theo thứ tự:

1. Xác định hai vectơ thuộc cùng không gian và cùng biểu diễn tương thích.
2. Nêu tích vô hướng đang dùng: chuẩn Euclid hay một tích khác.
3. Tính tích vô hướng và bình phương độ dài.
4. Kiểm tra vectơ không trước phép chia để chuẩn hóa, tính góc hoặc chiếu.
5. Dùng công thức phù hợp mục tiêu: góc, khoảng cách, trực giao hay thành phần theo hướng.
6. Kiểm tra dấu, đơn vị và những đẳng thức đối chiếu.
7. Nếu tính trên máy, xem thang số và mức chính xác cần thiết.

Một số kiểm tra nhanh:

- \(\mathbf v\cdot\mathbf v\) không thể âm trong số học thực chính xác.
- \(|\mathbf u\cdot\mathbf v|\le\|\mathbf u\|\|\mathbf v\|\).
- Phần dư sau phép chiếu phải trực giao với hướng chiếu.
- Hai vectơ đơn vị có khoảng cách bình phương bằng \(2-2\cos\theta\).
- Nhân một vectơ với hệ số dương giữ góc, nhưng thay độ dài.

Những kiểm tra này có thể phát hiện lỗi dấu, nhầm chuẩn hoặc dùng nhầm hệ tọa độ trước khi kết quả được diễn giải trong ứng dụng.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Tích vô hướng trả về một vectơ | Nó là tổng các tích thành phần, trả về vô hướng. |
| Tích vô hướng không âm với mọi cặp | Chỉ tự tích luôn không âm; hai vectơ có thể cho tích âm. |
| Tích bằng 0 nghĩa một vectơ bằng 0 | Hai vectơ khác 0 vẫn có thể trực giao. |
| Vectơ không tạo góc vuông với mọi vectơ theo công thức góc | Góc chưa được xác định vì mẫu số bằng 0. |
| Độc lập tuyến tính nghĩa vuông góc | Trực giao khác 0 đủ cho độc lập; chiều ngược lại sai. |
| Độ dài tổng bằng tổng độ dài | Nói chung chỉ có cận trên theo bất đẳng thức tam giác. |
| Hệ số chiếu luôn là độ dài của phần chiếu | Nó phụ thuộc độ dài vectơ hướng; cần phân biệt với thành phần theo hướng đơn vị. |
| Cosine similarity đo cả quy mô | Nó bỏ hệ số nhân dương và chủ yếu giữ hướng trong biểu diễn đã chọn. |
| Một trừ cosine luôn là metric | Có thể vi phạm bất đẳng thức tam giác. |
| Đổi cơ sở rồi giữ nguyên tổng tích luôn đo cùng hình học | Cần chuyển cả biểu diễn tích vô hướng nếu cơ sở mới không trực chuẩn. |
| Cộng bình phương các đặc trưng khác đơn vị tự có ý nghĩa | Cần lựa chọn thang và trọng số theo mô hình. |

## 16. Bài tập tự kiểm tra

### Bài 1: Tích và độ dài

Cho \(\mathbf u=(1,2,-2)\), \(\mathbf v=(2,0,1)\). Tính tích vô hướng, độ dài và quan hệ góc.

**Gợi ý đối chiếu:** Tích bằng \(2+0-2=0\). Hai độ dài là 3 và \(\sqrt5\). Cả hai khác 0 nên góc bằng \(90^\circ\).

### Bài 2: Góc quen thuộc

Tính góc giữa \((1,0)\) và \((-1,1)\).

**Gợi ý đối chiếu:** Cosine bằng \(-1/\sqrt2\), nên góc bằng \(135^\circ\), hay \(3\pi/4\) radian.

### Bài 3: Chuẩn hóa

Chuẩn hóa vectơ \((0,3,4)\). Có thể làm tương tự cho \((0,0,0)\) không?

**Gợi ý đối chiếu:** Độ dài bằng 5, vectơ đơn vị \((0,3/5,4/5)\). Không thể chia vectơ không cho độ dài 0.

### Bài 4: Phép chiếu

Chiếu \(\mathbf u=(2,3)\) lên hướng \(\mathbf v=(1,0)\). Tìm phần chiếu và phần dư.

**Gợi ý đối chiếu:** Phần chiếu \((2,0)\), phần dư \((0,3)\). Phần dư có tích vô hướng 0 với hướng chiếu.

### Bài 5: Kiểm tra Cauchy–Schwarz

Một tính toán báo \(\|\mathbf u\|=2\), \(\|\mathbf v\|=3\), \(\mathbf u\cdot\mathbf v=7\). Ba giá trị có thể đồng thời đúng với tích Euclid không?

**Gợi ý đối chiếu:** Không. Độ lớn tích vô hướng không thể vượt \(2\cdot3=6\).

### Bài 6: Hướng và quy mô

Cosine similarity giữa \((1,2)\) và \((10,20)\) bằng bao nhiêu? Khoảng cách Euclid có bằng 0 không?

**Gợi ý đối chiếu:** Cosine bằng 1 vì cùng hướng. Khoảng cách là \(\|(9,18)\|=9\sqrt5\), khác 0.

### Bài 7: Cơ sở mới

Trong cơ sở \(\mathbf b_1=(1,0)\), \(\mathbf b_2=(1,1)\), hai vectơ có tọa độ \((1,0)\), \((0,1)\). Vì sao không kết luận chúng trực giao trong hình học chuẩn ban đầu?

**Gợi ý đối chiếu:** Chúng là hai vectơ cơ sở không vuông góc. Tích hình học chuẩn bằng \(\mathbf b_1\cdot\mathbf b_2=1\), cần dùng ma trận Gram trong tọa độ mới.

### Bài 8: Tích có trọng số

Với trọng số \((1,4)\), tính độ dài có trọng số của \((3,1)\).

**Gợi ý đối chiếu:** Bình phương độ dài bằng \(1\cdot9+4\cdot1=13\), nên độ dài \(\sqrt{13}\).

## 17. Những điều cần nắm vững

Tích vô hướng Euclid là tổng các tích thành phần. Nó sinh chuẩn Euclid, xác định trực giao và cho góc qua phép chuẩn hóa khi hai vectơ khác 0. Cauchy–Schwarz bảo đảm công thức góc hợp lệ, còn bất đẳng thức tam giác kiểm soát độ dài của tổng.

Phép chiếu tách một vectơ thành phần theo hướng và phần dư trực giao, đồng thời giải bài toán tìm điểm gần nhất trên một đường con. Cosine similarity giữ thông tin hướng nhưng bỏ quy mô, nên cần chọn theo mục tiêu và không tự có mọi tính chất của khoảng cách.

Mọi diễn giải hình học cần đi cùng cơ sở, đơn vị và thang đo phù hợp. Trong chương trình, trường hợp vectơ không, sai số làm tròn và giá trị quá lớn phải được xử lý rõ, để công thức đại số đúng trở thành một phép tính có ý nghĩa trong ứng dụng.