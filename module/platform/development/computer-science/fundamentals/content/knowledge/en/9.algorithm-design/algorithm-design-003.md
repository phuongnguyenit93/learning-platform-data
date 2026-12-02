# Chia để trị và kết hợp lời giải các bài toán con

Một tập dữ liệu có một triệu bản ghi có thể khó xử lý nếu ta cố giải toàn bộ trong một bước. Nhưng nếu tách nó thành các phần nhỏ hơn, giải từng phần rồi ghép kết quả, bài toán có thể trở nên dễ hiểu, dễ chứng minh và đôi khi nhanh hơn đáng kể. Đó là tư tưởng của **chia để trị** (*divide and conquer*), một kỹ thuật thiết kế thuật toán xuất hiện trong sắp xếp, tìm kiếm, nhân số lớn, xử lý hình ảnh, hình học tính toán và nhiều hệ thống xử lý dữ liệu.

Điều quan trọng không chỉ là **chia bài toán**. Một lời giải đầy đủ phải trả lời: *Chia theo tiêu chí nào? Mỗi bài toán con có cùng bản chất với bài toán gốc không? Khi nào dừng? Lời giải con được kết hợp thế nào để tạo ra đáp án đúng? Chi phí chia và kết hợp có làm mất lợi ích của việc chia nhỏ không?*

Trong chương **Thiết kế thuật toán**, bài học này tập trung vào ba bước cốt lõi: **chia (divide) – giải (conquer) – kết hợp (combine)**. Những lập luận được nối với logic, quy nạp, độ phức tạp, cấu trúc dữ liệu và các tình huống hệ thống máy tính như xử lý dữ liệu lớn, bộ nhớ và mạng.

## 1. Chia để trị là gì?

**Chia để trị** là chiến lược giải một bài toán bằng cách:

1. **Chia:** phân rã đầu vào thành một số bài toán con có kích thước nhỏ hơn.
2. **Trị:** giải các bài toán con, thường bằng cách áp dụng đệ quy cùng chiến lược; khi bài toán đủ nhỏ thì giải trực tiếp.
3. **Kết hợp:** ghép hoặc chọn kết quả các bài toán con để thu được lời giải cho bài toán ban đầu.

Mẫu mô tả:

~~~text
SOLVE(problem):
    nếu problem thuộc trường hợp cơ sở:
        trả về lời giải trực tiếp

    subproblems = DIVIDE(problem)
    results = []

    for mỗi subproblem:
        results.append(SOLVE(subproblem))

    return COMBINE(results, problem)
~~~

Trong thực tế, giai đoạn **chia** có thể chỉ tính một chỉ số giữa, hoặc có thể tốn công tạo bản sao dữ liệu. Giai đoạn **kết hợp** có thể chỉ trả kết quả của một nhánh, nhưng cũng có thể phải duyệt toàn bộ đầu vào.

### 1.1. Cấu trúc cây lời gọi

Giả sử chia một dãy tám phần tử thành hai nửa ở mỗi cấp:

~~~text
                    [8 phần tử]
                    /         \
              [4 phần tử]   [4 phần tử]
               /    \         /    \
             [2]    [2]     [2]    [2]
             / \    / \     / \    / \
            [1][1] [1][1] [1][1] [1][1]

Các nút lá: giải trực tiếp.
Các nút trong: kết hợp kết quả hai nhánh con.
~~~

Với phép chia đôi cân đối, số **cấp chia** là khoảng \(\log_2 n\). Nhưng **số cấp** không phải **tổng số công việc**: nếu mỗi cấp xử lý tổng cộng \(n\) phần tử, toàn bộ thời gian vẫn có thể là \(\Theta(n\log n)\).

### 1.2. Ba câu hỏi phải phân biệt

| Câu hỏi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Chia thế nào?** | Xác định những phần nào phải giải và thông tin nào được chuyển cho mỗi phần | Chia mảng ở chỉ số giữa. |
| **Kết hợp thế nào?** | Từ các lời giải con, tạo đáp án của bài toán cha theo đúng đặc tả | Trộn hai dãy đã sắp xếp thành một dãy đã sắp xếp. |
| **Có tiến triển không?** | Mỗi lời gọi con có nhỏ hơn và cuối cùng chạm trường hợp cơ sở không? | Kích thước \(n\) giảm về 1. |

Một thuật toán chỉ “gọi chính nó” nhưng không giảm quy mô, hoặc không có cách ghép đáp án con đúng, **chưa phải lời giải chia để trị hợp lệ**.

## 2. Điều kiện để áp dụng chia để trị hiệu quả

Không phải bài toán nào chia nhỏ cũng tốt. Nên khảo sát bốn đặc tính.

### 2.1. Bài toán con giữ được cấu trúc của bài toán gốc

Ví dụ, “sắp xếp một mảng” có thể phân thành “sắp xếp nửa trái” và “sắp xếp nửa phải”. Hai bài toán con vẫn là **bài toán sắp xếp**. Đối với việc đếm số bài học trong một cây, mỗi cây con vẫn là một **cây cần đếm**.

Sự tương đồng này giúp tái sử dụng một quy tắc đệ quy, thay vì phải thiết kế thuật toán hoàn toàn khác ở mỗi cấp.

### 2.2. Có trường hợp cơ sở chính xác

Sắp xếp mảng 0 hoặc 1 phần tử không cần phân rã thêm: nó đã có thứ tự. Nếu bài toán đệ quy liên tục chia một mảng rỗng nhưng không dừng, chương trình có thể gặp lỗi ngăn xếp.

Trường hợp cơ sở phải phù hợp **toàn bộ miền đầu vào**. Nếu thuật toán tính tổng đoạn con **không rỗng**, trường hợp đầu vào rỗng cần được từ chối hoặc định nghĩa riêng; không nên âm thầm coi đáp án là 0 nếu đặc tả không cho phép.

### 2.3. Có cách kết hợp đúng

Giải hai nửa riêng lẻ **không luôn đủ**. Ví dụ:

- Sắp xếp: hai nửa đã có thứ tự nhưng toàn dãy **chưa chắc** có thứ tự; phải trộn.
- Tìm tổng lớn nhất của một đoạn liên tiếp: đoạn tốt nhất có thể **băng qua ranh giới** hai nửa; phải xét thêm trường hợp băng qua.
- Tìm lớn nhất của tập: đáp án toàn tập là giá trị lớn hơn giữa hai đáp án con; kết hợp rất đơn giản.

Phần kết hợp quyết định liệu việc chia có **bảo toàn thông tin cần thiết** để khôi phục kết quả toàn cục hay không.

### 2.4. Chi phí chia và kết hợp có chấp nhận được

Nếu mỗi lần chia hoặc ghép phải làm quá nhiều việc, thuật toán có thể kém hơn cách giải trực tiếp. Chia để trị thường mang lợi ích rõ khi:

- Các bài toán con nhỏ hơn đáng kể và có thể giải cùng một cách.
- Kết hợp đủ hiệu quả.
- Các phần con không khiến cùng một trạng thái bị giải lặp quá nhiều.
- Chi phí tạo bản sao, cấp phát, truy cập bộ nhớ và truyền mạng không vượt lợi ích.

Ở quy mô thực tế, một chiến lược **ít lời gọi hơn nhưng ghép quá tốn kém** có thể chậm hơn một thuật toán lặp đơn giản.

## 3. Ví dụ trung tâm: sắp xếp trộn (merge sort)

Giả sử cần sắp xếp dãy:

~~~text
[8, 3, 5, 1, 6, 2]
~~~

Thay vì tìm vị trí đúng của từng phần tử trong toàn dãy, **merge sort** dùng ba bước:

1. Chia dãy thành hai phần gần bằng nhau.
2. Sắp xếp đệ quy từng phần.
3. **Trộn** hai dãy con đã sắp xếp để tạo ra dãy có thứ tự.

### 3.1. Vết chia và kết hợp

~~~text
Chia:
                [8, 3, 5, 1, 6, 2]
                    /          \
              [8, 3, 5]      [1, 6, 2]
              /     \         /     \
            [8]    [3, 5]   [1]    [6, 2]
                   /   \            /   \
                 [3]   [5]        [6]   [2]

Kết hợp (từ dưới lên):
                 [3] + [5]       -> [3, 5]
                 [6] + [2]       -> [2, 6]
                 [8] + [3, 5]    -> [3, 5, 8]
                 [1] + [2, 6]    -> [1, 2, 6]
          [3, 5, 8] + [1, 2, 6]  -> [1, 2, 3, 5, 6, 8]
~~~

**Bài toán con** là “sắp xếp một dãy”. **Cơ sở** là dãy dài không quá 1. **Kết hợp** là thuật toán trộn hai dãy đã sắp xếp.

### 3.2. Thuật toán trộn hai dãy đã sắp xếp

Giả sử `left` và `right` đều đã được sắp xếp không giảm. Dùng hai con trỏ `i` và `j`:

~~~text
MERGE(left, right):
    i = 0; j = 0
    result = []

    khi i < length(left) VÀ j < length(right):
        nếu left[i] <= right[j]:
            đưa left[i] vào result
            tăng i
        ngược lại:
            đưa right[j] vào result
            tăng j

    đưa toàn bộ phần còn lại của left vào result
    đưa toàn bộ phần còn lại của right vào result
    trả result
~~~

**Tại sao chọn phần tử nhỏ hơn ở đầu một trong hai dãy?** Vì mỗi dãy con đã có thứ tự, phần tử nhỏ nhất chưa dùng của nó nằm ngay tại vị trí con trỏ. Nhỏ hơn trong hai phần tử đầu này chính là nhỏ nhất trong **tất cả phần tử còn lại**.

Ví dụ:

~~~text
left  = [3, 5, 8]
right = [1, 2, 6]

Chọn 1 (right)  -> [1]
Chọn 2 (right)  -> [1, 2]
Chọn 3 (left)   -> [1, 2, 3]
Chọn 5 (left)   -> [1, 2, 3, 5]
Chọn 6 (right)  -> [1, 2, 3, 5, 6]
Chép 8          -> [1, 2, 3, 5, 6, 8]
~~~

### 3.3. Triển khai Python

~~~python
def merge(left, right):
    """Trộn hai danh sách đã sắp không giảm thành danh sách mới."""
    i = j = 0
    result = []

    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1

    result.extend(left[i:])
    result.extend(right[j:])
    return result


def merge_sort(values):
    """Trả một danh sách mới đã sắp xếp, không sửa values."""
    n = len(values)
    if n <= 1:
        return values.copy()

    mid = n // 2
    left_sorted = merge_sort(values[:mid])
    right_sorted = merge_sort(values[mid:])
    return merge(left_sorted, right_sorted)


assert merge_sort([]) == []
assert merge_sort([7]) == [7]
assert merge_sort([8, 3, 5, 1, 6, 2]) == [1, 2, 3, 5, 6, 8]
assert merge_sort([4, 2, 4, -1]) == [-1, 2, 4, 4]
~~~

Trong ví dụ này, `merge_sort` dùng các lát cắt danh sách để tạo bài toán con và trả **danh sách mới**. Đây là bản dễ học, không phải triển khai ít cấp phát nhất.

### 3.4. Ổn định thứ tự (stability)

Thuật toán sắp xếp **ổn định** giữ nguyên thứ tự tương đối của các phần tử có **khóa so sánh bằng nhau**. Trong `merge`, khi hai giá trị bằng nhau ta chọn **phần tử từ dãy bên trái trước** bằng điều kiện `<=`. Điều đó giữ thứ tự tương đối của các phần tử bằng nhau qua mỗi lần trộn, với giả thiết mỗi nửa cũng đã được sắp xếp ổn định.

Ví dụ các bài học có cùng độ ưu tiên:

~~~text
Trước sắp xếp:
(2, "A"), (1, "X"), (2, "B")

Sắp ổn định theo trường priority:
(1, "X"), (2, "A"), (2, "B")
~~~

Đoạn `merge` bên trên dùng so sánh trực tiếp các phần tử, phù hợp với số và các kiểu có quan hệ thứ tự thích hợp. Nếu sắp đối tượng theo trường `priority`, phải sửa phép so sánh để dùng **khóa** thay vì so sánh toàn bộ đối tượng. Tính ổn định đặc biệt quan trọng trong sắp xếp nhiều tiêu chí.

## 4. Vì sao merge sort đúng? Quy nạp và bất biến

Đặc tả: với mọi danh sách hữu hạn gồm các phần tử có quan hệ thứ tự nhất quán, hàm trả một danh sách:

1. Được sắp xếp **không giảm**.
2. Chứa **đúng các phần tử đầu vào với cùng số lần xuất hiện**.
3. Với cách trộn ổn định đã chọn, giữ thứ tự tương đối của các phần tử có khóa bằng nhau.

Để chứng minh, cần giải quyết **hai mức**: thuật toán `MERGE` có đúng không, và thuật toán `MERGE_SORT` dựa trên nó có đúng không.

### 4.1. Bất biến của bước trộn

Giả sử hai dãy con `left` và `right` đã được sắp xếp. Trước mỗi vòng lặp của `merge`, ta duy trì:

- `result` có thứ tự không giảm.
- `result` chứa chính xác những phần tử đã lấy khỏi các tiền tố `left[:i]` và `right[:j]`.
- Mọi phần tử trong `result` không lớn hơn bất kỳ phần tử **chưa lấy** nào; nếu còn cả hai dãy, phần tử nhỏ nhất chưa lấy nằm tại `left[i]` hoặc `right[j]`.

**Khởi tạo:** `result` rỗng; cả ba điều kiện đúng.

**Duy trì:** chọn phần tử nhỏ hơn ở đầu một trong hai phần còn lại. Do hai phần con đã sắp, phần tử này không lớn hơn các phần tử chưa lấy. Thêm nó vào cuối `result` không làm hỏng thứ tự và không làm mất/nhân bản phần tử.

**Kết thúc:** khi một dãy hết, phần còn lại của dãy kia đã được sắp. Vì các phần tử đã lấy trước không lớn hơn phần tử còn lại, nối phần đuôi vào `result` vẫn giữ thứ tự. Mỗi phần tử được đưa vào kết quả đúng một lần.

Vì con trỏ `i` hoặc `j` tăng ở mỗi vòng, số phần tử chưa xử lý giảm. Bước trộn dừng sau hữu hạn thao tác.

### 4.2. Chứng minh merge sort bằng quy nạp mạnh theo độ dài

Gọi \(P(n)\): “`merge_sort` trả đúng một phiên bản đã sắp xếp của mọi danh sách dài \(n\)”.

**Cơ sở:** với \(n=0\) hoặc \(n=1\), danh sách đã có thứ tự và `values.copy()` giữ nguyên các phần tử.

**Bước quy nạp:** xét \(n\ge2\). Chia dãy thành hai phần có độ dài \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\), đều nhỏ hơn \(n\). Theo giả thiết quy nạp mạnh, hai lời gọi con trả đúng hai dãy đã sắp xếp và bảo toàn các phần tử trong từng nửa.

Theo chứng minh `merge`, trộn hai kết quả sẽ tạo một dãy đã sắp và chứa đúng tất cả phần tử hai nửa, tức đúng các phần tử của dãy ban đầu. Vậy \(P(n)\) đúng.

**Tính dừng:** mỗi lời gọi khi \(n>1\) tạo các bài toán con có độ dài nhỏ hơn \(n\). Độ dài là số nguyên không âm và cuối cùng đạt 0 hoặc 1. Do đó thuật toán dừng với mọi danh sách hữu hạn.

Chứng minh này cho thấy **bước kết hợp là cầu nối logic** giữa giả thiết “mỗi bài toán con đúng” và kết luận “bài toán cha đúng”.

## 5. Phân tích thời gian và bộ nhớ của merge sort

Đặt \(T(n)\) là chi phí chạy thuật toán trên dãy \(n\) phần tử theo mô hình:

- So sánh hai phần tử và truy cập phần tử có chi phí hằng số.
- Trộn hai dãy có tổng \(n\) phần tử tốn \(\Theta(n)\).
- Chia dãy thành các phần gần cân đối; việc tạo lát cắt Python cũng tốn thời gian tỷ lệ số phần tử được sao chép.

Ta có hệ thức truy hồi điển hình:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n),
\qquad n\ge2,
\]

với \(T(0),T(1)=\Theta(1)\).

Khi giả sử \(n\) là lũy thừa của 2 để trình bày ngắn:

\[
T(n)=2T(n/2)+\Theta(n).
\]

### 5.1. Đếm công việc theo từng cấp

Ở cấp đầu tiên, phép trộn xử lý \(n\) phần tử. Ở cấp tiếp theo, có hai phép trộn trên hai phần cỡ \(n/2\), tổng công việc vẫn khoảng \(n\). Tiếp tục, ở mỗi cấp:

\[
\text{số bài toán con}\times\text{chi phí mỗi bài toán}
\approx n.
\]

Có khoảng \(\log_2n\) cấp mà công việc ghép đáng kể, nên:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Điều quan trọng là **không** kết luận \(\Theta(\log n)\) chỉ vì cây lời gọi có độ sâu \(\log n\). Ở mỗi độ sâu, nhiều nhánh cùng thực hiện công việc.

### 5.2. Bộ nhớ phụ và chi phí sao chép

Với bản Python dùng `values[:mid]`, `values[mid:]` và tạo danh sách kết quả mới, bộ nhớ bổ sung đỉnh nhìn chung là **\(O(n)\)**, tính cả các lát cắt và danh sách kết quả đang tồn tại. Độ sâu ngăn xếp lời gọi là **\(O(\log n)\)** khi chia gần đôi.

Các bản merge sort dùng mảng phụ tái sử dụng có thể tránh tạo nhiều lát cắt. Trong nhiều triển khai sắp xếp trộn trên mảng, vẫn cần **\(O(n)\)** bộ nhớ phụ để trộn. Với cấu trúc danh sách liên kết và kỹ thuật nối nút phù hợp, cách tổ chức bộ nhớ có thể khác.

**Thời gian \(O(n\log n)\)** không đồng nghĩa **bộ nhớ \(O(\log n)\)**: phải tính cả dữ liệu dùng để kết hợp, không chỉ chiều sâu đệ quy.

## 6. Tìm kiếm nhị phân: khi chỉ cần giải một bài toán con

Chia để trị không nhất thiết phải giải **cả hai nửa**. Nếu dãy đã sắp xếp, khi tìm một mục tiêu ta có thể loại bỏ một nửa ngay sau một phép so sánh.

~~~python
def binary_search(sorted_values, target):
    lo, hi = 0, len(sorted_values)  # Khoảng [lo, hi)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if sorted_values[mid] < target:
            lo = mid + 1
        elif sorted_values[mid] > target:
            hi = mid
        else:
            return mid

    return -1


assert binary_search([], 3) == -1
assert binary_search([1, 3, 5, 8], 5) == 2
assert binary_search([1, 3, 5, 8], 6) == -1
~~~

Ở phiên bản này, **đầu ra là chỉ số của một lần xuất hiện bất kỳ**, không bảo đảm **lần xuất hiện đầu tiên** nếu dữ liệu có phần tử trùng. Nếu đặc tả đòi vị trí đầu tiên, cần dùng một biến thể tìm ranh giới trái.

### 6.1. Vai trò ba bước

| Bước | Tìm kiếm nhị phân |
| --- | --- |
| Chia | Xác định `mid` và phân biệt nửa trái/nửa phải. |
| Trị | Tiếp tục tìm trong **một nửa có khả năng chứa mục tiêu**, hoặc trả ngay khi tìm thấy. |
| Kết hợp | Không cần trộn hai đáp án: trả trực tiếp vị trí tìm được hoặc không tìm thấy. |

Đối với quy trình gọi đệ quy, chi phí có dạng:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1),
\]

và thời gian \(\Theta(\log n)\) ở trường hợp xấu nhất với \(n\ge2\), trong mô hình truy cập mảng và so sánh \(O(1)\). Bản lặp dùng **\(O(1)\)** bộ nhớ phụ; bản đệ quy thông thường thêm **\(O(\log n)\)** bộ nhớ ngăn xếp.

Về phân loại, một số tài liệu dùng thuật ngữ **giảm để trị (decrease and conquer)** cho những thuật toán chỉ giữ một bài toán con sau mỗi bước; số khác xem tìm nhị phân là ví dụ đơn giản của chia để trị. Khác biệt tên gọi không thay đổi bản chất: **nhờ đặc tính dữ liệu đã sắp, ta loại được phần không cần giải**.

### 6.2. Điều kiện quyết định tính đúng

Nếu dãy không sắp xếp, một phần tử ở giữa nhỏ hơn mục tiêu **không** chứng minh rằng mọi phần tử bên trái nhỏ hơn mục tiêu. Lý do để loại bỏ một nửa đã bị phá vỡ. Do đó, **tiền điều kiện** là phần bắt buộc của thiết kế, không phải một chú thích tùy chọn.

## 7. Kết hợp khó hơn: đoạn con có tổng lớn nhất

Bài toán **maximum subarray** yêu cầu: cho một dãy số nguyên **không rỗng**, tìm một **đoạn liên tiếp không rỗng** có tổng lớn nhất.

Ví dụ:

~~~text
Dãy:        [-2, 1, -3, 4, -1, 2, 1, -5, 4]
Đoạn chọn:              [4, -1, 2, 1]
Tổng:                  4 - 1 + 2 + 1 = 6
~~~

Ta có thể chia dãy ở vị trí giữa thành nửa trái và nửa phải. Đoạn tối ưu của toàn dãy thuộc **một trong ba loại**:

1. Nằm **hoàn toàn bên trái**.
2. Nằm **hoàn toàn bên phải**.
3. **Cắt qua ranh giới** giữa hai nửa.

Nếu chỉ lấy đáp án lớn hơn trong hai nửa, ta sẽ bỏ sót trường hợp thứ ba.

### 7.1. Tìm đoạn tốt nhất cắt qua ranh giới

Gọi `mid` là vị trí đầu tiên của nửa phải trong khoảng \([lo,hi)\). Một đoạn **cắt qua ranh giới** bắt buộc:

- Kết thúc phần bên trái ở chỉ số `mid-1`.
- Bắt đầu phần bên phải ở chỉ số `mid`.

Vì vậy, nó là tổng của:

- Một **hậu tố không rỗng lớn nhất** của nửa trái.
- Một **tiền tố không rỗng lớn nhất** của nửa phải.

Ta duyệt từ `mid-1` ngược về `lo` để tìm hậu tố có tổng lớn nhất; duyệt từ `mid` tới `hi-1` để tìm tiền tố có tổng lớn nhất. Tổng của hai giá trị là tổng tốt nhất cho một đoạn cắt qua ranh giới.

Đó là cách **kết hợp lời giải con với thông tin bổ sung**: chỉ có tổng tốt nhất mỗi nửa là chưa đủ; cần tính thêm các trường hợp vượt ranh giới.

### 7.2. Triển khai tham chiếu

~~~python
def max_subarray_divide_conquer(values):
    """Trả (tổng lớn nhất, start, end), đoạn [start, end).

    Tiền điều kiện: values là danh sách số nguyên không rỗng.
    """
    if not values:
        raise ValueError("Đoạn con phải không rỗng")

    def solve(lo, hi):
        if hi - lo == 1:
            return (values[lo], lo, hi)

        mid = lo + (hi - lo) // 2
        best_left = solve(lo, mid)
        best_right = solve(mid, hi)

        running = 0
        left_sum = float("-inf")
        left_start = mid - 1
        for i in range(mid - 1, lo - 1, -1):
            running += values[i]
            if running > left_sum:
                left_sum = running
                left_start = i

        running = 0
        right_sum = float("-inf")
        right_end = mid + 1
        for j in range(mid, hi):
            running += values[j]
            if running > right_sum:
                right_sum = running
                right_end = j + 1

        crossing = (left_sum + right_sum, left_start, right_end)
        return max((best_left, best_right, crossing),
                   key=lambda item: item[0])

    return solve(0, len(values))


assert max_subarray_divide_conquer(
    [-2, 1, -3, 4, -1, 2, 1, -5, 4]
) == (6, 3, 7)
assert max_subarray_divide_conquer([-4, -2, -9]) == (-2, 1, 2)
assert max_subarray_divide_conquer([7]) == (7, 0, 1)
~~~

**Chú ý về số âm:** khi yêu cầu đoạn con **không rỗng**, đoạn tốt nhất của dãy toàn số âm có tổng âm. Không được tùy tiện khởi tạo tổng tối ưu toàn cục bằng 0 rồi trả đoạn rỗng.

Với các đoạn có tổng bằng nhau, bản cài đặt chọn kết quả đầu tiên theo thứ tự kiểm tra `best_left`, `best_right`, `crossing`. Nếu cần quy tắc phá hòa cụ thể như “ưu tiên đoạn ngắn nhất” hoặc “chỉ số bắt đầu nhỏ nhất”, phải đặc tả và thay quy tắc so sánh.

### 7.3. Chứng minh tính đúng

Chứng minh bằng quy nạp theo độ dài \([lo,hi)\):

**Cơ sở:** đoạn dài 1 có đúng một đoạn con không rỗng, nên trả chính phần tử đó là đúng.

**Bước quy nạp:** giả sử lời gọi trên nửa trái và nửa phải tìm đúng đoạn tốt nhất của từng nửa. Mọi đoạn liên tiếp của toàn khoảng hoặc nằm gọn trong một nửa, hoặc chứa cả `mid-1` và `mid`. Hai loại đầu đã được xét bằng hai lời gọi con; loại cuối được xét bằng tổng của hậu tố trái lớn nhất và tiền tố phải lớn nhất. Chọn tổng lớn nhất trong ba ứng viên sẽ cho đoạn tối ưu toàn khoảng.

**Tính dừng:** khi độ dài \(n>1\), hai khoảng con đều ngắn hơn; cuối cùng độ dài bằng 1.

### 7.4. Chi phí và một phương án tốt hơn

Hai lời gọi con mỗi lần xử lý khoảng cỡ \(n/2\). Việc tìm hậu tố trái và tiền tố phải tốn \(\Theta(n)\), nên:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

Hàm dùng chỉ số `lo,hi`, không tạo lát cắt; bộ nhớ phụ ngoài dữ liệu đầu vào chủ yếu là **ngăn xếp đệ quy \(O(\log n)\)** và các biến cục bộ hằng số mỗi lời gọi.

Tuy nhiên, bài toán này còn có **thuật toán Kadane** dùng quy hoạch trạng thái tuyến tính, chạy trong **\(O(n)\)** thời gian và \(O(1)\) bộ nhớ phụ nếu chỉ cần giá trị/tọa độ, với cách cập nhật thích hợp. Vì vậy, ví dụ này rất hữu ích để hiểu **kết hợp đáp án con**, nhưng không có nghĩa chia để trị luôn là thiết kế nhanh nhất cho mọi bài toán.

## 8. Kết hợp thông minh để giảm số bài toán con: nhân Karatsuba

Không phải lúc nào lời giải con chỉ cần ghép danh sách. Đôi khi **biến đổi đại số ở bước kết hợp** giúp ta giảm số phép tính con đáng kể.

Đối với hai số nguyên không âm lớn \(x,y\), chọn một cơ số \(B\ge2\) và số chữ số \(m\) để viết:

\[
x=x_1B^m+x_0,\qquad
y=y_1B^m+y_0.
\]

Nhân theo cách khai triển thông thường:

\[
xy=x_1y_1B^{2m}+(x_1y_0+x_0y_1)B^m+x_0y_0.
\]

Cách này dường như cần **bốn** phép nhân con cỡ một nửa:

\[
x_1y_1,\quad x_1y_0,\quad x_0y_1,\quad x_0y_0.
\]

Ý tưởng **Karatsuba** chỉ cần **ba** phép nhân con:

\[
z_2=x_1y_1,\qquad z_0=x_0y_0,
\]

\[
z_s=(x_1+x_0)(y_1+y_0).
\]

Khi đó:

\[
x_1y_0+x_0y_1=z_s-z_2-z_0.
\]

Vì vậy:

\[
\boxed{xy=z_2B^{2m}+(z_s-z_2-z_0)B^m+z_0.}
\]

### 8.1. Ví dụ với số nhỏ

Chọn \(B=10\), \(m=1\), \(x=12\), \(y=34\):

~~~text
x1=1, x0=2
y1=3, y0=4

z2 = 1*3 = 3
z0 = 2*4 = 8
zs = (1+2)*(3+4) = 21
middle = 21-3-8 = 10

xy = 3*100 + 10*10 + 8 = 408
~~~

### 8.2. Phân tích

Với \(n\) là số chữ số của đầu vào và phép cộng/trừ/split trên các số \(n\) chữ số được tính chi phí \(O(n)\), Karatsuba có truy hồi điển hình:

\[
T(n)=3T(n/2)+\Theta(n).
\]

Do đó:

\[
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1{,}585}).
\]

Nó cải thiện về mặt tiệm cận so với phương pháp nhân theo từng cặp chữ số có chi phí \(\Theta(n^2)\) trong mô hình thông thường. Nhưng với số nhỏ, hằng số và chi phí gọi hàm khiến phép nhân trực tiếp có thể nhanh hơn. Thực tế các thư viện số nguyên lớn đã có những thuật toán nội bộ tối ưu; không nên triển khai Karatsuba tự viết rồi mặc định nó sẽ nhanh hơn phép nhân chuẩn của ngôn ngữ.

**Bài học thiết kế:** đôi khi bước **kết hợp** không chỉ dùng các kết quả có sẵn mà còn giúp **định nghĩa lại những bài toán con cần giải** theo cách tiết kiệm công việc.

## 9. Hệ thức truy hồi: mô tả chi phí chia – giải – kết hợp

Một dạng phổ biến với các bài toán con **cân đối** là:

\[
\boxed{T(n)=aT(n/b)+f(n),}
\]

trong đó:

- \(n\): kích thước bài toán gốc.
- \(a\): số lời gọi con ở mỗi bước (thường là hằng số).
- \(n/b\): kích thước xấp xỉ của mỗi bài toán con, với \(b>1\).
- \(f(n)\): chi phí **chia, kết hợp và công việc ngoài lời gọi con**.
- \(T(1)\): chi phí của trường hợp cơ sở.

Khi \(n\) không chia hết cho \(b\), truy hồi thực tế dùng làm tròn lên/xuống. Các công thức tiệm cận thường vẫn áp dụng nếu những thay đổi do làm tròn đáp ứng các giả thiết của phân tích.

### 9.1. Phân biệt hệ thức tính giá trị và hệ thức tính thời gian

Ví dụ `sum(n) = n + sum(n-1)` mô tả **giá trị** của phép tính tổng. Nhưng để tìm thời gian, ta xét:

\[
T(n)=T(n-1)+\Theta(1).
\]

Tương tự, merge sort không có “giá trị trả về” bằng \(2T(n/2)+n\). Công thức đó mô tả **chi phí thực thi**, không phải danh sách đã sắp xếp.

### 9.2. Cây truy hồi và công việc từng cấp

Với:

\[
T(n)=aT(n/b)+f(n),
\]

ở cấp \(i\) có khoảng \(a^i\) bài toán con, mỗi bài cỡ \(n/b^i\). Công việc **ngoài các lời gọi con** tại cấp này xấp xỉ:

\[
a^i f(n/b^i).
\]

Chiều sâu đến trường hợp kích thước 1 là khoảng \(\log_b n\). Vì vậy, muốn ước lượng tổng thời gian, ta cộng công việc **tất cả các cấp**, bao gồm chi phí ở lá.

Ví dụ:

| Truy hồi | Công việc điển hình | Thời gian |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | Một nhánh, chi phí hằng số/cấp | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2)+\Theta(1)\) | Có khoảng \(n\) nút/lá | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+\Theta(n)\) | Khoảng \(n\) công việc mỗi cấp | \(\Theta(n\log n)\) |
| \(T(n)=3T(n/2)+\Theta(n)\) | Số lá tăng nhanh hơn công việc một cấp trộn | \(\Theta(n^{\log_2 3})\) |
| \(T(n)=2T(n/2)+\Theta(n^2)\) | Công việc gần gốc chi phối | \(\Theta(n^2)\) |

Những kết quả trên giả định các hệ thức thực sự mô tả thuật toán đang phân tích, kích thước đầu vào hợp lệ và \(T(1)=\Theta(1)\).

## 10. Định lý Master: công cụ phân tích các truy hồi cân đối

**Định lý Master** giúp giải nhiều truy hồi dạng \(T(n)=aT(n/b)+f(n)\). Đặt:

\[
c=\log_b a.
\]

Đại lượng \(n^c\) có thể xem là quy mô chi phí xuất phát từ **cấu trúc phân nhánh** của cây truy hồi. Ta so sánh \(f(n)\) với \(n^c\).

### 10.1. Trường hợp 1 — công việc ở lá chi phối

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{c-\varepsilon}),
\]

thì dưới các giả thiết tiêu chuẩn:

\[
T(n)=\Theta(n^c).
\]

Ví dụ:

\[
T(n)=4T(n/2)+\Theta(n).
\]

Ở đây \(c=\log_2 4=2\), còn \(f(n)=\Theta(n)\) nhỏ hơn \(n^2\) một bậc đa thức. Do đó \(T(n)=\Theta(n^2)\).

### 10.2. Trường hợp 2 — công việc các cấp tương đối cân bằng

Khi:

\[
f(n)=\Theta(n^c),
\]

ta có:

\[
T(n)=\Theta(n^c\log n).
\]

Ví dụ merge sort:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Với \(a=b=2\), \(c=1\), và \(f(n)=\Theta(n^1)\), suy ra:

\[
T(n)=\Theta(n\log n).
\]

Một mở rộng thường gặp: nếu \(f(n)=\Theta(n^c\log^k n)\) với \(k\ge0\), ta được \(\Theta(n^c\log^{k+1} n)\), trong phiên bản định lý hỗ trợ dạng này.

### 10.3. Trường hợp 3 — công việc gần gốc chi phối

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{c+\varepsilon}),
\]

và thỏa **điều kiện chính quy** (regularity), chẳng hạn có hằng \(0<q<1\) để \(a f(n/b)\le q f(n)\) với \(n\) đủ lớn, thì:

\[
T(n)=\Theta(f(n)).
\]

Ví dụ:

\[
T(n)=2T(n/2)+\Theta(n^2)
\]

có \(c=1\), \(f(n)=\Theta(n^2)\), và \(2(n/2)^2=n^2/2\) đáp ứng điều kiện chính quy. Vậy \(T(n)=\Theta(n^2)\).

### 10.4. Giới hạn của định lý Master

Không nên áp dụng máy móc khi:

- Hai bài toán con có kích thước **không cân đối hoặc không cùng tỷ lệ**, như \(T(n/3)+T(2n/3)+\Theta(n)\).
- Số lời gọi con hoặc tỷ lệ chia **phụ thuộc vào \(n\)** theo cách không phù hợp dạng chuẩn.
- \(f(n)\) không thuộc các trường hợp định lý đang dùng, hoặc thiếu điều kiện chính quy.
- Có **các bài toán con trùng lặp** nhưng thuật toán lưu cache khiến số lần thực hiện khác hẳn cây gọi ngây thơ.
- Có chi phí I/O, đồng bộ hoặc truyền mạng làm mô hình \(f(n)\) không còn phản ánh chi phí quan trọng.

Trong những trường hợp đó, có thể dùng **cây truy hồi, thế (substitution), quy nạp, hoặc một định lý khác**. Kỹ năng quan trọng không phải chỉ thuộc công thức, mà là **xây truy hồi đúng từ hành vi thuật toán**.

## 11. Phân chia cân đối và chi phí kết hợp

Chia một bài toán thành hai phần không có nghĩa tự động được cây cân đối.

### 11.1. Chia lệch có thể làm thuật toán chậm

Giả sử một thuật toán tại mỗi bước tạo hai phần có kích thước \(1\) và \(n-1\), sau đó làm thêm \(\Theta(n)\) công việc. Khi đó:

\[
T(n)=T(n-1)+T(1)+\Theta(n)
=T(n-1)+\Theta(n).
\]

Tổng chi phí:

\[
\Theta(n+(n-1)+\cdots+1)=\Theta(n^2).
\]

Trong khi đó, nếu chia gần đôi và kết hợp \(\Theta(n)\), công thức thường là \(\Theta(n\log n)\).

**Quicksort** là ví dụ nổi bật: sau bước **phân hoạch** (*partition*), hai phần có kích thước phụ thuộc vào vị trí pivot. Nếu thường xuyên chia rất lệch, trường hợp xấu nhất có thể là \(\Theta(n^2)\). Với cách chọn pivot ngẫu nhiên phù hợp và giả thiết thường dùng, thời gian **kỳ vọng** là \(\Theta(n\log n)\).

Quicksort không cần một bước **trộn hai dãy đã sắp** như merge sort: công việc định vị các phần tử tương đối so với pivot đã được thực hiện ở **bước phân hoạch**, và sau khi hai phần con được sắp, việc ghép thứ tự chủ yếu là sự sắp đặt đã có.

### 11.2. Chi phí tạo dữ liệu con

Hai cách chia cùng số phần tử nhưng có chi phí khác nhau:

~~~python
# Cách dễ hiểu nhưng tạo danh sách mới
left = values[:mid]
right = values[mid:]

# Cách chỉ truyền biên, không sao chép phần tử
def solve_range(values, lo, hi):
    # Xử lý trên khoảng [lo, hi) của cùng một mảng
    ...
~~~

Lát cắt của `list` trong Python tạo bản sao vùng dữ liệu được chọn, tốn thời gian và bộ nhớ theo độ dài phần cắt. Truyền hai chỉ số thường chỉ tốn một lượng thông tin nhỏ, nhưng khiến thuật toán phải cẩn thận với **quy ước khoảng** và việc sửa dữ liệu dùng chung.

Đánh đổi giữa hai cách tùy mục tiêu: **dễ đọc, ít lỗi chỉ số, giảm cấp phát hay cho phép xử lý song song**.

### 11.3. Kết hợp có thể là nút thắt

Trong merge sort, mỗi lần trộn phải đọc hầu hết các phần tử của hai nửa, nên chi phí kết hợp là \(\Theta(n)\). Với bài toán tìm giá trị lớn nhất, kết hợp chỉ là một phép lấy `max`, tốn \(\Theta(1)\) sau khi có hai đáp án con.

Nếu lời giải con không mang đủ thông tin, kết hợp có thể buộc **quét lại dữ liệu** hoặc thực hiện thêm các phép tính đắt tiền. Đôi khi thiết kế trạng thái trả về phong phú hơn lại giảm công việc:

- Tính tổng đoạn con lớn nhất có thể trả đồng thời **tổng toàn đoạn, tiền tố tốt nhất, hậu tố tốt nhất, đoạn con tốt nhất** để kết hợp từ hai nửa bằng công thức hằng số.
- Một cây tìm kiếm có thể lưu **kích thước cây con** để nhanh chóng trả lời truy vấn thứ tự, với trách nhiệm cập nhật metadata khi cây thay đổi.

Điểm chung là chọn **thông tin tóm tắt đủ để kết hợp**, thay vì lưu mọi chi tiết hoặc thiếu thông tin cần thiết.

## 12. Đệ quy, chia để trị và quy hoạch động: phân biệt đúng

Ba khái niệm này liên quan nhưng không đồng nghĩa.

### 12.1. Đệ quy là cách diễn đạt một quy tắc

Một hàm đệ quy có thể gọi lại chính nó:

~~~python
def factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Đây là công thức giảm từ \(n\) xuống \(n-1\), không phải ví dụ điển hình của việc chia bài toán thành **nhiều phần độc lập**. Đệ quy là cơ chế tổ chức lời giải; chia để trị là chiến lược thiết kế có thể dùng đệ quy hoặc thực hiện theo cách lặp/từ dưới lên.

### 12.2. Chia để trị thường hướng tới những phần tương đối độc lập

Ở merge sort, hai nửa không chứa cùng một phần tử. Ta giải chúng riêng rồi trộn. Những lời gọi con này không yêu cầu tính lại cùng một trạng thái bài toán theo cách phổ biến trong Fibonacci ngây thơ.

### 12.3. Quy hoạch động giúp xử lý bài toán con trùng lặp

Hãy xem Fibonacci:

\[
F(n)=F(n-1)+F(n-2).
\]

Nếu gọi đệ quy trực tiếp, `F(n-2)` có thể xuất hiện ở nhiều nhánh. Cây lời gọi có **các bài toán con trùng nhau**, nên nhiều kết quả bị tính lại:

~~~text
F(5)
├── F(4)
│   ├── F(3)
│   └── F(2)
└── F(3)   <- F(3) bị tính lần nữa
~~~

**Memoization** lưu kết quả `F(k)` đã tính để lần gặp sau tra lại. Tính mỗi trạng thái khác nhau một lần có thể giảm số bài toán con tính thực tế từ cấp số mũ về \(O(n)\) trong mô hình phép cộng chi phí hằng số. Với \(n\) rất lớn, chi phí phép toán trên số nguyên nhiều chữ số cũng cần được tính nếu phân tích chính xác ở mức bit.

| Khái niệm | Câu hỏi trung tâm |
| --- | --- |
| **Đệ quy** | Lời giải được định nghĩa dựa trên lời gọi nhỏ hơn thế nào? |
| **Chia để trị** | Chia thành những bài toán con nào và ghép đáp án ra sao? |
| **Quy hoạch động** | Những trạng thái con nào bị lặp, và làm sao lưu/tái sử dụng kết quả? |

Không nên mặc định **mọi đệ quy nhiều nhánh** đều là chia để trị hiệu quả. Phải xem phần con có độc lập hay trùng lặp và tổng số công việc là bao nhiêu.

## 13. Chia để trị trong hệ thống dữ liệu thực tế

Chiến lược chia nhỏ và kết hợp rất hữu ích ngoài các ví dụ mảng trong RAM, nhưng **môi trường thực thi thay đổi chi phí**.

### 13.1. Sắp xếp ngoài bộ nhớ (external merge sort)

Khi dữ liệu quá lớn để chứa trong RAM:

1. Đọc từng khối dữ liệu đủ nhỏ để xử lý trong bộ nhớ.
2. Sắp xếp các khối thành những **run** đã sắp thứ tự và ghi xuống thiết bị lưu trữ.
3. Trộn nhiều run đã sắp thành những run lớn hơn, có thể qua nhiều lượt.
4. Thu được một chuỗi cuối cùng đã sắp xếp.

Đây vẫn là tinh thần **chia – giải – kết hợp**, nhưng chi phí chủ yếu có thể nằm ở **đọc/ghi đĩa**, số lượt truyền dữ liệu và bộ đệm, không chỉ số phép so sánh. Trộn nhiều đường (*multiway merge*) thường dùng hàng đợi ưu tiên để chọn phần tử đầu nhỏ nhất trong các run.

### 13.2. Thống kê phân tán: kết hợp kết quả không được sai ngữ nghĩa

Giả sử các máy cùng xử lý những phân đoạn dữ liệu **không chồng lặp**, mỗi máy tính tổng điểm và số lượng bản ghi của mình:

~~~text
Máy A: 10 bản ghi, tổng = 50, trung bình = 5
Máy B: 100 bản ghi, tổng = 900, trung bình = 9
~~~

Nếu chỉ lấy **trung bình của hai trung bình**:

\[
\frac{5+9}{2}=7,
\]

ta có kết quả **sai** cho toàn bộ 110 bản ghi, vì hai phân đoạn có kích thước khác nhau.

Để kết hợp đúng, mỗi lời giải con nên trả **cặp (tổng, số lượng)**:

\[
(S_1,N_1)\oplus(S_2,N_2)
=(S_1+S_2,N_1+N_2).
\]

Sau khi ghép:

\[
\overline x=\frac{S_1+S_2}{N_1+N_2}
=\frac{50+900}{10+100}
=\frac{950}{110}\approx8{,}636.
\]

~~~python
def combine_stats(left, right):
    sum_left, count_left = left
    sum_right, count_right = right
    return (sum_left + sum_right,
            count_left + count_right)


total, count = combine_stats((50, 10), (900, 100))
assert (total, count) == (950, 110)
assert abs(total / count - 950 / 110) < 1e-12
~~~

Nếu các phân đoạn độc lập, bao phủ đúng dữ liệu và không có bản ghi trùng, phép kết hợp cặp tổng/đếm có tính **kết hợp** (*associative*) về mặt số học lý tưởng:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Nhờ vậy, có thể ghép các phần theo nhiều dạng cây khác nhau. Tuy nhiên, số dấu phẩy động hữu hạn có sai số làm tròn, nên thứ tự cộng khác nhau **có thể** làm kết quả cuối lệch chút ít. Với yêu cầu độ chính xác cao, cần mô tả mô hình số học hoặc kỹ thuật tổng ổn định phù hợp.

**Thông điệp quan trọng:** trước khi chia công việc lên nhiều máy, phải xác định **đủ dữ liệu tóm tắt để kết hợp đúng**.

### 13.3. Chia dữ liệu có thể gây chi phí mạng

Trong một hệ thống phân tán, chia nhỏ có thể làm tăng:

- Chi phí **truyền các phần dữ liệu** đến các máy.
- Chi phí **đồng bộ** và chờ nhánh chậm nhất.
- Chi phí **tái thử** khi một nhánh thất bại.
- Chi phí **gộp kết quả**, nhất là khi cần chuyển nhiều dữ liệu qua mạng.
- Rủi ro kết quả trùng/lạc nếu hệ thống xử lý sự kiện theo cơ chế giao ít nhất một lần.

Vì vậy, một thuật toán có thời gian CPU tốt trên một máy chưa chắc có độ trễ đầu cuối tốt khi phân tán. Cần xem **băng thông, độ trễ mạng, dung lượng bộ nhớ, nhất quán dữ liệu và kích thước các phần**.

### 13.4. Cơ sở dữ liệu và xử lý truy vấn

Hệ quản trị cơ sở dữ liệu có thể chia công việc thành quét từng phân vùng, tính tổng hợp từng phần, rồi gộp kết quả. Nhưng điều này phải dựa vào **tính chất của phép toán**:

- Tổng, đếm: có thể ghép bằng cộng nếu phân hoạch không chồng lặp.
- Trung bình: cần lưu **tổng và số lượng**, không chỉ trung bình từng phân đoạn.
- Tìm giá trị lớn nhất: ghép bằng phép `max`.
- Loại bỏ trùng: có thể cần tập khóa hoặc cơ chế tương đương; không thể chỉ cộng các số đếm từng phần nếu các phần có phần tử trùng.

Một biểu thức SQL có thể chỉ nêu **kết quả cần lấy**; bộ tối ưu truy vấn quyết định cách chia, dùng chỉ mục và kết hợp. Thuật toán ở tầng lưu trữ cần được đánh giá bằng cả chi phí I/O và tài nguyên hệ thống.

## 14. Chia để trị và xử lý song song

Hai lời gọi con độc lập có thể **tiến hành đồng thời** trên nhiều luồng hoặc nhiều máy. Nhưng việc có hai nhánh không bảo đảm chương trình sẽ tự động chạy nhanh hơn.

Ta cần phân biệt:

- **Work \(W\):** tổng lượng công việc nếu cộng tất cả các thao tác.
- **Span \(S\)** (hay *critical-path length*): độ dài đường phụ thuộc dài nhất, tức phần việc không thể rút ngắn chỉ bằng cho các nhánh độc lập chạy đồng thời.
- **Số bộ xử lý \(p\):** tài nguyên có thể chạy các phần độc lập.

Trong mô hình song song lý tưởng:

\[
T_p\ge\max(W/p,S).
\]

Đây là **cận dưới**; không phải cam kết đạt đúng thời gian ấy. Chi phí tạo tác vụ, cấp phát, truyền dữ liệu và đồng bộ có thể làm thời gian thực lớn hơn nhiều.

### 14.1. Ví dụ cộng tổng theo cây

Chia dãy thành hai nửa, tính tổng hai nửa song song, cuối cùng cộng hai kết quả:

~~~text
sum([a,b,c,d,e,f,g,h])
          /                \
sum([a,b,c,d])       sum([e,f,g,h])
     /    \               /    \
sum(a,b)  sum(c,d)     sum(e,f) sum(g,h)
~~~

Nếu có đủ bộ xử lý, mỗi bước cộng tốn thời gian hằng số và việc phân hoạch không tạo chi phí đáng kể, **tổng công việc** là \(\Theta(n)\) còn **span** của cây cộng cân đối là \(\Theta(\log n)\). Nhưng khi chạy trên một máy với đầu vào nhỏ, overhead tạo tác vụ có thể khiến cách cộng tuần tự nhanh hơn.

### 14.2. Parallel merge sort có nút thắt kết hợp

Trong bản merge sort đơn giản, hai nhánh sắp xếp có thể song song, nhưng phép trộn cuối **theo phiên bản tuần tự** tốn \(\Theta(n)\). Do đó, đường găng vẫn có một bước tuyến tính ở mức gốc. Nếu muốn cải thiện hơn nữa, cần **thuật toán trộn song song** hoặc thay thiết kế, chứ không chỉ chạy hai lời gọi con bằng hai luồng.

**Quy tắc thiết kế:** xác định rõ phần nào độc lập, phần nào phải chờ và phần kết hợp có thể song song được hay không.

## 15. Những lỗi thường gặp khi thiết kế chia để trị

| Lỗi | Biểu hiện | Hệ quả | Cách sửa |
| --- | --- | --- | --- |
| **Chia nhưng không giảm quy mô** | Gọi lại trên đúng khoảng \([lo,hi)\) cũ | Có thể không dừng | Chứng minh độ đo kích thước giảm ở mọi nhánh. |
| **Thiếu trường hợp cơ sở** | Chia mãi mảng rỗng hoặc một phần tử | Tràn stack / vòng gọi vô hạn | Định nghĩa rõ dữ liệu nhỏ nhất và kết quả trực tiếp. |
| **Kết hợp thiếu trường hợp** | Chỉ xét đoạn tốt nhất ở hai nửa | Bỏ sót đoạn tối ưu cắt ranh giới | Phân loại mọi dạng đáp án trước khi chọn hàm kết hợp. |
| **Trộn sai quy tắc** | Chọn phần tử lớn hơn trước khi tạo dãy tăng | Kết quả không sắp xếp | Chứng minh bất biến trộn và thử các dữ liệu trùng/biên. |
| **Chia quá lệch** | Một nhánh dài \(n-1\), một nhánh dài 1 | Cây sâu và thời gian có thể thành \(\Theta(n^2)\) | Chọn chiến lược phân hoạch phù hợp và phân tích trường hợp xấu. |
| **Nhầm độ sâu với tổng công việc** | Cây sâu \(\log n\) nên kết luận luôn \(O(\log n)\) | Bỏ qua mọi nhánh khác | Cộng công việc của từng cấp hoặc giải truy hồi. |
| **Bỏ qua sao chép** | Tạo lát cắt mỗi lời gọi nhưng tính chi phí chia bằng 0 | Ước lượng sai thời gian/bộ nhớ | Tính chi phí phân hoạch, cấp phát, trộn và stack. |
| **Giải lặp cùng trạng thái** | Fibonacci đệ quy ngây thơ | Cây lời gọi bùng nổ | Xem xét memoization hoặc quy hoạch động. |
| **Gộp kết quả sai ngữ nghĩa** | Trung bình các trung bình của hai nhóm khác cỡ | Kết quả thống kê sai | Trả thông tin tóm tắt đủ, ví dụ tổng và số lượng. |
| **Không xác định xử lý hòa** | Hai đoạn tổng lớn nhất bằng nhau | Các bản triển khai trả kết quả khác nhau | Quy định luật chọn khi nhiều đáp án hợp lệ. |
| **Cho rằng song song luôn nhanh** | Chia thành hàng nghìn tác vụ nhỏ | Tăng overhead và chi phí đồng bộ | Đặt ngưỡng xử lý tuần tự, đo thực nghiệm. |
| **Quên tính nhất quán dữ liệu** | Các nhánh cùng sửa dữ liệu chung | Race condition và kết quả không xác định | Dùng phân vùng độc lập, kết hợp có kiểm soát, cơ chế đồng bộ khi cần. |

### 15.1. Một ví dụ lỗi phân hoạch

Trong bài toán đệ quy dùng khoảng nửa mở \([lo,hi)\), nếu `mid=lo+(hi-lo)//2` và \(hi-lo=1\), việc gọi lại trên \([lo,mid)\) và \([mid,hi)\) sẽ tạo một nửa rỗng, một nửa **dài 1 như ban đầu**. Nếu không xử lý cơ sở \(n\le1\), một nhánh không nhỏ đi.

**Cách sửa:** đặt cơ sở trước khi chia và chứng minh rằng mọi lời gọi đệ quy ở nhánh còn lại có kích thước **nghiêm ngặt nhỏ hơn**.

### 15.2. Khi nào nên dừng chia sớm?

Trong thư viện sắp xếp thực tế, có thể chuyển sang phương pháp đơn giản cho đoạn rất nhỏ, chẳng hạn insertion sort, vì chi phí gọi đệ quy và tạo cấu trúc phụ trở nên tương đối lớn ở kích thước nhỏ.

Ngưỡng chuyển phương pháp là **lựa chọn thiết kế dựa trên đo đạc**, không phải một số cố định đúng cho mọi ngôn ngữ, CPU, kiểu dữ liệu và môi trường.

## 16. Quy trình thiết kế một lời giải chia để trị

Khi gặp bài toán mới, có thể áp dụng checklist theo thứ tự:

**Bước 1 — Đặc tả.** Xác định đầu vào, đầu ra, tiền điều kiện, trường hợp không có lời giải và quy tắc chọn khi có nhiều đáp án.

**Bước 2 — Chọn cách chia.** Mỗi phần có cùng kiểu bài toán không? Các phần cân đối không? Có chồng lặp hoặc dùng chung dữ liệu không?

**Bước 3 — Chọn trường hợp cơ sở.** Đoạn rỗng, một phần tử hoặc kích thước ngưỡng sẽ được xử lý trực tiếp như thế nào?

**Bước 4 — Thiết kế kết quả con.** Chỉ trả một giá trị có đủ để ghép đáp án không? Có cần trả thêm thông tin như ranh giới, tổng, tiền tố, hậu tố hoặc số lượng?

**Bước 5 — Chứng minh kết hợp.** Phân loại **mọi** kiểu lời giải của bài toán cha, rồi cho thấy hàm kết hợp xét đủ các khả năng.

**Bước 6 — Chứng minh tính dừng.** Xác định độ đo không âm giảm ở mỗi nhánh, ví dụ độ dài đoạn \(n\), số nút cây con hoặc kích thước miền tìm kiếm.

**Bước 7 — Xây truy hồi.** Ghi số bài toán con, kích thước mỗi bài toán con và chi phí ngoài lời gọi con. Phân biệt phần công việc trùng lặp với phần dùng cache.

**Bước 8 — Phân tích bộ nhớ và hệ thống.** Tính cả ngăn xếp, bản sao dữ liệu, bộ đệm trộn, I/O, truyền mạng và đồng bộ khi phù hợp.

**Bước 9 — Kiểm thử và so sánh.** Kiểm tra đầu vào nhỏ, rỗng, trùng, biên, lệch, tất cả âm hoặc các trường hợp đặc thù; đối chiếu với một lời giải tham chiếu đơn giản.

**Bước 10 — Đo thực tế.** Sau khi bảo đảm tính đúng, so sánh hiệu năng trên dữ liệu và môi trường đại diện. Không mặc định chia để trị tốt hơn mọi phương án khác.

## 17. Bài tập thực hành có đáp án phân tích

### Bài 1 — Chỉ ra ba bước trong merge sort

**Đề:** Với dãy `[9, 1, 7, 2]`, hãy mô tả chia, trị, kết hợp.

**Gợi ý giải:** chia thành `[9,1]` và `[7,2]`; tiếp tục đến từng phần tử; trộn thành `[1,9]` và `[2,7]`; cuối cùng trộn thành `[1,2,7,9]`. Chỉ sắp hai nửa mà **không trộn** thì dãy gốc chưa có thứ tự.

### Bài 2 — Vì sao trộn cần hai con trỏ?

**Đề:** Hai dãy `[1,4,8]` và `[2,4,9]` đã sắp. Hãy cho kết quả và giải thích cách giữ ổn định.

**Gợi ý giải:** kết quả `[1,2,4,4,8,9]`. Duy trì con trỏ ở phần tử nhỏ nhất chưa dùng của mỗi dãy, chọn phần tử nhỏ hơn. Khi khóa bằng nhau, lấy phần tử từ dãy **trái trước** để giữ thứ tự tương đối của các phần tử có cùng khóa.

### Bài 3 — Cây truy hồi

**Đề:** Cho \(T(n)=2T(n/2)+\Theta(1)\), \(T(1)=\Theta(1)\), với \(n\) là lũy thừa của 2. Chi phí là bao nhiêu?

**Gợi ý giải:** có khoảng \(n\) lá, mỗi nút trả chi phí hằng số, tổng số nút là \(2n-1\). Vậy \(T(n)=\Theta(n)\), **không phải** \(\Theta(\log n)\) dù độ sâu cây là \(\log_2 n\).

### Bài 4 — Một nhánh hay hai nhánh

**Đề:** So sánh \(T_1(n)=T_1(n/2)+\Theta(1)\) và \(T_2(n)=2T_2(n/2)+\Theta(1)\).

**Gợi ý giải:** \(T_1(n)=\Theta(\log n)\) vì chỉ theo **một nhánh**; \(T_2(n)=\Theta(n)\) vì phải giải **hai nhánh**, nên tổng số nút trong cây tăng theo \(n\). Số nhánh được giải quyết làm thay đổi thời gian ngay cả khi kích thước từng nhánh đều giảm một nửa.

### Bài 5 — Đoạn tốt nhất băng qua ranh giới

**Đề:** Với `[4,-1,2,-3]`, chia ở giữa thành `[4,-1]` và `[2,-3]`. Có thể chỉ lấy đáp án tốt nhất của mỗi nửa không?

**Gợi ý giải:** không. Đoạn tốt nhất của nửa trái là `[4]` có tổng 4; nửa phải là `[2]` có tổng 2. Nhưng đoạn `[4,-1,2]` **băng qua ranh giới** có tổng 5, lớn hơn cả hai. Cần tính hậu tố trái tốt nhất và tiền tố phải tốt nhất.

### Bài 6 — Tính độ phức tạp của Karatsuba

**Đề:** Giải truy hồi \(T(n)=3T(n/2)+\Theta(n)\) và so sánh với \(\Theta(n^2)\).

**Gợi ý giải:** \(a=3,b=2,c=\log_2 3\approx1{,}585\). Vì \(f(n)=\Theta(n)\) nhỏ hơn \(n^c\) một bậc đa thức, \(T(n)=\Theta(n^c)\), tăng chậm hơn \(n^2\) về tiệm cận. Điều đó không khẳng định nhanh hơn trên mọi đầu vào nhỏ.

### Bài 7 — Tính trung bình của hai nhóm

**Đề:** Nhóm A có 2 giá trị trung bình bằng 10; nhóm B có 8 giá trị trung bình bằng 5. Trung bình toàn bộ là bao nhiêu? Vì sao không được tính \((10+5)/2\)?

**Gợi ý giải:** tổng A là 20, tổng B là 40, tổng cộng 60 trên 10 giá trị, nên trung bình bằng **6**. Trung bình của hai trung bình là 7,5, **sai** vì hai nhóm có số phần tử khác nhau. Cần ghép **(tổng, số lượng)** rồi chia ở cuối.

### Bài 8 — Chia lệch

**Đề:** Một thuật toán chia \(n\) phần tử thành 1 phần tử và \(n-1\) phần tử, mỗi bước tốn thêm \(\Theta(n)\). Ước lượng thời gian.

**Gợi ý giải:** \(T(n)=T(n-1)+\Theta(n)\); cộng \(n+(n-1)+\cdots+1\) được \(\Theta(n^2)\). Chia nhỏ **không bảo đảm** tối ưu nếu cây gọi quá lệch.

### Bài 9 — Chọn thiết kế cho dữ liệu lớn

**Đề:** Một tập tệp 100 GB phải được sắp xếp nhưng bộ nhớ RAM chỉ đủ để đọc từng phần nhỏ. Có nên nạp toàn bộ vào RAM để chạy merge sort trong bộ nhớ không?

**Gợi ý giải:** không phù hợp với giới hạn bộ nhớ. Có thể tạo các run đã sắp xếp trên đĩa rồi thực hiện **external merge sort**. Khi phân tích cần quan tâm đến số lần đọc/ghi và kích thước buffer, không chỉ phép so sánh.

### Bài 10 — Chứng minh kết hợp

**Đề:** Một cây nhị phân có giá trị tại mỗi nút. Hàm đệ quy lấy giá trị lớn nhất ở cây con trái và phải rồi trả giá trị lớn nhất trong ba giá trị: gốc, trái, phải. Cần chứng minh gì?

**Gợi ý giải:** cơ sở là nút lá, trả chính giá trị nút. Với nút có con, giả sử kết quả lớn nhất của từng cây con là đúng; mọi nút toàn cây nằm ở gốc hoặc một trong hai cây con, nên lấy `max` ba giá trị xét đủ mọi trường hợp. Nếu cây con có thể rỗng, cần định nghĩa cách bỏ qua nhánh rỗng hoặc dùng giá trị trung hòa phù hợp; không được chọn tùy ý 0 khi dữ liệu có thể toàn số âm.

## 18. Khung ghi nhớ

~~~text
CHIA ĐỂ TRỊ
    |
    +--> DIVIDE: Chia thành những bài toán con nào?
    |        Kích thước giảm? Có cân đối? Có sao chép?
    |
    +--> CONQUER: Giải từng bài toán con ra sao?
    |        Cơ sở? Đệ quy? Có trùng trạng thái?
    |
    +--> COMBINE: Ghép đáp án nào để giải bài toán cha?
    |        Có xét hết trường hợp cắt ranh giới?
    |        Thông tin tóm tắt đã đủ chưa?
    |
    +--> VERIFY: Cơ sở đúng? Quy nạp đúng? Có dừng?
    |
    +--> ANALYZE: T(n), bộ nhớ, I/O, mạng, song song?
    |
    +--> TEST: Dữ liệu biên, trùng, lệch, số âm, lỗi?
~~~

**Kết luận:** Chia để trị không phải thao tác “cắt bài toán ra rồi hy vọng từng phần sẽ giải quyết được”. Nó là một thiết kế có cấu trúc: **định nghĩa các bài toán con đúng, giải chúng theo một quy tắc có tiến triển, và kết hợp kết quả để bảo đảm đáp án toàn cục**. Merge sort cho thấy tầm quan trọng của bước trộn; tìm kiếm nhị phân cho thấy có thể loại bỏ một nhánh; tổng đoạn con lớn nhất cho thấy phải xét lời giải cắt ranh giới; Karatsuba cho thấy biến đổi đại số có thể giảm số phép tính con.

Khi đi cùng **chứng minh quy nạp, bất biến, truy hồi độ phức tạp và đánh giá bộ nhớ**, chia để trị trở thành công cụ nền tảng để thiết kế thuật toán có thể kiểm chứng. Khi áp dụng vào **hệ điều hành, mạng và cơ sở dữ liệu**, người thiết kế còn phải tính chi phí chia dữ liệu, đồng bộ và kết hợp; mục tiêu cuối cùng vẫn là **kết quả đúng với mức tài nguyên phù hợp bối cảnh thực tế**.
