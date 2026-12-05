# Tìm kiếm nhị phân: số phép so sánh và điều kiện truy cập dữ liệu

Tìm kiếm nhị phân (binary search) tìm một khóa trong dãy đã được sắp xếp bằng cách liên tục loại bỏ một nửa khoảng còn có thể chứa khóa. Mỗi lần lặp chỉ cần kiểm tra phần tử ở giữa khoảng. Vì kích thước khoảng giảm theo cấp số nhân, số lần kiểm tra tăng theo logarit của số phần tử. Tuy nhiên, kết luận \(O(\log n)\) chỉ đúng khi mỗi lần truy cập phần tử giữa và so sánh khóa có chi phí phù hợp với mô hình đang dùng.

Một thuật toán có thể thực hiện \(O(\log n)\) phép so sánh nhưng vẫn không chạy trong \(O(\log n)\) thời gian nếu việc lấy phần tử giữa tốn nhiều thời gian, phép so sánh khóa đắt hoặc mỗi lần truy cập gây một lần đọc đĩa có độ trễ lớn. Vì vậy, phân tích tìm kiếm nhị phân cần tách số phép so sánh, số lần truy cập dữ liệu và chi phí thực tế của mỗi thao tác.

Bài học này thuộc chương **Tìm kiếm và sắp xếp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào cận số phép so sánh, bất biến đúng đắn, điều kiện truy cập ngẫu nhiên, dữ liệu trùng, chi phí bộ nhớ và giới hạn của tìm kiếm nhị phân trên các loại lưu trữ khác nhau.

## 1. Điều kiện tiên quyết: dãy phải được sắp xếp

Tìm kiếm nhị phân chuẩn giả sử dãy có thứ tự đơn điệu. Với thứ tự tăng không giảm:

\[
A[0]\leq A[1]\leq\cdots\leq A[n-1].
\]

Với mỗi phần tử giữa \(A[mid]\):

- Nếu \(A[mid]=x\), ta đã tìm thấy khóa \(x\).
- Nếu \(A[mid]<x\), mọi phần tử ở chỉ số nhỏ hơn hoặc bằng \(mid\) đều nhỏ hơn \(x\); chỉ cần tìm bên phải.
- Nếu \(A[mid]>x\), mọi phần tử ở chỉ số lớn hơn hoặc bằng \(mid\) đều lớn hơn \(x\); chỉ cần tìm bên trái.

Lập luận loại bỏ một nửa chỉ đúng nhờ tính đơn điệu. Nếu dãy chưa được sắp xếp, quan hệ giữa \(A[mid]\) và \(x\) không cho biết các phần tử ở hai phía có thể chứa \(x\) hay không.

Ví dụ, dãy:

~~~text
[2, 5, 8, 12, 16, 23, 38]
~~~

được sắp xếp tăng dần. Nếu tìm \(16\), ta có thể kiểm tra phần tử giữa rồi chỉ tiếp tục ở nửa thích hợp. Nếu đổi thành:

~~~text
[2, 23, 8, 12, 16, 5, 38]
~~~

thì phép so sánh tại vị trí giữa không còn cho phép loại bỏ một nửa dãy.

## 2. Thuật toán tìm kiếm nhị phân trên đoạn đóng

Một phiên bản phổ biến dùng khoảng chỉ số đóng \([left,right]\):

~~~text
BINARY-SEARCH(A, x):
    left = 0
    right = length(A) - 1

    while left <= right:
        mid = left + floor((right - left) / 2)
        value = A[mid]

        if value == x:
            return mid
        else if value < x:
            left = mid + 1
        else:
            right = mid - 1

    return NOT-FOUND
~~~

Nếu tìm thấy, thuật toán trả về một chỉ số có giá trị bằng \(x\). Nếu không tìm thấy, thuật toán trả về kết quả báo vắng mặt.

### 2.1. Vì sao tính mid theo cách này?

Công thức:

\[
mid=left+\left\lfloor\frac{right-left}{2}\right\rfloor
\]

tránh nguy cơ tràn số có thể xảy ra khi tính trực tiếp:

\[
(left+right)/2.
\]

Nếu left và right là số nguyên rất lớn, tổng của chúng có thể vượt miền biểu diễn dù từng chỉ số vẫn hợp lệ. Cách lấy hiệu trước rồi cộng lại thường an toàn hơn, miễn là kiểu số đủ biểu diễn hiệu.

### 2.2. Khi nào vòng lặp dừng?

Nếu left lớn hơn right, đoạn tìm kiếm rỗng. Khi đó không còn chỉ số hợp lệ nào có thể chứa khóa. Thuật toán trả về NOT-FOUND.

Mỗi vòng lặp loại bỏ ít nhất phần tử giữa khỏi khoảng chưa xét:

- Nhánh phải đặt left = mid + 1.
- Nhánh trái đặt right = mid - 1.

Vì thế khoảng giảm nghiêm ngặt và cuối cùng trở thành rỗng hoặc tìm thấy khóa.

## 3. Bất biến vòng lặp và chứng minh đúng đắn

Khi tìm khóa \(x\), ta duy trì bất biến:

> Nếu \(x\) có trong mảng, mọi vị trí có thể chứa \(x\) vẫn nằm trong đoạn chưa xét \([left,right]\).

Một cách phát biểu mạnh hơn với dãy tăng không giảm:

- Mọi chỉ số \(i<left\) đã được loại bỏ vì \(A[i]<x\).
- Mọi chỉ số \(i>right\) đã được loại bỏ vì \(A[i]>x\).

**Khởi tạo:** ban đầu left = 0, right = n - 1; toàn bộ mảng nằm trong đoạn chưa xét, nên không có vị trí nào bị loại sai.

**Duy trì:** đặt mid ở giữa đoạn.

- Nếu \(A[mid]<x\), do mảng tăng không giảm, mọi \(i\leq mid\) đều có \(A[i]\leq A[mid]<x\). Ta có thể đặt left = mid + 1.
- Nếu \(A[mid]>x\), mọi \(i\geq mid\) đều có \(A[i]\geq A[mid]>x\). Ta có thể đặt right = mid - 1.
- Nếu bằng \(x\), trả về mid là đúng.

**Kết thúc:** nếu vòng lặp dừng do left > right, đoạn chưa xét rỗng. Theo bất biến, không còn vị trí nào có thể chứa \(x\), nên kết luận không tìm thấy là đúng.

Chứng minh này dựa vào dãy đã sắp xếp. Nếu điều kiện đầu vào không được bảo đảm, bất biến không được thiết lập và thuật toán không có bảo đảm đúng.

## 4. Số vòng lặp và số phép so sánh

Gọi \(n\) là số phần tử ban đầu. Mỗi vòng lặp giữ lại tối đa khoảng một nửa số phần tử còn lại. Nếu \(N_k\) là kích thước lớn nhất của khoảng sau \(k\) vòng:

\[
N_k\leq\left\lfloor\frac{n}{2^k}\right\rfloor
\]

theo một cận làm tròn đơn giản. Sau khoảng \(\log_2 n\) vòng, khoảng chỉ còn không quá một phần tử; thêm tối đa một vòng nữa để xử lý hoặc kết thúc.

Với cách đếm chính xác số vòng tối đa của thuật toán đoạn đóng ở trên:

\[
\boxed{h(n)=\lfloor\log_2 n\rfloor+1
=\lceil\log_2(n+1)\rceil,\quad n\geq1.}
\]

Nếu \(n=0\), không có vòng lặp và số phép so sánh bằng 0.

Ví dụ:

| Số phần tử \(n\) | Số vòng tối đa |
|---:|---:|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 7 | 3 |
| 8 | 4 |
| 15 | 4 |
| 16 | 5 |

Mỗi vòng có một lần truy cập phần tử giữa. Vì vậy số lần đọc phần tử trong thuật toán không vượt quá \(h(n)\), nếu giá trị ở vị trí giữa được đọc một lần rồi lưu vào biến cục bộ.

### 4.1. Đếm phép so sánh khóa

Cần nói rõ mô hình đếm.

**Mô hình so sánh ba ngả:** một phép so sánh trả về một trong ba kết quả nhỏ hơn, bằng hoặc lớn hơn. Khi đó mỗi vòng chỉ cần một phép so sánh khóa:

\[
C_{\mathrm{3-way}}(n)\leq h(n).
\]

**Mô hình phép so sánh nhị phân:** mã giả kiểm tra bằng hai biểu thức riêng:

~~~text
if A[mid] == x:
    ...
else if A[mid] < x:
    ...
~~~

Một vòng có thể thực hiện một phép so sánh nếu phép kiểm tra bằng đúng, hoặc hai phép nếu kiểm tra bằng sai rồi mới kiểm tra nhỏ hơn. Do đó:

\[
C_{\mathrm{primitive}}(n)\leq2h(n).
\]

Đây là số phép so sánh quan hệ ở mức ngôn ngữ. Một kiểu dữ liệu có thể cài toán tử so sánh bằng nhiều thao tác máy hoặc nhiều lần đọc bộ nhớ; chi phí thực tế còn phụ thuộc kiểu khóa.

### 4.2. Trường hợp tốt nhất và xấu nhất

- Tốt nhất: phần tử giữa ngay vòng đầu bằng \(x\), cần một lần truy cập và một phép so sánh ba ngả.
- Xấu nhất: thuật toán đi đến độ sâu lớn nhất của cây quyết định, cần \(\Theta(\log n)\) vòng khi \(n\) lớn.
- Không tìm thấy: thuật toán vẫn đi đến một khoảng rỗng; số vòng có thể đạt cận xấu nhất.

Vì thế, với \(n\geq1\):

\[
T_{\mathrm{comparisons}}(n)=\Theta(\log n)
\]

trong trường hợp xấu nhất. Ký hiệu \(O(\log n)\) mô tả cận trên; \(\Omega(\log n)\) mô tả cận dưới cho tìm kiếm so sánh trong trường hợp xấu nhất.

## 5. Ví dụ đếm từng lần kiểm tra

Cho:

~~~text
A = [3, 7, 11, 15, 19, 23, 27, 31]
~~~

Tìm \(23\):

| Lần | left | right | mid | A[mid] | Hành động |
|---:|---:|---:|---:|---:|---|
| 1 | 0 | 7 | 3 | 15 | \(15<23\), chuyển phải |
| 2 | 4 | 7 | 5 | 23 | Tìm thấy |

Thuật toán thực hiện hai lần truy cập phần tử giữa và dừng sau hai vòng.

Tìm \(20\):

| Lần | left | right | mid | A[mid] | Hành động |
|---:|---:|---:|---:|---:|---|
| 1 | 0 | 7 | 3 | 15 | Chuyển phải |
| 2 | 4 | 7 | 5 | 23 | Chuyển trái |
| 3 | 4 | 4 | 4 | 19 | Chuyển phải |

Sau lần thứ ba, left = 5, right = 4; đoạn tìm kiếm rỗng. Thuật toán kết luận \(20\) không có trong mảng.

Ví dụ cho thấy tìm kiếm thành công có thể dừng sớm, còn tìm kiếm thất bại vẫn cần kiểm tra để xác định vị trí mà khóa đáng lẽ xuất hiện.

## 6. Cận dưới: vì sao không thể tốt hơn logarit trong mô hình so sánh?

Giả sử mảng có \(n\) khóa phân biệt và thuật toán chỉ được tìm kiếm bằng cách so sánh khóa cần tìm với các khóa trong mảng. Một kết quả tìm kiếm phải phân biệt:

- \(n\) trường hợp tìm thấy tại mỗi vị trí.
- \(n+1\) khoảng mà khóa có thể nằm giữa hai phần tử liên tiếp hoặc ở hai đầu.

Trong mô hình tìm kiếm nhị phân bằng các phép so sánh với một khóa ở nút, một phép so sánh có thể kết thúc nếu bằng nhau hoặc chuyển sang một trong hai phía. Một cây quyết định có chiều cao \(h\) chứa tối đa:

\[
1+2+4+\cdots+2^{h-1}=2^h-1
\]

khóa được đặt tại các nút so sánh. Để chứa \(n\) khóa:

\[
n\leq2^h-1
\quad\Longrightarrow\quad
h\geq\lceil\log_2(n+1)\rceil.
\]

Do đó, trong trường hợp xấu nhất cần \(\Omega(\log n)\) phép so sánh. Tìm kiếm nhị phân đạt cận \(O(\log n)\), nên tối ưu theo bậc tiệm cận trong mô hình so sánh này.

Kết luận tối ưu không nói rằng tìm kiếm nhị phân luôn nhanh nhất trên mọi phần cứng. Nó nói rằng không thể cải thiện bậc xấu nhất dưới các giả định của mô hình so sánh.

## 7. Tìm vị trí đầu tiên không nhỏ hơn khóa (lower_bound)

Khi mảng có phần tử trùng lặp, tìm kiếm nhị phân đoạn đóng có thể trả về bất kỳ vị trí nào chứa \(x\). Nhiều bài toán cần vị trí đầu tiên có giá trị không nhỏ hơn \(x\).

Định nghĩa:

\[
lower\_bound(x)=\min\{i\mid A[i]\geq x\},
\]

hoặc \(n\) nếu không có chỉ số nào thỏa mãn.

Ta dùng khoảng nửa mở \([left,right)\):

~~~text
LOWER-BOUND(A, x):
    left = 0
    right = length(A)

    while left < right:
        mid = left + floor((right - left) / 2)

        if A[mid] < x:
            left = mid + 1
        else:
            right = mid

    return left
~~~

Khi vòng lặp kết thúc, left là vị trí đầu tiên mà phần tử không nhỏ hơn \(x\). Nếu kết quả bằng \(n\), mọi phần tử đều nhỏ hơn \(x\).

### 7.1. Bất biến của lower_bound

Trong suốt thuật toán:

- Mọi chỉ số \(i<left\) đều có \(A[i]<x\).
- Mọi chỉ số \(i\geq right\) đều có \(A[i]\geq x\).

Nếu \(A[mid]<x\), do dãy tăng, mọi chỉ số không vượt mid đều nhỏ hơn \(x\), nên tăng left lên mid + 1.

Nếu \(A[mid]\geq x\), mid có thể là đáp án hoặc có đáp án sớm hơn bên trái, nên giảm right về mid.

Khi left = right, hai vùng đã phủ toàn bộ mảng và ranh giới chính là vị trí đầu tiên có giá trị ít nhất \(x\).

### 7.2. Số vòng lặp

Khoảng nửa mở có độ dài:

\[
N=right-left.
\]

Mỗi vòng làm độ dài giảm ít nhất một nửa theo cận trên. Số vòng tối đa vẫn là:

\[
\lceil\log_2(n+1)\rceil.
\]

Sau vòng lặp, nếu cần xác nhận có tìm thấy khóa hay không, kiểm tra thêm:

~~~text
i = LOWER-BOUND(A, x)
found = (i < n and A[i] == x)
~~~

Phép kiểm tra cuối cần tối đa một lần truy cập và một phép so sánh bằng. Vì vậy, số vòng tìm ranh giới và số phép so sánh cuối phải được báo cáo riêng khi đếm chính xác.

## 8. upper_bound và khoảng chứa khóa trùng

Định nghĩa:

\[
upper\_bound(x)=\min\{i\mid A[i]>x\},
\]

hoặc \(n\) nếu không có phần tử lớn hơn \(x\).

Thuật toán gần giống lower_bound, chỉ đổi điều kiện:

~~~text
UPPER-BOUND(A, x):
    left = 0
    right = length(A)

    while left < right:
        mid = left + floor((right - left) / 2)

        if A[mid] <= x:
            left = mid + 1
        else:
            right = mid

    return left
~~~

Nếu có các khóa bằng \(x\), các chỉ số xuất hiện của chúng nằm trong đoạn nửa mở:

\[
[lower\_bound(x),upper\_bound(x)).
\]

Số lần xuất hiện:

\[
count(x)=upper\_bound(x)-lower\_bound(x).
\]

Hai lần tìm ranh giới đều cần \(O(\log n)\) phép so sánh và truy cập phần tử trong mô hình mảng truy cập ngẫu nhiên.

Ví dụ:

~~~text
A = [1, 2, 2, 2, 4, 6, 6, 9]
~~~

Với \(x=2\):

- lower_bound trả về chỉ số 1.
- upper_bound trả về chỉ số 4.
- Các phần tử bằng 2 nằm ở [1, 4).
- Số lần xuất hiện là \(4-1=3\).

## 9. Điều kiện truy cập ngẫu nhiên

Phân tích \(O(\log n)\) thời gian của tìm kiếm nhị phân trên mảng dựa vào hai giả định chính:

1. Có thể lấy phần tử tại chỉ số bất kỳ trong \(O(1)\) thời gian.
2. So sánh hai khóa có chi phí \(O(1)\).

Mảng trong mô hình RAM thường thỏa điều kiện thứ nhất: địa chỉ của \(A[i]\) được tính từ địa chỉ gốc cộng độ lệch \(i\) nhân kích thước phần tử. Không cần đi qua các phần tử trước đó.

Nếu mỗi lần lấy phần tử giữa mất \(O(1)\), và có \(O(\log n)\) lần lấy:

\[
T(n)=O(\log n).
\]

Nếu chi phí truy cập vị trí giữa là \(A(n)\), còn chi phí so sánh khóa là \(C(n)\), mô hình tổng quát hơn là:

\[
T(n)=O(\log n\cdot(A(n)+C(n))).
\]

Đây là cận đơn giản khi mỗi lần truy cập và so sánh có cùng cận trên theo kích thước đầu vào. Nếu chi phí thay đổi theo vị trí hoặc theo mức, cần cộng chi phí từng lần:

\[
T(n)=\sum_{j=1}^{h(n)}
\bigl(A_j+C_j\bigr).
\]

Số phép so sánh logarit không tự động kéo theo thời gian logarit.

## 10. Mảng truy cập ngẫu nhiên và danh sách liên kết

Với mảng:

- Có thể truy cập A[mid] trực tiếp trong \(O(1)\).
- Số lần truy cập là \(O(\log n)\).
- Tổng thời gian tìm kiếm là \(O(\log n)\), nếu so sánh khóa cũng \(O(1)\).

Với danh sách liên kết:

- Muốn đến nút giữa phải đi theo các con trỏ từ một nút đã biết.
- Không có phép tính địa chỉ trực tiếp theo chỉ số.
- Việc tìm nút giữa có thể tốn thời gian tuyến tính theo độ dài đoạn.

Nếu mỗi vòng quét từ đầu đoạn hiện tại đến giữa đoạn, số bước đi có dạng:

\[
\frac n2+\frac n4+\frac n8+\cdots=O(n).
\]

Vì vậy, dù số phép so sánh vẫn là \(O(\log n)\), tổng thời gian truy cập trên danh sách liên kết có thể là \(O(n)\). Nếu mỗi lần lại bắt đầu từ đầu danh sách để tìm vị trí giữa, chi phí còn có thể cao hơn.

Danh sách liên kết không phù hợp để tận dụng tìm kiếm nhị phân như mảng. Nếu cần tìm khóa trong danh sách không có chỉ mục phụ, tìm kiếm tuần tự thường đơn giản và có thời gian \(O(n)\).

## 11. Cây tìm kiếm nhị phân và truy cập theo con trỏ

Trong cây tìm kiếm nhị phân, mỗi phép so sánh tại nút hiện tại cho biết nên đi cây con trái hay phải. Không cần truy cập một chỉ số giữa trong mảng; ta theo con trỏ con của nút.

Nếu cây có chiều cao \(h\), tìm kiếm cần \(O(h+1)\) thời gian. Với cây cân bằng, \(h=O(\log n)\); với cây suy biến, \(h=O(n)\).

Do đó, cần phân biệt:

- **Tìm kiếm nhị phân trên mảng:** yêu cầu truy cập ngẫu nhiên theo chỉ số.
- **Tìm kiếm trong BST:** đi theo liên kết nút, chi phí phụ thuộc chiều cao cây.

Hai thuật toán cùng dùng tính chất thứ tự nhưng có mô hình truy cập dữ liệu khác nhau.

## 12. Chi phí so sánh khóa không phải lúc nào cũng hằng số

Nếu khóa là số nguyên có độ rộng cố định, phép so sánh thường được xem là \(O(1)\) trong mô hình RAM.

Nhưng khóa có thể là:

- Chuỗi ký tự dài.
- Mảng byte hoặc khóa nhị phân có độ dài biến đổi.
- Số nguyên lớn cần nhiều từ máy.
- Bản ghi cần so sánh theo nhiều trường.
- Đối tượng có hàm so sánh tùy chỉnh.

Nếu so sánh hai chuỗi dài tối đa \(k\) ký tự, một phép so sánh có thể tốn \(O(k)\) trong trường hợp xấu nhất, khi phải đọc đến ký tự cuối mới phát hiện khác nhau hoặc xác nhận bằng nhau.

Khi đó:

\[
T(n,k)=O(k\log n)
\]

cho tìm kiếm nhị phân trên mảng có truy cập \(O(1)\), nếu mỗi phép so sánh tốn \(O(k)\).

Nếu độ dài khóa thay đổi theo lần so sánh, nên biểu diễn:

\[
T(n)=\sum_{j=1}^{h(n)}C_j
\]

trong đó \(C_j\) là chi phí so sánh tại lần thứ \(j\).

## 13. Tìm kiếm nhị phân trên bộ nhớ ngoài

Khi mảng quá lớn để nằm trong RAM, một lần truy cập chỉ số giữa có thể gây đọc một khối dữ liệu từ SSD hoặc đĩa. Số phép so sánh vẫn \(O(\log n)\), nhưng số lần đọc khối và độ trễ I/O cần được phân tích riêng.

Nếu mỗi lần thăm một vị trí giữa gây một lần đọc khối chưa có trong bộ đệm, tìm kiếm nhị phân trên tệp có thể cần \(O(\log n)\) lần truy cập khối. Độ trễ của một lần I/O thường lớn hơn nhiều so với một phép so sánh trong RAM.

Một số cấu trúc chuyên cho bộ nhớ ngoài, chẳng hạn B-tree, lưu nhiều khóa trong một nút vừa với một khối. Mỗi lần đi xuống có thể loại bỏ một phần lớn không gian khóa:

\[
T_{\mathrm{I/O}}=O(\log_B n),
\]

trong đó \(B\) biểu diễn số lượng mục hoặc khóa có thể xử lý trong một khối theo mô hình phù hợp.

B-tree giảm số mức phải đọc từ đĩa so với cây nhị phân. Đây là lý do cơ sở dữ liệu thường dùng B-tree hoặc biến thể của nó để lập chỉ mục dữ liệu lớn.

## 14. Cache và tính cục bộ của truy cập

Trên RAM, truy cập mảng theo chỉ số được xem là \(O(1)\), nhưng chi phí thực tế còn phụ thuộc cache CPU:

- Mảng liên tục có tính cục bộ không gian tốt khi quét tuần tự.
- Tìm kiếm nhị phân nhảy qua các vị trí xa nhau, có thể gây cache miss.
- Khi mảng vừa trong cache, chi phí truy cập thường thấp.
- Khi mảng lớn hơn cache, các lần thăm giữa có thể chờ bộ nhớ chính.

Vì vậy, tìm kiếm nhị phân có ít phép so sánh hơn tìm kiếm tuần tự nhưng chưa chắc luôn nhanh hơn trên mảng rất nhỏ. Quét tuyến tính có thể tận dụng vector hóa, tiền nạp và cache tốt hơn.

Một số biến thể như tìm kiếm nhị phân theo nhánh ít hoặc tìm kiếm trên cấu trúc phân tầng có thể giảm chi phí dự đoán nhánh hoặc cache miss trong những môi trường nhất định. Khi chọn biến thể, cần đo trên dữ liệu và phần cứng thực tế.

## 15. Chi phí chuẩn bị dữ liệu đã sắp xếp

Tìm kiếm nhị phân yêu cầu dữ liệu có thứ tự. Nếu dữ liệu ban đầu chưa được sắp xếp, cần tính chi phí sắp xếp:

\[
T_{\mathrm{prepare}}(n)=O(n\log n)
\]

với một thuật toán sắp xếp so sánh hiệu quả điển hình.

Sau đó, mỗi truy vấn tìm kiếm tốn \(O(\log n)\). Với \(q\) truy vấn:

\[
T_{\mathrm{total}}(n,q)
=O(n\log n+q\log n).
\]

Nếu chỉ thực hiện một vài truy vấn, quét tuần tự trên dữ liệu chưa sắp xếp có thể rẻ hơn:

\[
O(qn).
\]

Nếu dữ liệu được truy vấn nhiều lần và ít thay đổi, chi phí sắp xếp ban đầu có thể được phân bổ trên nhiều truy vấn. Nếu dữ liệu thường xuyên được chèn hoặc xóa, việc duy trì thứ tự cũng có chi phí và cần đưa vào mô hình.

### 15.1. Ước lượng điểm hòa vốn

So sánh hai chiến lược ở mức cận:

\[
T_{\mathrm{sort+search}}\approx n\log n+q\log n,
\]

\[
T_{\mathrm{scan}}\approx qn.
\]

Khi \(n\) lớn, sắp xếp rồi tìm kiếm có thể có lợi nếu số truy vấn đủ lớn để bù chi phí chuẩn bị. Đây chỉ là ước lượng tiệm cận; hằng số, phân phối truy vấn, chi phí cập nhật và cache có thể làm điểm hòa vốn thực tế khác.

## 16. Tìm kiếm nhị phân trên một điều kiện đơn điệu

Không nhất thiết phải tìm một khóa có sẵn trong mảng. Tìm kiếm nhị phân còn tìm ranh giới của một điều kiện đơn điệu.

Giả sử hàm Boolean \(P(i)\) có dạng:

~~~text
false false false false true true true true
~~~

Ta muốn tìm chỉ số đầu tiên mà \(P(i)\) đúng. Có thể dùng cùng kỹ thuật lower_bound:

~~~text
FIRST-TRUE(left, right):
    while left < right:
        mid = left + floor((right - left) / 2)

        if P(mid):
            right = mid
        else:
            left = mid + 1

    return left
~~~

Điều kiện quan trọng là tính đơn điệu: một khi \(P(i)\) đúng, mọi chỉ số lớn hơn cũng phải đúng trong miền tìm kiếm. Nếu điều kiện đổi qua lại giữa đúng và sai, không thể loại bỏ một nửa an toàn.

Ví dụ, với bài toán tìm tốc độ xử lý nhỏ nhất đủ hoàn thành công việc trong thời hạn, nếu tốc độ càng lớn thì điều kiện hoàn thành đúng hạn vẫn giữ nguyên, ta có thể tìm ranh giới đầu tiên thỏa mãn bằng tìm kiếm nhị phân trên đáp án.

## 17. Tìm kiếm nhị phân trên đáp án

Một bài toán tối ưu có thể biến thành kiểm tra khả thi:

> Với một giá trị ứng viên \(k\), có tồn tại phương án thỏa điều kiện hay không?

Nếu tính đơn điệu theo \(k\), ta có thể tìm giá trị nhỏ nhất hoặc lớn nhất thỏa điều kiện bằng tìm kiếm nhị phân.

Ví dụ, tìm dung tích tối thiểu \(C\) để chia một dãy công việc theo thứ tự thành không quá \(m\) nhóm. Nếu một dung tích \(C\) đủ khả thi, mọi dung tích lớn hơn cũng khả thi. Ta tìm \(C\) nhỏ nhất bằng cách:

1. Xác định cận dưới và cận trên.
2. Kiểm tra giá trị giữa.
3. Nếu khả thi, thử giảm cận trên.
4. Nếu không khả thi, tăng cận dưới.
5. Dừng tại ranh giới.

Nếu phép kiểm tra khả thi tốn \(F(n)\), tổng thời gian là:

\[
O(F(n)\log R),
\]

trong đó \(R\) là độ rộng miền đáp án. Không được chỉ ghi \(O(\log R)\) mà bỏ chi phí của thủ tục kiểm tra.

## 18. Tìm kiếm nhị phân và nhiều truy vấn độc lập

Một truy vấn tìm kiếm nhị phân tuần tự có phụ thuộc giữa các vòng: vị trí giữa tiếp theo chỉ được xác định sau khi biết kết quả so sánh hiện tại. Do đó, một truy vấn đơn lẻ có độ sâu phụ thuộc \(\Theta(\log n)\).

Nếu có nhiều truy vấn độc lập, ta có thể xử lý chúng song song:

- Mỗi bộ xử lý tìm một khóa trong cùng mảng đã sắp xếp.
- Với \(q\) truy vấn, tổng công việc là \(O(q\log n)\).
- Nếu có đủ bộ xử lý và dữ liệu dùng chung được truy cập hiệu quả, các truy vấn có thể chạy đồng thời.

Tuy nhiên, truy cập đồng thời có thể gây tranh chấp cache hoặc băng thông bộ nhớ. Nếu mảng nằm ngoài bộ nhớ chính, nhiều truy vấn ngẫu nhiên có thể tạo tải I/O lớn. Tính song song không loại bỏ chi phí truy cập dữ liệu.

## 19. Các lỗi biên và kiểu dữ liệu

Một cài đặt đúng cần xử lý:

- Mảng rỗng.
- Chỉ một phần tử.
- Khóa nhỏ hơn mọi phần tử.
- Khóa lớn hơn mọi phần tử.
- Khóa nằm ở đầu hoặc cuối.
- Nhiều phần tử trùng nhau.
- Giá trị chỉ số lớn có nguy cơ tràn số.

Với khoảng đóng, điều kiện left <= right và cập nhật right = mid - 1 phải nhất quán. Với khoảng nửa mở, điều kiện left < right và cập nhật right = mid phải nhất quán. Trộn hai quy ước thường dẫn đến bỏ sót phần tử hoặc vòng lặp vô hạn.

Nếu dùng số thực làm khóa, cần xác định thứ tự so sánh có tính nhất quán. Các giá trị NaN trong nhiều chuẩn dấu phẩy động không tuân theo quan hệ thứ tự thông thường; nếu cho phép chúng, cần định nghĩa một thứ tự tổng hoặc loại bỏ chúng khỏi dữ liệu tìm kiếm.

## 20. So sánh số phép so sánh với số lần truy cập

Trong mảng RAM với khóa số nguyên:

| Đại lượng | Cận xấu nhất |
|---|---:|
| Vòng lặp | \(O(\log n)\) |
| Lần truy cập phần tử giữa | \(O(\log n)\) |
| So sánh khóa ba ngả | \(O(\log n)\) |
| So sánh quan hệ nguyên thủy trong mã hai nhánh | \(O(\log n)\), tối đa khoảng hai lần mỗi vòng |
| Bộ nhớ phụ của phiên bản lặp | \(O(1)\) |

Nếu mỗi lần đọc phần tử có chi phí \(A\), mỗi so sánh có chi phí \(C\), và số vòng tối đa là \(h(n)\), cận tổng đơn giản là:

\[
T(n)=O(h(n)(A+C)).
\]

Nếu khóa là chuỗi dài \(k\), \(C\) có thể là \(O(k)\). Nếu dữ liệu nằm trên đĩa, \(A\) cần được đo bằng số lần đọc khối hoặc thời gian I/O, không thể coi mặc định là \(O(1)\).

## 21. Đo thực nghiệm

Để đánh giá tìm kiếm nhị phân, có thể đo riêng:

- Số vòng lặp.
- Số phép so sánh khóa.
- Số lần đọc phần tử giữa.
- Thời gian trung bình và phân vị cao của truy vấn.
- Số cache miss hoặc số lần đọc khối nếu công cụ cho phép.
- Ảnh hưởng của khóa số nguyên, chuỗi ngắn và chuỗi dài.

Nên so sánh ít nhất ba phương án trên cùng tập dữ liệu:

1. Tìm kiếm tuần tự.
2. Tìm kiếm nhị phân trên mảng đã sắp xếp.
3. Cấu trúc chỉ mục phù hợp nếu dữ liệu lớn hoặc thường xuyên cập nhật.

Thử các kích thước dữ liệu từ nhỏ đến lớn, truy vấn thành công và thất bại, khóa ở gần đầu/cuối và khóa phân bố đều. Nếu cần sắp xếp trước, hãy đo cả thời gian chuẩn bị lẫn thời gian truy vấn.

Kết quả thực nghiệm phản ánh phần cứng, bộ nhớ đệm, trình biên dịch và kiểu dữ liệu cụ thể. Phân tích tiệm cận vẫn cần thiết để hiểu xu hướng khi \(n\) tăng.

## 22. Quy trình phân tích một bài tìm kiếm nhị phân

Khi gặp bài toán, hãy thực hiện:

1. **Kiểm tra tính đơn điệu:** dãy có được sắp xếp hoặc điều kiện kiểm tra có đơn điệu không?
2. **Xác định đầu ra:** cần tìm một vị trí bằng khóa, vị trí đầu tiên không nhỏ hơn, vị trí đầu tiên lớn hơn hay ranh giới khả thi?
3. **Chọn khoảng chỉ số:** dùng đoạn đóng hoặc nửa mở và giữ nhất quán.
4. **Viết bất biến:** mô tả chính xác vùng đã loại bỏ và vùng còn có thể chứa đáp án.
5. **Chứng minh tiến triển:** mỗi vòng phải làm khoảng nhỏ đi.
6. **Đếm số vòng:** dùng độ dài khoảng để suy ra \(O(\log n)\).
7. **Nêu mô hình so sánh:** một so sánh ba ngả hay nhiều phép so sánh quan hệ trong mã.
8. **Nêu mô hình truy cập:** mảng truy cập ngẫu nhiên, danh sách liên kết, RAM hay bộ nhớ ngoài.
9. **Tính chi phí khóa:** so sánh hằng số hay phụ thuộc độ dài khóa.
10. **Cộng chi phí chuẩn bị:** nếu phải sắp xếp hoặc xây chỉ mục, đưa chi phí đó vào tổng.
11. **Kiểm tra trường hợp biên:** mảng rỗng, trùng lặp, đầu/cuối và kiểu chỉ số.
12. **Đo khi cần:** tách số phép so sánh khỏi cache miss và I/O.

## 23. Những lỗi thường gặp

- **Dùng tìm kiếm nhị phân trên dữ liệu chưa sắp xếp:** phép so sánh giữa không cho phép loại bỏ nửa dãy.
- **Cho rằng \(O(\log n)\) phép so sánh luôn có nghĩa \(O(\log n)\) thời gian:** còn phải xét chi phí truy cập và so sánh khóa.
- **Áp dụng cho danh sách liên kết như thể có truy cập ngẫu nhiên:** lấy phần tử giữa cần đi qua các nút.
- **Đếm một vòng luôn chỉ có một phép so sánh nguyên thủy:** mã kiểm tra bằng rồi mới kiểm tra nhỏ hơn có thể thực hiện hai phép.
- **Nhầm tìm thấy bất kỳ với tìm vị trí đầu tiên:** khi có khóa trùng, cần lower_bound hoặc upper_bound.
- **Trộn đoạn đóng và nửa mở:** điều kiện vòng lặp và cập nhật biên phải cùng một quy ước.
- **Tính trung điểm bằng tổng hai chỉ số có thể tràn:** dùng dạng lấy hiệu trước.
- **Bỏ chi phí sắp xếp:** dữ liệu chưa có thứ tự cần trả chi phí chuẩn bị trước khi tìm nhiều lần.
- **Nhầm cận khấu hao hoặc kỳ vọng với cận xấu nhất:** số phép so sánh của một truy vấn cần được phân tích theo đường đi dài nhất.
- **Bỏ qua cache và I/O:** số lần truy cập logic không luôn bằng số lần đọc RAM hoặc đĩa.

## 24. Tự kiểm tra

**Câu 1.** Điều kiện quan trọng nhất để loại bỏ một nửa khoảng sau mỗi phép so sánh là gì?

**Đáp án:** Dãy phải được sắp xếp theo thứ tự phù hợp hoặc điều kiện kiểm tra phải đơn điệu trên miền tìm kiếm.

**Câu 2.** Với \(n\geq1\), số vòng lặp tối đa của tìm kiếm nhị phân đoạn đóng là bao nhiêu?

**Đáp án:** \(\lfloor\log_2 n\rfloor+1=\lceil\log_2(n+1)\rceil\) vòng.

**Câu 3.** Vì sao mã kiểm tra A[mid] == x rồi A[mid] < x có thể thực hiện hai phép so sánh trong một vòng?

**Đáp án:** Nếu phép kiểm tra bằng sai, chương trình phải thực hiện thêm phép kiểm tra nhỏ hơn để chọn hướng đi.

**Câu 4.** lower_bound trả về vị trí nào?

**Đáp án:** Chỉ số đầu tiên có giá trị không nhỏ hơn khóa cần tìm, hoặc \(n\) nếu không có phần tử như vậy.

**Câu 5.** Vì sao tìm kiếm nhị phân trên mảng có thể là \(O(\log n)\), còn trên danh sách liên kết không có bảo đảm đó?

**Đáp án:** Mảng hỗ trợ truy cập ngẫu nhiên \(O(1)\) theo chỉ số; danh sách liên kết phải đi qua các nút để đến giữa đoạn, làm tổng chi phí truy cập có thể là tuyến tính.

**Câu 6.** Nếu so sánh hai khóa chuỗi dài tối đa \(k\) ký tự, cận thời gian có thể là gì?

**Đáp án:** \(O(k\log n)\) trong trường hợp xấu nhất, nếu mỗi phép so sánh cần \(O(k)\) và có \(O(\log n)\) phép so sánh.

**Câu 7.** Tại sao B-tree hữu ích khi dữ liệu nằm trên đĩa?

**Đáp án:** Mỗi nút chứa nhiều khóa vừa với một khối, nên mỗi lần đọc khối loại bỏ một phần lớn không gian tìm kiếm; số mức I/O có thể giảm xuống \(O(\log_B n)\).

**Câu 8.** Nếu dữ liệu chưa sắp xếp và chỉ có một truy vấn, có luôn nên sắp xếp rồi tìm kiếm nhị phân không?

**Đáp án:** Không. Chi phí sắp xếp \(O(n\log n)\) có thể lớn hơn một lần quét tuyến tính \(O(n)\). Cần xét số truy vấn và chi phí cập nhật dữ liệu.

## Kết luận

Tìm kiếm nhị phân giảm khoảng tìm kiếm theo cấp số nhân và cần tối đa \(\lceil\log_2(n+1)\rceil\) vòng với \(n\geq1\). Trên mảng đã sắp xếp có truy cập ngẫu nhiên \(O(1)\) và khóa so sánh trong \(O(1)\), số phép so sánh, số lần truy cập phần tử và thời gian đều là \(O(\log n)\). Khi có khóa trùng, lower_bound và upper_bound xác định ranh giới đầu và cuối của vùng bằng khóa. Nếu truy cập giữa tốn thời gian, khóa có độ dài biến đổi hoặc dữ liệu nằm ngoài RAM, chi phí thực tế phải cộng riêng cho từng lần đọc và so sánh. Do đó, một phân tích đầy đủ luôn nêu điều kiện sắp xếp, mô hình truy cập, mô hình so sánh, chi phí chuẩn bị dữ liệu và yêu cầu đầu ra.
