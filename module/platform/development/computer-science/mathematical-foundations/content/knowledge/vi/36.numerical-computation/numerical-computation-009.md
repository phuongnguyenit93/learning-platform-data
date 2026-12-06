# Giải hệ tuyến tính trong số học hữu hạn

Hệ phương trình tuyến tính thường được viết dưới dạng:

\[
A\mathbf x=\mathbf b.
\]

Trong đại số chính xác, ta giả sử các phép tính trên số thực được thực hiện không có sai số. Máy tính lại lưu số bằng một số hữu hạn bit, nên phép cộng, trừ, nhân và chia thường tạo ra kết quả gần đúng. Khi giải hệ tuyến tính trên máy tính, ta phải quan tâm đồng thời đến ba câu hỏi: bài toán nhạy với dữ liệu đến mức nào, thuật toán có khuếch đại sai số hay không, và nghiệm tính được có đủ chính xác cho mục đích sử dụng hay không.

Bài học này trình bày cách giải hệ tuyến tính trong **số học hữu hạn** (finite-precision arithmetic), tập trung vào số dấu phẩy động, sai số làm tròn, tính điều kiện, khử Gauss có chọn pivot, phân tích sai số, phương pháp lặp và các bước kiểm tra nghiệm.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Các khái niệm về sai số và độ ổn định giúp kết nối đại số tuyến tính với việc triển khai thuật toán số đáng tin cậy.

## 1. Hệ tuyến tính và nghiệm tính được

Với \(A\in\mathbb R^{n\times n}\), \(\mathbf x,\mathbf b\in\mathbb R^n\), ta xét:

\[
\boxed{A\mathbf x=\mathbf b.}
\]

Trong đó:

- \(A\) là ma trận hệ số.
- \(\mathbf x\) là vectơ nghiệm cần tìm.
- \(\mathbf b\) là vectơ vế phải.

Nếu \(A\) khả nghịch, nghiệm chính xác duy nhất là:

\[
\mathbf x=A^{-1}\mathbf b.
\]

Trong tính toán số, ta thường không tạo ma trận nghịch đảo một cách tường minh. Thay vào đó, thuật toán giải trực tiếp hệ và trả về một nghiệm gần đúng \(\widehat{\mathbf x}\).

Ta quan tâm đến sai số:

\[
\mathbf e=\widehat{\mathbf x}-\mathbf x,
\]

và sai số tương đối:

\[
\frac{\|\widehat{\mathbf x}-\mathbf x\|}{\|\mathbf x\|},
\]

khi \(\mathbf x\neq\mathbf0\). Chuẩn \(\|\cdot\|\) phải được chọn và sử dụng nhất quán, chẳng hạn chuẩn 2 hoặc chuẩn vô cùng.

Điểm quan trọng là nghiệm máy tính trả về không nhất thiết thỏa chính xác \(A\widehat{\mathbf x}=\mathbf b\). Ta cần đo mức vi phạm phương trình và hiểu nó có liên hệ thế nào với sai số của nghiệm.

## 2. Số học dấu phẩy động

Máy tính biểu diễn số thực bằng một tập hữu hạn các số có thể lưu. Với số dấu phẩy động chuẩn hóa, một số thường được mô tả bằng:

\[
x=(-1)^s\times m\times 2^e,
\]

trong đó \(s\) là bit dấu, \(m\) là phần định trị (significand) và \(e\) là số mũ.

Vì số bit hữu hạn, không phải mọi số thực đều biểu diễn chính xác được. Một phép toán thực hiện trên máy thường trả về số dấu phẩy động gần với kết quả toán học chính xác.

### Mô hình sai số làm tròn

Với một phép toán cơ bản \(\circ\), trong điều kiện không tràn số và không rơi vào vùng số dưới chuẩn đặc biệt, mô hình thường dùng là:

\[
\boxed{
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\leq u.
}
\]

Ở đây:

- \(\operatorname{fl}\) là kết quả được làm tròn về định dạng dấu phẩy động.
- \(\delta\) là sai số tương đối của phép toán.
- \(u\) là **unit roundoff**, giới hạn sai số tương đối của một lần làm tròn trong mô hình đang xét.

Trong chuẩn IEEE 754 binary64 (thường gọi là double precision), số bit phần định trị có độ chính xác 53 bit. Với quy tắc làm tròn gần nhất:

\[
u=2^{-53}\approx1,11\times10^{-16}.
\]

Giá trị epsilon máy thường được phần mềm trả về cho binary64 là khoảng cách giữa 1 và số dấu phẩy động kế tiếp:

\[
\varepsilon_{\text{machine}}=2^{-52}
\approx2,22\times10^{-16}.
\]

Vì vậy, trong chế độ làm tròn gần nhất, unit roundoff bằng một nửa machine epsilon theo định nghĩa trên.

Mô hình tương đối không mô tả đầy đủ các trường hợp tràn số (overflow), số quá nhỏ (underflow), NaN, vô cực hoặc số dưới chuẩn. Khi kết quả nằm ngoài miền biểu diễn, cần kiểm tra các trường hợp đó riêng.

### Ví dụ: số thập phân không biểu diễn chính xác

Trong hệ nhị phân hữu hạn, một số thập phân như \(0,1\) có biểu diễn lặp vô hạn. Máy tính phải lưu một giá trị gần đúng. Do đó phép tính:

\[
0,1+0,2
\]

có thể cho kết quả dấu phẩy động gần \(0,3\), nhưng phép so sánh chính xác bằng nhau với hằng số \(0,3\) có thể không đúng như mong đợi.

Khi kiểm tra kết quả số, nên dùng sai số tuyệt đối hoặc tương đối với dung sai phù hợp thay vì dựa vào so sánh bằng tuyệt đối.

## 3. Sai số làm tròn và hiện tượng mất chữ số có nghĩa

Mỗi phép toán có thể đưa vào một sai số nhỏ. Trong một chuỗi dài phép tính, các sai số có thể cộng dồn hoặc bị khuếch đại.

Một tình huống đáng chú ý là **triệt tiêu số có nghĩa** (catastrophic cancellation): hai số gần nhau bị trừ, khiến nhiều chữ số đầu triệt tiêu và phần còn lại chịu ảnh hưởng lớn từ sai số đã có trong hai toán hạng.

### Ví dụ

Trong số học chính xác:

\[
10^{16}+(-10^{16}+1)=1.
\]

Nhưng ở binary64, giá trị \(-10^{16}+1\) có thể được làm tròn thành \(-10^{16}\), vì khoảng cách giữa các số biểu diễn gần \(10^{16}\) lớn hơn 1. Khi đó máy tính tính:

\[
10^{16}+(-10^{16})=0.
\]

Kết quả sai khác 1 so với giá trị chính xác.

Điều này không có nghĩa mọi phép trừ hai số gần nhau đều tự tạo ra sai số lớn. Vấn đề thường xuất hiện khi các toán hạng đã chứa sai số tương đối trước đó; phép trừ làm mất phần chữ số có nghĩa chung và phóng đại ảnh hưởng tương đối của sai số còn lại.

### Hệ quả khi giải hệ tuyến tính

Khử Gauss liên tục cập nhật các phần tử bằng phép trừ những tích. Nếu pivot quá nhỏ, hệ số khử có thể rất lớn. Sai số làm tròn nhỏ ở các bước trước khi đó có thể bị khuếch đại đáng kể.

Đây là lý do thuật toán giải hệ cần chiến lược chọn pivot và phân tích độ ổn định.

## 4. Tính điều kiện của hệ tuyến tính

Một bài toán được gọi là **có điều kiện tốt** (well-conditioned) nếu thay đổi nhỏ trong dữ liệu đầu vào chỉ gây thay đổi nhỏ trong nghiệm. Bài toán **có điều kiện xấu** (ill-conditioned) nếu một nhiễu nhỏ có thể làm nghiệm thay đổi lớn.

Với ma trận khả nghịch, số điều kiện theo một chuẩn tương thích được định nghĩa:

\[
\boxed{
\kappa(A)=\|A\|\,\|A^{-1}\|.
}
\]

Với chuẩn 2:

\[
\boxed{
\kappa_2(A)=
\frac{\sigma_{\max}(A)}{\sigma_{\min}(A)},
}
\]

trong đó \(\sigma_{\max}\) và \(\sigma_{\min}\) là giá trị kỳ dị lớn nhất và nhỏ nhất của \(A\). Nếu \(A\) suy biến thì số điều kiện được xem là vô hạn.

Ta luôn có \(\kappa(A)\geq1\) với ma trận khả nghịch. Số điều kiện càng lớn, hệ càng nhạy với nhiễu tương đối trong dữ liệu.

### Ví dụ về hệ nhạy

Xét:

\[
A=
\begin{bmatrix}
1&1\\
1&1+\epsilon
\end{bmatrix},
\qquad
\mathbf b=
\begin{bmatrix}
2\\2+\epsilon
\end{bmatrix},
\]

với \(\epsilon>0\) rất nhỏ. Nghiệm chính xác là:

\[
\mathbf x=
\begin{bmatrix}1\\1\end{bmatrix}.
\]

Giả sử chỉ thành phần thứ hai của \(\mathbf b\) bị thay đổi thêm \(\delta\). Hệ mới là:

\[
\begin{cases}
x+y=2,\\
x+(1+\epsilon)y=2+\epsilon+\delta.
\end{cases}
\]

Lấy phương trình thứ hai trừ phương trình thứ nhất:

\[
\epsilon y=\epsilon+\delta.
\]

Suy ra:

\[
y=1+\frac{\delta}{\epsilon},
\qquad
x=1-\frac{\delta}{\epsilon}.
\]

Nếu \(\epsilon=10^{-8}\) và \(\delta=10^{-10}\), nghiệm thay đổi mỗi thành phần khoảng \(0,01\), dù nhiễu ở vế phải chỉ có độ lớn \(10^{-10}\). Hệ rất nhạy vì hai hàng của ma trận gần phụ thuộc tuyến tính.

### Ý nghĩa của số điều kiện

Ở mức khái quát, sai số tương đối của nghiệm có thể lớn hơn sai số tương đối của dữ liệu theo hệ số cỡ \(\kappa(A)\). Số điều kiện mô tả độ nhạy vốn có của bài toán, không phụ thuộc thuật toán cụ thể được dùng để giải.

## 5. Tính điều kiện khác với độ ổn định của thuật toán

Hai khái niệm cần được phân biệt:

- **Tính điều kiện (conditioning):** đo mức nhạy của nghiệm chính xác đối với nhiễu dữ liệu.
- **Độ ổn định (stability):** mô tả thuật toán có kiểm soát sai số làm tròn trong quá trình tính toán hay không.

Một bài toán có điều kiện xấu vẫn có thể được giải bằng thuật toán ổn định, nhưng kết quả cuối vẫn có thể không chính xác nhiều chữ số vì chính dữ liệu đã khiến nghiệm nhạy.

Ngược lại, một bài toán có điều kiện tốt vẫn có thể cho kết quả kém nếu thuật toán không ổn định hoặc được cài đặt sai.

Một thuật toán được gọi là **ổn định ngược** (backward stable) nếu kết quả tính được có thể được xem là nghiệm chính xác của một bài toán chỉ bị nhiễu rất nhỏ trong dữ liệu đầu vào. Đây là một tiêu chuẩn quan trọng khi đánh giá thuật toán số.

## 6. Khử Gauss trong số học hữu hạn

Khử Gauss biến hệ tuyến tính thành hệ tam giác trên bằng các phép biến đổi hàng. Với hệ:

\[
A\mathbf x=\mathbf b,
\]

ta dùng các pivot để khử các phần tử phía dưới đường chéo chính, rồi giải bằng thế ngược.

### Các bước cơ bản

Ở bước \(k\):

1. Chọn pivot ở cột \(k\).
2. Với mỗi hàng \(i>k\), tính hệ số:

\[
m_{ik}=\frac{a_{ik}}{a_{kk}}.
\]

3. Cập nhật hàng:

\[
R_i\leftarrow R_i-m_{ik}R_k.
\]

4. Lặp lại cho cột kế tiếp.

Sau khử, ta có hệ tam giác trên \(U\mathbf x=\mathbf c\). Thế ngược từ ẩn cuối lên để tìm nghiệm.

### Vì sao pivot quan trọng?

Nếu \(a_{kk}\) rất nhỏ so với các phần tử còn lại trong cột, hệ số \(m_{ik}\) có thể rất lớn. Các phép cập nhật khi đó có thể tạo ra phần tử lớn, làm sai số làm tròn bị khuếch đại.

Nếu pivot bằng 0, phép chia không thực hiện được. Đổi hàng có thể đưa một phần tử khác 0 lên vị trí pivot.

## 7. Khử Gauss với chọn pivot từng phần

**Chọn pivot từng phần** (partial pivoting) là chiến lược phổ biến để giảm nguy cơ chia cho một pivot quá nhỏ.

Tại cột \(k\), chọn hàng \(p\) sao cho:

\[
\boxed{
|a_{pk}|=\max_{i=k,\ldots,n}|a_{ik}|.
}
\]

Sau đó đổi hàng \(p\) với hàng \(k\), rồi thực hiện bước khử.

Việc chọn phần tử có trị tuyệt đối lớn nhất trong phần cột còn lại không bảo đảm mọi bài toán đều có sai số nhỏ, nhưng thường giúp giảm các hệ số khử lớn và cải thiện độ ổn định thực tế.

### Ví dụ pivot nhỏ

Xét:

\[
\begin{bmatrix}
10^{-20}&1\\
1&1
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}
=
\begin{bmatrix}1\\2\end{bmatrix}.
\]

Nếu dùng phần tử \(10^{-20}\) làm pivot đầu tiên, hệ số khử là:

\[
m_{21}=\frac{1}{10^{-20}}=10^{20}.
\]

Hệ số rất lớn có thể làm phép cập nhật nhạy với sai số làm tròn.

Chọn pivot từng phần sẽ đổi hai hàng để dùng pivot bằng 1. Hệ số khử lúc này là \(10^{-20}\), có độ lớn nhỏ hơn nhiều. Phép khử trở nên ổn định hơn trong ví dụ này.

### Pivot từng phần và pivot toàn phần

- Pivot từng phần tìm phần tử lớn nhất theo trị tuyệt đối trong cột hiện tại, rồi đổi hàng.
- Pivot toàn phần tìm phần tử lớn nhất trong toàn bộ phần ma trận chưa khử, rồi có thể đổi cả hàng lẫn cột.

Đổi cột làm thay đổi thứ tự các biến; khi thế ngược phải hoàn nguyên hoán vị để trả nghiệm về đúng thứ tự ban đầu. Pivot toàn phần có thể giảm thêm một số rủi ro nhưng tốn công tìm kiếm và ít phổ biến hơn trong các thư viện giải hệ thông thường.

## 8. Phân tích độ phức tạp và phân rã LU

Với ma trận vuông dày \(n\times n\), khử Gauss cần số phép toán số học bậc \(O(n^3)\). Thế tiến và thế ngược sau khi có dạng tam giác cần \(O(n^2)\).

Một cách tổ chức phép khử là phân rã:

\[
\boxed{PA=LU,}
\]

trong đó:

- \(P\) là ma trận hoán vị hàng.
- \(L\) là ma trận tam giác dưới, thường có các phần tử đường chéo bằng 1.
- \(U\) là ma trận tam giác trên.

Để giải \(A\mathbf x=\mathbf b\), ta giải hai hệ:

\[
L\mathbf y=P\mathbf b,
\qquad
U\mathbf x=\mathbf y.
\]

Phân rã LU có pivot cho phép tái sử dụng cùng một phân rã khi cần giải nhiều hệ có cùng ma trận \(A\) nhưng khác vế phải.

Với ma trận đối xứng xác định dương, có thể dùng phân rã Cholesky:

\[
A=LL^T.
\]

Cholesky thường tiết kiệm phép toán và bộ nhớ hơn LU tổng quát, đồng thời khai thác cấu trúc đặc biệt của ma trận.

## 9. Phần dư và sai số ngược

Cho nghiệm gần đúng \(\widehat{\mathbf x}\). **Phần dư** (residual) được định nghĩa:

\[
\boxed{
\mathbf r=\mathbf b-A\widehat{\mathbf x}.
}
\]

Nếu \(\mathbf r=\mathbf0\) trong số học chính xác, \(\widehat{\mathbf x}\) là nghiệm của hệ. Khi đánh giá bằng dấu phẩy động, phần dư tính được bằng 0 chỉ cho biết phép đánh giá ở độ chính xác đang dùng trả về 0; vì vậy vẫn cần xem xét sai số làm tròn và số điều kiện. Trong thực tế, ta thường chỉ mong phần dư đủ nhỏ theo một thang đo phù hợp.

Chuẩn phần dư:

\[
\|\mathbf r\|
=\|\mathbf b-A\widehat{\mathbf x}\|
\]

đo mức vi phạm phương trình. Tuy nhiên, một phần dư nhỏ chưa chắc đồng nghĩa nghiệm gần đúng với nghiệm chính xác nếu \(A\) có điều kiện xấu.

### Sai số ngược theo chuẩn

Một thước đo thường dùng cho sai số ngược theo chuẩn là:

\[
\boxed{
\eta(\widehat{\mathbf x})=
\frac{\|\mathbf b-A\widehat{\mathbf x}\|}
{\|A\|\,\|\widehat{\mathbf x}\|+\|\mathbf b\|}.
}
\]

Khi mẫu số bằng 0, cần xử lý riêng trường hợp suy biến. Ý nghĩa của đại lượng này là: nó đo mức nhiễu tương đối nhỏ cần có trong dữ liệu \(A,\mathbf b\) để \(\widehat{\mathbf x}\) trở thành nghiệm chính xác của một hệ lân cận.

Nếu thuật toán có sai số ngược nhỏ, kết quả giải được xem là chính xác cho một bài toán hơi khác với bài toán ban đầu. Để suy ra sai số tiến của nghiệm, vẫn phải xét số điều kiện của ma trận.

### Mối liên hệ giữa sai số tiến và sai số ngược

Với hệ có điều kiện tốt, sai số ngược nhỏ thường dẫn đến sai số tiến nhỏ. Với hệ có điều kiện xấu, một nhiễu nhỏ trong dữ liệu có thể làm nghiệm thay đổi đáng kể. Ở mức định tính:

\[
\text{sai số tương đối của nghiệm}
\ \text{có thể ở cỡ}\
\kappa(A)\times\text{sai số ngược}.
\]

Đây là cách nhìn ước lượng, không phải đẳng thức cho mọi hệ. Các cận định lượng chính xác hơn phụ thuộc chuẩn, mô hình nhiễu và điều kiện của bài toán.

## 10. Ví dụ: phần dư nhỏ nhưng nghiệm có thể nhạy

Trở lại ma trận:

\[
A=
\begin{bmatrix}
1&1\\
1&1+\epsilon
\end{bmatrix}.
\]

Hai hàng gần trùng nhau khi \(\epsilon\) rất nhỏ. Ma trận gần suy biến, nên số điều kiện lớn.

Nếu nghiệm tính được có phần dư nhỏ, điều đó cho biết nó gần thỏa hệ. Nhưng vì \(A^{-1}\) có độ lớn lớn khi \(\epsilon\to0\), một sai khác nhỏ ở vế phải vẫn có thể tạo sai khác lớn trong nghiệm.

Do đó, khi đánh giá kết quả, nên xem đồng thời:

- Phần dư hoặc sai số ngược.
- Số điều kiện của ma trận.
- Độ chính xác dữ liệu đầu vào.
- Mức chính xác cần thiết cho ứng dụng.

Không nên chỉ báo cáo một con số residual rồi kết luận nghiệm chắc chắn chính xác.

## 11. Phương pháp lặp cho hệ tuyến tính

Thay vì khử trực tiếp, ta có thể tạo dãy nghiệm gần đúng:

\[
\mathbf x^{(0)},\mathbf x^{(1)},\ldots
\]

và hy vọng:

\[
\mathbf x^{(k)}\to\mathbf x.
\]

Các phương pháp lặp thường hữu ích với hệ lớn, thưa hoặc có cấu trúc đặc biệt.

### Phương pháp Jacobi

Tách ma trận:

\[
A=D+L+U,
\]

trong đó \(D\) là phần đường chéo, \(L\) là phần tam giác dưới và \(U\) là phần tam giác trên (theo quy ước các phần tử ngoài đường chéo giữ nguyên dấu).

Phương pháp Jacobi cập nhật:

\[
\boxed{
\mathbf x^{(k+1)}
=D^{-1}\left(
\mathbf b-(L+U)\mathbf x^{(k)}
\right).
}
\]

Mỗi thành phần mới được tính từ toàn bộ các thành phần của vòng lặp trước.

### Phương pháp Gauss–Seidel

Gauss–Seidel sử dụng ngay các giá trị mới đã tính trong cùng vòng lặp:

\[
\boxed{
(D+L)\mathbf x^{(k+1)}
=\mathbf b-U\mathbf x^{(k)}.
}
\]

Trong nhiều bài toán, Gauss–Seidel có thể hội tụ nhanh hơn Jacobi, nhưng tốc độ và hội tụ phụ thuộc ma trận.

### Điều kiện hội tụ thường dùng

Một điều kiện đủ quen thuộc để Jacobi và Gauss–Seidel hội tụ là ma trận \(A\) chéo trội nghiêm ngặt theo hàng:

\[
|a_{ii}|>\sum_{j\neq i}|a_{ij}|
\quad\text{với mọi }i.
\]

Đây là điều kiện đủ, không phải điều kiện cần. Với một số cấu trúc khác, chẳng hạn ma trận đối xứng xác định dương, Gauss–Seidel cũng hội tụ.

### Phương pháp Krylov

Với hệ lớn và thưa, các phương pháp như Conjugate Gradient (CG) thường được dùng cho ma trận đối xứng xác định dương; GMRES thường được dùng cho hệ không đối xứng. Các phương pháp này chỉ cần một số phép nhân ma trận–vectơ, có thể tiết kiệm bộ nhớ so với việc lưu toàn bộ phân rã dày.

## 12. Dừng thuật toán lặp

Một thuật toán lặp cần tiêu chí dừng có ý nghĩa. Hai đại lượng thường theo dõi là:

1. Phần dư tương đối.
2. Mức thay đổi giữa hai lần lặp.

Ví dụ:

\[
\frac{\|\mathbf b-A\mathbf x^{(k)}\|}
{\|A\|\,\|\mathbf x^{(k)}\|+\|\mathbf b\|}
\leq\text{tol}.
\]

Ta cũng có thể kiểm tra:

\[
\frac{\|\mathbf x^{(k+1)}-\mathbf x^{(k)}\|}
{\max(1,\|\mathbf x^{(k+1)}\|)}
\leq\text{tol}.
\]

Không nên chỉ dùng thay đổi giữa hai lần lặp: dãy có thể thay đổi rất ít vì bước cập nhật nhỏ dù chưa gần nghiệm. Cũng cần đặt số vòng lặp tối đa và phát hiện khi phần dư không còn giảm.

Trong số học hữu hạn, thuật toán lặp có thể ngừng cải thiện vì sai số làm tròn tạo một mức sàn. Khi đó tăng số vòng lặp không nhất thiết làm nghiệm tốt hơn.

## 13. Tinh chỉnh lặp

**Tinh chỉnh lặp** (iterative refinement) là kỹ thuật cải thiện nghiệm sau khi đã có một nghiệm gần đúng, thường dùng kết hợp với phân rã LU.

Giả sử đã có nghiệm ban đầu \(\widehat{\mathbf x}_0\). Một vòng tinh chỉnh:

1. Tính phần dư:

\[
\mathbf r_k=\mathbf b-A\widehat{\mathbf x}_k.
\]

2. Giải hệ hiệu chỉnh bằng cùng phân rã:

\[
A\mathbf d_k=\mathbf r_k.
\]

3. Cập nhật:

\[
\boxed{
\widehat{\mathbf x}_{k+1}
=\widehat{\mathbf x}_k+\mathbf d_k.
}
\]

Nếu có thể tính phần dư với độ chính xác cao hơn độ chính xác dùng trong phân rã và phép giải hiệu chỉnh, kỹ thuật này có thể cải thiện nghiệm đáng kể. Hiệu quả phụ thuộc điều kiện ma trận, chất lượng phân rã và độ chính xác bổ sung.

## 14. Khi nào cần QR hoặc SVD?

Khử Gauss và LU phù hợp cho hệ vuông khả nghịch. Nhưng có những bài toán:

- Ma trận chữ nhật.
- Dữ liệu dư thừa hoặc thiếu thông tin.
- Ma trận gần suy biến.
- Cần đánh giá hạng số hoặc tìm nghiệm bình phương tối thiểu.

Khi đó, phân rã QR hoặc SVD thường phù hợp hơn.

### Bài toán bình phương tối thiểu

Với \(A\in\mathbb R^{m\times n}\), \(m\geq n\), dữ liệu có thể không cho một nghiệm chính xác của \(A\mathbf x=\mathbf b\). Ta tìm:

\[
\boxed{
\min_{\mathbf x}\|A\mathbf x-\mathbf b\|_2.
}
\]

QR phân rã:

\[
A=QR,
\]

trong đó các cột của \(Q\) trực chuẩn và \(R\) tam giác trên. SVD phân rã:

\[
A=U\Sigma V^T.
\]

SVD cho thấy các giá trị kỳ dị, giúp nhận diện hướng mà ma trận co nhỏ mạnh và đánh giá hạng số. Nó đặc biệt hữu ích khi ma trận gần suy biến hoặc khi cần nghiệm giả nghịch đảo.

## 15. Ví dụ cài đặt bằng Python

Với hệ vuông thông thường, thư viện số đã được kiểm thử thường đáng tin cậy hơn việc tự viết khử Gauss. Dùng hàm **numpy.linalg.solve** để giải trực tiếp, sau đó kiểm tra phần dư và số điều kiện:

~~~python
import numpy as np

A = np.array([
    [3.0, 1.0],
    [1.0, 2.0],
])
b = np.array([9.0, 8.0])

# Solve A x = b without explicitly forming inv(A).
x_hat = np.linalg.solve(A, b)

# Residual: it should be small relative to the problem scale.
r = b - A @ x_hat
denominator = np.linalg.norm(A, 2) * np.linalg.norm(x_hat, 2)
denominator += np.linalg.norm(b, 2)
relative_backward_error = np.linalg.norm(r, 2) / denominator

condition_number = np.linalg.cond(A, 2)

print("solution:", x_hat)
print("residual:", r)
print("relative backward error:", relative_backward_error)
print("condition number:", condition_number)
~~~

Với ví dụ này, nghiệm chính xác là:

\[
\mathbf x=
\begin{bmatrix}2\\3\end{bmatrix}.
\]

Khi dùng số dấu phẩy động, kết quả in ra có thể chứa vài chữ số cuối sai khác do làm tròn.

### Không nên tính nghịch đảo chỉ để giải hệ

Về toán học:

\[
\mathbf x=A^{-1}\mathbf b.
\]

Nhưng trong chương trình, gọi hàm tính nghịch đảo rồi nhân với \(\mathbf b\) thường tốn công hơn và có thể kém ổn định hơn so với giải hệ trực tiếp. Hãy dùng routine giải hệ phù hợp với cấu trúc ma trận.

## 16. Quy trình thực hành giải hệ đáng tin cậy

Khi giải \(A\mathbf x=\mathbf b\) trong số học hữu hạn, có thể thực hiện:

1. **Kiểm tra dữ liệu:** kích thước ma trận, giá trị không hữu hạn, đơn vị và thang đo.
2. **Xác định cấu trúc:** ma trận vuông hay chữ nhật, dày hay thưa, đối xứng hay không.
3. **Chọn thuật toán:** LU có pivot cho hệ vuông tổng quát; Cholesky cho ma trận đối xứng xác định dương; QR/SVD cho bình phương tối thiểu hoặc hệ nhạy; phương pháp lặp cho hệ lớn và thưa.
4. **Giải hệ:** dùng thư viện số có triển khai pivoting và xử lý lỗi phù hợp.
5. **Tính phần dư:** \(\mathbf r=\mathbf b-A\widehat{\mathbf x}\).
6. **Đánh giá sai số ngược:** chuẩn hóa phần dư theo độ lớn của \(A,\mathbf b,\widehat{\mathbf x}\).
7. **Đánh giá điều kiện:** ước lượng \(\kappa(A)\) để hiểu mức nhạy của nghiệm.
8. **Kiểm tra ứng dụng:** nghiệm có thỏa các điều kiện vật lý hoặc nghiệp vụ không?
9. **Cải thiện nếu cần:** tinh chỉnh lặp, đổi phương pháp hoặc tăng độ chính xác số học.
10. **Báo cáo giới hạn:** ghi rõ dung sai, chuẩn đã dùng và tình trạng hội tụ.

## 17. Những lỗi thường gặp

- **Xem số dấu phẩy động như số thực chính xác:** mọi phép toán đều có thể làm tròn.
- **Đồng nhất machine epsilon với unit roundoff:** hai đại lượng liên quan nhưng khác định nghĩa.
- **Dùng pivot quá nhỏ:** hệ số khử lớn có thể khuếch đại sai số.
- **Bỏ qua tính điều kiện:** một nghiệm có residual nhỏ vẫn có thể nhạy với nhiễu dữ liệu.
- **Nhầm conditioning với stability:** một thuộc tính của bài toán, thuộc tính kia của thuật toán.
- **Chỉ kiểm tra residual tuyệt đối:** cần xét cả thang đo và residual tương đối hoặc sai số ngược.
- **Tính \(A^{-1}\) để giải hệ:** nên dùng routine giải trực tiếp.
- **Dùng LU tổng quát cho ma trận có cấu trúc đặc biệt mà không cân nhắc:** Cholesky, QR hoặc phương pháp lặp có thể phù hợp hơn.
- **Dừng phương pháp lặp chỉ vì hai lần lặp gần nhau:** cần theo dõi residual và số vòng lặp tối đa.
- **Tăng vòng lặp vô hạn:** sai số làm tròn có thể tạo mức sàn, khiến residual không giảm thêm.
- **Bỏ qua hoán vị cột khi pivot toàn phần:** phải hoàn nguyên thứ tự biến.
- **Tin rằng nghiệm số tự động là nghiệm chính xác toàn cục:** luôn cần kiểm tra giả thiết, residual và cấu trúc bài toán.

## 18. Bài tập tự kiểm tra

**Bài 1.** Giải thích vì sao máy tính không thể biểu diễn chính xác mọi số thực.

**Bài 2.** Trong mô hình \(\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta)\), ý nghĩa của \(u\) và \(\delta\) là gì?

**Bài 3.** Phân biệt machine epsilon của binary64 và unit roundoff trong chế độ làm tròn gần nhất.

**Bài 4.** Vì sao pivot rất nhỏ có thể gây khó khăn cho khử Gauss?

**Bài 5.** Nêu chiến lược chọn pivot từng phần.

**Bài 6.** Phân biệt tính điều kiện của bài toán với độ ổn định của thuật toán.

**Bài 7.** Cho nghiệm gần đúng \(\widehat{\mathbf x}\), viết công thức phần dư của hệ \(A\mathbf x=\mathbf b\).

**Bài 8.** Vì sao residual nhỏ không luôn bảo đảm sai số nghiệm nhỏ?

**Bài 9.** Viết ba bước cơ bản của tinh chỉnh lặp.

**Bài 10.** Khi nào QR hoặc SVD có thể phù hợp hơn LU?

### Đáp án gợi ý

1. Máy tính chỉ có hữu hạn bit để lưu số, nên chỉ biểu diễn được một tập hữu hạn các giá trị; nhiều số thực phải được làm tròn.
2. \(\delta\) là sai số tương đối của một phép toán; \(u\) là cận trên của độ lớn sai số tương đối trong mô hình làm tròn đang xét.
3. Với binary64 và làm tròn gần nhất, machine epsilon là \(2^{-52}\), còn unit roundoff là \(2^{-53}\).
4. Chia cho pivot nhỏ có thể tạo hệ số khử rất lớn, làm sai số làm tròn bị khuếch đại.
5. Ở mỗi cột, chọn phần tử có trị tuyệt đối lớn nhất trong các hàng chưa khử của cột đó, đổi hàng lên vị trí pivot rồi khử.
6. Tính điều kiện mô tả độ nhạy vốn có của nghiệm với dữ liệu; độ ổn định mô tả cách thuật toán kiểm soát sai số làm tròn.
7. \(\mathbf r=\mathbf b-A\widehat{\mathbf x}\).
8. Nếu ma trận có số điều kiện lớn, nhiễu nhỏ trong dữ liệu hoặc residual vẫn có thể tương ứng với thay đổi lớn của nghiệm.
9. Tính residual \(\mathbf r_k=\mathbf b-A\widehat{\mathbf x}_k\); giải \(A\mathbf d_k=\mathbf r_k\); cập nhật \(\widehat{\mathbf x}_{k+1}=\widehat{\mathbf x}_k+\mathbf d_k\).
10. QR phù hợp với hệ chữ nhật và bình phương tối thiểu; SVD hữu ích khi cần đánh giá hạng số, ma trận gần suy biến hoặc nghiệm giả nghịch đảo.

## Kết luận

Giải hệ tuyến tính trong số học hữu hạn đòi hỏi hiểu cả sai số làm tròn và độ nhạy của bài toán. Số dấu phẩy động chỉ biểu diễn hữu hạn giá trị, nên các phép tính có thể tích lũy hoặc khuếch đại sai số. Số điều kiện \(\kappa(A)\) mô tả độ nhạy của nghiệm; chọn pivot, phân rã LU và các thuật toán ổn định giúp kiểm soát sai số do quá trình giải. Phần dư và sai số ngược đánh giá mức độ hệ được thỏa, còn QR, SVD, phương pháp lặp và tinh chỉnh lặp mở rộng lựa chọn cho các hệ có cấu trúc khác nhau. Một kết quả đáng tin cậy cần được đánh giá cùng residual, điều kiện ma trận, dung sai và yêu cầu thực tế của ứng dụng.
