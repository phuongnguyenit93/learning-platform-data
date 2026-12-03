# I/O chặn, không chặn và hoàn thành bất đồng bộ

Khi một chương trình đọc dữ liệu từ tệp, nhận dữ liệu mạng hoặc ghi ra thiết bị, thao tác I/O có thể mất thời gian vì dữ liệu chưa sẵn sàng hoặc thiết bị chưa hoàn tất công việc. Câu hỏi quan trọng là **luồng gọi phải chờ ở đâu và được thông báo kết quả bằng cách nào**. Với I/O chặn, lời gọi có thể giữ luồng cho tới khi điều kiện hoàn tất được đáp ứng. Với I/O không chặn, lời gọi trả về sớm nếu hiện tại chưa thể tiến triển. Với I/O hoàn thành bất đồng bộ, chương trình gửi yêu cầu rồi nhận thông báo hoặc kết quả khi thao tác hoàn tất.

Bài thuộc chương **Nhập xuất** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ lập trình. Bài giải thích các mô hình I/O ở mức hệ điều hành và runtime: blocking, non-blocking, readiness notification, asynchronous completion, buffer ownership và cách phối hợp với worker/event loop. API và semantics cụ thể thay đổi theo hệ điều hành, thiết bị, loại I/O và thư viện.

Sau bài học, bạn có thể:

- Phân biệt I/O chặn, không chặn, đồng bộ và bất đồng bộ.
- Hiểu vì sao blocking/non-blocking và synchronous/asynchronous là hai trục khác nhau.
- Phân biệt thông báo readiness với thông báo completion.
- Xử lý partial read/write, trạng thái chưa sẵn sàng và lỗi tạm thời.
- Giải thích vai trò của kernel buffer, user buffer, page cache và buffer ownership.
- Hiểu cách event loop, worker pool và runtime phối hợp các thao tác I/O.
- Nhận diện timeout, cancellation, backpressure và giới hạn tài nguyên.
- Đọc số liệu I/O latency, queue depth, throughput và lỗi để chẩn đoán.

## 1. I/O là gì và vì sao có thể phải chờ?

**Input/Output (I/O)** là hoạt động trao đổi dữ liệu giữa chương trình với một nguồn hoặc đích bên ngoài phần tính toán thuần túy của CPU. Ví dụ:

- Đọc hoặc ghi tệp trên thiết bị lưu trữ.
- Gửi hoặc nhận dữ liệu qua mạng.
- Đọc dữ liệu từ bàn phím, camera, cảm biến hoặc thiết bị chuyên dụng.
- Giao tiếp với pipe, socket, terminal hoặc một process khác.
- Gửi yêu cầu tới driver hoặc thiết bị phần cứng.

CPU có thể thực hiện một phép tính trong thời gian rất ngắn, nhưng thiết bị lưu trữ, mạng hoặc thiết bị ngoại vi thường có độ trễ lớn hơn nhiều. Trong thời gian chờ, chương trình cần quyết định có giữ luồng hiện tại ở trạng thái chờ hay chuyển sang công việc khác.

### 1.1. Một thao tác đọc dữ liệu

Giả sử chương trình cần đọc 4 KiB từ socket:

1. Chương trình yêu cầu đọc.
2. Kernel kiểm tra buffer nhận của socket.
3. Nếu dữ liệu đã có, kernel có thể sao chép một phần hoặc toàn bộ dữ liệu vào buffer của chương trình.
4. Nếu chưa có dữ liệu và thao tác là blocking, luồng có thể phải chờ.
5. Nếu thao tác là non-blocking, lời gọi có thể trả về trạng thái chưa sẵn sàng.
6. Nếu dùng mô hình async completion, yêu cầu có thể được gửi đi và kết quả được báo sau.

Đây là mô hình khái quát. Đường đi thực tế phụ thuộc loại thiết bị, driver, cache, giao thức và API.

### 1.2. Chờ I/O không giống chờ CPU

Một thread đang chờ dữ liệu từ mạng thường không cần tiếp tục chiếm CPU. Kernel có thể chuyển nó sang trạng thái waiting và cho thread khác chạy. Ngược lại, thread runnable nhưng chưa được cấp CPU đang chờ scheduler.

Phân biệt hai tình huống:

- **I/O wait:** công việc chờ thiết bị, dữ liệu hoặc sự kiện bên ngoài.
- **CPU/run-queue wait:** công việc sẵn sàng chạy nhưng phải chờ CPU.

Hai loại chờ cần cách chẩn đoán và tối ưu khác nhau.

## 2. Hai trục độc lập: blocking và synchronous/asynchronous

Một nhầm lẫn phổ biến là coi “non-blocking” và “asynchronous” là cùng một khái niệm. Chúng mô tả hai khía cạnh khác nhau.

- **Blocking/non-blocking** nói về hành vi của lời gọi tại thời điểm gọi: caller có bị giữ chờ khi thao tác chưa thể tiến triển hay không.
- **Synchronous/asynchronous** nói về cách chương trình nhận kết quả: kết quả được trả trực tiếp trong lời gọi hay được thông báo/nhận sau đó.

### 2.1. Bảng phân biệt

| Mô hình | Hành vi lời gọi | Cách nhận kết quả |
|---|---|---|
| **Blocking synchronous I/O** | Lời gọi chờ theo hợp đồng cho tới khi có kết quả hoặc điều kiện trả về | Kết quả/trạng thái được trả ngay từ lời gọi |
| **Non-blocking synchronous I/O** | Lời gọi trả về nhanh nếu chưa thể tiến triển; có thể trả partial result hoặc trạng thái would-block | Caller kiểm tra kết quả ngay và tự thử lại/đợi readiness |
| **Asynchronous I/O** | Caller gửi yêu cầu rồi tiếp tục công việc khác | Kết quả được cung cấp sau qua completion, callback, future hoặc queue |

Một số API bất đồng bộ có thể dùng worker thread bên trong để thực hiện thao tác blocking. Vì vậy, “API async” không chứng minh kernel đã thực hiện I/O hoàn toàn không đồng bộ.

### 2.2. Ví dụ ba cách

~~~text
Blocking synchronous:
    result = read(socket, buffer)
    // Luồng gọi có thể chờ trong read.
    process(result)

Non-blocking synchronous:
    result = read_nonblocking(socket, buffer)
    if result says "would block":
        wait_for_readiness_or_try_later()
    else:
        process(result)

Asynchronous completion:
    operation = submit_read(socket, buffer)
    do_other_work()
    completion = wait_or_receive_completion(operation)
    process(completion)
~~~

Đây là mã giả minh họa. Tên trạng thái, giá trị trả về và quy tắc buffer phụ thuộc API.

### 2.3. Vì sao phải tách hai trục?

Một lời gọi non-blocking có thể trả về ngay nhưng vẫn là synchronous: caller nhận số byte đã đọc hoặc trạng thái chưa sẵn sàng ngay trong lời gọi. Ngược lại, một thư viện có API async có thể đưa yêu cầu vào thread pool; worker thực hiện lời gọi blocking ở nền rồi trả kết quả cho caller qua completion.

Khi đánh giá một API, cần hỏi riêng:

1. Lời gọi có giữ thread gọi lại khi chưa có dữ liệu không?
2. Kết quả được trả trực tiếp hay qua thông báo sau?
3. Thao tác thực tế do kernel, thiết bị hay worker thread thực hiện?
4. Ai sở hữu buffer trong thời gian thao tác đang diễn ra?

## 3. Blocking I/O

Với **blocking I/O**, lời gọi có thể đưa thread vào trạng thái chờ khi điều kiện cần thiết chưa sẵn sàng. Thread được đánh thức khi dữ liệu hoặc điều kiện I/O đáp ứng, thao tác thất bại hoặc timeout xảy ra theo hợp đồng API.

### 3.1. Ví dụ đọc socket

~~~text
bytes_read = blocking_read(socket, buffer, capacity)

if bytes_read > 0:
    process(buffer, bytes_read)
else if bytes_read == 0:
    handle_end_of_stream()
else:
    handle_io_error()
~~~

Lời gọi có thể không trả về ngay khi buffer nhận chưa có dữ liệu. Nhưng “blocking” không nhất thiết có nghĩa phải chờ cho đủ toàn bộ capacity byte; nhiều API trả về ngay khi có một lượng dữ liệu hợp lệ, tùy semantics.

### 3.2. Ưu điểm

- Luồng điều khiển tuyến tính, dễ đọc.
- Caller nhận kết quả ngay trong lời gọi.
- Không cần tự quản lý readiness queue cho từng thao tác đơn giản.
- Phù hợp với chương trình ít luồng, công việc nền riêng hoặc thao tác có tần suất thấp.

### 3.3. Hạn chế

- Thread bị giữ trong lúc chờ và không thể dùng để chạy công việc khác.
- Nhiều kết nối đồng thời có thể cần nhiều thread nếu mỗi kết nối dùng một lời gọi blocking.
- Thread pool có thể bị cạn nếu mọi worker cùng chờ I/O.
- Timeout dài hoặc vô hạn có thể làm shutdown chậm.
- Một thao tác blocking trong event loop có thể chặn các callback khác trên loop đó.

### 3.4. Blocking không phải lúc nào cũng xấu

Nếu số lượng thao tác đồng thời nhỏ, code đơn giản và thread có thể chờ độc lập, blocking I/O là lựa chọn hợp lý. Vấn đề xuất hiện khi số lượng chờ vượt khả năng quản lý thread, hoặc thread bị block thuộc một pool cần phục vụ nhiều loại công việc khác.

## 4. Non-blocking I/O

Với **non-blocking I/O**, lời gọi không giữ thread chờ cho đến khi điều kiện I/O trở nên sẵn sàng. Nếu hiện tại không thể đọc/ghi, API thường trả về ngay một trạng thái đặc biệt hoặc số byte đã xử lý.

### 4.1. Trạng thái would-block

Ví dụ một socket non-blocking chưa có dữ liệu:

~~~text
result = read_nonblocking(socket, buffer)

if result == WOULD_BLOCK:
    // Chưa có dữ liệu để đọc ngay.
    register_interest_in_readability(socket)
else if result > 0:
    process_received_bytes(buffer, result)
else if result == 0:
    handle_end_of_stream()
else:
    handle_io_error()
~~~

WOULD_BLOCK là tên trạng thái khái niệm; API thật có thể dùng mã lỗi hoặc cặp giá trị khác. Điều quan trọng là caller phân biệt “chưa thể tiến triển ngay” với lỗi I/O thực sự.

### 4.2. Non-blocking có thể trả partial result

Một lần đọc có thể lấy được ít byte hơn số byte yêu cầu. Một lần ghi cũng có thể chỉ ghi được một phần buffer. Điều này không nhất thiết là lỗi.

Ứng dụng cần:

- Lưu offset byte đã xử lý.
- Tiếp tục đọc/ghi khi có điều kiện phù hợp.
- Không bỏ phần dữ liệu còn lại.
- Xử lý end-of-stream và lỗi thật riêng biệt.

### 4.3. Busy polling

Một cách đơn giản nhưng thường kém hiệu quả là liên tục gọi non-blocking read trong vòng lặp cho tới khi có dữ liệu:

~~~text
while true:
    result = read_nonblocking(socket, buffer)
    if result == WOULD_BLOCK:
        continue
    process(result)
    break
~~~

Cách này có thể tiêu tốn CPU dù không có dữ liệu mới. Trong hệ thống thông thường, nên phối hợp với readiness notification, timer hoặc một cơ chế chờ phù hợp thay vì quay vòng không nghỉ.

### 4.4. Non-blocking không bảo đảm toàn bộ đường gọi không chờ

Một API có tên non-blocking có thể không chờ dữ liệu I/O theo hợp đồng, nhưng chương trình vẫn có thể gặp chi phí đồng bộ nội bộ, lock, cấp phát bộ nhớ hoặc xử lý CPU. Cần hiểu chính xác phạm vi mà API cam kết không block.

## 5. Readiness notification: báo rằng có thể thử I/O

Với mô hình **readiness-based**, hệ điều hành hoặc I/O subsystem thông báo rằng một handle/socket có thể thực hiện một thao tác mà không phải chờ theo điều kiện hiện tại.

Ví dụ:

- Socket có dữ liệu để đọc.
- Socket có khả năng nhận thêm dữ liệu ghi.
- Một số handle có thay đổi trạng thái.

Notification readiness không có nghĩa toàn bộ yêu cầu của ứng dụng đã hoàn tất. Nó chỉ cho biết có thể thử thao tác tương ứng.

### 5.1. Vòng đời readiness

~~~mermaid
flowchart TD
    A["Đăng ký quan tâm socket readable"] --> B["Event loop chờ notification"]
    B --> C["Kernel báo socket có thể đọc"]
    C --> D["Runtime gọi non-blocking read"]
    D --> E{"Kết quả"}
    E -- "Có dữ liệu" --> F["Xử lý byte đã đọc"]
    E -- "Would block" --> B
    E -- "EOF/lỗi" --> G["Xử lý đóng hoặc lỗi"]
    F --> H{"Còn dữ liệu cần đọc?"}
    H -- "Có" --> D
    H -- "Không" --> B
~~~

### 5.2. Readiness có thể trở nên cũ

Giữa lúc nhận notification và lúc gọi read, trạng thái có thể thay đổi. Một luồng khác có thể đã đọc dữ liệu, hoặc dữ liệu chỉ có một phần. Vì vậy, thao tác non-blocking sau notification vẫn có thể trả WOULD_BLOCK.

Đây là lý do readiness notification thường phải được kết hợp với non-blocking operation và xử lý trạng thái thử lại an toàn.

### 5.3. Level-triggered và edge-triggered

Một số API readiness có thể hoạt động theo hai kiểu phổ biến:

- **Level-triggered:** notification tiếp tục được báo khi điều kiện sẵn sàng vẫn còn đúng.
- **Edge-triggered:** notification tập trung vào thay đổi trạng thái từ chưa sẵn sàng sang sẵn sàng.

Với edge-triggered, ứng dụng thường cần đọc/ghi cho tới khi không thể tiến triển thêm (ví dụ nhận WOULD_BLOCK) trước khi chờ notification mới, theo đúng hợp đồng API. Nếu dừng quá sớm, dữ liệu có thể còn trong buffer mà không có edge mới để đánh thức.

Không phải mọi hệ điều hành/API đều dùng cùng tên hoặc cùng semantics. Cần đọc tài liệu của cơ chế readiness cụ thể.

## 6. Asynchronous completion I/O

Với **asynchronous completion I/O**, chương trình gửi một yêu cầu I/O và nhận lại một định danh hoặc trạng thái yêu cầu. Khi thao tác hoàn tất, hệ thống cung cấp completion notification hoặc kết quả qua một cơ chế như completion queue, callback, future/promise hoặc event.

### 6.1. Vòng đời một yêu cầu

~~~mermaid
flowchart TD
    A["Ứng dụng chuẩn bị buffer và request"] --> B["Submit I/O operation"]
    B --> C["Caller tiếp tục công việc khác"]
    B --> D["Kernel / worker / thiết bị thực hiện I/O"]
    D --> E["Operation hoàn tất hoặc lỗi"]
    E --> F["Completion notification"]
    F --> G["Runtime lấy kết quả"]
    G --> H["Xử lý dữ liệu và giải phóng buffer"]
~~~

Điểm quan trọng là caller không cần chờ kết quả ngay trong lời gọi submit. Tuy nhiên, thao tác vẫn tiêu thụ tài nguyên ở tầng kernel, thiết bị hoặc worker.

### 6.2. Completion khác readiness

| Readiness | Completion |
|---|---|
| “Có thể thử đọc/ghi” | “Yêu cầu đọc/ghi đã hoàn tất” |
| Ứng dụng tiếp tục gọi thao tác non-blocking | Ứng dụng xử lý kết quả của thao tác đã submit |
| Có thể nhận partial result từ lần thử | Completion thường mang số byte/trạng thái của request đã gửi |
| Thường cần quản lý interest và retry | Cần quản lý request ID, buffer và completion lifecycle |

### 6.3. Async API có thể được triển khai bằng worker

Một thư viện có thể cung cấp API bất đồng bộ bằng cách:

1. Nhận request từ caller.
2. Đưa request vào hàng đợi.
3. Một worker OS thread thực hiện blocking I/O.
4. Khi worker có kết quả, runtime đưa completion về event loop.

Ở góc nhìn caller, API là async vì kết quả đến sau. Nhưng ở tầng triển khai, worker thread vẫn có thể bị block. Đây là lý do phải xem cả hợp đồng API và cơ chế thực thi bên dưới.

## 7. Bảng so sánh các mô hình I/O

| Tiêu chí | Blocking sync | Non-blocking sync | Async completion |
|---|---|---|---|
| Caller có chờ ngay trong lời gọi? | Có thể có | Không chờ dữ liệu chưa sẵn sàng theo hợp đồng | Thường không chờ kết quả I/O |
| Kết quả đến khi nào? | Trực tiếp khi lời gọi trả về | Trực tiếp trong mỗi lần thử | Sau đó qua completion |
| Partial result | Có thể có | Thường cần xử lý rõ | Có thể có theo request/API |
| Cách phối hợp | Thread chờ | Readiness + retry | Submit + completion |
| Số thread khi nhiều I/O chờ | Có thể tăng theo số thao tác/thread | Có thể dùng ít thread với event loop | Có thể dùng ít worker hoặc kernel completion |
| Độ phức tạp | Thường thấp hơn | Cần quản lý trạng thái sẵn sàng | Cần quản lý request lifecycle và buffer |
| Rủi ro chính | Giữ thread khi chờ | Busy polling, retry sai, readiness race | Buffer lifetime, completion/cancel race, queue overload |

Không có mô hình nào tự động nhanh hơn trong mọi workload. Chi phí thực tế phụ thuộc số lượng thao tác đồng thời, thời gian chờ, cách kernel hỗ trợ và độ phức tạp của dữ liệu.

## 8. Partial read và partial write

Một thao tác I/O có thể xử lý ít byte hơn số byte được yêu cầu. Điều này phổ biến với socket, pipe và một số loại thiết bị; semantics với tệp thường khác nhưng cũng cần kiểm tra kết quả trả về.

### 8.1. Partial read

Nếu chương trình yêu cầu 8 KiB nhưng chỉ nhận 2 KiB, nó cần quyết định:

- Xử lý 2 KiB hiện có như một phần stream.
- Tiếp tục đọc phần còn lại khi có dữ liệu.
- Dừng nếu gặp EOF.
- Báo lỗi nếu thao tác thất bại.

Không nên giả định một lần read luôn lấp đầy buffer.

### 8.2. Partial write

Nếu chương trình muốn gửi 8 KiB nhưng API báo đã ghi 3 KiB, 5 KiB còn lại vẫn cần được gửi. Ứng dụng phải giữ offset và tiếp tục khi handle có thể ghi.

~~~text
offset = 0

while offset < data_length:
    result = write_nonblocking(handle, data + offset, data_length - offset)

    if result > 0:
        offset = offset + result
    else if result == WOULD_BLOCK:
        wait_until_writable(handle)
    else:
        handle_write_error()
        break
~~~

Đây là mã giả. API thật có thể trả trạng thái khác, và với stream socket, ranh giới message không được bảo toàn như một message-oriented transport.

### 8.3. Stream và message boundary

Với stream I/O, dữ liệu thường được xem như chuỗi byte liên tục. Một lần đọc có thể nhận một phần message hoặc nhiều phần dữ liệu đã gửi ở những lần khác nhau. Ứng dụng cần framing protocol, chẳng hạn length prefix hoặc delimiter.

Với message-oriented I/O, mỗi lần nhận có thể giữ ranh giới message theo semantics của transport/API, nhưng vẫn cần xử lý message quá lớn, truncation hoặc lỗi.

## 9. Buffer ownership và lifetime

Với I/O đồng bộ, caller thường có thể sử dụng buffer sau khi lời gọi trả về theo hợp đồng API. Với I/O bất đồng bộ, buffer có thể vẫn đang được kernel hoặc worker sử dụng sau khi submit đã trả về.

### 9.1. Quy tắc ownership

Khi submit một thao tác async, cần biết:

- Buffer phải tồn tại tới thời điểm nào?
- Caller có được đọc/ghi buffer trong khi I/O đang diễn ra không?
- Runtime có sao chép dữ liệu hay giữ tham chiếu tới buffer gốc?
- Ai chịu trách nhiệm giải phóng buffer sau completion?
- Điều gì xảy ra nếu cancellation được yêu cầu?

Một số API yêu cầu buffer không được di chuyển hoặc tái sử dụng cho tới khi completion. Nếu caller giải phóng hoặc ghi đè buffer quá sớm, dữ liệu có thể bị hỏng hoặc truy cập vào vùng nhớ không còn hợp lệ.

### 9.2. Buffer pool

Runtime có thể dùng buffer pool để tái sử dụng vùng nhớ cho I/O. Pool giảm chi phí cấp phát nhưng cần:

- Giới hạn tổng buffer.
- Chỉ trả buffer về pool sau khi operation không còn sử dụng.
- Không cho hai operation ghi vào cùng vùng đồng thời nếu không được hỗ trợ.
- Xử lý buffer bị giữ lâu do completion chậm.
- Có chính sách khi pool hết buffer.

### 9.3. Zero-copy và buffer sharing

Một số đường I/O có thể giảm sao chép dữ liệu bằng cách chia sẻ buffer hoặc chuyển quyền sở hữu giữa các tầng. Điều này có thể cải thiện throughput nhưng làm ownership và lifetime phức tạp hơn. “Zero-copy” cũng không nhất thiết có nghĩa không có bất kỳ lần sao chép nào trong toàn bộ đường đi.

## 10. Kernel buffer, user buffer và page cache

I/O thường đi qua nhiều lớp buffer. Cần phân biệt buffer của ứng dụng với buffer do kernel hoặc hệ thống lưu trữ quản lý.

### 10.1. Buffered I/O

Với buffered I/O, dữ liệu có thể được cache hoặc buffer ở kernel. Ví dụ, đọc tệp có thể lấy dữ liệu từ page cache thay vì thiết bị lưu trữ; ghi có thể cập nhật cache trước rồi được ghi xuống thiết bị sau theo chính sách.

Lợi ích:

- Giảm số lần truy cập thiết bị vật lý.
- Có thể gom hoặc tối ưu I/O.
- Nhiều tiến trình có thể dùng chung dữ liệu cache.

Đánh đổi:

- Dữ liệu có thể chưa được ghi bền vững ngay khi write trả về.
- Cache chiếm RAM và có thể ảnh hưởng số đo bộ nhớ.
- Cần hiểu semantics flush/sync khi yêu cầu durability.

### 10.2. Direct I/O

Một số nền tảng/API hỗ trợ đường I/O ít phụ thuộc page cache hoặc yêu cầu căn chỉnh buffer/offset đặc biệt. Direct I/O có thể hữu ích cho workload cụ thể nhưng không tự động nhanh hơn buffered I/O.

Nó có thể tăng độ phức tạp về alignment, kích thước I/O, quản lý cache và tính nhất quán giữa các đường đọc/ghi. Cần đo với thiết bị và workload thực tế.

### 10.3. Write completion không đồng nghĩa dữ liệu đã bền vững

Một write có thể hoàn tất ở tầng API sau khi dữ liệu đã được sao chép vào kernel buffer hoặc page cache. Điều đó không nhất thiết có nghĩa dữ liệu đã được ghi vật lý xuống thiết bị lưu trữ.

Nếu ứng dụng cần bảo đảm durability, cần dùng cơ chế flush/sync phù hợp với hệ điều hành, filesystem, thiết bị và hợp đồng lưu trữ. Ngay cả các cơ chế đó cũng cần hiểu phạm vi bảo đảm, cache thiết bị và cấu hình phần cứng.

## 11. Runtime, event loop và worker pool phối hợp I/O

Runtime có thể tổ chức I/O bằng một trong các cách hoặc kết hợp chúng:

- Event loop nhận readiness notification rồi gọi non-blocking operation.
- Event loop nhận completion notification từ thao tác async.
- Worker pool thực hiện blocking I/O rồi gửi kết quả về runtime.
- Một nhóm OS thread chuyên dụng chờ các nguồn I/O.

### 11.1. Readiness với event loop

~~~mermaid
flowchart TD
    A["Socket / handle"] --> B["Kernel readiness notification"]
    B --> C["Event loop"]
    C --> D["Non-blocking read/write"]
    D --> E["Xử lý partial result hoặc would-block"]
    E --> C
~~~

### 11.2. Completion với event loop

~~~mermaid
flowchart TD
    A["Runtime submit request"] --> B["I/O subsystem / worker"]
    B --> C["Operation completes"]
    C --> D["Completion queue"]
    D --> E["Event loop dispatch"]
    E --> F["Callback / continuation xử lý kết quả"]
~~~

### 11.3. Blocking I/O trong worker pool

~~~mermaid
flowchart TD
    A["Task cần blocking I/O"] --> B["Worker queue"]
    B --> C["Worker thread"]
    C --> D["Blocking I/O call"]
    D --> E["Kết quả / lỗi"]
    E --> F["Đưa continuation về runtime"]
~~~

Nếu tất cả worker đều chờ I/O lâu, pool có thể bị starvation. Vì vậy, runtime cần giới hạn concurrency, tách pool theo loại công việc hoặc dùng API I/O phù hợp hơn.

## 12. Timeout và cancellation của I/O

Một thao tác I/O có thể kéo dài vô hạn nếu peer không phản hồi hoặc thiết bị không hoàn tất. Timeout và cancellation giúp giới hạn vòng đời, nhưng semantics phụ thuộc API.

### 12.1. Timeout

Timeout có thể áp dụng ở nhiều lớp:

- Timeout kết nối.
- Timeout đọc hoặc ghi.
- Deadline toàn bộ request.
- Timeout chờ completion.
- Grace period khi đóng tài nguyên.

Timeout của thao tác chờ không nhất thiết hủy thao tác I/O đang chạy. Cần kiểm tra xem API tự hủy, chỉ ngừng chờ hay trả trạng thái timeout trong khi operation vẫn tiếp tục.

### 12.2. Cancellation

Khi hủy một operation async, runtime/API có thể:

- Hủy thành công nếu operation chưa bắt đầu.
- Đánh dấu yêu cầu hủy và chờ kernel/worker xác nhận.
- Không thể hủy operation đã đi quá xa; chỉ bỏ qua kết quả.
- Trả completion cho biết thao tác hoàn tất trước khi cancellation có hiệu lực.

Vì vậy, cancellation request không đồng nghĩa thiết bị đã dừng ngay.

### 12.3. Race giữa completion và cancellation

Completion có thể đến cùng lúc với yêu cầu hủy. Ứng dụng cần bảo đảm:

- Chỉ xử lý outcome terminal một lần.
- Buffer không được giải phóng trước khi operation không còn sử dụng.
- Nếu completion thắng, kết quả vẫn được xử lý hoặc chủ động bỏ theo chính sách.
- Nếu cancellation thắng, tài nguyên và trạng thái request được dọn đúng.

Không nên tự suy ra thứ tự thắng/thua; phải theo hợp đồng API.

## 13. Backpressure và giới hạn I/O đồng thời

Nếu chương trình submit I/O nhanh hơn khả năng thiết bị hoặc dịch vụ bên ngoài hoàn tất, số operation đang chờ có thể tăng liên tục.

### 13.1. Hệ quả của quá nhiều I/O đang chờ

- Buffer và metadata request chiếm bộ nhớ.
- Completion queue tăng.
- File descriptor/socket/handle có thể cạn.
- Dịch vụ phụ thuộc bị quá tải.
- Latency và timeout tăng.
- Retry tạo thêm tải.

### 13.2. Giới hạn số operation

Ứng dụng có thể dùng semaphore, bounded queue hoặc admission control để giới hạn:

- Số lần đọc/ghi đồng thời.
- Số request đang chờ tới một dịch vụ.
- Tổng dung lượng buffer đang được giữ.
- Số file/socket mở.
- Số operation trên một tenant hoặc connection.

### 13.3. Backpressure theo dung lượng byte

Giới hạn số message có thể chưa đủ nếu kích thước message khác nhau lớn. Ví dụ, 100 message 1 KiB khác 100 message 10 MiB. Một queue I/O có thể cần giới hạn cả số phần tử lẫn tổng byte đang chờ.

## 14. Lỗi và trạng thái thường gặp

Khi làm việc với I/O, cần phân biệt các trạng thái:

| Trạng thái | Ý nghĩa khái quát | Hướng xử lý |
|---|---|---|
| **Would block / not ready** | Hiện tại chưa thể tiến triển ngay | Chờ readiness hoặc thử lại theo cơ chế phù hợp |
| **Partial result** | Đã xử lý một phần dữ liệu | Cập nhật offset và tiếp tục |
| **EOF / end-of-stream** | Nguồn không còn dữ liệu theo semantics của handle | Kết thúc luồng đọc hoặc xử lý đóng kết nối |
| **Timeout** | Hết thời gian chờ theo cấu hình | Hủy, retry hoặc báo timeout theo chính sách |
| **Cancelled** | Operation kết thúc theo yêu cầu hủy được chấp nhận | Cleanup và không xử lý như thành công thông thường |
| **Transient error** | Lỗi tạm thời có thể phục hồi | Retry có giới hạn/backoff nếu hợp đồng cho phép |
| **Permanent error** | Lỗi không thể phục hồi bằng thử lại thông thường | Báo lỗi, đóng hoặc tái cấu hình tài nguyên |

Một số API dùng giá trị trả về hoặc mã lỗi khác nhau cho từng trạng thái. Không nên dựa vào tên lỗi chung mà bỏ qua tài liệu API.

## 15. Đo lường và chẩn đoán hiệu năng I/O

Một thao tác I/O chậm có thể do thiết bị, mạng, queue, worker pool, lock hoặc ứng dụng xử lý kết quả chậm. Cần đo từng đoạn thay vì chỉ nhìn tổng thời gian request.

### 15.1. Các chỉ số cần quan sát

| Chỉ số | Câu hỏi |
|---|---|
| **I/O latency** | Một thao tác từ submit tới completion mất bao lâu? |
| **Queue delay** | Operation chờ bao lâu trước khi được xử lý? |
| **Throughput** | Bao nhiêu byte hoặc operation hoàn tất mỗi giây? |
| **Queue depth** | Có bao nhiêu operation đang chờ? |
| **Outstanding bytes** | Tổng dung lượng buffer đang được giữ là bao nhiêu? |
| **Partial I/O rate** | Bao nhiêu lần đọc/ghi chỉ xử lý một phần? |
| **Would-block rate** | Bao nhiêu lần non-blocking operation chưa thể tiến triển? |
| **Completion lag** | Completion được xử lý trễ bao lâu sau khi có sẵn? |
| **Worker blocked count** | Bao nhiêu worker đang chờ I/O blocking? |
| **Timeout/cancellation rate** | Bao nhiêu operation không hoàn tất trong thời hạn? |
| **Device/network utilization** | Nguồn I/O có đang bão hòa không? |

### 15.2. Phân biệt bottleneck

| Triệu chứng | Khả năng | Kiểm tra |
|---|---|---|
| CPU thấp, I/O latency cao | Thiết bị hoặc dịch vụ phụ thuộc chậm | Device latency, network RTT, server-side metrics |
| CPU thấp, worker pool đầy | Worker bị block chờ I/O | Worker state, pool queue, blocking duration |
| CPU cao, completion xử lý trễ | Callback xử lý kết quả nặng hoặc loop bận | Callback duration, event-loop lag |
| Queue depth tăng liên tục | Submit rate vượt completion rate | Admission control, throughput và dependency capacity |
| Nhiều would-block | Dữ liệu chưa sẵn sàng hoặc retry quá thường xuyên | Readiness notifications, polling interval |
| Throughput thấp, latency cao | Queueing, lock, buffer copy hoặc thiết bị bão hòa | Trace từng pha và profile |
| Timeout tăng sau retry | Retry amplification | Backoff, retry budget, dependency health |

### 15.3. Đo riêng các giai đoạn

Với một operation async, nên ghi nhận:

1. Thời điểm ứng dụng tạo request.
2. Thời điểm submit.
3. Thời điểm hệ thống bắt đầu hoặc có thể xử lý operation nếu quan sát được.
4. Thời điểm completion được tạo.
5. Thời điểm runtime dispatch completion.
6. Thời điểm ứng dụng xử lý xong kết quả.

Các mốc này giúp phân biệt chờ trong queue, thời gian thiết bị thực hiện và độ trễ do runtime chưa xử lý completion.

## 16. Ví dụ: đọc tệp lớn

Một chương trình cần xử lý tệp 1 GiB. Có thể chọn cách đọc theo block.

### 16.1. Blocking read

Chương trình gọi read cho từng block. Nếu dữ liệu chưa sẵn sàng, thread gọi có thể chờ. Cách này đơn giản nếu chỉ có ít tệp và thread riêng.

### 16.2. Non-blocking/readiness

Nếu loại handle và API hỗ trợ readiness phù hợp, chương trình đăng ký quan tâm khi có thể đọc, rồi gọi non-blocking read. Nó phải xử lý partial result và trạng thái chưa sẵn sàng.

Không phải mọi loại tệp trên mọi hệ điều hành đều hỗ trợ non-blocking readiness giống socket. Cần kiểm tra semantics của loại handle cụ thể.

### 16.3. Async completion hoặc worker pool

Chương trình submit các block đọc và tiếp tục công việc khác. Khi completion tới, nó xử lý dữ liệu. Nếu runtime triển khai bằng worker pool, worker có thể thực hiện blocking read ở nền.

### 16.4. Những quyết định cần có

- Có bao nhiêu block được phép outstanding?
- Buffer được cấp từ pool hay cấp riêng?
- Có giữ thứ tự xử lý block không?
- Khi hủy, operation nào có thể hủy?
- Khi một block lỗi, có tiếp tục các block khác không?
- Khi nào buffer được trả lại pool?
- Dữ liệu có cần flush/sync để bảo đảm durability không?

## 17. Chọn mô hình I/O theo tình huống

| Tình huống | Mô hình có thể phù hợp | Điều cần lưu ý |
|---|---|---|
| Công cụ dòng lệnh, ít I/O đồng thời | Blocking synchronous | Đơn giản; đặt timeout khi cần |
| Server theo dõi nhiều socket | Non-blocking + readiness event loop hoặc async completion | Xử lý partial I/O, fairness và queue |
| Thư viện chỉ có API blocking | Worker pool có giới hạn | Tránh chiếm hết worker |
| I/O cần submit nhiều operation và nhận kết quả sau | Async completion | Quản lý buffer lifetime và completion |
| Tệp lớn, truy cập tuần tự | Buffered I/O hoặc async theo block | Đo page cache, throughput và memory footprint |
| Yêu cầu durability | Write kết hợp flush/sync theo hợp đồng | Write completion không đồng nghĩa dữ liệu đã bền vững |
| Workload có tải biến động | Bounded queue và backpressure | Giới hạn outstanding operations/bytes |

Không nên chọn mô hình chỉ dựa trên tên “async” hoặc “non-blocking”. Hãy đo latency, throughput, memory footprint, số worker và semantics của API trên đúng nền tảng triển khai.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Non-blocking và async là một.” | Non-blocking nói về hành vi lời gọi; async nói về cách nhận kết quả sau. |
| “Async nghĩa là kernel luôn làm I/O mà không dùng thread.” | Runtime có thể dùng worker thread thực hiện blocking I/O ở nền. |
| “Readiness nghĩa là thao tác đã hoàn tất.” | Readiness chỉ báo có thể thử thao tác; completion báo yêu cầu đã hoàn tất. |
| “Một lần read luôn lấy đủ số byte yêu cầu.” | Read có thể trả partial result hoặc EOF theo semantics. |
| “Một lần write luôn gửi hết buffer.” | Write có thể chỉ ghi một phần; caller cần quản lý offset. |
| “Would-block là lỗi nghiêm trọng.” | Đây thường là trạng thái tạm thời của non-blocking operation. |
| “Sau readiness, read chắc chắn thành công.” | Trạng thái có thể thay đổi trước khi thao tác; vẫn cần xử lý would-block. |
| “Write trả về nghĩa dữ liệu đã nằm bền vững trên thiết bị.” | Dữ liệu có thể mới ở kernel buffer/page cache; durability cần cơ chế flush/sync phù hợp. |
| “Timeout chờ completion chắc chắn hủy I/O.” | Timeout có thể chỉ dừng chờ; operation có thể vẫn chạy. |
| “Có thể tái sử dụng buffer ngay sau submit async.” | Buffer có thể còn được kernel/worker sử dụng tới khi completion hoặc xác nhận hủy. |
| “Càng nhiều operation outstanding càng nhanh.” | Quá nhiều operation có thể làm queue, buffer, handle và dependency quá tải. |
| “Mọi loại file đều hỗ trợ non-blocking readiness như socket.” | Hỗ trợ và semantics phụ thuộc loại handle, OS và API. |

## 19. Ghi nhớ và áp dụng

Khi lựa chọn hoặc chẩn đoán một mô hình I/O, hãy hỏi:

1. **Lời gọi có chặn thread không?** Nếu dữ liệu chưa sẵn sàng, caller chờ hay nhận trạng thái ngay?
2. **Kết quả được trả thế nào?** Trực tiếp, qua readiness rồi thử lại, hay qua completion sau?
3. **Có partial I/O không?** Ứng dụng quản lý offset, EOF và would-block ra sao?
4. **Ai sở hữu buffer?** Buffer phải tồn tại đến lúc nào và khi nào được tái sử dụng?
5. **Operation được thực thi ở đâu?** Kernel/thiết bị, event loop hay worker pool?
6. **Giới hạn tải là gì?** Có timeout, cancellation, queue bound và giới hạn outstanding bytes không?
7. **Đã đo đúng thời gian chưa?** Queue delay, I/O duration, completion lag hay thời gian xử lý kết quả?

**Blocking I/O** giữ thread gọi chờ theo hợp đồng thao tác. **Non-blocking I/O** trả về khi hiện tại chưa thể tiến triển để caller phối hợp readiness và thử lại. **Asynchronous completion I/O** tách thời điểm gửi yêu cầu khỏi thời điểm nhận kết quả. Ba cách này có thể được kết hợp trong cùng một runtime; điều quan trọng là hiểu rõ hành vi lời gọi, cơ chế thông báo, ownership của buffer và nơi thực sự thực hiện I/O.

Trong **RUNTIME_FUNDAMENTALS**, I/O là ranh giới nơi chương trình trao đổi dữ liệu với hệ điều hành, thiết bị và dịch vụ bên ngoài. Chọn mô hình phù hợp giúp sử dụng worker hiệu quả, tránh chặn event loop, kiểm soát số operation đang chờ và bảo đảm dữ liệu được xử lý đúng vòng đời — độc lập với ngôn ngữ lập trình.
