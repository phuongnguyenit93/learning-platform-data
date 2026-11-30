# Hành trình một yêu cầu: từ ứng dụng qua hệ điều hành đến thiết bị

Trong module **Computer Science System Foundations**, một máy tính được nhìn như hệ thống phối hợp giữa ứng dụng, CPU, bộ nhớ, hệ điều hành, thiết bị lưu trữ và mạng. Khi ứng dụng yêu cầu đọc tệp, ghi dữ liệu hoặc gửi thông tin qua mạng, thao tác đó đi qua nhiều lớp phần mềm và phần cứng. Mỗi lớp cung cấp một giao diện, kiểm tra điều kiện cần thiết, quản lý tài nguyên và chuyển công việc đến lớp tiếp theo.

Hành trình này giải thích vai trò của system call, kernel, scheduler, bộ nhớ đệm, filesystem, driver, DMA và interrupt. Nó cũng cho thấy vì sao một lệnh `write()` có thể trả về trước khi dữ liệu được ghi bền vững xuống thiết bị, hoặc vì sao `send()` thành công chưa có nghĩa máy bên kia đã xử lý thông điệp. Theo dõi một yêu cầu từ đầu đến cuối giúp kết nối các khái niệm hệ thống thành một mô hình vận hành thống nhất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả các lớp mà một yêu cầu đi qua từ ứng dụng đến phần cứng.
- Phân biệt lời gọi hàm trong user space với system call đi vào kernel.
- Giải thích vai trò của CPU mode, kiểm tra quyền và kernel subsystem.
- Theo dõi đường đọc/ghi tệp qua file descriptor, VFS, page cache, filesystem và block layer.
- Giải thích cách driver, DMA, interrupt và cơ chế hoàn tất phối hợp với thiết bị.
- Theo dõi đường gửi/nhận dữ liệu qua socket, TCP/IP và card mạng.
- Phân biệt thời điểm API trả về, thời điểm thiết bị hoàn tất và thời điểm dữ liệu được xác nhận ở đầu xa.
- Giải thích khi nào luồng bị chặn, được đánh thức hoặc tiếp tục chạy bởi scheduler.
- Dùng các công cụ hệ thống để tìm lớp đang gây độ trễ hoặc lỗi.

## 1. Một yêu cầu đi qua nhiều lớp

Ứng dụng thường không điều khiển trực tiếp ổ SSD, card mạng hoặc bộ điều khiển thiết bị. Thay vào đó, ứng dụng gọi API do thư viện và hệ điều hành cung cấp. Kernel kiểm tra yêu cầu, xác định tài nguyên, phối hợp với subsystem phù hợp rồi giao tiếp với driver. Driver chuyển yêu cầu thành thao tác mà thiết bị hiểu được.

Mô hình tổng quát:

```mermaid
flowchart TD
    APP[Ứng dụng] --> LIB[API thư viện / runtime]
    LIB --> SC[System call]
    SC --> KERNEL[Kernel: kiểm tra quyền và điều phối]
    KERNEL --> SUB[Subsystem: filesystem hoặc network stack]
    SUB --> QUEUE[Hàng đợi I/O và driver]
    QUEUE --> DEV[Thiết bị: SSD / HDD / NIC]
    DEV --> DONE[Completion: interrupt hoặc polling]
    DONE --> KERNEL
    KERNEL --> APP
```

Đây là sơ đồ khái quát. Không phải mọi yêu cầu đều đi qua tất cả các bước hoặc chạm đến thiết bị vật lý. Một lần đọc có thể được phục vụ từ page cache; một hàm thư viện có thể chỉ xử lý dữ liệu trong user space; một thao tác bất đồng bộ có thể trả về trước khi công việc hoàn tất.

Có thể chia hành trình thành bốn giai đoạn:

1. **Ứng dụng tạo yêu cầu:** xác định dữ liệu cần đọc/ghi hoặc thông điệp cần gửi.
2. **Kernel tiếp nhận và kiểm tra:** chuyển qua system call, kiểm tra tham số, quyền và trạng thái tài nguyên.
3. **Subsystem và driver thực hiện:** xử lý filesystem, giao thức mạng, hàng đợi I/O và lệnh thiết bị.
4. **Hoàn tất và trả kết quả:** kernel nhận kết quả, cập nhật trạng thái, đánh thức luồng nếu cần và trả thông tin về ứng dụng.

## 2. Từ lời gọi hàm đến system call

Trong chương trình, một thao tác thường bắt đầu bằng lời gọi hàm. Ví dụ, ứng dụng C có thể gọi `fwrite()`, `write()` hoặc `send()`. Các API này không có cùng vai trò:

- `fwrite()` là hàm thư viện chuẩn C; nó có thể định dạng hoặc ghi dữ liệu vào buffer của thư viện trước khi cần vào kernel.
- `write()` là API POSIX để yêu cầu kernel ghi byte vào file descriptor.
- `send()` là API socket để đưa byte vào đường gửi của socket.

Lời gọi hàm thông thường chuyển điều khiển trong user space theo calling convention. Khi cần dịch vụ kernel, wrapper thư viện chuẩn bị số hiệu system call và tham số theo ABI rồi thực hiện lệnh chuyển quyền phù hợp với kiến trúc CPU.

### User mode và kernel mode

Ứng dụng thông thường chạy ở **user mode**, với quyền truy cập bị giới hạn. Kernel chạy ở **kernel mode** hoặc mức đặc quyền tương ứng, có thể quản lý bảng trang, thiết bị, tiến trình và tài nguyên hệ thống. Ranh giới đặc quyền ngăn ứng dụng tùy ý đọc bộ nhớ kernel hoặc ghi trực tiếp vào thanh ghi điều khiển thiết bị.

Khi thực hiện system call, CPU chuyển điều khiển đến điểm vào kernel đã được cấu hình. Kernel kiểm tra số hiệu thao tác, tham số, file descriptor hoặc socket, quyền truy cập và vùng nhớ do ứng dụng cung cấp. Sau đó kernel thực hiện dịch vụ hoặc đưa yêu cầu vào hàng đợi để xử lý tiếp.

Mode switch không đồng nghĩa với context switch. CPU có thể vào kernel, xử lý một system call ngắn rồi quay lại đúng luồng đang chạy. Nếu thao tác phải chờ thiết bị, luồng có thể bị chặn; khi đó scheduler có thể chuyển CPU sang luồng khác.

### Kiểm tra tham số và ranh giới tin cậy

Kernel không thể mặc định dữ liệu từ ứng dụng là hợp lệ. Tùy system call, kernel có thể cần:

- Kiểm tra file descriptor hoặc socket có còn hợp lệ.
- Kiểm tra quyền đọc/ghi và trạng thái của đối tượng.
- Kiểm tra độ dài, cờ điều khiển và giá trị tham số.
- Kiểm tra địa chỉ user space có thể đọc hoặc ghi an toàn.
- Sao chép dữ liệu giữa user space và kernel space theo quy tắc an toàn.

Nếu tham số không hợp lệ hoặc thao tác không được phép, kernel trả lỗi thay vì tiếp tục truy cập tài nguyên tùy ý. Đây là một phần quan trọng của bảo vệ bộ nhớ và cách ly tiến trình.

## 3. Hành trình A: ứng dụng đọc một tệp

Giả sử ứng dụng cần đọc 4 KiB từ một tệp đã mở. Ứng dụng gọi:

```c
char buffer[4096];
ssize_t n = read(fd, buffer, sizeof buffer);
```

`fd` là file descriptor, một định danh nhỏ mà tiến trình dùng để tham chiếu đến đối tượng I/O đang mở. Khi `read()` được gọi, kernel cần xác định đối tượng tương ứng và thực hiện thao tác đọc.

### File descriptor và VFS

Mỗi tiến trình có bảng file descriptor. Một mục trong bảng trỏ đến cấu trúc kernel đại diện cho đối tượng đang mở. Với tệp thông thường, kernel dùng lớp **Virtual File System (VFS)** để cung cấp giao diện chung cho nhiều loại filesystem.

VFS điều phối đến filesystem cụ thể, chẳng hạn ext4, XFS hoặc một filesystem khác. Filesystem xác định vị trí dữ liệu theo offset của tệp, kiểm tra metadata và phối hợp với cache hoặc block layer khi cần.

File descriptor chỉ là điểm tham chiếu của tiến trình; nó không phải địa chỉ vật lý trên SSD và cũng không phải nội dung tệp.

### Page cache: có thể không cần truy cập thiết bị

Với buffered I/O thông thường, kernel thường dùng **page cache** để lưu các trang dữ liệu tệp trong RAM. Khi ứng dụng đọc:

1. Kernel tra page cache cho vùng tệp cần đọc.
2. Nếu dữ liệu đã có và hợp lệ trong cache, kernel có thể sao chép dữ liệu vào buffer của ứng dụng rồi trả về.
3. Nếu dữ liệu chưa có trong cache, filesystem yêu cầu đọc từ thiết bị lưu trữ.
4. Khi dữ liệu về, kernel đưa dữ liệu vào page cache rồi cung cấp cho ứng dụng.

Vì vậy, `read()` không phải lúc nào cũng tạo một lệnh đọc SSD. Một cache hit có thể được phục vụ hoàn toàn từ RAM. Đây là lý do hai lần đọc cùng một tệp có thể có thời gian rất khác nhau: lần đầu có thể cần I/O vật lý, lần sau có thể đọc từ cache.

### Từ filesystem đến block layer

Nếu cache miss, filesystem ánh xạ offset của tệp sang các block lưu trữ. Một tệp có thể nằm trong nhiều extent hoặc vùng vật lý khác nhau; metadata filesystem giữ thông tin để tìm các block tương ứng.

Filesystem tạo yêu cầu block I/O và gửi xuống **block layer**. Lớp này chuẩn hóa yêu cầu đọc/ghi cho thiết bị block, quản lý hàng đợi, có thể gộp hoặc sắp xếp yêu cầu và chuyển chúng đến driver thiết bị.

Block layer giúp filesystem không cần biết chi tiết thanh ghi, queue hoặc giao thức của từng loại SSD/HDD. Driver đảm nhiệm phần giao tiếp cụ thể với bộ điều khiển thiết bị.

### Driver, DMA và hoàn tất đọc

Driver chuyển yêu cầu block thành lệnh phù hợp với thiết bị. Với một SSD NVMe, driver có thể đặt lệnh vào submission queue trong bộ nhớ mà thiết bị truy cập được, rồi thông báo cho controller rằng có lệnh mới.

Thiết bị có thể dùng **Direct Memory Access (DMA)** để truyền dữ liệu giữa thiết bị và RAM mà không cần CPU tự đọc/ghi từng byte. Driver và kernel thiết lập buffer, ánh xạ DMA và quản lý quyền sở hữu vùng nhớ theo yêu cầu của nền tảng.

Khi thao tác hoàn tất, thiết bị cập nhật trạng thái trong completion queue hoặc phát tín hiệu hoàn tất. Kernel nhận biết qua interrupt, polling hoặc cơ chế kết hợp. Driver kiểm tra kết quả và báo cho block layer/filesystem rằng yêu cầu đã hoàn thành.

Với buffered read, dữ liệu có thể đã được đưa vào page cache. Kernel sau đó đánh thức luồng đang chờ nếu thao tác là blocking, rồi sao chép dữ liệu từ cache vào buffer user space. `read()` trả về số byte thực tế đã đọc hoặc mã lỗi.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant K as Kernel / VFS
    participant FS as Filesystem / Page cache
    participant BL as Block layer / Driver
    participant D as SSD
    A->>K: read(fd, buffer, 4096)
    K->>FS: tra cứu tệp và page cache
    alt Cache hit
        FS-->>K: dữ liệu đã có trong RAM
    else Cache miss
        FS->>BL: yêu cầu đọc block
        BL->>D: gửi lệnh đọc
        D-->>BL: DMA dữ liệu + completion
        BL-->>FS: hoàn tất block I/O
        FS-->>K: dữ liệu trong page cache
    end
    K-->>A: copy dữ liệu và trả số byte
```

Sơ đồ thể hiện đường đi thường gặp của buffered read. Direct I/O, memory mapping, filesystem mạng và các cơ chế đặc biệt có thể có đường xử lý khác.

## 4. Hành trình B: ứng dụng ghi một tệp

Giả sử ứng dụng muốn ghi một dòng log:

```c
const char message[] = "job completed\n";
ssize_t n = write(fd, message, sizeof message - 1);
```

Kernel kiểm tra file descriptor, quyền ghi, trạng thái tệp và buffer nguồn. Với buffered I/O, dữ liệu thường được sao chép từ user space vào page cache. Filesystem đánh dấu các trang liên quan là dirty và ghi nhận rằng dữ liệu cần được writeback xuống thiết bị.

### Vì sao `write()` có thể trả về trước khi SSD ghi xong?

`write()` thành công thường có nghĩa kernel đã chấp nhận một số byte để xử lý theo ngữ nghĩa API. Với buffered I/O, dữ liệu có thể vẫn nằm trong page cache và được ghi xuống thiết bị sau đó bởi writeback thread hoặc khi có áp lực bộ nhớ.

Điều này giúp ứng dụng không phải chờ thiết bị lưu trữ hoàn tất mỗi lần ghi nhỏ. Kernel có thể gom nhiều lần ghi, sắp xếp I/O và ghi theo các khối hiệu quả hơn. Đổi lại, thời điểm API trả về không nhất thiết là thời điểm dữ liệu đã bền vững trên thiết bị.

### Writeback và độ bền dữ liệu

Khi kernel quyết định ghi dirty pages xuống thiết bị, filesystem tạo các yêu cầu block I/O tương tự đường đọc: block layer xếp hàng, driver gửi lệnh, thiết bị thực hiện và báo hoàn tất.

Nếu ứng dụng cần bảo đảm dữ liệu đã được đẩy qua các lớp cache theo hợp đồng của hệ thống tệp và thiết bị, nó có thể cần dùng `fsync()` hoặc `fdatasync()` phù hợp. Các thao tác này yêu cầu đồng bộ dữ liệu (và trong trường hợp cần thiết, metadata) trước khi trả về thành công. Độ bền thực tế còn phụ thuộc filesystem, thiết bị, write cache, lệnh flush/FUA và khả năng bảo vệ khi mất nguồn của phần cứng.

Vì vậy cần phân biệt ba mốc:

1. **Ứng dụng ghi xong ở API:** `write()` trả về số byte được chấp nhận.
2. **Thiết bị hoàn tất I/O:** driver nhận completion cho lệnh đã gửi.
3. **Dữ liệu đạt mức bền vững yêu cầu:** các hàng đợi/cache liên quan đã được đồng bộ theo hợp đồng lưu trữ, chẳng hạn sau `fsync()` thành công với thiết bị tuân thủ lệnh flush.

Ba mốc này có thể xảy ra ở các thời điểm khác nhau.

### Ghi một phần và lỗi

`write()` có thể ghi ít byte hơn số byte ứng dụng yêu cầu. Ứng dụng cần kiểm tra giá trị trả về và tiếp tục ghi phần còn lại nếu giao thức của nó yêu cầu. System call cũng có thể thất bại do hết dung lượng, hết quota, lỗi thiết bị, file descriptor không hợp lệ hoặc tín hiệu làm gián đoạn thao tác.

Không nên bỏ qua giá trị trả về chỉ vì lời gọi hàm không phát sinh exception trong ngôn ngữ đang dùng. API cấp thấp thường biểu diễn lỗi qua giá trị trả về và `errno`.

## 5. Hành trình C: ứng dụng gửi dữ liệu qua mạng

Không phải yêu cầu nào cũng đi đến SSD. Nếu ứng dụng gửi dữ liệu đến máy khác, đường đi sẽ qua socket và network stack.

Ví dụ:

```c
const char payload[] = "hello";
ssize_t n = send(sock, payload, sizeof payload - 1, 0);
```

Kernel xác định socket từ file descriptor, kiểm tra trạng thái và đưa dữ liệu vào cơ chế gửi của socket. Với TCP, dữ liệu được đưa vào send buffer và được TCP quản lý bằng sequence number, ACK, cửa sổ nhận và congestion control.

### Từ socket đến TCP/IP

Network stack xử lý dữ liệu theo các lớp:

1. **Socket layer:** cung cấp giao diện cho tiến trình và quản lý send/receive buffer.
2. **TCP:** chia luồng byte thành các segment, gắn sequence number, quản lý retransmission và điều khiển tắc nghẽn.
3. **IP:** xác định địa chỉ đích, chọn đường đi và chuẩn bị datagram IP.
4. **Link layer:** đóng gói dữ liệu theo công nghệ liên kết, ví dụ Ethernet hoặc Wi-Fi.
5. **Queueing và driver:** xếp hàng packet, áp dụng chính sách qdisc nếu có, rồi chuyển đến driver card mạng.

Các bước cụ thể phụ thuộc giao thức, offload phần cứng, namespace mạng, firewall và cấu hình hệ thống.

### NIC, DMA và truyền packet

Driver card mạng (*Network Interface Card – NIC*) quản lý các transmit/receive queue và buffer descriptor. Kernel/driver chuẩn bị packet trong bộ nhớ và thông báo cho NIC có dữ liệu cần gửi. NIC có thể dùng DMA để đọc packet từ RAM, thực hiện một số offload như checksum hoặc segmentation nếu được hỗ trợ, rồi truyền frame lên đường truyền.

Khi NIC hoàn tất một phần công việc, nó có thể cập nhật descriptor và phát interrupt. Một số hệ thống dùng polling hoặc cơ chế như NAPI để xử lý nhiều packet hiệu quả mà không tạo một interrupt cho từng packet. Driver thu hồi buffer và cập nhật trạng thái gửi.

### `send()` trả về có nghĩa gì?

`send()` thành công thường có nghĩa một số byte đã được chấp nhận vào đường gửi của socket. Nó không chứng minh packet đã rời NIC, đến máy đích, được TCP phía bên kia xác nhận hay được ứng dụng bên kia xử lý.

Với TCP, ACK từ peer cho biết TCP stack bên kia đã nhận được một dải byte theo số thứ tự. ACK đó vẫn không chứng minh ứng dụng từ xa đã đọc hoặc xử lý dữ liệu. Nếu cần xác nhận nghiệp vụ, giao thức ứng dụng phải có response hoặc acknowledgment riêng.

## 6. Đường nhận dữ liệu mạng

Khi một frame đến NIC, đường đi thường đảo ngược:

1. NIC nhận frame và DMA dữ liệu vào buffer trong RAM theo descriptor đã được chuẩn bị.
2. NIC báo sự kiện bằng interrupt hoặc hệ thống polling nhận biết completion.
3. Driver xử lý descriptor và đưa packet vào network stack.
4. Kernel xử lý Ethernet, IP, firewall và TCP/UDP tương ứng.
5. Với TCP, dữ liệu được kiểm tra số thứ tự, sắp xếp lại nếu cần và đưa vào receive buffer của socket.
6. Nếu một tiến trình đang chờ dữ liệu, kernel đánh thức luồng đó.
7. Ứng dụng gọi `recv()` hoặc `read()` để lấy byte từ receive buffer về user space.

Nếu packet đến sai thứ tự, TCP có thể giữ dữ liệu trong bộ đệm cho đến khi phần còn thiếu đến. Nếu packet bị mất, TCP có thể yêu cầu truyền lại hoặc peer có thể truyền lại theo cơ chế phát hiện mất gói. Ứng dụng chỉ nhìn thấy luồng byte theo thứ tự, không trực tiếp xử lý từng frame Ethernet.

## 7. Scheduler: điều gì xảy ra khi yêu cầu phải chờ?

Một thao tác I/O có thể hoàn tất ngay hoặc phải chờ thiết bị. Với blocking I/O, nếu dữ liệu chưa sẵn sàng, kernel thường đưa luồng gọi vào trạng thái ngủ trên một wait queue hoặc cấu trúc đồng bộ tương ứng.

Scheduler chọn một luồng runnable khác để sử dụng CPU. CPU không cần ngồi chờ thiết bị hoàn tất trong khi không có công việc khác. Khi driver hoặc subsystem nhận được completion, kernel cập nhật trạng thái và đánh thức luồng đang chờ. Luồng trở lại hàng đợi runnable và tiếp tục khi scheduler cấp CPU.

```mermaid
stateDiagram-v2
    [*] --> Running: Luồng đang chạy
    Running --> Kernel: Gọi system call I/O
    Kernel --> Ready: I/O hoàn tất ngay
    Kernel --> Sleeping: I/O chưa sẵn sàng
    Sleeping --> Ready: Driver/subsystem báo completion
    Ready --> Running: Scheduler cấp CPU
    Running --> [*]: Luồng kết thúc
```

Một lần system call vào kernel không nhất thiết làm luồng ngủ. Ví dụ, đọc từ page cache có thể hoàn tất ngay. Ngược lại, một thao tác có dữ liệu cache nhưng vẫn phải chờ khóa hoặc tài nguyên khác cũng có thể bị trì hoãn.

### Blocking, non-blocking và asynchronous I/O

- **Blocking I/O:** luồng gọi chờ cho đến khi có kết quả hoặc thao tác có thể tiến triển.
- **Non-blocking I/O:** API trả về ngay nếu hiện chưa có dữ liệu hoặc chưa thể hoàn tất; ứng dụng kiểm tra trạng thái và chờ sự kiện phù hợp.
- **Asynchronous I/O:** ứng dụng gửi yêu cầu và nhận thông báo hoàn tất sau đó, thường qua completion queue hoặc callback.

Non-blocking không có nghĩa kernel không dùng hàng đợi; nó chỉ thay đổi cách luồng ứng dụng chờ. Asynchronous I/O có thể cho phép một luồng quản lý nhiều thao tác đang diễn ra, nhưng ứng dụng phải quản lý buffer, trạng thái yêu cầu và vòng đời dữ liệu cẩn thận.

## 8. DMA, interrupt và polling phối hợp như thế nào?

CPU có thể điều khiển thiết bị bằng cách đọc/ghi thanh ghi hoặc gửi lệnh qua queue. Nhưng sao chép dữ liệu từng byte bằng CPU sẽ tốn nhiều chu kỳ. **DMA** cho phép thiết bị truyền dữ liệu trực tiếp giữa thiết bị và vùng nhớ đã được kernel/driver chuẩn bị.

Một chu trình I/O điển hình gồm:

1. Kernel hoặc driver tạo yêu cầu và chuẩn bị buffer.
2. Driver ánh xạ buffer cho DMA và tạo descriptor/lệnh.
3. Driver thông báo cho thiết bị có yêu cầu mới.
4. Thiết bị thực hiện thao tác và truyền dữ liệu bằng DMA khi phù hợp.
5. Thiết bị cập nhật trạng thái hoàn tất.
6. CPU nhận biết completion qua interrupt hoặc polling.
7. Driver xác nhận kết quả, giải phóng/tái sử dụng tài nguyên và báo subsystem.

### Interrupt

**Interrupt** cho phép thiết bị thông báo với CPU rằng có sự kiện cần xử lý, chẳng hạn hoàn tất I/O hoặc có dữ liệu mạng. CPU tạm dừng luồng xử lý hiện tại theo cơ chế kiến trúc, chuyển đến mã xử lý interrupt và sau đó tiếp tục công việc phù hợp.

Interrupt tránh việc CPU phải liên tục hỏi thiết bị trong mọi tình huống. Tuy nhiên, nếu có quá nhiều interrupt, chi phí xử lý và chuyển ngữ cảnh có thể tăng. Vì vậy, hệ thống hiện đại thường kết hợp interrupt với batching và polling.

### Polling và NAPI

Polling là việc CPU hoặc kernel kiểm tra định kỳ xem thiết bị đã hoàn tất công việc chưa. Polling có thể giảm overhead interrupt trong tải cao, nhưng nếu kiểm tra quá thường xuyên khi không có việc, nó tiêu tốn CPU.

Linux networking dùng NAPI để chuyển linh hoạt giữa interrupt và polling: interrupt báo có công việc, sau đó kernel poll một lô packet để xử lý hiệu quả. Đây là ví dụ về việc kernel điều chỉnh cách nhận completion theo tải.

## 9. Những điểm có thể làm yêu cầu chậm

Độ trễ đầu-cuối là tổng hợp của nhiều thành phần, không chỉ thời gian CPU chạy hàm ứng dụng. Một yêu cầu có thể chậm do:

- Chờ scheduler cấp CPU.
- Chuyển qua lại giữa user mode và kernel mode.
- Chờ khóa hoặc tài nguyên dùng chung.
- Cache miss hoặc page fault.
- Filesystem tra cứu metadata hoặc thực hiện journal.
- I/O queue có nhiều yêu cầu đang chờ.
- SSD/HDD có độ trễ thiết bị cao hoặc đang garbage collection.
- Network stack phải retransmit do mất packet hoặc congestion.
- NIC, switch, router hoặc đường truyền gây queueing.
- Server từ xa quá tải hoặc ứng dụng bên kia xử lý chậm.

Một system call nhanh không bảo đảm yêu cầu đầu-cuối nhanh. Ngược lại, một API mất nhiều thời gian có thể chủ yếu đang chờ I/O chứ không tiêu thụ nhiều CPU.

### Throughput và latency

**Latency** đo thời gian một yêu cầu hoàn tất theo ranh giới đã chọn. **Throughput** đo số lượng yêu cầu hoặc lượng dữ liệu hoàn tất trong một đơn vị thời gian. Khi tải tăng, hàng đợi có thể dài hơn; throughput có thể tăng đến ngưỡng bão hòa trong khi latency tăng nhanh.

Nếu chỉ nhìn CPU utilization, có thể bỏ sót bottleneck ở thiết bị hoặc mạng. Nếu chỉ nhìn latency ứng dụng, khó biết yêu cầu đang chờ ở lớp nào. Cần kết hợp thời gian, hàng đợi, bộ đếm I/O và trace theo từng chặng.

## 10. Bảo vệ và cách ly trong suốt hành trình

Hệ điều hành áp dụng nhiều cơ chế để một yêu cầu không vượt quyền của tiến trình:

- **Virtual memory:** giới hạn vùng nhớ mà tiến trình có thể truy cập; kernel kiểm tra vùng user buffer khi sao chép dữ liệu.
- **File permissions và credentials:** xác định tiến trình có quyền đọc/ghi tệp hay không.
- **File descriptor và socket ownership:** ràng buộc thao tác với đối tượng mà tiến trình được cấp.
- **Namespaces:** cô lập góc nhìn về PID, mount, network, user và một số tài nguyên khác.
- **cgroups:** kế toán và giới hạn mức sử dụng CPU, bộ nhớ và I/O theo nhóm tiến trình.
- **Capabilities và seccomp:** giới hạn các quyền đặc biệt và system call mà tiến trình có thể dùng.

Các cơ chế này phối hợp với nhau. Namespace không thay thế cgroup; cgroup không tự cung cấp đầy đủ bảo vệ bộ nhớ; system call là ranh giới dịch vụ nhưng kernel vẫn phải kiểm tra từng thao tác.

## 11. Lỗi và backpressure ở từng lớp

Yêu cầu có thể thất bại ở nhiều vị trí:

| Lớp | Ví dụ lỗi hoặc giới hạn | Kết quả ứng dụng có thể thấy |
|---|---|---|
| API/system call | File descriptor sai, tham số không hợp lệ, thiếu quyền | `EBADF`, `EINVAL`, `EACCES` hoặc lỗi tương ứng |
| Filesystem | Tệp không tồn tại, hết dung lượng, quota | `ENOENT`, `ENOSPC`, `EDQUOT` hoặc lỗi khác |
| Bộ nhớ | Không cấp phát được trang hoặc buffer | Lỗi cấp phát, OOM hoặc thao tác bị từ chối |
| Block device | Thiết bị lỗi, timeout hoặc mất kết nối | Lỗi I/O được trả về hoặc ghi log |
| Socket/network | Buffer đầy, kết nối đóng, timeout hoặc reset | `EAGAIN`, `EPIPE`, `ECONNRESET` và các lỗi tương ứng |
| Thiết bị/driver | Lỗi phần cứng hoặc firmware | Completion báo lỗi, reset thiết bị hoặc mất chức năng |

**Backpressure** xuất hiện khi lớp phía dưới không thể nhận thêm công việc với tốc độ lớp phía trên tạo ra. Ví dụ, socket send buffer đầy có thể khiến `send()` blocking chờ hoặc non-blocking trả `EAGAIN`; hàng đợi block I/O dài làm yêu cầu lưu trữ chờ lâu; thiết bị quá tải có thể giảm throughput.

Ứng dụng cần xử lý backpressure thay vì tạo thêm công việc vô hạn. Các cách phổ biến gồm giới hạn queue, giảm tốc độ gửi, retry có backoff, timeout và hủy yêu cầu không còn cần thiết.

## 12. Đo và quan sát hành trình của một yêu cầu

Để tìm bottleneck, cần quan sát nhiều lớp và dùng công cụ phù hợp.

| Câu hỏi | Công cụ hoặc dữ liệu gợi ý |
|---|---|
| Ứng dụng gọi system call nào và mất bao lâu? | `strace -T`, log ứng dụng, tracing |
| CPU có đang bận hoặc luồng bị chuyển nhiều không? | `top`, `pidstat`, `perf`, context-switch counters |
| Bộ nhớ và page fault có bất thường không? | `vmstat`, `/proc`, `perf stat` |
| Thiết bị lưu trữ có queue dài hoặc latency cao không? | `iostat -xz`, metric NVMe/SMART, tracing block I/O |
| Socket có đang chờ hoặc retransmit không? | `ss -ti`, `nstat`, `tcpdump` |
| Card mạng có drop hoặc lỗi không? | `ip -s link`, `ethtool -S`, packet capture |
| Yêu cầu đi qua nhiều dịch vụ mất thời gian ở đâu? | Distributed tracing và span theo từng chặng |

Ví dụ dùng `strace` để quan sát thời gian system call:

```bash
strace -tt -T -e trace=read,write,fsync,sendto,recvfrom ./program
```

`strace` cho biết system call và thời gian thực thi được quan sát ở ranh giới syscall. Nếu `write()` trả về nhanh nhưng dữ liệu được đồng bộ muộn, cần theo dõi thêm writeback và block I/O. Nếu `send()` nhanh nhưng ứng dụng nhận response chậm, cần tách thời gian network, server và xử lý tầng ứng dụng.

Các công cụ tracing có overhead và cách tính thời gian khác nhau. Hãy đo nhiều lần trong workload đại diện, đối chiếu số liệu từ nhiều lớp và tránh kết luận chỉ từ một bộ đếm.

## 13. Một yêu cầu ghi tệp: lần theo từng mốc

Giả sử ứng dụng ghi một bản ghi vào tệp log và cần bảo đảm dữ liệu đã được đồng bộ trước khi báo thành công cho người dùng. Hành trình có thể được tóm tắt như sau:

1. Ứng dụng định dạng bản ghi trong buffer user space.
2. Ứng dụng gọi `write(fd, buffer, length)`.
3. CPU chuyển vào kernel; kernel kiểm tra file descriptor, quyền và buffer.
4. VFS chuyển yêu cầu đến filesystem.
5. Filesystem cập nhật page cache và đánh dấu trang dirty.
6. `write()` có thể trả về khi kernel đã chấp nhận dữ liệu.
7. Khi writeback chạy, filesystem ánh xạ dữ liệu sang block và gửi yêu cầu qua block layer.
8. Driver xếp lệnh vào queue của thiết bị; thiết bị dùng DMA khi phù hợp để truyền dữ liệu.
9. SSD hoàn tất lệnh và báo completion; kernel cập nhật trạng thái I/O.
10. Ứng dụng gọi `fsync()` nếu cần yêu cầu đồng bộ dữ liệu theo hợp đồng của hệ thống.
11. Kernel chờ các thao tác cần thiết hoàn tất và trả kết quả cho ứng dụng.
12. Ứng dụng chỉ báo thành công ở mức yêu cầu đã định nghĩa sau khi các bước xác nhận cần thiết đạt yêu cầu.

Nếu ứng dụng chỉ cần ghi log theo kiểu best-effort, có thể không cần đồng bộ sau mỗi bản ghi. Nếu đó là giao dịch quan trọng, thời điểm xác nhận và chiến lược flush phải được thiết kế rõ ràng. Độ bền luôn là một thuộc tính của toàn bộ đường lưu trữ, bao gồm filesystem, kernel, controller, thiết bị và nguồn điện.

## 14. Một yêu cầu gửi TCP: lần theo từng mốc

Giả sử ứng dụng gửi một thông điệp đến dịch vụ từ xa qua TCP:

1. Ứng dụng gọi `send()` với socket đã kết nối.
2. Kernel kiểm tra socket và đưa byte vào send buffer.
3. TCP quản lý sequence number, cửa sổ nhận, congestion control và tạo segment.
4. IP chọn đường và chuẩn bị packet.
5. Kernel/driver xếp packet vào hàng đợi gửi.
6. NIC đọc dữ liệu từ RAM qua DMA và truyền frame.
7. NIC báo hoàn tất phần việc gửi; driver thu hồi descriptor/buffer.
8. Peer nhận frame; NIC phía nhận DMA dữ liệu vào RAM.
9. Kernel peer xử lý IP/TCP, sắp xếp byte và gửi ACK khi thích hợp.
10. Ứng dụng peer được đánh thức và gọi `recv()` để đọc byte.
11. Ứng dụng peer xử lý thông điệp và có thể gửi response ở tầng ứng dụng.

Các mốc xác nhận khác nhau:

- `send()` thành công: local socket đã nhận một số byte để gửi.
- NIC completion: card mạng đã xử lý descriptor gửi theo cơ chế thiết bị.
- TCP ACK: TCP peer xác nhận đã nhận một dải byte.
- Application response: ứng dụng từ xa đã xử lý và phản hồi theo giao thức nghiệp vụ.

Nếu cần bảo đảm giao dịch đã được xử lý, ứng dụng phải chờ acknowledgment ở tầng ứng dụng, không thể chỉ dựa vào kết quả `send()` hoặc TCP ACK.

## 15. Những nhầm lẫn thường gặp

**Cho rằng mọi lời gọi API đều là system call.** Một số hàm thư viện xử lý hoàn toàn trong user space hoặc gom nhiều thao tác trước khi vào kernel.

**Cho rằng mọi system call đều truy cập thiết bị.** Nhiều thao tác được phục vụ từ cache hoặc dữ liệu kernel đã có trong RAM.

**Cho rằng vào kernel mode luôn làm scheduler chuyển sang tiến trình khác.** Mode switch có thể quay lại cùng luồng; context switch chỉ xảy ra khi CPU chuyển sang luồng khác.

**Cho rằng `read()` luôn đọc từ SSD.** Page cache có thể đáp ứng yêu cầu mà không phát sinh block I/O.

**Cho rằng `write()` trả về nghĩa là dữ liệu đã bền vững.** Với buffered I/O, dữ liệu có thể còn nằm trong page cache và chờ writeback; cần cơ chế đồng bộ phù hợp khi yêu cầu durability.

**Cho rằng DMA loại bỏ mọi công việc của CPU.** CPU và driver vẫn chuẩn bị buffer, mapping, descriptor, lệnh, xử lý completion và lỗi.

**Cho rằng interrupt luôn được dùng cho mọi completion.** Một số đường xử lý dùng polling hoặc kết hợp interrupt với polling/batching.

**Cho rằng `send()` thành công nghĩa là máy đích đã nhận hoặc xử lý dữ liệu.** Nó thường chỉ báo byte đã được chấp nhận vào đường gửi cục bộ.

**Cho rằng TCP ACK là xác nhận nghiệp vụ.** TCP ACK xác nhận byte ở tầng vận chuyển; ứng dụng cần giao thức phản hồi riêng nếu muốn biết thao tác từ xa đã hoàn tất.

## 16. Quy trình phân tích một yêu cầu đầu-cuối

Khi một thao tác chậm hoặc thất bại, hãy lần theo các bước:

1. **Xác định yêu cầu:** ứng dụng muốn đọc tệp, ghi tệp, gửi mạng hay thực hiện loại I/O nào?
2. **Xác định API và ranh giới đo:** lời gọi nào được dùng, thời gian bắt đầu/kết thúc ở đâu?
3. **Quan sát system call:** kiểm tra tham số, giá trị trả về, lỗi và thời gian chờ.
4. **Xác định subsystem:** VFS/filesystem, socket/network stack, memory manager hay thiết bị khác.
5. **Kiểm tra cache:** dữ liệu được phục vụ từ RAM hay phải truy cập thiết bị?
6. **Kiểm tra hàng đợi và scheduler:** luồng có bị block, throttling hoặc chờ tài nguyên không?
7. **Theo dõi driver và thiết bị:** có lệnh I/O, DMA, completion, timeout hoặc lỗi phần cứng không?
8. **Xác định mốc hoàn tất:** API đã trả về, thiết bị đã hoàn tất, peer đã ACK hay ứng dụng đã xử lý?
9. **Đối chiếu các chỉ số:** latency, throughput, queue depth, CPU, memory, I/O và network counters.
10. **Thay đổi có kiểm soát:** xử lý bottleneck đã xác định rồi đo lại cùng workload.

Phân tích theo lớp giúp tránh tối ưu nhầm chỗ. Nếu `read()` chậm do major page fault, tăng CPU có thể không giải quyết được vấn đề. Nếu `send()` bị chặn vì socket buffer đầy, tăng tốc độ tạo dữ liệu ở ứng dụng có thể làm queue và latency xấu hơn.

## Ghi nhớ

Một yêu cầu đi từ ứng dụng qua API và system call vào kernel, được subsystem phù hợp xử lý rồi có thể đi qua driver đến thiết bị. Với tệp, đường đi thường liên quan đến VFS, filesystem, page cache, block layer và SSD/HDD. Với mạng, đường đi qua socket, TCP/IP, hàng đợi và NIC. Driver dùng DMA khi phù hợp; interrupt hoặc polling giúp kernel nhận biết completion. Nếu I/O chưa hoàn tất, luồng có thể ngủ và được scheduler chạy lại sau khi kernel đánh thức. Cần phân biệt thời điểm API chấp nhận dữ liệu, thiết bị hoàn tất, dữ liệu đạt độ bền yêu cầu, TCP peer ACK và ứng dụng từ xa xử lý xong. Theo dõi từng lớp bằng tracing và metric giúp xác định đúng nguyên nhân của latency, throughput thấp hoặc lỗi I/O.
