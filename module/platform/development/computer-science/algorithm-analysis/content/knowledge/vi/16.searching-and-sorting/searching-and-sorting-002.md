# Tìm kiếm nhị phân: số phép so sánh và điều kiện truy cập dữ liệu

Tìm kiếm nhị phân tìm một giá trị trong dãy đã được sắp xếp bằng cách liên tục loại bỏ một nửa khoảng ứng viên. Mỗi bước chọn phần tử ở giữa, so sánh với khóa cần tìm rồi quyết định chỉ tiếp tục ở nửa trái hoặc nửa phải. Vì kích thước khoảng tìm kiếm giảm theo hệ số gần 2, số lần kiểm tra tăng theo \(\log_2 n\).

Kết luận \(O(\log n)\) chỉ mô tả đúng thời gian khi mỗi lần truy cập phần tử giữa và mỗi phép so sánh có chi phí hằng số. Thuật toán còn cần dữ liệu được sắp xếp theo cùng thứ tự so sánh. Nếu dùng cấu trúc không hỗ trợ truy cập ngẫu nhiên, hoặc so sánh các đối tượng có kích thước thay đổi, chi phí thực tế có thể khác.

Bài học này phân tích số lần đọc phần tử, số phép so sánh, điều kiện truy cập dữ liệu, cách xử lý phần tử trùng và các tình huống mà tìm kiếm nhị phân không còn đạt \(O(\log n)\) thời gian.

## 1. Điều kiện để tìm kiếm nhị phân đúng

Giả sử có mảng \(A[0\ldots n-1]\) và khóa \(x\). Tìm kiếm nhị phân cần các điều kiện:

1. Mảng đã được sắp xếp theo thứ tự tăng hoặc theo một bộ so sánh xác định.
2. Thứ tự dùng để sắp xếp phải giống thứ tự dùng khi tìm kiếm.
3. Thứ tự so sánh phải nhất quán: nếu \(a<b\) và \(b<c\), thì \(a<c\).
4. Dữ liệu không bị thay đổi theo cách phá vỡ thứ tự trong khi tìm kiếm.
5. Cấu trúc dữ liệu phải cho phép lấy phần tử ở vị trí giữa với chi phí đã được tính trong mô hình.

Nếu mảng chưa sắp xếp, kết luận của phép so sánh ở giữa không cho biết khóa có nằm ở nửa nào. Khi đó, tìm kiếm nhị phân có thể bỏ qua vị trí chứa khóa và trả kết quả sai.

Ví dụ, với mảng tăng dần:

    A = [2, 5, 8, 12, 16, 23, 38, 56]

Nếu \(A[mid]<x\), mọi phần tử ở vị trí nhỏ hơn hoặc bằng \(mid\) đều không thể bằng \(x\). Ta có thể bỏ nửa trái cùng phần tử giữa. Lập luận này chỉ đúng nhờ tính đơn điệu của mảng.

## 2. Thuật toán trên khoảng nửa mở

Một cách cài đặt dễ kiểm soát biên là dùng khoảng nửa mở \([lo,hi)\): chỉ số \(lo\) được xét, còn \(hi\) không được xét. Ban đầu:

\[
lo=0,\qquad hi=n
\]

Ở mỗi bước:

\[
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

Đọc \(A[mid]\), sau đó:

- Nếu \(A[mid]=x\), tìm thấy khóa.
- Nếu \(A[mid]<x\), đặt \(lo=mid+1\).
- Nếu \(A[mid]>x\), đặt \(hi=mid\).

Pseudocode:

    function binarySearch(A, x):
        lo = 0
        hi = length(A)

        while lo < hi:
            mid = lo + (hi - lo) // 2
            value = A[mid]

            if value == x:
                return mid
            else if value < x:
                lo = mid + 1
            else:
                hi = mid

        return NOT_FOUND

Sau mỗi lần lặp, khoảng \([lo,hi)\) chỉ còn chứa những vị trí có thể là đáp án. Nếu khoảng rỗng, khóa không xuất hiện trong mảng.

### 2.1. Bất biến của thuật toán

Nếu khóa có trong mảng, vị trí chứa khóa luôn nằm trong khoảng \([lo,hi)\) ở đầu mỗi vòng lặp.

- Ban đầu, \([0,n)\) chứa toàn bộ vị trí nên bất biến đúng.
- Nếu \(A[mid]<x\), do mảng tăng dần, mọi vị trí từ 0 đến \(mid\) đều có giá trị nhỏ hơn \(x\). Bỏ chúng đi bằng cách đặt \(lo=mid+1\).
- Nếu \(A[mid]>x\), mọi vị trí từ \(mid\) trở đi đều có giá trị lớn hơn \(x\). Bỏ chúng đi bằng cách đặt \(hi=mid\).
- Nếu bằng nhau, trả về \(mid\) là đúng.

Mỗi bước làm khoảng nhỏ hơn ít nhất một phần tử, nên thuật toán kết thúc. Bất biến chứng minh thuật toán không loại bỏ vị trí chứa khóa.

### 2.2. Vì sao công thức mid nên tránh cộng trực tiếp lo và hi?

Công thức:

\[
mid=\left\lfloor\frac{lo+hi}{2}\right\rfloor
\]

có thể gây tràn số nguyên nếu \(lo+hi\) vượt miền biểu diễn, dù chỉ số giữa vẫn nằm trong mảng. Dạng:

\[
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

tránh phép cộng hai chỉ số lớn. Cần bảo đảm \(0\leq lo\leq hi\leq n\), và hiệu \(hi-lo\) biểu diễn được trong kiểu số đang dùng.

## 3. Số lần đọc phần tử giữa

Mỗi vòng lặp đọc đúng một phần tử ở vị trí \(mid\), được gọi là một **lần thăm dò** (probe). Với khoảng hiện tại có \(m=hi-lo\) phần tử, sau khi loại phần tử giữa, khoảng còn lại có không quá:

\[
\left\lfloor\frac m2\right\rfloor
\]

phần tử.

Gọi \(P(n)\) là số lần thăm dò tối đa với mảng có \(n\) phần tử. Với \(n\geq1\):

\[
P(n)=1+P\left(\left\lfloor\frac n2\right\rfloor\right)
\]

và \(P(0)=0\). Giải truy hồi này cho:

\[
\boxed{P(n)=\lfloor\log_2 n\rfloor+1,\quad n\geq1}
\]

Do đó:

\[
P(n)=\Theta(\log n)
\]

Nếu mảng rỗng, không có lần đọc nào. Nếu chỉ có một phần tử, thuật toán đọc tối đa một lần.

Ví dụ:

| Số phần tử \(n\) | Số lần đọc tối đa |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2–3 | 2 |
| 4–7 | 3 |
| 8–15 | 4 |
| 16–31 | 5 |
| 32–63 | 6 |

Bảng cho thấy số lần đọc tăng rất chậm khi kích thước mảng tăng gấp đôi. Mảng có hàng triệu phần tử vẫn chỉ cần khoảng vài chục lần thăm dò.

## 4. Số phép so sánh không nhất thiết bằng số lần đọc

Khi nói “số phép so sánh”, cần xác định đơn vị đang đếm. Có ít nhất ba cách đếm:

- **Probe:** số lần đọc phần tử \(A[mid]\).
- **Lần gọi bộ so sánh ba ngả:** một lần trả về nhỏ hơn, bằng hoặc lớn hơn.
- **Phép so sánh boolean:** các phép như bằng nhau, nhỏ hơn hoặc lớn hơn được thực hiện riêng trong mã.

Nếu dùng bộ so sánh ba ngả:

    relation = compare(value, x)
    if relation == EQUAL:
        return mid
    if relation == LESS:
        lo = mid + 1
    else:
        hi = mid

mỗi probe gọi bộ so sánh đúng một lần. Số lần gọi bộ so sánh tối đa bằng \(P(n)\).

Nếu viết:

    if value == x:
        return mid
    else if value < x:
        lo = mid + 1
    else:
        hi = mid

một probe không tìm thấy khóa cần hai phép so sánh boolean: kiểm tra bằng nhau rồi kiểm tra nhỏ hơn. Probe cuối cùng có thể chỉ cần một phép nếu tìm thấy khóa ngay tại đó.

Với \(P(n)\) là số probe tối đa:

- Tìm thấy ở probe thứ \(d\): nhiều nhất \(2d-1\) phép so sánh boolean theo cấu trúc trên.
- Không tìm thấy sau \(P(n)\) probe: tối đa \(2P(n)\) phép so sánh boolean.
- Dùng bộ so sánh ba ngả: tối đa \(P(n)\) lần gọi bộ so sánh.

Vì vậy, kết luận \(O(\log n)\) vẫn đúng, nhưng con số chính xác phụ thuộc cách cài đặt và cách định nghĩa một phép so sánh.

## 5. Tốt nhất, xấu nhất và trung bình

**Trường hợp tốt nhất:** khóa nằm ngay tại vị trí giữa của lần thăm dò đầu tiên. Thuật toán chỉ cần một lần đọc và một lần so sánh ba ngả:

\[
T_{\mathrm{best}}(n)=\Theta(1)
\]

**Trường hợp xấu nhất:** mỗi lần chọn giữa đều phải tiếp tục thu hẹp khoảng cho đến khi chỉ còn một ứng viên hoặc khoảng rỗng. Số lần thăm dò tối đa là:

\[
P(n)=\lfloor\log_2 n\rfloor+1
\]

nên:

\[
T_{\mathrm{worst}}(n)=\Theta(\log n)
\]

**Trường hợp trung bình:** phụ thuộc phân bố khóa truy vấn và cách các vị trí được sắp thành cây quyết định. Nếu các vị trí hoặc khoảng chèn có xác suất tương đối đồng đều, số lần thăm dò trung bình vẫn có bậc \(\Theta(\log n)\). Không nên nêu một con số trung bình chính xác nếu chưa xác định phân bố truy vấn.

Ví dụ, với \(n=15\), tìm kiếm nhị phân có thể tìm thấy phần tử giữa ở probe đầu tiên. Những phần tử sâu nhất cần tối đa 4 probe. Nếu truy vấn không có trong mảng, một số khoảng chèn cũng có thể cần 4 probe để xác định.

## 6. Truy cập dữ liệu là điều kiện quan trọng của O(log n)

Số lần thăm dò chỉ là một phần của thời gian chạy. Tổng chi phí còn phụ thuộc cách lấy \(A[mid]\).

### 6.1. Mảng hoặc cấu trúc truy cập ngẫu nhiên

Trong mảng lưu liên tục, tính địa chỉ phần tử giữa bằng chỉ số có chi phí \(O(1)\). Nếu mỗi phép so sánh cũng là \(O(1)\), mỗi vòng lặp tốn \(O(1)\), nên:

\[
T(n)=O(\log n)
\]

Đây là mô hình thường dùng khi phân tích tìm kiếm nhị phân trên mảng.

### 6.2. Danh sách liên kết

Danh sách liên kết không hỗ trợ lấy phần tử thứ \(mid\) trong \(O(1)\). Muốn đến phần tử giữa, phải đi qua các nút theo con trỏ.

Nếu mỗi lần thăm dò lại bắt đầu từ đầu danh sách để tìm nút ở chỉ số giữa, chi phí truy cập có thể là \(O(n)\) cho một probe; cận đơn giản khi đó là \(O(n\log n)\). Nếu cài đặt giữ con trỏ đầu/cuối của đoạn và đi tuần tự đến giữa đoạn hiện tại, tổng số bước con trỏ có thể được chặn bởi \(O(n)\), nhưng vẫn không đạt \(O(\log n)\) thời gian. Tìm tuần tự thường phù hợp hơn với danh sách liên kết.

### 6.3. Bộ nhớ ngoài và truy cập theo khối

Nếu dữ liệu nằm trên đĩa hoặc hệ thống lưu trữ theo trang, mỗi lần thăm dò có thể gây một lần đọc khối ngẫu nhiên. Khi đó, số phép so sánh vẫn là \(O(\log n)\), nhưng chi phí I/O và độ trễ truy cập có thể chi phối thời gian.

Với dữ liệu rất lớn, cấu trúc như B-tree hoặc B+ tree tăng số nhánh mỗi nút để giảm số lần đọc trang. Nếu mỗi nút có thể chứa khoảng \(B\) nhánh, chiều cao thường được phân tích theo \(O(\log_B n)\) lần truy cập khối.

## 7. Chi phí của phép so sánh dữ liệu

Phân tích \(O(\log n)\) thường giả sử so sánh hai khóa tốn \(O(1)\). Giả định này phù hợp với số nguyên hoặc khóa có kích thước cố định.

Nếu khóa là chuỗi dài tối đa \(L\) ký tự, một phép so sánh từ điển có thể cần xem tới \(O(L)\) ký tự. Khi đó:

\[
T(n)=O(L\log n)
\]

Nếu khóa là cấu trúc phức tạp, cần thay \(L\) bằng cận chi phí của bộ so sánh. Một comparator có thể thực hiện tra cứu phụ, chuẩn hóa dữ liệu hoặc truy cập nhiều trường; những thao tác này cũng phải được tính.

Nếu bộ so sánh chỉ xem một tiền tố cố định hoặc có thể dừng sớm, chi phí thực tế có thể thấp hơn, nhưng phân tích xấu nhất phải xét trường hợp cần kiểm tra nhiều nhất.

## 8. Phần tử trùng và hai biến thể biên

Tìm kiếm nhị phân thông thường có thể trả về bất kỳ vị trí nào chứa \(x\) nếu mảng có phần tử trùng. Nếu cần vị trí đầu tiên hoặc cuối cùng, phải thay đổi điều kiện cập nhật biên.

### 8.1. Tìm vị trí đầu tiên có giá trị lớn hơn hoặc bằng x

Đây là phép tìm **lower bound**. Ta muốn tìm chỉ số nhỏ nhất \(p\) sao cho \(A[p]\geq x\). Nếu không có phần tử như vậy, kết quả là \(n\).

Bất biến:

- Mọi chỉ số nhỏ hơn \(lo\) có giá trị nhỏ hơn \(x\).
- Mọi chỉ số từ \(hi\) trở đi có giá trị lớn hơn hoặc bằng \(x\).
- Vị trí cần tìm, nếu tồn tại, nằm trong \([lo,hi)\).

Pseudocode:

    function lowerBound(A, x):
        lo = 0
        hi = length(A)

        while lo < hi:
            mid = lo + (hi - lo) // 2

            if A[mid] < x:
                lo = mid + 1
            else:
                hi = mid

        return lo

Thuật toán không trả về ngay khi gặp phần tử bằng \(x\), vì vẫn có thể còn một phần tử bằng \(x\) ở bên trái. Nó tiếp tục thu hẹp về vị trí đầu tiên thỏa điều kiện. Số probe tối đa vẫn là \(\lfloor\log_2 n\rfloor+1\) với \(n\geq1\).

### 8.2. Tìm vị trí đầu tiên có giá trị lớn hơn x

Đây là **upper bound**. Ta muốn tìm chỉ số nhỏ nhất \(p\) sao cho \(A[p]>x\). Cập nhật:

    function upperBound(A, x):
        lo = 0
        hi = length(A)

        while lo < hi:
            mid = lo + (hi - lo) // 2

            if A[mid] <= x:
                lo = mid + 1
            else:
                hi = mid

        return lo

Từ hai biên có thể suy ra:

- Số phần tử nhỏ hơn \(x\): lowerBound(A, x).
- Số phần tử nhỏ hơn hoặc bằng \(x\): upperBound(A, x).
- Số lần xuất hiện của \(x\): upperBound(A, x) - lowerBound(A, x).

Hai thuật toán có cùng bậc thời gian \(O(\log n)\), nhưng ngữ nghĩa kết quả khác nhau.

## 9. Tìm kiếm nhị phân và chi phí sắp xếp

Tìm kiếm nhị phân yêu cầu dữ liệu đã sắp xếp. Nếu dữ liệu ban đầu chưa có thứ tự, cần tính chi phí sắp xếp.

Giả sử sắp xếp bằng thuật toán \(O(n\log n)\), sau đó thực hiện \(q\) truy vấn:

\[
T(n,q)=O(n\log n+q\log n)
\]

Nếu dùng tìm kiếm tuần tự cho mỗi truy vấn:

\[
T_{\mathrm{linear}}(n,q)=O(qn)
\]

Với nhiều truy vấn trên cùng một dữ liệu ít thay đổi, sắp xếp một lần rồi tìm kiếm nhị phân có thể tiết kiệm thời gian. Nếu chỉ có một truy vấn và dữ liệu chưa sắp xếp, chi phí sắp xếp có thể lớn hơn lợi ích của một lần tìm kiếm nhanh; cần so sánh tổng chi phí của phương án.

Nếu dữ liệu thường xuyên được chèn, xóa hoặc cập nhật, việc duy trì thứ tự cũng có chi phí. Mảng đã sắp xếp cho tìm kiếm nhanh nhưng chèn một phần tử vào giữa có thể cần dịch chuyển \(O(n)\) phần tử. Cấu trúc dữ liệu cần được chọn theo cả tần suất tìm kiếm và cập nhật.

## 10. Không gian bộ nhớ và tính ổn định của dữ liệu

Tìm kiếm nhị phân lặp dùng một số biến chỉ số và biến tạm, nên bộ nhớ phụ là:

\[
S(n)=O(1)
\]

Nếu cài đặt đệ quy, mỗi lời gọi giữ một khung stack. Độ sâu tối đa là \(O(\log n)\), nên bộ nhớ stack là \(O(\log n)\).

Trong lúc tìm kiếm, dữ liệu phải giữ thứ tự nhất quán. Nếu một luồng khác sửa mảng giữa các lần thăm dò mà không có đồng bộ, bất biến của khoảng tìm kiếm có thể bị phá vỡ. Kết quả khi đó không được bảo đảm. Với dữ liệu đồng thời thay đổi, cần snapshot, khóa hoặc một cơ chế phiên bản phù hợp.

## 11. Ví dụ đếm probe và phép so sánh

Cho mảng:

\[
A=[3,7,11,15,19,23,27,31,35]
\]

và tìm \(x=27\), dùng khoảng nửa mở \([0,9)\).

| Bước | lo | hi | mid | A[mid] | Hành động |
|---:|---:|---:|---:|---:|---|
| 1 | 0 | 9 | 4 | 19 | \(19<27\), đặt lo = 5 |
| 2 | 5 | 9 | 7 | 31 | \(31>27\), đặt hi = 7 |
| 3 | 5 | 7 | 6 | 27 | Tìm thấy |

Kết quả cần 3 probe. Với cách cài đặt kiểm tra bằng nhau trước rồi mới kiểm tra nhỏ hơn, số phép so sánh boolean là:

- Bước 1: hai phép, bằng nhau và nhỏ hơn.
- Bước 2: hai phép.
- Bước 3: một phép, bằng nhau.

Tổng là 5 phép so sánh boolean, hoặc 3 lần gọi comparator ba ngả. Cả hai cách đều chỉ đọc 3 phần tử giữa.

Ví dụ này cho thấy số lần truy cập phần tử, số lần gọi comparator và số phép so sánh boolean là các đại lượng khác nhau. Khi báo cáo số phép so sánh, cần nêu rõ quy ước đếm.

## 12. Quy trình phân tích tìm kiếm nhị phân

1. **Kiểm tra thứ tự dữ liệu.** Xác nhận mảng đã sắp xếp theo cùng comparator.
2. **Xác định cấu trúc truy cập.** Kiểm tra lấy phần tử giữa có \(O(1)\) hay phải duyệt tuần tự.
3. **Chọn quy ước đoạn.** Dùng khoảng nửa mở \([lo,hi)\) hoặc khoảng đóng, nhưng không trộn hai cách.
4. **Viết bất biến.** Chứng minh vị trí cần tìm không bị loại khỏi khoảng ứng viên.
5. **Tính số probe.** Mỗi lần lặp giảm kích thước khoảng; dùng \(P(n)=\lfloor\log_2 n\rfloor+1\) cho cận tối đa với \(n\geq1\).
6. **Xác định cách đếm so sánh.** Phân biệt comparator ba ngả với các phép so sánh boolean riêng.
7. **Tính chi phí truy cập và so sánh.** Nếu phần tử hoặc khóa có kích thước biến đổi, đưa chi phí đó vào mô hình.
8. **Xét dữ liệu trùng.** Dùng lower bound hoặc upper bound nếu cần vị trí biên.
9. **Tính chi phí tiền xử lý.** Nếu phải sắp xếp, cộng chi phí sắp xếp vào tổng thời gian.
10. **Kiểm tra trường hợp biên.** Mảng rỗng, một phần tử, khóa nhỏ nhất/lớn nhất, khóa vắng mặt và nhiều phần tử trùng.

## 13. Những lỗi thường gặp

**Tìm trên dữ liệu chưa sắp xếp.** Khi đó, việc bỏ một nửa khoảng không có cơ sở đúng đắn.

**Dùng comparator khác thứ tự sắp xếp.** Mảng được sắp theo một quy tắc nhưng tìm theo quy tắc khác có thể trả kết quả sai.

**Nhầm số probe với số phép so sánh.** Một probe có thể kéo theo một hoặc nhiều phép so sánh tùy mã.

**Giả định mọi truy cập giữa đều O(1).** Điều này đúng với mảng, nhưng không đúng với danh sách liên kết hoặc một số cấu trúc lưu trữ ngoài bộ nhớ.

**Sai điều kiện cập nhật biên.** Với đoạn nửa mở, nhánh bỏ phần tử giữa phải dùng mid + 1 hoặc mid đúng theo kết quả so sánh; nếu không, vòng lặp có thể không giảm kích thước.

**Không xử lý phần tử trùng theo yêu cầu.** Tìm một vị trí bất kỳ không đồng nghĩa tìm vị trí đầu hoặc cuối.

**Bỏ qua chi phí so sánh khóa.** Chuỗi dài, khóa cấu trúc hoặc comparator phức tạp có thể làm mỗi phép so sánh tốn nhiều hơn O(1).

**Không tính chi phí sắp xếp.** Nếu dữ liệu chưa có thứ tự, phải tính cả bước chuẩn bị trước khi kết luận tổng thời gian.

## 14. Bài tập tự luyện

1. Với \(n=31\), số probe tối đa của tìm kiếm nhị phân là bao nhiêu? Giải thích bằng cách xét số phần tử còn lại sau mỗi bước.
2. Một thuật toán đọc \(A[mid]\), kiểm tra bằng nhau rồi kiểm tra nhỏ hơn nếu chưa tìm thấy. Nếu tìm thấy ở probe thứ \(d\), tối đa có bao nhiêu phép so sánh boolean?
3. Vì sao tìm kiếm nhị phân trên danh sách liên kết không có thời gian \(O(\log n)\), dù số lần so sánh chỉ là logarithmic?
4. Cho mảng tăng dần có nhiều giá trị trùng. Hãy mô tả khác biệt giữa tìm kiếm một vị trí bất kỳ, lower bound và upper bound.
5. Một khóa là chuỗi dài tối đa \(L\). Hãy phân tích thời gian xấu nhất khi mỗi phép so sánh có thể xem toàn bộ chuỗi.
6. Dữ liệu có \(n\) phần tử chưa sắp xếp và cần thực hiện \(q\) truy vấn. So sánh tổng chi phí sắp xếp một lần rồi tìm kiếm nhị phân với tìm kiếm tuần tự cho từng truy vấn.
7. Một mảng được cập nhật đồng thời trong lúc tìm kiếm. Điều kiện nào của bất biến có thể bị phá vỡ và cần cơ chế gì để bảo đảm kết quả?
8. Hãy mô phỏng tìm kiếm nhị phân trên một mảng 9 phần tử cho khóa không tồn tại nhỏ hơn mọi phần tử. Đếm số probe và số phép so sánh theo hai quy ước.

Tìm kiếm nhị phân giảm số phần tử ứng viên theo cấp số nhân, vì vậy cần \(\Theta(\log n)\) lần thăm dò trong trường hợp xấu nhất. Để thời gian thực sự là \(O(\log n)\), dữ liệu phải được sắp xếp nhất quán, truy cập phần tử giữa phải có chi phí hằng số và phép so sánh phải có chi phí hằng số. Khi một trong các giả định này thay đổi, cần tính lại chi phí truy cập, so sánh và tiền xử lý thay vì chỉ đếm số vòng lặp.
