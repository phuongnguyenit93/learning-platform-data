# Chọn cấu trúc theo thao tác chủ đạo, dữ liệu và giới hạn tài nguyên

Một ứng dụng quản lý bài nộp có hàng triệu bản ghi. Nó cần kiểm tra mã bài nộp đã tồn tại chưa, nhận bài mới theo thứ tự đến, tìm một số bài có mức ưu tiên cao nhất và thỉnh thoảng xuất danh sách theo thời gian. Có nên lưu tất cả trong một mảng? Một bảng băm? Một hàng đợi? Hay một cây có thứ tự?

Không có cấu trúc dữ liệu nào tốt nhất cho **mọi thao tác, mọi kiểu dữ liệu và mọi môi trường**. Mảng truy cập vị trí rất nhanh nhưng chèn ở đầu thường tốn công dời phần tử. Bảng băm tra cứu theo khóa hiệu quả trong trường hợp thông thường nhưng không tự sắp xếp theo khóa. Heap lấy phần tử ưu tiên nhất nhanh nhưng không phù hợp để tìm một khóa bất kỳ. Cấu trúc có thứ tự hỗ trợ truy vấn phạm vi nhưng cần thêm chi phí duy trì thứ tự.

Vì vậy, chọn cấu trúc dữ liệu là một bài toán **thiết kế theo khối lượng công việc** (*workload-driven design*): xác định thao tác nào xảy ra nhiều, dữ liệu lớn và thay đổi ra sao, giới hạn CPU/RAM/I/O là gì, rồi đánh đổi dựa trên bằng chứng.

Bài học thuộc chương **Cấu trúc dữ liệu** của nền tảng khoa học máy tính, kết nối tư duy tính toán, thuật toán, độ phức tạp và biểu diễn thông tin với hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Liệt kê những thao tác cần tối ưu: truy cập theo vị trí, tra khóa, duyệt, chèn/xóa, lấy phần tử ưu tiên, truy vấn phạm vi, nối dữ liệu và kiểm tra tồn tại.
2. Phân biệt **kiểu dữ liệu trừu tượng (ADT)** với **cách hiện thực cấu trúc dữ liệu**.
3. So sánh mảng động, danh sách liên kết, stack, queue/deque, bảng băm, cây cân bằng, heap, trie và biểu diễn đồ thị theo thời gian và bộ nhớ.
4. Diễn giải đúng **xấu nhất, trung bình/kỳ vọng, khấu hao**, cùng các giả định đằng sau O(1) và O(log n).
5. Chọn cấu trúc cho một workload cụ thể mà không lẫn **thứ tự chèn**, **thứ tự khóa**, **thứ tự ưu tiên** và **thứ tự thời gian**.
6. Đánh giá nhu cầu đồng thời, tính duy nhất, thay đổi dữ liệu, chi phí xây chỉ mục và ràng buộc giới hạn tài nguyên.
7. Thực hành với Python để kết hợp `dict`, `set`, `deque` và `heapq`, đồng thời kiểm tra tính đúng và các trường hợp biên.

## 1. Đầu tiên phải hỏi: hệ thống làm thao tác gì nhiều nhất?

Giả sử cần quản lý n bản ghi bài nộp. Một yêu cầu “lưu trữ bài nộp hiệu quả” là **chưa đủ thông tin**. Hãy mô tả khối lượng công việc:

| Thao tác | Ví dụ | Câu hỏi khi thiết kế |
| --- | --- | --- |
| Tra cứu theo khóa | Tìm bài theo `submission_id` | Khóa có duy nhất không? Có bao nhiêu lần tra cứu? |
| Kiểm tra tồn tại | Phát hiện mã đã nộp | Có cần trả đối tượng hay chỉ Có/Không? |
| Thêm phần tử | Nhận bài mới liên tục | Thêm cuối hay thêm vào vị trí bất kỳ? |
| Xóa/cập nhật | Hủy hoặc sửa trạng thái bài | Có biết sẵn khóa, chỉ số hay tham chiếu tới nút không? |
| Duyệt tuần tự | Xuất toàn bộ bài trong lô | Có cần giữ thứ tự nào? |
| Truy vấn phạm vi | Bài nộp trong một khoảng thời gian | Có cần thứ tự theo thời gian không? |
| Ưu tiên | Lấy bài có điểm ưu tiên cao nhất | Có cập nhật ưu tiên thường xuyên không? |
| Lấy phần tử cũ nhất | Xử lý theo thứ tự nhận | Cần FIFO hay ưu tiên? |
| Nhóm/phân loại | Đếm bài theo trạng thái | Có thể tích lũy số đếm thay vì lưu danh sách? |

**Thao tác chủ đạo** là thao tác xuất hiện thường xuyên, tốn chi phí hoặc đặc biệt quan trọng với trải nghiệm người dùng. “Chủ đạo” không nhất thiết là thao tác có số lần lớn nhất: một thao tác hiếm nhưng phải hoàn thành trong 10 ms có thể chi phối thiết kế.

### 1.1. Viết workload dưới dạng có thể phân tích

Ví dụ giả định cho một dịch vụ:

- 70% yêu cầu: tra cứu theo mã bài nộp.
- 20%: thêm bài mới.
- 8%: cập nhật trạng thái theo mã.
- 2%: liệt kê theo thời gian tạo.
- Quy mô: tối đa vài triệu bản ghi; dữ liệu có thể tăng trong ngày.
- Yêu cầu: kiểm tra trùng mã trước khi xử lý, không đánh mất thứ tự phục vụ khi cần FIFO.
- Ràng buộc: bộ nhớ có giới hạn; tiến trình cần khởi động lại an toàn.

Những tỷ lệ và quy mô này chỉ là **giả định minh họa**, không phải số đo của hệ thống thật. Chúng giúp chuyển từ câu hỏi “cấu trúc nào nhanh?” sang “**nhanh cho thao tác nào, trên dữ liệu nào, với chi phí bộ nhớ bao nhiêu?**”.

### 1.2. Phân biệt đặc tả chức năng với tối ưu hóa

Trước khi đo tốc độ, phải biết kết quả **đúng** là gì:

- “Lấy bài đầu tiên” nghĩa là **bài đến sớm nhất**, hay **bài có ưu tiên cao nhất**?
- Nếu hai bản ghi cùng mã, **bản đầu được giữ**, **bản cuối ghi đè**, hay **báo lỗi**?
- Nếu hai bài có cùng ưu tiên, thứ tự phá hòa là gì?
- Khi bản ghi bị hủy, nó có còn trong hàng chờ xử lý không?
- Một bản ghi có thể được hai worker lấy đồng thời không?

**Cấu trúc dữ liệu chỉ giúp hiện thực các quy tắc đã chọn**; nó không tự quyết định quy tắc nghiệp vụ.

## 2. ADT và cấu trúc hiện thực là hai mức khác nhau

**Kiểu dữ liệu trừu tượng** (*abstract data type — ADT*) xác định **những phép toán và ý nghĩa của chúng**, không áp đặt cách lưu bộ nhớ.

Ví dụ:

- **Stack**: `push`, `pop`, `peek`; phần tử vào sau ra trước (**LIFO**).
- **Queue**: `enqueue`, `dequeue`; phần tử vào trước ra trước (**FIFO**).
- **Map**: `put(key,value)`, `get(key)`, `delete(key)`.
- **Set**: thêm, xóa, kiểm tra một phần tử có thuộc tập hay không.
- **Priority queue**: thêm phần tử có ưu tiên và lấy phần tử ưu tiên nhất.

Một **queue** có thể hiện thực bằng danh sách liên kết, mảng vòng hoặc `deque`. Một **map** có thể hiện thực bằng bảng băm hoặc cây cân bằng. Chúng có **giao diện logic tương tự** nhưng đặc tính tài nguyên khác.

| Cần bảo đảm gì? | ADT phù hợp | Những hiện thực có thể cân nhắc |
| --- | --- | --- |
| Vào sau, lấy ra trước | Stack | Mảng động, danh sách liên kết |
| Vào trước, lấy ra trước | Queue | Deque, mảng vòng, linked list |
| Tra theo khóa | Map | Hash table, cây tìm kiếm cân bằng |
| Không trùng phần tử | Set | Hash set, ordered tree set |
| Luôn lấy ưu tiên cao nhất | Priority queue | Binary heap, cấu trúc heap khác |

**Quy tắc chọn:** bắt đầu từ **ngữ nghĩa của ADT**, sau đó chọn **cách hiện thực** đáp ứng tần suất thao tác và giới hạn tài nguyên.

## 3. Chọn thước đo và mô hình chi phí trước khi so sánh

Ký hiệu:

- \(n\): số phần tử đang lưu.
- \(k\): số phần tử cần trả trong một kết quả.
- \(V\), \(E\): số đỉnh và cạnh của đồ thị.
- \(L\): độ dài khóa chuỗi hoặc tiền tố.

Các độ phức tạp trong bài thường tính theo **mô hình RAM trừu tượng**, giả định thao tác trên khóa có kích thước giới hạn và phép đọc/ghi một ô nhớ có chi phí hằng số.

### 3.1. Đừng nhầm ba loại bảo đảm

**Trường hợp xấu nhất**: chặn cho mọi đầu vào hợp lệ thuộc phạm vi được xét.

**Trung bình hoặc kỳ vọng**: kết luận phụ thuộc phân phối dữ liệu, hàm băm hoặc giả định ngẫu nhiên; cần nói rõ.

**Khấu hao**: phân bổ chi phí của những thao tác hiếm nhưng đắt trên một **chuỗi thao tác**. Chẳng hạn mảng động có thể phải sao chép n phần tử khi tăng dung lượng; tuy vậy `append` thường có **O(1) khấu hao** nếu chiến lược tăng sức chứa theo cấp số nhân.

| Phát biểu | Cách hiểu đúng |
| --- | --- |
| Tra bảng băm O(1) trung bình/kỳ vọng | Nhanh theo mô hình băm và giả định phù hợp; không phải chặn xấu nhất cho mọi khóa |
| Thêm cuối mảng động O(1) khấu hao | Có thể có một lần thêm đòi O(n) khi phải mở rộng vùng nhớ |
| Tra cây cân bằng O(log n) xấu nhất | Yêu cầu cây duy trì bất biến cân bằng và chi phí so sánh khóa được tính hợp lý |
| Tìm phần tử bất kỳ trong heap O(n) | Heap chỉ bảo đảm quan hệ cha–con theo độ ưu tiên, không sắp xếp toàn bộ phần tử |

### 3.2. Thời gian không phải tài nguyên duy nhất

Ngoài số phép toán, hãy xét:

- **RAM**: dữ liệu, chỉ mục, con trỏ, đối tượng trung gian và bộ nhớ đệm.
- **Bộ nhớ phụ**: cấu trúc bổ sung ngoài dữ liệu đầu vào/đầu ra.
- **Độ trễ p95/p99**: có thao tác hiếm nào khiến hệ thống đứng lâu không?
- **I/O đĩa**: số lần đọc/ghi trang lưu trữ.
- **Mạng**: số yêu cầu, byte truyền, lượt khứ hồi.
- **Chi phí cập nhật chỉ mục** khi dữ liệu thay đổi.
- **Khả năng đồng thời** và tính nhất quán khi nhiều luồng/tiến trình thao tác.

Một thuật toán có cùng Big-O nhưng truy cập bộ nhớ liên tục có thể nhanh hơn trên CPU thật so với thuật toán phải nhảy qua nhiều vùng nhớ. **Đo thực nghiệm có kiểm soát** bổ sung cho phân tích; nó không thay thế chứng minh độ phức tạp.

## 4. Mảng và mảng động: mạnh ở truy cập vị trí, duyệt tuần tự

**Mảng** lưu phần tử theo vị trí, thường cho phép lấy phần tử thứ i bằng chỉ số trong **O(1)** khi có địa chỉ truy cập phù hợp.

**Mảng động** bổ sung khả năng thay đổi số phần tử; khi đầy, nó cấp phát vùng lớn hơn rồi sao chép dữ liệu.

~~~python
scores = [70, 85, 90, 60]

first = scores[0]      # Truy cập theo chỉ số.
scores.append(95)      # Thêm cuối.
scores.insert(1, 75)   # Chèn vào giữa: cần dời phần tử.
removed = scores.pop() # Lấy phần tử cuối.
~~~

Trong Python, `list` là **mảng động chứa tham chiếu** tới đối tượng, không phải linked list và không phải mảng số nguyên nguyên thủy liên tục theo kiểu C.

| Thao tác trên mảng động | Chi phí điển hình | Vì sao |
| --- | --- | --- |
| Đọc/ghi vị trí i hợp lệ | O(1) | Truy cập trực tiếp theo chỉ số |
| Duyệt tất cả n phần tử | O(n) | Phải xét n phần tử |
| Thêm cuối | O(1) khấu hao | Đôi khi cần mở rộng O(n) |
| Xóa cuối | O(1) khấu hao | Có thể có chi phí điều chỉnh dung lượng |
| Chèn/xóa đầu hoặc giữa | O(n) xấu nhất | Dịch chuyển các tham chiếu còn lại |
| Tìm theo giá trị chưa có chỉ mục | O(n) | Quét và so sánh |
| Tìm nhị phân trên mảng đã sắp xếp | O(log n) phép so sánh | Mỗi bước giảm đôi miền tìm |

### 4.1. Vì sao mảng thích hợp cho duyệt?

Các tham chiếu trong Python list được lưu liên tiếp, giúp phần **quét tham chiếu** có tính cục bộ bộ nhớ tốt hơn so với nhiều cấu trúc dựa trên nút rải rác. Tuy nhiên **đối tượng mà tham chiếu trỏ tới** vẫn có thể nằm ở nơi khác.

Không nên nói “mọi phần tử Python list đều nằm liền nhau như các số nguyên của mảng C”. Với dữ liệu số lớn, còn có thể cân nhắc cấu trúc mảng kiểu số nguyên chuyên biệt.

### 4.2. Vì sao truy cập theo chỉ số không giúp chèn nhanh?

Để chèn vào vị trí 0 của danh sách n phần tử, những phần tử cũ thường phải dời sang phải. Chi phí O(n) vẫn tồn tại dù thao tác đọc `scores[0]` chỉ O(1).

Một cấu trúc dữ liệu có thể **rất tốt cho một thao tác và kém cho thao tác khác**. Đó là lý do cần xem **toàn bộ tập thao tác**, không chỉ một chỉ số tốc độ.

## 5. Danh sách liên kết: dễ nối nút, nhưng không tra vị trí nhanh

**Danh sách liên kết** (*linked list*) gồm các nút chứa giá trị và liên kết tới nút tiếp theo, đôi khi có thêm liên kết tới nút trước.

~~~mermaid
flowchart LR
    A["Nút A"] --> B["Nút B"]
    B --> C["Nút C"]
    C --> D["None"]
~~~

Đặc điểm cơ bản:

- Khi **đã có tham chiếu tới nút/vị trí thích hợp**, chèn hoặc xóa bằng điều chỉnh liên kết có thể O(1), với giả định cấu trúc và thông tin con trỏ cần thiết đã có.
- Tìm một phần tử theo giá trị hoặc đi đến **vị trí i** thường O(n) vì phải lần theo các nút.
- Mỗi nút thường cần thêm bộ nhớ cho liên kết và overhead cấp phát.
- Truy cập có thể kém tính cục bộ cache hơn mảng.

### 5.1. Cẩn trọng với câu “linked list chèn O(1)”

Nếu người dùng chỉ đưa **vị trí i** hoặc **một khóa cần tìm**, chương trình có thể phải đi qua O(n) nút **trước khi** chèn. Vì thế tổng thao tác “tìm chỗ rồi chèn” có thể O(n).

Trong danh sách liên kết đơn, xóa một nút thường cần biết **nút trước nó** (trừ những kỹ thuật đặc biệt có điều kiện). Danh sách liên kết đôi tốn thêm con trỏ nhưng hỗ trợ xóa nút đã biết và đi hai chiều thuận tiện hơn.

**Không tự chọn linked list chỉ vì thêm/xóa nhiều**. Cần biết phần tử bị sửa được định vị bằng gì, mức sử dụng bộ nhớ và chi phí truy cập thực tế.

## 6. Stack, queue và deque: thứ tự thao tác là một phần của yêu cầu

**Stack (LIFO)**: phần tử thêm sau được lấy trước. Dùng cho hoàn tác, kiểm tra ngoặc, duyệt sâu DFS và mô phỏng lời gọi hàm.

**Queue (FIFO)**: phần tử thêm trước được lấy trước. Dùng cho hàng chờ xử lý công việc, duyệt rộng BFS và xử lý sự kiện theo thứ tự nhận.

**Deque** (*double-ended queue*): thêm/lấy hiệu quả ở **hai đầu**; tùy cách dùng có thể đóng vai trò stack hoặc queue.

### 6.1. Stack bằng Python list

~~~python
stack = []
stack.append("A")
stack.append("B")
assert stack.pop() == "B"
assert stack.pop() == "A"
~~~

Với list Python, `append` và `pop()` ở **cuối** có chi phí O(1) khấu hao trong mô hình thông thường.

### 6.2. Queue bằng deque

~~~python
from collections import deque

waiting = deque()
waiting.append("task-A")
waiting.append("task-B")
assert waiting.popleft() == "task-A"
assert waiting.popleft() == "task-B"
~~~

Với `collections.deque`, thêm/lấy ở hai đầu có chi phí O(1) theo mô hình thao tác thường dùng. Ngược lại, lấy phần tử đầu bằng `list.pop(0)` trên Python list thường O(n) vì phải dời các tham chiếu.

### 6.3. Queue trong hệ thống nhiều worker

Deque trong bộ nhớ **không tự trở thành hàng đợi công việc bền vững và an toàn phân tán**. Nếu nhiều tiến trình xử lý đồng thời, còn phải giải quyết:

- Worker nào được quyền nhận một công việc?
- Công việc thất bại có được phát lại không?
- Công việc đã lấy nhưng chưa hoàn tất phải xử lý thế nào?
- Cần FIFO toàn cục hay FIFO trong từng nhóm?
- Trạng thái hàng đợi có phải được lưu sau khi tiến trình chết không?

Các yêu cầu này có thể dẫn tới **hàng đợi đồng bộ trong một tiến trình** hoặc **message broker**, thay vì chỉ chọn một container trong RAM.

## 7. Map và set dựa trên bảng băm: tra cứu theo khóa

**Bảng băm** (*hash table*) dùng một hàm băm để tổ chức các phần tử theo khóa, hỗ trợ thao tác tra cứu, thêm hoặc xóa hiệu quả trong những điều kiện thông thường.

Trong Python:

- `dict`: ánh xạ `key → value`.
- `set`: tập các phần tử không trùng, hỗ trợ kiểm tra tồn tại.

~~~python
by_id = {
    "S01": {"status": "NEW"},
    "S02": {"status": "DONE"},
}

assert by_id["S01"]["status"] == "NEW"
by_id["S03"] = {"status": "NEW"}

seen_ids = {"S01", "S02"}
assert "S01" in seen_ids
assert "S99" not in seen_ids
~~~

### 7.1. Vì sao bảng băm phù hợp khi tra cứu nhiều lần?

Nếu có n bản ghi và cần m lần tra cứu theo mã:

- Quét list cho mỗi lần tìm: O(mn) trường hợp xấu nhất nếu không có chỉ mục.
- Xây một dict từ n bản ghi: O(n) kỳ vọng trong mô hình băm phù hợp; mỗi lần tra cứu O(1) kỳ vọng, tổng O(n + m) kỳ vọng.

Đổi lại, dict giữ **cấu trúc băm và tham chiếu**, nên tốn thêm RAM. Nếu chỉ có một lần tra cứu trên vài phần tử, xây chỉ mục có thể **đắt hơn** duyệt thẳng.

### 7.2. Giới hạn của lời hứa O(1)

O(1) **trung bình/kỳ vọng** không phải O(1) **xấu nhất không điều kiện**:

- Nhiều khóa có thể va chạm băm.
- Việc resize bảng có chi phí lớn ở một thời điểm.
- Băm và so sánh khóa dạng chuỗi dài còn phụ thuộc độ dài chuỗi.
- Khóa phải có đặc tính phù hợp với cơ chế băm; trong Python, `list` không dùng được làm khóa dict vì là đối tượng có thể thay đổi và không hashable.

Ví dụ nếu một khóa dài L ký tự, không nên bỏ qua chi phí xử lý khóa khi L tăng mạnh.

### 7.3. Thứ tự chèn không phải thứ tự khóa

`dict` Python hiện đại giữ **thứ tự chèn** theo ngữ nghĩa của ngôn ngữ, nhưng **không sắp xếp tự động theo khóa**. `set` không cung cấp hợp đồng thứ tự lặp như một danh sách đã sắp.

Nếu yêu cầu “trả 100 mã nhỏ nhất theo thứ tự từ điển” hoặc “liệt kê mọi mã trong khoảng A–B”, bảng băm đơn thuần không thay thế được **cấu trúc dữ liệu có thứ tự** hoặc bước sắp xếp.

### 7.4. Có thể ghép dict với queue

Một bản ghi có thể vừa cần tìm theo mã, vừa cần xử lý FIFO:

~~~python
from collections import deque

by_id = {}
arrival_order = deque()

by_id["S01"] = {"priority": 2}
arrival_order.append("S01")

by_id["S02"] = {"priority": 5}
arrival_order.append("S02")

next_id = arrival_order.popleft()
next_record = by_id[next_id]
assert next_id == "S01"
assert next_record["priority"] == 2
~~~

**Một yêu cầu phức hợp có thể cần nhiều cấu trúc phục vụ những thao tác khác nhau.** Điều quan trọng là duy trì tính nhất quán giữa chúng.

## 8. Dữ liệu cần có thứ tự: mảng đã sắp xếp hay cây cân bằng?

Giả sử ngoài tra cứu chính xác, ta cần:

- Tìm khóa gần nhất trước/sau một khóa cho trước.
- Trả toàn bộ đơn hàng trong khoảng thời gian.
- Duyệt theo thứ tự tăng dần.
- Chèn và xóa thường xuyên mà vẫn giữ thứ tự.

### 8.1. Mảng đã sắp xếp

Với mảng đã sắp, **tìm nhị phân** sử dụng O(log n) phép so sánh để xác định vị trí khóa. Nhưng **chèn vào giữa** vẫn O(n) vì phải dời phần tử.

~~~python
from bisect import bisect_left, insort

keys = [10, 20, 40, 50]
position = bisect_left(keys, 30)
assert position == 2

insort(keys, 30)
assert keys == [10, 20, 30, 40, 50]
~~~

`bisect_left` tìm vị trí theo số phép so sánh O(log n), còn `insort` trên list có tổng chi phí O(n) do bước chèn/dời phần tử.

**Phù hợp khi:** nhiều lần đọc theo vị trí hoặc tìm kiếm, ít lần cập nhật, và dữ liệu đủ nhỏ để giữ trong RAM.

### 8.2. Cây tìm kiếm nhị phân cân bằng

Trong cây tìm kiếm nhị phân (**BST**), khóa ở cây con trái nhỏ hơn và khóa ở cây con phải lớn hơn theo một quy tắc so sánh. Nhưng BST **không cân bằng** có thể suy biến thành một chuỗi dài n nút, làm tra cứu O(n).

Những cây như **AVL** hoặc **red–black tree** duy trì điều kiện cân bằng để chiều cao O(log n), nhờ đó tìm/chèn/xóa có thể đạt O(log n) trường hợp xấu nhất theo mô hình so sánh khóa hằng số.

### 8.3. Cây có thứ tự không phải lúc nào cũng nhanh hơn dict

| Yêu cầu | Bảng băm | Cây cân bằng |
| --- | --- | --- |
| Tìm đúng một khóa | O(1) kỳ vọng | O(log n) xấu nhất |
| Thêm/xóa theo khóa | O(1) kỳ vọng | O(log n) xấu nhất |
| Duyệt tăng dần theo khóa | Thường phải sắp xếp thêm | Duyệt theo thứ tự O(n) |
| Truy vấn trong khoảng khóa | Không hỗ trợ trực tiếp hiệu quả | O(log n + k) cho k kết quả, với cấu trúc phù hợp |
| Bộ nhớ | Bảng băm và dung lượng trống dự trữ | Nút, liên kết và thông tin cân bằng |

Không có chênh lệch bộ nhớ phổ quát cho mọi triển khai; cần xét kích thước phần tử, overhead của đối tượng, sự phân mảnh và cách cấp phát.

**Lưu ý Python:** thư viện chuẩn không có một ordered-map cây cân bằng tổng quát với giao diện giống dict; nếu bài toán cần loại cấu trúc này, phải chọn thư viện/hiện thực phù hợp và kiểm tra bảo đảm của nó.

## 9. Heap và priority queue: lấy phần tử ưu tiên nhất

Nếu yêu cầu thường xuyên là “lấy việc có **ưu tiên cao nhất**”, quét toàn bộ mảng để tìm cực đại mỗi lần sẽ tốn O(n).

**Binary heap** lưu một thứ tự **bộ phận**: trong min-heap, khóa của nút cha không lớn hơn khóa của các nút con. Phần tử nhỏ nhất nằm ở gốc.

| Thao tác với binary heap | Chi phí |
| --- | --- |
| Xem phần tử nhỏ nhất | O(1) |
| Thêm phần tử | O(log n) xấu nhất |
| Lấy và xóa phần tử nhỏ nhất | O(log n) xấu nhất |
| Xây heap từ n phần tử | O(n) bằng thuật toán heapify |
| Tìm một phần tử theo khóa bất kỳ | O(n) nếu không có chỉ mục phụ |
| Trả toàn bộ phần tử đã sắp xếp | Thường O(n log n) nếu lần lượt pop |

Trong Python, `heapq` là **min-heap**:

~~~python
from heapq import heappop, heappush

work = []
heappush(work, (2, "task-low-number"))
heappush(work, (5, "task-high-number"))
heappush(work, (1, "task-first"))

assert heappop(work) == (1, "task-first")
~~~

Trong ví dụ này **số nhỏ hơn được xử lý trước**. Nếu quy tắc nghiệp vụ là “số ưu tiên càng lớn càng quan trọng”, có thể đổi dấu khóa hoặc thiết kế khóa so sánh tương ứng.

### 9.1. Heap không phải một danh sách đã sắp

Chỉ có **phần tử ở gốc** được bảo đảm là nhỏ nhất đối với min-heap. Các phần tử còn lại không nằm theo thứ tự toàn phần. Không dùng `heap[1:]` như thể đó là danh sách đã sắp xếp.

### 9.2. Thay đổi hoặc hủy ưu tiên

Heap đơn giản không hỗ trợ sửa/xóa một phần tử ở giữa theo mã tùy ý với O(log n) nếu không có thông tin bổ sung về vị trí. Có thể:

- Duy trì **bảng ánh xạ khóa → vị trí heap** và cập nhật đồng bộ.
- Dùng **lazy deletion**: đánh dấu mục cũ không hợp lệ rồi bỏ qua khi lấy ra.
- Tạo lại heap theo lô nếu tỷ lệ thay đổi/hủy lớn.

Lazy deletion đơn giản nhưng các mục không còn hiệu lực có thể tồn tại trong heap, làm **tăng RAM và chi phí pop**. Phải tính thêm khả năng dọn dẹp.

## 10. Khi chỉ cần top-k, không cần sắp xếp toàn bộ

Giả sử có n bài nộp và chỉ cần **k bài có điểm cao nhất**, với \(k\ll n\). Một cách là sắp xếp toàn bộ n phần tử: O(n log n) theo mô hình so sánh.

Cách khác: giữ một **min-heap chứa tối đa k phần tử tốt nhất**.

~~~text
TOP_K(stream, k):
    heap ← min-heap rỗng

    VỚI MỖI phần_tử trong stream:
        NẾU heap có ít hơn k phần tử:
            THÊM phần_tử vào heap
        NGƯỢC LẠI NẾU phần_tử tốt hơn phần tử nhỏ nhất trong heap:
            THAY gốc heap bằng phần_tử và khôi phục heap

    SẮP_XẾP k phần tử trong heap nếu cần trả theo thứ tự
~~~

Với \(k>0\), nếu thao tác so sánh hằng số:

- Đọc n phần tử: O(n).
- Mỗi phần tử có thể phát sinh một thao tác heap O(log k).
- Sắp xếp k kết quả cuối: O(k log k).
- Thời gian: **O(n log k + k log k)** với k đủ lớn; khi k = 1 có thể dùng một biến cực đại để đạt O(n).
- Bộ nhớ phụ để giữ ứng viên: **O(k)**.

**Lưu ý:** nếu muốn **tất cả phần tử đồng hạng** ở ngưỡng thứ k, số lượng kết quả có thể **lớn hơn k**; cần quy tắc riêng. Nếu chỉ giữ đúng k, hãy nêu cách phá hòa.

Một heap top-k hữu ích với **dòng dữ liệu lớn**, vì không cần giữ cả n phần tử. Tuy nhiên nếu ứng dụng đồng thời cần tìm mỗi bài theo mã, vẫn có thể cần dict hoặc chỉ mục khác.

## 11. Trie: tìm kiếm theo tiền tố khác tra cứu nguyên khóa

**Trie** (cây tiền tố) tổ chức chuỗi theo các ký tự hoặc đơn vị mã của khóa:

~~~text
      root
       |
       b
       |
       a
      / \
     n   t
     |
     g
~~~

Hình minh họa chứa các tiền tố dẫn đến `"ban"`, `"bang"` và `"bat"` nếu đánh dấu điểm kết thúc khóa đúng cách.

### 11.1. Khi nào trie có ích?

- Gợi ý mã môn học bắt đầu bằng `"CS"`.
- Tìm mọi tên đường có tiền tố người dùng đã gõ.
- Kiểm tra một chuỗi có là tiền tố của khóa nào đó không.

Với khóa có độ dài L, tìm theo các nhánh của trie thường có chi phí **O(L)** theo số đơn vị được duyệt, trước khi tính chi phí **xuất k kết quả**. Không nên nói “truy vấn prefix luôn O(L)” nếu yêu cầu phải liệt kê hàng triệu kết quả.

**Giới hạn thực tế:** trie có thể dùng nhiều nút và liên kết, tốn RAM. Với chuỗi Unicode, phải quyết định đơn vị duyệt là **byte UTF-8, điểm mã Unicode hay cụm ký tự người dùng nhìn thấy**, đồng thời quy định normalization, viết hoa/thường và cách so sánh. Nếu chỉ vài khóa ngắn, một list đã sắp + tìm nhị phân có thể đơn giản hơn.

## 12. Bitset và Bloom filter: tối ưu bộ nhớ cho câu hỏi Có/Không

Một tập có miền khóa nguyên nhỏ và biết trước, chẳng hạn ID từ 0 đến \(U-1\), có thể lưu bằng **bitset**: mỗi ID tương ứng một bit đánh dấu tồn tại.

Chi phí:

- Khoảng U bit (chưa tính phần overhead lưu trữ).
- Kiểm tra/đặt/xóa một bit trong O(1) trên mô hình truy cập bit thích hợp.
- Rất tiết kiệm khi miền khóa không quá lớn và ánh xạ sang chỉ số rõ ràng.

Nhưng nếu ID phân tán trong miền cực lớn, bitset trực tiếp có thể lãng phí; cần cân nhắc bitmap nén hoặc cấu trúc khác.

### 12.1. Bloom filter

**Bloom filter** là cấu trúc xác suất dùng một mảng bit và nhiều hàm băm để trả lời câu hỏi “phần tử có thể đã xuất hiện không?”.

Với Bloom filter chuẩn chỉ **thêm**, không xóa và không có lỗi triển khai:

- Nếu trả **“chắc chắn chưa có”**, phần tử thực sự chưa được thêm.
- Nếu trả **“có thể có”**, cần kiểm tra cấu trúc chính xác khác vì có **dương tính giả** (*false positive*).
- Không có **âm tính giả** trong các giả định chuẩn này.

**Không được dùng Bloom filter làm nguồn xác nhận duy nhất** nếu một dương tính giả có thể khiến người dùng bị từ chối quyền hợp lệ, làm mất sự kiện hoặc bỏ qua bài nộp thật.

Bloom filter có thể đứng **trước** một cơ sở dữ liệu hoặc set lớn nhằm giảm những lần tra cứu chắc chắn không cần thiết. Nếu phải hỗ trợ xóa, cần biến thể thiết kế riêng (ví dụ counting Bloom filter) cùng các điều kiện an toàn tương ứng.

## 13. Disjoint set / Union–Find: kết nối động không phải tìm đường

Trong đồ thị vô hướng, nếu yêu cầu là “hai đỉnh có đang nằm trong cùng một nhóm liên thông không?” và các cạnh **chỉ được thêm**, có thể sử dụng **disjoint-set union (DSU)**.

ADT này hỗ trợ:

- `find(x)`: tìm đại diện của tập chứa x.
- `union(x,y)`: hợp nhất hai tập.
- Kiểm tra cùng nhóm: `find(x) == find(y)`.

Với **path compression** và **union by rank/size**, chi phí khấu hao mỗi thao tác là \(O(\alpha(n))\), trong đó \(\alpha\) là hàm Ackermann ngược, tăng cực chậm.

### 13.1. Khi nào không nên dùng DSU?

DSU **không trả đường đi thực tế** giữa hai đỉnh, không tự xác định đường ngắn nhất và không hỗ trợ hiệu quả việc **xóa cạnh tùy ý** trong phiên bản cơ bản.

Nếu cần đường đi, hãy xem BFS/DFS/Dijkstra tùy trọng số. Nếu cạnh liên tục thêm và xóa, cần nghiên cứu cấu trúc **kết nối động** phù hợp hoặc chấp nhận tính lại sau một số cập nhật.

## 14. Đồ thị: chọn biểu diễn theo độ thưa và thao tác hàng xóm

Với đồ thị có \(V\) đỉnh và \(E\) cạnh:

- **Danh sách kề** lưu hàng xóm của mỗi đỉnh.
- **Ma trận kề** dùng bảng \(V\times V\) để cho biết có cạnh trực tiếp hay không.
- **Danh sách cạnh** lưu từng cặp đỉnh (và trọng số nếu có).

| Yêu cầu | Danh sách kề | Ma trận kề | Danh sách cạnh |
| --- | --- | --- | --- |
| Bộ nhớ dữ liệu | O(V + E) | O(V²) | O(V + E) nếu lưu cả tập đỉnh |
| Liệt kê hàng xóm u | O(deg(u)) | O(V) | O(E) nếu quét toàn bộ |
| Kiểm tra cạnh u → v | O(deg(u)) với list hàng xóm | O(1) | O(E) nếu quét |
| Duyệt BFS/DFS | O(V + E) | O(V²) theo cách quét hàng | Có thể cần xây cấu trúc kề |
| Hợp với | Đồ thị thưa, duyệt hàng xóm | Đồ thị dày hoặc cần hỏi trực tiếp một cặp thường xuyên | Nhập/xuất cạnh, một số thuật toán xử lý cạnh |

Trong đồ thị vô hướng, một cạnh \(\{u,v\}\) được lưu **hai mục kề** nếu dùng danh sách kề theo chiều đi, nhưng vẫn là **một cạnh logic**. Khi phân tích O(V + E), hệ số 2 không đổi bậc.

### 14.1. Ví dụ biểu diễn hai chiều

~~~python
graph = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "D"],
    "D": ["B", "C"],
}
~~~

Nếu mục tiêu là “từ A có đến D không?”, BFS có thể kiểm tra bằng queue và set đã thăm. Nếu mục tiêu là “từ A đến D ít chặng nhất?”, BFS cũng phù hợp trên đồ thị không trọng số.

Nếu mỗi cạnh có **chi phí khác nhau** và cần đường có tổng chi phí nhỏ nhất, thuật toán phải xét trọng số; Dijkstra phù hợp khi trọng số không âm. **Cấu trúc lưu đồ thị và thuật toán tìm đường là hai quyết định riêng nhưng liên quan.**

## 15. Cơ sở dữ liệu: chỉ mục cũng là cấu trúc dữ liệu

Khi dữ liệu vượt RAM của một tiến trình hoặc phải tồn tại sau khởi động lại, lựa chọn cấu trúc dữ liệu có thể chuyển sang **hệ quản trị cơ sở dữ liệu**.

Ví dụ:

~~~sql
CREATE TABLE submissions (
    submission_id VARCHAR(64) PRIMARY KEY,
    student_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    priority INTEGER NOT NULL
);

-- Tra cứu theo khóa định danh.
SELECT submission_id, priority
FROM submissions
WHERE submission_id = 'S01';

-- Liệt kê theo thời gian, có quy tắc phá hòa.
SELECT submission_id, created_at
FROM submissions
ORDER BY created_at, submission_id;
~~~

### 15.1. Index giải quyết thao tác cụ thể

Một chỉ mục **B-tree/B+tree** phù hợp nhiều phép tra cứu và truy vấn phạm vi theo khóa; một chỉ mục băm, nếu hệ quản trị hỗ trợ, có đặc tính khác. Ở mức I/O, cây B+tree giảm số tầng phải đọc nhờ lưu nhiều khóa trong một trang.

**Không có công thức “truy vấn SQL luôn O(1)”**. Chi phí phụ thuộc kiểu chỉ mục, phân bố dữ liệu, số trang đĩa, cache, kế hoạch truy vấn, mức đồng thời và lượng dữ liệu trả về.

### 15.2. Thêm index không miễn phí

Mỗi chỉ mục bổ sung có thể:

- Tăng dung lượng lưu trữ.
- Tăng chi phí INSERT/UPDATE/DELETE.
- Cần bảo trì, rebuild hoặc tối ưu thống kê.
- Gây thêm truy cập đĩa khi cập nhật.

Nếu 99% yêu cầu là ghi liên tục, tạo rất nhiều chỉ mục phục vụ một số truy vấn hiếm có thể làm hại toàn hệ thống.

### 15.3. Kết quả có thứ tự phải có ORDER BY

Một bảng dữ liệu không tự bảo đảm thứ tự trả hàng chỉ vì bản ghi đã được chèn theo một trình tự. Nếu cần “bài đầu tiên theo thời gian tạo”, hãy sử dụng **khóa thứ tự được định nghĩa** (và khóa phụ phá hòa), không dựa vào thứ tự vật lý hoặc thứ tự khóa băm.

Độ phức tạp của cấu trúc trong RAM là nền tảng, nhưng khi làm việc qua DB phải bổ sung **I/O, giao dịch, khóa, mạng và tính nhất quán**.

## 16. Dữ liệu thay đổi liên tục: một cấu trúc có thể không đủ

Một ứng dụng học tập có thể đồng thời cần:

1. Tra cứu bài theo ID: `dict` hoặc chỉ mục khóa chính.
2. Phát hiện ID đã gặp: `set` hoặc kiểm tra khóa duy nhất.
3. Xử lý theo thứ tự nhận: `deque` hoặc hàng đợi bền vững.
4. Lấy bài ưu tiên cao nhất: `heap` hoặc chỉ mục phù hợp.
5. Liệt kê theo thời gian: một chỉ mục có thứ tự hoặc bước sắp xếp.

~~~mermaid
flowchart TD
    A["Bài nộp mới"] --> B["Kiểm tra định danh và dữ liệu"]
    B --> C["Tập ID đã thấy / chỉ mục duy nhất"]
    B --> D["Map ID → bản ghi"]
    B --> E["Queue theo thời gian nhận"]
    B --> F["Heap ưu tiên"]
    C --> G["Chống ghi trùng"]
    D --> H["Tra cứu / cập nhật"]
    E --> I["Lấy việc FIFO"]
    F --> J["Lấy việc ưu tiên"]
~~~

### 16.1. Nhiều chỉ mục tạo bài toán đồng bộ

Nếu một bản ghi bị hủy, ta phải quyết định điều gì xảy ra với:

- Dict chứa bản ghi.
- Queue đang lưu ID của bản ghi.
- Heap chứa mức ưu tiên cũ.
- Chỉ mục trong DB.

Nếu chỉ xóa khỏi dict nhưng ID vẫn trong queue, khi pop có thể nhận **phần tử cũ không còn hợp lệ**. Cần quy tắc như kiểm tra trạng thái khi lấy ra, lazy deletion hoặc cập nhật đồng bộ.

**Tính nhất quán là một bất biến của hệ thống**: các cấu trúc phụ trợ phải phản ánh cùng một tập bản ghi theo quy tắc đã chọn, hoặc có chiến lược rõ khi chúng tạm thời lệch nhau.

### 16.2. Đánh đổi đọc–ghi

Để một lần đọc thật nhanh, ta có thể duy trì nhiều cấu trúc phụ. Nhưng **mỗi bản ghi mới** phải cập nhật tất cả, làm tăng độ trễ ghi và RAM. Nếu dữ liệu cập nhật liên tục, có thể cần:

- Chỉ một **nguồn dữ liệu có thẩm quyền** (*source of truth*).
- Chỉ mục phụ đồng bộ hoặc bất đồng bộ với hợp đồng rõ ràng.
- Cách phát hiện dữ liệu cache cũ.
- Chính sách phục hồi sau lỗi giữa chừng.

Đây không chỉ là chuyện lựa chọn thuật toán; nó liên quan **giao dịch, kiến trúc hệ thống và tính đúng dữ liệu**.

## 17. Giới hạn RAM: xử lý theo luồng thay vì giữ tất cả

Không phải bài toán nào cũng cần lưu n phần tử trong RAM.

Nếu yêu cầu chỉ là **đếm các giao dịch hợp lệ**, có thể giữ một biến đếm khi duyệt dữ liệu đến:

~~~python
def count_valid(records) -> int:
    count = 0
    for record in records:
        if record["valid"]:
            count += 1
    return count
~~~

Với nguồn có n bản ghi hữu hạn và thao tác kiểm tra hằng số:

- Thời gian O(n).
- Bộ nhớ phụ O(1).
- Không cần tạo một list n phần tử nếu nguồn là iterator/stream.

Nếu cần **toàn bộ bản ghi hợp lệ**, việc lưu k kết quả trong RAM dùng O(k) bộ nhớ đầu ra. Nếu nguồn hỗ trợ phát từng kết quả ra tệp/hàng đợi, có thể giảm lượng RAM giữ đồng thời, đổi lại chi phí I/O và xử lý ở phía nhận.

### 17.1. Đếm số ID phân biệt chính xác

Nếu phải biết **chính xác** bao nhiêu ID khác nhau trong một luồng bất kỳ, cách đơn giản là giữ `set` các ID đã thấy, dùng O(u) bộ nhớ với u khóa phân biệt.

Khi u quá lớn so với RAM:

- Có thể dùng **cơ sở dữ liệu/ổ đĩa** để hỗ trợ khử trùng lặp.
- Có thể phân vùng dữ liệu rồi xử lý theo lô nếu được phép.
- Nếu chỉ cần **ước lượng**, có thể cân nhắc cấu trúc xấp xỉ như HyperLogLog, với sai số và giả định được công bố.

Không được âm thầm thay đếm chính xác bằng đếm xấp xỉ nếu nghiệp vụ yêu cầu **không sai một bản ghi nào**.

### 17.2. Luồng vô hạn không có “kết quả cuối”

Nếu dữ liệu đến không ngừng, thuật toán `for record in records` có thể không kết thúc. Khi đó cần định nghĩa:

- Cửa sổ thời gian hoặc cửa sổ số lượng.
- Quy tắc dữ liệu đến trễ.
- Mốc chốt báo cáo và độ trễ chấp nhận được.
- Tính duy nhất của sự kiện và chính sách retry.

Đó là một bài toán mô hình hóa khác với duyệt một danh sách hữu hạn đã có sẵn.

## 18. Ví dụ Python: phối hợp set, deque và heap top-k

Giả sử nhận một danh sách **phiếu công việc**. Mỗi phiếu có:

- `ticket_id`: mã định danh duy nhất theo nghiệp vụ.
- `priority`: số nguyên từ 0 đến 100; **số càng lớn càng ưu tiên**.
- Thứ tự trong danh sách là thứ tự nhận.

Yêu cầu:

1. **Giữ phiếu xuất hiện đầu tiên** nếu có mã trùng; phiếu trùng đến sau được bỏ qua.
2. Lấy các mã duy nhất theo **thứ tự nhận** để phục vụ FIFO.
3. Chọn **tối đa k phiếu ưu tiên cao nhất**; nếu hai phiếu có cùng ưu tiên, giữ phiếu đến sớm hơn.
4. Không cần sắp xếp lại toàn bộ dữ liệu để tính top-k.

### 18.1. Hiện thực hoàn chỉnh

~~~python
from collections import deque
from dataclasses import dataclass
from heapq import heappush, heapreplace


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    priority: int


@dataclass
class WorkloadSummary:
    by_id: dict[str, Ticket]
    fifo_ids: deque[str]
    top_ids: list[str]
    duplicates_skipped: int


def analyze_tickets(
    tickets: list[Ticket], k: int
) -> WorkloadSummary:
    if type(k) is not int or k < 0:
        raise ValueError("k phải là số nguyên không âm")

    by_id = {}
    fifo_ids = deque()
    top_heap = []
    duplicates = 0

    for position, ticket in enumerate(tickets):
        if not isinstance(ticket, Ticket):
            raise ValueError("Mỗi phần tử phải là Ticket")
        if (
            type(ticket.ticket_id) is not str
            or not ticket.ticket_id.strip()
        ):
            raise ValueError("ticket_id phải là chuỗi không rỗng")
        if (
            type(ticket.priority) is not int
            or not (0 <= ticket.priority <= 100)
        ):
            raise ValueError("priority phải là số nguyên từ 0 đến 100")

        if ticket.ticket_id in by_id:
            duplicates += 1
            continue

        # Chỉ giữ bản ghi đầu tiên của mỗi mã.
        by_id[ticket.ticket_id] = ticket
        fifo_ids.append(ticket.ticket_id)

        if k == 0:
            continue

        # Tuple lớn hơn = ứng viên tốt hơn.
        # -position ưu tiên phiếu đến sớm khi điểm bằng nhau.
        rank = (ticket.priority, -position, ticket.ticket_id)

        if len(top_heap) < k:
            heappush(top_heap, rank)
        elif rank > top_heap[0]:
            heapreplace(top_heap, rank)

    # Trả top-k theo ưu tiên giảm dần; hòa thì đến sớm đứng trước.
    top_ids = [
        ticket_id
        for _, _, ticket_id in sorted(top_heap, reverse=True)
    ]

    return WorkloadSummary(
        by_id=by_id,
        fifo_ids=fifo_ids,
        top_ids=top_ids,
        duplicates_skipped=duplicates,
    )


sample = [
    Ticket("T01", 30),
    Ticket("T02", 80),
    Ticket("T03", 80),
    Ticket("T02", 99),  # Trùng mã: bỏ qua lần xuất hiện này.
    Ticket("T04", 95),
    Ticket("T05", 10),
]

result = analyze_tickets(sample, k=2)

print(list(result.fifo_ids))
# ['T01', 'T02', 'T03', 'T04', 'T05']
print(result.top_ids)
# ['T04', 'T02']
print(result.duplicates_skipped)
# 1
print(result.by_id["T02"].priority)
# 80, không phải 99: giữ bản ghi đầu tiên.
~~~

Đây là ví dụ **để người học thực hành**, không phải kết quả chạy mã đã được kiểm chứng trong môi trường dự án.

### 18.2. Vì sao dùng ba cấu trúc?

| Cấu trúc | Vai trò | Bảo đảm cần |
| --- | --- | --- |
| `by_id` (dict) | Tra cứu, kiểm tra trùng theo mã | Tra cứu kỳ vọng O(1) |
| `fifo_ids` (deque) | Giữ thứ tự nhận của mã duy nhất | Thêm cuối, lấy đầu O(1) |
| `top_heap` (min-heap) | Giữ k ứng viên tốt nhất | Thêm/thay phần tử yếu nhất O(log k) |

Không có cấu trúc nào ở đây thay thế hoàn toàn hai cấu trúc còn lại. Chúng được phối hợp vì **đầu ra cần nhiều cách tổ chức dữ liệu khác nhau**.

### 18.3. Chứng minh tính đúng bằng bất biến

Sau khi xử lý i phần tử đầu tiên:

1. `by_id` có **đúng một bản ghi đầu tiên** của mỗi mã đã xuất hiện trong tiền tố đó.
2. `fifo_ids` chứa **các mã phân biệt** theo thứ tự xuất hiện đầu tiên.
3. `duplicates` bằng số phần tử trong tiền tố bị bỏ qua vì mã đã từng xuất hiện.
4. `top_heap` chứa **tối đa k phiếu tốt nhất trong các phiếu duy nhất đã thấy**, theo cặp ưu tiên `(priority, -position)`.

**Khởi tạo:** trước khi xử lý phần tử nào, các cấu trúc rỗng và số trùng bằng 0, nên mọi bất biến đúng.

**Duy trì:** với phiếu trùng, tăng số trùng và không thay đổi tập phiếu duy nhất; các bất biến giữ nguyên. Với phiếu mới, thêm vào map và deque; xét ứng viên top-k. Nếu heap chưa đủ k, thêm. Nếu đã đủ k mà ứng viên mới **tốt hơn phần tử yếu nhất**, thay gốc; ngược lại giữ nguyên. Do vậy top-k luôn chứa các phần tử tốt nhất của tiền tố.

**Kết thúc:** sau n phần tử, các bất biến áp dụng cho toàn bộ đầu vào. Sắp xếp tối đa k ứng viên cuối chỉ để **trình bày kết quả theo thứ tự**, không làm thay đổi tập phần tử được chọn.

### 18.4. Độ phức tạp

Gọi n là số phiếu đầu vào và u là số mã phân biệt, \(u\le n\). Với giả định băm chuỗi có chi phí kỳ vọng hằng số khi độ dài mã bị chặn:

- Xử lý từng phiếu và kiểm tra trùng: O(n) kỳ vọng.
- Mỗi phiếu duy nhất có thể thực hiện thao tác heap O(log k) với \(k>1\).
- Sắp xếp các phần tử còn trong heap: O(k log k) trong trường hợp heap đủ k; chính xác hơn dùng \(h=\min(k,u)\), chi phí cuối O(h log h).
- Bộ nhớ `by_id` và `fifo_ids`: O(u).
- Bộ nhớ `top_heap`: O(h).

Tổng thời gian có thể ghi an toàn là **O(n + u log(max(2,k)) + h log(max(2,h))) kỳ vọng** theo mô hình trên; bộ nhớ phụ cho các cấu trúc là **O(u + h)**, không tính danh sách đầu vào.

Nếu chỉ cần **top-k** mà không cần `by_id` hay FIFO, có thể xử lý luồng với heap O(k), nhưng yêu cầu **khử trùng lặp chính xác** có thể vẫn cần lưu các khóa đã thấy hoặc dựa vào nguồn dữ liệu đã bảo đảm duy nhất.

## 19. Kiểm thử đúng đặc tả và trường hợp biên

Một cách chọn cấu trúc có thể nhanh nhưng vẫn sai do **thứ tự**, **khóa trùng**, **cập nhật không đồng bộ** hoặc **dữ liệu rỗng**.

### 19.1. Những ca thử nên có

| Ca thử | Kết quả cần kiểm tra |
| --- | --- |
| Danh sách rỗng | Map rỗng, deque rỗng, top-k rỗng, trùng = 0 |
| k = 0 | Không chọn top-k nhưng vẫn tạo map và FIFO |
| k lớn hơn số mã duy nhất | Trả mọi mã duy nhất trong top-k |
| Hai phiếu có ưu tiên bằng nhau | Phiếu đến sớm hơn đứng trước |
| Mã trùng có ưu tiên cao hơn | Bản ghi đầu tiên được giữ theo đặc tả |
| Phiếu ưu tiên 0 và 100 | Được chấp nhận |
| Phiếu ưu tiên âm hoặc trên 100 | Báo lỗi |
| Mã rỗng hoặc trắng | Báo lỗi |
| k âm hoặc sai kiểu | Báo lỗi trước khi duyệt |
| Tập dữ liệu rất lớn | Đánh giá RAM của dict/deque và heap |

### 19.2. Assertions minh họa

Các phép kiểm tra này dùng tiếp các định nghĩa ở phần 18:

~~~python
assert list(result.fifo_ids) == [
    "T01", "T02", "T03", "T04", "T05"
]
assert result.top_ids == ["T04", "T02"]
assert result.duplicates_skipped == 1

empty = analyze_tickets([], k=3)
assert empty.by_id == {}
assert list(empty.fifo_ids) == []
assert empty.top_ids == []
assert empty.duplicates_skipped == 0

no_top = analyze_tickets([Ticket("A", 10)], k=0)
assert no_top.top_ids == []
assert list(no_top.fifo_ids) == ["A"]

ties = analyze_tickets(
    [Ticket("A", 50), Ticket("B", 50), Ticket("C", 50)],
    k=2,
)
assert ties.top_ids == ["A", "B"]

large_k = analyze_tickets(
    [Ticket("A", 5), Ticket("B", 9)],
    k=10,
)
assert large_k.top_ids == ["B", "A"]

try:
    analyze_tickets([Ticket("A", -1)], k=2)
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối ưu tiên âm")
~~~

Các đoạn kiểm thử nêu **hành vi mong đợi**, không phải một báo cáo rằng chúng đã chạy. Với hệ thống thật, cần thêm kiểm thử đồng thời, tải lớn, khôi phục sau lỗi và cập nhật trạng thái.

### 19.3. Kiểm thử tính chất

Ngoài ví dụ cố định, có thể kiểm tra các tính chất trên dữ liệu sinh ngẫu nhiên:

- `len(by_id) == len(fifo_ids)`.
- Không mã nào xuất hiện hai lần trong `fifo_ids`.
- Số bản ghi được giữ cộng số bản ghi trùng bị bỏ qua bằng n.
- `len(top_ids) == min(k, len(by_id))`.
- Mọi `top_id` đều thuộc `by_id`.
- `top_ids` được sắp theo ưu tiên giảm dần, hòa thì theo lần xuất hiện đầu tiên.
- Không bản ghi bị bỏ qua do trùng được phép **ghi đè** ưu tiên của mã đã có.

Các tính chất đó trực tiếp xuất phát từ **bất biến của thuật toán**, nên hữu ích hơn việc chỉ kiểm tra một đầu ra duy nhất.

## 20. Bảng lựa chọn nhanh theo thao tác chủ đạo

Bảng sau là **điểm khởi đầu**, không phải quy tắc thay thế phân tích workload. Kết luận phụ thuộc vào cách hiện thực và những giả định đã nêu.

| Thao tác quan trọng nhất | Cấu trúc thường cân nhắc | Lý do | Cẩn trọng |
| --- | --- | --- | --- |
| Đọc nhiều theo chỉ số | Mảng/mảng động | Truy cập O(1), duyệt tốt | Chèn/xóa đầu hoặc giữa O(n) |
| Thêm cuối và quét tuần tự | Mảng động | Append O(1) khấu hao, duyệt O(n) | Resize và dung lượng dự trữ |
| Chèn/xóa khi đã có nút | Linked list | Điều chỉnh liên kết có thể O(1) | Tìm nút vẫn O(n), tốn con trỏ |
| Vào sau ra trước | Stack | LIFO đơn giản | Không giải quyết tra khóa |
| Vào trước ra trước | Queue/deque | FIFO, thao tác hai đầu nhanh | Đồng thời/bền vững cần cơ chế riêng |
| Tra cứu/cập nhật theo ID | Hash map | O(1) kỳ vọng | Tốn RAM, không có thứ tự khóa |
| Kiểm tra ID thuộc tập | Hash set | Kiểm tra tồn tại O(1) kỳ vọng | Khóa hashable; va chạm |
| Truy vấn phạm vi khóa | Cây cân bằng, chỉ mục B-tree | Duy trì thứ tự, O(log n + k) theo mô hình | Cập nhật, con trỏ và I/O |
| Dữ liệu đọc nhiều, cập nhật ít | Mảng đã sắp + binary search | Tra O(log n), duyệt liên tục | Chèn O(n); cần giữ thứ tự |
| Lấy phần tử ưu tiên nhất | Heap | Peek O(1), push/pop O(log n) | Xóa/sửa theo ID khó nếu không có index |
| Lấy k giá trị cao nhất | Min-heap k phần tử | O(n log k) và O(k) ứng viên | Phá hòa và dữ liệu trùng |
| Tìm tiền tố chuỗi | Trie / chỉ mục theo tiền tố | Tra theo độ dài tiền tố | Chi phí nút, Unicode, số kết quả |
| Tập khóa nguyên miền nhỏ | Bitset | Gọn, phép bit nhanh | Không hợp miền khóa cực lớn thưa |
| Loại nhanh các khóa chắc chắn không có | Bloom filter + nguồn chính xác | Tiết kiệm truy vấn không cần thiết | Dương tính giả, không thay thế kiểm tra chính xác |
| Hợp nhất nhóm liên thông khi thêm cạnh | DSU / Union–Find | Union/find rất nhanh khấu hao | Không trả đường, không xóa cạnh tùy ý |
| Duyệt hàng xóm đồ thị thưa | Danh sách kề | Bộ nhớ O(V + E), BFS/DFS tốt | Phải lưu đúng hướng cạnh |
| Kiểm tra cạnh trên đồ thị dày | Ma trận kề | Tra cặp đỉnh O(1) | Bộ nhớ O(V²) |

### 20.1. Có thể dùng hai hoặc ba cấu trúc cho cùng dữ liệu không?

Có. Nhưng phải tính:

\[
\text{Tổng chi phí} =
\text{khởi tạo}+
\text{cập nhật các chỉ mục}+
\text{truy vấn}+
\text{lưu trữ}+
\text{đồng bộ/khôi phục}.
\]

Biểu thức này là **mô hình khái niệm**, không phải một đơn vị duy nhất có thể cộng trực tiếp nếu chưa quy đổi thành thời gian, bộ nhớ hoặc chi phí vận hành. Khi có nhiều thước đo, nên lập **bảng đánh đổi** riêng thay vì cộng mili giây với megabyte.

## 21. Quy trình ra quyết định có thể lặp lại

~~~mermaid
flowchart TD
    A["Đặc tả dữ liệu và kết quả đúng"] --> B["Liệt kê thao tác, tần suất, độ trễ"]
    B --> C["Đặt giới hạn RAM, CPU, I/O, đồng thời"]
    C --> D["Chọn 2–3 cấu trúc/kiến trúc ứng viên"]
    D --> E["Phân tích best/worst/average/amortized"]
    E --> F["Hiện thực tối thiểu và kiểm thử đúng"]
    F --> G["Đo với dữ liệu đại diện và dữ liệu bất lợi"]
    G --> H{"Đáp ứng ràng buộc?"}
    H -- "Có" --> I["Chọn, giám sát và ghi rõ giả định"]
    H -- "Không" --> J["Thay cấu trúc, chỉ mục hoặc kiến trúc"]
    J --> D
~~~

### Bước 1 — Xác định dữ liệu và thao tác

Ghi rõ kiểu khóa, độ dài, tính duy nhất, số lượng bản ghi, tỷ lệ đọc/ghi, cách xóa/cập nhật, thứ tự cần giữ và tính bền vững của dữ liệu.

### Bước 2 — Chọn thước đo ưu tiên

Ví dụ:

- Tra cứu ID dưới một giới hạn độ trễ nhất định.
- Không vượt giới hạn RAM của tiến trình.
- Đảm bảo công việc không mất khi worker khởi động lại.
- Báo cáo theo thời gian đáp ứng đúng nghiệp vụ.

Không tối ưu một thước đo mà bỏ qua thước đo **bắt buộc** khác.

### Bước 3 — Chứng minh phù hợp theo thao tác

Với mỗi ứng viên, lập bảng tra cứu, chèn, xóa, duyệt, bộ nhớ và worst-case; ghi rõ các giả định: cấu trúc cân bằng, băm có phân phối phù hợp, thứ tự đã sắp hay dữ liệu không đổi.

### Bước 4 — Hiện thực và kiểm thử

Kiểm tra trước:

- Tính đúng với dữ liệu rỗng, trùng, sai kiểu và cập nhật.
- Thứ tự FIFO/ưu tiên/phá hòa.
- Tính nhất quán khi nhiều cấu trúc cùng chứa một khóa.

Sau đó mới so hiệu năng. Một phương án nhanh nhưng làm mất bản ghi hoặc xử lý sai thứ tự không phải lựa chọn tốt.

### Bước 5 — Đo trên miền đầu vào thực tế

Đo ở nhiều quy mô, bao gồm mức cao nhất dự kiến. Dữ liệu thử nên có khóa ngẫu nhiên, khóa trùng, chuỗi dài, tỷ lệ đọc/ghi khác nhau và kịch bản dữ liệu không nằm hết trong cache.

Benchmark một lần không chứng minh được độ phức tạp. Dùng phân tích để dự báo bậc tăng trưởng, dùng benchmark để đo **hằng số, phân bố độ trễ và hành vi hệ thống**.

## 22. Sai lầm thường gặp khi chọn cấu trúc dữ liệu

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| “Cứ dùng dict vì O(1)” | Không có thứ tự khóa và có thể tốn RAM | Kiểm tra truy vấn phạm vi, tính thứ tự và dữ liệu |
| “Cứ dùng linked list vì chèn O(1)” | Bỏ qua O(n) tìm vị trí | Phân biệt có sẵn tham chiếu nút hay không |
| “List Python là linked list” | Dự đoán sai truy cập/chèn | Nhớ list là mảng động tham chiếu |
| “Heap luôn được sắp xếp” | Đọc sai phần tử ngoài gốc | Chỉ tin tính chất ưu tiên của heap |
| “Có queue thì mọi worker lấy FIFO tuyệt đối” | Sai trong hệ đồng thời/phân tán | Định nghĩa thứ tự, ack, retry và tính bền vững |
| “O(1) nghĩa là lần nào cũng như nhau” | Bỏ qua resize/va chạm/GC | Ghi rõ khấu hao, trung bình hay xấu nhất |
| “Map giữ thứ tự chèn nên hỗ trợ khoảng khóa” | Trả dữ liệu sai thứ tự nghiệp vụ | Dùng ordered index hoặc sắp xếp |
| “Dùng Bloom filter để quyết định chắc chắn có” | Dương tính giả làm mất dữ liệu | Kiểm tra lại ở nguồn chính xác |
| “Thêm chỉ mục nào cũng tốt” | Ghi chậm và tốn lưu trữ | Đánh đổi đọc–ghi theo workload |
| “Top-k phải sort tất cả” | Tốn thời gian và RAM khi k nhỏ | Cân nhắc heap k phần tử |
| “Khử trùng lặp chính xác không cần lưu trạng thái” | Có thể chấp nhận trùng hoặc loại nhầm | Dùng set/index/DB hoặc nêu rõ xấp xỉ |
| “Cấu trúc dữ liệu tự giải quyết đồng thời” | Race condition, mất hoặc xử lý trùng | Thiết kế khóa/giao dịch/queue phù hợp |
| “Cùng Big-O thì cùng tốc độ” | Bỏ qua cache, overhead và I/O | Đo trên môi trường thực tế |
| “Cấu trúc nhanh nhất là cấu trúc tốt nhất” | Vượt RAM, lỗi khôi phục hoặc sai thứ tự | Xét mọi ràng buộc bắt buộc |

## 23. Bài tập tự luyện

### Bài 1 — Chọn theo thao tác

Một ứng dụng cần đọc phần tử thứ i trong danh sách điểm hàng triệu lần, nhưng chỉ thêm điểm mới ở cuối. Bạn chọn **mảng động** hay **linked list** làm cấu trúc chính? Giải thích chi phí của truy cập vị trí và append.

### Bài 2 — FIFO và LIFO

Cho các công việc A, B, C đến theo thứ tự ấy. Hãy nêu thứ tự lấy ra nếu dùng stack và queue. Trường hợp nào phù hợp xử lý bài nộp theo thứ tự đến?

### Bài 3 — Tra cứu nhiều lần

Có n = 100.000 mã và m = 50.000 lần hỏi “mã này có tồn tại không?”. So sánh quét list cho từng lần với xây một set rồi tra cứu. Kết luận phải ghi rõ chi phí xây set và giả định thời gian tra cứu băm.

### Bài 4 — Có thứ tự hay không?

Bạn cần trả mọi đơn hàng có thời gian tạo nằm giữa hai mốc. Vì sao hash map theo ID không đủ để làm phép truy vấn phạm vi ấy hiệu quả trực tiếp? Hãy đề xuất một chỉ mục có thứ tự phù hợp.

### Bài 5 — Binary search và chi phí chèn

Một danh sách số luôn được sắp xếp. Tìm một số có thể dùng O(log n) phép so sánh. Nếu mỗi phút phải chèn hàng nghìn số mới vào giữa danh sách Python, chi phí nào có thể trở thành nút thắt? Nêu lựa chọn cấu trúc khác.

### Bài 6 — Top-k

Trong n = 1.000.000 điểm, chỉ cần 10 điểm cao nhất. So sánh sort toàn bộ với min-heap kích thước 10 về bậc thời gian và bộ nhớ ứng viên. Nếu có nhiều điểm bằng nhau, quy tắc phá hòa ảnh hưởng thế nào?

### Bài 7 — Heap và cập nhật trạng thái

Một phiếu có ưu tiên 20 được đưa vào heap rồi bị đổi thành 80. Vì sao chỉ sửa bản ghi trong dict chưa chắc cập nhật đúng thứ tự heap? Hãy mô tả hai cách xử lý và rủi ro của lazy deletion.

### Bài 8 — Đồ thị

Mạng có V = 10.000 đỉnh và E = 20.000 cạnh. Hãy so sánh bậc bộ nhớ của adjacency list với adjacency matrix. Khi cần duyệt tất cả đỉnh đến được, biểu diễn nào thường phù hợp hơn?

### Bài 9 — Trie và Unicode

Một hệ thống gợi ý tên tiếng Việt theo tiền tố. Nếu dùng trie, cần xác định đơn vị ký tự và cách chuẩn hóa như thế nào để những chuỗi có dấu nhìn giống nhau không bị xử lý bất nhất?

### Bài 10 — Bloom filter

Một Bloom filter báo “có thể có” cho một mã đơn hàng. Có thể kết luận đơn chắc chắn tồn tại không? Nếu báo “chắc chắn không có” thì có thể kết luận gì dưới các giả định Bloom filter chuẩn?

### Bài 11 — Đếm ID phân biệt

Một luồng chứa 100 triệu sự kiện nhưng chỉ 5 triệu ID phân biệt. Vì sao đếm chính xác bằng set cần bộ nhớ tỷ lệ với số ID phân biệt? Nếu RAM không đủ, có những lựa chọn nào và khi nào được phép dùng xấp xỉ?

### Bài 12 — Phân tích ví dụ Python

Với `sample` và `analyze_tickets(sample, k=2)` ở phần 18, hãy lần theo:

1. Mã nào bị bỏ qua do trùng?
2. Thứ tự FIFO là gì?
3. Hai phiếu top-k là những phiếu nào?
4. Tại sao T02 giữ ưu tiên 80, không đổi thành 99?
5. Nếu k = 0, kết quả nào vẫn phải được tính?

*Đáp án đối chiếu:* phiếu `T02` lần thứ hai bị bỏ; FIFO là T01, T02, T03, T04, T05; top-2 lần lượt T04, T02; bản ghi đầu tiên được giữ; với k = 0 vẫn có map, deque và số lượng trùng.

### Bài 13 — Chọn nhiều cấu trúc

Thiết kế hệ thống quản lý tài liệu cần: tìm theo ID, xử lý FIFO, trả các tài liệu tạo trong một khoảng thời gian và lấy 20 tài liệu ưu tiên cao nhất. Hãy chọn các cấu trúc hoặc chỉ mục riêng và nêu **bất biến nhất quán** khi xóa một tài liệu.

### Bài 14 — Bài toán nguồn dữ liệu

Vì sao một danh sách Python với deque và dict trong bộ nhớ không tự bảo đảm dữ liệu còn sau khi server khởi động lại? Nếu bắt buộc không mất bài nộp và có nhiều worker, cần thêm những thành phần/đảm bảo nào?

### Bài 15 — Đánh giá cấu trúc theo chi phí

Hãy lập bảng cho hai phương án:

- A: lưu tất cả bằng list, quét để tìm ID, thêm cuối nhanh.
- B: lưu list để giữ thứ tự và dict để tra ID.

Nếu mỗi lần thêm phải cập nhật cả hai, hãy so tổng chi phí khi số truy vấn tăng, và nêu cách xử lý khi cập nhật một cấu trúc thành công nhưng cập nhật cấu trúc kia thất bại.

## 24. Checklist khi chọn cấu trúc dữ liệu

1. **Đầu vào là gì?** Kiểu khóa, giá trị, số phần tử n, độ dài khóa, số đỉnh/cạnh?
2. **Thao tác chủ đạo là gì?** Tra theo vị trí, tra khóa, tìm phạm vi, thêm/xóa, ưu tiên hay FIFO?
3. **Cần thứ tự nào?** Thứ tự chèn, thời gian, khóa tăng dần, mức ưu tiên hay thứ tự toàn cục?
4. **Kết quả cần chính xác hay được phép xấp xỉ?** Một Bloom filter có phù hợp không?
5. **Bảo đảm về độ phức tạp là gì?** Worst-case, average/expected hay amortized?
6. **Có chi phí khởi tạo chỉ mục không?** Có đủ truy vấn để bù chi phí đó không?
7. **Cập nhật hoặc xóa xảy ra thường xuyên không?** Có làm chỉ mục nhanh đọc nhưng đắt ghi không?
8. **Giới hạn RAM là bao nhiêu?** Đã tính input, output, cache, con trỏ, heap và stack chưa?
9. **Dữ liệu có tồn tại lâu dài không?** Có cần cơ sở dữ liệu, snapshot, WAL hoặc hàng đợi bền vững?
10. **Có nhiều luồng/worker không?** Cần khóa, giao dịch, ack, idempotency hay ràng buộc duy nhất?
11. **Nếu dùng nhiều cấu trúc phụ, bất biến nhất quán là gì?** Có chiến lược xử lý mục stale không?
12. **Dữ liệu có thay đổi theo thời gian không?** Chỉ mục có được cập nhật/khôi phục đúng không?
13. **Đã kiểm thử trường hợp rỗng, trùng, hòa ưu tiên và đầu vào bất lợi chưa?**
14. **Benchmark có cùng hợp đồng chức năng, nhiều kích thước và môi trường đích không?**
15. **Đã chọn phương án theo ràng buộc bắt buộc thay vì chỉ theo một dòng Big-O chưa?**

## Ghi nhớ

- **Chọn cấu trúc dữ liệu bắt đầu từ thao tác và đặc tả**, không bắt đầu từ tên cấu trúc “nghe có vẻ nhanh”.
- **Mảng động** mạnh về truy cập chỉ số và thêm cuối; **linked list** có lợi khi sửa liên kết tại nút đã biết nhưng không giỏi truy cập ngẫu nhiên.
- **Stack/queue/deque** hiện thực thứ tự LIFO/FIFO; **hash map/set** hỗ trợ tra khóa và kiểm tra tồn tại hiệu quả trong điều kiện trung bình/kỳ vọng.
- **Cấu trúc có thứ tự** như cây cân bằng/B-tree phù hợp truy vấn phạm vi; **heap** phù hợp ưu tiên/top-k nhưng không hỗ trợ tìm khóa tùy ý như map.
- **Trie**, **bitset**, **Bloom filter**, **DSU** và các biểu diễn **đồ thị** phục vụ những thao tác chuyên biệt; cần hiểu rõ phạm vi để tránh dùng sai.
- **O(1) kỳ vọng**, **O(1) khấu hao** và **O(1) xấu nhất** là những phát biểu khác nhau. Không nên biến benchmark tốt trên dữ liệu nhỏ thành bảo đảm tổng quát.
- **Nhiều cấu trúc có thể phối hợp** để phục vụ nhiều thao tác, nhưng phải tính thêm RAM, chi phí cập nhật và bất biến nhất quán.
- Khi dữ liệu sống trong **hệ điều hành, mạng, cơ sở dữ liệu và hệ thống nhiều worker**, độ bền, đồng thời, I/O và tính đúng nghiệp vụ quan trọng không kém độ phức tạp.

**Câu hỏi tự kiểm tra:** Một dịch vụ đang dùng list để giữ 10 triệu bản ghi nhưng cần tra theo ID hàng nghìn lần mỗi giây, lấy bài ưu tiên cao nhất, đồng thời không được vượt giới hạn RAM. Bạn sẽ xác định những thao tác và phép đo nào trước, chọn những cấu trúc ứng viên nào, và làm thế nào để chứng minh rằng cách tối ưu mới không làm mất, nhân đôi hoặc xử lý sai thứ tự các bản ghi?
