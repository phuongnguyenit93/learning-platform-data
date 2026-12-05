# Phép cộng vectơ và phép nhân với vô hướng

## 1. Vectơ biểu diễn đại lượng có hướng

Trong khoa học máy tính và toán học ứng dụng, nhiều đại lượng được mô tả bằng một danh sách các thành phần có thứ tự. Một điểm trong mặt phẳng có thể được biểu diễn bởi hai tọa độ; một trạng thái trong không gian ba chiều có ba thành phần; một bản ghi đặc trưng của dữ liệu có thể được biểu diễn bởi một vectơ gồm nhiều số thực.

Vectơ không chỉ lưu các con số mà còn có những phép toán giúp kết hợp và biến đổi chúng. Hai phép toán cơ bản nhất là **phép cộng vectơ** và **phép nhân vectơ với vô hướng**. Chúng cho phép gộp các tác động, thay đổi độ lớn, đảo hướng và tạo ra các tổ hợp tuyến tính.

Trong bài học này, ta tập trung vào cách định nghĩa, tính toán, diễn giải hình học và sử dụng hai phép toán trên trong không gian \(\mathbb R^n\).

## 2. Biểu diễn vectơ

### 2.1. Vectơ trong không gian tọa độ

Một vectơ trong \(\mathbb R^n\) là một bộ có thứ tự gồm \(n\) số thực:

\[
\mathbf u=(u_1,u_2,\ldots,u_n).
\]

Ta thường viết vectơ dưới dạng cột:

\[
\mathbf u=
\begin{bmatrix}
u_1\\u_2\\\vdots\\u_n
\end{bmatrix}.
\]

Mỗi \(u_i\) được gọi là một thành phần hoặc tọa độ của vectơ. Thứ tự các thành phần có ý nghĩa: nói chung \((u_1,u_2)\) khác \((u_2,u_1)\).

Ví dụ:

\[
\mathbf u=(3,-2),\qquad
\mathbf v=(1,4)
\]

là hai vectơ trong mặt phẳng \(\mathbb R^2\), còn

\[
\mathbf w=(2,0,-1)
\]

là một vectơ trong không gian \(\mathbb R^3\).

### 2.2. Vectơ hình học và vectơ tọa độ

Trong mặt phẳng hoặc không gian ba chiều, có thể hình dung vectơ như một mũi tên có điểm đầu, điểm cuối, độ dài và hướng. Khi đặt điểm đầu tại gốc tọa độ, vectơ được biểu diễn bằng tọa độ của điểm cuối.

Hai mũi tên có điểm đầu khác nhau nhưng cùng độ dài và cùng hướng biểu diễn cùng một vectơ tự do. Vì vậy, phép toán vectơ không phụ thuộc vị trí đặt mũi tên, mà phụ thuộc vào các thành phần và hướng của nó.

Cần phân biệt điểm và vectơ:

- Điểm biểu diễn một vị trí.
- Vectơ biểu diễn độ dời hoặc một đại lượng có hướng.
- Hiệu tọa độ của hai điểm \(B-A\) tạo thành vectơ độ dời từ \(A\) đến \(B\).

Trong các phép tính tọa độ, một điểm và một vectơ có thể cùng được ghi bằng một bộ số, nhưng ý nghĩa hình học của chúng khác nhau.

## 3. Phép cộng vectơ

### 3.1. Định nghĩa theo tọa độ

Cho hai vectơ cùng thuộc \(\mathbb R^n\):

\[
\mathbf u=(u_1,u_2,\ldots,u_n),\qquad
\mathbf v=(v_1,v_2,\ldots,v_n).
\]

Tổng của chúng là vectơ thu được bằng cách cộng các thành phần ở cùng vị trí:

\[
\boxed{
\mathbf u+\mathbf v
=(u_1+v_1,u_2+v_2,\ldots,u_n+v_n).
}
\]

Phép cộng chỉ được định nghĩa trực tiếp giữa các vectơ có cùng số thành phần. Không thể cộng một vectơ trong \(\mathbb R^2\) với một vectơ trong \(\mathbb R^3\) nếu chưa xác định một phép chuyển đổi hoặc cách nhúng thích hợp.

### 3.2. Ví dụ tính theo tọa độ

Cho

\[
\mathbf u=(3,-2),\qquad \mathbf v=(1,4).
\]

Ta cộng từng thành phần:

\[
\begin{aligned}
\mathbf u+\mathbf v
&=(3+1,-2+4)\\
&=\boxed{(4,2)}.
\end{aligned}
\]

Trong \(\mathbb R^3\), nếu

\[
\mathbf a=(2,0,-1),\qquad
\mathbf b=(-3,5,4),
\]

thì

\[
\mathbf a+\mathbf b
=(2-3,0+5,-1+4)=(-1,5,3).
\]

Mỗi thành phần được xử lý độc lập theo vị trí; không cộng chéo các tọa độ.

### 3.3. Diễn giải hình học: quy tắc đầu–đuôi

Để cộng hai vectơ hình học, ta tịnh tiến vectơ thứ hai sao cho điểm đầu của nó trùng với điểm cuối của vectơ thứ nhất. Vectơ tổng là mũi tên đi từ điểm đầu của vectơ thứ nhất đến điểm cuối của vectơ thứ hai sau khi tịnh tiến.

Đây là **quy tắc đầu–đuôi**. Ta cũng có thể đặt hai vectơ cùng điểm đầu và dựng hình bình hành; đường chéo xuất phát từ điểm chung biểu diễn tổng của hai vectơ.

Ví dụ, nếu một vật dịch chuyển 3 mét sang phải rồi 2 mét lên trên, độ dời tổng là vectơ \((3,2)\) mét. Nếu thực hiện hai độ dời theo thứ tự ngược lại, kết quả cuối vẫn như nhau.

### 3.4. Tổng của nhiều vectơ

Với các vectơ \(\mathbf v_1,\ldots,\mathbf v_k\) cùng thuộc \(\mathbb R^n\), tổng được tính theo từng thành phần:

\[
\sum_{j=1}^{k}\mathbf v_j
=\left(
\sum_{j=1}^{k}v_{j1},
\ldots,
\sum_{j=1}^{k}v_{jn}
\right).
\]

Chẳng hạn, tổng ba vectơ \((1,0),(2,3),(-1,4)\) là

\[
(1,0)+(2,3)+(-1,4)=(2,7).
\]

Trong mô hình chuyển động, tổng này có thể biểu diễn độ dời sau nhiều bước liên tiếp. Trong xử lý dữ liệu, nó có thể biểu diễn việc cộng các thành phần đóng góp từ nhiều nguồn.

## 4. Phép nhân vectơ với vô hướng

### 4.1. Định nghĩa

Một **vô hướng** là một số thực. Cho vectơ

\[
\mathbf u=(u_1,u_2,\ldots,u_n)
\]

và số thực \(c\). Tích của \(c\) với \(\mathbf u\) được định nghĩa bằng cách nhân từng thành phần với \(c\):

\[
\boxed{
c\mathbf u=(cu_1,cu_2,\ldots,cu_n).
}
\]

Kết quả vẫn là một vectơ trong cùng không gian \(\mathbb R^n\).

### 4.2. Ví dụ

Cho \(\mathbf u=(3,-2)\). Khi nhân với \(2\):

\[
2\mathbf u=(2\cdot3,2\cdot(-2))=(6,-4).
\]

Khi nhân với \(-1\):

\[
-\mathbf u=(-3,2).
\]

Khi nhân với \(0\):

\[
0\mathbf u=(0,0),
\]

là vectơ không.

### 4.3. Ý nghĩa hình học của hệ số vô hướng

Phép nhân với \(c\) làm thay đổi độ dài và có thể thay đổi hướng của vectơ:

- Nếu \(c>1\), vectơ dài hơn theo hệ số \(c\), giữ nguyên hướng.
- Nếu \(0<c<1\), vectơ ngắn đi theo hệ số \(c\), giữ nguyên hướng.
- Nếu \(c=1\), vectơ không đổi.
- Nếu \(c=0\), kết quả là vectơ không.
- Nếu \(c<0\), hướng bị đảo ngược và độ dài được nhân với \(|c|\).

Ví dụ, \(3\mathbf u\) cùng hướng với \(\mathbf u\) và dài gấp ba; \(-2\mathbf u\) ngược hướng với \(\mathbf u\) và dài gấp đôi.

### 4.4. Độ dài sau khi nhân vô hướng

Với chuẩn Euclid:

\[
\|\mathbf u\|=\sqrt{u_1^2+\cdots+u_n^2},
\]

ta có:

\[
\boxed{\|c\mathbf u\|=|c|\|\mathbf u\|.}
\]

Trị tuyệt đối xuất hiện vì độ dài luôn không âm, kể cả khi \(c\) âm.

Ví dụ, \(\mathbf u=(3,4)\) có độ dài

\[
\|\mathbf u\|=\sqrt{3^2+4^2}=5.
\]

Vectơ \(-2\mathbf u=(-6,-8)\) có độ dài \(10=|-2|\cdot5\), nhưng hướng ngược với \(\mathbf u\).

## 5. Các quy tắc đại số

Phép cộng và phép nhân với vô hướng tuân theo những quy tắc nhất quán trong \(\mathbb R^n\). Với các vectơ \(\mathbf u,\mathbf v,\mathbf w\) và các số thực \(a,b\):

| Quy tắc | Đẳng thức |
|---|---|
| Giao hoán của phép cộng | \(\mathbf u+\mathbf v=\mathbf v+\mathbf u\) |
| Kết hợp của phép cộng | \((\mathbf u+\mathbf v)+\mathbf w=\mathbf u+(\mathbf v+\mathbf w)\) |
| Vectơ không | \(\mathbf u+\mathbf 0=\mathbf u\) |
| Vectơ đối | \(\mathbf u+(-\mathbf u)=\mathbf 0\) |
| Nhân với 1 | \(1\mathbf u=\mathbf u\) |
| Kết hợp vô hướng | \(a(b\mathbf u)=(ab)\mathbf u\) |
| Phân phối theo tổng vectơ | \(a(\mathbf u+\mathbf v)=a\mathbf u+a\mathbf v\) |
| Phân phối theo tổng vô hướng | \((a+b)\mathbf u=a\mathbf u+b\mathbf u\) |

### 5.1. Vectơ không

Vectơ không trong \(\mathbb R^n\) là

\[
\mathbf 0=(0,0,\ldots,0).
\]

Nó là phần tử trung hòa của phép cộng: cộng vectơ không không làm thay đổi vectơ ban đầu. Vectơ không cũng là kết quả khi nhân bất kỳ vectơ nào với số 0.

### 5.2. Vectơ đối

Với \(\mathbf u=(u_1,\ldots,u_n)\), vectơ đối là

\[
-\mathbf u=(-u_1,\ldots,-u_n).
\]

Ta có \(\mathbf u+(-\mathbf u)=\mathbf 0\). Về hình học, hai vectơ đối có cùng độ dài nhưng ngược hướng.

Hiệu hai vectơ được định nghĩa thông qua vectơ đối:

\[
\boxed{\mathbf u-\mathbf v=\mathbf u+(-\mathbf v).}
\]

Ví dụ:

\[
(5,2)-(1,7)=(5,2)+(-1,-7)=(4,-5).
\]

### 5.3. Giải thích các quy tắc bằng tọa độ

Các quy tắc trên được suy ra từ những tính chất tương ứng của số thực. Chẳng hạn:

\[
\begin{aligned}
a(\mathbf u+\mathbf v)
&=a(u_1+v_1,\ldots,u_n+v_n)\\
&=(a(u_1+v_1),\ldots,a(u_n+v_n))\\
&=(au_1+av_1,\ldots,au_n+av_n)\\
&=a\mathbf u+a\mathbf v.
\end{aligned}
\]

Tương tự, tính kết hợp của phép cộng vectơ đúng vì phép cộng số thực kết hợp ở từng tọa độ. Do đó ta có thể nhóm các phép cộng theo cách thuận tiện mà không làm thay đổi kết quả.

## 6. Tổ hợp tuyến tính

Một biểu thức có dạng

\[
\boxed{
\mathbf w=a_1\mathbf v_1+a_2\mathbf v_2+\cdots+a_k\mathbf v_k
}
\]

được gọi là **tổ hợp tuyến tính** của các vectơ \(\mathbf v_1,\ldots,\mathbf v_k\), với các hệ số vô hướng \(a_1,\ldots,a_k\).

Ta thực hiện bằng cách nhân từng vectơ với hệ số tương ứng rồi cộng các kết quả.

### 6.1. Ví dụ

Cho

\[
\mathbf u=(1,2),\qquad \mathbf v=(3,-1).
\]

Tính \(2\mathbf u-3\mathbf v\):

\[
\begin{aligned}
2\mathbf u&=(2,4),\\
3\mathbf v&=(9,-3),\\
2\mathbf u-3\mathbf v
&=(2,4)-(9,-3)\\
&=\boxed{(-7,7)}.
\end{aligned}
\]

### 6.2. Tổ hợp tuyến tính tạo ra những vectơ nào?

Tập tất cả tổ hợp tuyến tính của một họ vectơ được gọi là **không gian sinh** của họ vectơ đó. Ví dụ, trong \(\mathbb R^2\):

- Các tổ hợp tuyến tính của \((1,0)\) chỉ tạo ra những vectơ có dạng \((a,0)\), nằm trên trục hoành.
- Các tổ hợp tuyến tính của \((1,0)\) và \((0,1)\) tạo ra mọi vectơ \((a,b)\) trong \(\mathbb R^2\).

Ý tưởng này là nền tảng để nghiên cứu cơ sở, số chiều và hệ phương trình tuyến tính ở những bài học tiếp theo.

## 7. Biểu diễn bằng ma trận

Nếu đặt các vectơ trong một ma trận làm cột:

\[
A=\begin{bmatrix}\mathbf v_1&\mathbf v_2&\cdots&\mathbf v_k\end{bmatrix},
\]

và hệ số thành vectơ

\[
\mathbf c=
\begin{bmatrix}
c_1\\c_2\\\vdots\\c_k
\end{bmatrix},
\]

thì tổ hợp tuyến tính được viết gọn:

\[
\boxed{A\mathbf c=c_1\mathbf v_1+\cdots+c_k\mathbf v_k.}
\]

Phép nhân ma trận với vectơ chính là cách đóng gói nhiều phép nhân vô hướng và phép cộng vectơ. Khi kích thước dữ liệu lớn, cách biểu diễn này thuận tiện cho tính toán số và triển khai bằng thư viện đại số tuyến tính.

Ví dụ:

\[
A=
\begin{bmatrix}
1&3\\
2&-1
\end{bmatrix},\qquad
\mathbf c=
\begin{bmatrix}
2\\-3
\end{bmatrix}.
\]

Khi đó:

\[
A\mathbf c=
\begin{bmatrix}
1\cdot2+3\cdot(-3)\\
2\cdot2+(-1)\cdot(-3)
\end{bmatrix}
=
\begin{bmatrix}
-7\\7
\end{bmatrix}.
\]

Kết quả đúng với tổ hợp \(2(1,2)-3(3,-1)=(-7,7)\) ở phần trước.

## 8. Ứng dụng trong khoa học máy tính

### 8.1. Gộp các độ dời hoặc thay đổi trạng thái

Trong mô phỏng chuyển động, vị trí có thể được cập nhật bằng cách cộng vectơ độ dời. Nếu một tác nhân di chuyển theo vectơ \((2,1)\) rồi tiếp tục theo vectơ \((-1,3)\), tổng độ dời là

\[
(2,1)+(-1,3)=(1,4).
\]

Trong mô hình trạng thái, các thay đổi của nhiều thành phần có thể được cộng để tạo trạng thái mới, miễn là chúng cùng không gian và cùng cách diễn giải.

### 8.2. Kết hợp đặc trưng dữ liệu

Một đối tượng có thể được mô tả bằng vectơ đặc trưng:

\[
\mathbf x=(x_1,x_2,\ldots,x_n),
\]

chẳng hạn số lần truy cập, thời gian hoạt động, dung lượng sử dụng và số lỗi. Phép cộng vectơ có thể gộp các đóng góp cùng loại giữa các nguồn hoặc các khoảng thời gian.

Phép nhân vô hướng cho phép thay đổi tỷ trọng hoặc quy mô của một vectơ. Ví dụ, nhân vectơ tải với 0,5 mô tả mức tải bằng một nửa theo mô hình tuyến tính.

### 8.3. Kết hợp embedding

Trong xử lý ngôn ngữ và tìm kiếm, một từ hoặc mục dữ liệu có thể được ánh xạ thành vectơ embedding. Tổng có trọng số của nhiều embedding có thể dùng để tạo biểu diễn kết hợp:

\[
\mathbf e=0,7\mathbf e_1+0,3\mathbf e_2.
\]

Phép toán này tạo ra một vectơ cùng số chiều. Cách diễn giải ngữ nghĩa của kết quả phụ thuộc mô hình embedding và cách huấn luyện; không thể mặc định mọi phép cộng embedding đều tương ứng chính xác với một phép kết hợp ý nghĩa trong ngôn ngữ tự nhiên.

### 8.4. Nội suy tuyến tính

Cho hai vectơ \(\mathbf u,\mathbf v\). Với \(t\in[0,1]\), biểu thức

\[
\mathbf p(t)=(1-t)\mathbf u+t\mathbf v
\]

là một tổ hợp tuyến tính nằm trên đoạn thẳng nối hai vectơ trong không gian tọa độ. Khi \(t=0\), kết quả là \(\mathbf u\); khi \(t=1\), kết quả là \(\mathbf v\); các giá trị ở giữa tạo điểm nội suy.

Nội suy tuyến tính được dùng trong đồ họa, hoạt ảnh, chuyển đổi tham số và một số phép kết hợp biểu diễn.

## 9. Các lỗi thường gặp

1. **Cộng các vectơ khác số chiều.** Hai vectơ phải cùng thuộc một không gian tọa độ để cộng theo từng thành phần.
2. **Cộng sai vị trí thành phần.** Thành phần thứ \(i\) chỉ được cộng với thành phần thứ \(i\), không cộng chéo tọa độ.
3. **Nhầm vô hướng với vectơ.** Vô hướng là một số; nhân vô hướng với vectơ làm thay đổi từng thành phần theo cùng một hệ số.
4. **Quên dấu của hệ số âm.** Hệ số âm đảo hướng vectơ; khi tính tọa độ phải nhân cả thành phần âm lẫn dương.
5. **Dùng \(c\) thay vì \(|c|\) khi tính độ dài.** Độ dài sau phép nhân là \(|c|\|\mathbf u\|\), luôn không âm.
6. **Nhầm điểm với vectơ.** Điểm là vị trí, vectơ là độ dời hoặc đại lượng có hướng. Các phép toán cần được diễn giải đúng theo ngữ cảnh.
7. **Cho rằng cộng vectơ luôn có ý nghĩa vật lý.** Phép toán tọa độ có thể thực hiện, nhưng ý nghĩa ứng dụng đòi hỏi các thành phần tương thích về đơn vị và cách diễn giải.

## 10. Quy trình tính toán

Khi thực hiện phép cộng vectơ hoặc phép nhân với vô hướng, hãy làm theo các bước:

1. Kiểm tra các vectơ có cùng số chiều và cùng hệ tọa độ hay không.
2. Viết các thành phần theo cùng thứ tự.
3. Với phép cộng hoặc trừ, tính riêng từng tọa độ.
4. Với phép nhân vô hướng, nhân tất cả thành phần với cùng một số thực.
5. Nếu biểu thức có nhiều phép toán, thực hiện nhân vô hướng trước rồi cộng các vectơ theo tính kết hợp và phân phối.
6. Nếu cần diễn giải hình học, kiểm tra hướng và độ dài, đặc biệt khi hệ số vô hướng âm.
7. Kiểm tra đơn vị và ý nghĩa của từng thành phần trong ứng dụng thực tế.

## 11. Bài tập tự kiểm tra

**Bài 1.** Cho \(\mathbf u=(2,-1,3)\) và \(\mathbf v=(4,5,-2)\). Tính \(\mathbf u+\mathbf v\).

\[
\mathbf u+\mathbf v=(2+4,-1+5,3-2)=(6,4,1).
\]

**Bài 2.** Cho \(\mathbf a=(-2,3)\). Tính \(3\mathbf a\) và \(-\mathbf a\).

\[
3\mathbf a=(-6,9),\qquad -\mathbf a=(2,-3).
\]

**Bài 3.** Nếu \(\|\mathbf u\|=7\), hãy tính \(\|-4\mathbf u\|\).

\[
\|-4\mathbf u\|=|-4|\|\mathbf u\|=4\cdot7=28.
\]

**Bài 4.** Cho \(\mathbf u=(1,2)\), \(\mathbf v=(3,-1)\). Tính \(2\mathbf u-3\mathbf v\).

\[
2\mathbf u-3\mathbf v=(2,4)-(9,-3)=(-7,7).
\]

**Bài 5.** Tìm \(t\) để \((1-t)(2,0)+t(6,4)=(4,2)\).

So sánh từng tọa độ:

\[
2(1-t)+6t=4,\qquad 4t=2.
\]

Cả hai phương trình đều cho \(t=1/2\). Điểm \((4,2)\) là trung điểm của hai vectơ đã cho.

**Bài 6.** Vì sao không thể cộng trực tiếp \((1,2)\) với \((3,4,5)\)?

Vectơ thứ nhất thuộc \(\mathbb R^2\), vectơ thứ hai thuộc \(\mathbb R^3\). Chúng có số chiều khác nhau, nên phép cộng theo tọa độ chưa được định nghĩa. Cần xác định một phép chuyển đổi hoặc nhúng vào cùng không gian trước khi cộng.

Các bài tập kiểm tra phép cộng theo tọa độ, nhân với vô hướng, độ dài, tổ hợp tuyến tính, nội suy và điều kiện cùng số chiều.
