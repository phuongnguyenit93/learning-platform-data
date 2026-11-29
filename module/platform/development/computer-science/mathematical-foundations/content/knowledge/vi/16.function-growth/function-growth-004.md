# Cận trên tiệm cận với ký hiệu O

Khi một thuật toán xử lý dữ liệu ngày càng lớn, ta thường quan tâm số phép toán tăng nhanh đến mức nào. Hai chương trình có thể khác nhau về tốc độ máy, ngôn ngữ hoặc chi phí của từng phép toán, nhưng vẫn có cùng dạng tăng trưởng theo kích thước đầu vào.

Ký hiệu \(O\), thường đọc là “Big O”, diễn tả một **cận trên tiệm cận**: từ một ngưỡng đủ lớn trở đi, một hàm không vượt quá một bội số cố định của hàm khác. Hiểu đúng định nghĩa này giúp ta phân tích thuật toán, lựa chọn mức tăng trưởng phù hợp và tránh biến một cận trên thành kết luận mạnh hơn những gì đã được chứng minh.

## 1. Từ số phép toán đến hàm tăng trưởng

Giả sử một thủ tục có số phép toán:

\[
T(n)=3n^2+5n+2,
\]

trong đó \(n\) là số phần tử đầu vào.

Khi `n` lớn, thành phần \(n^2\) tăng nhanh hơn thành phần \(n\) và hằng số. Ta muốn diễn đạt điều đó bằng một khẳng định kiểm chứng được, thay vì chỉ nói “số hạng bậc hai chiếm ưu thế”.

Với mọi \(n\ge1\):

\[
5n\le5n^2,\qquad 2\le2n^2.
\]

Do đó:

\[
T(n)=3n^2+5n+2\le10n^2.
\]

Bất đẳng thức này cho thấy \(n^2\), sau khi nhân với hằng số `10`, là một cận trên của \(T(n)\) trên toàn bộ miền \(n\ge1\). Ta viết:

\[
T(n)=O(n^2).
\]

Hằng số `10` không cần tối ưu. Nhiệm vụ ở đây là chứng minh tồn tại một hằng số phù hợp, độc lập với `n`.

## 2. Định nghĩa chính xác

Trong bài học này, xét các hàm chi phí không âm trên các số nguyên đủ lớn. Ta viết:

\[
f(n)=O(g(n))\quad\text{khi }n\to\infty
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\qquad\text{với mọi số nguyên }n\ge n_0.
\]

Hàm \(g\) cũng được giả sử không âm từ một ngưỡng đủ lớn. Trong các ví dụ thông thường, \(g(n)\) dương khi `n` đủ lớn.

Ba thành phần cần nhớ:

| Thành phần | Vai trò |
|---|---|
| \(c\) | Hệ số nhân cố định giúp tạo cận trên |
| \(n_0\) | Ngưỡng bắt đầu bảo đảm bất đẳng thức |
| “Với mọi \(n\ge n_0\)” | Bất đẳng thức phải đúng trên toàn bộ phần đuôi của miền |

Nếu xét hàm có thể nhận giá trị âm, một định nghĩa phổ biến dùng \(|f(n)|\le c|g(n)|\). Với số phép toán hoặc dung lượng bộ nhớ, cách viết không âm ở trên thường trực tiếp hơn.

### Thứ tự lượng từ rất quan trọng

Định nghĩa có dạng:

\[
\exists c>0\;\exists n_0\;\forall n\ge n_0:
\quad f(n)\le c\,g(n).
\]

Ta phải chọn **một** `c` dùng được cho mọi `n` đủ lớn. Không được chọn lại `c` theo từng giá trị `n`.

Ví dụ, muốn chứng minh \(n^2=O(n)\), nếu đặt \(c=n\) thì có \(n^2\le cn\), nhưng đây không phải chứng minh hợp lệ: `c` đang phụ thuộc vào biến tiến tới vô hạn.

### Ngưỡng không cần là chỉ số nhỏ nhất

Để chứng minh:

\[
3n^2+5n+2=O(n^2),
\]

ta có thể dùng \(c=10,n_0=1\). Cũng có thể dùng \(c=4,n_0=6\), vì với \(n\ge6\):

\[
5n+2\le n^2.
\]

Cả hai cặp hằng số đều hợp lệ. Thông thường nên chọn cặp làm cho chứng minh rõ ràng, dễ kiểm tra.

## 3. Big O bỏ qua những gì?

### Bỏ qua một số hữu hạn trường hợp đầu

Xét hàm:

\[
f(n)=
\begin{cases}
10^{100},&n=1,\\
n,&n\ge2.
\end{cases}
\]

Ta vẫn có \(f(n)=O(n)\), vì với \(c=1,n_0=2\), bất đẳng thức đúng cho mọi \(n\ge2\).

Giá trị rất lớn ở `n = 1` có thể quan trọng trong thực tế, nhưng không làm thay đổi cận khi `n` tiến tới vô hạn.

### Bỏ qua hệ số nhân cố định

Các hàm \(n\), \(5n\), \(1000n\) đều thuộc \(O(n)\). Tuy nhiên, điều đó không nói rằng ba chương trình tương ứng chạy nhanh như nhau trên một đầu vào cụ thể.

### Không bỏ qua mọi thứ trông giống hằng số

Hệ số `c` phải độc lập với biến đang xét. Ví dụ:

\[
n\log_2 n
\]

không thể rút thành \(O(n)\) bằng cách coi \(\log_2 n\) là “một hệ số”, vì nó tăng theo `n`.

Nếu số vòng lặp là một tham số `k` cũng thay đổi cùng đầu vào, chi phí \(kn\) không tự động trở thành \(O(n)\). Cần biết `k` cố định hay là một phần của kích thước đầu vào.

## 4. Big O là cận trên, không tự động là cận chặt

Với \(n\ge1\):

\[
n\le n^2\le n^3.
\]

Do đó cả ba khẳng định sau đều đúng:

\[
n=O(n),\qquad n=O(n^2),\qquad n=O(n^3).
\]

Một cận trên có thể rộng hơn mức cần thiết. Nếu thuật toán thực hiện đúng `n` phép toán chính, nói nó có chi phí \(O(n^2)\) là đúng về toán học nhưng cung cấp ít thông tin hơn \(O(n)\).

Khi cần khẳng định cùng bậc tăng trưởng, ta thường dùng \(\Theta\). Chẳng hạn:

\[
3n^2+5n+2=\Theta(n^2)
\]

có nghĩa hàm vừa có cận trên vừa có cận dưới bằng các bội dương của \(n^2\), từ một ngưỡng đủ lớn. Chỉ chứng minh Big O thì mới hoàn thành phần cận trên.

| Phát biểu | Điều được bảo đảm |
|---|---|
| \(f(n)=O(g(n))\) | \(f\) bị chặn trên bởi một bội cố định của \(g\) khi `n` đủ lớn |
| \(f(n)=\Omega(g(n))\) | \(f\) bị chặn dưới bởi một bội dương của \(g\) khi `n` đủ lớn |
| \(f(n)=\Theta(g(n))\) | Cả hai loại cận cùng đúng |

Không được đọc \(O(n^2)\) thành “luôn thực hiện đúng \(n^2\) phép toán” hoặc “chắc chắn tăng đúng theo bình phương”.

## 5. Hiểu ký hiệu O như một tập hàm

Về bản chất, \(O(g(n))\) là tập các hàm được \(g\) chặn trên theo nghĩa tiệm cận. Ký hiệu thường gặp:

\[
f(n)=O(g(n))
\]

là quy ước viết ngắn cho:

\[
f\in O(g).
\]

Vì vậy, dấu `=` ở đây không có mọi tính chất của đẳng thức thông thường.

Từ:

\[
n=O(n^2)
\]

không thể “đổi hai vế” để kết luận \(n^2=O(n)\). Hai khẳng định diễn tả hai quan hệ cận khác nhau.

Ta có thể viết:

\[
O(n)\subseteq O(n^2),
\]

vì mọi hàm bị chặn trên bởi một bội của `n` cũng bị chặn trên bởi một bội của \(n^2\) khi \(n\ge1\).

## 6. Cách chứng minh một cận trên

Một quy trình trực tiếp gồm bốn bước:

1. Xác định miền và hàm cần chặn.
2. Chọn một ngưỡng đơn giản, chẳng hạn \(n\ge1\) hoặc \(n\ge2\).
3. Biến đổi để có \(f(n)\le c\,g(n)\), với `c` cố định.
4. Nêu rõ `c` và \(n_0\) rồi kết luận.

### Ví dụ 1: hàm tuyến tính

Chứng minh \(7n+12=O(n)\).

Với \(n\ge1\), có \(12\le12n\). Suy ra:

\[
7n+12\le19n.
\]

Chọn \(c=19,n_0=1\).

### Ví dụ 2: đa thức

Chứng minh:

\[
4n^3+9n^2+6=O(n^3).
\]

Với \(n\ge1\), ta có \(n^2\le n^3\), \(1\le n^3\). Vì thế:

\[
4n^3+9n^2+6\le(4+9+6)n^3=19n^3.
\]

Chọn \(c=19,n_0=1\).

Với đa thức hệ số không âm, cách chặn mỗi số hạng bằng một bội của lũy thừa cao nhất thường đủ để chứng minh cận trên.

### Ví dụ 3: hằng số

Hàm \(f(n)=42\) thuộc \(O(1)\), vì:

\[
42\le42\cdot1
\]

với mọi `n`. \(O(1)\) nói rằng có một cận trên cố định theo kích thước đầu vào; nó không có nghĩa chỉ thực hiện đúng một phép toán.

### Ví dụ 4: logarit và đổi cơ số

Với hai cơ số cố định \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Mẫu số là một hằng số dương. Vì vậy:

\[
\log_a n=O(\log_b n).
\]

Khi chỉ quan tâm bậc tăng trưởng, thường viết \(O(\log n)\) mà không nêu cơ số. Điều này dựa trên điều kiện cơ số là hằng số lớn hơn `1`.

### Ví dụ 5: n log n cũng có một cận trên bậc hai

Với số nguyên \(n\ge2\), ta có \(\log_2 n\le n\). Do đó:

\[
n\log_2 n\le n^2,
\]

nên:

\[
n\log_2 n=O(n^2).
\]

Cận này hợp lệ nhưng rộng hơn việc giữ nguyên dạng \(O(n\log n)\).

## 7. Cách bác bỏ một khẳng định Big O

Muốn chứng minh \(f(n)\ne O(g(n))\), cần bác bỏ khả năng tồn tại bất kỳ cặp hằng số \(c,n_0\) phù hợp nào.

Với các hàm không âm đang xét, điều cần thể hiện là:

\[
\forall c>0\;\forall n_0\;\exists n\ge n_0:
\quad f(n)>c\,g(n).
\]

### Ví dụ: bình phương không có cận trên tuyến tính

Giả sử \(n^2=O(n)\). Khi đó tồn tại \(c>0,n_0\) sao cho:

\[
n^2\le cn\qquad\text{với mọi }n\ge n_0.
\]

Với \(n\ge1\), chia hai vế cho `n` được:

\[
n\le c.
\]

Nhưng ta luôn chọn được một số nguyên \(n>\max(n_0,c,1)\). Điều này mâu thuẫn với \(n\le c\).

Vậy:

\[
n^2\ne O(n).
\]

### Ví dụ: n log n không có cận trên tuyến tính

Nếu \(n\log_2 n\le cn\) với mọi `n` đủ lớn, thì:

\[
\log_2 n\le c.
\]

Chọn một số nguyên \(n>2^c\) và lớn hơn ngưỡng yêu cầu sẽ làm bất đẳng thức sai. Do đó:

\[
n\log_2 n\ne O(n).
\]

### Dùng tỉ số để định hướng chứng minh

Khi \(g(n)>0\) từ một ngưỡng đủ lớn, có thể xét:

\[
\frac{f(n)}{g(n)}.
\]

- Nếu tỉ số bị chặn trên trên toàn bộ phần đuôi của miền, ta có \(f=O(g)\).
- Nếu tỉ số tiến tới \(+\infty\), ta không có \(f=O(g)\).
- Nếu tỉ số tiến tới một hằng số hữu hạn, không âm, thì \(f=O(g)\).

Không bắt buộc tỉ số phải có giới hạn. Chẳng hạn, một hàm luân phiên giữa `n` và `2n` vẫn thuộc \(O(n)\), dù tỉ số với `n` luân phiên giữa `1` và `2`.

## 8. Những quy tắc thường dùng

Các quy tắc dưới đây áp dụng cho các hàm không âm từ một ngưỡng đủ lớn.

### Nhân hằng số

Nếu \(f=O(g)\) và \(a>0\) là hằng số, thì:

\[
af=O(g).
\]

Từ \(f(n)\le c g(n)\), ta có \(af(n)\le ac g(n)\).

### Cộng hai chi phí

Nếu \(f_1=O(g_1)\) và \(f_2=O(g_2)\), thì:

\[
f_1+f_2=O(g_1+g_2).
\]

Thật vậy, nếu \(f_1\le c_1g_1\), \(f_2\le c_2g_2\), thì sau ngưỡng lớn hơn trong hai ngưỡng:

\[
f_1+f_2
\le c_1g_1+c_2g_2
\le\max(c_1,c_2)(g_1+g_2).
\]

Vì:

\[
\max(g_1,g_2)\le g_1+g_2\le2\max(g_1,g_2),
\]

ta cũng có thể dùng cận \(O(\max(g_1,g_2))\).

Ví dụ, hai giai đoạn lần lượt có chi phí \(O(n)\) và \(O(n^2)\) thì tổng chi phí thuộc \(O(n^2)\).

### Nhân hai cận

Nếu \(f_1=O(g_1)\) và \(f_2=O(g_2)\), thì:

\[
f_1f_2=O(g_1g_2).
\]

Chỉ cần nhân hai bất đẳng thức cận trên sau một ngưỡng chung. Quy tắc này hữu ích cho một vòng lặp có `n` lượt, mỗi lượt gọi một thao tác có chi phí \(O(\log n)\): nếu cận cho mỗi lượt áp dụng đồng đều, tổng chi phí là \(O(n\log n)\).

### Tính bắc cầu

Nếu \(f=O(g)\) và \(g=O(h)\), thì \(f=O(h)\).

Từ \(f\le c_1g\) và \(g\le c_2h\), suy ra:

\[
f\le c_1c_2h
\]

sau ngưỡng chung.

### Không trừ cận như trừ đẳng thức

Từ \(f=O(n^2)\) và \(g=O(n^2)\), không thể kết luận \(f-g=O(1)\). Các số hạng bậc hai có thể triệt tiêu hoặc không; Big O không cho biết hệ số cụ thể.

Ví dụ, \(f(n)=2n^2\), \(g(n)=n^2\) đều thuộc \(O(n^2)\), nhưng hiệu bằng \(n^2\), không thuộc \(O(1)\).

## 9. Áp dụng vào vòng lặp

Trước khi dùng Big O, cần xác định mô hình chi phí: một phép cộng, so sánh hoặc truy cập phần tử được coi là có chi phí cố định trong các ví dụ dưới đây. Nếu phần tử là số nguyên có độ dài tùy ý hoặc thao tác gọi một thủ tục phức tạp, phải tính thêm chi phí tương ứng.

### Một vòng lặp

```text
for i = 0, 1, ..., n - 1:
    perform one constant-cost operation
```

Thân vòng lặp thực hiện `n` lần. Khi tính cả điều khiển vòng lặp, chi phí có dạng \(an+b\) với các hằng số phù hợp, nên thuộc \(O(n)\).

### Hai vòng lặp liên tiếp

```text
for i = 0, 1, ..., n - 1:
    perform one constant-cost operation

for j = 0, 1, ..., n - 1:
    perform one constant-cost operation
```

Số lần thực hiện thao tác chính là \(n+n=2n\), nên thuộc \(O(n)\). Hai vòng lặp liên tiếp cộng chi phí; chúng không tự tạo thành chi phí bậc hai.

### Hai vòng lặp lồng nhau với cận phụ thuộc

```text
for i = 0, 1, ..., n - 1:
    for j = 0, 1, ..., i - 1:
        perform one constant-cost operation
```

Với mỗi `i`, vòng trong chạy `i` lần. Tổng số thao tác chính là:

\[
\sum_{i=0}^{n-1}i=\frac{n(n-1)}2\le\frac{n^2}{2}.
\]

Do đó chi phí thuộc \(O(n^2)\). Phần điều khiển vòng lặp cũng nằm trong cận này khi \(n\ge1\).

Nếu muốn chứng minh bậc tăng trưởng chặt, cần thêm cận dưới. Với \(n\ge2\):

\[
\frac{n(n-1)}2\ge\frac{n^2}{4},
\]

nên số thao tác chính là \(\Theta(n^2)\). Đây là bước bổ sung ngoài chứng minh Big O.

### Vòng lặp tăng gấp đôi

```text
x = 1
while x < n:
    perform one constant-cost operation
    x = 2 * x
```

Giả sử phép nhân không bị tràn và có chi phí cố định trong mô hình đang dùng. Sau `k` lượt, \(x=2^k\). Với \(n\ge1\), số lượt là:

\[
\lceil\log_2 n\rceil.
\]

Tính cả khởi tạo và kiểm tra điều kiện, chi phí thuộc \(O(\log n)\) khi xét \(n\to\infty\), chẳng hạn lấy ngưỡng \(n\ge2\).

Việc biến `x` nhận đến giá trị cỡ `n` không làm số lượt thành `n`: cần đếm số bước chuyển, không chỉ nhìn giá trị lớn nhất của biến.

## 10. Phải nói rõ hàm chi phí đang xét

Big O tự nó không xác định đang nói về thời gian hay bộ nhớ, trường hợp tốt nhất hay xấu nhất.

Ví dụ, tìm tuần tự một giá trị trong mảng có `n` phần tử:

- Nếu tìm thấy ngay phần tử đầu tiên, số so sánh bằng `1`.
- Nếu không có giá trị cần tìm, số so sánh bằng `n`.

Ta có thể nói thời gian tốt nhất thuộc \(O(1)\), còn thời gian xấu nhất thuộc \(O(n)\), trong mô hình mỗi phép so sánh có chi phí cố định. Đây là hai hàm chi phí khác nhau.

Muốn nói thời gian kỳ vọng, cần chỉ ra mô hình xác suất của đầu vào hoặc nguồn ngẫu nhiên. Không thể tự suy ra chi phí kỳ vọng chỉ từ một cận trên cho trường hợp xấu nhất.

Tương tự, một thuật toán có thời gian \(O(n)\) không tự động dùng bộ nhớ \(O(n)\); nó có thể chỉ cần bộ nhớ phụ \(O(1)\).

### Kích thước đầu vào phải được định nghĩa

Nếu đầu vào là mảng, `n` thường là số phần tử. Nếu đầu vào là một số nguyên `N`, kích thước biểu diễn nhị phân của nó có thể chỉ khoảng \(\log_2 N\) bit.

Một vòng lặp thực hiện `N` lần có chi phí tuyến tính theo giá trị `N`, nhưng có thể tăng theo hàm mũ của số bit dùng để biểu diễn `N`. Việc chọn biến kích thước không phải chi tiết trang trí: nó quyết định ý nghĩa của kết quả phân tích.

## 11. Những kết luận sai dễ gặp

| Cách hiểu sai | Cách hiểu chính xác |
|---|---|
| “\(O(n^2)\) nghĩa là đúng \(n^2\) bước” | Đó là một cận trên đến hằng số nhân khi `n` đủ lớn |
| “Đã có \(O(n^2)\) nên không thể là \(O(n)\)” | Một hàm tuyến tính cũng thuộc \(O(n^2)\) |
| “Big O luôn mô tả trường hợp xấu nhất” | Phải nêu rõ hàm thời gian tốt nhất, xấu nhất hay kỳ vọng |
| “Hằng số lớn thì không còn là \(O(1)\)” | Một hằng số cố định vẫn thuộc \(O(1)\) |
| “Thử nhiều giá trị là đủ chứng minh Big O” | Phải có bất đẳng thức đúng cho mọi `n` sau một ngưỡng |
| “Có hai vòng lặp thì là \(O(n^2)\)” | Cần phân biệt liên tiếp, lồng nhau và số lượt thực tế |
| “\(O(n)\) luôn nhanh hơn \(O(n^2)\) ở mọi đầu vào” | Cận tiệm cận không quyết định tốc độ tại từng kích thước cụ thể |

### Không bỏ hằng số ở trong số mũ một cách tùy ý

Ta có:

\[
2^{n+1}=2\cdot2^n=O(2^n).
\]

Nhưng:

\[
2^{2n}=4^n
\]

không thuộc \(O(2^n)\), vì tỉ số là \(2^n\), tăng không bị chặn. Hệ số cố định ở ngoài hàm và hệ số trong số mũ có tác động khác nhau.

### Hai kích thước độc lập không tự gộp thành một

Nếu chương trình duyệt một danh sách `n` phần tử rồi một danh sách khác `m` phần tử, chi phí tự nhiên là \(O(n+m)\).

Không được rút thành \(O(n)\) nếu chưa có điều kiện liên hệ `m` với `n`, chẳng hạn \(m\le kn\) với `k` cố định. Nếu `m` có thể lớn tùy ý trong khi `n` giữ nguyên, phần việc trên danh sách thứ hai vẫn phải được tính.

## 12. Bài tập tự luyện

### Bài 1: tìm hằng số chứng minh

Chứng minh:

\[
8n^2+3n+20=O(n^2).
\]

**Gợi ý:** với \(n\ge1\), chặn từng số hạng bởi một bội của \(n^2\). Không cần tìm hệ số nhỏ nhất.

### Bài 2: phân biệt cận hợp lệ và cận chặt

Cho \(f(n)=5n+7\). Trong ba phát biểu sau, phát biểu nào đúng?

\[
f(n)=O(n),\qquad f(n)=O(n^2),\qquad f(n)=O(1).
\]

**Gợi ý:** hai phát biểu đầu đúng. Để bác bỏ phát biểu cuối, xét điều gì xảy ra nếu \(5n+7\) bị chặn bởi một hằng số cố định với mọi `n` đủ lớn.

### Bài 3: sửa chứng minh sai

Một bạn lập luận: “Vì \(n^2\le n\cdot n\), chọn \(c=n\), suy ra \(n^2=O(n)\).” Hãy chỉ rõ điều kiện nào của định nghĩa đã bị vi phạm, rồi viết một chứng minh rằng khẳng định này sai.

### Bài 4: phân tích tổng số lượt

Một thủ tục chạy hai giai đoạn: giai đoạn đầu lặp `n` lần; giai đoạn sau lặp \(n(n-1)/2\) lần. Mỗi lượt có chi phí cố định. Hãy cho một cận trên Big O và chứng minh bằng bất đẳng thức.

### Bài 5: tham số có thật sự cố định?

Một thuật toán duyệt toàn bộ `n` phần tử trong mỗi lượt và thực hiện `k` lượt. Khi nào có thể kết luận \(O(n)\)? Nếu `k` là đầu vào độc lập, nên biểu diễn cận thế nào?

## 13. Điều cần nắm vững

Khẳng định \(f(n)=O(g(n))\) là một cam kết có lượng từ rõ ràng: tồn tại một hệ số cố định và một ngưỡng để \(f(n)\le c g(n)\) đúng với mọi chỉ số sau ngưỡng đó.

Khi áp dụng, hãy nêu rõ biến kích thước, hàm chi phí và mô hình phép toán. Sau đó dùng bất đẳng thức để chứng minh cận, đồng thời giữ đúng mức độ kết luận: một cận trên tiệm cận chưa tự động là mô tả chính xác hay chặt nhất của tốc độ tăng trưởng.