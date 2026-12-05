# Nửa nhóm, monoid và phần tử đơn vị

Trong nhiều bài toán, ta cần kết hợp nhiều giá trị bằng cùng một phép toán: cộng các số, nối các chuỗi, ghép các danh sách, nhân ma trận hoặc hợp các tập hợp. Khi cách kết hợp có tính kết hợp, ta có thể thay đổi cách đặt dấu ngoặc mà không làm đổi kết quả. Nếu phép toán còn có một giá trị trung hòa để kết hợp với giá trị nào cũng giữ nguyên giá trị đó, cấu trúc thu được được gọi là **monoid**. Nếu chỉ có tính kết hợp mà chưa yêu cầu phần tử trung hòa, ta có **nửa nhóm**.

Nửa nhóm và monoid là những cấu trúc đại số cơ bản. Chúng giúp mô tả chính xác các phép kết hợp dữ liệu, là nền tảng cho phép gộp kết quả, xử lý song song, phép nối chuỗi, phép hợp tập hợp, phép hợp thành hàm và nhiều cấu trúc trong khoa học máy tính.

## 1. Phép toán hai ngôi và tính đóng

### 1.1. Phép toán hai ngôi

Cho một tập \(S\). Một **phép toán hai ngôi** trên \(S\) là một hàm:

\[
\star:S\times S\rightarrow S.
\]

Với mỗi cặp phần tử \(a,b\in S\), phép toán gán đúng một phần tử \(a\star b\in S\).

Ví dụ:

- Phép cộng trên số nguyên: \(+:\mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}\).
- Phép nhân trên số thực: \(\cdot:\mathbb{R}\times\mathbb{R}\rightarrow\mathbb{R}\).
- Phép nối chuỗi trên tập các chuỗi: \(\mathbin{\|}:S\times S\rightarrow S\).
- Phép hợp trên tập lũy thừa: \(\cup:\mathcal{P}(U)\times\mathcal{P}(U)\rightarrow\mathcal{P}(U)\).

Một phép toán hai ngôi phải xác định kết quả cho mọi cặp đầu vào trong miền đã chọn, và kết quả phải nằm lại trong chính tập đó.

### 1.2. Tính đóng

Một tập \(S\) **đóng dưới** phép toán \(\star\) nếu:

\[
\forall a,b\in S,\quad a\star b\in S.
\]

Ví dụ:

- Số nguyên đóng dưới phép cộng vì tổng của hai số nguyên luôn là số nguyên.
- Số nguyên không đóng dưới phép chia thông thường, vì \(1/2\notin\mathbb{Z}\).
- Chuỗi hữu hạn trên bảng chữ cái \(\Sigma\) đóng dưới phép nối vì nối hai chuỗi hữu hạn vẫn tạo ra chuỗi hữu hạn.

Tính đóng là điều kiện cần để \(\star\) thực sự là phép toán hai ngôi trên \(S\). Nếu kết quả có thể nằm ngoài \(S\), ta phải đổi tập nền hoặc đổi phép toán.

### 1.3. Phép toán có thể có nhiều tính chất khác nhau

Một phép toán có thể có hoặc không có các tính chất:

- **Giao hoán:** \(a\star b=b\star a\).
- **Kết hợp:** \((a\star b)\star c=a\star(b\star c)\).
- **Có phần tử đơn vị:** tồn tại \(e\) sao cho \(e\star a=a\star e=a\).
- **Có phần tử hấp thụ:** tồn tại \(z\) sao cho \(z\star a=a\star z=z\).
- **Lũy đẳng:** \(a\star a=a\).

Các tính chất này độc lập ở mức độ đáng kể. Chẳng hạn, phép nhân ma trận vuông có tính kết hợp và phần tử đơn vị nhưng nói chung không giao hoán. Phép nối chuỗi có tính kết hợp nhưng không giao hoán.

## 2. Tính kết hợp

### 2.1. Định nghĩa

Phép toán hai ngôi \(\star\) trên \(S\) có tính **kết hợp** (associative) nếu với mọi \(a,b,c\in S\):

\[
\boxed{(a\star b)\star c=a\star(b\star c).}
\]

Tính kết hợp cho phép thay đổi vị trí đặt dấu ngoặc khi kết hợp nhiều phần tử mà vẫn giữ nguyên thứ tự các phần tử.

Ví dụ với phép cộng:

\[
(2+3)+4=2+(3+4)=9.
\]

Ví dụ với phép nhân:

\[
(2\cdot3)\cdot4=2\cdot(3\cdot4)=24.
\]

### 2.2. Tính kết hợp khác tính giao hoán

Tính kết hợp thay đổi cách đặt dấu ngoặc, còn tính giao hoán thay đổi thứ tự toán hạng.

Với phép nối chuỗi:

\[
(\text{"ab"}\mathbin{\|}\text{"c"})\mathbin{\|}\text{"d"}
=\text{"ab"}\mathbin{\|}(\text{"c"}\mathbin{\|}\text{"d"})
=\text{"abcd"}.
\]

Phép nối chuỗi có tính kết hợp, nhưng không giao hoán:

\[
\text{"ab"}\mathbin{\|}\text{"cd"}
\ne
\text{"cd"}\mathbin{\|}\text{"ab"}.
\]

Vì vậy, kết hợp cho phép đổi cách nhóm nhưng không cho phép tùy ý hoán đổi thứ tự.

### 2.3. Ví dụ phép toán không kết hợp

Phép trừ trên số nguyên không có tính kết hợp:

\[
(8-3)-2=3,
\]

trong khi:

\[
8-(3-2)=7.
\]

Hai cách đặt ngoặc cho kết quả khác nhau, nên phép trừ không kết hợp.

Phép chia cũng không kết hợp. Vì vậy, khi đánh giá biểu thức có phép trừ hoặc phép chia, thứ tự thực hiện và dấu ngoặc có ý nghĩa quan trọng.

### 2.4. Vì sao tính kết hợp hữu ích?

Nếu một phép toán kết hợp, ta có thể chia một dãy thành các nhóm, tính kết quả từng nhóm rồi kết hợp các kết quả nhóm. Ví dụ:

\[
(((a\star b)\star c)\star d)
=(a\star b)\star(c\star d).
\]

Điều này hỗ trợ:

- Gộp dữ liệu từ nhiều phần.
- Tính tổng theo từng lô.
- Chia công việc thành các tác vụ song song.
- Xây dựng cây biểu thức hoặc cây giảm (reduction tree).

Nếu phép toán không kết hợp, việc thay đổi cách nhóm có thể làm đổi kết quả, do đó một phép tối ưu gộp nhóm có thể làm sai chương trình.

## 3. Nửa nhóm

### 3.1. Định nghĩa

Một **nửa nhóm** (semigroup) là một tập hợp không rỗng \(S\) cùng một phép toán hai ngôi \(\star\) trên \(S\), thỏa mãn tính kết hợp:

\[
\forall a,b,c\in S,\quad
(a\star b)\star c=a\star(b\star c).
\]

Ta thường ký hiệu cấu trúc này là \((S,\star)\).

Nửa nhóm chỉ yêu cầu:

1. Phép toán có kết quả xác định với mọi cặp phần tử.
2. Kết quả vẫn thuộc \(S\).
3. Phép toán có tính kết hợp.

Nửa nhóm không bắt buộc có phần tử đơn vị, không bắt buộc giao hoán và cũng không bắt buộc có phép nghịch đảo.

### 3.2. Ví dụ nửa nhóm

**Số nguyên dương với phép cộng**

\[
(\mathbb{N}^{+},+),\qquad
\mathbb{N}^{+}=\{1,2,3,\ldots\}.
\]

Tổng hai số nguyên dương vẫn là số nguyên dương và phép cộng có tính kết hợp. Tuy nhiên, phần tử đơn vị cộng phải là 0, mà \(0\notin\mathbb{N}^{+}\). Vì vậy cấu trúc này là nửa nhóm nhưng không phải monoid.

**Chuỗi không rỗng với phép nối**

Gọi \(\Sigma^{+}\) là tập các chuỗi không rỗng trên bảng chữ cái không rỗng \(\Sigma\). Phép nối hai chuỗi không rỗng tạo ra chuỗi không rỗng và có tính kết hợp. Chuỗi rỗng không nằm trong \(\Sigma^{+}\), nên cấu trúc không có phần tử đơn vị.

**Ma trận vuông**

Tập tất cả ma trận vuông cấp \(n\geq1\) trên một trường, với phép nhân ma trận, tạo thành nửa nhóm vì phép nhân đóng và có tính kết hợp. Thực tế cấu trúc này còn có ma trận đơn vị, nên là monoid.

### 3.3. Ví dụ không phải nửa nhóm

Tập số nguyên với phép trừ không tạo thành nửa nhóm vì phép trừ không kết hợp.

Tập số nguyên với phép chia cũng không tạo thành nửa nhóm: ngoài việc phép chia không kết hợp, phép chia cho 0 còn không xác định.

Khi kiểm tra một cấu trúc có phải nửa nhóm hay không, cần kiểm tra cả tính đóng lẫn tính kết hợp. Chỉ có một trong hai điều kiện là chưa đủ.

## 4. Phần tử đơn vị

### 4.1. Định nghĩa phần tử đơn vị hai phía

Cho phép toán hai ngôi \(\star\) trên tập \(S\). Phần tử \(e\in S\) được gọi là **phần tử đơn vị** (identity element, neutral element) nếu:

\[
\boxed{\forall a\in S,\quad
e\star a=a\star e=a.}
\]

Điều này gồm cả hai điều kiện:

- Đơn vị trái: \(e\star a=a\).
- Đơn vị phải: \(a\star e=a\).

Một phần tử chỉ thỏa một trong hai điều kiện chưa đủ để là phần tử đơn vị theo định nghĩa monoid thông dụng.

### 4.2. Ví dụ phần tử đơn vị

| Tập và phép toán | Phần tử đơn vị \(e\) | Lý do |
|---|---|---|
| \((\mathbb{Z},+)\) | \(0\) | \(0+a=a+0=a\) |
| \((\mathbb{Z},\cdot)\) | \(1\) | \(1\cdot a=a\cdot1=a\) |
| \((\Sigma^*,\mathbin{\|})\) | \(\varepsilon\) | Nối chuỗi rỗng không đổi chuỗi |
| \((\mathcal{P}(U),\cup)\) | \(\varnothing\) | \(A\cup\varnothing=\varnothing\cup A=A\) |
| \((\mathcal{P}(U),\cap)\) | \(U\) | \(A\cap U=U\cap A=A\) |
| Hàm \(A\rightarrow A\) với phép hợp thành | \(\operatorname{id}_A\) | Hợp thành với hàm đồng nhất giữ nguyên hàm |
| Ma trận vuông cấp \(n\) với phép nhân | \(I_n\) | \(I_nA=AI_n=A\) |

Ở đây \(\Sigma^*\) là tập mọi chuỗi hữu hạn, kể cả chuỗi rỗng \(\varepsilon\).

### 4.3. Phần tử đơn vị là duy nhất

Nếu phép toán có một phần tử đơn vị thì phần tử đó là duy nhất.

**Chứng minh.** Giả sử \(e\) và \(e'\) đều là phần tử đơn vị. Vì \(e\) là đơn vị trái và \(e'\) là đơn vị phải:

\[
e\star e'=e'.
\]

Mặt khác, vì \(e'\) là đơn vị trái và \(e\) là đơn vị phải:

\[
e\star e'=e.
\]

Suy ra:

\[
e=e'.
\]

Vậy phần tử đơn vị, nếu tồn tại, là duy nhất.

### 4.4. Phần tử đơn vị trái và phải

Một cấu trúc có thể có phần tử đơn vị trái hoặc phải mà không có đơn vị hai phía.

Ví dụ, trên tập \(S=\{a,b\}\), định nghĩa:

\[
x\star y=x.
\]

Với mọi \(x\in S\), ta có \(x\star e=x\) với bất kỳ \(e\in S\), nên mọi phần tử đều là đơn vị phải. Nhưng \(e\star x=e\), không bằng \(x\) với mọi \(x\), nên không có đơn vị trái nếu \(S\) có nhiều hơn một phần tử.

Điều này giải thích vì sao định nghĩa monoid yêu cầu phần tử đơn vị hai phía.

### 4.5. Phần tử đơn vị khác phần tử hấp thụ

Phần tử đơn vị giữ nguyên phần tử còn lại:

\[
e\star a=a\star e=a.
\]

Phần tử hấp thụ (absorbing element) làm kết quả luôn bằng chính nó:

\[
z\star a=a\star z=z.
\]

Ví dụ trong phép nhân số nguyên:

- \(1\) là phần tử đơn vị.
- \(0\) là phần tử hấp thụ.

Hai vai trò này khác nhau. Với tập số nguyên, \(0\ne1\).

## 5. Monoid

### 5.1. Định nghĩa

Một **monoid** là một tập hợp không rỗng \(M\), một phép toán hai ngôi \(\star\) trên \(M\), thỏa mãn:

1. **Tính đóng:** \(a\star b\in M\) với mọi \(a,b\in M\).
2. **Tính kết hợp:** \((a\star b)\star c=a\star(b\star c)\) với mọi \(a,b,c\in M\).
3. **Có phần tử đơn vị:** tồn tại \(e\in M\) sao cho \(e\star a=a\star e=a\) với mọi \(a\in M\).

Ta ký hiệu monoid là \((M,\star,e)\), trong đó \(e\) là phần tử đơn vị duy nhất.

Mọi monoid đều là nửa nhóm. Một nửa nhóm có phần tử đơn vị hai phía là monoid.

### 5.2. Ví dụ monoid số học

**Số tự nhiên không âm với phép cộng**

\[
(\mathbb{N}_0,+,0),\qquad
\mathbb{N}_0=\{0,1,2,\ldots\}.
\]

Phép cộng đóng và kết hợp; 0 là phần tử đơn vị. Vì vậy đây là monoid.

**Số nguyên với phép nhân**

\[
(\mathbb{Z},\cdot,1).
\]

Phép nhân đóng và kết hợp; 1 là phần tử đơn vị. Số 0 là phần tử hấp thụ nhưng không phải đơn vị.

### 5.3. Monoid chuỗi

Cho bảng chữ cái \(\Sigma\). Tập \(\Sigma^*\) gồm tất cả chuỗi hữu hạn trên \(\Sigma\), kể cả chuỗi rỗng \(\varepsilon\).

Với phép nối chuỗi:

\[
(xy)z=x(yz)
\]

và:

\[
\varepsilon x=x\varepsilon=x.
\]

Do đó:

\[
(\Sigma^*,\mathbin{\|},\varepsilon)
\]

là monoid.

Ví dụ:

\[
(\text{"ab"}\mathbin{\|}\text{"c"})\mathbin{\|}\varepsilon
=\text{"abc"}.
\]

Monoid chuỗi được dùng trong xử lý văn bản, trình biên dịch, giao thức và xây dựng thông điệp.

### 5.4. Monoid hàm

Cho tập \(A\), xét tập tất cả hàm từ \(A\) đến chính nó:

\[
\operatorname{End}(A)=\{f\mid f:A\rightarrow A\}.
\]

Phép toán là hợp thành hàm:

\[
(f\circ g)(x)=f(g(x)).
\]

Hợp thành hàm có tính kết hợp:

\[
(f\circ g)\circ h=f\circ(g\circ h).
\]

Hàm đồng nhất:

\[
\operatorname{id}_A(x)=x
\]

là phần tử đơn vị vì:

\[
\operatorname{id}_A\circ f
=f\circ\operatorname{id}_A=f.
\]

Vì vậy \((\operatorname{End}(A),\circ,\operatorname{id}_A)\) là monoid. Hợp thành hàm nói chung không giao hoán.

### 5.5. Monoid ma trận

Tập các ma trận vuông cấp \(n\) trên một trường tạo thành monoid dưới phép nhân ma trận:

\[
(M_n(F),\cdot,I_n).
\]

Phép nhân ma trận có tính kết hợp và ma trận đơn vị \(I_n\) thỏa:

\[
I_nA=AI_n=A.
\]

Với \(n\geq2\), phép nhân ma trận nói chung không giao hoán: có thể có \(AB\ne BA\). Monoid không yêu cầu tính giao hoán.

## 6. So sánh nửa nhóm và monoid

| Đặc điểm | Nửa nhóm | Monoid |
|---|---|---|
| Tập nền | Không rỗng | Không rỗng |
| Phép toán hai ngôi và tính đóng | Có | Có |
| Tính kết hợp | Bắt buộc | Bắt buộc |
| Phần tử đơn vị hai phía | Không bắt buộc | Bắt buộc |
| Tính giao hoán | Không bắt buộc | Không bắt buộc |
| Phần tử nghịch đảo cho mọi phần tử | Không bắt buộc | Không bắt buộc |

Ví dụ:

- \((\mathbb{N}^{+},+)\) là nửa nhóm không có đơn vị trong tập.
- \((\mathbb{N}_0,+,0)\) là monoid.
- \((\Sigma^+,\mathbin{\|})\) là nửa nhóm.
- \((\Sigma^*,\mathbin{\|},\varepsilon)\) là monoid.

Việc thêm phần tử đơn vị vào tập nền có thể biến một nửa nhóm thành monoid mà vẫn giữ nguyên phép kết hợp ban đầu trên các phần tử cũ.

## 7. Lũy thừa trong nửa nhóm và monoid

### 7.1. Lũy thừa trong nửa nhóm

Với phần tử \(a\) của nửa nhóm, định nghĩa các lũy thừa dương:

\[
a^1=a,\qquad a^{n+1}=a^n\star a.
\]

Nhờ tính kết hợp, ta có:

\[
a^m\star a^n=a^{m+n}
\]

với \(m,n\) là các số nguyên dương.

Ký hiệu này không nhất thiết là phép nhân số học. Nó biểu diễn việc kết hợp \(a\) với chính nó nhiều lần bằng phép toán \(\star\).

### 7.2. Lũy thừa trong monoid

Trong monoid, ta có thêm lũy thừa bậc 0:

\[
a^0=e.
\]

Do \(e\) là phần tử đơn vị:

\[
a^0\star a=a\star a^0=a.
\]

Với \(m,n\in\mathbb{N}_0\):

\[
a^m\star a^n=a^{m+n}.
\]

Phần tử đơn vị giúp định nghĩa kết quả cho trường hợp không có lần kết hợp nào.

### 7.3. Tích rỗng

Trong một monoid, tích của một dãy không có phần tử được định nghĩa là phần tử đơn vị:

\[
\prod_{i\in\varnothing}a_i=e.
\]

Ví dụ:

- Tổng rỗng bằng 0 trong monoid cộng.
- Tích rỗng bằng 1 trong monoid nhân.
- Nối một danh sách chuỗi rỗng cho ra chuỗi rỗng.
- Hợp của một họ tập rỗng bằng tập rỗng.

Quy ước này làm cho các công thức và thuật toán gộp dữ liệu hoạt động thống nhất cả khi đầu vào rỗng.

## 8. Tính chất không được mặc định có trong monoid

Monoid có cấu trúc cơ bản nhưng không tự động có mọi tính chất đại số khác.

### 8.1. Không nhất thiết giao hoán

Một monoid không nhất thiết thỏa:

\[
a\star b=b\star a.
\]

Ví dụ nối chuỗi và nhân ma trận đều có thể không giao hoán. Nếu thứ tự dữ liệu có ý nghĩa, không được đảo thứ tự khi gộp.

### 8.2. Không nhất thiết có phần tử nghịch đảo

Phần tử \(b\) là nghịch đảo hai phía của \(a\) nếu:

\[
a\star b=b\star a=e.
\]

Monoid không yêu cầu mọi phần tử đều có nghịch đảo. Chẳng hạn, trong monoid số nguyên với phép nhân, số 2 không có nghịch đảo thuộc \(\mathbb{Z}\).

Một cấu trúc đại số có phép toán kết hợp, phần tử đơn vị và mọi phần tử đều có nghịch đảo hai phía được gọi là **nhóm** (group). Nhóm là một cấu trúc mạnh hơn monoid.

### 8.3. Không nhất thiết có tính khử

Tính khử trái có dạng:

\[
a\star b=a\star c\Rightarrow b=c.
\]

Tính khử phải có dạng:

\[
b\star a=c\star a\Rightarrow b=c.
\]

Monoid không bắt buộc có tính khử. Trong monoid số nguyên với phép nhân:

\[
0\cdot2=0\cdot3,
\]

nhưng \(2\ne3\). Vì vậy không thể khử thừa số 0.

### 8.4. Không nhất thiết lũy đẳng

Phép toán có tính lũy đẳng nếu:

\[
a\star a=a
\]

với mọi \(a\). Phép hợp tập hợp và phép giao tập hợp có tính lũy đẳng:

\[
A\cup A=A,\qquad A\cap A=A.
\]

Phép cộng số nguyên nói chung không lũy đẳng, vì \(a+a\ne a\) khi \(a\ne0\).

## 9. Nửa nhóm con và monoid con

### 9.1. Nửa nhóm con

Một tập con không rỗng \(T\subseteq S\) là **nửa nhóm con** nếu nó đóng dưới phép toán của \(S\):

\[
\forall a,b\in T,\quad a\star b\in T.
\]

Tính kết hợp được kế thừa từ nửa nhóm \(S\), nên không cần chứng minh lại nếu phép toán trên \(T\) chính là phép toán bị giới hạn từ \(S\).

Ví dụ, tập số nguyên dương là nửa nhóm con của \((\mathbb{Z},+)\).

### 9.2. Monoid con

Một tập con \(N\subseteq M\) là **monoid con** nếu:

1. \(N\) không rỗng.
2. \(N\) đóng dưới phép toán của \(M\).
3. \(N\) chứa phần tử đơn vị \(e\) của \(M\).

Khi đó phép toán bị giới hạn trên \(N\) vẫn kết hợp và \(e\) vẫn là đơn vị.

Ví dụ, tập các số nguyên chẵn:

\[
2\mathbb{Z}=\{\ldots,-4,-2,0,2,4,\ldots\}
\]

là monoid con của \((\mathbb{Z},+,0)\), vì tổng hai số chẵn vẫn chẵn và tập chứa 0.

Tập số nguyên dương không phải monoid con của \((\mathbb{Z},+,0)\), vì không chứa phần tử đơn vị 0.

## 10. Đồng cấu monoid

### 10.1. Bảo toàn phép toán

Cho hai monoid \((M,\star,e_M)\) và \((N,\diamond,e_N)\). Một hàm:

\[
\varphi:M\rightarrow N
\]

là **đồng cấu monoid** nếu:

\[
\varphi(a\star b)=\varphi(a)\diamond\varphi(b)
\]

với mọi \(a,b\in M\), đồng thời:

\[
\varphi(e_M)=e_N.
\]

Điều kiện thứ nhất bảo toàn cách kết hợp hai phần tử. Điều kiện thứ hai bảo toàn phần tử đơn vị.

### 10.2. Ví dụ

Xét hàm:

\[
\varphi:\mathbb{Z}\rightarrow\mathbb{Z},\qquad
\varphi(n)=2n.
\]

Với phép cộng:

\[
\varphi(a+b)=2(a+b)=2a+2b
=\varphi(a)+\varphi(b).
\]

Ngoài ra:

\[
\varphi(0)=0.
\]

Do đó \(\varphi\) là đồng cấu từ monoid \((\mathbb{Z},+,0)\) đến chính nó.

Đồng cấu cho phép chuyển một cấu trúc sang một cách biểu diễn khác mà vẫn giữ phép kết hợp và đơn vị. Trong phần mềm, ý tưởng này hỗ trợ chuyển đổi biểu diễn dữ liệu, ánh xạ kết quả và kiểm tra tính nhất quán giữa các phép gộp.

## 11. Ứng dụng trong khoa học máy tính

### 11.1. Gộp dữ liệu và phép reduce

Một phép reduce kết hợp nhiều giá trị bằng cùng một phép toán. Nếu phép toán có tính kết hợp, ta có thể nhóm dữ liệu thành các lô, tính kết quả từng lô rồi kết hợp kết quả lô.

Với một monoid \((M,\star,e)\), phép gộp có thể xử lý cả danh sách rỗng:

    result = e
    for value in input_values:
        result = result ⋆ value
    return result

Nếu danh sách đầu vào rỗng, kết quả vẫn được xác định là \(e\). Nếu phép toán kết hợp, có thể chia danh sách thành các đoạn và gộp kết quả đoạn theo thứ tự ban đầu.

### 11.2. Xử lý song song và MapReduce

Giả sử cần tính tổng một tập dữ liệu lớn. Ta chia dữ liệu thành nhiều phần:

\[
S_1,S_2,\ldots,S_k.
\]

Mỗi phần được tính tổng độc lập, sau đó cộng các tổng con:

\[
\sum S=\left(\sum S_1\right)+\cdots+\left(\sum S_k\right).
\]

Phép cộng có tính kết hợp và đơn vị 0, nên việc chia nhóm không đổi kết quả toán học.

Trong MapReduce và các hệ thống xử lý phân tán, phép gộp nên được thiết kế theo monoid khi có thể. Tính kết hợp hỗ trợ gộp theo cây; phần tử đơn vị xác định kết quả cho phân vùng rỗng.

Nếu phép toán không giao hoán, hệ thống vẫn phải bảo toàn thứ tự toán hạng khi kết hợp các đoạn. Tính kết hợp không cho phép tùy ý hoán đổi dữ liệu.

### 11.3. Nối chuỗi và xây dựng đầu ra

Chuỗi với phép nối tạo thành monoid:

\[
(\Sigma^*,\mathbin{\|},\varepsilon).
\]

Điều này cho phép xây dựng đầu ra từ nhiều mảnh văn bản. Mỗi thành phần có thể được tạo riêng, sau đó nối theo đúng thứ tự. Chuỗi rỗng là kết quả trung hòa khi một thành phần không tạo ra nội dung.

### 11.4. Hợp tập hợp và loại trùng

Với phép hợp:

\[
(\mathcal{P}(U),\cup,\varnothing)
\]

là monoid giao hoán và lũy đẳng. Khi hợp nhiều tập kết quả, thứ tự nhóm không ảnh hưởng kết quả và thêm một phần tử đã có không làm thay đổi tập.

Đặc tính lũy đẳng hữu ích khi nhiều nhánh xử lý có thể phát hiện cùng một sự kiện: hợp các tập kết quả tự loại trùng.

### 11.5. Hợp thành các phép biến đổi

Các phép biến đổi trạng thái có thể được biểu diễn bằng hàm \(f:A\rightarrow A\). Hợp thành các hàm tạo thành monoid với hàm đồng nhất làm đơn vị.

Ví dụ, một chuỗi thao tác cập nhật có thể được biểu diễn bằng:

\[
f_3\circ f_2\circ f_1.
\]

Tính kết hợp cho phép nhóm các đoạn thao tác, còn hàm đồng nhất biểu diễn đoạn không thực hiện thay đổi nào.

### 11.6. Phân tích thiết kế phép gộp

Khi thiết kế một phép gộp dữ liệu, hãy trả lời:

- Tập giá trị có đóng dưới phép gộp không?
- Phép gộp có kết hợp không?
- Có giá trị trung hòa cho trường hợp không có dữ liệu không?
- Có cần giữ nguyên thứ tự đầu vào không?
- Phép gộp có giao hoán hoặc lũy đẳng không, nếu thuật toán muốn hoán đổi hoặc loại lặp?

Những câu hỏi này giúp xác định liệu cấu trúc đang có là nửa nhóm, monoid hay một cấu trúc có thêm tính chất mạnh hơn.

## 12. Quy trình kiểm tra một cấu trúc

Để xác định \((S,\star)\) có phải nửa nhóm hay monoid, có thể làm theo thứ tự:

1. **Xác định tập \(S\):** ghi rõ các phần tử hợp lệ và quy ước miền.
2. **Xác định phép toán:** mô tả kết quả \(a\star b\) cho hai đầu vào bất kỳ.
3. **Kiểm tra tính đóng:** chứng minh kết quả luôn thuộc \(S\).
4. **Kiểm tra tính kết hợp:** lấy \(a,b,c\in S\) tùy ý và chứng minh hai cách đặt ngoặc bằng nhau.
5. **Tìm phần tử đơn vị:** giải đồng thời \(e\star a=a\) và \(a\star e=a\) với mọi \(a\in S\).
6. **Kết luận:** nếu có tính đóng và kết hợp thì là nửa nhóm; nếu có thêm đơn vị hai phía thì là monoid.
7. **Kiểm tra tính chất bổ sung khi cần:** giao hoán, nghịch đảo, khử hoặc lũy đẳng không được mặc định.

Để bác bỏ tính kết hợp, chỉ cần tìm một bộ ba \(a,b,c\) làm hai vế khác nhau. Để bác bỏ sự tồn tại của đơn vị, cần chứng minh không có phần tử nào thỏa cả hai điều kiện đơn vị với mọi phần tử của tập.

## 13. Những lỗi thường gặp

- **Quên tính đóng:** công thức có vẻ hợp lý nhưng kết quả có thể nằm ngoài tập nền.
- **Nhầm kết hợp với giao hoán:** kết hợp thay đổi dấu ngoặc; giao hoán đổi thứ tự toán hạng.
- **Chỉ kiểm tra một phía của đơn vị:** đơn vị phải thỏa cả \(e\star a=a\) và \(a\star e=a\).
- **Cho rằng đơn vị luôn là 0 hoặc 1:** giá trị đơn vị phụ thuộc vào tập và phép toán; với nối chuỗi là chuỗi rỗng, với hợp tập hợp là tập rỗng.
- **Nhầm đơn vị với phần tử hấp thụ:** đơn vị giữ nguyên phần tử còn phần tử hấp thụ làm kết quả bằng chính nó.
- **Cho rằng mọi nửa nhóm đều là monoid:** nửa nhóm không yêu cầu có đơn vị.
- **Cho rằng monoid phải giao hoán:** nối chuỗi và nhân ma trận là những ví dụ không giao hoán.
- **Cho rằng monoid có nghịch đảo:** nghịch đảo cho mọi phần tử là điều kiện bổ sung để có nhóm.
- **Dùng phép gộp song song cho phép toán không kết hợp:** thay đổi cách nhóm có thể làm đổi kết quả.
- **Bỏ qua đầu vào rỗng:** nếu thuật toán có thể nhận danh sách rỗng, cần một giá trị đơn vị để định nghĩa kết quả gộp nhất quán.

## 14. Tự kiểm tra

1. Thế nào là phép toán hai ngôi trên tập \(S\)?
2. Tính đóng và tính kết hợp khác nhau như thế nào?
3. Viết định nghĩa nửa nhóm bằng ký hiệu.
4. Viết điều kiện để \(e\) là phần tử đơn vị hai phía.
5. Vì sao phần tử đơn vị của một phép toán là duy nhất nếu nó tồn tại?
6. Cho biết vì sao \((\mathbb{N}^{+},+)\) là nửa nhóm nhưng không phải monoid.
7. Vì sao \((\Sigma^*,\mathbin{\|},\varepsilon)\) là monoid?
8. Phân biệt phần tử đơn vị và phần tử hấp thụ trong phép nhân số nguyên.
9. Monoid có bắt buộc giao hoán hoặc có nghịch đảo không?
10. Vì sao tính kết hợp hữu ích cho xử lý song song?
11. Tích rỗng trong monoid được định nghĩa là gì?
12. Một monoid con cần thỏa những điều kiện nào?

**Gợi ý trả lời:**

1. Là hàm \(\star:S\times S\rightarrow S\), gán mỗi cặp phần tử một phần tử của \(S\).
2. Tính đóng yêu cầu kết quả thuộc tập; tính kết hợp yêu cầu \((a\star b)\star c=a\star(b\star c)\).
3. Tập không rỗng với phép toán hai ngôi đóng và kết hợp.
4. \(e\star a=a\star e=a\) với mọi \(a\in S\).
5. Nếu \(e,e'\) đều là đơn vị thì \(e=e\star e'=e'\).
6. Phép cộng đóng và kết hợp trên số nguyên dương, nhưng đơn vị 0 không thuộc tập.
7. Nối chuỗi đóng, kết hợp và chuỗi rỗng \(\varepsilon\) là đơn vị hai phía.
8. \(1\) là đơn vị vì \(1a=a1=a\); \(0\) là hấp thụ vì \(0a=a0=0\).
9. Không. Monoid không bắt buộc giao hoán hoặc có nghịch đảo.
10. Vì có thể nhóm dữ liệu thành các lô, tính từng lô rồi kết hợp kết quả mà không đổi thứ tự toán hạng.
11. Là phần tử đơn vị \(e\).
12. Tập con không rỗng, đóng dưới phép toán và chứa đơn vị của monoid cha.

## 15. Kết nối với các chủ đề tiếp theo

Nửa nhóm mô tả phép kết hợp có tính đóng và kết hợp; monoid bổ sung phần tử đơn vị để xử lý cả trường hợp không có toán hạng. Những cấu trúc này giải thích vì sao nhiều phép gộp trong khoa học máy tính có thể được nhóm lại, chia thành lô hoặc xử lý song song.

Khi một monoid có thêm nghịch đảo cho mọi phần tử, ta thu được nhóm. Khi phép toán còn giao hoán, lũy đẳng hoặc có cấu trúc thứ tự tương thích, ta có thể nghiên cứu thêm các tính chất đại số mạnh hơn. Hãy luôn bắt đầu bằng việc xác định tập nền, phép toán, tính đóng, tính kết hợp và phần tử đơn vị trước khi sử dụng các định lý hoặc tối ưu hóa dựa trên cấu trúc đó.
