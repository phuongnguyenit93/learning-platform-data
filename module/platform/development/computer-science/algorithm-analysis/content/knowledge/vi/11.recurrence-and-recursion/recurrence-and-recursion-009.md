# Chi phí sao chép và tạo dữ liệu con trong mỗi lời gọi

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Đệ quy và truy hồi**. Khi một hàm đệ quy chia bài toán thành các bài toán con, nó có thể chỉ truyền chỉ số hoặc tham chiếu đến dữ liệu ban đầu; cũng có thể tạo mảng mới, sao chép chuỗi, dựng danh sách con hoặc tuần tự hóa dữ liệu cho từng lời gọi. Hai cách tổ chức có thể tạo ra cùng một cây lời gọi nhưng khác nhau đáng kể về thời gian, lượng cấp phát và bộ nhớ cực đại.

Muốn phân tích đúng, cần tính cả chi phí **tạo dữ liệu con** trong mỗi lời gọi. Số lời gọi đệ quy không đủ để suy ra thời gian. Một lời gọi có thể chỉ làm công việc hằng số, hoặc có thể sao chép một phần lớn dữ liệu trước khi gọi tiếp.

## 1. Một lời gọi đệ quy có nhiều loại chi phí

Xét một hàm nhận đầu vào kích thước n và gọi đệ quy trên các phần dữ liệu con. Chi phí tại một lời gọi có thể gồm:

- Kiểm tra điều kiện dừng và tính toán một số biến.
- Xác định ranh giới các bài toán con.
- Tạo các đối tượng hoặc vùng nhớ mới.
- Sao chép phần tử từ dữ liệu cha sang dữ liệu con.
- Chuyển đổi định dạng, lọc hoặc chuẩn hóa dữ liệu.
- Gọi các hàm con và kết hợp kết quả.

Ta gọi \(C(n)\) là chi phí không đệ quy của một lời gọi kích thước n. Nếu lời gọi tạo k bài toán con có kích thước \(n_1,n_2,\ldots,n_k\), hệ thức thời gian tổng quát là:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+C(n)
\]

Trong đó \(C(n)\) phải tính toàn bộ công việc tại lời gọi hiện tại, bao gồm cả chi phí tạo và sao chép dữ liệu con.

Nếu mỗi phần tử được sao chép tốn thời gian hằng số và tổng cộng có m(n) phần tử được sao chép, phần chi phí sao chép là \(\Theta(m(n))\). Nếu tạo một cấu trúc n phần tử cần khởi tạo từng phần tử, chi phí tạo cũng thường là \(\Theta(n)\).

Không được tự động coi việc tạo một mảng n phần tử là \(O(1)\). Cần xác định thao tác thực tế: cấp phát vùng nhớ, khởi tạo các ô, sao chép dữ liệu hay chỉ tạo một đối tượng mô tả một đoạn dữ liệu.

### 1.1. Kích thước bài toán con và kích thước dữ liệu con

Hai khái niệm này liên quan nhưng không luôn giống nhau.

- **Kích thước bài toán con** đo lượng công việc mà lời gọi con phải giải quyết.
- **Kích thước dữ liệu con** đo lượng dữ liệu được tạo, sao chép hoặc giữ để lời gọi con sử dụng.

Ví dụ, một bài toán con có thể chỉ cần xử lý đoạn từ chỉ số l đến r trong mảng gốc. Kích thước bài toán là \(r-l+1\), nhưng nếu truyền hai chỉ số l và r thì dữ liệu mới được tạo chỉ gồm một số biến hằng số. Nếu tạo một mảng mới chứa toàn bộ đoạn đó, số phần tử được sao chép lại tỷ lệ với \(r-l+1\).

Do đó, cùng một kích thước bài toán con có thể đi kèm chi phí truyền dữ liệu khác nhau tùy cách cài đặt.

### 1.2. Tách rõ các đại lượng cần theo dõi

Khi phân tích một thuật toán đệ quy có cấp phát, nên phân biệt:

| Đại lượng | Câu hỏi |
|---|---|
| Số lời gọi | Hàm được gọi tổng cộng bao nhiêu lần? |
| Chi phí xử lý tại mỗi nút | Mỗi lời gọi thực hiện bao nhiêu thao tác ngoài lời gọi con? |
| Tổng phần tử được sao chép | Cộng trên toàn bộ cây đệ quy, bao nhiêu phần tử bị sao chép? |
| Tổng byte cấp phát | Trong cả lần chạy đã yêu cầu cấp phát bao nhiêu byte? |
| Peak live space | Tại thời điểm cao nhất có bao nhiêu byte còn sống đồng thời? |
| Độ sâu ngăn xếp | Có bao nhiêu khung lời gọi cùng hoạt động trên một đường đệ quy? |

Các đại lượng này có thể có bậc tiệm cận khác nhau. Ví dụ, một thuật toán có \(\Theta(n)\) lời gọi lá, \(\Theta(n\log n)\) tổng số phần tử được sao chép, và chỉ cần \(O(n)\) bộ nhớ phụ cực đại trong cách thực thi tuần tự.

## 2. Truyền đoạn dữ liệu bằng chỉ số và sao chép thành mảng mới

Xét bài toán tính tổng các phần tử của mảng A. Ta chia mảng thành hai nửa rồi tính tổng từng nửa.

### 2.1. Cách truyền chỉ số

~~~text
SUM-RANGE(A, left, right):
    if left == right:
        return A[left]

    mid = floor((left + right) / 2)
    x = SUM-RANGE(A, left, mid)
    y = SUM-RANGE(A, mid + 1, right)
    return x + y
~~~

Mỗi lời gọi con nhận tham chiếu đến cùng mảng A và hai chỉ số xác định đoạn cần xử lý. Việc tạo hai lời gọi chỉ cần truyền một số giá trị hằng số; không có mảng con mới.

Với n là lũy thừa của hai, truy hồi thời gian có dạng:

\[
T(n)=2T(n/2)+\Theta(1)
\]

Có n lá, mỗi lá xử lý một phần tử và tổng số nút của cây đệ quy là \(2n-1\). Do đó:

\[
T(n)=\Theta(n)
\]

Độ sâu đệ quy là \(\Theta(\log n)\). Nếu mỗi khung lời gọi chỉ lưu một số biến và tham chiếu, bộ nhớ ngăn xếp là \(O(\log n)\), chưa tính mảng đầu vào A.

### 2.2. Cách tạo bản sao cho từng nửa

Ta có thể viết một phiên bản khác: tạo hai mảng mới, sao chép dữ liệu vào từng mảng rồi truyền chúng cho lời gọi con.

~~~text
SUM-COPIED(A):
    if length(A) == 1:
        return A[0]

    mid = floor(length(A) / 2)
    leftArray = copy A[0 .. mid - 1]
    rightArray = copy A[mid .. end]

    x = SUM-COPIED(leftArray)
    y = SUM-COPIED(rightArray)
    return x + y
~~~

Mỗi lời gọi kích thước n sao chép tổng cộng n phần tử: nửa trái có khoảng n/2 phần tử và nửa phải có khoảng n/2 phần tử. Chi phí cục bộ vì vậy là \(\Theta(n)\).

Truy hồi trở thành:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Theo định lý Master hoặc cây đệ quy, ta có:

\[
T(n)=\Theta(n\log n)
\]

Sự khác biệt đến từ việc cùng một phần tử được sao chép ở nhiều mức. Ở mức gốc có n phần tử được sao chép. Ở mức kế tiếp, hai lời gọi con sao chép tổng cộng vẫn khoảng n phần tử. Điều đó tiếp tục ở mỗi mức cho đến khi kích thước bài toán con bằng một.

Có \(\Theta(\log n)\) mức, mỗi mức có tổng lượng sao chép \(\Theta(n)\), nên tổng là \(\Theta(n\log n)\).

### 2.3. Hai cách có cùng cây lời gọi nhưng khác chi phí

| Đặc điểm | Truyền chỉ số/tham chiếu | Tạo bản sao mỗi lời gọi |
|---|---|---|
| Dữ liệu đầu vào con | Đoạn trong mảng gốc | Mảng mới chứa dữ liệu con |
| Chi phí tạo dữ liệu con | \(O(1)\) cho vài chỉ số/tham chiếu | \(\Theta(n)\) phần tử ở lời gọi kích thước n |
| Truy hồi thời gian | \(2T(n/2)+\Theta(1)\) | \(2T(n/2)+\Theta(n)\) |
| Tổng thời gian | \(\Theta(n)\) | \(\Theta(n\log n)\) |
| Dữ liệu gốc | Được chia sẻ | Bị sao chép qua các mức |

Bảng giả định thao tác truy cập phần tử và truyền tham chiếu có chi phí hằng số, phần tử có kích thước cố định và các bản sao được tạo bằng cách sao chép từng phần tử.

## 3. Cộng chi phí sao chép bằng cây đệ quy

Một cây đệ quy giúp nhìn thấy tổng chi phí tạo dữ liệu con trên tất cả lời gọi.

Với truy hồi:

\[
T(n)=2T(n/2)+cn
\]

trong đó cn là chi phí sao chép tại một lời gọi kích thước n:

- Mức 0 có một lời gọi, sao chép cn phần tử.
- Mức 1 có hai lời gọi kích thước n/2, tổng chi phí là \(2c(n/2)=cn\).
- Mức 2 có bốn lời gọi kích thước n/4, tổng chi phí là \(4c(n/4)=cn\).
- Mỗi mức tiếp tục có tổng chi phí cn.

Sau khoảng \(\log_2 n\) mức mới đến các bài toán cơ sở. Tổng chi phí sao chép là:

\[
cn\log_2 n=\Theta(n\log n)
\]

Chi phí tại các lá thường là \(\Theta(n)\) nếu mỗi lá thực hiện công việc hằng số và có n lá. Số hạng này nhỏ hơn tổng chi phí các mức sao chép, nên kết quả vẫn là \(\Theta(n\log n)\).

### 3.1. Công thức tổng quát cho một mức

Nếu tại mức j có \(2^j\) lời gọi, mỗi lời gọi xử lý khoảng \(n/2^j\) phần tử và sao chép toàn bộ dữ liệu của nó, tổng số phần tử được sao chép ở mức đó là:

\[
2^j\cdot\frac{n}{2^j}=n
\]

Đây là lý do chi phí mỗi mức không giảm dù từng lời gọi nhỏ dần: số lời gọi tăng đúng bù cho kích thước mỗi lời gọi giảm.

### 3.2. Khi chi phí sao chép không tỷ lệ với n

Không phải lúc nào mỗi lời gọi cũng sao chép toàn bộ dữ liệu con. Nếu tại lời gọi kích thước n chỉ tạo một bản sao có kích thước \(n^\alpha\), với \(\alpha\) là hằng số dương, truy hồi có thể là:

\[
T(n)=aT(n/b)+\Theta(n^\alpha)
\]

Kết quả phụ thuộc vào số bài toán con a, hệ số thu nhỏ b và số mũ \(\alpha\). Ta cần giải truy hồi với đúng chi phí cục bộ, không thể mặc định mọi lần tạo dữ liệu con đều có chi phí \(\Theta(n)\).

Nếu dữ liệu con có kích thước khác nhau, dùng dạng tổng quát:

\[
T(n)=\sum_i T(n_i)+C_{\mathrm{create}}(n)+C_{\mathrm{other}}(n)
\]

Trong đó \(C_{\mathrm{create}}\) có thể bao gồm cấp phát, sao chép, lọc và chuyển đổi dữ liệu.

## 4. Ví dụ: merge sort và các mảng tạm

Merge sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai kết quả đã sắp xếp.

Một cách cài đặt có thể tạo hai mảng con ở mỗi lời gọi, rồi tạo thêm mảng kết quả khi trộn. Nếu mỗi lời gọi sao chép tổng cộng \(\Theta(n)\) phần tử vào hai mảng con và phần trộn cũng cần \(\Theta(n)\), ta có:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Do đó:

\[
T(n)=\Theta(n\log n)
\]

Nếu ở mỗi lời gọi ta tạo riêng hai mảng con và giữ chúng cho đến khi lời gọi con hoàn thành, các lần cấp phát xảy ra ở nhiều mức. Tổng dung lượng được yêu cầu cấp phát qua cả lần chạy có thể là \(\Theta(n\log n)\) phần tử cho riêng các bản sao con, vì mỗi mức tạo tổng cộng \(\Theta(n)\) phần tử.

Nếu còn tạo một mảng kết quả riêng ở mỗi nút, cần cộng thêm dung lượng của các mảng đó. Tổng dung lượng cấp phát vẫn có thể là \(\Theta(n\log n)\), dù chi tiết số lần và kích thước cấp phát phụ thuộc cài đặt.

### 4.1. Tối ưu bằng vùng đệm dùng chung

Một cách triển khai khác dùng một mảng phụ kích thước n và truyền chỉ số đoạn. Mỗi lời gọi làm việc trên một đoạn của mảng gốc; quá trình trộn ghi vào vùng tương ứng trong mảng phụ.

Khi đó, không cần tạo hai mảng con mới ở mỗi nút đệ quy. Mảng phụ được cấp phát một lần và tái sử dụng. Thời gian vẫn là:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n)
\]

nhưng tổng lượng cấp phát dữ liệu phụ giảm từ nhiều mảng theo từng lời gọi xuống một vùng phụ kích thước \(\Theta(n)\), cộng các cấu trúc nhỏ.

Đây là ví dụ quan trọng: giảm cấp phát và sao chép không nhất thiết thay đổi bậc thời gian của thuật toán nếu chi phí trộn vốn đã là \(\Theta(n)\) ở mỗi mức. Tuy nhiên, nó có thể giảm hằng số, áp lực allocator, GC và bộ nhớ tạm.

### 4.2. Đừng cộng trùng phần tử được chuyển trong một thao tác

Khi phân tích merge sort, hãy xác định chính xác phần nào là:

- Sao chép để tạo hai mảng con.
- Đọc phần tử từ hai nửa.
- Ghi phần tử vào mảng kết quả.
- Sao chép kết quả trở lại mảng gốc.

Một phần tử có thể được đọc và ghi nhiều lần trong một lượt trộn, nhưng số thao tác đó vẫn có thể là hằng số trên mỗi mức. Nếu đếm tổng số byte, phải cộng các lượt đọc/ghi theo mô hình cần đo; nếu đếm thời gian RAM, cần tính số thao tác phần tử; nếu đếm allocation, chỉ tính các yêu cầu cấp phát mới. Không nên gộp tất cả thành một số đo không rõ nghĩa.

## 5. Ví dụ: quicksort và chi phí tạo lát cắt

Quicksort phân hoạch dãy quanh pivot rồi đệ quy trên hai phía. Có hai phong cách cài đặt thường gặp.

### 5.1. Truyền chỉ số đoạn

~~~text
QUICKSORT(A, left, right):
    if left >= right:
        return

    p = partition_in_place(A, left, right)
    QUICKSORT(A, left, p - 1)
    QUICKSORT(A, p + 1, right)
~~~

Cách này truyền mảng gốc cùng hai chỉ số. Nếu partition thực hiện tại chỗ, không cần tạo hai mảng mới cho hai phía. Chi phí phụ của một lời gọi kích thước n là \(\Theta(n)\) để phân hoạch, không tính lời gọi con.

Với phân hoạch cân bằng:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n)
\]

Với phân hoạch lệch tối đa:

\[
T(n)=T(n-1)+\Theta(n)
=\Theta(n^2)
\]

Không gian phụ ngoài mảng gốc chủ yếu là ngăn xếp đệ quy: \(O(\log n)\) nếu phân hoạch cân bằng và \(O(n)\) trong trường hợp lệch sâu, với cài đặt đệ quy thông thường.

### 5.2. Tạo hai lát cắt mới

Một cách viết ngắn gọn trong một số ngôn ngữ là tạo hai lát cắt hoặc mảng con trước khi gọi đệ quy:

~~~text
QUICKSORT-COPIED(A):
    if length(A) <= 1:
        return A

    pivot = choosePivot(A)
    leftPart = elements smaller than pivot
    rightPart = elements greater than or equal to pivot

    leftSorted = QUICKSORT-COPIED(copy(leftPart))
    rightSorted = QUICKSORT-COPIED(copy(rightPart))

    return concatenate(leftSorted, pivot, rightSorted)
~~~

Nếu mỗi lời gọi tạo bản sao chứa tổng cộng \(\Theta(n)\) phần tử và việc phân hoạch, nối kết quả cũng tốn \(\Theta(n)\), truy hồi thời gian cân bằng vẫn có dạng:

\[
T(n)=2T(n/2)+\Theta(n)
\]

nên thời gian là \(\Theta(n\log n)\). Nhưng các bản sao làm tăng tổng byte cấp phát và có thể tăng peak live space.

Trong trường hợp xấu nhất, nếu một phía có n - 1 phần tử, truy hồi có thể là:

\[
T(n)=T(n-1)+\Theta(n)
=\Theta(n^2)
\]

Cách tạo lát cắt còn cấp phát và sao chép tổng cộng:

\[
n+(n-1)+(n-2)+\cdots+1=\Theta(n^2)
\]

phần tử trong đường đệ quy lệch. Với phân hoạch cân bằng, tổng lượng sao chép theo các mức thường là \(\Theta(n\log n)\).

## 6. Tổng lượng cấp phát và peak live space trong đệ quy

Tổng lượng cấp phát và peak live space là hai đại lượng khác nhau ngay cả khi cùng một thuật toán đệ quy.

Gọi \(A(n)\) là tổng số byte được yêu cầu cấp phát trong suốt quá trình xử lý bài toán kích thước n. Nếu lời gọi hiện tại cấp phát \(B(n)\) byte cho dữ liệu con, còn các lời gọi con tạo thêm cấp phát, ta có:

\[
A(n)=B(n)+\sum_i A(n_i)
\]

Đây là truy hồi cho tổng lượng cấp phát tích lũy. Các vùng đã được giải phóng vẫn được tính trong A(n), vì yêu cầu cấp phát đã xảy ra.

Để tính peak live space, phải xét thời điểm tồn tại đồng thời. Gọi \(S(n)\) là bộ nhớ phụ cực đại của lời gọi kích thước n. Công thức phụ thuộc thứ tự gọi con và thời gian sống của các bản sao.

### 6.1. Gọi đệ quy tuần tự và giải phóng dữ liệu con

Giả sử lời gọi kích thước n tạo hai bản sao, mỗi bản sao có kích thước khoảng n/2. Lời gọi giữ cả hai bản sao trong lúc xử lý con thứ nhất, sau đó giải phóng bản sao thứ nhất rồi xử lý con thứ hai. Khi đó, trong lúc xử lý con thứ nhất, bộ nhớ có thể gồm bản sao thứ hai đang chờ và bộ nhớ cực đại của lời gọi con thứ nhất.

Một mô hình cận trên là:

\[
S(n)\leq cn+S(n/2)
\]

với cn bao gồm hai bản sao con và dữ liệu cục bộ. Khai triển:

\[
S(n)\leq cn+c\frac n2+c\frac n4+\cdots=O(n)
\]

Vì vậy, dù tổng lượng cấp phát trên toàn cây là \(\Theta(n\log n)\), peak live space của cách thực thi tuần tự có thể chỉ là \(O(n)\).

Cận này giả định các dữ liệu con không còn cần thiết được giải phóng hoặc không còn tham chiếu trước khi tiếp tục sâu hơn, và mỗi mức chỉ giữ một lượng dữ liệu đang chờ có kích thước tỷ lệ với bài toán cha.

### 6.2. Giữ tất cả dữ liệu con đến cuối

Nếu chương trình lưu mọi bản sao vào một cấu trúc toàn cục hoặc giữ lại kết quả trung gian của tất cả lời gọi, những vùng nhớ từ các nhánh đã hoàn thành vẫn còn sống. Khi đó peak live space có thể tiến gần tổng lượng cấp phát:

\[
S_{\mathrm{peak}}(n)=\Theta(n\log n)
\]

trong ví dụ cân bằng có tổng lượng bản sao \(\Theta(n\log n)\).

Không phải mọi chương trình đều có hành vi này. Phải xem tham chiếu nào còn được giữ và thời điểm giải phóng thực tế.

### 6.3. Thực thi song song các lời gọi con

Nếu hai lời gọi con chạy đồng thời, bộ nhớ cực đại có thể là tổng bộ nhớ cực đại của cả hai nhánh, cộng dữ liệu cục bộ của cha:

\[
S_{\mathrm{parallel}}(n)
\leq B(n)+S(n_1)+S(n_2)
\]

Với nhiều mức song song, số tác vụ đang hoạt động và dữ liệu riêng của mỗi tác vụ có thể làm peak tăng. Một bộ lập lịch giới hạn số tác vụ đồng thời hoặc dùng chung vùng đệm có thể giảm mức tăng này.

Vì vậy, khi phân tích đệ quy song song, không thể dùng trực tiếp công thức peak của thực thi tuần tự. Cần tính tổng vùng nhớ của các nhánh thực sự chồng lấn về thời gian.

## 7. Tạo đối tượng con không nhất thiết là sao chép toàn bộ

Một lời gọi đệ quy có thể tạo dữ liệu con theo nhiều cách:

1. **Bản sao sâu (deep copy):** tạo đối tượng mới và sao chép cả phần dữ liệu bên trong theo quy tắc của cấu trúc.
2. **Bản sao nông (shallow copy):** tạo vỏ đối tượng mới nhưng một số trường vẫn tham chiếu dữ liệu cũ.
3. **View hoặc slice không sao chép:** tạo mô tả một đoạn dữ liệu bằng con trỏ, chỉ số và độ dài.
4. **Chia sẻ bất biến:** các lời gọi con cùng đọc một cấu trúc không bị thay đổi.
5. **Copy-on-write:** chia sẻ ban đầu, chỉ sao chép khi có thao tác ghi cần tách dữ liệu.

Các cách này có chi phí thời gian và bộ nhớ khác nhau.

### 7.1. View không có nghĩa là không tốn bộ nhớ

Một view thường chỉ cần một số tham chiếu và chỉ số, nên chi phí tạo có thể là \(O(1)\). Tuy nhiên, view có thể giữ tham chiếu đến toàn bộ mảng gốc. Nếu chỉ cần một đoạn nhỏ nhưng view giữ cả vùng dữ liệu lớn không thể giải phóng, bộ nhớ sống có thể vẫn lớn.

Một view cũng phải bảo đảm vùng dữ liệu gốc còn hợp lệ trong suốt thời gian sử dụng. Nếu dữ liệu gốc bị giải phóng hoặc thay đổi không an toàn, view có thể trở thành tham chiếu lỗi hoặc cho kết quả sai.

### 7.2. Bản sao nông và bản sao sâu

Giả sử một danh sách có n phần tử, mỗi phần tử lại tham chiếu đến một đối tượng lớn. Bản sao nông có thể chỉ sao chép n tham chiếu, tốn \(\Theta(n)\) thao tác và dung lượng tham chiếu mới, nhưng không nhân đôi toàn bộ đối tượng lớn.

Bản sao sâu có thể phải duyệt và sao chép toàn bộ đồ thị đối tượng có thể truy cập. Chi phí phụ thuộc tổng số nút và cạnh trong đồ thị đối tượng, có thể lớn hơn nhiều so với n.

Khi phân tích, hãy xác định chính xác ý nghĩa của thao tác copy trong ngôn ngữ hoặc thư viện đang dùng.

## 8. Tạo dữ liệu con có thể làm tăng số lượng đối tượng

Không phải chi phí nào cũng được đo bằng số phần tử của mảng. Một lời gọi có thể tạo nhiều đối tượng nhỏ.

Ví dụ, một hàm đệ quy xử lý cây có thể tạo danh sách con mới cho mỗi nút:

~~~text
VISIT(node):
    if node is null:
        return

    leftItems = makeChildList(node.left)
    rightItems = makeChildList(node.right)

    VISIT(leftItems)
    VISIT(rightItems)
~~~

Nếu mỗi nút chỉ có số con bị chặn bởi hằng số và danh sách con chỉ chứa tham chiếu, tổng số đối tượng có thể là \(O(n)\) với n nút. Nhưng nếu mỗi lời gọi duyệt lại và sao chép toàn bộ cây con, một nút có thể bị sao chép ở nhiều tổ tiên.

Với cây cân bằng, tổng kích thước các cây con được sao chép ở mỗi mức có thể là \(\Theta(n)\), và có \(\Theta(\log n)\) mức, dẫn đến \(\Theta(n\log n)\) dữ liệu được sao chép. Với cây lệch, tổng kích thước cây con có thể là:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Đây là một nguyên nhân phổ biến khiến thuật toán trên cây có vẻ tuyến tính theo số nút nhưng lại chạy chậm hơn do liên tục tạo bản sao của cây con.

### 8.1. Dùng tham chiếu đến nút thay vì dựng lại cây con

Nếu cấu trúc cây bất biến hoặc thuật toán chỉ cần đọc, có thể truyền tham chiếu đến nút gốc của cây con. Mỗi lời gọi chỉ cần nhận một tham chiếu và truy cập các nút con khi cần.

Cách này tránh sao chép lại toàn bộ cây con. Nếu mỗi nút được thăm đúng một lần và công việc trên mỗi nút là hằng số, thời gian có thể là \(\Theta(n)\).

Nếu thuật toán cần sửa đổi cấu trúc, cần xác định quyền sở hữu và cách chia sẻ. Có thể dùng cấu trúc bất biến, bản sao khi ghi hoặc thao tác tại chỗ tùy yêu cầu. Tối ưu sao chép không được làm thay đổi ngữ nghĩa của dữ liệu.

## 9. Phân tích truy hồi khi mỗi lời gọi tạo dữ liệu con

Một quy trình hữu ích là viết riêng các truy hồi cho thời gian và lượng cấp phát.

Gọi:

- \(T(n)\): tổng thời gian.
- \(A(n)\): tổng byte cấp phát tích lũy.
- \(S(n)\): peak live space.
- \(n_i\): kích thước bài toán con thứ i.
- \(C(n)\): thời gian cục bộ, gồm tạo và sao chép.
- \(B(n)\): số byte yêu cầu cấp phát tại lời gọi hiện tại.

Khi đó:

\[
T(n)=\sum_iT(n_i)+C(n)
\]

\[
A(n)=B(n)+\sum_iA(n_i)
\]

Còn \(S(n)\) không thể luôn được tính bằng cách cộng S của tất cả lời gọi con. Nó phụ thuộc các lời gọi con chạy tuần tự hay song song, vùng nhớ nào còn sống trong khi gọi con, và dữ liệu nào được giải phóng.

### 9.1. Trường hợp chia đôi thành hai nửa

Nếu mỗi lời gọi sao chép tổng cộng n phần tử để tạo hai bài toán con:

\[
T(n)=2T(n/2)+\Theta(n)
\]

\[
A(n)=2A(n/2)+\Theta(n)
\]

Với điều kiện cơ sở có chi phí hằng số, cả hai truy hồi có nghiệm:

\[
T(n)=\Theta(n\log n)
\]

\[
A(n)=\Theta(n\log n)
\]

Kết quả A đo tổng số phần tử hoặc byte được cấp phát qua các mức, không phải số byte cần giữ cùng lúc.

### 9.2. Trường hợp chỉ có một nhánh đệ quy

Nếu mỗi lời gọi tạo một bản sao kích thước n/2 rồi chỉ gọi đệ quy trên bản sao đó:

\[
T(n)=T(n/2)+\Theta(n)
\]

Tổng chi phí là:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n)
\]

Vì vậy:

\[
T(n)=\Theta(n)
\]

Tổng lượng dữ liệu được sao chép cũng là \(\Theta(n)\). Độ sâu lời gọi là \(\Theta(\log n)\). Nếu mỗi lời gọi giữ một bản sao của bài toán con cho đến khi lời gọi con kết thúc, peak có thể là tổng hình học \(n/2+n/4+\cdots=O(n)\), cộng các biến và dữ liệu gốc.

## 10. Một số dạng truy hồi thường gặp

Bảng sau cho thấy cách chi phí cục bộ ảnh hưởng kết quả. Giả sử n là lũy thừa của b và các lời gọi con có kích thước cân bằng.

| Truy hồi | Chi phí cục bộ | Kết quả tiệm cận |
|---|---|---|
| \(T(n)=2T(n/2)+\Theta(1)\) | Tạo vài tham chiếu/chỉ số | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+\Theta(n)\) | Sao chép tổng n phần tử mỗi nút | \(\Theta(n\log n)\) |
| \(T(n)=T(n/2)+\Theta(n)\) | Một bản sao giảm một nửa | \(\Theta(n)\) |
| \(T(n)=T(n-1)+\Theta(n)\) | Sao chép gần toàn bộ phần còn lại | \(\Theta(n^2)\) |
| \(T(n)=3T(n/2)+\Theta(n)\) | Ba bài toán con cỡ n/2 | \(\Theta(n^{\log_2 3})\) |

Kết quả của từng hàng giả định các thao tác cơ sở và phép chia kích thước như đã nêu. Nếu việc tạo dữ liệu con có chi phí khác, phải thay số hạng cục bộ tương ứng.

### 10.1. Tạo dữ liệu con và định lý Master

Với truy hồi chuẩn:

\[
T(n)=aT(n/b)+f(n)
\]

ta so sánh \(f(n)\) với \(n^{\log_b a}\). Phần \(f(n)\) là toàn bộ chi phí cục bộ, không chỉ phép tính số học trước lời gọi con.

Nếu mỗi lời gọi tạo bản sao kích thước n, thì \(f(n)\) có thể là \(\Theta(n)\). Nếu chỉ truyền một view và tính ranh giới, \(f(n)\) có thể là \(\Theta(1)\). Chỉ một thay đổi này đã có thể làm kết quả từ \(\Theta(n)\) thành \(\Theta(n\log n)\) trong truy hồi hai nhánh chia đôi.

### 10.2. Kích thước con không cân bằng

Nếu kích thước các bài toán con là \(n_1,n_2,\ldots,n_k\), không nên ép chúng thành \(n/b\) khi chúng không cân bằng. Viết:

\[
T(n)=\sum_{i=1}^{k}T(n_i)+C(n)
\]

sau đó dùng cây đệ quy, phép thế hoặc một định lý phù hợp. Chi phí sao chép cũng phải tính theo kích thước thật của từng dữ liệu con.

## 11. Ngôn ngữ lập trình có thể thay đổi chi phí tạo dữ liệu

Cú pháp nhìn giống nhau không bảo đảm chi phí giống nhau giữa các ngôn ngữ hoặc thư viện.

Một biểu thức tạo lát cắt có thể:

- Tạo một view chỉ lưu tham chiếu, độ lệch và độ dài.
- Tạo một mảng mới và sao chép phần tử.
- Tạo một đối tượng mới nhưng chia sẻ vùng dữ liệu nền.
- Dùng copy-on-write và chỉ sao chép khi có ghi.

Tương tự, nối chuỗi trong vòng đệ quy có thể tạo chuỗi mới mỗi lần. Nếu chuỗi bất biến, việc nối hai chuỗi có thể phải sao chép nội dung của cả hai. Một chuỗi đệ quy liên tục nối tiền tố có thể tạo tổng lượng sao chép bậc hai.

### 11.1. Ví dụ nối chuỗi lặp

~~~text
BUILD(n):
    if n == 0:
        return ""

    prefix = BUILD(n - 1)
    return prefix + oneCharacter
~~~

Giả sử chuỗi là bất biến và phép nối tạo chuỗi mới bằng cách sao chép toàn bộ tiền tố rồi thêm một ký tự. Ở lời gọi thứ k, phép nối sao chép khoảng k ký tự. Tổng chi phí là:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Nếu dùng một bộ đệm có thể sửa đổi, ghi ký tự vào vị trí tiếp theo rồi quay lui khi cần, hoặc dùng danh sách ký tự rồi ghép một lần ở cuối, tổng công việc có thể giảm xuống \(O(n)\), tùy yêu cầu kết quả và cách triển khai.

Điều quan trọng là không suy ra chi phí từ cú pháp. Hãy hiểu phép nối, slice, copy hoặc chuyển đổi dữ liệu trong ngôn ngữ cụ thể.

### 11.2. Cấp phát chưa khởi tạo và cấp phát có khởi tạo

Một allocator có thể cấp một vùng nhớ chưa khởi tạo bằng cách cập nhật metadata và trả về địa chỉ. Trong mô hình đơn giản, thời gian cấp phát có thể được coi là \(O(1)\), nhưng thao tác khởi tạo n phần tử bằng 0 vẫn là \(\Theta(n)\).

Một số runtime hoặc hệ điều hành cung cấp vùng nhớ zero-initialized, hoặc chỉ cấp trang vật lý khi chương trình truy cập. Vì vậy, số byte được yêu cầu, số byte được khởi tạo và số byte thực sự được chạm tới có thể khác nhau.

Trong phân tích thuật toán, hãy nêu mô hình: nếu cần một mảng có n giá trị hợp lệ ban đầu, việc ghi hoặc tạo các giá trị đó thường phải được tính.

## 12. Tối ưu chi phí tạo dữ liệu con

Có một số chiến lược thường dùng để giảm tổng cấp phát hoặc sao chép.

### 12.1. Truyền chỉ số và tham chiếu

Nếu lời gọi con chỉ cần đọc một đoạn của dữ liệu gốc, hãy truyền tham chiếu cùng chỉ số đầu và cuối. Cách này tránh tạo mảng con.

Cần bảo đảm dữ liệu gốc tồn tại đủ lâu và không bị sửa đổi làm sai kết quả của lời gọi con.

### 12.2. Dùng view hoặc iterator

View cho phép biểu diễn một đoạn dữ liệu mà không sao chép phần tử. Iterator có thể sinh dữ liệu từng phần khi cần. Hai cách này hữu ích khi dữ liệu lớn hoặc chỉ cần duyệt tuần tự.

Cần kiểm tra view có giữ toàn bộ vùng dữ liệu gốc trong bộ nhớ hay không, và iterator có tạo thêm đối tượng tạm ở mỗi bước hay không.

### 12.3. Tái sử dụng vùng đệm

Nếu các lời gọi con được xử lý tuần tự, có thể dùng chung một vùng đệm và ghi đè sau khi kết quả cũ không còn cần thiết. Cách này giảm số lần cấp phát nhưng đòi hỏi quản lý phạm vi sử dụng chính xác.

Nếu các lời gọi chạy song song, không thể dùng chung một vùng đệm có thể ghi mà không đồng bộ hoặc phân chia vùng riêng.

### 12.4. Cấp phát một lần cho toàn bộ quá trình

Có thể cấp phát mảng phụ kích thước n ở đầu thuật toán, sau đó truyền các đoạn của mảng này cho các lời gọi. Merge sort là ví dụ điển hình. Tổng lượng cấp phát dữ liệu phụ giảm xuống \(O(n)\), dù tổng số lần đọc/ghi phần tử vẫn có thể là \(O(n\log n)\).

### 12.5. Dùng cấu trúc dữ liệu bất biến có chia sẻ

Nếu nhiều lời gọi cần dùng chung một phần dữ liệu không thay đổi, cấu trúc bất biến hoặc persistent data structure có thể cho phép chia sẻ các nút. Chỉ phần thay đổi mới cần tạo bản sao.

Tuy nhiên, chia sẻ có thể kéo dài thời gian sống của các nút. Một nhánh còn tham chiếu đến gốc cũ có thể khiến nhiều dữ liệu vẫn còn sống. Cần đánh giá cả allocation volume và peak live space.

## 13. Những lỗi thường gặp

**Chỉ đếm số lời gọi đệ quy.** Hai hàm có cùng cây lời gọi có thể có chi phí rất khác nếu một hàm chỉ truyền tham chiếu còn hàm kia sao chép dữ liệu ở mỗi nút.

**Coi tạo mảng con là \(O(1)\).** Nếu tạo mảng mới chứa k phần tử và sao chép từng phần tử, chi phí thường là \(\Theta(k)\).

**Nhân chi phí sao chép của nút gốc với số nút.** Kích thước dữ liệu con giảm theo mức; cần cộng kích thước thật ở từng nút hoặc từng mức.

**Bỏ sót việc cùng một phần tử được sao chép ở nhiều mức.** Trong chia đôi cân bằng, tổng số phần tử được sao chép có thể là \(\Theta(n)\) ở mỗi mức và \(\Theta(n\log n)\) trên toàn cây.

**Đồng nhất tổng lượng cấp phát với peak live space.** Các bản sao có thể được giải phóng sau khi lời gọi con kết thúc. Tổng cấp phát cộng mọi lần tạo; peak chỉ tính vùng còn sống đồng thời.

**Cho rằng view luôn giảm bộ nhớ.** View tránh sao chép phần tử nhưng có thể giữ tham chiếu đến một vùng dữ liệu gốc lớn.

**Bỏ qua bản sao nông và bản sao sâu.** Một bản sao vỏ đối tượng có thể chỉ sao chép tham chiếu; bản sao sâu có thể duyệt và nhân bản toàn bộ đồ thị đối tượng.

**Coi cấp phát và khởi tạo là cùng một thao tác.** Cấp phát vùng nhớ và ghi n giá trị có thể có chi phí khác nhau; cần tính theo mô hình thực tế.

**Tối ưu sao chép nhưng làm sai vòng đời dữ liệu.** Chia sẻ hoặc tái sử dụng vùng đệm chỉ đúng nếu lời gọi con không còn cần dữ liệu cũ khi vùng đó bị ghi đè hoặc giải phóng.

**Dùng kết quả của thực thi tuần tự cho đệ quy song song.** Khi các lời gọi chồng lấn thời gian, bộ nhớ của các nhánh phải được cộng theo số tác vụ đồng thời.

## 14. Quy trình phân tích một lời gọi đệ quy có tạo dữ liệu con

Khi đọc hoặc thiết kế hàm đệ quy, hãy thực hiện lần lượt:

1. **Xác định kích thước đầu vào:** n đo số phần tử, số byte, số nút hay một đại lượng khác?
2. **Liệt kê lời gọi con:** có bao nhiêu lời gọi và kích thước từng bài toán con là bao nhiêu?
3. **Xác định cách truyền dữ liệu:** tham chiếu, chỉ số, view, bản sao nông hay bản sao sâu?
4. **Tính dữ liệu được tạo:** mỗi lời gọi tạo bao nhiêu đối tượng, phần tử hoặc byte?
5. **Tính chi phí sao chép:** số phần tử được đọc và ghi để tạo dữ liệu con là bao nhiêu?
6. **Viết truy hồi thời gian:** cộng chi phí tạo dữ liệu với các truy hồi của lời gọi con.
7. **Viết truy hồi tổng cấp phát:** cộng byte cấp phát ở nút hiện tại và tất cả nút con.
8. **Phân tích thời gian sống:** vùng nào được giữ trong lúc gọi con, vùng nào được giải phóng sau khi trả về?
9. **Tính peak live space:** xét thứ tự gọi con và số nhánh chạy đồng thời.
10. **Đối chiếu mô hình triển khai:** kiểm tra semantics của copy, slice, nối chuỗi và allocator trong ngôn ngữ đang dùng.

Một bảng ghi chép có thể giúp tránh bỏ sót:

| Thành phần tại lời gọi kích thước n | Số lượng hoặc kích thước | Chi phí cần tính |
|---|---:|---|
| Khung lời gọi | Một khung | Kích thước khung và độ sâu đồng thời |
| Bài toán con | \(n_1,\ldots,n_k\) | Tổng chi phí các lời gọi con |
| Bản sao dữ liệu | m phần tử | \(\Theta(m)\) nếu sao chép từng phần tử |
| Đối tượng mô tả/view | Một số hằng số | Thường \(O(1)\), nhưng có thể giữ dữ liệu gốc |
| Kết quả trung gian | r phần tử | Chi phí tạo, ghi và thời gian sống |
| Kết quả cuối | Theo đặc tả | Bộ nhớ đầu ra có được tính hay không |

## 15. Bài tập tự kiểm tra

**Bài 1.** Một hàm chia mảng thành hai nửa và truyền mảng gốc cùng chỉ số đầu/cuối cho mỗi lời gọi. Nếu mỗi lời gọi ngoài phần đệ quy chỉ làm một số thao tác hằng số, hãy viết truy hồi và xác định thời gian.

**Bài 2.** Một phiên bản khác sao chép tổng cộng n phần tử ở mỗi lời gọi kích thước n rồi gọi đệ quy trên hai nửa. Hãy viết truy hồi và xác định tổng thời gian.

**Bài 3.** Với truy hồi \(T(n)=T(n/2)+cn\), hãy giải thích vì sao tổng chi phí sao chép là \(\Theta(n)\).

**Bài 4.** Một thuật toán chia cây cân bằng thành các cây con và sao chép toàn bộ cây con ở mỗi lời gọi. Nếu tổng kích thước các cây con được sao chép ở mỗi mức là \(\Theta(n)\), có \(\Theta(\log n)\) mức, tổng lượng sao chép là bao nhiêu?

**Bài 5.** Một hàm đệ quy trên chuỗi bất biến nối thêm một ký tự ở mỗi mức. Ở mức k, phép nối sao chép k ký tự. Hãy xác định tổng số ký tự được sao chép.

**Bài 6.** Vì sao tổng lượng cấp phát \(\Theta(n\log n)\) không tự động có nghĩa peak live space cũng là \(\Theta(n\log n)\)?

**Bài 7.** Phân biệt chi phí tạo một view của đoạn mảng với chi phí tạo một bản sao chứa các phần tử của đoạn đó.

**Bài 8.** Một thuật toán đệ quy có hai lời gọi con, mỗi lời gọi giữ một bộ đệm B byte và chạy đồng thời. Peak bộ đệm của hai nhánh có thể là bao nhiêu? Nếu chạy tuần tự và tái sử dụng cùng một bộ đệm thì sao?

### Gợi ý đáp án

1. \(T(n)=2T(n/2)+\Theta(1)\). Có \(\Theta(n)\) nút trong cây lời gọi và công việc hằng số mỗi nút, nên \(T(n)=\Theta(n)\).
2. \(T(n)=2T(n/2)+\Theta(n)\), vì tổng hai bản sao con chứa n phần tử. Mỗi mức có tổng chi phí \(\Theta(n)\), có \(\Theta(\log n)\) mức, nên \(T(n)=\Theta(n\log n)\).
3. Các mức có kích thước n, n/2, n/4, ... Tổng là \(cn+cn/2+cn/4+\cdots<2cn\), nên là \(\Theta(n)\).
4. Mỗi mức sao chép \(\Theta(n)\) phần tử và có \(\Theta(\log n)\) mức, nên tổng là \(\Theta(n\log n)\).
5. Tổng là \(1+2+\cdots+n=n(n+1)/2=\Theta(n^2)\).
6. Tổng lượng cấp phát tính mọi vùng từng được tạo. Nếu vùng của nhánh đã hoàn thành được giải phóng trước khi nhánh khác tiếp tục, nhiều vùng không cùng tồn tại; peak phụ thuộc thời gian sống và thứ tự thực thi.
7. View thường tạo một mô tả gồm tham chiếu, độ lệch và độ dài nên có thể là \(O(1)\). Bản sao phải cấp phát vùng mới và sao chép k phần tử nên thường là \(\Theta(k)\).
8. Nếu hai nhánh chạy đồng thời với bộ đệm độc lập, peak phần bộ đệm có thể là \(2B\). Nếu chạy tuần tự và cùng tái sử dụng một bộ đệm sau khi nhánh trước kết thúc, phần này có thể chỉ là \(B\), với điều kiện dữ liệu của nhánh trước không còn cần giữ.

## Kết luận

Chi phí của một lời gọi đệ quy không chỉ là phép chia bài toán và lời gọi con. Nếu mỗi lời gọi tạo mảng mới, sao chép chuỗi, dựng danh sách hoặc nhân bản cây con, toàn bộ công việc đó phải được đưa vào số hạng cục bộ của truy hồi.

Hãy tách ba câu hỏi: tổng thời gian, tổng lượng cấp phát và peak live space. Truyền chỉ số hoặc view có thể tránh sao chép dữ liệu, còn bản sao sâu có thể làm chi phí tăng theo kích thước phần dữ liệu con. Cây đệ quy cho biết tổng công việc qua mọi lời gọi; thời gian sống và thứ tự thực thi cho biết bao nhiêu vùng nhớ tồn tại đồng thời. Phân tích cả hai mặt giúp nhận ra chi phí ẩn và lựa chọn cách tổ chức dữ liệu phù hợp mà vẫn giữ tính đúng đắn của thuật toán.
