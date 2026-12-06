# Hàm phân phối tích lũy và các tính chất

## 1. Hàm phân phối tích lũy là gì?

Một biến ngẫu nhiên \(X\) gán một giá trị thực cho mỗi kết quả của phép thử ngẫu nhiên. Để mô tả toàn bộ phân phối xác suất của \(X\), ta có thể dùng **hàm phân phối tích lũy** (cumulative distribution function, viết tắt là CDF).

Hàm phân phối tích lũy của \(X\) được định nghĩa bởi

\[
\boxed{F_X(x)=P(X\le x),\qquad x\in\mathbb R.}
\]

Khi không gây nhầm lẫn, ta viết gọn \(F(x)\).

Giá trị \(F(x)\) cho biết xác suất biến ngẫu nhiên nhận giá trị không vượt quá \(x\). Vì vậy, \(F(x)\) tích lũy xác suất từ phía trái đến điểm \(x\).

CDF có thể mô tả biến ngẫu nhiên rời rạc, liên tục hoặc hỗn hợp. Một hàm phân phối duy nhất chứa đủ thông tin để xác định phân phối xác suất của biến ngẫu nhiên trên trục số thực.

## 2. Các tính chất cơ bản của CDF

Với mọi biến ngẫu nhiên thực \(X\), hàm \(F_X\) có bốn tính chất quan trọng.

### 2.1. Bị chặn trong đoạn từ 0 đến 1

Vì \(F_X(x)\) là xác suất của một biến cố nên

\[
\boxed{0\le F_X(x)\le1.}
\]

Ngoài ra, \(F_X\) không thể giảm khi \(x\) tăng.

### 2.2. Không giảm

Nếu \(x_1\le x_2\), ta có

\[
\{X\le x_1\}\subseteq\{X\le x_2\}.
\]

Do tính đơn điệu của xác suất,

\[
\boxed{F_X(x_1)\le F_X(x_2).}
\]

Nói cách khác, khi mở rộng ngưỡng \(x\), tập các kết quả được tính vào xác suất chỉ có thể giữ nguyên hoặc tăng lên.

### 2.3. Liên tục bên phải

CDF luôn liên tục bên phải:

\[
\boxed{\lim_{h\downarrow0}F_X(x+h)=F_X(x).}
\]

Có thể hiểu tính chất này bằng các biến cố. Khi \(h\) giảm dần về 0, các tập \(\{X\le x+h\}\) thu hẹp dần về \(\{X\le x\}\). Tính liên tục từ trên của xác suất cho giới hạn đúng bằng \(P(X\le x)\).

CDF không nhất thiết liên tục bên trái. Tại một điểm có xác suất dương, đồ thị có thể có bước nhảy.

### 2.4. Giới hạn ở hai đầu trục số

Khi ngưỡng tiến về âm vô hạn, xác suất \(X\) không vượt quá ngưỡng tiến về 0. Khi ngưỡng tiến về dương vô hạn, xác suất đó tiến về 1:

\[
\boxed{
\lim_{x\to-\infty}F_X(x)=0,\qquad
\lim_{x\to+\infty}F_X(x)=1.
}
\]

Hai giới hạn này phản ánh việc \(X\) nhận một giá trị thực hữu hạn với xác suất 1.

### 2.5. Các tính chất đặc trưng

Một hàm \(F:\mathbb R\to[0,1]\) là CDF của một phân phối xác suất trên \(\mathbb R\) khi và chỉ khi hàm đó:

1. Không giảm.
2. Liên tục bên phải.
3. Có giới hạn 0 khi \(x\to-\infty\).
4. Có giới hạn 1 khi \(x\to+\infty\).

Như vậy, bốn điều kiện này không chỉ là tính chất cần có; chúng còn đủ để một hàm trở thành hàm phân phối tích lũy.

## 3. Tính xác suất của các khoảng bằng CDF

Từ định nghĩa \(F(x)=P(X\le x)\), ta có thể tính xác suất trên các khoảng bằng cách lấy hiệu hai giá trị CDF. Cần chú ý dấu ngoặc ở hai đầu khoảng, vì xác suất tại một điểm có thể khác 0.

Với \(a<b\), các công thức tổng quát là:

| Biến cố | Công thức |
|---|---|
| \(P(a<X\le b)\) | \(F(b)-F(a)\) |
| \(P(a\le X\le b)\) | \(F(b)-F(a-)\) |
| \(P(a<X<b)\) | \(F(b-)-F(a)\) |
| \(P(a\le X<b)\) | \(F(b-)-F(a-)\) |

Trong đó,

\[
F(a-)=\lim_{x\uparrow a}F(x)
=\lim_{h\downarrow0}F(a-h)
=P(X<a).
\]

Giá trị \(F(a-)\) là giới hạn bên trái của CDF tại \(a\), khác với \(F(a)=P(X\le a)\) khi \(P(X=a)>0\).

Ví dụ, để tính \(P(X= a)\), ta lấy hiệu giữa giá trị tại điểm và giới hạn bên trái:

\[
\boxed{P(X=a)=F(a)-F(a-).}
\]

Đây chính là độ lớn bước nhảy của CDF tại \(a\).

### 3.1. Khi biến ngẫu nhiên không có xác suất tại từng điểm

Nếu \(P(X=a)=0\) với mọi \(a\), CDF không có bước nhảy. Khi đó \(F(a-)=F(a)\), nên việc đưa một đầu mút vào hay loại nó khỏi khoảng không làm thay đổi xác suất.

Đối với biến ngẫu nhiên liên tục có mật độ, tính chất này luôn đúng. Tuy nhiên, một phân phối liên tục theo nghĩa không có khối xác suất tại điểm vẫn có thể có CDF không khả vi ở một số điểm; không phải mọi CDF liên tục đều có mật độ xác suất.

## 4. Bước nhảy và xác suất tại một điểm

Xét giới hạn bên trái của CDF:

\[
F(x-)=P(X<x).
\]

Do đó,

\[
\boxed{F(x)-F(x-)=P(X=x).}
\]

Hệ quả:

- Nếu \(P(X=x)>0\), CDF có bước nhảy tại \(x\).
- Nếu \(P(X=x)=0\), CDF không có bước nhảy tại \(x\).
- Tổng độ lớn tất cả các bước nhảy của CDF bằng tổng xác suất của các điểm có khối xác suất.

**Ví dụ.** Giả sử biến ngẫu nhiên \(X\) có phân phối:

\[
P(X=0)=0{,}7,\qquad P(X=1)=0{,}3.
\]

Khi đó,

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
0{,}7, & 0\le x<1,\\
1, & x\ge1.
\end{cases}
\]

Tại \(x=0\), hàm nhảy từ 0 lên 0,7; độ lớn bước nhảy là 0,7. Tại \(x=1\), hàm nhảy từ 0,7 lên 1; độ lớn bước nhảy là 0,3.

Ta có thể đọc ngay các xác suất từ CDF:

\[
P(X=0)=F(0)-F(0-)=0{,}7,
\]

\[
P(X=1)=F(1)-F(1-)=1-0{,}7=0{,}3.
\]

CDF của biến rời rạc là hàm bậc thang, nhưng không phải mọi hàm bậc thang đều là CDF hợp lệ; hàm vẫn phải không giảm, liên tục bên phải và có đúng hai giới hạn ở vô cực.

## 5. CDF của biến ngẫu nhiên rời rạc

Nếu \(X\) là biến ngẫu nhiên rời rạc với hàm khối xác suất (probability mass function, PMF)

\[
p_X(x)=P(X=x),
\]

thì CDF được tính bằng tổng các khối xác suất tại những giá trị không vượt quá \(x\):

\[
\boxed{F_X(x)=\sum_{t\le x}p_X(t).}
\]

Ngược lại, có thể khôi phục PMF từ CDF bằng

\[
\boxed{p_X(x)=F_X(x)-F_X(x-).}
\]

**Ví dụ.** Cho \(X\) là số mặt ngửa khi tung hai đồng xu cân bằng. Khi đó:

\[
P(X=0)=\frac14,\quad
P(X=1)=\frac12,\quad
P(X=2)=\frac14.
\]

CDF là

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
\frac14, & 0\le x<1,\\
\frac34, & 1\le x<2,\\
1, & x\ge2.
\end{cases}
\]

Chẳng hạn,

\[
P(0<X\le2)=F_X(2)-F_X(0)
=1-\frac14=\frac34.
\]

## 6. CDF của biến ngẫu nhiên liên tục

Một biến ngẫu nhiên \(X\) có **mật độ xác suất** \(f_X\) nếu xác suất trên một khoảng có thể được tính bằng tích phân của hàm mật độ. Khi đó,

\[
\boxed{
F_X(x)=\int_{-\infty}^{x}f_X(t)\,dt.
}
\]

Hàm mật độ thỏa mãn:

\[
f_X(x)\ge0,\qquad
\int_{-\infty}^{+\infty}f_X(t)\,dt=1.
\]

Nếu CDF khả vi tại \(x\), thì

\[
f_X(x)=F_X'(x).
\]

Với phân phối có mật độ, xác suất tại một điểm bằng 0:

\[
P(X=x)=\int_x^x f_X(t)\,dt=0.
\]

Do đó, với \(a<b\),

\[
P(a<X\le b)=F_X(b)-F_X(a)
=\int_a^b f_X(t)\,dt.
\]

### 6.1. Ví dụ: phân phối đều trên một đoạn

Giả sử \(X\) phân phối đều trên đoạn \([2,5]\), ký hiệu \(X\sim U(2,5)\). Mật độ là

\[
f_X(x)=
\begin{cases}
\frac13, & 2\le x\le5,\\
0, & \text{ngoài đoạn }[2,5].
\end{cases}
\]

CDF tương ứng:

\[
F_X(x)=
\begin{cases}
0, & x<2,\\
\frac{x-2}{3}, & 2\le x\le5,\\
1, & x>5.
\end{cases}
\]

Xác suất \(X\) nằm trong khoảng \((3,4]\) là

\[
P(3<X\le4)
=F_X(4)-F_X(3)
=\frac23-\frac13
=\frac13.
\]

Vì đây là phân phối có mật độ, ta cũng có thể tính bằng diện tích dưới đồ thị mật độ trên đoạn từ 3 đến 4:

\[
P(3<X\le4)=\int_3^4\frac13\,dt=\frac13.
\]

## 7. Biến ngẫu nhiên hỗn hợp

Không phải mọi biến ngẫu nhiên đều hoàn toàn rời rạc hoặc hoàn toàn có mật độ. Một phân phối hỗn hợp có thể vừa có xác suất tập trung tại một số điểm, vừa có phần xác suất phân bố liên tục.

**Ví dụ.** Giả sử \(X\) có xác suất 0,2 tại điểm 0; với xác suất 0,8 còn lại, \(X\) phân phối đều trên đoạn \([1,3]\). Khi đó:

\[
P(X=0)=0{,}2
\]

và mật độ trên đoạn \([1,3]\) của phần liên tục là

\[
f_X(x)=0{,}4,\qquad 1<x<3.
\]

CDF là

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
0{,}2, & 0\le x<1,\\
0{,}2+0{,}4(x-1), & 1\le x<3,\\
1, & x\ge3.
\end{cases}
\]

Tại 0, CDF có bước nhảy 0,2. Trên khoảng từ 1 đến 3, CDF tăng liên tục. Ví dụ này cho thấy CDF là công cụ chung cho cả phân phối rời rạc, liên tục và hỗn hợp.

## 8. CDF xác định duy nhất phân phối

Nếu biết toàn bộ hàm phân phối tích lũy \(F_X\), ta có thể xác định xác suất của mọi khoảng dạng \((a,b]\):

\[
P(a<X\le b)=F_X(b)-F_X(a).
\]

Các khoảng này đủ để xác định phân phối xác suất trên trục số thực. Vì vậy, hai biến ngẫu nhiên có cùng CDF thì có cùng phân phối, dù chúng có thể được định nghĩa trên các không gian mẫu khác nhau.

Cần phân biệt **cùng phân phối** với **bằng nhau như biến ngẫu nhiên**. Hai biến ngẫu nhiên có thể nhận giá trị khác nhau trong từng kết quả của phép thử nhưng vẫn có cùng phân phối xác suất.

## 9. Phân vị và trung vị từ CDF

CDF còn giúp xác định các ngưỡng phân vị. Với \(0<u<1\), phân vị mức \(u\) được định nghĩa bằng nghịch đảo tổng quát:

\[
\boxed{
Q(u)=\inf\{x\in\mathbb R:F_X(x)\ge u\}.
}
\]

Cách định nghĩa này phù hợp cả khi CDF có bước nhảy hoặc có đoạn nằm ngang. Không nên mặc nhiên dùng nghịch đảo hàm thông thường \(F^{-1}\), vì CDF không nhất thiết liên tục và tăng nghiêm ngặt.

Một **trung vị** \(m\) của phân phối là một giá trị thỏa mãn

\[
P(X\le m)\ge\frac12,\qquad
P(X\ge m)\ge\frac12.
\]

Có thể có nhiều trung vị. Theo cách chọn phân vị tổng quát, \(Q(1/2)\) là một trung vị.

Phân vị được dùng trong thống kê để mô tả ngưỡng của dữ liệu. Ví dụ, phân vị 0,95 là một ngưỡng mà xác suất biến ngẫu nhiên không vượt quá ngưỡng đó đạt ít nhất 95%.

## 10. Hàm phân phối thực nghiệm

Trong thực tế, ta thường không biết phân phối lý thuyết của \(X\), nhưng có một mẫu quan sát \(X_1,\ldots,X_n\). Từ mẫu, ta xây dựng **hàm phân phối thực nghiệm**:

\[
\boxed{
F_n(x)=\frac1n\sum_{i=1}^{n}\mathbf 1_{\{X_i\le x\}}
}
\]

trong đó \(\mathbf 1_{\{X_i\le x\}}\) bằng 1 nếu \(X_i\le x\), và bằng 0 trong trường hợp còn lại.

Giá trị \(F_n(x)\) là tỷ lệ quan sát trong mẫu không vượt quá \(x\). Hàm này là một hàm bậc thang, tăng tại các giá trị quan sát được. Nó cung cấp một ước lượng trực tiếp cho CDF của tổng thể.

Ví dụ, với mẫu \(2,3,3,5\), ta có:

- \(F_n(x)=0\) khi \(x<2\).
- \(F_n(x)=1/4\) khi \(2\le x<3\).
- \(F_n(x)=3/4\) khi \(3\le x<5\).
- \(F_n(x)=1\) khi \(x\ge5\).

Khi kích thước mẫu tăng, hàm phân phối thực nghiệm thường mô tả CDF tổng thể chính xác hơn. Đây là cơ sở của nhiều phương pháp thống kê phi tham số.

## 11. Những nhầm lẫn thường gặp

- **Nhầm \(P(X\le x)\) với \(P(X<x)\):** CDF dùng dấu \(\le\). Xác suất \(P(X<x)\) là giới hạn bên trái \(F(x-)\).
- **Cho rằng CDF luôn liên tục:** CDF chỉ bắt buộc liên tục bên phải. Phân phối rời rạc tạo ra các bước nhảy.
- **Cho rằng mọi CDF liên tục đều có mật độ:** có những phân phối liên tục nhưng không có mật độ theo nghĩa tích phân thông thường.
- **Nhầm CDF với mật độ:** CDF là xác suất tích lũy, còn mật độ là hàm được tích phân để thu xác suất trên khoảng.
- **Bỏ qua đầu mút khoảng:** công thức \(F(b)-F(a)\) tính \(P(a<X\le b)\). Nếu tại \(a\) hoặc \(b\) có khối xác suất, thay đổi dấu ngoặc có thể làm kết quả thay đổi.
- **Dùng nghịch đảo thông thường cho mọi CDF:** hàm phân phối có thể có đoạn nằm ngang hoặc bước nhảy; phân vị tổng quát xử lý được cả hai trường hợp.

## 12. Bài tập tự kiểm tra

**Bài 1.** Nêu bốn tính chất đặc trưng của hàm phân phối tích lũy. Vì sao CDF phải liên tục bên phải?

**Bài 2.** Cho biến ngẫu nhiên \(X\) có phân phối:

\[
P(X=1)=0{,}2,\quad
P(X=2)=0{,}5,\quad
P(X=4)=0{,}3.
\]

Viết CDF của \(X\) và tính \(P(1<X\le4)\).

**Bài 3.** Cho CDF của \(X\) có \(F(2)=0{,}7\) và \(F(2-)=0{,}4\). Tính \(P(X=2)\).

**Bài 4.** Một biến ngẫu nhiên phân phối đều trên đoạn \([0,10]\). Tính CDF và xác suất \(P(2<X\le6)\).

**Bài 5.** Vì sao hai biến ngẫu nhiên có cùng CDF được xem là có cùng phân phối, dù không nhất thiết bằng nhau trên từng kết quả của phép thử?

**Đáp án kiểm tra:**

- Bài 1: CDF không giảm, liên tục bên phải, có giới hạn 0 ở âm vô cực và 1 ở dương vô cực. Tính liên tục bên phải xuất phát từ tính liên tục từ trên của xác suất đối với các biến cố \(\{X\le x+h\}\) khi \(h\downarrow0\).
- Bài 2:

\[
F_X(x)=
\begin{cases}
0, & x<1,\\
0{,}2, & 1\le x<2,\\
0{,}7, & 2\le x<4,\\
1, & x\ge4.
\end{cases}
\]

\[
P(1<X\le4)=F(4)-F(1)=1-0{,}2=0{,}8.
\]

- Bài 3:

\[
P(X=2)=F(2)-F(2-)=0{,}7-0{,}4=0{,}3.
\]

- Bài 4:

\[
F_X(x)=
\begin{cases}
0, & x<0,\\
x/10, & 0\le x\le10,\\
1, & x>10.
\end{cases}
\]

\[
P(2<X\le6)=F(6)-F(2)=0{,}6-0{,}2=0{,}4.
\]

- Bài 5: CDF xác định xác suất của mọi khoảng \((a,b]\), từ đó xác định duy nhất phân phối trên trục số thực. Cùng phân phối chỉ yêu cầu các xác suất tương ứng giống nhau, không yêu cầu hai biến ngẫu nhiên có cùng giá trị tại từng kết quả.

Hàm phân phối tích lũy là biểu diễn thống nhất cho phân phối của biến ngẫu nhiên. Nắm vững tính đơn điệu, tính liên tục bên phải, giới hạn ở vô cực và độ lớn bước nhảy giúp ta đọc xác suất từ CDF, phân biệt các dạng phân phối và sử dụng phân vị trong phân tích dữ liệu.
