# Thỏa thuận quyền sở hữu bộ nhớ và trách nhiệm giải phóng

## 1. Vì sao ranh giới ABI cần hợp đồng ownership?

Khi hai thành phần phần mềm trao đổi dữ liệu qua ABI (Application Binary Interface), chúng có thể được xây dựng bằng ngôn ngữ, compiler, runtime hoặc thư viện khác nhau. Một thành phần cấp phát buffer, thành phần kia đọc nó; một thư viện trả về object handle, ứng dụng gọi hàm để đóng; một callback được đăng ký hôm nay nhưng chỉ được gọi sau khi request hoàn tất.

Ở mỗi trường hợp, cần trả lời những câu hỏi cụ thể:

- Ai tạo vùng nhớ hoặc tài nguyên?
- Ai sở hữu nó sau khi hàm trả về?
- Thành phần nào được phép đọc, sửa hoặc giữ tham chiếu?
- Tham chiếu còn hợp lệ trong bao lâu?
- Ai chịu trách nhiệm giải phóng và dùng API nào?
- Điều gì xảy ra nếu thao tác thất bại, bị hủy hoặc hoàn tất bất đồng bộ?

Những quy tắc đó tạo thành **memory ownership contract** — thỏa thuận về quyền sở hữu bộ nhớ và trách nhiệm giải phóng. Nếu hai phía hiểu khác nhau, chương trình có thể rò rỉ bộ nhớ, giải phóng hai lần, dùng vùng nhớ đã hết lifetime, ghi đè dữ liệu của nhau hoặc gọi nhầm allocator.

Bài thuộc chương **ABI và tương tác** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho shared library, plugin, FFI, process boundary, runtime khác nhau và các module có allocator riêng; ví dụ API kiểu C chỉ là cách minh họa một hợp đồng có thể dùng qua nhiều ngôn ngữ.

Sau bài này, người học có thể:

- Phân biệt ownership, borrowing, sharing, transfer và lifetime.
- Xác định bên cấp phát, bên giải phóng và allocator tương ứng.
- Thiết kế API trả về buffer, nhận buffer caller-provided và trả object handle.
- Xử lý dữ liệu mượn, dữ liệu được giữ lại và callback context.
- Định nghĩa ownership cho thao tác bất đồng bộ và cancellation.
- Xử lý lỗi, khởi tạo một phần và đường thoát bất thường.
- Tránh lỗi allocator mismatch khi trao đổi qua ABI.
- Viết tài liệu ownership đủ rõ để nhiều ngôn ngữ/runtime có thể triển khai tương thích.

## 2. Ownership là gì?

**Ownership (quyền sở hữu)** xác định thành phần chịu trách nhiệm quản lý lifetime của một tài nguyên. Với bộ nhớ, owner thường có quyền quyết định khi nào vùng nhớ được giải phóng, tái sử dụng hoặc chuyển sang owner khác.

Owner không nhất thiết là thành phần duy nhất có thể truy cập dữ liệu. Nhiều thành phần có thể đọc một vùng nhớ, nhưng chỉ một thành phần chịu trách nhiệm giải phóng; hoặc nhiều thành phần cùng sở hữu thông qua reference counting hay một giao thức chia sẻ khác.

Một hợp đồng rõ cần phân biệt:

- **Owner:** thành phần chịu trách nhiệm lifetime và release.
- **Borrower:** thành phần được dùng tài nguyên trong thời hạn đã thỏa thuận.
- **Shared owner:** nhiều bên cùng giữ quyền sở hữu theo cơ chế đếm tham chiếu hoặc quản lý chung.
- **Ownership transfer:** quyền sở hữu chuyển từ bên này sang bên khác.
- **Lifetime:** khoảng thời gian tài nguyên còn hợp lệ để truy cập.

Không nên suy ra ownership chỉ từ kiểu con trỏ. Một pointer có thể là borrowed view, owned allocation, handle opaque hoặc địa chỉ bộ nhớ do thiết bị quản lý. ABI cần mô tả semantics ngoài kiểu dữ liệu thô.

## 3. Năm mô hình ownership phổ biến

| Mô hình | Ai giải phóng? | Quyền truy cập |
| --- | --- | --- |
| **Owned** | Bên sở hữu hiện tại. | Owner được dùng và quyết định lifetime. |
| **Borrowed** | Owner ban đầu. | Bên mượn chỉ dùng trong thời hạn đã nêu. |
| **Transferred** | Bên nhận sau khi transfer thành công. | Bên gửi ngừng sử dụng theo hợp đồng. |
| **Shared** | Cơ chế sở hữu chung xác định. | Nhiều bên giữ reference hợp lệ. |
| **Static/process lifetime** | Module/runtime quản lý hoặc không cần release theo từng lần gọi. | Hợp lệ trong phạm vi được tài liệu quy định. |

~~~mermaid
flowchart TD
    A["Tài nguyên được tạo"]
    B{"Quy tắc ownership"}
    C["Owned: một owner"]
    D["Borrowed: owner giữ lifetime"]
    E["Transfer: đổi owner"]
    F["Shared: nhiều reference"]
    G["Static: lifetime dài"]
    A --> B
    B --> C
    B --> D
    B --> E
    B --> F
    B --> G
~~~

Các mô hình có thể kết hợp. Ví dụ, thư viện sở hữu object nhưng cho caller mượn một view vào buffer nội bộ; hoặc một callback giữ shared reference tới context trong khi nhiều request cùng sử dụng.

## 4. Lifetime phải được định nghĩa theo sự kiện

Các cụm từ như “tạm thời”, “trong lúc gọi” hoặc “sau khi xử lý xong” thường quá mơ hồ. Hợp đồng nên chỉ rõ sự kiện bắt đầu và kết thúc lifetime:

- Chỉ trong thời gian hàm đang chạy.
- Tới khi hàm kế tiếp được gọi.
- Tới khi caller gọi hàm release tương ứng.
- Tới khi callback hoàn tất.
- Tới khi operation bất đồng bộ phát completion.
- Tới khi handle được destroy.
- Tới khi process kết thúc.

Ví dụ: “Con trỏ input chỉ được mượn trong thời gian hàm `parse` thực thi; thư viện không giữ con trỏ sau khi hàm trả về.” Đây là hợp đồng dễ kiểm tra hơn câu “input được dùng tạm thời”.

Nếu thành phần muốn giữ dữ liệu sau khi API trả về, nó phải copy dữ liệu hoặc có cơ chế retain/ownership transfer rõ ràng. Borrowed pointer không tự trở thành hợp lệ lâu dài chỉ vì địa chỉ vẫn còn trong bộ nhớ.

## 5. Allocator và deallocator phải thuộc cùng một hợp đồng

Memory allocator quản lý việc cấp phát; deallocator quản lý việc giải phóng. Hai phía ABI có thể dùng:

- Cùng một allocator/runtime và cùng quy tắc cấp phát.
- Allocator riêng của thư viện.
- Pool, arena hoặc region allocator.
- Bộ nhớ do hệ điều hành hoặc thiết bị cung cấp.
- Bộ nhớ managed heap do runtime có garbage collector quản lý.

Không nên mặc định mọi vùng nhớ đều có thể giải phóng bằng một hàm `free` bất kỳ. Một block được cấp phát bởi allocator A có thể chứa metadata mà chỉ allocator A hiểu. Giải phóng bằng allocator B có thể làm hỏng heap, gây crash hoặc lỗi khó tái hiện.

Quy tắc an toàn là **thành phần cấp phát cung cấp cách giải phóng tương ứng**, hoặc hợp đồng chỉ rõ hai phía dùng chung một allocator tương thích.

## 6. Allocator mismatch qua ranh giới module

Một lỗi kinh điển:

~~~text
Library A:
    p = allocate_with_A()
    return p

Application B:
    release_with_B(p)
~~~

Nếu allocator A và B không tương thích, lời gọi release có thể làm hỏng metadata heap. Ngay cả khi cả hai cùng cung cấp hàm có tên `free`, điều đó không bảo đảm chúng dùng cùng heap, cùng CRT, cùng build configuration hoặc cùng cơ chế quản lý.

Trên một số môi trường, hai module có thể liên kết với các bản runtime C khác nhau. Một DLL cấp phát bằng CRT của nó rồi caller giải phóng bằng CRT khác có thể gặp allocator mismatch. C++ `new/delete`, allocator của container chuẩn và custom allocator cũng có cùng vấn đề tương thích ABI.

### 6.1. Cách thiết kế an toàn

- Thư viện export hàm `release`/`destroy` tương ứng với đối tượng hoặc buffer nó cấp phát.
- Caller không tự chọn deallocator dựa trên suy đoán.
- Nếu caller cấp buffer, thư viện chỉ ghi vào buffer theo capacity và không giải phóng nó.
- Nếu hai bên cần dùng chung allocator, truyền allocator interface gồm context, allocate và deallocate với semantics rõ.
- Tài liệu hóa module nào chịu trách nhiệm cleanup trong mọi đường thoát.

## 7. API trả về vùng nhớ do thư viện cấp phát

Một mẫu thường gặp là thư viện tạo buffer rồi trả pointer và length:

~~~text
status = library_get_data(&data, &length)

nếu thành công:
    caller sử dụng data[0:length]
    library_release_data(data)
~~~

Hợp đồng cần nói rõ:

- Buffer được cấp phát bởi module nào.
- Pointer có thể null trong trường hợp nào.
- `length` là số byte hay số phần tử.
- Buffer có được kết thúc bằng null byte hay không.
- Caller có được sửa nội dung không.
- Buffer có chứa dữ liệu nhị phân hoặc encoding nào.
- API release tương ứng là gì.
- Khi lỗi, output pointer và length có giá trị nào.

Không nên để caller gọi `free(data)` trừ khi API cam kết rõ allocator tương thích và cho phép cách đó. Một hàm release thuộc thư viện giúp giữ quyền kiểm soát allocator ở đúng module.

## 8. Caller-provided buffer

Một API khác yêu cầu caller cấp vùng nhớ và truyền capacity:

~~~text
buffer = caller_allocate(capacity)
status = library_write_result(buffer, capacity, &written)
~~~

Trong mô hình này, caller vẫn sở hữu buffer. Thư viện chỉ được ghi trong phạm vi capacity và không được giải phóng hoặc giữ pointer sau khi hàm trả về, trừ khi hợp đồng quy định khác.

Hợp đồng cần xác định:

- `capacity` tính bằng byte hay phần tử.
- Số byte thực tế đã ghi được trả ở đâu.
- Nếu buffer quá nhỏ, API báo required size, truncation hay lỗi.
- Có ghi một phần trước khi báo lỗi không.
- Buffer có cần alignment đặc biệt không.
- API có ghi thêm terminator hay metadata không.

### 8.1. Mẫu truy vấn kích thước rồi cấp phát

Một API có thể cho caller hỏi kích thước cần thiết trước:

~~~text
required = library_get_required_size(input)
buffer = allocate(required)
status = library_write_result(input, buffer, required, &written)
~~~

Giữa hai lần gọi, kích thước có thể thay đổi nếu dữ liệu nền thay đổi. API cần bảo đảm snapshot/version hoặc trả trạng thái buffer-too-small để caller có thể thử lại an toàn.

## 9. Borrowed input: thư viện chỉ mượn dữ liệu của caller

Một hàm parse có thể nhận pointer và length:

~~~text
status = library_parse(input_ptr, input_length, &result)
~~~

Nếu input là borrowed:

- Caller giữ ownership và chịu trách nhiệm lifetime.
- Thư viện chỉ đọc hoặc sửa theo quyền được công bố.
- Thư viện không được giải phóng input.
- Thư viện không được giữ pointer sau khi hàm trả về, trừ khi API có retain/copy rõ.
- Caller không được giải phóng hoặc thay đổi buffer trong lúc hàm đang dùng.

Đối với API có thể giữ dữ liệu, phải ghi rõ thư viện copy hay retain. Không nên dùng một pointer input rồi để semantics lifetime tùy thuộc implementation.

## 10. Borrowed output và view vào bộ nhớ nội bộ

Một thư viện có thể trả về view vào dữ liệu mà nó sở hữu:

~~~text
view = library_get_name(handle)
~~~

View có thể chỉ hợp lệ:

- Tới lần gọi API tiếp theo trên cùng handle.
- Tới khi handle bị destroy.
- Tới khi một version mới được publish.
- Tới khi lock hoặc read transaction được release.

Nếu caller lưu pointer lâu hơn thời hạn, nó có thể trỏ tới vùng nhớ đã bị thay thế hoặc tái sử dụng. API nên nêu rõ lifetime và cung cấp phương án copy/retain nếu caller cần giữ lâu.

Một view bất biến có thể cho phép đọc đồng thời nhưng vẫn cần lifetime contract. “Không được sửa” không đồng nghĩa “có thể giữ mãi”.

## 11. Ownership transfer

**Ownership transfer** chuyển trách nhiệm quản lý tài nguyên từ bên gửi sang bên nhận. Sau khi transfer thành công, bên gửi không còn được sử dụng hoặc giải phóng tài nguyên theo hợp đồng.

~~~text
caller tạo object
caller gọi library_adopt(object)

nếu thành công:
    library sở hữu object
    caller không dùng hoặc release object nữa
nếu thất bại:
    caller vẫn sở hữu object
~~~

Hợp đồng phải chỉ rõ transfer xảy ra khi nào: lúc gọi hàm, khi hàm trả success, khi operation bất đồng bộ được chấp nhận hay khi completion thành công. Nếu API không nói rõ, cả hai phía có thể cùng nghĩ bên kia sẽ cleanup.

### 11.1. Transfer khi hàm thất bại

Có ít nhất hai chính sách hợp lệ:

- **Transfer-on-call:** ownership chuyển ngay khi API nhận tài nguyên, kể cả nếu xử lý sau đó thất bại; thư viện phải cleanup.
- **Transfer-on-success:** ownership chỉ chuyển khi API trả success; nếu lỗi, caller giữ ownership.

Không có chính sách nào tự đúng cho mọi API. Phải công bố và áp dụng nhất quán ở mọi nhánh lỗi.

## 12. Shared ownership và reference counting

Khi nhiều thành phần cần giữ cùng object, shared ownership có thể dùng reference count:

1. Tạo object với một reference ban đầu.
2. Thành phần khác gọi retain để giữ thêm một reference.
3. Mỗi owner gọi release đúng một lần.
4. Khi count về 0, module sở hữu object hủy nó.

~~~mermaid
flowchart TD
    A["Object được tạo<br/>refcount = 1"]
    B["Module A: retain"]
    C["Module B: retain"]
    D["A: release"]
    E["B: release"]
    F["refcount = 0"]
    G["Destroy object"]
    A --> B --> C --> D --> E --> F --> G
~~~

Reference count phải được cập nhật an toàn nếu nhiều thread cùng retain/release. Cần định nghĩa behavior khi retain một object đang ở trạng thái destruction, xử lý overflow/underflow và cấm release nhiều hơn số reference đã nhận.

### 12.1. Refcount không giải quyết mọi lifetime problem

Reference counting có thể tạo chu trình ownership khiến object không bao giờ về 0. Nó cũng không bảo đảm object thread-safe; hai owner vẫn có thể sửa dữ liệu đồng thời. Refcount chỉ quản lý lifetime, còn synchronization và invariant cần hợp đồng riêng.

### 12.2. Không trộn refcount của hai runtime tùy tiện

Nếu một object được quản lý bởi garbage collector của runtime A, runtime B không nên tự tăng/giảm một bộ đếm nội bộ mà không dùng API được export. Cần handle/pin/reference API chính thức để object không bị thu hồi khi phía kia còn sử dụng.

## 13. Opaque handle thay cho con trỏ cấu trúc nội bộ

Một ABI ổn định thường dùng **opaque handle**: caller nhận một định danh hoặc pointer tới kiểu không công khai, nhưng không truy cập layout bên trong.

~~~text
handle = library_create(config)
library_execute(handle)
library_destroy(handle)
~~~

Module tạo handle cũng là module định nghĩa cách destroy. Caller không tự `free` hoặc giải tham chiếu cấu trúc nội bộ.

Opaque handle giúp thư viện thay đổi layout, allocator, cấu trúc đồng bộ và cách lưu dữ liệu mà không làm caller phụ thuộc vào chi tiết triển khai. Hợp đồng vẫn cần nêu handle có thể null không, có thread-safe không, destroy có idempotent không và handle còn hợp lệ tới sự kiện nào.

## 14. Buffer contract: pointer, length, capacity và encoding

Pointer đơn lẻ không đủ mô tả một buffer. ABI nên truyền các thông tin cần thiết:

| Thành phần | Ý nghĩa |
| --- | --- |
| `data` | Địa chỉ đầu vùng nhớ. |
| `length` | Số byte/phần tử hiện đang có dữ liệu hợp lệ. |
| `capacity` | Sức chứa tối đa được phép truy cập. |
| `element_size` | Kích thước mỗi phần tử nếu buffer không phải byte stream. |
| `alignment` | Yêu cầu căn chỉnh nếu có. |
| `encoding` | UTF-8, UTF-16, binary hoặc quy tắc cụ thể khác. |
| `ownership` | Owned, borrowed, transferred hay shared. |

Phải phân biệt length với capacity. Đọc quá length có thể lấy dữ liệu chưa khởi tạo; ghi quá capacity có thể làm hỏng bộ nhớ. Nếu API trả string, cần nói rõ length có bao gồm terminator không và encoding nào được dùng.

## 15. Null, zero-length và trạng thái rỗng

Một hợp đồng ABI cần xác định ý nghĩa của các trường hợp biên:

- `data == null` và `length == 0`.
- `data != null` nhưng `length == 0`.
- `data == null` nhưng `length > 0`.
- Object handle null.
- Buffer hợp lệ nhưng không có phần tử.

Một số API cho phép null pointer với length 0; một số yêu cầu pointer hợp lệ ngay cả khi length bằng 0. Không nên giả định mọi thư viện có cùng quy tắc.

Nếu null mang nghĩa “không có giá trị” còn zero-length mang nghĩa “giá trị rỗng”, cần giữ hai trạng thái khác nhau. Điều này đặc biệt quan trọng khi chuyển dữ liệu giữa ngôn ngữ có nullable type và ngôn ngữ dùng pointer thô.

## 16. Alignment, layout và bộ nhớ không phải lúc nào cũng là byte array

Một buffer có thể chứa cấu trúc dữ liệu cần alignment cụ thể. Nếu caller cấp vùng nhớ không đủ alignment rồi truyền cho module khác cast thành struct hoặc kiểu SIMD, hành vi có thể sai hoặc không hợp lệ trên một số kiến trúc.

ABI cần xác định:

- Alignment tối thiểu.
- Kích thước và layout của struct nếu layout được chia sẻ trực tiếp.
- Byte order cho dữ liệu nhiều byte nếu là wire/binary format.
- Có padding/reserved field hay không.
- Ai được phép sửa các field.
- Versioning của cấu trúc.

Khi có thể, dùng opaque handle hoặc API getter/setter thay vì yêu cầu hai module chia sẻ layout nội bộ phức tạp. Nếu phải chia sẻ struct, dùng kiểu fixed-width và quy tắc packing/alignment được định nghĩa rõ.

## 17. Lỗi và khởi tạo một phần

Một hàm tạo object có thể thất bại sau khi đã cấp phát một số tài nguyên:

~~~text
create():
    allocate main object
    allocate internal buffer
    open file
    initialize lock
    nếu một bước thất bại:
        cleanup các bước đã thành công theo thứ tự ngược
        trả lỗi
    trả handle
~~~

Hợp đồng phải xác định khi hàm trả lỗi:

- Output handle có luôn được đặt null không?
- Caller có nhận ownership của object một phần không?
- Thư viện đã cleanup mọi tài nguyên nội bộ chưa?
- Có thể gọi destroy trên output sau lỗi không?
- Error object/message do ai cấp phát và ai release?

Một quy ước dễ dùng là output handle chỉ được xem là hợp lệ khi status báo success; khi lỗi, thư viện đặt output về null và tự cleanup phần đã khởi tạo. Nếu API chọn khác, phải mô tả cụ thể.

## 18. Callback context và ownership

API có thể nhận callback cùng một con trỏ context do caller cung cấp:

~~~text
register_callback(handle, callback, user_context)
~~~

Hợp đồng cần trả lời:

- Thư viện chỉ mượn `user_context` trong lúc gọi callback hay giữ nó giữa các lần gọi?
- Caller có phải giữ context sống tới khi unregister hoàn tất không?
- Callback có thể chạy đồng thời trên nhiều thread không?
- Unregister có chờ callback đang chạy kết thúc không?
- Callback có thể unregister chính nó không?
- Ai release context và ở thời điểm nào?

Nếu thư viện giữ context, caller phải giữ nó sống tới khi thư viện xác nhận không còn callback nào có thể truy cập. Nếu API hỗ trợ retain/release callback context, cần quy định chính xác số lần và thứ tự gọi.

### 18.1. Unregister không nhất thiết đồng nghĩa callback đã dừng

Một hàm unregister có thể chỉ ngăn callback tương lai; callback đã enqueue hoặc đang chạy vẫn có thể tiếp tục. Nếu caller giải phóng context ngay sau unregister, callback đang chạy có thể truy cập vùng nhớ đã hết lifetime.

API cần phân biệt unregister non-blocking với unregister-and-wait/quiescence. Caller phải dùng biến thể bảo đảm phù hợp trước khi release context.

## 19. Ownership trong thao tác bất đồng bộ

Với API bất đồng bộ, thời gian hàm submit chạy thường ngắn hơn lifetime của operation. Buffer có thể còn được đọc sau khi submit trả về:

~~~text
operation = library_submit(input_buffer, length, callback)
// API có thể tiếp tục dùng input_buffer ở phía nền
~~~

Hợp đồng cần chỉ rõ:

- API copy input trước khi trả về hay giữ borrowed pointer?
- Nếu giữ pointer, caller phải giữ buffer tới completion nào?
- Khi operation bị hủy, buffer được release lúc nào?
- Completion và cancellation có thể race không?
- Callback context còn hợp lệ tới khi nào?
- Ai sở hữu output buffer được tạo ở nền?

Nếu API không thể bảo đảm caller giữ buffer đủ lâu, nó nên copy dữ liệu hoặc nhận một object có ownership/retain protocol rõ.

## 20. Cancellation và completion không được giải phóng hai lần

Một operation bất đồng bộ có thể hoàn tất đúng lúc caller yêu cầu hủy. Hai đường có thể cùng cố cleanup buffer hoặc context:

~~~mermaid
flowchart TD
    A["Operation đang pending"]
    B["Completion"]
    C["Cancellation"]
    D["Tranh quyền kết thúc"]
    E["Một terminal outcome"]
    F["Cleanup đúng một lần"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F
~~~

Nên có một terminal state được phân xử bằng atomic transition, lock hoặc scheduler serialization. Chỉ bên thắng mới được thực hiện cleanup cuối cùng; bên còn lại xử lý như sự kiện đến muộn.

Nếu operation có nhiều loại tài nguyên, cần ownership table hoặc cleanup state riêng để không release một phần hai lần và cũng không bỏ sót phần nào.

## 21. Thread safety và release đồng thời

Ownership không tự bảo vệ dữ liệu khỏi truy cập đồng thời. Hai thread có thể cùng giữ shared reference nhưng vẫn tạo data race nếu cùng sửa object mà không có synchronization.

Hợp đồng nên nói rõ:

- Object có thể được dùng đồng thời từ nhiều thread không?
- retain/release có thread-safe không?
- Có thể destroy trong lúc một API khác đang chạy không?
- Caller phải serialize các thao tác nào?
- Callback có thể re-enter API của cùng handle không?
- Có lock order hoặc giới hạn reentrancy nào không?

Một API destroy có thể cần chuyển handle sang Closing, từ chối request mới, chờ operation đang chạy kết thúc rồi mới release tài nguyên. Không nên để caller tự do destroy object trong lúc một thread khác đang sử dụng nếu không có quy tắc lifetime rõ.

## 22. Exception, panic và đường thoát bất thường

Một hàm qua ABI nên có quy tắc rõ khi lỗi xảy ra. Exception hoặc panic không nên vô tình vượt qua ABI C hoặc ranh giới module nếu hai phía không có cùng runtime/exception ABI.

Nếu một callback do module A gọi vào code của module B ném exception/panic rồi unwind qua stack của A, hai runtime có thể không tương thích cơ chế unwind, cleanup hoặc metadata exception. Thiết kế an toàn thường bắt lỗi ở phía phát sinh, chuyển thành error code/result object theo ABI và thực hiện cleanup trước khi trả về.

Hợp đồng cần nêu:

- Có cho phép exception vượt ranh giới không?
- Error code hoặc error object được biểu diễn thế nào?
- Error message được cấp phát bởi ai?
- Cleanup chạy khi callback thất bại ra sao?
- Panic/fatal error có thể làm process kết thúc không?

## 23. Managed heap, garbage collector và FFI

Một runtime có garbage collector có thể di chuyển object hoặc thu hồi object khi không còn reference mà collector nhận biết. Con trỏ thô truyền sang native module không phải lúc nào cũng được GC xem là reference sống.

Các runtime có thể cung cấp:

- Handle giữ object sống qua ranh giới FFI.
- Pinning để object không di chuyển trong một khoảng thời gian.
- Copy dữ liệu sang native buffer.
- Callback/GC handle có thao tác release rõ ràng.

Không nên giữ raw pointer tới managed object sau khi lời gọi FFI trả về nếu runtime không bảo đảm lifetime và địa chỉ ổn định. Nếu native code cần giữ object lâu dài, phải dùng cơ chế handle/pin/retain chính thức của runtime.

### 23.1. Pinning cũng có chi phí

Pinning có thể làm giảm khả năng compact heap hoặc gây phân mảnh tùy collector. Chỉ pin trong thời gian cần thiết; với operation dài, copy sang buffer native hoặc dùng handle ổn định có thể phù hợp hơn.

## 24. Allocator callback và custom memory manager

Một ABI có thể cho caller truyền allocator interface để thư viện cấp phát bằng allocator của caller:

~~~text
Allocator:
    context
    allocate(context, size, alignment)
    deallocate(context, pointer, size, alignment)
~~~

Thư viện phải gọi đúng callback deallocate tương ứng, truyền các tham số theo hợp đồng và không giữ allocator context lâu hơn lifetime của nó. Caller cần bảo đảm callback allocator thread-safe nếu thư viện có thể gọi từ nhiều thread.

Nếu API hỗ trợ nhiều allocator, mỗi object/buffer cần ghi nhớ allocator hoặc release function gắn với nó. Không được giải phóng object bằng allocator mặc định chỉ vì không còn giữ thông tin allocator ban đầu.

## 25. Arena, pool và region lifetime

Không phải mọi allocation đều được giải phóng riêng lẻ. Một module có thể dùng:

- **Arena/region:** nhiều object sống trong cùng một region và được giải phóng cùng lúc.
- **Pool:** tái sử dụng object/block có kích thước hoặc loại tương tự.
- **Slab:** cấp phát theo lớp kích thước/đối tượng.
- **Frame allocator:** reset theo frame hoặc chu kỳ công việc.

Nếu một pointer từ arena được trả qua ABI, caller không được giữ nó sau khi arena reset. Hợp đồng phải mô tả lifetime theo region, không chỉ nói pointer “được thư viện cấp phát”.

Nếu caller cần giữ dữ liệu lâu hơn region, API cần copy hoặc transfer sang allocation có lifetime dài hơn.

## 26. Bảng ownership cho một API

Một cách thực tế là lập bảng cho từng tham số và giá trị trả về:

| Thành phần API | Ownership | Lifetime | Release |
| --- | --- | --- | --- |
| `input_data` | Borrowed read-only | Trong thời gian hàm chạy | Caller giữ và release |
| `output_data` | Owned bởi thư viện sau success | Tới khi caller release | `library_release_data` |
| `handle` | Owned bởi thư viện | Từ create success tới destroy | `library_destroy` |
| `user_context` | Borrowed hoặc retained theo API | Tới unregister/quiescence nếu được giữ | Caller release sau khi an toàn |
| `async_buffer` | Borrowed tới completion hoặc copied khi submit | Theo hợp đồng submit | Caller release sau completion nếu borrowed |

Đây chỉ là ví dụ minh họa. Một API thật cần điền chính xác semantics của từng tham số, kể cả khi tham số là pointer-to-pointer, callback, array of handles hoặc error object.

## 27. Ví dụ hợp đồng API hoàn chỉnh

Một giao diện kiểu C có thể mô tả ownership bằng tên hàm và tài liệu:

~~~c
typedef struct service_handle service_handle;

/* input is borrowed read-only for this call only.
   On success, *out_handle is owned by the caller and must be
   released with service_destroy(). On failure, *out_handle is NULL. */
int service_create(
    const unsigned char *input,
    size_t input_length,
    service_handle **out_handle
);

/* handle remains owned by caller. The function borrows it for this call. */
int service_get_result(
    service_handle *handle,
    unsigned char *output,
    size_t output_capacity,
    size_t *output_length
);

/* Consumes the caller's ownership reference. Do not use handle afterward. */
void service_destroy(service_handle *handle);
~~~

Điểm quan trọng không nằm ở cú pháp C mà ở hợp đồng:

- Input chỉ được mượn trong thời gian gọi.
- Handle được thư viện tạo và caller sở hữu sau success.
- Output buffer do caller cấp và vẫn thuộc caller.
- `output_capacity` giới hạn số byte thư viện được phép ghi.
- `service_destroy` là cách release duy nhất của handle.
- Sau destroy, caller không được dùng handle.

## 28. Kiểm thử hợp đồng ownership

Ownership contract cần được kiểm tra ở cả đường thành công lẫn lỗi:

- Cấp phát rồi release đúng một lần.
- Release handle null nếu API cho phép.
- Gọi destroy hai lần có bị cấm hoặc được hỗ trợ idempotent?
- Hàm create thất bại ở từng bước có rò rỉ tài nguyên không?
- Buffer quá nhỏ có ghi tràn hoặc trả length sai không?
- Borrowed input có bị giữ sau khi hàm trả về không?
- Callback unregister có chờ callback đang chạy không?
- Cancellation và completion có thể cùng cleanup không?
- Object có bị destroy trong lúc thread khác dùng không?
- Allocator callback có được gọi đúng context, alignment và size không?

Các công cụ như address sanitizer, heap verifier, leak detector, guard page hoặc runtime diagnostics có thể giúp phát hiện lỗi. Tuy nhiên, công cụ không thay thế tài liệu ownership: một lỗi lifetime có thể chỉ xuất hiện dưới tải hoặc timing hiếm.

## 29. Những nhầm lẫn thường gặp

**“Có pointer nghĩa là caller sở hữu vùng nhớ.”** Không. Pointer có thể là borrowed view, handle opaque hoặc vùng nhớ do module khác quản lý.

**“Ai cũng có thể gọi free.”** Không. Allocator và deallocator phải tương thích theo hợp đồng.

**“Borrowed pointer có thể giữ lại sau khi hàm trả về.”** Không, trừ khi API cho phép retain hoặc lifetime dài hơn được quy định.

**“Ownership transfer xảy ra ngay khi truyền pointer.”** Không nhất thiết. Nó có thể chỉ xảy ra khi API trả success hoặc khi operation được chấp nhận.

**“Shared ownership làm object thread-safe.”** Không. Refcount quản lý lifetime; synchronization dữ liệu là vấn đề riêng.

**“Cancel async operation xong có thể giải phóng buffer ngay.”** Chỉ khi hợp đồng xác nhận operation không còn truy cập buffer.

**“Unregister callback nghĩa là callback không còn chạy.”** Không nhất thiết. Callback đã enqueue hoặc đang chạy có thể còn tồn tại; cần quiescence nếu muốn release context.

**“GC tự nhận biết mọi native pointer.”** Không. Cần handle/pinning hoặc cơ chế FFI được runtime hỗ trợ.

**“Opaque handle có thể giải phóng bằng free.”** Không. Module tạo handle phải cung cấp destroy/release phù hợp.

**“Hàm thất bại thì không có tài nguyên nào được tạo.”** Không. API có thể đã khởi tạo một phần; hợp đồng phải quy định cleanup và output state.

## 30. Tình huống tự kiểm tra

**Tình huống A — Allocator mismatch.** Thư viện A cấp phát buffer, ứng dụng B gọi allocator riêng để giải phóng. Rủi ro gì? **Heap corruption hoặc lỗi runtime**, vì allocator/deallocator không cùng hợp đồng.

**Tình huống B — Borrowed input.** Hàm parse chỉ mượn input trong lúc gọi. Caller có thể release buffer ngay sau khi hàm trả về không? **Có**, nếu hàm đã hoàn tất đồng bộ và hợp đồng xác nhận không giữ pointer.

**Tình huống C — Async input.** API submit trả về ngay nhưng operation nền còn đọc buffer. Caller có thể tái sử dụng buffer không? **Không**, cho tới completion hoặc mốc ownership được API quy định.

**Tình huống D — Transfer-on-success.** Hàm adopt trả lỗi. Ai vẫn sở hữu object? **Caller**, nếu hợp đồng quy định ownership chỉ chuyển khi success.

**Tình huống E — Opaque handle.** Caller nhận handle từ thư viện. Có nên dùng `free(handle)`? **Không.** Dùng destroy function do thư viện cung cấp.

**Tình huống F — Callback context.** Unregister trả về ngay nhưng callback cũ đang chạy. Có thể giải phóng context không? **Không**, nếu callback còn có thể truy cập; cần chờ quiescence hoặc cơ chế ownership khác.

**Tình huống G — Shared reference.** Hai module cùng giữ refcount object. Refcount về 0 thì module nào destroy? **Module được hợp đồng chỉ định là owner/deallocator**, thường là module đã tạo object.

**Tình huống H — GC object.** Native code lưu raw pointer tới object managed sau khi FFI call kết thúc. Rủi ro gì? **GC có thể thu hồi hoặc di chuyển object** nếu không có handle/pinning phù hợp.

**Tình huống I — Partial initialization.** Hàm create cấp phát object rồi mở file thất bại. Cần làm gì? **Cleanup tài nguyên đã tạo, đặt output theo hợp đồng và trả lỗi mà không để ownership mơ hồ.**

**Tình huống J — Concurrent destroy.** Thread A đang dùng handle trong khi thread B destroy. Điều gì phải được quy định? **Thread safety, closing state, cách chờ operation đang chạy và thời điểm tài nguyên được release.**

## 31. Ghi nhớ

ABI không chỉ trao đổi địa chỉ bộ nhớ; nó phải trao đổi **quyền sở hữu và lifetime**. Mỗi pointer, buffer, handle và callback context cần có owner, quyền đọc/ghi, thời điểm hết hiệu lực và cách release rõ ràng. Allocator tạo ra tài nguyên phải được ghép với deallocator tương thích; module tạo opaque handle nên cung cấp destroy function.

Phân biệt borrowed, owned, transferred và shared ownership. Với thao tác bất đồng bộ, buffer và context phải sống tới completion/quiescence theo hợp đồng; cancel hoặc unregister không tự chứng minh callback đã dừng. Xử lý đường lỗi, khởi tạo một phần, exception, GC và concurrent release cũng quan trọng như đường thành công. Khi các thành phần dùng ngôn ngữ hoặc runtime khác nhau, một ownership contract tường minh là điều kiện để chúng tương tác an toàn và dự đoán được.
