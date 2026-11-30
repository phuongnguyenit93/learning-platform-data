# Thực hành kiểm tra phép quay cây, xóa bảng băm và mở rộng mảng động

Kiểm chứng cấu trúc dữ liệu không chỉ là gọi thao tác rồi xem kết quả có vẻ đúng. Một thao tác có thể trả về giá trị mong đợi nhưng vẫn làm hỏng liên kết nội bộ, thứ tự khóa hoặc metadata dùng cho thao tác tiếp theo. Cách kiểm tra đáng tin cậy là xác định **bất biến**, tạo ca kiểm thử nhắm vào ranh giới dễ sai, rồi đối chiếu kết quả với một mô hình tham chiếu đơn giản.

Bài này thực hành ba tình huống thường gặp trong cấu trúc dữ liệu: **phép quay cây AVL**, **xóa phần tử khỏi bảng băm**, và **mở rộng mảng động**. Với cây, ta kiểm tra quan hệ BST, chiều cao và hệ số cân bằng sau các trường hợp LL, RR, LR, RL. Với bảng băm, ta kiểm tra collision chain, tombstone và khả năng tìm phần tử nằm sau một ô đã xóa. Với mảng động, ta kiểm tra size/capacity, sao chép khi tăng dung lượng và chi phí khấu hao của append. Các ví dụ dùng Python để minh họa; trọng tâm là thiết kế kiểm thử và những bất biến cần giữ.

## 1. Mục tiêu thực hành và cách tiếp cận

Ba cấu trúc trong bài có điểm chung: thao tác cục bộ phải bảo toàn quan hệ toàn cục.

- Phép quay cây thay đổi liên kết giữa một số node nhưng phải giữ thứ tự BST và cập nhật chiều cao đúng.
- Xóa bảng băm làm một vị trí trở thành trống hoặc tombstone nhưng không được khiến lookup bỏ sót khóa phía sau.
- Mảng động thay vùng lưu trữ khi capacity đầy nhưng phải giữ nguyên thứ tự và giá trị của mọi phần tử đang tồn tại.

Một bài kiểm thử tốt trả lời được bốn câu hỏi:
1. Trạng thái ban đầu nào được tạo?
2. Thao tác nào được gọi?
3. Kết quả quan sát được là gì?
4. Bất biến nào được kiểm tra ngay sau thao tác?

Đừng chỉ kiểm tra kết quả cuối của một chuỗi dài. Hãy kiểm tra sau từng bước để xác định chính xác thao tác nào làm sai cấu trúc.

## 2. Phân biệt kiểm thử kết quả và kiểm thử bất biến

**Kiểm thử kết quả (example-based test)** kiểm tra đầu ra của một tình huống cụ thể. Ví dụ, chèn 30, 20, 10 vào AVL phải cho root 20 sau phép quay phải.

**Kiểm thử bất biến (invariant test)** kiểm tra cấu trúc nội bộ luôn thỏa các điều kiện cần thiết. Ví dụ:
- Inorder traversal của BST tăng nghiêm ngặt nếu không cho phép khóa trùng.
- Chiều cao node bằng 1 cộng chiều cao lớn nhất của hai cây con.
- Hệ số cân bằng AVL nằm trong [-1,1].
- Bảng băm không làm lookup dừng sai tại tombstone.
- Mảng động luôn có 0 <= size <= capacity.

Hai kiểu kiểm thử bổ sung cho nhau. Đầu ra có thể đúng trong một ca đơn giản dù invariant đã hỏng và lỗi chỉ xuất hiện ở thao tác sau.

## 3. Phép quay cây AVL: bất biến cần giữ

AVL là cây tìm kiếm nhị phân tự cân bằng. Với mỗi node:

\[
balance(node)=height(left)-height(right).
\]

Một cây AVL hợp lệ phải giữ:

1. Mọi khóa ở cây con trái nhỏ hơn khóa node.
2. Mọi khóa ở cây con phải lớn hơn khóa node (giả sử khóa duy nhất).
3. Chiều cao node bằng 1 + max(height(left), height(right)).
4. |balance(node)| <= 1 tại mọi node.
5. Mỗi node có đúng liên kết tới các cây con của nó; không tạo chu trình hoặc làm mất node.

Phép quay thay đổi hình dạng cây nhưng không thay đổi thứ tự inorder. Đây là oracle quan trọng: nếu tập khóa trước và sau quay khác nhau hoặc inorder không còn tăng, phép quay đã sai.

## 4. Bốn trường hợp mất cân bằng LL, RR, LR và RL

Sau insert hoặc delete, một node có thể mất cân bằng. Bốn trường hợp cơ bản:

**LL — Left-Left:** node lệch trái và cây con trái cũng nặng trái. Sửa bằng một phép quay phải.

~~~text
        z                 y
       /                 / \
      y       --->      x   z
     /
    x
~~~

**RR — Right-Right:** node lệch phải và cây con phải cũng nặng phải. Sửa bằng một phép quay trái.

~~~text
    z                       y
     \                     / \
      y       --->        z   x
       \
        x
~~~

**LR — Left-Right:** node lệch trái nhưng cây con trái nặng phải. Quay trái tại con trái, rồi quay phải tại node.

~~~text
        z                  z                 x
       /                  /                 / \
      y       --->       x       --->      y   z
       \                /
        x              y
~~~

**RL — Right-Left:** node lệch phải nhưng cây con phải nặng trái. Quay phải tại con phải, rồi quay trái tại node.

~~~text
    z                    z                       x
     \                    \                     / \
      y       --->         x        --->        z   y
     /                      \
    x                        y
~~~

Bộ kiểm thử tối thiểu phải có cả bốn trường hợp. Chỉ kiểm tra LL và RR sẽ bỏ sót lỗi trong logic quay kép.

## 5. Cài đặt quay phải và quay trái

Khi quay phải tại node y, con trái x trở thành root mới của cây con. Cây con phải của x chuyển thành cây con trái của y. Thứ tự cập nhật chiều cao rất quan trọng: cập nhật node cũ trước, root mới sau.

~~~python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None
        self.height = 1


def height(node):
    return node.height if node is not None else 0


def update_height(node):
    node.height = 1 + max(height(node.left), height(node.right))


def rotate_right(y):
    x = y.left
    if x is None:
        raise ValueError("Right rotation requires a left child")

    transfer = x.right
    x.right = y
    y.left = transfer

    update_height(y)
    update_height(x)
    return x


def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("Left rotation requires a right child")

    transfer = y.left
    y.left = x
    x.right = transfer

    update_height(x)
    update_height(y)
    return y
~~~

Nếu cập nhật chiều cao theo thứ tự ngược, root mới có thể đọc chiều cao cũ của node con và lưu metadata sai. Nếu quên gắn lại root trả về từ rotate vào cha hoặc root toàn cây, phần cây đã quay có thể bị tách khỏi cấu trúc.

Hàm cân bằng dưới đây áp dụng quay đơn hoặc quay kép sau khi chèn. Nó minh họa cách nối các phép quay với thao tác cập nhật đường đi; khi xóa, cũng cần gọi rebalance từ node cha của vị trí bị xóa lên root.

~~~python
def balance_factor(node):
    if node is None:
        return 0
    return height(node.left) - height(node.right)


def rebalance(node):
    update_height(node)
    balance = balance_factor(node)

    if balance > 1:
        if balance_factor(node.left) < 0:
            node.left = rotate_left(node.left)
        return rotate_right(node)

    if balance < -1:
        if balance_factor(node.right) > 0:
            node.right = rotate_right(node.right)
        return rotate_left(node)

    return node


def insert_avl(root, key):
    if root is None:
        return Node(key)
    if key < root.key:
        root.left = insert_avl(root.left, key)
    elif key > root.key:
        root.right = insert_avl(root.right, key)
    else:
        return root  # Quy ước bỏ qua khóa trùng.
    return rebalance(root)
~~~

## 6. Kiểm tra bốn phép quay bằng các ca nhỏ

Các chuỗi insert sau thường tạo ra bốn trường hợp:

| Trường hợp | Thứ tự chèn | Root sau cân bằng |
| --- | --- | ---: |
| LL | 30, 20, 10 | 20 |
| RR | 10, 20, 30 | 20 |
| LR | 30, 10, 20 | 20 |
| RL | 10, 30, 20 | 20 |

Với mỗi trường hợp, kiểm tra:
- Root có khóa 20.
- Inorder traversal là [10, 20, 30].
- Mỗi node có height đúng.
- Mọi balance factor nằm trong [-1,1].
- Số node vẫn bằng 3.

Ví dụ, nếu inorder vẫn đúng nhưng height của node 20 là 1 thay vì 2, phép quay có thể nhìn đúng nhưng thao tác cân bằng tiếp theo sẽ dùng metadata sai.

## 7. Hàm kiểm tra invariant AVL

Hàm kiểm tra nên tính lại chiều cao từ các node thay vì tin vào trường height đang lưu. Nếu chỉ kiểm tra balance factor bằng metadata có sẵn, cùng một lỗi cập nhật height có thể khiến cả implementation lẫn test cùng tin vào giá trị sai.

~~~python
def validate_avl(root):
    seen = set()

    def visit(node, lower, upper):
        if node is None:
            return 0, []

        identity = id(node)
        if identity in seen:
            raise AssertionError("Cycle or shared node inside one tree")
        seen.add(identity)

        if lower is not None and not lower < node.key:
            raise AssertionError("BST lower-bound violation")
        if upper is not None and not node.key < upper:
            raise AssertionError("BST upper-bound violation")

        left_height, left_keys = visit(node.left, lower, node.key)
        right_height, right_keys = visit(node.right, node.key, upper)

        expected_height = 1 + max(left_height, right_height)
        if node.height != expected_height:
            raise AssertionError("Stored height is incorrect")

        if abs(left_height - right_height) > 1:
            raise AssertionError("AVL balance violation")

        return expected_height, left_keys + [node.key] + right_keys

    height_value, ordered_keys = visit(root, None, None)
    return height_value, ordered_keys
~~~

Trong cây có parent pointer, cần kiểm tra thêm quan hệ parent-child hai chiều. Nếu implementation cho phép khóa trùng, thay điều kiện lower/upper bằng quy ước duplicate cụ thể, chẳng hạn đẩy khóa bằng nhau sang một phía hoặc lưu count trong node.

Có thể chạy bốn chuỗi chèn trong cùng một test. Hàm validator tính lại chiều cao từ cấu trúc và kiểm tra metadata đã lưu:

~~~python
rotation_cases = [
    [30, 20, 10],  # LL
    [10, 20, 30],  # RR
    [30, 10, 20],  # LR
    [10, 30, 20],  # RL
]

for sequence in rotation_cases:
    root = None
    for key in sequence:
        root = insert_avl(root, key)

    actual_height, ordered = validate_avl(root)
    assert root.key == 20
    assert ordered == [10, 20, 30]
    assert actual_height == 2
~~~

## 8. Kiểm thử xóa trong AVL

Xóa node có thể làm chiều cao của một hoặc nhiều tổ tiên giảm, vì vậy cần đi ngược từ vị trí xóa lên root và cân bằng lại mọi node bị ảnh hưởng.

Các ca nên có:
- Xóa lá.
- Xóa node chỉ có một con.
- Xóa node có hai con.
- Xóa root.
- Xóa khóa không tồn tại.
- Xóa liên tiếp nhiều khóa khiến cây mất cân bằng ở nhiều mức.
- Xóa làm xuất hiện trường hợp LL, RR, LR hoặc RL.

Sau mỗi lần xóa, so sánh inorder với một tập tham chiếu đã xóa cùng khóa. Đồng thời chạy validate_avl. Một ca xóa root đơn giản không đủ để chứng minh logic rebalance nhiều tổ tiên đúng.

## 9. Bảng băm: hai cách xử lý collision phổ biến

Collision xảy ra khi nhiều khóa ánh xạ tới cùng bucket hoặc cùng vị trí probe.

Hai cách phổ biến:

**Separate chaining**
- Mỗi bucket chứa một danh sách hoặc cấu trúc con.
- Các khóa cùng bucket nằm trong cùng chain.
- Xóa một entry khỏi chain không làm thay đổi đường tìm kiếm của bucket khác.

**Open addressing**
- Mọi entry nằm trực tiếp trong mảng slot.
- Khi slot ban đầu bị chiếm, lookup thử các vị trí tiếp theo theo probe sequence.
- Xóa phải bảo toàn khả năng tìm các khóa đã được đặt phía sau slot đó.

Không được dùng cùng một quy tắc xóa cho cả hai loại. Với chaining, có thể gỡ node khỏi chain. Với open addressing, xóa slot thành EMPTY có thể làm lookup dừng quá sớm.

## 10. Xóa trong separate chaining

Với chaining, lookup tính bucket rồi duyệt chain để tìm khóa. Xóa cần tìm entry trong chain và bỏ liên kết tới node đó.

Các ca kiểm thử:
- Xóa node đầu chain.
- Xóa node giữa chain.
- Xóa node cuối chain.
- Xóa khóa duy nhất trong bucket.
- Xóa khóa không tồn tại.
- Nhiều khóa có cùng hash.
- Xóa một khóa rồi xác nhận các khóa còn lại trong chain vẫn tìm được.

Nếu chain là linked list đơn, xóa cần giữ con trỏ previous/current. Xóa node đầu phải cập nhật head; nếu quên, node đầu cũ vẫn là điểm bắt đầu và entry bị xóa có thể vẫn xuất hiện.

## 11. Xóa trong open addressing: vì sao cần tombstone?

Trong linear probing, lookup bắt đầu ở vị trí hash(key) rồi đi lần lượt cho tới khi:
- Tìm thấy key: trả kết quả.
- Gặp slot EMPTY chưa từng được dùng: có thể kết luận key không tồn tại.
- Gặp slot DELETED/tombstone: tiếp tục probe, vì key cần tìm có thể nằm phía sau.

Giả sử các khóa A, B, C cùng probe qua các slot 2, 3, 4:

~~~text
Trước xóa:
slot:   0  1  2  3  4  5
        .  .  A  B  C  .

Xóa B:
slot:   0  1  2  X  4  5
        .  .  A  DEL C  .

Lookup C:
bắt đầu ở 2 -> A -> DEL -> C
~~~

Nếu đổi slot 3 thành EMPTY, lookup C sẽ dừng ở slot 3 và trả “không có”, dù C vẫn ở slot 4. Tombstone ghi nhận rằng probe chain đã đi qua vị trí này và lookup phải tiếp tục.

## 12. Lookup và insert phải hiểu tombstone đúng cách

Quy tắc lookup:
- EMPTY: dừng, key không tồn tại.
- DELETED: tiếp tục.
- OCCUPIED với key trùng: tìm thấy.
- OCCUPIED với key khác: tiếp tục probe.

Quy tắc insert tinh tế hơn:
- Có thể nhớ tombstone đầu tiên để tái sử dụng.
- Nhưng phải tiếp tục probe cho đến khi gặp EMPTY hoặc tìm thấy chính key đó.
- Nếu dừng ngay ở tombstone và chèn duplicate, cùng một key có thể xuất hiện hai lần ở phía sau.

Ví dụ:
~~~text
slot 2: key K
slot 3: DELETED
slot 4: key K? (nếu logic trước đó đã tạo duplicate)
~~~

Một implementation đúng khi insert K phải tiếp tục tìm và phát hiện K ở slot 4 trước khi dùng tombstone ở slot 3.

## 13. Ví dụ bảng băm linear probing có tombstone

Đoạn mã sau minh họa bảng băm cố định kích thước, dùng linear probing. Nó không tự resize; mục đích là làm rõ semantics EMPTY và DELETED.

~~~python
_EMPTY = object()
_DELETED = object()


class LinearProbingMap:
    def __init__(self, capacity=8):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._slots = [_EMPTY] * capacity
        self._size = 0
        self._tombstones = 0

    def _find(self, key, for_insert=False):
        capacity = len(self._slots)
        first_deleted = None
        start = hash(key) % capacity

        for step in range(capacity):
            index = (start + step) % capacity
            slot = self._slots[index]

            if slot is _EMPTY:
                if for_insert and first_deleted is not None:
                    return first_deleted, False
                return index, False

            if slot is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            stored_key, _ = slot
            if stored_key == key:
                return index, True

        if for_insert and first_deleted is not None:
            return first_deleted, False
        return None, False

    def get(self, key, default=None):
        index, found = self._find(key)
        if not found:
            return default
        return self._slots[index][1]

    def put(self, key, value):
        index, found = self._find(key, for_insert=True)
        if index is None:
            raise OverflowError("hash table is full")

        if found:
            self._slots[index] = (key, value)
            return

        if self._slots[index] is _DELETED:
            self._tombstones -= 1
        self._slots[index] = (key, value)
        self._size += 1

    def delete(self, key):
        index, found = self._find(key)
        if not found:
            return False

        self._slots[index] = _DELETED
        self._size -= 1
        self._tombstones += 1
        return True

    def __len__(self):
        return self._size
~~~

Trong implementation production, cần resize hoặc rehash khi load factor hiệu dụng cao. Load factor hiệu dụng có thể tính cả tombstone: (size + tombstones) / capacity. Rehash tạo bảng mới chỉ chứa entry còn sống, loại tombstone và khôi phục probe chain gọn hơn.

## 14. Ca kiểm thử cho xóa bảng băm

Với capacity 8, các khóa số nguyên 0 và 8 có cùng vị trí bắt đầu theo phép hash modulo 8 trong Python thông thường cho số nguyên không âm.

~~~python
table = LinearProbingMap(capacity=8)
table.put(0, "zero")
table.put(8, "eight")

assert table.get(0) == "zero"
assert table.get(8) == "eight"

assert table.delete(0) is True
assert table.get(0) is None
assert table.get(8) == "eight"

table.put(16, "sixteen")
assert table.get(8) == "eight"
assert table.get(16) == "sixteen"
assert len(table) == 2
~~~

Các ca bổ sung:
- Xóa khóa không tồn tại không làm size thay đổi.
- Xóa cùng khóa hai lần: lần đầu thành công, lần sau trả false.
- Chèn lại khóa đã xóa.
- Chèn khóa đã tồn tại sau một tombstone; không tạo duplicate.
- Bảng đầy không có tombstone: insert báo đầy.
- Bảng không còn EMPTY nhưng còn tombstone: insert có thể tái sử dụng tombstone.
- Nhiều khóa va chạm liên tiếp rồi xóa ở đầu, giữa và cuối probe chain.

## 15. Bất biến của bảng băm

Với open addressing:
1. size bằng số slot OCCUPIED.
2. tombstones bằng số slot DELETED.
3. size + tombstones không vượt capacity.
4. Mọi key đang lưu phải được lookup tìm thấy theo probe sequence.
5. Lookup chỉ dừng ở EMPTY, không dừng ở DELETED.
6. Insert không tạo hai entry có cùng key.
7. Rehash giữ nguyên toàn bộ cặp key/value còn sống.

Với separate chaining:
1. Mỗi entry thuộc đúng một bucket theo hash hiện tại.
2. Tổng số node trong mọi chain bằng size.
3. Không node nào xuất hiện hai lần hoặc tạo chu trình ngoài ý muốn.
4. Xóa một node không làm mất các node còn lại.
5. Rehash phân phối lại mọi entry theo capacity mới.

Nên kiểm tra invariant sau mỗi insert, update, delete và rehash trong test. Đặc biệt, không chỉ so sánh size; lookup tất cả key còn sống mới phát hiện được lỗi bị đứt probe chain.

## 16. Mảng động: size khác capacity

Mảng động có hai đại lượng:
- size: số phần tử đang tồn tại.
- capacity: số slot đã cấp phát.

Bất biến cơ bản:

\[
0\le size\le capacity.
\]

Các phần tử hợp lệ nằm trong đoạn [0,size). Vùng [size,capacity) là slot dự trữ, không được xem là dữ liệu.

Khi append:
- Nếu size < capacity, ghi vào slot size rồi tăng size.
- Nếu size = capacity, cấp phát vùng mới lớn hơn, sao chép phần tử đang tồn tại, rồi append.

Nếu capacity tăng theo hệ số g > 1, append có O(1) khấu hao. Một lần resize riêng lẻ vẫn có thể tốn O(n) do sao chép.

## 17. Mở rộng capacity và chi phí khấu hao

Một chiến lược thường dùng là nhân đôi capacity:

~~~text
capacity: 4 -> 8 -> 16 -> 32 -> 64
size:     0 ... 4 ... 8 ... 16 ...
~~~

Khi append vượt capacity:
1. Tạo vùng mới có capacity lớn hơn.
2. Sao chép size phần tử cũ.
3. Thay tham chiếu vùng lưu trữ.
4. Ghi phần tử mới và tăng size.

Với doubling, tổng số lần sao chép qua n lần append bị chặn bởi một cấp số nhân:

\[
1+2+4+\cdots+2^k < 2n.
\]

Vì vậy tổng chi phí append n phần tử là O(n), trung bình khấu hao O(1) mỗi append. Không có nghĩa mọi append đều O(1): append đúng lúc resize có thể O(n).

Nếu tăng capacity theo một lượng cố định, ví dụ cộng thêm 10 slot, tổng lượng sao chép có thể là O(n²). Hệ số tăng g lớn giảm số lần resize nhưng để lại nhiều slot trống hơn; g nhỏ tiết kiệm capacity nhưng tăng tần suất sao chép.

## 18. Co capacity và tránh dao động liên tục

Nếu mảng chỉ giảm capacity đúng lúc size vừa giảm một slot dưới ngưỡng đầy, rồi lại tăng ngay ở append tiếp theo, hệ thống có thể liên tục copy qua lại. Đây là hiện tượng thrashing.

Một chính sách hysteresis thường dùng:
- Tăng gấp đôi khi size == capacity.
- Chỉ giảm capacity khi size <= capacity / 4.
- Khi giảm, đặt capacity khoảng một nửa, nhưng không thấp hơn minimum capacity.

Khoảng cách giữa ngưỡng tăng và giảm giúp tránh resize liên tục khi size dao động quanh một ranh giới.

Không phải mọi dynamic array đều tự shrink. Một số thư viện chỉ tăng capacity và giữ bộ nhớ sau khi pop để append sau nhanh hơn. Hãy xem contract của container thay vì giả định pop sẽ trả bộ nhớ ngay.

## 19. Ví dụ DynamicArray và ca kiểm thử ranh giới

~~~python
class DynamicArray:
    MIN_CAPACITY = 4

    def __init__(self):
        self._data = [None] * self.MIN_CAPACITY
        self._size = 0

    @property
    def size(self):
        return self._size

    @property
    def capacity(self):
        return len(self._data)

    def append(self, value):
        if self._size == self.capacity:
            new_capacity = max(self.MIN_CAPACITY, self.capacity * 2)
            new_data = [None] * new_capacity
            for index in range(self._size):
                new_data[index] = self._data[index]
            self._data = new_data

        self._data[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty array")

        self._size -= 1
        value = self._data[self._size]
        self._data[self._size] = None

        if (
            self.capacity > self.MIN_CAPACITY
            and self._size <= self.capacity // 4
        ):
            new_capacity = max(
                self.MIN_CAPACITY,
                self.capacity // 2,
            )
            self._data = self._data[:new_capacity]

        return value

    def __getitem__(self, index):
        if index < 0:
            index += self._size
        if not 0 <= index < self._size:
            raise IndexError("array index out of range")
        return self._data[index]


array = DynamicArray()
for value in range(5):
    array.append(value)

assert array.size == 5
assert array.capacity == 8
assert [array[i] for i in range(array.size)] == [0, 1, 2, 3, 4]

assert array.pop() == 4
assert array.pop() == 3
assert array.pop() == 2
assert array.size == 2
assert array.capacity == 4
assert [array[i] for i in range(array.size)] == [0, 1]
~~~

Ví dụ này dùng capacity tối thiểu 4 và shrink khi size <= capacity/4. Slot ngoài size được gán None để bỏ tham chiếu tới object cũ, giúp garbage collector có thể thu hồi object nếu không còn tham chiếu khác. None là giá trị hợp lệ trong phần tử đang dùng; size mới quyết định slot nào có dữ liệu.

## 20. Ma trận kiểm thử, kiểm thử đối chiếu và câu hỏi tự kiểm tra

### Ma trận ca kiểm thử

| Cấu trúc | Ca bình thường | Ca biên | Bất biến phải kiểm tra |
| --- | --- | --- | --- |
| AVL rotation | LL, RR, LR, RL | cây rỗng, một node, quay thiếu child | BST order, height, balance, node count |
| AVL delete | xóa lá và node hai con | xóa root, khóa không tồn tại, rebalance nhiều mức | Inorder, height, balance |
| Hash chaining | thêm/tìm/xóa trong chain | xóa head, middle, tail, bucket rỗng | Tổng entry, liên kết chain |
| Hash open addressing | collision và lookup | tombstone ở đầu probe, bảng đầy, chèn lại | Lookup mọi key sống, size, tombstone count |
| Dynamic array | append/pop thông thường | capacity vừa đầy, rỗng, shrink threshold | size, capacity, thứ tự phần tử |

### Kiểm thử đối chiếu

Với AVL, dùng set hoặc sorted list làm mô hình tham chiếu: sau mỗi insert/delete, so sánh inorder với các khóa tham chiếu đã sắp xếp.

Với hash map, dùng dict chuẩn làm oracle: sau mỗi put/delete, so sánh kết quả get và số phần tử. Tạo khóa có hash giống nhau để ép collision; không chỉ dùng các khóa tình cờ phân tán đều.

Với dynamic array, dùng Python list làm oracle: chạy cùng chuỗi append/pop/get rồi so sánh size và từng phần tử. Theo dõi capacity riêng để xác nhận resize xảy ra đúng ngưỡng.

Property-based testing có thể sinh ngẫu nhiên chuỗi thao tác, nhưng cần seed cố định khi tái hiện lỗi. Khi một chuỗi dài thất bại, rút gọn chuỗi thành ví dụ nhỏ nhất có thể tái hiện lỗi.

### Câu hỏi tự kiểm tra

1. Vì sao phép quay cây phải giữ nguyên inorder traversal?
2. LL và RR được sửa bằng phép quay nào?
3. LR và RL cần bao nhiêu phép quay và theo thứ tự nào?
4. Vì sao phải cập nhật height của node cũ trước root mới sau rotation?
5. Vì sao kiểm tra BST order chưa đủ để chứng minh AVL hợp lệ?
6. Xóa trong separate chaining khác xóa trong open addressing như thế nào?
7. Vì sao không thể đổi slot đã xóa thành EMPTY trong linear probing?
8. Lookup phải xử lý tombstone ra sao?
9. Vì sao insert phải tiếp tục probe sau khi gặp tombstone?
10. Load factor hiệu dụng nên tính tombstone như thế nào?
11. Bất biến size và capacity của dynamic array là gì?
12. Vì sao doubling cho append O(1) khấu hao nhưng một append riêng lẻ vẫn có thể O(n)?
13. Vì sao tăng capacity bằng một lượng cố định có thể tạo tổng chi phí O(n²)?
14. Hysteresis giúp tránh hiện tượng nào khi shrink/grow?
15. Vì sao cần differential testing với cấu trúc tham chiếu?
16. Những ca nào phải có trong test suite trước khi tin một implementation?

**Ghi nhớ:** Kiểm thử cây phải xác minh cả thứ tự BST, chiều cao và balance factor sau LL, RR, LR, RL và sau xóa. Xóa trong open addressing cần tombstone để lookup tiếp tục qua vị trí đã xóa; insert phải tiếp tục dò để tránh tạo duplicate. Mảng động phải giữ 0 <= size <= capacity, sao chép đủ phần tử khi tăng capacity và dùng ngưỡng shrink có hysteresis nếu hỗ trợ co. Hãy kết hợp ca ví dụ, kiểm tra invariant sau từng thao tác và differential/property-based testing để phát hiện lỗi cấu trúc.

