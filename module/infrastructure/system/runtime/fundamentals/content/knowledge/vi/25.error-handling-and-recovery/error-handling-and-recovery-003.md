# Phát hiện lỗi tại nơi phát sinh và truyền lỗi qua các lớp

## 1. Vì sao cần phát hiện lỗi sát nơi phát sinh?

Khi một thao tác thất bại, thành phần trực tiếp thực hiện thường là nơi biết rõ nhất điều gì đã xảy ra: tệp không tồn tại, socket bị reset, buffer không đủ, quyền truy cập bị từ chối, dữ liệu sai định dạng hoặc thiết bị không phản hồi. Nếu thông tin này bị bỏ qua hoặc chỉ được chuyển lên dưới dạng một thông báo chung như «thao tác thất bại», các lớp phía trên sẽ khó quyết định nên thử lại, dùng phương án dự phòng, yêu cầu người dùng sửa đầu vào hay dừng công việc.

Ngược lại, lớp thấp thường không hiểu ý nghĩa nghiệp vụ của thao tác. Một lỗi database timeout có thể có nghĩa là request cần retry, cần trả trạng thái tạm thời, hoặc kết quả giao dịch chưa xác định. Quyết định này cần ngữ cảnh của lớp gọi.

Bài học thuộc chương **Lỗi và phục hồi** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho hệ thống nhiều lớp, runtime native, máy ảo, thư viện, API, worker, process và dịch vụ phân tán.

**Ý chính:** phát hiện và mô tả lỗi càng gần nơi phát sinh càng tốt; truyền lỗi qua các ranh giới với nguyên nhân và ngữ cảnh cần thiết; chỉ xử lý hoặc chuyển loại lỗi tại lớp có đủ thông tin để đưa ra quyết định đúng.

## 2. Ba hoạt động khác nhau: phát hiện, truyền và xử lý

Ba hoạt động thường bị gộp thành một:

- **Phát hiện lỗi (detection):** nhận biết một thao tác không thể hoàn thành theo hợp đồng, một invariant bị vi phạm hoặc một điều kiện bất thường đã xảy ra.
- **Truyền lỗi (propagation):** chuyển thông tin lỗi tới thành phần chịu trách nhiệm tiếp theo mà không làm mất nguyên nhân quan trọng.
- **Xử lý lỗi (handling):** quyết định phục hồi, retry, fallback, rollback, từ chối yêu cầu, ghi nhận sự cố hoặc kết thúc công việc.

Một thành phần có thể phát hiện lỗi nhưng không có đủ ngữ cảnh để xử lý. Ví dụ, lớp đọc file biết hệ điều hành trả permission denied, nhưng chỉ lớp nghiệp vụ mới biết có thể dùng file mặc định hay phải từ chối yêu cầu.

### Nguyên tắc phân công

| Hoạt động | Nơi thường phù hợp |
| --- | --- |
| Phát hiện lỗi kỹ thuật | Thành phần trực tiếp thực hiện thao tác |
| Bổ sung ngữ cảnh | Các lớp trên đường truyền lỗi |
| Chuyển lỗi sang abstraction/domain phù hợp | Ranh giới giữa các lớp hoặc module |
| Quyết định retry/fallback/rollback | Lớp hiểu semantics và side effect |
| Trả lỗi ra ngoài | Boundary của API, UI, process hoặc protocol |

Không phải lỗi nào cũng cần đi tới tầng cao nhất. Nếu một lớp có thể phục hồi an toàn và hoàn tất hợp đồng của nó, nó có thể xử lý tại chỗ.

## 3. Lỗi cần được phát hiện tại điểm có bằng chứng

Nơi phát sinh thường có bằng chứng cụ thể:

- Kết quả trả về từ system call hoặc I/O API.
- Mã lỗi của driver, filesystem, database hoặc network stack.
- Kết quả kiểm tra định dạng hoặc checksum.
- Vi phạm invariant trong cấu trúc dữ liệu.
- Timeout của thao tác cụ thể.
- Hủy tác vụ hoặc mất tài nguyên.

Thành phần trực tiếp thực hiện nên kiểm tra kết quả theo đúng contract. Không nên giả định thao tác thành công chỉ vì không có exception, cũng không nên diễn giải một mã lỗi chung thành nguyên nhân cụ thể khi API không cung cấp bằng chứng đó.

### Ví dụ đọc file

~~~text
read_file(path):
    result = operating_system_read(path)

    if result indicates permission denied:
        return a permission error with path context

    if result indicates file not found:
        return a not-found error with path context

    if result indicates partial data:
        continue or return partial-result status according to API contract

    return data
~~~

Đây là pseudocode. Mục tiêu là phân biệt các kết quả theo contract của API, không gom mọi tình huống thành một lỗi chung.

## 4. Phân biệt lỗi kỹ thuật và lỗi nghiệp vụ

Một thao tác kỹ thuật thất bại có thể được chuyển thành một lỗi nghiệp vụ phù hợp với lớp gọi.

Ví dụ:

| Lỗi ở tầng thấp | Ý nghĩa có thể có ở tầng nghiệp vụ |
| --- | --- |
| File không tồn tại | Tài liệu chưa được tải lên hoặc cấu hình chưa được tạo |
| Permission denied | Người dùng không có quyền thực hiện thao tác |
| Database timeout | Dịch vụ tạm thời không thể xác nhận trạng thái |
| Unique constraint violation | Tài nguyên đã tồn tại hoặc request bị gửi trùng |
| Connection reset | Dependency không thể hoàn tất giao tiếp |
| Invalid byte sequence | Dữ liệu đầu vào không hợp lệ theo định dạng |

Lỗi nghiệp vụ không nên chỉ là đổi tên tùy tiện lỗi kỹ thuật. Lớp chuyển đổi cần hiểu thao tác đang thực hiện và xác định cách diễn giải phù hợp. Nếu không đủ thông tin, nên giữ nguyên nguyên nhân kỹ thuật và truyền lên để lớp cao hơn quyết định.

## 5. Truyền lỗi qua các lớp

Một hệ thống nhiều lớp thường có luồng gọi như sau:

~~~text
Presentation / API
        |
        v
Application service
        |
        v
Domain logic
        |
        v
Repository / infrastructure
        |
        v
Operating system / device / remote service
~~~

Nếu thao tác ở tầng dưới thất bại, thông tin lỗi có thể đi ngược qua các lớp. Mỗi lớp có thể:

1. Giữ nguyên lỗi nếu nó vẫn phù hợp với hợp đồng của lớp.
2. Bổ sung ngữ cảnh để xác định thao tác và đối tượng liên quan.
3. Chuyển lỗi kỹ thuật thành loại lỗi ở abstraction hiện tại, đồng thời giữ nguyên nguyên nhân.
4. Xử lý nếu có phương án phục hồi an toàn.
5. Truyền tiếp nếu không có đủ quyền hoặc ngữ cảnh để quyết định.

### Ví dụ

Một repository đọc bản ghi từ database và gặp lỗi timeout. Application service biết request này có thể được retry hay không. API boundary biết nên trả mã trạng thái nào và nội dung nào an toàn để hiển thị cho client.

Mỗi lớp đóng góp ngữ cảnh riêng; không lớp nào cần giả vờ biết mọi chi tiết của toàn hệ thống.

## 6. Giữ nguyên nguyên nhân gốc (error cause)

Khi chuyển một lỗi sang abstraction khác, cần giữ liên kết tới nguyên nhân ban đầu nếu cơ chế lỗi hỗ trợ.

Ví dụ:

~~~text
DatabaseTimeout
    caused by SocketReadTimeout
        caused by NetworkOperationTimeout
~~~

Lỗi ở tầng application có thể mang loại như ServiceUnavailable, nhưng cần giữ DatabaseTimeout hoặc lỗi I/O gốc làm cause để chẩn đoán.

### Vì sao cần cause chain?

- Giúp xác định nguyên nhân kỹ thuật ban đầu.
- Phân biệt lỗi do ứng dụng với lỗi dependency.
- Hỗ trợ log, tracing và phân tích sự cố.
- Tránh mất mã lỗi gốc khi chuyển abstraction.
- Cho phép công cụ hiển thị chuỗi lỗi thay vì chỉ thông báo cuối cùng.

Nếu runtime không hỗ trợ cause chain trực tiếp, có thể lưu nguyên nhân gốc trong trường context hoặc cấu trúc lỗi có kiểu.

## 7. Bổ sung ngữ cảnh khi truyền lỗi

Một lỗi có mã kỹ thuật nhưng thiếu ngữ cảnh thường khó điều tra. Các lớp trên có thể bổ sung:

- Tên thao tác: đọc cấu hình, tạo đơn hàng, gửi message.
- Tài nguyên liên quan: file, bảng dữ liệu, endpoint hoặc thiết bị.
- ID request/job/transaction.
- Tenant hoặc phạm vi nghiệp vụ nếu được phép ghi nhận.
- Giai đoạn xử lý và dependency.
- Thời hạn, số lần retry hoặc trạng thái cancellation.

Ví dụ:

~~~text
Low-level cause:
    connection reset

Context added by repository:
    operation = load_customer_profile
    dependency = customer_store

Context added by application service:
    operation = prepare_checkout
    request_id = ...
~~~

Chỉ thêm thông tin thực sự hữu ích. Không đưa mật khẩu, token, dữ liệu cá nhân hoặc nội dung nhạy cảm vào error message/log nếu không có cơ chế bảo vệ phù hợp.

## 8. Không làm mất lỗi khi chuyển đổi abstraction

Một lỗi có thể được chuyển từ kiểu kỹ thuật sang kiểu domain/application:

~~~text
catch low_level_error:
    raise service_unavailable
~~~

Ví dụ này chưa đầy đủ nếu nó bỏ mất cause. Cách tốt hơn về mặt khái niệm:

~~~text
catch low_level_error:
    raise service_unavailable(
        context = operation_context,
        cause = low_level_error
    )
~~~

Tên trường và cú pháp phụ thuộc runtime. Điều quan trọng là lỗi mới phải giữ nguyên quan hệ nguyên nhân và bổ sung ngữ cảnh, không che khuất bằng chứng gốc.

### Khi nào không nên chuyển loại?

- Lỗi đã thuộc đúng abstraction của caller.
- Caller cần phân biệt các mã lỗi cụ thể để xử lý.
- Việc chuyển loại làm mất thông tin quan trọng.
- Chưa đủ ngữ cảnh để xác định lỗi nghiệp vụ.

Chỉ chuyển loại khi nó làm hợp đồng của lớp rõ hơn.

## 9. Hợp đồng lỗi của một lớp

Một module hoặc API nên định nghĩa:

- Những loại lỗi nào có thể xuất hiện.
- Lỗi nào được trả trực tiếp, lỗi nào được truyền tiếp.
- Trường hợp nào có thể retry.
- Kết quả có thể ở trạng thái không xác định hay không.
- Tài nguyên nào được cleanup trước khi trả lỗi.
- Caller phải làm gì khi nhận từng loại lỗi.

Ví dụ hợp đồng repository:

| Loại kết quả | Ý nghĩa | Trách nhiệm caller |
| --- | --- | --- |
| Found | Tìm thấy bản ghi | Tiếp tục xử lý |
| NotFound | Không có bản ghi | Xử lý trường hợp thiếu dữ liệu |
| Unavailable | Dependency tạm thời không sẵn sàng | Quyết định retry/fallback |
| InvalidData | Dữ liệu lưu trữ không đáp ứng schema | Dừng hoặc chuyển luồng xử lý lỗi |
| Cancelled | Công việc bị hủy | Dừng tiếp tục và cleanup |

Hợp đồng nên phân biệt «không có dữ liệu» với «không thể đọc dữ liệu». Không tìm thấy bản ghi có thể là kết quả hợp lệ, trong khi database timeout là lỗi thực thi.

## 10. Lỗi là kết quả hay exception?

Runtime và thư viện có thể biểu diễn lỗi theo nhiều cách:

| Cơ chế | Cách truyền |
| --- | --- |
| **Error return/status code** | Hàm trả mã hoặc cấu trúc kết quả chứa success/error |
| **Exception** | Lỗi được ném và lan truyền theo call stack cho tới handler |
| **Result type** | Giá trị có nhánh success hoặc failure |
| **Callback error channel** | Callback nhận cả kết quả và lỗi hoặc có callback riêng cho lỗi |
| **Future/promise/task** | Lỗi được lưu trong đối tượng hoàn tất và được quan sát khi await/get |
| **Process exit status** | Process kết thúc với mã trạng thái; chi tiết có thể nằm trong log hoặc IPC |
| **Protocol error response** | Lỗi được mã hóa thành response/message qua ranh giới mạng |

Không có một cách biểu diễn duy nhất phù hợp cho mọi runtime. Cần dùng nhất quán trong từng API và bảo đảm caller có cách quan sát lỗi.

## 11. Khi nào nên dùng exception?

Exception thường phù hợp với lỗi làm gián đoạn luồng xử lý bình thường và cần được xử lý ở một ranh giới cao hơn. Ví dụ, thao tác đọc cấu hình bắt buộc thất bại và ứng dụng không thể tiếp tục khởi động.

Không nên dùng exception như luồng điều khiển thông thường cho mọi trường hợp có thể dự đoán, chẳng hạn «không tìm thấy» nếu đây là kết quả phổ biến mà API có thể biểu diễn rõ ràng bằng Result/NotFound.

### Nguyên tắc

- Dùng exception theo contract của runtime/thư viện.
- Không nuốt exception nếu không có phương án phục hồi.
- Không bắt quá rộng rồi tiếp tục với trạng thái chưa xác định.
- Giữ cause khi chuyển exception.
- Cleanup tài nguyên trong mọi đường thoát.

## 12. Không nuốt lỗi (error swallowing)

**Nuốt lỗi** là bắt hoặc nhận biết lỗi nhưng không xử lý, không truyền tiếp và không ghi nhận theo cách có thể quan sát.

Ví dụ:

~~~text
try:
    save_important_record()
catch any_error:
    continue_as_if_saved()
~~~

Nếu thao tác lưu thất bại nhưng chương trình tiếp tục như thể đã thành công, các lớp sau có thể đưa ra quyết định sai.

### Khi nào có thể bỏ qua lỗi?

Chỉ bỏ qua khi:

- Lỗi được xác định là không ảnh hưởng tới tính đúng đắn.
- Có phương án fallback rõ ràng.
- Trạng thái được giữ an toàn.
- Việc bỏ qua được ghi nhận nếu cần vận hành/điều tra.

Ví dụ, lỗi xóa một cache entry có thể được bỏ qua nếu cache có thể tái tạo và dữ liệu chính đã lưu thành công. Nhưng không thể áp dụng cùng chính sách cho lỗi ghi dữ liệu gốc.

## 13. Catch rồi rethrow: khi nào có ích?

Một lớp có thể bắt lỗi để bổ sung ngữ cảnh rồi truyền tiếp:

~~~text
try:
    load_configuration()
catch error:
    add_context(error, "loading service configuration")
    rethrow_preserving_cause(error)
~~~

Việc bắt rồi ném lại hữu ích khi lớp có thêm thông tin giúp hiểu thao tác thất bại. Nếu chỉ bắt rồi ném lại y nguyên mà không thay đổi context, không phục hồi và không làm rõ contract, đoạn catch có thể không cần thiết.

### Tránh thay thế bằng lỗi chung

Không nên chuyển mọi lỗi thành InternalError chung nếu caller cần phân biệt timeout, permission denied, invalid input hoặc cancellation. Nếu phải che chi tiết ở API public, vẫn nên giữ cause và error category nội bộ.

## 14. Chỉ xử lý tại lớp có đủ ngữ cảnh

Một lớp nên xử lý lỗi khi nó có thể đưa ra quyết định đúng và hoàn tất hợp đồng của mình.

Ví dụ:

- Lớp cache có thể xử lý cache miss bằng cách đọc nguồn chính.
- Lớp repository có thể thử lại một lỗi kết nối transient nếu thao tác đọc an toàn và policy cho phép.
- Application service có thể dùng dữ liệu mặc định khi dependency phụ trợ không quan trọng.
- API boundary có thể chuyển lỗi domain thành response phù hợp.
- Process supervisor có thể restart worker khi worker kết thúc bất thường.

Nếu một lớp không thể phục hồi, nó nên truyền lỗi tới caller có đủ ngữ cảnh hơn. Không nên retry hoặc fallback chỉ để tránh trả lỗi.

## 15. Retry phải dựa trên loại lỗi và tính an toàn của thao tác

Không phải lỗi nào cũng có thể retry:

| Loại lỗi | Retry? | Lý do |
| --- | --- | --- |
| Temporary network failure | Có thể | Nếu thao tác và protocol cho phép |
| Timeout với kết quả chưa xác định | Cần thận trọng | Side effect có thể đã xảy ra |
| Permission denied | Thường không | Cần sửa quyền hoặc cấu hình |
| Invalid input | Không | Retry cùng dữ liệu không làm lỗi biến mất |
| Resource temporarily unavailable | Có thể | Cần backoff và giới hạn |
| Device permanently failed | Không theo cùng đường | Cần failover hoặc can thiệp |
| Cancelled | Thường không tự retry | Người gọi đã yêu cầu dừng |

### Quy tắc retry

- Chỉ retry lỗi có khả năng phục hồi.
- Kiểm tra thao tác có idempotent không.
- Đặt deadline và số lần retry tối đa.
- Dùng exponential backoff và jitter khi phù hợp.
- Không retry đồng thời ở nhiều lớp nếu có thể gây nhân tải.
- Ghi nhận số lần retry và nguyên nhân.

Lớp thấp thường biết mã lỗi; lớp cao hơn biết thao tác có thể thực hiện lặp lại an toàn hay không.

## 16. Timeout và kết quả chưa xác định

Timeout không phải lúc nào cũng đồng nghĩa thao tác chưa được thực hiện.

Ví dụ, client gửi lệnh tạo giao dịch tới server. Server có thể đã commit giao dịch nhưng response bị mất. Client hết thời hạn chờ và nhận timeout, nhưng trạng thái nghiệp vụ hiện tại là **không xác định từ phía client**.

Trong trường hợp này:

- Không khẳng định giao dịch thất bại.
- Không retry mù quáng nếu có thể tạo side effect trùng.
- Dùng transaction ID/idempotency key để tra cứu hoặc deduplicate.
- Nếu cần, gọi API kiểm tra trạng thái trước khi thử lại.

Lỗi cần mang đủ thông tin để lớp xử lý hiểu thao tác đã thất bại chắc chắn hay kết quả chưa xác định.

## 17. Cleanup khi lỗi xảy ra

Lỗi có thể xuất hiện sau khi một phần tài nguyên đã được cấp phát hoặc trạng thái đã thay đổi. Khi truyền lỗi lên, lớp phát sinh phải đảm bảo tài nguyên của nó được xử lý đúng:

- Giải phóng lock.
- Đóng file/socket/handle nếu không còn sử dụng.
- Trả connection về pool hoặc loại bỏ connection hỏng.
- Hủy timer/subscription/callback.
- Giải phóng buffer sau khi không còn I/O sử dụng.
- Rollback transaction hoặc đánh dấu trạng thái cần recovery.

### Cleanup trước khi truyền lỗi

~~~text
resource = acquire_resource()
try:
    perform_operation(resource)
catch error:
    cleanup(resource)
    rethrow_preserving_cause(error)
finally:
    release_remaining_local_state()
~~~

Pseudocode chỉ minh họa ý tưởng. Tránh cleanup hai lần nếu catch và finally cùng chịu trách nhiệm cho một tài nguyên. Cần quy định rõ owner và trạng thái đã giải phóng.

### Exception safety và invariant

Nếu lỗi xảy ra giữa nhiều bước cập nhật, chỉ giải phóng lock là chưa đủ. Trạng thái phải được rollback, hoàn tất theo một giao dịch, hoặc đánh dấu không hợp lệ để ngăn các lớp khác sử dụng như dữ liệu bình thường.

## 18. Truyền lỗi trong asynchronous execution

Với thao tác synchronous, lỗi thường đi qua return value hoặc call stack. Với thao tác asynchronous, lỗi có thể xuất hiện sau khi hàm khởi tạo đã trả về:

- Callback nhận error/completion.
- Future hoặc promise lưu trạng thái failure.
- Task bị rejected hoặc faulted.
- Event loop dispatch một error event.
- Completion queue trả status lỗi.

### Lỗi cần được quan sát

Nếu caller khởi chạy task rồi bỏ tham chiếu mà không có supervisor hoặc error handler, lỗi có thể không được xử lý đúng. Cần xác định ai sở hữu task và ai chịu trách nhiệm quan sát completion.

Ví dụ:

~~~text
task = start_async_operation()

try:
    result = await task
catch error:
    handle_or_propagate(error)
~~~

Nếu task được detach, cần một cơ chế tập trung để ghi nhận và xử lý lỗi; không nên mặc định runtime sẽ tự đưa mọi lỗi async về caller ban đầu.

## 19. Lỗi trong thread và worker

Lỗi xảy ra trong một thread/worker không tự động lan truyền vào call stack của thread đã tạo nó.

Các cơ chế truyền thường gặp:

- Future/task chứa kết quả hoặc exception của worker.
- Join/result API trả trạng thái kết thúc.
- Message gửi về coordinator.
- Supervisor theo dõi worker failure.
- Shared error state được bảo vệ bằng synchronization.

### Parent-child task

Nếu một task cha tạo task con, cần quy định:

- Task cha có chờ tất cả task con không?
- Một task con lỗi thì các task còn lại có bị hủy không?
- Lỗi nào được ưu tiên nếu nhiều task cùng thất bại?
- Kết quả partial có được sử dụng không?
- Ai thực hiện cleanup và ghi log?

Structured concurrency hoặc task group có thể giúp quản lý quan hệ này. Nếu task con chạy detached, ownership và error reporting cần được thiết kế riêng.

## 20. Lỗi qua ranh giới process

Exception hoặc object lỗi trong bộ nhớ không thể mặc nhiên truyền nguyên vẹn sang process khác. Khi process giao tiếp qua IPC, pipe, queue hoặc RPC, lỗi cần được biểu diễn thành dữ liệu:

- Error code ổn định.
- Error category.
- Message an toàn cho caller.
- Retryability hoặc retry-after nếu contract cho phép.
- Request/correlation ID.
- Chi tiết nguyên nhân nội bộ được giữ trong log phía server.

Process nhận lỗi cần hiểu schema/version của thông điệp. Không nên serialize stack trace hoặc object nội bộ tùy tiện như một hợp đồng public.

### Process crash khác application error

Nếu process chết trước khi gửi error response, caller có thể chỉ thấy pipe đóng, connection reset hoặc exit status. Nó không biết chắc thao tác cuối đã được thực hiện hay chưa. Cần dùng transaction ID, durable log hoặc cơ chế truy vấn trạng thái khi side effect quan trọng.

## 21. Lỗi qua ranh giới mạng/API

Khi lỗi được trả qua HTTP, RPC hoặc message broker, hệ thống phải chuyển lỗi nội bộ thành một protocol contract:

- Mã lỗi ổn định, không phụ thuộc tên exception nội bộ.
- Phân biệt lỗi client, lỗi server, lỗi dependency và lỗi tạm thời.
- Mô tả đủ để caller hành động nhưng không tiết lộ stack trace, query, đường dẫn nhạy cảm hoặc bí mật.
- Có correlation ID để liên hệ với log/tracing phía server.
- Chỉ cung cấp retry-after hoặc retryability khi semantics đáng tin cậy.

### Ví dụ ánh xạ

| Lỗi nội bộ | Response/protocol có thể dùng |
| --- | --- |
| Invalid input | Client error với field/code cụ thể |
| Not found | Resource-not-found response |
| Permission denied | Authorization/forbidden response |
| Dependency unavailable | Service-unavailable hoặc retryable error |
| Internal invariant violation | Internal error với correlation ID |
| Request cancelled | Cancellation status nếu protocol hỗ trợ |

Mã trạng thái cụ thể phụ thuộc protocol. Không nên ánh xạ mọi exception thành cùng một response nếu caller cần hành động khác nhau.

## 22. Error boundary và nơi chuyển lỗi ra ngoài

**Error boundary** là ranh giới nơi lỗi được chuyển thành dạng phù hợp với caller bên ngoài một thành phần.

Ví dụ:

- UI boundary chuyển lỗi thành thông báo người dùng có thể hiểu.
- HTTP boundary chuyển lỗi domain/application thành response.
- Worker boundary ghi nhận task failure và cập nhật job state.
- Process boundary chuyển lỗi thành exit code hoặc IPC message.
- Plugin boundary chuyển lỗi nội bộ thành contract mà host hiểu.

Boundary cần:

1. Ghi nhận loại lỗi và correlation context.
2. Không tiết lộ dữ liệu nội bộ không an toàn.
3. Chuyển sang status/response phù hợp.
4. Bảo đảm tài nguyên đã cleanup.
5. Không báo thành công nếu thao tác chưa hoàn tất.

Không nên đặt toàn bộ logic phục hồi ở một global handler. Global handler phù hợp để ghi nhận lỗi không xử lý được, trả response cuối hoặc kết thúc an toàn; nó thường thiếu ngữ cảnh để retry một thao tác cụ thể.

## 23. Logging: ghi lỗi một lần ở nơi có ngữ cảnh phù hợp

Nếu mỗi lớp đều log cùng một lỗi rồi truyền tiếp, một sự cố có thể tạo nhiều bản log trùng lặp, làm khó tìm nguyên nhân và tăng chi phí lưu trữ.

Một cách tổ chức:

- Lớp phát sinh giữ mã lỗi và cause.
- Các lớp trung gian bổ sung context khi cần, không nhất thiết log ở mọi lớp.
- Lớp quyết định xử lý ghi log kết quả phục hồi hoặc quyết định thất bại.
- Error boundary ghi nhận lỗi cuối cùng nếu nó không được xử lý ở phía trên.

### Nội dung log hữu ích

- Error code/category.
- Operation và dependency.
- Request/job/transaction ID.
- Cause chain.
- Retry attempt và deadline.
- Kết quả cleanup/rollback.
- Trạng thái side effect: chắc chắn chưa xảy ra, đã commit hay chưa xác định.

Không log bí mật, token, mật khẩu hoặc payload nhạy cảm. Stack trace nên nằm trong hệ thống quan sát nội bộ có quyền truy cập phù hợp, không gửi nguyên văn cho client.

## 24. Metrics và tracing cho đường truyền lỗi

Ngoài log, nên đo:

| Metric/trace | Câu hỏi được trả lời |
| --- | --- |
| Error rate theo code/category | Loại lỗi nào đang tăng? |
| Error rate theo dependency | Thành phần ngoài nào gây lỗi? |
| Retry count/success rate | Retry có giúp phục hồi không? |
| Timeout rate | Công việc nào vượt deadline? |
| Unhandled async error count | Có task nào thất bại mà không được quan sát? |
| Worker/process restart count | Thành phần nào thường xuyên kết thúc bất thường? |
| Rollback/compensation count | Có bao nhiêu thao tác cần phục hồi? |
| Trace error span | Lỗi phát sinh ở bước nào trong request? |
| Error propagation depth | Lỗi đi qua bao nhiêu lớp trước khi được xử lý? |

Distributed tracing giúp liên kết request giữa các lớp và process bằng trace ID/span ID. Cần giữ correlation context khi chuyển qua queue hoặc task async.

## 25. Phân biệt lỗi, cancellation và kết quả nghiệp vụ bình thường

Không phải mọi kết quả không như mong đợi đều là lỗi runtime:

| Kết quả | Ví dụ | Cách biểu diễn phù hợp |
| --- | --- | --- |
| Thành công | Tìm thấy bản ghi | Success |
| Kết quả bình thường không có dữ liệu | Không tìm thấy optional profile | NotFound/Empty result theo contract |
| Lỗi đầu vào | Dữ liệu không hợp lệ | Validation error |
| Lỗi thực thi | Disk I/O failure | Operational error |
| Dependency thất bại | Database unavailable | Dependency error |
| Cancellation | Caller yêu cầu dừng | Cancelled state, không nhất thiết là failure |
| Deadline exceeded | Hết thời gian xử lý | Timeout/deadline error |
| Invariant violation | Queue metadata không nhất quán | Internal consistency failure |

Nếu coi cancellation là lỗi server thông thường, hệ thống có thể log sai mức độ hoặc retry một công việc mà caller đã yêu cầu dừng. Nếu coi NotFound là lỗi hạ tầng, hệ thống có thể tạo retry vô ích.

## 26. Nhiều lỗi cùng xảy ra (aggregate errors)

Một thao tác tổng hợp có thể chạy nhiều công việc con. Nhiều công việc có thể cùng thất bại:

- Đọc profile thất bại.
- Đọc lịch sử đơn hàng timeout.
- Lấy trạng thái giao hàng bị từ chối quyền.

Nếu chỉ trả lỗi đầu tiên, thông tin về các lỗi khác có thể bị mất. Tùy contract, có thể:

- Dừng ngay khi một lỗi làm các bước còn lại vô nghĩa.
- Chờ tất cả và trả danh sách lỗi.
- Trả kết quả partial kèm danh sách phần thất bại.
- Chọn lỗi chính và giữ các lỗi phụ trong cause/metadata.

### Cần xác định lỗi chính

Không nên chọn lỗi đầu tiên theo thứ tự completion làm lỗi quan trọng nhất một cách tùy tiện. Có thể ưu tiên lỗi làm request không thể tiếp tục, lỗi có tính fatal hoặc lỗi thuộc dependency bắt buộc.

## 27. Phục hồi và fallback phải bảo toàn invariant

Khi xử lý lỗi, mục tiêu không chỉ là làm chương trình tiếp tục chạy. Trạng thái sau phục hồi phải hợp lệ:

- Nếu ghi thất bại một phần, rollback hoặc đánh dấu dữ liệu chưa hoàn tất.
- Nếu worker chết, lease/job state cần được thu hồi hoặc chuyển sang retry.
- Nếu kết nối mất, không tái sử dụng socket stale.
- Nếu cache miss, đọc nguồn chính và chỉ công bố dữ liệu hợp lệ.
- Nếu dependency không sẵn sàng, fallback phải đáp ứng mức nhất quán nghiệp vụ chấp nhận.

Một fallback có thể giúp availability nhưng làm dữ liệu cũ hoặc giảm chức năng. Cần thể hiện trạng thái đó cho caller nếu nó ảnh hưởng quyết định.

## 28. Error handling và circuit breaker

Circuit breaker có thể ngăn hệ thống tiếp tục gọi một dependency đang lỗi liên tục. Tuy nhiên, nó cần dựa trên phân loại lỗi:

- Timeout, connection reset hoặc lỗi server tạm thời có thể góp phần mở breaker.
- Invalid input của một request riêng lẻ thường không nên làm breaker mở.
- Permission/configuration error có thể cần cảnh báo và sửa cấu hình thay vì retry.
- Cancellation do caller không nhất thiết là lỗi của dependency.

Nếu mọi lỗi đều được tính như nhau, một request sai dữ liệu có thể làm dependency bị đánh dấu unhealthy không chính xác. Lớp có ngữ cảnh dependency nên quyết định lỗi nào đóng góp vào health state.

## 29. Ví dụ tổng hợp: xử lý thanh toán

Một request thanh toán đi qua API, application service, payment adapter và network client:

1. API kiểm tra cấu trúc request.
2. Application service xác thực trạng thái đơn hàng và tạo transaction ID.
3. Payment adapter gọi nhà cung cấp thanh toán.
4. Network client gửi request và chờ response.
5. Nhà cung cấp có thể commit thanh toán nhưng response bị mất.

### Truyền lỗi có ngữ cảnh

- Network client phát hiện timeout và giữ nguyên thông tin timeout.
- Payment adapter chuyển thành PaymentOutcomeUnknown vì không biết nhà cung cấp đã xử lý hay chưa.
- Application service dùng transaction ID để truy vấn trạng thái hoặc retry với idempotency key.
- API boundary trả trạng thái phù hợp, kèm mã tra cứu; không khẳng định thanh toán thất bại nếu kết quả chưa xác định.

### Sai lầm cần tránh

- Chuyển timeout thành PaymentFailed ngay lập tức.
- Retry bằng transaction ID mới, tạo giao dịch thứ hai.
- Nuốt lỗi và báo thành công.
- Ghi log payload chứa thông tin thanh toán nhạy cảm.
- Không cleanup connection hoặc request context sau cancellation.

Ví dụ này cho thấy lỗi kỹ thuật cần được phát hiện ở nơi có bằng chứng, nhưng cách diễn giải và phục hồi cần ngữ cảnh nghiệp vụ.

## 30. Quy trình thiết kế đường truyền lỗi

1. **Liệt kê failure modes:** API, I/O, validation, timeout, cancellation, resource exhaustion, invariant violation.
2. **Xác định nơi phát hiện:** thành phần nào có bằng chứng trực tiếp?
3. **Định nghĩa error contract:** mã, loại, context, cause và trạng thái kết quả.
4. **Vẽ đường truyền:** lỗi đi qua lớp, task, thread, process hoặc protocol nào?
5. **Chọn abstraction boundary:** lớp nào cần chuyển lỗi kỹ thuật thành lỗi nghiệp vụ?
6. **Xác định ownership xử lý:** lớp nào có thể retry, fallback, rollback hoặc trả lỗi?
7. **Giữ cause và context:** không mất nguyên nhân gốc khi wrap/translate.
8. **Thiết kế cleanup:** lock, handle, buffer, transaction và task được giải phóng/phục hồi ra sao?
9. **Xử lý bất đồng bộ:** ai quan sát future/task/callback failure?
10. **Xử lý boundary bên ngoài:** ánh xạ sang response/exit status/IPC message an toàn.
11. **Thiết kế observability:** log, metric, trace và correlation ID.
12. **Kiểm thử failure paths:** lỗi trước, trong và sau side effect; timeout; cancellation; process crash; lỗi đồng thời.

## 31. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Lớp thấp phải tự xử lý mọi lỗi nó phát hiện.» | Lớp thấp thường có bằng chứng kỹ thuật; lớp cao có thể có ngữ cảnh để quyết định phục hồi. |
| «Chỉ cần truyền một thông báo lỗi.» | Cần error type/code, cause và context đủ để caller quyết định. |
| «Đổi lỗi kỹ thuật thành lỗi chung là đủ.» | Chuyển abstraction cần giữ nguyên cause và không làm mất phân loại quan trọng. |
| «Bắt exception rồi tiếp tục là xử lý lỗi.» | Nếu trạng thái chưa phục hồi mà vẫn tiếp tục, lỗi có thể bị che giấu và lan rộng. |
| «Mọi lớp đều nên log lỗi.» | Log trùng lặp làm nhiễu; nên ghi tại nơi có ngữ cảnh và quyết định phù hợp. |
| «Retry mọi lỗi transient-looking.» | Cần xét idempotency, side effect, deadline và kết quả chưa xác định. |
| «Timeout nghĩa thao tác chưa xảy ra.» | Thao tác có thể đã commit nhưng response bị mất. |
| «Task con lỗi tự động làm task cha lỗi.» | Cần cơ chế await, task group, future hoặc supervisor để truyền lỗi. |
| «Exception có thể truyền nguyên vẹn qua process/network.» | Qua boundary cần serialize thành protocol error contract. |
| «Cancellation là lỗi server.» | Cancellation thường là tín hiệu điều khiển riêng và cần semantics riêng. |
| «Global handler có thể quyết định mọi cách phục hồi.» | Global handler thường thiếu ngữ cảnh để retry hoặc rollback một thao tác cụ thể. |
| «Báo lỗi chi tiết nhất cho client là tốt nhất.» | Chi tiết nội bộ có thể nhạy cảm; client cần mã ổn định và correlation ID. |

## 32. Tự kiểm tra

**Câu 1.** Vì sao thành phần trực tiếp thực hiện thao tác thường là nơi phù hợp nhất để phát hiện lỗi kỹ thuật?

**Câu 2.** Vì sao nơi phát hiện lỗi không nhất thiết là nơi nên quyết định retry?

**Câu 3.** Khi chuyển DatabaseTimeout thành ServiceUnavailable, vì sao cần giữ cause?

**Câu 4.** Khi nào một lớp nên bắt lỗi rồi truyền tiếp?

**Câu 5.** Vì sao không nên log cùng một lỗi ở mọi lớp trên đường truyền?

**Câu 6.** Một task async được tạo nhưng không được await hoặc giám sát. Rủi ro là gì?

**Câu 7.** Exception có thể được truyền trực tiếp qua ranh giới process không? Vì sao?

**Câu 8.** Client timeout khi gọi thao tác thanh toán. Vì sao kết quả có thể ở trạng thái không xác định?

**Câu 9.** Vì sao cancellation nên được phân biệt với operational failure?

**Câu 10.** Error boundary public nên trả chi tiết gì và giữ chi tiết gì nội bộ?

### Gợi ý đáp án

1. Vì thành phần đó quan sát trực tiếp kết quả API, mã lỗi, trạng thái thiết bị hoặc invariant bị vi phạm.
2. Vì retry phụ thuộc semantics nghiệp vụ, idempotency, side effect, deadline và chính sách tải mà lớp thấp có thể không biết.
3. Để giữ nguyên nguyên nhân kỹ thuật, hỗ trợ tracing và chẩn đoán thay vì chỉ còn một nhãn lỗi tổng quát.
4. Khi nó cần bổ sung context, chuyển abstraction theo contract hoặc cleanup rồi truyền lỗi lên; không nên catch chỉ để nuốt lỗi.
5. Vì tạo log trùng lặp, tăng nhiễu và khó xác định nơi lỗi được xử lý; nên log tại nơi có ngữ cảnh/ownership phù hợp.
6. Lỗi có thể không được quan sát, task có thể tiếp tục sau khi caller kết thúc và tài nguyên có thể không được cleanup.
7. **Không mặc nhiên.** Exception là object/control flow trong process; IPC/RPC cần mã hóa lỗi thành dữ liệu theo protocol contract.
8. Server có thể đã commit thanh toán nhưng response bị mất hoặc trễ; client không biết chắc side effect đã xảy ra chưa.
9. Cancellation là yêu cầu dừng công việc, không nhất thiết là lỗi của dependency; retry hoặc log như failure có thể sai semantics.
10. Public boundary trả mã lỗi ổn định, thông điệp an toàn và correlation ID; giữ stack trace, cause chi tiết, query và dữ liệu nhạy cảm trong observability nội bộ có kiểm soát.

## 33. Ghi nhớ

Khi thiết kế xử lý lỗi qua nhiều lớp, hãy hỏi:

1. **Ai có bằng chứng trực tiếp?** Lỗi được phát hiện ở API, thiết bị, thư viện hay invariant nào?
2. **Lớp nào hiểu ý nghĩa?** Lớp nào biết có thể retry, fallback, rollback hoặc phải dừng?
3. **Thông tin nào phải được giữ?** Error code/type, cause chain, context, request ID và trạng thái side effect.
4. **Lỗi đi qua boundary nào?** Call stack, future/task, thread, process, IPC hay network protocol?
5. **Ai chịu trách nhiệm cleanup và quan sát completion?** Tài nguyên và task có được giải phóng/giám sát không?
6. **Caller bên ngoài cần biết gì?** Mã lỗi ổn định, thông báo an toàn và correlation ID nào cần được trả?

Phát hiện lỗi tại nơi phát sinh giúp giữ bằng chứng kỹ thuật chính xác; truyền lỗi qua các lớp cần bảo toàn cause và bổ sung context; xử lý lỗi nên diễn ra ở lớp có đủ ngữ cảnh để quyết định phục hồi. Không nuốt lỗi, không chuyển mọi lỗi thành một loại chung, không retry mù quáng và không giả định lỗi async/thread/process sẽ tự động về caller. Error contract rõ ràng, cleanup đúng, boundary an toàn và observability tốt giúp hệ thống phục hồi mà không che giấu nguyên nhân.

Đối với **runtime của chương trình và phần mềm nói chung**, thiết kế đường truyền lỗi đúng giúp tách trách nhiệm giữa các lớp, bảo toàn thông tin chẩn đoán, tránh side effect trùng lặp và xây dựng hành vi phục hồi nhất quán từ thao tác I/O thấp nhất tới API hoặc process bên ngoài.
