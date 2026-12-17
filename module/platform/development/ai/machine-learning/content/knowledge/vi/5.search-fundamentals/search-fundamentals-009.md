# Thiết kế frontier, explored set và cấu trúc dữ liệu ưu tiên

Một bài toán tìm đường, xếp lịch, tìm chuỗi thao tác giải một câu đố hay lập kế hoạch xử lý công việc đều có thể được mô hình hóa thành **tìm kiếm trong không gian trạng thái**. Khi số trạng thái lớn, vấn đề không chỉ là biết “từ trạng thái này đi đâu”, mà còn là quyết định **trạng thái nào nên xét tiếp**, **trạng thái nào đã được xử lý**, và **làm sao chọn nhanh ứng viên tốt nhất**.

Ba thành phần trung tâm của các thuật toán tìm kiếm trên đồ thị là:

- **Frontier (open list/open set):** những nút đã được phát hiện nhưng đang chờ mở rộng.
- **Explored set (closed set):** những trạng thái đã được mở rộng hoặc đã được xử lý theo quy ước cụ thể của thuật toán.
- **Cấu trúc dữ liệu ưu tiên:** cách lưu frontier để lấy đúng phần tử kế tiếp, ví dụ hàng đợi FIFO, ngăn xếp LIFO hoặc min-heap theo chi phí/điểm đánh giá.

Trong module **AI_MACHINE_LEARNING**, việc thiết kế ba cấu trúc này giúp triển khai hướng giải **tìm kiếm và suy luận** bên cạnh các hướng học máy. Đây cũng là cách luyện tư duy dùng dữ liệu có cấu trúc, xác định trạng thái, thiết kế hàm đánh giá, kiểm chứng tính đúng đắn và phân tích chi phí thời gian/bộ nhớ. Không phải bài toán nào cũng cần huấn luyện mô hình: nếu có thể mô tả trạng thái, quy tắc chuyển tiếp và điều kiện đích rõ ràng, thuật toán tìm kiếm có thể trực tiếp tìm ra lời giải.

## 1. Bắt đầu từ mô hình bài toán tìm kiếm

Một bài toán tìm kiếm có thể được đặc tả bằng:

| Thành phần | Câu hỏi cần trả lời | Ví dụ giao hàng |
| --- | --- | --- |
| **Trạng thái** \(s\) | Điều gì mô tả đầy đủ tình huống hiện tại? | Vị trí xe và lượng pin còn lại |
| **Trạng thái ban đầu** \(s_0\) | Bắt đầu ở đâu? | Xe ở kho với pin đầy |
| **Hành động** \(a\) | Có thể làm gì từ một trạng thái? | Di chuyển qua cạnh đường hợp lệ |
| **Hàm chuyển** \(\operatorname{Succ}(s)\) | Mỗi hành động dẫn đến trạng thái nào? | Danh sách địa điểm có thể đến và trạng thái pin sau khi đi |
| **Chi phí bước** \(c(s,a,s')\) | Mỗi bước tốn bao nhiêu? | Số phút đi đường hoặc mức năng lượng |
| **Điều kiện đích** \(\operatorname{Goal}(s)\) | Khi nào đã giải xong? | Xe tới địa điểm nhận hàng theo yêu cầu |
| **Tiêu chí tối ưu** | Lời giải nào tốt hơn? | Tổng thời gian nhỏ nhất hoặc số bước ít nhất |

Bài toán có thể biểu diễn bằng đồ thị \(G=(V,E)\): mỗi đỉnh là một **trạng thái**, mỗi cạnh là một **chuyển tiếp hợp lệ**. Với đồ thị có hướng, cạnh \(u\rightarrow v\) không tự động cho phép đi ngược từ \(v\) về \(u\).

Cần phân biệt:

- **State (trạng thái):** biểu diễn đủ thông tin để quyết định các bước hợp lệ tiếp theo. Hai đường đi có thể cùng tới một trạng thái.
- **Search node (nút tìm kiếm):** một bản ghi trong cây tìm kiếm, thường chứa trạng thái, chi phí đường đi \(g\), cha và thông tin ưu tiên. Có thể tồn tại **nhiều nút tìm kiếm cho cùng một trạng thái** nếu đã tìm thấy các đường đi khác nhau tới đó.
- **Path (đường đi):** chuỗi trạng thái/hành động từ điểm đầu tới một đích. Chi phí đường đi là tổng chi phí các bước.

Đối với tìm kiếm đường đi có trọng số, ký hiệu cơ bản:

\[
g(n)=\text{chi phí từ trạng thái đầu tới nút }n,\quad
h(n)=\text{ước lượng chi phí còn lại tới đích},
\]

\[
f(n)=g(n)+h(n).
\]

**Uniform-cost search (UCS)** chọn nút có \(g\) nhỏ nhất; **A\*** chọn nút có \(f=g+h\) nhỏ nhất. **Greedy best-first search** thường chọn \(h\) nhỏ nhất. Giá trị \(h\) không phải là xác suất; đó là một **heuristic**, có đơn vị phù hợp với chi phí khi cộng vào \(g\).

### Vì sao không chỉ lưu một danh sách trạng thái?

Giả sử một đỉnh \(A\) được tìm thấy lần đầu với chi phí 9. Sau đó thuật toán phát hiện đường khác đến cùng \(A\) chỉ tốn 4. Nếu chỉ ghi `visited = {A}` rồi từ chối mọi đường mới tới \(A\), thuật toán có thể bỏ lỡ lời giải tối ưu. Vì vậy, thiết kế frontier và explored set phụ thuộc **chiến lược tìm kiếm** và **định nghĩa chi phí**, không thể dùng một quy tắc “đã thấy là bỏ qua” cho mọi thuật toán.

## 2. Frontier: tập những nút đang chờ mở rộng

**Frontier** chứa các ứng viên đã biết đường tới nhưng chưa được thuật toán chọn để mở rộng theo đường đi hiện tại. Một vòng lặp tìm kiếm thông dụng là:

1. Lấy một nút khỏi frontier theo quy tắc ưu tiên.
2. Kiểm tra nút có còn hợp lệ/đáng mở rộng không.
3. Kiểm tra điều kiện đích tại thời điểm đúng với thuật toán.
4. Nếu chưa kết thúc, sinh các nút kế tiếp.
5. Cập nhật frontier, thông tin chi phí và cấu trúc đánh dấu đã xử lý.

Sự khác biệt giữa các thuật toán thường bắt đầu ở **cách chọn bước 1**.

| Thuật toán | Frontier điển hình | Quy tắc lấy phần tử | Đặc điểm |
| --- | --- | --- | --- |
| **Breadth-first search (BFS)** | Hàng đợi **FIFO** | Nút được đưa vào sớm nhất | Khám phá theo số bước, tối ưu số cạnh khi mỗi cạnh được tính như một bước có cùng chi phí |
| **Depth-first search (DFS)** | Ngăn xếp **LIFO** | Nút được đưa vào gần nhất | Đi sâu trước; không đảm bảo đường ngắn nhất và phải kiểm soát chu trình/độ sâu |
| **Uniform-cost search (UCS)** | Hàng đợi ưu tiên **min-heap** | \(g\) nhỏ nhất | Tìm đường có tổng chi phí nhỏ nhất khi điều kiện chi phí và cách xử lý nút thỏa yêu cầu |
| **Greedy best-first** | Hàng đợi ưu tiên **min-heap** | \(h\) nhỏ nhất | Có thể tìm đích nhanh trên một số bài toán nhưng không đảm bảo tối ưu |
| **A\*** | Hàng đợi ưu tiên **min-heap** | \(g+h\) nhỏ nhất | Kết hợp chi phí đã đi với ước lượng còn lại; có điều kiện đảm bảo tối ưu |

**Frontier không nhất thiết là tập hợp theo nghĩa toán học.** Với cách triển khai min-heap bằng **lazy update**, cùng một trạng thái có thể xuất hiện nhiều lần trong heap với các giá trị \(g\) khác nhau. Chỉ bản ghi còn khớp với chi phí tốt nhất hiện tại mới được xử lý. Một bảng tra riêng giúp xác định bản ghi nào còn hiệu lực.

### Thao tác cần hỗ trợ

Với BFS/DFS:

- Đưa ứng viên mới vào cuối queue hoặc đỉnh stack.
- Lấy ứng viên theo FIFO/LIFO.
- Kiểm tra frontier có rỗng không.

Với UCS/A\*:

- Thêm ứng viên kèm **priority**.
- Lấy ứng viên có priority nhỏ nhất.
- Cập nhật khi có đường tốt hơn tới cùng trạng thái hoặc chèn phiên bản mới rồi bỏ qua phiên bản cũ.
- Đọc/so sánh chi phí tốt nhất đã biết để tránh mở rộng những đường đi tệ hơn.

Thiết kế frontier tốt cần trả lời **cấu trúc nào chọn nhanh ứng viên tiếp theo** và **làm sao nhận biết thông tin cũ**.

## 3. Explored set: đánh dấu cái đã được mở rộng

Trong tìm kiếm trên đồ thị, nhiều chuỗi hành động có thể tới cùng một trạng thái. Nếu không ghi nhớ, thuật toán có thể quay vòng:

```text
A -> B -> C -> A -> B -> C -> ...
```

**Explored set** là một cách chặn mở rộng lặp. Tuy nhiên, cụm từ “đã thăm” thường được dùng theo **hai thời điểm khác nhau**, cần nói rõ để tránh lỗi:

- **Discovered/seen:** trạng thái đã được sinh ra hoặc đã được đưa vào frontier.
- **Expanded/closed:** một nút của trạng thái đã được lấy ra và các cạnh kế tiếp đã được xét.

Với **BFS trên đồ thị không trọng số** (hoặc mỗi bước có chi phí như nhau), đánh dấu trạng thái khi **đưa vào queue** thường đúng và hiệu quả: lần đầu tìm thấy trạng thái có số bước nhỏ nhất, nhờ cách BFS mở rộng theo lớp.

Với **UCS hoặc A\*** trên đồ thị có trọng số, chỉ có thông tin “đã thấy trạng thái này” là **chưa đủ**. Phải theo dõi **chi phí đường đi tốt nhất** tới mỗi trạng thái. Tùy heuristic, một trạng thái đã đóng vẫn có thể cần **mở lại (reopen)** nếu tìm thấy đường đi tốt hơn.

### Ba cấu trúc có mục đích khác nhau

| Cấu trúc | Ví dụ kiểu dữ liệu | Lưu gì? | Dùng để làm gì? |
| --- | --- | --- | --- |
| `frontier` | `deque`, `list`, `heapq` | Nút đang chờ xử lý và thứ tự/priority | Chọn nút tiếp theo |
| `best_g` | `dict[state, cost]` | Chi phí tốt nhất **đã phát hiện** tới từng trạng thái | Chỉ chèn đường tốt hơn, nhận biết bản ghi heap cũ |
| `explored` hoặc `expanded_g` | `set[state]` hoặc `dict[state, cost]` | Trạng thái đã mở rộng hoặc chi phí tại lần mở rộng tốt nhất | Tránh mở rộng trùng, hỗ trợ điều kiện reopen nếu cần |
| `parent` | `dict[state, previous_state]` | Trạng thái đi trước trên đường tốt nhất hiện tại | Truy vết lời giải sau khi gặp đích |

Các bảng này **không thay thế hoàn toàn nhau**. `best_g` biết chi phí tới một trạng thái ngay cả khi nó chưa được mở rộng; `explored` thể hiện trạng thái đã được mở rộng. `parent` giữ đường đi. Một cài đặt cụ thể có thể kết hợp cấu trúc để tiết kiệm bộ nhớ, nhưng vẫn phải bảo đảm các bất biến tương ứng.

### Thế nào là một state “giống nhau”?

Giả sử xe điện ở cùng địa điểm \(A\), nhưng trường hợp thứ nhất còn 80% pin và trường hợp thứ hai chỉ còn 5% pin. Nếu khả năng đi tiếp phụ thuộc mức pin, cả hai **không phải cùng một trạng thái tìm kiếm đầy đủ**. Khi đó chỉ dùng `explored = {"A"}` sẽ bỏ đi thông tin quan trọng.

Một state có thể cần biểu diễn là `(location, battery_level)`, `(position, collected_keys)` hoặc `(task_id, time_slot, remaining_budget)`. Quy tắc gộp hai state chỉ an toàn khi chúng thực sự có cùng các lựa chọn tương lai và cách so sánh chi phí hợp lệ.

Trong Python, khóa của `set`/`dict` thường phải **hashable**, có so sánh bằng nhau ổn định; tuple từ các giá trị bất biến là lựa chọn phù hợp. Tránh dùng đối tượng có nội dung thay đổi sau khi đưa vào bảng băm.

## 4. Chọn cấu trúc dữ liệu frontier

### 4.1. FIFO queue cho BFS

Sử dụng `collections.deque`:

```python
from collections import deque

frontier = deque(["S"])
frontier.append("A")       # Thêm vào cuối
frontier.append("B")
next_state = frontier.popleft()  # Lấy phần tử đầu: "S"
```

`append` và `popleft` trên `deque` thường có chi phí **O(1)**. Ngược lại, nếu dùng `list.pop(0)` để làm queue thì thao tác cần dồn lại các phần tử còn lại, chi phí **O(n)** theo độ dài list.

BFS với explored được đánh dấu khi enqueue:

```python
from collections import deque

def bfs(graph, start, goal):
    queue = deque([start])
    seen = {start}
    parent = {start: None}

    while queue:
        state = queue.popleft()
        if state == goal:
            path = []
            while state is not None:
                path.append(state)
                state = parent[state]
            return list(reversed(path))

        for neighbor in graph.get(state, []):
            if neighbor not in seen:
                seen.add(neighbor)  # Đánh dấu ngay khi đưa vào queue
                parent[neighbor] = state
                queue.append(neighbor)

    return None
```

Ví dụ `graph` ở đây là ánh xạ từ state sang **danh sách state kề**, không chứa trọng số. Nếu mỗi bước có cùng chi phí không âm, BFS trả đường có số bước ít nhất và do đó có tổng chi phí nhỏ nhất. Nếu trọng số khác nhau, BFS chỉ tối ưu **số cạnh**, không tối ưu tổng chi phí.

### 4.2. LIFO stack cho DFS

Một `list` có thể làm stack:

```python
stack = ["S"]
stack.append("A")
stack.append("B")
next_state = stack.pop()  # "B", được đưa vào gần nhất
```

`append`/`pop` ở cuối list thường có chi phí khấu hao **O(1)**. DFS đi sâu theo thứ tự duyệt láng giềng, nên kết quả có thể thay đổi nếu đảo thứ tự. Đối với đồ thị hữu hạn, dùng `seen` để chặn vòng lặp. Với không gian trạng thái vô hạn hoặc cây có nhánh sâu vô hạn, DFS không đầy đủ nếu không có ràng buộc bổ sung. DFS không đảm bảo lời giải có số bước hoặc chi phí nhỏ nhất.

### 4.3. Min-heap cho UCS, Greedy và A\*

Min-heap hỗ trợ lấy **priority nhỏ nhất** mà không cần sắp xếp toàn bộ frontier mỗi lần:

```python
from heapq import heappush, heappop
from itertools import count

counter = count()
heap = []
heappush(heap, (5.0, next(counter), "A"))
heappush(heap, (2.0, next(counter), "B"))
heappush(heap, (5.0, next(counter), "C"))

priority, order, state = heappop(heap)  # (2.0, ..., "B")
```

Một entry gồm:

```text
(priority, tie_breaker, payload)
```

- `priority` quyết định thứ tự chính; nhỏ hơn được lấy trước.
- `tie_breaker` thường là bộ đếm tăng dần, bảo đảm hai entry trùng priority vẫn có thứ tự so sánh và giữ tính ổn định của quy tắc xử lý.
- `payload` chứa state, g-cost hoặc node; khi đã có bộ đếm **duy nhất**, Python không phải so sánh trực tiếp các đối tượng state vốn có thể không hỗ trợ phép `<`.

Với heap kích thước \(k\), `heappush` và `heappop` tốn **O(log k)**; xem phần tử nhỏ nhất qua `heap[0]` tốn **O(1)** nếu heap không rỗng. Tìm kiếm một entry bất kỳ trong heap **không phải thao tác O(1)**; `heapq` cũng không có hàm decrease-key trực tiếp.

| Cấu trúc | Thêm | Lấy ứng viên tốt nhất | Tình huống phù hợp |
| --- | --- | --- | --- |
| `deque` | O(1) | O(1) theo thứ tự FIFO | BFS |
| `list` dùng làm stack | O(1) khấu hao | O(1) từ cuối | DFS |
| `list` không sắp xếp | O(1) khấu hao | O(k) để quét priority nhỏ nhất | Dữ liệu rất nhỏ, ví dụ đơn giản |
| `list` luôn giữ được sắp xếp | Có thể O(k) do dịch phần tử | O(1) ở một đầu | Không hiệu quả khi cập nhật nhiều |
| `heapq` | O(log k) | O(log k) để lấy ra | UCS/A\* trên frontier lớn |

Các độ phức tạp trên là chi phí **thao tác cấu trúc dữ liệu**, chưa phải độ phức tạp toàn thuật toán tìm kiếm.

## 5. Bài toán minh họa: cùng một trạng thái, nhiều đường tới

Xét đồ thị có hướng, cạnh có trọng số không âm. Mục tiêu đi từ **S** tới **G** với tổng chi phí thấp nhất:

```text
S --4--> A --2--> G
|         ^
|         |
1         1
|         |
v         |
B --------+
|
+--10--------------> G
```

Danh sách cạnh chính xác:

| Từ | Đến | Chi phí |
| --- | --- | ---: |
| S | A | 4 |
| S | B | 1 |
| B | A | 1 |
| A | G | 2 |
| B | G | 10 |

Các đường đi mẫu:

- `S → A → G` có **2 cạnh**, tổng chi phí \(4+2=6\).
- `S → B → G` có **2 cạnh**, tổng chi phí \(1+10=11\).
- `S → B → A → G` có **3 cạnh**, tổng chi phí \(1+1+2=4\), tốt nhất trong ba đường.

**BFS** có thể trả `S → A → G` nếu A được xét trước B: đường ít cạnh nhưng chi phí **6**, không tối ưu về trọng số. **UCS** sẽ tìm đường có chi phí **4**.

### 5.1. Theo dõi UCS từng bước

Dùng priority `g`, thêm A trước B khi mở rộng S. Với heap lazy update:

| Bước | Lấy khỏi heap | Hành động | `best_g` liên quan |
| --- | --- | --- | --- |
| 0 | Chưa lấy | Đưa S với g = 0 vào heap | S: 0 |
| 1 | S: 0 | Sinh A: 4, B: 1 | A: 4; B: 1 |
| 2 | B: 1 | Tìm **đường tốt hơn tới A: 2**; sinh G: 11 | A: 2; G: 11 |
| 3 | A: 2 | Tìm đường tốt hơn tới G: 4 | G: 4 |
| 4 | A: 4 | **Bỏ qua bản ghi cũ** vì `best_g[A] = 2` | Không đổi |
| 5 | G: 4 | Kiểm tra đích sau khi lấy bản ghi hợp lệ; kết thúc | Đường S → B → A → G, cost 4 |

Thứ tự trong bảng giả định tie-breaker FIFO giữa các bản ghi có priority bằng nhau: A:4 được đưa vào trước G:4 nên xuất hiện ở bước 4. Nếu quy tắc phá hòa khác, G:4 có thể được lấy trước bản ghi A:4 lỗi thời; lời giải vẫn có chi phí 4.

**Sai lầm thường gặp:** khi mở rộng S đã thấy A:4, ghi ngay `seen.add("A")` rồi khi B sinh A:2 lại bỏ qua vì “A đã thấy”. Kết quả sẽ bỏ lỡ đường có chi phí 4. Trong UCS, phải chấp nhận cập nhật từ A:4 xuống A:2.

**Sai lầm thứ hai:** kết thúc ngay khi *sinh ra* G:11 từ B. Lúc ấy chưa biết có đường tới G tốt hơn. Với UCS và A\* đúng điều kiện, kiểm tra đích tại lúc **lấy nút hợp lệ ra khỏi hàng đợi ưu tiên** mới cho kết quả bảo đảm theo thuật toán.

### 5.2. Bản ghi cũ trong heap đến từ đâu?

Khi tìm thấy A:4 rồi sau đó A:2, `heapq` không có decrease-key. Cách đơn giản:

1. Chèn entry mới A:2; giữ A:4 trong heap.
2. Trong `best_g`, cập nhật A thành 2.
3. Khi lấy entry A:4, thấy `g_in_entry != best_g[A]` và bỏ qua.
4. Chỉ mở rộng entry A:2, trừ khi nó cũng đã cũ.

Phương pháp này gọi là **lazy deletion / lazy update**. Nó đơn giản và phù hợp nhiều bài toán thực hành, đổi lại heap có thể chứa nhiều entry không còn hợp lệ, tốn bộ nhớ và thao tác lấy ra. Nếu đặc biệt cần giới hạn bộ nhớ, có thể dùng hàng đợi ưu tiên hỗ trợ decrease-key bằng vị trí chỉ mục hoặc cấu trúc chuyên biệt, nhưng việc cập nhật/xóa phải giữ đúng bất biến heap.

## 6. Thiết kế thuật toán UCS/A\* với `best_g`, `expanded_g` và `parent`

Dưới đây là phiên bản Python tự chứa, dùng được cho đồ thị có trạng thái là khóa hashable, cạnh có **chi phí hữu hạn không âm**, heuristic có giá trị hữu hạn. Có thể chạy với Python chuẩn mà không cần thư viện bên ngoài.

- Gọi với `heuristic=None` để chạy **uniform-cost search**.
- Truyền `heuristic` để chạy **A\*** với `priority = g + h`.
- Ghi `best_g[state]` cho **chi phí tốt nhất đã phát hiện**.
- Ghi `expanded_g[state]` cho **chi phí tốt nhất tại lần trạng thái đã được mở rộng**. Nếu một đường mới tốt hơn xuất hiện, thuật toán **cho phép reopen**.
- Dùng `parent` để dựng đường đi sau khi gặp đích.
- Bỏ qua entry cũ để tránh mở rộng trùng.

```python
from heapq import heappush, heappop
from itertools import count
from math import inf, isfinite


def shortest_path(graph, start, goal, heuristic=None):
    """
    graph: {state: [(neighbor, nonnegative_cost), ...]}
    heuristic: h(state); None có nghĩa UCS (h = 0).
    Kết quả: (path, total_cost), hoặc (None, inf) nếu không có đường.

    Với đồ thị hữu hạn, trọng số không âm:
      - UCS bảo đảm tìm đường tổng chi phí nhỏ nhất.
      - A* bảo đảm tối ưu khi h admissible, h(goal)=0
        và cho phép reopen khi tìm ra đường tốt hơn.
    """
    if heuristic is None:
        heuristic = lambda state: 0.0

    def h(state):
        estimate = float(heuristic(state))
        if not isfinite(estimate):
            raise ValueError("Heuristic phải là số hữu hạn")
        return estimate

    order = count()
    # Heap entry: (f, insertion_order, g, state)
    frontier = [(h(start), next(order), 0.0, start)]
    best_g = {start: 0.0}
    parent = {start: None}
    expanded_g = {}

    while frontier:
        priority, _, g, state = heappop(frontier)

        # Một đường tốt hơn đến state đã được phát hiện sau khi
        # entry này được đưa vào heap.
        if g != best_g.get(state):
            continue

        # Đã mở rộng state ở chi phí bằng hoặc thấp hơn.
        if g >= expanded_g.get(state, inf):
            continue

        expanded_g[state] = g

        # Với UCS/A* đúng điều kiện, kiểm tra goal khi POP,
        # không phải khi lần đầu sinh ra goal.
        if state == goal:
            path = []
            current = state
            while current is not None:
                path.append(current)
                current = parent[current]
            path.reverse()
            return path, g

        for neighbor, cost in graph.get(state, []):
            if not isfinite(cost) or cost < 0:
                raise ValueError("Chi phí cạnh phải hữu hạn và không âm")

            new_g = g + cost
            if new_g < best_g.get(neighbor, inf):
                best_g[neighbor] = new_g
                parent[neighbor] = state
                f = new_g + h(neighbor)
                heappush(
                    frontier,
                    (f, next(order), new_g, neighbor)
                )

    return None, inf


graph = {
    "S": [("A", 4), ("B", 1)],
    "A": [("G", 2)],
    "B": [("A", 1), ("G", 10)],
    "G": [],
}

print(shortest_path(graph, "S", "G"))
# (['S', 'B', 'A', 'G'], 4.0)  -- UCS

h_to_goal = {"S": 4, "A": 2, "B": 3, "G": 0}
print(shortest_path(
    graph, "S", "G",
    heuristic=lambda state: h_to_goal[state],
))
# (['S', 'B', 'A', 'G'], 4.0)  -- A*
```

### 6.1. Các bất biến quan trọng trong mã

- `best_g[state]` là **chi phí thấp nhất đã tìm thấy tới state** tại thời điểm hiện tại, không nhất thiết đã chứng minh là tối ưu cuối cùng.
- Một entry từ heap là **stale** nếu g trong entry không còn bằng `best_g[state]`.
- Một entry không được mở rộng nếu trạng thái đã từng mở rộng ở chi phí **không lớn hơn** entry hiện tại.
- Khi `new_g < best_g[neighbor]`, cập nhật `parent[neighbor]` cùng lúc với `best_g` để đường truy vết tương ứng với chi phí mới.
- `expanded_g` là **bảng chi phí**, không đơn thuần là set. Nhờ vậy, nếu một heuristic không nhất quán khiến đường tốt hơn được tìm thấy sau khi mở rộng state, thuật toán có thể mở rộng state lần nữa với g nhỏ hơn.

Các so sánh chi phí trong ví dụ dùng số nguyên hoặc float biểu diễn chính xác trong trường hợp này. Với dữ liệu chi phí đo lường bằng float thực tế, cần có quy ước về độ chính xác số, làm tròn và xử lý phép cộng để tránh các cập nhật “tốt hơn” chỉ do sai số dấu phẩy động. Tuy nhiên, đặt epsilon tùy tiện cũng có thể loại nhầm một cải thiện nhỏ nhưng hợp lệ.

### 6.2. Độ đúng và các giả định

Trên đồ thị hữu hạn có trọng số **không âm**, UCS (Dijkstra theo cách triển khai này) khi lấy ra goal với g tốt nhất sẽ trả đường chi phí nhỏ nhất. Với A\*:

- Heuristic **admissible (không đánh giá quá cao)** nếu \(h(n)\le h^*(n)\), trong đó \(h^*(n)\) là chi phí tối ưu còn lại tới đích, và thường quy ước \(h(\text{goal})=0\).
- Heuristic **consistent (nhất quán)** nếu \(h(u)\le c(u,v)+h(v)\) với mọi cạnh \(u\rightarrow v\), cùng \(h(\text{goal})=0\). Tính nhất quán giúp hạn chế nhu cầu mở lại trạng thái khi A\* mở rộng theo f.
- Nếu heuristic **admissible nhưng không consistent**, A\* trên đồ thị cần cho phép **reopen** khi phát hiện đường tốt hơn; thiết kế chỉ dùng closed set tuyệt đối có thể làm mất tối ưu.
- Nếu heuristic **đánh giá quá cao** chi phí còn lại, A\* vẫn có thể tìm được lời giải nhưng không còn bảo đảm tối ưu như trên.

Trong những không gian vô hạn hoặc có vô hạn chuỗi đường đi với chi phí tiến tới một giới hạn, tính đầy đủ và thời gian dừng cần giả định bổ sung, chẳng hạn số nhánh hữu hạn và chặn dưới dương phù hợp cho chi phí bước. Không suy rộng bảo đảm trên đồ thị hữu hạn sang mọi không gian trạng thái vô hạn.

**Trọng số âm** làm hỏng cơ sở của UCS/Dijkstra; khi có cạnh âm cần chọn thuật toán và kiểm tra chu trình âm thích hợp cho bài toán (ví dụ Bellman–Ford trong mô hình đường đi ngắn nhất). Thêm cạnh có trọng số âm vào ví dụ Python trên sẽ bị từ chối.

## 7. Tại sao A\* đôi khi phải mở lại trạng thái?

Sử dụng đồ thị nhỏ khác, với chi phí:

```text
S -> A : 2
S -> B : 1
B -> A : 0.5
A -> G : 2
B -> G : 100
```

Chọn heuristic:

\[
h(S)=0,\quad h(A)=0,\quad h(B)=2{,}5,\quad h(G)=0.
\]

Heuristic này **admissible**: từ B tới G tối ưu qua A tốn \(0{,}5+2=2{,}5\), từ A tới G tốn 2. Tuy nhiên nó **không nhất quán** ở cạnh B→A, vì:

\[
h(B)=2{,}5\not\le 0{,}5+h(A)=0{,}5.
\]

Diễn biến A\* theo \(f=g+h\):

1. Sau S, A có \(g=2,f=2\), B có \(g=1,f=3{,}5\) nên A được mở rộng trước.
2. Từ A, sinh G có \(g=4,f=4\).
3. Mở rộng B; thấy đường tới A tốt hơn với \(g=1{,}5,f=1{,}5\).
4. **Mở lại A** ở \(g=1{,}5\), từ đó cải thiện G xuống \(g=3{,}5\).
5. Lấy G có \(g=3{,}5\): đường **S → B → A → G** tối ưu.

Nếu dùng `explored = {"A"}` và **không bao giờ mở lại A**, thuật toán có thể trả đường `S → A → G` chi phí 4 và bỏ lỡ lời giải 3,5, dù heuristic không đánh giá quá cao.

Tình huống này giải thích vì sao một `set` đơn giản không phải lúc nào cũng đủ để biểu diễn “đã xử lý” trong A\*: đôi khi cần lưu chi phí ở lần mở rộng trước để phân biệt **lặp không có lợi** với **cải thiện thật sự**.

## 8. So sánh chi phí tính toán và bộ nhớ

Gọi \(V\) là số trạng thái khác nhau có thể đạt, \(E\) là số cạnh được xét, \(k\) là kích thước frontier tại một thời điểm. Với đồ thị hữu hạn được biểu diễn bằng danh sách kề và thao tác bảng băm có chi phí trung bình kỳ vọng:

| Thành phần | Chi phí điển hình | Ghi chú |
| --- | --- | --- |
| Tra cứu/thêm `set`, `dict` | O(1) trung bình | Dữ liệu băm tốt; trường hợp xấu có thể khác |
| `deque.append`, `deque.popleft` | O(1) | BFS |
| `list.append`, `list.pop()` | O(1) khấu hao | DFS |
| `heapq.heappush`, `heapq.heappop` | O(log k) | UCS/A\* |
| Chọn phần tử nhỏ nhất bằng cách quét list | O(k) | Có thể đủ cho bài toán rất nhỏ |
| `parent`, `best_g`, `expanded_g` | O(V) ô lưu trong trường hợp hữu hạn | Phụ thuộc số state được khám phá |
| Heap dùng lazy update | Có thể lớn hơn O(V) entry | Cùng state có thể có nhiều entry cũ trước khi bị lấy ra |

Với **BFS/DFS có đánh dấu tránh lặp trên đồ thị hữu hạn**, mỗi đỉnh/cạnh được xử lý một số lần giới hạn nên thường có thời gian **O(V + E)**; bộ nhớ có thể lên tới **O(V)** cho trạng thái, frontier và parent. Nếu phân tích tìm kiếm như **cây không gian trạng thái** có hệ số phân nhánh \(b\), độ sâu nghiệm \(d\) và độ sâu tối đa \(m\), thường gặp ước lượng BFS theo \(b^d\) và DFS theo \(b^m\); đó là cách nhìn khác với \(V,E\) trên đồ thị.

Đối với tìm đường chi phí bằng heap và cập nhật khóa hiệu quả, một cài đặt Dijkstra kinh điển có thể đạt mức **O((V+E) log V)** theo cách đếm và giả định cấu trúc phù hợp; cài đặt **lazy update** có số entry heap phụ thuộc số lần cải thiện, nên phải tính các entry trùng khi đánh giá thời gian/bộ nhớ. Không áp cùng một công thức cho mọi heuristic hoặc mọi số lần reopen của A\*.

**Bài toán lớn có thể bị giới hạn bộ nhớ trước khi bị giới hạn CPU.** Bên cạnh chi phí per-operation, cần giám sát số trạng thái duy nhất, số entry stale, độ dài frontier cực đại và số lần mở rộng.

### Một số lựa chọn khi bộ nhớ hạn chế

- Nếu mục tiêu chỉ là tìm đường theo số bước mà đồ thị đủ nhỏ, BFS với queue đơn giản và parent thường dễ kiểm chứng.
- Nếu chỉ cần một lời giải bất kỳ và có giới hạn độ sâu hợp lý, có thể cân nhắc DFS hoặc iterative deepening, với đánh đổi thời gian mở rộng lại.
- Nếu tìm đường tối ưu có chi phí khác nhau, sử dụng UCS/A\* với min-heap và cơ chế cập nhật đường tốt hơn.
- Nếu heuristic đáng tin và giảm được nhiều lần mở rộng, A\* có thể hiệu quả hơn UCS; không có bảo đảm rằng mọi heuristic sẽ luôn làm ít việc hơn trong mọi cài đặt.
- Nếu dữ liệu đồ thị thay đổi khi đang tìm kiếm, phải xác định cách xử lý thay đổi; các bất biến của tìm đường tĩnh có thể không còn đúng.

## 9. Kiểm tra đúng sai của một thiết kế tìm kiếm

Một phiên bản tìm kiếm cần được kiểm tra ở **các ca biên**, không chỉ trên đồ thị có một đường đi duy nhất.

| Ca kiểm tra | Đầu vào ngắn gọn | Kết quả mong đợi |
| --- | --- | --- |
| Đích trùng điểm xuất phát | `start == goal` | Đường một nút, chi phí 0 |
| Không thể tới đích | S không có đường đến G | Trả `None`, hoặc trạng thái “không tìm thấy” rõ ràng |
| Đồ thị có chu trình | S→A→B→A và B→G | Không lặp vô hạn; vẫn tìm G |
| Cùng state, hai đường có chi phí khác nhau | S→A:4, S→B:1, B→A:1 | Cho phép cập nhật A từ 4 xuống 2 |
| Cạnh chi phí 0 | S→A:0, A→G:2 | Trả đúng chi phí 2; không bỏ cạnh 0 |
| Cạnh chi phí âm | S→A:-1 | UCS/A\* trong ví dụ từ chối dữ liệu đầu vào |
| Heuristic admissible nhưng inconsistent | Ví dụ ở mục 7 | Có thể reopen state và giữ lời giải tối ưu |
| Nhiều entry cùng priority | A và B đều có f=3 | Heap không so sánh trực tiếp các đối tượng state |
| State khác nhau nhưng cùng vị trí | (A, pin 80) và (A, pin 5) | Không gộp nhầm nếu tài nguyên ảnh hưởng đường đi |

Nếu dùng mã Python ở mục 6 trong hệ thống thật, kiểm thử còn phải xét tính nhất quán của đơn vị chi phí, cách làm tròn, việc tạo successors có đầy đủ và chính xác không, cùng khả năng kiểm soát tài nguyên khi không có nghiệm.

### Các bất biến nên đưa vào review mã

1. **Frontier lưu đúng đối tượng:** node với state, g, priority; lựa chọn queue/stack/heap khớp thuật toán.
2. **Đường đi được cập nhật đồng bộ:** khi giảm `best_g[v]`, phải cập nhật `parent[v]`.
3. **Bản ghi cũ không được mở rộng:** so sánh g của entry với `best_g`.
4. **Đánh dấu explored đúng thời điểm:** quy tắc enqueue của BFS không được bê nguyên sang UCS/A\* có trọng số.
5. **Goal test đúng thời điểm:** UCS/A\* kiểm tra khi pop entry hợp lệ.
6. **Đường đi không âm nếu cần tối ưu:** với UCS và phiên bản A\* nêu trong bài, từ chối cạnh âm.
7. **State đủ thông tin cho tương lai:** đừng đánh đồng những tình huống có nguồn lực/điều kiện khác nhau.
8. **Có chiến lược kiểm soát bộ nhớ:** theo dõi số entry trùng và số state mở rộng.

## 10. Ứng dụng và giới hạn của tìm kiếm trong AI

Tìm kiếm là lựa chọn tự nhiên khi có thể mô tả **hành động, điều kiện và chi phí**:

- **Định tuyến:** đi qua các nút đường phố, với chi phí thời gian/quãng đường/năng lượng phù hợp.
- **Lập kế hoạch:** mỗi hành động thay đổi trạng thái công việc, trạng thái nguồn lực và ràng buộc.
- **Tìm lời giải câu đố:** trạng thái là cấu hình trò chơi; thao tác hợp lệ sinh trạng thái kế tiếp.
- **Tìm kiếm cấu hình:** mỗi bước chọn một quyết định nhỏ, thường phối hợp kiểm tra ràng buộc, cắt tỉa nhánh hoặc heuristic.
- **Suy luận trên không gian hữu hạn:** mỗi bước áp dụng một quy tắc hợp lệ để tiến tới điều kiện đích.

Khi dữ liệu lớn hoặc chi phí chuyển trạng thái khó biết trước, học máy có thể hỗ trợ **ước lượng heuristic**, dự báo chi phí hoặc đánh giá trạng thái. Tuy nhiên, nếu muốn giữ bảo đảm tối ưu của A\*, heuristic học được vẫn phải thỏa điều kiện thích hợp (chẳng hạn admissible); chỉ vì nó được huấn luyện tốt không có nghĩa nó thỏa điều kiện này.

Trong trường hợp bài toán yêu cầu đánh giá chính xác sự thật từ dữ liệu nhiễu và không có mô hình chuyển tiếp đầy đủ, hướng **học máy dự đoán** có thể phù hợp hơn tìm kiếm. Việc lựa chọn nên xuất phát từ mục tiêu: cần **lời giải là chuỗi hành động** hay cần **ước lượng một đại lượng chưa biết**?

## 11. Bài tập tự luyện

### Bài 1 — Lựa chọn frontier

Một hệ thống quản lý việc học cần tìm chuỗi thao tác ngắn nhất, tính theo **số thao tác**, để chuyển từ trạng thái A sang trạng thái G. Mỗi thao tác có chi phí bằng nhau, đồ thị hữu hạn nhưng có vòng lặp.

**Yêu cầu:** Hãy chọn giữa stack, queue, min-heap; xác định lúc nào thêm state vào `seen`, cách lưu đường đi và điều kiện dừng.

### Bài 2 — Phát hiện lỗi với explored set

Xét lại đồ thị:

```text
S->A:4, S->B:1, B->A:1, A->G:2, B->G:10
```

Một chương trình UCS thêm `A` vào `visited` ngay sau khi sinh A:4 từ S, rồi bỏ qua mọi lần gặp A tiếp theo.

**Yêu cầu:** Tìm chi phí đường đi mà chương trình có thể trả, chi phí tối ưu thực sự và nêu cách sửa bằng `best_g`.

### Bài 3 — Xác định priority và xử lý hòa

Trong một thời điểm của A\*, ba entry đang chờ:

| Nút | \(g\) | \(h\) |
| --- | ---: | ---: |
| P | 5 | 2 |
| Q | 3 | 5 |
| R | 4 | 1 |

**Yêu cầu:** Tính \(f\) và chọn nút tiếp theo. Nếu hai nút có cùng \(f\), bạn có thể dùng quy tắc phá hòa nào để không phải so sánh trực tiếp hai object state?

### Bài 4 — State đầy đủ và tài nguyên

Một robot cùng ở phòng A trong hai tình huống: còn 20 đơn vị pin hoặc còn 4 đơn vị pin. Từ A tới G cần ít nhất 10 đơn vị pin, và không có điểm sạc khác.

**Yêu cầu:** Vì sao `explored = {"A"}` có thể sai? Hãy đề xuất cách biểu diễn state đầy đủ hơn; cho biết trong trường hợp này có thể loại bỏ trường hợp nào khi biết cả hai tới A với cùng chi phí đã đi và các điều kiện khác như nhau.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** Chọn FIFO queue `deque`, dùng BFS. Thêm state vào `seen` ngay khi enqueue để tránh chèn lặp; lưu `parent[next] = state` ở lần phát hiện đầu. Kiểm tra goal khi pop (hoặc có thể dừng ngay khi phát hiện goal trong BFS đơn giản nếu cách dựng path và mục tiêu đã phù hợp); BFS trả đường ít thao tác nhất do mọi bước có chi phí như nhau.

**Bài 2:** Chương trình có thể trả `S → A → G` với chi phí \(4+2=6\) vì từ chối cập nhật A từ đường qua B. Tối ưu là `S → B → A → G` với chi phí 4. Cách sửa: lưu `best_g[A]`, chỉ loại lần đến A mới nếu `new_g >= best_g[A]`; khi `new_g < best_g[A]`, cập nhật `best_g`, `parent` và thêm entry ưu tiên mới, bỏ entry lỗi thời khi pop.

**Bài 3:** \(f(P)=5+2=7\), \(f(Q)=3+5=8\), \(f(R)=4+1=5\). Chọn R. Nếu hai nút có cùng f, thêm `next(counter)` vào heap tuple `(f, counter, node)` để phá hòa theo thứ tự chèn, không cần so sánh object node.

**Bài 4:** Chỉ lưu vị trí đã loại mất thông tin khả năng đi tiếp. State cần có dạng `(room, battery)`; nếu cả hai có cùng chi phí đã đi và mọi điều kiện khác nhau duy nhất ở lượng pin, trạng thái A với **20 pin** có thể tiếp tục, còn A với **4 pin** không thể đi tới G theo giả định. Nếu có thể chứng minh trạng thái pin cao **không kém** trạng thái pin thấp về mọi bước kế tiếp và hai trường hợp cùng chi phí đã đi, có thể dùng quy tắc thống trị để loại trường hợp pin thấp. Đây là một tối ưu hóa cần chứng minh theo mô hình chuyển tiếp, không phải lý do để mặc định gộp mọi state cùng vị trí.

</details>

## 12. Bảng kiểm thiết kế trước khi triển khai

- [ ] Đã xác định đầy đủ state, successor, goal và đơn vị chi phí.
- [ ] Đã phân biệt **state** với **node**, dữ liệu trong frontier với dữ liệu trong explored.
- [ ] Đã chọn FIFO/LIFO/min-heap phù hợp yêu cầu số bước, chi phí hoặc heuristic.
- [ ] Đã nêu rõ thời điểm **đánh dấu seen** và **đánh dấu expanded**.
- [ ] Đã lưu `best_g` nếu thuật toán cần chấp nhận đường tới cùng state tốt hơn.
- [ ] Đã có cơ chế loại entry heap lỗi thời hoặc cập nhật priority hợp lệ.
- [ ] Đã bảo đảm goal test diễn ra đúng thời điểm theo điều kiện tối ưu.
- [ ] Đã bảo đảm state là khóa định danh ổn định và đủ thông tin cho các bước tiếp theo.
- [ ] Đã kiểm tra điều kiện dùng UCS/A\*: chi phí, heuristic và khả năng reopen.
- [ ] Đã thử đồ thị có chu trình, không có đường đi, nhiều đường tới cùng state và cạnh chi phí 0.
- [ ] Đã ước lượng chi phí thời gian, bộ nhớ và số lần mở rộng trước khi chạy trên không gian lớn.

**Ghi nhớ:** *Frontier* trả lời “mở rộng nút nào tiếp theo?”, *explored set* trả lời “đã xử lý trạng thái nào và ở chất lượng đường đi nào?”, còn *cấu trúc dữ liệu ưu tiên* quyết định hiệu quả lấy nút tiếp theo. Ba phần chỉ tạo thành thuật toán tìm kiếm đúng khi trạng thái, chi phí, thời điểm đánh dấu và quy tắc cập nhật nhất quán với mục tiêu bài toán.

