# Phân biệt đồng bộ, bất đồng bộ, chặn và không chặn

## 1. Vì sao cần tách bốn khái niệm?

Một chương trình có thể đọc tệp, gửi yêu cầu mạng, truy vấn database hoặc xử lý một tác vụ tính toán. Khi gọi một thao tác, có hai câu hỏi khác nhau:

- **Luồng điều khiển và cách nhận kết quả:** bên gọi có phải hoàn tất thao tác trước khi tiếp tục hay có thể khởi chạy công việc rồi nhận thông báo/kết quả sau?
- **Hành vi chờ của lời gọi hiện tại:** lời gọi có giữ thread hoặc luồng thực thi tại chỗ cho tới khi điều kiện hoàn tất hay trả quyền điều khiển ngay?

Hai câu hỏi này tương ứng với hai cặp khái niệm:

- **Đồng bộ (synchronous) / bất đồng bộ (asynchronous):** mô tả cách tổ chức thao tác và hoàn tất công việc đối với bên gọi.
- **Chặn (blocking) / không chặn (non-blocking):** mô tả liệu lời gọi hiện tại có phải chờ tại chỗ hay có thể trả quyền điều khiển ngay.

Bài học thuộc chương **Bất đồng bộ** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các khái niệm áp dụng cho API hệ điều hành, I/O, runtime native, máy ảo, event loop, worker pool, dịch vụ và hệ thống xử lý tác vụ.

**Ý chính:** synchronous/asynchronous và blocking/non-blocking là hai trục cần phân biệt. Một thao tác bất đồng bộ có thể được chờ bằng một lời gọi blocking; một API non-blocking có thể yêu cầu bên gọi tự thử lại hoặc kiểm tra trạng thái. Asynchronous không đồng nghĩa với parallel, còn non-blocking không có nghĩa thao tác đã hoàn tất.

## 2. Đồng bộ (synchronous) là gì?

Một thao tác **synchronous** có quan hệ hoàn tất trực tiếp với luồng điều khiển của bên gọi: bên gọi thực hiện thao tác và nhận kết quả/trạng thái hoàn tất theo cách tuần tự của lời gọi đó trước khi đi tiếp qua điểm sử dụng kết quả.

Ví dụ khái niệm:

    result = read_file(path)
    process(result)

Theo hợp đồng synchronous, lời gọi đọc tệp trả kết quả của thao tác đọc cho bên gọi; chương trình sử dụng kết quả sau khi lời gọi trả về.

Synchronous không nhất thiết có nghĩa toàn bộ ứng dụng chỉ làm một việc. Một chương trình có nhiều thread có thể thực hiện nhiều lời gọi synchronous cùng lúc trên các thread khác nhau. Từ này mô tả quan hệ giữa **lời gọi cụ thể và bên gọi**, không mô tả toàn bộ hệ thống.

### Đặc điểm

- Luồng điều khiển thường dễ đọc theo thứ tự gọi rồi nhận kết quả.
- Lỗi của thao tác thường được trả về trực tiếp hoặc phát sinh trong chính lời gọi.
- Bên gọi thường biết kết quả tại điểm lời gọi hoàn tất.
- Nếu thao tác phải chờ tài nguyên, lời gọi có thể chặn thread cho tới khi hoàn tất.

Điểm cuối là một khả năng phổ biến, không phải định nghĩa của synchronous. Một thao tác synchronous cũng có thể non-blocking nếu nó trả ngay trạng thái «chưa sẵn sàng» thay vì chờ.

## 3. Bất đồng bộ (asynchronous) là gì?

Một thao tác **asynchronous** cho phép bên gọi khởi tạo công việc và tiếp tục luồng điều khiển trước khi công việc đó hoàn tất. Kết quả hoặc trạng thái hoàn tất được cung cấp sau thông qua callback, event, future, promise, task, completion queue hoặc một cơ chế tương đương.

Ví dụ khái niệm:

    operation = start_read_file_async(path)
    do_other_work()
    result = await_completion(operation)
    process(result)

Lời gọi khởi tạo trả về một đại diện cho công việc đang diễn ra. Chương trình có thể làm việc khác rồi chờ hoặc nhận kết quả khi công việc hoàn tất.

### Đặc điểm

- Tách thời điểm khởi tạo khỏi thời điểm hoàn tất.
- Có thể quản lý nhiều thao tác đang chờ mà không cần giữ một thread bị block cho mỗi thao tác.
- Kết quả/lỗi được truyền qua một kênh hoàn tất riêng.
- Cần quản lý trạng thái, cancellation, timeout và vòng đời dữ liệu trong lúc thao tác đang chạy.

Asynchronous mô tả **cách phối hợp với công việc chưa hoàn tất**, không nói rằng công việc phải chạy trên một thread khác hoặc trên nhiều core.

## 4. Chặn (blocking) là gì?

Một lời gọi **blocking** không trả quyền điều khiển cho bên gọi cho tới khi một điều kiện nhất định được đáp ứng. Điều kiện đó có thể là thao tác hoàn tất, dữ liệu sẵn sàng, lock được cấp hoặc sự kiện xảy ra.

Ví dụ:

    data = blocking_read(socket)
    process(data)

Nếu chưa có dữ liệu, thread gọi có thể bị đưa vào trạng thái chờ. Nó không tiếp tục thực hiện câu lệnh sau lời gọi cho tới khi lời gọi trả về.

Blocking thường được nói ở cấp **thread hoặc luồng thực thi đang gọi**. Nếu một thread bị block, các thread khác trong process vẫn có thể tiếp tục chạy.

### Blocking không nhất thiết tiêu thụ CPU liên tục

Một thread đang chờ I/O hoặc condition thường được hệ điều hành đưa vào trạng thái ngủ/chờ và không chiếm một core để chạy vòng lặp liên tục. Tuy nhiên, nó vẫn giữ tài nguyên như stack, trạng thái thread và có thể giữ các lock hoặc đối tượng liên quan.

## 5. Không chặn (non-blocking) là gì?

Một lời gọi **non-blocking** trả quyền điều khiển ngay nếu điều kiện hoàn tất chưa sẵn sàng, thay vì chờ tại chỗ. Kết quả có thể là:

- Một phần dữ liệu đã sẵn sàng.
- Trạng thái «hiện chưa thể thực hiện».
- Một mã cho biết cần thử lại.
- Một handle hoặc trạng thái để tiếp tục theo dõi.

Ví dụ khái niệm:

    result = try_read_nonblocking(socket)
    if result == WOULD_BLOCK:
        do_other_work()
    else:
        process(result.data)

Non-blocking không có nghĩa thao tác luôn thành công ngay, không có độ trễ, hoặc không tiêu tốn tài nguyên. Nó chỉ nói lời gọi không giữ bên gọi chờ cho tới khi điều kiện chưa sẵn sàng được đáp ứng.

### Tránh busy waiting

Một chương trình có thể gọi non-blocking liên tục trong vòng lặp:

    while not ready:
        result = try_read_nonblocking(socket)

Nếu không có pause, event notification hoặc cơ chế chờ phù hợp, vòng lặp có thể tiêu thụ CPU để kiểm tra trạng thái liên tục. Đây là **busy waiting**. Non-blocking nên được kết hợp với polling có kiểm soát, readiness notification, event loop hoặc backoff phù hợp.

## 6. Hai trục độc lập: đồng bộ/bất đồng bộ và chặn/không chặn

Hai cặp khái niệm không phải hai cách gọi cho cùng một thứ. Có thể phân tích chúng bằng hai câu hỏi:

| Trục | Câu hỏi |
| --- | --- |
| **Synchronous / asynchronous** | Kết quả gắn với lời gọi hiện tại hay được hoàn tất/quan sát qua một cơ chế riêng sau khi khởi chạy? |
| **Blocking / non-blocking** | Lời gọi hiện tại có chờ tại chỗ hay trả quyền điều khiển ngay khi chưa thể hoàn tất? |

### Ma trận khái niệm

| Tổ hợp | Hành vi | Ví dụ |
| --- | --- | --- |
| **Synchronous + blocking** | Lời gọi chờ thao tác hoàn tất rồi trả kết quả trực tiếp | Đọc tệp bằng API synchronous thông thường |
| **Synchronous + non-blocking** | Lời gọi trả ngay kết quả hiện có hoặc trạng thái chưa sẵn sàng; bên gọi tự quyết định thử lại | Đọc socket ở chế độ non-blocking và nhận WOULD_BLOCK |
| **Asynchronous + non-blocking** | Khởi chạy thao tác, trả handle/future; nhận thông báo/kết quả sau | Submit I/O async rồi tiếp tục xử lý công việc khác |
| **Asynchronous + blocking wait** | Thao tác đã được khởi chạy theo mô hình async, nhưng bên gọi dùng wait/get/join để chờ hoàn tất | Submit task rồi gọi wait hoặc lấy kết quả theo cách blocking |

Ô cuối cần đọc đúng cấp độ: **công việc được khởi chạy bất đồng bộ**, nhưng lời gọi chờ kết quả lại chặn thread hiện tại. Một API có thể cung cấp thao tác async và đồng thời cung cấp một hàm wait blocking trên future của thao tác đó.

Không phải mọi thư viện đều đặt tên hoặc phân loại API theo cùng cách. Hãy xác định hành vi của lời gọi cụ thể, đối tượng công việc và thread đang chờ.

## 7. Sơ đồ so sánh luồng điều khiển

### Synchronous blocking

    Caller:  start ───── wait for operation ───── result ── continue
    Worker:             perform operation

Bên gọi không tiếp tục qua điểm sử dụng kết quả cho tới khi thao tác trả về.

### Asynchronous non-blocking

    Caller:  start ── receive handle ── other work ── completion handler
    I/O:             ───────── perform operation ───── complete

Bên gọi có thể làm công việc khác trong lúc thao tác đang được xử lý.

### Async nhưng chờ blocking

    Caller:  submit async ── wait/get ─────────────── result ── continue
    Task:                 queued ── execute ── complete

Task có thể chạy ở nơi khác, nhưng thread gọi wait/get vẫn bị chặn cho tới khi có kết quả.

## 8. Ví dụ đọc tệp theo bốn cách

Giả sử ứng dụng cần đọc một tệp:

| Cách | Hành vi |
| --- | --- |
| Synchronous blocking | Gọi read; thread chờ dữ liệu/hoàn tất; nhận số byte hoặc lỗi khi lời gọi trả về |
| Synchronous non-blocking | Gọi read; nếu chưa có dữ liệu thì nhận trạng thái chưa sẵn sàng và tự thử lại sau |
| Asynchronous non-blocking | Đăng ký yêu cầu đọc; nhận handle/future; runtime/hệ điều hành báo khi hoàn tất |
| Async rồi blocking wait | Đăng ký yêu cầu đọc; gọi wait/get và chặn thread hiện tại cho tới khi kết quả có sẵn |

Lưu ý: API file asynchronous có thể được hiện thực bằng I/O native, completion port, thread pool hoặc một cơ chế khác. Tên «async» mô tả hợp đồng bên gọi nhìn thấy; nó không nhất thiết tiết lộ cách hiện thực bên dưới.

## 9. Blocking là thuộc tính của lời gọi, không phải của toàn ứng dụng

Giả sử một server có 20 worker thread. Một worker gọi database theo cách blocking và chờ 100 ms. Trong khoảng đó:

- Worker đang chờ không xử lý request khác.
- 19 worker còn lại vẫn có thể chạy.
- Event loop hoặc thread điều phối khác vẫn có thể nhận sự kiện.
- Nếu tất cả worker cùng bị block, hàng đợi có thể tăng và server không còn worker để nhận việc.

Vì vậy, khi đánh giá blocking, cần hỏi **thread nào bị chặn, trong bao lâu, và còn bao nhiêu đơn vị thực thi sẵn sàng**.

## 10. Async không đồng nghĩa với chạy song song

Một event loop đơn có thể quản lý hàng nghìn thao tác I/O đang chờ. Callback của chúng được thực thi lần lượt trên cùng một thread khi sự kiện hoàn tất. Đây là concurrency bất đồng bộ, nhưng không có nghĩa mọi callback CPU chạy song song.

Ngược lại, hai thread có thể gọi API synchronous trên hai core và thực thi cùng thời điểm. Đó là parallelism dù mỗi lời gọi riêng vẫn synchronous.

| Khái niệm | Trả lời câu hỏi |
| --- | --- |
| **Synchronous / asynchronous** | Cách bên gọi phối hợp với thời điểm hoàn tất |
| **Blocking / non-blocking** | Lời gọi hiện tại có phải chờ tại chỗ không |
| **Concurrency** | Nhiều công việc có thể cùng tiến triển ra sao |
| **Parallelism** | Nhiều phần việc có thực sự chạy cùng thời điểm không |

Không nên suy ra parallelism từ việc có callback, future, async keyword hoặc nhiều task đang tồn tại.

## 11. Event loop và asynchronous execution

**Event loop** là vòng lặp nhận sự kiện, xác định công việc nào sẵn sàng và thực thi callback hoặc tiếp tục task tương ứng.

Mô hình khái niệm:

    while event_loop_is_running:
        events = wait_for_events()
        for event in events:
            dispatch_callback_or_resume_task(event)

Event loop có thể chờ hệ điều hành báo socket, timer hoặc I/O đã sẵn sàng. Khi một sự kiện tới, nó chạy callback hoặc tiếp tục task đang chờ.

### Event loop có thể bị block

Nếu callback thực hiện tính toán CPU dài hoặc gọi API blocking, event loop không thể xử lý sự kiện khác trên cùng thread trong thời gian đó. Một thao tác blocking duy nhất có thể làm chậm nhiều kết nối hoặc timer.

Các hướng xử lý:

- Chuyển công việc blocking/CPU-bound sang worker pool.
- Chia công việc thành batch nhỏ và nhường quyền phù hợp.
- Dùng API async thực sự cho I/O nếu runtime hỗ trợ.
- Giới hạn thời gian callback chạy trên event loop.

## 12. Callback, future, promise và task

Đây là các cách biểu diễn công việc chưa hoàn tất và thông báo kết quả:

| Cơ chế | Vai trò |
| --- | --- |
| **Callback** | Hàm được gọi khi thao tác hoàn tất hoặc có sự kiện |
| **Future** | Đối tượng đại diện cho kết quả có thể có trong tương lai; bên gọi có thể đăng ký tiếp tục hoặc chờ |
| **Promise** | Thành phần có quyền hoàn tất một future bằng kết quả hoặc lỗi |
| **Task** | Đơn vị công việc có thể được scheduler/runtime lập lịch và theo dõi |
| **Completion event/queue** | Thông báo một hoặc nhiều thao tác đã hoàn tất |

Một số hệ thống gộp promise và future; hệ thống khác phân biệt quyền hoàn tất và quyền quan sát kết quả.

### Completion có thể xảy ra sớm

Một thao tác được cung cấp qua API async vẫn có thể hoàn tất ngay lập tức, ví dụ dữ liệu đã có trong cache hoặc kết quả được tính sẵn. Bên gọi cần tuân theo hợp đồng API, không giả định callback luôn chạy sau khi hàm khởi tạo trả về hoặc luôn chạy trên thread khác.

## 13. Await: chờ task mà không nhất thiết block thread

Một biểu thức như `await` thường biểu thị rằng task hiện tại cần kết quả trước khi tiếp tục. Nhưng việc chờ này không nhất thiết giữ thread hệ điều hành ở trạng thái blocking.

Trong một runtime async phổ biến:

1. Task chạy tới điểm await.
2. Nếu kết quả chưa sẵn sàng, runtime lưu trạng thái tiếp tục (continuation).
3. Task nhường quyền điều khiển cho scheduler/event loop.
4. Thread có thể chạy task khác.
5. Khi thao tác hoàn tất, runtime đưa continuation trở lại hàng đợi.
6. Task tiếp tục từ vị trí sau await.

Đây là **suspension của task/coroutine**, khác với việc thread bị block tại một lời gọi chờ đồng bộ.

### Nhưng await không luôn bảo đảm non-blocking

Nếu một API bên dưới thực hiện công việc blocking trên chính thread đang chạy, hoặc runtime dùng một bridge đồng bộ, thread vẫn có thể bị chặn. Cần xem API được await có thực sự trả quyền cho scheduler hay chỉ bọc một lời gọi blocking.

## 14. Asynchronous I/O và readiness/completion

Có hai mô hình I/O thường gặp:

- **Readiness-based:** hệ thống báo rằng socket/tài nguyên có khả năng thực hiện thao tác mà không block; ứng dụng sau đó gọi read/write non-blocking.
- **Completion-based:** ứng dụng đăng ký yêu cầu I/O; hệ thống báo khi thao tác đã hoàn tất và cung cấp kết quả.

| Mô hình | Thông báo có nghĩa gì? | Bên gọi làm gì tiếp? |
| --- | --- | --- |
| **Readiness** | Tài nguyên có thể sẵn sàng cho thao tác | Thực hiện read/write non-blocking; có thể cần thử lại nếu chỉ một phần dữ liệu sẵn sàng |
| **Completion** | Yêu cầu I/O đã hoàn tất hoặc thất bại | Đọc kết quả/số byte/lỗi từ completion notification |

Hai mô hình không giống nhau. Readiness notification không nhất thiết nói toàn bộ yêu cầu đã hoàn tất; completion notification thường gắn với một yêu cầu cụ thể đã kết thúc.

## 15. Asynchronous có thể dùng thread pool bên dưới

Một API async không nhất thiết dựa trên I/O bất đồng bộ native của hệ điều hành. Một runtime có thể:

1. Nhận yêu cầu async từ bên gọi.
2. Đưa một công việc blocking vào worker pool.
3. Worker thực hiện lời gọi blocking.
4. Khi worker hoàn tất, runtime phát completion để tiếp tục task/callback.

Bên gọi vẫn quan sát API async và không bị block trong lúc chờ, nhưng một worker thread đang bị giữ cho thao tác blocking đó.

Điều này có thể là giải pháp tương thích hữu ích cho thư viện cũ, nhưng nếu có quá nhiều thao tác blocking, worker pool có thể cạn thread và làm các task khác chờ.

## 16. CPU-bound và I/O-bound: chọn cách thực thi phù hợp

| Workload | Đặc điểm | Cách tổ chức thường phù hợp |
| --- | --- | --- |
| **I/O-bound** | Phần lớn thời gian chờ network, disk, database hoặc thiết bị | Async I/O, event loop, non-blocking I/O hoặc worker pool có giới hạn |
| **CPU-bound** | Phần lớn thời gian dùng CPU để tính toán | Worker pool, chia task và parallelism trên nhiều core nếu công việc chia được |
| **Mixed workload** | Vừa chờ I/O vừa xử lý tính toán | Async cho I/O, chuyển phần CPU-bound sang worker phù hợp |

Async thường giúp quản lý hiệu quả nhiều thao tác I/O đang chờ; nó không tự làm phép tính CPU hoàn tất nhanh hơn. Nếu callback CPU chạy quá lâu trên event loop, async có thể làm toàn bộ loop kém phản hồi.

## 17. Chi phí của blocking và non-blocking

### Blocking

Ưu điểm:

- Luồng điều khiển đơn giản, dễ đọc theo trình tự.
- Lỗi và kết quả thường được xử lý ngay tại điểm gọi.
- Phù hợp với worker có giới hạn và công việc blocking có thời lượng dự đoán được.

Đánh đổi:

- Thread bị giữ trong lúc chờ.
- Quá nhiều thao tác chờ có thể cần nhiều thread.
- Có thể giữ lock hoặc tài nguyên trong thời gian chờ nếu thiết kế không cẩn thận.
- Một lời gọi blocking trên event loop có thể làm chậm mọi task trên loop.

### Non-blocking/asynchronous

Ưu điểm:

- Thread gọi có thể làm việc khác trong lúc thao tác chưa sẵn sàng.
- Có thể quản lý nhiều hoạt động I/O với ít thread hơn.
- Tách thời điểm khởi chạy và hoàn tất, hỗ trợ pipeline và phối hợp sự kiện.

Đánh đổi:

- Cần quản lý trạng thái và đường hoàn tất.
- Lỗi có thể xuất hiện ở thời điểm khác với lúc khởi tạo.
- Cancellation, timeout và vòng đời dữ liệu phức tạp hơn.
- Có thể cần queue, callback, continuation và scheduler.
- Nếu thiếu giới hạn, số thao tác đang chờ có thể tăng quá mức.

## 18. Lỗi và ngoại lệ trong thao tác bất đồng bộ

Với lời gọi synchronous, lỗi thường được trả về hoặc phát sinh ngay trong lời gọi. Với thao tác async, khởi tạo thành công không có nghĩa công việc cuối cùng sẽ thành công.

Một thao tác async có thể:

- Khởi chạy thành công rồi hoàn tất với kết quả.
- Khởi chạy thành công nhưng thất bại sau đó.
- Bị timeout hoặc cancellation.
- Không thể khởi chạy ngay vì thiếu tài nguyên.
- Hoàn tất trước khi bên gọi đăng ký callback, tùy API.

Do đó, cần xử lý lỗi ở **điểm nhận completion/result**, không chỉ kiểm tra kết quả khởi tạo.

Ví dụ:

    operation = start_operation_async()
    try:
        result = await_completion(operation)
        process(result)
    catch error:
        handle_operation_failure(error)

Pseudocode minh họa nơi xử lý lỗi hoàn tất. Cú pháp và cách truyền exception phụ thuộc runtime.

## 19. Cancellation và timeout

Một thao tác bất đồng bộ có thể tồn tại lâu hơn nhu cầu của bên gọi. Ví dụ người dùng đóng màn hình, request bị hủy hoặc thời hạn xử lý đã hết.

### Cancellation

Cancellation thường là một yêu cầu để thao tác dừng hoặc không tiếp tục công việc không còn cần thiết. Nó có thể:

- Dừng trước khi bắt đầu.
- Dừng tại một điểm kiểm tra cancellation.
- Hủy I/O nếu API/hệ điều hành hỗ trợ.
- Ngăn continuation tiếp tục cập nhật trạng thái.
- Không thể dừng ngay một thao tác native hoặc bên ngoài đã không hỗ trợ cancellation.

Không nên giả định hủy task đồng nghĩa mọi tác động bên ngoài đã được hoàn tác. Ví dụ, một yêu cầu thanh toán có thể đã được server xử lý dù client hủy chờ kết quả.

### Timeout

Timeout giới hạn thời gian chờ hoặc thời gian công việc được phép tiếp tục. Khi timeout, hệ thống cần xác định:

- Chỉ ngừng chờ hay thực sự yêu cầu hủy công việc?
- Kết quả có thể tới muộn không?
- Có cần bỏ qua completion đến sau timeout không?
- Có thể retry an toàn không?

Với thao tác có tác động bên ngoài, cần idempotency hoặc mã giao dịch để tránh thực hiện trùng khi retry.

## 20. Vòng đời dữ liệu trong thao tác async

Vì thao tác async có thể hoàn tất sau khi hàm khởi tạo đã trả về, dữ liệu mà thao tác sử dụng phải còn hợp lệ trong suốt thời gian cần thiết.

Ví dụ:

    function send_async():
        buffer = create_temporary_buffer()
        start_network_send_async(buffer)
        destroy(buffer)

Nếu API chỉ mượn buffer cho tới khi gửi hoàn tất, việc hủy buffer ngay sau khi khởi tạo có thể gây use-after-free hoặc dữ liệu bị thay đổi trước khi gửi xong.

Cần đọc hợp đồng API:

- API có sao chép dữ liệu trước khi trả về không?
- Bên gọi phải giữ buffer tới completion không?
- Quyền sở hữu có được chuyển cho runtime không?
- Khi cancellation, ai giải phóng buffer?
- Callback có thể giữ tham chiếu tới object nào?

Vòng đời của request, buffer, callback và task phải được phối hợp rõ ràng.

## 21. Ordering: khởi chạy trước không bảo đảm hoàn tất trước

Hai thao tác async được khởi chạy theo thứ tự A rồi B không nhất thiết hoàn tất theo thứ tự đó:

    start_async(A)
    start_async(B)

Nếu B có dữ liệu sẵn trong cache còn A phải chờ network, B có thể hoàn tất trước A. Nếu kết quả cần được áp dụng theo thứ tự, chương trình phải tạo dependency hoặc tuần tự hóa việc xử lý.

Các cách phối hợp:

- Chờ A hoàn tất rồi mới khởi chạy B.
- Khởi chạy cả hai nhưng gom kết quả theo thứ tự yêu cầu.
- Gắn sequence number/version và từ chối kết quả cũ.
- Dùng queue tuần tự cho các cập nhật cần thứ tự.
- Dùng transaction hoặc optimistic concurrency control nếu trạng thái bền vững được chia sẻ.

Không dựa vào thứ tự gọi hàm để suy ra thứ tự completion.

## 22. Backpressure và giới hạn số thao tác đang chờ

Async giúp khởi chạy nhiều thao tác mà không block thread gọi, nhưng điều đó có thể khiến số công việc đang chờ tăng nhanh hơn khả năng hoàn tất.

Ví dụ, producer gửi 10.000 yêu cầu mạng mỗi giây trong khi dịch vụ đích chỉ xử lý được 2.000 yêu cầu mỗi giây. Queue và các object đại diện cho request sẽ tích lũy, làm tăng memory footprint và latency.

Các biện pháp:

- Giới hạn số thao tác đang in-flight.
- Dùng bounded queue.
- Áp dụng backpressure để producer chờ hoặc giảm tốc.
- Giới hạn concurrency theo dịch vụ đích hoặc connection pool.
- Đặt timeout và chính sách retry có giới hạn.
- Từ chối sớm hoặc trả trạng thái quá tải khi không còn capacity.

Non-blocking không có nghĩa tài nguyên là vô hạn. Cần kiểm soát cả số task, buffer, socket, connection và callback đang tồn tại.

## 23. Structured concurrency và quản lý task con

Khi một công việc tạo ra nhiều task con, cần biết ai chịu trách nhiệm chờ, hủy và xử lý lỗi của chúng.

**Structured concurrency** là cách tổ chức vòng đời task theo phạm vi cha-con:

- Task cha tạo các task con trong một scope.
- Scope xác định khi nào task cha được xem là hoàn tất.
- Lỗi của task con được truyền theo quy tắc rõ ràng.
- Khi scope kết thúc hoặc bị hủy, các task con được chờ hoặc yêu cầu dừng theo hợp đồng.

Mô hình này giúp tránh task «mồ côi» tiếp tục chạy sau khi request hoặc component đã kết thúc. Không phải runtime nào cũng cung cấp structured concurrency tích hợp; có thể cần xây bằng task group, cancellation token hoặc supervisor.

## 24. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng phòng tránh |
| --- | --- | --- |
| Gọi blocking API trên event loop | Các task khác trên loop bị trì hoãn | Chuyển sang async API hoặc worker pool |
| Poll non-blocking liên tục | Busy waiting, CPU tăng | Dùng event notification, backoff hoặc chờ có kiểm soát |
| Async không giới hạn | Queue và số thao tác in-flight tăng vô hạn | Bounded queue, concurrency limit, backpressure |
| Không xử lý lỗi completion | Lỗi xảy ra sau khởi tạo bị bỏ sót | Xử lý exception/result tại await hoặc completion handler |
| Hủy task nhưng không quản lý side effect | Kết quả bên ngoài vẫn có thể được commit | Thiết kế cancellation contract, idempotency và compensation |
| Giải phóng buffer quá sớm | Use-after-free hoặc dữ liệu không hợp lệ | Giữ buffer tới completion hoặc dùng API sao chép/chuyển ownership |
| Giả định completion theo thứ tự khởi chạy | Cập nhật trạng thái sai thứ tự | Dependency, sequence/version hoặc serialization |
| Dùng async wrapper quanh blocking mà không giới hạn pool | Worker pool bị cạn | Giới hạn concurrency và theo dõi pool saturation |
| Không thu hồi callback/listener | Retention và callback sau khi component đóng | Hủy subscription và quản lý vòng đời |

## 25. Cách chọn mô hình cho từng loại công việc

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Script nhỏ, đọc một tệp cục bộ | Synchronous blocking | Đơn giản, ít công việc chờ đồng thời |
| Server giữ nhiều kết nối mạng | Async I/O hoặc non-blocking I/O với event loop | Quản lý nhiều thao tác chờ mà không cần thread riêng cho từng kết nối |
| Thư viện cũ chỉ có API blocking | Worker pool có giới hạn | Cách ly thời gian chờ khỏi event loop |
| Tính toán CPU dài | Worker pool/parallel tasks | Dùng nhiều core nếu công việc chia được |
| Cần kiểm tra trạng thái socket theo readiness | Non-blocking I/O kết hợp event notification | Tránh block thread khi socket chưa sẵn sàng |
| Cần gọi một thao tác async trong mã synchronous | Chờ future/task chỉ tại ranh giới phù hợp | Dễ tích hợp nhưng thread gọi sẽ bị block |
| Pipeline nhiều bước I/O | Async orchestration và dependency rõ ràng | Chồng lấp thời gian chờ, phối hợp kết quả |

Không có lựa chọn tốt nhất cho mọi hệ thống. Hãy xét số thao tác đồng thời, thời gian chờ, tải CPU, giới hạn worker, tài nguyên downstream và độ phức tạp vòng đời.

## 26. Đo lường và chẩn đoán

Để đánh giá mô hình thực thi, theo dõi:

| Metric | Điều cần biết |
| --- | --- |
| **In-flight operations** | Có bao nhiêu thao tác đang chờ hoặc đang chạy? |
| **Completion latency** | Từ lúc khởi chạy tới lúc hoàn tất mất bao lâu? |
| **Thread blocked time** | Thread bị chặn bao lâu và ở API nào? |
| **Event-loop lag** | Event loop bị trễ bao lâu so với thời điểm cần xử lý sự kiện? |
| **Worker pool queue depth** | Có bao nhiêu công việc chờ worker? |
| **Worker utilization** | Worker bận, rảnh hay bị block? |
| **Timeout/cancellation rate** | Bao nhiêu thao tác hết hạn hoặc bị hủy? |
| **Queue depth/age** | Backlog tăng tới đâu và công việc cũ nhất chờ bao lâu? |
| **CPU utilization** | Thời gian đang dùng cho tính toán, polling hay GC? |
| **Memory footprint** | Task, buffer và callback đang giữ bao nhiêu bộ nhớ? |

### Một số mẫu dấu hiệu

- Event-loop lag cao trong khi CPU của loop cao: có thể callback CPU-bound hoặc blocking API đang chạy trên loop.
- Worker pool queue tăng và worker đều bận: capacity thấp hơn tốc độ tạo công việc.
- Thread blocked time cao: kiểm tra I/O, lock và synchronous wait.
- In-flight count tăng nhưng completion rate không đổi: cần backpressure hoặc điều tra downstream.
- CPU cao với nhiều non-blocking retry: có thể busy waiting hoặc polling quá dày.

Nên đối chiếu metric runtime với latency của database, network và dịch vụ ngoài; không quy mọi chậm trễ cho async framework.

## 27. Ví dụ vận dụng: API tổng hợp dữ liệu

Một API cần lấy hồ sơ người dùng, lịch sử đơn hàng và trạng thái giao hàng từ ba dịch vụ:

1. Nhận request.
2. Gửi ba yêu cầu I/O.
3. Chờ cả ba kết quả.
4. Kết hợp dữ liệu và trả response.

### Cách tuần tự synchronous

    profile = read_profile(user_id)
    orders = read_orders(user_id)
    delivery = read_delivery_status(user_id)
    return combine(profile, orders, delivery)

Nếu ba thao tác độc lập và mỗi thao tác mất 100 ms, tổng thời gian chờ có thể gần 300 ms (chưa tính overhead).

### Cách khởi chạy async cùng lúc

    profile_task = read_profile_async(user_id)
    orders_task = read_orders_async(user_id)
    delivery_task = read_delivery_status_async(user_id)

    profile = await profile_task
    orders = await orders_task
    delivery = await delivery_task

    return combine(profile, orders, delivery)

Nếu ba thao tác thực sự chồng lấp và downstream có capacity, thời gian chờ lý tưởng có thể gần thời gian của thao tác chậm nhất thay vì tổng ba thời gian. Đây là concurrency của I/O; không nhất thiết ba đoạn tính toán CPU chạy song song.

### Những điều vẫn cần xử lý

- Nếu một yêu cầu thất bại, API trả lỗi hay dùng dữ liệu một phần?
- Nếu client hủy request, ba thao tác con có được yêu cầu hủy không?
- Nếu một dịch vụ chậm, timeout có áp dụng riêng hay chung?
- Có giới hạn số request tổng hợp đang in-flight không?
- Kết quả từ các dịch vụ có cần cùng một phiên bản dữ liệu không?

## 28. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Synchronous luôn blocking.» | Có API synchronous non-blocking trả ngay trạng thái chưa sẵn sàng. |
| «Asynchronous luôn non-blocking ở mọi điểm.» | Caller có thể gọi wait/get/join và block thread để chờ thao tác async. |
| «Non-blocking nghĩa là thao tác đã hoàn tất.» | Lời gọi có thể trả trạng thái chưa sẵn sàng hoặc dữ liệu một phần. |
| «Async nghĩa là chạy trên thread khác.» | Runtime có thể tiếp tục task trên cùng event loop hoặc dùng thread pool; API contract mới quyết định cách phối hợp. |
| «Async tự làm CPU-bound nhanh hơn.» | Async chủ yếu giúp quản lý chờ; CPU-bound cần chia việc và parallelism nếu có lợi. |
| «Một thread bị block thì cả process dừng.» | Các thread khác trong process vẫn có thể tiếp tục. |
| «Await luôn block thread.» | Await thường có thể suspend task và nhường thread cho scheduler, nhưng phụ thuộc API/runtime. |
| «Mọi API async đều dùng I/O native.» | Một số runtime bọc blocking operation trong worker pool. |
| «Khởi chạy A trước B nghĩa A hoàn tất trước.» | Completion order có thể khác initiation order. |
| «Cancellation bảo đảm side effect đã được hoàn tác.» | Thao tác bên ngoài có thể đã hoàn tất; cần contract, idempotency hoặc compensation. |
| «Non-blocking polling liên tục là hiệu quả.» | Có thể tạo busy waiting và tiêu thụ CPU. |
| «Có thể tạo vô hạn task vì không block thread.» | Task, queue, buffer và kết nối vẫn dùng tài nguyên hữu hạn. |

## 29. Tự kiểm tra

**Câu 1.** Synchronous mô tả điều gì về quan hệ giữa lời gọi và kết quả?

**Câu 2.** Blocking mô tả điều gì về thread hoặc luồng thực thi đang gọi?

**Câu 3.** Một non-blocking read trả WOULD_BLOCK. Điều đó có nghĩa thao tác đọc đã hoàn tất với 0 byte không?

**Câu 4.** Một thao tác được submit async, sau đó caller gọi wait. Công việc có thể vẫn là asynchronous trong khi thread caller bị blocking không?

**Câu 5.** Một event loop đơn quản lý nhiều socket async. Có thể kết luận các callback CPU chạy song song không?

**Câu 6.** Vì sao async wrapper dùng worker pool quanh blocking I/O vẫn có thể làm cạn worker?

**Câu 7.** Vì sao buffer truyền cho I/O async phải được giữ hợp lệ tới thời điểm completion trong một số API?

**Câu 8.** Khởi chạy hai thao tác async theo thứ tự A rồi B có bảo đảm completion A trước B không?

**Câu 9.** Khi nào non-blocking polling có thể biến thành busy waiting?

**Câu 10.** Một API tổng hợp ba dịch vụ độc lập bằng async. Điều kiện nào giúp giảm thời gian chờ so với gọi tuần tự?

### Gợi ý đáp án

1. Bên gọi nhận kết quả/trạng thái hoàn tất theo quan hệ trực tiếp của lời gọi trước khi tiếp tục qua điểm sử dụng kết quả.
2. Lời gọi không trả quyền điều khiển cho bên gọi cho tới khi điều kiện chờ được đáp ứng.
3. **Không.** WOULD_BLOCK thường có nghĩa hiện chưa thể đọc mà không chờ; bên gọi cần đợi readiness hoặc thử lại theo API.
4. **Có.** Thao tác được khởi chạy bất đồng bộ, nhưng lời gọi wait chặn thread hiện tại cho tới khi công việc hoàn tất.
5. **Không.** Event loop đơn thường thực thi callback CPU lần lượt; nhiều thao tác I/O có thể đang chờ đồng thời.
6. Mỗi thao tác blocking chiếm một worker trong lúc chờ; nếu số thao tác vượt capacity pool, công việc mới phải xếp hàng.
7. Vì thao tác có thể tiếp tục đọc buffer sau khi hàm khởi tạo đã trả về; giải phóng hoặc sửa buffer quá sớm có thể gây truy cập không hợp lệ hoặc gửi sai dữ liệu.
8. **Không.** B có thể hoàn tất trước A nếu điều kiện và thời gian xử lý khác nhau.
9. Khi chương trình lặp kiểm tra trạng thái liên tục mà không chờ event, backoff hoặc nhường CPU.
10. Các thao tác phải độc lập, thực sự chồng lấp thời gian I/O, downstream đủ capacity và phần kết hợp kết quả không tạo thêm nút thắt lớn.

## 30. Ghi nhớ

Khi phân tích một API hoặc thao tác runtime, hãy hỏi:

1. **Kết quả được trả theo cách nào?** Trực tiếp trong lời gọi hay qua future/callback/completion?
2. **Lời gọi hiện tại có chờ tại chỗ không?** Thread bị block hay task được suspend và nhường quyền?
3. **Nếu chưa sẵn sàng thì sao?** Trả WOULD_BLOCK, chờ event hay đăng ký completion?
4. **Công việc thực thi ở đâu?** Trên thread hiện tại, event loop, worker pool hay cơ chế I/O của hệ điều hành?
5. **Ai quản lý vòng đời và lỗi?** Buffer, cancellation, timeout, callback và kết quả muộn được xử lý thế nào?
6. **Có giới hạn tài nguyên không?** In-flight operations, queue, worker và connection có backpressure không?

Synchronous/asynchronous mô tả cách bên gọi phối hợp với thời điểm hoàn tất; blocking/non-blocking mô tả lời gọi hiện tại có phải chờ tại chỗ hay không. Hai trục này độc lập: synchronous có thể non-blocking, còn thao tác async có thể bị chờ bằng một lời gọi blocking. Async giúp tổ chức nhiều công việc đang chờ, nhưng không tự tạo parallelism, không làm CPU-bound nhanh hơn và không loại bỏ nhu cầu quản lý lỗi, cancellation, vòng đời dữ liệu cùng giới hạn tài nguyên.

Đối với **runtime của chương trình và phần mềm nói chung**, phân biệt đúng bốn khái niệm giúp chọn API phù hợp, tránh block event loop, quản lý I/O hiệu quả, kiểm soát worker pool và thiết kế hệ thống có độ trễ cùng mức sử dụng tài nguyên ổn định.
