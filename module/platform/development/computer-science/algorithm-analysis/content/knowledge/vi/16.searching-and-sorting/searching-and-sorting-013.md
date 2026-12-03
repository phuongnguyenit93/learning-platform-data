# Quickselect: chỉ theo nhánh chứa hạng cần tìm

Khi cần tìm phần tử nhỏ thứ `k` trong một mảng, ta không nhất thiết phải sắp xếp toàn bộ mảng. **Quickselect** dùng bước phân hoạch tương tự Quicksort để đặt một pivot vào vùng có thứ tự phù hợp, sau đó chỉ tiếp tục trên phía chứa hạng cần tìm.

Khác biệt quan trọng là Quicksort xử lý cả hai phía của pivot để sắp xếp mọi phần tử, còn Quickselect chỉ xử lý một phía. Vì vậy, Quickselect có thời gian kỳ vọng `O(n)` với pivot ngẫu nhiên, dù trường hợp xấu nhất vẫn có thể là `O(n²)`. Nếu cần bảo đảm tuyến tính trong trường hợp xấu nhất, có thể dùng thuật toán chọn pivot xác định như median-of-medians.

Bài học này giải thích cách phân hoạch, bất biến đúng đắn, phân tích thời gian và bộ nhớ, cách xử lý phần tử trùng, cũng như lựa chọn pivot phù hợp với yêu cầu bảo đảm.

## 1. Bài toán chọn phần tử theo hạng

Cho mảng `A` có `n` phần tử. Ta muốn tìm phần tử đứng ở hạng `k` khi sắp xếp tăng dần.

Trong bài này, dùng hạng bắt đầu từ `0`:

- `k = 0`: phần tử nhỏ nhất.
- `k = 1`: phần tử nhỏ thứ hai.
- `k = n - 1`: phần tử lớn nhất.
- Nếu `n` lẻ, trung vị có chỉ số `k = floor(n/2)`.

Ví dụ:

```text
A = [9, 2, 7, 4, 1, 8, 3]
k = 3
```

Khi sắp xếp, ta có:

```text
[1, 2, 3, 4, 7, 8, 9]
```

Phần tử ở chỉ số `3` là `4`. Quickselect phải trả về `4`, nhưng không cần sắp xếp toàn bộ mảng thành thứ tự trên.

Nếu dùng quy ước hạng bắt đầu từ `1`, hạng `r` tương ứng chỉ số `k=r-1`. Cần xác định rõ quy ước trước khi triển khai để tránh lỗi lệch một vị trí.

## 2. Vì sao không sắp xếp toàn bộ mảng?

Một thuật toán sắp xếp so sánh thông thường cần `O(n log n)` thời gian. Sau khi sắp xếp, phần tử nhỏ thứ `k` nằm ở `A[k]`.

Nhưng nếu chỉ cần một phần tử theo hạng, phần lớn thứ tự giữa các phần tử không liên quan đến câu trả lời. Ta chỉ cần biết:

- Những phần tử chắc chắn nhỏ hơn đáp án nằm ở phía nào.
- Những phần tử chắc chắn lớn hơn đáp án nằm ở phía nào.
- Hạng `k` còn nằm trong vùng nào sau phân hoạch.

Quickselect loại bỏ toàn bộ vùng không thể chứa phần tử cần tìm. Mỗi vòng chỉ giữ lại một bài toán con.

| Nhu cầu | Cách làm phù hợp | Thời gian điển hình |
| --- | --- | --- |
| Sắp xếp toàn bộ `n` phần tử | Quicksort hoặc thuật toán sort phù hợp | `O(n log n)` |
| Tìm một phần tử theo hạng | Quickselect | `O(n)` kỳ vọng |
| Cần cận tuyến tính worst-case | Median-of-medians selection | `O(n)` worst-case |
| Cần nhiều truy vấn hạng trên cùng dữ liệu | Cân nhắc sắp xếp một lần hoặc cấu trúc thứ tự | Tùy số truy vấn |

## 3. Phân hoạch quanh pivot

Chọn một giá trị `pivot`, rồi phân chia mảng thành các vùng theo thứ tự:

\[
\text{nhỏ hơn pivot}\quad|\quad
\text{bằng pivot}\quad|\quad
\text{lớn hơn pivot}.
\]

Với phân hoạch ba vùng, ta tìm hai chỉ số `lt` và `gt` sao cho:

- `A[lo .. lt-1]` chứa các phần tử nhỏ hơn pivot.
- `A[lt .. gt]` chứa các phần tử bằng pivot.
- `A[gt+1 .. hi]` chứa các phần tử lớn hơn pivot.

Các vùng có thể rỗng. Sau phân hoạch, ta biết chính xác hạng của vùng bằng pivot trong đoạn đang xét, dù các phần tử bên trong từng vùng chưa được sắp xếp.

### Phân hoạch ba vùng kiểu Dutch National Flag

```text
partition3(A, lo, hi):
    pivot = A[randomIndex(lo, hi)]
    lt = lo
    i = lo
    gt = hi

    while i <= gt:
        if A[i] < pivot:
            swap(A[lt], A[i])
            lt = lt + 1
            i = i + 1
        else if A[i] > pivot:
            swap(A[i], A[gt])
            gt = gt - 1
        else:
            i = i + 1

    return (lt, gt)
```

Khi gặp phần tử lớn hơn pivot, ta đổi nó với phần tử ở cuối vùng chưa xét rồi giảm `gt`; không tăng `i` ngay vì phần tử vừa chuyển đến vị trí `i` vẫn chưa được kiểm tra.

Mỗi phần tử được đưa qua vùng chưa xét một số lần hằng số, nên phân hoạch tốn `O(m)` thời gian với `m=hi-lo+1` phần tử. Thuật toán thực hiện tại chỗ và dùng `O(1)` bộ nhớ phụ trợ ngoài bộ sinh số ngẫu nhiên.

## 4. Quickselect chỉ giữ nhánh chứa hạng k

Sau phân hoạch ba vùng, ta so sánh chỉ số cần tìm `k` với đoạn bằng pivot:

- Nếu `k < lt`, phần tử cần tìm nằm trong vùng nhỏ hơn pivot. Thu hẹp đoạn xét về bên trái.
- Nếu `k > gt`, phần tử cần tìm nằm trong vùng lớn hơn pivot. Thu hẹp đoạn xét về bên phải.
- Nếu `lt ≤ k ≤ gt`, phần tử ở hạng `k` bằng pivot. Trả về ngay.

Pseudocode lặp:

```text
quickselect(A, k):
    require 0 <= k < length(A)

    lo = 0
    hi = length(A) - 1

    while lo <= hi:
        if lo == hi:
            return A[lo]

        (lt, gt) = partition3(A, lo, hi)

        if k < lt:
            hi = lt - 1
        else if k > gt:
            lo = gt + 1
        else:
            return A[k]
```

Ở đây `k` là chỉ số tuyệt đối trong mảng gốc; `lo` và `hi` thay đổi nhưng `k` không đổi. Nếu cài đặt dùng hạng cục bộ trong đoạn hiện tại, khi đi sang phải phải điều chỉnh hạng bằng số phần tử đã loại bỏ. Dùng chỉ số tuyệt đối giúp tránh phép hiệu chỉnh này.

## 5. Bất biến và chứng minh đúng đắn

Ta duy trì bất biến sau ở đầu mỗi vòng lặp:

**Phần tử có hạng `k` của toàn bộ mảng vẫn nằm trong đoạn `A[lo..hi]`.**

Ban đầu, `lo=0` và `hi=n-1`, nên bất biến đúng.

Sau khi phân hoạch:

\[
A[lo..lt-1]<pivot,
\quad A[lt..gt]=pivot,
\quad A[gt+1..hi]>pivot.
\]

Nếu `k<lt`, mọi phần tử ở vùng bằng pivot hoặc vùng lớn hơn đều có hạng ít nhất `lt`, nên không thể là phần tử ở chỉ số `k`. Ta có thể loại chúng và đặt `hi=lt-1`.

Nếu `k>gt`, mọi phần tử ở vùng nhỏ hơn hoặc bằng pivot đều có hạng không vượt `gt`, nên không thể là phần tử ở chỉ số `k`. Ta loại chúng và đặt `lo=gt+1`.

Nếu `lt≤k≤gt`, vùng bằng pivot chiếm mọi hạng từ `lt` đến `gt`; do đó `A[k]` là giá trị cần tìm và thuật toán trả về đúng.

Mỗi lần lặp đều loại bỏ ít nhất vùng chứa pivot; nếu đoạn chỉ còn một phần tử, phần tử đó phải có hạng `k` theo bất biến. Vì đoạn xét giảm nghiêm ngặt, thuật toán kết thúc. Bất biến cùng điều kiện kết thúc chứng minh Quickselect trả về đúng phần tử theo hạng.

## 6. Ví dụ từng bước

Xét:

```text
A = [9, 2, 7, 4, 1, 8, 3]
k = 3
```

Giả sử pivot đầu tiên được chọn là `4`. Sau phân hoạch ba vùng, ta có thể nhận được:

```text
[2, 1, 3 | 4 | 8, 7, 9]
         lt=3 gt=3
```

Vì `k=3` nằm trong vùng bằng pivot, thuật toán trả về `4` ngay. Không cần sắp xếp các vùng `[2,1,3]` và `[8,7,9]`.

Nếu pivot đầu tiên là `8`, phân hoạch có thể tạo:

```text
[2, 7, 4, 1, 3 | 8 | 9]
```

Vì chỉ số `k=3` nằm ở vùng nhỏ hơn pivot, ta bỏ vùng bằng và lớn hơn, rồi chỉ tiếp tục trên `[2,7,4,1,3]`. Các phần tử còn lại ở phía phải không cần được sắp xếp hay kiểm tra thêm.

Kết quả và thứ tự các phần tử cụ thể sau phân hoạch có thể khác nhau theo pivot, nhưng phần tử ở hạng `k` không đổi.

## 7. Phân tích thời gian: một phía thay vì hai phía

Gọi `m` là số phần tử trong đoạn đang xét. Một lần phân hoạch tốn `Θ(m)` thời gian. Sau phân hoạch, Quickselect chỉ tiếp tục trên một trong hai phía, có kích thước `m_left` hoặc `m_right`:

\[
T(m)=T(m_{selected})+\Theta(m).
\]

Kích thước nhánh được chọn phụ thuộc vị trí pivot và hạng cần tìm.

Quicksort phải xử lý cả hai phía:

\[
T_{sort}(m)=T(m_{left})+T(m_{right})+\Theta(m).
\]

Quickselect bỏ được một trong hai lời gọi đệ quy. Đây là lý do nó có thể đạt thời gian tuyến tính kỳ vọng.

## 8. Trường hợp tốt và trường hợp xấu nhất

### Trường hợp tốt

Nếu pivot chia đoạn thành hai phần gần bằng nhau và hạng cần tìm nằm ở một phần, kích thước bài toán giảm còn khoảng `m/2`:

\[
T(m)=T(m/2)+\Theta(m).
\]

Khai triển:

\[
T(m)=\Theta(m)+\Theta(m/2)+\Theta(m/4)+\cdots
=\Theta(m).
\]

### Trường hợp xấu nhất

Nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất và hạng cần tìm nằm ở phần còn lại, mỗi lần chỉ loại được một phần tử:

\[
T(m)=T(m-1)+\Theta(m).
\]

Khai triển:

\[
T(m)=\Theta(m)+\Theta(m-1)+\cdots+\Theta(1)
=\Theta(m^2).
\]

Vì vậy, Quickselect có worst-case `Θ(n²)` nếu dùng pivot không may hoặc chiến lược chọn pivot yếu. Chọn pivot ngẫu nhiên làm giảm khả năng gặp chuỗi phân hoạch xấu, nhưng không loại bỏ cận worst-case này.

## 9. Vì sao pivot ngẫu nhiên cho thời gian kỳ vọng O(n)?

Giả sử mỗi vòng chọn ngẫu nhiên đồng đều một phần tử trong đoạn hiện tại, độc lập với cấu trúc đầu vào cố định. Xét một pivot là **tốt** nếu vị trí của nó trong thứ tự tăng dần nằm trong khoảng giữa một phần tư và ba phần tư của đoạn.

Với `m` phần tử, ít nhất một nửa vị trí có thứ hạng nằm trong vùng giữa này (bỏ qua sai khác làm tròn ở kích thước nhỏ). Do đó, xác suất chọn được pivot tốt ít nhất là một hằng số, chẳng hạn `1/2`.

Khi chọn được pivot tốt, cả vùng nhỏ hơn và vùng lớn hơn đều có kích thước không vượt quá khoảng `3m/4`. Vì Quickselect chỉ đi vào một phía, bài toán kế tiếp có kích thước tối đa `3m/4`.

Trước khi gặp một pivot tốt, ta có thể gặp vài pivot xấu. Nhưng xác suất mỗi lần chọn vẫn có ít nhất `1/2` để gặp pivot tốt, nên số lần phân hoạch trong một giai đoạn có kỳ vọng không quá một hằng số. Mỗi lần phân hoạch trong giai đoạn đó tốn tối đa `O(m)` với kích thước hiện tại không vượt `m`; do đó chi phí kỳ vọng của giai đoạn là `O(m)`.

Sau mỗi giai đoạn thành công, kích thước giảm theo hệ số không quá `3/4`. Tổng chi phí kỳ vọng được chặn bởi chuỗi hình học:

\[
O(n)+O(3n/4)+O((3/4)^2n)+\cdots=O(n).
\]

Mặt khác, với dữ liệu tổng quát, thuật toán phải phân hoạch một số lượng phần tử tuyến tính để xác định hạng, nên cận dưới là `Ω(n)`. Vì vậy:

\[
\boxed{\mathbb E[T(n)]=\Theta(n).}
\]

Lập luận này áp dụng cho pivot được chọn ngẫu nhiên trên các vị trí của đoạn hiện tại. Phân hoạch ba vùng còn giúp xử lý hiệu quả dữ liệu có nhiều phần tử bằng nhau: toàn bộ vùng bằng pivot được loại khỏi các vòng tiếp theo.

## 10. Phần tử trùng nhau và phân hoạch ba vùng

Nếu mảng có nhiều phần tử bằng nhau, phân hoạch hai vùng chỉ tách `< pivot` và `≥ pivot` (hoặc `≤ pivot` và `> pivot`) có thể khiến thuật toán tiếp tục trên một vùng lớn chứa nhiều bản sao của pivot.

Phân hoạch ba vùng gom tất cả phần tử bằng pivot vào một đoạn. Nếu hạng `k` nằm trong đoạn đó, thuật toán kết thúc ngay. Nếu không, toàn bộ đoạn bằng pivot được loại khỏi bài toán con.

Ví dụ:

```text
A = [5, 2, 5, 1, 5, 3, 5, 4]
pivot = 5
```

Sau phân hoạch:

```text
[2, 1, 3, 4 | 5, 5, 5, 5]
```

Các phần tử bằng `5` chiếm một dải hạng liên tiếp. Nếu `k` thuộc dải này, câu trả lời là `5`; không cần xử lý bốn bản sao riêng lẻ qua các vòng sau.

Với dữ liệu tất cả phần tử bằng nhau, một lần phân hoạch ba vùng đủ để trả lời mọi hạng hợp lệ. Đây là cải thiện quan trọng so với cách phân hoạch chỉ tách hai vùng.

## 11. Median-of-medians cho cận worst-case tuyến tính

Nếu cần bảo đảm `O(n)` trong trường hợp xấu nhất, có thể chọn pivot bằng thuật toán median-of-medians (BFPRT):

1. Chia `n` phần tử thành các nhóm, mỗi nhóm tối đa `5` phần tử.
2. Sắp xếp từng nhóm nhỏ và lấy trung vị của mỗi nhóm.
3. Đệ quy tìm trung vị của tập các trung vị; dùng nó làm pivot.
4. Phân hoạch mảng quanh pivot.
5. Chỉ đệ quy vào phía chứa hạng cần tìm.

Với nhóm kích thước `5`, pivot được chọn bảo đảm có ít nhất khoảng `3n/10 - O(1)` phần tử không lớn hơn nó và ít nhất khoảng `3n/10 - O(1)` phần tử không nhỏ hơn nó. Vì thế, sau phân hoạch, phía được chọn có kích thước không vượt quá `7n/10 + O(1)`.

Truy hồi có dạng:

\[
T(n)\le T(\lceil n/5\rceil)
+T(7n/10+O(1))+O(n).
\]

Hai hệ số kích thước đệ quy cộng lại nhỏ hơn `1`:

\[
\frac15+\frac7{10}=\frac9{10}<1.
\]

Do đó, phần công việc tuyến tính ở mỗi mức tạo thành tổng hình học và:

\[
\boxed{T(n)=O(n)\text{ trong trường hợp xấu nhất}.}
\]

Median-of-medians có hằng số ẩn thường lớn hơn Quickselect ngẫu nhiên, nên trong thực tế người ta thường chọn pivot ngẫu nhiên hoặc dùng chiến lược lai. Khi yêu cầu bảo đảm worst-case tuyến tính, median-of-medians cung cấp cận lý thuyết rõ ràng.

## 12. Bộ nhớ và cách cài đặt lặp

Quickselect có thể cài đặt theo vòng lặp như pseudocode ở trên. Phân hoạch sửa trực tiếp mảng và chỉ dùng một số biến chỉ số cùng pivot:

\[
S_{aux}(n)=O(1).
\]

Nếu cài đặt bằng đệ quy, mỗi lời gọi chỉ đi vào một phía. Độ sâu kỳ vọng thường là `O(log n)` theo các phân hoạch ngẫu nhiên điển hình, nhưng độ sâu worst-case có thể là `O(n)`. Cài đặt lặp tránh bộ nhớ ngăn xếp đệ quy và có `O(1)` bộ nhớ phụ trợ.

Thuật toán phân hoạch tại chỗ làm thay đổi thứ tự phần tử trong mảng đầu vào. Nếu cần giữ nguyên mảng gốc, phải sao chép trước:

\[
T_{copy}=O(n),\qquad S_{copy}=O(n).
\]

Chi phí sao chép không đổi bậc thời gian kỳ vọng tuyến tính nhưng làm tăng bộ nhớ.

## 13. Quickselect không sắp xếp các vùng

Sau khi Quickselect trả về phần tử ở hạng `k`, mảng chỉ được phân hoạch đủ để xác định hạng đó. Các phần tử bên trái có giá trị không lớn hơn đáp án, các phần tử bên phải có giá trị không nhỏ hơn đáp án (với quy ước xử lý phần tử bằng pivot), nhưng từng vùng không nhất thiết có thứ tự tăng dần.

Ví dụ:

```text
Sau Quickselect có thể là:
[2, 1, 3 | 4 | 8, 9, 7]
```

Phần tử ở hạng `3` là `4`, nhưng `[2,1,3]` và `[8,9,7]` chưa được sắp xếp.

Nếu ứng dụng cần in toàn bộ `k` phần tử nhỏ nhất theo thứ tự, Quickselect một mình chưa đủ. Ta có thể dùng Quickselect để tách `k` phần tử nhỏ nhất rồi sắp xếp riêng vùng đó, với chi phí bổ sung `O(k log k)` trong trường hợp phù hợp.

## 14. Chi phí khi comparator không phải O(1)

Các mô tả `O(n)` của Quickselect thường đếm số lần so sánh và giả sử một phép so sánh tốn `O(1)`. Nếu phần tử là chuỗi dài `L`, comparator có thể cần đến `O(L)` thời gian trong trường hợp xấu nhất.

Khi đó, cận thời gian theo số lần so sánh là:

\[
T(n)=O(n\cdot C_{cmp})
\]

trong kỳ vọng với pivot ngẫu nhiên, và `O(n²·C_cmp)` trong worst-case của pivot. Nếu `C_cmp=O(L)`, cận kỳ vọng trở thành `O(nL)`.

Nếu comparator gọi một API bên ngoài, truy cập cơ sở dữ liệu hoặc xử lý cấu trúc lớn, phải đưa chi phí đó vào mô hình. Một số lần so sánh tuyến tính không đảm bảo thời gian tuyến tính theo byte nếu mỗi phép so sánh có chi phí biến đổi.

## 15. Quickselect so với Quicksort

| Đặc điểm | Quickselect | Quicksort |
| --- | --- | --- |
| Mục tiêu | Tìm một phần tử theo hạng | Sắp xếp toàn bộ phần tử |
| Sau partition | Chỉ tiếp tục một phía | Tiếp tục cả hai phía |
| Thời gian kỳ vọng | `Θ(n)` | `Θ(n log n)` |
| Worst-case với pivot xấu | `Θ(n²)` | `Θ(n²)` |
| Kết quả | Một giá trị theo hạng; mảng được phân hoạch | Mảng có thứ tự |
| Dùng bộ nhớ phụ | `O(1)` với bản lặp tại chỗ | Phụ thuộc cài đặt; thường có ngăn xếp đệ quy |

Không nên dùng Quickselect nếu sau đó vẫn cần toàn bộ mảng được sắp xếp. Ngược lại, nếu chỉ cần trung vị, phân vị hoặc một phần tử theo hạng, sắp xếp toàn bộ có thể làm nhiều công việc không cần thiết.

## 16. Ứng dụng: trung vị và phân vị

Quickselect thường được dùng để tìm:

- Trung vị của tập số liệu.
- Phân vị thứ `p` như p50, p90 hoặc p99.
- Phần tử nhỏ thứ `k` hoặc lớn thứ `k`.
- Ngưỡng chia dữ liệu thành hai nhóm theo hạng.
- Điểm cắt để chọn top-`k` phần tử trước khi sắp xếp riêng nhóm đó.

Với phân vị `p`, ta quy đổi `p` thành chỉ số `k` theo quy ước của ứng dụng. Các thư viện thống kê có thể dùng quy tắc nội suy khác nhau khi kích thước mẫu chẵn hoặc khi `p·n` không nguyên. Cần xác định quy ước trước khi gọi Quickselect; thuật toán chỉ giải bài toán hạng đã được chỉ định.

## 17. Các biến thể chọn pivot

| Chiến lược | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Phần tử đầu/cuối | Rất đơn giản | Có thể suy biến trên dữ liệu đã có thứ tự |
| Phần tử giữa theo chỉ số | Không cần ngẫu nhiên | Vị trí giữa không đảm bảo giá trị trung vị |
| Ngẫu nhiên | Thời gian kỳ vọng `O(n)` trên đầu vào cố định | Worst-case vẫn `O(n²)` |
| Median-of-three | Thường tránh một số pivot cực đoan | Không bảo đảm worst-case tuyến tính |
| Median-of-medians | Worst-case `O(n)` | Hằng số thực thi lớn hơn, triển khai phức tạp |

Median-of-three thường lấy trung vị của phần tử đầu, giữa và cuối để chọn pivot. Đây là heuristic có ích trong một số môi trường nhưng không thay thế chứng minh worst-case của median-of-medians.

## 18. Quy trình phân tích Quickselect

Khi đánh giá một triển khai Quickselect, hãy làm theo trình tự:

1. Xác định quy ước hạng `k` là zero-based hay one-based.
2. Xác định comparator và cách xử lý phần tử bằng nhau.
3. Kiểm tra phân hoạch có tạo một hay ba vùng.
4. Chứng minh bất biến rằng hạng cần tìm luôn nằm trong đoạn hiện tại.
5. Xác định pivot được chọn ngẫu nhiên hay xác định.
6. Đếm chi phí một lần partition theo kích thước đoạn.
7. Viết truy hồi theo kích thước nhánh duy nhất được giữ lại.
8. Phân tích worst-case và expected riêng biệt.
9. Nếu cần worst-case tuyến tính, kiểm tra pivot có bảo đảm giảm kích thước như median-of-medians không.
10. Tính bộ nhớ phụ trợ, ngăn xếp và chi phí sao chép nếu phải giữ mảng gốc.

```mermaid
flowchart TD
    A[Chọn hạng k hợp lệ] --> B[Chọn pivot]
    B --> C[Partition thành nhỏ hơn, bằng, lớn hơn]
    C --> D{Vị trí k nằm ở đâu?}
    D -->|k < lt| E[Giữ vùng nhỏ hơn]
    D -->|k > gt| F[Giữ vùng lớn hơn]
    D -->|lt <= k <= gt| G[Trả về pivot]
    E --> B
    F --> B
```

## 19. Những lỗi thường gặp

- **Sắp xếp cả hai phía như Quicksort:** Quickselect chỉ cần tiếp tục trên phía chứa `k`.
- **Nhầm chỉ số với hạng:** nếu API nhận hạng bắt đầu từ `1`, phải đổi sang chỉ số `k=r-1` khi cần.
- **Quên điều chỉnh hạng khi dùng chỉ số cục bộ:** nếu chuyển sang phải, phải trừ số phần tử đã loại bỏ.
- **Bỏ qua phần tử trùng:** phân hoạch hai vùng có thể xử lý kém khi nhiều khóa bằng pivot.
- **Tăng `i` sau khi đổi với cuối vùng chưa xét:** phần tử mới chuyển đến `i` chưa được phân loại.
- **Cho rằng mảng đã sắp xếp sau khi chọn:** Quickselect chỉ bảo đảm phân hoạch theo hạng.
- **Gọi expected `O(n)` là worst-case `O(n)`:** pivot ngẫu nhiên vẫn có thể tạo chuỗi phân hoạch xấu.
- **Dùng median-of-three như một bảo đảm:** đây là heuristic, không có cận worst-case tuyến tính tổng quát.
- **Bỏ qua comparator:** số lần so sánh tuyến tính không đồng nghĩa thời gian tuyến tính nếu mỗi so sánh đắt.
- **Quên thay đổi mảng đầu vào:** partition tại chỗ làm thay đổi thứ tự ban đầu.

## 20. Danh sách kiểm tra

Trước khi dùng Quickselect, hãy tự hỏi:

- Chỉ số `k` có nằm trong `[0,n-1]` không?
- Mục tiêu là một giá trị theo hạng hay cần sắp xếp toàn bộ?
- Pivot được chọn theo cách nào và có loại bảo đảm gì?
- Phân hoạch có xử lý riêng vùng bằng pivot không?
- Bất biến về vị trí hạng `k` có được duy trì sau mỗi lần lặp không?
- Thuật toán chỉ giữ một nhánh sau partition chứ?
- Đã phân biệt expected `O(n)` với worst-case `O(n²)` chưa?
- Nếu cần worst-case tuyến tính, có dùng chiến lược pivot được chứng minh không?
- Comparator có chi phí phụ thuộc kích thước phần tử không?
- Có chấp nhận sửa đổi mảng đầu vào và bộ nhớ phụ trợ tương ứng không?

Quickselect tìm một phần tử theo hạng bằng cách phân hoạch quanh pivot rồi chỉ tiếp tục trên nhánh có thể chứa đáp án. Việc bỏ nhánh còn lại giúp thời gian kỳ vọng đạt `Θ(n)` với pivot ngẫu nhiên, trong khi worst-case vẫn là `Θ(n²)`. Phân hoạch ba vùng xử lý tốt các phần tử trùng, còn median-of-medians cung cấp lựa chọn pivot để đạt cận tuyến tính worst-case. Khi phân tích, cần nêu rõ quy ước hạng, chi phí comparator, loại bảo đảm và việc thuật toán có thay đổi mảng gốc hay không.
