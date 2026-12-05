# Sắp xếp chọn và số phép so sánh không phụ thuộc nhiều vào thứ tự

Sắp xếp chọn (*selection sort*) xây dựng dần một tiền tố đã được sắp xếp. Ở mỗi lượt, thuật toán tìm phần tử nhỏ nhất trong phần chưa sắp xếp rồi đưa phần tử đó về đầu đoạn chưa xử lý. Điểm đáng chú ý của thuật toán là số phép so sánh khóa được xác định bởi kích thước đầu vào: với phiên bản chuẩn, nó luôn thực hiện đúng \(n(n-1)/2\) phép so sánh, dù mảng ban đầu đã tăng dần, giảm dần hay bị xáo trộn.

Đặc điểm này giúp ta phân biệt số phép so sánh với các chi phí khác. Số phép so sánh của sắp xếp chọn không thích nghi theo thứ tự đầu vào. Số lần hoán đổi, số lần ghi phần tử và thời gian thực tế có thể thay đổi theo dữ liệu, cách cài đặt và chi phí của phép so sánh. Thuật toán có thể hữu ích khi muốn giới hạn số lần ghi hoặc hoán đổi, nhưng thường không phù hợp với dữ liệu lớn vì thời gian vẫn tăng bậc hai ngay cả trên đầu vào đã được sắp xếp.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học này thuộc chương **Tìm kiếm và sắp xếp** và tập trung vào sắp xếp chọn, chứng minh tính đúng, đếm chính xác số phép so sánh, phân tích số lần hoán đổi và xác định giới hạn của thuật toán.

Sau bài học, bạn có thể:

- Mô tả cách sắp xếp chọn đưa phần tử nhỏ nhất của hậu tố chưa sắp xếp về đúng vị trí.
- Viết mã giả và mô phỏng từng lượt của thuật toán.
- Chứng minh tính đúng bằng bất biến vòng lặp.
- Đếm chính xác số phép so sánh khóa là \(n(n-1)/2\).
- Giải thích vì sao số phép so sánh không phụ thuộc thứ tự ban đầu của các phần tử.
- Phân biệt số phép so sánh với số hoán đổi, số lần ghi và thời gian chạy thực tế.
- Phân tích độ phức tạp thời gian và bộ nhớ trong trường hợp tốt, trung bình và xấu.
- Nhận biết tính không ổn định của phiên bản hoán đổi chuẩn và cách tạo biến thể ổn định.
- Chọn sắp xếp chọn khi chi phí ghi cao hoặc đầu vào nhỏ, đồng thời nhận ra khi nên dùng thuật toán khác.

## 1. Ý tưởng của sắp xếp chọn

Cho mảng gồm n phần tử:

\[
A[0],A[1],\ldots,A[n-1]
\]

Ta chia mảng thành hai vùng:

- **Tiền tố đã sắp xếp:** các vị trí từ 0 đến \(i-1\).
- **Hậu tố chưa sắp xếp:** các vị trí từ i đến \(n-1\).

Ở lượt i, thuật toán tìm phần tử nhỏ nhất trong hậu tố chưa sắp xếp rồi đổi chỗ phần tử đó với phần tử ở vị trí i. Sau lượt này, vị trí i chứa phần tử nhỏ nhất còn lại và tiền tố đã sắp xếp tăng thêm một phần tử.

Khi đã đặt đúng n-1 phần tử đầu, phần tử cuối tự động đúng vị trí vì nó là phần tử lớn nhất còn lại.

### 1.1. Ví dụ trực quan

Xét mảng:

\[
[29,\ 10,\ 14,\ 37,\ 13]
\]

Ở lượt đầu, phần chưa sắp xếp là toàn bộ mảng. Phần tử nhỏ nhất là 10, nên đổi 10 với phần tử đầu:

\[
[10,\ 29,\ 14,\ 37,\ 13]
\]

Ở lượt tiếp theo, bỏ qua vị trí đầu đã đúng. Trong đoạn còn lại, phần tử nhỏ nhất là 13:

\[
[10,\ 13,\ 14,\ 37,\ 29]
\]

Lượt thứ ba tìm 14; nó đã ở đầu đoạn chưa sắp xếp nên không cần hoán đổi:

\[
[10,\ 13,\ 14,\ 37,\ 29]
\]

Lượt thứ tư tìm 29 và đưa về vị trí thứ tư:

\[
[10,\ 13,\ 14,\ 29,\ 37]
\]

Mảng đã được sắp xếp.

### 1.2. Mỗi lượt đặt đúng một vị trí

Sau lượt i, phần tử ở vị trí i là phần tử nhỏ nhất trong toàn bộ các phần tử chưa được đặt trước đó. Vì mọi phần tử ở tiền tố đã nhỏ hơn hoặc bằng phần tử này, tiền tố mở rộng vẫn được sắp xếp.

Thuật toán không cần sắp xếp lại tiền tố. Các phần tử trong hậu tố có thể thay đổi thứ tự do thao tác hoán đổi, nhưng điều đó không ảnh hưởng đến tính đúng: ở lượt tiếp theo, thuật toán lại tìm phần tử nhỏ nhất trong toàn bộ hậu tố hiện tại.

## 2. Mã giả chuẩn

Phiên bản phổ biến sắp xếp tăng dần bằng cách tìm chỉ số phần tử nhỏ nhất trong đoạn chưa sắp xếp:

    function selection_sort(A):
        n = length(A)

        for i = 0 to n - 2:
            min_index = i

            for j = i + 1 to n - 1:
                if A[j] < A[min_index]:
                    min_index = j

            if min_index != i:
                swap(A[i], A[min_index])

        return A

Vòng ngoài chạy từ 0 đến n-2. Vòng trong duyệt mọi vị trí nằm sau i để tìm phần tử nhỏ nhất. Sau khi tìm xong, thuật toán chỉ cần tối đa một lần hoán đổi cho lượt đó.

Điều kiện **min_index != i** bỏ qua thao tác hoán đổi một phần tử với chính nó. Nếu bỏ điều kiện này và luôn gọi **swap**, kết quả sắp xếp vẫn đúng nhưng số lần gọi thao tác swap sẽ luôn là n-1; số lần đổi chỗ thực sự vẫn phụ thuộc dữ liệu.

### 2.1. Vai trò của phép so sánh

Điều kiện:

    if A[j] < A[min_index]:

so sánh khóa của phần tử đang xét với khóa nhỏ nhất đã tìm thấy. Nếu phần tử mới nhỏ hơn, cập nhật vị trí nhỏ nhất.

Dùng dấu **<** có nghĩa nếu hai phần tử bằng nhau, thuật toán giữ lại phần tử xuất hiện trước trong đoạn đang quét làm ứng viên nhỏ nhất. Điều này không đủ để làm thuật toán hoán đổi trở nên ổn định, nhưng giúp xác định rõ cách chọn khi có khóa bằng nhau.

Nếu muốn sắp xếp giảm dần, có thể thay phép so sánh bằng **>** để tìm phần tử lớn nhất. Số lượt quét và số phép so sánh không thay đổi.

### 2.2. Xử lý mảng có ít phần tử

- Với \(n=0\), vòng ngoài không chạy.
- Với \(n=1\), vòng ngoài không chạy.
- Với \(n=2\), chỉ có một lượt và một phép so sánh.

Vì vậy, thuật toán xử lý tự nhiên các mảng rỗng và mảng một phần tử. Không cần một nhánh đặc biệt để sắp xếp chúng.

## 3. Đếm chính xác số phép so sánh

Đây là đặc điểm quan trọng nhất của sắp xếp chọn chuẩn.

Ở lượt i, vòng trong bắt đầu tại \(j=i+1\) và kết thúc tại \(n-1\). Số lần kiểm tra điều kiện so sánh khóa là:

\[
(n-1)-(i+1)+1=n-i-1
\]

Vì vậy:

- Lượt 0 thực hiện \(n-1\) phép so sánh.
- Lượt 1 thực hiện \(n-2\) phép so sánh.
- Lượt 2 thực hiện \(n-3\) phép so sánh.
- ...
- Lượt n-2 thực hiện 1 phép so sánh.

Tổng số phép so sánh khóa là:

\[
\begin{aligned}
C(n)
&=(n-1)+(n-2)+\cdots+2+1\\
&=\sum_{i=0}^{n-2}(n-i-1)\\
&=\sum_{k=1}^{n-1}k\\
&=\frac{n(n-1)}2
\end{aligned}
\]

Do đó:

\[
\boxed{C(n)=\frac{n(n-1)}2}
\]

Đây là số phép so sánh chính xác của phiên bản chuẩn, không chỉ là một cận tiệm cận.

### 3.1. Vì sao thứ tự đầu vào không làm thay đổi số so sánh?

Vòng trong luôn quét hết hậu tố chưa sắp xếp. Thuật toán không dừng sớm khi thấy một phần tử đã nhỏ nhất ở đầu đoạn, vì nó vẫn phải kiểm tra tất cả phần tử còn lại để xác nhận không có phần tử nhỏ hơn.

Các giá trị của mảng chỉ quyết định biến **min_index** có được cập nhật hay không. Chúng không thay đổi số lần vòng trong chạy.

Vì vậy, cùng một n, các đầu vào sau đều có số phép so sánh bằng \(n(n-1)/2\):

- Mảng đã tăng dần.
- Mảng đã giảm dần.
- Mảng được xáo trộn ngẫu nhiên.
- Mảng có nhiều phần tử trùng nhau.
- Mảng mà phần tử nhỏ nhất của mỗi hậu tố luôn nằm ngay đầu hậu tố.

Đây là lý do nói số phép so sánh của sắp xếp chọn không phụ thuộc vào thứ tự ban đầu.

### 3.2. Ví dụ với n = 5

Với 5 phần tử:

\[
C(5)=\frac{5\cdot4}{2}=10
\]

Phân bố theo từng lượt là:

| Lượt | Độ dài hậu tố cần quét | Số so sánh |
|---:|---:|---:|
| 0 | 5 | 4 |
| 1 | 4 | 3 |
| 2 | 3 | 2 |
| 3 | 2 | 1 |
| Tổng |  | 10 |

Kết quả 10 không thay đổi nếu mảng đầu vào đã được sắp xếp hoặc đảo ngược.

### 3.3. So sánh hai đầu vào khác thứ tự

Xét hai mảng có cùng 5 phần tử:

\[
A_1=[1,2,3,4,5]
\]

\[
A_2=[5,4,3,2,1]
\]

Với cả hai mảng, thuật toán vẫn quét lần lượt các hậu tố có độ dài 5, 4, 3 và 2. Số so sánh là:

\[
4+3+2+1=10
\]

Ở \(A_1\), phần tử nhỏ nhất của mỗi hậu tố thường đã nằm ở đầu hậu tố nên không cần đổi chỗ. Ở \(A_2\), một số lượt cần hoán đổi. Số so sánh vẫn bằng nhau.

## 4. Truy hồi và phân tích tiệm cận

Ta có thể biểu diễn số phép so sánh bằng truy hồi:

\[
C(0)=C(1)=0
\]

và với \(n\geq2\):

\[
C(n)=C(n-1)+(n-1)
\]

Lý do là sau lượt đầu, thuật toán còn sắp xếp một đoạn gồm n-1 phần tử, đồng thời lượt đầu cần n-1 phép so sánh để tìm phần tử nhỏ nhất.

Khai triển:

\[
\begin{aligned}
C(n)
&=(n-1)+C(n-1)\\
&=(n-1)+(n-2)+C(n-2)\\
&=\cdots\\
&=(n-1)+(n-2)+\cdots+1
\end{aligned}
\]

Suy ra:

\[
C(n)=\frac{n(n-1)}2
\]

Khi n đủ lớn:

\[
C(n)=\frac12n^2-\frac12n
\]

Hạng bậc hai chi phối tốc độ tăng, nên:

\[
\boxed{C(n)=\Theta(n^2)}
\]

Vì số phép so sánh giống nhau trong mọi trường hợp, cận tốt nhất, trung bình và xấu nhất của số phép so sánh đều là \(\Theta(n^2)\).

### 4.1. Thời gian chạy trong mô hình chi phí đơn vị

Nếu mỗi phép so sánh khóa, cập nhật chỉ số và thao tác vòng lặp có chi phí hằng số, tổng thời gian là:

\[
T(n)=\Theta(n^2)
\]

Các thao tác ngoài vòng trong như khởi tạo **min_index** và hoán đổi có tổng số lần là O(n), nên không làm thay đổi bậc thời gian.

| Trường hợp | Số phép so sánh | Thời gian |
|---|---:|---:|
| Tốt nhất | \(n(n-1)/2\) | \(\Theta(n^2)\) |
| Trung bình | \(n(n-1)/2\) | \(\Theta(n^2)\) |
| Xấu nhất | \(n(n-1)/2\) | \(\Theta(n^2)\) |

Bảng này nói về phiên bản chuẩn và mô hình mỗi phép so sánh có chi phí hằng số. Nếu phép so sánh một khóa có chi phí thay đổi theo dữ liệu, thời gian thực tế còn phụ thuộc chi phí của từng phép so sánh dù số lần so sánh vẫn cố định.

### 4.2. Số phép so sánh không phải toàn bộ thời gian

Một chương trình còn thực hiện:

- Khởi tạo chỉ số nhỏ nhất.
- Kiểm tra điều kiện vòng lặp.
- Cập nhật chỉ số.
- Đọc và ghi phần tử.
- Hoán đổi dữ liệu.
- Tạo khóa hoặc gọi hàm so sánh do người dùng cung cấp.

Khi phân tích tiệm cận, các chi phí vòng lặp và cập nhật thông thường có cùng bậc O(n²) hoặc thấp hơn. Nếu mỗi phép so sánh là một thao tác phức tạp, chẳng hạn so sánh chuỗi dài, cần tính thêm độ dài khóa.

## 5. Chứng minh tính đúng bằng bất biến vòng lặp

Ta chứng minh sắp xếp chọn tăng dần bằng bất biến của vòng ngoài.

**Bất biến:** trước khi bắt đầu lượt i, tiền tố \(A[0..i-1]\):

1. Đã được sắp xếp tăng dần.
2. Chứa i phần tử nhỏ nhất của mảng ban đầu.
3. Mỗi phần tử trong tiền tố không lớn hơn bất kỳ phần tử nào trong hậu tố \(A[i..n-1]\).

### 5.1. Khởi tạo

Trước lượt đầu tiên, i = 0. Tiền tố \(A[0..-1]\) là đoạn rỗng.

Đoạn rỗng đã được sắp xếp và chứa đúng 0 phần tử nhỏ nhất. Điều kiện không có phần tử trong tiền tố cũng không lớn hơn phần tử hậu tố được thỏa mãn một cách hiển nhiên.

Vì vậy, bất biến đúng trước lượt đầu.

### 5.2. Duy trì

Giả sử bất biến đúng trước lượt i.

Vòng trong quét toàn bộ hậu tố \(A[i..n-1]\) và tìm chỉ số **min_index** của phần tử nhỏ nhất trong đoạn này.

Sau khi đổi \(A[i]\) với \(A[min\_index]\), phần tử nhỏ nhất của hậu tố được đặt tại vị trí i.

Theo giả thuyết quy nạp, mọi phần tử trong tiền tố cũ đều không lớn hơn mọi phần tử của hậu tố. Vì phần tử vừa chọn là nhỏ nhất trong hậu tố, tiền tố mới \(A[0..i]\):

- Vẫn được sắp xếp tăng dần.
- Chứa đúng i+1 phần tử nhỏ nhất của mảng.
- Không có phần tử hậu tố nào nhỏ hơn phần tử cuối tiền tố mới.

Do đó, bất biến được duy trì cho lượt tiếp theo.

### 5.3. Kết thúc

Vòng ngoài kết thúc sau lượt \(n-2\). Khi đó, tiền tố \(A[0..n-2]\) chứa n-1 phần tử nhỏ nhất và đã được sắp xếp.

Chỉ còn một phần tử ở vị trí n-1. Phần tử này phải là phần tử lớn nhất còn lại, nên toàn bộ mảng được sắp xếp tăng dần.

Vì thuật toán chỉ hoán đổi phần tử nên nó cũng bảo toàn đa tập phần tử đầu vào. Do đó, đầu ra là một hoán vị của đầu vào và có thứ tự tăng dần.

## 6. Số lần hoán đổi và số lần ghi

Số phép so sánh luôn cố định, nhưng số lần hoán đổi phụ thuộc vào vị trí phần tử nhỏ nhất ở mỗi lượt.

Với mã giả có điều kiện:

    if min_index != i:
        swap(A[i], A[min_index])

mỗi lượt thực hiện tối đa một hoán đổi thực sự. Có n-1 lượt, nên:

\[
0\leq S(n)\leq n-1
\]

Trong đó S(n) là số lần hoán đổi thực sự.

- Nếu mảng đã tăng dần và các khóa được so sánh theo thứ tự thông thường, không có lần hoán đổi nào.
- Với một số hoán vị khác, nhiều lượt phải đổi chỗ.
- Số hoán đổi không nhất thiết bằng số phép so sánh và thường nhỏ hơn nhiều.

### 6.1. Ví dụ không cần hoán đổi

Với:

\[
[1,2,3,4,5]
\]

Ở mỗi lượt, phần tử nhỏ nhất của hậu tố đã ở đầu hậu tố. **min_index** luôn bằng i. Vì vậy, số hoán đổi thực sự là 0, nhưng số phép so sánh vẫn là 10.

### 6.2. Ví dụ cần n-1 hoán đổi

Xét:

\[
[2,3,4,1]
\]

- Lượt 0 tìm 1 và đổi với 2: \([1,3,4,2]\).
- Lượt 1 tìm 2 và đổi với 3: \([1,2,4,3]\).
- Lượt 2 tìm 3 và đổi với 4: \([1,2,3,4]\).

Có 3 hoán đổi, đúng bằng n-1. Số phép so sánh vẫn là:

\[
3+2+1=6
\]

### 6.3. Số lần ghi dữ liệu

Một lần hoán đổi thông thường có thể cần ba phép gán:

    temp = A[i]
    A[i] = A[min_index]
    A[min_index] = temp

Nếu chỉ hoán đổi khi hai chỉ số khác nhau, số lần ghi dữ liệu do swap tỷ lệ với số hoán đổi thực sự. Vì số hoán đổi tối đa n-1, số lần ghi do hoán đổi là O(n).

Đây là điểm khác biệt đáng kể so với một số thuật toán sắp xếp khác có thể thực hiện O(n²) lần dịch chuyển hoặc ghi phần tử trong trường hợp xấu.

Tuy nhiên, số lần ghi thấp không đồng nghĩa thuật toán nhanh hơn trong mọi môi trường. Nếu phép so sánh rẻ và bộ nhớ có thể ghi nhanh, chi phí n² phép so sánh vẫn là nút thắt.

## 7. Sắp xếp chọn có thích nghi với đầu vào không?

Một thuật toán sắp xếp được gọi là thích nghi (*adaptive*) khi có thể tận dụng cấu trúc có sẵn của đầu vào, chẳng hạn các đoạn đã có thứ tự, để giảm công việc.

Sắp xếp chọn chuẩn không thích nghi theo thứ tự đầu vào nếu xét số phép so sánh. Ngay cả khi mảng đã tăng dần, thuật toán vẫn quét toàn bộ hậu tố ở từng lượt.

### 7.1. Vì sao không thể dừng sớm trong một lượt?

Giả sử phần tử đầu hậu tố hiện tại nhỏ hơn tất cả phần tử đã gặp. Thuật toán chưa thể kết luận nó là nhỏ nhất vì một phần tử ở cuối hậu tố vẫn có thể nhỏ hơn.

Muốn xác nhận phần tử nhỏ nhất của một tập gồm k phần tử theo cách tổng quát, cần kiểm tra các phần tử còn lại. Với so sánh cặp đôi, việc tìm min cần ít nhất k-1 phép so sánh trong trường hợp tổng quát.

Sắp xếp chọn thực hiện đúng số phép so sánh cần thiết để tìm min của từng hậu tố. Nó không có một phép kiểm tra đơn giản ở đầu lượt để chứng minh cả hậu tố đã có thứ tự và bỏ qua lượt đó.

### 7.2. So sánh với sắp xếp chèn

Sắp xếp chèn (*insertion sort*) có thể chạy gần tuyến tính trên mảng đã tăng dần, vì mỗi phần tử chỉ cần so sánh với phần tử đứng ngay trước và không phải dịch chuyển.

Sắp xếp chọn vẫn thực hiện:

\[
\frac{n(n-1)}2
\]

phép so sánh trên mảng đã tăng dần.

| Đặc điểm | Sắp xếp chọn | Sắp xếp chèn |
|---|---|---|
| So sánh trên đầu vào đã tăng dần | \(\Theta(n^2)\) | \(\Theta(n)\) |
| Thời gian xấu nhất | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Số lần ghi/di chuyển | Tối đa O(n) hoán đổi trong phiên bản chuẩn | Có thể O(n²) dịch chuyển |
| Thích nghi với dữ liệu gần có thứ tự | Không đáng kể | Có |
| Ổn định ở phiên bản chuẩn | Không | Có thể ổn định |

Sắp xếp chèn có thể là lựa chọn tốt hơn khi đầu vào nhỏ hoặc gần có thứ tự. Sắp xếp chọn có thể phù hợp khi số lần ghi bộ nhớ cần được hạn chế.

## 8. Tính ổn định

Một thuật toán sắp xếp ổn định giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau.

Phiên bản sắp xếp chọn chuẩn dùng hoán đổi có thể không ổn định.

### 8.1. Ví dụ làm thay đổi thứ tự phần tử bằng nhau

Xét các phần tử có khóa và nhãn:

\[
[(4,a),(4,b),(3,c)]
\]

Hai phần tử đầu có cùng khóa 4, trong đó a đứng trước b.

Ở lượt đầu, thuật toán tìm phần tử nhỏ nhất là \((3,c)\) rồi đổi với phần tử đầu:

\[
[(3,c),(4,b),(4,a)]
\]

Thứ tự của hai phần tử khóa 4 đã bị đảo. Vì vậy, phiên bản hoán đổi chuẩn không bảo đảm ổn định.

### 8.2. Biến thể ổn định bằng dịch chuyển

Có thể tạo biến thể ổn định bằng cách tìm phần tử nhỏ nhất rồi lấy nó ra, dịch các phần tử đứng trước nó sang phải một vị trí và chèn phần tử nhỏ nhất vào vị trí i.

Mã giả:

    function stable_selection_sort(A):
        n = length(A)

        for i = 0 to n - 2:
            min_index = i

            for j = i + 1 to n - 1:
                if A[j] < A[min_index]:
                    min_index = j

            min_value = A[min_index]

            while min_index > i:
                A[min_index] = A[min_index - 1]
                min_index = min_index - 1

            A[i] = min_value

        return A

Biến thể này không đổi chỗ phần tử nhỏ nhất với phần tử đầu. Nó giữ phần tử nhỏ nhất tạm thời, dịch đoạn nằm giữa sang phải và chèn phần tử vào đầu đoạn.

Nếu phép so sánh chỉ cập nhật min khi khóa mới **nhỏ hơn nghiêm ngặt**, phần tử đầu tiên trong đoạn có khóa nhỏ nhất được chọn. Các phần tử bằng khóa ở trước nó được giữ thứ tự khi dịch chuyển, nên tính ổn định được bảo toàn.

### 8.3. Đánh đổi của biến thể ổn định

Số phép so sánh khóa vẫn là:

\[
\frac{n(n-1)}2
\]

vì mỗi lượt vẫn quét toàn bộ hậu tố để tìm min.

Nhưng số lần dịch chuyển có thể lên đến O(n²). Vì vậy:

- Phiên bản hoán đổi chuẩn có tối đa n-1 lần hoán đổi thực sự.
- Phiên bản ổn định có thể dịch chuyển nhiều phần tử trong mỗi lượt.
- Cả hai vẫn có thời gian \(\Theta(n^2)\) theo mô hình phép toán đơn vị.
- Cả hai có thể dùng O(1) bộ nhớ phụ nếu phần tử được di chuyển tại chỗ và biến tạm có kích thước hằng số.

Tính ổn định có thể quan trọng khi sắp xếp nhiều tiêu chí theo nhiều lượt hoặc khi thứ tự ban đầu của các phần tử bằng khóa mang ý nghĩa.

## 9. Bộ nhớ phụ

Sắp xếp chọn chuẩn làm việc trực tiếp trên mảng đầu vào. Nó chỉ cần một số biến:

- Chỉ số lượt i.
- Chỉ số quét j.
- Chỉ số phần tử nhỏ nhất.
- Biến tạm khi hoán đổi.

Số biến không phụ thuộc n, nên bộ nhớ phụ là:

\[
\boxed{M_{\text{aux}}(n)=O(1)}
\]

Đây là thuật toán sắp xếp tại chỗ (*in-place*) theo mô hình bộ nhớ phụ thông thường.

### 9.1. Phân biệt bộ nhớ phụ và bộ nhớ đầu vào

Khi báo cáo độ phức tạp không gian, cần nói rõ có tính mảng đầu vào hay không.

- Bộ nhớ chứa mảng đầu vào: O(n).
- Bộ nhớ phụ của thuật toán: O(1).
- Nếu dùng biến tạm có kích thước phụ thuộc kích thước phần tử, chi phí lưu trữ phần tử tạm cần được tính theo mô hình dữ liệu.

Trong phân tích thuật toán sắp xếp, thông thường ta báo cáo bộ nhớ phụ để so sánh mức cấp phát thêm của các thuật toán.

## 10. Cận dưới và ý nghĩa của số so sánh

Với thuật toán sắp xếp dựa trên so sánh, một kết quả cơ bản cho biết trong trường hợp xấu nhất, cần ít nhất:

\[
\Omega(n\log n)
\]

phép so sánh để sắp xếp n phần tử phân biệt trong mô hình so sánh tổng quát.

Sắp xếp chọn dùng:

\[
\Theta(n^2)
\]

phép so sánh. Vì vậy, nó không đạt cận tiệm cận tối ưu cho sắp xếp so sánh tổng quát khi n tăng lớn.

Điều này không làm thuật toán trở nên vô dụng. Cận dưới \(\Omega(n\log n)\) nói về yêu cầu tối thiểu trong mô hình tổng quát; nó không khẳng định mọi thuật toán cụ thể phải đạt cận đó. Một thuật toán đơn giản bậc hai vẫn có thể phù hợp với n nhỏ, dữ liệu đặc biệt hoặc môi trường có chi phí ghi cao.

### 10.1. Vì sao sắp xếp chọn không vi phạm cận dưới?

Sắp xếp chọn không chạy nhanh hơn cận dưới. Nó dùng nhiều phép so sánh hơn mức cần thiết khi n lớn.

Ví dụ, khi n = 1.000:

\[
C(1000)=\frac{1000\cdot999}{2}=499\,500
\]

Trong khi \(n\log_2 n\) có bậc nhỏ hơn nhiều. Khoảng cách này tăng khi n tăng.

### 10.2. Khi khóa có cấu trúc đặc biệt

Cận dưới \(\Omega(n\log n)\) áp dụng cho mô hình sắp xếp so sánh tổng quát với các khóa phân biệt và không có giả định bổ sung về miền giá trị.

Nếu khóa là số nguyên trong miền nhỏ hoặc có cấu trúc đặc biệt, các thuật toán không dựa hoàn toàn vào so sánh như counting sort hoặc radix sort có thể đạt thời gian khác. Vì vậy, không nên áp dụng cận dưới của mô hình so sánh cho mọi thuật toán sắp xếp.

## 11. Chi phí khi phép so sánh đắt

Số phép so sánh của sắp xếp chọn cố định, nhưng thời gian có thể phụ thuộc mạnh vào chi phí mỗi phép so sánh.

Ví dụ, nếu mỗi phần tử là một chuỗi dài hoặc một bản ghi cần so sánh nhiều trường, phép so sánh có thể không phải O(1).

Gọi \(c_{\text{cmp}}(i,j)\) là chi phí so sánh khóa ở lần so sánh thứ i,j. Tổng chi phí so sánh là tổng của các chi phí này qua đúng \(n(n-1)/2\) lần gọi comparator.

Nếu mỗi phép so sánh có chi phí tối đa L, ta có cận:

\[
T_{\text{compare}}(n)=O(n^2L)
\]

Nếu so sánh chuỗi thường dừng tại ký tự khác nhau đầu tiên, chi phí trung bình có thể thấp hơn độ dài chuỗi tối đa; nhưng số lần gọi comparator vẫn cố định.

### 11.1. Tách khóa khỏi bản ghi

Một cách thực tế là trích xuất khóa nhỏ gọn trước khi sắp xếp. Ví dụ, thay vì so sánh toàn bộ hồ sơ, có thể so sánh một trường số hoặc một khóa chuẩn hóa.

Tuy nhiên, việc trích xuất khóa cũng có chi phí và có thể cần bộ nhớ phụ. Khi đánh giá, hãy tính cả:

- Chi phí tạo khóa.
- Chi phí so sánh khóa.
- Chi phí di chuyển bản ghi.
- Chi phí lưu ánh xạ giữa khóa và bản ghi.

Sắp xếp chọn hạn chế số lần hoán đổi, nhưng vẫn thực hiện nhiều phép so sánh.

## 12. Khi nào sắp xếp chọn hữu ích?

Sắp xếp chọn có một số ưu điểm:

- Mã giả ngắn và dễ hiểu.
- Dễ chứng minh tính đúng.
- Bộ nhớ phụ O(1).
- Số lần hoán đổi thực sự tối đa n-1 ở phiên bản chuẩn.
- Số phép so sánh chính xác và dễ dự đoán.
- Không cần cấp phát mảng phụ lớn.

Nó có thể phù hợp:

- Khi n rất nhỏ.
- Khi chi phí ghi hoặc di chuyển phần tử cao hơn đáng kể chi phí đọc và so sánh.
- Khi cần một thuật toán đơn giản, dễ kiểm tra.
- Khi dữ liệu nằm trên thiết bị có số lần ghi bị hạn chế, với điều kiện vẫn chấp nhận số lần đọc/so sánh bậc hai.
- Khi mục tiêu giảng dạy là minh họa bất biến vòng lặp và đếm phép toán.

### 12.1. Khi không nên chọn sắp xếp chọn

Không nên dùng nó làm lựa chọn mặc định cho dữ liệu lớn vì:

- Thời gian luôn là \(\Theta(n^2)\) theo mô hình so sánh đơn vị.
- Không tận dụng được đầu vào đã gần có thứ tự.
- Không ổn định ở phiên bản hoán đổi chuẩn.
- Số phép so sánh lớn hơn các thuật toán sắp xếp so sánh hiệu quả khi n lớn.

Các lựa chọn phổ biến hơn gồm:

- Merge sort: \(\Theta(n\log n)\), ổn định, thường cần O(n) bộ nhớ phụ cho mảng.
- Heapsort: \(\Theta(n\log n)\) trong trường hợp xấu nhất, O(1) bộ nhớ phụ theo cách cài đặt tại chỗ, không ổn định.
- Quicksort: trung bình \(\Theta(n\log n)\), nhưng phiên bản cơ bản có thể xấu nhất \(\Theta(n^2)\); có nhiều biến thể giảm rủi ro.
- Insertion sort: \(\Theta(n)\) trên đầu vào đã tăng dần và \(\Theta(n^2)\) trong trường hợp xấu nhất; ổn định và hữu ích với mảng nhỏ hoặc gần có thứ tự.

Việc chọn thuật toán cần cân nhắc thời gian, bộ nhớ, tính ổn định, số lần ghi và cấu trúc đầu vào.

## 13. Mô phỏng và kiểm chứng bằng bộ đếm

Khi học hoặc kiểm tra cài đặt, có thể thêm bộ đếm số phép so sánh và số hoán đổi.

    function selection_sort_count(A):
        n = length(A)
        comparisons = 0
        swaps = 0

        for i = 0 to n - 2:
            min_index = i

            for j = i + 1 to n - 1:
                comparisons = comparisons + 1

                if A[j] < A[min_index]:
                    min_index = j

            if min_index != i:
                swap(A[i], A[min_index])
                swaps = swaps + 1

        return A, comparisons, swaps

Với mọi mảng có n phần tử, bộ đếm **comparisons** phải bằng:

\[
\frac{n(n-1)}2
\]

Bộ đếm **swaps** có thể thay đổi theo đầu vào và nằm trong đoạn từ 0 đến n-1.

### 13.1. Bảng thử nghiệm

Với n = 5, có thể thử các đầu vào:

| Đầu vào | Số phép so sánh dự kiến | Số hoán đổi thực sự |
|---|---:|---:|
| **[1, 2, 3, 4, 5]** | 10 | 0 |
| **[5, 4, 3, 2, 1]** | 10 | Phụ thuộc lượt chọn; không vượt 4 |
| **[3, 1, 5, 2, 4]** | 10 | Phụ thuộc dữ liệu; không vượt 4 |
| **[2, 2, 1, 1, 2]** | 10 | Phụ thuộc cách chọn phần tử bằng nhau; không vượt 4 |

Nếu số phép so sánh khác 10, cần kiểm tra lại giới hạn vòng lặp hoặc vị trí bắt đầu của vòng trong.

### 13.2. Đo thời gian thực tế

Khi đo thời gian, nên thử nhiều kích thước n và nhiều dạng đầu vào:

- Đã tăng dần.
- Đã giảm dần.
- Ngẫu nhiên.
- Nhiều khóa trùng.
- Các bản ghi có khóa dài hoặc comparator đắt.

Dự đoán lý thuyết là số phép so sánh tăng theo \(n^2\), không phụ thuộc thứ tự. Thời gian thực tế có thể dao động do bộ nhớ đệm CPU, cách cấp phát, comparator, hệ thống chạy nền và trình biên dịch.

Đo nhiều lần và dùng cùng môi trường giúp tránh kết luận từ một lần chạy đơn lẻ.

## 14. Những biến thể và chi tiết cài đặt

### 14.1. Tìm phần tử lớn nhất và đặt về cuối

Có thể xây dựng phiên bản đối xứng: mỗi lượt tìm phần tử lớn nhất trong đoạn chưa sắp xếp rồi đưa về cuối đoạn đó.

Nếu mỗi lượt loại bỏ một phần tử, số phép so sánh vẫn là:

\[
(n-1)+(n-2)+\cdots+1
\]

nên kết quả không đổi.

### 14.2. Bỏ qua hoán đổi khi phần tử đã đúng vị trí

Điều kiện **min_index != i** tránh ghi dữ liệu khi phần tử nhỏ nhất đã ở đầu đoạn chưa sắp xếp. Nó giảm số lần ghi và tránh một thao tác swap vô ích.

Điều kiện này không giảm số phép so sánh vì vòng trong vẫn quét toàn bộ hậu tố.

### 14.3. Phần tử trùng nhau

Nếu có nhiều phần tử cùng giá trị nhỏ nhất, cách dùng **<** giữ phần tử đầu tiên gặp được làm min. Nếu dùng **<=**, chỉ số min có thể chuyển sang phần tử bằng nhau ở phía sau.

Cả hai cách vẫn sắp xếp đúng về giá trị khóa và đều có cùng số phép so sánh. Tuy nhiên, lựa chọn phần tử bằng nhau có thể ảnh hưởng số hoán đổi và tính ổn định.

### 14.4. Comparator và thứ tự hợp lệ

Một thuật toán sắp xếp cần phép so sánh tạo ra một thứ tự nhất quán, thường là thứ tự toàn phần hoặc thứ tự yếu nghiêm ngặt theo hợp đồng của ngôn ngữ.

Nếu comparator không nhất quán, chẳng hạn quan hệ a nhỏ hơn b và b nhỏ hơn c nhưng c cũng nhỏ hơn a, không có một thứ tự tăng dần hợp lệ để thuật toán bảo đảm.

Với số thực có NaN hoặc kiểu dữ liệu tùy biến, cần xác định rõ quy tắc sắp xếp. Phân tích số lần gọi comparator vẫn đúng theo vòng lặp, nhưng tính đúng của kết quả phụ thuộc hợp đồng so sánh.

## 15. Quy trình phân tích sắp xếp chọn

Khi đánh giá một cài đặt sắp xếp chọn, hãy thực hiện theo trình tự:

1. **Xác định hướng sắp xếp.** Tăng dần hay giảm dần, và comparator có thứ tự nhất quán hay không.
2. **Xác định vùng chưa sắp xếp.** Ở lượt i, đoạn cần quét là \(A[i..n-1]\).
3. **Đếm số so sánh mỗi lượt.** Lượt i có \(n-i-1\) phép so sánh khóa.
4. **Cộng các lượt.** Tổng bằng \(n(n-1)/2\).
5. **Chứng minh bất biến.** Tiền tố đã sắp xếp chứa các phần tử nhỏ nhất.
6. **Tách các loại chi phí.** So sánh, cập nhật chỉ số, hoán đổi, ghi dữ liệu và cấp phát.
7. **Phân tích mọi trường hợp.** Số so sánh luôn bậc hai; số hoán đổi phụ thuộc dữ liệu.
8. **Xét ổn định.** Phiên bản hoán đổi chuẩn không ổn định; biến thể dịch chuyển có thể ổn định.
9. **Xác định mô hình bộ nhớ.** Bộ nhớ phụ chuẩn là O(1).
10. **So sánh với yêu cầu thực tế.** Cân nhắc kích thước đầu vào, chi phí comparator, chi phí ghi và khả năng tận dụng thứ tự có sẵn.

## 16. Bài tập tự kiểm tra

### Bài 1: Đếm phép so sánh

Một mảng có 8 phần tử. Sắp xếp chọn chuẩn thực hiện bao nhiêu phép so sánh khóa?

**Đáp án tham khảo:**

\[
C(8)=\frac{8\cdot7}{2}=28
\]

### Bài 2: Đầu vào đã sắp xếp

Nếu mảng đã tăng dần, sắp xếp chọn có thể bỏ qua toàn bộ các lượt không?

**Đáp án tham khảo:** Không. Mỗi lượt vẫn phải quét toàn bộ hậu tố để xác nhận phần tử nhỏ nhất. Số phép so sánh vẫn là \(n(n-1)/2\). Chỉ số min thường không đổi nên có thể không cần hoán đổi.

### Bài 3: Truy hồi số so sánh

Lập truy hồi cho số phép so sánh C(n) của sắp xếp chọn.

**Đáp án tham khảo:**

\[
C(0)=C(1)=0,\qquad C(n)=C(n-1)+(n-1)
\]

Giải ra \(C(n)=n(n-1)/2\).

### Bài 4: So sánh và hoán đổi

Với n = 6, số phép so sánh là 15. Số hoán đổi có nhất thiết bằng 15 không?

**Đáp án tham khảo:** Không. Phiên bản chuẩn chỉ thực hiện tối đa một hoán đổi thực sự ở mỗi lượt, nên số hoán đổi không vượt quá 5. Nó phụ thuộc vị trí phần tử nhỏ nhất của từng hậu tố.

### Bài 5: Độ phức tạp

Nêu thời gian tốt nhất, trung bình và xấu nhất của sắp xếp chọn chuẩn theo mô hình phép so sánh có chi phí hằng số.

**Đáp án tham khảo:** Cả ba đều là \(\Theta(n^2)\), vì số phép so sánh chính xác luôn bằng \(n(n-1)/2\).

### Bài 6: Bộ nhớ

Vì sao sắp xếp chọn có bộ nhớ phụ O(1)?

**Đáp án tham khảo:** Thuật toán sắp xếp trực tiếp trên mảng và chỉ giữ một số biến chỉ số cùng một biến tạm cho hoán đổi, không cần cấu trúc phụ tăng theo n.

### Bài 7: Tính ổn định

Cho các phần tử \((4,a),(4,b),(3,c)\). Hãy mô phỏng lượt đầu và cho biết thứ tự hai phần tử khóa 4 thay đổi thế nào.

**Đáp án tham khảo:** Thuật toán đổi \((3,c)\) với \((4,a)\), tạo \((3,c),(4,b),(4,a)\). Thứ tự a và b bị đảo, nên phiên bản hoán đổi chuẩn không ổn định.

### Bài 8: Biến thể ổn định

Vì sao lấy phần tử nhỏ nhất ra rồi dịch các phần tử trước nó sang phải có thể bảo toàn tính ổn định?

**Đáp án tham khảo:** Việc dịch chuyển giữ nguyên thứ tự tương đối của các phần tử nằm giữa vị trí đầu và vị trí min. Nếu chỉ cập nhật min khi khóa mới nhỏ hơn nghiêm ngặt, phần tử đầu tiên trong nhóm khóa nhỏ nhất được chọn. Vì vậy, các phần tử bằng khóa không bị đổi thứ tự tương đối.

### Bài 9: Lựa chọn thuật toán

Một mảng lớn thường đã gần tăng dần. Vì sao sắp xếp chọn thường không phải lựa chọn tốt?

**Đáp án tham khảo:** Số phép so sánh vẫn là \(\Theta(n^2)\), không tận dụng được thứ tự có sẵn. Sắp xếp chèn có thể chỉ cần \(\Theta(n)\) thời gian trên đầu vào đã tăng dần hoặc gần tăng dần.

### Bài 10: Chi phí ghi

Một thiết bị có chi phí ghi dữ liệu cao nhưng đọc và so sánh rẻ. Đặc điểm nào của sắp xếp chọn có thể hữu ích?

**Đáp án tham khảo:** Phiên bản hoán đổi chuẩn chỉ thực hiện tối đa n-1 hoán đổi thực sự, tức O(n) hoán đổi, dù vẫn có \(\Theta(n^2)\) phép so sánh. Cần cân nhắc tổng chi phí đọc, so sánh và ghi của môi trường cụ thể.

## 17. Ghi nhớ

Sắp xếp chọn chia mảng thành tiền tố đã sắp xếp và hậu tố chưa sắp xếp. Ở mỗi lượt, thuật toán tìm phần tử nhỏ nhất trong hậu tố rồi đưa nó về đầu hậu tố. Bất biến vòng lặp cho thấy sau mỗi lượt, tiền tố chứa thêm một phần tử nhỏ nhất đúng vị trí; khi chỉ còn một phần tử, toàn mảng đã được sắp xếp.

Ở lượt i, thuật toán thực hiện \(n-i-1\) phép so sánh. Tổng số phép so sánh chính xác là:

\[
C(n)=\frac{n(n-1)}2=\Theta(n^2)
\]

Con số này giống nhau với đầu vào tăng dần, giảm dần, ngẫu nhiên hoặc có phần tử trùng. Phiên bản hoán đổi chuẩn chỉ cần tối đa n-1 hoán đổi thực sự và O(1) bộ nhớ phụ, nhưng không ổn định và không thích nghi với đầu vào gần có thứ tự. Hãy tách riêng số so sánh, số lần ghi, số hoán đổi và thời gian thực tế khi đánh giá thuật toán hoặc quyết định có nên sử dụng nó.
