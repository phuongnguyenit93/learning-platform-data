# Vòng lặp nối tiếp và quy tắc cộng chi phí

Khi một chương trình thực hiện nhiều vòng lặp lần lượt, tổng thời gian chạy được tính bằng cách cộng chi phí của từng đoạn. Nếu một vòng lặp mất `Θ(n)` và vòng lặp tiếp theo cũng mất `Θ(n)`, tổng thời gian vẫn là `Θ(n)`, không phải `Θ(n²)`. Bậc hai chỉ xuất hiện khi công việc tuyến tính được lặp lại tuyến tính số lần, chẳng hạn một vòng lặp nằm bên trong một vòng lặp khác.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta đánh giá thời gian chạy bằng cách đếm số thao tác theo kích thước đầu vào. Bài học này trình bày quy tắc cộng chi phí cho các vòng lặp nối tiếp, cách rút gọn tổng về số hạng chi phối, và cách phân biệt các đoạn lặp thực hiện lần lượt với những vòng lặp lồng nhau hoặc các nhánh điều kiện.

## 1. Vòng lặp nối tiếp là gì?

Hai vòng lặp được gọi là nối tiếp khi vòng thứ nhất kết thúc rồi chương trình mới bắt đầu vòng thứ hai. Ví dụ:

```text
for i = 1 to n:
    process(A[i])

for j = 1 to n:
    process(B[j])
```

Vòng đầu duyệt `n` phần tử của `A`; sau khi vòng này kết thúc, vòng thứ hai duyệt `n` phần tử của `B`. Mỗi vòng có `Θ(n)` lần lặp và chi phí mỗi lần là `Θ(1)`. Tổng số thao tác có dạng:

\[
T(n)=c_1n+c_2n+c_0,
\]

trong đó `c₀`, `c₁`, `c₂` là các hằng số không âm. Vì vậy:

\[
T(n)=\Theta(n).
\]

Hai vòng lặp không nhân số lần lặp với nhau vì vòng thứ hai không được thực hiện lại bên trong mỗi lần lặp của vòng thứ nhất.

## 2. Quy tắc cộng chi phí

Giả sử chương trình thực hiện lần lượt `k` đoạn lệnh có thời gian chạy:

\[
T_1(n),T_2(n),\ldots,T_k(n).
\]

Nếu mọi đoạn đều được thực thi, tổng thời gian là:

\[
T(n)=T_1(n)+T_2(n)+\cdots+T_k(n)+T_{overhead}(n),
\]

trong đó `T_overhead` là chi phí khởi tạo, kiểm tra điều kiện, gọi hàm hoặc kết thúc chương trình nếu cần tính riêng.

Khi các chi phí không âm và `k` là hằng số, tổng thường có cùng bậc với số hạng lớn nhất:

\[
f_1(n)+\cdots+f_k(n)
=\Theta\left(\max_{1\le i\le k}f_i(n)\right),
\]

miễn là các `f_i` là những hàm không âm và biểu thức tổng có các cận tiệm cận tương ứng. Vì thế, khi các đoạn có thời gian `Θ(f(n))`, `Θ(g(n))` và `Θ(h(n))`, ta có thể viết:

\[
T(n)=\Theta(f(n)+g(n)+h(n))
=\Theta(\max\{f(n),g(n),h(n)\}).
\]

Phép rút gọn này không có nghĩa được bỏ qua các đoạn nhỏ trong chương trình. Nó chỉ nói rằng các đoạn nhỏ hơn không quyết định bậc tăng trưởng khi `n` đủ lớn.

### 2.1. Chỉ có cận trên thì kết luận cận trên

Nếu ta chỉ biết:

\[
T_1(n)=O(f(n)),\qquad T_2(n)=O(g(n)),
\]

thì có thể kết luận:

\[
T_1(n)+T_2(n)=O(f(n)+g(n)).
\]

Không thể tự động kết luận `Θ(max(f,g))` nếu chưa có cận dưới phù hợp. Ký hiệu `Θ` yêu cầu cả cận trên lẫn cận dưới.

## 3. Ví dụ: hai vòng lặp tuyến tính nối tiếp

Xét:

```text
sum = 0
for i = 1 to n:
    sum = sum + A[i]

count = 0
for j = 1 to n:
    if B[j] > 0:
        count = count + 1
```

Vòng thứ nhất thực hiện `n` lần cộng. Vòng thứ hai thực hiện `n` lần kiểm tra và có thể tăng `count`. Tổng chi phí có thể mô hình hóa:

\[
T(n)=c_1n+c_2n+c_0=(c_1+c_2)n+c_0.
\]

Vì các hằng số không phụ thuộc `n`:

\[
\boxed{T(n)=\Theta(n)}.
\]

Ngay cả khi có 5, 10 hoặc một số cố định vòng lặp tuyến tính nối tiếp, tổng vẫn là `Θ(n)`. Số vòng lặp cố định chỉ làm thay đổi hệ số hằng.

## 4. Khi các vòng lặp có số lần lặp khác nhau

Không phải mọi vòng lặp nối tiếp đều chạy `n` lần. Giả sử vòng thứ nhất chạy `n` lần, vòng thứ hai chạy `m` lần:

```text
for i = 1 to n:
    update(A[i])

for j = 1 to m:
    update(B[j])
```

Tổng thời gian là:

\[
T(n,m)=\Theta(n)+\Theta(m)
=\Theta(n+m).
\]

Chỉ khi biết quan hệ giữa `n` và `m` mới có thể rút gọn tiếp:

- Nếu `m=Θ(n)`, tổng là `Θ(n)`.
- Nếu `m=Θ(n²)`, tổng là `Θ(n²)`.
- Nếu `m=Θ(log n)`, tổng là `Θ(n)`.
- Nếu chưa biết quan hệ, nên giữ biểu thức `Θ(n+m)`.

Giữ các tham số riêng biệt giúp tránh giả định rằng mọi kích thước đầu vào đều bằng nhau.

### 4.1. Ví dụ với một vòng tuyến tính và một vòng bậc hai

```text
for i = 1 to n:
    inspect(A[i])

for j = 1 to n:
    for k = 1 to n:
        compare(B[j], B[k])
```

Vòng thứ nhất tốn `Θ(n)`. Khối thứ hai có hai vòng lặp lồng nhau, tốn `Θ(n²)`. Hai khối được thực hiện nối tiếp, nên:

\[
T(n)=\Theta(n)+\Theta(n^2)=\Theta(n^2).
\]

Số hạng `n²` chi phối tổng. Ta không cộng số mũ thành `n³`; vòng thứ nhất không nằm trong khối lồng nhau.

## 5. Phân biệt vòng lặp nối tiếp và vòng lặp lồng nhau

Đây là điểm dễ nhầm nhất khi phân tích mã nguồn.

Hai vòng lặp nối tiếp:

```text
for i = 1 to n:
    work()

for j = 1 to n:
    work()
```

Tổng: `n+n=Θ(n)`.

Hai vòng lặp lồng nhau:

```text
for i = 1 to n:
    for j = 1 to n:
        work()
```

Tổng: `n×n=Θ(n²)`.

Ở trường hợp nối tiếp, chương trình thực hiện vòng thứ hai một lần sau khi vòng thứ nhất kết thúc. Ở trường hợp lồng nhau, mỗi lần lặp của vòng ngoài lại khởi động toàn bộ vòng trong.

### 5.1. Cây thực thi giúp nhìn ra phép cộng hay phép nhân

Với các khối nối tiếp, đường thực thi đi qua từng khối một lần:

```text
Start
  |
  v
Loop A: n iterations
  |
  v
Loop B: n iterations
  |
  v
End
```

Tổng công việc là `n+n`.

Với vòng lặp lồng nhau, khối trong được gọi lại ở mỗi lần lặp của khối ngoài:

```text
Outer loop: n iterations
  |
  +--> Inner loop: n iterations per outer iteration
```

Tổng công việc là `n` lần nhân với `n`, tức `n²`.

## 6. Cộng chi phí của các vòng lặp có thân không hằng

Quy tắc cộng vẫn áp dụng khi thân vòng lặp không có chi phí `Θ(1)`. Ta phải tính tổng chi phí của từng lần lặp trước, rồi cộng các khối nối tiếp.

Ví dụ:

```text
for i = 1 to n:
    search_in_list(A, i)   // O(i)

for j = 1 to n:
    print(B[j])            // O(1)
```

Vòng đầu có tổng chi phí:

\[
\sum_{i=1}^{n}O(i)=O(n^2).
\]

Vòng sau có tổng chi phí `Θ(n)`. Hai vòng nối tiếp nên tổng là:

\[
T(n)=O(n^2)+O(n)=O(n^2).
\]

Nếu thao tác tìm kiếm ở vòng đầu có cận dưới tuyến tính cho mọi `i`, ta có thể nâng kết luận tương ứng thành `Θ(n²)`.

Một ví dụ khác là hai đoạn có chi phí:

\[
T_1(n)=\Theta(n\log n),\qquad
T_2(n)=\Theta(n).
\]

Tổng:

\[
T(n)=\Theta(n\log n+n)=\Theta(n\log n).
\]

## 7. Vòng lặp nối tiếp có giới hạn phụ thuộc biến trước

Khi vòng lặp thứ hai dùng một giá trị được tính ở vòng thứ nhất, cần xác định giá trị đó tại thời điểm vòng thứ hai bắt đầu. Không được tự động nhân hai số lần lặp chỉ vì hai vòng có dùng cùng biến hoặc cùng dữ liệu.

Ví dụ:

```text
limit = 0
for i = 1 to n:
    limit = i

for j = 1 to limit:
    process(j)
```

Sau vòng đầu, `limit=n`. Vòng thứ hai chạy `n` lần. Tổng số lần lặp là:

\[
n+n=2n=\Theta(n).
\]

Hai vòng vẫn nối tiếp. Việc `limit` được gán trong vòng đầu không khiến vòng hai chạy lại cho từng giá trị `i`.

Ngược lại, nếu vòng thứ hai được đặt bên trong vòng thứ nhất:

```text
for i = 1 to n:
    limit = i
    for j = 1 to limit:
        process(j)
```

thì số lần thực hiện thân trong là:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2=\Theta(n^2).
\]

Vị trí của vòng lặp trong cấu trúc điều khiển, chứ không chỉ tên biến hoặc biểu thức giới hạn, quyết định việc chi phí được cộng hay lặp lại.

## 8. Vòng lặp nối tiếp với điều kiện dừng khác nhau

Một vòng lặp có thể tăng tuyến tính, vòng khác giảm theo cấp số nhân:

```text
for i = 1 to n:
    work()

x = n
while x > 1:
    work()
    x = floor(x / 2)
```

Vòng đầu có `Θ(n)` lần lặp. Vòng sau có `Θ(log n)` lần vì mỗi bước giảm `x` còn một nửa. Tổng thời gian:

\[
T(n)=\Theta(n)+\Theta(\log n)=\Theta(n).
\]

Một đoạn logarit nối tiếp với đoạn tuyến tính không làm tổng vượt quá bậc tuyến tính.

Nếu cả hai đoạn đều giảm một nửa, tổng là `Θ(log n)+Θ(log n)=Θ(log n)`. Nếu một đoạn chạy `n` lần và một đoạn chạy `n log n` lần, tổng là `Θ(n log n)`.

## 9. Cộng chi phí cho nhiều khối lệnh

Một hàm có thể gồm khởi tạo, nhiều vòng lặp, một lần sắp xếp và bước xuất kết quả:

```text
initialize(n)          // Θ(n)

for i = 1 to n:
    scan(A[i])         // Θ(1) mỗi lần, Θ(n) cho cả vòng

sort(B)                // Θ(n log n)

for j = 1 to n:
    output(B[j])       // Θ(1) mỗi lần, Θ(n) cho cả vòng
```

Tổng:

\[
\begin{aligned}
T(n)&=\Theta(n)+\Theta(n)+\Theta(n\log n)+\Theta(n)\\
&=\Theta(n\log n).
\end{aligned}
\]

Các khối tuyến tính vẫn cần thực hiện, nhưng bước sắp xếp quyết định bậc tăng trưởng khi `n` đủ lớn.

Có thể biểu diễn tổng quát:

\[
T(n)=\sum_{i=1}^{k}T_i(n),
\]

với `k` là số khối cố định, không phụ thuộc vào `n`. Nếu `T_i(n)=Θ(n^{d_i})` và các chi phí không âm, số mũ lớn nhất `d_max` quyết định bậc của tổng:

\[
T(n)=\Theta(n^{d_{max}}).
\]

Nếu số khối nối tiếp cũng tăng theo `n`, không thể coi `k` là hằng số. Ví dụ, nếu có `n` lượt xử lý, mỗi lượt quét `n` phần tử, tổng chi phí là `Θ(n·n)=Θ(n²)`. Trong mã nguồn thông thường, cấu trúc này thường được viết thành vòng lặp ngoài bao quanh công việc tuyến tính; điều quan trọng là đếm cả số khối thực sự được thực thi.

## 10. Vòng lặp có điều kiện và nhánh rẽ

Không phải mọi đoạn mã đều được thực hiện trong một lần chạy. Với cấu trúc điều kiện:

```text
if condition:
    block_A
else:
    block_B
```

hai khối là hai đường thực thi loại trừ nhau. Thời gian của một lần chạy là chi phí kiểm tra điều kiện cộng với chi phí của nhánh được chọn. Trong phân tích worst-case:

\[
T_{worst}(n)=T_{condition}(n)+\max\{T_A(n),T_B(n)\}.
\]

Không cộng `T_A` và `T_B` như thể cả hai đều chạy. Nếu hai khối được thực hiện nối tiếp sau một điều kiện, thì mới cộng chi phí của cả hai.

Với vòng lặp có `break`, số lần lặp thực tế phụ thuộc vị trí điều kiện dừng. Nếu phân tích worst-case, dùng số lần lặp lớn nhất có thể; nếu phân tích average-case, cần mô hình xác suất của vị trí dừng.

## 11. Cách lập biểu thức tổng trước khi rút gọn

Một thói quen hữu ích là viết tổng chi phí rõ ràng trước khi chọn số hạng chi phối. Ví dụ:

| Các đoạn nối tiếp | Tổng chi phí | Kết quả |
|---|---|---|
| `Θ(n)` và `Θ(n)` | `Θ(n+n)` | `Θ(n)` |
| `Θ(n)` và `Θ(n²)` | `Θ(n+n²)` | `Θ(n²)` |
| `Θ(log n)` và `Θ(n)` | `Θ(log n+n)` | `Θ(n)` |
| `Θ(n log n)` và `Θ(n)` | `Θ(n log n+n)` | `Θ(n log n)` |
| `Θ(n)` và `Θ(m)` | `Θ(n+m)` | Giữ `Θ(n+m)` nếu chưa biết quan hệ |
| `Θ(n²)` và `Θ(m log m)` | `Θ(n²+m log m)` | Rút gọn khi biết quan hệ `m` với `n` |

Đối với các hàm không âm, có thể dùng quy tắc:

\[
f(n)+g(n)=\Theta(\max\{f(n),g(n)\})
\]

khi cả hai hàm được xét theo các cận tiệm cận phù hợp. Nếu hai tham số độc lập, biểu thức `n+m` hoặc `n²+m log m` có thể là câu trả lời đầy đủ nhất.

## 12. Quy trình phân tích vòng lặp nối tiếp

Khi đọc một đoạn chương trình, hãy làm theo các bước:

1. Chia chương trình thành các khối thực thi theo thứ tự: khởi tạo, vòng lặp, lời gọi hàm, xuất kết quả.
2. Xác định số lần lặp của từng vòng dựa trên điều kiện và biến điều khiển.
3. Tính chi phí thân vòng lặp; nếu chi phí mỗi lần khác nhau, viết tổng theo chỉ số.
4. Xác định các khối có thực sự chạy nối tiếp trong cùng đường thực thi hay nằm trong nhánh loại trừ nhau.
5. Cộng chi phí của các khối được thực thi lần lượt.
6. Giữ các tham số độc lập nếu chưa có quan hệ giữa chúng.
7. Rút gọn tổng bằng số hạng chi phối khi các chi phí không âm và số khối là hằng số.
8. Ghi rõ đang phân tích worst-case, best-case hay average-case nếu số lần lặp phụ thuộc dữ liệu.

Ví dụ bảng kiểm kê:

| Khối | Số lần thực hiện | Chi phí mỗi lần | Tổng chi phí |
|---|---:|---:|---:|
| Khởi tạo mảng | `n` | `Θ(1)` | `Θ(n)` |
| Duyệt mảng | `n` | `Θ(1)` | `Θ(n)` |
| Sắp xếp | — | — | `Θ(n log n)` |
| Xuất kết quả | `n` | `Θ(1)` | `Θ(n)` |
| **Toàn chương trình** | | | **`Θ(n log n)`** |

## 13. Những lỗi thường gặp

- **Nhân số lần lặp của các vòng nối tiếp:** Hai vòng chạy `n` lần lần lượt có tổng `2n`, không phải `n²`.
- **Cộng số mũ thay vì cộng hàm:** `n+n²` là `Θ(n²)`, không phải `Θ(n³)`.
- **Bỏ qua vòng lặp có thân tốn nhiều thời gian:** Cần tính tổng chi phí thân, không chỉ đếm số vòng.
- **Mặc định mọi tham số bằng nhau:** Với hai kích thước độc lập, giữ `Θ(n+m)` nếu chưa có quan hệ.
- **Coi hai nhánh `if/else` là chạy nối tiếp:** Trong một lần chạy, chỉ một nhánh được chọn.
- **Nhầm biến được cập nhật ở vòng đầu với vòng lặp lồng nhau:** Vòng sau chỉ chạy sau khi vòng trước kết thúc.
- **Không phân biệt worst-case và average-case của `break`:** Số lần lặp phụ thuộc dữ liệu cần được mô hình hóa.
- **Bỏ chi phí khởi tạo và kết thúc:** Chúng thường không chi phối nhưng vẫn thuộc tổng thời gian.
- **Rút gọn thành `Θ` khi chỉ có cận trên:** Muốn kết luận `Θ`, cần chứng minh cả cận dưới.
- **Cho rằng mọi tổng đều rút gọn được thành một hàm theo `n`:** Nếu còn tham số độc lập, giữ chúng trong biểu thức.

## 14. Kết luận

Các vòng lặp nối tiếp được phân tích bằng quy tắc cộng: tính thời gian của từng đoạn rồi cộng lại. Với một số cố định vòng lặp tuyến tính chạy lần lượt, tổng vẫn là `Θ(n)`. Khi các đoạn có bậc khác nhau, số hạng tăng nhanh nhất thường quyết định bậc tiệm cận, chẳng hạn `Θ(n)+Θ(n²)=Θ(n²)`. Nếu kích thước đầu vào độc lập, cần giữ biểu thức như `Θ(n+m)` cho đến khi có thêm quan hệ giữa các tham số.

Vòng lặp lồng nhau khác ở chỗ chi phí của vòng trong được lặp lại cho mỗi lần chạy của vòng ngoài. Nhánh điều kiện cũng cần phân tích theo đường thực thi được chọn. Vì vậy, hãy đọc cấu trúc điều khiển trước, lập chi phí từng khối, cộng đúng những đoạn thực sự chạy nối tiếp, rồi mới rút gọn theo số hạng chi phối.
