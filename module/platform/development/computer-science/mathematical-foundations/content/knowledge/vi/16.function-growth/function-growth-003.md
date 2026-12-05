# So sánh tăng trưởng hằng, logarit, đa thức và hàm mũ

Khi kích thước đầu vào `n` tăng, thời gian chạy hoặc lượng bộ nhớ của một thuật toán thường tăng theo một hàm của `n`. Có thuật toán tăng rất chậm, như `log n`; có thuật toán tăng tuyến tính hoặc đa thức, như `n`, `n²`; cũng có thuật toán tăng theo hàm mũ, như `2ⁿ`. So sánh các kiểu tăng trưởng giúp dự đoán thuật toán nào còn khả thi khi dữ liệu lớn lên.

Trong module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, việc so sánh tăng trưởng kết nối hàm số, giới hạn, bất đẳng thức và lập luận toán học với phân tích tính đúng đắn và hiệu quả thuật toán. Ta cần nhìn vào hành vi khi `n` đủ lớn, đồng thời hiểu rằng hằng số và kích thước đầu vào thực tế vẫn ảnh hưởng đến hiệu năng ở quy mô nhỏ.

## 1. Ý nghĩa của tăng trưởng hàm

Xét hàm `T(n)` biểu diễn số phép toán hoặc lượng tài nguyên cần dùng khi đầu vào có kích thước `n`. Ta quan tâm `T(n)` thay đổi ra sao khi `n` tăng.

Ví dụ:

- `T(n)=7`: chi phí không phụ thuộc vào kích thước đầu vào.
- `T(n)=3 log₂ n + 5`: chi phí tăng chậm khi `n` tăng.
- `T(n)=4n+10`: chi phí tăng tuyến tính.
- `T(n)=2n²+3n+1`: chi phí tăng theo bậc hai.
- `T(n)=3ⁿ`: chi phí tăng theo hàm mũ.

Trong phân tích tiệm cận, ta thường giả sử `n` là số nguyên dương và xét hành vi khi `n→∞`. Các hàm chi phí thường không âm từ một điểm trở đi. Những giá trị ở đầu miền nhỏ có thể cần xử lý riêng, nhưng không quyết định lớp tăng trưởng tiệm cận.

## 2. Ký hiệu O lớn, Ω lớn và Θ

Để so sánh hai hàm `f(n)` và `g(n)`, ta dùng các ký hiệu tiệm cận.

Trong các định nghĩa dưới đây, giả sử `f` và `g` không âm từ một điểm trở đi; có thể chọn `n₀` đủ lớn để các bất đẳng thức được xét trên miền đó.

### O lớn — cận trên tiệm cận

Ta viết:

\[
f(n)=O(g(n))
\]

nếu tồn tại các hằng số `c>0` và `n₀` sao cho:

\[
0\le f(n)\le c\,g(n)
\quad\text{với mọi }n\ge n_0.
\]

Nghĩa là từ một kích thước đủ lớn, `f` không vượt quá một bội hằng số của `g`.

### Ω lớn — cận dưới tiệm cận

Ta viết:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại `c>0`, `n₀` sao cho:

\[
0\le c\,g(n)\le f(n)
\quad\text{với mọi }n\ge n_0.
\]

Nghĩa là `f` không nhỏ hơn một bội hằng số của `g` khi `n` đủ lớn.

### Θ — cùng bậc tăng trưởng

Ta viết:

\[
f(n)=\Theta(g(n))
\]

nếu tồn tại `c₁,c₂>0` và `n₀` sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\quad\text{với mọi }n\ge n_0.
\]

Nghĩa là hai hàm chặn nhau bởi các bội hằng số, nên có cùng bậc tăng trưởng.

Ví dụ:

\[
5n^2+3n+7=\Theta(n^2).
\]

### o nhỏ và ω nhỏ

Hai ký hiệu này mô tả quan hệ tăng trưởng nghiêm ngặt:

\[
f(n)=o(g(n))
\]

nếu `f` tăng chậm hơn `g` theo nghĩa tỷ số tiến về 0; tương tự:

\[
f(n)=\omega(g(n))
\]

nếu `f` tăng nhanh hơn `g` theo nghĩa `f/g` tiến tới vô hạn.

Với các hàm dương từ một điểm trở đi, có thể dùng giới hạn:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\quad\Rightarrow\quad f(n)=o(g(n)),
\]

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c,
\quad 0<c<\infty
\quad\Rightarrow\quad f(n)=\Theta(g(n)),
\]

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=\infty
\quad\Rightarrow\quad f(n)=\omega(g(n)).
\]

Nếu tỷ số không có giới hạn, cần dùng định nghĩa trực tiếp hoặc các cận khác; không thể kết luận chỉ bằng quy tắc giới hạn trên.

## 3. Tăng trưởng hằng — `Θ(1)`

Một hàm có tăng trưởng hằng nếu giá trị của nó bị chặn trên và dưới bởi các hằng số dương khi `n` đủ lớn:

\[
f(n)=\Theta(1).
\]

Ví dụ `f(n)=7`, `f(n)=12+0.01n⁰` đều là `Θ(1)`. Trong thuật toán, một số thao tác thường được xem là hằng số:

- Truy cập phần tử mảng theo chỉ số trong mô hình truy cập ngẫu nhiên.
- So sánh hai số nguyên có độ dài từ cố định trong mô hình chi phí đơn vị.
- Đọc hoặc ghi một biến có kích thước cố định.

Ví dụ:

```java
int first = values[0];
boolean found = first == target;
```

Nếu truy cập mảng và so sánh được xem là thao tác hằng, đoạn mã trên có chi phí `Θ(1)` theo số phần tử của mảng.

**Lưu ý:** chi phí hằng số phụ thuộc mô hình tính toán. Nếu số nguyên có thể dài tùy ý, phép cộng hoặc nhân số lớn không nhất thiết có chi phí hằng số theo số bit của toán hạng.

## 4. Tăng trưởng logarit — `Θ(log n)`

Hàm logarit tăng rất chậm so với các lũy thừa dương của `n`. Với cơ số `b>1`:

\[
\log_b n=\frac{\ln n}{\ln b}.
\]

Đổi cơ số chỉ nhân hàm logarit với một hằng số, vì vậy mọi cơ số cố định lớn hơn 1 đều cho cùng lớp tiệm cận:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

### Ví dụ thuật toán tìm kiếm nhị phân

Tìm kiếm nhị phân trên mảng đã sắp xếp loại bỏ một nửa vùng tìm kiếm sau mỗi lần so sánh. Sau `k` bước, kích thước vùng còn lại không vượt quá xấp xỉ:

\[
\frac{n}{2^k}.
\]

Để vùng còn lại có kích thước không quá 1, cần:

\[
\frac{n}{2^k}\le1
\quad\Longleftrightarrow\quad
k\ge\log_2 n.
\]

Do đó số bước là `Θ(log n)`.

```java
static int binarySearch(int[] a, int target) {
    int low = 0;
    int high = a.length - 1;

    while (low <= high) {
        int mid = low + (high - low) / 2;
        if (a[mid] == target) {
            return mid;
        }
        if (a[mid] < target) {
            low = mid + 1;
        } else {
            high = mid - 1;
        }
    }
    return -1;
}
```

Mỗi vòng lặp giảm khoảng tìm kiếm ít nhất gần một nửa, nên thời gian chạy là `O(log n)`; trong trường hợp cần đi hết các mức tìm kiếm, độ sâu là `Θ(log n)`.

Các ví dụ khác có tăng trưởng logarit gồm tìm một vị trí trong cây tìm kiếm cân bằng và số lần nhân đôi một giá trị để vượt ngưỡng `n`.

## 5. Tăng trưởng đa thức — `Θ(n^d)`

Một hàm đa thức theo `n` có dạng:

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0.
\]

Nếu `a_d>0` và `d` là bậc cao nhất có hệ số khác 0, thì:

\[
\boxed{p(n)=\Theta(n^d).}
\]

Khi `n` lớn, hạng tử bậc cao nhất chi phối tăng trưởng; các hạng tử bậc thấp và hệ số cố định không làm thay đổi lớp Θ.

Ví dụ:

\[
4n^3+2n^2+100n+9=\Theta(n^3).
\]

Một số lớp đa thức thường gặp:

| Hàm | Lớp tăng trưởng | Ví dụ điển hình |
|---|---|---|
| `n` | `Θ(n)` | Duyệt một mảng |
| `n²` | `Θ(n²)` | Xét mọi cặp phần tử |
| `n³` | `Θ(n³)` | Xét mọi bộ ba phần tử |
| `n^d`, `d>0` cố định | `Θ(n^d)` | Vòng lặp lồng nhau có độ sâu cố định |

### Ví dụ hai vòng lặp

```java
for (int i = 0; i < n; i++) {
    for (int j = 0; j < n; j++) {
        process(i, j);
    }
}
```

Thân trong chạy `n` lần cho mỗi `i`, có `n` giá trị `i`, nên tổng số lần chạy là:

\[
T(n)=\sum_{i=1}^{n}n=n^2=\Theta(n^2).
\]

Nếu số vòng lặp lồng nhau là một hằng số `d`, và mỗi vòng chạy tỷ lệ với `n`, số tổ hợp chỉ số thường là `n^d`, tức tăng trưởng đa thức.

## 6. Tăng trưởng hàm mũ — `Θ(a^n)`

Với cơ số cố định `a>1`, hàm mũ có dạng:

\[
f(n)=a^n.
\]

Mỗi khi `n` tăng thêm 1, giá trị được nhân với `a`:

\[
\frac{a^{n+1}}{a^n}=a.
\]

Đây là tốc độ tăng theo tỷ lệ nhân, khác với đa thức có mức tăng tuyệt đối phụ thuộc bậc và `n`.

Ví dụ:

- `2^n`: số chuỗi nhị phân có độ dài `n`.
- `3^n`: số cấu hình gồm `n` vị trí, mỗi vị trí có 3 lựa chọn độc lập.
- `2^n`: số tập con của một tập có `n` phần tử.

### Ví dụ duyệt mọi tập con

```java
// Illustrative only: int masks require a small n (0 <= n < 31).
int subsetCount = 1 << n;
for (int mask = 0; mask < subsetCount; mask++) {
    processSubset(mask);
}
```

Có `2^n` mặt nạ nhị phân, mỗi mặt nạ biểu diễn một tập con. Nếu xử lý mỗi mặt nạ với chi phí hằng, thời gian là `Θ(2^n)`. Nếu mỗi lần cần duyệt `n` bit để dựng tập con, tổng thời gian có thể là `Θ(n·2^n)`.

Đoạn mã dùng `int` chỉ minh họa cho `n` nhỏ; phép dịch bit và biến đếm có giới hạn theo độ rộng kiểu. Với miền lớn hơn, cần một biểu diễn bit phù hợp như `long` (vẫn có giới hạn) hoặc cấu trúc số nguyên lớn, và việc lưu hay liệt kê `2^n` trạng thái vẫn có thể vượt khả năng tài nguyên.

Hàm mũ thường khiến thuật toán chỉ khả thi với đầu vào nhỏ, nhưng tính khả thi cụ thể còn phụ thuộc cơ số, hệ số, chi phí mỗi bước và giới hạn phần cứng.

## 7. Thứ tự tăng trưởng cơ bản

Với các tham số cố định `d>0` và `a>1`, thứ tự tăng trưởng khi `n→∞` là:

\[
\boxed{1\prec\log n\prec n^d\prec a^n.}
\]

Ở đây `d` là số nguyên dương cố định và `a>1` là cơ số cố định.

Ký hiệu `f ≺ g` ở đây có nghĩa `f(n)=o(g(n))`: `f` tăng chậm hơn `g` một cách nghiêm ngặt.

Bảng so sánh:

| Lớp | Ví dụ | Tốc độ tăng tương đối |
|---|---|---|
| Hằng | `1`, `7` | Chậm nhất trong nhóm đang xét |
| Logarit | `log n`, `log² n` | Tăng chậm hơn mọi `n^ε` với `ε>0` cố định |
| Đa thức | `n`, `n²`, `n^d` | Nhanh hơn logarit, chậm hơn hàm mũ cố định |
| Hàm mũ | `2^n`, `a^n` với `a>1` | Nhanh hơn mọi đa thức cố định |

Ví dụ, khi `n` đủ lớn:

\[
\log n < n < n^2 < n^3 < 2^n < 3^n.
\]

Đây là so sánh về xu hướng tiệm cận. Với một số `n` nhỏ, thứ tự giá trị có thể khác do hệ số và hằng số cộng.

## 8. Vì sao logarit tăng chậm hơn mọi đa thức dương?

Với mọi `ε>0` cố định:

\[
\boxed{\log n=o(n^\varepsilon).}
\]

Ta có thể hiểu bằng cách đặt `n` giữa hai lũy thừa của 2. Chọn `k` sao cho:

\[
2^k\le n<2^{k+1}.
\]

Khi đó `log₂ n < k+1`, còn `n^ε ≥ 2^{εk}`. Vì vậy:

\[
0\le\frac{\log_2 n}{n^\varepsilon}
<\frac{k+1}{2^{\varepsilon k}}.
\]

Tử số bên phải tăng tuyến tính theo `k`, trong khi mẫu tăng theo hàm mũ có cơ số `2^ε>1`; tỷ số tiến về 0. Đổi cơ số logarit chỉ tạo một hệ số hằng, nên kết luận đúng với mọi cơ số cố định lớn hơn 1.

Hệ quả: `log n`, `(log n)^c` với `c>0` cố định đều tăng chậm hơn `n^ε` với mọi `ε>0` cố định.

## 9. Vì sao mọi hàm mũ `a^n` thắng đa thức `n^d`?

Với `a>1` và `d>0` cố định:

\[
\boxed{n^d=o(a^n).}
\]

Xét tỷ số:

\[
u_n=\frac{n^d}{a^n}.
\]

Ta có:

\[
\frac{u_{n+1}}{u_n}
=\frac{(n+1)^d/a^{n+1}}{n^d/a^n}
=\frac{(1+1/n)^d}{a}.
\]

Khi `n→∞`, `(1+1/n)^d→1`, nên tỷ số trên tiến tới `1/a<1`. Từ một điểm đủ lớn, mỗi số hạng `u_n` bị nhân với một hệ số nhỏ hơn một hằng số `r<1`; vì thế `u_n→0`.

Do đó, dù đa thức có bậc lớn đến đâu nhưng cố định, một hàm mũ với cơ số lớn hơn 1 vẫn vượt nó khi `n` đủ lớn.

## 10. So sánh các hàm trong cùng một họ

### Hai hàm logarit

Với cơ số `a,b>1`:

\[
\log_a n=\frac{\ln b}{\ln a}\log_b n.
\]

Hai hàm chỉ khác nhau bởi một hệ số dương cố định, nên cùng lớp Θ.

### Hai đa thức

Nếu `0<d₁<d₂` là hai số nguyên dương cố định, thì:

\[
n^{d_1}=o(n^{d_2}).
\]

Ví dụ `n²=o(n³)`. Nếu hai đa thức có cùng bậc và hệ số đầu dương, chúng có cùng lớp Θ.

### Hai hàm mũ

Nếu `a>b>1`, thì:

\[
\frac{b^n}{a^n}=\left(\frac ba\right)^n\to0,
\]

nên:

\[
b^n=o(a^n).
\]

Ví dụ `2^n=o(3^n)`. Chỉ thay đổi cơ số một lượng cố định có thể tạo ra khác biệt tăng trưởng rất lớn.

## 11. Cơ số hàm mũ và các trường hợp biên

Không phải mọi biểu thức `a^n` đều tăng theo hàm mũ:

| Cơ số `a` | Hành vi khi `n` tăng |
|---|---|
| `a>1` | Tăng theo hàm mũ |
| `a=1` | Luôn bằng 1, tăng trưởng hằng |
| `0<a<1` | Giảm về 0 theo hàm mũ |
| `a=0` | Bằng 0 với `n>0` |

Trong phân loại thuật toán, cụm “thời gian hàm mũ” thường ám chỉ `a^n` với cơ số cố định `a>1`. Nếu cơ số phụ thuộc vào `n`, cần phân tích biểu thức cụ thể thay vì áp dụng trực tiếp thứ tự cơ bản.

Ví dụ `n^n` không phải là `a^n` với một cơ số hằng; nó tăng nhanh hơn `a^n` với mọi `a` cố định khi `n` đủ lớn.

## 12. So sánh bằng tỷ số và logarit

Một cách tổng quát để so sánh hai hàm dương là xét tỷ số `f(n)/g(n)`:

- Tỷ số tiến về 0: `f=o(g)`.
- Tỷ số tiến đến một hằng số dương hữu hạn: `f=Θ(g)`.
- Tỷ số tiến tới vô hạn: `g=o(f)`.

Với các biểu thức có lũy thừa hoặc giai thừa, lấy logarit thường làm phép so sánh dễ hơn vì biến phép nhân thành phép cộng:

\[
\ln(a^n)=n\ln a,
\qquad
\ln(n^d)=d\ln n.
\]

So sánh `a^n` với `n^d` tương đương so sánh `n ln a` với `d ln n`. Vì `n` tăng nhanh hơn `ln n`, hàm mũ thắng đa thức.

Ví dụ so sánh `5^n` và `n^{10}`:

\[
\ln\frac{5^n}{n^{10}}
=n\ln5-10\ln n\to\infty.
\]

Do đó `5^n/n^{10}→∞`, tức `n^{10}=o(5^n)`.

## 13. Hằng số và ngưỡng giao nhau trong thực tế

Thứ tự tiệm cận không cho biết hàm nào có giá trị nhỏ hơn tại mọi kích thước đầu vào. Xét:

\[
T_1(n)=1000n,\qquad T_2(n)=n^2.
\]

Hàm thứ nhất là `Θ(n)`, còn hàm thứ hai là `Θ(n²)`. Tuy nhiên, khi `n<1000`, `1000n` lớn hơn `n²`; khi `n>1000`, `n²` lớn hơn `1000n`.

Điều này cho thấy:

- Ký hiệu tiệm cận mô tả xu hướng khi đầu vào đủ lớn.
- Hệ số ẩn và chi phí cố định ảnh hưởng đến ngưỡng mà xu hướng trở nên rõ.
- Với đầu vào nhỏ, thuật toán có bậc tăng trưởng cao hơn vẫn có thể chạy nhanh hơn.
- Để chọn triển khai thực tế, cần kết hợp phân tích tiệm cận với đo đạc, mô hình chi phí và đặc điểm dữ liệu.

Không nên dùng một benchmark nhỏ để kết luận về hành vi khi `n` rất lớn; cũng không nên dùng Big-O một mình để dự đoán thời gian thực thi tuyệt đối.

## 14. Ví dụ tổng hợp: chọn thuật toán theo kích thước đầu vào

Giả sử bốn thuật toán có chi phí lý tưởng tỷ lệ với các hàm:

\[
T_1(n)=\log_2n,\quad
T_2(n)=n,\quad
T_3(n)=n^2,\quad
T_4(n)=2^n.
\]

Giá trị minh họa:

| `n` | `log₂ n` | `n` | `n²` | `2ⁿ` |
|---:|---:|---:|---:|---:|
| 8 | 3 | 8 | 64 | 256 |
| 16 | 4 | 16 | 256 | 65.536 |
| 20 | ≈4.32 | 20 | 400 | 1.048.576 |
| 30 | ≈4.91 | 30 | 900 | 1.073.741.824 |
| 40 | ≈5.32 | 40 | 1.600 | 1.099.511.627.776 |

Các số trong bảng chỉ so sánh giá trị của hàm, chưa tính hệ số, chi phí mỗi phép toán hoặc bộ nhớ phụ. Dù vậy, bảng cho thấy `2^n` tăng rất nhanh: tăng đầu vào thêm 10 làm giá trị hàm mũ nhân với `2^10=1024`, trong khi `n²` chỉ thay đổi theo bình phương kích thước.

## 15. Liên hệ với phân tích vòng lặp và thuật toán

| Cấu trúc hoặc bài toán | Tăng trưởng thường gặp | Lý do |
|---|---|---|
| Truy cập mảng theo chỉ số | `Θ(1)` | Một thao tác truy cập |
| Tìm kiếm nhị phân | `Θ(log n)` | Mỗi bước giảm một nửa miền tìm kiếm |
| Duyệt toàn bộ mảng | `Θ(n)` | Mỗi phần tử được xử lý một lần |
| So sánh mọi cặp | `Θ(n²)` | Có khoảng `n²/2` cặp |
| Thuật toán thử mọi tập con | `Θ(2^n)` hoặc `Θ(n2^n)` | Có `2^n` tập con |

Đây là các mẫu phổ biến, không phải quy tắc tự động áp dụng chỉ dựa vào tên thuật toán. Cần xem chính xác số lần lặp, chi phí trong thân vòng lặp và các giả thiết đầu vào.

## 16. Những lỗi thường gặp

**Cho rằng O lớn luôn là tốc độ tăng trưởng chính xác.** `f=O(g)` chỉ nói `g` là cận trên tiệm cận. Nếu muốn nói cùng bậc, dùng `Θ`; nếu muốn nói tăng chậm hơn nghiêm ngặt, dùng `o`.

**Bỏ qua hệ số và ngưỡng đầu vào.** `n²` cuối cùng vượt `1000n`, nhưng điều đó chỉ xảy ra sau một ngưỡng. Tiệm cận không quyết định mọi trường hợp nhỏ.

**Nhầm logarit cơ số khác nhau thành lớp khác nhau.** Với cơ số cố định lớn hơn 1, mọi logarit chỉ khác nhau bởi hệ số hằng.

**Cho rằng mọi đa thức đều chậm hơn mọi hàm mũ ở mọi `n`.** Kết luận đúng về tiệm cận khi cơ số hàm mũ lớn hơn 1 và bậc đa thức cố định; ở `n` nhỏ, hệ số có thể đảo thứ tự.

**Nhầm `a^n` với `n^a`.** Trong `a^n`, đầu vào nằm ở số mũ nên đây là hàm mũ khi `a>1`; trong `n^a`, đầu vào là cơ số và `a` là số nguyên dương cố định thì đây là đa thức bậc `a`.

**Không nêu cơ số hàm mũ.** `1^n` là hằng, `0<a<1` là hàm giảm; thuật ngữ tăng trưởng hàm mũ thường yêu cầu `a>1`.

**Dùng mô hình chi phí đơn vị cho mọi phép toán.** Với số nguyên lớn hoặc chuỗi dài, chi phí một phép toán có thể phụ thuộc kích thước biểu diễn.

## 17. Quy trình so sánh hai hàm tăng trưởng

Khi cần xác định hàm nào tăng nhanh hơn, hãy làm theo các bước:

1. **Xác định miền và giả thiết:** `n` có tiến tới vô hạn không, hàm có dương từ một điểm trở đi không, cơ số có cố định không?
2. **Rút gọn biểu thức:** bỏ các hạng tử bậc thấp khi xét đa thức; gộp hệ số hằng phù hợp.
3. **Nhận dạng họ hàm:** hằng, logarit, đa thức hay hàm mũ.
4. **So sánh trong cùng họ:** so cơ số logarit, bậc đa thức hoặc cơ số hàm mũ.
5. **So sánh giữa các họ:** dùng thứ tự `1 ≺ log n ≺ n^d ≺ a^n` với `d>0`, `a>1` cố định.
6. **Nếu chưa rõ, xét tỷ số:** tính giới hạn `f(n)/g(n)` hoặc lấy logarit hai vế với hàm dương.
7. **Kết luận đúng ký hiệu:** phân biệt `O`, `Ω`, `Θ`, `o`, `ω`.
8. **Diễn giải thực tế:** nêu rõ kết luận là tiệm cận và có thể có ngưỡng giao nhau do hằng số.

## 18. Tự kiểm tra

1. Sắp xếp theo thứ tự tăng trưởng khi `n→∞`: `n²`, `1`, `2ⁿ`, `log₂n`, `n`.
2. `7n³+4n+9` thuộc lớp Θ nào?
3. Hai hàm `log₂ n` và `log₁₀ n` có cùng lớp Θ không? Vì sao?
4. Với `a>1` và `d>0` cố định, hàm nào tăng nhanh hơn: `n^d` hay `a^n`?
5. Vì sao tìm kiếm nhị phân có số bước `Θ(log n)`?
6. Phân biệt `n^5` và `5^n`.
7. Nếu `f(n)/g(n)→0`, quan hệ tiệm cận nào đúng?
8. Vì sao một thuật toán `Θ(n²)` có thể chạy nhanh hơn thuật toán `Θ(n)` với dữ liệu nhỏ?
9. `0.5^n` có phải hàm tăng trưởng hàm mũ theo nghĩa thường dùng trong phân tích thuật toán không?
10. Hai vòng lặp độc lập cùng chạy từ 1 đến `n` tạo ra bao nhiêu lần thực hiện thân trong?

**Gợi ý trả lời:**

1. `1 ≺ log₂n ≺ n ≺ n² ≺ 2ⁿ`.
2. `Θ(n³)` vì hạng tử bậc cao nhất là `7n³`.
3. Có. `log₂n=(ln n)/(ln 2)` và `log₁₀n=(ln n)/(ln 10)`, nên chúng khác nhau bởi hệ số hằng dương.
4. `a^n` tăng nhanh hơn: `n^d=o(a^n)`.
5. Mỗi bước loại khoảng một nửa vùng tìm kiếm, nên cần khoảng `log₂n` lần để giảm xuống kích thước hằng.
6. `n^5` là đa thức bậc 5; `5^n` là hàm mũ cơ số 5 và cuối cùng tăng nhanh hơn mọi đa thức cố định.
7. `f(n)=o(g(n))`.
8. Hệ số ẩn và chi phí cố định có thể làm thuật toán tuyến tính có hằng số lớn hơn; thứ tự tiệm cận chỉ chi phối khi `n` đủ lớn.
9. Không theo nghĩa “tăng trưởng hàm mũ”; nó giảm về 0. Nó là hàm mũ suy giảm.
10. `n·n=n²` lần.

## Kết luận

Với các tham số cố định phù hợp, thứ tự tăng trưởng cơ bản là `1 ≺ log n ≺ n^d ≺ a^n`, trong đó `d>0` và `a>1`. Hàm hằng không tăng theo kích thước đầu vào; logarit tăng chậm; đa thức được chi phối bởi bậc cao nhất; hàm mũ tăng theo tỷ lệ nhân và cuối cùng vượt mọi đa thức cố định. Các ký hiệu `O`, `Ω`, `Θ`, `o` và `ω` diễn đạt cận và quan hệ tăng trưởng chính xác. Khi áp dụng vào thuật toán, cần kết hợp phân tích tiệm cận với hệ số, ngưỡng đầu vào và mô hình chi phí để đưa ra đánh giá thực tế.
