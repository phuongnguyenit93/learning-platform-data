# Vì sao bảng băm thông thường không hỗ trợ hiệu quả truy vấn thứ tự

Một bảng băm (*hash table*) rất hợp để trả lời câu hỏi **“Khóa `K` có tồn tại không, và giá trị của nó là gì?”**. Nhưng khi cần câu trả lời như **“Khóa nhỏ nhất là gì?”, “Khóa nào đứng ngay sau `K`?”, “Các khóa từ 100 đến 200 là những khóa nào?”**, bảng băm thông thường không còn phát huy ưu thế giống như tra cứu chính xác.

Ví dụ, một hệ thống học tập lưu ánh xạ `studentId → điểm`. Truy vấn `studentId = 1024` là **tra cứu bằng khóa chính xác**; còn truy vấn **mọi ID trong khoảng `[1000, 2000]` theo thứ tự tăng dần** là **truy vấn thứ tự**. Có thể dùng bảng băm để làm cả hai, nhưng chi phí khác nhau rất nhiều.

Bài thuộc chương **Bảng băm** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, tập trung vào **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ** khi lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Mục tiêu là hiểu **vì sao tính chất định vị bằng hash không bảo toàn thứ tự khóa**, phân biệt các loại “thứ tự”, tự phân tích những truy vấn bị chậm và chọn được cấu trúc thay thế hoặc chỉ mục phụ phù hợp.

## 1. Phân loại truy vấn trước khi chọn cấu trúc

Ta giả sử một map lưu cặp `key → value`, với các khóa có thể so sánh thứ tự, chẳng hạn số nguyên, thời gian hoặc chuỗi có quy tắc so sánh xác định.

| Nhóm truy vấn | Ví dụ | Cần biết gì? |
| --- | --- | --- |
| **Khóa chính xác** (*exact match*) | `get(120)`, `contains(120)` | Có đúng khóa `120` hay không |
| **Min/max** | Khóa nhỏ nhất/lớn nhất | So sánh thứ tự trên nhiều khóa |
| **Predecessor** | Khóa lớn nhất nhỏ hơn `120` | Quan hệ `<` giữa các khóa |
| **Successor** | Khóa nhỏ nhất lớn hơn `120` | Quan hệ `>` giữa các khóa |
| **Lower bound** | Khóa đầu tiên `>= 120` | Khả năng định vị điểm bắt đầu một khoảng |
| **Range query** | Mọi khóa `100 <= k <= 200` | Lọc theo thứ tự và có thể xuất theo thứ tự |
| **Sorted iteration** | Duyệt các khóa từ nhỏ tới lớn | Duy trì hoặc dựng thứ tự toàn cục |
| **Rank** | Có bao nhiêu khóa nhỏ hơn `120`? | Đếm khóa đứng trước |
| **Select** | Khóa nhỏ thứ `i` là gì? | Vị trí theo thứ tự sau khi sắp xếp |

**Hash map thông thường tối ưu chủ yếu cho nhóm đầu tiên: tìm khóa bằng phép bằng nhau (*equality*)**, chứ không được thiết kế như một chỉ mục có thể định vị theo `<`, `>` hoặc khoảng.

Đừng nhầm truy vấn **“điểm cao nhất”** với **“khóa lớn nhất”**. Nếu map là `studentId → score`, thì `max(key)` chọn ID lớn nhất, không chọn điểm cao nhất. Nếu cần thứ tự theo **giá trị điểm**, phải thiết kế chỉ mục theo `score` hoặc dùng thuật toán tìm trên tất cả cặp khóa–giá trị.

## 2. Cách bảng băm định vị entry không giữ quan hệ thứ tự

Một bảng băm có `m` bucket có thể lấy vị trí lưu một khóa bằng:

\[
\operatorname{bucket}(k)=h(k)\bmod m.
\]

Hàm băm `h` được dùng để **phân tán khóa** tới các vị trí lưu, nhằm làm cho bucket có ít phần tử trong tình huống thông thường. Nó **không có hợp đồng** rằng khóa nhỏ sẽ nằm ở bucket nhỏ, hoặc các bucket liên tiếp chứa các khóa liên tiếp.

Ví dụ với `h(k)=k`, `m=7`:

| Khóa | Bucket `k % 7` |
| ---: | ---: |
| 10 | 3 |
| 20 | 6 |
| 30 | 2 |
| 40 | 5 |
| 50 | 1 |

Sắp xếp khóa tăng: `10, 20, 30, 40, 50`. Sắp xếp theo **chỉ số bucket**: `50, 30, 10, 40, 20`.

```text
Mảng bucket (m=7):

bucket[0] :  —
bucket[1] :  50
bucket[2] :  30
bucket[3] :  10
bucket[4] :  —
bucket[5] :  40
bucket[6] :  20

Thứ tự vật lý bucket ≠ thứ tự số học của khóa.
```

Đây còn là một hàm băm ví dụ đơn giản, chưa xét hash được trộn bit, dùng seed ngẫu nhiên hoặc bucket có nhiều khóa va chạm. Với các hash map thực tế, việc suy ra thứ tự khóa từ vị trí bucket càng không phải hợp đồng có thể dựa vào.

### 2.1. Va chạm làm bucket có nhiều khóa, nhưng không sinh ra thứ tự

Giả sử `m=5`, các khóa `7, 12, 17` cùng tới bucket `2`. Nếu dùng **separate chaining** với danh sách liên kết, bucket này có thể chứa:

```text
bucket[2] → [17] → [12] → [7] → null
```

hoặc thứ tự khác tùy thao tác chèn. **Linked list trong bucket không phải danh sách được sắp theo khóa** trừ khi triển khai cố ý duy trì thứ tự. Ngay cả khi ta giữ **mỗi bucket riêng lẻ** có thứ tự, toàn bộ bảng vẫn không tự có thứ tự toàn cục vì vị trí bucket không phản ánh thứ tự khóa.

Với **open addressing**, các entry còn có thể được dời tới ô trống khác theo quy tắc dò, nên thứ tự địa chỉ vật lý lại càng không có ý nghĩa như một thứ tự khóa.

### 2.2. Hash dùng quan hệ bằng nhau; thứ tự cần quan hệ so sánh

Để tìm khóa chính xác `q`, bảng băm thường:

1. Tính `h(q)` rồi tìm bucket/chuỗi thăm dò tương ứng.
2. So sánh khóa đã gặp với `q` bằng quan hệ **bằng nhau**.
3. Trả kết quả nếu có khóa bằng `q`.

Để tìm khóa nhỏ nhất `>= q`, ta phải biết **khóa nào lớn hơn hoặc bằng `q` và khóa nào là nhỏ nhất trong số đó**. Đây là bài toán dựa trên **quan hệ thứ tự**, không chỉ equality.

Một hợp đồng hash hợp lệ yêu cầu:

\[
a=b \Longrightarrow h(a)=h(b),
\]

nhưng **không** yêu cầu:

\[
a<b \Longrightarrow h(a)<h(b).
\]

Kể cả trường hợp ngẫu nhiên hash có vẻ tăng theo một dải khóa, phép nén vào `m` bucket và chính sách va chạm vẫn có thể phá tính đó. **Hash table tổng quát không bảo đảm thứ tự**, nên không được dùng tính chất tình cờ của một hàm hash cụ thể như bằng chứng cho truy vấn thứ tự.

## 3. Hai bất biến rất khác nhau: hash map và cây tìm kiếm

Để hiểu vì sao một cấu trúc hỗ trợ truy vấn thứ tự nhanh, hãy so sánh các **bất biến**.

### 3.1. Bất biến của bảng băm

Một hash map hợp lệ thường bảo đảm:

- Mỗi khóa logic xuất hiện nhiều nhất một lần.
- Các khóa bằng nhau theo quy tắc equality phải có hash tương thích.
- Entry nằm tại vị trí cho phép tìm lại từ hash của khóa.
- Số phần tử lưu và liên kết bucket/chuỗi thăm dò được quản lý chính xác.

**Không có bất biến “mọi khóa bên trái nhỏ hơn mọi khóa bên phải”**.

### 3.2. Bất biến của cây tìm kiếm nhị phân

Một **binary search tree (BST)** theo khóa có điều kiện:

```text
                [30]
               /    \
            [15]    [45]
            /  \    /  \
          [10] [20][40] [50]
```

Với mỗi nút có khóa `k`, **mọi khóa trong cây con trái nhỏ hơn `k`**, còn **mọi khóa trong cây con phải lớn hơn `k`** (giả định các khóa phân biệt). Nhờ điều kiện này:

- Tìm `>= 23`: nếu nút `30` thỏa, có thể tìm ứng viên tốt hơn ở nhánh trái; nếu nút `15` không thỏa, bỏ hẳn cây con trái của `15`.
- Duyệt *in-order* (trái–nút–phải) thu được khóa theo thứ tự tăng.
- Truy vấn khoảng có thể bỏ qua **toàn bộ nhánh** nằm ngoài khoảng.

Một BST **không cân bằng** có thể thành một chuỗi dài `n`, làm thao tác `O(n)`. Những cấu trúc như **AVL tree** hoặc **red-black tree** duy trì cân bằng để chiều cao nằm ở `O(log n)`; khi đó ta mới có các bảo đảm logarit thông thường.

### 3.3. Vì sao bảng băm không thể “bỏ qua cả nhánh”?

Trong BST, nếu `k < low`, các khóa ở cây con trái của nút `k` cũng nhỏ hơn `low`: có thể **cắt tỉa** toàn bộ cây con.

Trong bảng băm, một bucket chứa khóa `10` không nói gì về bucket kế tiếp: nó có thể chứa `10000`, `3` hoặc rỗng. Không có điều kiện nào cho phép loại cả một vùng bucket dựa trên `low` và `high`. Muốn chắc chắn không bỏ sót, thuật toán dùng riêng hash map thường phải **xem mọi khóa**.

## 4. Phân biệt ba loại “thứ tự”

Từ “map có thứ tự” có thể gây hiểu nhầm nếu không nói rõ **thứ tự gì**.

| Loại thứ tự | Quy tắc | Có giúp lấy khóa nhỏ nhất nhanh không? |
| --- | --- | --- |
| **Thứ tự theo khóa** (*sorted/key order*) | So sánh khóa bằng `<`, `>` hoặc comparator | Có, nếu cấu trúc có chỉ mục tương ứng |
| **Thứ tự chèn** (*insertion order*) | Khóa được duyệt theo lần đầu được thêm vào | **Không**; khóa chèn đầu không nhất thiết nhỏ nhất |
| **Thứ tự truy cập** (*access order*) | Entry gần đây truy cập được di chuyển theo chính sách, ví dụ LRU | **Không**; phản ánh lịch sử sử dụng |

Ví dụ:

```text
Chèn theo thứ tự: 40, 10, 30, 20
Thứ tự chèn:      40, 10, 30, 20
Thứ tự theo khóa: 10, 20, 30, 40
```

Một map giữ **thứ tự chèn** rất hữu ích để hiển thị dữ liệu theo thứ tự người dùng thêm hoặc duy trì lịch sử, nhưng không tự giúp trả **min/max, predecessor, successor hoặc range theo khóa** nhanh.

### 4.1. Một số API thực tế

- **Python `dict`:** từ Python 3.7, thứ tự chèn là một phần đặc tả ngôn ngữ. Tuy vậy `for k in d` **không** duyệt khóa theo thứ tự số học hay từ điển, trừ khi bạn đã chèn theo thứ tự ấy và chưa có thay đổi làm thay đổi lịch sử chèn.
- **Java `LinkedHashMap`:** có thể giữ thứ tự chèn hoặc thứ tự truy cập theo cách cấu hình; **Java `TreeMap`** mới cung cấp thứ tự theo khóa dựa trên comparator.
- **C++ `std::unordered_map`:** không hứa thứ tự lặp theo khóa; **`std::map`** duyệt theo comparator của khóa.
- **Go `map`:** không quy định thứ tự duyệt. Không được dựa vào kết quả của một lần lặp để suy ra sorted order.

**Sự phân biệt quan trọng:** có thể nói “một thư viện hash map có thứ tự duyệt được bảo đảm” nhưng đó vẫn có thể là **thứ tự chèn**, **không phải thứ tự so sánh khóa**. Các thư viện kết hợp thêm chỉ mục có thứ tự là một mô hình khác, không còn chỉ có một bảng băm thuần túy.

## 5. Truy vấn min/max trên hash map

Cho map có `n` khóa. Nếu không duy trì sẵn thông tin thứ tự, để tìm **khóa nhỏ nhất** ta cần xem các khóa đang có:

```python
scores = {40: 8, 10: None, 30: 0, 20: 9}

minimum_id = min(scores)         # 10
maximum_id = max(scores)         # 40

assert minimum_id == 10
assert maximum_id == 40
```

Hai lời gọi `min(scores)`, `max(scores)` kiểm tra các khóa của dict, thường cần **`O(n)` phép so sánh**; các giá trị `None` hoặc `0` không làm thay đổi thứ tự **khóa**.

Một biểu diễn giả mã:

```text
find_min_key(map):
    if map rỗng:
        báo EMPTY hoặc trả None trong kiểu Option

    candidate = khóa đầu tiên khi duyệt
    for mỗi khóa k còn lại:
        if k < candidate:
            candidate = k
    return candidate
```

Không được lấy “khóa đầu tiên khi duyệt” làm **min** nếu map chỉ duy trì thứ tự chèn hoặc thứ tự nội bộ. Nếu map rỗng, `min` không có kết quả; trong Python `min({})` ném `ValueError` trừ khi chỉ định `default`.

### 5.1. Tại sao worst-case cần xem nhiều khóa?

Giả sử thuật toán chưa xem một khóa `u` nào đó. Vì bảng băm không ràng buộc thứ tự khóa của `u` dựa vào các bucket đã xem, khóa `u` **có thể nhỏ hơn mọi khóa đã gặp**. Nếu thuật toán dừng trước khi kiểm tra, nó không thể đảm bảo kết quả đúng cho mọi đầu vào.

Vì vậy, với **hash map không có metadata thứ tự bổ sung**, tìm min/max bằng duyệt thường có cận **`\Omega(n)` trong mô hình so sánh tổng quát**, và thuật toán quét đạt `O(n)`.

Có thể duy trì một biến `current_min` để **đọc min nhanh `O(1)`**, nhưng cần cập nhật bất biến đó trên mọi thao tác, đặc biệt khi **xóa chính khóa nhỏ nhất**: có thể phải quét lại `O(n)` hoặc dùng một chỉ mục có thứ tự. Cải thiện một phép đọc không có nghĩa tất cả thao tác vẫn giữ `O(1)`.

## 6. Predecessor, successor và lower_bound

Với tập khóa `K = {10, 20, 30, 40, 60}`:

- **Predecessor nghiêm ngặt của 30:** khóa lớn nhất **`< 30`**, tức `20`.
- **Successor nghiêm ngặt của 30:** khóa nhỏ nhất **`> 30`**, tức `40`.
- **Lower bound của 35:** khóa nhỏ nhất **`>= 35`**, tức `40`.
- **Upper bound của 30:** khóa nhỏ nhất **`> 30`**, tức `40`.

Điểm tinh tế: `lower_bound(30) = 30`, còn `successor(30) = 40`. Hai thao tác không đồng nhất khi khóa truy vấn đã tồn tại.

### 6.1. Cách làm trên hash map: quét toàn bộ

```python
def predecessor(keys_map: dict, q: int):
    candidate = None  # Ở ví dụ này, mọi khóa đều là int
    for k in keys_map:
        if k < q and (candidate is None or k > candidate):
            candidate = k
    return candidate


def lower_bound(keys_map: dict, q: int):
    candidate = None
    for k in keys_map:
        if k >= q and (candidate is None or k < candidate):
            candidate = k
    return candidate


data = {40: "d", 10: "a", 60: "e", 20: "b", 30: "c"}

assert predecessor(data, 30) == 20
assert predecessor(data, 10) is None
assert lower_bound(data, 35) == 40
assert lower_bound(data, 30) == 30
assert lower_bound(data, 61) is None
```

Độ phức tạp mỗi truy vấn là **`O(n)` thời gian, `O(1)` bộ nhớ phụ** nếu chỉ lưu một ứng viên. Ở ví dụ này, `None` dùng để báo **không có khóa thỏa** vì kiểu khóa bị giới hạn là `int`; nếu `None` cũng có thể là một khóa hợp lệ, phải dùng một sentinel/kiểu kết quả phân biệt trạng thái.

Không có phép tìm bucket đơn lẻ nào cho biết ngay khóa đứng trước/sau `q`: `hash(q)` chỉ giúp định vị **khóa bằng `q`**, không cho biết vị trí của những khóa lân cận về thứ tự.

### 6.2. Cách làm trên dãy khóa đã sắp xếp

```python
from bisect import bisect_left, bisect_right

sorted_keys = [10, 20, 30, 40, 60]

def predecessor_sorted(keys, q):
    pos = bisect_left(keys, q)
    return keys[pos - 1] if pos > 0 else None

def lower_bound_sorted(keys, q):
    pos = bisect_left(keys, q)
    return keys[pos] if pos < len(keys) else None

def successor_sorted(keys, q):
    pos = bisect_right(keys, q)
    return keys[pos] if pos < len(keys) else None

assert predecessor_sorted(sorted_keys, 30) == 20
assert lower_bound_sorted(sorted_keys, 30) == 30
assert successor_sorted(sorted_keys, 30) == 40
```

Nhờ **bất biến khóa đã sắp xếp**, phép tìm vị trí bằng binary search dùng **`O(log n)`** phép so sánh. Tuy vậy, nếu dùng **mảng/list** làm dãy sắp xếp, chèn hoặc xóa khóa ở giữa có thể cần dời **`O(n)` phần tử**. Ta đang đổi chi phí cập nhật lấy chi phí truy vấn thứ tự.

## 7. Range query: tìm tất cả khóa trong một khoảng

Giả sử cần lấy những khóa `low <= k <= high`:

```python
prices = {
    35: "sp-35",
    10: "sp-10",
    50: "sp-50",
    20: "sp-20",
    40: "sp-40",
}

low, high = 20, 40

# Trên hash map: phải xét tất cả khóa.
matching = [(k, v) for k, v in prices.items() if low <= k <= high]
assert {k for k, _ in matching} == {20, 35, 40}

# Nếu API yêu cầu tăng dần theo khóa, còn phải sắp xếp kết quả.
matching.sort(key=lambda item: item[0])
assert matching == [
    (20, "sp-20"), (35, "sp-35"), (40, "sp-40")
]
```

Gọi `n` là tổng số entry, `k` là số entry thuộc khoảng:

1. **Lọc** bằng quét hash map: `O(n)` thời gian và `O(k)` bộ nhớ để giữ kết quả.
2. Nếu phải **trả theo thứ tự tăng**, sắp xếp `k` kết quả: thêm `O(k log k)` phép so sánh (bộ nhớ phụ tùy thuật toán sắp xếp).
3. Tổng thời gian là **`O(n + k log k)`** trong mô hình so sánh khóa chi phí hằng số.

Khi khoảng **không có kết quả** (`k=0`), hash map vẫn thường phải quét **`n` khóa** để chứng minh rằng không có phần tử nào trong khoảng. Đây là điểm rất khác với một cây có thứ tự: nó có thể đi tới vị trí bắt đầu trong `O(log n)` rồi phát hiện khoảng rỗng mà không quét tất cả khóa.

### 7.1. Range query trên mảng khóa sắp xếp

```python
from bisect import bisect_left, bisect_right

data = {35: "sp-35", 10: "sp-10", 50: "sp-50",
        20: "sp-20", 40: "sp-40"}
ordered_keys = sorted(data)

left = bisect_left(ordered_keys, 20)
right = bisect_right(ordered_keys, 40)

result = [(key, data[key]) for key in ordered_keys[left:right]]
assert result == [
    (20, "sp-20"), (35, "sp-35"), (40, "sp-40")
]
```

**Sau khi đã có** `ordered_keys`, xác định hai ranh giới dùng `O(log n)`, lấy `k` kết quả dùng `O(k)`; tổng **`O(log n+k)`** cho truy vấn (bỏ qua chi phí sao chép slice nếu chỉ dùng iterator). Nhưng dựng `ordered_keys = sorted(data)` từ đầu tốn **`O(n log n)`** thời gian và **`O(n)`** bộ nhớ để lưu danh sách khóa.

Nếu mỗi lần truy vấn lại sắp xếp từ đầu, lợi thế này không còn. Muốn nhiều range query nhanh, phải **giữ chỉ mục có thứ tự qua các lần cập nhật**.

## 8. Sorted iteration, rank, select và truy vấn top-k

Những truy vấn này đều đòi hỏi nhiều thông tin hơn phép tra cứu equality.

### 8.1. Duyệt toàn bộ khóa tăng dần

```python
mapping = {30: "c", 10: "a", 20: "b"}
for key in sorted(mapping):
    print(key, mapping[key])
# 10 a
# 20 b
# 30 c
```

Hash map hỗ trợ lấy `n` khóa trong **`O(n)`** thời gian duyệt, nhưng **sắp xếp khóa** bằng thuật toán so sánh tổng quát thường tốn thêm **`O(n log n)`**. Nếu cấu trúc đã là **balanced search tree**, một lần duyệt *in-order* có thể xuất `n` entry theo khóa tăng với chi phí **`O(n)`** sau khi cây đã được xây dựng.

### 8.2. Rank và select

Với khóa đã sắp `[10, 20, 30, 40, 60]`:

- `rank(30) = 2` nếu đếm số khóa **nhỏ hơn 30** theo quy ước đánh chỉ số từ `0`.
- `select(2) = 30` nếu chọn **khóa nhỏ thứ ba** theo chỉ số `0`.

Trên hash map thông thường:

- `rank(q)`: phải đếm bao nhiêu khóa `< q`, thường **`O(n)`**.
- `select(i)`: có thể dựng danh sách sắp xếp rồi lấy phần tử ở `i`, mất **`O(n log n)`** cho cách đơn giản; thuật toán chọn thứ hạng có thể đạt **`O(n)` kỳ vọng** trên tập khóa trích ra, nhưng vẫn không phải tra cứu trực tiếp **`O(log n)`** nhờ chỉ mục hash.

**Balanced BST thông thường** chưa tự hỗ trợ `rank/select` trong `O(log n)`: để có điều này, có thể bổ sung metadata **kích thước cây con** vào mỗi nút và duy trì nó sau mọi phép xoay/chèn/xóa (*order-statistic tree*). Đây là ví dụ rõ về việc **bất biến phụ** tạo ra khả năng truy vấn mới.

### 8.3. Top-k, ưu tiên và nhầm lẫn với heap

Nếu cần **`k` giá trị lớn nhất** theo một trường điểm số, quét `n` entry rồi duy trì một **min-heap kích thước `k`** có thể tốn **`O(n log k)`** thời gian, `O(k)` bộ nhớ phụ với `1 <= k <= n`. Điều này có thể tốt hơn sắp xếp toàn bộ `n` entry trong `O(n log n)` khi `k` nhỏ.

**Heap** rất hợp nếu bài toán cần xem/lấy phần tử có ưu tiên cao nhất: đọc đỉnh thường `O(1)`, thêm/lấy đỉnh `O(log n)`. Nhưng heap **không hỗ trợ hiệu quả mọi range query và predecessor theo khóa**; mảng heap chỉ bảo đảm quan hệ ưu tiên **cha–con**, không sắp toàn bộ phần tử.

Nếu cần **định vị entry theo ID** và **lấy công việc có deadline sớm nhất**, có thể cân nhắc **hash map + priority queue/heap**, kèm chính sách đồng bộ hai cấu trúc và xử lý xóa/cập nhật ưu tiên.

## 9. Bảng so sánh độ phức tạp theo mục tiêu

Đặt `n` là số khóa, `k` là số kết quả của truy vấn khoảng. Giả sử hash/equality và phép so sánh khóa mất `O(1)`; với hash map, `O(1)` biểu thị **kỳ vọng/trung bình trong điều kiện phân bố hash hợp lý**, không phải worst-case tuyệt đối.

| Thao tác | Hash map thông thường | Cây tìm kiếm cân bằng theo khóa | Mảng khóa sắp xếp |
| --- | --- | --- | --- |
| `get(key)` chính xác | Kỳ vọng `O(1)` | `O(log n)` | `O(log n)` để tìm vị trí |
| Chèn khóa mới | Kỳ vọng `O(1)` khấu hao | `O(log n)` | `O(n)` do dịch ô |
| Xóa khóa | Kỳ vọng `O(1)` | `O(log n)` | `O(n)` do dịch ô |
| Lấy min/max theo khóa | `O(n)` nếu quét | `O(log n)` tìm nút biên; có thể `O(1)` nếu lưu con trỏ biên hợp lệ | `O(1)` |
| Predecessor/successor | `O(n)` nếu quét | `O(log n)` | `O(log n)` |
| Lower/upper bound | `O(n)` nếu quét | `O(log n)` | `O(log n)` |
| Range theo khóa | `O(n+k log k)` nếu cần kết quả đã sắp | `O(log n+k)` | `O(log n+k)` |
| Xuất toàn bộ khóa đã sắp | `O(n log n)` | `O(n)` | `O(n)` |
| Rank/select | Thường `O(n)` trở lên nếu chưa có chỉ mục | `O(log n)` **nếu** có bổ sung subtree-size | Rank `O(log n)`, select `O(1)` |
| Bộ nhớ cấu trúc | `O(n)` khi giữ hệ số tải phù hợp | `O(n)` | `O(n)` |

**Điều kiện của bảng:** đây là mô hình **map theo khóa có thể so sánh**, không phải hash map có bổ sung sorted index. Với range query, chi phí sinh ra `k` kết quả không thể nhỏ hơn `\Omega(k)` chỉ riêng việc xuất chúng. Với mảng sắp xếp, bảng giả định có đủ quyền truy cập ngẫu nhiên và đang duy trì đúng bất biến sắp xếp. Với cây cân bằng, `O(log n+k)` giả định thuật toán range traversal có thể chuyển sang kế tiếp theo in-order mà không bắt đầu tìm kiếm từ gốc cho từng phần tử.

### 9.1. Khi `n` rất nhỏ, Big-O chưa quyết định tất cả

Với vài chục phần tử, quét tuyến tính một mảng hoặc hash map có thể nhanh hơn thao tác trên cây do **cache locality**, chi phí cấp phát node và hằng số triển khai. Lựa chọn dựa trên **tần suất truy vấn/cập nhật, kích thước dữ liệu, yêu cầu độ trễ và bộ nhớ**, không chỉ một ô Big-O.

## 10. Vì sao thêm “thứ tự chèn” vào hash map chưa đủ?

Một số map duy trì danh sách liên kết giữa các entry theo thứ tự chèn:

```text
Hash index:      key ─► entry cụ thể
Insertion list:  40 ⇄ 10 ⇄ 30 ⇄ 20
```

Cấu trúc này có thể:

- Tra khóa chính xác nhanh nhờ hash.
- Duyệt theo thứ tự chèn nhanh, mỗi entry một lần.
- Xóa entry khỏi danh sách thứ tự chèn khi đã có tham chiếu tới entry.

Nhưng **`40 ⇄ 10 ⇄ 30 ⇄ 20` không được sắp theo khóa**. Muốn tìm min, predecessor hay range theo khóa vẫn phải quét hoặc tạo thêm một **chỉ mục sắp xếp**.

Tương tự, một số hash table dùng **cây trong bucket** để chống va chạm dài. Cây đó chỉ tổ chức **các khóa cùng bucket**, không có nghĩa toàn bộ bucket được sắp theo khóa trong một cây tìm kiếm toàn cục. Trừ khi API hứa điều đó, **treeified bucket không tạo ra sorted map**.

## 11. Thay thế nào phù hợp khi cần thứ tự?

| Yêu cầu chủ yếu | Cấu trúc đáng cân nhắc | Lý do |
| --- | --- | --- |
| Tra cứu bằng khóa chính xác, nhiều lần | **Hash map** | Lookup kỳ vọng hằng số |
| Tra cứu và duyệt khóa theo thứ tự | **Balanced BST / ordered map** | Điều hướng theo comparator, `O(log n)` |
| Nhiều range query trên dữ liệu lớn lưu trữ | **B-tree / B+ tree index** | Khóa có thứ tự trong các trang/nút, thuận cho range scan |
| Dữ liệu tương đối tĩnh, nhiều truy vấn lower_bound | **Mảng khóa sắp xếp + binary search** | Truy vấn `O(log n)`, tuần tự bộ nhớ tốt |
| Chỉ cần công việc ưu tiên cao nhất | **Heap / priority queue** | Xem/lấy đỉnh hiệu quả, không cần toàn bộ thứ tự |
| Vừa tìm ID chính xác vừa cần range theo điểm | **Hash map + ordered secondary index** | Hai đường truy vấn độc lập, đánh đổi cập nhật và bộ nhớ |
| Cần thứ tự chèn hoặc LRU | **Ordered-by-insertion/access map** | Thứ tự phản ánh lịch sử, **không** phải khóa tăng dần |

### 11.1. Ordered map dựa trên cây cân bằng

Một **ordered map** đặt cặp khóa–giá trị trong cây tìm kiếm cân bằng, theo comparator xác định. Nó cung cấp các thao tác như `lower_bound`, `upper_bound`, `firstKey`, `lastKey`, `subMap` trong thư viện hỗ trợ.

Đánh đổi:

- `get/put/remove` thường **`O(log n)`**, thay vì kỳ vọng `O(1)` của hash map.
- Range query không phải bắt đầu quét toàn bộ `n` entry.
- Mỗi nút cây có tham chiếu và metadata cân bằng; yêu cầu comparator ổn định, nhất quán và **quan hệ thứ tự toàn phần** hoặc strict weak ordering tùy API.

Ví dụ các thư viện thường gặp: **Java `TreeMap`**, **C++ `std::map`**. Trong Python, **`dict` tích hợp không phải ordered map theo khóa**; có thể dùng sorted list kết hợp `bisect` trong thư viện chuẩn, hoặc một thư viện ordered index phù hợp khi bài toán cho phép.

### 11.2. B-tree và B+ tree cho range scan lớn

Với dữ liệu nằm trên ổ đĩa hoặc bộ nhớ phân trang, cây đa nhánh như **B-tree/B+ tree** giữ nhiều khóa trong mỗi node/page, giảm số lần truy cập trang so với một BST nhị phân đơn giản. B+ tree thường thuận lợi cho **quét khoảng** vì các khóa/record theo thứ tự trong lá và có thể nối các lá.

Trong mô hình I/O với kích thước block `B`, một range scan tốt có thể cần khoảng **`O(log_B n + k/B)` lần đọc block**, dưới giả thiết tổ chức khóa/lá và tính chất lưu trữ phù hợp. Đây là ước lượng I/O, **không phải** công thức thời gian CPU áp dụng tự động cho mọi database. Ngoài ra, truy vấn range theo trường không có index có thể vẫn quét toàn bảng.

### 11.3. Mảng sắp xếp và tính bất biến

Nếu các khóa hiếm khi thay đổi, lưu một mảng khóa sắp tăng rất đơn giản:

```text
keys = [10, 20, 30, 40, 60]
       ↑
    luôn duy trì keys[i] < keys[i+1]
```

Tìm bằng `bisect` là `O(log n)`, range scan là `O(log n+k)`. Nhưng **chèn vào vị trí giữa** cần dịch phần tử nên `O(n)`. Một tập khóa cập nhật liên tục cần cân nhắc ordered tree thay vì sorted list thuần.

## 12. Kết hợp hash map và chỉ mục thứ tự

Nhiều hệ thống cần **cả hai** loại truy vấn:

1. `get(id)`: xem hồ sơ theo ID.
2. `list_by_score(low, high)`: liệt kê hồ sơ có điểm trong một khoảng, theo điểm tăng.

Một cách tổ chức là:

```text
               ┌────────────────────────┐
id ────────────►│ Hash map id → record   │  (lookup chính xác)
               └────────────────────────┘
                            ▲
                            │ dùng id để lấy record
               ┌────────────────────────┐
score range ──►│ Ordered index (score,id)│  (range/sorted scan)
               └────────────────────────┘
```

Chỉ mục thứ tự cần lưu `(score, id)` thay vì chỉ `score` nếu nhiều hồ sơ cùng điểm. Tổ hợp này tạo **khóa chỉ mục phân biệt**, giúp không đánh mất những entry có giá trị xếp hạng trùng nhau. Comparator phải ổn định và quy định rõ cách xử lý `None`/chưa có điểm.

### 12.1. Bất biến của hai cấu trúc đi song song

- Mọi `id` có trong chỉ mục thứ tự đều có record tương ứng trong hash map.
- Mọi record đủ điều kiện lập chỉ mục phải xuất hiện **đúng một lần** dưới khóa thứ tự tương ứng.
- Khi điểm thay đổi, phải **xóa entry chỉ mục cũ** và **chèn entry mới**; không được chỉ cập nhật record trong hash map.
- Khi xóa hồ sơ, phải xóa cả chỉ mục.
- Khi nhiều tác nhân có thể cập nhật, hai thay đổi phải được thực hiện **nhất quán/atomic** theo yêu cầu, ví dụ dùng transaction.

Hash map không bỗng có range query nhanh vì nó có con trỏ tới ordered index. **Chính chỉ mục thứ tự** cung cấp khả năng đó, đổi lại thường thêm **`O(n)` bộ nhớ** và phí duy trì `O(log n)` mỗi cập nhật nếu chỉ mục dùng cây cân bằng.

## 13. Ví dụ Python: hash map kết hợp danh sách khóa sắp xếp

Để thấy rõ đánh đổi, ta cài một **mô hình học thuật** chỉ nhận **khóa `int`**:

- `_values`: Python `dict`, phục vụ tra cứu chính xác.
- `_keys`: Python `list` chứa khóa tăng dần, phục vụ truy vấn thứ tự.

**Lưu ý:** đây là chỉ mục phụ **bằng mảng sắp xếp**, không phải cây cân bằng. Vì vậy, chèn/xóa khóa mới có thể **`O(n)`**, dù `get`, `lower_bound`, `range` rất tiện. Mục đích là phơi bày bất biến và sự đánh đổi mà không cần cài AVL/red-black tree từ đầu.

```python
from bisect import bisect_left, bisect_right


class IndexedMap:
    def __init__(self):
        self._values = {}
        self._keys = []

    @staticmethod
    def _require_int(key):
        if type(key) is not int:
            raise TypeError("Ví dụ chỉ nhận khóa int")

    def __len__(self):
        return len(self._values)

    def lookup(self, key):
        self._require_int(key)
        if key in self._values:
            return (True, self._values[key])
        return (False, None)

    def put(self, key, value):
        self._require_int(key)
        if key in self._values:
            self._values[key] = value
            return False  # Cập nhật, không thêm khóa

        pos = bisect_left(self._keys, key)
        self._keys.insert(pos, key)
        self._values[key] = value
        return True       # Có thêm một khóa mới

    def delete(self, key):
        self._require_int(key)
        if key not in self._values:
            return (False, None)

        value = self._values[key]
        pos = bisect_left(self._keys, key)
        assert pos < len(self._keys) and self._keys[pos] == key
        self._keys.pop(pos)
        del self._values[key]
        return (True, value)

    def min_key(self):
        return self._keys[0] if self._keys else None

    def max_key(self):
        return self._keys[-1] if self._keys else None

    def lower_bound(self, query):
        self._require_int(query)
        pos = bisect_left(self._keys, query)
        return self._keys[pos] if pos < len(self._keys) else None

    def predecessor(self, query):
        self._require_int(query)
        pos = bisect_left(self._keys, query)
        return self._keys[pos - 1] if pos > 0 else None

    def successor(self, query):
        self._require_int(query)
        pos = bisect_right(self._keys, query)
        return self._keys[pos] if pos < len(self._keys) else None

    def rank(self, query):
        self._require_int(query)
        return bisect_left(self._keys, query)

    def select(self, index):
        if type(index) is not int:
            raise TypeError("index phải là int")
        if index < 0 or index >= len(self._keys):
            raise IndexError("index ngoài tập khóa")
        return self._keys[index]

    def range_items(self, low, high):
        self._require_int(low)
        self._require_int(high)
        if low > high:
            return []
        start = bisect_left(self._keys, low)
        stop = bisect_right(self._keys, high)
        return [(k, self._values[k]) for k in self._keys[start:stop]]

    def validate(self):
        assert len(self._keys) == len(self._values)
        assert all(
            self._keys[i - 1] < self._keys[i]
            for i in range(1, len(self._keys))
        )
        assert set(self._keys) == set(self._values)
        return True
```

### 13.1. Thử đủ tra cứu chính xác, cập nhật, xóa và truy vấn thứ tự

```python
index = IndexedMap()

assert index.put(40, "D")
assert index.put(10, None)  # None là value hợp lệ
assert index.put(30, 0)     # 0 là value hợp lệ
assert index.put(20, "B")
assert index.validate()

assert index.lookup(10) == (True, None)
assert index.lookup(99) == (False, None)
assert index.min_key() == 10
assert index.max_key() == 40
assert index.lower_bound(25) == 30
assert index.predecessor(30) == 20
assert index.successor(30) == 40
assert index.rank(30) == 2
assert index.select(2) == 30
assert index.range_items(15, 35) == [(20, "B"), (30, 0)]

assert not index.put(30, 99)   # Chỉ đổi value
assert index.lookup(30) == (True, 99)
assert len(index) == 4

assert index.delete(10) == (True, None)
assert index.delete(10) == (False, None)
assert index.min_key() == 20
assert index.validate()
```

Trong cài đặt này, `min_key()` và `max_key()` trả `None` khi rỗng; điều đó không mơ hồ vì khóa bị giới hạn là số nguyên `int`, không có khóa `None`. `lookup()` và `delete()` dùng cờ `found` để **không nhầm khóa thiếu với giá trị `None` hợp lệ**.

### 13.2. Độ phức tạp của mô hình

| Phương thức | Thời gian |
| --- | --- |
| `lookup` | Kỳ vọng `O(1)` từ hash map |
| `put` cập nhật khóa cũ | Kỳ vọng `O(1)` |
| `put` khóa mới | `O(log n)` tìm vị trí + **`O(n)` dời phần tử** = `O(n)` |
| `delete` khóa có mặt | `O(log n)` tìm vị trí + **`O(n)` dời phần tử** = `O(n)` |
| `min_key`, `max_key`, `select(i)` | `O(1)` |
| `lower_bound`, `predecessor`, `successor`, `rank` | `O(log n)` |
| `range_items` với `k` kết quả | `O(log n+k)` |
| `validate` | `O(n)` kỳ vọng để so sánh các tập, không gọi ở đường chạy nóng |
| Bộ nhớ | **`O(n)`** cho dict + danh sách khóa |

**Giới hạn về ngoại lệ và đồng thời:** ví dụ phục vụ học thuật trong môi trường tuần tự, chưa bảo đảm *failure atomicity* nếu cấp phát bộ nhớ thất bại giữa các bước cập nhật hai cấu trúc. Trong ứng dụng thực, cần cơ chế khôi phục/transaction, khóa hoặc cấu trúc chỉ mục được thiết kế để cập nhật nhất quán. Đừng diễn giải ví dụ là một ordered map production-ready.

### 13.3. Khi nào thay list bằng cây cân bằng?

Nếu `n` lớn và **chèn/xóa liên tục**, thời gian dời `O(n)` của `_keys` có thể trở thành nút thắt. Thay `_keys` bằng một **ordered tree** sẽ đưa cập nhật chỉ mục về `O(log n)`, đồng thời hỗ trợ `lower_bound` và duyệt khoảng với `O(log n+k)`. Nếu cần `rank/select` logarit, tree cần thêm metadata kích thước cây con như đã nêu.

## 14. Trường hợp cần thứ tự theo giá trị thay vì theo khóa

Trong thực tế, “thứ tự” thường không phải thứ tự của ID:

```text
id → score
101 → 80
102 → 95
103 → 80
```

Một chỉ mục sắp theo ID giúp tìm `id` nhỏ nhất, **không** giúp lấy các học viên đạt điểm `80..90` nhanh. Muốn truy vấn theo điểm, chỉ mục nên có dạng:

```text
(score, id) → tham chiếu tới record

(80,101)
(80,103)
(95,102)
```

Thêm `id` vào khóa chỉ mục giúp phân biệt các record có **điểm bằng nhau**. Sau đó, range theo điểm có thể dùng khoảng khóa tổng hợp hoặc comparator phù hợp.

Các hệ thống hỗ trợ truy vấn theo nhiều cột (điểm, thời gian, tên, trạng thái) có thể cần **nhiều chỉ mục**, mỗi chỉ mục được tổ chức theo thứ tự riêng. Giá phải trả là **bộ nhớ và chi phí cập nhật**, không thể có mọi truy vấn tốt mà không có đánh đổi.

### 14.1. `None`, NaN và comparator

Nếu điểm có thể chưa được chấm (`None`) hoặc chứa `NaN`, cần quy định cách lập chỉ mục:

- Bỏ record chưa chấm khỏi index điểm, hoặc đặt chúng vào một nhóm riêng theo chính sách.
- Không áp phép so sánh số trực tiếp cho `None` với số nguyên/float trong Python.
- Với số thực, `NaN` không tuân theo phép so sánh thứ tự thông thường; trước khi dùng ordered index phải có chính sách **chuẩn hóa hoặc tổng thứ tự** rõ ràng.

**Bất biến comparator** quan trọng không kém bất biến hash/equality: thứ tự phải ổn định, nhất quán, và không thay đổi ngầm sau khi phần tử đã nằm trong chỉ mục.

## 15. Một trường hợp khác: ưu tiên, deadline và truy vấn “sắp tới”

Giả sử cần quản lý tác vụ:

- Tìm tác vụ theo ID: `get(taskId)`.
- Lấy tác vụ có **deadline sớm nhất**: `min(deadline)`.
- Liệt kê các tác vụ có deadline từ hôm nay đến cuối tuần: **range theo deadline**.

Hash map `taskId → task` chỉ tối ưu tra ID. **Heap theo deadline** phù hợp khi chủ yếu cần lấy deadline sớm nhất; **ordered map/tree theo `(deadline, taskId)`** phù hợp hơn khi cần **liệt kê cả một khoảng deadline** và xóa/sửa theo thứ tự.

Khi kết hợp nhiều cấu trúc, cần cập nhật các bất biến:

```text
Thêm task    → thêm vào hash map và index deadline
Sửa deadline → xóa khóa deadline cũ, thêm khóa mới
Xóa task     → xóa khỏi cả hai index
```

Nếu thay đổi deadline trong record mà không sửa index phụ, các truy vấn min/range có thể trả dữ liệu **sai dù phép `get(taskId)` vẫn đúng**. Đó là một lỗi **không nhất quán giữa các cấu trúc dữ liệu**.

## 16. Độ phức tạp khấu hao và sai lầm về “bảng băm nhanh”

Đôi khi ta nghe câu: “Hash table `O(1)`, còn cây `O(log n)`, vậy hash table luôn nhanh hơn.” Cách suy luận này thiếu ít nhất bốn điều kiện:

1. **Loại truy vấn:** `O(1)` của hash map nói về **tra cứu bằng khóa chính xác**, không phải `lower_bound/range/min`.
2. **Giả thiết phân bố hash:** va chạm xấu có thể làm lookup của hash map thành `O(n)`; resize cũng làm một lần chèn tốn nhiều công.
3. **Chi phí khóa:** hash chuỗi dài, so sánh khóa hoặc tính comparator đều có chi phí theo kích thước dữ liệu; Big-O của cấu trúc thường giả định các phép đó hằng số.
4. **Workload:** hệ thống có nhiều truy vấn khoảng, duyệt có thứ tự hay cập nhật liên tục có đánh đổi khác hệ thống chỉ đọc theo ID.

Tăng số bucket và giảm load factor có thể cải thiện **tra cứu chính xác** bằng cách giảm va chạm, nhưng **không tự tạo thứ tự**. Khi toàn bộ bucket đã rất ngắn, range query vẫn phải kiểm tra nhiều khóa nếu không có ordered index.

## 17. Các lỗi thiết kế thường gặp

1. **Duyệt hash map rồi coi entry đầu tiên là khóa nhỏ nhất.** Thứ tự lặp không nhất thiết là thứ tự khóa.
2. **Nhầm thứ tự chèn với thứ tự theo khóa.** `40,10,30` được chèn theo thứ tự ấy không thành `10,30,40`.
3. **Tính `hash(q)` rồi tìm bucket kế tiếp để lấy successor.** Chỉ số bucket không có quan hệ bảo đảm với `q+1` hoặc khóa lớn hơn gần nhất.
4. **Cho rằng tăng số bucket sẽ làm range query nhanh.** Tăng bucket giảm va chạm, nhưng không cung cấp khả năng bỏ qua vùng khóa ngoài khoảng.
5. **Mỗi range query lại gọi `sorted(map)` rồi nói thời gian `O(log n+k)`.** Phải tính cả `O(n log n)` dựng danh sách khóa sắp xếp ở mỗi lần gọi.
6. **Sử dụng `OrderedDict`/map theo thứ tự chèn như sorted map.** Ordered-by-insertion không đồng nghĩa ordered-by-key.
7. **Giả định heap có thứ tự toàn cục.** Heap chỉ bảo đảm quan hệ ưu tiên cha–con, không hỗ trợ mọi phép predecessor/range hiệu quả.
8. **Dùng BST không cân bằng rồi hứa `O(log n)` worst-case.** Một BST lệch có thể cao `O(n)`.
9. **Nghĩ cây tìm kiếm cân bằng tự có rank/select `O(log n)`.** Cần augmentation như subtree-size nếu muốn bảo đảm này.
10. **Chỉ mục phụ sắp theo ID nhưng truy vấn theo score.** Chỉ mục phải được tổ chức theo **trường cần lọc/sắp xếp**.
11. **Quên cập nhật chỉ mục phụ khi sửa/xóa entry.** Hai đường truy vấn có thể mâu thuẫn.
12. **Không quy định comparator cho giá trị đặc biệt hoặc khóa hỗn hợp.** `None`, `NaN`, collation và quy tắc chuỗi có thể gây lỗi hoặc thứ tự không mong đợi.
13. **Quên tính chi phí trả `k` kết quả.** Không cấu trúc nào có thể liệt kê `k` entry trong ít hơn `\Omega(k)` bước xuất cơ bản.
14. **Coi Big-O là toàn bộ hiệu năng.** Chi phí RAM, bộ nhớ phụ, độ cục bộ cache, số lượng cập nhật và ổn định độ trễ đều quan trọng.

## 18. Kiểm thử tính đúng đắn của truy vấn thứ tự

Không chỉ kiểm tra `get(id)`. Hãy thử **min/max, lower_bound, range**, cả khi khóa không tồn tại và khi cập nhật/xóa:

| Trạng thái/đầu vào | Truy vấn | Kỳ vọng |
| --- | --- | --- |
| Map rỗng | `min_key()` | Không có kết quả; trả kiểu `Option` hoặc báo lỗi theo contract |
| `{30,10,20}` | Min/max | `10` / `30` dù thứ tự chèn khác |
| `{10,20,30}` | `lower_bound(20)` | `20` |
| `{10,20,30}` | `successor(20)` | `30` |
| `{10,20,30}` | `predecessor(10)` | Không có |
| `{10,20,30}` | Range `[11,29]` | Chỉ `20` |
| `{10,20,30}` | Range `[21,29]` | Rỗng |
| `{10,20,30}` | Range `[30,20]` | Rỗng hoặc lỗi input theo contract |
| Có khóa `10 → None` | `lookup(10)` | `Present(None)`, không phải Missing |
| Cập nhật giá trị của `20` | Kiểm tra khóa đã sắp | Thứ tự khóa không đổi |
| Xóa khóa nhỏ nhất `10` | Min mới | `20` |
| Xóa khóa giữa | Range tiếp theo | Không còn khóa đã xóa |

### 18.1. Đối chiếu với oracle đã sắp

Đoạn mã sau kiểm thử `IndexedMap` ở mục 13 với Python `dict` làm oracle:

```python
idx = IndexedMap()
oracle = {}

for key, value in [(40, "D"), (10, None), (30, 0), (20, "B")]:
    idx.put(key, value)
    oracle[key] = value

assert idx.validate()
assert idx.min_key() == min(oracle)
assert idx.max_key() == max(oracle)
assert idx.range_items(15, 35) == [
    (k, oracle[k]) for k in sorted(oracle) if 15 <= k <= 35
]

idx.put(30, 99)
oracle[30] = 99
assert idx.lookup(30) == (True, oracle[30])

idx.delete(10)
del oracle[10]
assert idx.validate()
assert idx.min_key() == min(oracle)
assert idx.range_items(0, 100) == [
    (k, oracle[k]) for k in sorted(oracle)
]
```

Đoạn kiểm thử cố ý gọi `sorted(oracle)` vì oracle chỉ dùng để **xác minh**, không phải để bảo đảm hiệu năng production. Với bộ kiểm thử lớn, có thể sinh ngẫu nhiên các thao tác chèn/xóa/cập nhật rồi so sánh range/rank/select với oracle đã sắp, đồng thời kiểm tra bất biến chỉ mục sau mỗi thao tác.

## 19. Bài tập tự luyện có gợi ý

**Bài 1.** Với `m=7`, `bucket(k)=k%7`, hãy tính bucket của `10,20,30,40,50`. Thứ tự duyệt bucket từ `0` đến `6` có giống thứ tự khóa tăng dần không?

*Gợi ý:* Vị trí lần lượt là `3,6,2,5,1`. Duyệt bucket không thể tạo ra `10,20,30,40,50`.

**Bài 2.** Một `dict` Python được chèn khóa theo `[30,10,20]`. Vì sao `next(iter(d))` không phải cách đáng tin cậy để lấy khóa nhỏ nhất? Hãy viết phép đúng.

*Gợi ý:* Thứ tự lặp phản ánh thứ tự chèn. `min(d)` cho khóa nhỏ nhất, nhưng thường cần `O(n)`.

**Bài 3.** Với `K={10,20,30,50}`, hãy tìm `predecessor(30)`, `successor(30)`, `lower_bound(31)`, `upper_bound(20)` và `rank(30)` theo quy ước đếm từ 0.

*Gợi ý:* Các kết quả lần lượt là `20,50,50,30,2`.

**Bài 4.** Một hash map có `10^6` khóa, query `[100,101]` không chứa khóa nào. Vì sao việc khoảng rỗng không giúp hash map thuần bỏ qua phần lớn khóa?

*Gợi ý:* Bucket không có thông tin về thứ tự. Muốn chứng minh không có khóa trong khoảng, cách tổng quát phải kiểm tra các khóa đang lưu; một ordered index có thể đi tới ranh giới rồi kết luận nhanh.

**Bài 5.** Hãy so sánh hai chiến lược cho `1000` range query trên một map ít thay đổi: (a) mỗi lần quét và lọc; (b) sắp xếp khóa **một lần** rồi dùng `bisect`.

*Gợi ý:* (a) khoảng `O(1000n)` nếu bỏ chi phí sắp kết quả; (b) `O(n log n + 1000 log n + K)` nếu `K` là tổng số kết quả trả về. Khi có cập nhật, phải tính thêm phí duy trì chỉ mục.

**Bài 6.** Một hệ thống vừa tra hồ sơ theo `id` vừa cần tìm khoảng `score`. Vì sao sorted index chỉ theo `id` không giải quyết được range theo `score`?

*Gợi ý:* Comparator của chỉ mục phải dựa trên trường được dùng trong điều kiện khoảng. Dùng `(score,id)` nếu có nhiều hồ sơ cùng điểm.

**Bài 7.** `TreeMap` hoặc một balanced BST hỗ trợ `rank/select` `O(log n)` chỉ nhờ cân bằng hay cần thêm thông tin?

*Gợi ý:* Cần metadata như kích thước cây con để biết bao nhiêu khóa nằm trước một nút.

**Bài 8.** Khi nào nên dùng heap thay vì ordered map? Cho một ví dụ heap không đủ cho truy vấn cần thiết.

*Gợi ý:* Heap hợp khi chỉ cần ưu tiên cao nhất/thấp nhất. Truy vấn **mọi deadline trong khoảng** hoặc **predecessor của một deadline** không được giải quyết hiệu quả chỉ bởi heap.

**Bài 9.** Hãy tính thời gian của `range_items(low,high)` trong lớp `IndexedMap` và của `put` thêm khóa mới. Vì sao hai chi phí khác nhau dù lớp có hash map?

*Gợi ý:* Range `O(log n+k)` nhờ list khóa đã sắp; thêm mới `O(n)` do phải dời phần tử trong list, trong khi dict vẫn có lookup kỳ vọng hằng số.

**Bài 10.** Chỉ mục phụ lưu `(score,id)` và một học viên đổi điểm từ `70` sang `90`. Nêu các bước cập nhật cần thiết và lỗi sẽ xảy ra nếu chỉ sửa record trong hash map.

*Gợi ý:* Xóa entry `(70,id)` khỏi ordered index, cập nhật record rồi chèn `(90,id)` (trong transaction hoặc cơ chế nhất quán thích hợp). Nếu bỏ cập nhật index, truy vấn range theo điểm sẽ sai.

## 20. Ghi nhớ trọng tâm

- **Hash map thông thường được tổ chức để tìm khóa bằng equality**, không chứa bất biến thứ tự toàn cục giữa các bucket hoặc các nút va chạm.
- **Thứ tự vật lý bucket**, **thứ tự chèn**, **thứ tự truy cập** và **thứ tự theo khóa** là những khái niệm khác nhau. Có thứ tự chèn **không đồng nghĩa** có sorted map.
- Không có ordered index, **min/max, predecessor, successor, lower_bound, rank** thường phải quét **`O(n)`** khóa.
- **Range query** trên hash map cần kiểm tra toàn bộ `n` khóa; nếu cần kết quả đã sắp, thường thêm `O(k log k)` để sắp `k` kết quả.
- **Balanced BST/ordered map** dùng bất biến thứ tự để `lower_bound` `O(log n)` và range `O(log n+k)`; sorted array cũng giúp đọc nhanh nhưng chèn/xóa có thể `O(n)`.
- **Heap** hợp cho ưu tiên đỉnh nhưng không phải thay thế trực tiếp của ordered map khi cần range hoặc predecessor. **B-tree/B+ tree** thường thích hợp với dữ liệu theo trang và range scan lớn.
- **Hash map + secondary ordered index** có thể phục vụ cả lookup chính xác và range query, nhưng làm tăng bộ nhớ/phí cập nhật và đòi hỏi bất biến nhất quán giữa hai cấu trúc.
- Không có cấu trúc “nhanh nhất” cho mọi truy vấn. Cần chọn theo **thao tác cần hỗ trợ, tần suất truy vấn và cập nhật, giới hạn bộ nhớ, độ trễ và quy tắc so sánh khóa**.

Trước khi quyết định dùng bảng băm, hãy hỏi: **“Mình chỉ cần biết một khóa có tồn tại, hay còn cần biết khóa nào đứng trước/sau và các khóa nằm trong một khoảng?”** Nếu câu trả lời có **min/max, range, rank, predecessor hoặc sorted traversal**, hãy cân nhắc ordered index, balanced tree hay một cấu trúc kết hợp ngay từ khi thiết kế, thay vì kỳ vọng hash tự duy trì thứ tự.
