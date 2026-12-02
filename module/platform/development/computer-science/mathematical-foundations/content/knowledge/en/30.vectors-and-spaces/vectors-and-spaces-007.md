# Cơ sở, tọa độ theo cơ sở và số chiều

Một vectơ trong mặt phẳng có thể được viết bằng hai tọa độ, nhưng hai con số đó phụ thuộc vào những vectơ được chọn làm hướng tham chiếu. Cùng một vectơ có thể có tọa độ \((5,1)\) theo các trục thông thường và tọa độ \((3,2)\) theo một cơ sở khác.

**Cơ sở** là một hệ vectơ vừa tạo được mọi vectơ trong không gian, vừa không tạo ra sự dư thừa làm hệ số biểu diễn nhập nhằng. **Tọa độ theo cơ sở** là những hệ số duy nhất ấy. **Số chiều** là số vectơ của một cơ sở hữu hạn, không phụ thuộc cơ sở cụ thể được chọn.

Bài học xây dựng các khái niệm này từ tổ hợp tuyến tính, giải thích các chứng minh cốt lõi và nối chúng với cách biểu diễn bằng ma trận trong khoa học máy tính.

## 1. Tổ hợp tuyến tính, tập sinh và độc lập tuyến tính

Cho không gian vectơ V trên trường \(\mathbb F\), thường là \(\mathbb R\). Với \(v_1,\ldots,v_k\in V\), một tổ hợp tuyến tính là:

\[
a_1v_1+\cdots+a_kv_k,
\qquad a_i\in\mathbb F.
\]

Tập tất cả các tổ hợp đó được gọi là không gian sinh:

\[
\operatorname{span}(v_1,\ldots,v_k)
=\left\{\sum_{i=1}^{k}a_iv_i:a_i\in\mathbb F\right\}.
\]

Hệ vectơ sinh V nếu không gian sinh của nó bằng V. Điều này bảo đảm mọi vectơ cần biểu diễn đều có ít nhất một cách viết bằng hệ đó.

Hệ \(v_1,\ldots,v_k\) độc lập tuyến tính nếu:

\[
a_1v_1+\cdots+a_kv_k=0_V
\]

chỉ xảy ra khi mọi \(a_i=0\). Nếu có một bộ hệ số không đồng thời bằng 0 tạo vectơ không, hệ phụ thuộc tuyến tính.

Tính sinh và tính độc lập giải quyết hai vấn đề khác nhau: có biểu diễn được mọi vectơ hay không, và biểu diễn có bị dư thừa hay không.

## 2. Định nghĩa cơ sở

Một hệ vectơ \(B=(b_1,\ldots,b_d)\) là một **cơ sở** của V nếu:

\[
\boxed{\operatorname{span}(b_1,\ldots,b_d)=V}
\]

và:

\[
\boxed{b_1,\ldots,b_d\text{ độc lập tuyến tính}.}
\]

Khi dùng để viết một bộ tọa độ, ta coi B là một cơ sở **có thứ tự**. Thứ tự \(b_1,\ldots,b_d\) xác định hệ số nào được đặt ở vị trí nào.

Trong nhiều phát biểu lý thuyết, cơ sở được xem là một tập không có thứ tự. Hai cách nhìn tương thích: để chuyển từ tập cơ sở sang cột tọa độ, cần chọn thêm một thứ tự.

### 2.1. Vì sao chỉ sinh là chưa đủ?

Trong \(\mathbb R^2\), hai vectơ:

\[
u=(1,1),\qquad w=(2,2)
\]

sinh đường thẳng \(L=\{(t,t):t\in\mathbb R\}\). Nhưng chúng phụ thuộc vì \(2u-w=0\).

Vectơ \((3,3)\) có nhiều biểu diễn:

\[
(3,3)=3u+0w=u+w.
\]

Hệ sinh có dư thừa nên không xác định duy nhất các hệ số. Cơ sở của L chỉ cần một vectơ khác 0 như u.

### 2.2. Vì sao chỉ độc lập là chưa đủ?

Trong \(\mathbb R^3\), hai vectơ \((1,0,0)\), \((0,1,0)\) độc lập nhưng không sinh được \((0,0,1)\). Chúng là cơ sở của mặt phẳng \(z=0\), không phải cơ sở của toàn \(\mathbb R^3\).

Luôn phải nêu không gian mà hệ được cho là cơ sở. Một hệ có thể là cơ sở cho không gian con nhưng chưa đủ cho không gian lớn hơn.

## 3. Định lý biểu diễn duy nhất

Nếu \(B=(b_1,\ldots,b_d)\) là cơ sở của V, thì với mọi \(v\in V\), tồn tại duy nhất một bộ vô hướng \((c_1,\ldots,c_d)\) sao cho:

\[
\boxed{v=c_1b_1+\cdots+c_db_d.}
\]

### 3.1. Tồn tại nhờ tính sinh

Vì B sinh V, mọi v thuộc V đều là một tổ hợp tuyến tính của các \(b_i\). Điều này cho ít nhất một bộ hệ số.

### 3.2. Duy nhất nhờ độc lập tuyến tính

Giả sử có hai biểu diễn:

\[
v=\sum_i c_ib_i=\sum_i d_ib_i.
\]

Lấy hiệu hai vế:

\[
\sum_i(c_i-d_i)b_i=0_V.
\]

Độc lập tuyến tính buộc \(c_i-d_i=0\) với mọi i. Do đó \(c_i=d_i\), hai bộ hệ số giống nhau.

### 3.3. Chiều ngược lại

Nếu mọi vectơ trong V có đúng một biểu diễn bằng hệ B, thì B sinh V do sự tồn tại của biểu diễn. Riêng vectơ không có biểu diễn với mọi hệ số bằng 0. Tính duy nhất buộc không có biểu diễn khác của vectơ không với hệ số không đồng thời bằng 0, nên B độc lập.

Vì vậy, có thể nhận diện cơ sở qua tính chất tương đương:

\[
\boxed{\text{cơ sở}\iff\text{mọi vectơ có biểu diễn duy nhất theo hệ}.}
\]

## 4. Tọa độ theo một cơ sở có thứ tự

Nếu:

\[
v=c_1b_1+\cdots+c_db_d,
\]

cột tọa độ của v theo B là:

\[
\boxed{
[v]_B=\begin{pmatrix}c_1\\\vdots\\c_d\end{pmatrix}\in\mathbb F^d.
}
\]

Phân biệt ba đối tượng:

| Đối tượng | Vai trò |
|---|---|
| v | Vectơ trong không gian V |
| B | Hệ tham chiếu có thứ tự dùng để biểu diễn |
| \([v]_B\) | Cột các hệ số biểu diễn v theo B |

Nếu V là không gian đa thức hoặc hàm, v không phải một cột số theo định nghĩa ban đầu. Cột tọa độ là cách biểu diễn nó sau khi chọn B.

Ngay cả khi \(V=\mathbb R^d\), cùng một cột số có thể được dùng cho tọa độ theo những cơ sở khác nhau và khi đó đại diện những vectơ khác nhau. Vì vậy nhãn cơ sở là một phần của ý nghĩa của tọa độ.

### 4.1. Đổi thứ tự cơ sở làm đổi vị trí hệ số

Nếu:

\[
B=(b_1,b_2),\qquad C=(b_2,b_1),
\]

và \(v=3b_1+2b_2\), thì:

\[
[v]_B=\begin{pmatrix}3\\2\end{pmatrix},
\qquad
[v]_C=\begin{pmatrix}2\\3\end{pmatrix}.
\]

Vectơ v không thay đổi. Chỉ thứ tự quy ước của biểu diễn thay đổi.

## 5. Ví dụ cơ sở không chuẩn trong mặt phẳng

Cơ sở chuẩn của \(\mathbb R^2\) là:

\[
E=(e_1,e_2),\qquad e_1=(1,0),\ e_2=(0,1).
\]

Với E, cột tọa độ của \((x,y)\) là \((x,y)^{\mathsf T}\). Đây là lý do ta thường không nhận ra mình đã dùng một cơ sở khi ghi tọa độ thông thường.

Bây giờ chọn:

\[
b_1=(1,1),\qquad b_2=(1,-1),
\qquad B=(b_1,b_2).
\]

Nếu \(c_1b_1+c_2b_2=0\), xét hai tọa độ:

\[
c_1+c_2=0,\qquad c_1-c_2=0.
\]

Suy ra \(c_1=c_2=0\), nên hai vectơ độc lập. Với mọi \((x,y)\), hệ:

\[
c_1+c_2=x,\qquad c_1-c_2=y
\]

có nghiệm:

\[
c_1=\frac{x+y}{2},\qquad c_2=\frac{x-y}{2}.
\]

Vì vậy B cũng sinh toàn mặt phẳng, nên là cơ sở.

Với \(v=(5,1)\):

\[
v=3(1,1)+2(1,-1),
\]

nên:

\[
\boxed{[v]_B=\begin{pmatrix}3\\2\end{pmatrix},
\qquad[v]_E=\begin{pmatrix}5\\1\end{pmatrix}.}
\]

Một vectơ có hai cột tọa độ khác nhau không phải mâu thuẫn. Chúng sử dụng hai hệ tham chiếu khác nhau.

## 6. Tọa độ bảo toàn phép toán tuyến tính

Nếu u, v thuộc V và \(\alpha,\beta\in\mathbb F\), thì:

\[
\boxed{[\alpha u+\beta v]_B
=\alpha[u]_B+\beta[v]_B.}
\]

Để chứng minh, viết u và v theo B, phân phối các hệ số rồi dùng tính duy nhất của biểu diễn. Hệ số trước từng \(b_i\) chính là tổng tuyến tính tương ứng của các tọa độ.

Do đó việc chuyển sang tọa độ tạo một tương ứng một-một giữa V và \(\mathbb F^d\), bảo toàn cộng và nhân vô hướng. Nó cho phép thực hiện những phép toán trừu tượng bằng các phép toán cột số.

Tuy nhiên, cấu trúc tuyến tính không tự bảo toàn độ dài hoặc góc nếu cơ sở không trực chuẩn.

Trong ví dụ B ở phần trước:

\[
\|v\|^2=5^2+1^2=26,
\]

nhưng tổng bình phương hai tọa độ B là \(3^2+2^2=13\). Mỗi vectơ cơ sở B có độ dài \(\sqrt2\), không phải 1. Không được coi mọi cột tọa độ theo mọi cơ sở đều dùng cùng công thức hình học mà không tính đến cơ sở.

Tọa độ giải quyết biểu diễn tuyến tính; chuẩn, tích trong và các công thức đo lường cần được xử lý theo cấu trúc phù hợp.

## 7. Ma trận cơ sở và cách tìm tọa độ

Trong \(\mathbb F^d\), đặt ma trận có các vectơ cơ sở làm **cột**:

\[
P_B=\begin{pmatrix}|&&|\\b_1&\cdots&b_d\\|&&|\end{pmatrix}.
\]

Từ định nghĩa nhân ma trận với cột hệ số:

\[
\boxed{v=P_B[v]_B.}
\]

Vì các cột là cơ sở, \(P_B\) khả nghịch, nên:

\[
\boxed{[v]_B=P_B^{-1}v.}
\]

Thực hành có thể giải hệ tuyến tính \(P_Bc=v\) để tìm c; không bắt buộc tạo tường minh ma trận nghịch đảo cho mỗi vectơ.

Với cơ sở B của mặt phẳng:

\[
P_B=\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad
P_B^{-1}=\frac12\begin{pmatrix}1&1\\1&-1\end{pmatrix}.
\]

Do đó:

\[
[v]_B=P_B^{-1}\begin{pmatrix}5\\1\end{pmatrix}
=\begin{pmatrix}3\\2\end{pmatrix}.
\]

### 7.1. Chuyển giữa hai cơ sở

Nếu B và C đều là cơ sở của \(\mathbb F^d\):

\[
P_B[v]_B=v=P_C[v]_C.
\]

Suy ra:

\[
\boxed{[v]_C=P_C^{-1}P_B[v]_B.}
\]

Ma trận chuyển từ tọa độ B sang tọa độ C có các cột là tọa độ theo C của từng vectơ cơ sở B. Hướng chuyển phải được đọc từ phương trình, không chỉ từ tên của ma trận.

Trong lập trình, việc dùng vectơ hàng thay cho cột sẽ đổi vị trí nhân và thường cần chuyển vị. Cần chọn một quy ước nhất quán rồi kiểm tra bằng một vectơ mẫu có thể tính trực tiếp.

## 8. Số chiều và định lý bất biến của cơ sở

Nếu V có một cơ sở hữu hạn gồm d vectơ, V được gọi là hữu hạn chiều và:

\[
\boxed{\dim_{\mathbb F}V=d.}
\]

Để định nghĩa này không phụ thuộc lựa chọn B, cần một định lý: **mọi cơ sở hữu hạn của cùng không gian trên cùng trường đều có cùng số phần tử**.

Định lý dựa trên quan hệ giữa một hệ độc lập và một hệ sinh:

> Nếu \(u_1,\ldots,u_k\) độc lập và \(v_1,\ldots,v_m\) sinh V, thì \(k\le m\).

### 8.1. Ý tưởng chứng minh bằng thay thế

Vì các v sinh V, u_1 là tổ hợp của chúng. Do u_1 khác 0, có ít nhất một hệ số khác 0. Giải theo vectơ v tương ứng cho phép thay vectơ v đó bằng u_1 mà hệ mới vẫn sinh V.

Tiếp theo, viết u_2 theo hệ sinh đã chứa u_1. Vì \(u_1,u_2\) độc lập, biểu diễn u_2 không thể chỉ dùng u_1. Phải có một hệ số khác 0 trước một v chưa bị thay; ta tiếp tục thay v ấy bằng u_2.

Ở bước i, độc lập của \(u_1,\ldots,u_i\) bảo đảm còn một v chưa bị thay có hệ số khác 0. Mỗi bước cần một vị trí trong hệ sinh ban đầu. Do chỉ có m vị trí, không thể thực hiện quá m bước. Vì vậy \(k\le m\).

### 8.2. Suy ra các cơ sở có cùng kích thước

Nếu B có d vectơ và C có e vectơ đều là cơ sở:

- B độc lập, C sinh, nên \(d\le e\).
- C độc lập, B sinh, nên \(e\le d\).

Suy ra \(d=e\). Số chiều vì vậy là một đặc trưng của không gian và trường, không phải số lượng tùy ý của những vectơ được chọn để lưu.

Số chiều không bằng số phần tử của không gian: \(\mathbb R^2\) có vô hạn vectơ nhưng chỉ cần hai vectơ cơ sở.

## 9. Những hệ quả trong không gian d chiều

Nếu \(\dim V=d\), ta có:

| Hệ vectơ | Kết luận |
|---|---|
| Độc lập tuyến tính | Có nhiều nhất d vectơ |
| Sinh toàn V | Có ít nhất d vectơ |
| Đúng d vectơ độc lập | Là cơ sở |
| Đúng d vectơ sinh V | Là cơ sở |
| Hơn d vectơ | Phụ thuộc tuyến tính |
| Ít hơn d vectơ | Không sinh được toàn V |

Hai hàng “đúng d” cho cách kiểm tra gọn: nếu đã biết số chiều, chỉ cần chứng minh một trong hai tính chất độc lập hoặc sinh.

Một hệ sinh hữu hạn có thể được rút gọn thành cơ sở bằng cách bỏ vectơ dư thừa. Nếu có một quan hệ tuyến tính không tầm thường, chọn hệ số khác 0 rồi biểu diễn vectơ tương ứng theo các vectơ còn lại; bỏ nó không làm thay đổi không gian sinh.

Một hệ độc lập trong V hữu hạn chiều có thể được mở rộng thành cơ sở. Nếu chưa sinh toàn V, chọn một vectơ ngoài không gian sinh hiện tại; thêm nó vẫn giữ độc lập. Quá trình dừng không muộn hơn khi có d vectơ.

Không cần giữ mọi vectơ đầu vào để có cùng khả năng biểu diễn. Cơ sở chính là một hệ sinh đã loại bỏ đủ phần dư thừa mà vẫn bao quát toàn không gian.

## 10. Không gian con có số chiều nhỏ hơn số tọa độ bên ngoài

Xét:

\[
W=\{(x,y,z)\in\mathbb R^3:z=x+y\}.
\]

Mọi phần tử có thể viết:

\[
(x,y,x+y)=x(1,0,1)+y(0,1,1).
\]

Đặt:

\[
b_1=(1,0,1),\qquad b_2=(0,1,1).
\]

Hai vectơ này độc lập: hai tọa độ đầu của \(ab_1+bb_2=0\) buộc cả hai hệ số bằng 0. Chúng cũng sinh W qua công thức trên. Do đó:

\[
\boxed{\dim W=2.}
\]

Mỗi vectơ của W được lưu bằng ba tọa độ chuẩn của \(\mathbb R^3\), nhưng chỉ có hai hệ số tự do vì z bị ràng buộc bởi x và y.

Với \(v=(2,3,5)\):

\[
[v]_B=\begin{pmatrix}2\\3\end{pmatrix}.
\]

Vectơ \((2,3,6)\) không thuộc W nên không có tọa độ theo B như một biểu diễn chính xác trong W. Giải hệ không tương thích phản ánh việc vectơ không nằm trong không gian, không phải sự không duy nhất của tọa độ cơ sở.

Đây là khác biệt giữa số trường dùng để lưu một đối tượng và số chiều thực sự của tập các đối tượng thỏa ràng buộc tuyến tính.

## 11. Tìm cơ sở từ một hệ sinh bằng khử tuyến tính

Cho các vectơ trong \(\mathbb F^n\), đặt chúng làm cột của ma trận A. Khi đó:

- Các tổ hợp tuyến tính của cột là các vectơ dạng Ac.
- Quan hệ phụ thuộc tương ứng nghiệm không tầm thường của \(Ac=0\).
- Các cột độc lập được chọn làm một cơ sở cho không gian cột.

Ví dụ:

\[
v_1=(1,0,1),\quad v_2=(0,1,1),
\quad v_3=(1,1,2).
\]

Ta thấy ngay \(v_3=v_1+v_2\). Đặt:

\[
A=\begin{pmatrix}
1&0&1\\
0&1&1\\
1&1&2
\end{pmatrix}.
\]

Lấy hàng 3 trừ hàng 1 và hàng 2 cho:

\[
\begin{pmatrix}
1&0&1\\
0&1&1\\
0&0&0
\end{pmatrix}.
\]

Các cột 1 và 2 là các cột trụ, nên chọn **cột 1 và 2 của ma trận ban đầu** làm cơ sở cho không gian cột ban đầu. Cột 3 không tăng số chiều.

Cần giữ sự phân biệt này: biến đổi hàng bảo toàn quan hệ tuyến tính giữa các cột, nên giúp tìm chỉ số cột độc lập. Nó không nói các cột sau biến đổi hàng chính là những vectơ cơ sở nằm trong không gian cột cũ.

Khi tính bằng số dấu phẩy động, một vectơ gần tổ hợp của các vectơ khác có thể tạo hệ gần phụ thuộc. Khả năng xác định hạng và tọa độ ổn định cần xét độ chính xác số, không chỉ kiểm tra một số tính được có khác 0 tuyệt đối hay không.

## 12. Cơ sở cho đa thức và những đối tượng không phải cột số

Cho \(P_2(\mathbb R)\) là không gian đa thức thực bậc không vượt 2, có cả đa thức không. Hệ:

\[
B=(1,t,t^2)
\]

là cơ sở vì mọi đa thức có dạng:

\[
p(t)=a+bt+ct^2,
\]

và đa thức bằng 0 tại mọi t khi mọi hệ số bằng 0. Vì vậy:

\[
\dim P_2(\mathbb R)=3.
\]

Với \(p(t)=2-3t+4t^2\):

\[
[p]_B=\begin{pmatrix}2\\-3\\4\end{pmatrix}.
\]

Chọn một cơ sở khác:

\[
C=(1,t-1,(t-1)^2).
\]

Ta có:

\[
p(t)=3+5(t-1)+4(t-1)^2,
\]

nên:

\[
[p]_C=\begin{pmatrix}3\\5\\4\end{pmatrix}.
\]

Có thể kiểm tra bằng khai triển vế phải thành \(2-3t+4t^2\). Cùng đa thức, hai bộ hệ số khác nhau vì hai cơ sở khác nhau.

Tương tự, không gian ma trận \(r\times c\) có cơ sở gồm các ma trận \(E_{ij}\), mỗi ma trận chỉ có một ô 1 ở vị trí \((i,j)\), các ô khác bằng 0. Nó có số chiều rc. Nếu dùng tọa độ là các phần tử ma trận, thứ tự duyệt hàng hoặc cột phải được nêu rõ.

## 13. Các trường hợp biên và lựa chọn trường

### 13.1. Không gian chỉ có vectơ không

Không gian \(\{0_V\}\) có cơ sở rỗng và số chiều 0. Theo quy ước, tổ hợp tuyến tính rỗng là vectơ không, nên hệ rỗng sinh được không gian này và độc lập tuyến tính.

Hệ gồm một vectơ 0 không phải cơ sở, vì \(1\cdot0_V=0_V\) là một quan hệ có hệ số khác 0.

### 13.2. Một không gian không có cơ sở hữu hạn

Không gian mọi đa thức thực \(\mathbb R[t]\) có cơ sở:

\[
1,t,t^2,t^3,\ldots.
\]

Mỗi đa thức dùng hữu hạn số hạng, nhưng không có một bậc tối đa chung cho toàn không gian. Không một hệ hữu hạn các đa thức nào sinh được mọi bậc, nên đây là không gian vô hạn chiều.

“Tổ hợp tuyến tính” trong định nghĩa cơ sở dùng hữu hạn số hạng, kể cả khi cơ sở có vô hạn phần tử. Các chuỗi vô hạn cần thêm khái niệm hội tụ, không tự thuộc định nghĩa đại số này.

### 13.3. Số chiều phụ thuộc trường vô hướng

Tập số phức \(\mathbb C\) có:

- Cơ sở \((1)\) khi xem là không gian trên \(\mathbb C\), nên số chiều bằng 1.
- Cơ sở \((1,i)\) khi xem là không gian trên \(\mathbb R\), nên số chiều bằng 2.

Mọi \(z=a+bi\) có hai hệ số thực a, b, nhưng chỉ cần một hệ số phức z khi dùng cơ sở \((1)\) trên \(\mathbb C\). Vì vậy phát biểu số chiều phải gắn với trường đang dùng.

## 14. Ý nghĩa đối với biểu diễn dữ liệu và thuật toán

Một cơ sở cho phép thay một vectơ trừu tượng bằng một bộ hệ số duy nhất. Điều đó hỗ trợ:

- Lưu các đối tượng trong một không gian con bằng các tham số độc lập.
- Tính tổng và tổ hợp tuyến tính trên các cột tọa độ.
- Đổi cơ sở để các phép biến đổi có dạng thuận tiện hơn.
- Nhận ra phần dư thừa khi nhiều đặc trưng có quan hệ tuyến tính chính xác.

Tuy nhiên, số chiều thấp của một không gian tuyến tính không tự chứng minh mọi tập dữ liệu gần đó đều có một biểu diễn chính xác ít chiều. Nếu chỉ có quan hệ xấp xỉ hoặc dữ liệu nằm trên một tập phi tuyến, cần nói rõ sai số hay mô hình bổ sung.

Một cơ sở cũng không đồng nghĩa hệ vectơ trực giao hoặc chuẩn hóa. Những tính chất đó có thể làm việc tính tọa độ và đo lường thuận tiện hơn, nhưng không nằm trong định nghĩa cơ sở.

Trong triển khai, cần giữ rõ thông tin cơ sở bên cạnh tọa độ. Hai mảng cùng độ dài không thể được cộng như tọa độ của cùng loại đối tượng nếu chúng đang dùng hai cơ sở khác nhau mà chưa chuyển về cùng hệ.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi một hệ sinh bất kỳ là cơ sở | Có thể còn vectơ dư thừa | Kiểm tra độc lập tuyến tính |
| Coi một hệ độc lập bất kỳ là cơ sở của toàn không gian | Có thể chưa sinh đủ | Nêu không gian mục tiêu và kiểm tra tính sinh |
| Quên thứ tự cơ sở | Hệ số tọa độ bị đổi vị trí | Dùng một cơ sở có thứ tự khi viết cột |
| Đồng nhất v với \([v]_B\) trong mọi ngữ cảnh | Một bên là đối tượng, một bên là biểu diễn | Ghi nhãn cơ sở khi có nhiều cách biểu diễn |
| Đặt vectơ cơ sở làm hàng nhưng dùng công thức cột | Sai hướng nhân ma trận | Chọn quy ước và kiểm tra phương trình tái tạo |
| Coi số tọa độ lưu ngoài bằng số chiều không gian con | Có thể có ràng buộc tuyến tính | Tìm số tham số độc lập thực sự |
| Lấy cột sau khử hàng làm cơ sở cho cột ban đầu | Phép biến đổi hàng thay giá trị cột | Chọn cột gốc theo chỉ số cột trụ |
| Coi cơ sở phải trực giao | Độc lập và sinh đã đủ | Tách cơ sở khỏi các cấu trúc hình học thêm |
| Coi hệ gồm vectơ 0 là cơ sở của không gian 0 | Hệ đó phụ thuộc tuyến tính | Dùng cơ sở rỗng |
| Nêu số chiều mà không nêu trường | Hệ số được phép có thể thay đổi | Ghi trường vô hướng của không gian |

## 16. Bài tập tự kiểm tra

### Bài 1: Tìm tọa độ trong cơ sở mặt phẳng

Với \(B=((1,1),(1,-1))\), tìm tọa độ của \(v=(2,4)\).

**Lời giải:**

\[
c_1=\frac{2+4}{2}=3,
\qquad c_2=\frac{2-4}{2}=-1.
\]

Do đó \([v]_B=(3,-1)^{\mathsf T}\), và kiểm tra \(3(1,1)-(1,-1)=(2,4)\).

### Bài 2: Một hệ dư thừa

Các vectơ \((1,0),(0,1),(1,1)\) có là cơ sở của \(\mathbb R^2\) không?

**Lời giải:** Không. Chúng sinh toàn mặt phẳng nhưng vectơ thứ ba là tổng hai vectơ đầu, nên phụ thuộc. Hai vectơ đầu đã là cơ sở.

### Bài 3: Số chiều của một mặt phẳng

Tập \(W=\{(x,y,z):z=x+y\}\) có bao nhiêu chiều và tọa độ theo cơ sở \(((1,0,1),(0,1,1))\) của \((4,-1,3)\) là gì?

**Lời giải:** Số chiều bằng 2. Tọa độ là \((4,-1)^{\mathsf T}\) vì \(4(1,0,1)-(0,1,1)=(4,-1,3)\).

### Bài 4: Dùng số chiều đã biết

Trong một không gian có số chiều 5, một hệ gồm 5 vectơ độc lập có là cơ sở không? Một hệ gồm 4 vectơ có thể sinh toàn không gian không?

**Lời giải:** Hệ 5 vectơ độc lập là cơ sở. Không hệ 4 vectơ nào có thể sinh toàn một không gian 5 chiều.

### Bài 5: Tọa độ đa thức

Trong cơ sở \((1,t,t^2)\), đa thức \(p(t)=7+2t-t^2\) có tọa độ gì? Có thể đổi thứ tự cơ sở mà giữ nguyên thứ tự các hệ số không?

**Lời giải:** Tọa độ là \((7,2,-1)^{\mathsf T}\). Nếu đổi cơ sở thành \((t^2,t,1)\), tọa độ phải đổi thành \((-1,2,7)^{\mathsf T}\).

### Bài 6: Trường vô hướng

Vì sao \(\mathbb C\) có thể có số chiều 1 trong một phát biểu và số chiều 2 trong phát biểu khác mà không mâu thuẫn?

**Lời giải:** Hai phát biểu dùng hai trường vô hướng khác nhau. Trên \(\mathbb C\), cơ sở \((1)\) đủ; trên \(\mathbb R\), cần cơ sở \((1,i)\).

## 17. Các điểm cần ghi nhớ

Cơ sở vừa độc lập tuyến tính vừa sinh toàn không gian. Hai tính chất tương đương việc mỗi vectơ có đúng một bộ hệ số biểu diễn theo cơ sở. Khi viết tọa độ thành một cột, thứ tự cơ sở phải được xác định.

Mọi cơ sở hữu hạn của cùng không gian trên cùng trường có số phần tử bằng nhau; đó là số chiều. Số chiều không phải số vectơ của không gian hoặc số trường dùng trong một biểu diễn bên ngoài.

Tọa độ biến phép toán tuyến tính thành phép toán trên các bộ số, còn ma trận cơ sở nối các cách biểu diễn. Giữ rõ đối tượng, cơ sở, trường vô hướng và hướng chuyển tọa độ giúp các phép tính có ý nghĩa và tạo nền tảng cho những thuật toán đại số tuyến tính tiếp theo.