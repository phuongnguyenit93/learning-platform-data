# Đọc ghi một phần, hết dữ liệu, thử lại và lỗi bị gián đoạn

Một lời gọi đọc hoặc ghi thường nhận vào kích thước dữ liệu mong muốn, nhưng kết quả thực tế không nhất thiết bằng kích thước đó. Một lần đọc có thể chỉ trả về một phần dữ liệu hiện có; một lần ghi có thể chỉ chuyển được một số byte; luồng có thể kết thúc; thao tác có thể tạm thời chưa sẵn sàng hoặc bị gián đoạn bởi một sự kiện bên ngoài.

Vì vậy, chương trình cần phân biệt **partial I/O**, **EOF (end of file/end of stream)**, **would-block**, **interruption** và lỗi thực sự. Nếu nhầm các trạng thái này, chương trình có thể cắt cụt dữ liệu, lặp vô hạn, mất byte, xử lý trùng hoặc giải phóng buffer quá sớm.

Bài học thuộc chương **Nhập xuất** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho file, socket, pipe, thiết bị, buffer, API đồng bộ và I/O bất đồng bộ; cách biểu diễn kết quả và mã lỗi phụ thuộc hệ điều hành/runtime.

## 1. Yêu cầu đọc/ghi và số byte thực tế

Một thao tác I/O thường có hai đại lượng:

- **Requested length:** số byte chương trình muốn đọc hoặc ghi.
- **Transferred length:** số byte thực tế được thao tác chuyển trong lần gọi đó.

Hai giá trị có thể khác nhau. Ví dụ, chương trình yêu cầu đọc 4.096 byte nhưng chỉ có 1.200 byte hiện sẵn trong pipe. API có thể trả về 1.200 byte thành công. Điều này không nhất thiết là lỗi hoặc EOF.

Tương tự, chương trình yêu cầu ghi 8.000 byte vào socket nhưng hệ thống chỉ chấp nhận 2.500 byte trong lần gọi hiện tại. Phần còn lại vẫn thuộc trách nhiệm của caller nếu giao thức yêu cầu gửi toàn bộ payload.

### 1.1. Kết quả I/O cần được diễn giải theo hợp đồng API

Một kết quả có thể biểu diễn:

| Kết quả | Ý nghĩa khái quát |
| --- | --- |
| Số byte lớn hơn 0 và nhỏ hơn yêu cầu | Có tiến triển một phần |
| Số byte bằng yêu cầu | Đã chuyển đủ trong lần gọi |
| Số byte bằng 0 khi đọc stream | Thường báo EOF theo hợp đồng API |
| Would-block / try-again | Hiện chưa thể tiến triển mà không chờ |
| Interrupted | Thao tác bị gián đoạn; có thể cần thử lại |
| Error | Thao tác thất bại theo mã lỗi cụ thể |

Không nên giả định mọi API dùng số 0 và số âm giống nhau. Một số API trả số byte; một số trả status/result object; một số ném exception. Hãy đọc đúng hợp đồng của handle và loại I/O.

## 2. Đọc một phần (short read)

**Short read** xảy ra khi thao tác đọc trả về ít byte hơn số byte yêu cầu, dù không nhất thiết có lỗi.

Nguyên nhân thường gặp:

- Stream/socket hiện chỉ có một phần dữ liệu.
- Pipe hoặc terminal trả về dữ liệu đang có thay vì chờ đủ kích thước buffer.
- File có ít byte hơn số byte yêu cầu ở cuối file.
- API được thiết kế để trả về ngay khi có một lượng dữ liệu khả dụng.
- Đọc bất đồng bộ hoàn tất với số byte nhỏ hơn độ dài buffer.

Ví dụ:

```text
Caller yêu cầu: 4.096 byte
Lần đọc 1:      1.200 byte
Lần đọc 2:      2.000 byte
Lần đọc 3:        896 byte
Tổng cộng:      4.096 byte
```

Nếu ứng dụng cần đúng 4.096 byte để parse một header hoặc record, nó phải tích lũy dữ liệu qua nhiều lần đọc cho tới khi đủ, gặp EOF, timeout hoặc lỗi.

### 2.1. Short read không đồng nghĩa EOF

Nếu lần đọc trả 1.200 byte trong khi yêu cầu 4.096 byte, chỉ có thể kết luận đã nhận 1.200 byte. Không thể kết luận stream đã kết thúc. Có thể phần còn lại sẽ tới sau.

EOF thường được nhận biết bằng kết quả riêng do API quy định, chẳng hạn một lần đọc stream trả 0 byte khi yêu cầu có độ dài lớn hơn 0. Một số API dùng trạng thái EOF hoặc exception riêng.

## 3. EOF: hết dữ liệu hay hết luồng?

**EOF (End of File)** là trạng thái cho biết không còn dữ liệu để đọc từ nguồn theo ngữ nghĩa của API tại thời điểm đó.

Ý nghĩa cụ thể phụ thuộc loại nguồn:

- Với file thông thường, vị trí đọc hiện tại đã tới cuối nội dung file.
- Với stream socket, phía gửi đã đóng hướng gửi một cách có trật tự; phía nhận không còn byte mới từ hướng đó.
- Với pipe, không còn writer nào giữ đầu ghi và dữ liệu buffer đã được đọc hết.
- Với một số thiết bị hoặc API đặc thù, EOF có thể được biểu diễn bằng status riêng.

### 3.1. EOF khác với dữ liệu tạm thời chưa có

Với socket non-blocking:

- Không có dữ liệu ngay lúc này nhưng kết nối vẫn mở: thường trả would-block/try-again.
- Phía bên kia đóng hướng gửi và dữ liệu đã đọc hết: có thể trả EOF.

Hai trạng thái này không thể thay thế nhau. Nếu xem would-block là EOF, chương trình có thể đóng kết nối quá sớm. Nếu xem EOF là would-block rồi chờ mãi, chương trình có thể không kết thúc.

### 3.2. EOF không nhất thiết là lỗi

Đọc tới EOF thường là kết thúc bình thường của một luồng file hoặc stream. Ứng dụng cần quyết định EOF có hợp lệ trong ngữ cảnh giao thức hay không:

- Đọc hết file cấu hình: có thể là thành công.
- Đọc hết một stream mà giao thức cho phép đóng kết nối: có thể là bình thường.
- EOF trước khi nhận đủ header cố định: có thể là dữ liệu bị cắt cụt.
- EOF giữa một record bắt buộc phải hoàn chỉnh: có thể là protocol error.

EOF là thông tin về trạng thái nguồn, còn việc coi nó là thành công hay lỗi phụ thuộc yêu cầu nghiệp vụ.

### 3.3. Yêu cầu đọc độ dài bằng 0

Một số API cho phép yêu cầu đọc 0 byte và trả về 0 ngay. Kết quả đó không thể được dùng để suy ra EOF. Khi diễn giải số byte trả về, cần xét cả requested length và hợp đồng API.

## 4. Stream và message-oriented I/O

Một lỗi phổ biến là giả định một lần đọc tương ứng một thông điệp. Điều đó không đúng với byte stream.

### 4.1. Byte stream

Với byte stream, dữ liệu được xem như một chuỗi byte liên tục. Ranh giới của lần ghi phía gửi không nhất thiết được giữ nguyên ở phía nhận.

Ví dụ bên gửi thực hiện:

```text
write("HELLO")
write("WORLD")
```

Bên nhận có thể nhận:

```text
read -> "HEL"
read -> "LOWOR"
read -> "LD"
```

Hoặc nhận cả "HELLOWORLD" trong một lần đọc. Ứng dụng phải tự định nghĩa framing: độ dài cố định, delimiter, length prefix hoặc giao thức tương đương.

### 4.2. Message-oriented I/O

Với datagram hoặc message queue, ranh giới message thường được giữ theo hợp đồng API. Tuy vậy:

- Một message có thể bị từ chối nếu buffer nhận quá nhỏ.
- API có thể báo message bị truncate.
- Message có thể bị mất hoặc lặp tùy transport.
- Kích thước tối đa và quy tắc nhận khác nhau giữa nền tảng.

Không được áp dụng vòng lặp đọc stream một cách máy móc cho message-oriented I/O. Đọc phần còn lại bằng một lần receive mới có thể lấy message tiếp theo chứ không phải phần còn thiếu của message trước.

### 4.3. Bảng phân biệt

| Loại I/O | Đơn vị dữ liệu | Điều caller cần tự quản lý |
| --- | --- | --- |
| Byte stream | Chuỗi byte liên tục | Framing, tích lũy short read, gửi đủ payload |
| Datagram | Một message/datagram | Truncation, giới hạn kích thước, mất/lặp message theo transport |
| Message queue | Message/record theo API | Acknowledgement, retry, thứ tự và dung lượng queue |
| File | Byte tại vị trí đọc/ghi hoặc vùng đã ánh xạ | Offset, EOF, partial transfer và đồng bộ file |

## 5. Ghi một phần (short write)

**Short write** xảy ra khi API chỉ ghi được một phần số byte caller yêu cầu.

Ví dụ:

```text
Payload cần ghi: 10.000 byte
Lần ghi 1:        4.096 byte
Lần ghi 2:        3.000 byte
Lần ghi 3:        2.904 byte
Tổng cộng:       10.000 byte
```

Sau mỗi lần ghi thành công một phần, caller phải cập nhật offset để lần sau tiếp tục từ byte chưa ghi. Nếu gửi lại từ đầu, dữ liệu có thể bị lặp.

### 5.1. Vì sao short write xảy ra?

- Socket send buffer hiện không còn đủ chỗ.
- Pipe hoặc thiết bị chỉ chấp nhận một phần dữ liệu.
- API non-blocking chỉ ghi lượng dữ liệu có thể chấp nhận ngay.
- Tín hiệu hoặc điều kiện hệ thống làm thao tác kết thúc sau khi đã có tiến triển.
- Kích thước dữ liệu lớn hơn lượng có thể xử lý trong một lần gọi.

Short write có thể là kết quả hợp lệ. Caller cần xem số byte thực tế và tiếp tục theo giao thức.

### 5.2. Ghi đủ một payload

Pseudocode cho byte stream:

```text
offset = 0
while offset < payload.length:
    result = write(handle, payload[offset:])

    if result.bytes_written > 0:
        offset += result.bytes_written
        continue

    if result.would_block:
        wait_until_writable(handle)
        continue

    if result.interrupted:
        continue

    if result.bytes_written == 0:
        handle_no_progress()
        break

    handle_error(result.error)
```

Đây là pseudocode minh họa. Cách phân biệt kết quả và quy tắc retry phải theo API cụ thể. Vòng lặp cần bảo đảm có tiến triển hoặc có điểm dừng; không được quay vô hạn khi write liên tục trả về 0.

## 6. Lỗi bị gián đoạn (interrupted operation)

Một thao tác I/O có thể bị ngắt bởi signal, interrupt hoặc một sự kiện điều khiển khác. Trên một số API hệ thống, trường hợp này được biểu diễn bằng lỗi **EINTR** hoặc trạng thái interrupted tương đương.

Điều đó không nhất thiết có nghĩa dữ liệu bị hỏng hoặc thiết bị gặp lỗi. Nó có thể chỉ có nghĩa lời gọi hiện tại bị gián đoạn trước khi hoàn tất.

### 6.1. Khi nào retry?

Với các API kiểu POSIX, nếu thao tác bị gián đoạn trước khi chuyển được byte nào, lời gọi có thể trả lỗi EINTR. Caller thường có thể thử lại nếu:

- Operation vẫn còn hợp lệ.
- Deadline chưa hết.
- Caller chưa bị cancellation.
- Không có chính sách ứng dụng yêu cầu dừng.

Nếu thao tác đã chuyển được một phần dữ liệu, nhiều API trả số byte đã chuyển thay vì EINTR. Caller phải cập nhật tiến độ trước khi tiếp tục.

Chi tiết có thể khác giữa API, thiết bị và runtime. Một số lời gọi được tự động restart theo cấu hình signal; một số API bất đồng bộ báo interruption qua completion status.

### 6.2. Không retry mọi lỗi

Không phải mọi lỗi đều tạm thời. Ví dụ:

- Handle không hợp lệ: retry y nguyên không giúp ích.
- Quyền truy cập bị từ chối: cần thay đổi quyền hoặc cấu hình.
- File system đầy: retry liên tục có thể chỉ tạo tải vô ích.
- Connection đã đóng: cần thiết lập kết nối mới theo chính sách.
- Dữ liệu sai định dạng: cần sửa đầu vào, không retry thao tác giống hệt.

Chỉ retry khi loại lỗi được xác định là có thể thử lại và trạng thái operation cho phép.

## 7. EINTR, would-block và EOF không giống nhau

Ba trạng thái này thường bị xử lý nhầm:

| Trạng thái | Ý nghĩa | Hành động thường gặp |
| --- | --- | --- |
| Interrupted / EINTR | Lời gọi bị gián đoạn | Thử lại nếu operation còn hợp lệ và chưa hết deadline/cancel |
| Would-block / EAGAIN | Hiện chưa thể tiến triển mà không chờ | Đăng ký/chờ readiness hoặc backoff phù hợp |
| EOF | Nguồn không còn dữ liệu theo ngữ nghĩa stream/file | Kết thúc đọc hoặc xử lý record bị thiếu theo giao thức |
| Short read/write | Đã chuyển một phần dữ liệu | Cập nhật offset và tiếp tục phần còn lại |
| Permanent error | Thao tác thất bại theo lỗi không retryable | Dừng, cleanup và báo lỗi |

### 7.1. Would-block không phải lỗi cần retry ngay

Với non-blocking I/O, gọi read/write khi chưa sẵn sàng có thể trả EAGAIN/EWOULDBLOCK. Nếu lặp lại ngay trong vòng lặp nóng, chương trình biến thành busy polling.

Thay vì retry ngay:

1. Đăng ký chờ handle readable/writable bằng event mechanism.
2. Nhường worker hoặc event loop.
3. Khi nhận readiness notification, thử thao tác lại.
4. Vẫn xử lý short read/write và would-block lần nữa nếu trạng thái đã thay đổi.

Readiness chỉ báo thao tác có thể tiến triển; không bảo đảm toàn bộ payload sẽ được chuyển trong một lần.

## 8. Read loop cho dữ liệu có độ dài cố định

Nếu giao thức yêu cầu đúng N byte, ứng dụng có thể tích lũy cho tới khi đủ:

```text
received = 0
while received < expected_length:
    result = read(handle, buffer[received:])

    if result.bytes_read > 0:
        received += result.bytes_read
        continue

    if result.eof:
        return TRUNCATED_INPUT

    if result.interrupted:
        continue

    if result.would_block:
        wait_until_readable(handle)
        continue

    return IO_ERROR

return COMPLETE_RECORD
```

Với file, socket hay pipe, ý nghĩa EOF và readiness phải theo loại handle. Nếu dữ liệu có thể đến chậm, cần deadline để không chờ vô hạn.

### 8.1. Không chờ đủ khi giao thức không yêu cầu

Một stream tương tác có thể cần xử lý dữ liệu ngay khi có một phần, không phải chờ đủ một buffer lớn. Ví dụ terminal hoặc giao thức streaming có thể phát dữ liệu theo từng chunk.

Chính sách đọc phụ thuộc tầng ứng dụng:

- Parser header cố định cần đủ header.
- Streaming decoder có thể xử lý từng chunk.
- File copy thường đọc tới EOF.
- Message protocol cần đủ frame trước khi dispatch message.

## 9. Non-blocking I/O và readiness notification

Với non-blocking handle, read/write không nhất thiết chờ khi chưa thể tiến triển. Caller nhận trạng thái would-block và đăng ký chờ sự kiện.

Luồng xử lý:

```mermaid
flowchart TD
    A["Gọi read/write non-blocking"] --> B{"Kết quả?"}
    B -->|Có byte được chuyển| C["Cập nhật offset / xử lý chunk"]
    C --> D{"Còn dữ liệu hoặc payload?"}
    D -->|Có| A
    D -->|Không| E["Hoàn tất bước hiện tại"]
    B -->|Would-block| F["Đăng ký chờ readiness"]
    F --> G["Event loop nhận notification"]
    G --> A
    B -->|Interrupted| H["Kiểm tra deadline/cancel rồi thử lại"]
    H --> A
    B -->|EOF hoặc lỗi cuối| I["Kết thúc / báo lỗi"]
```

### 9.1. Readiness không bảo đảm dữ liệu vẫn còn

Một handle có thể được báo readable, nhưng trước khi handler chạy:

- Worker khác đã đọc hết dữ liệu.
- Trạng thái kết nối thay đổi.
- Một thao tác khác tiêu thụ tài nguyên.

Do đó, thao tác sau notification vẫn phải xử lý would-block, EOF, partial result và error bình thường.

### 9.2. Level-triggered và edge-triggered

Với level-triggered, điều kiện ready còn đúng thì event mechanism có thể tiếp tục báo. Với edge-triggered, handler thường phải drain dữ liệu tới khi would-block để không bỏ sót phần còn lại của cùng đợt readiness.

Quy tắc cụ thể tùy API. Nếu dùng edge-triggered mà handler chỉ đọc một chunk rồi quay lại chờ mà không xử lý hết dữ liệu khả dụng, chương trình có thể không nhận thêm edge mới và bị kẹt.

## 10. Timeout, deadline và cancellation trong vòng retry

Retry không được kéo dài vô hạn. Một operation nên có deadline hoặc giới hạn thời gian:

```text
deadline = monotonic_now() + timeout

while not complete:
    if cancellation_requested:
        return CANCELLED

    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return TIMEOUT

    result = attempt_io()
    handle_progress_or_status(result, remaining)
```

Dùng đồng hồ monotonic cho khoảng thời gian tương đối nếu nền tảng hỗ trợ, vì đồng hồ lịch có thể bị chỉnh. Sau mỗi lần interrupted hoặc readiness wake-up, tính lại thời gian còn lại.

### 10.1. Timeout không tự hủy I/O

Caller có thể hết thời gian chờ trong khi thao tác nền vẫn đang chạy. Với async I/O, cần yêu cầu cancellation theo API và đợi completion cuối cùng trước khi giải phóng buffer/handle còn được operation sử dụng.

### 10.2. Tránh retry storm

Nếu nhiều worker cùng gặp would-block hoặc lỗi tạm thời rồi retry liên tục, hệ thống có thể tạo tải lớn hơn. Có thể cần:

- Chờ readiness thay vì retry ngay.
- Exponential backoff và jitter cho lỗi mạng retryable.
- Giới hạn số lần retry.
- Backpressure và giới hạn pending operations.
- Circuit breaker khi downstream liên tục thất bại.

## 11. Partial write và tính toàn vẹn dữ liệu

Khi ghi một payload nhiều phần, chương trình phải theo dõi chính xác byte đã chuyển. Một lỗi xảy ra sau khi đã ghi một phần không có nghĩa phía nhận chưa thấy dữ liệu.

Ví dụ:

```text
Payload: "TRANSFER 100"

Lần ghi đầu: "TRANSFER "
Lỗi kết nối trước khi gửi phần còn lại
```

Phía nhận có thể đã nhận tiền tố dữ liệu. Nếu caller kết nối lại và gửi lại toàn bộ payload mà giao thức không có framing hoặc idempotency, phía nhận có thể hiểu nhầm hoặc xử lý trùng.

### 11.1. Ghi đủ byte không đồng nghĩa giao dịch đã hoàn tất

Với socket, việc send chấp nhận toàn bộ byte thường chỉ chứng minh dữ liệu đã được đưa vào lớp truyền tải cục bộ theo hợp đồng API; nó không chứng minh ứng dụng phía xa đã đọc hoặc xử lý.

Với file, write hoàn tất có thể chỉ có nghĩa dữ liệu được chấp nhận vào cache/buffer hệ thống; chưa chắc đã bền vững trên thiết bị lưu trữ. Nếu cần durability, phải dùng cơ chế flush/sync phù hợp và xử lý lỗi của bước đó.

### 11.2. Framing và acknowledgement

Giao thức ứng dụng nên xác định:

- Ranh giới message/record.
- Cách xác định độ dài.
- Cách phát hiện record bị cắt.
- Khi nào bên gửi được coi là hoàn tất.
- Có acknowledgement hay không.
- Retry có thể tạo side effect trùng hay không.

Không thể suy ra trạng thái nghiệp vụ chỉ từ số byte write thành công.

## 12. Retry an toàn và idempotency

Một thao tác I/O có thể retry an toàn khi caller biết rõ phần nào đã được chuyển và hành động lặp lại không gây tác dụng phụ ngoài ý muốn.

Các trường hợp:

- **Read từ file seekable:** có thể tiếp tục từ offset đã đọc nếu không có thay đổi file và offset được quản lý đúng.
- **Read từ stream:** thường không thể quay lại byte đã tiêu thụ nếu không có buffer/replay.
- **Write vào file:** tiếp tục từ offset đã ghi nếu API trả số byte chính xác và không có writer cạnh tranh.
- **Write vào socket:** cần giữ offset payload; nếu kết nối đứt sau partial write, trạng thái phía xa có thể không rõ.
- **RPC tạo giao dịch:** cần idempotency key hoặc query trạng thái trước khi gửi lại.

### 12.1. Idempotency

Một thao tác idempotent có thể được lặp lại mà kết quả nghiệp vụ cuối vẫn tương đương với thực hiện một lần theo hợp đồng.

Ví dụ, đặt trạng thái đơn hàng thành một giá trị xác định có thể idempotent nếu cập nhật có version và side effect được kiểm soát. Lệnh trừ tiền hoặc tạo bản ghi mới thường không tự idempotent.

### 12.2. Retry chỉ phần còn lại hay gửi lại toàn bộ?

Với byte stream trong cùng một kết nối còn sống, nếu API xác nhận đã ghi K byte, caller tiếp tục từ offset K.

Nếu kết nối đã mất và không biết phía nhận đã nhận bao nhiêu byte, không thể đơn giản tiếp tục từ K dựa trên kết quả phía gửi cũ. Cần giao thức reconnect/resume có sequence number, acknowledgement hoặc idempotency key.

## 13. I/O bất đồng bộ: partial completion và operation lifetime

Với async I/O, completion record có thể báo số byte thực tế đã chuyển. Caller phải áp dụng cùng nguyên tắc offset như I/O đồng bộ:

- Completion báo 1.000 byte trên buffer 4.096 byte: cập nhật tiến độ.
- Nếu còn dữ liệu, đăng ký operation tiếp theo hoặc tiếp tục theo API.
- Nếu completion báo EOF: kết thúc đọc theo giao thức.
- Nếu completion báo interrupted/retryable: quyết định retry theo state và deadline.
- Nếu operation bị cancel: chờ trạng thái cuối theo hợp đồng trước khi cleanup.

### 13.1. Buffer phải còn sống tới completion

Không được giải phóng hoặc tái sử dụng buffer ngay sau khi submit async I/O nếu hệ điều hành/thiết bị vẫn có thể đọc hoặc ghi vào buffer.

Operation context cần giữ:

- Buffer và độ dài.
- Offset đã chuyển.
- Handle.
- Operation ID.
- Deadline/cancellation state.
- Callback/future/completion owner.

Sau completion, nếu còn phần dữ liệu chưa chuyển, có thể đăng ký operation tiếp theo. Chỉ cleanup khi không còn operation nào dùng buffer.

## 14. File I/O: offset, EOF và ghi bền vững

Với file có vị trí đọc/ghi, caller cần quản lý offset rõ ràng:

- Sequential I/O thường dùng vị trí hiện tại của file handle.
- Positional I/O truyền offset riêng cho từng thao tác.
- Nhiều worker dùng chung một file handle có thể tranh chấp file offset nếu API dùng vị trí chung.

Nếu cần I/O song song ở các offset độc lập, positional read/write hoặc cơ chế tương đương có thể tránh thay đổi vị trí chung.

### 14.1. File bị truncate hoặc thay đổi

Một file có thể bị process khác truncate hoặc sửa trong lúc đọc. Short read/EOF có thể xuất hiện sớm hơn kích thước đã quan sát trước đó. Nếu ứng dụng cần snapshot ổn định, cần khóa, version, file descriptor riêng hoặc giao thức thay thế phù hợp.

### 14.2. Write và durability

Một lần write trả đủ byte không nhất thiết dữ liệu đã được ghi vật lý xuống thiết bị. Hệ thống có thể giữ dữ liệu trong page cache hoặc write buffer.

Nếu yêu cầu durability:

1. Ghi đủ nội dung và xử lý partial write.
2. Kiểm tra lỗi ghi.
3. Gọi cơ chế flush/sync phù hợp với nền tảng và yêu cầu.
4. Kiểm tra lỗi của flush/sync.
5. Với cập nhật file quan trọng, xem xét cả thứ tự ghi dữ liệu và metadata/rename theo hợp đồng filesystem.

Durability là yêu cầu cao hơn “write đã trả đủ byte”.

## 15. Ví dụ: đọc một frame từ socket

Giả sử giao thức dùng header 4 byte chứa độ dài payload, sau đó là payload có độ dài biến đổi.

### 15.1. Đọc header

Caller cần tích lũy đủ 4 byte. Nếu stream trả short read, tiếp tục từ offset hiện tại. Nếu EOF trước đủ 4 byte, frame bị cắt cụt.

### 15.2. Parse độ dài

Sau khi đủ header, parse payload length và kiểm tra giới hạn tối đa trước khi cấp phát buffer. Không tin độ dài do peer gửi mà không validate.

### 15.3. Đọc payload

Tiếp tục đọc cho tới khi đủ payload length. Nếu would-block, đăng ký chờ readable; nếu interrupted, kiểm tra deadline rồi retry; nếu EOF trước đủ payload, báo truncated frame.

### 15.4. Vì sao một lần read không đủ?

TCP cung cấp byte stream, không bảo toàn ranh giới lần write của peer. Header có thể đến thành nhiều phần và payload có thể đến nhiều chunk. Parser phải giữ state giữa các lần đọc.

```mermaid
sequenceDiagram
    participant A as Ứng dụng nhận
    participant S as Socket stream
    A->>S: read 4 byte header
    S-->>A: 2 byte
    A->>S: read 2 byte còn lại
    S-->>A: 2 byte
    Note over A: Parse payload length
    A->>S: read payload
    S-->>A: Một phần payload
    A->>A: Giữ offset và chờ tiếp
    A->>S: Đọc phần còn lại
    S-->>A: Đủ payload
    A->>A: Validate và dispatch frame
```

## 16. Ví dụ: ghi payload vào socket non-blocking

Một worker muốn gửi payload 32 KiB:

1. Đặt offset ban đầu bằng 0.
2. Gọi send/write từ offset hiện tại.
3. Nếu gửi được K byte, tăng offset thêm K.
4. Nếu gửi hết, đánh dấu payload đã được chuyển vào transport theo hợp đồng API.
5. Nếu would-block, đăng ký chờ writable.
6. Khi có readiness, tiếp tục từ offset hiện tại.
7. Nếu interrupted, kiểm tra cancellation/deadline rồi thử lại.
8. Nếu kết nối đóng hoặc lỗi cuối, dừng và xử lý trạng thái payload chưa hoàn tất.

Nếu kết nối mất sau khi đã gửi một phần, ứng dụng không nên giả định peer chưa nhận gì. Giao thức cấp ứng dụng cần sequence, acknowledgement hoặc idempotency để khôi phục.

## 17. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Requested bytes | Tổng số byte caller yêu cầu |
| Transferred bytes | Số byte thực tế đã đọc/ghi |
| Short I/O count | Số lần kết quả nhỏ hơn yêu cầu |
| EOF count | Số lần nhận trạng thái EOF |
| Interrupted count | Số lần thao tác bị gián đoạn |
| Would-block count | Số lần handle chưa sẵn sàng |
| Retry count | Số lần thử lại theo từng loại trạng thái |
| Zero-progress count | Số lần thao tác trả không có tiến triển |
| Partial-frame/truncated record count | Số record chưa đủ dữ liệu |
| I/O wait duration | Thời gian chờ readiness hoặc completion |
| Write backlog | Số byte còn chờ gửi |
| Flush/sync latency | Thời gian chờ durability operation |

### 17.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Dữ liệu bị cắt ở cuối | Xem short read là hoàn tất | Theo dõi requested/transferred length và EOF |
| Payload bị lặp | Sau short write gửi lại từ đầu | Kiểm tra offset đã ghi |
| CPU tăng cao khi socket rảnh | Retry EAGAIN liên tục | Chuyển sang readiness wait/backoff |
| Reader chờ mãi khi peer đóng | Nhầm EOF với would-block hoặc không xử lý EOF | Kiểm tra trạng thái đóng và loop condition |
| File copy thiếu byte | Dừng sau lần read/write đầu tiên | Kiểm tra vòng lặp đọc và write-all |
| Retry tạo giao dịch trùng | Không rõ peer đã nhận side effect chưa | Idempotency key, sequence và acknowledgement |
| Dữ liệu hỏng sau async I/O | Buffer bị giải phóng/tái sử dụng sớm | Kiểm tra operation lifetime |
| Ghi đủ byte nhưng dữ liệu mất sau sự cố | Nhầm write completion với durability | Kiểm tra flush/sync và filesystem contract |
| Edge-triggered handler bị kẹt | Chỉ đọc một chunk rồi không drain tới would-block | Kiểm tra event handling loop |

### 17.2. Quy trình điều tra

1. Xác định loại handle: file, stream socket, datagram, pipe, device hay message queue.
2. Đọc hợp đồng API cho short result, EOF, interruption và would-block.
3. Ghi requested length, transferred length và offset qua từng lần gọi.
4. Kiểm tra vòng lặp có tiến triển hoặc có điểm dừng rõ ràng không.
5. Kiểm tra deadline, cancellation và readiness registration.
6. Với stream, xác minh framing và xử lý partial record.
7. Với write có side effect, xác định trạng thái phía nhận và idempotency.
8. Với file, phân biệt write completion với flush/sync durability.
9. Với async I/O, xác minh buffer lifetime tới completion cuối.

## 18. Các nguyên tắc triển khai an toàn

- **Luôn dùng số byte thực tế:** không giả định một lần read/write chuyển đủ requested length.
- **Giữ offset:** sau partial transfer, tiếp tục từ phần chưa chuyển.
- **Phân biệt trạng thái:** short I/O, EOF, would-block, interruption và permanent error có cách xử lý khác nhau.
- **Chờ readiness thay vì busy retry:** với non-blocking I/O, đăng ký event khi chưa thể tiến triển.
- **Đặt deadline:** tránh vòng retry hoặc chờ vô hạn.
- **Kiểm tra cancellation:** không tiếp tục retry khi operation đã bị hủy.
- **Tôn trọng message boundary:** không dùng stream loop cho datagram/message API.
- **Giữ buffer đúng lifetime:** đặc biệt với async I/O và DMA.
- **Không retry side effect mù quáng:** cần offset, acknowledgement, sequence hoặc idempotency.
- **Phân biệt write với durability:** flush/sync có thể là bước riêng.
- **Bảo đảm tiến triển:** nếu API liên tục trả 0 byte hoặc không có tiến triển, dừng hoặc chờ theo chính sách thay vì lặp vô hạn.

## 19. Những nhầm lẫn thường gặp

**“Read trả ít byte hơn yêu cầu là lỗi.”** Không nhất thiết. Đó có thể là short read hợp lệ.

**“Short read nghĩa là EOF.”** Không đúng. EOF là trạng thái riêng theo hợp đồng API; dữ liệu có thể tiếp tục tới sau.

**“Một lần write sẽ gửi toàn bộ buffer.”** Không bảo đảm. Caller phải xử lý short write và giữ offset.

**“EINTR và EAGAIN giống nhau.”** Không đúng. EINTR là bị gián đoạn; EAGAIN/EWOULDBLOCK là hiện chưa thể tiến triển mà không chờ.

**“Gặp would-block thì retry ngay trong vòng lặp.”** Có thể tạo busy polling. Nên chờ readiness hoặc dùng cơ chế backoff phù hợp.

**“EOF luôn là lỗi.”** Không đúng. EOF thường là kết thúc bình thường, nhưng có thể là protocol error nếu record chưa đủ.

**“TCP giữ ranh giới từng lần write.”** Không đúng. TCP là byte stream; ứng dụng cần framing.

**“Send trả đủ byte nghĩa là peer đã xử lý.”** Không đúng. Nó không thay thế acknowledgement ở tầng ứng dụng.

**“Write trả đủ byte nghĩa là dữ liệu đã bền vững trên đĩa.”** Không nhất thiết. Cần flush/sync theo yêu cầu durability.

**“Timeout cho phép giải phóng buffer async ngay.”** Không đúng nếu operation vẫn có thể truy cập buffer.

## 20. Tự kiểm tra

**Câu 1.** Caller yêu cầu đọc 4.096 byte nhưng nhận 1.000 byte. Có thể kết luận EOF không?

**Trả lời:** Không. Đó là short read; cần tiếp tục hoặc xử lý chunk theo giao thức. EOF phải được nhận diện theo trạng thái riêng của API.

**Câu 2.** Một lần ghi trả về 2.000 byte trên payload 5.000 byte. Lần tiếp theo nên ghi từ đâu?

**Trả lời:** Từ offset 2.000, tức phần 3.000 byte chưa được xác nhận là đã chuyển.

**Câu 3.** Với non-blocking socket, EAGAIN có nghĩa peer đã đóng kết nối không?

**Trả lời:** Không. Nó thường chỉ có nghĩa thao tác hiện chưa thể tiến triển mà không chờ. EOF/close được báo theo trạng thái khác.

**Câu 4.** Khi read bị EINTR trước khi chuyển byte nào, có thể làm gì?

**Trả lời:** Có thể thử lại nếu operation còn hợp lệ, chưa bị cancel và chưa hết deadline; cần theo hợp đồng API cụ thể.

**Câu 5.** Vì sao không thể giả định một lần read TCP tương ứng một message?

**Trả lời:** TCP là byte stream và không giữ ranh giới write của bên gửi. Ứng dụng phải tự định nghĩa framing và tích lũy dữ liệu.

**Câu 6.** Send đã trả đủ byte nhưng server chưa xác nhận giao dịch. Có thể coi nghiệp vụ đã hoàn tất không?

**Trả lời:** Không. Send chỉ xác nhận dữ liệu được chấp nhận ở tầng transport theo API; cần acknowledgement hoặc kết quả nghiệp vụ.

**Câu 7.** Vì sao buffer async phải được giữ tới completion?

**Trả lời:** Hệ điều hành hoặc thiết bị có thể vẫn đọc/ghi buffer sau khi submit trả về. Giải phóng sớm có thể gây use-after-free hoặc ghi đè dữ liệu.

**Ghi nhớ:** **Short read/write là tiến triển một phần, không tự động là EOF hay lỗi.** Caller phải dựa vào số byte thực tế, giữ offset và tiếp tục đúng phần còn lại. EOF, would-block và interrupted là các trạng thái khác nhau; retry phải có điều kiện, deadline và cancellation. Với stream cần framing; với write có side effect cần acknowledgement/idempotency; với async I/O cần giữ buffer tới completion. Đây là những quy tắc nền tảng cho I/O đáng tin cậy trong runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
