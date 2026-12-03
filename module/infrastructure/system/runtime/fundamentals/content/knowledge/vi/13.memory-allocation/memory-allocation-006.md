# Arena, pool và cấp phát theo vùng

> **Chương:** Cấp phát bộ nhớ  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học khảo sát các cách tổ chức cấp phát bộ nhớ theo nhóm vòng đời: arena/region allocation, object pool và buffer pool. Trọng tâm là cách cấp phát, tái sử dụng, thu hồi, quản lý quyền sở hữu và đánh đổi giữa tốc độ, bộ nhớ, tính an toàn và khả năng quan sát.

## 1. Vì sao cần arena, pool và cấp phát theo vùng?

Trong nhiều chương trình, bộ nhớ được yêu cầu và giải phóng liên tục. Một yêu cầu mạng có thể tạo parser, buffer, cấu trúc trung gian và kết quả; một lượt xử lý ảnh có thể tạo hàng trăm vùng tạm; một tác vụ nền có thể dùng nhiều đối tượng trong một khoảng thời gian rồi bỏ toàn bộ.

Nếu mỗi lần cấp phát đều đi qua một bộ cấp phát tổng quát, hệ thống phải quản lý metadata, tìm vùng phù hợp, xử lý đồng bộ và thu hồi từng khối. Chi phí này có thể đáng kể khi có rất nhiều cấp phát nhỏ hoặc các đối tượng có vòng đời tương tự nhau.

Một cách tổ chức khác là **nhóm các cấp phát theo vòng đời hoặc mục đích**:

- **Arena/region:** cấp phát nhiều khối trong một vùng; khi nhóm công việc hoàn tất, có thể thu hồi cả vùng hoặc đưa con trỏ cấp phát về đầu.
- **Object pool:** giữ một tập đối tượng đã tạo để tái sử dụng khi cần, thay vì tạo và hủy liên tục.
- **Buffer pool:** giữ các buffer có kích thước hoặc vai trò xác định để cấp phát lại cho thao tác I/O, mạng hoặc xử lý dữ liệu.

Các kỹ thuật này không thay thế mọi bộ cấp phát tổng quát. Chúng hữu ích khi ứng dụng hiểu được **vòng đời, kích thước, tần suất sử dụng và quyền sở hữu** của nhóm bộ nhớ.

Sau bài học, bạn cần có khả năng:

1. Phân biệt arena/region allocation với cấp phát từng đối tượng và với object pool.
2. Giải thích bump allocation, reset, release và vòng đời của một vùng nhớ.
3. Thiết kế pool có quy tắc cấp phát, trả lại, tái sử dụng và giới hạn dung lượng.
4. Phân tích fragmentation, memory retention, alignment và chi phí khởi tạo.
5. Nhận diện lỗi use-after-reset, double return, truy cập đồng thời và rò rỉ tài nguyên.
6. Chọn kỹ thuật theo workload thay vì giả định arena hoặc pool luôn nhanh hơn.

## 2. Thuật ngữ và mô hình cơ bản

| Thuật ngữ | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Arena** | Vùng quản lý nhiều lần cấp phát liên quan | Vùng được tạo, dùng và thu hồi khi nào? |
| **Region** | Một phạm vi bộ nhớ có vòng đời và quy tắc thu hồi xác định | Những đối tượng nào thuộc cùng region? |
| **Bump allocator** | Bộ cấp phát tăng con trỏ qua vùng còn trống để cấp phát | Có đủ chỗ và alignment phù hợp không? |
| **Reset** | Đưa trạng thái cấp phát về điểm ban đầu để dùng lại vùng | Có còn tham chiếu nào trỏ vào dữ liệu cũ không? |
| **Release** | Trả vùng nhớ về bộ quản lý cấp cao hơn hoặc hệ thống | Ai sở hữu vùng và có thể giải phóng an toàn chưa? |
| **Object pool** | Tập đối tượng được tái sử dụng theo vòng đời | Đối tượng đã được trả về pool và làm sạch chưa? |
| **Buffer pool** | Tập buffer được tái sử dụng cho thao tác dữ liệu | Kích thước, trạng thái và quyền sở hữu buffer là gì? |
| **Lease/borrow** | Quyền sử dụng tạm thời một tài nguyên | Khi nào quyền sử dụng hết hiệu lực? |
| **Fragmentation** | Bộ nhớ bị chia thành phần khó sử dụng hiệu quả | Phần trống có đủ lớn và liền mạch không? |
| **Retention** | Bộ nhớ vẫn được giữ lại để tái sử dụng hoặc do còn tham chiếu | Khi nào vùng được trả lại thực sự? |

Các thuật ngữ có thể được dùng hơi khác nhau giữa thư viện và runtime. Bài học sử dụng cách hiểu chức năng: arena gom nhiều cấp phát theo một vùng; pool tái sử dụng những khối/đối tượng đã được chuẩn bị.

## 3. Arena và region allocation

**Arena allocation** là cách cấp phát nhiều khối bộ nhớ từ một vùng lớn được quản lý chung. Thay vì yêu cầu bộ cấp phát tổng quát tìm chỗ cho từng đối tượng, arena có thể giữ một con trỏ đến vị trí còn trống và cấp phát tuần tự.

Một arena thường có:

- Một hoặc nhiều block bộ nhớ nền.
- Con trỏ hoặc offset chỉ vị trí tiếp theo có thể cấp phát.
- Quy tắc căn chỉnh (alignment).
- Giới hạn dung lượng hoặc cơ chế xin thêm block.
- Thao tác reset/release theo vòng đời.

~~~mermaid
flowchart TD
    A["Tạo arena"] --> B["Block bộ nhớ"]
    B --> C["Cấp phát A"]
    C --> D["Cấp phát B"]
    D --> E["Cấp phát C"]
    E --> F["Hoàn tất nhóm công việc"]
    F --> G["Reset hoặc release toàn vùng"]
~~~

### 3.1. Cấp phát tăng con trỏ (bump allocation)

Một bump allocator có thể hoạt động theo các bước:

1. Đọc con trỏ hiện tại.
2. Điều chỉnh vị trí để đáp ứng alignment.
3. Kiểm tra vùng còn đủ dung lượng không.
4. Trả về địa chỉ bắt đầu của khối mới.
5. Di chuyển con trỏ đến vị trí sau khối vừa cấp phát.

Mã giả:

~~~text
allocate(size, alignment):
    start = align_up(cursor, alignment)
    end = start + size

    nếu end vượt quá giới_hạn:
        xin block mới hoặc báo hết bộ nhớ

    cursor = end
    trả về địa_chỉ(start)
~~~

Trong trường hợp block đã có đủ chỗ, cấp phát có thể chỉ cần một vài phép toán số học và một lần cập nhật con trỏ. Đây là lý do bump allocation thường rất nhanh cho các cấp phát nhỏ, tuần tự.

### 3.2. Ví dụ vùng nhớ

Giả sử arena có block 1.024 byte. Các yêu cầu lần lượt cần 24, 40 và 16 byte. Bỏ qua alignment để dễ hình dung:

~~~text
Offset 0             24             64       80                1024
       |--------------|--------------|--------|------------------|
       |   Khối A     |   Khối B     | Khối C |    Còn trống     |
       |    24 B      |    40 B      |  16 B  |                  |
       ^ cursor sau khối C = offset 80
~~~

Khi cả nhóm công việc kết thúc, arena có thể reset con trỏ về đầu block. Không cần tìm và giải phóng riêng A, B và C nếu chúng đều thuộc cùng vòng đời và không cần destructor/cleanup riêng.

### 3.3. Arena có thể dùng nhiều block

Nếu block hiện tại hết chỗ, arena có thể:

- Cấp thêm block mới và tiếp tục từ block đó.
- Chọn block có kích thước phù hợp theo chính sách.
- Báo lỗi nếu arena bị giới hạn dung lượng.

Khi reset, runtime có thể giữ các block đã có để tái sử dụng, hoặc chỉ giữ một số block và trả phần dư. Chính sách này ảnh hưởng đến memory retention: reset nhanh nhưng có thể giữ lại nhiều bộ nhớ hơn mức cần thiết.

## 4. Vòng đời của một region

Region phù hợp khi một nhóm dữ liệu được tạo trong một phạm vi và không cần tồn tại sau khi phạm vi đó kết thúc.

Ví dụ:

- Một lần phân tích thông điệp mạng.
- Một lượt biên dịch một đơn vị nguồn.
- Một truy vấn cần cấu trúc trung gian.
- Một frame xử lý ảnh.
- Một batch nhập dữ liệu.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active
    Active --> Resetting: Công việc hoàn tất
    Resetting --> Active: Dùng lại vùng
    Resetting --> Released: Trả bộ nhớ
    Active --> Released: Hủy vùng
    Released --> [*]
~~~

### 4.1. Quan hệ giữa vòng đời dữ liệu và vòng đời vùng

Một quy tắc thiết kế quan trọng:

> Dữ liệu thuộc region không được tiếp tục được sử dụng sau khi region đã reset hoặc release.

Nếu một đối tượng trong arena được trả tham chiếu cho thành phần sống lâu hơn, tham chiếu đó có thể trở thành dangling reference sau khi vùng bị thu hồi hoặc tái sử dụng.

Ví dụ:

~~~text
function process_request():
    arena = create_arena()
    parsed = parse_message(arena, input)
    save_for_later(parsed)
    arena.reset()
~~~

Nếu save_for_later giữ tham chiếu đến parsed, thao tác reset làm dữ liệu mà nó trỏ tới không còn hợp lệ. Cách sửa là sao chép dữ liệu cần giữ sang vùng có vòng đời dài hơn, chuyển quyền sở hữu sang vùng khác hoặc giữ arena cho đến khi người dùng cuối hoàn tất.

### 4.2. Region lồng nhau

Một hệ thống có thể tạo region con nằm trong phạm vi region cha:

~~~mermaid
flowchart TD
    A["Region ứng dụng"] --> B["Region phiên"]
    B --> C["Region yêu cầu"]
    C --> D["Region bước phân tích"]
~~~

Vòng đời thường cần tuân theo quan hệ sở hữu: region con phải được kết thúc trước khi vùng cha bị thu hồi nếu dữ liệu hoặc metadata của con còn phụ thuộc cha.

Region lồng nhau hữu ích khi có nhiều phạm vi công việc, nhưng làm tăng độ phức tạp nếu tham chiếu được truyền vượt ranh giới. Nên xác định rõ vùng nào được phép giữ dữ liệu của vùng nào.

### 4.3. Mark và rewind

Một arena có thể hỗ trợ thao tác đánh dấu (mark) vị trí con trỏ rồi quay lại (rewind) sau khi hoàn tất một phần công việc:

~~~text
mark = arena.mark()

temporary = allocate_many(arena)
use(temporary)

arena.rewind(mark)
~~~

Rewind chỉ an toàn nếu mọi dữ liệu được cấp sau mark đã hết người dùng và không có tài nguyên ngoài bộ nhớ cần cleanup riêng. Nếu đối tượng có file handle, lock, socket hoặc đăng ký callback, chỉ đưa con trỏ lùi lại không tự động đóng các tài nguyên đó.

## 5. Arena khác heap allocation như thế nào?

| Tiêu chí | Cấp phát heap tổng quát | Arena/region |
|---|---|---|
| Cấp phát | Tìm block phù hợp, quản lý metadata và chính sách allocator | Thường cấp tuần tự từ block hiện tại |
| Thu hồi | Có thể giải phóng từng khối hoặc do GC thu hồi từng đối tượng | Thường reset/release cả vùng hoặc một phạm vi đã đánh dấu |
| Vòng đời | Mỗi đối tượng có thể có vòng đời riêng | Nhiều đối tượng dùng chung vòng đời vùng |
| Phù hợp | Đối tượng có vòng đời khác nhau, chia sẻ linh hoạt | Nhiều đối tượng tạm cùng kết thúc một lúc |
| Phân mảnh | Phụ thuộc allocator, kích thước và mẫu cấp phát | Bump allocation giảm phân mảnh nội bộ theo block, nhưng có thể lãng phí phần cuối block |
| Cleanup | Có thể có destructor/finalizer hoặc giải phóng từng đối tượng | Cần xử lý tài nguyên phụ trước khi reset/release |
| Truy cập sau thu hồi | Phụ thuộc quy tắc allocator/GC | Tham chiếu sau reset có thể trỏ vào dữ liệu mới, rất nguy hiểm |

Arena không làm mọi bài toán quản lý bộ nhớ biến mất. Nó chuyển bài toán từ **theo dõi vòng đời từng khối** sang **đảm bảo vòng đời của cả nhóm**.

### 5.1. Khi nào arena có lợi?

- Nhiều đối tượng nhỏ được tạo trong một giai đoạn.
- Phần lớn đối tượng hết hạn cùng lúc.
- Cần cấp phát nhanh, ít khóa hoặc ít metadata trên từng đối tượng.
- Có thể giới hạn phạm vi tham chiếu và thu hồi rõ ràng.
- Không cần tái sử dụng từng đối tượng độc lập.

### 5.2. Khi nào arena không phù hợp?

- Đối tượng phải sống lâu với thời điểm kết thúc không đồng nhất.
- Nhiều đối tượng cần được xóa hoặc tái sử dụng riêng lẻ.
- Tham chiếu thường xuyên thoát khỏi phạm vi region.
- Việc cleanup từng đối tượng có tác dụng phụ quan trọng.
- Dung lượng nhóm không thể dự đoán hoặc cần giới hạn rất chặt nhưng không có cơ chế giới hạn arena.

## 6. Object pool

**Object pool** là tập đối tượng đã được tạo hoặc chuẩn bị trước để có thể cấp lại khi cần. Khi một người dùng hoàn tất, đối tượng được trả về pool thay vì bị hủy ngay.

Một pool đơn giản có thể có:

- Danh sách đối tượng sẵn sàng.
- Cơ chế lấy một đối tượng khỏi pool.
- Trạng thái đang được mượn/đang sử dụng.
- Cơ chế trả đối tượng về pool.
- Hàm reset hoặc kiểm tra trước khi tái sử dụng.
- Giới hạn dung lượng và chính sách khi pool cạn.

~~~mermaid
flowchart TD
    A["Pool: đối tượng sẵn sàng"] --> B["Acquire"]
    B --> C["Đối tượng đang được sử dụng"]
    C --> D["Release / return"]
    D --> E["Reset và kiểm tra"]
    E --> A
    E --> F["Hủy nếu không thể tái sử dụng"]
~~~

### 6.1. Acquire và release

Mô hình sử dụng:

~~~text
item = pool.acquire()
if item không tồn tại:
    tạo mới hoặc chờ theo chính sách

try:
    dùng(item)
finally:
    pool.release(item)
~~~

Điểm quan trọng là mọi đường kết thúc đều phải trả đối tượng hoặc chuyển nó sang trạng thái được quản lý rõ ràng. Nếu có nhánh lỗi bỏ qua release, pool sẽ mất dần phần tử và có thể cạn dù các thao tác đã hoàn tất.

### 6.2. Reset trước khi tái sử dụng

Đối tượng trả về pool có thể vẫn chứa trạng thái cũ:

- Dữ liệu của yêu cầu trước.
- Con trỏ đến buffer đã hết vòng đời.
- Cờ lỗi hoặc trạng thái chưa hoàn tất.
- Quyền, identity hoặc metadata gắn với người dùng cũ.
- Tham chiếu đến đối tượng khác làm chúng không được thu hồi.

Vì vậy, pool thường cần một bước reset. Reset có thể xóa trường, đóng tài nguyên, xóa buffer nhạy cảm và đưa đối tượng về invariant ban đầu.

Nếu reset không đầy đủ, đối tượng được tái sử dụng có thể gây rò rỉ dữ liệu giữa các yêu cầu hoặc lỗi khó tái hiện.

### 6.3. Pool không nhất thiết chỉ chứa đối tượng đồng nhất

Một pool thường quản lý các phần tử có cùng vai trò hoặc hợp đồng. Một số pool có thể có nhiều size class hoặc nhóm tài nguyên. Nhưng trộn các loại không tương thích vào một pool mà không có metadata sẽ làm phức tạp kiểm tra, reset và trả lại.

## 7. Buffer pool và tái sử dụng vùng dữ liệu

**Buffer pool** quản lý các vùng byte hoặc buffer để dùng lại cho I/O, mạng, giải mã, xử lý ảnh hoặc truyền dữ liệu giữa các thành phần.

Buffer có thể được phân nhóm theo:

- Kích thước cố định.
- Các size class (nhỏ, vừa, lớn).
- Mục đích (đọc, ghi, giải mã, nén).
- Vị trí bộ nhớ hoặc yêu cầu alignment.
- Tính chất truy cập (CPU, thiết bị, DMA hoặc bộ nhớ chia sẻ nếu môi trường hỗ trợ).

~~~mermaid
flowchart TD
    P["Buffer pool"] --> S["Nhóm nhỏ"]
    P --> M["Nhóm vừa"]
    P --> L["Nhóm lớn"]
    S --> A["Buffer 1"]
    S --> B["Buffer 2"]
    M --> C["Buffer 3"]
    L --> D["Buffer 4"]
~~~

### 7.1. Vì sao tái sử dụng buffer?

- Giảm số lần cấp phát và giải phóng.
- Giảm áp lực allocator/GC khi có nhiều buffer tạm.
- Có thể kiểm soát giới hạn bộ nhớ cho luồng I/O.
- Giữ được alignment hoặc kích thước phù hợp cho thiết bị/thư viện.
- Giảm dao động độ trễ do cấp phát lặp lại.

### 7.2. Buffer phải có trạng thái sở hữu

Một buffer có thể đi qua các trạng thái:

~~~text
AVAILABLE
    -> ACQUIRED
    -> IN_USE
    -> COMPLETED
    -> RETURNED
    -> AVAILABLE
~~~

Nếu buffer được gửi cho thao tác I/O bất đồng bộ, không được trả nó về pool chỉ vì hàm submit đã trả về. Thiết bị hoặc runtime có thể vẫn đang đọc/ghi buffer. Phải chờ completion hoặc xác nhận hủy đã hoàn tất theo hợp đồng.

### 7.3. Buffer pool và backpressure

Pool có giới hạn có thể đóng vai trò điều tiết tải. Khi hết buffer:

- Bên gửi có thể chờ đến khi có buffer.
- Yêu cầu mới có thể bị từ chối hoặc trì hoãn.
- Hệ thống có thể dùng buffer nhỏ hơn hoặc phân đoạn dữ liệu.
- Có thể tăng pool trong một giới hạn được cấu hình.

Không nên mở rộng pool vô hạn để tránh chờ. Điều đó có thể biến áp lực hàng đợi thành cạn bộ nhớ.

## 8. Phân biệt arena, object pool và buffer pool

| Tiêu chí | Arena/region | Object pool | Buffer pool |
|---|---|---|---|
| Đơn vị quản lý | Vùng/block chứa nhiều cấp phát | Đối tượng có cấu trúc | Buffer/vùng dữ liệu |
| Cách lấy | Cấp phát mới từ vùng | Lấy phần tử đã tạo hoặc tạo bổ sung | Lấy buffer phù hợp kích thước/loại |
| Cách trả | Reset/release cả vùng hoặc rewind | Return từng đối tượng | Return buffer khi thao tác hoàn tất |
| Vòng đời | Thường theo nhóm công việc | Theo từng lần mượn | Theo lần sử dụng buffer |
| Điểm mạnh | Cấp phát nhiều khối nhanh, thu hồi theo nhóm | Tránh tạo/hủy đối tượng lặp lại | Kiểm soát buffer và I/O |
| Rủi ro | Tham chiếu sống lâu hơn vùng | Đối tượng chưa reset hoặc bị return hai lần | Return khi I/O còn dùng, dùng nhầm kích thước |

Một hệ thống có thể kết hợp cả ba. Ví dụ, mỗi request có một arena cho cấu trúc parse tạm, object pool cho parser/context đắt tiền và buffer pool cho dữ liệu mạng.

## 9. Alignment, kích thước block và phân mảnh

### 9.1. Alignment

Một số dữ liệu cần được đặt tại địa chỉ thỏa alignment để truy cập hiệu quả hoặc đúng yêu cầu của kiến trúc/thiết bị. Bump allocator phải điều chỉnh con trỏ trước khi cấp phát.

~~~text
start = align_up(cursor, alignment)
end = start + size
padding = start - cursor
~~~

Padding là phần khoảng trống được tạo ra để đạt alignment. Nếu nhiều yêu cầu nhỏ có alignment lớn, phần padding có thể chiếm tỷ lệ đáng kể.

### 9.2. Internal fragmentation

**Phân mảnh nội bộ (internal fragmentation)** là phần dung lượng nằm bên trong khối đã được cấp nhưng không được payload sử dụng. Ví dụ, pool dùng size class 256 byte cho yêu cầu 180 byte sẽ còn 76 byte không dùng trong slot đó.

Arena cũng có thể lãng phí phần cuối block hoặc padding do alignment. Cấp phát theo vùng không tự động loại bỏ mọi lãng phí.

### 9.3. External fragmentation

**Phân mảnh bên ngoài (external fragmentation)** xảy ra khi bộ nhớ trống bị chia thành nhiều đoạn nhỏ rời nhau, khiến một yêu cầu lớn không thể dùng dù tổng dung lượng trống có thể đủ.

Bump allocation trong một block tuần tự tránh việc giải phóng từng khối rải rác trong block đó, nhưng khi arena xin nhiều block hoặc quản lý nhiều vùng có vòng đời khác nhau, bộ cấp phát nền vẫn có thể chịu ảnh hưởng phân mảnh.

### 9.4. Size classes

Pool có thể phân nhóm kích thước để giảm chi phí tìm slot và chuẩn hóa quản lý:

| Kích thước yêu cầu | Size class ví dụ | Phần có thể dư |
|---:|---:|---:|
| 20 B | 32 B | 12 B |
| 70 B | 96 B | 26 B |
| 130 B | 160 B | 30 B |
| 220 B | 256 B | 36 B |

Các mức trên chỉ minh họa. Size class phù hợp cần dựa trên phân bố kích thước thực tế và chi phí quản lý.

## 10. Ownership, borrow và tính hợp lệ của tham chiếu

Arena và pool giảm chi phí quản lý từng lần cấp phát nhưng yêu cầu hợp đồng quyền sở hữu rõ ràng hơn.

### 10.1. Ownership của arena

Một thành phần nên chịu trách nhiệm tạo và kết thúc arena. Các thành phần khác chỉ được sử dụng vùng theo quyền được cấp. Nếu tham chiếu đến dữ liệu arena thoát khỏi phạm vi, cần chuyển dữ liệu hoặc chuyển quyền sở hữu vùng một cách rõ ràng.

~~~mermaid
flowchart TD
    O["Owner tạo arena"] --> A["Arena đang hoạt động"]
    A --> B["Các thành phần mượn dữ liệu"]
    B --> C["Tất cả borrower hoàn tất"]
    C --> D["Owner reset/release"]
~~~

### 10.2. Borrow không kéo dài vòng đời

Mượn một con trỏ hoặc slice từ arena không làm dữ liệu tự sống lâu hơn arena. Borrow chỉ hợp lệ trong khoảng thời gian và điều kiện do hợp đồng xác định.

Nếu thành phần nhận dữ liệu cần giữ nó lâu hơn, có thể:

- Sao chép sang vùng có vòng đời dài hơn.
- Chuyển quyền sở hữu của vùng nếu có thể.
- Giữ arena sống đến khi mọi người dùng hoàn tất.
- Chuyển dữ liệu sang đối tượng được quản lý độc lập.

### 10.3. Các lỗi quyền sở hữu phổ biến

- **Use-after-reset:** tiếp tục đọc dữ liệu sau khi arena reset.
- **Use-after-release:** dùng con trỏ sau khi vùng đã trả lại.
- **Double release:** giải phóng cùng vùng nhiều lần.
- **Double return:** trả cùng object/buffer về pool hai lần.
- **Pool corruption:** sửa metadata hoặc dùng phần tử khi pool đã tái cấp phát cho người khác.
- **Premature return:** trả buffer khi I/O hoặc consumer còn đang sử dụng.

Các lỗi này có thể gây lỗi dữ liệu, crash, lỗ hổng an toàn hoặc lỗi chỉ xuất hiện khi pool tái sử dụng đúng vị trí cũ.

## 11. Cleanup và tài nguyên ngoài bộ nhớ

Arena reset thường thu hồi bộ nhớ theo nhóm, nhưng không tự động thực hiện mọi hành động cần thiết cho đối tượng.

Một đối tượng có thể sở hữu:

- File handle hoặc socket.
- Khóa hoặc tài nguyên đồng bộ.
- Đăng ký callback/subscription.
- Bộ đệm ngoài vùng arena.
- Tài nguyên GPU/thiết bị.
- Tham chiếu đến tài nguyên bên ngoài tiến trình.

Nếu chỉ reset con trỏ arena, các tài nguyên này có thể không được đóng hoặc hủy đăng ký. Cần một trong các cách:

1. **Cleanup registry:** ghi lại hành động cleanup khi đăng ký tài nguyên.
2. **Destructor/finalizer có thứ tự:** nếu runtime hỗ trợ và bảo đảm thứ tự cần thiết.
3. **Owner quản lý tài nguyên riêng:** vùng nhớ chỉ chứa dữ liệu, còn tài nguyên ngoài do một owner khác quản lý.
4. **Scope guard/defer:** bảo đảm cleanup chạy khi phạm vi kết thúc theo cơ chế của môi trường.

Thứ tự cleanup quan trọng. Nếu B phụ thuộc A, thường cần đóng B trước khi giải phóng A. Khi cleanup có lỗi, phải xác định lỗi nào được giữ làm nguyên nhân chính và lỗi nào chỉ là lỗi thu dọn.

## 12. Tính đồng thời và pool dùng chung

Một arena hoặc pool được nhiều luồng sử dụng cần chính sách đồng bộ.

### 12.1. Shared arena

Nếu nhiều luồng cùng cập nhật một con trỏ cấp phát, việc cấp phát phải được bảo vệ để hai luồng không nhận cùng một vùng. Có thể dùng:

- Khóa bảo vệ con trỏ.
- Atomic bump allocation.
- Block riêng cho từng luồng rồi cấp block từ allocator chung.
- Một arena riêng cho mỗi worker/request.

Atomic bump có thể giảm khóa trong đường cấp phát, nhưng cần xử lý đúng trường hợp hết block, alignment, overflow và việc thay block hiện tại.

### 12.2. Per-thread/per-worker arena

Một chiến lược thường gặp là mỗi worker có arena riêng. Điều này giảm tranh chấp khi cấp phát, đồng thời gom dữ liệu tạm theo vòng đời worker hoặc công việc.

Nhưng cần xử lý:

- Dữ liệu có thoát sang worker khác không?
- Khi worker kết thúc, arena được release hay giữ để tái sử dụng?
- Nếu task chuyển worker, dữ liệu trong arena ban đầu có còn hợp lệ không?
- Có cần chuyển quyền sở hữu hoặc sao chép dữ liệu không?

### 12.3. Pool đa luồng

Pool dùng chung có thể dùng khóa, queue an toàn đồng thời hoặc các cache cục bộ theo worker. Cần xem tính đúng đắn khi:

- Hai worker cùng acquire.
- Một worker release trong khi worker khác đang tìm phần tử.
- Một đối tượng bị return hai lần.
- Pool đóng trong khi còn lease đang hoạt động.
- Thread kết thúc nhưng còn phần tử chưa trả.

### 12.4. Cross-thread free/return

Nếu một luồng acquire object nhưng luồng khác return, pool phải hỗ trợ tình huống này hoặc cấm bằng hợp đồng. Một số allocator dùng local cache và hàng đợi trả chéo luồng để tránh khóa toàn cục. Tuy nhiên, các queue này cần được drain và quản lý khi worker kết thúc.

## 13. Giới hạn dung lượng và memory retention

Arena và pool có thể cải thiện tốc độ nhưng giữ lại bộ nhớ để tái sử dụng. Điều đó đôi khi làm mức sử dụng bộ nhớ cao hơn kỳ vọng.

### 13.1. Pool giữ phần tử nhàn rỗi

Nếu pool đã tạo 1.000 đối tượng trong đợt tải cao, khi tải giảm nó có thể vẫn giữ chúng. Bộ nhớ được giữ lại có thể giúp đợt tải tiếp theo nhanh hơn, nhưng cũng làm tăng footprint của tiến trình.

Chính sách thường cần có:

- Kích thước tối thiểu để duy trì.
- Giới hạn tối đa.
- Số phần tử nhàn rỗi tối đa.
- Thời gian sống của phần tử nhàn rỗi.
- Cách thu nhỏ pool khi ít tải.
- Cách từ chối hoặc chờ khi pool cạn.

### 13.2. Arena giữ block sau reset

Reset nhanh thường chỉ di chuyển con trỏ, giữ lại các block. Nếu một request đột biến cần 200 MiB, arena có thể tiếp tục giữ dung lượng đó cho request nhỏ sau này.

Có thể dùng ngưỡng:

- Giữ một số block nhỏ để tái sử dụng.
- Trả các block vượt ngưỡng về allocator nền.
- Giới hạn tổng dung lượng mỗi arena.
- Thu nhỏ hoặc hủy arena khi worker idle lâu.

### 13.3. Đặt giới hạn để tránh khuếch đại tải

Nếu mỗi request có arena tối đa 8 MiB và có 500 request đồng thời, ngân sách lý thuyết có thể lên tới 4 GiB nếu tất cả đều dùng hết. Một giới hạn hợp lý phải xét **số phiên đồng thời × mức sử dụng cực đại**, không chỉ kích thước một vùng.

Pool và arena cần tham gia vào ngân sách bộ nhớ toàn hệ thống. Khi vượt ngưỡng, runtime nên có chính sách rõ: từ chối, backpressure, giảm kích thước batch, giải phóng cache hoặc báo lỗi có kiểm soát.

## 14. Bảo mật và dữ liệu nhạy cảm

Tái sử dụng vùng nhớ có thể làm dữ liệu của công việc trước còn tồn tại khi công việc sau nhận cùng vùng.

Ví dụ:

- Buffer chứa token hoặc thông tin xác thực.
- Arena giữ nội dung yêu cầu có dữ liệu cá nhân.
- Object pool giữ trường chứa payload của phiên trước.
- Buffer pool được dùng giữa các kết nối hoặc tenant khác nhau.

### 14.1. Reset logic không đồng nghĩa xóa dữ liệu

Đưa con trỏ arena về đầu chỉ làm vùng cũ được xem là có thể cấp lại; byte cũ vẫn có thể còn nguyên. Tương tự, reset một object chỉ một vài trường có thể để sót dữ liệu nhạy cảm ở trường khác hoặc trong buffer lồng nhau.

### 14.2. Khi nào cần zeroization?

Với dữ liệu nhạy cảm, hệ thống có thể cần xóa vùng nhớ trước khi trả lại pool hoặc cho tenant khác sử dụng. Cần lưu ý:

- Xóa đúng toàn bộ vùng chứa dữ liệu, không chỉ phần độ dài hiện tại nếu buffer có thể chứa dữ liệu cũ ở phần còn lại.
- Tránh tối ưu compiler loại bỏ thao tác xóa nhạy cảm nếu môi trường yêu cầu zeroization có bảo đảm.
- Kiểm soát bản sao dữ liệu ở log, cache, staging buffer và vùng tạm khác.
- Xác định ai có quyền lấy buffer từ pool.

Không phải mọi vùng nhớ đều cần zeroize; chi phí và yêu cầu phải dựa trên mức độ nhạy cảm và mô hình đe dọa.

## 15. Lựa chọn arena hay pool theo workload

| Đặc điểm workload | Lựa chọn có thể phù hợp | Lý do |
|---|---|---|
| Nhiều cấu trúc tạm cùng hết hạn sau một request | Arena theo request | Thu hồi cả nhóm nhanh |
| Đối tượng đắt tiền tạo/hủy liên tục nhưng có thể reset | Object pool | Tái sử dụng đối tượng |
| Buffer I/O kích thước lặp lại, có completion rõ | Buffer pool | Kiểm soát số buffer và áp lực bộ nhớ |
| Đối tượng sống lâu, thời điểm kết thúc khác nhau | Heap/allocator tổng quát hoặc GC | Cần vòng đời độc lập |
| Nhiều worker cấp phát dữ liệu tạm | Per-worker arena | Giảm tranh chấp |
| Kích thước đầu vào không tin cậy, khó giới hạn | Allocator có quota/giới hạn rõ | Tránh arena tăng không kiểm soát |
| Tài nguyên cần cleanup riêng từng đối tượng | Pool hoặc ownership từng đối tượng | Có thể thực hiện cleanup theo phần tử |

Không nên chọn kỹ thuật chỉ vì một benchmark nhỏ. Hãy xem phân bố kích thước, số lượng cấp phát, tỷ lệ sống, mức đồng thời, chi phí reset và mức memory retention.

## 16. Tình huống thực tế: xử lý một request bằng arena và buffer pool

Một dịch vụ nhận thông điệp mạng. Trong mỗi request, nó cần:

1. Đọc payload vào buffer.
2. Phân tích payload thành cấu trúc trung gian.
3. Kiểm tra và chuyển đổi dữ liệu.
4. Tạo kết quả phản hồi.
5. Gửi phản hồi qua thao tác I/O bất đồng bộ.

Một thiết kế có thể dùng:

- **Buffer pool** cho vùng đọc/ghi mạng.
- **Arena theo request** cho cấu trúc parse và dữ liệu tạm.
- Đối tượng kết nối hoặc parser đắt tiền được giữ trong **object pool** nếu có thể reset an toàn.

~~~mermaid
flowchart TD
    A["Nhận request"] --> B["Acquire input buffer"]
    B --> C["Đọc payload"]
    C --> D["Tạo request arena"]
    D --> E["Parse vào arena"]
    E --> F["Xử lý và tạo response"]
    F --> G["Acquire output buffer"]
    G --> H["Copy/encode response"]
    H --> I["Submit I/O"]
    I --> J["Chờ completion"]
    J --> K["Return output buffer"]
    K --> L["Reset/release arena"]
    L --> M["Return input buffer"]
~~~

### Những điểm cần xác nhận

- Buffer đầu vào chỉ được return sau khi parser không còn tham chiếu đến nó.
- Dữ liệu parse trong arena không được lưu vào cache dài hạn nếu chưa copy/chuyển ownership.
- Buffer đầu ra không được return khi I/O còn đang đọc nó.
- Arena chỉ reset sau khi mọi callback/task sử dụng dữ liệu trong vùng đã hoàn tất.
- Nếu request bị hủy, cleanup vẫn phải xử lý buffer và arena đúng một lần.
- Nếu pool cạn, dịch vụ phải chờ/từ chối theo chính sách thay vì cấp phát vô hạn.

### Một lỗi thường gặp

Nếu request handler submit I/O rồi reset arena ngay, nhưng output buffer chỉ chứa tham chiếu đến dữ liệu trong arena, I/O có thể đọc vùng đã bị tái sử dụng. Đây là lỗi use-after-reset. Cần encode/copy kết quả sang buffer có vòng đời kéo dài đến completion, hoặc giữ arena sống đến khi I/O hoàn tất.

## 17. Đo lường và kiểm thử

Arena và pool cần được đo theo cả hiệu năng lẫn độ an toàn.

### 17.1. Chỉ số nên quan sát

| Chỉ số | Ý nghĩa |
|---|---|
| Allocation count/rate | Số lần cấp phát và tốc độ cấp phát |
| Bytes allocated per request | Dung lượng tạo ra cho mỗi đơn vị công việc |
| Arena high-water mark | Mức sử dụng lớn nhất của vùng |
| Block count/capacity | Số block và dung lượng arena giữ lại |
| Pool hit/miss | Tỷ lệ lấy được phần tử sẵn có |
| Pool wait time | Thời gian chờ phần tử được trả lại |
| Idle retained bytes | Dung lượng giữ lại nhưng chưa được sử dụng |
| Reset/release duration | Chi phí kết thúc vòng đời |
| Outstanding leases | Số phần tử đang được mượn |
| Invalid return/use-after-reset | Số lỗi vòng đời nếu công cụ có thể phát hiện |

### 17.2. Kiểm thử đường biên

- Arena hết dung lượng ở đúng lúc đang cấp phát.
- Kích thước bằng 0 hoặc alignment lớn.
- Reset hai lần hoặc release hai lần.
- Tham chiếu thoát khỏi region.
- Pool rỗng, pool đầy và acquire đồng thời.
- Return cùng phần tử hai lần.
- I/O hoàn tất sau khi caller đã yêu cầu hủy.
- Worker kết thúc khi còn phần tử mượn.
- Buffer được tái sử dụng với dữ liệu nhạy cảm của request trước.

### 17.3. Benchmark công bằng

So sánh arena/pool với allocator tổng quát cần:

1. Dùng cùng workload và phân bố kích thước.
2. Đo cả thời gian cấp phát lẫn cleanup/reset.
3. Đo memory footprint và lượng bộ nhớ giữ lại.
4. Bao gồm contention khi chạy nhiều luồng.
5. Xem cả độ trễ trung vị và tail latency.
6. Xác nhận hai phương án có cùng semantics và mức kiểm tra an toàn.

Một arena có thể cấp phát nhanh hơn nhưng giữ nhiều bộ nhớ hơn. Một pool có thể giảm cấp phát nhưng tăng thời gian chờ khi hết phần tử. Chỉ đo một thao tác allocate sẽ không phản ánh toàn bộ chi phí.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Arena là heap khác tên.” | Arena gom cấp phát theo vùng và thường thu hồi theo nhóm, với quy tắc vòng đời riêng. |
| “Reset arena xóa sạch dữ liệu cũ.” | Reset thường chỉ thay đổi trạng thái cấp phát; byte cũ có thể còn nguyên. |
| “Arena không bị phân mảnh.” | Có thể giảm một số dạng phân mảnh nhưng vẫn có padding, phần dư block và lãng phí nội bộ. |
| “Mọi đối tượng trong arena không cần cleanup.” | Tài nguyên ngoài bộ nhớ vẫn cần đóng/hủy theo thứ tự. |
| “Object pool luôn nhanh hơn tạo mới.” | Reset, đồng bộ, giữ bộ nhớ và kiểm tra trạng thái có thể làm pool đắt hơn. |
| “Return object là có thể dùng ngay.” | Phải bảo đảm không còn borrower, reset xong và trạng thái hợp lệ. |
| “Buffer submit I/O xong có thể trả ngay.” | Phải chờ completion hoặc xác nhận hủy đã kết thúc sử dụng buffer. |
| “Pool càng lớn càng tốt.” | Pool lớn giữ bộ nhớ, có thể che giấu leak và làm tăng footprint. |
| “Per-thread arena giải quyết mọi vấn đề đồng thời.” | Dữ liệu có thể thoát sang worker khác; ownership và vòng đời vẫn phải rõ. |
| “Cấp phát theo vùng luôn không cần lock.” | Arena dùng chung vẫn cần đồng bộ hoặc cơ chế atomic phù hợp. |
| “Dùng pool sẽ loại bỏ GC.” | Pool có thể giảm allocation nhưng các đối tượng và tài nguyên khác vẫn cần quản lý vòng đời. |
| “Tái sử dụng tự động an toàn.” | Dữ liệu cũ, handle cũ và trạng thái chưa reset có thể gây lỗi hoặc rò rỉ thông tin. |

## 19. Bài tập vận dụng

### Bài 1 — Chọn kỹ thuật theo vòng đời

Một ứng dụng có ba nhóm dữ liệu:

- A: cấu trúc parse chỉ cần trong một request.
- B: parser object đắt tiền, được dùng lại giữa nhiều request.
- C: buffer gửi mạng chỉ được tái sử dụng sau khi I/O hoàn tất.

Hãy chọn arena, object pool hoặc buffer pool cho từng nhóm. Giải thích điều kiện vòng đời cần bảo đảm.

**Đáp án định hướng:** A phù hợp với arena theo request; B có thể dùng object pool nếu parser có reset đầy đủ; C phù hợp buffer pool nhưng chỉ return sau completion.

### Bài 2 — Phát hiện use-after-reset

Một hàm tạo cấu trúc parse trong arena rồi trả con trỏ cho cache. Sau đó caller reset arena. Hãy giải thích vì sao cache có thể đọc dữ liệu sai và đề xuất hai cách sửa.

### Bài 3 — Tính chi phí size class

Một buffer pool có size class 128, 256 và 512 byte. Có 100 yêu cầu lần lượt cần 100, 200 và 400 byte. Hãy tính:

- Dung lượng slot được cấp cho từng nhóm.
- Phần dung lượng dư nội bộ.
- Tỷ lệ payload hữu ích trên dung lượng slot.

Giả sử có 100 yêu cầu ở mỗi kích thước và bỏ qua metadata.

**Đáp án kiểm tra:** Mỗi nhóm dùng 12.800, 25.600 và 51.200 byte; tổng slot 89.600 byte. Payload cần 70.000 byte; phần dư là 19.600 byte. Tỷ lệ hữu ích khoảng 78,1%.

### Bài 4 — Pool cạn và backpressure

Một worker pool có 40 buffer. Có 60 yêu cầu đồng thời, mỗi yêu cầu cần một buffer trong lúc I/O. Hãy mô tả hành vi khi 40 buffer đã được mượn và đề xuất chính sách cho 20 yêu cầu còn lại. Nêu đánh đổi giữa chờ, từ chối, tăng pool và cấp phát tạm.

### Bài 5 — Tính ngân sách arena

Một dịch vụ có tối đa 300 request đồng thời. Mỗi request có arena giới hạn 6 MiB, nhưng mức sử dụng trung vị chỉ 1 MiB. Hãy tính:

- Mức trần lý thuyết nếu mọi request dùng hết giới hạn.
- Mức ước lượng theo median nếu tất cả đều gần median.
- Vì sao không thể dùng median để đặt giới hạn an toàn duy nhất?

**Đáp án kiểm tra:** Trần lý thuyết là 1.800 MiB; mức theo median là khoảng 300 MiB. Cần xem phân vị cao, đột biến, overhead, block giữ lại và số request đồng thời thực tế.

### Bài 6 — Cleanup và cancellation

Một request acquire input buffer, tạo arena, submit output I/O rồi bị cancellation. Hãy liệt kê thứ tự kiểm tra và cleanup cần thiết để không return buffer quá sớm hoặc reset arena khi callback vẫn còn dùng dữ liệu.

## 20. Checklist thiết kế arena và pool

Khi khảo sát hoặc thiết kế cơ chế cấp phát theo vùng, hãy hỏi:

1. **Vòng đời nào được gom chung?** Request, frame, batch, phiên, worker hay module?
2. **Ai sở hữu arena/pool?** Ai được acquire, reset, release và đóng?
3. **Cấp phát theo cách nào?** Bump pointer, nhiều block, size class hay danh sách phần tử?
4. **Alignment và giới hạn dung lượng là gì?** Có xử lý overflow và hết block không?
5. **Khi nào dữ liệu hết hiệu lực?** Có tham chiếu nào thoát khỏi vùng không?
6. **Reset có cleanup tài nguyên ngoài bộ nhớ không?** File, socket, callback, lock và thiết bị được xử lý ở đâu?
7. **Pool reset phần tử thế nào?** Có xóa dữ liệu cũ, trạng thái lỗi và tham chiếu không?
8. **Acquire/return có an toàn đồng thời không?** Có double return, premature return hoặc lease hết hạn không?
9. **Tái sử dụng có giữ dữ liệu nhạy cảm không?** Có cần zeroization và cô lập tenant không?
10. **Memory retention được kiểm soát ra sao?** Có ngưỡng giữ block, pool cap và chính sách shrink không?
11. **Backpressure khi hết tài nguyên là gì?** Chờ, từ chối, giảm tải hay cấp phát tạm?
12. **Đã đo toàn bộ vòng đời chưa?** Allocation, reset, release, contention, memory footprint và tail latency?

Arena/region và pool là những cách tổ chức bộ nhớ theo vòng đời hoặc mục đích sử dụng. Arena giúp gom nhiều cấp phát để thu hồi theo nhóm; object pool và buffer pool giúp tái sử dụng phần tử đã chuẩn bị. Hiệu quả của chúng phụ thuộc vào việc xác định đúng **vòng đời, ownership, cleanup, giới hạn và mức đồng thời**. Khi những hợp đồng đó rõ ràng, runtime có thể giảm chi phí cấp phát và kiểm soát bộ nhớ tốt hơn mà không đánh đổi tính đúng đắn.
