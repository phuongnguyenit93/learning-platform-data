# Lộ trình học từ cấu trúc cơ bản đến cấu trúc chuyên dụng

## 1. Vì sao cần một lộ trình?

Cấu trúc dữ liệu không chỉ là cách lưu giá trị trong bộ nhớ. Mỗi cấu trúc duy trì một số **bất biến** (điều luôn phải đúng sau mọi thao tác), cung cấp những **thao tác** nhất định và đánh đổi giữa **thời gian thực thi**, **bộ nhớ sử dụng** và **độ phức tạp khi triển khai**. Cùng một bài toán, lựa chọn cấu trúc khác nhau có thể biến thao tác thường xuyên từ tuyến tính thành gần như hằng số, hoặc khiến hệ thống tốn bộ nhớ mà không thu được lợi ích.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, mục tiêu là xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; đồng thời biết phân tích bất biến, thao tác, độ phức tạp về thời gian và bộ nhớ để chọn cấu trúc phù hợp. Chương **Tổng quan** này trình bày thứ tự học, tiêu chí hoàn thành từng chặng và cách nối các kiến thức thành năng lực giải bài toán thực tế.

Sau bài học, bạn nên có thể:

1. Giải thích vì sao nên học cấu trúc tuyến tính trước khi đến cây, heap, đồ thị và cấu trúc chuyên dụng.
2. Với một cấu trúc bất kỳ, nêu được bất biến, thao tác chính, chi phí thời gian và không gian.
3. So sánh các lựa chọn dựa trên **mẫu truy cập dữ liệu** thay vì chỉ nhớ tên hoặc một con số Big-O.
4. Thiết kế lộ trình luyện tập, biết thời điểm có thể chuyển sang chủ đề tiếp theo.

## 2. Bản đồ kiến thức: học theo quan hệ phụ thuộc

~~~mermaid
flowchart TD
    A["Nền tảng: bộ nhớ, Big-O, bất biến"] --> B["Mảng và mảng động"]
    B --> C["Danh sách liên kết"]
    B --> D["Stack và queue"]
    C --> D
    B --> E["Bảng băm: map và set"]
    D --> F["Cây: nút, cạnh, duyệt cây"]
    F --> G["Cây tìm kiếm và heap"]
    D --> H["Đồ thị: biểu diễn, BFS, DFS"]
    E --> H
    F --> H
    E --> I["Cấu trúc chuyên dụng"]
    G --> I
    H --> I
~~~

Sơ đồ diễn tả **thứ tự khuyến nghị**, không phải điều kiện cứng: chẳng hạn có thể học bảng băm trước danh sách liên kết. Tuy nhiên, khi đã hiểu cách lưu trữ tuần tự, tham chiếu giữa các nút, chính sách lấy phần tử và chi phí thao tác, các cấu trúc phức tạp sẽ dễ lý giải hơn.

Một cách chia chặng học:

| Chặng | Nội dung trung tâm | Năng lực cần đạt trước khi chuyển tiếp |
| --- | --- | --- |
| 0. Nền tảng | Mô hình bộ nhớ, Big-O, bất biến | Giải thích được vì sao một vòng lặp hoặc thao tác tốn O(n) |
| 1. Lưu trữ tuyến tính | Mảng, mảng động, danh sách liên kết | Phân biệt truy cập theo chỉ số và thao tác nối/xóa nút |
| 2. Chính sách truy cập | Stack, queue | Dùng LIFO/FIFO đúng mục đích, tự cài đặt bằng cấu trúc nền |
| 3. Truy cập theo khóa | Hash map, hash set | Giải thích được hàm băm, va chạm và chi phí kỳ vọng |
| 4. Dữ liệu phân cấp và ưu tiên | Cây, cây tìm kiếm, heap | Duyệt cây, nhận biết suy biến, xử lý phần tử ưu tiên nhất |
| 5. Quan hệ tổng quát | Đồ thị | Biểu diễn đồ thị, duyệt BFS/DFS, đánh giá O(V + E) |
| 6. Chuyên dụng và tích hợp | Trie, DSU, LRU, Fenwick/segment tree (mở rộng) | Chọn cấu trúc dựa trên loại truy vấn và giới hạn tài nguyên |

## 3. Bốn câu hỏi phải giữ xuyên suốt

**1. Dữ liệu được biểu diễn thế nào?** Mảng động thường lưu tham chiếu trong vùng liên tiếp; danh sách liên kết lưu các nút trỏ sang nhau; bảng băm ánh xạ khóa đến vị trí lưu trữ; đồ thị có thể dùng danh sách kề hoặc ma trận kề. Cách biểu diễn quyết định chi phí truy cập và bộ nhớ phụ.

**2. Bất biến nào phải được bảo toàn?** Stack chỉ cho thêm/lấy ở đỉnh; queue xử lý theo thứ tự vào trước ra trước; cây tìm kiếm nhị phân có quy tắc thứ tự giữa các nhánh; min-heap đòi khóa ở cha không lớn hơn khóa ở con. Khi viết một thao tác, cần chứng minh hoặc kiểm tra nó không phá vỡ bất biến.

**3. Thao tác nào chiếm phần lớn tải thực tế?** Cần phân biệt tra cứu, chèn, xóa, duyệt, tìm phần tử nhỏ nhất, lấy phần tử cũ nhất và kiểm tra kết nối. Một cấu trúc tối ưu cho thao tác này có thể bất lợi với thao tác khác.

**4. Độ phức tạp được đo trong điều kiện nào?** Phân biệt trường hợp xấu nhất, trung bình/kỳ vọng và **khấu hao (amortized)**. Ví dụ, thêm cuối mảng động có thể mất O(n) lúc mở rộng bộ nhớ, nhưng chi phí khấu hao trên một chuỗi thao tác thêm là O(1). Đừng quên chi phí bộ nhớ và hằng số ẩn khi dữ liệu nhỏ.

> Quy tắc ghi nhớ: mỗi khi học một cấu trúc, hãy viết được một câu về **bất biến**, một bảng về **thao tác**, một ví dụ về **trường hợp sử dụng**, và một phản ví dụ về **khi không nên chọn**.

## 4. Chặng 0 — Nền tảng trước khi chọn cấu trúc

### Kiến thức cần nắm

- **Độ phức tạp thời gian:** O(1), O(log n), O(n), O(n log n), O(n²) theo kích thước đầu vào; biết cộng chi phí thao tác liên tiếp và nhận ra vòng lặp lồng nhau.
- **Độ phức tạp bộ nhớ:** phần lưu trữ dữ liệu so với bộ nhớ phụ do thuật toán sử dụng; phân biệt sao chép dữ liệu và lưu tham chiếu.
- **Bất biến:** phát biểu bằng ngôn ngữ kiểm chứng được, ví dụ “sau mỗi lần lấy khỏi queue, các phần tử còn lại giữ nguyên thứ tự đến”.
- **Mô hình thao tác:** biết xác định rõ đầu vào, đầu ra, tiền điều kiện, hậu điều kiện, trường hợp rỗng, trùng lặp và vượt dung lượng.

**Bài tập khởi động:** Cho một dãy n phần tử, ước lượng chi phí (a) lấy phần tử ở chỉ số i, (b) tìm một giá trị chưa biết vị trí, (c) chèn vào đầu, (d) duyệt toàn bộ. Giải thích bằng số phần tử có thể phải đọc hoặc dời, thay vì chỉ ghi Big-O.

**Điểm qua chặng:** Với mỗi câu trả lời, bạn chỉ ra được **điều kiện áp dụng**. Chẳng hạn truy cập O(1) theo chỉ số chỉ có ý nghĩa khi cấu trúc hỗ trợ ánh xạ trực tiếp chỉ số đến vị trí lưu trữ.

## 5. Chặng 1 — Mảng và danh sách liên kết

### Mảng và mảng động

Mảng cung cấp khả năng truy cập trực tiếp theo chỉ số trong O(1). Trong **mảng động**, số phần tử có thể tăng; khi hết sức chứa, chương trình cần cấp phát vùng lớn hơn và sao chép tham chiếu/phần tử. Việc chèn hoặc xóa giữa dãy thường phải dời các phần tử phía sau, nên tốn O(n).

Các bất biến đáng kiểm tra: chỉ số hợp lệ nằm trong khoảng [0, n), thứ tự phần tử được giữ đúng sau khi chèn/xóa, số phần tử không vượt dung lượng đã cấp phát. Ở những ngôn ngữ có mảng động như Python, **list** là một ví dụ hữu ích, nhưng chi tiết quản lý dung lượng là đặc thù của runtime.

### Danh sách liên kết

Một danh sách liên kết đơn chứa các nút có **giá trị** và **tham chiếu đến nút tiếp theo**. Với danh sách liên kết đôi, mỗi nút còn tham chiếu về nút trước. Có thể thêm ở đầu trong O(1), nhưng muốn truy cập phần tử thứ i thường phải đi qua i nút, tức O(n). Muốn chèn/xóa tại một vị trí bất kỳ cũng phải tính **thời gian tìm vị trí**; chỉ khi đã có đủ tham chiếu đến nút liên quan, thao tác nối lại liên kết mới là O(1).

Các bất biến cần kiểm tra: **head** trỏ đúng nút đầu (hoặc rỗng), **tail** trỏ đúng nút cuối nếu có lưu tail, đường liên kết không vô tình tạo chu trình, và số nút khớp với kích thước khai báo.

| Câu hỏi thực hành | Mảng động | Danh sách liên kết |
| --- | --- | --- |
| Cần lấy phần tử thứ i nhiều lần? | Phù hợp, O(1) | Không thuận lợi, O(n) |
| Cần duyệt toàn bộ? | O(n), thường có lợi về tính cục bộ bộ nhớ | O(n), phải đi theo tham chiếu |
| Cần thêm/xóa đầu dãy liên tục? | Thường O(n) vì dời phần tử | O(1) nếu quản lý head đúng |
| Cần chèn sau nút đã biết? | Có thể phải dời O(n) phần tử | O(1) khi có đủ tham chiếu |
| Bộ nhớ cho mỗi phần tử? | Có thể có dung lượng dự phòng | Có thêm tham chiếu giữa các nút |

**Thực hành:** Tự cài đặt danh sách liên kết đơn với các thao tác thêm đầu, thêm cuối, tìm kiếm, xóa nút đầu và duyệt. Sau mỗi thao tác, kiểm tra head/tail, kích thước, trường hợp danh sách rỗng hoặc chỉ một nút. Sau đó đo/đếm chi phí khi thêm 10, 100, 1.000 phần tử vào đầu mảng động và đầu danh sách liên kết.

**Điểm qua chặng:** Bạn giải thích được vì sao “chèn danh sách liên kết O(1)” là phát biểu **thiếu điều kiện** nếu chưa có tham chiếu tới vị trí cần chèn.

## 6. Chặng 2 — Stack và queue: trật tự xử lý

**Stack** là kiểu dữ liệu trừu tượng hoạt động theo **LIFO** (vào sau ra trước). Thao tác điển hình: push, pop, peek. **Queue** hoạt động theo **FIFO** (vào trước ra trước), thường có enqueue, dequeue, front. Chúng mô tả *quy tắc truy cập*, còn phần lưu trữ có thể dùng mảng động, danh sách liên kết hoặc bộ đệm vòng.

| Cấu trúc | Bất biến chính | Tình huống phù hợp |
| --- | --- | --- |
| Stack | Chỉ phần tử ở đỉnh được lấy ra trước | Undo/redo, xử lý dấu ngoặc, mô phỏng lời gọi hàm |
| Queue | Phần tử vào trước được lấy ra trước | Hàng đợi công việc, mô phỏng yêu cầu, duyệt theo chiều rộng |
| Circular queue | Đầu/cuối di chuyển theo vòng, quản lý chính xác trạng thái đầy/rỗng | Bộ đệm giới hạn dung lượng, luồng dữ liệu |

Với cách triển khai phù hợp, push/pop của stack và enqueue/dequeue của queue đều O(1), riêng việc mở rộng mảng động có thể khiến một lần push tốn O(n), nhưng chi phí khấu hao vẫn O(1).

Ví dụ Python cho thấy sự khác biệt giữa thao tác đúng và sai cấu trúc:

~~~python
from collections import deque

# Stack: dùng cuối list làm đỉnh.
undo_stack = []
undo_stack.append("sửa tiêu đề")
undo_stack.append("xóa dòng")
print(undo_stack.pop())  # "xóa dòng" — hành động mới nhất

# Queue: dùng deque để lấy ở đầu với O(1).
work_queue = deque(["yêu cầu A", "yêu cầu B"])
work_queue.append("yêu cầu C")
print(work_queue.popleft())  # "yêu cầu A" — đến sớm nhất
~~~

**Lưu ý:** Trong Python, lấy phần tử đầu bằng **list.pop(0)** thường tốn O(n) vì phải dời phần tử còn lại. Với hàng đợi FIFO, **collections.deque** thích hợp hơn.

**Thực hành:** Viết bộ kiểm tra dấu ngoặc cân bằng bằng stack; viết bộ mô phỏng cửa hàng nhận và xử lý yêu cầu bằng queue. Thử đầu vào rỗng, yêu cầu trùng và nhiều lượt thêm/lấy. Giải thích vì sao đổi LIFO thành FIFO làm thay đổi kết quả.

**Điểm qua chặng:** Bạn phân biệt được **kiểu dữ liệu trừu tượng** (stack/queue) với **cấu trúc dùng để hiện thực** nó (mảng, linked list, ring buffer).

## 7. Chặng 3 — Bảng băm: truy cập theo khóa

Khi yêu cầu chuyển từ “lấy phần tử thứ i” sang “tìm giá trị theo mã định danh”, nên học **hash map** (khóa → giá trị) và **hash set** (tập khóa). Bảng băm dùng hàm băm để xác định vị trí ứng viên, rồi xử lý **va chạm** khi nhiều khóa rơi vào cùng vùng lưu trữ.

Các khái niệm cần nắm: tính ổn định của phép băm đối với cùng khóa, so sánh khóa đúng, hệ số tải (**load factor**), tái phân bố (**rehash**) và chiến lược va chạm như chaining hoặc open addressing. Bất biến then chốt là mỗi khóa hiện diện theo đúng quy tắc duy nhất, và tra cứu vẫn tìm được khóa sau thêm/xóa/rehash.

| Thao tác | Chi phí thường kỳ vọng | Điều kiện/cảnh báo |
| --- | --- | --- |
| Thêm hoặc cập nhật theo khóa | O(1) | Hàm băm phân bố tốt và bảng được quản lý tải |
| Tra cứu theo khóa | O(1) | Trường hợp xấu nhất của bảng băm tổng quát có thể O(n) |
| Xóa theo khóa | O(1) | Phải xử lý va chạm và phần tử đã xóa đúng cách |
| Duyệt tất cả n mục | O(n) | Bảng băm không tự bảo đảm thứ tự khóa đã sắp xếp |

Ví dụ: hệ thống tra cứu thông tin sản phẩm theo **product_id** phù hợp với hash map; kiểm tra một mã đã xuất hiện hay chưa phù hợp với hash set. Nếu yêu cầu liệt kê khóa theo khoảng tăng dần, nên cân nhắc **cây tìm kiếm cân bằng** hoặc duy trì thêm cấu trúc phục vụ thứ tự.

**Thực hành:** Tự mô phỏng bảng băm nhỏ với chaining; cố ý tạo hai khóa va chạm, rồi kiểm tra thêm, tra cứu, xóa một khóa mà không làm mất khóa còn lại. So sánh tìm bằng quét danh sách O(n) với tra cứu hash map kỳ vọng O(1).

**Điểm qua chặng:** Bạn không phát biểu tuyệt đối “hash map luôn O(1)” và hiểu rằng một cấu trúc tra cứu nhanh theo khóa không tự nhiên hỗ trợ tìm phần tử nhỏ nhất.

## 8. Chặng 4 — Cây, cây tìm kiếm và heap

### Cây: tổ chức phân cấp

Cây có **nút gốc**, quan hệ **cha/con** và không có chu trình khi xét cây vô hướng. Trong cây có gốc, khái niệm độ sâu, chiều cao, lá và cây con giúp mô tả cấu trúc thư mục, menu phân cấp hoặc biểu thức. Học ba cách duyệt DFS thường gặp (preorder, inorder, postorder) và duyệt BFS theo từng tầng bằng queue.

Trên cây nhị phân tìm kiếm (**BST**), các khóa trong nhánh trái nhỏ hơn khóa của nút, nhánh phải lớn hơn (với một quy ước rõ ràng cho khóa trùng). Tra cứu, chèn, xóa có chi phí **O(h)**, với h là chiều cao cây:

- Nếu cây được giữ cân bằng, h = O(log n) nên các thao tác trên có thể đạt O(log n).
- Nếu cây suy biến thành chuỗi, h = O(n) và thao tác có thể chậm như duyệt danh sách.

Điểm phải nhớ là **BST thông thường không tự bảo đảm cân bằng**. Những biến thể như AVL hoặc red-black tree duy trì thêm bất biến để giới hạn chiều cao.

### Heap: ưu tiên phần tử cực trị

**Min-heap** duy trì khóa của cha không lớn hơn khóa của các con; **max-heap** làm ngược lại. Heap thường được cài bằng mảng, trong đó quan hệ cha/con được suy ra từ chỉ số. Nó hữu ích khi liên tục cần lấy công việc có **độ ưu tiên cao nhất** hoặc giá trị nhỏ nhất/lớn nhất.

| Thao tác trên heap nhị phân | Thời gian |
| --- | --- |
| Xem phần tử ưu tiên nhất ở gốc | O(1) |
| Chèn phần tử mới | O(log n) |
| Lấy và loại bỏ phần tử ưu tiên nhất | O(log n) |
| Tìm tùy ý một giá trị | O(n) trong trường hợp tổng quát |
| Xây heap từ n phần tử bằng heapify | O(n) |

**Heap không phải danh sách đã sắp xếp**: chỉ có quan hệ cha/con được bảo đảm. Cũng đừng đồng nhất heap (cấu trúc dữ liệu) với vùng nhớ *heap* trong quản lý bộ nhớ của chương trình.

Ví dụ Python về hàng đợi ưu tiên:

~~~python
import heapq

# Số ưu tiên càng nhỏ thì công việc càng được xử lý sớm.
# sequence dùng để phân biệt các công việc cùng độ ưu tiên.
tasks = []
heapq.heappush(tasks, (2, 0, "tổng hợp báo cáo"))
heapq.heappush(tasks, (1, 1, "khôi phục dịch vụ"))
heapq.heappush(tasks, (2, 2, "gửi thông báo"))

while tasks:
    priority, sequence, name = heapq.heappop(tasks)
    print(priority, sequence, name)
~~~

**Thực hành:** Biểu diễn một cây thư mục nhỏ và viết preorder/postorder; cài BST cơ bản, thử dữ liệu nhập tăng dần để quan sát cây suy biến; dùng heap thực hiện lấy k phần tử nhỏ nhất. Giải thích vì sao queue FIFO và heap ưu tiên cho kết quả khác nhau.

**Điểm qua chặng:** Bạn liên hệ được **bất biến → chiều cao hoặc vị trí gốc → độ phức tạp thao tác**, đồng thời phân biệt cây tìm kiếm (truy cập theo khóa có thứ tự) và heap (lấy cực trị hiệu quả).

## 9. Chặng 5 — Đồ thị: quan hệ không còn là phân cấp đơn giản

**Đồ thị** gồm tập đỉnh V và tập cạnh E. Cạnh có thể có hướng/vô hướng, trọng số/không trọng số. Nếu một đối tượng có nhiều mối liên hệ ngang hàng hoặc dữ liệu có thể tạo chu trình (mạng xã hội, tuyến vận chuyển, phụ thuộc công việc), đồ thị mô tả tự nhiên hơn cây.

Hai cách biểu diễn phổ biến:

| Cách biểu diễn | Bộ nhớ | Khi phù hợp |
| --- | --- | --- |
| Danh sách kề | O(V + E) | Đồ thị thưa; cần duyệt các láng giềng |
| Ma trận kề | O(V²) | Đồ thị dày hoặc cần kiểm tra cạnh giữa hai đỉnh trong O(1) |

**BFS (Breadth-First Search)** dùng queue và khám phá theo từng lớp; trên đồ thị **không trọng số**, BFS cho số cạnh ít nhất từ đỉnh nguồn tới các đỉnh có thể đến. **DFS (Depth-First Search)** dùng stack tường minh hoặc ngăn xếp lời gọi, thích hợp để khám phá thành phần liên thông, chu trình và thứ tự duyệt. Với danh sách kề, BFS và DFS đều có độ phức tạp O(V + E) cho lần duyệt toàn đồ thị.

Ví dụ dưới đây kết hợp **hash map** để lưu danh sách kề, **hash map** để ghi khoảng cách và **queue** cho BFS:

~~~python
from collections import deque

def min_hops(graph, start):
    """Trả về số cạnh ít nhất từ start tới mỗi đỉnh đến được."""
    distance = {start: 0}
    queue = deque([start])

    while queue:
        vertex = queue.popleft()
        for neighbor in graph.get(vertex, []):
            if neighbor not in distance:
                distance[neighbor] = distance[vertex] + 1
                queue.append(neighbor)
    return distance

graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}
print(min_hops(graph, "A"))  # {'A': 0, 'B': 1, 'C': 1, 'D': 2}
~~~

Với mỗi đỉnh chỉ được đưa vào queue một lần, thuật toán chạy trong O(V + E) cho phần đồ thị được thăm và dùng O(V) bộ nhớ phụ; danh sách kề ban đầu tốn O(V + E) bộ nhớ. **Nếu cạnh có trọng số khác nhau**, BFS không còn bảo đảm đường đi có *tổng trọng số* nhỏ nhất; đó là lúc cần học thuật toán đường đi phù hợp, có thể dùng priority queue dựa trên heap.

**Thực hành:** Từ danh sách quan hệ phụ thuộc giữa các khóa học, xây đồ thị có hướng; in các đỉnh có thể đến từ một môn bằng BFS/DFS; bổ sung phát hiện chu trình. So sánh danh sách kề và ma trận kề cho đồ thị có 1.000 đỉnh nhưng chỉ vài nghìn cạnh.

**Điểm qua chặng:** Bạn xác định rõ V và E, diễn giải tại sao phải có tập **visited**, và phân biệt bài toán “ít cạnh nhất” với “tổng trọng số nhỏ nhất”.

## 10. Chặng 6 — Cấu trúc chuyên dụng: học theo loại truy vấn

Sau khi nắm cấu trúc nền, hãy mở rộng **khi bài toán thực sự yêu cầu**. Các cấu trúc dưới đây là các nhánh học tiếp, không phải kiến thức cần thuộc ngay từ đầu.

| Nhu cầu nổi bật | Cấu trúc gợi ý | Ý tưởng và chi phí điển hình |
| --- | --- | --- |
| Tìm từ theo tiền tố, gợi ý tìm kiếm | Trie | Lần theo ký tự của khóa, thường O(L) cho khóa dài L; tốn thêm nút/nhánh |
| Nối nhóm và hỏi hai phần tử có cùng nhóm | Disjoint Set Union (DSU) | Union/find với nén đường đi và union by rank/size: O(α(n)) khấu hao mỗi thao tác |
| Cache giới hạn kích thước, loại phần tử ít dùng gần đây | LRU cache | Kết hợp hash map và danh sách liên kết đôi để get/put/evict trung bình O(1) |
| Cập nhật điểm và tính tổng tiền tố nhiều lần | Fenwick tree | Cập nhật và truy vấn tổng tiền tố O(log n), bộ nhớ O(n) |
| Cập nhật điểm và truy vấn trên đoạn, với phép gộp phù hợp | Segment tree | Truy vấn/cập nhật đoạn hoặc điểm tùy biến thể; thường O(log n) cho truy vấn đoạn và cập nhật điểm, bộ nhớ O(n) |
| Tra cứu khóa có thứ tự và truy vấn theo khoảng | Cây tìm kiếm cân bằng | Tìm/chèn/xóa O(log n); liệt kê k phần tử trong một khoảng có thể O(log n + k) |

Ký hiệu **α(n)** là hàm Ackermann ngược, tăng rất chậm. Với trie, chi phí O(L) phụ thuộc cách quản lý cạnh/ký tự; tổng bộ nhớ có thể lớn vì lưu các nút theo tiền tố. Với segment tree, cần xác định rõ phép gộp và kiểu cập nhật để phát biểu chi phí chính xác.

**Một ví dụ tích hợp:** Xây bộ lập lịch chạy công việc. Ban đầu, queue FIFO đáp ứng thứ tự đến. Khi công việc có mức khẩn cấp, dùng heap để lấy ưu tiên tốt nhất. Khi cần tra cứu nhanh trạng thái theo mã, bổ sung hash map. Khi các công việc phụ thuộc nhau, biểu diễn quan hệ bằng đồ thị và kiểm tra chu trình. Nếu cache kết quả chỉ giữ tối đa k mục, cân nhắc LRU. Mỗi thay đổi bắt nguồn từ **yêu cầu mới**, không phải vì cấu trúc sau “cao cấp hơn” cấu trúc trước.

## 11. Bảng đối chiếu nhanh khi giải bài toán

Giả sử n là số phần tử, h là chiều cao cây, V/E là số đỉnh/cạnh. Chi phí trong bảng là cho **một thao tác điển hình** với điều kiện ghi rõ; đây không phải bảo đảm cho mọi cài đặt.

| Cấu trúc | Thao tác mạnh nhất | Hạn chế cần nhớ | Bộ nhớ cơ bản |
| --- | --- | --- | --- |
| Mảng động | Truy cập chỉ số O(1); thêm cuối O(1) khấu hao | Chèn/xóa giữa O(n) | O(n), có thể có dung lượng dự phòng |
| Linked list | Thêm đầu O(1); nối/xóa tại nút đã xác định O(1) với đủ liên kết | Tìm vị trí O(n); chi phí con trỏ | O(n) |
| Stack | Push/pop O(1) trên cài đặt phù hợp | Chỉ truy cập đầu đỉnh theo giao diện LIFO | O(n) |
| Queue | Enqueue/dequeue O(1) trên deque/ring buffer phù hợp | Không tối ưu tìm phần tử bất kỳ | O(n) |
| Hash map/set | Tìm/thêm/xóa theo khóa O(1) kỳ vọng | Va chạm; không có thứ tự sắp xếp mặc định | O(n) |
| BST cân bằng | Tìm/chèn/xóa O(log n) | Cần duy trì cân bằng; nhiều tham chiếu | O(n) |
| Binary heap | Xem cực trị O(1); lấy/chèn O(log n) | Tìm tùy ý O(n); không sắp xếp toàn bộ | O(n) |
| Đồ thị dạng danh sách kề | Duyệt BFS/DFS O(V + E) | Chi phí truy vấn phụ thuộc thuật toán dùng trên đồ thị | O(V + E) |

Đừng dùng bảng như công thức máy móc. Ví dụ, hệ thống yêu cầu truy cập theo vị trí sẽ ưu tiên mảng; hệ thống cần tra cứu theo mã thường ưu tiên bảng băm; hệ thống cần luôn biết việc có ưu tiên cao nhất sẽ ưu tiên heap; yêu cầu quan hệ nhiều-nhiều có thể đòi đồ thị.

### Quy trình ra quyết định trong 5 bước

1. **Xác định dữ liệu và thao tác chính:** số bản ghi, tần suất đọc/ghi, truy cập chỉ số/khóa, thứ tự hay mối quan hệ.
2. **Đặt giới hạn:** thời gian phản hồi, bộ nhớ, cần truy vấn theo khoảng không, có thể chấp nhận chi phí kỳ vọng không.
3. **Lập 2–3 phương án:** so sánh độ phức tạp cho các thao tác *thực sự thường xuyên*, kể cả chi phí xây dựng hoặc cập nhật cấu trúc.
4. **Kiểm tra bất biến và ca biên:** rỗng, một phần tử, trùng khóa, dữ liệu tăng dần, va chạm, chu trình, cập nhật liên tục.
5. **Đo trên dữ liệu đại diện:** Big-O định hướng khả năng mở rộng, nhưng hằng số ẩn, tính cục bộ bộ nhớ và thư viện triển khai cũng ảnh hưởng tốc độ thực tế.

## 12. Lịch học gợi ý trong 8 tuần

Lịch dưới đây dành cho người đã biết cú pháp và vòng lặp của một ngôn ngữ lập trình. Có thể tăng/giảm thời lượng; **đạt tiêu chí thực hành** quan trọng hơn số ngày.

| Tuần | Trọng tâm | Sản phẩm tự kiểm tra |
| --- | --- | --- |
| 1 | Big-O, bộ nhớ, bất biến; mảng và mảng động | Phân tích chi phí cho 4 kiểu thao tác trên dãy; thử mảng với dữ liệu lớn |
| 2 | Singly/doubly linked list | Tự cài đặt, kiểm tra head/tail, rỗng, một nút và xóa giữa |
| 3 | Stack, queue, deque, circular queue | Bộ kiểm tra ngoặc và trình mô phỏng hàng đợi |
| 4 | Hash map, set, hàm băm và va chạm | Bảng băm nhỏ có xử lý va chạm; bộ đếm tần suất |
| 5 | Cây, traversal, BST và cân bằng | Duyệt cây, tìm kiếm và tình huống BST suy biến |
| 6 | Heap và priority queue | Bộ xử lý tác vụ theo độ ưu tiên; giải thích chi phí từng thao tác |
| 7 | Biểu diễn đồ thị, BFS, DFS | Đồ thị quan hệ và truy vấn số bước ít nhất trên đồ thị không trọng số |
| 8 | Kết hợp và thử một cấu trúc chuyên dụng | Mini project có quyết định thiết kế, kiểm thử ca biên và đo hiệu năng |

Mỗi tuần nên có ba vòng luyện:

- **Hiểu:** vẽ sơ đồ bộ nhớ/liên kết, tự giải thích bất biến bằng lời.
- **Làm:** tự cài đặt ít nhất các thao tác cốt lõi mà không phụ thuộc hoàn toàn vào thư viện.
- **Kiểm chứng:** tạo ca biên, đếm thao tác hoặc đo với kích thước đầu vào tăng, so sánh với dự đoán Big-O.

Với người cần học sâu hơn, hãy dành thêm thời gian cho cây cân bằng, DSU, trie, segment tree và sự phối hợp cấu trúc trong thuật toán. Những chủ đề này phát huy giá trị khi bạn đã biết phân tích loại truy vấn cần tối ưu.

## 13. Bài thực hành tổng hợp: dịch vụ quản lý công việc

**Đề bài:** Một dịch vụ nhận công việc có **mã duy nhất**, **độ ưu tiên**, **thời điểm đến** và danh sách **công việc phụ thuộc**. Người dùng cần tra cứu trạng thái theo mã, chọn việc sẵn sàng có ưu tiên cao nhất và phát hiện quan hệ phụ thuộc không hợp lệ.

Hãy xây bài theo từng nấc:

1. Lưu công việc trong mảng động, đọc toàn bộ và thống kê tổng số; ghi nhận chi phí tìm theo mã bằng quét tuyến tính.
2. Thêm hash map ánh xạ **job_id → bản ghi** để tra cứu/cập nhật trạng thái theo mã; xác định quy tắc xử lý mã trùng.
3. Thêm queue nếu cần chạy theo FIFO, rồi thay bằng heap nếu hệ thống có độ ưu tiên. Với các việc cùng độ ưu tiên, dùng chỉ số tăng dần của thời điểm tiếp nhận để xử lý ổn định theo thứ tự đến.
4. Dùng đồ thị có hướng để biểu diễn quan hệ “A phải xong trước B”; phát hiện chu trình trước khi lên lịch, và chỉ đưa việc đã thỏa mọi phụ thuộc vào hàng chờ.
5. Viết bộ thử cho hệ thống rỗng, công việc trùng mã, hai việc cùng ưu tiên, phụ thuộc vào mã không tồn tại và chu trình A → B → A.

**Câu hỏi thiết kế bắt buộc:** Khi một công việc đổi ưu tiên, bạn sửa heap như thế nào để không xử lý bản ghi cũ? Một cách là đưa bản ghi có phiên bản mới vào heap và bỏ qua mục cũ khi lấy ra; cách khác là duy trì cấu trúc chỉ mục cho cập nhật khóa. Hãy đánh giá chi phí và sự phức tạp của mỗi lựa chọn.

**Tiêu chí hoàn thành:** Bạn mô tả được vai trò của mảng, hash map, queue/heap và đồ thị trong cùng một thiết kế; phát biểu bất biến cho mỗi cấu trúc, chi phí các thao tác chính, trường hợp xấu và chi phí bộ nhớ. Chương trình vượt qua các ca biên đã nêu.

## 14. Những ngộ nhận thường gặp

- **“Cấu trúc xuất hiện sau luôn tốt hơn cấu trúc trước.”** Sai: mảng thường đơn giản, tiết kiệm bộ nhớ và truy cập theo chỉ số nhanh hơn linked list; cấu trúc chuyên dụng có chi phí duy trì riêng.
- **“Linked list chèn/xóa ở đâu cũng O(1).”** Chỉ đúng ở vị trí đã xác định và có đủ tham chiếu; tìm vị trí có thể O(n).
- **“Hash map bảo đảm tìm O(1) trong mọi tình huống.”** Đó thường là chi phí kỳ vọng/trung bình, phụ thuộc quản lý va chạm và tải.
- **“Cây tìm kiếm bất kỳ đều cho O(log n).”** Cần giới hạn chiều cao; BST lệch có thể là O(n).
- **“Heap chứa các phần tử đã sắp xếp.”** Heap chỉ giữ quan hệ ưu tiên cha/con; phần tử bất kỳ không có vị trí thứ tự đầy đủ.
- **“BFS tìm đường đi ngắn nhất cho mọi đồ thị.”** BFS cho ít cạnh nhất trên đồ thị không trọng số; đồ thị có trọng số cần lựa chọn thuật toán khác.
- **“Chỉ cần thuộc bảng Big-O.”** Không đủ: phải biết bất biến, kiểu truy vấn, chi phí cập nhật, bộ nhớ và giới hạn của kết luận.

## 15. Tự đánh giá trước khi chuyển sang chủ đề chuyên sâu

Hãy tự trả lời, không tra bảng:

1. Tại sao mảng truy cập theo chỉ số O(1), còn linked list thường O(n)? Trường hợp nào linked list vẫn đáng chọn?
2. Khi nào stack và queue có thể dùng cùng cấu trúc lưu trữ nhưng tạo hành vi khác nhau?
3. Tại sao hash map hiệu quả cho tra cứu theo mã nhưng không trực tiếp thay thế cây tìm kiếm cân bằng cho truy vấn khóa theo khoảng?
4. Vì sao BST có thể chậm khi nhập các khóa theo thứ tự tăng dần? Heap khắc phục vấn đề nào và không khắc phục vấn đề nào?
5. Với một đồ thị có V đỉnh và E cạnh, vì sao duyệt BFS trên danh sách kề là O(V + E), và tại sao cần đánh dấu đỉnh đã thăm?
6. Một bộ đệm LRU cần hỗ trợ tra cứu và đưa mục lên đầu trong thời gian trung bình O(1). Vì sao chỉ dùng mảng hoặc chỉ dùng hash map chưa giải quyết trọn vẹn hai yêu cầu?

Bạn đã sẵn sàng khi có thể **tự dựng ví dụ**, **nêu và kiểm tra bất biến**, **giải thích độ phức tạp theo thao tác** và **bảo vệ lựa chọn cấu trúc** trước một phương án khác. Đó là năng lực cốt lõi để tiếp tục từ các cấu trúc dữ liệu cơ bản đến những cấu trúc chuyên dụng và thuật toán dựa trên chúng.
