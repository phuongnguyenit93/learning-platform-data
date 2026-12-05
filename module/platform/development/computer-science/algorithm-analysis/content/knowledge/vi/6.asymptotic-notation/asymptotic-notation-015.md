# Cận trên đúng nhưng lỏng và cách tìm cận Θ

Khi phân tích một thuật toán, ta thường bắt đầu bằng một cận trên như \(O(n^2)\). Cận này có thể đúng: nó bảo đảm rằng từ một kích thước đầu vào đủ lớn, thời gian chạy không vượt quá một hằng số nhân với \(n^2\). Nhưng một cận trên đúng chưa chắc mô tả sát tốc độ tăng trưởng. Nếu thuật toán thực tế chỉ cần thời gian tuyến tính, viết \(O(n^2)\) vẫn đúng nhưng che khuất hiệu năng thật sự.

Để mô tả chính xác bậc tăng trưởng, ta thường muốn tìm một hàm \(g(n)\) vừa chặn trên vừa chặn dưới hàm chi phí. Khi cả hai cận cùng bậc, ta có ký hiệu \(\Theta(g(n))\). Bài học này giải thích vì sao Big-O có thể lỏng, cách nhận ra cận lỏng và cách xây dựng hai chứng minh cần thiết để tìm cận chặt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một hàm có thể thuộc nhiều lớp \(O(g(n))\) khác nhau.
- Phân biệt cận trên hợp lệ, cận trên sát và cận chặt tiệm cận.
- Phát biểu định nghĩa \(\Theta\) bằng hai hằng số và một ngưỡng đủ lớn.
- Kết hợp cận trên \(O(g(n))\) và cận dưới \(\Omega(g(n))\) để kết luận \(\Theta(g(n))\).
- Dùng số hạng chi phối, phép chia tỉ số và phương pháp kẹp để tìm bậc tăng trưởng.
- Chứng minh cận trên và cận dưới cho vòng lặp, tổng và hệ thức truy hồi.
- Tránh kết luận \(\Theta\) khi hai cận đang nói về hai trường hợp hoặc hai mô hình khác nhau.
- Trình bày kết quả cùng giả định về đầu vào, tài nguyên và trường hợp đang xét.

## 2. Big-O là cận trên, không phải một đáp án duy nhất

Với hai hàm không âm \(f(n)\) và \(g(n)\), ta viết:

\[
f(n)\in O(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Định nghĩa chỉ yêu cầu \(g(n)\) chặn trên \(f(n)\) từ một kích thước đủ lớn. Nó không yêu cầu \(g(n)\) phải là hàm nhỏ nhất hoặc sát nhất có thể.

### 2.1. Một hàm có thể có nhiều cận trên

Xét:

\[
f(n)=4n+7.
\]

Với \(n\ge1\), ta có \(7\le7n\), nên:

\[
f(n)=4n+7\le11n.
\]

Do đó \(f(n)\in O(n)\).

Vì \(n\le n^2\) khi \(n\ge1\), từ cận trên này cũng suy ra:

\[
f(n)\in O(n^2).
\]

Tương tự, \(f(n)\in O(n^3)\), \(O(2^n)\) và nhiều lớp cận trên khác. Tất cả đều đúng theo định nghĩa, nhưng mức độ hữu ích khác nhau.

Trong các cận vừa nêu, \(O(n)\) sát hơn vì nó mô tả đúng bậc tăng trưởng của hàm. Cận \(O(n^2)\) và \(O(n^3)\) vẫn hợp lệ nhưng lỏng hơn.

### 2.2. Cận lỏng có thể làm sai lệch cách hiểu

Giả sử một chương trình thực hiện khoảng \(10n\) thao tác. Nếu chỉ báo cáo \(O(n^3)\), người đọc có thể nghĩ rằng chi phí tăng nhanh gần bậc ba. Kết luận đó không được Big-O khẳng định, nhưng cách trình bày thiếu thông tin về bậc thực tế.

Một cận trên lỏng thường vẫn hữu ích ở giai đoạn đầu của chứng minh hoặc khi chỉ cần bảo đảm an toàn. Tuy nhiên, khi so sánh thuật toán, đánh giá khả năng mở rộng hoặc xác định chi phí theo quy mô đầu vào, nên tìm cận chặt nếu có thể.

### 2.3. Không đồng nhất Big-O với trường hợp xấu nhất

Big-O chỉ mô tả quan hệ giữa hai hàm. Trước khi viết \(O(g(n))\), phải xác định hàm chi phí nào đang được xét.

Ví dụ:

- Thời gian tốt nhất \(T_{\mathrm{best}}(n)\in O(n)\).
- Thời gian xấu nhất \(T_{\mathrm{worst}}(n)\in O(n^2)\).
- Thời gian kỳ vọng \(T_{\mathrm{exp}}(n)\in O(n\log n)\).

Các phát biểu này không mâu thuẫn vì chúng áp dụng cho những hàm khác nhau. Muốn kết luận một cận chặt, cận trên và cận dưới phải cùng áp dụng cho một hàm chi phí, cùng loại trường hợp và cùng mô hình.

## 3. Cận chặt \(\Theta\)

Ta viết:

\[
f(n)\in\Theta(g(n))
\]

nếu tồn tại các hằng số \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Điều đó có nghĩa \(f(n)\) bị chặn cả trên lẫn dưới bởi các bội hằng của \(g(n)\). Hai hàm có cùng bậc tăng trưởng tiệm cận.

Có thể viết tương đương:

\[
f(n)\in\Theta(g(n))
\iff
f(n)\in O(g(n))
\text{ và }
f(n)\in\Omega(g(n)).
\]

Trong đó:

- \(O(g(n))\) cung cấp cận trên.
- \(\Omega(g(n))\) cung cấp cận dưới.
- \(\Theta(g(n))\) kết hợp cả hai cận cùng bậc.

### 3.1. Ví dụ: tìm \(\Theta\) cho hàm đa thức

Cho:

\[
f(n)=5n^2+3n+8.
\]

Với \(n\ge1\):

\[
5n^2\le f(n).
\]

Mặt khác, \(3n\le3n^2\) và \(8\le8n^2\), nên:

\[
f(n)\le16n^2.
\]

Kết hợp:

\[
5n^2\le f(n)\le16n^2
\qquad(n\ge1).
\]

Chọn \(c_1=5\), \(c_2=16\), \(n_0=1\), ta được:

\[
\boxed{f(n)\in\Theta(n^2)}.
\]

### 3.2. Tại sao cần cả hai phía?

Chỉ chứng minh:

\[
f(n)\le16n^2
\]

mới cho biết \(f(n)\in O(n^2)\). Hàm \(f(n)\) vẫn có thể tăng chậm hơn nhiều, chẳng hạn \(f(n)=n\) hoặc \(f(n)=n\log n\).

Chỉ chứng minh:

\[
f(n)\ge5n^2
\]

mới cho biết \(f(n)\in\Omega(n^2)\). Hàm có thể tăng nhanh hơn, chẳng hạn \(n^3\).

Chỉ khi có cả hai bất đẳng thức với cùng hàm \(g(n)\), ta mới kết luận \(\Theta(g(n))\).

## 4. Phân biệt cận trên lỏng và cận chặt qua ví dụ

Xét ba hàm:

\[
f_1(n)=n,\qquad
f_2(n)=n\log n,\qquad
f_3(n)=n^2.
\]

Với \(n\) đủ lớn:

\[
n\in O(n\log n)
\]

đồng thời \(n\in O(n^2)\) và:

\[
n\log n=O(n^2).
\]

Nhưng các lớp \(\Theta\) tương ứng khác nhau:

\[
f_1(n)=\Theta(n),
\]

\[
f_2(n)=\Theta(n\log n),
\]

\[
f_3(n)=\Theta(n^2).
\]

Một cận trên \(O(n^2)\) không đủ phân biệt ba hàm này. Muốn biết bậc thật sự, ta cần tìm cận dưới hoặc dùng một phương pháp so sánh tăng trưởng.

| Hàm chi phí | Cận trên hợp lệ | Cận chặt |
|---|---|---|
| \(n\) | \(O(n^2)\), \(O(n\log n)\) | \(\Theta(n)\) |
| \(n\log n\) | \(O(n^2)\) | \(\Theta(n\log n)\) |
| \(n^2\) | \(O(n^2)\), \(O(n^3)\) | \(\Theta(n^2)\) |
| \(3^n\) | \(O(4^n)\) | \(\Theta(3^n)\) |

Bảng này cho thấy việc tìm một cận trên đúng thường dễ hơn việc chứng minh cận chặt.

## 5. Phương pháp 1: Giữ số hạng chi phối

Với đa thức:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0,
\]

trong đó \(a_k>0\) và \(k\) cố định, số hạng bậc cao nhất chi phối khi \(n\) đủ lớn. Ta có:

\[
f(n)\in\Theta(n^k).
\]

### 5.1. Chứng minh bằng cách chặn hai phía

Ví dụ:

\[
f(n)=7n^3+4n^2+9n+2.
\]

Với \(n\ge1\), các số hạng bậc thấp không vượt quá bội tương ứng của \(n^3\). Do đó:

\[
7n^3\le f(n)\le22n^3.
\]

Suy ra:

\[
f(n)\in\Theta(n^3).
\]

Cách làm tổng quát:

1. Giữ số hạng bậc cao nhất để tạo cận dưới.
2. Dùng \(n^j\le n^k\) với \(j\le k\), \(n\ge1\), để chặn các số hạng thấp hơn.
3. Cộng các hệ số thành một hằng số để có cận trên.
4. Chọn \(n_0\) sao cho mọi bất đẳng thức đều đúng.

### 5.2. Khi số hạng có hệ số âm

Nếu đa thức có hệ số âm, không thể lấy riêng số hạng bậc cao nhất làm cận dưới mà bỏ qua phần còn lại. Ví dụ:

\[
f(n)=n^2-100n.
\]

Với \(n\ge200\), ta có:

\[
n^2-100n\ge\frac12n^2.
\]

Đồng thời, với \(n\ge1\):

\[
f(n)\le n^2.
\]

Vì vậy, từ một ngưỡng đủ lớn:

\[
\frac12n^2\le f(n)\le n^2,
\]

nên \(f(n)\in\Theta(n^2)\). Hàm có thể âm ở một số giá trị nhỏ; định nghĩa tiệm cận chỉ xét từ \(n_0\) trở đi, nhưng hàm phải thuộc miền phù hợp và không âm trên miền đang xét.

## 6. Phương pháp 2: Dùng giới hạn của tỉ số

Với các hàm dương từ một ngưỡng đủ lớn, xét:

\[
R(n)=\frac{f(n)}{g(n)}.
\]

Nếu giới hạn tồn tại:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c
\]

và \(0<c<\infty\), thì:

\[
f(n)\in\Theta(g(n)).
\]

Lý do là từ một ngưỡng đủ lớn, tỉ số nằm giữa hai hằng số dương, tức tồn tại \(c_1,c_2>0\) sao cho:

\[
c_1\le\frac{f(n)}{g(n)}\le c_2.
\]

Nhân với \(g(n)>0\) ta có định nghĩa \(\Theta\).

### 6.1. Các trường hợp giới hạn

Nếu giới hạn tỉ số tồn tại và các hàm dương:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\begin{cases}
0 &\Rightarrow f(n)\in o(g(n)),\\
c,\ 0<c<\infty &\Rightarrow f(n)\in\Theta(g(n)),\\
+\infty &\Rightarrow f(n)\in\omega(g(n)).
\end{cases}
\]

- Giới hạn bằng 0: \(f\) nhỏ hơn \(g\) một cách nghiêm ngặt về tốc độ tăng.
- Giới hạn là hằng số dương hữu hạn: hai hàm cùng bậc.
- Giới hạn vô hạn: \(f\) tăng nhanh hơn \(g\) một cách nghiêm ngặt.

Nếu giới hạn không tồn tại, không thể dùng bảng trên để kết luận; cần xét trực tiếp định nghĩa hoặc chọn một phương pháp khác.

### 6.2. Ví dụ: so sánh \(n\log n\) với \(n^2\)

Xét:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}.
\]

Ta biết:

\[
\lim_{n\to\infty}\frac{\log n}{n}=0.
\]

Do đó:

\[
n\log n\in o(n^2),
\]

và đặc biệt \(n\log n\in O(n^2)\). Nhưng không thể kết luận \(n\log n\in\Theta(n^2)\).

### 6.3. Ví dụ: so sánh hai đa thức

Cho:

\[
f(n)=3n^2+2n,\qquad g(n)=n^2.
\]

Ta có:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\lim_{n\to\infty}\left(3+\frac2n\right)=3.
\]

Vì \(3\) là hằng số dương hữu hạn:

\[
f(n)\in\Theta(n^2).
\]

### 6.4. Khi nào có thể dùng quy tắc L'Hôpital?

Nếu xét các hàm thực khả vi và giới hạn có dạng vô định phù hợp như \(0/0\) hoặc \(\infty/\infty\), quy tắc L'Hôpital có thể giúp tính giới hạn tỉ số. Tuy nhiên, cần kiểm tra các điều kiện của định lý, không áp dụng máy móc cho dãy số hoặc biểu thức không thỏa giả thiết.

Trong nhiều bài toán thuật toán, so sánh bằng bất đẳng thức trực tiếp ngắn và rõ hơn. Giới hạn là một công cụ, không phải điều kiện bắt buộc để chứng minh \(\Theta\).

## 7. Phương pháp 3: Kẹp giữa hai cận cùng bậc

Nếu tìm được hai bất đẳng thức:

\[
c_1g(n)\le f(n)\le c_2g(n)
\]

với \(c_1,c_2>0\) và mọi \(n\ge n_0\), thì ngay lập tức có:

\[
f(n)\in\Theta(g(n)).
\]

Đây là phương pháp kẹp. Nó đặc biệt hữu ích khi hàm có dấu sàn, dấu trần, tổng hoặc các biểu thức không dễ rút gọn thành dạng đóng.

### 7.1. Ví dụ: tổng có dấu sàn

Xét:

\[
S(n)=\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor.
\]

Cận trên:

\[
\left\lfloor\frac{n}{i}\right\rfloor\le\frac{n}{i},
\]

nên:

\[
S(n)\le n\sum_{i=1}^{n}\frac1i
=nH_n=O(n\log n).
\]

Cận dưới: với \(x\ge1\), ta có \(\lfloor x\rfloor\ge x/2\). Vì \(n/i\ge1\) với \(1\le i\le n\):

\[
\left\lfloor\frac{n}{i}\right\rfloor
\ge\frac{n}{2i}.
\]

Do đó:

\[
S(n)\ge\frac n2H_n=\Omega(n\log n).
\]

Kết hợp hai phía:

\[
\boxed{S(n)\in\Theta(n\log n)}.
\]

### 7.2. Kẹp một tổng lũy thừa

Xét:

\[
S(n)=\sum_{i=1}^{n}i^p,\qquad p\ge0
\]

với \(p\) cố định.

Cận trên:

\[
S(n)\le n\cdot n^p=n^{p+1}.
\]

Cận dưới: xét các chỉ số từ \(\lceil n/2\rceil\) đến \(n\). Có ít nhất một hằng số nhân \(n\) số hạng, và mỗi số hạng không nhỏ hơn \((n/2)^p\). Vì vậy:

\[
S(n)\ge c\,n\left(\frac n2\right)^p
=c\,2^{-p}n^{p+1}
\]

với một hằng số \(c>0\). Suy ra:

\[
S(n)\in\Theta(n^{p+1}).
\]

Phương pháp này không cần tính chính xác tổng.

## 8. Phương pháp 4: Đếm trực tiếp số thao tác

Đối với thuật toán, cách tìm \(\Theta\) thường bắt đầu từ việc đếm số lần thực hiện thao tác cơ bản.

### 8.1. Một vòng lặp tuyến tính

~~~text
for i = 1 to n:
    do_constant_work()
~~~

Vòng lặp chạy đúng \(n\) lần. Nếu mỗi lần thực hiện một số thao tác bị chặn trên và dưới bởi các hằng số dương, tổng chi phí là:

\[
T(n)=\Theta(n).
\]

Cận trên: mỗi vòng có nhiều nhất \(c_2\) thao tác, nên \(T(n)\le c_2n+c_0\).

Cận dưới: mỗi vòng cần ít nhất \(c_1>0\) thao tác, nên \(T(n)\ge c_1n\).

### 8.2. Hai vòng lặp lồng nhau

~~~text
for i = 1 to n:
    for j = 1 to n:
        do_constant_work()
~~~

Thân trong chạy \(n\) lần cho mỗi giá trị \(i\), và có \(n\) giá trị \(i\). Tổng số lần chạy là:

\[
n\cdot n=n^2.
\]

Nếu chi phí mỗi lần là hằng số dương, thời gian là \(\Theta(n^2)\).

### 8.3. Vòng lặp tam giác

~~~text
for i = 1 to n:
    for j = 1 to i:
        do_constant_work()
~~~

Tổng số lần thực hiện thân trong:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2.
\]

Với \(n\ge1\):

\[
\frac12n^2\le\frac{n(n+1)}2\le n^2.
\]

Vì vậy:

\[
T(n)\in\Theta(n^2).
\]

### 8.4. Cận dưới phải tính trên cùng trường hợp

Giả sử vòng lặp có điều kiện khiến nó có thể dừng sớm. Đếm \(n\) lần lặp chỉ trong trường hợp xấu nhất không cho cận dưới cho trường hợp tốt nhất.

Ví dụ:

~~~text
for i = 1 to n:
    if A[i] == target:
        return i
return NOT_FOUND
~~~

- Trường hợp tốt nhất: phần tử đầu tiên bằng mục tiêu, chỉ cần một lần kiểm tra, \(\Theta(1)\).
- Trường hợp xấu nhất: phần tử ở cuối hoặc không tồn tại, cần \(n\) lần kiểm tra, \(\Theta(n)\).

Muốn kết luận thời gian xấu nhất là \(\Theta(n)\), ta chứng minh cận trên \(O(n)\) cho mọi đầu vào kích thước \(n\), rồi chỉ ra một họ đầu vào khiến thuật toán phải thực hiện \(\Omega(n)\) thao tác.

## 9. Tìm cận \(\Theta\) cho vòng lặp giảm theo tỉ lệ

Xét:

~~~text
i = 1
while i <= n:
    do_constant_work()
    i = 2 * i
~~~

Sau \(k\) lần lặp, giá trị của \(i\) là \(2^k\). Vòng lặp dừng khi \(2^k>n\), nên số lần lặp xấp xỉ \(\log_2 n\).

Cận trên: sau \(\lceil\log_2 n\rceil+1\) lần, điều kiện chắc chắn sai. Do đó số lần lặp là \(O(\log n)\).

Cận dưới: với mọi \(k<\lfloor\log_2 n\rfloor\), ta có \(2^k\le n\), nên vòng lặp vẫn tiếp tục. Do đó có ít nhất một hằng số nhân \(\log n\) lần lặp khi \(n\) đủ lớn, tức \(\Omega(\log n)\).

Kết hợp:

\[
T(n)\in\Theta(\log n).
\]

Điều kiện quan trọng là hệ số nhân 2 cố định. Nếu hệ số phụ thuộc \(n\), số lần lặp có thể thay đổi.

## 10. Tìm cận \(\Theta\) cho tổng chi phí

Nhiều thuật toán tạo ra tổng chi phí:

\[
T(n)=\sum_{i=1}^{n}c_i.
\]

Ta có thể tìm cận chặt bằng cách chặn từng số hạng hoặc chọn một nhóm số hạng đủ lớn.

### 10.1. Cận trên bằng cách chặn mọi số hạng

Nếu \(c_i\le u(n)\) cho mọi \(i\), thì:

\[
T(n)\le n\,u(n).
\]

Đây thường là cách tìm cận trên đơn giản.

### 10.2. Cận dưới bằng một nhóm số hạng

Nếu tồn tại một tập chỉ số có \(\Theta(n)\) phần tử và mỗi số hạng trong tập đó ít nhất \(v(n)\), thì:

\[
T(n)\ge c\,n\,v(n)
\]

với một hằng số \(c>0\). Đây là cách tìm cận dưới mà không cần đánh giá mọi số hạng.

### 10.3. Ví dụ: tổng nghịch đảo

Với:

\[
H_n=\sum_{i=1}^{n}\frac1i,
\]

so sánh tích phân cho:

\[
\ln(n+1)\le H_n\le1+\ln n.
\]

Hai vế đều có bậc \(\log n\), nên:

\[
H_n\in\Theta(\log n).
\]

Nếu chỉ dùng cận trên \(H_n\le1+\ln n\), ta mới chứng minh được \(O(\log n)\). Cận dưới là phần còn thiếu để kết luận \(\Theta\).

## 11. Tìm cận \(\Theta\) cho hệ thức truy hồi

Một hệ thức truy hồi có thể được chặn bằng cây đệ quy, định lý Master hoặc phép thế. Khi tìm \(\Theta\), cần có cả cận trên và cận dưới, hoặc áp dụng một định lý đã cho kết luận chặt dưới đúng giả thiết.

### 11.1. Ví dụ: chia đôi và làm việc tuyến tính

Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=\Theta(1).
\]

Ở mức \(i\):

- Có \(2^i\) bài toán con.
- Mỗi bài toán có kích thước \(n/2^i\).
- Công việc không đệ quy trên mỗi nút là tỷ lệ với kích thước bài toán con.

Tổng công việc mức \(i\):

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Có \(\Theta(\log n)\) mức, nên tổng công việc ở các mức trong là \(\Theta(n\log n)\). Các lá có tổng chi phí \(\Theta(n)\), không lớn hơn phần mức trong. Vì vậy:

\[
T(n)\in\Theta(n\log n).
\]

### 11.2. Ví dụ: một bài toán con và chi phí hằng số

Xét:

\[
T(n)=T(n/2)+1,\qquad T(1)=\Theta(1).
\]

Mỗi mức chỉ có một bài toán con và chi phí hằng số. Kích thước giảm một nửa qua mỗi mức, nên có \(\Theta(\log n)\) mức. Do đó:

\[
T(n)\in\Theta(\log n).
\]

### 11.3. Ví dụ: giảm kích thước một đơn vị

Xét:

\[
T(n)=T(n-1)+1,\qquad T(1)=\Theta(1).
\]

Khai triển:

\[
T(n)=T(1)+(n-1).
\]

Vì thế:

\[
T(n)\in\Theta(n).
\]

Các ví dụ này cho thấy số mức, số nút mỗi mức và chi phí mỗi nút đều cần được xét. Chỉ đếm độ sâu đệ quy không đủ nếu mỗi mức có nhiều bài toán con.

## 12. Cận dưới của thuật toán và cận dưới của bài toán

Khi tìm cận chặt, cần phân biệt hai đối tượng:

- **Cận dưới của thuật toán:** chứng minh một thuật toán cụ thể cần ít nhất một lượng công việc nào đó trên một trường hợp đã xác định.
- **Cận dưới của bài toán:** chứng minh mọi thuật toán trong một mô hình tính toán đã nêu đều cần ít nhất lượng công việc đó.

Ví dụ, nếu một thuật toán sắp xếp dựa trên so sánh có thời gian xấu nhất \(O(n\log n)\), và ta chứng minh riêng thuật toán này có thời gian xấu nhất \(\Omega(n\log n)\), thì thời gian xấu nhất của nó là \(\Theta(n\log n)\).

Nếu đồng thời bài toán sắp xếp trong mô hình so sánh có cận dưới \(\Omega(n\log n)\), thuật toán đó đạt bậc tối ưu tiệm cận trong mô hình này.

Cận dưới của bài toán phải nêu mô hình. Một cận dưới trong mô hình so sánh không tự động áp dụng cho thuật toán có thể khai thác miền khóa nguyên bị giới hạn hoặc các phép toán mạnh hơn.

## 13. Những cặp cận không đủ để kết luận \(\Theta\)

Không phải cứ có một cận trên và một cận dưới là kết luận được \(\Theta\). Hai cận phải cùng bậc.

### 13.1. \(O(n^2)\) và \(\Omega(n)\)

Nếu:

\[
f(n)\in O(n^2)
\quad\text{và}\quad
f(n)\in\Omega(n),
\]

ta chưa thể kết luận \(f(n)\in\Theta(n^2)\) hoặc \(\Theta(n)\).

Ví dụ \(f(n)=n\log n\) thỏa cả hai điều kiện trên nhưng có bậc \(\Theta(n\log n)\).

### 13.2. \(O(n^2)\) và \(\Omega(n^2/\log n)\)

Hai cận này khá gần nhau nhưng vẫn không cho \(\Theta(n^2)\), vì:

\[
\frac{n^2}{\log n}
\]

không phải là một bội hằng của \(n^2\). Cận dưới thấp hơn một hệ số \(\log n\), hệ số này không bị chặn bởi hằng số.

Có thể kết luận hai quan hệ riêng:

\[
f(n)\in\Omega\left(\frac{n^2}{\log n}\right)
\qquad\text{và}\qquad
f(n)\in O(n^2),
\]

nhưng cần thêm chứng minh để thu được một cận chặt hơn.

### 13.3. Cận thuộc hai trường hợp khác nhau

Giả sử ta chứng minh:

\[
T_{\mathrm{best}}(n)\in O(n)
\]

và:

\[
T_{\mathrm{worst}}(n)\in\Omega(n^2).
\]

Không thể ghép hai kết quả này để nói thời gian chạy của thuật toán là \(\Theta(n^2)\) hoặc \(\Theta(n)\). Chúng mô tả hai hàm khác nhau.

## 14. Quy trình tìm cận chặt trong thực hành

Khi đã có một cận trên ban đầu, có thể tiến hành theo các bước:

1. **Viết rõ hàm chi phí.** Xác định đó là thời gian tốt nhất, xấu nhất, trung bình hay kỳ vọng; đo thời gian, bộ nhớ hay số thao tác.
2. **Kiểm tra cận trên hiện có.** Cận có đúng theo định nghĩa không? Các hằng số và ngưỡng \(n_0\) có tồn tại không?
3. **Tìm cách đơn giản hóa.** Với đa thức, tìm số hạng bậc cao nhất; với tổng, tìm công thức hoặc so sánh tích phân; với truy hồi, xét các mức.
4. **Tìm cận dưới.** Đếm số thao tác bắt buộc, chọn một nhóm số hạng lớn hoặc xây dựng họ đầu vào khiến thuật toán phải làm nhiều việc.
5. **So sánh hai bậc.** Nếu cận trên và dưới cùng một hàm \(g(n)\), kết luận \(\Theta(g(n))\).
6. **Nếu chưa khớp, tinh chỉnh.** Có thể cận trên quá lỏng, cận dưới quá yếu hoặc bài toán cần một tham số khác.
7. **Kiểm tra giả định.** Đảm bảo hai cận dùng cùng mô hình, cách mã hóa, kích thước đầu vào và trường hợp.
8. **Viết kết luận có điều kiện.** Nêu rõ bậc tiệm cận và phạm vi mà chứng minh áp dụng.

Một cách làm hữu ích là giữ nguyên biểu thức đếm chính xác trước khi rút gọn. Ví dụ, từ:

\[
T(n)=\sum_{i=1}^{n}i
\]

ta có thể tìm cả hai cận trực tiếp, thay vì chỉ ước lượng bằng một cận trên lớn.

## 15. Những lỗi thường gặp

- **Coi \(O(g(n))\) là cận chặt.** Big-O chỉ yêu cầu một cận trên; nó có thể lỏng.
- **Dùng \(O(n^3)\) khi đã chứng minh được \(\Theta(n^2)\).** Cận \(O(n^3)\) đúng nhưng làm mất thông tin quan trọng.
- **Kết luận \(\Theta\) từ một phía.** Cần cả \(O(g(n))\) và \(\Omega(g(n))\).
- **Ghép hai cận khác bậc.** \(O(n^2)\) và \(\Omega(n)\) không xác định duy nhất bậc tăng trưởng.
- **Ghép cận của trường hợp tốt nhất và xấu nhất.** Hai hàm chi phí khác nhau không thể dùng làm hai phía của cùng một chứng minh \(\Theta\).
- **Quên hệ số phải là hằng số.** Không thể xem \(\log n\) là hằng số khi chứng minh \(n^2/\log n\) là cận dưới của \(\Theta(n^2)\).
- **Bỏ qua ngưỡng \(n_0\).** Một bất đẳng thức không cần đúng với mọi đầu vào nhỏ, nhưng phải đúng từ một ngưỡng cố định trở đi.
- **Chỉ tìm cận dưới bằng cách nhìn mã nguồn.** Cần chứng minh thuật toán thực sự phải thực hiện số thao tác đó trên một họ đầu vào hợp lệ.
- **Dùng cận dưới của bài toán sai mô hình.** Cận dưới trong mô hình so sánh không tự động áp dụng cho mọi mô hình tính toán.
- **Không nêu đại lượng được đếm.** Số phép so sánh, số thao tác RAM và thời gian thực tế là các tài nguyên khác nhau.

## 16. Bài tập tự kiểm tra

### Bài 1: Nhận diện cận lỏng

Cho \(f(n)=6n+10\). Kết luận nào đúng?

- \(f(n)\in O(n)\).
- \(f(n)\in O(n^2)\).
- \(f(n)\in\Theta(n)\).
- \(f(n)\in\Theta(n^2)\).

**Lời giải.** Ba kết luận đầu đúng. Ta có \(6n\le f(n)\) và \(f(n)\le16n\) với \(n\ge1\), nên \(f(n)\in\Theta(n)\). Vì \(n\le n^2\), hàm cũng thuộc \(O(n^2)\). Kết luận \(\Theta(n^2)\) sai vì \(f(n)/n^2\to0\).

### Bài 2: Có đủ để kết luận \(\Theta\) không?

Biết \(f(n)\in O(n^2)\) và \(f(n)\in\Omega(n\log n)\). Có thể kết luận \(f(n)\in\Theta(n^2)\) không?

**Lời giải.** Không. Hai cận khác bậc. Hàm \(n\log n\) thỏa cả hai điều kiện nhưng không thuộc \(\Theta(n^2)\).

### Bài 3: Tìm \(\Theta\) cho vòng lặp tam giác

Một vòng lặp ngoài chạy \(n\) lần. Ở lần thứ \(i\), vòng lặp trong chạy \(i\) lần. Hãy xác định tổng số lần thực hiện thân trong.

**Lời giải.**

\[
T(n)=\sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

Với \(n\ge1\):

\[
\frac12n^2\le T(n)\le n^2.
\]

Do đó \(T(n)\in\Theta(n^2)\).

### Bài 4: Dùng giới hạn tỉ số

Cho \(f(n)=n^2+5n\), \(g(n)=n^2\). Hãy xác định quan hệ tiệm cận.

**Lời giải.**

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}
=
\lim_{n\to\infty}\left(1+\frac5n\right)=1.
\]

Giới hạn là hằng số dương hữu hạn, nên \(f(n)\in\Theta(g(n))=\Theta(n^2)\).

### Bài 5: Cận của thuật toán và cận của bài toán

Một thuật toán sắp xếp dựa trên so sánh có thời gian xấu nhất \(O(n\log n)\) trên \(n\) khóa phân biệt. Cận dưới của bài toán sắp xếp trong mô hình so sánh là \(\Omega(n\log n)\). Đã đủ kết luận thuật toán có thời gian xấu nhất \(\Theta(n\log n)\) chưa?

**Lời giải.** Có. Thuật toán được giả định là đúng, dựa trên so sánh và xử lý \(n\) khóa phân biệt, nên cận dưới của bài toán trong mô hình so sánh cũng áp dụng cho nó. Ta có cận trên \(O(n\log n)\) và cận dưới \(\Omega(n\log n)\) cho cùng thời gian xấu nhất. Kết hợp hai phía, thời gian xấu nhất là \(\Theta(n\log n)\).

### Bài 6: Cận trên lỏng trong báo cáo

Một chương trình được chứng minh có thời gian \(\Theta(n\log n)\). Người viết chỉ báo cáo \(O(n^2)\). Phát biểu này đúng không, và thông tin nào bị mất?

**Lời giải.** Phát biểu \(O(n^2)\) đúng vì \(n\log n=O(n^2)\). Tuy nhiên, nó làm mất thông tin rằng thời gian tăng theo bậc \(n\log n\), thấp hơn bậc hai. Khi so sánh thuật toán hoặc dự đoán quy mô lớn, nên báo cáo cận chặt \(\Theta(n\log n)\) nếu đã chứng minh được.

## 17. Kết luận

Một cận trên Big-O có thể đúng nhưng lỏng vì định nghĩa chỉ yêu cầu hàm được chặn trên từ một ngưỡng đủ lớn. Một hàm có thể thuộc nhiều lớp Big-O, nhưng chỉ một số lớp phản ánh sát bậc tăng trưởng của nó. Để kết luận \(\Theta(g(n))\), cần chứng minh cả cận trên \(O(g(n))\) và cận dưới \(\Omega(g(n))\) cho cùng hàm chi phí.

Có thể tìm cận chặt bằng cách nhận diện số hạng chi phối, xét giới hạn tỉ số, kẹp giữa hai biểu thức cùng bậc hoặc đếm trực tiếp số thao tác. Với vòng lặp, tổng và truy hồi, hãy xây dựng cả hai phía thay vì dừng ở một ước lượng thuận tiện. Cuối cùng, luôn giữ nhất quán trường hợp đầu vào, mô hình tính toán và tài nguyên được đo để kết luận \(\Theta\) thực sự có ý nghĩa.
