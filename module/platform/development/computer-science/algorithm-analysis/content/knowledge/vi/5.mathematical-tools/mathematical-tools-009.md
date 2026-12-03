# Đánh giá tổng bằng chặn trên, chặn dưới và tích phân

Phân tích thời gian của thuật toán thường dẫn đến một tổng có số hạng phụ thuộc vào chỉ số vòng lặp. Ví dụ, nếu vòng lặp thứ \(i\) thực hiện \(i\) thao tác, tổng số thao tác là \(1+2+\cdots+n\). Nếu chi phí kỳ vọng ở bước \(i\) tỷ lệ với \(1/i\), ta gặp tổng điều hòa \(1+\frac12+\cdots+\frac1n\).

Để xác định tốc độ tăng của những tổng như vậy, ta có thể so sánh chúng với các hàm quen thuộc, tìm chặn trên và chặn dưới, hoặc dùng tích phân để ước lượng diện tích dưới đồ thị. Phương pháp này biến một phép đếm rời rạc thành bài toán giải tích dễ xử lý hơn.

Bài học trình bày cách đánh giá tổng bằng bất đẳng thức, phép so sánh và tích phân; áp dụng cho các tổng chuẩn; sau đó dùng kết quả để phân tích vòng lặp lồng nhau và các thuật toán có số bước thay đổi theo từng vòng.

## 1. Vì sao phải đánh giá tổng?

Khi đếm thao tác, một vòng lặp đơn giản thường tạo ra tổng:

\[
T(n)=\sum_{i=1}^{n} a_i,
\]

trong đó \(a_i\) là số thao tác ở bước thứ \(i\).

Một số ví dụ:

- Vòng lặp thứ \(i\) làm \(i\) thao tác: \(T(n)=\sum_{i=1}^{n}i\).
- Vòng lặp thứ \(i\) làm \(i^2\) thao tác: \(T(n)=\sum_{i=1}^{n}i^2\).
- Chi phí kỳ vọng ở bước thứ \(i\) tỷ lệ với \(1/i\): \(T(n)=\sum_{i=1}^{n}1/i\).
- Một thuật toán gọi đệ quy hoặc xử lý theo từng mức có thể tạo tổng chi phí của các mức: \(T(n)=\sum_{j=0}^{\log n} C_j\).

Ta thường không cần tìm công thức chính xác cho \(T(n)\). Mục tiêu là xác định tốc độ tăng tiệm cận, chẳng hạn \(\Theta(n)\), \(\Theta(n\log n)\) hoặc \(\Theta(n^2)\).

Để kết luận \(\Theta(g(n))\), cần chứng minh cả hai phía:

\[
c_1 g(n) \leq T(n) \leq c_2 g(n)
\]

với các hằng số dương \(c_1,c_2\) và mọi \(n\) đủ lớn.

- Bất đẳng thức phía trên cho chặn trên \(O(g(n))\).
- Bất đẳng thức phía dưới cho chặn dưới \(\Omega(g(n))\).
- Khi có cả hai, ta có chặn chặt \(\Theta(g(n))\).

Chỉ chứng minh một phía thì chưa đủ để kết luận \(\Theta\).

## 2. So sánh từng số hạng

Một cách trực tiếp để đánh giá tổng là so sánh từng số hạng với một dãy đơn giản hơn.

Giả sử \(a_i\) và \(b_i\) không âm. Nếu tồn tại các hằng số dương \(c,C\) sao cho:

\[
c b_i \leq a_i \leq C b_i
\]

với mọi \(i\) đủ lớn, thì cộng các bất đẳng thức từ một chỉ số cố định đến \(n\) cho ta:

\[
c\sum b_i \leq \sum a_i \leq C\sum b_i.
\]

Vì vậy, hai tổng có cùng bậc tăng:

\[
\sum_{i=1}^{n}a_i = \Theta\left(\sum_{i=1}^{n}b_i\right).
\]

Đây là phép so sánh theo từng số hạng. Nó hữu ích khi biểu thức phức tạp có thể được chặn bởi một biểu thức chuẩn.

### 2.1. Ví dụ: bỏ qua phần nhỏ hơn

Xét:

\[
T(n)=\sum_{i=1}^{n}(3i+7).
\]

Với \(i\geq1\), ta có:

\[
3i \leq 3i+7 \leq 10i.
\]

Do đó:

\[
3\sum_{i=1}^{n}i
\leq T(n)
\leq 10\sum_{i=1}^{n}i.
\]

Vì tổng \(1+2+\cdots+n\) có bậc \(\Theta(n^2)\), suy ra:

\[
T(n)=\Theta(n^2).
\]

Ta không cần tính chính xác mọi hạng tử để biết bậc tăng.

### 2.2. Chặn bằng số hạng lớn nhất

Nếu \(a_i\geq0\), luôn có:

\[
\max_{1\leq i\leq n}a_i
\leq
\sum_{i=1}^{n}a_i
\leq
n\max_{1\leq i\leq n}a_i.
\]

Đây là một chặn tổng quát, nhưng đôi khi còn lỏng. Chẳng hạn, nếu \(a_i=i\), chặn trên cho \(O(n^2)\) và chặn dưới cho \(\Omega(n)\); hai phía chưa khớp để kết luận \(\Theta\). Khi đó, cần khai thác cấu trúc của tổng hoặc dùng tích phân.

### 2.3. Chia tổng thành các đoạn

Có thể chia tổng thành những khoảng chỉ số để tìm chặn dễ hơn. Ví dụ:

\[
\sum_{i=1}^{n}a_i
=
\sum_{i=1}^{\lfloor n/2\rfloor}a_i
+
\sum_{i=\lfloor n/2\rfloor+1}^{n}a_i.
\]

Nếu số hạng ở nửa sau có cùng bậc và có ít nhất \(n/2\) số hạng, riêng nửa sau có thể cung cấp một chặn dưới hữu ích.

Cách chia đoạn thường hiệu quả với các tổng mà số hạng tăng hoặc giảm đều theo chỉ số.

## 3. So sánh tổng với tích phân

Tích phân xác định có thể được hiểu như giới hạn của tổng diện tích các hình chữ nhật. Ý tưởng này cho phép ước lượng tổng rời rạc bằng diện tích dưới đồ thị của một hàm.

Xét hàm \(f(x)\) không âm và đơn điệu. Ta dùng chiều cao hình chữ nhật tại đầu trái hoặc đầu phải để đặt diện tích tích phân dưới hoặc trên tổng.

### 3.1. Hàm không tăng

Giả sử \(f(x)\) không âm và không tăng trên \([1,n+1]\). Với mỗi \(k=1,\ldots,n\):

- Trên đoạn \([k,k+1]\), ta có \(f(x)\leq f(k)\).
- Với \(k=2,\ldots,n\), trên đoạn \([k-1,k]\), ta có \(f(x)\geq f(k)\).

Cộng diện tích các đoạn thích hợp, ta được:

\[
\boxed{
\int_{1}^{n+1}f(x)\,dx
\leq
\sum_{k=1}^{n}f(k)
\leq
f(1)+\int_{1}^{n}f(x)\,dx
}
\]

Công thức này áp dụng cho các hàm dương giảm như \(1/x\) hoặc \(1/x^p\) với \(p>0\).

### 3.2. Hàm không giảm

Giả sử \(f(x)\) không âm và không giảm trên \([1,n+1]\). Ta có:

- Với \(k=2,\ldots,n\), trên đoạn \([k-1,k]\), \(f(x)\leq f(k)\).
- Với \(k=1,\ldots,n\), trên đoạn \([k,k+1]\), \(f(x)\geq f(k)\).

Cộng các bất đẳng thức tích phân tương ứng, suy ra:

\[
\boxed{
\int_{1}^{n}f(x)\,dx
\leq
\sum_{k=1}^{n}f(k)
\leq
\int_{1}^{n+1}f(x)\,dx
}
\]

Công thức này hữu ích với các hàm tăng như \(x\), \(x^2\), \(x^p\) với \(p>0\), hoặc \(\log x\) trên miền \(x\geq1\).

### 3.3. Hình dung bằng hình chữ nhật

Trên mỗi khoảng đơn vị, ta dựng một hình chữ nhật có chiều rộng 1 và chiều cao bằng giá trị hàm tại một đầu mút. Cần phân biệt hình chữ nhật nằm trên hay dưới đồ thị, vì điều đó quyết định chiều bất đẳng thức:

- Với hàm giảm, trên \([k,k+1]\), hình chữ nhật lấy chiều cao ở đầu trái \(f(k)\) nằm trên đồ thị. Vì thế \(\int_k^{k+1}f(x)\,dx\leq f(k)\), tạo chặn dưới cho tổng. Trên \([k-1,k]\), hình chữ nhật lấy chiều cao ở đầu phải \(f(k)\) nằm dưới đồ thị; cộng các khoảng này và tách riêng \(f(1)\) sẽ tạo chặn trên.
- Với hàm tăng, trên \([k-1,k]\), hình chữ nhật lấy chiều cao ở đầu phải \(f(k)\) nằm trên đồ thị, nên tích phân không vượt quá tổng. Trên \([k,k+1]\), hình chữ nhật lấy chiều cao ở đầu trái \(f(k)\) nằm dưới đồ thị, nên tổng không vượt quá tích phân trên các khoảng đó.

Cách nhìn bằng diện tích giải thích vì sao hàm tăng và hàm giảm dùng các cận tích phân khác nhau.

## 4. Đánh giá các tổng chuẩn

Nhiều tổng xuất hiện lặp lại trong phân tích thuật toán. Ghi nhớ bậc tăng của chúng giúp giải nhanh các bài toán đếm.

### 4.1. Tổng các số nguyên liên tiếp

Xét:

\[
S(n)=\sum_{k=1}^{n}k.
\]

Ta có công thức chính xác:

\[
S(n)=\frac{n(n+1)}{2}.
\]

Do đó:

\[
S(n)=\Theta(n^2).
\]

Có thể dùng tích phân để tìm cùng bậc. Vì \(f(x)=x\) không giảm:

\[
\int_1^n x\,dx
\leq
\sum_{k=1}^{n}k
\leq
\int_1^{n+1}x\,dx.
\]

Hai tích phân đều có bậc \(n^2\), nên tổng là \(\Theta(n^2)\).

### 4.2. Tổng bình phương

Xét:

\[
S(n)=\sum_{k=1}^{n}k^2.
\]

Hàm \(f(x)=x^2\) không giảm trên miền không âm. Dùng so sánh tích phân:

\[
\int_1^n x^2\,dx
\leq
S(n)
\leq
\int_1^{n+1}x^2\,dx.
\]

Ta có:

\[
\int x^2\,dx=\frac{x^3}{3}.
\]

Vì vậy, hai cận đều có bậc \(n^3\), suy ra:

\[
\boxed{\sum_{k=1}^{n}k^2=\Theta(n^3)}.
\]

Công thức chính xác là \(n(n+1)(2n+1)/6\), nhưng khi phân tích tiệm cận, chỉ cần bậc \(n^3\).

Tổng quát, với \(p\geq0\) cố định:

\[
\boxed{\sum_{k=1}^{n}k^p=\Theta(n^{p+1})}.
\]

### 4.3. Tổng điều hòa

Tổng điều hòa là:

\[
H_n=\sum_{k=1}^{n}\frac1k.
\]

Hàm \(f(x)=1/x\) không tăng và dương trên \([1,\infty)\). Áp dụng chặn tích phân:

\[
\int_1^{n+1}\frac{1}{x}\,dx
\leq H_n
\leq
1+\int_1^n\frac{1}{x}\,dx.
\]

Vì nguyên hàm của \(1/x\) là \(\ln x\), ta được:

\[
\ln(n+1)\leq H_n\leq1+\ln n.
\]

Hai cận đều có bậc \(\log n\), do đó:

\[
\boxed{H_n=\Theta(\log n)}.
\]

Cơ số logarit không ảnh hưởng đến bậc tiệm cận vì các cơ số khác nhau chỉ tạo ra một hệ số hằng số.

### 4.4. Tổng nghịch đảo lũy thừa

Xét tổng:

\[
S_p(n)=\sum_{k=1}^{n}\frac{1}{k^p},
\qquad p>0.
\]

Hàm \(f(x)=x^{-p}\) không tăng và dương. Ta xét ba trường hợp.

**Trường hợp \(0<p<1\):**

\[
\int_1^n x^{-p}\,dx
=
\frac{n^{1-p}-1}{1-p}.
\]

Tích phân có bậc \(n^{1-p}\), và chặn tích phân cho cùng bậc:

\[
S_p(n)=\Theta(n^{1-p}).
\]

**Trường hợp \(p=1\):**

\[
S_1(n)=H_n=\Theta(\log n).
\]

**Trường hợp \(p>1\):**

\[
\int_1^\infty x^{-p}\,dx=\frac{1}{p-1}
\]

là hữu hạn. Mọi tổng riêng phần \(S_p(n)\) đều ít nhất bằng 1 và bị chặn trên bởi một hằng số:

\[
1\leq S_p(n)
\leq 1+\frac{1}{p-1}.
\]

Do đó:

\[
S_p(n)=\Theta(1).
\]

Bảng tổng hợp:

| Giá trị \(p\) | Bậc của \(\sum_{k=1}^{n}1/k^p\) | Tính chất khi \(n\to\infty\) |
|---|---:|---|
| \(0<p<1\) | \(\Theta(n^{1-p})\) | Tăng không bị chặn |
| \(p=1\) | \(\Theta(\log n)\) | Tăng không bị chặn |
| \(p>1\) | \(\Theta(1)\) | Hội tụ đến giới hạn hữu hạn |

Kết quả này giúp nhận biết khi nào một tổng các chi phí nhỏ vẫn tích lũy thành chi phí tăng theo \(n\), và khi nào tổng chi phí bị chặn.

### 4.5. Tổng cấp số nhân

Xét:

\[
G_n=\sum_{k=0}^{n}r^k.
\]

Với \(r\neq1\), công thức tổng là:

\[
G_n=\frac{r^{n+1}-1}{r-1}.
\]

Ta có ba trường hợp thường dùng:

- Nếu \(0<r<1\), tổng bị chặn trên bởi \(1/(1-r)\), nên \(G_n=\Theta(1)\).
- Nếu \(r=1\), có \(n+1\) số hạng bằng 1, nên \(G_n=\Theta(n)\).
- Nếu \(r>1\), số hạng cuối chi phối tổng, nên \(G_n=\Theta(r^n)\).

Tổng cấp số nhân thường xuất hiện khi kích thước công việc tăng hoặc giảm theo một tỷ lệ cố định qua từng mức.

### 4.6. Tổng logarit

Xét:

\[
L_n=\sum_{k=1}^{n}\log k.
\]

Hàm \(\log x\) không giảm trên \(x\geq1\). So sánh với tích phân:

\[
\int_1^n\log x\,dx
\leq L_n
\leq
\int_1^{n+1}\log x\,dx.
\]

Vì:

\[
\int\log x\,dx=x\log x-x,
\]

hai cận đều có bậc \(n\log n\). Suy ra:

\[
\boxed{\sum_{k=1}^{n}\log k=\Theta(n\log n)}.
\]

Tổng này cũng chính là \(\log(n!)\), nếu dùng cùng cơ số logarit.

## 5. Bảng nhận diện nhanh các tổng

| Tổng | Bậc tiệm cận |
|---|---:|
| \(\sum_{k=1}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{k=1}^{n}k\) | \(\Theta(n^2)\) |
| \(\sum_{k=1}^{n}k^p\), \(p\geq0\) cố định | \(\Theta(n^{p+1})\) |
| \(\sum_{k=1}^{n}1/k\) | \(\Theta(\log n)\) |
| \(\sum_{k=1}^{n}1/k^p\), \(0<p<1\) | \(\Theta(n^{1-p})\) |
| \(\sum_{k=1}^{n}1/k^p\), \(p>1\) | \(\Theta(1)\) |
| \(\sum_{k=0}^{n}r^k\), \(0<r<1\) | \(\Theta(1)\) |
| \(\sum_{k=0}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{k=0}^{n}r^k\), \(r>1\) | \(\Theta(r^n)\) |
| \(\sum_{k=1}^{n}\log k\) | \(\Theta(n\log n)\) |

Bảng này là công cụ nhận diện. Khi áp dụng, cần kiểm tra chỉ số bắt đầu, số hạng cuối và giả định về tham số. Thay đổi một số hữu hạn số hạng đầu thường không làm đổi bậc tiệm cận.

## 6. Ứng dụng vào vòng lặp lồng nhau

Đếm vòng lặp lồng nhau thường dẫn đến một tổng mà giới hạn vòng trong phụ thuộc vào chỉ số vòng ngoài. Ta không nên mặc định mọi vòng lặp lồng nhau đều tạo \(n^2\) thao tác; phải viết tổng chính xác trước.

### 6.1. Vòng trong chạy từ 1 đến i

~~~text
for i = 1 to n:
    for j = 1 to i:
        doConstantWork()
~~~

Ở vòng ngoài thứ \(i\), vòng trong chạy \(i\) lần. Tổng số thao tác là:

\[
T(n)=\sum_{i=1}^{n}i.
\]

Do đó:

\[
T(n)=\Theta(n^2).
\]

### 6.2. Vòng trong chạy từ i đến n

~~~text
for i = 1 to n:
    for j = i to n:
        doConstantWork()
~~~

Ở vòng ngoài thứ \(i\), số lần lặp là \(n-i+1\). Tổng:

\[
T(n)=\sum_{i=1}^{n}(n-i+1).
\]

Đổi biến \(k=n-i+1\), tổng trở thành:

\[
T(n)=\sum_{k=1}^{n}k=\Theta(n^2).
\]

Hai vòng lặp có giới hạn khác nhau nhưng cùng bậc thời gian.

### 6.3. Vòng trong chạy n/i lần

~~~text
for i = 1 to n:
    for j = 1 to floor(n / i):
        doConstantWork()
~~~

Số thao tác là:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor.
\]

Với \(x\geq1\), ta có \(x/2\leq\lfloor x\rfloor\leq x\). Vì \(n/i\geq1\) trong miền đang xét:

\[
\frac{n}{2i}
\leq
\left\lfloor\frac{n}{i}\right\rfloor
\leq
\frac{n}{i}.
\]

Cộng theo \(i\):

\[
\frac{n}{2}H_n
\leq T(n)\leq nH_n.
\]

Mà \(H_n=\Theta(\log n)\), nên:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Đây là ví dụ cho thấy một vòng lặp lồng nhau có thể tạo ra \(n\log n\), thay vì \(n^2\).

### 6.4. Vòng trong tăng gấp đôi

~~~text
for i = 1 to n:
    j = 1
    while j <= n:
        doConstantWork()
        j = 2 * j
~~~

Với mỗi giá trị \(i\), biến \(j\) nhận các giá trị \(1,2,4,8,\ldots\) cho đến khi vượt \(n\). Số lần lặp vòng trong là \(\lfloor\log_2 n\rfloor+1\), tức \(\Theta(\log n)\).

Vòng ngoài chạy \(n\) lần, nên:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log n)
=\Theta(n\log n).
\]

Ở đây, mỗi số hạng trong tổng giống nhau. Không cần tích phân; chỉ cần nhân số lần lặp với chi phí mỗi lần.

## 7. Dùng tích phân khi tổng chưa có công thức quen thuộc

Không phải tổng nào cũng thuộc danh sách chuẩn. Phương pháp tích phân đặc biệt hữu ích khi số hạng là một hàm đơn điệu và có nguyên hàm dễ tính.

### 7.1. Ví dụ: tổng căn bậc hai

Xét:

\[
S(n)=\sum_{k=1}^{n}\sqrt{k}.
\]

Hàm \(f(x)=\sqrt{x}\) không giảm. Vì thế:

\[
\int_1^n\sqrt{x}\,dx
\leq S(n)
\leq \int_1^{n+1}\sqrt{x}\,dx.
\]

Ta có:

\[
\int\sqrt{x}\,dx=\frac{2}{3}x^{3/2}.
\]

Hai cận có bậc \(n^{3/2}\), suy ra:

\[
S(n)=\Theta(n^{3/2}).
\]

### 7.2. Ví dụ: tổng nghịch đảo căn bậc hai

Xét:

\[
S(n)=\sum_{k=1}^{n}\frac{1}{\sqrt{k}}.
\]

Hàm \(f(x)=x^{-1/2}\) không tăng và dương. Ta dùng chặn tích phân:

\[
\int_1^{n+1}x^{-1/2}\,dx
\leq S(n)
\leq
1+\int_1^n x^{-1/2}\,dx.
\]

Vì nguyên hàm là \(2\sqrt{x}\), hai phía có bậc \(\sqrt n\). Do đó:

\[
S(n)=\Theta(\sqrt n).
\]

### 7.3. Ví dụ: tổng có số hạng logarit trên k

Xét:

\[
S(n)=\sum_{k=2}^{n}\frac{\log k}{k}.
\]

Hàm \(f(x)=\log x/x\) không giảm trên \((0,e)\), đạt cực đại tại \(e\), rồi giảm khi \(x>e\). Ta chỉ cần xét đoạn \(x\geq3\), nơi hàm giảm. Bỏ qua một số hữu hạn số hạng đầu không làm thay đổi bậc tiệm cận.

Khi \(x\geq3\), dùng so sánh tích phân:

\[
\int_3^{n+1}\frac{\log x}{x}\,dx
\leq
\sum_{k=3}^{n}\frac{\log k}{k}
\leq
\frac{\log 3}{3}+\int_3^n\frac{\log x}{x}\,dx.
\]

Vì:

\[
\int\frac{\log x}{x}\,dx
=\frac{(\log x)^2}{2},
\]

ta suy ra:

\[
S(n)=\Theta((\log n)^2).
\]

Ví dụ này cho thấy một tổng có thể có bậc thấp hơn \(n\) đáng kể dù mỗi số hạng đều dương.

## 8. Cách xử lý số hạng có phần nguyên và cận không nguyên

Trong mã giả, giới hạn vòng lặp thường chứa phép chia nguyên, làm tròn xuống hoặc làm tròn lên. Ta cần chứng minh việc làm tròn không thay đổi bậc tăng.

Với \(x\geq1\):

\[
\frac{x}{2}\leq\lfloor x\rfloor\leq x.
\]

Và:

\[
x\leq\lceil x\rceil\leq x+1\leq2x.
\]

Vì vậy:

\[
\lfloor x\rfloor=\Theta(x),
\qquad
\lceil x\rceil=\Theta(x)
\]

khi \(x\geq1\).

Ví dụ:

\[
\sum_{i=1}^{n}\left\lceil\frac{n}{i}\right\rceil
\]

có cùng bậc với:

\[
\sum_{i=1}^{n}\frac{n}{i}
=nH_n.
\]

Do đó tổng là \(\Theta(n\log n)\).

Các bất đẳng thức này không áp dụng nguyên xi khi \(0\leq x<1\), vì phần nguyên dưới có thể bằng 0. Khi miền chỉ số có những giá trị như vậy, cần tách riêng đoạn đó hoặc dùng một chặn phù hợp.

## 9. Khi nào không nên dùng tích phân trực tiếp?

Phương pháp tích phân có điều kiện áp dụng. Trước khi dùng, hãy kiểm tra:

- Số hạng có không âm trên miền xét không?
- Hàm tương ứng có đơn điệu trên miền đó không?
- Hàm có xác định và tích phân được trên khoảng cần xét không?
- Chiều bất đẳng thức đã phù hợp với hàm tăng hay giảm chưa?

Nếu hàm không đơn điệu trên toàn miền, có thể chia miền thành một số đoạn mà hàm đơn điệu trên từng đoạn. Một số hữu hạn đoạn thường không làm thay đổi bậc tiệm cận nếu các phần đầu mút chỉ đóng góp chi phí nhỏ hơn hoặc cùng bậc đã được kiểm soát.

Nếu số hạng có dấu âm và dương xen kẽ, không thể cộng bất đẳng thức theo từng số hạng để chặn tổng trị tuyệt đối một cách tùy tiện. Cần phân tích dấu, dùng trị tuyệt đối hoặc khai thác cấu trúc triệt tiêu riêng.

Tích phân cũng không nhất thiết là phương pháp nhanh nhất. Nếu có công thức tổng chính xác hoặc phép so sánh trực tiếp, hãy dùng cách đơn giản hơn.

## 10. Quy trình đánh giá một tổng trong phân tích thuật toán

Khi gặp tổng \(T(n)=\sum a_i\), có thể làm theo trình tự:

1. Viết rõ giới hạn chỉ số và số hạng ở mỗi vòng lặp.
2. Xác định số hạng không âm hay có thể đổi dấu.
3. Tìm một tổng chuẩn có thể so sánh với tổng đang xét.
4. Nếu hàm tương ứng đơn điệu, chọn chặn tích phân phù hợp.
5. Tính nguyên hàm và đánh giá bậc của hai cận.
6. Nếu cần \(\Theta\), kiểm tra cả chặn trên lẫn chặn dưới.
7. Xử lý riêng phần nguyên, cận làm tròn hoặc một số hữu hạn số hạng đầu.
8. Đưa kết quả trở lại biểu thức đếm thao tác của thuật toán.
9. Ghi rõ giả định về chi phí mỗi thao tác và mô hình số học.

## 11. Những lỗi thường gặp

- **Chỉ tìm chặn trên rồi kết luận \(\Theta\).** Muốn kết luận chặt cần có cả chặn dưới cùng bậc.
- **Dùng sai chiều bất đẳng thức tích phân.** Với hàm tăng và hàm giảm, hình chữ nhật tạo ra cận khác nhau.
- **Quên điều kiện đơn điệu.** Hàm đổi chiều tăng giảm cần được chia miền hoặc xử lý bằng phương pháp khác.
- **Bỏ qua số hạng cuối hoặc giới hạn tổng.** Thay đổi miền chỉ số có thể làm thay đổi số hạng được tính; phải viết đúng tổng trước khi rút gọn.
- **Coi \(\lfloor x\rfloor=x\) trong mọi trường hợp.** Chỉ có thể thay bằng cùng bậc khi miền giá trị thỏa các điều kiện thích hợp.
- **Nhầm tổng điều hòa với tổng hằng.** Mỗi số hạng \(1/k\) nhỏ dần nhưng tổng vẫn tăng theo \(\log n\).
- **Áp dụng kết quả hội tụ cho tổng hữu hạn mà không nêu ý nghĩa.** Với \(p>1\), tổng riêng phần \(\sum_{k=1}^{n}1/k^p\) có bậc \(\Theta(1)\), vì nó bị chặn trên và dưới bởi hằng số dương.
- **Bỏ qua đơn vị và mô hình phép toán.** Nếu số hạng chứa số nguyên lớn hoặc số thực độ chính xác tùy ý, chi phí của phép tính có thể phụ thuộc kích thước biểu diễn.

## 12. Câu hỏi tự kiểm tra

1. Vì sao muốn chứng minh \(T(n)=\Theta(g(n))\) cần cả chặn trên và chặn dưới?
2. Với hàm không tăng, vì sao \(\int_1^{n+1}f(x)\,dx\) là chặn dưới của \(\sum_{k=1}^{n}f(k)\)?
3. Dùng tích phân để giải thích vì sao \(\sum_{k=1}^{n}1/k=\Theta(\log n)\).
4. Tổng \(\sum_{k=1}^{n}1/k^p\) có bậc gì khi \(0<p<1\), \(p=1\) và \(p>1\)?
5. Vì sao vòng lặp có giới hạn trong là \(\lfloor n/i\rfloor\) tạo ra \(\Theta(n\log n)\) thao tác?
6. Khi nào phép thay \(\lfloor x\rfloor\) bằng \(x\) giữ nguyên bậc tiệm cận?
7. Nếu hàm dùng để so sánh không đơn điệu trên toàn miền, có thể điều chỉnh phương pháp tích phân như thế nào?

Đánh giá tổng bằng chặn và tích phân giúp biến số lần thực hiện thay đổi theo chỉ số thành một hàm tăng trưởng có thể so sánh. Khi viết đúng tổng, chọn đúng chiều bất đẳng thức và chứng minh đủ hai phía, ta có thể phân tích chính xác nhiều vòng lặp lồng nhau, tổng điều hòa và các thuật toán có chi phí tích lũy theo từng mức.

