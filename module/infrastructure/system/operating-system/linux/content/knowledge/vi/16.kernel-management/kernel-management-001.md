# Vai trò của kernel, system call và giao tiếp với phần cứng

Khi một ứng dụng đọc file, gửi dữ liệu qua mạng hoặc chờ bàn phím, nó cần dùng những tài nguyên đang được nhiều chương trình chia sẻ. Linux kernel cung cấp cơ chế để những yêu cầu đó được kiểm tra, điều phối và thực hiện qua các hệ con cùng driver thích hợp.

Kernel không phải toàn bộ Ubuntu. Shell, trình quản lý gói, trình duyệt, desktop và phần lớn dịch vụ hệ thống chạy ở user space. Chúng dựa vào những giao diện mà kernel cung cấp để làm việc.

Bài học xây dựng mô hình đủ chính xác để quản trị và chẩn đoán một máy Ubuntu: thành phần nào chịu trách nhiệm, yêu cầu đi qua ranh giới nào và bằng chứng nào giúp tìm đúng lớp lỗi.

Các tên lab-reader, lab-server, PID và đoạn trace trong bài là ví dụ giả định. Phần thực hành chỉ quan sát; không thay kernel, nạp/gỡ module, sửa sysctl hoặc truy cập trực tiếp thiết bị.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt Linux kernel với bản phân phối Ubuntu và các thành phần user space.
- Giải thích vai trò kernel trong CPU, bộ nhớ, filesystem, mạng và thiết bị.
- Phân biệt user mode/kernel mode với tài khoản thường/root.
- Mô tả một system call qua thư viện, giao diện ABI và bước xử lý của kernel.
- Đọc kết quả syscall mà không nhầm số byte, EOF và mã lỗi.
- Phân biệt syscall, ngắt phần cứng, exception và chuyển ngữ cảnh lập lịch.
- Theo đường đi của một yêu cầu I/O qua cache, hệ con kernel, driver và thiết bị.
- Dùng một số truy vấn chỉ đọc và strace khi có sẵn để kiểm tra mô hình.
- Giới hạn kết luận khi chưa có đủ bằng chứng về lỗi phần cứng hoặc kernel.

## 1. Kernel nằm ở đâu trong hệ thống Linux?

Mô hình khái quát:

```text
Ứng dụng, shell, dịch vụ, desktop, runtime và thư viện
                        USER SPACE
                             |
          System calls và các giao diện kernel cung cấp
                             |
                 KERNEL VÀ CÁC HỆ CON
      CPU scheduling | bộ nhớ | VFS | mạng | driver | bảo vệ
                             |
             CPU, RAM, controller và thiết bị
```

Sơ đồ thể hiện vai trò, không có nghĩa mọi dữ liệu đều phải qua một chuỗi sao chép cố định hoặc kernel là một process trung tâm lần lượt nhận từng yêu cầu.

Trên máy nhiều CPU, nhiều đoạn mã kernel có thể thực thi đồng thời. Một số công việc chạy trong ngữ cảnh thread gọi syscall, một số được thực hiện qua xử lý sự kiện hoặc các thread của kernel.

### Linux kernel và Ubuntu khác phạm vi

Linux kernel là phần nhân. Ubuntu bổ sung cách đóng gói, công cụ quản trị, thư viện, dịch vụ, cấu hình, kho phần mềm và chính sách hỗ trợ.

Hai máy Ubuntu có thể dùng kernel build/flavor khác nhau. Cùng kernel release cũng không làm toàn bộ user space, driver đang dùng hoặc cấu hình hai máy giống nhau.

Đừng dùng kết quả `uname -r` làm phiên bản Ubuntu. Muốn biết series Ubuntu, đọc thông tin bản phân phối như /etc/os-release; muốn biết kernel đang hoạt động, đọc thông tin kernel.

### Systemd không phải kernel

Systemd trên nhiều máy Ubuntu là service manager ở user space. Nó có thể yêu cầu kernel tạo process, quản lý tài nguyên hoặc dùng các cơ chế khác, nhưng nó không trở thành kernel vì giữ PID 1.

Shell cũng ở user space. Khi gõ một lệnh, việc shell phân tích cú pháp khác với việc kernel thực hiện system call.

APT và Snap thay đổi/cài đặt phần mềm theo cơ chế quản lý riêng. Một package kernel được cài trên disk chưa tự chứng minh máy đã chuyển sang chạy kernel đó.

### Kernel tạo nền tảng dùng chung

Vai trò quản trị tài nguyên của kernel giúp:

- Nhiều chương trình chia sẻ CPU và bộ nhớ.
- Những thiết bị khác nhau được tiếp cận qua giao diện phù hợp.
- Hệ thống thực thi giới hạn và kiểm tra quyền.
- Lỗi của một ứng dụng thường được khoanh trong phạm vi process thay vì cho phép nó tùy ý sửa bộ nhớ chương trình khác.
- Dịch vụ truy cập dữ liệu/mạng qua cơ chế mà kernel kiểm soát.

Những đặc tính nền tảng của Linux được giới thiệu trong [Linux kernel documentation — What is Linux?](https://docs.kernel.org/admin-guide/README.html#what-is-linux).

“Có kernel bảo vệ” không có nghĩa hệ thống không thể bị lỗi. Bug kernel/driver, quyền quản trị không phù hợp hoặc ứng dụng làm hỏng dữ liệu trong phạm vi được phép vẫn có thể gây hậu quả.

## 2. Những trách nhiệm chính của kernel

| Tài nguyên hoặc cơ chế | Kernel thực hiện gì? | User space vẫn chịu trách nhiệm gì? |
|---|---|---|
| CPU | Chọn thread có thể chạy và điều phối thực thi | Thiết kế thuật toán, số worker, mục tiêu phản hồi |
| Bộ nhớ | Không gian địa chỉ, ánh xạ, bảo vệ trang, quản lý trang vật lý | Quản lý vòng đời đối tượng và nội dung dữ liệu ứng dụng |
| File và filesystem | Giao diện file, kiểm tra truy cập, filesystem/cache/I/O | Cấu trúc tài liệu, transaction và quy tắc nghiệp vụ |
| Mạng | Socket, giao thức và đường xử lý gói qua driver | Giao thức ứng dụng, ý nghĩa request và xác thực của ứng dụng |
| Thiết bị | Phát hiện, gắn driver, điều phối truy cập phù hợp | Chính sách sử dụng thiết bị, giao diện người dùng |
| Cô lập và giới hạn | Quyền, capabilities, namespace, cgroup, cơ chế bảo vệ | Cấu hình đúng và vận hành trong phạm vi được phép |
| Sự kiện | Ngắt, exception, tín hiệu và cơ chế đánh thức | Xử lý tình huống ứng dụng được thông báo |

Không coi bảng là sự chia cắt tuyệt đối. Nhiều hệ thống gồm phần kernel và phần user space phối hợp, chẳng hạn đồ họa, mạng và quản lý năng lượng.

### CPU: lập lịch thread có thể chạy

Scheduler chọn thread runnable để thực thi trên CPU theo các chính sách và ràng buộc tương ứng. Chương trình chờ I/O không nhất thiết giữ CPU trong suốt thời gian chờ.

“Có nhiều process” không có nghĩa mọi process cùng chạy đúng một thời điểm trên một core. Trên nhiều core, một số thread có thể chạy song song; số khác chờ được lập lịch hoặc chờ tài nguyên.

Không cần thuộc tên thuật toán scheduler của mọi phiên bản để hiểu vai trò này. Những chi tiết có thể đổi theo kernel; điểm cần giữ là kernel quản lý cơ hội chạy của thread. [sched(7)](https://man7.org/linux/man-pages/man7/sched.7.html)

### Bộ nhớ: địa chỉ ứng dụng không phải địa chỉ RAM trực tiếp

Một process thường làm việc với địa chỉ ảo. Kernel phối hợp với cơ chế phần cứng như MMU/page table để ánh xạ và kiểm soát truy cập.

Hai process có thể cùng hiển thị một giá trị con trỏ nhưng trỏ tới các trang vật lý khác nhau. Ngược lại, vùng shared memory có thể được cố ý ánh xạ cho nhiều process.

Kernel không tự sửa lỗi logic như app dùng nhầm một con trỏ còn hợp lệ hoặc ghi sai nội dung trong vùng của chính nó. Bộ nhớ được cô lập không thay thế tính đúng của chương trình.

### File: tên đường dẫn là giao diện cấp cao

Ứng dụng có thể mở một đường dẫn mà không tự tính sector đĩa. Kernel dùng filesystem và các lớp liên quan để chuyển yêu cầu đó thành công việc thích hợp.

Một file có thể nằm trên ổ cục bộ, filesystem mạng, vùng bộ nhớ hoặc pseudo-filesystem. Không phải đường dẫn nào cũng tương ứng dữ liệu được đọc từ SSD.

### Mạng: ứng dụng dùng socket, driver điều khiển thiết bị mạng

Ứng dụng thường làm việc với socket và địa chỉ/giao thức. Kernel xử lý nhiều phần của mạng như định tuyến, TCP/IP và kết nối tới driver của interface.

Một lỗi timeout ở API không tự chứng minh card mạng hỏng: còn có DNS, route, firewall, peer và logic ứng dụng. Chẩn đoán cần theo lớp.

### Chính sách và cơ chế phối hợp

Kernel cung cấp cơ chế giới hạn CPU; một service manager hoặc quản trị viên có thể quyết định service nào được giới hạn bao nhiêu.

Kernel cung cấp cơ chế mạng; công cụ user space có thể đặt địa chỉ và route.

Nói “kernel quản lý tài nguyên” không có nghĩa mọi quyết định vận hành được hard-code bên trong kernel hoặc mọi lỗi cấu hình phải sửa bằng kernel mới.

## 3. User mode, kernel mode và quyền root

Có hai trục phải tách:

| Trục | Đang phân biệt điều gì? |
|---|---|
| Chế độ thực thi CPU | User mode hay chế độ đặc quyền cho mã kernel |
| Danh tính/quyền của process | UID, GID, capabilities, policy và môi trường liên quan |

Một ứng dụng root vẫn thường chạy mã ứng dụng ở user mode. Khi nó gọi syscall, kernel thực hiện phần xử lý trong chế độ tương ứng và kiểm tra quyền theo credentials/policy.

Một user thường cũng thực hiện syscall liên tục để đọc file, ghi terminal, mở kết nối được phép. Không cần root chỉ để “được đi vào kernel”.

### Chuyển vào kernel không trao quyền điều khiển mã kernel

Ứng dụng không được gửi tùy ý một đoạn code rồi yêu cầu kernel chạy với đặc quyền. Nó gọi một giao diện đã định nghĩa với các tham số.

Kernel phải kiểm tra định danh thao tác, file descriptor, vùng nhớ user, quyền truy cập và trạng thái tài nguyên liên quan.

Ví dụ read yêu cầu một buffer ở user space. Nếu địa chỉ không hợp lệ cho yêu cầu, kernel phải xử lý lỗi theo giao diện, không coi mọi địa chỉ ứng dụng đưa vào là bộ nhớ tin cậy.

### Root cũng bị ràng buộc bởi ngữ cảnh

UID 0 có quyền rộng trong môi trường tương ứng, nhưng capabilities, namespaces, seccomp, chính sách bảo mật và trạng thái tài nguyên có thể tiếp tục giới hạn hành động.

Root trong container không tự đồng nghĩa quyền quản trị tuyệt đối trên host. Filesystem read-only cũng không trở thành writable chỉ vì thêm sudo.

Không dùng “kernel đã từ chối” như lý do bỏ mọi policy. Trước hết xác định yêu cầu gì bị từ chối, trong ngữ cảnh nào và vì sao.

### Đặc quyền không loại bỏ lỗi lập trình

Một chương trình root viết nhầm file trong phạm vi được phép vẫn có thể gây hỏng dữ liệu. Kernel không biết mọi ý định nghiệp vụ để phân biệt nội dung đúng/sai.

Một driver lỗi trong kernel có thể gây ảnh hưởng rộng vì chạy trong miền đặc quyền. Điều đó là lý do cần quản lý driver/kernel cẩn thận, không phải lời giải thích sẵn có cho mọi lần app crash.

## 4. System call: giao diện yêu cầu dịch vụ từ kernel

System call là giao diện nền tảng giữa ứng dụng và Linux kernel. Trong chương trình thông thường, lời gọi đi qua runtime hoặc wrapper của thư viện thay vì lập trình viên tự viết lệnh máy chuyển chế độ. [syscalls(2)](https://man7.org/linux/man-pages/man2/syscalls.2.html)

Một số nhóm ví dụ:

| Mục đích | Giao diện thường gặp |
|---|---|
| Mở/đọc/ghi tài nguyên | openat, read, write, close |
| Tạo và thay chương trình thực thi | clone/fork, execve |
| Ánh xạ bộ nhớ | mmap, munmap |
| Giao tiếp mạng | socket, connect, send/recv và các biến thể |
| Chờ sự kiện | poll, epoll_wait và các biến thể |
| Đọc thông tin | uname và những giao diện liên quan |
| Điều khiển đặc thù | ioctl với request được định nghĩa cho đối tượng |

Danh sách giúp nhận diện, không phải yêu cầu ghi nhớ syscall number. Khả năng có syscall và cách truyền tham số phụ thuộc kiến trúc/ABI cùng phiên bản hỗ trợ.

### API thư viện khác giao diện syscall

Một hàm trong mã nguồn có thể:

- Không cần vào kernel ở lần gọi ấy.
- Gọi một syscall.
- Gọi nhiều syscall.
- Dùng syscall có tên khác API mà lập trình viên gọi.
- Dùng đường tối ưu thay cho việc chuyển chế độ thông thường.

Ví dụ fopen/fread của thư viện C còn quản lý đối tượng FILE và bộ đệm; chúng không phải tên đồng nghĩa tuyệt đối với open/read.

Printf có thể chỉ thêm dữ liệu vào buffer của thư viện trong một lần gọi, rồi write thật ở thời điểm flush. Một thao tác cấp ứng dụng không ánh xạ bắt buộc một-một với syscall.

### Một yêu cầu có vòng đời

Mô hình một syscall đọc:

```text
1. App/runtime xác định fd, buffer và số byte muốn đọc
2. Wrapper chuẩn bị tham số theo ABI
3. CPU đi qua điểm vào kernel được kiến trúc quy định
4. Kernel kiểm tra và thực hiện yêu cầu qua hệ con phù hợp
5. Nếu phải chờ, thread có thể ngủ; scheduler cho việc khác chạy
6. Khi có kết quả, kernel hoàn tất đường trả về
7. Wrapper/app xử lý kết quả hoặc lỗi
```

Mô hình lược bỏ nhiều chi tiết nhưng giữ điểm quan trọng: kiểm tra và chờ là một phần của cơ chế, không phải kernel hứa mọi yêu cầu hoàn tất ngay.

Kernel không cần chờ app “nhường quyền tự nguyện” mới có thể điều phối CPU. Nó còn nhận các sự kiện và dùng cơ chế lập lịch phù hợp.

### ABI: quy ước để hai phía hiểu nhau

ABI ở đây gồm quy ước như số định danh syscall, thanh ghi/tham số, cấu trúc dữ liệu và cách trả kết quả cho một kiến trúc.

Số syscall của x86-64 không được mặc định giống arm64. Một đoạn mã trực tiếp dùng số sai không trở thành yêu cầu đúng chỉ vì tên hàm trong ý tưởng giống nhau.

Thư viện giúp ứng dụng tránh nhiều chi tiết này. Khi cần hệ thống quản trị thông thường, dùng API/công cụ được hỗ trợ thay vì hard-code số syscall. [syscall(2)](https://man7.org/linux/man-pages/man2/syscall.2.html)

### Gọi vào kernel khác gọi một process server

Một syscall không đồng nghĩa gửi request cho một daemon tên kernel rồi đợi nó trả lời qua socket.

Trong trường hợp thông thường, thread hiện tại chuyển sang thực hiện đường mã kernel cho yêu cầu đó. Tùy công việc, nó có thể bị chặn hoặc phần việc được giao cho cơ chế bất đồng bộ.

Đây là mô hình khác với app gọi một dịch vụ user space qua IPC, dù một thao tác cấp cao có thể kết hợp cả hai.

## 5. Đọc kết quả syscall đúng hợp đồng

Không có một ý nghĩa chung “0 luôn thành công, khác 0 luôn lỗi” cho mọi syscall.

Ví dụ các giao diện wrapper thường dùng:

| Giao diện | Kết quả thành công tiêu biểu |
|---|---|
| open/openat | File descriptor không âm |
| read/write | Số byte đã xử lý |
| close | 0 |
| mmap | Địa chỉ mapping, với giá trị lỗi chuyên biệt |
| execve | Không trở lại chương trình cũ nếu thành công |

Với nhiều wrapper C, lỗi được biểu diễn bằng -1 và errno, nhưng phải đọc tài liệu đúng giao diện. Không áp phép kiểm tra của read cho mmap hoặc giả định mọi hàm hệ thống cùng quy tắc.

### File descriptor là tham chiếu trong bảng của process

Giả sử openat trả 3. Giá trị ấy không phải số sector, địa chỉ bộ nhớ, hay mã định danh toàn cục của file trên cả hệ thống.

Một process khác cũng có fd 3 nhưng có thể chỉ một tài nguyên khác. Sau khi fd được đóng, số ấy có thể được dùng lại.

File descriptor còn có thể tham chiếu socket, pipe, terminal hoặc thiết bị. Đừng coi mọi read/write trên fd là đọc/ghi file SSD.

Cơ chế fd và open file description được trình bày trong [open(2)](https://man7.org/linux/man-pages/man2/open.2.html).

### Read: số byte thực tế có thể ít hơn yêu cầu

Trong ví dụ file thường ở chế độ đọc:

```text
read(3, buffer, 4096) = 1200
```

Yêu cầu tối đa 4096 byte đã nhận được 1200 byte. Đó không tự là lỗi.

Với yêu cầu đọc có count dương trên file thường, kết quả 0 ở cuối file thể hiện EOF. Kết quả -1 cùng mã lỗi cần được đọc riêng.

Những giá trị thực tế và trường hợp short read được định nghĩa trong [read(2)](https://man7.org/linux/man-pages/man2/read.2.html).

Nếu đang xử lý socket/pipe/nonblocking, phải hiểu ngữ nghĩa cụ thể. EAGAIN có thể nói hiện chưa có dữ liệu sẵn sàng, không phải thiết bị vật lý đã hỏng.

### Write: được chấp nhận chưa bằng toàn bộ yêu cầu hay độ bền

Write có thể trả số byte nhỏ hơn count. Ứng dụng cần xử lý phần chưa ghi và các điều kiện lỗi theo giao diện.

Với file thường dùng buffered I/O, write trả về thành công có thể chỉ mới phản ánh dữ liệu được chấp nhận vào đường ghi/cache, chưa đủ để kết luận đã bền trên thiết bị sau mất điện.

Các điều kiện đồng bộ như fsync/fdatasync và quy trình filesystem/ứng dụng liên quan tồn tại để đáp ứng yêu cầu độ bền; chúng cũng phải được kiểm tra lỗi. Tạo/đổi tên file còn có yêu cầu metadata thư mục tùy quy trình. [write(2)](https://man7.org/linux/man-pages/man2/write.2.html), [fsync(2)](https://man7.org/linux/man-pages/man2/fsync.2.html)

Không thử tắt nguồn máy để chứng minh điều này trong bài thực hành.

### Errno là dữ kiện cần nối với thao tác và ngữ cảnh

| Ví dụ lỗi | Điều có thể suy ban đầu | Điều chưa được suy |
|---|---|---|
| ENOENT khi mở đường dẫn | Một thành phần đường dẫn/đối tượng cần thiết không tìm được trong ngữ cảnh ấy | Ổ đĩa hỏng |
| EACCES | Yêu cầu bị từ chối theo kiểm tra truy cập liên quan | Chỉ cần thêm sudo là đủ trong mọi môi trường |
| EBADF | Descriptor không hợp lệ cho yêu cầu | Driver thiết bị lỗi |
| EFAULT | Buffer/địa chỉ user không phù hợp với yêu cầu | Thanh RAM chắc chắn hỏng |
| ENOSPC | Tài nguyên lưu trữ liên quan không còn đủ theo thao tác | Xóa một file bất kỳ sẽ giải quyết đúng |
| EIO | Có lỗi I/O theo đối tượng và đường xử lý | Đã xác định chính xác thiết bị cần thay |

Thông báo cấp ứng dụng có thể rút gọn hoặc đổi cách trình bày lỗi. Để chẩn đoán, cần thao tác, đối tượng, mã lỗi, thời điểm và điều kiện môi trường.

Đọc errno khi giao diện đã báo lỗi; không coi giá trị errno còn sót sau một lời gọi thành công là lỗi mới.

## 6. Chuyển chế độ khác chuyển ngữ cảnh lập lịch

Hai chuyển đổi thường bị gộp nhầm:

```text
User mode → kernel mode:
  Đổi miền thực thi để thực hiện công việc kernel.

Thread A → thread B trên CPU:
  Scheduler chuyển ngữ cảnh thực thi giữa các thread.
```

Một syscall có thể vào/ra kernel mà vẫn trở về chính thread ấy, không bắt buộc chạy một process khác ở giữa.

Nếu thread phải chờ dữ liệu, nó có thể ngủ và scheduler chuyển CPU cho thread khác. Sau này được đánh thức, nó cần có cơ hội được lập lịch để tiếp tục.

### Blocking không phải luôn busy-wait

Một read trên pipe chưa có dữ liệu có thể làm thread chờ. Điều đó khác với một vòng lặp user space liên tục kiểm tra mà không nghỉ.

Thread đang chờ I/O có thể dùng rất ít CPU nhưng vẫn chưa hoàn tất công việc. CPU thấp không tự chứng minh chương trình treo hoặc đã nhàn.

Ngược lại, CPU cao có thể đến từ tính toán hoàn toàn ở user space, không phải chỉ vì kernel đang xử lý thiết bị.

### Đi vào kernel không chỉ do syscall

| Sự kiện | Nguồn khởi đầu | Ví dụ |
|---|---|---|
| System call | Thread yêu cầu dịch vụ | read, socket, mmap |
| Ngắt phần cứng | Thiết bị/bộ định thời hoặc nguồn ngắt tương ứng | Thông báo sự kiện I/O |
| Exception đồng bộ | Liên quan lệnh đang thực thi | Page fault, truy cập không hợp lệ |
| Công việc kernel được lập lịch | Cơ chế nội bộ của kernel | Thread xử lý công việc nền |

Một interrupt xảy ra không có nghĩa app vừa gọi một syscall. Một page fault cũng không tự là lỗi ổ đĩa hoặc RAM.

### Page fault có thể là hoạt động bình thường

Một trang hợp lệ trong không gian địa chỉ có thể chưa có mapping/trang vật lý sẵn cho lần truy cập hiện tại. Kernel xử lý fault để chuẩn bị trang phù hợp rồi cho tiếp tục.

Nếu truy cập không hợp lệ theo mapping/quyền, kết quả có thể là tín hiệu lỗi như SIGSEGV.

Phân biệt hai tình huống trước khi kết luận. Quản lý bộ nhớ ảo và demand paging được giải thích trong [Linux — Memory management concepts](https://docs.kernel.org/admin-guide/mm/concepts.html).

Không coi mọi fault counter tăng là bằng chứng phần cứng hỏng, cũng không coi mọi SIGSEGV là kernel panic.

## 7. Không phải mọi việc của ứng dụng cần một syscall mới

Cộng hai số trong một vùng bộ nhớ đã được ánh xạ và có quyền truy cập thường được CPU thực hiện ở user mode. Kernel không cần kiểm tra từng phép cộng.

Cơ chế bảo vệ được thiết lập và thực thi qua phần cứng/mapping/policy, không phải một cuộc hỏi-đáp phần mềm với kernel cho mỗi lệnh ứng dụng.

### Malloc không bắt buộc vào kernel mỗi lần

Allocator user space có thể cấp một vùng nhỏ từ bộ nhớ mà nó đã quản lý. Khi cần thêm vùng hoặc thay mapping, nó có thể dùng các giao diện kernel thích hợp.

Vì vậy, gọi malloc nhiều lần không đồng nghĩa có cùng số lần syscall cấp bộ nhớ. Cũng không được suy một lần malloc thành công nghĩa mọi byte đã nằm sẵn trong RAM vật lý theo cách bạn tưởng.

### Mmap không yêu cầu read cho từng byte

Sau khi một file/vùng được mmap theo quyền phù hợp, app có thể truy cập qua bộ nhớ. Kernel tiếp tục tham gia khi cần xử lý mapping, fault, đồng bộ hoặc sự kiện liên quan.

Đọc một byte từ mapping không bắt buộc có một dòng read tương ứng trong strace. Cơ chế mapping được định nghĩa trong [mmap(2)](https://man7.org/linux/man-pages/man2/mmap.2.html).

### VDSO giúp một số API tránh đường syscall thông thường

Kernel có thể cung cấp một vùng mã/dữ liệu được ánh xạ để thư viện trả lời một số truy vấn, chẳng hạn thời gian, hiệu quả hơn.

Vì thế, một lời gọi API lấy giờ có thể không hiện thành syscall trong trace. Điều đó không chứng minh ứng dụng chưa từng lấy giờ hoặc kernel không liên quan nền tảng thời gian. [vdso(7)](https://man7.org/linux/man-pages/man7/vdso.7.html)

Không cần tự gọi vDSO để thực hành. Điểm cần nhớ là API, syscall và mọi sự kiện kernel không phải ba danh sách trùng nhau.

## 8. Từ yêu cầu đọc file đến phần cứng

Xét một ứng dụng muốn đọc file thường nằm trên filesystem cục bộ. Mô hình đường đi giản lược:

```text
App/runtime
    |
openat/read hoặc giao diện I/O phù hợp
    |
VFS + kiểm tra và đối tượng file
    |
Filesystem + cache dữ liệu/metadata
    |
Nếu cần I/O thiết bị: lớp block/storage phù hợp
    |
Driver/controller
    |
Thiết bị lưu trữ
```

Đây không phải sơ đồ bắt buộc cho mọi file. Filesystem mạng, tmpfs, procfs hoặc một đường I/O chuyên biệt có thể đi khác.

### VFS thống nhất giao diện file

VFS là lớp kernel giúp cung cấp giao diện filesystem cho user space và cho phép nhiều implementation filesystem cùng tồn tại.

Ứng dụng có thể dùng những giao diện file quen thuộc mà không phải viết riêng cách tra metadata cho từng filesystem.

VFS không tự biến mọi filesystem thành có cùng độ bền, hiệu năng hoặc ngữ nghĩa ở mọi trường hợp. Vẫn cần biết mount đang chứa file là gì. [Linux — Overview of the Virtual File System](https://docs.kernel.org/filesystems/vfs.html)

### Cache có thể làm một lần đọc không cần chạm thiết bị

Nếu nội dung hợp lệ đã ở page cache, read có thể được đáp ứng mà không có một lần đọc vật lý mới từ SSD.

Dữ liệu metadata như tên đường dẫn cũng có cache riêng phục vụ tra cứu. Vì vậy, một file đọc lần hai nhanh hơn chưa đủ chứng minh SSD thay đổi tốc độ.

Ngược lại, không có block I/O mới trong một khoảng quan sát không đồng nghĩa kernel không tham gia: kernel có thể đang trả dữ liệu cache.

Không xóa cache để “làm bài đo cho chuẩn” trong bài này. Xóa cache ảnh hưởng workload khác và không thuộc khảo sát khái niệm.

### Nếu phải chờ thiết bị

Một đường xử lý có thể:

1. Chuẩn bị yêu cầu và buffer.
2. Đưa công việc tới lớp driver/controller.
3. Cho thread chờ khi chưa có kết quả.
4. Nhận thông tin hoàn tất qua cơ chế thiết bị/driver.
5. Hoàn tất dữ liệu/trạng thái và đánh thức công việc đang chờ.

Thứ tự chi tiết và công việc bất đồng bộ khác theo driver và I/O. Không giả định CPU phải bận quay vòng suốt thời gian disk làm việc.

### Read thành công chưa nói dữ liệu đúng về nghiệp vụ

Kernel có thể trả đúng các byte file chứa, nhưng file đã bị một ứng dụng ghi sai nội dung.

Vì vậy:

- I/O thành công xác nhận một phần hợp đồng I/O.
- Checksum hoặc định dạng có thể kiểm tra thêm nội dung.
- Quy tắc nghiệp vụ thuộc app có thể cần kiểm chứng riêng.

Nếu file cấu hình chứa khóa không được ứng dụng hỗ trợ, read thành công không làm cấu hình thành hợp lệ. Thay kernel không phải bước đầu để sửa cú pháp cấu hình.

## 9. Driver, module và firmware

Driver là phần mềm biết cách phối hợp với một loại thiết bị hoặc giao diện thiết bị. Nó kết nối các yêu cầu từ hệ con thích hợp với thao tác mà thiết bị/controller hiểu.

Kernel có mô hình thiết bị để tổ chức bus, device và việc gắn driver. Sysfs là một giao diện giúp user space quan sát nhiều đối tượng ấy. [Linux Kernel Device Model](https://docs.kernel.org/driver-api/driver-model/overview.html)

### Driver không bắt buộc là module tách rời

Một driver có thể được build trực tiếp vào kernel hoặc được cung cấp dưới dạng module có thể nạp khi cần.

Vì vậy:

- Không thấy tên driver trong lsmod chưa đủ chứng minh không có driver.
- Có một file module trên disk chưa chứng minh nó đang được dùng.
- Module được nạp chưa chứng minh thiết bị đã khởi tạo thành công.
- Thiết bị được nhận dạng chưa chứng minh toàn bộ chức năng hoặc workload đã hoạt động tốt.

Bài này không yêu cầu dùng modprobe/rmmod. Nạp/gỡ driver đang dùng có thể ảnh hưởng mạng, lưu trữ hoặc thiết bị thiết yếu.

### Module không phải ứng dụng thường

Mã module kernel được thực thi trong ngữ cảnh kernel phù hợp, khác một process user space được cô lập theo cách thông thường.

Điều đó làm yêu cầu tương thích và độ tin cậy của module quan trọng. Không cài một module ngẫu nhiên từ Internet để thử phần cứng nếu chưa có nguồn và quy trình thích hợp.

Một driver có thể phối hợp với thành phần user space. Không áp mô hình “toàn bộ stack thiết bị chỉ là một file .ko” cho đồ họa, âm thanh hoặc mọi loại phần cứng.

### Firmware khác driver

Một thiết bị có thể cần firmware để hoạt động; firmware có thể chạy trên bộ xử lý của thiết bị hoặc tham gia việc khởi tạo tùy sản phẩm.

Driver có mặt nhưng firmware thiếu/sai vẫn có thể làm thiết bị không sẵn sàng. Ngược lại, firmware có trên disk chưa chứng minh đúng driver đã dùng nó thành công.

Khi điều tra phần cứng, phân biệt model thiết bị, driver đang gắn, firmware và thông báo khởi tạo. Đừng gộp mọi thứ thành “thiếu kernel”.

### Kernel không bảo đảm hỗ trợ mọi thiết bị mới chỉ từ tên Linux

Khả năng thực tế còn phụ thuộc:

- Driver có hỗ trợ định danh thiết bị và tính năng cần dùng không.
- Kernel build có bật các thành phần ấy không.
- Module/firmware liên quan có khả dụng và nạp được không.
- Thiết bị có được firmware nền tảng hoặc hypervisor trình bày đúng không.
- Có lỗi vật lý, cấu hình hoặc hạn chế môi trường không.

Kết quả này không được xác định chỉ từ major number của kernel. Một kernel Ubuntu có thể mang bản vá/cấu hình riêng; cần đọc bằng chứng trên máy và tài liệu tương thích phù hợp.

## 10. Cách CPU và thiết bị phối hợp

### Thanh ghi thiết bị và MMIO

Driver có thể điều khiển thiết bị qua các thanh ghi được ánh xạ hoặc cơ chế bus tương ứng. Đó khác với việc ứng dụng tùy ý ghi một địa chỉ số vào RAM.

Kernel thiết lập và quản lý tài nguyên/ánh xạ theo cách nền tảng yêu cầu. Địa chỉ mà CPU dùng và địa chỉ mà thiết bị dùng không được mặc định giống nhau.

Không thực hành ghi /dev/mem, port I/O hoặc thanh ghi thiết bị để “nhìn kernel làm việc”. Những thao tác ấy vượt phạm vi bài và có thể gây hỏng trạng thái máy.

### DMA giảm việc CPU chép từng byte

Với DMA, thiết bị/controller có thể chuyển dữ liệu tới/từ bộ nhớ theo vùng được chuẩn bị. Driver/kernel vẫn phải quản lý buffer, ánh xạ, đồng bộ và kết quả thích hợp.

Điều này không có nghĩa thiết bị được phép tự do ghi mọi vùng RAM. IOMMU và cơ chế driver/nền tảng có thể tham gia giới hạn và chuyển đổi địa chỉ.

Khác biệt giữa địa chỉ CPU, địa chỉ vật lý và DMA được trình bày trong [Linux — Dynamic DMA mapping Guide](https://docs.kernel.org/core-api/dma-api-howto.html).

Không cần thuộc API lập trình driver để quản trị cơ bản; điểm cần giữ là đường I/O có nhiều tác nhân phối hợp, không chỉ một vòng lặp CPU sao chép byte.

### Ngắt và polling đều có thể xuất hiện

Thiết bị có thể báo sự kiện qua interrupt; một số đường xử lý cũng dùng polling hoặc kết hợp nhiều cơ chế để cân bằng độ trễ/chi phí.

Không có quy tắc một request ứng dụng tương ứng đúng một interrupt. Một request có thể chia nhỏ; nhiều sự kiện có thể được gom; I/O có thể được đáp ứng từ cache.

Vì vậy, chỉ từ số dòng syscall trong trace không thể suy chính xác số lệnh vật lý gửi tới thiết bị hoặc số ngắt đã phát sinh.

### Đánh thức khác được chạy ngay lập tức

Khi dữ liệu sẵn sàng, thread chờ có thể được làm runnable. Nó vẫn cần scheduler cấp CPU trước khi hoàn tất phần xử lý user space.

Độ trễ người dùng nhìn thấy có thể gồm thời gian app chuẩn bị, chờ tài nguyên, thiết bị làm việc, chờ được lập lịch và xử lý sau đó.

Một syscall lâu không tự xác định thành phần chậm nhất. Cần thông tin thêm trước khi thay phần cứng hoặc đổi kernel.

## 11. Ví dụ gửi dữ liệu qua mạng

Đường đi TCP giản lược:

```text
Ứng dụng tạo nội dung request
              |
Thư viện/runtime và socket
              |
Kernel: socket buffer, TCP/IP, route và policy liên quan
              |
Driver interface mạng
              |
Thiết bị mạng hoặc giao diện ảo
              |
Mạng và peer
```

Trên loopback, dữ liệu có thể được xử lý trong máy mà không ra card mạng vật lý. Trong VM/container, interface nhìn thấy có thể là một phần của đường ảo hóa.

### Send/write trả về chưa chứng minh peer đã xử lý

Dữ liệu được chấp nhận vào đường gửi của socket không tự chứng minh ứng dụng bên kia đã nhận, ghi bền hoặc xử lý nghiệp vụ thành công.

TCP và ứng dụng có những mốc xác nhận khác nhau. Một HTTP success từ peer lại là dữ kiện ở lớp ứng dụng, khác kết quả syscall gửi cục bộ.

Khi log app báo “đã gửi”, cần biết nó đang nói mốc nào. Không lấy một write thành công làm bằng chứng transaction từ xa hoàn tất.

### DNS có thể nằm ở một đường phối hợp riêng

Một ứng dụng dùng hostname có thể gọi thư viện hoặc dịch vụ phân giải trước khi mở kết nối. Lỗi phân giải có thể xuất hiện trước khi có kết nối tới địa chỉ đích.

Kernel tham gia cơ chế I/O/mạng nhưng không tự biết tên miền nghiệp vụ phải trả kết quả gì trong mọi cấu hình.

Vì vậy, “trình duyệt không mở được trang” chưa đủ gọi là lỗi driver mạng.

## 12. Kernel ở máy thật, VM và container

| Môi trường | Góc nhìn quan trọng |
|---|---|
| Máy thật | Kernel làm việc với phần cứng được nền tảng trình bày |
| VM thông thường | Guest có kernel riêng, thấy phần cứng ảo hoặc thiết bị được cấp theo cơ chế hypervisor |
| Container Linux thông thường | Process dùng kernel của host chạy container, có các cơ chế cô lập/giới hạn liên quan |
| Container bên trong VM | Container dùng kernel của VM host đó; VM tiếp tục chạy trên hypervisor |

Một image container chứa thư viện, công cụ và filesystem user space không tự mang một kernel riêng sẽ được boot khi chạy container.

Namespaces giúp tạo góc nhìn riêng cho một số tài nguyên; cgroup và các cơ chế khác có thể giới hạn/cô lập thêm. Cô lập không đồng nghĩa mọi container có kernel vật lý riêng. [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html)

### Vì sao uname và os-release có thể khác “dòng” dự đoán?

Trong container, /etc/os-release mô tả user space của image, còn uname phản ánh kernel đang phục vụ process theo môi trường ấy.

Không kết luận hệ thống bị cài sai chỉ vì kernel string không trùng với cách bạn kỳ vọng từ image. Trước tiên ghi máy thật/VM/container và tầng host liên quan.

Cũng không dùng góc nhìn bên trong một container để suy toàn bộ thiết bị vật lý của host. Một số đường /proc hoặc /sys có thể bị giới hạn hoặc trình bày khác theo policy.

## 13. Những giao diện quan sát kernel

| Giao diện/công cụ | Dùng để quan sát gì? | Giới hạn cần nhớ |
|---|---|---|
| uname -r | Release của kernel đang phục vụ môi trường | Không phải danh sách mọi kernel đã cài |
| /proc | Thông tin process và nhiều dữ liệu kernel | Có giới hạn quyền/namespace; một số file có thể ghi |
| /sys | Nhiều đối tượng thiết bị và thuộc tính kernel | Không được ghi thử khi chưa hiểu thuộc tính |
| /dev | Điểm truy cập thiết bị hoặc đối tượng đặc biệt | Không phải file thường để đọc/ghi tùy tiện |
| Journal kernel | Thông báo được kernel ghi và hệ thống lưu | Không ghi toàn bộ syscall của mọi process |
| strace | Syscall và signal của process được trace | Không hiện mọi hàm thư viện hay mọi thao tác phần cứng |

### Procfs và sysfs không phải ảnh chụp tĩnh trên disk

Nhiều file trong /proc và /sys là giao diện do kernel tạo ra khi được đọc. Chúng có thể thay đổi theo thời điểm mà không có một ứng dụng đang ghi một file văn bản theo cách thông thường.

Một truy vấn có thể không thấy dữ kiện vì quyền, namespace hoặc cấu hình. Không sửa quyền hoặc remount chỉ để có đầu ra đẹp.

Một số file ở đó có thể thay đổi tham số/hành vi nếu được ghi. Bài chỉ dùng truy vấn đã nêu; không thử echo vào /proc/sys hoặc /sys. Vai trò procfs được mô tả trong [proc(5)](https://man7.org/linux/man-pages/man5/proc.5.html).

### Kernel log khác trace syscall

Kernel có thể ghi thông báo khởi tạo driver, thiết bị, lỗi I/O hoặc cảnh báo nội bộ. Nó không mặc định log mỗi read/openat của mọi app.

Ngược lại, strace cho thấy ranh giới syscall của process được theo dõi nhưng không tự cung cấp call graph của toàn bộ driver hoặc firmware.

Không thấy lỗi trong kernel log không chứng minh toàn bộ phần cứng khỏe; thấy một syscall lỗi cũng không chứng minh kernel có bug. Chọn đúng nguồn theo câu hỏi.

### Uname là thông tin kernel hiện tại

```bash
uname -r
uname -m
cat /etc/os-release
```

-r đọc release kernel; -m cho biết định danh kiến trúc do giao diện hệ thống báo. /etc/os-release nói về môi trường bản phân phối.

Uname lấy thông tin kernel qua giao diện tương ứng; xem [uname(2)](https://man7.org/linux/man-pages/man2/uname.2.html).

Một kernel release string có thể gồm suffix của bản build/flavor. Không cắt tùy ý các phần ấy khi gửi báo cáo sự cố, vì chúng giúp xác định chính xác môi trường.

## 14. Thực hành chỉ đọc trên Ubuntu

Mục tiêu là nối mô hình với bằng chứng, không thay đổi cấu hình hệ thống. Dùng môi trường bạn được phép quan sát.

Không cần quyền root cho phần truy vấn cơ bản. Nếu một nguồn dữ liệu bị giới hạn, ghi giới hạn thay vì tìm cách bỏ policy.

### Bước 1: Phân biệt kernel với bản phân phối

```bash
uname -r
uname -m
cat /etc/os-release
```

Ghi hai dòng riêng:

```text
Kernel release đang quan sát:
Series/codename của user space:
Môi trường: máy thật / VM / container / chưa xác minh
```

Không tự suy máy thật hay VM chỉ từ kernel suffix. Trong container, ghi tầng môi trường đã biết thay vì coi kernel string khác là lỗi.

### Bước 2: Đọc một giao diện kernel và một đối tượng thiết bị đặc biệt

```bash
cat /proc/filesystems
ls -l /dev/null
```

/proc/filesystems cho thấy các filesystem được kernel đăng ký trong môi trường quan sát. Nó không phải danh sách những filesystem đang mount và không chứng minh mọi driver filesystem có thể dùng đã được nạp.

Ls -l /dev/null chỉ xem metadata điểm thiết bị đặc biệt. Nó không chứng minh /dev/null là file dữ liệu thường hoặc bạn có thể đọc/ghi mọi node trong /dev.

Không thay lệnh này bằng thao tác đọc block device, /dev/mem hoặc ghi vào disk.

### Bước 3: Nhìn process của shell trong procfs

Trong một phiên Bash tương tác:

```bash
ps -p "$$" -o pid,ppid,comm,stat
head -n 12 "/proc/$$/status"
```

Ở đây $$ được shell mở rộng thành PID của shell phù hợp ngữ cảnh Bash. Bạn đang chọn rõ process để đọc, không lấy PID từ một ví dụ cũ.

Nếu thay bằng `cat /proc/self/status`, self được giải theo **process đang truy cập**; thường đó là cat, không phải shell. Đây là khác biệt có ích để hiểu procfs.

Không đọc bộ nhớ, environment hoặc file nhạy cảm của process khác. Các dòng vừa xem chỉ là một phần ảnh trạng thái tại thời điểm truy vấn.

### Bước 4: Quan sát syscall khi strace đã có sẵn

Kiểm tra công cụ:

```bash
command -v strace
```

Nếu không có, ghi nhận và dùng trace giả định ở mục sau. Bài không yêu cầu cài thêm package.

Nếu có và policy cho phép theo dõi một process mới của chính bạn:

```bash
strace -e trace=openat,read,write,close -- cat /etc/os-release
```

Lệnh chạy một cat để đọc file thông tin hệ điều hành; nó không attach vào một dịch vụ đang phục vụ. Không thêm sudo chỉ vì tracing bị môi trường chặn.

Bạn có thể thấy syscall phục vụ runtime/thư viện trước khi file mục tiêu được xử lý. Tên syscall thật còn phụ thuộc binary, thư viện, kiến trúc và tối ưu của công cụ đang cài.

Bộ lọc chỉ hiển thị một số syscall. Nếu cat dùng một cơ chế I/O khác, thiếu dòng read trong bộ lọc không chứng minh không đọc dữ liệu. Có thể xem một lần trace không bộ lọc cho chính lệnh nhỏ ấy nếu được phép:

```bash
strace -- cat /etc/os-release
```

Đọc đầu ra trên terminal; không cần lưu file mới. Trace được công cụ ghi ra stderr, còn nội dung file của cat ra stdout, nên hai luồng có thể xen vào nhau trên màn hình.

Công dụng và định dạng trace được trình bày trong [strace(1)](https://man7.org/linux/man-pages/man1/strace.1.html).

### Bước 5: Giữ giới hạn của trace

Trả lời:

1. File mục tiêu được mở ở dòng nào?
2. Descriptor nhận được là bao nhiêu trong lần chạy đó?
3. Những dòng nào dùng descriptor ấy?
4. Giá trị trả về là fd, số byte hay mã kết quả?
5. Có thao tác khởi tạo runtime nào không liên quan trực tiếp nội dung file?
6. Bộ lọc đã bỏ những syscall nào?
7. Có thể suy số lần đọc vật lý SSD từ trace này không?

Không dùng thời gian của một lệnh đang bị trace làm benchmark hiệu năng chuẩn. Theo dõi có chi phí và có thể thay đổi timing.

Trace cũng có thể hiển thị đường dẫn, nội dung buffer hoặc tham số nhạy cảm. Bài chọn /etc/os-release để tránh trace dữ liệu riêng; không thay bằng ứng dụng đang xử lý mật khẩu/token.

### Bước 6: Đọc thông báo kernel nếu có nhu cầu và quyền

Trên máy có journal phù hợp:

```bash
journalctl -k -b -n 60 --no-pager
```

Nếu không đủ quyền hoặc không có dữ liệu journal, ghi nhận. Dùng quyền quản trị chỉ theo quy trình được cấp khi một công việc thật cần đọc thêm; không tắt giới hạn dmesg/journal cho bài tập.

-k chọn thông báo kernel, -b chọn boot hiện tại. Không dùng truy vấn boot hiện tại để phủ nhận sự cố ở boot trước.

Không chạy stress test, gây kernel panic hoặc gỡ driver để có thông báo lỗi minh họa.

### Kết quả thực hành mong đợi

Một báo cáo hợp lệ:

```text
Đã tách kernel release với series user space.
Đã đọc một giao diện procfs và metadata thiết bị đặc biệt.
Trace của lệnh đọc file cho thấy ranh giới syscall, có cả khởi tạo runtime.
Chưa quan sát trực tiếp driver/DMA hoặc số lệnh tới thiết bị vật lý.
Không thay kernel, driver, sysctl hoặc dịch vụ.
```

Nếu strace không có, phần mô hình và trace giả định vẫn đủ để luyện cách đọc. Không coi thiếu công cụ là lý do mở rộng thay đổi hệ thống.

## 15. Đọc một trace giả định từ đầu đến cuối

Giả sử file học tập /lab/example.txt có đúng 6 byte `Linux\n` và đã tồn tại trong tình huống. Đây là **dữ liệu giả định**, không phải đường dẫn phải tạo trên máy.

Đoạn trace rút gọn:

```text
openat(AT_FDCWD, "/lab/example.txt", O_RDONLY) = 3
read(3, "Linux\n", 4096)                    = 6
write(1, "Linux\n", 6)                      = 6
read(3, "", 4096)                          = 0
close(3)                                  = 0
```

### Phân tích từng bước

1. Openat mở file read-only, trả fd 3 trong process này.
2. Read yêu cầu tối đa 4096 byte, nhận 6 byte.
3. Write dùng fd 1, trong tình huống được nối tới đầu ra của chương trình, ghi 6 byte.
4. Read tiếp với count dương nhận 0 ở EOF của file.
5. Close giải phóng descriptor 3 theo thao tác tương ứng.

Từ trace không được suy fd 1 chắc chắn nối thẳng tới một màn hình vật lý. Nó có thể đi tới terminal, pipe hoặc file tùy cách chương trình được chạy.

### Những điều trace này không chứng minh

- Có bao nhiêu lần SSD thực hiện lệnh đọc.
- Dữ liệu đến từ cache hay thiết bị ở lần ấy.
- Bao nhiêu interrupt/DMA transfer đã diễn ra.
- Kernel có chuyển CPU sang thread khác giữa các bước hay không.
- Ứng dụng lớn hơn có mọi chức năng đúng.
- Hai byte có cùng địa chỉ ở hai process sẽ ánh xạ tới cùng RAM.

Một công cụ quan sát có giá trị vì nó trả lời một lớp câu hỏi rõ ràng. Không kéo kết luận vượt khỏi những gì nó quan sát.

## 16. Dùng mô hình để chọn lớp chẩn đoán

| Hiện tượng | Bằng chứng nên tìm trước | Kết luận chưa được phép |
|---|---|---|
| Mở cấu hình báo ENOENT | Đường dẫn, mount/namespace, tên file và ngữ cảnh app | Kernel hoặc SSD hỏng |
| App báo Permission denied | Credentials, quyền, policy, mount và tài nguyên | Luôn giải bằng sudo/chmod |
| Read lâu nhưng CPU app thấp | Trạng thái chờ, tài nguyên I/O, thời điểm | Chắc chắn deadlock |
| App crash SIGSEGV | Log/app backtrace và thao tác tái hiện | Kernel panic |
| Driver báo lỗi cùng thời điểm thiết bị mất | Log kernel, định danh thiết bị, driver/firmware | Đã đủ căn cứ thay phần cứng ngay |
| Nhiều process bị ảnh hưởng cùng lỗi lưu trữ | Trạng thái filesystem/storage, log tương quan | Chỉ cần reinstall ứng dụng |
| Send thành công nhưng peer không xử lý | Mốc xác nhận, mạng và log peer | NIC cục bộ đã hoàn thành nghiệp vụ từ xa |
| User space mới không có syscall mong đợi | Kernel/ABI, runtime, policy và fallback | Mọi phiên bản Linux đều giống nhau |

Một syscall bị từ chối đúng hợp đồng có thể cho thấy kernel đang thực thi kiểm tra, chứ không phải kernel bị lỗi.

### Kernel panic khác ứng dụng thoát

Ứng dụng có thể thoát vì lỗi logic, tín hiệu hoặc yêu cầu quản trị trong khi hệ thống vẫn hoạt động.

Kernel panic là tình huống nghiêm trọng ở mức kernel khiến hệ thống không thể tiếp tục theo đường bình thường. Một Oops/cảnh báo cũng cần được đọc theo bối cảnh, không gộp mọi thông báo thành cùng một mức.

Không cố gây panic để học khác biệt. Với lỗi kernel thật, giữ thông tin kernel build, phần cứng, module, log/trace và điều kiện tái hiện phù hợp. [Linux — Bug hunting](https://docs.kernel.org/admin-guide/bug-hunting.html)

### Có tương quan thời gian chưa đủ có quan hệ nguyên nhân

App lỗi ngay sau một lần boot kernel mới là dữ kiện đáng điều tra. Nhưng app cũng có thể vừa đổi cấu hình, dependency, dữ liệu hoặc network policy.

Cần xác định điều gì đã đổi và tái hiện có kiểm soát theo quy trình thích hợp. Không dùng “mới nhất” hay “cũ hơn” làm bằng chứng duy nhất rằng kernel đúng/sai.

Bài này dừng ở xác định lớp và bằng chứng. Cài/đổi kernel, rollback boot hoặc xử lý driver là những công việc cần phạm vi riêng.

## 17. Tình huống tự giải và đối chiếu

### Ca A: Chương trình root vẫn gọi write

Một chương trình chạy với quyền root dùng write để ghi log. Người học nói root không cần syscall vì đã “ở trong kernel”.

**Câu hỏi:** Hai khái niệm nào đã bị trộn?

**Tự đối chiếu:** Danh tính/quyền của process và chế độ thực thi CPU. Mã app root vẫn thường chạy user mode; nó dùng giao diện kernel cho I/O và chịu các kiểm tra phù hợp ngữ cảnh.

### Ca B: Một syscall, không có đổi process

Thread gọi read và dữ liệu được đáp ứng từ cache, sau đó tiếp tục xử lý. Không có bằng chứng scheduler chạy thread khác ở giữa.

**Câu hỏi:** Có mâu thuẫn với việc syscall chuyển vào kernel không?

**Tự đối chiếu:** Không. Chuyển chế độ không bắt buộc chuyển ngữ cảnh sang thread khác. Hai sự kiện có thể đi cùng nhau nhưng không phải một.

### Ca C: Hai lần đọc, thiết bị chỉ cần làm việc một lần

Một file được đọc hai lần; lần sau dùng dữ liệu cache hợp lệ. Trace vẫn có yêu cầu đọc.

**Câu hỏi:** Vì sao không có ánh xạ một syscall → một lệnh SSD?

**Tự đối chiếu:** Kernel có thể đáp ứng từ cache và đường I/O có thể gom/chia yêu cầu. Syscall mô tả giao diện app/kernel, không trực tiếp đếm thao tác vật lý.

### Ca D: Version API và syscall không trùng tên

Mã nguồn dùng hàm thư viện mở file nhưng trace có openat. Người học kết luận binary đang chạy sai.

**Câu hỏi:** Có đủ bằng chứng không?

**Tự đối chiếu:** Chưa. Wrapper/runtime có thể triển khai API bằng syscall có tên khác. Cần hiểu giao diện thư viện và trace thực tế, không áp ánh xạ tên một-một.

### Ca E: Page fault tăng

Một app truy cập vùng nhớ hợp lệ chưa có trang sẵn cho lần truy cập ấy; kernel xử lý và app tiếp tục.

**Câu hỏi:** Có thể coi mọi page fault là lỗi phần cứng không?

**Tự đối chiếu:** Không. Demand paging và mapping có thể tạo fault bình thường. Cần phân biệt với truy cập không hợp lệ, lỗi I/O hoặc bằng chứng phần cứng.

### Ca F: Container có kernel string khác image

/etc/os-release trong container là Ubuntu, uname báo kernel của host container với suffix khác mong đợi.

**Câu hỏi:** Có chứng minh container cài sai kernel không?

**Tự đối chiếu:** Không. Container Linux thông thường dùng kernel host của nó, còn image chứa user space. Cần ghi đúng tầng host/VM/container.

### Ca G: Không thấy module nhưng thiết bị hoạt động

Một driver được build vào kernel, nên không xuất hiện trong lsmod. Thiết bị vẫn được kernel điều khiển.

**Câu hỏi:** Vì sao “không có trong lsmod” chưa đủ kết luận thiếu driver?

**Tự đối chiếu:** Lsmod liệt kê module đang nạp, không liệt kê mọi driver được build-in hoặc mọi cách cung cấp chức năng kernel.

### Ca H: Ghi thành công nhưng chưa xác định độ bền

App dùng buffered write trả đủ byte rồi báo đã an toàn sau mất điện, nhưng chưa xác định cơ chế đồng bộ/transaction.

**Câu hỏi:** Phần kết luận nào vượt bằng chứng?

**Tự đối chiếu:** Kết quả write không tự chứng minh dữ liệu đã bền trên thiết bị theo mọi điều kiện. Cần hợp đồng fsync/transaction và đường lưu trữ phù hợp, cùng xử lý lỗi.

### Ca I: Lấy giờ không hiện trong trace

App gọi API lấy giờ nhiều lần nhưng trace không có syscall tương ứng ở mỗi lần.

**Câu hỏi:** Có chứng minh API không chạy không?

**Tự đối chiếu:** Không. Thư viện có thể dùng vDSO hoặc cơ chế user-space phù hợp. Trace syscall không phải profiler mọi hàm.

### Ca J: EIO và quyết định thay disk

Một syscall trả EIO nhưng chưa xác định đối tượng là file thường cục bộ, filesystem mạng hay thiết bị khác.

**Câu hỏi:** Đã đủ kết luận disk vật lý cụ thể hỏng chưa?

**Tự đối chiếu:** Chưa. Cần đối tượng, lớp I/O, log, thời điểm và bối cảnh thiết bị. Mã lỗi chỉ là một dữ kiện, không phải chẩn đoán toàn bộ.

## 18. Câu hỏi tự kiểm tra

1. Kernel khác shell và systemd ở đâu trong mô hình thực thi?
2. Vì sao root không đồng nghĩa mọi lệnh ứng dụng chạy kernel mode?
3. Những bước chính nào nằm giữa API đọc file và kết quả app nhận?
4. Vì sao tên hàm thư viện không bắt buộc trùng tên syscall?
5. Read trả 1200 khi yêu cầu 4096 có phải luôn là lỗi không?
6. Vì sao file descriptor 3 không phải ID toàn cục của file?
7. Chuyển user/kernel mode khác đổi từ thread A sang thread B như thế nào?
8. Vì sao page fault có thể là bình thường?
9. Vai trò driver khác firmware và module ra sao?
10. Vì sao một syscall không đếm được chính xác số interrupt hoặc lệnh I/O vật lý?
11. Vì sao write/send thành công chưa chứng minh độ bền file hay hoàn tất nghiệp vụ của peer?
12. Trong VM/container, phải ghi bối cảnh nào để đọc thông tin kernel đúng?

Kernel cung cấp cơ chế và giao diện để ứng dụng dùng tài nguyên có kiểm soát. Khi chẩn đoán, nối **yêu cầu của ứng dụng → giao diện kernel → hệ con/driver → tài nguyên thực tế**, đồng thời giữ ranh giới giữa điều đã quan sát và điều còn cần chứng minh.
