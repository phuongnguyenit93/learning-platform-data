# Điều kiện cơ sở và tiến triển về bài toán nhỏ hơn

Một thuật toán đệ quy giải quyết bài toán bằng cách gọi lại chính nó trên những đầu vào nhỏ hơn. Ý tưởng này chỉ tạo thành một lời giải đúng khi hai điều được bảo đảm: các trường hợp đơn giản được xử lý trực tiếp, và mỗi bước đệ quy thật sự tiến gần đến một trường hợp đơn giản đó. Nếu thiếu trường hợp cơ sở, hoặc một lời gọi con không nhỏ hơn bài toán hiện tại, chương trình có thể gọi mãi mà không trả kết quả.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta đánh giá tính đúng đắn cùng với thời gian, bộ nhớ, truyền dữ liệu và số phép toán. Bài học này tập trung vào cấu trúc chứng minh của thuật toán đệ quy: xác định miền đầu vào, phát biểu điều kiện cơ sở, chọn thước đo tiến triển, chứng minh quá trình kết thúc và dùng quy nạp để chứng minh kết quả. Những nguyên tắc tương tự cũng áp dụng cho vòng lặp và các thuật toán xử lý cấu trúc dữ liệu hữu hạn.

## 1. Đặc tả bài toán và hợp đồng của hàm

Trước khi viết đệ quy, cần mô tả chính xác hàm phải làm gì. Một đặc tả thường có ba thành phần:

- **Tiền điều kiện (precondition)**: điều kiện mà đầu vào phải thỏa mãn trước khi gọi hàm.
- **Hậu điều kiện (postcondition)**: điều kiện mà kết quả phải thỏa mãn khi hàm kết thúc bình thường.
- **Miền đầu vào**: tập hợp tất cả đầu vào được tiền điều kiện cho phép.

Ta có thể viết hợp đồng của một hàm dưới dạng:

\[
\{P(x)\}\quad F(x)\quad \{Q(x,F(x))\},
\]

trong đó \(P\) là tiền điều kiện và \(Q\) là hậu điều kiện. Mục tiêu là chứng minh rằng với mọi \(x\) thỏa mãn \(P\), hàm kết thúc và kết quả trả về thỏa mãn \(Q\).

Ví dụ, hàm giai thừa có thể có đặc tả:

- Tiền điều kiện: \(n\) là số nguyên không âm.
- Hậu điều kiện: kết quả bằng \(n!=1\cdot2\cdots n\), với \(0!=1\).

Tiền điều kiện rất quan trọng. Nếu ta chứng minh hàm đúng với \(n\ge0\), nhưng chương trình lại được gọi với \(n=-1\), chứng minh đó không áp dụng. Tương tự, nếu hàm tìm kiếm nhị phân giả định mảng đã được sắp xếp, hậu điều kiện của nó không được bảo đảm khi tiền điều kiện này bị vi phạm.

Đặc tả cũng giúp phân biệt hai câu hỏi:

1. **Tính đúng đắn một phần:** nếu hàm kết thúc, kết quả có thỏa mãn hậu điều kiện không?
2. **Tính kết thúc:** hàm có chắc chắn kết thúc với mọi đầu vào hợp lệ không?

Một hàm có thể luôn trả kết quả đúng khi nó trả về, nhưng vẫn không phải thuật toán hoàn chỉnh nếu một số đầu vào hợp lệ khiến nó chạy vô hạn. Tính đúng đắn toàn phần đòi hỏi cả hai điều kiện.

## 2. Vai trò của điều kiện cơ sở

Điều kiện cơ sở (base case) là trường hợp mà hàm có thể trả lời trực tiếp mà không cần gọi lại chính nó. Nó tạo điểm dừng cho quá trình phân rã.

Với giai thừa:

\[
0!=1.
\]

Do đó, hàm đệ quy có thể được viết:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Khi \(n=0\), hàm trả về ngay. Khi \(n>0\), hàm chuyển sang \(n-1\), cuối cùng sẽ đạt 0 nếu mỗi lần gọi đều giảm đúng một đơn vị.

Điều kiện cơ sở phải đáp ứng ba yêu cầu:

1. **Phủ được điểm dừng cần thiết.** Mọi chuỗi phân rã từ đầu vào hợp lệ phải có cách đi đến ít nhất một trường hợp cơ sở.
2. **Trả lời đúng trường hợp đó.** Giá trị trả về phải thỏa mãn đặc tả cho chính đầu vào cơ sở.
3. **Không tạo lời gọi đệ quy không cần thiết.** Nhánh cơ sở phải kết thúc trước khi thực hiện bước đệ quy.

Một bài toán có thể cần nhiều điều kiện cơ sở. Ví dụ dãy Fibonacci thường dùng:

\[
F(0)=0,\qquad F(1)=1.
\]

Hàm đệ quy tương ứng:

~~~text
fib(n):
    if n == 0:
        return 0
    if n == 1:
        return 1
    return fib(n - 1) + fib(n - 2)
~~~

Hai giá trị cơ sở là cần thiết vì nhánh đệ quy dừng khi chỉ số về 0 hoặc 1. Nếu chỉ xử lý \(n=0\), lời gọi \(fib(1)\) sẽ tiếp tục gọi \(fib(0)\) và \(fib(-1)\); miền đầu vào khi đó không còn được xử lý đúng.

### 2.1. Điều kiện cơ sở phải khớp với miền đầu vào

Giả sử hàm nhận số nguyên không âm. Nếu chỉ dừng tại \(n=1\), đầu vào \(n=0\) không được xử lý. Ngược lại, nếu tiền điều kiện là \(n\ge1\), điều kiện cơ sở \(n=1\) có thể phù hợp.

Với mảng, một hàm xử lý đoạn nửa mở \([l,r)\) thường có trường hợp cơ sở \(l\ge r\), tức đoạn rỗng. Nếu bài toán yêu cầu xử lý một phần tử riêng, có thể dùng điều kiện \(r-l\le1\). Chọn điều kiện nào phụ thuộc vào cách chia bài toán và định nghĩa kết quả.

Điều kiện cơ sở không nên được chọn chỉ vì nó làm chương trình dừng trong một ví dụ. Nó phải bao phủ đúng các trường hợp nhỏ nhất có thể xuất hiện theo tiền điều kiện và cách phân rã đã chọn.

## 3. Thước đo tiến triển về bài toán nhỏ hơn

Để chứng minh đệ quy kết thúc, ta cần một đại lượng thể hiện bài toán đang tiến gần đến điểm dừng. Đại lượng đó được gọi là **thước đo tiến triển**, **hàm biến thể** hoặc *ranking function*.

Gọi \(\mu(x)\) là thước đo của trạng thái \(x\). Một lựa chọn phổ biến là số nguyên không âm:

\[
\mu(x)\in\mathbb{N}.
\]

Với mọi trạng thái chưa phải trường hợp cơ sở, mỗi lời gọi đệ quy phải tạo ra trạng thái con \(x'\) sao cho:

\[
\mu(x')<\mu(x).
\]

Vì không có chuỗi giảm vô hạn các số nguyên không âm, quá trình đệ quy không thể tiếp tục mãi. Nó buộc phải đi đến trạng thái không còn tạo lời gọi con, tức trường hợp cơ sở.

Ví dụ với giai thừa, chọn \(\mu(n)=n\). Khi \(n>0\), lời gọi con dùng \(n-1\), và:

\[
\mu(n-1)=n-1<n=\mu(n).
\]

Thước đo này vừa không âm trên miền đầu vào, vừa giảm nghiêm ngặt ở mỗi bước. Hai điều kiện đó tạo thành chứng minh kết thúc.

### 3.1. Giảm nghiêm ngặt quan trọng hơn cảm giác “nhỏ hơn”

Một lời gọi có vẻ đơn giản hơn về mặt mã nguồn chưa chắc có đầu vào nhỏ hơn theo một thước đo hợp lệ. Ví dụ:

~~~text
solve(n):
    if n == 0:
        return
    solve(n)
~~~

Hàm không kết thúc với \(n>0\), vì trạng thái mới vẫn có cùng giá trị \(n\). Không có tiến triển.

Một lỗi khác:

~~~text
solve(n):
    if n == 0:
        return
    solve(n + 1)
~~~

Đầu vào còn lớn hơn sau mỗi lần gọi. Điều kiện cơ sở tồn tại nhưng không thể đạt tới từ \(n>0\).

Với chia nguyên, cần kiểm tra các giá trị biên. Chẳng hạn \(n/2\) theo phép chia lấy phần nguyên chỉ nhỏ hơn \(n\) khi \(n>1\). Nếu trường hợp cơ sở chỉ là \(n=0\), đầu vào \(n=1\) sẽ gọi tiếp \(solve(0)\), nhưng điều này kết thúc sau một bước; còn nếu công thức dùng \(\lceil n/2\rceil\), đầu vào 1 sẽ tiếp tục là 1. Điều kiện cơ sở và phép chia phải được xét cùng nhau.

### 3.2. Thước đo không nhất thiết là kích thước số học

Thước đo có thể là:

- Số phần tử còn phải xử lý.
- Độ dài đoạn con hoặc số bit của một số nguyên.
- Số đỉnh chưa được thăm trong một đồ thị hữu hạn.
- Số phần tử chưa được đưa vào đúng vị trí.
- Số bước còn lại trong một trạng thái.
- Một bộ giá trị được so sánh theo thứ tự từ điển.

Ví dụ, trong DFS trên đồ thị hữu hạn, mỗi lời gọi mới được tạo cho một đỉnh chưa được đánh dấu. Khi đánh dấu đỉnh trước khi gọi đệ quy cho các đỉnh kề, số đỉnh chưa thăm giảm sau mỗi lần khám phá mới. Vì số đỉnh hữu hạn, không thể khám phá vô hạn đỉnh mới.

Với thuật toán Euclid, thước đo phù hợp là số dư hoặc thành phần thứ hai của cặp đối số. Ta sẽ chứng minh cụ thể ở phần ví dụ.

### 3.3. Thứ tự tốt nền

Điều kiện cốt lõi không chỉ là “giá trị giảm”, mà là trạng thái được sắp theo một quan hệ không có chuỗi giảm vô hạn. Quan hệ như vậy được gọi là thứ tự tốt nền (well-founded order).

Các số nguyên không âm với quan hệ nhỏ hơn thông thường là một ví dụ. Một số bài toán cần thước đo phức tạp hơn, chẳng hạn cặp \((a,b)\) được so sánh từ điển:

- \((a',b')\) nhỏ hơn \((a,b)\) nếu \(a'<a\); hoặc
- \(a'=a\) và \(b'<b\).

Nếu cả hai thành phần là số nguyên không âm và mỗi bước giảm theo thứ tự từ điển, ta vẫn có thể chứng minh không tồn tại chuỗi giảm vô hạn. Loại thước đo này hữu ích khi thuật toán có nhiều pha: pha chính giảm \(a\), còn trong cùng một pha thì giảm \(b\).

Trong phần lớn bài tập cơ bản, chọn một số nguyên không âm như độ dài đoạn hoặc số phần tử còn lại là đủ. Nhưng khi thước đo đơn giản không giảm ở mọi nhánh, có thể cần một quan hệ hoặc bộ thước đo phù hợp hơn.

## 4. Chứng minh tính kết thúc và chứng minh tính đúng đắn

Hai chứng minh này có liên hệ nhưng không thay thế cho nhau.

**Chứng minh kết thúc** trả lời: liệu các lời gọi có dừng sau hữu hạn bước không? Ta chỉ ra một thước đo luôn thuộc một tập có thứ tự tốt nền và giảm nghiêm ngặt sau mỗi lời gọi chưa phải cơ sở.

**Chứng minh đúng đắn** trả lời: khi hàm kết thúc, kết quả trả về có đúng với đặc tả không? Ta thường dùng quy nạp theo thước đo hoặc cấu trúc của đầu vào.

Một khuôn mẫu chứng minh cho hàm đệ quy \(F(x)\) như sau:

1. Xác định miền đầu vào \(D\), tiền điều kiện \(P(x)\) và hậu điều kiện \(Q(x,F(x))\).
2. Chứng minh mọi trường hợp cơ sở trong \(D\) trả về kết quả thỏa mãn \(Q\).
3. Với trạng thái chưa phải cơ sở, chứng minh các đối số đệ quy vẫn thuộc miền hợp lệ và có thước đo nhỏ hơn.
4. Giả sử các lời gọi trên trạng thái nhỏ hơn trả về đúng theo đặc tả.
5. Dựa vào giả thiết quy nạp và bước kết hợp, chứng minh kết quả ở trạng thái hiện tại thỏa mãn \(Q\).
6. Kết hợp chứng minh quy nạp với chứng minh kết thúc để kết luận hàm đúng toàn phần.

Ở bước 4, ta không được giả định tùy ý rằng lời gọi con đúng. Giả thiết đó phải gắn với thước đo nhỏ hơn và được bảo đảm bởi nguyên lý quy nạp đã chọn.

## 5. Ví dụ 1: Giai thừa

Xét hàm:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

### Đặc tả

- Miền đầu vào: \(n\in\mathbb{N}\).
- Hậu điều kiện: kết quả bằng \(n!\), trong đó \(0!=1\) và \(n!=n\cdot(n-1)!\) khi \(n>0\).

### Chứng minh kết thúc

Chọn \(\mu(n)=n\). Với \(n=0\), hàm kết thúc ngay. Với \(n>0\), lời gọi con nhận \(n-1\), là số nguyên không âm nhỏ hơn \(n\). Do đó thước đo giảm nghiêm ngặt và không thể giảm vô hạn. Hàm kết thúc với mọi \(n\in\mathbb{N}\).

### Chứng minh đúng đắn bằng quy nạp

- **Cơ sở:** Với \(n=0\), hàm trả về 1. Theo định nghĩa, \(0!=1\), nên kết quả đúng.
- **Bước quy nạp:** Giả sử hàm trả về \((n-1)!\) khi đầu vào là \(n-1\), với \(n>0\). Hàm trả về \(n\cdot factorial(n-1)\). Theo giả thiết quy nạp, giá trị này là \(n\cdot(n-1)!=n!\). Do đó kết quả đúng với \(n\).

Vậy hàm kết thúc và trả về \(n!\) cho mọi số nguyên không âm.

### Độ sâu đệ quy và chi phí

Mỗi lời gọi giảm \(n\) đi một đơn vị, nên có khoảng \(n+1\) lời gọi từ đầu vào \(n\) đến cơ sở. Nếu mỗi lời gọi thực hiện số thao tác hằng số, thời gian là \(\Theta(n)\). Nếu mỗi lời gọi tạo một khung ngăn xếp, độ sâu ngăn xếp là \(\Theta(n)\). Chứng minh tiến triển vì thế cũng giúp ta hiểu giới hạn bộ nhớ của cách cài đặt đệ quy.

## 6. Ví dụ 2: Tìm kiếm nhị phân trên đoạn nửa mở

Cho mảng \(A\) đã được sắp xếp tăng không giảm và giá trị cần tìm \(x\). Ta biểu diễn vùng tìm kiếm bằng đoạn nửa mở \([l,r)\), gồm các chỉ số \(l,l+1,\ldots,r-1\).

~~~text
binarySearch(A, x, l, r):
    if l == r:
        return NOT_FOUND

    mid = l + floor((r - l) / 2)

    if A[mid] == x:
        return mid
    if x < A[mid]:
        return binarySearch(A, x, l, mid)
    return binarySearch(A, x, mid + 1, r)
~~~

Lời gọi ban đầu dùng \([0,n)\), với \(n\) là số phần tử.

### Đặc tả

- Tiền điều kiện: \(A\) được sắp xếp tăng không giảm và \(0\le l\le r\le n\).
- Hậu điều kiện: nếu trả về một chỉ số \(k\), thì \(l\le k<r\) và \(A[k]=x\); nếu trả về NOT_FOUND, không có chỉ số trong đoạn ban đầu chứa \(x\).

### Điều kiện cơ sở

Khi \(l=r\), đoạn tìm kiếm rỗng. Không còn phần tử nào cần kiểm tra, nên trả NOT_FOUND là đúng.

### Thước đo tiến triển

Chọn độ dài đoạn:

\[
\mu(l,r)=r-l.
\]

Nếu đoạn không rỗng thì \(r-l\ge1\). Đặt \(mid=l+\lfloor(r-l)/2\rfloor\).

- Nhánh trái gọi trên \([l,mid)\). Độ dài mới là \(mid-l=\lfloor(r-l)/2\rfloor\), nhỏ hơn độ dài cũ.
- Nhánh phải gọi trên \([mid+1,r)\). Độ dài mới là \(r-mid-1\), cũng nhỏ hơn độ dài cũ.

Do đó, mọi lời gọi đệ quy đều có đoạn ngắn hơn. Độ dài là số nguyên không âm, nên hàm kết thúc.

### Chứng minh đúng đắn

Nếu \(A[mid]=x\), hàm trả về một chỉ số chứa \(x\), thỏa mãn hậu điều kiện.

Nếu \(x<A[mid]\), do mảng đã sắp xếp, mọi phần tử từ \(mid\) trở đi đều lớn hơn hoặc bằng \(A[mid]\), nên không thể bằng \(x\). Nếu \(x\) có trong đoạn hiện tại, nó phải nằm trong \([l,mid)\). Lời gọi đệ quy giữ lại chính vùng có thể chứa \(x\).

Nếu \(x>A[mid]\), mọi phần tử từ \(l\) đến \(mid\) đều nhỏ hơn hoặc bằng \(A[mid]\), nên không thể bằng \(x\). Nếu \(x\) có trong đoạn hiện tại, nó phải nằm trong \([mid+1,r)\). Lời gọi đệ quy cũng giữ lại chính vùng có thể chứa \(x\).

Vì lời gọi con kết thúc và đúng theo giả thiết quy nạp trên đoạn ngắn hơn, kết quả của nó cũng đúng cho đoạn hiện tại. Khi đoạn rỗng, không có phần tử nào thỏa mãn. Như vậy hàm trả về một vị trí hợp lệ nếu tìm thấy, và chỉ trả NOT_FOUND khi giá trị không tồn tại.

### Vì sao dùng đoạn nửa mở?

Đoạn \([l,r)\) có độ dài đúng \(r-l\), đoạn rỗng được biểu diễn bằng \(l=r\), và hai đoạn con không chồng lấn:

\[
[l,mid)\quad\text{và}\quad[mid+1,r)
\]

khi phần tử giữa đã được kiểm tra. Quy ước này làm cho điều kiện cơ sở và thước đo tiến triển rõ ràng, đồng thời giảm lỗi lệch một đơn vị.

## 7. Ví dụ 3: Thuật toán Euclid tìm ước chung lớn nhất

Với hai số nguyên không âm \(a,b\), thuật toán Euclid dùng tính chất:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\qquad b>0.
\]

Hàm đệ quy:

~~~text
gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a mod b)
~~~

### Đặc tả và cơ sở

Tiền điều kiện là \(a\ge0\) và \(b\ge0\). Hậu điều kiện là hàm trả về ước chung lớn nhất không âm của \(a,b\). Khi \(b=0\), mọi số nguyên dương đều chia 0, và ước chung lớn nhất của \(a\) và 0 là \(a\). Vì vậy, trả về \(a\) là đúng.

### Tiến triển

Khi \(b>0\), số dư \(r=a\bmod b\) thỏa mãn:

\[
0\le r<b.
\]

Lời gọi tiếp theo là \(gcd(b,r)\). Chọn thước đo là thành phần thứ hai, \(\mu(a,b)=b\). Sau lời gọi, thước đo mới là \(r\), nhỏ hơn \(b\) và vẫn không âm. Do đó thuật toán kết thúc.

### Tính đúng đắn

Với \(b>0\), một số chia hết cả \(a\) và \(b\) khi và chỉ khi nó chia hết cả \(b\) và \(a\bmod b\). Vì vậy hai cặp có cùng tập ước chung và:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

Theo giả thiết quy nạp, lời gọi nhỏ hơn trả về \(\gcd(b,a\bmod b)\), bằng \(\gcd(a,b)\). Trường hợp \(b=0\) đã được xử lý đúng. Do đó hàm trả về kết quả đúng cho mọi cặp số nguyên không âm.

Ví dụ này cho thấy thước đo tiến triển không nhất thiết là đối số đầu tiên. Nếu chỉ nhìn \(a\), giá trị đó có thể tăng từ \(a\) sang \(b\). Thành phần thứ hai mới là đại lượng giảm nghiêm ngặt.

## 8. Khi một bước tạo nhiều bài toán con

Nhiều thuật toán chia để trị tạo ra hơn một lời gọi con. Chẳng hạn, Merge Sort chia một đoạn thành hai đoạn nhỏ hơn, sắp xếp từng đoạn rồi trộn kết quả.

Với đoạn có độ dài \(n\):

- Nếu \(n\le1\), đoạn đã có thứ tự và là trường hợp cơ sở.
- Nếu \(n>1\), chia thành hai đoạn có độ dài \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\).
- Cả hai độ dài đều nhỏ hơn \(n\), nên mỗi lời gọi con tiến triển.

Chọn \(\mu(n)=n\). Mỗi nhánh trong cây đệ quy có thước đo giảm nghiêm ngặt. Vì mỗi lời gọi tạo hữu hạn lời gọi con và mọi nhánh có độ sâu hữu hạn, cây đệ quy có hữu hạn nút.

Để chứng minh đúng đắn, dùng quy nạp theo độ dài đoạn:

1. Đoạn có không quá một phần tử đã được sắp xếp.
2. Giả sử hai lời gọi con sắp xếp đúng hai đoạn nhỏ hơn.
3. Bước trộn nhận hai đoạn đã sắp xếp và tạo một đoạn chứa đúng các phần tử ban đầu theo thứ tự không giảm.
4. Vì vậy, đoạn kết quả được sắp xếp đúng.

Điều kiện “hai lời gọi con nhỏ hơn” chứng minh quá trình phân rã kết thúc; tính chất của thao tác trộn chứng minh kết quả được tạo ra đúng. Hai lập luận đảm nhiệm hai vai trò khác nhau.

Nếu một thuật toán tạo \(k\) lời gọi con, ta phải kiểm tra **tất cả** các nhánh có thước đo nhỏ hơn và thuộc miền hợp lệ. Chỉ chứng minh một nhánh giảm là chưa đủ nếu một nhánh khác có thể lặp lại trạng thái cũ.

## 9. Tiến triển trong thuật toán lặp

Vòng lặp không gọi lại chính nó bằng lời gọi hàm, nhưng cũng cần một đại lượng chứng minh rằng nó sẽ dừng. Đại lượng này thường được gọi là biến thể vòng lặp (loop variant).

Một chứng minh kết thúc vòng lặp thường có ba phần:

1. Biến thể có giá trị trong một tập có thứ tự tốt nền, thường là số nguyên không âm.
2. Nếu điều kiện lặp còn đúng, mỗi lượt làm biến thể giảm nghiêm ngặt.
3. Khi biến thể không thể giảm thêm mà vẫn nằm trong miền giá trị, điều kiện lặp phải trở thành sai.

Ví dụ:

~~~text
while n > 0:
    n = n - 1
~~~

Chọn biến thể \(\mu=n\). Với \(n>0\), mỗi lượt giảm \(n\) đi 1. Vì \(n\) là số nguyên không âm, vòng lặp dừng tại \(n=0\).

Để chứng minh vòng lặp trả kết quả đúng, ta thường cần thêm **bất biến vòng lặp**: một mệnh đề đúng trước vòng lặp, được duy trì sau mỗi lượt và kết hợp với điều kiện thoát để suy ra hậu điều kiện. Biến thể chứng minh kết thúc; bất biến chứng minh nội dung tính toán. Hai khái niệm tương tự vai trò của tiến triển và quy nạp trong đệ quy.

## 10. Các lỗi thường gặp và cách phát hiện

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Thiếu trường hợp cơ sở | Có thể đệ quy vô hạn | Xét đầu vào nhỏ nhất trong miền hợp lệ |
| Trường hợp cơ sở không phủ miền | Một số đầu vào không đến được nhánh dừng | Liệt kê các giá trị biên và nhánh phân rã |
| Cơ sở trả kết quả sai | Thuật toán sai ngay ở bài toán nhỏ | Đối chiếu trực tiếp với đặc tả |
| Lời gọi con không nhỏ hơn | Không chứng minh được kết thúc | Tính thước đo trước và sau lời gọi |
| Thước đo có thể âm hoặc giảm vô hạn | Lập luận kết thúc không hợp lệ | Chứng minh miền giá trị có thứ tự tốt nền |
| Chỉ một nhánh giảm | Nhánh khác có thể không kết thúc | Kiểm tra từng lời gọi con |
| Giả thiết quy nạp quá yếu | Không đủ thông tin để chứng minh bước kết hợp | Dùng quy nạp mạnh nếu cần |
| Không kiểm tra tiền điều kiện | Kết luận đúng ngoài miền đã chứng minh | Ghi rõ miền đầu vào và các giả định dữ liệu |

Một cách gỡ lỗi hữu ích là lần theo vài đầu vào nhỏ bằng tay. Ví dụ, với \(n=0,1,2\), hãy viết chuỗi lời gọi và thước đo ở từng bước. Việc này thường phát hiện lỗi điều kiện dừng hoặc lệch chỉ số. Tuy nhiên, kiểm thử vài trường hợp không thay thế chứng minh cho mọi đầu vào hợp lệ.

## 11. Mối liên hệ giữa tiến triển và độ phức tạp

Thước đo tiến triển thường cho biết độ sâu tối đa của chuỗi lời gọi, nhưng không tự nó xác định tổng thời gian chạy.

- Nếu mỗi bước giảm \(n\) thành \(n-1\), độ sâu có thể là \(\Theta(n)\).
- Nếu mỗi bước giảm \(n\) thành \(\lfloor n/2\rfloor\), độ sâu thường là \(\Theta(\log n)\).
- Nếu mỗi lời gọi tạo hai bài toán con có kích thước gần \(n/2\), độ sâu là \(\Theta(\log n)\), nhưng tổng số lời gọi có thể là \(\Theta(n)\).

Vì vậy, cần phân biệt **độ sâu đệ quy** với **tổng số lời gọi**. Độ sâu thường liên quan đến ngăn xếp và đường găng; tổng số nút trong cây đệ quy thường liên quan đến tổng công việc. Một cây có nhiều nhánh có thể có độ sâu nhỏ nhưng tổng công việc lớn.

Thước đo tiến triển cũng giúp phát hiện một số vấn đề hiệu năng. Nếu mỗi lần chỉ giảm kích thước một lượng hằng số, độ sâu có thể tuyến tính. Nếu chia đôi được bài toán, độ sâu có thể logarit. Tuy nhiên, lựa chọn phép phân rã còn phải bảo đảm tính đúng đắn và chi phí kết hợp chấp nhận được.

## 12. Mẫu chứng minh có thể áp dụng

Khi viết chứng minh cho một hàm đệ quy, có thể trình bày theo mẫu sau:

**Đặc tả**

- Miền đầu vào: ...
- Tiền điều kiện: ...
- Hậu điều kiện: ...

**Trường hợp cơ sở**

- Điều kiện dừng: ...
- Giá trị trả về: ...
- Vì sao giá trị đó thỏa mãn hậu điều kiện: ...

**Tiến triển và kết thúc**

- Thước đo: \(\mu(x)=...\).
- Miền giá trị của thước đo: ...
- Với mỗi lời gọi chưa phải cơ sở, thước đo mới là ...
- Chứng minh thước đo mới nhỏ hơn nghiêm ngặt và quan hệ giảm không có chuỗi vô hạn.

**Tính đúng đắn**

- Cơ sở quy nạp: ...
- Giả thiết quy nạp trên các đầu vào nhỏ hơn: ...
- Lập luận cho bước kết hợp: ...
- Kết luận hậu điều kiện đúng cho đầu vào hiện tại.

**Tài nguyên**

- Độ sâu đệ quy hoặc số lượt lặp: ...
- Tổng số lời gọi hoặc công việc: ...
- Bộ nhớ phụ và các vùng dữ liệu tồn tại đồng thời: ...

Mẫu này không thay thế lập luận cụ thể. Mỗi chỗ trống phải được điền bằng một điều kiện, một bất đẳng thức hoặc một lý do gắn với thuật toán đang xét.

## 13. Tự kiểm tra

**Câu 1.** Một hàm nhận số nguyên không âm \(n\), dừng khi \(n=0\), và gọi lại với \(n-1\) khi \(n>0\). Thước đo nào chứng minh được hàm kết thúc?

**Đáp án:** \(\mu(n)=n\). Nó là số nguyên không âm và giảm đúng một đơn vị sau mỗi lời gọi chưa phải cơ sở.

**Câu 2.** Vì sao chỉ viết một nhánh if n == 0: return chưa đủ để chứng minh hàm đệ quy kết thúc?

**Đáp án:** Cần chứng minh mọi lời gọi từ đầu vào hợp lệ đều tiến đến nhánh đó. Nếu lời gọi con không giảm hoặc tăng thước đo, điều kiện cơ sở có thể không bao giờ được đạt tới.

**Câu 3.** Trong tìm kiếm nhị phân trên đoạn \([l,r)\), thước đo tự nhiên là gì?

**Đáp án:** Độ dài \(r-l\). Mỗi nhánh giữ lại một đoạn con có độ dài nhỏ hơn đoạn hiện tại.

**Câu 4.** Chứng minh kết thúc có thay thế được chứng minh tính đúng đắn không?

**Đáp án:** Không. Kết thúc chỉ bảo đảm hàm trả về sau hữu hạn bước. Ta còn phải chứng minh giá trị trả về thỏa mãn hậu điều kiện, thường bằng quy nạp.

**Câu 5.** Một lời gọi đệ quy tạo ba lời gọi con. Cần kiểm tra điều gì về thước đo?

**Đáp án:** Mỗi lời gọi con phải nằm trong miền hợp lệ và có thước đo nhỏ hơn nghiêm ngặt theo một thứ tự tốt nền. Một nhánh không tiến triển có thể khiến toàn bộ thuật toán không kết thúc.

**Câu 6.** Trong vòng lặp, biến thể và bất biến có vai trò gì?

**Đáp án:** Biến thể giảm để chứng minh vòng lặp kết thúc. Bất biến được duy trì qua các lượt và giúp suy ra hậu điều kiện khi vòng lặp dừng.

---

Một thuật toán đệ quy đáng tin cậy cần có điểm dừng đúng, bước phân rã tiến triển và bước kết hợp bảo toàn đặc tả. Hãy xác định miền đầu vào trước, chọn thước đo giảm trên một thứ tự tốt nền, chứng minh mọi nhánh đều tiến triển, rồi dùng quy nạp để xác nhận kết quả. Cách lập luận này vừa chứng minh tính đúng đắn toàn phần, vừa cung cấp thông tin về độ sâu đệ quy, số lời gọi và bộ nhớ mà thuật toán cần.
