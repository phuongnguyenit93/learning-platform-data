# Quickselect ngẫu nhiên và phân tích tiến triển kỳ vọng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phát biểu bài toán chọn phần tử thứ hạng \(k\) và phân biệt selection với sorting.
- Mô tả Quickselect với pivot được chọn đều ngẫu nhiên trong đoạn đang xét.
- Chứng minh tính đúng đắn bằng bất biến phân hoạch, độc lập với lựa chọn ngẫu nhiên.
- Phân tích vì sao một pivot nằm ở vùng giữa làm kích thước bài toán con giảm theo một tỉ lệ hằng số.
- Dẫn xuất thời gian kỳ vọng \(O(n)\) bằng cách nhóm các lần phân hoạch thành những giai đoạn tiến triển.
- Phân biệt thời gian kỳ vọng tuyến tính với worst-case \(O(n^2)\).
- Xử lý khóa trùng bằng phân hoạch ba vùng.
- Đánh giá bộ nhớ phụ, độ sâu ngăn xếp và ảnh hưởng của bộ sinh số ngẫu nhiên.
- Chọn Quickselect khi chỉ cần một thống kê thứ tự thay vì sắp xếp toàn bộ dữ liệu.

## 1. Bài toán selection

Cho một mảng gồm \(n\) phần tử và một thứ hạng cần tìm. Bài toán selection yêu cầu trả về phần tử đứng ở vị trí đó nếu mảng được sắp xếp, nhưng không yêu cầu sắp xếp toàn bộ mảng.

Nếu dùng chỉ số bắt đầu từ 0, phần tử có thứ hạng \(k\) là phần tử nhỏ thứ \(k+1\), với:

\[
0\leq k<n.
\]

Ví dụ, với:

\[
A=[8,2,9,4,7,1,6],
\]

phần tử có chỉ số thứ hạng \(k=3\) là 6, vì khi sắp xếp:

\[
[1,2,4,6,7,8,9].
\]

Một cách giải trực tiếp là sắp xếp toàn bộ mảng rồi lấy \(A[k]\), tốn \(O(n\log n)\) với thuật toán so sánh hiệu quả. Quickselect khai thác cùng ý tưởng phân hoạch như Quicksort, nhưng chỉ tiếp tục trên phía có chứa thứ hạng cần tìm. Vì vậy, nó thường đạt thời gian kỳ vọng \(O(n)\).

Các ứng dụng của selection gồm:

- Tìm trung vị để mô tả dữ liệu.
- Tìm phân vị thứ 90 hoặc 95.
- Chọn ngưỡng loại bỏ ngoại lệ.
- Tìm phần tử nhỏ thứ \(k\) trong danh sách điểm số.
- Lấy top-\(k\) bằng cách phân hoạch trước rồi sắp xếp riêng phần cần hiển thị.

## 2. Ý tưởng của Quickselect

Quickselect chọn một pivot, phân hoạch mảng thành các vùng theo pivot rồi xác định vùng chứa phần tử có thứ hạng cần tìm.

Với các khóa phân biệt, sau phân hoạch:

- Mọi phần tử ở bên trái pivot nhỏ hơn pivot.
- Pivot nằm ở vị trí cuối cùng của nó trong thứ tự tăng dần.
- Mọi phần tử ở bên phải pivot lớn hơn pivot.

Gọi \(p\) là vị trí cuối cùng của pivot:

- Nếu \(k=p\), pivot chính là đáp án.
- Nếu \(k<p\), chỉ cần tìm trong vùng bên trái.
- Nếu \(k>p\), chỉ cần tìm trong vùng bên phải và điều chỉnh chỉ số tương đối.

Không giống Quicksort, Quickselect chỉ đệ quy hoặc lặp trên một phía. Phần phía còn lại đã được xác định là không chứa đáp án.

## 3. Chọn pivot ngẫu nhiên

Trong randomized Quickselect, ở mỗi bước, chọn một chỉ số đều ngẫu nhiên trong đoạn đang xét:

\[
r\sim Uniform(\{lo,lo+1,\ldots,hi\}).
\]

Giá trị tại vị trí đó được dùng làm pivot. Việc chọn đều giúp mọi phần tử trong miền hiện tại có cùng xác suất trở thành pivot.

Sau khi phân hoạch, miền tiếp tục được thu hẹp theo vị trí của thứ hạng cần tìm. Ở vòng tiếp theo, pivot lại được chọn ngẫu nhiên trong miền mới.

Điểm cần phân biệt:

- Đầu vào có thể được cố định trước khi thuật toán chạy.
- Các lựa chọn pivot là ngẫu nhiên và độc lập có điều kiện theo miền hiện tại.
- Phân tích kỳ vọng lấy trung bình trên các lựa chọn pivot, với đầu vào cố định.
- Một chuỗi lựa chọn pivot không thuận lợi vẫn có thể xảy ra; vì vậy worst-case không biến mất.

Ngẫu nhiên hóa giúp tránh phụ thuộc vào thứ tự ban đầu của mảng. Một mảng đã sắp xếp hoặc gần sắp xếp không tự động buộc Quickselect chọn pivot xấu nếu pivot được chọn đều.

## 4. Pseudocode Quickselect cơ bản

Phiên bản dưới đây giả sử các khóa phân biệt và dùng chỉ số \(k\) tuyệt đối trong mảng:

~~~text
randomizedQuickselect(A, k):
    lo = 0
    hi = length(A) - 1

    while lo <= hi:
        r = randomInteger(lo, hi)
        swap(A[r], A[hi])

        p = partition(A, lo, hi)

        if k == p:
            return A[p]
        else if k < p:
            hi = p - 1
        else:
            lo = p + 1
~~~

Pseudocode này dùng hợp đồng phân hoạch kiểu Lomuto: hàm trả về chỉ số cuối cùng của pivot sau khi pivot đã ở đúng vị trí theo thứ tự. Phân hoạch Hoare thường trả về ranh giới chia đoạn chứ không nhất thiết trả vị trí cuối cùng của pivot; nếu dùng Hoare, phải thay quy tắc cập nhật miền theo đúng hợp đồng của hàm đó, không thể dùng nguyên các nhánh so sánh với vị trí pivot ở trên.

Trong pseudocode này, pivot được đưa về cuối đoạn trước khi phân hoạch. Sau khi partition, vị trí \(p\) của pivot là vị trí đúng của nó trong thứ tự đã sắp xếp. Do đó, so sánh \(k\) với \(p\) cho biết cần giữ phía nào.

Nếu mảng có phần tử trùng, phiên bản phân hoạch hai vùng cần được định nghĩa cẩn thận. Phân hoạch ba vùng ở phần sau xử lý khóa trùng rõ ràng hơn.

## 5. Phân hoạch ba vùng

Với dữ liệu có khóa trùng, nên dùng phân hoạch ba vùng quanh pivot \(x\):

- Vùng thứ nhất chứa các phần tử nhỏ hơn \(x\).
- Vùng giữa chứa các phần tử bằng \(x\).
- Vùng cuối chứa các phần tử lớn hơn \(x\).

Sau khi phân hoạch, ta có hai chỉ số \(lt\) và \(gt\):

\[
A[lo\ldots lt-1]<x,
\]

\[
A[lt\ldots gt]=x,
\]

\[
A[gt+1\ldots hi]>x.
\]

Nếu \(k<lt\), đáp án ở vùng nhỏ hơn. Nếu \(lt\leq k\leq gt\), mọi vị trí trong vùng bằng pivot đều có cùng khóa và đáp án là \(x\). Nếu \(k>gt\), đáp án ở vùng lớn hơn.

Pseudocode:

~~~text
partitionThreeWay(A, lo, hi, pivot):
    lt = lo
    i = lo
    gt = hi

    while i <= gt:
        if A[i] < pivot:
            swap(A[lt], A[i])
            lt += 1
            i += 1
        else if A[i] > pivot:
            swap(A[i], A[gt])
            gt -= 1
        else:
            i += 1

    return lt, gt

randomizedQuickselect3(A, k):
    lo = 0
    hi = length(A) - 1

    while lo <= hi:
        r = randomInteger(lo, hi)
        pivot = A[r]

        lt, gt = partitionThreeWay(A, lo, hi, pivot)

        if k < lt:
            hi = lt - 1
        else if k > gt:
            lo = gt + 1
        else:
            return pivot
~~~

Trong nhánh \(A[i]>pivot\), không tăng \(i\) sau khi đổi với \(A[gt]\), vì phần tử vừa chuyển vào vị trí \(i\) chưa được phân loại. Mỗi vòng lặp làm giảm số phần tử chưa phân loại, nên phân hoạch kết thúc sau \(O(hi-lo+1)\) bước.

## 6. Tính đúng đắn không phụ thuộc vào ngẫu nhiên

Tính ngẫu nhiên chỉ quyết định pivot nào được thử trước. Với bất kỳ pivot hợp lệ nào, nếu phép phân hoạch đúng và thuật toán chọn đúng vùng chứa thứ hạng \(k\), Quickselect vẫn trả về kết quả chính xác.

### Bất biến phân hoạch

Sau khi phân hoạch ba vùng:

1. Mọi phần tử ở vùng trái nhỏ hơn pivot.
2. Mọi phần tử ở vùng giữa bằng pivot.
3. Mọi phần tử ở vùng phải lớn hơn pivot.
4. Ba vùng rời nhau và chứa toàn bộ phần tử của miền hiện tại.

Gọi \(L=lt-lo\) là số phần tử nhỏ hơn pivot và \(E=gt-lt+1\) là số phần tử bằng pivot.

- Nếu \(k<lo+L\), phần tử cần tìm nằm trong vùng trái.
- Nếu \(lo+L\leq k\leq lo+L+E-1\), phần tử cần tìm có giá trị bằng pivot.
- Nếu \(k>lo+L+E-1\), phần tử cần tìm nằm trong vùng phải.

Khi chuyển sang vùng phải, chỉ số thứ hạng tương đối giảm đi số phần tử đã loại khỏi miền:

\[
k'=k-(gt+1).
\]

Pseudocode dùng \(k\) tuyệt đối nên chỉ cần thay \(lo=gt+1\); nếu dùng chỉ số tương đối thì phải cập nhật \(k'\).

### Lập luận kết thúc

Mỗi lần phân hoạch, thuật toán:

- Trả về ngay nếu thứ hạng nằm trong vùng bằng pivot; hoặc
- Loại bỏ ít nhất vùng pivot và một phía không chứa đáp án.

Miền đang xét vì thế giảm nghiêm ngặt. Khi miền chỉ còn một phần tử, phần tử đó phải là đáp án. Thuật toán kết thúc sau hữu hạn bước.

Lập luận này đúng với mọi chuỗi pivot, kể cả chuỗi xấu nhất. Do đó, Quickselect là thuật toán kiểu Las Vegas: kết quả luôn đúng, còn thời gian chạy là đại lượng ngẫu nhiên.

## 7. Chi phí của một lần phân hoạch

Giả sử miền hiện tại có \(m\) phần tử. Phân hoạch ba vùng duyệt qua mỗi phần tử một số lần hằng số:

- So sánh khóa với pivot.
- Đổi chỗ khi cần.
- Di chuyển một trong các con trỏ \(lt\), \(i\), \(gt\).

Vì vậy:

\[
P(m)=\Theta(m).
\]

Sau phân hoạch, thuật toán chỉ tiếp tục trên một vùng con có chứa thứ hạng cần tìm. Gọi kích thước vùng con đó là \(m'\), ta có:

\[
0\leq m'<m
\]

nếu thuật toán chưa kết thúc.

Tổng thời gian của một lần chạy có dạng:

\[
T(n)=\Theta(n)+\Theta(m_1)+\Theta(m_2)+\cdots
\]

trong đó \(m_j\) là kích thước miền ở lần phân hoạch thứ \(j\).

Bài toán phân tích kỳ vọng là xác định tổng các kích thước miền này khi pivot được chọn đều ngẫu nhiên.

## 8. Pivot tốt và tiến triển theo tỉ lệ

Gọi pivot có thứ hạng \(r\) trong miền gồm \(m\) phần tử, với thứ hạng bắt đầu từ 0.

Khi các khóa có thể trùng, có thể phá hòa bằng chỉ số ban đầu để gán thứ hạng riêng cho từng phần tử được chọn. Phân hoạch ba vùng vẫn gom các khóa bằng pivot; nếu thứ hạng cần tìm nằm trong vùng bằng thì thuật toán dừng, còn nếu nằm ngoài vùng đó thì kích thước phía được giữ không lớn hơn cận tương ứng từ thứ hạng đã phá hòa.

Xét pivot nằm trong vùng giữa:

\[
\frac m4\leq r\leq\frac{3m}{4}.
\]

Nếu pivot thuộc vùng này:

- Vùng trái có không quá \(3m/4\) phần tử.
- Vùng phải cũng có không quá \(3m/4\) phần tử.

Quickselect chỉ tiếp tục ở một phía, nên kích thước miền tiếp theo thỏa:

\[
m'\leq\frac{3m}{4}.
\]

Ta gọi đây là một **pivot tốt** đối với phân tích tiến triển. Pivot ngoài vùng giữa được gọi là pivot chưa tốt trong lập luận này. Một pivot chưa tốt vẫn có thể làm miền giảm đáng kể; tên gọi chỉ nói rằng ta không dùng được bảo đảm co theo tỉ lệ \(3/4\).

Với \(m\geq2\), một phần hằng số các thứ hạng nằm trong vùng giữa. Chẳng hạn, số thứ hạng tốt ít nhất là một hằng số nhân với \(m\), nên xác suất chọn được pivot tốt bị chặn dưới bởi một hằng số dương. Ta có thể dùng cận đơn giản:

Số thứ hạng nguyên trong vùng này là:

\[
\left\lfloor\frac{3m}{4}\right\rfloor
-\left\lceil\frac{m}{4}\right\rceil+1,
\]

và với \(m\geq2\), số lượng đó ít nhất là \(2m/5\).

\[
Pr(\text{pivot tốt})\geq\frac{2}{5}
\]

cho các kích thước \(m\geq2\) theo cách chọn vùng giữa nêu trên; các miền rất nhỏ có thể xử lý trực tiếp bằng một số thao tác hằng số.

Vì pivot được chọn đều, xác suất này không phụ thuộc vào thứ hạng \(k\) mà ta đang tìm.

## 9. Số lần thử trước khi gặp pivot tốt

Trong một miền có kích thước \(m\), mỗi lần chọn pivot có xác suất ít nhất \(2/5\) là pivot tốt. Nếu lần chọn chưa tốt, thuật toán vẫn tiếp tục trên một miền không lớn hơn \(m\).

Số lần thử cho đến khi gặp một pivot tốt được chặn bởi một biến hình học có xác suất thành công ít nhất \(2/5\). Kỳ vọng số lần thử không vượt:

\[
E[X]\leq\frac{1}{2/5}=\frac52.
\]

Mỗi lần phân hoạch trước khi gặp pivot tốt tốn không quá \(cm\) với một hằng số \(c\), vì kích thước miền không tăng. Do đó, chi phí kỳ vọng của một giai đoạn trước khi đạt một lần co tốt là:

\[
E[C_{\text{phase}}]\leq\frac52 cm=O(m).
\]

Sau khi gặp pivot tốt, kích thước miền còn lại không vượt \(3m/4\). Vì vậy, ta có thể phân tích thuật toán theo các giai đoạn co kích thước.

## 10. Chứng minh thời gian kỳ vọng tuyến tính

Giả sử kích thước miền ban đầu là \(n\). Sau mỗi giai đoạn có một pivot tốt, kích thước miền giảm ít nhất theo hệ số \(3/4\).

Các kích thước đầu giai đoạn được chặn bởi:

\[
n,\quad \frac34n,\quad
\left(\frac34\right)^2n,\quad
\left(\frac34\right)^3n,\ldots
\]

Chi phí kỳ vọng của mỗi giai đoạn tỷ lệ với kích thước đầu giai đoạn. Tổng chi phí kỳ vọng bị chặn bởi:

\[
\begin{aligned}
E[T(n)]
&\leq c'n\left(
1+\frac34+\left(\frac34\right)^2+\cdots
\right)\\
&=c'n\frac{1}{1-\frac34}\\
&=4c'n\\
&=O(n).
\end{aligned}
\]

Ở đây \(c'\) bao gồm chi phí kỳ vọng của các lần thử pivot trước khi gặp pivot tốt.

Chuỗi hình học hội tụ vì công bội \(3/4\) nhỏ hơn 1. Do đó, tổng kích thước các miền được phân hoạch có kỳ vọng tuyến tính theo \(n\).

Kết quả:

\[
\boxed{E[T(n)]=O(n)}
\]

với pivot được chọn đều ngẫu nhiên và mỗi lần phân hoạch có chi phí tuyến tính theo kích thước miền.

Chứng minh không yêu cầu pivot luôn chia mảng thành hai nửa bằng nhau. Chỉ cần xác suất gặp một pivot tạo ra mức co theo tỉ lệ hằng số được chặn dưới bởi một hằng số dương.

## 11. Ví dụ tiến triển theo kích thước miền

Giả sử mảng có 64 phần tử. Nếu mỗi giai đoạn chọn được pivot tốt, kích thước miền tiếp theo không vượt quá \(3/4\) kích thước trước:

| Giai đoạn | Kích thước tối đa sau pivot tốt |
|---:|---:|
| Ban đầu | 64 |
| 1 | 48 |
| 2 | 36 |
| 3 | 27 |
| 4 | 20,25 |
| 5 | 15,19 |
| 6 | 11,39 |
| 7 | 8,54 |
| 8 | 6,41 |

Kích thước thực tế là số nguyên nên được làm tròn xuống theo phân hoạch. Bảng chỉ minh họa cận co tối đa, không dự đoán chính xác số phần tử trong từng lần chạy.

Không phải lần phân hoạch nào cũng là pivot tốt. Có thể xuất hiện một vài pivot chưa tốt giữa hai lần co tốt. Phân tích kỳ vọng đã tính những lần thử này thông qua số lần thử hình học có kỳ vọng không quá \(5/2\).

## 12. Worst-case vẫn là bậc hai

Nếu mỗi lần pivot là phần tử nhỏ nhất hoặc lớn nhất trong miền hiện tại, Quickselect chỉ loại bỏ một phần tử và tiếp tục với \(m-1\) phần tử.

Khi đó:

\[
T(n)=T(n-1)+\Theta(n).
\]

Khai triển:

\[
T(n)=\Theta(n+(n-1)+\cdots+1)
=\Theta(n^2).
\]

Vì vậy:

| Trường hợp | Thời gian |
|---|---:|
| Kỳ vọng với pivot ngẫu nhiên đều | \(O(n)\) |
| Worst-case | \(O(n^2)\) |
| Tốt nhất khi pivot đưa ngay thứ hạng cần tìm vào vùng bằng | \(O(n)\) cho lần phân hoạch đầu |
| Mỗi lần phân hoạch | \(\Theta(m)\) với miền hiện tại kích thước \(m\) |

Randomized Quickselect không loại bỏ worst-case. Nó làm cho chuỗi pivot gây ra worst-case có xác suất thấp theo mô hình chọn pivot đều.

## 13. Phân biệt kỳ vọng với bảo đảm worst-case

Giả sử một đầu vào cố định có thứ tự gây khó khăn cho một chiến lược pivot xác định, chẳng hạn luôn chọn phần tử đầu tiên. Với Quickselect xác định đó, đầu vào có thể tạo ra chuỗi phân hoạch lệch liên tục.

Nếu chọn pivot ngẫu nhiên đều, mỗi phần tử trong miền hiện tại có cùng xác suất được chọn. Với đầu vào cố định, phân tích kỳ vọng lấy trung bình trên các lựa chọn ngẫu nhiên, nên không phụ thuộc vào việc người tạo đầu vào có sắp xếp dữ liệu theo một mẫu cụ thể hay không.

Tuy nhiên, không nên diễn giải \(O(n)\) kỳ vọng thành:

- Mọi lần chạy đều tuyến tính.
- Không thể có lần chạy bậc hai.
- Thời gian chạy luôn nằm dưới một ngưỡng cố định.
- Bất kỳ bộ sinh số ngẫu nhiên nào cũng tạo được giả định phân bố đều.

Nếu yêu cầu độ trễ cứng, cần một thuật toán có bảo đảm worst-case phù hợp, chẳng hạn median-of-medians cho selection tuyến tính worst-case, hoặc một thiết kế lai có fallback được phân tích rõ.

## 14. Khóa trùng và vùng bằng pivot

Với nhiều khóa trùng, phân hoạch hai vùng có thể không giảm miền hiệu quả nếu các phần tử bằng pivot liên tục bị đưa về cùng một phía.

Phân hoạch ba vùng gom tất cả khóa bằng pivot vào một đoạn. Nếu đoạn này chứa thứ hạng \(k\), thuật toán kết thúc ngay.

Ví dụ:

\[
A=[4,2,4,1,4,3,4,5,4].
\]

Nếu pivot bằng 4, phân hoạch tạo:

- Vùng nhỏ hơn: \([2,1,3]\).
- Vùng bằng: \([4,4,4,4,4]\).
- Vùng lớn hơn: \([5]\).

Mọi thứ hạng nằm trong đoạn vị trí của năm số 4 đều có giá trị 4. Thuật toán không cần tiếp tục phân hoạch những phần tử bằng nhau.

Phân hoạch ba vùng cũng giữ được lập luận tiến triển: nếu thứ hạng nằm ngoài vùng bằng, phía được giữ không lớn hơn phía tương ứng của một pivot được xét theo thứ tự có phá hòa. Nếu vùng bằng chứa thứ hạng, thuật toán dừng.

## 15. Chọn thứ hạng và quy ước chỉ số

Cần thống nhất API nhận thứ hạng theo cách nào:

- Chỉ số 0-based: phần tử nhỏ thứ \(k+1\) có chỉ số \(k\).
- Thứ hạng 1-based: phần tử nhỏ thứ \(r\) có chỉ số nội bộ \(r-1\).
- Phân vị: phải định nghĩa cách ánh xạ phân vị sang thứ hạng nguyên.

Ví dụ, với \(n=10\), phần tử trung vị có thể được định nghĩa là phần tử nhỏ thứ 5 hoặc thứ 6, hoặc trung bình của hai phần tử giữa. Đây là các hợp đồng khác nhau.

Quickselect trả về một phần tử theo thứ hạng nguyên. Nếu cần trung vị của số phần tử chẵn theo định nghĩa trung bình hai giá trị giữa, có thể chạy selection cho hai thứ hạng giữa rồi tính trung bình. Có thể tối ưu bằng cách lấy một phần tử rồi tìm phần tử kế tiếp trong vùng còn lại, nhưng phải giữ đúng hợp đồng.

Không nên gọi chung mọi kết quả phân vị là median mà không nêu quy ước.

## 16. Quickselect để tìm trung vị

Với \(n\) phần tử:

- Nếu \(n\) lẻ, trung vị theo quy ước thứ hạng giữa có chỉ số \(k=\lfloor n/2\rfloor\).
- Nếu \(n\) chẵn, hai chỉ số giữa là \(n/2-1\) và \(n/2\).

Với mảng chẵn và định nghĩa trung vị là trung bình hai phần tử giữa, có thể tìm cả hai thứ hạng rồi lấy trung bình. Một lần Quickselect có thể để lại mảng phân hoạch sao cho phần tử ở vị trí giữa đã đúng; phần tử lớn nhất của nửa trái hoặc nhỏ nhất của nửa phải có thể được tìm bằng một lượt tuyến tính trong vùng thích hợp.

Việc tìm trung vị bằng Quickselect có thời gian kỳ vọng \(O(n)\), trong khi sắp xếp toàn bộ mảng tốn \(O(n\log n)\). Nếu sau đó cần sử dụng toàn bộ dữ liệu theo thứ tự, sắp xếp vẫn là lựa chọn phù hợp hơn.

## 17. Bộ nhớ và độ sâu ngăn xếp

Quickselect có thể được cài đặt lặp:

- Chỉ lưu \(lo\), \(hi\), \(k\), pivot và một số chỉ số phân hoạch.
- Phân hoạch tại chỗ.
- Không tạo các mảng con mới.

Khi đó, bộ nhớ phụ của thuật toán ngoài mảng đầu vào là \(O(1)\), không tính trạng thái của bộ sinh số ngẫu nhiên.

Nếu dùng phiên bản đệ quy, mỗi lần gọi chỉ tiếp tục trên một phía. Độ sâu đệ quy:

- Worst-case \(O(n)\) nếu liên tục loại bỏ rất ít phần tử.
- Kỳ vọng \(O(\log n)\) theo lập luận các giai đoạn co kích thước.

Trong môi trường có giới hạn ngăn xếp, phiên bản lặp dễ kiểm soát hơn. Việc phân hoạch tại chỗ làm thay đổi thứ tự mảng đầu vào; nếu cần giữ nguyên dữ liệu, phải sao chép đầu vào trước, phát sinh thêm \(O(n)\) bộ nhớ.

## 18. Ảnh hưởng của bộ sinh số ngẫu nhiên

Phân tích kỳ vọng giả định chỉ số pivot được chọn đều trong miền hiện tại. Cài đặt cần tránh những lỗi như:

- Dùng phép lấy dư trực tiếp từ số ngẫu nhiên có miền không chia hết cho kích thước miền pivot, gây lệch phân bố.
- Dùng seed cố định trong mọi lần chạy ngoài mục đích tái lập thí nghiệm.
- Tái sử dụng một giá trị pivot hoặc một chỉ số cũ sau khi miền đã thay đổi.
- Dùng bộ sinh yếu hoặc có trạng thái bị lộ trong môi trường đối kháng.
- Chọn ngẫu nhiên từ toàn mảng thay vì miền hiện tại.

Nhiều thư viện cung cấp hàm chọn số nguyên đều trong một khoảng đóng. Nếu tự cài đặt, cần dùng phương pháp loại bỏ phần dư (rejection sampling) hoặc kỹ thuật tương đương để tránh modulo bias.

Với mục tiêu hiệu năng thuật toán, bộ sinh giả ngẫu nhiên chất lượng phù hợp thường đủ trong mô hình thực nghiệm. Với hệ thống bảo mật hoặc đầu vào do đối thủ chủ động điều khiển, cần đánh giá khả năng dự đoán seed và lựa chọn nguồn ngẫu nhiên phù hợp.

## 19. Ngẫu nhiên hóa không thay thế kiểm soát đầu vào

Nếu đối thủ biết toàn bộ chuỗi pivot trước khi chọn đầu vào, họ có thể xây dựng đầu vào thích nghi để gây ra hành vi xấu. Phân tích chuẩn thường giả định đầu vào cố định độc lập với các lựa chọn pivot, hoặc bộ sinh ngẫu nhiên không thể bị dự đoán.

Trong hệ thống xử lý dữ liệu thông thường, đầu vào thường được tạo trước khi Quickselect bắt đầu. Khi đó, lựa chọn pivot ngẫu nhiên giúp giảm sự phụ thuộc vào thứ tự đầu vào.

Nếu đối thủ có thể quan sát các lựa chọn ngẫu nhiên và gửi thêm dữ liệu thích nghi, cần mô hình hóa đối thủ rõ ràng. Một cận kỳ vọng dưới mô hình đầu vào cố định không tự động áp dụng cho mọi mô hình tương tác.

## 20. Quickselect so với Quicksort và median-of-medians

| Thuật toán | Mục tiêu | Thời gian |
|---|---|---|
| Randomized Quickselect | Tìm một thứ hạng | \(O(n)\) kỳ vọng, \(O(n^2)\) worst-case |
| Quicksort ngẫu nhiên | Sắp xếp toàn bộ mảng | \(O(n\log n)\) kỳ vọng, \(O(n^2)\) worst-case |
| Median-of-medians | Selection với pivot được bảo đảm đủ cân bằng | \(O(n)\) worst-case |

Quicksort phải xử lý cả hai phía của phân hoạch. Quickselect chỉ xử lý phía chứa thứ hạng cần tìm, nên tổng công việc kỳ vọng thấp hơn.

Median-of-medians chọn pivot bằng cách chia nhóm, lấy trung vị nhóm và tiếp tục chọn trung vị của các trung vị. Cách này tốn thêm công việc ở mỗi bước nhưng bảo đảm pivot loại bỏ một phần tuyến tính của miền, dẫn đến worst-case \(O(n)\).

Lựa chọn phụ thuộc yêu cầu:

- Cần đơn giản và hiệu năng thực tế tốt: randomized Quickselect.
- Cần bảo đảm worst-case tuyến tính: median-of-medians hoặc thuật toán selection có bảo đảm tương đương.
- Cần thứ tự đầy đủ: Quicksort, mergesort hoặc thuật toán sắp xếp phù hợp.

## 21. Top-\(k\) và chọn ngưỡng

Quickselect có thể tìm ngưỡng phân chia để lấy \(k\) phần tử nhỏ nhất hoặc lớn nhất:

1. Chọn thứ hạng \(k-1\) để xác định ngưỡng.
2. Phân hoạch mảng quanh phần tử ở thứ hạng đó.
3. Lấy vùng chứa \(k\) phần tử nhỏ nhất.
4. Nếu cần thứ tự trong nhóm được chọn, sắp xếp riêng nhóm đó.

Chi phí kỳ vọng có dạng:

\[
O(n)+O(k\log k)
\]

nếu sắp xếp riêng \(k\) phần tử được chọn bằng một thuật toán so sánh hiệu quả.

Nếu chỉ cần tập hợp top-\(k\) không theo thứ tự, có thể dừng sau phân hoạch và lấy vùng tương ứng. Cần chú ý khóa trùng tại ngưỡng: vùng bằng pivot có thể làm số phần tử được chọn vượt hoặc thiếu \(k\) nếu API yêu cầu quy tắc xử lý đồng hạng cụ thể.

## 22. Phân tích thực nghiệm

Để đo Quickselect, nên tách các đại lượng:

- Số phần tử được phân hoạch ở mỗi vòng.
- Tổng số phần tử được kiểm tra trong tất cả lần phân hoạch.
- Số lần chọn pivot.
- Số lần đổi chỗ.
- Số lần so sánh khóa.
- Độ sâu đệ quy nếu dùng phiên bản đệ quy.
- Thời gian của bộ sinh số ngẫu nhiên.
- Thời gian phân hoạch riêng với thời gian tổng.

Nên thử nhiều kiểu đầu vào:

- Mảng ngẫu nhiên.
- Mảng đã tăng dần.
- Mảng đã giảm dần.
- Mảng gồm toàn khóa bằng nhau.
- Mảng có ít giá trị phân biệt.
- Mảng có nhiều cụm giá trị.
- Thứ hạng gần đầu, giữa và cuối.
- Kích thước tăng theo cấp số nhân.

Mỗi thí nghiệm nên chạy nhiều seed. Báo cáo trung bình, trung vị và phân vị cao của thời gian, đồng thời ghi rõ đây là số liệu thực nghiệm chứ không phải chứng minh worst-case.

Để kiểm tra tính đúng đắn, có thể so kết quả Quickselect với phần tử ở cùng thứ hạng sau khi sắp xếp một bản sao của mảng. Bản sao dùng làm oracle kiểm tra, không phải một phần của thuật toán đo hiệu năng.

## 23. Những lỗi thường gặp

- **Sắp xếp toàn bộ mảng rồi gọi đó là Quickselect.** Quickselect chỉ xử lý một phía của phân hoạch.
- **Cập nhật sai miền sau partition.** Có thể bỏ mất phần tử chứa thứ hạng cần tìm.
- **Nhầm chỉ số 0-based với thứ hạng 1-based.** Dễ trả về phần tử lệch một vị trí.
- **Dùng pivot ngẫu nhiên từ toàn mảng.** Pivot phải thuộc miền hiện tại.
- **Dùng phân hoạch không xử lý khóa trùng rõ ràng.** Có thể giảm miền rất chậm hoặc sai quy ước đồng hạng.
- **Tăng chỉ số quét sau khi đổi với phần tử cuối trong partition ba vùng.** Phần tử mới chuyển vào chưa được phân loại.
- **Khẳng định mọi lần chạy đều \(O(n)\).** Cận tuyến tính là kỳ vọng, worst-case vẫn \(O(n^2)\).
- **Dùng xác suất pivot tốt mà không tính các lần thử chưa tốt.** Cần đưa chi phí các lần phân hoạch này vào chứng minh.
- **Coi pivot tốt phải là trung vị chính xác.** Chỉ cần nằm trong một vùng giữa có độ rộng tỉ lệ hằng số.
- **Bỏ qua chi phí của bộ sinh ngẫu nhiên.** Đây là phần chi phí thực tế của mỗi vòng.
- **Quên mảng đầu vào bị thay đổi.** Phân hoạch tại chỗ làm xáo trộn thứ tự phần tử.
- **Dùng kết quả kỳ vọng làm SLA worst-case.** Nếu cần cận cứng, phải chọn thuật toán có bảo đảm worst-case.

## 24. Quy trình phân tích một cài đặt Quickselect

Khi đọc hoặc thiết kế Quickselect, hãy thực hiện:

1. Xác định quy ước thứ hạng và miền chỉ số.
2. Xác định pivot được chọn đều từ miền hiện tại hay theo chiến lược khác.
3. Kiểm tra hợp đồng của hàm partition.
4. Viết bất biến ba vùng hoặc bất biến vị trí pivot.
5. Chứng minh nhánh được giữ luôn chứa thứ hạng cần tìm.
6. Xác định chi phí mỗi lần partition là tuyến tính theo miền hiện tại.
7. Định nghĩa pivot tốt bằng một vùng giữa cụ thể.
8. Tính xác suất pivot tốt có cận dưới là hằng số.
9. Chặn số lần thử trước một pivot tốt bằng kỳ vọng hình học.
10. Cộng chi phí các giai đoạn bằng chuỗi hình học.
11. Nêu riêng expected và worst-case.
12. Kiểm tra khóa trùng, bộ nhớ, seed và tính chất đầu vào.
13. Đo nhiều thứ hạng và nhiều phân bố dữ liệu.
14. So sánh với sorting hoặc median-of-medians theo hợp đồng cần đáp ứng.

## 25. Tự kiểm tra

### Câu 1

Quickselect khác Quicksort ở điểm nào?

**Đáp án:** Quicksort tiếp tục xử lý cả hai phía để sắp xếp toàn bộ mảng. Quickselect chỉ tiếp tục trên phía chứa thứ hạng cần tìm, nên thời gian kỳ vọng có thể là \(O(n)\).

### Câu 2

Vì sao randomized Quickselect luôn đúng dù pivot được chọn ngẫu nhiên?

**Đáp án:** Sau phân hoạch, thứ tự tương đối giữa các vùng xác định chính xác vùng chứa thứ hạng \(k\). Mỗi bước chỉ loại bỏ vùng chắc chắn không chứa đáp án. Ngẫu nhiên chỉ ảnh hưởng kích thước vùng còn lại và thời gian chạy.

### Câu 3

Nếu pivot nằm trong khoảng từ một phần tư đến ba phần tư thứ hạng của miền hiện tại, kích thước miền tiếp theo tối đa là bao nhiêu?

**Đáp án:** Không vượt quá \(3m/4\), vì cả vùng trái và vùng phải đều có kích thước tối đa bằng ba phần tư miền hiện tại.

### Câu 4

Vì sao thời gian kỳ vọng là \(O(n)\)?

**Đáp án:** Xác suất gặp pivot tốt ở mỗi lần thử bị chặn dưới bởi một hằng số, nên số lần thử kỳ vọng trước pivot tốt là hằng số. Mỗi giai đoạn có chi phí kỳ vọng tỷ lệ với kích thước hiện tại; sau pivot tốt, kích thước giảm theo hệ số \(3/4\). Tổng chi phí được chặn bởi một chuỗi hình học có tổng \(O(n)\).

### Câu 5

Worst-case của Quickselect là bao nhiêu nếu liên tục chọn pivot nhỏ nhất hoặc lớn nhất?

**Đáp án:** \(O(n^2)\), vì mỗi lần chỉ loại bỏ một phần tử và tổng kích thước các miền là \(n+(n-1)+\cdots+1\).

### Câu 6

Vì sao phân hoạch ba vùng hữu ích khi có nhiều khóa trùng?

**Đáp án:** Nó gom tất cả phần tử bằng pivot vào một vùng. Nếu thứ hạng cần tìm nằm trong vùng đó, thuật toán trả kết quả ngay mà không tiếp tục xử lý các phần tử đồng hạng.

## Kết luận

Randomized Quickselect tìm phần tử ở thứ hạng \(k\) bằng cách chọn pivot đều ngẫu nhiên, phân hoạch miền hiện tại và chỉ tiếp tục ở phía chứa đáp án. Tính đúng đắn đến từ bất biến phân hoạch và không phụ thuộc vào may rủi. Với xác suất pivot tốt bị chặn dưới bởi một hằng số, số lần thử trước khi miền co theo tỉ lệ \(3/4\) có kỳ vọng hằng số; tổng chi phí các giai đoạn tạo thành chuỗi hình học \(O(n)\). Kết quả là thời gian kỳ vọng tuyến tính, trong khi worst-case vẫn \(O(n^2)\). Phân hoạch ba vùng xử lý khóa trùng hiệu quả, còn phiên bản lặp tại chỗ có thể dùng \(O(1)\) bộ nhớ phụ. Khi áp dụng, cần nêu rõ quy ước thứ hạng, mô hình ngẫu nhiên, cách phân hoạch và loại bảo đảm thời gian mà hệ thống thực sự cần.
