# Mục tiêu khống chế chiều cao và các dạng bất biến cân bằng

Một cây tìm kiếm nhị phân (BST) cho phép mỗi phép so sánh loại bỏ một nhánh. Nhưng hiệu quả đó phụ thuộc vào **chiều cao cây**. Nếu cây có một triệu nút mà chiều cao chỉ khoảng 20, đường tìm kiếm rất ngắn; nếu các nút nối thành một chuỗi dài, một phép tìm kiếm có thể phải đi qua gần một triệu nút.

**Cây tìm kiếm cân bằng** (*balanced search tree*) duy trì một số **bất biến cấu trúc** để chiều cao không tăng quá nhanh so với số nút. Mục tiêu thường là bảo đảm chiều cao **O(log n)**, nhờ đó tìm kiếm, chèn và xóa theo đường đi của cây có thể đạt O(log n) trong trường hợp xấu nhất. “Cân bằng” không nhất thiết có nghĩa hai nhánh ở mọi nút phải bằng nhau tuyệt đối; mỗi họ cây chọn một quy tắc cân bằng riêng và dùng các thao tác như xoay để khôi phục quy tắc đó sau cập nhật.

Bài thuộc chương **Cây tìm kiếm cân bằng** trong học phần cấu trúc dữ liệu. Ta sẽ phân biệt mục tiêu về chiều cao với từng loại bất biến: cây hoàn hảo/hoàn chỉnh, AVL, Red–Black, cân bằng theo kích thước, cây ngẫu nhiên và B-tree. Điểm quan trọng là hiểu **bất biến nào đang được duy trì**, nó cho ta cận chiều cao nào, và phải trả chi phí gì để giữ nó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao chiều cao quyết định chi phí của BST và vì sao cây lệch có thể suy biến thành O(n).
- Tính cận dưới chiều cao của cây nhị phân có n nút.
- Phân biệt cây hoàn hảo, hoàn chỉnh và cân bằng theo chiều cao.
- Nêu bất biến AVL, Red–Black, weight-balanced, treap và B-tree ở mức cấu trúc.
- Giải thích vai trò của phép xoay trái/phải và vì sao xoay giữ thứ tự inorder.
- Phân tích trade-off giữa chiều cao chặt, số lần tái cân bằng, bộ nhớ metadata và độ phức tạp cập nhật.
- Chọn loại cây phù hợp với workload và yêu cầu worst-case, expected hoặc chi phí I/O.

## 1. Vì sao cần khống chế chiều cao?

Trong BST, một thao tác tìm kiếm đi từ gốc xuống tối đa một nhánh ở mỗi mức. Nếu chiều cao tính bằng **số cạnh** là h, đường đi có tối đa h+1 nút. Vì vậy:

\[
T_{\text{search}}=O(h+1).
\]

Chèn và xóa cũng thường bắt đầu bằng việc tìm nút hoặc vị trí liên quan, nên chi phí đường đi phụ thuộc vào h; sau đó có thể có thêm công việc cập nhật cấu trúc.

Hai hình dạng cực đoan:

~~~text
Cây gần cân bằng:            Cây lệch:

          4                       1
        /   \                      \
       2     6                      2
      / \   / \                      \
     1   3 5   7                      3
                                       \
                                        4
                                         \
                                          ...
~~~

Với n nút:

- Cây cân bằng có h=O(log n).
- Cây lệch thành chuỗi có h=n-1.

Do đó, cùng là BST nhưng tìm kiếm có thể là O(log n) hoặc O(n). **BST thường không tự bảo đảm chiều cao logarithmic**; thứ tự chèn có thể khiến cây lệch.

### Mục tiêu không phải “mọi nút đều giống nhau”

Một cây cân bằng có thể có hai nhánh không cùng chiều cao. Điều cần là **độ lệch được giới hạn đủ chặt** để đường dài nhất vẫn có O(log n) mức. AVL yêu cầu chặt hơn Red–Black; Red–Black cho phép cây lệch hơn một chút để cập nhật linh hoạt hơn. Các họ cây khác kiểm soát kích thước nhánh, xác suất hoặc số khóa trên mỗi nút.

## 2. Cận dưới chiều cao của cây nhị phân

Một cây nhị phân có chiều cao h tính bằng cạnh có nhiều nhất:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nút. Vì vậy, với n nút:

\[
n\le 2^{h+1}-1
\quad\Longrightarrow\quad
h\ge \lceil\log_2(n+1)\rceil-1.
\]

Đây là cận dưới cho **mọi cây nhị phân**: không cây nào có n nút mà chiều cao thấp hơn mức này. Cây hoàn hảo đạt cận đó khi n có dạng `2^{h+1}-1`.

Ví dụ:

| Số nút n | Chiều cao nhỏ nhất có thể |
|---:|---:|
| 1 | 0 |
| 3 | 1 |
| 7 | 2 |
| 8 | 3 |
| 15 | 3 |
| 16 | 4 |
| 31 | 4 |

Một BST cân bằng không cần đạt chính xác chiều cao tối thiểu cho mọi n. Nó chỉ cần bảo đảm h=O(log n), tức chiều cao không vượt quá một hằng số nhân với log n cộng hằng số.

## 3. Ba khái niệm hình dạng: hoàn hảo, hoàn chỉnh, cân bằng

Các từ “perfect”, “complete” và “balanced” không đồng nghĩa.

### Cây nhị phân hoàn hảo (perfect)

- Mọi nút trong đều có đúng hai con.
- Tất cả lá nằm cùng một mức.
- Nếu chiều cao theo cạnh là h, số nút đúng bằng `2^{h+1}-1`.

~~~text
        4
      /   \
     2     6
    / \   / \
   1   3 5   7
~~~

Cây hoàn hảo có số nút cực đại ở chiều cao h. Nó là cân bằng rất chặt, nhưng khi chèn/xóa tùy ý, không thể luôn giữ hình dạng hoàn hảo mà không tái tổ chức nhiều.

### Cây nhị phân hoàn chỉnh (complete)

- Mọi mức trước mức cuối đều đầy đủ.
- Mức cuối có thể chưa đầy, nhưng các nút được lấp **từ trái sang phải**, không có khoảng trống trước một nút đã tồn tại.

~~~text
        4
      /   \
     2     6
    / \   /
   1   3 5
~~~

Cây hoàn chỉnh có chiều cao `floor(log2 n)` theo quy ước cạnh khi n≥1. Đây là hình dạng phù hợp với **binary heap** lưu bằng mảng, nhưng heap còn có bất biến thứ tự ưu tiên riêng và không tự là BST.

### Cây cân bằng theo chiều cao (height-balanced)

Khái niệm này rộng hơn. Một điều kiện có thể giới hạn chênh lệch chiều cao của hai cây con ở từng nút; AVL là ví dụ tiêu biểu với giới hạn 1. Cây cân bằng theo chiều cao **không cần** mọi lá cùng mức và cũng không cần mức cuối lấp trái sang phải.

| Thuộc tính | Perfect | Complete | AVL height-balanced |
|---|---|---|---|
| Mọi lá cùng độ sâu | Có | Không nhất thiết | Không nhất thiết |
| Mức cuối lấp từ trái | Có | Có | Không yêu cầu |
| Mọi nút có hai con hoặc không con | Có | Không | Không |
| Cận chiều cao O(log n) | Có | Có | Có |
| Hỗ trợ chèn/xóa BST tùy ý bằng quy tắc riêng | Không phải mục tiêu chính | Không tự có | Có |

## 4. AVL: bất biến chênh lệch chiều cao cục bộ

Cây **AVL** là BST tự cân bằng. Với mỗi nút u, định nghĩa hệ số cân bằng:

\[
BF(u)=height(left(u))-height(right(u)).
\]

Dùng quy ước chiều cao cây rỗng là -1 và lá là 0. Bất biến AVL yêu cầu:

\[
\boxed{|BF(u)|\le 1\quad\text{với mọi nút }u.}
\]

Ví dụ một nút có cây con trái cao 2 và cây con phải cao 1 có `BF=1`, vẫn hợp lệ. Nếu chênh lệch là 2 hoặc -2, bất biến bị vi phạm và cần tái cân bằng.

### Vì sao điều kiện cục bộ cho chiều cao logarithmic?

Gọi `N(h)` là số nút tối thiểu của một cây AVL có chiều cao h. Để cây có chiều cao h mà vẫn thỏa chênh lệch tối đa 1, trường hợp ít nút nhất có một cây con cao h-1 và cây còn lại cao h-2:

\[
N(h)=1+N(h-1)+N(h-2),
\]

với giá trị cơ sở `N(-1)=0` (cây rỗng) và `N(0)=1` (một nút). Đây là dạng truy hồi Fibonacci; số nút tối thiểu tăng theo cấp số nhân theo h. Do đó:

\[
h=O(\log n).
\]

AVL kiểm soát chiều cao khá chặt, nên thường có đường tìm kiếm ngắn. Đổi lại, sau chèn/xóa phải kiểm tra và có thể xoay các nút trên đường quay về gốc.

### Hệ số cân bằng không phải chiều cao

BF chỉ là **hiệu** giữa chiều cao trái và phải, không cho biết chiều cao tuyệt đối. Hai cây có BF bằng 0 nhưng một cây có thể cao 2, cây khác cao 20 nếu cấu trúc ở các tầng dưới khác nhau. Thuật toán AVL cần duy trì chiều cao hoặc tính toán tương đương để cập nhật BF đúng.

## 5. Red–Black Tree: bất biến màu và black-height

**Red–Black Tree** cũng là BST tự cân bằng, nhưng dùng màu đỏ/đen và số nút đen trên các đường đi để giới hạn chiều cao.

Một dạng quy tắc chuẩn gồm:

1. Mỗi nút là **đỏ** hoặc **đen**.
2. Gốc là đen.
3. Các lá NIL/sentinel được xem là đen.
4. Nút đỏ không được có con đỏ (không có hai nút đỏ liên tiếp trên đường từ gốc).
5. Mọi đường đi từ một nút tới các lá NIL phía dưới có cùng số nút đen (cùng **black-height**).

Các quy tắc này không yêu cầu hai cây con có chiều cao gần bằng nhau tại **mọi nút** như AVL. Nhưng chúng giới hạn chiều cao toàn cây:

\[
h\le 2\log_2(n+1)
\]

theo quy ước và cách đếm chuẩn cho Red–Black Tree. Vì thế tìm kiếm, chèn và xóa có cận O(log n) xấu nhất.

### Trực giác về giới hạn chiều cao

Trên bất kỳ đường đi từ gốc tới lá NIL:

- Không thể có hai nút đỏ liên tiếp.
- Số nút đỏ không vượt quá số nút đen (bỏ qua cách đếm sentinel nhất quán).
- Các đường đi có cùng black-height.

Vì thế đường đi dài nhất không thể dài hơn gấp đôi đường đi đen tương ứng. Mặt khác, một cây có black-height b phải có ít nhất cỡ `2^b-1` nút. Kết hợp hai nhận xét cho cận logarithmic.

### AVL và Red–Black khác nhau ở đâu?

| Khía cạnh | AVL | Red–Black |
|---|---|---|
| Bất biến chính | Chênh lệch chiều cao trái/phải ≤ 1 tại mọi nút | Quy tắc màu và black-height |
| Mức cân bằng | Chặt hơn | Linh hoạt hơn |
| Chiều cao xấu nhất | O(log n), cận chặt hơn về hằng số | O(log n), cận cho phép cao hơn |
| Tra cứu | Thường có đường đi ngắn | Vẫn O(log n) |
| Chèn/xóa | Có thể cần cập nhật chiều cao và xoay | Có thể cần đổi màu và xoay |
| Khi cân nhắc | Workload đọc/tìm nhiều, cần cây thấp | Cập nhật thường xuyên, cần cân bằng worst-case |

Đây là xu hướng thiết kế, không phải cam kết AVL luôn nhanh hơn hoặc Red–Black luôn chèn nhanh hơn trong mọi triển khai. Chi phí bộ nhớ, cache, kiểu khóa, cấp phát nút và chi tiết implementation cũng quan trọng.

## 6. Cân bằng theo kích thước (weight-balanced)

Thay vì so sánh chiều cao hai nhánh, một họ cây có thể kiểm soát **số nút** trong mỗi cây con.

Đặt `size(u)` là số nút trong cây con gốc tại u. Một quy tắc weight-balanced có thể yêu cầu kích thước hai nhánh không quá chênh lệch theo một tỷ lệ hoặc ngưỡng cụ thể. Ví dụ, một biến thể có thể giới hạn phần cây con lớn nhất không vượt quá một tỷ lệ cố định của tổng kích thước tại nút.

Ý tưởng là: nếu một nhánh chiếm gần như toàn bộ số nút, đường tìm kiếm có thể dài; giữ kích thước nhánh cân đối giúp chiều cao logarithmic.

**Không có một hằng số và một bất biến duy nhất mang tên “weight-balanced tree” cho mọi thư viện.** Các biến thể chọn ngưỡng, cách xử lý nút nhỏ và quy tắc xoay/ghép khác nhau. Khi dùng một triển khai cụ thể, phải đọc đúng định nghĩa bất biến và chứng minh chiều cao của chính biến thể đó.

Ưu điểm là kích thước cây con hữu ích cho các truy vấn như chọn phần tử theo thứ hạng (*order statistics*), đếm số khóa nhỏ hơn một khóa hoặc phân chia theo số lượng. Đổi lại, mỗi nút có thể phải lưu thêm metadata `size` và cập nhật nó khi chèn, xóa hoặc xoay.

## 7. Treap: kết hợp thứ tự BST và heap bằng ưu tiên ngẫu nhiên

**Treap** kết hợp hai bất biến:

- Theo **key**, cấu trúc là BST.
- Theo **priority**, cấu trúc là heap (min-heap hoặc max-heap tùy quy ước).

Mỗi nút có một ưu tiên ngẫu nhiên độc lập. Chèn khóa theo thứ tự BST, sau đó dùng xoay để khôi phục bất biến heap theo priority.

Nếu ưu tiên được lấy từ phân phối ngẫu nhiên thích hợp và không có phụ thuộc đối kháng, treap có chiều cao **O(log n) kỳ vọng**. Nhưng worst-case vẫn O(n) nếu thứ tự ưu tiên tạo ra một chuỗi; bảo đảm của treap là xác suất/kỳ vọng chứ không phải một cận worst-case deterministic như AVL/Red–Black.

Treap thường có thuật toán ngắn và hỗ trợ split/merge tiện lợi. Cần lưu ý:

- Priority phải được tạo và lưu ổn định cho mỗi nút.
- Va chạm priority cần quy tắc phá hòa xác định.
- Nếu priority có thể bị người dùng kiểm soát hoặc dự đoán, giả định ngẫu nhiên có thể không còn đúng.
- Chiều cao kỳ vọng không phải cam kết cho mọi lần chạy.

## 8. B-tree: cân bằng cho nút có nhiều khóa

Trong lưu trữ ngoài bộ nhớ, mỗi lần đọc một trang đĩa hoặc block có chi phí lớn hơn nhiều phép so sánh trong RAM. **B-tree** dùng nút có **nhiều khóa và nhiều con**, thay vì chỉ hai con như BST.

Một B-tree bậc/degree theo định nghĩa cụ thể có các quy tắc về:

- Số khóa tối thiểu/tối đa trong nút (trừ các ngoại lệ ở gốc).
- Một nút trong có số con liên hệ với số khóa, thường là số khóa + 1.
- Khóa trong nút chia miền giá trị cho các cây con.
- Tất cả lá nằm cùng một độ sâu.

Những quy tắc về occupancy giúp cây có nhánh rộng, chiều cao thấp, thường được tối ưu để mỗi nút vừa một trang hoặc block. Tìm kiếm có số mức O(log_B n) với fanout điển hình B, và mỗi mức có chi phí tìm trong nút tùy cách lưu/sắp xếp khóa.

B-tree là **cây tìm kiếm cân bằng nhiều nhánh**, không phải BST nhị phân. Các biến thể B+ tree thường lưu dữ liệu hoặc con trỏ bản ghi ở tầng lá và liên kết lá để hỗ trợ quét khoảng; chi tiết phụ thuộc thiết kế.

## 9. Xoay trái và xoay phải: thay đổi hình dạng, giữ thứ tự

Một phép **xoay** thay đổi liên kết cục bộ giữa một nút, con của nó và cây con trung gian. Mục tiêu là điều chỉnh chiều cao hoặc khôi phục bất biến cân bằng mà không làm thay đổi thứ tự khóa inorder.

### Xoay trái

Trước:

~~~text
        x
       / \
      A   y
         / \
        B   C
~~~

Sau khi xoay trái tại x:

~~~text
          y
         / \
        x   C
       / \
      A   B
~~~

Các miền khóa thỏa:

\[
A < x < B < y < C.
\]

Thứ tự inorder trước và sau đều là:

\[
A,\ x,\ B,\ y,\ C.
\]

Xoay phải là phép đối xứng.

### Mã Python minh họa

~~~python
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AVLNode:
    key: int
    left: AVLNode | None = None
    right: AVLNode | None = None
    height: int = 0


def node_height(node: AVLNode | None) -> int:
    return -1 if node is None else node.height


def update_height(node: AVLNode) -> None:
    node.height = 1 + max(
        node_height(node.left),
        node_height(node.right),
    )


def rotate_left(x: AVLNode) -> AVLNode:
    y = x.right
    if y is None:
        raise ValueError("Xoay trái cần có con phải")

    middle = y.left
    y.left = x
    x.right = middle

    # Cập nhật nút thấp trước, nút mới làm gốc sau.
    update_height(x)
    update_height(y)
    return y


def rotate_right(y: AVLNode) -> AVLNode:
    x = y.left
    if x is None:
        raise ValueError("Xoay phải cần có con trái")

    middle = x.right
    x.right = y
    y.left = middle

    update_height(y)
    update_height(x)
    return x


def inorder(node: AVLNode | None) -> list[int]:
    if node is None:
        return []
    return inorder(node.left) + [node.key] + inorder(node.right)


before = AVLNode(
    10,
    left=AVLNode(5),
    right=AVLNode(20, AVLNode(15), AVLNode(25)),
)
update_height(before.right)
update_height(before)

sequence_before = inorder(before)
after = rotate_left(before)

assert sequence_before == [5, 10, 15, 20, 25]
assert inorder(after) == sequence_before
assert after.key == 20
~~~

Hàm xoay trên chỉ thực hiện **một biến đổi cục bộ** và cập nhật chiều cao cho ví dụ AVL. Nó giả định caller sẽ gắn nút gốc mới vào đúng liên kết của cha hoặc thay root toàn cây. Đây **chưa phải** một cài đặt đầy đủ của AVL insert/delete.

### Vì sao thứ tự inorder được giữ?

Trước xoay trái, mọi khóa trong A nhỏ hơn x; mọi khóa trong B nằm giữa x và y; mọi khóa trong C lớn hơn y. Sau xoay, các cây con được gắn lại để các quan hệ đó vẫn đúng. Do đó thứ tự inorder không đổi và bất biến BST vẫn được bảo toàn.

**Xoay không tự bảo đảm cây cân bằng.** Thuật toán AVL/Red–Black phải chọn đúng phép xoay và cập nhật metadata/màu theo trạng thái vi phạm.

## 10. Các dạng vi phạm và phép xoay AVL

Đặt `BF(u)=h(left)-h(right)`. Khi chèn một nút làm một tổ tiên có BF bằng +2 hoặc -2, AVL nhận diện một trong bốn dạng:

| Trường hợp | Đường chèn tương đối | Sửa thường dùng |
|---|---|---|
| **LL** | Vào cây con trái của con trái | Xoay phải tại nút mất cân bằng |
| **RR** | Vào cây con phải của con phải | Xoay trái tại nút mất cân bằng |
| **LR** | Vào cây con phải của con trái | Xoay trái tại con trái, rồi xoay phải tại nút |
| **RL** | Vào cây con trái của con phải | Xoay phải tại con phải, rồi xoay trái tại nút |

Ví dụ LL:

~~~text
Trước:
        30
       /
      20
     /
    10

Sau xoay phải:
       20
      /  \
     10   30
~~~

Ví dụ LR:

~~~text
Trước:
        30
       /
      10
        \
         20

Bước 1: xoay trái tại 10
        30
       /
      20
     /
    10

Bước 2: xoay phải tại 30
       20
      /  \
     10   30
~~~

Sau chèn, chiều cao thay đổi dọc đường từ nút mới về gốc. AVL cập nhật chiều cao và BF ở các tổ tiên, thực hiện xoay khi cần. Sau xóa, có thể phải tiếp tục cân bằng ở nhiều tổ tiên trên đường đi lên.

## 11. Kiểm tra bất biến AVL bằng một lượt duyệt

Một hàm kiểm tra có thể đồng thời:

- Xác minh BST theo khoảng giới hạn.
- Tính chiều cao thực tế của cây con.
- Kiểm tra chênh lệch chiều cao tại mỗi nút.

~~~python
def validate_avl(
    node: AVLNode | None,
    low: int | None = None,
    high: int | None = None,
) -> tuple[bool, int]:
    """Trả (valid, height), dùng height=-1 cho cây rỗng."""
    if node is None:
        return True, -1

    if low is not None and node.key <= low:
        return False, -1
    if high is not None and node.key >= high:
        return False, -1

    left_ok, left_h = validate_avl(node.left, low, node.key)
    if not left_ok:
        return False, -1

    right_ok, right_h = validate_avl(node.right, node.key, high)
    if not right_ok:
        return False, -1

    actual_h = 1 + max(left_h, right_h)
    balanced = abs(left_h - right_h) <= 1
    stored_height_ok = node.height == actual_h

    return balanced and stored_height_ok, actual_h
~~~

Với một cây hợp lệ, hàm thăm mỗi nút một lần, nên thời gian O(n) và stack đệ quy O(h). Nó kiểm tra cả metadata height đang lưu có khớp chiều cao thực tế hay không.

Đây là **validator**, không phải thao tác duy trì cân bằng. Gọi validator sau mỗi thao tác trong một hệ thống lớn sẽ tốn O(n), không phải chi phí chuẩn O(log n) của AVL insert/search.

## 12. Các bất biến cân bằng khác nhau bảo đảm điều gì?

| Họ cây | Bất biến cấu trúc | Bảo đảm chiều cao | Cơ chế cập nhật thường gặp |
|---|---|---|---|
| Perfect | Mọi nút trong có hai con, lá cùng mức | Tối thiểu ở số nút tương ứng | Không phù hợp trực tiếp với cập nhật tùy ý |
| Complete | Các mức đầy, mức cuối lấp trái sang phải | O(log n) | Thường dùng cho heap/mảng, không phải BST map tùy ý |
| AVL | Chênh lệch chiều cao hai cây con mỗi nút ≤ 1 | O(log n), khá chặt | Cập nhật height/BF và xoay |
| Red–Black | Quy tắc màu, không đỏ-đỏ, black-height bằng nhau | ≤ 2 log2(n+1) theo quy ước chuẩn | Recolor và xoay |
| Weight-balanced | Tỷ lệ/kích thước cây con theo ngưỡng của biến thể | O(log n) khi định lý biến thể áp dụng | Cập nhật subtree size, xoay hoặc tái cấu trúc |
| Treap | BST theo key, heap theo priority ngẫu nhiên | O(log n) kỳ vọng | Xoay theo priority |
| B-tree | Giới hạn số khóa/con mỗi nút, lá cùng độ sâu | O(log_B n) mức | Split, merge, borrow/redistribute |

Một bất biến cân bằng hữu ích cần đạt hai điều:

1. **Dễ kiểm tra/cập nhật cục bộ** khi chèn/xóa.
2. **Suy ra được cận chiều cao** đủ tốt từ số nút.

Không phải điều kiện “nhìn cân bằng” bằng mắt là một bất biến có thể chứng minh. Nếu chỉ sửa cây khi nó trông lệch mà không định nghĩa ngưỡng, ta không có bảo đảm complexity.

## 13. Độ phức tạp: tìm kiếm, chèn và xóa

Với cây có h=O(log n):

- Search đi theo một đường từ gốc xuống: O(log n).
- Insert tìm vị trí và cập nhật một số nút trên đường về: O(log n) nếu số lần cập nhật/rotation theo thuật toán được chặn phù hợp.
- Delete tìm nút rồi xử lý thay thế, cập nhật cân bằng: O(log n) ở các cây tự cân bằng tiêu chuẩn.
- Inorder traversal thăm mọi nút: Θ(n), không thể trả toàn bộ n khóa nhanh hơn bậc tuyến tính.

| Thao tác | BST thường | AVL | Red–Black |
|---|---:|---:|---:|
| Search | O(h), worst O(n) | O(log n) worst | O(log n) worst |
| Insert | O(h), worst O(n) | O(log n) worst | O(log n) worst |
| Delete | O(h) + cập nhật | O(log n) worst | O(log n) worst |
| Inorder toàn cây | Θ(n) | Θ(n) | Θ(n) |
| Bộ nhớ metadata/nút | O(1) ngoài liên kết cơ bản, tùy cài đặt | Có thể lưu height/BF | Thường lưu màu |
| Tự bảo đảm h=O(log n) | Không | Có | Có |

Cận O(log n) của AVL/Red–Black tính **toàn bộ thao tác cây** trong mô hình chuẩn, với so sánh khóa O(1) và chi phí cập nhật cục bộ bị chặn. Nếu comparator phải đọc chuỗi dài L, phải cộng chi phí so sánh; nếu cấp phát hoặc I/O có chi phí riêng, cần tính thêm.

## 14. Chọn bất biến theo workload

Không có một loại cây cân bằng tốt nhất cho mọi tình huống.

- **AVL:** cân nhắc khi tra cứu nhiều và muốn chiều cao chặt; cần chấp nhận cập nhật height và tái cân bằng.
- **Red–Black:** lựa chọn tổng quát khi cần ordered map/set với worst-case O(log n) và cập nhật thường xuyên.
- **Weight-balanced:** hữu ích khi kích thước cây con và truy vấn theo thứ hạng quan trọng, nếu thư viện có biến thể phù hợp.
- **Treap:** phù hợp khi muốn cấu trúc đơn giản, split/merge và chấp nhận bảo đảm kỳ vọng.
- **B-tree/B+ tree:** phù hợp lưu trữ ngoài bộ nhớ, cơ sở dữ liệu và truy vấn theo khoảng trên block/trang.
- **Heap hoàn chỉnh:** phù hợp lấy phần tử ưu tiên cao nhất; không thay thế BST nếu cần tìm khóa tùy ý và duyệt thứ tự.

Khi chọn, hãy hỏi:

1. Có cần thứ tự khóa và truy vấn khoảng không?
2. Cần cận **worst-case** hay chấp nhận **expected**?
3. Tỷ lệ đọc so với chèn/xóa là bao nhiêu?
4. Nút nằm trong RAM hay được đọc theo trang/block?
5. Metadata bổ sung và chi phí cấp phát có quan trọng không?
6. Có thư viện đã được kiểm chứng đáp ứng đúng hợp đồng không?

## 15. Các lỗi thường gặp

1. **Đồng nhất balanced với perfect:** cây cân bằng không cần mọi lá cùng độ sâu.
2. **Đồng nhất complete với AVL:** complete nói về cách lấp mức cuối; AVL nói về chênh lệch chiều cao tại mọi nút.
3. **Chỉ nhìn gốc:** một cây có hai nhánh gốc bằng nhau vẫn có thể chứa một cây con lệch sâu bên dưới.
4. **Dùng BF=0 để kết luận cây con nhỏ:** BF chỉ là hiệu hai chiều cao, không phải chiều cao tuyệt đối.
5. **Nhầm height và balance factor:** height là một đại lượng; BF là hiệu hai height.
6. **Quên quy ước cây rỗng/lá:** công thức xoay và validator dễ sai lệch một đơn vị.
7. **Cho rằng một phép xoay luôn đủ:** AVL có bốn trường hợp LL/RR/LR/RL; cần chọn đúng chuỗi xoay.
8. **Không gắn lại gốc cây con sau xoay:** caller phải cập nhật liên kết của cha hoặc root toàn cây.
9. **Cập nhật height sai thứ tự:** sau xoay, cập nhật nút thấp trước rồi nút gốc mới.
10. **Tin rằng xoay làm thay đổi thứ tự inorder:** xoay đúng bảo toàn thứ tự BST.
11. **Cho rằng treap có worst-case logarithmic:** bảo đảm thông thường là kỳ vọng dưới giả định priority ngẫu nhiên.
12. **Dùng một định nghĩa chung cho mọi weight-balanced tree:** ngưỡng và quy tắc phụ thuộc biến thể.
13. **Nhầm B-tree với BST:** B-tree là cây nhiều nhánh, có quy tắc occupancy và phân trang.
14. **Chỉ kiểm tra chiều cao sau khi chèn:** nếu không duy trì bất biến sau từng cập nhật, một lần lệch có thể làm thao tác tiếp theo chậm.
15. **Quên chi phí comparator:** O(log n) phép so sánh không đồng nghĩa O(log n) thời gian nếu mỗi phép so sánh đắt.
16. **Tự cài đặt cây cân bằng cho sản phẩm mà thiếu kiểm thử:** các lỗi con trỏ, màu, height và xử lý xóa rất dễ phá invariant.

## 16. Bài tập tự kiểm tra

**Câu 1.** Một cây nhị phân có n=31 nút. Chiều cao nhỏ nhất có thể theo quy ước đếm cạnh là bao nhiêu? Công thức số nút tối đa ở chiều cao h là gì?

**Câu 2.** Phân biệt cây hoàn hảo và cây hoàn chỉnh. Cây có 6 nút, các mức trên đầy và mức cuối lấp trái sang phải có thể là complete không? Có thể là perfect không?

**Câu 3.** Với AVL, nếu chiều cao cây con trái là 4 và cây con phải là 2, BF theo quy ước left height trừ right height là bao nhiêu? Nút đó có vi phạm AVL không?

**Câu 4.** Một nút AVL có BF=+2 sau chèn vào cây con trái của con trái. Dùng phép xoay nào? Nếu chèn vào cây con phải của con trái thì sao?

**Câu 5.** Vì sao AVL có chiều cao O(log n) dù không yêu cầu hai cây con phải có cùng chiều cao?

**Câu 6.** Nêu ít nhất ba bất biến Red–Black và giải thích trực giác vì sao chúng giới hạn chiều cao.

**Câu 7.** Treap kết hợp bất biến nào của BST và bất biến nào của heap? Bảo đảm chiều cao là worst-case hay expected?

**Câu 8.** Vì sao B-tree thích hợp với lưu trữ theo trang/block hơn BST nhị phân trong nhiều hệ thống cơ sở dữ liệu?

**Câu 9.** Sau xoay trái tại x, thứ tự inorder có thay đổi không? Hãy giải thích bằng các miền khóa A, x, B, y, C.

**Câu 10.** Tại sao hàm validator AVL ở bài có thời gian O(n), dù các thao tác search/insert/delete AVL có thể O(log n)?

**Câu 11.** Một workload đọc nhiều, ít cập nhật và cần đường tìm ngắn; một workload cập nhật nhiều và cần ordered map worst-case O(log n). Hãy nêu loại cây đáng cân nhắc và lý do.

**Câu 12.** Một cây có 1.000.000 nút nhưng h=999.999. Vì sao không thể gọi nó là cây tìm kiếm cân bằng chỉ vì nó vẫn giữ bất biến BST?

### Gợi ý đáp án

1. \(h\ge\lceil\log_2(32)\rceil-1=5-1=4\). Số nút tối đa ở chiều cao h là \(2^{h+1}-1\).
2. Complete: các mức trước mức cuối đầy, mức cuối lấp trái sang phải. Với 6 nút, có thể complete; không perfect vì perfect cần số nút dạng \(2^{h+1}-1\), chẳng hạn 7 ở h=2.
3. BF=4-2=**+2**, vi phạm điều kiện \(|BF|\le1\).
4. **LL:** xoay phải tại nút mất cân bằng. **LR:** xoay trái tại con trái rồi xoay phải tại nút mất cân bằng.
5. Truy hồi số nút tối thiểu \(N(h)=1+N(h-1)+N(h-2)\) tăng theo cấp số nhân kiểu Fibonacci; vì vậy chiều cao tăng logarithmic theo n.
6. Ví dụ: gốc đen; không có hai nút đỏ liên tiếp; mọi đường từ một nút tới lá NIL có cùng black-height; NIL đen. Các đường có black-height bằng nhau và đỏ không nối liền nhau nên đường dài nhất bị chặn bởi khoảng hai lần số nút đen.
7. BST theo key, heap theo priority. Chiều cao O(log n) **kỳ vọng** nếu priority ngẫu nhiên phù hợp; worst-case vẫn O(n).
8. Nút nhiều khóa/con có fanout lớn, giảm số mức và số lần đọc trang; B-tree còn giữ occupancy và lá cùng độ sâu.
9. Không. Trước và sau đều có thứ tự inorder A, x, B, y, C; xoay chỉ thay liên kết để giữ miền khóa đúng.
10. Validator phải thăm mọi nút để xác minh thứ tự, height và BF, nên Θ(n). Search/insert/delete chỉ đi đường cao O(log n) và cập nhật một số nút trên đường đó.
11. Đọc nhiều có thể cân nhắc AVL vì chiều cao chặt; cập nhật thường xuyên với ordered map worst-case có thể cân nhắc Red–Black. Kết quả thực còn phụ thuộc thư viện và workload.
12. Bất biến BST chỉ đảm bảo thứ tự khóa, không giới hạn chiều cao. Cây đó gần như một danh sách liên kết và có thao tác O(n), nên không đạt mục tiêu cân bằng.

## Ghi nhớ

Mục tiêu của cây tìm kiếm cân bằng là **khống chế chiều cao theo số nút**, thường bảo đảm \(h=O(\log n)\), để search/insert/delete theo đường đi của cây có cận O(log n) trong trường hợp xấu nhất. Không cần mọi nhánh bằng nhau tuyệt đối; cần một bất biến cấu trúc đủ mạnh để chứng minh cận chiều cao.

**AVL** giới hạn chênh lệch chiều cao hai cây con tại từng nút; **Red–Black** dùng quy tắc màu và black-height; **weight-balanced** kiểm soát kích thước nhánh theo biến thể; **treap** kết hợp BST với heap priority ngẫu nhiên và có bảo đảm kỳ vọng; **B-tree** dùng nhiều khóa/con và occupancy để giảm số mức khi lưu trữ theo block. Cây perfect/complete mô tả hình dạng cụ thể, không đồng nghĩa với mọi họ BST cân bằng.

Các phép **xoay trái/phải** thay đổi liên kết cục bộ nhưng giữ thứ tự inorder, giúp khôi phục bất biến khi được dùng đúng thuật toán. Khi chọn cấu trúc, hãy xác định cần worst-case hay expected, tỷ lệ đọc/cập nhật, truy vấn thứ tự, bộ nhớ metadata và chi phí I/O; tên gọi “balanced” chỉ có ý nghĩa khi ta biết chính xác **bất biến nào đang được duy trì**.
