# Khoảng cách đa thức và lý do không chỉ so sánh lớn hơn hoặc nhỏ hơn

Khi áp dụng định lý Master cho truy hồi chia để trị, ta thường so sánh chi phí ngoài đệ quy `f(n)` với ngưỡng `n^p`, trong đó `p=log_b a`. Tuy nhiên, chỉ biết `f(n)` nhỏ hơn hay lớn hơn `n^p` chưa đủ để chọn một trường hợp của định lý. Điều quan trọng là **khoảng cách đa thức**: phải có một số mũ chênh lệch cố định `ε>0`, hoặc phải phân tích riêng các trường hợp sát ngưỡng bằng thừa số logarit.

Ví dụ, `n^p/log n` nhỏ hơn `n^p` và `n^p log n` lớn hơn `n^p`, nhưng cả hai chỉ khác ngưỡng một thừa số logarit. Chúng không cách ngưỡng một lũy thừa `n^ε`. Vì vậy, chúng nằm ở vùng biên mà cách phân loại đơn giản của định lý Master không xử lý bằng trường hợp 1 hoặc 3. Bài học này giải thích ý nghĩa của khoảng cách đa thức, điều kiện regularity ở trường hợp chi phí lớn, và cách cộng chi phí từng mức để hiểu những trường hợp sát ngưỡng.

## 1. Mô hình truy hồi và ngưỡng tới hạn

Xét truy hồi chia để trị chuẩn:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó:

- `a≥1` là số bài toán con ở mỗi lời gọi.
- `b>1` là hệ số giảm kích thước của mỗi bài toán con.
- `f(n)` là chi phí thực hiện ngoài các lời gọi đệ quy, như chia dữ liệu, kết hợp kết quả hoặc duyệt đầu vào.
- Điều kiện cơ sở có chi phí `Θ(1)` tại kích thước đủ nhỏ.

Để đơn giản hóa phép tính, trước hết giả sử `n` là lũy thừa của `b`; phép làm tròn trong các bài toán kích thước nguyên thường không đổi bậc tiệm cận khi các giả định phù hợp.

Đặt:

\[
p=\log_b a.
\]

Khi đó:

\[
a=b^p.
\]

Số mức của cây đệ quy là `Θ(log n)`, còn số lá là:

\[
a^{\log_b n}=n^{\log_b a}=n^p.
\]

Nếu mỗi lá có chi phí `Θ(1)`, tổng chi phí ở các lá là `Θ(n^p)`. Đại lượng `n^p` vì thế là ngưỡng để so sánh chi phí `f(n)` với công việc do các bài toán con tạo ra.

## 2. Ba trường hợp chuẩn của định lý Master

Với `p=log_b a`, ba trường hợp thường được phát biểu như sau. Ở đây, các hàm chi phí được giả sử không âm từ một ngưỡng đủ lớn.

| Trường hợp | Điều kiện | Kết quả |
|---|---|---|
| 1. Chi phí ngoài đệ quy nhỏ hơn đa thức | `f(n)=O(n^{p-ε})` với một `ε>0` cố định | `T(n)=Θ(n^p)` |
| 2. Cân bằng | `f(n)=Θ(n^p)` | `T(n)=Θ(n^p log n)` |
| 3. Chi phí ngoài đệ quy lớn hơn đa thức | `f(n)=Ω(n^{p+ε})` với `ε>0`, đồng thời thỏa điều kiện regularity | `T(n)=Θ(f(n))` |

Điểm cốt lõi nằm ở `ε`. Trường hợp 1 không chỉ yêu cầu `f(n)` thấp hơn `n^p`; nó yêu cầu `f(n)` bị chặn trên bởi một hàm có số mũ thấp hơn `p` một lượng dương cố định. Trường hợp 3 cũng yêu cầu một khoảng cách số mũ dương cố định theo hướng ngược lại.

Ví dụ, nếu `p=2`, các điều kiện:

- `f(n)=O(n^{1.5})` thỏa trường hợp 1 với `ε=0.5`.
- `f(n)=Θ(n²)` thỏa trường hợp 2.
- `f(n)=Ω(n^{2.5})` thỏa phần điều kiện tăng trưởng của trường hợp 3 với `ε=0.5`, nhưng vẫn cần kiểm tra regularity.

Trái lại, `n²/log n` và `n² log n` không có khoảng cách đa thức so với `n²`, dù một hàm nhỏ hơn và hàm kia lớn hơn.

## 3. “Nhỏ hơn” không đồng nghĩa “nhỏ hơn đa thức”

Giả sử `f(n)=o(n^p)`. Điều này có nghĩa:

\[
\lim_{n\to\infty}\frac{f(n)}{n^p}=0.
\]

Tỷ số tiến về `0`, nhưng có thể tiến rất chậm. Điều kiện trường hợp 1 mạnh hơn:

\[
f(n)=O(n^{p-\varepsilon})
\]

với một `ε>0` cố định. Nói cách khác, tỷ số `f(n)/n^p` phải giảm ít nhất theo một lũy thừa `n^{-ε}`, không chỉ giảm theo `1/log n` hay một hàm chậm hơn.

### 3.1. Ví dụ: `f(n)=n^p/log n`

Với `n` đủ lớn, ta có:

\[
\frac{n^p}{\log n}<n^p,
\]

và:

\[
\frac{n^p/\log n}{n^p}=\frac1{\log n}\to0.
\]

Vì vậy `f(n)=o(n^p)`. Nhưng với mọi `ε>0` cố định:

\[
\frac{n^p/\log n}{n^{p-\varepsilon}}
=\frac{n^\varepsilon}{\log n}\to\infty.
\]

Do đó không tồn tại `ε>0` cố định sao cho `n^p/log n=O(n^{p-ε})`. Hàm này nhỏ hơn `n^p`, nhưng không nhỏ hơn nó một khoảng cách đa thức.

### 3.2. Ví dụ: `f(n)=n^p/log² n`

Tương tự:

\[
\frac{n^p/\log^2 n}{n^p}=\frac1{\log^2 n}\to0,
\]

nhưng với mọi `ε>0`:

\[
\frac{n^p/\log^2 n}{n^{p-\varepsilon}}
=\frac{n^\varepsilon}{\log^2 n}\to\infty.
\]

Hàm này cũng là `o(n^p)` nhưng không thỏa điều kiện trường hợp 1. Thay `log n` bằng bất kỳ lũy thừa logarit cố định nào vẫn không tạo ra khoảng cách đa thức.

### 3.3. Vì sao `n^ε` khác `log^k n`?

Với mọi `ε>0` và mọi hằng số `k`, ta có:

\[
\log^k n=o(n^\varepsilon).
\]

Một lũy thừa dương của `n` cuối cùng lớn hơn mọi lũy thừa cố định của logarit. Vì vậy, chênh lệch theo `n^ε` là một khoảng cách tăng trưởng mạnh; chênh lệch theo logarit có thể nhỏ hơn rất nhiều và thường cần kỹ thuật riêng.

## 4. “Lớn hơn” không đồng nghĩa “lớn hơn đa thức”

Ở phía trên ngưỡng, giả sử `f(n)=ω(n^p)`. Điều này có nghĩa:

\[
\lim_{n\to\infty}\frac{f(n)}{n^p}=\infty.
\]

Tuy nhiên, trường hợp 3 của định lý Master yêu cầu mạnh hơn:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

với một `ε>0` cố định, đồng thời phải có điều kiện regularity. Một thừa số logarit tăng không đủ tạo ra khoảng cách đa thức.

### 4.1. Ví dụ: `f(n)=n^p log n`

Ta có:

\[
\frac{n^p\log n}{n^p}=\log n\to\infty,
\]

nên `f(n)=ω(n^p)`. Nhưng với mọi `ε>0` cố định:

\[
\frac{n^p\log n}{n^{p+\varepsilon}}
=\frac{\log n}{n^\varepsilon}\to0.
\]

Vì thế `n^p log n` không phải `Ω(n^{p+ε})` với bất kỳ `ε>0` cố định nào. Nó lớn hơn `n^p`, nhưng không lớn hơn một khoảng cách đa thức.

### 4.2. Ví dụ: `f(n)=n^p log² n`

Hàm này cũng lớn hơn `n^p` theo nghĩa `ω`, nhưng:

\[
\frac{n^p\log^2 n}{n^{p+\varepsilon}}
=\frac{\log^2 n}{n^\varepsilon}\to0
\]

với mọi `ε>0`. Do đó nó vẫn nằm trong vùng biên của ngưỡng đa thức.

## 5. Cây đệ quy giải thích vì sao cần khoảng cách đa thức

Ta có thể hiểu các điều kiện của định lý Master bằng cách cộng chi phí ở từng mức.

Ở mức `i`:

- Có `a^i` nút.
- Mỗi nút xử lý bài toán kích thước `n/b^i`.
- Chi phí ngoài đệ quy của một nút là `f(n/b^i)`.

Vì vậy, tổng chi phí ngoài đệ quy ở mức `i` là:

\[
W_i=a^i f(n/b^i).
\]

Với `a=b^p`, ta có thể viết:

\[
W_i=n^p\frac{f(n/b^i)}{(n/b^i)^p}.
\]

Biểu thức này cho thấy chi phí của một mức phụ thuộc vào tỷ lệ giữa `f(m)` và `m^p` tại kích thước con `m=n/b^i`.

### 5.1. Trường hợp 1: chi phí mức tăng dần về phía lá

Nếu `f(m)=O(m^{p-ε})`, thì:

\[
\begin{aligned}
W_i
&=a^i O\left((n/b^i)^{p-\varepsilon}\right)\\
&=O\left(n^{p-\varepsilon}b^{i\varepsilon}\right).
\end{aligned}
\]

Khi `i` tăng, `b^{iε}` tăng theo cấp số nhân. Do đó chi phí các mức tăng dần khi đi xuống cây và mức gần lá chi phối tổng. Ở mức lá có `Θ(n^p)` nút, mỗi nút có chi phí cơ sở `Θ(1)`, nên tổng chi phí lá là `Θ(n^p)`. Tổng chi phí toàn cây cũng là:

\[
T(n)=\Theta(n^p).
\]

Khoảng cách `ε` bảo đảm tổng các mức trong không tích lũy thêm một hệ số logarit không bị chặn so với chi phí lá.

### 5.2. Trường hợp 2: mỗi mức có chi phí cùng bậc

Nếu `f(m)=Θ(m^p)`, ta có:

\[
W_i=a^i\Theta((n/b^i)^p)=\Theta(n^p),
\]

vì `a=b^p`. Mỗi mức có chi phí cùng bậc `n^p`, và có `Θ(log n)` mức. Cộng các mức:

\[
T(n)=\Theta(n^p\log n).
\]

Đây là trường hợp cân bằng: không có một mức nào chi phối bằng một cấp số nhân; chi phí được tích lũy qua số mức logarit.

### 5.3. Trường hợp 3: chi phí giảm dần khi đi xuống cây

Nếu `f(m)=Ω(m^{p+ε})`, chi phí gốc có thể lớn hơn chi phí do các bài toán con tạo ra. Nhưng điều kiện tăng trưởng này một mình chưa đảm bảo chi phí giảm đều qua từng mức. Định lý Master chuẩn còn yêu cầu tồn tại `c<1` sao cho, với mọi `n` đủ lớn:

\[
a f(n/b)\le c f(n).
\]

Điều kiện này gọi là **regularity condition**. Nó cho biết tổng chi phí ở mức kế tiếp không vượt quá một tỷ lệ cố định nhỏ hơn `1` của mức trước:

\[
W_{i+1}\le cW_i.
\]

Do đó tổng chi phí ngoài đệ quy bị chặn bởi cấp số nhân:

\[
W_0+W_1+W_2+\cdots
\le f(n)(1+c+c^2+\cdots)
=O(f(n)).
\]

Mức gốc đã có chi phí `f(n)`, nên tổng cũng có cận dưới `Ω(f(n))`. Khoảng cách đa thức đảm bảo chi phí lá `Θ(n^p)` không lớn hơn bậc `f(n)`. Kết hợp lại:

\[
T(n)=\Theta(f(n)).
\]

## 6. Ví dụ đối chiếu với cùng một ngưỡng

Xét:

\[
T(n)=2T(n/2)+f(n),
\]

với `T(1)=Θ(1)`. Ở đây `a=2`, `b=2`, nên:

\[
p=\log_2 2=1.
\]

Ngưỡng tới hạn là `n^p=n`.

| `f(n)` | Quan hệ với `n` | Kết quả |
|---|---|---|
| `n^{1/2}` | Nhỏ hơn đa thức, `ε=1/2` | `Θ(n)` |
| `n` | Cùng bậc | `Θ(n log n)` |
| `n^{3/2}` | Lớn hơn đa thức, `ε=1/2`; regularity đúng | `Θ(n^{3/2})` |
| `n/log n` | Nhỏ hơn nhưng không có khoảng cách đa thức | `Θ(n log log n)` |
| `n log n` | Lớn hơn nhưng không có khoảng cách đa thức | `Θ(n log² n)` |

Ba dòng đầu thuộc ba trường hợp chuẩn. Hai dòng cuối nằm sát ngưỡng hơn và cần cộng chi phí các mức để xác định kết quả.

### 6.1. Tính chi tiết với `f(n)=n/log n`

Ở mức `i`, có `2^i` bài toán kích thước `n/2^i`. Chi phí mức đó là:

\[
W_i=2^i\frac{n/2^i}{\log(n/2^i)}
=\frac{n}{\log n-i\log2}.
\]

Giả sử `n=2^L` và dừng khi kích thước còn một hằng số lớn hơn `1`. Đổi chỉ số để tính từ mức gần lá lên gốc, tổng có dạng:

\[
\Theta\left(n\sum_{j=1}^{L}\frac1j\right)
=\Theta(n\log L).
\]

Vì `L=Θ(log n)`, ta được:

\[
T(n)=\Theta(n\log\log n).
\]

Chi phí lá `Θ(n)` nhỏ hơn tổng chi phí các mức trong một hệ số `Θ(log log n)`.

### 6.2. Tính chi tiết với `f(n)=n log n`

Ở mức `i`:

\[
W_i=2^i\left(\frac n{2^i}\log\frac n{2^i}\right)
=n(\log n-i\log2).
\]

Tổng chi phí các mức là một tổng số học:

\[
\begin{aligned}
\sum_{i=0}^{L-1}W_i
&=n\sum_{j=1}^{L}j\log2\\
&=\Theta(nL^2)\\
&=\Theta(n\log^2 n).
\end{aligned}
\]

Vì vậy:

\[
T(n)=\Theta(n\log^2 n).
\]

## 7. Mở rộng cho `f(n)=Θ(n^p log^k n)`

Các trường hợp sát ngưỡng có thể được xử lý bằng cách tính tổng từng mức. Giả sử:

\[
f(n)=\Theta(n^p\log^k n),
\]

với `k` là hằng số thực và kích thước con giảm theo tỷ lệ cố định. Ở mức `i`:

\[
\begin{aligned}
W_i
&=a^i\Theta\left((n/b^i)^p\log^k(n/b^i)\right)\\
&=\Theta\left(n^p(\log(n/b^i))^k\right).
\end{aligned}
\]

Đặt `L=Θ(log n)`. Khi đổi chỉ số từ mức gốc xuống mức gần lá, tổng tương đương:

\[
n^p\sum_{j=1}^{L}j^k,
\]

ngoài các hệ số hằng do cơ số logarit. Hành vi của tổng phụ thuộc vào `k`:

| Miền của `k` | Tổng các mức | Nghiệm |
|---|---|---|
| `k>-1` | `Θ(L^{k+1})` | `Θ(n^p log^{k+1} n)` |
| `k=-1` | `Θ(log L)` | `Θ(n^p log log n)` |
| `k<-1` | `Θ(1)` | `Θ(n^p)` |

Đặc biệt, phiên bản mở rộng quen thuộc với `k≥0` cho kết quả:

\[
T(n)=\Theta(n^p\log^{k+1}n).
\]

Khi `k=-1`, tổng trở thành tổng điều hòa và tạo ra hệ số `log log n`. Khi `k<-1`, tổng các mức bị chặn bởi hằng số; chi phí lá `Θ(n^p)` giữ vai trò quyết định.

### 7.1. Ví dụ với thừa số logarit ở mẫu

Xét:

\[
T(n)=2T(n/2)+\frac{n}{\log^q n}.
\]

Ta có `p=1` và `k=-q`:

- Nếu `0<q<1`, `T(n)=Θ(n\log^{1-q}n)`.
- Nếu `q=1`, `T(n)=Θ(n\log\log n)`.
- Nếu `q>1`, `T(n)=Θ(n)`.

Các kết quả này được suy ra bằng cách cộng chi phí các mức và cộng chi phí lá; chúng không thể được kết luận chỉ từ dấu so sánh `f(n)<n`.

## 8. Vì sao trường hợp 3 còn cần regularity?

Khoảng cách đa thức `f(n)=Ω(n^{p+ε})` nói rằng chi phí ở gốc lớn hơn chi phí lá theo một bậc đa thức. Nhưng nếu `f` thay đổi thất thường theo kích thước, chi phí ở một số mức sâu có thể lớn bất thường. Khi đó, không thể chỉ nhìn vào `f(n)` ở gốc rồi mặc định các mức còn lại tạo thành một tổng hình học giảm dần.

Điều kiện:

\[
a f(n/b)\le c f(n),\qquad 0<c<1,
\]

kiểm soát trực tiếp tổng chi phí của mức kế tiếp. Nó bảo đảm chi phí giảm theo một tỷ lệ cố định khi đi xuống cây, nên tổng các mức được chặn bởi một cấp số nhân hội tụ.

Với hàm dạng lũy thừa `f(n)=n^{p+ε}`:

\[
\begin{aligned}
a f(n/b)
&=a(n/b)^{p+\varepsilon}\\
&=\frac{a}{b^{p+\varepsilon}}n^{p+\varepsilon}\\
&=b^{-\varepsilon}f(n).
\end{aligned}
\]

Vì `b^{-ε}<1`, điều kiện regularity được thỏa mãn với `c=b^{-ε}`. Với hàm tổng quát, phải kiểm tra điều kiện này hoặc dùng một phương pháp khác để chặn tổng chi phí các mức.

Regularity là một điều kiện đủ của trường hợp 3 trong định lý Master chuẩn. Nếu điều kiện không thỏa, điều đó không tự động chứng minh kết quả `Θ(f(n))` sai; nó chỉ có nghĩa là chưa thể áp dụng trực tiếp trường hợp 3 và cần phân tích thêm.

## 9. Phân biệt các quan hệ tiệm cận thường bị nhầm

| Ký hiệu | Ý nghĩa | Có đủ cho khoảng cách đa thức không? |
|---|---|---|
| `f(n)=O(g(n))` | Cận trên tiệm cận | Không |
| `f(n)=o(g(n))` | Nhỏ hơn theo tỷ số tiến về `0` | Không |
| `f(n)=Ω(g(n))` | Cận dưới tiệm cận | Không |
| `f(n)=ω(g(n))` | Lớn hơn theo tỷ số tiến đến vô hạn | Không |
| `f(n)=O(g(n)/n^ε)` | Nhỏ hơn `g` một khoảng cách đa thức | Có, cho trường hợp 1 |
| `f(n)=Ω(g(n)n^ε)` | Lớn hơn `g` một khoảng cách đa thức | Có phần tăng trưởng của trường hợp 3; còn cần regularity |
| `f(n)=Θ(g(n))` | Cùng bậc tiệm cận | Đây là trường hợp cân bằng nếu `g=n^p` |

`o` và `ω` mô tả quan hệ tỷ số chặt hơn `O` và `Ω`, nhưng vẫn cho phép chênh lệch chậm như logarit. Khoảng cách đa thức đòi hỏi một số mũ chênh lệch cố định.

## 10. Quy trình chọn trường hợp của định lý Master

Khi giải `T(n)=aT(n/b)+f(n)`, hãy làm theo thứ tự:

1. **Kiểm tra dạng truy hồi:** Xác nhận có số bài toán con cố định `a`, kích thước mỗi bài toán con `n/b` và chi phí ngoài đệ quy `f(n)`.
2. **Tính ngưỡng tới hạn:** Tính `p=log_b a` và viết `n^p`.
3. **So sánh bằng tỷ số hoặc số mũ:** Đừng chỉ nhìn giá trị lớn hơn/nhỏ hơn; hãy tìm `ε>0` cố định nếu muốn dùng trường hợp 1 hoặc 3.
4. **Kiểm tra phía dưới:** Nếu `f(n)=O(n^{p-ε})`, dùng trường hợp 1 để kết luận `Θ(n^p)`.
5. **Kiểm tra cân bằng:** Nếu `f(n)=Θ(n^p)`, dùng trường hợp 2 để kết luận `Θ(n^p log n)`.
6. **Kiểm tra phía trên:** Nếu `f(n)=Ω(n^{p+ε})`, kiểm tra thêm regularity trước khi dùng trường hợp 3.
7. **Xử lý vùng biên:** Nếu `f(n)=n^p` nhân hoặc chia cho lũy thừa logarit, hãy cộng chi phí các mức hoặc dùng dạng mở rộng phù hợp.
8. **Kiểm tra điều kiện cơ sở và làm tròn:** Nêu miền `n`, ngưỡng dừng và giả định về `n` là lũy thừa của `b` nếu cần.

## 11. Những lỗi thường gặp

- **Dùng `f(n)=o(n^p)` như thể đó là trường hợp 1:** `n^p/log n` là phản ví dụ; cần `O(n^{p-ε})` với `ε` cố định.
- **Dùng `f(n)=ω(n^p)` như thể đó là trường hợp 3:** `n^p log n` lớn hơn nhưng không có khoảng cách đa thức.
- **Chọn `ε` thay đổi theo `n`:** Định lý yêu cầu một `ε>0` cố định, không phải một số dương tiến về `0`.
- **Quên regularity ở trường hợp 3:** Tăng trưởng đa thức phía trên chưa đủ để bảo đảm tổng các mức bị chi phối bởi gốc.
- **Nhầm chi phí một nút với chi phí toàn mức:** Phải nhân với số nút ở mức đó.
- **Nhầm số mức với tổng thời gian:** `Θ(log n)` mức có thể cho tổng `Θ(n)`, `Θ(n log n)` hoặc dạng khác tùy chi phí mỗi mức.
- **Áp dụng định lý Master cho truy hồi không đúng dạng:** Kích thước con không đều hoặc số nhánh phụ thuộc `n` có thể cần phương pháp khác.
- **Bỏ qua chi phí lá:** Lá có `Θ(n^p)` nút và có thể quyết định kết quả khi chi phí mức trong nhỏ.
- **Cho rằng không thỏa điều kiện là kết quả sai:** Điều đó chỉ có nghĩa giả thiết của trường hợp đang xét chưa được chứng minh.

## 12. Kết luận

Định lý Master không phân loại truy hồi chỉ bằng việc `f(n)` lớn hơn hay nhỏ hơn `n^p`, với `p=log_b a`. Trường hợp 1 yêu cầu `f(n)` nhỏ hơn ngưỡng một khoảng cách đa thức `n^ε`; trường hợp 3 yêu cầu `f(n)` lớn hơn ngưỡng một khoảng cách đa thức và thỏa điều kiện regularity. Nếu chỉ có `o(n^p)` hoặc `ω(n^p)`, hàm vẫn có thể nằm rất sát ngưỡng do khác biệt chỉ là thừa số logarit.

Khi `f(n)=n^p log^k n`, chi phí từng mức cho thấy các thừa số logarit có thể làm kết quả tăng thêm một bậc logarit; tại `k=-1`, tổng điều hòa tạo `log log n`, còn khi `k<-1`, chi phí lá giữ vai trò chi phối. Vì vậy, hãy tìm khoảng cách số mũ cố định trước khi áp dụng trường hợp chuẩn; nếu không có, hãy phân tích tổng chi phí theo mức hoặc dùng dạng mở rộng thích hợp.
