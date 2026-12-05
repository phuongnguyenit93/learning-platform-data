# Quy nạp mạnh và quan hệ với quy nạp thông thường

Quy nạp toán học chứng minh một mệnh đề đúng cho cả một dãy số nguyên bằng cách xác nhận trường hợp bắt đầu và chứng minh tính đúng được truyền sang các trường hợp tiếp theo. Trong quy nạp thông thường, bước truyền thường chỉ dùng trường hợp ngay trước đó. Nhưng nhiều bài toán có cấu trúc đệ quy cần dựa vào nhiều trường hợp nhỏ hơn, thậm chí cần chọn một trường hợp nhỏ tùy ý. Khi đó, **quy nạp mạnh** là cách trình bày tự nhiên hơn.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, quy nạp giúp lập luận về tính đúng đắn của công thức, cấu trúc dữ liệu và thuật toán. Bài học thuộc chương **Quy nạp và bất biến**, tập trung vào phát biểu quy nạp mạnh, sự tương đương của nó với quy nạp thông thường, cách chọn giả thiết quy nạp và ứng dụng vào các bài toán có quan hệ với nhiều trường hợp nhỏ hơn.

Sau bài học, bạn có thể:

- Viết đúng giả thiết và bước quy nạp mạnh trên một miền số nguyên bắt đầu xác định.
- Phân biệt quy nạp mạnh với quy nạp thông thường và hiểu vì sao hai nguyên lý tương đương.
- Chọn các trường hợp cơ sở phù hợp với quy tắc truy hồi hoặc cấu trúc bài toán.
- Dùng quy nạp mạnh để chứng minh một kết quả phụ thuộc vào nhiều kích thước nhỏ hơn.
- Nhận diện cách dùng quy nạp mạnh trong thuật toán đệ quy và lập luận về tính đúng đắn.

## 1. Ôn lại quy nạp thông thường

Giả sử `P(n)` là một mệnh đề được xác định cho các số nguyên `n ≥ n₀`. Nguyên lý quy nạp toán học thông thường gồm hai phần:

1. **Cơ sở quy nạp:** chứng minh `P(n₀)` đúng.
2. **Bước quy nạp:** với một số nguyên tùy ý `k ≥ n₀`, giả sử `P(k)` đúng và chứng minh `P(k+1)` đúng.

Khi hai phần được chứng minh, ta kết luận:

\[
\forall n\ge n_0,\quad P(n).
\]

Giả sử `P(k)` trong bước quy nạp được gọi là **giả thiết quy nạp**. Ta chỉ được dùng nó để chứng minh `P(k+1)` sau khi đã nêu rõ đây là giả sử tạm thời của bước quy nạp.

### Ví dụ quen thuộc

Chứng minh tổng n số nguyên dương đầu tiên:

\[
1+2+\cdots+n=\frac{n(n+1)}{2},\qquad n\ge1.
\]

Đặt `P(n)` là đẳng thức trên.

- **Cơ sở:** với `n=1`, hai vế đều bằng 1, nên `P(1)` đúng.
- **Bước quy nạp:** giả sử `P(k)` đúng, tức tổng đến k bằng `k(k+1)/2`. Khi đó:

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

Đây là công thức cần chứng minh tại `k+1`. Theo quy nạp thông thường, đẳng thức đúng với mọi `n≥1`.

Trong ví dụ này, chỉ cần biết tổng ở bước k để tính tổng ở bước kế tiếp. Nhưng không phải bài toán nào cũng có tính chất như vậy.

## 2. Phát biểu quy nạp mạnh

**Quy nạp mạnh** (strong induction), còn gọi là quy nạp hoàn toàn, thay giả thiết “`P(k)` đúng” bằng giả thiết mạnh hơn: “mọi mệnh đề từ trường hợp bắt đầu đến `P(k)` đều đúng”.

Với mệnh đề `P(n)` trên các số nguyên `n≥n₀`, ta chứng minh:

1. **Cơ sở quy nạp:** chứng minh `P(n₀)` đúng.
2. **Bước quy nạp mạnh:** với một số nguyên tùy ý `k≥n₀`, giả sử:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

đều đúng, rồi chứng minh `P(k+1)` đúng.

Kết luận vẫn là:

\[
\forall n\ge n_0,\quad P(n).
\]

Có thể viết gọn giả thiết của bước quy nạp mạnh như sau:

\[
\left(\forall j\in\mathbb{Z},\;n_0\le j\le k\Rightarrow P(j)\right)
\;\Longrightarrow\;P(k+1).
\]

Điểm khác biệt nằm ở phạm vi giả thiết. Ở bước k, ta có thể sử dụng bất kỳ `P(j)` nào với `n₀≤j≤k`, miễn là lập luận chỉ dùng các trường hợp đã nằm trong phạm vi giả thiết. Không được dùng `P(k+1)` hoặc một trường hợp lớn hơn vì đó chính là điều cần chứng minh hoặc chưa được xác lập.

### So sánh hai dạng quy nạp

| Thành phần | Quy nạp thông thường | Quy nạp mạnh |
|---|---|---|
| Cơ sở | Chứng minh `P(n₀)` | Chứng minh `P(n₀)` |
| Giả thiết ở bước k | Chỉ `P(k)` | Tất cả `P(n₀),...,P(k)` |
| Mục tiêu ở bước k | `P(k+1)` | `P(k+1)` |
| Khi phù hợp | Trường hợp mới phụ thuộc trực tiếp vào trường hợp trước | Trường hợp mới có thể phụ thuộc vào nhiều trường hợp nhỏ hơn |

Quy nạp mạnh không thay đổi miền cần chứng minh. Nó chỉ cung cấp một giả thiết quy nạp rộng hơn, thuận tiện khi bài toán có quan hệ truy hồi phức tạp.

## 3. Vì sao quy nạp mạnh và quy nạp thông thường tương đương?

Hai nguyên lý có cách phát biểu khác nhau nhưng có sức mạnh logic tương đương trên các số nguyên liên tiếp. Mỗi nguyên lý có thể được suy ra từ nguyên lý còn lại.

### Từ quy nạp thông thường suy ra quy nạp mạnh

Giả sử ta có:

- `P(n₀)` đúng.
- Với mọi `k≥n₀`, nếu `P(n₀),P(n₀+1),...,P(k)` đều đúng thì `P(k+1)` đúng.

Ta muốn chứng minh mọi `P(n)` đúng bằng quy nạp thông thường. Định nghĩa mệnh đề mới:

\[
Q(n):\quad P(n_0)\land P(n_0+1)\land\cdots\land P(n).
\]

Nói cách khác, `Q(n)` khẳng định tất cả trường hợp từ n₀ đến n đều đúng.

**Cơ sở:** `Q(n₀)` chính là `P(n₀)`, nên đúng.

**Bước quy nạp:** giả sử `Q(k)` đúng. Theo định nghĩa, ta biết tất cả `P(n₀),...,P(k)` đều đúng. Dùng giả thiết quy nạp mạnh, suy ra `P(k+1)` đúng. Kết hợp với các mệnh đề trước đó, ta có `Q(k+1)` đúng.

Theo quy nạp thông thường, `Q(n)` đúng với mọi `n≥n₀`. Vì `Q(n)` bao hàm `P(n)`, suy ra `P(n)` đúng với mọi n trong miền xét.

### Từ quy nạp mạnh suy ra quy nạp thông thường

Giả sử ta có cơ sở `P(n₀)` và bước quy nạp thông thường:

\[
P(k)\Rightarrow P(k+1),\qquad k\ge n_0.
\]

Để áp dụng nguyên lý quy nạp mạnh, giả sử tất cả `P(n₀),...,P(k)` đều đúng. Trong các mệnh đề đó có `P(k)`. Theo bước quy nạp thông thường, `P(k+1)` đúng. Vậy điều kiện của bước quy nạp mạnh được thỏa mãn, và nguyên lý quy nạp mạnh cho ta `P(n)` đúng với mọi `n≥n₀`.

Hai chiều suy ra nhau chứng minh rằng quy nạp mạnh và quy nạp thông thường tương đương về khả năng chứng minh. Chọn quy nạp mạnh không làm thay đổi kết quả có thể chứng minh; nó làm cho giả thiết quy nạp phù hợp hơn với cấu trúc của một số bài toán.

## 4. Ví dụ chính: mọi số nguyên lớn hơn 1 đều có ước nguyên tố

Ta chứng minh rằng mọi số nguyên `n≥2` đều có thể chia hết cho ít nhất một số nguyên tố. Bài toán này phù hợp với quy nạp mạnh vì nếu n là hợp số, ta có thể phải xét một ước nhỏ hơn n, không nhất thiết là `n-1`.

**Mệnh đề:** Với mọi số nguyên `n≥2`, tồn tại số nguyên tố p sao cho `p` chia hết n.

Đặt `P(n)` là mệnh đề trên.

**Cơ sở:** với `n=2`, số 2 là số nguyên tố và 2 chia hết 2. Vậy `P(2)` đúng.

**Bước quy nạp mạnh:** xét một số nguyên `k≥2`. Giả sử `P(2),P(3),...,P(k)` đều đúng. Ta chứng minh `P(k+1)`.

- Nếu `k+1` là số nguyên tố, chọn `p=k+1`; khi đó p chia hết `k+1`.
- Nếu `k+1` là hợp số, theo định nghĩa hợp số tồn tại các số nguyên a, b sao cho:

\[
k+1=ab,\qquad 2\le a\le k,\qquad 2\le b\le k.
\]

Vì `a≤k` và `a≥2`, giả thiết quy nạp mạnh cho biết a có một ước nguyên tố p. Do p chia hết a và a chia hết `k+1`, p cũng chia hết `k+1`. Vậy `P(k+1)` đúng.

Trong cả hai trường hợp, `P(k+1)` đều đúng. Theo quy nạp mạnh, mọi số nguyên `n≥2` đều có ít nhất một ước nguyên tố. `□`

Ví dụ này cho thấy vì sao giả thiết mạnh hữu ích: khi `k+1` là hợp số, ta dùng tính chất của thừa số a, mà a có thể nhỏ hơn k rất nhiều. Chỉ giả sử `P(k)` sẽ không trực tiếp cung cấp thông tin về a.

Từ kết quả này có thể tiếp tục chứng minh mọi số nguyên lớn hơn 1 đều phân tích được thành tích các số nguyên tố. Để chứng minh sự tồn tại của phân tích, ta có thể dùng chính quy nạp mạnh:

- Nếu n là số nguyên tố, n đã là tích gồm một thừa số nguyên tố.
- Nếu n là hợp số, viết `n=ab` với `2≤a,b<n`. Theo giả thiết quy nạp mạnh, a và b đều phân tích được thành tích các số nguyên tố; ghép hai phân tích lại ta được phân tích của n.

Lập luận này chỉ chứng minh sự tồn tại của phân tích. Tính duy nhất của phân tích thành thừa số nguyên tố là một kết quả riêng, cần chứng minh thêm.

## 5. Khi nào cần nhiều trường hợp cơ sở?

Quy nạp mạnh không bắt buộc chỉ có một trường hợp cơ sở. Số trường hợp cơ sở phải đủ để bắt đầu quy trình suy luận, đặc biệt khi công thức truy hồi hoặc cấu trúc đệ quy cần nhiều giá trị trước đó.

Giả sử muốn chứng minh `P(n)` với `n≥n₀`, và bước quy nạp tại n cần dùng r trường hợp trước đó:

\[
P(n),P(n+1),\ldots,P(n+r-1)
\quad\text{để suy ra}\quad P(n+r).
\]

Khi đó, ta thường chứng minh các trường hợp cơ sở:

\[
P(n_0),P(n_0+1),\ldots,P(n_0+r-1),
\]

rồi chứng minh bước quy nạp cho mọi n thích hợp. Quy nạp mạnh cho phép dùng toàn bộ các trường hợp đã chứng minh trước đó.

### Ví dụ: dãy Fibonacci

Xét dãy được định nghĩa bởi:

\[
F_0=0,\qquad F_1=1,\qquad F_{n+2}=F_{n+1}+F_n\quad(n\ge0).
\]

Để chứng minh một tính chất của `F_n`, ta cần hai giá trị ban đầu vì mỗi giá trị mới phụ thuộc vào hai giá trị đứng trước. Ví dụ, chứng minh:

\[
F_n\le 2^n,\qquad n\ge0.
\]

**Cơ sở:** `F₀=0≤1=2⁰` và `F₁=1≤2=2¹`.

**Bước quy nạp mạnh:** giả sử `F_j≤2^j` với mọi `0≤j≤k`, trong đó `k≥1`. Ta có:

\[
\begin{aligned}
F_{k+1}&=F_k+F_{k-1}\\
&\le 2^k+2^{k-1}\\
&\le 2^k+2^k=2^{k+1}.
\end{aligned}
\]

Vậy bất đẳng thức đúng ở bước k+1. Theo quy nạp mạnh, `F_n≤2^n` với mọi `n≥0`.

Trong ví dụ này, ta cần hai trường hợp cơ sở để bước truy hồi có đủ dữ liệu. Giả thiết mạnh cung cấp cả `F_k` và `F_{k-1}`; thực tế có thể dùng giả thiết yếu hơn chỉ gồm hai mệnh đề đó, nhưng phát biểu quy nạp mạnh vẫn hợp lệ.

## 6. Phương pháp phần tử nhỏ nhất

Một cách nhìn khác về quy nạp mạnh là **phương pháp phần tử nhỏ nhất** (well-ordering / least counterexample method). Tập các số nguyên không âm có tính chất thứ tự tốt: mọi tập con không rỗng đều có phần tử nhỏ nhất.

Để chứng minh `P(n)` đúng với mọi `n≥n₀`, ta có thể giả sử tồn tại ít nhất một phản ví dụ, tức một n không thỏa P(n). Vì tập các phản ví dụ là tập con không rỗng của các số nguyên từ n₀ trở đi, nó có phần tử nhỏ nhất m.

Do m là phản ví dụ nhỏ nhất:

- Mọi số nguyên k với `n₀≤k<m` đều thỏa P(k).
- Nếu từ các trường hợp nhỏ hơn m có thể suy ra P(m), ta có mâu thuẫn với việc m là phản ví dụ.

Vì vậy không thể có phản ví dụ và P(n) đúng với mọi n trong miền xét.

### Sơ đồ lập luận

```mermaid
flowchart TD
    A[Giả sử có phản ví dụ] --> B[Chọn phản ví dụ nhỏ nhất m]
    B --> C[Mọi trường hợp từ n0 đến m-1 đều đúng]
    C --> D[Dùng các trường hợp nhỏ hơn để suy ra P(m)]
    D --> E[Mâu thuẫn: m vừa đúng vừa là phản ví dụ]
    E --> F[Không có phản ví dụ]
```

Phương pháp này đặc biệt tự nhiên khi định nghĩa đối tượng dựa trên những đối tượng nhỏ hơn, hoặc khi cần chứng minh rằng một quá trình giảm kích thước không thể tiếp tục mãi mà không đạt trường hợp cơ sở.

## 7. Áp dụng trong thuật toán đệ quy

Một thuật toán đệ quy thường giải bài toán kích thước n bằng cách gọi lại chính nó trên một hoặc nhiều bài toán nhỏ hơn. Để chứng minh thuật toán đúng, ta thường chứng minh rằng lời giải đúng cho các kích thước nhỏ hơn sẽ dẫn đến lời giải đúng cho kích thước hiện tại. Đây chính là cấu trúc của quy nạp mạnh.

### Ví dụ: tìm ước nguyên tố bằng cách phân rã

Xét một thủ tục khái niệm:

```text
findPrimeDivisor(n):
    if n is prime:
        return n
    find a divisor d with 1 < d < n
    return findPrimeDivisor(d)
```

Với n≥2, nếu n không nguyên tố thì n là hợp số và có ước d thỏa `1<d<n`. Mỗi lời gọi đệ quy chuyển sang một số nguyên nhỏ hơn n nhưng vẫn lớn hơn 1. Quy nạp mạnh có thể chứng minh lời gọi trên mọi đầu vào nhỏ hơn đều trả về một ước nguyên tố; từ đó suy ra lời gọi hiện tại cũng trả về một ước nguyên tố của n.

Để chứng minh thủ tục thực sự kết thúc, ta còn cần lập luận về tiến triển: mỗi lời gọi giảm một đại lượng nguyên dương (ở đây là n), nên không thể có chuỗi giảm vô hạn. Tính đúng đắn và tính kết thúc là hai thuộc tính liên quan nhưng cần được chứng minh rõ ràng.

### Phân tích một thuật toán chia bài toán thành phần nhỏ

Giả sử thuật toán giải kích thước n bằng cách chia thành các kích thước `a(n)` và `b(n)`, trong đó cả hai đều nhỏ hơn n. Một chứng minh quy nạp mạnh có thể dùng giả thiết rằng thuật toán đã đúng với mọi kích thước nhỏ hơn n để suy ra kết quả ở kích thước n.

Các bước thường là:

1. Xác định kích thước nhỏ nhất mà thuật toán không cần gọi đệ quy và chứng minh trường hợp đó đúng.
2. Giả sử thuật toán đúng với mọi kích thước hợp lệ nhỏ hơn n.
3. Dùng giả thiết để xác nhận các lời gọi đệ quy đều trả lời đúng.
4. Chứng minh cách kết hợp các kết quả con tạo ra lời giải đúng cho kích thước n.
5. Chứng minh kích thước các lời gọi con thật sự giảm để bảo đảm lập luận quy nạp áp dụng được.

Không phải cứ có lời gọi đệ quy là tự động có một chứng minh đúng. Cần nêu rõ trường hợp cơ sở, kích thước giảm và lý do kết hợp kết quả con bảo toàn đặc tả.

## 8. Cách chọn giữa quy nạp thông thường và quy nạp mạnh

Hai phương pháp tương đương, vì vậy hãy chọn cách giúp giả thiết quy nạp dễ sử dụng nhất.

**Dùng quy nạp thông thường khi:**

- Trường hợp n+1 được suy ra trực tiếp từ trường hợp n.
- Một bất đẳng thức hoặc công thức có thể biến đổi bằng cách thay n thành n+1 và dùng đúng một giả thiết `P(n)`.
- Bài toán có một tiến trình tuần tự, mỗi bước chỉ phụ thuộc bước ngay trước.

**Dùng quy nạp mạnh khi:**

- Trường hợp n có thể phụ thuộc vào nhiều trường hợp nhỏ hơn n.
- Một đối tượng có thể được phân rã thành các phần có kích thước khác nhau.
- Bài toán có cấu trúc đệ quy hoặc truy hồi với nhiều nhánh.
- Lập luận thuận tiện hơn khi biết tất cả trường hợp nhỏ hơn đã đúng.

Ví dụ phân tích thừa số nguyên tố tự nhiên hơn với quy nạp mạnh vì một hợp số có thể được phân tích thành các thừa số nhỏ hơn không nhất thiết là n-1. Dãy Fibonacci có thể chứng minh bằng quy nạp thông thường nếu giả thiết được mở rộng để chứa hai trường hợp liên tiếp; quy nạp mạnh thể hiện trực tiếp rằng cả hai trường hợp trước đều được phép dùng.

## 9. Những lỗi thường gặp

- **Chỉ nêu “giả sử các trường hợp trước đúng” mà không chỉ rõ phạm vi:** hãy viết rõ `n₀≤j≤k`.
- **Quên trường hợp cơ sở:** giả thiết quy nạp không tự chứng minh được trường hợp bắt đầu.
- **Thiếu các cơ sở cho truy hồi nhiều bước:** nếu bước chứng minh cần hai giá trị trước đó, phải khởi tạo đủ các trường hợp đầu.
- **Dùng trường hợp chưa được chứng minh:** không được dùng `P(k+1)` để chứng minh chính `P(k+1)` hoặc dùng chỉ số lớn hơn k trong giả thiết mạnh.
- **Chọn sai miền:** xác định rõ n bắt đầu từ 0, 1 hay một giá trị khác.
- **Nhầm “mọi trường hợp trước” với “một vài trường hợp trước”:** giả thiết mạnh bao phủ toàn bộ khoảng từ n₀ đến k, dù trong bước cụ thể chỉ cần dùng một vài phần tử.
- **Không chứng minh kích thước giảm trong thuật toán đệ quy:** nếu lời gọi con không nhỏ hơn bài toán hiện tại, giả thiết quy nạp có thể không áp dụng và thuật toán có thể không kết thúc.
- **Khẳng định hai nguyên lý khác sức mạnh:** quy nạp mạnh và quy nạp thông thường tương đương; khác biệt chủ yếu là cách tổ chức giả thiết.

## 10. Quy trình viết chứng minh quy nạp mạnh

Khi trình bày một chứng minh, có thể theo mẫu:

```text
Đặt P(n) là mệnh đề cần chứng minh với n >= n0.

Cơ sở quy nạp:
Kiểm tra P(n0) (và các trường hợp cơ sở bổ sung nếu cần).

Bước quy nạp mạnh:
Cho k >= n0. Giả sử P(j) đúng với mọi j từ n0 đến k.
Từ giả thiết đó, chứng minh P(k+1).

Kết luận:
Theo nguyên lý quy nạp mạnh, P(n) đúng với mọi n >= n0.
```

Trước khi kết thúc, hãy tự kiểm tra:

1. Mệnh đề P(n) có được định nghĩa cho toàn bộ miền cần chứng minh không?
2. Các trường hợp cơ sở đã đủ để bắt đầu bước quy nạp chưa?
3. Giả thiết mạnh có bao phủ đúng các chỉ số nhỏ hơn hoặc bằng k không?
4. Mỗi lần dùng giả thiết quy nạp có chỉ rõ chỉ số đang dùng và vì sao nó nhỏ hơn k+1 không?
5. Kết luận có bao phủ toàn bộ miền từ n₀ trở đi không?

## 11. Bài tập tự kiểm tra

**Bài 1 – Phát biểu nguyên lý.** Viết phát biểu quy nạp mạnh cho mệnh đề `P(n)` với `n≥3`. Nêu rõ cơ sở và phạm vi của giả thiết quy nạp trong bước chứng minh `P(k+1)`.

**Bài 2 – So sánh hai nguyên lý.** Giải thích vì sao quy nạp thông thường là một trường hợp riêng của quy nạp mạnh. Sau đó trình bày ý tưởng dùng `Q(n)=P(n₀)∧...∧P(n)` để suy ra quy nạp mạnh từ quy nạp thông thường.

**Bài 3 – Ước nguyên tố.** Hoàn thiện chứng minh bằng quy nạp mạnh rằng mọi số nguyên `n≥2` có ít nhất một ước nguyên tố. Vì sao trường hợp hợp số cần giả thiết về các số nhỏ hơn n?

**Bài 4 – Phân tích thành thừa số.** Dùng quy nạp mạnh chứng minh mọi số nguyên `n≥2` có thể viết thành tích của một hoặc nhiều số nguyên tố. Phân biệt kết quả tồn tại này với tính duy nhất của phân tích.

**Bài 5 – Truy hồi nhiều bước.** Cho dãy `a₀=1`, `a₁=2` và `aₙ₊₂=aₙ₊₁+aₙ` với n≥0. Muốn chứng minh một tính chất của mọi phần tử dãy, cần những trường hợp cơ sở nào? Viết khung bước quy nạp mạnh.

**Bài 6 – Phản ví dụ nhỏ nhất.** Giải thích vì sao nếu tập phản ví dụ của một mệnh đề trên các số nguyên từ n₀ trở đi không rỗng thì có thể chọn phản ví dụ nhỏ nhất. Làm thế nào giả thiết quy nạp mạnh tạo ra mâu thuẫn với tính nhỏ nhất đó?

**Bài tập tổng hợp:** Một thuật toán xử lý đầu vào kích thước n bằng cách chia thành hai bài toán con có kích thước nhỏ hơn n, sau đó kết hợp kết quả. Hãy viết khung chứng minh quy nạp mạnh cho tính đúng đắn của thuật toán. Nêu trường hợp cơ sở, giả thiết quy nạp, điều kiện về kích thước bài toán con và nghĩa vụ chứng minh ở bước kết hợp.

Quy nạp mạnh là lựa chọn tự nhiên khi một trường hợp cần được xây dựng từ nhiều trường hợp nhỏ hơn. Hãy xác định rõ miền, các cơ sở và mọi chỉ số được phép dùng trong giả thiết; khi đó, lập luận sẽ cho thấy vì sao tính đúng lan truyền đến tất cả trường hợp cần chứng minh.
