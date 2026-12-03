# Trường hợp chi phí gần gốc chiếm ưu thế

Trong cây đệ quy, mỗi nút biểu diễn một lời gọi xử lý một bài toán con. Chi phí của nút gốc thường là `f(n)`, còn các mức bên dưới chứa nhiều lời gọi nhỏ hơn. Có những truy hồi mà tổng chi phí ở các mức gần gốc lớn hơn rõ rệt so với chi phí ở các mức sâu. Khi đó, phần công việc ngoài đệ quy tại gốc và vài mức đầu chi phối tổng thời gian chạy.

Đây là trường hợp thứ ba của định lý Master. Với truy hồi chia đều `T(n) = aT(n/b) + f(n)`, nếu `f(n)` tăng nhanh hơn `n^(log_b a)` đủ một khoảng đa thức và thỏa điều kiện chính quy, ta có `T(n) = Θ(f(n))`. Trực giác là tổng chi phí ở mỗi mức giảm theo cấp số nhân khi đi xuống cây, nên cộng tất cả các mức vẫn chỉ cùng bậc với chi phí tại gốc.

Bài học này trình bày điều kiện áp dụng, chứng minh qua cây đệ quy, các ví dụ tính toán và những trường hợp dễ nhầm. Kết quả giúp nhận ra khi nào không cần cộng chi phí từng mức một cách phức tạp vì một số mức đầu đã quyết định bậc tăng trưởng.

## 1. Dạng truy hồi đang xét

Xét truy hồi:

\[
T(n)=aT\left(\frac{n}{b}\right)+f(n),
\]

trong đó:

- `a ≥ 1` là số bài toán con được tạo ra ở mỗi lời gọi.
- `b > 1` là hệ số giảm kích thước của mỗi bài toán con.
- `f(n)` là chi phí thực hiện tại một lời gọi ngoài chi phí của các lời gọi con.
- Trường hợp cơ sở có chi phí bị chặn bởi hằng số dương.

Để đơn giản, trước hết giả sử `n` là lũy thừa của `b`. Các phiên bản tổng quát có thể dùng `floor` và `ceil`; sai khác làm tròn thường không đổi bậc tiệm cận nếu các giả định của định lý vẫn được bảo đảm.

Một đại lượng quan trọng là:

\[
d=\log_b a.
\]

Nếu chỉ tính số lá của cây, sau `log_b n` mức ta có:

\[
a^{\log_b n}=n^{\log_b a}=n^d
\]

lời gọi ở mức lá. Vì thế, `n^d` là mốc để so sánh chi phí `f(n)` tại mỗi nút với tổng công việc ở các mức đệ quy.

## 2. Điều kiện của trường hợp chi phí gần gốc chiếm ưu thế

Trường hợp thứ ba của định lý Master áp dụng khi có một hằng số `ε > 0` sao cho:

\[
f(n)=\Omega\left(n^{d+\varepsilon}\right),
\qquad d=\log_b a,
\]

và tồn tại một hằng số `c` với `0 < c < 1` sao cho, với mọi `n` đủ lớn:

\[
\boxed{a f(n/b)\le c f(n).}
\]

Điều kiện thứ hai được gọi là **điều kiện chính quy** (regularity condition). Nó yêu cầu tổng chi phí ở một mức con kế tiếp không vượt quá một tỷ lệ cố định nhỏ hơn `1` của chi phí tại mức hiện tại.

Khi cả hai điều kiện được thỏa mãn, kết luận là:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

Có thể hiểu hai điều kiện như sau:

- `f(n) = Ω(n^(d+ε))` bảo đảm chi phí tại gốc lớn hơn một khoảng đa thức so với tổng chi phí lá `n^d`.
- `a f(n/b) ≤ c f(n)` bảo đảm chi phí của toàn bộ mức kế tiếp giảm ít nhất theo một tỷ lệ hình học `c`.

Chỉ biết `f(n)` lớn hơn `n^d` chưa đủ để kết luận. Điều kiện chính quy ngăn trường hợp chi phí các mức con tăng trở lại hoặc không giảm đủ nhanh.

## 3. Trực giác qua cây đệ quy

Ở mức `0`, cây chỉ có nút gốc. Chi phí ngoài đệ quy tại mức này là:

\[
W_0=f(n).
\]

Ở mức `1`, có `a` bài toán con kích thước `n/b`, nên:

\[
W_1=a f(n/b)\le c f(n).
\]

Ở mức `2`, có `a²` bài toán con kích thước `n/b²`. Áp dụng điều kiện chính quy lặp lại:

\[
W_2=a^2f(n/b^2)\le c^2f(n).
\]

Tương tự, tại mức `j`:

\[
\boxed{W_j=a^j f(n/b^j)\le c^j f(n).}
\]

Vì `0 < c < 1`, các mức càng sâu có tổng chi phí càng nhỏ. Điều kiện chính quy chỉ cần đúng từ một ngưỡng kích thước cố định trở đi. Gọi `n₀` là ngưỡng đó và đặt `J=⌊log_b(n/n₀)⌋`. Với `n` đủ lớn, các mức `0` đến `J` có kích thước bài toán con ít nhất `n₀`. Tổng chi phí của các mức này được chặn bởi:

\[
\begin{aligned}
\sum_{j=0}^{J}W_j
&\le f(n)\sum_{j=0}^{J}c^j\\
&\le f(n)\frac{1}{1-c}\\
&=O(f(n)).
\end{aligned}
\]

Đây là tổng cấp số nhân hội tụ. Các mức còn lại nằm dưới ngưỡng `n₀`; số mức như vậy bị chặn bởi một hằng số vì `n₀` cố định. Mỗi nút ở các mức cuối có chi phí bị chặn, còn số nút ở đó là `O(n^d)`. Do giả thiết tăng trưởng đa thức cho biết `n^d=o(f(n))`, các mức cuối cũng chỉ đóng góp `O(f(n))`. Vì vậy, toàn bộ chi phí ngoài đệ quy có cận trên `O(f(n))`.

## 4. Vì sao chi phí lá không làm thay đổi kết quả?

Chi phí tại các lá có bậc:

\[
W_{\text{leaf}}=\Theta(n^d),
\qquad d=\log_b a,
\]

vì số lá là `n^d` và mỗi trường hợp cơ sở có chi phí hằng số. Lập luận tương tự áp dụng cho một số mức cuối có kích thước dưới ngưỡng chính quy: số mức này là hằng số và mỗi mức có `O(n^d)` nút.

Từ giả thiết `f(n)=Ω(n^(d+ε))`, tồn tại hằng số `k > 0` sao cho:

\[
f(n)\ge k n^{d+\varepsilon}
\]

với mọi `n` đủ lớn. Do đó:

\[
n^d\le \frac{1}{k}n^{-\varepsilon}f(n)=O(f(n)).
\]

Thậm chí `n^d = o(f(n))`, vì `n^-ε` tiến về `0`. Như vậy, chi phí lá không vượt quá bậc của chi phí tại gốc.

Mặt khác, nếu `f(n)` là chi phí không âm được thực hiện ngay tại nút gốc, tổng thời gian ít nhất phải bao gồm khoản đó:

\[
T(n)\ge f(n)=\Omega(f(n)).
\]

Ta đã có cận trên `O(f(n))` cho tổng chi phí các mức và cận dưới `Ω(f(n))` từ nút gốc. Kết hợp hai phía:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

## 5. Ví dụ 1: T(n) = 2T(n/2) + n²

Xét:

\[
T(1)=\Theta(1),\qquad T(n)=2T(n/2)+n^2.
\]

Ta có `a=2`, `b=2`, nên:

\[
d=\log_2 2=1.
\]

Chi phí ngoài đệ quy là `f(n)=n²`. Chọn `ε=1`, ta có:

\[
f(n)=n^2=\Omega(n^{1+1}).
\]

Kiểm tra điều kiện chính quy:

\[
\begin{aligned}
a f(n/b)
&=2\left(\frac n2\right)^2\\
&=\frac{n^2}{2}\\
&=\frac12 f(n).
\end{aligned}
\]

Điều kiện đúng với `c=1/2 < 1`. Vì vậy, theo trường hợp thứ ba của định lý Master:

\[
\boxed{T(n)=\Theta(n^2).}
\]

### Kiểm tra bằng cây đệ quy

| Mức `j` | Số nút | Kích thước mỗi bài toán | Chi phí mỗi nút | Tổng chi phí mức |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | `n` | `n²` | `n²` |
| 1 | 2 | `n/2` | `n²/4` | `n²/2` |
| 2 | 4 | `n/4` | `n²/16` | `n²/4` |
| 3 | 8 | `n/8` | `n²/64` | `n²/8` |
| `j` | `2^j` | `n/2^j` | `n²/4^j` | `n²/2^j` |

Tổng chi phí các mức gần gốc là:

\[
n^2+\frac{n^2}{2}+\frac{n^2}{4}+\cdots<2n^2.
\]

Số lá là `n`, nên tổng chi phí lá là `Θ(n)`, nhỏ hơn `Θ(n²)`. Tổng thể vẫn là `Θ(n²)`.

## 6. Ví dụ 2: T(n) = 2T(n/2) + n^(3/2)

Xét:

\[
T(n)=2T(n/2)+n^{3/2}.
\]

Vẫn có `d=log₂2=1`. Ta chọn `ε=1/2`, vì:

\[
n^{3/2}=\Omega(n^{1+1/2}).
\]

Điều kiện chính quy:

\[
\begin{aligned}
2f(n/2)
&=2\left(\frac n2\right)^{3/2}\\
&=\frac{1}{\sqrt2}n^{3/2}\\
&\le c f(n)
\end{aligned}
\]

với `c=1/√2 < 1`. Do đó:

\[
\boxed{T(n)=\Theta(n^{3/2}).}
\]

Trong cây đệ quy, chi phí mỗi mức giảm theo tỷ lệ `1/√2`. Số lá chỉ là `n`, nên chi phí lá không chi phối tổng.

## 7. Trường hợp tổng quát f(n) = n^p

Giả sử:

\[
T(n)=aT(n/b)+n^p,
\]

với `a ≥ 1`, `b > 1` và `p > log_b a`.

Đặt `d=log_b a`. Vì `p>d`, ta có thể chọn `ε=p-d>0`, do đó:

\[
n^p=\Omega(n^{d+\varepsilon}).
\]

Điều kiện chính quy:

\[
\begin{aligned}
a f(n/b)
&=a\left(\frac nb\right)^p\\
&=\frac{a}{b^p}n^p.
\end{aligned}
\]

Vì `p > log_b a`, suy ra `b^p > a`, nên:

\[
c=\frac{a}{b^p}<1.
\]

Hai điều kiện đều được thỏa mãn. Do đó:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Kết quả này cho thấy với phần chi phí ngoài đệ quy là một đa thức có bậc cao hơn `log_b a`, tổng công việc thường cùng bậc với phần chi phí đó.

## 8. Nhìn qua sơ đồ các mức

Với ví dụ `T(n)=2T(n/2)+n²`, tổng chi phí từng mức giảm một nửa khi đi xuống cây:

```mermaid
flowchart TD
    R["Mức 0: 1 nút, chi phí n²"]
    L1["Mức 1: 2 nút, tổng n²/2"]
    L2["Mức 2: 4 nút, tổng n²/4"]
    L3["Mức 3: 8 nút, tổng n²/8"]
    LEAF["Mức lá: n nút, tổng Θ(n)"]
    R --> L1
    L1 --> L2
    L2 --> L3
    L3 --> LEAF
```

Mặc dù số nút tăng theo từng mức, chi phí tại mỗi nút giảm nhanh hơn mức tăng số nút. Kết quả là tổng chi phí của cả mức giảm theo cấp số nhân. Đây là lý do chi phí gần gốc chiếm ưu thế.

## 9. Khi điều kiện chính quy không được thỏa mãn

Không thể bỏ qua điều kiện `a f(n/b) ≤ c f(n)` với `c < 1`. Nếu chi phí mức kế tiếp không giảm theo một tỷ lệ cố định, tổng các mức có thể tăng thêm một hệ số logarit hoặc có hành vi khác.

Ví dụ, xét truy hồi:

\[
T(n)=2T(n/2)+\frac{n}{\log_2 n},\qquad n\ge 2,
\]

với `T(1)=Θ(1)` và `n` là lũy thừa của `2`. Ở đây `a=2`, `b=2`, `d=1`, nhưng `f(n)=n/log₂ n` không phải `Ω(n^(1+ε))` với bất kỳ `ε>0` cố định nào.

Hơn nữa:

\[
\frac{2f(n/2)}{f(n)}
=\frac{\log_2 n}{\log_2(n/2)}>1
\]

với `n` đủ lớn. Vì vậy, điều kiện chính quy không đúng. Trong cây đệ quy, chi phí mức có kích thước con `n/2^j` là:

\[
W_j=2^j\frac{n/2^j}{\log_2(n/2^j)}
=\frac{n}{\log_2 n-j}.
\]

Tổng các mức có bậc:

\[
\sum_j W_j=\Theta(n\log\log n),
\]

chứ không phải `Θ(n/log n)`. Ví dụ này cho thấy nếu chi phí mỗi mức không giảm theo cấp số nhân, nhiều mức có thể đóng góp đáng kể vào tổng.

Khi điều kiện chính quy thất bại, điều đó không tự động xác định nghiệm. Ta cần phân tích lại cây đệ quy, dùng phương pháp thế, tổng hóa chi phí theo mức hoặc một định lý truy hồi tổng quát hơn.

## 10. So sánh ba trường hợp của định lý Master

Với truy hồi:

\[
T(n)=aT(n/b)+f(n),\qquad d=\log_b a,
\]

ba trường hợp cơ bản giúp so sánh tốc độ của `f(n)` với `n^d`:

| Trường hợp | Điều kiện điển hình | Kết luận |
| --- | --- | --- |
| Chi phí lá chiếm ưu thế | `f(n)=O(n^(d-ε))` với `ε>0` và điều kiện kỹ thuật phù hợp | `T(n)=Θ(n^d)` |
| Các mức cân bằng | `f(n)=Θ(n^d log^k n)` với `k≥0` trong dạng định lý tương ứng | `T(n)=Θ(n^d log^(k+1)n)` |
| Chi phí gần gốc chiếm ưu thế | `f(n)=Ω(n^(d+ε))` và điều kiện chính quy | `T(n)=Θ(f(n))` |

Bảng trên tóm tắt các dạng thường gặp, không thay thế đầy đủ giả định của từng phiên bản định lý Master. Đặc biệt, trường hợp thứ ba cần kiểm tra điều kiện chính quy; không thể chỉ so sánh số mũ rồi áp dụng kết luận.

## 11. Quy trình áp dụng trường hợp thứ ba

Khi gặp truy hồi chia đều, hãy kiểm tra theo trình tự:

1. Viết truy hồi về dạng `T(n)=aT(n/b)+f(n)` và xác định trường hợp cơ sở.
2. Tính `d=log_b a`.
3. So sánh `f(n)` với `n^d`; tìm `ε>0` sao cho `f(n)=Ω(n^(d+ε))`.
4. Kiểm tra điều kiện chính quy `a f(n/b) ≤ c f(n)` với một hằng số `c<1` cho mọi `n` đủ lớn.
5. Nếu cả hai điều kiện đúng, kết luận `T(n)=Θ(f(n))`.
6. Nếu điều kiện chính quy không đúng hoặc không chứng minh được, không dùng trường hợp thứ ba; hãy phân tích tổng chi phí các mức bằng phương pháp khác.
7. Ghi rõ giả định về kích thước chia hết, hàm chi phí không âm và mô hình đếm thao tác.

```mermaid
flowchart TD
    A[Đưa truy hồi về T(n)=aT(n/b)+f(n)] --> B[Tính d = log_b(a)]
    B --> C{f(n) lớn hơn n^d một khoảng đa thức?}
    C -->|Không| X[Xét trường hợp Master khác]
    C -->|Có| D[Kiểm tra a f(n/b) ≤ c f(n), c < 1]
    D --> E{Điều kiện chính quy đúng?}
    E -->|Có| F[Kết luận T(n)=Theta(f(n))]
    E -->|Không| G[Phân tích cây hoặc dùng phương pháp khác]
```

## 12. Những lỗi thường gặp

- **Chỉ kiểm tra `f(n)` lớn hơn `n^d`:** cần một khoảng đa thức `ε>0` trong điều kiện chuẩn của trường hợp thứ ba.
- **Bỏ qua điều kiện chính quy:** `f(n)` lớn chưa đủ; chi phí tổng ở mức kế tiếp phải giảm theo một tỷ lệ cố định nhỏ hơn `1`.
- **Nhầm chi phí một nút với chi phí cả mức:** ở mức `j` có `a^j` nút, nên phải nhân chi phí mỗi nút với số nút.
- **Quên chi phí lá:** cần xác nhận số lá `n^d` không vượt bậc `f(n)`; giả thiết có khoảng đa thức bảo đảm điều này.
- **Kết luận `Θ(f(n))` từ cận trên duy nhất:** cận dưới đến từ chi phí không âm tại gốc; phải bảo đảm `f(n)` thực sự là khoản chi phí được tính trong truy hồi.
- **Dùng định lý Master cho truy hồi không đúng dạng:** số bài toán con, kích thước con hoặc chi phí phụ có thể không thỏa giả định.
- **Bỏ qua trường hợp điều kiện chính quy thất bại:** khi đó tổng các mức có thể không còn là cấp số nhân giảm.
- **Không nêu mô hình chi phí:** `f(n)` phải đo cùng loại tài nguyên với `T(n)`, chẳng hạn số phép toán hoặc thời gian theo mô hình đã chọn.

## 13. Danh sách kiểm tra

Trước khi kết luận chi phí gần gốc chiếm ưu thế, hãy tự hỏi:

- Truy hồi có dạng `T(n)=aT(n/b)+f(n)` với các tham số cố định không?
- Đã tính đúng `d=log_b a` chưa?
- Có hằng số `ε>0` sao cho `f(n)=Ω(n^(d+ε))` không?
- Đã chứng minh `a f(n/b)≤c f(n)` với một `c<1` cố định chưa?
- Chi phí mỗi mức có thật sự giảm theo cấp số nhân khi đi sâu xuống cây không?
- Chi phí lá có bị chặn bởi `O(f(n))` không?
- Có cận dưới `Ω(f(n))` từ chi phí tại gốc không?
- Nếu một điều kiện thất bại, đã chuyển sang phương pháp phân tích khác chưa?

Trường hợp chi phí gần gốc chiếm ưu thế xảy ra khi phần việc ngoài đệ quy giảm đủ nhanh qua từng mức. Điều kiện tăng trưởng đa thức bảo đảm chi phí gốc lớn hơn tổng chi phí lá, còn điều kiện chính quy tạo ra tổng hình học giảm dần cho các mức bên dưới. Khi cả hai cùng đúng, tổng thời gian chạy có bậc `Θ(f(n))`.
