# Chứng minh trực tiếp từ định nghĩa và giả thiết

Biết một số là chẵn nghĩa là có thể viết nó dưới dạng \(2k\) với \(k\) nguyên. Muốn chứng minh bình phương của số ấy cũng chẵn, ta thay biểu diễn này vào bình phương và chỉ ra một nhân chứng nguyên mới. Đó là một chứng minh trực tiếp: đi từ thông tin đã có đến đúng điều cần kết luận bằng những bước hợp lệ.

Bài học thuộc chương **Phương pháp chứng minh**, trong nền tảng toán học cho khoa học máy tính. Ta sẽ dùng định nghĩa và giả thiết để xây dựng chứng minh trong số học, tập hợp, hàm và phân tích tăng trưởng thuật toán. Trọng tâm là làm rõ mỗi bước dùng thông tin nào, vì sao bước đó đúng và vì sao kết quả cuối đáp ứng chính xác mệnh đề cần chứng minh.

## 1. Chứng minh trực tiếp là gì?

Để chứng minh một mệnh đề dạng:

\[
P\to Q,
\]

phương pháp trực tiếp có cấu trúc:

1. Giả sử \(P\) đúng.
2. Khai thác định nghĩa, giả thiết và các kết quả đã biết.
3. Suy ra \(Q\).

Một mô hình đơn giản là:

\[
P
\Longrightarrow R_1
\Longrightarrow R_2
\Longrightarrow\cdots
\Longrightarrow Q.
\]

Mỗi mũi tên phải có lý do. Lý do có thể là khai triển định nghĩa, thay một biểu thức bằng biểu thức bằng nó, áp dụng một định lý đã biết hoặc thực hiện phép biến đổi đại số hợp lệ.

Chứng minh trực tiếp không đòi hỏi mọi bài đều chỉ có một chuỗi tính toán. Một bài có thể cần chọn nhân chứng, lấy phần tử tùy ý, kết hợp nhiều giả thiết hoặc chứng minh hai thành phần của một phép hội. Điểm chung là lập luận tiến đến kết luận từ những điều đã được bảo đảm.

### 1.1. Phân biệt kiểm tra ví dụ và chứng minh

Mệnh đề:

\[
\forall n\in\mathbb Z\;\bigl(Even(n)\to Even(n^2)\bigr)
\]

nói về mọi số nguyên. Kiểm tra \(n=2,4,6\) chỉ xác nhận ba trường hợp. Để chứng minh, phải xét một số nguyên chẵn tùy ý và lập luận không dựa vào giá trị riêng của nó.

Ví dụ thường giúp tìm ý tưởng. Chứng minh phải bao quát toàn bộ miền được phát biểu.

## 2. Trước khi viết: tách miền, giả thiết và mục tiêu

Xét phát biểu:

> Với mọi số nguyên \(a,b\), nếu \(a\) và \(b\) lẻ thì \(a+b\) chẵn.

Có thể phân tích thành:

| Thành phần | Nội dung |
|---|---|
| Miền | \(a,b\in\mathbb Z\) |
| Giả thiết | \(Odd(a)\land Odd(b)\) |
| Kết luận | \(Even(a+b)\) |
| Điều phải bảo đảm | Lập luận đúng với mọi cặp số nguyên thỏa giả thiết |

Việc tách ba phần giúp tránh dùng điều chưa được cho, quên miền của biến hoặc chứng minh một mệnh đề khác.

Một dòng chuẩn bị hữu ích là:

```text
Đã có: a, b nguyên; a lẻ; b lẻ.
Cần có: một số nguyên t sao cho a + b = 2t.
```

Dòng “cần có” được lấy trực tiếp từ định nghĩa số chẵn. Nó biến một mục tiêu bằng lời thành một cấu trúc cụ thể để xây dựng.

## 3. Khai triển định nghĩa ở hai đầu chứng minh

Định nghĩa có hai vai trò:

- **Mở giả thiết:** chuyển thông tin đã biết thành dữ liệu có thể dùng.
- **Nhận diện kết luận:** xác định điều kiện nào đủ để kết thúc chứng minh.

Các ví dụ cơ bản:

| Khái niệm | Định nghĩa dùng trong chứng minh |
|---|---|
| \(n\) chẵn | Có \(k\in\mathbb Z\) sao cho \(n=2k\) |
| \(n\) lẻ | Có \(k\in\mathbb Z\) sao cho \(n=2k+1\) |
| \(d\mid a\), với \(d\ne0\) | Có \(k\in\mathbb Z\) sao cho \(a=dk\) |
| \(A\subseteq B\) | Với mọi \(x\), nếu \(x\in A\) thì \(x\in B\) |
| \(f:A\to B\) đơn ánh | Với mọi \(x,y\in A\), \(f(x)=f(y)\) kéo theo \(x=y\) |
| \(r\) hữu tỉ | Có \(p,q\in\mathbb Z\), \(q\ne0\), sao cho \(r=p/q\) |

Trong bài này, ký hiệu chia hết \(d\mid a\) được dùng với số chia \(d\ne0\). Các bài toán phải giữ điều kiện miền và điều kiện khác \(0\) tương ứng.

### 3.1. Một mục tiêu tồn tại cần một nhân chứng

Muốn chứng minh \(Even(E)\), cần biểu diễn:

\[
E=2t
\qquad\text{với }t\in\mathbb Z.
\]

Chỉ viết “\(E\) chia cho \(2\)” hoặc “\(E\) có dạng chẵn” chưa đủ nếu chưa chỉ ra dạng đó. Biểu thức của \(t\) và tính nguyên của nó là phần hoàn thành chứng minh.

### 3.2. Các giả thiết tồn tại có thể cho các nhân chứng khác nhau

Từ \(Odd(a)\) và \(Odd(b)\), phải viết:

\[
a=2r+1,\qquad b=2s+1
\]

với \(r,s\in\mathbb Z\). Không được tự dùng cùng một biến \(k\) trong cả hai biểu diễn, vì điều đó sẽ ép \(a=b\), điều giả thiết không cung cấp.

Hai nhân chứng có thể tình cờ bằng nhau, nhưng chứng minh phải cho phép chúng khác nhau.

## 4. Ví dụ 1: tổng của hai số lẻ là số chẵn

**Mệnh đề.** Với mọi \(a,b\in\mathbb Z\), nếu \(a\) và \(b\) lẻ thì \(a+b\) chẵn.

**Chứng minh.** Lấy \(a,b\) là hai số nguyên lẻ bất kỳ. Theo định nghĩa, tồn tại \(r,s\in\mathbb Z\) sao cho:

\[
a=2r+1,
\qquad
b=2s+1.
\]

Khi đó:

\[
\begin{aligned}
a+b
&=(2r+1)+(2s+1)\\
&=2r+2s+2\\
&=2(r+s+1).
\end{aligned}
\]

Vì \(r+s+1\in\mathbb Z\), đặt \(t=r+s+1\). Ta có \(a+b=2t\) với \(t\) nguyên. Theo định nghĩa, \(a+b\) chẵn. \(\square\)

### Vì sao đây là chứng minh tổng quát?

Các biến \(a,b\) không được chọn theo một giá trị cụ thể. Ta chỉ dùng đúng tính nguyên và tính lẻ của chúng. Do đó, mọi cặp số nguyên thỏa giả thiết đều đi qua được cùng chuỗi suy luận.

Bước cuối không chỉ là biến đổi biểu thức: nó đối chiếu kết quả với định nghĩa cần chứng minh.

## 5. Ví dụ 2: bình phương của số lẻ là số lẻ

**Mệnh đề.** Nếu \(n\in\mathbb Z\) lẻ thì \(n^2\) lẻ.

**Chứng minh.** Vì \(n\) lẻ, có \(k\in\mathbb Z\) sao cho \(n=2k+1\). Suy ra:

\[
\begin{aligned}
n^2
&=(2k+1)^2\\
&=4k^2+4k+1\\
&=2(2k^2+2k)+1.
\end{aligned}
\]

Đặt \(m=2k^2+2k\). Vì \(k\in\mathbb Z\), ta có \(m\in\mathbb Z\). Vậy \(n^2=2m+1\), nên \(n^2\) lẻ. \(\square\)

Nhân chứng \(m\) được xây dựng từ nhân chứng \(k\) của giả thiết. Đây là một mẫu thường gặp: khai triển giả thiết tồn tại, tính toán, rồi tạo nhân chứng cho kết luận tồn tại.

Không có bước nào trong chứng minh trên cho phép tự kết luận “nếu \(n^2\) lẻ thì \(n\) lẻ”. Đó là chiều khác của một mệnh đề, cần được chứng minh riêng nếu bài toán yêu cầu.

## 6. Ví dụ 3: kết hợp hai giả thiết chia hết

**Mệnh đề.** Cho \(d,a,b\in\mathbb Z\), \(d\ne0\). Nếu \(d\mid a\) và \(d\mid b\), thì \(d\mid(a+b)\).

**Phân tích mục tiêu.** Theo định nghĩa, cần tìm \(t\in\mathbb Z\) sao cho:

\[
a+b=dt.
\]

**Chứng minh.** Vì \(d\mid a\), có \(r\in\mathbb Z\) sao cho \(a=dr\). Vì \(d\mid b\), có \(s\in\mathbb Z\) sao cho \(b=ds\). Khi đó:

\[
a+b=dr+ds=d(r+s).
\]

Do \(r+s\in\mathbb Z\), biểu thức này cho một nhân chứng nguyên của định nghĩa chia hết. Vậy \(d\mid(a+b)\). \(\square\)

Cùng ý tưởng còn cho:

\[
d\mid(ua+vb)
\qquad\text{với mọi }u,v\in\mathbb Z,
\]

vì:

\[
ua+vb=u(dr)+v(ds)=d(ur+vs),
\]

và \(ur+vs\) nguyên. Đây là một mở rộng trực tiếp của cùng cấu trúc chứng minh, không cần một kỹ thuật mới.

## 7. Ví dụ 4: tổng của hai số hữu tỉ là số hữu tỉ

**Mệnh đề.** Nếu \(r,s\in\mathbb Q\), thì \(r+s\in\mathbb Q\).

**Chứng minh.** Theo định nghĩa số hữu tỉ, có các số nguyên \(a,b,c,d\), với \(b\ne0\) và \(d\ne0\), sao cho:

\[
r=\frac ab,
\qquad
s=\frac cd.
\]

Khi đó:

\[
r+s
=\frac ab+\frac cd
=\frac{ad+bc}{bd}.
\]

Vì các số nguyên đóng với phép cộng và phép nhân, \(ad+bc\in\mathbb Z\) và \(bd\in\mathbb Z\). Hơn nữa, \(b\ne0\) và \(d\ne0\) kéo theo \(bd\ne0\).

Vậy \(r+s\) có biểu diễn bằng một phân số có tử và mẫu nguyên, mẫu khác \(0\). Theo định nghĩa, \(r+s\in\mathbb Q\). \(\square\)

Điều kiện mẫu khác \(0\) là một phần của định nghĩa, nên chứng minh phải kiểm tra nó. Chỉ viết một phân số rồi kết luận “hữu tỉ” sẽ thiếu bước nếu chưa biết mẫu hợp lệ.

## 8. Ví dụ 5: tính bắc cầu của quan hệ bao hàm

**Mệnh đề.** Nếu \(A\subseteq B\) và \(B\subseteq C\), thì \(A\subseteq C\).

**Phân tích mục tiêu.** Muốn chứng minh \(A\subseteq C\), cần chỉ ra rằng mọi phần tử của \(A\) cũng thuộc \(C\).

**Chứng minh.** Xét một đối tượng \(x\) tùy ý và giả sử \(x\in A\). Vì \(A\subseteq B\), suy ra \(x\in B\). Vì \(B\subseteq C\), suy ra \(x\in C\).

Vậy \(x\in A\) kéo theo \(x\in C\) với mọi \(x\). Theo định nghĩa bao hàm, \(A\subseteq C\). \(\square\)

### Vì sao không cần biết các tập có bao nhiêu phần tử?

Lập luận chỉ dùng định nghĩa bao hàm. Nó áp dụng cho tập hữu hạn, tập vô hạn và cả \(A=\varnothing\). Cách viết “xét \(x\) tùy ý và giả sử \(x\in A\)” chứng minh một mệnh đề kéo theo; nó không đòi phải khẳng định trước rằng \(A\) có phần tử.

Không được tự đổi kết luận thành \(A=C\). Bao hàm theo một chiều chưa đủ cho đẳng thức tập hợp; cần thêm \(C\subseteq A\).

## 9. Ví dụ 6: hợp thành hai hàm đơn ánh

**Mệnh đề.** Cho \(f:A\to B\) và \(g:B\to C\). Nếu \(f\) và \(g\) đều đơn ánh, thì \(g\circ f:A\to C\) đơn ánh.

Ở đây:

\[
(g\circ f)(x)=g(f(x)).
\]

**Phân tích mục tiêu.** Theo định nghĩa đơn ánh, cần chứng minh:

\[
\forall x_1,x_2\in A,\quad
(g\circ f)(x_1)=(g\circ f)(x_2)
\Longrightarrow x_1=x_2.
\]

**Chứng minh.** Lấy \(x_1,x_2\in A\) tùy ý và giả sử:

\[
(g\circ f)(x_1)=(g\circ f)(x_2).
\]

Theo định nghĩa hợp thành:

\[
g(f(x_1))=g(f(x_2)).
\]

Vì \(f(x_1),f(x_2)\in B\) và \(g\) đơn ánh, suy ra:

\[
f(x_1)=f(x_2).
\]

Vì \(f\) đơn ánh, suy ra \(x_1=x_2\). Điều phải chứng minh đúng với mọi \(x_1,x_2\in A\), nên \(g\circ f\) đơn ánh. \(\square\)

Mỗi giả thiết có một vị trí sử dụng rõ ràng: tính đơn ánh của \(g\) loại bỏ lớp ngoài, sau đó tính đơn ánh của \(f\) cho đẳng thức đầu vào. Điều kiện miền cũng được kiểm tra trước khi áp dụng tính đơn ánh của \(g\).

## 10. Ví dụ 7: chứng minh một chặn tăng trưởng từ định nghĩa

Một ứng dụng trong khoa học máy tính là chứng minh hàm chi phí có một chặn tiệm cận.

Với các hàm không âm trên số nguyên dương, nói \(T\in O(n)\) nghĩa là tồn tại các hằng số \(c>0\) và \(n_0\ge1\) sao cho:

\[
\forall n\ge n_0,\qquad 0\le T(n)\le cn.
\]

**Mệnh đề.** Nếu \(T(n)=3n+7\) với \(n\) nguyên dương, thì \(T\in O(n)\).

**Phân tích mục tiêu.** Định nghĩa đòi hai nhân chứng \(c,n_0\), sau đó là một bất đẳng thức đúng với mọi \(n\) từ ngưỡng đó trở đi.

**Chứng minh.** Chọn \(c=10\), \(n_0=1\). Với mọi số nguyên \(n\ge1\), ta có \(7\le7n\). Vì thế:

\[
0\le T(n)=3n+7\le3n+7n=10n=cn.
\]

Các hằng số đã chọn thỏa \(c>0\), \(n_0\ge1\), và bất đẳng thức đúng với mọi \(n\ge n_0\). Theo định nghĩa, \(T\in O(n)\). \(\square\)

Không cần tìm hằng số \(c\) nhỏ nhất. Mục tiêu tồn tại chỉ yêu cầu một lựa chọn hợp lệ.

Thứ tự lựa chọn quan trọng: \(c\) và \(n_0\) phải là hằng số dùng được cho mọi \(n\) đủ lớn. Không được chọn \(c\) lại theo từng \(n\) rồi coi đó là chứng minh đúng định nghĩa.

## 11. Từ hợp đồng chương trình đến chứng minh trực tiếp

Xét mã giả làm việc trên số nguyên toán học:

```text
function make_odd(n):
    require n is an integer
    return 2*n + 1
```

Hợp đồng cần chứng minh:

\[
n\in\mathbb Z
\Longrightarrow
\text{giá trị trả về là số nguyên lẻ}.
\]

**Chứng minh.** Lấy đầu vào \(n\in\mathbb Z\) tùy ý. Hàm trả về \(r=2n+1\). Theo tính đóng của số nguyên, \(r\in\mathbb Z\). Hơn nữa, \(r\) có dạng \(2k+1\) với nhân chứng nguyên \(k=n\). Theo định nghĩa, \(r\) lẻ.

Lập luận đi từ tiền điều kiện đến hậu điều kiện:

\[
\{n\in\mathbb Z\}
\quad r:=2n+1\quad
\{r\in\mathbb Z\land Odd(r)\}.
\]

Ký hiệu trên mô tả rằng khi tiền điều kiện đúng, phép gán tạo ra trạng thái thỏa hậu điều kiện. Mô hình ở đây dùng số nguyên toán học; nếu triển khai bằng kiểu số có miền giá trị hữu hạn, hợp đồng cần nêu điều kiện để các phép tính biểu diễn được kết quả dự kiến.

Ví dụ này cho thấy định nghĩa toán học có thể trở thành hậu điều kiện có thể kiểm tra. Với thuật toán có vòng lặp hoặc đệ quy, thường cần thêm bất biến hoặc quy nạp; nhưng từng bước bên trong vẫn sử dụng các suy luận trực tiếp tương tự.

## 12. Cách tìm đường chứng minh khi chưa thấy ngay

### 12.1. Viết lại mục tiêu dưới dạng đủ cụ thể

Thay vì nhìn mục tiêu “biểu thức này chẵn”, hãy viết “cần biểu thức này bằng \(2t\) với \(t\) nguyên”.

Thay vì nhìn mục tiêu “\(A\subseteq C\)”, hãy viết “cần chứng minh \(x\in A\Rightarrow x\in C\) với \(x\) tùy ý”.

Thay vì nhìn mục tiêu “hàm đơn ánh”, hãy viết “giả sử hai đầu ra bằng nhau, cần suy ra hai đầu vào bằng nhau”.

Mỗi lần khai triển như vậy làm lộ kiểu bước tiếp theo cần thực hiện.

### 12.2. Liệt kê những gì giả thiết cho phép lấy ra

Với hai số lẻ, giả thiết cho hai biểu diễn \(2r+1\), \(2s+1\). Với hai quan hệ bao hàm, giả thiết cho hai quy tắc chuyển phần tử từ tập này sang tập kia. Với tính đơn ánh, giả thiết cho phép đi từ đẳng thức đầu ra đến đẳng thức đầu vào.

Khi chưa dùng được một giả thiết, hãy xem công thức hiện tại đã đúng mẫu để áp dụng nó chưa.

### 12.3. Suy nghĩ ngược để tìm ý tưởng, viết xuôi để chứng minh

Có thể tự hỏi “muốn có \(Q\), chỉ cần điều gì?” để tìm một kết quả trung gian. Đây là cách khám phá hướng đi.

Khi trình bày, phải bảo đảm các kết quả trung gian đã thực sự được suy ra từ giả thiết. Không được lấy \(Q\) làm giả thiết rồi suy ra một điều đúng và kết luận \(Q\) đúng.

Ví dụ, muốn chứng minh:

\[
a^2+b^2\ge2ab
\qquad(a,b\in\mathbb R),
\]

ta nhận thấy hiệu hai vế là \((a-b)^2\). Bản chứng minh trực tiếp nên viết:

\[
(a-b)^2\ge0
\Longrightarrow
 a^2-2ab+b^2\ge0
\Longrightarrow
 a^2+b^2\ge2ab.
\]

Điểm bắt đầu là sự kiện đã biết “bình phương của số thực không âm”. Mọi bước sau đưa đến mục tiêu.

## 13. Những lỗi thường gặp và cách sửa

### 13.1. Dùng chính kết luận làm lý do

“Vì \(a+b\) chẵn nên \(a+b=2t\), do đó \(a+b\) chẵn” không chứng minh được gì. Biểu diễn \(2t\) phải được suy ra từ giả thiết ban đầu.

**Cách sửa:** khai triển tính lẻ của \(a,b\), rồi xây dựng \(t\).

### 13.2. Bỏ quên miền của nhân chứng

Viết \(E=2t\) chưa đủ để kết luận \(E\) chẵn nếu chưa biết \(t\in\mathbb Z\). Mọi số thực \(E\) đều có thể viết \(E=2(E/2)\), nhưng điều đó không làm mọi số thực thành số nguyên chẵn.

**Cách sửa:** chỉ ra \(t\) nguyên bằng các giả thiết và tính đóng của số nguyên.

### 13.3. Dùng cùng tên cho hai nhân chứng chưa biết có trùng nhau

Từ “\(a,b\) chẵn”, viết \(a=2k,b=2k\) vô tình thêm giả thiết \(a=b\).

**Cách sửa:** dùng \(a=2r,b=2s\) với hai biến riêng.

### 13.4. Biến đổi đại số thiếu điều kiện

Chia hai vế cho \(a-b\) cần biết \(a-b\ne0\). Nhân bất đẳng thức với một số cần biết dấu của số ấy để xác định giữ hay đổi chiều. Lấy căn bậc hai trong số thực cần kiểm tra biểu thức không âm.

**Cách sửa:** nêu điều kiện trước khi thực hiện phép biến đổi. Nếu điều kiện không được bảo đảm, chọn phép biến đổi khác hoặc xử lý các trường hợp cần thiết.

### 13.5. Chứng minh nhầm chiều

Chứng minh \(P\to Q\) không tự chứng minh \(Q\to P\). Nếu đề bài là \(P\iff Q\), phải chứng minh cả hai chiều, mỗi chiều có giả thiết và mục tiêu riêng.

**Cách sửa:** ghi rõ “giả sử” và “cần chứng minh” cho từng chiều.

### 13.6. Kiểm tra nhiều ví dụ rồi khái quát

Một số lượng hữu hạn ví dụ không đủ cho mệnh đề phổ dụng trên miền vô hạn.

**Cách sửa:** dùng biến tùy ý và chỉ dựa vào những thuộc tính được giả thiết chung bảo đảm.

## 14. Một khung viết chứng minh có thể dùng lại

```text
Mệnh đề: Với mọi đối tượng trong miền D, nếu P thì Q.

Chứng minh:
Lấy các đối tượng tùy ý trong D và giả sử P đúng.
Theo định nghĩa/giả thiết ..., ta có ...
Từ đó suy ra ... vì ...
Đặt nhân chứng ... nếu kết luận yêu cầu tồn tại.
Kiểm tra nhân chứng thuộc đúng miền và thỏa mọi điều kiện.
Kết quả thu được đúng định nghĩa của Q.
Vậy Q đúng dưới giả thiết P. Kết thúc chứng minh.
```

Không cần giữ nguyên khung này trong mọi bài. Khi lập luận ngắn, có thể viết gọn. Tuy nhiên, một bản chứng minh hoàn chỉnh vẫn phải thể hiện được miền, giả thiết, những bước suy ra quan trọng và lý do kết thúc.

## 15. Bài tập tự luyện có lời giải

### Bài 1: Bình phương số chẵn

Chứng minh rằng nếu \(n\in\mathbb Z\) chẵn thì \(n^2\) chẵn.

**Lời giải:** vì \(n\) chẵn, có \(k\in\mathbb Z\) sao cho \(n=2k\). Khi đó \(n^2=4k^2=2(2k^2)\). Vì \(2k^2\in\mathbb Z\), suy ra \(n^2\) chẵn.

### Bài 2: Tổng số chẵn và số lẻ

Chứng minh tổng của một số nguyên chẵn và một số nguyên lẻ là số lẻ.

**Lời giải:** viết \(a=2r\), \(b=2s+1\) với \(r,s\in\mathbb Z\). Khi đó \(a+b=2(r+s)+1\). Vì \(r+s\in\mathbb Z\), tổng là số lẻ.

### Bài 3: Một tổ hợp chia hết

Cho \(d,a,b\in\mathbb Z\), \(d\ne0\), \(d\mid a\), \(d\mid b\). Chứng minh \(d\mid(3a-2b)\).

**Lời giải:** có \(r,s\in\mathbb Z\) sao cho \(a=dr,b=ds\). Suy ra \(3a-2b=d(3r-2s)\). Vì \(3r-2s\) nguyên, kết luận đúng theo định nghĩa chia hết.

### Bài 4: Bao hàm của giao

Chứng minh \(A\cap B\subseteq A\).

**Lời giải:** xét \(x\) tùy ý và giả sử \(x\in A\cap B\). Theo định nghĩa giao, \(x\in A\) và \(x\in B\). Đặc biệt, \(x\in A\). Do đó mọi phần tử của \(A\cap B\) thuộc \(A\), nên \(A\cap B\subseteq A\).

### Bài 5: Tìm lỗi chứng minh

Một bài viết: “Vì \(a,b\) lẻ nên \(a=2k+1,b=2k+1\). Do đó \(a-b=0\), là số chẵn.” Đâu là lỗi, và kết luận “hiệu hai số lẻ là số chẵn” có đúng không?

**Lời giải:** lỗi là dùng cùng một nhân chứng \(k\), làm mất các trường hợp \(a\ne b\). Kết luận vẫn đúng: viết \(a=2r+1,b=2s+1\), suy ra \(a-b=2(r-s)\), trong đó \(r-s\in\mathbb Z\).

### Bài 6: Chứng minh một chặn tuyến tính

Cho \(T(n)=5n+4\) với \(n\ge1\). Dùng định nghĩa để chứng minh \(T\in O(n)\).

**Lời giải:** chọn \(c=9\), \(n_0=1\). Với mọi \(n\ge1\), ta có \(4\le4n\), nên \(0\le T(n)=5n+4\le9n\). Các hằng số thỏa định nghĩa, do đó \(T\in O(n)\).

### Bài 7: Hợp đồng của một phép tính

Với đầu vào nguyên \(n\), hàm trả \(r=4n+2\). Chứng minh kết quả chẵn bằng cách chỉ ra nhân chứng.

**Lời giải:** \(r=2(2n+1)\). Vì \(n\in\mathbb Z\), nhân chứng \(2n+1\) là số nguyên. Do đó \(r\) chẵn trong mô hình số nguyên toán học.

## 16. Điểm cần giữ khi thực hành

Một chứng minh trực tiếp tốt biến giả thiết thành dữ liệu cụ thể, rồi biến dữ liệu ấy thành đúng cấu trúc mà kết luận yêu cầu. Định nghĩa là cầu nối ở cả hai đầu: nó cho biết được phép khai thác gì và cần tạo ra gì.

Khi hoàn thành bài, hãy xác định đối tượng tùy ý đang xét, nhân chứng đã chọn, điều kiện miền và lý do của bước suy ra quan trọng. Nếu các phần này rõ ràng, lập luận thường ngắn, có thể kiểm tra và dễ áp dụng lại cho chứng minh về tập hợp, hàm, đặc tả hoặc tăng trưởng thuật toán.