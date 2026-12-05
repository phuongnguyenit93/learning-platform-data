# Chứng minh tính chất bằng quy nạp và bất biến

Trong khoa học máy tính, ta thường cần chứng minh một tính chất đúng với mọi kích thước đầu vào, mọi bước của một thuật toán hoặc mọi cấu trúc dữ liệu được tạo theo một quy tắc đệ quy. Chẳng hạn, ta muốn chứng minh công thức tính tổng đúng với mọi số nguyên không âm, thuật toán duyệt mảng luôn giữ giá trị lớn nhất của phần đã duyệt, hoặc thuật toán tìm kiếm nhị phân không bỏ sót phần tử cần tìm.

Hai công cụ quan trọng cho những nhiệm vụ đó là **quy nạp toán học** và **bất biến**. Quy nạp chứng minh một mệnh đề đúng cho cả một dãy trường hợp được xây dựng theo bước; bất biến mô tả một tính chất luôn được giữ trong suốt quá trình thực thi. Một bất biến vòng lặp thường được chứng minh bằng quy nạp theo số lần lặp.

## 1. Nguyên lý quy nạp toán học

Quy nạp toán học (mathematical induction) là phương pháp chứng minh một mệnh đề \(P(n)\) đúng với mọi số nguyên \(n\ge n_0\).

Ta cần hai bước:

1. **Cơ sở quy nạp (base case):** chứng minh \(P(n_0)\) đúng.
2. **Bước quy nạp (inductive step):** với một số nguyên tùy ý \(k\ge n_0\), giả sử \(P(k)\) đúng và từ giả thiết đó chứng minh \(P(k+1)\) đúng.

Khi cả hai bước đều hoàn thành, kết luận:

\[
\boxed{P(n)\text{ đúng với mọi }n\ge n_0.}
\]

Mệnh đề \(P(k)\) được giả sử đúng trong bước quy nạp gọi là **giả thiết quy nạp** (inductive hypothesis).

### 1.1. Vì sao quy nạp có hiệu lực?

Ta đã chứng minh trường hợp đầu tiên \(P(n_0)\). Bước quy nạp cho biết nếu một trường hợp đúng thì trường hợp kế tiếp cũng đúng. Do đó:

\[
P(n_0)\Rightarrow P(n_0+1)
\Rightarrow P(n_0+2)\Rightarrow\cdots.
\]

Mọi số nguyên \(n\ge n_0\) đều cách \(n_0\) một số hữu hạn bước, nên mệnh đề đúng tại mọi số đó.

Có thể hình dung quy nạp như một hàng quân domino: quân đầu tiên đổ và mỗi quân làm quân kế tiếp đổ. Cần cả hai điều kiện; chỉ chứng minh bước truyền mà không chứng minh cơ sở thì chưa đủ.

## 2. Ví dụ: chứng minh công thức tổng

Chứng minh rằng với mọi \(n\ge1\):

\[
\boxed{1+2+\cdots+n=\frac{n(n+1)}2.}
\]

Đặt:

\[
P(n):\quad \sum_{i=1}^{n}i=\frac{n(n+1)}2.
\]

**Bước 1 — Cơ sở:** Với \(n=1\):

\[
1=\frac{1(1+1)}2=1.
\]

Vậy \(P(1)\) đúng.

**Bước 2 — Giả thiết quy nạp:** Giả sử với một \(k\ge1\):

\[
1+2+\cdots+k=\frac{k(k+1)}2.
\]

**Bước 3 — Chứng minh trường hợp kế tiếp:**

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

Đây chính là công thức cần chứng minh cho \(n=k+1\). Vậy theo quy nạp, công thức đúng với mọi \(n\ge1\).

Điểm quan trọng là ta chỉ dùng giả thiết quy nạp cho tổng đến \(k\), rồi thêm số hạng kế tiếp để thu được tổng đến \(k+1\).

## 3. Ví dụ: chứng minh tính chia hết

Chứng minh:

\[
3^n-1
\]

chia hết cho 2 với mọi \(n\ge0\).

Đặt \(P(n)\) là mệnh đề \(2\mid(3^n-1)\).

**Cơ sở:** Với \(n=0\):

\[
3^0-1=0,
\]

mà 0 chia hết cho 2.

**Giả thiết quy nạp:** Giả sử \(3^k-1=2m\) với một số nguyên \(m\).

**Bước quy nạp:**

\[
\begin{aligned}
3^{k+1}-1
&=3\cdot3^k-1\\
&=3(3^k-1)+2\\
&=3(2m)+2\\
&=2(3m+1).
\end{aligned}
\]

Vế cuối chia hết cho 2, nên \(P(k+1)\) đúng. Kết luận \(3^n-1\) chia hết cho 2 với mọi \(n\ge0\).

## 4. Quy nạp mạnh

Trong quy nạp thường, để chứng minh \(P(k+1)\), ta chỉ giả sử \(P(k)\). Trong **quy nạp mạnh** (strong induction), ta được giả sử mọi mệnh đề trước đó đều đúng:

\[
P(n_0),P(n_0+1),\ldots,P(k).
\]

Sau đó dùng các giả thiết này để chứng minh \(P(k+1)\).

Quy nạp mạnh phù hợp khi trường hợp mới có thể phụ thuộc vào nhiều trường hợp nhỏ hơn, không chỉ trường hợp ngay trước nó.

### 4.1. Ví dụ: mọi số nguyên lớn hơn 1 đều có phân tích nguyên tố

Mệnh đề: mọi số nguyên \(n\ge2\) đều là số nguyên tố hoặc có thể viết thành tích các số nguyên tố.

**Cơ sở:** \(n=2\) là số nguyên tố, nên mệnh đề đúng.

**Bước quy nạp mạnh:** Giả sử mệnh đề đúng với mọi số nguyên \(m\) thỏa \(2\le m\le k\). Xét \(k+1\):

- Nếu \(k+1\) là số nguyên tố, ta đã có kết luận.
- Nếu \(k+1\) là hợp số, tồn tại các số nguyên \(a,b\) sao cho:
  \[
  k+1=ab,\qquad 2\le a,b\le k.
  \]
  Theo giả thiết quy nạp mạnh, \(a\) và \(b\) đều là tích của các số nguyên tố. Vì vậy \(k+1=ab\) cũng là tích của các số nguyên tố.

Vậy mệnh đề đúng với \(k+1\). Theo quy nạp mạnh, mọi số nguyên \(n\ge2\) đều có phân tích nguyên tố.

## 5. Quy nạp trên cấu trúc đệ quy

Không phải mọi đối tượng cần chứng minh đều được đánh chỉ số bằng số nguyên. Nhiều cấu trúc trong khoa học máy tính được định nghĩa đệ quy:

- Danh sách: danh sách rỗng hoặc một phần tử nối với một danh sách khác.
- Cây: nút lá hoặc nút có các cây con.
- Biểu thức: hằng, biến hoặc phép toán áp dụng lên các biểu thức con.
- Công thức logic: mệnh đề nguyên tử hoặc tổ hợp của các công thức nhỏ hơn.

**Quy nạp cấu trúc** (structural induction) chứng minh tính chất bằng cách kiểm tra các trường hợp tạo cơ sở và chứng minh tính chất được bảo toàn qua từng quy tắc xây dựng cấu trúc.

### 5.1. Ví dụ: độ dài danh sách không âm

Xét kiểu danh sách đơn giản:

- Nil là danh sách rỗng.
- Cons(x, L) là danh sách có phần tử đầu \(x\) và phần đuôi \(L\).

Định nghĩa độ dài:

\[
\operatorname{len}(\text{Nil})=0,
\]

\[
\operatorname{len}(\operatorname{Cons}(x,L))
=1+\operatorname{len}(L).
\]

Ta chứng minh \(\operatorname{len}(L)\ge0\) với mọi danh sách \(L\).

- **Cơ sở:** Với Nil, độ dài bằng 0 nên không âm.
- **Bước cấu trúc:** Giả sử \(\operatorname{len}(L)\ge0\). Khi đó:
  \[
  \operatorname{len}(\operatorname{Cons}(x,L))
  =1+\operatorname{len}(L)\ge1\ge0.
  \]

Vậy độ dài mọi danh sách đều không âm.

## 6. Chứng minh tính đúng đắn của thuật toán

Một thuật toán nhận đầu vào, thực hiện các bước tính toán và tạo đầu ra. Để chứng minh thuật toán đúng, ta cần xác định rõ:

- **Tiền điều kiện (precondition):** điều gì phải đúng trước khi chạy.
- **Hậu điều kiện (postcondition):** điều gì phải đúng khi thuật toán kết thúc.
- **Tính đúng đắn từng bước:** mỗi thao tác giữ lại các điều kiện cần thiết để cuối cùng đạt hậu điều kiện.
- **Tính kết thúc:** thuật toán có thực sự dừng hay không.

Trong logic chương trình, bộ ba Hoare được viết:

\[
\boxed{\{P\}\ C\ \{Q\}}
\]

Trong đó \(P\) là tiền điều kiện, \(C\) là chương trình hoặc lệnh, \(Q\) là hậu điều kiện.

Ý nghĩa cơ bản: nếu \(P\) đúng trước khi thực hiện \(C\), và \(C\) kết thúc, thì \(Q\) đúng sau khi thực hiện \(C\). Đây là **tính đúng đắn từng phần** (partial correctness).

Nếu chứng minh thêm rằng \(C\) luôn kết thúc với mọi đầu vào thỏa \(P\), ta có **tính đúng đắn toàn phần** (total correctness).

## 7. Bất biến vòng lặp

**Bất biến vòng lặp** (loop invariant) là một mệnh đề luôn đúng tại một vị trí xác định trong vòng lặp, thường là ngay trước khi kiểm tra điều kiện lặp.

Một bất biến hữu ích phải:

1. Đúng trước lần lặp đầu tiên.
2. Được duy trì sau mỗi lần thực hiện thân vòng lặp.
3. Khi vòng lặp kết thúc, kết hợp với điều kiện dừng để suy ra hậu điều kiện.

Ba nghĩa vụ chứng minh này thường được gọi là:

- Khởi tạo (initialization).
- Duy trì (maintenance).
- Kết thúc (termination).

Lưu ý: bước “kết thúc” trong quy trình chứng minh bất biến là suy ra kết quả khi vòng lặp dừng; nó không tự chứng minh vòng lặp chắc chắn dừng. Muốn chứng minh dừng, thường cần thêm một hàm biến thiên.

### 7.1. Bất biến chính là quy nạp theo số lần lặp

Gọi \(I(k)\) là mệnh đề bất biến đúng sau \(k\) lần lặp.

- Khởi tạo chứng minh \(I(0)\).
- Duy trì chứng minh \(I(k)\Rightarrow I(k+1)\).

Do nguyên lý quy nạp:

\[
I(k)\text{ đúng với mọi số lần lặp }k
\]

được thực hiện. Vì vậy, bất biến vòng lặp có thể được xem như một chứng minh quy nạp gắn với trạng thái chương trình.

## 8. Ví dụ: chứng minh vòng lặp tính tổng

Xét thuật toán tính tổng các số nguyên từ 1 đến \(n\), với \(n\ge0\):

~~~text
sum = 0
i = 1
while i <= n:
    sum = sum + i
    i = i + 1
return sum
~~~

Ta muốn chứng minh khi thuật toán kết thúc:

\[
\text{sum}=\sum_{j=1}^{n}j
=\frac{n(n+1)}2.
\]

### 8.1. Chọn bất biến

Ngay trước khi kiểm tra điều kiện i <= n, chọn:

\[
\boxed{
I:\quad
\text{sum}=\sum_{j=1}^{i-1}j
\quad\land\quad
1\le i\le n+1.
}
\]

Ý nghĩa: sum chứa tổng của đúng phần tử đã xử lý, từ 1 đến \(i-1\).

### 8.2. Khởi tạo

Trước lần lặp đầu tiên:

\[
\text{sum}=0,\qquad i=1.
\]

Tổng rỗng:

\[
\sum_{j=1}^{0}j=0.
\]

Do đó:

\[
\text{sum}=\sum_{j=1}^{i-1}j
\]

và \(1\le1\le n+1\) vì \(n\ge0\). Bất biến đúng trước lần lặp đầu.

### 8.3. Duy trì

Giả sử bất biến đúng và điều kiện vòng lặp \(i\le n\) đang đúng. Thân vòng lặp thực hiện:

\[
\text{sum}'=\text{sum}+i,\qquad i'=i+1.
\]

Theo giả thiết bất biến:

\[
\text{sum}=\sum_{j=1}^{i-1}j.
\]

Suy ra:

\[
\text{sum}'
=\sum_{j=1}^{i-1}j+i
=\sum_{j=1}^{i}j
=\sum_{j=1}^{i'-1}j.
\]

Đồng thời \(1\le i'=i+1\le n+1\). Vậy bất biến vẫn đúng sau lần lặp.

### 8.4. Kết thúc

Vòng lặp dừng khi điều kiện \(i\le n\) sai, tức \(i>n\). Kết hợp với bất biến \(i\le n+1\), ta có:

\[
i=n+1.
\]

Thay vào bất biến:

\[
\text{sum}
=\sum_{j=1}^{i-1}j
=\sum_{j=1}^{n}j
=\frac{n(n+1)}2.
\]

Vậy nếu vòng lặp kết thúc, giá trị trả về là tổng cần tìm.

### 8.5. Chứng minh vòng lặp kết thúc

Trong mỗi lần lặp, \(i\) tăng thêm 1. Có thể chọn hàm biến thiên:

\[
V=n-i+1.
\]

Khi điều kiện lặp đúng, \(i\le n\), nên \(V\ge1\). Sau mỗi lần lặp:

\[
V'=n-(i+1)+1=V-1.
\]

Hàm biến thiên là số nguyên không âm và giảm nghiêm ngặt mỗi lần lặp, nên cuối cùng đạt 0 và vòng lặp dừng. Kết hợp với chứng minh bất biến, thuật toán đúng toàn phần.

## 9. Ví dụ: tìm phần tử lớn nhất của mảng

Cho mảng không rỗng \(A[0\ldots n-1]\). Thuật toán:

~~~text
best = A[0]
i = 1
while i < n:
    if A[i] > best:
        best = A[i]
    i = i + 1
return best
~~~

Ta muốn chứng minh kết quả là giá trị lớn nhất trong mảng.

Chọn bất biến tại đầu mỗi lần kiểm tra:

\[
\boxed{
best=\max\{A[0],A[1],\ldots,A[i-1]\},
\qquad 1\le i\le n.
}
\]

**Khởi tạo:** Trước vòng lặp, \(i=1\) và best = A[0]. Vì vậy best là giá trị lớn nhất của đoạn chỉ gồm \(A[0]\).

**Duy trì:** Giả sử bất biến đúng. Khi xử lý \(A[i]\):

- Nếu \(A[i]>best\), cập nhật best = A[i].
- Nếu không, best vẫn lớn hơn hoặc bằng \(A[i]\).

Trong cả hai trường hợp, sau khi tăng \(i\) lên \(i+1\), best là giá trị lớn nhất của đoạn từ \(A[0]\) đến \(A[i]\). Bất biến được duy trì.

**Kết thúc:** Vòng lặp dừng khi \(i=n\). Bất biến cho:

\[
best=\max\{A[0],\ldots,A[n-1]\}.
\]

**Dừng:** Hàm biến thiên \(V=n-i\) là số nguyên không âm khi vòng lặp đang chạy và giảm 1 sau mỗi lần lặp. Vì vậy vòng lặp kết thúc.

## 10. Ví dụ: bất biến của tìm kiếm nhị phân

Giả sử mảng \(A[0\ldots n-1]\) đã được sắp xếp tăng không giảm. Ta muốn tìm giá trị \(x\).

~~~text
lo = 0
hi = n - 1
while lo <= hi:
    mid = lo + (hi - lo) // 2
    if A[mid] < x:
        lo = mid + 1
    else if A[mid] > x:
        hi = mid - 1
    else:
        return mid
return NOT_FOUND
~~~

Một bất biến phù hợp:

\[
\boxed{
\text{Nếu }x\text{ xuất hiện trong }A,\text{ thì có ít nhất một vị trí}\\
j\in[lo,hi]\text{ sao cho }A[j]=x.
}
\]

Nếu khoảng \([lo,hi]\) rỗng, bất biến nói rằng \(x\) không xuất hiện trong mảng.

**Khởi tạo:** Ban đầu \([lo,hi]=[0,n-1]\), chứa mọi chỉ số hợp lệ. Nếu \(x\) có trong mảng, vị trí của nó nằm trong khoảng này.

**Duy trì:**

- Nếu \(A[mid]<x\), do mảng đã sắp xếp, mọi phần tử tại vị trí \(j\le mid\) đều nhỏ hơn \(x\). Nếu \(x\) tồn tại, vị trí của nó phải lớn hơn mid; cập nhật lo = mid + 1 không loại bỏ nghiệm.
- Nếu \(A[mid]>x\), mọi phần tử tại \(j\ge mid\) đều lớn hơn \(x\). Nếu \(x\) tồn tại, vị trí của nó phải nhỏ hơn mid; cập nhật hi = mid - 1 không loại bỏ nghiệm.
- Nếu \(A[mid]=x\), thuật toán trả về một vị trí hợp lệ.

**Kết thúc:** Nếu vòng lặp dừng mà chưa trả về, ta có \(lo>hi\), nên khoảng tìm kiếm rỗng. Theo bất biến, \(x\) không xuất hiện trong mảng. Kết quả NOT_FOUND là đúng.

**Dừng:** Khi vòng lặp đang chạy, độ dài khoảng chỉ số là:

\[
V=hi-lo+1\ge1.
\]

Mỗi bước loại bỏ mid cùng ít nhất một nửa khoảng còn lại, nên \(V\) giảm nghiêm ngặt và cuối cùng bằng 0. Thuật toán kết thúc.

Ví dụ này cho thấy bất biến không chỉ theo dõi một biến đơn lẻ; nó có thể mô tả mối quan hệ giữa trạng thái chương trình và dữ liệu đầu vào.

## 11. Hàm biến thiên và chứng minh thuật toán dừng

Bất biến giúp chứng minh thuật toán không làm sai kết quả, nhưng một vòng lặp vẫn có thể chạy mãi. Để chứng minh kết thúc, ta thường chọn một **hàm biến thiên** (variant function), đôi khi gọi là hàm xếp hạng.

Hàm biến thiên \(V\) cần thỏa:

1. Có giá trị trong một tập được sắp thứ tự tốt, thường là số nguyên không âm.
2. Mỗi lần lặp, nếu điều kiện lặp còn đúng, \(V\) giảm nghiêm ngặt.

Không tồn tại dãy vô hạn các số nguyên không âm giảm nghiêm ngặt. Vì vậy vòng lặp phải dừng.

Ví dụ:

| Thuật toán | Hàm biến thiên gợi ý |
|---|---|
| Duyệt từ \(i=0\) đến \(n-1\) | \(n-i\) |
| Giảm biến đếm \(k\) về 0 | \(k\) |
| Chia đôi khoảng tìm kiếm | Số phần tử còn trong khoảng |
| Thuật toán Euclid | Số dư dương ở bước hiện tại |

Hàm biến thiên phải được chứng minh giảm trong mọi nhánh có thể tiếp tục vòng lặp. Chỉ quan sát rằng “có vẻ nhỏ dần” là chưa đủ.

## 12. Bất biến và bộ ba Hoare

Với vòng lặp while B do C, một quy tắc Hoare thường dùng là:

\[
\frac{\{I\land B\}\ C\ \{I\}}
{\{I\}\ \text{while }B\text{ do }C\ \{I\land\neg B\}}.
\]

Trong đó:

- \(I\) là bất biến.
- \(B\) là điều kiện tiếp tục lặp.
- \(C\) là thân vòng lặp.

Quy tắc này diễn tả hai nghĩa vụ:

- Nếu bất biến đúng và điều kiện lặp đúng, chạy thân vòng lặp sẽ giữ bất biến.
- Khi vòng lặp kết thúc, bất biến vẫn đúng và điều kiện lặp sai.

Để có tính đúng đắn toàn phần, cần chứng minh thêm vòng lặp kết thúc bằng hàm biến thiên.

Với chương trình có nhiều lệnh, ta có thể ghép các bộ ba Hoare theo quy tắc tuần tự. Cách tiếp cận này biến chứng minh thuật toán thành các nghĩa vụ cục bộ có thể kiểm tra.

## 13. Chứng minh thuật toán đệ quy bằng quy nạp

Thuật toán đệ quy giải bài toán bằng cách gọi lại chính nó trên đầu vào nhỏ hơn. Quy nạp thường là công cụ tự nhiên để chứng minh tính đúng đắn.

Ví dụ hàm giai thừa:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Đặc tả:

\[
0!=1,\qquad n!=n(n-1)!\quad(n\ge1).
\]

Ta chứng minh factorial(n) trả về \(n!\) với mọi \(n\ge0\).

**Cơ sở:** Với \(n=0\), chương trình trả về 1, đúng bằng \(0!\).

**Bước quy nạp:** Giả sử lời gọi factorial(n-1) trả về \((n-1)!\). Với \(n\ge1\), chương trình trả về:

\[
n\cdot(n-1)!=n!.
\]

Vậy kết quả đúng với \(n\). Theo quy nạp, thuật toán trả về giai thừa chính xác.

Để chứng minh thuật toán đệ quy kết thúc, cần thêm một đối số giảm nghiêm ngặt qua mỗi lời gọi, ở đây là \(n\), và cuối cùng đạt trường hợp cơ sở \(n=0\).

## 14. Cách tìm một bất biến hữu ích

Việc chọn bất biến thường khó hơn việc chứng minh nó. Có thể bắt đầu từ hậu điều kiện rồi suy ngược:

1. **Viết kết quả cần có:** thuật toán phải trả về điều gì?
2. **Xem trạng thái lúc kết thúc:** biến nào sẽ chứa thông tin để suy ra kết quả?
3. **Mở rộng về trạng thái giữa vòng lặp:** thông tin đó cần đúng với phần dữ liệu nào đã xử lý?
4. **Xác định vị trí kiểm tra:** phát biểu bất biến tại đầu hay cuối thân vòng lặp và giữ quy ước nhất quán.
5. **Thử cơ sở:** thay trạng thái trước lần lặp đầu tiên vào mệnh đề.
6. **Thử một bước:** giả sử bất biến đúng, thực hiện một vòng và kiểm tra mệnh đề còn đúng không.
7. **Dùng điều kiện dừng:** kết hợp phủ định điều kiện lặp với bất biến để suy ra hậu điều kiện.
8. **Chọn hàm biến thiên:** nếu cần chứng minh dừng, tìm đại lượng nguyên không âm giảm sau mỗi vòng.

Một bất biến tốt vừa đủ mạnh để suy ra hậu điều kiện, nhưng không quá phức tạp đến mức khó chứng minh duy trì.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ chứng minh bước quy nạp mà quên cơ sở | Không có điểm bắt đầu để suy ra các trường hợp sau | Kiểm tra \(P(n_0)\) trước |
| Dùng giả thiết quy nạp như kết luận cần chứng minh | Lập luận vòng tròn không tạo ra chứng minh | Nêu rõ giả thiết \(P(k)\) và chỉ suy ra \(P(k+1)\) |
| Chọn sai miền chỉ số | Mệnh đề có thể không đúng tại cơ sở đã chọn | Xác định chính xác \(n_0\) và phạm vi kết luận |
| Dùng quy nạp thường khi bước mới phụ thuộc nhiều trường hợp trước | Giả thiết \(P(k)\) có thể không đủ | Dùng quy nạp mạnh nếu cần |
| Chỉ kiểm tra vài ví dụ rồi kết luận tổng quát | Ví dụ hữu hạn không chứng minh mọi trường hợp | Viết cơ sở và bước quy nạp đầy đủ |
| Chọn bất biến không suy ra được hậu điều kiện | Bất biến có thể đúng nhưng quá yếu | Bắt đầu từ hậu điều kiện và suy ngược |
| Không kiểm tra bất biến trước lần lặp đầu | Bất biến sai ngay từ đầu thì không thể dùng | Chứng minh khởi tạo |
| Chỉ chứng minh khởi tạo mà quên duy trì | Vòng lặp có thể phá vỡ tính chất | Chứng minh từng bước giữ bất biến |
| Nhầm kết thúc vòng lặp với chứng minh thuật toán dừng | Điều kiện dừng chỉ cho biết điều gì đúng nếu vòng lặp dừng | Dùng hàm biến thiên giảm nghiêm ngặt |
| Dùng hàm biến thiên có thể âm hoặc không giảm | Không loại trừ được vòng lặp vô hạn | Chọn số nguyên không âm và chứng minh giảm |
| Bỏ qua điều kiện đầu vào | Chứng minh có thể chỉ đúng với một phần dữ liệu | Nêu tiền điều kiện rõ ràng |
| Không xét trường hợp mảng rỗng hoặc kích thước biên | Thuật toán có thể truy cập phần tử không tồn tại | Đưa điều kiện không rỗng vào tiền điều kiện hoặc xử lý riêng |

## 16. Bài tập tự kiểm tra

**Câu 1.** Phát biểu hai bước của quy nạp toán học.

**Câu 2.** Phân biệt quy nạp thường và quy nạp mạnh.

**Câu 3.** Dùng quy nạp chứng minh:

\[
1+3+5+\cdots+(2n-1)=n^2,\qquad n\ge1.
\]

**Câu 4.** Quy nạp cấu trúc phù hợp với những đối tượng nào trong khoa học máy tính?

**Câu 5.** Bất biến vòng lặp là gì? Nêu ba nghĩa vụ chứng minh cơ bản.

**Câu 6.** Với vòng lặp tính tổng từ 1 đến \(n\), hãy viết một bất biến tại đầu mỗi lần kiểm tra điều kiện.

**Câu 7.** Vì sao chứng minh bất biến không tự động chứng minh vòng lặp kết thúc?

**Câu 8.** Hàm biến thiên cần có hai tính chất gì để chứng minh vòng lặp dừng?

**Câu 9.** Trong tìm kiếm nhị phân, bất biến nào giúp chứng minh không bỏ sót giá trị cần tìm?

**Câu 10.** Phân biệt tính đúng đắn từng phần và tính đúng đắn toàn phần.

### Gợi ý đáp án

1. Chứng minh mệnh đề ở trường hợp cơ sở; sau đó giả sử \(P(k)\) đúng và chứng minh \(P(k+1)\).
2. Quy nạp thường giả sử một trường hợp ngay trước; quy nạp mạnh giả sử tất cả trường hợp trước đó.
3. Cơ sở \(n=1\): \(1=1^2\). Giả sử tổng đến \(2k-1\) bằng \(k^2\). Thêm số hạng kế tiếp \(2(k+1)-1=2k+1\): \(k^2+2k+1=(k+1)^2\).
4. Danh sách, cây, biểu thức, công thức logic và các cấu trúc được định nghĩa bằng quy tắc đệ quy.
5. Là mệnh đề được giữ đúng tại một vị trí của vòng lặp; cần chứng minh khởi tạo, duy trì và kết thúc để suy ra hậu điều kiện.
6. \(\text{sum}=\sum_{j=1}^{i-1}j\) và \(1\le i\le n+1\).
7. Bất biến chỉ cho biết tính chất được giữ nếu thực hiện các bước; nó không loại trừ khả năng vòng lặp chạy vô hạn.
8. Giá trị nằm trong một tập được sắp thứ tự tốt, thường là số nguyên không âm; giảm nghiêm ngặt mỗi lần lặp.
9. Nếu giá trị cần tìm tồn tại thì vẫn có ít nhất một vị trí của nó trong khoảng chỉ số hiện tại \([lo,hi]\).
10. Đúng từng phần bảo đảm hậu điều kiện nếu chương trình kết thúc; đúng toàn phần còn bảo đảm chương trình kết thúc.

## Kết luận

Quy nạp toán học chứng minh một tính chất đúng qua các trường hợp được xây dựng từng bước; quy nạp mạnh và quy nạp cấu trúc mở rộng phương pháp này cho các phụ thuộc phức tạp và dữ liệu đệ quy. Bất biến vòng lặp là một mệnh đề được khởi tạo đúng và duy trì sau mỗi lần lặp; kết hợp bất biến với điều kiện dừng giúp suy ra hậu điều kiện. Hàm biến thiên bổ sung chứng minh kết thúc, từ đó phân biệt rõ tính đúng đắn từng phần và toàn phần. Những kỹ thuật này tạo nền tảng cho việc chứng minh công thức, thuật toán lặp, tìm kiếm, duyệt cấu trúc và chương trình đệ quy.
