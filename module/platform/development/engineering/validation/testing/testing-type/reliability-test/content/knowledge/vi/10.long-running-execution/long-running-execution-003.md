# Phát hiện memory leak, connection leak và tài nguyên không được thu hồi

## Mục tiêu

Một dịch vụ có thể hoạt động tốt trong vài phút đầu nhưng suy giảm sau nhiều giờ hoặc nhiều chu kỳ xử lý. Bộ nhớ tăng dần, connection pool cạn, số file descriptor không giảm, thread tồn tại sau khi công việc kết thúc hoặc message consumer giữ tài nguyên lâu hơn dự kiến. Những vấn đề này thường khó thấy trong kiểm thử chức năng ngắn vì mỗi request riêng lẻ vẫn thành công.

Memory leak, connection leak và các dạng rò rỉ tài nguyên làm giảm khả năng phục vụ theo thời gian. Chúng có thể dẫn đến garbage collection kéo dài, timeout, queue backlog, cạn giới hạn hệ điều hành hoặc process bị restart. Kiểm thử chạy dài hạn (soak/endurance test) giúp phát hiện các xu hướng tích lũy này bằng cách lặp lại workload đại diện và quan sát tài nguyên trong suốt vòng đời xử lý.

Bài học này thuộc chương **Chạy dài hạn** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách:

- Phân biệt rò rỉ thật với cache, buffer hoặc mức sử dụng tài nguyên tăng hợp lệ.
- Nhận diện memory leak, connection leak và tài nguyên không được thu hồi.
- Thiết kế workload dài hạn để làm lộ vấn đề tích lũy.
- Đo xu hướng, mức tăng ròng và thời gian phục hồi của tài nguyên.
- Khoanh vùng nguyên nhân bằng metric, log, trace và dữ liệu chẩn đoán.
- Đặt tiêu chí đạt/rớt, điều kiện dừng và bằng chứng phục hồi.

## 1. Hiểu thế nào là rò rỉ tài nguyên

Rò rỉ tài nguyên xảy ra khi một thành phần giữ tài nguyên lâu hơn vòng đời cần thiết hoặc không giải phóng tài nguyên sau khi công việc kết thúc. Tài nguyên có thể là bộ nhớ, kết nối, thread, file descriptor, socket, lock, subscription, buffer, temporary file hoặc handle tới một đối tượng bên ngoài.

Không phải mọi mức sử dụng tăng đều là leak. Một cache có thể tăng đến giới hạn rồi ổn định; connection pool có thể mở thêm kết nối để đáp ứng concurrency; heap có thể tăng trong warm-up rồi được garbage collector thu hồi. Dấu hiệu đáng ngờ là tài nguyên tiếp tục tích lũy qua các chu kỳ tương đương, không trở về mức nền phù hợp sau khi tải giảm hoặc sau khi đối tượng đáng lẽ kết thúc vòng đời.

### Phân biệt leak với tăng trưởng hợp lệ

| Hiện tượng | Đặc điểm | Cách kiểm tra |
|---|---|---|
| Warm-up | Tài nguyên tăng lúc khởi động rồi đạt plateau | So sánh nhiều cửa sổ sau warm-up |
| Cache có giới hạn | Tăng đến giới hạn, sau đó eviction giữ mức ổn định | Kiểm tra cache size, eviction và hit ratio |
| Buffer/pool tái sử dụng | Tăng theo tải rồi giữ lại để tái sử dụng | Kiểm tra giới hạn pool và hành vi khi idle |
| Tăng dữ liệu hợp lệ | Số bản ghi hoặc công việc tăng theo đầu vào | Đối chiếu với tốc độ tạo dữ liệu và retention |
| Leak | Mức tài nguyên tăng qua các chu kỳ tương đương, không được thu hồi | Đo slope, retained objects, resource count và khả năng giảm sau idle |

Một heap giữ lại ở mức cao sau khi tải giảm chưa chắc là memory leak: runtime có thể giữ vùng heap đã cấp phát để tái sử dụng. Cần xem lượng object còn được giữ sau garbage collection, xu hướng heap đã sử dụng, RSS/native memory và bằng chứng về tham chiếu giữ đối tượng. Tương tự, connection pool giữ số kết nối mở không có nghĩa connection leak nếu số kết nối nằm trong giới hạn và được tái sử dụng.

### Các câu hỏi chẩn đoán

1. Tài nguyên nào đang tăng: heap, native memory, connection, thread, socket hay file?
2. Mức tăng có tương quan với số request/task đã xử lý không?
3. Sau khi workload dừng hoặc giảm, tài nguyên có được thu hồi theo thiết kế không?
4. Tài nguyên còn được tham chiếu bởi thành phần nào?
5. Số lượng có bị giới hạn hay có thể tăng không kiểm soát?
6. Tài nguyên được giải phóng khi xử lý thành công, lỗi, timeout, retry và cancellation không?
7. Có một chu kỳ định kỳ hoặc một loại request cụ thể gây ra mức tăng không?

## 2. Memory leak: bộ nhớ không được giải phóng

### Khái niệm

Memory leak xảy ra khi bộ nhớ không còn cần cho hoạt động hiện tại nhưng vẫn có thể được truy cập qua các tham chiếu còn tồn tại, khiến runtime không thu hồi được. Trong ngôn ngữ có garbage collection, leak thường không phải do quên gọi free trực tiếp; nó có thể do object vẫn được giữ trong collection, listener, callback, static field hoặc một tác vụ chạy nền.

Ví dụ:

- Một map lưu trạng thái theo request ID nhưng không xóa entry sau khi request kết thúc.
- Listener được đăng ký mỗi lần mở phiên nhưng không được deregister khi phiên đóng.
- Cache không có giới hạn kích thước hoặc chính sách eviction.
- Callback giữ closure tham chiếu tới object lớn.
- Một queue nội bộ tích lũy event nhanh hơn tốc độ xử lý.
- Thread-local giữ object sau khi thread được tái sử dụng.
- Buffer được cấp phát nhưng không trả về pool khi xảy ra exception.

Trong môi trường native hoặc unmanaged memory, leak có thể xuất hiện ở buffer, direct memory, thư viện native, driver hoặc handle mà garbage collector không quản lý trực tiếp.

### Các vùng bộ nhớ cần phân biệt

| Vùng | Ví dụ | Tín hiệu cần theo dõi |
|---|---|---|
| Managed heap | Object, collection, string, DTO | Heap used sau GC, retained object, allocation rate |
| Native/off-heap | Direct buffer, native library, memory map | RSS, native memory, direct buffer usage |
| Stack | Stack của thread | Số thread, stack memory, thread lifecycle |
| Cache | In-memory cache, local index | Entry count, size, eviction, hit/miss |
| Buffer/pool | Byte buffer, object pool | Pool in-use, idle, allocation và return rate |
| Temporary storage | File tạm, spill file | Số file, dung lượng, tuổi file và cleanup |

RSS (resident set size) đo bộ nhớ vật lý đang được process giữ trong RAM; nó không đồng nhất với heap đã sử dụng. Heap có thể giảm sau GC trong khi RSS vẫn cao vì runtime giữ vùng nhớ đã commit. Ngược lại, native memory có thể tăng dù heap ổn định. Vì vậy, chỉ nhìn một biểu đồ heap hoặc RSS sẽ không đủ.

### Dấu hiệu memory leak

- Heap used sau các chu kỳ GC tương đương tăng dần.
- Số lượng object cùng loại tăng dù số request đang hoạt động không đổi.
- Retained heap tăng theo thời gian.
- Old generation hoặc vùng sống lâu tăng liên tục.
- GC chạy thường xuyên hơn, pause dài hơn hoặc allocation rate tăng bất thường.
- Native memory hoặc direct buffer tăng nhưng heap không tăng tương ứng.
- Process bị OOM hoặc restart sau một khoảng thời gian tương đối ổn định.
- Sau khi workload dừng và các tác vụ hoàn tất, mức tài nguyên không giảm theo kỳ vọng.

Không dùng một lần tăng heap làm bằng chứng kết luận leak. Cần so sánh các snapshot ở điều kiện tương đương, nhất là sau khi workload và GC đã đạt trạng thái có thể so sánh.

## 3. Nguyên nhân memory leak thường gặp

### Collection tăng không giới hạn

Một map hoặc list lưu dữ liệu theo ID có thể tăng theo số request. Nếu không có TTL, giới hạn kích thước hoặc cơ chế xóa khi kết thúc, bộ nhớ sẽ tăng theo thời gian.

Ví dụ minh họa:

~~~java
static final Map<String, RequestContext> contexts = new ConcurrentHashMap<>();

void handle(Request request) {
    contexts.put(request.id(), buildContext(request));
    process(request);
}
~~~

Nếu context không cần sau khi request kết thúc, cần có vòng đời rõ ràng và đường xóa được thực hiện cả khi exception xảy ra. Việc chỉ xóa ở nhánh thành công có thể làm leak xuất hiện chủ yếu khi dependency timeout hoặc xử lý lỗi.

### Listener, callback và subscription không được hủy

Đăng ký listener tạo một tham chiếu từ publisher tới subscriber. Nếu subscriber đã kết thúc nhưng listener vẫn được giữ, object liên quan có thể không được thu hồi.

Cần kiểm tra các đường:

- Đăng ký listener thành công.
- Hủy đăng ký khi phiên hoặc request kết thúc.
- Hủy khi khởi tạo thất bại giữa chừng.
- Hủy khi timeout hoặc cancellation.
- Hủy khi service shutdown hoặc worker bị thay thế.

### Cache không có chính sách giới hạn

Cache có thể là một thiết kế hợp lệ nhưng trở thành nguồn leak nếu key có cardinality không giới hạn hoặc giá trị không được hết hạn. Ví dụ dùng user ID, request ID hoặc URL tùy biến làm key mà không có TTL và eviction.

Kiểm tra:
- Maximum size hoặc weight.
- TTL và chính sách hết hạn.
- Tỷ lệ hit/miss và eviction.
- Tốc độ thêm key so với xóa key.
- Key cardinality theo tenant hoặc loại request.
- Hành vi khi một tenant tạo nhiều key duy nhất.

### Thread-local và context theo request

Thread pool tái sử dụng thread. Nếu context hoặc dữ liệu request được lưu trong thread-local mà không xóa sau khi xử lý, dữ liệu có thể tồn tại qua nhiều request và giữ tham chiếu tới object lớn hoặc dữ liệu nhạy cảm.

Cần xác minh cleanup chạy trong khối finally hoặc cơ chế tương đương, kể cả khi exception, timeout hoặc cancellation xảy ra.

### Queue và task không được tiêu thụ

Queue tăng liên tục có thể là backlog hợp lệ khi burst, nhưng nếu producer luôn nhanh hơn consumer thì tài nguyên giữ message có thể tăng không giới hạn. Đây có thể là vấn đề capacity, không phải leak object đơn lẻ, nhưng tác động lên bộ nhớ tương tự.

Theo dõi cả số message, tuổi message, kích thước payload, tốc độ enqueue/completion và memory trên broker/consumer.

## 4. Connection leak: kết nối không được trả về pool hoặc đóng

### Khái niệm

Connection leak xảy ra khi một kết nối được lấy từ pool hoặc mở tới dependency nhưng không được trả về hoặc đóng sau khi thao tác kết thúc. Kết nối có thể là database connection, HTTP connection, socket, broker channel hoặc session tới dịch vụ bên ngoài.

Khi connection pool cạn, request mới phải chờ, timeout hoặc thất bại dù database và service vẫn còn khả năng xử lý. Một số leak chỉ xuất hiện khi exception xảy ra, khi transaction bị hủy hoặc khi response stream không được đóng.

### Vòng đời kết nối đúng

~~~text
Acquire connection
       |
       v
Execute operation
       |
       +---- success ----+
       |                 |
       +---- exception --+
       |                 |
       +---- timeout ----+
       |                 |
       +---- cancel -----+
                         |
                         v
               Close/return connection
                         |
                         v
                 Pool can reuse it
~~~

Kết nối được mượn phải có một điểm kết thúc rõ. Với connection pool, thường cần trả kết nối về pool; không nhất thiết đóng socket vật lý mỗi lần. Nếu kết nối bị lỗi, pool hoặc driver có thể loại bỏ và tạo kết nối mới theo chính sách.

### Dấu hiệu connection leak

- Active connections tăng dần trong khi concurrency và workload giữ ổn định.
- Idle connections thấp hoặc không xuất hiện dù pool có cấu hình cho phép.
- Pending acquisition hoặc connection wait tăng.
- Pool thường xuyên chạm maximum size.
- Request timeout khi chờ kết nối, trong khi database chưa bão hòa.
- Số session phía database tăng và không giảm sau khi request hoàn tất.
- Connection age vượt vòng đời dự kiến.
- Leak detection của pool ghi nhận connection được mượn quá lâu.
- Số socket/file descriptor tăng tương ứng với hoạt động gọi dependency.

Cần phân biệt connection leak với pool sizing sai hoặc workload vượt capacity. Nếu tất cả kết nối đang được sử dụng bởi truy vấn dài hợp lệ, vấn đề có thể là concurrency hoặc query latency. Cần xem stack trace của connection đang mượn, thời gian giữ và trạng thái request liên quan.

### Các đường dễ làm rò rỉ kết nối

- Lấy connection rồi ném exception trước khi trả về pool.
- Không đóng ResultSet, Statement, cursor hoặc response body.
- Mở transaction nhưng không commit/rollback hoặc kết thúc transaction.
- Timeout ở client nhưng server hoặc stream vẫn giữ connection.
- Retry tạo thêm connection trong khi lần gọi trước chưa kết thúc.
- Không đóng HTTP response khi chỉ đọc một phần body.
- Worker bị dừng giữa thao tác và không chạy cleanup.
- Pool không được shutdown khi ứng dụng dừng hoặc reload.

Dùng cơ chế quản lý tài nguyên theo phạm vi (try-with-resources, context manager hoặc khối finally) và kiểm thử cả đường lỗi. Không chỉ xác minh happy path.

## 5. Các tài nguyên khác có thể bị rò rỉ

Leak không giới hạn ở bộ nhớ và connection. Một tiến trình dài hạn có thể cạn các giới hạn hệ điều hành hoặc tích lũy trạng thái vận hành.

| Tài nguyên | Dấu hiệu | Nguyên nhân có thể |
|---|---|---|
| File descriptor | FD count tăng, lỗi mở file/socket | File, socket hoặc pipe không đóng |
| Socket | Socket ở trạng thái tồn tại lâu, cạn ephemeral port | Connection không đóng hoặc timeout cleanup thiếu |
| Thread | Số thread tăng qua mỗi chu kỳ | Thread tạo mới không kết thúc, executor không shutdown |
| Timer/scheduler | Số task định kỳ tăng | Schedule lặp nhưng không cancel task cũ |
| Lock/semaphore | Waiter tăng hoặc lock giữ lâu | Không release khi exception hoặc owner bị kẹt |
| Buffer/native handle | Native memory hoặc handle tăng | Không trả buffer hoặc không release native resource |
| Temporary file | Số file/dung lượng tăng | Không xóa sau success/failure |
| Subscription/consumer | Consumer hoặc listener tăng | Không unsubscribe khi lifecycle kết thúc |
| Process/child process | Process con còn tồn tại | Không wait/terminate process theo vòng đời |
| Transaction/cursor | Transaction mở lâu, cursor tăng | Không commit/rollback hoặc đóng cursor |

Một số tài nguyên có thể được giữ lại có chủ đích. Ví dụ, thread pool có thể giữ số thread cố định để tái sử dụng; connection pool giữ kết nối idle; file cache giữ file mở theo thiết kế. Cần so sánh với desired state và giới hạn cấu hình thay vì yêu cầu mọi số liệu về zero.

## 6. Thiết kế kiểm thử chạy dài hạn để làm lộ leak

Kiểm thử ngắn có thể không đủ thời gian để một leak tích lũy tới mức gây ảnh hưởng. Soak test duy trì workload đại diện đủ lâu để phát hiện xu hướng và sự khác biệt giữa các chu kỳ.

### Xác định giả thuyết và thời lượng

Ví dụ giả thuyết:

> Với workload ổn định gồm request đọc/ghi và task nền, heap sau GC, active connection, thread count và file descriptor sẽ đạt plateau sau warm-up; sau mỗi chu kỳ xử lý, các tài nguyên tạm phải được giải phóng hoặc trở về dải nền đã định.

Thời lượng cần dựa trên tốc độ tích lũy và chu kỳ vận hành:
- Một leak tăng nhanh có thể lộ trong vài chục phút.
- Leak chỉ xuất hiện khi retry hoặc batch có thể cần nhiều chu kỳ.
- Tài nguyên định kỳ như scheduler, log rotation hoặc connection refresh cần được chạy qua chu kỳ tương ứng.
- Leak chậm có thể cần nhiều giờ hoặc ngày; nếu không thể chạy đủ lâu, cần ghi giới hạn kết luận và dùng kiểm tra bổ sung.

Không chọn thời lượng chỉ vì một con số quen thuộc. Hãy ước lượng mức tăng cần quan sát và đảm bảo số chu kỳ đủ để phân biệt xu hướng với nhiễu.

### Các giai đoạn của soak test

~~~text
Chuẩn bị và ghi baseline
          |
          v
Khởi động / warm-up
          |
          v
Workload ổn định theo chu kỳ
          |
          v
Đo tài nguyên và trạng thái sau mỗi chu kỳ
          |
          v
Giai đoạn idle hoặc giảm tải có kiểm soát
          |
          v
Kiểm tra tài nguyên có được thu hồi
          |
          v
Lặp chu kỳ / tạo burst / thử đường lỗi
          |
          v
Đánh giá xu hướng và điều kiện dừng
          |
          v
Cleanup, đối soát và báo cáo
~~~

Một bài test tốt không chỉ chạy liên tục ở một mức tải. Có thể kết hợp chu kỳ tải, idle, burst, retry, exception và cancellation để kích hoạt các nhánh cleanup khác nhau.

### Workload đại diện

Ghi rõ:
- Request mix và tỷ lệ đọc/ghi.
- Arrival rate, concurrency và payload size.
- Số tenant, key cardinality và mức skew.
- Tỷ lệ success, timeout, retry và cancellation.
- Số task nền, batch và lịch scheduler.
- Thời gian giữ session hoặc stream.
- Tần suất mở/đóng connection.
- Trạng thái cache và dữ liệu.
- Tải nền từ các thành phần khác.

Nếu chỉ chạy một endpoint đơn giản, có thể bỏ sót leak nằm trong một loại request cụ thể. Nên bao phủ các đường đi có vòng đời tài nguyên khác nhau, đặc biệt là thao tác mở stream, truy vấn dài, xử lý file, transaction và retry.

## 7. Đo xu hướng thay vì chỉ nhìn giá trị tức thời

Leak thường thể hiện qua mức tăng tích lũy. Cần lưu time series và so sánh các cửa sổ có workload tương đương.

### Chỉ số memory

- Heap used trước và sau GC.
- Old generation hoặc vùng object sống lâu.
- Allocation rate và promotion rate.
- GC count, pause duration và thời gian CPU dành cho GC.
- RSS/process resident memory.
- Native/off-heap/direct buffer usage.
- Object count theo class hoặc loại dữ liệu.
- Retained heap và dominator tree từ heap analysis khi cần.

Một dấu hiệu mạnh là heap sau GC tăng qua nhiều chu kỳ với cùng số request đã hoàn tất, đồng thời một tập object không còn cần thiết vẫn được giữ bởi cùng một chuỗi tham chiếu.

### Chỉ số connection

- Active, idle và total connection trong pool.
- Pending acquisition và acquisition timeout.
- Connection hold time và age.
- Số session phía database hoặc dependency.
- Transaction mở lâu và số cursor đang mở.
- Connection creation/close rate.
- Số socket và trạng thái TCP nếu cần điều tra.

Theo dõi tỷ lệ giữa số connection đang mượn và concurrency thực tế. Nếu active connection tiếp tục tăng sau khi request hoàn tất, cần điều tra việc trả connection hoặc request vẫn chạy ngầm.

### Chỉ số tài nguyên hệ điều hành

- File descriptor count theo process.
- Thread count và trạng thái thread.
- Socket count và connection state.
- Temporary file count và dung lượng.
- Process con và handle native.
- Số timer, subscription và consumer đang đăng ký.
- Lock wait và semaphore waiter.

### Đo mức tăng ròng và slope

Có thể so sánh tài nguyên sau mỗi chu kỳ tương đương:

\[
\Delta R_i = R_{\text{after cycle }i} - R_{\text{before cycle }i}
\]

Nếu mức tăng ròng tiếp tục dương qua nhiều chu kỳ, đó là dấu hiệu cần điều tra. Với chuỗi thời gian, có thể ước lượng slope:

\[
\text{Resource growth rate} =
\frac{R_{\text{end}} - R_{\text{start}}}{T_{\text{end}} - T_{\text{start}}}
\]

Không kết luận leak chỉ từ slope dương trong giai đoạn warm-up hoặc khi số dữ liệu hợp lệ đang tăng. Cần so sánh với số request/task, cache policy, workload và trạng thái idle. Nếu tài nguyên có plateau, slope dài hạn có thể tiến gần zero.

### Quan sát sau idle

Sau khi dừng workload, chờ các thao tác đang chạy kết thúc theo deadline và cho runtime cơ hội cleanup/GC theo cách phù hợp. Sau đó quan sát:
- Heap used và retained object.
- Active/idle connection.
- Thread, FD và socket count.
- Queue, task và subscription còn tồn tại.
- Temporary file và buffer.
- Các resource có trở về dải nền hoặc desired state không.

Không yêu cầu RSS hoặc pool size luôn giảm về giá trị ban đầu. Runtime có thể giữ heap hoặc pool để tái sử dụng. Cần xem tài nguyên đang được sử dụng thực sự, retained object và giới hạn đã cấu hình.

## 8. Khoanh vùng memory leak bằng bằng chứng

Khi metric cho thấy memory tăng, bước tiếp theo là xác định vùng bộ nhớ và object đang được giữ.

### Quy trình điều tra

1. Xác nhận workload, số request/task và cấu hình giữa các cửa sổ tương đương.
2. Tách heap, native memory, direct buffer và RSS.
3. So sánh heap sau GC hoặc snapshot ở cùng trạng thái workload.
4. Xác định class/object type tăng bất thường.
5. Tìm đường tham chiếu giữ object (retaining path).
6. Đối chiếu với request, cache, listener, queue hoặc scheduler tạo ra object.
7. Kiểm tra object có còn cần cho nghiệp vụ hay không.
8. Lặp lại workload để xác nhận xu hướng và kiểm tra bản sửa.

Heap dump hoặc memory profile có thể chứa dữ liệu nhạy cảm. Chỉ thu thập trong môi trường và quyền truy cập phù hợp, bảo vệ file theo chính sách và xóa theo retention đã định. Không đưa nội dung nhạy cảm vào báo cáo chung.

### Allocation khác retained memory

Allocation rate cao không nhất thiết là leak. Một ứng dụng có thể tạo nhiều object tạm rồi thu hồi bình thường. Retained memory cho biết object còn được giữ sau khi không còn được dùng trực tiếp.

- Allocation profile giúp tìm nơi tạo object.
- Heap snapshot giúp thấy object đang tồn tại.
- Retaining path giúp xác định ai đang giữ tham chiếu.
- GC log giúp hiểu hành vi thu hồi và pause.
- Native memory profile giúp điều tra phần không nằm trong managed heap.

Nếu allocation cao nhưng heap sau GC ổn định, vấn đề có thể là áp lực GC hoặc tối ưu hiệu năng chứ không phải leak. Nếu heap sau GC tăng qua chu kỳ và object giữ lại tăng, khả năng leak cao hơn.

### Ví dụ

Một service ghi mỗi request vào map recentRequests. Trong soak test, số key tăng gần tuyến tính với tổng request. Heap dump cho thấy map tĩnh giữ mọi entry và không có eviction. Đây là bằng chứng trực tiếp hơn so với chỉ thấy RSS tăng.

Nếu map là cache có giới hạn nhưng hit ratio giảm, cần phân biệt lỗi chính sách cache với leak. Bản sửa có thể cần TTL, maximum size hoặc xóa entry khi kết thúc request; test hồi quy phải chứng minh size đạt plateau dưới workload tương đương.

## 9. Khoanh vùng connection leak

Connection leak thường được phát hiện qua pool metrics và thời gian giữ kết nối.

### Phân tích pool

Theo dõi đồng thời:
- Maximum pool size.
- Active connection.
- Idle connection.
- Pending borrower/waiter.
- Acquisition latency và timeout.
- Usage/hold duration.
- Connection validation failure.
- Connection bị loại và tạo mới.

Nếu active connection tiến dần tới maximum trong khi request đang xử lý không tăng tương ứng, có thể có connection bị giữ lại. Nếu pending tăng vì query chậm, đó có thể là dependency bottleneck chứ không phải leak. Cần kết hợp stack trace hoặc leak detection của pool để xác định nơi mượn.

### Kiểm tra các đường kết thúc

Tạo các trường hợp:
- Request thành công.
- Query ném exception.
- Transaction rollback.
- Timeout khi chờ database.
- Client cancel khi query đang chạy.
- Response stream chỉ được đọc một phần.
- Retry sau connection reset.
- Worker shutdown trong khi đang giữ connection.

Sau mỗi trường hợp, xác minh connection được trả hoặc loại khỏi pool đúng cách. Đặc biệt kiểm tra khối finally, context manager và các API quản lý resource tự động.

### Ví dụ connection leak

Một handler lấy database connection, chạy query rồi serialize kết quả. Nếu serialize ném exception trước đoạn cleanup, connection bị giữ. Test happy path không phát hiện; test dữ liệu bất thường hoặc response serialization lỗi sẽ làm số active connection tăng qua mỗi lần lặp.

Test cần lặp lại đường lỗi đủ nhiều lần, quan sát active/idle/pending và xác minh pool vẫn còn capacity. Sau bản sửa, chạy cùng workload và so sánh thời gian giữ kết nối.

## 10. Kiểm tra tài nguyên không được thu hồi theo vòng đời

Với mọi tài nguyên, cần xác định vòng đời từ lúc acquire/create tới release/close/cancel. Các đường lỗi cũng phải có cleanup.

### Ma trận vòng đời

| Tài nguyên | Tạo/mượn | Kết thúc bình thường | Đường lỗi cần thử |
|---|---|---|---|
| File | Open/create | Close/delete | Exception, parse failure, cancellation |
| Socket | Connect/accept | Close hoặc return pool | Timeout, reset, peer disconnect |
| Thread/executor | Create/submit | Complete/shutdown | Task exception, service shutdown |
| Timer | Schedule | Cancel/dispose | Owner bị hủy, schedule trùng |
| Subscription | Subscribe | Unsubscribe | Consumer restart, handler failure |
| Lock/semaphore | Acquire | Release | Exception, timeout, owner cancellation |
| Buffer | Allocate/borrow | Release/return pool | Partial read/write, exception |
| Temporary file | Create | Delete | Crash, retry, failed processing |
| Transaction/cursor | Begin/open | Commit/rollback/close | Timeout, deadlock, worker stop |

Một resource lifecycle nên có owner rõ ràng. Nếu resource được chuyển từ component A sang B, phải xác định thời điểm chuyển quyền sở hữu và bên nào chịu trách nhiệm release. Ownership mơ hồ là nguyên nhân phổ biến của leak.

### Shutdown và restart

Kiểm tra service shutdown:
- Ngừng nhận công việc mới.
- Chờ hoặc hủy task đang chạy theo deadline.
- Đóng consumer, subscription và scheduler.
- Trả hoặc đóng connection.
- Đóng file, socket và buffer.
- Shutdown executor/thread pool.
- Ghi lại resource còn tồn tại nếu shutdown không hoàn tất.

Restart có thể che giấu leak vì process mới bắt đầu với bộ nhớ trống. Không dùng restart định kỳ như bằng chứng leak đã được giải quyết. Cần phát hiện xu hướng trong một vòng đời process và kiểm tra cleanup đúng.

## 11. Đặt tiêu chí đạt/rớt cho soak test

Tiêu chí cần dựa trên SLO, giới hạn tài nguyên, đặc tính workload và mức tăng có thể chấp nhận. Không dùng một ngưỡng chung cho mọi dịch vụ.

Một bộ tiêu chí có thể gồm:

| Nhóm | Tiêu chí mẫu | Bằng chứng |
|---|---|---|
| Memory | Heap sau GC đạt plateau; retained object không tăng theo chu kỳ | Heap time series, snapshot/profile |
| Native memory | RSS/native usage nằm trong giới hạn và không có slope bất thường | Process metrics, native profile |
| Connection | Active connection trở về dải dự kiến; không có pending tăng kéo dài | Pool metrics, DB sessions |
| Thread | Thread count đạt plateau; không tăng theo mỗi request/task | Thread metrics/dump |
| File/socket | FD/socket count ổn định và được giải phóng sau idle | OS/process metrics |
| Queue | Backlog age và depth không tăng vô hạn | Queue metrics |
| Service SLI | Success ratio và latency đáp ứng mục tiêu trong toàn cửa sổ | SLI dashboard |
| Recovery | Resource và SLI trở lại dải chấp nhận sau tải/fault | Before/after metrics |
| Correctness | Không mất, trùng hoặc sai dữ liệu vượt giới hạn | Reconciliation, invariant check |

Tiêu chí nên nêu:
- Workload và thời lượng.
- Warm-up và cửa sổ đo.
- Ngưỡng tuyệt đối của từng resource.
- Mức tăng ròng hoặc slope tối đa nếu có cơ sở.
- Thời gian idle/cleanup để kiểm tra thu hồi.
- Điều kiện dừng an toàn.
- Số chu kỳ cần quan sát.
- Cách xử lý metric thiếu hoặc telemetry không đầy đủ.

### Không dùng “bộ nhớ phải về zero”

Ứng dụng đang chạy luôn cần bộ nhớ, thread, kết nối và cache. Mục tiêu là tài nguyên được quản lý trong giới hạn, có plateau phù hợp và không tăng vô hạn theo khối lượng công việc đã hoàn tất.

Ví dụ, pool có thể giữ 20 connection idle sau tải để tái sử dụng; đó không phải leak nếu pool size nằm trong cấu hình, connection được kiểm tra và có thể đóng khi shutdown. Ngược lại, active connection giữ ở mức 20 sau khi không còn request và không có owner rõ ràng có thể là dấu hiệu cần điều tra.

## 12. Điều kiện dừng và an toàn trong kiểm thử dài hạn

Soak test có thể tiêu thụ tài nguyên lâu và làm cạn môi trường nếu leak thật sự xảy ra. Cần định nghĩa stop condition trước khi chạy.

Dừng hoặc giảm tải khi:
- Memory, disk, FD hoặc connection tiến gần giới hạn an toàn.
- GC pause hoặc error ratio vượt ngưỡng.
- Queue age tăng không kiểm soát.
- Service restart hoặc OOM lặp lại.
- Tải thử ảnh hưởng thành phần ngoài phạm vi.
- Telemetry mất dữ liệu đến mức không thể đánh giá.
- Kill switch hoặc cơ chế cleanup không hoạt động.

Khi dừng:
1. Ngừng phát workload mới.
2. Để request/task đang chạy kết thúc hoặc hủy theo deadline.
3. Ghi lại snapshot và timestamp trước khi cleanup nếu an toàn.
4. Gỡ fault nếu có.
5. Đối soát giao dịch và task chưa rõ kết quả.
6. Giải phóng tài nguyên thử theo runbook.
7. Xác minh pool, queue và service đã trở lại trạng thái an toàn.

Không tiếp tục chạy chỉ để thu thêm dữ liệu khi đã chạm ngưỡng có nguy cơ làm hỏng môi trường. Nếu dừng sớm, ghi rõ thời lượng và phạm vi dữ liệu đã thu để giới hạn kết luận.

## 13. Ví dụ thực hành: leak chỉ xuất hiện sau nhiều request lỗi

Giả sử một API xử lý file có các bước: nhận request, mở file tạm, đọc nội dung, ghi metadata vào database và trả kết quả. Trong happy path, file được đóng và connection được trả về pool. Nhưng nếu file bị lỗi định dạng, exception xảy ra trước đoạn cleanup.

### Thiết kế thí nghiệm

- Chuẩn bị dataset có file hợp lệ và file lỗi.
- Ghi baseline về heap, FD count, active/idle connection, thread và throughput.
- Warm-up bằng workload hỗn hợp.
- Lặp chu kỳ 80% file hợp lệ, 20% file lỗi trong thời lượng đã định.
- Sau mỗi chu kỳ, có một khoảng idle ngắn để quan sát resource release.
- Thu thập log lỗi, file ID, request ID và pool metrics.
- Đặt stop condition cho FD, memory, pool wait và error ratio.

### Dấu hiệu quan sát

Sau mỗi chu kỳ, số file descriptor tăng thêm nhưng không giảm trong idle. Connection pool active cũng tăng nhẹ mỗi khi file lỗi được xử lý. Throughput ban đầu không đổi, nhưng sau một thời gian request bắt đầu chờ connection và timeout.

### Khoanh vùng

- File descriptor trace cho thấy file handle còn mở từ nhánh parse failure.
- Pool leak detection chỉ ra connection được mượn ở handler nhưng không trả khi serialization lỗi.
- Heap không tăng đáng kể, nên vấn đề chính không phải memory leak.
- Số task lỗi và FD/connection tăng có tương quan.

### Tiêu chí xác nhận bản sửa

Sau khi cleanup được chuyển vào cơ chế bảo đảm chạy ở mọi đường kết thúc:
- Lặp lại đúng workload và thời lượng.
- FD và active connection đạt plateau.
- Trong idle, tài nguyên tạm trở về dải dự kiến.
- Pending acquisition không tăng.
- Success ratio của file hợp lệ không suy giảm.
- File lỗi được báo đúng và không làm rò rỉ tài nguyên.
- Không có file hoặc transaction chưa rõ kết quả.

Ví dụ này cho thấy leak có thể chỉ xuất hiện trên nhánh exception. Nếu chỉ chạy dữ liệu hợp lệ, kiểm thử dài hạn vẫn có thể bỏ sót lỗi.

## 14. Những sai lầm thường gặp

**Kết luận leak chỉ từ RSS tăng.** Runtime có thể giữ vùng nhớ đã cấp phát. Kiểm tra heap sau GC, retained object và native memory riêng.

**Coi cache tăng là leak.** Xác minh giới hạn, TTL, eviction và plateau trước khi kết luận.

**Chỉ chạy happy path.** Leak thường xuất hiện khi exception, timeout, retry hoặc cancellation. Bao phủ các đường kết thúc khác nhau.

**Chỉ đo đầu và cuối bài test.** Có thể bỏ qua thời điểm leak bắt đầu hoặc chu kỳ tài nguyên tăng. Thu thập time series và marker theo chu kỳ.

**Không có khoảng idle.** Nếu workload chạy liên tục, khó biết tài nguyên có được thu hồi sau khi công việc kết thúc. Thêm giai đoạn idle có kiểm soát.

**Restart process để làm sạch số liệu.** Restart che giấu xu hướng và không chứng minh vòng đời resource đã đúng. Đo trong cùng process đủ lâu.

**Tăng pool size để che connection leak.** Pool lớn hơn chỉ kéo dài thời gian tới khi cạn và có thể tăng áp lực lên database. Tìm nơi giữ connection và sửa lifecycle.

**Không phân biệt leak với capacity bottleneck.** Connection active cao có thể do query chậm; queue tăng có thể do thiếu worker. Đối chiếu owner, hold time, throughput và dependency latency.

**Không lưu snapshot và cấu hình.** Không thể so sánh trước/sau hoặc tái lập nguyên nhân. Gắn mọi bằng chứng với Experiment ID và phiên bản.

**Dọn dữ liệu trước khi điều tra.** Xóa file hoặc reset pool quá sớm có thể làm mất bằng chứng. Chụp thông tin cần thiết trước cleanup nếu an toàn và được phép.

## 15. Checklist phát hiện leak trong chạy dài hạn

- [ ] Định nghĩa memory leak, connection leak và các resource leak liên quan tới hệ thống.
- [ ] Phân biệt leak với warm-up, cache, buffer pool và tăng trưởng dữ liệu hợp lệ.
- [ ] Ghi baseline của heap, RSS/native memory, connection, thread, FD, socket và queue.
- [ ] Workload bao phủ success, exception, timeout, retry, cancellation và shutdown.
- [ ] Thời lượng và số chu kỳ phù hợp với tốc độ tích lũy cần phát hiện.
- [ ] Có giai đoạn warm-up, steady workload và idle/cleanup.
- [ ] Theo dõi time series, mức tăng ròng và slope theo chu kỳ.
- [ ] Kiểm tra heap sau GC, retained object và native memory riêng.
- [ ] Theo dõi active/idle/pending connection và hold duration.
- [ ] Kiểm tra file, socket, thread, timer, subscription, buffer và temporary file.
- [ ] Có điều kiện dừng khi resource hoặc SLI vượt ngưỡng an toàn.
- [ ] Bằng chứng chẩn đoán được lưu an toàn và gắn với Experiment ID.
- [ ] Bản sửa được kiểm tra lại bằng cùng workload và điều kiện.
- [ ] Sau cleanup, resource đạt plateau hoặc trở về desired range.
- [ ] Không còn giao dịch, task hoặc file thử chưa rõ trạng thái.

Phát hiện memory leak, connection leak và tài nguyên không được thu hồi đòi hỏi quan sát vòng đời tài nguyên qua nhiều chu kỳ, không chỉ kiểm tra một request. Khi workload đại diện được lặp lại, tài nguyên được đo theo thời gian, các nhánh lỗi cũng được thực thi và kết quả được đối chiếu sau idle, nhóm có thể xác định leak sớm, phân biệt nó với sử dụng hợp lệ và chứng minh bản sửa đã khôi phục hành vi ổn định trong kiểm thử dài hạn.
