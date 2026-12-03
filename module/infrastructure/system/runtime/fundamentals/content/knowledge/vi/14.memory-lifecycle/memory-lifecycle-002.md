# Quyền sở hữu, chia sẻ và chuyển giao trách nhiệm giải phóng

## 1. Vì sao vòng đời bộ nhớ cần có người chịu trách nhiệm?

Một chương trình có thể tạo ra hàng nghìn hoặc hàng triệu đối tượng trong lúc chạy. Những vùng nhớ đó có thể được nhiều hàm, module, thread hoặc task sử dụng. Để tránh dùng dữ liệu đã hết vòng đời hoặc giải phóng một vùng nhớ quá sớm, hệ thống cần biết **ai chịu trách nhiệm bảo đảm vùng nhớ còn hợp lệ và ai có quyền yêu cầu thu hồi nó**.

Khái niệm này gọi là **memory ownership (quyền sở hữu bộ nhớ)**. Ownership xác định trách nhiệm quản lý vòng đời của một vùng nhớ hoặc đối tượng: ai tạo hoặc nhận nó, ai được phép sử dụng, ai có thể chuyển quyền, và ai phải bảo đảm nó được thu hồi đúng lúc. Một tham chiếu có thể được chia sẻ cho nhiều bên, nhưng việc chia sẻ quyền truy cập không tự động có nghĩa tất cả các bên đều có quyền giải phóng.

Bài học thuộc chương **Vòng đời bộ nhớ** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Ta xem ownership như một hợp đồng thiết kế xuyên suốt các mô hình quản lý bộ nhớ: giải phóng tường minh, quản lý theo phạm vi, reference counting, garbage collection, arena và các API trao đổi dữ liệu giữa module.

| Khái niệm | Ý nghĩa |
|---|---|
| **Owner** | Thành phần chịu trách nhiệm quản lý vòng đời của vùng nhớ/đối tượng |
| **Borrower** | Thành phần được quyền sử dụng dữ liệu trong một khoảng thời gian hoặc theo điều kiện xác định, nhưng không sở hữu |
| **Reference/handle** | Cách một thành phần định vị hoặc truy cập đối tượng |
| **Lifetime** | Khoảng thời gian đối tượng/vùng nhớ còn hợp lệ để sử dụng |
| **Ownership transfer** | Chuyển trách nhiệm sở hữu từ bên này sang bên khác |
| **Shared ownership** | Nhiều bên cùng tham gia giữ đối tượng sống theo một quy tắc chung |
| **Reclamation** | Thu hồi hoặc đưa vùng nhớ trở lại cơ chế cấp phát |
| **Aliasing** | Nhiều tham chiếu cùng trỏ tới một đối tượng hoặc vùng nhớ |

**Có địa chỉ hoặc tham chiếu tới một đối tượng không đồng nghĩa đang sở hữu nó.** Một thành phần có thể đọc dữ liệu qua tham chiếu mượn mà không được phép giải phóng hoặc giữ tham chiếu đó lâu hơn lifetime đã cam kết.

## 2. Ownership, allocation và lifetime là ba khái niệm khác nhau

Ba khái niệm thường đi cùng nhau nhưng trả lời những câu hỏi khác nhau:

- **Allocation:** vùng nhớ được lấy từ đâu và được cấp phát như thế nào?
- **Ownership:** thành phần nào chịu trách nhiệm quản lý vòng đời và thu hồi?
- **Lifetime:** vùng nhớ còn hợp lệ trong khoảng thời gian nào?

Ví dụ, một runtime có thể cấp phát object từ arena cho một request. Arena là nơi cung cấp vùng nhớ; request handler hoặc request scope có thể là owner; lifetime của object kết thúc khi request scope được đóng và arena được reset. Một hàm con có thể nhận tham chiếu tới object để đọc, nhưng không sở hữu object đó.

| Tình huống | Allocation | Owner | Lifetime |
|---|---|---|---|
| Buffer do hàm tạo rồi giải phóng trước khi return | Native allocator | Hàm hiện tại | Trong thời gian hàm thực hiện |
| Object được quản lý bởi GC | Managed heap | GC/runtime theo reachability | Khi còn reachable theo quy tắc GC |
| Nhiều object trong request arena | Arena allocator | Request scope | Từ lúc tạo tới khi request kết thúc |
| Handle tới file | OS/runtime resource API | Thành phần giữ trách nhiệm đóng handle | Từ lúc mở tới lúc close |
| Tham chiếu mượn tới cache dùng chung | Có thể không có allocation mới | Cache/service quản lý object | Theo lifetime của cache/service |

Một object có thể được cấp phát bởi allocator A, được sở hữu bởi thành phần B và được nhiều thành phần C/D mượn để sử dụng. Không nên suy ra owner chỉ từ tên API cấp phát hoặc kiểu tham chiếu.

## 3. Owner và borrower: ai được làm gì?

### 3.1. Owner chịu trách nhiệm vòng đời

Owner thường có trách nhiệm:

- Bảo đảm object được khởi tạo trước khi công bố cho bên khác.
- Giữ object còn sống trong suốt thời gian borrower được phép sử dụng.
- Quyết định khi nào object không còn cần thiết.
- Thực hiện hoặc yêu cầu giải phóng đúng allocator/runtime.
- Ngăn giải phóng khi vẫn còn borrower hợp lệ.
- Xử lý lỗi và cleanup nếu khởi tạo chỉ hoàn thành một phần.

Owner có thể là một hàm, object quản lý, module, request scope, container, runtime hoặc cơ chế GC. Không nhất thiết phải là một biến cụ thể.

### 3.2. Borrower chỉ dùng theo hợp đồng

Borrower được cung cấp quyền truy cập có giới hạn. Hợp đồng cần trả lời:

- Có được đọc, ghi hay chỉ đọc?
- Có được giữ tham chiếu sau khi hàm hiện tại kết thúc không?
- Có được chuyển tham chiếu cho thành phần khác không?
- Owner có thể giải phóng object trong lúc borrower đang sử dụng không?
- Borrower có được phép tự giải phóng không?

Ví dụ:

~~~text
owner:
    record = create_record()
    process_record_borrowed(record)
    destroy_record(record)

borrower process_record_borrowed(record):
    đọc và xử lý record
    không lưu tham chiếu ra ngoài
    không giải phóng record
~~~

Đây là giả mã minh họa một hàm nhận tham chiếu mượn. Hàm borrower chỉ sử dụng object trong thời gian lời gọi; owner tiếp tục chịu trách nhiệm và giải phóng sau khi borrower hoàn tất.

### 3.3. Borrowing không làm object sống lâu hơn

Nếu owner giải phóng object khi borrower vẫn giữ tham chiếu, borrower có thể truy cập vùng nhớ đã được tái sử dụng. Đó là **use-after-free**. Vì vậy, hợp đồng borrowing phải bảo đảm borrower kết thúc trước khi owner thu hồi object, hoặc phải có cơ chế khác giữ object sống trong suốt thời gian truy cập.

Một tham chiếu mượn không tự kéo dài lifetime chỉ vì nó còn lưu địa chỉ. Cần có quy tắc thực thi hoặc cơ chế quản lý để bảo đảm điều đó.

## 4. Unique ownership: một owner chịu trách nhiệm chính

### 4.1. Ý tưởng sở hữu duy nhất

**Unique ownership (sở hữu duy nhất)** nghĩa là tại một thời điểm chỉ có một thành phần chịu trách nhiệm chính cho vòng đời object. Các thành phần khác có thể mượn object, nhưng không được tự ý giải phóng hoặc chuyển giao quyền sở hữu.

~~~text
Application
    |
    v
Owner A ----borrow----> Function B
    |
    +----borrow--------> Function C
    |
    +----destroy-------> Allocator
~~~

Mô hình này làm rõ ai chịu trách nhiệm kết thúc vòng đời. Nó đặc biệt hữu ích cho tài nguyên có một chủ sở hữu logic, như buffer tạm, file handle, socket hoặc object được tạo để xử lý một công việc.

### 4.2. Ưu điểm

- Trách nhiệm giải phóng rõ ràng.
- Ít mơ hồ về việc bên nào có quyền destroy/deallocate.
- Dễ phát hiện double free và ownership transfer sai.
- Có thể quản lý lifetime theo scope hoặc theo quan hệ cha-con.
- Giảm nhu cầu reference counting nếu không thật sự cần chia sẻ quyền sở hữu.

### 4.3. Giới hạn

Unique ownership không có nghĩa chỉ một thành phần được đọc object. Có thể có nhiều borrower cùng lúc nếu hợp đồng cho phép và lifetime được bảo đảm. Tuy nhiên, nếu nhiều thành phần cần giữ object sống độc lập sau khi owner ban đầu kết thúc, cần chuyển ownership hoặc dùng shared ownership.

Một object có thể được chuyển qua nhiều owner theo thời gian, nhưng tại mỗi thời điểm vẫn chỉ có một owner chịu trách nhiệm chính.

## 5. Shared ownership: nhiều bên cùng giữ object sống

### 5.1. Khi nào cần shared ownership?

Một số object được nhiều thành phần sử dụng độc lập và không thể gắn lifetime của nó với một owner duy nhất. Ví dụ:

- Cache dùng chung cho nhiều request.
- Cấu hình được nhiều dịch vụ giữ tham chiếu.
- Tác vụ bất đồng bộ được nhiều thành phần cùng theo dõi.
- Một object đồ họa được nhiều scene hoặc node tham chiếu.
- Kết quả tính toán được nhiều consumer sử dụng với thời điểm kết thúc khác nhau.

**Shared ownership** cho phép nhiều bên cùng tham gia giữ object sống. Một cơ chế phổ biến là **reference counting (đếm tham chiếu)**: mỗi owner được ghi nhận; khi số owner còn hiệu lực về 0, object có thể được thu hồi.

### 5.2. Reference counting hoạt động thế nào?

~~~text
create object:
    strong_count = 1

share ownership:
    strong_count = strong_count + 1

release ownership:
    strong_count = strong_count - 1
    if strong_count == 0:
        destroy object
        reclaim memory
~~~

Đây là mô hình khái niệm. Thực tế còn phải xử lý việc tăng/giảm count an toàn đa luồng, trạng thái object đang hủy, weak reference và lỗi khi cấp phát control block.

### 5.3. Ưu điểm và chi phí

| Ưu điểm | Chi phí/đánh đổi |
|---|---|
| Object sống tới khi owner cuối cùng nhả quyền | Mỗi lần chia sẻ/nhả có thể phải cập nhật reference count |
| Nhiều thành phần có thể quản lý lifetime độc lập | Khó xác định owner logic chịu trách nhiệm chính |
| Có thể thu hồi xác định khi count về 0 | Chu trình strong reference có thể gây leak |
| Phù hợp với object được chia sẻ qua nhiều nhánh công việc | Cần xử lý đồng bộ và thứ tự hủy trong đa luồng |
| Không cần quét toàn bộ heap để xác định object unreachable | Reference counting không tự phát hiện mọi chu trình không còn hữu ích |

Shared ownership chỉ quản lý **lifetime**, không tự làm cho nội dung object thread-safe. Nếu nhiều owner cùng ghi dữ liệu, vẫn cần lock, atomic, immutable data hoặc một quy tắc đồng bộ khác.

## 6. Strong reference, weak reference và chu trình tham chiếu

### 6.1. Strong reference

**Strong reference** là tham chiếu góp phần giữ object sống trong mô hình reference counting. Khi strong count lớn hơn 0, object chưa được thu hồi theo quy tắc đơn giản của reference counting.

### 6.2. Weak reference

**Weak reference** cho phép quan sát hoặc tìm lại object mà không làm tăng strong count. Nếu object đã bị thu hồi, thao tác nâng weak reference thành strong reference sẽ thất bại hoặc trả về trạng thái “không còn tồn tại”.

Weak reference hữu ích cho:

- Cache không muốn giữ object sống vô thời hạn.
- Quan hệ parent/child hoặc back-reference.
- Observer/listener không muốn tạo vòng giữ sống.
- Registry tham chiếu tới object có vòng đời được quản lý nơi khác.

### 6.3. Reference cycle

Giả sử A giữ strong reference tới B và B giữ strong reference tới A:

~~~mermaid
flowchart LR
    A["Object A<br/>strong count 1"] --> B["Object B<br/>strong count 1"]
    B --> A
~~~

Nếu bên ngoài bỏ hết tham chiếu tới A và B, hai object vẫn giữ strong count của nhau. Reference count không về 0, nên cả hai có thể không được thu hồi dù không còn reachable từ phần còn lại của ứng dụng.

Một cách xử lý là biến một chiều quan hệ thành **weak reference**, hoặc dùng tracing GC có khả năng nhận diện object không còn reachable từ root. Không phải mọi đồ thị tham chiếu đều cần weak reference; chỉ cần xác định rõ quan hệ nào thực sự phải giữ object sống.

### 6.4. Weak reference cần kiểm tra trước khi dùng

Không nên kiểm tra weak reference còn sống rồi sau đó dùng raw pointer mà không giữ strong ownership trong khoảng thời gian sử dụng. Object có thể bị thu hồi giữa hai thao tác. Cần nâng weak reference thành strong reference một cách nguyên tử hoặc dùng cơ chế lock/handle do runtime cung cấp.

## 7. Ownership transfer: chuyển giao trách nhiệm

### 7.1. Khi nào cần chuyển ownership?

Một thành phần tạo object nhưng muốn thành phần khác tiếp tục quản lý và cuối cùng giải phóng nó. Khi đó, bên tạo chuyển ownership cho bên nhận.

Ví dụ:

~~~text
function create_buffer():
    buffer = allocate(4096)
    return transfer_ownership(buffer)

caller:
    buffer = create_buffer()
    use(buffer)
    release(buffer)
~~~

Sau khi transfer thành công, caller trở thành owner mới. Bên tạo không còn được giải phóng object hoặc sử dụng nó như thể vẫn sở hữu, trừ khi hợp đồng cho phép một tham chiếu mượn riêng.

### 7.2. Transfer khác với copy

| Hành động | Điều xảy ra | Trách nhiệm |
|---|---|---|
| **Copy dữ liệu** | Tạo vùng/object khác chứa dữ liệu tương đương | Hai vùng có vòng đời riêng |
| **Copy tham chiếu** | Tạo thêm đường truy cập tới cùng object | Ownership không tự đổi; cần quy tắc chia sẻ |
| **Borrow** | Cho bên khác sử dụng object trong lifetime xác định | Owner cũ giữ trách nhiệm |
| **Transfer/move** | Chuyển quyền sở hữu tới bên nhận | Bên nhận chịu trách nhiệm sau transfer |
| **Share ownership** | Thêm một owner theo cơ chế chia sẻ | Nhiều owner cùng giữ object sống |

Copy tham chiếu thô không tự tạo shared ownership. Nếu hai bên đều nghĩ mình là owner và cùng deallocate, có thể xảy ra double free. Nếu không bên nào nhận trách nhiệm, object có thể bị leak.

### 7.3. Move semantics và trạng thái sau chuyển

Một số runtime/API hỗ trợ **move semantics**: chuyển quyền sở hữu và trạng thái quản lý mà không sao chép payload lớn. Sau khi move, biến hoặc handle nguồn thường được đưa về trạng thái rỗng/không còn sở hữu theo hợp đồng.

~~~text
source owns buffer
        |
        | move(buffer)
        v
destination owns buffer

source:      empty / moved-from
destination: valid owner
~~~

Trạng thái moved-from cụ thể tùy API. Không nên tiếp tục dùng hoặc giải phóng nguồn như owner cũ nếu hợp đồng nói quyền đã được chuyển.

### 7.4. Transfer cần có tính rõ ràng khi lỗi

API cần xác định ownership chuyển ở thời điểm nào:

- Chuyển ngay khi gọi hàm hay chỉ khi hàm thành công?
- Nếu bên nhận từ chối dữ liệu, ai phải giải phóng?
- Nếu khởi tạo bên nhận thất bại giữa chừng, quyền quay lại bên gửi hay object bị hủy?
- Bên nhận có thể giữ tham chiếu sau khi hàm return không?

Một hợp đồng tốt mô tả rõ **ownership transfer on success**, **ownership retained on failure** hoặc quy tắc tương đương. Nếu không, các đường lỗi rất dễ gây leak hoặc double free.

## 8. Borrowing, aliasing và quyền đọc/ghi

### 8.1. Aliasing

**Aliasing** xảy ra khi nhiều tham chiếu cùng định vị một vùng nhớ:

~~~text
reference_A ----+
               |
               v
             Object X
               ^
reference_B ----+
~~~

Aliasing là bình thường trong phần mềm: nhiều module có thể đọc cùng một cấu hình, nhiều task có thể quan sát cache hoặc nhiều node cùng tham chiếu object đồ họa. Vấn đề xuất hiện khi một tham chiếu làm thay đổi hoặc kết thúc lifetime mà tham chiếu khác vẫn đang sử dụng.

### 8.2. Shared read và mutable access

Một quy tắc thiết kế hữu ích:

- Nhiều borrower có thể đọc đồng thời nếu dữ liệu không thay đổi hoặc có đồng bộ phù hợp.
- Ghi dữ liệu cần quyền độc quyền, lock, atomic hoặc cơ chế đồng bộ được định nghĩa.
- Không để owner giải phóng object khi còn borrower đang sử dụng.
- Không để một raw pointer sống vượt lifetime của owner.

Một số hệ thống kiểu dữ liệu thực thi quy tắc **nhiều immutable borrow hoặc một mutable borrow**. Đây là mô hình mạnh giúp ngăn aliasing gây lỗi. Các runtime khác không kiểm tra ở compile time; ứng dụng phải tự quản lý hợp đồng.

### 8.3. Read-only không đồng nghĩa immutable tuyệt đối

Một tham chiếu được khai báo chỉ đọc có thể ngăn chính borrower ghi qua tham chiếu đó, nhưng một tham chiếu khác vẫn có thể thay đổi object. Nếu cần tính nhất quán, phải bảo đảm không có writer đồng thời hoặc dùng đồng bộ thích hợp.

**Const/read-only ở một đường truy cập không tự chứng minh object bất biến trên toàn hệ thống.**

## 9. Ownership trong container, collection và object graph

Một collection có thể:

- **Own các phần tử:** khi phần tử bị xóa khỏi collection, collection chịu trách nhiệm hủy/giải phóng theo hợp đồng.
- **Chỉ giữ borrowed reference:** phần tử do nơi khác sở hữu; collection phải bỏ tham chiếu trước khi owner thu hồi.
- **Chia sẻ ownership:** collection giữ strong reference hoặc handle góp phần giữ phần tử sống.
- **Dùng handle/index:** collection quản lý slot; bên ngoài giữ ID thay vì raw pointer, và phải kiểm tra ID còn hợp lệ khi truy cập.

Ví dụ:

~~~text
Scene owns Node objects
    |
    +-- parent reference --> child
    |
    +-- lookup table ------> node ID

Renderer borrows Node while drawing
Physics system borrows Node while simulating
~~~

Nếu Scene xóa Node trong khi Renderer vẫn đang dùng tham chiếu, có thể xảy ra use-after-free. Hệ thống có thể giải quyết bằng cách:

- Chỉ xóa ở một phase an toàn sau khi các borrower hoàn tất.
- Dùng shared ownership nếu lifetime độc lập thật sự cần thiết.
- Dùng handle có generation/version để phát hiện ID cũ.
- Dùng snapshot hoặc immutable view cho từng phase.
- Đồng bộ truy cập và xóa theo một protocol rõ ràng.

Không nên chọn shared ownership cho mọi object chỉ để tránh nghĩ về lifetime. Nó có chi phí và có thể che khuất trách nhiệm sở hữu thật sự.

## 10. Ownership theo scope, RAII và cleanup xác định

### 10.1. Scope-based ownership

Một object có thể được gắn với scope: khi scope kết thúc, owner tự động hoặc tường minh giải phóng tài nguyên.

~~~text
begin request_scope
    buffer = allocate()
    config_view = borrow(global_config)
    process(buffer, config_view)
end request_scope
    release buffer
~~~

Scope có thể là block, function, request, transaction, task hoặc một phase xử lý. Vùng nhớ và tài nguyên cần có lifetime không vượt quá scope, trừ khi ownership được chuyển ra ngoài.

### 10.2. RAII và deterministic cleanup

**RAII (Resource Acquisition Is Initialization)** là một cách tổ chức phổ biến: tài nguyên được gắn với object quản lý; khi object quản lý kết thúc lifetime, destructor/finalizer theo hợp đồng sẽ giải phóng tài nguyên.

Ưu điểm:

- Cleanup gắn với vòng đời rõ ràng.
- Có thể giải phóng khi return sớm hoặc khi xử lý lỗi nếu runtime bảo đảm cleanup.
- Giảm quên close/free.
- Giúp thể hiện ownership trong cấu trúc chương trình.

RAII thường gắn với ngôn ngữ hỗ trợ destructor và deterministic lifetime, nhưng nguyên tắc rộng hơn: **đóng gói tài nguyên cùng owner và bảo đảm cleanup ở mọi đường thoát**.

### 10.3. Cleanup phải chạy đúng một lần

Một tài nguyên có thể được đóng hoặc giải phóng đúng một lần. Nếu cleanup chạy hai lần, có thể gặp double free hoặc double close; nếu không chạy, có thể leak. Owner nên quản lý trạng thái rõ ràng:

~~~text
ResourceOwner:
    state = OPEN

close():
    if state == OPEN:
        close_handle()
        state = CLOSED
~~~

Đây là giả mã. Trong đa luồng, việc kiểm tra và cập nhật trạng thái phải được đồng bộ nếu nhiều bên có thể cùng gọi close.

## 11. Ownership trong garbage-collected runtime

### 11.1. GC thay đổi cách thu hồi, không loại bỏ mọi ownership

Trong runtime có **tracing garbage collection**, ứng dụng thường không gọi deallocate từng object. Collector tìm object còn reachable từ các root như stack, global data, register state được runtime nhận diện hoặc handle được đăng ký; object không còn reachable có thể được thu hồi.

Điều đó không có nghĩa mọi object đều không có owner theo nghĩa thiết kế. Ứng dụng vẫn cần biết:

- Thành phần nào chịu trách nhiệm đóng tài nguyên bên ngoài?
- Ai được phép thay đổi object dùng chung?
- Ai giữ tham chiếu làm object sống?
- Khi nào một object không còn cần thiết về mặt nghiệp vụ?
- Có thể bỏ tham chiếu hoặc hủy subscription khi nào?

GC tự động quản lý **bộ nhớ trong heap mà collector kiểm soát**, không tự động đóng mọi file, socket, transaction hoặc GPU resource.

### 11.2. Reachability và logical ownership

Một object còn reachable nghĩa là collector thấy có đường tham chiếu từ root, không nhất thiết object còn cần thiết về mặt nghiệp vụ. Ví dụ một cache vô tình giữ tham chiếu tới hàng triệu kết quả cũ; GC không thu hồi vì chúng vẫn reachable.

Do đó, **logical ownership** vẫn quan trọng: cache cần chính sách eviction; registry cần unregister; observer cần unsubscribe; session cần hết hạn và bỏ tham chiếu.

### 11.3. Finalizer không phải thay thế cleanup tường minh

Một số runtime cung cấp finalizer hoặc callback khi object được thu hồi. Thời điểm chạy thường không xác định; finalizer có thể bị trì hoãn, không chạy khi process kết thúc đột ngột hoặc tạo thêm vấn đề nếu object được phục hồi tham chiếu.

Với tài nguyên cần đóng đúng thời điểm, nên dùng cơ chế close/dispose tường minh hoặc scope quản lý. Finalizer phù hợp hơn như lớp bảo vệ dự phòng cho một số tài nguyên, không phải hợp đồng duy nhất.

## 12. Ownership và allocator: phải giải phóng đúng nơi

Object có thể được cấp phát bởi một allocator, nhưng deallocation phải tuân thủ đúng hợp đồng allocator:

~~~text
memory = allocator_A.allocate(size)

allocator_B.deallocate(memory)  // Sai nếu B không tương thích A
~~~

Allocator có thể dùng metadata, heap, size class, alignment và chính sách riêng. Giải phóng qua allocator khác có thể gây heap corruption, crash hoặc leak.

Ở ranh giới module/FFI, cần quy định:

- Module nào cấp phát object?
- Module nào được phép giải phóng?
- Có API destroy/free tương ứng không?
- Allocator có được chia sẻ giữa hai module không?
- Runtime/CRT của hai bên có tương thích không?
- Ai giải phóng nếu khởi tạo thất bại?

Một mẫu API thường an toàn là module tạo object cung cấp luôn thao tác hủy:

~~~text
handle = library_create_item()
...
library_destroy_item(handle)
~~~

Bên gọi không cần biết object được cấp phát từ heap nào hoặc layout nội bộ ra sao. Module sở hữu thực hiện cleanup bằng allocator phù hợp.

## 13. Ownership qua API, module và FFI boundary

Khi dữ liệu đi qua API, ownership cần được thể hiện rõ. Một chữ ký hàm có thể không nói hết hợp đồng, nên tài liệu API cần mô tả lifetime và trách nhiệm.

| Kiểu hợp đồng | Bên gọi | Bên nhận |
|---|---|---|
| **Borrowed input** | Giữ ownership và bảo đảm dữ liệu sống trong thời gian gọi | Chỉ dùng trong lifetime cam kết, không free |
| **Owned input transfer** | Chuyển quyền; không tiếp tục giải phóng như owner | Nhận trách nhiệm cleanup |
| **Borrowed output** | Nhận tham chiếu tạm | Không giữ quá lifetime của owner |
| **Owned output** | Nhận object và trách nhiệm giải phóng theo API | Cấp phát và chuyển ownership rõ ràng |
| **Shared handle** | Có thể giữ một strong reference theo giao thức | Quản lý count/retain-release |
| **Opaque handle** | Dùng ID/handle qua API | Module sở hữu giữ cấu trúc nội bộ và cung cấp destroy |

### 13.1. Opaque handle

Opaque handle giúp che giấu layout và allocator nội bộ:

~~~text
handle = service_open(configuration)
service_execute(handle, input)
service_close(handle)
~~~

Caller không trực tiếp dereference cấu trúc nội bộ. API quy định handle được dùng trong khoảng thời gian nào, thao tác nào thread-safe, và ai gọi `service_close`.

### 13.2. Không trả borrowed pointer nếu lifetime không thể bảo đảm

Một hàm có thể trả con trỏ tới buffer nội bộ của mình:

~~~text
function get_name():
    local_buffer = build_name()
    return pointer_to(local_buffer)
~~~

Nếu buffer nằm trong stack frame và bị thu hồi khi hàm return, con trỏ trả về sẽ dangling. Ngay cả khi buffer nằm trong object nội bộ, API cần nói rõ tham chiếu còn hợp lệ tới khi nào, ví dụ tới lần gọi tiếp theo, tới khi object owner bị đóng hoặc tới khi lock được nhả.

Nếu caller cần giữ dữ liệu lâu hơn, API có thể:

- Trả bản copy do caller sở hữu.
- Chuyển ownership của buffer.
- Trả shared handle/reference.
- Cho caller cung cấp buffer đích.
- Dùng callback trong thời gian dữ liệu được bảo đảm sống.

## 14. Ownership trong môi trường đa luồng

### 14.1. Chia sẻ tham chiếu không bảo đảm an toàn đồng thời

Nhiều thread có thể giữ tham chiếu tới cùng object. Nếu một thread giải phóng object trong khi thread khác đang đọc/ghi, có thể xảy ra use-after-free. Nếu hai thread cùng giải phóng, có thể double free.

Cần tách hai vấn đề:

- **Lifetime safety:** object còn sống trong toàn bộ thời gian truy cập.
- **Data-race safety:** các thao tác đọc/ghi đồng thời tuân thủ quy tắc đồng bộ.

Reference counting có thể giúp giữ lifetime, nhưng không tự bảo vệ các trường dữ liệu bên trong. Lock có thể bảo vệ dữ liệu, nhưng nếu owner giải phóng object trước khi thread lấy lock thì lock cũng không cứu được tham chiếu dangling.

### 14.2. Publish và revoke reference

Khi owner công bố tham chiếu cho thread khác, cần bảo đảm:

1. Object đã được khởi tạo hoàn chỉnh trước khi công bố.
2. Thread nhận thấy trạng thái đã khởi tạo theo memory-ordering contract.
3. Lifetime được giữ trong lúc thread sử dụng.
4. Owner chỉ thu hồi sau khi các borrower đã hoàn tất hoặc bị hủy an toàn.

Tương tự, khi thu hồi một tham chiếu, cần ngăn borrower mới bắt đầu và chờ hoặc đồng bộ với borrower hiện tại.

### 14.3. Reference counting đa luồng

Nếu strong reference có thể được tạo/nhả từ nhiều thread, count cần được cập nhật theo cơ chế an toàn đa luồng, thường dùng atomic hoặc lock. Tuy nhiên:

- Atomic count không làm các trường object tự thread-safe.
- Tăng count từ một raw pointer đã có thể dangling là không an toàn.
- Cần giao thức để lấy strong reference từ weak handle một cách nguyên tử.
- Việc destructor chạy trên thread nào cũng cần được xem xét nếu cleanup phụ thuộc thread affinity.

## 15. Reclamation nâng cao: hazard pointer, epoch và RCU

Trong cấu trúc dữ liệu lock-free hoặc read-mostly, việc biết khi nào một node không còn được thread nào truy cập có thể khó. Một thread có thể vừa đọc con trỏ tới node, trong khi thread khác xóa node và muốn giải phóng ngay. Nếu giải phóng quá sớm, thread đọc sẽ dùng-after-free.

Một số kỹ thuật trì hoãn reclamation:

### 15.1. Hazard pointers

Thread công bố con trỏ mà nó đang sử dụng vào một vùng hazard được hệ thống quan sát. Khi một node bị xóa khỏi cấu trúc, node chưa được giải phóng cho tới khi không còn hazard nào trỏ tới nó. Thread cần công bố hazard và xác minh con trỏ vẫn hợp lệ theo protocol trước khi dereference.

### 15.2. Epoch-based reclamation

Các thread tham gia vào một epoch hoặc critical section. Node bị loại bỏ được đưa vào danh sách chờ; chỉ khi mọi thread đã đi qua một mốc an toàn, node mới được thu hồi. Cách này có thể giảm chi phí kiểm tra từng tham chiếu, nhưng một thread bị treo trong epoch có thể làm trì hoãn reclamation.

### 15.3. Read-copy-update (RCU)

Trong mô hình RCU, reader truy cập dữ liệu theo một giao thức đọc nhẹ; writer công bố phiên bản mới rồi trì hoãn giải phóng phiên bản cũ tới khi các reader trước đó đã đi qua quiescent state/grace period.

Các kỹ thuật này giải quyết **thời điểm thu hồi an toàn**, không phải allocator tổng quát hay cơ chế đồng bộ mọi trường dữ liệu. Chúng có độ phức tạp cao và chỉ nên dùng khi workload/đo lường cho thấy cần thiết.

## 16. Partial initialization và ownership khi có lỗi

Một object có thể được khởi tạo qua nhiều bước:

1. Cấp phát vùng nhớ.
2. Khởi tạo metadata.
3. Mở file hoặc kết nối.
4. Nạp dữ liệu.
5. Đăng ký callback.
6. Công bố object cho bên khác.

Nếu bước 4 thất bại, owner phải biết những tài nguyên nào đã được tạo và dọn dẹp đúng phần đó. Không được công bố object như thể đã hoàn chỉnh.

~~~text
create_service():
    memory = allocate()
    if memory failed:
        return error

    handle = open_resource()
    if handle failed:
        deallocate(memory)
        return error

    if initialize(memory, handle) failed:
        close(handle)
        deallocate(memory)
        return error

    return transfer_ownership(service)
~~~

Đây là giả mã. Mục tiêu là thể hiện **mỗi tài nguyên có owner ngay khi được tạo**, và đường lỗi giải phóng mọi tài nguyên đã nhận trách nhiệm. Trong hệ thống phức tạp, có thể dùng cleanup stack, scope guard hoặc object quản lý từng tài nguyên để tránh bỏ sót.

## 17. Những lỗi ownership thường gặp

| Lỗi | Nguyên nhân | Hậu quả |
|---|---|---|
| **Memory leak** | Không có owner giải phóng hoặc object vẫn bị giữ tham chiếu ngoài ý muốn | Bộ nhớ tăng dần |
| **Use-after-free** | Borrower dùng object sau khi owner thu hồi | Dữ liệu sai, crash, lỗ hổng |
| **Double free** | Nhiều bên nghĩ mình là owner và cùng giải phóng | Heap corruption |
| **Dangling reference** | Tham chiếu sống lâu hơn object | Truy cập vùng nhớ không còn hợp lệ |
| **Ownership lost** | Chuyển hoặc ghi đè handle mà không lưu trách nhiệm cleanup | Leak |
| **Premature release** | Owner kết thúc lifetime trong khi borrower còn dùng | Use-after-free |
| **Reference cycle** | Các strong reference giữ nhau sống | Leak trong reference counting |
| **Allocator mismatch** | Giải phóng bằng allocator không tương thích | Corruption hoặc crash |
| **Invalid transfer** | Bên gửi vẫn dùng như owner sau khi chuyển | Double free hoặc race |
| **Resource leak** | Object hết vòng đời nhưng file/socket/handle chưa được đóng | Cạn tài nguyên hệ thống |

### 17.1. Dấu hiệu cần chú ý

- Memory usage tăng theo số request dù tải đã giảm.
- Crash xảy ra trong allocator nhưng lỗi ghi đè xuất hiện từ trước.
- Lỗi chỉ xuất hiện khi chạy đa luồng hoặc khi thay đổi timing.
- Object vẫn còn trong heap dù nghiệp vụ đã kết thúc.
- Module A hủy object mà module B vẫn giữ pointer.
- Plugin unload xong nhưng callback hoặc object vẫn tham chiếu mã của plugin.
- File/socket/handle tăng dần dù object count không tăng.

Một lỗi ownership có thể xuất hiện rất lâu sau thao tác gây ra nó. Cần theo dõi allocation, owner, transfer và deallocation, không chỉ stack trace tại nơi crash.

## 18. Thiết kế hợp đồng ownership cho API

Mỗi API nhận hoặc trả object nên mô tả tối thiểu:

| Câu hỏi | Điều cần ghi rõ |
|---|---|
| **Ai tạo?** | API, caller hay module khác |
| **Ai sở hữu sau lời gọi?** | Caller, callee, container hay shared owners |
| **Borrow hay transfer?** | Bên nhận chỉ dùng tạm hay nhận quyền quản lý |
| **Lifetime kéo dài tới đâu?** | Tới khi return, tới khi close, tới khi owner kết thúc hay theo handle |
| **Ai giải phóng?** | Hàm/API cụ thể và allocator tương ứng |
| **Có được chia sẻ không?** | Số owner, retain/release, weak handle hoặc quy tắc khác |
| **Có thread-safe không?** | Lifetime và dữ liệu có thể truy cập đồng thời theo cách nào |
| **Nếu lỗi thì sao?** | Ownership có chuyển không, tài nguyên nào được cleanup |

Ví dụ hợp đồng API:

~~~text
create_buffer(size):
    On success:
        returns owned buffer
        caller must call buffer_destroy()
    On failure:
        returns error
        no buffer ownership is transferred

process_buffer(buffer):
    borrows buffer for the duration of the call
    does not retain or destroy it
~~~

Hợp đồng này giúp caller biết rõ phải destroy buffer và có thể truyền buffer cho `process_buffer` mà không chuyển ownership. API thực tế cần nêu thêm alignment, kích thước, thread-safety và điều kiện hủy nếu liên quan.

## 19. Kiểm thử và chẩn đoán vòng đời

### 19.1. Kiểm thử ownership paths

Nên kiểm tra các đường đi:

- Thành công bình thường.
- Return sớm hoặc lỗi giữa khởi tạo.
- Ownership transfer thành công và thất bại.
- Nhiều borrower sử dụng đồng thời.
- Owner kết thúc khi borrower còn hoạt động.
- Double close/free hoặc lặp cleanup.
- Object nằm trong cycle.
- Plugin/module bị unload trong khi còn tham chiếu.
- Cancellation/timeout khi tài nguyên đang được sử dụng.

### 19.2. Công cụ hỗ trợ

Tùy runtime và nền tảng:

- **AddressSanitizer:** phát hiện nhiều lỗi như use-after-free, out-of-bounds và double free trong cấu hình hỗ trợ.
- **Leak sanitizer/heap profiler:** theo dõi allocation còn sống và nơi cấp phát.
- **Valgrind hoặc công cụ tương đương:** kiểm tra một số lỗi bộ nhớ và truy cập không hợp lệ.
- **GC heap profiler:** xem object graph, retaining path và object sống lâu.
- **Runtime tracing:** theo dõi task, handle, retain/release và lifecycle events.
- **OS resource monitor:** quan sát file descriptors, handles, sockets và memory mappings.

Không công cụ nào chứng minh ownership đúng trong mọi đường đi. Công cụ hỗ trợ tìm lỗi; hợp đồng API và thiết kế lifetime vẫn phải rõ ràng.

### 19.3. Theo dõi ownership trong log

Trong môi trường cần debug sâu, có thể ghi:

- ID object hoặc handle.
- Component tạo object.
- Owner hiện tại.
- Sự kiện transfer/retain/release.
- Thời điểm destroy/deallocate.
- Request/task/thread liên quan.

Tránh log địa chỉ hoặc dữ liệu nhạy cảm không cần thiết. Với object có vòng đời dài, nên có ID ổn định để nối các sự kiện mà không phụ thuộc địa chỉ bộ nhớ có thể được tái sử dụng.

## 20. Ví dụ tổng hợp: request, cache và tác vụ bất đồng bộ

Giả sử một dịch vụ nhận request, đọc dữ liệu từ cache, rồi tạo task nền để xử lý:

1. **Cache service** sở hữu object dữ liệu và giữ nó sống theo chính sách cache.
2. Request handler mượn tham chiếu để đọc dữ liệu.
3. Handler muốn task nền tiếp tục dùng dữ liệu sau khi request kết thúc.
4. Handler không thể chỉ chuyển một borrowed pointer cho task nếu cache có thể eviction object trong lúc task chạy.
5. Có thể giải quyết bằng cách tạo snapshot/copy, chuyển ownership của một object mới, hoặc lấy shared reference/lease giữ object sống tới khi task hoàn tất.
6. Khi task hoàn tất, nó nhả shared reference hoặc giải phóng object mà nó đã nhận ownership.

~~~mermaid
flowchart TD
    C["Cache service owns data"] --> H["Request handler borrows data"]
    H --> D{"Task nền cần giữ dữ liệu sau request?"}
    D -->|"Không"| R["Task dùng trong lifetime được bảo đảm"]
    D -->|"Có"| S["Copy / transfer / acquire shared reference"]
    S --> T["Background task owns or shares lifetime"]
    T --> F["Task hoàn tất"]
    F --> X["Release ownership / reference"]
~~~

Lựa chọn phụ thuộc kích thước dữ liệu, chi phí copy, thời gian task, chính sách eviction và khả năng chia sẻ an toàn. Điều quan trọng là **task không được giữ borrowed pointer sau khi hợp đồng lifetime đã kết thúc**.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Có pointer là có ownership.” | Pointer chỉ cho phép định vị; ownership là trách nhiệm vòng đời. |
| “Ai cấp phát thì chỉ người đó mới được sử dụng.” | Owner có thể cho nhiều borrower sử dụng theo lifetime và quyền đã định. |
| “Copy pointer tạo thêm owner.” | Chỉ sao chép địa chỉ; không tự tăng ownership/reference count. |
| “Shared ownership làm object thread-safe.” | Nó giữ lifetime; dữ liệu dùng chung vẫn cần synchronization. |
| “Weak reference giữ object sống.” | Weak reference không tăng strong ownership; cần nâng cấp/lock trước khi dùng. |
| “Reference counting không thể leak.” | Chu trình strong reference có thể giữ object mãi. |
| “GC làm ownership không còn quan trọng.” | GC thu hồi heap object theo reachability; logical ownership và tài nguyên ngoài heap vẫn cần quản lý. |
| “Finalizer luôn chạy ngay khi object không còn dùng.” | Thời điểm finalization thường không xác định và có thể không chạy khi process kết thúc đột ngột. |
| “Transfer chỉ là copy tham chiếu.” | Transfer đổi trách nhiệm; bên gửi không còn là owner theo hợp đồng. |
| “Borrower có thể giữ pointer sau khi hàm return.” | Chỉ khi owner bảo đảm lifetime đủ dài hoặc có cơ chế chuyển sang shared/owned reference. |
| “Bất kỳ allocator nào cũng free được block.” | Phải giải phóng bằng allocator/API tương thích với nơi cấp phát. |
| “Lock bảo đảm object không bị free.” | Lock chỉ giúp nếu owner và borrower cùng tuân thủ protocol lifetime/locking. |

## 22. Cách tư duy về quyền sở hữu trong vòng đời bộ nhớ

~~~text
             TẠO / NHẬN OBJECT
                    |
             XÁC ĐỊNH OWNER
                    |
        +-----------+-----------+
        |                       |
     BORROW                  TRANSFER
        |                       |
  Dùng trong lifetime      Owner mới nhận trách nhiệm
  được cam kết              và owner cũ nhả quyền
        |                       |
        +-----------+-----------+
                    |
             CHIA SẺ NẾU CẦN
       (shared / weak / handle)
                    |
           KHÔNG CÒN NGƯỜI DÙNG
                    |
       OWNER / RUNTIME THU HỒI
                    |
         ALLOCATOR TÁI SỬ DỤNG
~~~

**Ownership trả lời ai chịu trách nhiệm; lifetime trả lời tới khi nào object còn hợp lệ; borrowing trả lời ai được dùng mà không sở hữu; transfer thay đổi owner; shared ownership cho phép nhiều bên cùng giữ object sống.** Những khái niệm này áp dụng cho cả quản lý bộ nhớ tường minh lẫn runtime có garbage collection.

Khi thiết kế một API hoặc thành phần runtime, hãy xác định **ai tạo, ai sở hữu sau mỗi lời gọi, ai chỉ mượn, lifetime được bảo đảm tới đâu, ai giải phóng bằng allocator nào và điều gì xảy ra trên đường lỗi hoặc khi nhiều thread cùng truy cập**. Hợp đồng rõ ràng sẽ giảm memory leak, use-after-free, double free, dangling reference và lỗi tài nguyên trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
