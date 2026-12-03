# Tính an toàn khi được gọi từ nhiều luồng hoặc gọi lồng nhau

Một thư viện có thể hoạt động đúng khi một luồng gọi từng hàm theo thứ tự, nhưng gặp lỗi khi nhiều luồng gọi đồng thời hoặc khi một lời gọi kích hoạt callback quay lại chính thư viện trước khi lời gọi ban đầu kết thúc. Nguyên nhân thường không nằm ở một dòng code riêng lẻ mà ở trạng thái dùng chung: biến toàn cục, cache, buffer tĩnh, object được chia sẻ, bộ đếm tham chiếu, khóa nội bộ hoặc phụ thuộc bên thứ ba.

Khi tích hợp thư viện vào runtime của chương trình và phần mềm nói chung, cần hiểu ít nhất ba thuộc tính:

- **Thread safety:** nhiều luồng có thể gọi API đồng thời theo hợp đồng mà không làm hỏng trạng thái nội bộ.
- **Reentrancy:** một thao tác có thể được gọi lại trước khi lần gọi trước hoàn tất mà vẫn giữ đúng trạng thái và kết quả.
- **Instance safety:** cùng một object/handle có thể được nhiều luồng sử dụng đồng thời hay chỉ từng instance riêng biệt mới an toàn.

Các thuộc tính này không đồng nghĩa. Một thư viện có thể an toàn khi nhiều luồng dùng các instance riêng nhưng không an toàn khi cùng chia sẻ một instance. Một API có thể thread-safe nhờ mutex nhưng không reentrant nếu callback quay lại trong lúc mutex vẫn đang giữ.

Bài học thuộc chương **Thư viện và phụ thuộc** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho thư viện native, managed runtime, plugin, SDK, driver interface, database client, codec và các thành phần được nhiều luồng hoặc callback sử dụng.

## 1. Vì sao an toàn đồng thời là thuộc tính của hợp đồng API?

Caller thường chỉ nhìn thấy hàm công khai:

~~~
result = library_process(input)
~~~

Nhưng bên trong thư viện, hàm có thể:

- Cập nhật cache hoặc bộ đếm toàn cục.
- Dùng buffer tĩnh để tạo kết quả tạm.
- Lấy mutex bảo vệ cấu trúc nội bộ.
- Truy cập object state được chia sẻ giữa nhiều handle.
- Gọi callback do caller cung cấp.
- Gọi tiếp một thư viện phụ thuộc khác.
- Ghi trạng thái lỗi vào một vùng dùng chung.

Nếu hai luồng cùng gọi, các thao tác nội bộ có thể xen kẽ. Nếu callback gọi ngược vào thư viện, lần gọi thứ hai có thể xảy ra ngay trong khi lần đầu chưa giải phóng lock hoặc chưa hoàn tất cập nhật state.

Vì vậy, không thể kết luận thư viện an toàn chỉ từ việc một lời gọi đơn lẻ chạy đúng. Cần biết caller được phép gọi đồng thời ở phạm vi nào và điều gì được bảo vệ.

## 2. Thread safety là gì?

Một API hoặc thư viện **thread-safe** khi các lời gọi đồng thời từ nhiều thread tuân theo hợp đồng và không gây data race hoặc làm hỏng invariant nội bộ của thư viện.

Thread safety có thể được cung cấp theo nhiều mức:

- Các hàm độc lập không dùng trạng thái mutable chung.
- Thư viện dùng lock nội bộ để bảo vệ trạng thái.
- Mỗi thread có trạng thái riêng.
- Mỗi instance có lock và state riêng.
- Caller phải đồng bộ khi chia sẻ một số object hoặc buffer.

Nhãn thread-safe ở cấp thư viện không nhất thiết có nghĩa mọi object, mọi chuỗi thao tác và mọi callback đều có thể dùng đồng thời. Phạm vi bảo đảm phải được mô tả rõ.

### 2.1. Các mức hợp đồng thường gặp

| Mức | Ý nghĩa | Trách nhiệm của caller |
| --- | --- | --- |
| Not thread-safe | Không bảo đảm gọi đồng thời | Chỉ dùng một thread hoặc tự tuần tự hóa toàn bộ truy cập |
| Thread-compatible | Có thể dùng đa luồng nếu caller cung cấp đồng bộ ngoài | Dùng cùng mutex hoặc cơ chế điều phối cho vùng chia sẻ |
| Thread-safe API | Các lời gọi được hỗ trợ có thể chạy đồng thời | Tuân thủ giới hạn theo object, callback và lifetime |
| Per-instance thread-safe | Nhiều thread có thể dùng cùng instance theo hợp đồng | Vẫn phải bảo vệ dữ liệu caller và các API có giới hạn riêng |
| Separate-instance safe | Các instance riêng có thể được dùng song song | Không chia sẻ object/buffer không an toàn giữa instance |

Tên gọi và mức bảo đảm có thể khác giữa tài liệu của từng thư viện. Hãy tìm mô tả cụ thể về function, handle, object và callback thay vì chỉ tìm một nhãn chung.

## 3. Reentrancy là gì?

Một thao tác **reentrant** có thể được gọi lại trước khi lần gọi trước hoàn tất mà không làm hỏng trạng thái hoặc trộn dữ liệu giữa các lần gọi.

Reentrancy có thể xuất hiện trong các tình huống:

- Hàm gọi callback do caller cung cấp; callback gọi ngược vào thư viện.
- Một handler xử lý event tạo ra event khác và gọi lại cùng API.
- Hàm đệ quy gọi lại chính nó.
- Signal hoặc notification ngắt một đoạn code rồi gọi lại thành phần liên quan.
- Một lời gọi đồng bộ kích hoạt hook/plugin mà hook lại gọi API ban đầu.

Reentrancy không chỉ là nhiều thread cùng chạy. Nó có thể xảy ra trên một thread duy nhất nếu lần gọi thứ hai xuất hiện trước khi lần gọi đầu kết thúc.

### 3.1. Thread-safe không tự động reentrant

Giả sử API lấy mutex nội bộ:

~~~
function process():
    lock(internal_mutex)
    update_internal_state()
    invoke_user_callback()
    unlock(internal_mutex)
~~~

Nếu callback gọi lại process, lần gọi lồng nhau sẽ chờ internal_mutex đang được lần gọi ngoài giữ. Vì callback đang chạy trên cùng thread và lần gọi ngoài chỉ unlock sau khi callback trả về, chương trình deadlock.

Mutex giúp nhiều thread không cùng sửa state tại một thời điểm, nhưng không tự giải quyết callback reentrancy.

### 3.2. Reentrant không nhất thiết thread-safe

Một hàm có thể dùng toàn bộ biến cục bộ và không giữ state giữa các lần gọi, nên có thể reentrant. Nhưng nếu caller truyền cùng một buffer hoặc object mutable cho hai thread, dữ liệu vẫn có thể bị race.

Reentrancy của hàm không bảo vệ tài nguyên mà caller chia sẻ bên ngoài hàm.

## 4. Phân biệt thread safety, reentrancy và signal safety

Ba khái niệm có liên quan nhưng giải quyết các ngữ cảnh khác nhau:

| Thuộc tính | Vấn đề được giải quyết | Điều không thể suy ra |
| --- | --- | --- |
| Thread-safe | Nhiều thread gọi theo hợp đồng | Không bảo đảm callback lồng nhau luôn an toàn |
| Reentrant | Lời gọi mới xuất hiện trước khi lời gọi cũ kết thúc | Không tự bảo vệ object dùng chung giữa nhiều thread |
| Async-signal-safe | Có thể được gọi từ signal handler theo bảo đảm nền tảng | Không phải mọi hàm thread-safe/reentrant đều signal-safe |

Một API thread-safe có thể dùng mutex và vì vậy không async-signal-safe. Một API reentrant cũng có thể không phù hợp với signal handler nếu nó cấp phát hoặc gọi runtime không được bảo đảm trong ngữ cảnh đó.

## 5. Trạng thái dùng chung ẩn trong thư viện

Nguồn race không chỉ là biến toàn cục được khai báo rõ ràng. Các trạng thái sau cũng có thể được chia sẻ:

- Static buffer dùng làm kết quả tạm.
- Cache lazy initialization.
- Singleton hoặc registry toàn cục.
- Bộ đếm, statistics và random generator.
- Locale, timezone hoặc cấu hình process-wide.
- Danh sách plugin và callback registry.
- Pool connection, pool object hoặc allocator.
- Last-error buffer dùng chung.
- Global logger và telemetry queue.
- Trạng thái của dependency bên thứ ba.

### 5.1. Static buffer gây ghi đè kết quả

Ví dụ một hàm trả pointer tới buffer nội bộ:

~~~
function get_description():
    static_buffer = format_current_state()
    return pointer_to(static_buffer)
~~~

Hai thread gọi cùng lúc có thể ghi đè buffer của nhau. Caller A nhận pointer, nhưng trước khi A đọc xong, caller B gọi hàm và thay nội dung.

Ngay cả khi hàm dùng lock trong lúc tạo chuỗi, lock có thể được nhả trước khi caller sử dụng pointer. Vì vậy phải đọc hợp đồng về lifetime: kết quả có bị thay thế ở lần gọi tiếp theo không, và caller có cần copy ngay không?

### 5.2. Lazy initialization

Một cache hoặc singleton được tạo ở lần gọi đầu tiên:

~~~
if global_cache is not initialized:
    global_cache = create_cache()
~~~

Hai thread có thể cùng thấy trạng thái chưa khởi tạo và cùng tạo object, ghi đè pointer hoặc giải phóng nhầm tài nguyên. Initialization cần cơ chế once/lock/atomic được thiết kế đúng cho nền tảng.

Không nên giả định rằng một biến boolean đã đủ để đồng bộ việc khởi tạo nhiều field liên quan.

### 5.3. Thread-local state cũng có giới hạn

Thread-local storage tách trạng thái theo thread và có thể giải quyết một số xung đột như error buffer hoặc scratch buffer. Nhưng nó không tự bảo vệ:

- Object được chia sẻ giữa nhiều thread.
- Buffer được chuyển sang worker khác.
- Callback chạy trên thread khác.
- Pointer thread-local bị giữ sau khi thread kết thúc.
- Trạng thái process-wide hoặc dependency dùng chung.

Nếu API trả pointer tới thread-local buffer, caller cần biết pointer hợp lệ tới khi nào và có được chuyển sang thread khác hay không.

## 6. An toàn ở cấp thư viện và cấp instance

Một thư viện có thể an toàn khi nhiều thread dùng các instance riêng nhưng không cho phép nhiều thread đồng thời dùng cùng một instance.

Ví dụ:

~~~
codec_a = create_codec()
codec_b = create_codec()

Thread 1: codec_process(codec_a, input_a)
Thread 2: codec_process(codec_b, input_b)
~~~

Hai lời gọi có thể an toàn nếu mỗi instance sở hữu state độc lập và thư viện hỗ trợ nhiều instance.

Nhưng:

~~~
shared_codec = create_codec()

Thread 1: codec_process(shared_codec, input_a)
Thread 2: codec_process(shared_codec, input_b)
~~~

có thể không an toàn nếu instance chứa scratch buffer hoặc state mutable không có khóa nội bộ.

### 6.1. Đọc hợp đồng cho từng object

Tài liệu API cần trả lời:

- Có thể gọi đồng thời trên hai instance khác nhau không?
- Có thể gọi đồng thời trên cùng instance không?
- Một hàm getter có thể chạy trong khi setter đang chạy không?
- Có thể destroy instance trong khi thread khác đang dùng không?
- Callback có thể chạy đồng thời trên nhiều thread không?
- Một instance có thread affinity không?

Không nên suy ra mức bảo đảm của một hàm từ mức bảo đảm của hàm khác trong cùng thư viện.

## 7. Dữ liệu đầu vào, đầu ra và buffer dùng chung

Ngay cả khi thư viện thread-safe, caller có thể tạo race bằng cách truyền cùng buffer mutable cho nhiều lời gọi.

Ví dụ:

~~~
shared_buffer = allocate_buffer()

Thread A: library_transform(shared_buffer)
Thread B: overwrite(shared_buffer)
~~~

Nếu thư viện đang đọc buffer trong khi thread B ghi, kết quả phụ thuộc thứ tự truy cập. Đây là trách nhiệm đồng bộ của caller trừ khi API cam kết copy input trước khi trả về.

### 7.1. Input borrowed hay copied?

API cần nói rõ:

- Thư viện chỉ đọc input trong thời gian gọi?
- Thư viện giữ pointer sau khi trả về?
- Thư viện copy input ngay khi submit?
- Caller có thể sửa hoặc giải phóng input sau khi submit không?

Với async API, pointer có thể được giữ tới completion. Caller phải duy trì lifetime và tránh sửa dữ liệu khi consumer đang đọc.

### 7.2. Output buffer

Nếu caller cung cấp output buffer, cần thống nhất:

- Một thread sở hữu buffer trong lúc gọi.
- Hai lời gọi có thể ghi vào cùng buffer không?
- Có thể đọc output trước khi completion không?
- Nếu lỗi giữa chừng, output có thể chứa dữ liệu một phần không?
- Ai chịu trách nhiệm reset hoặc giải phóng buffer?

## 8. Callback và gọi lồng nhau

Callback là ranh giới dễ tạo reentrancy vì thư viện trao quyền điều khiển cho code bên ngoài trong khi operation nội bộ có thể chưa kết thúc.

Ví dụ:

~~~
library_start():
    lock(state_lock)
    state = RUNNING
    callback_started()
    state = READY
    unlock(state_lock)
~~~

Nếu callback_started gọi library_stop hoặc library_start lần nữa, API có thể gặp deadlock hoặc state transition không hợp lệ.

### 8.1. Tránh gọi callback khi đang giữ lock nội bộ

Một thiết kế thường an toàn hơn:

1. Lấy lock.
2. Cập nhật state và tạo bản snapshot cần thiết.
3. Ghi nhận callback cần gọi.
4. Nhả lock.
5. Gọi callback bên ngoài lock.
6. Sau callback, lấy lock lại nếu cần và xác minh state/version trước khi tiếp tục.

Việc nhả lock trước callback giảm nguy cơ deadlock và lock inversion. Tuy nhiên, state có thể thay đổi trong lúc callback chạy; cần version, state machine hoặc ownership để kiểm tra lại.

### 8.2. Callback có thể chạy đồng bộ hoặc bất đồng bộ

API phải mô tả callback được gọi:

- Ngay trong lời gọi đăng ký nếu operation hoàn tất tức thì.
- Sau khi hàm đăng ký trả về.
- Trên event loop thread.
- Trên worker pool.
- Trên một thread do thư viện quản lý.

Caller không nên giả định callback luôn chạy sau khi API trả về hoặc luôn chạy trên cùng thread.

### 8.3. Không giữ lock của caller khi gọi thư viện tùy tiện

Nếu caller giữ mutex riêng rồi gọi thư viện; thư viện gọi callback; callback cố lấy lại mutex của caller, chương trình có thể deadlock. Tương tự, hai thư viện có thể gọi callback qua lại và tạo lock cycle.

Hợp đồng nên nói rõ callback chạy trong lock context nào và có thể gọi lại API nào.

## 9. Lock ordering và deadlock giữa nhiều thư viện

Deadlock có thể hình thành giữa lock của ứng dụng và lock nội bộ của thư viện:

~~~
Thread A:
    giữ AppLock
    gọi LibraryFunction
    chờ LibraryLock

Thread B:
    giữ LibraryLock
    callback vào ứng dụng
    chờ AppLock
~~~

Hai thread chờ nhau và không thể tiến triển.

Biện pháp:

- Quy định thứ tự lấy lock nhất quán.
- Không gọi callback bên ngoài khi đang giữ lock nội bộ nếu có thể.
- Tránh gọi thư viện khác trong critical section dài.
- Dùng try-lock/timeout khi phù hợp, nhưng vẫn cần quy tắc phục hồi.
- Giữ lock scope ngắn.
- Ghi nhận lock owner và wait duration để chẩn đoán.

### 9.1. Recursive mutex không phải giải pháp tổng quát

Recursive mutex cho phép cùng thread lấy lại một mutex nhiều lần. Nó có thể xử lý một số trường hợp gọi lồng, nhưng không sửa được:

- Lock inversion giữa nhiều mutex.
- Callback thay đổi state theo thứ tự không hợp lệ.
- Deadlock giữa hai thread.
- Data race trên dữ liệu không được bảo vệ.
- Lifetime của object bị destroy trong callback.

Chỉ dùng recursive mutex khi semantics lồng nhau được thiết kế rõ và có kiểm chứng.

## 10. Thread affinity và executor

Một số thư viện yêu cầu mọi lời gọi trên cùng thread hoặc một executor cụ thể. Ví dụ:

- API giao diện đồ họa cần chạy trên UI thread.
- Một số API COM yêu cầu apartment/thread model cụ thể.
- Một event loop chỉ cho phép thao tác handle trên loop sở hữu.
- Một driver wrapper yêu cầu thread sở hữu context.

Thread affinity không phải lỗi của thư viện; đó là một phần hợp đồng. Nếu gọi từ thread khác, cần dispatch sang đúng executor hoặc thread owner.

### 10.1. Serial executor

Nếu thư viện không thread-safe, ứng dụng có thể gửi mọi lời gọi qua một queue và một worker chuyên dụng. Cách này tuần tự hóa quyền truy cập:

~~~
caller threads
    -> command queue
        -> one library worker
            -> library API
            -> result queue/callback
~~~

Serial executor giúp cô lập thư viện không an toàn khỏi các caller đồng thời. Đổi lại, throughput bị giới hạn bởi một luồng và queue cần backpressure.

### 10.2. Thread pool không bảo đảm thread affinity

Thread pool có thể chọn worker khác nhau cho mỗi task. Nếu thư viện yêu cầu cùng thread, chỉ đưa task vào một pool chung là chưa đủ; cần dedicated thread hoặc executor có affinity.

## 11. Initialization và shutdown đồng thời

Thư viện thường có bước initialize/shutdown cho global state, thread, cache, worker và tài nguyên hệ điều hành.

Các câu hỏi cần làm rõ:

- Initialize có thể được gọi đồng thời không?
- Có thể gọi initialize nhiều lần không?
- Có reference count hoặc trạng thái singleton không?
- API có thể được gọi trong lúc shutdown không?
- Shutdown có đợi callback/task đang chạy không?
- Sau shutdown có thể initialize lại không?

### 11.1. Khởi tạo một lần

Nếu nhiều thread cùng khởi tạo thư viện, cần một cơ chế once hoặc state machine có đồng bộ. Không để một thread thấy trạng thái “initialized” trước khi toàn bộ field và worker đã sẵn sàng.

### 11.2. Shutdown cần quiescence

Trước khi destroy global state hoặc instance:

1. Ngừng nhận lời gọi mới.
2. Đánh dấu trạng thái closing.
3. Hủy hoặc drain công việc đang chạy theo hợp đồng.
4. Chờ callback/operation không còn sử dụng object.
5. Giải phóng resource và lock.
6. Đánh dấu closed.

Nếu destroy trong khi thread khác vẫn dùng instance, có thể xảy ra use-after-free hoặc crash.

### 11.3. Không gọi shutdown từ callback nếu API không hỗ trợ

Callback có thể đang chạy bên trong operation mà shutdown cần đợi. Nếu callback gọi shutdown đồng bộ, nó có thể tự chờ chính mình kết thúc. Cần dùng yêu cầu shutdown bất đồng bộ hoặc chuyển sang owner thread.

## 12. Reference counting và lifetime đồng thời

Reference count giúp theo dõi số owner/consumer của object, nhưng chỉ an toàn khi cách cập nhật count được đồng bộ đúng.

Các lỗi thường gặp:

- Hai thread cùng decrement làm count sai.
- Một thread lấy pointer nhưng chưa retain trước khi thread khác release cuối.
- Callback giữ object sau khi owner đã destroy.
- Reference count an toàn nhưng field bên trong vẫn bị sửa đồng thời.
- Cycle khiến object không bao giờ được giải phóng.

Atomic reference count bảo vệ phép tăng/giảm count theo semantics của nó, nhưng không tự làm mọi thao tác trên object thread-safe. Việc lấy reference phải được phối hợp với cơ chế bảo đảm object chưa bị giải phóng.

## 13. Error state và kết quả của lời gọi đồng thời

Một thư viện có thể lưu lỗi theo:

- Thread-local error state.
- Error object được trả trực tiếp.
- Error buffer gắn với instance.
- Global last-error field.

Global last-error field có thể bị thread khác ghi đè trước khi caller đọc. Nếu API dùng thread-local state, caller vẫn phải đọc lỗi trên đúng thread và đúng thời điểm theo hợp đồng.

### 13.1. Ưu tiên kết quả lỗi gắn với operation

Một API rõ ràng thường trả status/result object hoặc cung cấp error object gắn với operation. Cách này giảm phụ thuộc vào một vùng “last error” dùng chung.

Nếu API dùng error buffer nội bộ, cần biết:

- Có bị lần gọi tiếp theo ghi đè không?
- Có gắn với thread hay instance?
- Caller có cần copy ngay không?
- Có thể giữ pointer sau khi hàm trả về không?

## 14. Phụ thuộc bên thứ ba và thread safety xuyên chuỗi

Một thư viện có thể dùng lock đúng ở code của nó nhưng gọi dependency không thread-safe. Khi đó lời gọi tổng thể vẫn không an toàn.

Cần xét toàn bộ call chain:

~~~
Application
    -> Library A
        -> Library B
            -> Global allocator / crypto provider / driver
~~~

Các rủi ro:

- Library B dùng global state không đồng bộ.
- Một phiên bản dependency có bug race đã được sửa ở phiên bản khác.
- Hai phiên bản của cùng dependency được nạp trong một process.
- Một plugin đăng ký callback có thread affinity khác.
- Shutdown Library A trong khi Library B còn callback đang chạy.

### 14.1. Thread safety là thuộc tính của tổ hợp đang chạy

Không đủ để kiểm tra riêng Library A. Cần biết version và cấu hình của dependency, runtime, allocator, plugin và hệ điều hành trong deployment thực tế.

Nếu dependency không thread-safe, có thể cần serialize các đường gọi liên quan hoặc dùng instance/context độc lập nếu tài liệu hỗ trợ.

## 15. Các cách bảo vệ khi thư viện không thread-safe

Nếu không thể thay thư viện, caller có thể tạo ranh giới đồng bộ:

### 15.1. External mutex

Mọi đường gọi tới thư viện được bảo vệ bằng cùng một mutex:

~~~
lock(library_mutex)
try:
    result = library_call(input)
finally:
    unlock(library_mutex)
~~~

Điều này chỉ hiệu quả nếu mọi caller đều tuân thủ cùng lock và callback không gây gọi lồng deadlock. Không giữ lock ngoài qua callback hoặc code không kiểm soát nếu có thể.

### 15.2. Dedicated worker/actor

Mọi command được gửi tới một worker duy nhất. Worker sở hữu library instance và thực hiện lời gọi tuần tự. Caller nhận kết quả qua future hoặc response queue.

Ưu điểm là một nơi duy nhất quản lý state/lifetime. Đánh đổi là queueing delay, throughput và cần chính sách backpressure.

### 15.3. Một instance cho mỗi worker

Nếu thư viện hỗ trợ instance độc lập, mỗi worker có thể sở hữu một instance riêng. Cách này tăng khả năng song song nhưng tốn memory/resource và vẫn cần kiểm tra global state dùng chung giữa các instance.

### 15.4. Immutable snapshot

Nếu dữ liệu cấu hình có thể được tạo bất biến rồi chia sẻ chỉ đọc, nhiều thread có thể truy cập mà không cần lock ghi. Khi cập nhật, tạo snapshot mới rồi công bố theo cơ chế đồng bộ phù hợp.

## 16. Ví dụ: thư viện xử lý ảnh dùng nhiều worker

Một service nhận ảnh và dùng thư viện native để giải mã, resize và encode.

### 16.1. Rủi ro

- Decoder dùng scratch buffer toàn cục.
- Một codec instance giữ state theo từng frame.
- Callback báo tiến độ chạy trong khi codec mutex đang giữ.
- Output pointer chỉ hợp lệ tới lần gọi tiếp theo.
- Thư viện giữ pointer input cho tác vụ async.
- Dependency SIMD hoặc color-management dùng global cache.

### 16.2. Thiết kế kiểm soát

1. Xác minh thư viện hỗ trợ nhiều instance hay cùng instance.
2. Tạo một codec instance cho mỗi worker nếu hợp đồng cho phép.
3. Giữ input/output buffer tới khi operation hoàn tất.
4. Không gọi API lồng từ callback nếu chưa được tài liệu bảo đảm.
5. Chuyển callback progress sang queue nếu cần gọi lại ứng dụng.
6. Dùng một mutex hoặc dedicated worker nếu thư viện chỉ hỗ trợ truy cập tuần tự.
7. Chờ mọi operation và callback kết thúc trước khi destroy instance.

```mermaid
flowchart TD
    A["Request queue"] --> B["Worker scheduler"]
    B --> C["Worker 1 + Codec instance 1"]
    B --> D["Worker 2 + Codec instance 2"]
    B --> E["Worker N + Codec instance N"]
    C --> F["Result / callback queue"]
    D --> F
    E --> F
    F --> G["Application response handler"]
    G --> H["Release buffers and instances after completion"]
```

Nếu codec chỉ an toàn khi một instance được gọi tuần tự, thay vì chia sẻ instance cho mọi worker, có thể dùng dedicated codec worker hoặc lock bao quanh toàn bộ operation. Chọn phương án theo hợp đồng và số liệu throughput.

## 17. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Concurrent calls | Số lời gọi thư viện đang chạy đồng thời |
| Per-instance concurrency | Số thread đang dùng cùng một instance |
| Lock wait/hold duration | Thời gian chờ và giữ lock |
| Callback reentry count | Số lần callback gọi ngược vào API |
| Deadlock/watchdog events | Số lần phát hiện không tiến triển |
| Queue depth | Số command chờ serial worker |
| Worker utilization | Mức sử dụng worker khi gọi thư viện |
| Init/shutdown duration | Thời gian khởi tạo và đóng thư viện |
| Outstanding operations | Số operation/callback chưa terminal |
| Buffer lifetime violations | Use-after-free, reuse sớm hoặc leak |
| Error by thread/instance | Phân bố lỗi theo thread và instance |
| Dependency version/configuration | Phiên bản và cấu hình dependency thực tế |

### 17.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Kết quả bị trộn giữa hai request | Static/shared buffer hoặc instance state không được bảo vệ | Kiểm tra ownership và per-instance contract |
| Crash chỉ khi tăng worker | Data race hoặc dependency không thread-safe | Stress test, race detector và dependency version |
| Deadlock khi callback gọi API | Callback chạy khi internal lock còn giữ | Kiểm tra callback lock context và reentrancy |
| Lỗi xuất hiện trên thread khác | Thread affinity hoặc callback dispatch không như giả định | Ghi thread ID và executor |
| Output pointer đổi nội dung | Buffer nội bộ bị lần gọi sau ghi đè | Kiểm tra output lifetime và copy requirement |
| Crash khi shutdown | Destroy khi operation/callback còn chạy | Outstanding operation count và quiescence |
| Last error không khớp lời gọi | Global error state bị thread khác ghi đè | Kiểm tra error storage scope |
| Worker queue tăng liên tục | Thư viện bị serialize hoặc dependency chậm | Queue depth, lock wait và throughput |
| Memory tăng sau mỗi request | Reference/retain không được release hoặc callback giữ object | Theo dõi ownership và outstanding references |

### 17.2. Quy trình điều tra

1. Xác định version thư viện và toàn bộ dependency liên quan.
2. Đọc hợp đồng thread safety ở cấp hàm, instance, callback và lifecycle.
3. Ghi thread ID, instance ID và operation ID cho từng lời gọi.
4. Kiểm tra global/static state, cache, buffer và error storage.
5. Tái hiện bằng nhiều thread và cùng một instance; so sánh với instance riêng.
6. Kiểm tra callback có gọi lồng hoặc chạy đồng bộ không.
7. Ghi lock order, lock wait và thời gian giữ lock.
8. Kiểm tra init/shutdown và object lifetime khi còn operation.
9. Dùng race detector hoặc công cụ kiểm tra phù hợp nếu có.
10. Đo throughput khi dùng external lock, serial worker và per-worker instance.

## 18. Các nguyên tắc thiết kế an toàn

- **Đọc đúng phạm vi bảo đảm:** phân biệt thread-safe toàn thư viện, từng hàm và từng instance.
- **Không suy ra reentrancy từ thread safety:** callback hoặc hook có thể gọi lồng trong lúc state chưa hoàn tất.
- **Kiểm kê shared state:** bao gồm cache, static buffer, singleton, allocator và dependency.
- **Nêu rõ buffer contract:** borrowed, copied, retained hay transferred; lifetime tới đâu.
- **Tránh callback khi giữ lock:** cập nhật state, nhả lock rồi gọi callback nếu thiết kế cho phép.
- **Quy định lock ordering:** tránh lock inversion giữa caller và thư viện.
- **Tôn trọng thread affinity:** dispatch tới đúng executor/thread nếu API yêu cầu.
- **Quản lý init/shutdown:** không destroy khi còn lời gọi hoặc callback đang chạy.
- **Bảo vệ object lifetime:** atomic reference count không thay thế ownership protocol.
- **Xử lý lỗi theo operation:** tránh global last-error buffer dùng chung.
- **Xét cả dependency:** thread safety của call chain phụ thuộc toàn bộ thành phần.
- **Dùng serialization có chủ đích:** external mutex, serial worker hoặc per-worker instance theo hợp đồng và số liệu.

## 19. Những nhầm lẫn thường gặp

**“Thư viện thread-safe nghĩa là mọi object đều dùng chung được.”** Không đúng. Có thể chỉ các instance riêng được dùng song song; cùng một instance cần đồng bộ riêng.

**“Thread-safe nghĩa là reentrant.”** Không đúng. Mutex nội bộ có thể bảo vệ thread nhưng deadlock khi callback gọi lại API trước khi lần gọi đầu nhả lock.

**“Reentrant nghĩa là không cần synchronization.”** Không đúng. Dữ liệu caller chia sẻ giữa nhiều thread vẫn có thể bị race.

**“Hàm chỉ đọc thì luôn thread-safe.”** Không nhất thiết. Hàm có thể cập nhật cache, lazy initialization hoặc last-access state.

**“Dùng thread-local là đã loại bỏ mọi trạng thái dùng chung.”** Không đúng. Object, buffer, callback và dependency vẫn có thể được chia sẻ.

**“Recursive mutex giải quyết mọi callback reentrancy.”** Không đúng. Nó không sửa lock inversion, state transition sai hoặc lifetime lỗi.

**“Có thể destroy instance ngay khi ngừng nhận request mới.”** Không đúng nếu operation/callback đang chạy vẫn tham chiếu instance.

**“Atomic reference count làm object thread-safe.”** Không đúng. Nó chỉ bảo vệ count theo semantics, không tự đồng bộ field bên trong hoặc bảo đảm việc retain trước release cuối.

**“Chỉ cần kiểm tra thư viện chính, không cần dependency.”** Không đúng. Một dependency không an toàn có thể làm toàn call chain không an toàn.

## 20. Tự kiểm tra

**Câu 1.** Thread safety và reentrancy khác nhau thế nào?

**Trả lời:** Thread safety xử lý nhiều thread gọi đồng thời theo hợp đồng. Reentrancy xử lý lời gọi mới xuất hiện trước khi lần gọi trước hoàn tất, kể cả trên cùng thread.

**Câu 2.** Một thư viện thread-safe nhưng dùng mutex quanh callback có thể gặp vấn đề gì?

**Trả lời:** Callback gọi lồng lại thư viện có thể chờ mutex mà lời gọi ngoài chỉ nhả sau khi callback trả về, tạo deadlock.

**Câu 3.** Nhiều instance riêng có thể an toàn trong khi cùng instance không an toàn không?

**Trả lời:** Có. State có thể nằm trong từng instance; thư viện chỉ hỗ trợ song song khi mỗi worker sở hữu instance riêng.

**Câu 4.** Vì sao hàm getter có thể không thread-safe dù không sửa dữ liệu nghiệp vụ?

**Trả lời:** Nó có thể dùng static scratch buffer, cập nhật cache, lazy initialization hoặc global last-error state.

**Câu 5.** Khi thư viện không thread-safe, dedicated worker giúp gì?

**Trả lời:** Nó tuần tự hóa mọi lời gọi qua một owner thread, giúp thư viện chỉ được truy cập theo một luồng điều khiển; đổi lại cần queue và backpressure.

**Câu 6.** Vì sao shutdown phải chờ callback và operation đang chạy?

**Trả lời:** Chúng có thể còn tham chiếu instance, buffer hoặc global state. Destroy sớm có thể gây use-after-free hoặc crash.

**Câu 7.** Thread-local error buffer có thể được giữ và đọc từ thread khác không?

**Trả lời:** Không nên giả định. Pointer có thể chỉ hợp lệ trong thread và lifetime được API quy định; cần copy lỗi sang vùng do caller sở hữu nếu muốn chuyển thread.

**Câu 8.** Nếu thư viện thread-safe nhưng dependency của nó không thread-safe, kết quả là gì?

**Trả lời:** Toàn bộ call chain vẫn có thể không an toàn. Cần nâng cấp, cô lập hoặc serialize đường gọi tới dependency theo hợp đồng.

**Ghi nhớ:** Khi dùng thư viện đồng thời, hãy xác định thread safety ở cấp hàm, instance, callback và lifecycle; đồng thời đánh giá reentrancy riêng. Trạng thái dùng chung có thể ẩn trong static buffer, cache, singleton, error state hoặc dependency. Callback gọi ngược khi lock còn giữ có thể deadlock; shutdown trước khi operation kết thúc có thể làm hỏng lifetime. Nếu thư viện không hỗ trợ concurrency, có thể serialize qua mutex/worker chuyên dụng hoặc dùng instance riêng nếu được bảo đảm. Mọi quyết định phải dựa trên hợp đồng ABI/API và toàn bộ dependency trong runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
