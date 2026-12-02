# Hạt nhân, ảnh và định lý liên hệ hạng với số chiều hạt nhân

Một phép biến đổi tuyến tính có thể gộp nhiều đầu vào thành cùng một đầu ra. Nó cũng có thể chỉ tạo được một phần những giá trị trong đối miền. Để mô tả chính xác hai hiện tượng đó, ta dùng **hạt nhân** và **ảnh**.

Hạt nhân chứa những hướng đầu vào bị gửi về vectơ không. Ảnh chứa những đầu ra thực sự đạt được. Khi miền xác định hữu hạn chiều, định lý hạng–số chiều hạt nhân cho một đẳng thức: số chiều miền bằng số chiều ảnh cộng số chiều hạt nhân. Đẳng thức này là cơ sở để phân tích tính đơn ánh, toàn ánh và số tham số tự do trong hệ phương trình tuyến tính.

## 1. Thiết lập và định nghĩa

Cho ánh xạ tuyến tính:

\[
T:V\longrightarrow W
\]

giữa hai không gian vectơ trên cùng trường \(\mathbb F\). Tuyến tính nghĩa là:

\[
T(au+bv)=aT(u)+bT(v)
\]

với mọi \(u,v\in V\), \(a,b\in\mathbb F\). Đặc biệt, \(T(0_V)=0_W\).

**Hạt nhân**, còn gọi là nhân, được định nghĩa:

\[
\boxed{\ker T=\{v\in V:T(v)=0_W\}.}
\]

**Ảnh** được định nghĩa:

\[
\boxed{\operatorname{im}T=\{T(v):v\in V\}.}
\]

Khi miền V hữu hạn chiều, đặt:

\[
\boxed{\operatorname{rank}T=\dim(\operatorname{im}T),}
\]

\[
\boxed{\operatorname{nullity}T=\dim(\ker T).}
\]

Trong bài, \(\operatorname{nullity}T\) là số chiều hạt nhân, cũng thường được gọi là số khuyết.

### 1.1. Hai tập nằm ở hai phía khác nhau

| Đại lượng | Là tập hoặc số chiều ở đâu? |
|---|---|
| \(\ker T\) | Tập con của miền V |
| \(\operatorname{im}T\) | Tập con của đối miền W |
| Số chiều hạt nhân | Đếm hướng độc lập trong miền bị gửi về 0 |
| Hạng | Đếm hướng độc lập đạt được trong đầu ra |

Không được đồng nhất ảnh với đối miền đã khai báo. Một ánh xạ có thể được viết \(T:\mathbb R^3\to\mathbb R^3\) nhưng ảnh chỉ là một mặt phẳng.

Số chiều hạt nhân cũng không phải số lượng vectơ trong hạt nhân. Một đường qua gốc trong không gian thực chứa vô hạn vectơ nhưng chỉ có số chiều 1.

## 2. Hạt nhân và ảnh đều là không gian con

### 2.1. Hạt nhân

Hạt nhân chứa \(0_V\). Nếu \(u,v\in\ker T\), thì:

\[
T(au+bv)=aT(u)+bT(v)=0_W.
\]

Vậy mọi tổ hợp tuyến tính của u, v vẫn thuộc hạt nhân. Do đó \(\ker T\) là không gian con của V.

### 2.2. Ảnh

Ảnh chứa \(0_W=T(0_V)\). Nếu \(w_1,w_2\in\operatorname{im}T\), chọn \(u,v\in V\) sao cho \(T(u)=w_1\), \(T(v)=w_2\). Khi đó:

\[
aw_1+bw_2=T(au+bv)\in\operatorname{im}T.
\]

Vậy ảnh là không gian con của W.

Các kết luận dùng tính tuyến tính. Với một hàm phi tuyến, tập các đầu vào cho giá trị 0 hoặc tập các giá trị đạt được không bắt buộc là không gian con.

## 3. Ý nghĩa của hạt nhân qua hai đầu vào cùng ảnh

Do T bảo toàn hiệu:

\[
\begin{aligned}
T(u)=T(v)
&\iff T(u-v)=0_W\\
&\iff u-v\in\ker T.
\end{aligned}
\]

Vì thế hạt nhân mô tả chính xác những khác biệt đầu vào mà T không phân biệt được.

Nếu \(h\in\ker T\), thì:

\[
T(v+h)=T(v)
\]

với mọi v. Ngược lại, nếu một vectơ h luôn có thể thêm vào đầu vào mà không đổi ảnh, lấy v bằng 0 cho thấy h thuộc hạt nhân.

### 3.1. Tiêu chuẩn đơn ánh

T đơn ánh khi không có hai đầu vào khác nhau cùng ảnh. Từ đẳng thức trên:

\[
\boxed{T\text{ đơn ánh}\iff\ker T=\{0_V\}.}
\]

Hạt nhân không bao giờ rỗng vì nó luôn chứa 0. Do đó không nên nói “đơn ánh khi hạt nhân rỗng”; điều đúng là hạt nhân chỉ gồm vectơ không, có số chiều 0.

### 3.2. Tiêu chuẩn toàn ánh

Theo định nghĩa:

\[
\boxed{T\text{ toàn ánh lên W}\iff\operatorname{im}T=W.}
\]

Một phép biến đổi có thể toàn ánh nhưng không đơn ánh, hoặc đơn ánh nhưng không toàn ánh. Hai tính chất kiểm tra hai phía khác nhau.

## 4. Phát biểu định lý hạng–số chiều hạt nhân

Giả sử V hữu hạn chiều n. Khi đó:

\[
\boxed{\dim V=\dim(\ker T)+\dim(\operatorname{im}T).}
\]

Viết bằng hạng và số khuyết:

\[
\boxed{n=\operatorname{nullity}T+\operatorname{rank}T.}
\]

Số chiều được tách ở vế phải là số chiều của **miền xác định**, không phải số chiều đối miền. Nếu T được biểu diễn bằng ma trận \(m\times n\), con số bên trái là n, tức số cột.

Không bắt buộc W hữu hạn chiều để phát biểu này đúng: ảnh của một không gian n chiều được sinh bởi ảnh của n vectơ cơ sở, nên bản thân ảnh hữu hạn chiều. Trong những hệ quả dùng \(\dim W=m\), ta sẽ nêu thêm điều kiện đó.

Định lý không nói V là hợp rời của hạt nhân và ảnh. Hai tập còn nằm trong hai không gian có thể khác nhau. Nội dung là một đẳng thức số chiều có thể chứng minh qua việc mở rộng cơ sở.

## 5. Chứng minh bằng mở rộng cơ sở

Gọi:

\[
k_1,\ldots,k_s
\]

là một cơ sở của \(\ker T\). Vì V hữu hạn chiều, có thể mở rộng hệ này thành một cơ sở của V:

\[
B=(k_1,\ldots,k_s,u_1,\ldots,u_r).
\]

Ta sẽ chứng minh \(T(u_1),\ldots,T(u_r)\) là cơ sở của ảnh.

### 5.1. Các ảnh này sinh toàn bộ ảnh

Mọi \(v\in V\) có biểu diễn:

\[
v=\sum_{i=1}^{s}a_ik_i+\sum_{j=1}^{r}b_ju_j.
\]

Áp dụng T:

\[
T(v)=\sum_i a_iT(k_i)+\sum_j b_jT(u_j)
=\sum_j b_jT(u_j).
\]

Vì \(T(k_i)=0\), mọi đầu ra đều được sinh bởi các \(T(u_j)\).

### 5.2. Các ảnh này độc lập tuyến tính

Giả sử:

\[
\sum_{j=1}^{r}c_jT(u_j)=0_W.
\]

Tuyến tính cho:

\[
T\left(\sum_jc_ju_j\right)=0_W.
\]

Vectơ \(\sum_jc_ju_j\) thuộc hạt nhân, nên có các hệ số \(d_i\) sao cho:

\[
\sum_jc_ju_j=\sum_id_ik_i.
\]

Chuyển về một vế tạo quan hệ tuyến tính giữa các vectơ trong cơ sở B:

\[
\sum_jc_ju_j-\sum_id_ik_i=0_V.
\]

B độc lập buộc mọi \(c_j=0\), nên hệ các ảnh độc lập.

Vậy ảnh có cơ sở gồm r vectơ, hạt nhân có cơ sở gồm s vectơ, còn V có cơ sở gồm \(s+r\) vectơ. Do đó:

\[
\dim V=s+r=\dim(\ker T)+\dim(\operatorname{im}T).
\]

### 5.3. Cách đọc cấu trúc của chứng minh

Cơ sở V được chọn thành hai phần: một phần bị T gửi về 0, phần còn lại có ảnh tạo cơ sở đầu ra. Phần mở rộng \(u_1,\ldots,u_r\) không duy nhất, nhưng số lượng của nó luôn bằng hạng.

Một cơ sở tùy ý của V có thể không có dạng tách rõ như vậy. Định lý cho phép chọn một cơ sở thuận tiện để làm lộ cấu trúc, chứ không khẳng định mọi cơ sở đều chứa s vectơ hạt nhân sẵn có.

## 6. Chuyển sang ngôn ngữ ma trận

Cho:

\[
A\in\mathbb F^{m\times n},
\qquad T_A(x)=Ax.
\]

Khi đó:

\[
\ker A=\{x\in\mathbb F^n:Ax=0\},
\]

và:

\[
\operatorname{im}A
=\operatorname{span}(a_1,\ldots,a_n),
\]

trong đó \(a_j\) là các cột của A. Ảnh còn được gọi là không gian cột.

Định lý trở thành:

\[
\boxed{n=\operatorname{rank}A+\operatorname{nullity}A.}
\]

Khi khử ma trận về dạng bậc thang:

- Số cột trụ bằng hạng r.
- Số biến tự do trong hệ thuần nhất bằng \(n-r\).
- Mỗi biến tự do có thể tạo một tham số trong cơ sở hạt nhân.

Số hàng m giới hạn số phương trình độc lập có thể có, nhưng không phải số được phân chia giữa hạng và hạt nhân.

## 7. Ví dụ ma trận 3 hàng, 4 cột

Xét:

\[
A=\begin{pmatrix}
1&2&1&0\\
0&1&1&1\\
1&3&2&1
\end{pmatrix}.
\]

Đây là ánh xạ từ \(\mathbb R^4\) sang \(\mathbb R^3\). Hàng thứ ba là tổng hai hàng đầu, nên có một ràng buộc phương trình dư thừa.

Lấy hàng 3 trừ hàng 1 và hàng 2; rồi lấy hàng 1 trừ hai lần hàng 2, ta được:

\[
R=\begin{pmatrix}
1&0&-1&-2\\
0&1&1&1\\
0&0&0&0
\end{pmatrix}.
\]

Có hai cột trụ, tại vị trí 1 và 2. Vì vậy:

\[
\operatorname{rank}A=2.
\]

### 7.1. Cơ sở hạt nhân

Hệ thuần nhất tương đương:

\[
x_1-x_3-2x_4=0,
\qquad x_2+x_3+x_4=0.
\]

Chọn \(x_3=s\), \(x_4=t\):

\[
x_1=s+2t,
\qquad x_2=-s-t.
\]

Vì thế:

\[
x=s\begin{pmatrix}1\\-1\\1\\0\end{pmatrix}
+t\begin{pmatrix}2\\-1\\0\\1\end{pmatrix}.
\]

Hai vectơ này độc lập vì tọa độ thứ ba và thứ tư lần lượt tách riêng hai hệ số. Chúng sinh mọi nghiệm, nên là cơ sở hạt nhân:

\[
\boxed{\operatorname{nullity}A=2.}
\]

Kiểm tra định lý:

\[
4=2+2.
\]

### 7.2. Cơ sở ảnh

Chọn các cột trụ tương ứng từ **ma trận A ban đầu**:

\[
a_1=\begin{pmatrix}1\\0\\1\end{pmatrix},
\qquad a_2=\begin{pmatrix}2\\1\\3\end{pmatrix}.
\]

Chúng độc lập. Hai cột còn lại thỏa:

\[
a_3=a_2-a_1,
\qquad a_4=a_2-2a_1.
\]

Do đó \((a_1,a_2)\) là cơ sở ảnh. Mọi đầu ra có dạng:

\[
(u,v,u+v),
\]

và ngược lại mọi vectơ như vậy đều là một tổ hợp của \(a_1,a_2\). Vậy:

\[
\boxed{\operatorname{im}A
=\{(u,v,w)\in\mathbb R^3:w=u+v\}.}
\]

Ảnh là mặt phẳng hai chiều, không phải toàn \(\mathbb R^3\).

## 8. Vì sao không lấy cột sau khử làm cơ sở ảnh cũ?

Các phép biến đổi hàng sơ cấp tương ứng nhân bên trái với một ma trận khả nghịch E:

\[
R=EA.
\]

Vì E khả nghịch:

\[
Ax=0\iff EAx=0,
\]

nên:

\[
\boxed{\ker R=\ker A.}
\]

Các quan hệ tuyến tính giữa cột được giữ nguyên, vì chúng cũng là các nghiệm của \(Ax=0\). Vì vậy khử hàng giúp xác định **chỉ số** những cột độc lập.

Nhưng:

\[
\operatorname{im}R=E(\operatorname{im}A),
\]

không nhất thiết bằng ảnh cũ. Trong ví dụ, các cột trụ của R là \((1,0,0)\), \((0,1,0)\), sinh mặt phẳng \(w=0\), khác mặt phẳng \(w=u+v\) của A.

Hạng được bảo toàn vì E là một tương ứng tuyến tính khả nghịch trên không gian đầu ra. Tuy nhiên, các vectơ ảnh cụ thể đã được đổi tọa độ hoặc biến đổi bởi E. Để đưa ra cơ sở của ảnh A, cần lấy các cột gốc tại vị trí trụ.

Đây là một điểm quan trọng khi biến một quy trình khử thành kết quả có thể kiểm tra: cùng số chiều chưa có nghĩa cùng không gian con.

## 9. Nghiệm của Ax bằng b: ảnh quyết định tồn tại, hạt nhân quyết định độ tự do

Với b trong đối miền:

\[
\boxed{Ax=b\text{ có nghiệm}\iff b\in\operatorname{im}A.}
\]

Nếu có một nghiệm riêng \(x_0\), mọi nghiệm đều có dạng:

\[
\boxed{x=x_0+h,\qquad h\in\ker A.}
\]

Chứng minh gồm hai chiều:

- Nếu h thuộc hạt nhân, \(A(x_0+h)=b\).
- Nếu x là một nghiệm khác, \(A(x-x_0)=0\), nên \(x-x_0\) thuộc hạt nhân.

Tập nghiệm là một tịnh tiến của hạt nhân. Với b khác 0, nó không chứa vectơ không, nên không phải không gian con theo các phép toán thông thường.

### 9.1. Áp dụng cho ma trận ví dụ

Do ảnh thỏa \(b_3=b_1+b_2\), hệ có nghiệm đúng khi:

\[
b_3=b_1+b_2.
\]

Nếu điều kiện đúng, có thể chọn:

\[
x_0=(b_1-2b_2,b_2,0,0).
\]

Mọi nghiệm là:

\[
x=x_0+s(1,-1,1,0)+t(2,-1,0,1).
\]

Với \(b=(3,1,4)\), một nghiệm riêng là \((1,1,0,0)\), và có hai tham số tự do s, t.

Với \(b=(3,1,5)\), không có nghiệm vì điều kiện ảnh bị vi phạm. Số chiều hạt nhân vẫn bằng 2, nhưng không thể nói hệ này có “hai tham số nghiệm”: trước hết phải có ít nhất một nghiệm.

### 9.2. Liên hệ hạng ma trận bổ sung

Thêm b làm cột cuối tạo ma trận bổ sung \([A\mid b]\). Hệ nhất quán khi và chỉ khi:

\[
\operatorname{rank}[A\mid b]=\operatorname{rank}A.
\]

Vì thêm một cột không làm tăng không gian cột đúng khi b đã thuộc không gian cột cũ. Nếu hệ nhất quán và A có n cột, số tham số tự do là \(n-\operatorname{rank}A\).

## 10. Những hệ quả về đơn ánh, toàn ánh và khả nghịch

Giả sử \(\dim V=n\), \(\dim W=m\), cả hai hữu hạn. Khi đó:

\[
0\le\operatorname{rank}T\le\min(n,m).
\]

Theo định lý:

\[
T\text{ đơn ánh}
\iff\operatorname{nullity}T=0
\iff\operatorname{rank}T=n.
\]

Và:

\[
T\text{ toàn ánh lên W}
\iff\operatorname{rank}T=m.
\]

Các hệ quả:

| Quan hệ số chiều | Điều có thể hoặc không thể |
|---|---|
| \(n>m\) | Không thể đơn ánh; hạt nhân có chiều ít nhất \(n-m\) |
| \(n<m\) | Không thể toàn ánh lên W |
| \(n=m\) | Đơn ánh tương đương toàn ánh và tương đương khả nghịch |

Với ma trận vuông \(n\times n\):

\[
\ker A=\{0\}
\iff\operatorname{rank}A=n
\iff A\text{ khả nghịch}.
\]

Khi đó mỗi hệ \(Ax=b\) có đúng một nghiệm cho mọi b. Nếu hạt nhân khác 0, mỗi b đạt được có nhiều nghiệm; trên trường thực hoặc phức sẽ có vô hạn nghiệm do có tham số tự do.

Không nên áp dụng tương đương đơn ánh–toàn ánh khi hai số chiều khác nhau hoặc bỏ giả thiết hữu hạn chiều.

## 11. Hạng và hạt nhân khi hợp các phép biến đổi

Cho:

\[
T:V\to W,\qquad S:W\to U.
\]

Vì S tuyến tính nên \(S(0)=0\). Nếu v thuộc hạt nhân T, thì \((S\circ T)(v)=0\), do đó:

\[
\boxed{\ker T\subseteq\ker(S\circ T).}
\]

Một hướng đã bị bước đầu gộp về 0 không thể được khôi phục chỉ bằng cách xử lý đầu ra của bước đó.

Ảnh hợp là:

\[
\operatorname{im}(S\circ T)=S(\operatorname{im}T),
\]

và là một không gian con của \(\operatorname{im}S\). Trong phạm vi hữu hạn chiều:

\[
\boxed{\operatorname{rank}(S\circ T)
\le\min(\operatorname{rank}S,\operatorname{rank}T).}
\]

Hạng có thể giảm thêm nếu S gộp những hướng khác nhau trong ảnh của T. Nó không thể tăng trở lại vượt khả năng phân biệt tuyến tính đã có ở bước trước.

Nếu ghép với một phép biến đổi khả nghịch ở đầu vào hoặc đầu ra, hạng giữ nguyên. Phép đổi cơ sở vì vậy không thay đổi hạng hay số chiều hạt nhân, dù các cột tọa độ cụ thể có thể thay đổi.

## 12. Một cách nhìn qua các lớp đầu vào tương đương

Định nghĩa:

\[
u\sim v\iff u-v\in\ker T.
\]

Theo phần trước, điều này tương đương \(T(u)=T(v)\). Các đầu vào được chia thành những lớp cùng đầu ra, mỗi lớp là một tập:

\[
v+\ker T.
\]

Ảnh phân biệt các lớp đó một-một: hai lớp khác nhau không có cùng ảnh, và mọi đầu ra đạt được tương ứng một lớp.

Cách nhìn này được hình thức hóa bởi không gian thương \(V/\ker T\) và định lý đẳng cấu thứ nhất:

\[
V/\ker T\cong\operatorname{im}T.
\]

Trong hữu hạn chiều, nó giải thích ý nghĩa của đẳng thức:

\[
\dim(\operatorname{im}T)=\dim V-\dim(\ker T).
\]

Phần bị gộp được tính bằng hạt nhân; sau khi chỉ phân biệt các lớp cùng ảnh, số chiều còn lại bằng hạng. Không cần dùng kỹ thuật không gian thương để giải các hệ tuyến tính cơ sở, nhưng cách nhìn này cho thấy định lý không chỉ là một công thức đếm cột.

## 13. Trên trường hữu hạn: số chiều còn cho số lượng chính xác

Nếu \(\mathbb F_q\) là một trường hữu hạn có q phần tử, không gian k chiều trên trường đó có \(q^k\) vectơ: mỗi tọa độ cơ sở có q lựa chọn độc lập.

Với T có miền n chiều, hạng r và hạt nhân chiều s, định lý cho \(n=r+s\). Khi đó:

\[
|\ker T|=q^s,
\qquad |\operatorname{im}T|=q^r.
\]

Mỗi đầu ra đạt được có đúng \(q^s\) đầu vào, vì lớp nghiệm là một tịnh tiến của hạt nhân. Tổng số đầu vào là:

\[
q^r\cdot q^s=q^n.
\]

### 13.1. Ví dụ bộ bit

Trên \(\mathbb F_2\), cộng và nhân theo modulo 2. Xét:

\[
T:\mathbb F_2^3\to\mathbb F_2^2,
\qquad T(x,y,z)=(x+z,y+z).
\]

Hạt nhân là:

\[
\{(0,0,0),(1,1,1)\},
\]

có chiều 1. Ảnh gồm cả bốn cặp bit nên có chiều 2. Mỗi đầu ra có hai đầu vào; tổng cộng \(4\cdot2=8\) đầu vào, phù hợp \(3=1+2\).

Nếu dùng một ánh xạ tuyến tính từ n bit sang m bit với \(n>m\), số chiều hạt nhân ít nhất \(n-m\). Do đó mỗi đầu ra đạt được có ít nhất \(2^{n-m}\) đầu vào tạo ra nó. Đây là một kết luận đếm về phép nén tuyến tính, không cần giả sử đầu vào ngẫu nhiên.

Nếu đầu vào còn được chọn đều trên toàn không gian, các lớp cùng số phần tử cho phân phối đều trên **ảnh**. Muốn đều trên mọi m bit đầu ra, cần thêm điều kiện hạng bằng m, tức toàn ánh.

## 14. Quy trình tính và kiểm tra kết quả

Một quy trình cho ma trận hữu hạn gồm:

1. **Đọc kích thước:** m hàng, n cột; miền tọa độ có chiều n.
2. **Nêu trường:** số thực, số phức hay trường hữu hạn; phép khử phải dùng đúng số học.
3. **Khử hàng:** xác định các cột trụ và hạng r.
4. **Giải hệ thuần nhất:** viết mọi biến trụ theo các biến tự do.
5. **Lập cơ sở hạt nhân:** lần lượt cho một tham số bằng 1, các tham số còn lại bằng 0.
6. **Lập cơ sở ảnh:** lấy cột của ma trận gốc theo các chỉ số trụ.
7. **Kiểm tra:** nhân A với từng vectơ cơ sở hạt nhân; xác nhận số chiều hạt nhân cộng hạng bằng n.
8. **Với vế phải b:** kiểm tra tính nhất quán trước khi mô tả nghiệm riêng cộng hạt nhân.

Trong số học chính xác, có thể kiểm tra trực tiếp các quan hệ. Trong số dấu phẩy động, một ma trận gần suy biến có thể khiến hạng số phụ thuộc dung sai và thang đo. Cần phân biệt hạng đại số chính xác với một quyết định hạng gần đúng của tính toán số.

Kiểm tra tổng số chiều chỉ là một kiểm tra cần thiết cho kết quả được báo. Hai hệ vectơ sai vẫn có thể có số phần tử cộng đúng n. Cần xác nhận chúng thực sự nằm trong hạt nhân hoặc ảnh và có tính độc lập, sinh như đã tuyên bố.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Dùng số hàng làm vế trái của hạng–số khuyết | Định lý phân chia miền xác định | Dùng số cột n của ma trận \(m\times n\) |
| Gọi hạt nhân rỗng khi đơn ánh | Hạt nhân luôn chứa 0 | Nói hạt nhân bằng \(\{0\}\), có chiều 0 |
| Đồng nhất ảnh với đối miền | Ánh xạ có thể không toàn ánh | Tính không gian cột hoặc tập đầu ra đạt được |
| Lấy cột sau khử làm cơ sở ảnh ban đầu | Không gian cột có thể đã bị biến đổi | Lấy cột gốc theo vị trí trụ |
| Đếm số nghiệm như số chiều hạt nhân | Chiều đếm tham số độc lập, không phải phần tử | Nêu cơ sở và trường vô hướng |
| Viết nghiệm tổng quát cho hệ không nhất quán | Chưa có nghiệm riêng | Kiểm tra b thuộc ảnh trước |
| Coi mọi ảnh của cơ sở miền là cơ sở ảnh | Có thể có phụ thuộc hoặc ảnh bằng 0 | Chọn phần độc lập sinh ảnh |
| Coi hai ma trận cùng hạng có cùng ảnh | Cùng số chiều chưa phải cùng tập | Kiểm tra các vectơ cơ sở cụ thể |
| Coi xử lý tiếp có thể khôi phục hướng đã mất | Các đầu vào cùng ảnh không thể được phân biệt từ đầu ra đó | Theo dõi hạt nhân của phép hợp |
| Coi hạng số luôn bằng hạng chính xác | Làm tròn và dung sai ảnh hưởng kết luận gần suy biến | Nêu loại số học và mức xấp xỉ |

## 16. Bài tập tự kiểm tra

### Bài 1: Kích thước miền

A có 4 hàng, 7 cột và hạng 3. Số chiều hạt nhân bằng bao nhiêu?

**Lời giải:** Bằng \(7-3=4\). Không lấy \(4-3\) vì 4 là số chiều đối miền tọa độ, không phải miền xác định.

### Bài 2: Tìm một hạt nhân

Cho \(T:\mathbb R^3\to\mathbb R^2\), \(T(x,y,z)=(x+y,y+z)\). Tìm cơ sở hạt nhân và hạng.

**Lời giải:** Điều kiện 0 cho \(x=-y\), \(z=-y\). Hạt nhân được sinh bởi \((-1,1,-1)\), có chiều 1. Hạng bằng \(3-1=2\); ánh xạ toàn ánh lên \(\mathbb R^2\).

### Bài 3: Tính nhất quán

Trong ví dụ ma trận 3 hàng, 4 cột của bài, b bằng \((2,5,8)\). Hệ \(Ax=b\) có nghiệm không?

**Lời giải:** Không, vì ảnh đòi hỏi tọa độ thứ ba bằng tổng hai tọa độ đầu, nhưng \(8\ne2+5\).

### Bài 4: Hai nghiệm của cùng hệ

Nếu \(Ax=b\) có hai nghiệm u và v, vì sao \(u-v\) nằm trong hạt nhân?

**Lời giải:** \(A(u-v)=Au-Av=b-b=0\). Ngược lại, thêm bất kỳ vectơ hạt nhân nào vào một nghiệm vẫn cho nghiệm.

### Bài 5: Ánh xạ cùng số chiều

T tuyến tính giữa hai không gian cùng chiều hữu hạn d. Nếu biết T toàn ánh, có thể suy ra hạt nhân không có vectơ khác 0 không?

**Lời giải:** Có. Toàn ánh cho hạng d; định lý cho số chiều hạt nhân bằng \(d-d=0\), nên hạt nhân chỉ có 0.

### Bài 6: Đếm trên trường hai phần tử

Một ánh xạ tuyến tính trên \(\mathbb F_2\) có miền 8 chiều, hạng 5. Mỗi đầu ra đạt được có bao nhiêu đầu vào? Có bao nhiêu đầu ra đạt được?

**Lời giải:** Hạt nhân có chiều 3, nên mỗi lớp nghiệm có \(2^3=8\) đầu vào. Ảnh có \(2^5=32\) đầu ra. Tổng \(8\cdot32=256=2^8\).

## 17. Các điểm cần ghi nhớ

Hạt nhân mô tả những đầu vào gửi về 0 và những khác biệt bị ánh xạ gộp lại. Ảnh mô tả các đầu ra thật sự đạt được. Cả hai đều là không gian con; đơn ánh tương đương hạt nhân chỉ có 0, còn toàn ánh tương đương ảnh bằng đối miền.

Trong miền n chiều, hạng cộng số chiều hạt nhân bằng n. Chứng minh đến từ việc mở rộng một cơ sở hạt nhân thành cơ sở miền rồi xét ảnh của phần mở rộng.

Với ma trận, hạng là số cột trụ, hạt nhân có n trừ hạng tham số tự do. Ảnh quyết định một hệ có nghiệm hay không; hạt nhân quyết định toàn bộ sự khác nhau giữa các nghiệm khi đã có nghiệm riêng. Giữ rõ hai vai trò này giúp phân tích hệ tuyến tính và mất mát trong các phép biến đổi dữ liệu một cách chính xác.