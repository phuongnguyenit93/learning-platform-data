# Truy vấn khoảng trên B+-tree

Một hệ thống quản lý đơn hàng thường cần lấy tất cả đơn được tạo trong một khoảng thời gian; một chỉ mục giá cần trả các sản phẩm có giá từ 100.000 đến 300.000 đồng; một cơ sở dữ liệu cần tìm mọi bản ghi có khóa nằm giữa hai giá trị. Những truy vấn này không chỉ hỏi “khóa x có tồn tại không?” mà hỏi **tất cả khóa trong một đoạn có thứ tự**. Với **B+-tree**, ta có thể tìm vị trí bắt đầu bằng cách đi từ gốc xuống một lá, rồi quét tuần tự các lá liên kết cho tới khi vượt cận trên.

B+-tree phù hợp với truy vấn khoảng vì dữ liệu được lưu có thứ tự ở các nút lá, các nút trong giữ khóa phân cách để định hướng tìm kiếm, và các lá thường được nối thành một danh sách liên kết. Sau khi tìm được lá đầu tiên có thể chứa cận dưới, việc lấy các bản ghi kế tiếp không cần quay lại gốc cho từng khóa. Đối với chỉ mục lưu trên đĩa, cách quét tuần tự các trang lá còn tận dụng locality và giảm số lần I/O ngẫu nhiên.

Bài thuộc chương **Cây nhiều nhánh** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào cách định vị cận dưới, quét qua các lá, xử lý biên và khóa trùng, đồng thời phân biệt chi phí CPU với số lần đọc trang.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả cấu trúc B+-tree và vai trò khác nhau của nút trong, nút lá và liên kết giữa các lá.
2. Giải thích vì sao truy vấn khoảng gồm hai pha: **tìm lá bắt đầu** và **quét tuần tự các lá**.
3. Phân biệt cận dưới (lower bound), cận trên (upper bound), khoảng đóng, khoảng mở và khoảng nửa mở.
4. Dùng khóa phân cách trong nút trong để định tuyến tới đúng cây con.
5. Mô phỏng truy vấn khoảng bằng một ví dụ có nhiều trang lá.
6. Phân tích độ phức tạp CPU O(log n + k) và I/O theo số mức cây cùng số trang lá được quét.
7. Xử lý khóa trùng bằng quy tắc định danh hoặc composite key để bảo đảm ranh giới không bỏ sót bản ghi.
8. Hiểu cách truy vấn khoảng hoạt động trên chỉ mục nhiều cột và quy tắc tiền tố trái.
9. Nhận diện ảnh hưởng của cập nhật đồng thời, snapshot và con trỏ lá trong quá trình quét.
10. Chọn B+-tree khi ứng dụng cần truy vấn theo thứ tự hoặc quét một đoạn khóa.

## 2. B+-tree lưu dữ liệu như thế nào?

### 2.1. Nút trong định tuyến, lá giữ bản ghi

B+-tree là cây tìm kiếm nhiều nhánh có thứ tự. Một cách tổ chức phổ biến:

- **Nút trong (internal node):** lưu các khóa phân cách (separator keys) và con trỏ tới các cây con. Nó giúp quyết định phải đi xuống nhánh nào.
- **Nút lá (leaf):** lưu các khóa dữ liệu theo thứ tự và giá trị hoặc con trỏ tới bản ghi tương ứng.
- **Các lá cùng độ sâu:** mọi đường từ gốc xuống lá có cùng số mức, nhờ đó cây có chiều cao cân bằng.
- **Liên kết lá:** các nút lá được nối theo thứ tự khóa, thường có con trỏ sang lá kế tiếp; một số triển khai còn có con trỏ ngược về lá trước.

Một ví dụ đơn giản:

~~~text
                    [20 | 40]
                   /    |    \
                  /     |     \
                 v      v      v
             [5,10,15] [20,25,30,35] [40,45,50,60]
                 |          |             |
                 +--------->+-------------+
                    next-leaf links
~~~

Trong sơ đồ, nút gốc giữ các khóa phân cách 20 và 40. Các bản ghi nằm trong lá. Liên kết ngang cho phép đi từ lá thứ nhất sang lá kế tiếp mà không cần quay lại gốc.

### 2.2. Khóa phân cách và quy ước định tuyến

Để các ví dụ nhất quán, bài này dùng quy ước:

> Mỗi khóa phân cách trong nút trong là khóa nhỏ nhất của cây con nằm ngay bên phải nó.

Với gốc có separator [20, 40]:

- Con thứ nhất chứa khóa nhỏ hơn 20.
- Con thứ hai chứa khóa từ 20 đến nhỏ hơn 40.
- Con thứ ba chứa khóa từ 40 trở lên.

Khi tìm khóa x, ta chọn con theo số separator **nhỏ hơn hoặc bằng x**. Vì vậy nếu x = 20, phải đi sang con bên phải separator 20 để tới lá bắt đầu bằng 20. Một cách cài đặt là dùng phép tìm vị trí tương đương **upper_bound** trên mảng separator.

Một số triển khai B+-tree dùng quy ước separator khác, chẳng hạn khóa lớn nhất của con bên trái. Khi đó phép so sánh và cách chọn con cũng thay đổi. Điều quan trọng là **định nghĩa separator và quy tắc định tuyến phải khớp nhau**.

### 2.3. Vì sao các lá được nối với nhau?

Giả sử một lá chứa các khóa [5, 10, 15], lá tiếp theo chứa [20, 25, 30, 35]. Khi đã đọc xong lá đầu, bản ghi kế tiếp trong thứ tự toàn cục nằm ở đầu lá thứ hai.

Nếu không có liên kết lá, thuật toán vẫn có thể tìm lá kế tiếp bằng cách quay ngược lên các nút cha rồi đi xuống nhánh tiếp theo. Nhưng thao tác đó phức tạp hơn và có thể cần nhiều bước điều hướng. Con trỏ next-leaf giúp quét khoảng thành chuỗi truy cập tuần tự.

Liên kết lá **không thay thế** các nút trong. Ta vẫn cần đi từ gốc xuống để định vị điểm bắt đầu; sau đó mới dùng liên kết lá để tiếp tục quét.

## 3. Truy vấn khoảng và các kiểu cận

Một truy vấn khoảng có hai đầu mút:

- L: cận dưới.
- U: cận trên.

Tập kết quả phụ thuộc việc hai đầu mút có được bao gồm hay không.

| Ký hiệu | Điều kiện lấy khóa k | Tên thường dùng |
| --- | --- | --- |
| [L, U] | L ≤ k ≤ U | Khoảng đóng |
| (L, U) | L < k < U | Khoảng mở |
| [L, U) | L ≤ k < U | Nửa mở, lấy cận dưới |
| (L, U] | L < k ≤ U | Nửa mở, lấy cận trên |

Ví dụ với các khóa [10, 20, 30, 40, 50]:

- [20, 40] trả 20, 30, 40.
- (20, 40) trả 30.
- [20, 40) trả 20, 30.
- (20, 40] trả 30, 40.

Trong API, nên biểu diễn rõ hai cờ include_low và include_high, hoặc dùng tên hàm riêng. Đừng chỉ đặt tên range mà không xác định tính bao gồm của hai đầu mút.

### 3.1. Cận dưới là vị trí bắt đầu, không nhất thiết là khóa tồn tại

Nếu L = 18 nhưng lá có các khóa 5, 10, 15, vị trí lower bound trong lá là ngay sau 15. Bản ghi đầu tiên thỏa điều kiện có thể nằm ở **lá kế tiếp**.

Vì thế, thuật toán phải:

1. Tìm lá có thể chứa lower bound.
2. Tìm vị trí đầu tiên thỏa L trong lá ấy.
3. Nếu đã hết lá mà chưa có bản ghi phù hợp, chuyển sang lá kế tiếp.
4. Tiếp tục cho đến khi vượt U.

Không được giả định cận dưới luôn là khóa tồn tại.

### 3.2. Trường hợp khoảng rỗng

Nếu L > U, khoảng không có phần tử nào theo thứ tự toàn phần và hàm có thể trả danh sách rỗng ngay, không cần truy cập cây.

Nếu L = U:

- Khoảng [L, L] chỉ có thể trả bản ghi có khóa đúng L.
- (L, L), [L, L) và (L, L] đều rỗng vì ít nhất một cận loại trừ giá trị bằng L.

Với khóa có kiểu đặc biệt như số thực NaN hoặc comparator không tạo thứ tự toàn phần, cần chuẩn hóa/loại bỏ trước; không thể áp dụng trực tiếp các phép so sánh khoảng thông thường.

## 4. Thuật toán truy vấn khoảng: hai pha

### 4.1. Pha 1 — Đi từ gốc tới lá bắt đầu

Ta định vị lá có thể chứa khóa đầu tiên không nhỏ hơn L:

- Ở mỗi nút trong, tìm separator phù hợp và chọn con.
- Lặp cho tới khi gặp nút lá.
- Trong lá, tìm vị trí lower bound bằng tìm kiếm nhị phân.

Nếu truy vấn dùng cận dưới mở (L, ...), cần lấy vị trí đầu tiên **lớn hơn L** thay vì lớn hơn hoặc bằng L.

### 4.2. Pha 2 — Quét lá theo thứ tự

Từ vị trí bắt đầu:

- Đọc các bản ghi còn lại trong lá hiện tại theo thứ tự tăng.
- Khi hết lá, đi theo con trỏ next-leaf.
- Bắt đầu từ phần tử đầu của lá kế tiếp.
- Dừng ngay khi khóa đầu tiên vi phạm cận trên.
- Nếu không có khóa vượt cận trên, tiếp tục đến hết chuỗi lá.

### 4.3. Giả mã

~~~text
RANGE_QUERY(root, L, U, include_low, include_high):
    nếu root rỗng hoặc L > U:
        trả danh sách rỗng

    leaf = FIND_LEAF_FOR_LOWER_BOUND(root, L)

    nếu include_low:
        i = LOWER_BOUND(leaf.keys, L)  # vị trí đầu tiên key >= L
    ngược lại:
        i = UPPER_BOUND(leaf.keys, L)  # vị trí đầu tiên key > L

    result = []

    trong khi leaf tồn tại:
        trong khi i < số khóa trong leaf:
            k = leaf.keys[i]

            nếu include_high và k > U:
                trả result

            nếu không include_high và k >= U:
                trả result

            thêm bản ghi tại i vào result
            i = i + 1

        leaf = leaf.next
        i = 0

    trả result
~~~

Thuật toán không tìm từng khóa bằng cách quay lại gốc. Nó chỉ định vị một lần, sau đó đi qua các lá liên tiếp.

### 4.4. Vì sao dừng khi gặp khóa vượt cận trên?

Các khóa trong mỗi lá được sắp tăng dần; các lá cũng nối theo thứ tự toàn cục. Khi gặp khóa k > U trong khoảng đóng hoặc k ≥ U trong khoảng mở cận trên, mọi khóa phía sau đều không nhỏ hơn k. Do đó, không còn bản ghi nào có thể thuộc khoảng truy vấn. Dừng sớm là an toàn.

## 5. Ví dụ truy vấn từng bước

Xét B+-tree có ba lá:

~~~text
                    [20 | 40]
                   /    |    \
                  v     v     v
             [5,10,15] [20,25,30,35] [40,45,50,60]
                  |          |             |
                  +--------->+-------------+
~~~

Thực hiện truy vấn khoảng đóng [18, 47].

### 5.1. Tìm lá bắt đầu

- Từ gốc [20, 40], vì 18 < 20 nên đi con thứ nhất.
- Lá đầu tiên là [5, 10, 15].
- Tìm lower bound của 18 trong lá: vị trí chèn nằm sau 15, tức chỉ số 3.
- Lá đã hết phần tử từ vị trí đó, nên đi theo next-leaf tới lá thứ hai.

### 5.2. Quét các lá

| Lá | Các khóa xét | Quyết định |
| --- | --- | --- |
| [5, 10, 15] | Không còn khóa từ vị trí lower bound | Sang lá kế |
| [20, 25, 30, 35] | 20, 25, 30, 35 | Lấy tất cả |
| [40, 45, 50, 60] | 40, 45 | Lấy; dừng khi gặp 50 > 47 |

Kết quả:

~~~text
[20, 25, 30, 35, 40, 45]
~~~

Ta không cần tìm lại 20, 25, 30, 35, 40, 45 từ gốc. Chỉ một lần đi xuống cây và một lần quét liên kết lá là đủ.

### 5.3. Thay đổi tính bao gồm

Với cùng dữ liệu:

| Truy vấn | Kết quả |
| --- | --- |
| [20, 40] | 20, 25, 30, 35, 40 |
| (20, 40] | 25, 30, 35, 40 |
| [20, 40) | 20, 25, 30, 35 |
| (20, 40) | 25, 30, 35 |
| [18, 20] | 20 |
| (18, 20) | Không có |

Việc thay đổi cận mở/đóng chủ yếu ảnh hưởng vị trí bắt đầu trong lá và điều kiện dừng ở cận trên; cấu trúc hai pha vẫn giữ nguyên.

## 6. Cài đặt minh họa trong Python

Cài đặt B+-tree hoàn chỉnh có split, merge, redistribution, parent pointer và quản lý trang khá dài. Đoạn mã dưới đây tập trung vào **cơ chế range scan**, giả định cây đã được xây đúng và các lá được liên kết chính xác.

### 6.1. Cấu trúc nút tối giản

~~~python
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass


@dataclass
class Leaf:
    keys: list[int]
    values: list[str]
    next: Leaf | None = None


@dataclass
class Internal:
    # Mỗi separator là khóa nhỏ nhất của child bên phải nó.
    separators: list[int]
    children: list[Internal | Leaf]
~~~

Các giả định của ví dụ:

- Khóa là số nguyên và duy nhất.
- Mỗi lá có các khóa tăng nghiêm ngặt.
- Các lá không chồng lấn khoảng khóa và cùng độ sâu.
- Separator bằng khóa nhỏ nhất của con bên phải.
- children có số phần tử bằng len(separators) + 1.
- Liên kết next đi theo thứ tự khóa tăng dần.

### 6.2. Tìm lá chứa lower bound

~~~python
def find_leaf(root: Internal | Leaf, target: int) -> Leaf:
    node = root

    while isinstance(node, Internal):
        # Separator bằng target thuộc về child bên phải.
        child_index = bisect_right(node.separators, target)
        node = node.children[child_index]

    return node
~~~

Với quy ước separator là khóa nhỏ nhất của con bên phải, bisect_right giúp khóa bằng separator đi sang con phải. Nếu hệ thống dùng quy ước separator khác, phải thay phép định tuyến tương ứng.

### 6.3. Quét khoảng đóng/mở

~~~python
def range_query(
    root: Internal | Leaf | None,
    low: int,
    high: int,
    *,
    include_low: bool = True,
    include_high: bool = True,
) -> list[tuple[int, str]]:
    if root is None or low > high:
        return []

    leaf = find_leaf(root, low)

    if include_low:
        index = bisect_left(leaf.keys, low)
    else:
        index = bisect_right(leaf.keys, low)

    result = []

    while leaf is not None:
        while index < len(leaf.keys):
            key = leaf.keys[index]

            if include_high:
                if key > high:
                    return result
            else:
                if key >= high:
                    return result

            result.append((key, leaf.values[index]))
            index += 1

        leaf = leaf.next
        index = 0

    return result
~~~

Ở đây, bisect_left tìm vị trí đầu tiên có khóa ≥ low; bisect_right tìm vị trí đầu tiên có khóa > low. Hai hàm giúp xử lý chính xác cận dưới đóng và mở.

### 6.4. Tạo cây minh họa

~~~python
leaf1 = Leaf(
    [5, 10, 15],
    ["five", "ten", "fifteen"],
)

leaf2 = Leaf(
    [20, 25, 30, 35],
    ["twenty", "twenty-five", "thirty", "thirty-five"],
)

leaf3 = Leaf(
    [40, 45, 50, 60],
    ["forty", "forty-five", "fifty", "sixty"],
)

leaf1.next = leaf2
leaf2.next = leaf3

root = Internal(
    separators=[20, 40],
    children=[leaf1, leaf2, leaf3],
)

assert range_query(root, 18, 47) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (35, "thirty-five"),
    (40, "forty"),
    (45, "forty-five"),
]

assert range_query(root, 20, 40) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (35, "thirty-five"),
    (40, "forty"),
]

assert range_query(
    root, 20, 40, include_low=False, include_high=False
) == [
    (25, "twenty-five"),
    (30, "thirty"),
    (35, "thirty-five"),
]

assert range_query(root, 100, 200) == []
assert range_query(root, 40, 20) == []
~~~

Đây là mô hình nhỏ trong bộ nhớ để thấy rõ thuật toán. Một B+-tree thực tế còn phải quản lý trang, split khi nút đầy, merge/redistribute khi xóa, lưu trữ bền vững và cập nhật con trỏ lá một cách nhất quán.

## 7. Chứng minh tính đúng đắn

Có thể tách lập luận thành ba phần.

### 7.1. Lá bắt đầu không bỏ sót khóa hợp lệ

Quy tắc separator bảo đảm khi đi từ gốc xuống, ta chọn cây con có miền khóa chứa vị trí lower bound. Nếu low nằm giữa hai khóa hiện có, cây vẫn đưa ta tới lá chứa vị trí chèn của low.

Trong lá, tìm kiếm nhị phân trả vị trí đầu tiên thỏa điều kiện cận dưới:

- Khoảng đóng: khóa đầu tiên ≥ low.
- Khoảng mở: khóa đầu tiên > low.

Vì vậy, mọi khóa đứng trước vị trí này đều nhỏ hơn hoặc bằng low theo trường hợp tương ứng và không thuộc khoảng.

### 7.2. Quét lá liên kết giữ thứ tự toàn cục

Bất biến B+-tree bảo đảm:

- Khóa trong mỗi lá tăng dần.
- Mọi khóa ở lá kế tiếp không nhỏ hơn khóa ở lá trước.
- Liên kết next đi theo thứ tự khóa.

Do đó, sau khi xử lý phần còn lại của lá bắt đầu, lần lượt đi qua next-leaf sẽ thăm mọi khóa tiếp theo trong thứ tự toàn cục, không bỏ qua trang trung gian.

### 7.3. Dừng đúng tại cận trên

Khi gặp khóa đầu tiên vượt cận trên, mọi khóa phía sau đều lớn hơn hoặc bằng khóa ấy. Chúng cũng vượt cận trên, nên không thể thuộc kết quả. Thuật toán dừng mà không bỏ sót khóa hợp lệ.

Kết hợp ba phần: định vị đúng vị trí đầu tiên, quét tuần tự mọi khóa kế tiếp, và dừng ở khóa đầu tiên ngoài khoảng. Suy ra thuật toán trả đúng và đủ các bản ghi thuộc khoảng, theo thứ tự tăng dần.

## 8. Độ phức tạp: CPU và I/O là hai cách đo khác nhau

B+-tree thường được thiết kế cho trang đĩa hoặc block lưu trữ. Vì vậy, cần phân tích cả **số phép xử lý trong CPU** và **số lần đọc trang**.

Gọi:

- n: tổng số khóa/bản ghi trong cây.
- k: số bản ghi được trả về.
- F: fanout tối đa, tức số con tối đa của một nút trong.
- B: số bản ghi tối đa có thể chứa trong một trang lá.
- h: số mức từ gốc tới lá.

Với cây được lấp đầy ở mức hợp lý, h có bậc O(log_F n).

### 8.1. Chi phí định vị lá

Đi từ gốc tới lá cần đi qua h nút trong. Nếu tìm separator bằng binary search trong mỗi nút, số phép so sánh CPU là:

\[
O(h\log F)=O(\log n).
\]

Về I/O, mỗi nút trong thường nằm trên một trang; nếu trang chưa có trong cache, đường đi cần khoảng:

\[
O(\log_F n)
\]

lần đọc trang để tới lá.

### 8.2. Chi phí quét các lá

Nếu mỗi lá chứa tối đa B bản ghi và các lá không phải root được duy trì ở mức lấp đầy tối thiểu là một tỷ lệ hằng số của B, truy vấn trả k bản ghi liên tiếp sẽ cần số trang lá có bậc:

\[
O\left(1+\left\lceil\frac{k}{B}\right\rceil\right).
\]

Số 1 tính trang bắt đầu, kể cả khi khoảng không có kết quả hoặc lower bound nằm gần cuối trang. Nếu cấu trúc cho phép các lá rất thưa mà không có cận dưới occupancy, công thức theo k/B không còn đủ; khi đó phải tính trực tiếp số trang lá thực sự đi qua.

### 8.3. Tổng chi phí

Theo số phép xử lý CPU, khi dùng binary search trong nút:

\[
O(\log n+k).
\]

Theo số lần đọc trang đĩa:

\[
O\left(\log_F n+1+\frac{k}{B}\right).
\]

Nếu k lớn, chi phí xuất bản ghi Ω(k) là không thể tránh vì chương trình phải trả k kết quả. Nếu kết quả được stream qua cursor thay vì gom thành list, bộ nhớ phụ có thể giữ ở mức một vài trang; nếu tạo danh sách đầy đủ, bộ nhớ output là O(k).

### 8.4. Vì sao quét lá tốt hơn tìm từng khóa từ gốc?

Nếu kết quả có k khóa, tìm từng khóa độc lập có thể lặp lại đường đi từ gốc k lần. Chi phí I/O có thể gần O(k log_F n) nếu không tận dụng cache.

Range scan chỉ tìm đường đầu tiên rồi đọc các lá kế tiếp. Chi phí I/O giảm về cỡ:

\[
O(\log_F n+k/B).
\]

Đây là lý do B+-tree đặc biệt phù hợp với truy vấn khoảng và range scan trong cơ sở dữ liệu.

## 9. Khóa trùng: không để mất bản ghi ở ranh giới trang

Các ví dụ trước giả định khóa duy nhất. Trong cơ sở dữ liệu, nhiều bản ghi có thể cùng giá trị khóa: nhiều đơn hàng cùng ngày, nhiều người có cùng điểm, nhiều sản phẩm cùng giá.

### 9.1. Một giá trị có thể xuất hiện ở nhiều lá

Khi một lá đầy và được tách, các bản ghi cùng khóa có thể nằm ở hai trang khác nhau nếu hệ thống cho phép duplicate key. Nếu thuật toán định vị lower bound chỉ đi tới một trang ở giữa nhóm trùng, nó có thể bỏ sót những bản ghi bằng low nằm ở lá trước.

Vì vậy, với khóa trùng, chỉ dùng giá trị nghiệp vụ làm separator và chọn một lá tùy ý là chưa đủ. Cần quy tắc xác định **vị trí đầu tiên của toàn bộ nhóm khóa bằng nhau**.

### 9.2. Cách đơn giản: composite key

Một cách phổ biến là mở rộng khóa thành cặp:

\[
(index\_key,\ unique\_record\_id).
\]

Ví dụ các đơn cùng ngày:

~~~text
(2026-11-30, order-001)
(2026-11-30, order-002)
(2026-11-30, order-003)
(2026-12-01, order-004)
~~~

Cặp khóa có thứ tự từ điển: so ngày trước, nếu ngày bằng nhau thì so ID. Nhờ ID duy nhất, mỗi bản ghi có vị trí riêng trong một thứ tự toàn phần.

Để truy vấn theo ngày trong đoạn [L, U], tạo hai khóa biên:

- Cận dưới: (L, giá trị ID nhỏ nhất theo quy ước).
- Cận trên: (U, giá trị ID lớn nhất theo quy ước).

Trong triển khai thật, không nhất thiết dùng chuỗi sentinel tùy ý; hãy định nghĩa kiểu khóa biên hoặc so sánh tuple với một sentinel có thứ tự rõ ràng.

### 9.3. Cách khác: tìm lá đầu tiên của nhóm trùng

Một B+-tree có thể hỗ trợ duplicate key trực tiếp nếu thuật toán tìm lower bound bảo đảm đi tới **lá trái nhất có thể chứa khóa đó**, sau đó quét tất cả bản ghi bằng khóa trước khi dừng. Điều này cần separator, split policy và quy tắc định tuyến được thiết kế nhất quán.

Composite key thường giúp đơn giản hóa định danh, phân trang và cursor vì mỗi bản ghi có thứ tự duy nhất.

## 10. Chỉ mục nhiều cột và quy tắc tiền tố trái

B+-tree thường được dùng để tạo index trên nhiều cột, ví dụ:

~~~text
(customer_id, created_at, order_id)
~~~

Thứ tự từ điển của khóa composite có nghĩa:

1. So sánh customer_id trước.
2. Nếu bằng nhau, so created_at.
3. Nếu tiếp tục bằng nhau, so order_id.

Một chỉ mục như vậy hỗ trợ tốt truy vấn:

- Một customer cụ thể và khoảng thời gian: customer_id = X AND created_at BETWEEN L AND U.
- Một tiền tố customer_id.
- Một khoảng trên tuple composite khi các cột đầu đã được cố định phù hợp.

Nhưng nó không nhất thiết hỗ trợ hiệu quả truy vấn chỉ lọc created_at trên toàn bộ khách hàng, vì các khóa được nhóm theo customer_id trước. Đây là quy tắc thường gọi là **leftmost-prefix rule** trong thiết kế chỉ mục nhiều cột.

### 10.1. Ví dụ thứ tự khóa composite

~~~text
(customer_id, created_at)

(10, 2026-11-01)
(10, 2026-11-15)
(10, 2026-11-30)
(20, 2026-11-02)
(20, 2026-11-20)
~~~

Truy vấn customer_id=10 và ngày từ 11-10 tới 11-30 là một đoạn liên tục trong thứ tự chỉ mục. Nhưng ngày 11-15 của customer 10 và ngày 11-02 của customer 20 không được sắp cạnh nhau theo ngày toàn cục.

Vì vậy, muốn range query hiệu quả, cần chọn thứ tự cột theo mẫu lọc và sắp xếp thực tế của ứng dụng.

## 11. Truy vấn khoảng ngược và các biến thể

### 11.1. Quét giảm dần

Nếu các lá có liên kết hai chiều (prev và next), có thể tìm cận trên trước rồi quét ngược:

1. Đi từ gốc tới lá có thể chứa U.
2. Tìm vị trí cuối cùng thỏa cận trên.
3. Quét ngược trong lá rồi theo prev sang lá trước.
4. Dừng khi khóa nhỏ hơn cận dưới.

Nếu chỉ có liên kết next, vẫn có thể trả kết quả tăng dần rồi đảo danh sách trong bộ nhớ, nhưng điều đó tốn O(k) bộ nhớ và không phù hợp khi cần stream kết quả lớn.

### 11.2. Top-k trong một khoảng

Nếu cần lấy k bản ghi đầu tiên trong khoảng, thuật toán vẫn định vị lower bound rồi quét cho tới khi:

- Đã lấy đủ k bản ghi, hoặc
- Vượt cận trên, hoặc
- Hết lá.

Không cần quét toàn bộ khoảng nếu k nhỏ. Đây là nền tảng của nhiều truy vấn có ORDER BY key LIMIT k.

### 11.3. Truy vấn tiền tố chuỗi

Với index trên chuỗi theo thứ tự từ điển, một số truy vấn prefix có thể chuyển thành khoảng khóa. Ví dụ, các chuỗi bắt đầu bằng một tiền tố P thường nằm trong một đoạn liên tục theo thứ tự từ điển nếu encoding và collation phù hợp.

Tuy nhiên, cận trên của prefix không phải lúc nào cũng đơn giản là nối thêm một ký tự tùy ý. Cần dùng quy tắc tính successor của prefix theo encoding/collation cụ thể, hoặc dùng range/prefix operator mà database hỗ trợ. Không được giả định thứ tự byte UTF-8 luôn trùng mọi quy tắc so sánh ngôn ngữ.

## 12. Cursor và phân trang

### 12.1. Offset pagination

Một truy vấn kiểu:

~~~sql
SELECT *
FROM orders
ORDER BY created_at, order_id
LIMIT 50 OFFSET 100000;
~~~

có thể buộc hệ thống phải đi qua hoặc bỏ qua rất nhiều bản ghi trước khi trả trang cần lấy. B+-tree giúp tìm điểm bắt đầu theo thứ tự, nhưng offset lớn vẫn có thể làm tăng công việc quét.

### 12.2. Keyset pagination

Một cách khác là dùng khóa cuối trang trước làm cursor:

~~~sql
SELECT *
FROM orders
WHERE (created_at, order_id) > (:last_created_at, :last_order_id)
ORDER BY created_at, order_id
LIMIT 50;
~~~

Nếu có index phù hợp trên (created_at, order_id), database có thể tìm vị trí bắt đầu ngay sau khóa cursor rồi quét 50 bản ghi tiếp theo. Composite key bảo đảm thứ tự ổn định khi nhiều bản ghi có cùng created_at.

Keyset pagination thường phù hợp với dữ liệu thay đổi liên tục và trang sâu, nhưng semantics khi bản ghi được thêm/xóa giữa các lần lấy trang vẫn phụ thuộc isolation level và snapshot mà database cung cấp.

## 13. Cập nhật đồng thời và tính nhất quán của chuỗi lá

Range scan đi qua nhiều trang lá. Trong hệ thống có cập nhật đồng thời, một lá có thể bị split, merge hoặc di chuyển trong lúc truy vấn đang chạy.

Một triển khai database cần phối hợp các cơ chế như:

- **Latch/lock ngắn hạn** để bảo vệ cấu trúc trang trong lúc đọc hoặc cập nhật con trỏ.
- **MVCC/snapshot** để xác định phiên bản bản ghi mà truy vấn được phép nhìn thấy.
- **B-link tree hoặc high-key/right-link** trong một số thiết kế để hỗ trợ tìm lại đúng trang khi split đồng thời.
- Quy tắc xử lý cursor khi trang bị thay đổi, tránh bỏ sót hoặc trả trùng bản ghi.

Con trỏ next-leaf trong sơ đồ học tập thể hiện ý tưởng quét tuần tự. Nó không tự giải quyết mọi vấn đề concurrency. Một ứng dụng không nên tự đọc con trỏ trang nội bộ của database ngoài API transaction/cursor được hỗ trợ.

### 13.1. Snapshot ảnh hưởng kết quả ra sao?

Giả sử truy vấn đang quét từ ngày 1 tới ngày 30:

- Một transaction khác thêm bản ghi ngày 15.
- Một transaction khác xóa bản ghi ngày 20.
- Truy vấn hiện tại có thể thấy hoặc không thấy các thay đổi này tùy isolation level.

Nếu cần kết quả nhất quán như một ảnh chụp tại một thời điểm, phải chạy truy vấn trong transaction/snapshot thích hợp. B+-tree đảm bảo cách tổ chức và tìm kiếm theo khóa; **transaction isolation** quyết định phiên bản dữ liệu nào được quan sát.

## 14. Khi nào B+-tree là lựa chọn phù hợp?

B+-tree phù hợp khi ứng dụng cần:

- Tìm chính xác theo khóa và đồng thời duyệt các khóa lân cận.
- Truy vấn khoảng trên ID, thời gian, giá, điểm hoặc các trường có thứ tự.
- Duyệt dữ liệu theo ORDER BY.
- Lấy min/max, predecessor/successor hoặc một trang bản ghi tiếp theo.
- Lưu index lớn trên đĩa với fanout cao và số mức cây thấp.
- Hỗ trợ range scan hiệu quả thay vì đọc ngẫu nhiên từng bản ghi.

Ví dụ thực tế:

| Bài toán | Index B+-tree có thể hỗ trợ |
| --- | --- |
| Đơn hàng theo thời gian | Lấy đơn trong một khoảng ngày |
| Sản phẩm theo giá | Lấy sản phẩm từ giá thấp tới giá cao |
| Log theo timestamp | Quét sự kiện trong một cửa sổ thời gian |
| Sinh viên theo điểm | Tìm các điểm trong đoạn hoặc top-k |
| Mã tài khoản | Tìm một khoảng ID theo thứ tự |
| Bảng nhiều cột | Truy vấn theo tiền tố index và khoảng ở cột kế tiếp |

Nếu chỉ cần tra cứu bằng khóa chính xác và không cần thứ tự, hash index có thể phù hợp hơn. Nếu dữ liệu tĩnh trong RAM, mảng đã sắp xếp và binary search có thể đơn giản hơn. Chọn theo **kiểu truy vấn và chi phí lưu trữ**, không chỉ theo tên cấu trúc.

## 15. Những lỗi thường gặp khi viết range query

**Lỗi 1 — Tìm từng khóa từ gốc.** Lặp lại đường đi cho mọi kết quả làm tăng I/O; hãy tìm lá đầu tiên một lần rồi quét next-leaf.

**Lỗi 2 — Giả định cận dưới luôn tồn tại.** Lower bound là vị trí chèn đầu tiên phù hợp, có thể nằm giữa hai khóa hoặc ở cuối lá.

**Lỗi 3 — Không chuyển sang lá kế khi vị trí bắt đầu ở cuối lá.** Có thể bỏ sót toàn bộ kết quả bắt đầu ở trang tiếp theo.

**Lỗi 4 — Nhầm lower bound và upper bound.** Khoảng đóng bắt đầu tại khóa đầu tiên ≥ L; khoảng mở bắt đầu tại khóa đầu tiên > L.

**Lỗi 5 — Dừng sai ở cận trên.** Với cận trên đóng, chỉ dừng khi k > U; với cận trên mở, dừng khi k ≥ U.

**Lỗi 6 — Dùng sai quy ước separator.** Nếu separator là min của con phải, khóa bằng separator phải đi sang con phải; nếu quy ước khác, định tuyến phải đổi tương ứng.

**Lỗi 7 — Quên liên kết lá.** Có thể tìm lá kế tiếp bằng parent traversal, nhưng không thể giả định next tồn tại nếu implementation chưa duy trì nó.

**Lỗi 8 — Bỏ sót duplicate keys ở ranh giới lá.** Cần định vị lá trái nhất của nhóm trùng hoặc dùng composite key có ID duy nhất.

**Lỗi 9 — Dùng index nhiều cột sai thứ tự.** Chỉ mục (a,b) không tự hỗ trợ hiệu quả mọi truy vấn chỉ theo b.

**Lỗi 10 — Đồng nhất CPU complexity với disk I/O.** O(log n+k) phép xử lý CPU và O(log_F n+k/B) lần đọc trang mô tả hai loại chi phí khác nhau.

**Lỗi 11 — Gom kết quả lớn vào list khi không cần.** Nếu caller có thể xử lý từng bản ghi, dùng cursor/iterator để giới hạn bộ nhớ.

**Lỗi 12 — Giả định leaf links tự bảo đảm snapshot.** Cần transaction/isolation và cơ chế đồng bộ của database khi có cập nhật đồng thời.

**Lỗi 13 — Không kiểm tra khoảng rỗng.** Nếu L > U, trả rỗng ngay. Nếu hai cận bằng nhau, semantics phụ thuộc cờ inclusive.

**Lỗi 14 — Tự tính prefix upper bound mà bỏ qua collation.** Thứ tự byte, Unicode normalization và quy tắc ngôn ngữ có thể khác nhau.

## 16. Bài tập vận dụng có đáp án

Dùng các lá sau, với separator là khóa nhỏ nhất của con bên phải:

~~~text
Root separators: [20 | 40]

Leaf 1: [5, 10, 15]
Leaf 2: [20, 25, 30, 35]
Leaf 3: [40, 45, 50, 60]

Leaf 1 -> Leaf 2 -> Leaf 3
~~~

### Bài 1 — Truy vấn khoảng đóng

Truy vấn [18, 47] trả những khóa nào?

**Đáp án:** 20, 25, 30, 35, 40, 45. Lower bound 18 nằm sau 15 ở lá đầu; tiếp tục quét hai lá sau và dừng tại 50.

### Bài 2 — Khoảng nửa mở

Truy vấn [20, 40) trả kết quả nào?

**Đáp án:** 20, 25, 30, 35. Lấy khóa bằng 20, dừng trước khóa bằng 40.

### Bài 3 — Cận dưới mở

Truy vấn (20, 40] trả kết quả nào?

**Đáp án:** 25, 30, 35, 40. Dùng upper bound của 20 làm vị trí bắt đầu và giữ khóa 40 ở cận trên.

### Bài 4 — Cận không tồn tại

Truy vấn [100, 200] có cần quét từ đầu cây không?

**Đáp án:** Không. Đi theo separator tới lá cuối, lower bound ở cuối lá, sau đó hết liên kết lá và trả rỗng. Tùy cây, có thể định vị thẳng tới vùng cuối.

### Bài 5 — Cận dưới nằm cuối lá

Nếu lower bound nằm sau khóa cuối cùng của Leaf 1, bước tiếp theo là gì?

**Đáp án:** Chuyển sang Leaf 1.next, đặt vị trí bắt đầu bằng 0 và tiếp tục quét. Không được kết luận truy vấn không có kết quả chỉ vì lá đầu đã hết.

### Bài 6 — Quy tắc separator

Separator 20 là khóa nhỏ nhất của con phải. Khi tìm khóa đúng 20, chọn con nào?

**Đáp án:** Con bên phải separator 20. Quy tắc định tuyến dùng số separator nhỏ hơn hoặc bằng khóa, tương đương bisect_right.

### Bài 7 — Dừng ở cận trên

Với khoảng [20, 40], gặp khóa 40 có dừng ngay không?

**Đáp án:** Không. 40 được bao gồm; chỉ dừng khi gặp khóa lớn hơn 40. Với [20,40), phải dừng khi gặp khóa lớn hơn hoặc bằng 40.

### Bài 8 — Chi phí I/O

Nếu mỗi lá chứa tối đa B bản ghi và truy vấn trả k bản ghi liên tiếp, số trang lá cần đọc có bậc nào?

**Đáp án:** O(1 + ceil(k/B)), cộng với O(log_F n) trang để định vị lá đầu tiên.

### Bài 9 — CPU và I/O

Vì sao có thể vừa nói CPU O(log n+k), vừa nói I/O O(log_F n+k/B)?

**Đáp án:** CPU đếm so sánh khóa và xử lý từng kết quả; I/O đếm số trang đọc. Một trang chứa nhiều khóa nên số lần đọc trang nhỏ hơn số bản ghi được trả.

### Bài 10 — Khóa trùng

Nhiều đơn hàng cùng timestamp có thể nằm ở hai lá khác nhau. Làm thế nào để phân biệt từng đơn và không bỏ sót ở biên?

**Đáp án:** Dùng composite key (timestamp, order_id) với order_id duy nhất, hoặc bảo đảm lower-bound search tìm lá trái nhất chứa timestamp trùng rồi quét toàn bộ nhóm.

### Bài 11 — Chỉ mục nhiều cột

Index (customer_id, created_at) có phù hợp cho truy vấn một customer và khoảng ngày không? Có phù hợp như nhau cho truy vấn chỉ theo created_at trên mọi customer không?

**Đáp án:** Phù hợp với customer_id cố định và khoảng created_at. Không tối ưu tương tự cho chỉ truy vấn created_at toàn cục vì thứ tự được nhóm theo customer_id trước.

### Bài 12 — Snapshot

Trong lúc range scan, transaction khác thêm bản ghi thuộc khoảng. Truy vấn hiện tại có chắc chắn nhìn thấy bản ghi đó không?

**Đáp án:** Không. Việc có nhìn thấy hay không phụ thuộc isolation level và snapshot của transaction; leaf links không tự quyết định visibility.

### Bài 13 — Offset và keyset

Vì sao keyset pagination theo (created_at, order_id) thường hiệu quả hơn offset rất lớn trên B+-tree?

**Đáp án:** Keyset định vị ngay sau khóa cuối trang trước rồi quét số bản ghi cần lấy; offset lớn có thể phải bỏ qua rất nhiều bản ghi trước vị trí đích.

### Bài 14 — Chọn cấu trúc

Một ứng dụng chỉ cần kiểm tra ID có tồn tại, không cần thứ tự hoặc khoảng. Có bắt buộc dùng B+-tree không?

**Đáp án:** Không. Hash map/index có thể phù hợp hơn cho exact lookup. B+-tree hữu ích khi cần thứ tự, predecessor/successor, range scan hoặc lưu index theo trang.

## 17. Quy trình thiết kế truy vấn khoảng

Khi thiết kế range query trên B+-tree, hãy xác định:

1. **Thứ tự khóa:** comparator, collation, encoding và thứ tự composite key.
2. **Hai cận:** low/high và việc có bao gồm mỗi đầu mút hay không.
3. **Quy ước separator:** khóa phân cách đại diện cho min của con phải hay max của con trái.
4. **Vị trí bắt đầu:** lower bound hay upper bound tùy cận dưới đóng/mở.
5. **Cơ chế quét:** next-leaf hoặc prev-leaf và cách xử lý trang rỗng/biên.
6. **Khóa trùng:** unique key, composite key hoặc tìm lá trái nhất của nhóm duplicate.
7. **Số lượng kết quả:** trả list, iterator hay cursor để quản lý bộ nhớ.
8. **Tính nhất quán:** transaction snapshot và hành vi khi có split/merge đồng thời.
9. **Hiệu năng:** đo số mức cây, số trang lá, số bản ghi trả, cache hit và I/O thực tế.
10. **Kiểu workload:** exact lookup, range, ORDER BY, pagination hay prefix query.

Một range query đúng phải giữ đồng thời hai bất biến: **điểm bắt đầu không bỏ sót khóa hợp lệ đầu tiên** và **chuỗi lá được quét theo đúng thứ tự khóa toàn cục**. Khi hai điều này được bảo đảm, việc dừng tại cận trên cho kết quả đúng và đầy đủ.

## 18. Tổng kết

Truy vấn khoảng trên B+-tree tận dụng hai đặc điểm: **nút trong định tuyến theo separator** và **nút lá lưu dữ liệu theo thứ tự, được nối với nhau**.

- Đầu tiên, đi từ gốc tới lá chứa vị trí lower bound của cận dưới.
- Trong lá, dùng binary search để tìm phần tử đầu tiên thỏa cận đóng hoặc mở.
- Sau đó, quét các bản ghi trong lá và đi theo next-leaf cho tới khi vượt cận trên.
- Separator phải đi kèm một quy tắc định tuyến nhất quán; trong bài, separator là khóa nhỏ nhất của con phải và khóa bằng separator đi sang con phải.
- Với khóa trùng, cần bảo đảm bắt đầu ở bản ghi đầu tiên của nhóm hoặc dùng composite key có ID duy nhất.
- CPU thường có chi phí O(log n+k); số lần đọc trang có bậc O(log_F n+1+k/B).
- Khi có cập nhật đồng thời, transaction snapshot và cơ chế đồng bộ trang quyết định kết quả quan sát; liên kết lá đơn thuần không giải quyết concurrency.

B+-tree đặc biệt hữu ích khi dữ liệu cần được tìm kiếm và duyệt theo thứ tự, nhất là trong chỉ mục cơ sở dữ liệu. Khi thiết kế truy vấn, hãy xác định rõ cận, thứ tự khóa, duplicate policy và isolation semantics trước khi tối ưu số phép so sánh hoặc số lần đọc trang.
