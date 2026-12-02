# Viết đặc tả phép toán trước khi cài đặt cấu trúc

## 1. Vì sao phải viết đặc tả trước?

Một cấu trúc dữ liệu có thể chạy đúng với vài ví dụ nhưng vẫn sai ở trường hợp biên: stack rỗng, queue đầy, khóa trùng trong hash map, xóa node có hai con trong BST hoặc resize mảng khi vượt capacity. Nếu chỉ bắt đầu bằng code, người viết thường tự chọn ngầm semantics cho các tình huống này; caller và người kiểm thử có thể hiểu khác nhau.

Đặc tả phép toán làm rõ:

- Cấu trúc lưu những loại giá trị nào.
- Trạng thái nào được xem là hợp lệ.
- Mỗi thao tác nhận đầu vào gì.
- Điều kiện nào phải đúng trước thao tác.
- Trạng thái nào phải đúng sau thao tác.
- Thao tác có thay đổi cấu trúc hay không.
- Khi lỗi xảy ra, cấu trúc giữ trạng thái nào.
- Thời gian và bộ nhớ được cam kết ở mức nào.

Đặc tả không thay thế cài đặt. Nó tạo một hợp đồng có thể dùng để thiết kế, code review, kiểm thử và so sánh nhiều cách triển khai.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Kiểm chứng và thực hành** này tập trung vào việc viết đặc tả phép toán trước khi cài đặt cấu trúc.

Sau bài học, bạn có thể:

1. Phân biệt ADT, interface và implementation.
2. Viết precondition, postcondition và invariant.
3. Xác định semantics của thao tác thành công, thất bại và no-op.
4. Đặc tả stack, queue, dynamic array, hash map và BST.
5. Ghi rõ complexity, memory, ownership và concurrency assumptions.
6. Chuyển đặc tả thành unit test, property test và model-based test.
7. Phát hiện lỗ hổng trong một contract mơ hồ trước khi code.

## 2. Bắt đầu từ ADT và hành vi quan sát được

Abstract Data Type (ADT) mô tả một kiểu dữ liệu qua tập giá trị và các thao tác hợp lệ, không ràng buộc cách lưu trữ bên trong.

Ví dụ, Stack ADT cung cấp:

- push(x): thêm x lên đỉnh.
- pop(): lấy và loại bỏ phần tử trên đỉnh.
- peek(): đọc phần tử trên đỉnh mà không loại bỏ.
- is_empty(): kiểm tra stack rỗng.

Stack có thể được cài bằng dynamic array hoặc linked list. Caller chỉ nên phụ thuộc vào semantics được công bố, không phụ thuộc vào node hay capacity nội bộ.

### 2.1. ADT, interface và implementation

| Khái niệm | Câu hỏi trả lời |
| --- | --- |
| ADT | Cấu trúc có ý nghĩa gì và hỗ trợ thao tác nào? |
| Contract | Mỗi thao tác được gọi trong điều kiện nào và bảo đảm kết quả gì? |
| Interface/API | Caller gọi thao tác bằng tên, tham số và kiểu trả về nào? |
| Implementation | Mảng, node, hash table hay cây được dùng bên trong? |

Đặc tả nên mô tả hành vi quan sát được. Ví dụ caller có thể dựa vào việc pop trả phần tử được thêm gần nhất chưa bị lấy ra, bất kể stack dùng mảng hay linked list.

## 3. Thành phần của một đặc tả thao tác

Một contract đủ rõ thường có các mục:

1. **Tên và mục đích:** thao tác làm gì?
2. **Input:** tham số, kiểu, miền giá trị.
3. **Precondition:** điều kiện caller phải bảo đảm trước khi gọi.
4. **Postcondition:** điều gì đúng nếu thao tác thành công?
5. **State transition:** trạng thái thay đổi thế nào?
6. **Error semantics:** lỗi được báo ra sao và trạng thái sau lỗi là gì?
7. **Complexity:** thời gian và bộ nhớ theo biến nào?
8. **Side effects:** có sửa input, ghi file, khóa hay gọi callback?
9. **Ownership/lifetime:** ai sở hữu dữ liệu trả về và có được sửa không?
10. **Concurrency:** nhiều caller có thể gọi đồng thời không?

Không phải thao tác nào cũng cần mười mục dài dòng. Nhưng các mục ảnh hưởng tới caller hoặc tính đúng đắn phải được nói rõ.

### 3.1. Ký pháp Hoare

Có thể biểu diễn một contract bằng Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó P là precondition, C là command/thao tác, Q là postcondition. Cách viết này nhấn mạnh rằng nếu P đúng và C kết thúc bình thường thì Q phải đúng.

Để diễn đạt trạng thái trước thao tác, dùng ký hiệu old(S); trạng thái sau thao tác là new(S). Ví dụ với append(x):

\[
new(size)=old(size)+1
\]

\[
new(items[old(size)])=x
\]

Và với mọi index i hợp lệ trước thao tác:

\[
new(items[i])=old(items[i]).
\]

Ký pháp này giúp mô tả chính xác phần nào được phép đổi và phần nào phải giữ nguyên.

## 4. Precondition và postcondition

Precondition là điều kiện phải đúng trước khi thao tác chạy. Postcondition là điều kiện phải đúng sau khi thao tác hoàn tất thành công.

Ví dụ phép chia trên số thực:

\[
Pre: divisor\ne0
\]

\[
Post: result\times divisor=dividend
\]

Với cấu trúc dữ liệu, precondition thường mô tả index hợp lệ, cấu trúc không rỗng, key đúng kiểu hoặc iterator còn hiệu lực.

### 4.1. Đừng dùng precondition để né xử lý lỗi

Nếu API công bố pop chỉ được gọi khi stack không rỗng, caller phải kiểm tra is_empty() trước. Nhưng nếu API thực tế cho phép gọi khi rỗng và ném EmptyError, thì trạng thái rỗng là một trường hợp được đặc tả, không phải vi phạm precondition.

Hãy chọn một semantics rõ ràng:

- **Caller obligation:** caller phải bảo đảm điều kiện trước.
- **Checked operation:** cấu trúc tự phát hiện và trả lỗi có quy định.
- **Total operation:** mọi input trong miền kiểu đều có kết quả, ví dụ try_pop() trả Empty nếu rỗng.

Không trộn lẫn các mô hình này trong cùng một API mà không giải thích.

## 5. Invariant của cấu trúc dữ liệu

Invariant là điều kiện phải đúng ở mọi trạng thái quan sát được hợp lệ. Mỗi thao tác phải bảo toàn invariant.

Ví dụ:

- Dynamic array: 0 <= size <= capacity.
- Stack: các phần tử hợp lệ nằm trong vùng từ đáy tới đỉnh.
- Min-heap: mỗi parent có key không lớn hơn các child.
- BST: mọi key trong subtree trái nhỏ hơn key node; mọi key trong subtree phải lớn hơn key node theo quy ước duplicate.
- Hash map: mỗi entry nằm trong bucket/slot có thể tìm lại theo hash và equality.

### 5.1. Invariant không phải implementation detail tùy ý

Invariant có thể nói về biểu diễn bên trong nếu cần kiểm chứng, nhưng contract công khai nên tập trung vào điều caller được phép dựa vào.

Ví dụ caller có thể dựa vào size() trả số phần tử đang lưu. Caller không nên dựa vào capacity nội bộ trừ khi API công bố capacity.

### 5.2. Invariant phải đúng tại ranh giới thao tác

Một thao tác có thể tạm thời làm invariant nội bộ sai trong lúc đang cập nhật, miễn là trạng thái đó không bị quan sát từ thread khác hoặc callback. Khi thao tác kết thúc hoặc trả lỗi, invariant phải được khôi phục.

Nếu cấu trúc được chia sẻ đồng thời, cần xác định trạng thái trung gian có thể bị reader nhìn thấy hay không.

## 6. State transition và mô hình tham chiếu

Có thể mô tả thao tác bằng trạng thái trước và sau:

\[
S' = Op(S, input)
\]

Trong đó S là trạng thái ban đầu, S' là trạng thái sau thao tác.

Ví dụ Stack:

~~~text
Trước: [a, b]
push(c)
Sau:   [a, b, c]

Trước: [a, b, c]
pop() -> c
Sau:   [a, b]
~~~

Một mô hình tham chiếu đơn giản có thể dùng list Python. Nó không cần tối ưu; mục tiêu là diễn đạt semantics độc lập với implementation.

~~~python
class StackModel:
    def __init__(self):
        self.items = []

    def push(self, value):
        self.items.append(value)

    def try_pop(self):
        if not self.items:
            return False, None
        return True, self.items.pop()

    def try_peek(self):
        if not self.items:
            return False, None
        return True, self.items[-1]
~~~

Model dùng tuple (found, value) để phân biệt stack rỗng với phần tử có giá trị None. Đây là một contract rõ hơn việc dùng None làm cả sentinel lẫn giá trị hợp lệ.

## 7. Đặc tả Stack

Chọn Stack ADT với LIFO (Last In, First Out), cho phép lưu mọi object, kể cả None.

### 7.1. Trạng thái và invariant

- Trạng thái logic là dãy items.
- size = len(items).
- Phần tử ở cuối dãy là top.
- size >= 0.
- Các thao tác không làm thay đổi thứ tự tương đối của những phần tử còn lại.

### 7.2. Contract

| Thao tác | Precondition | Postcondition |
| --- | --- | --- |
| push(x) | Không có | Thêm x lên top; size tăng 1 |
| pop() | Stack không rỗng | Trả top cũ; loại bỏ top; size giảm 1 |
| peek() | Stack không rỗng | Trả top; trạng thái không đổi |
| try_pop() | Không có | Rỗng thì trả (False, None); không rỗng thì trả (True, x) và loại bỏ x |
| size() | Không có | Trả số phần tử; trạng thái không đổi |
| is_empty() | Không có | Trả true khi size bằng 0 |

### 7.3. Chọn error semantics

Có hai API hợp lệ nhưng khác contract:

- pop() ném EmptyStackError khi rỗng.
- try_pop() trả kết quả có phân biệt Empty và Value(x).

Không nên dùng None làm tín hiệu rỗng nếu None là giá trị hợp lệ.

### 7.4. Test từ contract

~~~python
stack = StackModel()
assert stack.try_peek() == (False, None)
assert stack.try_pop() == (False, None)

stack.push("a")
stack.push(None)

assert stack.try_peek() == (True, None)
assert stack.try_pop() == (True, None)
assert stack.try_pop() == (True, "a")
assert stack.try_pop() == (False, None)
~~~

Test này phân biệt được stack rỗng và phần tử top có giá trị None.

## 8. Đặc tả Queue

Queue ADT dùng FIFO (First In, First Out): phần tử được thêm trước sẽ được lấy trước.

### 8.1. Trạng thái và invariant

Giả sử mô hình tham chiếu là dãy Q:

- Phần tử đầu là front.
- Phần tử cuối là back.
- Enqueue thêm vào back.
- Dequeue lấy và loại front.
- size = len(Q).

### 8.2. Contract

| Thao tác | Precondition | Postcondition |
| --- | --- | --- |
| enqueue(x) | Không có | Q' = Q nối thêm x ở cuối |
| dequeue() | Q không rỗng | Trả Q[0], Q' bỏ phần tử đầu |
| peek() | Q không rỗng | Trả Q[0], Q không đổi |
| is_empty() | Không có | Trả true khi Q rỗng |
| size() | Không có | Trả số phần tử |

Nếu queue có capacity C:

- 0 <= size <= C.
- Enqueue khi đầy phải được đặc tả: block, reject, raise hay overwrite phần tử cũ.
- Không được để implementation tự chọn semantics mà caller không biết.

### 8.3. Queue tham chiếu

~~~python
class QueueModel:
    def __init__(self):
        self.items = []

    def enqueue(self, value):
        self.items.append(value)

    def try_dequeue(self):
        if not self.items:
            return False, None
        return True, self.items.pop(0)

    def try_peek(self):
        if not self.items:
            return False, None
        return True, self.items[0]
~~~

Mô hình dùng tuple (found, value) để phân biệt queue rỗng với phần tử có giá trị None. pop(0) là O(n) trong Python list; model ưu tiên sự rõ ràng, không phải hiệu năng. Implementation thật có thể dùng ring buffer hoặc linked list.

## 9. Đặc tả Dynamic Array

Dynamic array cung cấp dãy có index từ 0 tới size − 1 và tự tăng capacity khi cần.

### 9.1. Invariant

- 0 <= size <= capacity.
- Chỉ các vị trí [0, size) chứa phần tử logic hợp lệ.
- Các vị trí [size, capacity) không thuộc dãy logic.
- Thứ tự phần tử được giữ nguyên qua resize.
- Nếu capacity bằng 0 thì size cũng bằng 0.

### 9.2. Contract

| Thao tác | Precondition | Postcondition |
| --- | --- | --- |
| get(i) | 0 <= i < size | Trả phần tử tại i; không đổi trạng thái |
| set(i, x) | 0 <= i < size | Phần tử i thành x; size không đổi |
| append(x) | Không có | x ở cuối; size tăng 1 |
| insert(i, x) | 0 <= i <= size | Chèn x tại i; phần sau dịch phải |
| remove(i) | 0 <= i < size | Trả phần tử cũ; phần sau dịch trái |
| pop() | size > 0 | Trả phần tử cuối và giảm size |

### 9.3. Complexity contract

- get(i): O(1).
- set(i, x): O(1).
- append(x): O(1) amortized; O(n) khi resize.
- insert(i, x): O(n − i) do dịch phần tử.
- remove(i): O(n − i) do dịch phần tử.
- Space: O(capacity), với capacity có thể lớn hơn size.

Không nên ghi append() là O(1) worst-case nếu implementation có thể resize và copy n phần tử.

## 10. Đặc tả Hash Map

Hash map ánh xạ key sang value. Đặc tả phải nói rõ equality, duplicate key, key hợp lệ và xử lý collision ở mức quan sát được.

### 10.1. Semantics đề xuất

- Mỗi key có tối đa một value hiện hành.
- put(k, v) thêm mới hoặc thay value của key k.
- get(k) trả value nếu có, hoặc NotFound.
- remove(k) xóa key nếu có và báo kết quả.
- Key được so sánh theo equality được API công bố.
- Key phải có hash ổn định trong thời gian được lưu.

### 10.2. Invariant

- Mỗi key trong map có đúng một entry logic.
- Entry có thể tìm lại bằng hash/equality của key.
- size bằng số key phân biệt đang lưu.
- Resize/rehash không làm mất hoặc nhân đôi entry.
- Nếu key mutable, field ảnh hưởng equality/hash không được thay đổi khi key đang ở trong map.

### 10.3. Contract

| Thao tác | Precondition | Postcondition |
| --- | --- | --- |
| put(k, v) | k hashable và hash/equality ổn định | Map[k] = v; size tăng 1 chỉ nếu k chưa có |
| get(k) | k hợp lệ | Trả Value(v) nếu có, nếu không NotFound; map không đổi |
| contains(k) | k hợp lệ | Trả true khi key tồn tại |
| remove(k) | k hợp lệ | Nếu có thì xóa và size giảm 1; nếu không thì no-op |
| clear() | Không có | Map rỗng, size = 0 |

### 10.4. Complexity contract

- get, put, remove: O(1) expected với hash phân bố tốt.
- Worst-case có thể O(n) nếu nhiều key collision hoặc implementation suy giảm.
- Rehash có thể O(n) trong một thao tác.
- Không nên hứa O(1) worst-case nếu không dùng cấu trúc có bảo đảm phù hợp.

## 11. Đặc tả Binary Search Tree

BST lưu key theo thứ tự để hỗ trợ search, insert, delete và traversal.

### 11.1. Phải chọn semantics duplicate

Có nhiều chính sách hợp lệ:

- Không cho phép duplicate key; insert key đã có là no-op hoặc update value.
- Mỗi node lưu một key và multiplicity/count.
- Cho phép nhiều node cùng key theo quy tắc trái/phải được quy định rõ.

Trong ví dụ này chọn unique keys: insert key đã tồn tại không làm thay đổi số node.

### 11.2. Invariant

Với mỗi node x:

- Mọi key trong left subtree nhỏ hơn x.key.
- Mọi key trong right subtree lớn hơn x.key.
- Không có duplicate key.
- Mỗi node chỉ có tối đa một parent trong cây.
- Root rỗng biểu diễn cây không có phần tử.

### 11.3. Contract

| Thao tác | Precondition | Postcondition |
| --- | --- | --- |
| contains(k) | k thuộc miền key | Trả true iff k tồn tại; cây không đổi |
| insert(k) | k hợp lệ | Nếu chưa có thì thêm k; nếu có thì no-op |
| delete(k) | k hợp lệ | Nếu có thì xóa k; nếu không thì no-op |
| min() | Cây không rỗng | Trả key nhỏ nhất; cây không đổi |
| inorder() | Không có | Trả các key tăng dần |

### 11.4. Complexity contract

Với chiều cao h:

- Search/insert/delete: O(h).
- Inorder traversal: O(n).
- Min: O(h).
- BST thường không cân bằng có worst-case h = O(n).
- Balanced BST duy trì h = O(log n), đổi lại rotation/rebalancing.

Không được ghi search BST luôn O(log n) nếu chưa cam kết invariant cân bằng.

## 12. Đặc tả Min-Heap và Priority Queue

Priority queue mô tả phần tử có độ ưu tiên cao nhất được lấy ra trước. Min-heap là một cách triển khai phổ biến nếu key nhỏ hơn nghĩa là ưu tiên cao hơn.

### 12.1. Invariant

- Heap lưu n phần tử trong mảng.
- Với mọi index i > 0, parent(i) = floor((i - 1) / 2).
- Key tại parent không lớn hơn key tại child.
- Phần tử nhỏ nhất nằm ở root nếu dùng min-heap.

### 12.2. Contract

| Thao tác | Precondition | Postcondition |
| --- | --- | --- |
| push(x) | x có priority hợp lệ | Thêm x và khôi phục heap invariant |
| peek_min() | Heap không rỗng | Trả phần tử có priority nhỏ nhất; heap không đổi |
| pop_min() | Heap không rỗng | Trả và loại phần tử nhỏ nhất; heap invariant vẫn đúng |
| size() | Không có | Trả số phần tử |

### 12.3. Complexity

- peek_min(): O(1).
- push(): O(log n).
- pop_min(): O(log n).
- Build heap từ n phần tử: O(n) với bottom-up heapify.
- Space: O(n).

Nếu nhiều phần tử có cùng priority, contract cần quy định tie-breaking. Nếu caller yêu cầu FIFO trong cùng priority, implementation phải lưu sequence number hoặc cơ chế tương đương.

## 13. Đặc tả Graph

Graph có tập vertex V và edge E. Đặc tả cần chọn directed/undirected, weighted/unweighted, cho phép self-loop và parallel edges hay không.

### 13.1. Ví dụ contract cho directed simple graph

Giả sử graph có hướng, không trọng số, không self-loop và không có cạnh trùng:

- add_vertex(v): thêm vertex nếu chưa có; nếu đã có thì no-op.
- add_edge(u, v): yêu cầu u và v tồn tại; thêm cạnh u -> v nếu chưa có.
- remove_edge(u, v): xóa cạnh nếu có; nếu không thì no-op.
- neighbors(u): trả tập hoặc dãy các đỉnh kề đi ra từ u.
- has_edge(u, v): kiểm tra cạnh có tồn tại.

### 13.2. Invariant

- Mỗi edge có cả source và destination thuộc V.
- Không có self-loop nếu contract cấm.
- Không có duplicate edge nếu graph là simple graph.
- Nếu dùng adjacency list, mỗi neighbor trong list phải là vertex hợp lệ.
- Nếu graph undirected, edge u-v phải xuất hiện nhất quán ở adjacency của cả u và v.

### 13.3. Complexity phụ thuộc representation

| Thao tác | Adjacency list | Adjacency matrix |
| --- | --- | --- |
| Space | O(V + E) | O(V²) |
| has_edge(u, v) | O(degree(u)) với list; O(1) expected với set | O(1) |
| neighbors(u) | O(degree(u)) | O(V) |
| Add edge | O(degree(u)) nếu phải dò duplicate trong list; O(1) expected/amortized với set | O(1) |

Đặc tả complexity phải nói rõ representation hoặc điều kiện giả định. Không thể gán một complexity duy nhất cho ADT graph nếu implementation chưa được xác định.

## 14. Error semantics và failure atomicity

Một thao tác có thể thất bại vì input không hợp lệ, cấu trúc rỗng/đầy, hết bộ nhớ hoặc lỗi I/O. Đặc tả phải nói trạng thái sau lỗi.

### 14.1. Ba mức bảo đảm

- **No guarantee:** trạng thái sau lỗi không được cam kết; chỉ dùng nếu API thật sự yêu cầu như vậy và caller hiểu rủi ro.
- **Basic guarantee:** invariant vẫn đúng, nhưng một phần thay đổi có thể đã xảy ra.
- **Strong guarantee:** nếu thao tác thất bại, trạng thái logic không thay đổi so với trước thao tác.

Ví dụ insert vào dynamic array:

1. Cấp phát buffer mới.
2. Copy phần tử cũ và chèn phần tử mới vào buffer mới.
3. Chỉ sau khi mọi bước thành công mới đổi pointer hiện hành.

Đây là cách đạt strong guarantee nếu thao tác cấp phát/copy không gây side effect ngoài buffer mới.

### 14.2. Exception safety

Nếu API dùng exception, cần ghi:

- Exception nào có thể được ném.
- Điều kiện kích hoạt.
- Trạng thái cấu trúc sau exception.
- Input/iterator nào còn hợp lệ.

Không nên để caller đoán liệu một thao tác ném lỗi có thể đã thêm một nửa dữ liệu hay chưa.

### 14.3. No-op cũng là semantics

Nếu xóa key không tồn tại là no-op, contract cần nói size và nội dung không đổi. Nếu insert duplicate là update value, phải nói rõ. No-op không có nghĩa là implementation không được cấp phát hoặc cập nhật metadata, nhưng trạng thái logic quan sát được phải giữ đúng.

## 15. Đặc tả iterator và invalidation

Iterator cho phép duyệt cấu trúc. Các thao tác cập nhật có thể làm iterator mất hiệu lực.

Ví dụ contract cần nói:

- Iterator có duyệt theo thứ tự không?
- Có được phép sửa cấu trúc trong khi duyệt không?
- Insert có invalidate iterator không?
- Resize dynamic array có làm iterator cũ mất hiệu lực?
- Remove node hiện tại có quy tắc tiếp tục nào?
- Iterator có phải snapshot hay live view?

### 15.1. Ví dụ

| Cấu trúc | Thay đổi thường có thể invalidate |
| --- | --- |
| Dynamic array | Resize có thể làm mọi pointer/reference tới buffer cũ mất hiệu lực |
| Linked list | Xóa node có thể invalidate iterator trỏ đúng node đó |
| Hash map | Rehash có thể invalidate iterator theo bucket order |
| B+-tree | Split/merge có thể ảnh hưởng cursor nếu không có protocol ổn định |
| Persistent tree | Iterator gắn với root snapshot có thể tiếp tục ổn định nếu root còn sống |

Đây là hành vi phụ thuộc implementation. Contract phải nêu chính xác thay vì suy từ tên cấu trúc.

## 16. Ownership, aliasing và lifetime

Đặc tả cần nói ai sở hữu object được đưa vào hoặc trả ra.

### 16.1. Copy hay giữ tham chiếu?

Khi gọi put(key, value), hash map có thể:

- Giữ tham chiếu tới value.
- Copy value nông.
- Copy sâu.
- Chuyển ownership sang map theo một API ownership-aware.

Mỗi lựa chọn tạo semantics khác nhau nếu caller sửa value sau khi put.

### 16.2. Aliasing

~~~python
value = {"tags": ["red"]}
mapping = {"item": value}

value["tags"].append("large")
assert mapping["item"]["tags"] == ["red", "large"]
~~~

Map vẫn nhìn thấy thay đổi vì value là object mutable được chia sẻ. Nếu contract hứa snapshot độc lập, implementation phải copy hoặc yêu cầu payload immutable.

### 16.3. Return value

Nếu get() trả tham chiếu mutable nội bộ, caller có thể sửa dữ liệu mà không đi qua put(). API có thể:

- Trả immutable view.
- Trả bản sao.
- Trả mutable reference và công bố rõ caller được sửa.
- Cung cấp update callback/transaction để kiểm soát mutation.

### 16.4. Lifetime

Iterator, view hoặc reference có thể phụ thuộc container còn sống. Contract phải nói liệu caller được giữ reference sau khi remove/resize/destroy hay không.

## 17. Concurrency contract

Một cấu trúc dữ liệu không tự động thread-safe chỉ vì các thao tác riêng lẻ có vẻ đơn giản.

Các mức semantics thường gặp:

- **Not thread-safe:** caller tự đồng bộ mọi truy cập đồng thời.
- **Thread-safe operations:** mỗi thao tác đơn lẻ là nguyên tử theo contract.
- **Linearizable:** mỗi thao tác đồng thời có thể được xem như xảy ra tại một thời điểm duy nhất giữa invocation và response.
- **Snapshot iteration:** iterator duyệt snapshot ổn định, không nhìn thấy thay đổi sau khi snapshot được tạo.
- **Weakly consistent iteration:** iterator có thể thấy một số thay đổi đồng thời theo quy tắc được công bố.

### 17.1. Atomic operation không đồng nghĩa transaction

Nếu map cung cấp get() và put() thread-safe riêng lẻ, chuỗi:

~~~text
if get(key) is absent:
    put(key, value)
~~~

vẫn có thể bị hai thread thực hiện đồng thời và cả hai cùng thấy absent. Muốn thao tác check-and-insert nguyên tử, cần API như put_if_absent hoặc transaction/lock bao quanh cả chuỗi.

### 17.2. Đặc tả thứ tự

Nếu nhiều thread enqueue đồng thời, queue cần xác định thứ tự nào được bảo đảm. FIFO thường áp dụng theo thứ tự enqueue được linearize, không nhất thiết theo thời điểm caller bắt đầu gọi hàm.

## 18. Complexity phải ghi rõ điều kiện

Complexity contract cần chỉ ra:

- Biến đầu vào: n phần tử, h chiều cao, V vertex, E edge, capacity C?
- Average, expected, amortized hay worst-case?
- Có giả định hash phân bố tốt?
- Có giả định cây cân bằng?
- Có tính resize/rehash/compaction không?
- Có tính allocation và I/O không?
- Space là auxiliary space hay tổng memory?

### 18.1. Bốn cách ghi khác nhau

| Cách ghi | Ý nghĩa |
| --- | --- |
| O(1) worst-case | Mọi thao tác trong mô hình đều bị chặn hằng số |
| O(1) expected | Kỳ vọng theo giả định xác suất |
| O(1) amortized | Trung bình trên chuỗi thao tác; một thao tác riêng có thể đắt |
| O(1) average | Trung bình theo phân bố input được giả định; phải nói rõ phân bố |

### 18.2. Ví dụ

- Dynamic array append: O(1) amortized, O(n) worst-case khi resize.
- Hash map lookup: O(1) expected với hash tốt; O(n) worst-case.
- BST lookup: O(h); O(log n) nếu cân bằng, O(n) nếu lệch.
- Heap push/pop: O(log n) worst-case với binary heap.

Không dùng từ “nhanh” thay cho complexity contract.

## 19. Từ đặc tả tới test

Đặc tả có ích khi từng điều khoản được chuyển thành test có thể chạy. Một cách làm:

1. Liệt kê thao tác và trường hợp thành công.
2. Liệt kê trường hợp biên: rỗng, đầy, size 1, duplicate, index đầu/cuối.
3. Kiểm tra postcondition sau từng thao tác.
4. Kiểm tra invariant sau mỗi state transition.
5. Kiểm tra trạng thái không đổi sau thao tác read-only hoặc no-op.
6. Kiểm tra trạng thái sau exception.
7. Kiểm tra complexity bằng benchmark riêng, không dùng unit test để chứng minh Big-O.

### 19.1. Unit test theo bảng

Với mỗi operation, tạo bảng:

| Input/state | Kết quả mong đợi | Trạng thái sau |
| --- | --- | --- |
| pop trên stack rỗng | Empty result hoặc exception theo API | Vẫn rỗng |
| push một phần tử | Thành công | size = 1, top là phần tử đó |
| push None rồi pop | Trả Value(None) | Stack rỗng |
| enqueue A rồi B | Thành công | Front A, back B |
| dequeue queue rỗng | Empty result hoặc exception | Vẫn rỗng |

### 19.2. Test invariant

Invariant nên được kiểm tra sau mọi thao tác trong test, không chỉ ở cuối chuỗi. Nếu invariant bị phá ở bước 10 nhưng vô tình được sửa lại ở bước 20, test cuối có thể không phát hiện lỗi trung gian.

## 20. Property-based testing

Unit test kiểm tra các ví dụ đã chọn. Property-based testing sinh nhiều input/chuỗi thao tác để tìm trường hợp chưa nghĩ tới.

Ví dụ property cho stack:

- Sau push(x), size tăng đúng 1.
- Nếu stack không rỗng, pop trả phần tử được push gần nhất chưa bị pop.
- peek không thay đổi size hay thứ tự.
- Pop hết các phần tử trả đúng thứ tự ngược với thứ tự push.

Ví dụ property cho dynamic array:

- get(i) trả cùng giá trị với model list tại i.
- Sau append(x), size tăng 1 và phần tử cuối là x.
- Sau insert(i, x), phần tử x ở i và các phần tử cũ giữ thứ tự.
- Sau remove(i), kết quả bằng model list sau khi xóa i.

### 20.1. Ví dụ với Hypothesis

~~~python
from hypothesis import given, strategies as st


@given(st.lists(st.integers()))
def test_stack_lifo(values):
    stack = StackModel()
    for value in values:
        stack.push(value)

    popped = []
    while True:
        found, value = stack.try_pop()
        if not found:
            break
        popped.append(value)

    assert popped == list(reversed(values))
    assert stack.try_pop() == (False, None)
~~~

Property này kiểm tra LIFO trên nhiều dãy khác nhau, gồm cả dãy rỗng. Trong dự án thật, cần cài đặt StackModel hoặc adapter cho implementation đang kiểm thử.

### 20.2. Sinh chuỗi thao tác

Với cấu trúc có state, sinh sequence như:

~~~text
push(4), push(7), peek(), pop(), push(2), pop(), pop()
~~~

Sau mỗi thao tác, chạy cùng operation trên implementation và model tham chiếu rồi so sánh kết quả/trạng thái. Cách này gọi là model-based testing.

## 21. Differential testing

Differential testing so sánh hai implementation độc lập hoặc implementation đang kiểm thử với một model đơn giản.

Ví dụ:

- Dynamic array tùy biến so với Python list.
- Hash map tùy biến so với dict.
- BST so với sorted set/list model.
- Priority queue tùy biến so với heapq.
- Graph adjacency structure so với set các cạnh.

Model tham chiếu thường chậm hơn nhưng dễ tin cậy. Không cần dùng model làm production; nó đóng vai trò oracle để xác minh semantics.

### 21.1. Cẩn thận khi hai implementation chia sẻ cùng bug

Nếu cả implementation và model dùng chung thuật toán phức tạp, chúng có thể cùng sai. Model nên độc lập và đơn giản nhất có thể.

## 22. Mutation testing và coverage

Mutation testing cố ý đưa lỗi nhỏ vào code để xem test có phát hiện không:

- Đổi điều kiện index nhỏ hơn size thành nhỏ hơn hoặc bằng size.
- Đổi so sánh min-heap thành max-heap.
- Bỏ bước cập nhật size khi remove.
- Dùng điều kiện sai trong quy tắc BST duplicate.
- Không rehash một entry khi resize hash map.

Nếu test vẫn pass, có thể contract hoặc test chưa đủ mạnh.

Coverage đo code đã chạy, không chứng minh hành vi đúng. 100% line coverage vẫn có thể bỏ qua semantics duplicate, exception safety hoặc iterator invalidation.

## 23. Review đặc tả trước khi code

Checklist review:

- Tên thao tác có mô tả đúng hành vi?
- Input và output có kiểu/miền rõ?
- Duplicate và equality có được định nghĩa?
- Empty/full/boundary có semantics cụ thể?
- Precondition và postcondition có kiểm chứng được?
- Invariant có bao phủ toàn bộ trạng thái hợp lệ?
- No-op có được mô tả?
- Exception có bảo đảm trạng thái sau lỗi?
- Complexity có ghi expected/amortized/worst-case?
- Space có tính metadata/capacity không?
- Ownership, aliasing và lifetime có rõ?
- Iterator invalidation có được công bố?
- Concurrency semantics có rõ?
- Có test tương ứng cho từng điều khoản?

## 24. Mini project: đặc tả và kiểm chứng một bounded queue

**Bối cảnh:** Một queue có capacity cố định dùng trong pipeline producer-consumer. Queue không được tự tăng kích thước; khi đầy, enqueue phải báo thất bại mà không ghi đè phần tử cũ.

### 24.1. Contract

State:

- Buffer có capacity C > 0.
- head là vị trí đọc tiếp theo.
- tail là vị trí ghi tiếp theo.
- size nằm trong [0, C].

Invariant:

- 0 <= size <= C.
- head và tail luôn nằm trong [0, C).
- Queue rỗng khi size = 0.
- Queue đầy khi size = C.
- Các phần tử logic được đọc theo thứ tự FIFO, kể cả khi buffer wrap-around.

Operations:

| Thao tác | Precondition | Postcondition |
| --- | --- | --- |
| try_enqueue(x) | Không có | Nếu size < C thì thêm x, trả true; nếu đầy trả false và không đổi state |
| try_dequeue() | Không có | Nếu rỗng trả (false, None); nếu có trả (true, value) và giảm size |
| peek() | Không có | Trả cặp found/value, không đổi state |
| size() | Không có | Trả size hiện tại |
| is_full() | Không có | Trả true iff size = C |

### 24.2. Complexity

- try_enqueue: O(1) worst-case.
- try_dequeue: O(1) worst-case.
- peek, size, is_full: O(1).
- Space: O(C).

### 24.3. Test cases

1. Queue mới tạo có size 0 và rỗng.
2. Dequeue khi rỗng trả false và không đổi state.
3. Enqueue C phần tử thành công.
4. Enqueue phần tử thứ C+1 trả false và không ghi đè.
5. Dequeue trả đúng thứ tự FIFO.
6. Enqueue sau khi dequeue phải hoạt động qua wrap-around.
7. Payload None vẫn phân biệt được với queue rỗng.
8. Chạy sequence ngẫu nhiên và so với collections.deque model.

### 24.4. Tiêu chí hoàn thành

Project hoàn tất khi contract được review, mọi invariant có test, sequence ngẫu nhiên không lệch model, queue không overwrite khi đầy và complexity đúng với implementation ring buffer.

## 25. Bài tập tự luyện và gợi ý

### Bài 1 — ADT

ADT mô tả điều gì?

**Gợi ý:** Hành vi và các thao tác của kiểu dữ liệu, không phụ thuộc implementation.

### Bài 2 — Precondition

Điều kiện index phải nằm trong [0, size) khi gọi get(i) thuộc loại nào?

**Gợi ý:** Precondition.

### Bài 3 — Postcondition

Sau append(x), size tăng đúng một và phần tử cuối là x thuộc loại nào?

**Gợi ý:** Postcondition.

### Bài 4 — Invariant

Điều kiện 0 <= size <= capacity của dynamic array là gì?

**Gợi ý:** Invariant.

### Bài 5 — Stack

Stack dùng nguyên tắc nào?

**Gợi ý:** LIFO.

### Bài 6 — Queue

Queue dùng nguyên tắc nào?

**Gợi ý:** FIFO.

### Bài 7 — Empty semantics

Vì sao trả None khi pop stack rỗng có thể mơ hồ?

**Gợi ý:** None có thể là phần tử hợp lệ.

### Bài 8 — Bounded queue

Queue đầy thì contract cần xác định những hành vi nào?

**Gợi ý:** Block, reject, raise hoặc overwrite.

### Bài 9 — Dynamic array

Vì sao append là O(1) amortized nhưng có thể O(n) worst-case?

**Gợi ý:** Resize phải cấp phát và copy phần tử.

### Bài 10 — Hash map

Vì sao key mutable có thể phá invariant hash map?

**Gợi ý:** Hash/equality thay đổi khiến entry nằm sai bucket so với lookup.

### Bài 11 — BST

Nếu không cam kết cân bằng, worst-case search là bao nhiêu?

**Gợi ý:** O(n).

### Bài 12 — Heap

Với binary min-heap, phần tử nhỏ nhất nằm ở đâu?

**Gợi ý:** Root.

### Bài 13 — Graph

Đặc tả graph cần quyết định gì về self-loop và parallel edges?

**Gợi ý:** Có cho phép hay không.

### Bài 14 — Exception safety

Strong guarantee có nghĩa gì?

**Gợi ý:** Nếu thao tác thất bại, trạng thái logic không đổi.

### Bài 15 — Iterator

Vì sao resize dynamic array có thể invalidate iterator?

**Gợi ý:** Buffer có thể được cấp phát lại ở địa chỉ khác.

### Bài 16 — Ownership

Nếu map giữ tham chiếu tới dictionary mutable, caller sửa dictionary đó thì sao?

**Gợi ý:** Map nhìn thấy thay đổi qua alias.

### Bài 17 — Concurrency

Hai thao tác get và put thread-safe riêng lẻ có làm check-and-insert nguyên tử không?

**Gợi ý:** Không; cần một operation atomic hoặc transaction bao cả chuỗi.

### Bài 18 — Complexity

O(1) amortized có nghĩa mọi thao tác riêng lẻ đều O(1) không?

**Gợi ý:** Không; một thao tác có thể tốn O(n).

### Bài 19 — Property testing

Property nào kiểm tra LIFO?

**Gợi ý:** Pop toàn bộ phần tử phải trả thứ tự ngược với chuỗi push.

### Bài 20 — Model-based testing

Vì sao model tham chiếu nên đơn giản và độc lập?

**Gợi ý:** Giảm khả năng implementation và oracle cùng mắc một lỗi.

## 26. Checklist và tổng kết

Trước khi cài đặt cấu trúc dữ liệu, hãy kiểm:

1. **ADT:** hành vi công khai và tập operation là gì?
2. **Input/output:** kiểu và miền giá trị đã rõ?
3. **Precondition:** caller phải bảo đảm gì?
4. **Postcondition:** thành công thì điều gì đúng?
5. **Invariant:** mọi trạng thái hợp lệ phải thỏa điều gì?
6. **State transition:** thao tác thay đổi state ra sao?
7. **Boundary:** empty, full, zero, one, duplicate và invalid index?
8. **Errors:** exception/result và trạng thái sau lỗi?
9. **No-op:** thao tác trên key vắng mặt/duplicate có ý nghĩa gì?
10. **Complexity:** expected, amortized hay worst-case?
11. **Space:** auxiliary, capacity, metadata và retained objects?
12. **Ownership:** copy hay share input/output?
13. **Lifetime:** reference/iterator còn hợp lệ khi nào?
14. **Concurrency:** not thread-safe, atomic hay linearizable?
15. **Testing:** unit, property, differential và model-based tests?
16. **Review:** mỗi điều khoản có ít nhất một cách kiểm chứng?

### Những điểm cần nhớ

- Viết contract trước khi code giúp phát hiện semantics còn mơ hồ.
- ADT mô tả hành vi; implementation quyết định cách lưu trữ.
- Precondition là nghĩa vụ trước thao tác; postcondition là điều bảo đảm sau thao tác.
- Invariant phải được bảo toàn qua mọi state transition.
- Empty/full, duplicate, no-op và exception semantics phải được công bố.
- Complexity phải phân biệt expected, amortized và worst-case.
- Ownership, aliasing, iterator lifetime và concurrency ảnh hưởng tính đúng đắn.
- Model tham chiếu giúp kiểm thử implementation độc lập.
- Property-based và model-based testing tìm được chuỗi thao tác khó dự đoán.
- Coverage cao không thay thế việc kiểm chứng contract.

**Kết luận:** Đặc tả phép toán là hợp đồng giữa cấu trúc dữ liệu và caller. Trước khi chọn mảng, linked list, hash map, heap, tree hay graph representation, hãy xác định trạng thái hợp lệ, precondition, postcondition, invariant, error semantics và complexity. Một contract rõ giúp nhiều implementation có thể thay thế nhau mà vẫn giữ hành vi nhất quán; đồng thời tạo nền tảng cho unit test, property-based testing và review có hệ thống. Viết đặc tả trước không làm chậm việc cài đặt: nó giảm thời gian đoán ý nghĩa và sửa lỗi ở những trường hợp biên.

