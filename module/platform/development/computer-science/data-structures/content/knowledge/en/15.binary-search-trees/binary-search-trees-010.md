# Truy vấn một khoảng khóa và giới hạn số phần tử đầu ra

Một hệ thống quản lý sản phẩm có thể cần liệt kê mọi mã sản phẩm từ 1000 đến 1999 theo thứ tự tăng dần. Một hệ thống lịch cần lấy các sự kiện trong khoảng thời gian, nhưng mỗi trang chỉ hiển thị 20 sự kiện. Đây là **truy vấn khoảng** (*range query*) kết hợp **giới hạn số kết quả** (*limit*). Cây tìm kiếm nhị phân (BST) hỗ trợ loại truy vấn này nhờ bất biến thứ tự trên toàn bộ cây con trái và phải.

Điểm quan trọng là BST không cần duyệt mọi nút để lọc khoảng. Ta có thể đi tới ranh giới dưới, bỏ qua các nhánh chắc chắn nằm ngoài khoảng, rồi duyệt theo thứ tự cho tới khi vượt ranh giới trên hoặc đã trả đủ số phần tử. Với cây cân bằng, truy vấn có thể đạt **O(log n + r)**, trong đó n là số nút và r là số kết quả thực sự được trả về.

Bài thuộc chương **Cây tìm kiếm nhị phân** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, tập trung vào **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Nội dung dưới đây làm rõ hợp đồng của range query, cách cắt tỉa nhánh, giới hạn đầu ra, phân trang, bộ đếm kết quả và cách triển khai an toàn.

## 1. Truy vấn khoảng là gì?

Cho một BST lưu các cặp khóa–giá trị. Truy vấn khoảng lấy các nút có khóa nằm trong một miền xác định bởi cận dưới và cận trên.

Ví dụ, với các khóa:

~~~text
10, 20, 25, 30, 40, 50, 60, 70
~~~

Truy vấn khoảng đóng từ 20 đến 50 trả:

~~~text
20, 25, 30, 40, 50
~~~

Ta thường ký hiệu:

- Khoảng đóng [low, high]: bao gồm cả hai đầu mút.
- Khoảng mở (low, high): loại cả hai đầu mút.
- Nửa mở [low, high): gồm low, không gồm high.
- Nửa mở (low, high]: không gồm low, gồm high.

Ví dụ với low = 20 và high = 50:

| Loại khoảng | Kết quả |
| --- | --- |
| [20, 50] | 20, 25, 30, 40, 50 |
| (20, 50) | 25, 30, 40 |
| [20, 50) | 20, 25, 30, 40 |
| (20, 50] | 25, 30, 40, 50 |

**Phải định nghĩa rõ biên có được bao gồm hay không.** Nếu API và giao diện hiểu khác nhau về dấu bằng, kết quả ở đúng đầu mút sẽ bị thiếu hoặc thừa.

### 1.1. Khoảng rỗng và khoảng đảo

Nếu low > high, khoảng không có phần tử theo thứ tự thông thường. Nếu low = high:

- [low, high] chỉ có thể chứa đúng khóa đó.
- [low, high), (low, high] và (low, high) đều rỗng.

Một API có thể trả danh sách rỗng cho khoảng không hợp lệ hoặc báo lỗi nếu low > high. Cả hai đều có thể chấp nhận nếu hợp đồng được công bố nhất quán.

### 1.2. Khóa phải có thứ tự

BST dựa trên một comparator ổn định để xác định khóa nào nhỏ hơn, bằng hoặc lớn hơn khóa khác. Range query cũng phải dùng **chính comparator ấy**.

Ví dụ, nếu BST được sắp theo thời gian tạo nhưng range query lại so sánh theo tên, cây không thể cắt tỉa đúng. Nếu dùng khóa tổng hợp như (score, id), khoảng phải được diễn giải theo comparator của cặp khóa, không tùy tiện chỉ so sánh score ở một số bước.

## 2. Bất biến BST giúp cắt tỉa nhánh ngoài khoảng

BST với khóa duy nhất duy trì:

- Mọi khóa trong toàn bộ cây con trái của nút k đều nhỏ hơn k.
- Mọi khóa trong toàn bộ cây con phải của nút k đều lớn hơn k.
- Hai cây con cũng tự thỏa bất biến BST.

Xét cây:

~~~text
                   40
                 /    \
               20      60
              /  \    /  \
            10   30  50   70
                /
               25
~~~

Truy vấn [20, 50]:

- Cây con chứa 10 nằm dưới nhánh trái của 20, nên 10 < 20: có thể bỏ qua phần nhỏ hơn cận dưới.
- Nút 20 nằm trong khoảng: lấy.
- Nút 25, 30 và 40 nằm trong khoảng: lấy.
- Nút 50 nằm trong khoảng: lấy.
- Nút 60 và toàn bộ cây con phải của 60 đều lớn hơn 50: bỏ qua.

Kết quả theo thứ tự tăng:

~~~text
20, 25, 30, 40, 50
~~~

Ta không cần thăm các nút 10, 60, 70 nếu đường đi và các cận cho phép cắt tỉa chúng.

### 2.1. Quy tắc cắt tỉa tại nút k

Với khoảng đóng [low, high]:

- Nếu k < low, mọi khóa ở cây con trái đều nhỏ hơn k, nên **toàn bộ cây con trái và chính k** nằm ngoài khoảng. Chỉ cần xét cây con phải.
- Nếu k > high, mọi khóa ở cây con phải đều lớn hơn k, nên **toàn bộ cây con phải và chính k** nằm ngoài khoảng. Chỉ cần xét cây con trái.
- Nếu low <= k <= high, lấy k và xét cả hai cây con, vì mỗi cây con có thể chứa khóa trong khoảng.

Với khoảng mở/đóng, điều kiện lấy nút phải xét thêm cờ bao gồm biên. Tuy nhiên, quy tắc bỏ qua nhánh vẫn dựa trên việc mọi khóa của nhánh nằm một phía của k.

### 2.2. Vì sao duyệt inorder?

Duyệt inorder theo thứ tự trái → nút → phải trên BST tạo ra các khóa tăng dần. Vì vậy, nếu bắt đầu từ khóa đầu tiên thỏa cận dưới, ta có thể trả từng kết quả theo thứ tự và dừng khi vượt cận trên.

Đây là nền tảng để giới hạn số phần tử: **khi đã lấy đủ limit kết quả, không cần duyệt phần còn lại**.

## 3. Độ phức tạp output-sensitive

Gọi:

- n: tổng số nút trong BST.
- h: chiều cao cây, tính theo số cạnh.
- k: số nút thật sự nằm trong khoảng.
- r: số nút được trả về sau khi áp dụng giới hạn; r <= k.

Một thuật toán range query tốt cần:

1. Đi từ gốc tới vị trí đầu tiên có thể thỏa cận dưới: chi phí O(h).
2. Duyệt các nút trong khoảng theo inorder: chi phí O(r).
3. Dừng khi vượt cận trên hoặc đã trả đủ limit.

Vì vậy:

\[
T(n)=O(h+r).
\]

Với BST cân bằng, h = O(log n), nên:

\[
T(n)=O(\log n+r).
\]

Đây là **độ phức tạp phụ thuộc đầu ra** (*output-sensitive complexity*): chi phí phụ thuộc số kết quả cần xuất, không chỉ số phần tử lưu.

### 3.1. Trường hợp không có kết quả

Nếu khoảng không có khóa phù hợp, r = 0. Trên cây cân bằng, thuật toán vẫn cần đi tới ranh giới để xác nhận khoảng rỗng, thường tốn O(log n), không phải O(1).

### 3.2. BST không cân bằng

BST thường có thể lệch thành chuỗi, nên h = O(n). Khi đó:

\[
O(h+r)=O(n+r)=O(n)
\]

vì r <= n. Muốn bảo đảm truy vấn khoảng O(log n + r), cần dùng BST cân bằng như AVL hoặc red-black tree, hoặc một ordered map có bảo đảm chiều cao logarit.

### 3.3. Chi phí xuất kết quả là không thể tránh

Nếu truy vấn trả r bản ghi, bản thân việc tạo hoặc gửi r bản ghi đã cần ít nhất Omega(r) công việc trong mô hình thông thường. Không có cấu trúc nào có thể trả toàn bộ r kết quả trong O(log n) thời gian khi r lớn hơn log n.

Vì vậy, O(log n + r) là một mục tiêu hợp lý cho range query trên cây cân bằng.

## 4. Giới hạn số phần tử đầu ra

Một truy vấn khoảng có thể chứa hàng nghìn hoặc hàng triệu nút. API thường cho phép tham số **limit** để giới hạn số phần tử trả về.

Ví dụ:

~~~text
range(low=100, high=999, limit=20)
~~~

Truy vấn chỉ trả tối đa 20 khóa đầu tiên theo thứ tự tăng dần. Nếu khoảng có 7 kết quả, chỉ trả 7; nếu có 1000 kết quả, chỉ trả 20.

Gọi L là limit và k là tổng số nút thỏa khoảng. Số nút trả về:

\[
r=\min(k,L).
\]

Khi L không âm, độ phức tạp truy vấn có giới hạn là:

\[
O(h+\min(k,L)).
\]

Với cây cân bằng:

\[
O(\log n+\min(k,L)).
\]

**Limit giới hạn lượng đầu ra và lượng duyệt trong vùng kết quả**, nhưng không loại bỏ chi phí tìm điểm bắt đầu. Vì vậy limit = 1 không có nghĩa mọi range query đều O(1): cây vẫn phải tìm nút đầu tiên thỏa cận dưới.

### 4.1. Limit bằng 0 và limit âm

Một API nên định nghĩa:

- limit = 0: trả ngay danh sách/iterator rỗng, không cần duyệt cây.
- limit > 0: trả tối đa limit phần tử.
- limit < 0: báo lỗi tham số, trừ khi API có quy ước đặc biệt được công bố.

Không nên âm thầm diễn giải limit âm thành “không giới hạn”, vì lỗi truyền tham số có thể làm một truy vấn vốn nhỏ trở thành truy vấn rất lớn.

### 4.2. Limit không phải tổng số kết quả

Giả sử range có 200 khóa nhưng limit = 20. API trả 20 bản ghi, không có nghĩa tổng số bản ghi là 20. Muốn biết còn dữ liệu hay không, có thể:

- Trả thêm cờ has_more.
- Trả cursor cho trang tiếp theo.
- Trả tổng số lượng nếu hệ thống có thể tính chi phí phù hợp.

Không nên luôn đếm toàn bộ range chỉ để trả trang đầu nếu mục tiêu là giảm độ trễ.

## 5. Cài đặt iterator range với biên đóng/mở

Một cách dễ hiểu là dùng đệ quy và cắt tỉa nhánh theo low/high. Tuy nhiên, cây lệch rất sâu có thể vượt giới hạn đệ quy. Ví dụ dưới đây dùng **stack tường minh** và inorder lặp, nên không phụ thuộc call stack của Python.

Mã giới hạn khóa là các kiểu có thể so sánh theo thứ tự nhất quán; ví dụ dùng số nguyên. Sentinel riêng biểu diễn biên không giới hạn, vì None vẫn có thể là một giá trị khóa trong một thiết kế tổng quát hơn.

~~~python
_UNBOUNDED = object()


def iter_range(
    root,
    low=_UNBOUNDED,
    high=_UNBOUNDED,
    *,
    include_low=True,
    include_high=True,
    limit=None,
):
    """Sinh (key, value) theo thứ tự tăng trong khoảng."""
    if limit is not None:
        if type(limit) is not int or limit < 0:
            raise ValueError("limit phải là số nguyên không âm")
        if limit == 0:
            return

    if low is not _UNBOUNDED and high is not _UNBOUNDED:
        if low > high:
            return
        if low == high and not (include_low and include_high):
            return

    stack = []
    node = root
    emitted = 0

    # Tìm đường tới khóa đầu tiên có thể thỏa cận dưới.
    while node is not None or stack:
        while node is not None:
            can_be_answer_or_later = (
                low is _UNBOUNDED
                or node.key > low
                or (include_low and node.key == low)
            )

            if can_be_answer_or_later:
                stack.append(node)
                node = node.left
            else:
                # node nhỏ hơn low, hoặc bằng low nhưng bị loại.
                # Mọi khóa bên trái còn nhỏ hơn nữa.
                node = node.right

        if not stack:
            break

        node = stack.pop()

        # Inorder tăng dần: vượt cận trên thì có thể dừng hẳn.
        if high is not _UNBOUNDED:
            above_high = (
                node.key > high
                or (node.key == high and not include_high)
            )
            if above_high:
                break

        # Nếu cận dưới vẫn bị vi phạm thì không phát ra.
        meets_low = (
            low is _UNBOUNDED
            or node.key > low
            or (include_low and node.key == low)
        )

        if meets_low:
            yield (node.key, node.value)
            emitted += 1
            if limit is not None and emitted >= limit:
                return

        node = node.right
~~~

### 5.1. Cách hoạt động của stack

Đoạn đầu tiên không đẩy mọi nút vào stack. Nó tìm đường tới **nút đầu tiên có thể là kết quả**:

- Nếu node.key > low, node có thể thỏa cận dưới; lưu node rồi tiếp tục sang trái để tìm khóa nhỏ hơn nhưng vẫn có thể >= low.
- Nếu node.key < low, toàn bộ cây con trái chắc chắn nhỏ hơn low; bỏ nhánh trái và đi phải.
- Nếu node.key == low nhưng biên dưới mở, node bị loại và mọi khóa trái của nó cũng nhỏ hơn low; đi phải.
- Nếu low không giới hạn, đi tới trái nhất như inorder thông thường.

Sau đó mỗi lần pop lấy nút kế tiếp theo thứ tự tăng. Khi gặp khóa vượt high, mọi khóa sau nó cũng lớn hơn, nên có thể dừng.

### 5.2. Ví dụ sử dụng

~~~python
class Node:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None


root = Node(40, "forty")
root.left = Node(20, "twenty")
root.right = Node(60, "sixty")
root.left.left = Node(10, "ten")
root.left.right = Node(30, "thirty")
root.left.right.left = Node(25, "twenty-five")
root.right.left = Node(50, "fifty")
root.right.right = Node(70, "seventy")

assert list(iter_range(root, 20, 50)) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (40, "forty"),
    (50, "fifty"),
]

assert list(iter_range(root, 20, 50, include_low=False)) == [
    (25, "twenty-five"),
    (30, "thirty"),
    (40, "forty"),
    (50, "fifty"),
]

assert list(iter_range(root, 20, 50, include_high=False)) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (40, "forty"),
]

assert list(iter_range(root, 20, 50, limit=2)) == [
    (20, "twenty"),
    (25, "twenty-five"),
]

assert list(iter_range(root, 35, 35)) == []
assert list(iter_range(root, 35, 35, include_low=False)) == []
assert list(iter_range(root, 80, 100)) == []
assert list(iter_range(root, 0, 100, limit=0)) == []
~~~

### 5.3. Vì sao iterator tiết kiệm bộ nhớ?

Nếu dùng list comprehension để gom tất cả kết quả, bộ nhớ phụ có thể là O(k). Iterator chỉ giữ stack đường đi và phát từng phần tử khi caller yêu cầu; bộ nhớ phụ là O(h).

Khi caller chỉ lấy 20 phần tử đầu, iterator dừng sau 20 kết quả. Các phần tử còn lại trong khoảng không cần được tạo thành danh sách.

Lưu ý: nếu caller gọi list(...) trên iterator, toàn bộ kết quả vẫn được materialize và tốn O(k) bộ nhớ. Lợi ích chỉ có khi caller xử lý từng phần tử hoặc dừng sớm.

## 6. Truy vấn giảm dần

Một số API cần trả kết quả từ khóa lớn xuống nhỏ, ví dụ các sự kiện gần thời điểm hiện tại nhất hoặc bảng xếp hạng giảm dần.

Có thể duyệt **reverse inorder**: phải → nút → trái. Khi đó:

- Tìm nút đầu tiên <= high.
- Phát khóa giảm dần.
- Dừng khi nhỏ hơn low hoặc đã đạt limit.

Không nên lấy toàn bộ kết quả tăng dần rồi đảo danh sách nếu chỉ cần một trang đầu giảm dần; cách đó có thể phải duyệt và lưu toàn bộ k kết quả dù limit nhỏ.

Với iterator giảm dần, độ phức tạp cũng O(h+r) và bộ nhớ phụ O(h).

## 7. Phân trang: offset và cursor

Limit thường là một phần của phân trang. Có hai cách phổ biến.

### 7.1. Offset pagination

Ví dụ:

~~~text
range(low=100, high=999, offset=40, limit=20)
~~~

Nghĩa là bỏ qua 40 kết quả đầu, rồi trả 20 kết quả tiếp theo.

Nếu dùng iterator inorder đơn giản, chi phí phải duyệt qua offset + limit kết quả sau khi tìm cận dưới:

\[
O(h+offset+limit).
\]

Với trang đầu, offset = 0 nên không có phí bỏ qua. Nhưng trang rất sâu có thể chậm dù chỉ trả 20 bản ghi.

Offset cũng có vấn đề khi dữ liệu thay đổi giữa các lần gọi. Nếu một khóa mới được chèn trước vị trí offset, các phần tử ở trang sau có thể bị lặp hoặc bị bỏ qua.

### 7.2. Cursor/keyset pagination

Cursor pagination dùng **khóa cuối cùng của trang trước** làm mốc. Ví dụ trang đầu trả:

~~~text
20, 25, 30
cursor = 30
~~~

Trang tiếp theo tìm các khóa **lớn hơn 30** trong cùng khoảng và lấy tối đa 3:

~~~text
35, 40, 45
cursor = 45
~~~

Trên BST, ta bắt đầu tìm successor/lower bound nghiêm ngặt sau cursor, rồi tiếp tục inorder. Chi phí mỗi trang gần:

\[
O(h+limit).
\]

Với BST cân bằng, đó là O(log n + limit), không phụ thuộc số trang đã đi qua như offset.

### 7.3. Cursor phải chứa đủ khóa sắp xếp

Nếu sắp theo khóa đơn, cursor có thể là khóa cuối cùng. Nếu sắp theo nhiều trường, ví dụ (createdAt, id), cursor phải lưu **cả cặp** để thứ tự ổn định và tránh bỏ sót bản ghi có cùng timestamp.

Không nên chỉ lưu timestamp nếu nhiều bản ghi có cùng thời gian tạo. Truy vấn tiếp theo dùng điều kiện khóa tổng hợp **lớn hơn cursor** theo comparator của chỉ mục.

### 7.4. Dữ liệu thay đổi giữa các trang

Cursor không tự tạo snapshot. Nếu có chèn/xóa/cập nhật giữa hai lần lấy trang, kết quả vẫn có thể thay đổi:

- Khóa mới lớn hơn cursor có thể xuất hiện ở trang sau.
- Khóa đã xóa sẽ không còn được trả.
- Nếu một bản ghi đổi khóa sắp xếp từ trước cursor sang sau cursor, có thể xuất hiện lại.
- Nếu đổi từ sau cursor sang trước cursor, có thể không xuất hiện trong phiên duyệt hiện tại.

Nếu cần duyệt một tập dữ liệu nhất quán, cần **snapshot/version**, transaction phù hợp hoặc một mốc thời gian cố định theo hợp đồng hệ thống.

## 8. Offset, cursor và limit khác nhau thế nào?

| Tham số | Vai trò | Ảnh hưởng chi phí |
| --- | --- | --- |
| low/high | Xác định miền khóa | Tìm biên và cắt tỉa nhánh |
| include_low/include_high | Xác định có lấy hai đầu mút không | Thay đổi điều kiện so sánh |
| limit | Giới hạn số kết quả trả về | Giới hạn phần duyệt trong vùng kết quả |
| offset | Bỏ qua số kết quả đầu | Có thể phải duyệt nhiều kết quả bị bỏ qua |
| cursor | Bắt đầu sau/trước một khóa mốc | Có thể định vị trực tiếp trong BST |
| order | Tăng dần hoặc giảm dần | Chọn inorder hoặc reverse inorder |

**Limit không thay thế offset/cursor.** Limit nói trang có tối đa bao nhiêu phần tử; cursor/offset nói trang bắt đầu ở đâu.

## 9. Đếm số phần tử trong khoảng

Có lúc API chỉ cần biết có bao nhiêu khóa trong khoảng mà không cần tải toàn bộ bản ghi.

Nếu chỉ có BST cơ bản, cách đơn giản là duyệt range và tăng bộ đếm, thời gian O(h+k), nhưng không cần lưu kết quả nên bộ nhớ phụ O(h).

Có thể làm nhanh hơn bằng cách bổ sung metadata **subtree_size**: mỗi nút lưu số nút trong cây con gốc tại nó.

\[
size(v)=1+size(v.left)+size(v.right).
\]

Nếu BST cân bằng và cập nhật metadata đúng sau chèn/xóa/rotation, ta có thể tính:

- rank(q): số khóa nhỏ hơn q.
- upper_rank(q): số khóa nhỏ hơn hoặc bằng q.
- count([low, high]) = upper_rank(high) - rank(low) với khoảng đóng.

Mỗi rank đi theo một đường từ gốc và dùng subtree_size để cộng cả một cây con mà không duyệt từng nút. Trên cây cân bằng đã augment, rank có thể O(log n), nên đếm khoảng cũng O(log n).

**Không có subtree_size thì không được tự nhận count range O(log n)** chỉ vì BST có thứ tự. Metadata cần được duy trì và kiểm chứng.

### 9.1. Rank với subtree_size

Giả sử nút v có cây con trái kích thước L:

- Nếu q <= v.key, tiếp tục tìm ở trái.
- Nếu q > v.key, mọi khóa trong cây con trái và chính v đều nhỏ hơn q; cộng L+1 rồi đi phải.

Tổng chi phí O(h). Cây cân bằng cho O(log n).

Khi có khóa trùng, định nghĩa rank cần nói rõ là số khóa nhỏ hơn, số entry nhỏ hơn, hay vị trí đầu/cuối của nhóm bằng nhau. Khóa tổng hợp có thể làm semantics rõ ràng.

## 10. Kết quả lớn: materialize, stream hay trả ID?

Range query có thể tạo ra lượng dữ liệu rất lớn. Có ba kiểu API:

1. **Materialized list:** trả toàn bộ kết quả thành một list. Dễ dùng nhưng bộ nhớ O(k), thời gian O(h+k).
2. **Iterator/stream:** trả từng phần tử khi caller đọc. Bộ nhớ phía truy vấn có thể O(h), giúp dừng sớm và áp dụng limit.
3. **Page response:** trả một batch có limit cùng next_cursor/has_more. Phù hợp API qua mạng và UI.

Không phải lúc nào cũng nên trả cả record lớn. Nếu caller chỉ cần khóa, có thể trả key hoặc ID rồi tải chi tiết khi cần. Nếu cần hiển thị bảng, có thể chỉ lấy các trường cần thiết để giảm I/O và serialization.

### 10.1. has_more chính xác cần biết thêm một phần tử?

Nếu limit = 20, sau khi đã trả 20 phần tử, ta chưa biết còn phần tử thứ 21 hay không nếu chưa thử đọc thêm. Có hai chiến lược:

- **Fetch limit + 1:** đọc tối đa 21 phần tử. Trả 20 phần tử đầu; nếu có phần tử thứ 21 thì has_more = true.
- **Dùng iterator tiếp tục:** sau khi trả 20, thử lấy thêm một lần. Nếu thành công, đặt has_more = true; giữ cursor theo phần tử thứ 20 để trang tiếp theo bắt đầu sau nó.

Fetch limit+1 giúp biết có trang sau mà không cần đếm toàn bộ range. Chi phí vẫn O(h+limit) trên BST cân bằng.

## 11. API thiết kế rõ ràng

Một API range tốt nên công bố:

~~~text
range(
    low,
    high,
    include_low=True,
    include_high=True,
    limit=None,
    after=None,
    order="asc"
)
~~~

Nhưng không nhất thiết mọi hệ thống cần tất cả tham số. Một số quy tắc:

- Nếu dùng cursor, nên quy định cursor có bao gồm chính khóa mốc hay không. Thông thường trang tiếp theo dùng strictly-after để không lặp phần tử cuối trang trước.
- Nếu low/high và cursor cùng được cung cấp, quy định rõ miền cuối cùng là giao của các điều kiện.
- Nếu order = desc, cursor cần dùng điều kiện strictly-before.
- Nếu limit vắng mặt, API có thể trả iterator không giới hạn hoặc yêu cầu limit bắt buộc để tránh truy vấn quá lớn.
- Nếu low > high, chọn trả rỗng hoặc báo lỗi và ghi rõ.
- Nếu comparator có thể so sánh không đồng nhất, phải xác thực đầu vào trước khi duyệt.

### 11.1. Ví dụ request/response

~~~json
{
  "low": 100,
  "high": 999,
  "includeLow": true,
  "includeHigh": false,
  "limit": 20,
  "after": 135,
  "order": "asc"
}
~~~

Response minh họa:

~~~json
{
  "items": [
    {"key": 140, "value": "item-140"},
    {"key": 150, "value": "item-150"}
  ],
  "nextCursor": 150,
  "hasMore": false
}
~~~

Đây chỉ là hợp đồng minh họa. Trong hệ thống thực, cursor có thể cần token opaque chứa khóa tổng hợp, phiên bản index, hướng duyệt hoặc thông tin snapshot; không nên tin cursor do client gửi mà chưa xác thực/kiểm tra.

## 12. Đánh đổi với các cấu trúc khác

| Cấu trúc | Range query có thứ tự | Limit/pagination | Nhận xét |
| --- | --- | --- | --- |
| Hash map | Thường phải quét O(n), rồi sắp k kết quả nếu cần | Limit có thể giảm output nhưng vẫn cần quét để tìm | Tối ưu exact lookup |
| BST không cân bằng | O(h+r), worst-case O(n) | Cursor tốt nếu tìm được vị trí trong O(h) | h có thể O(n) |
| AVL/red-black tree | O(log n+r) | Cursor/keyset tự nhiên theo successor | Bảo đảm chiều cao logarit |
| Sorted array | O(log n+r) với binary search | Slice/page theo chỉ số thuận tiện | Chèn/xóa giữa O(n) |
| B+ tree / database ordered index | Tìm trang đầu rồi scan các khóa liên tiếp | Cursor/page hiệu quả | Phù hợp dữ liệu lớn, phân trang lưu trữ |
| Heap | Không có range order tổng quát | Limit chỉ lấy các phần tử ưu tiên liên tiếp bằng pop | Tối ưu min/max, không phải sorted map |

Nếu dữ liệu ít thay đổi và nhiều truy vấn, mảng sắp xếp có thể đơn giản. Nếu vừa cập nhật vừa range query thường xuyên, balanced BST hoặc ordered index thích hợp hơn. Nếu chỉ cần top-priority, heap có thể tốt hơn.

## 13. Lỗi thường gặp

1. **Duyệt toàn bộ cây rồi lọc** dù BST cho phép cắt tỉa. Điều này làm range query O(n) ngay cả khi khoảng nhỏ.
2. **Chỉ kiểm tra nút hiện tại, không tận dụng bất biến cây con.** Cần bỏ cả nhánh chắc chắn ngoài khoảng.
3. **Nhầm khoảng đóng với khoảng mở.** Khóa bằng low/high có thể bị lấy thừa hoặc bỏ sót.
4. **Dừng ngay khi gặp khóa lớn hơn low.** Vẫn có thể còn khóa nhỏ hơn nhưng >= low trong cây con trái; cần đi trái để tìm biên đầu tiên.
5. **Không dừng khi vượt high.** Inorder tăng dần bảo đảm các khóa sau cũng vượt high.
6. **Giới hạn limit sau khi đã tạo toàn bộ list.** Output vẫn bị giới hạn nhưng thời gian/bộ nhớ không được tiết kiệm.
7. **Cho rằng limit = 1 nghĩa truy vấn O(1).** Vẫn cần tìm điểm bắt đầu O(h).
8. **Dùng offset lớn cho phân trang sâu.** Có thể phải duyệt qua nhiều kết quả đã bỏ.
9. **Cursor chỉ chứa một phần của khóa tổng hợp.** Có thể lặp hoặc bỏ sót các bản ghi cùng giá trị sắp xếp.
10. **Không xét thay đổi dữ liệu giữa các trang.** Cursor không tự bảo đảm snapshot.
11. **Tuyên bố range O(log n+k) trên BST bất kỳ.** Công thức phụ thuộc chiều cao h; cần cây cân bằng để có logarit.
12. **Tuyên bố đếm khoảng O(log n) trên BST cơ bản.** Cần subtree_size hoặc metadata phù hợp.
13. **Dùng đệ quy trên cây lệch rất sâu mà không xét call stack.** Iterator lặp có thể an toàn hơn.
14. **Không định nghĩa low > high, limit âm hoặc biên không giới hạn.** API mơ hồ dễ tạo lỗi hoặc truy vấn quá lớn.

## 14. Kiểm thử các trường hợp biên

Với tập khóa {10, 20, 25, 30, 40, 50, 60, 70}, cần kiểm tra:

| Truy vấn | Kết quả kỳ vọng |
| --- | --- |
| [20, 50] | 20, 25, 30, 40, 50 |
| (20, 50) | 25, 30, 40 |
| [20, 50) | 20, 25, 30, 40 |
| (20, 50] | 25, 30, 40, 50 |
| [35, 35] | Rỗng nếu không có khóa 35 |
| [30, 30] | Chỉ 30 |
| (30, 30] | Rỗng |
| [80, 100] | Rỗng |
| [0, 100], limit 1 | 10 |
| [0, 100], limit 0 | Rỗng |
| [0, 100], limit 3 | 10, 20, 25 |
| low > high | Rỗng hoặc lỗi theo contract |

Kiểm thử thêm:

- Cây rỗng.
- Một nút.
- BST lệch trái và lệch phải.
- Biên đúng bằng khóa gốc.
- Biên nằm giữa hai khóa.
- Khoảng bao trùm toàn bộ cây.
- Khoảng không có phần tử.
- Limit lớn hơn số kết quả.
- Cursor nằm đúng khóa cuối trang và cursor không còn tồn tại trong cây.
- Dữ liệu bị chèn/xóa giữa hai trang.
- Truy vấn giảm dần nếu API hỗ trợ.

## 15. Ví dụ kiểm thử iterator và limit

~~~python
def keys(items):
    return [key for key, _ in items]


assert keys(iter_range(root, 20, 50)) == [20, 25, 30, 40, 50]
assert keys(iter_range(root, 20, 50, limit=1)) == [20]
assert keys(iter_range(root, 20, 50, limit=3)) == [20, 25, 30]
assert keys(iter_range(root, 20, 50, include_low=False)) == [
    25, 30, 40, 50
]
assert keys(iter_range(root, 20, 50, include_high=False)) == [
    20, 25, 30, 40
]
assert keys(iter_range(root, 100, 200)) == []
assert keys(iter_range(root, 0, 100, limit=0)) == []
~~~

Để kiểm thử tính dừng sớm, có thể đếm số lần iterator yield hoặc số nút được thăm bằng một phiên bản instrumented. Với limit = 3, thuật toán không được duyệt hết phần còn lại của khoảng chỉ để tạo danh sách rồi mới cắt.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** BST chứa các khóa [10, 20, 25, 30, 40, 50, 60]. Hãy liệt kê kết quả của [20, 50], (20, 50), [20, 50) và (20, 50].

*Gợi ý:* Lần lượt [20,25,30,40,50], [25,30,40], [20,25,30,40], [25,30,40,50].

**Bài 2.** Một BST cân bằng có n nút, range query trả k kết quả. Vì sao chi phí là O(log n+k) chứ không chỉ O(log n)?

*Gợi ý:* Cần tìm ranh giới O(log n), sau đó phải thăm/xuất từng kết quả, tốn O(k).

**Bài 3.** Một API nhận limit = 0. Hành vi nào hợp lý và vì sao không nên bắt đầu duyệt cây?

*Gợi ý:* Trả rỗng ngay. Không có phần tử nào cần xuất, nên không cần tìm điểm bắt đầu.

**Bài 4.** Với limit = 20 và offset = 10000, tại sao trang có thể chậm? Cursor giải quyết phần nào?

*Gợi ý:* Offset phải bỏ qua 10000 kết quả. Cursor cho phép tìm trực tiếp vị trí sau khóa mốc trong O(h), rồi lấy 20 kết quả.

**Bài 5.** Một chỉ mục sắp theo (createdAt, id). Cursor chỉ chứa createdAt. Có thể xảy ra lỗi gì?

*Gợi ý:* Nhiều bản ghi có cùng createdAt; trang sau có thể bỏ sót hoặc lặp bản ghi. Cursor cần cả id để xác định vị trí duy nhất.

**Bài 6.** Khi nào count([low, high]) có thể O(log n) thay vì O(h+k)?

*Gợi ý:* BST cân bằng có augmentation subtree_size và rank. Tính upper_rank(high) - rank(low).

**Bài 7.** Truy vấn [35, 35] với cả hai biên đóng trả gì nếu cây có khóa 35? Nếu mở cận dưới thì sao?

*Gợi ý:* Khoảng đóng trả đúng một nút 35; nếu mở cận dưới thì rỗng.

**Bài 8.** Vì sao iterator range dùng O(h) bộ nhớ phụ còn list kết quả dùng O(k)?

*Gợi ý:* Iterator chỉ giữ stack đường đi inorder; list phải lưu toàn bộ k cặp key-value đã tạo.

**Bài 9.** Một BST không cân bằng có chiều cao n-1 và range query trả 5 kết quả. Có thể bảo đảm O(log n+5) không?

*Gợi ý:* Không. Chi phí tìm ranh giới O(h)=O(n); cần cây cân bằng để bảo đảm logarit.

**Bài 10.** Thiết kế điều kiện tiếp tục trang tiếp theo theo cursor cho truy vấn tăng dần và giảm dần.

*Gợi ý:* Tăng dần dùng key > cursor; giảm dần dùng key < cursor theo cùng comparator, kết hợp low/high ban đầu.

## 17. Ghi nhớ trọng tâm

- **Range query** lấy các khóa nằm trong một khoảng; API phải quy định rõ biên đóng/mở và hành vi khi low > high.
- BST dùng bất biến thứ tự để **cắt tỉa toàn bộ nhánh** chắc chắn nằm ngoài khoảng.
- Duyệt inorder tạo kết quả tăng dần; khi vượt high có thể dừng.
- Nếu cây có chiều cao h và trả r kết quả, range query có giới hạn thường tốn **O(h+r)**; BST cân bằng cho **O(log n+r)**.
- Với limit = L, số kết quả r = min(k,L); chi phí cân bằng là **O(log n+min(k,L))**. Limit giới hạn đầu ra nhưng vẫn cần định vị biên.
- Iterator giúp xử lý từng phần tử với bộ nhớ phụ O(h); tạo list toàn bộ tốn O(k) bộ nhớ.
- Offset pagination có thể phải duyệt các kết quả đã bỏ qua; cursor/keyset pagination định vị sau khóa mốc và phù hợp hơn cho trang sâu.
- Cursor phải chứa đủ khóa sắp xếp, nhất là khi dùng khóa tổng hợp; cursor không tự tạo snapshot khi dữ liệu thay đổi.
- Đếm khoảng O(log n) cần metadata như subtree_size và rank; BST cơ bản phải duyệt các kết quả để đếm.
- Công thức logarit đòi hỏi BST cân bằng; BST lệch có h = O(n).

Một range query hiệu quả không chỉ là “lọc các khóa nằm giữa hai số”. Nó tận dụng **bất biến BST để tìm ranh giới, bỏ qua nhánh không liên quan và chỉ duyệt phần kết quả cần trả**. Khi kết hợp limit và cursor đúng cách, ta kiểm soát được cả lượng công việc, bộ nhớ và độ trễ của những truy vấn có thể trả về rất nhiều dữ liệu.
