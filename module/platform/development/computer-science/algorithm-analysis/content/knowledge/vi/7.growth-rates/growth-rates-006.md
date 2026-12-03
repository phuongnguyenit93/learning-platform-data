# Dùng giới hạn tỉ số để xác định quan hệ tăng trưởng

Khi cần so sánh hai hàm chi phí, ta thường muốn biết hàm nào tăng nhanh hơn, chúng có cùng bậc tăng trưởng hay một hàm trở nên không đáng kể so với hàm kia. Thay vì chỉ nhìn công thức, ta có thể xét giới hạn tỉ số của chúng.

Giả sử `f(n)` và `g(n)` là các hàm không âm, và `g(n) > 0` với mọi `n` đủ lớn. Khi giới hạn

\[
L=\lim_{n\to\infty}\frac{f(n)}{g(n)}
\]

tồn tại, giá trị của `L` cho biết quan hệ tăng trưởng giữa hai hàm. Nếu `L = 0`, `f` tăng chậm hơn `g` theo nghĩa nghiêm ngặt. Nếu `L` là một hằng số dương hữu hạn, hai hàm cùng bậc. Nếu `L = +∞`, `f` tăng nhanh hơn `g` theo nghĩa nghiêm ngặt.

Phương pháp này là một công cụ quan trọng khi phân tích tính đúng đắn về mặt chi phí, thời gian và bộ nhớ của thuật toán. Nó giúp so sánh các hàm đa thức, logarit, hàm mũ và giai thừa, đồng thời cho biết thành phần nào chi phối tổng chi phí khi kích thước đầu vào tăng.

## 1. Định lý so sánh bằng giới hạn tỉ số

Cho `f(n) ≥ 0` và `g(n) > 0` từ một ngưỡng trở đi. Nếu giới hạn tỉ số tồn tại, ta có ba trường hợp chính:

### Giới hạn bằng 0

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0,
\]

thì:

\[
\boxed{f(n)=o(g(n))}.
\]

Điều này cũng kéo theo `f(n) = O(g(n))`. Hàm `f` trở nên nhỏ tùy ý so với `g` khi `n` đủ lớn.

### Giới hạn là hằng số dương hữu hạn

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c,
\qquad 0<c<\infty,
\]

thì:

\[
\boxed{f(n)=\Theta(g(n))}.
\]

Hai hàm có cùng bậc tăng trưởng. Tỷ số tiến tới một hằng số dương, nên từ một điểm đủ lớn, `f` và `g` chặn nhau theo hai phía bởi các hệ số hằng số dương.

### Giới hạn tiến tới vô hạn

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=+\infty,
\]

thì:

\[
\boxed{f(n)=\omega(g(n))}.
\]

Điều này cũng kéo theo `f(n) = Ω(g(n))`. Hàm `f` cuối cùng lớn hơn mọi bội hằng số dương của `g`.

| Giới hạn của `f(n)/g(n)` | Quan hệ suy ra | Cách diễn giải |
| --- | --- | --- |
| `0` | `f = o(g)` | `f` tăng chậm hơn `g` nghiêm ngặt |
| `c`, với `0 < c < ∞` | `f = Θ(g)` | Hai hàm cùng bậc tăng trưởng |
| `+∞` | `f = ω(g)` | `f` tăng nhanh hơn `g` nghiêm ngặt |

Các kết luận này giả định các hàm chi phí không âm và mẫu số dương từ một điểm trở đi. Nếu giới hạn không tồn tại, ta không thể áp dụng bảng trên một cách máy móc; cần xét trực tiếp các cận hoặc dùng công cụ khác.

## 2. Ví dụ: so sánh hai đa thức

Xét:

\[
f(n)=4n^3+7n^2+2n,
\qquad g(n)=n^3.
\]

Ta lập tỉ số:

\[
\begin{aligned}
\lim_{n\to\infty}\frac{f(n)}{g(n)}
&=\lim_{n\to\infty}\frac{4n^3+7n^2+2n}{n^3}\\
&=\lim_{n\to\infty}\left(4+\frac7n+\frac2{n^2}\right)\\
&=4.
\end{aligned}
\]

Giới hạn là hằng số dương, do đó:

\[
4n^3+7n^2+2n=\Theta(n^3).
\]

Ví dụ này cũng giải thích vì sao các hạng bậc thấp hơn không làm thay đổi bậc của một đa thức khi hệ số của hạng bậc cao nhất khác 0.

## 3. Ví dụ: so sánh logarit với lũy thừa

Xét:

\[
f(n)=n\log n,
\qquad g(n)=n^{3/2}.
\]

Tỉ số là:

\[
\frac{f(n)}{g(n)}=\frac{\log n}{\sqrt n}.
\]

Ta biết logarit tăng chậm hơn mọi lũy thừa dương của `n`, nên:

\[
\lim_{n\to\infty}\frac{\log n}{\sqrt n}=0.
\]

Suy ra:

\[
n\log n=o(n^{3/2}).
\]

Điều đó có nghĩa là khi đầu vào đủ lớn, thành phần `n log n` nhỏ hơn tùy ý so với `n` mũ `3/2`, dù cả hai đều tăng không giới hạn.

## 4. Ví dụ: so sánh hàm mũ với đa thức

Xét:

\[
f(n)=2^n,
\qquad g(n)=n^{10}.
\]

Tỉ số cần xét là:

\[
a_n=\frac{2^n}{n^{10}}.
\]

Ta có:

\[
\frac{a_{n+1}}{a_n}
=2\left(\frac{n}{n+1}\right)^{10}
\longrightarrow 2.
\]

Vì giới hạn của tỉ số liên tiếp lớn hơn `1`, tồn tại một ngưỡng mà từ đó `aₙ₊₁/aₙ` luôn lớn hơn một hằng số `q > 1`. Do đó `aₙ` tăng ít nhất theo cấp số nhân kể từ ngưỡng ấy và tiến tới vô hạn. Suy ra:

\[
2^n=\omega(n^{10}).
\]

Đây là cách dùng tỉ số liên tiếp để chứng minh một dãy tiến tới vô hạn. Nó khác với định lý so sánh hai hàm bằng giới hạn `f(n)/g(n)`, nhưng có thể hỗ trợ khi giới hạn trực tiếp khó tính.

## 5. Ví dụ: so sánh giai thừa với hàm mũ

Với một hằng số `c > 0`, xét:

\[
a_n=\frac{n!}{c^n}.
\]

Tỉ số hai số hạng liên tiếp là:

\[
\frac{a_{n+1}}{a_n}=\frac{n+1}{c}.
\]

Khi `n` đủ lớn, tỷ số này lớn hơn `2`. Vì vậy, từ một điểm trở đi, mỗi số hạng lớn hơn ít nhất hai lần số hạng trước; dãy `aₙ` tiến tới vô hạn. Do đó:

\[
n!=\omega(c^n)
\quad\text{với mọi hằng số }c>0.
\]

Giai thừa tăng nhanh hơn mọi hàm mũ có cơ số cố định. Đây là một quan hệ quan trọng khi đánh giá thuật toán vét cạn có số hoán vị hoặc số thứ tự cần xét.

## 6. So sánh các biểu thức dạng đa thức nhân logarit

Nhiều hàm chi phí có dạng:

\[
f(n)=n^a(\log n)^b,
\qquad
g(n)=n^c(\log n)^d,
\]

trong đó `a`, `b`, `c`, `d` là các hằng số thực và `n > 1`. Khi đó:

\[
\frac{f(n)}{g(n)}
=n^{a-c}(\log n)^{b-d}.
\]

Ta xét theo thứ tự:

1. Nếu `a < c`, lũy thừa âm của `n` chi phối mọi lũy thừa logarit cố định, nên `f = o(g)`.
2. Nếu `a > c`, lũy thừa dương của `n` chi phối mọi lũy thừa logarit cố định, nên `f = ω(g)`.
3. Nếu `a = c`, so sánh số mũ logarit: `b < d` thì `f = o(g)`; `b = d` thì `f = Θ(g)`; `b > d` thì `f = ω(g)`.

Ví dụ:

\[
n^2\log^5 n=\omega(n^2\log^2 n),
\]

nhưng:

\[
n\log^{100}n=o(n^{1.1}).
\]

Số mũ logarit lớn vẫn không vượt được một lũy thừa dương cố định của `n` khi `n` tiến tới vô hạn.

## 7. Dùng quy tắc L'Hôpital khi phù hợp

Với các hàm thực liên tục và khả vi, đôi khi có thể tính giới hạn tỉ số bằng quy tắc L'Hôpital. Nếu tử và mẫu cùng tiến tới `0` hoặc cùng tiến tới vô hạn, đồng thời các điều kiện khả vi và mẫu đạo hàm khác 0 được thỏa mãn trong một lân cận thích hợp, ta có thể xét:

\[
\lim_{x\to\infty}\frac{f(x)}{g(x)}
=\lim_{x\to\infty}\frac{f'(x)}{g'(x)}
\]

nếu giới hạn ở vế phải tồn tại theo các điều kiện của định lý.

Ví dụ, xét:

\[
\lim_{x\to\infty}\frac{\ln x}{x}.
\]

Đây là dạng `∞/∞`. Lấy đạo hàm tử và mẫu:

\[
\lim_{x\to\infty}\frac{1/x}{1}=0.
\]

Vì vậy `ln n = o(n)`.

L'Hôpital áp dụng cho hàm thực liên tục, khả vi; không được lấy đạo hàm trực tiếp một dãy rời rạc chỉ vì bài toán đang dùng biến nguyên `n`. Ta có thể mở rộng hàm sang biến thực và kiểm tra điều kiện, hoặc dùng các định lý giới hạn cho dãy. Nếu không chắc điều kiện, hãy dùng biến đổi đại số hoặc chứng minh trực tiếp.

## 8. Khi giới hạn tỉ số không tồn tại

Không phải mọi cặp hàm đều có giới hạn tỉ số. Việc giới hạn không tồn tại không đồng nghĩa hai hàm không thể so sánh được.

Ví dụ:

\[
f(n)=n(2+\sin n),
\qquad g(n)=n.
\]

Tỉ số `f(n)/g(n) = 2 + sin n` không có giới hạn khi `n` tăng, nhưng luôn nằm trong đoạn `[1, 3]`. Do đó:

\[
n\le f(n)\le 3n,
\]

và suy ra:

\[
f(n)=\Theta(n).
\]

Trong trường hợp này, ta dùng trực tiếp cận trên và cận dưới thay vì quy tắc giới hạn tỉ số.

Các công cụ có thể dùng khi giới hạn không tồn tại gồm:

- Chứng minh tỷ số bị chặn trên để suy ra `O`.
- Chứng minh tỷ số bị chặn dưới bởi một hằng số dương để suy ra `Ω`.
- Kết hợp hai cận để suy ra `Θ`.
- Dùng `lim sup` hoặc `lim inf` khi cần mô tả hành vi dao động của tỷ số.
- Tách miền chỉ số thành các trường hợp hoặc dãy con nếu hàm có hành vi khác nhau theo từng nhóm đầu vào.

## 9. Áp dụng vào tổng chi phí thuật toán

Giả sử thời gian chạy được phân tích thành:

\[
T(n)=5n^2+3n\log n+20n.
\]

Để xác định thành phần chi phối, chia cho `n²`:

\[
\frac{T(n)}{n^2}
=5+\frac{3\log n}{n}+\frac{20}{n}
\longrightarrow 5.
\]

Do đó:

\[
T(n)=\Theta(n^2).
\]

Các thành phần `n log n` và `n` là `o(n²)`, nên không ảnh hưởng đến bậc tăng trưởng chính. Chúng vẫn có thể ảnh hưởng thời gian thực tế với đầu vào nhỏ, nhưng khi xét xu hướng tiệm cận, hạng `n²` chi phối.

Một ví dụ khác, giả sử hai thuật toán có thời gian chính xác theo mô hình phân tích:

\[
T_A(n)=12n\log n+30n,
\qquad T_B(n)=n^{3/2}.
\]

Khi đó:

\[
\lim_{n\to\infty}\frac{T_A(n)}{T_B(n)}=0,
\]

nên `T_A = o(T_B)`. Điều này so sánh tốc độ tăng trưởng của hai hàm chi phí. Nếu ta chỉ biết hai cận trên lỏng, kết luận về thời gian chạy thực tế cần thêm cận dưới hoặc thông tin về hàm chi phí thật.

## 10. Quy trình giải bài toán bằng giới hạn tỉ số

Khi cần xác định quan hệ tăng trưởng giữa `f(n)` và `g(n)`, hãy làm theo các bước:

1. Kiểm tra miền xác định và bảo đảm `g(n) > 0` từ một ngưỡng trở đi.
2. Viết tỉ số `f(n)/g(n)` và rút gọn các thừa số chung.
3. Nhận diện dạng giới hạn: đa thức, logarit, hàm mũ, giai thừa hoặc biểu thức kết hợp.
4. Dùng các giới hạn cơ bản, biến đổi đại số hoặc L'Hôpital khi điều kiện phù hợp.
5. Nếu cần, tính giới hạn tỉ số liên tiếp để chứng minh một dãy tiến về `0` hoặc vô hạn.
6. Đọc kết quả: `0` cho `o`, hằng số dương cho `Θ`, vô hạn cho `ω`.
7. Nếu giới hạn không tồn tại, quay lại chứng minh cận trên và cận dưới trực tiếp.
8. Diễn giải kết quả trong bối cảnh thời gian, bộ nhớ hoặc tài nguyên đang phân tích.

```mermaid
flowchart TD
    A[Chọn hai hàm f(n), g(n)] --> B[Kiểm tra g(n) dương từ một ngưỡng]
    B --> C[Tính giới hạn f(n)/g(n)]
    C --> D{Giới hạn tồn tại?}
    D -->|Có, bằng 0| E[Kết luận f = o(g)]
    D -->|Có, hằng số dương| F[Kết luận f = Theta(g)]
    D -->|Có, vô hạn| G[Kết luận f = omega(g)]
    D -->|Không| H[Chứng minh cận trên và cận dưới]
    E --> I[Diễn giải quan hệ tăng trưởng]
    F --> I
    G --> I
    H --> I
```

## 11. Những lỗi thường gặp

- **Chỉ nhìn hệ số hoặc số hạng đầu:** phải xét toàn bộ tỉ số sau khi rút gọn, vì các hạng phụ có thể thay đổi hành vi nếu chọn sai thành phần chi phối.
- **Nhầm giới hạn bằng hằng số 0 với cùng bậc:** giới hạn bằng `0` cho quan hệ `o`, còn cùng bậc yêu cầu giới hạn là hằng số dương hữu hạn.
- **Nhầm giới hạn bằng vô hạn với cận trên:** nếu `f/g` tiến tới vô hạn thì `f` là `ω(g)` và `Ω(g)`, không phải `O(g)`.
- **Quên điều kiện mẫu dương:** nếu `g(n)` bằng `0` hoặc đổi dấu vô hạn lần, phép chia và cách diễn giải có thể không hợp lệ.
- **Dùng L'Hôpital không đúng điều kiện:** cần kiểm tra dạng giới hạn và tính khả vi; không áp dụng trực tiếp đạo hàm cho dãy rời rạc.
- **Kết luận khi giới hạn không tồn tại:** phải dùng cận hoặc công cụ khác, không thể chọn một trong ba trường hợp chỉ bằng trực giác.
- **Suy ra tốc độ chạy thực tế từ cận trên lỏng:** hai cận trên không nhất thiết mô tả chính xác thời gian chạy; cần biết thêm cận dưới hoặc cận chặt.
- **Quên mô hình và kích thước đầu vào:** quan hệ tăng trưởng chỉ có ý nghĩa khi `n` đo đúng kích thước dữ liệu và các phép toán được tính theo mô hình đã nêu.

## 12. Danh sách kiểm tra

Trước khi kết luận từ giới hạn tỉ số, hãy tự hỏi:

- Hai hàm đang so sánh có đo cùng một loại tài nguyên không?
- Mẫu `g(n)` có dương từ một ngưỡng trở đi không?
- Tỉ số đã được rút gọn chính xác chưa?
- Giới hạn là `0`, hằng số dương, `+∞` hay không tồn tại?
- Kết luận tương ứng là `o`, `Θ`, `ω` hay cần dùng cận `O`/`Ω` trực tiếp?
- Nếu dùng L'Hôpital, mọi điều kiện của định lý đã được thỏa mãn chưa?
- Nếu chỉ có cận trên, có đang kết luận quá mức về tốc độ chạy thực tế không?
- Kết quả có phản ánh đúng kích thước đầu vào và mô hình chi phí của bài toán không?

Giới hạn tỉ số biến việc so sánh hai biểu thức thành một phép kiểm tra có hệ thống. Khi giới hạn bằng `0`, một hàm nhỏ hơn nghiêm ngặt; khi là hằng số dương, hai hàm cùng bậc; khi tiến tới vô hạn, hàm ở tử tăng nhanh hơn nghiêm ngặt. Nếu giới hạn không tồn tại, các cận trực tiếp vẫn cho phép ta xác định quan hệ tăng trưởng phù hợp.
