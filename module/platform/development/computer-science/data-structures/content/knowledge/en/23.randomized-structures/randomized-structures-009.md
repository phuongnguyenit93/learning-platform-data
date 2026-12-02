# Phân biệt ưu tiên ngẫu nhiên với độ ưu tiên nghiệp vụ

Từ **priority (độ ưu tiên)** xuất hiện trong nhiều cấu trúc dữ liệu nhưng không phải lúc nào cũng mang cùng ý nghĩa. Trong một **Treap**, mỗi nút có một *random priority* để tạo hình dạng cây cân bằng theo kỳ vọng; giá trị này là metadata nội bộ và không nói phần tử nào quan trọng hơn. Trong một **priority queue** phục vụ ứng dụng, *business priority* biểu diễn mức độ khẩn cấp hoặc thứ tự xử lý theo quy tắc nghiệp vụ; nó trực tiếp quyết định phần tử nào được lấy ra trước. Nhầm hai loại ưu tiên có thể khiến hệ thống xử lý sai yêu cầu hoặc khiến cấu trúc cân bằng mất tính chất mong đợi.

Bài thuộc chương **Cấu trúc ngẫu nhiên** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ phân biệt mục đích và bất biến của hai loại ưu tiên, xem cách Treap kết hợp thứ tự khóa với heap order ngẫu nhiên, cài đặt Treap có seed để tái lập kết quả, xây priority queue bằng heap cho độ ưu tiên nghiệp vụ, xử lý trường hợp bằng điểm và phân tích expected complexity cùng worst case. Quy tắc xuyên suốt là: **đặt tên và lưu riêng metadata ngẫu nhiên với dữ liệu nghiệp vụ; chỉ dùng giá trị ngẫu nhiên để quyết định công việc nếu chính sách sản phẩm yêu cầu điều đó**.

## 1. Vì sao cùng một từ priority gây nhầm lẫn?

Hãy xét hai tình huống:

- Một cây tìm kiếm cần giữ thao tác tìm/chèn/xóa nhanh. Mỗi nút nhận một số ngẫu nhiên để quyết định nó đứng cao hay thấp trong cây. Số này không có ý nghĩa với người dùng.
- Một hệ thống hỗ trợ cần xử lý ticket khẩn cấp trước ticket thông thường. Mỗi ticket có mức ưu tiên do quy tắc nghiệp vụ quy định. Mức này phải ảnh hưởng trực tiếp tới thứ tự lấy ticket.

Cả hai đều có thể được cài đặt bằng cấu trúc heap, nhưng dữ liệu được gọi là priority mang hai hợp đồng khác nhau.

| Thuộc tính | Ưu tiên ngẫu nhiên | Độ ưu tiên nghiệp vụ |
| --- | --- | --- |
| Mục đích | Cải thiện hình dạng/cân bằng cấu trúc | Quyết định thứ tự phục vụ |
| Nguồn giá trị | Bộ sinh số ngẫu nhiên | Quy tắc, người dùng hoặc hệ thống nghiệp vụ |
| Ý nghĩa với người dùng | Thường không có | Có ý nghĩa trực tiếp |
| Có được thay đổi tùy tiện? | Không sau khi đã gắn vào nút, trừ thao tác tái cấu trúc có chủ đích | Chỉ theo chính sách nghiệp vụ |
| Ảnh hưởng | Hiệu năng kỳ vọng và hình dạng cây | Tính đúng đắn của thứ tự xử lý |
| Ví dụ | Random rank trong Treap | Mức khẩn cấp của ticket |

Trong tài liệu này, ta dùng tên **random_rank** cho metadata ngẫu nhiên và **business_priority** cho độ ưu tiên nghiệp vụ để tránh nhập nhằng.

## 2. Ví dụ: ticket khẩn cấp và nút cây

Giả sử hệ thống có ba ticket:

| Ticket | business_priority | Ý nghĩa |
| --- | ---: | --- |
| T-101 | 0 | Sự cố nghiêm trọng |
| T-102 | 5 | Yêu cầu bình thường |
| T-103 | 2 | Ảnh hưởng một nhóm người dùng |

Quy ước của ứng dụng là số nhỏ hơn được xử lý trước. Khi lấy ticket, thứ tự phải là T-101, T-103, T-102.

Một Treap cũng có thể có ba khóa 101, 102, 103 và các random_rank như 81, 12, 57. Những số 81, 12, 57 chỉ quyết định hình dạng cây. Chúng không được dùng để suy ra ticket 101 quan trọng hơn ticket 102.

Nếu hệ thống lấy random_rank làm business priority, thứ tự xử lý sẽ thay đổi theo seed và có thể bỏ qua ticket khẩn cấp. Nếu Treap dùng business_priority làm random_rank, các nút có cùng hoặc tương quan với mức nghiệp vụ có thể làm mất giả định ngẫu nhiên độc lập cần cho phân tích hiệu năng.

## 3. Random priority trong Treap là metadata cân bằng

**Treap** kết hợp hai bất biến:

1. **BST order theo key:** mọi key trong cây con trái nhỏ hơn key của nút; mọi key trong cây con phải lớn hơn key.
2. **Heap order theo random_rank:** trong ví dụ dùng max-heap, random_rank của cha lớn hơn random_rank của các con.

Mỗi nút lưu ít nhất:

- key: khóa mà người dùng tìm kiếm.
- value: dữ liệu gắn với khóa.
- random_rank: số ngẫu nhiên dùng để quyết định vị trí trong heap order.
- left, right: hai con.

~~~text
Ví dụ Treap (key, random_rank):

                 (40, 91)
                /       \
           (20, 65)    (70, 80)
               \        /
             (30, 12) (60, 33)

BST order:       20 < 30 < 40 < 60 < 70
Max-heap order:  91 > 80, 65; 65 > 12; 80 > 33
~~~

Key xác định vị trí theo thứ tự tìm kiếm. Random rank xác định mức ưu tiên cấu trúc trong cây. Một nút có random_rank lớn hơn được đưa gần root hơn, bất kể key lớn hay nhỏ.

Treap không dùng random_rank để trả lời câu hỏi nghiệp vụ như “ticket nào khẩn cấp hơn?”. Nó dùng random_rank để duy trì một cây tìm kiếm có chiều cao O(log n) **theo kỳ vọng** khi các rank được gán ngẫu nhiên độc lập với key.

## 4. Bất biến của Treap và vai trò riêng của từng trường

Với max-heap Treap:

- BST invariant: left.key < node.key < right.key (với khóa duy nhất).
- Heap invariant: node.random_rank >= child.random_rank cho mỗi con tồn tại.

Hai bất biến độc lập:

- Đổi key có thể phá BST order dù heap order vẫn đúng.
- Đổi random_rank có thể phá heap order dù BST order vẫn đúng.

Vì vậy không nên ghi đè random_rank bằng business_priority hoặc thay đổi random_rank tùy ý sau khi nút đã nằm trong cây.

Nếu nghiệp vụ cần thay đổi key, phải xóa nút theo key cũ rồi chèn lại với key mới, hoặc dùng thao tác cập nhật có bảo toàn hai bất biến. Nếu chỉ thay value mà key và rank giữ nguyên, cấu trúc cây không cần thay đổi.

## 5. Random rank tạo cân bằng theo kỳ vọng như thế nào?

Hãy xem các key đã được sắp thứ tự. Nếu mỗi key nhận một rank ngẫu nhiên độc lập, nút có rank lớn nhất trong một tập con sẽ trở thành root của cây con tương ứng. Những rank tiếp theo quyết định đệ quy các cây con trái/phải.

Điều này tạo ra hình dạng tương đương một BST được xây dựng từ thứ tự chèn ngẫu nhiên, theo mô hình rank phân biệt và hoán vị ngẫu nhiên. Chiều cao kỳ vọng là O(log n), nên tìm kiếm, chèn và xóa có thời gian kỳ vọng O(log n).

Tuy nhiên, random rank **không bảo đảm** cây luôn có chiều cao O(log n). Một kết quả ngẫu nhiên không thuận lợi vẫn có thể tạo cây dạng dây với chiều cao O(n). Đây là khác biệt giữa:

- **Expected complexity:** trung bình theo phân phối ngẫu nhiên của rank.
- **Worst-case complexity:** trường hợp xấu nhất có thể xảy ra với một cách gán rank.

Nếu hệ thống cần bảo đảm worst-case nghiêm ngặt, cây cân bằng xác định như AVL hoặc Red-Black Tree có thể phù hợp hơn.

## 6. Không lấy lại random rank mỗi lần so sánh

Random rank được sinh khi tạo nút và giữ ổn định trong suốt thời gian nút thuộc Treap.

Không làm như sau:

~~~python
# Sai ý tưởng: rank đổi mỗi lần được đọc.
def priority(node):
    return random.random()
~~~

Nếu rank thay đổi theo từng lần so sánh, quan hệ heap có thể đảo ngược ngay trong một thao tác. Cây không còn một thứ tự ưu tiên nhất quán để duy trì.

Thay vào đó:

~~~python
node.random_rank = rng.getrandbits(128)  # Sinh một lần khi tạo nút.
~~~

Sau đó mọi phép so sánh dùng đúng giá trị đã lưu. Nếu xóa rồi chèn lại một key, có thể sinh rank mới; đó là một nút mới trong lịch sử cấu trúc.

## 7. Xử lý rank trùng nhau

Về mặt toán học, phân tích Treap thường giả định các rank phân biệt hoặc được lấy từ phân phối liên tục, nên xác suất trùng bằng 0. Trong chương trình, bộ sinh số hữu hạn có thể tạo va chạm.

Có thể dùng rank dạng tuple:

~~~python
random_rank = (rng.getrandbits(128), insertion_id)
~~~

insertion_id tăng dần và làm thứ tự heap trở thành toàn phần ngay cả khi phần ngẫu nhiên trùng nhau. Thành phần ngẫu nhiên vẫn quyết định thứ tự với xác suất áp đảo; số thứ tự chỉ phân xử va chạm.

Nếu dùng một miền rank nhỏ như 0..9 cho hàng triệu nút, va chạm thường xuyên và thứ tự phụ sẽ chi phối nhiều nút. Hãy chọn miền đủ rộng và luôn xác định quy tắc phá hòa.

## 8. Cài đặt Treap bằng Python

Ví dụ dưới đây dùng max-heap random_rank. seed giúp tái lập chuỗi rank trong kiểm thử. Mỗi nút có khóa duy nhất; chèn lại key cũ sẽ cập nhật value mà không tạo rank mới.

~~~python
import random


class _TreapNode:
    def __init__(self, key, value, random_rank):
        self.key = key
        self.value = value
        self.random_rank = random_rank
        self.left = None
        self.right = None


class Treap:
    def __init__(self, seed=None):
        self._rng = random.Random(seed)
        self._serial = 0
        self.root = None

    def _new_rank(self):
        self._serial += 1
        return (self._rng.getrandbits(128), self._serial)

    @staticmethod
    def _rotate_right(root):
        pivot = root.left
        root.left = pivot.right
        pivot.right = root
        return pivot

    @staticmethod
    def _rotate_left(root):
        pivot = root.right
        root.right = pivot.left
        pivot.left = root
        return pivot

    def _insert(self, node, key, value):
        if node is None:
            return _TreapNode(key, value, self._new_rank())

        if key == node.key:
            node.value = value
            return node

        if key < node.key:
            node.left = self._insert(node.left, key, value)
            if node.left.random_rank > node.random_rank:
                node = self._rotate_right(node)
        else:
            node.right = self._insert(node.right, key, value)
            if node.right.random_rank > node.random_rank:
                node = self._rotate_left(node)

        return node

    def insert(self, key, value):
        self.root = self._insert(self.root, key, value)

    def get(self, key, default=None):
        node = self.root
        while node is not None:
            if key == node.key:
                return node.value
            if key < node.key:
                node = node.left
            else:
                node = node.right
        return default

    @staticmethod
    def _merge(left, right):
        # Mọi key ở left nhỏ hơn mọi key ở right.
        if left is None:
            return right
        if right is None:
            return left

        if left.random_rank > right.random_rank:
            left.right = Treap._merge(left.right, right)
            return left

        right.left = Treap._merge(left, right.left)
        return right

    def _delete(self, node, key):
        if node is None:
            return None, False

        if key < node.key:
            node.left, deleted = self._delete(node.left, key)
            return node, deleted

        if key > node.key:
            node.right, deleted = self._delete(node.right, key)
            return node, deleted

        return self._merge(node.left, node.right), True

    def delete(self, key):
        self.root, deleted = self._delete(self.root, key)
        return deleted

    def items(self):
        result = []
        stack = []
        node = self.root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            result.append((node.key, node.value))
            node = node.right

        return result


tree = Treap(seed=2026)
tree.insert(40, "forty")
tree.insert(20, "twenty")
tree.insert(70, "seventy")
tree.insert(30, "thirty")

assert tree.get(20) == "twenty"
assert tree.get(99) is None
assert tree.items() == [
    (20, "twenty"),
    (30, "thirty"),
    (40, "forty"),
    (70, "seventy"),
]
assert tree.delete(30)
assert not tree.delete(30)
assert tree.items() == [
    (20, "twenty"),
    (40, "forty"),
    (70, "seventy"),
]
~~~

Các phép quay và merge chỉ dùng random_rank để duy trì heap invariant. Kết quả items() được sắp theo key, không theo random_rank.

## 9. Tại sao business priority không nên quyết định hình dạng Treap?

Giả sử key là mã ticket tăng dần theo thời gian tạo, còn business_priority có giá trị 0 cho khẩn cấp và 5 cho bình thường.

Nếu lấy business_priority làm heap rank:

- Nhiều ticket cùng mức ưu tiên sẽ có rank bằng nhau.
- Các ticket khẩn cấp mới có thể luôn đứng trên hoặc dưới theo quy tắc phụ, không còn phân phối ngẫu nhiên.
- Nếu thứ tự key tương quan với mức ưu tiên, hình dạng cây có thể lệch mạnh.
- Thay đổi mức khẩn cấp có thể buộc phải thay heap rank và tái cấu trúc cây.

Nếu lấy random_rank làm business priority:

- Ticket quan trọng có thể bị xử lý sau ticket bình thường.
- Kết quả không tuân thủ SLA hoặc chính sách ưu tiên.
- Thứ tự có thể thay đổi giữa các lần chạy.

Hai trường cần được lưu và so sánh riêng. Một nút Treap có thể chứa cả business_priority như dữ liệu payload, nhưng chỉ random_rank tham gia heap invariant.

## 10. Độ ưu tiên nghiệp vụ trong priority queue

**Priority queue** phục vụ phần tử có mức ưu tiên cao nhất theo quy tắc ứng dụng. Trong ví dụ này, số nhỏ hơn nghĩa là khẩn cấp hơn:

| Ticket | business_priority |
| --- | ---: |
| T-101 | 0 |
| T-103 | 2 |
| T-102 | 5 |

Nếu dùng min-heap, phần tử có business_priority nhỏ nhất nằm ở root và được lấy trước.

Các thao tác thông thường:

- push(item, priority): thêm một phần tử cùng độ ưu tiên.
- peek(): xem phần tử sắp được lấy ra.
- pop(): lấy phần tử có độ ưu tiên cao nhất theo quy ước.

Với binary heap:

| Thao tác | Thời gian |
| --- | --- |
| Xem phần tử đầu | O(1) |
| Thêm phần tử | O(log n) |
| Lấy phần tử đầu | O(log n) |
| Bộ nhớ | O(n) |

Ở đây, priority là dữ liệu nghiệp vụ. Nó có thể đến từ SLA, mức độ ảnh hưởng, thời hạn hoặc quyết định của người vận hành.

## 11. Xử lý các phần tử có cùng business priority

Hai ticket có thể cùng mức ưu tiên. Hệ thống phải có chính sách phá hòa rõ ràng:

- FIFO: ticket đến trước được xử lý trước.
- LIFO: ticket mới hơn được xử lý trước.
- Theo deadline: deadline sớm hơn được xử lý trước.
- Ngẫu nhiên: chọn ngẫu nhiên giữa các ticket đồng mức, nếu nghiệp vụ cho phép.

Một lựa chọn phổ biến là FIFO bằng bộ đếm tăng dần:

~~~python
heap_entry = (business_priority, sequence_number, task)
~~~

Heap so sánh business_priority trước. Chỉ khi hai giá trị bằng nhau mới so sánh sequence_number. task không cần so sánh vì sequence_number là duy nhất.

Random tie-break có thể dùng nếu chính sách nói rõ các phần tử đồng mức được chọn ngẫu nhiên. Khi đó randomness là **quy tắc nghiệp vụ phụ**, còn business_priority vẫn là tiêu chí chính.

## 12. Cài đặt priority queue nghiệp vụ với heapq

~~~python
import heapq
from itertools import count


class BusinessPriorityQueue:
    def __init__(self):
        self._heap = []
        self._sequence = count()

    def push(self, task, business_priority):
        entry = (
            business_priority,
            next(self._sequence),
            task,
        )
        heapq.heappush(self._heap, entry)

    def peek(self):
        if not self._heap:
            raise IndexError("Priority queue rỗng")
        priority, _, task = self._heap[0]
        return priority, task

    def pop(self):
        if not self._heap:
            raise IndexError("Priority queue rỗng")
        priority, _, task = heapq.heappop(self._heap)
        return priority, task

    def __len__(self):
        return len(self._heap)


queue = BusinessPriorityQueue()
queue.push("ticket-normal", business_priority=5)
queue.push("ticket-critical", business_priority=0)
queue.push("ticket-impact", business_priority=2)

assert queue.peek() == (0, "ticket-critical")
assert queue.pop() == (0, "ticket-critical")
assert queue.pop() == (2, "ticket-impact")
assert queue.pop() == (5, "ticket-normal")
~~~

Không có số ngẫu nhiên nào tham gia thứ tự trong ví dụ. Heap lấy ticket theo business_priority; sequence_number chỉ bảo đảm FIFO khi hai ticket có cùng mức.

## 13. So sánh Treap và priority queue nghiệp vụ

Hai cấu trúc có thể đều chứa heap order nhưng giải quyết hai bài toán khác nhau:

| Tiêu chí | Treap | Priority queue nghiệp vụ |
| --- | --- | --- |
| Mục tiêu | Duy trì tập có thứ tự theo key | Lấy phần tử ưu tiên nhất |
| Tiêu chí BST/order | Key | Không cần BST order |
| Tiêu chí heap | Random rank | Business priority |
| Ý nghĩa priority | Metadata nội bộ | Dữ liệu nghiệp vụ |
| Tìm một key bất kỳ | O(log n) kỳ vọng | Thường O(n), trừ khi có chỉ mục phụ |
| Lấy phần tử ưu tiên nhất | Không phải mục đích chính | O(1) peek |
| Chèn/xóa | O(log n) kỳ vọng | O(log n) |
| Worst case | O(n) nếu cây lệch | O(log n) cho binary heap |

Treap là một randomized search tree; binary heap trong priority queue chỉ đảm bảo truy cập nhanh phần tử ưu tiên nhất, không hỗ trợ tìm tùy ý theo key trong O(log n) nếu không có cấu trúc phụ.

## 14. Randomness và khả năng tái lập

Khi kiểm thử cấu trúc ngẫu nhiên, seed cố định giúp tái tạo cùng chuỗi số ngẫu nhiên:

~~~python
first = Treap(seed=1234)
second = Treap(seed=1234)

for key in [8, 3, 10, 1, 6]:
    first.insert(key, str(key))
    second.insert(key, str(key))

assert first.items() == second.items()
~~~

Vì cùng seed và cùng thứ tự thao tác, hai cây có cùng random rank và cùng hình dạng (giả sử cùng cách cài đặt). Điều này hữu ích để tái hiện lỗi.

Trong môi trường production, có thể để bộ sinh tự chọn seed. Cần ghi lại seed nếu muốn tái tạo một sự cố. Dùng seed cố định cho mọi phiên chạy production có thể làm mẫu hình lặp lại và giảm lợi ích chống lại đầu vào có chủ đích.

Randomness trong Treap phục vụ hiệu năng kỳ vọng, không phải cơ chế bảo mật. random.Random của Python không phải bộ sinh mật mã. Nếu cần chống dự đoán từ đối thủ, cân nhắc nguồn ngẫu nhiên khó đoán hơn, nhưng vẫn phải hiểu worst case của cấu trúc.

## 15. Randomized priority trong các cấu trúc khác

Ý tưởng dùng ngẫu nhiên làm metadata nội bộ không chỉ có ở Treap:

- **Skip list:** mỗi nút được tung đồng xu để quyết định có xuất hiện ở các tầng cao hơn hay không. Level là metadata cấu trúc, không phải độ quan trọng của phần tử.
- **Randomized BST:** thứ tự hoặc xác suất chọn nhánh được ngẫu nhiên hóa để có chiều cao kỳ vọng tốt.
- **Randomized quicksort:** pivot được chọn ngẫu nhiên để giảm nguy cơ đầu vào có thứ tự làm thuật toán chậm. Pivot không phải mức ưu tiên của bản ghi.
- **Hashing có seed ngẫu nhiên:** seed ảnh hưởng cách phân bố khóa vào bucket, không thay đổi ý nghĩa của khóa.

Trong từng trường hợp, giá trị ngẫu nhiên phục vụ phân phối công việc hoặc hình dạng cấu trúc. Nó không nên bị lộ thành trường xếp hạng nghiệp vụ nếu ứng dụng không định nghĩa như vậy.

## 16. Khi randomness được dùng làm quy tắc nghiệp vụ

Có những hệ thống thực sự muốn chọn ngẫu nhiên giữa các phần tử có cùng mức ưu tiên, ví dụ phân phối công việc công bằng giữa các nhóm đồng hạng. Đây là một quyết định sản phẩm hợp lệ, nhưng phải diễn đạt thành quy tắc rõ ràng:

1. So sánh business_priority trước.
2. Chỉ khi business_priority bằng nhau mới dùng random tie-break.
3. Ghi lại seed hoặc kết quả bốc thăm nếu cần kiểm toán.
4. Không để random tie-break vượt qua một ticket có mức ưu tiên nghiệp vụ cao hơn.

Ví dụ khóa sắp xếp có thể là (business_priority, random_tie_break). Thành phần ngẫu nhiên lúc này có ý nghĩa nghiệp vụ được phê duyệt. Nó vẫn khác random_rank của Treap, vốn chỉ phục vụ heap invariant nội bộ.

Nếu công bằng yêu cầu FIFO, dùng sequence_number thay vì random tie-break. Nếu công bằng yêu cầu weighted random, cần mô hình xác suất và kiểm thử phân phối riêng.

## 17. Đổi độ ưu tiên nghiệp vụ sau khi đã enqueue

Nếu ticket được nâng từ priority 5 lên priority 0, thứ tự heap phải được cập nhật. Không sửa trực tiếp một tuple nằm bên trong heapq rồi giả định heap tự sắp xếp lại.

Các cách thường dùng:

- Tìm entry và rebuild heap: O(n) cho thao tác cập nhật.
- Dùng heap hỗ trợ decrease-key/increase-key với chỉ mục vị trí.
- Dùng lazy invalidation: thêm entry mới với version mới, đánh dấu entry cũ hết hiệu lực và bỏ qua nó khi pop.

Đây là cập nhật business_priority vì chính sách xử lý đã thay đổi.

Ngược lại, Treap không cần đổi random_rank khi value nghiệp vụ thay đổi. Nếu business_priority chỉ là một trường payload không tham gia BST order hay heap order, có thể cập nhật value mà không đổi hình dạng cây.

## 18. Độ phức tạp và giới hạn

| Cấu trúc | Thao tác chính | Thời gian kỳ vọng | Worst case |
| --- | --- | --- | --- |
| Treap | Search/insert/delete | O(log n) | O(n) |
| Binary min-heap | Peek | O(1) | O(1) |
| Binary min-heap | Push/pop | O(log n) | O(log n) |
| Priority queue với heapq | Push/pop | O(log n) | O(log n) theo chiều cao heap |

Treap có expected O(log n) nhờ random rank độc lập với key. Nếu rank bị cố định theo một mẫu bất lợi, cây có thể lệch và thao tác thành O(n). Binary heap luôn duy trì chiều cao O(log n) vì hình dạng cây gần hoàn chỉnh; business priority quyết định thứ tự heap nhưng không quyết định hình dạng.

Random rank không tự động làm mọi cấu trúc nhanh hơn. Nó chỉ cung cấp một cơ chế xác suất cho cấu trúc được thiết kế để tận dụng phân phối đó.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng random_rank làm business_priority | Thứ tự nghiệp vụ không còn đúng | So sánh business_priority theo chính sách |
| Dùng business_priority làm random_rank | Cây Treap mất giả định rank ngẫu nhiên độc lập | Sinh random_rank riêng cho mỗi nút |
| Sinh lại rank mỗi lần so sánh | Heap invariant thay đổi thất thường | Sinh một lần khi tạo nút và lưu cố định |
| Đổi rank mà không xoay/tái cấu trúc | Vi phạm heap order | Xóa/chèn lại hoặc thực hiện phép tái cấu trúc đúng |
| Không xử lý rank trùng | Thứ tự heap không được xác định rõ | Dùng tie-breaker duy nhất |
| Cho rằng Treap luôn cao O(log n) | Bỏ qua worst case O(n) | Phân biệt expected và worst case |
| Dùng heapq nhưng để task phá hòa | Python có thể so sánh payload không hỗ trợ ordering | Thêm sequence_number duy nhất |
| Đảo quy ước min/max priority | Ticket khẩn cấp bị xử lý sau | Ghi rõ số nhỏ hay số lớn ưu tiên hơn |
| Sửa tuple bên trong heap trực tiếp | Heap invariant bị phá | Rebuild hoặc dùng decrease-key/lazy invalidation |
| Dùng seed cố định mà không ghi nhận mục đích | Mẫu hình lặp lại ngoài ý muốn | Seed cố định cho test; quản lý seed production có chủ đích |

### Checklist

Trước khi đưa cấu trúc vào hệ thống:

1. Trường priority đang biểu diễn metadata cấu trúc hay quy tắc nghiệp vụ?
2. Giá trị có được sinh ngẫu nhiên độc lập với key không?
3. Random rank có được giữ cố định trong vòng đời nút không?
4. Rank trùng được xử lý bằng tie-breaker nào?
5. Business priority có quy ước min-first hay max-first?
6. Các phần tử cùng mức ưu tiên được xử lý FIFO, LIFO hay ngẫu nhiên?
7. Nếu business priority thay đổi, heap được cập nhật đúng cách chưa?
8. Phân tích hiệu năng đã phân biệt expected với worst case chưa?
9. Seed có đủ để tái hiện lỗi trong kiểm thử không?

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Khi thấy trường hoặc biến tên priority, hãy làm rõ ý nghĩa trước:

1. **Xác định mục đích:** ưu tiên dùng để cân bằng cấu trúc hay chọn việc cần xử lý trước?
2. **Đặt tên riêng:** dùng random_rank cho metadata và business_priority cho quy tắc ứng dụng.
3. **Chọn cấu trúc:** Treap khi cần ordered set/map với cân bằng kỳ vọng; binary heap/priority queue khi cần lấy phần tử nghiệp vụ ưu tiên nhất.
4. **Giữ bất biến:** Treap phải thỏa BST order và heap order; priority queue phải thỏa heap order theo business priority.
5. **Quy định phá hòa:** random rank cần tie-breaker kỹ thuật; business priority cần chính sách FIFO/LIFO/random được xác định rõ.
6. **Quản lý cập nhật:** thay đổi business priority phải cập nhật heap; thay value không liên quan tới random rank thì không cần tái cấu trúc Treap.
7. **Kiểm thử:** dùng seed cố định để tái lập Treap; kiểm tra thứ tự ticket theo các mức ưu tiên và trường hợp bằng điểm.
8. **Đánh giá giới hạn:** Treap có worst case O(n); binary heap có thao tác push/pop O(log n).

### Câu hỏi tự kiểm tra

1. Random priority trong Treap có ý nghĩa gì?
2. Business priority trong priority queue có ý nghĩa gì?
3. Vì sao Treap cần cả BST order và heap order?
4. Vì sao random rank phải độc lập với key?
5. Vì sao không nên sinh lại random rank mỗi lần so sánh?
6. Một Treap có chiều cao O(log n) được bảo đảm tuyệt đối không? Giải thích expected và worst case.
7. Vì sao nên dùng tuple (random_bits, insertion_id) làm rank?
8. Nếu hai ticket có cùng business priority, hệ thống cần chính sách phá hòa nào?
9. Vì sao heapq dùng (business_priority, sequence_number, task)?
10. Nếu business priority của một ticket thay đổi khi ticket đang nằm trong heap, cần làm gì?
11. Khi nào randomness có thể là một phần hợp lệ của chính sách nghiệp vụ?
12. Vì sao random_rank không nên quyết định ticket nào được xử lý trước?
13. Treap khác binary heap ở khả năng tìm kiếm theo key như thế nào?
14. Seed cố định hữu ích gì cho kiểm thử?
15. Khi nào AVL hoặc Red-Black Tree phù hợp hơn Treap?

**Ghi nhớ:** **random_rank** là metadata để Treap duy trì heap order và có chiều cao O(log n) theo kỳ vọng; **business_priority** là dữ liệu quyết định phần tử nào được phục vụ trước. Treap kết hợp BST order theo key với heap order theo random rank. Priority queue nghiệp vụ dùng heap order theo business priority, cùng chính sách phá hòa rõ ràng như FIFO. Hai trường có thể cùng tồn tại trong một bản ghi, nhưng không thay thế ý nghĩa của nhau.
