# Số bài toán con, kích thước bài toán con và chi phí ngoài đệ quy

Khi một thuật toán giải bài toán bằng cách gọi đệ quy, thời gian chạy không chỉ phụ thuộc vào số lần gọi hàm. Mỗi lời gọi có thể tạo ra nhiều bài toán con, mỗi bài toán con có kích thước khác nhau, và tại mỗi lời gọi thuật toán còn thực hiện công việc trước hoặc sau khi gọi đệ quy. Muốn lập hệ thức truy hồi chính xác, cần mô tả đủ ba yếu tố: có bao nhiêu bài toán con, kích thước của từng bài toán con là bao nhiêu và chi phí ngoài các lời gọi đệ quy là bao nhiêu.

Ba yếu tố này quyết định hình dạng cây đệ quy và tổng công việc trên toàn cây. Chỉ đếm số lời gọi mà không xét kích thước có thể dẫn đến kết luận sai; chỉ xét kích thước các bài toán con mà bỏ qua bước phân hoạch, kết hợp hoặc xử lý kết quả cũng làm thiếu chi phí. Bài học này xây dựng cách phân tích từng yếu tố và kết hợp chúng thành hệ thức truy hồi.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học sử dụng vòng lặp, hệ thức truy hồi, ký pháp tiệm cận và các mô hình chi phí để đánh giá thuật toán theo kích thước đầu vào. Việc tách số lượng bài toán con, kích thước của chúng và chi phí ngoài đệ quy là bước nền tảng để phân tích thuật toán chia để trị, tìm kiếm, sắp xếp và các thuật toán đệ quy khác.

## 1. Mô hình chi phí của một lời gọi đệ quy

Gọi `T(n)` là thời gian chạy của thuật toán trên đầu vào có kích thước `n`. Một lời gọi có thể tạo ra `a` bài toán con, với kích thước lần lượt là `n₁, n₂, ..., nₐ`. Ngoài thời gian giải các bài toán con, lời gọi hiện tại thực hiện một lượng công việc `f(n)` để kiểm tra trường hợp cơ sở, chia dữ liệu, tạo lời gọi, kết hợp kết quả hoặc xử lý phần còn lại.

Một mô hình tổng quát là:

\[
T(n) = \sum_{i=1}^{a} T(n_i) + f(n)
\]

Trong đó:

- `a` là số bài toán con được tạo ra tại lời gọi đang xét. Số này có thể cố định hoặc phụ thuộc vào đầu vào.
- `n_i` là kích thước của bài toán con thứ `i`. Các kích thước có thể bằng nhau hoặc khác nhau.
- `f(n)` là chi phí ngoài đệ quy tại lời gọi có kích thước `n`.
- Trường hợp cơ sở xác định khi nào thuật toán dừng chia nhỏ và chi phí tại lá của cây đệ quy.

Nếu số bài toán con hoặc kích thước của chúng phụ thuộc vào dữ liệu cụ thể, hệ thức có thể mô tả trường hợp tốt nhất, xấu nhất hoặc một trường hợp trung bình. Khi đó, cần ghi rõ giả định về cách chia dữ liệu.

## 2. Yếu tố thứ nhất: có bao nhiêu bài toán con?

Số bài toán con cho biết một lời gọi tạo ra bao nhiêu lời gọi đệ quy tiếp theo. Một lời gọi có thể tạo một, hai, ba hoặc nhiều bài toán con. Cũng có thuật toán tạo số bài toán con phụ thuộc vào dữ liệu.

### Một bài toán con

Tìm kiếm nhị phân chỉ tiếp tục trên một nửa dữ liệu sau mỗi lần so sánh:

\[
T(n) = T(n/2) + \Theta(1)
\]

Mỗi lời gọi không tạo hai nhánh; nó chỉ chọn một nhánh có thể chứa đáp án. Số bài toán con tại mỗi nút là một.

### Hai bài toán con

Merge sort chia dữ liệu thành hai nửa, sắp xếp từng nửa rồi trộn kết quả:

\[
T(n) = 2T(n/2) + \Theta(n)
\]

Mỗi lời gọi không phải trường hợp cơ sở tạo hai bài toán con. Tổng số bài toán con tăng theo số tầng của cây đệ quy.

### Số bài toán con thay đổi

Trong quicksort, sau khi phân hoạch quanh một phần tử chốt, số phần tử nhỏ hơn và lớn hơn chốt phụ thuộc dữ liệu và cách chọn chốt. Nếu hai phía có kích thước `k` và `n-k-1`, hệ thức có dạng:

\[
T(n) = T(k) + T(n-k-1) + \Theta(n)
\]

Hai lời gọi đệ quy được tạo ra khi cả hai phía đều không rỗng; kích thước của chúng có thể rất khác nhau. Nếu một phía rỗng, lời gọi tương ứng là trường hợp cơ sở hoặc có chi phí hằng số.

Không nên chỉ ghi `2T(n/2)` cho quicksort nếu chưa có giả định rằng phép phân hoạch tạo hai phần gần bằng nhau. Chính kích thước thực tế của các phần quyết định chiều sâu và tổng chi phí.

## 3. Yếu tố thứ hai: kích thước của từng bài toán con

Số lượng lời gọi cho biết độ rộng của cây, còn kích thước từng bài toán con ảnh hưởng đến độ sâu và chi phí tại mỗi nút. Có một số kiểu chia phổ biến.

### Chia đều thành các phần bằng nhau

Nếu mỗi lời gọi tạo `a` bài toán con, mỗi bài toán có kích thước gần `n/b`, ta có:

\[
T(n) = aT(n/b) + f(n)
\]

Trong đó `a` và `b` thường là các hằng số dương, `b > 1`. Ví dụ, merge sort có `a = 2`, `b = 2`.

Nếu chia thành hai nửa và bỏ qua sai khác do làm tròn, mỗi cấp làm kích thước giảm một nửa. Số cấp cho đến khi kích thước còn một phần tử xấp xỉ `log₂ n`.

### Chia theo tỷ lệ không bằng nhau

Một thuật toán có thể tạo hai bài toán con kích thước `n/3` và `2n/3`:

\[
T(n) = T(n/3) + T(2n/3) + f(n)
\]

Hai nhánh không có cùng độ sâu. Nhánh có kích thước `2n/3` thường đi sâu hơn nhánh `n/3`. Không thể dùng trực tiếp công thức `aT(n/b)` với một tỷ lệ `b` duy nhất nếu không có bước biến đổi hoặc lập luận bổ sung.

### Kích thước phụ thuộc dữ liệu

Với quicksort, kích thước hai bài toán con là `k` và `n-k-1`. Nếu chốt chia đều, `k` gần `n/2`; nếu chốt luôn là phần tử nhỏ nhất hoặc lớn nhất, một nhánh có kích thước `n-1` và nhánh còn lại rỗng. Cùng một mã nguồn nhưng cấu trúc cây đệ quy có thể rất khác nhau tùy đầu vào.

### Nhiều tham số kích thước

Không phải bài toán con nào cũng được mô tả bằng một số `n`. Ví dụ, thuật toán trên đồ thị có thể phụ thuộc số đỉnh `V` và số cạnh `E`; bài toán trên ma trận có thể phụ thuộc số hàng và số cột. Khi chia nhỏ, phải ghi rõ tham số nào thay đổi:

\[
T(V,E) = T(V_1,E_1) + T(V_2,E_2) + f(V,E)
\]

Việc chỉ dùng `T(n/2)` sẽ che mất thông tin nếu hai phần có số đỉnh gần bằng nhau nhưng số cạnh rất khác nhau.

## 4. Yếu tố thứ ba: chi phí ngoài đệ quy

`f(n)` biểu diễn toàn bộ công việc tại lời gọi hiện tại ngoài thời gian giải các bài toán con. Các hoạt động thường gặp gồm:

- Kiểm tra điều kiện dừng và xác định cách chia bài toán.
- Phân hoạch hoặc sao chép dữ liệu thành các phần nhỏ.
- Tạo cấu trúc dữ liệu phụ, cấp phát mảng hoặc hàng đợi.
- Kết hợp kết quả từ các lời gọi con.
- Xử lý phần tử chốt hoặc phần dữ liệu không thuộc bài toán con.
- Chi phí điều khiển lời gọi, nếu mô hình đang đếm riêng và chi phí này chưa được gộp vào `f(n)`.

`f(n)` không nhất thiết là `O(1)`. Với tìm kiếm nhị phân, công việc ngoài đệ quy chủ yếu là một số phép so sánh và tính chỉ số giữa, nên `f(n) = Θ(1)`. Với merge sort, việc trộn hai nửa cần duyệt các phần tử, nên `f(n) = Θ(n)`. Với quicksort, phân hoạch mảng cần quét vùng đang xét, nên `f(n) = Θ(n)`.

Khi lập hệ thức, cần tránh đếm trùng. Nếu `f(n)` đã bao gồm chi phí tạo lời gọi hoặc sao chép dữ liệu, không cộng phần đó thêm một lần nữa ở chỗ khác. Ngược lại, nếu chỉ đếm phép toán trong phần thân và bỏ qua cấp phát hoặc sao chép vốn đáng kể trong mô hình đang xét, kết quả có thể đánh giá thấp chi phí.

## 5. Ví dụ 1: tìm kiếm nhị phân

Giả sử mảng đã được sắp xếp và có `n` phần tử. Mỗi bước so sánh phần tử ở giữa với giá trị cần tìm. Nếu chưa tìm thấy, thuật toán loại bỏ một nửa khoảng tìm kiếm và chỉ tiếp tục ở nửa còn lại.

```python
def binary_search(A, x, left, right):
    if left > right:
        return -1

    mid = (left + right) // 2
    if A[mid] == x:
        return mid
    if x < A[mid]:
        return binary_search(A, x, left, mid - 1)
    return binary_search(A, x, mid + 1, right)
```

Ở mỗi lời gọi:

- Số bài toán con được tiếp tục: tối đa `1`.
- Kích thước bài toán con: tối đa khoảng `n/2`.
- Chi phí ngoài đệ quy: `Θ(1)` phép so sánh và tính chỉ số.

Do đó:

\[
T(n) = T(n/2) + \Theta(1), \qquad T(1)=\Theta(1)
\]

Kích thước giảm một nửa sau mỗi bước, nên số bước là `Θ(log n)` và thời gian chạy là `Θ(log n)`. Việc chỉ có một nhánh đệ quy là lý do tổng công việc không tăng theo số nút của một cây nhị phân đầy đủ.

## 6. Ví dụ 2: merge sort

Merge sort chia mảng thành hai nửa, gọi đệ quy để sắp xếp từng nửa và trộn hai nửa đã sắp xếp thành một mảng có thứ tự.

```python
def merge_sort(A):
    if len(A) <= 1:
        return A

    mid = len(A) // 2
    left = merge_sort(A[:mid])
    right = merge_sort(A[mid:])
    return merge(left, right)
```

Với mỗi lời gọi có kích thước `n`:

- Số bài toán con: `2`.
- Kích thước mỗi bài toán con: gần `n/2`.
- Chi phí ngoài đệ quy: `Θ(n)` để trộn hai kết quả; nếu tính cả việc tạo bản sao do lát cắt, chi phí sao chép cũng cần được tính và vẫn cùng bậc tuyến tính.

Hệ thức truy hồi là:

\[
T(n) = 2T(n/2) + \Theta(n), \qquad T(1)=\Theta(1)
\]

Ở mỗi tầng, tổng kích thước các mảng cần trộn là `n`, nên chi phí ngoài đệ quy của một tầng là `Θ(n)`. Có khoảng `log₂ n` tầng trước khi chạm trường hợp cơ sở. Vì vậy:

\[
T(n) = \Theta(n\log n)
\]

Đây là ví dụ mà số bài toán con và kích thước từng bài toán con đều quan trọng: có hai nhánh ở mỗi nút, nhưng mỗi nhánh chỉ xử lý một nửa dữ liệu.

## 7. Ví dụ 3: quicksort và sự khác nhau của kích thước bài toán con

Quicksort chọn một phần tử chốt, phân hoạch phần tử còn lại thành hai nhóm nhỏ hơn và lớn hơn chốt, rồi sắp xếp đệ quy hai nhóm. Gọi `k` là số phần tử ở nhóm bên trái. Khi đó nhóm bên phải có `n-k-1` phần tử.

Hệ thức cho một lần phân hoạch là:

\[
T(n) = T(k) + T(n-k-1) + \Theta(n)
\]

Chi phí `Θ(n)` đến từ việc so sánh và phân loại các phần tử trong vùng hiện tại. Hai kích thước con phụ thuộc vị trí của chốt.

### Trường hợp chia gần đều

Nếu mỗi lần chốt chia mảng thành hai phần có kích thước gần bằng nhau, ta có thể xấp xỉ:

\[
T(n) = 2T(n/2) + \Theta(n)
\]

Kết quả là `Θ(n log n)`. Cây có độ sâu `Θ(log n)` và tổng chi phí phân hoạch ở mỗi tầng là `Θ(n)`.

### Trường hợp lệch tối đa

Nếu chốt luôn là phần tử nhỏ nhất hoặc lớn nhất, kích thước hai phần là `0` và `n-1`:

\[
T(n) = T(n-1) + \Theta(n)
\]

Khai triển:

\[
T(n) = \Theta(n) + \Theta(n-1) + \cdots + \Theta(1)
\]

Do đó `T(n) = Θ(n²)`. Cây lúc này gần như một chuỗi dài `n` lời gọi, thay vì một cây cân bằng.

Ví dụ này cho thấy số bài toán con có thể vẫn là hai, nhưng kích thước của chúng quyết định cây có cân bằng hay không. Chỉ ghi số nhánh mà không ghi kích thước từng nhánh sẽ không đủ để phân tích quicksort.

## 8. Cây đệ quy: nhìn tổng chi phí trên mọi lời gọi

Một cách trực quan để giải hệ thức truy hồi là biểu diễn mỗi lời gọi thành một nút của cây đệ quy:

- Nút gốc là bài toán kích thước `n`.
- Các nút con là các bài toán con mà lời gọi hiện tại tạo ra.
- Mỗi nút mang chi phí ngoài đệ quy `f(kích_thước_nút)`.
- Các lá là trường hợp cơ sở.

Tổng thời gian chạy bằng tổng chi phí của tất cả nút, bao gồm cả lá:

\[
T(n) = \sum_{v\ \text{là nút trong}} f(size(v))
       + \sum_{v\ \text{là lá}} T(size(v))
\]

Đếm số nút giúp xác định số lời gọi; cộng chi phí trên từng nút mới cho biết tổng công việc. Nếu các nút ở cùng một tầng có kích thước khác nhau, cần tính tổng chi phí theo kích thước thực tế của chúng.

### Số nút và độ sâu không giống nhau

Một cây có thể có nhiều nút nhưng độ sâu nhỏ, hoặc ít nhánh nhưng có một đường đi rất sâu. Ví dụ:

- Cây nhị phân đầy đủ có độ sâu `d` có khoảng `2^d` nút ở mức cuối.
- Một chuỗi đệ quy chỉ tạo một bài toán con mỗi lần có độ sâu `d` và cũng chỉ có khoảng `d` nút.
- Quicksort cân bằng có nhiều nhánh và độ sâu `Θ(log n)`; quicksort lệch tối đa có độ sâu `Θ(n)`.

Số nút ảnh hưởng tổng số lần thực hiện phần thân; độ sâu ảnh hưởng số lời gọi đang tồn tại đồng thời và do đó thường ảnh hưởng bộ nhớ ngăn xếp.

## 9. Cách lập hệ thức truy hồi từng bước

Với một thuật toán đệ quy mới, có thể lập hệ thức theo trình tự sau:

1. **Chọn tham số kích thước.** Xác định `n` là số phần tử, độ dài chuỗi, số đỉnh, số bit hay một đại lượng khác.
2. **Xác định trường hợp cơ sở.** Ghi rõ kích thước nào làm thuật toán dừng và chi phí tại đó.
3. **Đếm số lời gọi con.** Xem mỗi nhánh điều kiện và mỗi lời gọi đệ quy có thực sự được thực hiện hay không.
4. **Ghi kích thước từng bài toán con.** Không giả định chúng bằng nhau nếu thuật toán không bảo đảm điều đó.
5. **Đếm chi phí ngoài đệ quy.** Tính chia dữ liệu, quét, sao chép, kết hợp, cấp phát và thao tác khác theo mô hình đã chọn.
6. **Viết tổng chi phí.** Cộng chi phí của các lời gọi con và `f(n)`; tránh đếm trùng.
7. **Xác định trường hợp phân tích.** Nếu kích thước con phụ thuộc dữ liệu, nêu rõ đang xét tốt nhất, xấu nhất hay kỳ vọng.

Một hệ thức tốt cần phản ánh cấu trúc thực thi của mã. Nếu chỉ nhìn tên thuật toán hoặc ghi nhớ công thức quen thuộc mà không đối chiếu các lời gọi và chi phí trong mã, ta có thể áp dụng sai hệ thức.

## 10. Liên hệ với định lý Master

Định lý Master giải một nhóm hệ thức truy hồi có dạng:

\[
T(n) = aT(n/b) + f(n)
\]

với số bài toán con `a` và tỷ lệ kích thước `1/b` cố định, cùng các điều kiện kỹ thuật thích hợp. Định lý so sánh `f(n)` với `n^{\log_b a}` để suy ra bậc tăng trưởng của `T(n)` trong các trường hợp được định lý bao phủ.

Định lý này phù hợp với những phép chia tương đối đều như merge sort. Nó không thể được áp dụng trực tiếp cho mọi hệ thức. Chẳng hạn, quicksort với kích thước con `k` và `n-k-1` không có dạng `aT(n/b)` nếu chưa giả định hoặc chứng minh được cách chia cân bằng. Hệ thức `T(n)=T(n-1)+n` cũng không thuộc dạng chia đều của Master.

Khi hệ thức có kích thước con không bằng nhau, có thể dùng cây đệ quy, phép thế, phương pháp tổng hoặc một định lý phù hợp hơn. Trước khi chọn công cụ giải, hãy kiểm tra hệ thức có thỏa đúng dạng và giả định của công cụ đó hay không.

## 11. Phân biệt thời gian và bộ nhớ trong cây đệ quy

Hệ thức thời gian thường cộng chi phí của tất cả bài toán con vì các lời gọi đều phải hoàn tất. Bộ nhớ ngăn xếp lại phụ thuộc vào số lời gọi đang hoạt động đồng thời.

Với hai lời gọi đệ quy được thực hiện tuần tự, sau khi lời gọi thứ nhất hoàn tất, bộ nhớ của nó có thể được giải phóng trước khi lời gọi thứ hai bắt đầu. Vì vậy, bộ nhớ stack thường đi theo đường sâu nhất của cây, không phải tổng số nút của cây.

Ví dụ, merge sort có thời gian `Θ(n log n)`. Nếu thực hiện hai lời gọi đệ quy tuần tự và mỗi frame có kích thước hằng số, độ sâu stack là `Θ(log n)`. Ngoài stack, việc trộn có thể cần mảng phụ `Θ(n)`, nên bộ nhớ phụ tổng thể thường là `Θ(n)` theo cách cài đặt dùng mảng tạm.

Ngược lại, nếu các bài toán con được chạy đồng thời, nhiều nhánh có thể giữ tài nguyên cùng lúc. Khi đó, bộ nhớ cần xét cả mức song song và dữ liệu được giữ bởi các tác vụ. Không nên suy ra bộ nhớ tổng chỉ từ độ sâu đệ quy nếu cách thực thi có đồng thời hoặc cấp phát dữ liệu tồn tại qua nhiều nhánh.

## 12. Những lỗi thường gặp

- **Chỉ đếm số bài toán con:** hai bài toán con có thể có kích thước `n/2` và `n-1`, dẫn đến độ sâu rất khác nhau.
- **Mặc định mọi bài toán con bằng nhau:** cần căn cứ vào cách thuật toán chia dữ liệu hoặc giả định về đầu vào.
- **Bỏ qua chi phí ngoài đệ quy:** phân hoạch, trộn, sao chép hoặc tạo cấu trúc phụ có thể chi phối tổng thời gian.
- **Đếm trùng công việc:** nếu đã tính thao tác chia hoặc sao chép trong `f(n)`, không cộng lại vào các bài toán con.
- **Nhầm số nút với độ sâu:** số nút thường quyết định tổng số lần gọi; độ sâu quyết định số frame có thể tồn tại đồng thời.
- **Dùng định lý Master cho hệ thức không đúng dạng:** kích thước con không đều hoặc phụ thuộc dữ liệu cần phân tích riêng.
- **Không nêu trường hợp:** hệ thức của quicksort phụ thuộc cách chốt phân hoạch; cần phân biệt chia cân bằng và lệch tối đa.

Khi lập hệ thức truy hồi, hãy mô tả đầy đủ số bài toán con, kích thước từng bài toán con và chi phí ngoài đệ quy. Ba yếu tố này cho biết cây đệ quy có hình dạng ra sao và tổng công việc được tích lũy như thế nào. Từ đó, ta mới chọn được phương pháp giải phù hợp và đưa ra kết luận đúng về thời gian cũng như bộ nhớ.
