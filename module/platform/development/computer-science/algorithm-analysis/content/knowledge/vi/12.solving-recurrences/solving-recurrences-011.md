# Truy hồi tuyến tính hệ số hằng và phương trình đặc trưng

Nhiều thuật toán và bài toán đếm tạo ra một dãy giá trị mà mỗi phần tử phụ thuộc tuyến tính vào một số phần tử đứng trước. Khi các hệ số không thay đổi theo chỉ số, ta có **truy hồi tuyến tính hệ số hằng**. Đây là một lớp truy hồi có thể giải bằng phương trình đại số: giả sử nghiệm có dạng lũy thừa, tìm các nghiệm của phương trình đặc trưng, rồi dùng điều kiện đầu để xác định các hằng số còn lại.

Phương pháp này xuất hiện trong phân tích số lời gọi đệ quy, số cách tạo cấu trúc, dãy Fibonacci và các mô hình thời gian có quan hệ tuyến tính. Nó giúp chuyển một công thức phụ thuộc vào nhiều giá trị trước đó thành biểu thức tường minh theo `n`, từ đó xác định tốc độ tăng trưởng.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, hệ thức truy hồi là cầu nối giữa cấu trúc đệ quy và chi phí theo kích thước đầu vào. Bài này tập trung vào dạng tuyến tính hệ số hằng, cách lập phương trình đặc trưng, cách xử lý nghiệm phân biệt và nghiệm bội, vai trò của điều kiện đầu, và cách mở rộng sang truy hồi không thuần nhất.

## 1. Dạng tổng quát

Một truy hồi tuyến tính thuần nhất bậc `k` với hệ số hằng có dạng:

\[
a_n = c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
\qquad n\ge k,
\]

trong đó `c₁, c₂, ..., cₖ` là các hằng số không phụ thuộc vào `n`. Để xác định duy nhất dãy, ta cần `k` điều kiện đầu, chẳng hạn `a₀, a₁, ..., aₖ₋₁`.

Các thành phần của truy hồi:

- **Tuyến tính:** mỗi số hạng trước xuất hiện ở lũy thừa 1, không nhân với số hạng khác.
- **Hệ số hằng:** các hệ số `cᵢ` không thay đổi theo chỉ số `n`.
- **Bậc `k`:** số lượng số hạng trước tối đa cần dùng để tính số hạng tiếp theo.
- **Thuần nhất:** không có số hạng cộng thêm chỉ phụ thuộc vào `n`.

Ví dụ `a_n = 5a_{n-1} - 6a_{n-2}` là truy hồi tuyến tính thuần nhất bậc 2 với hệ số hằng. Công thức `a_n = n a_{n-1} + a_{n-2}` không thuộc lớp này vì hệ số của `a_{n-1}` thay đổi theo `n`.

## 2. Vì sao thử nghiệm dạng lũy thừa?

Ta thử tìm nghiệm có dạng:

\[
a_n = r^n.
\]

Thay vào truy hồi:

\[
r^n = c_1r^{n-1}+c_2r^{n-2}+\cdots+c_kr^{n-k}.
\]

Với `r ≠ 0`, chia hai vế cho `r^{n-k}` ta thu được:

\[
r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0.
\]

Trường hợp `r=0` được kiểm tra riêng; nếu `cₖ ≠ 0` thì `p(0) ≠ 0`, nên 0 không phải nghiệm. Đa thức này được gọi là **đa thức đặc trưng**; phương trình bằng 0 là **phương trình đặc trưng**:

\[
\boxed{p(r)=r^k-c_1r^{k-1}-\cdots-c_k=0.}
\]

Mỗi nghiệm của phương trình đặc trưng tạo ra một nghiệm dạng lũy thừa của truy hồi. Kết hợp các nghiệm độc lập tuyến tính sẽ cho nghiệm tổng quát. Khi đa thức có nghiệm lặp, ta cần thêm các thừa số là lũy thừa của `n` để tạo đủ nghiệm độc lập.

## 3. Trường hợp các nghiệm đặc trưng phân biệt

Giả sử đa thức đặc trưng có `k` nghiệm phân biệt `r₁, r₂, ..., rₖ`. Khi đó nghiệm tổng quát là:

\[
\boxed{a_n = A_1r_1^n+A_2r_2^n+\cdots+A_kr_k^n,}
\]

trong đó `A₁, ..., Aₖ` được xác định từ `k` điều kiện đầu.

### Ví dụ: giải một truy hồi bậc hai

Cho:

\[
a_n=5a_{n-1}-6a_{n-2},\qquad
a_0=1,\quad a_1=4.
\]

**Bước 1 — Lập phương trình đặc trưng.** Thử `a_n=r^n`:

\[
r^2-5r+6=0.
\]

Phân tích thành nhân tử:

\[
(r-2)(r-3)=0.
\]

Hai nghiệm phân biệt là `r₁=2`, `r₂=3`.

**Bước 2 — Viết nghiệm tổng quát.**

\[
a_n=A2^n+B3^n.
\]

**Bước 3 — Dùng điều kiện đầu.** Với `n=0` và `n=1`:

\[
\begin{cases}
A+B=1,\\
2A+3B=4.
\end{cases}
\]

Giải hệ được `A=-1`, `B=2`. Do đó:

\[
\boxed{a_n=2\cdot 3^n-2^n.}
\]

Ta có thể kiểm tra nhanh: `a₀=2-1=1`, `a₁=6-2=4`, đúng với điều kiện đầu. Thay biểu thức vừa tìm vào truy hồi cũng cho đẳng thức đúng.

## 4. Nghiệm bội của phương trình đặc trưng

Nếu `r` là nghiệm bội `m`, chỉ dùng `r^n` sẽ không tạo đủ nghiệm độc lập. Ta cần các nghiệm dạng:

\[
r^n,\quad nr^n,\quad n^2r^n,\quad\ldots,\quad
n^{m-1}r^n.
\]

Vì vậy, phần nghiệm ứng với một nghiệm `r` có bội `m` là:

\[
\boxed{(A_0+A_1n+\cdots+A_{m-1}n^{m-1})r^n.}
\]

### Ví dụ: nghiệm kép `r=1`

Cho:

\[
a_n=2a_{n-1}-a_{n-2},\qquad
a_0=3,\quad a_1=5.
\]

Phương trình đặc trưng:

\[
r^2-2r+1=(r-1)^2=0.
\]

Nghiệm `r=1` có bội 2, nên nghiệm tổng quát là:

\[
a_n=(A+Bn)1^n=A+Bn.
\]

Dùng điều kiện đầu:

\[
A=3,\qquad A+B=5,
\]

suy ra `A=3`, `B=2`. Vậy:

\[
\boxed{a_n=3+2n.}
\]

Nếu chỉ viết `a_n=A·1^n=A`, ta không thể thỏa mãn đồng thời hai điều kiện đầu. Thừa số `n` xuất hiện chính vì nghiệm đặc trưng bị lặp.

## 5. Công thức tổng quát theo nghiệm và bội

Giả sử đa thức đặc trưng có các nghiệm phân biệt `r₁, ..., rₛ`, với bội tương ứng `m₁, ..., mₛ` và tổng các bội bằng bậc truy hồi `k`. Khi các nghiệm khác 0, nghiệm tổng quát có dạng:

\[
a_n = \sum_{i=1}^{s}
\left(\sum_{j=0}^{m_i-1} A_{ij}n^j\right)r_i^n.
\]

Mỗi nghiệm bội `mᵢ` đóng góp một đa thức theo `n` có bậc không quá `mᵢ-1`, nhân với `rᵢ^n`. Tổng cộng có `k` hằng số cần xác định, tương ứng với `k` điều kiện đầu.

Nếu hệ số cuối `cₖ` khác 0 thì `r=0` không phải nghiệm của đa thức đặc trưng. Nếu `cₖ=0`, có thể rút gọn bậc truy hồi hoặc xử lý riêng các số hạng đầu để áp dụng công thức cho phần còn lại.

Nghiệm đặc trưng có thể là số thực hoặc số phức. Với truy hồi có hệ số thực, các nghiệm phức xuất hiện theo cặp liên hợp. Hai thành phần phức liên hợp có thể kết hợp thành biểu thức thực dạng:

\[
\rho^n\big(A\cos(n\theta)+B\sin(n\theta)\big),
\]

khi nghiệm là `ρe^{iθ}` và liên hợp của nó. Nghiệm âm tạo ra dấu luân phiên theo tính chẵn lẻ của `n`.

## 6. Nghiệm trội và tốc độ tăng trưởng

Sau khi có nghiệm tường minh, ta có thể phân tích số hạng nào chi phối khi `n` lớn. Nếu có một nghiệm thực dương `r*` có mô-đun lớn nhất, là nghiệm trội duy nhất, và hệ số đi kèm khác 0, thì:

\[
a_n = \Theta\big(n^{m-1}(r^*)^n\big),
\]

trong đó `m` là bội của nghiệm trội. Nếu nghiệm trội là nghiệm đơn, số hạng chi phối chỉ là `(r*)^n`.

Không phải lúc nào chỉ chọn nghiệm có giá trị đại số lớn nhất cũng đúng; cần so sánh **mô-đun** của các nghiệm. Với nghiệm phức hoặc nhiều nghiệm cùng mô-đun lớn nhất, các thành phần dao động có thể triệt tiêu ở một số chỉ số. Khi đó, cận trên vẫn có thể suy ra từ mô-đun, nhưng cận dưới `Θ` cần được kiểm tra riêng.

### Ví dụ: dãy Fibonacci

Dãy Fibonacci được định nghĩa bởi:

\[
F_n=F_{n-1}+F_{n-2},\qquad
F_0=0,\quad F_1=1.
\]

Phương trình đặc trưng là:

\[
r^2-r-1=0.
\]

Hai nghiệm:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

Nghiệm tổng quát là `F_n=Aφ^n+Bψ^n`. Dùng hai điều kiện đầu thu được công thức Binet:

\[
\boxed{F_n=\frac{\varphi^n-\psi^n}{\sqrt5}.}
\]

Vì `φ > 1` và `|ψ| < 1`, thành phần `ψ^n` tiến về 0 và `φ^n` chi phối. Do đó:

\[
F_n=\Theta(\varphi^n).
\]

Đây là cơ sở để kết luận thuật toán Fibonacci đệ quy ngây thơ có số lời gọi tăng theo cấp số nhân, trong khi cách tính lặp hoặc ghi nhớ có thể tính dãy đến `n` trong thời gian tuyến tính.

## 7. Truy hồi không thuần nhất

Một truy hồi tuyến tính hệ số hằng có thể có thêm một hàm phụ thuộc vào `n`:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}+f(n).
\]

Đây là truy hồi **không thuần nhất**. Cách giải thường gồm hai phần:

1. Giải truy hồi thuần nhất tương ứng, tức đặt `f(n)=0`, để tìm nghiệm `a_n^{(h)}`.
2. Tìm một nghiệm riêng `a_n^{(p)}` thỏa truy hồi đầy đủ.

Nghiệm tổng quát là:

\[
a_n=a_n^{(h)}+a_n^{(p)}.
\]

Với `f(n)` là đa thức, hằng số hoặc tổ hợp của các hàm mũ đơn giản, ta thường đoán dạng nghiệm riêng tương tự rồi thay vào để xác định hệ số. Nếu dạng đoán trùng với nghiệm đặc trưng `q` có bội `s`, cần nhân dạng đoán với `n^s` để tạo nghiệm riêng độc lập; hiện tượng này thường được gọi là cộng hưởng (resonance).

### Ví dụ: truy hồi có số hạng cộng hằng số

Cho:

\[
a_n=2a_{n-1}+3,\qquad a_0=0.
\]

Phần thuần nhất có nghiệm `a_n^{(h)}=A2^n`. Ta thử nghiệm riêng là hằng số `p`. Thay vào:

\[
p=2p+3\quad\Longrightarrow\quad p=-3.
\]

Vậy:

\[
a_n=A2^n-3.
\]

Từ `a₀=0`, suy ra `A=3`. Nghiệm là:

\[
\boxed{a_n=3\cdot 2^n-3.}
\]

Nếu số hạng phụ là `f(n)=2^n`, dạng đoán `C2^n` trùng với nghiệm thuần nhất; khi đó cần thử dạng `Cn2^n` thay vì `C2^n`.

## 8. Liên hệ với phân tích thuật toán

Truy hồi tuyến tính hệ số hằng có thể mô tả số lời gọi, số cấu hình hoặc chi phí của một quá trình. Khi truy hồi mô tả chính xác số thao tác, nghiệm tường minh cho ta tốc độ tăng trưởng. Khi truy hồi là một cận hoặc có số hạng `O(1)`, ta cần giữ đúng ý nghĩa bất đẳng thức và dùng các lập luận kẹp để suy ra cận tiệm cận.

Một dãy đếm cấu hình hoặc số nhánh có thể thỏa:

\[
C_n=C_{n-1}+C_{n-2},\qquad C_0=C_1=1,
\]

thì nghiệm có cùng dạng với Fibonacci và tăng theo `Θ(φ^n)`. Với chương trình Fibonacci đệ quy trực tiếp, số lời gọi chính xác thường có thêm một hằng số cho lời gọi hiện tại; truy hồi thời gian có thể viết:

\[
T_n=T_{n-1}+T_{n-2}+1.
\]

Phần thuần nhất có nghiệm chi phối `φ^n`; nghiệm riêng là hằng số. Với điều kiện đầu dương, thời gian có bậc `Θ(φ^n)`. Điều này giải thích vì sao phiên bản Fibonacci đệ quy trực tiếp tăng theo hàm mũ.

Ngược lại, truy hồi chia để trị như `T(n)=2T(n/2)+Θ(n)` không phải truy hồi tuyến tính hệ số hằng theo chỉ số `n`: kích thước lời gọi thay đổi theo phép chia đôi. Nó thường được giải bằng cây đệ quy hoặc định lý Master. Cần nhận diện đúng lớp truy hồi trước khi chọn phương pháp giải.

## 9. Quy trình giải một truy hồi tuyến tính hệ số hằng

Khi gặp truy hồi dạng này, hãy thực hiện lần lượt:

1. **Đưa về dạng chuẩn:** viết rõ các hệ số và chỉ số của từng số hạng trước.
2. **Xác định bậc và điều kiện đầu:** truy hồi bậc `k` cần đủ `k` giá trị ban đầu.
3. **Lập đa thức đặc trưng:** thử nghiệm `a_n=r^n` và thu được phương trình theo `r`.
4. **Tìm nghiệm và bội:** phân tích đa thức, xác định nghiệm phân biệt, nghiệm lặp và nghiệm phức nếu có.
5. **Viết nghiệm tổng quát:** với nghiệm bội `m`, dùng các thành phần `n^j r^n` từ `j=0` đến `m-1`.
6. **Dùng điều kiện đầu:** lập và giải hệ tuyến tính để tìm các hằng số.
7. **Kiểm tra nghiệm:** thay lại truy hồi và các điều kiện đầu để tránh lỗi dấu hoặc chỉ số.
8. **Xác định nghiệm trội:** so sánh mô-đun các nghiệm và kiểm tra khả năng triệt tiêu trước khi kết luận `Θ`.
9. **Diễn giải theo bài toán:** chuyển nghiệm sang số lời gọi, thời gian hoặc số cấu hình tùy ý nghĩa của dãy ban đầu.

Nếu truy hồi không thuần nhất, cần giải thêm nghiệm riêng và kiểm tra cộng hưởng. Nếu kích thước lời gọi được chia thành nhiều phần như `n/2`, hãy cân nhắc phương pháp dành cho truy hồi chia để trị thay vì áp dụng máy móc phương trình đặc trưng của truy hồi tuyến tính theo chỉ số.

Phương trình đặc trưng biến một truy hồi tuyến tính hệ số hằng thành bài toán tìm nghiệm của đa thức. Nghiệm và bội của chúng quyết định dạng tường minh của dãy; điều kiện đầu quyết định các hệ số cụ thể; còn nghiệm trội cho biết tốc độ tăng trưởng khi kích thước lớn. Đây là nền tảng quan trọng để phân tích các thuật toán và quá trình đếm có cấu trúc đệ quy tuyến tính.
