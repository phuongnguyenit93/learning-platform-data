# Quicksort với phân hoạch cân bằng, lệch và nhiều khóa trùng

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Tìm kiếm và sắp xếp**. Quicksort là thuật toán sắp xếp dựa trên phân hoạch: chọn một phần tử làm pivot, đưa các phần tử nhỏ hơn pivot về một phía và các phần tử lớn hơn về phía còn lại, sau đó sắp xếp đệ quy các vùng con. Thời gian của thuật toán phụ thuộc mạnh vào kích thước các vùng được tạo ra.

Nếu phân hoạch gần cân bằng, cây đệ quy có chiều cao logarithm và thời gian thường là \(\Theta(n\log n)\). Nếu phân hoạch liên tục lệch, một vùng gần như chứa toàn bộ phần tử còn lại, thời gian có thể tăng thành \(\Theta(n^2)\). Khi dữ liệu có nhiều khóa trùng, cách xử lý phần tử bằng pivot cũng quan trọng: phân hoạch hai phía thiếu cẩn thận có thể tạo ra các nhánh lớn không cần thiết, còn phân hoạch ba vùng có thể gom tất cả phần tử bằng pivot vào một vùng và loại chúng khỏi các lời gọi tiếp theo.

## 1. Quicksort và bước phân hoạch

Cho mảng A có n phần tử. Một lời gọi Quicksort trên đoạn chỉ số từ low đến high thực hiện:

1. Nếu đoạn có không quá một phần tử, đoạn đã được sắp xếp.
2. Chọn một phần tử pivot trong đoạn.
3. Phân hoạch đoạn theo quan hệ với pivot.
4. Gọi đệ quy để sắp xếp các vùng con chưa được sắp xếp.

Trong phiên bản phân hoạch hai phía, nếu pivot cuối cùng nằm ở vị trí p, các phần tử bên trái được đặt không lớn hơn pivot và các phần tử bên phải không nhỏ hơn pivot. Khi đó:

~~~text
QUICKSORT(A, low, high):
    if low >= high:
        return

    p = PARTITION(A, low, high)
    QUICKSORT(A, low, p - 1)
    QUICKSORT(A, p + 1, high)
~~~

Điều kiện phân hoạch cụ thể phụ thuộc thuật toán PARTITION. Một số cách đặt phần tử bằng pivot vào phía trái, một số cách đặt vào phía phải, và một số cách chia thành ba vùng. Phần chứng minh đúng đắn phải sử dụng đúng bất biến của cách phân hoạch đang chọn.

### 1.1. Chi phí của một lần phân hoạch

Một lần phân hoạch thông thường quét qua đoạn hiện tại một số lần hằng số. Mỗi phần tử được so sánh với pivot và có thể được đổi chỗ hoặc di chuyển.

Với đoạn có m phần tử, chi phí phân hoạch là:

\[
P(m)=\Theta(m)
\]

Nếu các lời gọi con có kích thước k và \(m-k-1\), truy hồi thời gian có dạng:

\[
T(m)=T(k)+T(m-k-1)+\Theta(m)
\]

Hạng tử tuyến tính là chi phí tại nút hiện tại, gồm chọn pivot nếu thao tác đó có chi phí hằng số hoặc tuyến tính, phân hoạch và các thao tác quản lý đoạn. Hai số hạng T mô tả công việc của các lời gọi con.

Để phân tích Quicksort, câu hỏi then chốt là k thay đổi như thế nào ở các lời gọi.

### 1.2. Tính đúng đắn của phân hoạch

Sau khi phân hoạch, pivot phải ở vị trí sao cho mọi phần tử ở vùng trái thỏa điều kiện thứ tự với pivot và mọi phần tử ở vùng phải thỏa điều kiện ngược lại. Khi hai vùng được sắp xếp đệ quy, toàn bộ đoạn sẽ được sắp xếp.

Một lập luận quy nạp:

- Đoạn có 0 hoặc 1 phần tử đã được sắp xếp.
- Giả sử các lời gọi con sắp xếp đúng vùng trái và vùng phải.
- Phân hoạch bảo đảm mọi phần tử trái không lớn hơn mọi phần tử phải theo quan hệ với pivot.
- Vì pivot nằm giữa hai vùng, ghép ba phần lại cho một đoạn có thứ tự không giảm.

Với dữ liệu có khóa trùng, cần xác định rõ dấu bằng được xử lý thế nào. Nếu vùng trái cho phép bằng pivot và vùng phải cũng cho phép bằng pivot, các phần tử bằng nhau có thể xuất hiện ở cả hai phía; điều đó có thể đúng về thứ tự nhưng ảnh hưởng đến độ cân bằng và hiệu năng.

## 2. Phân hoạch cân bằng: thời gian \(\Theta(n\log n)\)

Phân hoạch cân bằng xảy ra khi hai vùng con có kích thước gần bằng nhau. Với n phần tử, mỗi vùng có xấp xỉ n/2 phần tử. Truy hồi lý tưởng:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Đây là dạng chuẩn của định lý Master với a = 2, b = 2 và chi phí cục bộ f(n) = Θ(n).

Ta có:

\[
n^{\log_2 2}=n
\]

Chi phí cục bộ cùng bậc với \(n^{\log_2 2}\), nên:

\[
T(n)=\Theta(n\log n)
\]

### 2.1. Nhìn bằng cây đệ quy

Ở mức đầu, một lần phân hoạch xử lý n phần tử, chi phí Θ(n).

Ở mức tiếp theo, có hai đoạn, mỗi đoạn khoảng n/2 phần tử. Tổng kích thước các đoạn vẫn khoảng n, nên tổng chi phí phân hoạch của mức là Θ(n).

Ở mức thứ j:

- Có khoảng \(2^j\) đoạn.
- Mỗi đoạn có kích thước xấp xỉ \(n/2^j\).
- Tổng số phần tử thuộc các đoạn ở mức đó xấp xỉ n.

Vì mỗi mức có tổng chi phí Θ(n), và cây có khoảng \(\log_2 n\) mức, tổng thời gian là:

\[
T(n)=\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n)
\]

Các lá có kích thước 0 hoặc 1 và tổng chi phí ở mức lá không làm thay đổi bậc kết quả.

### 2.2. Phân hoạch không cần chia đúng một nửa

Giả sử ở mỗi lần phân hoạch, hai vùng có kích thước lần lượt xấp xỉ \(\alpha n\) và \((1-\alpha)n\), trong đó \(\alpha\) là hằng số thỏa \(0<\alpha<1\), và được chặn cách xa 0 và 1.

Khi đó độ sâu cây vẫn là Θ(log n). Tổng kích thước các đoạn ở cùng một mức không vượt quá n, còn chi phí phân hoạch tại các mức đủ lớn có bậc tuyến tính. Vì vậy, thời gian vẫn là:

\[
T(n)=\Theta(n\log n)
\]

Điều quan trọng là hai tỷ lệ phải không tiến sát 0 hoặc 1 khi n tăng. Một phân hoạch 1 phần tử và n−2 phần tử không thuộc trường hợp cân bằng này.

### 2.3. Ví dụ

Với n = 16, nếu mỗi lần phân hoạch chia gần đôi, kích thước các đoạn theo một đường đi có thể là:

\[
16\to 8\to 4\to 2\to 1
\]

Độ sâu chỉ khoảng 4 bước phân hoạch. Ở mỗi mức, tổng số phần tử được quét gần 16. Tổng công việc tỷ lệ với \(16\log_2 16\).

## 3. Phân hoạch lệch: thời gian \(\Theta(n^2)\)

Phân hoạch lệch xảy ra khi pivot liên tục tạo ra một vùng rất nhỏ và một vùng gần bằng toàn bộ đoạn hiện tại. Trường hợp cực đoan là pivot luôn nhỏ nhất hoặc lớn nhất trong đoạn.

Khi đó, một lời gọi kích thước n tạo ra các bài toán con kích thước 0 và n−1:

\[
T(n)=T(n-1)+\Theta(n)
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=T(n-1)+cn\\
&=T(n-2)+c(n-1)+cn\\
&=\cdots\\
&=T(1)+c(2+3+\cdots+n)
\end{aligned}
\]

Vì:

\[
2+3+\cdots+n=\Theta(n^2)
\]

nên:

\[
T(n)=\Theta(n^2)
\]

### 3.1. Cây đệ quy trở thành một đường dài

Với phân hoạch lệch, mỗi mức chỉ còn một lời gọi con lớn. Kích thước giảm từng đơn vị:

\[
n,\ n-1,\ n-2,\ \ldots,\ 2,\ 1
\]

Chi phí phân hoạch ở các mức lần lượt là Θ(n), Θ(n−1), ..., Θ(1). Tổng các chi phí tạo thành cấp số cộng, có bậc hai.

Độ sâu đệ quy cũng là Θ(n). Điều này làm tăng nguy cơ tràn ngăn xếp khi n lớn, ngoài việc thời gian chạy tăng.

### 3.2. Khi nào phân hoạch lệch thường xảy ra?

Một số tình huống có thể tạo phân hoạch lệch:

- Chọn phần tử đầu làm pivot trong mảng đã tăng dần hoặc giảm dần.
- Chọn phần tử cuối làm pivot khi dữ liệu có thứ tự bất lợi tương ứng.
- Dữ liệu gần như đã có thứ tự và chiến lược chọn pivot không xử lý được trường hợp đó.
- Nhiều khóa trùng nhưng phân hoạch hai phía luôn đưa các khóa bằng pivot về cùng một phía.
- Dữ liệu đầu vào được tạo có chủ đích để làm xấu chiến lược pivot cố định.

Không phải cứ mảng đã sắp xếp là mọi Quicksort đều chạy Θ(n²). Kết quả phụ thuộc cách chọn pivot và quy tắc phân hoạch. Nhưng một chiến lược pivot đơn giản có thể bị đầu vào có thứ tự làm cho liên tục lệch.

### 3.3. Ví dụ số

Giả sử mỗi lần chọn pivot là phần tử cuối và phân hoạch đặt pivot về đúng vị trí cuối khi mảng đã tăng dần. Với n = 5, các kích thước bài toán con có thể là:

\[
5\to 4\to 3\to 2\to 1
\]

Số phần tử được quét qua các lần phân hoạch tỷ lệ với:

\[
5+4+3+2=\Theta(5^2)
\]

Khi n tăng, tổng công việc tăng theo bình phương.

## 4. Phân tích trường hợp tốt nhất, xấu nhất và trung bình

Quicksort không có một bậc thời gian duy nhất cho mọi đầu vào và mọi lựa chọn pivot.

| Trường hợp | Hình dạng phân hoạch | Truy hồi điển hình | Thời gian |
|---|---|---|---|
| Tốt nhất | Hai vùng gần bằng nhau | \(2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Cân bằng với tỷ lệ cố định | Hai vùng đều giảm theo tỷ lệ | \(T(\alpha n)+T((1-\alpha)n)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Xấu nhất | Một vùng rỗng, vùng kia n−1 | \(T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) |
| Kỳ vọng với pivot ngẫu nhiên và khóa phân biệt | Phân hoạch thay đổi theo pivot | Truy hồi kỳ vọng | \(\Theta(n\log n)\) |

Trường hợp tốt nhất mô tả cấu trúc phân hoạch thuận lợi. Trường hợp xấu nhất là cận cần tính đến khi phải bảo đảm thời gian cho mọi đầu vào. Trường hợp kỳ vọng cần nêu rõ nguồn ngẫu nhiên: đầu vào ngẫu nhiên hay pivot được chọn ngẫu nhiên.

### 4.1. Không đồng nhất trung bình với trung bình số học của hai trường hợp

Không thể lấy trung bình của Θ(n log n) và Θ(n²) rồi gọi đó là thời gian trung bình. Cần một phân bố xác suất trên các đầu vào hoặc trên lựa chọn pivot, sau đó tính kỳ vọng theo phân bố ấy.

Nếu đầu vào cố định nhưng mỗi lần chọn pivot ngẫu nhiên độc lập, ta phân tích kỳ vọng theo các lựa chọn pivot. Nếu pivot cố định và đầu vào được giả định là một hoán vị ngẫu nhiên, ta phân tích theo phân bố hoán vị. Hai mô hình có thể dẫn đến kết quả tương tự trong một số cài đặt, nhưng phải nói rõ mô hình được dùng.

## 5. Pivot ngẫu nhiên và thời gian kỳ vọng

Một cách giảm nguy cơ phân hoạch lệch có hệ thống là chọn pivot ngẫu nhiên từ đoạn hiện tại. Với các khóa phân biệt, mọi phần tử có xác suất như nhau được chọn làm pivot.

Nếu pivot có hạng k trong đoạn đã sắp theo thứ tự giá trị, hai vùng có kích thước k−1 và n−k. Do đó, truy hồi kỳ vọng có dạng:

\[
\mathbb E[T(n)]
=\frac1n\sum_{k=1}^{n}
\left(
\mathbb E[T(k-1)]
+\mathbb E[T(n-k)]
\right)
+cn
\]

với c là hằng số biểu diễn chi phí phân hoạch tuyến tính.

Pivot có thể rơi vào bất kỳ hạng nào. Một số lựa chọn tạo phân hoạch cân bằng, một số tạo phân hoạch lệch. Kỳ vọng cộng chi phí của tất cả trường hợp theo xác suất tương ứng.

Kết quả chuẩn cho Quicksort với pivot ngẫu nhiên trên n khóa phân biệt là:

\[
\mathbb E[T(n)]=\Theta(n\log n)
\]

### 5.1. Đếm số phép so sánh theo cặp khóa

Giả sử các khóa phân biệt và được đánh số theo thứ tự tăng dần từ 1 đến n. Xét hai khóa có hạng i và j, với i < j.

Hai khóa này được so sánh với nhau khi và chỉ khi phần tử đầu tiên được chọn làm pivot trong đoạn hạng từ i đến j chính là i hoặc j. Nếu một khóa nằm giữa i và j được chọn trước, hai khóa sẽ rơi vào hai vùng khác nhau và không còn được so sánh trực tiếp.

Có \(j-i+1\) khóa trong đoạn đó, mỗi khóa có xác suất được chọn đầu tiên như nhau. Vì vậy:

\[
P(\text{i và j được so sánh})
=\frac{2}{j-i+1}
\]

Gọi C là tổng số phép so sánh giữa các cặp khóa. Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[C]
=\sum_{1\leq i<j\leq n}
\frac{2}{j-i+1}
\]

Tổng này có thể rút gọn thành:

\[
\mathbb E[C]=2(n+1)H_n-4n
\]

trong đó:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

là số điều hòa thứ n. Vì \(H_n=\ln n+\Theta(1)\), suy ra:

\[
\mathbb E[C]=\Theta(n\log n)
\]

Công thức chính xác này giả định các khóa phân biệt và mô hình pivot ngẫu nhiên chuẩn. Khi có khóa trùng, cách phân hoạch và số vùng đệ quy thay đổi; cần phân tích theo thuật toán xử lý khóa trùng.

### 5.2. Ngẫu nhiên hóa bảo vệ điều gì?

Với pivot ngẫu nhiên, một đầu vào có thứ tự cố định không thể buộc thuật toán luôn chọn phần tử nhỏ nhất hoặc lớn nhất theo một quy tắc vị trí cố định. Kỳ vọng theo lựa chọn ngẫu nhiên cho thời gian Θ(n log n) trên khóa phân biệt.

Tuy nhiên:

- Một lần chạy cụ thể vẫn có thể gặp chuỗi pivot rất xấu.
- Cận xấu nhất theo mọi chuỗi lựa chọn pivot vẫn là Θ(n²).
- Ngẫu nhiên hóa không tự giải quyết vấn đề nhiều khóa trùng nếu phân hoạch hai phía xử lý dấu bằng kém.
- Bộ sinh số ngẫu nhiên, cách chọn pivot và cách phân hoạch đều ảnh hưởng triển khai.

Nếu yêu cầu thời gian xấu nhất O(n log n), có thể cân nhắc thuật toán có bảo đảm xấu nhất như heapsort hoặc introsort, thay vì chỉ dựa vào kỳ vọng của Quicksort ngẫu nhiên.

## 6. Nhiều khóa trùng và vấn đề của phân hoạch hai phía

Giả sử mảng có nhiều giá trị bằng nhau. Một phân hoạch hai phía có thể đặt mọi phần tử bằng pivot về cùng một phía. Nếu toàn bộ n phần tử bằng nhau, cách làm đó có thể tạo hai vùng kích thước 0 và n−1 ở mỗi lần gọi.

Khi đó, dù mọi phần tử có cùng giá trị và đoạn đã ở trạng thái không cần sắp xếp thêm, thuật toán vẫn tiếp tục phân hoạch gần như toàn bộ đoạn:

\[
T(n)=T(n-1)+\Theta(n)=\Theta(n^2)
\]

Đây là lý do dữ liệu có nhiều khóa trùng cần một chiến lược phân hoạch phù hợp.

### 6.1. Phân hoạch ba vùng

Phân hoạch ba vùng chia đoạn thành:

- Vùng nhỏ hơn pivot.
- Vùng bằng pivot.
- Vùng lớn hơn pivot.

Ký hiệu:

\[
A[low\ldots lt-1]<p
\]

\[
A[lt\ldots gt]=p
\]

\[
A[gt+1\ldots high]>p
\]

Sau phân hoạch, chỉ hai vùng nhỏ hơn và lớn hơn cần được sắp xếp đệ quy. Vùng bằng pivot đã ở đúng vị trí tương đối và không cần xử lý thêm.

Mã giả Dutch National Flag:

~~~text
PARTITION-THREE-WAY(A, low, high):
    pivot = choose_pivot(A, low, high)

    lt = low
    i = low
    gt = high

    while i <= gt:
        if A[i] < pivot:
            swap A[lt], A[i]
            lt = lt + 1
            i = i + 1
        else if A[i] > pivot:
            swap A[i], A[gt]
            gt = gt - 1
        else:
            i = i + 1

    return (lt, gt)
~~~

Sau vòng lặp, đoạn được chia thành ba vùng theo quan hệ với pivot. Khi gặp phần tử lớn hơn pivot, ta đổi nó với A[gt] và giảm gt, nhưng chưa tăng i vì phần tử vừa đưa từ cuối về chưa được kiểm tra.

### 6.2. Quicksort ba vùng

~~~text
QUICKSORT-THREE-WAY(A, low, high):
    if low >= high:
        return

    (lt, gt) = PARTITION-THREE-WAY(A, low, high)

    QUICKSORT-THREE-WAY(A, low, lt - 1)
    QUICKSORT-THREE-WAY(A, gt + 1, high)
~~~

Nếu tất cả phần tử bằng pivot, sau một lượt phân hoạch ta có lt = low và gt = high. Hai vùng đệ quy đều rỗng, nên thuật toán kết thúc sau Θ(n) công việc của một lượt quét.

Điều này tốt hơn rất nhiều so với phân hoạch hai phía có thể tạo chuỗi n, n−1, ..., 1.

## 7. Phân tích Quicksort khi có nhiều khóa trùng

Gọi d là số giá trị phân biệt trong mảng. Phân hoạch ba vùng gom tất cả phần tử bằng pivot vào một vùng và không đệ quy trên vùng đó.

Một số trường hợp:

- Nếu d = 1, toàn bộ phần tử bằng nhau. Một lượt quét Θ(n) là đủ.
- Nếu d = 2, sau khi chọn một pivot, các phần tử được chia thành hai nhóm giá trị; vùng bằng pivot được loại khỏi đệ quy. Với phân hoạch ba vùng, số lần xử lý có thể giảm đáng kể so với cách hai phía.
- Nếu mọi phần tử phân biệt, vùng bằng pivot chỉ có một phần tử và thuật toán trở về hành vi Quicksort thông thường.

Với pivot ngẫu nhiên chọn từ các phần tử và phân hoạch ba vùng chuẩn, số phép so sánh kỳ vọng thường được chặn bởi \(O(n\log(d+1))\), trong đó d là số giá trị phân biệt. Cận này phản ánh việc thuật toán chỉ cần phân biệt các nhóm giá trị khác nhau; khi d nhỏ, chi phí tiến gần tuyến tính. Cận xấu nhất vẫn có thể là Θ(n²) nếu các pivot tạo phân hoạch lệch giữa các giá trị phân biệt.

### 7.1. Ví dụ toàn bộ khóa bằng nhau

Cho mảng:

\[
[7,7,7,7,7,7,7,7]
\]

Phân hoạch ba vùng với pivot 7 thực hiện một lượt quét:

- Không có phần tử nào nhỏ hơn 7.
- Cả 8 phần tử thuộc vùng bằng 7.
- Không có phần tử nào lớn hơn 7.

Không có lời gọi con. Thời gian là Θ(n), không phải Θ(n log n) hoặc Θ(n²).

### 7.2. Ví dụ chỉ có hai giá trị

Cho mảng gồm nhiều số 2 và 5. Nếu pivot là 2, phân hoạch ba vùng gom tất cả số 2 vào vùng bằng pivot và các số 5 vào vùng lớn hơn. Chỉ vùng số 5 còn được gọi đệ quy. Khi chọn pivot 5 ở lời gọi sau, toàn bộ vùng còn lại cũng có thể được gom vào vùng bằng pivot.

Với hai giá trị phân biệt, chỉ cần số lượt phân hoạch theo số nhóm giá trị, nhưng mỗi lượt có thể quét phần tử còn lại. Tổng công việc là tuyến tính theo n với số nhóm d cố định nhỏ.

### 7.3. Vì sao chỉ ngẫu nhiên hóa pivot chưa đủ?

Nếu phân hoạch hai phía luôn đưa các phần tử bằng pivot sang cùng một phía, chọn pivot ngẫu nhiên vẫn có thể không loại được một lượng lớn khóa trùng khỏi bài toán con. Trên dữ liệu toàn phần tử bằng nhau, mọi pivot đều có cùng giá trị; quy tắc phân hoạch có thể tiếp tục tạo nhánh lớn.

Ngẫu nhiên hóa cải thiện phân bố hạng pivot khi các khóa phân biệt. Phân hoạch ba vùng giải quyết trực tiếp việc gom các khóa bằng nhau. Hai kỹ thuật có thể kết hợp với nhau.

## 8. Chọn pivot: tác động đến hình dạng cây

Pivot quyết định kích thước hai vùng đệ quy. Một pivot gần trung vị thường tạo phân hoạch cân bằng; pivot gần cực trị tạo phân hoạch lệch.

Các chiến lược phổ biến:

| Chiến lược | Cách chọn | Điểm mạnh | Rủi ro hoặc chi phí |
|---|---|---|---|
| Phần tử đầu/cuối | Chọn theo vị trí cố định | Đơn giản, chi phí chọn O(1) | Dễ bị đầu vào có thứ tự làm lệch |
| Phần tử ngẫu nhiên | Chọn vị trí ngẫu nhiên | Kỳ vọng tốt trên khóa phân biệt | Có chi phí sinh số ngẫu nhiên; worst case vẫn Θ(n²) |
| Median-of-three | Lấy trung vị của đầu, giữa, cuối | Tránh một số trường hợp có thứ tự đơn giản | Không bảo đảm luôn cân bằng |
| Trung vị chính xác | Tìm median bằng thuật toán chọn | Tạo phân hoạch cân bằng | Chi phí chọn pivot lớn hơn; thường không đáng trong mọi lần gọi |

### 8.1. Median-of-three

Median-of-three chọn trung vị trong ba phần tử ở đầu, giữa và cuối đoạn. Cách này thường cải thiện hành vi trên dữ liệu đã tăng hoặc giảm dần so với việc luôn chọn phần tử cuối.

Tuy nhiên, nó là heuristic, không phải bảo đảm worst-case. Có thể xây dựng đầu vào khiến các mẫu được chọn vẫn tạo phân hoạch lệch.

### 8.2. Ngẫu nhiên hóa theo vị trí

Có thể chọn một chỉ số ngẫu nhiên trong đoạn rồi đổi phần tử đó vào vị trí dùng làm pivot. Với khóa phân biệt, mỗi hạng có xác suất bằng nhau để trở thành pivot.

Nếu dữ liệu được chọn có chủ đích để làm xấu một pivot cố định, ngẫu nhiên hóa làm cho việc tạo chuỗi phân hoạch xấu trở nên khó dự đoán. Nhưng cần bảo đảm bộ sinh số ngẫu nhiên không bị cố định theo cách khiến cùng một lựa chọn lặp lại cho mọi đoạn.

### 8.3. Chọn pivot không loại bỏ yêu cầu phân tích

Dù chọn pivot bằng cách nào, mỗi lần phân hoạch vẫn tốn Θ(m) cho đoạn m phần tử. Chọn pivot chỉ thay đổi kích thước các bài toán con và do đó thay đổi tổng số mức, tổng chi phí và độ sâu stack.

## 9. Bộ nhớ ngăn xếp và độ sâu đệ quy

Quicksort thường phân hoạch tại chỗ, nên không cần tạo hai mảng con mới. Bộ nhớ phụ chủ yếu đến từ ngăn xếp lời gọi đệ quy và một số biến tạm.

Nếu phân hoạch cân bằng, độ sâu đệ quy là \(O(\log n)\). Nếu phân hoạch lệch liên tục, độ sâu có thể là \(O(n)\). Vì vậy, không thể kết luận bộ nhớ phụ luôn là \(O(\log n)\) chỉ từ hành vi thường gặp.

### 9.1. Đệ quy vào vùng nhỏ hơn trước

Một kỹ thuật giới hạn độ sâu stack là luôn gọi đệ quy trên vùng nhỏ hơn và dùng vòng lặp để tiếp tục xử lý vùng lớn hơn:

~~~text
QUICKSORT-BOUNDED-STACK(A, low, high):
    while low < high:
        (lt, gt) = PARTITION-THREE-WAY(A, low, high)

        left_size = lt - low
        right_size = high - gt

        if left_size < right_size:
            QUICKSORT-BOUNDED-STACK(A, low, lt - 1)
            low = gt + 1
        else:
            QUICKSORT-BOUNDED-STACK(A, gt + 1, high)
            high = lt - 1
~~~

Ở mỗi bước, lời gọi đệ quy chỉ đi vào vùng nhỏ hơn. Vì vùng này không lớn hơn một nửa số phần tử của đoạn hiện tại, độ sâu stack là \(O(\log n)\). Vùng lớn hơn được xử lý bằng vòng lặp. Kỹ thuật này giới hạn bộ nhớ stack nhưng không tự thay đổi tổng số phép so sánh; thời gian vẫn có thể là \(\Theta(n^2)\) nếu phân hoạch liên tục lệch.

### 9.2. Tail recursion và giới hạn stack

Một số trình biên dịch hoặc ngôn ngữ có thể tối ưu lời gọi đệ quy ở vị trí cuối hàm. Không nên dựa vào tối ưu này nếu ngôn ngữ hoặc cấu hình triển khai không bảo đảm. Viết vòng lặp tường minh cho nhánh lớn hơn hoặc luôn đệ quy nhánh nhỏ hơn giúp kiểm soát stack rõ ràng.

## 10. Phân hoạch hai phía, ba vùng và các lỗi cài đặt

Có nhiều thuật toán phân hoạch. Chúng khác nhau về bất biến, cách xử lý phần tử bằng pivot và vị trí trả về.

### 10.1. Phân hoạch kiểu Lomuto

Một dạng Lomuto thường dùng phần tử cuối làm pivot, duy trì vùng các phần tử không lớn hơn pivot rồi đặt pivot vào vị trí cuối cùng của vùng đó. Ưu điểm là mã ngắn và dễ chứng minh. Nhược điểm là có thể thực hiện nhiều lần đổi chỗ và xử lý kém trên dữ liệu có nhiều khóa bằng nhau nếu tất cả phần tử bằng pivot bị gom về một phía.

### 10.2. Phân hoạch kiểu Hoare

Hoare dùng hai chỉ số quét từ hai đầu và đổi chỗ các phần tử nằm sai phía. Nó thường trả về ranh giới phân hoạch, không nhất thiết là vị trí cuối cùng của pivot. Khi dùng Hoare, lời gọi đệ quy phải dựa trên ranh giới trả về đúng theo hợp đồng của hàm. Dùng công thức lời gọi dành cho Lomuto với chỉ số của Hoare có thể gây lặp vô hạn hoặc bỏ sót phần tử.

### 10.3. Phân hoạch ba vùng

Phân hoạch ba vùng đặc biệt hữu ích khi khóa trùng nhiều. Nó cần một vòng quét với ba chỉ số lt, i và gt. Bất biến trong vòng lặp là:

- Mọi phần tử trước lt nhỏ hơn pivot.
- Mọi phần tử từ lt đến i−1 bằng pivot.
- Mọi phần tử sau gt lớn hơn pivot.
- Đoạn từ i đến gt chưa được phân loại.

Khi vòng lặp kết thúc, vùng chưa phân loại rỗng và ba vùng có tính chất mong muốn.

### 10.4. So sánh các cách phân hoạch

| Cách phân hoạch | Giá trị trả về | Điểm cần chú ý |
|---|---|---|
| Lomuto | Thường là vị trí cuối cùng của pivot | Các khóa bằng pivot có thể dồn về một phía |
| Hoare | Ranh giới giữa hai vùng | Pivot không nhất thiết nằm tại ranh giới; biên gọi đệ quy khác Lomuto |
| Ba vùng | Hai biên lt và gt của vùng bằng pivot | Không đệ quy trên vùng bằng; cần kiểm tra lại phần tử đổi từ cuối về |

### 10.5. Các lỗi thường gặp khi phân hoạch

- Tăng i sau khi đổi A[i] với A[gt] dù phần tử mới đưa về chưa được kiểm tra.
- Gọi đệ quy sai biên, khiến pivot bị xử lý lại hoặc bỏ mất một phần tử.
- Dùng điều kiện `<` ở một phía và `<=` ở phía kia mà không điều chỉnh bất biến.
- Chọn pivot bằng tham chiếu đến một ô rồi đổi chỗ làm thay đổi giá trị pivot trước khi phân hoạch xong; nên lưu giá trị pivot ổn định khi cần.
- Không xử lý đoạn rỗng hoặc đoạn một phần tử.
- Trong Hoare, coi giá trị trả về là vị trí cuối cùng của pivot.
- Với khóa trùng, để tất cả phần tử bằng pivot dồn vào một vùng đệ quy.

## 11. Chứng minh tính đúng đắn của Quicksort

Một chứng minh hoàn chỉnh gồm tính đúng đắn của phân hoạch và tính đúng đắn của đệ quy.

### 11.1. Bất biến phân hoạch ba vùng

Trong thuật toán Dutch National Flag, tại đầu mỗi vòng lặp:

\[
A[low\ldots lt-1]<pivot
\]

\[
A[lt\ldots i-1]=pivot
\]

\[
A[gt+1\ldots high]>pivot
\]

Vùng \(A[i\ldots gt]\) chưa được phân loại.

Có ba trường hợp:

1. Nếu A[i] < pivot, đổi A[i] với A[lt], tăng lt và i. Phần tử nhỏ được đưa vào vùng nhỏ; phần tử ở vị trí i cũ đã được kiểm tra hoặc thuộc vùng bằng pivot.
2. Nếu A[i] > pivot, đổi A[i] với A[gt], giảm gt. Không tăng i vì phần tử vừa đổi về chưa được kiểm tra.
3. Nếu A[i] = pivot, tăng i để mở rộng vùng bằng pivot.

Mỗi bước làm giảm kích thước vùng chưa phân loại. Khi i > gt, vòng lặp kết thúc và ba vùng đã được phân loại đúng.

### 11.2. Quy nạp theo kích thước đoạn

Cơ sở: đoạn có không quá một phần tử đã được sắp xếp.

Bước quy nạp: giả sử hai lời gọi đệ quy sắp xếp đúng các vùng nhỏ hơn và lớn hơn pivot. Phân hoạch đã bảo đảm mọi phần tử vùng nhỏ nhỏ hơn pivot, mọi phần tử vùng lớn lớn hơn pivot, và vùng giữa bằng pivot. Vì hai vùng con được sắp xếp đúng, toàn bộ đoạn sau khi ghép ba vùng là không giảm.

Vì mỗi lời gọi đệ quy xử lý đoạn nhỏ hơn đoạn ban đầu (với pivot thuộc vùng bằng), thuật toán cuối cùng dừng và trả về dãy đã sắp xếp.

### 11.3. Tính đúng đắn không đồng nghĩa hiệu năng tốt

Một cách phân hoạch lệch vẫn có thể đúng. Nó chỉ làm cây đệ quy sâu và thời gian tăng. Ngược lại, một cách phân hoạch có vẻ cân bằng nhưng bỏ sót phần tử hoặc dùng sai ranh giới sẽ không đúng.

Cần đánh giá riêng:

- Tính đúng đắn của phân hoạch.
- Tính đúng đắn của lời gọi đệ quy.
- Độ cân bằng và chi phí thời gian.
- Bộ nhớ stack.
- Cách xử lý khóa trùng.

## 12. Đo thực nghiệm và chọn biến thể

Để đánh giá Quicksort, nên dùng nhiều dạng dữ liệu:

- Mảng ngẫu nhiên với khóa phân biệt.
- Mảng đã tăng dần.
- Mảng đã giảm dần.
- Mảng gần như đã sắp xếp.
- Mảng toàn khóa bằng nhau.
- Mảng có một vài giá trị lặp rất nhiều.
- Mảng có nhiều giá trị phân biệt nhưng tần suất không đều.
- Mảng nhỏ, mảng lớn và kích thước sát giới hạn stack.

Ghi nhận:

- Thời gian chạy.
- Số phép so sánh.
- Số lần đổi chỗ.
- Số lần gọi phân hoạch.
- Độ sâu đệ quy cực đại.
- Bộ nhớ stack hoặc bộ nhớ phụ.
- Số lần xử lý phần tử bằng pivot.

### 12.1. Đừng chỉ đo một lần chạy

Pivot ngẫu nhiên có thể làm kết quả khác nhau giữa các lần chạy trên cùng dữ liệu. Nên chạy nhiều lần với seed được kiểm soát, báo cáo trung vị và phân vị thời gian, đồng thời giữ một benchmark xấu nhất để quan sát rủi ro.

Nếu so sánh biến thể hai vùng và ba vùng, phải dùng cùng tập dữ liệu và cùng điều kiện môi trường. Với dữ liệu nhiều khóa trùng, hãy đo riêng vì đó là trường hợp mà phân hoạch ba vùng được thiết kế để cải thiện.

### 12.2. Introsort và bảo đảm xấu nhất

Một số thư viện sắp xếp dùng chiến lược lai như introsort: bắt đầu với Quicksort, theo dõi độ sâu đệ quy và chuyển sang heapsort khi độ sâu vượt ngưỡng. Cách này giữ hiệu năng trung bình tốt của Quicksort và tránh thời gian xấu nhất bậc hai của một chuỗi phân hoạch quá lệch.

Khi sử dụng thư viện chuẩn, cần kiểm tra bảo đảm của triển khai và phiên bản cụ thể. Không nên giả định mọi hàm có tên sort đều dùng cùng thuật toán hoặc có cùng cận xấu nhất.

## 13. Bảng tổng hợp độ phức tạp

Giả sử mỗi lần phân hoạch tốn Θ(m) cho đoạn m phần tử:

| Tình huống | Dạng phân hoạch | Thời gian | Độ sâu stack thông thường |
|---|---|---:|---:|
| Cân bằng | Hai vùng gần n/2 | \(\Theta(n\log n)\) | \(O(\log n)\) |
| Tỷ lệ cố định không sát biên | \(\alpha n\) và \((1-\alpha)n\) | \(\Theta(n\log n)\) | \(O(\log n)\) |
| Lệch cực đại | 0 và n−1 | \(\Theta(n^2)\) | \(O(n)\) |
| Pivot ngẫu nhiên, khóa phân biệt | Phân hoạch ngẫu nhiên | \(\Theta(n\log n)\) kỳ vọng | \(O(\log n)\) kỳ vọng; worst case \(O(n)\) |
| Tất cả khóa bằng nhau, phân hoạch hai vùng bất lợi | 0 và n−1 lặp lại | Có thể \(\Theta(n^2)\) | Có thể \(O(n)\) |
| Tất cả khóa bằng nhau, phân hoạch ba vùng | Vùng bằng pivot chiếm toàn đoạn | \(\Theta(n)\) | \(O(1)\) lời gọi con |

Bảng mô tả các trường hợp điển hình. Kết quả chính xác phụ thuộc quy tắc chọn pivot, cách xử lý bằng nhau, và việc cài đặt có giới hạn stack hay không.

## 14. Những lỗi thường gặp

**Cho rằng Quicksort luôn có thời gian O(n log n).** Đây là kết quả tốt nhất hoặc kỳ vọng dưới những giả định thích hợp. Worst case của phân hoạch lệch là Θ(n²).

**Chỉ nhìn pivot mà không nhìn kích thước hai vùng.** Giá trị pivot không quan trọng bằng hạng của nó trong đoạn hiện tại. Phải phân tích kích thước vùng con.

**Coi dữ liệu đã sắp xếp luôn làm Quicksort xấu.** Điều này phụ thuộc cách chọn pivot và phân hoạch. Một chiến lược chọn pivot phù hợp có thể xử lý tốt dữ liệu có thứ tự.

**Nghĩ pivot ngẫu nhiên loại bỏ worst case.** Ngẫu nhiên hóa cải thiện kỳ vọng; vẫn tồn tại chuỗi lựa chọn pivot tạo thời gian Θ(n²).

**Bỏ qua khóa trùng.** Nếu các phần tử bằng pivot liên tục bị đẩy về cùng một phía, dữ liệu nhiều khóa trùng có thể tạo phân hoạch rất lệch.

**Dùng phân hoạch ba vùng nhưng tăng i sau mọi lần đổi chỗ.** Khi đổi với A[gt], phần tử mới đưa về chưa được phân loại; phải kiểm tra lại.

**Dùng sai ranh giới trả về của Hoare hoặc Lomuto.** Hai kiểu phân hoạch có hợp đồng khác nhau. Lời gọi đệ quy phải khớp với kiểu đang dùng.

**Kết luận stack luôn O(log n) vì Quicksort thường cân bằng.** Phân hoạch xấu nhất có thể tạo độ sâu O(n). Muốn giới hạn stack, phải dùng chiến lược đệ quy nhánh nhỏ hơn hoặc thuật toán lai.

**Nhầm phân hoạch tại chỗ với bộ nhớ O(1) tuyệt đối.** Quicksort vẫn dùng stack đệ quy, biến tạm và có thể có bộ đệm của bộ sinh pivot.

**So sánh benchmark mà bỏ qua dữ liệu.** Một biến thể có thể tốt trên khóa phân biệt nhưng kém trên dữ liệu nhiều khóa trùng. Phải đo theo workload.

## 15. Quy trình phân tích một cài đặt Quicksort

Khi đọc hoặc thiết kế Quicksort, hãy làm theo các bước:

1. **Xác định cách chọn pivot:** cố định, ngẫu nhiên, median-of-three hay chiến lược khác?
2. **Xác định hợp đồng phân hoạch:** trả vị trí pivot hay ranh giới vùng? Phần tử bằng pivot được đặt ở đâu?
3. **Viết kích thước hai vùng:** gọi là k và n−k−1 hoặc dạng ba vùng có kích thước riêng.
4. **Tính chi phí phân hoạch:** thường là Θ(n) cho đoạn hiện tại.
5. **Viết truy hồi:** dùng đúng kích thước các vùng, không giả định cân bằng khi chưa chứng minh.
6. **Phân tích cây:** xác định tổng chi phí mỗi mức và độ sâu.
7. **Xét khóa trùng:** kiểm tra vùng bằng pivot có được loại khỏi đệ quy hay không.
8. **Phân tích kỳ vọng:** nêu rõ ngẫu nhiên nằm ở pivot hay ở đầu vào.
9. **Phân tích stack:** worst-case depth có thể là tuyến tính; xem có giới hạn stack không.
10. **Kiểm tra tính đúng đắn:** bất biến phân hoạch, biên đoạn và điều kiện dừng.
11. **Benchmark nhiều mẫu dữ liệu:** ngẫu nhiên, có thứ tự, lệch, trùng nhiều và kích thước khác nhau.
12. **Cân nhắc thuật toán lai:** nếu cần bảo đảm xấu nhất, xem xét introsort hoặc một thuật toán có cận worst-case phù hợp.

## 16. Bài tập tự kiểm tra

**Bài 1.** Nếu mỗi lần phân hoạch chia mảng thành hai nửa gần bằng nhau và chi phí phân hoạch là Θ(n), hãy viết truy hồi và xác định thời gian.

**Bài 2.** Nếu pivot luôn nhỏ nhất, truy hồi có dạng gì? Hãy khai triển và xác định thời gian.

**Bài 3.** Vì sao phân hoạch có tỷ lệ \(\alpha n\) và \((1-\alpha)n\), với \(\alpha\) là hằng số nằm cách xa 0 và 1, vẫn cho thời gian Θ(n log n)?

**Bài 4.** Với pivot ngẫu nhiên trên các khóa phân biệt, xác suất một cặp khóa hạng i và j được so sánh là bao nhiêu?

**Bài 5.** Vì sao pivot ngẫu nhiên không bảo đảm worst-case O(n log n)?

**Bài 6.** Một mảng có toàn bộ phần tử bằng nhau. Phân hoạch ba vùng xử lý nó trong thời gian nào và vì sao?

**Bài 7.** Trong vòng lặp Dutch National Flag, vì sao không tăng i ngay sau khi đổi A[i] với A[gt]?

**Bài 8.** Phân biệt phân hoạch Lomuto và Hoare ở giá trị trả về và cách gọi đệ quy.

**Bài 9.** Làm thế nào giới hạn stack xuống O(log n) ngay cả khi phân hoạch lệch?

**Bài 10.** Khi nào nên cân nhắc introsort thay vì Quicksort thuần?

### Gợi ý đáp án

1. \(T(n)=2T(n/2)+\Theta(n)\), nên \(T(n)=\Theta(n\log n)\).
2. \(T(n)=T(n-1)+\Theta(n)\). Tổng \(n+(n-1)+\cdots+1=\Theta(n^2)\).
3. Kích thước lớn nhất giảm theo một tỷ lệ cố định nhỏ hơn 1 nên độ sâu logarithm; tổng kích thước các đoạn ở mỗi mức là Θ(n), do đó tổng là Θ(n log n).
4. \(2/(j-i+1)\), vì phần tử đầu tiên được chọn làm pivot trong đoạn hạng i đến j phải là i hoặc j.
5. Vẫn có xác suất dương xảy ra một chuỗi pivot liên tục gần cực trị. Cận kỳ vọng tốt không loại bỏ mọi chuỗi lựa chọn xấu.
6. Θ(n), vì một lượt quét gom tất cả phần tử vào vùng bằng pivot và hai vùng đệ quy rỗng.
7. Phần tử được đổi từ cuối về vị trí i chưa được phân loại; phải kiểm tra nó trước khi tăng i.
8. Lomuto thường trả vị trí cuối cùng của pivot; Hoare trả ranh giới phân hoạch và pivot không nhất thiết nằm tại ranh giới đó. Biên lời gọi con phải theo đúng hợp đồng.
9. Luôn đệ quy trên vùng nhỏ hơn và xử lý vùng lớn hơn bằng vòng lặp. Kích thước nhánh đệ quy không vượt quá một nửa đoạn hiện tại.
10. Khi cần hiệu năng trung bình tốt của Quicksort nhưng muốn hạn chế rủi ro worst-case Θ(n²), đặc biệt trong thư viện tổng quát với đầu vào không kiểm soát.

## Kết luận

Quicksort có thời gian phụ thuộc vào hình dạng phân hoạch. Phân hoạch cân bằng hoặc có tỷ lệ giảm cố định cho thời gian Θ(n log n); phân hoạch liên tục lệch có thể dẫn đến Θ(n²) và stack sâu tuyến tính. Với pivot ngẫu nhiên trên khóa phân biệt, thời gian kỳ vọng là Θ(n log n), nhưng điều đó không phải bảo đảm cho mọi lần chạy.

Khi dữ liệu có nhiều khóa trùng, phân hoạch ba vùng gom các phần tử bằng pivot và tránh gọi đệ quy trên vùng đó; trường hợp toàn bộ khóa bằng nhau vì thế chỉ cần một lượt quét tuyến tính. Hãy phân tích đúng kích thước vùng con, chi phí phân hoạch, cách xử lý dấu bằng và độ sâu stack. Việc chọn pivot, giới hạn stack và dùng thuật toán lai cần dựa trên loại bảo đảm thời gian mà ứng dụng yêu cầu.
