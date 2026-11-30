# Truy cập theo vị trí, khóa, thứ tự và quan hệ

Trong một chương trình, câu hỏi “lấy dữ liệu như thế nào?” thường quan trọng không kém câu hỏi “lưu dữ liệu gì?”. Cùng một tập đối tượng có thể cần được truy cập theo **vị trí** (phần tử thứ 5), **khóa** (bản ghi có mã A17), **thứ tự** (công việc đến trước hoặc có ưu tiên cao nhất) hoặc **quan hệ** (những đỉnh nối với A, đường đi từ A đến B). Mỗi kiểu truy cập dẫn tới những cấu trúc dữ liệu và chi phí khác nhau.

Bài học thuộc chương **Tổng quan** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mục tiêu của mô-đun là xây dựng nền tảng về **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; hiểu bất biến, thao tác, độ phức tạp thời gian và bộ nhớ để chọn cấu trúc phù hợp. Ở đây, ta bắt đầu từ *nhu cầu truy cập* rồi mới chọn cách tổ chức dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bốn kiểu truy cập và diễn đạt yêu cầu bài toán bằng thao tác cụ thể.
- Giải thích vì sao mảng truy cập theo chỉ số nhanh, bảng băm tra theo khóa hiệu quả, queue/heap phục vụ các loại thứ tự khác nhau và đồ thị biểu diễn quan hệ.
- Đọc độ phức tạp Big-O đúng điều kiện: trường hợp trung bình, trường hợp xấu nhất, chi phí khấu hao và chi phí bộ nhớ.
- Chọn một hoặc nhiều cấu trúc dữ liệu, nêu được bất biến cần giữ khi thêm, sửa, xóa.

## 2. Bốn kiểu truy cập là bốn câu hỏi khác nhau

| Kiểu truy cập | Câu hỏi điển hình | Thao tác nổi bật | Cấu trúc thường cân nhắc |
| --- | --- | --- | --- |
| **Theo vị trí** | “Phần tử ở chỉ số i là gì?” | Lấy/cập nhật phần tử thứ i | Mảng, mảng động; danh sách liên kết khi chủ yếu nối/chèn qua nút đã biết |
| **Theo khóa** | “Đối tượng mang mã k ở đâu?” | Tìm, thêm, cập nhật, xóa bằng khóa | Bảng băm (map/dictionary); cây tìm kiếm cân bằng khi cần khóa có thứ tự |
| **Theo thứ tự** | “Phần tử nào được xử lý tiếp?” | FIFO, LIFO, ưu tiên nhỏ/lớn nhất, duyệt theo khóa đã sắp | Queue, stack, deque, heap, cây tìm kiếm, mảng đã sắp |
| **Theo quan hệ** | “A nối với ai? Có đường từ A đến B không?” | Liệt kê hàng xóm, kiểm tra cạnh, duyệt/tìm đường | Đồ thị dạng danh sách kề/ma trận kề; cây cho quan hệ phân cấp |

**Chú ý:** một đối tượng có thể đồng thời thuộc nhiều kiểu truy cập. Ví dụ, danh sách bài học có thứ tự hiển thị, mỗi bài có mã duy nhất, còn quan hệ “bài A là điều kiện tiên quyết của bài B” tạo thành một đồ thị. Không nên ép mọi thao tác vào một cấu trúc chỉ vì dữ liệu cùng thuộc một hệ thống.

### 2.1. Từ yêu cầu nghiệp vụ sang thao tác

Giả sử hệ thống quản lý 100.000 đơn hàng:

1. “Mở đơn hàng có ID O-2026-15”: cần **tra khóa**.
2. “Hiển thị đơn thứ 20 trên một danh sách đã xác định”: cần **truy cập vị trí**.
3. “Lấy yêu cầu hỗ trợ đến sớm nhất”: cần **FIFO**; “xử lý yêu cầu khẩn cấp nhất”: cần **ưu tiên**.
4. “Tìm các đơn liên quan bởi quan hệ hoàn tiền/đổi trả”: cần **duyệt quan hệ**.

Các câu hỏi này khác nhau ngay cả khi chúng dùng chung một bản ghi đơn hàng. Để chọn cấu trúc, ta phải nêu thêm số lượng dữ liệu, tần suất từng thao tác, có cần thứ tự ổn định hay không và dữ liệu thay đổi ra sao.

## 3. Truy cập theo vị trí: mảng và danh sách liên kết

### 3.1. Mảng: biết chỉ số thì truy cập trực tiếp

Một **mảng** đặt phần tử theo thứ tự vị trí. Với mảng có n phần tử và đánh chỉ số từ 0, chỉ số hợp lệ thỏa **0 ≤ i < n**. Đối với mảng lưu liên tiếp trong bộ nhớ, địa chỉ phần tử thứ i có thể tính từ địa chỉ đầu, kích thước phần tử và i. Do đó:

- Đọc hoặc ghi phần tử tại chỉ số i: **O(1)**.
- Duyệt toàn bộ n phần tử: **O(n)**.
- Tìm một giá trị khi chưa biết vị trí trong mảng chưa sắp: **O(n)** ở trường hợp xấu nhất.
- Chèn/xóa ở đầu hay giữa: **O(n)** vì thường phải dịch các phần tử còn lại.

**Mảng động** (ví dụ kiểu **list** của Python) quản lý thêm dung lượng dự phòng. Thêm vào cuối thường **O(1) khấu hao**: đa số lần thêm nhanh, đôi lúc phải cấp phát vùng lớn hơn và sao chép các phần tử nên một lần thêm riêng lẻ có thể tốn **O(n)**. “Khấu hao” là chi phí trung bình trên cả một chuỗi thao tác, không phải lời hứa mọi lần thêm đều O(1).

Ví dụ:

~~~python
scores = [7, 8, 10, 9]
assert scores[2] == 10       # Truy cập bằng chỉ số: O(1)

scores[1] = 9                # Cập nhật một vị trí: O(1)
scores.append(6)             # Thêm cuối: O(1) khấu hao
first = scores.pop(0)        # Xóa đầu: O(n), phải dịch phần tử

assert first == 7
assert scores == [9, 10, 9, 6]
~~~

Chỉ số chỉ có nghĩa tương ứng với **trạng thái mảng hiện tại**. Sau khi chèn một phần tử ở đầu, “phần tử thứ 3” có thể là đối tượng khác trước đó. Vì vậy, chỉ số không nên được dùng làm ID bền vững của đối tượng.

### 3.2. Danh sách liên kết: thuận cho nối/chèn khi đã có nút

**Danh sách liên kết** gồm các nút (node) và liên kết tới nút kế tiếp; danh sách liên kết đôi còn có liên kết tới nút trước. Các nút không nhất thiết nằm cạnh nhau trong bộ nhớ.

Nếu **đã có tham chiếu đến nút phù hợp**, việc thay đổi một số liên kết để chèn hoặc xóa một nút có thể đạt **O(1)**. Tuy nhiên, để lấy “nút thứ i” từ đầu danh sách, ta phải đi qua các nút trước đó: **O(n)** trong trường hợp xấu nhất. Tìm nút mang giá trị x cũng thường O(n).

Ví dụ sơ đồ:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> null

Muốn lấy C: đi từ A qua B đến C.
Muốn chèn X sau B (đã có tham chiếu B):
[A] -> [B] -> [X] -> [C] -> null
~~~

**Điều kiện của O(1) rất quan trọng:** “chèn sau nút B” khác “tìm nút có giá trị B rồi chèn sau nó”. Công đoạn *tìm B* có thể tốn O(n). Danh sách liên kết cũng cần thêm bộ nhớ cho liên kết; việc duyệt nút có thể kém thân thiện với bộ nhớ đệm CPU so với mảng.

### 3.3. Chọn theo vị trí hay theo khả năng chỉnh sửa

| Mẫu truy cập | Gợi ý | Vì sao |
| --- | --- | --- |
| Đọc phần tử thứ i rất thường xuyên | Mảng/mảng động | Truy cập chỉ số O(1) |
| Duyệt tuần tự khối dữ liệu lớn | Mảng thường có lợi | Bố trí bộ nhớ liên tiếp, duyệt hiệu quả |
| Thêm cuối, thỉnh thoảng đọc theo chỉ số | Mảng động | Thêm cuối O(1) khấu hao, đọc vị trí O(1) |
| Thường xuyên chèn/xóa **sau nút đã có tham chiếu** | Danh sách liên kết | Chỉ cập nhật liên kết, thường O(1) |
| Cần xóa đầu liên tục theo FIFO | Queue/deque hoặc danh sách liên kết phù hợp | Tránh dịch toàn bộ phần tử như khi xóa đầu mảng |

## 4. Truy cập theo khóa: bảng băm và cây tìm kiếm

### 4.1. Khóa khác với vị trí

**Khóa** là định danh hoặc thuộc tính dùng để tra cứu, chẳng hạn mã học viên, mã sản phẩm hoặc tên tài khoản. Khóa **không phải** “vị trí thứ k”. Nếu thêm một bản ghi trước bản ghi khác, ID của bản ghi cũ không được tự thay đổi.

Một **map/dictionary** ánh xạ khóa sang giá trị:

~~~python
lessons_by_id = {
    "DS-001": {"title": "Mảng", "duration": 35},
    "DS-002": {"title": "Danh sách liên kết", "duration": 40},
}

assert lessons_by_id["DS-002"]["duration"] == 40

lessons_by_id["DS-002"]["duration"] = 45  # Cập nhật theo khóa
lessons_by_id["DS-003"] = {"title": "Stack", "duration": 25}

if "DS-001" in lessons_by_id:
    print(lessons_by_id["DS-001"]["title"])
~~~

Với **bảng băm** (hash table), hàm băm giúp xác định vùng tìm khóa. Tra, thêm, xóa thường có chi phí **O(1) kỳ vọng/trung bình**, nhưng **O(n) ở trường hợp xấu nhất** khi va chạm băm hoặc các điều kiện bất lợi khác. Bảng băm còn dùng bộ nhớ cho bảng chứa, ô trống và cơ chế xử lý va chạm.

Để tra khóa đúng, cấu trúc phải có quy tắc xác định **khóa bằng nhau** và **giá trị băm phù hợp với phép so sánh bằng nhau**. Trong Python, khóa của **dict** phải là đối tượng có thể băm được; tránh thay đổi nội dung ảnh hưởng tới hash/equality của khóa khi khóa đang được lưu.

### 4.2. Nếu cần khóa theo thứ tự: cây tìm kiếm cân bằng

Bảng băm mạnh về truy vấn **khóa chính xác**, nhưng tự nó không cung cấp thao tác “khóa nhỏ nhất”, “khóa nằm trong khoảng [a, b]” theo thứ tự sắp xếp.

**Cây tìm kiếm nhị phân** (binary search tree) tổ chức khóa theo quy tắc: khóa ở nhánh trái nhỏ hơn nút hiện tại, khóa ở nhánh phải lớn hơn (cần quy ước riêng khi trùng khóa). Với **cây tự cân bằng** như AVL hoặc red-black tree, tra, chèn, xóa theo khóa đạt **O(log n) trường hợp xấu nhất**; duyệt theo thứ tự khóa mất O(n), còn truy vấn k kết quả trong một khoảng thường đạt O(log n + k).

Cần phân biệt:

- **Cây tìm kiếm thông thường không đảm bảo cân bằng**: nếu suy biến thành một chuỗi, độ cao có thể là n và tra cứu tốn O(n).
- **Cây cân bằng** giữ bất biến về hình dạng/độ cao bằng các phép điều chỉnh khi cập nhật, đổi lại logic phức tạp hơn và thường dùng thêm bộ nhớ cho nút/liên kết.
- **Tìm kiếm nhị phân trên mảng đã sắp** cũng tra giá trị trong O(log n), nhưng chèn ở vị trí đúng thứ tự vẫn có thể tốn O(n) vì phải dịch phần tử.

Ví dụ nhu cầu: tìm nhanh sản phẩm theo mã → cân nhắc bảng băm; hiển thị mọi sản phẩm có giá trong khoảng và cập nhật liên tục → cân nhắc cấu trúc có thứ tự như cây cân bằng hoặc một chỉ mục sắp xếp phù hợp.

## 5. Truy cập theo thứ tự: “thứ tự” nào?

Từ “thứ tự” có ít nhất bốn nghĩa thường gặp. Phải xác định nghĩa trước khi chọn cấu trúc.

| Loại thứ tự | Câu hỏi | Cấu trúc/ý tưởng |
| --- | --- | --- |
| **Thứ tự vị trí/hiển thị** | “Mục thứ 3 trong danh sách là gì?” | Mảng/mảng động |
| **Thứ tự đến và xử lý** | “Ai đến trước?” hoặc “Ai được thêm gần nhất?” | Queue FIFO, stack LIFO |
| **Thứ tự theo giá trị khóa** | “Các khóa từ A đến M theo thứ tự tăng dần?” | Mảng đã sắp, cây tìm kiếm cân bằng |
| **Thứ tự ưu tiên** | “Công việc có mức ưu tiên cao nhất là gì?” | Priority queue thường cài bằng heap |

### 5.1. Stack (LIFO) và queue (FIFO)

**Stack** tuân theo **Last In, First Out**: phần tử thêm sau được lấy trước. Phù hợp với hoàn tác (undo), ngăn xếp lời gọi, duyệt sâu với stack tường minh. Với stack cài trên mảng động, push/pop tại cuối thường O(1) khấu hao.

**Queue** tuân theo **First In, First Out**: phần tử thêm trước được lấy trước. Phù hợp với hàng đợi yêu cầu, tác vụ gửi đi, duyệt BFS. Nếu dùng mảng động và xóa phần tử ở đầu, mỗi lần xóa có thể O(n); một **deque** hoặc hàng đợi vòng (circular buffer) cho thao tác thêm cuối/lấy đầu O(1) phù hợp hơn.

~~~python
from collections import deque

# Stack: LIFO
undo_stack = []
undo_stack.append("nhập tiêu đề")
undo_stack.append("đổi màu")
assert undo_stack.pop() == "đổi màu"

# Queue: FIFO
pending_requests = deque()
pending_requests.append("Yêu cầu A")
pending_requests.append("Yêu cầu B")
assert pending_requests.popleft() == "Yêu cầu A"
~~~

**Bất biến** của stack/queue nằm ở *quy tắc phần tử được lấy ra*, không nằm ở kiểu dữ liệu lưu từng đối tượng. Queue không tự sắp yêu cầu theo mức ưu tiên.

### 5.2. Heap và priority queue

Một **min-heap** nhị phân duy trì bất biến: khóa ưu tiên tại **mỗi nút cha ≤ các nút con**. Vì vậy, phần tử nhỏ nhất nằm ở gốc, nhưng **các phần tử còn lại không được sắp tăng dần hoàn toàn**.

Với min-heap nhị phân có n phần tử:

- Xem phần tử nhỏ nhất (peek): **O(1)**.
- Thêm phần tử: **O(log n)**.
- Lấy và xóa phần tử nhỏ nhất: **O(log n)**.
- Tìm một phần tử bất kỳ theo ID/giá trị nếu không có chỉ mục phụ: **O(n)**.

Ví dụ dùng min-heap của Python. Số thứ tự tăng dần được đưa vào khóa để các công việc **cùng mức ưu tiên** được lấy theo thứ tự đến:

~~~python
from heapq import heappush, heappop
from itertools import count

sequence = count()
jobs = []

# Số nhỏ hơn nghĩa là ưu tiên cao hơn.
heappush(jobs, (2, next(sequence), "Kiểm tra A"))
heappush(jobs, (1, next(sequence), "Xử lý sự cố"))
heappush(jobs, (2, next(sequence), "Kiểm tra B"))

assert heappop(jobs)[2] == "Xử lý sự cố"
assert heappop(jobs)[2] == "Kiểm tra A"
assert heappop(jobs)[2] == "Kiểm tra B"
~~~

Không nên kết luận “heap cho phép tìm mọi phần tử trong O(log n)”. Heap chỉ bảo đảm hiệu quả cho **phần tử cực trị** theo khóa ưu tiên. Muốn tra công việc bằng ID và đổi mức ưu tiên nhanh có thể cần thêm một map hoặc heap hỗ trợ cập nhật khóa; khi kết hợp phải xử lý các mục cũ không còn hợp lệ.

### 5.3. Thứ tự sắp xếp khác thứ tự chèn

Ba yêu cầu dưới đây cần được phân biệt:

- **Lịch sử đến**: A, rồi C, rồi B → queue trả A, C, B.
- **Thứ tự chữ cái**: A, B, C → cần duy trì hoặc tạo một thứ tự sắp.
- **Ưu tiên**: B có mức 1, A mức 2, C mức 3 → min-heap trả B, A, C.

Một dictionary có thể giữ thứ tự chèn theo quy ước của ngôn ngữ (ví dụ **dict** trong Python 3.7+), nhưng điều đó **không** có nghĩa là các khóa tự được sắp tăng dần, hay nó cung cấp chức năng ưu tiên như heap.

## 6. Truy cập theo quan hệ: đồ thị và cây

### 6.1. Khi dữ liệu có cạnh nối

Nếu một đối tượng liên quan tới nhiều đối tượng khác, mô hình **đồ thị** thường tự nhiên hơn một danh sách tuyến tính. Đồ thị gồm:

- Tập đỉnh **V**: người dùng, trang web, trạm giao thông, môn học...
- Tập cạnh **E**: quan hệ bạn bè, liên kết trang, tuyến đường, quan hệ tiên quyết...

Cạnh có thể **có hướng** (A dẫn đến B không có nghĩa B dẫn đến A) hoặc **vô hướng** (nối hai chiều). Cạnh còn có thể mang trọng số, ví dụ thời gian di chuyển; khi đó thuật toán chọn đường đi phải tính tới trọng số.

**Danh sách kề** lưu, với mỗi đỉnh u, tập/danh sách các hàng xóm của u:

~~~text
A -> [B, C]
B -> [D]
C -> [D]
D -> []
~~~

Với đồ thị thưa (số cạnh ít so với bình phương số đỉnh), danh sách kề thường tiết kiệm bộ nhớ: **O(V + E)**. Liệt kê hàng xóm u mất O(bậc của u). Nếu hàng xóm được lưu bằng danh sách, kiểm tra cạnh (u, v) tốn O(bậc của u) trong trường hợp xấu nhất; nếu lưu bằng set băm, kiểm tra thành viên thường O(1) kỳ vọng nhưng dùng thêm bộ nhớ.

**Ma trận kề** là bảng V × V, trong đó ô [u][v] biểu thị có cạnh hay không. Kiểm tra trực tiếp một cạnh là **O(1)**, nhưng bộ nhớ **O(V²)**, kể cả khi rất ít cạnh; liệt kê hàng xóm của một đỉnh thường phải quét O(V) ô. Ma trận có thể phù hợp khi đồ thị nhỏ, dày hoặc cần kiểm tra cạnh cực kỳ thường xuyên.

### 6.2. Tìm đường bằng BFS

Với đồ thị **không trọng số**, tìm kiếm theo chiều rộng (BFS) duyệt các đỉnh theo số cạnh tăng dần từ điểm xuất phát. Một BFS dùng queue và tập đỉnh đã thăm có thể tìm **đường đi ngắn nhất tính theo số cạnh**. Với biểu diễn danh sách kề, độ phức tạp là **O(V + E)** thời gian và **O(V)** bộ nhớ bổ sung cho queue, tập đã thăm, bảng truy vết (không tính bộ nhớ chứa đồ thị).

~~~python
from collections import deque

links = {
    "Trang chủ": ["Danh mục", "Tài khoản"],
    "Danh mục": ["Sản phẩm"],
    "Tài khoản": ["Sản phẩm"],
    "Sản phẩm": ["Thanh toán"],
    "Thanh toán": [],
}

def shortest_path(graph, start, goal):
    queue = deque([start])
    parent = {start: None}  # Cũng dùng để đánh dấu đã thăm.

    while queue:
        current = queue.popleft()
        if current == goal:
            path = []
            while current is not None:
                path.append(current)
                current = parent[current]
            return list(reversed(path))

        for neighbor in graph.get(current, []):
            if neighbor not in parent:
                parent[neighbor] = current
                queue.append(neighbor)

    return None

assert shortest_path(
    links, "Trang chủ", "Thanh toán"
) == ["Trang chủ", "Danh mục", "Sản phẩm", "Thanh toán"]
~~~

Đoạn mã không áp dụng cho bài toán **đường đi có tổng trọng số nhỏ nhất** chỉ bằng cách thêm trọng số vào cạnh: BFS tối ưu số cạnh, không tối ưu tổng trọng số. Với trọng số không âm thường xét Dijkstra (hay dùng priority queue/heap); thuật toán cụ thể phụ thuộc điều kiện của bài toán.

### 6.3. Cây là một quan hệ có cấu trúc chặt hơn

**Cây** cũng mô tả quan hệ, thường là quan hệ cha–con, nhưng có những ràng buộc mạnh hơn đồ thị tổng quát: không có chu trình và có một cấu trúc phân cấp. Một cây có n đỉnh liên thông có n − 1 cạnh; giữa hai đỉnh có một đường đi đơn duy nhất. Cây có gốc xác định các khái niệm cha, con, tổ tiên và độ sâu.

Ví dụ thư mục, cây DOM, cây cú pháp hoặc danh mục phân cấp thích hợp với mô hình cây. Quan hệ bạn bè đa chiều hay mạng đường đi có chu trình cần đồ thị tổng quát. Đừng nhầm mọi “cây” với **cây tìm kiếm**: cây phân cấp thông thường không tự bảo đảm tra một khóa trong O(log n).

## 7. Đối chiếu chi phí của những thao tác chính

Bảng dưới đây là định hướng ở mức cấu trúc điển hình; các điều kiện trong cột cuối **là một phần của kết luận độ phức tạp**.

| Cấu trúc | Truy cập/tìm phù hợp | Thêm/xóa nổi bật | Bộ nhớ | Điều kiện hoặc giới hạn |
| --- | --- | --- | --- | --- |
| Mảng/mảng động | Theo chỉ số **O(1)**; tìm giá trị chưa biết vị trí **O(n)** | Thêm cuối **O(1) khấu hao**; chèn/xóa giữa **O(n)** | **O(n)** | Cần dịch phần tử khi đổi vị trí; thêm cuối có lần phải mở rộng |
| Danh sách liên kết | Lấy nút thứ i **O(n)**; truy cập nút đã có tham chiếu **O(1)** | Chèn/xóa tại nút thích hợp **O(1)** | **O(n)**, thêm liên kết | Chi phí O(1) không bao gồm tìm nút |
| Bảng băm/map | Tra khóa **O(1) kỳ vọng** | Thêm/xóa khóa **O(1) kỳ vọng** | **O(n)** | Trường hợp xấu nhất có thể O(n); không có thứ tự khóa sắp |
| Cây tìm kiếm cân bằng | Tra khóa, cận dưới/trên **O(log n)** | Chèn/xóa **O(log n)** | **O(n)** | Chỉ đúng nếu duy trì cân bằng; duyệt k kết quả có thêm chi phí xuất kết quả |
| Stack | Xem/lấy phần tử đỉnh **O(1)** | Push/pop cuối **O(1) khấu hao** nếu dùng mảng động | **O(n)** | LIFO, không hỗ trợ tra ID tùy ý nhanh |
| Queue/deque | Xem/lấy phần tử đầu **O(1)** | Thêm cuối/lấy đầu **O(1)** với deque | **O(n)** | FIFO; không sắp theo ưu tiên |
| Min/max-heap nhị phân | Xem cực trị **O(1)**; tìm tùy ý **O(n)** | Chèn/lấy cực trị **O(log n)** | **O(n)** | Chỉ duy trì quan hệ cha–con theo ưu tiên |
| Đồ thị danh sách kề | Liệt kê hàng xóm **O(bậc đỉnh)** | Duyệt BFS/DFS **O(V + E)** | **O(V + E)** | Chi phí kiểm tra một cạnh tùy kiểu lưu hàng xóm |
| Đồ thị ma trận kề | Kiểm tra một cạnh **O(1)** | Liệt kê hàng xóm **O(V)** | **O(V²)** | Hợp lý hơn khi V vừa phải hoặc đồ thị dày |

Ở đây n là số phần tử, V là số đỉnh, E là số cạnh. Với đồ thị vô hướng, mỗi cạnh thường xuất hiện trong danh sách kề của hai đỉnh; bậc O(V + E) vẫn giữ nguyên. Kết quả Big-O bỏ qua hằng số nhưng **không bỏ qua** đặc tính sử dụng bộ nhớ, độ trễ cấp phát hay tính cục bộ của dữ liệu.

## 8. Kết hợp các kiểu truy cập trong một ứng dụng

Một ứng dụng học tập có thể cần:

- Hiển thị bài học theo thứ tự thiết kế → **mảng** chứa danh sách ID.
- Tìm bài học theo ID → **bảng băm** ánh xạ ID sang nội dung.
- Xử lý yêu cầu chấm bài theo thứ tự đến → **queue**.
- Chọn tác vụ chấm bài cần xử lý gấp nhất → **heap**.
- Kiểm tra liên hệ giữa bài tiên quyết và bài kế tiếp → **đồ thị**.

Sử dụng đồng thời hai chỉ mục không nhất thiết nhân đôi toàn bộ dữ liệu: có thể giữ bản ghi ở một nơi, rồi lưu **ID hoặc tham chiếu** trong các cấu trúc phụ. Tuy vậy, ứng dụng phải bảo đảm chúng đồng bộ.

Ví dụ nhỏ về truy cập **theo vị trí và theo khóa**:

~~~python
class LessonCatalog:
    def __init__(self):
        self.by_id = {}  # ID -> nội dung bài
        self.order = []  # Thứ tự hiển thị lưu bằng ID

    def add(self, lesson_id, title):
        if lesson_id in self.by_id:
            raise ValueError("ID bài học đã tồn tại")
        self.by_id[lesson_id] = title
        self.order.append(lesson_id)

    def get_by_id(self, lesson_id):
        return self.by_id[lesson_id]

    def get_at(self, index):
        lesson_id = self.order[index]
        return lesson_id, self.by_id[lesson_id]


catalog = LessonCatalog()
catalog.add("DS-001", "Mảng")
catalog.add("DS-002", "Danh sách liên kết")

assert catalog.get_by_id("DS-002") == "Danh sách liên kết"
assert catalog.get_at(0) == ("DS-001", "Mảng")
~~~

**Bất biến của ví dụ:**

1. Mỗi ID trong **order** phải xuất hiện đúng một lần.
2. Tập ID trong **order** phải bằng tập khóa trong **by_id**.
3. Mỗi ID ánh xạ tới đúng một bản ghi bài học.

Khi thêm bài, cả hai cấu trúc đều phải được cập nhật. Nếu cần xóa bài theo ID, xóa trong map có chi phí O(1) kỳ vọng, **nhưng tìm và xóa ID trong mảng order vẫn O(n)**. Đây là cái giá của việc duy trì một thứ tự vị trí. Nếu xóa giữa danh sách liên tục ở quy mô lớn, cần đánh giá lại mô hình: có thể dùng cấu trúc liên kết có chỉ mục nút, chiến lược đánh dấu xóa, hoặc một cấu trúc có thứ tự khác, tùy thao tác phải hỗ trợ.

Không nên tạo bản sao riêng của cả bản ghi trong mọi cấu trúc rồi cập nhật rời rạc: một bản sao quên đổi có thể khiến cùng ID hiển thị hai phiên bản khác nhau.

## 9. Chọn cấu trúc bằng tải công việc thực tế

Ví dụ một trang có **100.000 sản phẩm**, mỗi giây nhận nhiều lần tra mã sản phẩm, thỉnh thoảng hiển thị danh sách được sắp theo giá.

- Nếu cần **tra cứu mã chính xác** rất thường xuyên, một map theo mã là lựa chọn nền tảng hợp lý: tra trung bình O(1).
- Nếu danh sách theo giá chỉ được mở hiếm khi, có thể **sắp xếp khi cần**: sắp n bản ghi thường O(n log n); tránh chi phí duy trì chỉ mục giá sau mỗi lần cập nhật.
- Nếu có nhiều truy vấn “giá từ a đến b” và giá thay đổi liên tục, cân nhắc **chỉ mục có thứ tự**: cây tìm kiếm cân bằng hoặc cơ chế chỉ mục thích hợp, đổi lấy chi phí cập nhật và bộ nhớ.
- Nếu chỉ cần **10 sản phẩm có giá thấp nhất** trong luồng rất lớn, một **max-heap kích thước k = 10** có thể giữ 10 giá nhỏ nhất đã gặp (đỉnh heap là giá lớn nhất của nhóm đang giữ); quét luồng mất O(n log k) thời gian, O(k) bộ nhớ mà không phải sắp toàn bộ n phần tử.

Không có cấu trúc “nhanh nhất” cho mọi thao tác. Cùng là O(1) hay O(log n), chi phí thực còn phụ thuộc kích thước, cách cài đặt, phân bố khóa, yêu cầu ổn định và đặc tính bộ nhớ.

Một quy trình ra quyết định:

1. **Liệt kê thao tác**: truy cập chỉ số, tìm ID, thêm cuối, xóa giữa, lấy ưu tiên, kiểm tra đường đi...
2. **Xác định thao tác chiếm ưu thế**: thao tác nào xảy ra nhiều nhất hoặc có giới hạn độ trễ chặt nhất?
3. **Đặt điều kiện chính xác**: có cần thứ tự sắp hay chỉ thứ tự đến; dữ liệu có chu trình/trọng số; được phép trùng khóa không?
4. **So sánh cả cập nhật và bộ nhớ**: tra O(1) không miễn phí nếu mỗi lần cập nhật phải đồng bộ nhiều chỉ mục.
5. **Nêu bất biến và kiểm chứng**: mỗi ID có duy nhất một bản ghi; queue giữ FIFO; heap giữ điều kiện ưu tiên cha–con; đồ thị có hướng/vô hướng được lưu nhất quán.

## 10. Các nhầm lẫn thường gặp

**Nhầm 1 — “Có ID số nên dùng chỉ số mảng.”** ID 8.000.000 không có nghĩa dữ liệu phải nằm ở phần tử thứ 8.000.000. Nếu ID thưa, thay đổi hoặc không liên tiếp, map thường là cách tổ chức hợp lý hơn.

**Nhầm 2 — “Danh sách liên kết chèn O(1), nên truy cập/chèn ở vị trí bất kỳ cũng O(1).”** Chỉ đúng khi đã có tham chiếu tới nút cần thao tác; tìm nút thứ i vẫn O(n).

**Nhầm 3 — “Hash map luôn O(1).”** Đó thường là chi phí kỳ vọng/trung bình dưới những giả định nhất định; va chạm và mở rộng bảng vẫn có chi phí. Muốn duyệt khóa đã sắp, map thông thường không tự đáp ứng.

**Nhầm 4 — “Heap là một mảng đã sắp.”** Heap chỉ bảo đảm nút cha không lớn hơn (min-heap) hoặc không nhỏ hơn (max-heap) nút con. Tìm một giá trị bất kỳ trong heap thường O(n).

**Nhầm 5 — “Queue và priority queue giống nhau.”** Queue FIFO phục vụ thứ tự đến; priority queue phục vụ mức ưu tiên. Muốn giữ FIFO khi bằng ưu tiên, cần quy tắc phá hòa rõ ràng như số thứ tự tăng dần.

**Nhầm 6 — “BFS luôn tìm tuyến đường ngắn nhất.”** BFS tối ưu **số cạnh** trong đồ thị không trọng số. Nếu mỗi cạnh có chi phí khác nhau, số cạnh ít nhất chưa chắc là tổng chi phí nhỏ nhất.

**Nhầm 7 — “Một bản ghi chỉ cần một cấu trúc.”** Một hệ thống thường kết hợp map, mảng, queue, heap và graph cho các truy vấn khác nhau. Mọi chỉ mục phụ phải có quy tắc cập nhật đồng bộ.

## 11. Tình huống tự suy luận

**Tình huống A.** Một ứng dụng lưu hàng triệu lần đo cảm biến theo thời gian, chủ yếu ghi thêm cuối và truy xuất phần tử thứ i. **Gợi ý:** mảng động hoặc cấu trúc dạng mảng phân đoạn vì truy cập vị trí O(1), thêm cuối hiệu quả; xem thêm giới hạn bộ nhớ và cơ chế lưu bền nếu dữ liệu không vừa RAM.

**Tình huống B.** Một dịch vụ nhận yêu cầu có mã duy nhất; cần tra rất nhiều theo mã, nhưng cũng phải xử lý theo thứ tự đến. **Gợi ý:** map theo mã kết hợp queue chứa ID. Khi hủy yêu cầu, cần quy tắc bỏ qua ID không còn hợp lệ khi lấy khỏi queue, hoặc thiết kế hỗ trợ xóa khỏi hàng đợi.

**Tình huống C.** Một hệ thống chạy tác vụ, mức ưu tiên thay đổi trong thời gian chờ. **Gợi ý:** heap để lấy cực trị, kết hợp chỉ mục theo ID nếu cần cập nhật. Kiểm tra việc đổi ưu tiên có bảo toàn bất biến heap và bản ghi cũ được xử lý thế nào.

**Tình huống D.** Một mạng liên kết có 50.000 đỉnh nhưng mỗi đỉnh chỉ nối vài đỉnh khác. **Gợi ý:** danh sách kề có bộ nhớ O(V + E) thường thích hợp hơn ma trận kề O(V²); chọn list hay set cho hàng xóm tùy tần suất kiểm tra trực tiếp một cạnh.

**Tình huống E.** Cần duyệt danh mục chuyên đề theo thứ tự cha–con và hỏi “mục X có thuộc nhánh Y không?”. **Gợi ý:** dùng cây nếu đúng là phân cấp không chu trình; xác định rõ nút gốc, quan hệ cha–con và chiến lược tìm tổ tiên. Nếu một mục có thể nằm dưới nhiều cha, hãy xem xét đồ thị có hướng thay vì giả định là cây.

## 12. Tổng kết

Hãy bắt đầu bằng **kiểu câu hỏi**:

- **Vị trí** → mảng giúp truy cập chỉ số trực tiếp; danh sách liên kết có lợi khi đã nắm nút cần chèn/xóa.
- **Khóa** → bảng băm hiệu quả cho tra cứu chính xác trung bình; cây tìm kiếm cân bằng phù hợp khi cần duy trì thứ tự khóa.
- **Thứ tự** → stack cho LIFO, queue cho FIFO, heap cho ưu tiên, cấu trúc đã sắp cho các truy vấn theo khoảng.
- **Quan hệ** → đồ thị biểu diễn mạng liên kết; cây là trường hợp có cấu trúc phân cấp chặt chẽ.

Quyết định tốt phải đi kèm **bất biến**, **giả định độ phức tạp** và **phân bố thao tác thực tế**. Khi bài toán cần nhiều kiểu truy cập, hãy kết hợp các cấu trúc một cách có chủ đích và xác định rõ cách đồng bộ chúng.
