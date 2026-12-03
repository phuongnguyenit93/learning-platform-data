# Đóng kênh, flush và mức bảo đảm dữ liệu đã được xử lý

## 1. Vì sao ghi dữ liệu thành công chưa có nghĩa dữ liệu đã an toàn?

Khi một chương trình ghi dữ liệu ra file, socket, pipe hoặc thiết bị, thao tác `write` thường chỉ cho biết một tầng của hệ thống đã chấp nhận một phần dữ liệu. Dữ liệu có thể vẫn nằm trong buffer của runtime, buffer của thư viện, hàng đợi của kernel, cache của thiết bị hoặc bộ đệm của phía nhận. Nó chưa chắc đã được ghi xuống thiết bị lưu trữ bền vững, tới máy bên kia, hay được ứng dụng bên kia xử lý.

Các thao tác **flush**, **close**, **sync** và **acknowledgement** giải quyết những phần khác nhau của vòng đời I/O:

- **Flush:** đẩy dữ liệu đang nằm trong buffer của một tầng xuống tầng kế tiếp theo hợp đồng của API.
- **Close:** kết thúc việc sử dụng một kênh hoặc handle, hoàn tất các bước đóng theo giao thức và giải phóng tài nguyên thuộc quyền sở hữu.
- **Sync/durable commit:** yêu cầu tầng lưu trữ hoàn tất việc ghi theo mức bảo đảm độ bền mà nền tảng cung cấp.
- **Acknowledgement:** nhận xác nhận từ một tầng khác rằng dữ liệu đã tới hoặc đã được xử lý tới một mốc được định nghĩa.

Bài học thuộc chương **Nhập xuất** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là phân biệt các mức bảo đảm dữ liệu đã được xử lý, hiểu điều gì xảy ra khi flush hoặc close, và chọn thao tác phù hợp cho file, network channel, database transaction và I/O bất đồng bộ.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **I/O channel** | Kênh trao đổi dữ liệu như file, socket, pipe, stream hoặc thiết bị |
| **Buffer** | Vùng tạm giữ dữ liệu trước khi chuyển sang tầng tiếp theo |
| **Write** | Gửi dữ liệu tới API hoặc tầng I/O; có thể chỉ ghi một phần hoặc chấp nhận vào buffer |
| **Flush** | Yêu cầu đẩy dữ liệu đang buffer xuống tầng tiếp theo |
| **Close** | Kết thúc handle/kênh và thực hiện cleanup theo hợp đồng API |
| **Sync** | Yêu cầu đồng bộ dữ liệu/trạng thái với tầng lưu trữ hoặc thiết bị theo API |
| **Durability** | Khả năng dữ liệu vẫn tồn tại sau sự cố thuộc phạm vi bảo đảm đã định nghĩa |
| **Acknowledgement (ACK)** | Xác nhận từ một tầng nhận rằng một mốc tiếp nhận/xử lý đã đạt được |
| **Commit** | Hoàn tất một đơn vị giao dịch theo semantics của hệ thống, ví dụ database transaction |

**Không có một thao tác chung tên `flush` bảo đảm mọi thứ từ buffer ứng dụng tới đĩa hoặc ứng dụng bên kia đều đã hoàn tất.** Cần biết API đang flush tầng nào và điều gì được bảo đảm sau khi nó trả về.

## 2. Dữ liệu đi qua nhiều tầng trước khi tới đích

Một lệnh ghi thường đi qua nhiều tầng. Với file, đường đi khái quát có thể là:

~~~mermaid
flowchart TD
    A["Application tạo dữ liệu"] --> B["Runtime / library buffer"]
    B --> C["OS system call"]
    C --> D["Kernel page cache"]
    D --> E["Block layer / device queue"]
    E --> F["Device cache / controller"]
    F --> G["Ổ lưu trữ bền vững"]
~~~

Với network channel, tầng cuối khác:

~~~mermaid
flowchart TD
    A["Application data"] --> B["Runtime / protocol buffer"]
    B --> C["Kernel socket send buffer"]
    C --> D["Network stack"]
    D --> E["NIC / network"]
    E --> F["Peer TCP / transport stack"]
    F --> G["Peer application"]
    G --> H["Application-level acknowledgement"]
~~~

Hai sơ đồ cho thấy cùng một lệnh ghi có thể chỉ hoàn tất ở một tầng trung gian. `write` thành công không nhất thiết nghĩa dữ liệu đã xuống thiết bị; `flush` của stream không nhất thiết đồng nghĩa remote application đã nhận; TCP ACK cũng không chứng minh nghiệp vụ bên kia đã commit.

### 2.1. Mức hoàn tất theo tầng

Có thể phân biệt các mốc sau:

| Mốc | Điều đã xảy ra | Điều chưa chắc đã xảy ra |
|---|---|---|
| **Accepted by application buffer** | Runtime/library đã nhận dữ liệu vào buffer | Kernel chưa nhận dữ liệu |
| **Flushed to OS** | Buffer user-space đã đẩy dữ liệu xuống API/kernel | Dữ liệu có thể vẫn ở page cache hoặc socket buffer |
| **Accepted by kernel** | Kernel đã tiếp nhận dữ liệu hoặc ghi nhận yêu cầu I/O | Thiết bị/peer chưa chắc đã hoàn tất |
| **Device/transport completion** | Tầng thiết bị hoặc giao thức báo một mốc hoàn tất | Chưa chắc dữ liệu bền vững hoặc ứng dụng đích đã xử lý |
| **Durable storage confirmation** | API sync/commit báo hoàn tất theo durability contract | Không bảo đảm trước mọi loại hỏng hóc vượt ngoài contract |
| **Application acknowledgement** | Ứng dụng nhận xác nhận theo giao thức nghiệp vụ | Phạm vi commit/durability vẫn phụ thuộc semantics của bên nhận |

Không phải mọi kênh đều có tất cả các mốc. Ví dụ pipe trong cùng máy không có khái niệm durable storage; file không có remote application ACK; database transaction có commit semantics riêng.

## 3. Buffering: vì sao dữ liệu chưa được gửi ngay?

### 3.1. Buffering giảm số lần I/O nhỏ

Runtime hoặc thư viện có thể gom nhiều lần ghi nhỏ thành một lần ghi lớn. Thay vì gửi từng byte hoặc từng record xuống kernel, chương trình ghi vào buffer user-space; khi buffer đầy, được flush hoặc stream đóng, dữ liệu mới được chuyển tiếp.

~~~text
Application writes:
    write("A")
    write("B")
    write("C")

User-space buffer:
    [ A | B | C | ... ]

Flush:
    gửi phần dữ liệu đã gom xuống tầng tiếp theo
~~~

Buffering có thể giảm system call, tăng throughput và gom dữ liệu thành block phù hợp. Đổi lại, nếu process crash trước khi flush, dữ liệu chỉ nằm trong user-space buffer có thể mất.

### 3.2. Các kiểu buffering thường gặp

| Kiểu | Hành vi khái quát | Ví dụ thường gặp |
|---|---|---|
| **Unbuffered** | Chuyển dữ liệu qua API ngay theo từng thao tác, dù kernel vẫn có thể buffer | Một số API raw hoặc stream cấu hình không buffer |
| **Line-buffered** | Có thể flush khi gặp newline hoặc theo điều kiện tương tác | Terminal output trong một số thư viện |
| **Fully/block-buffered** | Gom dữ liệu tới khi buffer đầy, flush tường minh hoặc close | File stream thông thường trong nhiều runtime |
| **Application-managed buffer** | Chương trình tự gom và quyết định khi gửi | Batch writer, serializer hoặc network framing |

Đây là các kiểu khái quát. Cách buffering mặc định và điều kiện tự flush tùy runtime, thư viện, loại stream và cấu hình.

### 3.3. Buffer nhiều tầng

Một chương trình có thể có buffer trong serializer, compression layer, TLS layer, runtime stream, kernel socket và thiết bị. Flush một wrapper có thể chỉ đẩy dữ liệu sang wrapper bên dưới; để dữ liệu đi hết chuỗi, các tầng cần được flush theo đúng thứ tự hoặc API ngoài cùng phải có semantics flush xuyên suốt.

Ví dụ, một writer nén dữ liệu có thể giữ block nén chưa hoàn tất. Flush writer ngoài cùng có thể yêu cầu compressor phát block hiện tại, rồi đẩy byte nén xuống stream nền. Nhưng stream nền vẫn có thể chỉ đưa byte vào kernel buffer.

## 4. Flush: đẩy buffer xuống tầng kế tiếp

### 4.1. Flush có nghĩa theo ranh giới của API

Flush thường yêu cầu một thành phần không giữ lại dữ liệu đang chờ trong buffer nội bộ mà chuyển chúng xuống thành phần bên dưới. Ví dụ:

- Flush text writer đẩy ký tự đang buffer thành byte xuống output stream.
- Flush compression stream yêu cầu phát dữ liệu nén đang chờ theo semantics của compressor.
- Flush logging handler đẩy log record khỏi buffer của handler.
- Flush buffered socket writer đẩy byte xuống socket API/kernel.

Flush không nhất thiết gọi storage sync, không nhất thiết chờ thiết bị ghi xong và không nhất thiết chờ peer application xử lý.

### 4.2. Flush có thể không làm gì

Nếu buffer đang rỗng, flush có thể trả về ngay. Một số API stream không buffer hoặc không có khái niệm flush có thể triển khai thao tác này như no-op. Điều đó không có nghĩa dữ liệu đã được durable; chỉ có nghĩa tầng đó không còn buffer cần đẩy theo hợp đồng của nó.

### 4.3. Flush có thể phát hiện lỗi trễ

Một lần `write` trước đó có thể chỉ ghi vào buffer và trả về thành công. Khi flush thực sự gửi dữ liệu xuống tầng dưới, lỗi như disk full, broken pipe, socket đóng hoặc lỗi encoder mới xuất hiện. Vì vậy phải kiểm tra kết quả flush, không chỉ kiểm tra từng lần ghi.

### 4.4. Flush không phải lúc nào cũng là ranh giới giao dịch

Flush một stream log có thể gửi byte ra OS, nhưng không làm cho nhiều record trở thành một transaction nguyên tử. Nếu process dừng giữa chừng, file có thể chứa một phần dữ liệu. Tính nguyên tử cần cơ chế riêng như transaction, framing, checksum, temp file + rename hoặc protocol commit tùy trường hợp.

## 5. Close: kết thúc kênh và giải phóng tài nguyên

### 5.1. Close thường làm gì?

Tùy API và loại kênh, close có thể:

- Ngăn các thao tác đọc/ghi mới qua handle đó.
- Flush buffer nội bộ hoặc yêu cầu wrapper hoàn tất dữ liệu đang giữ.
- Gửi tín hiệu kết thúc theo protocol.
- Giải phóng descriptor, handle, buffer hoặc metadata thuộc quyền sở hữu.
- Báo lỗi trễ phát hiện trong quá trình hoàn tất I/O.

Không phải mọi API close đều tự flush mọi tầng. Một số API close stream có buffer sẽ flush trước khi đóng; một số handle raw không có buffer; một số wrapper chỉ đóng wrapper hoặc đồng thời đóng underlying stream tùy ownership option.

### 5.2. Close không đồng nghĩa durable

Đóng file thường kết thúc stream và giải phóng file descriptor/handle. Nhưng nếu dữ liệu mới chỉ nằm trong kernel page cache hoặc cache của thiết bị, close không nhất thiết bảo đảm dữ liệu đã được ghi bền vững xuống media. Muốn có durability cần API sync/flush-to-device phù hợp và hiểu contract của filesystem, kernel và thiết bị.

### 5.3. Close có thể trả lỗi

Một số lỗi ghi chỉ được phát hiện khi buffer được flush hoặc khi hệ thống hoàn tất close. Bỏ qua kết quả close có thể bỏ lỡ lỗi ghi trễ. Nếu dữ liệu quan trọng, cần xử lý lỗi ở cả write, flush, sync và close theo API.

### 5.4. Close đúng một lần theo ownership

Handle cần có owner rõ ràng. Nếu wrapper sở hữu underlying stream, close wrapper có thể đóng cả stream bên dưới. Nếu wrapper được tạo ở chế độ leave-open/borrowed, close wrapper có thể chỉ giải phóng wrapper. Cần đọc hợp đồng ownership để tránh đóng tài nguyên mà thành phần khác vẫn cần dùng hoặc đóng hai lần.

## 6. Flush, close và sync khác nhau thế nào?

| Thao tác | Mục đích chính | Mốc thường đạt được | Không tự bảo đảm |
|---|---|---|---|
| **Write** | Gửi dữ liệu tới API | Tầng nhận lời gọi chấp nhận một phần hoặc toàn bộ byte | Buffer đã rỗng, dữ liệu durable hoặc peer đã xử lý |
| **Flush** | Đẩy buffer của tầng hiện tại xuống tầng dưới | Dữ liệu rời buffer thuộc tầng được flush | Thiết bị đã ghi bền vững hoặc ứng dụng bên kia đã xử lý |
| **Close** | Kết thúc channel/handle | Kênh đóng theo contract và tài nguyên được release | Dữ liệu đã durable hoặc nghiệp vụ đã commit |
| **Sync** | Đồng bộ dữ liệu với tầng lưu trữ | Tầng lưu trữ báo hoàn tất theo API sync | Bảo đảm trước mọi lỗi phần cứng hoặc firmware ngoài contract |
| **Commit** | Hoàn tất transaction theo semantics của hệ thống | Transaction được xác nhận theo cấu hình durability/isolation | Mọi replica/consumer khác đã xử lý nếu contract không nói vậy |
| **ACK** | Xác nhận một mốc ở phía nhận | Tầng phát ACK đã tiếp nhận/xử lý theo protocol | Mốc sâu hơn mà ACK không cam kết |

Các thao tác có thể được kết hợp trong một API, nhưng không nên suy ra chúng tương đương chỉ từ tên hàm.

## 7. Durability: dữ liệu đã được ghi bền vững tới mức nào?

### 7.1. Durability cần một failure model

“Dữ liệu an toàn” phải được định nghĩa theo loại sự cố cần sống sót:

- Process crash nhưng OS vẫn chạy.
- OS/kernel crash hoặc reboot.
- Mất điện đột ngột.
- Thiết bị lưu trữ hoặc controller hỏng.
- Hỏng một node hoặc một replica trong hệ thống phân tán.

Một thao tác có thể bảo vệ trước process crash nhưng không bảo vệ trước mất điện. Một database commit có thể bảo đảm local durable log nhưng chưa đồng bộ replica ở xa. Vì vậy phải nói rõ durability contract.

### 7.2. Các mức khái quát

~~~text
Mức 1: Dữ liệu được ứng dụng tạo
       |
Mức 2: Được buffer trong runtime/library
       |
Mức 3: Được kernel tiếp nhận
       |
Mức 4: Thiết bị báo hoàn tất ghi
       |
Mức 5: Được bảo đảm bền vững theo storage contract
       |
Mức 6: Được hệ thống nhận/replica/ứng dụng xác nhận theo protocol
~~~

Đây là các mốc tư duy, không phải một chuỗi bắt buộc giống nhau cho mọi I/O. Mốc 6 không nhất thiết luôn nằm sau mốc 5: một peer có thể ACK nhận dữ liệu vào memory trước khi ghi durable, hoặc database có thể ACK commit sau khi đạt một quorum cụ thể.

### 7.3. Durability không phải visibility

Dữ liệu có thể đã được thread khác trong cùng process nhìn thấy nhưng chưa durable. Ngược lại, file có thể đã durable nhưng một consumer chưa đọc hoặc chưa xử lý. Visibility, durability và application processing là các thuộc tính khác nhau.

## 8. File I/O: từ buffered write tới durable storage

### 8.1. Buffered file stream

Với một buffered file writer, dữ liệu có thể đi qua:

1. Application ghi text/record vào writer.
2. Writer chuyển đổi encoding và giữ byte trong user-space buffer.
3. Flush đẩy byte tới file API/kernel.
4. Kernel có thể giữ dữ liệu trong page cache và đánh dấu trang dirty.
5. Writeback sau đó đưa dữ liệu xuống block device.
6. Storage stack và thiết bị hoàn tất ghi theo cơ chế riêng.

Vì vậy flush stream thường chỉ giải quyết buffer ở tầng runtime/library. Nó không thay thế sync file.

### 8.2. `fsync` và `fdatasync` trên hệ Unix-like

Trên nhiều hệ Unix-like, `fsync` yêu cầu đồng bộ dữ liệu file và metadata cần thiết theo semantics của hệ thống; `fdatasync` tập trung vào dữ liệu và metadata cần thiết để đọc lại dữ liệu đó. Chi tiết chính xác phụ thuộc OS/filesystem và tài liệu API.

Một luồng ghi file có thể cần:

~~~text
write_all(file, bytes)
flush(user_space_writer)
fsync(file_descriptor)
close(file_descriptor)
~~~

Đây là sơ đồ ý tưởng, không phải API portable. Nếu writer sở hữu descriptor, cần gọi sync trên handle phù hợp trước khi close; nếu có nhiều wrapper, phải bảo đảm dữ liệu đã được đẩy qua mọi buffer phía trên trước khi sync tầng file.

### 8.3. Ghi file tạm rồi rename

Một mẫu cập nhật file an toàn hơn là ghi nội dung mới vào file tạm, sync file tạm, rename sang tên chính thức rồi sync thư mục chứa file nếu cần bảo đảm entry rename tồn tại sau crash trên nền tảng hỗ trợ semantics này.

~~~text
create temporary file
write complete content
flush application buffers
sync temporary file
close temporary file
rename temporary → final
sync parent directory (where required)
~~~

Atomic rename và durable rename là hai vấn đề khác nhau. Rename có thể đảm bảo observer không thấy file ở trạng thái ghi dở theo semantics filesystem, nhưng để bảo đảm tên mới tồn tại sau mất điện có thể cần đồng bộ metadata thư mục. Quy tắc cụ thể tùy OS/filesystem.

### 8.4. Sync không loại bỏ mọi rủi ro phần cứng

API sync là yêu cầu tới storage stack. Độ bền thực tế còn phụ thuộc filesystem, driver, controller, thiết bị có tuân thủ flush/barrier/FUA hay không và có power-loss protection hay không. Một thiết bị báo hoàn tất sai hoặc firmware lỗi có thể làm yếu contract mà phần mềm kỳ vọng.

## 9. Close và shutdown của network socket

### 9.1. Flush socket writer

Với socket có buffer user-space, flush thường đẩy byte xuống socket API/kernel send buffer. Kernel tiếp tục quản lý việc truyền qua network stack. Khi flush trả về, dữ liệu có thể vẫn đang nằm trong send buffer hoặc đang được truyền.

### 9.2. TCP ACK xác nhận điều gì?

TCP ACK xác nhận byte đã được TCP stack ở phía nhận nhận theo cơ chế transport. Nó không chứng minh peer application đã đọc, parse, lưu hoặc commit dữ liệu. Ứng dụng cần protocol-level acknowledgement nếu muốn biết nghiệp vụ bên nhận đã xử lý.

~~~text
Sender application
    write / flush
        |
        v
Sender kernel send buffer
        |
        v
Network
        |
        v
Peer TCP receive buffer  -- TCP ACK
        |
        v
Peer application reads and processes
        |
        v
Application ACK / response
~~~

### 9.3. Half-close

TCP hỗ trợ đóng một chiều. `shutdown` phía gửi (ví dụ SHUT_WR trên API tương ứng) báo rằng sender sẽ không gửi thêm byte; TCP có thể truyền các byte đã xếp hàng trước đó rồi gửi FIN. Phía gửi vẫn có thể tiếp tục đọc phản hồi nếu socket còn mở theo hướng nhận.

Half-close hữu ích trong protocol mà client gửi hết request rồi chờ server trả response. Nó khác với close toàn bộ socket.

### 9.4. Close không chứng minh peer đã xử lý

Close socket kết thúc handle local theo semantics OS/runtime. Dữ liệu đã gửi có thể tiếp tục được transport xử lý hoặc bị mất tùy trạng thái kết nối và lỗi. Muốn biết peer application đã hoàn tất, cần response/ACK ở tầng ứng dụng với semantics được định nghĩa.

### 9.5. TLS và protocol shutdown

Với TLS, đóng kết nối sạch có thể cần gửi `close_notify` theo TLS protocol. Đóng TCP socket thô mà không hoàn tất TLS shutdown có thể khiến peer không phân biệt được kết thúc sạch với truncation. `close_notify` báo kết thúc luồng TLS theo protocol; nó vẫn không xác nhận nghiệp vụ phía bên kia đã commit.

## 10. Pipe, terminal và standard output

### 10.1. Flush để prompt xuất hiện đúng lúc

Một chương trình CLI có thể in prompt nhưng chưa xuống dòng. Nếu stdout được line-buffered hoặc fully buffered trong môi trường hiện tại, prompt có thể chưa xuất hiện trên terminal ngay. Flush stdout trước khi chờ người dùng nhập giúp đẩy prompt khỏi user-space buffer.

~~~text
write("Enter password: ")
flush(stdout)
read_line(stdin)
~~~

Không nên giả định mọi stdout đều line-buffered. Khi output được redirect vào file hoặc pipe, buffering có thể khác terminal.

### 10.2. Pipe có backpressure riêng

Pipe có buffer kernel hữu hạn. Nếu consumer đọc chậm hoặc ngừng đọc, writer có thể block khi buffer đầy hoặc nhận lỗi nếu đầu đọc đã đóng, tùy API. Flush user-space writer chỉ đẩy byte tới pipe; nó không chứng minh consumer đã đọc hoặc xử lý.

### 10.3. Broken pipe

Nếu tất cả reader của pipe đã đóng, writer có thể gặp broken pipe hoặc signal/error tương ứng. Lỗi có thể xuất hiện ở write hoặc flush, đặc biệt khi writer đã buffer dữ liệu trước đó. Cần xử lý lỗi và cleanup thay vì giả định close luôn thành công.

## 11. Database transaction: flush không thay thế commit

### 11.1. Write statement và commit là hai mốc khác nhau

Một database client có thể gửi statement tới server, server có thể xử lý trong transaction nhưng chưa commit. Nếu transaction rollback, dữ liệu không được xem là đã commit dù client đã gửi statement thành công.

**Commit** là thao tác kết thúc transaction theo semantics database. Nó có thể bao gồm ghi transaction log/WAL và đồng bộ theo durability configuration của database.

### 11.2. Commit durability phụ thuộc cấu hình

Database có thể có chế độ synchronous commit, group commit, asynchronous commit hoặc replication acknowledgement với mức bảo đảm khác nhau. Một commit trả thành công có thể bảo đảm local log đã durable, hoặc chỉ bảo đảm mức khác tùy cấu hình. Replication có thể yêu cầu một hoặc nhiều replica xác nhận.

Không nên suy ra durability từ việc client đã flush socket hoặc nhận TCP ACK. Cần hiểu chính sách commit và replication của database.

### 11.3. Batch và group commit

Database có thể gom nhiều transaction commit vào một lần sync để tăng throughput. Điều này làm commit latency và durability phụ thuộc cấu hình group commit, nhưng vẫn có thể bảo đảm transaction được ACK sau khi log bền vững theo contract.

### 11.4. Idempotency khi mất kết nối quanh commit

Nếu client mất kết nối sau khi gửi commit nhưng trước khi nhận response, client không biết transaction đã commit hay chưa. Retry mù có thể thực hiện nghiệp vụ hai lần. Cần transaction ID, idempotency key hoặc truy vấn trạng thái để xác định kết quả.

## 12. Async I/O: flush và close là thao tác bất đồng bộ

Trong runtime bất đồng bộ, flush hoặc close có thể trả về future/promise/task thay vì hoàn tất ngay. Caller phải chờ completion theo API trước khi giả định buffer đã được đẩy hoặc handle đã đóng.

### 12.1. Flush bất đồng bộ

~~~text
await writer.write(data)
await writer.flush()
continue_after_flush_completion()
~~~

`await flush()` chỉ bảo đảm mốc mà API flush định nghĩa. Nó có thể chỉ chờ buffer runtime được gửi xuống kernel hoặc protocol layer; không mặc định đồng nghĩa durable storage hay remote application acknowledgement.

### 12.2. Close bất đồng bộ

Close async có thể cần chờ:

- Buffer được gửi hết hoặc xử lý theo policy.
- Protocol shutdown hoàn tất.
- Outstanding operation được hủy hoặc kết thúc.
- Resource handle được release.

Nếu caller bỏ qua task/promise close, lỗi trễ có thể không được quan sát và tài nguyên có thể chưa được release tại thời điểm caller nghĩ rằng đã đóng.

### 12.3. Cancellation trong lúc flush/close

Cancellation có thể dừng việc chờ của caller nhưng không nhất thiết hủy được I/O đã gửi xuống kernel hoặc thiết bị. Cần phân biệt:

- Hủy coroutine đang đợi kết quả.
- Hủy operation ở runtime/OS nếu API hỗ trợ.
- Hủy dữ liệu đã được gửi tới downstream.
- Đóng resource để ngăn operation mới.

Một operation đã được gửi đi có thể vẫn hoàn tất sau khi caller timeout. Nếu cần biết trạng thái cuối, phải dùng completion notification hoặc protocol xác nhận.

## 13. Lỗi ghi một phần và retry

### 13.1. Write có thể chỉ ghi một phần

Một API write có thể trả số byte đã ghi nhỏ hơn số byte yêu cầu. Điều này không nhất thiết là lỗi; caller phải tiếp tục gửi phần còn lại theo contract. Với non-blocking I/O, API có thể báo would-block hoặc yêu cầu chờ writable event.

~~~text
offset = 0
while offset < data.length:
    n = write(channel, data[offset:])
    if n > 0:
        offset += n
    else:
        handle_no_progress_or_error()
~~~

Đây là giả mã. Cần xử lý trường hợp interrupted, would-block, zero progress, cancellation và channel closed theo API thực tế.

### 13.2. Retry sau flush/close error cần thận trọng

Nếu flush thất bại, một phần dữ liệu có thể đã được chuyển xuống tầng dưới trước khi lỗi được báo. Retry toàn bộ payload có thể tạo duplicate. Cần biết API bảo đảm gì về byte đã được chấp nhận và dùng framing, sequence number hoặc idempotency để tránh ghi trùng.

### 13.3. Close error không có nghĩa dữ liệu chắc chắn chưa được ghi

Một close error có thể xảy ra sau khi một phần hoặc toàn bộ dữ liệu đã được ghi; kết quả thực tế có thể không xác định ở mức ứng dụng. Với file quan trọng, cần recovery protocol hoặc định dạng có checksum/version; với network, cần application ACK hoặc idempotency key để truy vấn trạng thái.

## 14. Ownership của wrapper và underlying channel

Một I/O pipeline có thể gồm nhiều wrapper:

~~~text
Application
    |
Text writer
    |
Compression stream
    |
Buffered stream
    |
Underlying file/socket
~~~

Mỗi wrapper có thể sở hữu hoặc chỉ mượn wrapper bên dưới. Khi close tầng ngoài, hành vi có thể:

- Flush rồi close toàn bộ chain.
- Flush và đóng wrapper ngoài nhưng để underlying stream mở.
- Chỉ giải phóng state riêng, không close resource bên dưới.

Điều này phụ thuộc API và cấu hình ownership. Cần xác định ai là owner cuối cùng của file descriptor/socket và ai có trách nhiệm gọi close.

### 14.1. Thứ tự đóng

Thông thường nên kết thúc writer ngoài cùng trước để nó phát dữ liệu xuống các tầng dưới, rồi đóng resource nền sau cùng. Nếu đóng underlying stream trước, wrapper phía trên có thể không flush được dữ liệu còn giữ.

### 14.2. Không dùng handle sau close

Sau khi close thành công theo contract, không tiếp tục read/write hoặc flush handle. Một số API báo lỗi rõ; một số hành vi sau close không được định nghĩa. Nếu cần nhiều consumer dùng chung channel, phải có ownership/ref-count hoặc giao thức shutdown riêng.

## 15. Atomicity, ordering và durability là ba bảo đảm khác nhau

Một thao tác I/O có thể cần ba thuộc tính:

- **Ordering:** dữ liệu A được gửi trước dữ liệu B theo thứ tự mong muốn.
- **Atomicity:** observer không nhìn thấy trạng thái cập nhật dở dang trong phạm vi được định nghĩa.
- **Durability:** dữ liệu đã commit vẫn tồn tại sau failure model đã định nghĩa.

Ví dụ, flush một file có thể giữ thứ tự byte trong stream nhưng không làm một record lớn trở thành atomic nếu crash giữa chừng. Sync có thể làm dữ liệu bền vững nhưng không tự đảm bảo ứng dụng không nhìn thấy file mới ở trạng thái chưa hoàn chỉnh trong lúc ghi. Atomic rename hoặc transaction có thể giải quyết tính nguyên tử ở một tầng khác.

| Bảo đảm | Câu hỏi |
|---|---|
| Ordering | Byte/record nào được xử lý trước? |
| Atomicity | Có thể quan sát trạng thái cập nhật một phần không? |
| Durability | Sau crash hoặc mất điện, dữ liệu đã xác nhận còn tồn tại không? |
| Delivery | Bên nhận đã nhận được byte/message chưa? |
| Processing | Ứng dụng bên nhận đã xử lý nghiệp vụ chưa? |

Không một thao tác flush chung nào tự cung cấp tất cả các thuộc tính này.

## 16. Thiết kế protocol xác nhận dữ liệu đã được xử lý

Nếu sender cần biết peer application đã xử lý một message, protocol nên có acknowledgement ở tầng ứng dụng:

~~~text
Sender:
    message_id = unique_id()
    send(message_id, payload)
    wait_for_ack(message_id)

Receiver:
    receive(message_id, payload)
    validate(payload)
    process_or_commit(payload)
    send_ack(message_id, outcome)
~~~

ACK cần định nghĩa mốc xác nhận:

- Đã parse message.
- Đã đưa message vào queue nội bộ.
- Đã xử lý xong trong memory.
- Đã commit database transaction.
- Đã replicate tới một số node.

Nếu sender cần “đã commit bền vững”, receiver chỉ nên ACK sau khi đạt durability contract tương ứng. Nếu ACK ngay khi enqueue, sender chỉ biết message đã được nhận vào queue chứ chưa biết nghiệp vụ đã hoàn tất.

### 16.1. At-least-once và duplicate

Nếu sender không nhận ACK vì mạng đứt, nó có thể retry dù receiver đã xử lý xong. Vì vậy protocol at-least-once cần idempotency key hoặc deduplication để tránh thực hiện nghiệp vụ hai lần.

### 16.2. Exactly-once cần được định nghĩa trong phạm vi

“Exactly once” không thể suy ra chỉ từ TCP hoặc một ACK. Hệ thống thường cần phối hợp message identity, durable state, transaction và deduplication trong một phạm vi cụ thể. Cần nêu rõ exactly-once đối với enqueue, xử lý nghiệp vụ hay commit dữ liệu.

## 17. Ví dụ: ghi log quan trọng trước khi xác nhận request

Giả sử một service nhận lệnh cập nhật số dư. Service cần bảo đảm thay đổi được ghi nhận trước khi trả thành công:

1. Nhận request và kiểm tra idempotency key.
2. Mở database transaction.
3. Cập nhật dữ liệu và ghi transaction log theo database semantics.
4. Commit transaction với durability policy được yêu cầu.
5. Chỉ sau khi commit trả thành công mới gửi response thành công.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant DB as Database
    C->>S: Update request + idempotency key
    S->>DB: Begin transaction
    S->>DB: Update balance / append log
    S->>DB: Commit
    DB-->>S: Commit result
    S-->>C: Success response
~~~

Nếu service chỉ ghi log vào buffer rồi trả success, process crash có thể làm mất dữ liệu chưa flush. Nếu chỉ flush socket request tới database mà chưa nhận commit response, service chưa biết transaction đã hoàn tất. Mốc xác nhận cần phù hợp với yêu cầu nghiệp vụ.

## 18. Đo lường và chẩn đoán flush/close

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| **Buffered bytes** | Dung lượng đang giữ trong buffer user-space/runtime |
| **Flush count/rate** | Tần suất flush |
| **Flush latency** | Thời gian flush hoàn tất theo API |
| **Write bytes / partial writes** | Lượng dữ liệu được chấp nhận và số lần ghi một phần |
| **Sync latency** | Thời gian storage sync/durable request |
| **Close errors** | Lỗi phát hiện trong quá trình đóng |
| **Queue/send-buffer depth** | Dữ liệu đang chờ ở tầng OS/protocol nếu có thể quan sát |
| **ACK latency** | Thời gian từ gửi tới khi nhận xác nhận |
| **Unacknowledged messages** | Message chưa đạt mốc ACK yêu cầu |
| **Retry/duplicate rate** | Tần suất gửi lại và message trùng |

### 18.1. Một số mẫu chẩn đoán

- Write nhanh nhưng flush chậm: buffer tích tụ hoặc tầng dưới đang nghẽn.
- Flush nhanh nhưng sync chậm: kernel nhận dữ liệu nhanh nhưng storage persistence chậm.
- Socket flush nhanh nhưng application ACK chậm: peer, network hoặc xử lý nghiệp vụ bên nhận đang chậm.
- Close trả lỗi: có thể có lỗi ghi trễ hoặc protocol shutdown thất bại.
- Queue/send buffer tăng: sender nhanh hơn receiver hoặc network không theo kịp.
- Retry tăng sau timeout: cần kiểm tra ACK bị mất, xử lý duplicate và overload.

### 18.2. Đo đúng mốc

Khi benchmark, ghi rõ thời gian đo từ lúc application gọi write tới lúc nào: flush return, close return, sync return, TCP ACK hay application ACK. Nếu không định nghĩa mốc, hai phép đo “write latency” có thể đang đo những bảo đảm hoàn toàn khác nhau.

## 19. Checklist thiết kế I/O channel

Trước khi triển khai một kênh ghi quan trọng, hãy trả lời:

1. Tầng nào đang buffer dữ liệu?
2. Flush của API đẩy dữ liệu tới tầng nào?
3. Close có tự flush không và có thể báo lỗi trễ không?
4. Ai sở hữu underlying handle và ai phải close?
5. Có cần durability sau process crash, OS crash hay power loss?
6. API sync nào cung cấp mức bảo đảm cần thiết trên nền tảng đích?
7. Với network, cần transport ACK hay application-level ACK?
8. Nếu write/flush/close thất bại, bao nhiêu byte có thể đã được gửi?
9. Retry có thể tạo duplicate không và có idempotency/deduplication không?
10. Async flush/close có cần await completion không?
11. Cancellation có dừng I/O thật hay chỉ dừng caller chờ?
12. Có cần atomic update hoặc transaction ngoài flush/sync không?

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Write trả thành công nghĩa dữ liệu đã xuống đĩa.” | Write có thể chỉ đưa byte vào buffer user-space hoặc kernel. |
| “Flush nghĩa dữ liệu đã durable.” | Flush thường chỉ đẩy buffer của tầng hiện tại xuống tầng dưới. |
| “Close luôn tự flush mọi tầng.” | Hành vi close tùy API/wrapper; phải đọc contract và kiểm tra lỗi. |
| “Close file bảo đảm dữ liệu sống sót sau mất điện.” | Thường cần sync/durability API và contract storage phù hợp. |
| “TCP ACK nghĩa ứng dụng bên kia đã xử lý.” | TCP ACK xác nhận ở transport; cần application ACK cho mốc nghiệp vụ. |
| “Flush socket nghĩa peer đã đọc hết.” | Byte có thể vẫn trong kernel/network hoặc buffer phía nhận. |
| “Một lần write luôn ghi đủ dữ liệu.” | API có thể ghi một phần; caller phải tiếp tục theo contract. |
| “Flush thất bại nghĩa chưa có byte nào được gửi.” | Một phần dữ liệu có thể đã đi xuống tầng dưới trước khi lỗi xuất hiện. |
| “Retry toàn bộ sau lỗi luôn an toàn.” | Có thể tạo duplicate; cần sequence/idempotency và biết trạng thái đã gửi. |
| “Atomic rename đồng nghĩa durable rename.” | Atomic visibility và persistence của directory metadata là hai vấn đề. |
| “Database statement gửi xong là transaction đã commit.” | Commit là mốc riêng và durability phụ thuộc cấu hình database. |
| “Async close trả về là resource đã đóng.” | Có thể cần await completion task/promise theo API. |
| “Cancellation của caller hủy I/O đã gửi.” | Operation downstream có thể tiếp tục nếu không được hủy theo giao thức. |
| “Flush là một khái niệm giống nhau cho mọi stream.” | Semantics phụ thuộc tầng buffer và loại channel. |

## 21. Cách tư duy về đóng kênh và mức bảo đảm dữ liệu

~~~text
APPLICATION PRODUCES DATA
          |
          v
      WRITE / ENQUEUE
          |
          v
   USER-SPACE BUFFERING
          |
       FLUSH
          |
          v
   OS / PROTOCOL / KERNEL
          |
      DEVICE OR NETWORK
          |
     +----+----------------+
     |                     |
  STORAGE              REMOTE PEER
     |                     |
  SYNC / COMMIT       TRANSPORT ACK
     |                     |
  DURABILITY          APPLICATION ACK
     +----------+----------+
                |
          CLOSE / RELEASE
          (theo ownership contract)
~~~

Flush đẩy dữ liệu khỏi buffer của một tầng; close kết thúc kênh và giải phóng tài nguyên theo ownership contract; sync/commit cung cấp mức bảo đảm lưu trữ; acknowledgement xác nhận một mốc ở phía nhận. Những mốc này có thể phối hợp nhưng không thay thế nhau.

Khi thiết kế I/O, hãy xác định **dữ liệu đang nằm ở tầng nào, thao tác nào đẩy nó đi tiếp, close có thể báo lỗi gì, mức durability cần đạt, ACK xác nhận tới đâu và retry xử lý duplicate ra sao**. Định nghĩa đúng mốc hoàn tất giúp tránh mất dữ liệu, ghi trùng, đóng tài nguyên quá sớm và hiểu nhầm giữa “đã gửi”, “đã nhận”, “đã lưu bền vững” và “đã xử lý”, độc lập với ngôn ngữ lập trình.
