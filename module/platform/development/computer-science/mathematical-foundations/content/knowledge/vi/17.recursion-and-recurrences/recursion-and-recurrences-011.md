# Cận trên, cận dưới và so sánh nghiệm truy hồi

Khi phân tích một thuật toán đệ quy, ta thường không cần tìm công thức chính xác của số bước cho mọi kích thước đầu vào. Điều quan trọng hơn có thể là chứng minh số bước không vượt quá một mức nào đó, phải tăng ít nhất đến một mức nào đó, hoặc nằm giữa hai mức cùng bậc tăng trưởng.

Những kết luận này được diễn đạt bằng **cận trên**, **cận dưới** và **cận chặt** của nghiệm truy hồi. Chúng giúp ta đánh giá chi phí của thuật toán, so sánh hai cách giải và chứng minh rằng một mô hình tăng trưởng là hợp lý. Bài học tập trung vào cách suy ra và chứng minh các cận, dùng cây đệ quy, phương pháp thế và định lý Master cho một lớp truy hồi chia để trị.

## 1. Nghiệm truy hồi và mục tiêu phân tích

Một truy hồi mô tả giá trị hiện tại dựa trên các giá trị ở kích thước nhỏ hơn. Trong phân tích thuật toán, ký hiệu thường dùng là \(T(n)\), trong đó \(n\) là kích thước đầu vào và \(T(n)\) là chi phí theo mô hình đã chọn.

Ví dụ:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

Mô hình này mô tả một bài toán được chia thành hai bài toán con có kích thước bằng một nửa, cộng thêm \(n\) đơn vị công việc để chia và kết hợp kết quả.

**Nghiệm của truy hồi** là hàm thỏa mãn cả quy tắc truy hồi lẫn các điều kiện ban đầu. Khi phân tích, ta có thể tìm:

- Công thức chính xác \(T(n)\), nếu việc giải truy hồi cho phép.
- Cận trên \(T(n)\in O(g(n))\).
- Cận dưới \(T(n)\in\Omega(g(n))\).
- Cận chặt \(T(n)\in\Theta(g(n))\), khi cả cận trên và cận dưới cùng bậc.

Các kết luận về độ phức tạp thường giả định \(T(n)\) không âm từ một kích thước đủ lớn trở đi.

## 2. Cận trên và cận dưới của một hàm

Cho hai hàm không âm \(f(n)\) và \(g(n)\), với \(g(n)>0\) khi \(n\) đủ lớn.

### Cận trên Big O

Ta viết:

\[
f(n)\in O(g(n))
\]

nếu tồn tại hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\quad\text{với mọi }n\ge n_0
\]

Nghĩa là từ một kích thước đủ lớn, \(f\) không vượt quá một bội hằng của \(g\).

### Cận dưới Big Omega

Ta viết:

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại \(c>0\) và \(n_0\) sao cho:

\[
0\le c\,g(n)\le f(n)
\quad\text{với mọi }n\ge n_0
\]

Nghĩa là từ một kích thước đủ lớn, \(f\) ít nhất bằng một bội hằng của \(g\).

### Cận chặt Big Theta

Ta viết:

\[
f(n)\in\Theta(g(n))
\]

nếu tồn tại \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\quad\text{với mọi }n\ge n_0
\]

Điều này tương đương với:

\[
f(n)\in O(g(n))\quad\text{và}\quad
f(n)\in\Omega(g(n))
\]

Nói cách khác, \(g(n)\) mô tả đúng bậc tăng trưởng của \(f(n)\), bỏ qua các hệ số hằng.

### Vì sao một cận trên chưa đủ để kết luận cận chặt?

Với \(n\ge1\):

\[
n\le n^2
\]

Do đó \(n\in O(n^2)\). Nhưng \(n\notin\Theta(n^2)\), vì không tồn tại \(c_1>0\) sao cho \(c_1n^2\le n\) với mọi \(n\) đủ lớn.

Một cận trên có thể lỏng. Muốn kết luận \(\Theta(g(n))\), cần chứng minh cả hai phía.

## 3. Cận cho nghiệm truy hồi

Giả sử truy hồi xác định \(T(n)\). Ta muốn chứng minh:

\[
T(n)\le c\,g(n)
\]

hoặc:

\[
T(n)\ge c\,g(n)
\]

với một hằng số \(c>0\) và mọi \(n\) đủ lớn.

Khác với việc đoán công thức rồi thế vào, ta có thể dùng trực tiếp bất đẳng thức truy hồi. Nếu mọi chi phí đều không âm, một cận cho các bài toán con có thể được thay vào vế phải để tạo ra cận cho bài toán lớn hơn.

Ví dụ, nếu:

\[
T(n)=2T(n/2)+n
\]

và đã biết \(T(n/2)\le c(n/2)\log_2(n/2)\), ta có thể thế cận đó vào:

\[
T(n)\le2c\frac n2\log_2(n/2)+n
\]

Rút gọn:

\[
T(n)\le cn(\log_2n-1)+n
\]

Chọn \(c\ge1\), ta thu được:

\[
T(n)\le cn\log_2n
\]

Đây là ý tưởng của phương pháp thế (substitution method): giả sử một cận phù hợp cho kích thước nhỏ hơn, thay vào truy hồi và chứng minh cận đó tiếp tục đúng ở kích thước lớn hơn.

## 4. Chứng minh cận bằng quy nạp

Phương pháp thế thường dùng quy nạp toán học. Một chứng minh cận cho truy hồi cần có:

1. Mệnh đề cận cần chứng minh, chẳng hạn \(T(n)\le c\,g(n)\).
2. Cơ sở quy nạp cho các kích thước nhỏ nhất.
3. Giả thiết quy nạp cho các kích thước nhỏ hơn.
4. Thay giả thiết vào truy hồi và chứng minh mệnh đề ở kích thước hiện tại.

### Ví dụ: cận trên cho truy hồi giảm một nửa

Xét:

\[
T(n)=T(n/2)+1,\qquad T(1)=1
\]

với \(n\) là lũy thừa của 2.

Ta muốn chứng minh \(T(n)\le 1+\log_2n\).

**Cơ sở:** với \(n=1\):

\[
T(1)=1=1+\log_21
\]

**Bước quy nạp:** giả sử:

\[
T(n/2)\le1+\log_2(n/2)
\]

Khi đó:

\[
\begin{aligned}
T(n)&=T(n/2)+1\\
&\le1+\log_2(n/2)+1\\
&=1+(\log_2n-1)+1\\
&=1+\log_2n
\end{aligned}
\]

Vậy cận trên đúng với mọi \(n\) là lũy thừa của 2. Thực tế, khai triển truy hồi cũng cho \(T(n)=1+\log_2n\), nên:

\[
T(n)\in\Theta(\log n)
\]

### Khi cận dự đoán thiếu một số hạng

Đôi khi cận \(T(n)\le cn\) có vẻ hợp lý nhưng không đủ mạnh để chứng minh qua bước quy nạp. Khi thay vào truy hồi, ta có thể nhận được thêm một hằng số hoặc một số hạng chưa hấp thụ được.

Ví dụ, với \(T(n)=2T(n/2)+n\), giả sử chỉ dùng \(T(n)\le cn\). Thay vào:

\[
T(n)\le2c(n/2)+n=(c+1)n
\]

Kết quả là \((c+1)n\), không suy ra được \(T(n)\le cn\). Điều này cho thấy cận tuyến tính không phù hợp với truy hồi này. Ta cần thử một hàm lớn hơn, chẳng hạn \(n\log n\).

## 5. Ví dụ đầy đủ: chứng minh \(\Theta(n\log n)\)

Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

với \(n=2^m\).

Ta chứng minh:

\[
T(n)\in\Theta(n\log_2n)
\]

### Cận dưới

Ta chứng minh \(T(n)\ge n\log_2n\) với \(n\ge2\).

**Cơ sở:** \(T(2)=2T(1)+2=4\), nên:

\[
T(2)=4\ge2\log_22=2
\]

**Bước quy nạp:** giả sử:

\[
T(n/2)\ge\frac n2\log_2(n/2)
\]

Khi đó:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
&\ge2\cdot\frac n2\log_2(n/2)+n\\
&=n(\log_2n-1)+n\\
&=n\log_2n
\end{aligned}
\]

Vậy \(T(n)\in\Omega(n\log n)\).

### Cận trên

Ta chứng minh \(T(n)\le2n\log_2n\) với \(n\ge2\).

**Cơ sở:** \(T(2)=4=2\cdot2\log_22\).

**Bước quy nạp:** giả sử:

\[
T(n/2)\le2\frac n2\log_2(n/2)
\]

Khi đó:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
&\le2\left(2\frac n2\log_2(n/2)\right)+n\\
&=2n(\log_2n-1)+n\\
&\le2n\log_2n
\end{aligned}
\]

Vậy \(T(n)\in O(n\log n)\).

Kết hợp hai phía:

\[
\boxed{T(n)\in\Theta(n\log n)}
\]

Chứng minh này cho thấy cận chặt được tạo thành từ một cận dưới và một cận trên độc lập. Các hằng số trong hai cận không cần bằng nhau.

## 6. Cây đệ quy để tìm cận

Cây đệ quy biểu diễn các lời gọi con thành các nút. Mỗi tầng cho biết tổng chi phí của các bài toán con ở tầng đó.

Xét:

\[
T(n)=2T(n/2)+n
\]

Ở tầng gốc, chi phí ngoài các lời gọi con là \(n\). Tầng tiếp theo có 2 nút, mỗi nút xử lý \(n/2\), nên tổng chi phí vẫn là:

\[
2\cdot\frac n2=n
\]

Tầng thứ hai có 4 nút, mỗi nút xử lý \(n/4\), tổng chi phí vẫn là \(n\). Mẫu này tiếp tục cho đến khi kích thước bài toán con còn 1.

~~~text
                    n
                  /   \
                n/2   n/2
               / \     / \
             n/4 n/4 n/4 n/4
             ...
          n lá có kích thước 1
~~~

Độ sâu của cây là \(\log_2n\). Mỗi tầng trong có tổng chi phí \(n\), và tầng lá có \(n\) lá, mỗi lá tốn \(T(1)=1\). Vì vậy:

\[
T(n)=n\log_2n+n
\]

Suy ra:

\[
T(n)\in\Theta(n\log n)
\]

### Tổng quát hóa chi phí mỗi tầng

Với truy hồi chia để trị:

\[
T(n)=aT(n/b)+f(n)
\]

trong đó \(a\ge1,b>1\), tại tầng \(i\):

- Có \(a^i\) nút.
- Mỗi nút xử lý bài toán con kích thước \(n/b^i\).
- Chi phí ngoài lời gọi con tại tầng đó là \(a^i f(n/b^i)\).

Nếu \(n=b^h\), độ sâu cây xấp xỉ \(h=\log_bn\), và số lá là:

\[
a^h=a^{\log_bn}=n^{\log_ba}
\]

Nếu mỗi lá có chi phí cơ sở \(T(1)=d\), tổng chi phí tại lá là \(d\,a^h\). Do đó, tổng chi phí có thể được xem là tổng chi phí các tầng trong cộng với chi phí tại lá:

\[
T(n)\approx
\sum_{i=0}^{h-1}a^if(n/b^i)
+\text{chi phí lá}
\]

Đây là công cụ để dự đoán cận trước khi chứng minh bằng quy nạp.

## 7. Tổng hình học quyết định cận của cây đệ quy

Một cây đệ quy thường tạo ra tổng hình học. Nếu chi phí tầng \(i\) có dạng:

\[
C_i=n^\alpha q^i
\]

thì tổng qua \(h\) tầng là:

\[
\sum_{i=0}^{h-1}n^\alpha q^i
=n^\alpha\frac{1-q^h}{1-q}
\quad(q\ne1)
\]

Có ba tình huống:

- Nếu \(0\le q<1\), tổng bị chặn bởi một hằng số nhân \(n^\alpha\); các tầng đầu chi phối.
- Nếu \(q=1\), mỗi tầng có cùng chi phí; tổng có thêm hệ số số tầng \(h\), thường là \(\log n\).
- Nếu \(q>1\), các tầng sau đắt hơn; tổng thường bị chi phối bởi tầng cuối.

Ví dụ:

### Chi phí giảm theo tầng

\[
n+\frac n2+\frac n4+\cdots
\]

Tổng nhỏ hơn \(2n\), nên có cận \(\Theta(n)\) nếu có hạng đầu \(n\).

### Chi phí không đổi theo tầng

\[
n+n+\cdots+n
\]

với \(\log_2n\) tầng, tổng là \(\Theta(n\log n)\).

### Chi phí tăng theo tầng

\[
1+2+4+\cdots+n
\]

Tổng là \(2n-1\), nên có cận \(\Theta(n)\), do các tầng cuối chi phối.

Không nên chỉ đếm số tầng. Cần tính chi phí tổng của tất cả nút ở mỗi tầng rồi mới cộng các tầng.

## 8. So sánh nghiệm của hai truy hồi

Ta có thể so sánh hai nghiệm truy hồi bằng cách chứng minh một nghiệm luôn không lớn hơn nghiệm kia.

Xét hai truy hồi:

\[
\begin{aligned}
T(n)&=aT(n/b)+f(n)\\
U(n)&=aU(n/b)+g(n)
\end{aligned}
\]

Giả sử:

- \(a\ge0\), các chi phí đều không âm.
- Các điều kiện ban đầu thỏa \(T(n)\le U(n)\) trên mọi kích thước cơ sở.
- \(f(n)\le g(n)\) với các kích thước cần xét.
- Cả hai truy hồi dùng cùng cách chia kích thước.

Khi đó, bằng quy nạp theo kích thước:

\[
T(n)\le U(n)
\]

Thật vậy, nếu \(T(n/b)\le U(n/b)\), thì:

\[
\begin{aligned}
T(n)&=aT(n/b)+f(n)\\
&\le aU(n/b)+g(n)\\
&=U(n)
\end{aligned}
\]

Đây là một nguyên lý so sánh đơn giản. Nếu hệ số, kích thước bài toán con hoặc miền cơ sở khác nhau, cần kiểm tra lại điều kiện trước khi áp dụng.

### Ví dụ so sánh hai chi phí

Cho:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
U(n)&=2U(n/2)+3n
\end{aligned}
\]

với \(T(1)=U(1)=1\) và \(n\) là lũy thừa của 2.

Ta có \(n\le3n\), hai truy hồi có cùng hệ số và cùng kích thước bài toán con, điều kiện cơ sở bằng nhau. Theo nguyên lý so sánh:

\[
T(n)\le U(n)
\]

Hai hàm đều thuộc \(\Theta(n\log n)\), nhưng \(U\) có chi phí ngoài lời gọi con lớn hơn ở mỗi nút.

## 9. So sánh hai lớp nghiệm bằng tốc độ tăng

Không phải lúc nào cũng có thể so sánh trực tiếp từng giá trị. Ta có thể so sánh bậc tăng trưởng của hai nghiệm.

Ví dụ:

\[
T(n)=2T(n/2)+n
\]

và:

\[
U(n)=4U(n/2)+n
\]

với điều kiện cơ sở dương và \(n\) là lũy thừa của 2.

Đối với \(T\), cây đệ quy có \(\log_2n\) tầng với chi phí \(n\) mỗi tầng:

\[
T(n)\in\Theta(n\log n)
\]

Đối với \(U\), mỗi nút tạo 4 bài toán con kích thước \(n/2\). Số lá là:

\[
4^{\log_2n}=n^2
\]

và chi phí lá có bậc \(n^2\). Chi phí các tầng trong nhỏ hơn bậc đó, nên:

\[
U(n)\in\Theta(n^2)
\]

Do:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0
\]

ta có:

\[
T(n)\in o(U(n))
\]

Nghĩa là \(T\) tăng chậm hơn \(U\) theo nghĩa chặt khi \(n\) tiến đến vô hạn. Đây là kết luận về tốc độ tăng, không nhất thiết mô tả thứ tự giữa hai giá trị tại mọi kích thước nhỏ.

## 10. Định lý Master và việc suy ra cận

Định lý Master cho một số truy hồi chia để trị có dạng:

\[
T(n)=aT(n/b)+f(n)
\]

với \(a\ge1\), \(b>1\), \(f(n)\) không âm từ một kích thước đủ lớn trở đi và trường hợp cơ sở có chi phí hằng số dương, chẳng hạn \(T(1)=\Theta(1)\). Có thể giả sử \(n\) là lũy thừa của \(b\); các biến thể dùng \(\lfloor n/b\rfloor\) hoặc \(\lceil n/b\rceil\) thường có cùng kết quả tiệm cận khi các điều kiện thích hợp được thỏa. Đặt:

\[
p=\log_ba
\]

Ta so sánh \(f(n)\) với \(n^p\).

### Trường hợp 1: chi phí ngoài nhỏ hơn

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)\in O(n^{p-\varepsilon})
\]

thì:

\[
T(n)\in\Theta(n^p)
\]

Chi phí ở các lá hoặc gần lá chi phối tổng.

### Trường hợp 2: chi phí cân bằng

Nếu:

\[
f(n)\in\Theta(n^p\log^k n)
\]

với \(k\ge0\), thì:

\[
T(n)\in\Theta(n^p\log^{k+1}n)
\]

Chi phí các tầng có cùng bậc, nên nhân thêm số tầng \(\Theta(\log n)\).

### Trường hợp 3: chi phí ngoài lớn hơn

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)\in\Omega(n^{p+\varepsilon})
\]

và thỏa điều kiện chính quy: tồn tại \(c<1\) sao cho với \(n\) đủ lớn:

\[
a f(n/b)\le c f(n)
\]

thì:

\[
T(n)\in\Theta(f(n))
\]

Chi phí các tầng trên lớn hơn các tầng sâu hơn theo một tỉ lệ đủ mạnh, nên tổng bị chi phối bởi phần gần gốc.

Định lý Master có điều kiện áp dụng. Nếu \(f(n)\) không thuộc các trường hợp trên, hoặc điều kiện chính quy không được thỏa mãn, không thể tự động chọn một kết quả trong ba trường hợp; cần phân tích cây đệ quy, dùng phép thế hoặc một phương pháp khác.

## 11. Ví dụ áp dụng định lý Master

### Ví dụ A

\[
T(n)=2T(n/2)+n
\]

Ta có \(a=2,b=2\), nên:

\[
n^{\log_22}=n
\]

Vì \(f(n)=n=\Theta(n)\), đây là trường hợp 2 với \(k=0\):

\[
T(n)\in\Theta(n\log n)
\]

### Ví dụ B

\[
T(n)=4T(n/2)+n
\]

Ta có:

\[
n^{\log_24}=n^2
\]

Vì \(n=O(n^{2-1})\), đây là trường hợp 1:

\[
T(n)\in\Theta(n^2)
\]

### Ví dụ C

\[
T(n)=2T(n/2)+n^2
\]

Ta có \(n^{\log_22}=n\), còn \(f(n)=n^2\) lớn hơn đa thức cơ sở một bậc. Điều kiện chính quy được thỏa vì:

\[
2(n/2)^2=\frac12n^2
\]

Chọn \(c=1/2<1\), nên thuộc trường hợp 3:

\[
T(n)\in\Theta(n^2)
\]

## 12. Khi nào nên dùng từng phương pháp?

| Phương pháp | Phù hợp khi | Kết quả chính |
|---|---|---|
| Khai triển truy hồi | Có thể mở rộng vài tầng và nhận ra tổng | Dự đoán công thức hoặc cận |
| Cây đệ quy | Cần thấy chi phí từng tầng | Cận trên, cận dưới hoặc tổng chi phí |
| Phương pháp thế và quy nạp | Đã có dự đoán cận cần chứng minh | Chứng minh cận chính thức |
| Nguyên lý so sánh | Hai truy hồi có cấu trúc tương thích | Quan hệ giữa hai nghiệm |
| Định lý Master | Truy hồi đúng dạng chia để trị và thỏa giả thiết | Cận \(\Theta\) trong các trường hợp chuẩn |

Một cách làm hiệu quả là dùng cây đệ quy để dự đoán bậc tăng trưởng, sau đó dùng phương pháp thế để chứng minh cận trên và cận dưới.

## 13. Những lỗi thường gặp

- **Chỉ chứng minh cận trên rồi kết luận \(\Theta\):** cần thêm cận dưới cùng bậc.
- **Bỏ qua điều kiện cơ sở:** quy nạp không hoàn chỉnh nếu chưa kiểm tra các kích thước nhỏ nhất.
- **Chọn cận quá yếu:** cận giả định có thể không tự đóng qua bước truy hồi.
- **Chọn hằng số trước khi kiểm tra bất đẳng thức:** cần chọn \(c\) đủ lớn hoặc điều chỉnh dạng cận để hấp thụ các số hạng phụ.
- **Đếm số tầng mà quên chi phí mỗi tầng:** tổng chi phí phụ thuộc cả số nút và chi phí tại mỗi nút.
- **Cộng chi phí lá sai:** số lượng lá và chi phí mỗi lá đều cần được tính.
- **Dùng nguyên lý so sánh khi điều kiện cơ sở không phù hợp:** phải kiểm tra cả chi phí ngoài và các kích thước cơ sở.
- **So sánh hai hàm chỉ từ vài giá trị đầu:** quan hệ tại một số đầu vào nhỏ không quyết định thứ tự tiệm cận.
- **Áp dụng định lý Master khi thiếu giả thiết:** đặc biệt cần kiểm tra trường hợp 3 có điều kiện chính quy.
- **Nhầm cận tiệm cận với giá trị chính xác:** \(T(n)\in\Theta(n\log n)\) không cho số bước chính xác tại một \(n\) cụ thể.

## 14. Tự kiểm tra

**Bài 1.** Nếu \(f(n)\in O(n^2)\) và \(f(n)\in\Omega(n^2)\), có thể kết luận gì?

\[
f(n)\in\Theta(n^2)
\]

Vì đã có cả cận trên và cận dưới cùng bậc.

**Bài 2.** Với:

\[
T(n)=T(n/2)+1,\qquad T(1)=1
\]

và \(n\) là lũy thừa của 2, nghiệm có bậc tăng trưởng nào?

Có \(\log_2n\) lần giảm một nửa và mỗi lần thêm một đơn vị chi phí. Do đó:

\[
T(n)=1+\log_2n\in\Theta(\log n)
\]

**Bài 3.** Với:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

hãy nêu tổng chi phí của mỗi tầng trong cây đệ quy.

Ở mỗi tầng trong, số nút nhân với chi phí mỗi nút bằng \(n\). Có \(\log_2n\) tầng trong; tầng lá có \(n\) lá. Tổng có bậc \(\Theta(n\log n)\).

**Bài 4.** Vì sao \(n\in O(n^2)\) không có nghĩa \(n\in\Theta(n^2)\)?

Vì \(n^2\) là cận trên hợp lệ nhưng không có cận dưới \(c n^2\le n\) với \(c>0\) cho mọi \(n\) đủ lớn.

**Bài 5.** Xét:

\[
T(n)=4T(n/2)+n
\]

Định lý Master cho kết quả nào?

Ta có \(n^{\log_24}=n^2\) và \(n=O(n^{2-1})\), nên trường hợp 1:

\[
T(n)\in\Theta(n^2)
\]

**Bài 6.** Hai truy hồi có cùng hệ số và cùng kích thước bài toán con. Nếu điều kiện cơ sở của \(T\) không lớn hơn điều kiện cơ sở của \(U\), đồng thời \(f(n)\le g(n)\), ta có thể kết luận gì khi các chi phí không âm?

Bằng quy nạp theo kích thước, suy ra \(T(n)\le U(n)\) trên miền áp dụng.

Phân tích cận của nghiệm truy hồi kết hợp việc đọc cấu trúc truy hồi, tính chi phí từng tầng, so sánh các hàm và chứng minh bằng quy nạp. Cận trên cho biết mức chi phí không vượt quá, cận dưới cho biết mức chi phí tối thiểu theo mô hình, còn cận chặt xác định đúng lớp tăng trưởng. Khi so sánh hai nghiệm, cần dựa vào giả thiết của truy hồi và chứng minh thay vì chỉ quan sát một vài giá trị đầu.
