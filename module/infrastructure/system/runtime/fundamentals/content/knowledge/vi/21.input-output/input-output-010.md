# Chi phí chờ, lỗi thiết bị và giới hạn số tài nguyên I/O

## 1. Vì sao I/O thường là điểm nghẽn?

Một chương trình có thể tính toán rất nhanh nhưng vẫn phản hồi chậm vì phải chờ dữ liệu từ tệp, ổ đĩa, mạng, database hoặc thiết bị ngoại vi. Trong lúc CPU có thể đã sẵn sàng làm việc khác, yêu cầu hiện tại vẫn chưa thể tiếp tục vì dữ liệu hoặc tài nguyên I/O chưa sẵn sàng.

I/O còn sử dụng nhiều tài nguyên hữu hạn: file descriptor, socket, connection, buffer, queue, thiết bị và slot xử lý. Nếu chương trình mở quá nhiều tài nguyên, gửi yêu cầu nhanh hơn khả năng thiết bị xử lý hoặc không giải phóng handle đúng cách, hệ thống có thể chậm, timeout hoặc từ chối yêu cầu mới.

Bài học thuộc chương **Nhập xuất** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các nguyên lý áp dụng cho tệp, mạng, database, thiết bị, runtime native, máy ảo, server và ứng dụng desktop.

**Ý chính:** I/O có chi phí chờ, truyền dữ liệu, chuyển ngữ cảnh, quản lý buffer và phối hợp với thiết bị. Lỗi I/O cần được phân loại và xử lý theo ngữ nghĩa thao tác; tài nguyên I/O phải được giới hạn, theo dõi và giải phóng đúng vòng đời.

## 2. I/O là gì trong runtime?

**Input/output (I/O)** là hoạt động trao đổi dữ liệu giữa chương trình và một nguồn/đích bên ngoài vùng tính toán nội bộ. Nguồn/đích có thể là:

- Tệp trên filesystem hoặc thiết bị lưu trữ.
- Socket mạng, dịch vụ từ xa hoặc database.
- Bàn phím, màn hình, máy in, camera, microphone.
- Thiết bị USB, thiết bị công nghiệp hoặc phần cứng chuyên dụng.
- Pipe, terminal, shared device interface hoặc một process khác.

Từ góc nhìn runtime, I/O thường đi qua một API, hệ điều hành hoặc driver. Chương trình yêu cầu đọc/ghi, runtime/hệ điều hành phối hợp với thiết bị, rồi trả dữ liệu, trạng thái hoàn tất hoặc lỗi.

### Đường đi khái quát của một yêu cầu I/O

```text
Application / Runtime
        |
        v
I/O API or system call
        |
        v
Operating system / I/O subsystem
        |
        v
Driver / controller / network stack
        |
        v
Device or remote endpoint
        |
        v
Completion, data, status or error
```

Đây là mô hình khái quát. Một số đường I/O có thể dùng memory mapping, direct I/O, DMA, kernel-bypass hoặc thư viện chuyên dụng; không phải mọi thao tác đều đi qua cùng một chuỗi lời gọi.

## 3. Chi phí của một thao tác I/O

Thời gian I/O không chỉ là thời gian thiết bị đọc hoặc ghi dữ liệu. Một yêu cầu có thể chịu nhiều thành phần:

| Thành phần | Nội dung |
| --- | --- |
| **Queueing delay** | Thời gian chờ trước khi thiết bị, driver, server hoặc worker bắt đầu xử lý |
| **Submission overhead** | Chi phí chuẩn bị buffer, metadata, system call hoặc gửi yêu cầu |
| **Device/service time** | Thời gian thiết bị hoặc dịch vụ thực hiện thao tác |
| **Transfer time** | Thời gian truyền dữ liệu qua bus, mạng hoặc bộ nhớ |
| **Completion overhead** | Chi phí nhận completion, đánh thức thread hoặc chạy callback |
| **Application processing** | Thời gian chương trình xử lý dữ liệu sau khi nhận |

Tổng latency quan sát được có thể bao gồm nhiều phần trên. Với I/O từ xa, còn có network latency, thời gian xử lý ở server, queue phía server và thời gian trả kết quả.

### Latency khác throughput

- **Latency:** thời gian một yêu cầu đi từ lúc bắt đầu tới lúc có kết quả.
- **Throughput:** số yêu cầu hoặc lượng dữ liệu hoàn tất trong một đơn vị thời gian.

Thiết bị có thể đạt throughput cao khi xử lý nhiều yêu cầu song song nhưng latency của từng yêu cầu vẫn lớn vì queue dài. Ngược lại, một yêu cầu nhỏ có latency thấp nhưng throughput tổng không cao nếu chỉ xử lý tuần tự.

## 4. Vì sao I/O chậm có thể làm CPU rảnh?

Với blocking I/O, thread gọi có thể bị đưa vào trạng thái chờ cho tới khi dữ liệu hoặc completion sẵn sàng. CPU không cần chạy thread đó liên tục, nhưng thread vẫn giữ stack, trạng thái, context và có thể giữ các tài nguyên khác.

Ví dụ:

    data = read_from_network_blocking(socket)
    process(data)

Nếu mạng chưa có dữ liệu, thread dừng tại lời gọi read. CPU có thể chuyển sang thread khác. Nếu server có quá nhiều thread cùng chờ I/O, chi phí quản lý thread và bộ nhớ tăng; worker pool có thể hết slot dù CPU utilization thấp.

### Chờ I/O không giống tính toán

Một thread CPU-bound thường ở trạng thái runnable/running và cần CPU. Một thread đang chờ I/O có thể ở trạng thái blocked/waiting. Cách tối ưu khác nhau:

- CPU-bound: tối ưu thuật toán, chia việc, dùng worker phù hợp hoặc parallelism.
- I/O-bound: giảm thời gian chờ, tăng overlap, dùng async I/O hoặc giới hạn concurrency theo capacity thiết bị.

## 5. Blocking, non-blocking và asynchronous I/O

Các thuật ngữ này mô tả những khía cạnh khác nhau:

| Cách gọi | Hành vi |
| --- | --- |
| **Blocking I/O** | Lời gọi chờ tại chỗ cho tới khi có kết quả hoặc điều kiện trả về |
| **Non-blocking I/O** | Lời gọi trả ngay nếu hiện chưa thể thực hiện; có thể trả trạng thái chưa sẵn sàng hoặc dữ liệu một phần |
| **Asynchronous I/O** | Đăng ký yêu cầu và nhận completion/kết quả sau qua callback, event, future hoặc completion queue |
| **Synchronous I/O** | Bên gọi nhận kết quả theo luồng lời gọi trực tiếp; có thể blocking hoặc non-blocking tùy API |

Non-blocking không đồng nghĩa thao tác đã hoàn tất. Asynchronous cũng không nhất thiết có nghĩa phần cứng thực hiện I/O ngay trên một thread riêng; runtime có thể dùng worker pool để thực hiện một lời gọi blocking rồi phát completion.

## 6. Readiness và completion

Hai mô hình bất đồng bộ thường gặp:

- **Readiness-based I/O:** hệ thống báo rằng tài nguyên có thể sẵn sàng cho thao tác đọc/ghi. Ứng dụng gọi thao tác non-blocking và có thể phải xử lý dữ liệu một phần hoặc thử lại.
- **Completion-based I/O:** ứng dụng đăng ký yêu cầu; hệ thống báo khi yêu cầu cụ thể đã hoàn tất hoặc thất bại.

| Mô hình | Thông báo có nghĩa gì? | Bên gọi tiếp tục thế nào? |
| --- | --- | --- |
| Readiness | Có thể thử thao tác mà không block | Gọi read/write non-blocking; xử lý partial result hoặc trạng thái chưa sẵn sàng |
| Completion | Yêu cầu đã hoàn tất hoặc thất bại | Đọc kết quả, số byte, trạng thái và lỗi từ completion |

Readiness không bảo đảm toàn bộ dữ liệu đã sẵn sàng. Completion thường gắn với một yêu cầu cụ thể, nhưng vẫn phải kiểm tra số byte và trạng thái thực tế.

## 7. Buffering và chi phí sao chép

I/O thường sử dụng buffer để gom dữ liệu trước khi truyền hoặc để giữ dữ liệu vừa nhận. Buffer có thể nằm ở:

- Bộ nhớ của ứng dụng.
- Buffer do runtime hoặc thư viện quản lý.
- Kernel buffer.
- Buffer của driver hoặc thiết bị.
- Bộ nhớ DMA hoặc vùng nhớ chuyên dụng.

Một đường I/O có thể sao chép dữ liệu qua nhiều buffer. Mỗi lần copy tiêu tốn CPU và băng thông bộ nhớ; buffer quá lớn làm tăng footprint, còn buffer quá nhỏ có thể tăng số lần system call hoặc request.

### Buffering giúp gì?

- Gom nhiều lần ghi nhỏ thành batch lớn.
- Giảm số lần gọi hệ điều hành hoặc thiết bị.
- Tách tốc độ producer và consumer trong giới hạn buffer.
- Cho phép runtime đọc trước hoặc ghi trễ để cải thiện throughput.

### Buffering đánh đổi điều gì?

- Dữ liệu có thể chưa được gửi/ghi ngay khi ứng dụng gọi write.
- Buffer cần bộ nhớ và vòng đời rõ ràng.
- Khi lỗi xảy ra, cần biết bao nhiêu dữ liệu đã được tiêu thụ hoặc commit.
- Dữ liệu chưa flush có thể mất khi process hoặc máy bị dừng bất ngờ.

## 8. Flush, close và durability

Một lời gọi ghi thành công không nhất thiết đồng nghĩa dữ liệu đã bền vững trên thiết bị lưu trữ.

Với file I/O có buffering:

1. Ứng dụng ghi dữ liệu vào buffer.
2. Runtime hoặc kernel có thể giữ dữ liệu trong cache.
3. Dữ liệu được flush xuống tầng tiếp theo.
4. Thiết bị có thể ghi vào cache nội bộ.
5. Dữ liệu chỉ đạt mức durability theo semantics và cơ chế đồng bộ mà nền tảng cung cấp.

Các thao tác thường có ý nghĩa khác nhau:

- **Flush buffer:** đẩy dữ liệu khỏi buffer của ứng dụng/runtime tới tầng tiếp theo; chưa chắc đã bảo đảm vật lý.
- **Close handle:** kết thúc việc sử dụng handle và có thể kích hoạt flush theo API; không nên mặc định close luôn bảo đảm durability.
- **Sync-to-storage operation:** yêu cầu hệ thống đồng bộ dữ liệu/metadata theo semantics của API và thiết bị.

Nếu ứng dụng cần bảo đảm dữ liệu quan trọng tồn tại sau crash/power loss, cần hiểu rõ contract của filesystem, API sync, thiết bị và thứ tự ghi. Durability thường là yêu cầu cao hơn việc write trả về thành công.

## 9. I/O có thể hoàn tất một phần

Một thao tác đọc/ghi có thể xử lý ít byte hơn số byte yêu cầu:

- Read trả số byte hiện có, không nhất thiết lấp đầy buffer.
- Write có thể ghi một phần do buffer, socket, signal hoặc điều kiện thiết bị.
- Non-blocking operation có thể chỉ xử lý phần dữ liệu sẵn sàng.
- API có thể trả trạng thái cần tiếp tục thay vì báo lỗi toàn bộ.

Ví dụ:

    total_written = 0
    while total_written < buffer.length:
        n = write_nonblocking(handle, buffer[total_written:])
        if n > 0:
            total_written += n
        else if n == WOULD_BLOCK:
            wait_until_writable(handle)
        else:
            handle_error()

Đây là pseudocode minh họa. API thực tế có thể dùng mã trả về, exception, completion event hoặc trạng thái riêng.

**Không được giả định một lần write luôn ghi hết buffer.** Cần kiểm tra số byte đã xử lý và tiếp tục theo đúng semantics của API.

## 10. EOF, zero bytes và dữ liệu chưa sẵn sàng

Kết quả đọc không có dữ liệu có thể mang nhiều ý nghĩa:

- **EOF (end of file/stream):** nguồn đã kết thúc bình thường theo semantics của API.
- **Would block / not ready:** hiện chưa có dữ liệu, cần chờ readiness hoặc thử lại sau.
- **Zero-length request:** bên gọi yêu cầu đọc 0 byte; ý nghĩa phụ thuộc API.
- **Connection closed:** peer đã đóng hoặc kết thúc stream.
- **Device-specific status:** thiết bị có thể có trạng thái riêng.

Không nên coi mọi kết quả 0 byte là cùng một loại. Cần xem tài liệu API, trạng thái socket/file và mã lỗi đi kèm.

## 11. Phân loại lỗi I/O

Phân loại lỗi giúp quyết định nên retry, dừng, báo người dùng hay giải phóng tài nguyên.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Transient** | Tạm thời quá tải, interrupted operation, network reset có thể phục hồi | Retry có giới hạn và backoff nếu thao tác an toàn |
| **Permanent** | Đường dẫn sai, quyền bị từ chối, định dạng không hỗ trợ | Báo lỗi và yêu cầu sửa cấu hình/đầu vào |
| **Resource exhaustion** | Hết file descriptor, buffer, connection hoặc queue capacity | Giải phóng tài nguyên, giảm concurrency hoặc tăng capacity có kiểm soát |
| **Timeout** | Không hoàn tất trong thời hạn | Hủy/chấm dứt chờ theo contract, xử lý kết quả không chắc chắn |
| **Partial completion** | Chỉ đọc/ghi được một phần dữ liệu | Tiếp tục phần còn lại hoặc xử lý trạng thái một phần |
| **Device failure** | Thiết bị mất kết nối, lỗi phần cứng, media error | Kiểm tra thiết bị, chuyển failover hoặc báo lỗi |
| **Protocol/application error** | Peer gửi dữ liệu sai, status code lỗi, schema không hợp lệ | Xử lý theo giao thức, không retry mù quáng |
| **Cancellation** | Request hoặc task bị hủy | Dừng nếu có thể, cleanup và không công bố kết quả dở dang |

Một mã lỗi có thể biểu hiện khác nhau giữa hệ điều hành và thiết bị. Cần giữ lại thông tin gốc đủ để chẩn đoán thay vì gom mọi trường hợp thành «I/O failed».

## 12. Lỗi transient và retry

Lỗi transient có thể biến mất nếu thử lại sau một khoảng thời gian. Ví dụ, dịch vụ tạm quá tải hoặc kết nối mạng bị gián đoạn ngắn. Nhưng retry không phải lúc nào cũng an toàn.

### Exponential backoff

Một chính sách phổ biến là tăng khoảng chờ sau mỗi lần retry:

[
t_n = min(t_{max}, t_0 	imes 2^n)
]

Trong thực tế thường thêm **jitter** (độ ngẫu nhiên) để nhiều client không retry cùng lúc:

[
t_n' = operatorname{random}(0, t_n)
]

Đây là công thức minh họa; hệ thống có thể dùng full jitter, equal jitter hoặc chính sách khác.

### Giới hạn retry

- Đặt số lần retry tối đa hoặc deadline tổng.
- Không retry lỗi permanent như permission denied hoặc invalid path.
- Tôn trọng retry-after hoặc tín hiệu quá tải từ server nếu có.
- Tránh retry đồng thời ở nhiều tầng làm số lần gọi nhân lên.
- Ghi metric về retry count và nguyên nhân.

## 13. Idempotency và side effect khi retry

Một thao tác **idempotent** có thể được thực hiện lặp lại mà kết quả nghiệp vụ cuối cùng vẫn tương đương với một lần thực hiện, theo contract của thao tác.

Ví dụ, đọc một file ở offset cố định thường có thể lặp lại an toàn nếu trạng thái nguồn không đổi. Nhưng gửi lệnh «tạo đơn hàng» hoặc «trừ tiền» có thể tạo side effect lần nữa nếu lần đầu đã được server thực hiện nhưng phản hồi bị mất.

Khi timeout, client có thể không biết thao tác đã được thực hiện hay chưa. Vì vậy:

- Dùng idempotency key hoặc transaction ID nếu API hỗ trợ.
- Kiểm tra trạng thái trước khi retry side effect.
- Phân biệt «không nhận được response» với «server chưa thực hiện».
- Dùng deduplication hoặc transaction semantics ở phía server.

**Timeout không chứng minh thao tác thất bại.** Nó chỉ cho biết bên chờ không nhận được kết quả trong thời hạn.

## 14. Timeout, deadline và cancellation

- **Timeout:** giới hạn thời gian chờ cho một thao tác hoặc một bước.
- **Deadline:** thời điểm cuối cùng mà toàn bộ công việc được phép hoàn tất.
- **Cancellation:** yêu cầu dừng công việc không còn cần thiết.

Nếu một request đi qua nhiều dịch vụ, đặt timeout riêng dài cho từng bước có thể khiến tổng thời gian vượt mục tiêu. Truyền deadline xuyên suốt giúp các bước downstream biết còn bao nhiêu thời gian.

### Cancellation không luôn dừng thiết bị ngay lập tức

Một I/O request có thể đã được gửi tới thiết bị hoặc remote service. Hủy task ở runtime có thể chỉ ngừng chờ hoặc bỏ qua completion; nó không nhất thiết đảo ngược side effect đã xảy ra.

Khi cancellation:

- Xác định API có hỗ trợ hủy I/O thật hay không.
- Đảm bảo callback/completion muộn không ghi đè trạng thái đã hủy.
- Giải phóng buffer/handle theo đúng thời điểm an toàn.
- Ghi nhận kết quả chưa chắc chắn nếu thao tác từ xa có thể đã được thực hiện.

## 15. File descriptor, handle và giới hạn mở tài nguyên

Hệ điều hành thường biểu diễn tệp, socket, pipe hoặc tài nguyên I/O bằng **descriptor/handle**. Đây là định danh để process tham chiếu tới tài nguyên đã mở.

Số lượng handle có giới hạn:

- Giới hạn theo process.
- Giới hạn toàn hệ thống.
- Giới hạn của runtime hoặc thư viện.
- Giới hạn riêng của thiết bị/dịch vụ.

Nếu chương trình mở file/socket nhưng không đóng đúng lúc, số handle đang dùng tăng dần. Khi chạm giới hạn, thao tác mở mới có thể thất bại dù bộ nhớ heap vẫn còn.

### Nguyên nhân thường gặp

- Quên close trong nhánh lỗi hoặc exception.
- Connection pool không trả connection.
- Mỗi request mở một file/socket nhưng không cleanup.
- Retry tạo handle mới trong khi handle cũ còn sống.
- Timer/callback giữ tài nguyên lâu hơn vòng đời nghiệp vụ.

### Nguyên tắc quản lý

- Mở tài nguyên trong scope rõ ràng.
- Đóng trong mọi đường success, error, timeout và cancellation.
- Dùng scope guard/context manager hoặc cơ chế cleanup tương ứng.
- Theo dõi số handle mở, số connection idle/in-use và tuổi tài nguyên.
- Không giữ handle lâu hơn nhu cầu chỉ vì tiện tái sử dụng nếu pool không có giới hạn.

## 16. Connection pool và giới hạn kết nối

Connection pool giữ một số kết nối đã tạo để tái sử dụng, tránh chi phí handshake hoặc khởi tạo lặp lại. Pool có giới hạn vì mỗi kết nối tiêu tốn socket, bộ nhớ, trạng thái server và đôi khi cả transaction context.

Một pool cần quản lý:

- **Maximum size:** số kết nối tối đa.
- **Minimum/idle size:** số kết nối giữ sẵn.
- **Acquire timeout:** thời gian chờ lấy connection.
- **Idle timeout/lifetime:** thời gian giữ kết nối nhàn rỗi hoặc tuổi tối đa.
- **Validation/health check:** xác định connection còn dùng được không.
- **Return/release:** đưa connection về pool sau khi hoàn tất.

### Pool exhaustion

Nếu mọi connection đều đang được mượn, request mới phải chờ. Nguyên nhân có thể là:

- Tải vượt capacity.
- Query chạy lâu hoặc transaction giữ connection quá lâu.
- Connection bị rò rỉ, không được trả về.
- Downstream chậm.
- Retry làm số request in-flight tăng.

Tăng pool size không phải lúc nào cũng tốt. Database có giới hạn connection và có thể chậm hơn khi bị quá tải. Cần đặt giới hạn phù hợp với capacity của downstream.

## 17. Buffer, queue và memory limit

Buffer và queue là tài nguyên hữu hạn dù chúng nằm trong RAM:

- Socket send/receive buffer.
- Buffer đọc/ghi file.
- Queue chứa I/O request đang chờ.
- Completion queue.
- Buffer pool của thiết bị.
- DMA ring hoặc descriptor ring.

Nếu producer ghi nhanh hơn consumer đọc, buffer đầy. Hệ thống có thể block producer, trả trạng thái would-block, drop dữ liệu hoặc báo lỗi tùy contract.

### Backpressure

Backpressure truyền tín hiệu về phía producer khi consumer hoặc thiết bị không theo kịp. Các cách thường gặp:

- Bounded queue theo số item hoặc tổng byte.
- Giới hạn số I/O request in-flight.
- Chờ readiness hoặc completion trước khi gửi batch tiếp.
- Giảm tốc producer hoặc tạm dừng nhận request.
- Drop/coalesce dữ liệu chỉ khi semantics cho phép.

Không nên dùng queue vô hạn để che giấu downstream chậm; backlog sẽ tiêu thụ bộ nhớ và làm latency tăng.

## 18. Queue depth và throughput của thiết bị

Một thiết bị có thể xử lý nhiều yêu cầu I/O đồng thời. **Queue depth** là số yêu cầu đang chờ hoặc đang được thiết bị xử lý, tùy cách đo.

- Queue depth quá thấp có thể không tận dụng hết khả năng thiết bị.
- Queue depth quá cao có thể tăng queueing latency và làm yêu cầu quan trọng phải chờ.
- Tối ưu queue depth phụ thuộc loại thiết bị, kích thước I/O, workload và mục tiêu latency/throughput.

### Ví dụ

Một ổ lưu trữ có thể đạt throughput cao khi có nhiều request độc lập đang chờ. Nhưng nếu ứng dụng gửi hàng nghìn request nhỏ cùng lúc, queueing delay có thể tăng đáng kể. Tăng concurrency có thể cải thiện throughput tới một điểm rồi làm latency xấu đi.

Không có một queue depth tối ưu phổ quát cho mọi thiết bị. Cần đo trên workload và phần cứng mục tiêu.

## 19. Network I/O: giới hạn và lỗi thường gặp

Network I/O có thêm các yếu tố:

- Latency truyền qua mạng và xử lý ở peer.
- Packet loss, retransmission và congestion.
- Connection setup, TLS handshake và DNS lookup.
- Connection reset, peer close và timeout.
- Giới hạn socket, ephemeral port, buffer và connection pool.

### TCP là byte stream

Với TCP, ứng dụng nhận một luồng byte có thứ tự, không phải các message boundary tự nhiên. Một lần send không bảo đảm tương ứng một lần recv. Dữ liệu có thể đến thành nhiều phần hoặc nhiều lần ghi được gộp lại.

Ứng dụng cần framing protocol, ví dụ length prefix, delimiter hoặc cấu trúc message xác định. Không nên giả định một lần read trả đúng một message hoàn chỉnh.

### Peer đóng kết nối

Peer có thể đóng bình thường, reset kết nối hoặc ngừng phản hồi. Ứng dụng cần phân biệt EOF, connection reset, timeout và lỗi protocol. Sau lỗi, không nên tiếp tục dùng socket đã ở trạng thái không hợp lệ.

## 20. File và storage I/O: cache, flush và lỗi thiết bị

Đọc/ghi tệp có thể tương tác với page cache, filesystem, block layer, driver và thiết bị lưu trữ. Một lần đọc có thể được phục vụ từ RAM cache mà không cần truy cập thiết bị vật lý; một lần ghi có thể được buffer trước khi flush.

Các nguyên nhân lỗi:

- File không tồn tại hoặc đường dẫn không hợp lệ.
- Quyền truy cập bị từ chối.
- Hết dung lượng hoặc quota.
- Thiết bị tháo rời hoặc mất kết nối.
- Media error hoặc lỗi controller.
- Filesystem read-only hoặc chuyển sang trạng thái lỗi.
- I/O bị timeout hoặc bị hủy.

### Kiểm tra sau lỗi

- Xác định thao tác đang đọc hay ghi và offset nào.
- Xem số byte đã hoàn tất.
- Xem handle còn hợp lệ không.
- Xác định dữ liệu có thể đã được ghi một phần hay chưa.
- Phân biệt lỗi thiết bị, lỗi filesystem, lỗi quyền và lỗi ứng dụng.
- Nếu cần durability, xác định dữ liệu đã flush/sync tới mức nào.

## 21. Device failure và thiết bị biến mất

Thiết bị có thể không còn sẵn sàng trong suốt vòng đời ứng dụng:

- USB hoặc thiết bị ngoại vi bị rút.
- Ổ lưu trữ bị disconnect hoặc controller reset.
- Camera/microphone bị hệ thống thu hồi quyền.
- Socket mất peer hoặc interface mạng thay đổi.
- Driver báo lỗi hoặc thiết bị cần khởi tạo lại.

Ứng dụng không nên giả định handle mở thành công sẽ hợp lệ mãi mãi. Cần xử lý trạng thái device unavailable, reinitialize, reconnect hoặc failover theo khả năng của thiết bị.

### Tránh dùng handle cũ sau reconnect

Sau khi kết nối lại, handle hoặc session mới có thể đại diện cho một phiên khác. Không nên tái sử dụng trạng thái cũ nếu API yêu cầu tạo lại buffer, đăng ký callback hoặc xác thực lại quyền.

## 22. Lỗi thiết bị và lỗi phần mềm khác nhau thế nào?

Một thao tác thất bại có thể đến từ nhiều tầng:

| Tầng | Ví dụ | Hướng điều tra |
| --- | --- | --- |
| **Application** | Dữ liệu sai định dạng, offset vượt phạm vi | Kiểm tra input và invariant |
| **Runtime/library** | Buffer hết, handle đã đóng, state không hợp lệ | Kiểm tra lifecycle và API contract |
| **Operating system** | Permission denied, descriptor exhaustion, interrupted syscall | Kiểm tra quyền, giới hạn và trạng thái process |
| **Driver/controller** | Device reset, request timeout, controller error | Xem system log và trạng thái driver |
| **Physical/remote device** | Mất kết nối, media failure, peer unavailable | Kiểm tra thiết bị, mạng hoặc dịch vụ từ xa |

Không nên retry vô hạn một lỗi do quyền hoặc thiết bị đã hỏng. Cũng không nên coi mọi lỗi hệ điều hành là lỗi phần cứng; cần giữ mã lỗi và context của thao tác.

## 23. Resource leak và cạn tài nguyên I/O

Resource leak xảy ra khi chương trình không giải phóng tài nguyên sau khi không còn sử dụng. Với I/O, tài nguyên bị rò rỉ có thể là:

- File descriptor hoặc OS handle.
- Socket hoặc database connection.
- Buffer native hoặc device buffer.
- I/O request đang in-flight.
- Subscription/completion registration.
- Lock, slot hoặc permit trong pool.

### Dấu hiệu

- Số handle/socket tăng theo thời gian.
- Mở file mới thất bại dù dung lượng đĩa còn.
- Connection pool không có connection idle dù tải đã giảm.
- Queue in-flight không giảm sau khi request kết thúc.
- Memory tăng do buffer hoặc request context còn được giữ.
- Lỗi chỉ xuất hiện sau nhiều giờ/ngày hoạt động.

### Cách phòng tránh

- Gắn tài nguyên với scope hoặc owner rõ ràng.
- Cleanup trong mọi đường thoát.
- Dùng timeout cho thao tác và connection.
- Đếm acquire/release và cảnh báo khi số tài nguyên lệch.
- Kiểm tra cancellation có giải phóng tài nguyên hay chỉ ngừng chờ.
- Có quy trình phục hồi khi thiết bị hoặc peer biến mất.

## 24. Công việc I/O và thứ tự hoàn tất

Nếu gửi nhiều yêu cầu I/O, thứ tự completion có thể khác thứ tự submit:

    submit read A
    submit read B
    submit read C

    completion: B, C, A

Điều này bình thường nếu các yêu cầu độc lập. Nếu dữ liệu cần được áp dụng theo thứ tự, ứng dụng phải:

- Gắn sequence number hoặc offset.
- Buffer kết quả tới khi đủ thứ tự.
- Chỉ cho phép một yêu cầu in-flight trên vùng cần tuần tự.
- Dùng transaction hoặc protocol có thứ tự.

Không nên suy ra thứ tự hoàn tất từ thứ tự gọi API. Cũng cần xem API có cho phép nhiều thao tác đồng thời trên cùng handle hay không.

## 25. Retry storm và quá tải dây chuyền

Khi thiết bị hoặc dịch vụ chậm, nhiều client có thể timeout gần cùng lúc rồi retry. Nếu tất cả retry ngay lập tức, số yêu cầu tăng đúng lúc hệ thống đang quá tải.

Đây là **retry storm**. Nó có thể tạo vòng lặp:

1. Dịch vụ chậm.
2. Client timeout.
3. Client retry đồng loạt.
4. Queue và tải tăng.
5. Dịch vụ chậm hơn.
6. Nhiều client timeout và retry thêm.

Biện pháp:

- Exponential backoff và jitter.
- Retry budget hoặc giới hạn số lần.
- Circuit breaker khi downstream liên tục thất bại.
- Admission control và concurrency limit.
- Idempotency key cho side effect.
- Tôn trọng Retry-After hoặc tín hiệu quá tải.

Retry chỉ hữu ích khi thao tác có khả năng phục hồi và chính sách retry không làm tăng tải vượt capacity.

## 26. Circuit breaker và failover

**Circuit breaker** là cơ chế tạm ngừng gửi yêu cầu tới một dependency đang lỗi liên tục, thay vì tiếp tục tạo thêm timeout và retry. Sau một thời gian, hệ thống thử lại có kiểm soát để xác định dependency đã phục hồi chưa.

Các trạng thái khái quát:

- **Closed:** cho phép request đi qua; theo dõi lỗi.
- **Open:** tạm từ chối hoặc fallback nhanh khi dependency vượt ngưỡng lỗi.
- **Half-open:** cho phép một số request thử để kiểm tra phục hồi.

**Failover** chuyển sang thiết bị, endpoint hoặc replica khác nếu hệ thống có phương án dự phòng.

Hai cơ chế cần semantics rõ: dữ liệu có đồng bộ không, request có idempotent không, chuyển endpoint có làm thay đổi session không, và khi nào quay về dependency chính.

## 27. Đo lường và quan sát I/O

Để tìm đúng điểm nghẽn, cần đo cả latency, throughput, queue và tài nguyên:

| Metric | Ý nghĩa |
| --- | --- |
| **I/O latency** | Thời gian từ submit tới completion |
| **Queueing delay** | Thời gian chờ trước khi thiết bị/worker bắt đầu xử lý |
| **Service time** | Thời gian xử lý ở thiết bị hoặc dependency |
| **Throughput** | Số request hoặc byte hoàn tất mỗi giây |
| **Bytes/read-write count** | Lượng dữ liệu và số thao tác |
| **Partial completion rate** | Tỷ lệ thao tác chỉ xử lý một phần |
| **Error/timeout rate** | Tỷ lệ lỗi theo loại và dependency |
| **Retry count** | Số lần thử lại và phân bố nguyên nhân |
| **Open handles/sockets** | Số tài nguyên đang mở |
| **Pool active/idle/waiters** | Trạng thái connection hoặc worker pool |
| **Queue depth/age** | Số yêu cầu chờ và tuổi yêu cầu lâu nhất |
| **Buffer memory** | Bộ nhớ đang giữ cho I/O |

### Phân tích theo percentile

Average latency có thể che giấu một nhóm yêu cầu chờ rất lâu. Theo dõi p50, p95 và p99 giúp nhận diện tail latency. Cần ghép metric với kích thước request, loại thiết bị, endpoint và trạng thái tải.

## 28. Quy trình chẩn đoán sự cố I/O

1. **Xác định tài nguyên:** file, socket, database connection, thiết bị hay buffer?
2. **Xác định thao tác:** read, write, flush, connect, accept, ioctl hoặc completion nào?
3. **Tách các pha thời gian:** queueing, submission, device/service, transfer và completion.
4. **Kiểm tra trạng thái:** blocking, non-blocking, async, partial completion hay timeout?
5. **Phân loại lỗi:** transient, permanent, resource exhaustion, device failure hay protocol error?
6. **Kiểm tra giới hạn:** handle count, connection pool, queue depth, buffer và in-flight request.
7. **Kiểm tra vòng đời:** tài nguyên có được close/release sau success, error và cancellation không?
8. **Đối chiếu thiết bị/dependency:** system log, driver status, network health hoặc service metrics.
9. **Kiểm tra retry:** có retry storm, thiếu backoff hoặc thao tác không idempotent không?
10. **Thử lại với tải kiểm soát:** đo latency, throughput, error rate và resource count trước/sau thay đổi.

Một lỗi I/O cần có context: loại tài nguyên, operation, offset/endpoint, số byte đã xử lý, thời gian chờ, mã lỗi và trạng thái cancellation. Log thông tin nhạy cảm cần được giới hạn theo chính sách bảo mật.

## 29. Ví dụ vận dụng: dịch vụ upload tệp

Một server nhận upload từ nhiều client và ghi tệp vào storage.

### Những điểm có thể nghẽn

- Client gửi chậm làm connection và buffer bị giữ lâu.
- Storage queue đầy khiến write latency tăng.
- Worker blocking chờ flush làm cạn pool.
- Tệp lớn chiếm buffer RAM nếu server giữ toàn bộ nội dung trước khi ghi.
- Client retry sau timeout có thể tạo upload trùng.
- File handle không được đóng khi client disconnect.

### Thiết kế có kiểm soát

- Stream dữ liệu theo chunk thay vì giữ toàn bộ tệp trong RAM.
- Giới hạn upload size và số upload đồng thời.
- Dùng bounded queue giữa network receiver và storage writer.
- Áp dụng backpressure khi storage không theo kịp.
- Ghi vào file tạm rồi commit/rename theo semantics filesystem khi hoàn tất.
- Xử lý partial write và kiểm tra số byte đã ghi.
- Cleanup file tạm và handle khi timeout/cancellation.
- Dùng upload ID/idempotency để xử lý retry.
- Theo dõi storage latency, queue age, open handles và buffer bytes.

Thiết kế cần xác định rõ thời điểm upload được coi là hoàn tất và mức durability mà API hứa với client.

## 30. Checklist thiết kế và vận hành

- [ ] Xác định I/O resource và giới hạn của OS/runtime/device.
- [ ] Chọn blocking, non-blocking, readiness hay completion theo workload.
- [ ] Đo queueing delay riêng với service/transfer time.
- [ ] Xử lý partial read/write và EOF theo đúng API contract.
- [ ] Phân biệt lỗi transient, permanent, timeout, cancellation và device failure.
- [ ] Retry có giới hạn, backoff, jitter và idempotency khi cần.
- [ ] Truyền deadline xuyên suốt các dependency.
- [ ] Giới hạn số handle, socket, connection, buffer và request in-flight.
- [ ] Dùng bounded queue và backpressure.
- [ ] Close/release tài nguyên trong mọi đường success/error/cancel.
- [ ] Kiểm tra pool exhaustion và thời gian giữ connection.
- [ ] Hiểu flush/close/sync và durability cần thiết.
- [ ] Theo dõi latency percentiles, throughput, error rate và retry rate.
- [ ] Kiểm tra device removal, reconnect, reset và failover.
- [ ] Kiểm thử tải cao, partial completion, timeout và mất thiết bị.

## 31. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «CPU thấp nghĩa I/O nhanh.» | CPU có thể rảnh trong khi thread chờ thiết bị hoặc dependency. |
| «Write trả thành công nghĩa dữ liệu đã nằm bền vững trên thiết bị.» | Dữ liệu có thể còn trong buffer/cache; durability phụ thuộc flush/sync và contract nền tảng. |
| «Một lần read luôn trả đủ buffer.» | Read có thể trả dữ liệu một phần hoặc EOF theo semantics API. |
| «Một lần write luôn ghi hết dữ liệu.» | Partial write có thể xảy ra; phải theo dõi số byte đã ghi. |
| «Timeout chứng minh remote operation thất bại.» | Server có thể đã thực hiện side effect nhưng response đến muộn hoặc bị mất. |
| «Retry luôn giúp phục hồi.» | Retry lỗi permanent hoặc retry không idempotent có thể gây hỏng dữ liệu và tăng tải. |
| «Non-blocking nghĩa không cần chờ.» | Caller có thể cần đợi readiness/completion hoặc thử lại sau. |
| «Async I/O luôn dùng native async của thiết bị.» | Runtime có thể dùng worker pool để bọc blocking call. |
| «Tăng connection pool luôn tăng throughput.» | Downstream có giới hạn; pool quá lớn có thể làm dịch vụ đích quá tải. |
| «Queue vô hạn giúp hấp thụ mọi đợt tải.» | Queue vô hạn có thể làm memory và latency tăng tới mức cạn tài nguyên. |
| «Handle mở được thì dùng được mãi.» | Thiết bị, peer hoặc quyền có thể thay đổi; handle có thể trở nên invalid. |
| «Close luôn đồng nghĩa flush bền vững.» | Semantics close và durability phụ thuộc API, filesystem và thiết bị. |

## 32. Tự kiểm tra

**Câu 1.** Vì sao một server có thể CPU thấp nhưng vẫn có latency I/O cao?

**Câu 2.** Queueing delay khác service time của thiết bị như thế nào?

**Câu 3.** Một non-blocking read trả WOULD_BLOCK. Bên gọi nên hiểu và xử lý thế nào?

**Câu 4.** Vì sao phải xử lý partial write thay vì giả định một lần write ghi hết buffer?

**Câu 5.** Một client timeout khi tạo đơn hàng. Vì sao retry ngay có thể tạo đơn trùng?

**Câu 6.** Vì sao connection pool có giới hạn và acquire timeout?

**Câu 7.** Nếu file write trả thành công, có thể kết luận dữ liệu đã bền vững qua mất điện không?

**Câu 8.** Producer tạo I/O request nhanh hơn thiết bị xử lý. Cơ chế nào giúp kiểm soát backlog?

**Câu 9.** Vì sao retry đồng loạt sau một đợt timeout có thể làm dependency chậm hơn?

**Câu 10.** Một thiết bị USB bị rút sau khi handle đã mở. Ứng dụng cần giả định gì về handle và trạng thái I/O?

### Gợi ý đáp án

1. Thread có thể đang blocked chờ I/O hoặc worker pool hết slot; CPU không bận nhưng yêu cầu vẫn chưa hoàn tất.
2. Queueing delay là thời gian chờ trước khi được xử lý; service time là thời gian thiết bị/dependency thực hiện thao tác.
3. Hiện chưa có dữ liệu sẵn sàng mà không chờ; đợi readiness/event hoặc thử lại theo API, tránh busy waiting.
4. API có thể chỉ ghi một phần; cần cộng dồn số byte, tiếp tục phần còn lại hoặc xử lý lỗi đúng offset.
5. Server có thể đã tạo đơn nhưng response bị mất; retry tạo side effect lần hai nếu không có idempotency/deduplication.
6. Connection tiêu tốn tài nguyên client và server; giới hạn bảo vệ capacity, acquire timeout ngăn request chờ vô hạn.
7. **Không.** Dữ liệu có thể còn trong cache/buffer; cần semantics sync/durability phù hợp với filesystem và thiết bị.
8. Bounded queue, giới hạn in-flight, backpressure và admission control.
9. Nhiều client tạo tải retry cùng lúc, làm queue và service time tăng, gây thêm timeout.
10. Handle có thể không còn hợp lệ; cần xử lý device removal/error, dừng thao tác không thể tiếp tục, cleanup và khởi tạo lại/reconnect theo API.

## 33. Ghi nhớ

Khi một thao tác I/O chậm hoặc thất bại, hãy hỏi:

1. **Đang chờ ở đâu?** Queue, thread, kernel, driver, thiết bị hay remote service?
2. **Tốn thời gian ở pha nào?** Submission, queueing, transfer, service hay completion?
3. **Hoàn tất được bao nhiêu?** Toàn bộ, một phần, EOF, would-block hay không rõ trạng thái?
4. **Lỗi thuộc loại nào?** Transient, permanent, timeout, resource exhaustion, device failure hay protocol?
5. **Tài nguyên nào đang bị giữ?** Handle, socket, connection, buffer, queue hay I/O request?
6. **Có giới hạn và phục hồi không?** Backpressure, retry budget, deadline, cleanup, reconnect và failover đã rõ chưa?

I/O có chi phí chờ, truyền dữ liệu, queueing và quản lý tài nguyên. Lời gọi thành công không nhất thiết có nghĩa dữ liệu đã được ghi bền vững; một thao tác có thể hoàn tất một phần; timeout không chứng minh side effect từ xa chưa xảy ra. Thiết kế runtime cần phân loại lỗi, retry an toàn, kiểm soát số handle/connection/buffer và áp dụng backpressure để tải không vượt capacity của thiết bị.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu chi phí I/O và giới hạn tài nguyên giúp giải thích latency dù CPU rảnh, tránh cạn handle/connection, bảo vệ dữ liệu khi lỗi thiết bị và duy trì throughput ổn định dưới tải thực tế.
