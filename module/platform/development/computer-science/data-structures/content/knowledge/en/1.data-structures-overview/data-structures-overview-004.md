# Mối liên hệ giữa cấu trúc dữ liệu và thuật toán

Trong khoa học máy tính, **cấu trúc dữ liệu** và **thuật toán** là hai phần gắn bó của cùng một lời giải. Thuật toán mô tả *cần làm gì và theo thứ tự nào* để giải quyết bài toán; cấu trúc dữ liệu quyết định *thông tin được tổ chức ra sao và có thể truy cập, cập nhật như thế nào*. Một thuật toán đúng về ý tưởng vẫn có thể chạy chậm hoặc dùng quá nhiều bộ nhớ nếu dữ liệu được tổ chức không phù hợp. Ngược lại, một cấu trúc dữ liệu hiệu quả chỉ phát huy tác dụng khi thuật toán sử dụng đúng các thao tác mà nó hỗ trợ.

Bài này thuộc chương **Tổng quan** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời rèn cách dùng **bất biến**, phân tích **thời gian và bộ nhớ** để chọn cấu trúc phù hợp với từng bài toán. Trọng tâm của bài là hiểu *vì sao* lựa chọn cấu trúc dữ liệu có thể thay đổi độ đúng, cách cài đặt và hiệu năng của thuật toán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò của cấu trúc dữ liệu, thuật toán và các thao tác cơ bản trên dữ liệu.
2. Giải thích vì sao cùng một mục tiêu có thể có nhiều thuật toán và nhiều cách biểu diễn dữ liệu.
3. Nhận ra những **điều kiện và bất biến** mà thuật toán cần cấu trúc dữ liệu duy trì.
4. Ước lượng chi phí thuật toán từ **số lần thực hiện** và **độ phức tạp của từng thao tác**.
5. Lựa chọn có lý do giữa mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và các biểu diễn đồ thị.

## 2. Hai khái niệm tạo thành một lời giải

**Cấu trúc dữ liệu (data structure)** là cách biểu diễn, sắp xếp và lưu trữ dữ liệu, kèm những thao tác hợp lệ trên dữ liệu đó. Ví dụ, một *stack* cho phép `push` để thêm phần tử lên đỉnh và `pop` để lấy phần tử ở đỉnh theo nguyên tắc **vào sau, ra trước** (LIFO). Một *queue* cho phép đưa phần tử vào cuối và lấy phần tử ở đầu theo nguyên tắc **vào trước, ra trước** (FIFO).

**Thuật toán (algorithm)** là một dãy bước xác định để nhận đầu vào, thực hiện phép tính và tạo đầu ra thỏa yêu cầu. Ví dụ, thuật toán tìm kiếm nhị phân liên tục loại bỏ một nửa khoảng tìm kiếm, còn thuật toán duyệt đồ thị theo chiều rộng (BFS) lần lượt khám phá các đỉnh theo số cạnh tính từ đỉnh xuất phát.

Hai khái niệm trả lời những câu hỏi khác nhau nhưng tác động trực tiếp lên nhau:

| Câu hỏi | Góc nhìn cấu trúc dữ liệu | Góc nhìn thuật toán |
|---|---|---|
| Dữ liệu nằm ở đâu? | Mảng liên tiếp, các nút liên kết, bucket băm, nút cây, danh sách kề… | Truy cập những vị trí hoặc nút nào? |
| Thao tác nào rẻ? | Đọc theo chỉ số, thêm đầu, thêm cuối, tra khóa, lấy phần tử ưu tiên… | Gọi mỗi thao tác bao nhiêu lần? |
| Điều gì phải luôn đúng? | Thứ tự sắp xếp, dạng heap, tính nhất quán liên kết, quy tắc lưu khóa… | Khởi tạo, bảo toàn và khai thác bất biến đó như thế nào? |
| Giới hạn tài nguyên là gì? | Bộ nhớ phụ, dữ liệu trùng lặp, vùng nhớ liên tiếp hay rời rạc… | Tổng thời gian chạy và bộ nhớ phụ cần dùng? |

Ví dụ, muốn kiểm tra một mã học viên có tồn tại hay không, ta có thể duyệt từng phần tử của mảng, tìm nhị phân trên mảng **đã sắp xếp**, hoặc tra cứu trong bảng băm. Cả ba đều giải quyết câu hỏi tồn tại, nhưng cách chuẩn bị dữ liệu, điều kiện áp dụng và chi phí hoàn toàn khác nhau.

```mermaid
flowchart TD
    A["Yêu cầu bài toán và quy mô dữ liệu"] --> B["Các thao tác cần thực hiện"]
    B --> C["Lựa chọn cấu trúc dữ liệu"]
    C --> D["Thiết kế thuật toán và bất biến"]
    D --> E["Phân tích độ đúng, thời gian, bộ nhớ"]
    E --> F{"Đáp ứng yêu cầu?"}
    F -->|Chưa| B
    F -->|Có| G["Cài đặt và kiểm chứng"]
```

Điểm cần nhớ: lựa chọn cấu trúc dữ liệu thường được thực hiện **cùng lúc** với thiết kế thuật toán và có thể được điều chỉnh sau khi phân tích chi phí.

## 3. Thao tác của cấu trúc dữ liệu quyết định chi phí thuật toán

Khi phân tích độ phức tạp, không thể chỉ đếm số vòng lặp. Cần biết **mỗi vòng lặp thực hiện thao tác gì và thao tác đó tốn bao nhiêu**.

Giả sử thuật toán thực hiện các loại thao tác `op₁`, `op₂`, …; mỗi thao tác xuất hiện `fᵢ(n)` lần với chi phí `cᵢ(n)`. Ta có thể bắt đầu bằng mô hình:

\[
T(n) \approx \sum_i f_i(n)\,c_i(n) + \text{chi phí xử lý khác}.
\]

Mô hình này không phải công thức đo thời gian tuyệt đối; nó giúp tránh sai lầm khi coi tra cứu trên mảng và tra cứu trên bảng băm là tương đương.

### Bảng tham chiếu các thao tác thường gặp

| Cấu trúc dữ liệu | Thao tác điển hình | Chi phí thường gặp | Điều kiện cần nhớ |
|---|---|---|---|
| Mảng / mảng động | Đọc phần tử tại chỉ số | `O(1)` | Có chỉ số hợp lệ |
| Mảng động | Thêm cuối | `O(1)` *trung bình khấu hao* | Một lần mở rộng vùng lưu trữ có thể tốn `O(n)` |
| Mảng | Chèn/xóa giữa | `O(n)` | Phải dịch chuyển phần tử |
| Danh sách liên kết | Thêm hoặc xóa đầu | `O(1)` | Có con trỏ đến nút đầu; truy cập chỉ số thường `O(n)` |
| Stack | `push`, `pop` | `O(1)` | Với cài đặt thông dụng; mảng động có thể tính khấu hao |
| Queue | `enqueue`, `dequeue` | `O(1)` | Với deque, danh sách liên kết có đầu/cuối, hoặc mảng vòng phù hợp |
| Bảng băm | Tìm, thêm, xóa theo khóa | `O(1)` *kỳ vọng/trung bình* | Phụ thuộc hàm băm, tải bảng và xử lý va chạm; trường hợp xấu có thể `O(n)` |
| Cây tìm kiếm nhị phân cân bằng | Tìm, thêm, xóa | `O(log n)` | Phải duy trì cân bằng và quy tắc thứ tự |
| Heap nhị phân | Xem phần tử ưu tiên nhất | `O(1)` | Chỉ đảm bảo phần tử ở gốc có ưu tiên nhất, không sắp xếp toàn bộ |
| Heap nhị phân | Thêm, lấy phần tử ưu tiên nhất | `O(log n)` | Phải khôi phục bất biến heap sau thay đổi |
| Đồ thị dạng danh sách kề | Duyệt các đỉnh kề của `v` | `O(deg(v))` | Tổng kích thước biểu diễn là `O(V + E)` với đồ thị thông thường |

Trong bảng, `n` là số phần tử, `V` là số đỉnh, `E` là số cạnh, `deg(v)` là số cạnh kề đỉnh `v`. Đây là độ phức tạp của **các cách cài đặt phổ biến**, không phải lời hứa cho mọi ngôn ngữ hay mọi thư viện. Đối với thao tác cần tìm nút trước khi sửa trong danh sách liên kết, thời gian tìm kiếm vẫn phải được cộng vào tổng chi phí.

### Ví dụ: một phép kiểm tra thành `O(n²)`

Yêu cầu: loại bỏ mã trùng trong một danh sách nhưng **giữ nguyên thứ tự xuất hiện đầu tiên**. Cách trực tiếp là lưu các mã đã gặp trong một mảng rồi liên tục kiểm tra sự tồn tại:

```python
def unique_with_list(items):
    result = []
    for item in items:
        if item not in result:
            result.append(item)
    return result
```

Với `n` mã đều khác nhau, phép `item not in result` phải duyệt ngày càng nhiều phần tử. Tổng số lần so sánh xấp xỉ `0 + 1 + 2 + … + (n - 1)`, nên thời gian trường hợp xấu là **`O(n²)`**. Thuật toán chỉ có một vòng lặp `for`, nhưng thao tác `in` bên trong không có chi phí hằng số.

Nếu chỉ cần kiểm tra một mã đã xuất hiện hay chưa, dùng thêm một **tập hợp triển khai bằng bảng băm** sẽ thay đổi chi phí:

```python
def unique_with_set(items):
    seen = set()
    result = []

    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)

    return result

print(unique_with_set(["A12", "B05", "A12", "C09", "B05"]))
# ['A12', 'B05', 'C09']
```

Mỗi lần kiểm tra hoặc thêm vào `seen` có chi phí kỳ vọng `O(1)`, nên tổng thời gian **kỳ vọng `O(n)`**; bộ nhớ phụ là **`O(n)`** cho `seen` và danh sách kết quả. Các phần tử phải dùng được làm khóa băm (trong Python, chúng phải *hashable*). Trường hợp va chạm băm bất lợi có thể khiến chi phí tăng. Cấu trúc `seen` giúp thuật toán trả lời nhanh câu hỏi “đã gặp chưa?”, trong khi `result` giữ thứ tự đầu vào.

Ví dụ này minh họa hai điều: **một bài toán có thể cần phối hợp nhiều cấu trúc dữ liệu**, và thay đổi cấu trúc để hỗ trợ đúng thao tác thường xuyên có thể cải thiện độ phức tạp toàn thuật toán.

## 4. Thuật toán đòi hỏi cấu trúc dữ liệu thỏa điều kiện và bất biến

**Bất biến (invariant)** là tính chất luôn đúng ở những thời điểm xác định trong quá trình vận hành. Thuật toán thường dựa vào bất biến để chứng minh kết quả đúng; các thao tác sửa dữ liệu phải giữ lại tính chất đó.

Ví dụ:

- **Mảng đã sắp xếp:** phần tử đứng trước không lớn hơn phần tử đứng sau. Đây là điều kiện cần để tìm kiếm nhị phân loại bỏ nửa khoảng tìm kiếm một cách an toàn.
- **Stack:** `pop` luôn lấy phần tử được `push` gần đây nhất còn tồn tại. Tính chất này giúp xử lý dấu ngoặc lồng nhau hoặc mô phỏng lời gọi hàm.
- **Queue:** phần tử được thêm trước sẽ được lấy trước. BFS dựa vào thứ tự FIFO để khảo sát các đỉnh theo từng lớp khoảng cách.
- **Min-heap:** khóa của cha không lớn hơn khóa của các con. Nhờ vậy phần tử nhỏ nhất luôn nằm ở gốc, dù các phần tử còn lại chưa được sắp xếp hoàn toàn.
- **Cây tìm kiếm nhị phân:** các khóa thuộc cây con trái nhỏ hơn (hoặc theo quy ước xử lý phần tử bằng nhau), còn các khóa thuộc cây con phải lớn hơn khóa nút hiện tại. Thuật toán tìm kiếm mới biết phải rẽ nhánh nào.

### Tìm kiếm nhị phân: thuật toán đúng nhờ dữ liệu có thứ tự

```python
def binary_search(sorted_values, target):
    left, right = 0, len(sorted_values) - 1

    while left <= right:
        mid = left + (right - left) // 2

        if sorted_values[mid] == target:
            return mid
        if sorted_values[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return -1

print(binary_search([3, 7, 11, 18, 24, 30], 18))  # 3
```

Giả sử đầu vào được sắp xếp không giảm và cho phép truy cập trực tiếp theo chỉ số. Ở đầu mỗi vòng lặp, một bất biến là: **nếu `target` có trong mảng thì ít nhất một vị trí chứa nó vẫn nằm trong đoạn `[left, right]`**. So sánh tại `mid` cho phép loại bỏ nửa đoạn không thể chứa mục tiêu. Số phần tử cần xem giảm gần một nửa sau mỗi bước, nên thời gian là `O(log n)` và bộ nhớ phụ `O(1)` với cách cài đặt lặp.

Nếu mảng **chưa sắp xếp**, lập luận loại bỏ nửa đoạn là sai, dù mã vẫn chạy. Nếu chuyển cùng các phép truy cập theo vị trí sang **danh sách liên kết**, muốn đến nút thứ `mid` thường phải đi qua nhiều nút (`O(n)` cho một lần định vị), vì vậy không còn lợi thế truy cập chỉ số `O(1)` của mảng. Điều này cho thấy **thuật toán và cách biểu diễn phải tương thích**; đếm số lần chia đôi mà bỏ qua chi phí định vị sẽ gây đánh giá sai.

Ngoài ra, nếu mỗi lần tìm đều phải sắp xếp lại một mảng chưa có thứ tự (`O(n log n)` với thuật toán sắp xếp so sánh phù hợp), ta không thể gọi chi phí của cả quy trình là `O(log n)`. Phải tính thêm **chi phí chuẩn bị dữ liệu**, nhất là khi chỉ có một truy vấn.

## 5. Cùng thuật toán, khác cấu trúc: BFS trên đồ thị

Xét bài toán tìm tuyến đường đi qua **ít cạnh nhất** giữa hai điểm trong đồ thị không trọng số. BFS phù hợp vì nó khám phá các đỉnh cách điểm xuất phát 0 cạnh, rồi 1 cạnh, 2 cạnh, … Để giữ thứ tự này, BFS cần **queue FIFO**.

Ta có thể biểu diễn đồ thị bằng **danh sách kề**: mỗi đỉnh đi kèm danh sách các đỉnh có cạnh nối với nó.

```python
from collections import deque

def shortest_path_unweighted(graph, start, goal):
    queue = deque([start])
    parent = {start: None}  # Đồng thời đánh dấu các đỉnh đã phát hiện.

    while queue:
        current = queue.popleft()

        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return path[::-1]

        for neighbor in graph.get(current, []):
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

    return None  # Không tồn tại đường đi từ start đến goal.


graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C", "E"],
    "E": ["D"],
}

print(shortest_path_unweighted(graph, "A", "E"))
# ['A', 'B', 'D', 'E']
```

**Vì sao đúng?** Mỗi đỉnh được đánh dấu khi đưa vào queue, nên không bị đưa vào nhiều lần. Các đỉnh được lấy ra theo thứ tự không giảm của số cạnh tính từ `start`. Khi gặp `goal`, chuỗi `parent` khôi phục một đường đi có số cạnh ít nhất. Nếu có nhiều đường đi ngắn nhất, thứ tự liệt kê hàng xóm quyết định đường nào được trả về.

**Chi phí với danh sách kề:** mỗi đỉnh được đưa vào queue nhiều nhất một lần và mỗi cạnh được kiểm tra một số lần hằng số, nên thời gian là **`O(V + E)`**, bộ nhớ phụ cho queue và `parent` là **`O(V)`**; bản thân biểu diễn đồ thị chiếm **`O(V + E)`**.

Nếu vẫn dùng BFS nhưng biểu diễn bằng **ma trận kề `V × V`**, để tìm hàng xóm của một đỉnh ta thường quét hết một hàng gồm `V` ô. Duyệt tối đa `V` đỉnh mất **`O(V²)`** thời gian và ma trận cần **`O(V²)`** bộ nhớ. Ma trận có lợi khi phải hỏi nhanh “có cạnh trực tiếp giữa `u` và `v` không?”, trong khi danh sách kề thường tiết kiệm hơn cho đồ thị thưa và thao tác duyệt hàng xóm.

**Chọn queue cũng quan trọng:** trong Python, `collections.deque.popleft()` là `O(1)`; dùng `list.pop(0)` phải dịch các phần tử còn lại (`O(k)` khi danh sách có `k` phần tử), có thể làm tăng mạnh tổng thời gian của BFS. Nếu thay queue bằng stack, ta chuyển sang cách duyệt gần với DFS: vẫn có thể tìm được đường đi, nhưng **không bảo đảm ít cạnh nhất** như BFS.

Lưu ý: với các cạnh có trọng số khác nhau, BFS thông thường không bảo đảm đường đi có **tổng trọng số nhỏ nhất**. Một bài toán đường đi ngắn nhất với trọng số không âm thường sử dụng thuật toán Dijkstra và có thể dùng **priority queue triển khai bằng heap** để chọn đỉnh cần xử lý tiếp.

## 6. Cấu trúc dữ liệu có thể dẫn đến cách thiết kế thuật toán khác

Giả sử hệ thống nhận công việc mới liên tục và phải lấy công việc có **độ ưu tiên cao nhất** tại mỗi thời điểm (quy ước số ưu tiên nhỏ hơn nghĩa là gấp hơn):

- **Mảng chưa sắp xếp:** thêm công việc ở cuối nhanh, nhưng để lấy công việc ưu tiên nhất phải quét đến `O(n)` phần tử.
- **Mảng luôn sắp xếp:** biết ngay công việc ưu tiên nhất, nhưng chèn vào giữa có thể phải dịch chuyển `O(n)` phần tử.
- **Min-heap:** thêm công việc và lấy công việc ưu tiên nhất đều tốn `O(log n)`, xem công việc ở đỉnh tốn `O(1)`.

Ví dụ minh họa bằng `heapq` của Python:

```python
import heapq
from itertools import count

def jobs_in_priority_order(jobs):
    heap = []
    sequence = count()  # Giữ thứ tự nhận khi độ ưu tiên bằng nhau.

    for priority, job_name in jobs:
        heapq.heappush(heap, (priority, next(sequence), job_name))

    while heap:
        _, _, job_name = heapq.heappop(heap)
        yield job_name


jobs = [(2, "Gửi báo cáo"), (1, "Xử lý sự cố"), (2, "Đồng bộ dữ liệu")]
print(list(jobs_in_priority_order(jobs)))
# ['Xử lý sự cố', 'Gửi báo cáo', 'Đồng bộ dữ liệu']
```

Đoạn mã có `n` lần thêm và `n` lần lấy từ heap, tổng **`O(n log n)`** thời gian và `O(n)` bộ nhớ. Ưu điểm của heap rõ nhất khi công việc **được thêm và lấy xen kẽ** trong hệ thống đang chạy. Nếu đã biết toàn bộ công việc từ đầu và chỉ cần xuất ra một lần, sắp xếp một lần cũng đạt `O(n log n)`; không nên mặc định heap luôn tốt hơn sắp xếp. Nếu mục tiêu là tạo heap từ một danh sách có sẵn, thao tác `heapify` có thể dựng heap trong `O(n)` thời gian.

Ở đây bất biến **cha có ưu tiên không lớn hơn con** cho phép thuật toán tránh sắp xếp toàn bộ dữ liệu sau mỗi lần thêm hoặc lấy. Chính cách tổ chức dữ liệu tạo ra một chiến lược xử lý hiệu quả.

## 7. Nhìn hai chiều: chọn cấu trúc cho thuật toán, chọn thuật toán cho cấu trúc

| Nhu cầu bài toán | Lựa chọn thường hợp lý | Thuật toán tận dụng điều gì? | Cần cân nhắc |
|---|---|---|---|
| Truy cập phần tử thứ `i` thường xuyên | Mảng | Truy cập ngẫu nhiên `O(1)` | Chèn/xóa giữa có thể `O(n)` |
| Thêm/xóa liên tục ở đầu một chuỗi | Danh sách liên kết | Đổi liên kết tại đầu `O(1)` | Tìm theo chỉ số hoặc theo giá trị `O(n)` |
| Kiểm tra biểu thức có ngoặc lồng nhau | Stack | Ghép dấu đóng với dấu mở gần nhất chưa ghép | Phải xử lý stack rỗng, thứ tự đóng và phần tử còn dư |
| Xử lý theo thứ tự đến | Queue | FIFO | Chọn cài đặt có lấy đầu hiệu quả |
| Tra cứu một khóa trong tập lớn | Bảng băm | Tìm khóa kỳ vọng `O(1)` | Bộ nhớ và va chạm băm; không có thứ tự khóa tự nhiên theo giá trị |
| Cần duy trì tập khóa có thứ tự, hỏi khoảng giá trị | Cây tìm kiếm cân bằng | Tìm/chèn/xóa `O(log n)`; duyệt có thứ tự | Phải giữ bất biến cân bằng và thứ tự |
| Liên tục lấy phần tử nhỏ nhất/lớn nhất | Heap | Phần tử ưu tiên nhất ở gốc | Không hỗ trợ tìm bất kỳ phần tử nào trong `O(log n)` nếu không thêm chỉ mục |
| Duyệt các quan hệ kết nối thưa | Đồ thị danh sách kề | Duyệt hàng xóm hiệu quả | Tra cứu sự tồn tại của một cạnh tùy cách lưu hàng xóm |

Một cấu trúc dữ liệu cũng có thể được **cài đặt bằng nhiều cơ chế**. Stack có thể dựa trên mảng động hoặc danh sách liên kết; queue có thể dựa trên mảng vòng hoặc danh sách liên kết. Quy tắc LIFO/FIFO thuộc về **kiểu dữ liệu trừu tượng (ADT)**, còn kích thước bộ nhớ, chi phí cấp phát và các thao tác cụ thể phụ thuộc **cách cài đặt**. Khi phân tích thuật toán, cần biết cả giao diện thao tác lẫn chi phí thực tế của cách cài đặt đang dùng.

Tương tự, một cấu trúc có thể phục vụ nhiều thuật toán: trên mảng, ta có thể tìm tuyến tính, tìm nhị phân nếu đã sắp xếp, dùng two pointers, hay sắp xếp trước khi truy vấn. Vì vậy, không tồn tại quy tắc đơn giản kiểu “bài toán X luôn dùng cấu trúc Y” mà không xét ràng buộc và tần suất thao tác.

## 8. Cách lựa chọn cho một bài toán thực tế

Giả sử phải thiết kế chức năng quản lý mã sản phẩm, gồm tra cứu nhanh theo mã, đôi khi hiển thị danh sách tăng dần theo mã, và thường xuyên nhận thêm sản phẩm. Hãy đi qua các bước sau:

**Bước 1 — Xác định yêu cầu chính xác.** Dữ liệu có bao nhiêu phần tử? Tần suất tra cứu, thêm, xóa và liệt kê theo thứ tự thế nào? Có cần giữ thứ tự nhập không? Khóa có thể trùng không? Một câu hỏi “tìm nhanh” chưa đủ để chọn cấu trúc.

**Bước 2 — Liệt kê các thao tác chiếm chi phí chủ yếu.** Nếu hàng triệu lần tra cứu theo mã nhưng chỉ vài lần liệt kê, bảng băm có thể là cấu trúc chính; khi cần hiển thị có thứ tự, có thể lấy các khóa ra sắp xếp, trả chi phí khi thực hiện tác vụ đó. Nếu thường xuyên hỏi các mã trong một khoảng liên tục, cây tìm kiếm cân bằng hoặc chỉ mục có thứ tự có thể phù hợp hơn.

**Bước 3 — Đặt ra bất biến và điều kiện đúng.** Mã phải duy nhất hay được phép trùng? Khi thêm hoặc xóa, cấu trúc phải duy trì điều gì? Có thể đổi dữ liệu trong lúc duyệt không? Thuật toán chỉ đúng khi những tiền điều kiện này được thực hiện.

**Bước 4 — Tính chi phí của *toàn bộ quy trình*.** Không chỉ tính thời gian của một thao tác: cần cộng thời gian dựng cấu trúc, số lần thực hiện từng thao tác, cập nhật sau biến động, và bộ nhớ. Với `q` lần tìm kiếm trong `n` giá trị, duyệt tuyến tính tốn tối đa `O(qn)`; sắp xếp mảng một lần rồi tìm nhị phân tốn `O(n log n + q log n)` nếu dữ liệu không đổi; xây bảng băm và tra cứu thường có tổng chi phí kỳ vọng `O(n + q)` nhưng cần thêm bộ nhớ `O(n)`. Các biểu thức chỉ là mô hình trong những giả định đã nêu.

**Bước 5 — Kiểm chứng trên dữ liệu đại diện.** Kiểm tra trường hợp rỗng, một phần tử, nhiều khóa trùng, dữ liệu đã sắp xếp hoặc sắp xếp ngược, tải cao và các kích thước lớn. Đo thời gian và bộ nhớ với thư viện, ngôn ngữ, phần cứng sử dụng thực tế; độ phức tạp tiệm cận không phản ánh hết chi phí bộ nhớ đệm, cấp phát và hằng số triển khai.

### Những ngộ nhận cần tránh

1. **“Có một vòng lặp thì là `O(n)`.”** Phép tìm kiếm, chèn hay xóa nằm trong vòng lặp có thể tự tốn `O(n)`.
2. **“Bảng băm luôn nhanh `O(1)`.”** Đây là chi phí kỳ vọng cho những thao tác và giả định phù hợp; không bảo đảm trường hợp xấu và không hỗ trợ truy vấn thứ tự theo khóa như cây có thứ tự.
3. **“Dùng cấu trúc có thao tác nhanh nhất là tốt nhất.”** Phải xét hỗn hợp thao tác, chi phí xây dựng, bộ nhớ, đặc tính dữ liệu và mức độ đơn giản của cài đặt.
4. **“Đúng thuật toán là đủ.”** Tìm nhị phân trên dữ liệu chưa sắp xếp, hoặc dùng BFS cho cạnh có trọng số khác nhau để tìm đường có tổng trọng số nhỏ nhất, có thể cho kết quả sai.
5. **“Big-O của cấu trúc dữ liệu là Big-O của chương trình.”** Độ phức tạp cuối cùng là tổng chi phí của các thao tác mà thuật toán thật sự thực hiện.

## 9. Tự vận dụng

Thử giải thích bằng lời, sau đó tự kiểm tra đáp án gợi ý:

**Tình huống A.** Một ứng dụng cần kiểm tra mỗi mã khuyến mãi đã được dùng hay chưa hàng nghìn lần mỗi giây, không yêu cầu duyệt mã theo thứ tự tăng dần. **Gợi ý:** bảng băm cho tập mã đã dùng phù hợp với tra cứu tồn tại thường xuyên; xem xét bộ nhớ, tính hợp lệ của khóa và yêu cầu lưu trữ lâu dài riêng biệt.

**Tình huống B.** Bạn muốn tìm đường qua ít trạm trung chuyển nhất trên mạng kết nối, mỗi lần đi từ trạm này sang trạm kề được tính một bước. **Gợi ý:** biểu diễn đồ thị bằng danh sách kề và dùng BFS cùng queue; giữ cấu trúc đánh dấu đỉnh đã thăm để không lặp vô hạn.

**Tình huống C.** Một bộ xử lý liên tục nhận sự kiện mới và phải lấy sự kiện gấp nhất. **Gợi ý:** heap/priority queue hỗ trợ thêm và lấy ưu tiên trong `O(log n)` mỗi lần; nếu hai sự kiện cùng ưu tiên, cần quy tắc phá hòa rõ ràng.

**Tình huống D.** Một hệ thống giữ 100 bản ghi nhưng chỉ tìm kiếm một lần, trong khi dữ liệu chưa được sắp xếp. Có nên bắt buộc sắp xếp để tìm nhị phân? **Gợi ý:** không nhất thiết; duyệt tuyến tính `O(n)` thường hợp lý hơn việc trả chi phí sắp xếp `O(n log n)` cho một truy vấn duy nhất.

## 10. Kết luận

**Cấu trúc dữ liệu quy định thao tác và các bất biến; thuật toán tổ chức những thao tác đó thành lời giải đúng.** Muốn đánh giá hiệu năng, hãy tính cả số lần thao tác, chi phí mỗi thao tác, thời gian chuẩn bị dữ liệu và bộ nhớ phụ. Khi chọn một cấu trúc, bắt đầu từ nhu cầu của bài toán: tra theo chỉ số, kiểm tra tồn tại, cập nhật vị trí, duy trì thứ tự, xử lý FIFO/LIFO, lấy phần tử ưu tiên hay duyệt quan hệ đồ thị.

Quan trọng hơn việc ghi nhớ một bảng Big-O là khả năng trả lời ba câu hỏi: **Thuật toán cần bất biến nào? Cấu trúc đang chọn hỗ trợ những thao tác ấy với chi phí gì? Các chi phí đó có phù hợp với dữ liệu và tần suất sử dụng thực tế không?** Trả lời được chúng là nền tảng để học sâu từng cấu trúc dữ liệu và thiết kế thuật toán hiệu quả.
