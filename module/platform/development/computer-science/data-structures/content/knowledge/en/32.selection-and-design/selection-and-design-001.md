# Bắt đầu từ phép toán chủ đạo và các bảo đảm cần thiết

## Vì sao nên bắt đầu từ phép toán?

Không có cấu trúc dữ liệu nào tốt nhất cho mọi bài toán. Một mảng cho phép truy cập phần tử theo chỉ số rất nhanh, nhưng chèn vào giữa có thể phải dịch chuyển nhiều phần tử. Danh sách liên kết chèn hoặc xóa tại vị trí đã có con trỏ thuận tiện, nhưng tìm phần tử thứ `i` phải đi qua các nút trước đó. Bảng băm thường tìm kiếm theo khóa rất nhanh, nhưng không duy trì thứ tự khóa. Cây tìm kiếm có thứ tự hỗ trợ truy vấn khoảng, còn heap tập trung vào việc lấy phần tử ưu tiên cao nhất hoặc thấp nhất.

Vì vậy, lựa chọn cấu trúc dữ liệu nên bắt đầu từ câu hỏi: **chương trình thực hiện thao tác nào thường xuyên nhất, và thao tác đó cần những bảo đảm gì?**

Một hệ thống quản lý kho có thể thường xuyên tra cứu sản phẩm theo mã, nhưng cũng cần liệt kê sản phẩm theo giá. Một hàng đợi xử lý công việc cần lấy việc đến trước; một bộ lập lịch khác cần lấy việc có mức ưu tiên cao nhất. Hai bài toán đều lưu các công việc, nhưng yêu cầu thao tác khác nhau nên cấu trúc phù hợp cũng khác nhau.

Trong module cấu trúc dữ liệu, ta học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị cùng bất biến, thao tác, độ phức tạp thời gian và bộ nhớ. Để áp dụng kiến thức đó, cần mô tả workload, xác định hợp đồng hành vi, rồi mới so sánh chi phí của từng lựa chọn.

## Bước 1: Mô tả workload

Workload là tập hợp các thao tác mà chương trình thực hiện trên dữ liệu, kèm tần suất và quy mô của chúng. Đừng chỉ nói “cần lưu danh sách người dùng”; hãy mô tả chương trình sẽ làm gì với danh sách đó.

Một mô tả workload hữu ích thường bao gồm:

- **Thao tác:** truy cập theo chỉ số, tìm theo khóa, thêm, xóa, cập nhật, duyệt, lấy phần tử nhỏ nhất/lớn nhất, truy vấn đường đi.
- **Tần suất tương đối:** đọc nhiều hay ghi nhiều; thao tác nào nằm trên đường chạy thường xuyên.
- **Quy mô:** số phần tử hiện tại, kích thước tối đa dự kiến, tốc độ tăng dữ liệu.
- **Mẫu truy cập:** truy cập tuần tự, ngẫu nhiên, theo cụm, theo thứ tự khóa hay theo vùng lân cận.
- **Mức độ thay đổi:** dữ liệu tĩnh, chỉ cập nhật giá trị, thường xuyên chèn/xóa hay thay đổi kích thước.
- **Môi trường:** một luồng hay nhiều luồng, dữ liệu nằm trong RAM hay ngoài bộ nhớ, giới hạn bộ nhớ và yêu cầu độ trễ.

Ví dụ, một ứng dụng lưu `N` bản ghi có workload như sau:

| Thao tác | Tỷ lệ giả định | Yêu cầu |
|---|---:|---|
| Tìm theo mã định danh | 70% | Trả về đúng bản ghi |
| Cập nhật trạng thái theo mã | 15% | Không làm mất cập nhật |
| Thêm bản ghi mới | 10% | Không tạo mã trùng |
| Liệt kê theo thời gian | 5% | Có thứ tự tăng dần |

Tỷ lệ trên chỉ là giả định để minh họa. Khi thiết kế hệ thống thật, nên lấy số liệu từ log hoặc phép đo đại diện. Nếu tìm theo mã chiếm phần lớn thao tác, một bảng băm có thể là lựa chọn tốt cho đường truy cập chính. Nhưng yêu cầu liệt kê theo thời gian có thứ tự có thể cần thêm chỉ mục có thứ tự hoặc một cấu trúc khác. Một cấu trúc đơn lẻ không nhất thiết phục vụ mọi truy vấn hiệu quả.

## Bước 2: Xác định các bảo đảm cần thiết

Độ phức tạp không phải tiêu chí duy nhất. Cấu trúc dữ liệu còn phải đáp ứng đúng ngữ nghĩa mà chương trình yêu cầu.

### Có cần duy trì thứ tự không?

Hãy phân biệt các loại thứ tự:

- **Thứ tự chèn:** phần tử được duyệt theo thời điểm thêm vào.
- **Thứ tự khóa:** phần tử được duyệt theo giá trị khóa tăng hoặc giảm.
- **Thứ tự ưu tiên:** phần tử có độ ưu tiên cao nhất được lấy trước.
- **Thứ tự đến trước:** phần tử vào trước được xử lý trước.
- **Không cần thứ tự:** chỉ cần biết một phần tử có tồn tại hay không.

Mảng hoặc danh sách có thể giữ thứ tự chèn. Cây tìm kiếm có thứ tự giữ thứ tự khóa. Heap cho phép lấy phần tử ưu tiên nhưng không hỗ trợ duyệt toàn bộ theo thứ tự đã sắp xếp trong thời gian tuyến tính. Queue bảo đảm FIFO (vào trước, ra trước), còn stack bảo đảm LIFO (vào sau, ra trước).

### Có cho phép khóa trùng không?

Nếu nhiều bản ghi có cùng khóa, cấu trúc cần định nghĩa rõ cách xử lý:

- Từ chối khóa trùng.
- Ghi đè giá trị cũ.
- Lưu nhiều giá trị trong cùng khóa.
- Xem mỗi bản ghi là một mục riêng và bổ sung thành phần phân biệt.

Bảng băm thường ánh xạ một khóa tới một giá trị, nhưng giá trị đó có thể là danh sách các bản ghi. Cây tìm kiếm có thể lưu khóa trùng bằng cách gắn bộ đếm, danh sách giá trị hoặc khóa phụ. Không nên để hành vi khóa trùng phụ thuộc vào chi tiết cài đặt ngoài ý muốn.

### Có cần truy vấn khoảng hoặc tìm phần tử gần nhất không?

Tìm chính xác một khóa và tìm tất cả khóa trong đoạn `[a, b]` là hai yêu cầu khác nhau. Bảng băm phù hợp với tìm kiếm chính xác theo khóa; cây tìm kiếm có thứ tự phù hợp hơn khi cần lấy khóa kế tiếp, khóa trước đó, phần tử nhỏ nhất/lớn nhất hoặc một khoảng.

### Cần bảo đảm thời gian nào?

Khi đọc bảng độ phức tạp, hãy xem rõ đó là:

- **Trường hợp xấu nhất:** giới hạn chi phí cho mọi đầu vào hợp lệ.
- **Trung bình hoặc kỳ vọng:** phụ thuộc giả định về dữ liệu, hàm băm hoặc phân bố truy cập.
- **Khấu hao (amortized):** chi phí trung bình trên một chuỗi thao tác, dù một thao tác riêng lẻ có thể đắt.
- **Độ trễ thực tế:** bao gồm cache miss, cấp phát bộ nhớ, I/O, tranh chấp khóa và chi phí runtime.

Ví dụ, thêm phần tử vào mảng động thường là `O(1)` khấu hao. Khi mảng đầy, một lần thêm có thể phải cấp phát vùng mới và sao chép `n` phần tử, tốn `O(n)`. Nếu yêu cầu giới hạn thời gian cho từng thao tác riêng lẻ, cần cân nhắc đặc tính này.

### Có cần an toàn khi truy cập đồng thời không?

Nếu nhiều luồng cùng đọc và ghi, phải xác định thao tác nào cần nguyên tử và bất biến nào phải được bảo vệ. Một cấu trúc nhanh trong môi trường một luồng có thể không an toàn khi nhiều luồng truy cập. Có thể cần mutex, khóa theo vùng, cấu trúc concurrent chuyên dụng hoặc phân chia dữ liệu theo shard.

## Bước 3: Ghép thao tác với cấu trúc dữ liệu

Bảng sau tóm tắt các lựa chọn phổ biến. Độ phức tạp giả định cấu trúc đã được xây dựng và không tính chi phí I/O ngoài bộ nhớ, trừ khi được nêu riêng.

| Cấu trúc | Truy cập/tìm kiếm chủ đạo | Thêm/xóa | Bảo đảm nổi bật | Đánh đổi chính |
|---|---|---|---|---|
| Mảng tĩnh | Theo chỉ số `O(1)`; tìm không có chỉ mục `O(n)` | Chèn/xóa giữa `O(n)` | Thứ tự vị trí, lưu liên tiếp | Kích thước cố định; dịch chuyển phần tử |
| Mảng động | Theo chỉ số `O(1)`; tìm tuyến tính `O(n)` | Thêm cuối `O(1)` khấu hao; chèn giữa `O(n)` | Truy cập ngẫu nhiên nhanh, locality tốt | Có thể cấp phát và sao chép khi mở rộng |
| Danh sách liên kết | Tìm vị trí `O(n)` | Chèn/xóa `O(1)` khi đã có nút/vị trí và quyền truy cập phù hợp | Thêm/xóa cục bộ không cần dịch chuyển phần tử | Tốn bộ nhớ con trỏ, locality kém |
| Stack | Đỉnh `O(1)` | Push/pop `O(1)` | LIFO | Chỉ truy cập đầu stack |
| Queue | Đầu/cuối `O(1)` với triển khai phù hợp | Enqueue/dequeue `O(1)` | FIFO | Không hỗ trợ truy cập tùy ý hiệu quả |
| Bảng băm | Tìm theo khóa `O(1)` kỳ vọng | Thêm/xóa `O(1)` kỳ vọng | Tra cứu chính xác theo khóa | Không duy trì thứ tự; trường hợp xấu có thể `O(n)` |
| Cây tìm kiếm cân bằng | Tìm, min/max, predecessor/successor `O(log n)` | Thêm/xóa `O(log n)` | Thứ tự khóa và truy vấn khoảng | Nhiều liên kết, cân bằng và cấp phát nút |
| Heap | Xem cực trị `O(1)` | Thêm/lấy cực trị `O(log n)` | Lấy min hoặc max hiệu quả | Không hỗ trợ tìm tùy ý hoặc duyệt có thứ tự hiệu quả |
| Đồ thị | Phụ thuộc biểu diễn và thuật toán | Thêm đỉnh/cạnh tùy biểu diễn | Mô hình quan hệ và đường đi | Chi phí phụ thuộc số đỉnh, cạnh và loại truy vấn |

Bảng là điểm khởi đầu, không phải thay thế cho việc phân tích hợp đồng cụ thể. Chẳng hạn, xóa một phần tử trong danh sách liên kết chỉ `O(1)` khi đã có con trỏ tới nút cần xóa và có đủ thông tin để sửa liên kết. Nếu chỉ biết giá trị cần xóa, vẫn phải tìm nút trước, nên tổng thời gian là `O(n)`.

## Mảng và danh sách liên kết: truy cập hay cập nhật cục bộ?

### Chọn mảng khi truy cập theo chỉ số và duyệt là chủ đạo

Mảng lưu phần tử ở các vị trí liên tiếp. Địa chỉ phần tử thứ `i` có thể tính trực tiếp từ địa chỉ đầu, chỉ số và kích thước phần tử. Vì vậy, truy cập theo chỉ số là `O(1)`.

Dữ liệu liên tiếp cũng tận dụng tốt cache CPU: khi đọc một phần tử, các phần tử lân cận có thể đã nằm trong cache line. Điều này làm mảng thường nhanh trong thực tế khi duyệt tuần tự, ngay cả khi một số thao tác có cùng độ phức tạp Big-O với cấu trúc khác.

Chọn mảng hoặc mảng động khi:

- Cần truy cập ngẫu nhiên theo chỉ số.
- Thường duyệt phần lớn dữ liệu.
- Số phần tử tương đối ổn định hoặc có thể dự trù dung lượng.
- Muốn giảm cấp phát riêng lẻ và tận dụng locality.

### Chọn danh sách liên kết khi thao tác cục bộ là chủ đạo

Danh sách liên kết lưu mỗi phần tử trong một nút có con trỏ tới nút khác. Chèn hoặc xóa tại vị trí đã biết chỉ cần thay đổi một số liên kết, không phải dịch chuyển cả đoạn phần tử.

Chọn danh sách liên kết khi:

- Có sẵn con trỏ/iterator tới vị trí cần chèn hoặc xóa.
- Số phần tử thay đổi thường xuyên và việc dịch chuyển phần tử là bất lợi.
- Không cần truy cập theo chỉ số thường xuyên.

Không nên chọn danh sách liên kết chỉ vì chèn/xóa có `O(1)`. Nếu mỗi lần chèn phải tìm vị trí bằng cách duyệt từ đầu, tổng thao tác vẫn `O(n)`. Mỗi nút còn cần bộ nhớ cho con trỏ và có thể gây cache miss khi duyệt.

## Stack và queue: chọn theo thứ tự xử lý

Stack và queue là các cấu trúc giới hạn cách lấy phần tử để cung cấp một quy tắc xử lý rõ ràng.

### Stack cho LIFO

Stack phù hợp với:

- Ngăn xếp lời gọi hàm và quản lý trạng thái quay lui.
- Undo/redo khi thao tác mới nhất được hoàn tác trước.
- Duyệt sâu (DFS) và xử lý biểu thức.
- Theo dõi dấu ngoặc hoặc trạng thái lồng nhau.

Nếu chỉ cần thao tác ở đỉnh, mảng động hoặc danh sách liên kết đều có thể triển khai stack. Mảng động thường có locality tốt; danh sách liên kết tránh sao chép khi mở rộng nhưng có thêm cấp phát nút.

### Queue cho FIFO

Queue phù hợp với:

- Hàng đợi yêu cầu đến theo thứ tự.
- Bộ đệm producer-consumer.
- BFS trên đồ thị.
- Lập lịch công việc theo thứ tự đến.

Một queue có thể dùng mảng vòng (circular buffer) để tận dụng vùng nhớ cố định hoặc mảng động để mở rộng. Khi dùng mảng vòng, hai chỉ số `head` và `tail` di chuyển theo modulo dung lượng; cần phân biệt trạng thái đầy và rỗng bằng bộ đếm hoặc quy ước chừa một ô.

Nếu yêu cầu xử lý theo mức ưu tiên, queue FIFO thông thường không phù hợp; hãy xem xét heap hoặc hàng đợi ưu tiên.

## Bảng băm và cây có thứ tự: tìm chính xác hay truy vấn theo khoảng?

### Bảng băm cho tra cứu theo khóa

Bảng băm dùng hàm băm chuyển khóa thành chỉ số bucket. Với hàm băm phân bố tốt và hệ số tải được kiểm soát, tìm kiếm, thêm và xóa có thời gian `O(1)` kỳ vọng.

Phù hợp khi:

- Cần kiểm tra một khóa có tồn tại không.
- Cần ánh xạ ID sang bản ghi.
- Cần đếm tần suất hoặc gom nhóm theo khóa.
- Không cần duyệt theo thứ tự khóa.

Cần xử lý va chạm (collision), chọn chính sách chaining hoặc open addressing, và resize khi hệ số tải vượt ngưỡng. Thời gian xấu nhất của một thao tác có thể là `O(n)`. Hiệu năng còn phụ thuộc chất lượng hàm băm, phân bố khóa và chi phí so sánh khóa.

### Cây tìm kiếm cân bằng cho thứ tự

Cây tìm kiếm cân bằng như AVL hoặc Red-Black tree giữ các khóa theo thứ tự và giới hạn chiều cao ở `O(log n)`. Tìm kiếm, thêm, xóa, tìm min/max và truy vấn successor/predecessor đều có thể thực hiện trong `O(log n)`.

Phù hợp khi:

- Cần liệt kê khóa theo thứ tự.
- Cần tìm phần tử nhỏ nhất/lớn nhất hoặc gần một khóa.
- Cần truy vấn khoảng `[a, b]`.
- Cần duy trì thứ tự khi dữ liệu liên tục được cập nhật.

Nếu lấy `k` phần tử liên tiếp theo thứ tự từ cây cân bằng, chi phí thường có dạng `O(log n + k)`: định vị phần tử đầu rồi đi qua các phần tử kế tiếp.

Bảng băm và cây có thứ tự có thể cùng tồn tại nếu hệ thống cần cả tra cứu chính xác nhanh và duyệt theo thứ tự. Tuy nhiên, phải duy trì hai chỉ mục nhất quán khi thêm, xóa hoặc cập nhật bản ghi, làm tăng bộ nhớ và chi phí ghi.

## Heap: khi phần tử ưu tiên mới là trọng tâm

Heap là cấu trúc thỏa mãn quan hệ ưu tiên giữa cha và con. Với min-heap, khóa ở nút cha không lớn hơn khóa của các nút con; gốc là phần tử nhỏ nhất. Max-heap áp dụng chiều ngược lại.

Heap phù hợp khi cần:

- Lấy công việc có độ ưu tiên cao nhất/thấp nhất.
- Lập lịch sự kiện theo thời điểm gần nhất.
- Duy trì top-k trong luồng dữ liệu.
- Dùng trong Dijkstra hoặc Prim với hàng đợi ưu tiên.

Các thao tác điển hình:

- Xem phần tử cực trị ở gốc: `O(1)`.
- Thêm phần tử: `O(log n)`.
- Lấy phần tử cực trị: `O(log n)`.
- Xây heap từ mảng: `O(n)` bằng bottom-up heapify.

Heap không giữ toàn bộ phần tử theo thứ tự. Nếu cần lấy mọi phần tử tăng dần, có thể lặp thao tác extract-min, tổng chi phí `O(n log n)`. Nếu cần tìm một khóa bất kỳ, heap thường phải quét `O(n)` phần tử.

## Đồ thị: chọn biểu diễn theo mật độ và truy vấn

Đồ thị mô hình hóa quan hệ giữa các đỉnh. Cách biểu diễn ảnh hưởng trực tiếp tới chi phí duyệt láng giềng và kiểm tra cạnh.

### Danh sách kề

Mỗi đỉnh lưu danh sách các đỉnh kề. Với `V` đỉnh và `E` cạnh, bộ nhớ là `O(V + E)` (với đồ thị vô hướng, mỗi cạnh thường được lưu ở hai danh sách).

Phù hợp với đồ thị thưa, khi mỗi đỉnh chỉ kết nối với một phần nhỏ các đỉnh còn lại. Duyệt tất cả láng giềng của một đỉnh tốn thời gian tỷ lệ với bậc của đỉnh đó.

### Ma trận kề

Ma trận `V × V` lưu thông tin có cạnh hay không giữa từng cặp đỉnh. Bộ nhớ là `O(V²)`, kiểm tra một cạnh là `O(1)`.

Phù hợp với đồ thị dày hoặc bài toán thường xuyên hỏi có cạnh giữa hai đỉnh hay không, khi `V` đủ nhỏ để lưu ma trận.

| Truy vấn | Danh sách kề | Ma trận kề |
|---|---:|---:|
| Bộ nhớ | `O(V + E)` | `O(V²)` |
| Kiểm tra cạnh `(u, v)` | Thường `O(deg(u))` nếu không có chỉ mục phụ | `O(1)` |
| Duyệt láng giềng của `u` | `O(deg(u))` | `O(V)` |
| Phù hợp | Đồ thị thưa | Đồ thị dày hoặc cần kiểm tra cạnh liên tục |

Nếu cần cả kiểm tra cạnh nhanh và duyệt láng giềng hiệu quả, có thể dùng thêm tập hợp hoặc bảng băm cho danh sách kề, đổi lại tốn bộ nhớ phụ.

## Ví dụ lựa chọn theo bài toán

### Quản lý sản phẩm

Yêu cầu: tìm sản phẩm theo mã, cập nhật tồn kho và liệt kê theo giá.

- Bảng băm ánh xạ mã sản phẩm tới bản ghi, phục vụ tra cứu chính xác.
- Cây có thứ tự theo giá hỗ trợ lấy sản phẩm trong một khoảng giá.
- Bản ghi sản phẩm có thể lưu riêng; hai chỉ mục giữ tham chiếu tới cùng bản ghi.

Khi cập nhật giá hoặc xóa sản phẩm, cần cập nhật cả hai chỉ mục. Nếu một bước thành công và bước còn lại thất bại, dữ liệu sẽ không nhất quán. Có thể dùng transaction, khóa phù hợp hoặc thiết kế thao tác cập nhật có khả năng rollback.

### Bộ lập lịch công việc

Yêu cầu: luôn lấy công việc có thời hạn gần nhất.

Một min-heap theo thời hạn là lựa chọn phù hợp: xem công việc gần nhất trong `O(1)`, thêm và lấy công việc trong `O(log n)`. Nếu cần hủy công việc bất kỳ theo ID, heap cơ bản không hỗ trợ tìm ID nhanh. Có thể kết hợp bảng băm ánh xạ ID tới vị trí trong heap và cập nhật vị trí khi hoán đổi, hoặc dùng cấu trúc khác có hỗ trợ xóa theo khóa.

### Duyệt mạng xã hội

Yêu cầu: từ một người dùng, tìm những người có thể tiếp cận trong vài bước.

Đồ thị với danh sách kề thường phù hợp khi mỗi người chỉ kết nối với một phần nhỏ tổng số người dùng. BFS dùng queue để duyệt theo số cạnh ngắn nhất trong đồ thị không trọng số. Nếu mạng rất dày hoặc cần kiểm tra cạnh liên tục trên tập đỉnh vừa phải, ma trận kề có thể hợp lý hơn.

## Đánh giá độ phức tạp và chi phí thực tế

### Không chỉ nhìn vào Big-O

Hai cấu trúc đều có thể có thao tác `O(1)` nhưng tốc độ thực tế khác nhau vì:

- Số lần cấp phát bộ nhớ.
- Số lần truy cập con trỏ và cache miss.
- Dung lượng metadata trên mỗi phần tử.
- Khả năng duyệt tuần tự.
- Chi phí hash hoặc so sánh khóa.
- Chi phí đồng bộ khi nhiều luồng cùng truy cập.

Mảng thường tận dụng cache tốt hơn danh sách liên kết. Bảng băm có thể rất nhanh khi tải thấp nhưng cần bộ nhớ trống để giảm va chạm. Cây cân bằng có chi phí con trỏ và cân bằng nhưng duy trì thứ tự. Heap dùng mảng liên tiếp nên locality tốt, nhưng chỉ cung cấp thứ tự ưu tiên ở gốc.

### Tính cả bộ nhớ

Với `n` phần tử, không chỉ tính bộ nhớ payload. Hãy tính thêm:

- Con trỏ hoặc tham chiếu ở mỗi nút.
- Dung lượng chưa sử dụng trong mảng động.
- Bucket rỗng và metadata của bảng băm.
- Con trỏ cha/con và thông tin cân bằng trong cây.
- Khóa, chỉ số phụ hoặc bản sao dữ liệu.
- Buffer và cấu trúc đồng bộ.

Nếu dữ liệu rất lớn, chênh lệch vài byte trên mỗi phần tử có thể trở thành đáng kể.

### Phân biệt chi phí trung bình và khấu hao

Mảng động thường có thao tác thêm cuối `O(1)` khấu hao vì việc mở rộng hiếm khi xảy ra. Bảng băm cũng có thể cần resize và phân phối lại các bucket. Khi báo cáo hiệu năng, cần nêu rõ một thao tác riêng lẻ có thể tốn `O(n)` dù chi phí trung bình trên chuỗi thao tác nhỏ hơn.

Nếu ứng dụng có yêu cầu độ trễ nghiêm ngặt cho từng request, cần đo cả phân vị cao (p95, p99) và thời gian ở tình huống resize hoặc cấp phát lớn, không chỉ thông lượng trung bình.

## Quy trình thiết kế có thể áp dụng

1. **Viết các thao tác chính:** liệt kê truy vấn, cập nhật, chèn, xóa và duyệt.
2. **Ước lượng tỷ lệ và quy mô:** dùng dữ liệu thực tế hoặc kịch bản tải có cơ sở.
3. **Ghi rõ hợp đồng:** thứ tự, khóa trùng, tính nhất quán, giới hạn độ trễ và truy cập đồng thời.
4. **Loại bỏ lựa chọn không đáp ứng:** ví dụ, không dùng heap làm chỉ mục truy vấn khoảng có thứ tự.
5. **So sánh các ứng viên còn lại:** phân tích thời gian, bộ nhớ, locality, chi phí cập nhật và độ phức tạp triển khai.
6. **Xây dựng phiên bản đơn giản:** ưu tiên cấu trúc dễ kiểm chứng khi hiệu năng đáp ứng yêu cầu.
7. **Đo bằng workload đại diện:** theo dõi thông lượng, độ trễ, bộ nhớ và các thao tác chậm bất thường.
8. **Chỉ tối ưu điểm nghẽn đã đo:** cân nhắc chỉ mục phụ, cấu trúc kết hợp, cache hoặc khóa từng vùng khi có bằng chứng.

### Checklist trước khi chốt lựa chọn

- [ ] Tôi biết thao tác nào được thực hiện nhiều nhất.
- [ ] Tôi biết quy mô dữ liệu hiện tại và dự kiến.
- [ ] Tôi đã xác định có cần thứ tự, khóa duy nhất hay truy vấn khoảng không.
- [ ] Tôi hiểu độ phức tạp là worst-case, expected hay amortized.
- [ ] Tôi đã tính bộ nhớ phụ và chi phí cấp phát.
- [ ] Tôi đã xem xét mẫu truy cập và cache locality.
- [ ] Tôi đã xác định cách đồng bộ nếu có nhiều luồng.
- [ ] Tôi đã kiểm tra bằng workload đại diện.

## Kết luận

Lựa chọn cấu trúc dữ liệu bắt đầu từ phép toán chủ đạo và các bảo đảm mà chương trình cần. Mảng phù hợp với truy cập theo chỉ số và duyệt tuần tự; danh sách liên kết phù hợp với cập nhật cục bộ khi đã biết vị trí; stack và queue mã hóa thứ tự xử lý; bảng băm tối ưu tra cứu chính xác theo khóa; cây giữ thứ tự và hỗ trợ truy vấn khoảng; heap phục vụ lấy phần tử ưu tiên; đồ thị biểu diễn quan hệ và đường đi.

Sau khi xác định yêu cầu, hãy so sánh độ phức tạp thời gian, bộ nhớ, locality, chi phí cập nhật và mức độ đồng bộ. Một lựa chọn tốt là cấu trúc đáp ứng đúng hợp đồng với chi phí phù hợp cho workload thực tế, đồng thời đủ đơn giản để duy trì và kiểm chứng.
