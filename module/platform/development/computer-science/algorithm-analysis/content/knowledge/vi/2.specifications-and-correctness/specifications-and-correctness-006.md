# Quy nạp để chứng minh tính đúng của thuật toán đệ quy

*Chương: Đặc tả và tính đúng*

Một thuật toán đệ quy giải quyết bài toán bằng cách đưa bài toán về một hoặc nhiều bài toán nhỏ hơn, gọi lại chính nó trên các bài toán đó rồi kết hợp kết quả. Cách viết này thường ngắn gọn, nhưng để kết luận thuật toán đúng, ta phải chứng minh rằng mọi lời gọi đều nhận dữ liệu hợp lệ, các trường hợp cơ sở trả kết quả chính xác và bước đệ quy bảo toàn điều cần chứng minh.

Quy nạp toán học là công cụ tự nhiên cho công việc này. Ý tưởng cốt lõi là chứng minh mệnh đề đúng ở trường hợp nhỏ nhất, sau đó chứng minh rằng nếu mệnh đề đúng với những trường hợp nhỏ hơn thì nó cũng đúng với trường hợp đang xét. Khi ghép lập luận quy nạp với một đại lượng giảm nghiêm ngặt trong mỗi lời gọi, ta có thể chứng minh cả kết quả lẫn việc thuật toán kết thúc.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module xem xét tính đúng đắn cùng với thời gian và bộ nhớ của thuật toán, sử dụng đặc tả, ký pháp tiệm cận, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời đánh giá cận dưới, độ khó, xử lý song song, chi phí I/O và đo thực nghiệm. Trong bài này, trọng tâm là lập luận hình thức để biết một thuật toán đệ quy có thực hiện đúng đặc tả hay không trước khi phân tích hiệu năng của nó.

## 1. Đặc tả bài toán là điểm bắt đầu của chứng minh

Không thể chứng minh một thuật toán đúng nếu chưa nói rõ nó phải làm gì. Một đặc tả cơ bản gồm:

- **Tiền điều kiện (precondition):** điều kiện phải đúng đối với dữ liệu trước khi thuật toán chạy.
- **Hậu điều kiện (postcondition):** điều kiện kết quả phải thỏa mãn khi thuật toán kết thúc.
- **Kết quả được phép:** với bài toán có nhiều đáp án hợp lệ, cần nói rõ thuật toán được phép trả về đáp án nào.

Ta có thể viết đặc tả dưới dạng bộ ba Hoare:

\[
\{P\}\ A\ \{Q\}
\]

Trong đó \(P\) là tiền điều kiện, \(A\) là thuật toán và \(Q\) là hậu điều kiện. Cách viết này có nghĩa: nếu \(P\) đúng trước khi chạy \(A\), và \(A\) kết thúc, thì \(Q\) đúng sau khi chạy.

Ví dụ, đặc tả hàm tính giai thừa có thể là:

- Tiền điều kiện: \(n\) là số nguyên không âm.
- Hậu điều kiện: hàm trả về \(n!\), với \(0!=1\) và \(n!=n(n-1)!\) khi \(n>0\).

Đặc tả hàm tìm kiếm trong mảng tăng dần có thể là:

- Tiền điều kiện: mảng \(a\) đã được sắp xếp không giảm; hai chỉ số \(lo\) và \(hi\) thỏa \(0\le lo\le hi\le |a|\).
- Hậu điều kiện: trả về một chỉ số \(i\) trong đoạn đang xét sao cho \(a[i]=x\), nếu có phần tử phù hợp; trả về \(-1\) khi không có phần tử bằng \(x\) trong đoạn.

Đặc tả phải phù hợp với phạm vi của lời gọi. Nếu hàm đệ quy chỉ xử lý một đoạn con, hậu điều kiện cần nói về đoạn con đó, không tự động khẳng định điều gì về toàn bộ mảng.

## 2. Quy nạp toán học và cách dùng trong lập trình

Quy nạp toán học chứng minh một mệnh đề \(P(n)\) cho mọi số nguyên \(n\) từ một giá trị bắt đầu \(n_0\).

### 2.1. Quy nạp đơn

Một chứng minh quy nạp đơn có hai phần:

1. **Cơ sở quy nạp:** chứng minh \(P(n_0)\) đúng.
2. **Bước quy nạp:** với một \(k\ge n_0\) tùy ý, giả sử \(P(k)\) đúng và chứng minh \(P(k+1)\) đúng.

Khi cả hai phần được chứng minh, suy ra \(P(n)\) đúng với mọi \(n\ge n_0\).

Giả thiết \(P(k)\) trong bước quy nạp được gọi là **giả thiết quy nạp**. Ta được phép dùng nó để chứng minh trường hợp kế tiếp, nhưng không được giả định luôn điều cần chứng minh cho \(k+1\).

### 2.2. Quy nạp mạnh

Trong quy nạp mạnh, để chứng minh \(P(n)\), ta giả sử \(P(j)\) đúng với mọi \(j\) thỏa \(n_0\le j<n\), rồi chứng minh \(P(n)\). Cơ sở quy nạp có thể cần nhiều trường hợp, tùy vào cách thuật toán giảm kích thước bài toán.

Quy nạp mạnh hữu ích khi một lời gọi đệ quy có thể chuyển từ \(n\) đến nhiều kích thước nhỏ hơn, không nhất thiết chỉ đến \(n-1\). Ví dụ, một hàm có thể gọi với \(n-2\) và \(n-3\); để chứng minh kết quả tại \(n\), ta cần biết các trường hợp nhỏ hơn tương ứng đều đúng.

Quy nạp đơn và quy nạp mạnh có sức mạnh logic tương đương trong phạm vi số nguyên không âm, nhưng cách trình bày khác nhau có thể làm một chứng minh dễ đọc hơn.

### 2.3. Chọn mệnh đề quy nạp

Mệnh đề \(P(n)\) phải mô tả chính xác điều ta muốn chứng minh về lời gọi có kích thước \(n\). Một mệnh đề quá yếu có thể không đủ để suy ra hậu điều kiện ở bước kết hợp; một mệnh đề quá mạnh có thể sai dù thuật toán vẫn đúng.

Ví dụ, với hàm tính tổng \(n\) phần tử đầu tiên của mảng, mệnh đề phù hợp là:

\[
P(n):\quad sum(a,n)=\sum_{i=0}^{n-1}a[i]
\]

Mệnh đề này nói về đúng phần đầu có \(n\) phần tử. Nó cho phép ta dùng kết quả của lời gọi với \(n-1\) để chứng minh kết quả với \(n\).

## 3. Khuôn mẫu chứng minh thuật toán đệ quy

Với một hàm đệ quy nhận tham số kích thước \(n\), có thể tổ chức chứng minh theo trình tự sau.

**Bước 1 — Phát biểu đặc tả.** Nêu tiền điều kiện, hậu điều kiện, miền giá trị của tham số và ý nghĩa của kết quả trả về.

**Bước 2 — Chọn mệnh đề quy nạp.** Đặt \(P(n)\) là phát biểu rằng lời gọi với kích thước \(n\), khi thỏa tiền điều kiện, trả về kết quả thỏa hậu điều kiện.

**Bước 3 — Chứng minh các trường hợp cơ sở.** Kiểm tra từng nhánh không gọi đệ quy. Đối chiếu trực tiếp kết quả trả về với đặc tả.

**Bước 4 — Nêu giả thiết quy nạp.** Giả sử các lời gọi trên những kích thước nhỏ hơn thích hợp đều đúng. Nếu chỉ có một lời gọi \(n-1\), quy nạp đơn thường đủ; nếu có nhiều kích thước nhỏ hơn, dùng quy nạp mạnh.

**Bước 5 — Kiểm tra lời gọi đệ quy.** Chứng minh đối số của mỗi lời gọi thỏa tiền điều kiện và có kích thước thuộc phạm vi giả thiết quy nạp.

**Bước 6 — Chứng minh bước kết hợp.** Dùng kết quả đúng từ các lời gọi con và logic của phần còn lại để suy ra hậu điều kiện cho bài toán hiện tại.

**Bước 7 — Chứng minh kết thúc.** Chọn một đại lượng nguyên không âm, thường gọi là hàm biến thiên hoặc thước đo (measure), rồi chứng minh nó giảm nghiêm ngặt trong mỗi lời gọi đệ quy. Một dãy số nguyên không âm giảm nghiêm ngặt không thể kéo dài vô hạn.

Hai phần cuối có vai trò khác nhau: bước kết hợp chứng minh kết quả đúng nếu lời gọi kết thúc; thước đo giảm chứng minh lời gọi không tiếp tục vô hạn.

## 4. Tính đúng từng phần và tính đúng toàn phần

Trong chứng minh chương trình, cần phân biệt hai thuộc tính:

- **Tính đúng từng phần (partial correctness):** nếu thuật toán kết thúc trên đầu vào thỏa tiền điều kiện thì kết quả thỏa hậu điều kiện.
- **Tính đúng toàn phần (total correctness):** thuật toán kết thúc trên mọi đầu vào thỏa tiền điều kiện và kết quả khi kết thúc thỏa hậu điều kiện.

Quy nạp trên kích thước đầu vào thường được dùng để chứng minh tính đúng từng phần. Để có tính đúng toàn phần, cần thêm lập luận kết thúc, chẳng hạn chứng minh tham số đệ quy giảm về một trường hợp cơ sở.

Một hàm có thể tính đúng mỗi khi nó trả về nhưng vẫn không phải thuật toán đúng toàn phần nếu có đầu vào khiến nó đệ quy mãi. Ngược lại, một hàm luôn kết thúc nhưng trả về kết quả sai cũng không đúng. Vì vậy, không được gộp hai yêu cầu này thành một bước kiểm tra.

## 5. Ví dụ 1: Chứng minh hàm tính giai thừa

Xét hàm:

~~~python
def giai_thua(n):
    if n == 0:
        return 1
    return n * giai_thua(n - 1)
~~~

### Đặc tả

- Tiền điều kiện: \(n\in\mathbb{N}\), tức \(n\ge 0\).
- Hậu điều kiện: hàm trả về \(n!\).
- Định nghĩa toán học: \(0!=1\); với \(n>0\), \(n!=n(n-1)!\).

### Chứng minh bằng quy nạp

Đặt \(P(n)\): lời gọi **giai_thua(n)** trả về \(n!\).

**Cơ sở \(n=0\).** Khi \(n=0\), hàm đi vào nhánh cơ sở và trả về \(1\). Theo định nghĩa, \(0!=1\). Do đó \(P(0)\) đúng.

**Bước quy nạp.** Giả sử \(P(k)\) đúng với một số nguyên \(k\ge0\), nghĩa là lời gọi **giai_thua(k)** trả về \(k!\). Xét đầu vào \(k+1\). Vì \(k+1>0\), hàm trả về:

\[
(k+1)\cdot giai\_thua(k)
=(k+1)\cdot k!
=(k+1)!
\]

Đẳng thức cuối đúng theo định nghĩa giai thừa. Vì vậy \(P(k+1)\) đúng.

Theo quy nạp, hàm trả về \(n!\) với mọi \(n\ge0\), miễn là lời gọi kết thúc.

### Chứng minh kết thúc

Chọn thước đo \(m(n)=n\). Với \(n>0\), lời gọi tiếp theo nhận \(n-1\), là số nguyên không âm nhỏ hơn \(n\). Sau hữu hạn lần giảm, tham số đạt \(0\) và hàm dừng ở nhánh cơ sở. Vì vậy hàm kết thúc trên mọi đầu vào thỏa tiền điều kiện.

Ta đã chứng minh cả kết quả lẫn sự kết thúc, nên hàm đúng toàn phần theo đặc tả đã nêu.

### Điều gì xảy ra nếu thiếu điều kiện đầu vào?

Nếu cho phép \(n<0\), lời gọi \(n-1\) tiếp tục làm giá trị âm nhỏ hơn và không bao giờ đạt \(0\). Lập luận kết thúc không còn đúng. Đây là lý do tiền điều kiện không phải phần trang trí: nó xác định miền đầu vào mà chứng minh có hiệu lực.

## 6. Ví dụ 2: Chứng minh hàm tính tổng tiền tố mảng

Xét hàm trả về tổng của \(n\) phần tử đầu tiên trong mảng:

~~~python
def tong_tien_to(a, n):
    if n == 0:
        return 0
    return tong_tien_to(a, n - 1) + a[n - 1]
~~~

### Đặc tả

- Tiền điều kiện: \(a\) là một mảng có thể đọc; \(0\le n\le |a|\).
- Hậu điều kiện: kết quả bằng tổng các phần tử có chỉ số từ \(0\) đến \(n-1\).

\[
P(n):\quad tong\_tien\_to(a,n)
=\sum_{i=0}^{n-1}a[i]
\]

Với \(n=0\), tổng rỗng được quy ước bằng \(0\).

### Chứng minh

**Cơ sở \(n=0\).** Hàm trả về \(0\). Tổng của đoạn rỗng cũng bằng \(0\), nên \(P(0)\) đúng.

**Bước quy nạp.** Giả sử \(P(k)\) đúng với \(0\le k<|a|\). Xét \(n=k+1\). Vì \(n>0\), hàm gọi **tong_tien_to(a, k)** rồi cộng thêm \(a[k]\). Theo giả thiết quy nạp:

\[
\begin{aligned}
tong\_tien\_to(a,k+1)
&=tong\_tien\_to(a,k)+a[k]\\
&=\sum_{i=0}^{k-1}a[i]+a[k]\\
&=\sum_{i=0}^{k}a[i]
\end{aligned}
\]

Đó chính là tổng của \(k+1\) phần tử đầu tiên. Do đó \(P(k+1)\) đúng.

**Kết thúc.** Thước đo \(m(n)=n\) giảm từ \(n\) xuống \(n-1\), luôn không âm trong miền tiền điều kiện. Sau hữu hạn lần gọi, \(n=0\). Vậy hàm đúng toàn phần.

Ví dụ này còn cho thấy vì sao phải kiểm tra chỉ số: trong nhánh đệ quy, \(n>0\) và \(n\le |a|\), nên \(0\le n-1<|a|\). Phần tử \(a[n-1]\) luôn nằm trong mảng.

## 7. Ví dụ 3: Chứng minh tìm kiếm nhị phân đệ quy

Tìm kiếm nhị phân tận dụng tính chất mảng đã sắp xếp để loại bỏ một nửa khoảng tìm kiếm sau mỗi bước. Để tránh nhầm lẫn ở hai đầu đoạn, ta biểu diễn khoảng bằng đoạn nửa mở \([lo,hi)\): có chứa chỉ số \(lo\), nhưng không chứa \(hi\).

~~~python
def tim_nhi_phan(a, x, lo, hi):
    if lo == hi:
        return -1

    mid = (lo + hi) // 2
    if a[mid] == x:
        return mid
    if a[mid] < x:
        return tim_nhi_phan(a, x, mid + 1, hi)
    return tim_nhi_phan(a, x, lo, mid)
~~~

### Đặc tả

- Tiền điều kiện: \(a\) được sắp xếp không giảm; \(0\le lo\le hi\le |a|\).
- Hậu điều kiện: nếu hàm trả về \(r\ne-1\), thì \(lo\le r<hi\) và \(a[r]=x\); nếu hàm trả về \(-1\), không có chỉ số \(i\) trong \([lo,hi)\) thỏa \(a[i]=x\).
- Nếu có nhiều phần tử bằng \(x\), bất kỳ chỉ số phù hợp nào trong đoạn đều được chấp nhận.

Đặt \(P(n)\) là phát biểu hàm trả về kết quả thỏa hậu điều kiện khi đoạn tìm kiếm có độ dài \(n=hi-lo\), với tiền điều kiện đã cho.

### Cơ sở quy nạp

Khi \(n=0\), ta có \(lo=hi\), nên đoạn tìm kiếm rỗng. Không có chỉ số nào trong đoạn có giá trị \(x\). Hàm trả về \(-1\), đúng với hậu điều kiện. Vì vậy \(P(0)\) đúng.

### Bước quy nạp

Giả sử \(P(j)\) đúng với mọi độ dài \(j<n\). Xét một đoạn có độ dài \(n>0\). Khi đó \(lo<hi\), nên:

\[
lo\le mid=\left\lfloor\frac{lo+hi}{2}\right\rfloor<hi
\]

Hàm đọc được \(a[mid]\) vì chỉ số giữa nằm trong đoạn hợp lệ.

Có ba trường hợp:

**Trường hợp 1: \(a[mid]=x\).** Hàm trả về \(mid\). Ta đã biết \(lo\le mid<hi\) và \(a[mid]=x\), nên hậu điều kiện đúng.

**Trường hợp 2: \(a[mid]<x\).** Vì mảng không giảm, mọi chỉ số \(i\le mid\) đều có \(a[i]\le a[mid]<x\). Do đó không thể có đáp án ở phần từ \(lo\) đến \(mid\). Nếu có phần tử bằng \(x\) trong đoạn ban đầu, nó phải nằm trong đoạn \([mid+1,hi)\). Hàm gọi đệ quy trên đúng đoạn này.

Độ dài đoạn mới là:

\[
hi-(mid+1)<hi-lo=n
\]

Đoạn mới vẫn nằm trong mảng và vẫn có thứ tự không giảm. Theo giả thiết quy nạp, lời gọi con trả về một chỉ số hợp lệ nếu có đáp án trong đoạn mới, và trả về \(-1\) nếu không có. Vì phần bị loại không thể chứa \(x\), kết quả đó cũng đúng cho đoạn ban đầu.

**Trường hợp 3: \(a[mid]>x\).** Vì mảng không giảm, mọi chỉ số \(i\ge mid\) đều có \(a[i]\ge a[mid]>x\). Không thể có đáp án tại hoặc bên phải \(mid\). Nếu có đáp án trong đoạn ban đầu, nó phải nằm trong \([lo,mid)\). Hàm gọi đệ quy trên đoạn này.

Độ dài đoạn mới là:

\[
mid-lo<hi-lo=n
\]

Đoạn mới vẫn hợp lệ và được sắp xếp. Theo giả thiết quy nạp, kết quả của lời gọi con thỏa hậu điều kiện cho đoạn mới. Vì phần bị loại không thể chứa \(x\), kết quả cũng đúng cho đoạn ban đầu.

Ba trường hợp bao phủ mọi khả năng so sánh giữa \(a[mid]\) và \(x\). Do đó \(P(n)\) đúng. Theo quy nạp mạnh, hàm trả kết quả đúng với mọi đoạn hợp lệ.

### Chứng minh kết thúc

Chọn thước đo \(m=hi-lo\). Khi \(m=0\), hàm dừng. Khi \(m>0\), lời gọi tiếp theo nhận một đoạn ngắn hơn nghiêm ngặt, như đã chứng minh trong hai trường hợp đệ quy. Độ dài luôn là số nguyên không âm, nên không thể giảm mãi. Hàm kết thúc.

Vì vậy, tìm kiếm nhị phân đệ quy đúng toàn phần theo đặc tả. Chứng minh này cũng giải thích vì sao phải dùng đúng đoạn nửa mở ở cả hai lời gọi: nếu thay đổi một đầu mút sai, ta có thể bỏ sót phần tử hoặc tạo lời gọi có cùng độ dài, làm hỏng tính đúng hoặc lập luận kết thúc.

## 8. Quy nạp mạnh cho đệ quy có nhiều lời gọi con

Một hàm có thể gọi đệ quy trên nhiều kích thước nhỏ hơn. Ví dụ, số Fibonacci được định nghĩa:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\quad(n\ge2)
\]

Hàm tương ứng:

~~~python
def fibonacci(n):
    if n == 0:
        return 0
    if n == 1:
        return 1
    return fibonacci(n - 1) + fibonacci(n - 2)
~~~

Đặt \(P(n)\): **fibonacci(n)** trả về \(F(n)\).

- Cơ sở: với \(n=0\), hàm trả \(0=F(0)\); với \(n=1\), hàm trả \(1=F(1)\).
- Giả thiết quy nạp mạnh: giả sử \(P(j)\) đúng với mọi \(0\le j<n\).
- Bước quy nạp: với \(n\ge2\), cả \(n-1\) và \(n-2\) đều nhỏ hơn \(n\). Theo giả thiết, hai lời gọi trả về \(F(n-1)\) và \(F(n-2)\). Hàm cộng chúng, thu được \(F(n)\) theo định nghĩa.

Để chứng minh kết thúc, dùng thước đo \(n\). Khi \(n\ge2\), cả hai lời gọi đều có đối số nhỏ hơn \(n\) và không âm. Các nhánh cuối cùng đạt \(0\) hoặc \(1\), vì thế hàm kết thúc.

Đây là chứng minh tính đúng, không phải chứng minh hiệu năng tốt. Hàm trên gọi lại nhiều bài toán con giống nhau, nên thời gian chạy có thể tăng rất nhanh. Quy nạp chứng minh kết quả trả về là Fibonacci; nó không tự chứng minh thuật toán có thời gian hoặc bộ nhớ tối ưu. Có thể cải thiện hiệu năng bằng cách lưu kết quả đã tính hoặc dùng vòng lặp, nhưng đó là một câu hỏi phân tích khác.

## 9. Quy nạp trên cấu trúc dữ liệu đệ quy

Không phải lúc nào kích thước bài toán cũng là một số nguyên đơn giản như \(n\). Khi thuật toán đệ quy xử lý cây, danh sách liên kết hoặc biểu thức lồng nhau, ta có thể dùng **quy nạp cấu trúc**.

Một cây nhị phân thường được định nghĩa đệ quy:

- Cây rỗng là một cây.
- Một nút cùng với cây con trái và cây con phải là một cây.

Để chứng minh một thuộc tính \(P(T)\) cho mọi cây nhị phân:

1. Chứng minh \(P(T)\) đúng với cây rỗng.
2. Giả sử \(P(L)\) và \(P(R)\) đúng cho hai cây con trái và phải.
3. Chứng minh \(P(T)\) đúng khi tạo cây mới có gốc và hai cây con \(L,R\).

Ví dụ, hàm đếm số nút có thể được định nghĩa:

~~~python
def dem_nut(root):
    if root is None:
        return 0
    return 1 + dem_nut(root.left) + dem_nut(root.right)
~~~

Mệnh đề cần chứng minh là hàm trả về số nút trong cây. Với cây rỗng, hàm trả \(0\), đúng với số nút. Với cây không rỗng, giả sử hai lời gọi trên cây con trả về đúng số nút tương ứng. Cây hiện tại có một nút gốc, nên tổng số nút bằng \(1\) cộng số nút cây trái và số nút cây phải. Hàm trả đúng giá trị đó.

Để chứng minh kết thúc, dùng số nút của cây làm thước đo. Mỗi cây con có ít nút hơn cây không rỗng ban đầu. Vì số nút là số nguyên không âm, các lời gọi cuối cùng đến cây rỗng.

Quy nạp cấu trúc phù hợp khi hình dạng dữ liệu được xác định bằng các quy tắc xây dựng đệ quy. Nó tránh việc cố ép một cấu trúc phức tạp thành một tham số không phản ánh trực tiếp cách bài toán được chia nhỏ.

## 10. Chứng minh tính đúng của hàm đệ quy phụ trợ

Một thuật toán có thể gồm hàm chính và một hoặc nhiều hàm phụ trợ. Khi đó, nên chứng minh hợp đồng của hàm phụ trợ trước, rồi dùng hợp đồng ấy trong chứng minh hàm chính.

Ví dụ, một hàm sắp xếp có thể gọi hàm trộn hai đoạn đã sắp xếp. Có thể chia chứng minh thành:

- Chứng minh hàm trộn nhận hai dãy đã sắp xếp và tạo ra một dãy đã sắp xếp chứa đúng các phần tử của cả hai dãy.
- Chứng minh hai lời gọi đệ quy sắp xếp đúng hai nửa của đầu vào.
- Dùng tính đúng của hàm trộn để suy ra đoạn hiện tại được sắp xếp và giữ nguyên tập phần tử.
- Chứng minh kích thước các nửa nhỏ hơn đoạn ban đầu và các trường hợp cơ sở xử lý đoạn có không quá một phần tử.

Cách phân rã này làm rõ ranh giới giữa các chứng minh. Không nên dùng câu “hàm trộn hoạt động đúng” nếu tính đúng của nó chưa được thiết lập hoặc được nêu thành một giả thiết có căn cứ.

Nếu hai hàm gọi lẫn nhau, có thể cần chứng minh đồng thời một nhóm mệnh đề. Khi đó, phải nêu rõ các hợp đồng tương ứng và chứng minh mỗi lời gọi chỉ dựa vào những thuộc tính đã được giả định hợp lệ trong lập luận quy nạp chung.

## 11. Hàm biến thiên và quan hệ với hệ thức truy hồi

Trong phân tích thuật toán, hệ thức truy hồi thường mô tả thời gian hoặc số phép toán, chẳng hạn:

\[
T(n)=T(n-1)+O(1)
\]

hoặc:

\[
T(n)=2T(n/2)+O(n)
\]

Đây là mô hình chi phí. Nó không thay thế chứng minh tính đúng. Một thuật toán có thể có hệ thức thời gian đẹp nhưng tính toán sai; một thuật toán đúng có thể rất chậm.

Để chứng minh kết thúc, ta thường dùng một **hàm biến thiên** \(m(x)\) trên trạng thái \(x\), thỏa mãn:

1. \(m(x)\) là số nguyên không âm với mọi trạng thái hợp lệ.
2. Mỗi lần gọi đệ quy, giá trị \(m\) của trạng thái mới nhỏ hơn nghiêm ngặt giá trị hiện tại.
3. Khi trạng thái đạt một giá trị cơ sở, thuật toán không gọi đệ quy nữa.

Ví dụ:

| Thuật toán | Thước đo có thể chọn | Vì sao giảm? |
|---|---|---|
| Giai thừa đệ quy | \(n\) | Lời gọi mới dùng \(n-1\) |
| Tổng tiền tố mảng | \(n\) | Lời gọi mới xử lý ít hơn một phần tử |
| Tìm kiếm nhị phân | \(hi-lo\) | Mỗi lời gọi giữ một nửa nhỏ hơn của đoạn |
| Đếm nút cây | Số nút trong cây con | Mỗi cây con nhỏ hơn cây hiện tại |
| Fibonacci đệ quy | \(n\) | Các lời gọi dùng \(n-1\) và \(n-2\) |

Không nhất thiết phải chọn đúng kích thước dữ liệu làm thước đo. Điều cần thiết là thước đo có cận dưới, giảm nghiêm ngặt ở mỗi bước đệ quy và không thể giảm vô hạn.

## 12. Các lỗi thường gặp khi viết chứng minh

| Lỗi | Vì sao không hợp lệ | Cách sửa |
|---|---|---|
| Chỉ kiểm tra vài đầu vào nhỏ | Ví dụ chạy thử không chứng minh mọi đầu vào | Dùng cơ sở và bước quy nạp theo kích thước tổng quát |
| Dùng điều cần chứng minh làm giả thiết | Lập luận vòng tròn, không tạo được bước suy diễn | Chỉ giả sử các trường hợp nhỏ hơn theo đúng giả thiết quy nạp |
| Quên kiểm tra tiền điều kiện của lời gọi con | Lời gọi có thể nhận dữ liệu ngoài miền đặc tả | Chứng minh mọi đối số đệ quy vẫn hợp lệ |
| Chỉ chứng minh kết quả, bỏ qua kết thúc | Hàm có thể đệ quy vô hạn | Bổ sung thước đo nguyên không âm giảm nghiêm ngặt |
| Chỉ chứng minh kết thúc | Hàm có thể dừng nhưng trả kết quả sai | Chứng minh hậu điều kiện ở cơ sở và bước quy nạp |
| Bỏ qua một nhánh điều kiện | Một đường thực thi có thể sai mà chứng minh không phát hiện | Liệt kê đầy đủ các trường hợp và chứng minh từng trường hợp |
| Chọn mệnh đề quá yếu | Giả thiết không đủ để suy ra hậu điều kiện ở bước kết hợp | Bổ sung thông tin cần thiết vào mệnh đề quy nạp |
| Nhầm tổng số lời gọi với độ sâu đệ quy | Hai đại lượng mô tả các khía cạnh khác nhau | Phân tích riêng cây lời gọi và số lời gọi đang hoạt động |
| Nhầm chứng minh đúng với chứng minh nhanh | Tính đúng không cho biết chi phí chạy | Sau khi chứng minh đúng, phân tích thời gian và không gian riêng |

Một lỗi phổ biến trong tìm kiếm nhị phân là không làm rõ khoảng đóng hay nửa mở. Nếu đoạn được định nghĩa là \([lo,hi)\), nhánh trái và phải phải tạo ra các đoạn con tương ứng mà không bỏ sót hoặc lặp vô hạn. Viết rõ bất biến về biên giúp tránh lỗi lệch một đơn vị.

## 13. Mẫu trình bày một chứng minh hoàn chỉnh

Khi viết lời giải hoặc tài liệu kỹ thuật, có thể dùng cấu trúc sau:

**Định lý.** Phát biểu chính xác hàm hoặc thuật toán thỏa đặc tả nào và trên miền đầu vào nào.

**Mệnh đề quy nạp.** Định nghĩa \(P(n)\), hoặc \(P(T)\) nếu quy nạp trên cấu trúc.

**Cơ sở.** Liệt kê từng trường hợp cơ sở, kết quả thuật toán và đối chiếu với đặc tả.

**Giả thiết quy nạp.** Nêu rõ những trường hợp nhỏ hơn nào được giả sử đúng.

**Bước quy nạp.** Phân tích từng nhánh của thuật toán. Với mỗi lời gọi con, kiểm tra tiền điều kiện, áp dụng giả thiết quy nạp, rồi suy ra hậu điều kiện cho lời gọi hiện tại.

**Kết thúc.** Chọn thước đo, chứng minh tính không âm và sự giảm nghiêm ngặt, xác định trường hợp dừng.

**Kết luận.** Kết hợp tính đúng từng phần với kết thúc để kết luận tính đúng toàn phần.

Khi một hàm có nhiều tham số, mệnh đề quy nạp có thể được phát biểu theo một đại lượng tổng hợp như độ dài đoạn, số nút cây hoặc tổng kích thước các phần dữ liệu. Cần bảo đảm mọi lời gọi con đều làm đại lượng đó giảm. Nếu một tham số giảm nhưng tham số khác tăng, không thể chỉ nhìn tham số thứ nhất rồi kết luận.

## 14. Bài tập tự kiểm tra

### Bài 1 — Chọn mệnh đề quy nạp

Một hàm nhận mảng \(a\) và số \(n\), trả về phần tử lớn nhất trong \(n\) phần tử đầu tiên. Với \(n>1\), hàm gọi chính nó trên \(n-1\) phần tử rồi so sánh kết quả với \(a[n-1]\). Hãy viết mệnh đề quy nạp phù hợp.

**Đáp án gợi ý:** \(P(n)\): với \(1\le n\le |a|\), hàm trả về một giá trị bằng phần tử lớn nhất trong tập \(\{a[0],\ldots,a[n-1]\}\). Cần có trường hợp cơ sở \(n=1\), trả về \(a[0]\). Ở bước quy nạp, lấy giá trị lớn hơn giữa cực đại của \(n-1\) phần tử đầu và phần tử thứ \(n\).

### Bài 2 — Tìm lỗi trong chứng minh

Một người viết: “Với \(n=0\), hàm trả về đúng. Giả sử hàm đúng với \(n\), vậy hàm đúng với \(n+1\) vì chương trình gọi đệ quy.” Chứng minh này còn thiếu điều gì?

**Đáp án gợi ý:** Câu “vì chương trình gọi đệ quy” chưa chứng minh kết quả. Cần chỉ ra đối số lời gọi là trường hợp nhỏ hơn hợp lệ, áp dụng giả thiết quy nạp cho kết quả lời gọi con, rồi chứng minh phép tính hoặc bước kết hợp tạo ra đúng hậu điều kiện ở \(n+1\). Cũng cần chứng minh lời gọi kết thúc.

### Bài 3 — Chọn thước đo

Một hàm xử lý cây nhị phân bằng cách gọi đệ quy trên cây con trái và cây con phải. Hãy nêu một thước đo chứng minh kết thúc.

**Đáp án gợi ý:** Chọn số nút của cây hiện tại. Với cây không rỗng, mỗi cây con có ít nút hơn cây ban đầu. Số nút là số nguyên không âm và cây rỗng là trường hợp cơ sở.

### Bài 4 — Quy nạp mạnh

Một hàm tính \(G(n)\) với hai trường hợp cơ sở \(G(0)\), \(G(1)\), còn khi \(n\ge2\) thì gọi \(G(n-1)\) và \(G(n-2)\). Nên dùng giả thiết quy nạp nào?

**Đáp án gợi ý:** Quy nạp mạnh thuận tiện: giả sử \(G(j)\) đúng với mọi \(0\le j<n\), rồi dùng hai trường hợp \(n-1\) và \(n-2\) để chứng minh trường hợp \(n\).

### Bài 5 — Tính đúng và hiệu năng

Một hàm Fibonacci đệ quy không lưu kết quả trung gian. Chứng minh quy nạp cho biết điều gì và không cho biết điều gì?

**Đáp án gợi ý:** Chứng minh quy nạp xác nhận hàm trả về đúng số Fibonacci theo định nghĩa. Nó không tự cho biết thời gian chạy hoặc bộ nhớ tối ưu. Muốn đánh giá hiệu năng, cần phân tích số lời gọi, hệ thức thời gian và độ sâu ngăn xếp riêng.

## 15. Kết luận

Quy nạp biến cấu trúc đệ quy của chương trình thành một lập luận có thể kiểm tra: trường hợp cơ sở đúng, các lời gọi nhỏ hơn thỏa đặc tả và bước kết hợp đưa kết quả về đúng yêu cầu của bài toán hiện tại. Quy nạp đơn phù hợp khi kích thước giảm từng đơn vị; quy nạp mạnh thuận tiện khi có nhiều lời gọi trên các kích thước nhỏ hơn; quy nạp cấu trúc phù hợp với cây và dữ liệu được xây dựng đệ quy.

Để chứng minh thuật toán đệ quy đúng toàn phần, cần hai kết quả riêng: tính đúng từng phần và sự kết thúc. Một mệnh đề quy nạp chứng minh kết quả, còn một thước đo nguyên không âm giảm nghiêm ngặt chứng minh các lời gọi không thể kéo dài vô hạn. Sau khi xác lập tính đúng, ta mới có cơ sở đáng tin cậy để phân tích thời gian, bộ nhớ và khả năng mở rộng của thuật toán.
