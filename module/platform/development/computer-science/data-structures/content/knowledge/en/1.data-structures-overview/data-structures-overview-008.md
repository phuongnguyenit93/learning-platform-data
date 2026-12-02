# Đánh đổi giữa tốc độ, bộ nhớ và độ phức tạp cài đặt

## 1. Vì sao không có một cấu trúc dữ liệu tốt nhất cho mọi bài toán?

Trong khoa học máy tính, **cấu trúc dữ liệu** quyết định cách lưu trữ, truy cập và thay đổi dữ liệu. Một lựa chọn giúp truy vấn nhanh có thể phải dùng thêm bộ nhớ; một cách tổ chức tiết kiệm bộ nhớ có thể khiến việc cập nhật chậm hơn; một cấu trúc có độ phức tạp tiệm cận hấp dẫn lại có thể khó cài đặt và bảo trì.

Ví dụ, cùng một tập phần tử:

- **Mảng** cho phép đọc phần tử theo chỉ số nhanh, nhưng chèn vào giữa thường phải dời nhiều phần tử.
- **Danh sách liên kết** có thể thêm hoặc xóa một nút trong thời gian hằng số *khi đã biết nút/vị trí liên kết phù hợp*, nhưng phải đi tuần tự để tìm phần tử.
- **Bảng băm** giúp tra cứu khóa rất nhanh trong điều kiện thông thường, đổi lại cần vùng lưu trữ dư, hàm băm và cơ chế xử lý va chạm.
- **Cây tìm kiếm cân bằng** duy trì thứ tự các khóa, hỗ trợ truy vấn khoảng và các thao tác ở mức `O(log n)`, nhưng có cấu trúc và quy tắc cập nhật phức tạp hơn.

Mục tiêu của bài này là biết **đánh giá ba chi phí cùng lúc**: thời gian thực thi, bộ nhớ và công sức cài đặt/duy trì. Cách nhìn đó áp dụng xuyên suốt mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị.

## 2. Ba trục đánh đổi

### 2.1. Tốc độ: thao tác nào cần nhanh?

Không nên hỏi chung chung “cấu trúc nào nhanh hơn?”. Hãy xác định **thao tác chính** và **mẫu sử dụng**:

| Câu hỏi | Tác động đến lựa chọn |
| --- | --- |
| Đọc theo vị trí hay tìm theo khóa? | Mảng phù hợp đọc bằng chỉ số; bảng băm phù hợp tra cứu khóa. |
| Đọc nhiều hay thêm/xóa nhiều? | Mảng có lợi khi duyệt, đọc; cấu trúc khác có thể phù hợp cập nhật thường xuyên. |
| Có cần giữ thứ tự, lấy nhỏ nhất/lớn nhất? | Cây có thứ tự hoặc heap có thể đáp ứng tốt hơn bảng băm. |
| Cần lấy theo thứ tự vào hay thứ tự ưu tiên? | Queue xử lý FIFO; heap xử lý ưu tiên. |
| Dữ liệu tăng đến cỡ nào? | Chi phí `O(n)` ở dữ liệu nhỏ có thể chấp nhận được, nhưng tăng mạnh khi `n` lớn. |

Ký hiệu thường gặp:

- `O(1)`: số bước bị chặn bởi một hằng số theo kích thước dữ liệu, chẳng hạn đọc `a[i]` trong mảng.
- `O(log n)`: số bước tăng chậm khi dữ liệu tăng, chẳng hạn thao tác trên cây tìm kiếm **được cân bằng**.
- `O(n)`: công việc tăng tuyến tính, chẳng hạn tìm phần tử trong danh sách chưa có chỉ mục.
- `O(n²)`: chi phí có thể tăng theo bình phương kích thước dữ liệu, chẳng hạn xét mọi cặp đỉnh.

**Big-O là mô hình tăng trưởng**, không phải thời gian đo bằng mili giây. Hai thao tác cùng `O(n)` vẫn có tốc độ thực tế khác nhau vì chi phí cấp phát, nhảy con trỏ, tính cục bộ bộ nhớ, ngôn ngữ lập trình và phần cứng. Ngoài ra cần phân biệt **trường hợp xấu nhất**, **trung bình/kỳ vọng** và **chi phí trung bình dồn (amortized)**.

### 2.2. Bộ nhớ: không chỉ là dữ liệu gốc

Chi phí bộ nhớ gồm phần tử được lưu và **phần phụ trợ**:

- Mảng động có thể dành sẵn sức chứa để lần thêm sau không phải cấp phát lại.
- Danh sách liên kết cần thêm con trỏ/liên kết cho từng nút, thường kéo theo chi phí cấp phát từng đối tượng.
- Bảng băm thường cần các ô trống để giữ hiệu năng khi va chạm và mở rộng bảng.
- Cây cần liên kết giữa các nút và đôi khi có metadata để duy trì cân bằng.
- Thuật toán trên đồ thị có thể cần tập `visited`, hàng đợi hoặc stack bên cạnh biểu diễn đồ thị.

Phân biệt **bộ nhớ lưu cấu trúc** với **bộ nhớ tạm khi thao tác**. Ví dụ, một phép duyệt BFS dùng queue và tập đã thăm, dù đồ thị đã được lưu sẵn. Khi đánh giá hệ thống có giới hạn RAM, cần xét cả **mức dùng bộ nhớ đỉnh (peak memory)** trong lúc mở rộng, sao chép hoặc xây dựng chỉ mục.

### 2.3. Độ phức tạp cài đặt: chi phí kỹ thuật cũng quan trọng

Đây không phải một hạng `O(...)` đo được bằng một công thức duy nhất. Đánh giá dựa trên:

1. **Bất biến (invariant):** sau mỗi thao tác phải luôn đúng điều gì? Ví dụ, phần tử ở đỉnh min-heap không lớn hơn các con; thứ tự FIFO phải được bảo toàn trong queue.
2. **Số trường hợp biên:** cấu trúc rỗng, một phần tử, trùng khóa, xóa nút đầu/cuối, tăng sức chứa, va chạm băm, đồ thị có chu trình.
3. **Khả năng kiểm thử và sửa lỗi:** cấu trúc có nhiều trạng thái trung gian hoặc nhiều con trỏ thường khó kiểm chứng hơn.
4. **Thư viện sẵn có và kỹ năng nhóm:** một cấu trúc chuẩn đã được kiểm thử thường giảm rủi ro hơn việc tự viết cấu trúc phức tạp từ đầu.

Ví dụ, tự triển khai cây AVL hoặc red-black tree có thể cung cấp bảo đảm thời gian tốt, nhưng phải xử lý xoay cây và cập nhật metadata sau mỗi thay đổi. Nếu yêu cầu chỉ là tra cứu khóa và không cần thứ tự, dùng bảng băm chuẩn thường đơn giản hơn.

## 3. Bảng so sánh theo thao tác

Giả sử `n` là số phần tử; các con số dưới đây mô tả những cách cài đặt điển hình, không phải cam kết tuyệt đối cho mọi thư viện.

| Cấu trúc | Truy cập/tìm kiếm | Thêm/xóa đặc trưng | Bộ nhớ | Độ khó đáng chú ý |
| --- | --- | --- | --- | --- |
| **Mảng động** | Theo chỉ số `O(1)`; tìm theo giá trị `O(n)` | Thêm cuối `O(1)` amortized; chèn/xóa giữa `O(n)` | `O(n)`, có thể dư sức chứa | Quản lý sức chứa, dời phần tử |
| **Danh sách liên kết** | Theo vị trí/tìm giá trị `O(n)` | `O(1)` khi đã có các liên kết cần thiết; tìm vị trí vẫn `O(n)` | `O(n)` kèm con trỏ/nút | Duy trì liên kết đúng khi thêm/xóa |
| **Stack** | Chỉ xem đỉnh `O(1)` | `push`/`pop` `O(1)` amortized với mảng động | `O(n)` | Thấp khi dùng thư viện |
| **Queue** | Xem đầu `O(1)` | `enqueue`/`dequeue` `O(1)` với deque/queue vòng phù hợp | `O(n)` | Quản lý đầu/cuối nếu tự cài |
| **Bảng băm** | Tra khóa kỳ vọng `O(1)`; xấu nhất `O(n)` | Thêm/xóa kỳ vọng `O(1)`; có lần resize `O(n)` | `O(n)` cùng dung lượng dự phòng | Băm, va chạm, mở rộng bảng |
| **Cây tìm kiếm cân bằng** | Theo khóa `O(log n)` | Thêm/xóa `O(log n)` | `O(n)` cùng con trỏ/metadata | Tái cân bằng, giữ bất biến thứ tự |
| **Binary heap** | Xem min/max `O(1)`; tìm phần tử bất kỳ `O(n)` | Thêm/lấy cực trị `O(log n)` | `O(n)`, thường lưu bằng mảng | Duy trì bất biến heap |

**Lưu ý về các giả định:**

- Với danh sách liên kết đơn, xóa một nút thường cần biết **nút đứng trước**; nếu chỉ biết giá trị cần xóa thì vẫn phải tìm `O(n)`. Với danh sách liên kết đôi, xóa nút đã có tham chiếu thường `O(1)`.
- Stack và queue là **kiểu dữ liệu trừu tượng** (quy tắc truy cập), có thể cài bằng mảng hoặc danh sách liên kết. Thao tác xóa đầu trên mảng động thông thường có thể tốn `O(n)`; một `deque` hoặc queue vòng khắc phục điều đó.
- Bảng băm phụ thuộc phân bố hash, hệ số tải và cách xử lý va chạm; `O(1)` là kết quả kỳ vọng/thông thường, **không phải giới hạn xấu nhất**.
- Cây tìm kiếm nhị phân **không cân bằng** có thể suy biến thành chuỗi và mất `O(n)` cho tìm kiếm, chèn, xóa.
- `O(1)` amortized khi thêm cuối mảng động có nghĩa là **trung bình trên một chuỗi thao tác**; riêng lần phải cấp phát lại và sao chép có thể tốn `O(n)`.

Đồ thị không có một chi phí cố định: phải chọn **cách biểu diễn** theo mật độ cạnh và loại truy vấn.

| Biểu diễn đồ thị có `V` đỉnh, `E` cạnh | Bộ nhớ | Kiểm tra cạnh `u → v` | Duyệt các đỉnh kề `u` |
| --- | --- | --- | --- |
| **Danh sách kề** | `O(V + E)` | `O(deg(u))` nếu danh sách kề là list chưa có chỉ mục | `O(deg(u))` |
| **Ma trận kề** | `O(V²)` | `O(1)` | `O(V)` vì phải quét hàng |

Nếu dùng tập băm cho mỗi danh sách kề, kiểm tra cạnh có thể đạt kỳ vọng `O(1)`, đổi lại tốn thêm bộ nhớ. Với đồ thị vô hướng, mỗi cạnh thường xuất hiện ở **hai** danh sách kề; độ phức tạp tổng thể vẫn là `O(V + E)`.

## 4. Ví dụ: lựa chọn thay đổi theo bài toán

### Tình huống A — Danh sách ID cần truy cập bằng vị trí

Một ứng dụng hiển thị danh sách bản ghi theo chỉ số và hiếm khi chèn vào giữa. Mảng động có lợi nhờ đọc chỉ số `O(1)`, duyệt tuần tự và vùng lưu trữ tương đối liên tục. Dùng danh sách liên kết chỉ để tiết kiệm thời gian chèn/xóa có thể làm mọi lần đọc theo chỉ số thành `O(n)` và tăng chi phí con trỏ.

Nếu cần kiểm tra ID đã tồn tại hàng nghìn lần, có thể bổ sung `set` hoặc `dict` làm **chỉ mục tra cứu**. Khi đó đọc theo chỉ số vẫn thực hiện trên mảng, còn tìm theo khóa dựa vào bảng băm. Đổi lại là bộ nhớ thêm và nghĩa vụ đồng bộ hai cấu trúc mỗi khi dữ liệu thay đổi.

```python
ids = [103, 207, 301, 450]   # Thứ tự hiển thị
id_set = set(ids)             # Chỉ mục kiểm tra tồn tại

print(ids[2])                 # 301: truy cập theo vị trí O(1)
print(301 in id_set)          # True: tra cứu trung bình O(1)

# Khi thêm/xóa ID, phải cập nhật cả ids và id_set.
```

**Đánh đổi:** tăng bộ nhớ và công đồng bộ để tối ưu đồng thời hai kiểu truy cập. Nếu dữ liệu rất nhỏ hoặc ít tìm kiếm, một mảng duy nhất có thể là lựa chọn dễ bảo trì hơn.

### Tình huống B — Xử lý công việc theo thứ tự nhận hoặc độ ưu tiên

Nếu các công việc phải được xử lý **đúng thứ tự đến**, dùng queue FIFO. Nếu công việc có mức ưu tiên và phải chọn công việc ưu tiên cao nhất trước, dùng priority queue thường được cài bằng heap.

```python
from collections import deque
from heapq import heappush, heappop
from itertools import count

# FIFO: phần tử tới trước được lấy trước.
fifo = deque()
fifo.append(("A", 5))
fifo.append(("B", 1))
print(fifo.popleft())          # ('A', 5)

# Priority queue: số càng nhỏ thì ưu tiên càng cao.
# serial giúp giữ thứ tự đến khi hai công việc đồng mức ưu tiên.
serial = count()
priority_queue = []
heappush(priority_queue, (5, next(serial), "A"))
heappush(priority_queue, (1, next(serial), "B"))
print(heappop(priority_queue)[2])   # B
```

| Tiêu chí | Queue FIFO | Heap ưu tiên |
| --- | --- | --- |
| Thao tác lấy công việc tiếp theo | `O(1)` | `O(log n)` |
| Quy tắc chọn | Đến trước, xử lý trước | Theo độ ưu tiên |
| Chi phí triển khai | Đơn giản hơn | Cần quản lý khóa ưu tiên, trường hợp bằng nhau |

**Đánh đổi:** heap tốn thêm công ở mỗi lần thêm/lấy để thỏa yêu cầu ưu tiên; queue nhanh và đơn giản nếu không cần ưu tiên. Nếu hàng đợi có giới hạn dung lượng hoặc nhiều tiến trình truy cập đồng thời, còn phải tính đến kiểm soát quá tải và đồng bộ hóa ngoài chi phí cấu trúc cơ bản.

### Tình huống C — Biểu diễn đồ thị thưa và đồ thị dày

Giả sử đồ thị có `V = 1.000` đỉnh và `E = 3.000` cạnh có hướng. Ma trận kề chứa `V² = 1.000.000` ô, bất kể có bao nhiêu cạnh; danh sách kề lưu khoảng `1.000` đầu danh sách và `3.000` mục kề (chưa tính chi phí đối tượng và triển khai cụ thể). Vì thế, **đồ thị thưa** thường phù hợp danh sách kề.

Trong bài toán duyệt BFS hoặc DFS, biểu diễn danh sách kề cho thời gian `O(V + E)` khi duyệt toàn bộ đồ thị. Nếu dùng ma trận kề và quét cả hàng để tìm hàng xóm, chi phí có thể là `O(V²)`. Ngược lại, nếu ứng dụng liên tục hỏi “có cạnh `u → v` hay không?” trên đồ thị dày và đủ RAM, ma trận kề cho tra cứu trực tiếp `O(1)`.

Ví dụ BFS với danh sách kề và queue:

```python
from collections import deque

graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}

def bfs(start, adjacency):
    visited = {start}
    queue = deque([start])
    order = []

    while queue:
        node = queue.popleft()
        order.append(node)
        for neighbor in adjacency[node]:
            if neighbor not in visited:
                visited.add(neighbor)  # Đánh dấu khi đưa vào queue
                queue.append(neighbor)
    return order

print(bfs("A", graph))        # ['A', 'B', 'C', 'D']
```

Trong ví dụ này, `visited` và `queue` chiếm thêm tối đa `O(V)` bộ nhớ phụ; tổng thời gian `O(V + E)` tính theo các đỉnh và cạnh được duyệt. Cần tính cả bộ nhớ của đồ thị gốc nếu đánh giá tổng RAM của ứng dụng.

## 5. Đánh giá bằng tổng chi phí của một chuỗi thao tác

Không nên quyết định chỉ từ một thao tác riêng lẻ. Giả sử một hệ thống có:

- `n` phần tử;
- `q` lần truy vấn xem một khóa có tồn tại hay không;
- `u` lần chèn/xóa;
- yêu cầu giữ các khóa luôn được sắp xếp.

Một vài phương án có tổng chi phí thời gian *xấp xỉ ở mức tiệm cận* như sau:

| Phương án | Truy vấn tồn tại | Cập nhật | Giữ thứ tự |
| --- | --- | --- | --- |
| Mảng chưa sắp xếp | Mỗi lần `O(n)` | Thêm cuối `O(1)` amortized; xóa theo giá trị có thể `O(n)` | Không tự duy trì |
| Mảng luôn sắp xếp | Tìm nhị phân `O(log n)` | Chèn/xóa `O(n)` vì dời phần tử | Có |
| Bảng băm | Kỳ vọng `O(1)` | Kỳ vọng `O(1)` | Không cung cấp duyệt theo khóa đã sắp xếp |
| Cây tìm kiếm cân bằng | `O(log n)` | `O(log n)` | Có |

Nếu **không cần giữ thứ tự** và tra khóa là thao tác chính, bảng băm là ứng viên mạnh. Nếu **cần luôn giữ thứ tự** mà cập nhật liên tục, cây cân bằng thường hợp lý. Nếu dữ liệu được nạp một lần rồi truy vấn nhiều, mảng sắp xếp có thể đủ tốt vì tìm nhị phân nhanh, cài đặt đơn giản và lưu trữ gọn. Quyết định cuối cùng còn phụ thuộc chi phí xây dựng ban đầu, bộ nhớ, dữ liệu thực tế và yêu cầu độ trễ.

Không nên lấy `q × O(log n)` hoặc `u × O(n)` làm một con số thời gian chính xác: đây chỉ là cách nhận biết xu hướng tăng trưởng. Để kiểm tra ở môi trường thực, hãy đo với **kích thước dữ liệu, phân bố khóa và tỷ lệ đọc/ghi đại diện cho hệ thống**.

## 6. Một quy trình lựa chọn có thể áp dụng lại

1. **Chốt yêu cầu đúng đắn:** cần giữ thứ tự, cho phép trùng khóa, xử lý FIFO/LIFO/ưu tiên, hay biểu diễn quan hệ giữa các đỉnh? Đây là điều kiện để loại phương án không đáp ứng yêu cầu.
2. **Xác định tần suất thao tác:** liệt kê tỷ lệ đọc theo chỉ số, tra khóa, duyệt, chèn/xóa, tìm cực trị hoặc duyệt cạnh. Tối ưu cho thao tác chủ đạo thay vì chỉ nhìn một độ phức tạp đẹp.
3. **Ước lượng quy mô và RAM:** xem số phần tử/đỉnh/cạnh, độ thưa/dày, dung lượng dư, con trỏ, chỉ mục và bộ nhớ tạm lúc thao tác.
4. **So sánh bảo đảm hiệu năng:** phân biệt trung bình, xấu nhất và amortized. Với yêu cầu độ trễ nghiêm ngặt, không nên chỉ dựa vào trường hợp trung bình.
5. **Ưu tiên cài đặt tin cậy:** sử dụng cấu trúc có sẵn trong thư viện khi đáp ứng yêu cầu; ghi rõ bất biến và các trường hợp biên nếu phải tự triển khai.
6. **Đo lại bằng dữ liệu thật:** dùng bài đo mô phỏng tải và kiểm thử tính đúng. Nếu truy vấn, phân bố dữ liệu hay dung lượng thay đổi, đánh giá lại lựa chọn.

Có thể dùng bảng chấm ngắn trước khi triển khai:

| Tiêu chí | Câu hỏi kiểm tra |
| --- | --- |
| Đúng chức năng | Cấu trúc có hỗ trợ quy tắc truy cập/thứ tự bắt buộc không? |
| Tốc độ | Thao tác thường gặp và trường hợp xấu nhất có đạt yêu cầu không? |
| Bộ nhớ | Tổng dữ liệu, chỉ mục, vùng dư và bộ nhớ tạm có nằm trong giới hạn không? |
| Cài đặt | Nhóm có thể duy trì bất biến và kiểm thử các trường hợp biên không? |
| Khả năng thay đổi | Khi khối lượng hoặc kiểu truy vấn thay đổi, có thể thay thế/mở rộng dễ dàng không? |

## 7. Sai lầm thường gặp

- **Nhầm Big-O nhỏ hơn với luôn nhanh hơn:** mảng tuần tự có thể chạy tốt nhờ tính cục bộ bộ nhớ, ngay cả khi một phương án khác có lợi thế tiệm cận trong thao tác cụ thể.
- **Quên chi phí tìm vị trí:** nói “xóa trong linked list là `O(1)`” mà không tính thời gian tìm nút hoặc nút đứng trước.
- **Cho rằng hash table luôn `O(1)`:** va chạm, resize và tình huống xấu nhất vẫn có chi phí.
- **Nhầm heap với cấu trúc tìm kiếm tổng quát:** heap lấy phần tử cực trị hiệu quả, nhưng không hỗ trợ tìm giá trị tùy ý nhanh như bảng băm.
- **Không tính bộ nhớ phụ và chi phí đồng bộ chỉ mục:** thêm `set`, `dict` hoặc cache tạo ra trạng thái cần cập nhật nhất quán.
- **Tự cài cấu trúc khó khi thư viện chuẩn đã đáp ứng:** tăng số lỗi tiềm ẩn mà chưa chắc mang lại lợi ích thực tế.

## 8. Tự kiểm tra

1. Một hệ thống cần đọc phần tử theo chỉ số hàng triệu lần, nhưng hiếm khi chèn vào giữa. Mảng động hay danh sách liên kết phù hợp hơn? Giải thích bằng thao tác chủ đạo và bộ nhớ.
2. Có một tập khóa thay đổi thường xuyên, cần kiểm tra tồn tại nhanh nhưng không cần thứ tự. Vì sao bảng băm thường hợp lý? Khi nào bảo đảm xấu nhất khiến bạn cần cân nhắc cách khác?
3. Một lịch xử lý phải luôn lấy công việc có độ ưu tiên cao nhất. Queue FIFO có đáp ứng yêu cầu không? Heap đánh đổi điều gì để làm được việc này?
4. Đồ thị có rất nhiều đỉnh nhưng rất ít cạnh. Hãy so sánh bộ nhớ `O(V + E)` với `O(V²)`, đồng thời nêu tình huống ma trận kề vẫn có lợi.
5. Vì sao không thể kết luận một cấu trúc là “tốt nhất” chỉ nhờ bảng Big-O mà chưa biết tần suất thao tác, giới hạn RAM và yêu cầu bảo trì?

**Điểm cần nhớ:** chọn cấu trúc dữ liệu là chọn **tập hợp đánh đổi phù hợp với bài toán**. Hãy bắt đầu từ hành vi cần bảo đảm, tính chi phí theo những thao tác diễn ra thường xuyên nhất, xét đủ RAM và công sức giữ bất biến, rồi đo lại với tải thực tế.
