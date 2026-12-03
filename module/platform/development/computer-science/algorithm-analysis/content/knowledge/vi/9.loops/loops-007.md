# Tổng điều hòa từ các bước nhảy phụ thuộc chỉ số

Trong một vòng lặp lồng nhau, số lần lặp của vòng trong không phải lúc nào cũng giống nhau ở mỗi lượt của vòng ngoài. Nếu bước nhảy của vòng trong phụ thuộc vào chỉ số `i` của vòng ngoài, số lần lặp có thể tỷ lệ với `n/i`. Khi cộng chi phí của tất cả các lượt, ta thu được tổng điều hòa:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n.
\]

Vì `H_n = Θ(log n)`, một mẫu vòng lặp có `n` lượt bên ngoài và khoảng `n/i` lượt bên trong ở lượt thứ `i` thường có tổng thời gian `Θ(n log n)`. Đây là một cách phổ biến để phân tích thuật toán duyệt các bội số, xử lý ước số hoặc cập nhật cấu trúc theo khoảng cách tăng dần.

Bài học này tập trung vào cách đếm chính xác số lần lặp, biến số lần lặp thành tổng điều hòa, chứng minh bậc tăng trưởng bằng cận tích phân và mở rộng kết quả khi bước nhảy là một hàm khác của chỉ số.

## 1. Mẫu vòng lặp tạo ra tổng điều hòa

Xét đoạn mã giả:

```text
for i = 1 to n:
    for j = i to n step i:
        process(i, j)   // O(1)
```

Vòng ngoài chạy `n` lần. Khi `i` được cố định, vòng trong duyệt các giá trị:

\[
i,\ 2i,\ 3i,\ \ldots,\ \left\lfloor\frac ni\right\rfloor i.
\]

Vì vậy, ở lượt ngoài thứ `i`, số lần lặp của vòng trong là:

\[
N_i=\left\lfloor\frac ni\right\rfloor.
\]

Tổng số lần thực hiện `process` là:

\[
\boxed{S(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.}
\]

Đây là tổng cần phân tích. Không thể lấy số lần lặp của vòng trong ở lượt đầu rồi nhân với `n`, vì số lần lặp giảm khi `i` tăng.

## 2. Từ số lần lặp đến tổng điều hòa

Với mọi số thực `x ≥ 1`, ta có:

\[
\frac{x}{2}\le\lfloor x\rfloor\le x.
\]

Trong tổng đang xét, `n/i ≥ 1` với mọi `1 ≤ i ≤ n`. Do đó:

\[
\frac{n}{2i}
\le\left\lfloor\frac ni\right\rfloor
\le\frac ni.
\]

Cộng theo `i` từ `1` đến `n`:

\[
\frac n2\sum_{i=1}^{n}\frac1i
\le S(n)
\le n\sum_{i=1}^{n}\frac1i.
\]

Đặt:

\[
H_n=\sum_{i=1}^{n}\frac1i,
\]

ta được:

\[
\boxed{\frac n2H_n\le S(n)\le nH_n.}
\]

Vì vậy, `S(n)=Θ(nH_n)`. Ta chỉ còn cần xác định bậc tăng trưởng của tổng điều hòa.

## 3. Chứng minh Hₙ = Θ(log n) bằng tích phân

Hàm `1/x` dương và giảm trên miền `x ≥ 1`. Có thể so sánh tổng với diện tích dưới đường cong `y=1/x`.

Với cận dưới:

\[
\int_1^{n+1}\frac{1}{x}\,dx
\le\sum_{i=1}^{n}\frac1i=H_n.
\]

Suy ra:

\[
\ln(n+1)\le H_n.
\]

Với cận trên:

\[
H_n\le 1+\int_1^n\frac1x\,dx
=1+\ln n.
\]

Kết hợp hai phía:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Do đó:

\[
\boxed{H_n=\Theta(\log n).}
\]

Thay vào cận của `S(n)`:

\[
\boxed{S(n)=\Theta(n\log n).}
\]

Như vậy, đoạn vòng lặp ở mục đầu có thời gian `Θ(n log n)` nếu thao tác `process` tốn `Θ(1)` ở mỗi lần gọi.

## 4. Cận chính xác hơn và vai trò của phần làm tròn

Tổng thực tế có chứa phép lấy phần nguyên:

\[
S(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
\]

Vì `x-1 ≤ floor(x) ≤ x`, ta cũng có:

\[
nH_n-n\le S(n)\le nH_n.
\]

Hai cận này cho thấy sai khác do phép lấy phần nguyên không làm thay đổi bậc `n log n`. Khi cần chứng minh `Θ`, không nhất thiết phải tìm công thức đóng chính xác của tổng.

Với `H_n=ln n+γ+O(1/n)`, trong đó `γ` là hằng số Euler–Mascheroni, có thể viết:

\[
S(n)=n\ln n+O(n).
\]

Ở mức phân tích thuật toán cơ bản, kết luận `Θ(n log n)` thường đã đủ. Phần hạng `O(n)` mô tả độ chính xác cao hơn nhưng không thay đổi bậc tiệm cận.

## 5. Nhìn bằng cách nhóm các lượt lặp

Một cách trực quan khác là chia chỉ số `i` thành các khoảng có kích thước tăng gấp đôi:

\[
[1,1],\ [2,3],\ [4,7],\ [8,15],\ldots
\]

Trong nhóm `2^k ≤ i < 2^{k+1}`, mỗi lượt có không quá `n/2^k` lần lặp, và có tối đa `2^k` giá trị `i`. Vì vậy, tổng số lần lặp của cả nhóm không vượt quá:

\[
2^k\cdot\frac{n}{2^k}=n.
\]

Có `Θ(log n)` nhóm, nên tổng không vượt quá `O(n log n)`.

Để có cận dưới, chỉ xét các nhóm đầy đủ thỏa `2^{k+1} ≤ n/2`. Khi đó mọi chỉ số `i` trong nhóm `2^k ≤ i < 2^{k+1}` đều không vượt `n/2`, và ta có:

\[
\left\lfloor\frac ni\right\rfloor
\ge\frac{n}{2i}
>\frac{n}{2^{k+2}}.
\]

Nhóm có đúng `2^k` chỉ số, nên đóng góp ít nhất một hằng số nhân với `n`. Có `Θ(log n)` nhóm đầy đủ thỏa điều kiện trên, do đó tổng ít nhất `Ω(n log n)`. Hai phía xác nhận `Θ(n log n)`.

Lập luận nhóm theo lũy thừa của hai hữu ích khi số lần lặp có dạng gần `n/i` nhưng biểu thức đếm không tiện viết thành tổng điều hòa trực tiếp.

## 6. Ví dụ: liệt kê các bội số của từng số

Đoạn mã sau đánh dấu mọi bội số của mỗi `i` trong một mảng:

```text
for i = 1 to n:
    j = i
    while j <= n:
        mark(j)
        j = j + i
```

Với mỗi `i`, các vị trí được đánh dấu là `i, 2i, 3i, ...`. Số lần đánh dấu là `floor(n/i)`. Tổng số lần gọi `mark` là:

\[
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(n\log n).
\]

Nếu `mark` là thao tác `O(1)`, tổng thời gian là `Θ(n log n)`. Nếu thao tác đánh dấu có chi phí phụ thuộc dữ liệu, phải nhân số lần xuất hiện với chi phí tương ứng thay vì mặc định hằng số.

Một ứng dụng liên quan là duyệt các cặp số nguyên dương `(i,k)` thỏa `ik ≤ n`. Với mỗi `i`, có `floor(n/i)` lựa chọn cho `k`; vì vậy số cặp chính là `S(n)`. Cách nhìn này giúp hiểu tổng đang đếm số điểm nguyên nằm dưới hyperbol `ik=n`.

## 7. Ví dụ: cập nhật theo khoảng cách i

Giả sử một thuật toán cập nhật các ô cách nhau `i` vị trí trong một mảng:

```text
for i = 1 to n:
    for pos = i; pos <= n; pos = pos + i:
        update(pos)
```

Ở lượt `i`, thuật toán chạm vào mọi bội số của `i` không vượt quá `n`. Tổng số cập nhật vẫn là:

\[
S(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
\]

Nếu mỗi cập nhật có chi phí hằng số, thời gian `Θ(n log n)`. Nếu thao tác cập nhật là cập nhật cây hoặc cấu trúc dữ liệu có chi phí `O(log n)`, cận trên tổng thời gian trở thành:

\[
O(n\log^2 n).
\]

Phải tách hai yếu tố: số lần lặp và chi phí mỗi lần lặp. Tổng điều hòa xác định yếu tố thứ nhất; cấu trúc dữ liệu xác định yếu tố thứ hai.

## 8. Tổng quát hóa: bước nhảy phụ thuộc i^α

Xét mẫu:

```text
for i = 1 to n:
    step = max(1, ceil(i^alpha))
    for j = 1 to n step step:
        process(i, j)   // O(1)
```

Với `α ≥ 0` cố định, số lần lặp bên trong ở lượt `i` có bậc:

\[
N_i=\Theta\left(\frac{n}{i^\alpha}+1\right).
\]

Do đó:

\[
T(n)=\Theta\left(
 n\sum_{i=1}^{n}\frac1{i^\alpha}+n
\right).
\]

Ta xét ba trường hợp:

### Trường hợp 0 < α < 1

Tổng lũy thừa nghịch đảo có bậc:

\[
\sum_{i=1}^{n}\frac1{i^\alpha}
=\Theta(n^{1-\alpha}).
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n^{2-\alpha}).}
\]

### Trường hợp α = 1

Tổng trở thành tổng điều hòa:

\[
\sum_{i=1}^{n}\frac1i=\Theta(\log n).
\]

Vì vậy:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

### Trường hợp α > 1

Chuỗi `Σ 1/i^α` hội tụ và bị chặn bởi một hằng số. Do đó:

\[
\boxed{T(n)=\Theta(n).}
\]

Thành phần `+n` vẫn tồn tại vì vòng ngoài có `n` lượt và mỗi lượt có ít nhất một lần thực hiện vòng trong.

### Trường hợp α = 0

Bước nhảy bằng `1`, nên mỗi lượt ngoài có `n` lần lặp. Tổng thời gian là:

\[
T(n)=\Theta(n^2).
\]

| Bước nhảy | Tổng số lần lặp | Độ phức tạp |
| --- | --- | --- |
| `1` (`α=0`) | `Θ(n²)` | `Θ(n²)` |
| `i^α`, `0<α<1` | `Θ(n^(2-α))` | `Θ(n^(2-α))` |
| `i` (`α=1`) | `Θ(n log n)` | `Θ(n log n)` |
| `i^α`, `α>1` | `Θ(n)` | `Θ(n)` |

Kết quả cho thấy bước nhảy càng tăng nhanh theo `i`, số lần lặp tổng thể càng giảm. Trường hợp `α=1` là điểm chuyển tạo ra tổng điều hòa.

## 9. Phân biệt bước nhảy cộng với bước nhảy nhân

Hai câu lệnh cập nhật chỉ số có thể tạo ra hai loại tổng rất khác nhau.

### Bước nhảy cộng

```text
j = i
while j <= n:
    process(j)
    j = j + i
```

Số lần lặp là `Θ(n/i)`, nên cộng theo `i` tạo tổng điều hòa:

\[
\sum_{i=1}^{n}\Theta(n/i)=\Theta(n\log n).
\]

### Bước nhảy nhân

```text
j = 1
while j <= n:
    process(j)
    j = 2 * j
```

Các giá trị `j` là `1, 2, 4, 8, ...`; số lần lặp là `Θ(log n)`. Đây là một vòng lặp đơn có chi phí logarit, không tạo ra tổng điều hòa theo `i`.

Nếu vòng lặp nhân có cơ số `q>1` cố định, số lần lặp là `Θ(log_q n)=Θ(log n)`. Không nên nhầm `j += i` với `j *= 2`: một bên tạo số lần lặp tỷ lệ nghịch với bước nhảy, bên kia tạo dãy hình học.

## 10. Khi bước nhảy không bắt đầu từ i

Giả sử vòng trong bắt đầu tại `j₀(i)` và tăng mỗi lần `s(i)>0`:

```text
for i = 1 to n:
    for j = j0(i); j <= n; j = j + s(i):
        process(i, j)
```

Nếu `j₀(i) ≤ n`, số lần lặp là:

\[
N_i=\left\lfloor\frac{n-j_0(i)}{s(i)}\right\rfloor+1.
\]

Khi `j₀(i)` bị chặn bởi `O(s(i))` và `s(i)≤n` trong miền đang xét, số lần lặp thường có bậc `Θ(n/s(i))`. Tuy nhiên, nếu điểm bắt đầu tiến sát `n`, hoặc vòng trong chỉ chạy trên một đoạn ngắn, không thể tự động thay bằng `n/s(i)`.

Ví dụ, nếu `j₀(i)=n-i+1` và bước nhảy là `i`, vòng trong có thể chỉ chạy một lần, dù `n/i` lớn. Vì vậy, phải đếm từ cả giá trị bắt đầu, điều kiện dừng và bước cập nhật.

## 11. Khi chi phí mỗi lần lặp không cố định

Tổng điều hòa ở trên giả sử mỗi lần gọi `process` tốn `Θ(1)`. Nếu chi phí tại cặp `(i,j)` là `c(i,j)`, tổng thời gian phải viết:

\[
T(n)=\sum_{i=1}^{n}
\sum_{k=1}^{\lfloor n/i\rfloor}c(i,ki).
\]

Nếu mỗi thao tác có cận trên `O(g(i))`, ta có:

\[
T(n)=O\left(
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor g(i)
\right).
\]

Ví dụ, nếu chi phí mỗi lần ở lượt `i` là `Θ(i)`, thì:

\[
T(n)=\Theta\left(
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor i
\right).
\]

Vì `floor(n/i)·i` có bậc `n` với mỗi `i`, tổng có bậc `Θ(n²)`. Kết quả khác hẳn `Θ(n log n)` của trường hợp chi phí hằng số.

Do đó, không được dừng ở việc đếm vòng lặp nếu phần thân có thao tác phụ thuộc kích thước dữ liệu, gọi hàm đắt, truy cập cấu trúc dữ liệu hoặc xử lý số nguyên lớn.

## 12. Một cách chứng minh khác bằng tổng từng lượt

Khi phân tích vòng lặp lồng nhau, hãy lập bảng số lần lặp theo chỉ số ngoài:

| Chỉ số ngoài `i` | Bước nhảy | Số lần lặp bên trong |
| ---: | ---: | ---: |
| `1` | `1` | `n` |
| `2` | `2` | `floor(n/2)` |
| `3` | `3` | `floor(n/3)` |
| `4` | `4` | `floor(n/4)` |
| `...` | `...` | `...` |
| `n` | `n` | `1` |

Từ bảng, tổng số lần lặp là:

\[
n+\left\lfloor\frac n2\right\rfloor
+\left\lfloor\frac n3\right\rfloor
+\cdots+1.
\]

Ta có thể ước lượng bằng:

\[
n\left(1+\frac12+\cdots+\frac1n\right)
=nH_n.
\]

Phép thay này là cận trên; để kết luận `Θ`, cần thêm cận dưới, chẳng hạn `floor(x) ≥ x/2` với `x≥1`. Đây là thói quen quan trọng khi dùng tổng tiệm cận: luôn kiểm tra cả hai phía.

## 13. Quy trình phân tích vòng lặp có bước nhảy phụ thuộc chỉ số

Khi gặp vòng lặp lồng nhau có bước nhảy phụ thuộc biến ngoài, hãy làm theo các bước:

1. Cố định chỉ số vòng ngoài `i`.
2. Viết dãy giá trị của biến vòng trong: giá trị đầu, bước nhảy và điều kiện dừng.
3. Tính số lần lặp chính xác, thường có dạng `floor((n-start)/step)+1`.
4. Xác định chi phí thân vòng lặp; nếu không hằng số, giữ nó trong tổng.
5. Cộng số lần lặp theo mọi giá trị của `i`.
6. Nhận diện tổng quen thuộc như `H_n`, tổng lũy thừa hoặc tổng hình học.
7. Dùng cận tích phân, so sánh chuỗi hoặc nhóm theo khoảng để xác định bậc.
8. Kiểm tra cận trên và cận dưới trước khi kết luận `Θ`.
9. Tách chi phí khởi tạo, kiểm tra điều kiện và cập nhật nếu chúng không cùng bậc với thân vòng lặp.

```mermaid
flowchart TD
    A[Cố định chỉ số vòng ngoài i] --> B[Viết start, step và điều kiện dừng]
    B --> C[Đếm số lượt bên trong N_i]
    C --> D[Xác định chi phí mỗi lượt]
    D --> E[Cộng theo i: tổng T(n)]
    E --> F{Nhận diện tổng quen thuộc?}
    F -->|Tổng điều hòa| G[Dùng H_n = Theta(log n)]
    F -->|Tổng lũy thừa| H[Dùng cận tổng lũy thừa]
    F -->|Tổng khác| I[So sánh tích phân hoặc nhóm mức]
    G --> J[Kiểm tra cận trên và dưới]
    H --> J
    I --> J
    J --> K[Kết luận độ phức tạp]
```

## 14. Những lỗi thường gặp

- **Nhân `n` với số lượt ở vòng trong đầu tiên:** số lượt giảm theo `i`; cần cộng từng lượt.
- **Bỏ qua bước nhảy:** vòng trong tăng `j` thêm `i` nên số lượt là khoảng `n/i`, không phải `n`.
- **Quên phép lấy phần nguyên:** số lượt chính xác có `floor` hoặc `ceil`; có thể bỏ khi tìm bậc nhưng phải chứng minh sai khác không đổi bậc.
- **Nhầm tổng điều hòa với tổng hình học:** `1+1/2+...+1/n` tăng như `log n`, còn `1+1/2+1/4+...` bị chặn bởi hằng số.
- **Nhầm bước nhảy cộng và nhân:** `j += i` và `j *= 2` tạo số lượt rất khác nhau.
- **Chỉ chứng minh cận trên:** `S(n)≤nH_n` chưa đủ cho `Θ`; cần thêm cận dưới.
- **Bỏ qua điểm bắt đầu:** nếu vòng trong bắt đầu gần `n`, số lượt có thể nhỏ hơn nhiều so với `n/step`.
- **Giả định thân vòng lặp luôn O(1):** thao tác có thể phụ thuộc chỉ số, kích thước chuỗi hoặc cấu trúc dữ liệu.
- **Không tính chi phí cập nhật và kiểm tra:** thường cùng bậc với số lần lặp, nhưng cần nêu giả định khi thân vòng lặp rất nhỏ.

## 15. Danh sách kiểm tra

Trước khi kết luận độ phức tạp của mẫu vòng lặp này, hãy tự hỏi:

- Bước nhảy có phụ thuộc vào chỉ số vòng ngoài không?
- Với một `i` cố định, biến vòng trong nhận những giá trị nào?
- Số lượt chính xác có phải `floor(n/i)` hoặc một biến thể gần tương đương không?
- Chi phí thân vòng lặp là `O(1)` hay phụ thuộc `i`, `j` hoặc kích thước dữ liệu?
- Tổng theo `i` có trở thành `nH_n` hoặc một tổng lũy thừa nghịch đảo không?
- Đã chứng minh `H_n=Θ(log n)` bằng cận trên và dưới chưa?
- Có phân biệt bước nhảy cộng với bước nhảy nhân không?
- Phần làm tròn và điểm bắt đầu có ảnh hưởng đến bậc không?
- Kết luận `Θ` có đủ cả cận trên và cận dưới không?

Một bước nhảy phụ thuộc chỉ số có thể làm số lượt của vòng trong giảm theo tỷ lệ nghịch với chỉ số đó. Khi bước nhảy ở lượt `i` là `i`, số lượt xấp xỉ `n/i`; cộng qua `n` lượt tạo tổng điều hòa `nH_n`, có bậc `Θ(n log n)`. Chìa khóa là đếm từng lượt trước, lập tổng sau, rồi chứng minh bậc tăng trưởng bằng các cận phù hợp.
