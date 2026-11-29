# So sánh tăng trưởng hằng, logarit, đa thức và hàm mũ

## 1. So sánh tăng trưởng là so sánh điều gì?

Giả sử hai thuật toán giải cùng một bài toán, và số thao tác cần thực hiện khi đầu vào có kích thước \(n\) lần lượt là:

\[
T_A(n)=100n,\qquad T_B(n)=n^2.
\]

Khi \(n=10\), ta có \(T_A(10)=1000\), còn \(T_B(10)=100\). Khi \(n=1000\), các giá trị tương ứng là \(100\,000\) và \(1\,000\,000\). Thứ tự nhanh chậm có thể đổi khi kích thước đầu vào thay đổi.

Vì vậy, cần phân biệt hai câu hỏi:

1. **Ở kích thước cụ thể**, hàm nào có giá trị nhỏ hơn?
2. **Khi kích thước tăng không giới hạn**, hàm nào tăng nhanh hơn?

Câu hỏi thứ nhất phụ thuộc các hệ số và phạm vi dữ liệu. Câu hỏi thứ hai tập trung vào quy luật tăng trưởng. Bài học này xây dựng cách so sánh các họ hàm hằng, logarit, đa thức và hàm mũ, rồi kết nối chúng với những mô hình công việc trong khoa học máy tính.

Xuyên suốt bài, \(n\) thường là số nguyên dương biểu thị kích thước đầu vào. Khi dùng giới hạn hoặc logarit, ta có thể xét phần mở rộng của hàm trên số thực dương. Các cơ số, số mũ và hệ số được gọi là “cố định” đều không phụ thuộc \(n\).

## 2. Bốn họ tăng trưởng cơ bản

### 2.1. Hằng: công việc không tăng theo \(n\)

Hàm hằng có dạng:

\[
f(n)=c,\qquad c>0.
\]

Giá trị của hàm giữ nguyên khi đầu vào tăng. Ví dụ, trong mô hình truy cập bộ nhớ trực tiếp, đọc một phần tử mảng tại chỉ số đã biết có thể được tính là một số thao tác cố định, không phụ thuộc số phần tử của mảng.

“Hằng” luôn gắn với biến đang xét. Nếu một thao tác phải sao chép toàn bộ đối tượng có độ dài \(n\), không thể gọi nó là hằng chỉ vì nó được viết bằng một dòng code hoặc một lời gọi hàm.

### 2.2. Logarit: tăng đầu vào nhiều lần mới thêm một lượng công việc nhỏ

Với cơ số cố định \(b>1\), hàm logarit có dạng:

\[
f(n)=\log_b n.
\]

Nó trả lời câu hỏi: phải nâng \(b\) lên số mũ bao nhiêu để được \(n\)? Chẳng hạn, \(\log_2 1024=10\).

Đặc điểm nhận diện:

\[
\log_b(bn)=\log_b n+1.
\]

Nhân kích thước đầu vào với \(b\) chỉ làm giá trị logarit tăng thêm \(1\). Chia đôi một không gian tìm kiếm sau mỗi bước thường dẫn tới số bước liên quan đến \(\log_2 n\).

Logarit tăng không bị chặn khi \(n\to\infty\), dù tăng rất chậm. Vì vậy, hàm logarit không phải hàm hằng.

### 2.3. Đa thức: số mũ cố định

Một đa thức bậc \(d\) có dạng:

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0,
\]

trong đó \(d\) là số nguyên không âm cố định và \(a_d\ne0\). Khi dùng để mô tả chi phí cho đầu vào lớn, ta thường xét hệ số cao nhất \(a_d>0\).

Ví dụ:

- \(7\): đa thức bậc \(0\), đồng thời là hàm hằng.
- \(3n+2\): đa thức bậc \(1\), tăng trưởng tuyến tính.
- \(n^2+4n+1\): đa thức bậc \(2\), tăng trưởng bậc hai.
- \(2n^3-n+5\): đa thức bậc \(3\).

Về mặt toán học, họ hằng nằm trong họ đa thức. Ta tách hằng thành một nhóm riêng vì sự khác biệt giữa “không tăng theo đầu vào” và “tăng theo đầu vào” rất hữu ích khi đọc thuật toán.

Các hàm \(n^{1/2}\) và \(n^{3/2}\) là hàm lũy thừa với số mũ cố định nhưng không phải đa thức theo định nghĩa dùng số mũ nguyên không âm ở trên. Trong trao đổi về độ phức tạp, “bị chặn bởi đa thức” còn có thể chỉ một hàm được chặn trên bởi \(Cn^k\) với \(C,k\) cố định; đó là một khái niệm rộng hơn việc bản thân biểu thức là một đa thức.

### 2.4. Hàm mũ: cơ số cố định, biến nằm ở số mũ

Hàm mũ tăng trưởng có dạng:

\[
f(n)=a^n,\qquad a>1\text{ cố định}.
\]

Ví dụ: \(2^n\), \(3^n\), \((1.1)^n\). Đặc điểm nhận diện:

\[
a^{n+1}=a\cdot a^n.
\]

Tăng kích thước đầu vào thêm \(1\) làm giá trị được nhân với một hệ số cố định lớn hơn \(1\).

Chẳng hạn, một tập có \(n\) phần tử có \(2^n\) tập con vì mỗi phần tử có hai trạng thái độc lập: được chọn hoặc không được chọn. Một thuật toán liệt kê đầy đủ mọi tập con phải xử lý số lượng kết quả dạng mũ, dù chi phí xử lý từng kết quả vẫn cần phân tích thêm.

**Phân biệt cốt lõi:** \(n^2\) có số mũ cố định, còn \(2^n\) có cơ số cố định. Hai biểu thức này thuộc hai họ tăng trưởng khác nhau.

## 3. Nhìn tăng trưởng qua các giá trị và tỉ số

### 3.1. Bảng giá trị

| \(n\) | \(1\) | \(\log_2 n\) | \(n\) | \(n\log_2 n\) | \(n^2\) | \(2^n\) |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 1 | 1 | 2 | 2 | 4 | 4 |
| 4 | 1 | 2 | 4 | 8 | 16 | 16 |
| 8 | 1 | 3 | 8 | 24 | 64 | 256 |
| 16 | 1 | 4 | 16 | 64 | 256 | 65 536 |
| 32 | 1 | 5 | 32 | 160 | 1 024 | 4 294 967 296 |

Bảng giúp hình dung sự khác biệt. Tuy nhiên, hữu hạn điểm dữ liệu không chứng minh được phát biểu về mọi \(n\) đủ lớn. Một hệ số lớn hoặc một số mũ đa thức lớn có thể che khuất xu hướng trong một khoảng dài.

Hàm \(n\log n\) không phải đa thức theo định nghĩa trên, nhưng xuất hiện thường xuyên trong thuật toán. Nó tăng nhanh hơn tuyến tính và chậm hơn \(n^{1+\varepsilon}\) với mọi \(\varepsilon>0\) cố định.

### 3.2. Khi gấp đôi đầu vào

Một cách hữu ích là xem \(f(2n)\) liên hệ với \(f(n)\) thế nào:

| Họ hàm | Giá trị ở \(2n\) | Tác động của việc gấp đôi \(n\) |
|---|---|---|
| \(c\) | \(c\) | Không đổi |
| \(\log_2 n\) | \(\log_2 n+1\) | Tăng thêm \(1\) |
| \(n\) | \(2n\) | Gấp \(2\) |
| \(n^2\) | \(4n^2\) | Gấp \(4\) |
| \(n^d\) | \(2^dn^d\) | Gấp \(2^d\), với \(d\) cố định |
| \(a^n\) | \(a^{2n}=(a^n)^2\) | Giá trị cũ được bình phương |

Đối với hàm mũ, tỉ số khi gấp đôi đầu vào là:

\[
\frac{a^{2n}}{a^n}=a^n.
\]

Hệ số tăng này tiếp tục lớn theo \(n\), khác với hệ số cố định \(2^d\) của \(n^d\).

Với \(n\log_2 n\) và \(n>1\):

\[
\frac{(2n)\log_2(2n)}{n\log_2 n}
=2+\frac{2}{\log_2 n}.
\]

Tỉ số lớn hơn \(2\) và tiến về \(2\) khi \(n\) tăng. Vì vậy, nếu chỉ đo ở một vài kích thước, việc phân biệt tuyến tính với \(n\log n\) có thể khó hơn phân biệt tuyến tính với bậc hai.

## 4. Một ngôn ngữ chính xác để so sánh

### 4.1. Nhỏ hơn ở một điểm và nhỏ hơn từ một ngưỡng

Phát biểu \(f(100)<g(100)\) chỉ nói về một đầu vào. Phát biểu:

\[
\exists n_0\ \forall n\ge n_0:\ f(n)<g(n)
\]

nói rằng từ một ngưỡng \(n_0\) trở đi, \(f\) luôn nhỏ hơn \(g\). Thứ tự của các lượng từ có ý nghĩa: cần một ngưỡng dùng chung cho tất cả đầu vào đủ lớn.

Ngay cả việc \(f(n)<g(n)\) từ một ngưỡng vẫn chưa chắc có nghĩa \(f\) tăng chậm hơn theo một lớp khác biệt. Ví dụ, \(n<2n\) với mọi \(n>0\), nhưng tỉ số \(n/(2n)=1/2\) không đổi; hai hàm có cùng dạng tăng trưởng tuyến tính.

### 4.2. Dùng giới hạn của tỉ số

Với các hàm dương khi \(n\) đủ lớn, xét:

\[
\frac{f(n)}{g(n)}.
\]

- Nếu tỉ số tiến về \(0\), \(f\) tăng chậm hơn \(g\) theo nghĩa tỉ lệ của nó so với \(g\) trở nên nhỏ tùy ý.
- Nếu tỉ số tiến về một hằng số \(L\) thỏa \(0<L<\infty\), hai hàm có cùng lớp tăng trưởng tới hệ số hằng.
- Nếu tỉ số tiến về \(\infty\), \(f\) tăng nhanh hơn \(g\) theo nghĩa tỉ lệ của nó so với \(g\) lớn không bị chặn.

Ví dụ:

\[
\frac{3n^2+7n+1}{n^2}
=3+\frac7n+\frac1{n^2}\longrightarrow3.
\]

Do đó, các hạng bậc thấp không thay đổi lớp tăng trưởng bậc hai của biểu thức này.

Cách xét giới hạn không giải quyết mọi cặp hàm: tỉ số có thể dao động và không có giới hạn. Khi đó cần lập luận bằng các chặn trên, chặn dưới hoặc xét cấu trúc riêng của hàm.

### 4.3. Liên hệ với ký hiệu tiệm cận

Với \(f,g\) không âm khi \(n\) đủ lớn, hai ký hiệu thường gặp là:

\[
f(n)=O(g(n))
\]

nếu tồn tại \(C>0\) và \(n_0\) sao cho \(f(n)\le Cg(n)\) với mọi \(n\ge n_0\); và:

\[
f(n)=\Theta(g(n))
\]

nếu tồn tại \(c,C>0\) và \(n_0\) sao cho:

\[
cg(n)\le f(n)\le Cg(n)
\quad\text{với mọi }n\ge n_0.
\]

\(O\) cho một chặn trên tới hệ số hằng; \(\Theta\) xác định lớp tăng trưởng ở cả hai phía. Vì \(n\le n^2\) khi \(n\ge1\), ta có \(n=O(n^2)\), nhưng \(n\ne\Theta(n^2)\).

Khi \(f(n)/g(n)\to0\), ta còn viết \(f(n)=o(g(n))\), đọc là “ô nhỏ”. Đây là cách nói mạnh hơn việc chỉ có chặn trên \(O(g(n))\).

Các ký hiệu này mô tả quan hệ giữa hàm. Chúng không tự quyết định đang phân tích trường hợp tốt nhất, trung bình hay xấu nhất của thuật toán; phải xác định hàm chi phí trước.

## 5. Vì sao logarit chậm hơn đa thức, còn đa thức chậm hơn hàm mũ?

### 5.1. Logarit so với lũy thừa dương

Với \(b>1\) và \(p>0\) cố định:

\[
\lim_{n\to\infty}\frac{\log_b n}{n^p}=0.
\]

Vì vậy, không chỉ \(\log n\) chậm hơn \(n\) hay \(n^2\); nó còn chậm hơn \(n^{0.01}\), dù để quan sát rõ sự khác biệt có thể cần \(n\) rất lớn.

Một cách lý giải không cần đạo hàm là đặt \(k=\lfloor\log_2 n\rfloor\). Khi đó:

\[
2^k\le n<2^{k+1}.
\]

Do \(\log_b n=(\log_2 n)/\log_2 b\), suy ra:

\[
0\le\frac{\log_b n}{n^p}
\le\frac{k+1}{(\log_2 b)2^{pk}}.
\]

Khi \(k\) tăng, mẫu số tăng theo hàm mũ của \(k\), còn tử số tăng tuyến tính. Tỉ số ở vế phải tiến về \(0\), theo lập luận tỉ số ở phần tiếp theo. Do đó, biểu thức cần xét cũng tiến về \(0\).

### 5.2. Đa thức so với hàm mũ

Với \(a>1\) và \(p>0\) cố định, đặt:

\[
u_n=\frac{n^p}{a^n}.
\]

Tỉ số hai số hạng liên tiếp là:

\[
\frac{u_{n+1}}{u_n}
=\frac{(1+1/n)^p}{a}
\longrightarrow\frac1a<1.
\]

Chọn một số \(q\) thỏa \(1/a<q<1\). Từ một vị trí \(N\) đủ lớn trở đi, \(u_{n+1}/u_n\le q\), nên:

\[
u_{N+j}\le u_Nq^j.
\]

Vì \(q^j\to0\), ta có:

\[
\boxed{\lim_{n\to\infty}\frac{n^p}{a^n}=0.}
\]

Đây là một lập luận toán học về việc hàm mũ cuối cùng vượt mọi lũy thừa cố định. Nó cũng áp dụng cho một đa thức bất kỳ có hệ số cao nhất dương, vì đa thức đó có cùng lớp tăng trưởng với hạng bậc cao nhất.

### 5.3. Chuỗi thứ tự thường gặp

Với \(b>1\) và \(a>1\) cố định, ta có thứ tự tăng trưởng sau:

\[
1\prec\log_b n\prec\sqrt n\prec n
\prec n\log_b n\prec n^2\prec n^3\prec a^n.
\]

Trong dòng này, ký hiệu \(f\prec g\) có nghĩa \(f(n)/g(n)\to0\); đây là quy ước riêng dùng để đọc chuỗi so sánh trong bài, không phải dấu nhỏ hơn đúng cho mọi \(n\).

Chẳng hạn, để so sánh \(n\log n\) với \(n^2\), chỉ cần rút gọn:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0.
\]

Nếu nhân cả hai hàm với cùng một hàm dương, tỉ số không thay đổi. Nhờ vậy, nhiều phép so sánh phức tạp được đưa về một quan hệ cơ bản đã biết.

## 6. So sánh bên trong cùng một họ

### 6.1. Hệ số hằng không đổi lớp tăng trưởng

Với \(c>0\) cố định:

\[
\frac{cf(n)}{f(n)}=c.
\]

Do đó, \(n\), \(5n\) và \(10^6n\) đều tăng tuyến tính. Điều này không có nghĩa thời gian thực tế của chúng bằng nhau: hệ số một triệu có thể quyết định lựa chọn ở phạm vi dữ liệu đang dùng.

Tương tự, \(3n^2+100n+7=\Theta(n^2)\). Có thể chứng minh bằng chặn cụ thể: với \(n\ge1\),

\[
3n^2\le3n^2+100n+7\le110n^2.
\]

### 6.2. Các logarit cơ số cố định có cùng lớp tăng trưởng

Với \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Hệ số \(1/\log_b a\) là hằng số dương, nên \(\log_a n=\Theta(\log_b n)\). Vì thế, khi chỉ nói về lớp tăng trưởng, người ta thường viết \(\log n\) mà không ghi cơ số.

Khi đếm số lần chia đôi hay số bit cụ thể, phải giữ cơ số thích hợp. Ngoài ra, nếu cơ số phụ thuộc \(n\), nhận xét trên không còn áp dụng như một phép bỏ hệ số hằng: \(\log_n n=1\) với \(n>1\).

### 6.3. Bậc cao hơn quyết định thứ tự của các lũy thừa

Nếu \(0\le p<q\) là các hằng số:

\[
\frac{n^p}{n^q}=\frac1{n^{q-p}}\longrightarrow0.
\]

Vì vậy, \(n^2\) tăng chậm hơn \(n^3\), và mọi đa thức có bậc nhỏ hơn đều tăng chậm hơn đa thức có bậc lớn hơn nếu hệ số bậc cao nhất đều dương.

Nhưng số mũ phải cố định. Biểu thức \(n^n\) không phải đa thức theo \(n\), vì bậc của nó không phải một hằng số.

### 6.4. Cơ số khác nhau của hàm mũ không thể bỏ qua

Nếu \(1<a<b\), ta có:

\[
\frac{a^n}{b^n}=\left(\frac ab\right)^n\longrightarrow0.
\]

Do đó, \(2^n\) tăng chậm hơn \(3^n\), dù cả hai đều thuộc họ hàm mũ. Khác với đổi cơ số logarit, đổi cơ số hàm mũ không chỉ nhân một hệ số hằng.

Ngược lại, thêm một hằng số vào số mũ chỉ tạo hệ số:

\[
2^{n+5}=32\cdot2^n.
\]

Còn nhân số mũ với \(2\) thay đổi cơ số hiệu dụng:

\[
2^{2n}=4^n.
\]

Vì thế, \(2^{n+5}=\Theta(2^n)\), nhưng \(2^{2n}\) không thuộc \(\Theta(2^n)\).

## 7. Điểm giao và giới hạn của kết luận tiệm cận

Xét lại:

\[
T_A(n)=100n,\qquad T_B(n)=n^2.
\]

Giải phương trình \(100n=n^2\) với \(n>0\) cho \(n=100\). Vì vậy:

- \(1\le n<100\): \(T_B(n)<T_A(n)\).
- \(n=100\): hai chi phí bằng nhau.
- \(n>100\): \(T_A(n)<T_B(n)\).

Với các hàm phức tạp hơn, có thể phải dùng tính toán số hoặc các chặn để tìm ngưỡng; không phải lúc nào cũng có một điểm giao duy nhất.

Đặc biệt, phát biểu “hàm mũ tăng nhanh hơn đa thức” là phát biểu về mọi \(n\) đủ lớn khi các tham số đã cố định. Nó không cho một ngưỡng nhỏ dùng chung cho mọi đa thức và mọi cơ số \(a>1\). Hàm \((1.0001)^n\) vẫn tăng theo hàm mũ, nhưng thời điểm nó vượt \(n^{100}\) có thể nằm rất xa.

Khi chọn thuật toán thực tế, cần kết hợp hình dạng tăng trưởng với miền kích thước dự kiến, chi phí một thao tác, bộ nhớ và phép đo trên hệ thống đang dùng. Lớp tiệm cận giải thích khả năng mở rộng; nó không phải phép đo thời gian chạy hoàn chỉnh.

## 8. Từ cấu trúc công việc đến hàm tăng trưởng

### 8.1. Một thao tác cho mỗi phần tử

Giả sử thân vòng lặp có chi phí cố định:

```java
for (int i = 0; i < n; i++) {
    process(i);
}
```

Có \(n\) lần gọi `process`. Nếu mỗi lời gọi thật sự có chi phí hằng trong mô hình đang xét, tổng chi phí tăng tuyến tính.

Nếu `process(i)` lại quét \(n\) phần tử, chi phí cả chương trình sẽ khác. Hình thức một vòng lặp bên ngoài không đủ để xác định độ phức tạp nếu chưa biết chi phí bên trong.

### 8.2. Xử lý mọi cặp

```java
for (int i = 0; i < n; i++) {
    for (int j = 0; j < n; j++) {
        processPair(i, j);
    }
}
```

Có \(n^2\) cặp có thứ tự, kể cả các cặp có \(i=j\). Với chi phí thân cố định, tổng công việc là bậc hai.

Nếu chỉ xét \(0\le i<j<n\), số cặp là:

\[
\frac{n(n-1)}2=\frac12n^2-\frac12n.
\]

Số lượng cụ thể giảm gần một nửa so với \(n^2\), nhưng lớp tăng trưởng vẫn là bậc hai.

### 8.3. Chia đôi kích thước

```java
int size = n; // n >= 1
while (size > 1) {
    size /= 2;
    processLevel(size);
}
```

Vì đây là chia nguyên dương, số vòng là \(\lfloor\log_2 n\rfloor\). Nếu `processLevel` có chi phí hằng, tổng công việc tăng theo logarit.

Nếu ở mỗi vòng, `processLevel(size)` xử lý `size` phần tử, tổng công việc lại liên quan đến:

\[
\left\lfloor\frac n2\right\rfloor+
\left\lfloor\frac n4\right\rfloor+\cdots.
\]

Tổng này nhỏ hơn \(n\), và với \(n\ge2\), hạng đầu đã ít nhất \(n/3\). Vì vậy, tổng có lớp tuyến tính, dù số vòng là logarit. Đây là ví dụ quan trọng về việc **đếm số vòng** khác với **cộng chi phí các vòng**.

### 8.4. Một phần việc logarit cho mỗi phần tử

Giả sử xử lý \(n\) phần tử, và mỗi phần tử cần một quy trình có chi phí \(\Theta(\log n)\), với các hằng số chặn dùng chung cho mọi phần tử. Khi đó tổng là:

\[
\Theta(n\log n).
\]

Ví dụ toán học đơn giản là bảng có \(n\) hàng, mỗi hàng chứa \(\lceil\log_2 n\rceil\) ô cần xử lý. Với \(n\ge2\), số ô có cùng lớp tăng trưởng với \(n\log n\).

### 8.5. Hai lựa chọn độc lập tại mỗi vị trí

Một chuỗi \(n\) vị trí, mỗi vị trí chọn \(0\) hoặc \(1\), có \(2^n\) cấu hình. Nếu tạo và ghi đủ \(n\) bit cho mỗi cấu hình, số bit phải ghi là \(n2^n\), không chỉ \(2^n\).

Cả hai biểu thức đều phản ánh một thành phần hàm mũ và đều lớn hơn mọi đa thức khi \(n\) đủ lớn. Tuy nhiên, chúng không cùng lớp \(\Theta\), vì:

\[
\frac{n2^n}{2^n}=n\longrightarrow\infty.
\]

Nếu chỉ **đếm** số cấu hình, ta không bắt buộc phải liệt kê chúng. Kích thước không gian lựa chọn không tự chứng minh mọi thuật toán giải một nhiệm vụ liên quan đều phải duyệt toàn bộ không gian đó.

## 9. Chọn đúng biến và mô hình chi phí

### 9.1. Giá trị của một số khác độ dài biểu diễn

Cho số nguyên dương \(N\), số bit của biểu diễn nhị phân không có số \(0\) thừa ở đầu là:

\[
b=\lfloor\log_2 N\rfloor+1.
\]

Tương đương:

\[
2^{b-1}\le N<2^b.
\]

Nếu một thuật toán lặp \(N\) lần, chi phí tuyến tính theo **giá trị** \(N\). Nhưng nếu đầu vào là biểu diễn nhị phân của \(N\), thì độ dài đầu vào là \(b\), và số vòng này có thể tăng theo hàm mũ của \(b\).

Ví dụ, một số có khoảng \(100\) bit có thể mang giá trị gần \(2^{100}\). “Lặp tới giá trị của đầu vào” và “duyệt các bit của đầu vào” là hai mô hình hoàn toàn khác nhau.

### 9.2. Một phép toán số học có luôn là hằng không?

Trong mô hình đơn giản, ta có thể tính một phép cộng hoặc phép nhân trên từ máy có kích thước cố định là một thao tác. Với số nguyên lớn, số bit tăng theo dữ liệu; cộng hay nhân hai số dài không thể mặc định có cùng chi phí với thao tác trên số nhỏ.

Do đó, khi nói “thuật toán thực hiện \(\log n\) phép nhân”, ta đang mô tả **số phép nhân**. Muốn suy ra thời gian trên bit, phải biết kích thước các toán hạng và chi phí của từng phép nhân.

### 9.3. Kết quả đầu ra cũng tạo ra công việc

Nếu phải xuất tường minh \(2^n\) đối tượng, chỉ riêng việc xuất ít nhất một ký hiệu cho mỗi đối tượng đã cần số thao tác ít nhất tỉ lệ với \(2^n\) trong mô hình xuất tuần tự. Nếu mỗi đối tượng dài \(n\), chi phí ghi có thể là \(n2^n\).

Nhận xét này giúp kiểm tra kỳ vọng: không thể xuất một lượng dữ liệu khổng lồ bằng số thao tác nhỏ hơn chính độ dài đầu ra trong cùng mô hình. Ngược lại, một biểu diễn nén hoặc một công thức đếm có thể ngắn hơn rất nhiều vì đầu ra của nhiệm vụ đã thay đổi.

## 10. Quy trình so sánh hai biểu thức

Khi gặp hai hàm chi phí mới, có thể làm theo các bước sau:

1. **Chốt biến đầu vào và miền xét.** \(n\) là số phần tử, số bit hay một giá trị số? Hàm có dương khi \(n\) lớn không?
2. **Xác định tham số cố định.** Số mũ, cơ số và hệ số có phụ thuộc \(n\) không?
3. **Rút gọn từng biểu thức.** Với đa thức, xét hạng bậc cao nhất; với logarit, đổi về cùng cơ số nếu cần.
4. **Lập tỉ số.** Tìm giới hạn hoặc các chặn của \(f(n)/g(n)\).
5. **Phát biểu đúng mức kết luận.** Nói rõ nhỏ hơn ở một khoảng, cùng lớp \(\Theta\), hay tăng chậm hơn theo tỉ số tiến về \(0\).
6. **Quay lại phạm vi thực tế.** Nếu cần chọn cách triển khai, xem thêm điểm giao, chi phí thao tác và kích thước dữ liệu dự kiến.

Ví dụ, so sánh \(f(n)=7n\log_2 n+20n\) với \(g(n)=n^{3/2}\):

\[
\frac{f(n)}{g(n)}
=7\frac{\log_2 n}{\sqrt n}+\frac{20}{\sqrt n}
\longrightarrow0.
\]

Do đó, \(f\) tăng chậm hơn \(g\), dù một vài giá trị nhỏ chưa chắc phản ánh thứ tự này.

Ví dụ khác, so sánh \(n^4\) với \(1.5^n\): quan hệ đa thức–hàm mũ cho:

\[
\frac{n^4}{1.5^n}\longrightarrow0.
\]

Không cần dùng vài hàng số liệu để đoán xu hướng, cũng không cần tìm chính xác điểm giao để xác định thứ tự tiệm cận.

## 11. Bài tập tự kiểm tra có lời giải

### Bài 1: Xếp thứ tự các hàm

Xếp \(1000\), \(\log_2 n\), \(n\), \(n\log_2 n\), \(0.001n^2\), \(2^n\) theo tốc độ tăng trưởng từ chậm đến nhanh.

**Lời giải:** Thứ tự đúng khi so sánh tiệm cận là:

\[
1000\prec\log_2 n\prec n\prec n\log_2 n
\prec0.001n^2\prec2^n.
\]

Các hệ số dương cố định không thay đổi thứ tự giữa các lớp này. Tuy nhiên, hàm hằng \(1000\) có thể lớn hơn nhiều hàm khác ở các đầu vào nhỏ.

### Bài 2: Cùng lớp hay chỉ cùng họ?

Hai hàm \(2^n\) và \(3^n\) có cùng lớp tăng trưởng tới hệ số hằng không?

**Lời giải:** Không. Cả hai thuộc họ hàm mũ, nhưng:

\[
\frac{2^n}{3^n}=\left(\frac23\right)^n\to0.
\]

Chúng không cùng lớp \(\Theta\).

### Bài 3: Tìm điểm giao

So sánh \(T_A(n)=20n\) và \(T_B(n)=n^2\) với \(n\) nguyên dương.

**Lời giải:** Hai hàm bằng nhau tại \(n=20\). Khi \(1\le n<20\), \(T_B<T_A\); khi \(n>20\), \(T_A<T_B\). Về tăng trưởng, tuyến tính chậm hơn bậc hai.

### Bài 4: Rút gọn tỉ số

So sánh \(f(n)=8n^3+2n^2+9\) và \(g(n)=n^3\).

**Lời giải:**

\[
\frac{f(n)}{g(n)}=8+\frac2n+\frac9{n^3}\to8.
\]

Vì giới hạn là hằng số dương hữu hạn, \(f(n)=\Theta(n^3)\).

### Bài 5: Đếm công việc trong vòng lặp chia đôi

Một vòng lặp có các quy mô công việc \(n,n/2,n/4,\ldots,1\), giả sử \(n=2^k\). Tổng công việc là logarit hay tuyến tính?

**Lời giải:** Có \(k+1=\log_2 n+1\) mức, nhưng tổng là:

\[
n+\frac n2+\cdots+1=2n-1.
\]

Vì vậy, tổng công việc tuyến tính theo \(n\). Số mức logarit không đồng nghĩa tổng chi phí logarit.

### Bài 6: Kiểm tra cách dùng ký hiệu \(O\)

Một hàm chi phí có giá trị chính xác \(T(n)=5n+2\). Phát biểu \(T(n)=O(n^2)\) có sai không? Có xác định chặt lớp tăng trưởng không?

**Lời giải:** Phát biểu đó đúng vì chặn bậc hai là một chặn trên hợp lệ khi \(n\) đủ lớn. Nó chưa xác định chặt lớp tăng trưởng. Ta có kết luận mạnh và sát hơn là \(T(n)=\Theta(n)\).

### Bài 7: Chọn kích thước đầu vào

Một chương trình nhận số nguyên dương \(N\) dưới dạng nhị phân rồi thực hiện \(N\) vòng. Có thể kết luận nó tuyến tính theo độ dài đầu vào không?

**Lời giải:** Không. Với độ dài đầu vào \(b\), ta có \(2^{b-1}\le N<2^b\). Số vòng là tuyến tính theo giá trị \(N\), nhưng tăng theo hàm mũ của \(b\).

## 12. Điều cần giữ lại khi đọc một phân tích thuật toán

So sánh tăng trưởng cần bắt đầu từ một hàm chi phí được xác định rõ. Hãy kiểm tra biến đầu vào, chi phí của mỗi thao tác và những tham số nào thực sự cố định. Sau đó, dùng tỉ số, giới hạn hoặc các chặn để phân biệt các lớp hàm.

Với các tham số cố định phù hợp, thứ tự cơ bản là: hằng, logarit, lũy thừa dương, rồi hàm mũ tăng trưởng. Thứ tự này nói về hành vi khi đầu vào đủ lớn. Để ra quyết định trên dữ liệu cụ thể, cần giữ thêm thông tin về hệ số, ngưỡng đổi thứ tự và tài nguyên mà chương trình thực sự sử dụng.