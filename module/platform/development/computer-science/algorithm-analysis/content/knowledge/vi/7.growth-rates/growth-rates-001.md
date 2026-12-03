# So sánh hằng số, logarit, tuyến tính và tuyến tính nhân logarit

Khi kích thước đầu vào tăng, số thao tác của các thuật toán có thể tăng theo những tốc độ rất khác nhau. Một thuật toán thực hiện số thao tác gần như không đổi có thể xử lý đầu vào lớn mà không tăng đáng kể công việc. Một thuật toán phải chia đôi vùng tìm kiếm sau mỗi bước chỉ cần số bước tăng theo logarit. Thuật toán quét toàn bộ dữ liệu thường tăng tuyến tính, còn thuật toán sắp xếp dựa trên chia để trị thường có chi phí tuyến tính nhân logarit.

Bốn tốc độ này thường được ký hiệu lần lượt là \(1\), \(\log n\), \(n\) và \(n\log n\). Hiểu thứ tự tăng trưởng của chúng giúp ta so sánh thuật toán khi dữ liệu lớn, nhận ra phần chi phối trong biểu thức chi phí và giải thích vì sao một thuật toán có thể phù hợp ở quy mô nhỏ nhưng trở nên chậm khi đầu vào tăng.

## 1. Kích thước đầu vào và tốc độ tăng trưởng

Gọi \(n\) là kích thước đầu vào. Tùy bài toán, \(n\) có thể là số phần tử trong mảng, số bản ghi, số đỉnh của đồ thị hoặc số ký tự cần xử lý. Khi so sánh các tốc độ tăng trưởng, ta xét một hàm \(T(n)\) biểu diễn số thao tác hoặc tài nguyên mà thuật toán sử dụng theo \(n\).

Ký hiệu tiệm cận tập trung vào xu hướng khi \(n\) đủ lớn:

- \(\Theta(1)\): chi phí bị chặn trên và dưới bởi các hằng số dương.
- \(\Theta(\log n)\): chi phí tăng theo logarit của kích thước đầu vào.
- \(\Theta(n)\): chi phí tăng tỷ lệ với số phần tử.
- \(\Theta(n\log n)\): chi phí tăng tỷ lệ với \(n\), nhân thêm một hệ số logarit.

Trong bài này, các hàm được xét là không âm và \(n\) đủ lớn. Cơ số logarit được chọn cố định lớn hơn 1. Khi phân tích thuật toán, ta thường viết \(O\) nếu chỉ cần cận trên; dùng \(\Theta\) khi đã xác định được cả cận trên lẫn cận dưới cùng bậc.

## 2. Chi phí hằng số: \(\Theta(1)\)

Một thao tác có chi phí hằng số khi số bước không tăng theo \(n\). Ví dụ, trong mô hình mảng truy cập ngẫu nhiên, đọc phần tử tại một chỉ số đã biết thường được tính là \(O(1)\):

    value = array[index]

Tương tự, gán một biến, cộng hai số nguyên máy hoặc đọc một trường có kích thước cố định thường được xem là thao tác hằng số trong mô hình RAM.

Nếu thuật toán thực hiện đúng một số hữu hạn cố định các thao tác như vậy, không phụ thuộc số phần tử đầu vào, thời gian là \(\Theta(1)\). Ví dụ:

    first = array[0]
    last = array[n - 1]
    result = first + last

Với giả định mảng không rỗng, đoạn lệnh trên thực hiện số thao tác cố định dù mảng có 10 hay 10 triệu phần tử.

**Hằng số không có nghĩa là thời gian bằng 0 hoặc luôn bằng một số nano giây cố định.** Nó có nghĩa chi phí được mô hình hóa không tăng theo \(n\). Thời gian thực tế vẫn chịu ảnh hưởng của bộ xử lý, cache, bộ nhớ, trình biên dịch và tải hệ thống.

Một thao tác trừu tượng cũng không phải lúc nào có chi phí hằng số. Truy cập một phần tử mảng theo chỉ số có thể là \(O(1)\), nhưng tìm một chuỗi trong danh sách hoặc so sánh hai số nguyên có độ dài tùy ý thì không nhất thiết như vậy. Cần xác định chi phí của thao tác theo mô hình tính toán đã chọn.

## 3. Chi phí logarit: \(\Theta(\log n)\)

Chi phí logarit xuất hiện khi mỗi bước làm giảm kích thước phần công việc còn lại theo một tỷ lệ cố định. Trường hợp quen thuộc là chia đôi phạm vi tìm kiếm.

### Ví dụ: tìm kiếm nhị phân

Giả sử mảng đã được sắp xếp. Tìm kiếm nhị phân (binary search) so sánh khóa cần tìm với phần tử ở giữa. Nếu chưa tìm thấy, thuật toán bỏ một nửa mảng không thể chứa khóa rồi tiếp tục trên nửa còn lại.

    low = 0
    high = n - 1
    while low <= high:
        mid = floor((low + high) / 2)
        if array[mid] == target:
            return mid
        if array[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return NOT_FOUND

Sau \(k\) bước, số phần tử còn lại không vượt quá \(n/2^k\). Quá trình kết thúc khi phạm vi còn tối đa một phần tử:

\[
\frac{n}{2^k}\leq1
\quad\Longrightarrow\quad
k\geq\log_2 n
\]

Vì mỗi bước thực hiện số thao tác hằng số, thời gian trường hợp xấu nhất là \(\Theta(\log n)\). Thuật toán cần mảng đã được sắp xếp và truy cập được phần tử giữa trong thời gian hằng số theo mô hình đang dùng.

### Logarit có ý nghĩa gì?

Logarit trả lời câu hỏi: cần nâng cơ số lên lũy thừa bao nhiêu để đạt đến \(n\)? Chẳng hạn:

\[
\log_2 8=3,\qquad
\log_2 1024=10,\qquad
\log_2 1\,048\,576=20
\]

Vì vậy, khi kích thước tăng từ 1.024 lên hơn một triệu phần tử, số lần chia đôi chỉ tăng từ khoảng 10 lên khoảng 20. Đây là lý do thuật toán logarit thường mở rộng tốt với đầu vào lớn.

### Cơ số logarit không làm thay đổi bậc tiệm cận

Với hai cơ số cố định \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Hệ số \(1/\log_b a\) là hằng số, do đó:

\[
\log_a n=\Theta(\log_b n)
\]

Trong phân tích tiệm cận, có thể viết \(\log n\) mà không ghi cơ số nếu cơ số được hiểu là một hằng số lớn hơn 1. Khi tính số bước cụ thể, cơ số vẫn quan trọng: tìm kiếm nhị phân chia đôi phạm vi nên thường dùng \(\log_2 n\).

Không phải mọi thuật toán có vòng lặp đều có thời gian logarit. Nếu biến vòng lặp tăng thêm 1, số lần lặp thường tuyến tính. Chi phí logarit xuất hiện khi kích thước hoặc giá trị cần xử lý thay đổi theo cấp số nhân, chẳng hạn nhân đôi hoặc chia đôi qua mỗi bước.

## 4. Chi phí tuyến tính: \(\Theta(n)\)

Chi phí tuyến tính xuất hiện khi thuật toán xử lý mỗi phần tử một số lần bị chặn bởi hằng số. Ví dụ, tìm một giá trị trong mảng chưa sắp xếp bằng tìm kiếm tuần tự:

    for i = 0 to n - 1:
        if array[i] == target:
            return i
    return NOT_FOUND

Trong trường hợp xấu nhất, thuật toán kiểm tra cả \(n\) phần tử. Mỗi lần kiểm tra có chi phí hằng số, nên:

\[
T(n)=cn+d=\Theta(n)
\]

với \(c>0\) và \(d\) là các hằng số.

Một số thao tác thường có chi phí tuyến tính:

- Duyệt toàn bộ mảng để tính tổng hoặc tìm giá trị lớn nhất.
- Đếm số phần tử thỏa một điều kiện.
- Sao chép \(n\) phần tử có kích thước cố định.
- Đọc toàn bộ \(n\) bản ghi nếu xử lý mỗi bản ghi trong thời gian hằng số.

Ví dụ tính tổng:

    total = 0
    for i = 0 to n - 1:
        total = total + array[i]

Vòng lặp chạy \(n\) lần. Nếu phép đọc, cộng và gán đều có chi phí hằng số, thời gian là \(\Theta(n)\).

### Trường hợp tốt nhất, xấu nhất và trung bình

Với tìm kiếm tuần tự, chi phí phụ thuộc vị trí của phần tử cần tìm:

- Tốt nhất: phần tử nằm ngay đầu mảng, chỉ cần một lần kiểm tra, là \(\Theta(1)\).
- Xấu nhất: phần tử nằm cuối hoặc không có trong mảng, cần tối đa \(n\) lần kiểm tra, là \(\Theta(n)\).
- Trung bình: nếu vị trí xuất hiện phân bố đều và khóa chắc chắn có trong mảng, số lần kiểm tra kỳ vọng là \((n+1)/2\), nên là \(\Theta(n)\).

Vì vậy, khi nói tìm kiếm tuần tự có độ phức tạp tuyến tính, thường đang nói đến trường hợp xấu nhất hoặc trung bình theo giả định phân phối đã nêu. Không nên bỏ qua loại phân tích đang được sử dụng.

## 5. Chi phí tuyến tính nhân logarit: \(\Theta(n\log n)\)

Chi phí \(n\log n\) tăng nhanh hơn tuyến tính nhưng chậm hơn mọi hàm đa thức \(n^{1+\epsilon}\) với \(\epsilon>0\) cố định. Nó thường xuất hiện khi thuật toán xử lý tổng cộng \(n\) phần tử qua khoảng \(\log n\) tầng hoặc lượt.

### Ví dụ: sắp xếp trộn

Merge sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai nửa đã sắp xếp. Mỗi tầng của quá trình chia có tổng lượng phần tử cần xử lý là \(n\). Vì kích thước bài toán giảm một nửa sau mỗi tầng, số tầng là \(\Theta(\log n)\).

Có thể mô tả chi phí theo truy hồi:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Hai lời gọi đệ quy xử lý hai nửa, còn bước trộn cần thời gian tuyến tính theo tổng số phần tử. Cây đệ quy có \(\Theta(\log n)\) tầng và mỗi tầng có tổng chi phí \(\Theta(n)\), do đó:

\[
T(n)=\Theta(n\log n)
\]

Merge sort có thời gian \(\Theta(n\log n)\) trong trường hợp tốt nhất, trung bình và xấu nhất với cách cài đặt chuẩn. Bộ nhớ phụ thường là \(\Theta(n)\) cho mảng phụ khi sắp xếp mảng trong bộ nhớ.

### Một cách nhìn khác

Nếu có \(n\) phần tử và mỗi phần tử tham gia vào khoảng \(\log n\) mức xử lý, tổng số lần xử lý có bậc:

\[
n\cdot\log n=\Theta(n\log n)
\]

Ví dụ, trong một thuật toán chia để trị, mỗi mức có thể quét hoặc trộn tất cả phần tử, và số mức tăng theo logarit. Phép nhân này chỉ hợp lệ khi tổng công việc ở mỗi mức thực sự là \(\Theta(n)\); nếu kích thước phần việc thay đổi, cần cộng chi phí từng mức.

## 6. Thứ tự tăng trưởng

Với \(n\) đủ lớn, bốn tốc độ tăng trưởng được sắp theo thứ tự:

\[
\boxed{1\prec\log n\prec n\prec n\log n}
\]

Trong ký hiệu tiệm cận, có thể diễn đạt:

\[
1=o(\log n),\quad
\log n=o(n),\quad
n=o(n\log n)
\]

Ký hiệu \(f(n)=o(g(n))\) nghĩa là \(f(n)/g(n)\) tiến về 0 khi \(n\) tiến đến vô hạn. Nó diễn tả rằng \(f\) tăng chậm hơn \(g\) một cách không bị chặn bởi một hệ số hằng.

Ta kiểm tra từng cặp bằng tỷ số:

| So sánh | Tỷ số | Khi \(n\to\infty\) |
|---|---|---|
| \(1\) với \(\log n\) | \(\dfrac{1}{\log n}\) | Tiến về 0 |
| \(\log n\) với \(n\) | \(\dfrac{\log n}{n}\) | Tiến về 0 |
| \(n\) với \(n\log n\) | \(\dfrac{n}{n\log n}\) | Tiến về 0 |

Do đó:

- Hằng số tăng chậm hơn logarit.
- Logarit tăng chậm hơn tuyến tính.
- Tuyến tính tăng chậm hơn tuyến tính nhân logarit.

Thứ tự này chỉ xét bốn lớp đang học. Trong một bảng tốc độ tăng trưởng rộng hơn, ta còn gặp \(\log\log n\), \(n\log\log n\), \(n^2\), \(n^3\), \(2^n\) và nhiều dạng khác.

## 7. Bảng so sánh và ví dụ thuật toán

| Tốc độ | Dạng hàm | Ví dụ thao tác hoặc thuật toán | Đặc điểm |
|---|---|---|---|
| Hằng số | \(\Theta(1)\) | Truy cập phần tử mảng theo chỉ số | Không tăng theo số phần tử |
| Logarit | \(\Theta(\log n)\) | Tìm kiếm nhị phân trên mảng đã sắp xếp | Mỗi bước giảm phạm vi theo tỷ lệ cố định |
| Tuyến tính | \(\Theta(n)\) | Duyệt mảng, tìm kiếm tuần tự trong trường hợp xấu nhất | Xử lý lượng công việc tỷ lệ với đầu vào |
| Tuyến tính nhân logarit | \(\Theta(n\log n)\) | Merge sort | Xử lý \(n\) phần tử qua khoảng \(\log n\) tầng |

Các ví dụ này cần đi kèm giả định. Truy cập phần tử theo chỉ số là hằng số trong mô hình mảng truy cập ngẫu nhiên; nếu dữ liệu nằm trên đĩa, thao tác có thể phát sinh I/O. Tìm kiếm nhị phân yêu cầu dữ liệu đã sắp xếp và cấu trúc hỗ trợ truy cập giữa hiệu quả. Merge sort xử lý các phần tử có chi phí so sánh bị chặn bởi hằng số; nếu khóa là chuỗi dài tùy ý, cần cộng chi phí so sánh theo độ dài chuỗi.

## 8. So sánh khi kích thước đầu vào tăng gấp đôi

Một cách trực quan để hiểu tốc độ tăng trưởng là xem điều gì xảy ra khi \(n\) tăng thành \(2n\).

| Hàm chi phí | Khi thay \(n\) bằng \(2n\) | Tỷ lệ xấp xỉ |
|---|---|---|
| \(1\) | \(1\) | \(1\) lần |
| \(\log_2 n\) | \(\log_2 n+1\) | \(1+\dfrac{1}{\log_2 n}\) lần |
| \(n\) | \(2n\) | \(2\) lần |
| \(n\log_2 n\) | \(2n(\log_2 n+1)\) | \(2+\dfrac{2}{\log_2 n}\) lần |

Ví dụ với \(n=1024\), \(\log_2 n=10\). Khi tăng gấp đôi đầu vào:

- Chi phí hằng số vẫn cùng mức.
- Chi phí logarit tăng từ 10 lên 11, tức khoảng 1,1 lần.
- Chi phí tuyến tính tăng gấp 2.
- Chi phí \(n\log_2 n\) tăng từ \(1024\cdot10\) lên \(2048\cdot11\), tức khoảng 2,2 lần.

Khi \(n\) càng lớn, tỷ lệ của hàm logarit tiến gần 1; tỷ lệ của hàm \(n\log n\) tiến gần 2. Vì vậy, logarit tăng rất chậm, còn \(n\log n\) tăng gần gấp đôi khi đầu vào tăng gấp đôi, với một phần tăng thêm do hệ số logarit.

## 9. Ví dụ tính giá trị để thấy khác biệt

Bảng sau dùng \(\log_2 n\) để minh họa. Các giá trị được làm tròn khi cần:

| \(n\) | \(1\) | \(\log_2 n\) | \(n\) | \(n\log_2 n\) |
|---:|---:|---:|---:|---:|
| 16 | 1 | 4 | 16 | 64 |
| 256 | 1 | 8 | 256 | 2.048 |
| 1.024 | 1 | 10 | 1.024 | 10.240 |
| 65.536 | 1 | 16 | 65.536 | 1.048.576 |
| 1.048.576 | 1 | 20 | 1.048.576 | 20.971.520 |

Bảng chỉ so sánh giá trị của các hàm, chưa phải thời gian chạy thực tế. Một thuật toán \(O(1)\) có thể có hằng số rất lớn; một thuật toán \(O(n)\) có thể thực hiện ít thao tác và chạy nhanh hơn thuật toán \(O(\log n)\) ở đầu vào nhỏ. Ký hiệu tiệm cận mô tả xu hướng tăng trưởng, không tự quyết định thời điểm một chương trình cụ thể trở nên nhanh hơn chương trình khác.

## 10. Vì sao \(n\log n\) nằm giữa \(n\) và \(n^2\)?

So sánh \(n\log n\) với \(n\):

\[
\frac{n\log n}{n}=\log n
\]

Vì \(\log n\) tăng không giới hạn, \(n\log n\) tăng nhanh hơn \(n\).

So sánh \(n\log n\) với \(n^2\):

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}
\longrightarrow0
\]

Do đó \(n\log n\) tăng chậm hơn \(n^2\). Ta có thứ tự:

\[
n\prec n\log n\prec n^2
\]

Điều này giải thích vì sao thuật toán sắp xếp \(\Theta(n\log n)\) thường có khả năng mở rộng tốt hơn một thuật toán sắp xếp đơn giản \(\Theta(n^2)\) khi \(n\) lớn, dù thuật toán bậc hai có thể dễ cài đặt và có hằng số nhỏ hơn.

## 11. Những yếu tố cần xét ngoài bậc tăng trưởng

Khi lựa chọn thuật toán, không nên chỉ nhìn vào số mũ hoặc ký hiệu tiệm cận. Cần xét thêm:

**Hệ số hằng và chi phí thực tế.** Hai thuật toán có bậc khác nhau nhưng thuật toán có bậc thấp hơn có thể có nhiều thao tác khởi tạo hoặc hệ số lớn. Với dữ liệu nhỏ, khác biệt này có thể quyết định thời gian chạy.

**Điều kiện dữ liệu.** Binary search cần dữ liệu có thứ tự. Nếu phải sắp xếp dữ liệu trước, tổng chi phí có thể gồm \(O(n\log n)\) cho sắp xếp và \(O(\log n)\) cho truy vấn. Nếu có nhiều truy vấn trên cùng dữ liệu, chi phí sắp xếp ban đầu có thể được phân bổ qua nhiều lần tìm kiếm.

**Chi phí phần tử.** Nếu mỗi phần tử là chuỗi dài \(L\), so sánh hoặc sao chép một phần tử có thể tốn \(O(L)\). Khi đó, biểu thức theo số phần tử \(n\) cần thêm tham số độ dài.

**Bộ nhớ và I/O.** Một thuật toán \(n\log n\) có thể dùng thêm bộ nhớ; thuật toán khác có thể tuyến tính nhưng đọc ghi dữ liệu nhiều lần. Với dữ liệu vượt RAM, số lần chuyển khối có thể quan trọng hơn số phép toán CPU.

**Trường hợp phân tích.** Tốt nhất, xấu nhất, trung bình và khấu hao là các cách nhìn khác nhau. Chẳng hạn, một thao tác tìm kiếm trong bảng băm thường có thời gian kỳ vọng \(O(1)\) dưới giả định băm phù hợp, nhưng trường hợp xấu nhất có thể là \(O(n)\).

## 12. Quy trình nhận diện tốc độ tăng trưởng

Khi phân tích một đoạn thuật toán, có thể làm theo các bước:

1. Xác định \(n\) đo đại lượng nào của đầu vào.
2. Xác định thao tác cơ bản và chi phí của thao tác đó trong mô hình đang dùng.
3. Đếm số lần thao tác được thực hiện theo \(n\).
4. Nếu một vòng lặp chia hoặc nhân biến theo tỷ lệ cố định, kiểm tra khả năng xuất hiện logarit.
5. Nếu thuật toán quét từng phần tử một số lần cố định, kiểm tra dạng tuyến tính.
6. Nếu có khoảng \(\log n\) tầng và mỗi tầng xử lý tổng cộng \(n\) phần tử, kiểm tra dạng \(n\log n\).
7. Rút gọn biểu thức và ghi rõ đang đưa ra cận trên \(O\) hay cận chặt \(\Theta\).
8. Xem xét hằng số, bộ nhớ, kích thước phần tử và điều kiện đầu vào trước khi chọn cách triển khai.

Ví dụ, với đoạn:

    i = 1
    while i < n:
        i = 2 * i

Sau \(k\) lần lặp, \(i=2^k\). Vòng lặp dừng khi \(2^k\geq n\), tức \(k\geq\log_2 n\), nên có \(\Theta(\log n)\) lần lặp.

Với đoạn:

    for i = 1 to n:
        process(array[i])

nếu mỗi lần xử lý có chi phí hằng số, tổng thời gian là \(\Theta(n)\).

Nếu mỗi lần xử lý lại duyệt toàn bộ mảng, chi phí trở thành \(\Theta(n^2)\). Cần phân tích phần thân vòng lặp thay vì chỉ nhìn số tầng lặp.

## 13. Bài tập tự kiểm tra

**Bài 1.** Một thuật toán đọc phần tử ở vị trí giữa của mảng rồi trả về giá trị đó. Trong mô hình mảng truy cập ngẫu nhiên, chi phí theo \(n\) là gì?

Đáp án: \(\Theta(1)\), vì chỉ thực hiện số thao tác cố định, không duyệt theo số phần tử.

**Bài 2.** Một vòng lặp bắt đầu với \(i=n\), sau mỗi lượt gán \(i=\lfloor i/2\rfloor\) và dừng khi \(i=0\). Số lượt lặp có bậc nào?

Đáp án: \(\Theta(\log n)\), vì giá trị giảm một nửa sau mỗi lượt.

**Bài 3.** Một thuật toán kiểm tra lần lượt từng phần tử trong mảng chưa sắp xếp. Trong trường hợp xấu nhất cần bao nhiêu phép kiểm tra?

Đáp án: \(n\) phép kiểm tra, nên thời gian là \(\Theta(n)\) nếu mỗi phép kiểm tra có chi phí hằng số.

**Bài 4.** Một thuật toán có \(\log_2 n\) tầng; ở mỗi tầng, tổng số phần tử được xử lý là \(n\). Tổng chi phí có bậc nào?

Đáp án: \(\Theta(n\log n)\), vì mỗi tầng có chi phí \(\Theta(n)\) và có \(\Theta(\log n)\) tầng.

**Bài 5.** Sắp xếp các hàm sau theo tốc độ tăng trưởng từ chậm đến nhanh:

\[
n\log n,\quad 1,\quad n,\quad \log n
\]

Đáp án:

\[
1\prec\log n\prec n\prec n\log n
\]

## 14. Kết luận

Bốn tốc độ tăng trưởng cần nhận diện là:

\[
\Theta(1),\qquad
\Theta(\log n),\qquad
\Theta(n),\qquad
\Theta(n\log n)
\]

Chi phí hằng số không tăng theo số phần tử; chi phí logarit thường xuất hiện khi phạm vi công việc được chia theo tỷ lệ cố định; chi phí tuyến tính thường xuất hiện khi quét dữ liệu; còn chi phí tuyến tính nhân logarit thường xuất hiện khi xử lý \(n\) phần tử qua khoảng \(\log n\) tầng.

Thứ tự \(1\prec\log n\prec n\prec n\log n\) cho biết xu hướng tăng trưởng khi đầu vào lớn. Để kết luận về một thuật toán cụ thể, vẫn cần nêu rõ kích thước đầu vào, mô hình chi phí, điều kiện dữ liệu và loại phân tích đang dùng.
