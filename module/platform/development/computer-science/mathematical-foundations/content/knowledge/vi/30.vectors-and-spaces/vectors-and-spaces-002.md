# Phép cộng vectơ và phép nhân với vô hướng

Một chuyển động có thể gồm nhiều độ dời nối tiếp; một bản ghi dữ liệu có thể gồm nhiều đặc trưng cần cộng hoặc điều chỉnh theo trọng số. Hai thao tác xuất hiện trong cả hai tình huống là cộng vectơ và nhân vectơ với một số. Chúng là nền tảng để diễn đạt tổ hợp tuyến tính, mô hình hóa dữ liệu nhiều chiều và xây dựng các thuật toán đại số tuyến tính.

Bài học làm việc chủ yếu với vectơ thực trong \(\mathbb R^n\). Mục tiêu là hiểu rõ phép toán, ý nghĩa hình học, các quy tắc suy luận và những điều cần giữ đúng khi chuyển công thức sang chương trình.

## 1. Vectơ và vô hướng giữ hai vai trò khác nhau

Một vectơ trong \(\mathbb R^n\) là một bộ có thứ tự gồm \(n\) số thực:

\[
u=(u_1,u_2,\ldots,u_n).
\]

Các số \(u_i\) là tọa độ của vectơ trong hệ tọa độ đang sử dụng. Một vô hướng là một số \(\alpha\in\mathbb R\), dùng làm hệ số tác động lên toàn bộ vectơ.

Ví dụ:

\[
u=(2,-1),\qquad v=(1,3),\qquad\alpha=2.
\]

Ở đây \(u,v\) là vectơ hai chiều, còn \(\alpha\) là một số. Kết quả của \(u+v\) và \(\alpha u\) vẫn là vectơ hai chiều.

Thứ tự tọa độ có ý nghĩa. Nếu một vectơ dữ liệu có cấu trúc `(số lượt đọc, số lượt ghi)`, đổi hai tọa độ là đổi ý nghĩa. Hai mảng cùng có hai phần tử chưa chắc đã là hai vectơ tương thích để cộng nếu chúng sử dụng thứ tự đặc trưng, đơn vị hay hệ tọa độ khác nhau.

## 2. Định nghĩa phép cộng vectơ

Với \(u,v\in\mathbb R^n\), định nghĩa:

\[
u+v=(u_1+v_1,u_2+v_2,\ldots,u_n+v_n).
\]

Ta cộng các tọa độ có cùng chỉ số. Ví dụ:

\[
(2,-1)+(1,3)=(3,2).
\]

Trong ba chiều:

\[
(1,4,-2)+(3,-1,5)=(4,3,3).
\]

Có thể viết theo dạng cột:

\[
\begin{pmatrix}1\\4\\-2\end{pmatrix}
+
\begin{pmatrix}3\\-1\\5\end{pmatrix}
=
\begin{pmatrix}4\\3\\3\end{pmatrix}.
\]

Dạng hàng hay cột là cách trình bày; trong một phép tính cụ thể phải giữ nhất quán kiểu đối tượng. Khi đưa sang phép toán ma trận, hình dạng hàng và cột còn quyết định những phép nhân nào hợp lệ.

Phép cộng vectơ theo định nghĩa này không áp dụng trực tiếp cho hai vectơ khác số chiều. Biểu thức \((1,2)+(3,4,5)\) cần một quy ước nhúng hoặc chuyển đổi được nêu rõ trước khi có ý nghĩa.

## 3. Ý nghĩa hình học: nối hai độ dời

Trong mặt phẳng, vectơ có thể biểu diễn một độ dời. Giả sử đi theo:

\[
u=(2,-1),
\]

nghĩa là sang phải 2 đơn vị và xuống 1 đơn vị. Sau đó đi theo:

\[
v=(1,3),
\]

nghĩa là sang phải thêm 1 đơn vị và lên 3 đơn vị. Độ dời tổng cộng là:

\[
u+v=(3,2).
\]

Đây là quy tắc đầu–đuôi: đặt đuôi của vectơ thứ hai ở đầu của vectơ thứ nhất; vectơ từ điểm xuất phát đến điểm kết thúc là tổng.

```text
O --độ dời u--> A --độ dời v--> B

Độ dời từ O đến B là u + v.
```

Nếu vẽ hai vectơ từ cùng một gốc, tổng của chúng là đường chéo hình bình hành tạo bởi hai vectơ. Có thể tịnh tiến một mũi tên biểu diễn độ dời mà không thay đổi vectơ, miễn giữ nguyên hướng và độ dài.

Phép cộng này mô tả độ dời tổng, không phải tổng quãng đường đã đi. Đi sang phải 2 đơn vị rồi sang trái 2 đơn vị cho độ dời bằng vectơ không, trong khi quãng đường bằng 4 đơn vị.

## 4. Vectơ không, vectơ đối và phép trừ

Vectơ không trong \(\mathbb R^n\) là:

\[
0=(0,0,\ldots,0).
\]

Nó có cùng số chiều với các vectơ đang xét và thỏa:

\[
u+0=u.
\]

Vectơ đối của \(u\) là:

\[
-u=(-u_1,-u_2,\ldots,-u_n).
\]

Khi đó:

\[
u+(-u)=0.
\]

Phép trừ được định nghĩa qua phép cộng vectơ đối:

\[
u-v=u+(-v)
=(u_1-v_1,\ldots,u_n-v_n).
\]

Ví dụ:

\[
(2,-1)-(1,3)=(1,-4).
\]

Nếu \(u,v\) là các vectơ vị trí của hai điểm trong cùng một hệ tọa độ, \(v-u\) biểu diễn độ dời từ điểm có vị trí \(u\) đến điểm có vị trí \(v\). Đổi thứ tự cho độ dời ngược hướng:

\[
u-v=-(v-u).
\]

Phép trừ không giao hoán nói chung. Chẳng hạn \((1,-4)\ne(-1,4)\).

## 5. Định nghĩa phép nhân với vô hướng

Với \(\alpha\in\mathbb R\) và \(u\in\mathbb R^n\), định nghĩa:

\[
\alpha u=(\alpha u_1,\alpha u_2,\ldots,\alpha u_n).
\]

Một hệ số tác động lên tất cả tọa độ, không chỉ một tọa độ được chọn.

Với \(u=(2,-1)\):

\[
2u=(4,-2),\qquad
\frac12u=(1,-\tfrac12),\qquad
-u=(-2,1),\qquad
0u=(0,0).
\]

Phép nhân với vô hướng có đầu vào là một số và một vectơ, đầu ra là một vectơ. Nó khác với tích vô hướng của hai vectơ, vốn là một phép toán khác và thường cho ra một số.

Biểu thức \(uv\) giữa hai vectơ chưa có ý nghĩa xác định nếu không nói rõ loại phép nhân. Nhân từng tọa độ, tích vô hướng, tích ngoài hay nhân ma trận là những phép toán khác nhau; không được dùng thay thế chỉ vì cùng có ký hiệu giống phép nhân.

## 6. Hình học của hệ số dương, âm và bằng không

Với vectơ khác không:

- \(\alpha>0\): \(\alpha u\) cùng hướng với \(u\).
- \(\alpha<0\): \(\alpha u\) ngược hướng với \(u\).
- \(\alpha=0\): kết quả là vectơ không.

Nếu \(|\alpha|>1\), độ dài tăng; nếu \(0<|\alpha|<1\), độ dài giảm.

Dùng độ dài Euclid:

\[
\|u\|=\sqrt{u_1^2+\cdots+u_n^2},
\]

ta có:

\[
\|\alpha u\|
=\sqrt{\alpha^2(u_1^2+\cdots+u_n^2)}
=|\alpha|\|u\|.
\]

Giá trị tuyệt đối là cần thiết. Nhân với \(-2\) không tạo ra độ dài âm; nó đảo hướng và tăng độ dài lên hai lần.

Vectơ không có độ dài 0 và không có hướng xác định theo nghĩa thông thường. Không nên phát biểu nó “cùng hướng” hoặc “ngược hướng” như một vectơ khác không.

## 7. Các quy tắc đại số cơ bản

Với \(u,v,w\in\mathbb R^n\), \(\alpha,\beta\in\mathbb R\), các quy tắc sau luôn đúng trong số học thực chính xác:

| Quy tắc | Biểu thức |
|---|---|
| Giao hoán của phép cộng | \(u+v=v+u\) |
| Kết hợp của phép cộng | \((u+v)+w=u+(v+w)\) |
| Phần tử không | \(u+0=u\) |
| Vectơ đối | \(u+(-u)=0\) |
| Phân phối theo tổng vectơ | \(\alpha(u+v)=\alpha u+\alpha v\) |
| Phân phối theo tổng vô hướng | \((\alpha+\beta)u=\alpha u+\beta u\) |
| Tương thích của nhân vô hướng | \(\alpha(\beta u)=(\alpha\beta)u\) |
| Vô hướng đơn vị | \(1u=u\) |

Hai phép toán còn có tính đóng: tổng của hai vectơ trong \(\mathbb R^n\) vẫn thuộc \(\mathbb R^n\), và nhân một vectơ trong đó với một số thực vẫn cho một vectơ trong đó.

Các quy tắc này mô tả cấu trúc không gian vectơ. Chúng cho phép biến đổi biểu thức mà không cần vẽ hình hay thay tọa độ cụ thể ở mỗi bước.

### Chứng minh mẫu bằng từng tọa độ

Tọa độ thứ \(i\) của \(\alpha(u+v)\) là:

\[
\alpha(u_i+v_i)=\alpha u_i+\alpha v_i,
\]

bằng tọa độ thứ \(i\) của \(\alpha u+\alpha v\). Vì đúng với mọi \(i\), hai vectơ bằng nhau.

Tương tự, tính kết hợp của phép cộng vectơ xuất phát từ:

\[
(u_i+v_i)+w_i=u_i+(v_i+w_i)
\]

trong số thực. Đây là kỹ thuật chứng minh quan trọng: muốn chứng minh hai bộ có thứ tự bằng nhau, chứng minh các tọa độ tương ứng bằng nhau.

## 8. Các hệ quả và quy tắc dấu

Từ định nghĩa hoặc các quy tắc trên, suy ra:

\[
0u=0,\qquad\alpha0=0,\qquad(-1)u=-u.
\]

Ngoài ra:

\[
\begin{aligned}
-(u+v)&=-u-v,\\
\alpha(u-v)&=\alpha u-\alpha v,\\
u-(v+w)&=u-v-w,\\
u-(v-w)&=u-v+w.
\end{aligned}
\]

Dấu trừ trước ngoặc đổi dấu tất cả các hạng trong ngoặc. Ví dụ:

\[
2u-3(u-v)
=2u-3u+3v
=-u+3v.
\]

Nếu \(\alpha\ne0\), có thể định nghĩa chia vectơ cho vô hướng:

\[
\frac{u}{\alpha}=\frac1\alpha u.
\]

Không chia cho vô hướng 0. Cũng không có phép chia hai vectơ \(u/v\) mặc định trong cấu trúc đang xét.

Một quy tắc rút gọn cần điều kiện là:

\[
\alpha u=\alpha v,\quad\alpha\ne0
\Rightarrow u=v.
\]

Nếu \(\alpha=0\), hai vế đều bằng vectơ không với mọi \(u,v\), nên không thể suy ra hai vectơ bằng nhau.

Tương tự, \(\alpha u=\beta u\) chỉ cho phép kết luận \(\alpha=\beta\) khi \(u\ne0\). Có thể chứng minh bằng cách chọn một tọa độ khác không của \(u\) rồi rút gọn trong số thực.

## 9. Tổ hợp tuyến tính

Một biểu thức có dạng:

\[
\alpha_1v_1+\cdots+\alpha_mv_m
\]

được gọi là tổ hợp tuyến tính của các vectơ \(v_1,\ldots,v_m\). Mọi vectơ phải thuộc cùng một không gian và các hệ số lấy từ trường vô hướng đang dùng.

Với:

\[
u=(2,-1),\qquad v=(1,3),
\]

ta có:

\[
\begin{aligned}
2u-3v
&=(4,-2)-(3,9)\\
&=(1,-11).
\end{aligned}
\]

Cách tính theo tọa độ cho cùng kết quả:

\[
2u-3v=(2\cdot2-3\cdot1,\;2\cdot(-1)-3\cdot3).
\]

Tổ hợp tuyến tính cho phép mô tả một đầu ra bằng đóng góp có trọng số của nhiều đầu vào. Nó xuất hiện trong mô hình tuyến tính, xử lý tín hiệu, cập nhật tham số và nhiều thuật toán số.

Tuy nhiên, một tổng có trọng số chưa chắc là trung bình. Để gọi là trung bình có trọng số theo nghĩa thông thường, các trọng số cần không âm và có tổng bằng 1.

## 10. Vectơ đơn vị tọa độ và cách dựng một vectơ

Trong \(\mathbb R^n\), đặt \(e_i\) là vectơ có tọa độ thứ \(i\) bằng 1 và các tọa độ khác bằng 0. Chẳng hạn trong \(\mathbb R^3\):

\[
e_1=(1,0,0),\quad e_2=(0,1,0),\quad e_3=(0,0,1).
\]

Mọi vectơ \(x=(x_1,\ldots,x_n)\) đều có thể viết:

\[
x=x_1e_1+\cdots+x_ne_n.
\]

Ví dụ:

\[
(3,-2,5)=3e_1-2e_2+5e_3.
\]

Mỗi phép nhân vô hướng điều chỉnh một hướng tọa độ; phép cộng ghép các phần lại thành vectơ cần biểu diễn. Các tọa độ do đó có thể được hiểu là hệ số của một tổ hợp tuyến tính theo các vectơ đơn vị.

Trong hệ tọa độ khác, cùng một đối tượng hình học có thể có bộ tọa độ khác. Các phép cộng và nhân vô hướng vẫn mô tả những thao tác với vectơ, miễn mọi tọa độ được chuyển đổi nhất quán.

## 11. Điểm và vectơ độ dời

Trong nhiều ứng dụng hình học, cần phân biệt điểm với vectơ:

- Điểm mô tả một vị trí.
- Vectơ độ dời mô tả sự thay đổi vị trí.
- Điểm cộng vectơ cho một điểm mới.
- Hiệu hai điểm cho một vectơ độ dời.

Ví dụ \(P=(1,2)\), \(Q=(5,4)\), thì:

\[
\overrightarrow{PQ}=Q-P=(4,2).
\]

Đặt độ dời \((4,2)\) tại \(P\) sẽ đi đến \(Q\).

Sau khi chọn một gốc tọa độ, ta thường đồng nhất điểm với vectơ vị trí của nó. Tuy vậy, tổng hai tọa độ điểm không phải một phép toán nội tại giữa các điểm độc lập với lựa chọn gốc. Khi đổi gốc đi \(a\), các tọa độ trở thành \(P-a\), \(Q-a\); tổng của chúng giảm \(2a\), trong khi tọa độ của một điểm cố định chỉ giảm \(a\).

Ngược lại:

\[
(Q-a)-(P-a)=Q-P,
\]

nên vectơ độ dời không phụ thuộc vào việc chọn gốc. Phân biệt kiểu `Point` và `Vector` trong chương trình có thể giúp ngăn những phép tính đúng về số nhưng sai về ý nghĩa hình học.

## 12. Trung bình, nội suy và tổ hợp lồi

Trung điểm của hai điểm \(P,Q\) có tọa độ:

\[
M=\frac12P+\frac12Q.
\]

Tổng các hệ số bằng 1, nên biểu thức vẫn mô tả cùng một điểm khi thay đổi gốc tọa độ.

Tổng quát hơn:

\[
P(t)=(1-t)P+tQ
=P+t(Q-P).
\]

Nếu \(0\le t\le1\), điểm \(P(t)\) nằm trên đoạn nối \(P\) và \(Q\). Với \(P=(1,2)\), \(Q=(5,4)\), \(t=1/4\):

\[
P(t)=(1,2)+\frac14(4,2)=(2,\tfrac52).
\]

Nếu \(t<0\) hoặc \(t>1\), công thức vẫn đúng nhưng điểm nằm trên phần kéo dài của đường thẳng, ngoài đoạn.

Với nhiều vectơ hoặc điểm, biểu thức:

\[
\lambda_1v_1+\cdots+\lambda_mv_m,
\qquad\lambda_i\ge0,\quad\sum_i\lambda_i=1
\]

là một tổ hợp lồi. Điều kiện không âm và tổng bằng 1 phân biệt nó với tổ hợp tuyến tính bất kỳ.

Ví dụ ba bản ghi có cùng hai đặc trưng:

\[
v_1=(10,2),\quad v_2=(20,4),\quad v_3=(30,8).
\]

Với trọng số \(0{,}2;0{,}5;0{,}3\):

\[
0{,}2v_1+0{,}5v_2+0{,}3v_3=(21,4{,}8).
\]

Phép lấy trung bình thực hiện riêng trên từng đặc trưng, theo cùng bộ trọng số.

## 13. Vectơ trong mô hình dữ liệu và đơn vị đo

Một vectơ trong khoa học máy tính có thể là số đếm, đặc trưng của đối tượng, giá trị tín hiệu tại các thời điểm hoặc tham số mô hình. Ý nghĩa từng tọa độ quyết định phép toán có phù hợp hay không.

Giả sử vectơ độ dời dùng đơn vị mét:

\[
u=(2,-1)\text{ m},\qquad v=(1,3)\text{ m}.
\]

Có thể cộng chúng để được \((3,2)\) mét. Nếu một vectơ đo bằng centimét, cần đổi đơn vị trước khi cộng theo số liệu.

Với vận tốc không đổi \(v\) và khoảng thời gian \(\Delta t\), độ dời là:

\[
\Delta x=\Delta t\,v.
\]

Lúc này hệ số thời gian còn mang đơn vị; tích làm thay đổi đơn vị từ vận tốc sang độ dời. Trong đại số vectơ thuần túy trên \(\mathbb R\), vô hướng là số; khi mô hình hóa vật lý, chương trình hoặc người lập mô hình cần quản lý thêm kiểu đơn vị.

Một vectơ đặc trưng có thể có các tọa độ đo bằng những đơn vị khác nhau. Phép cộng hai bản ghi vẫn có thể hợp lệ theo từng tọa độ nếu các đặc trưng tương ứng tương thích. Nhưng việc diễn giải độ dài Euclid hoặc khoảng cách giữa bản ghi sẽ phụ thuộc vào thang đo và cách chuẩn hóa; không tự có ý nghĩa chỉ vì dữ liệu được lưu trong một mảng số.

## 14. Không phải tập vectơ nào cũng là không gian vectơ

Các phép toán có thể được định nghĩa trong không gian lớn, nhưng một tập con chưa chắc đóng với những phép toán đó.

Ví dụ tập các vectơ xác suất hai thành phần:

\[
S=\{(p_1,p_2):p_i\ge0,\;p_1+p_2=1\}.
\]

Hai phần tử:

\[
p=(0{,}2,0{,}8),\qquad q=(0{,}5,0{,}5)
\]

có tổng:

\[
p+q=(0{,}7,1{,}3),
\]

không thuộc \(S\) vì tổng tọa độ bằng 2. Nhân \(p\) với \(-1\) còn tạo tọa độ âm. Vì vậy \(S\) không phải không gian vectơ với phép cộng và nhân vô hướng thông thường.

Tuy nhiên, mọi tổ hợp lồi của \(p,q\) vẫn là vectơ xác suất. Đây là một cấu trúc yếu hơn tính đóng với mọi tổ hợp tuyến tính.

Tương tự, tập các bộ số đếm không âm không đóng với phép nhân bởi số thực âm. Các bộ số đếm vẫn có thể được xem là vectơ trong không gian thực bao quanh, nhưng các phép toán có thể đưa kết quả ra ngoài miền dữ liệu hợp lệ của ứng dụng.

Khi thiết kế mô hình, cần phân biệt “được lưu bằng các tọa độ” với “tạo thành một không gian vectơ dưới các phép toán đã chọn”.

## 15. Phép cộng và nhân vô hướng ngoài các mũi tên hình học

Cùng một cấu trúc xuất hiện ở những đối tượng không được vẽ như mũi tên.

### Đa thức có bậc bị chặn

Với các đa thức thực bậc không quá \(m\), kể cả đa thức không, định nghĩa cộng và nhân vô hướng theo hệ số. Ví dụ:

\[
p(x)=1+2x,\qquad q(x)=3-x.
\]

Khi đó:

\[
(p+q)(x)=4+x,\qquad(3p)(x)=3+6x.
\]

Nếu biểu diễn bằng các hệ số theo thứ tự \((a_0,a_1)\), đây chính là:

\[
(1,2)+(3,-1)=(4,1).
\]

### Hàm trên cùng một miền

Với hai hàm thực \(f,g\) có cùng miền xác định, có thể cộng và nhân vô hướng theo từng đầu vào:

\[
(f+g)(t)=f(t)+g(t),\qquad(\alpha f)(t)=\alpha f(t).
\]

Các quy tắc phân phối và kết hợp vẫn được chứng minh từ quy tắc của số thực tại mỗi \(t\). Từ đó, ý tưởng “vectơ” mở rộng vượt ra ngoài một bộ tọa độ hữu hạn.

Các ví dụ này giúp hiểu vai trò của định nghĩa trừu tượng: điều quan trọng là các đối tượng và phép toán thỏa quy tắc nào, không phải chúng có hình thức mũi tên hay không.

## 16. Thuật toán cho vectơ nhiều chiều

Với biểu diễn đặc gồm \(n\) tọa độ, phép cộng có thể tính bằng một vòng lặp:

```text
ADD(u, v):
    yêu cầu length(u) = length(v)
    tạo result có cùng số chiều
    với i từ 0 đến n - 1:
        result[i] = u[i] + v[i]
    trả về result
```

Nhân với vô hướng cũng có một vòng lặp:

```text
SCALE(alpha, u):
    tạo result có cùng số chiều
    với i từ 0 đến n - 1:
        result[i] = alpha * u[i]
    trả về result
```

Nếu mỗi phép toán trên tọa độ tốn thời gian hằng số, cả hai thuật toán có thời gian \(\Theta(n)\). Nếu tạo vectơ mới, vùng lưu kết quả chiếm \(\Theta(n)\). Nếu sửa trực tiếp trên mảng đầu vào, vùng nhớ phụ có thể chỉ là \(O(1)\), nhưng cần quản lý việc nhiều đối tượng cùng tham chiếu một mảng.

Với vectơ thưa, nhiều tọa độ bằng 0 không cần lưu. Khi cộng, chỉ những chỉ số xuất hiện trong ít nhất một đầu vào mới có thể cho kết quả khác không. Hai giá trị ở cùng chỉ số còn có thể triệt tiêu nhau; cấu trúc lưu trữ cần loại bỏ số 0 nếu muốn giữ biểu diễn thưa chuẩn.

Chi phí của phép cộng thưa phụ thuộc cách lưu các chỉ số và truy cập chúng. Không thể khẳng định mọi phép cộng vectơ đều có cùng chi phí chỉ từ số chiều toán học.

## 17. Ví dụ Java: giá trị vectơ hai chiều bất biến

Lớp dưới đây dùng `record` để biểu diễn một vectơ hai chiều. Mỗi phép toán trả về một giá trị mới:

```java
public class VectorExample {
    record Vec2(double x, double y) {
        Vec2 {
            if (!Double.isFinite(x) || !Double.isFinite(y)) {
                throw new IllegalArgumentException(
                    "Vector coordinates must be finite"
                );
            }
        }

        Vec2 add(Vec2 other) {
            return new Vec2(x + other.x(), y + other.y());
        }

        Vec2 scale(double factor) {
            if (!Double.isFinite(factor)) {
                throw new IllegalArgumentException(
                    "Scalar must be finite"
                );
            }
            return new Vec2(factor * x, factor * y);
        }

        Vec2 subtract(Vec2 other) {
            return new Vec2(x - other.x(), y - other.y());
        }
    }

    public static void main(String[] args) {
        Vec2 u = new Vec2(2.0, -1.0);
        Vec2 v = new Vec2(1.0, 3.0);

        System.out.println(u.add(v));
        // Vec2[x=3.0, y=2.0]

        System.out.println(u.scale(2.0));
        // Vec2[x=4.0, y=-2.0]

        System.out.println(u.subtract(v));
        // Vec2[x=1.0, y=-4.0]

        Vec2 combination = u.scale(2.0).subtract(v.scale(3.0));
        System.out.println(combination);
        // Vec2[x=1.0, y=-11.0]
    }
}
```

Kiểu `Vec2` cố định số chiều ngay trong cấu trúc dữ liệu. Kiểm tra hữu hạn tránh lưu `NaN` và vô cực; nếu một phép tính tràn thành vô cực, việc tạo kết quả cũng bị từ chối.

Đây là lựa chọn chính sách cho ví dụ, không phải mọi thư viện vectơ đều có cùng quy tắc. Việc dùng `double` cũng có nghĩa chương trình thực hiện số học gần đúng, không phải toàn bộ số thực của định nghĩa toán học.

## 18. Số thực dấu phẩy động không giữ mọi đẳng thức đúng tuyệt đối

Trong toán học thực chính xác:

\[
(u+v)+w=u+(v+w).
\]

Với máy tính, mỗi phép toán có thể làm tròn. Ngay ở một tọa độ, lấy:

\[
a=10^{16},\qquad b=-10^{16},\qquad c=1.
\]

Trong số học `double` thông dụng, biểu thức \((a+b)+c\) có thể cho 1, còn \(a+(b+c)\) cho 0 vì số 1 bị mất khi cộng với một số có độ lớn quá lớn.

Nếu đặt các giá trị đó vào cùng một tọa độ của ba vectơ, tính kết hợp cũng có thể sai khi kiểm tra bằng so sánh máy tuyệt đối. Điều này không phủ định quy tắc của không gian vectơ trên \(\mathbb R\); nó phản ánh giới hạn của biểu diễn số.

Một số nguyên tắc thực hành:

- Chọn kiểu số và mức chính xác phù hợp với dữ liệu.
- Khi so sánh kết quả tính gần đúng, xác định sai số tuyệt đối và tương đối có ý nghĩa với bài toán.
- Chú ý triệt tiêu khi trừ hai số gần nhau, tràn số và mất những đóng góp nhỏ khi cộng với số rất lớn.
- Nếu thay đổi thứ tự cộng hoặc chia công việc để chạy song song, có thể thu được các kết quả hơi khác nhau.

Một ngưỡng sai số không biến số học gần đúng thành số học chính xác. Nó là một phần của tiêu chí chấp nhận kết quả và phải gắn với thang đo của dữ liệu.

## 19. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Cộng hai vectơ bằng cách cộng tất cả tọa độ thành một số | Phép cộng vectơ cộng từng cặp tọa độ và giữ số chiều |
| Nhân vectơ với 3 chỉ thay đổi một tọa độ | Mọi tọa độ đều nhân với 3 |
| Hệ số âm tạo ra độ dài âm | Hệ số âm đảo hướng; độ dài nhân với giá trị tuyệt đối |
| Phép trừ giao hoán như phép cộng | \(u-v=-(v-u)\), thường không bằng \(v-u\) |
| Hai mảng cùng kích thước luôn cộng được về ý nghĩa | Cần cùng cách gán đặc trưng, hệ tọa độ và đơn vị tương ứng |
| Mọi tổng có trọng số đều là trung bình | Trung bình thông thường cần trọng số không âm, tổng bằng 1 |
| Một tập các vectơ tự động là không gian vectơ | Tập đó còn phải đóng và thỏa các quy tắc với phép toán đã chọn |
| Đẳng thức số thực luôn đúng từng bit với `double` | Làm tròn có thể thay đổi kết quả của các biến đổi và thứ tự tính |

Khi gặp lỗi, nên kiểm tra lần lượt kiểu đối tượng, số chiều, ý nghĩa tọa độ, phép biến đổi đại số và cuối cùng là biểu diễn số. Một công thức đúng về đại số vẫn có thể không phù hợp với dữ liệu nếu giả thiết mô hình bị sai.

## 20. Bài tập tự kiểm tra

### Bài 1: tính theo tọa độ

Cho \(u=(2,-1)\), \(v=(1,3)\). Tính \(u+v\), \(u-v\), \(-2u\) và \(2u-3v\).

**Gợi ý lời giải:** Kết quả lần lượt là \((3,2)\), \((1,-4)\), \((-4,2)\), \((1,-11)\).

### Bài 2: rút gọn biểu thức

Rút gọn:

\[
3(u+2v)-2(2u-v).
\]

**Gợi ý lời giải:** Phân phối rồi gom hệ số:

\[
3u+6v-4u+2v=-u+8v.
\]

### Bài 3: tìm hệ số

Với \(u=(2,0)\), \(v=(0,3)\), tìm \(\alpha,\beta\) sao cho:

\[
\alpha u+\beta v=(6,-3).
\]

**Gợi ý lời giải:** So sánh từng tọa độ: \(2\alpha=6\), \(3\beta=-3\), nên \(\alpha=3\), \(\beta=-1\).

### Bài 4: kiểm tra một phép rút gọn

Từ \(\alpha u=\beta u\), có luôn suy ra \(\alpha=\beta\) không?

**Gợi ý lời giải:** Không nếu \(u=0\). Khi \(u\ne0\), ít nhất một tọa độ khác không cho phép rút gọn và suy ra hai hệ số bằng nhau.

### Bài 5: nội suy điểm

Cho \(P=(1,2)\), \(Q=(5,4)\). Tính \(P+\tfrac14(Q-P)\) và giải thích vị trí kết quả.

**Gợi ý lời giải:** Kết quả là \((2,5/2)\), nằm trên đoạn \(PQ\), cách \(P\) một phần tư vectơ độ dời từ \(P\) đến \(Q\).

### Bài 6: miền dữ liệu có đóng không?

Tập các vectơ có mọi tọa độ không âm có tạo thành không gian vectơ trên \(\mathbb R\) với phép toán thông thường không?

**Gợi ý lời giải:** Không. Lấy một vectơ có tọa độ dương rồi nhân với \(-1\), kết quả ra ngoài tập. Một điều kiện đóng không đúng đã đủ bác bỏ khả năng là không gian vectơ đó.

### Bài 7: độ dời và quãng đường

Một đối tượng đi theo \(u=(3,0)\) rồi theo \(v=(-3,0)\). Độ dời tổng và quãng đường đã đi là bao nhiêu?

**Gợi ý lời giải:** Độ dời là \(u+v=(0,0)\). Quãng đường bằng \(3+3=6\) đơn vị. Phép cộng vectơ có thể triệt tiêu hướng, còn độ dài từng chặng vẫn dương.

### Bài 8: liên hệ với thuật toán

Vì sao phép cộng hai vectơ đặc \(n\) chiều có thời gian \(\Theta(n)\) theo mô hình mỗi phép cộng tọa độ tốn thời gian hằng số?

**Gợi ý lời giải:** Thuật toán phải tạo ra \(n\) tọa độ kết quả và thực hiện một phép cộng cho mỗi tọa độ. Vòng lặp dùng số bước tuyến tính theo \(n\); không chỉ số chiều mà cả biểu diễn đặc và mô hình chi phí đã nêu là các giả thiết cần có.

## 21. Những điểm cần ghi nhớ

Phép cộng vectơ cộng các tọa độ tương ứng; phép nhân với vô hướng nhân tất cả tọa độ với cùng một hệ số. Chúng giữ nguyên không gian tọa độ và thỏa các quy tắc giao hoán, kết hợp, phân phối cùng quy tắc về vectơ không và vectơ đối.

Về hình học, tổng vectơ ghép các độ dời, còn nhân với vô hướng thay đổi độ dài và có thể đảo hướng. Tổ hợp tuyến tính ghép nhiều đóng góp có trọng số; trung bình và nội suy thêm những điều kiện cụ thể lên các trọng số.

Khi chuyển sang dữ liệu và chương trình, cần giữ đúng số chiều, ý nghĩa từng tọa độ, đơn vị, kiểu điểm hay vectơ và mức chính xác của số học. Những điều kiện đó nối phép biến đổi đại số với một mô hình có ý nghĩa và một cách cài đặt đáng tin cậy.
