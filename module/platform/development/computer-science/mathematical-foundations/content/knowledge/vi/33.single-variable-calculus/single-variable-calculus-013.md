# Chuỗi lũy thừa và bán kính hội tụ

Một đa thức dùng hữu hạn lũy thừa để biểu diễn một hàm. Chuỗi lũy thừa mở rộng ý tưởng đó sang vô hạn hạng, nhưng đổi lại phải trả lời câu hỏi: **tại những đầu vào nào tổng vô hạn thực sự hội tụ?**

Cấu trúc đặc biệt của chuỗi lũy thừa làm miền hội tụ có hình dạng rất rõ quanh một tâm. Bán kính hội tụ xác định phần bên trong chắc chắn hội tụ tuyệt đối và phần bên ngoài chắc chắn phân kỳ; hai đầu mút cần được xét riêng.

Bài học xây dựng bán kính và khoảng hội tụ, trình bày các phép đạo hàm, tích phân từng hạng, rồi liên hệ với xấp xỉ số. Cần phân biệt việc một chuỗi hội tụ, việc nó biểu diễn một hàm đã cho và việc tổng hữu hạn có đủ chính xác cho một mục tiêu tính toán.

## 1. Chuỗi lũy thừa quanh một tâm

Một chuỗi lũy thừa thực có dạng:

\[
\boxed{\sum_{n=0}^{\infty}a_n(x-c)^n,}
\]

trong đó:

- \(c\in\mathbb R\) là tâm khai triển.
- \(a_n\in\mathbb R\) là các hệ số cố định.
- \(x\) là biến đầu vào.

Hạng bậc 0 được hiểu là hằng số \(a_0\). Vì vậy tại \(x=c\), mọi hạng bậc dương bằng 0 và chuỗi có tổng bằng \(a_0\).

Với mỗi \(x\) cố định, ta được một chuỗi số. Tổng riêng bậc \(N\) là:

\[
S_N(x)=\sum_{n=0}^N a_n(x-c)^n.
\]

Chuỗi hội tụ tại \(x\) nếu dãy số \(S_N(x)\) có giới hạn hữu hạn khi \(N\to\infty\). Khi hội tụ, có thể định nghĩa hàm tổng:

\[
f(x)=\lim_{N\to\infty}S_N(x).
\]

### Ví dụ tâm khác 0

\[
\sum_{n=0}^{\infty}\frac{(x-2)^n}{3^n}
\]

có tâm 2, không phải tâm 0. Khoảng cách cần xem xét là \(|x-2|\), không phải \(|x|\).

Nếu chỉ hữu hạn hệ số khác 0, chuỗi thực chất là một đa thức và hội tụ tại mọi số thực.

## 2. Cấu trúc đặc biệt của miền hội tụ

Với mỗi chuỗi lũy thừa, tồn tại một số \(R\in[0,+\infty]\), gọi là **bán kính hội tụ**, sao cho:

\[
\boxed{|x-c|<R\implies\text{hội tụ tuyệt đối},}
\]

\[
\boxed{|x-c|>R\implies\text{phân kỳ}.}
\]

Khi \(0<R<+\infty\), định lý chưa kết luận tại:

\[
x=c-R,\qquad x=c+R.
\]

Hai điểm này phải được thay trực tiếp vào chuỗi và kiểm tra bằng các tiêu chuẩn chuỗi số.

Các trường hợp biên:

| Bán kính | Miền hội tụ |
|---|---|
| \(R=0\) | Chỉ có tâm \(x=c\) |
| \(0<R<+\infty\) | Khoảng mở \((c-R,c+R)\), có thể thêm từng đầu mút |
| \(R=+\infty\) | Mọi \(x\in\mathbb R\) |

Bán kính là một số, còn khoảng hội tụ là một tập đầu vào. Chỉ ghi \(R=3\) chưa hoàn tất bài yêu cầu tìm khoảng hội tụ.

### 2.1. Vì sao hội tụ ở một điểm kéo theo hội tụ ở các điểm gần tâm hơn?

Giả sử chuỗi hội tụ tại \(x_0\ne c\). Các hạng \(a_n(x_0-c)^n\) tiến về 0 nên bị chặn: tồn tại \(M\) sao cho:

\[
|a_n(x_0-c)^n|\le M.
\]

Với \(|x-c|<|x_0-c|\), đặt \(q=|x-c|/|x_0-c|<1\). Khi đó:

\[
|a_n(x-c)^n|
=|a_n(x_0-c)^n|q^n\le Mq^n.
\]

Chuỗi hình học \(\sum Mq^n\) hội tụ, nên chuỗi tại \(x\) hội tụ tuyệt đối. Đây là lý do không thể có một điểm hội tụ ở xa tâm nhưng một điểm gần tâm hơn lại phân kỳ.

## 3. Tìm bán kính bằng tiêu chuẩn tỷ số

Đặt \(u_n(x)=a_n(x-c)^n\). Nếu các hệ số khác 0 từ một chỉ số đủ lớn và giới hạn:

\[
L=\lim_{n\to\infty}\left|\frac{a_{n+1}}{a_n}\right|
\]

tồn tại, thì tỷ số trị tuyệt đối của các hạng là:

\[
\left|\frac{u_{n+1}(x)}{u_n(x)}\right|
=\left|\frac{a_{n+1}}{a_n}\right||x-c|.
\]

Tiêu chuẩn tỷ số cho hội tụ tuyệt đối khi \(L|x-c|<1\). Vì vậy:

\[
\boxed{R=\frac1L,}
\]

với quy ước \(1/0=+\infty\), \(1/(+\infty)=0\).

Một cách viết tương đương, khi giới hạn và các tỷ số được xác định phù hợp, là:

\[
R=\lim_{n\to\infty}\left|\frac{a_n}{a_{n+1}}\right|.
\]

### Ví dụ

Xét:

\[
\sum_{n=1}^{\infty}\frac{n^2}{4^n}(x+1)^n.
\]

Tâm là \(c=-1\), hệ số \(a_n=n^2/4^n\). Ta có:

\[
\left|\frac{a_{n+1}}{a_n}\right|
=\frac{(n+1)^2}{4n^2}\to\frac14.
\]

Do đó \(R=4\), khoảng mở hội tụ tuyệt đối là:

\[
-5<x<3.
\]

Tại \(x=3\), chuỗi trở thành \(\sum n^2\), phân kỳ. Tại \(x=-5\), hạng là \((-1)^n n^2\), không tiến về 0, nên cũng phân kỳ.

Khoảng hội tụ là \((-5,3)\).

### 3.1. Tỷ số bằng 1 không cho kết luận

Tại đầu mút, giới hạn tỷ số thường bằng 1. Đây là trạng thái tiêu chuẩn tỷ số không kết luận, không phải bằng chứng chuỗi hội tụ hay phân kỳ.

Cũng không dùng công thức tỷ số một cách máy móc khi nhiều hệ số bằng 0 hoặc giới hạn tỷ số không tồn tại. Khi đó có thể đổi cách đánh chỉ số hợp lệ hoặc dùng công thức căn tổng quát.

## 4. Công thức Cauchy–Hadamard

Công thức tổng quát cho bán kính là:

\[
\boxed{R=\frac1{\displaystyle\limsup_{n\to\infty}|a_n|^{1/n}}.}
\]

Ký hiệu \(\limsup\) là giới hạn trên của dãy: nó phản ánh mức giới hạn lớn nhất còn xuất hiện về sau, ngay cả khi dãy không có giới hạn thông thường.

Đặt \(L=\limsup|a_n|^{1/n}\). Với \(x\ne c\):

\[
\limsup_{n\to\infty}|a_n(x-c)^n|^{1/n}
=L|x-c|.
\]

Tiêu chuẩn căn cho hội tụ tuyệt đối nếu tích này nhỏ hơn 1 và phân kỳ nếu lớn hơn 1. Khi bằng 1, phải xét riêng.

Công thức vẫn dùng quy ước \(1/0=+\infty\), \(1/(+\infty)=0\). Hệ số \(a_0\) không ảnh hưởng bán kính.

### Ví dụ có nhiều hệ số bằng 0

Chuỗi:

\[
\sum_{k=0}^{\infty}x^{2k}
=1+x^2+x^4+\cdots
\]

là chuỗi lũy thừa tâm 0 với \(a_n=1\) khi \(n\) chẵn, \(a_n=0\) khi \(n\) lẻ. Tỷ số \(a_{n+1}/a_n\) không dùng trực tiếp được.

Tuy nhiên, \(\limsup|a_n|^{1/n}=1\), nên \(R=1\). Cũng có thể xem nó là chuỗi hình học theo \(x^2\), hội tụ khi \(|x^2|<1\).

Tại \(x=\pm1\), các hạng đều bằng 1, nên phân kỳ. Việc thiếu các lũy thừa lẻ không làm chuỗi mất tính chất chuỗi lũy thừa.

## 5. Hai đầu mút có thể cư xử độc lập

Với \(0<R<+\infty\), khoảng hội tụ có thể có một trong bốn dạng:

\[
(c-R,c+R),\quad[c-R,c+R),
\]

\[
(c-R,c+R],\quad[c-R,c+R].
\]

Các ví dụ tâm 0, bán kính 1:

| Chuỗi | Tại -1 | Tại 1 | Khoảng hội tụ |
|---|---|---|---|
| \(\sum_{n=0}^{\infty}x^n\) | Phân kỳ | Phân kỳ | \((-1,1)\) |
| \(\sum_{n=1}^{\infty}x^n/n\) | Hội tụ có điều kiện | Phân kỳ | \([-1,1)\) |
| \(\sum_{n=1}^{\infty}(-1)^{n+1}x^n/n\) | Phân kỳ | Hội tụ có điều kiện | \((-1,1]\) |
| \(\sum_{n=1}^{\infty}x^n/n^2\) | Hội tụ tuyệt đối | Hội tụ tuyệt đối | \([-1,1]\) |

Ở ví dụ đầu, \(x=-1\) cho các hạng \((-1)^n\), không tiến về 0. Việc hạng có dấu luân phiên không tự đủ cho hội tụ.

Ở ví dụ thứ hai, \(x=-1\) cho chuỗi luân phiên \(\sum(-1)^n/n\), hội tụ vì độ lớn giảm về 0; nhưng chuỗi trị tuyệt đối là chuỗi điều hòa, phân kỳ.

Trong phần bên trong \(|x-c|<R\), không có hội tụ có điều kiện: tất cả đều hội tụ tuyệt đối. Hiện tượng có điều kiện chỉ có thể xuất hiện tại đầu mút trong trường hợp thực hữu hạn đang xét.

## 6. Ví dụ đầy đủ với tâm và thang khác 0

Xét:

\[
\sum_{n=1}^{\infty}\frac{(x-2)^n}{n3^n}.
\]

### Bước 1: Xác định tâm và hệ số

\[
c=2,\qquad a_n=\frac1{n3^n}.
\]

### Bước 2: Tìm bán kính

\[
\left|\frac{a_n}{a_{n+1}}\right|
=3\frac{n+1}{n}\to3.
\]

Suy ra \(R=3\), nên hội tụ tuyệt đối trên \((-1,5)\).

### Bước 3: Kiểm tra đầu trái

Với \(x=-1\):

\[
\frac{(x-2)^n}{n3^n}=\frac{(-1)^n}{n}.
\]

Chuỗi hội tụ có điều kiện.

### Bước 4: Kiểm tra đầu phải

Với \(x=5\), chuỗi trở thành \(\sum1/n\), phân kỳ.

### Kết luận

\[
\boxed{R=3,\qquad\text{khoảng hội tụ }[-1,5).}
\]

Tại tâm \(x=2\), tổng bằng 0 vì chuỗi này bắt đầu từ \(n=1\), tương đương hệ số hằng \(a_0=0\).

Một quy trình đúng phải giữ được cả tâm, bán kính và kết quả riêng của từng đầu mút, thay vì chỉ ghi điều kiện trị tuyệt đối nghiêm ngặt rồi dừng.

## 7. Hai trường hợp R bằng 0 và vô cực

### 7.1. Hệ số tăng quá nhanh

Xét:

\[
\sum_{n=0}^{\infty}n!(x-c)^n.
\]

Với \(x\ne c\), tỷ số trị tuyệt đối của hai hạng liên tiếp là:

\[
(n+1)|x-c|\to+\infty.
\]

Chuỗi phân kỳ tại mọi \(x\ne c\), nên \(R=0\). Tại \(x=c\), chuỗi vẫn có tổng bằng hạng hằng, tức 1.

### 7.2. Hệ số giảm rất nhanh

Với:

\[
\sum_{n=0}^{\infty}\frac{(x-c)^n}{n!},
\]

tỷ số trị tuyệt đối của các hạng là:

\[
\frac{|x-c|}{n+1}\to0
\]

với mọi \(x\) hữu hạn. Vì vậy \(R=+\infty\).

Bán kính vô cực nói chuỗi hội tụ tại mọi số thực hữu hạn; nó không coi \(+\infty\) hay \(-\infty\) là một đầu vào thực để thay vào chuỗi.

## 8. Bán kính của chuỗi không phải miền tự nhiên của một công thức tổng

Chuỗi hình học cho:

\[
\sum_{n=0}^{\infty}x^n=\frac1{1-x},
\qquad |x|<1.
\]

Công thức \(1/(1-x)\) vẫn được xác định tại \(x=2\), nhưng chuỗi \(1+2+4+\cdots\) không hội tụ tại đó. Đẳng thức giữa hàm và chuỗi phải đi cùng miền mà nó đúng.

Tương tự:

\[
\frac1{1+x^2}
=\sum_{n=0}^{\infty}(-1)^n x^{2n},
\qquad |x|<1.
\]

Hàm bên trái được xác định và trơn trên toàn \(\mathbb R\), nhưng chuỗi bên phải có bán kính 1. Tại \(x=1\) hoặc \(-1\), các hạng không tiến về 0.

Vì vậy không suy bán kính chỉ bằng cách nhìn miền xác định thực của công thức tổng. Bán kính thuộc về biểu diễn chuỗi quanh tâm đã chọn và được xác định từ các hệ số.

## 9. Đạo hàm và tích phân từng hạng trong miền hội tụ

Cho:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n
\]

có bán kính \(R>0\). Với \(|x-c|<R\), có thể lấy đạo hàm từng hạng:

\[
\boxed{f'(x)=\sum_{n=1}^{\infty}na_n(x-c)^{n-1}.}
\]

Cũng có thể tích phân từng hạng từ tâm tới một điểm bên trong:

\[
\boxed{\int_c^x f(t)\,dt
=\sum_{n=0}^{\infty}\frac{a_n}{n+1}(x-c)^{n+1}.}
\]

Chuỗi đạo hàm và chuỗi nguyên hàm có **cùng bán kính hội tụ** với chuỗi ban đầu. Nhưng việc có lấy các đầu mút hay không có thể thay đổi.

Phép đạo hàm có thể làm giảm khả năng hội tụ tại đầu mút vì nhân hệ số với \(n\). Phép tích phân có thể cải thiện khả năng đó vì chia cho \(n+1\). Phát biểu chính xác vẫn là cùng bán kính, rồi kiểm tra lại từng đầu mút.

### 9.1. Vì sao việc đổi thứ tự phép toán được phép ở bên trong?

Trên mỗi đoạn đóng nằm hoàn toàn trong \((c-R,c+R)\), chuỗi lũy thừa hội tụ đều. Có thể chọn \(r<\rho<R\) sao cho đoạn đang xét nằm trong \(|x-c|\le r\), rồi chặn các hạng bằng một chuỗi hình học có tỷ số \(r/\rho<1\).

Các chuỗi đạo hàm cũng có bán kính \(R\), nên có những kiểm soát tương ứng trên các đoạn nằm bên trong. Đây là cơ sở để áp dụng các định lý đổi thứ tự giới hạn với đạo hàm hoặc tích phân.

Không được mặc định chuỗi hội tụ đều trên toàn khoảng mở tới sát biên. Ví dụ chuỗi hình học không có cùng một chặn sai số nhỏ trên toàn \((-1,1)\) khi chỉ giữ hữu hạn hạng.

### 9.2. Ví dụ tích phân chuỗi hình học

Từ:

\[
\frac1{1-x}=\sum_{n=0}^{\infty}x^n,
\qquad |x|<1,
\]

tích phân từ 0 tới \(x\) được:

\[
\boxed{-\ln(1-x)=\sum_{n=1}^{\infty}\frac{x^n}{n},
\qquad |x|<1.}
\]

Chuỗi mới vẫn có bán kính 1, nhưng hội tụ tại đầu trái -1, trong khi chuỗi hình học không hội tụ tại đầu đó.

Nếu đạo hàm ngược lại chuỗi mới, ta trở về chuỗi hình học, chỉ được bảo đảm trên \((-1,1)\). Tại \(x=-1\), chuỗi đạo hàm có các hạng \((-1)^{n-1}\), không tiến về 0. Không lấy đạo hàm từng hạng tại đầu mút chỉ vì chuỗi ban đầu hội tụ ở đó.

## 10. Tính liên tục tại đầu mút và định lý Abel

Nếu một chuỗi lũy thừa có bán kính hữu hạn và hội tụ tại một đầu mút, định lý Abel bảo đảm tổng bên trong tiến tới tổng tại đầu mút khi \(x\) tiến ra đầu mút từ phía trong khoảng.

Chẳng hạn:

\[
\ln(1+x)=\sum_{n=1}^{\infty}\frac{(-1)^{n+1}x^n}{n}
\qquad(-1<x<1).
\]

Tại \(x=1\), chuỗi luân phiên hội tụ. Cho \(x\to1^-\), định lý Abel cho:

\[
\ln2=1-\frac12+\frac13-\frac14+\cdots.
\]

Đây là một kết quả về tính liên tục một phía của tổng tại đầu mút hội tụ. Nó không bảo đảm được lấy đạo hàm từng hạng tại đó.

Nếu chuỗi ở đầu mút phân kỳ, không thể dùng kết luận này để gán cho nó một tổng thông thường bằng giá trị giới hạn của một công thức khác.

## 11. Liên hệ với chuỗi Taylor

Nếu một hàm được biểu diễn bởi chuỗi lũy thừa trong một lân cận của \(c\):

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

thì có thể đạo hàm nhiều lần ở bên trong. Thay \(x=c\) cho:

\[
f(c)=a_0,\qquad f'(c)=a_1,
\qquad f''(c)=2!a_2,
\]

và tổng quát:

\[
\boxed{a_n=\frac{f^{(n)}(c)}{n!}.}
\]

Vì vậy biểu diễn lũy thừa của một hàm quanh một tâm, nếu tồn tại trên một lân cận, có các hệ số được xác định duy nhất bởi đạo hàm tại tâm.

Tuy nhiên, việc một hàm có đạo hàm mọi cấp chưa tự bảo đảm hàm bằng chuỗi Taylor của nó. Ví dụ cổ điển là:

\[
f(x)=
\begin{cases}
e^{-1/x^2},&x\ne0,\\
0,&x=0.
\end{cases}
\]

Mọi đạo hàm tại 0 đều bằng 0, nên chuỗi Taylor tại 0 là chuỗi 0, nhưng hàm dương tại mọi \(x\ne0\). Để kết luận một chuỗi Taylor biểu diễn hàm, cần thêm kiểm soát phần dư hoặc một định lý thích hợp.

Phân biệt ba mệnh đề: đã lập được một chuỗi hình thức, chuỗi đó hội tụ, và tổng của nó bằng đúng hàm đang xét. Chúng không tự động tương đương.

## 12. Sai số khi dùng tổng hữu hạn

Trong tính toán, ta dùng \(S_N(x)\) thay vì cộng vô hạn. Sai số là phần đuôi:

\[
R_N(x)=f(x)-S_N(x)
=\sum_{n=N+1}^{\infty}a_n(x-c)^n.
\]

Bán kính chỉ cho biết có hội tụ hay không; nó chưa cho biết phải lấy bao nhiêu hạng để đạt một ngưỡng sai số.

### 12.1. Chặn sai số của chuỗi hình học

Với \(|x|<1\):

\[
\frac1{1-x}-\sum_{n=0}^Nx^n
=\frac{x^{N+1}}{1-x}.
\]

Do đó:

\[
\boxed{|R_N(x)|\le\frac{|x|^{N+1}}{1-|x|}.}
\]

Trên cả đoạn \(|x|\le r<1\), có chặn thống nhất:

\[
|R_N(x)|\le\frac{r^{N+1}}{1-r}.
\]

Với \(x=1/2\), sai số thực tế bằng \(2^{-N}\). Chọn \(N=20\), tức giữ các hạng từ bậc 0 tới bậc 20, cho sai số nhỏ hơn \(10^{-6}\).

Khi \(|x|\) sát 1, cùng một số hạng có thể cho sai số lớn hơn nhiều. Vì vậy vị trí đầu vào trong khoảng hội tụ ảnh hưởng trực tiếp đến chi phí tính gần đúng.

### 12.2. Chuỗi luân phiên tại đầu mút

Với:

\[
\ln2=\sum_{n=1}^{\infty}\frac{(-1)^{n+1}}n,
\]

chặn phần dư luân phiên cho:

\[
|R_N|\le\frac1{N+1}.
\]

Chuỗi hội tụ nhưng chặn sai số giảm chậm hơn nhiều so với hình học ở một điểm nằm sâu trong khoảng. Hội tụ không đồng nghĩa tính gần đúng hiệu quả với ít hạng.

### 12.3. Một hạng nhỏ chưa đủ bảo đảm tổng đuôi nhỏ

Điều kiện hạng tiến về 0 chỉ là điều kiện cần của hội tụ. Chuỗi điều hòa là ví dụ các hạng nhỏ dần nhưng tổng vẫn phân kỳ.

Nếu chứng minh được các hạng phần đuôi thỏa \(|u_{j+1}|\le q|u_j|\) với cùng \(0<q<1\) cho mọi chỉ số đủ lớn liên quan, khi đó có chặn:

\[
\sum_{j=N+1}^{\infty}|u_j|
\le\frac{|u_{N+1}|}{1-q}.
\]

Đó là một tiêu chí có căn cứ để dừng. Chỉ quan sát một tỷ số hoặc một hạng hiện tại nhỏ không tự chứng minh điều kiện cho toàn bộ phần đuôi.

## 13. Đánh giá đa thức và mô hình tính toán

Một tổng riêng là một đa thức theo \(z=x-c\). Có thể tính bằng sơ đồ Horner:

\[
S_N(x)=a_0+z(a_1+z(a_2+\cdots+za_N)\cdots).
\]

```text
z = x - c
value = a[N]
for j từ N - 1 giảm đến 0:
    value = a[j] + z * value
return value
```

Cách này cần \(O(N)\) phép tính số học và lượng bộ nhớ phụ hằng số nếu các hệ số đã có. Nó tránh tính lại từng lũy thừa từ đầu.

Với những chuỗi có quy luật hệ số đơn giản, còn có thể sinh hạng bằng truy hồi. Chẳng hạn với chuỗi mũ, hạng kế tiếp được tính từ hạng trước bằng cách nhân \(z\) rồi chia cho chỉ số mới, thay vì tính giai thừa riêng ở từng bước.

Tuy nhiên, cần tách hai nguồn sai số:

- **Sai số cắt ngọn:** bỏ phần đuôi vô hạn.
- **Sai số số học:** làm tròn khi tính hệ số, hạng và tổng.

Tăng \(N\) làm giảm sai số cắt ngọn trong miền hội tụ theo các điều kiện thích hợp, nhưng không bảo đảm sai số tổng trên máy giảm mãi. Các hạng lớn có dấu trái nhau có thể làm phép cộng mất độ chính xác; hệ số hoặc lũy thừa còn có thể vượt thang biểu diễn.

Một thuật toán dùng chuỗi cần xác định miền đầu vào, chọn biểu diễn thích hợp và có tiêu chí sai số. Đẳng thức chuỗi đúng về mặt toán học là nền tảng, chưa phải toàn bộ thiết kế thuật toán số.

## 14. Quy trình giải một bài khoảng hội tụ

Một lời giải đầy đủ thường gồm:

1. Viết rõ tâm \(c\), hệ số \(a_n\), chỉ số bắt đầu.
2. Dùng tiêu chuẩn tỷ số nếu phù hợp, hoặc công thức căn với \(\limsup\).
3. Suy ra bán kính \(R\), xử lý riêng \(R=0\), \(R=+\infty\) nếu xuất hiện.
4. Với \(0<R<+\infty\), viết khoảng mở \((c-R,c+R)\).
5. Thay từng đầu mút vào chuỗi gốc.
6. Phân loại hội tụ tuyệt đối, có điều kiện hoặc phân kỳ tại từng đầu mút.
7. Ghép thành khoảng hội tụ với ngoặc đúng.
8. Khi lấy đạo hàm hoặc tích phân, giữ bán kính nhưng kiểm tra lại đầu mút nếu cần kết luận ở đó.

Đặc biệt, khi thay một biến mới \(z=(x-c)/s\), phải chuyển điều kiện về lại biến \(x\). Điều kiện \(|z|<1\) không có nghĩa \(|x|<1\).

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Bán kính hội tụ chính là khoảng hội tụ | Bán kính là một số; khoảng còn phụ thuộc tâm và đầu mút. |
| Tỷ số bằng 1 nghĩa chuỗi hội tụ | Tiêu chuẩn tỷ số không kết luận ở trường hợp này. |
| Đã biết R thì biết cả hai đầu mút | Phải kiểm tra từng đầu mút riêng. |
| Dấu luân phiên tự động cho hội tụ | Cần điều kiện về độ lớn, đặc biệt các hạng phải tiến về 0. |
| Bên trong khoảng có thể hội tụ có điều kiện | Với chuỗi lũy thừa, bên trong bán kính luôn hội tụ tuyệt đối. |
| Công thức tổng còn xác định thì chuỗi vẫn biểu diễn nó | Đẳng thức chỉ đúng trên miền hội tụ đã chứng minh. |
| Đạo hàm và tích phân từng hạng giữ nguyên mọi đầu mút | Chúng giữ bán kính, nhưng tập đầu mút có thể đổi. |
| Hàm trơn mọi cấp luôn bằng chuỗi Taylor của nó | Cần thêm điều kiện kiểm soát biểu diễn hoặc phần dư. |
| Một hạng nhỏ bảo đảm phần đuôi nhỏ | Cần một chặn tổng đuôi hoặc tiêu chuẩn hợp lệ. |
| R vô cực nghĩa có thể thay x bằng vô cực | Đầu vào vẫn là các số thực hữu hạn. |
| Có nhiều hệ số 0 thì vẫn dùng mọi tỷ số liên tiếp | Tỷ số có thể không được xác định; dùng căn hoặc đánh chỉ số lại phù hợp. |
| Hội tụ bảo đảm ít hạng là đủ | Tốc độ hội tụ và mức sai số cần phân tích riêng. |

## 16. Bài tập tự kiểm tra

### Bài 1: Tâm và bán kính

Tìm khoảng hội tụ của \(\sum_{n=0}^{\infty}(x-1)^n/2^n\).

**Đối chiếu:** Tâm 1, bán kính 2. Tại hai đầu -1 và 3, hạng không tiến về 0, nên khoảng hội tụ là \((-1,3)\).

### Bài 2: Một đầu mút được lấy

Tìm khoảng hội tụ của \(\sum_{n=1}^{\infty}(x+2)^n/(n5^n)\).

**Đối chiếu:** Tâm -2, bán kính 5. Đầu trái -7 cho chuỗi \(\sum(-1)^n/n\), hội tụ có điều kiện; đầu phải 3 cho chuỗi điều hòa. Khoảng là \([-7,3)\).

### Bài 3: Hai đầu hội tụ tuyệt đối

Với \(\sum_{n=1}^{\infty}(x-4)^n/(n^2 2^n)\), tìm bán kính và kiểm tra đầu mút.

**Đối chiếu:** \(R=2\). Tại \(x=2,6\), chuỗi trị tuyệt đối đều là \(\sum1/n^2\), hội tụ. Khoảng hội tụ là \([2,6]\).

### Bài 4: Bán kính bằng 0

Chuỗi \(\sum_{n=0}^{\infty}n!x^n\) hội tụ ở đâu?

**Đối chiếu:** Chỉ tại \(x=0\), nơi tổng bằng 1. Với mọi \(x\ne0\), tỷ số trị tuyệt đối của các hạng tiến ra vô cực.

### Bài 5: Cùng bán kính, khác đầu mút

Đạo hàm từng hạng của \(\sum_{n=1}^{\infty}x^n/n\) cho chuỗi nào? Có dùng công thức đó tại \(x=-1\) chỉ vì chuỗi gốc hội tụ ở đó không?

**Đối chiếu:** Chuỗi đạo hàm là \(\sum_{n=1}^{\infty}x^{n-1}\), bán kính 1. Tại -1, các hạng không tiến về 0, nên không thể lấy đạo hàm từng hạng tại đầu đó bằng định lý dành cho bên trong.

### Bài 6: Miền của hàm tổng

Hàm \(1/(1-x)\) có giá trị tại \(x=2\). Vì sao chuỗi \(\sum x^n\) không thể được dùng để cộng ra giá trị đó tại 2?

**Đối chiếu:** Chuỗi có bán kính 1; tại 2 các hạng không tiến về 0 và tổng riêng phân kỳ. Giá trị của công thức hữu tỷ ngoài miền biểu diễn không làm chuỗi hội tụ.

### Bài 7: Sai số hình học

Xấp xỉ \(1/(1-x)\) bằng \(S_N(x)=\sum_{n=0}^Nx^n\) tại \(x=1/2\). Cho một giá trị \(N\) để sai số nhỏ hơn \(10^{-6}\).

**Đối chiếu:** Sai số bằng \(2^{-N}\). Chọn \(N=20\) cho sai số khoảng \(9.54\times10^{-7}\), với 21 hạng từ bậc 0 tới 20.

### Bài 8: Hệ số thưa

Chuỗi \(1+x^2+x^4+\cdots\) có bán kính bao nhiêu? Vì sao tỷ số các hệ số theo mọi bậc liên tiếp không thuận tiện?

**Đối chiếu:** Bán kính 1. Hệ số bậc lẻ bằng 0 khiến nhiều tỷ số không xác định. Có thể xem đây là chuỗi hình học theo \(x^2\) hoặc dùng \(\limsup|a_n|^{1/n}=1\).

## 17. Những điều cần nắm vững

Chuỗi lũy thừa có tâm và bán kính hội tụ: bên trong bán kính hội tụ tuyệt đối, bên ngoài phân kỳ, còn từng đầu mút hữu hạn phải được kiểm tra riêng. Công thức tỷ số là một công cụ thuận tiện khi áp dụng được; công thức Cauchy–Hadamard dùng \(\limsup\) là phát biểu tổng quát hơn.

Trong khoảng mở hội tụ, hàm tổng có thể được đạo hàm và tích phân từng hạng, với cùng bán kính. Các kết luận tại đầu mút không tự đi theo; cần phân tích lại hoặc dùng định lý thích hợp như Abel cho giới hạn một phía của tổng.

Khi dùng chuỗi để tính gần đúng, cần thêm một chặn sai số cắt ngọn và xem xét số học máy tính. Việc công thức tổng có nghĩa, việc chuỗi hội tụ và việc một tổng hữu hạn đủ chính xác là ba câu hỏi khác nhau, mỗi câu cần căn cứ riêng.