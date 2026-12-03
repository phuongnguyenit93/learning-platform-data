# Trạng thái toàn cục và tài nguyên do thư viện giữ

## Mục tiêu học tập

Trong chương **Thư viện và phụ thuộc** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt trạng thái toàn cục của process, trạng thái nội bộ của một library instance, trạng thái theo thread và trạng thái theo object/instance.
2. Nhận biết các dạng dữ liệu và tài nguyên mà thư viện có thể giữ ngầm sau một lời gọi API.
3. Hiểu vòng đời khởi tạo, sử dụng, đóng và giải phóng tài nguyên do thư viện quản lý.
4. Phân biệt tài nguyên do caller sở hữu, thư viện sở hữu, tài nguyên mượn và tài nguyên chia sẻ.
5. Nhận diện rủi ro thread safety, lazy initialization, callback, cache, background worker và shutdown đồng thời.
6. Hiểu vì sao một thư viện được nạp nhiều lần hoặc có nhiều bản sao có thể tạo nhiều vùng trạng thái riêng.
7. Thiết kế API có ownership, lifetime và quy tắc cleanup rõ ràng.
8. Chẩn đoán resource leak, use-after-free, deadlock và lỗi chỉ xuất hiện khi unload hoặc kết thúc process.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Thư viện có thể được liên kết tĩnh, nạp động, nhúng vào runtime hoặc chạy trong process/service. Ví dụ về file handle, socket, thread, cache, callback và allocator áp dụng theo khái niệm; API cụ thể phụ thuộc hệ điều hành, loader và thư viện.

## 1. Thư viện có thể giữ trạng thái sau khi hàm trả về

Một lời gọi thư viện nhìn bề ngoài có thể rất đơn giản:

~~~text
result = library_process(input)
~~~

Nhưng bên trong thư viện có thể:

- Lưu cấu hình vào biến nội bộ.
- Giữ cache để lần gọi sau dùng lại.
- Tạo connection pool hoặc giữ socket.
- Khởi động worker thread.
- Đăng ký callback với hệ điều hành hoặc runtime.
- Tạo timer, event subscription hoặc file watcher.
- Giữ buffer, memory pool hoặc object dùng chung.
- Lưu trạng thái xác thực, session hoặc token.
- Đăng ký handler cho signal, log hoặc telemetry.

Những thứ này có thể tiếp tục tồn tại sau khi hàm library_process trả về. Vì vậy, gọi một hàm xong không đồng nghĩa thư viện đã hết sử dụng tài nguyên.

**Trạng thái toàn cục (global state)** là dữ liệu hoặc trạng thái được nhiều lời gọi hay nhiều thành phần truy cập qua một phạm vi chung, thay vì thuộc riêng một lần gọi. **Tài nguyên do thư viện giữ** là tài nguyên mà thư viện đã tạo, nhận quyền quản lý hoặc đăng ký sử dụng và còn phải theo dõi trong vòng đời của nó.

Hai khái niệm thường đi cùng nhau: trạng thái toàn cục có thể chứa handle, pointer, reference count hoặc thông tin về tài nguyên mà thư viện đang giữ.

## 2. “Toàn cục” là toàn cục trong phạm vi nào?

Từ global dễ gây hiểu nhầm rằng chỉ có một bản trạng thái duy nhất trên toàn máy. Thực tế, phạm vi phụ thuộc cách chương trình được tổ chức và nạp:

| Phạm vi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Object/instance state** | Thuộc một object hoặc một context được tạo riêng | Một client object có cấu hình và connection riêng |
| **Thread-local state** | Mỗi thread có bản trạng thái riêng | Error context hoặc scratch buffer theo thread |
| **Library-instance state** | Thuộc một instance của thư viện trong process/loader namespace | Cache hoặc registry nội bộ của shared library |
| **Process-wide state** | Dùng chung trong một process | Một registry singleton được nhiều module truy cập |
| **System/service-wide state** | Dùng chung giữa nhiều process qua dịch vụ hoặc tài nguyên hệ thống | Daemon, database hoặc shared memory |

Một biến global trong thư viện thường chỉ là global trong phạm vi instance/module được nạp, không phải một biến dùng chung tự động giữa mọi process.

Mỗi process thường có address space riêng. Hai process cùng nạp một shared library có thể có hai bản trạng thái dữ liệu riêng, dù các trang code có thể được hệ điều hành chia sẻ vật lý.

## 3. Trạng thái global, static và singleton

Thư viện có thể lưu trạng thái bằng:

- Biến global.
- Biến static ở phạm vi file hoặc module.
- Một singleton được khởi tạo lần đầu khi API được gọi.
- Registry hoặc manager nội bộ.
- Một object context duy nhất được thư viện tạo ngầm.
- Thread-local storage.

Ví dụ khái niệm:

~~~text
library:
    global_config
    global_cache
    global_connection_pool

initialize(config):
    global_config = config
    create_pool(global_connection_pool)

process(request):
    use(global_config, global_cache, global_connection_pool)
~~~

Caller có thể không nhìn thấy các biến này trong API, nhưng chúng ảnh hưởng kết quả và hành vi giữa các lần gọi.

### Singleton không phải lúc nào cũng là một instance duy nhất

Một singleton thường có nghĩa một instance trong một phạm vi xác định. Phạm vi đó có thể là:

- Một process.
- Một module hoặc shared-library instance.
- Một loader namespace.
- Một runtime container.
- Một application context.

Nếu cùng thư viện được đóng gói tĩnh vào hai module khác nhau, mỗi module có thể chứa một bản sao riêng của global state. Nếu loader cho phép nạp cùng thư viện trong các namespace độc lập, mỗi namespace cũng có thể có state riêng.

Do đó, không nên giả định singleton của thư viện luôn là singleton của toàn process trừ khi cơ chế triển khai bảo đảm điều đó.

## 4. Trạng thái theo instance và API có context rõ ràng

Thay vì lưu mọi thứ trong global state, thư viện có thể tạo một context riêng cho mỗi client hoặc phiên làm việc:

~~~text
context = library_create(config)

result_a = library_process(context, input_a)
result_b = library_process(context, input_b)

library_destroy(context)
~~~

Context có thể chứa:

- Cấu hình riêng.
- Cache riêng.
- Connection pool riêng.
- Bộ đếm và trạng thái lỗi.
- Tài nguyên cần giải phóng.

Ưu điểm:

- Caller biết instance nào đang được sử dụng.
- Có thể tạo nhiều cấu hình hoặc tenant độc lập.
- Vòng đời dễ quản lý hơn.
- Có thể kiểm soát shutdown theo từng context.
- Ít xung đột giữa các lần sử dụng độc lập.

Đánh đổi là caller phải quản lý handle/context và không được sử dụng sau khi destroy.

### Khi nào global state vẫn hợp lý?

Global state có thể phù hợp cho dữ liệu thật sự dùng chung như:

- Bảng tra cứu immutable.
- Metadata chỉ đọc sau khởi tạo.
- Một registry process-wide được thiết kế rõ.
- Cache chia sẻ có giới hạn và có chính sách đồng bộ.

Điều quan trọng là phạm vi, ownership, đồng bộ và vòng đời phải được định nghĩa, không để chúng trở thành hành vi ngầm.

## 5. Những loại tài nguyên thư viện thường giữ

| Loại tài nguyên | Ví dụ | Việc cần quản lý |
| --- | --- | --- |
| **Memory** | Buffer, object, arena, cache | Cấp phát, ownership, lifetime, giải phóng |
| **File/resource handle** | File descriptor, file handle, device handle | Đóng đúng một lần, xử lý lỗi và quyền truy cập |
| **Network** | Socket, connection pool, TLS session | Timeout, đóng kết nối, loại connection hỏng |
| **Thread/task** | Worker, scheduler, background task | Dừng, cancel, join hoặc chờ completion |
| **Timer** | Periodic timer, delayed callback | Hủy timer và xử lý callback đang pending |
| **Registration** | Signal handler, event subscription, file watcher | Unregister trước khi giải phóng callback state |
| **GPU/device** | Context, buffer, command queue | Đồng bộ completion và giải phóng theo thứ tự |
| **External session** | Database transaction, remote session, lease | Commit/rollback, release, expire hoặc renew |
| **Global hook** | Logging hook, allocator hook, error handler | Khôi phục cấu hình cũ và tránh xung đột |

Không phải mọi tài nguyên đều được giải phóng bằng một lệnh close. Một số cần dừng hoạt động, chờ tác vụ hoàn tất, unregister, flush, rollback hoặc gửi thông điệp tới dịch vụ bên ngoài.

## 6. Ownership: ai chịu trách nhiệm giải phóng?

Một hợp đồng API tốt cần trả lời:

1. Ai tạo tài nguyên?
2. Ai sở hữu tài nguyên sau khi hàm trả về?
3. Ai có quyền sử dụng hoặc thay đổi?
4. Ai phải đóng hoặc giải phóng?
5. Thời điểm nào tài nguyên hết hiệu lực?
6. Điều gì xảy ra nếu thao tác thất bại giữa chừng?

Các mô hình thường gặp:

| Mô hình | Ý nghĩa | Trách nhiệm |
| --- | --- | --- |
| **Library-owned** | Thư viện tạo và giữ tài nguyên nội bộ | Thư viện đóng/giải phóng qua shutdown hoặc destroy |
| **Caller-owned** | Caller cấp và quản lý tài nguyên | Caller giữ lifetime; thư viện chỉ dùng theo hợp đồng |
| **Ownership transfer** | Một bên chuyển quyền sở hữu cho bên kia | Bên nhận chịu trách nhiệm sau thời điểm chuyển |
| **Borrowed/reference** | Thư viện chỉ mượn tài nguyên trong thời gian giới hạn | Bên sở hữu phải giữ tài nguyên sống đủ lâu |
| **Shared ownership** | Nhiều bên cùng giữ quyền sử dụng/lifetime | Cần reference count, lease hoặc giao thức chia sẻ |

### Ví dụ: thư viện nhận buffer

~~~text
library_send(buffer, length)
~~~

Lời gọi trên chưa cho biết thư viện:

- Copy dữ liệu trước khi trả về.
- Chỉ mượn buffer trong lúc hàm chạy.
- Giữ pointer và đọc bất đồng bộ sau khi hàm trả về.
- Nhận quyền sở hữu buffer và tự giải phóng.

Đây là khác biệt quan trọng. Nếu thư viện giữ pointer để gửi bất đồng bộ, caller không được sửa hoặc giải phóng buffer trước completion. API cần mô tả rõ lifetime hoặc cung cấp callback/future báo khi buffer không còn được sử dụng.

## 7. Vòng đời của tài nguyên do thư viện giữ

Một vòng đời tổng quát:

~~~mermaid
flowchart TD
    A["Chưa khởi tạo"] --> B["Initialize"]
    B --> C["Đã tạo state và tài nguyên"]
    C --> D["Sử dụng qua API"]
    D --> E["Ngừng nhận công việc mới"]
    E --> F["Cancel / drain / chờ completion"]
    F --> G["Đóng và giải phóng tài nguyên"]
    G --> H["Đã shutdown"]
~~~

Các giai đoạn cần có quy tắc:

- **Initialize:** cấp phát memory, đọc cấu hình, mở handle, tạo worker.
- **Active:** nhận request, sử dụng cache và tài nguyên.
- **Quiescing:** ngừng nhận công việc mới, nhưng có thể vẫn hoàn tất công việc đang chạy.
- **Draining:** xử lý hoặc hủy work item còn pending.
- **Shutdown:** đóng socket, unregister callback, dừng thread và giải phóng state.
- **Destroyed:** context/module không còn được phép truy cập.

Không nên gom tất cả vào một hàm cleanup không có thứ tự. Tài nguyên này có thể phụ thuộc tài nguyên khác; ví dụ worker cần event queue để kết thúc, callback cần object context để kiểm tra trạng thái, và connection cần được đóng trước khi pool bị giải phóng.

## 8. Khởi tạo một lần và lazy initialization

Thư viện có thể khởi tạo global state:

- Khi process load module.
- Khi runtime gọi initializer.
- Khi caller gọi hàm initialize tường minh.
- Ở lần đầu tiên một API được sử dụng (lazy initialization).
- Khi tạo context hoặc object đầu tiên.

### Lazy initialization có race

Nếu hai thread cùng gọi API lần đầu, cả hai có thể cùng thấy state chưa được khởi tạo và cùng tạo tài nguyên:

~~~text
Thread A: thấy initialized = false
Thread B: thấy initialized = false
Thread A: tạo global pool
Thread B: tạo global pool
~~~

Kết quả có thể là leak, ghi đè handle hoặc hai pool cùng chạy.

Cần một cơ chế one-time initialization/thread-safe initialization phù hợp. Không chỉ dùng một boolean thông thường nếu nhiều thread có thể truy cập đồng thời.

### Initialization failure

Khởi tạo có thể thất bại giữa chừng:

1. Cấp phát cache thành công.
2. Mở socket thành công.
3. Tạo worker thất bại.

Thư viện phải giải phóng những tài nguyên đã tạo trước đó và để state trở về trạng thái nhất quán. Không để caller nghĩ thư viện đã sẵn sàng khi chỉ một phần tài nguyên được tạo.

## 9. Thread safety của global state

Nếu nhiều thread gọi cùng một thư viện, họ có thể đồng thời đọc/ghi global state hoặc dùng chung tài nguyên.

Các rủi ro:

- Data race khi cập nhật biến không được đồng bộ.
- Cache bị ghi đè hoặc mất cập nhật.
- Reference count sai.
- Hai thread cùng đóng một handle.
- Connection được dùng đồng thời ngoài hợp đồng.
- Shutdown xảy ra trong khi thread khác đang gọi API.

Các chiến lược thường gặp:

| Chiến lược | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Immutable after init** | Khởi tạo xong chỉ đọc | Dễ chia sẻ; cần xử lý thay đổi cấu hình bằng phiên bản mới |
| **Mutex/lock** | Bảo vệ vùng state dùng chung | Đơn giản nhưng có contention và nguy cơ deadlock |
| **Atomic state** | Dùng thao tác atomic cho biến/counter phù hợp | Không thay thế lock cho invariant phức tạp |
| **Thread-local state** | Mỗi thread có state riêng | Giảm contention nhưng tăng memory và cleanup phức tạp |
| **Per-context state** | Mỗi caller/instance có state riêng | Cô lập tốt hơn nhưng cần quản lý context |
| **Single-owner thread** | Một thread duy nhất sửa state; bên khác gửi message | Giảm chia sẻ trực tiếp nhưng cần queue và xử lý backpressure |

Tài liệu thư viện nên nêu rõ API nào thread-safe, API nào cần serialize và có thể gọi đồng thời trên cùng context hay không.

## 10. Reentrancy và callback vào thư viện

Một thư viện có thể gọi callback do caller đăng ký. Callback đó có thể gọi ngược lại thư viện:

~~~text
library_operation():
    lock(global_state)
    update_state()
    invoke_user_callback()
    unlock(global_state)
~~~

Nếu callback gọi một API khác cần cùng lock, chương trình có thể deadlock. Nếu lock là recursive, state vẫn có thể bị quan sát ở trạng thái chưa hoàn chỉnh.

Một số nguyên tắc:

- Không gọi callback tùy ý khi đang giữ lock nội bộ nếu có thể tránh.
- Hoàn tất cập nhật invariant trước khi phát callback.
- Chụp dữ liệu cần gửi ra ngoài rồi nhả lock trước khi callback.
- Quy định callback chạy đồng bộ hay bất đồng bộ.
- Quy định callback có thể gọi lại API, hủy context hoặc unload module hay không.
- Quản lý lifetime của callback và user data.

**Thread-safe** và **reentrant** không đồng nghĩa. Một hàm có thể an toàn khi hai thread gọi đồng thời nhưng không an toàn khi bị gọi lồng lại trong cùng call chain.

## 11. Cache và registry toàn cục

Thư viện thường giữ cache để giảm chi phí truy cập hoặc registry để tra cứu object:

- Cache DNS hoặc metadata.
- Cache kết quả phân tích/biên dịch.
- Cache token hoặc credential.
- Registry plugin và handler.
- Bảng ánh xạ handle tới object.
- Cache connection hoặc session.

Global cache cần có:

- Giới hạn dung lượng hoặc eviction policy.
- Quy tắc invalidation khi dữ liệu nguồn thay đổi.
- TTL hoặc version nếu dữ liệu có thể lỗi thời.
- Đồng bộ khi nhiều thread cập nhật.
- Chính sách khi cache entry đang được sử dụng.
- Cách giải phóng khi shutdown.

### Cache có thể giữ tài nguyên sống lâu hơn dự kiến

Một cache entry có thể giữ reference tới object, file handle, connection hoặc plugin. Dù caller đã bỏ object gốc, cache vẫn giữ reference nên tài nguyên chưa được giải phóng.

Đây có thể là hành vi có chủ đích, nhưng cần eviction và cleanup đúng. Nếu không, cache trở thành nguồn resource leak.

## 12. Pool và tài nguyên được tái sử dụng

Thư viện có thể quản lý:

- Connection pool.
- Thread pool.
- Buffer pool.
- Object pool.
- Handle pool.

Pool giảm chi phí tạo/hủy lặp lại và giới hạn số tài nguyên đang dùng. Nhưng pool cũng có vòng đời và trạng thái toàn cục riêng:

- Số lượng tối đa.
- Số lượng idle.
- Số tài nguyên đang được mượn.
- Queue chờ acquire.
- Timeout acquire.
- Chính sách loại bỏ tài nguyên hỏng.
- Chính sách đóng khi shutdown.

Nếu caller quên release resource về pool, pool có thể cạn dù tài nguyên vẫn tồn tại. Nếu trả resource quá sớm khi một thao tác bất đồng bộ còn dùng, dữ liệu có thể bị hỏng.

## 13. Thread và background worker do thư viện tạo

Một số thư viện tạo worker thread mà caller không trực tiếp nhìn thấy. Worker có thể:

- Gửi telemetry hoặc log.
- Duy trì connection.
- Xử lý callback.
- Thực hiện cleanup định kỳ.
- Làm mới cache hoặc token.
- Nhận completion từ thiết bị.

Tài nguyên thread không chỉ là stack và CPU. Worker có thể giữ queue, lock, socket, timer và reference tới object khác.

### Shutdown worker đúng cách

Một trình tự thường gặp:

1. Chuyển library state sang stopping.
2. Từ chối công việc mới hoặc ngừng enqueue.
3. Gửi stop signal tới worker.
4. Đánh thức worker nếu đang chờ queue.
5. Drain hoặc hủy work item theo policy.
6. Join/chờ worker kết thúc.
7. Giải phóng queue, lock, buffer và state mà worker từng truy cập.

Không giải phóng queue hoặc global state trước khi worker kết thúc. Nếu worker vẫn chạy, nó có thể truy cập vùng nhớ đã bị giải phóng.

## 14. Timer, event registration và callback lifetime

Thư viện có thể đăng ký timer, signal handler, file watcher, event subscription hoặc callback với một runtime khác.

Đăng ký thường tạo ra một quan hệ lâu dài:

~~~text
register(callback, user_data)
...
unregister(callback)
~~~

Unregister không phải lúc nào cũng bảo đảm callback đang chạy đã kết thúc. Callback có thể đã được enqueue hoặc đang thực thi.

Trước khi giải phóng user data hoặc object context, cần biết:

- Có callback nào đang chạy không?
- Có callback pending trong queue không?
- Unregister có chờ callback hoàn tất không?
- Có cần một barrier, join hoặc completion acknowledgment không?
- Callback có thể đăng ký lại trong lúc shutdown không?

Một API tốt mô tả rõ cancel/unregister là best-effort hay có bảo đảm không callback mới bắt đầu sau khi trả về.

## 15. Quản lý memory qua ranh giới thư viện

Một lỗi phổ biến là cấp phát ở một phía nhưng giải phóng ở allocator khác:

~~~text
Library A: allocate object
Application B: free object
~~~

Điều này có thể không an toàn nếu hai phía dùng allocator, heap, runtime hoặc quy tắc debug khác nhau.

Các lựa chọn an toàn hơn:

- Thành phần cấp phát cung cấp hàm destroy/free tương ứng.
- Caller cấp buffer và giữ ownership theo hợp đồng.
- Hai bên dùng cùng allocator với quy tắc được công bố.
- Dùng opaque handle và API create/destroy.
- Trả dữ liệu bằng caller-provided buffer hoặc query-size-then-fill nếu phù hợp.

Không chỉ memory allocator mới có ranh giới ownership. File handle, socket, GPU resource và object runtime cũng cần được đóng/giải phóng bằng API đúng với thành phần sở hữu.

## 16. Nhiều bản sao của cùng một thư viện

Một process có thể vô tình chứa nhiều bản state của cùng thư viện:

- Một dependency được static-link vào executable và một dependency khác static-link vào plugin.
- Hai module đóng gói hai phiên bản khác nhau của cùng thư viện.
- Loader nạp cùng shared library vào các namespace độc lập.
- Một process dùng nhiều runtime instance hoặc plugin host riêng.

Khi đó có thể tồn tại:

- Hai global cache không chia sẻ dữ liệu.
- Hai singleton cùng nghĩ mình là instance duy nhất.
- Hai bộ logging/allocator/registry.
- Hai phiên bản TLS hoặc thread-local state.
- Hai hệ thống background worker.

### Vì sao điều này quan trọng?

Giả sử module A đăng ký plugin vào registry của bản thư viện A, nhưng module B tra registry của bản thư viện B. Cả hai đều gọi hàm cùng tên nhưng không nhìn thấy state của nhau.

Hoặc một object được tạo bởi allocator của bản thư viện A rồi giải phóng bằng allocator của bản B. Điều này có thể gây hỏng heap hoặc lỗi khó tái hiện.

Khi thiết kế plugin và dependency graph, cần kiểm tra thư viện có được chia sẻ đúng instance hay mỗi module chứa một bản riêng.

## 17. Unload thư viện và thứ tự giải phóng

Nạp động cho phép load và unload module trong runtime. Nhưng unload chỉ an toàn khi không còn code hoặc dữ liệu của module được sử dụng.

Trước khi unload, thường cần:

1. Ngừng nhận lời gọi mới.
2. Đánh dấu context/module đang shutdown.
3. Hủy hoặc unregister callback và timer.
4. Dừng background worker và chờ completion.
5. Hoàn tất hoặc hủy I/O đang dùng buffer của thư viện.
6. Giải phóng object, handle và cache.
7. Xác nhận không còn function pointer hoặc callback trỏ vào code của module.
8. Sau đó mới yêu cầu loader unload module.

~~~mermaid
flowchart TD
    A["Module đang hoạt động"] --> B["Ngừng nhận API call mới"]
    B --> C["Unregister callback / timer"]
    C --> D["Stop và join worker"]
    D --> E["Drain hoặc cancel I/O"]
    E --> F["Giải phóng object và resource"]
    F --> G["Xác nhận không còn code reference"]
    G --> H["Unload module"]
~~~

Nếu unload khi một thread vẫn đang chạy code của thư viện, địa chỉ lệnh có thể không còn được ánh xạ. Nếu callback còn pending, callback có thể nhảy vào code đã unload.

### Finalizer không thay thế shutdown có kiểm soát

Một số runtime có destructor, finalizer hoặc module unload hook. Thứ tự gọi có thể không phù hợp với dependency giữa các thư viện, worker hoặc callback. Không nên dựa vào finalizer để giải phóng tài nguyên quan trọng mà không có hợp đồng shutdown rõ.

## 18. Process exit không thay thế cleanup nghiệp vụ

Khi process kết thúc, hệ điều hành thường thu hồi nhiều tài nguyên gắn với process như address space, file descriptor hoặc socket handle. Nhưng không nên xem process exit là cách cleanup bình thường:

- Remote server có thể vẫn xử lý request đã nhận.
- Transaction có thể cần rollback hoặc xác định trạng thái.
- Dữ liệu trong user-space buffer có thể chưa được flush.
- Thiết bị có thể vẫn đang thực hiện command.
- Một dịch vụ bên ngoài có thể giữ lease/session tới khi timeout.
- Log hoặc telemetry có thể chưa được gửi.
- Shared memory hoặc tài nguyên hệ thống có thể có vòng đời riêng.

Cleanup tường minh giúp ứng dụng biết trạng thái cuối, giải phóng tài nguyên theo đúng thứ tự và tránh để hệ thống khác phải chờ timeout.

## 19. Fork, process creation và global state

Trên một số hệ điều hành, tạo process con bằng cơ chế fork có thể sao chép trạng thái bộ nhớ của process cha theo copy-on-write. Điều này không đồng nghĩa các thread, lock và background worker đều được sao chép thành trạng thái hợp lệ trong process con.

Nếu thư viện giữ global mutex, worker thread hoặc connection pool, process con có thể thừa hưởng trạng thái lock đang bị giữ bởi thread không tồn tại trong child. Dùng thư viện sau fork trước exec có thể nguy hiểm nếu thư viện không hỗ trợ rõ ràng.

Các quy tắc cần xem:

- API của OS cho fork/process creation.
- Thư viện có hỗ trợ fork-safety không.
- Có cần đóng/reinitialize connection và lock trong child không.
- Có nên tạo worker hoặc nạp thư viện sau khi process con khởi động không.

Đây là vấn đề nền tảng cụ thể; không giả định mọi cơ chế tạo process đều sao chép hoặc kế thừa resource giống nhau.

## 20. Cấu hình global và ảnh hưởng giữa các caller

Một hàm cấu hình global có thể ảnh hưởng mọi caller dùng cùng library instance:

~~~text
library_set_timeout(500 ms)
library_set_log_level(DEBUG)
~~~

Nếu một thành phần đổi timeout hoặc log level, thành phần khác có thể bị ảnh hưởng dù không gọi hàm cấu hình.

Rủi ro:

- Hai tenant cần cấu hình khác nhau.
- Một request thay đổi chế độ debug làm tăng log cho toàn process.
- Một module đổi allocator hook hoặc callback toàn cục.
- Test chạy song song làm rò cấu hình giữa các test.

Nếu cấu hình cần khác nhau theo caller, nên đặt trong context/instance thay vì global mutable state. Nếu global config là cần thiết, phải có quy tắc cập nhật, đồng bộ và thời điểm hiệu lực rõ.

## 21. Lỗi thường gặp khi quản lý tài nguyên thư viện

| Lỗi | Nguyên nhân | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Resource leak | Không đóng handle hoặc không release object | Cạn file descriptor, socket, memory hoặc pool |
| Double close/free | Hai bên cùng nghĩ mình sở hữu | Handle bị đóng nhầm hoặc heap corruption |
| Use-after-free | Callback/worker vẫn dùng dữ liệu đã giải phóng | Crash hoặc dữ liệu sai |
| Race trong init | Nhiều thread khởi tạo global state cùng lúc | Tạo trùng hoặc state không nhất quán |
| Race trong shutdown | Destroy trong lúc API call đang chạy | Deadlock, crash hoặc resource leak |
| Hidden background thread | Caller không biết thư viện tạo worker | Process khó dừng, giữ tài nguyên lâu |
| Callback sau unload | Unregister không chờ callback hoàn tất | Nhảy vào code đã unload |
| Cache giữ reference | Eviction/cleanup không đúng | Object hoặc resource không được giải phóng |
| Cross-allocator free | Cấp phát và giải phóng ở allocator khác | Hỏng heap hoặc crash |
| Duplicate library instance | Nhiều bản state cùng tồn tại | Registry/cache/config không đồng nhất |
| Global config leakage | Một caller thay đổi state dùng chung | Ảnh hưởng thành phần khác |
| Fork-unsafe state | Lock/worker được kế thừa không hợp lệ | Deadlock trong process con |

## 22. Thiết kế API để ownership rõ ràng

Một thư viện dễ sử dụng nên công bố:

- Hàm initialize và điều kiện gọi.
- Hàm create/destroy cho context hoặc object.
- Tài nguyên do caller cấp hay thư viện cấp.
- Bên nào có trách nhiệm close/free.
- Borrowed data có lifetime tới khi nào.
- API nào thread-safe và reentrant.
- Có background thread hoặc callback ngầm không.
- Shutdown có chờ worker/callback/I/O hoàn tất không.
- Module có thể unload an toàn trong điều kiện nào.
- Cách xử lý lỗi khi initialize hoặc destroy một phần.

### Ưu tiên context tường minh khi có nhiều instance

~~~text
ctx = library_create(config)

library_set_option(ctx, option)
library_execute(ctx, request)

library_shutdown(ctx)
library_destroy(ctx)
~~~

Tách shutdown khỏi destroy có thể hữu ích:

- Shutdown dừng công việc và giải phóng tài nguyên bên ngoài.
- Destroy giải phóng bộ nhớ của context sau khi không còn reference.

Không phải thư viện nào cũng cần hai hàm riêng, nhưng semantics phải rõ.

### Idempotent cleanup

Cleanup có thể được gọi trong nhiều nhánh lỗi. Thiết kế destroy/shutdown có trạng thái rõ và xử lý lặp an toàn giúp giảm lỗi cleanup kép. Tuy nhiên, idempotent cleanup không cho phép dùng context sau khi destroy; caller vẫn phải tuân thủ lifetime.

## 23. Quan sát và chẩn đoán

Để hiểu thư viện đang giữ gì, nên có metric và công cụ quan sát:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Live object/context count** | Số context hoặc object còn tồn tại |
| **Open handle count** | Số file/socket/device handle đang mở |
| **Pool in-use / idle / pending** | Trạng thái tài nguyên trong pool |
| **Worker thread count** | Số thread do thư viện quản lý |
| **Pending callback/timer count** | Công việc đã đăng ký nhưng chưa hoàn tất |
| **Cache size / eviction count** | Dung lượng và hoạt động của cache |
| **Allocation/free count** | Cân bằng cấp phát và giải phóng |
| **Shutdown duration** | Thời gian dừng và drain tài nguyên |
| **Unload failure / busy reference** | Module còn được tham chiếu hoặc chưa thể unload |

### Quy trình điều tra

1. Xác định library instance và phạm vi state.
2. Đọc hợp đồng ownership/lifetime của API.
3. Liệt kê tài nguyên thư viện tạo hoặc đăng ký.
4. So sánh số tài nguyên trước và sau mỗi chu kỳ create/use/destroy.
5. Kiểm tra worker, callback và timer còn chạy sau shutdown không.
6. Kiểm tra mọi nhánh lỗi có cleanup tương ứng.
7. Kiểm tra nhiều thread có gọi init/use/shutdown đồng thời không.
8. Kiểm tra có nhiều bản thư viện hoặc allocator khác nhau trong process không.
9. Dùng profiler, leak detector, handle inspector hoặc loader diagnostics phù hợp nền tảng.

Một resource count không giảm ngay không luôn có nghĩa là leak: cache hoặc pool có thể giữ tài nguyên có chủ đích. Cần so sánh với policy và trạng thái sau shutdown.

## 24. Ví dụ thực tế

### Ví dụ A — Thư viện HTTP giữ connection pool

Caller tạo một HTTP client. Thư viện mở socket, lưu connection pool và có thể chạy worker quản lý keep-alive. Nhiều request tiếp theo tái sử dụng connection.

Khi ứng dụng dừng, cần gọi shutdown/close client để ngừng request mới, đóng connection và dừng worker. Chỉ bỏ reference tới client chưa chắc đóng ngay socket nếu thư viện dùng cache hoặc shared state.

### Ví dụ B — Thư viện logging có global state

Một module đặt log level thành DEBUG. Nếu log level là global trong library instance, các module khác dùng cùng instance có thể cũng ghi DEBUG. Dùng logger/context riêng giúp cấu hình theo thành phần và tránh ảnh hưởng chéo.

### Ví dụ C — Callback dùng user data

Caller đăng ký callback cùng pointer tới object. Khi callback được queue bất đồng bộ, caller destroy object trước khi callback chạy. Callback đọc pointer đã hết lifetime và gây use-after-free.

Caller cần unregister rồi chờ callback hoàn tất, hoặc chuyển ownership/giữ reference tới khi không còn callback pending.

### Ví dụ D — Hai bản sao thư viện trong plugin

Executable static-link phiên bản A của một thư viện; plugin lại đóng gói phiên bản B. Mỗi bản có registry và allocator riêng. Host tạo object bằng bản A nhưng plugin giải phóng bằng bản B, gây lỗi.

Giải pháp là thống nhất nơi cấp phát/giải phóng, dùng opaque handle với destroy function tương ứng hoặc chia sẻ một runtime/library instance theo thiết kế.

### Ví dụ E — Worker thread còn sống sau shutdown

Thư viện tạo worker chờ trên queue. Hàm shutdown chỉ giải phóng queue mà không gửi stop signal hoặc join worker. Worker thức dậy và truy cập queue đã giải phóng.

Shutdown cần đánh dấu stopping, wake worker, chờ worker kết thúc rồi mới giải phóng queue và state.

## 25. Nguyên tắc thực hành

1. **Xác định phạm vi global:** process, library instance, context hay thread.
2. **Ưu tiên state theo context:** tránh global mutable state nếu nhiều caller cần cấu hình độc lập.
3. **Công bố ownership:** nói rõ ai tạo, ai giữ, ai đóng/free và thời điểm hết lifetime.
4. **Thiết kế init có đồng bộ:** bảo đảm one-time initialization và rollback khi init thất bại.
5. **Thiết kế shutdown có thứ tự:** ngừng nhận việc, cancel/drain, chờ worker/callback rồi mới giải phóng.
6. **Nêu rõ thread safety và reentrancy:** không để caller phải đoán.
7. **Quản lý callback lifetime:** unregister không mặc nhiên có nghĩa callback đã dừng.
8. **Kiểm soát cache và pool:** có giới hạn, eviction, release và metric.
9. **Không trộn allocator:** giải phóng bằng thành phần hoặc allocator đúng hợp đồng.
10. **Kiểm tra nhiều library instance:** đặc biệt khi static link, plugin hoặc nhiều phiên bản dependency.
11. **Không unload sớm:** bảo đảm không còn thread, function pointer, callback hoặc object dùng code/data của module.
12. **Không dựa vào process exit làm cleanup:** xử lý transaction, flush, remote session và thiết bị theo hợp đồng.
13. **Xem xét fork-safety:** chỉ dùng thư viện sau fork theo tài liệu nền tảng.
14. **Đo tài nguyên thực tế:** handle, thread, pool, cache, callback và thời gian shutdown.

## 26. Bài tập tự kiểm tra

**Câu 1.** Global state của một shared library có nhất thiết được chia sẻ giữa mọi process không?

**Gợi ý trả lời:** Không. Mỗi process thường có address space riêng; dữ liệu global của library được tạo riêng trong từng process/instance, dù code có thể được chia sẻ vật lý.

**Câu 2.** Vì sao singleton trong thư viện chưa chắc là singleton của toàn process?

**Gợi ý trả lời:** Thư viện có thể được static-link thành nhiều bản hoặc được nạp trong nhiều namespace/instance, mỗi bản giữ global state riêng.

**Câu 3.** Một hàm nhận pointer buffer nhưng không mô tả lifetime có vấn đề gì?

**Gợi ý trả lời:** Caller không biết thư viện copy, mượn hay giữ buffer bất đồng bộ; có thể giải phóng hoặc sửa buffer quá sớm.

**Câu 4.** Vì sao lazy initialization cần thread-safe?

**Gợi ý trả lời:** Nhiều thread có thể cùng thấy state chưa khởi tạo và cùng tạo tài nguyên, gây trùng hoặc ghi đè.

**Câu 5.** Thread-safe có đồng nghĩa reentrant không?

**Gợi ý trả lời:** Không. Thread-safe nói về truy cập đồng thời giữa thread; reentrant nói về khả năng gọi lồng lại khi một lời gọi trước chưa hoàn tất.

**Câu 6.** Vì sao unregister callback chưa chắc cho phép giải phóng user data ngay?

**Gợi ý trả lời:** Callback có thể đã pending hoặc đang chạy; cần biết unregister có chờ completion hay phải dùng barrier/join.

**Câu 7.** Vì sao không nên giải phóng object do một allocator khác tạo?

**Gợi ý trả lời:** Hai phía có thể dùng heap hoặc metadata allocator khác nhau; cần hàm destroy tương ứng hoặc ownership contract rõ.

**Câu 8.** Trước khi unload một plugin cần bảo đảm điều gì?

**Gợi ý trả lời:** Không còn lời gọi, worker, callback, function pointer hoặc object nào sử dụng code/data của module; tài nguyên phải được dừng và giải phóng theo thứ tự.

**Câu 9.** Process exit có thay thế shutdown tường minh của thư viện không?

**Gợi ý trả lời:** Không. OS có thể thu hồi nhiều tài nguyên process-local, nhưng transaction, dữ liệu chưa flush, thiết bị và dịch vụ từ xa có thể cần cleanup hoặc xác định trạng thái riêng.

## 27. Ghi nhớ

Thư viện có thể giữ **global state** và tài nguyên lâu hơn một lần gọi API: cache, registry, connection pool, socket, worker thread, timer, callback, buffer hoặc session bên ngoài. “Global” luôn có một phạm vi cụ thể như process, library instance, context hoặc thread; nhiều bản sao của cùng thư viện có thể giữ nhiều bộ state riêng.

Thiết kế tốt phải làm rõ **ownership, lifetime, thread safety, reentrancy, initialization và shutdown**. Khi dừng thư viện, hãy ngừng nhận công việc mới, hủy hoặc drain callback/I/O, chờ worker hoàn tất rồi mới giải phóng state và unload module. **Không giải phóng tài nguyên chỉ vì caller đã bỏ reference hoặc một hàm đã trả về; phải xác nhận mọi bên sử dụng đã kết thúc theo đúng hợp đồng.**
