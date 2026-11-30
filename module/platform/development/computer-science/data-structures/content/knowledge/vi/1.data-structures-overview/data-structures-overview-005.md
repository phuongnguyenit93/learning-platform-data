# Cấu trúc tuyến tính, phân cấp, đồ thị và kết hợp

Khi thiết kế chương trình, câu hỏi không chỉ là **lưu dữ liệu ở đâu** mà còn là **các phần tử liên hệ với nhau như thế nào** và **thao tác nào cần nhanh**. Một danh sách việc cần làm, cây thư mục, bản đồ đường đi và bộ nhớ đệm có thể cùng chứa các đối tượng, nhưng đòi hỏi những quan hệ và cách truy cập rất khác nhau.

Bài học thuộc chương **Tổng quan** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trong phạm vi nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, ta sẽ phân nhóm cấu trúc theo quan hệ dữ liệu, nhận diện **bất biến** cần duy trì và so sánh chi phí **thời gian – bộ nhớ** để lựa chọn cấu trúc phù hợp với bài toán.

## 1. Bức tranh tổng thể

Một **cấu trúc dữ liệu** quy định cách tổ chức và lưu trữ dữ liệu để hỗ trợ các thao tác như đọc, tìm kiếm, chèn, xóa và duyệt. Có thể nhìn các cấu trúc theo bốn nhóm chính:

| Nhóm | Quan hệ nổi bật | Đại diện | Bài toán thường gặp |
| --- | --- | --- | --- |
| **Tuyến tính** | Các phần tử có thứ tự trước–sau theo một dãy | Mảng, danh sách liên kết; stack và queue là các kiểu thao tác thường xây trên cấu trúc tuyến tính | Dữ liệu tuần tự, lịch sử thao tác, hàng chờ |
| **Phân cấp** | Quan hệ cha–con, bắt đầu từ một gốc | Cây, cây tìm kiếm nhị phân, heap, trie | Thư mục, phân loại, chỉ mục, hàng đợi ưu tiên |
| **Đồ thị** | Một đỉnh có thể liên hệ với nhiều đỉnh, có thể tạo chu trình | Đồ thị có hướng/vô hướng, có trọng số/không trọng số | Mạng xã hội, tuyến đường, quan hệ phụ thuộc |
| **Kết hợp** | Nhiều cấu trúc phối hợp để đạt nhiều mục tiêu truy cập | Danh sách kề, bộ nhớ đệm LRU, chỉ mục B+ tree | Tra cứu nhanh đồng thời giữ thứ tự, duyệt quan hệ, quét theo khoảng |

**Các nhóm không hoàn toàn tách biệt.** Cây cũng là một trường hợp đặc biệt của đồ thị: nếu bỏ hướng cha–con, cây là đồ thị liên thông và không có chu trình. Heap thường được lưu bằng mảng nhưng tuân theo quan hệ cây nhị phân. Bảng băm (`hash table`/`hash map`) chủ yếu tổ chức quan hệ **khóa → giá trị**, không được mô tả đầy đủ chỉ bằng nhãn “tuyến tính”, “phân cấp” hay “đồ thị”; nó rất hay được dùng độc lập hoặc làm thành phần của cấu trúc kết hợp.

### 1.1. Phân biệt cấu trúc lưu trữ và kiểu thao tác

**Stack** quy định *vào sau, ra trước* (LIFO); **queue** quy định *vào trước, ra trước* (FIFO). Đây là các **kiểu dữ liệu trừu tượng** (ADT): chúng mô tả hành vi phải có, còn phần cài đặt có thể dùng mảng động, danh sách liên kết hay bộ đệm vòng. Ngược lại, mảng và danh sách liên kết mô tả cụ thể hơn cách các phần tử được tổ chức.

Ví dụ, queue dùng mảng và liên tục xóa phần tử đầu có thể tốn `O(n)` mỗi lần vì phải dời các phần tử; queue dùng bộ đệm vòng hoặc deque hỗ trợ lấy đầu hàng đợi trong `O(1)`. **Cùng một ADT, cách cài đặt khác nhau có thể dẫn đến độ phức tạp khác nhau.**

### 1.2. Các ký hiệu độ phức tạp

- `n`: số phần tử trong cấu trúc; `V`: số đỉnh và `E`: số cạnh của đồ thị.
- `h`: chiều cao của cây; `L`: độ dài khóa, chẳng hạn số ký tự cần tra trong trie.
- `O(1)`: chi phí không tăng theo kích thước dữ liệu; `O(log n)`: tăng chậm; `O(n)`: tăng tuyến tính; `O(V + E)`: phụ thuộc cả đỉnh lẫn cạnh.
- **Trung bình/kỳ vọng** không đồng nghĩa **trường hợp xấu nhất**. Chẳng hạn tra cứu trong bảng băm thường có kỳ vọng `O(1)` khi hàm băm và cơ chế xử lý va chạm phù hợp, nhưng có thể suy giảm đến `O(n)`.
- **Bình quân phân bổ** (*amortized*) cho phép một số thao tác riêng lẻ đắt hơn nhưng tổng chi phí của nhiều thao tác vẫn thấp; ví dụ thêm vào cuối mảng động thường `O(1)` amortized dù đôi lúc phải cấp phát lại và sao chép `O(n)` phần tử.

Thời gian chỉ là một phần của lựa chọn. Cấu trúc có thêm con trỏ, bảng chỉ mục hoặc vùng dự phòng thường đổi **bộ nhớ** lấy tốc độ. Ngoài ký hiệu Big-O, còn phải xem tính cục bộ bộ nhớ (*cache locality*), khả năng truy cập đồng thời và quy mô dữ liệu thực tế.

## 2. Cấu trúc tuyến tính: tổ chức theo một dãy

Trong cấu trúc tuyến tính, mỗi phần tử có vị trí trong một trình tự. Quan hệ trước–sau là trung tâm, nhưng không nhất thiết mọi phần tử nằm liền nhau trong bộ nhớ.

### 2.1. Mảng và mảng động

Ví dụ một danh sách điểm số:

```text
Chỉ số:    0    1    2    3
Giá trị:  [7,   9,   6,   8]
```

Trong mô hình mảng thông dụng, phần tử được bố trí liên tiếp theo chỉ số. Nhờ đó `scores[2]` được truy cập trực tiếp trong `O(1)`. Mảng động như `list` của Python hoặc `ArrayList` của Java còn tự mở rộng dung lượng khi cần.

**Bất biến quan trọng:** các chỉ số từ `0` đến `n - 1` xác định đúng thứ tự và vị trí của phần tử; số phần tử sử dụng không vượt quá dung lượng đã cấp. Khi chèn vào giữa, các phần tử sau vị trí chèn phải được dời để giữ thứ tự.

| Thao tác trên mảng động | Chi phí thường gặp | Vì sao? |
| --- | --- | --- |
| Đọc/ghi theo chỉ số hợp lệ | `O(1)` | Tính vị trí trực tiếp |
| Duyệt hoặc tìm giá trị trong mảng chưa sắp xếp | `O(n)` | Có thể phải xem mọi phần tử |
| Thêm vào cuối | `O(1)` amortized | Đôi lúc mở rộng và sao chép toàn bộ |
| Chèn hoặc xóa ở giữa/đầu | `O(n)` | Phải dời các phần tử còn lại |

**Nên dùng khi:** thường xuyên truy cập theo vị trí, xử lý dữ liệu theo lô, cần tiết kiệm chi phí con trỏ và tận dụng tính cục bộ bộ nhớ. Nếu dữ liệu đã sắp xếp, tìm nhị phân có thể đạt `O(log n)` trên mảng, nhưng chèn giữ thứ tự vẫn thường `O(n)`.

### 2.2. Danh sách liên kết

Danh sách liên kết đơn nối mỗi nút với nút tiếp theo:

```text
head → [A | next] → [B | next] → [C | null]
```

Danh sách liên kết đôi có thêm liên kết `prev`, cho phép đi theo hai hướng. Các nút không cần nằm cạnh nhau trong bộ nhớ.

**Bất biến quan trọng:** `head` trỏ đến nút đầu hoặc `null` nếu rỗng; các liên kết phải tạo đúng chuỗi nút theo thứ tự, không làm thất lạc nút; với danh sách đôi, `node.next.prev == node` và `node.prev.next == node` phải đúng ở các liên kết hiện hữu.

Nếu **đã có con trỏ đến nút đứng trước vị trí cần sửa**, chèn nút ngay sau nó mất `O(1)`; xóa nút ngay sau nó cũng mất `O(1)` trên danh sách đơn. Tuy nhiên, **tìm vị trí hoặc phần tử theo giá trị vẫn là `O(n)`**. Muốn xóa một nút đã biết trong danh sách liên kết đơn thường còn cần biết nút đứng trước nó. Danh sách đôi thuận tiện hơn cho thao tác gỡ một nút đã có tham chiếu, đổi lại tốn thêm con trỏ và cập nhật liên kết.

**Nên dùng khi:** thường xuyên chèn, gỡ hoặc di chuyển nút đã được xác định sẵn. Nếu yêu cầu chính là `items[i]` nhanh, mảng thường thích hợp hơn vì danh sách liên kết cần đi qua từng nút (`O(n)`).

### 2.3. Stack và queue: khác biệt nằm ở quy tắc lấy phần tử

```text
Stack (LIFO):                       Queue (FIFO):

push A → push B → push C            enqueue A → B → C
              ┌───┐                 đầu → [A][B][C] ← cuối
top →         │ C │                 dequeue trả A trước
              │ B │
              │ A │
              └───┘
pop trả C trước
```

Với stack, chỉ đỉnh stack là nơi thao tác `push`, `pop`, `peek`. Với queue, phần tử được thêm ở cuối và lấy ra ở đầu. Hai quy tắc này là **bất biến hành vi**: nếu vi phạm, cấu trúc không còn thực hiện đúng hợp đồng LIFO/FIFO.

Ví dụ bằng Python:

```python
from collections import deque

# Stack: lịch sử thao tác, LIFO
history = []
history.append("nhập tiêu đề")
history.append("sửa mô tả")
last_action = history.pop()       # "sửa mô tả"

# Queue: công việc chờ xử lý, FIFO
jobs = deque(["job-A", "job-B"])
jobs.append("job-C")
next_job = jobs.popleft()        # "job-A"
```

Với cách cài đặt trên, thêm/lấy ở cuối `list` cho stack là `O(1)` amortized; hai đầu `deque` cho queue là `O(1)` mỗi thao tác. **Không nên dùng `list.pop(0)` cho hàng đợi lớn trong Python** vì xóa đầu mảng phải dời các phần tử còn lại, tốn `O(n)`.

Một vài ứng dụng tiêu biểu:

- **Stack:** undo, lời gọi hàm, duyệt sâu (DFS) dạng lặp, kiểm tra cặp ngoặc.
- **Queue:** xử lý yêu cầu theo thứ tự đến, duyệt rộng (BFS), mô phỏng dòng công việc.
- **Deque:** hỗ trợ thêm/lấy ở cả hai đầu, hữu ích cho cửa sổ trượt và một số bộ lập lịch.

## 3. Cấu trúc phân cấp: quan hệ cha–con

**Cây (tree)** biểu diễn các nút theo tầng. Trong cây có gốc, nút gốc không có cha, mỗi nút khác có đúng một cha, và đường từ gốc đến một nút là duy nhất.

```text
             A (gốc)
           /         \
          B           C
        /   \
       D     E
```

Ở đây `A` là cha của `B`, `C`; `B` là cha của `D`, `E`; `C`, `D`, `E` là nút lá. Khi tính chiều cao theo **số cạnh** của đường dài nhất từ gốc đến lá, cây trong hình có chiều cao `h = 2`.

**Bất biến chung:** không có chu trình trong quan hệ cha–con và không có nút con nào sở hữu hai cha trong cùng một cây. Thêm một cạnh tạo chu trình hoặc gán cùng một nút cho hai cha sẽ phá vỡ mô hình cây; khi bài toán cho phép nhiều cha, quan hệ đó thường phù hợp với đồ thị hơn.

### 3.1. Các biến thể cây giải quyết các mục tiêu khác nhau

| Cấu trúc | Bất biến riêng | Ưu thế | Lưu ý |
| --- | --- | --- | --- |
| **Cây phân cấp thông thường** | Mỗi nút có tối đa một cha; không có chu trình | Biểu diễn thư mục, tổ chức, danh mục | Không tự bảo đảm tìm một giá trị nhanh |
| **Cây tìm kiếm nhị phân (BST)** | Khóa ở cây con trái nhỏ hơn, cây con phải lớn hơn khóa nút, theo quy tắc xử lý khóa trùng đã chọn | Tìm/chèn/xóa theo thứ tự khóa trong `O(h)` | Nếu lệch hẳn, `h = O(n)`; cây cân bằng giữ `h = O(log n)` |
| **Heap nhị phân min/max** | Cây nhị phân hoàn chỉnh; cha có ưu tiên không lớn hơn/không nhỏ hơn các con | Xem phần tử ưu tiên cao nhất `O(1)`; thêm/lấy ra `O(log n)` | Không bảo đảm toàn bộ phần tử được sắp xếp |
| **Trie** | Đường từ gốc mã hóa tiền tố của khóa | Tìm khóa/tiền tố theo từng ký tự, thường `O(L)` nếu tra con hiệu quả | Có thể tốn nhiều bộ nhớ cho các nút và nhánh |

**BST và heap không thể dùng thay thế nhau chỉ vì đều là cây nhị phân.** BST có điều kiện sắp xếp theo nhánh trái/phải để tìm khóa. Min-heap chỉ bảo đảm khóa ở cha không lớn hơn khóa của con, nên phần tử nhỏ nhất ở gốc; tìm một phần tử tùy ý trong heap vẫn có thể cần `O(n)`.

Ví dụ min-heap lưu theo mảng:

```text
            2
          /   \
         5     3
        / \   /
       9   7 8

Mảng: [2, 5, 3, 9, 7, 8]
```

Với chỉ số bắt đầu từ `0`, nút tại `i` có con trái ở `2*i + 1`, con phải ở `2*i + 2` nếu các chỉ số đó còn tồn tại. Heap này dùng bộ nhớ `O(n)`, xem phần tử nhỏ nhất ở gốc trong `O(1)`, thêm hoặc lấy phần tử nhỏ nhất trong `O(log n)`; tạo heap từ một mảng bằng thuật toán `heapify` từ dưới lên có thể đạt `O(n)`.

### 3.2. Duyệt cây và chi phí

Duyệt sâu (DFS) đi theo nhánh trước khi chuyển sang nhánh khác; với cây nhị phân, các biến thể thường gặp là **preorder**, **inorder**, **postorder**. Duyệt rộng (BFS/level-order) đi từ tầng trên xuống tầng dưới, thường dùng queue.

Nếu mỗi nút được thăm đúng một lần, tổng thời gian duyệt cây là `O(n)`. DFS đệ quy dùng ngăn xếp lời gọi theo chiều sâu, cần tối đa `O(h)` bộ nhớ phụ; BFS có thể giữ cả một tầng trong hàng đợi, cần đến `O(n)` bộ nhớ phụ trong trường hợp xấu nhất. Vì vậy hai cách duyệt cùng `O(n)` thời gian nhưng có hành vi sử dụng bộ nhớ khác nhau.

**Ví dụ chọn cây:** cấu trúc thư mục có gốc, thư mục con và tệp con là phân cấp tự nhiên. Nhưng nếu một tài liệu thuộc nhiều nhóm độc lập hoặc có quan hệ tham chiếu chéo, mô hình chỉ có một cha sẽ không còn diễn tả đủ thông tin.

## 4. Đồ thị: mạng quan hệ không nhất thiết phân cấp

Một **đồ thị** gồm tập đỉnh `V` và tập cạnh `E`. Cạnh biểu diễn quan hệ giữa các đỉnh. Khác với cây, một đỉnh có thể liên hệ với nhiều đỉnh, có thể tồn tại nhiều đường đi giữa hai đỉnh và cũng có thể có chu trình.

Ví dụ quan hệ đường đi hai chiều:

```text
    A ─── B
    │     │
    C ─── D

E = {A-B, A-C, B-D, C-D}
```

Một số thuộc tính cần quyết định **trước** khi chọn cách lưu trữ:

- **Có hướng hay vô hướng:** `A → B` không nhất thiết cho phép `B → A`; đường hai chiều cho phép cả hai.
- **Có trọng số hay không:** cạnh có thể mang chi phí như khoảng cách, thời gian hoặc giá tiền.
- **Có chu trình hay không:** mạng đường đi thường có chu trình; đồ thị có hướng không chu trình (DAG) phù hợp với quan hệ phụ thuộc và thứ tự thực hiện.
- **Thưa hay dày:** nếu số cạnh nhỏ so với `V²`, đồ thị thưa; nếu nhiều cặp đỉnh có cạnh, đồ thị dày. Thuộc tính này ảnh hưởng mạnh đến cách biểu diễn.

### 4.1. Danh sách kề và ma trận kề

Hai cách biểu diễn phổ biến:

**Danh sách kề** lưu những hàng xóm của từng đỉnh:

```text
A: [B, C]
B: [A, D]
C: [A, D]
D: [B, C]
```

**Ma trận kề** lưu một ô cho mỗi cặp đỉnh; `1` biểu thị có cạnh:

```text
    A B C D
A   0 1 1 0
B   1 0 0 1
C   1 0 0 1
D   0 1 1 0
```

| Tiêu chí | Danh sách kề | Ma trận kề |
| --- | --- | --- |
| Bộ nhớ | `O(V + E)` | `O(V²)` |
| Liệt kê hàng xóm của `u` | `O(deg(u))` | `O(V)` |
| Kiểm tra cạnh `u → v` | `O(deg(u))` khi lưu dạng danh sách; kỳ vọng `O(1)` nếu dùng tập băm | `O(1)` |
| Phù hợp | Đồ thị thưa, duyệt hàng xóm thường xuyên | Đồ thị dày, cần kiểm tra cặp đỉnh nhanh |

Với đồ thị vô hướng, mỗi cạnh thường xuất hiện **hai lần** trong danh sách kề (`u` chứa `v`, `v` chứa `u`) và ma trận kề đối xứng. Với đồ thị có hướng chỉ ghi cạnh theo đúng hướng. Đây là **bất biến biểu diễn** cần giữ khi cập nhật dữ liệu.

### 4.2. Duyệt và tìm đường trên đồ thị

**BFS** dùng queue, duyệt theo số cạnh từ đỉnh xuất phát. Trên đồ thị **không trọng số** (hoặc mọi cạnh có cùng chi phí), BFS tìm được đường đi có **ít cạnh nhất**. **DFS** dùng stack hoặc đệ quy, thích hợp để khám phá thành phần liên thông, phát hiện chu trình và hỗ trợ sắp xếp topo trên DAG.

Vì đồ thị có thể có chu trình, khi duyệt phải ghi nhận các đỉnh đã thăm để tránh lặp vô hạn. Dưới đây là BFS trả về một đường đi ngắn nhất theo số cạnh:

```python
from collections import deque

def shortest_path_unweighted(graph, start, goal):
    queue = deque([start])
    previous = {start: None}  # Đã thăm và lưu đỉnh trước đó

    while queue:
        current = queue.popleft()
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = previous[current]
            return list(reversed(path))

        for neighbor in graph.get(current, []):
            if neighbor not in previous:
                previous[neighbor] = current
                queue.append(neighbor)

    return None  # Không có đường đi

graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C"],
}

print(shortest_path_unweighted(graph, "A", "D"))
# ['A', 'B', 'D']
```

Với danh sách kề, BFS và DFS đều có thời gian `O(V + E)` nếu xét toàn bộ đồ thị, và dùng đến `O(V)` bộ nhớ phụ để lưu tập đã thăm/cấu trúc duyệt. Trong ví dụ, dictionary `previous` vừa đánh dấu đỉnh đã thăm vừa lưu thông tin dựng đường đi. Thứ tự hàng xóm có thể khiến BFS chọn **một đường ngắn nhất khác** khi có nhiều đáp án cùng số cạnh.

**Không áp dụng kết luận về đường ngắn nhất của BFS cho đồ thị có trọng số tùy ý.** Với trọng số không âm, một lựa chọn thường gặp là Dijkstra kết hợp danh sách kề với priority queue cài bằng min-heap; với heap nhị phân, một cách cài đặt phổ biến có độ phức tạp `O((V + E) log V)` theo các giả định chuẩn. Cạnh trọng số âm đòi hỏi xem xét thuật toán khác hoặc điều kiện bổ sung.

## 5. Cấu trúc kết hợp: phối hợp nhiều ưu điểm

Nhiều bài toán yêu cầu hai hay nhiều tính chất cùng lúc, chẳng hạn “tra cứu nhanh theo mã” **và** “biết đối tượng nào lâu không sử dụng nhất”. Một cấu trúc đơn lẻ có thể không đáp ứng tốt cả hai mục tiêu. Khi đó, ta kết hợp nhiều cấu trúc nhưng phải **đồng bộ chúng bằng các bất biến chung**.

| Kết hợp | Thành phần | Mục tiêu của sự phối hợp |
| --- | --- | --- |
| **Danh sách kề** | Mảng/map các đỉnh + danh sách hoặc tập các đỉnh kề | Tra cứu hàng xóm và duyệt đồ thị thưa mà không tạo ma trận `V²` |
| **LRU cache** | Bảng băm + danh sách liên kết đôi | Tìm mục theo khóa và cập nhật vị trí gần dùng nhất trong kỳ vọng `O(1)` |
| **Dijkstra** | Đồ thị lưu bằng danh sách kề + min-heap + bảng khoảng cách | Duyệt cạnh và luôn lấy đỉnh có khoảng cách tạm thời nhỏ nhất |
| **Trie với map con** | Cây tiền tố + bảng băm tại các nút | Đi theo ký tự mà không cấp sẵn mảng lớn cho mọi ký tự có thể có |
| **B+ tree** | Cây tìm kiếm cân bằng nhiều nhánh + liên kết giữa các nút lá | Tra cứu theo khóa và quét dữ liệu theo khoảng có thứ tự |

### 5.1. Ví dụ: bộ nhớ đệm LRU

Giả sử cache chỉ giữ tối đa **3** mục và phải loại mục **ít được dùng gần đây nhất** (*Least Recently Used*):

```text
put(A), put(B), put(C)  →  C ↔ B ↔ A
get(A)                 →  A ↔ C ↔ B
put(D)                 →  D ↔ A ↔ C   (loại B)

                         ↑ gần đây nhất      ↑ lâu nhất
```

Nếu chỉ dùng bảng băm, ta tìm mục theo khóa nhanh nhưng không biết ngay mục nào ít được dùng gần đây nhất. Nếu chỉ dùng danh sách liên kết, việc cập nhật thứ tự nhanh khi có nút nhưng phải đi tìm khóa qua từng nút. Kết hợp cả hai:

1. **Bảng băm** lưu `key → tham chiếu đến nút` trong danh sách.
2. **Danh sách liên kết đôi** xếp các nút theo thời gian sử dụng; đầu là mới nhất, cuối là cũ nhất.
3. Khi `get(key)` thành công, tìm nút qua bảng băm rồi gỡ và đưa nút lên đầu.
4. Khi thêm mục vượt sức chứa, bỏ nút cuối và đồng thời xóa khóa tương ứng khỏi bảng băm.

**Bất biến kép:** mỗi khóa trong bảng băm phải trỏ đúng một nút đang nằm trong danh sách; mỗi nút còn tồn tại trong danh sách phải có mục bảng băm tương ứng; vị trí các nút phản ánh thứ tự sử dụng. Nếu chỉ cập nhật một trong hai thành phần, cache có thể trả dữ liệu đã bị loại hoặc xóa nhầm mục.

Tra cứu bảng băm có kỳ vọng `O(1)` và việc di chuyển/gỡ một nút đã biết trong danh sách đôi tốn `O(1)`, nên `get` và `put` của LRU cache chuẩn có **kỳ vọng `O(1)`**, với chi phí bộ nhớ `O(capacity)` cho cả bảng băm lẫn nút và liên kết.

### 5.2. Kết hợp không tự động làm mọi thao tác nhanh hơn

Mỗi chỉ mục bổ sung đều cần được cập nhật khi dữ liệu thay đổi. Ví dụ, dùng min-heap để chọn tác vụ có ưu tiên cao nhất là thuận tiện, nhưng nếu còn cần xóa **tùy ý** một tác vụ theo ID, heap đơn thuần không cho phép tìm vị trí tác vụ đó trong `O(1)`. Có thể bổ sung map `ID → vị trí trong heap` hoặc dùng kỹ thuật đánh dấu xóa trễ; cả hai cách đều phát sinh bất biến mới phải duy trì.

Quy tắc thiết kế: **chỉ kết hợp khi yêu cầu thao tác thực sự cần**, và ghi rõ dữ liệu nào được lưu trùng, thành phần nào là nguồn sự thật, cập nhật nào phải diễn ra cùng nhau.

## 6. So sánh độ phức tạp để lựa chọn

Bảng sau mô tả những thao tác tiêu biểu. Các giá trị phụ thuộc giả định được nêu trong từng dòng; chúng không phải cam kết hiệu năng của mọi thư viện hay mọi cách cài đặt.

| Cấu trúc / cách cài đặt | Thao tác thế mạnh | Thao tác bất lợi hoặc điều kiện | Bộ nhớ |
| --- | --- | --- | --- |
| **Mảng động** | Truy cập theo chỉ số `O(1)`; thêm cuối `O(1)` amortized | Tìm giá trị chưa sắp xếp `O(n)`; chèn/xóa giữa `O(n)` | `O(n)` phần tử và dung lượng dự phòng |
| **Danh sách liên kết** | Chèn/gỡ sau nút đã biết `O(1)`; với danh sách đôi, gỡ nút đã biết `O(1)` | Tìm theo giá trị hoặc vị trí `O(n)` | `O(n)` nút và con trỏ |
| **Stack / queue cài phù hợp** | `push/pop` hoặc `enqueue/dequeue` `O(1)` amortized/`O(1)` | Không tối ưu cho truy cập tùy ý | `O(n)` |
| **Bảng băm** | Tìm/chèn/xóa theo khóa kỳ vọng `O(1)` | Trường hợp xấu nhất có thể `O(n)`; không tự duy trì thứ tự khóa | `O(n)` trung bình theo số phần tử và dung lượng bảng |
| **BST cân bằng** | Tìm/chèn/xóa `O(log n)` | BST không cân bằng có thể suy giảm tới `O(n)` | `O(n)` |
| **Min-/max-heap nhị phân** | Xem đầu `O(1)`; thêm/lấy đầu `O(log n)` | Tìm phần tử bất kỳ `O(n)` | `O(n)` |
| **Đồ thị – danh sách kề** | Duyệt BFS/DFS `O(V + E)`; liệt kê hàng xóm hiệu quả | Kiểm tra cạnh bằng danh sách thường `O(deg(u))` | `O(V + E)` |
| **Đồ thị – ma trận kề** | Kiểm tra cạnh `O(1)` | Liệt kê hàng xóm `O(V)`; chiếm chỗ trên đồ thị thưa | `O(V²)` |

Đừng chỉ so một con số Big-O: cần xác định **thao tác nào diễn ra nhiều**, **quy mô nào là thực tế**, **có cần giữ thứ tự hay không**, **chấp nhận bộ nhớ bao nhiêu** và **trường hợp xấu nhất có quan trọng không**. Ví dụ, một danh sách vài chục phần tử có thể dùng mảng đơn giản hiệu quả hơn một hệ thống con trỏ phức tạp, dù chi phí chèn giữa mảng là `O(n)`.

## 7. Từ yêu cầu bài toán đến cấu trúc phù hợp

Có thể ra quyết định bằng bốn câu hỏi theo thứ tự:

1. **Quan hệ dữ liệu là gì?** Một dãy có thứ tự, một hệ phân cấp một cha, một mạng nhiều quan hệ hay ánh xạ khóa–giá trị?
2. **Các thao tác chủ đạo là gì?** Truy cập vị trí, thêm cuối, lấy đầu, tra theo ID, lấy ưu tiên cao nhất, tìm đường hoặc duyệt một khoảng?
3. **Bất biến nào phải giữ?** LIFO/FIFO, cha–con không chu trình, trật tự BST, quan hệ heap, tính đối xứng cạnh vô hướng, hay đồng bộ map với danh sách?
4. **Đánh đổi nào chấp nhận được?** Thời gian trung bình hay xấu nhất, bộ nhớ cho con trỏ/chỉ mục, chi phí cập nhật và độ phức tạp cài đặt?

Xét một **nền tảng học tập** có bài giảng, người học và các tác vụ nền:

| Nhu cầu | Cấu trúc gợi ý | Giải thích |
| --- | --- | --- |
| Hiển thị các bài theo thứ tự trong một chương | Mảng động | Duyệt tuần tự, truy cập phần tử theo chỉ số nhanh |
| Tổ chức chương → mục → bài với mỗi mục thuộc một cha | Cây | Diễn tả rõ cấu trúc phân cấp |
| Biểu diễn “học A trước B”, một bài có nhiều tiên quyết | Đồ thị có hướng; DAG nếu không cho phép chu trình phụ thuộc | Quan hệ tiên quyết có thể có nhiều nhánh hợp lại, không còn là một cây |
| Tìm thông tin bài theo mã bài | Bảng băm | Tra cứu theo khóa với kỳ vọng `O(1)` |
| Xử lý lần lượt các yêu cầu chấm bài đến máy chủ | Queue | Giữ thứ tự FIFO của công việc chờ |
| Chọn tác vụ có thời điểm chạy sớm nhất | Min-heap / priority queue | Lấy ưu tiên nhỏ nhất ở đầu; chèn và lấy đầu `O(log n)` |
| Giữ nhanh các bài vừa được truy cập | LRU cache (map + danh sách liên kết đôi) | Vừa tra nhanh vừa loại được bài lâu chưa dùng |

Điểm quan trọng ở ví dụ là **cùng một hệ thống có thể cần nhiều cấu trúc**, mỗi cấu trúc giải quyết một quan hệ hoặc một nhóm thao tác cụ thể. Một cấu trúc duy nhất cho toàn bộ dữ liệu hiếm khi là quyết định tốt.

## 8. Những nhầm lẫn cần tránh

1. **“Cấu trúc tuyến tính luôn có bộ nhớ liên tiếp.”** Sai: mảng thường liên tiếp, còn danh sách liên kết dùng các nút nối bằng tham chiếu.
2. **“Cây nào cũng tìm kiếm `O(log n)`.”** Sai: cây phân cấp thường không có điều kiện sắp xếp; BST lệch có thể cao `O(n)`; BST cân bằng mới giữ đường đi tìm kiếm `O(log n)`.
3. **“Heap là mảng đã sắp xếp.”** Sai: heap chỉ bảo đảm quan hệ ưu tiên giữa cha và con; không bảo đảm thứ tự toàn bộ mảng.
4. **“Dùng bảng băm là luôn `O(1)`.”** Sai: đó thường là chi phí kỳ vọng, tùy hàm băm, tải bảng và va chạm; xấu nhất có thể `O(n)`.
5. **“BFS luôn tìm đường rẻ nhất.”** Sai: BFS tối ưu theo số cạnh trên đồ thị không trọng số hoặc các cạnh có chi phí bằng nhau; với trọng số khác nhau phải chọn thuật toán phù hợp.
6. **“Thêm chỉ mục phụ không có giá phải trả.”** Sai: mỗi chỉ mục tốn bộ nhớ, cần cập nhật nhất quán và có thể làm thao tác ghi phức tạp hơn.
7. **“Một nút có hai cha vẫn là cây thông thường.”** Sai trong mô hình cây có gốc cơ bản; quan hệ nhiều cha cần mô hình đồ thị hoặc biểu diễn chuyên biệt.

## 9. Ghi nhớ trọng tâm

- **Tuyến tính** đặt trọng tâm vào thứ tự các phần tử; mảng tối ưu truy cập theo chỉ số, danh sách liên kết thuận tiện sửa liên kết tại nút đã biết, stack/queue ràng buộc cách thêm và lấy.
- **Phân cấp** đặt trọng tâm vào quan hệ cha–con; BST dùng tính thứ tự để tìm khóa, heap dùng tính ưu tiên để lấy phần tử đầu, còn cây thường chỉ diễn tả cấu trúc.
- **Đồ thị** mô tả các quan hệ tổng quát, kể cả nhiều đường đi và chu trình; cách lưu danh sách kề hay ma trận kề phải phù hợp độ thưa/dày và thao tác truy vấn.
- **Kết hợp** đáp ứng nhiều yêu cầu bằng cách phối hợp cấu trúc; lợi ích chỉ bền vững khi duy trì đầy đủ bất biến giữa các thành phần.

Khi gặp một bài toán mới, hãy mô tả quan hệ dữ liệu, liệt kê thao tác cần tối ưu, xác định bất biến và ước lượng cả thời gian lẫn bộ nhớ. Đó là cơ sở để lựa chọn cấu trúc dữ liệu một cách có lý do, thay vì chọn theo tên quen thuộc.
