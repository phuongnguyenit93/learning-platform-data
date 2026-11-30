# Deque đơn điệu cho cực trị trên cửa sổ trượt

Một hệ thống giám sát muốn biết **giá trị lớn nhất trong 60 mẫu mới nhất** sau mỗi mẫu cảm biến mới. Một bảng điểm muốn tìm **điểm thấp nhất của 5 bài kiểm tra liên tiếp**. Một ứng dụng phân tích thời gian phản hồi muốn theo dõi **độ trễ cao nhất trong k yêu cầu gần đây**. Cả ba đều có dạng bài toán **cực trị trên cửa sổ trượt (sliding window maximum/minimum)**.

Cách trực tiếp là quét lại tất cả k phần tử của mỗi cửa sổ. Nếu có n phần tử, thời gian có thể tới **O(nk)**. Nhưng các cửa sổ kế tiếp **chồng lấn rất nhiều**: mỗi bước chỉ có một phần tử cũ rời đi và một phần tử mới đi vào. Bằng một **deque đơn điệu (monotonic deque)** lưu các *chỉ số ứng viên*, ta có thể tính mọi cực đại hoặc cực tiểu của các cửa sổ độ dài k trong **O(n) thời gian, O(k) bộ nhớ phụ**.

Bài nằm trong chương **Hàng đợi và deque** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Ở đây, cấu trúc deque được dùng theo một quy tắc mạnh hơn FIFO thông thường: **giữ thứ tự chỉ số và thứ tự giá trị để đầu deque luôn là ứng viên cực trị**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định chính xác cửa sổ độ dài k ở bước i, kể cả biên trái/phải và thời điểm một phần tử hết hạn.
2. Phân biệt deque thông thường với **deque đơn điệu**: thêm ở cuối, xóa ứng viên kém hơn ở cuối, xóa phần tử hết hạn ở đầu.
3. Cài đặt **sliding window maximum** và **sliding window minimum** bằng `collections.deque` trong Python.
4. Phát biểu và duy trì bất biến: **chỉ số tăng từ đầu đến cuối deque**, **giá trị giảm dần với bài toán max** hoặc **tăng dần với bài toán min**.
5. Giải thích an toàn khi loại một phần tử nhỏ hơn hoặc bằng phần tử mới trong bài toán max, và nêu quy tắc xử lý các giá trị trùng nhau.
6. Chứng minh tổng thời gian **O(n)** bằng phân tích khấu hao dù trong mã có `while` nằm trong vòng `for`.
7. So sánh deque đơn điệu với quét trực tiếp, heap, cây có thứ tự và cấu trúc hỗ trợ truy vấn khoảng.
8. Áp dụng cho luồng dữ liệu, tìm max/min đồng thời và xử lý đúng các trường hợp biên.

## 2. Phát biểu chính xác bài toán cửa sổ trượt

Cho mảng số:

\[
a=[a_0,a_1,\ldots,a_{n-1}]
\]

và độ dài cửa sổ cố định `k`, với:

\[
1 \le k \le n.
\]

Cửa sổ thứ j bắt đầu ở vị trí j và gồm **đúng k phần tử liên tiếp**:

\[
W_j=[a_j,a_{j+1},\ldots,a_{j+k-1}],
\qquad 0\le j\le n-k.
\]

Ta cần tính:

\[
M_j=\max(W_j)
\]

hoặc:

\[
m_j=\min(W_j).
\]

Có **n−k+1 cửa sổ** hoàn chỉnh, nên kết quả max hoặc min cũng gồm **n−k+1 giá trị**.

### 2.1. Ví dụ chuẩn

Với:

~~~text
Chỉ số:  0   1   2   3   4   5   6   7
Giá trị: 1   3  -1  -3   5   3   6   7
k = 3
~~~

Các cửa sổ và cực đại:

| Cửa sổ | Chỉ số | Phần tử | Cực đại |
| --- | --- | --- | ---: |
| 1 | 0..2 | `[1,3,-1]` | 3 |
| 2 | 1..3 | `[3,-1,-3]` | 3 |
| 3 | 2..4 | `[-1,-3,5]` | 5 |
| 4 | 3..5 | `[-3,5,3]` | 5 |
| 5 | 4..6 | `[5,3,6]` | 6 |
| 6 | 5..7 | `[3,6,7]` | 7 |

Kết quả:

~~~python
maxima = [3, 3, 5, 5, 6, 7]
minima = [-1, -3, -3, -3, 3, 3]
~~~

Điểm mấu chốt: giữa `[1,3,-1]` và `[3,-1,-3]`, chỉ có `1` rời cửa sổ và `-3` được thêm. Ta nên **tái sử dụng ứng viên cực đại còn hữu ích** thay vì tìm lại từ đầu.

### 2.2. Công thức cửa sổ khi quét tới chỉ số i

Khi vừa đọc phần tử `a[i]`, cửa sổ gần nhất có tối đa k phần tử và có biên trái:

\[
L(i)=\max(0,i-k+1).
\]

Khi `i \ge k-1`, cửa sổ đã đủ k phần tử và là:

\[
[a_{i-k+1},\ldots,a_i].
\]

Vì thế, trước khi tính cực trị tại bước i, mọi chỉ số **nhỏ hơn `i-k+1`** đều không còn thuộc cửa sổ. Ta sẽ loại chúng khỏi đầu deque bằng một điều kiện tương đương:

~~~python
dq[0] <= i - k
~~~

Đọc kỹ dấu: chỉ số `i-k` đã **hết hạn**; chỉ số `i-k+1` vẫn **hợp lệ**. Sai dấu `<` hoặc `<=` ở đây thường gây lỗi lệch một vị trí.

## 3. Vì sao cách quét lại tốn O(nk)?

Một lời giải đơn giản:

~~~python
def sliding_max_naive(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Cần 1 <= k <= len(values)")

    result = []

    for left in range(n - k + 1):
        window = values[left:left + k]
        result.append(max(window))

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_max_naive(a, 3) == [3, 3, 5, 5, 6, 7]
~~~

Với mỗi trong số n−k+1 cửa sổ, `max` xét k phần tử; việc cắt lát Python còn tạo một danh sách tạm kích thước k. Tổng thời gian:

\[
T(n,k)=\Theta((n-k+1)\cdot k)
\]

cho phép quét trực tiếp này. Trong trường hợp k có bậc n, tổng đạt **O(n²)**. Khi k là hằng số rất nhỏ, O(nk) cũng là O(n), nên một vòng quét đơn giản vẫn có thể phù hợp vì ít mã hơn và hằng số nhỏ.

Có thể tránh bản sao bằng vòng lặp qua chỉ số, nhưng vẫn phải so sánh k giá trị mỗi cửa sổ, không thay đổi bậc thời gian. Để cải thiện khi k lớn hoặc số cửa sổ nhiều, cần nhận ra những phần tử **không bao giờ còn khả năng trở thành cực đại** trong bất kỳ cửa sổ tương lai nào.

## 4. Trực giác: giữ ứng viên, không giữ mọi phần tử

### 4.1. Ứng viên nào có thể bị loại vĩnh viễn?

Giả sử đang xử lý một cửa sổ và có hai phần tử:

- Giá trị cũ `a[j]=4` ở chỉ số j.
- Giá trị mới `a[i]=7` ở chỉ số i, với `j<i`.

Nếu đang tìm **cực đại**, 4 sẽ không bao giờ đánh bại 7 trong một cửa sổ tương lai chứa cả hai. Hơn nữa, vì 7 ở **vị trí mới hơn**, trong mọi cửa sổ cố định trượt sang phải, chỉ số j sẽ hết hạn **trước hoặc cùng lúc** với chỉ số i.

Do đó, sau khi phần tử 7 xuất hiện, **4 không cần được giữ làm ứng viên cực đại nữa**. Ta có thể xóa chỉ số j khỏi phần **cuối deque** và giữ chỉ số i.

~~~text
Đã thấy:      ... 4 ... 7
Chỉ số:           j     i  (j < i)

Tìm MAX:
4 nhỏ hơn 7, lại cũ hơn 7.
Nếu 7 còn trong cửa sổ, 4 không thể là max.
Khi 7 rời cửa sổ, 4 đã rời trước.
=> Có thể loại ứng viên 4.
~~~

Lập luận này gọi là **domination (bị lấn át)**. Một phần tử mới lớn hơn có thể loại bỏ những ứng viên cũ **không lớn hơn nó** ở cuối deque.

Nếu bài toán là **cực tiểu**, quan hệ đảo lại: một phần tử **mới nhỏ hơn** làm những ứng viên cũ **không nhỏ hơn** nó trở nên không cần thiết.

### 4.2. Vì sao vẫn giữ một số ứng viên nhỏ hơn cực đại hiện tại?

Nếu deque chứa giá trị ứng viên `[9,7,4]` tại các chỉ số tăng dần, 9 là cực đại hiện tại. Nhưng 9 có thể **hết hạn** ở bước sau, trong khi 7 vẫn còn trong cửa sổ. Khi ấy 7 có thể trở thành cực đại.

Vì vậy ta không chỉ lưu **một** cực đại hiện tại; ta lưu một dãy các **ứng viên chưa bị phần tử mới hơn và tốt hơn lấn át**.

~~~text
deque cho MAX (đầu -> cuối):
chỉ số:  [2, 4, 6]
giá trị: [9, 7, 4]

Chỉ số tăng dần để biết phần tử nào cũ nhất.
Giá trị giảm dần để đầu deque là cực đại.
~~~

Đây là lý do cấu trúc này vừa là **deque** (loại đầu hoặc cuối nhanh) vừa là **đơn điệu** (các giá trị ứng viên có thứ tự).

## 5. Ba thao tác cốt lõi của deque đơn điệu

Thay vì lưu giá trị đơn thuần, deque `dq` chứa **chỉ số của các phần tử trong mảng**. Khi xử lý `a[i]`, thực hiện lần lượt:

1. **Loại chỉ số hết hạn từ đầu**: trong khi `dq[0] <= i-k`, gọi `popleft()`.
2. **Loại ứng viên bị lấn át từ cuối**: khi tìm max, trong khi `a[dq[-1]] <= a[i]`, gọi `pop()`.
3. **Thêm chỉ số mới vào cuối**: gọi `append(i)`; nếu đã có đủ k phần tử, cực đại là `a[dq[0]]`.

Giả mã:

~~~text
deque dq = rỗng
result = []

for i từ 0 tới n - 1:
    # Bước A: bỏ các nút đã ra khỏi cửa sổ.
    while dq không rỗng và dq.front <= i - k:
        dq.pop_front()

    # Bước B: bỏ các ứng viên cũ không tốt hơn a[i].
    while dq không rỗng và a[dq.back] <= a[i]:
        dq.pop_back()

    # Bước C: thêm vị trí i.
    dq.push_back(i)

    # Bước D: chỉ xuất kết quả khi cửa sổ đã đủ k phần tử.
    if i >= k - 1:
        result.append(a[dq.front])
~~~

**Bất biến cho bài toán max sau khi xử lý chỉ số i:**

- Mọi chỉ số trong dq đều thuộc đoạn còn hiệu lực \([L(i),i]\).
- Các chỉ số trong dq **tăng nghiêm ngặt từ đầu đến cuối**.
- Các giá trị `a[index]` trong dq **giảm nghiêm ngặt từ đầu đến cuối**, khi dùng điều kiện loại `<=`.
- Mọi phần tử còn trong cửa sổ nhưng **không nằm trong dq** đều bị một phần tử có chỉ số lớn hơn hoặc bằng và giá trị lớn hơn hoặc bằng lấn át.
- `a[dq[0]]` là **cực đại của đoạn còn hiệu lực**; khi `i >= k-1`, đây là cực đại của cửa sổ đầy đủ.

Điều kiện `<=` khiến các giá trị bằng nhau bị loại ở phía cũ, vì phần tử bằng nhau nhưng **mới hơn** sẽ ở lại lâu hơn. Nếu muốn **ưu tiên chỉ số xuất hiện sớm nhất** khi có nhiều giá trị cùng cực đại, có thể dùng `<` thay vì `<=` và chấp nhận giá trị trong deque là **không tăng** (cho phép bằng nhau). Ta sẽ xét ở mục 9.

## 6. Cài đặt sliding window maximum trong Python

~~~python
from collections import deque


def sliding_window_max(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Cần 1 <= k <= len(values)")

    dq = deque()  # Lưu CHỈ SỐ, không lưu trực tiếp giá trị.
    result = []

    for i, value in enumerate(values):
        # 1. Chỉ số nhỏ hơn đầu cửa sổ phải rời deque.
        while dq and dq[0] <= i - k:
            dq.popleft()

        # 2. Giá trị mới lấn át các giá trị <= nó ở cuối.
        while dq and values[dq[-1]] <= value:
            dq.pop()

        # 3. Đưa phần tử mới vào.
        dq.append(i)

        # 4. Chỉ trả max của cửa sổ đầy đủ.
        if i >= k - 1:
            result.append(values[dq[0]])

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_window_max(a, 3) == [3, 3, 5, 5, 6, 7]

assert sliding_window_max([4, 2, 12, 3, 8], 2) == [
    4, 12, 12, 8
]
assert sliding_window_max([5, 5, 4, 5], 2) == [5, 5, 5]
assert sliding_window_max([-8, -3, -6], 2) == [-3, -3]
assert sliding_window_max([7, 1, 9], 1) == [7, 1, 9]
assert sliding_window_max([7, 1, 9], 3) == [9]
~~~

### 6.1. Vì sao không lưu giá trị trực tiếp?

Nếu deque chỉ lưu `[5,5,3]`, làm sao biết **số 5 nào** đã rời khỏi cửa sổ? Giá trị trùng nhau không cho ta vị trí. Ngoài ra, điều kiện hết hạn cần biết chỉ số so với biên trái.

Lưu **chỉ số** giải quyết đồng thời:

- `dq[0] <= i-k`: biết phần tử có quá cũ không.
- `values[dq[-1]] <= value`: so sánh ứng viên ở cuối với giá trị mới.
- `values[dq[0]]`: lấy cực đại hiện tại.
- Có thể trả thêm **chỉ số cực đại** nếu yêu cầu thay đổi.

Trong một luồng không giữ toàn bộ mảng đầu vào, ta có thể lưu cặp **`(index, value)`** thay vì index đơn lẻ. Với n mẫu rất lớn, cách này giảm nhu cầu giữ toàn bộ lịch sử và vẫn cho O(k) bộ nhớ trạng thái deque.

### 6.2. Vì sao phải kiểm tra `i >= k-1`?

Trước khi xử lý đủ k phần tử, chưa có cửa sổ đầy đủ độ dài k. Ví dụ, k=3:

~~~text
i=0: đã có [1]        -> chưa xuất kết quả
i=1: đã có [1,3]      -> chưa xuất kết quả
i=2: đã có [1,3,-1]   -> xuất max = 3
~~~

Nếu xuất kết quả ngay từ i=0, ta đang trả cực đại cho **cửa sổ tiền tố chưa đủ k**, chứ không phải yêu cầu đã phát biểu. Một API xử lý luồng có thể chủ ý trả cực trị trên tiền tố đang có, nhưng khi đó phải ghi rõ hợp đồng khác.

### 6.3. Điều kiện hợp lệ của k

Trong cài đặt trên, tiền điều kiện là `1 <= k <= n`. Vì thế:

- `k = 1`: mỗi cửa sổ gồm một phần tử, kết quả bằng dữ liệu đầu vào.
- `k = n`: chỉ có một cửa sổ, kết quả là cực đại toàn mảng.
- `k = 0` hoặc `k < 0`: không có cửa sổ độ dài dương hợp lệ, ném `ValueError`.
- `k > n`: không có cửa sổ đầy đủ, ném `ValueError`.
- `n = 0`: không có k nào thỏa `1 <= k <= n`, nên cũng ném `ValueError`.

Một số API khác chọn trả `[]` khi k không hợp lệ; quan trọng nhất là chọn **quy tắc nhất quán và được tài liệu hóa**, không để hành vi biên phụ thuộc lỗi truy cập ngẫu nhiên.

## 7. Theo dõi từng bước của thuật toán

Với `a=[1,3,-1,-3,5,3,6,7]`, `k=3`, ta duyệt từ trái sang phải. Bảng sau ghi **trạng thái deque sau khi đã xóa phần tử hết hạn, xóa ứng viên bị lấn át và thêm chỉ số mới**.

| i | a[i] | Biên trái hiệu lực | Deque chỉ số sau bước | Giá trị tương ứng | Max xuất ra |
| ---: | ---: | ---: | --- | --- | ---: |
| 0 | 1 | 0 | `[0]` | `[1]` | — |
| 1 | 3 | 0 | `[1]` | `[3]` | — |
| 2 | −1 | 0 | `[1,2]` | `[3,-1]` | 3 |
| 3 | −3 | 1 | `[1,2,3]` | `[3,-1,-3]` | 3 |
| 4 | 5 | 2 | `[4]` | `[5]` | 5 |
| 5 | 3 | 3 | `[4,5]` | `[5,3]` | 5 |
| 6 | 6 | 4 | `[6]` | `[6]` | 6 |
| 7 | 7 | 5 | `[7]` | `[7]` | 7 |

### 7.1. Giải thích ba thời điểm quan trọng

**i = 1:** phần tử 3 mới hơn và lớn hơn 1. Chỉ số 0 bị xóa từ **cuối deque**, rồi thêm chỉ số 1. Chỉ số 0 không cần được giữ vì ở mọi cửa sổ tương lai có cả 1 và 3, giá trị 3 thắng; khi 3 hết hạn thì 1 đã hết hạn trước.

**i = 3:** biên trái là 1, chỉ số 1 vẫn hợp lệ. Mảng ứng viên có giá trị `[3,-1,-3]` giảm dần; đầu deque là chỉ số 1, nên max của `[3,-1,-3]` là 3.

**i = 4:** biên trái là 2, chỉ số 1 hết hạn nên bị xóa từ **đầu deque**. Phần tử mới 5 lớn hơn cả −3 và −1 nên chúng bị xóa từ **cuối deque**. Cuối cùng chỉ còn chỉ số 4 với giá trị 5.

**Đừng hiểu nhầm bảng:** tại i=4, các phần tử −1 và −3 vẫn thuộc cửa sổ `[-1,-3,5]`; chúng chỉ **không còn là ứng viên cực đại**. Deque không nhất thiết chứa đủ k phần tử, và không nên dùng kích thước deque để suy ra kích thước cửa sổ.

## 8. Chứng minh tính đúng đắn bằng bất biến

Để dùng deque đơn điệu một cách tin cậy, cần hiểu vì sao việc bỏ một ứng viên không làm mất cực đại tương lai.

### 8.1. Loại phần tử hết hạn ở đầu là an toàn

Tại bước i, các chỉ số hợp lệ thuộc \([L(i),i]\) với `L(i)=max(0,i-k+1)`. Mọi chỉ số j nhỏ hơn L(i) không còn ở cửa sổ hiện tại và **không thể quay lại** trong bất kỳ cửa sổ tương lai nào vì biên trái chỉ tiến sang phải.

Deque giữ các chỉ số tăng dần, nên chỉ số cũ nhất nằm ở **đầu**. Vì vậy chỉ cần `popleft` cho đến khi đầu deque hợp lệ; không cần quét giữa deque để tìm phần tử quá cũ.

### 8.2. Loại ứng viên nhỏ hơn từ cuối là an toàn

Giả sử deque đang chứa một chỉ số j ở cuối và đang thêm chỉ số mới i với `i>j`. Nếu:

\[
a_j \le a_i,
\]

thì với bất kỳ cửa sổ hiện tại hoặc tương lai nào vẫn chứa j, cửa sổ ấy cũng chứa i **nếu i đã được xử lý và cửa sổ trượt sang phải với độ dài k cố định**. Lý do: i xuất hiện sau j và sẽ hết hạn muộn hơn j.

Vì vậy j không thể là cực đại vượt qua i; bỏ j **không làm mất giá trị cực đại** cần trả. Lặp từ cuối loại toàn bộ các chỉ số bị phần tử mới i lấn át.

### 8.3. Vì sao phần tử ở đầu là cực đại?

Sau khi loại hết hạn và loại ứng viên bị lấn át, deque giữ các chỉ số hợp lệ có giá trị **giảm nghiêm ngặt** (khi dùng điều kiện `<=`). Vì vậy giá trị tại đầu deque là lớn nhất **trong các ứng viên còn lại**.

Mọi phần tử hợp lệ đã bị bỏ khỏi deque lại có một ứng viên mới hơn và không nhỏ hơn nó lấn át; nếu ứng viên ấy sau đó bị bỏ, chuỗi lấn át tiếp tục dẫn tới một ứng viên còn lại có giá trị không nhỏ hơn. Vì thế không phần tử bị bỏ nào có thể lớn hơn giá trị tại đầu deque.

Suy ra:

\[
a_{\mathrm{dq.front}}=\max(a_{L(i)},\ldots,a_i).
\]

Khi `i >= k-1`, đây chính là cực đại của cửa sổ đầy đủ.

### 8.4. Đảm bảo phần tử mới được thêm đúng một lần

Sau khi loại từ cuối, ta thêm i. Mọi chỉ số còn lại nhỏ hơn i, nên thứ tự chỉ số tiếp tục tăng. Vì một chỉ số chỉ được thêm **khi nó lần đầu được đọc**, nó không thể xuất hiện hai lần trong deque.

Cấu trúc có thể **không giữ tất cả phần tử**, nhưng vẫn giữ đủ ứng viên để tính đúng cực trị ở mọi thời điểm.

## 9. Phần tử trùng nhau: dùng <= hay <?

Với bài toán **chỉ cần giá trị cực đại**, hai quy tắc sau đều cho kết quả đúng:

- `while values[dq[-1]] <= value: dq.pop()`: bỏ cả ứng viên **bằng nhau** cũ, giữ phần tử **mới hơn** trong những giá trị bằng nhau. Dãy giá trị ứng viên **giảm nghiêm ngặt**.
- `while values[dq[-1]] < value: dq.pop()`: chỉ bỏ ứng viên **nhỏ hơn**, giữ các phần tử bằng nhau. Dãy giá trị ứng viên **không tăng**.

Ví dụ `values=[5,5,5]`, `k=2`:

~~~text
Dùng <=, sau i=1: deque [1]       (giữ số 5 mới nhất)
Dùng  <, sau i=1: deque [0,1]     (giữ cả hai số 5)
Cả hai đều trả max = 5.
~~~

**Nếu bài toán còn yêu cầu chỉ số cực đại:**

- Muốn **vị trí mới nhất** khi các giá trị cực đại bằng nhau, quy tắc `<=` là phù hợp.
- Muốn **vị trí sớm nhất còn nằm trong cửa sổ**, giữ các phần tử bằng nhau bằng quy tắc `<`. Đầu deque sẽ chọn nút bằng nhau cũ nhất vẫn hợp lệ.

Ví dụ trả `(index, value)` cho **cực đại sớm nhất khi hòa**:

~~~python
from collections import deque


def sliding_max_earliest_index(values, k):
    if not 1 <= k <= len(values):
        raise ValueError("Kích thước cửa sổ không hợp lệ")

    dq = deque()
    output = []

    for i, value in enumerate(values):
        while dq and dq[0] <= i - k:
            dq.popleft()

        # Chỉ loại các ứng viên nhỏ hơn, giữ phần tử bằng.
        while dq and values[dq[-1]] < value:
            dq.pop()

        dq.append(i)

        if i >= k - 1:
            index = dq[0]
            output.append((index, values[index]))

    return output


assert sliding_max_earliest_index([5, 5, 4, 5], 2) == [
    (0, 5), (1, 5), (3, 5)
]
~~~

Kiểm tra từng cửa sổ: `[5,5]` chọn chỉ số 0; `[5,4]` chọn 1; `[4,5]` chọn 3. Nếu chỉ cần **giá trị**, chính sách loại bằng nhau thường giúp deque ngắn hơn và không ảnh hưởng kết quả.

**Lưu ý:** nếu dữ liệu có giá trị không có quan hệ thứ tự nhất quán, như `NaN` theo phép so sánh dấu phẩy động thông thường, các bất biến `<=`/`>=` có thể không hoạt động theo ý nghĩa “max/min” mong muốn. Cần định nghĩa cách xử lý các giá trị đặc biệt trước khi áp dụng thuật toán.

## 10. Đổi sang deque đơn điệu cho cực tiểu

Cấu trúc max và min là **đối xứng**. Khi tìm **min**, một phần tử mới **nhỏ hơn hoặc bằng** sẽ lấn át những ứng viên cũ **lớn hơn hoặc bằng** nó.

Vì vậy, thay duy nhất điều kiện loại ở cuối:

~~~text
MAX: while a[dq.back] <= a[i]: pop_back()
MIN: while a[dq.back] >= a[i]: pop_back()
~~~

Với `MIN`, giá trị trong deque tăng nghiêm ngặt từ đầu tới cuối khi dùng `>=`. Đầu deque là **phần tử nhỏ nhất** còn hiệu lực.

### 10.1. Cài đặt Python

~~~python
from collections import deque


def sliding_window_min(values, k):
    n = len(values)
    if not 1 <= k <= n:
        raise ValueError("Cần 1 <= k <= len(values)")

    dq = deque()
    result = []

    for i, value in enumerate(values):
        while dq and dq[0] <= i - k:
            dq.popleft()

        # Đối xứng với max: xóa ứng viên >= giá trị mới.
        while dq and values[dq[-1]] >= value:
            dq.pop()

        dq.append(i)

        if i >= k - 1:
            result.append(values[dq[0]])

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]

assert sliding_window_min(a, 3) == [-1, -3, -3, -3, 3, 3]
assert sliding_window_min([4, 2, 12, 3, 8], 2) == [2, 2, 3, 3]
assert sliding_window_min([7, 1, 9], 1) == [7, 1, 9]
assert sliding_window_min([7, 1, 9], 3) == [1]
~~~

Độ phức tạp vẫn **O(n) thời gian, O(k) bộ nhớ phụ** với k cố định và thao tác deque hai đầu O(1).

### 10.2. Tính cả max và min trong một lượt

Có thể duy trì **hai deque song song**:

- `maxdq`: giá trị theo chỉ số giảm dần.
- `mindq`: giá trị theo chỉ số tăng dần.

~~~python
from collections import deque


def sliding_min_max(values, k):
    if not 1 <= k <= len(values):
        raise ValueError("Cần 1 <= k <= len(values)")

    maxdq = deque()
    mindq = deque()
    result = []

    for i, value in enumerate(values):
        while maxdq and maxdq[0] <= i - k:
            maxdq.popleft()
        while mindq and mindq[0] <= i - k:
            mindq.popleft()

        while maxdq and values[maxdq[-1]] <= value:
            maxdq.pop()
        while mindq and values[mindq[-1]] >= value:
            mindq.pop()

        maxdq.append(i)
        mindq.append(i)

        if i >= k - 1:
            result.append((
                values[mindq[0]],
                values[maxdq[0]],
            ))

    return result


a = [1, 3, -1, -3, 5, 3, 6, 7]
assert sliding_min_max(a, 3) == [
    (-1, 3),
    (-3, 3),
    (-3, 5),
    (-3, 5),
    (3, 6),
    (3, 7),
]
~~~

Hai deque không làm độ phức tạp đổi từ O(n) thành O(n²): mỗi chỉ số được thêm một lần vào mỗi deque và bị loại nhiều nhất một lần **trên mỗi deque**.

## 11. Chứng minh O(n): phân tích khấu hao

Mã có vòng:

~~~python
for i in range(n):
    while dq and ...:
        dq.popleft()
    while dq and ...:
        dq.pop()
    dq.append(i)
~~~

Thoạt nhìn có hai vòng `while` lồng trong `for`, dễ đoán nhầm **O(n²)**. Cách đếm đúng là xem **tổng số lần thêm/xóa** trong cả quá trình:

1. Mỗi chỉ số i được **append đúng một lần**.
2. Một chỉ số đã rời deque qua `popleft` hoặc `pop` thì **không bao giờ quay lại**.
3. Do đó, trên toàn bộ n bước, tổng số lần xóa từ cả hai đầu **không vượt n**.
4. Phần còn lại trong mỗi vòng `for` là một số phép kiểm tra và đọc chỉ số hằng số.

Vì vậy:

\[
\begin{aligned}
\text{Tổng append} &\le n,\\
\text{Tổng pop + popleft} &\le n,\\
\text{Tổng thời gian} &= O(n).
\end{aligned}
\]

Đây là **phân tích khấu hao**: một lần xử lý phần tử mới có thể `pop` nhiều ứng viên, nhưng các ứng viên ấy chỉ bị xóa **một lần trong toàn bộ vòng đời**.

### 11.1. Ví dụ nhiều lần pop vẫn tuyến tính

Cho dãy **tăng nghiêm ngặt**:

~~~text
a = [1, 2, 3, 4, 5, 6]
k = 4
~~~

Mỗi phần tử mới xóa ứng viên ngay trước nó và deque thường chỉ còn một chỉ số. Có n lần append và n−1 lần pop, vẫn là **O(n)**.

Một tình huống khác: deque đã tích lũy nhiều ứng viên giảm dần `[9,8,7,6,5]`, rồi thêm `10`. Một lượt có thể pop **năm** ứng viên, nhưng năm ứng viên ấy không bị pop lần thứ hai ở bước khác. Đếm số pop trên **từng phần tử**, thay vì lấy “chi phí lớn nhất của một lượt × n”, mới cho cận chặt.

### 11.2. Tại sao bộ nhớ phụ là O(k)?

Tại mọi thời điểm sau bước loại hết hạn, các chỉ số trong deque thuộc cửa sổ gần nhất dài **tối đa k**. Mỗi chỉ số xuất hiện nhiều nhất một lần, nên:

\[
|\mathrm{dq}|\le k.
\]

Deque giữ nhiều nhất k **chỉ số**, dùng O(k) bộ nhớ phụ. Nếu trả các cực trị cho toàn bộ `n-k+1` cửa sổ, danh sách **kết quả đầu ra** dùng thêm O(n−k+1) bộ nhớ. Vì thế:

- **Không tính output:** O(k) bộ nhớ trạng thái thuật toán.
- **Có tính output:** O(k+n−k+1) = O(n) trong cài đặt lưu tất cả kết quả.
- **Trên luồng và phát kết quả ngay:** có thể duy trì O(k) trạng thái, không cần giữ toàn bộ mảng hay danh sách kết quả.

### 11.3. Khi nào O(n) có thể không còn là mô hình đủ?

Phân tích giả định:

- Truy cập `values[i]` và so sánh hai giá trị tốn O(1).
- Thao tác `append`, `pop`, `popleft` ở hai đầu deque có chi phí O(1) theo API đang dùng.
- Kích thước chỉ số nằm trong phạm vi số học máy thông thường.
- Dữ liệu không bị sửa ngầm theo cách làm thay đổi giá trị của những chỉ số đã đưa vào deque.

Nếu so sánh hai đối tượng có chi phí lớn hoặc phép truy cập kích hoạt I/O, phải tính thêm chi phí đó. Big-O theo số phần tử không tự dự đoán thời gian chờ bộ nhớ/đĩa hay chi phí của phép so sánh đặc biệt.

## 12. Biến thể dữ liệu đến liên tục: không giữ cả mảng

Khi các mẫu đến từng cái một và không biết trước tổng n, ta có thể lưu **`(index, value)`** trong deque. Khi đó mọi thông tin cần tính max cho k phần tử gần nhất nằm trong deque, không cần lưu tất cả các mẫu đã tới.

~~~python
from collections import deque


class StreamingWindowMax:
    def __init__(self, k):
        if not isinstance(k, int) or k <= 0:
            raise ValueError("k phải là số nguyên dương")

        self.k = k
        self.next_index = 0
        self.dq = deque()  # (index, value) từ cũ đến mới.

    def push(self, value):
        i = self.next_index
        self.next_index += 1

        # Bỏ ứng viên ngoài k mẫu gần nhất.
        while self.dq and self.dq[0][0] <= i - self.k:
            self.dq.popleft()

        # Ứng viên cũ <= giá trị mới không còn cần thiết.
        while self.dq and self.dq[-1][1] <= value:
            self.dq.pop()

        self.dq.append((i, value))

        # Chưa có đủ k mẫu để tạo cửa sổ hoàn chỉnh.
        if i < self.k - 1:
            return None

        return self.dq[0][1]


stream = StreamingWindowMax(3)

assert [
    stream.push(value)
    for value in [1, 3, -1, -3, 5, 3, 6, 7]
] == [None, None, 3, 3, 5, 5, 6, 7]
~~~

**Hợp đồng của ví dụ:** giá trị đầu vào là số có quan hệ so sánh nhất quán; `None` được dùng làm ký hiệu “chưa đủ k mẫu”, vì vậy không dùng `None` làm giá trị số hợp lệ. Mỗi `push` làm **tối đa một lần thêm vào cuối**, có thể làm nhiều lần xóa từ hai đầu, tổng O(n) sau n mẫu.

Một phiên bản phục vụ hệ thống thật có thể phát sự kiện kết quả tới consumer ngay khi cửa sổ đủ k, hạn chế việc giữ lịch sử. Nếu cần lưu lại toàn bộ các mẫu để truy vấn khác, đó là một **cấu trúc riêng** bên cạnh deque ứng viên.

### 12.1. Cửa sổ theo thời gian khác cửa sổ theo số mẫu

Ví dụ trên quản lý **k mẫu gần nhất**, không phải **60 giây gần nhất**. Nếu các mẫu đến không đều, cửa sổ theo thời gian phải dùng timestamp làm điều kiện hết hạn:

~~~text
Loại đầu deque khi timestamp của ứng viên < t_hiện_tại - Δ
~~~

Cần xác định rõ biên thời gian bao gồm hay không bao gồm điểm đúng ngưỡng, thứ tự dữ liệu đến và cách xử lý mẫu đến muộn. Nếu thời gian của các mẫu **không giảm** theo thứ tự xử lý, biên trái tiến một chiều nên lập luận loại ứng viên cũ còn áp dụng. Nếu các mẫu đến **không theo thứ tự thời gian** và có thể chèn ngược vào quá khứ, deque một chiều không tự giải quyết yêu cầu; cần sắp xếp, buffer lại sự kiện hoặc cấu trúc có truy vấn khoảng thích hợp.

## 13. Trường hợp biên và những điều kiện khó

### 13.1. Dữ liệu giảm dần

Nếu `a=[9,8,7,6,5]` và k=3, các giá trị mới luôn nhỏ hơn các ứng viên cũ, nên deque có thể chứa tới k chỉ số:

~~~text
Cửa sổ [9,8,7] -> deque giá trị [9,8,7] -> max=9
Cửa sổ [8,7,6] -> bỏ 9 ở đầu             -> max=8
Cửa sổ [7,6,5] -> bỏ 8 ở đầu             -> max=7
~~~

Khi không có ứng viên mới nào lấn át ứng viên cũ, việc giữ nhiều ứng viên giúp thuật toán **chuyển sang cực đại tiếp theo** khi phần tử lớn nhất hết hạn.

### 13.2. Dữ liệu tăng dần

Nếu `a=[1,2,3,4,5]`, k=3, mỗi giá trị mới loại các ứng viên nhỏ hơn ở cuối:

~~~text
Cửa sổ [1,2,3] -> max 3
Cửa sổ [2,3,4] -> max 4
Cửa sổ [3,4,5] -> max 5
~~~

Deque thường có một phần tử, nhưng tổng số pop vẫn O(n).

### 13.3. Toàn bộ giá trị bằng nhau

Nếu `a=[5,5,5,5]`, k=3, mọi cực đại và cực tiểu đều bằng 5. Với `<=` ở max và `>=` ở min, deque chỉ giữ chỉ số mới nhất của các phần tử bằng nhau. Với điều kiện nghiêm ngặt `<`/`>`, deque giữ nhiều chỉ số bằng nhau; vẫn không quá k và vẫn O(n).

### 13.4. Dãy có số âm

Deque dựa trên **quan hệ so sánh** chứ không dựa trên giá trị dương hay âm. Ví dụ `[-10,-4,-7]`, k=2 có max `[-4,-4]` và min `[-10,-7]`. Khởi tạo giá trị cực đại bằng 0 sẽ sai với dãy toàn số âm; cài đặt dùng deque lấy dữ liệu thật nên tránh được lỗi đó.

### 13.5. Đầu vào bị thay đổi trong lúc duyệt

Nếu ta lưu chỉ số và dựa vào `values[dq[-1]]` để so sánh, nhưng một luồng khác hoặc một đoạn mã khác **thay giá trị của phần tử đã xử lý** trong mảng, tính đơn điệu trước đây có thể không còn đúng. Thuật toán giả định các giá trị **đã đi qua không bị sửa** trong lúc xử lý cùng dãy cửa sổ.

Nếu cần cập nhật phần tử bất kỳ và truy vấn cực trị sau cập nhật, hãy cân nhắc cấu trúc hỗ trợ cập nhật/truy vấn khoảng như **segment tree** hoặc cấu trúc có thứ tự, thay vì cố dùng deque đơn điệu như một chỉ mục động tổng quát.

### 13.6. k thay đổi theo thời gian

Kỹ thuật trên dựa vào việc biên trái **chỉ tiến sang phải**. Nếu k thay đổi làm cửa sổ **mở rộng ngược về bên trái**, các phần tử đã loại khỏi deque có thể cần quay lại, nhưng thuật toán không lưu chúng nữa.

Do đó, không thể chỉ đổi biến k tùy ý và mong deque cũ vẫn cho kết quả đúng. Nếu k thay đổi mà biên trái `L` vẫn không giảm và biên phải `R` chỉ tăng, ta có thể điều chỉnh điều kiện hết hạn theo L. Nếu có truy vấn trên khoảng bất kỳ, cần phương pháp dữ liệu thích hợp hơn.

## 14. So sánh với heap, cây và truy vấn khoảng

Không có một cấu trúc tối ưu cho mọi loại truy vấn. Đặc điểm bài toán là **mỗi cửa sổ dịch đúng một vị trí và có độ dài cố định**. Đó là điều deque đơn điệu khai thác.

| Phương pháp | Tổng thời gian cho mọi cửa sổ | Bộ nhớ phụ điển hình | Khi nào phù hợp? |
| --- | --- | --- | --- |
| Quét k phần tử mỗi cửa sổ | **O((n-k+1)k)** | O(1) nếu không tạo lát cắt | k nhỏ, bài đơn giản, ít cửa sổ |
| Deque đơn điệu | **O(n)** | **O(k)** | Cửa sổ trượt theo một chiều, max/min |
| Max-heap với cặp `(-value,index)` và xóa lười | **O(n log n)** cận trên đơn giản | Có thể **O(n)** nếu phần tử cũ nằm sâu trong heap | Cần thay đổi cách ưu tiên, dùng lại heap hoặc có tiện ích heap khác |
| Multiset/cây tìm kiếm cân bằng lưu đúng các phần tử trong cửa sổ | **O(n log k)** | **O(k)** | Cần thứ tự, min/max, xóa một phần tử bất kỳ |
| Segment tree trên mảng cố định | Xây **O(n)**, mỗi truy vấn **O(log n)** | **O(n)** | Nhiều khoảng truy vấn không nhất thiết trượt tuần tự, có cập nhật điểm |
| Sparse table cho min/max tĩnh | Tiền xử lý **O(n log n)**, truy vấn **O(1)** | **O(n log n)** | Nhiều truy vấn đoạn bất kỳ, dữ liệu không cập nhật |

**Lưu ý về heap:** với heap thông thường không hỗ trợ xóa một phần tử bất kỳ theo chỉ số trong O(log k), nhiều lời giải dùng **lazy deletion**: cứ thêm các cặp `(value,index)` và chỉ bỏ phần tử quá cũ khi nó trồi lên đỉnh. Khi đó heap có thể giữ nhiều mục quá hạn ở bên dưới, nên kích thước của nó có thể tăng tới O(n), dù cửa sổ chỉ dài k. Muốn có cận O(k) bộ nhớ và O(n log k) thời gian, phải chủ động quản lý xóa theo chỉ số hoặc dùng cấu trúc hỗ trợ delete phù hợp; không nên tự gán cận ấy cho mọi phiên bản `heapq`.

**Heap/priority queue** và **deque đơn điệu** đều có thể lấy cực trị, nhưng heap phù hợp với việc chọn theo ưu tiên tổng quát, còn deque ở đây tận dụng **tính tuần tự của biên cửa sổ**. Bảng băm giúp tìm theo khóa; cây cân bằng hỗ trợ thứ tự và cập nhật; đồ thị có quan hệ cạnh. Đây chính là ý nghĩa của việc chọn cấu trúc dữ liệu theo **thao tác chủ đạo và bất biến**.

## 15. Ứng dụng thực tế

### 15.1. Giám sát cảm biến

Cho một mẫu mỗi giây và cửa sổ k=60, cần biết **nhiệt độ lớn nhất trong 60 mẫu gần đây**. Dùng deque đơn điệu max, sau khi nhận đủ 60 mẫu, mỗi mẫu mới phát một cực đại. Tổng xử lý tuyến tính theo số mẫu, trạng thái O(60) ứng viên, không cần quét lại đủ 60 lần mỗi giây.

Nếu cảm biến gửi mẫu **không đều**, việc dùng k=60 không tương đương 60 giây. Phải xác định rõ muốn cửa sổ theo số mẫu hay theo timestamp.

### 15.2. Cảnh báo độ trễ lớn nhất

Một dịch vụ nhận các số đo độ trễ `latency_ms`. Nếu ngưỡng cho phép là 250 ms và cần cảnh báo khi **max trong k yêu cầu gần đây vượt ngưỡng**, ta có thể:

1. Đưa số đo mới vào bộ giám sát deque đơn điệu max.
2. Nhận cực đại nếu đã có k mẫu.
3. So sánh với 250.
4. Phát sự kiện nếu vượt ngưỡng.

Deque chỉ giảm chi phí tính toán; nó không thay thế chính sách hệ thống như kiểm soát mất mẫu, phân phối tải, xử lý cảnh báo trùng hay giới hạn tần suất gửi cảnh báo.

### 15.3. Biên độ trong cửa sổ

Khi cần biết **max − min** của mỗi cửa sổ, duy trì hai deque như mục 10:

~~~python
a = [4, 2, 12, 3, 8]
k = 2

pairs = sliding_min_max(a, k)
ranges = [maximum - minimum for minimum, maximum in pairs]

assert pairs == [(2, 4), (2, 12), (3, 12), (3, 8)]
assert ranges == [2, 10, 9, 5]
~~~

Dạng này có thể dùng đo biên độ dao động nhiệt độ, giá trị tín hiệu hoặc độ ổn định của những đoạn dữ liệu liên tiếp. Nếu yêu cầu còn bao gồm trung bình hoặc tổng, có thể duy trì **tổng cửa sổ** riêng bằng kỹ thuật sliding window; deque không tự cho tổng bằng O(1) nếu không có cấu trúc hỗ trợ.

### 15.4. Cửa sổ của một chuỗi bit

Nếu dữ liệu là dãy bit 0/1, cực đại của cửa sổ bằng 1 nếu có ít nhất một bit 1, cực tiểu bằng 0 nếu có ít nhất một bit 0. Deque đơn điệu vẫn đúng nhưng có thể không phải cách đơn giản nhất: đếm số bit 1 trong cửa sổ là đủ để suy ra cực đại/cực tiểu cho bài toán Boolean. Chọn cấu trúc theo **miền giá trị** và **đại lượng cần tính**, không dùng deque đơn điệu chỉ vì có từ “cửa sổ”.

## 16. Lỗi triển khai thường gặp và cách khắc phục

**Lỗi 1 — Chỉ lưu giá trị, không lưu chỉ số.** Không biết chính xác mục nào đã hết hạn khi giá trị trùng nhau. Hãy lưu chỉ số hoặc cặp `(index,value)`.

**Lỗi 2 — Loại phần tử hết hạn bằng `dq[0] < i-k`.** Chỉ số `i-k` cũng đã ở ngoài cửa sổ `[i-k+1,i]`. Dùng `dq[0] <= i-k` hoặc `dq[0] < i-k+1`.

**Lỗi 3 — Dùng điều kiện của max cho min.** Max xóa ở cuối khi `old <= new`; min xóa khi `old >= new`.

**Lỗi 4 — Xóa phần tử bị lấn át từ đầu.** Phần tử mới chỉ lấn át các ứng viên **ở cuối deque** cho tới khi thứ tự đơn điệu được phục hồi. Đầu deque là ứng viên cũ nhất và có thể đang giữ cực trị cần xuất.

**Lỗi 5 — Xuất kết quả từ i=0 dù k>1.** Cửa sổ chưa đủ k phần tử. Chỉ bắt đầu xuất khi `i>=k-1`, trừ khi API chủ ý định nghĩa cửa sổ tiền tố.

**Lỗi 6 — Nghĩ deque phải luôn chứa k phần tử.** Nó chỉ giữ các **ứng viên không bị lấn át**; số ứng viên có thể từ 1 đến k đối với đoạn không rỗng.

**Lỗi 7 — Đếm hai vòng while rồi kết luận O(n²).** Một chỉ số chỉ vào deque một lần và rời deque một lần; tổng pop O(n).

**Lỗi 8 — Không xác định chính sách hòa bằng nhau.** `<=` giữ phần tử mới nhất khi bằng nhau; `<` giữ các phần tử hòa để trả vị trí sớm nhất. Chỉ lấy **giá trị cực trị** thì cả hai đều đúng.

**Lỗi 9 — Quên giới hạn k.** Với k=0, k>n hoặc mảng rỗng, định nghĩa cửa sổ đầy đủ không hợp lệ; nên kiểm tra tiền điều kiện rõ ràng.

**Lỗi 10 — Tái sử dụng deque sau khi mở rộng cửa sổ về bên trái.** Các ứng viên cũ đã bị loại có thể cần thiết trở lại. Chỉ dùng biến thể này khi biên trái không giảm theo thời gian.

**Lỗi 11 — Giữ index vào mảng đang bị chèn/xóa/sắp lại.** Chỉ số có thể đổi ý nghĩa. Thuật toán giả định một dãy đầu vào bất biến trong quá trình quét, hoặc một luồng chỉ append ở cuối.

**Lỗi 12 — Nhầm deque đơn điệu với một danh sách đã sắp bất kỳ.** Deque vẫn bảo đảm thứ tự **thời gian/chỉ số**, không cho phép chèn dữ liệu ở giữa hoặc truy vấn cực trị của một đoạn tùy ý bằng chính trạng thái hiện tại.

## 17. Bài tập vận dụng và đáp án

### Bài 1. Tính kết quả bằng tay

Cho `a=[4,2,12,3,8]`, `k=2`. Liệt kê cực đại và cực tiểu của mọi cửa sổ đầy đủ.

**Đáp án:**

~~~text
[4, 2]  -> max 4,  min 2
[2,12]  -> max 12, min 2
[12,3]  -> max 12, min 3
[3, 8]  -> max 8,  min 3

Max = [4, 12, 12, 8]
Min = [2, 2, 3, 3]
~~~

### Bài 2. Theo dõi deque cho max

Cho `a=[9,7,8,6]`, `k=3` và dùng điều kiện xóa `<=`. Sau khi xử lý `i=2`, deque chứa những **chỉ số** nào? Sau `i=3`, deque chứa gì và cực đại là bao nhiêu?

**Gợi ý đáp án:** i=0 → `[0]`; i=1 → `[0,1]`; i=2 có giá trị 8 nên xóa chỉ số 1 (giá trị 7), còn `[0,2]` (giá trị `[9,8]`). Ở i=3, biên trái là 1 nên chỉ số 0 hết hạn; thêm chỉ số 3 có giá trị 6, deque `[2,3]` với giá trị `[8,6]`, max = 8.

### Bài 3. Vì sao không cần giữ giá trị nhỏ hơn?

Trong bài toán max, có `a[3]=5` và `a[6]=8`; tại i=6, vì sao có thể bỏ chỉ số 3 khỏi deque khi 8 xuất hiện?

**Đáp án:** 8 vừa lớn hơn vừa mới hơn 5. Mọi cửa sổ tương lai chứa cả hai sẽ chọn 8; 5 hết hạn trước 8. Do đó 5 không thể trở thành cực đại trong một cửa sổ nào sau khi 8 đã xuất hiện.

### Bài 4. Chỉ số hết hạn

Với k=4 và đang xử lý i=9, cửa sổ đầy đủ gồm những chỉ số nào? Trong deque, chỉ số 5 còn hợp lệ không?

**Đáp án:** cửa sổ là chỉ số `[6,7,8,9]`; chỉ số 5 đã hết hạn vì `5 <= 9-4`. Phải loại khỏi đầu deque nếu nó ở đó.

### Bài 5. Trùng giá trị và vị trí argmax

Cho `a=[5,5,4,5]`, k=2. Nếu yêu cầu **chỉ số cực đại xuất hiện sớm nhất trong mỗi cửa sổ**, dùng so sánh `<=` hay `<` khi xóa từ cuối?

**Đáp án:** dùng `<`, giữ các ứng viên **bằng nhau**. Các chỉ số cực đại sớm nhất của ba cửa sổ là `[0,1,3]`; các giá trị cực đại đều là 5.

### Bài 6. Chứng minh thời gian tuyến tính

Có n phần tử và hai vòng `while` bên trong `for`. Một chỉ số có thể bị `pop` và `popleft` **cùng nhiều lần** không? Từ đó suy ra tổng số lần xóa.

**Đáp án:** không. Chỉ số được append đúng một lần và một khi rời deque thì không được chèn trở lại. Nó chỉ có thể bị xóa một lần bằng một trong hai kiểu xóa. Tổng số lần xóa trong cả thuật toán **không vượt n**, nên tổng thời gian O(n).

### Bài 7. Cửa sổ k=1 và k=n

Cho `a=[-2,5,1]`. Tính kết quả max với k=1 và k=3.

**Đáp án:** k=1 → `[-2,5,1]`; k=3 → `[5]`. Đây là hai kiểm thử biên quan trọng.

### Bài 8. Streaming k mẫu gần đây

Bộ giám sát `StreamingWindowMax(3)` nhận `[2,1,4,3]`. Hàm `push` trong ví dụ trả gì ở bốn lần gọi?

**Đáp án:** `[None,None,4,4]`. Hai lần đầu chưa có cửa sổ đủ ba mẫu; cửa sổ `[2,1,4]` và `[1,4,3]` đều có cực đại 4.

### Bài 9. Đổi độ dài cửa sổ

Sau khi đã loại mọi chỉ số trước i−k+1, nếu đột nhiên tăng k gấp đôi để cửa sổ **mở ngược về bên trái**, deque hiện tại có chắc tính đúng không?

**Đáp án:** không. Các ứng viên cũ đã bị xóa theo biên trái trước đây không thể được khôi phục chỉ từ deque. Phải xây lại từ dữ liệu lịch sử, hoặc dùng phương pháp hỗ trợ các khoảng tùy ý.

### Bài 10. Tìm biên độ dao động

Cho `a=[4,2,12,3,8]`, k=2. Tính `max-min` cho mỗi cửa sổ và cho biết cách cài O(n).

**Đáp án:** `[2,10,9,5]`. Duy trì đồng thời một deque cho max và một deque cho min; mỗi phần tử vào/ra mỗi deque nhiều nhất một lần, nên tổng O(n), trạng thái O(k).

## 18. Tổng kết

**Deque đơn điệu** là một kỹ thuật tối ưu cho cực trị trên các **cửa sổ trượt theo thứ tự**, không chỉ là deque thông thường:

- Với **max**, lưu chỉ số theo thứ tự tăng dần; giá trị ứng viên **giảm dần**. Xóa phần tử đã hết hạn từ đầu, xóa phần tử cũ `<=` giá trị mới từ cuối, thêm chỉ số mới và lấy `a[dq[0]]`.
- Với **min**, đổi điều kiện loại từ cuối thành `>=`, khiến giá trị ứng viên **tăng dần**.
- **Tính đúng đắn** dựa trên hai ý: chỉ số cũ rời cửa sổ vĩnh viễn, và phần tử mới tốt hơn có thể lấn át phần tử cũ vì nó hết hạn muộn hơn.
- **Thời gian O(n)** vì mỗi chỉ số vào và ra deque nhiều nhất một lần; **bộ nhớ phụ O(k)** vì chỉ giữ ứng viên trong cửa sổ gần nhất.
- Khi cần cả max và min, dùng **hai deque** vẫn O(n). Khi dữ liệu đến theo luồng, lưu `(index,value)` và phát kết quả từ mẫu thứ k.

Cấu trúc này hiệu quả nhất khi **biên phải tiến dần, biên trái không lùi lại, giá trị có thứ tự so sánh rõ ràng và dữ liệu đã xử lý không bị sửa**. Nếu cần cập nhật tùy ý, truy vấn khoảng ngẫu nhiên hoặc cửa sổ mở rộng về quá khứ, hãy cân nhắc heap có hỗ trợ xóa, cây cân bằng hoặc cấu trúc truy vấn khoảng. Lựa chọn đúng luôn bắt đầu từ **bất biến dữ liệu và thao tác cần tối ưu**, thay vì chỉ từ tên cấu trúc.
