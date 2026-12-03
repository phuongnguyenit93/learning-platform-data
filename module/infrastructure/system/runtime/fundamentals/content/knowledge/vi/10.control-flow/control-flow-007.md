# Gọi gián tiếp, callback và phân phối lời gọi khi chạy

> **Chương:** Điều khiển thực thi  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, không phụ thuộc một ngôn ngữ lập trình. Bài học giải thích cách một chương trình chọn thao tác cần thực hiện tại thời điểm chạy thông qua lời gọi gián tiếp, bảng dispatch, callback, hàng đợi sự kiện và các cơ chế phân phối công việc.

## 1. Vì sao không phải mọi lời gọi đều được xác định trực tiếp?

Trong một chương trình đơn giản, mã có thể gọi một thao tác đã biết ngay tại vị trí viết mã. Nhưng phần mềm thực tế thường phải lựa chọn hành vi dựa trên dữ liệu hoặc trạng thái chỉ xuất hiện khi chạy:

- Một yêu cầu mạng cần được chuyển đến handler phù hợp với loại yêu cầu.
- Một nút giao diện cần gọi hành động đã đăng ký khi người dùng tương tác.
- Một thiết bị cần thông báo cho chương trình khi dữ liệu đã sẵn sàng.
- Một bộ xử lý cần chọn thuật toán theo loại đối tượng hoặc định dạng dữ liệu.
- Một tác vụ cần tiếp tục sau khi thao tác I/O hoàn tất.

Trong các trường hợp này, mã thực thi không nhất thiết gọi trực tiếp một hàm cố định. Nó có thể **tra cứu một đích gọi**, **lấy một handler từ bảng**, **gọi callback đã đăng ký trước đó** hoặc **chuyển sự kiện đến thành phần chịu trách nhiệm**.

Đây là các cách tổ chức luồng điều khiển thường gặp ở runtime, thư viện, hệ điều hành, framework, máy chủ, trình duyệt và phần mềm nhúng.

Sau bài học, bạn cần có khả năng:

1. Phân biệt lời gọi trực tiếp với lời gọi gián tiếp và cơ chế dispatch.
2. Mô tả callback được đăng ký, lưu giữ, gọi và giải phóng như thế nào.
3. Giải thích quan hệ giữa callback, event loop, hàng đợi sự kiện và scheduler.
4. Nhận diện vấn đề về thứ tự gọi, gọi lặp, tái nhập, đồng thời, hủy và vòng đời.
5. Thiết kế cơ chế phân phối lời gọi có thể quan sát, kiểm thử và giới hạn quyền thực thi.

## 2. Lời gọi trực tiếp và lời gọi gián tiếp

### 2.1. Lời gọi trực tiếp

Trong lời gọi trực tiếp, đích gọi được xác định rõ ở vị trí thực thi hoặc được giải quyết qua một quy tắc cố định của môi trường.

~~~text
main:
    chuẩn_bị_dữ_liệu()
    tính_tổng()
    ghi_kết_quả()
~~~

Luồng điều khiển đi từ vị trí gọi đến thao tác được chỉ định, rồi tiếp tục tại vị trí sau lời gọi khi thao tác trả về.

### 2.2. Lời gọi gián tiếp

Trong lời gọi gián tiếp, chương trình lấy đích gọi từ một giá trị hoặc một quyết định được xác định khi chạy:

~~~text
handler = tra_cứu_handler(loại_yêu_cầu)
gọi(handler, yêu_cầu)
~~~

Đích thực tế phụ thuộc vào kết quả tra cứu. Cùng một vị trí gọi có thể dẫn đến nhiều handler khác nhau trong những lần chạy khác nhau.

~~~mermaid
flowchart TD
    A["Nhận yêu cầu"] --> B["Đọc loại yêu cầu"]
    B --> C["Tra cứu đích xử lý"]
    C --> D{"Đích hợp lệ?"}
    D -->|Có| E["Gọi handler được chọn"]
    D -->|Không| F["Báo lỗi / dùng xử lý mặc định"]
    E --> G["Tiếp tục luồng điều khiển"]
    F --> G
~~~

Lời gọi gián tiếp không có nghĩa chương trình không biết gì về đích gọi. Nó chỉ có nghĩa **đích được lựa chọn thông qua một bước trung gian** thay vì được xác định hoàn toàn tại vị trí gọi.

### 2.3. So sánh

| Khía cạnh | Lời gọi trực tiếp | Lời gọi gián tiếp |
|---|---|---|
| Cách xác định đích | Thường cố định tại vị trí gọi hoặc qua liên kết đã biết | Qua biến, bảng, đối tượng, interface, registry hoặc dữ liệu runtime |
| Khả năng thay đổi hành vi | Cần thay đổi đường gọi hoặc nội dung triển khai | Có thể thay đích bằng cách thay dữ liệu đăng ký/cấu hình |
| Chi phí | Có thể đơn giản và dễ tối ưu | Có thêm bước tra cứu, kiểm tra hoặc dispatch |
| Mở rộng | Có thể cần sửa nơi gọi khi thêm hành vi | Có thể thêm handler/implementation theo hợp đồng |
| Rủi ro | Phụ thuộc cứng giữa nơi gọi và nơi được gọi | Sai đăng ký, đích không hợp lệ, vòng đời hoặc quyền gọi |

Đây không phải phân loại tuyệt đối về hiệu năng. Trình biên dịch hoặc runtime có thể tối ưu một lời gọi gián tiếp nếu chứng minh được đích cụ thể; ngược lại, lời gọi trực tiếp vẫn có thể đi qua nhiều lớp trung gian bên dưới.

## 3. Đích gọi được lưu và chọn như thế nào?

Để gọi gián tiếp, hệ thống cần một cách biểu diễn đích gọi. Hình thức cụ thể có thể khác nhau:

| Cách biểu diễn | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| **Function pointer / callable reference** | Giá trị tham chiếu đến thao tác có thể gọi | Chọn phép xử lý theo cấu hình |
| **Handler table / dispatch table** | Ánh xạ khóa hoặc loại sự kiện sang handler | Bộ định tuyến thông điệp |
| **Interface / method dispatch** | Chọn implementation phù hợp với đối tượng hoặc kiểu thực tế | Gọi hành vi qua giao diện chung |
| **Virtual method table** | Cấu trúc tra cứu phương thức theo kiểu runtime trong một số mô hình đối tượng | Dispatch phương thức ghi đè |
| **Command object** | Đối tượng đóng gói yêu cầu và thao tác thực hiện | Hàng đợi công việc |
| **Callback registration** | Lưu hàm xử lý sẽ được gọi khi điều kiện xảy ra | Sự kiện, hoàn tất I/O |
| **Message routing key** | Dữ liệu xác định nhóm nhận hoặc handler | Định tuyến sự kiện theo chủ đề/loại |

Không phải mọi hệ thống đều dùng con trỏ hàm hoặc bảng phương thức. Một runtime có thể dùng mã định danh, đối tượng thông điệp, chỉ số lệnh, handle hoặc registry để chọn đích.

### 3.1. Handler table

Giả sử một dịch vụ nhận ba loại thông điệp:

~~~text
handlers:
    "CREATE" -> xử_lý_tạo
    "UPDATE" -> xử_lý_cập_nhật
    "DELETE" -> xử_lý_xóa

khi_nhận(message):
    handler = handlers[message.type]
    nếu handler tồn tại:
        gọi(handler, message)
    nếu không:
        báo loại thông điệp không hỗ trợ
~~~

Điểm gọi chung không cần biết chi tiết từng thao tác. Nó chỉ cần một hợp đồng: handler nhận đầu vào nào, trả kết quả ra sao và lỗi được truyền theo cách nào.

### 3.2. Dispatch qua interface hoặc kiểu runtime

Một thành phần có thể yêu cầu một năng lực trừu tượng, chẳng hạn ghi dữ liệu. Đối tượng thực tế được cung cấp lúc chạy quyết định implementation nào được gọi.

~~~text
storage.save(record)
~~~

Đích có thể là kho lưu trữ trong bộ nhớ, hệ thống tệp hoặc dịch vụ từ xa, tùy đối tượng storage đang được gắn. Đây là dispatch dựa trên đối tượng/kiểu runtime; người gọi phụ thuộc vào hợp đồng chung, không nhất thiết phụ thuộc vào implementation cụ thể.

### 3.3. Đăng ký và phân phối là hai giai đoạn

Một registry thường có hai thao tác khác nhau:

1. **Đăng ký (registration):** gắn một khóa, loại sự kiện hoặc điều kiện với handler.
2. **Phân phối (dispatch):** khi có đầu vào phù hợp, tìm handler và chuyển quyền điều khiển đến nó.

Đăng ký thành công chưa có nghĩa handler đã được gọi. Tương tự, có sự kiện không bảo đảm có handler phù hợp hoặc handler sẽ chạy thành công.

## 4. Callback là gì?

**Callback** là một thao tác được cung cấp cho thành phần khác để thành phần đó gọi lại khi một điều kiện hoặc thời điểm được xác định xảy ra.

Thay vì người gọi chủ động gọi tiếp một hàm theo trình tự cố định, nó trao cho một thành phần khác thông tin về việc cần gọi gì sau này.

Ví dụ:

~~~text
đăng_ký_hoàn_tất(thao_tác, khi_hoàn_tất)

khi_hoàn_tất(kết_quả):
    nếu thành công:
        xử_lý_kết_quả(kết_quả)
    nếu thất bại:
        xử_lý_lỗi(kết_quả.lỗi)
~~~

Callback có thể được gọi:

- Ngay trong lời gọi đăng ký (callback đồng bộ).
- Sau khi một thao tác hoàn tất.
- Khi có sự kiện từ thiết bị, mạng hoặc giao diện.
- Khi timer hết hạn.
- Khi một task hoặc tiến trình con kết thúc.
- Khi một thành phần khác phát thông điệp hoặc thay đổi trạng thái.

Callback không nhất thiết bất đồng bộ. **Callback mô tả một thao tác được chuyển cho thành phần khác gọi lại; thời điểm và luồng gọi phụ thuộc hợp đồng.**

### 4.1. Control inversion

Callback thường tạo ra sự đảo chiều điều khiển (*inversion of control*):

- Nếu gọi trực tiếp, A chủ động gọi B và quyết định khi nào B chạy.
- Nếu đăng ký callback, A cung cấp thao tác cho B; B quyết định khi nào gọi lại A theo điều kiện đã thỏa thuận.

~~~mermaid
sequenceDiagram
    participant A as Thành phần A
    participant B as Thành phần B
    A->>B: Đăng ký callback
    B-->>A: Xác nhận đăng ký
    Note over A,B: B tiếp tục thực hiện công việc khác
    B->>A: Gọi callback khi điều kiện xảy ra
    A-->>B: Xử lý và trả kết quả
~~~

Điều này giúp tách nơi yêu cầu công việc khỏi nơi quyết định thời điểm tiếp tục. Nhưng nó cũng có nghĩa người đọc mã phải theo dõi **nơi đăng ký, nơi lưu callback và nơi thực sự gọi callback** để hiểu đầy đủ luồng điều khiển.

### 4.2. Callback đồng bộ và bất đồng bộ

| Loại | Thời điểm callback được gọi | Điều cần chú ý |
|---|---|---|
| **Đồng bộ** | Ngay trong quá trình gọi hàm đăng ký hoặc trước khi hàm đó trả về | Có thể tái nhập vào thành phần đang đăng ký |
| **Bất đồng bộ** | Sau khi hàm đăng ký trả về, khi sự kiện hoàn tất hoặc scheduler chọn chạy | Cần xử lý thứ tự, hủy, vòng đời và lỗi muộn |
| **Được xếp hàng** | Callback được đưa vào queue rồi thực thi sau | Có độ trễ hàng đợi và thứ tự phụ thuộc chính sách queue |
| **Được gọi trên worker khác** | Runtime chuyển callback sang một luồng/worker phù hợp | Cần đồng bộ dữ liệu dùng chung và truyền context |

Tên gọi “async callback” không đủ để kết luận callback chạy trên luồng khác. Một event loop đơn luồng cũng có thể gọi callback bất đồng bộ theo nghĩa nó được gọi sau khi thao tác hoàn tất và sau khi hàm đăng ký đã trả về.

## 5. Vòng đời callback

Một callback có vòng đời dài hơn một lời gọi hàm thông thường. Hãy xem nó như một tài nguyên đăng ký:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Registered
    Registered --> Queued: Điều kiện xảy ra
    Queued --> Invoking: Được dispatcher chọn
    Invoking --> Completed: Gọi xong
    Registered --> Cancelled: Hủy đăng ký
    Queued --> Cancelled: Hủy trước khi gọi
    Invoking --> Failed: Callback phát sinh lỗi
    Completed --> [*]
    Cancelled --> [*]
    Failed --> [*]
~~~

Đây là mô hình minh họa. Callback lặp có thể quay lại Registered sau khi hoàn tất; callback một lần có thể bị loại khỏi registry sau khi được gọi.

### 5.1. Những câu hỏi cần xác định khi đăng ký

- Ai sở hữu callback và dữ liệu ngữ cảnh đi kèm?
- Callback được gọi một lần hay nhiều lần?
- Có thể đăng ký nhiều callback cho cùng sự kiện không?
- Thứ tự callback được bảo đảm như thế nào?
- Có thể hủy đăng ký sau khi đã xếp hàng không?
- Nếu callback đang chạy thì hủy có chờ nó kết thúc không?
- Callback lỗi thì dispatcher tiếp tục gọi các callback còn lại hay dừng?
- Callback có thể được gọi đồng thời từ nhiều worker không?

Nếu hợp đồng không trả lời các câu hỏi này, người dùng callback có thể vô tình dựa vào giả định sai.

### 5.2. Callback một lần và callback lặp

**One-shot callback** chỉ được gọi một lần cho một điều kiện hoàn tất. Ví dụ, một thao tác đọc bất đồng bộ hoàn tất một lần.

**Recurring callback** có thể được gọi nhiều lần, ví dụ mỗi lần timer tick hoặc mỗi sự kiện thay đổi trạng thái. Với loại này, cần biết callback có thể được gọi lại trước khi lần trước hoàn tất hay không.

Nếu một callback lặp không xử lý kịp tốc độ phát sự kiện, hàng đợi có thể tăng liên tục. Cần chính sách backpressure, bỏ sự kiện, gộp sự kiện hoặc giới hạn queue.

## 6. Event loop và hàng đợi sự kiện

Một **event loop** là cơ chế lặp nhận sự kiện, chọn callback/handler tương ứng và thực thi chúng. Nó thường xuất hiện trong giao diện người dùng, máy chủ, môi trường I/O và runtime điều phối task.

~~~mermaid
flowchart TD
    A["Chờ sự kiện"] --> B["Nhận sự kiện"]
    B --> C["Đưa vào / lấy từ event queue"]
    C --> D["Tra cứu handler/callback"]
    D --> E["Gọi handler"]
    E --> F{"Còn sự kiện?"}
    F -->|Có| B
    F -->|Không| A
~~~

Event loop có thể thực hiện các công việc:

1. Chờ sự kiện từ thiết bị, timer, mạng hoặc thành phần khác.
2. Đưa sự kiện vào hàng đợi hoặc nhận từ hàng đợi.
3. Tra cứu callback/handler đã đăng ký.
4. Gọi handler trong một ngữ cảnh thực thi xác định.
5. Cập nhật trạng thái, xếp công việc tiếp theo hoặc chờ sự kiện mới.

### 6.1. Callback có thể chạy ngay trong event loop

Trong một event loop đơn luồng, một callback đang chạy có thể chiếm quyền điều khiển cho đến khi nó trả về hoặc nhường theo cơ chế được hỗ trợ. Nếu callback thực hiện công việc CPU dài, các sự kiện khác có thể bị trì hoãn.

Do đó, handler nên hoàn tất nhanh hoặc chuyển phần việc dài sang worker/task khác. Nhưng khi chuyển sang worker, cần xác định dữ liệu nào được chia sẻ, kết quả quay về event loop ra sao và thứ tự nào cần bảo toàn.

### 6.2. Event queue và thứ tự sự kiện

Một hàng đợi FIFO thường giữ thứ tự sự kiện được thêm vào trong phạm vi queue đó. Nhưng không thể suy ra thứ tự toàn cục nếu:

- Có nhiều nguồn sự kiện hoặc nhiều queue.
- Callback được chạy trên nhiều worker.
- Sự kiện được gộp, ưu tiên hoặc trì hoãn.
- Một callback phát sinh sự kiện mới.
- Thời gian hoàn tất của các thao tác bất đồng bộ khác nhau.

Nếu thứ tự là một phần của tính đúng đắn, cần quy định rõ thứ tự nào được bảo đảm và nơi nào cần đồng bộ.

## 7. Dispatch: từ sự kiện đến handler

**Dispatch** là quá trình quyết định và chuyển quyền thực thi đến handler phù hợp với một sự kiện hoặc yêu cầu.

Một bộ dispatcher có thể:

1. Nhận thông điệp/sự kiện.
2. Kiểm tra loại, khóa định tuyến hoặc metadata.
3. Tra cứu handler tương ứng.
4. Xác thực handler và quyền gọi.
5. Tạo ngữ cảnh thực thi hoặc đưa lời gọi vào queue.
6. Gọi handler và xử lý kết quả/lỗi.

~~~mermaid
sequenceDiagram
    participant S as Nguồn sự kiện
    participant Q as Hàng đợi
    participant D as Dispatcher
    participant H as Handler
    S->>Q: Đưa sự kiện vào queue
    Q->>D: Lấy sự kiện
    D->>D: Kiểm tra loại và tra cứu
    D->>H: Gọi handler phù hợp
    H-->>D: Kết quả hoặc lỗi
    D-->>Q: Hoàn tất / tiếp tục / retry theo chính sách
~~~

### 7.1. Một sự kiện có thể có nhiều handler

Một sự kiện có thể được gửi đến:

- Một handler được chọn duy nhất.
- Nhiều subscriber theo mô hình publish-subscribe.
- Một chuỗi middleware/filter trước handler chính.
- Một nhóm worker cùng tiêu thụ từ queue.

Các mô hình này có semantics khác nhau. Ví dụ, publish-subscribe có thể yêu cầu mỗi subscriber nhận một bản sự kiện; competing consumers có thể phân phối một thông điệp cho một worker trong nhóm. Không nên gọi tất cả là “callback” rồi giả định cùng cách giao nhận.

### 7.2. Dispatch đồng bộ và dispatch qua queue

| Mô hình | Hành vi | Ưu điểm | Đánh đổi |
|---|---|---|---|
| **Gọi trực tiếp handler** | Dispatcher gọi ngay handler trong cùng luồng điều khiển | Đơn giản, ít queue overhead | Handler chậm giữ dispatcher; dễ tái nhập |
| **Đưa vào queue** | Handler được gọi sau bởi consumer/worker | Tách nguồn sự kiện khỏi xử lý, điều chỉnh tải | Thêm độ trễ, queue có thể đầy, thứ tự phức tạp |
| **Dispatch trên worker pool** | Worker được chọn thực thi handler | Có thể chạy song song | Cần đồng bộ và kiểm soát thứ tự |
| **Dispatch theo actor/mailbox** | Thông điệp được đưa vào mailbox của thực thể sở hữu trạng thái | Có thể tuần tự hóa xử lý trong một actor | Cần quản lý mailbox, backpressure và lỗi actor |

## 8. Reentrancy và gọi lồng nhau

**Reentrancy (tái nhập)** xảy ra khi một thành phần đang xử lý một thao tác nhưng trước khi hoàn tất, luồng điều khiển quay lại gọi cùng thành phần đó lần nữa.

Điều này có thể xảy ra khi:

- Hàm đăng ký gọi callback đồng bộ ngay lập tức.
- Handler phát sinh sự kiện và dispatcher xử lý sự kiện đó ngay trên cùng call stack.
- Một callback gọi dịch vụ khác, dịch vụ đó lại gọi callback ban đầu.
- UI framework xử lý sự kiện lồng nhau trong khi trạng thái giao diện đang cập nhật.

Ví dụ:

~~~text
thành_phần_A:
    đánh_dấu trạng_thái = ĐANG_CẬP_NHẬT
    gọi thành_phần_B()

thành_phần_B:
    phát_sự_kiện()

dispatcher:
    gọi callback_A()

callback_A:
    gọi lại thành_phần_A()
~~~

Nếu lần gọi thứ hai quan sát trạng thái chưa hoàn chỉnh, nó có thể làm hỏng invariant của thành phần.

### Cách kiểm soát tái nhập

- Không gọi callback tùy ý trong khi giữ trạng thái nội bộ ở dạng chưa nhất quán.
- Nếu hợp đồng yêu cầu gọi sau, hãy đưa callback vào queue thay vì gọi inline.
- Dùng trạng thái rõ như INITIALIZING, UPDATING, READY để phát hiện lời gọi không hợp lệ.
- Giới hạn độ sâu gọi lồng nhau khi có nguy cơ đệ quy.
- Xác định callback có được phép gọi lại API của thành phần đang phát sự kiện không.

Đưa callback vào queue có thể giảm tái nhập trực tiếp, nhưng không loại bỏ mọi vấn đề đồng thời hoặc thứ tự. Callback được xử lý sau vẫn có thể chạy khi trạng thái đã thay đổi.

## 9. Đồng thời và an toàn dữ liệu khi dispatch

Nếu dispatcher có nhiều worker, hai callback có thể được gọi đồng thời. Cần phân biệt:

- **Một callback được gọi đồng thời nhiều lần:** cùng một handler nhận nhiều yêu cầu cùng lúc.
- **Nhiều callback khác nhau chạy đồng thời:** các handler khác nhau có thể sửa tài nguyên dùng chung.
- **Callback chuyển worker:** cùng một thao tác logic có thể tiếp tục ở luồng khác.
- **Callback tuần tự theo key:** cùng một đối tượng/khóa được xử lý tuần tự, nhưng các key khác nhau có thể chạy song song.

### 9.1. Những rủi ro

- Race condition khi nhiều handler đọc/ghi cùng dữ liệu.
- Deadlock khi callback lấy khóa theo thứ tự khác nhau.
- Dữ liệu ngữ cảnh bị lẫn nếu dùng TLS trong task có thể đổi worker.
- Callback chạy sau khi đối tượng sở hữu dữ liệu đã bị hủy.
- Thứ tự hoàn tất khác thứ tự nhận sự kiện.

### 9.2. Các chiến lược

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| **Single-threaded event loop** | Một luồng gọi các handler lần lượt | Trạng thái nhỏ, cần điều phối đơn giản |
| **Locking** | Bảo vệ vùng dữ liệu dùng chung | Có nhiều worker cần sửa cùng tài nguyên |
| **Immutable data** | Handler chỉ đọc bản dữ liệu không thay đổi | Nhiều người đọc, cập nhật theo phiên bản |
| **Message passing** | Chuyển dữ liệu qua queue thay vì cùng sửa trực tiếp | Các thành phần có quyền sở hữu riêng |
| **Per-key serialization** | Các thao tác cùng khóa chạy tuần tự | Cần bảo toàn thứ tự cho từng đối tượng |
| **Task-local context** | Context gắn với task thay vì worker thread | Task có thể suspend/resume trên worker khác |

Không có chiến lược nào tự động đúng cho mọi workload. Hãy chọn theo yêu cầu về thứ tự, thông lượng, độ trễ, khả năng mở rộng và quyền sở hữu trạng thái.

## 10. Vòng đời và quyền sở hữu callback

Callback thường giữ hoặc tham chiếu đến dữ liệu ngữ cảnh. Nếu callback được lưu lâu hơn đối tượng chứa dữ liệu, có thể phát sinh lỗi vòng đời.

Ví dụ:

~~~text
đối_tượng_A:
    đăng_ký callback sử dụng trạng_thái_của_A

đối_tượng_A bị hủy

sự_kiện xảy ra:
    dispatcher gọi callback
    callback truy cập trạng_thái_của_A đã không còn hợp lệ
~~~

Đây là dạng use-after-free hoặc truy cập đối tượng đã hết vòng đời, tùy mô hình quản lý bộ nhớ.

### 10.1. Ai sở hữu đăng ký?

Một hợp đồng callback nên xác định:

- Bên đăng ký có trách nhiệm hủy đăng ký không?
- Bên phát sự kiện có giữ tham chiếu mạnh đến callback không?
- Callback có giữ ngược tham chiếu đến đối tượng phát sự kiện không?
- Khi đối tượng bị hủy, đăng ký có tự động bị loại bỏ không?
- Nếu callback đã được đưa vào queue, hủy đăng ký có loại nó khỏi queue không?

### 10.2. Các cách quản lý vòng đời

- **Explicit unsubscribe:** bên đăng ký chủ động hủy khi không còn cần nhận sự kiện.
- **Scoped registration:** đăng ký gắn với một scope/handle; khi scope kết thúc thì đăng ký được thu hồi.
- **Weak reference:** registry không giữ đối tượng sống chỉ vì callback tham chiếu đến nó; cần kiểm tra đối tượng còn tồn tại khi gọi.
- **Cancellation token:** bên sở hữu báo rằng công việc hoặc callback không còn cần thực hiện.
- **Generation/version check:** callback kiểm tra phiên bản trạng thái trước khi áp dụng kết quả.

Các cách này phụ thuộc khả năng của runtime. Dù dùng cách nào, phải có quy tắc rõ cho trường hợp callback đã bắt đầu chạy khi hủy xảy ra.

### 10.3. Hủy đăng ký không nhất thiết hủy callback đang chạy

Hủy đăng ký có thể chỉ ngăn sự kiện trong tương lai tạo ra lần gọi mới. Nếu callback đã được lấy khỏi queue hoặc đang chạy, nó có thể tiếp tục. Nếu cần bảo đảm không còn callback nào đang hoạt động, API hủy phải có semantics chờ/quiescence rõ ràng.

## 11. Lỗi, kết quả và cancellation

Callback chạy sau khi nơi đăng ký đã trả về, nên lỗi có thể không truyền ngược qua stack của lời gọi đăng ký ban đầu.

Một cơ chế callback cần xác định:

1. Handler báo thành công/lỗi bằng giá trị, exception, event hay kênh riêng?
2. Dispatcher có bắt lỗi để tiếp tục xử lý sự kiện khác không?
3. Một subscriber lỗi có ảnh hưởng subscriber khác không?
4. Có retry không? Nếu có, callback có thể được gọi nhiều lần không?
5. Cancellation có được truyền đến thao tác I/O hoặc công việc nền không?
6. Kết quả đến sau khi caller đã hủy thì bị bỏ, lưu hay vẫn được xử lý?

### 11.1. Retry và xử lý lặp

Nếu một callback bị retry sau lỗi hoặc timeout, có thể xảy ra trường hợp lần đầu đã tạo tác dụng phụ nhưng phản hồi bị mất. Lần gọi lại có thể tạo tác dụng phụ trùng lặp.

Đối với handler có tác dụng phụ, cân nhắc:

- Idempotency key hoặc định danh sự kiện.
- Ghi nhận trạng thái xử lý để phát hiện duplicate.
- Retry có giới hạn và backoff.
- Phân loại lỗi có thể retry và lỗi không thể retry.
- Dead-letter queue hoặc cơ chế lưu thông điệp lỗi để điều tra.

### 11.2. Cancellation không phải rollback

Hủy callback hoặc task có nghĩa là yêu cầu ngừng tiếp tục công việc theo hợp đồng. Nó không tự động đảo ngược những tác dụng phụ đã xảy ra. Nếu handler đã gửi thông điệp hoặc cập nhật hệ thống ngoài, có thể cần thao tác bù riêng.

## 12. Thứ tự, bảo đảm giao nhận và backpressure

Khi sự kiện được phát nhanh hơn tốc độ xử lý, hàng đợi có thể tăng. Khi đó hệ thống cần chính sách về giới hạn và giao nhận.

### 12.1. Các thuộc tính giao nhận

| Thuộc tính | Câu hỏi |
|---|---|
| **At-most-once** | Sự kiện có thể bị mất nhưng không được giao lặp theo cơ chế này không? |
| **At-least-once** | Sự kiện có được thử giao cho đến khi xác nhận, và handler phải chịu duplicate không? |
| **Exactly-once effect** | Có bảo đảm hiệu ứng nghiệp vụ đúng một lần trong phạm vi xác định không? |
| **Ordering** | Sự kiện được xử lý theo thứ tự nào: toàn cục, theo queue, theo key hay không bảo đảm? |
| **Durability** | Sự kiện có tồn tại qua khi tiến trình/worker dừng không? |

Không nên dùng cụm “exactly once” mà không nêu phạm vi. Một hệ thống có thể giao thông điệp nhiều lần nhưng dùng idempotency để tạo hiệu ứng nghiệp vụ như một lần trong một kho dữ liệu nhất định.

### 12.2. Backpressure

**Backpressure** là cách điều tiết nguồn phát khi bên nhận không theo kịp. Một số chiến lược:

- Giới hạn kích thước queue.
- Từ chối hoặc trì hoãn sự kiện mới.
- Giảm tốc độ phát hoặc yêu cầu bên gửi chờ.
- Gộp sự kiện tương đương.
- Bỏ sự kiện cũ hoặc ít quan trọng theo chính sách.
- Tăng số worker trong giới hạn tài nguyên.

~~~mermaid
flowchart TD
    A["Nguồn phát sự kiện"] --> B["Queue có giới hạn"]
    B --> C["Dispatcher / worker"]
    C --> D["Handler"]
    B --> E{"Queue gần đầy?"}
    E -->|Không| F["Tiếp tục nhận"]
    E -->|Có| G["Backpressure"]
    G --> H["Giảm tốc / từ chối / gộp / bỏ theo chính sách"]
    H --> A
~~~

Tăng worker không phải giải pháp vô hạn: nó có thể làm tăng tranh chấp, kết nối, bộ nhớ và tải lên hệ thống phụ thuộc.

## 13. Tính đúng đắn và an toàn của dispatch

Một dispatcher là điểm quyết định **mã nào được gọi**. Nếu dữ liệu đầu vào có thể chọn tùy ý đích gọi, dispatcher trở thành ranh giới cần kiểm tra.

### 13.1. Kiểm tra đích gọi

- Chỉ tra cứu trong registry được phép.
- Kiểm tra handler có tồn tại và đang hoạt động không.
- Xác thực kiểu và cấu trúc đầu vào.
- Kiểm tra quyền của bên phát sự kiện hoặc yêu cầu.
- Giới hạn kích thước payload và số lần gọi.
- Xác định hành vi với loại sự kiện không hỗ trợ.

Không nên chuyển trực tiếp chuỗi đầu vào thành tên hàm tùy ý rồi gọi nếu không có allowlist và kiểm tra quyền phù hợp.

### 13.2. Callback có quyền của ai?

Callback có thể chạy với quyền của tiến trình hoặc thành phần sở hữu runtime, không nhất thiết là quyền của người phát sự kiện. Do đó cần xác định:

- Danh tính của caller được truyền theo cách nào?
- Handler có được phép truy cập tài nguyên thay caller không?
- Có cần kiểm tra authorization lại tại thời điểm dispatch?
- Callback có thể gọi các handler đặc quyền khác không?

Đăng ký callback không nên mặc nhiên trở thành cách vượt qua kiểm soát quyền của hệ thống.

## 14. Hiệu năng và quan sát đường dispatch

Lời gọi gián tiếp và callback có thể tăng tính linh hoạt, nhưng thêm một số chi phí:

| Thành phần chi phí | Nguyên nhân có thể |
|---|---|
| Lookup | Tra registry, bảng handler hoặc kiểu runtime |
| Allocation | Tạo đối tượng callback, event, closure hoặc message |
| Queueing | Đưa và lấy sự kiện khỏi hàng đợi |
| Scheduling | Chọn worker hoặc task tiếp theo |
| Synchronization | Khóa registry, queue hoặc trạng thái dùng chung |
| Context propagation | Gắn trace ID, request context hoặc cancellation |
| Retry | Thực hiện lại handler sau lỗi/timeout |

Không phải mọi lời gọi gián tiếp đều chậm đáng kể. Chi phí phụ thuộc tần suất, cách triển khai, locality của dữ liệu, số worker và độ nặng của công việc thực tế. Hãy đo thay vì suy luận từ tên cơ chế.

### 14.1. Trace một sự kiện xuyên suốt

Một dấu vết có ích nên liên kết được:

- Event/request ID.
- Nguồn phát và thời điểm phát.
- Queue hoặc route đã chọn.
- Handler được gọi và phiên bản handler.
- Worker/thread/task ID.
- Thời điểm bắt đầu, kết thúc và thời gian chờ queue.
- Kết quả, lỗi, retry và cancellation.

~~~text
event_id=evt-42
source=network-input
route=ORDER_CREATED
queue=orders
handler=process_order
task_id=task-81
worker_id=worker-3
queue_wait_ms=4
handler_duration_ms=27
result=success
~~~

Các giá trị trên chỉ là ví dụ. Không nên ghi toàn bộ payload hoặc dữ liệu nhạy cảm nếu không cần thiết để điều tra.

### 14.2. Phân biệt queue wait và handler time

Một callback có tổng thời gian hoàn tất dài có thể do:

- Sự kiện nằm lâu trong queue.
- Dispatcher chậm tra cứu hoặc thiếu worker.
- Handler thực hiện nhiều CPU work.
- Handler chờ I/O hoặc lock.
- Retry hoặc callback lồng nhau.

Tách các khoảng thời gian này giúp xác định đúng tầng cần cải thiện.

## 15. Tình huống thực tế: phân phối yêu cầu đến handler

Một dịch vụ nhận yêu cầu tạo, cập nhật và xóa hồ sơ. Thay vì viết một chuỗi điều kiện lớn ở mọi nơi, dịch vụ đăng ký handler theo loại yêu cầu.

~~~mermaid
flowchart TD
    A["Nhận message"] --> B["Xác thực nguồn và payload"]
    B --> C["Tra route theo message type"]
    C --> D{"Handler được đăng ký?"}
    D -->|Không| E["Báo loại không hỗ trợ"]
    D -->|Có| F["Đưa vào queue tương ứng"]
    F --> G["Worker lấy message"]
    G --> H["Gọi callback/handler"]
    H --> I{"Kết quả"}
    I -->|Thành công| J["Ghi nhận hoàn tất"]
    I -->|Lỗi retry được| K["Retry có giới hạn"]
    I -->|Lỗi không retry| L["Dead-letter / báo lỗi"]
    K --> F
~~~

### Những hợp đồng cần xác định

1. Mỗi loại message ánh xạ đến handler nào?
2. Handler nhận payload và context nào?
3. Có cho phép nhiều worker xử lý cùng loại message không?
4. Cùng một hồ sơ có cần xử lý tuần tự theo key không?
5. Handler có thể được gọi lặp khi retry không?
6. Khi handler lỗi, message được retry, đưa vào dead-letter hay từ chối?
7. Khi dịch vụ dừng, queue và callback đang chạy được xử lý ra sao?

### Ví dụ xử lý thứ tự theo key

Giả sử hai message cùng cập nhật hồ sơ X, còn message khác cập nhật hồ sơ Y. Hệ thống có thể bảo đảm:

- Các cập nhật của X được xử lý tuần tự.
- Các cập nhật của Y có thể chạy song song với X.
- Thứ tự giữa các hồ sơ khác nhau không được bảo đảm.

Điều này tăng khả năng song song nhưng vẫn giữ invariant cho từng hồ sơ. Tuy nhiên, nếu handler gọi thêm dịch vụ ngoài, cần cân nhắc idempotency và xử lý kết quả đến muộn.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Callback luôn là bất đồng bộ.” | Callback có thể được gọi đồng bộ, bất đồng bộ hoặc qua queue tùy hợp đồng. |
| “Callback async luôn chạy trên luồng khác.” | Event loop đơn luồng có thể gọi callback sau này trên cùng luồng. |
| “Đăng ký callback nghĩa là callback sẽ được gọi.” | Sự kiện có thể không xảy ra, bị hủy, không có handler hoặc bị mất theo chính sách giao nhận. |
| “Hủy đăng ký sẽ dừng callback đang chạy.” | Hủy có thể chỉ ngăn lần gọi tương lai; cần semantics riêng cho callback đang chạy/đã xếp hàng. |
| “FIFO bảo đảm thứ tự toàn cục.” | FIFO chỉ áp dụng trong phạm vi queue và cách enqueue được xác định. |
| “Nhiều worker luôn tăng thông lượng.” | Tranh chấp, queue, tài nguyên ngoài và đồng bộ có thể trở thành điểm nghẽn. |
| “Một callback lỗi thì dispatcher phải dừng.” | Cách cô lập và lan truyền lỗi phụ thuộc hợp đồng dispatcher. |
| “Dùng callback sẽ tránh mọi phụ thuộc.” | Callback vẫn có phụ thuộc về vòng đời, thứ tự, dữ liệu, quyền và scheduler. |
| “TLS đủ để giữ context cho mọi callback.” | Callback có thể chạy trên worker khác hoặc task được resume ở luồng khác. |
| “Retry bảo đảm thao tác chỉ xảy ra một lần.” | Retry có thể tạo duplicate; cần idempotency và theo dõi trạng thái. |

## 17. Bài tập vận dụng

### Bài 1 — Phân biệt trực tiếp và gián tiếp

Một hệ thống có hai cách xử lý:

~~~text
A:
    gọi xử_lý_tạo(record)

B:
    handler = registry[record.type]
    gọi(handler, record)
~~~

Hãy chỉ ra điểm khác nhau về cách chọn đích, khả năng mở rộng và các lỗi mới có thể xuất hiện ở B. Vì sao B cần xử lý trường hợp registry không có handler?

### Bài 2 — Callback đồng bộ hay bất đồng bộ?

Một hàm đăng ký callback. Có hai cách triển khai:

- Cách 1 gọi callback ngay trước khi hàm đăng ký trả về.
- Cách 2 đưa callback vào queue và gọi sau.

Hãy phân tích:

1. Khi nào callback có thể tái nhập?
2. Cách nào có thể làm thay đổi thứ tự quan sát?
3. Hủy đăng ký có ý nghĩa gì ở mỗi cách?
4. Nếu callback ném lỗi, ai chịu trách nhiệm xử lý?

### Bài 3 — Thiết kế dispatcher

Một dịch vụ có bốn loại sự kiện. Hãy thiết kế registry/route table, queue và worker. Nêu:

- Hành vi khi không có handler.
- Cách xác thực payload.
- Cách bảo đảm thứ tự theo một khóa dữ liệu.
- Chính sách retry và dead-letter.
- Cách quan sát thời gian chờ queue và thời gian xử lý.

### Bài 4 — Lỗi vòng đời callback

Đối tượng A đăng ký callback với event source B. A bị hủy nhưng B vẫn giữ callback. Khi sự kiện xảy ra, callback truy cập dữ liệu A.

Hãy mô tả lỗi có thể phát sinh và đề xuất ít nhất hai cách quản lý vòng đời. Phân biệt hủy đăng ký với hủy callback đã bắt đầu chạy.

### Bài 5 — Task migration và context

Một callback bắt đầu trên worker T1, chờ I/O rồi tiếp tục trên worker T2. Context request được lưu trong TLS của T1.

Hãy giải thích vì sao callback có thể đọc sai context, và đề xuất task-local/context propagation hoặc truyền context tường minh.

### Bài 6 — Backpressure

Nguồn phát 5.000 sự kiện/giây, handler xử lý trung bình 3.000 sự kiện/giây. Hãy giải thích vì sao queue tăng theo thời gian nếu tốc độ đầu vào tiếp tục cao hơn năng lực xử lý. Đề xuất các cách điều tiết và nêu đánh đổi của mỗi cách.

## 18. Checklist khảo sát lời gọi gián tiếp và callback

Khi gặp một hệ thống dispatch hoặc callback mới, hãy hỏi:

1. **Đích gọi được biểu diễn thế nào?** Con trỏ, interface, bảng handler, registry, command hay message route?
2. **Ai đăng ký và ai gọi?** Thành phần nào sở hữu registration và quyết định thời điểm dispatch?
3. **Callback đồng bộ hay bất đồng bộ?** Có thể chạy inline, qua queue hay worker khác?
4. **Hợp đồng gọi là gì?** Tham số, kết quả, lỗi, số lần gọi và thứ tự được quy định thế nào?
5. **Vòng đời ra sao?** Ai hủy đăng ký, callback đã xếp hàng có bị hủy không, đối tượng được giữ sống thế nào?
6. **Có tái nhập không?** Callback có thể gọi lại thành phần đang phát sự kiện không?
7. **Có chạy đồng thời không?** Dữ liệu dùng chung được bảo vệ hoặc phân vùng thế nào?
8. **Context được truyền ra sao?** Thread-local có phù hợp nếu task đổi worker không?
9. **Lỗi và cancellation được xử lý thế nào?** Retry có thể tạo tác dụng phụ trùng không?
10. **Queue có giới hạn không?** Backpressure, ordering và durability được bảo đảm trong phạm vi nào?
11. **Đích gọi có được kiểm tra quyền không?** Ai có quyền đăng ký và thực thi handler?
12. **Có thể quan sát đường đi không?** Event ID, route, handler, task/worker, queue wait và handler duration có được ghi nhận không?

Gọi gián tiếp, callback và dispatch là những cơ chế để quyết định **ai thực hiện thao tác tiếp theo và khi nào**. Khi hiểu rõ cách chọn đích, hợp đồng gọi, vòng đời đăng ký, hàng đợi, scheduler và các giới hạn đồng thời, ta có thể lần theo luồng điều khiển của phần mềm một cách chính xác — dù chương trình được viết bằng ngôn ngữ hay chạy trên runtime nào.
