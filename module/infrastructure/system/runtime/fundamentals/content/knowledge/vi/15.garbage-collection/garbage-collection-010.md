# Giới hạn của GC đối với rò rỉ logic và tài nguyên ngoài bộ nhớ

Garbage Collection (GC) giúp runtime thu hồi bộ nhớ của những đối tượng không còn được xem là có thể truy cập theo mô hình quản lý của nó. Nhưng **không còn cần về mặt nghiệp vụ** và **không còn reachable theo góc nhìn của GC** là hai điều khác nhau. Một đối tượng có thể đã hết giá trị sử dụng nhưng vẫn được giữ bởi cache, callback, hàng đợi hoặc tham chiếu toàn cục. Ngược lại, một đối tượng wrapper có thể được GC thu hồi trong khi socket, file handle, transaction hoặc tài nguyên thiết bị mà nó đại diện vẫn cần được đóng theo giao thức riêng.

Bài học thuộc chương **Thu gom rác** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là giới hạn của GC khi xử lý rò rỉ logic và tài nguyên nằm ngoài vùng nhớ do collector quản lý, cùng những cách thiết kế vòng đời và kiểm tra phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích GC xác định đối tượng có thể thu hồi dựa trên reachability như thế nào.
2. Phân biệt đối tượng unreachable, đối tượng reachable nhưng không còn hữu ích và tài nguyên ngoài heap.
3. Nhận diện logical memory leak do cache, listener, callback, queue, task hoặc registry giữ tham chiếu.
4. Giải thích vì sao GC không tự bảo đảm đóng file, socket, transaction, lock, thread hoặc tài nguyên thiết bị đúng thời điểm.
5. Đánh giá giới hạn của finalizer, cleaner và weak reference.
6. Thiết kế cleanup xác định bằng ownership, scope, close/dispose, cancellation và shutdown.
7. Đo lường heap retention và mức sử dụng tài nguyên ngoài bộ nhớ để tìm nguyên nhân rò rỉ.
8. Xây dựng kiểm thử vòng đời cho đường thành công, lỗi, hủy và dừng thành phần.

## 1. GC thu hồi điều gì?

GC là cơ chế quản lý bộ nhớ tự động. Trong mô hình tracing GC phổ biến, collector bắt đầu từ một tập **gốc** (*GC roots*) rồi lần theo các tham chiếu để xác định những đối tượng còn reachable. Những đối tượng không thể đi tới từ các gốc theo quy tắc của collector có thể được thu hồi.

GC roots có thể bao gồm:
- Tham chiếu đang được giữ trong stack hoặc thanh ghi của các luồng.
- Biến toàn cục và vùng dữ liệu runtime được xem là gốc.
- Handle hoặc bảng tham chiếu do runtime quản lý.
- Một số đối tượng được pin, đăng ký hoặc giữ bởi subsystem của runtime.
- Những gốc đặc thù khác theo mô hình thực thi.

Tập gốc thực tế phụ thuộc runtime và collector. Không phải mọi vùng bộ nhớ của tiến trình đều thuộc heap được GC quản lý; native allocation, mapping, buffer thiết bị và tài nguyên hệ thống có thể nằm ngoài phạm vi đó.

### 1.1. Reachability không phải tính hữu ích nghiệp vụ

Giả sử một request đã hoàn tất nhưng một registry toàn cục vẫn giữ tham chiếu tới đối tượng request. Theo GC, đối tượng vẫn reachable nên không thể được thu hồi. Theo nghiệp vụ, request đã kết thúc và dữ liệu đó không còn cần thiết.

Đây là khác biệt cốt lõi:

| Trạng thái | GC nhìn thấy | Nhu cầu nghiệp vụ | Kết quả |
| --- | --- | --- | --- |
| Đối tượng còn được dùng | Reachable | Còn cần | Phải giữ. |
| Đối tượng đã hết việc, không còn tham chiếu | Unreachable | Không còn cần | Có thể được thu hồi khi collector xử lý. |
| Đối tượng đã hết việc nhưng còn tham chiếu | Reachable | Không còn cần | GC tiếp tục giữ; có thể là logical leak. |
| Wrapper unreachable nhưng tài nguyên ngoài chưa đóng | Wrapper có thể được thu hồi | Tài nguyên có thể vẫn cần cleanup | GC không thay thế close/release xác định. |

GC không thể tự suy ra rằng một đối tượng “không còn có ích” chỉ từ việc ứng dụng đã hoàn tất một bước nghiệp vụ. Muốn đối tượng trở thành unreachable, chương trình phải bỏ các tham chiếu giữ nó hoặc thay đổi cấu trúc sở hữu.

### 1.2. Đồ thị tham chiếu và GC roots

```mermaid
flowchart TD
    R["GC roots"] --> G["Registry toàn cục"]
    G --> A["Đối tượng Request A"]
    A --> B["Buffer dữ liệu"]
    R --> C["Luồng đang hoạt động"]
    C --> D["Đối tượng Request B"]
    D --> E["Trạng thái đang xử lý"]
    A -.->|"đã hết việc nhưng còn tham chiếu"| L["Logical retention"]
```

Sơ đồ minh họa một đối tượng không còn cần về mặt nghiệp vụ nhưng vẫn reachable qua registry. GC phải coi nó còn sống vì tham chiếu vẫn tồn tại.

### 1.3. Unreachable cycle và giới hạn của thuật toán

Một chu trình tham chiếu không nhất thiết là memory leak đối với mọi GC. Tracing collector có thể thu hồi cả một nhóm đối tượng tham chiếu vòng nếu không đối tượng nào trong nhóm còn reachable từ GC roots. Một cơ chế reference counting thuần túy có thể không thu hồi được chu trình nếu các đối tượng giữ số tham chiếu của nhau; một số runtime bổ sung cycle detector hoặc cơ chế khác.

Vì vậy, không nên đồng nhất “có vòng tham chiếu” với “GC chắc chắn không thu hồi được”. Cần biết mô hình collector đang dùng. Trong mọi trường hợp, một chu trình vẫn có thể bị giữ lại nếu có đường tham chiếu từ root bên ngoài.

## 2. Rò rỉ logic trong bộ nhớ được GC quản lý

**Logical memory leak** xảy ra khi chương trình giữ một đối tượng hoặc một nhóm đối tượng lâu hơn nhu cầu thực tế. Đối tượng vẫn reachable nên GC không thể thu hồi, dù ứng dụng không còn cần nó.

Khác với lỗi cấp phát tường minh quên gọi free, logical leak có thể xảy ra trong runtime có GC hoàn toàn tự động. Việc “đã dùng GC” không loại bỏ trách nhiệm quản lý tham chiếu.

### 2.1. Cache không có giới hạn

Cache thường giữ tham chiếu để tăng tốc truy cập. Nếu không có giới hạn kích thước, chính sách hết hạn hoặc eviction, số phần tử có thể tăng theo số request hoặc số khóa duy nhất.

Ví dụ:

```text
global_cache[key] = result

// Nếu key liên tục thay đổi và không có eviction,
// các result cũ vẫn reachable qua global_cache.
```

Vấn đề không phải cache giữ dữ liệu; đó là mục tiêu của cache. Vấn đề là cache không có chính sách giới hạn và vòng đời phù hợp.

Các biện pháp:
- Giới hạn số phần tử hoặc dung lượng theo byte.
- Dùng eviction như LRU/LFU hoặc chính sách phù hợp mẫu truy cập.
- Thiết lập TTL nếu dữ liệu có hạn sử dụng.
- Phân biệt cache cấp tiến trình, session và request.
- Không cache đối tượng lớn nếu chỉ cần một phần dữ liệu.
- Đo hit rate cùng retained size để đánh giá lợi ích và chi phí.

TTL không nhất thiết giải phóng đúng thời điểm nếu việc dọn mục hết hạn chỉ chạy định kỳ hoặc không có truy cập. Cần hiểu cache thực hiện expiration theo cách nào.

### 2.2. Listener và callback không được gỡ

Một thành phần đăng ký callback với event bus, timer hoặc event loop. Registry giữ callback; callback giữ closure/context; context giữ cả đồ thị đối tượng của request hoặc component.

```mermaid
flowchart LR
    R["Registry sự kiện"] --> C["Callback"]
    C --> X["Closure / context"]
    X --> D["Đối tượng request đã hoàn tất"]
    D --> B["Buffer và dữ liệu lớn"]
```

Nếu component kết thúc nhưng không unregister callback, toàn bộ đồ thị phía sau vẫn reachable. Đây là một dạng logical leak phổ biến trong ứng dụng event-driven.

Cần:
- Lưu định danh đăng ký để có thể unregister.
- Gỡ listener khi owner kết thúc.
- Hủy timer và subscription.
- Đợi callback đang chạy kết thúc trước khi thu hồi context.
- Tránh capture toàn bộ request nếu callback chỉ cần một ID nhỏ.
- Có quy tắc ownership rõ giữa publisher và subscriber.

### 2.3. Queue giữ task cũ

Một hàng đợi không giới hạn có thể giữ task, payload và closure lâu hơn dự kiến. Ngay cả khi worker không xử lý kịp, các task vẫn reachable từ queue.

Dấu hiệu:
- Queue depth tăng liên tục.
- Tuổi task lâu nhất tăng.
- Bộ nhớ tăng theo số task chờ.
- Độ trễ xử lý tăng dù tốc độ nhận không đổi.

Biện pháp:
- Giới hạn queue và áp dụng backpressure.
- Từ chối hoặc trì hoãn nhận việc khi đầy.
- Đặt deadline và loại bỏ task hết hạn theo hợp đồng.
- Hủy task không còn hợp lệ.
- Không giữ payload lớn nếu có thể lưu ID hoặc tham chiếu tới kho dữ liệu.
- Theo dõi thời gian chờ và kích thước payload.

### 2.4. Registry và collection toàn cục

Một registry dùng để tra cứu component, session, object hoặc callback có thể trở thành root giữ đối tượng vô thời hạn nếu quên xóa mục.

Ví dụ:
- Bảng session không loại bỏ phiên đã hết hạn.
- Plugin registry giữ class metadata của plugin đã unload.
- Map giữ mọi request từng được xử lý.
- Bộ sưu tập debug giữ object sau khi kết thúc profiling.
- Danh sách listener tích lũy qua mỗi lần khởi tạo lại.

Cần xác định ai có quyền thêm/xóa mục, điều kiện hết hạn, hành vi khi owner bị lỗi và cách đồng bộ khi nhiều luồng cùng truy cập.

### 2.5. Thread-local và trạng thái theo luồng

TLS hoặc thread-local cache có thể giữ đối tượng lớn suốt thời gian luồng tồn tại. Nếu thread pool tái sử dụng worker lâu dài, trạng thái theo luồng có thể sống qua nhiều request.

Đây không nhất thiết là lỗi: giữ buffer để tái sử dụng có thể giảm cấp phát. Nhưng cần giới hạn dung lượng, reset trạng thái nhạy cảm giữa các request và giải phóng dữ liệu khi worker rời pool hoặc pool shutdown.

### 2.6. Closure và tham chiếu ẩn

Một callback hoặc task có thể giữ các biến của môi trường tạo ra nó. Dù phần mã callback chỉ cần một giá trị nhỏ, closure có thể giữ cả đối tượng request, response, session hoặc buffer lớn.

Khi điều tra, không chỉ xem biến trực tiếp mà cần lần theo đồ thị tham chiếu:
- Callback được lưu ở đâu?
- Closure capture những gì?
- Có biến nào chỉ còn giữ để debug hoặc retry?
- Task đã hoàn tất nhưng còn nằm trong danh sách lịch sử?
- Exception hoặc trace có giữ context lớn không?

## 3. GC không quản lý mọi bộ nhớ của tiến trình

Một tiến trình có thể dùng cả bộ nhớ được GC quản lý và bộ nhớ ngoài heap. Runtime thường tương tác với thư viện native, driver, hệ điều hành hoặc thiết bị; những thành phần này có thể cấp phát tài nguyên theo cơ chế riêng.

Các ví dụ:
- Native memory được cấp bởi thư viện hoặc allocator bên ngoài.
- Direct/off-heap buffer.
- Memory-mapped file.
- GPU buffer và tài nguyên accelerator.
- Vùng shared memory.
- Bộ đệm của network stack hoặc thư viện I/O.
- Bộ nhớ được cấp bởi driver hoặc subsystem thiết bị.

Một đối tượng wrapper nhỏ trong heap có thể đại diện cho một vùng native lớn. Heap snapshot có thể cho thấy ít object nhưng tiến trình vẫn tiêu thụ nhiều bộ nhớ ngoài heap.

### 3.1. Heap usage và process memory không giống nhau

| Chỉ số | Phản ánh | Có thể bỏ sót |
| --- | --- | --- |
| Managed heap used | Đối tượng trong heap do GC quản lý đang được tính là dùng. | Native allocation, device memory, một số mapping. |
| Heap committed/reserved | Vùng heap runtime đã dành hoặc cam kết. | Không trực tiếp cho biết payload còn sống. |
| RSS / resident memory | Trang đang cư trú trong RAM theo cách đo của hệ điều hành. | Có thể gồm shared pages và không chỉ heap. |
| Native/off-heap bytes | Bộ nhớ ngoài heap được công cụ hoặc runtime theo dõi. | Có thể không bao phủ mọi thư viện/driver. |
| GPU/device memory | Bộ nhớ trên thiết bị theo công cụ của thiết bị. | Không nhất thiết xuất hiện trong process heap metrics. |
| Handle/descriptor count | Số tham chiếu tài nguyên hệ thống đang mở. | Không đo dung lượng bộ nhớ trực tiếp nhưng chỉ ra resource retention. |

Nếu heap ổn định nhưng RSS tăng, cần điều tra native memory, mapping, allocator retention, thread stack, buffer thiết bị hoặc thư viện ngoài. Không nên mặc định tăng RSS đồng nghĩa GC không hoạt động.

### 3.2. Native wrapper và tài nguyên nền

Một wrapper có thể trông như sau:

```text
Managed object: ImageHandle
    native_pointer -> native image buffer
    width
    height
```

GC có thể thu hồi wrapper khi nó unreachable. Nhưng native buffer chỉ được giải phóng nếu:
- Có thao tác release/close tường minh.
- Runtime có cơ chế cleanup được thiết kế và thực hiện.
- Thư viện nền có quy tắc sở hữu khác đảm bảo thu hồi.

Nếu wrapper bị thu hồi mà native allocation vẫn còn, tiến trình có thể rò rỉ bộ nhớ ngoài heap. Nếu wrapper được GC nhưng native handle được finalizer đóng sau đó, thời điểm đóng vẫn không xác định chính xác.

## 4. Tài nguyên ngoài bộ nhớ cần cleanup riêng

GC chủ yếu giải quyết vòng đời đối tượng bộ nhớ trong phạm vi collector. Nhiều tài nguyên có số lượng hữu hạn, trạng thái bên ngoài hoặc yêu cầu đóng đúng thời điểm.

| Tài nguyên | Vì sao GC không đủ? | Cleanup thường cần |
| --- | --- | --- |
| File handle | Hệ điều hành giới hạn số handle; file có thể đang giữ lock hoặc buffer. | Close, flush theo yêu cầu. |
| Socket | Giữ connection, port, kernel buffer và trạng thái giao thức. | Shutdown/close theo giao thức. |
| Database connection | Giữ slot trong pool, session và transaction. | Return to pool hoặc close; commit/rollback transaction. |
| Transaction | Có thể giữ lock và tài nguyên database. | Commit hoặc rollback rõ ràng. |
| Lock/semaphore | Có thể làm luồng khác chờ hoặc hệ thống kẹt. | Unlock/release theo ownership. |
| Thread/task | Giữ stack, trạng thái scheduler và tham chiếu. | Request stop/cancel, join/await, dispose theo runtime. |
| Timer | Có thể tiếp tục kích hoạt callback. | Cancel và unregister. |
| Event subscription | Registry tiếp tục giữ callback và subscriber. | Unsubscribe, chờ callback đang chạy nếu cần. |
| GPU/device buffer | Tài nguyên thuộc driver hoặc thiết bị, có thể có lệnh đang xử lý. | Synchronize/fence rồi release. |
| Memory mapping | Ánh xạ và handle nền có vòng đời riêng. | Unmap và đóng handle liên quan. |
| Process/child handle | Có thể giữ trạng thái quan sát hoặc đối tượng kernel. | Wait/join/close theo API. |

Một số wrapper có finalizer/cleaner như biện pháp dự phòng để tránh rò rỉ nếu caller quên cleanup. Nhưng không nên dùng cơ chế đó làm hợp đồng duy nhất cho tài nguyên cần giải phóng kịp thời.

### 4.1. File và descriptor

Nếu ứng dụng mở file cho mỗi request nhưng không đóng, số descriptor có thể tăng tới giới hạn của tiến trình hoặc hệ thống. GC có thể thu hồi object đại diện file, nhưng không bảo đảm descriptor được đóng ngay.

Hậu quả:
- Mở file mới thất bại.
- Tệp tạm bị giữ lâu hơn dự kiến.
- Lock hoặc trạng thái file tồn tại.
- Dữ liệu ghi có thể chưa được flush theo yêu cầu.

### 4.2. Socket và kết nối mạng

Socket là tài nguyên hệ thống có trạng thái giao thức. Khi không còn cần, cần đóng theo API và giao thức. Chỉ bỏ tham chiếu wrapper không đảm bảo:
- Kết nối được đóng đúng thời điểm.
- Dữ liệu cuối cùng đã được gửi.
- Peer nhận được thông báo đóng.
- Connection pool đã trả slot.
- Task đang ghi socket đã dừng.

### 4.3. Database connection và transaction

Một connection có thể được lấy từ pool và cần trả lại. Một transaction cần commit hoặc rollback; việc wrapper bị GC không thể quyết định thay ứng dụng rằng giao dịch nên commit hay rollback.

Nếu một request kết thúc nhưng connection vẫn bị giữ, pool có thể cạn. Nếu transaction không kết thúc, database có thể giữ lock hoặc snapshot lâu hơn dự kiến.

### 4.4. Thread, task và timer

Một thread đang chạy có thể giữ stack và tham chiếu tới nhiều đối tượng. GC không thể tùy ý kết thúc thread đang hoạt động chỉ vì một object không còn được ứng dụng mong muốn. Cần tín hiệu dừng và giao thức join/await.

Timer hoặc scheduled task có thể giữ callback và context. Nếu không cancel, chúng tiếp tục giữ đồ thị đối tượng và phát sinh công việc về sau.

### 4.5. GPU và tài nguyên bất đồng bộ

Một lệnh GPU có thể tiếp tục sử dụng buffer sau khi CPU đã gửi lệnh. Việc giải phóng buffer ngay khi wrapper không còn tham chiếu có thể gây lỗi nếu thiết bị chưa hoàn tất truy cập. Cần fence, event hoặc synchronization theo API thiết bị trước khi release.

## 5. Finalizer, cleaner và giới hạn của cleanup tự động

Một số runtime cung cấp finalizer, cleaner hoặc callback được gọi khi đối tượng sắp được thu hồi hoặc khi runtime phát hiện wrapper không còn được giữ. Đây có thể là cơ chế dự phòng, nhưng có nhiều giới hạn.

### 5.1. Thời điểm không xác định

GC có thể chạy khi runtime thấy phù hợp với áp lực bộ nhớ và chính sách collector. Một đối tượng unreachable hôm nay có thể chưa được xử lý ngay. Vì vậy, finalizer/cleaner có thể chạy muộn hoặc không chạy trong một số tình huống kết thúc tiến trình.

Không nên dựa vào finalizer để:
- Trả connection về pool ngay khi request kết thúc.
- Giải phóng lock cần thiết cho luồng khác tiếp tục.
- Commit/rollback transaction đúng thời điểm.
- Flush dữ liệu cần bảo toàn.
- Đóng socket theo deadline.
- Giải phóng tài nguyên GPU ngay sau lệnh cuối.

### 5.2. Finalization có thể làm đối tượng sống lâu hơn

Một số mô hình finalization cần đưa đối tượng vào hàng đợi để xử lý trước khi vùng nhớ được thu hồi. Điều đó có thể kéo dài thời gian giữ object và làm tăng áp lực bộ nhớ. Nếu finalizer chậm hoặc bị nghẽn, hàng đợi finalization có thể tích lũy.

Một số runtime còn cho phép object được phục hồi tham chiếu từ finalizer (resurrection) hoặc có thứ tự finalization phức tạp. Không nên xây logic nghiệp vụ dựa trên thứ tự hoặc thời điểm finalizer.

### 5.3. Lỗi trong finalizer

Finalizer thường chạy trong ngữ cảnh đặc biệt, có thể bị giới hạn về thread, thứ tự, xử lý exception hoặc khả năng gọi API. Nếu finalizer chặn lâu, thực hiện I/O hoặc chờ lock, nó có thể làm chậm cleanup của các object khác.

Finalizer cũng có thể không đủ trạng thái để biết tài nguyên đã được đóng bởi đường cleanup tường minh hay chưa. Wrapper cần trạng thái closed và đồng bộ phù hợp nếu hỗ trợ cả explicit close và fallback cleanup.

### 5.4. Finalizer chỉ nên là lớp dự phòng

Một mô hình tốt hơn:
1. Owner gọi close/dispose một cách tường minh khi hoàn tất.
2. Cleanup đánh dấu wrapper đã đóng để tránh thao tác lặp nguy hiểm.
3. Finalizer/cleaner, nếu runtime cung cấp, chỉ xử lý trường hợp caller bỏ sót.
4. Tài nguyên nền được release bằng API đúng và trạng thái được quan sát.
5. Kiểm thử xác nhận đường cleanup tường minh, không phụ thuộc GC chạy.

Không phải runtime nào cũng có finalizer hoặc cleaner. Đây là lựa chọn triển khai, không phải yêu cầu phổ quát của GC.

## 6. Weak reference và cách giữ tham chiếu có chủ đích

**Weak reference** cho phép tham chiếu tới đối tượng mà không nhất thiết giữ đối tượng đó sống theo quy tắc GC. Nó hữu ích cho cache hoặc metadata phụ có thể tái tạo.

### 6.1. Weak reference không phải cleanup tài nguyên

Weak reference có thể giúp một cache không trở thành root mạnh giữ object vô thời hạn. Nhưng khi object bị thu hồi, weak reference chỉ báo rằng đối tượng không còn sẵn sàng; nó không tự đóng socket, hủy task hoặc unregister callback.

### 6.2. Weak cache và cache mạnh

| Cache mạnh | Cache dùng weak reference |
| --- | --- |
| Giữ đối tượng sống cho tới khi eviction hoặc xóa mục. | Không nhất thiết giữ đối tượng sống; GC có thể thu hồi khi không còn strong reference khác. |
| Có thể dự đoán retention qua policy rõ. | Thời gian tồn tại mục cache phụ thuộc GC. |
| Phù hợp khi cache cần bảo đảm dữ liệu còn sẵn. | Phù hợp với dữ liệu có thể tái tạo và chỉ muốn tái sử dụng nếu còn sống. |
| Cần giới hạn và eviction. | Vẫn cần quản lý key, metadata và kích thước map. |

Weak-key map hoặc ephemeron-like structure có thể giúp tránh một số chu trình giữ key/value, nhưng semantics phụ thuộc runtime. Không nên suy ra một weak map bất kỳ sẽ tự xử lý mọi đồ thị tham chiếu.

### 6.3. Khi nào weak reference hữu ích?

- Cache object có thể tái tạo.
- Metadata phụ không nên kéo dài lifetime của đối tượng chính.
- Registry quan sát đối tượng mà không sở hữu nó.
- Liên kết phụ trợ trong graph hoặc tool instrumentation.

Không dùng weak reference thay cho ownership khi ứng dụng cần bảo đảm một tài nguyên tồn tại tới khi công việc hoàn tất. Nếu đối tượng biến mất bất kỳ lúc nào, caller phải kiểm tra và xử lý trường hợp tham chiếu không còn hợp lệ.

## 7. Thiết kế cleanup xác định

Để quản lý tài nguyên ngoài bộ nhớ và ngăn logical leak, cần xác định owner và mốc cleanup ngay khi tạo tài nguyên.

### 7.1. Ownership rõ ràng

Mỗi tài nguyên nên có:
- Chủ sở hữu tạo hoặc nhận quyền quản lý.
- Danh sách borrower hoặc quy tắc chia sẻ.
- Mốc bắt đầu và kết thúc sử dụng.
- Hành động cleanup cụ thể.
- Quy tắc khi lỗi, hủy hoặc shutdown.
- Quy tắc chuyển giao ownership nếu cần.

| Câu hỏi | Ví dụ câu trả lời |
| --- | --- |
| Ai tạo? | Request handler mở connection từ pool. |
| Ai sở hữu? | Request scope sở hữu lease connection. |
| Ai được dùng? | Các bước persistence trong request. |
| Khi nào hết dùng? | Khi transaction hoàn tất và query kết thúc. |
| Ai cleanup? | Request handler trả connection về pool trong mọi đường thoát. |
| Nếu request bị hủy? | Dừng query theo API, rollback nếu cần, rồi trả connection. |

### 7.2. Cleanup theo scope

Các mô hình như RAII, context manager, try/finally, defer hoặc cleanup guard gắn hành động close với ranh giới scope. Tên và cú pháp khác nhau, nhưng mục tiêu chung là cleanup trên đường thoát bình thường và lỗi có thể xử lý.

```text
resource = acquire()

try:
    perform_work(resource)
finally:
    close(resource)
```

Đây là giả mã. Trong môi trường có cơ chế quản lý tài nguyên theo phạm vi, nên dùng cơ chế được runtime/API hỗ trợ thay vì tự xây logic cleanup dễ bị bỏ sót.

### 7.3. Idempotent close

Một thao tác close có thể được thiết kế để lần gọi thứ hai không gây hỏng trạng thái, nhưng chỉ khi hợp đồng cho phép. Wrapper có thể duy trì trạng thái Open/Closing/Closed và đồng bộ để chỉ một caller thực hiện release thật.

Điều này hữu ích khi nhiều đường lỗi cùng dẫn tới cleanup. Tuy nhiên, không nên tự giả định mọi API close hoặc release đều an toàn khi gọi lặp.

### 7.4. Cleanup theo thứ tự phụ thuộc

Nếu B phụ thuộc vào A, hãy kết thúc B trước khi đóng A.

Ví dụ:
1. Ngừng nhận request mới.
2. Chờ request đang chạy.
3. Dừng worker đang sử dụng connection pool.
4. Đóng connection pool.
5. Gỡ registry và giải phóng metadata.
6. Kết thúc component.

Với tài nguyên bất đồng bộ, cần chờ thiết bị, callback hoặc worker xác nhận đã dừng trước khi giải phóng vùng nhớ mà chúng còn tham chiếu.

## 8. Giới hạn cache, queue và registry

Một cách ngăn logical leak là giới hạn các cấu trúc có thể tăng theo thời gian.

### 8.1. Cache

- Đặt max entries hoặc max bytes.
- Có eviction và TTL rõ.
- Xóa key theo lifecycle của session/tenant.
- Theo dõi tuổi và kích thước phần tử.
- Không giữ object request đầy đủ nếu chỉ cần kết quả nhỏ.

### 8.2. Queue và task scheduler

- Đặt capacity.
- Áp dụng backpressure.
- Có deadline và cancellation.
- Xóa task hoàn tất khỏi lịch sử nếu không cần.
- Đảm bảo exception/result không giữ context lớn lâu dài.
- Dừng nhận task mới khi component chuyển sang draining.

### 8.3. Registry và listener

- Trả subscription token khi đăng ký.
- Gắn đăng ký với owner scope.
- Unregister khi owner kết thúc.
- Có kiểm tra số listener theo component.
- Đợi callback đang chạy trước khi thu hồi context.

### 8.4. Session và tenant

- Đặt TTL và giới hạn số session.
- Xóa state khi logout/expire.
- Thu hồi subscription, timer và buffer gắn với session.
- Không để cache toàn cục giữ toàn bộ graph của session đã đóng.
- Có quy trình cleanup nếu session bị bỏ dở.

## 9. Chẩn đoán logical leak và resource leak

Khi thấy bộ nhớ hoặc tài nguyên tăng, cần xác định loại tài nguyên trước khi chọn công cụ.

### 9.1. Phân loại triệu chứng

| Triệu chứng | Hướng điều tra |
| --- | --- |
| Managed heap live bytes tăng sau mỗi chu kỳ tương đương | Heap retention, cache, registry, queue, closure, task history. |
| Heap ổn định nhưng RSS tăng | Native/off-heap memory, mapping, thread stack, allocator retention, driver. |
| Số file descriptor tăng | Đường mở/đóng file, exception path, handle inheritance. |
| Số socket/kết nối tăng | Connection pool, close/shutdown, timeout, task còn giữ kết nối. |
| Database pool cạn | Connection lease không trả, transaction chưa kết thúc, query treo. |
| Số listener/timer tăng | Đăng ký lặp, thiếu unregister/cancel. |
| Số thread/task tăng | Worker không kết thúc, task bị giữ, shutdown thiếu join/await. |
| GPU memory tăng | Buffer/device object chưa release, lệnh bất đồng bộ chưa đồng bộ. |

### 9.2. Heap snapshot và retention path

Một heap snapshot cho biết các object đang tồn tại tại một thời điểm. Để tìm logical leak, cần xem:
- Object nào có số lượng hoặc retained size tăng?
- GC root nào giữ object?
- Đường tham chiếu đi qua cache, registry, callback hay queue nào?
- Object thuộc request/session/component đã kết thúc chưa?
- Đối tượng có thể được xóa khỏi collection hoặc unregister ở đâu?

**Retained size** ước lượng lượng bộ nhớ có thể được giải phóng nếu một object hoặc dominator bị loại bỏ, theo mô hình heap analyzer. Nó hữu ích hơn chỉ nhìn shallow size của một object nhỏ đang giữ cả graph lớn.

### 9.3. Dominator tree và retention graph

Một dominator là node trong đồ thị tham chiếu mà mọi đường đi từ GC roots tới một nhóm object phải đi qua nó. Nếu một registry giữ một danh sách lớn, registry hoặc node thống trị có thể là điểm bắt đầu tốt để điều tra.

```mermaid
flowchart TD
    R["GC root"] --> G["Global registry"]
    G --> A["Danh sách request cũ"]
    A --> B["Request context"]
    B --> C["Payload lớn"]
    B --> D["Callback"]
    D --> E["Buffer khác"]
```

Xóa một tham chiếu ở đúng điểm có thể làm cả graph trở thành unreachable. Nhưng trước khi xóa, phải xác minh không có borrower hợp lệ hoặc tác vụ vẫn cần dữ liệu.

### 9.4. Đo theo chu kỳ tải tương đương

Một lần đo đơn lẻ không đủ để kết luận leak. Quy trình gợi ý:
1. Ghi baseline khi service ổn định.
2. Chạy một lượng request xác định.
3. Chờ request và task hoàn tất.
4. Chạy cleanup/shutdown của phạm vi thử nghiệm.
5. Đo live heap, RSS và tài nguyên ngoài heap.
6. Lặp lại nhiều chu kỳ với cùng tải.
7. So sánh xu hướng và xác định loại tài nguyên tăng.

Có thể yêu cầu GC trong môi trường thử nghiệm để hỗ trợ phân tích, nhưng không nên coi việc gọi GC cưỡng bức là phép đo production đại diện. Collector có thể không chạy ngay hoặc không thu hồi mọi loại tài nguyên.

## 10. Ví dụ tổng hợp: service giữ lại request và connection

Giả sử một service xử lý request. Mỗi request:
- Tạo context và buffer.
- Đăng ký callback theo dõi tiến độ.
- Mượn connection từ pool.
- Gửi task nền.
- Trả response.

Có hai lỗi độc lập:

**Lỗi A — logical leak:** callback vẫn được đăng ký trong global event registry, closure giữ request context và buffer. Request đã hoàn tất nhưng graph vẫn reachable.

**Lỗi B — resource leak:** connection không được trả về pool trên đường exception. Heap wrapper có thể còn hoặc không còn, nhưng pool vẫn mất một connection khả dụng.

```mermaid
flowchart TB
    S["Service"] --> ER["Event registry"]
    ER --> CB["Callback"]
    CB --> RC["Request context đã hoàn tất"]
    RC --> BUF["Buffer lớn"]
    S --> CP["Connection pool"]
    CP --> C1["Connection đang bị giữ"]
    H["Request handler lỗi"] --> X["Bỏ qua cleanup connection"]
```

### 10.1. Sửa lỗi A

- Lưu subscription token khi đăng ký callback.
- Khi request kết thúc, unregister callback.
- Nếu callback đang chạy, đợi hoàn tất hoặc dùng giao thức cancellation.
- Chỉ capture ID hoặc dữ liệu nhỏ thay vì toàn bộ request context nếu có thể.
- Kiểm tra registry không còn entry của request đã hoàn tất.

### 10.2. Sửa lỗi B

- Đặt connection lease trong scope có cleanup.
- Dùng finally/cleanup guard hoặc cơ chế tương đương để trả connection trên cả đường thành công và lỗi.
- Rollback transaction nếu trạng thái yêu cầu.
- Nếu query bất đồng bộ, chờ query dừng hoặc hoàn tất trước khi trả connection.
- Đo active/idle/leased connection và số lần lease quá hạn.

### 10.3. Kết quả cần quan sát

Sau nhiều chu kỳ tải tương đương:
- Số callback đăng ký không tăng không giới hạn.
- Request context đã hoàn tất không còn trong retention path.
- Số connection leased trở về mức nền.
- Pool không cạn khi tải giảm.
- Heap live size và RSS có xu hướng ổn định theo đặc tính cache/allocator dự kiến.

Không nhất thiết mọi chỉ số phải quay về đúng baseline ngay lập tức; allocator có thể giữ vùng trống và cache hợp lệ có thể giữ dữ liệu trong giới hạn. Cần đánh giá xu hướng và policy đã thiết kế.

## 11. GC, finalizer và kết thúc tiến trình

GC không phải cơ chế đảm bảo mọi cleanup xảy ra trước khi tiến trình dừng.

- Tiến trình có thể bị kill trước khi collector xử lý object unreachable.
- Finalizer/cleaner có thể không chạy hoặc không hoàn tất.
- Tài nguyên hệ thống thuộc kernel có thể được thu hồi khi process exit, nhưng tác động bên ngoài không tự hoàn tác.
- Dịch vụ từ xa có thể vẫn xử lý request đã nhận.
- File đã ghi có thể vẫn tồn tại; transaction có thể đã commit.
- Thiết bị có thể có lệnh đang chạy hoặc trạng thái riêng.

Các tài nguyên cần tính bền vững hoặc giao dịch an toàn phải có protocol riêng: commit/rollback, idempotency key, lease, timeout, recovery log hoặc cơ chế tương đương. Không thể dùng GC để thay thế những hợp đồng đó.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Có GC thì không thể bị memory leak." | Đối tượng còn reachable nhưng không còn hữu ích vẫn bị giữ; đó là logical leak. |
| "Đối tượng không dùng nữa thì GC tự biết." | GC chỉ xét reachability theo mô hình của nó, không hiểu ý nghĩa nghiệp vụ. |
| "Có chu trình tham chiếu thì GC không thu hồi được." | Tracing GC có thể thu hồi chu trình unreachable; reference counting thuần có thể cần cycle handling. |
| "Heap ổn định nghĩa là tiến trình không rò rỉ." | Native memory, handles, sockets, thread stacks và device memory có thể tăng ngoài heap. |
| "GC thu hồi wrapper thì socket tự đóng ngay." | Wrapper và tài nguyên nền có lifetime khác nhau; cần close theo hợp đồng. |
| "Finalizer chạy ngay khi object unreachable." | Thời điểm không xác định; finalization có thể bị trì hoãn hoặc không chạy khi process kết thúc. |
| "Weak reference giải quyết resource leak." | Weak reference không giữ object sống nhưng không close tài nguyên hệ thống. |
| "Tăng tần suất GC sẽ sửa logical leak." | Nếu object còn reachable, GC vẫn phải giữ; cần bỏ tham chiếu không cần thiết. |
| "Gọi GC cưỡng bức là cách dọn tài nguyên." | GC không thay thế explicit cleanup và không bảo đảm thu hồi tài nguyên ngoài heap. |
| "Đóng wrapper là luôn đủ." | Cần xác nhận API đã release native handle, unregister callback và dừng task phụ thuộc. |
| "RSS tăng chứng minh heap leak." | RSS còn phản ánh native allocation, mapping, stack, shared pages và allocator reserve. |
| "Request đã trả response thì mọi tài nguyên request đã xong." | Task nền, callback, query hoặc I/O có thể vẫn chạy và giữ dữ liệu. |

## 13. Checklist thiết kế và vận hành

### 13.1. Với đối tượng được GC quản lý

- Mỗi cache có giới hạn dung lượng và policy eviction không?
- Registry/listener có token unregister và owner rõ ràng không?
- Queue có capacity, backpressure và deadline không?
- Task hoàn tất có được loại khỏi scheduler/history không?
- Closure có giữ context hoặc buffer lớn ngoài nhu cầu không?
- TLS/thread-local cache có được reset hoặc giới hạn khi worker tái sử dụng không?
- Object graph có đường tham chiếu từ root ngoài dự kiến không?

### 13.2. Với tài nguyên ngoài heap

- Mỗi file/socket/connection/device buffer có owner không?
- Có close/release xác định trên mọi đường thoát không?
- Transaction được commit/rollback rõ ràng không?
- Task/callback được cancel và await/join khi shutdown không?
- Có chờ GPU/device hoặc I/O bất đồng bộ hoàn tất trước release không?
- Native allocation có được đo và có API release không?
- Finalizer chỉ là fallback hay đang bị dùng làm cơ chế chính?

### 13.3. Với chẩn đoán

- Theo dõi heap live size và retained size.
- Theo dõi RSS và native/off-heap usage.
- Theo dõi descriptor, socket, connection, thread, timer và listener count.
- So sánh các snapshot sau workload tương đương.
- Tìm retention path từ GC roots.
- Kiểm tra resource count sau cleanup và shutdown.
- Kiểm thử cả lỗi giữa chừng, cancellation và dừng cưỡng bức.

## 14. Bài tập tự kiểm tra

### Bài 1. Reachable nhưng không còn cần

Một request đã trả response. Một global map vẫn giữ request context để debug nhưng không có bước xóa.

- Vì sao GC không thu hồi context?
- Đường tham chiếu nào cần kiểm tra?
- Có thể giữ thông tin debug nào thay cho toàn bộ context?

**Gợi ý:** Global map là root hoặc reachable từ root. Xóa entry khi hết hạn; chỉ giữ ID, timestamp hoặc bản ghi log nhỏ nếu không cần graph đối tượng.

### Bài 2. Heap ổn định, RSS tăng

Một service có managed heap ổn định nhưng RSS tăng sau mỗi lần xử lý ảnh.

- Những vùng nào ngoài heap có thể tăng?
- Công cụ/số liệu nào nên quan sát?
- Vì sao yêu cầu GC không nhất thiết làm RSS giảm?

**Gợi ý:** Native image buffer, direct buffer, mapping, thread stack hoặc allocator retention. Theo dõi native allocation/device usage và release của wrapper. Allocator có thể giữ trang để tái sử dụng.

### Bài 3. File handle bị rò rỉ

Một ứng dụng mở file trong mỗi request và số descriptor tăng dần.

- GC có bảo đảm đóng file đúng lúc không?
- Cleanup nên gắn với lifetime nào?
- Đường lỗi nào cần kiểm thử?

**Gợi ý:** Dùng scope/request ownership với close tường minh trong mọi đường thoát; kiểm thử parse lỗi, timeout, cancellation và exception sau khi mở file.

### Bài 4. Listener giữ closure

Một component đăng ký callback với event bus. Sau khi component dừng, heap snapshot vẫn cho thấy component và cache của nó còn sống.

- Registry nào có thể giữ callback?
- Closure có thể giữ những gì?
- Quy trình unload an toàn cần bước nào?

**Gợi ý:** Unregister subscription, cancel timer, chờ callback đang chạy kết thúc rồi giải phóng context. Kiểm tra retention path từ registry tới component.

### Bài 5. Connection pool cạn

Các request thất bại đôi khi khiến connection không được trả về pool.

- Đây là logical leak, resource leak hay cả hai?
- Transaction và query đang chạy cần được xử lý thế nào?
- Chỉ chờ GC có giải quyết được không?

**Gợi ý:** Connection lease/resource leak; wrapper có thể đồng thời bị giữ hoặc không. Dừng query theo API, commit/rollback theo trạng thái, rồi trả connection bằng cleanup xác định.

### Bài 6. Finalizer không kịp chạy

Một chương trình tạo nhiều wrapper native và dựa vào finalizer để release native buffer. Khi tải cao, native memory tăng mạnh.

- Vì sao finalizer có thể bị chậm?
- Nên thay đổi ownership và cleanup ra sao?
- Finalizer còn vai trò nào?

**Gợi ý:** Finalization không xác định và có thể bị nghẽn. Gọi release tường minh khi owner kết thúc; finalizer chỉ là fallback phòng caller bỏ sót, nếu runtime hỗ trợ.

### Bài 7. Task nền giữ request region

Handler enqueue task mang tham chiếu tới buffer trong request region rồi kết thúc request.

- Vì sao queue không tự kéo dài lifetime?
- Có những chiến lược nào để bảo đảm an toàn?
- Khi nào được reset region?

**Gợi ý:** Queue chỉ giữ tham chiếu; region có thể đã reset. Chờ task, copy dữ liệu hoặc chuyển ownership sang task. Chỉ reset khi không còn borrower.

## Ghi nhớ

- GC thu hồi đối tượng dựa trên reachability, không dựa trên việc đối tượng còn hữu ích về mặt nghiệp vụ hay không.
- **Logical memory leak** xảy ra khi cache, registry, callback, queue, task hoặc closure giữ đối tượng lâu hơn nhu cầu.
- Tracing GC có thể thu hồi chu trình unreachable; chu trình không tự động đồng nghĩa với leak.
- Heap được GC quản lý chỉ là một phần bộ nhớ tiến trình; native/off-heap, mapping và device memory cần được theo dõi riêng.
- File, socket, database connection, transaction, lock, thread, timer, subscription và GPU buffer cần cleanup theo hợp đồng riêng.
- Finalizer/cleaner có thời điểm không xác định và chỉ nên là lớp dự phòng khi runtime hỗ trợ.
- Weak reference có thể tránh giữ object sống nhưng không thay thế ownership hoặc close tài nguyên.
- Cleanup xác định cần owner, scope, thứ tự phụ thuộc, cancellation và xác nhận task/borrower đã dừng.
- Chẩn đoán phải kết hợp heap snapshot, retention path, RSS, native memory và số lượng tài nguyên hệ thống.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
