# Dữ liệu, quan hệ giữa dữ liệu và các phép toán cần hỗ trợ

Một cấu trúc dữ liệu không chỉ là nơi đặt các giá trị. Nó còn quy định **cách biểu diễn mối quan hệ giữa các giá trị**, **những thao tác có thể thực hiện** và **chi phí** của các thao tác đó. Muốn chọn đúng cấu trúc dữ liệu, trước hết phải hiểu bài toán đang lưu gì, các phần tử liên hệ với nhau ra sao và hệ thống thường xuyên cần làm gì với chúng.

Đây là nền tảng để tiếp tục học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Các cấu trúc ấy giải quyết những nhu cầu khác nhau về thứ tự, tra cứu, cập nhật, ưu tiên và kết nối. Tính đúng đắn phụ thuộc vào **bất biến** (điều kiện luôn phải được duy trì); hiệu năng phụ thuộc vào độ phức tạp **thời gian** và **bộ nhớ**.

## 1. Ba câu hỏi trước khi chọn cấu trúc dữ liệu

Giả sử xây dựng ứng dụng quản lý công việc. Một công việc có thể mang mã `T2`, tiêu đề "Xây dựng API", mức ưu tiên `2` và trạng thái `todo`. Các công việc cũng có thể phụ thuộc lẫn nhau: chỉ được bắt đầu kiểm thử sau khi hoàn tất API.

Ta cần tách ba vấn đề:

| Câu hỏi | Ý nghĩa | Ví dụ trong ứng dụng công việc |
| --- | --- | --- |
| **Dữ liệu là gì?** | Xác định các thực thể, thuộc tính, kiểu giá trị và danh tính. | Công việc có `id`, `title`, `priority`, `status`. |
| **Các dữ liệu liên hệ thế nào?** | Xác định thứ tự, quan hệ chứa, phụ thuộc, kết nối hoặc ánh xạ khóa–giá trị. | `T1` phải hoàn thành trước `T2`; nhiều công việc thuộc một dự án. |
| **Cần hỗ trợ phép toán nào?** | Xác định hành động, tần suất, yêu cầu đúng đắn và chi phí chấp nhận được. | Tìm công việc theo ID, thêm công việc, lấy việc ưu tiên cao nhất, liệt kê các việc phụ thuộc. |

**Cùng một tập dữ liệu có thể cần nhiều cấu trúc phối hợp.** Ví dụ, bảng băm để tra nhanh theo ID và heap để lấy việc ưu tiên nhất. Không có một cấu trúc luôn tối ưu cho mọi phép toán.

## 2. Hiểu đúng về dữ liệu

**Dữ liệu** là biểu diễn có cấu trúc của thông tin mà chương trình có thể lưu trữ và xử lý. Ở mức cơ bản có các giá trị như số nguyên, số thực, chuỗi, boolean; ở mức ứng dụng, chúng được nhóm thành bản ghi, đối tượng hoặc thực thể.

Ví dụ một bản ghi công việc:

```json
{
  "id": "T2",
  "title": "Xây dựng API",
  "priority": 2,
  "status": "todo"
}
```

Khi mô hình hóa dữ liệu, cần xác định rõ:

- **Định danh:** `id` có duy nhất không? Hai bản ghi cùng tiêu đề là hai công việc hay một? Khóa định danh giúp phân biệt *hai thực thể* với *hai giá trị giống nhau*.
- **Kiểu và miền giá trị:** `priority` có thể nhận các mức nào? `status` chỉ có `todo`, `doing`, `done` hay có thêm trạng thái khác?
- **Quy mô:** Hệ thống lưu hàng chục, hàng triệu hay hàng tỷ phần tử? Số lượng có thay đổi thường xuyên không?
- **Vòng đời:** Phần tử được tạo, sửa, xóa, lưu lâu dài hay chỉ tồn tại tạm trong quá trình tính toán?
- **Trùng lặp và rỗng:** Có cho phép hai giá trị bằng nhau? Có thể chưa có công việc nào? Có thể thiếu một thuộc tính không?

Một chuỗi ID trong danh sách và một công việc đầy đủ có thể cùng được gọi là "dữ liệu", nhưng chúng phục vụ hai mục đích khác nhau. Nhiều thuật toán chỉ cần lưu **tham chiếu/ID** đến thực thể để tránh sao chép toàn bộ bản ghi.

### Dữ liệu logic và cách lưu vật lý

Ở mức **logic**, ta mô tả "một tập công việc" hoặc "mạng phụ thuộc giữa các công việc". Ở mức **cài đặt**, ta chọn mảng, các nút liên kết, bảng băm hay danh sách kề để lưu biểu diễn ấy.

Hai cách cài đặt có thể biểu diễn cùng một mô hình logic nhưng cho chi phí thao tác khác nhau. Chẳng hạn, tập công việc có thể lưu trong mảng để duyệt tuần tự nhanh, hoặc trong bảng băm với khóa `id` để tra cứu nhanh. Vì vậy, **mô hình dữ liệu** cần được làm rõ trước **lựa chọn cấu trúc dữ liệu**.

## 3. Quan hệ giữa các phần tử dữ liệu

Một tập giá trị tự thân chưa cho biết phần tử nào đứng trước, thuộc về hay kết nối với phần tử nào. Quan hệ chính là phần tổ chức dữ liệu để phản ánh quy tắc bài toán.

| Dạng quan hệ | Cách hiểu | Cấu trúc thường dùng | Trường hợp phù hợp |
| --- | --- | --- | --- |
| **Tuần tự / có vị trí** | Phần tử có thứ tự và có thể có chỉ số. | Mảng, danh sách liên kết | Danh sách kết quả tìm kiếm, chuỗi sự kiện. |
| **Vào sau ra trước (LIFO)** | Phần tử thêm gần nhất được lấy trước. | Stack | Hoàn tác, duyệt sâu, ngăn xếp lời gọi. |
| **Vào trước ra trước (FIFO)** | Phần tử vào hàng đợi trước được lấy trước. | Queue | Xử lý yêu cầu theo lượt, duyệt rộng. |
| **Khóa → giá trị** | Một khóa xác định giá trị cần truy xuất. | Bảng băm, cây tìm kiếm | Tra cứu người dùng hoặc công việc theo ID. |
| **Cha – con** | Một nút thuộc cấu trúc phân cấp; trong cây, nút (trừ gốc) có một cha. | Cây | Danh mục, cây thư mục, cây biểu thức. |
| **Ưu tiên** | Thứ tự xử lý dựa trên tiêu chí so sánh, không nhất thiết theo lúc thêm. | Heap, hàng đợi ưu tiên | Lập lịch, chọn giá trị nhỏ/lớn nhất. |
| **Kết nối tổng quát** | Các đỉnh có các cạnh giữa chúng, có thể có hướng, chu trình hoặc nhiều đường đi. | Đồ thị | Mạng đường, mạng xã hội, quan hệ phụ thuộc. |

Cần phân biệt **thứ tự** với **ưu tiên**. Một danh sách được sắp xếp theo điểm có thứ tự toàn phần; heap chỉ bảo đảm phần tử ở gốc có độ ưu tiên cực trị theo quy tắc heap, không bảo đảm mọi phần tử bên trong đã được sắp xếp.

### Ví dụ: quan hệ phụ thuộc công việc

Xét quy tắc `A → B`: công việc `A` phải hoàn thành trước khi bắt đầu `B`.

```mermaid
flowchart LR
    T1["T1: Phân tích yêu cầu"] --> T2["T2: Xây dựng API"]
    T2 --> T3["T3: Kiểm thử"]
    T2 --> T4["T4: Viết tài liệu"]
    T3 --> T5["T5: Phát hành"]
    T4 --> T5
```

Đây là một **đồ thị có hướng**. `T5` có *hai* điều kiện tiên quyết (`T3` và `T4`), nên mô hình cây cha–con đơn giản không biểu diễn trung thực mọi quan hệ này. Nếu quy tắc bài toán không cho phép phụ thuộc vòng tròn, đồ thị phải **không có chu trình có hướng** (DAG).

Ví dụ biểu diễn bằng danh sách các điều kiện tiên quyết:

```python
depends_on = {
    "T1": set(),
    "T2": {"T1"},
    "T3": {"T2"},
    "T4": {"T2"},
    "T5": {"T3", "T4"},
}

completed = {"T1", "T2", "T3"}

def can_start(task_id):
    return depends_on[task_id].issubset(completed)

print(can_start("T4"))  # True
print(can_start("T5"))  # False: T4 chưa hoàn thành
```

`dict` ánh xạ ID công việc tới tập các ID tiên quyết; `set` giúp kiểm tra thành viên hiệu quả trong điều kiện thông thường. Ví dụ này giả định `task_id` tồn tại và dữ liệu phụ thuộc đã hợp lệ. Nếu thêm hoặc xóa công việc, chương trình còn phải kiểm tra tham chiếu và chu trình.

### Quan hệ logic không quyết định duy nhất cấu trúc lưu trữ

Một đồ thị có thể được lưu bằng **danh sách kề** hoặc **ma trận kề**:

- Danh sách kề lưu các hàng xóm của từng đỉnh, thường cần `O(V + E)` bộ nhớ với `V` đỉnh và `E` cạnh.
- Ma trận kề lưu một ô cho mỗi cặp đỉnh, cần `O(V²)` bộ nhớ nhưng kiểm tra có cạnh giữa hai đỉnh bằng truy cập ô ma trận trong `O(1)`.

Nếu đồ thị thưa, danh sách kề thường tiết kiệm bộ nhớ; nếu đồ thị dày và truy vấn tồn tại cạnh rất nhiều, ma trận kề có thể phù hợp. Một quan hệ logic có nhiều biểu diễn vật lý, mỗi biểu diễn ưu tiên các phép toán khác nhau.

## 4. Phép toán cần hỗ trợ: từ câu hỏi nghiệp vụ đến thao tác cụ thể

Khi thiết kế, đừng dừng ở yêu cầu chung chung như "quản lý công việc". Hãy chuyển nó thành các **phép toán có đầu vào và kết quả rõ ràng**.

| Nhóm phép toán | Câu hỏi phải trả lời | Ví dụ |
| --- | --- | --- |
| **Truy cập** (`access`) | Có cần lấy phần tử tại một vị trí? | Lấy bản ghi ở chỉ số `i`. |
| **Tra cứu** (`lookup/search`) | Tìm theo khóa hay theo điều kiện? | Tìm công việc có `id = T2`. |
| **Chèn / thêm** (`insert`) | Thêm ở cuối, đầu, vị trí bất kỳ hay theo thứ tự? | Thêm công việc mới vào danh sách. |
| **Xóa** (`delete/remove`) | Xóa theo khóa, vị trí hay nút đã biết? | Xóa công việc `T3`. |
| **Cập nhật** (`update`) | Giá trị đổi có ảnh hưởng thứ tự, chỉ mục, ưu tiên? | Thay mức ưu tiên từ `3` thành `1`. |
| **Duyệt / lọc** (`traverse/filter`) | Cần xét tất cả phần tử hay chỉ một nhánh? | Liệt kê mọi việc chưa hoàn tất. |
| **Thứ tự / phạm vi** (`sort/range`) | Có cần thứ tự tăng dần, giảm dần, truy vấn trong khoảng? | Các việc có hạn chót trong tuần. |
| **Lấy cực trị** (`min/max`, `peek`) | Có cần lấy phần tử ưu tiên nhất liên tục? | Lấy công việc có mức ưu tiên cao nhất. |
| **Đẩy / lấy đỉnh** (`push/pop`) | Có cần đúng ngữ nghĩa LIFO? | Hoàn tác bước chỉnh sửa cuối cùng. |
| **Vào / ra hàng đợi** (`enqueue/dequeue`) | Có cần đúng ngữ nghĩa FIFO? | Xử lý các tác vụ theo thứ tự nhận. |
| **Lân cận / đường đi** (`neighbors/reachability`) | Các nút nào liên quan? Có đường từ `A` tới `B`? | Liệt kê việc bị ảnh hưởng nếu `T2` trễ. |

**Đặc tả phép toán** nên gồm: tiền điều kiện, kết quả kỳ vọng, trường hợp lỗi, ảnh hưởng đến dữ liệu và bất biến phải giữ sau khi thực hiện. Ví dụ:

> `add_task(id, title)` chỉ thành công nếu `id` chưa tồn tại; sau khi thêm, mỗi ID vẫn xác định đúng một công việc. Nếu ID trùng, phép toán phải báo lỗi hoặc áp dụng chính sách cập nhật đã được chỉ định.

**Tần suất thao tác cũng quan trọng.** Nếu 90% yêu cầu là tìm theo ID, tối ưu tra cứu thường đáng giá hơn tối ưu duyệt có sắp thứ tự. Ngược lại, nếu hệ thống liên tục xuất danh sách theo hạn chót, cách tổ chức thứ tự hoặc chỉ mục phụ có thể ảnh hưởng lớn đến hiệu năng.

## 5. Bất biến: điều giúp thao tác giữ dữ liệu đúng

**Bất biến của cấu trúc dữ liệu** là điều kiện phải đúng trước và sau mỗi thao tác công khai hợp lệ. Chúng giúp ta chứng minh một phép toán đúng và phát hiện lỗi khi dữ liệu bị thay đổi.

Ví dụ:

- **Mảng:** các phần tử có vị trí chỉ số hợp lệ từ `0` đến `n - 1`; nếu mảng được công bố là đã sắp xếp thì thứ tự cũng là một bất biến của ứng dụng.
- **Danh sách liên kết:** các con trỏ `next` (và `prev` ở danh sách hai chiều) phải nối đúng các nút; `head`/`tail` phải tương thích với đầu/cuối danh sách.
- **Stack / queue:** thao tác lấy phần tử phải tôn trọng LIFO/FIFO tương ứng; không được lấy từ cấu trúc rỗng mà không có chính sách xử lý.
- **Bảng băm:** cùng một khóa phải có quy tắc băm và so sánh nhất quán; các bản ghi phải nằm ở vị trí có thể tìm lại theo quy tắc xử lý va chạm.
- **Cây tìm kiếm nhị phân:** khóa bên trái nhỏ hơn, bên phải lớn hơn nút hiện tại theo quy tắc so sánh và xử lý khóa trùng đã chọn; thao tác phải bảo toàn điều kiện ấy.
- **Heap cực tiểu:** khóa của cha không lớn hơn khóa của con; vì thế gốc chứa một phần tử có khóa nhỏ nhất.
- **Đồ thị phụ thuộc dạng DAG:** các cạnh phải tham chiếu tới công việc tồn tại và không được tạo chu trình có hướng.

Giả sử `T5` phụ thuộc `T3` và `T4`. Việc đánh dấu `T5` là "sẵn sàng" khi chỉ `T3` hoàn thành vi phạm quy tắc nghiệp vụ, dù cấu trúc lưu trữ vẫn không bị hỏng. Điều này cho thấy có cả **bất biến cấu trúc** (ví dụ liên kết nút hợp lệ) và **bất biến miền bài toán** (ví dụ không bắt đầu khi còn điều kiện tiên quyết).

Khi cập nhật dữ liệu được lưu ở nhiều cấu trúc, phải giữ chúng **đồng bộ**: đổi ưu tiên trong bản ghi nhưng quên cập nhật vị trí tương ứng trong heap có thể khiến kết quả lấy việc ưu tiên nhất sai. Giải pháp có thể là cập nhật cả hai nơi, dùng cơ chế đánh dấu phần tử cũ hết hiệu lực, hoặc chỉ duy trì một nguồn dữ liệu tùy yêu cầu hệ thống.

## 6. Chi phí thời gian và bộ nhớ của phép toán

Ký hiệu `n` là số phần tử đang lưu, `V` là số đỉnh và `E` là số cạnh của đồ thị. Độ phức tạp Big-O mô tả cách chi phí tăng khi kích thước dữ liệu tăng; nó không trực tiếp cho biết một thao tác mất bao nhiêu mili giây trên máy cụ thể.

| Cấu trúc / cách lưu | Phép toán nổi bật | Chi phí thường gặp | Điểm cần đánh đổi |
| --- | --- | --- | --- |
| **Mảng động** | Lấy phần tử theo chỉ số; thêm cuối; chèn/xóa ở giữa | Truy cập `O(1)`; thêm cuối `O(1)` **khấu hao**; chèn/xóa giữa `O(n)` | Vùng nhớ tương đối liên tục, duyệt tốt; dịch phần tử khi thay đổi vị trí. |
| **Danh sách liên kết** | Chèn/xóa tại nút khi đã có đủ tham chiếu cần thiết | `O(1)` tại vị trí đã biết; tìm vị trí/truy cập chỉ số `O(n)` | Tốn bộ nhớ con trỏ; không truy cập chỉ số trực tiếp. |
| **Stack / queue** | Thêm và lấy đúng đầu thao tác | `O(1)` với cách cài đặt phù hợp | Tối ưu cho LIFO/FIFO, không thích hợp để tìm ngẫu nhiên. |
| **Bảng băm** | Tìm, thêm, xóa theo khóa | `O(1)` **trung bình/kỳ vọng**; trường hợp xấu có thể `O(n)` | Dùng thêm bộ nhớ; không tự cung cấp thứ tự khóa đã sắp xếp. |
| **Cây tìm kiếm tự cân bằng** | Tìm, thêm, xóa khóa; duyệt theo thứ tự | `O(log n)` cho tìm/thêm/xóa | Phải duy trì cân bằng; có chi phí nút và con trỏ. |
| **Heap nhị phân** | Xem phần tử nhỏ/lớn nhất; thêm; lấy gốc | Xem gốc `O(1)`; thêm/lấy gốc `O(log n)` | Không tìm nhanh một khóa bất kỳ nếu thiếu chỉ mục phụ. |
| **Đồ thị bằng danh sách kề** | Duyệt toàn đồ thị bằng BFS/DFS | `O(V + E)` thời gian; lưu đồ thị `O(V + E)` bộ nhớ | Phù hợp duyệt kết nối, nhưng các truy vấn khác tùy biểu diễn kề. |

Các kết quả này đi kèm giả định cụ thể. Chẳng hạn:

1. Mảng động đôi khi phải cấp phát và sao chép khi tăng dung lượng, nên một lần thêm cuối có thể mất `O(n)`; tính trên chuỗi nhiều lần thêm, chi phí **khấu hao** vẫn thường là `O(1)`.
2. Xóa một nút trong danh sách liên kết chỉ `O(1)` **sau khi đã xác định đúng nút và các liên kết cần sửa**; tìm nút theo giá trị thường vẫn `O(n)`.
3. Bảng băm có thể gặp va chạm khóa, phải tái băm khi tăng kích thước và không bảo đảm `O(1)` trong mọi tình huống.
4. Cây tìm kiếm nhị phân **không cân bằng** có thể suy biến thành chuỗi và khiến tìm/thêm/xóa mất `O(n)`; bảng trên nói về cây tự cân bằng.
5. Đồ thị dùng danh sách kề dạng mảng phải duyệt các hàng xóm để kiểm tra một cạnh; nếu mỗi danh sách kề là tập băm, chi phí kiểm tra cạnh trung bình có thể giảm nhưng cần thêm bộ nhớ.

**Bộ nhớ cũng là một chi phí thiết kế.** Một bảng băm thường cần vùng trống để giảm va chạm; danh sách liên kết cần con trỏ ở mỗi nút; ma trận kề cần `O(V²)` ô ngay cả khi chỉ có ít cạnh. Ngược lại, mảng thường thuận lợi cho tính cục bộ bộ nhớ khi duyệt, nên một giải pháp có cùng Big-O vẫn có thể chạy nhanh hơn trong thực tế.

### Ví dụ so sánh theo nhu cầu

Giả sử có `100.000` công việc và phần lớn yêu cầu tra cứu bằng ID:

- Lưu trong **mảng chưa sắp xếp**: tra cứu bằng cách quét lần lượt mất tối đa `O(n)`.
- Lưu trong **bảng băm theo ID**: tra cứu thường đạt `O(1)` trung bình với hàm băm và hệ số tải phù hợp.
- Lưu trong **mảng đã sắp theo ID**: tìm kiếm nhị phân đạt `O(log n)`, nhưng thêm công việc và giữ mảng có thứ tự có thể mất `O(n)` do dịch phần tử.
- Lưu trong **cây tìm kiếm tự cân bằng**: tìm và duy trì thứ tự đều ở mức `O(log n)`; phù hợp nếu thường xuyên cần duyệt khóa theo thứ tự hoặc truy vấn phạm vi.

Nếu cùng lúc thường xuyên cần lấy công việc có ưu tiên cao nhất, có thể bổ sung heap. Tuy nhiên, mỗi lần thêm, xóa hoặc đổi ưu tiên sẽ đòi hỏi cập nhật cả chỉ mục theo ID lẫn cấu trúc ưu tiên, nên chi phí ghi và tính nhất quán cần được tính vào thiết kế.

## 7. Ví dụ thiết kế kết hợp: hệ thống quản lý công việc

Từ ba câu hỏi ban đầu, ta có thể xây dựng một thiết kế từng bước.

**Dữ liệu cần lưu:** một công việc có ID duy nhất, tiêu đề, trạng thái, mức ưu tiên, hạn chót; các công việc được thêm và thay đổi trong thời gian sử dụng.

**Quan hệ cần lưu:** công việc thuộc dự án; công việc này có thể là điều kiện tiên quyết của công việc khác; các việc sẵn sàng có thể chờ xử lý theo thứ tự nhận hoặc mức ưu tiên.

**Phép toán thường gặp:** tìm theo ID, đổi trạng thái, trả danh sách việc bị ảnh hưởng bởi một việc chậm tiến độ, lấy việc sẵn sàng tiếp theo, liệt kê việc theo hạn chót.

| Nhu cầu | Cách biểu diễn ban đầu | Lý do |
| --- | --- | --- |
| Tra cứu công việc bằng ID | Bảng băm `tasks_by_id` | Tìm theo khóa nhanh trong trường hợp thông thường. |
| Biết các công việc phụ thuộc | Đồ thị có hướng bằng danh sách kề | Biểu diễn được nhiều quan hệ phụ thuộc và hỗ trợ duyệt. |
| Xử lý việc theo thứ tự đến | Queue | Bảo đảm FIFO. |
| Luôn chọn việc ưu tiên nhất | Heap | Xem phần tử cực trị nhanh, thêm/lấy với `O(log n)`. |
| Xem tất cả công việc theo hạn chót | Sắp xếp khi cần hoặc duy trì cấu trúc có thứ tự | Chọn theo số lần đọc, số lần cập nhật và yêu cầu truy vấn phạm vi. |

Ví dụ nhỏ sau minh họa phép toán **liệt kê công việc bị ảnh hưởng trực tiếp hoặc gián tiếp** từ một công việc. Danh sách kề chứa cạnh từ việc tiên quyết tới việc phụ thuộc; queue hỗ trợ duyệt rộng (BFS), còn set tránh thăm lại một công việc:

```python
from collections import deque

tasks_by_id = {
    "T1": "Phân tích yêu cầu",
    "T2": "Xây dựng API",
    "T3": "Kiểm thử",
    "T4": "Viết tài liệu",
    "T5": "Phát hành",
}

dependents = {
    "T1": {"T2"},
    "T2": {"T3", "T4"},
    "T3": {"T5"},
    "T4": {"T5"},
    "T5": set(),
}

def affected_tasks(start_id):
    if start_id not in tasks_by_id:
        raise KeyError(start_id)

    visited = {start_id}
    queue = deque([start_id])

    while queue:
        current = queue.popleft()
        for next_id in dependents[current]:
            if next_id not in visited:
                visited.add(next_id)
                queue.append(next_id)

    return visited - {start_id}

print(sorted(affected_tasks("T2")))  # ['T3', 'T4', 'T5']
```

Với biểu diễn danh sách kề và tập băm thông thường, phép duyệt một lần qua phần đồ thị có thể tới được mất tối đa `O(V + E)` thời gian, sử dụng `O(V)` bộ nhớ bổ sung cho `visited` và queue. Đoạn mã giả định mọi ID trong `dependents` đều tồn tại và đồ thị được duy trì nhất quán. `sorted(...)` ở dòng in chỉ để kết quả dễ đọc; nó không thuộc thuật toán BFS.

Lưu ý: **liên quan về phụ thuộc** khác với **thứ tự được phép thực thi**. BFS liệt kê khả năng lan truyền ảnh hưởng; muốn lên lịch các việc thỏa tất cả điều kiện tiên quyết, cần kiểm tra điều kiện sẵn sàng hoặc dùng thuật toán sắp xếp topo trên đồ thị DAG.

## 8. Quy trình chọn cấu trúc dữ liệu cho một bài toán mới

1. **Liệt kê thực thể và thuộc tính.** Xác định ID, kiểu dữ liệu, giá trị trùng, giá trị thiếu và quy mô dự kiến.
2. **Vẽ các quan hệ logic.** Có thứ tự tuyến tính, phân cấp, phụ thuộc hay liên kết nhiều–nhiều? Có thể xuất hiện chu trình không?
3. **Viết danh sách phép toán cụ thể.** Mỗi phép toán cần gì, trả về gì, xảy ra bao nhiêu lần và có thời hạn phản hồi nào?
4. **Nêu các bất biến.** Điều gì phải luôn đúng sau thao tác thêm, xóa, cập nhật? Chính sách xử lý dữ liệu rỗng, khóa trùng và dữ liệu không hợp lệ là gì?
5. **So sánh chi phí thời gian và bộ nhớ.** Xem cả trung bình, trường hợp xấu và chi phí khấu hao; xét sự đánh đổi giữa tra cứu nhanh, cập nhật nhanh và duyệt theo thứ tự.
6. **Chọn biểu diễn và kiểm tra với thao tác thực tế.** Nếu cần nhiều chỉ mục, xác định cách giữ đồng bộ; đo hiệu năng với kích thước và tỉ lệ đọc/ghi gần với hệ thống dự kiến.

### Tự kiểm tra hiểu bài

**Tình huống 1.** Một ứng dụng thường lấy phần tử theo chỉ số, ít khi chèn vào giữa. Vì sao mảng thường phù hợp hơn danh sách liên kết?  
*Gợi ý:* so sánh `O(1)` truy cập chỉ số của mảng và `O(n)` lần theo nút của danh sách liên kết.

**Tình huống 2.** Một hệ thống cần thêm nhiệm vụ và liên tục lấy nhiệm vụ có điểm ưu tiên nhỏ nhất. Nên dùng queue hay heap?  
*Gợi ý:* queue phục vụ thứ tự đến; heap phục vụ giá trị ưu tiên cực trị. Nếu hai nhiệm vụ cùng điểm, cần quy định thêm cách xử lý hòa.

**Tình huống 3.** Một mạng phụ thuộc cho phép một nhiệm vụ chờ nhiều nhiệm vụ khác. Vì sao một cây đơn giản có thể không phù hợp?  
*Gợi ý:* nút trong cây (trừ gốc) thường chỉ có một cha, còn đồ thị cho phép nhiều cạnh đi vào cùng một đỉnh.

**Tình huống 4.** Cùng một hệ thống dùng bảng băm tra ID và heap theo ưu tiên. Khi đổi ưu tiên, lỗi nào có thể xuất hiện?  
*Gợi ý:* nếu chỉ sửa bản ghi mà không cập nhật heap, kết quả lấy ưu tiên cao nhất có thể sai.

---

**Ghi nhớ:** Hãy bắt đầu bằng **dữ liệu nào**, **quan hệ gì**, **phép toán nào** và **bất biến nào**. Sau đó mới chọn cấu trúc đáp ứng đúng hành vi với chi phí thời gian, bộ nhớ phù hợp. Đây là cách đọc, phân tích và lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị trong các bài toán tiếp theo.
