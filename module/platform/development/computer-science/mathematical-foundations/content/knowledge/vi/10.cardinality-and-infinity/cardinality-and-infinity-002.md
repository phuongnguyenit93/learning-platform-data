# So sánh lực lượng bằng đơn ánh và song ánh

Khi hai tập hợp đều hữu hạn, ta thường so sánh số phần tử bằng cách đếm. Nhưng với tập hợp lớn hoặc vô hạn, việc đếm trực tiếp không còn phù hợp. Ta cần một cách so sánh dựa trên việc ghép các phần tử của hai tập hợp với nhau.

Trong toán học, **đơn ánh** và **song ánh** cung cấp công cụ để so sánh lực lượng (cardinality) của các tập hợp. Một đơn ánh cho biết tập nguồn có thể được ghép vào tập đích mà không trùng đầu ra; một song ánh ghép mỗi phần tử của tập này với đúng một phần tử của tập kia và sử dụng hết cả hai tập. Các ý tưởng này giúp phân biệt kích thước của tập hữu hạn, tập vô hạn đếm được và tập vô hạn không đếm được.

## 1. Lực lượng của tập hợp

**Lực lượng** của một tập hợp \(A\), ký hiệu \(|A|\), mô tả số phần tử của tập hợp đó.

Với tập hữu hạn, lực lượng là một số nguyên không âm:

\[
|\{a,b,c\}|=3,\qquad |\varnothing|=0
\]

Hai tập hữu hạn có cùng lực lượng khi chúng có cùng số phần tử. Tuy nhiên, khi tập hợp vô hạn, không thể xác định lực lượng bằng cách đếm đến phần tử cuối cùng, vì tập vô hạn không có phần tử cuối cùng theo cách đếm thông thường.

Ta mở rộng khái niệm “cùng số phần tử” bằng **tương ứng một-một**: nếu có thể ghép từng phần tử của \(A\) với đúng một phần tử của \(B\), đồng thời không bỏ sót phần tử nào ở cả hai tập, thì hai tập có cùng lực lượng.

## 2. Đơn ánh, toàn ánh và song ánh

Cho hai tập hợp \(A\) và \(B\), một hàm \(f:A\to B\) có thể có các tính chất sau.

### Đơn ánh

Hàm \(f\) là **đơn ánh** (injective) nếu:

\[
\forall a_1,a_2\in A,\quad
f(a_1)=f(a_2)\Rightarrow a_1=a_2
\]

Nói cách khác, hai đầu vào khác nhau không thể có cùng đầu ra. Mỗi phần tử của \(A\) được ghép với một phần tử riêng biệt trong \(B\), nhưng có thể còn phần tử của \(B\) không được ghép tới.

Ví dụ, hàm:

\[
f:\{1,2\}\to\{a,b,c\}
\]

với \(f(1)=a\), \(f(2)=c\) là đơn ánh. Hai đầu ra khác nhau, nhưng phần tử \(b\) của tập đích không có phần tử nào ánh xạ đến.

### Toàn ánh

Hàm \(f:A\to B\) là **toàn ánh** (surjective) nếu:

\[
\forall b\in B,\quad \exists a\in A:\ f(a)=b
\]

Mọi phần tử của \(B\) đều là đầu ra của ít nhất một phần tử trong \(A\). Một phần tử của \(B\) có thể nhận đầu vào từ nhiều phần tử khác nhau.

Ví dụ, hàm \(g:\{1,2,3\}\to\{a,b\}\) với:

\[
g(1)=a,\quad g(2)=a,\quad g(3)=b
\]

là toàn ánh nhưng không đơn ánh, vì cả 1 và 2 đều được ánh xạ đến \(a\).

### Song ánh

Hàm \(f:A\to B\) là **song ánh** (bijective) nếu vừa đơn ánh vừa toàn ánh. Khi đó:

- Mỗi phần tử của \(A\) được ghép với đúng một phần tử của \(B\).
- Mỗi phần tử của \(B\) được ghép với đúng một phần tử của \(A\).

Do đó, song ánh tạo ra một tương ứng một-một giữa hai tập hợp.

Ví dụ, hàm \(h:\{1,2,3\}\to\{a,b,c\}\) với:

\[
h(1)=a,\quad h(2)=b,\quad h(3)=c
\]

là song ánh.

| Tính chất | Đầu vào khác nhau có thể cùng đầu ra? | Có phần tử đích không được nhận? |
|---|---|---|
| Đơn ánh | Không | Có thể |
| Toàn ánh | Có thể | Không |
| Song ánh | Không | Không |

## 3. So sánh lực lượng bằng đơn ánh

Ta nói lực lượng của \(A\) **không lớn hơn** lực lượng của \(B\), ký hiệu:

\[
|A|\le |B|
\]

nếu tồn tại một đơn ánh từ \(A\) vào \(B\).

Ý nghĩa: mỗi phần tử của \(A\) có thể được ghép với một phần tử riêng biệt của \(B\). Tập \(A\) có thể được đặt vào trong \(B\), dù có thể còn phần tử của \(B\) chưa được ghép.

Ví dụ, có đơn ánh:

\[
f:\{1,2\}\to\{a,b,c\}
\]

với \(f(1)=a\), \(f(2)=b\). Vì vậy:

\[
|\{1,2\}|\le|\{a,b,c\}|
\]

và thực tế \(2<3\).

Với tập hữu hạn, một đơn ánh từ \(A\) đến \(B\) bảo đảm \(|A|\le|B|\). Ngược lại, nếu \(|A|\le|B|\), ta có thể chọn đủ phần tử khác nhau của \(B\) để ghép với mọi phần tử của \(A\).

### Toàn ánh cũng so sánh được tập hữu hạn

Với hai tập hữu hạn, nếu tồn tại toàn ánh \(f:A\to B\), thì:

\[
|A|\ge|B|
\]

Vì mỗi phần tử của \(B\) phải được nhận ít nhất một lần, tập nguồn cần có ít nhất bằng số phần tử của tập đích. Nhiều phần tử nguồn có thể cùng ánh xạ đến một phần tử đích.

Khi xử lý tập vô hạn, cách định nghĩa so sánh lực lượng thường dùng nhất là đơn ánh. Toàn ánh vẫn hữu ích, nhưng cần tránh suy luận chỉ dựa trên trực giác đếm của tập hữu hạn.

## 4. So sánh lực lượng bằng song ánh

Hai tập hợp \(A\) và \(B\) có **cùng lực lượng**, ký hiệu:

\[
|A|=|B|
\]

nếu tồn tại một song ánh:

\[
f:A\to B
\]

Song ánh ghép từng phần tử của \(A\) với đúng một phần tử của \(B\), không trùng và không bỏ sót. Vì thế, hai tập có cùng số phần tử theo nghĩa tổng quát, kể cả khi chúng vô hạn.

### Ví dụ với hai tập hữu hạn

Cho:

\[
A=\{1,2,3\},\qquad B=\{x,y,z\}
\]

Hàm \(f:A\to B\) xác định bởi:

\[
f(1)=x,\quad f(2)=y,\quad f(3)=z
\]

là song ánh. Do đó \(|A|=|B|=3\).

### Song ánh và hàm ngược

Một hàm \(f:A\to B\) có hàm ngược \(f^{-1}:B\to A\) là một hàm toàn phần khi và chỉ khi \(f\) song ánh.

Nếu \(f\) song ánh, mỗi \(b\in B\) có đúng một \(a\in A\) sao cho \(f(a)=b\). Ta định nghĩa \(f^{-1}(b)=a\). Khi đó:

\[
f^{-1}(f(a))=a,\qquad f(f^{-1}(b))=b
\]

Hàm ngược cho thấy song ánh không chỉ là một cách ghép phần tử mà còn cho phép đi ngược từ mỗi đầu ra về duy nhất đầu vào tương ứng.

## 5. Định lý Cantor–Bernstein–Schröder

Với tập hữu hạn, nếu có đơn ánh từ \(A\) vào \(B\) và đơn ánh từ \(B\) vào \(A\), hai tập phải có cùng số phần tử. Kết quả này vẫn đúng với tập vô hạn và được phát biểu trong **định lý Cantor–Bernstein–Schröder**:

> Nếu tồn tại đơn ánh \(f:A\to B\) và đơn ánh \(g:B\to A\), thì tồn tại một song ánh từ \(A\) đến \(B\).

Có thể viết:

\[
|A|\le|B|\land|B|\le|A|
\Rightarrow |A|=|B|
\]

Định lý rất hữu ích khi việc xây dựng trực tiếp một song ánh khó khăn, nhưng ta dễ tìm được hai phép nhúng đơn ánh theo hai chiều.

### Cách dùng định lý

Để chứng minh hai tập có cùng lực lượng:

1. Tìm một đơn ánh \(f:A\to B\).
2. Tìm một đơn ánh \(g:B\to A\).
3. Kiểm tra tính đơn ánh của cả hai hàm.
4. Áp dụng định lý Cantor–Bernstein–Schröder để kết luận tồn tại song ánh.

Định lý bảo đảm có song ánh, dù ta không nhất thiết phải viết tường minh công thức của song ánh đó.

## 6. Tập vô hạn và nghịch lý trực giác đếm

Một tập \(A\) là **vô hạn** nếu nó không có số phần tử hữu hạn. Một tính chất đáng chú ý của tập vô hạn là có thể tồn tại song ánh giữa tập đó và một tập con thực sự của chính nó.

### Số tự nhiên và các số chẵn

Đặt:

\[
\mathbb{N}_0=\{0,1,2,3,\ldots\}
\]

và tập số tự nhiên chẵn không âm:

\[
E=\{0,2,4,6,\ldots\}
\]

Ta có \(E\subsetneq\mathbb{N}_0\), vì chẳng hạn \(1\notin E\). Tuy nhiên, xét hàm:

\[
f:\mathbb{N}_0\to E,\qquad f(n)=2n
\]

Hàm này đơn ánh vì:

\[
f(m)=f(n)\Rightarrow2m=2n\Rightarrow m=n
\]

Hàm cũng toàn ánh lên \(E\): mọi số chẵn không âm đều có dạng \(2n\) với \(n\in\mathbb{N}_0\). Do đó \(f\) là song ánh và:

\[
|\mathbb{N}_0|=|E|
\]

Điều này không xảy ra với tập hữu hạn không rỗng. Nó cho thấy trực giác “tập con thực sự phải có ít phần tử hơn” không áp dụng cho mọi tập vô hạn.

## 7. Tập đếm được

Một tập hợp được gọi là **đếm được** nếu nó hữu hạn hoặc có thể thiết lập một song ánh với \(\mathbb{N}_0\). Một tập vô hạn có song ánh với \(\mathbb{N}_0\) được gọi là **vô hạn đếm được**.

Tương đương, một tập là nhiều nhất đếm được nếu có thể xây dựng một đơn ánh từ nó vào \(\mathbb{N}_0\).

### Số nguyên là vô hạn đếm được

Tập số nguyên:

\[
\mathbb{Z}=\{\ldots,-2,-1,0,1,2,\ldots\}
\]

có vẻ “dày” hơn \(\mathbb{N}_0\), vì chứa cả số âm. Tuy nhiên, ta có thể liệt kê các số nguyên theo thứ tự:

\[
0,-1,1,-2,2,-3,3,\ldots
\]

Một song ánh cụ thể \(f:\mathbb{Z}\to\mathbb{N}_0\) là:

\[
f(z)=
\begin{cases}
2z,&z\ge0\\
-2z-1,&z<0
\end{cases}
\]

Một vài giá trị:

| \(z\) | \(f(z)\) |
|---:|---:|
| 0 | 0 |
| -1 | 1 |
| 1 | 2 |
| -2 | 3 |
| 2 | 4 |
| -3 | 5 |
| 3 | 6 |

Các số nguyên không âm được ánh xạ đến số chẵn; các số nguyên âm được ánh xạ đến số lẻ. Hai nhóm ảnh không giao nhau và cùng phủ hết \(\mathbb{N}_0\). Vì vậy \(f\) là song ánh và \(\mathbb{Z}\) cũng vô hạn đếm được.

### Tích của hai tập đếm được

Tập các cặp số tự nhiên:

\[
\mathbb{N}_0\times\mathbb{N}_0
\]

cũng là vô hạn đếm được. Có thể liệt kê các cặp theo đường chéo:

\[
(0,0),(0,1),(1,0),(0,2),(1,1),(2,0),\ldots
\]

Mỗi cặp xuất hiện ở một đường chéo \(m+n=k\), và mỗi đường chéo chỉ có hữu hạn cặp. Liệt kê lần lượt theo \(k=0,1,2,\ldots\) sẽ đưa mọi cặp vào một danh sách có chỉ số tự nhiên.

Ví dụ này cho thấy việc một tập có nhiều thành phần hoặc nhiều tọa độ không nhất thiết làm nó có lực lượng lớn hơn tập số tự nhiên.

## 8. Không phải mọi tập vô hạn đều có cùng lực lượng

Có những tập vô hạn không thể ghép song ánh với \(\mathbb{N}_0\). Tập như vậy được gọi là **không đếm được**.

Một kết quả quan trọng là tập số thực trong đoạn \([0,1]\) không đếm được. Ý tưởng chứng minh đường chéo Cantor cho thấy không thể liệt kê hết các số thực trong đoạn này thành một danh sách \(x_0,x_1,x_2,\ldots\).

Giả sử có một danh sách đầy đủ và chọn một biểu diễn thập phân không kết thúc bằng vô hạn chữ số 9 cho mỗi số:

\[
x_0=0.d_{00}d_{01}d_{02}\ldots
\]

\[
x_1=0.d_{10}d_{11}d_{12}\ldots
\]

\[
x_2=0.d_{20}d_{21}d_{22}\ldots
\]

\[
\vdots
\]

Ta xây dựng một số \(y=0.c_0c_1c_2\ldots\) bằng cách chọn:

\[
c_n=
\begin{cases}
1,&d_{nn}\ne1\\
2,&d_{nn}=1
\end{cases}
\]

Số \(y\) thuộc \([0,1]\), nhưng khác \(x_n\) ở vị trí thập phân thứ \(n+1\) (với chỉ số danh sách bắt đầu từ 0). Vì vậy \(y\) khác mọi số trong danh sách, mâu thuẫn với giả sử danh sách chứa tất cả số thực trong \([0,1]\).

Do đó \([0,1]\) không đếm được. Kết quả này cho thấy có nhiều mức lực lượng vô hạn khác nhau.

## 9. Cách chọn công cụ để so sánh hai tập

Khi cần so sánh lực lượng \(A\) và \(B\), có thể dùng trình tự:

1. **Xác định loại tập:** tập hữu hạn, vô hạn đếm được hay chưa biết.
2. **Muốn chứng minh \(|A|\le|B|\):** xây dựng đơn ánh \(A\to B\).
3. **Muốn chứng minh \(|A|=|B|\):** xây dựng song ánh \(A\to B\), hoặc tìm đơn ánh theo cả hai chiều rồi dùng định lý Cantor–Bernstein–Schröder.
4. **Muốn bác bỏ một song ánh cụ thể:** tìm hai phần tử khác nhau có cùng ảnh, hoặc tìm phần tử đích không có tiền ảnh.
5. **Muốn chứng minh một tập không đếm được:** chứng minh không tồn tại cách liệt kê đầy đủ, thường bằng lập luận đường chéo.
6. **Kiểm tra miền và công thức:** bảo đảm hàm được xác định trên toàn bộ miền nguồn và ảnh nằm trong miền đích.

Một công thức ánh xạ chỉ là ứng viên. Muốn dùng nó làm chứng minh, cần kiểm tra đúng các tính chất mà kết luận yêu cầu.

## 10. Những lỗi thường gặp

- **Nhầm đơn ánh với song ánh:** đơn ánh không yêu cầu mọi phần tử đích phải được sử dụng.
- **Nhầm toàn ánh với đơn ánh:** toàn ánh cho phép nhiều phần tử nguồn cùng ánh xạ đến một phần tử đích.
- **Kết luận hai tập cùng lực lượng chỉ từ một đơn ánh:** một đơn ánh chỉ chứng minh chiều \(|A|\le|B|\).
- **Đếm phần tử theo trực giác với tập vô hạn:** tập con thực sự của một tập vô hạn vẫn có thể có cùng lực lượng với tập ban đầu.
- **Quên kiểm tra toàn ánh:** công thức có thể đơn ánh nhưng bỏ sót phần tử của miền đích.
- **Quên kiểm tra đơn ánh:** mọi phần tử đích có thể đạt tới nhưng một số được nhận từ nhiều đầu vào.
- **Nhầm miền đích với tập giá trị:** để chứng minh toàn ánh, phải chứng minh tập giá trị bằng toàn bộ miền đích.
- **Dùng liệt kê một đoạn hữu hạn để chứng minh đếm được:** cần một cách liệt kê bao phủ mọi phần tử, không chỉ các phần tử đầu.
- **Dùng định lý Cantor–Bernstein mà thiếu một chiều đơn ánh:** phải có đơn ánh theo cả hai hướng.

## 11. Tự kiểm tra

**Bài 1.** Hàm \(f:\{1,2\}\to\{a,b,c\}\) với \(f(1)=a\), \(f(2)=c\) có tính chất gì?

Hàm là đơn ánh nhưng không toàn ánh, vì \(a,c\) có tiền ảnh còn \(b\) không có.

**Bài 2.** Hàm \(g:\{1,2,3\}\to\{a,b\}\) với \(g(1)=a\), \(g(2)=a\), \(g(3)=b\) có tính chất gì?

Hàm là toàn ánh nhưng không đơn ánh, vì mọi phần tử đích đều được nhận nhưng 1 và 2 có cùng ảnh.

**Bài 3.** Vì sao \(n\mapsto2n\) chứng minh \(\mathbb{N}_0\) và tập số chẵn không âm có cùng lực lượng?

Vì hàm này đơn ánh và toàn ánh lên tập số chẵn không âm: mỗi \(n\) cho một số chẵn riêng, và mọi số chẵn không âm đều có dạng \(2n\).

**Bài 4.** Muốn chứng minh \(|A|=|B|\) bằng định lý Cantor–Bernstein–Schröder, cần xây dựng những gì?

Cần một đơn ánh từ \(A\) đến \(B\) và một đơn ánh từ \(B\) đến \(A\). Định lý bảo đảm tồn tại song ánh giữa hai tập.

**Bài 5.** Vì sao một danh sách vô hạn \(x_0,x_1,\ldots\) vẫn có thể bỏ sót số thực trong \([0,1]\)?

Vì lập luận đường chéo có thể tạo ra một số \(y\) khác \(x_n\) ở vị trí thập phân thứ \(n+1\) với mọi \(n\ge0\). Do đó \(y\) không nằm ở bất kỳ vị trí nào trong danh sách.

Đơn ánh giúp chứng minh một tập có thể được ghép vào tập khác; song ánh xác nhận hai tập có cùng lực lượng. Khi làm việc với tập vô hạn, các ánh xạ này thay thế cách đếm trực tiếp và cho phép phân biệt những mức vô hạn khác nhau bằng lập luận toán học chặt chẽ.
