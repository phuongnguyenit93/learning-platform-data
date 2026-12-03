# File descriptor, handle và định danh tài nguyên I/O

Khi chương trình đọc file, gửi dữ liệu qua socket, nhận tín hiệu từ pipe hoặc điều khiển thiết bị, nó cần một cách tham chiếu tới tài nguyên I/O đang mở. Nhiều hệ thống dùng một giá trị như **file descriptor** hoặc một token opaque gọi là **handle**. API cấp cao hơn có thể bọc chúng trong stream, channel, connection hoặc object tài nguyên.

Các khái niệm thường bị nhầm lẫn:

- **Tên tài nguyên (resource name):** cách yêu cầu tìm tài nguyên, ví dụ đường dẫn, URI hoặc tên thiết bị.
- **Định danh (identifier):** giá trị nhận diện một thực thể trong một phạm vi, ví dụ file ID hoặc connection ID.
- **Handle:** token đang có hiệu lực để thao tác với tài nguyên đã mở hoặc được cấp quyền.
- **File descriptor (FD):** một dạng handle số nguyên, thường là chỉ mục trong bảng descriptor của process trên hệ POSIX.
- **I/O object:** đối tượng thực tế do hệ điều hành, runtime hoặc subsystem quản lý, chẳng hạn file, socket, pipe, device hay event.

Handle thường chỉ có ý nghĩa trong phạm vi process hoặc runtime đã cấp nó và trong một khoảng thời gian nhất định. Nó không phải định danh bền vững để lưu xuống database rồi dùng lại sau restart.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các khái niệm được trình bày ở mức hệ thống: POSIX file descriptor, Windows handle, runtime wrapper, I/O operation và vòng đời tài nguyên.

## 1. Vì sao chương trình cần handle cho tài nguyên I/O?

Chương trình thường không thao tác trực tiếp với cấu trúc nội bộ của kernel hoặc thiết bị. Nó yêu cầu hệ thống mở hoặc tạo tài nguyên, rồi nhận về một giá trị đại diện để dùng trong các thao tác tiếp theo.

Một quy trình đọc file điển hình:

1. Chọn tài nguyên bằng đường dẫn hoặc định danh.
2. Yêu cầu hệ điều hành mở file với quyền cần thiết.
3. Nhận một file descriptor hoặc handle.
4. Dùng handle để đọc dữ liệu, truy vấn trạng thái hoặc thực hiện thao tác khác.
5. Đóng handle khi không còn cần tài nguyên.

~~~mermaid
flowchart LR
    A["Tên tài nguyên<br/>path / URI"] --> B["Open / create request"]
    B --> C["OS hoặc runtime<br/>cấp handle"]
    C --> D["Read / write / control"]
    D --> E["Close / release"]
~~~

Handle giúp API tham chiếu tài nguyên đã mở mà không phải truyền lại tên file hoặc toàn bộ thông tin nội bộ ở mỗi lần thao tác.

Một process có thể mở cùng một file nhiều lần và nhận những handle khác nhau. Ngược lại, nhiều handle có thể cùng tham chiếu một đối tượng mở hoặc tài nguyên dùng chung. Vì vậy, không thể suy ra danh tính hay ownership chỉ bằng cách nhìn giá trị handle.

## 2. Phân biệt tên, định danh và handle

Ba khái niệm này trả lời những câu hỏi khác nhau.

| Khái niệm | Trả lời câu hỏi | Ví dụ | Vòng đời |
| --- | --- | --- | --- |
| **Resource name** | Muốn tìm hoặc mở tài nguyên nào? | /var/log/app.log, URI, tên thiết bị | Có thể tồn tại lâu, nhưng cách phân giải tên có thể thay đổi |
| **Resource identifier** | Thực thể nào trong miền dữ liệu? | File ID, database record ID, connection ID | Theo miền định danh của hệ thống |
| **Handle / descriptor** | Đang thao tác qua lần mở hoặc quyền truy cập nào? | FD 7, OS handle, runtime token | Thường gắn với process/runtime và hết hiệu lực khi đóng |
| **Memory address** | Dữ liệu đang nằm ở đâu trong address space? | Pointer tới buffer | Có ý nghĩa trong không gian địa chỉ và lifetime cụ thể |

Ví dụ, đường dẫn /data/report.bin là tên để yêu cầu mở file. Hệ thống file phân giải tên đó tới một file object. Process nhận FD 7 để thao tác với lần mở đó. Buffer chứa dữ liệu được đọc vào RAM lại có một địa chỉ riêng.

~~~mermaid
flowchart TD
    N["Resource name<br/>/data/report.bin"]
    I["Lookup / resolution"]
    O["File object / open instance"]
    H["Process descriptor table<br/>FD 7"]
    B["Buffer trong RAM<br/>địa chỉ riêng"]
    N --> I --> O
    O --> H
    H -->|"read"| B
~~~

FD 7 không phải tên file, inode, địa chỉ buffer hoặc ID có thể dùng trực tiếp ở process khác.

## 3. File descriptor trên hệ thống POSIX

Trên các hệ thống POSIX, **file descriptor** thường là một số nguyên không âm mà process dùng để tham chiếu một mục trong bảng file descriptor của chính nó.

Khi mở file thành công, hệ thống trả về một descriptor. Những API đọc, ghi, truy vấn hoặc đóng nhận descriptor đó để xác định tài nguyên.

~~~text
fd = open("/data/report.bin", READ_ONLY)

if fd is valid:
    bytes = read(fd, buffer, buffer_size)
    close(fd)
~~~

FD không chứa toàn bộ trạng thái file. Nó là một chỉ mục trong bảng của process, ánh xạ tới một đối tượng quản lý việc mở tài nguyên.

Descriptor có thể đại diện cho nhiều loại tài nguyên:

- File thông thường hoặc directory.
- Socket.
- Pipe hoặc FIFO.
- Thiết bị.
- Một số đối tượng kernel có thể đọc/ghi hoặc chờ sự kiện.

Vì thế, tên gọi file descriptor có chữ file nhưng không có nghĩa descriptor chỉ đại diện cho file trên đĩa.

## 4. Bảng descriptor và open file description

Một mô hình POSIX quan trọng là phân biệt **descriptor entry** với **open file description**.

- Descriptor entry thuộc bảng descriptor của process. Nó giữ các cờ gắn với descriptor và tham chiếu tới open file description.
- Open file description là trạng thái của một lần mở tài nguyên do kernel quản lý. Nó có thể chứa file offset hiện tại và file status flags.
- Open file description liên kết tới file, pipe, socket hoặc đối tượng nền tương ứng.

~~~mermaid
flowchart TD
    subgraph P["Process A: descriptor table"]
        F3["FD 3"]
        F8["FD 8"]
    end
    F3 --> OF["Open file description"]
    F8 --> OF
    OF --> K["Kernel file / I/O object"]
~~~

Hai descriptor có thể tham chiếu cùng một open file description. Khi đó chúng có thể chia sẻ file offset và một số trạng thái mở. Đóng một descriptor không nhất thiết làm open file description bị hủy nếu vẫn còn descriptor hoặc tham chiếu khác.

Mô hình này giải thích vì sao duplicate descriptor có thể chia sẻ vị trí đọc hiện tại, trong khi mở lại cùng đường dẫn có thể tạo một open file description riêng.

## 5. Descriptor number có thể được tái sử dụng

FD thường là một số nguyên nhỏ được cấp từ bảng descriptor. Sau khi descriptor được đóng, giá trị số đó có thể được cấp lại cho một tài nguyên khác.

~~~text
fd = open("first.dat")       # có thể nhận 5
close(fd)                    # FD 5 được giải phóng

other = open("second.dat")   # có thể lại nhận 5
~~~

Nếu chương trình vẫn giữ bản sao số 5 cũ và dùng sau khi đóng, nó có thể vô tình thao tác lên tài nguyên mới vừa nhận FD 5. Đây là lỗi **stale descriptor**.

Không nên kiểm tra một FD chỉ bằng cách so sánh số của nó với một giá trị đã lưu từ trước. Cần quản lý ownership và lifetime để bảo đảm descriptor vẫn hợp lệ trong lúc thao tác.

Với API cấp cao, wrapper có thể đánh dấu handle đã đóng và từ chối thao tác tiếp. Nhưng nếu raw integer bị copy ra ngoài wrapper, việc kiểm soát stale descriptor sẽ khó hơn.

## 6. Windows HANDLE: token opaque tới đối tượng hệ thống

Windows sử dụng khái niệm **HANDLE** cho nhiều loại tài nguyên. Một handle thường là giá trị opaque do hệ điều hành cấp và dùng để tra cứu entry trong handle table hoặc cơ chế quản lý tương ứng.

Handle có thể tham chiếu tới file hoặc directory, process hoặc thread, event, mutex, semaphore, registry key, job, section và một số kernel object khác.

Không nên coi HANDLE là con trỏ tới cấu trúc kernel. Giá trị handle là token theo hợp đồng API; cấu trúc thực tế được hệ điều hành quản lý và có thể thay đổi.

~~~mermaid
flowchart TD
    A["Process"]
    A --> T["Handle table"]
    T --> H1["Handle value A"]
    T --> H2["Handle value B"]
    H1 --> O1["Kernel object"]
    H2 --> O2["Kernel object"]
~~~

Một process có thể có nhiều handle tới cùng kernel object. Quyền truy cập và khả năng kế thừa/duplicate phụ thuộc loại object và API tạo handle.

Một số API dùng pseudo-handle hoặc giá trị đặc biệt; không phải mọi handle đều được đóng bằng cùng một hàm chung. Phải dùng đúng API cleanup được quy định cho loại tài nguyên.

## 7. So sánh POSIX file descriptor và Windows handle

| Tiêu chí | POSIX file descriptor | Windows HANDLE |
| --- | --- | --- |
| Hình thức thường gặp | Số nguyên không âm | Giá trị opaque, thường có kích thước theo kiến trúc |
| Phạm vi | Bảng descriptor của process | Handle table hoặc phạm vi được API quản lý |
| Tài nguyên | File, socket, pipe, device và nhiều đối tượng I/O | File, process, thread, event, mutex, registry và nhiều kernel object |
| Duplicate | Có các thao tác duplicate descriptor | Có API duplicate handle với quyền được chỉ định |
| Kế thừa | Có quy tắc fork/exec và close-on-exec | Có quy tắc handle inheritance và tạo process |
| Cleanup | Thường dùng close cho descriptor | Dùng API close phù hợp loại handle; không phải mọi loại đều dùng cùng một API |
| Giá trị có bền vững không? | Không; có thể tái sử dụng | Không; có thể tái sử dụng và phụ thuộc process |

Một số runtime cung cấp abstraction chung như stream hoặc file object để che khác biệt giữa các nền tảng. Nhưng abstraction không xóa các khác biệt về ownership, inheritance, async I/O và cleanup.

## 8. Standard input, output và error

Trên POSIX, ba descriptor thường được dành cho luồng chuẩn:

- FD 0: standard input.
- FD 1: standard output.
- FD 2: standard error.

Chương trình có thể đọc từ input, ghi kết quả ra output và ghi chẩn đoán ra error. Những descriptor này có thể được shell hoặc process cha chuyển hướng tới file, pipe hoặc socket.

~~~mermaid
flowchart LR
    I["Terminal / pipe / file"] -->|"FD 0"| P["Process"]
    P -->|"FD 1"| O["Terminal / pipe / file"]
    P -->|"FD 2"| E["Terminal / log / file"]
~~~

Ví dụ, shell có thể nối output của một chương trình vào input của chương trình khác. Process không cần biết dữ liệu đang đi tới terminal hay pipe; nó thao tác trên descriptor được cấp.

Windows có các standard handles tương ứng cho input, output và error trong môi trường process console, nhưng cách biểu diễn và API không giống hoàn toàn POSIX FD.

## 9. Duplicate handle/descriptor khác mở lại tài nguyên

Duplicate tạo thêm một tham chiếu truy cập tới tài nguyên đang mở. Reopen yêu cầu hệ thống phân giải tên và mở tài nguyên lần nữa.

Trên POSIX, dup tạo descriptor mới tham chiếu cùng open file description. Vì thế, các descriptor duplicate thường chia sẻ file offset và file status flags thuộc open file description.

~~~text
fd_a = open("log.txt")
fd_b = duplicate(fd_a)

read(fd_a, buffer_a, 10)
read(fd_b, buffer_b, 10)
~~~

Trong mô hình này, lần đọc qua FD A có thể làm thay đổi offset mà lần đọc qua FD B quan sát được, vì chúng cùng tham chiếu open file description.

Nếu gọi open lần thứ hai trên cùng đường dẫn, hệ thống thường tạo open file description mới với offset riêng, dù cả hai lần mở trỏ tới cùng file object.

Trên Windows, DuplicateHandle tạo một handle mới tham chiếu cùng đối tượng kernel theo semantics của API. Với file object, một số trạng thái như file pointer có thể được chia sẻ qua các handle duplicate; cần đối chiếu tài liệu API cụ thể.

## 10. Descriptor flags và file status flags

Trên POSIX, cần phân biệt cờ thuộc descriptor với cờ thuộc open file description.

- **Descriptor flags** gắn với một descriptor entry, ví dụ close-on-exec.
- **File status flags** gắn với open file description, ví dụ nonblocking hoặc append mode theo quy tắc API.

Khi duplicate descriptor, một số descriptor flags có thể không được sao chép theo cách người dùng kỳ vọng, trong khi file status flags được chia sẻ do cùng open file description. Hãy đọc hợp đồng của thao tác duplicate và API thiết lập cờ.

Trên Windows, quyền truy cập và flags được xác định khi tạo hoặc duplicate handle theo các quy tắc riêng. Không nên áp đặt mô hình cờ POSIX lên Windows HANDLE.

## 11. Kế thừa handle qua process

Một process con có thể nhận một số tài nguyên từ process cha. Điều này hữu ích để truyền standard streams, pipe endpoint hoặc handle cần thiết cho child process.

Trên POSIX, descriptor thường được kế thừa qua fork; khi exec, descriptor có thể được giữ hoặc tự đóng tùy close-on-exec. Nếu một đầu pipe bị quên đóng trong process con, process đọc có thể không nhận được end-of-file vì vẫn còn writer descriptor mở.

Trên Windows, handle inheritance phụ thuộc thuộc tính kế thừa và cách tạo process. Chỉ nên cho child nhận đúng những handle cần thiết.

~~~mermaid
flowchart TD
    P["Parent process"]
    P -->|"inherit selected handles"| C["Child process"]
    P --> H1["Pipe read endpoint"]
    P --> H2["Pipe write endpoint"]
    C -->|"chỉ nhận handle được chọn"| H2
~~~

Kế thừa nhầm handle có thể gây pipe không bao giờ báo EOF, file/socket tiếp tục mở dù process cha đã đóng, quyền truy cập bị truyền rộng hơn dự định hoặc tài nguyên bị giữ lại qua nhiều thế hệ process.

Nên cấu hình inheritance tường minh và đóng ngay những handle không cần ở mỗi process.

## 12. Chuyển descriptor hoặc handle giữa process

Một handle thuộc bảng của process này không mặc nhiên dùng được trong process khác. Muốn chuyển quyền truy cập, hệ thống cần một cơ chế được thiết kế cho việc đó.

Một số cách:

- **Inheritance:** truyền handle khi tạo process con theo quy tắc OS.
- **Duplicate into another process:** yêu cầu OS tạo handle tương ứng trong process đích.
- **Descriptor passing:** trên một số hệ POSIX, có thể gửi descriptor qua Unix domain socket bằng cơ chế ancillary data.
- **Shared memory:** hai process ánh xạ cùng vùng nhớ và trao đổi handle/offset theo protocol.
- **Resource identifier:** gửi ID hoặc tên; process nhận tự mở tài nguyên nếu có quyền.

Gửi chuỗi số FD qua socket không chuyển descriptor. Gửi văn bản số 7 chỉ gửi dữ liệu văn bản; process nhận có thể có FD 7 trỏ tới tài nguyên hoàn toàn khác.

## 13. Handle là capability tới tài nguyên hay chỉ là identifier?

Trong một số thiết kế, handle không chỉ định danh mà còn đại diện cho quyền truy cập đã được cấp. Có thể xem nó như một **capability** trong phạm vi API: người giữ handle hợp lệ có thể thực hiện một tập thao tác được cho phép.

Tuy nhiên, không phải mọi identifier đều là capability:

- File ID có thể chỉ nhận diện file; muốn mở vẫn cần kiểm tra quyền.
- Đường dẫn là tên để phân giải; người biết đường dẫn không nhất thiết có quyền truy cập.
- Handle mở file với quyền đọc có thể không cho phép ghi.
- Process-local FD chỉ dùng được qua bảng descriptor của process sở hữu nó.
- Token của ứng dụng có thể là định danh, credential hoặc capability tùy thiết kế bảo mật.

Không nên xem handle như một bí mật đủ để xác thực người dùng trong mọi hệ thống. Quyền của handle phụ thuộc cơ chế OS/runtime, phạm vi process và chính sách API.

## 14. Access mode và nguyên tắc quyền tối thiểu

Khi mở tài nguyên, chương trình thường yêu cầu một tập quyền: đọc, ghi, đọc/ghi, thực thi hoặc điều khiển. Hệ thống có thể kiểm tra quyền dựa trên user, group, ACL, capability, namespace hoặc policy riêng.

Nguyên tắc quyền tối thiểu:

- Chỉ yêu cầu quyền cần thiết cho công việc.
- Không mở file ghi nếu chỉ cần đọc.
- Không kế thừa handle nhạy cảm cho child process nếu không cần.
- Không giữ handle lâu hơn thời gian sử dụng.
- Đóng hoặc thu hồi quyền khi công việc kết thúc.
- Xác thực tên/ID từ input không tin cậy trước khi mở.
- Không dùng một handle quyền rộng cho mọi subsystem nếu có thể tách quyền.

Một handle đã mở có thể tiếp tục cho phép truy cập theo quyền được cấp tại thời điểm mở, tùy semantics OS. Vì vậy, thay đổi quyền trên tên tài nguyên không nhất thiết có tác động giống nhau tới mọi handle đã tồn tại.

## 15. Handle lifetime và ownership

Một handle hợp lệ chỉ có thể được sử dụng trong thời gian nó còn mở và còn thuộc phạm vi cho phép. Cần có một chủ thể chịu trách nhiệm đóng hoặc giải phóng nó.

Các mô hình ownership thường gặp:

- **Single owner:** một thành phần chịu trách nhiệm close.
- **Shared ownership:** nhiều thành phần cùng giữ tham chiếu; tài nguyên đóng khi tham chiếu cuối cùng được release theo cơ chế.
- **Borrowed handle:** thành phần khác chỉ mượn trong thời hạn, không được close.
- **Transferred ownership:** quyền quản lý được chuyển cho thành phần nhận.
- **Scoped ownership:** handle được đóng khi một scope hoặc operation kết thúc.

~~~mermaid
flowchart TD
    A["Open resource"]
    A --> B["Owner giữ handle"]
    B --> C["Dùng trong operation"]
    C --> D{"Còn cần sử dụng?"}
    D -->|"Có"| C
    D -->|"Không"| E["Close / release"]
    E --> F["Handle hết hiệu lực"]
~~~

Một lỗi thường gặp là hai thành phần cùng nghĩ mình là owner. Thành phần thứ nhất close handle trong khi thành phần thứ hai vẫn dùng; hoặc không thành phần nào close vì mỗi bên nghĩ bên kia chịu trách nhiệm.

Hợp đồng API cần nói rõ hàm nào nhận ownership, hàm nào chỉ mượn và ai phải cleanup.

## 16. Close không nhất thiết đồng nghĩa dữ liệu đã bền vững

Đóng handle thường giải phóng tham chiếu của process tới tài nguyên. Nhưng với file, dữ liệu có thể còn nằm trong buffer của runtime, page cache hoặc cache của thiết bị.

Cần phân biệt:

- **Flush user-space buffer:** đẩy dữ liệu từ buffer của thư viện/runtime xuống tầng OS.
- **Close descriptor/handle:** kết thúc một lần truy cập hoặc bỏ một tham chiếu.
- **Sync/durable flush:** yêu cầu hệ thống lưu dữ liệu tới mức bền vững theo API và nền tảng.
- **Commit transaction:** xác nhận thay đổi theo semantics của database hoặc storage engine.

~~~mermaid
flowchart LR
    A["Application buffer"] -->|"flush"| B["OS / kernel cache"]
    B -->|"writeback"| C["Storage device"]
    A -->|"close handle"| D["Release process reference"]
    D -.->|"không tự chứng minh durable"| C
~~~

Close thành công không phải bằng chứng phổ quát rằng dữ liệu đã nằm bền vững trên thiết bị. Nếu nghiệp vụ yêu cầu durability, cần dùng cơ chế flush/sync/transaction phù hợp và hiểu guarantee của nền tảng.

## 17. File descriptor và stream wrapper

Runtime hoặc thư viện thường cung cấp abstraction cao hơn như stream, reader, writer hoặc file object. Wrapper có thể bổ sung buffering, encoding văn bản, format parsing, line-based reading, error conversion, async API và automatic cleanup.

Một stream wrapper có thể sở hữu underlying FD/handle, hoặc chỉ mượn nó. Khi đóng wrapper, underlying handle có thể được đóng theo contract; một số wrapper có chế độ leave-open để không đóng tài nguyên gốc.

~~~text
raw_handle = open_resource()
stream = create_buffered_stream(raw_handle, owns_handle = true)

read_lines(stream)
close(stream)  # có thể đồng thời đóng raw_handle
~~~

Nếu hai wrapper cùng nghĩ mình sở hữu một handle, double-close có thể xảy ra. Nếu cả hai đều nghĩ không sở hữu, handle có thể bị leak. Ownership của wrapper phải được ghi rõ trong API.

## 18. Blocking và nonblocking I/O

Handle có thể được cấu hình hoặc sử dụng theo chế độ blocking/nonblocking tùy loại tài nguyên và API.

- **Blocking I/O:** thao tác có thể chờ cho tới khi dữ liệu sẵn sàng, buffer có chỗ hoặc điều kiện hoàn tất.
- **Nonblocking I/O:** thao tác trả về sớm nếu hiện chưa thể tiến hành, thường báo trạng thái cần thử lại hoặc chờ sự kiện.
- **Timeout-based I/O:** thao tác chờ tối đa một khoảng thời gian được chỉ định.
- **Asynchronous I/O:** ứng dụng khởi tạo operation và nhận completion sau qua callback, future, event hoặc completion queue.

Nonblocking không đồng nghĩa asynchronous. Nonblocking thường mô tả hành vi của một lời gọi I/O khi chưa sẵn sàng; asynchronous mô tả cách operation được khởi chạy và báo hoàn tất mà caller không phải chờ đồng bộ trong cùng lời gọi.

## 19. Readiness notification và completion notification

Một số API báo **readiness**: tài nguyên có thể đọc/ghi mà không block tại thời điểm kiểm tra. Ứng dụng sau đó tự gọi thao tác I/O.

Một số API báo **completion**: ứng dụng đã submit một operation, và hệ thống báo khi operation đó hoàn tất hoặc thất bại.

| Mô hình | Hệ thống thông báo | Việc ứng dụng làm tiếp |
| --- | --- | --- |
| Readiness | Socket/file descriptor sẵn sàng cho một thao tác | Gọi read/write và xử lý kết quả |
| Completion | Operation đã hoàn tất hoặc thất bại | Thu nhận số byte, trạng thái và xử lý kết quả |
| Blocking call | Lời gọi trả về sau khi có kết quả hoặc lỗi | Tiếp tục ngay trong luồng gọi |
| Async future/callback | Completion được chuyển qua một cơ chế khác | Await, callback hoặc dequeue kết quả |

Trên POSIX, các cơ chế như poll/epoll/kqueue thường được dùng theo mô hình readiness cho nhiều loại I/O. Windows IO completion ports là một ví dụ mô hình completion. Đây là ví dụ nền tảng, không phải hai khái niệm có thể thay thế trực tiếp trong mọi trường hợp.

### 19.1. Lifetime của buffer trong async I/O

Khi submit một operation bất đồng bộ, buffer và context gắn với operation có thể phải tồn tại tới khi completion được báo. Không được giải phóng hoặc tái sử dụng buffer quá sớm.

Một operation async thường cần quản lý handle tài nguyên, buffer hoặc vùng dữ liệu, operation ID/context, cancellation token hoặc trạng thái hủy, completion callback/queue và quy tắc giải phóng khi hoàn tất hoặc lỗi.

Đóng handle không nhất thiết hủy an toàn mọi operation đang chờ. Semantics phụ thuộc API; cần xác định cách cancel, drain completion và cleanup buffer.

## 20. Đóng handle khi có I/O đang diễn ra

Đây là tình huống dễ gây lỗi lifetime. Một thread có thể đang dùng FD/handle trong khi thread khác close nó. Nếu giá trị descriptor được tái sử dụng, thao tác tiếp theo có thể vô tình nhắm vào tài nguyên khác.

Các chiến lược:

- Dùng ownership một chiều để chỉ một thành phần được phép close.
- Dùng reference/lease cho mỗi operation đang chạy.
- Dừng nhận operation mới trước khi close.
- Hủy hoặc chờ operation đang chờ theo contract API.
- Drain completion và callback trước khi giải phóng context.
- Dùng state machine cho vòng đời open → closing → closed.
- Không giữ raw descriptor sau khi wrapper đã đóng.

~~~mermaid
stateDiagram-v2
    [*] --> Open
    Open --> Closing: Ngừng nhận I/O mới
    Closing --> Draining: Cancel hoặc chờ I/O đang chạy
    Draining --> Closed: Không còn operation giữ tài nguyên
    Closed --> [*]
~~~

Một thao tác close có thể thất bại hoặc có semantics khác nhau tùy tài nguyên. Không nên retry close mù quáng bằng cùng số FD nếu có khả năng descriptor đã được giải phóng và tái sử dụng.

## 21. Pipe, socket và device cũng dùng handle

Handle không chỉ dành cho file thông thường.

- **Pipe:** một đầu đọc và một đầu ghi; lifetime của các endpoint ảnh hưởng tới EOF và broken-pipe behavior.
- **Socket:** handle đại diện cho endpoint giao tiếp; cần xử lý connect, read/write, shutdown và close.
- **Device:** handle có thể cấp quyền điều khiển thiết bị và gửi lệnh đặc thù.
- **Event/notification object:** handle cho phép chờ hoặc phát tín hiệu đồng bộ.
- **Process/thread:** một số OS cung cấp handle để truy vấn trạng thái hoặc thực hiện thao tác quản lý.
- **Directory:** handle có thể dùng cho enumeration hoặc thao tác tương đối với directory.

API và loại thao tác được phép phụ thuộc loại object. Không phải mọi handle đều hỗ trợ read/write giống file.

## 22. Resource ID và handle trong hệ thống phân tán

Trong hệ thống phân tán, một service thường trao đổi resource ID, URI hoặc token thay vì OS handle. Ví dụ, service gửi object ID để service khác truy vấn database hoặc object storage.

Một resource ID có thể tồn tại qua restart, nhưng không đồng nghĩa bên nhận có quyền truy cập. Service vẫn cần authorization, tenant scope, expiry và kiểm tra trạng thái.

Một URL có thể vừa định vị tài nguyên vừa chứa credential tạm thời, nhưng không nên xem mọi URI là capability an toàn. Token ký hoặc capability URL cần được bảo vệ như credential.

Không thể gửi một Windows HANDLE hoặc POSIX FD qua network dưới dạng số rồi dùng trực tiếp trên máy khác. Muốn chia sẻ tài nguyên phải dùng giao thức có hỗ trợ, chẳng hạn transfer qua IPC cục bộ, shared storage hoặc một API dịch vụ.

## 23. Security: không tin handle, ID hoặc path từ nguồn không tin cậy

Đầu vào như path, resource ID hoặc token có thể bị giả mạo, hết hạn hoặc trỏ tới tài nguyên ngoài phạm vi được phép.

Cần kiểm tra:

- Người gọi có quyền mở hoặc thao tác tài nguyên không?
- Path có thể thoát khỏi thư mục gốc dự kiến qua thành phần thư mục cha, symbolic link hoặc mount không?
- Resource ID có thuộc tenant hoặc namespace đúng không?
- Handle có được cấp từ API tin cậy và còn hợp lệ không?
- Quyền của handle có vượt quá nhu cầu không?
- Child process có được kế thừa quyền không cần thiết không?
- Có thể bị TOCTOU giữa bước kiểm tra tên và bước mở không?
- Có thể dùng handle-relative operation để giữ đúng đối tượng đã mở không?

Một kiểm tra path rồi mở path ở thao tác riêng có thể gặp race nếu đối tượng tên đó bị thay đổi giữa hai bước. Với thao tác nhạy cảm, nên dùng API và protocol bảo đảm việc kiểm tra/quyền gắn với đối tượng đã mở, theo khả năng nền tảng.

## 24. Resource leak và cách chẩn đoán

**Resource leak** xảy ra khi chương trình giữ handle hoặc tài nguyên lâu hơn cần thiết mà không giải phóng đúng lúc. Không phải mọi leak đều làm RAM tăng rõ rệt; có thể cạn file descriptor, socket, process handle, kernel object hoặc giới hạn thiết bị.

Dấu hiệu thường gặp:

- Số lượng FD/handle tăng dần theo request.
- Mở file/socket mới nhưng số close không tương ứng.
- Process không nhận EOF vì còn một pipe writer mở.
- Không thể tạo socket/file mới do cạn giới hạn.
- File vẫn bị khóa hoặc không thể thay thế/xóa theo semantics hệ thống.
- Thread/task giữ wrapper hoặc callback tham chiếu tới resource.
- Handle tăng sau mỗi lần reconnect hoặc retry.

Các bước điều tra:

1. Xác định loại resource tăng: file, socket, pipe, event, process hay device.
2. Lấy snapshot handle/descriptor table theo thời gian.
3. Nhóm theo resource type, target path hoặc stack tạo nếu công cụ hỗ trợ.
4. Kiểm tra đường code open/create và close/release.
5. Xem ownership wrapper, exception path, cancellation và early return.
6. Kiểm tra child process inheritance và duplicate handles.
7. So sánh số lượng sau khi request/session hoàn tất.
8. Thêm metric open count, close count, active handles và tuổi handle.

Ví dụ quan sát trên Linux:

~~~bash
# Liệt kê descriptor của process
ls -l /proc/1234/fd

# Đếm descriptor hiện có
find /proc/1234/fd -maxdepth 1 -type l | wc -l

# Thống kê giới hạn descriptor của process
cat /proc/1234/limits
~~~

Trên Windows có thể dùng Process Explorer hoặc công cụ hệ thống tương đương để xem loại handle, tên đối tượng và số lượng. Cần quyền phù hợp; snapshot có thể thay đổi trong lúc process vẫn chạy.

## 25. Quy tắc quản lý lifetime an toàn

Một quy trình quản lý tài nguyên có thể gồm:

1. **Acquire:** mở hoặc nhận handle.
2. **Validate:** kiểm tra kết quả và quyền thao tác.
3. **Assign owner:** xác định thành phần chịu trách nhiệm.
4. **Use:** thao tác trong thời hạn handle còn hợp lệ.
5. **Stop new work:** ngăn operation mới khi bắt đầu shutdown.
6. **Cancel/drain:** xử lý operation đang chờ theo semantics.
7. **Release:** close handle bằng API phù hợp.
8. **Invalidate local references:** không cho code tiếp tục dùng handle cũ.
9. **Record outcome:** ghi nhận lỗi cleanup nếu có và bảo đảm không che mất lỗi chính.

Một số runtime hỗ trợ scope-based cleanup, resource guard hoặc destructor để tự động release khi scope kết thúc. Dù dùng cơ chế nào, vẫn cần xác định ownership transfer và tránh double-close.

### 25.1. Bản ghi ownership mẫu

~~~text
Resource:
Resource name / ID:
Handle type:
Owner:
Borrowers:
Access rights:
Open time:
Async operations in flight:
Close condition:
Cancellation / drain policy:
Cleanup API:
Failure handling:
Metrics:
~~~

Bản ghi này hữu ích khi tài nguyên được chia sẻ giữa nhiều module hoặc sống lâu qua nhiều request.

## 26. Những nhầm lẫn cần tránh

**“FD là file.”** Không. FD là chỉ mục tham chiếu tới một đối tượng mở; nó có thể đại diện cho socket, pipe, device hoặc loại tài nguyên khác.

**“Handle là địa chỉ kernel object.”** Không. Handle thường là token opaque được tra cứu qua cơ chế quản lý của OS/runtime.

**“Path và FD là một.”** Không. Path là tên dùng để phân giải tài nguyên; FD là tham chiếu tới lần mở cụ thể.

**“Gửi số FD sang process khác là chuyển tài nguyên.”** Không. Cần inheritance, duplicate, descriptor passing hoặc cơ chế IPC được hỗ trợ.

**“Duplicate luôn giống reopen.”** Không. Duplicate có thể cùng tham chiếu một open file description và chia sẻ offset/trạng thái; reopen thường tạo trạng thái mở riêng.

**“Close làm dữ liệu chắc chắn được ghi bền vững.”** Không. Flush, close và durable sync/transaction là các bước khác nhau.

**“Handle còn số thì chắc chắn còn hợp lệ.”** Không. Giá trị có thể đã đóng và được tái sử dụng cho tài nguyên khác.

**“Channel hoặc stream wrapper đóng là chỉ đóng buffer.”** Không nhất thiết. Wrapper có thể sở hữu underlying handle và đóng nó theo contract.

**“Cancel async operation rồi có thể giải phóng buffer ngay.”** Không. Cần chờ completion/cancellation acknowledgement theo semantics API.

**“Process exit là cách cleanup duy nhất.”** Không. Tài nguyên nên được release theo vòng đời bình thường; dựa vào process exit có thể làm cạn giới hạn và gây lỗi khi chạy lâu.

## 27. Ghi nhớ

**Resource name** giúp tìm tài nguyên. **Resource identifier** nhận diện một thực thể trong miền dữ liệu. **Handle** là token đang có hiệu lực để thao tác với tài nguyên đã mở hoặc được cấp quyền. **File descriptor** là một dạng handle phổ biến trên POSIX; **Windows HANDLE** là abstraction opaque cho nhiều loại kernel object.

Khi làm việc với I/O, cần nắm sáu điểm:

1. **Phạm vi:** handle thường gắn với process/runtime và không dùng trực tiếp ở process khác.
2. **Ánh xạ:** descriptor table hoặc handle table liên kết token với đối tượng được quản lý.
3. **Duplicate và inheritance:** có thể tạo thêm tham chiếu hoặc truyền quyền, nhưng semantics về offset, flags và ownership cần được hiểu rõ.
4. **Lifetime:** một owner phải chịu trách nhiệm close/release; handle đóng có thể được tái sử dụng.
5. **Async I/O:** handle, buffer và operation context phải sống tới khi operation hoàn tất theo contract.
6. **Security và chẩn đoán:** dùng quyền tối thiểu, kiểm tra nguồn định danh, theo dõi số handle và xử lý cleanup trên mọi đường lỗi.

File descriptor và handle là lớp tham chiếu giúp chương trình làm việc với tài nguyên I/O do hệ thống quản lý. Hiểu đúng chúng giúp tránh nhầm tên với quyền truy cập, tránh stale handle và resource leak, đồng thời xây dựng vòng đời I/O an toàn trong runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
