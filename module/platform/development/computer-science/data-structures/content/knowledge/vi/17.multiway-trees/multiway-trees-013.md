# Kiểm tra bất biến cây nhiều nhánh sau chuỗi cập nhật

Một cây nhiều nhánh có thể vẫn chứa đủ các khóa sau một thao tác chèn hoặc xóa nhưng đã bị sai cấu trúc: một nút có quá ít khóa, số con không khớp số khóa, một cây con nằm sai khoảng, hoặc các lá không còn ở cùng độ sâu. Những lỗi này có thể không xuất hiện ngay trong một truy vấn tìm kiếm đơn lẻ; chúng thường chỉ bộc lộ sau nhiều lần cập nhật.

Với B-tree, tính đúng đắn được bảo vệ bởi một tập bất biến phải đúng **sau mỗi thao tác cập nhật đã hoàn tất**. Vì vậy, kiểm tra không chỉ là chạy vài truy vấn mẫu. Ta cần xác minh occupancy, thứ tự khóa, quan hệ số khóa–số con, độ sâu lá, tính chất cây và tính nhất quán của metadata. Sau đó, cần so sánh nội dung cây với một mô hình tham chiếu để phát hiện trường hợp cấu trúc hợp lệ nhưng bị mất hoặc nhân đôi khóa.

Bài thuộc chương **Cây nhiều nhánh** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này dùng B-tree theo quy ước **minimum degree t** làm mô hình cụ thể để trình bày cách kiểm tra bất biến sau một chuỗi insert/delete, cách thiết kế validator và cách kiểm thử dựa trên mô hình tham chiếu.

## 1. Phạm vi và quy ước B-tree

Tài liệu dùng B-tree với minimum degree t, trong đó t là số nguyên và t >= 2. Khóa trong mỗi nút là duy nhất và được sắp tăng theo cùng một phép so sánh. Cây rỗng được biểu diễn bằng root = None.

Với B-tree minimum degree t:

| Thuộc tính | Quy tắc |
| --- | --- |
| Số khóa tối đa trong mọi nút | 2t - 1 |
| Số khóa tối thiểu trong nút không phải gốc | t - 1 |
| Số khóa tối thiểu trong gốc không rỗng | 1 |
| Số con tối đa của nút trong | 2t |
| Số con tối thiểu của nút trong không phải gốc | t |
| Số con tối thiểu của gốc nếu là nút trong | 2 |
| Số con của nút có k khóa nếu là nút trong | Chính xác k + 1 |
| Độ sâu của mọi lá | Bằng nhau |

**Gốc có ngoại lệ occupancy.** Gốc không cần có ít nhất t-1 khóa; gốc không rỗng chỉ cần có ít nhất một khóa. Nếu gốc là nút trong, nó phải có ít nhất hai con. Nếu sau xóa gốc không còn khóa và chỉ có một con, con đó trở thành gốc mới. Nếu gốc rỗng và không có con, cây trở thành cây rỗng.

Các bất biến ở đây mô tả B-tree chuẩn. B+ tree có thể dùng quy tắc separator, record và liên kết lá khác nhau; nếu kiểm tra B+ tree, cần viết validator theo đúng biến thể thay vì áp dụng máy móc quy tắc này.

## 2. Những bất biến cần kiểm tra

Một validator đầy đủ cần kiểm tra đồng thời các nhóm sau.

### 2.1. Occupancy: số khóa trong mỗi nút

Gọi k là số khóa của nút:

- Mọi nút có k <= 2t-1.
- Nút không phải gốc có k >= t-1.
- Gốc của cây không rỗng có k >= 1.
- Khóa trong một nút phải tăng nghiêm ngặt theo chính sách khóa duy nhất.

Nút có ít khóa hơn giới hạn tối thiểu là **underflow**. Nút có nhiều khóa hơn giới hạn tối đa là **overflow**. Một thao tác cập nhật chỉ được xem là hoàn tất khi các tình trạng này đã được xử lý.

### 2.2. Arity: số con phải bằng số khóa cộng một

Nút lá có 0 con. Nút trong có k khóa phải có chính xác k+1 con. Ví dụ:

~~~text
[20]                 có 2 con
[20 | 40]            có 3 con
[10 | 30 | 50]       có 4 con
~~~

Không chấp nhận nút trong có ít hoặc nhiều hơn k+1 con. Mỗi cây con tương ứng với một khoảng giữa các khóa phân cách.

### 2.3. Thứ tự khóa và cận của cây con

Với nút có các khóa k1 < k2 < ... < km, các cây con phải nằm trong những khoảng tương ứng:

- C0: mọi khóa nhỏ hơn k1.
- Ci: mọi khóa nằm giữa ki và k(i+1).
- Cm: mọi khóa lớn hơn km.

Các cận từ tổ tiên cũng phải được giữ. Không thể chỉ kiểm tra khóa con trực tiếp với khóa cha gần nhất; một hậu duệ có thể nằm đúng khoảng của cha trực tiếp nhưng vi phạm cận của một nút tổ tiên.

### 2.4. Balance: mọi lá ở cùng độ sâu

Tất cả lá phải có cùng số cạnh tính từ gốc. Nếu một lá ở độ sâu 3 và lá khác ở độ sâu 4, cây không phải B-tree hợp lệ, ngay cả khi occupancy và thứ tự khóa đều đúng.

### 2.5. Cấu trúc phải thực sự là cây

Một nút không được tạo chu trình qua các con, và một nút không được đồng thời xuất hiện dưới hai cha khác nhau. Khi duyệt, validator nên ghi nhận identity của mỗi nút đã gặp. Nếu gặp lại cùng một object, cấu trúc có chu trình hoặc dùng chung nút và phải bị từ chối.

### 2.6. Metadata tùy chọn

Nếu implementation lưu thêm thông tin, cần kiểm tra chúng nhất quán:

- Parent pointer phải trỏ về đúng nút cha.
- Subtree size phải bằng tổng số khóa trong toàn bộ cây con.
- Các bộ đếm khóa hoặc số phần tử ở gốc phải khớp với số khóa thật.
- Nếu có leaf links như B+ tree, liên kết lá phải theo đúng thứ tự và không bỏ sót/lặp nút.

Validator chỉ kiểm tra các trường mà implementation thực sự lưu; không được giả định metadata tồn tại nếu node không có trường đó.

## 3. Vì sao phải kiểm tra sau mỗi cập nhật?

Một B-tree thường thay đổi cấu trúc theo nhiều bước nội bộ. Ví dụ, chèn vào nút đầy có thể split nút, đẩy khóa giữa lên cha, rồi tiếp tục split cha nếu cha cũng đầy. Xóa có thể borrow từ anh em hoặc merge với anh em; việc merge có thể làm cha underflow và lan lên gốc.

Nếu chỉ kiểm tra ở cuối một chuỗi dài, khi phát hiện sai sẽ khó xác định thao tác nào làm hỏng bất biến. Kiểm tra sau mỗi thao tác hoàn tất giúp thu hẹp lỗi:

~~~text
Tạo cây rỗng
   |
insert(k1)
   |
Kiểm tra toàn bộ bất biến
   |
insert(k2)
   |
Kiểm tra toàn bộ bất biến
   |
delete(k3)
   |
Kiểm tra toàn bộ bất biến
   |
... tiếp tục chuỗi cập nhật
~~~

Cần phân biệt hai thời điểm:

- **Trong khi thao tác đang chạy:** trạng thái trung gian có thể tạm thời có overflow/underflow nếu thuật toán cho phép; trạng thái đó chưa phải cây hoàn chỉnh để công khai cho caller.
- **Sau khi thao tác kết thúc thành công:** mọi bất biến B-tree phải đúng.
  
Nếu thao tác thất bại hoặc bị hủy, implementation phải có hợp đồng rõ: rollback về trạng thái cũ, hoặc báo lỗi mà không để lộ một cây nửa cập nhật. Đây là yêu cầu về tính nguyên tử của cập nhật.

## 4. Kiểm tra occupancy và root exception

Với t = 2, mỗi nút không phải gốc có từ 1 đến 3 khóa. Gốc không rỗng có từ 1 đến 3 khóa. Với t = 3, nút không phải gốc có từ 2 đến 5 khóa.

Ví dụ t = 3:

~~~text
Nút không phải gốc hợp lệ: [10 | 20]
Nút không phải gốc không hợp lệ: [10]
Nút không phải gốc hợp lệ: [10 | 20 | 30 | 40 | 50]
Nút quá đầy: [10 | 20 | 30 | 40 | 50 | 60]
~~~

Gốc có thể có ít khóa hơn nút thường. Ví dụ t = 3, gốc lá chứa một khóa là hợp lệ. Một validator áp dụng min keys = t-1 cho cả gốc sẽ từ chối nhầm cây hợp lệ.

### 4.1. Gốc rỗng sau khi xóa

Sau một chuỗi merge, gốc có thể mất khóa cuối cùng. Nếu gốc còn một con, con đó phải được nâng lên làm gốc:

~~~text
Trước:
             []
            /
         [10 | 20 | 30]

Sau:
         [10 | 20 | 30]
~~~

Không nên giữ một gốc có 0 khóa và một con duy nhất nếu quy ước biểu diễn chuẩn yêu cầu rút gọn gốc. Nếu không còn khóa và con nào, root phải trở thành None.

## 5. Kiểm tra số con và thứ tự các khoảng

Với một nút có m khóa, danh sách con phải có m+1 phần tử. Thứ tự của các con là quan trọng: con thứ i phải chứa khóa trong khoảng được xác định bởi các separator kề nó.

Ví dụ:

~~~text
                 [20 | 50]
                /    |    \
               C0    C1    C2
~~~

Điều kiện:

- C0 chỉ chứa khóa < 20.
- C1 chỉ chứa khóa trong (20, 50).
- C2 chỉ chứa khóa > 50.

Cây con C1 không được chứa 55, dù 55 có thể lớn hơn một khóa nào đó ở sâu trong C1. Tất cả khóa trong C1 phải nằm trong khoảng của cả hai separator ở nút cha.

### 5.1. Cận truyền xuống

Khi validator đi xuống C0, cận trên là 20. Khi đi xuống C1, cận dưới là 20 và cận trên là 50. Khi đi xuống C2, cận dưới là 50. Cận từ tổ tiên bên trên tiếp tục được giữ và kết hợp với cận mới.

Cách làm này kiểm tra thứ tự toàn cục và phát hiện lỗi sâu trong cây mà so sánh cục bộ không phát hiện được.

## 6. Kiểm tra độ sâu lá

Validator giữ một giá trị leaf_depth dùng chung:

1. Khi gặp lá đầu tiên, ghi lại depth của lá đó.
2. Khi gặp mỗi lá tiếp theo, so sánh depth với giá trị đã ghi.
3. Nếu khác nhau, cây vi phạm bất biến cân bằng.

Ví dụ:

~~~text
                 [40]
                /    \
             [20]    [60]
             /  \    /  \
           [10] [30][50] [70]
~~~

Tất cả lá ở độ sâu 2.

Phản ví dụ chỉ sai độ sâu:

~~~text
                    [40]
                   /    \
                [20]    [60]
                /  \    /  \
              [10][30][50] [70]
                           /  \
                         [65] [80]
~~~

Với t = 2, các nút trong đều có một khóa và hai con; khóa cũng nằm đúng khoảng. Nhưng các lá 10, 30, 50 ở độ sâu 2, còn 65 và 80 ở độ sâu 3. Validator phải từ chối cây này.

## 7. Validator B-tree bằng Python

Ví dụ dưới đây dùng node có hai danh sách:

- keys: các khóa trong nút, tăng nghiêm ngặt.
- children: danh sách cây con; rỗng nếu node là lá.

Validator kiểm tra occupancy, arity, thứ tự khóa toàn cục, leaf depth và identity của node. Nếu node có parent pointer hoặc subtree_size, nó cũng kiểm tra hai metadata đó.

~~~python
_UNBOUNDED = object()


class BNode:
    def __init__(self, keys=None, children=None, parent=None):
        self.keys = [] if keys is None else keys
        self.children = [] if children is None else children
        self.parent = parent


def validate_btree(root, t):
    if not isinstance(t, int) or isinstance(t, bool) or t < 2:
        raise ValueError("minimum degree t phải là số nguyên >= 2")

    if root is None:
        return True

    seen = set()
    leaf_depth = None

    def visit(node, is_root, depth, lower, upper, expected_parent):
        nonlocal leaf_depth

        if node is None:
            return (False, 0)

        # Phát hiện chu trình hoặc cùng một node được gắn dưới hai cha.
        identity = id(node)
        if identity in seen:
            return (False, 0)
        seen.add(identity)

        if not isinstance(node.keys, list):
            return (False, 0)
        if not isinstance(node.children, list):
            return (False, 0)

        keys = node.keys
        children = node.children
        key_count = len(keys)

        # 1. Occupancy và ngoại lệ của root.
        if key_count > 2 * t - 1:
            return (False, 0)

        if is_root:
            if key_count < 1:
                return (False, 0)
        elif key_count < t - 1:
            return (False, 0)

        # 2. Parent pointer, nếu implementation có lưu.
        if hasattr(node, "parent") and node.parent is not expected_parent:
            return (False, 0)

        # 3. Khóa trong node phải tăng nghiêm ngặt và nằm trong cận.
        try:
            for i in range(1, key_count):
                if not (keys[i - 1] < keys[i]):
                    return (False, 0)

            for key in keys:
                if lower is not _UNBOUNDED and not (lower < key):
                    return (False, 0)
                if upper is not _UNBOUNDED and not (key < upper):
                    return (False, 0)
        except (TypeError, ValueError):
            return (False, 0)

        # 4. Lá phải cùng độ sâu.
        if len(children) == 0:
            if leaf_depth is None:
                leaf_depth = depth
            elif leaf_depth != depth:
                return (False, 0)

            subtree_size = key_count
            if (
                hasattr(node, "subtree_size")
                and node.subtree_size != subtree_size
            ):
                return (False, 0)
            return (True, subtree_size)

        # 5. Nút trong k khóa phải có đúng k+1 con.
        if len(children) != key_count + 1:
            return (False, 0)

        if is_root:
            if len(children) < 2:
                return (False, 0)
        elif len(children) < t:
            return (False, 0)

        # 6. Kiểm tra từng cây con với cận separator và cận tổ tiên.
        total_keys = key_count

        for i, child in enumerate(children):
            child_lower = lower if i == 0 else keys[i - 1]
            child_upper = upper if i == key_count else keys[i]

            child_ok, child_size = visit(
                child,
                False,
                depth + 1,
                child_lower,
                child_upper,
                node,
            )
            if not child_ok:
                return (False, 0)

            total_keys += child_size

        if (
            hasattr(node, "subtree_size")
            and node.subtree_size != total_keys
        ):
            return (False, 0)

        return (True, total_keys)

    valid, _ = visit(root, True, 0, _UNBOUNDED, _UNBOUNDED, None)
    return valid
~~~

### 7.1. Phạm vi của validator

Validator giả định:

- Khóa có thể so sánh bằng toán tử nhỏ hơn một cách ổn định.
- Khóa không trùng.
- Cây rỗng là root = None.
- Node dùng list cho keys và children.
- Parent pointer, nếu có, phải dùng None cho parent của root.
- Subtree size, nếu có, đếm tổng số khóa trong cây con, không phải số node.

Nếu dùng comparator tùy chỉnh, khóa tổng hợp hoặc chính sách duplicate khác, phải thay điều kiện so sánh và cận tương ứng. Validator này kiểm tra cấu trúc B-tree; nó không thay thế việc kiểm tra kết quả nghiệp vụ của API.

### 7.2. Độ phức tạp validator

Gọi N là số node và n là tổng số khóa:

- Mỗi node được thăm đúng một lần nếu cây hợp lệ.
- Mỗi khóa được kiểm tra thứ tự và cận.
- Mỗi liên kết con được duyệt một lần.
- Thời gian O(N+n), thường viết O(n) vì N <= n+1 với cây không rỗng.
- Bộ nhớ phụ O(N) cho tập identity đã thăm và O(h) cho call stack.

Với B-tree hợp lệ, h = O(log_t n). Với cấu trúc hỏng có chu trình, tập identity giúp dừng khi gặp lại node thay vì đệ quy vô hạn. Nếu xử lý input không tin cậy có thể có cây sâu bất thường, nên cân nhắc validator lặp để tránh giới hạn đệ quy.

## 8. Validator không đủ: cần mô hình tham chiếu

Một cây có thể thỏa tất cả bất biến nhưng vẫn chứa sai tập khóa. Ví dụ, trong quá trình merge, code có thể vô tình bỏ mất một khóa; cây còn lại có thể vẫn đúng occupancy, arity, order và leaf depth.

Vì vậy, sau mỗi thao tác cần so sánh nội dung với một mô hình đơn giản độc lập, chẳng hạn Python set hoặc sorted list.

Với chính sách khóa duy nhất:

- insert(k): thêm k vào mô hình tham chiếu.
- delete(k): xóa k nếu tồn tại.
- search(k): kết quả phải khớp với mô hình.
- inorder(): phải bằng danh sách khóa tham chiếu đã sắp xếp.

Mô hình tham chiếu không cần có hiệu năng cao. Mục đích của nó là cung cấp kết quả đúng dễ tin cậy để đối chiếu với B-tree.

### 8.1. Hàm kiểm tra sau một thao tác

Giả sử implementation B-tree có:

- root: gốc hiện tại.
- insert(key): chèn khóa.
- delete(key): xóa khóa nếu có.
- inorder_keys(): trả khóa tăng dần.

Ta có thể viết helper:

~~~python
def assert_tree_matches(tree, reference_keys, t):
    assert validate_btree(tree.root, t)
    assert tree.inorder_keys() == sorted(reference_keys)
    assert len(tree.inorder_keys()) == len(reference_keys)
~~~

Trong test thực tế, nên tránh gọi inorder_keys hai lần nếu nó tạo list lớn; có thể lưu kết quả một lần rồi kiểm tra cả thứ tự và số phần tử.

### 8.2. Kiểm tra tìm kiếm và khóa bị thiếu

Với từng khóa trong mô hình tham chiếu, search phải báo tìm thấy. Với một số khóa ngoài tập, search phải báo không tìm thấy. Cần thử cả khóa nằm giữa các separator, khóa nhỏ hơn min và lớn hơn max.

Không nên chỉ kiểm tra search trên các khóa đã chèn; lỗi separator có thể làm một khóa tồn tại nhưng không tìm được.

## 9. Kiểm tra sau insert: split và root growth

Khi chèn, các lỗi thường xuất hiện ở:

- Split nút đầy nhưng median không được đưa lên cha.
- Chia khóa nhưng chia cây con sai.
- Quên cập nhật số con của cha.
- Split root nhưng không cập nhật root của toàn cây.
- Tạo một nút không đủ t-1 khóa.
- Đặt khóa vào sai khoảng sau split.

Với t = 2, chèn dãy 10, 20, 30 tạo một root đầy:

~~~text
[10 | 20 | 30]
~~~

Chèn tiếp 40 theo cách top-down: split root trước, đưa median 20 lên làm root mới, rồi chèn 40 vào nút phải:

~~~text
             [20]
            /    \
          [10]  [30 | 40]
~~~

Sau thao tác, kiểm tra:

- Root có 1 khóa, hợp lệ.
- Hai node lá có 1 và 2 khóa, đều trong khoảng 1..3.
- Root có 2 con, đúng k+1.
- Lá cùng độ sâu 1.
- Inorder là 10, 20, 30, 40.

Chèn tiếp 50 và 60 có thể làm nút phải đầy rồi split; sau mỗi insert đã hoàn tất, chạy validator và so sánh mô hình tham chiếu.

### 9.1. Chèn khóa trùng

Nếu chính sách là khóa duy nhất, insert một khóa đã có phải được định nghĩa rõ: từ chối, cập nhật value hoặc trả trạng thái không thay đổi. Trong cả ba trường hợp, số khóa không được tăng ngoài ý muốn.

Test nên ghi nhận số khóa trước/sau và xác minh inorder không có bản sao. Không được để thao tác duplicate tạo hai khóa bằng nhau nếu validator đang dùng thứ tự nghiêm ngặt.

## 10. Kiểm tra sau delete: borrow, merge và root collapse

Xóa là nguồn lỗi phức tạp vì underflow có thể lan lên cha.

### 10.1. Borrow từ anh em

Nếu node thiếu khóa và một anh em có nhiều hơn t-1 khóa, có thể mượn một khóa qua separator ở cha. Sau đó cần kiểm tra:

- Node nhận đủ occupancy.
- Anh em vẫn không dưới min occupancy.
- Separator ở cha được thay đúng khóa.
- Nếu node là internal, một child pointer tương ứng được chuyển.
- Số con mỗi node vẫn bằng số khóa cộng một.

### 10.2. Merge với anh em

Nếu không thể borrow, merge hai node cùng cha với một separator từ cha. Với t = 2, mỗi node có thể đang có một khóa; sau merge, node mới có ba khóa, đúng max = 3.

Sau merge, cha mất một khóa và một con. Cha có thể underflow, nên việc sửa có thể tiếp tục lên tầng trên.

### 10.3. Root collapse

Nếu root mất khóa cuối cùng sau merge và chỉ còn một con, con đó phải trở thành root. Nếu không xử lý root collapse, cây có thể còn một tầng rỗng thừa hoặc validator sẽ thấy root không hợp lệ.

### 10.4. Hợp đồng kiểm tra sau delete

Sau mỗi delete, kể cả xóa khóa không tồn tại, cần kiểm tra:

- Cây vẫn hợp lệ.
- Số khóa thay đổi đúng theo semantics.
- Nếu xóa khóa tồn tại, khóa không còn trong inorder/search.
- Tất cả khóa khác vẫn còn.
- Root đã được rút gọn đúng nếu cần.
- Metadata như subtree_size đã cập nhật.

## 11. Kiểm thử chuỗi cập nhật có thể tái lập

Một chuỗi test hữu ích cần bao gồm cả chèn tăng dần, giảm dần, ngẫu nhiên, xóa tạo underflow, borrow, merge và root collapse.

Ví dụ helper giả định lớp BTree đã cài các thao tác insert, delete, search và inorder_keys:

~~~python
def run_sequence(BTree, t, operations):
    tree = BTree(t)
    reference = set()

    for operation, key in operations:
        if operation == "insert":
            tree.insert(key)
            reference.add(key)

        elif operation == "delete":
            tree.delete(key)
            reference.discard(key)

        else:
            raise ValueError("operation không được hỗ trợ")

        # Kiểm tra cấu trúc sau từng cập nhật hoàn tất.
        assert validate_btree(tree.root, t)

        # Kiểm tra nội dung và thứ tự so với mô hình tham chiếu.
        actual = tree.inorder_keys()
        expected = sorted(reference)

        assert actual == expected
        assert len(actual) == len(reference)

        # Mọi khóa trong mô hình phải tìm thấy.
        for expected_key in expected:
            assert tree.search(expected_key) is True

    return tree
~~~

Tên và kiểu trả về của search phụ thuộc implementation; nếu API trả node hoặc value, hãy điều chỉnh điều kiện tương ứng. Điều quan trọng là kiểm tra sau **mỗi** cập nhật, không đợi đến cuối chuỗi.

### 11.1. Sinh chuỗi thao tác giả ngẫu nhiên

Dùng seed cố định để có thể tái hiện lỗi:

~~~python
import random


def randomized_sequence(BTree, t, seed=2026, steps=500):
    rng = random.Random(seed)
    tree = BTree(t)
    reference = set()

    for _ in range(steps):
        key = rng.randrange(0, 200)

        if rng.random() < 0.6:
            tree.insert(key)
            reference.add(key)
        else:
            tree.delete(key)
            reference.discard(key)

        assert validate_btree(tree.root, t)

        expected = sorted(reference)
        actual = tree.inorder_keys()
        assert actual == expected

        for probe in (0, key, 199, 200):
            assert (tree.search(probe) is True) == (probe in reference)

    return tree
~~~

Đây là kiểm thử dựa trên mô hình tham chiếu. Nó không chứng minh mọi chuỗi thao tác đều đúng, nhưng có thể khám phá các tổ hợp split/borrow/merge mà ví dụ cố định dễ bỏ sót. Khi thất bại, cần ghi lại seed và chỉ số bước để tái hiện.

### 11.2. Giảm chuỗi lỗi

Khi một chuỗi dài làm validator thất bại, rút gọn chuỗi bằng cách bỏ dần các thao tác không cần thiết cho lỗi. Mục tiêu là tìm chuỗi ngắn nhất vẫn tái hiện lỗi, ví dụ:

~~~text
insert(10)
insert(20)
insert(30)
insert(40)
delete(10)
delete(20)
~~~

Một chuỗi nhỏ giúp xác định lỗi nằm ở split, borrow, merge hay root collapse. Không nên chỉ sửa để test mẫu qua; phải hiểu bất biến nào đã bị phá.

## 12. Kiểm tra metadata và liên kết phụ

Một implementation có thể lưu thêm parent pointer, subtree_size hoặc leaf links. Những trường này không thay thế bất biến B-tree cơ bản; chúng bổ sung các điều kiện phải kiểm tra.

### 12.1. Parent pointer

Nếu node có parent:

- Root phải có parent = None.
- Mỗi child phải có parent đúng bằng node chứa nó.
- Không có child bị tham chiếu từ hai parent.
- Khi split, borrow, merge, mọi parent pointer của node và child được chuyển phải cập nhật.

Validator ở mục 7 đã kiểm tra parent pointer nếu node có trường này.

### 12.2. Subtree size

Nếu subtree_size đếm tổng số khóa trong cây con:

\[
subtree\_size(v)=keys(v)+\sum_{c\in children(v)}subtree\_size(c).
\]

Sau split, borrow, merge hoặc root collapse, cần tính lại metadata của các node bị ảnh hưởng. Một cây có cấu trúc B-tree hợp lệ nhưng subtree_size sai có thể trả rank/select hoặc count range sai.

Validator ở mục 7 kiểm tra subtree_size nếu trường này tồn tại và có semantics như trên.

### 12.3. Leaf links trong B+ tree

B+ tree thường liên kết các lá để range scan tuần tự. Nếu dùng cấu trúc này, cần kiểm tra:

- Mỗi leaf.next trỏ tới lá kế tiếp theo thứ tự khóa.
- Liên kết không tạo vòng ngoài ý muốn.
- Nếu có previous pointer, next/previous phải nhất quán.
- Nối các lá theo thứ tự phải tạo đúng danh sách lá từ trái sang phải.
- Tập khóa khi đi theo leaf links phải khớp với traversal toàn cây.

Các điều kiện leaf-link là phần mở rộng của B+ tree; chúng không phải trường bắt buộc của B-tree cơ bản trong bài.

## 13. Tính nguyên tử và an toàn khi cập nhật

Một thao tác split/merge có thể thay đổi nhiều liên kết và khóa. Nếu một lỗi xảy ra giữa chừng, cây có thể ở trạng thái không hợp lệ. API cập nhật nên có hợp đồng rõ:

- Chỉ công bố trạng thái mới sau khi toàn bộ thao tác hoàn tất.
- Nếu lỗi trước khi commit, rollback hoặc giữ bản sao trạng thái cũ.
- Nếu dùng transaction hoặc write-ahead log, validator có thể chạy ở ranh giới commit trong môi trường kiểm thử.
- Nếu nhiều luồng cùng cập nhật, cần đồng bộ để không có reader nhìn thấy trạng thái trung gian.

Không nhất thiết phải chạy validator O(n) sau mọi update trong production; với cây lớn, chi phí đó quá cao. Nhưng trong test, debug build hoặc property-based testing, kiểm tra đầy đủ sau từng thao tác rất hữu ích. Production thường dựa vào thuật toán đã được kiểm chứng, kiểm tra cục bộ, transaction và monitoring.

## 14. Độ phức tạp của kiểm tra và kiểm thử

Gọi n là tổng số khóa, N là số node và h là chiều cao:

| Công việc | Thời gian | Bộ nhớ phụ | Mục đích |
| --- | --- | --- | --- |
| Kiểm tra toàn bộ B-tree | O(N+n), thường O(n) | O(N+h) | Xác minh mọi bất biến |
| Inorder toàn cây | O(n) | O(h) hoặc O(h+output) | Kiểm tra thứ tự và nội dung |
| Search một khóa | O(log_t n) | O(1) hoặc O(h) tùy cài đặt | Kiểm tra truy vấn |
| So sánh với set/list tham chiếu | O(n log n) nếu cần sắp mô hình | O(n) | Phát hiện mất/lặp khóa |
| Kiểm tra metadata subtree_size | O(N+n) nếu tính lại toàn cây | O(h) | Xác minh augmentation |
| Kiểm tra sau mỗi update trong chuỗi m bước | O(mn) tổng quát nếu validate toàn cây mỗi lần | O(n) | Bắt lỗi ngay tại bước phát sinh |

Chi phí O(mn) có thể lớn, nhưng đây là chi phí kiểm thử, không phải độ phức tạp của một thao tác B-tree. Có thể dùng validator cục bộ trong debug và validator toàn cây theo chu kỳ; tuy nhiên test correctness nên vẫn có một chế độ xác minh đầy đủ.

## 15. Những lỗi thường gặp

1. **Chỉ kiểm tra số khóa.** Cây con có thể sai khoảng hoặc lá khác độ sâu.
2. **Áp min occupancy cho root như node thường.** Gốc có ngoại lệ.
3. **Quên arity.** Nút trong k khóa phải có k+1 con.
4. **Chỉ so sánh khóa với separator trực tiếp.** Hậu duệ vẫn có thể vi phạm cận từ tổ tiên.
5. **Không kiểm tra leaf depth.** Cây vẫn có thể tìm kiếm nhưng không còn cân bằng B-tree.
6. **Không phát hiện child pointer dùng chung hoặc chu trình.** Validator đệ quy có thể lặp vô hạn hoặc bỏ qua alias.
7. **Chỉ kiểm tra validator, không so sánh nội dung.** Một khóa bị mất có thể vẫn để lại một cây hợp lệ về cấu trúc.
8. **Chỉ so sánh inorder ở cuối chuỗi.** Khó tìm bước gây lỗi; nên kiểm tra sau từng cập nhật.
9. **Không thử duplicate key và delete khóa không tồn tại.** Những trường hợp này cần semantics rõ.
10. **Quên cập nhật parent pointer sau split/merge.** Đi xuống có thể đúng nhưng đi ngược lên sai.
11. **Quên cập nhật subtree_size.** Search vẫn đúng nhưng rank/select sai.
12. **Quên root collapse sau merge.** Gốc rỗng có một con không được chuẩn hóa.
13. **Nhầm trạng thái trung gian với trạng thái đã commit.** Underflow/overflow tạm thời chỉ được phép bên trong thuật toán nếu sau cùng được sửa.
14. **Dùng seed ngẫu nhiên không ghi lại.** Lỗi khó tái hiện.
15. **Chỉ test insert, không test delete.** Borrow/merge thường có nhiều trường hợp biên hơn.
16. **Áp validator B-tree cho B+ tree mà không điều chỉnh.** Separator và leaf links có semantics khác nhau.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** Với B-tree minimum degree t = 3, một node không phải root có 1 khóa. Nó có hợp lệ không?

*Gợi ý:* Không. Nút không phải gốc cần ít nhất t-1 = 2 khóa.

**Bài 2.** Một nút trong có 3 khóa và 4 con. Nó có thỏa arity không? Cần kiểm tra thêm điều gì?

*Gợi ý:* Có, vì k+1 = 4. Vẫn phải kiểm tra occupancy, thứ tự khóa/cận cây con và leaf depth.

**Bài 3.** Một cây có root một khóa, hai con; cả hai con đều là lá một khóa. Với t=2, cây có hợp lệ không?

*Gợi ý:* Có, nếu khóa ở hai lá nằm đúng khoảng và root có đúng hai con; các lá cùng độ sâu 1.

**Bài 4.** Vì sao validator cần một tập identity đã thăm?

*Gợi ý:* Để phát hiện chu trình hoặc cùng một node được gắn dưới hai cha, tránh đệ quy vô hạn và cấu trúc không còn là cây.

**Bài 5.** Một B-tree sau delete vẫn qua occupancy, arity, order và leaf depth nhưng thiếu một khóa đã chèn trước đó. Validator cấu trúc có phát hiện không?

*Gợi ý:* Không nhất thiết. Cần so sánh inorder với mô hình tham chiếu để phát hiện mất khóa.

**Bài 6.** Khi split root đầy, vì sao chiều cao tăng một nhưng bất biến mọi lá cùng độ sâu vẫn đúng?

*Gợi ý:* Tất cả cây con cũ được đặt dưới hai node mới ở cùng một tầng; mọi lá cũ cùng tăng depth một mức.

**Bài 7.** Khi merge làm root mất khóa cuối cùng và chỉ còn một child, cần làm gì?

*Gợi ý:* Nâng child đó thành root mới và xóa tầng root rỗng.

**Bài 8.** Nếu node có subtree_size, công thức kiểm tra là gì?

*Gợi ý:* Số khóa tại node cộng subtree_size của tất cả các child; với leaf, subtree_size bằng số khóa trong leaf.

**Bài 9.** Tại sao kiểm tra toàn cây sau mỗi thao tác trong test có thể tốn O(mn) cho m thao tác?

*Gợi ý:* Mỗi lần validator đi qua O(n) khóa/node; lặp m lần tạo tổng O(mn) theo kích thước cực đại.

**Bài 10.** Một chuỗi thao tác ngẫu nhiên làm validator thất bại ở bước 217. Nên làm gì để biến lỗi thành test có ích?

*Gợi ý:* Lưu seed và chuỗi thao tác, rút gọn chuỗi để tìm tập thao tác nhỏ nhất tái hiện lỗi, rồi giữ lại làm regression test.

## 17. Ghi nhớ trọng tâm

- Với B-tree minimum degree t, node có tối đa 2t-1 khóa; node không phải root có tối thiểu t-1 khóa; root không rỗng có ít nhất một khóa.
- Nút trong có k khóa phải có đúng k+1 con; leaf có 0 con.
- Khóa trong mỗi node phải tăng nghiêm ngặt và mọi cây con phải nằm trong khoảng do separator cùng các tổ tiên xác định.
- Mọi lá phải ở cùng độ sâu; đây là bất biến cân bằng của B-tree.
- Validator nên phát hiện chu trình hoặc node dùng chung, kiểm tra parent pointer và metadata nếu implementation có lưu.
- Validator cấu trúc không đủ để phát hiện mọi lỗi nội dung; cần so sánh inorder/search với mô hình tham chiếu.
- Kiểm tra sau **mỗi cập nhật hoàn tất** giúp xác định chính xác thao tác gây lỗi.
- Insert phải xử lý split; delete phải xử lý borrow/merge và root collapse; mọi thao tác phải kết thúc trong trạng thái hợp lệ.
- Kiểm thử chuỗi tăng/giảm/ngẫu nhiên với seed cố định giúp khám phá nhiều tổ hợp cập nhật và tái hiện lỗi.
- Kiểm tra toàn cây O(n) là công cụ test/debug; không nhất thiết chạy sau mọi update trong production.

Khi kiểm thử một cây nhiều nhánh sau chuỗi cập nhật, hãy tách hai câu hỏi: **cấu trúc có còn là B-tree hợp lệ không, và cây còn chứa đúng tập khóa mà chuỗi thao tác yêu cầu không?** Validator trả lời câu hỏi thứ nhất; mô hình tham chiếu trả lời câu hỏi thứ hai. Kết hợp cả hai sau mỗi thao tác là cách hiệu quả để phát hiện lỗi split, borrow, merge và cập nhật metadata trước khi chúng lan thành lỗi khó truy vết.
