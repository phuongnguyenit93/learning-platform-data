# Đơn ánh, toàn ánh và song ánh

Khi mô tả một hàm số, chỉ biết mỗi đầu vào cho ra một đầu ra là chưa đủ để hiểu toàn bộ cách hàm liên kết hai tập hợp. Ta còn cần biết hai đầu vào khác nhau có thể cho cùng một đầu ra hay không, mọi phần tử ở tập đích có được nhận tới hay không, và liệu mỗi đầu ra có tương ứng với đúng một đầu vào hay không. Ba câu hỏi này dẫn đến ba tính chất quan trọng: **đơn ánh**, **toàn ánh** và **song ánh**.

Các tính chất này là nền tảng để phân tích hàm số trong toán rời rạc và khoa học máy tính. Chúng giúp xác định phép ánh xạ có giữ được tính phân biệt của dữ liệu, có bao phủ toàn bộ miền đích và có thể đảo ngược hay không. Những ý tưởng đó xuất hiện trong thiết kế mã định danh, chuyển đổi dữ liệu, biểu diễn cấu trúc, chứng minh thuật toán và so sánh kích thước tập hợp.

## 1. Miền xác định, miền đích và tập giá trị

### 1.1. Định nghĩa hàm số

Một hàm \(f:A\rightarrow B\) gán cho mỗi phần tử \(x\in A\) đúng một phần tử \(f(x)\in B\).

- \(A\) là **miền xác định** (domain), chứa các đầu vào được phép.
- \(B\) là **miền đích** (codomain), chứa các giá trị đầu ra được phép theo định nghĩa hàm.
- \(f(x)\) là ảnh của \(x\) qua hàm \(f\).
- **Tập giá trị** (image hoặc range) là tập các đầu ra thực sự đạt được:

\[
f(A)=\{f(x)\mid x\in A\}\subseteq B.
\]

Miền đích và tập giá trị có liên quan nhưng không nhất thiết bằng nhau. Miền đích được chỉ định khi định nghĩa hàm; tập giá trị được xác định từ hành vi thực tế của hàm trên toàn miền xác định.

Ví dụ, xét:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

Miền đích là \(\mathbb{R}\), nhưng tập giá trị là \([0,\infty)\), vì bình phương của số thực không âm và mọi số thực không âm đều là bình phương của một số thực.

Nếu thay miền đích thành \([0,\infty)\), ta có một hàm khác về mặt đặc tả:

\[
g:\mathbb{R}\rightarrow[0,\infty),\qquad g(x)=x^2.
\]

Quy tắc tính không đổi, nhưng tính toàn ánh sẽ thay đổi vì miền đích đã được thu hẹp.

### 1.2. Tính chất phụ thuộc vào cả hai tập

Khi xét đơn ánh, toàn ánh hay song ánh, phải nêu rõ miền xác định và miền đích. Chỉ viết công thức \(f(x)=x^2\) là chưa đủ để kết luận hàm có toàn ánh hay song ánh.

Ví dụ:

- \(f:\mathbb{R}\rightarrow\mathbb{R}\), \(f(x)=x^2\): không đơn ánh và không toàn ánh.
- \(g:\mathbb{R}\rightarrow[0,\infty)\), \(g(x)=x^2\): không đơn ánh nhưng toàn ánh.
- \(h:[0,\infty)\rightarrow[0,\infty)\), \(h(x)=x^2\): vừa đơn ánh vừa toàn ánh, do đó song ánh.

Ba hàm có cùng quy tắc tính nhưng có các miền khác nhau, nên tính chất ánh xạ khác nhau.

## 2. Hàm đơn ánh

### 2.1. Định nghĩa

Hàm \(f:A\rightarrow B\) được gọi là **đơn ánh** (injective, one-to-one) nếu hai đầu vào khác nhau luôn cho hai đầu ra khác nhau.

Định nghĩa bằng ký hiệu:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\rightarrow x_1=x_2.
\]

Một cách viết tương đương:

\[
\forall x_1,x_2\in A,\quad
x_1\ne x_2\rightarrow f(x_1)\ne f(x_2).
\]

Nói cách khác, không có hai phần tử phân biệt trong miền xác định cùng ánh xạ đến một phần tử của miền đích.

### 2.2. Ví dụ về hàm đơn ánh

Xét hàm:

\[
f:\mathbb{Z}\rightarrow\mathbb{Z},\qquad f(x)=3x+2.
\]

Ta chứng minh \(f\) đơn ánh. Lấy \(x_1,x_2\in\mathbb{Z}\) tùy ý và giả sử:

\[
f(x_1)=f(x_2).
\]

Theo định nghĩa hàm:

\[
3x_1+2=3x_2+2.
\]

Trừ 2 ở hai vế rồi chia cho 3:

\[
x_1=x_2.
\]

Vì hai đầu vào được chọn tùy ý, điều kiện đơn ánh được thỏa mãn.

### 2.3. Ví dụ không đơn ánh

Xét:

\[
f:\mathbb{Z}\rightarrow\mathbb{Z},\qquad f(x)=x^2.
\]

Ta có:

\[
f(2)=4,\qquad f(-2)=4,
\]

nhưng \(2\ne-2\). Hai đầu vào khác nhau cho cùng đầu ra, nên \(f\) không đơn ánh.

Để bác bỏ tính đơn ánh, chỉ cần một cặp đầu vào phân biệt có cùng ảnh. Đây là một phản ví dụ đủ để kết luận.

Nếu đổi miền xác định thành số nguyên không âm:

\[
g:\mathbb{N}\rightarrow\mathbb{N},\qquad g(x)=x^2,
\]

thì \(g\) đơn ánh, vì với \(x_1,x_2\in\mathbb{N}\), từ \(x_1^2=x_2^2\) suy ra \(x_1=x_2\) khi cả hai đều không âm.

### 2.4. Cách kiểm tra đơn ánh

Để chứng minh một hàm đơn ánh:

1. Lấy hai đầu vào tùy ý \(x_1,x_2\) trong miền xác định.
2. Giả sử \(f(x_1)=f(x_2)\).
3. Dùng công thức hoặc định nghĩa của hàm để biến đổi.
4. Chứng minh \(x_1=x_2\).

Để chứng minh hàm không đơn ánh, hãy tìm \(x_1\ne x_2\) nhưng \(f(x_1)=f(x_2)\).

Không được chỉ kiểm tra vài đầu vào khác nhau rồi kết luận hàm đơn ánh. Muốn chứng minh, phải lập luận cho hai đầu vào tùy ý.

### 2.5. Ý nghĩa hình dung

Trong một sơ đồ ánh xạ, tính đơn ánh có nghĩa là mỗi phần tử ở miền đích nhận nhiều nhất một mũi tên từ miền xác định. Có thể có phần tử ở miền đích không nhận mũi tên nào; điều đó không vi phạm tính đơn ánh.

Đơn ánh bảo đảm thông tin đầu vào không bị nhập nhằng qua hàm: nếu biết đầu ra và biết đầu ra đó thực sự đến từ một đầu vào, thì không có đầu vào thứ hai khác cũng tạo ra đầu ra ấy.

## 3. Hàm toàn ánh

### 3.1. Định nghĩa

Hàm \(f:A\rightarrow B\) được gọi là **toàn ánh** (surjective, onto) nếu mọi phần tử của miền đích đều là ảnh của ít nhất một phần tử thuộc miền xác định.

\[
\forall y\in B,\quad
\exists x\in A,\quad f(x)=y.
\]

Điều này tương đương với:

\[
f(A)=B.
\]

Khác với đơn ánh, toàn ánh không cấm nhiều đầu vào cùng cho một đầu ra. Nó chỉ yêu cầu không có phần tử nào trong miền đích bị bỏ sót.

### 3.2. Ví dụ về hàm toàn ánh

Xét:

\[
f:\mathbb{R}\rightarrow[0,\infty),\qquad f(x)=x^2.
\]

Để chứng minh toàn ánh, lấy \(y\in[0,\infty)\) tùy ý. Khi đó \(y\geq0\), nên tồn tại căn bậc hai không âm \(\sqrt{y}\in\mathbb{R}\). Chọn:

\[
x=\sqrt{y}.
\]

Ta có:

\[
f(x)=(\sqrt{y})^2=y.
\]

Vậy với mọi \(y\) trong miền đích đều tìm được một \(x\) thuộc miền xác định sao cho \(f(x)=y\). Hàm là toàn ánh.

### 3.3. Ví dụ không toàn ánh

Xét:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

Mọi giá trị đầu ra đều không âm. Chẳng hạn, không tồn tại \(x\in\mathbb{R}\) sao cho:

\[
x^2=-1.
\]

Vì \(-1\in\mathbb{R}\) nhưng không có phần tử nào trong miền xác định ánh xạ tới \(-1\), hàm không toàn ánh lên \(\mathbb{R}\).

### 3.4. Cách kiểm tra toàn ánh

Để chứng minh toàn ánh:

1. Lấy \(y\) tùy ý thuộc miền đích \(B\).
2. Giải phương trình \(f(x)=y\) theo \(x\), hoặc xây dựng trực tiếp một \(x\).
3. Chứng minh giá trị \(x\) tìm được thuộc miền xác định \(A\).
4. Thay lại để xác nhận \(f(x)=y\).

Để chứng minh không toàn ánh, chỉ cần tìm một \(y\in B\) không có tiền ảnh trong \(A\).

Một lỗi thường gặp là tìm được nghiệm của \(f(x)=y\) nhưng nghiệm đó không thuộc miền xác định. Khi đó chưa chứng minh được toàn ánh.

### 3.5. Ý nghĩa hình dung

Trong sơ đồ ánh xạ, tính toàn ánh có nghĩa là mỗi phần tử ở miền đích nhận ít nhất một mũi tên. Một phần tử ở miền đích có thể nhận hai hoặc nhiều mũi tên; trường hợp đó vẫn toàn ánh.

Toàn ánh bảo đảm hàm bao phủ toàn bộ miền đích, nhưng không bảo đảm mỗi đầu ra xác định duy nhất một đầu vào.

## 4. Hàm song ánh

### 4.1. Định nghĩa

Hàm \(f:A\rightarrow B\) là **song ánh** (bijective, one-to-one correspondence) nếu nó vừa đơn ánh vừa toàn ánh.

Có thể viết:

\[
\begin{aligned}
&\forall x_1,x_2\in A,\;
f(x_1)=f(x_2)\rightarrow x_1=x_2,\\
&\forall y\in B,\;\exists x\in A,\;f(x)=y.
\end{aligned}
\]

Song ánh tạo ra sự tương ứng một-một giữa hai tập:

- Mỗi phần tử của \(A\) được ánh xạ tới đúng một phần tử của \(B\), theo định nghĩa hàm.
- Mỗi phần tử của \(B\) được nhận tới bởi ít nhất một phần tử của \(A\), theo tính toàn ánh.
- Không có hai phần tử khác nhau của \(A\) cùng ánh xạ đến một phần tử của \(B\), theo tính đơn ánh.

Kết hợp hai điều kiện cuối, mỗi phần tử của \(B\) có đúng một tiền ảnh trong \(A\).

### 4.2. Ví dụ về hàm song ánh

Xét:

\[
f:\mathbb{Z}\rightarrow\mathbb{Z},\qquad f(x)=x+5.
\]

**Đơn ánh:** nếu \(f(x_1)=f(x_2)\), thì:

\[
x_1+5=x_2+5\Rightarrow x_1=x_2.
\]

**Toàn ánh:** lấy \(y\in\mathbb{Z}\) tùy ý. Chọn \(x=y-5\). Vì \(y\) nguyên nên \(x\) cũng nguyên, và:

\[
f(x)=(y-5)+5=y.
\]

Hàm vừa đơn ánh vừa toàn ánh, nên song ánh.

### 4.3. Ví dụ song ánh giữa hai tập khác nhau

Xét:

\[
f:\mathbb{N}\rightarrow 2\mathbb{N},\qquad f(n)=2n,
\]

với quy ước \(\mathbb{N}=\{0,1,2,\ldots\}\) và \(2\mathbb{N}=\{0,2,4,\ldots\}\).

Hàm đơn ánh vì:

\[
2n_1=2n_2\Rightarrow n_1=n_2.
\]

Hàm toàn ánh lên \(2\mathbb{N}\) vì mọi phần tử \(y\in2\mathbb{N}\) có dạng \(y=2k\) với \(k\in\mathbb{N}\); chọn \(n=k\) thì \(f(n)=y\).

Do đó \(f\) là song ánh. Ví dụ này cho thấy hai tập có thể có cùng lực lượng dù một tập là tập con thực sự của tập kia.

### 4.4. Bảng phân biệt ba tính chất

| Tính chất | Điều kiện trên đầu vào | Điều kiện trên đầu ra |
|---|---|---|
| Đơn ánh | Hai đầu vào khác nhau không có cùng ảnh | Mỗi phần tử miền đích có nhiều nhất một tiền ảnh |
| Toàn ánh | Không yêu cầu đầu vào khác nhau phải có ảnh khác nhau | Mỗi phần tử miền đích có ít nhất một tiền ảnh |
| Song ánh | Đơn ánh và toàn ánh | Mỗi phần tử miền đích có đúng một tiền ảnh |

## 5. So sánh bằng các ví dụ quen thuộc

Các hàm dưới đây giúp thấy rõ tính chất thay đổi theo miền xác định và miền đích:

| Hàm | Đơn ánh? | Toàn ánh? | Giải thích |
|---|---|---|---|
| \(f:\mathbb{R}\rightarrow\mathbb{R}, f(x)=x^2\) | Không | Không | \(f(1)=f(-1)\), và không có ảnh âm |
| \(g:\mathbb{R}\rightarrow[0,\infty), g(x)=x^2\) | Không | Có | Mọi số không âm có căn bậc hai, nhưng hai đầu vào đối nhau cho cùng bình phương |
| \(h:[0,\infty)\rightarrow[0,\infty), h(x)=x^2\) | Có | Có | Hàm tăng nghiêm ngặt trên miền không âm và mọi \(y\geq0\) có \(x=\sqrt y\) |
| \(p:\mathbb{R}\rightarrow(0,\infty), p(x)=e^x\) | Có | Có | Hàm mũ tăng nghiêm ngặt và ảnh là mọi số thực dương |
| \(q:\mathbb{R}\rightarrow\mathbb{R}, q(x)=e^x\) | Có | Không | Không có đầu ra bằng 0 hoặc âm |
| \(r:\mathbb{Z}\rightarrow\{0,1,2\}, r(n)=n\bmod 3\) | Không | Có | Các số nguyên khác nhau có thể cùng số dư, nhưng cả ba số dư đều đạt được |

Ở đây \(n\bmod 3\) là số dư trong tập \(\{0,1,2\}\) khi chia \(n\) cho 3. Với số nguyên âm, quy ước phép lấy số dư phải được xác định nhất quán; các ngôn ngữ lập trình có thể có quy tắc biểu diễn số dư khác nhau.

## 6. Hàm ngược và mối liên hệ với song ánh

### 6.1. Định nghĩa hàm ngược

Với hàm \(f:A\rightarrow B\), một hàm \(g:B\rightarrow A\) được gọi là hàm ngược của \(f\) nếu:

\[
g(f(x))=x\quad\forall x\in A
\]

và

\[
f(g(y))=y\quad\forall y\in B.
\]

Khi đó ta ký hiệu \(g=f^{-1}\).

Hai đẳng thức có ý nghĩa:

- Bắt đầu từ \(x\in A\), áp dụng \(f\) rồi \(f^{-1}\) sẽ quay lại đúng \(x\).
- Bắt đầu từ \(y\in B\), áp dụng \(f^{-1}\) rồi \(f\) sẽ quay lại đúng \(y\).

### 6.2. Hàm có hàm ngược khi và chỉ khi song ánh

Một hàm \(f:A\rightarrow B\) có hàm ngược hai phía \(f^{-1}:B\rightarrow A\) khi và chỉ khi \(f\) là song ánh.

**Chiều thứ nhất: có hàm ngược thì đơn ánh và toàn ánh.**

- Nếu \(f(x_1)=f(x_2)\), áp dụng \(f^{-1}\) vào hai vế:

  \[
  f^{-1}(f(x_1))=f^{-1}(f(x_2)).
  \]

  Suy ra \(x_1=x_2\), nên \(f\) đơn ánh.

- Với mọi \(y\in B\), chọn \(x=f^{-1}(y)\in A\). Khi đó \(f(x)=y\), nên \(f\) toàn ánh.

**Chiều thứ hai: song ánh thì có hàm ngược.**

Vì \(f\) toàn ánh, với mỗi \(y\in B\) có ít nhất một \(x\in A\) sao cho \(f(x)=y\). Vì \(f\) đơn ánh, \(x\) đó là duy nhất. Ta có thể định nghĩa:

\[
f^{-1}(y)=\text{phần tử duy nhất }x\in A
\text{ sao cho }f(x)=y.
\]

Định nghĩa này tạo thành một hàm từ \(B\) đến \(A\), và theo cách xây dựng, nó thỏa hai đẳng thức của hàm ngược.

Vì vậy, song ánh chính là điều kiện để đảo ngược một hàm trên toàn bộ miền đích theo cách xác định duy nhất.

### 6.3. Ví dụ tính hàm ngược

Xét:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=3x-4.
\]

Đặt \(y=3x-4\). Giải theo \(x\):

\[
x=\frac{y+4}{3}.
\]

Vậy:

\[
f^{-1}(y)=\frac{y+4}{3}.
\]

Kiểm tra:

\[
f^{-1}(f(x))
=\frac{(3x-4)+4}{3}=x
\]

và

\[
f(f^{-1}(y))
=3\left(\frac{y+4}{3}\right)-4=y.
\]

### 6.4. Vì sao chỉ đơn ánh hoặc chỉ toàn ánh chưa đủ?

- Nếu hàm đơn ánh nhưng không toàn ánh, một số phần tử của miền đích không có tiền ảnh. Không thể định nghĩa hàm ngược trên toàn bộ \(B\), dù có thể đảo hàm trên tập giá trị \(f(A)\).
- Nếu hàm toàn ánh nhưng không đơn ánh, một đầu ra có thể đến từ nhiều đầu vào. Không thể chọn một đầu vào duy nhất để làm giá trị của hàm ngược mà vẫn thỏa yêu cầu đảo hai phía.

Ví dụ \(f:\mathbb{R}\rightarrow[0,\infty)\), \(f(x)=x^2\) toàn ánh nhưng không đơn ánh. Giá trị 4 có hai tiền ảnh là 2 và \(-2\), nên không có hàm ngược hai phía từ \([0,\infty)\) về \(\mathbb{R}\).

## 7. Tính chất của hợp hàm

Cho hai hàm:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

Hợp hàm \(g\circ f:A\rightarrow C\) được định nghĩa bởi:

\[
(g\circ f)(x)=g(f(x)).
\]

Một số tính chất hữu ích:

- Nếu \(f\) và \(g\) đều đơn ánh thì \(g\circ f\) đơn ánh.
- Nếu \(f\) và \(g\) đều toàn ánh thì \(g\circ f\) toàn ánh.
- Nếu \(g\circ f\) đơn ánh thì \(f\) đơn ánh.
- Nếu \(g\circ f\) toàn ánh thì \(g\) toàn ánh.
- Nếu \(f\) và \(g\) đều song ánh thì \(g\circ f\) song ánh.

### 7.1. Chứng minh hợp của hai hàm đơn ánh là đơn ánh

Giả sử \(f\) và \(g\) đều đơn ánh. Lấy \(x_1,x_2\in A\) và giả sử:

\[
(g\circ f)(x_1)=(g\circ f)(x_2).
\]

Theo định nghĩa hợp hàm:

\[
g(f(x_1))=g(f(x_2)).
\]

Vì \(g\) đơn ánh, suy ra \(f(x_1)=f(x_2)\). Vì \(f\) đơn ánh, suy ra \(x_1=x_2\). Do đó \(g\circ f\) đơn ánh.

### 7.2. Chứng minh hợp của hai hàm toàn ánh là toàn ánh

Giả sử \(f\) và \(g\) đều toàn ánh. Lấy \(z\in C\) tùy ý. Vì \(g\) toàn ánh, tồn tại \(y\in B\) sao cho \(g(y)=z\). Vì \(f\) toàn ánh, tồn tại \(x\in A\) sao cho \(f(x)=y\). Khi đó:

\[
(g\circ f)(x)=g(f(x))=g(y)=z.
\]

Vậy mọi \(z\in C\) đều có tiền ảnh trong \(A\), nên \(g\circ f\) toàn ánh.

Không nên suy ngược các tính chất này một cách tùy tiện. Chẳng hạn, \(g\circ f\) đơn ánh không buộc \(g\) đơn ánh trên toàn bộ \(B\), vì một số phần tử của \(B\) có thể không thuộc tập giá trị của \(f\).

## 8. Ánh xạ giữa các tập hữu hạn

Với hai tập hữu hạn \(A,B\), ký hiệu \(|A|\) và \(|B|\) là số phần tử của chúng.

### 8.1. Đơn ánh và kích thước tập

Nếu tồn tại một đơn ánh \(f:A\rightarrow B\), thì:

\[
|A|\leq|B|.
\]

Lý do là mỗi phần tử của \(A\) cần một ảnh riêng biệt trong \(B\), nên \(B\) phải có ít nhất số phần tử bằng \(A\).

### 8.2. Toàn ánh và kích thước tập

Nếu tồn tại một toàn ánh \(f:A\rightarrow B\), thì:

\[
|A|\geq|B|.
\]

Mọi phần tử của \(B\) phải được nhận tới bởi ít nhất một phần tử của \(A\). Một số phần tử của \(A\) có thể cùng ánh xạ đến một phần tử của \(B\), nên \(A\) không thể ít phần tử hơn \(B\).

### 8.3. Khi hai tập hữu hạn có cùng số phần tử

Nếu \(A,B\) hữu hạn và \(|A|=|B|\), thì với mọi hàm \(f:A\rightarrow B\):

- \(f\) đơn ánh khi và chỉ khi \(f\) toàn ánh.
- Nếu một trong hai tính chất đúng thì hàm song ánh.

Đây là tính chất đặc trưng của tập hữu hạn. Với tập vô hạn, một hàm có thể đơn ánh mà không toàn ánh ngay cả khi hai tập có cùng lực lượng.

### 8.4. Ví dụ

Cho:

\[
A=\{a,b,c\},\qquad B=\{1,2,3\}.
\]

Ánh xạ:

\[
f(a)=1,\quad f(b)=2,\quad f(c)=3
\]

là song ánh vì mỗi phần tử của \(B\) được nhận tới đúng một lần.

Nếu thay bằng:

\[
g(a)=1,\quad g(b)=1,\quad g(c)=2,
\]

thì \(g\) không đơn ánh vì \(a,b\) cùng có ảnh 1; đồng thời không toàn ánh vì phần tử 3 của \(B\) không có tiền ảnh.

## 9. Ứng dụng trong khoa học máy tính

### 9.1. Mã định danh và tính duy nhất

Một hệ thống có thể ánh xạ mỗi đối tượng sang một mã định danh. Nếu yêu cầu hai đối tượng khác nhau không được có cùng mã, phép ánh xạ cần có tính đơn ánh trên tập đối tượng đang xét.

Ví dụ, ánh xạ từ mã nhân viên sang hồ sơ nhân viên cần bảo đảm không có hai nhân viên khác nhau dùng cùng một mã. Nếu dùng hàm băm, va chạm có thể xảy ra; do đó hàm băm nói chung không phải là ánh xạ đơn ánh trên toàn bộ miền đầu vào.

### 9.2. Bao phủ toàn bộ miền đích

Một API chuyển đổi dữ liệu có thể được đặc tả là toàn ánh nếu mọi giá trị hợp lệ ở miền đích đều có thể được tạo ra từ ít nhất một đầu vào hợp lệ.

Ví dụ, khi ánh xạ các trạng thái nội bộ sang tập trạng thái công khai, nếu một trạng thái công khai được định nghĩa nhưng không có trạng thái nội bộ nào ánh xạ tới, phép ánh xạ không toàn ánh lên tập trạng thái công khai đó.

### 9.3. Chuyển đổi có thể đảo ngược

Khi mã hóa và giải mã được yêu cầu khôi phục chính xác dữ liệu, ta thường cần một song ánh giữa các trạng thái hợp lệ của hai biểu diễn.

Nếu hai đầu vào khác nhau bị nhập thành cùng một mã, quá trình giải mã không thể biết đầu vào ban đầu là gì. Nếu một mã đích không thể được tạo ra, phép giải mã cũng không thể nhận mọi mã thuộc miền đích. Song ánh loại bỏ cả hai vấn đề trên trong phạm vi miền đã xác định.

Trong thiết kế thực tế, cần xác định rõ miền dữ liệu hợp lệ, quy tắc chuẩn hóa và cách xử lý dữ liệu ngoài miền trước khi kết luận một chuyển đổi là song ánh.

### 9.4. Đánh chỉ số và cấu trúc dữ liệu

Một mảng có \(n\) vị trí có thể được xem là ánh xạ từ tập chỉ số \(\{0,1,\ldots,n-1\}\) đến các ô nhớ hoặc phần tử được lưu. Nếu mỗi chỉ số tương ứng đúng một ô và mỗi ô trong phạm vi được xét có đúng một chỉ số, phép ánh xạ chỉ số – vị trí là song ánh.

Khi thiết kế bảng tra cứu hoặc cấu trúc lưu trữ, việc xác định ánh xạ có đơn ánh, toàn ánh hay song ánh giúp phát hiện:

- Hai khóa có thể trỏ đến cùng một bản ghi hay không.
- Có bản ghi nào không thể được truy cập qua khóa hay không.
- Có thể khôi phục duy nhất khóa từ bản ghi hay không.

### 9.5. Kiểm thử theo tính chất

Thay vì chỉ kiểm tra vài đầu vào cụ thể, có thể xây dựng kiểm thử dựa trên tính chất:

- Với đơn ánh: sinh hai đầu vào khác nhau và kiểm tra ảnh của chúng khác nhau.
- Với toàn ánh: chọn các giá trị thuộc miền đích và tìm đầu vào tương ứng.
- Với song ánh: kiểm tra cả hai hướng, đồng thời kiểm tra hai phép hợp với hàm ngược trả về đầu vào ban đầu.

Kiểm thử hữu hạn giúp tìm lỗi, nhưng không thay thế chứng minh tổng quát nếu miền đầu vào vô hạn hoặc quá lớn.

## 10. Quy trình giải bài toán về đơn ánh, toàn ánh và song ánh

Khi gặp một bài toán, có thể làm theo trình tự:

1. **Ghi đầy đủ hàm:** nêu \(f:A\rightarrow B\), công thức và điều kiện miền.
2. **Xác định tập giá trị:** tìm hoặc mô tả \(f(A)\) để so sánh với \(B\).
3. **Kiểm tra đơn ánh:** giả sử hai ảnh bằng nhau và chứng minh hai đầu vào bằng nhau.
4. **Kiểm tra toàn ánh:** lấy đầu ra tùy ý trong \(B\), giải \(f(x)=y\) và kiểm tra nghiệm thuộc \(A\).
5. **Kết luận song ánh:** chỉ kết luận khi cả hai tính chất đều được chứng minh.
6. **Nếu cần hàm ngược:** giải \(y=f(x)\) theo \(x\), xác định miền và miền đích của hàm ngược, rồi kiểm tra hai phép hợp.

Với bài toán hữu hạn, có thể lập bảng ánh xạ để phát hiện đầu vào trùng ảnh hoặc đầu ra chưa được nhận tới. Với bài toán tổng quát, cần dùng định nghĩa và chứng minh cho mọi phần tử trong miền.

## 11. Những lỗi thường gặp

- **Không nêu miền đích:** tính toàn ánh không thể được xác định nếu chưa biết tập nào cần được bao phủ.
- **Nhầm miền đích với tập giá trị:** tập giá trị là các đầu ra thực sự đạt được và luôn là tập con của miền đích.
- **Nhầm đơn ánh với toàn ánh:** đơn ánh nói về việc các đầu vào có bị trùng ảnh không; toàn ánh nói về việc miền đích có bị bỏ sót không.
- **Chỉ kiểm tra vài cặp đầu vào:** điều đó không chứng minh đơn ánh trên toàn miền.
- **Tìm nghiệm ngoài miền xác định:** nghiệm của \(f(x)=y\) phải thuộc \(A\) mới chứng minh được \(y\) có tiền ảnh hợp lệ.
- **Nhầm tồn tại với duy nhất:** toàn ánh chỉ yêu cầu ít nhất một tiền ảnh; tính đơn ánh mới bảo đảm không có hai tiền ảnh khác nhau.
- **Kết luận có hàm ngược khi chỉ đơn ánh:** hàm đơn ánh nhưng không toàn ánh không có hàm ngược trên toàn bộ miền đích.
- **Quên kiểm tra cả hai phép hợp:** hàm ngược hai phía phải khôi phục được cả đầu vào lẫn đầu ra trong đúng miền.
- **Suy luận từ tập hữu hạn sang tập vô hạn:** tính chất “đơn ánh tương đương toàn ánh” khi hai tập có cùng kích thước hữu hạn không áp dụng chung cho tập vô hạn.

## 12. Tự kiểm tra

1. Phân biệt miền xác định, miền đích và tập giá trị của một hàm.
2. Viết định nghĩa đơn ánh bằng ký hiệu lượng từ.
3. Muốn bác bỏ tính đơn ánh, cần tìm loại phản ví dụ nào?
4. Viết định nghĩa toàn ánh bằng ký hiệu lượng từ.
5. Vì sao \(f:\mathbb{R}\rightarrow\mathbb{R}\), \(f(x)=x^2\) không toàn ánh?
6. Một hàm song ánh có bao nhiêu tiền ảnh cho mỗi phần tử của miền đích?
7. Nêu điều kiện cần và đủ để một hàm có hàm ngược hai phía.
8. Nếu có một đơn ánh \(A\rightarrow B\) giữa hai tập hữu hạn, quan hệ giữa \(|A|\) và \(|B|\) là gì?
9. Vì sao hàm băm nói chung không phải là đơn ánh trên toàn bộ miền đầu vào?

**Gợi ý trả lời:**

1. Miền xác định chứa đầu vào; miền đích là tập đầu ra được khai báo; tập giá trị gồm các đầu ra thực sự đạt được.
2. \(\forall x_1,x_2\in A,\;f(x_1)=f(x_2)\rightarrow x_1=x_2\).
3. Hai đầu vào phân biệt \(x_1\ne x_2\) nhưng có cùng ảnh.
4. \(\forall y\in B,\;\exists x\in A,\;f(x)=y\).
5. Vì các số thực âm, chẳng hạn \(-1\), không có tiền ảnh qua phép bình phương.
6. Đúng một tiền ảnh.
7. Hàm phải song ánh, tức vừa đơn ánh vừa toàn ánh.
8. \(|A|\leq|B|\).
9. Miền đầu vào thường lớn hơn miền mã đầu ra hữu hạn, nên có thể có nhiều đầu vào cùng mã băm.

## 13. Kết nối với các chủ đề tiếp theo

Đơn ánh, toàn ánh và song ánh cung cấp ba cách nhìn bổ sung về một hàm: giữ sự phân biệt của đầu vào, bao phủ miền đích và tạo tương ứng một-một. Chúng giúp xác định tập giá trị, chứng minh sự tồn tại và duy nhất của tiền ảnh, cũng như xác lập điều kiện để một hàm có thể đảo ngược.

Trong khoa học máy tính, các tính chất này hỗ trợ thiết kế mã định danh, chuyển đổi dữ liệu, ánh xạ chỉ số, kiểm tra tính đầy đủ của API và chứng minh tính đúng đắn của phép mã hóa. Khi phân tích một hàm, hãy luôn nêu rõ miền xác định và miền đích trước khi kết luận về đơn ánh, toàn ánh hoặc song ánh.
