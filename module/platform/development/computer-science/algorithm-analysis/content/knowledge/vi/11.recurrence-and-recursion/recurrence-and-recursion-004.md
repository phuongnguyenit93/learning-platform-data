# Truy hồi giảm một đơn vị và giảm theo hệ số

Khi phân tích một thuật toán đệ quy, ta thường mô tả thời gian chạy bằng một hệ thức truy hồi. Hệ thức này cho biết chi phí ở kích thước đầu vào hiện tại phụ thuộc vào chi phí của một hoặc nhiều bài toán con nhỏ hơn như thế nào. Hai kiểu giảm kích thước rất phổ biến là **giảm một đơn vị**, chẳng hạn \(n\) thành \(n-1\), và **giảm theo hệ số**, chẳng hạn \(n\) thành \(n/2\) hoặc \(n/b\) với \(b>1\).

Hai kiểu giảm này tạo ra độ sâu đệ quy khác nhau. Nếu mỗi lời gọi chỉ giảm đầu vào đi một đơn vị, có thể cần khoảng \(n\) bước để chạm trường hợp cơ sở. Nếu mỗi lời gọi chia kích thước cho một hệ số cố định, số bước thường chỉ tỷ lệ với \(\log n\). Tuy nhiên, thời gian chạy còn phụ thuộc vào số lời gọi con và công việc thực hiện ở mỗi mức. Vì thế, chỉ nhìn độ sâu đệ quy chưa đủ để kết luận độ phức tạp.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, hệ thức truy hồi giúp chuyển cấu trúc đệ quy thành mô hình chi phí để đánh giá thời gian và bộ nhớ. Bài này so sánh hai kiểu giảm kích thước, giải truy hồi bằng khai triển và tổng, dùng cây đệ quy để cộng chi phí theo mức, và liên hệ kết quả với tìm kiếm, duyệt và chia để trị.

Sau bài học, người học có thể:

- Lập hệ thức truy hồi từ cấu trúc của một thuật toán đệ quy.
- Giải truy hồi giảm một đơn vị bằng cách khai triển và tính tổng.
- Giải truy hồi giảm theo hệ số bằng cách đếm số mức đệ quy.
- Dùng cây đệ quy để phân tích thuật toán có nhiều lời gọi con.
- Phân biệt độ sâu đệ quy với tổng thời gian chạy.
- Xác định trường hợp cơ sở, điều kiện trên kích thước và các giả định cần thiết khi rút gọn.

## 1. Hệ thức truy hồi mô tả điều gì?

Một hệ thức truy hồi cho hàm chi phí \(T(n)\) thường có hai phần:

- **Chi phí tại lời gọi hiện tại**: công việc thực hiện ngoài các lời gọi đệ quy, ký hiệu chẳng hạn \(f(n)\).
- **Chi phí của bài toán con**: một hoặc nhiều lời gọi trên đầu vào nhỏ hơn.

Ví dụ:

\[
T(n)=T(n-1)+c,\qquad T(1)=d
\]

mô tả một lời gọi đệ quy trên đầu vào nhỏ hơn một đơn vị và một lượng công việc hằng số \(c\) ở mỗi lời gọi.

Trong khi đó:

\[
T(n)=T(\lfloor n/2\rfloor)+c,\qquad T(1)=d
\]

mô tả một lời gọi trên bài toán có kích thước xấp xỉ một nửa, cùng một lượng công việc hằng số ở mỗi bước.

Ký hiệu \(T(n)\) có thể đại diện cho số phép toán, thời gian theo một mô hình chi phí hoặc một đại lượng khác. Khi phân tích, cần nêu rõ đang đo đại lượng nào. Bài này giả sử chi phí ở các trường hợp cơ sở là hằng số và \(n\) là số nguyên dương.

Một truy hồi cần đi đến trường hợp cơ sở. Nếu kích thước không giảm hoặc giảm không đủ để cuối cùng chạm trường hợp cơ sở, thuật toán có thể không kết thúc. Việc xác định miền \(n\), phép làm tròn và trường hợp cơ sở là một phần của mô hình, không phải chi tiết có thể bỏ qua.

## 2. Truy hồi giảm một đơn vị

Kiểu truy hồi giảm một đơn vị thường có dạng:

\[
T(n)=T(n-1)+f(n),\qquad T(1)=\Theta(1).
\]

Mỗi lần gọi đệ quy, kích thước giảm từ \(n\) xuống \(n-1\). Sau khoảng \(n-1\) lần giảm, thuật toán đến đầu vào kích thước 1. Vì vậy, độ sâu đệ quy là \(\Theta(n)\).

Khai triển truy hồi:

\[
\begin{aligned}
T(n)
&=T(n-1)+f(n)\\
&=T(n-2)+f(n-1)+f(n)\\
&=T(n-3)+f(n-2)+f(n-1)+f(n)\\
&\ \vdots\\
&=T(1)+\sum_{i=2}^{n}f(i).
\end{aligned}
\]

Như vậy, giải truy hồi giảm một đơn vị thường đưa ta về bài toán tính tổng các chi phí theo từng kích thước. Độ sâu là tuyến tính, nhưng tổng thời gian có thể là tuyến tính, bậc hai hoặc một mức khác tùy \(f(i)\).

### Ví dụ 1: mỗi bước làm công việc hằng số

Xét:

\[
T(n)=T(n-1)+c,\qquad T(1)=d.
\]

Khai triển:

\[
T(n)=d+c(n-1).
\]

Do đó:

\[
T(n)\in\Theta(n).
\]

Đây là mô hình thường gặp khi thuật toán xử lý một phần tử rồi gọi đệ quy cho \(n-1\) phần tử còn lại. Ví dụ, tính giai thừa bằng đệ quy thực hiện một phép nhân ở mỗi lời gọi:

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Có \(n\) lời gọi theo một nhánh, mỗi lời gọi làm công việc hằng số ngoài lời gọi con. Thời gian là \(\Theta(n)\). Nếu mỗi khung lời gọi dùng bộ nhớ hằng số và không có tối ưu hóa đệ quy đuôi, ngăn xếp lời gọi chiếm \(\Theta(n)\) bộ nhớ.

### Ví dụ 2: chi phí mỗi bước tỷ lệ với kích thước

Xét:

\[
T(n)=T(n-1)+n,\qquad T(1)=\Theta(1).
\]

Khai triển cho ta:

\[
T(n)=T(1)+2+3+\cdots+n.
\]

Dùng công thức tổng:

\[
2+3+\cdots+n
=\frac{n(n+1)}2-1.
\]

Vì vậy:

\[
T(n)\in\Theta(n^2).
\]

Một ví dụ tương tự là thuật toán chèn phần tử vào đúng vị trí trong phần đầu mảng đã sắp xếp: ở bước thứ \(i\), có thể phải dịch chuyển hoặc so sánh với \(O(i)\) phần tử. Nếu mỗi bước xử lý gần như toàn bộ phần đã có, tổng chi phí là bậc hai.

### Ví dụ 3: chi phí mỗi bước là logarit

Xét:

\[
T(n)=T(n-1)+\log n.
\]

Khai triển:

\[
T(n)=T(1)+\sum_{i=2}^{n}\log i
=T(1)+\log(n!).
\]

Theo công thức Stirling, \(\log(n!)=\Theta(n\log n)\) với cơ số logarit cố định lớn hơn 1. Do đó:

\[
T(n)\in\Theta(n\log n).
\]

Ví dụ này cho thấy truy hồi giảm một đơn vị không nhất thiết có thời gian \(\Theta(n)\). Độ sâu có thể là \(\Theta(n)\), nhưng nếu mỗi mức làm công việc tăng theo \(n\), tổng chi phí sẽ lớn hơn.

## 3. Truy hồi giảm theo hệ số

Một truy hồi giảm theo hệ số thường có dạng:

\[
T(n)=T(\lfloor n/b\rfloor)+f(n),
\qquad b>1,
\]

với trường hợp cơ sở tại một kích thước hằng số. Mỗi lời gọi giảm kích thước khoảng \(b\) lần.

Sau \(k\) lần gọi, kích thước xấp xỉ:

\[
\frac{n}{b^k}.
\]

Ta dừng khi kích thước không vượt quá một hằng số, tức:

\[
\frac{n}{b^k}\le c
\]

với \(c\) là hằng số. Suy ra:

\[
k\ge\log_b(n/c).
\]

Vì bỏ qua hằng số trong phân tích tiệm cận, độ sâu đệ quy là:

\[
\Theta(\log n).
\]

Khai triển truy hồi cho ta:

\[
T(n)=T(1)+
f(n)+f(n/b)+f(n/b^2)+\cdots
\]

cho đến khi đối số đạt kích thước cơ sở. Tổng thời gian phụ thuộc vào tổng chi phí trên các mức, không chỉ số mức.

### Ví dụ 1: mỗi bước làm công việc hằng số

Xét:

\[
T(n)=T(\lfloor n/2\rfloor)+c,\qquad T(1)=d.
\]

Mỗi lần gọi, đầu vào giảm một nửa. Số mức là khoảng \(\log_2 n\), mỗi mức làm công việc hằng số. Do đó:

\[
T(n)=d+c\lfloor\log_2 n\rfloor
\in\Theta(\log n).
\]

Tìm kiếm nhị phân có cấu trúc này: sau mỗi phép so sánh, thuật toán loại bỏ một nửa đoạn tìm kiếm còn lại. Mỗi bước chỉ cần một lượng công việc hằng số để so sánh và chọn nửa tiếp theo, nên thời gian xấu nhất là \(\Theta(\log n)\).

### Ví dụ 2: chi phí mỗi bước tỷ lệ với kích thước hiện tại

Xét:

\[
T(n)=T(n/2)+n,\qquad T(1)=\Theta(1)
\]

và giả sử \(n\) là lũy thừa của 2 để viết gọn. Khai triển:

\[
\begin{aligned}
T(n)
&=n+T(n/2)\\
&=n+\frac n2+T(n/4)\\
&=n+\frac n2+\frac n4+\cdots+1+T(1).
\end{aligned}
\]

Tổng các số hạng tạo thành cấp số nhân:

\[
n+\frac n2+\frac n4+\cdots+1<2n.
\]

Do đó:

\[
T(n)\in\Theta(n).
\]

Số mức là \(\Theta(\log n)\), nhưng tổng công việc không phải \(n\log n\), vì chi phí mỗi mức giảm theo cấp số nhân. Mức đầu tiên có chi phí lớn nhất và tổng các mức còn lại bị chặn bởi một bội hằng số của \(n\).

### Ví dụ 3: chi phí mỗi bước tỷ lệ với bình phương kích thước

Xét:

\[
T(n)=T(n/2)+n^2.
\]

Khai triển:

\[
T(n)=n^2+\frac{n^2}{4}+\frac{n^2}{16}+\cdots+\Theta(1).
\]

Đây là cấp số nhân có công bội \(1/4\), nên tổng nhỏ hơn một hằng số nhân \(n^2\). Do đó:

\[
T(n)\in\Theta(n^2).
\]

Kết quả vẫn cùng bậc với chi phí ở mức đầu tiên vì các mức sau nhỏ nhanh.

## 4. So sánh trực tiếp hai kiểu giảm

| Đặc điểm | Giảm một đơn vị | Giảm theo hệ số cố định |
|---|---|---|
| Kích thước bài toán con | \(n-1\) | \(\lfloor n/b\rfloor\), với \(b>1\) |
| Số mức đệ quy | \(\Theta(n)\) | \(\Theta(\log n)\) |
| Chi phí mỗi mức hằng số | \(\Theta(n)\) | \(\Theta(\log n)\) |
| Tổng chi phí nếu mỗi mức có chi phí tỷ lệ kích thước hiện tại | \(\Theta(n^2)\) | \(\Theta(n)\) với một lời gọi con |
| Ví dụ điển hình | Tính giai thừa đệ quy, xử lý từng phần tử | Tìm kiếm nhị phân |
| Bộ nhớ ngăn xếp nếu mỗi frame có kích thước hằng số | \(\Theta(n)\) | \(\Theta(\log n)\) |

Bảng giả sử mỗi lời gọi chỉ tạo một lời gọi con và các chi phí được nêu tương ứng với mô hình đơn giản. Nếu có nhiều lời gọi con, tổng thời gian có thể tăng mạnh dù mỗi nhánh đều giảm theo hệ số.

Điểm cần nhớ là **độ sâu đệ quy đo số lời gọi đồng thời trên một nhánh**, còn **thời gian chạy đo tổng công việc của tất cả các lời gọi**. Một cây đệ quy có thể nông nhưng rất rộng; khi đó độ sâu nhỏ không có nghĩa tổng thời gian nhỏ.

## 5. Dùng cây đệ quy khi có nhiều lời gọi con

Khi một lời gọi tạo ra nhiều bài toán con, ta có thể biểu diễn các lời gọi bằng cây đệ quy. Mỗi nút là một lời gọi; chi phí tại nút là phần công việc ngoài các lời gọi con. Tổng thời gian là tổng chi phí của tất cả nút.

Xét:

\[
T(n)=2T(n/2)+1.
\]

Mỗi nút tạo hai bài toán con có kích thước một nửa và làm thêm công việc hằng số. Ở mức \(i\):

- Có \(2^i\) nút.
- Mỗi nút có kích thước \(n/2^i\).
- Tổng chi phí tại mức là \(2^i\), vì mỗi nút tốn hằng số.

Cây có khoảng \(\log_2 n\) mức và khoảng \(n\) lá. Tổng số nút của cây nhị phân đầy đủ này là \(\Theta(n)\), nên:

\[
T(n)\in\Theta(n).
\]

So sánh với:

\[
T(n)=T(n/2)+1,
\]

truy hồi chỉ có một nhánh, số nút là \(\Theta(\log n)\), nên thời gian là \(\Theta(\log n)\). Cùng giảm kích thước theo hệ số, nhưng số lời gọi con khác nhau dẫn đến tổng thời gian khác nhau.

### Ví dụ: Merge Sort

Merge Sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai nửa đã sắp xếp. Truy hồi thời gian là:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở mỗi mức của cây đệ quy, tổng kích thước các mảng con vẫn là \(n\), nên tổng công việc trộn ở mỗi mức là \(\Theta(n)\). Có \(\Theta(\log n)\) mức trước khi đến các mảng kích thước 1. Vì vậy:

\[
T(n)\in\Theta(n\log n).
\]

Cây đệ quy giải thích trực quan vì sao kết quả là \(n\log n\): mỗi mức tốn tuyến tính và có logarit số mức.

## 6. Phân biệt độ sâu, số lời gọi và bộ nhớ ngăn xếp

Ba đại lượng thường bị nhầm lẫn:

- **Độ sâu đệ quy**: số lời gọi tối đa đang hoạt động đồng thời trên một nhánh từ lời gọi ban đầu đến trường hợp cơ sở.
- **Tổng số lời gọi**: số nút trong toàn bộ cây đệ quy.
- **Bộ nhớ ngăn xếp cực đại**: tổng dung lượng các khung lời gọi còn sống đồng thời trên nhánh sâu nhất, cộng thêm phần quản lý cần thiết.

Nếu mỗi khung lời gọi dùng \(O(1)\) bộ nhớ và chỉ có một nhánh thực thi tuần tự, bộ nhớ ngăn xếp thường cùng bậc với độ sâu. Nhưng tổng số lời gọi có thể lớn hơn nhiều.

Ví dụ, với:

\[
T(n)=2T(n/2)+1,
\]

tổng số lời gọi là \(\Theta(n)\), nhưng độ sâu chỉ \(\Theta(\log n)\). Nếu hai lời gọi con được thực thi lần lượt và sau khi một lời gọi con kết thúc, khung của nó được giải phóng trước khi lời gọi còn lại chạy, bộ nhớ ngăn xếp có thể là \(O(\log n)\), không phải \(O(n)\).

Nếu hai nhánh được thực thi song song, các khung và dữ liệu trung gian của nhiều nhánh có thể cùng tồn tại. Khi đó bộ nhớ đỉnh có thể lớn hơn đáng kể và cần phân tích theo lịch thực thi cũng như cách quản lý công việc.

## 7. Cách giải truy hồi bằng khai triển

Phương pháp khai triển (iteration hoặc expansion) thay thế truy hồi lặp đi lặp lại cho đến khi nhìn thấy một tổng quen thuộc.

### Các bước

1. Viết truy hồi và điều kiện cơ sở.
2. Thay \(T(n-1)\) hoặc \(T(n/b)\) bằng biểu thức truy hồi tương ứng.
3. Khai triển vài bước để nhận ra quy luật.
4. Viết tổng tổng quát.
5. Xác định số hạng cuối cùng hoặc số mức.
6. Tính tổng hoặc chặn tổng bằng bất đẳng thức.
7. Kết hợp cận trên và cận dưới để kết luận \(\Theta\) khi có đủ cơ sở.

### Mẫu giảm một đơn vị

Với:

\[
T(n)=T(n-1)+f(n),
\]

sau \(k\) lần khai triển:

\[
T(n)=T(n-k)+\sum_{i=0}^{k-1}f(n-i).
\]

Chọn \(k=n-1\) để đối số về 1:

\[
T(n)=T(1)+\sum_{j=2}^{n}f(j).
\]

### Mẫu giảm theo hệ số

Với:

\[
T(n)=T(n/b)+f(n),
\]

sau \(k\) lần khai triển:

\[
T(n)=T(n/b^k)+\sum_{i=0}^{k-1}f(n/b^i).
\]

Chọn \(k\) sao cho \(n/b^k\) đạt kích thước cơ sở. Khi đó \(k=\Theta(\log_b n)\), và ta cần tính tổng các chi phí theo cấp số nhân hoặc theo dạng khác.

Nếu có phép làm tròn, đối số thực tế là \(\lfloor n/b\rfloor\) hoặc \(\lceil n/b\rceil\). Các phép làm tròn thường không thay đổi bậc tiệm cận trong những truy hồi chuẩn này, nhưng phải giữ chúng khi chứng minh chính xác trường hợp cơ sở hoặc tính số bước.

## 8. Cận trên và cận dưới của tổng

Khi khai triển, đôi khi ta không cần tính chính xác tổng mà chỉ cần chặn nó.

Với cấp số nhân có công bội \(r\), \(0<r<1\):

\[
1+r+r^2+\cdots+r^k
\le\frac{1}{1-r}.
\]

Vì tổng bị chặn bởi một hằng số, ta có thể suy ra:

\[
n+nr+nr^2+\cdots+nr^k=O(n).
\]

Để chứng minh cận dưới \(\Omega(n)\), chỉ cần nhận thấy số hạng đầu tiên đã là \(n\). Kết hợp hai phía:

\[
n+nr+\cdots=\Theta(n).
\]

Với tổng tăng dần như:

\[
1+2+\cdots+n,
\]

ta có công thức chính xác \(n(n+1)/2\), nên tổng thuộc \(\Theta(n^2)\). Với tổng logarit:

\[
\sum_{i=2}^{n}\log i=\log(n!),
\]

công thức Stirling cho cận \(\Theta(n\log n)\).

Hãy chọn công cụ phù hợp với dạng tổng: công thức tổng số học, cấp số nhân, tích phân, hoặc cận từng nhóm. Sau khi tìm được \(O\), nếu cần kết luận \(\Theta\), đừng quên chứng minh thêm một cận dưới cùng bậc.

## 9. Liên hệ với thuật toán cụ thể

| Thuật toán hoặc cấu trúc | Truy hồi/mô hình | Thời gian điển hình |
|---|---|---|
| Tính giai thừa đệ quy | \(T(n)=T(n-1)+\Theta(1)\) | \(\Theta(n)\) |
| Tìm kiếm nhị phân | \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\) |
| Tính tổng bằng cách cộng từng phần tử theo đệ quy | \(T(n)=T(n-1)+\Theta(1)\) | \(\Theta(n)\) |
| Duyệt và xử lý phần còn lại với chi phí tuyến tính mỗi bước | \(T(n)=T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) |
| Merge Sort | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Chia đôi, mỗi nút chỉ làm việc hằng số và có hai nhánh | \(T(n)=2T(n/2)+\Theta(1)\) | \(\Theta(n)\) |

Các truy hồi trong bảng là mô hình hóa đơn giản. Một cài đặt cụ thể có thể có chi phí cấp phát, sao chép, kiểm tra điều kiện hoặc xử lý đầu ra khác. Cần lập truy hồi từ chính cấu trúc thuật toán đang phân tích.

### Ví dụ: tìm kiếm nhị phân

Giả sử mảng đã được sắp xếp. Mỗi bước so sánh phần tử giữa với khóa cần tìm và loại bỏ một nửa miền tìm kiếm. Mã giả:

    function binary_search(A, target, left, right):
        if left > right:
            return NOT_FOUND

        mid = floor((left + right) / 2)

        if A[mid] == target:
            return mid
        if target < A[mid]:
            return binary_search(A, target, left, mid - 1)
        return binary_search(A, target, mid + 1, right)

Ở mỗi lời gọi, chỉ có tối đa một lời gọi đệ quy tiếp theo và kích thước miền còn lại giảm khoảng một nửa. Do đó:

\[
T(n)=T(n/2)+\Theta(1)=\Theta(\log n).
\]

Nếu cài đặt đệ quy, độ sâu ngăn xếp là \(O(\log n)\). Nếu cài đặt lặp bằng vòng lặp, thuật toán có thể dùng \(O(1)\) bộ nhớ phụ ngoài mảng đầu vào.

### Ví dụ: xử lý tuần tự từng phần tử

Một hàm đệ quy có thể xử lý phần tử hiện tại rồi gọi chính nó với phần còn lại:

    function process(A, n):
        if n == 0:
            return
        handle(A[n - 1])
        process(A, n - 1)

Nếu hàm xử lý phần tử tốn thời gian hằng số, ta có:

\[
T(n)=T(n-1)+\Theta(1)=\Theta(n).
\]

Nếu mỗi lời gọi xử lý thêm một đoạn có độ dài tỷ lệ với \(n\), truy hồi có thể thành \(T(n)=T(n-1)+\Theta(n)\), dẫn đến \(\Theta(n^2)\). Cấu trúc lời gọi giống nhau nhưng chi phí tại mỗi mức khác nhau sẽ tạo ra kết quả khác nhau.

## 10. Những biến thể cần chú ý

### Giảm một đơn vị nhưng có nhiều nhánh

Một truy hồi như:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1)
\]

khác với \(T(n)=T(n-1)+f(n)\), vì mỗi lời gọi tạo ra hai nhánh có thể lặp lại nhiều trạng thái. Nếu không lưu kết quả đã tính, số lời gọi có thể tăng theo cấp số nhân. Memoization hoặc quy hoạch động có thể giảm số lần giải lặp lại các trạng thái.

### Giảm theo hệ số nhưng có nhiều nhánh

Truy hồi:

\[
T(n)=2T(n/2)+\Theta(n)
\]

có hai bài toán con ở mỗi nút. Không thể kết luận \(\Theta(\log n)\) chỉ vì mỗi nhánh giảm một nửa. Cần cộng chi phí của mọi nút ở mỗi mức. Với Merge Sort, tổng chi phí mỗi mức là \(\Theta(n)\) và có \(\Theta(\log n)\) mức, nên tổng thời gian là \(\Theta(n\log n)\).

### Kích thước con không giảm đều

Một thuật toán có thể giảm kích thước theo các bước không cố định, chẳng hạn \(n\) thành \(n-1\) ở một số lần gọi và thành \(n/2\) ở lần khác. Khi đó cần mô tả chính xác quan hệ kích thước và phân tích số bước tối đa hoặc tổng chi phí trên đường đi bất lợi.

### Trường hợp tốt nhất và xấu nhất

Nếu số bước giảm phụ thuộc dữ liệu, độ sâu đệ quy có thể khác nhau giữa các đầu vào cùng kích thước. Ví dụ, Quicksort có thể chia mảng khá cân bằng hoặc rất lệch tùy chốt và dữ liệu. Khi đó phải lập truy hồi cho trường hợp đang xét, hoặc phân tích kỳ vọng nếu chọn chốt ngẫu nhiên.

## 11. Các lỗi thường gặp

**Nhầm số mức với tổng thời gian.** Truy hồi \(T(n)=2T(n/2)+1\) có độ sâu \(\Theta(\log n)\), nhưng tổng số lời gọi là \(\Theta(n)\). Cần tính tất cả các nhánh.

**Cho rằng giảm theo hệ số luôn là \(O(\log n)\).** Chỉ truy hồi một nhánh với chi phí hằng số mỗi mức mới có tổng thời gian \(\Theta(\log n)\). Chi phí mỗi mức hoặc số nhánh có thể làm tổng tăng cao hơn.

**Cho rằng giảm một đơn vị luôn là \(O(n)\).** Nếu chi phí ở bước \(n\) là \(\Theta(n)\), tổng là \(\Theta(n^2)\); nếu là \(\Theta(\log n)\), tổng là \(\Theta(n\log n)\).

**Bỏ qua điều kiện cơ sở.** Truy hồi cần giá trị ban đầu để xác định hàm. Nếu không nêu điều kiện cơ sở, lời giải thường chưa hoàn chỉnh.

**Không xử lý phép làm tròn.** Kích thước bài toán là số nguyên. Dùng \(\lfloor n/2\rfloor\) hoặc \(\lceil n/2\rceil\) khi mô tả chính xác, rồi giải thích vì sao phép làm tròn không làm đổi bậc tiệm cận nếu áp dụng được.

**Bỏ qua chi phí ngoài lời gọi đệ quy.** So sánh, sao chép mảng, trộn, cấp phát hoặc ghi kết quả có thể chi phối \(f(n)\). Hãy đếm chúng trước khi lập truy hồi.

**Nhầm bộ nhớ ngăn xếp với tổng số lời gọi.** Các lời gọi con chạy tuần tự có thể tái sử dụng phần lớn ngăn xếp; tổng số lời gọi lớn không nhất thiết đồng nghĩa với bộ nhớ ngăn xếp lớn cùng bậc.

## 12. Quy trình lập và giải truy hồi

Khi phân tích thuật toán đệ quy, hãy thực hiện theo thứ tự:

1. **Xác định kích thước đầu vào.** \(n\) là số phần tử, số đỉnh, độ dài chuỗi hay một đại lượng khác?
2. **Đếm lời gọi con.** Mỗi lời gọi tạo một hay nhiều bài toán con?
3. **Xác định kích thước con.** Giảm một đơn vị, giảm theo hệ số hay thay đổi theo dữ liệu?
4. **Đếm công việc tại nút hiện tại.** Bao gồm so sánh, sao chép, trộn, cấp phát và thao tác đầu ra.
5. **Viết điều kiện cơ sở.** Xác định chi phí khi kích thước đạt ngưỡng nhỏ.
6. **Khai triển truy hồi.** Viết vài bước, nhận dạng tổng hoặc cây đệ quy.
7. **Tính tổng chi phí.** Dùng tổng số học, cấp số nhân, cận hoặc công thức phù hợp.
8. **Phân tích bộ nhớ riêng.** Đếm độ sâu nhánh, kích thước khung lời gọi và dữ liệu tạm còn sống đồng thời.
9. **Nêu rõ trường hợp.** Tốt nhất, xấu nhất, trung bình hay kỳ vọng nếu cấu trúc đệ quy phụ thuộc đầu vào hoặc ngẫu nhiên.

## 13. Tự kiểm tra cách hiểu

**Tình huống 1.** Với \(T(n)=T(n-1)+3\) và \(T(1)=2\), thời gian có bậc nào? Khai triển cho \(T(n)=2+3(n-1)\), nên \(T(n)\in\Theta(n)\).

**Tình huống 2.** Với \(T(n)=T(n-1)+n\), vì sao kết quả là \(\Theta(n^2)\)? Vì tổng chi phí là \(1+2+\cdots+n=n(n+1)/2\), có bậc hai.

**Tình huống 3.** Với \(T(n)=T(n/2)+1\), cần khoảng bao nhiêu lời gọi để đến trường hợp cơ sở? Khoảng \(\log_2 n\), nên thời gian là \(\Theta(\log n)\).

**Tình huống 4.** Với \(T(n)=T(n/2)+n\), tại sao thời gian là \(\Theta(n)\) chứ không phải \(\Theta(n\log n)\)? Vì chi phí mỗi mức là \(n,n/2,n/4,\ldots\), tổng cấp số nhân bị chặn bởi \(2n\).

**Tình huống 5.** Với \(T(n)=2T(n/2)+1\), độ sâu là \(\Theta(\log n)\) nhưng thời gian là \(\Theta(n)\). Điều gì tạo ra khác biệt? Có hai nhánh ở mỗi nút, nên số nút toàn cây tăng theo số lá, xấp xỉ \(n\).

**Tình huống 6.** Một thuật toán có độ sâu đệ quy \(\Theta(n)\), mỗi khung lời gọi dùng \(O(1)\) byte theo mô hình đơn giản. Bộ nhớ ngăn xếp có thể là bao nhiêu? \(\Theta(n)\), vì có tuyến tính số khung lời gọi cùng tồn tại trên nhánh sâu nhất.

## Kết luận

Truy hồi giảm một đơn vị thường tạo ra \(\Theta(n)\) mức, còn truy hồi giảm theo hệ số cố định thường tạo ra \(\Theta(\log n)\) mức. Tổng thời gian được quyết định bởi cả số nhánh và chi phí tại từng mức: giảm một đơn vị với chi phí hằng số cho \(\Theta(n)\), giảm theo hệ số với một nhánh và chi phí hằng số cho \(\Theta(\log n)\), còn chia đôi thành hai nhánh với chi phí tuyến tính mỗi mức có thể cho \(\Theta(n\log n)\). Hãy lập truy hồi từ cấu trúc thuật toán, khai triển thành tổng hoặc cây đệ quy, rồi phân tích bộ nhớ ngăn xếp riêng với tổng số lời gọi.