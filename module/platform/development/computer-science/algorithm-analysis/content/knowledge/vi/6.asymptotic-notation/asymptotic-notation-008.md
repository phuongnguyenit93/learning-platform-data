# Ký hiệu tiệm cận

## Bỏ hằng số và số hạng bậc thấp trong đúng điều kiện

Khi phân tích thuật toán, ta thường rút gọn biểu thức thời gian như:

\[
T(n)=7n^2+4n+20
\]

thành:

\[
T(n)=\Theta(n^2)
\]

Phép rút gọn này dựa trên việc bỏ hệ số hằng số và các số hạng có tốc độ tăng chậm hơn số hạng chi phối. Tuy nhiên, đây là kết luận về hành vi khi kích thước đầu vào đủ lớn, không phải quy tắc xóa tùy ý mọi con số hoặc mọi số hạng trong biểu thức. Hằng số phải thực sự độc lập với kích thước đầu vào, các số hạng phải được xét trên cùng miền biến và không được bỏ qua sự triệt tiêu đại số.

Bài học thuộc chương **Ký hiệu tiệm cận** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Giải thích vì sao hệ số hằng số không làm thay đổi bậc tăng trưởng tiệm cận.
- Xác định khi nào một số hạng có thể được bỏ qua so với số hạng khác.
- Phân biệt O, Ω và Θ khi rút gọn biểu thức.
- Kiểm tra điều kiện về miền biến, tính không âm và tính độc lập của hằng số.
- Nhận diện các trường hợp không được bỏ số hạng, đặc biệt khi có triệt tiêu hoặc nhiều tham số cùng thay đổi.
- Phân biệt kết luận tiệm cận với thời gian chạy thực tế trên đầu vào hữu hạn.

## 1. Ý nghĩa của việc bỏ hằng số và số hạng bậc thấp

Ký hiệu tiệm cận mô tả tốc độ tăng của hàm khi kích thước đầu vào tiến đến vô hạn. Khi so sánh hai hàm, ta quan tâm hàm nào tăng nhanh hơn về lâu dài, thay vì giá trị chính xác của chúng tại một đầu vào nhỏ.

Xét:

\[
T_1(n)=5n^2+3n+8
\]

và:

\[
T_2(n)=100n^2+900n+500
\]

Cả hai hàm đều có số hạng bậc cao nhất là n². Khi n đủ lớn, các số hạng tuyến tính và hằng số trở nên nhỏ so với n². Hệ số 5 và 100 làm thay đổi độ lớn thời gian, nhưng không thay đổi bậc tăng trưởng.

Vì vậy:

\[
T_1(n)=\Theta(n^2),\qquad
T_2(n)=\Theta(n^2)
\]

Ta nói hai hàm có cùng bậc tiệm cận, dù giá trị của chúng có thể rất khác nhau ở một kích thước đầu vào cụ thể.

Có hai thao tác rút gọn thường gặp:

1. **Bỏ hệ số nhân dương cố định:** \(7n^2\) và \(n^2\) có cùng bậc tiệm cận.
2. **Bỏ số hạng bậc thấp:** \(n^2+4n+20\) và \(n^2\) có cùng bậc tiệm cận.

Cả hai đều cần được hiểu trong giới hạn n đủ lớn và theo đúng loại ký hiệu đang dùng.

## 2. Định nghĩa hình thức của O, Ω và Θ

Để biết chính xác khi nào được rút gọn, hãy bắt đầu từ định nghĩa.

Trong phần này, n là số nguyên dương và các hàm được xét trên miền n đủ lớn. Với các hàm không âm, ta có các định nghĩa sau.

### 2.1. Cận trên Big-O

Ta viết:

\[
f(n)=O(g(n))
\]

nếu tồn tại hai hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\]

với mọi \(n\ge n_0\).

Big-O nói rằng f tăng không nhanh hơn g quá một hệ số hằng số, kể từ một ngưỡng đủ lớn. Nó biểu diễn cận trên tiệm cận.

Ví dụ:

\[
3n+10=O(n)
\]

Với n >= 1, ta có 10 <= 10n, nên:

\[
3n+10\le 13n
\]

Có thể chọn c = 13 và n₀ = 1.

### 2.2. Cận dưới Big-Omega

Ta viết:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại hai hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le c\,g(n)\le f(n)
\]

với mọi \(n\ge n_0\).

Big-Omega cho biết f tăng ít nhất nhanh bằng g, bỏ qua hệ số nhân cố định.

Ví dụ:

\[
3n^2+5n+1=\Omega(n^2)
\]

Với n >= 1, các số hạng còn lại không âm, nên:

\[
3n^2+5n+1\ge 3n^2
\]

Ta có thể chọn c = 3 và n₀ = 1.

### 2.3. Cùng bậc Big-Theta

Ta viết:

\[
f(n)=\Theta(g(n))
\]

khi tồn tại các hằng số \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\]

với mọi \(n\ge n_0\).

Tương đương, f vừa là O(g), vừa là Ω(g). Đây là cách nói hai hàm có cùng bậc tăng trưởng tiệm cận.

Ví dụ:

\[
7n^2+4n+20=\Theta(n^2)
\]

Với n >= 1:

\[
7n^2
\le
7n^2+4n+20
\]

và do n <= n², 1 <= n²:

\[
7n^2+4n+20
\le
7n^2+4n^2+20n^2
=31n^2
\]

Vì vậy, có thể chọn c₁ = 7, c₂ = 31 và n₀ = 1.

### 2.4. Ba ký hiệu không thể thay thế tùy ý

Một hàm có thể có nhiều cận trên Big-O. Chẳng hạn:

\[
n=O(n),\quad n=O(n^2),\quad n=O(n^3)
\]

Tất cả đều đúng, nhưng O(n) là cận trên chặt hơn trong các lựa chọn này. Nếu muốn mô tả đúng bậc tăng trưởng, thường dùng Θ:

\[
n=\Theta(n)
\]

Không nên viết \(n=\Theta(n^2)\), vì n không có cận dưới cùng bậc với n².

Khi nói “bỏ hệ số và số hạng bậc thấp”, kết luận thường là Θ của số hạng chi phối, với giả định hàm chi phí không âm và số hạng đó thực sự tồn tại sau khi rút gọn.

## 3. Vì sao hệ số hằng số có thể được bỏ qua?

Xét hàm:

\[
f(n)=c\,n^p
\]

với c > 0 và p cố định. Ta có:

\[
f(n)=\Theta(n^p)
\]

vì có thể chọn cả cận trên và cận dưới bằng các bội hằng số của n^p.

Ví dụ:

\[
1000n=\Theta(n)
\]

\[
0.001n^3=\Theta(n^3)
\]

\[
42=\Theta(1)
\]

Hệ số 1000 hay 0,001 có thể ảnh hưởng rất lớn đến thời gian chạy thực tế, nhưng không thay đổi số mũ của n trong mô hình tiệm cận.

### 3.1. Hằng số phải độc lập với n

Điều kiện quan trọng là c phải là hằng số không phụ thuộc n.

Nếu một hệ số thực ra là một tham số thay đổi theo đầu vào, ta không thể tự động bỏ nó. Ví dụ:

\[
T(n,m)=m n^2
\]

Nếu m cố định trong toàn bộ bài toán, có thể xem m là hằng số và viết Θ(n²) theo n. Nhưng nếu m cũng tăng theo n, nó ảnh hưởng đến bậc tổng thể.

- Nếu m = 5, thì \(T(n,m)=\Theta(n^2)\).
- Nếu m = n, thì \(T(n,m)=\Theta(n^3)\).
- Nếu m = n², thì \(T(n,m)=\Theta(n^4)\).

Do đó, phải xác định tham số nào được giữ cố định trước khi rút gọn.

### 3.2. Hằng số cộng và hằng số nhân

Hằng số cộng như 20 trong:

\[
n^2+20
\]

là một số hạng bậc thấp hơn n². Hằng số nhân như 20 trong:

\[
20n^2
\]

là hệ số của số hạng chính. Cả hai đều không làm thay đổi bậc Θ(n²), nhưng lý do toán học hơi khác nhau:

- Hệ số nhân được hấp thụ vào các hằng số c₁, c₂ trong định nghĩa Θ.
- Hằng số cộng được chặn bởi một bội của n² khi n đủ lớn.

### 3.3. Cơ số của logarit

Với hai cơ số cố định a, b > 1:

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Do \(1/\log_b a\) là hằng số dương:

\[
\log_a n=\Theta(\log_b n)
\]

Vì vậy, trong phân tích tiệm cận thường viết O(log n) hoặc Θ(log n) mà không cần ghi cơ số, miễn cơ số là hằng số lớn hơn 1.

Nếu cơ số thay đổi theo n, không được áp dụng kết luận này như thể hệ số vẫn cố định.

## 4. Vì sao số hạng bậc thấp có thể được bỏ qua?

Một hàm f là bậc thấp hơn g theo nghĩa tiệm cận nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

Khi đó, ta viết:

\[
f(n)=o(g(n))
\]

Ký hiệu little-o diễn đạt rằng f nhỏ hơn g một cách tiệm cận: tỷ lệ f/g tiến về 0.

Nếu:

\[
T(n)=g(n)+f(n)
\]

với g(n) dương và f(n) = o(g(n)), thì:

\[
T(n)=\Theta(g(n))
\]

với điều kiện tổng được xét trên miền đủ lớn và không có thành phần khác làm thay đổi kết luận.

Ví dụ:

\[
n=o(n^2)
\]

vì:

\[
\lim_{n\to\infty}\frac{n}{n^2}
=
\lim_{n\to\infty}\frac{1}{n}
=0
\]

Tương tự:

\[
1=o(n),\qquad
n^2=o(n^3),\qquad
n\log n=o(n^2)
\]

Các quan hệ này giải thích tại sao có thể bỏ số hạng tuyến tính khi số hạng chính là bậc hai.

### 4.1. Ví dụ với đa thức

Xét:

\[
T(n)=4n^3+10n^2+100n+500
\]

Chia từng số hạng cho n³:

\[
\frac{T(n)}{n^3}
=
4+\frac{10}{n}+\frac{100}{n^2}+\frac{500}{n^3}
\]

Khi n tiến đến vô hạn:

\[
\lim_{n\to\infty}\frac{T(n)}{n^3}=4
\]

Giới hạn là một hằng số dương hữu hạn, nên:

\[
T(n)=\Theta(n^3)
\]

Các số hạng n², n và hằng số 500 đều có tỷ lệ tiến về 0 so với n³.

### 4.2. Quy tắc số hạng chi phối của đa thức

Với đa thức:

\[
P(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0
\]

nếu \(a_d\ne0\), thì:

\[
P(n)\sim a_dn^d
\]

nghĩa là tỷ số hai vế tiến về 1 khi n tiến đến vô hạn, sau khi lấy đúng số hạng dẫn đầu ở vế phải.

Về độ lớn:

\[
|P(n)|=\Theta(n^d)
\]

Nếu \(a_d>0\), P(n) dương với n đủ lớn và:

\[
P(n)=\Theta(n^d)
\]

Đối với hàm thời gian hoặc số thao tác, P thường phải không âm. Nếu hệ số dẫn đầu âm, đa thức cuối cùng sẽ âm, nên nó không thể là số thao tác chạy thực tế trên toàn miền n đủ lớn; cần kiểm tra lại mô hình hoặc biểu thức.

## 5. Cách xác định số hạng chi phối

Với các hàm tăng trưởng phổ biến, thứ tự thường gặp khi n đủ lớn là:

\[
1
\prec
\log n
\prec
n^\alpha
\prec
n^\beta
\prec
n^\gamma
\prec
c^n
\prec
n!
\]

với \(0<\alpha<\beta<\gamma\) và c > 1 cố định. Ký hiệu \(\prec\) ở đây chỉ tốc độ tăng chậm hơn theo nghĩa tỷ số tiến về 0.

Một số quan hệ thường dùng:

- \(\log n=o(n^\epsilon)\) với mọi hằng số \(\epsilon>0\).
- \(n^a=o(n^b)\) nếu a < b là các hằng số cố định.
- \(n^k=o(c^n)\) với k cố định và c > 1.
- \(c^n=o(n!)\) với c cố định dương.

### 5.1. So sánh hai lũy thừa

Xét:

\[
f(n)=8n^4+100n^3
\]

Tỷ số của số hạng bậc ba với số hạng bậc bốn là:

\[
\frac{100n^3}{8n^4}=\frac{12.5}{n}\to0
\]

Vì vậy:

\[
f(n)=\Theta(n^4)
\]

### 5.2. So sánh n log n với n bình phương

Xét:

\[
f(n)=3n^2+20n\log n
\]

Ta có:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\to0
\]

nên:

\[
f(n)=\Theta(n^2)
\]

### 5.3. So sánh đa thức với hàm mũ

Xét:

\[
f(n)=n^5+2^n
\]

Hàm mũ \(2^n\) tăng nhanh hơn mọi đa thức bậc cố định, nên:

\[
f(n)=\Theta(2^n)
\]

Kết luận này đúng khi n đủ lớn. Ở những giá trị n nhỏ, n⁵ có thể lớn hơn 2ⁿ; điều đó không làm thay đổi quan hệ tiệm cận.

## 6. Điều kiện không được bỏ qua: triệt tiêu đại số

Không thể chọn số hạng có bậc cao nhất trong biểu thức chưa được rút gọn rồi mặc nhiên kết luận đó là số hạng chi phối. Các số hạng cùng bậc có thể triệt tiêu nhau.

Ví dụ:

\[
f(n)=n^2-n^2+3n+1
\]

Nếu nhìn từng số hạng, ta thấy có hai số hạng bậc hai. Nhưng chúng triệt tiêu hoàn toàn:

\[
f(n)=3n+1
\]

Do đó:

\[
f(n)=\Theta(n)
\]

không phải Θ(n²).

Một ví dụ khác:

\[
g(n)=5n^3-2n^3+4n
\]

Gộp các số hạng cùng bậc:

\[
g(n)=3n^3+4n
\]

nên:

\[
g(n)=\Theta(n^3)
\]

Quy trình đúng là:

1. Khai triển biểu thức nếu cần.
2. Gom các số hạng cùng bậc.
3. Thực hiện phép cộng hoặc triệt tiêu hệ số.
4. Tìm bậc cao nhất còn hệ số khác 0.
5. Kiểm tra dấu và tính không âm trên miền đang xét.
6. Sau đó mới bỏ các số hạng bậc thấp.

### 6.1. Triệt tiêu trong hiệu hai tổng

Xét:

\[
\sum_{i=1}^{n}i^2-\sum_{i=1}^{n}i^2+n
\]

Hai tổng bình phương triệt tiêu hoàn toàn, kết quả còn n. Nếu chỉ chọn số hạng bậc cao nhất của mỗi tổng mà không thực hiện phép trừ, ta sẽ kết luận sai.

Trong phân tích thuật toán, số thao tác thường được cộng lại và không âm, nên triệt tiêu âm dương ít xuất hiện trong mô hình đếm trực tiếp. Tuy nhiên, khi biến đổi đại số, tính hiệu hai hàm hoặc giải hệ thức, việc kiểm tra triệt tiêu vẫn rất quan trọng.

### 6.2. Hệ số dẫn đầu bằng 0

Trong biểu thức đa thức, nếu hệ số của bậc cao nhất dự kiến bằng 0 sau khi gom nhóm, bậc thực tế thấp hơn.

Ví dụ:

\[
P(n)=(a-2)n^4+5n^2
\]

- Nếu a khác 2, bậc dẫn đầu là 4.
- Nếu a = 2, số hạng bậc bốn biến mất và biểu thức còn \(5n^2\), có bậc 2.

Nếu a là một hằng số được xác định trước, có thể xét từng trường hợp. Nếu a thay đổi theo n, cần phân tích biểu thức theo quan hệ giữa a và n.

## 7. Hằng số lớn có thể quan trọng trong thực tế

Ký hiệu tiệm cận bỏ qua hệ số cố định và ngưỡng hữu hạn. Điều này không có nghĩa các hệ số đó vô nghĩa khi triển khai.

Xét hai thuật toán:

\[
T_A(n)=n^2
\]

\[
T_B(n)=1000n
\]

Thuật toán A có bậc Θ(n²), còn B có bậc Θ(n). Về lâu dài, B tăng chậm hơn. Nhưng để biết tại kích thước nào B bắt đầu nhanh hơn A, ta giải:

\[
n^2=1000n
\]

Với n > 0:

\[
n=1000
\]

- Khi n < 1000, \(n^2<1000n\), nên mô hình đơn giản dự đoán A ít thao tác hơn.
- Khi n > 1000, \(n^2>1000n\), nên B ít thao tác hơn.
- Tại n = 1000, hai biểu thức bằng nhau.

Ví dụ này cho thấy hệ số có thể quyết định lựa chọn ở kích thước thực tế dù không đổi bậc tiệm cận.

### 7.1. Ngưỡng đủ lớn có thể rất lớn

Xét:

\[
T_1(n)=n^2
\]

\[
T_2(n)=10^6n
\]

Về tiệm cận, T₁ thuộc Θ(n²), T₂ thuộc Θ(n), nên T₂ tăng chậm hơn. Nhưng hai biểu thức chỉ đổi thứ tự tại n = 1.000.000.

Một thuật toán có bậc tốt hơn có thể chưa nhanh hơn trong phạm vi đầu vào mà hệ thống thực sự xử lý. Khi cần lựa chọn triển khai, nên kết hợp phân tích tiệm cận với hằng số thực tế, cấu trúc dữ liệu, cache và phép đo.

### 7.2. Hằng số trong mô hình không phải luôn là chi phí nhỏ

Một thao tác có thể được mô hình là O(1), nhưng thời gian thực tế của nó có thể lớn hơn nhiều thao tác O(1) khác. Ví dụ, truy cập RAM, phép chia số nguyên, cấp phát bộ nhớ và tra cứu bảng băm đều có thể được mô tả bằng cận hằng số trong một mô hình trừu tượng phù hợp, nhưng chi phí thực tế không giống nhau.

Vì vậy, bỏ hằng số là công cụ so sánh tốc độ tăng, không phải phép dự đoán thời gian chạy chính xác.

## 8. Khi có nhiều tham số đầu vào

Quy tắc bỏ hằng số chỉ áp dụng cho tham số được xem là cố định. Nếu nhiều tham số cùng tăng, cần giữ chúng trong biểu thức hoặc nêu quan hệ giữa chúng.

Xét:

\[
T(n,m)=n^2+nm+m^2
\]

Không thể chỉ viết Θ(n²) nếu không biết m liên hệ thế nào với n.

Một số trường hợp:

- Nếu m = O(n), thì \(T(n,m)=\Theta(n^2)\).
- Nếu m = n², thì \(T(n,m)=\Theta(n^4)\).
- Nếu n và m độc lập, nên giữ biểu thức hai biến hoặc dùng một dạng tương đương phù hợp như \(\Theta(n^2+nm+m^2)\).

### 8.1. Khi một tham số thực sự cố định

Nếu m là một hằng số, ví dụ m = 10, thì:

\[
T(n,m)=n^2+10n+100
\]

và:

\[
T(n,m)=\Theta(n^2)
\]

Nhưng nếu m được nhập từ đầu vào và có thể tăng, không được hấp thụ m vào hằng số.

### 8.2. Dùng điều kiện ràng buộc để rút gọn

Nếu đề bài cho:

\[
1\le m\le n
\]

thì:

\[
nm\le n^2,\qquad m^2\le n^2
\]

Với các số hạng không âm:

\[
n^2+nm+m^2=\Theta(n^2)
\]

Điều kiện m <= n là căn cứ hợp lệ để rút gọn. Không có điều kiện này, kết luận có thể sai.

### 8.3. Kích thước tổng đầu vào

Trong một số bài toán, kích thước đầu vào được định nghĩa là tổng số phần tử n + m. Khi đó có thể đặt:

\[
N=n+m
\]

và phân tích theo N. Nhưng cần chứng minh cận theo N tương đương với biểu thức ban đầu trên miền xét. Việc đổi tên tham số không tự động làm các tham số độc lập biến mất.

## 9. Hằng số ẩn trong ký pháp tiệm cận

Khi viết:

\[
f(n)=O(g(n))
\]

ta không biết chính xác hằng số c và ngưỡng n₀ từ ký hiệu đó. Chúng tồn tại theo định nghĩa, nhưng có thể lớn.

Ví dụ, một hàm có thể là O(n) dù phải đến n = một triệu mới thỏa cận \(f(n)\le 100n\). Cận vẫn đúng về mặt tiệm cận, nhưng ít hữu ích để dự đoán hiệu năng ở đầu vào nhỏ.

Khi so sánh hai thuật toán, cần hiểu ba lớp thông tin:

1. **Bậc tiệm cận:** cho biết tốc độ tăng về lâu dài.
2. **Hệ số và ngưỡng:** ảnh hưởng đến thời điểm cận trở nên hữu ích.
3. **Mô hình chi phí:** xác định thao tác nào được tính là một đơn vị.

Một lời giải tốt nên nêu bậc tiệm cận cho so sánh tổng quát và cung cấp thêm số phép toán, hệ số hoặc kết quả đo khi quyết định thực tế cần độ chính xác cao.

## 10. Rút gọn biểu thức trong các tình huống thường gặp

### 10.1. Tổng của các số hạng không âm

Nếu \(f_i(n)\ge0\) với mọi i, chỉ có hữu hạn số hạng và hàm lớn nhất trong chúng dương với n đủ lớn, thì:

\[
\sum_{i=1}^{k}f_i(n)
=
\Theta\left(\max_i f_i(n)\right)
\]

khi các hàm và số hạng được xét trên miền thích hợp và k cố định.

Ví dụ:

\[
T(n)=n^3+5n^2+20n+100
\]

Số hạng lớn nhất là n³, nên:

\[
T(n)=\Theta(n^3)
\]

Điều kiện không âm giúp tránh triệt tiêu giữa các số hạng.

### 10.2. Tổng có số hạng phụ thuộc n

Nếu số lượng số hạng cũng tăng theo n, không thể áp dụng quy tắc “chọn số hạng lớn nhất” mà không tính số lần cộng.

Ví dụ:

\[
\underbrace{n+n+\cdots+n}_{n\text{ số hạng}}=n^2
\]

Mỗi số hạng có độ lớn n, nhưng có n số hạng. Tổng tăng thành n².

Đây chính là lý do vòng lặp lồng nhau phải được biểu diễn bằng tổng: số lượt của vòng trong thay đổi hoặc số lần cộng tăng theo n.

### 10.3. Phép nhân các hàm

Nếu:

\[
f(n)=\Theta(n^a),\qquad
g(n)=\Theta(n^b)
\]

với a, b cố định và các hàm không âm, thì:

\[
f(n)g(n)=\Theta(n^{a+b})
\]

Ví dụ:

\[
(3n^2+2n)(5n+1)=\Theta(n^3)
\]

Có thể xác định bậc bằng cách cộng số mũ của hai thừa số chi phối, sau khi kiểm tra không có triệt tiêu bất thường.

### 10.4. Phép chia các hàm

Nếu:

\[
f(n)=\Theta(n^a),\qquad
g(n)=\Theta(n^b)
\]

và g(n) dương trên miền đủ lớn, thì:

\[
\frac{f(n)}{g(n)}=\Theta(n^{a-b})
\]

Ví dụ:

\[
\frac{n^3+2n}{4n^2+1}=\Theta(n)
\]

Vì tử số có bậc 3 và mẫu số có bậc 2.

### 10.5. Hàm có floor và ceiling

Phép làm tròn xuống hoặc lên thường không làm đổi bậc của một hàm tăng không bị chặn.

Ví dụ:

\[
\lfloor n/2\rfloor=\Theta(n)
\]

và:

\[
\lceil\log_2 n\rceil=\Theta(\log n)
\]

Tuy nhiên, khi đếm số lượt vòng lặp chính xác, floor và ceiling vẫn cần được giữ lại cho đến khi xác định được số lượt.

## 11. Những trường hợp không được rút gọn máy móc

Có một số tình huống cần dừng lại và kiểm tra trước khi bỏ hằng số hoặc số hạng.

### 11.1. Hệ số phụ thuộc đầu vào

\[
T(n)=n^2+n\cdot a(n)
\]

Nếu a(n) = n³, số hạng thứ hai là n⁴ và chi phối. Không thể xem a(n) là hằng số.

### 11.2. Tham số có thể bằng 0

\[
T(n,m)=mn^2+n
\]

Nếu m là một hằng số dương, số hạng mn² chi phối. Nhưng nếu m có thể bằng 0, hoặc thay đổi theo n, phải xét các trường hợp tương ứng.

### 11.3. Số hạng triệt tiêu

\[
n^3-n^3+n^2=n^2
\]

Phải rút gọn đại số trước khi chọn bậc.

### 11.4. Hàm không không âm

\[
f(n)=n^2-n^3
\]

Với n đủ lớn, f(n) âm. Độ lớn tuyệt đối của nó là Θ(n³), nhưng f không thể là số thao tác chạy nếu số thao tác phải không âm. Cần phân biệt phân tích độ lớn của hàm với mô hình chi phí.

### 11.5. Miền đầu vào hữu hạn

Ký hiệu tiệm cận xét hành vi khi n tiến đến vô hạn. Nếu n chỉ có thể nằm trong một miền hữu hạn nhỏ, mọi kết luận tiệm cận có thể ít ý nghĩa thực tế. Khi đó nên so sánh trực tiếp các giá trị trong miền cho phép.

### 11.6. Tham số bị ràng buộc theo cách đặc biệt

Nếu m = log n, m = n^0.1 hoặc m = 2^n, biểu thức hai biến phải được thay thế bằng quan hệ đã cho trước khi rút gọn.

## 12. Quy trình rút gọn một hàm thời gian

Khi nhận được biểu thức chi phí, hãy làm theo trình tự:

1. Xác định biến kích thước đầu vào và giới hạn miền của nó.
2. Ghi rõ tham số nào là hằng số, tham số nào có thể thay đổi.
3. Khai triển hoặc biến đổi biểu thức để nhìn thấy các số hạng.
4. Gom các số hạng cùng bậc và thực hiện triệt tiêu đại số.
5. Kiểm tra hàm chi phí có không âm trên miền đủ lớn hay không.
6. Xác định số hạng chi phối bằng cách so sánh tỷ số hoặc dùng thứ tự tăng trưởng đã biết.
7. Bỏ các hệ số cố định và số hạng bậc thấp khi kết luận Θ, hoặc chỉ ghi O nếu chỉ cần cận trên.
8. Nêu rõ kết luận áp dụng cho n đủ lớn; nếu cần quyết định triển khai, xem thêm hệ số và ngưỡng thực tế.

Một ví dụ đầy đủ:

\[
T(n)=12n^3+40n^2+500n+900
\]

- Biến n là kích thước đầu vào.
- Các hệ số 12, 40, 500 và 900 là hằng số độc lập với n.
- Không có triệt tiêu giữa các số hạng.
- Hàm không âm với n không âm.
- Số hạng bậc cao nhất là 12n³.

Do đó:

\[
\boxed{T(n)=\Theta(n^3)}
\]

Nếu chỉ cần cận trên, ta cũng có thể viết \(T(n)=O(n^3)\). Nếu muốn mô tả đúng bậc tăng trưởng, Θ(n³) cung cấp cả cận trên và cận dưới.

## 13. Những lỗi thường gặp

1. **Bỏ mọi hằng số kể cả khi chúng phụ thuộc n.** Chỉ hằng số độc lập với kích thước đầu vào mới được hấp thụ.
2. **Nhầm Big-O với Big-Theta.** O là cận trên; Θ yêu cầu cả cận trên và cận dưới cùng bậc.
3. **Chọn số hạng bậc cao nhất trước khi gom nhóm.** Các số hạng cùng bậc có thể triệt tiêu.
4. **Cho rằng số hạng bậc thấp luôn không quan trọng ở mọi n.** Nó có thể lớn hơn số hạng chính trong phạm vi đầu vào thực tế.
5. **Bỏ một tham số đang thay đổi.** Cần giữ các biến độc lập hoặc dùng quan hệ ràng buộc được cung cấp.
6. **Không kiểm tra tính không âm của hàm chi phí.** Một đa thức có hệ số dẫn đầu âm có thể không biểu diễn số thao tác.
7. **Dùng quy tắc số hạng lớn nhất cho tổng có số lượng số hạng tăng theo n.** Phải tính cả số lần cộng.
8. **Coi hệ số hằng số là không ảnh hưởng đến hiệu năng thực tế.** Nó không đổi bậc tiệm cận nhưng có thể làm thay đổi lựa chọn ở kích thước hữu hạn.
9. **Quên điều kiện n đủ lớn.** Định nghĩa tiệm cận cho phép một ngưỡng n₀; không nhất thiết cận đúng từ n = 1.
10. **Dùng một kết luận tiệm cận ngoài miền đã giả định.** Nếu bài toán chỉ cho m <= n hoặc n >= 2, hãy ghi rõ điều kiện đó.

## 14. Bài tập tự kiểm tra

### Bài 1: Bỏ hệ số và số hạng bậc thấp

Rút gọn:

\[
T(n)=9n^2+12n+40
\]

**Đáp án:**

Hệ số 9 là hằng số dương. Các số hạng n và 40 có bậc thấp hơn n². Do đó:

\[
T(n)=\Theta(n^2)
\]

### Bài 2: So sánh n log n và n²

Rút gọn:

\[
T(n)=5n^2+100n\log n
\]

**Đáp án:**

Vì:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\to0
\]

nên n log n là số hạng bậc thấp hơn. Kết quả:

\[
T(n)=\Theta(n^2)
\]

### Bài 3: Phát hiện triệt tiêu

Xác định bậc của:

\[
T(n)=4n^3-4n^3+7n^2+2n
\]

**Đáp án:**

Hai số hạng bậc ba triệt tiêu. Biểu thức còn:

\[
T(n)=7n^2+2n
\]

Vì vậy:

\[
T(n)=\Theta(n^2)
\]

### Bài 4: Tham số không cố định

Cho:

\[
T(n,m)=mn^2+3n
\]

Nếu m = n, bậc thời gian theo n là bao nhiêu?

**Đáp án:**

Thay m = n:

\[
T(n,n)=n^3+3n
\]

Số hạng n³ chi phối, nên:

\[
T(n,n)=\Theta(n^3)
\]

Không được xem m là hằng số vì m thay đổi cùng n.

### Bài 5: Điều kiện ràng buộc hai tham số

Cho:

\[
T(n,m)=n^2+nm+m^2
\]

với \(1\le m\le n\). Rút gọn theo n.

**Đáp án:**

Vì m <= n nên nm <= n² và m² <= n². Mặt khác T(n,m) >= n². Do đó:

\[
n^2\le T(n,m)\le3n^2
\]

suy ra:

\[
T(n,m)=\Theta(n^2)
\]

### Bài 6: Cận trên hay cùng bậc?

Phát biểu nào đúng: \(n=O(n^2)\), \(n=\Omega(n^2)\), \(n=\Theta(n^2)\)?

**Đáp án:**

- \(n=O(n^2)\) đúng vì n không tăng nhanh hơn n².
- \(n=\Omega(n^2)\) sai vì n không lớn ít nhất bằng một bội dương cố định của n² khi n đủ lớn.
- \(n=\Theta(n^2)\) sai vì thiếu cận dưới cùng bậc.

Kết luận chặt hơn là:

\[
n=\Theta(n)
\]

### Bài 7: Hệ số lớn và ngưỡng giao nhau

So sánh hai hàm \(T_A(n)=n^2\) và \(T_B(n)=500n\). Tìm điểm giao dương và giải thích hàm nào có bậc tiệm cận tốt hơn.

**Đáp án:**

Giải:

\[
n^2=500n
\]

với n > 0, ta được n = 500. Trước ngưỡng này, mô hình có T_A nhỏ hơn; sau ngưỡng, T_B nhỏ hơn. Về tiệm cận, T_A thuộc Θ(n²), còn T_B thuộc Θ(n), nên T_B có bậc tăng trưởng tốt hơn.

## 15. Kết luận về điều kiện rút gọn

Bỏ hệ số hằng số và số hạng bậc thấp là cách rút gọn hợp lệ khi phân tích tiệm cận, với điều kiện các hệ số được bỏ thực sự độc lập với kích thước đầu vào, miền biến được xác định và biểu thức đã được rút gọn đại số.

Để kết luận một hàm chi phí thuộc Θ(g(n)), cần chứng minh nó được chặn trên và dưới bởi các bội dương cố định của g(n) khi n đủ lớn. Khi có nhiều tham số, phải giữ các tham số đang thay đổi hoặc sử dụng ràng buộc đã cho. Khi có phép trừ, cần kiểm tra sự triệt tiêu trước khi chọn số hạng chi phối.

Ký hiệu tiệm cận giúp so sánh tốc độ tăng dài hạn. Hệ số, ngưỡng và đặc điểm phần cứng vẫn có thể quyết định hiệu năng ở quy mô thực tế, nên kết luận tiệm cận cần được kết hợp với mô hình chi phí phù hợp và phép đo khi đưa ra quyết định triển khai.

