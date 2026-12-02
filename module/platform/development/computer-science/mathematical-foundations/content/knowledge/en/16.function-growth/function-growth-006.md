# Cận chặt tiệm cận với ký hiệu Θ

Một cận trên cho biết hàm chi phí không tăng vượt quá một mức nào đó khi đầu vào đủ lớn. Nhưng cận trên có thể rộng: hàm tuyến tính cũng có cận trên bậc hai, bậc ba hoặc nhiều dạng lớn hơn nữa. Để diễn tả đúng bậc tăng trưởng đến các hệ số nhân cố định, ta cần đồng thời một cận trên và một cận dưới.

Ký hiệu \(\Theta\), đọc là “Theta”, biểu diễn **cận chặt tiệm cận**. Nó giúp biến nhận xét “hàm này tăng cùng bậc với \(n^2\)” thành một mệnh đề có thể chứng minh bằng bất đẳng thức. Trong khoa học máy tính, đây là công cụ quan trọng để mô tả số thao tác, bộ nhớ và mức tăng trưởng của thuật toán.

## 1. Cùng bậc tăng trưởng nghĩa là gì?

Xét:

\[
f(n)=3n^2+5n+2.
\]

Với mọi số nguyên \(n\ge1\), ta có:

\[
3n^2\le f(n)
\]

và:

\[
f(n)\le3n^2+5n^2+2n^2=10n^2.
\]

Do đó:

\[
3n^2\le f(n)\le10n^2\qquad(n\ge1).
\]

Hàm \(f\) nằm giữa hai bội dương của \(n^2\) trên toàn bộ phần đuôi của miền. Đây chính là nội dung của:

\[
f(n)=\Theta(n^2).
\]

Ta không nói \(f(n)=n^2\), cũng không yêu cầu hệ số của hai hàm phải bằng nhau. Điều được xác định là bậc tăng trưởng khi bỏ qua các hệ số nhân cố định và một số hữu hạn chỉ số đầu.

## 2. Định nghĩa chính xác

Xét các hàm \(f,g\) không âm trên các số nguyên đủ lớn, với \(g(n)>0\) khi `n` đủ lớn. Ta viết:

\[
f(n)=\Theta(g(n))\quad\text{khi }n\to\infty
\]

nếu tồn tại các hằng số \(c_1>0,c_2>0\) và một ngưỡng \(n_0\) sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\qquad\text{với mọi số nguyên }n\ge n_0.
\]

Có thể chọn \(c_1\le c_2\). Hai hệ số không cần bằng nhau và không cần là các giá trị tốt nhất.

| Thành phần | Ý nghĩa |
|---|---|
| \(c_1g(n)\) | Cận dưới dương cho \(f\) |
| \(c_2g(n)\) | Cận trên cho \(f\) |
| \(n_0\) | Từ ngưỡng này, cả hai cận cùng có hiệu lực |
| “Với mọi \(n\ge n_0\)” | Không được bỏ sót vô hạn chỉ số sau ngưỡng |

Các hằng số \(c_1,c_2,n_0\) phải được chọn độc lập với biến `n`. Nếu chọn \(c_1=1/n\) hoặc \(c_2=n\), ta chưa thỏa mãn định nghĩa.

### Không yêu cầu cận đúng ở mọi đầu vào nhỏ

Hàm:

\[
f(n)=
\begin{cases}
0,&n=1,\\
4n,&n\ge2
\end{cases}
\]

vẫn thuộc \(\Theta(n)\). Chọn \(c_1=c_2=4,n_0=2\) là đủ. Giá trị ở `n = 1` không ảnh hưởng đến kết luận khi `n` tiến tới vô hạn.

Tuy vậy, các trường hợp nhỏ vẫn cần được xử lý đúng trong chương trình. Phân tích tiệm cận không thay thế yêu cầu đúng đắn trên miền đầu vào được hỗ trợ.

## 3. Mối quan hệ giữa O, Ω và Θ

Ba ký hiệu trả lời những câu hỏi khác nhau:

| Ký hiệu | Mệnh đề cần chứng minh từ một ngưỡng đủ lớn |
|---|---|
| \(f=O(g)\) | \(f(n)\le c_2g(n)\), với \(c_2>0\) |
| \(f=\Omega(g)\) | \(f(n)\ge c_1g(n)\), với \(c_1>0\) |
| \(f=\Theta(g)\) | Cả hai bất đẳng thức cùng đúng |

Vì vậy:

\[
f=\Theta(g)
\iff
\bigl(f=O(g)\text{ và }f=\Omega(g)\bigr).
\]

Nếu hai phần chứng minh dùng hai ngưỡng khác nhau, chỉ cần lấy:

\[
n_0=\max(n_{\text{trên}},n_{\text{dưới}}).
\]

Khi \(n\ge n_0\), cả cận trên và cận dưới đều đúng.

### Có O chưa đủ suy ra Θ

Ta có \(n=O(n^2)\), vì \(n\le n^2\) với \(n\ge1\). Nhưng không có \(n=\Theta(n^2)\).

Nếu tồn tại \(c_1>0\) sao cho:

\[
c_1n^2\le n
\]

với mọi `n` đủ lớn, thì phải có \(n\le1/c_1\), mâu thuẫn khi `n` tiếp tục tăng.

Vậy một cận trên bậc hai không làm cho một hàm tuyến tính trở thành hàm cùng bậc với bình phương.

## 4. Quy trình chứng minh một cận Θ

Một chứng minh trực tiếp thường theo trình tự:

1. Xác định miền của `n` và bảo đảm các hàm không âm từ một ngưỡng đủ lớn.
2. Chứng minh \(f(n)\le c_2g(n)\).
3. Chứng minh \(f(n)\ge c_1g(n)\), với \(c_1>0\).
4. Chọn ngưỡng chung và nêu rõ ba hằng số.

Không bắt buộc thực hiện cận trên trước cận dưới, nhưng cần có đủ cả hai.

### Ví dụ 1: hàm tuyến tính

Cho:

\[
f(n)=7n+12.
\]

Với \(n\ge1\):

\[
7n\le7n+12\le19n.
\]

Chọn \(c_1=7,c_2=19,n_0=1\), suy ra:

\[
7n+12=\Theta(n).
\]

### Ví dụ 2: đa thức có số hạng âm

Cho:

\[
f(n)=5n^2-3n+7.
\]

Không thể chứng minh cận dưới bằng cách tùy ý xóa số hạng âm. Ta cần một bất đẳng thức đúng.

Với \(n\ge1\), có \(3n\le3n^2\), nên:

\[
f(n)\ge5n^2-3n\ge2n^2.
\]

Mặt khác:

\[
f(n)\le5n^2+7\le12n^2.
\]

Vì vậy:

\[
2n^2\le f(n)\le12n^2\qquad(n\ge1),
\]

và \(f(n)=\Theta(n^2)\).

### Ví dụ 3: tổng các số nguyên

Với \(n\ge1\):

\[
S(n)=\sum_{k=1}^{n}k=\frac{n(n+1)}2.
\]

Ta có \(n+1\ge n\) và \(n+1\le2n\), do đó:

\[
\frac12n^2\le S(n)\le n^2.
\]

Suy ra:

\[
S(n)=\Theta(n^2).
\]

Giá trị \(S(0)=0\) không gây trở ngại vì có thể chọn \(n_0=1\).

## 5. Vì sao đa thức thường có bậc của số hạng cao nhất?

Xét đa thức bậc \(d\ge1\):

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_0,
\qquad a_d>0.
\]

Các hệ số thấp hơn có thể dương hoặc âm. Đặt:

\[
B=|a_{d-1}|+\cdots+|a_0|.
\]

Với \(n\ge1\), phần còn lại thỏa mãn:

\[
\left|a_{d-1}n^{d-1}+\cdots+a_0\right|
\le Bn^{d-1}.
\]

Khi chọn `n` đủ lớn để \(n\ge2B/a_d\), ta được:

\[
Bn^{d-1}\le\frac{a_d}{2}n^d.
\]

Vì vậy:

\[
\frac{a_d}{2}n^d
\le p(n)
\le\frac{3a_d}{2}n^d.
\]

Đây là chứng minh rằng:

\[
p(n)=\Theta(n^d).
\]

Quy tắc “giữ số hạng bậc cao nhất” có cơ sở ở việc tổng các số hạng còn lại bị chặn bởi một phần cố định của số hạng đầu khi `n` đủ lớn. Cần xét đa thức sau khi đã thu gọn; nếu các số hạng bậc cao nhất triệt tiêu, bậc thực sự có thể giảm.

Ví dụ:

\[
(n^2+3n)-(n^2-n)=4n=\Theta(n),
\]

không phải \(\Theta(n^2)\).

## 6. Dùng tỉ số để nhận biết cận chặt

Khi \(g(n)>0\), định nghĩa \(\Theta\) tương đương với việc tỉ số:

\[
\frac{f(n)}{g(n)}
\]

bị chặn trên bởi một hằng số hữu hạn và bị chặn dưới bởi một hằng số dương từ một ngưỡng đủ lớn:

\[
0<c_1\le\frac{f(n)}{g(n)}\le c_2.
\]

### Giới hạn dương hữu hạn là một điều kiện đủ

Nếu:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=L,
\qquad0<L<\infty,
\]

thì \(f=\Theta(g)\). Thật vậy, từ một ngưỡng đủ lớn, tỉ số nằm giữa \(L/2\) và \(3L/2\).

Ví dụ:

\[
\frac{3n^2+5n+2}{n^2}
=3+\frac5n+\frac2{n^2}\longrightarrow3,
\]

nên \(3n^2+5n+2=\Theta(n^2)\).

### Không cần tỉ số hội tụ

Xét:

\[
f(n)=
\begin{cases}
n,&n\text{ chẵn},\\
2n,&n\text{ lẻ}.
\end{cases}
\]

Với mọi \(n\ge1\):

\[
n\le f(n)\le2n.
\]

Do đó \(f=\Theta(n)\), mặc dù tỉ số \(f(n)/n\) luân phiên giữa `1` và `2`, không có giới hạn.

Không tìm được giới hạn không đồng nghĩa với việc không có cận Theta. Trong trường hợp đó, hãy quay về bất đẳng thức của định nghĩa.

### Chặn trên mà thiếu chặn dưới dương

Nếu:

\[
h(n)=
\begin{cases}
0,&n\text{ chẵn},\\
2n,&n\text{ lẻ},
\end{cases}
\]

thì \(h=O(n)\), nhưng \(h\ne\Omega(n)\): tại mọi chỉ số chẵn dương, không có \(c_1>0\) nào làm \(c_1n\le0\).

Vì các chỉ số chẵn xuất hiện vô hạn lần sau mọi ngưỡng, ta không thể bỏ qua chúng. Do đó \(h\ne\Theta(n)\).

## 7. Những tính chất hữu ích

### Tính đối xứng

Nếu \(f=\Theta(g)\), thì \(g=\Theta(f)\). Từ:

\[
c_1g\le f\le c_2g,
\]

suy ra:

\[
\frac1{c_2}f\le g\le\frac1{c_1}f.
\]

Hai hàm cùng bậc theo nghĩa này có thể thay vai trò cho nhau.

### Tính bắc cầu

Nếu \(f=\Theta(g)\) và \(g=\Theta(h)\), thì \(f=\Theta(h)\). Ta nhân các hệ số cận tương ứng và lấy ngưỡng lớn hơn trong hai chứng minh.

### Nhân với hằng số dương

Với \(a>0\) cố định:

\[
af=\Theta(f).
\]

Ví dụ, \(1000n\) và \(n\) cùng thuộc lớp \(\Theta(n)\). Điều này không bảo đảm thời gian chạy bằng nhau ở một kích thước đầu vào cụ thể.

### Cộng các hàm không âm

Nếu \(f_1=\Theta(g_1)\) và \(f_2=\Theta(g_2)\), với các hàm không âm từ một ngưỡng đủ lớn, thì:

\[
f_1+f_2=\Theta(g_1+g_2).
\]

Dùng hệ số nhỏ hơn cho cận dưới và hệ số lớn hơn cho cận trên. Vì:

\[
\max(g_1,g_2)\le g_1+g_2\le2\max(g_1,g_2),
\]

ta cũng có thể mô tả tổng bằng \(\Theta(\max(g_1,g_2))\).

Ví dụ:

\[
\Theta(n)+\Theta(n^2)
\]

khi được dùng để mô tả tổng của hai chi phí không âm, cho tổng chi phí \(\Theta(n^2)\).

### Nhân các hàm không âm

Nếu \(f_1=\Theta(g_1)\) và \(f_2=\Theta(g_2)\), thì:

\[
f_1f_2=\Theta(g_1g_2).
\]

Đây là hệ quả của việc nhân hai cận dưới và hai cận trên. Khi phân tích chương trình, vẫn phải xác định đúng phép nhân có phản ánh số lượt thực tế hay không.

### Không suy ra được hiệu từ hai lớp Θ

Từ \(f=\Theta(n^2)\), \(g=\Theta(n^2)\), hiệu \(f-g\) có thể bằng `0`, có bậc tuyến tính hoặc có bậc hai. Sự triệt tiêu phụ thuộc biểu thức cụ thể, không được quyết định bởi lớp tăng trưởng của từng hàm.

## 8. Phân tích thuật toán: cần cả hai phía

Giả sử mỗi thao tác chính có chi phí cố định dương trong mô hình tính toán. Muốn chứng minh thời gian \(\Theta(g(n))\), ta cần đủ số thao tác để có cận dưới và không quá nhiều thao tác để có cận trên.

### Hai vòng lặp lồng nhau có cận cố định

```text
for i = 1, 2, ..., n:
    for j = 1, 2, ..., n:
        perform one constant-cost operation
```

Thao tác chính thực hiện đúng \(n^2\) lần. Vì mỗi lượt đóng góp chi phí dương cố định, tổng thời gian có cận dưới là một bội dương của \(n^2\). Phần điều khiển vòng lặp cũng có cận trên \(O(n^2)\).

Do đó tổng thời gian là \(\Theta(n^2)\).

### Vòng lặp tam giác

```text
for i = 1, 2, ..., n:
    for j = 1, 2, ..., i:
        perform one constant-cost operation
```

Số thao tác chính là:

\[
1+2+\cdots+n=\frac{n(n+1)}2.
\]

Vì:

\[
\frac12n^2\le\frac{n(n+1)}2\le n^2
\qquad(n\ge1),
\]

ta có thời gian \(\Theta(n^2)\). Việc vòng trong không luôn chạy `n` lần làm thay đổi hệ số và số lượt chính xác, nhưng không đổi bậc tăng trưởng trong ví dụ này.

### Vòng lặp tăng gấp đôi nhưng tổng công việc là tuyến tính

```text
x = 1
while x <= n:
    for j = 1, 2, ..., x:
        perform one constant-cost operation
    x = 2 * x
```

Giả sử `n` là số nguyên dương và phép nhân không tràn trong mô hình đang xét. Đặt:

\[
k=\lfloor\log_2 n\rfloor.
\]

Các giá trị của `x` là \(1,2,4,\ldots,2^k\). Tổng số thao tác chính:

\[
S=1+2+4+\cdots+2^k=2^{k+1}-1.
\]

Từ \(2^k\le n<2^{k+1}\), và vì `n` nguyên, suy ra:

\[
n\le S\le2n-1<2n.
\]

Do đó \(S=\Theta(n)\). Phần điều khiển vòng lặp không làm thay đổi kết luận này.

Nếu chỉ lấy “có \(O(\log n)\) lượt ngoài, mỗi lượt nhiều nhất `n` thao tác”, ta thu được cận trên \(O(n\log n)\). Cận đó đúng nhưng rộng. Việc tính tổng theo từng lượt cho cận chặt \(\Theta(n)\).

## 9. Cận chặt cho hàm nào?

Một thuật toán có thể có nhiều hàm chi phí tùy cách chọn đầu vào.

Với tìm kiếm tuần tự trong một mảng chưa sắp xếp:

- **Trường hợp tốt nhất:** gặp giá trị cần tìm ở phần tử đầu, số so sánh là `1`, nên thời gian \(\Theta(1)\).
- **Trường hợp xấu nhất:** phải xem đủ `n` phần tử, số so sánh là `n`, nên thời gian \(\Theta(n)\).

Hai kết luận không mâu thuẫn vì chúng nói về hai hàm khác nhau. Cụm từ “thuật toán có độ phức tạp Theta bao nhiêu” cần đi kèm đại lượng và loại trường hợp đang xét.

Nếu phân tích thời gian kỳ vọng, phải xác định phân phối đầu vào hoặc nguồn ngẫu nhiên. Nếu phân tích bộ nhớ, cần nói rõ đang đo tổng bộ nhớ hay bộ nhớ phụ.

### Cận chặt của một thuật toán chưa chứng minh bài toán tối ưu

Chứng minh một thuật toán chạy trong \(\Theta(n^2)\) chỉ mô tả thuật toán đó. Muốn nói mọi thuật toán giải cùng bài toán đều cần ít nhất bậc hai, cần một lập luận cận dưới cho cả lớp thuật toán trong mô hình tính toán xác định.

Không được chuyển từ “thuật toán hiện tại cần bậc hai” sang “không thể có thuật toán nhanh hơn” chỉ bằng ký hiệu \(\Theta\).

## 10. Những giới hạn cần nhớ

### Cùng lớp Θ không có nghĩa cùng tốc độ thực tế

Hai hàm \(n\) và \(1000n\) đều thuộc \(\Theta(n)\), nhưng hệ số có thể ảnh hưởng lớn đến thời gian chạy. Cùng bậc tăng trưởng giúp so sánh xu hướng, còn đánh giá thực tế cần thêm chi phí thao tác, bộ nhớ, dữ liệu và môi trường chạy.

### Bậc tăng trưởng nhỏ hơn không bảo đảm thắng ở mọi kích thước

So sánh hai mô hình chi phí:

\[
T_A(n)=100n,\qquad T_B(n)=n^2.
\]

Với \(1\le n<100\), \(T_B(n)<T_A(n)\). Với \(n>100\), thứ tự đảo lại. Các kết luận \(T_A=\Theta(n)\), \(T_B=\Theta(n^2)\) không xác định bên nào nhỏ hơn tại mọi đầu vào.

### Hệ số trong số mũ không phải hệ số ngoài hàm

Ta có:

\[
2^{n+1}=2\cdot2^n=\Theta(2^n).
\]

Nhưng:

\[
2^{2n}=4^n\ne\Theta(2^n),
\]

vì tỉ số \(2^{2n}/2^n=2^n\) không bị chặn trên. Quy tắc bỏ hệ số nhân cố định không cho phép thay tùy ý đối số bên trong một hàm.

### Không phải hai hàm nào cũng cùng bậc hoặc so sánh được theo một chiều

Xét \(g(n)=n\) và:

\[
f(n)=
\begin{cases}
n^2,&n\text{ chẵn},\\
1,&n\text{ lẻ}.
\end{cases}
\]

Ở các chỉ số chẵn, tỉ số \(f(n)/g(n)=n\) lớn không bị chặn, nên \(f\ne O(g)\). Ở các chỉ số lẻ, tỉ số bằng \(1/n\) tiến về `0`, nên \(f\ne\Omega(g)\).

Không có cận Theta giữa hai hàm này. Chỉ nhìn một vài giá trị hoặc một dãy con có thể che giấu sự khác biệt đó.

## 11. Bài tập tự luyện

### Bài 1: chứng minh bằng ba hằng số

Chứng minh:

\[
9n^3+2n+5=\Theta(n^3).
\]

Hãy nêu cụ thể \(c_1,c_2,n_0\).

**Gợi ý:** với \(n\ge1\), cận dưới có thể giữ riêng \(9n^3\); cận trên có thể thay `n` và `1` bằng \(n^3\).

### Bài 2: xử lý số hạng âm

Chứng minh:

\[
n^2-n=\Theta(n^2).
\]

**Gợi ý:** tại `n = 1`, vế trái bằng `0`, nên một cận dưới dương theo \(n^2\) không thể bắt đầu từ đó. Chọn ngưỡng `n = 2` và dùng \(n-1\ge n/2\).

### Bài 3: cận trên rộng chưa phải cận chặt

Một chương trình có số thao tác chính là \(1+2+4+\cdots+2^k\), với \(2^k\le n<2^{k+1}\). Một bạn kết luận \(\Theta(n\log n)\) vì có khoảng \(\log n\) lượt và mỗi lượt không quá `n` thao tác. Hãy chỉ ra phần nào mới là cận trên, rồi tìm cận chặt.

### Bài 4: không có giới hạn vẫn có Θ

Đặt \(f(n)=3n\) khi `n` chẵn, \(f(n)=8n\) khi `n` lẻ. Hãy chứng minh \(f=\Theta(n)\) mà không dùng giới hạn của tỉ số.

### Bài 5: phân biệt kết luận về thuật toán và bài toán

Một thuật toán sắp xếp cụ thể có thời gian xấu nhất \(\Theta(n^2)\). Chỉ từ kết quả đó, có thể kết luận không tồn tại thuật toán sắp xếp có thời gian xấu nhất tốt hơn bậc hai hay không? Hãy giải thích phạm vi của khẳng định đã được chứng minh.

## 12. Điều cần nắm vững

Ký hiệu \(\Theta\) yêu cầu hai phía: hàm cần xét phải nằm giữa hai bội dương cố định của hàm so sánh trên toàn bộ miền sau một ngưỡng. Một chứng minh chỉ có cận trên vẫn chưa hoàn thành nhiệm vụ này.

Khi dùng cận chặt cho chương trình, hãy xác định kích thước đầu vào, mô hình phép toán và hàm chi phí đang phân tích. Tính tổng công việc thực tế, kiểm tra cả cận dưới lẫn cận trên, rồi mới kết luận bậc tăng trưởng.