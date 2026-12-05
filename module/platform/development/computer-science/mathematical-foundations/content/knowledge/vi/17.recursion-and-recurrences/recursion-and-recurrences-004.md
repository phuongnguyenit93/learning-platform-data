# Dự đoán nghiệm và kiểm chứng bằng quy nạp

Nhiều bài toán trong khoa học máy tính mô tả một đại lượng bằng cách liên hệ giá trị hiện tại với một hoặc nhiều giá trị trước đó. Ví dụ, số bước của một thuật toán đệ quy, số cách tạo cấu hình ở kích thước \(n\), hoặc số phần tử được xử lý sau mỗi vòng lặp có thể được mô tả bằng **hệ thức truy hồi**. Từ vài giá trị đầu, ta có thể nhận ra quy luật và dự đoán một công thức tường minh. Tuy nhiên, các giá trị đầu chỉ gợi ý một giả thuyết; để xác nhận công thức đúng với mọi chỉ số cần xét, ta thường dùng **quy nạp toán học**.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Kết hợp dự đoán nghiệm của truy hồi với chứng minh quy nạp giúp chuyển từ quan sát mẫu sang lập luận có căn cứ, đồng thời hỗ trợ phân tích thuật toán và chứng minh công thức về số bước thực hiện.

## 1. Dãy truy hồi và công thức tường minh

Một **dãy số** là một hàm có miền xác định là các chỉ số nguyên, thường là \(\mathbb{N}_0=\{0,1,2,\ldots\}\) hoặc \(\mathbb{N}=\{1,2,3,\ldots\}\). Giá trị tại chỉ số \(n\) được ký hiệu \(a_n\).

Một dãy có thể được mô tả bằng:

- **Công thức tường minh:** tính trực tiếp \(a_n\) từ \(n\), ví dụ \(a_n=3n+2\).
- **Hệ thức truy hồi:** tính \(a_n\) từ một hoặc nhiều giá trị trước đó, kèm các giá trị ban đầu, ví dụ \(a_0=2\), \(a_n=a_{n-1}+3\) với \(n\geq1\).

Với ví dụ thứ hai, các giá trị đầu là:

\[
a_0=2,\quad a_1=5,\quad a_2=8,\quad a_3=11,\quad a_4=14.
\]

Ta nhận thấy mỗi bước tăng thêm \(3\), nên dự đoán:

\[
\boxed{a_n=3n+2.}
\]

Công thức tường minh giúp tính trực tiếp một giá trị mà không cần lần lượt tính mọi giá trị trước đó. Nhưng việc kiểm tra một vài số hạng chưa đủ để chứng minh công thức đúng với mọi \(n\).

## 2. Dự đoán công thức từ các giá trị đầu

Khi chỉ biết một số giá trị đầu, hãy tìm cấu trúc của dãy trước khi chọn công thức. Một vài dấu hiệu thường gặp:

| Dấu hiệu quan sát | Dạng có thể dự đoán |
|---|---|
| Hiệu \(a_n-a_{n-1}\) không đổi | Công thức bậc nhất theo \(n\) |
| Hiệu cấp một thay đổi đều, hiệu cấp hai không đổi | Công thức bậc hai |
| Tỉ số \(a_n/a_{n-1}\) không đổi (khi mẫu khác \(0\)) | Dạng lũy thừa hoặc cấp số nhân |
| Mỗi giá trị phụ thuộc vào nhiều giá trị trước | Dùng hệ thức truy hồi nhiều bước |
| Giá trị tăng theo một hệ số cộng thêm hằng số | Truy hồi tuyến tính không thuần nhất |

Đây là các dấu hiệu để hình thành giả thuyết, không phải kết luận tự động. Một số hữu hạn giá trị luôn có thể phù hợp với nhiều công thức khác nhau.

### Dùng sai phân để nhận ra đa thức

Xét dãy:

\[
0,\ 1,\ 4,\ 9,\ 16,\ 25,\ldots
\]

Hiệu cấp một:

\[
1,\ 3,\ 5,\ 7,\ 9,\ldots
\]

Hiệu cấp hai:

\[
2,\ 2,\ 2,\ 2,\ldots
\]

Hiệu cấp hai không đổi gợi ý một công thức bậc hai. Các giá trị cũng là bình phương của chỉ số, vì vậy ta dự đoán:

\[
a_n=n^2,\qquad n\geq0.
\]

Sau đó, ta cần kiểm chứng dự đoán này bằng định nghĩa dãy hoặc bằng quy nạp.

### Dùng phép khai triển truy hồi

Với truy hồi:

\[
a_0=4,\qquad a_n=a_{n-1}+5\quad(n\geq1),
\]

ta khai triển:

\[
\begin{aligned}
a_1&=a_0+5=4+5,\\
a_2&=a_1+5=4+5+5,\\
a_3&=a_2+5=4+5+5+5.
\end{aligned}
\]

Sau \(n\) bước, số \(5\) được cộng \(n\) lần. Vì thế dự đoán:

\[
a_n=4+5n.
\]

Khai triển truy hồi giúp nhìn ra số lần một thành phần được cộng hoặc nhân. Khi số bước lớn, hãy mô tả mẫu tổng quát thay vì chỉ viết thêm nhiều dòng.

## 3. Quy nạp toán học dùng để làm gì?

**Nguyên lý quy nạp toán học** cho phép chứng minh một mệnh đề \(P(n)\) đúng với mọi số nguyên \(n\geq n_0\) bằng hai phần:

1. **Cơ sở quy nạp:** chứng minh \(P(n_0)\) đúng.
2. **Bước quy nạp:** giả sử \(P(k)\) đúng với một \(k\geq n_0\), rồi chứng minh \(P(k+1)\) cũng đúng.

Khi cả hai phần được chứng minh, ta kết luận:

\[
\forall n\geq n_0,\quad P(n)\text{ đúng}.
\]

Giả thiết \(P(k)\) trong bước quy nạp được gọi là **giả thiết quy nạp**. Ta được phép sử dụng giả thiết đó để chứng minh trường hợp kế tiếp, nhưng không được giả định luôn điều cần chứng minh cho \(k+1\).

### Vì sao hai phần là cần thiết?

- Nếu thiếu cơ sở, ta chưa xác định được điểm bắt đầu. Một mệnh đề có thể được kéo theo từ trường hợp trước nhưng sai ngay tại \(n_0\).
- Nếu thiếu bước quy nạp, ta chỉ biết một trường hợp riêng lẻ, không có lý do để kết luận các trường hợp tiếp theo đúng.

Trong bài toán dãy truy hồi, các giá trị ban đầu đóng vai trò cơ sở. Bước quy nạp thường sử dụng chính hệ thức truy hồi để liên hệ \(a_{k+1}\) với \(a_k\).

## 4. Quy trình dự đoán rồi chứng minh nghiệm truy hồi

Một cách làm có hệ thống gồm các bước:

1. **Đọc miền chỉ số và điều kiện đầu.** Xác định dãy bắt đầu ở \(0\) hay \(1\), và truy hồi có hiệu lực từ chỉ số nào.
2. **Tính vài giá trị đầu.** Dùng chúng để phát hiện hiệu, tỉ số hoặc mẫu lặp.
3. **Khai triển truy hồi.** Viết một vài bước để thấy thành phần nào được cộng hoặc nhân lặp lại.
4. **Đề xuất công thức.** Dự đoán dạng tuyến tính, đa thức, lũy thừa hoặc dạng khác phù hợp với cấu trúc.
5. **Thử công thức ở các chỉ số nhỏ.** Nếu sai, sửa giả thuyết trước khi chứng minh.
6. **Đặt mệnh đề quy nạp.** Phát biểu chính xác điều cần chứng minh, chẳng hạn \(P(n):a_n=3n+2\).
7. **Chứng minh cơ sở và bước quy nạp.** Dùng điều kiện đầu và hệ thức truy hồi.
8. **Kết luận đúng miền chỉ số.** Ghi rõ công thức đã được chứng minh với mọi \(n\geq n_0\).

Thử các giá trị đầu là bước kiểm tra lỗi tính toán và hỗ trợ tìm công thức. Nó không thay thế chứng minh tổng quát.

## 5. Ví dụ 1: truy hồi cộng hằng số

Cho dãy:

\[
a_0=2,\qquad a_n=a_{n-1}+3\quad(n\geq1).
\]

Các số hạng đầu:

\[
2,\ 5,\ 8,\ 11,\ 14,\ldots
\]

Mỗi bước tăng \(3\), nên dự đoán:

\[
\boxed{a_n=3n+2.}
\]

### Chứng minh bằng quy nạp

Đặt \(P(n)\) là mệnh đề \(a_n=3n+2\).

**Cơ sở \(n=0\):**

\[
a_0=2=3\cdot0+2.
\]

Vậy \(P(0)\) đúng.

**Bước quy nạp:** giả sử \(P(k)\) đúng, tức là:

\[
a_k=3k+2.
\]

Theo hệ thức truy hồi:

\[
\begin{aligned}
a_{k+1}
&=a_k+3\\
&=(3k+2)+3\\
&=3(k+1)+2.
\end{aligned}
\]

Vậy \(P(k+1)\) đúng. Theo nguyên lý quy nạp:

\[
\boxed{a_n=3n+2\quad\text{với mọi }n\geq0.}
\]

## 6. Ví dụ 2: truy hồi tạo ra bình phương

Cho:

\[
a_0=0,\qquad a_n=a_{n-1}+2n-1\quad(n\geq1).
\]

Tính một số giá trị:

\[
\begin{aligned}
a_0&=0,\\
a_1&=0+1=1,\\
a_2&=1+3=4,\\
a_3&=4+5=9,\\
a_4&=9+7=16.
\end{aligned}
\]

Ta nhận được dãy \(0,1,4,9,16,\ldots\), gợi ý:

\[
\boxed{a_n=n^2.}
\]

### Chứng minh bằng quy nạp

Đặt \(P(n):a_n=n^2\).

**Cơ sở \(n=0\):**

\[
a_0=0=0^2.
\]

**Bước quy nạp:** giả sử \(a_k=k^2\). Khi đó:

\[
\begin{aligned}
a_{k+1}
&=a_k+2(k+1)-1\\
&=k^2+2k+1\\
&=(k+1)^2.
\end{aligned}
\]

Vậy \(P(k+1)\) đúng. Suy ra:

\[
\boxed{a_n=n^2\quad\text{với mọi }n\geq0.}
\]

Ví dụ này cho thấy một dãy có hiệu cấp một là các số lẻ liên tiếp có thể dẫn đến công thức bình phương. Bước quy nạp kiểm chứng chính xác dự đoán đó.

## 7. Ví dụ 3: truy hồi nhân với hằng số và cộng thêm hằng số

Cho:

\[
a_0=1,\qquad a_n=3a_{n-1}+2\quad(n\geq1).
\]

Các giá trị đầu là:

\[
1,\ 5,\ 17,\ 53,\ 161,\ldots
\]

Ta có thể thử nhận ra biểu thức \(a_n+1\):

\[
a_n+1=3a_{n-1}+3=3(a_{n-1}+1).
\]

Như vậy dãy \(b_n=a_n+1\) thỏa:

\[
b_0=2,\qquad b_n=3b_{n-1}.
\]

Đây là cấp số nhân, nên dự đoán \(b_n=2\cdot3^n\). Suy ra:

\[
\boxed{a_n=2\cdot3^n-1.}
\]

### Chứng minh bằng quy nạp

Đặt \(P(n):a_n=2\cdot3^n-1\).

**Cơ sở \(n=0\):**

\[
a_0=1=2\cdot3^0-1.
\]

**Bước quy nạp:** giả sử:

\[
a_k=2\cdot3^k-1.
\]

Áp dụng truy hồi:

\[
\begin{aligned}
a_{k+1}
&=3a_k+2\\
&=3(2\cdot3^k-1)+2\\
&=2\cdot3^{k+1}-1.
\end{aligned}
\]

Vậy \(P(k+1)\) đúng, nên công thức được chứng minh với mọi \(n\geq0\).

Mẹo biến đổi \(a_n+1\) giúp nhận ra cấu trúc nhân thuần nhất. Với truy hồi dạng \(a_n=ra_{n-1}+c\), đôi khi có thể chọn một hằng số dịch chuyển để biến dãy thành cấp số nhân. Dù dự đoán bằng cách nào, công thức cuối cùng vẫn cần được kiểm chứng.

## 8. Ví dụ 4: dự đoán tổng bằng một truy hồi

Đặt:

\[
S_n=\sum_{i=1}^{n}i,\qquad S_0=0.
\]

Từ định nghĩa tổng:

\[
S_n=S_{n-1}+n.
\]

Các giá trị đầu \(0,1,3,6,10,\ldots\) gợi ý công thức:

\[
\boxed{S_n=\frac{n(n+1)}{2}.}
\]

**Chứng minh bằng quy nạp:**

Đặt \(P(n):S_n=n(n+1)/2\).

Cơ sở:

\[
S_0=0=\frac{0(0+1)}{2}.
\]

Giả sử \(S_k=k(k+1)/2\). Khi đó:

\[
\begin{aligned}
S_{k+1}
&=S_k+(k+1)\\
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

Đây chính là công thức cần chứng minh tại \(k+1\). Do đó:

\[
\boxed{\sum_{i=1}^{n}i=\frac{n(n+1)}{2}\quad(n\geq0).}
\]

Ví dụ này minh họa cách dùng định nghĩa tổng để tạo truy hồi, dự đoán công thức đóng từ các giá trị đầu và xác nhận bằng quy nạp.

## 9. Khi truy hồi phụ thuộc vào nhiều số hạng trước

Không phải mọi truy hồi chỉ phụ thuộc vào \(a_{n-1}\). Ví dụ dãy Fibonacci được xác định bởi:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_n=F_{n-1}+F_{n-2}\quad(n\geq2).
\]

Các số hạng đầu là:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ldots
\]

Để chứng minh một tính chất của \(F_n\), ta thường cần biết đồng thời hai trường hợp trước. Khi đó **quy nạp mạnh** là công cụ tự nhiên.

### Quy nạp mạnh

Để chứng minh \(P(n)\) đúng với mọi \(n\geq n_0\), quy nạp mạnh gồm:

1. Chứng minh các trường hợp cơ sở cần thiết.
2. Giả sử \(P(j)\) đúng với mọi \(j\) từ \(n_0\) đến \(k\).
3. Dùng toàn bộ các giả thiết đó để chứng minh \(P(k+1)\).

Với truy hồi bậc hai như Fibonacci, cần chứng minh hai trường hợp đầu vì \(F_{k+1}\) sử dụng \(F_k\) và \(F_{k-1}\).

### Ví dụ chứng minh một cận cho Fibonacci

Ta chứng minh:

\[
F_n\leq2^{n-1}\quad\text{với mọi }n\geq1.
\]

**Cơ sở:** \(F_1=1\leq1=2^0\), và \(F_2=1\leq2=2^1\).

**Bước quy nạp mạnh:** giả sử với mọi \(j\) từ \(1\) đến \(k\), mệnh đề đúng, trong đó \(k\geq2\). Khi đó:

\[
\begin{aligned}
F_{k+1}
&=F_k+F_{k-1}\\
&\leq2^{k-1}+2^{k-2}\\
&=3\cdot2^{k-2}\\
&\leq4\cdot2^{k-2}\\
&=2^k.
\end{aligned}
\]

Vậy \(F_{k+1}\leq2^k\), hoàn tất bước quy nạp. Do đó cận trên được chứng minh.

Lưu ý: đây là một cận tăng trưởng, không phải công thức tường minh chính xác cho \(F_n\). Cần phân biệt việc dự đoán nghiệm bằng một công thức bằng nhau với việc chứng minh một bất đẳng thức bao trên hoặc bao dưới.

## 10. Dự đoán công thức cho số bước của thuật toán

Hệ thức truy hồi thường xuất hiện khi phân tích thuật toán đệ quy. Chẳng hạn, một thuật toán xử lý \(n\) phần tử bằng cách gọi một bài toán con kích thước \(n-1\) và thực hiện thêm \(c\) thao tác có thể có số thao tác:

\[
T(0)=d,\qquad T(n)=T(n-1)+c.
\]

Khai triển:

\[
T(n)=d+\underbrace{c+c+\cdots+c}_{n\text{ lần}}=d+cn.
\]

Ta dự đoán \(T(n)=d+cn\), rồi chứng minh bằng quy nạp giống ví dụ truy hồi cộng hằng số.

Nếu mỗi bước nhân số lượng công việc với một hệ số \(r\), ta có thể gặp:

\[
T(0)=d,\qquad T(n)=rT(n-1).
\]

Khi đó dự đoán \(T(n)=dr^n\). Quy nạp xác nhận công thức:

\[
T(k+1)=rT(k)=r(dr^k)=dr^{k+1}.
\]

Những công thức này giúp phân biệt tăng trưởng tuyến tính và tăng trưởng theo lũy thừa. Với truy hồi phức tạp hơn, việc tìm nghiệm có thể cần phương trình đặc trưng, cây đệ quy hoặc định lý Master; quy nạp vẫn là cách xác nhận một công thức hoặc cận đã dự đoán.

## 11. Kiểm tra giả thuyết bằng chương trình

Có thể viết chương trình tạo các giá trị đầu để phát hiện lỗi tính toán hoặc đánh giá một giả thuyết:

~~~python
def sequence_terms(count):
    values = [1]
    for _ in range(1, count):
        values.append(3 * values[-1] + 2)
    return values

terms = sequence_terms(8)
for n, value in enumerate(terms):
    predicted = 2 * (3 ** n) - 1
    assert value == predicted
~~~

Đoạn mã kiểm tra tám trường hợp đầu của truy hồi \(a_0=1\), \(a_n=3a_{n-1}+2\). Nó hữu ích để kiểm tra việc tính toán và phát hiện một công thức dự đoán sai sớm. Tuy nhiên, chương trình hữu hạn chỉ kiểm tra hữu hạn trường hợp; nó không chứng minh mệnh đề đúng với mọi số nguyên không âm. Chứng minh quy nạp cung cấp lập luận tổng quát đó.

## 12. Những lỗi thường gặp khi dự đoán và chứng minh

- **Coi vài giá trị đầu là bằng chứng đầy đủ:** nhiều dãy khác nhau có thể trùng nhau ở một số hữu hạn vị trí.
- **Quên chỉ số bắt đầu:** công thức đúng từ \(n=1\) có thể không đúng tại \(n=0\); phải kiểm tra đúng miền.
- **Thiếu điều kiện đầu:** một hệ thức truy hồi thường chưa xác định duy nhất dãy nếu thiếu đủ giá trị ban đầu.
- **Dùng sai giả thiết quy nạp:** trong bước quy nạp, chỉ được giả sử mệnh đề ở \(k\) (hoặc các chỉ số trước \(k+1\) trong quy nạp mạnh) đúng theo phát biểu.
- **Chứng minh vòng tròn:** không được dùng chính kết luận \(P(k+1)\) như một giả thiết để chứng minh \(P(k+1)\).
- **Quên một trường hợp cơ sở:** truy hồi bậc hai thường cần ít nhất hai giá trị đầu.
- **Nhầm công thức chính xác với cận:** \(a_n= f(n)\) mạnh hơn \(a_n\leq f(n)\); phải chứng minh đúng loại phát biểu đã nêu.
- **Bỏ qua miền xác định:** công thức có mẫu số, căn hoặc lũy thừa cần được xét trên miền mà biểu thức có nghĩa.

## 13. Quy trình kiểm chứng một nghiệm dự đoán

Giả sử cần chứng minh công thức \(a_n=f(n)\) cho một dãy được cho bằng truy hồi:

1. Viết mệnh đề \(P(n)\) dưới dạng \(a_n=f(n)\), kèm miền chỉ số.
2. Thay chỉ số đầu vào công thức và so sánh với điều kiện ban đầu.
3. Giả sử \(a_k=f(k)\).
4. Dùng hệ thức truy hồi để biểu diễn \(a_{k+1}\) theo các giá trị trước.
5. Thay giả thiết quy nạp vào biểu thức vừa có.
6. Biến đổi đại số để thu được \(f(k+1)\).
7. Kết luận bằng nguyên lý quy nạp.

Với truy hồi phụ thuộc nhiều số hạng, hãy dùng quy nạp mạnh hoặc thiết kế mệnh đề quy nạp đủ mạnh để bao phủ mọi giá trị cần dùng.

## 14. Bài tập tự kiểm tra

**Bài 1.** Cho \(a_0=5\), \(a_n=a_{n-1}+2\) với \(n\geq1\). Dự đoán công thức tường minh và chứng minh bằng quy nạp.

**Bài 2.** Cho \(b_0=1\), \(b_n=b_{n-1}+2n+1\) với \(n\geq1\). Tính năm số hạng đầu, dự đoán công thức và chứng minh.

**Bài 3.** Cho \(c_0=2\), \(c_n=2c_{n-1}\) với \(n\geq1\). Dự đoán nghiệm và chứng minh.

**Bài 4.** Cho \(S_0=0\), \(S_n=S_{n-1}+n\). Dự đoán công thức cho \(S_n\) và kiểm chứng bằng quy nạp.

**Bài 5.** Cho \(F_0=0,F_1=1,F_n=F_{n-1}+F_{n-2}\). Vì sao cần hai trường hợp cơ sở khi dùng quy nạp để chứng minh tính chất cho mọi \(n\geq1\)?

**Bài 6.** Một thuật toán có số thao tác \(T(0)=4\), \(T(n)=T(n-1)+7\). Dự đoán \(T(n)\), rồi chứng minh công thức.

### Đáp án gợi ý

1. \(a_n=2n+5\). Cơ sở \(a_0=5\). Nếu \(a_k=2k+5\), thì \(a_{k+1}=a_k+2=2k+7=2(k+1)+5\).
2. Các số hạng đầu: \(1,4,9,16,25\). Dự đoán \(b_n=(n+1)^2\). Cơ sở \(b_0=1\). Nếu \(b_k=(k+1)^2\), thì \(b_{k+1}=b_k+2(k+1)+1=(k+2)^2\).
3. \(c_n=2^{n+1}\). Cơ sở \(c_0=2=2^1\). Nếu \(c_k=2^{k+1}\), thì \(c_{k+1}=2c_k=2^{k+2}\).
4. \(S_n=n(n+1)/2\). Cơ sở \(S_0=0\). Nếu \(S_k=k(k+1)/2\), thì \(S_{k+1}=S_k+k+1=(k+1)(k+2)/2\).
5. Vì công thức \(F_n\) sử dụng đồng thời \(F_{n-1}\) và \(F_{n-2}\). Để bắt đầu bước quy nạp đầu tiên có đủ dữ liệu, phải xác nhận hai trường hợp đầu \(F_0,F_1\) (hoặc hai chỉ số đầu trong miền đang xét).
6. \(T(n)=4+7n\). Cơ sở \(T(0)=4\). Nếu \(T(k)=4+7k\), thì \(T(k+1)=T(k)+7=4+7(k+1)\).

## Kết luận

Dự đoán nghiệm của một hệ thức truy hồi bắt đầu bằng việc tính các giá trị đầu, quan sát sai phân hoặc tỉ số, và khai triển truy hồi để nhận ra mẫu. Những quan sát này tạo giả thuyết chứ chưa chứng minh công thức. Quy nạp toán học xác nhận công thức bằng cách kiểm tra trường hợp cơ sở và chứng minh mỗi trường hợp kéo theo trường hợp kế tiếp. Khi truy hồi phụ thuộc nhiều số hạng trước, quy nạp mạnh thường phù hợp hơn. Cách làm này giúp kiểm chứng công thức của dãy, tổng và số thao tác trong thuật toán một cách có hệ thống.
