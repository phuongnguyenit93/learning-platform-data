# Chi phí sao chép và tạo dữ liệu con trong mỗi lời gọi

Trong thuật toán đệ quy, một lời gọi thường chia bài toán thành các bài toán con nhỏ hơn. Để xử lý mỗi phần, chương trình có thể tạo mảng con, chuỗi con, danh sách mới hoặc cấu trúc dữ liệu tạm thời. Những thao tác này tiêu tốn thời gian và bộ nhớ, dù chúng không phải là phần tính toán chính mà ta thường chú ý.

Khi phân tích đệ quy, cần tính **chi phí tạo dữ liệu con vào công việc cục bộ của mỗi lời gọi**. Nếu bỏ qua việc sao chép, ta có thể đánh giá thấp độ phức tạp, đặc biệt với các ngôn ngữ mà phép cắt mảng hoặc chuỗi tạo ra bản sao. Cũng cần phân biệt tổng lượng dữ liệu đã cấp phát trong suốt quá trình chạy với lượng bộ nhớ cùng tồn tại ở thời điểm cao nhất.

## 1. Mỗi lời gọi đệ quy làm những công việc nào?

Một lời gọi đệ quy thường có bốn nhóm công việc:

1. Kiểm tra trường hợp cơ sở và chuẩn bị trạng thái.
2. Chia bài toán hoặc chọn dữ liệu cho các bài toán con.
3. Tạo hoặc truyền dữ liệu con cho những lời gọi tiếp theo.
4. Kết hợp kết quả của các lời gọi con để tạo kết quả hiện tại.

Ví dụ, một hàm sắp xếp có thể chia mảng thành hai nửa, gọi đệ quy để sắp xếp từng nửa, rồi trộn hai kết quả. Nếu mỗi lần chia đều tạo hai mảng mới, phần sao chép phải được tính cùng chi phí trộn.

Gọi \(n\) là kích thước bài toán hiện tại. Ký hiệu:

- \(r(n)\): số lời gọi con được tạo ra.
- \(n_1,n_2,\ldots,n_{r(n)}\): kích thước các bài toán con.
- \(W(n)\): công việc cục bộ khác, như so sánh, tính toán hoặc kết hợp kết quả.
- \(C(n)\): chi phí tạo dữ liệu con, gồm sao chép, cấp phát và chuyển đổi dữ liệu nếu có.

Một mô hình tổng quát là:

\[
T(n)=W(n)+C(n)+\sum_{i=1}^{r(n)}T(n_i)
\]

Trường hợp cơ sở có thể viết \(T(n)=\Theta(1)\) khi \(n\) đủ nhỏ và không cần tạo dữ liệu con đáng kể.

Cần tránh đếm trùng. Nếu thao tác phân hoạch vừa đọc mảng vừa ghi hai mảng con, hãy xác định rõ chi phí nào đã nằm trong \(W(n)\), chi phí nào nằm trong \(C(n)\). Tổng của chúng phải phản ánh đúng số thao tác thực tế.

## 2. Sao chép, view và truyền tham chiếu

Có ba cách phổ biến để cung cấp dữ liệu cho lời gọi con.

**Sao chép dữ liệu:** tạo vùng lưu trữ mới rồi chép các phần tử cần thiết. Với \(k\) phần tử có kích thước cố định, thao tác thường tốn \(\Theta(k)\) thời gian và \(\Theta(k)\) bộ nhớ mới.

**Tạo view hoặc lát cắt chia sẻ:** tạo một mô tả gồm tham chiếu đến vùng dữ liệu gốc, offset, độ dài và có thể stride. Nếu metadata có kích thước cố định, việc tạo view thường là \(O(1)\). Lời gọi con đọc dữ liệu qua view mà không phải sao chép toàn bộ phần tử.

**Truyền tham chiếu cùng chỉ số biên:** truyền mảng gốc và các chỉ số như **left**, **right**. Lời gọi con tự xác định đoạn cần xử lý. Cách này thường chỉ thêm một số tham số có kích thước cố định, tránh cấp phát mảng con.

| Cách truyền dữ liệu con | Chi phí tạo mỗi lời gọi | Bộ nhớ mới | Điều cần chú ý |
|---|---:|---:|---|
| Bản sao \(k\) phần tử | \(\Theta(k)\) | \(\Theta(k)\) | Dữ liệu độc lập ở mức phần tử được sao chép |
| View trên vùng gốc | Thường \(O(1)\) | \(O(1)\) metadata | Chia sẻ thay đổi và phụ thuộc vòng đời dữ liệu gốc |
| Mảng gốc cùng chỉ số biên | Thường \(O(1)\) | \(O(1)\) tham số | Hàm con phải tôn trọng đúng miền chỉ số |
| Bản sao sâu đồ thị đối tượng | Phụ thuộc số đối tượng có thể tới được | Có thể rất lớn | Cần xử lý tham chiếu chung và chu trình |

Không thể suy ra ngữ nghĩa chỉ từ cú pháp. Ví dụ, Python **list[a:b]** tạo danh sách mới và sao chép các tham chiếu phần tử; NumPy basic slicing thường tạo view; Java **Arrays.copyOfRange** tạo mảng mới; Go slice chia sẻ backing array. Khi phân tích mã thực tế, hãy kiểm tra hợp đồng của API đang dùng.

## 3. Ví dụ: tìm kiếm nhị phân với mảng con được sao chép

Tìm kiếm nhị phân chỉ cần giữ một đoạn còn có thể chứa mục tiêu. Cài đặt đệ quy sau tạo một lát cắt mới ở mỗi lần gọi:

~~~python
def binary_search_copy(values, target):
    if len(values) == 0:
        return False

    mid = len(values) // 2
    if values[mid] == target:
        return True
    if target < values[mid]:
        return binary_search_copy(values[:mid], target)
    return binary_search_copy(values[mid + 1:], target)
~~~

Giả sử phép cắt danh sách sao chép các phần tử. Ở mỗi lời gọi với \(n\) phần tử:

- Tạo mảng con có tổng độ dài xấp xỉ \(n/2\), nên chi phí sao chép là \(\Theta(n)\).
- Chỉ có một lời gọi đệ quy tiếp theo với kích thước xấp xỉ \(n/2\).
- Các thao tác còn lại tốn \(O(1)\).

Truy hồi thời gian là:

\[
T(n)=T(n/2)+\Theta(n)
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=\Theta(n)+\Theta(n/2)+\Theta(n/4)+\cdots\\
&=\Theta\left(n\left(1+\frac12+\frac14+\cdots\right)\right)\\
&=\Theta(n)
\end{aligned}
\]

Vì tổng cấp số nhân bị chặn bởi một hằng số, tổng số phần tử được sao chép qua mọi lời gọi là \(\Theta(n)\).

Nếu thay vào đó truyền mảng gốc cùng chỉ số biên:

~~~python
def binary_search_range(values, target, left, right):
    if left >= right:
        return False

    mid = left + (right - left) // 2
    if values[mid] == target:
        return True
    if target < values[mid]:
        return binary_search_range(values, target, left, mid)
    return binary_search_range(values, target, mid + 1, right)
~~~

Mỗi lời gọi chỉ tính trung điểm và chọn một nửa đoạn, không tạo mảng mới. Truy hồi trở thành:

\[
T(n)=T(n/2)+\Theta(1)
\]

Do đó:

\[
T(n)=\Theta(\log n)
\]

Hai cài đặt thực hiện cùng chiến lược tìm kiếm, nhưng việc sao chép mảng con làm thay đổi thời gian từ \(\Theta(\log n)\) thành \(\Theta(n)\). Đây là ví dụ rõ ràng cho thấy không thể bỏ qua chi phí tạo dữ liệu con.

## 4. Ví dụ: Merge sort và chi phí tạo hai nửa

Một phiên bản Merge sort thường dùng phép cắt để tạo hai nửa:

~~~python
def merge_sort(values):
    if len(values) <= 1:
        return values

    mid = len(values) // 2
    left = merge_sort(values[:mid])
    right = merge_sort(values[mid:])
    return merge(left, right)
~~~

Giả sử mỗi phép cắt sao chép phần tử. Với một lời gọi có \(n\) phần tử:

- Tạo hai mảng con sao chép tổng cộng \(n\) phần tử: \(\Theta(n)\).
- Trộn hai kết quả thành mảng mới: \(\Theta(n)\).
- Có hai lời gọi con, mỗi lời gọi xử lý khoảng \(n/2\) phần tử.

Vì cả chi phí cắt và chi phí trộn đều tuyến tính, truy hồi là:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Theo định lý Master:

\[
T(n)=\Theta(n\log n)
\]

Trong trường hợp này, chi phí sao chép không làm thay đổi bậc tiệm cận so với chi phí trộn vốn đã là \(\Theta(n)\) ở mỗi mức. Tuy nhiên, nó làm tăng số lần cấp phát, lượng dữ liệu phải chuyển và hằng số thời gian thực tế.

Có thể tránh tạo hai mảng con bằng cách truyền chỉ số biên:

~~~python
def merge_sort_range(values, left, right, buffer):
    if right - left <= 1:
        return

    mid = left + (right - left) // 2
    merge_sort_range(values, left, mid, buffer)
    merge_sort_range(values, mid, right, buffer)
    merge_ranges(values, left, mid, right, buffer)
~~~

Cách này dùng chung mảng đầu vào và một bộ đệm phụ. Nó vẫn cần công việc trộn tuyến tính ở mỗi mức nên thời gian vẫn là \(\Theta(n\log n)\), nhưng tránh cấp phát các lát cắt ở từng lời gọi. Bộ đệm có thể được tái sử dụng, giúp kiểm soát bộ nhớ và giảm áp lực lên bộ cấp phát.

## 5. Ví dụ: Quicksort với các mảng phân hoạch mới

Một cách cài đặt Quicksort tạo danh sách mới cho các phần tử nhỏ hơn và lớn hơn pivot:

~~~python
def quicksort_copy(values):
    if len(values) <= 1:
        return values

    pivot = values[len(values) // 2]
    lower = [x for x in values if x < pivot]
    equal = [x for x in values if x == pivot]
    upper = [x for x in values if x > pivot]

    return quicksort_copy(lower) + equal + quicksort_copy(upper)
~~~

Giả sử việc phân hoạch và tạo các danh sách con cần \(\Theta(n)\) công việc ở mỗi lời gọi. Nếu hai nhánh có kích thước \(k\) và \(n-k-d\), trong đó \(d\) là số phần tử bằng pivot, ta có dạng:

\[
T(n)=T(k)+T(n-k-d)+\Theta(n)
\]

Nếu phân hoạch cân bằng, độ sâu cây đệ quy là \(O(\log n)\). Mỗi mức xử lý tổng cộng \(O(n)\) phần tử, nên:

\[
T(n)=\Theta(n\log n)
\]

Nếu pivot liên tục tạo ra một nhánh gần \(n-1\) phần tử và một nhánh rất nhỏ, truy hồi xấu nhất có dạng:

\[
T(n)=T(n-1)+\Theta(n)
\]

Khai triển cho:

\[
T(n)=\Theta(n+(n-1)+\cdots+1)=\Theta(n^2)
\]

Chi phí tạo các mảng con nằm trong phần \(\Theta(n)\) của mỗi lời gọi. Với Quicksort tại chỗ (*in-place*), thuật toán phân hoạch bằng cách hoán đổi phần tử trong mảng gốc và chỉ truyền chỉ số biên cho các lời gọi. Cách này tránh tạo các mảng con mới, dù thời gian phân hoạch vẫn tuyến tính ở mỗi lời gọi.

## 6. Tổng lượng sao chép trong cây đệ quy

Có thể nhìn chi phí sao chép trên cây đệ quy. Mỗi nút tương ứng với một lời gọi; kích thước bài toán tại nút \(v\) là \(n_v\). Nếu lời gọi đó sao chép \(C(n_v)\) dữ liệu, tổng lượng dữ liệu được sao chép trong toàn bộ quá trình là:

\[
C_{\text{total}}(n)=\sum_{v\in\text{cây đệ quy}}C(n_v)
\]

Nếu mỗi lời gọi sao chép một lượng tuyến tính theo kích thước của nó, \(C(n_v)=\Theta(n_v)\), ta cộng kích thước các nút trên toàn cây.

Với cây chia đôi cân bằng:

- Ở mức 0, tổng kích thước là \(n\).
- Ở mức 1, có hai bài toán con, mỗi bài toán cỡ \(n/2\), tổng vẫn là \(n\).
- Ở mức 2, có bốn bài toán cỡ \(n/4\), tổng vẫn là \(n\).
- Có khoảng \(\log_2 n\) mức.

Vì vậy:

\[
C_{\text{total}}(n)=\Theta(n\log n)
\]

Đây là lý do việc tạo bản sao tuyến tính ở mọi nút có thể tạo tổng lượng sao chép \(n\log n\), ngay cả khi mỗi phần tử chỉ xuất hiện trong một bản sao ở một mức cụ thể.

Không phải mọi cây đệ quy đều cân bằng. Với nhánh lệch, cần cộng kích thước thực tế ở từng mức hoặc giải truy hồi tương ứng. Chỉ đếm số lời gọi là chưa đủ; cần biết kích thước dữ liệu được tạo tại mỗi lời gọi.

## 7. Tổng lượng cấp phát khác với bộ nhớ đỉnh

Khi phân tích không gian, cần tách ít nhất ba đại lượng:

**Tổng lượng cấp phát hoặc sao chép:** tổng kích thước mọi vùng dữ liệu mới được tạo trong suốt quá trình chạy. Một thuật toán có thể cấp phát tổng cộng \(\Theta(n\log n)\) phần tử dù không giữ tất cả chúng cùng lúc.

**Bộ nhớ sống đồng thời hoặc bộ nhớ đỉnh:** tổng kích thước các vùng còn được tham chiếu tại một thời điểm. Đây là đại lượng quan trọng đối với giới hạn RAM và nguy cơ hết bộ nhớ.

**Ngăn xếp đệ quy:** mỗi lời gọi giữ một frame gồm tham số, biến cục bộ và thông tin quay về. Nếu độ sâu đệ quy là \(D(n)\) và mỗi frame dùng \(O(1)\) bộ nhớ, ngăn xếp dùng \(O(D(n))\).

Ví dụ, tìm kiếm nhị phân sao chép mảng con có thể tạo tổng lượng sao chép \(\Theta(n)\). Trong một cài đặt eager-copy thông thường, các mảng con trên đường gọi vẫn được giữ bởi frame cha khi lời gọi con đang chạy; tổng kích thước chúng cùng tồn tại tạo thành cấp số nhân \(n+n/2+n/4+\cdots=O(n)\). Ngăn xếp có \(O(\log n)\) frame. Vì vậy, bộ nhớ phụ đỉnh có thể là \(O(n)\), dù metadata của mỗi frame chỉ là \(O(1)\).

Với Merge sort dùng lát cắt, tổng lượng dữ liệu được sao chép qua các mức có thể là \(\Theta(n\log n)\), trong khi bộ nhớ sống đỉnh của một cài đặt thông thường vẫn có thể là \(O(n)\) phần tử cùng với \(O(\log n)\) frame. Cần xem thời điểm tạo và giải phóng mảng con, kết quả trái và phải, cũng như bộ đệm trộn để xác định chính xác.

Không nên lấy tổng lượng cấp phát làm bộ nhớ đỉnh, hoặc lấy độ sâu ngăn xếp làm toàn bộ bộ nhớ phụ. Chúng đo những khía cạnh khác nhau.

## 8. Sao chép tham chiếu, bản sao nông và bản sao sâu

Chi phí tạo dữ liệu con còn phụ thuộc vào loại phần tử.

**Mảng số nguyên hoặc phần tử có kích thước cố định:** sao chép \(k\) phần tử thường cần \(\Theta(k)\) thời gian và bộ nhớ.

**Mảng chứa tham chiếu:** tạo bản sao nông thường sao chép \(k\) tham chiếu. Các đối tượng được tham chiếu không nhất thiết được nhân bản, nên chi phí là \(\Theta(k)\) cho vùng chứa, còn dữ liệu đối tượng vẫn được chia sẻ.

**Bản sao sâu:** cần sao chép các đối tượng có thể truy cập từ các phần tử. Nếu đồ thị đối tượng có \(V\) đối tượng và \(E\) liên kết, một phép sao chép sâu có memoization phù hợp thường cần thời gian và bộ nhớ theo \(O(V+E)\). Nếu cấu trúc có tham chiếu dùng chung hoặc chu trình, cần theo dõi đối tượng đã sao chép để tránh nhân bản lặp hoặc đệ quy vô hạn.

Ví dụ, nếu mỗi lời gọi đệ quy sao chép sâu một cây đối tượng con, chi phí có thể phụ thuộc tổng kích thước cây con chứ không chỉ số phần tử ở mảng ngoài. Khi phân tích, hãy xác định “một phần tử” là số byte cố định, một tham chiếu hay một đồ thị đối tượng.

## 9. Chuỗi con cũng có thể phát sinh chi phí sao chép

Nhiều thuật toán xử lý chuỗi bằng cách chia thành tiền tố, hậu tố hoặc chuỗi con. Ví dụ:

~~~python
def recursive_count(text):
    if len(text) == 0:
        return 0
    return 1 + recursive_count(text[1:])
~~~

Nếu phép cắt chuỗi tạo chuỗi mới, mỗi lời gọi sao chép phần còn lại. Với chuỗi độ dài \(n\), tổng số ký tự được sao chép là:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2)
\]

Trong khi số lời gọi đệ quy chỉ là \(n+1\), và phần đếm mỗi lời gọi là \(O(1)\). Nếu bỏ qua chi phí tạo chuỗi con, ta có thể kết luận nhầm thời gian là \(O(n)\).

Có thể viết lại bằng chỉ số:

~~~python
def recursive_count_range(text, index):
    if index == len(text):
        return 0
    return 1 + recursive_count_range(text, index + 1)
~~~

Mỗi lời gọi chỉ tăng chỉ số, không tạo chuỗi mới. Thời gian là \(\Theta(n)\), ngăn xếp đệ quy là \(\Theta(n)\). Trong thực tế, vòng lặp có thể tránh cả chi phí ngăn xếp tuyến tính nếu ngôn ngữ không tối ưu đệ quy đuôi.

Ngữ nghĩa cắt chuỗi phụ thuộc ngôn ngữ và kiểu chuỗi. Một số API trả về view hoặc string view; một số API tạo đối tượng chuỗi mới. Phải xác minh hành vi trước khi đưa chi phí vào truy hồi.

## 10. Cách giảm chi phí tạo dữ liệu con

Có nhiều kỹ thuật tránh cấp phát và sao chép không cần thiết:

**Truyền chỉ số biên:** truyền mảng gốc cùng **left**, **right** thay vì tạo mảng con. Cách này đặc biệt hiệu quả với tìm kiếm nhị phân, phân hoạch và các thuật toán chia đoạn.

**Dùng view:** tạo mô tả vùng dữ liệu có offset và độ dài. Cách này giảm chi phí sao chép nhưng cần quản lý aliasing, khả năng sửa đổi và vòng đời vùng gốc.

**Dùng bộ đệm tái sử dụng:** cấp phát một vùng tạm đủ lớn và truyền vùng đó qua các lời gọi. Merge sort thường dùng một mảng phụ để trộn thay vì tạo nhiều mảng con.

**Xử lý tại chỗ:** hoán đổi hoặc dịch chuyển phần tử ngay trong mảng đầu vào khi đặc tả cho phép sửa dữ liệu. Quicksort tại chỗ là ví dụ.

**Dùng iterator hoặc range:** truyền một đối tượng mô tả cách duyệt dữ liệu, tránh tạo bản sao trung gian. Cần kiểm tra iterator có giữ tham chiếu hợp lệ đến dữ liệu nguồn hay không.

**Chia sẻ cấu trúc bất biến:** với persistent data structure, các nhánh có thể dùng chung phần không đổi và chỉ tạo nút mới ở vùng thay đổi. Chi phí phụ thuộc số nút mới thay vì kích thước toàn bộ cấu trúc.

**Tránh chuyển đổi lặp lại:** nếu dữ liệu con phải được chuẩn hóa, mã hóa hoặc giải mã, có thể tiền xử lý một lần hoặc truyền vùng đã chuẩn hóa thay vì lặp lại trong mọi lời gọi.

Các kỹ thuật này không miễn phí. View và iterator có thể truy cập kém cục bộ; cập nhật tại chỗ có thể phá hủy đầu vào; bộ đệm dùng chung cần quản lý chỉ số và tái sử dụng an toàn. Hãy chọn cách phù hợp với yêu cầu đúng đắn và workload.

## 11. Ảnh hưởng đến tính đúng đắn và vòng đời dữ liệu

Loại bỏ bản sao có thể cải thiện hiệu năng nhưng cũng thay đổi ngữ nghĩa chương trình.

Nếu hai lời gọi con dùng view chồng lấn và một lời gọi sửa dữ liệu, lời gọi còn lại có thể nhìn thấy thay đổi đó. Điều này có thể làm kết quả phụ thuộc thứ tự thực thi, đặc biệt khi các lời gọi được chạy song song.

Một view cũng không được tồn tại lâu hơn vùng dữ liệu gốc. Nếu mảng gốc bị giải phóng hoặc bộ đệm được tái sử dụng, view có thể trở thành tham chiếu không hợp lệ hoặc đọc dữ liệu đã bị ghi đè, tùy ngôn ngữ và cơ chế quản lý bộ nhớ.

Khi chuyển từ bản sao sang chia sẻ, cần kiểm tra:

- Các lời gọi con có chỉ đọc dữ liệu hay có ghi?
- Hai vùng dữ liệu con có chồng lấn không?
- Dữ liệu gốc có được sửa trong lúc lời gọi con đang chạy không?
- Vùng gốc có còn sống đến khi mọi lời gọi hoàn tất không?
- Có cần đồng bộ hóa nếu nhiều luồng cùng truy cập không?
- Kết quả có còn độc lập với thứ tự gọi và lịch chạy không?

Chia sẻ chỉ đọc trên dữ liệu bất biến thường dễ kiểm soát. Chia sẻ có ghi cần hợp đồng sở hữu và đồng bộ rõ ràng.

## 12. Quy trình lập truy hồi có tính chi phí sao chép

Khi phân tích một hàm đệ quy, hãy thực hiện lần lượt:

1. **Xác định kích thước \(n\):** số phần tử, số byte, độ dài chuỗi hoặc số nút mà lời gọi hiện tại xử lý.
2. **Liệt kê lời gọi con:** có bao nhiêu lời gọi và mỗi lời gọi nhận kích thước bao nhiêu?
3. **Kiểm tra cách truyền dữ liệu:** truyền tham chiếu, view, range hay bản sao?
4. **Đếm dữ liệu được tạo:** mỗi lời gọi sao chép bao nhiêu phần tử, byte hoặc đối tượng?
5. **Đếm công việc còn lại:** phân hoạch, so sánh, trộn, nối chuỗi hoặc tạo kết quả có chi phí bao nhiêu?
6. **Viết truy hồi:** cộng công việc cục bộ và chi phí dữ liệu con với chi phí của mọi lời gọi con.
7. **Giải truy hồi:** dùng khai triển, cây đệ quy hoặc định lý Master khi các điều kiện phù hợp.
8. **Phân tích bộ nhớ riêng:** tính độ sâu ngăn xếp, dữ liệu sống đồng thời, vùng tạm và tổng lượng cấp phát.
9. **Đối chiếu cài đặt:** xác minh API thực tế có sao chép hay chia sẻ, và dữ liệu được giữ đến thời điểm nào.

Một mẫu trình bày hữu ích là:

\[
T(n)=
\underbrace{W(n)}_{\text{công việc cục bộ}}
+
\underbrace{C(n)}_{\text{tạo dữ liệu con}}
+
\underbrace{\sum_i T(n_i)}_{\text{các lời gọi con}}
\]

Sau đó ghi riêng mô hình không gian:

\[
S_{\text{peak}}(n)
=
S_{\text{stack}}(n)
+
S_{\text{live data}}(n)
+
S_{\text{temporary}}(n)
\]

Đây là cách chia thành phần để phân tích; trong một cài đặt cụ thể, cần tránh cộng hai lần vùng dữ liệu đã được tính ở nhiều thành phần.

## 13. Những lỗi thường gặp

**Chỉ đếm số lời gọi đệ quy.** Hai thuật toán có cùng số lời gọi nhưng mỗi lời gọi có thể sao chép lượng dữ liệu rất khác nhau.

**Coi phép cắt mảng luôn là \(O(1)\).** Điều này chỉ đúng với view hoặc metadata; một số API tạo bản sao tỷ lệ với độ dài đoạn.

**Bỏ qua sao chép chuỗi con.** Một dòng lấy hậu tố hoặc tiền tố có thể tạo chuỗi mới trong mỗi lời gọi, khiến tổng chi phí tăng từ tuyến tính lên bậc hai.

**Nhầm tổng lượng cấp phát với bộ nhớ đỉnh.** Tổng cấp phát có thể là \(O(n\log n)\) trong khi bộ nhớ cùng tồn tại chỉ là \(O(n)\), hoặc ngược lại nếu các frame giữ nhiều mảng con.

**Nhầm độ sâu ngăn xếp với toàn bộ không gian phụ.** Ngăn xếp chỉ là một phần; các mảng con và kết quả trung gian cũng chiếm bộ nhớ.

**Cho rằng bản sao nông nhân bản toàn bộ đối tượng.** Bản sao nông thường chỉ tạo vùng chứa mới và chép tham chiếu; đối tượng con có thể vẫn dùng chung.

**Bỏ qua chi phí kết hợp kết quả.** Nối danh sách, ghép chuỗi hoặc tạo mảng kết quả cũng có thể sao chép dữ liệu.

**Chuyển sang view mà không kiểm tra aliasing.** Một lời gọi con có thể thay đổi dữ liệu gốc và ảnh hưởng các lời gọi khác.

**Đếm trùng công việc.** Nếu thao tác phân hoạch đã bao gồm việc ghi dữ liệu con, không cộng lại cùng lượng ghi đó trong một thành phần khác.

## 14. Tự kiểm tra

**Câu 1.** Một thuật toán tìm kiếm nhị phân tạo bản sao nửa mảng ở mỗi lời gọi. Truy hồi thời gian có dạng gì và kết quả là bao nhiêu?

**Gợi ý:** \(T(n)=T(n/2)+\Theta(n)\). Tổng sao chép là \(n/2+n/4+\cdots=\Theta(n)\), nên \(T(n)=\Theta(n)\).

**Câu 2.** Nếu tìm kiếm nhị phân truyền mảng gốc cùng chỉ số biên, truy hồi thay đổi thế nào?

**Gợi ý:** \(T(n)=T(n/2)+\Theta(1)\), nên thời gian là \(\Theta(\log n)\).

**Câu 3.** Merge sort tạo hai lát cắt sao chép ở mỗi lời gọi. Vì sao thời gian vẫn là \(\Theta(n\log n)\)?

**Gợi ý:** Mỗi lời gọi sao chép tổng \(n\) phần tử và trộn \(n\) phần tử, nên truy hồi là \(2T(n/2)+\Theta(n)\).

**Câu 4.** Tổng lượng dữ liệu được sao chép trong Merge sort có thể là bao nhiêu nếu mỗi mức sao chép tổng cộng \(\Theta(n)\)?

**Gợi ý:** Có \(\Theta(\log n)\) mức, nên tổng lượng sao chép là \(\Theta(n\log n)\).

**Câu 5.** Vì sao tổng lượng cấp phát \(\Theta(n\log n)\) không nhất thiết đồng nghĩa bộ nhớ đỉnh \(\Theta(n\log n)\)?

**Gợi ý:** Các vùng dữ liệu có thể được giải phóng sau khi dùng. Bộ nhớ đỉnh chỉ tính những vùng cùng tồn tại tại một thời điểm.

**Câu 6.** Một hàm đệ quy xử lý chuỗi bằng **text[1:]**, với mỗi lần cắt tạo chuỗi mới. Tổng số ký tự được sao chép có bậc nào?

**Gợi ý:** \((n-1)+(n-2)+\cdots+1=\Theta(n^2)\).

**Câu 7.** Khi thay bản sao bằng view, những vấn đề đúng đắn nào cần kiểm tra?

**Gợi ý:** Aliasing, ghi qua view, vùng dữ liệu chồng lấn, vòng đời vùng gốc và truy cập đồng thời.

