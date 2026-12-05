# Tổng kép và đổi thứ tự lấy tổng hữu hạn

Trong một vòng lặp lồng nhau, chương trình có thể duyệt nhiều cặp chỉ số `(i,j)` rồi cộng một giá trị tại mỗi cặp. Toán học mô tả phép tính đó bằng **tổng kép**. Khi miền chỉ số là một hình chữ nhật, ta có thể cộng theo từng hàng hoặc theo từng cột. Khi giới hạn của vòng lặp trong phụ thuộc vào vòng lặp ngoài, miền chỉ số thường có dạng tam giác; muốn đổi thứ tự lấy tổng, ta phải mô tả lại đúng miền cặp chỉ số.

Với tổng hữu hạn, đổi thứ tự cộng không làm thay đổi kết quả vì phép cộng có tính giao hoán và kết hợp. Tuy nhiên, các cận của hai tổng lồng nhau có thể thay đổi. Việc đổi thứ tự đúng đòi hỏi giữ nguyên tập các cặp chỉ số được cộng, không bỏ sót và không tính lặp.

Bài học thuộc chương **Dãy và tổng** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi ký hiệu tổng giúp mô hình hóa các phép tính lặp, đếm số thao tác và phân tích thuật toán. Bài học tập trung vào định nghĩa tổng kép hữu hạn, tổng trên miền chữ nhật và miền không chữ nhật, cách đổi thứ tự lấy tổng, cùng ứng dụng trong vòng lặp lồng nhau và đếm cặp.

Sau bài học, bạn có thể:

- Đọc và diễn giải ký hiệu tổng kép `ΣᵢΣⱼ aᵢⱼ`.
- Biểu diễn tổng trên một miền chỉ số hữu hạn bằng tập các cặp `(i,j)`.
- Đổi thứ tự hai tổng trên miền chữ nhật mà giữ nguyên cận.
- Đổi thứ tự tổng trên miền tam giác hoặc miền phụ thuộc bằng cách mô tả lại cận.
- Kiểm tra một phép đổi thứ tự có giữ nguyên tập chỉ số hay không.
- Dùng tổng kép để đếm cặp, tính tổng ma trận và phân tích số lần lặp của thuật toán.

## 1. Tổng kép là gì?

Cho hai tập chỉ số hữu hạn I, J và một giá trị `aᵢⱼ` ứng với mỗi cặp `(i,j)∈I×J`. **Tổng kép** của các giá trị này là:

\[
\boxed{\sum_{i\in I}\sum_{j\in J}a_{ij}.}
\]

Ta hiểu ký hiệu theo thứ tự từ trong ra ngoài:

1. Giữ i cố định, tính tổng theo j: `Σⱼ aᵢⱼ`.
2. Cộng các tổng đó theo mọi i thuộc I.

Vì I và J hữu hạn, mỗi tổng đều có hữu hạn số hạng và toàn bộ phép tính kết thúc.

### Ví dụ nhỏ

Cho `I={1,2}` và `J={1,2,3}`, với `aᵢⱼ=i+j`. Khi đó:

\[
\begin{aligned}
\sum_{i=1}^{2}\sum_{j=1}^{3}(i+j)
&=[(1+1)+(1+2)+(1+3)]\\
&\quad+[(2+1)+(2+2)+(2+3)]\\
&=2+3+4+3+4+5\\
&=21.
\end{aligned}
\]

Có thể nhóm theo i:

\[
\begin{aligned}
&\sum_{j=1}^{3}(1+j)+\sum_{j=1}^{3}(2+j)\\
&=(2+3+4)+(3+4+5)=21.
\end{aligned}
\]

### Bảng giá trị và cách đọc theo hàng

Với `aᵢⱼ=i+j`:

| i \\ j | 1 | 2 | 3 | Tổng hàng |
|---:|---:|---:|---:|---:|
| 1 | 2 | 3 | 4 | 9 |
| 2 | 3 | 4 | 5 | 12 |
| **Tổng cột** | **5** | **7** | **9** | **21** |

Tổng kép bằng tổng tất cả ô trong bảng. Cộng theo hàng cho `9+12=21`; cộng theo cột cho `5+7+9=21`.

## 2. Đổi thứ tự tổng trên miền chữ nhật

Với các cận nguyên cố định m,n,p,q, ta có:

\[
\boxed{
\sum_{i=m}^{n}\sum_{j=p}^{q}a_{ij}
=\sum_{j=p}^{q}\sum_{i=m}^{n}a_{ij}.
}
\]

Vế trái cộng theo j bên trong rồi theo i bên ngoài. Vế phải cộng theo i bên trong rồi theo j bên ngoài. Cả hai vế đều cộng đúng một lần mỗi phần tử `aᵢⱼ` với:

\[
m\le i\le n,\qquad p\le j\le q.
\]

### Vì sao đổi được thứ tự?

Tập chỉ số của cả hai cách viết đều là tích Descartes:

\[
S=\{(i,j)\mid m\le i\le n,\ p\le j\le q\}.
\]

Đổi thứ tự chỉ thay cách nhóm các phần tử của S thành các hàng hoặc cột. Mỗi cặp `(i,j)` vẫn xuất hiện đúng một lần. Vì phép cộng hữu hạn có tính kết hợp và giao hoán, tổng không thay đổi.

### Ví dụ

Tính:

\[
S=\sum_{i=1}^{2}\sum_{j=1}^{3}(2i-j).
\]

Cộng theo j trước:

\[
\begin{aligned}
S&=[(2-1)+(2-2)+(2-3)]\\
 &\quad+[(4-1)+(4-2)+(4-3)]\\
 &=0+3=3.
\end{aligned}
\]

Đổi thứ tự:

\[
S=\sum_{j=1}^{3}\sum_{i=1}^{2}(2i-j).
\]

Tính theo từng cột:

\[
\begin{aligned}
S&=[(2-1)+(4-1)]\\
 &\quad+[(2-2)+(4-2)]\\
 &\quad+[(2-3)+(4-3)]\\
 &=4+2+0=6.
\end{aligned}
\]

Tính theo hàng cũng cho hàng i=1 là `1+0+(−1)=0`, hàng i=2 là `3+2+1=6`, tổng bằng 6. Hai cách đều bằng 6.

## 3. Miền chỉ số phụ thuộc: tổng tam giác

Không phải tổng kép nào cũng có cận trong cố định. Xét:

\[
S=\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}.
\]

Với mỗi i, chỉ số j chạy từ 1 đến i. Tập cặp chỉ số là:

\[
T=\{(i,j)\mid1\le j\le i\le n\}.
\]

Đây là miền tam giác gồm các cặp nằm trên hoặc dưới đường chéo tùy cách đặt trục. Nếu đổi thứ tự, ta phải mô tả cùng tập T theo j trước:

\[
1\le j\le n,\qquad j\le i\le n.
\]

Do đó:

\[
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}
=\sum_{j=1}^{n}\sum_{i=j}^{n}a_{ij}.
}
\]

### Hình dung miền chỉ số

Với n=4, các cặp `(i,j)` được lấy là:

```text
i là hàng, j là cột

          j=1  j=2  j=3  j=4
i=1        x
i=2        x    x
i=3        x    x    x
i=4        x    x    x    x
```

Theo cách lấy tổng ban đầu, ta đi lần lượt từng hàng: hàng i=1 có j=1; hàng i=2 có j=1,2; hàng i=3 có j=1,2,3; hàng i=4 có j=1,2,3,4.

Sau khi đổi thứ tự, ta đi từng cột: cột j=1 có i=1,2,3,4; cột j=2 có i=2,3,4; cột j=3 có i=3,4; cột j=4 có i=4. Mỗi ô vẫn được lấy đúng một lần.

### Ví dụ số

Tính:

\[
S=\sum_{i=1}^{3}\sum_{j=1}^{i}(i+j).
\]

Theo thứ tự ban đầu:

\[
\begin{aligned}
S&=(1+1)+[(2+1)+(2+2)]\\
 &\quad+[(3+1)+(3+2)+(3+3)]\\
 &=2+(3+4)+(4+5+6)\\
 &=2+7+15=24.
\end{aligned}
\]

Đổi thứ tự:

\[
S=\sum_{j=1}^{3}\sum_{i=j}^{3}(i+j).
\]

Khai triển theo cột:

\[
\begin{aligned}
S&=[(1+1)+(2+1)+(3+1)]\\
 &\quad+[(2+2)+(3+2)]\\
 &\quad+[(3+3)]\\
 &=2+3+4+4+5+6\\
 &=24.
\end{aligned}
\]

Hai cách nhóm cùng sáu cặp chỉ số, nên cho cùng kết quả.

## 4. Đổi thứ tự với miền tam giác ngược

Một dạng thường gặp khác là:

\[
S=\sum_{i=1}^{n-1}\sum_{j=1}^{n-i}a_{ij}.
\]

Miền chỉ số là:

\[
S_I=\{(i,j)\mid i\ge1,\ j\ge1,\ i+j\le n\}.
\]

Với j cố định, i chạy từ 1 đến `n−j`, còn j chạy từ 1 đến `n−1`. Vì vậy:

\[
\boxed{
\sum_{i=1}^{n-1}\sum_{j=1}^{n-i}a_{ij}
=\sum_{j=1}^{n-1}\sum_{i=1}^{n-j}a_{ij}.
}
\]

Ví dụ với n=5 và `aᵢⱼ=1`, tổng ban đầu có:

\[
4+3+2+1=10
\]

hạng. Sau khi đổi thứ tự, số hạng theo từng j cũng là:

\[
4+3+2+1=10.
\]

Đây là cách đếm số cặp số nguyên dương `(i,j)` thỏa `i+j≤5`.

## 5. Phương pháp tổng quát để đổi thứ tự

Khi cận của tổng trong phụ thuộc vào biến ngoài, không nên đổi vị trí hai ký hiệu tổng một cách máy móc. Hãy bắt đầu từ miền cặp chỉ số.

Giả sử tổng có dạng:

\[
S=\sum_{i=a}^{b}\sum_{j=L(i)}^{U(i)}a_{ij}.
\]

Tập chỉ số là:

\[
\mathcal I=\{(i,j)\mid a\le i\le b,\ L(i)\le j\le U(i)\}.
\]

Muốn lấy j ở ngoài, ta thực hiện:

1. Xác định giá trị nhỏ nhất và lớn nhất mà j có thể nhận trên toàn miền.
2. Giữ j cố định và tìm tất cả i thỏa các bất đẳng thức ban đầu.
3. Viết cận dưới và cận trên mới của i theo j.
4. Kiểm tra các cặp `(i,j)` được mô tả có đúng bằng tập `𝓘` ban đầu.
5. Viết lại tổng theo thứ tự mới và kiểm tra bằng một ví dụ nhỏ.

### Ví dụ: miền nằm giữa hai đường

Xét:

\[
S=\sum_{i=1}^{4}\sum_{j=i}^{4}a_{ij}.
\]

Miền chỉ số:

\[
\mathcal I=\{(i,j)\mid1\le i\le4,\ i\le j\le4\}.
\]

Giữ j cố định, ta có `1≤j≤4` và `1≤i≤j`. Do đó:

\[
\boxed{
\sum_{i=1}^{4}\sum_{j=i}^{4}a_{ij}
=\sum_{j=1}^{4}\sum_{i=1}^{j}a_{ij}.
}
\]

Với n=4, miền gồm các cặp:

```text
          j=1  j=2  j=3  j=4
i=1        x    x    x    x
i=2             x    x    x
i=3                  x    x
i=4                       x
```

Ở dạng ban đầu, ta đi theo hàng từ đường chéo chính sang bên phải. Ở dạng mới, ta đi theo cột từ hàng 1 đến đường chéo chính. Hai cách duyệt cùng một tập ô.

## 6. Tách tổng kép thành các tổng đơn

Trên miền chữ nhật, nếu số hạng tách thành tích của hàm chỉ phụ thuộc i và hàm chỉ phụ thuộc j:

\[
a_{ij}=u_i v_j,
\]

thì:

\[
\boxed{
\sum_{i=m}^{n}\sum_{j=p}^{q}u_i v_j
=\left(\sum_{i=m}^{n}u_i\right)
\left(\sum_{j=p}^{q}v_j\right).
}
\]

Thật vậy, với i cố định, `uᵢ` không phụ thuộc j nên:

\[
\sum_{j=p}^{q}u_i v_j
=u_i\sum_{j=p}^{q}v_j.
\]

Tiếp tục cộng theo i:

\[
\sum_{i=m}^{n}u_i\left(\sum_{j=p}^{q}v_j\right)
=\left(\sum_{j=p}^{q}v_j\right)\sum_{i=m}^{n}u_i.
\]

### Ví dụ

\[
\sum_{i=1}^{3}\sum_{j=1}^{2}ij
=\left(1+2+3\right)(1+2)=6\cdot3=18.
\]

Tính trực tiếp cũng cho:

\[
(1+2)+(2+4)+(3+6)=3+6+9=18.
\]

Điều kiện miền chữ nhật quan trọng: nếu cận j phụ thuộc i, ta không thể tự động tách thành tích hai tổng độc lập như trên.

## 7. Tổng kép với hằng số và đếm số phần tử

Nếu mỗi cặp chỉ số đóng góp 1, tổng kép đếm số cặp trong miền:

\[
\sum_{(i,j)\in\mathcal I}1=|\mathcal I|.
\]

Với miền chữ nhật có m giá trị i và n giá trị j:

\[
\sum_{i=1}^{m}\sum_{j=1}^{n}1=mn.
\]

Với miền tam giác `1≤j≤i≤n`:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=1+2+\cdots+n
=\frac{n(n+1)}2.
\]

Kết quả này đếm số cặp `(i,j)` thỏa `1≤j≤i≤n`, hay số cặp chỉ số với `j≤i`.

Nếu bỏ đường chéo, tức chỉ lấy `1≤j<i≤n`, số cặp là:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i-1}1
=0+1+\cdots+(n-1)
=\frac{n(n-1)}2.
\]

Đây là số cặp không thứ tự gồm hai chỉ số khác nhau được chọn từ n chỉ số.

## 8. Ứng dụng trong vòng lặp lồng nhau và phân tích thuật toán

Tổng kép mô tả trực tiếp số lần thực hiện thân vòng lặp khi mỗi lượt được xác định bởi một cặp chỉ số.

### Vòng lặp chữ nhật

```text
for i = 1 to m:
    for j = 1 to n:
        process(i, j)
```

Thân vòng lặp chạy đúng:

\[
\sum_{i=1}^{m}\sum_{j=1}^{n}1=mn
\]

lần. Nếu mỗi lần xử lý tốn thời gian hằng số, thời gian chạy là `Θ(mn)`.

### Vòng lặp tam giác

```text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
```

Số lần thực hiện là:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=\frac{n(n+1)}2.
\]

Do đó độ phức tạp là `Θ(n²)`. Việc tổng trong có i lượt thay vì n lượt không làm vòng lặp trở thành tuyến tính; tổng số lượt vẫn tăng bậc hai.

### Đếm số phép so sánh giữa các phần tử

Giả sử thuật toán so sánh mỗi cặp vị trí `i<j` đúng một lần:

```text
for i = 1 to n - 1:
    for j = i + 1 to n:
        compare(A[i], A[j])
```

Số phép so sánh là:

\[
\sum_{i=1}^{n-1}\sum_{j=i+1}^{n}1
=\frac{n(n-1)}2.
\]

Đổi thứ tự:

\[
\sum_{j=2}^{n}\sum_{i=1}^{j-1}1
=\sum_{j=2}^{n}(j-1)
=\frac{n(n-1)}2.
\]

Hai cách đếm mô tả cùng tập cặp `i<j`: một cách cố định i, cách kia cố định j.

### Tổng các phần tử của ma trận

Với ma trận A có m hàng và n cột, tổng tất cả phần tử là:

\[
S=\sum_{i=1}^{m}\sum_{j=1}^{n}A_{ij}.
\]

Ta có thể duyệt theo hàng hoặc theo cột:

```text
sum = 0
for i = 1 to m:
    for j = 1 to n:
        sum = sum + A[i][j]
```

Đổi thứ tự duyệt:

```text
sum = 0
for j = 1 to n:
    for i = 1 to m:
        sum = sum + A[i][j]
```

Hai vòng lặp cộng cùng m·n phần tử nên cho cùng tổng. Trong chương trình thực tế, thứ tự duyệt có thể ảnh hưởng hiệu năng bộ nhớ đệm do cách lưu ma trận theo hàng hoặc cột, dù kết quả toán học không đổi.

## 9. Cẩn thận khi đổi thứ tự với tổng vô hạn

Bài học này xét **tổng hữu hạn**. Với hữu hạn số hạng, phép cộng có tính giao hoán và kết hợp nên đổi thứ tự không gây vấn đề về hội tụ.

Với tổng vô hạn, không thể suy rộng kết luận này một cách tùy tiện. Nếu chuỗi kép không hội tụ tuyệt đối, việc đổi thứ tự có thể làm thay đổi tổng hoặc khiến tổng không còn xác định theo cùng cách. Các định lý về đổi thứ tự tổng vô hạn cần những giả thiết hội tụ riêng.

Ví dụ, định lý Fubini cho chuỗi hoặc tích phân có các điều kiện hội tụ thích hợp; không được dùng quy tắc tổng hữu hạn để đổi thứ tự một tổng vô hạn chưa kiểm tra. Khi bài toán có cận hữu hạn, ta không gặp trở ngại hội tụ này.

## 10. Những lỗi thường gặp

- **Đổi chỗ hai dấu tổng nhưng giữ nguyên cận phụ thuộc:** nếu cận trong phụ thuộc biến ngoài, phải suy ra cận mới từ cùng miền chỉ số.
- **Bỏ sót cặp nằm trên biên:** cần kiểm tra dấu `≤` hay `<` trong bất đẳng thức.
- **Đếm một cặp hai lần:** hãy xác định miền có chứa `(i,j)` và `(j,i)` hay chỉ một trong hai.
- **Nhầm tổng theo hàng với tổng theo cột:** tổng cuối giống nhau, nhưng các tổng trung gian khác nhau.
- **Tách tích thành hai tổng trên miền tam giác:** công thức tách tổng thành tích yêu cầu miền tích chữ nhật và số hạng phân tích được thành `uᵢvⱼ`.
- **Dùng cận không hợp lệ:** khi giải điều kiện để tìm i theo j, phải giữ mọi ràng buộc ban đầu.
- **Nhầm tổng kép với tích hai tổng:** `ΣᵢΣⱼ aᵢⱼ` không nói chung bằng `(Σᵢ aᵢ)(Σⱼ aⱼ)`.
- **Không kiểm tra ví dụ nhỏ:** thay n bằng 2 hoặc 3 và liệt kê các cặp thường giúp phát hiện cận sai.
- **Đổi thứ tự tổng vô hạn mà không xét hội tụ:** quy tắc trong bài chỉ áp dụng trực tiếp cho tổng hữu hạn.
- **Đồng nhất số lần lặp với độ phức tạp mà bỏ chi phí thân vòng lặp:** tổng kép đếm số lượt; nếu mỗi lượt có chi phí không hằng, cần cộng chi phí tương ứng.

## 11. Quy trình đổi thứ tự tổng hữu hạn

Khi gặp một tổng kép cần đổi thứ tự, hãy làm theo các bước:

1. **Viết miền chỉ số:** chuyển các cận thành điều kiện trên cặp `(i,j)`.
2. **Vẽ hoặc liệt kê miền:** với n nhỏ, lập bảng ô hoặc danh sách cặp để nhìn rõ biên.
3. **Chọn biến ngoài mới:** xác định giá trị nhỏ nhất và lớn nhất của biến đó.
4. **Tìm cận biến trong mới:** giữ biến ngoài cố định rồi giải các bất đẳng thức ban đầu.
5. **Viết tổng mới:** đặt đúng cận dưới, cận trên và thứ tự tổng.
6. **Kiểm tra hai miền:** bảo đảm hai cách viết chọn đúng cùng tập cặp, mỗi cặp một lần.
7. **Thử giá trị nhỏ:** khai triển với n=2 hoặc n=3 để phát hiện sai sót.
8. **Tính tổng:** chỉ sau khi xác nhận miền tương đương mới tiến hành rút gọn hoặc tính toán.

| Dạng miền ban đầu | Dạng sau khi đổi thứ tự |
|---|---|
| `m≤i≤n`, `p≤j≤q` | `p≤j≤q`, `m≤i≤n` |
| `1≤j≤i≤n` | `1≤j≤n`, `j≤i≤n` |
| `i≥1`, `j≥1`, `i+j≤n` | `1≤j≤n−1`, `1≤i≤n−j` |
| `1≤i≤n`, `i≤j≤n` | `1≤j≤n`, `1≤i≤j` |

## 12. Bài tập tự kiểm tra

**Bài 1 – Tổng trên hình chữ nhật.** Tính \(\sum_{i=1}^{2}\sum_{j=1}^{3}(i+2j)\) bằng cách cộng theo hàng, sau đó đổi thứ tự và cộng theo cột. Kiểm tra hai kết quả.

**Bài 2 – Miền tam giác.** Viết lại \(\sum_{i=1}^{5}\sum_{j=1}^{i}a_{ij}\) theo thứ tự j ở ngoài, i ở trong. Giải thích cận mới bằng bất đẳng thức trên miền chỉ số.

**Bài 3 – Miền tam giác ngược.** Đổi thứ tự của \(\sum_{i=1}^{5}\sum_{j=1}^{6-i}a_{ij}\). Viết rõ miền cặp chỉ số trước và sau khi đổi.

**Bài 4 – Miền nằm phía trên đường chéo.** Đổi thứ tự của \(\sum_{i=1}^{n}\sum_{j=i}^{n}a_{ij}\). Với n=3, liệt kê tất cả cặp chỉ số để kiểm tra.

**Bài 5 – Đếm cặp.** Dùng tổng kép để đếm số cặp `(i,j)` thỏa `1≤i<j≤n`. Sau đó giải thích vì sao kết quả bằng `n(n−1)/2`.

**Bài 6 – Tách tổng.** Chứng minh trên miền chữ nhật rằng \(\sum_{i=1}^{m}\sum_{j=1}^{n}u_iv_j=(\sum_{i=1}^{m}u_i)(\sum_{j=1}^{n}v_j)\). Nêu vì sao không thể áp dụng trực tiếp công thức này cho miền tam giác phụ thuộc.

**Bài 7 – Phân tích vòng lặp.** Cho vòng lặp ngoài chạy `i=1..n`, vòng trong chạy `j=i..n`. Viết tổng đếm số lượt, đổi thứ tự lấy tổng và xác định độ phức tạp tiệm cận.

**Bài 8 – Tổng ma trận.** Mô tả hai thứ tự duyệt để tính tổng phần tử của ma trận m×n. Chứng minh hai cách có cùng kết quả và cùng số lượt truy cập phần tử.

**Bài tập tổng hợp:** Một thuật toán duyệt mọi cặp chỉ số `(i,j)` với `1≤i≤n` và `i≤j≤n`, sau đó thực hiện một phép kiểm tra có chi phí hằng số. Hãy viết tổng đếm số phép kiểm tra; đổi thứ tự hai tổng; liệt kê miền chỉ số khi n=4; tính số phép kiểm tra dưới dạng công thức đóng; và suy ra cận tiệm cận chặt. Giải thích cách xác nhận rằng phép đổi thứ tự không làm mất hoặc lặp cặp nào.

Tổng kép hữu hạn cộng các giá trị gắn với một miền cặp chỉ số. Trên miền chữ nhật, đổi thứ tự chỉ thay cách nhóm hàng và cột. Trên miền phụ thuộc, phải viết lại miền bằng các bất đẳng thức rồi suy ra cận mới. Hãy giữ nguyên tập cặp chỉ số trước khi tính tổng để bảo đảm phép đổi thứ tự chính xác.
