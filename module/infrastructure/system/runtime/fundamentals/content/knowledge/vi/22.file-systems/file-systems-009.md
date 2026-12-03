# Khác biệt giữa tệp cục bộ, hệ thống tệp mạng và thiết bị đặc biệt

Một chương trình có thể mở một đường dẫn, đọc dữ liệu rồi đóng handle. Nhưng đường dẫn đó có thể trỏ tới tệp nằm trên ổ đĩa của máy, một thư mục được chia sẻ qua mạng, hoặc một thiết bị được hệ điều hành biểu diễn bằng giao diện giống tệp. Cùng một thao tác ở tầng ứng dụng không có nghĩa các đối tượng này có cùng khả năng, độ trễ, quy tắc nhất quán hay cách xử lý lỗi.

Bài thuộc chương **Hệ thống tệp** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ lập trình. Bài xem xét sự khác biệt giữa tệp cục bộ, hệ thống tệp mạng và thiết bị đặc biệt từ góc nhìn hệ điều hành/runtime: cách nhận diện, semantics đọc/ghi, metadata, cache, locking, durability, lỗi và cách thiết kế lớp I/O có khả năng thích nghi với từng loại tài nguyên.

Sau bài học, bạn có thể:

- Giải thích vì sao cùng một API file có thể truy cập các loại tài nguyên khác nhau.
- Phân biệt tệp cục bộ với đường dẫn được mount từ hệ thống tệp mạng.
- Nhận diện NFS, SMB và các dạng lưu trữ từ xa qua mount.
- Phân biệt regular file, character device, block device, FIFO, socket và pseudo filesystem.
- Hiểu khác biệt về seek, EOF, kích thước, metadata, cache, consistency và locking.
- Đánh giá độ trễ, throughput, lỗi mạng, quyền truy cập và durability.
- Tránh giả định mọi handle đều hỗ trợ cùng tập thao tác như một regular file.
- Thiết kế runtime/application dựa trên capability và hợp đồng thực tế của tài nguyên.

## 1. Một giao diện file không có nghĩa một loại tài nguyên

Hệ điều hành thường cung cấp một lớp trừu tượng để chương trình làm việc với tên tài nguyên, handle và các thao tác như open, read, write, close. Trên nhiều hệ thống, giao diện này cho phép truy cập:

- Tệp thông thường lưu dữ liệu.
- Thư mục và metadata của namespace.
- Tệp được phục vụ bởi hệ thống tệp mạng.
- Thiết bị phần cứng thông qua device node hoặc device handle.
- Kênh giao tiếp như named pipe hoặc Unix domain socket.
- Dữ liệu trạng thái được trình bày qua pseudo filesystem.

Vì vậy, việc một API chấp nhận một pathname hoặc file descriptor không chứng minh đối tượng phía sau là tệp dữ liệu thông thường.

### 1.1. Lớp trừu tượng VFS

Trên các hệ điều hành có kiến trúc kiểu Unix, **Virtual File System (VFS)** cung cấp một lớp giao diện chung để kernel làm việc với nhiều loại filesystem và đối tượng file. VFS có thể định tuyến thao tác tới filesystem driver, network filesystem client hoặc device driver tương ứng.

~~~mermaid
flowchart TD
    A["Ứng dụng / Runtime"] --> B["File API: open, read, write, close"]
    B --> C["Kernel file abstraction / VFS"]
    C --> D["Local filesystem"]
    C --> E["Network filesystem client"]
    C --> F["Device driver / special file"]
    C --> G["Pseudo filesystem"]
    D --> H["Local storage / RAM-backed storage"]
    E --> I["Network protocol"]
    I --> J["Remote server / storage"]
    F --> K["Hardware hoặc kernel subsystem"]
    G --> L["Kernel state / virtual entries"]
~~~

Đây là mô hình khái niệm. Tên lớp và đường đi cụ thể phụ thuộc hệ điều hành. Trên Windows, các handle, filesystem driver, redirector và device object tạo ra kiến trúc tương đương về vai trò nhưng không nhất thiết dùng thuật ngữ VFS.

### 1.2. Pathname, handle và đối tượng phía sau

- **Pathname** là tên dùng để tìm một đối tượng trong namespace.
- **Handle/file descriptor** là tham chiếu do hệ điều hành cấp sau khi mở hoặc tạo tài nguyên.
- **Filesystem/driver** quyết định cách thao tác được thực hiện.
- **Backing resource** là nơi dữ liệu hoặc trạng thái thực sự được cung cấp: ổ đĩa, server, thiết bị hoặc kernel.

Sau khi mở, handle thường đại diện cho một đối tượng cụ thể. Việc đổi tên hoặc xóa pathname không nhất thiết làm handle đang mở mất hiệu lực ngay; semantics phụ thuộc filesystem và hệ điều hành.

## 2. Ba nhóm tài nguyên chính

| Nhóm | Dữ liệu/trạng thái đến từ đâu? | Đặc điểm thường gặp |
|---|---|---|
| **Tệp cục bộ** | Filesystem có backing trên máy hiện tại, chẳng hạn ổ đĩa hoặc vùng RAM | Độ trễ thường thấp hơn truy cập qua mạng; phụ thuộc thiết bị, cache và filesystem |
| **Hệ thống tệp mạng** | Server hoặc hệ thống lưu trữ từ xa được trình bày qua mount/redirector | Có độ trễ mạng, cache phía client, lỗi kết nối và semantics phân tán |
| **Thiết bị đặc biệt** | Driver, thiết bị phần cứng hoặc subsystem của kernel | Hành vi phụ thuộc loại thiết bị; không nhất thiết có kích thước, seek hay EOF như regular file |

Ba nhóm này là cách phân loại theo nguồn cung cấp và semantics. Một đường dẫn có thể được mount qua container, overlay hoặc bind mount nên tên đường dẫn đơn thuần không cho biết dữ liệu thực sự nằm ở đâu.

### 2.1. Đường dẫn không tiết lộ chắc chắn backing

Một thư mục như /data có thể là:

- Thư mục trên ổ đĩa cục bộ.
- Điểm mount NFS hoặc SMB.
- Volume được runtime container gắn vào.
- Overlay filesystem kết hợp nhiều lớp.
- tmpfs hoặc filesystem chỉ tồn tại trong RAM.

Muốn xác định, cần xem thông tin mount/filesystem của hệ điều hành hoặc metadata của handle, không chỉ nhìn prefix của pathname.

## 3. Tệp cục bộ (local file)

Tệp cục bộ thường được phục vụ bởi filesystem có backing trên máy hiện tại. Backing có thể là ổ SSD/HDD, thiết bị flash, volume ảo hoặc vùng RAM như tmpfs. Vì vậy, “cục bộ” mô tả đường truy cập và miền quản lý, không nhất thiết đồng nghĩa với một đĩa quay vật lý gắn trực tiếp.

### 3.1. Đặc điểm thường gặp

- Đọc/ghi đi qua filesystem và cache của máy.
- Độ trễ không phụ thuộc round-trip mạng tới file server.
- Metadata và quyền truy cập được kiểm tra theo filesystem cục bộ.
- Có thể hỗ trợ seek, mmap, rename, hard link, locking và các thao tác khác, tùy filesystem.
- Lỗi thường liên quan tới thiết bị, filesystem, quyền, dung lượng hoặc trạng thái mount.

Không nên xem các đặc điểm này là bảo đảm tuyệt đối. Một filesystem cục bộ có thể có giới hạn riêng; thiết bị có thể lỗi; thao tác flush có thể chậm; và file handle có thể nằm trên một lớp ảo hóa.

### 3.2. Đường đọc dữ liệu

Một lần đọc tệp có thể được phục vụ từ page cache mà không cần truy cập thiết bị vật lý ngay lúc đó. Nếu dữ liệu chưa có trong cache, filesystem có thể yêu cầu đọc từ thiết bị. Kernel sau đó có thể giữ dữ liệu trong cache để các lần đọc tiếp theo nhanh hơn.

~~~mermaid
flowchart TD
    A["Ứng dụng read()"] --> B["Filesystem / page cache"]
    B --> C{"Dữ liệu đã có trong cache?"}
    C -- "Có" --> D["Sao chép/trả dữ liệu cho ứng dụng"]
    C -- "Chưa" --> E["Yêu cầu thiết bị lưu trữ"]
    E --> F["Thiết bị hoàn tất đọc"]
    F --> G["Cập nhật cache"]
    G --> D
~~~

Đây là mô hình buffered I/O phổ biến. Direct I/O hoặc memory mapping có thể thay đổi đường đi và yêu cầu căn chỉnh, nhưng không làm mất mọi lớp cache hoặc chi phí quản lý.

### 3.3. Khi nào local file vẫn chậm?

- Cache miss và truy cập ngẫu nhiên trên thiết bị có latency cao.
- Thiết bị đang bão hòa bởi nhiều request.
- Filesystem cần journal hoặc metadata update.
- Dữ liệu bị phân mảnh hoặc có nhiều thao tác đồng bộ.
- Process bị tranh chấp CPU hoặc lock.
- Dữ liệu nằm trong lớp mã hóa, nén hoặc ảo hóa.

Do đó, “local” không đồng nghĩa “luôn nhanh” hay “không thể lỗi”.

## 4. Hệ thống tệp mạng (network filesystem)

Hệ thống tệp mạng cho phép client truy cập namespace và dữ liệu do một server hoặc cụm lưu trữ từ xa quản lý. Trên client, một thư mục mạng có thể xuất hiện như một phần của cây thư mục bình thường.

Các ví dụ phổ biến:

- **NFS (Network File System):** thường gặp trong môi trường Unix/Linux và hạ tầng máy chủ.
- **SMB (Server Message Block):** phổ biến trong chia sẻ tệp giữa Windows và các hệ thống tương thích.
- Các filesystem phân tán khác có thể cung cấp namespace và semantics riêng.

### 4.1. Đường đi của một thao tác

~~~mermaid
flowchart TD
    A["Ứng dụng đọc/ghi pathname đã mount"] --> B["Filesystem client / redirector"]
    B --> C["Cache và kiểm tra trạng thái phía client"]
    C --> D["Gửi request qua mạng"]
    D --> E["Remote server"]
    E --> F["Filesystem/storage phía server"]
    F --> G["Kết quả hoặc dữ liệu trả về"]
    G --> H["Client cập nhật cache và trả kết quả"]
    H --> I["Ứng dụng"]
~~~

Một số thao tác có thể được phục vụ từ cache client; thao tác khác cần trao đổi với server. Vì vậy, không phải mỗi read/write đều tương ứng đúng một gói mạng.

### 4.2. Đặc điểm thường gặp

- Độ trễ phụ thuộc mạng, server, queue và cache.
- Client có thể cache dữ liệu hoặc metadata.
- Quyền truy cập có thể cần ánh xạ danh tính giữa client và server.
- Locking và rename cần phối hợp giữa nhiều client.
- Mất mạng hoặc server restart có thể làm thao tác đang mở thất bại.
- Một số thao tác có thể trả lỗi stale handle hoặc trạng thái không xác định sau timeout.

### 4.3. Network filesystem không phải chỉ là “đĩa ở xa”

Client và server có thể cùng quan sát một file. Khi nhiều client cùng đọc/ghi, hệ thống cần quy tắc cache coherence, lock, lease hoặc invalidation. Các quy tắc này có thể khác nhau theo protocol, phiên bản, cấu hình mount và server.

Do đó, chương trình không nên giả định semantics của một filesystem mạng giống hệt filesystem cục bộ chỉ vì cả hai dùng cùng API read/write.

## 5. NFS, SMB và filesystem phân tán

### 5.1. NFS

NFS cung cấp giao thức truy cập filesystem từ xa. Client thường mount export từ server vào namespace cục bộ. Các phiên bản và cấu hình NFS có thể khác nhau về state management, locking, cache, recovery và semantics của thao tác.

Khi ứng dụng dùng NFS, cần quan tâm:

- Thời gian timeout/retransmission.
- Hành vi khi server mất kết nối hoặc khởi động lại.
- File handle có thể stale sau thay đổi phía server hay không.
- Cách cache attribute/data được cấu hình.
- Cơ chế locking và phạm vi phối hợp giữa client.

Không nên áp dụng một mô tả chi tiết của một phiên bản NFS cho mọi môi trường NFS.

### 5.2. SMB

SMB cung cấp chia sẻ tệp và một số dịch vụ liên quan qua mạng. Client có thể truy cập share qua UNC path hoặc mount/drive mapping. SMB có các cơ chế cache, lease/oplock, xác thực và quyền truy cập riêng.

Khi ứng dụng dùng SMB, cần quan tâm:

- Kết nối phiên và xác thực có thể hết hạn hoặc bị ngắt.
- Lease/oplock ảnh hưởng cách client cache và phối hợp truy cập.
- ACL và danh tính người dùng có thể khác mô hình UID/GID kiểu Unix.
- File đang mở hoặc đang được chia sẻ có thể bị ảnh hưởng bởi share mode.
- Server-side policy có thể hạn chế thao tác hoặc quyền.

Chi tiết phụ thuộc phiên bản SMB, server, client và cấu hình.

### 5.3. Filesystem phân tán

Một filesystem phân tán có thể phân phối dữ liệu qua nhiều node, replication hoặc object/chunk storage. Nó có thể cung cấp giao diện file quen thuộc nhưng có semantics riêng về consistency, replication, rename, locking, metadata và recovery.

Không nên mặc định mọi hệ thống phân tán đều cung cấp đầy đủ POSIX semantics. Cần kiểm tra hợp đồng của hệ thống cụ thể, nhất là khi ứng dụng phụ thuộc vào atomic rename, file locking hoặc durability.

## 6. Thiết bị đặc biệt (special files/devices)

Trên các hệ thống kiểu Unix, một số đối tượng trong namespace file đại diện cho thiết bị hoặc kênh giao tiếp. Chúng có thể được mở bằng file API, nhưng không nhất thiết lưu nội dung như regular file.

Hai loại device node truyền thống:

- **Character device:** cung cấp luồng dữ liệu hoặc thao tác theo byte/record do driver định nghĩa.
- **Block device:** cung cấp giao diện truy cập theo block, thường liên quan thiết bị lưu trữ.

### 6.1. Character device

Character device có thể đại diện cho terminal, cổng serial, thiết bị cảm biến hoặc một giao diện driver. Read/write có thể có semantics đặc thù:

- Dữ liệu có thể đến theo thời gian thực.
- Read có thể chờ dữ liệu mới.
- Seek có thể không hỗ trợ.
- Kích thước file có thể không có ý nghĩa như regular file.
- Một số ioctl hoặc thao tác điều khiển riêng có thể cần thiết.

### 6.2. Block device

Block device cung cấp khả năng truy cập dữ liệu theo đơn vị block. Ví dụ, một thiết bị lưu trữ có thể được trình bày như block device để filesystem hoặc công cụ quản lý volume sử dụng.

Truy cập block device trực tiếp khác với đọc một tệp thông thường:

- Có thể cần alignment và kích thước I/O phù hợp.
- Ghi sai offset có thể phá hủy metadata hoặc dữ liệu của filesystem.
- Quyền truy cập thường bị hạn chế.
- Cần hiểu cache, flush, ordering và durability của thiết bị.

Ứng dụng thông thường nên dùng filesystem hoặc API lưu trữ phù hợp thay vì tự đọc/ghi raw block device nếu không có yêu cầu chuyên biệt.

### 6.3. Ví dụ device file

Trên một số hệ thống Unix/Linux:

| Ví dụ | Vai trò khái quát |
|---|---|
| /dev/null | Ghi bỏ dữ liệu; đọc thường trả EOF |
| /dev/zero | Đọc cung cấp các byte 0 |
| /dev/tty | Truy cập terminal điều khiển theo ngữ cảnh |
| /dev/random | Giao diện nguồn ngẫu nhiên theo semantics của hệ thống |
| /dev/sda hoặc tên tương tự | Có thể đại diện block device; tên thực tế phụ thuộc hệ thống |

Đây là ví dụ theo nền tảng, không phải pathname khả dụng trên mọi OS hoặc mọi máy. Cần kiểm tra quyền và tài liệu thiết bị trước khi thao tác.

## 7. FIFO, pipe và socket: file-like IPC không phải regular file

Một số loại tài nguyên giao tiếp liên tiến trình cũng xuất hiện trong namespace file hoặc được mở bằng handle có API tương tự.

### 7.1. FIFO/named pipe

FIFO cho phép một process ghi dữ liệu để process khác đọc. Dữ liệu thường được tiêu thụ theo luồng; khi đọc, chương trình có thể phải chờ writer hoặc dữ liệu. FIFO không phải tệp lưu trữ bền vững và thường không hỗ trợ seek như regular file.

### 7.2. Unix domain socket

Unix domain socket cung cấp giao tiếp giữa các process trên cùng hệ thống. Một pathname có thể dùng để định danh endpoint, nhưng dữ liệu đi qua socket chứ không được lưu như nội dung file thông thường.

Socket có semantics stream hoặc message-oriented tùy loại. Cần xử lý partial read/write, kết nối đóng và trạng thái chờ như với network socket.

### 7.3. Phân biệt với device node

FIFO và socket có thể được xem là special file type trong mô hình filesystem kiểu Unix, nhưng chúng không phải character/block device node. Chúng là kênh giao tiếp IPC. Cần phân biệt “special file” theo loại inode với “thiết bị phần cứng”.

## 8. Pseudo filesystem: giao diện file cho trạng thái hệ thống

Pseudo filesystem trình bày thông tin hoặc trạng thái kernel dưới dạng cây thư mục và file-like entry. Các entry có thể được tạo động và không đại diện cho dữ liệu lưu bền vững trên đĩa.

Ví dụ trên Linux:

- **procfs** thường trình bày thông tin process và một số trạng thái kernel.
- **sysfs** trình bày đối tượng thiết bị, driver và kernel subsystem.
- **tmpfs** lưu nội dung trong bộ nhớ và có thể dùng cho dữ liệu tạm; nó khác với procfs/sysfs vì có thể chứa file thông thường.

### 8.1. Đọc pseudo file có thể trả dữ liệu động

Một entry có thể sinh nội dung dựa trên trạng thái tại thời điểm đọc. Kích thước hoặc metadata có thể không phản ánh một tệp ổn định. Một số entry hỗ trợ ghi để yêu cầu kernel thay đổi cấu hình hoặc trạng thái, nhưng chỉ theo giao diện được tài liệu hóa.

### 8.2. Không nên nhầm pseudo filesystem với thiết bị đặc biệt

Pseudo filesystem là một filesystem được kernel cung cấp để trình bày namespace hoặc trạng thái. Device node đại diện cho giao diện thiết bị/driver. Cả hai có thể xuất hiện như đường dẫn và có thể mở bằng file API, nhưng nguồn dữ liệu và semantics khác nhau.

### 8.3. Nội dung phụ thuộc nền tảng

procfs, sysfs và các pseudo filesystem tương tự là đặc trưng của hệ điều hành hoặc kernel cụ thể. Runtime đa nền tảng không nên giả định pathname hay schema nội dung giống nhau ở mọi nơi.

## 9. Khác biệt về seek, EOF và kích thước

Các thao tác file quen thuộc không có cùng ý nghĩa trên mọi loại handle.

| Thuộc tính | Regular local file | Network file | Device/pipe/socket/pseudo entry |
|---|---|---|---|
| Seek | Thường hỗ trợ nếu filesystem cho phép | Thường có thể hỗ trợ, nhưng latency và semantics phụ thuộc protocol | Có thể không hỗ trợ hoặc có ý nghĩa riêng |
| EOF | Đọc tới cuối nội dung hiện tại thường trả EOF | Có thể chịu ảnh hưởng thay đổi từ client khác và semantics cache | Có thể là đóng stream, trạng thái thiết bị hoặc không áp dụng như file |
| File size | Thường có metadata kích thước | Có thể cache hoặc thay đổi từ client khác | Có thể không có ý nghĩa hoặc là giá trị động |
| Append | Có thể có atomicity trong phạm vi filesystem/API | Cần kiểm tra semantics server/protocol | Có thể không hỗ trợ |
| mmap | Thường được hỗ trợ tùy filesystem | Phụ thuộc client/protocol và cấu hình | Thường không áp dụng hoặc có semantics riêng |
| Truncate | Thường hỗ trợ nếu quyền và filesystem cho phép | Phụ thuộc protocol/server | Có thể không hỗ trợ |

### 9.1. Seek không phải khả năng phổ quát

Seek thay đổi vị trí đọc/ghi trong một đối tượng có khả năng định vị. Stream socket, pipe hoặc một số thiết bị không có vị trí file theo nghĩa thông thường. API có thể trả lỗi nếu ứng dụng gọi seek trên loại handle không hỗ trợ.

### 9.2. EOF có nhiều ngữ cảnh

Với regular file, EOF thường biểu thị không còn byte nào ở vị trí đọc hiện tại. Với socket stream, read trả 0 thường biểu thị peer đã đóng hướng gửi hoặc stream kết thúc theo giao thức. Với thiết bị, ý nghĩa phụ thuộc driver.

Không nên dùng một cách diễn giải EOF cho mọi loại handle.

### 9.3. Kích thước file có thể không ổn định

Trên network filesystem, một client khác có thể thay đổi nội dung. Trên pseudo file, size có thể là giá trị ảo hoặc không phản ánh lượng dữ liệu đọc được. Với thiết bị, size có thể không có ý nghĩa.

Ứng dụng cần dựa trên semantics của nguồn dữ liệu thay vì luôn cấp phát buffer đúng bằng metadata size rồi giả định một lần đọc sẽ lấp đầy nó.

## 10. Cache và consistency

Cache giúp giảm độ trễ và tải thiết bị/server, nhưng có thể khiến các client quan sát dữ liệu ở những thời điểm khác nhau.

### 10.1. Local filesystem cache

Page cache có thể giữ nội dung tệp trong RAM. Các lần đọc sau có thể được phục vụ từ cache. Khi ghi, dữ liệu có thể được đánh dấu dirty rồi ghi xuống thiết bị sau.

Điều này giúp hiệu năng nhưng cần phân biệt:

- Dữ liệu đã được ứng dụng ghi vào buffer.
- Dữ liệu đã được kernel nhận.
- Dữ liệu đã được filesystem gửi xuống thiết bị.
- Dữ liệu đã đạt mức durability mà ứng dụng yêu cầu.

### 10.2. Client cache trên network filesystem

Network filesystem có thể cache data, attribute hoặc directory entry ở client. Khi client khác thay đổi file, client hiện tại có thể chưa thấy ngay thay đổi tùy cache timeout, lease, invalidation và protocol.

Một số hệ thống cung cấp close-to-open consistency hoặc cơ chế lease/oplock; đó không phải một cam kết nhất quán tức thời phổ quát cho mọi network filesystem.

### 10.3. Cache coherence và invalidation

Để các client không dùng dữ liệu quá cũ, protocol/server có thể phối hợp bằng:

- Lease hoặc oplock.
- Cache timeout.
- Attribute revalidation.
- Invalidation notification.
- Lock hoặc version number.

Mỗi cơ chế có phạm vi và giới hạn riêng. Ứng dụng quan trọng cần đọc rõ consistency model thay vì dựa vào thử nghiệm trên một cấu hình đơn lẻ.

### 10.4. Cache của ứng dụng là một tầng khác

Ứng dụng có thể giữ nội dung file trong bộ nhớ riêng. Khi đó, ngay cả khi filesystem đã cập nhật, ứng dụng vẫn có thể đọc bản cache cũ. Cần phân biệt cache ứng dụng, cache runtime, page cache của OS và cache phía network client.

## 11. Quyền truy cập và danh tính

Một pathname có thể tồn tại nhưng caller không có quyền mở hoặc thao tác. Quyền truy cập được đánh giá qua nhiều lớp:

- Quyền file/directory và ACL.
- Danh tính process/user.
- Quyền được ánh xạ qua network protocol.
- Quyền thiết bị hoặc nhóm được phép truy cập device node.
- Chính sách bảo mật, sandbox, container hoặc service account.

### 11.1. Local permissions

Filesystem cục bộ có thể dùng owner, group, mode bits, ACL và các cơ chế bảo mật bổ sung. Quyền trên directory cũng ảnh hưởng việc tìm kiếm pathname, tạo, xóa hoặc đổi tên entry.

### 11.2. Remote identity mapping

Network filesystem cần xác định client đang truy cập với danh tính nào. Với NFS, UID/GID hoặc cơ chế xác thực mạnh hơn có thể được dùng tùy cấu hình. Với SMB, xác thực phiên và ACL theo mô hình Windows/SMB có thể áp dụng.

Một user có quyền trên client chưa chắc có cùng quyền trên server. Mapping sai có thể dẫn đến permission denied hoặc hành vi owner/group khác dự kiến.

### 11.3. Device permissions

Quyền mở thiết bị có thể cho phép truy cập trực tiếp phần cứng hoặc trạng thái nhạy cảm. Không nên mở rộng quyền device node tùy tiện. Một số thiết bị còn yêu cầu ioctl hoặc capability riêng sau khi mở.

## 12. Locking, atomicity và nhiều client cùng truy cập

Khi nhiều process hoặc client truy cập cùng tài nguyên, cần hiểu phạm vi của lock và tính nguyên tử.

### 12.1. Local locking

Filesystem cục bộ và OS có thể hỗ trợ advisory lock hoặc mandatory lock tùy nền tảng. Advisory lock thường yêu cầu các bên tham gia tự tuân thủ quy ước. Không phải mọi API lock đều ngăn được process khác ghi dữ liệu.

### 12.2. Network locking

Network filesystem có thể cung cấp lock phối hợp qua server hoặc protocol-specific lease. Khi mạng bị ngắt, client restart hoặc lease hết hạn, trạng thái lock có thể cần phục hồi. Cần kiểm tra liệu lock có được bảo đảm qua failover và server restart hay không.

### 12.3. Atomic rename và cập nhật file

Trên nhiều filesystem, rename trong cùng filesystem có thể cung cấp một phép thay thế nguyên tử ở namespace, nhưng phạm vi bảo đảm phụ thuộc OS/filesystem và điều kiện thao tác. Rename qua hai filesystem thường không phải một phép atomic rename đơn giản; có thể thất bại hoặc phải copy rồi xóa.

Với network/distributed filesystem, cần kiểm tra semantics của server và protocol. Không nên suy luận atomicity từ việc API có hàm rename.

### 12.4. File lock không thay thế giao thức dữ liệu

Nếu nhiều client ghi đồng thời, lock chỉ giải quyết một phần bài toán. Ứng dụng còn cần xác định:

- Lock bao phủ file, byte range hay record nào?
- Lock có advisory hay mandatory?
- Lock được giải phóng khi client crash ra sao?
- Dữ liệu có được flush trước khi nhả lock không?
- Client khác có thấy phiên bản mới theo consistency model không?

## 13. Durability: write hoàn tất chưa chắc dữ liệu đã bền vững

**Durability** là mức bảo đảm dữ liệu vẫn tồn tại sau sự cố theo hợp đồng lưu trữ. Một lời gọi write trả thành công có thể chỉ có nghĩa dữ liệu đã được chấp nhận vào buffer/cache ở một tầng.

### 13.1. Local storage

Với filesystem cục bộ, dữ liệu có thể nằm trong page cache trước khi được ghi xuống thiết bị. Ứng dụng cần dùng flush/sync API phù hợp nếu phải bảo đảm dữ liệu đã được đẩy tới mức lưu trữ yêu cầu.

Một quy trình cập nhật file an toàn thường có thể bao gồm ghi file tạm, flush dữ liệu, rename vào vị trí chính thức và đồng bộ directory metadata theo yêu cầu của nền tảng. Các bước chính xác và bảo đảm crash consistency phụ thuộc filesystem và OS.

### 13.2. Network filesystem

Với network filesystem, client có thể nhận xác nhận từ server. Nhưng mức bảo đảm còn phụ thuộc server có ghi xuống storage bền vững hay chỉ cache, cấu hình write-through/commit và semantics protocol.

Không nên coi response thành công từ client API là bảo đảm dữ liệu đã sống sót qua mọi loại lỗi server/storage nếu hợp đồng không nói rõ.

### 13.3. Device I/O

Thiết bị có thể có cache riêng. Flush command, barrier hoặc lệnh đồng bộ phụ thuộc driver và thiết bị. Đối với raw device, sai thứ tự hoặc thiếu flush có thể gây mất hoặc hỏng dữ liệu.

## 14. Lỗi và phục hồi theo loại tài nguyên

Các loại tài nguyên có tập lỗi khác nhau. Ứng dụng cần phân loại lỗi thay vì retry tất cả.

| Nhóm | Ví dụ lỗi | Hướng xử lý |
|---|---|---|
| Local file | Permission denied, no space, I/O error, filesystem read-only | Kiểm tra quyền, dung lượng, trạng thái thiết bị/filesystem; retry chỉ khi lỗi tạm thời |
| Network filesystem | Server unavailable, timeout, stale handle, connection reset, authentication expired | Kiểm tra mạng/server/phiên xác thực; xác định operation có thể retry an toàn không |
| Device | Device busy, unsupported operation, device removed, driver error | Kiểm tra trạng thái thiết bị/driver và hợp đồng thao tác |
| FIFO/socket | Peer closed, broken pipe, would-block, connection reset | Xử lý lifecycle stream, readiness và reconnect theo protocol |
| Pseudo filesystem | Entry biến mất, quyền bị từ chối, giá trị thay đổi | Đọc lại trạng thái, kiểm tra quyền và semantics của kernel interface |

### 14.1. Timeout không nói rõ operation đã xảy ra hay chưa

Với remote operation, client có thể timeout sau khi server đã thực hiện ghi nhưng trước khi response quay về. Retry mù quáng có thể thực hiện thao tác hai lần.

Với các thao tác có side effect, nên dùng request ID, idempotency key, version hoặc cơ chế xác minh trạng thái trước khi retry.

### 14.2. Stale handle

Một handle hoặc file reference có thể không còn hợp lệ sau khi server export thay đổi, filesystem remount, thiết bị bị tháo hoặc đối tượng bị thay thế. Ứng dụng cần biết lỗi stale handle có thể phục hồi bằng cách mở lại hay cần xử lý nghiệp vụ khác.

### 14.3. Partial write và lỗi sau một phần dữ liệu

Nếu thao tác ghi chỉ hoàn tất một phần rồi lỗi, không được giả định không có dữ liệu nào được ghi. Cần theo dõi số byte đã hoàn tất, offset, transaction boundary và khả năng tiếp tục an toàn.

## 15. Độ trễ, throughput và hành vi khi tải cao

Các loại tài nguyên khác nhau có đặc điểm hiệu năng khác nhau.

| Yếu tố | Local file | Network filesystem | Device/special file |
|---|---|---|---|
| Độ trễ | Phụ thuộc cache và thiết bị | Thêm network RTT, server queue và client cache | Phụ thuộc driver, thiết bị và giao thức |
| Throughput | Có thể cao khi truy cập tuần tự/cache tốt | Bị giới hạn bởi mạng, server và số client | Phụ thuộc khả năng thiết bị và kích thước thao tác |
| Concurrency | Phụ thuộc filesystem, thiết bị và lock | Có thể tranh chấp server, lease và network | Driver có thể giới hạn số thao tác đồng thời |
| Failure domain | Thiết bị và filesystem trên máy | Client, mạng, server và storage backend | Thiết bị, driver, firmware và kernel |
| Caching | Page cache và application cache | Cache client, server và application | Có thể không cache hoặc có cache riêng |

### 15.1. Network latency có thể chi phối thao tác nhỏ

Một thao tác đọc vài byte có thể cần round trip tới server nếu không được cache. Nhiều thao tác nhỏ tuần tự vì vậy có thể chậm hơn đáng kể so với một thao tác đọc theo batch.

Có thể cải thiện bằng cách:

- Gom thao tác nhỏ thành batch khi semantics cho phép.
- Giảm round trip metadata không cần thiết.
- Dùng cache có chính sách invalidation phù hợp.
- Đọc theo block hợp lý.
- Tránh giữ worker thread chờ mạng nếu có mô hình async phù hợp.

### 15.2. Locality và số client

Một network filesystem có thể hoạt động tốt với một client nhưng trở thành bottleneck khi nhiều client cùng truy cập cùng directory hoặc file nóng. Cần đo tải phía server và phân phối truy cập, không chỉ đo client.

### 15.3. Device latency không đồng nhất

Một thiết bị có thể có latency thấp cho thao tác tuần tự nhưng cao cho thao tác ngẫu nhiên, hoặc chỉ hỗ trợ một số kích thước/queue depth hiệu quả. Runtime nên tôn trọng khả năng của thiết bị thay vì giả định mọi handle giống nhau.

## 16. Cách nhận diện loại tài nguyên và capability

Không nên quyết định hành vi chỉ dựa trên tên đường dẫn. Hãy xác định loại handle và khả năng thực tế.

### 16.1. Thông tin có thể kiểm tra

Tùy hệ điều hành, có thể kiểm tra:

- File type: regular, directory, character device, block device, FIFO, socket.
- Filesystem type và mount source.
- Device identifier hoặc volume identity.
- Handle flags và access mode.
- Các capability như seek, poll, mmap, lock hoặc ioctl.
- Thông tin server/share và trạng thái kết nối.
- Quyền truy cập và danh tính được ánh xạ.

Trên hệ Unix-like, các API như stat/fstat và thông tin mount có thể giúp phân loại. Trên Windows, có thể cần truy vấn loại handle, volume, reparse point, device control hoặc metadata tương ứng. Cách kiểm tra cụ thể phụ thuộc nền tảng.

### 16.2. Thiết kế theo capability

Một abstraction tốt nên biểu diễn khả năng thay vì giả định mọi tài nguyên đều có cùng thao tác:

| Capability | Ý nghĩa |
|---|---|
| Readable/Writable | Có thể đọc hoặc ghi theo hợp đồng |
| Seekable | Có vị trí và hỗ trợ đổi offset |
| Pollable | Có thể đăng ký chờ readiness |
| Async-completion capable | Có thể submit operation và nhận completion theo API |
| Mappable | Có thể ánh xạ vào không gian địa chỉ |
| Lockable | Có cơ chế khóa được hỗ trợ |
| Durable flush | Có thao tác flush/sync với semantics được xác định |
| Control operations | Có ioctl/device-control hoặc lệnh điều khiển riêng |

Không phải mọi capability có thể xác định hoàn toàn trước khi mở. Một số chỉ biết sau khi truy vấn handle hoặc thử thao tác theo hợp đồng.

### 16.3. Tránh một abstraction file quá mạnh

Nếu lớp runtime giả định mọi nguồn đều:

- Có size ổn định.
- Seek được.
- Có thể mmap.
- Hỗ trợ rename.
- Có locking liên tiến trình.
- Có thể flush để bảo đảm durability.

thì abstraction đó sẽ thất bại với socket, pipe, device, pseudo file hoặc một số network filesystem. Tốt hơn là mô tả tập thao tác được hỗ trợ và cách báo unsupported.

## 17. Ví dụ thiết kế: ứng dụng nhập dữ liệu từ nhiều nguồn

Giả sử một chương trình nhập dữ liệu từ ba nguồn:

1. File cấu hình trên SSD cục bộ.
2. Tệp dữ liệu lớn trên share mạng.
3. Thiết bị đo đạc được trình bày qua device handle.

Cùng một giao diện “đọc dữ liệu” có thể được dùng ở tầng cao, nhưng adapter bên dưới cần xử lý khác nhau.

| Nguồn | Chiến lược đọc | Điều cần kiểm soát |
|---|---|---|
| File cục bộ | Buffered read hoặc mmap nếu phù hợp | Cache, partial read, file thay đổi và durability nếu ghi |
| File mạng | I/O có timeout, batch/chunk, retry có kiểm soát | Mất kết nối, stale handle, cache consistency, identity |
| Thiết bị | API driver/device-specific, có thể dùng poll hoặc control request | Readiness, timeout, quyền, trạng thái thiết bị và định dạng dữ liệu |

### 17.1. Quy trình chung

~~~mermaid
flowchart TD
    A["Nhận nguồn dữ liệu"] --> B["Mở handle"]
    B --> C["Xác định loại và capability"]
    C --> D{"Chọn adapter"}
    D --> E["Local file adapter"]
    D --> F["Network filesystem adapter"]
    D --> G["Device adapter"]
    E --> H["Đọc theo semantics nguồn"]
    F --> H
    G --> H
    H --> I["Chuẩn hóa kết quả và lỗi"]
    I --> J["Đóng handle / cleanup"]
~~~

### 17.2. Kết quả nên giữ thông tin nguồn

Khi chuẩn hóa dữ liệu, không nên loại bỏ mọi thông tin về nguồn. Các trường hữu ích có thể gồm:

- Loại nguồn và định danh handle.
- Thời điểm đọc.
- Số byte thực tế.
- Trạng thái EOF/partial/timeout.
- Phiên bản hoặc metadata nếu nguồn cung cấp.
- Mã lỗi và khả năng retry.

Thông tin này giúp tầng ứng dụng phân biệt dữ liệu rỗng hợp lệ, nguồn đã đóng, dữ liệu đọc thiếu và lỗi tạm thời.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Mọi pathname đều là tệp lưu trên đĩa.” | Pathname có thể trỏ tới network filesystem, device node, FIFO, socket hoặc pseudo entry. |
| “Thư mục nhìn giống local thì dữ liệu nằm trên máy.” | Mount point có thể kết nối tới server hoặc volume ảo. |
| “Network file có semantics giống local file.” | Cache, locking, atomicity, error recovery và durability có thể khác. |
| “Một lần read luôn lấy đủ dữ liệu.” | Read có thể trả partial result; semantics phụ thuộc loại handle. |
| “Mọi file đều seek được.” | Pipe, socket và nhiều device stream không có seek semantics thông thường. |
| “File size luôn cho biết số byte có thể đọc.” | Pseudo file và device có thể không có size ổn định hoặc có ý nghĩa. |
| “Write thành công nghĩa dữ liệu đã bền vững.” | Dữ liệu có thể mới ở cache hoặc buffer; cần flush/sync theo hợp đồng. |
| “File lock luôn phối hợp được mọi client.” | Phạm vi và semantics lock phụ thuộc filesystem, protocol và cách client tuân thủ. |
| “Timeout remote write nghĩa server chưa ghi.” | Server có thể đã thực hiện thao tác nhưng response bị mất. |
| “Device file là một regular file đặc biệt.” | Device node chuyển thao tác tới driver và có semantics riêng. |
| “procfs/sysfs là nơi lưu file cấu hình thông thường.” | Chúng thường trình bày trạng thái kernel hoặc thiết bị dưới dạng entry động. |
| “Có cùng file API thì có cùng capability.” | API chung không bảo đảm seek, mmap, locking, poll hay durability trên mọi handle. |

## 19. Ghi nhớ và áp dụng

Khi một chương trình mở một đường dẫn hoặc handle, hãy lần lượt hỏi:

1. **Nguồn thực sự là gì?** Filesystem cục bộ, network mount, thiết bị, IPC hay pseudo filesystem?
2. **Ai cung cấp semantics?** Filesystem driver, network protocol, server, device driver hay kernel subsystem?
3. **Những thao tác nào được hỗ trợ?** Read/write, seek, mmap, poll, lock, rename, flush hoặc control operation?
4. **Dữ liệu được cache ở đâu?** Application, runtime, page cache, network client hay server?
5. **Consistency và durability được bảo đảm tới mức nào?** Có nhiều client, cache lease, remote commit hoặc device cache không?
6. **Lỗi có thể xảy ra ở tầng nào?** Thiết bị, filesystem, mạng, server, driver, quyền hay runtime queue?
7. **Retry có an toàn không?** Thao tác đã xảy ra một phần hoặc server đã hoàn tất nhưng response bị mất chưa?

**Tệp cục bộ** thường đi qua filesystem và cache trên máy. **Hệ thống tệp mạng** bổ sung client/server, độ trễ mạng, cache phân tán và lỗi kết nối. **Thiết bị đặc biệt** chuyển thao tác tới driver hoặc subsystem với khả năng riêng; FIFO, socket và pseudo filesystem cũng có thể mang hình thức file-like nhưng không phải regular file.

Trong **RUNTIME_FUNDAMENTALS**, lớp file API là một điểm trừu tượng hữu ích, nhưng runtime phải hiểu nguồn tài nguyên và capability thực tế phía sau handle. Phân loại đúng giúp chọn cách đọc/ghi, timeout, locking, cache, retry và durability phù hợp; nhờ đó chương trình xử lý được nhiều loại hệ thống tệp và thiết bị mà không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
